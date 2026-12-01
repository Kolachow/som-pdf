"""Okno „Drukuj”."""
from __future__ import annotations

import queue
import threading
from dataclasses import dataclass

from PySide6.QtCore import QEvent, QObject, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (QApplication, QButtonGroup, QCheckBox, QComboBox, QDialog, QFrame, QGridLayout,
                               QHBoxLayout, QLabel, QLineEdit, QPushButton, QRadioButton, QScrollArea, QSizePolicy,
                               QSpinBox, QToolButton, QVBoxLayout, QWidget)

from . import i18n, icons, pdfcore, printing
from .i18n import ntr, tr
from .pdfcore import PageItem, RangeError
from .printing import Caps, Device, PrintCancelled, PrintError, Values
from .render import RenderService
from .theme import Theme
from .widgets import apply_titlebar, set_prop

PREVIEW = QSize(330, 420)
MAX_COPIES = 999


def error_text(exc: Exception, printer: str) -> str:
    if not isinstance(exc, PrintError):
        exc = PrintError("crashed")
    return {"printer": lambda: tr("Drukarka „{name}” jest niedostępna.", name=printer),
            "start": lambda: tr("Drukarka „{name}” nie przyjęła wydruku.", name=printer),
            "file": lambda: tr("Nie udało się przygotować stron do druku."),
            "crashed": lambda: tr("Drukowanie zakończyło się nieoczekiwanie. Sprawdź drukarkę i spróbuj ponownie."),
            }.get(exc.code, lambda: tr("Drukarka „{name}” zgłosiła błąd w trakcie drukowania.", name=printer))()


@dataclass(frozen=True)
class PrintPlan:
    items: "list[PageItem]"
    printer: str
    devmode: bytes
    changes: dict                                           # zmiany w DEVMODE (printing.gdi.changed)
    copies: int                                             # kopie robione przez program
    collate: bool
    scale: str
    orientation: str
    gray: bool
    dpi: int
    to_file: bool                                           # trzeba zapytać o nazwę pliku


class _Async(QObject):
    """Polecenia do drukarki w wątku – okno nie czeka na drukarkę sieciową."""
    _done = Signal(object, object)

    def __init__(self, parent: QObject) -> None:
        super().__init__(parent)
        self._tasks: "queue.Queue" = queue.Queue()
        self._closed = False
        self._done.connect(self._deliver)
        threading.Thread(target=self._run, name="spinacz-printers", daemon=True).start()

    def submit(self, fn, on_result, on_error=None) -> None:
        self._tasks.put((fn, on_result, on_error))

    def close(self) -> None:
        self._closed = True
        self._tasks.put(None)

    def _run(self) -> None:
        while (task := self._tasks.get()) is not None:
            fn, on_result, on_error = task
            try:
                out = (on_result, fn())
            except Exception as exc:                        # PrintError, PrintCancelled
                out = (on_error, exc)
            if self._closed:
                break
            self._done.emit(*out)

    def _deliver(self, slot, value) -> None:
        if slot is not None and not self._closed:
            slot(value)


class _Combo(QComboBox):
    """Kółko myszy przewija formularz, a nie zmienia ustawienia, nad którym akurat jest kursor."""

    def __init__(self) -> None:
        super().__init__()
        self.setFocusPolicy(Qt.StrongFocus)

    def wheelEvent(self, e) -> None:
        super().wheelEvent(e) if self.hasFocus() else e.ignore()


class _Spin(QSpinBox):
    def __init__(self) -> None:
        super().__init__()
        self.setFocusPolicy(Qt.StrongFocus)

    def wheelEvent(self, e) -> None:
        super().wheelEvent(e) if self.hasFocus() else e.ignore()


def _turned(dev: Device) -> Device:
    """Ten sam papier w drugiej orientacji (przybliżenie marginesów – tylko do podglądu)."""
    return Device(dev.dpi_y, dev.dpi_x, dev.height, dev.width, dev.paper_h, dev.paper_w, dev.off_y, dev.off_x)


class PaperView(QWidget):
    """Kartka papieru z rozmieszczoną stroną."""

    def __init__(self, render: RenderService, theme: Theme, parent=None) -> None:
        super().__init__(parent)
        self.render_, self.theme = render, theme
        self.item: "PageItem | None" = None
        self.size_pt = (595.0, 842.0)
        self.device: "Device | None" = None
        self.scale, self.orientation, self.gray, self.duplex = printing.SHRINK, printing.AUTO, False, False
        self._pix: "dict[tuple[int, int], QPixmap]" = {}
        self._jobs: "dict[int, tuple[int, int]]" = {}
        self.setMinimumSize(200, 220)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        render.previewReady.connect(self._ready)

    def sizeHint(self) -> QSize:
        return PREVIEW

    def show_item(self, item: "PageItem | None", size_pt: "tuple[float, float]") -> None:
        self.item, self.size_pt = item, size_pt
        if item is not None and (item.sid, item.page) not in self._pix:
            long_side = max(size_pt) or 1.0
            scale = max(PREVIEW.width(), PREVIEW.height()) * self.devicePixelRatioF() / long_side
            job = self.render_.request_preview(self, "base", item.sid, item.page, scale)
            self._jobs[job] = (item.sid, item.page)
        self.update()

    def _ready(self, owner, _kind, job, image, _scale, _clip) -> None:
        key = self._jobs.pop(job, None) if owner is self else None
        if key is not None:
            if len(self._pix) > 30:
                self._pix.clear()
            self._pix[key] = QPixmap.fromImage(image)
            self.update()

    def current_device(self, size_pt: "tuple[float, float]") -> "Device | None":
        """Papier w orientacji użytej dla tej strony."""
        dev = self.device
        if dev is None:
            return None
        want = printing.lies(*size_pt) if self.orientation == printing.AUTO else self.orientation == printing.LANDSCAPE
        return dev if want is None or dev.wide in (want, None) else _turned(dev)

    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        area = QRectF(self.rect()).adjusted(10, 10, -10, -10)
        item = self.item
        size = self.size_pt
        if item is not None and item.rotation in (90, 270):
            size = (size[1], size[0])
        dev = self.current_device(size) or Device(72, 72, 595, 842, 595, 842, 0, 0)
        w_in, h_in = dev.paper_w / dev.dpi_x, dev.paper_h / dev.dpi_y
        k = min(area.width() / w_in, area.height() / h_in)      # piksele ekranu na cal
        paper = QRectF(0, 0, w_in * k, h_in * k)
        paper.moveCenter(area.center())
        p.setPen(Qt.NoPen)
        shadow = QColor(0, 0, 0, 60 if self.theme.dark else 26)
        for i in range(4):
            p.setBrush(QColor(0, 0, 0, shadow.alpha() // (i + 2)))
            p.drawRoundedRect(paper.adjusted(-i, -i + 1, i, i + 2), 2, 2)
        p.setBrush(QColor("white"))
        p.drawRect(paper)
        kx, ky = k / dev.dpi_x, k / dev.dpi_y
        usable = QRectF(paper.left() + dev.off_x * kx, paper.top() + dev.off_y * ky, dev.width * kx, dev.height * ky)
        if item is not None:
            spot = printing.place(*size, dev, self.scale, False)
            box = QRectF(usable.left() + spot.x * kx, usable.top() + spot.y * ky, spot.w * kx, spot.h * ky)
            pm = self._pix.get((item.sid, item.page))
            p.save()
            p.setClipRect(usable)
            if pm is not None:
                p.translate(box.center())
                p.rotate(item.rotation)
                w, h = (box.height(), box.width()) if item.rotation in (90, 270) else (box.width(), box.height())
                if self.gray:
                    pm = self._grayed(pm)
                p.drawPixmap(QRectF(-w / 2, -h / 2, w, h), pm, QRectF(pm.rect()))
            p.restore()
            p.setPen(QPen(QColor(self.theme.border_strong), 1))
            p.setBrush(Qt.NoBrush)
            p.drawRect(box.intersected(paper))
        margin = QPen(QColor(self.theme.accent), 1, Qt.DotLine)
        if usable.width() < paper.width() - 1 or usable.height() < paper.height() - 1:
            p.setPen(margin)
            p.setBrush(Qt.NoBrush)
            p.drawRect(usable)
        p.end()

    @staticmethod
    def _grayed(pm: QPixmap) -> QPixmap:
        from PySide6.QtGui import QImage
        return QPixmap.fromImage(pm.toImage().convertToFormat(QImage.Format_Grayscale8))


class PrintDialog(QDialog):
    def __init__(self, service, render: RenderService, theme: Theme, items: "list[PageItem]", sizes, *,
                 selected: "list[int] | None" = None, current: int = -1, only_selected: bool = False,
                 remembered: "dict | None" = None, devmodes: "dict[str, bytes] | None" = None, parent=None):
        """items – strony w kolejności; sizes(item) – wymiary strony w punktach (bez obrotu elementu);
        selected, current – wiersze zaznaczone i bieżący; remembered – ostatnie ustawienia."""
        super().__init__(parent)
        self.service, self.theme = service, theme
        self.items, self.sizes = items, sizes
        self.selected_rows = [r for r in (selected or []) if 0 <= r < len(items)]
        self.current = current if 0 <= current < len(items) else -1
        self.saved = dict(remembered or {})
        self.devmodes = devmodes if devmodes is not None else {}     # ustawienia sterowników w tej sesji programu
        self.plan: "PrintPlan | None" = None
        self.caps: "Caps | None" = None
        self.devmode: "bytes | None" = None
        self._token = 0
        self._row = 0
        self._rows: "list[int] | None" = None
        self._filling = True                                # okno dopiero powstaje
        self._busy_text = self._fail_text = self.range_error = ""
        self._values: "Values | None" = None                # ustawienia w self.devmode
        self._async = _Async(self)

        self.setWindowTitle(tr("Drukuj"))
        self.setWindowFlag(Qt.WindowContextHelpButtonHint, False)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(26, 22, 26, 20)
        outer.setSpacing(10)
        title = QLabel(tr("Drukuj"))
        title.setObjectName("DialogTitle")
        outer.addWidget(title)
        body = QHBoxLayout()
        body.setSpacing(24)
        outer.addLayout(body, 1)
        body.addWidget(self._build_form(), 1)
        body.addLayout(self._build_preview(render))

        self.message = QLabel("")
        self.message.setObjectName("Hint")
        self.message.setWordWrap(True)
        outer.addWidget(self.message)
        row = QHBoxLayout()
        self.total = QLabel("")
        self.total.setObjectName("Muted")
        row.addWidget(self.total)
        row.addStretch(1)
        cancel = QPushButton(tr("Anuluj"))
        cancel.setFocusPolicy(Qt.TabFocus)
        cancel.clicked.connect(self.reject)
        self.ok = QPushButton(tr("Drukuj"))
        self.ok.setFocusPolicy(Qt.TabFocus)
        self.ok.setProperty("primary", True)
        self.ok.setIcon(icons.icon("printer", theme, color=theme.accent_text))
        self.ok.setDefault(True)
        self.ok.clicked.connect(self._accept)
        row.addWidget(cancel)
        row.addWidget(self.ok)
        outer.addLayout(row)

        self._filling = False
        self.radios["selected" if only_selected and self.selected_rows else "all"].setChecked(True)
        self._set_busy(tr("Szukanie drukarek…"))
        self._async.submit(service.printers, self._printers_ready,
                           lambda _exc: self._set_busy(tr("Nie udało się odczytać listy drukarek.")))
        self._fit()

    # ------------------------------------------------------------- budowa
    def _section(self, text: str) -> QLabel:
        lab = QLabel(text)
        lab.setObjectName("SectionLabel")
        return lab

    def _combo(self, entries=(), slot=None) -> QComboBox:
        c = _Combo()
        c.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        c.setMinimumContentsLength(18)
        for text, data in entries:
            c.addItem(text, data)
        c.currentIndexChanged.connect(slot or self._options_changed)
        return c

    def _build_form(self) -> QWidget:
        form = QWidget()
        g = QGridLayout(form)
        g.setContentsMargins(0, 0, 8, 0)
        g.setHorizontalSpacing(14)
        g.setVerticalSpacing(8)
        g.setColumnStretch(1, 1)
        row = 0

        def add(label: str, *widgets) -> QLabel:
            nonlocal row
            lab = QLabel(label)
            lab.setBuddy(widgets[0])                        # nazwa pola dla czytników ekranu
            g.addWidget(lab, row, 0)
            if len(widgets) == 1:
                g.addWidget(widgets[0], row, 1)
            else:
                h = QHBoxLayout()
                h.setSpacing(10)
                for w in widgets:
                    h.addWidget(w)
                h.addStretch(1)
                g.addLayout(h, row, 1)
            row += 1
            return lab

        def section(text: str) -> None:
            nonlocal row
            g.addWidget(self._section(text), row, 0, 1, 2, Qt.AlignBottom)
            g.setRowMinimumHeight(row, 32)
            row += 1

        self.printer = self._combo(slot=self._printer_changed)
        add(tr("Drukarka:"), self.printer)
        self.more = QPushButton(tr("Inne opcje drukarki…"))
        self.more.setFocusPolicy(Qt.TabFocus)
        self.more.clicked.connect(self._properties)
        holder = QHBoxLayout()
        holder.addWidget(self.more)
        holder.addStretch(1)
        g.addLayout(holder, row, 1)
        row += 1
        self.copies = _Spin()
        self.copies.setRange(1, MAX_COPIES)
        self.copies.setMinimumWidth(90)
        self.copies.lineEdit().setTextMargins(7, 0, 0, 0)
        self.copies.valueChanged.connect(self._copies_changed)
        self.collate = QCheckBox(tr("Układaj kompletami"))
        self.collate.setChecked(True)
        add(tr("Kopie:"), self.copies, self.collate)

        section(i18n.upper(tr("Strony")))
        self.group = QButtonGroup(self)
        self.radios: "dict[str, QRadioButton]" = {}
        n = len(self.items)
        for key, text in (("all", tr("Wszystkie ({n})", n=n)),
                          ("selected", tr("Zaznaczone ({n})", n=len(self.selected_rows))),
                          ("current", tr("Bieżąca (nr {n})", n=self.current + 1)),
                          ("range", tr("Numery:"))):
            rb = QRadioButton(text)
            rb.setFocusPolicy(Qt.TabFocus)
            self.group.addButton(rb)
            self.radios[key] = rb
            rb.toggled.connect(self._pages_changed)
            if key == "range":
                self.range = QLineEdit()
                self.range.setAccessibleName(text)
                self.range.setPlaceholderText(tr("np. 1-3, 4-10, 11-"))
                self.range.textChanged.connect(lambda: self.radios["range"].setChecked(True))
                self.range.textChanged.connect(self._pages_changed)
                self.range.installEventFilter(self)
                g.addWidget(rb, row, 0)
                g.addWidget(self.range, row, 1)
            else:
                g.addWidget(rb, row, 0, 1, 2)
            row += 1
        self.radios["selected"].setVisible(bool(self.selected_rows))
        self.radios["current"].setVisible(self.current >= 0 and n > 1 and self.selected_rows != [self.current])

        section(i18n.upper(tr("Układ")))
        self.paper = self._combo(slot=self._device_changed)
        add(tr("Papier:"), self.paper)
        self.orientation = self._combo(((tr("Automatycznie"), printing.AUTO), (tr("Pionowo"), printing.PORTRAIT),
                                        (tr("Poziomo"), printing.LANDSCAPE)))
        add(tr("Orientacja:"), self.orientation)
        self.scale = self._combo(((tr("Zmniejsz zbyt duże strony"), printing.SHRINK),
                                  (tr("Dopasuj do papieru"), printing.FIT),
                                  (tr("Rozmiar rzeczywisty (100%)"), printing.ACTUAL)))
        self._choose(self.scale, self.saved.get("scale"))
        add(tr("Rozmiar:"), self.scale)
        self.duplex = self._combo(((tr("Jednostronnie"), printing.SIMPLEX),
                                   (tr("Dwustronnie, dłuższa krawędź"), printing.LONG_EDGE),
                                   (tr("Dwustronnie, krótsza krawędź"), printing.SHORT_EDGE)))
        self.duplex_label = add(tr("Strony kartki:"), self.duplex)
        self.color = self._combo(((tr("Kolorowo"), True), (tr("Odcienie szarości"), False)))
        add(tr("Kolor:"), self.color)
        self.quality = self._combo(((tr("Wysoka (600 dpi)"), 600), (tr("Standardowa (300 dpi)"), 300)))
        self._choose(self.quality, self.saved.get("dpi"))
        add(tr("Jakość:"), self.quality)
        g.setRowStretch(row, 1)

        scroll = QScrollArea()
        scroll.setWidget(form)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll.setMinimumWidth(form.minimumSizeHint().width() + scroll.verticalScrollBar().sizeHint().width())
        scroll.setMinimumHeight(160)
        self._form, self._scroll = form, scroll
        return scroll

    def _build_preview(self, render: RenderService) -> QVBoxLayout:
        v = QVBoxLayout()
        v.setSpacing(6)
        self.view = PaperView(render, self.theme)
        v.addWidget(self.view, 1)
        nav = QHBoxLayout()
        nav.addStretch(1)
        self.prev = self._nav("chevron-left", tr("Poprzednia strona"), -1)
        self.where = QLabel("")
        self.where.setObjectName("Muted")
        self.where.setAlignment(Qt.AlignCenter)
        self.where.setMinimumWidth(84)
        self.next = self._nav("chevron-right", tr("Następna strona"), 1)
        for w in (self.prev, self.where, self.next):
            nav.addWidget(w)
        nav.addStretch(1)
        v.addLayout(nav)
        return v

    def _nav(self, icon_name: str, tip: str, step: int) -> QToolButton:
        b = QToolButton()
        b.setIcon(icons.icon(icon_name, self.theme))
        b.setIconSize(QSize(18, 18))
        b.setAutoRaise(True)
        b.setToolTip(tip)
        b.setAccessibleName(tip)
        b.clicked.connect(lambda: self._step(step))
        return b

    def _fit(self) -> None:
        scr = (self.parent().screen() if self.parent() is not None else QApplication.primaryScreen()).availableGeometry()
        need = self._form.sizeHint().height() + 190
        self.setMaximumSize(scr.width(), scr.height() - 40)
        self.resize(min(scr.width() - 20, max(800, self.sizeHint().width())), min(scr.height() - 60, max(560, need)))

    @staticmethod
    def _choose(combo: QComboBox, value) -> None:
        i = combo.findData(value)
        if i >= 0:
            combo.setCurrentIndex(i)

    # ----------------------------------------------------------- drukarka
    def _set_busy(self, text: str) -> None:
        self._busy_text, self._fail_text = text, ""
        for w in (self.more, self.paper, self.duplex, self.color):
            w.setEnabled(False)
        self._refresh()

    def _printers_ready(self, found) -> None:
        self._filling = True
        for name, default in found:
            self.printer.addItem(tr("{name} (domyślna)", name=name) if default else name, name)
        self._filling = False
        if not found:
            self._set_busy(tr("Brak drukarek. Dodaj drukarkę w ustawieniach Windows."))
            return
        i = max(0, self.printer.findData(self.saved.get("printer")))
        if i != self.printer.currentIndex():
            self.printer.setCurrentIndex(i)
        else:
            self._printer_changed()

    def _printer_changed(self, *_a) -> None:
        if self._filling:
            return
        name = self.printer.currentData()
        self._token += 1
        token = self._token
        self.caps = self.devmode = self._values = None
        self._set_busy(tr("Odczytywanie ustawień drukarki…"))
        known = self.devmodes.get(name)
        changes = {} if known else self._remembered_changes()

        def stale() -> bool:                                # wybrano inną – ta może nie odpowiadać
            return token != self._token

        def ask():
            caps = self.service.caps(name, stale)
            changes_ = {k: v for k, v in changes.items() if k != "duplex" or caps.duplex}
            return token, caps, self.service.setup(name, known, changes_, stale)

        self._async.submit(ask, self._printer_ready, lambda exc: self._failed(exc) if token == self._token else None)

    def _remembered_changes(self) -> dict:
        out = {}
        if self.saved.get("duplex") in (printing.SIMPLEX, printing.LONG_EDGE, printing.SHORT_EDGE):
            out["duplex"] = self.saved["duplex"]
        if self.saved.get("gray"):
            out["color"] = False
        return out

    def _printer_ready(self, result) -> None:
        token, caps, setup = result
        if token != self._token:
            return
        self.caps = caps
        for w in (self.duplex, self.duplex_label):
            w.setVisible(caps.duplex)
        self._apply_setup(setup, all_values=True)
        if self.focusWidget() in (None, self._scroll):
            self.ok.setFocus()

    def _enable(self) -> None:
        self._busy_text = self._fail_text = ""
        for w in (self.more, self.paper, self.duplex):
            w.setEnabled(True)
        self.color.setEnabled(bool(self.caps and self.caps.color))

    def _show_paper(self) -> None:
        """Lista papierów z zaznaczonym bieżącym – także spoza listy sterownika (wymiary własne)."""
        v, d = self._values, self.view.device
        self.paper.clear()
        for p in self.caps.papers:
            self.paper.addItem(p.name, p.id)
        if self.paper.findData(v.paper) < 0:
            w, h = sorted((d.paper_w / d.dpi_x * 25.4, d.paper_h / d.dpi_y * 25.4))
            self.paper.insertItem(0, tr("Własny ({w} × {h} mm)", w=round(w), h=round(h)), v.paper)
        self._choose(self.paper, v.paper)

    def _apply_setup(self, setup, all_values: bool = False) -> None:
        self.devmode, self._values = setup.devmode, setup.values
        self.view.device = setup.device
        self._enable()
        if all_values:
            v = setup.values
            self._filling = True
            self._show_paper()
            self._choose(self.duplex, v.duplex if self.caps and self.caps.duplex else printing.SIMPLEX)
            self._choose(self.color, bool(v.color and self.caps and self.caps.color))
            self._filling = False
        self._options_changed()

    def _failed(self, exc: Exception) -> None:
        if isinstance(exc, PrintCancelled):
            return
        text = error_text(exc, self.printer.currentData() or "")
        if self.devmode is None:
            self._set_busy(text)
            return
        self._enable()                                      # poprzednie ustawienia dalej działają
        self._filling = True
        self._choose(self.paper, self._values.paper)
        self._filling = False
        self._fail_text = text
        self._refresh()

    def _changes(self) -> dict:
        """Zmiany względem DEVMODE, wybrane w tym oknie (bez kopii). Papier tylko inny niż w DEVMODE – tam mogą być
        wymiary własne, których sam numer papieru nie zawiera."""
        out = {}
        if self._values is not None and self.paper.currentData() not in (None, self._values.paper):
            out["paper"] = self.paper.currentData()
        if self.caps is not None and self.caps.duplex:
            out["duplex"] = self.duplex.currentData()
        if self.caps is not None and self.caps.color:
            out["color"] = self.color.currentData()
        if self.orientation.currentData() != printing.AUTO:
            out["landscape"] = self.orientation.currentData() == printing.LANDSCAPE
        return out

    def _device_changed(self, *_a) -> None:
        """Inny papier – nowe wymiary i marginesy od sterownika."""
        if self._filling or self.devmode is None:
            return
        self._token += 1
        token, name, dm, changes = self._token, self.printer.currentData(), self.devmode, self._changes()
        self._async.submit(lambda: (token, self.service.setup(name, dm, changes, lambda: token != self._token)),
                           lambda r: self._apply_setup(r[1]) if r[0] == self._token else None,
                           lambda exc: self._failed(exc) if token == self._token else None)

    def _properties(self) -> None:
        if self.devmode is None:
            return
        self._token += 1
        token, name, dm, hwnd = self._token, self.printer.currentData(), self.devmode, int(self.winId())
        changes = {**self._changes(), **self._copy_changes()[0]}
        self.setEnabled(False)

        def ask():
            before = self.service.setup(name, dm, changes)
            return before, self.service.properties(name, before.devmode, hwnd)

        def done(result) -> None:
            self._unlock()
            before, setup = result
            if setup is None or token != self._token:
                return
            self.devmodes[name] = setup.devmode
            self._filling = True
            v = setup.values
            self.copies.setValue(max(1, min(v.copies, MAX_COPIES)) if v.copies > 1 else self.copies.value())
            if v.copies > 1:
                self.collate.setChecked(v.collate)
            if v.landscape != before.values.landscape:      # orientacja zmieniona w oknie sterownika
                self._choose(self.orientation, printing.LANDSCAPE if setup.device.wide else printing.PORTRAIT)
            self._filling = False
            self._apply_setup(setup, all_values=True)

        def failed(exc) -> None:
            self._unlock()
            self._failed(exc)

        self._async.submit(ask, done, failed)

    def _unlock(self) -> None:
        self.setEnabled(True)
        try:                                                # okno sterownika mogło zostawić je wyłączone
            import ctypes
            ctypes.WinDLL("user32").EnableWindow(ctypes.c_void_p(int(self.winId())), True)
        except Exception:
            pass
        self.activateWindow()

    # -------------------------------------------------------------- strony
    def eventFilter(self, obj, ev):
        # kliknięcie w pole; klawisz Tab tylko przez nie przechodzi
        if obj is self.range and ev.type() == QEvent.FocusIn and ev.reason() == Qt.MouseFocusReason:
            self.radios["range"].setChecked(True)
        return super().eventFilter(obj, ev)

    def rows(self) -> "list[int] | None":
        """Wybrane wiersze; None = błąd w numerach."""
        self.range_error = ""
        if self.radios["selected"].isChecked():
            return list(self.selected_rows)
        if self.radios["current"].isChecked():
            return [self.current]
        if self.radios["range"].isChecked():
            try:
                return pdfcore.parse_pages(self.range.text(), len(self.items))
            except RangeError as exc:
                self.range_error = str(exc) if self.range.text().strip() else ""
                return None
        return list(range(len(self.items)))

    def _pages_changed(self, *_a) -> None:
        if self._filling:
            return
        self._rows = self.rows()
        if self._rows is not None:
            self._row = min(self._row, max(0, len(self._rows) - 1))
        set_prop(self.range, "error", bool(self.range_error))
        self._refresh()

    def _step(self, d: int) -> None:
        if self._rows:
            self._row = max(0, min(len(self._rows) - 1, self._row + d))
            self._refresh()

    def _copies_changed(self, *_a) -> None:
        self._refresh()

    def _options_changed(self, *_a) -> None:
        self._refresh()

    def _refresh(self) -> None:
        if self._filling:
            return
        rows = self._rows
        ready = self.devmode is not None and bool(rows)
        self.ok.setEnabled(ready)
        self.collate.setEnabled(self.copies.value() > 1)
        v = self.view
        v.scale, v.orientation = self.scale.currentData(), self.orientation.currentData()
        v.gray = self.color.currentData() is False
        n = len(rows or [])
        if rows:
            item = self.items[rows[self._row]]
            v.show_item(item, self.sizes(item))
            self.where.setText(f"{self._row + 1} / {n}")
        else:
            v.show_item(None, (595.0, 842.0))
            self.where.setText("–")
        self.prev.setEnabled(bool(rows) and self._row > 0)
        self.next.setEnabled(bool(rows) and self._row < n - 1)
        double = self.caps is not None and self.caps.duplex and self.duplex.currentData() != printing.SIMPLEX
        text = ""
        if rows:
            copies = self.copies.value()
            text = ntr(n, "{n} strona", "{n} strony", "{n} stron")
            k = printing.sheets(n, double) * copies
            text += " · " + ntr(k, "{n} kartka", "{n} kartki", "{n} kartek")
        self.total.setText(text)
        note = self._busy_text or self._fail_text or self.range_error
        if not note and self.caps is not None and self.caps.to_file:
            note = tr("Ta drukarka tworzy plik z obrazami stron. Aby zachować tekst, użyj „{button}”.", button=tr("Zapisz PDF"))
        self.message.setObjectName("ErrorText" if note and note in (self._fail_text, self.range_error) else "Hint")
        self.message.style().polish(self.message)
        self.message.setText(note)
        self.message.setVisible(bool(note))

    # ------------------------------------------------------------- wynik
    def _copy_changes(self) -> "tuple[dict, int]":
        """(zmiany w DEVMODE, ile razy powtórzyć w programie)"""
        n, collate, c = self.copies.value(), self.collate.isChecked(), self.caps
        if n > 1 and c is not None and c.copies >= n and (c.collate or not collate):
            return {"copies": n, "collate": collate}, 1
        return {"copies": 1}, n

    def settings(self) -> dict:
        return {"printer": self.printer.currentData() or "", "scale": self.scale.currentData(),
                "dpi": self.quality.currentData(),
                # drukarka bez koloru nie zmienia ustawienia innych
                "gray": self.color.currentData() is False if self.caps is not None and self.caps.color
                else bool(self.saved.get("gray")),
                "duplex": self.duplex.currentData() if self.caps is not None and self.caps.duplex
                else self.saved.get("duplex", printing.SIMPLEX)}

    def _accept(self) -> None:
        rows = self.rows()
        if not rows or self.devmode is None:
            return
        copy_changes, repeat = self._copy_changes()
        self.plan = PrintPlan([self.items[r] for r in rows], self.printer.currentData(), self.devmode,
                              {**self._changes(), **copy_changes}, repeat, self.collate.isChecked(),
                              self.scale.currentData(), self.orientation.currentData(),
                              self.color.currentData() is False, self.quality.currentData(), self.caps.to_file)
        self.accept()

    def done(self, result: int) -> None:
        self._async.close()
        if result != QDialog.Accepted:
            self.service.interrupt()                        # nie czeka na drukarkę sieciową
        self.view.render_.cancel_previews(self.view)
        super().done(result)

    def showEvent(self, e) -> None:
        super().showEvent(e)
        apply_titlebar(self, self.theme)
