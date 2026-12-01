"""Okno edycji stron: dopisywanie tekstu, obrazów, figur, znaku wodnego i podpisu."""
from __future__ import annotations

import json
import os
import time
from dataclasses import replace

from PySide6.QtCore import QByteArray, QEventLoop, QMimeData, QPoint, QSize, Qt, QTimer
from PySide6.QtGui import QGuiApplication, QIcon, QImage, QKeySequence, QShortcut
from PySide6.QtWidgets import (QApplication, QDialog, QFileDialog, QFrame, QHBoxLayout, QInputDialog, QLineEdit, QMenu,
                               QMessageBox, QPushButton, QToolButton, QVBoxLayout, QWidget, QWidgetAction)

from .. import APP_NAME, icons, pdfcore
from ..i18n import keys, tr
from ..pdfcore import FITZ_LOCK, PageItem, PdfError
from ..preview import PreviewEntry, PreviewPanel
from ..theme import Theme
from ..widgets import BusyOverlay, apply_titlebar, set_prop
from . import signature, typeset
from .canvas import SELECT, EditView, plain
from .objects import ARROW, ELLIPSE, IMAGE, INK, LINE, RECT, TEXT, WATERMARK, Obj, from_json, new_id
from .props import KIND_NAMES, Props
from .session import PageError, Session
from .watermark import WatermarkDialog

FIGURES = ((RECT, "square"), (ELLIPSE, "circle"), (LINE, "slash"), (ARROW, "move-up-right"), (INK, "pencil"))
MARK = "application/x-sompdf-objects"
PART = 0.6                                                  # nowy obraz zajmuje najwyżej taką część strony
_token = os.urandom(16)                                     # w schowku: obiekty skopiowane w tym programie
_clipboard: "list[tuple[Obj, object]]" = []                 # skopiowane obiekty i zasoby ich obrazów


STYLE_FIELDS = {"font": str, "size": float, "bold": bool, "italic": bool, "underline": bool, "spacing": float, "color": str,
                "stroke": str, "width": float, "dash": str, "fill": str, "opacity": float, "align": str}


def default_styles(rtl: bool) -> "dict[str, Obj]":
    text = Obj(TEXT, 0, 0, 1, 1, size=14.0, font="", align="right" if rtl else "left")
    figures = {k: Obj(k, 0, 0, 1, 1) for k in (RECT, ELLIPSE, LINE, ARROW)}
    return {TEXT: text, **figures, INK: Obj(INK, 0, 0, 1, 1, stroke="#203080", width=2.0)}


def load_styles(styles: "dict[str, Obj]", data: str) -> "dict[str, Obj]":
    """Wygląd zapamiętany z poprzedniej edycji (błędne wpisy pomijamy)."""
    try:
        saved = json.loads(data or "{}")
        for kind, values in saved.items():
            kw = {k: STYLE_FIELDS[k](v) for k, v in values.items() if k in STYLE_FIELDS}
            o = from_json(json.dumps({"m": [1, 0, 0, 1, 0, 0], "o": {"kind": kind, "x": 0, "y": 0, "w": 1, "h": 1, **kw}}),
                          (1.0, 0.0, 0.0, 1.0, 0.0, 0.0))
            if kind in styles and o is not None and (not o.font or typeset.embeddable(o.font)):
                styles[kind] = replace(o, opacity=max(0.05, o.opacity))
    except (AttributeError, TypeError, ValueError):
        pass
    return styles


def dump_styles(styles: "dict[str, Obj]") -> str:
    return json.dumps({k: {f: getattr(o, f) for f in STYLE_FIELDS} for k, o in styles.items()})


class EditorDialog(QDialog):
    def __init__(self, ws, render, theme: Theme, items: "tuple[PageItem, ...]", row: int, loader, parent=None) -> None:
        """loader(ścieżka, pump, cancelled) → SourceDoc do wstawienia jako obraz; None = zrezygnowano."""
        super().__init__(parent)
        self.ws, self.render_, self.theme, self.items, self.loader = ws, render, theme, items, loader
        self.session = Session(ws, render)
        self.row = row
        self.result_pages: "dict[int, int]" = {}
        self._figure = RECT
        self.setWindowTitle(tr("Edycja strony"))
        self.setWindowFlag(Qt.WindowMaximizeButtonHint, True)
        self.setWindowFlag(Qt.WindowContextHelpButtonHint, False)
        self.setModal(True)

        self.view = EditView(render, ws, theme, self.session.images, self)
        self.settings = getattr(parent, "settings", None)
        self.view.styles = default_styles(QApplication.layoutDirection() == Qt.RightToLeft)
        if self.settings is not None:
            load_styles(self.view.styles, self.settings.value("edit/styles", "", type=str))
        self.view.setLayoutDirection(Qt.LeftToRight)
        self.panel = PreviewPanel(render, ws, theme, parent=self, view=self.view)
        self.props = Props(theme, self)
        self._build()
        self.overlay = BusyOverlay(self, theme)
        self.overlay.cancelRequested.connect(self._stop_loading)
        self._cancel = self._busy = False

        self.view.committed.connect(self._committed)
        self.view.selectionChanged.connect(self._refresh)
        self.view.toolChanged.connect(self._tool_changed)
        self.view.filesDropped.connect(lambda paths, at: self._insert_files(paths, at))
        self.view.pasteRequested.connect(self.paste)
        self.view.copyRequested.connect(self.copy)
        self.view.cutRequested.connect(self.cut)
        self.view.watermarkRequested.connect(self._watermark)
        self.view.navigate.connect(self._navigate)
        self.view.setContextMenuPolicy(Qt.CustomContextMenu)
        self.view.customContextMenuRequested.connect(self._menu)
        self.panel.navigateRequested.connect(self._navigate)
        self.view.side = self.props
        self.props.changed.connect(self._props_changed)
        self.props.chosen.connect(self.view.resume_text, Qt.QueuedConnection)
        self.props.command.connect(self._command)
        self.props.unlock.connect(self._unlock)
        self._settle = QTimer(self)
        self._settle.setSingleShot(True)
        self._settle.setInterval(250)
        self._settle.timeout.connect(self._show_under)
        for seq, fn in ((QKeySequence.Undo, self.undo), (QKeySequence("Ctrl+Y"), self.redo),
                        (QKeySequence("Ctrl+Shift+Z"), self.redo), (QKeySequence("Ctrl+Return"), self.accept),
                        (QKeySequence("Ctrl++"), self.view.zoom_in), (QKeySequence("Ctrl+="), self.view.zoom_in),
                        (QKeySequence("Ctrl+-"), self.view.zoom_out), (QKeySequence("Ctrl+0"), self.view.fit_page)):
            QShortcut(seq, self).activated.connect(fn)
        self._check_tool(SELECT)
        self.show_page(row)

    # ------------------------------------------------------------- budowa
    def _build(self) -> None:
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        bar = QFrame()
        bar.setObjectName("Header")
        row = QHBoxLayout(bar)
        row.setContentsMargins(14, 8, 14, 8)
        row.setSpacing(4)
        self.tools: "dict[str, QToolButton]" = {}

        def tool(name: str, icon: str, text: str, tip: str = "", checkable: bool = True) -> QToolButton:
            b = QToolButton()
            b.setObjectName("EditTool")
            b.setIcon(icons.icon(icon, self.theme, size=20))
            b.setIconSize(QSize(20, 20))
            b.setText(text)
            b.setToolTip(tip or text)
            b.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
            b.setCheckable(checkable)
            b.setCursor(Qt.PointingHandCursor)
            b.setFocusPolicy(Qt.TabFocus)
            self.tools[name] = b
            row.addWidget(b)
            return b

        tool(SELECT, "mouse-pointer-2", tr("Zaznacz"), tr("Zaznaczanie i przesuwanie (Esc)")) \
            .clicked.connect(lambda: self.view.set_tool(SELECT))
        tool(TEXT, "type", tr("Tekst"), tr("Dopisz tekst")).clicked.connect(lambda: self.view.set_tool(TEXT))
        tool(IMAGE, "image", tr("Obraz"), tr("Wstaw obraz albo stronę innego pliku"), False).clicked.connect(self._choose_image)
        b = tool("figure", "shapes", tr("Figura"), tr("Prostokąt, elipsa, linia, strzałka, rysunek odręczny"))
        b.setPopupMode(QToolButton.InstantPopup)
        menu = QMenu(b)
        for kind, icon in FIGURES:
            menu.addAction(icons.icon(icon, self.theme), tr(KIND_NAMES[kind])) \
                .triggered.connect(lambda _=False, k=kind: self.view.set_tool(k))
        b.setMenu(menu)
        row.addSpacing(6)
        row.addWidget(self._vdiv())
        row.addSpacing(6)
        tool("watermark", "stamp", tr("Znak wodny"), tr("Znak wodny na wybranych stronach"), False).clicked.connect(self._watermark)
        tool("signature", "signature", tr("Podpis"), tr("Wstaw podpis"), False).clicked.connect(self._signature)
        row.addStretch(1)
        self.btn_undo = self._small("undo-2", f"{tr('Cofnij')} ({keys('Ctrl+Z')})")
        self.btn_redo = self._small("redo-2", f"{tr('Ponów')} ({keys('Ctrl+Y')})")
        self.btn_undo.clicked.connect(self.undo)
        self.btn_redo.clicked.connect(self.redo)
        row.addWidget(self.btn_undo)
        row.addWidget(self.btn_redo)
        row.addSpacing(10)
        self.btn_cancel = QPushButton(tr("Anuluj"))
        self.btn_cancel.setAutoDefault(False)
        self.btn_cancel.clicked.connect(self.reject)
        self.btn_ok = QPushButton(tr("Gotowe"))
        self.btn_ok.setAutoDefault(False)
        self.btn_ok.setToolTip(keys("Ctrl+Enter"))
        set_prop(self.btn_ok, "primary", True)
        self.btn_ok.clicked.connect(self.accept)
        row.addWidget(self.btn_cancel)
        row.addWidget(self.btn_ok)
        lay.addWidget(bar)
        body = QHBoxLayout()
        body.setContentsMargins(16, 14, 16, 14)
        body.setSpacing(14)
        body.addWidget(self.panel, 1)
        body.addWidget(self.props)
        lay.addLayout(body, 1)

    def _vdiv(self) -> QFrame:
        f = QFrame()
        f.setObjectName("VDivider")
        f.setFixedHeight(34)
        return f

    def _small(self, icon: str, tip: str) -> QToolButton:
        b = QToolButton()
        b.setIcon(icons.icon(icon, self.theme))
        b.setIconSize(QSize(18, 18))
        b.setToolTip(tip)
        b.setAccessibleName(tip)
        return b

    def showEvent(self, e) -> None:
        super().showEvent(e)
        apply_titlebar(self, self.theme)
        self.view.setFocus()

    # ------------------------------------------------------------- strony
    @property
    def item(self) -> PageItem:
        return self.items[self.row]

    def show_page(self, row: int, selection=()) -> None:
        self.row = row
        it = self.item
        src = self.ws.source(it.sid)
        objs = self.session.objs(it)
        detail = tr("{name}, s. {page}", name=src.name, page=src.origin(it.page) + 1)
        self._label = (tr("Strona {n} z {count}", n=row + 1, count=len(self.items)), detail)
        self.view.locked = self._locked(it)
        self.view.load(objs, selection)
        self._show_under()
        self.view.locked = self._locked(it)                 # dopiero wyświetlanie mogło pokazać, że strona jest uszkodzona
        if self.view.locked:
            self.view.set_tool(SELECT)
            self.view.select(())
        for b in self.tools.values():
            b.setEnabled(not self.view.locked)
        self._refresh()

    def _show_under(self) -> None:
        it = self.item
        entry = PreviewEntry(it.sid, self.session.shown(it), it.rotation, *self._label)
        self.panel.show_entry(entry, self.row, len(self.items))

    def _navigate(self, delta: int) -> None:
        row = min(max(self.row + delta, 0), len(self.items) - 1)
        if row != self.row:
            self.view.finish_text()
            self.show_page(row)

    # ------------------------------------------------------------- zmiany
    def _committed(self, objs, merge: str) -> None:
        before = [o for o in self.session.objs(self.item) if o.under]
        self.session.set({self.item.uid: tuple(objs)}, merge)
        if [o for o in objs if o.under] != before:
            self._settle.start()
        self._buttons()

    def _refresh(self) -> None:
        if self.view.locked:
            src = self.ws.source(self.item.sid)
            broken = self.session.page(self.item).broken
            self.props.show_locked(tr("Tej strony nie da się zmieniać.") if broken else
                                   tr("Właściciel pliku „{name}” nie pozwala go zmieniać.", name=src.name), not broken)
        else:
            tool = self.view.styles.get(self.view.tool) if not self.view.selected() else None
            self.props.show_objects(self.view.selected(), tool)
        self._buttons()

    def _locked(self, item: PageItem) -> bool:
        src = self.ws.source(item.sid)
        if self.session.page(item).broken:
            return True
        if getattr(src, "edit_unlocked", None) is None:
            src.edit_unlocked = pdfcore.modify_allowed(src)
        return not src.edit_unlocked

    def _unlock(self) -> None:
        src = self.ws.source(self.item.sid)
        text = tr("Właściciel pliku „{name}” nie pozwala go zmieniać. Aby zmieniać strony, podaj hasło właściciela.\n\nHasło:",
                  name=src.name)
        while True:
            pw, ok = QInputDialog.getText(self, tr("Zmiany zablokowane"), text, QLineEdit.Password)
            if not ok:
                return
            if pdfcore.is_owner_password(src, pw):
                src.edit_unlocked = True
                self.show_page(self.row)
                return
            text = tr("To nie jest hasło właściciela pliku „{name}”.\n\nHasło:", name=src.name)

    def _buttons(self) -> None:
        self.btn_undo.setEnabled(self.session.can_undo)
        self.btn_redo.setEnabled(self.session.can_redo)

    def _tool_changed(self, tool: str) -> None:
        if tool in dict(FIGURES):
            self.tools["figure"].setIcon(icons.icon(dict(FIGURES)[tool], self.theme, size=20))
        else:
            self.tools["figure"].setIcon(icons.icon("shapes", self.theme, size=20))
        self._check_tool(tool)
        self._refresh()

    def _check_tool(self, tool: str) -> None:
        for name, b in self.tools.items():
            if b.isCheckable():
                b.setChecked(name == ("figure" if tool in dict(FIGURES) else tool))

    def _props_changed(self, values: dict, merge: str) -> None:
        if "font" in values and not typeset.embeddable(values["font"]):
            QMessageBox.information(self, APP_NAME, tr("Twórca czcionki „{name}” nie pozwala dołączać jej do plików PDF. "
                                                       "Wybierz inną.", name=values["font"]))
            self._refresh()
            return
        if self.view.selected():
            for o in self.view.selected():
                self._remember(o.kind, values)
            self.view.replace_selected(lambda o: replace(o, **values), merge)
        elif self.view.tool in self.view.styles:
            self._remember(self.view.tool, values)
            self._refresh()

    def _remember(self, kind: str, values: dict) -> None:
        """Następny taki obiekt zacznie się od tego samego wyglądu."""
        kept = {k: v for k, v in values.items() if k != "angle"}
        if kind in self.view.styles and kept:
            self.view.styles[kind] = replace(self.view.styles[kind], **kept)

    def _command(self, name: str) -> None:
        self.view.finish_text()
        {"front": lambda: self.view.reorder(True), "back": lambda: self.view.reorder(False),
         "duplicate": self.view.duplicate_selected, "delete": self.view.delete_selected}[name]()
        self.view.setFocus()

    def undo(self) -> None:
        if self._busy:
            return
        self.view.finish_text()
        self._travel(self.session.undo())

    def redo(self) -> None:
        if self._busy:
            return
        self.view.finish_text()
        self._travel(self.session.redo())

    def _travel(self, uid: "int | None") -> None:
        row = next((i for i, it in enumerate(self.items) if it.uid == uid), self.row)
        self.session.stop_merging()
        self.show_page(row, self.view.selection)

    # ------------------------------------------------------------- obrazy i schowek
    def _ask_image(self, parent=None) -> str:
        from ..main_window import _file_filter
        w = self.parent()
        settings = getattr(w, "settings", None)
        start = settings.value("lastDir", "") if settings is not None else ""
        path, _ = QFileDialog.getOpenFileName(parent or self, tr("Wstaw obraz"), start, _file_filter(),
                                              options=QFileDialog.HideNameFilterDetails)
        return path

    def _choose_image(self) -> None:
        path = self._ask_image()
        if path:
            self._insert_files([path])

    def _picked_image(self, parent) -> "tuple[str, float, float] | None":
        path = self._ask_image(parent)
        return self._image_from(path, parent) if path else None

    def _image_from(self, path: str, parent) -> "tuple[str, float, float] | None":
        try:
            return self._load_image(path, parent)
        except PdfError as exc:
            QMessageBox.warning(parent, APP_NAME, str(exc))
        except Exception:                                   # uszkodzony plik – MuPDF i Pillow zgłaszają różne błędy
            QMessageBox.warning(parent, APP_NAME, tr("Nie udało się wstawić pliku „{name}”.", name=os.path.basename(path)))
        return None

    def _picked_picture(self, parent) -> "QImage | None":
        """Obraz podpisu (punkty, nie strona PDF)."""
        got = self._picked_image(parent)
        return self.session.images.view(*got) if got is not None else None

    def _insert_files(self, paths, at=None) -> None:
        for path in paths:
            got = self._image_from(path, self)
            if got is not None:
                x, y = at or self.view.center_point()
                self.place_image(*got, (x, y))
                at = (x + 12.0, y + 12.0)                   # następny plik trochę dalej

    def _load_image(self, path: str, parent) -> "tuple[str, float, float] | None":
        """Wczytuje plik; okno parent czeka wtedy pod nakładką z przyciskiem Anuluj."""
        if self._busy:
            return None
        overlay = self.overlay if parent is self else BusyOverlay(parent, self.theme)
        if overlay is not self.overlay:
            overlay.cancelRequested.connect(self._stop_loading)
        waiting: "list[QWidget]" = []
        started = time.monotonic()
        self._cancel, self._busy = False, True

        def pump() -> None:
            if overlay.isVisible() or self._cancel:
                QApplication.processEvents(QEventLoop.AllEvents, 30)
            else:
                QApplication.processEvents(QEventLoop.ExcludeUserInputEvents, 30)
                if time.monotonic() - started > 0.4:
                    overlay.start(tr("Wczytywanie plików…"), os.path.basename(path))
                    waiting.extend(w for w in parent.findChildren(QWidget, options=Qt.FindDirectChildrenOnly)
                                   if w is not overlay and not w.isWindow() and w.isEnabled())
                    for w in waiting:
                        w.setEnabled(False)
            if not parent.isVisible():
                self._cancel = True

        try:
            src = self.loader(path, pump, lambda: self._cancel)
        finally:
            self._busy = False
            for w in waiting:
                w.setEnabled(True)
            overlay.stop()
            if overlay is not self.overlay:
                overlay.deleteLater()
        if src is None:
            return None
        try:
            with FITZ_LOCK:
                return self.session.images.add_page(src.doc)
        finally:
            src.close()

    def _stop_loading(self) -> None:
        self._cancel = True

    def place_image(self, name: str, w: float, h: float, at=None, **extra) -> None:
        pw, ph = self.view._src_w, self.view._src_h
        turned = self.view.upright
        bw, bh = (ph, pw) if abs(turned) == 90 else (pw, ph)
        k = min(1.0, PART * bw / w, PART * bh / h)
        x, y = at or self.view.center_point()
        o = Obj(IMAGE, x - w * k / 2, y - h * k / 2, w * k, h * k, image=name, angle=turned, **extra)
        self.view.set_tool(SELECT)
        self.view.add(o)
        self.view.setFocus()

    def copy(self) -> None:
        sel = [o for o in self.view.objs if o.id in self.view.selection]
        if not sel:
            return
        res = self.session.images.resources
        _clipboard[:] = [(o, res.get(o.image)) for o in sel]
        mime = QMimeData()
        mime.setData(MARK, QByteArray(_token))
        text = "\n".join(o.text for o in sel if o.kind == TEXT)
        if text:
            mime.setText(text)
        QGuiApplication.clipboard().setMimeData(mime)

    def cut(self) -> None:
        self.copy()
        self.view.delete_selected()

    def paste(self) -> None:
        if self.view.locked:
            return
        mime = QGuiApplication.clipboard().mimeData()
        if mime is None:
            return
        if bytes(mime.data(MARK)) == _token and _clipboard:
            for _, res in _clipboard:
                if res is not None:
                    self.session.images.add(res)
            here = {o.id for o in self.view.objs}
            self.view.paste([o for o, _ in _clipboard], 12.0 if any(o.id in here for o, _ in _clipboard) else 0.0)
        elif mime.hasUrls() and any(u.isLocalFile() for u in mime.urls()):
            self._insert_files([u.toLocalFile() for u in mime.urls() if u.isLocalFile()])
        elif mime.hasImage():
            img = QImage(mime.imageData())
            if not img.isNull():
                self.place_image(*self.session.images.add_image(img))
        elif mime.hasText() and mime.text().strip():
            o = typeset.measured(replace(self.view.styles[TEXT], text=plain(mime.text()).strip(), angle=self.view.upright))
            width = self.view._page_w * PART
            if o.w > width:
                o = typeset.measured(replace(o, w=width, wrap=True))
            x, y = self.view.center_point()
            self.view.add(replace(o, id=new_id()).moved(x - o.center[0], y - o.center[1]))

    def _menu(self, pos) -> None:
        if self.view.editing or self.view.locked:
            return
        m = QMenu(self)
        sel = self.view.selected()

        def add(text, icon, fn, shortcut="", on=True) -> None:
            a = m.addAction(icons.icon(icon, self.theme) if icon else QIcon(), f"{text}\t{keys(shortcut)}" if shortcut else text)
            a.setEnabled(on)
            a.triggered.connect(lambda _=False: fn())

        if len(sel) == 1 and sel[0].role == WATERMARK:
            add(tr("Zmień znak wodny…"), "stamp", self._watermark, "Enter")
            m.addSeparator()
        elif len(sel) == 1 and sel[0].kind == TEXT:
            add(tr("Zmień tekst"), "type", lambda: self.view.begin_text(sel[0]), "Enter")
            m.addSeparator()
        add(tr("Wytnij"), "scissors", self.cut, "Ctrl+X", bool(sel))
        add(tr("Kopiuj"), "copy", self.copy, "Ctrl+C", bool(sel))
        add(tr("Wklej"), "", self.paste, "Ctrl+V")
        m.addSeparator()
        add(tr("Przenieś na wierzch"), "bring-to-front", lambda: self.view.reorder(True), "", bool(sel))
        add(tr("Przenieś na spód"), "send-to-back", lambda: self.view.reorder(False), "", bool(sel))
        m.addSeparator()
        add(tr("Usuń"), "trash-2", self.view.delete_selected, "Del", bool(sel))
        m.exec(self.view.viewport().mapToGlobal(pos))
        m.deleteLater()

    # ------------------------------------------------------------- znak wodny i podpis
    def _watermark(self) -> None:
        self.view.finish_text()
        dlg = WatermarkDialog(self.session, self.ws, self.render_, self.theme, self.items, self.row, self._picked_image,
                              self._locked, self)
        try:
            if dlg.exec() == QDialog.Accepted:
                s = dlg.settings()
                QApplication.setOverrideCursor(Qt.WaitCursor)
                try:
                    changes = {}
                    for row in dlg.pages:
                        it = self.items[row]
                        objs = self.session.objs(it)
                        new = tuple(o for o in objs if o.role != WATERMARK) if dlg.remove else dlg.marked(it, s)
                        if new != objs:
                            changes[it.uid] = new
                    if changes:
                        self.session.set(changes)
                finally:
                    QApplication.restoreOverrideCursor()
        finally:
            dlg.deleteLater()
        self.show_page(self.row)

    def _signature(self) -> None:
        self.view.finish_text()
        have = signature.saved()
        if not have:
            self._new_signature()
            return
        m = QMenu(self)

        def remove(s, row, act) -> None:
            signature.forget(s)
            m.removeAction(act)
            row.hide()
            m.adjustSize()

        for s in have:
            row = signature.SignatureRow(s, self.theme)
            act = QWidgetAction(m)
            act.setDefaultWidget(row)
            row.chosen.connect(lambda s=s: (m.close(), self._place_signature(s)))
            row.removed.connect(lambda s=s, row=row, act=act: remove(s, row, act))
            m.addAction(act)
        m.addSeparator()
        m.addAction(icons.icon("plus", self.theme), tr("Nowy podpis…")).triggered.connect(lambda: self._new_signature())
        b = self.tools["signature"]
        m.exec(b.mapToGlobal(QPoint(0, b.height() + 4)))
        m.deleteLater()
        b.setDown(False)

    def _new_signature(self) -> None:
        dlg = signature.SignatureDialog(self.theme, self._picked_picture, self)
        try:
            if dlg.exec() == QDialog.Accepted and dlg.signature is not None:
                self._place_signature(dlg.signature)
        finally:
            dlg.deleteLater()

    def _place_signature(self, s: "signature.Signature") -> None:
        o = s.obj(self.session.images)
        x, y = self.view.center_point()
        self.view.set_tool(SELECT)
        self.view.add(replace(o, angle=self.view.upright).moved(x - o.center[0], y - o.center[1]))
        self.view.setFocus()

    # ------------------------------------------------------------- koniec
    def keyPressEvent(self, e) -> None:
        if e.key() in (Qt.Key_Escape, Qt.Key_Return, Qt.Key_Enter):
            e.ignore()                                      # Esc tu tylko odkłada narzędzie; okno zamykają przyciski
            return
        super().keyPressEvent(e)

    def done(self, result: int) -> None:
        self._settle.stop()
        super().done(result)

    def accept(self) -> None:
        if self._busy:
            return
        self.view.setFocus()                                # wartość wpisywana właśnie w panelu
        self.view.finish_text()
        started, self._busy = time.monotonic(), True
        QApplication.setOverrideCursor(Qt.WaitCursor)

        def progress(i: int, n: int) -> None:
            if not self.overlay.isVisible() and time.monotonic() - started > 0.4:
                self.overlay.start(tr("Wprowadzanie zmian…"), "", False)
            if self.overlay.isVisible():
                self.overlay.progress(i, n)
            QApplication.processEvents(QEventLoop.ExcludeUserInputEvents)

        error = None
        try:
            self.result_pages = self.session.result(progress)
        except PageError as exc:
            error = exc
        finally:
            self._busy = False
            self.overlay.stop()
            QApplication.restoreOverrideCursor()
        if error is not None:
            row = next((i for i, it in enumerate(self.items) if it.uid == error.uid), self.row)
            self.show_page(row)
            QMessageBox.warning(self, APP_NAME, tr("Nie udało się zmienić strony {n}.\n\n{error}", n=row + 1, error=error))
            return
        self._remember_styles()
        super().accept()

    def _remember_styles(self) -> None:
        if self.settings is not None:
            self.settings.setValue("edit/styles", dump_styles(self.view.styles))

    def reject(self) -> None:
        if self._busy:
            self._cancel = True
            return
        self.view.finish_text()
        if self.session.changed():
            box = QMessageBox(QMessageBox.Question, APP_NAME, tr("Odrzucić zmiany wprowadzone w tym oknie?"),
                              QMessageBox.NoButton, self)
            drop = box.addButton(tr("Odrzuć"), QMessageBox.DestructiveRole)
            stay = box.addButton(tr("Wróć do edycji"), QMessageBox.RejectRole)
            box.setDefaultButton(stay)
            box.exec()
            if box.clickedButton() is not drop:
                return
        self._remember_styles()
        super().reject()
