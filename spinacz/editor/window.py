"""Okno edycji stron: dopisywanie tekstu, obrazów, figur, znaku wodnego i podpisu; zmiany tekstu, obrazów i rysunków strony."""
from __future__ import annotations

import json
import os
import re
import threading
import time
from dataclasses import replace

import pymupdf as fitz
from PySide6.QtCore import QByteArray, QEventLoop, QMimeData, QPoint, QSize, Qt, QTimer
from PySide6.QtGui import QGuiApplication, QIcon, QImage, QKeySequence, QShortcut
from PySide6.QtWidgets import (QApplication, QDialog, QFileDialog, QFrame, QHBoxLayout, QInputDialog, QLineEdit, QMenu,
                               QMessageBox, QPushButton, QToolButton, QVBoxLayout, QWidget, QWidgetAction)

from .. import APP_NAME, icons, pdfcore
from ..edit import annots as A
from ..edit import dom as D
from ..i18n import keys, tr
from ..pdfcore import FITZ_LOCK, PageItem, PdfError
from ..preview import PreviewEntry, PreviewPanel
from ..theme import Theme
from ..widgets import BusyOverlay, apply_titlebar, set_prop
from . import notes as nt, signature, typeset
from .canvas import CONTENT, CROP, NODES, SELECT, EditView, plain
from .note_props import FIELD_NAMES, NoteBox
from .notes import COMMENT, FORM, LINK as HYPERLINK, NOTE_TOOLS
from .objects import (ARROW, ELLIPSE, IMAGE, INK, LINE, PART, RECT, TEXT, WATERMARK, WHOLE, Obj, from_json, new_id,
                      part_scale)
from .props import KIND_NAMES, LineInfo, Props
from .session import PageError, Session
from .watermark import WatermarkDialog, numbers_text

FIGURES = ((RECT, "square"), (ELLIPSE, "circle"), (LINE, "slash"), (ARROW, "move-up-right"), (INK, "pencil"))
MARK = "application/x-sompdf-objects"
SHARE = 0.6                                                 # nowy obraz zajmuje najwyżej taką część strony
_token = os.urandom(16)                                     # w schowku: obiekty skopiowane w tym programie
_clipboard: "list[tuple[Obj, object]]" = []                 # skopiowane obiekty i zasoby ich obrazów
_copied: "list[int | None]" = [None]                        # strona, z której treści są skopiowane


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
        self.layer = self.view.layer
        self.notes = NoteBox(theme)
        self.props.add(self.notes)
        if self.settings is not None:
            self._load_notes_style(self.settings.value("edit/notes", "", type=str))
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
        self.view.modeChanged.connect(self._refresh)
        self.view.refused.connect(self._refuse)
        self.view.unwritable.connect(self._unwritable)
        self.view.navigate.connect(self._navigate)
        self.view.setContextMenuPolicy(Qt.CustomContextMenu)
        self.view.customContextMenuRequested.connect(self._menu)
        self.panel.navigateRequested.connect(self._navigate)
        self.view.side = self.props
        self.props.changed.connect(self._props_changed)
        self.props.chosen.connect(self.view.resume_text, Qt.QueuedConnection)
        self.props.command.connect(self._command)
        self.props.wrapped.connect(self.view.set_wrap)
        self.props.unlock.connect(self._unlock)
        self.layer.text = self._page_text
        self.layer.changed.connect(self._notes_changed)
        self.layer.filled.connect(self._filled)
        self.layer.picked.connect(self._refresh)
        self.notes.edited.connect(self.layer.edit)
        self.notes.styled.connect(self._note_styled)
        self.notes.authored.connect(self._note_author)
        self.notes.removed.connect(self._remove_note)
        self.notes.cleared.connect(self.layer.clear)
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
        tool(CONTENT, "square-dashed-mouse-pointer", tr("Treść"), tr("Zmieniaj tekst, obrazy i rysunki, które są już na stronie")) \
            .clicked.connect(lambda: self.view.set_tool(CONTENT))
        row.addSpacing(6)
        row.addWidget(self._vdiv())
        row.addSpacing(6)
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
        row.addSpacing(6)
        row.addWidget(self._vdiv())
        row.addSpacing(6)
        for name, icon, text, tip in ((HYPERLINK, "link", tr("Odnośnik"), tr("Odnośniki na stronie")),
                                      (COMMENT, "message-square-text", tr("Komentarz"), tr("Zakreślenia i notatki")),
                                      (FORM, "text-cursor-input", tr("Formularz"), tr("Wypełnij pola formularza"))):
            tool(name, icon, text, tip).clicked.connect(lambda _=False, n=name: self.view.set_tool(n))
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
        self._settle.stop()                                 # czekała poprzednia strona
        here = row == self.row and self.view.entry is not None
        self.row = row
        it = self.item
        self.session.current = it.uid
        src = self.ws.source(it.sid)
        objs = self.session.objs(it)
        detail = tr("{name}, s. {page}", name=src.name, page=src.origin(it.page) + 1)
        self._label = (tr("Strona {n} z {count}", n=row + 1, count=len(self.items)), detail)
        self._lock()
        self.view.set_content(self._page_content() if self.view.tool == CONTENT else None)
        self.view.load(objs, selection)
        self.layer.load(self.session.notes(it) if self.layer.active else (), here)
        self._show_under()
        self._lock()                                        # dopiero wyświetlanie mogło pokazać, że strona jest uszkodzona
        if self.view.locked:
            self.view.set_tool(SELECT)
            self.view.select(())
        locked, spared = self._locked(it), self._spared(it)
        for name, b in self.tools.items():
            b.setEnabled(not locked or name in spared)
        self._refresh()

    def _lock(self) -> None:
        self.view.locked = self._locked(self.item) and self.view.tool not in self._spared(self.item)

    def _spared(self, item: PageItem) -> "tuple[str, ...]":
        """Na co pozwala właściciel pliku, który nie pozwala zmieniać treści."""
        if self.session.page(item).broken:
            return ()
        with FITZ_LOCK:
            allowed = self.ws.source(item.sid).doc.permissions
        return ((COMMENT, FORM) if allowed & fitz.PDF_PERM_ANNOTATE else ()) + ((FORM,) if allowed & fitz.PDF_PERM_FORM else ())

    def _show_under(self) -> None:
        self._settle.stop()
        if self._busy:                                      # w drugim wątku powstaje spis treści
            self._settle.start(100)
            return
        self.view.stale = False
        it = self.item
        entry = PreviewEntry(it.sid, self.session.shown(it), it.rotation, *self._label)
        self.panel.show_entry(entry, self.row, len(self.items))

    def _navigate(self, delta: int) -> None:
        row = min(max(self.row + delta, 0), len(self.items) - 1)
        if row != self.row:
            self._finish()
            self.show_page(row)

    def _finish(self) -> None:
        """Kończy rozpoczęte wpisy."""
        self.view.finish_text()
        self.layer.finish()
        self.notes.commit()

    # ------------------------------------------------------------- zmiany
    def _committed(self, objs, merge: str) -> None:
        old = self.session.objs(self.item)
        parts = [o for o in old if o.kind == PART] != [o for o in objs if o.kind == PART]
        if parts:
            try:
                self.session.check(self.item, tuple(objs), bool(merge))
            except Exception:                               # np. napis, który jest też przycięciem, uszkodzona treść
                self._refuse()
                return
        self.session.set({self.item.uid: tuple(objs)}, merge)
        if parts or [o for o in objs if o.under] != [o for o in old if o.under]:
            self.view.stale = True
            self._settle.start(200 if merge else 60)
        self._buttons()

    def _refuse(self) -> None:
        """Zmiana niemożliwa – wszystko zostaje tak, jak było."""
        self.view.load(self.session.objs(self.item), self.view.selection)
        QTimer.singleShot(0, lambda: QMessageBox.information(self, APP_NAME, tr("Tego obiektu nie da się tak zmienić.")))

    # ------------------------------------------------------------- treść strony
    def _page_content(self):
        """Spis obiektów strony; None, gdy nie da się go zrobić. Przy dużej treści okno czeka pod nakładką."""
        it = self.item
        if self._locked(it):
            return None
        page = self.session.page(it)
        if page.content is None and not self._busy:
            try:
                self._wait(lambda: self.session.content(it), tr("Odczytywanie strony…"))
            except Exception:                               # strona może być dowolnie uszkodzona
                return None
        return page.content

    def _wait(self, fn, text: str):
        """Wykonuje fn w osobnym wątku; gdy trwa to dłużej, okno zasłania nakładka."""
        out: dict = {}

        def run() -> None:
            try:
                out["got"] = fn()
            except BaseException as exc:
                out["error"] = exc
        started, self._busy = time.monotonic(), True
        t = threading.Thread(target=run, daemon=True)
        t.start()
        try:
            t.join(0.15)
            while t.is_alive():
                if not self.overlay.isVisible() and time.monotonic() - started > 0.4:
                    self.overlay.start(text, "", False)
                QApplication.processEvents(QEventLoop.ExcludeUserInputEvents, 30)
                t.join(0.02)
        finally:
            self._busy = False
            self.overlay.stop()
        if "error" in out:
            raise out["error"]
        return out.get("got")

    def _start_content(self) -> None:
        content = self._page_content()
        self.view.set_content(content)
        if content is None:
            self.view.set_tool(SELECT)
            QMessageBox.information(self, APP_NAME, tr("Treści tej strony nie da się zmieniać."))

    def _replace_image(self) -> None:
        sel = self.view.selected()
        if len(sel) != 1 or sel[0].kind != PART or sel[0].part.kind != D.IMAGE:
            return
        got = self._picked_image(self)
        o = self.view.part(sel[0].id)
        if got is None or o is None:
            return
        name, w, h = got
        k = min(o.w / w, o.h / h)                           # w tym samym miejscu, z własnymi proporcjami
        cx, cy = o.center
        new = replace(o, x=cx - w * k / 2, y=cy - h * k / 2, w=w * k, h=h * k, part=o.part._replace(image=name, crop=WHOLE))
        self.view.put({o.id: new})
        self.view.selectionChanged.emit()

    def _same_elsewhere(self, o: Obj) -> "list[PageItem]":
        """Pozostałe strony tego samego pliku, na których może być ten sam obraz albo formularz."""
        return [it for it in self.items if it.uid != self.item.uid and it.sid == self.item.sid and not self._locked(it)]

    def _everywhere(self, o: Obj, here: "tuple[Obj, ...] | None" = None) -> None:
        """Ta sama zmiana (albo usunięcie) tego samego obrazu lub formularza na pozostałych stronach; here – nowe obiekty
        bieżącej strony (razem z resztą jako jeden krok)."""
        content = self.session.content(self.item)
        xref, skipped = content.dom.nodes[o.part.node].xref, []
        changes = {} if here is None else {self.item.uid: here}
        pages = self._same_elsewhere(o)
        QApplication.setOverrideCursor(Qt.WaitCursor)
        self._busy = True
        started = time.monotonic()
        try:
            for k, it in enumerate(pages):
                if not self.overlay.isVisible() and time.monotonic() - started > 0.4:
                    self.overlay.start(tr("Wprowadzanie zmian…"), "", False)
                if self.overlay.isVisible():
                    self.overlay.progress(k, len(pages))
                QApplication.processEvents(QEventLoop.ExcludeUserInputEvents)
                try:
                    objs = self.session.objs(it)
                    new = self.session.content(it).alike(o, xref, objs, content)
                    if new != objs:
                        self.session.check(it, new)
                        changes[it.uid] = new
                except Exception:
                    skipped.append(self.items.index(it))
        finally:
            self._busy = False
            self.overlay.stop()
            QApplication.restoreOverrideCursor()
        if changes:
            self.session.set(changes)
            self._buttons()
        if here is not None:
            self.show_page(self.row)
        text = tr("Zmienione strony: {n}", n=len(changes))
        if skipped:
            text += "\n" + tr("Pominięte strony, których nie można zmieniać: {pages}", pages=numbers_text(skipped))
        QMessageBox.information(self, APP_NAME, text)

    def _refresh(self) -> None:
        if self.view.locked:
            src = self.ws.source(self.item.sid)
            broken = self.session.page(self.item).broken
            self.props.show_locked(tr("Tej strony nie da się zmieniać.") if broken else
                                   tr("Właściciel pliku „{name}” nie pozwala go zmieniać.", name=src.name), not broken)
        elif self.layer.active:
            self._show_note()
        else:
            sel = self.view.selected()
            tool = self.view.styles.get(self.view.tool) if not sel else None
            one = sel[0] if len(sel) == 1 and sel[0].kind == PART else None
            c = self.view.content
            self.props.show_objects([self.view.displayed(o) for o in sel], tool, self.view.tool == CONTENT, self.view.mode,
                                    one is not None and one.part.kind == D.PATH and self.view.can_shape(one),
                                    one is not None and self.view.can_open(one),
                                    any(o.kind == PART and not c.same(o) for o in sel), self._line_info(sel))
        self._buttons()

    def _line_info(self, sel) -> "LineInfo | None":
        c = self.view.content
        if not sel or c is None or any(o.kind != PART or o.part.kind != D.TEXT for o in sel):
            return None
        names, sizes = {c.font_name(o) for o in sel}, {round(c.font_size(o), 2) for o in sel}
        foreign, lost = {}, ""
        for o in sel:
            if o.part.text is not None:
                typed = c.typed(o, o.part.text)
                for ch, name in typed.foreign:
                    foreign.setdefault(name, {})[ch] = None
                lost += typed.lost
        return LineInfo(names.pop() if len(names) == 1 else "…", 0.0 if 0.0 in sizes else sizes.pop() if len(sizes) == 1 else c.font_size(sel[0]),
                        len(sel) == 1 and (self.view.editing or c.typable(sel[0])),
                        tuple((name, "".join(chars)) for name, chars in foreign.items()), "".join(dict.fromkeys(lost)), self.view.wrapping())

    def _unwritable(self, lost: str) -> None:
        text = tr("Znaki, których nie da się zapisać: {chars}", chars=" ".join(lost)) if lost else \
            tr("W tym wierszu nie da się zmienić wpisu. Można go przesunąć, usunąć albo zmienić jego wygląd.")
        QTimer.singleShot(0, lambda: QMessageBox.information(self, APP_NAME, text))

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
        self._lock()
        self.layer.load(self.session.notes(self.item) if self.layer.active else ())
        if tool == CONTENT:
            self._start_content()
        else:
            self.view.set_content(None)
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
            if self.view.editing and values.keys() & {"color", "fill"}:       # dotyczy tylko zaznaczonego albo pisanego tekstu
                self.view.color_text(values.get("color") or values["fill"])
                return
            self.view.replace_selected(lambda o: replace(o, **self._fitting(o, values)), merge)
        elif self.view.tool in self.view.styles:
            self._remember(self.view.tool, values)
            self._refresh()

    def _fitting(self, o: Obj, values: dict) -> dict:
        """Wartości z panelu: grubość linii obiektu treści podaje się tak, jak ją widać po przeskalowaniu, a rozmiar wiersza
        to jego skala."""
        if "line_size" in values:
            new = self.view.content.sized(o, values["line_size"])
            return {k: getattr(new, k) for k in "xywh"}
        if o.kind == TEXT and "color" in values:            # cały obiekt w jednym kolorze
            return {**values, "inks": ()}
        if o.kind == PART and "fill" in values:
            return {**values, "part": o.part._replace(inks=())}
        if o.kind == PART and "width" in values:
            return {**values, "width": values["width"] / max(part_scale(o), 1e-6)}
        return values

    def _remember(self, kind: str, values: dict) -> None:
        """Następny taki obiekt zacznie się od tego samego wyglądu."""
        kept = {k: v for k, v in values.items() if k != "angle"}
        if kind in self.view.styles and kept:
            self.view.styles[kind] = replace(self.view.styles[kind], **kept)

    def _command(self, name: str) -> None:
        self.view.finish_text()
        if name in ("edit", "open") and not self.view.selected():      # pusty wpis: wiersza już nie ma
            return
        {"front": lambda: self._reorder(True), "back": lambda: self._reorder(False),
         "duplicate": self.view.duplicate_selected, "delete": self.view.delete_selected,
         "replace": self._replace_image, "restore": self.view.restore_selected,
         "edit": lambda: self.view.begin_line(self.view.selected()[0]),
         "crop": lambda: self.view.set_mode("" if self.view.mode == CROP else CROP),
         "nodes": lambda: self.view.set_mode("" if self.view.mode == NODES else NODES),
         "open": lambda: self.view.open_group(self.view.selected()[0])}[name]()
        self._refresh()
        self.view.setFocus()

    def _reorder(self, to_front: bool) -> None:
        if self._busy:
            return
        # pod treścią może leżeć biała kartka, która zasłoniłaby obiekt
        self.view.reorder(to_front, None if to_front or not self.view.selected() else self._page_content())

    def undo(self) -> None:
        if self._busy:
            return
        self._finish()
        if self.layer.draft is not None:                    # narysowany właśnie odnośnik
            self.layer.select(None)
            return
        self._travel(self.session.undo())

    def redo(self) -> None:
        if self._busy:
            return
        self._finish()
        self._travel(self.session.redo())

    def _travel(self, uid: "int | None") -> None:
        row = next((i for i, it in enumerate(self.items) if it.uid == uid), self.row)
        self.session.stop_merging()
        # ujemne numery to obiekty treści – na innej stronie znaczą coś innego
        self.show_page(row, self.view.selection if row == self.row else tuple(i for i in self.view.selection if i > 0))

    # ------------------------------------------------------------- odnośniki, komentarze, pola
    def _page_text(self) -> "nt.PageText | None":
        entry = self.view.entry
        try:
            with FITZ_LOCK:
                return nt.PageText(self.ws.source(entry.sid).doc[entry.page])
        except Exception:                                   # uszkodzona treść
            return None

    def _notes_changed(self, notes, merge: str) -> None:
        was = {n.id: n for n in self.session.notes(self.item)}
        self.session.set_notes(self.item, notes, merge)
        if any(n.kind != A.LINK and (n.removed or n.id not in was or nt.looks(was[n.id]) != nt.looks(n)) for n in notes):
            self.view.stale = True
            self._settle.start(60)
        self._refresh()

    def _filled(self, note, value: str) -> None:
        self.session.fill(self.items, self.item, note, value)
        self.layer.load(self.session.notes(self.item), True)
        self.view.stale = True
        self._settle.start(60)
        self._refresh()

    def _position(self, target: str) -> "int | None":
        """Numer strony nowego dokumentu, do której prowadzi odnośnik."""
        kind, _, rest = target.partition(":")
        try:
            place = (self.item.sid, int(rest)) if kind == "page" else tuple(map(int, rest.split(":"))) if kind == "to" else ()
        except ValueError:
            return None
        if len(place) == 3:
            for i, it in enumerate(self.items):
                if it.uid == place[2] and it.sid == place[0]:
                    return i + 1
        return next((i + 1 for i, it in enumerate(self.items) if (it.sid, self.ws.source(it.sid).origin(it.page)) == place[:2]), None)

    def _target_of(self, number: int) -> str:
        it = self.items[min(max(number, 1), len(self.items)) - 1]
        return f"to:{it.sid}:{self.ws.source(it.sid).origin(it.page)}:{it.uid}"

    def _show_note(self) -> None:
        tool, n = self.view.tool, self.layer.selected()
        title, hint = "", ""
        if tool == HYPERLINK:
            title = tr("Odnośnik")
            if n is None:
                hint = tr("Narysuj ramkę w miejscu, które ma prowadzić do strony WWW, adresu e-mail albo innej strony.\n\n"
                          "Ramki pokazują odnośniki, które już tu są.")
            elif not n.target:
                hint = tr("Podaj, dokąd prowadzi odnośnik – bez tego ramka zniknie.")
        elif tool == COMMENT:
            title = tr("Komentarz")
            if n is None:
                hint = tr("Kliknij miejsce na stronie.") if self.layer.style == nt.STICKY else \
                    tr("Przeciągnij po tekście strony albo kliknij dwukrotnie słowo.")
        else:
            title = tr("Formularz") if n is None else tr(FIELD_NAMES[n.field.type])
            if n is None and not self.layer.fields():
                hint = tr("Na tej stronie nie ma pól do wypełnienia.")
            elif n is None:
                hint = tr("Kliknij pole i wpisz tekst albo wybierz. Tab – następne pole, spacja – zaznacz.")
                with FITZ_LOCK:
                    if A.calculates(self.ws.source(self.item.sid).doc):
                        hint += "\n\n" + tr("Ten formularz wylicza część pól skryptem. Program skryptów nie uruchamia – sprawdź te pola.")
        self.props.show_note(title, hint)
        self.notes.count, self.notes.target_of = len(self.items), self._target_of
        subtype = n.subtype if n is not None and n.subtype in self.layer.colors else self.layer.style
        self.notes.show_note(tool, n, self.layer.style, self.layer.colors[subtype], self.layer.author,
                             self._position(n.target) if n is not None and n.kind == A.LINK else None)

    def _note_styled(self, style: str, color: str) -> None:
        if style:                                           # co powstanie – zaznaczony komentarz już nie jest potrzebny
            self.layer.style = style
            self.layer.select(None)
        if color:
            n = self.layer.selected()
            self.layer.colors[n.subtype if n is not None and n.subtype in self.layer.colors else self.layer.style] = color
        self._refresh()

    def _note_author(self, author: str) -> None:
        self.layer.author = author

    def _remove_note(self) -> None:
        self.layer.remove()
        self.view.setFocus()

    def _load_notes_style(self, data: str) -> None:
        try:
            saved = json.loads(data or "{}")
            self.layer.author = str(saved.get("author", ""))[:100]
            self.layer.colors.update((k, v) for k, v in saved.get("colors", {}).items()
                                     if k in self.layer.colors and isinstance(v, str) and re.fullmatch("#[0-9A-Fa-f]{6}", v))
            if saved.get("style") in self.layer.colors:
                self.layer.style = saved["style"]
        except (AttributeError, TypeError, ValueError):
            pass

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
        k = min(1.0, SHARE * bw / w, SHARE * bh / h)
        x, y = at or self.view.center_point()
        o = Obj(IMAGE, x - w * k / 2, y - h * k / 2, w * k, h * k, image=name, angle=turned, **extra)
        self.view.set_tool(SELECT)
        self.view.add(o)
        self.view.setFocus()

    def copy(self) -> bool:
        sel = self.view.detached(self.view.selected()) if not self.view.editing else []
        if not sel:
            return False
        res = self.session.images.resources
        _clipboard[:] = [(o, res.get(o.image)) for o in sel]
        _copied[0] = self.item.uid if any(o.kind == PART for o in self.view.selected()) else None
        mime = QMimeData()
        mime.setData(MARK, QByteArray(_token))
        lines = [self.view.content.text(o) if o.kind == PART else o.text for o in self.view.selected()
                 if o.kind == TEXT or o.kind == PART and o.part.kind == D.TEXT]
        text = "\n".join(lines)
        if text:
            mime.setText(text)
        QGuiApplication.clipboard().setMimeData(mime)
        return True

    def cut(self) -> None:
        if self.copy():
            self.view.set_mode("")                          # w trybie węzłów zniknąłby tylko węzeł
            self.view.delete_selected()

    def paste(self) -> None:
        if self.view.locked or self._locked(self.item):
            return
        if self.layer.active:
            self.view.set_tool(SELECT)
        mime = QGuiApplication.clipboard().mimeData()
        if mime is None:
            return
        if bytes(mime.data(MARK)) == _token and _clipboard:
            for _, res in _clipboard:
                if res is not None:
                    self.session.images.add(res)
            here = {o.id for o in self.view.objs}
            near = any(o.id in here for o, _ in _clipboard) or _copied[0] == self.item.uid
            self.view.paste([o for o, _ in _clipboard], 12.0 if near else 0.0)
        elif mime.hasUrls() and any(u.isLocalFile() for u in mime.urls()):
            self._insert_files([u.toLocalFile() for u in mime.urls() if u.isLocalFile()])
        elif mime.hasImage():
            img = QImage(mime.imageData())
            if not img.isNull():
                self.place_image(*self.session.images.add_image(img))
        elif mime.hasText() and mime.text().strip():
            o = typeset.measured(replace(self.view.styles[TEXT], text=plain(mime.text()).strip(), angle=self.view.upright))
            width = self.view._page_w * SHARE
            if o.w > width:
                o = typeset.measured(replace(o, w=width, wrap=True))
            x, y = self.view.center_point()
            self.view.add(replace(o, id=new_id()).moved(x - o.center[0], y - o.center[1]))

    def _remove_everywhere(self, o: Obj) -> None:
        gone = self.view._without(o)
        old = self.session.objs(self.item)
        here = tuple(gone if x.id == o.id else x for x in old) if any(x.id == o.id for x in old) else (gone, *old)
        try:
            self.session.check(self.item, here)
        except Exception:
            self._refuse()
            return
        self._everywhere(gone, here)

    def _menu(self, pos) -> None:
        if self.view.editing or self.view.locked:
            return
        if self.layer.active:
            n = self.layer.selected()
            if n is not None and n.kind != A.FIELD and not n.locked:
                m = QMenu(self)
                m.addAction(icons.icon("trash-2", self.theme), f"{tr('Usuń')}\t{keys('Del')}").triggered.connect(self._remove_note)
                m.exec(self.view.viewport().mapToGlobal(pos))
                m.deleteLater()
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
        one = sel[0] if len(sel) == 1 and sel[0].kind == PART else None
        if one is not None:
            if one.part.kind == D.TEXT:
                add(tr("Zmień tekst"), "type", lambda: self._command("edit"), "Enter", self.view.content.typable(one))
            elif one.part.kind == D.IMAGE:
                add(tr("Zamień obraz…"), "image", self._replace_image)
                add(tr("Przytnij"), "crop", lambda: self._command("crop"), "Enter")
            elif one.part.kind == D.PATH:
                add(tr("Edytuj węzły"), "spline", lambda: self._command("nodes"), "Enter", self.view.can_shape(one))
            elif one.part.kind == D.GROUP:
                add(tr("Otwórz grupę"), "group", lambda: self._command("open"), "Enter", self.view.can_open(one))
            if not self.view.content.same(one):
                add(tr("Przywróć oryginał"), "rotate-ccw", self.view.restore_selected)
            if self.view.content.dom.nodes[one.part.node].xref and any(it.sid == self.item.sid for it in self.items if it is not self.item):
                m.addSeparator()
                if not self.view.content.same(one):
                    add(tr("Zmień tak samo na wszystkich stronach"), "files", lambda: self._everywhere(one))
                add(tr("Usuń ze wszystkich stron"), "trash-2", lambda: self._remove_everywhere(one))
            m.addSeparator()
        add(tr("Wytnij"), "scissors", self.cut, "Ctrl+X", bool(sel))
        add(tr("Kopiuj"), "copy", self.copy, "Ctrl+C", bool(sel))
        add(tr("Wklej"), "", self.paste, "Ctrl+V")
        m.addSeparator()
        add(tr("Przenieś na wierzch"), "bring-to-front", lambda: self._reorder(True), "", bool(sel))
        add(tr("Przenieś na spód"), "send-to-back", lambda: self._reorder(False), "", bool(sel))
        m.addSeparator()
        add(tr("Usuń"), "trash-2", self.view.delete_selected, "Del", bool(sel))
        m.exec(self.view.viewport().mapToGlobal(pos))
        m.deleteLater()

    # ------------------------------------------------------------- znak wodny i podpis
    def _watermark(self) -> None:
        self._finish()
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
        self._finish()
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
        self.view.set_content(None)
        self.session.close()

    def accept(self) -> None:
        if self._busy:
            return
        self.view.setFocus()                                # wartość wpisywana właśnie w panelu
        self._finish()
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
            self.settings.setValue("edit/notes", json.dumps({"author": self.layer.author, "colors": self.layer.colors,
                                                             "style": self.layer.style}))

    def reject(self) -> None:
        if self._busy:
            self._cancel = True
            return
        self._finish()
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
