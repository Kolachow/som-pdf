"""Drukowanie i udostępnianie nowego dokumentu z głównego okna."""
from __future__ import annotations

import os
import shutil
import threading
import time
from typing import Callable

from PySide6.QtCore import QMimeData, QObject, QPoint, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QDrag, QGuiApplication
from PySide6.QtWidgets import (QApplication, QDialog, QFileDialog, QInputDialog, QLineEdit, QMenu, QMessageBox,
                               QToolButton)

from . import APP_NAME, icons, pdfcore, sharing
from .i18n import ntr, tr
from .grid import SHARE_MIME
from .pdfcore import Cancelled, PageItem, PdfError
from .printing import Job, PrintCancelled, PrintError
from .printing.service import PrintService
from .sharing import mail, winshare

LONGEST_NAME = 120                                          # znaki; ścieżka w folderze plików ma się zmieścić w 260


class ShareButton(QToolButton):
    """Przycisk, z którego da się przeciągnąć gotowy plik do innego programu."""
    dragRequested = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._press: "QPoint | None" = None

    def mousePressEvent(self, e) -> None:
        self._press = e.position().toPoint() if e.button() == Qt.LeftButton else None
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e) -> None:
        if (self._press is not None and e.buttons() & Qt.LeftButton and
                (e.position().toPoint() - self._press).manhattanLength() >= QApplication.startDragDistance()):
            self._press = None
            self.setDown(False)
            self.dragRequested.emit()
            return
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e) -> None:
        self._press = None
        super().mouseReleaseEvent(e)


class _Bridge(QObject):
    """Wynik z wątku pobocznego w wątku okna."""
    done = Signal(object, object)

    def __init__(self, parent: QObject) -> None:
        super().__init__(parent)
        self.done.connect(lambda slot, value: slot(value))

    def run(self, fn: Callable, slot: Callable) -> None:
        def work() -> None:
            try:
                value = fn()
            except Exception as exc:
                value = exc
            try:
                self.done.emit(slot, value)
            except RuntimeError:
                pass                                        # okno już zamknięte
        threading.Thread(target=work, name="spinacz-share", daemon=True).start()


class Outputs(QObject):
    """Część głównego okna: Drukuj i Udostępnij."""

    def __init__(self, win) -> None:
        super().__init__(win)
        self.win = win
        self.printer = PrintService()
        self.devmodes: "dict[str, bytes]" = {}              # ustawienia sterowników w tej sesji programu
        self._bridge = _Bridge(self)
        self._shared: "tuple | None" = None                 # (klucz dokumentu, plik, stan pliku)
        self._signed: "tuple | None" = None                 # (klucz dokumentu, podpisany plik, stan pliku)
        self._mails: "list[tuple[mail.Compose, str]]" = []
        self._mail_timer = QTimer(self)
        self._mail_timer.setInterval(300)
        self._mail_timer.timeout.connect(self._check_mails)
        self._win_share: "bool | None" = None
        self._sweeper = QTimer(self)                        # okno otwarte całymi dniami
        self._sweeper.setInterval(3600 * 1000)
        self._sweeper.timeout.connect(sharing.sweep_in_background)
        self._sweeper.start()

    def shutdown(self, wait: bool = True) -> None:
        """wait: poczeka (okno jest już ukryte), aż program pocztowy otworzy wiadomość."""
        self._mail_timer.stop()
        self._sweeper.stop()
        end = max((c.started + mail.OPENING for c, _path in self._mails), default=0.0) if wait else 0.0
        while time.monotonic() < end and any(c.result() is None for c, _path in self._mails):
            time.sleep(0.05)
        self.printer.interrupt()
        self.printer._drop()
        winshare.close()
        sharing.sweep()

    def _busy_or_empty(self, items) -> bool:
        if self.win._busy:
            return True
        if not items:
            self.win.toast.show_message(self.win.theme, tr("Dokument jest pusty – najpierw dodaj strony."), "warn")
            return True
        return False

    # ============================================================== nazwa pliku
    def _name(self, items) -> str:
        """Nazwa pliku: jak zapisanego, jak źródłowego (gdy to cały, niezmieniony plik) albo jak proponowana do zapisu."""
        w = self.win
        if w.saved_path and tuple(items) == w._saved_items:
            return os.path.basename(w.saved_path)
        with pdfcore.FITZ_LOCK:
            src = pdfcore.whole_source(items, w.ws.registry)
        return f"{src.stem}.pdf" if src is not None else w._suggest_name(items)

    # =================================================================== druk
    def print_document(self) -> None:
        w = self.win
        self._print(list(w.ws.items), w.comp_grid.selected_rows(), w.comp_grid.currentIndex().row())

    def print_selected(self) -> None:
        w = self.win
        self._print(list(w.ws.items), w.comp_grid.selected_rows(), w.comp_grid.currentIndex().row(), only_selected=True)

    def print_source(self, sid: int) -> None:
        src = self.win.ws.source(sid)
        if src is not None:
            self._print([PageItem.make(sid, i) for i in range(src.page_count)], [], -1)

    def _size(self, item: PageItem) -> "tuple[float, float]":
        src = self.win.ws.source(item.sid)
        return src.page_sizes[item.page] if src is not None and item.page < len(src.page_sizes) else (595.0, 842.0)

    def _remembered(self) -> dict:
        s = self.win.settings
        return {"printer": s.value("print/printer", "", type=str), "scale": s.value("print/scale", "", type=str),
                "dpi": s.value("print/dpi", 600, type=int), "gray": s.value("print/gray", False, type=bool),
                "duplex": s.value("print/duplex", 1, type=int)}

    def _print(self, items, selected, current, only_selected: bool = False) -> None:
        if self._busy_or_empty(items):
            return
        from .print_dialog import PrintDialog
        w = self.win
        dlg = PrintDialog(self.printer, w.render, w.theme, items, self._size, selected=selected, current=current,
                          only_selected=only_selected, remembered=self._remembered(), devmodes=self.devmodes, parent=w)
        try:
            plan = dlg.plan if dlg.exec() == QDialog.Accepted else None
            if plan is not None:
                for k, v in dlg.settings().items():
                    w.settings.setValue(f"print/{k}", v)
        finally:
            dlg.deleteLater()
        if plan is None or not self._may_print(plan.items):
            self._release_printer()
            return
        name = self._name(plan.items)
        output = ""
        if plan.to_file:
            output = self._ask_output(plan.printer, name)
            if not output:
                self._release_printer()
                return
        self._run_print(plan, name, output)

    def _release_printer(self) -> None:
        """Wczytane sterowniki zajmują pamięć; zamykanie bywa wolne, więc nie w wątku okna."""
        threading.Thread(target=self.printer.close, name="spinacz-printer-close", daemon=True).start()

    def _ask_output(self, printer: str, name: str) -> str:
        w = self.win
        low = printer.lower()
        ext = "pdf" if "pdf" in low else "oxps" if "xps" in low else "prn"
        start = w.settings.value("saveDir", "") or w.settings.value("lastDir", os.path.expanduser("~"))
        path, _ = QFileDialog.getSaveFileName(w, tr("Zapisz wydruk jako"),
                                              os.path.join(start, f"{os.path.splitext(name)[0]}.{ext}"),
                                              f"{ext.upper()} (*.{ext})")
        if not path:
            return ""
        if not path.lower().endswith("." + ext):
            path += "." + ext
        return path if w._check_target(path) else ""

    def _run_print(self, plan, name: str, output: str) -> None:
        from .print_dialog import error_text
        w = self.win
        sources = dict(w.ws.registry)

        def job(progress, cancelled):
            folder = sharing.new_folder()
            try:
                path = os.path.join(folder, "wydruk.pdf")
                pdfcore.write_pdf(plan.items, sources, path, progress, cancelled)
                setup = self.printer.setup(plan.printer, plan.devmode, plan.changes, cancelled)
                return self.printer.print(Job(path, plan.printer, setup.devmode, os.path.splitext(name)[0], output,
                                              plan.copies, plan.collate, plan.scale, plan.orientation, plan.gray,
                                              plan.dpi), progress, cancelled)
            except PrintCancelled:
                raise Cancelled()
            except PrintError as exc:
                raise PdfError(error_text(exc, plan.printer))
            finally:
                self._release_printer()
                sharing.discard(folder)

        def done(_count) -> None:
            n = len(plan.items)
            if output:
                w._mark_overwritten([output])
                text = ntr(n, "Zapisano „{name}” · {n} strona", "Zapisano „{name}” · {n} strony",
                           "Zapisano „{name}” · {n} stron", name=os.path.basename(output))
                w.toast.show_message(w.theme, text, "ok", tr("Pokaż w folderze"), lambda: w._reveal(output), timeout=7000)
            else:
                text = ntr(n, "Wysłano do drukarki „{name}” · {n} strona", "Wysłano do drukarki „{name}” · {n} strony",
                           "Wysłano do drukarki „{name}” · {n} stron", name=plan.printer)
                w.toast.show_message(w.theme, text, "ok")

        w._run_job(tr("Drukowanie…"), job, done)

    def _may_print(self, items) -> bool:
        """Zakaz drukowania ustawiony w pliku – zgodę daje hasło właściciela."""
        w = self.win
        for sid in dict.fromkeys(it.sid for it in items):
            src = w.ws.source(sid)
            if src is None or getattr(src, "print_unlocked", False) or pdfcore.print_allowed(src):
                continue
            wrong = False
            while True:
                text = tr("Właściciel pliku „{name}” nie pozwala go drukować. Aby wydrukować, podaj hasło właściciela.\n\n"
                          "Hasło:", name=src.name)
                if wrong:
                    text = tr("To nie jest hasło właściciela pliku „{name}”.\n\nHasło:", name=src.name)
                pw, ok = QInputDialog.getText(w, tr("Drukowanie zablokowane"), text, QLineEdit.Password)
                if not ok:
                    return False
                if pdfcore.is_owner_password(src, pw):
                    src.print_unlocked = True
                    break
                wrong = True
        return True

    # ============================================================= udostępnianie
    def show_share_menu(self) -> None:
        w = self.win
        if self._busy_or_empty(w.ws.items):
            return
        m = QMenu(w)
        if self._win_share is None:
            self._win_share = winshare.supported()
        if self._win_share:
            w._menu_add(m, tr("Udostępnij w Windows…"), self.share_windows, "share")
        found = mail.clients()
        if len(found) > 1 or (found and not found[0].default):
            for c in found:
                w._menu_add(m, tr("Wyślij e-mailem ({name})…", name=c.name), lambda c=c: self.share_mail(c), "mail")
        else:
            w._menu_add(m, tr("Wyślij e-mailem…"), lambda: self.share_mail(found[0] if found else None), "mail")
        m.addSeparator()
        w._menu_add(m, tr("Kopiuj plik"), self.share_copy, "copy")
        w._menu_add(m, tr("Otwórz w innym programie…"), self.share_open, "external-link")
        b = w.btn_share
        at = b.mapToGlobal(QPoint(0, b.height() + 4))
        if w.isRightToLeft():
            at = b.mapToGlobal(QPoint(b.width() - m.sizeHint().width(), b.height() + 4))
        m.exec(at)
        m.deleteLater()
        b.setDown(False)

    def _key(self, items) -> tuple:
        return tuple((it.sid, it.page, it.rotation % 360) for it in items)

    def _ready_file(self, items) -> str:
        """Plik przygotowany wcześniej, o ile nikt go nie zmienił."""
        if self._shared is None or self._shared[0] != (self._key(items), self._name(items)):
            return ""
        path, stamp = self._shared[1:]
        return path if stamp == _stamp(path) else ""

    def signed(self, items, path: str) -> None:
        """Po zapisie: plik podpisany ("" – zwykły). Udostępniany jest potem właśnie on, nie kopia bez podpisu."""
        self._signed = (self._key(items), path, _stamp(path)) if path else None
        self._shared = None

    def _build(self, items, name: str, sources, progress=None, cancelled=None) -> str:
        folder = sharing.new_folder()
        stem, ext = os.path.splitext(name)
        path = os.path.join(folder, stem[:LONGEST_NAME].rstrip(" .") + ext)
        ready = self._signed
        try:
            if ready is not None and ready[0] == self._key(items) and ready[2] == _stamp(ready[1]):
                shutil.copyfile(ready[1], path)
            else:
                pdfcore.write_pdf(items, sources, path, progress, cancelled)
        except OSError:
            sharing.discard(folder)
            raise PdfError(tr("Zapis „{name}” nie powiódł się. Sprawdź, czy na dysku jest wolne miejsce.", name=name)) from None
        except BaseException:
            sharing.discard(folder)
            raise
        return path

    def _keep(self, items, name: str, path: str) -> None:
        self._shared = ((self._key(items), name), path, _stamp(path))

    def _with_file(self, then: "Callable[[str], None]") -> None:
        """Przygotowuje plik z nowym dokumentem i wywołuje then(ścieżka)."""
        w = self.win
        items = list(w.ws.items)
        if self._busy_or_empty(items):
            return
        path = self._ready_file(items)
        if path:
            then(path)
            return
        sources, name = dict(w.ws.registry), self._name(items)

        def done(path: str) -> None:
            self._keep(items, name, path)
            then(path)

        w._run_job(tr("Przygotowywanie pliku…"),
                   lambda progress, cancelled: self._build(items, name, sources, progress, cancelled), done)

    @staticmethod
    def _mime(path: str) -> QMimeData:
        m = QMimeData()
        m.setUrls([QUrl.fromLocalFile(path)])
        return m

    def _to_clipboard(self, path: str) -> None:
        QGuiApplication.clipboard().setMimeData(self._mime(path))

    def share_copy(self) -> None:
        def then(path: str) -> None:
            self._to_clipboard(path)
            self.win.toast.show_message(self.win.theme, tr("Plik jest w schowku – wklej go (Ctrl+V) w wiadomości lub folderze."),
                                        "ok")
        self._with_file(then)

    def share_open(self) -> None:
        def then(path: str) -> None:
            self._bridge.run(lambda: sharing.open_with(path), lambda ok: None if ok is True else self._failed(
                tr("Nie udało się otworzyć listy programów.")))
        self._with_file(then)

    def _failed(self, text: str) -> None:
        self.win.toast.show_message(self.win.theme, text, "warn")

    # ---------------------------------------------------------------- Windows
    def share_windows(self) -> None:
        def then(path: str) -> None:
            def ready(item) -> None:
                try:
                    if isinstance(item, Exception):
                        raise item
                    winshare.show(int(self.win.winId()), [item], os.path.basename(path))
                except Exception:
                    self._failed(tr("Nie udało się otworzyć okna udostępniania."))
            self._bridge.run(lambda: winshare.file(path), ready)
        self._with_file(then)

    # ----------------------------------------------------------------- poczta
    def share_mail(self, client: "mail.Client | None") -> None:
        def then(path: str) -> None:
            if client is None:
                self._mail_fallback(path)
                return
            try:
                self._mails.append((mail.Compose(client, path, os.path.splitext(os.path.basename(path))[0]), path))
            except Exception:
                self._mail_fallback(path)
                return
            self.win.toast.show_message(self.win.theme, tr("Otwieranie wiadomości w programie „{name}”…", name=client.name),
                                        "info")
            self._mail_timer.start()
        self._with_file(then)

    def _check_mails(self) -> None:
        for entry in list(self._mails):
            code = entry[0].result()
            if code is None:
                continue
            self._mails.remove(entry)
            if code not in (mail.OK, mail.USER_ABORT):
                self._mail_fallback(entry[1])
        if not self._mails:
            self._mail_timer.stop()

    def _mail_fallback(self, path: str) -> None:
        """Bez programu pocztowego z obsługą załączników: plik do schowka i pusta wiadomość."""
        self._to_clipboard(path)
        QDesktopServices.openUrl(QUrl("mailto:?subject=" + bytes(QUrl.toPercentEncoding(
            os.path.splitext(os.path.basename(path))[0])).decode("ascii")))
        self.win.toast.show_message(self.win.theme, tr("Program pocztowy nie przyjął załącznika. Plik jest w schowku – "
                                                       "wklej go (Ctrl+V) do wiadomości."), "warn", timeout=12000)

    # ----------------------------------------------------------- przeciąganie
    def drag(self) -> None:
        w = self.win
        items = list(w.ws.items)
        if w._busy or not items:
            return
        path = self._ready_file(items)
        if not path:
            QApplication.setOverrideCursor(Qt.WaitCursor)
            try:
                name = self._name(items)
                path = self._build(items, name, dict(w.ws.registry))
                self._keep(items, name, path)
            except PdfError as exc:
                QApplication.restoreOverrideCursor()
                QMessageBox.critical(w, APP_NAME, str(exc))
                return
            finally:
                if QApplication.overrideCursor() is not None:
                    QApplication.restoreOverrideCursor()
        if not _button_held():                              # puszczony w trakcie przygotowania pliku
            return
        m = self._mime(path)
        m.setData(SHARE_MIME, str(os.getpid()).encode())
        d = QDrag(w.btn_share)
        d.setMimeData(m)
        d.setPixmap(icons.icon_pixmap("file-down", w.theme.accent, 32, w.devicePixelRatioF(), 1.8))
        d.setHotSpot(QPoint(16, 16))
        d.exec(Qt.CopyAction)


def _stamp(path: str) -> "tuple[int, int] | None":
    try:
        st = os.stat(path)
        return st.st_mtime_ns, st.st_size
    except OSError:
        return None


def _button_held() -> bool:
    try:
        import ctypes
        u = ctypes.windll.user32
        # GetAsyncKeyState zna przyciski fizyczne: po zamianie przycisków główny jest prawy
        return bool(u.GetAsyncKeyState(2 if u.GetSystemMetrics(23) else 1) & 0x8000)
    except Exception:
        return bool(QGuiApplication.mouseButtons() & Qt.LeftButton)
