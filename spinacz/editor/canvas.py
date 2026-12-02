"""Płótno edytora: strona z podglądu (PageView) i dopisane obiekty na wierzchu – zaznaczanie, przesuwanie, uchwyty, rysowanie
i pisanie w miejscu. Narzędzie CONTENT zaznacza też obiekty oryginalnej treści strony (Obj rodzaju PART): rysuje je sama
strona, a w trakcie przeciągania – ich osobny obraz. Płótno nie trzyma historii: każda skończona zmiana to sygnał committed
z nową listą obiektów."""
from __future__ import annotations

import math
from dataclasses import replace

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (QAbstractTextDocumentLayout, QColor, QCursor, QGuiApplication, QImage, QKeySequence, QPainter, QPainterPath,
                           QPalette, QPen, QPolygonF, QTextCharFormat, QTextCursor, QTextDocument, QTransform, qGray)
from PySide6.QtWidgets import QApplication, QGraphicsItem, QGraphicsPolygonItem, QGraphicsTextItem, QGraphicsView, QWidget

from ..edit import dom as D
from ..edit.dom import apply, inverse
from ..edit.paragraph import SOFT
from ..preview import PageView
from . import draw, fallback, nodes, typeset
from .content import MAX_NODES, Content, id_of, node_of, qt_path
from .flowfield import FlowLayout, Row
from .notes import FORM
from .notes_view import NotesLayer
from .objects import (ARROW, ELLIPSE, IMAGE, INK, LINE, LINES, MIN_SIZE, PART, RECT, TEXT, UNKNOWN, WATERMARK, Obj, anchored,
                      cropped, ink, inks, new_id, normalized, part_matrix, part_scale, placed)

SELECT, CONTENT = "select", "content"
TOOLS = (SELECT, CONTENT, TEXT, RECT, ELLIPSE, LINE, ARROW, INK)
PICKING = (SELECT, CONTENT)                                 # narzędzia do zaznaczania
NODES, CROP = "nodes", "crop"                               # sposoby pracy nad jednym obiektem treści
HANDLE = 9                                                  # px
REACH = 6                                                   # px – jak blisko trzeba trafić
PAD = 3                                                     # px – ramka wiersza tekstu poza literami
TURN = 26                                                   # px – odległość uchwytu obrotu
FRAME = "#3B73B9"                                           # kartka jest biała w obu motywach
SNAP = 6                                                    # px
MAX_TEXT = 20000
CARET = (2.0, 4.0)                                          # px – grubość kursora pisania: przy małym i przy dużym piśmie
MAX_LINE = 2000                                             # znaków w wierszu strony
MANY = 24                                                   # więcej naraz wyjętych z treści – jeden wspólny obiekt
PASTE_STEP = 12.0                                           # pt
BOX = ((0, 0), (.5, 0), (1, 0), (1, .5), (1, 1), (.5, 1), (0, 1), (0, .5))


def plain(text: str) -> str:
    """Tekst bez znaków sterujących (tabulator → odstępy)."""
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\t", "    ")
    return "".join(c for c in text if c == "\n" or c >= " ")[:MAX_TEXT]


def evened(text: str, colors: "list[str]") -> "tuple[str, list[str]]":
    """Cały wpis w jednym własnym kolorze to kolor całego obiektu: (ten kolor, kolory znaków)."""
    found = {c for ch, c in zip(text, colors) if ch.strip()}
    one = found.pop() if len(found) == 1 else ""
    return (one, []) if one else ("", colors)


def caret_width(height: float) -> float:
    return min(CARET[1], max(CARET[0], height / 20))


def opposite(c: QColor) -> QColor:
    """Kolor odwrotny; dla średnich szarości, które są do swojego odwrotnego podobne – czarny albo biały."""
    out = QColor(255 - c.red(), 255 - c.green(), 255 - c.blue())
    if abs(qGray(out.rgb()) - qGray(c.rgb())) >= 90:
        return out
    return QColor("#000000" if qGray(c.rgb()) >= 128 else "#FFFFFF")


def in_line(text: str) -> str:
    """Wpis jednego wiersza: każdy odstęp to spacja, znaki bez szerokości znikają."""
    return "".join(" " if c.isspace() and c != "\xa0" else c for c in text if c not in "\u200b\ufeff")


def in_paragraph(text: str) -> str:
    """Wpis akapitu: koniec wiersza zostaje."""
    return "\n".join(map(in_line, text.split("\n")))


def written(d: QTextDocument) -> str:
    """Wpisany tekst; toPlainText() zamieniłoby twarde spacje na zwykłe."""
    return d.toRawText().replace("\u2029", "\n").replace("\u2028", "\n").replace("\ufdd0", "").replace("\ufdd1", "")


def fragments(d: QTextDocument):
    """Kolejne kawałki o jednym wyglądzie: (miejsce, tekst, wygląd)."""
    block = d.begin()
    while block.isValid():
        it = block.begin()
        while not it.atEnd():
            x = it.fragment()
            yield x.position(), x.text(), x.charFormat()
            it += 1
        block = block.next()


def tints(d: QTextDocument) -> "list[str]":
    """Własny kolor każdego znaku z written() ("" – taki jak całości)."""
    out: "list[str]" = []
    at = 0                                                  # w jednostkach Qt
    for pos, text, ch in fragments(d):
        if pos > at:                                        # końce akapitów
            out += [out[-1] if out else ""] * (pos - at)
        at = pos + typeset.utf16(text)
        out += [ch.property(typeset.INK) or ""] * sum(c not in "\ufdd0\ufdd1" for c in text)
    return out + [""] * (len(written(d)) - len(out))


class _TextItem(QGraphicsTextItem):
    """Pole tekstowe na płótnie (układ ten sam co w pliku)."""
    left = Signal()

    def __init__(self, view: "EditView") -> None:
        super().__init__()
        self.view = view
        self.setZValue(60)
        self.setTextInteractionFlags(Qt.TextEditorInteraction)
        self.setFlag(QGraphicsItem.ItemIsFocusable, True)

    def keyPressEvent(self, e) -> None:
        if e.key() == Qt.Key_Escape or self.view.look is not None and not self.view.breaking and e.key() in (Qt.Key_Return, Qt.Key_Enter):
            self.view.finish_text()
            self.view.setFocus()
            e.accept()
            return
        if e.matches(QKeySequence.Copy) or e.matches(QKeySequence.Cut):      # sam tekst: na płótnie jest powiększony
            c = self.textCursor()
            if c.hasSelection():
                QGuiApplication.clipboard().setText(c.selectedText().replace("\u2029", "\n").replace("\u2028", "\n").replace(SOFT, ""))
                if e.matches(QKeySequence.Cut):
                    c.removeSelectedText()
            e.accept()
            return
        if e.matches(QKeySequence.Paste):                   # sam tekst, bez cudzego formatowania
            self.insert(QGuiApplication.clipboard().text())
            e.accept()
            return
        super().keyPressEvent(e)

    def paint(self, p, option, widget=None) -> None:
        """Nic: pole rysuje płótno (draw), bo dopisane obiekty rysują się nad całą sceną i by je zasłoniły."""

    def draw(self, p: QPainter) -> None:
        """Sam tekst i zaznaczenie; kursor rysuje płótno (wbudowany ma choćby włosową kreskę, a ramka fokusu by go zasłoniła)."""
        ctx = QAbstractTextDocumentLayout.PaintContext()
        ctx.palette = QApplication.palette()
        c = self.textCursor()
        if c.hasSelection():
            group = QPalette.Active if self.hasFocus() else QPalette.Inactive
            look = QTextCharFormat()
            look.setBackground(ctx.palette.brush(group, QPalette.Highlight))
            look.setForeground(ctx.palette.brush(group, QPalette.HighlightedText))
            part = QAbstractTextDocumentLayout.Selection()
            part.cursor, part.format = c, look
            ctx.selections = [part]
        p.save()
        p.setTransform(self.sceneTransform(), True)
        p.setOpacity(p.opacity() * self.opacity())
        self.document().documentLayout().draw(p, ctx)
        p.restore()

    def sceneEvent(self, e) -> bool:
        out = super().sceneEvent(e)
        self.view.caret_moved()
        return out

    def insert(self, text: str) -> None:
        text = plain(text)
        if self.view.look is not None:
            room = (MAX_TEXT if self.view.flowing else MAX_LINE) - len(written(self.document())) + len(self.textCursor().selectedText())
            text = (in_paragraph if self.view.breaking else in_line)(text)[:max(0, room)]
        self.textCursor().insertText(text)

    def dropEvent(self, e) -> None:
        if e.mimeData().hasText():
            self.insert(e.mimeData().text())
        e.accept()

    def contextMenuEvent(self, e) -> None:
        e.accept()                                          # menu Qt wkleja z formatowaniem

    def focusOutEvent(self, e) -> None:
        super().focusOutEvent(e)
        side, now = self.view.side, QApplication.focusWidget()
        if side is not None and now is not None and (now is side or side.isAncestorOf(now)):
            return                                          # wygląd pisanego tekstu wybiera się w panelu obok
        # okno z listą czcionek albo menu zabiera fokus tylko na chwilę
        if e.reason() not in (Qt.PopupFocusReason, Qt.ActiveWindowFocusReason, Qt.MenuBarFocusReason, Qt.OtherFocusReason):
            self.left.emit()


class EditView(PageView):
    committed = Signal(object, str)                         # nowe obiekty strony, klucz łączenia zmian ("" = osobny krok)
    selectionChanged = Signal()
    toolChanged = Signal(str)
    filesDropped = Signal(object, object)                   # ścieżki, punkt strony
    pasteRequested = Signal()
    copyRequested = Signal()
    cutRequested = Signal()
    watermarkRequested = Signal()                           # dwuklik na znaku wodnym
    navigate = Signal(int)
    modeChanged = Signal()                                  # węzły, przycinanie, otwarta grupa
    refused = Signal()                                      # tak się tego obiektu zmienić nie da
    unwritable = Signal(str)                                # znaki, których nie dało się zapisać ("" – całego wiersza nie da się poprawić)

    def __init__(self, render, ws, theme, images: draw.Images, parent=None) -> None:
        super().__init__(render, ws, theme, parent)
        self.images = images
        self.objs: "tuple[Obj, ...]" = ()
        self.selection: "tuple[int, ...]" = ()
        self.tool = SELECT
        self.locked = False                                 # tylko podgląd
        self.styles: "dict[str, Obj]" = {}                  # wzór nowego obiektu każdego rodzaju (ustawia okno)
        self._live: "dict[int, Obj]" = {}                   # obiekty w trakcie przeciągania
        self._drag: "dict | None" = None
        self._guides: "list[tuple[float, float, float, float]]" = []
        self._editing: "Obj | None" = None
        self._item: "_TextItem | None" = None
        self._new_text = False
        self.look: "Obj | None" = None                      # poprawiany wiersz strony: wygląd pola, w którym się pisze
        self.wrap = True                                    # poprawia się cały akapit, a nie sam wiersz
        self._opened: "tuple[Obj, int, object] | None" = None    # poprawiany wpis przed zmianami, wybrany wiersz i miejsce kliknięcia
        self._caret, self._caret_on, self._caret_color = None, False, QColor("#000000")
        self._panel_color = ""
        self._caret_timer = QTimer(self)                    # mruganie
        self._caret_timer.timeout.connect(self._blink)
        self._caret_probe = QTimer(self)                    # kolor tła pod kursorem: dopiero po całym zdarzeniu
        self._caret_probe.setSingleShot(True)
        self._caret_probe.timeout.connect(self._sample_caret)
        self._stretch = 1.0                                 # jego szerokość względem czcionki z tego komputera
        self._cover: "QGraphicsPolygonItem | None" = None   # zasłania poprawiany wiersz
        self._panning: "QPointF | None" = None
        self._pan_button = Qt.LeftButton
        self._space = False
        self.side: "QWidget | None" = None                  # panel, którego użycie nie kończy pisania
        self.content: "Content | None" = None               # oryginalne obiekty strony (tylko narzędzie CONTENT)
        self.group: "int | None" = None                     # otwarta grupa
        self.mode = ""                                      # NODES, CROP
        self._node: "int | None" = None                     # zaznaczony węzeł (element ścieżki)
        self._waiting: "dict[int, Obj]" = {}                # przesunięte, a strona jeszcze ich tam nie narysowała
        self._was: "dict[int, Obj]" = {}                    # te same obiekty tam, gdzie strona jeszcze je pokazuje
        self._ghosts: "dict[int, QImage]" = {}
        self._sinking: "set[int]" = set()                   # obiekty pod treścią, których strona jeszcze tam nie pokazuje
        self._index: "tuple[tuple, dict[int, Obj]]" = ((), {})
        self.stale = False                                  # nowa wersja strony jeszcze nie jest zamówiona
        self.layer = NotesLayer(self)                       # odnośniki, komentarze, pola formularza
        self.setDragMode(QGraphicsView.NoDrag)
        self.setViewportUpdateMode(QGraphicsView.FullViewportUpdate)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setMouseTracking(True)
        self.viewport().setMouseTracking(True)
        self.setAcceptDrops(True)

    # ------------------------------------------------------------- układ
    def page_transform(self) -> QTransform:
        """Strona (układ obiektów) → scena (strona obrócona w dokumencie)."""
        w, h = self._src_w, self._src_h
        rot = self.entry.rotation if self.entry else 0
        return {90: QTransform(0, 1, -1, 0, h, 0), 180: QTransform(-1, 0, 0, -1, w, h),
                270: QTransform(0, -1, 1, 0, 0, w)}.get(rot, QTransform())

    def _to_view(self) -> QTransform:
        return self.page_transform() * self.viewportTransform()

    def at(self, pos) -> "tuple[float, float]":
        inv, _ = self._to_view().inverted()
        p = inv.map(QPointF(pos))
        return p.x(), p.y()

    def _px(self) -> float:
        """Punkty strony na piksel ekranu."""
        return 1.0 / max(self.transform().m11(), 1e-6)

    @property
    def upright(self) -> float:
        """Kąt, przy którym nowy obiekt stoi prosto na ekranie."""
        return normalized(-(self.entry.rotation if self.entry else 0))

    def center_point(self) -> "tuple[float, float]":
        """Środek widocznej części strony."""
        x, y = self.at(self.viewport().rect().center())
        return min(max(x, 0.0), self._src_w), min(max(y, 0.0), self._src_h)

    # ------------------------------------------------------------- strona
    def set_entry(self, entry) -> None:
        """Inna wersja tej samej strony: dotychczasowy obraz zostaje, dopóki nie ma nowego."""
        old = self.entry
        src = self.ws.source(entry.sid) if entry is not None else None
        if (src is None or old is None or old.page == entry.page or (old.sid, old.rotation) != (entry.sid, entry.rotation)
                or src.origin(old.page) != src.origin(entry.page) or self.base.pixmap().isNull()):
            self._arrived()
            super().set_entry(entry)
            return
        self.entry = entry
        self.render.cancel_previews(self)
        self._base_job = self._detail_job = 0
        self._base_scale = self._base_req = 0.0
        self._detail_rect = None
        self._request_render()

    def _show_base(self, img, scale: float, provisional: bool = False) -> None:
        super()._show_base(img, scale, provisional)
        if not provisional and not self.stale and not self.detail.isVisible():
            self._arrived()
        self._caret_probe.start()                           # ostry obraz ma pod kursorem inne odcienie niż miniatura

    def _show_detail(self, img, scale: float, clip) -> None:
        super()._show_detail(img, scale, clip)
        if not self.stale:
            self._arrived()
        self._caret_probe.start()

    def _arrived(self) -> None:
        """Strona pokazuje już wszystko tam, gdzie ma być."""
        self._waiting, self._was, self._ghosts, self._sinking = {}, {}, {}, set()
        self.layer.arrived()

    # ------------------------------------------------------------- stan
    def load(self, objs: "tuple[Obj, ...]", selection: "tuple[int, ...]" = ()) -> None:
        self._drop_text()
        self._stop_drag()
        self.objs = objs
        self._arrived()
        self._leave_mode()
        if self.group is not None and not self._group_in_place():
            self.group = None                               # cofnięcie mogło ją przesunąć albo usunąć
            self.modeChanged.emit()
        ids = {o.id for o in objs if o.kind != PART}
        self.select(tuple(i for i in selection if i in ids or self.part(i) is not None), force=True)
        self.viewport().update()

    def set_content(self, content: "Content | None") -> None:
        if content is not self.content:
            self.content, self.group = content, None
            self._leave_mode()
            self._arrived()

    def changed(self) -> "dict[int, Obj]":
        """Obiekty strony (dopisane i zmienione) według id."""
        if self._index[0] is not self.objs:
            self._index = self.objs, {o.id: o for o in self.objs}
        return self._index[1]

    def _group_in_place(self) -> bool:
        if self.content is None:
            return False
        for i in (self.group, *self.content.ancestors(self.group)):
            o = self.changed().get(id_of(i))
            if o is not None and (o.part.removed or part_matrix(o) != (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)):
                return False
        return True

    def part(self, oid: int) -> "Obj | None":
        """Obiekt treści o tym id (zmieniony albo taki, jaki był), jeżeli można go teraz zaznaczyć."""
        i = node_of(oid)
        if i is None or self.content is None or self.tool != CONTENT:
            return None
        o = self.changed().get(oid) or self.content.obj(i)
        return o if o is not None and not o.part.removed else None

    def selected(self) -> "list[Obj]":
        """Zaznaczone, od leżących najniżej."""
        if self._editing is not None:
            return [self._editing]
        ids = set(self.selection)
        own = [o for o in self.objs if o.id in ids and o.kind != PART]
        parts = sorted((o for o in map(self.part, self.selection) if o is not None), key=lambda o: o.part.node)
        return [o for o in own if o.under] + parts + [o for o in own if not o.under] if parts else own

    def select(self, ids, force: bool = False) -> None:
        ids = tuple(ids)
        if ids != self.selection or force:
            if ids != self.selection:
                self._leave_mode()
            self.selection = ids
            self.selectionChanged.emit()
            self.viewport().update()

    def _stop_drag(self) -> None:
        self._live, self._drag, self._guides = {}, None, []

    def set_tool(self, tool: str) -> None:
        self.finish_text()
        self._stop_drag()
        if tool != self.tool:
            if self.layer.active:
                self.layer.left()
            if CONTENT in (tool, self.tool):
                self.group = None
                self.select(i for i in self.selection if i > 0 and tool in PICKING)
            self.tool = tool
            if tool not in PICKING:
                self.select(())
            self.toolChanged.emit(tool)
        self._update_cursor()

    def commit(self, objs, merge: str = "") -> None:
        objs = tuple(objs if self.content is None else self.content.settled(objs))
        self._stop_drag()
        if objs != self.objs:
            old = self.changed()
            self._sinking.update(o.id for o in objs if o.under and old.get(o.id) != o)
            self.objs = objs
            # łączą się tylko zmiany tych samych obiektów
            self.committed.emit(objs, f"{merge} {self.selection}" if merge else "")
        self.viewport().update()

    def replace_selected(self, fn, merge: str = "") -> None:
        """Zmiana zaznaczonych (z panelu): fn(obj) → obj."""
        if self._editing is not None:
            o = fn(self._editing)
            if self.look is not None:                       # rozmiar to skala pola
                self._editing = o
                if self.flowing:
                    self._item.document().documentLayout().relay()
                self._place_text()
                self.viewport().update()
            else:
                text, colors = self._wording()
                self._editing = replace(o, text=text, inks=inks((1, c) for c in colors))
                typeset.setup(self._item.document(), self._editing)
                self._restyle()
            self.selectionChanged.emit()
            return
        if self.selection:
            self.put({o.id: self._fit(fn(o)) for o in self.selected()}, merge)
            self.selectionChanged.emit()

    @staticmethod
    def _fit(o: Obj) -> Obj:
        return typeset.measured(o) if o.kind == TEXT else o

    def put(self, new: "dict[int, Obj]", merge: str = "", extra: "tuple[Obj, ...]" = (), drop=()) -> None:
        """Zmienione obiekty (także treści) w miejsce dotychczasowych, nowe na końcu."""
        new, extra = dict(new), list(extra)
        changed, cut = {}, []
        for oid, o in list(new.items()):
            if o.kind != PART or o.part.removed:
                continue
            old = self.part(oid)
            if old is not None and o.part.para and not old.part.para:
                old = self.content.as_paragraph(old)
            if old is None or not _elsewhere(o, old):
                continue
            if self.content.cut(o):                         # w nowym miejscu byłby ucięty – staje się osobnym obiektem
                cut.append(o)
            else:
                changed[oid] = o
                self._was.setdefault(oid, old)
        if cut:
            free = self._lifted(cut)
            if free is None:
                return
            self._leave_mode()
            extra += dict.fromkeys(free.values())
            for oid in free:
                new[oid] = self._without(new[oid])
            self.selection = tuple(dict.fromkeys(free[i].id if i in free else i for i in self.selection))
        objs, left = [], dict(new)
        for o in self.objs:
            o = left.pop(o.id, o)
            if o.id not in drop and not (o.kind == PART and self.content is not None and o.id in new and self.content.same(o)):
                objs.append(o)
        parts = [o for o in left.values() if o.kind == PART and not self.content.same(o)]
        self._waiting.update(changed)
        self.commit([*parts, *objs, *extra], merge)

    def _without(self, o: Obj) -> Obj:
        """Obiekt treści usunięty ze strony (bez pozostałych zmian)."""
        line = self.content.obj(o.part.node)
        o = self.content.paragraph(line, len(o.part.para) == 1) if o.part.para else line
        return replace(o, part=o.part._replace(removed=True))

    def _lifted(self, objs: "list[Obj]", together: bool = False) -> "dict[int, Obj] | None":
        """{id obiektu treści: samodzielny obiekt}; gdy jest ich dużo, kilka dostaje jeden wspólny. None – nie da się."""
        out: "dict[int, Obj]" = {}
        try:
            if together and len(objs) > MANY:
                free = self.content.lifted_together(objs, self.images, self.changed())
                return {o.id: free for o in objs}
            for batch in self._batches(objs, len(objs)):
                m = part_matrix(batch[0])
                if len(batch) > MANY and m[:4] == (1.0, 0.0, 0.0, 1.0):
                    free = self.content.lifted_together(batch, self.images, self.changed(), m)
                    out.update((o.id, free) for o in batch)
                else:
                    out.update((o.id, self.content.lifted(o, self.images, self.changed())) for o in batch)
        except Exception:                                   # np. uszkodzona treść
            self._stop_drag()
            self.refused.emit()
            return None
        return {o.id: out[o.id] for o in objs}

    def detached(self, objs) -> "list[Obj]":
        """Te same obiekty, ale treść strony jako samodzielne obrazy – do skopiowania (pusta lista: nie da się)."""
        parts = [o for o in objs if o.kind == PART]
        free = self._lifted(parts, True) if parts else {}
        return [] if free is None else list({x.id: x for x in (free.get(o.id, o) for o in objs)}.values())

    def add(self, *objs: Obj) -> None:
        self.finish_text()
        self.commit([*self.objs, *objs])
        self.select([o.id for o in objs])

    def delete_selected(self) -> None:
        if self._editing is not None or not self.selection:
            return
        if self.mode == NODES and self._node is not None:
            self._delete_node()
            return
        sel = self.selected()
        self.selection = ()
        self._leave_mode()
        self.put({o.id: self._without(o) for o in sel if o.kind == PART}, drop={o.id for o in sel if o.kind != PART})
        self.selectionChanged.emit()

    def restore_selected(self) -> None:
        """Obiekty treści takie, jakie były."""
        self._leave_mode()
        self.put({o.id: self.content.obj(o.part.node) for o in self.selected() if o.kind == PART})
        self.selectionChanged.emit()

    def duplicate_selected(self) -> None:
        self.paste(self.detached(self.selected()))

    def paste(self, objs, shift: float = PASTE_STEP) -> None:
        if not objs:
            return
        bounds = [o.bounds() for o in objs]
        x0, y0 = min(b[0] for b in bounds) + shift, min(b[1] for b in bounds) + shift
        x1, y1 = max(b[2] for b in bounds) + shift, max(b[3] for b in bounds) + shift
        dx = dy = shift
        if x0 > self._src_w - 10 or y0 > self._src_h - 10 or x1 < 10 or y1 < 10:      # skopiowane z większej strony
            x, y = self.center_point()
            dx, dy = shift + x - (x0 + x1) / 2, shift + y - (y0 + y1) / 2
        self.add(*(replace(o, id=new_id(), x=o.x + dx, y=o.y + dy) for o in objs))

    def reorder(self, to_front: bool, content: "Content | None" = None) -> None:
        """Na wierzch albo na spód strony: nad całą jej treść albo pod nią; obiekt treści staje się przy tym dopisanym.
        content – spis treści, gdy wybrane jest inne narzędzie niż „Treść”."""
        sel = self.selected()
        if not sel:
            return
        content = self.content or content
        parts = [o for o in sel if o.kind == PART]
        ids = {o.id for o in sel if o.kind != PART}
        own = [replace(o, under=not to_front) for o in self.objs if o.id in ids]
        rest = [o for o in self.objs if o.id not in ids]
        sheets = [] if to_front or content is None else content.sheets()
        if sheets is None:                                  # biała kartka w środku treści zakryłaby obiekt
            self.refused.emit()
            return
        lifted = self._lifted(parts, True) if parts else {}
        if lifted is None:
            return
        free = [replace(o, under=not to_front) for o in dict.fromkeys(lifted.values())]
        gone = {o.id: self._without(o) for o in parts}
        gone.update((id_of(i), content.sheet(i)) for i in sheets if id_of(i) not in self.changed())
        rest = [gone.pop(o.id, o) for o in rest]
        self._leave_mode()
        self.selection = tuple(o.id for o in (*own, *free))
        self.commit([*gone.values(), *rest, *own, *free] if to_front else [*free, *own, *gone.values(), *rest])
        self.selectionChanged.emit()

    # ------------------------------------------------------------- treść strony
    def _leave_mode(self) -> None:
        if self.mode or self._node is not None:
            self.mode, self._node = "", None
            self.modeChanged.emit()
            self.viewport().update()

    def set_mode(self, mode: str) -> None:
        """Węzły albo przycinanie zaznaczonego obiektu treści."""
        sel = self.selected()
        o = sel[0] if len(sel) == 1 and sel[0].kind == PART else None
        if mode and (o is None or not (self.can_shape(o) if mode == NODES else o.part.kind == D.IMAGE)):
            mode = ""
        if mode != self.mode:
            self.mode, self._node = mode, None
            self.modeChanged.emit()
            self.viewport().update()

    def can_shape(self, o: Obj) -> bool:
        return o.part.kind == D.PATH and len(self.content.shape(o)) <= MAX_NODES

    def can_open(self, o: Obj) -> bool:
        """Do przesuniętej grupy wejść się nie da: jej zawartość leży już gdzie indziej, niż mówi strona."""
        if o.part.kind != D.GROUP:
            return False
        core = self.part(id_of(self.content.core(o.part.node)))
        return core is not None and part_matrix(o) == part_matrix(core) == (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)

    def open_group(self, o: Obj) -> None:
        if self.can_open(o):
            self.group = self.content.core(o.part.node)
            self.select(())
            self.modeChanged.emit()
            self.viewport().update()

    def close_group(self) -> None:
        if self.group is not None:
            chain = [self.group, *(i for i in self.content.ancestors(self.group) if self.content.editable(i))]
            k = max(k for k, i in enumerate(chain) if self.content.core(i) == self.group)
            self.group = chain[k + 1] if k + 1 < len(chain) else None
            self.select((id_of(chain[k]),))
            self.modeChanged.emit()
            self.viewport().update()

    def _delete_node(self) -> None:
        o = self.selected()[0]
        shape = nodes.without(self.content.shape(o), self._node)
        self._node = None
        if shape is None:
            self.mode = ""
            self.delete_selected()
        else:
            self.put({o.id: self.content.reshaped(o, shape)})
            self.selectionChanged.emit()
        self.modeChanged.emit()

    def _node_points(self, o: Obj, t: QTransform) -> "list[tuple[tuple[int, int], QPointF, bool]]":
        """(punkt, miejsce na ekranie, czy to węzeł) – węzły i punkty kontrolne przy zaznaczonym węźle."""
        shape, m = self.content.shape(o), self.content.shape_matrix(o)

        def at(i: int, k: int) -> QPointF:
            v = shape[i][1]
            return t.map(QPointF(*apply(m, v[k], v[k + 1])))
        out = []
        if self._node is not None and self._node < len(shape):
            out += [(p, at(*p), False) for p in nodes.handles(shape, self._node)]
        return out + [(p, at(*p), True) for p in nodes.ends(shape)]

    def _hit_node(self, pos) -> "tuple[int, int] | None":
        o = self._live.get(self.selection[0]) or self.selected()[0]
        best = None
        for p, q, _ in self._node_points(o, self._to_view()):
            d = math.hypot(q.x() - pos.x(), q.y() - pos.y())
            if d <= HANDLE and (best is None or d < best[0] - 0.5):
                best = d, p
        return best[1] if best is not None else None

    def _nearest_on_path(self, pos) -> "tuple[float, int, float]":
        """(odległość w pikselach, element, t)"""
        o = self.selected()[0]
        m, t = self.content.shape_matrix(o), self._to_view()
        x, y = self.at(pos)
        back = inverse(m)
        if back is None:
            return math.inf, -1, 0.0

        def measure(a, b) -> float:
            p, q = t.map(QPointF(*apply(m, *a))), t.map(QPointF(*apply(m, *b)))
            return math.hypot(p.x() - q.x(), p.y() - q.y())
        return nodes.nearest(self.content.shape(o), *apply(back, x, y), measure)

    def _moved_node(self, d: dict, x: float, y: float) -> Obj:
        o = d["obj"]
        return self.content.reshaped(o, nodes.moved(d["shape"], d["point"], *apply(d["back"], x, y)))

    def _cropped(self, o: Obj, handle: int, x: float, y: float) -> Obj:
        left, top, right, bottom = o.part.crop
        bw, bh = o.w / (right - left), o.h / (bottom - top)
        lx, ly = apply(inverse(o.matrix()), x, y)
        fx, fy = left + lx / bw, top + ly / bh
        hx, hy = BOX[handle]
        dx, dy = min(MIN_SIZE / bw, 1.0), min(MIN_SIZE / bh, 1.0)
        if hx == 0:
            left = max(0.0, min(fx, right - dx))
        elif hx == 1:
            right = min(1.0, max(fx, left + dx))
        if hy == 0:
            top = max(0.0, min(fy, bottom - dy))
        elif hy == 1:
            bottom = min(1.0, max(fy, top + dy))
        return cropped(o, (left, top, right, bottom))

    # ------------------------------------------------------------- tekst
    def begin_text(self, o: Obj, new: bool = False) -> None:
        self.finish_text()
        self._stop_drag()
        self._new_text = new
        if o.under:
            self._hide(o)                                   # rysuje go strona
        self._open_item(o, o)
        c = self._item.textCursor()
        c.movePosition(QTextCursor.End)
        if not new:
            c.select(QTextCursor.Document)
        self._item.setTextCursor(c)

    def begin_line(self, o: Obj, pos=None) -> None:
        """Poprawianie wpisu w wierszu strony, w miejscu (pos – gdzie stanie kursor)."""
        self.finish_text()
        self._stop_drag()
        if not self.content.typable(o):
            self.select((o.id,))
            self.unwritable.emit("")
            return
        line, o = o, self.to_write(o)
        self._opened = o, line.id, pos
        text = self.content.text(o)
        family, bold, italic = fallback.similar(self.content.font(o))
        self.look = Obj(TEXT, 0, 0, 1, 1, id=o.id, text=text, font=family, size=max(0.5, self.content.font_size(o)), bold=bold, italic=italic,
                        color=o.fill if o.fill not in ("", UNKNOWN) else "#000000")
        self._stretch = 1.0
        self._hide(o)
        self._open_item(o, self.look)
        self._format_line(o, text)
        c = self._item.textCursor()
        at = -1
        if pos is not None:
            at = self._item.document().documentLayout().hitTest(self._item.mapFromScene(self.mapToScene(pos.toPoint())), Qt.FuzzyHit)
        if at >= 0:
            c.setPosition(at)
        else:
            c.select(QTextCursor.Document)
        self._item.setTextCursor(c)

    def to_write(self, o: Obj) -> Obj:
        """Co otwiera się do pisania: akapit tego wiersza (jeżeli nic w nim jeszcze nie zmieniono) albo sam wiersz."""
        p = self.content.as_paragraph(o)
        if p is None:
            return o
        if o.part.para or len(p.part.para) == 1 or self.wrap and not any(id_of(k) in self.changed() for k in p.part.para):
            return p
        return self.content.paragraph(o, True) or o

    def wrapping(self) -> "tuple[bool, bool] | None":
        """Wybrany tekst w akapicie: (czy poprawia się cały akapit, czy można to zmienić); None – nie ma wyboru."""
        sel = self.selected()
        if len(sel) != 1 or sel[0].kind != PART or sel[0].part.kind != D.TEXT or self.content is None:
            return None
        o, whole = sel[0], self.wrap
        if self._editing is not None:
            whole = bool(o.part.para)
        if o.id in self.changed():
            return None
        p = self.content.paragraph(self.content.obj(o.part.node))
        if p is None or len(p.part.para) < 2 or any(id_of(k) in self.changed() for k in p.part.para):
            return None
        return whole, self._editing is None or o == self._opened[0]

    def set_wrap(self, on: bool) -> None:
        self.wrap = on
        if self._editing is not None and self.look is not None and self.wrapping() == (not on, True):
            _, line, pos = self._opened
            self._drop_text()
            self.begin_line(self.part(line), pos)

    @property
    def flowing(self) -> bool:
        """Czy pisze się w akapicie."""
        return self._editing is not None and self._editing.kind == PART and bool(self._editing.part.para)

    @property
    def breaking(self) -> bool:
        """Czy Enter zaczyna nowy wiersz (w akapicie; sam wiersz pisma od prawej też jest akapitem, ale Enter go kończy)."""
        return self.flowing and len(self._editing.part.para) > 1

    def _rows(self) -> "list[Row]":
        """Wiersze pola, w którym poprawia się akapit."""
        o, (text, colors) = self._editing, self._wording()
        o = replace(o, part=o.part._replace(inks=inks((1, c) for c in colors)))
        k = typeset.K * self.look.size / self.content.font_size(o) * o.h / o.part.full[3]
        at = [0]
        for c in text:
            at.append(at[-1] + typeset.utf16(c))
        return [Row(at[a], at[b], x * k, w * k, y * k, even) for a, b, x, w, y, even in self.content.placed(o, text)]

    def _format_line(self, o: Obj, text: str) -> None:
        """Wygląd kolejnych kawałków wiersza i jego prawdziwa szerokość."""
        d = self._item.document()
        d.blockSignals(True)
        d.setUndoRedoEnabled(False)
        c, at = QTextCursor(d), 0
        for count, font, scale, color, own in self.content.looks(o, text):
            family, bold, italic = fallback.similar(font)
            ch = QTextCharFormat()
            ch.setFont(typeset.qfont(replace(self.look, font=family, bold=bold, italic=italic, size=max(0.5, self.look.size * scale))))
            ch.setForeground(QColor(color if color not in ("", UNKNOWN) else "#000000"))
            if own:
                ch.setProperty(typeset.INK, own)
            c.setPosition(typeset.utf16(text[:at]))
            c.setPosition(typeset.utf16(text[:at + count]), QTextCursor.KeepAnchor)
            c.setCharFormat(ch)
            at += count
        if not self.flowing:
            typeset.fit(d, self.look)
        d.setUndoRedoEnabled(True)
        d.blockSignals(False)
        if self.flowing:
            self._place_text()
            return
        wide = d.idealWidth() / typeset.K
        self._stretch = min(4.0, max(0.25, o.w / wide)) if wide > 0 else 1.0
        self._place_text()

    def color_text(self, color: str) -> None:
        """W trakcie pisania: kolor zaznaczonego fragmentu, a bez zaznaczenia – tego, co będzie dalej pisane."""
        if self.look is None and not written(self._item.document()):
            self._editing = replace(self._editing, color=color)
            self._restyle()
        else:
            ch = QTextCharFormat()
            ch.setForeground(QColor(color))
            ch.setProperty(typeset.INK, color)
            c = self._item.textCursor()
            c.mergeCharFormat(ch)
            self._item.setTextCursor(c)
        self._caret_probe.start()
        self.selectionChanged.emit()
        self.viewport().update()

    def typing_color(self) -> str:
        """Kolor zaznaczonego fragmentu albo tego, co będzie dalej pisane."""
        o, c = self._editing, self._item.textCursor()
        base = o.fill if self.look is not None else o.color

        def color(ch: QTextCharFormat) -> str:
            ink = ch.property(typeset.INK)
            return ink or (base if base not in ("", UNKNOWN) else ch.foreground().color().name())
        if not c.hasSelection():
            return color(c.charFormat())
        a, b = c.selectionStart(), c.selectionEnd()
        found = {color(ch) for pos, text, ch in fragments(self._item.document()) if pos < b and pos + typeset.utf16(text) > a}
        return found.pop() if len(found) == 1 else UNKNOWN

    def displayed(self, o: Obj) -> Obj:
        """Obiekt z kolorem, który pokazuje panel."""
        line = o.kind == PART and o.part.kind == D.TEXT
        if self._editing is not None and o.id == self._editing.id:
            color = self.typing_color()
        elif line and o.part.inks or o.kind == TEXT and o.inks:
            color = UNKNOWN
        else:
            return o
        return replace(o, fill=color) if line else replace(o, color=color)

    def _wording(self) -> "tuple[str, list[str]]":
        """Wpis z pola i własny kolor każdego znaku."""
        d = self._item.document()
        text, colors = written(d), tints(d)
        if self.look is not None:
            kept = [(x, c) for ch, c in zip(text, colors) for x in (in_paragraph if self.breaking else in_line)(ch)]
            text, colors = "".join(x for x, _ in kept), [c for _, c in kept]
        return text, colors

    def _hide(self, o: Obj) -> None:
        """Poprawiany tekst, który jest już na obrazie strony, znika pod płatem w kolorze tła."""
        pad = 0.06 * (1.2 * self.content.font_size(o) if o.kind == PART and o.part.para else o.h)
        m, t = o.matrix(), self.page_transform()
        area = t.map(QPolygonF([QPointF(*apply(m, x, y)) for x, y in
                                ((-pad, -pad), (o.w + pad, -pad), (o.w + pad, o.h + pad), (-pad, o.h + pad))]))
        box = area.boundingRect()
        img = QImage(max(1, min(400, round(box.width() * 2))), max(1, min(400, round(box.height() * 2))), QImage.Format_RGB32)
        img.fill(Qt.white)
        p = QPainter(img)
        self.scene_.render(p, QRectF(img.rect()), box, Qt.IgnoreAspectRatio)
        p.end()
        counts: "dict[int, int]" = {}
        for y in range(0, img.height(), max(1, img.height() // 40)):
            for x in range(0, img.width(), max(1, img.width() // 100)):
                c = img.pixel(x, y)
                counts[c] = counts.get(c, 0) + 1
        self._cover = QGraphicsPolygonItem(area)
        self._cover.setPen(Qt.NoPen)
        self._cover.setBrush(QColor(max(counts, key=counts.get)))
        self._cover.setZValue(59)
        self.scene_.addItem(self._cover)

    def _open_item(self, o: Obj, look: Obj) -> None:
        self._editing = o
        item = self._item = _TextItem(self)
        d = item.document()
        d.setDocumentMargin(0)
        d.setUseDesignMetrics(True)
        typeset.setup(d, look)
        if self.flowing:
            d.setDocumentLayout(FlowLayout(d, self._rows, self.content.flow(o).rtl))
        d.setPlainText(look.text)
        self._restyle()
        d.contentsChanged.connect(self._text_changed)
        item.left.connect(self.finish_text)
        self.scene_.addItem(item)
        self._place_text()
        self.select((o.id,))
        self.setFocus()
        item.setFocus(Qt.MouseFocusReason)
        self._caret, self._panel_color = None, ""
        self.caret_moved()
        self._update_cursor(self._mouse())
        self.viewport().update()

    def _caret_line(self) -> "tuple[QPointF, QPointF] | None":
        """Kursor pisania w punktach okna płótna (góra, dół)."""
        d, c = self._item.document(), self._item.textCursor()
        block = c.block()
        d.documentLayout().documentSize()                   # wymusza układ
        lay = block.layout()
        at = c.positionInBlock()
        line = lay.lineForTextPosition(at)
        if not line.isValid():
            return None
        x = line.cursorToX(at)
        x, y = (x[0] if isinstance(x, tuple) else x) + lay.position().x(), line.y() + lay.position().y()
        up = line.ascent() + line.descent()
        t = self._item.sceneTransform() * self.viewportTransform()
        a, b = t.map(QPointF(x, y)), t.map(QPointF(x, y + up))
        long = math.hypot(b.x() - a.x(), b.y() - a.y()) or 1.0
        aside = QPointF(b.y() - a.y(), a.x() - b.x()) / long * caret_width(long) / 2     # za literą, a nie na niej
        return a + aside, b + aside

    def caret_moved(self) -> None:
        if self._item is None:
            return
        c = self._item.textCursor()
        if self._caret != (c.anchor(), c.position()):
            self._caret = c.anchor(), c.position()
            self._caret_probe.start()

    def _sample_caret(self) -> None:
        """Po każdym ruchu kursor od razu widać, w kolorze odwrotnym do tego, co pod nim."""
        line = self._caret_line() if self._item is not None and (self.look is None or self.content is not None) else None
        if line is None:
            return
        self._caret_on = False
        back = self._under(*line)
        if back is not None:
            self._caret_color = opposite(back)
        self._caret_on = True
        flash = QApplication.cursorFlashTime()
        if flash > 0:
            self._caret_timer.start(flash // 2)
        if self.typing_color() != self._panel_color:        # panel pokazuje kolor tego miejsca
            self._panel_color = self.typing_color()
            self.selectionChanged.emit()
        self.viewport().update()

    def _under(self, a: QPointF, b: QPointF) -> "QColor | None":
        """Kolor, którego jest najwięcej wokół kursora pisania (od a do b)."""
        dx, dy = b.x() - a.x(), b.y() - a.y()
        side = max(4.0, 0.4 * math.hypot(dx, dy))           # na boki: liter jest zawsze mniej niż tła
        area = QPolygonF([a, b]).boundingRect().adjusted(-side - 1, -side - 1, side + 1, side + 1).toAlignedRect() & self.viewport().rect()
        if area.isEmpty():
            return None
        img = self.viewport().grab(area).toImage()
        k, long = img.devicePixelRatio(), math.hypot(dx, dy) or 1.0
        counts: "dict[tuple, list[QColor]]" = {}
        for i in range(1, 24):
            for j in range(-8, 9):
                x = a.x() + dx * i / 24 - dy / long * side * j / 8 - area.x()
                y = a.y() + dy * i / 24 + dx / long * side * j / 8 - area.y()
                if x >= 0 and y >= 0 and img.valid(int(x * k), int(y * k)):
                    c = img.pixelColor(int(x * k), int(y * k))
                    counts.setdefault((c.red() >> 4, c.green() >> 4, c.blue() >> 4), []).append(c)
        most = max(counts.values(), key=len, default=[])
        return most[len(most) // 2] if most else None

    def _blink(self) -> None:
        line = self._caret_line() if self._item is not None else None
        if line is None:
            self._caret_timer.stop()
            return
        self._caret_on = not self._caret_on
        self.viewport().update(QRectF(*line).normalized().adjusted(-3, -3, 3, 3).toAlignedRect())

    def _paint_caret(self, p: QPainter) -> None:
        line = self._caret_line() if self._item is not None and self._caret_on and self._item.hasFocus() else None
        if line is None:
            return
        p.save()
        p.resetTransform()
        a, b = line
        p.setRenderHint(QPainter.Antialiasing, abs(a.x() - b.x()) > 0.5 and abs(a.y() - b.y()) > 0.5)      # tylko ukośny
        p.setPen(QPen(self._caret_color, caret_width(math.hypot(a.x() - b.x(), a.y() - b.y())), Qt.SolidLine, Qt.FlatCap))
        p.drawLine(a, b)
        p.restore()

    def _restyle(self) -> None:
        d, look = self._item.document(), self.look or self._editing
        d.blockSignals(True)
        d.setUndoRedoEnabled(False)                         # cofanie w polu dotyczy samego tekstu
        own = self._item.textCursor().charFormat().property(typeset.INK) or ""       # także wybrany, ale jeszcze niczym nienapisany
        typeset.style(d, look)
        c = self._item.textCursor()
        if not c.hasSelection():
            c.setCharFormat(typeset.charformat(look, own))
            self._item.setTextCursor(c)
        d.setUndoRedoEnabled(True)
        d.blockSignals(False)
        self._text_changed()

    def _text_changed(self) -> None:
        if self._item is None:
            return
        d, before = self._item.document(), self._editing
        text, colors = self._wording()
        own = inks((1, c) for c in colors)
        if self.look is not None:
            self._editing = self.content.retyped(self._editing, text, own)
            self.look = replace(self.look, text=text)
        else:
            self._editing = typeset.measured(replace(self._editing, text=text, inks=own))
        if not self.flowing:
            d.blockSignals(True)
            typeset.fit(d, self.look or self._editing)
            d.blockSignals(False)
        self._place_text()
        if self.look is not None and before.part != self._editing.part:
            self.selectionChanged.emit()                    # panel mówi, czym zapisze nowe znaki
        self._caret_probe.start()
        self.viewport().update()

    def _place_text(self) -> None:
        o = self._editing
        if self.flowing:
            k = self.content.font_size(o) / self.look.size
            t = QTransform.fromScale(k / typeset.K, k / typeset.K) * QTransform(*o.matrix())
        elif self.look is not None:
            up = typeset.baseline(self._item.document())
            x, y = apply(o.matrix(), 0.0, self.content.baseline(o) * o.h)
            k = self.content.font_size(o) / self.look.size
            t = QTransform.fromScale(self._stretch * k / typeset.K, k / typeset.K) * QTransform.fromTranslate(0, -up * k) \
                * QTransform().rotate(o.angle) * QTransform.fromTranslate(x, y)
        else:
            t = QTransform.fromScale(1 / typeset.K, 1 / typeset.K) * draw.transform(o)
        self._item.setTransform(t * self.page_transform())
        self._item.setOpacity(max(0.35, o.opacity))

    def _drop_text(self) -> None:
        item, self._item, self._editing, self.look = self._item, None, None, None
        cover, self._cover = self._cover, None
        if cover is not None:
            self.scene_.removeItem(cover)
        self._caret_timer.stop()
        self._caret_probe.stop()
        if item is not None:
            item.left.disconnect()
            item.document().contentsChanged.disconnect(self._text_changed)
            self.scene_.removeItem(item)
        self._update_cursor(self._mouse())

    def finish_text(self) -> None:
        if self._item is None:
            return
        if self.look is not None:
            self._finish_line()
            return
        text, colors = self._wording()
        one, colors = evened(text, colors)
        o = typeset.measured(replace(self._editing, text=text, inks=inks((1, c) for c in colors), color=one or self._editing.color))
        old = next((x for x in self.objs if x.id == o.id), None)
        self._drop_text()
        if not o.text.strip():
            objs = [x for x in self.objs if x.id != o.id]
            self.selection = ()
        else:
            objs = [o if x.id == o.id else x for x in self.objs] if old is not None else [*self.objs, o]
            self.selection = (o.id,)
        if tuple(objs) != self.objs:
            self.commit(objs)
        self.selectionChanged.emit()
        self.viewport().update()

    def _finish_line(self) -> None:
        o, (text, colors) = self._editing, self._wording()
        was, line, _ = self._opened
        self._drop_text()
        left = self.content.writable(o, text)
        one, colors = evened(left, [c for ch, c in zip(text, colors) if ch in left])
        if not text.strip():
            self.selection = ()
            o = self._without(o)
        elif left.strip():
            o = self.content.retyped(replace(o, fill=one or o.fill), left, inks((1, c) for c in colors))
        else:                                               # niczego z tego nie da się zapisać: zostaje dawny wpis
            o = self.content.retyped(o, self.content.text(was), was.part.inks)
        if o != was:
            self.put({o.id: o})
        elif o.id not in self.changed():                    # wpis został taki, jaki był
            self.selection = (line,)
        self.selectionChanged.emit()
        self.viewport().update()
        if left != text:
            self.unwritable.emit("".join(dict.fromkeys(c for c in text if c not in left)))

    @property
    def editing(self) -> bool:
        return self._item is not None

    # ------------------------------------------------------------- rysowanie
    def drawForeground(self, p: QPainter, rect: QRectF) -> None:
        if self.entry is None:
            return
        p.save()
        p.setTransform(self.page_transform(), True)
        p.save()
        p.setClipRect(QRectF(0, 0, self._src_w, self._src_h))
        self._draw_content(p)
        for o in self.objs:
            live = self._live.get(o.id)
            if o.kind == PART or (self._editing is not None and o.id == self._editing.id):
                continue
            if o.under and live is None and o.id not in self._sinking:
                continue                                    # rysuje go już strona
            draw.paint(p, live or o, self.images)
        for o in self._live.values():
            if o.kind != PART and all(x.id != o.id for x in self.objs):
                draw.paint(p, o, self.images)               # właśnie powstaje
        p.restore()
        if self._guides:
            p.setPen(QPen(QColor(self.theme.sage), 0))
            for g in self._guides:
                p.drawLine(QPointF(*g[:2]), QPointF(*g[2:]))
        p.restore()
        if self._item is not None:
            self._item.draw(p)                              # pisany tekst widać zawsze, także gdy leży pod czymś
        p.save()
        p.resetTransform()
        p.setRenderHint(QPainter.Antialiasing)
        self._draw_selection(p)
        self.layer.paint(p)
        p.restore()
        self._paint_caret(p)

    def _draw_content(self, p: QPainter) -> None:
        """Obiekty treści, których strona jeszcze nie pokazuje tam, gdzie mają być."""
        if self.content is None:
            return
        todo = {**self._waiting, **{i: o for i, o in self._live.items() if o.kind == PART}}
        if self._editing is not None:
            todo.pop(self._editing.id, None)                # zamiast niego widać pole, w którym się pisze
        if self.mode == CROP:
            todo.update((o.id, o) for o in self.selected() if o.id not in todo)
        ghosts, shapes, rest = [], [], []
        for o in todo.values():
            was = self._was.get(o.id) or self.part(o.id)
            if was is not None and _elsewhere(o, was):
                ghosts.append(was)
            (shapes if o.part.nodes and o.id in self._live else rest).append(o)
        for batch in self._batches(ghosts):
            self._paint_parts(p, batch, True)
        for o in shapes:
            self._paint_shape(p, o)
        for batch in self._batches(rest):
            self._paint_parts(p, batch)

    def _batches(self, objs: "list[Obj]", limit: int = 12) -> "list[list[Obj]]":
        """Obiekty przesunięte tak samo – rysują się jednym obrazem (za dużo różnych: same ramki)."""
        out: "dict[tuple, list[Obj]]" = {}
        for o in objs:
            alone = (o.id,) if self.mode == CROP and o.id in self.selection else ()
            out.setdefault((*(round(v, 6) for v in part_matrix(o)), *alone), []).append(o)
        return [sorted(b, key=lambda o: o.part.node) for b in out.values()][:limit]

    def _paint_shape(self, p: QPainter, o: Obj) -> None:
        path = qt_path(o.part.nodes, self.content.shape_matrix(o))
        p.save()
        p.setOpacity(p.opacity() * o.opacity)
        if o.fill:
            p.fillPath(path, QColor(o.fill if o.fill != UNKNOWN else "#BBBBBB"))
        if o.stroke:
            p.strokePath(path, QPen(QColor(o.stroke if o.stroke != UNKNOWN else "#888888"), max(o.width * part_scale(o), 0.3)))
        p.restore()

    def _ghost(self, img: QImage) -> QImage:
        """Biała mgła w kształcie obiektu: przygasza go tam, skąd właśnie wychodzi."""
        key = img.cacheKey()
        if key not in self._ghosts:
            out = img.copy()
            q = QPainter(out)
            q.setCompositionMode(QPainter.CompositionMode_SourceIn)
            q.fillRect(out.rect(), QColor(255, 255, 255, 190))
            q.end()
            self._ghosts[key] = out
        return self._ghosts[key]

    def _paint_parts(self, p: QPainter, objs: "list[Obj]", ghost: bool = False) -> None:
        o = objs[0]
        crop = not ghost and self.mode == CROP and o.id in self.selection
        p.save()
        p.setTransform(QTransform(*part_matrix(o)), True)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        scale = self.transform().m11() * self.devicePixelRatioF() * max(1.0, part_scale(o))
        try:
            img, place = self.content.sprite(objs, self.images, scale, self.changed(), crop)
        except Exception:                                   # uszkodzony obiekt – wystarczy ramka zaznaczenia
            p.restore()
            return
        if ghost:
            img = self._ghost(img)
        elif crop:                                          # reszta obrazu przygaszona
            m, (_, _, w, h, _), (left, top, right, bottom) = placed(*o.part.full), o.part.full, o.part.crop

            def box(x0, y0, x1, y1) -> QPolygonF:
                return QPolygonF([QPointF(*apply(m, x * w, y * h)) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))])
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 255, 255))
            p.drawPolygon(box(0, 0, 1, 1))
            p.setOpacity(0.3)
            p.drawImage(place, img)
            p.setOpacity(1.0)
            clip = QPainterPath()
            clip.addPolygon(box(left, top, right, bottom))
            clip.closeSubpath()
            p.setClipPath(clip, Qt.IntersectClip)
        p.drawImage(place, img)
        p.restore()

    def _draw_nodes(self, p: QPainter, o: Obj, t: QTransform, accent: QColor) -> None:
        shape, m = self.content.shape(o), self.content.shape_matrix(o)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(accent, 1.2))
        p.drawPath(t.map(qt_path(shape, m)))
        points = self._node_points(o, t)
        chosen = next((q for (i, _), q, main in points if main and i == self._node), None)
        for (_, _), q, main in points:
            if not main and chosen is not None:
                p.setPen(QPen(accent, 1, Qt.DotLine))
                p.drawLine(chosen, q)
        p.setPen(QPen(accent, 1.4))
        for (i, _), q, main in points:
            p.setBrush(accent if main and i == self._node else QColor("#FFFFFF"))
            r = HANDLE / 2 - (0.5 if main else 1)
            if main:
                p.drawRect(QRectF(q.x() - r, q.y() - r, 2 * r, 2 * r))
            else:
                p.drawEllipse(q, r, r)

    def _framed(self, o: Obj) -> Obj:
        """Ramka zaznaczenia; wiersz tekstu ma ją trochę szerszą, żeby nie zasłaniała liter."""
        if o.kind != PART or o.part.kind != D.TEXT:
            return o
        d = PAD * self._px()
        return replace(o, x=o.x - d, y=o.y - d, w=o.w + 2 * d, h=o.h + 2 * d)

    def _draw_selection(self, p: QPainter) -> None:
        t = self._to_view()
        accent = QColor(FRAME)
        line = QPen(accent, 1.4)
        if self.group is not None and self.content is not None:
            o = self.content.obj(self.group)
            if o is not None:
                p.setBrush(Qt.NoBrush)
                p.setPen(QPen(accent, 1, Qt.DashLine))
                p.drawPolygon([t.map(QPointF(*c)) for c in o.corners()])
        if self.mode == NODES and self.selected():
            o = self.selected()[0]
            self._draw_nodes(p, self._live.get(o.id, o), t, accent)
            return
        shown = [self._editing] if self._editing is not None else [self._live.get(o.id, o) for o in self.selected()]
        shown = [self._framed(o) for o in shown]
        for o in shown:
            pts = [t.map(QPointF(*c)) for c in o.corners()]
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(accent, 1.4, Qt.DashLine) if self._editing is not None else line)
            if len(pts) == 2:
                p.drawLine(pts[0], pts[1]) if len(shown) > 1 else None
            else:
                p.drawPolygon(pts)
        if len(shown) == 1 and self._editing is None and not (self._drag and self._drag["kind"] in ("move", "create")):
            o = shown[0]
            p.setPen(line)
            p.setBrush(QColor("#FFFFFF"))
            turn = self._turn_point(o, t)
            if turn is not None:
                top = t.map(QPointF(*apply(o.matrix(), o.w / 2, 0)))
                p.drawLine(top, turn)
                p.drawEllipse(turn, HANDLE / 2, HANDLE / 2)
            for q in self._handles(o, t).values():
                p.drawRoundedRect(QRectF(q.x() - HANDLE / 2, q.y() - HANDLE / 2, HANDLE, HANDLE), 2, 2)
        if self._drag and self._drag["kind"] == "band":
            a, b = self._drag["from"], self._drag["to"]
            soft = QColor(accent)
            soft.setAlphaF(0.12)
            p.setPen(QPen(accent, 1, Qt.DashLine))
            p.setBrush(soft)
            p.drawRect(QRectF(a, b).normalized())

    def _handles(self, o: Obj, t: QTransform) -> "dict[int, QPointF]":
        if o.kind in LINES:
            return {i: t.map(QPointF(*c)) for i, c in enumerate(o.corners())}
        m = o.matrix()
        line = o.kind == PART and o.part.kind == D.TEXT     # litery nie rozciągają się tylko w jedną stronę
        use = (0, 2, 3, 4, 6, 7) if o.kind == TEXT else (0, 2, 4, 6) if line else range(8)
        pts = {i: t.map(QPointF(*apply(m, BOX[i][0] * o.w, BOX[i][1] * o.h))) for i in use}
        # bardzo mały obiekt: zostają tylko narożniki, żeby dało się go złapać
        wide = math.hypot(pts[2].x() - pts[0].x(), pts[2].y() - pts[0].y())
        tall = math.hypot(pts[6].x() - pts[0].x(), pts[6].y() - pts[0].y())
        return {i: q for i, q in pts.items() if i % 2 == 0 or (wide if i in (1, 5) else tall) > 3.2 * HANDLE}

    def _turn_point(self, o: Obj, t: QTransform) -> "QPointF | None":
        if o.kind in LINES or self.mode:
            return None
        m = o.matrix()
        a, b = t.map(QPointF(*apply(m, o.w / 2, 0))), t.map(QPointF(*apply(m, o.w / 2, o.h)))
        d = math.hypot(a.x() - b.x(), a.y() - b.y()) or 1.0
        return QPointF(a.x() + (a.x() - b.x()) / d * TURN, a.y() + (a.y() - b.y()) / d * TURN)

    # ------------------------------------------------------------- mysz
    def _hit_handle(self, pos: QPointF):
        sel = self.selected()
        if len(sel) != 1 or self._editing is not None or self.mode == NODES:
            return None
        t = self._to_view()
        o = self._framed(sel[0])
        turn = self._turn_point(o, t)
        if turn is not None and math.hypot(turn.x() - pos.x(), turn.y() - pos.y()) <= HANDLE:
            return "turn"
        return next((i for i, q in self._handles(o, t).items()
                     if abs(q.x() - pos.x()) <= HANDLE and abs(q.y() - pos.y()) <= HANDLE), None)

    def _hit(self, pos) -> "Obj | None":
        x, y = self.at(pos)
        m = REACH * self._px()
        own = [o for o in self.objs if o.kind != PART]
        if self.tool == CONTENT and self.content is not None:
            found = None if self.group is not None else next((o for o in reversed(own) if not o.under and o.hit(x, y, m)), None)
            if found is None:
                i = self.content.hit(x, y, m, self.group, self.objs)
                found = self.part(id_of(i)) if i is not None else None
            if found is None:                               # cienki obiekt łatwiej przesunąć, gdy jest już zaznaczony
                found = next((o for o in self.selected() if o.kind == PART and replace(o, kind=IMAGE).hit(x, y, 0)), None)
            if found is not None or self.group is not None:
                return found
        # znak wodny zajmuje pół strony: najpierw to, co poza nim
        top = sorted(reversed(own), key=lambda o: (o.role == WATERMARK, o.under))
        # środek pustej ramki łapie tylko już zaznaczony obiekt
        return next((o for o in top if o.hit(x, y, m)),
                    next((o for o in top if o.id in self.selection and o.kind not in LINES
                          and replace(o, kind=IMAGE).hit(x, y, 0)), None))

    def mousePressEvent(self, e) -> None:
        if self.entry is None:
            return
        if self._drag is not None or self._panning is not None:
            e.accept()                                      # drugi przycisk w trakcie przeciągania
            return
        pos = e.position()
        if e.button() == Qt.MiddleButton or (e.button() == Qt.LeftButton and (self._space or self.locked)):
            self._panning, self._pan_button = pos, e.button()
            self.viewport().setCursor(Qt.ClosedHandCursor)
            e.accept()
            return
        if self.locked:
            e.accept()
            return
        if self.editing:
            if self._over_text(pos):
                super().mousePressEvent(e)
                return
            self.finish_text()
        if self.layer.active:
            self.setFocus(Qt.MouseFocusReason)
            self.layer.press(e)
            e.accept()
            return
        if e.button() != Qt.LeftButton:
            if e.button() == Qt.RightButton and self.tool in PICKING and not self.mode:
                o = self._hit(pos)
                if o is not None and o.id not in self.selection:
                    self.select((o.id,))
            e.accept()
            return
        self.setFocus(Qt.MouseFocusReason)
        x, y = self.at(pos)
        if self.tool in PICKING:
            self._press_select(e, pos, x, y)
        elif self.tool == INK:
            self._drag = {"kind": "ink", "points": [(x, y)]}
        else:
            self._drag = {"kind": "create", "start": (x, y), "pos": pos}
        e.accept()

    def _press_select(self, e, pos, x: float, y: float) -> None:
        if self.mode == NODES:
            o, point = self.selected()[0], self._hit_node(pos)
            if point is not None:
                shape = self.content.shape(o)
                if point in nodes.ends(shape):
                    self._node = point[0]
                back = inverse(self.content.shape_matrix(o))
                if back is not None:
                    self._drag = {"kind": "press_node", "pos": pos, "obj": o, "shape": shape, "point": point, "back": back}
                self.viewport().update()
                return
            self._node = None
            if self._nearest_on_path(pos)[0] <= REACH:
                self.viewport().update()
                return
            self._leave_mode()                              # klik obok kończy poprawianie węzłów
        handle = self._hit_handle(pos)
        if handle is not None:
            o = self.selected()[0]
            kind = "turn" if handle == "turn" else "end" if o.kind in LINES else "crop" if self.mode == CROP else "resize"
            self._drag = {"kind": kind, "obj": o, "handle": handle, "start": (x, y)}
            return
        o = self._hit(pos)
        multi = bool(e.modifiers() & (Qt.ShiftModifier | Qt.ControlModifier))
        if o is None and self.group is not None:            # klik poza grupą ją zamyka
            self.group = None
            self.modeChanged.emit()
            o = self._hit(pos)
        wide = o is not None and o.kind == PART and o.id not in self.selection and self.content.large(o.part.node, o)
        if o is None or wide:
            if not multi:
                self.select(())
            self._drag = {"kind": "band", "from": pos, "to": pos, "keep": self.selection, "click": o.id if wide else None}
            return
        if multi:
            self.select([i for i in self.selection if i != o.id] if o.id in self.selection else [*self.selection, o.id])
            if o.id not in self.selection:
                return
        elif o.id not in self.selection:
            self.select((o.id,))
        self._drag = {"kind": "press", "pos": pos, "start": (x, y), "objs": self.selected()}

    def mouseMoveEvent(self, e) -> None:
        pos = e.position()
        if self._panning is not None:
            d = pos - self._panning
            self._panning = pos
            self.horizontalScrollBar().setValue(self.horizontalScrollBar().value() - round(d.x()))
            self.verticalScrollBar().setValue(self.verticalScrollBar().value() - round(d.y()))
            return
        if self.editing and self._drag is None:
            super().mouseMoveEvent(e)
            self._update_cursor(pos)
            return
        if self.layer.active and not (self._space or self.locked):
            self.layer.move(e)
            return
        d = self._drag
        if d is None:
            self._update_cursor(pos)
            return
        x, y = self.at(pos)
        mods = e.modifiers()
        kind = d["kind"]
        if kind == "press" and (pos - d["pos"]).manhattanLength() > 4:
            kind = d["kind"] = "move"
        if kind == "press_node" and (pos - d["pos"]).manhattanLength() > 2:
            kind = d["kind"] = "node"
        if kind == "move":
            self._move(d, x, y, mods)
        elif kind == "resize":
            self._live = {d["obj"].id: self._resized(d["obj"], d["handle"], x, y, mods)}
        elif kind == "node":
            self._live = {d["obj"].id: self._moved_node(d, x, y)}
        elif kind == "crop":
            self._live = {d["obj"].id: self._cropped(d["obj"], d["handle"], x, y)}
        elif kind == "turn":
            self._live = {d["obj"].id: self._turned(d["obj"], x, y, mods)}
        elif kind == "end":
            self._live = {d["obj"].id: self._moved_end(d["obj"], d["handle"], x, y, mods)}
        elif kind == "create":
            if (pos - d["pos"]).manhattanLength() > 4 or d.get("obj") is not None:
                d["obj"] = o = self._created(*d["start"], x, y, mods)
                self._live = {o.id: o}
        elif kind == "ink":
            px, py = d["points"][-1]
            if math.hypot(x - px, y - py) >= 1.5 * self._px():
                d["points"].append((x, y))
            o = d["obj"] = replace(ink([d["points"]], **self._figure_style(INK)), id=d.get("id") or new_id())
            d["id"] = o.id
            self._live = {o.id: o}
        elif kind == "band":
            d["to"] = pos
            inv, _ = self._to_view().inverted()
            band = inv.mapRect(QRectF(d["from"], pos).normalized())
            hit = [] if self.group is not None else \
                [o.id for o in self.objs if o.kind != PART and band.intersects(
                    QRectF(QPointF(*o.bounds()[:2]), QPointF(*o.bounds()[2:])).adjusted(-.01, -.01, .01, .01))]
            if self.tool == CONTENT and self.content is not None:
                hit += [id_of(i) for i in self.content.within(*band.getCoords(), self.group, self.objs) if self.part(id_of(i)) is not None]
            new = set(hit)
            self.select([*(i for i in d["keep"] if i not in new), *hit])
        self.viewport().update()

    def mouseReleaseEvent(self, e) -> None:
        if self._panning is not None:
            if e.button() == self._pan_button:
                self._panning = None
                self._update_cursor()
            return
        if self.editing and self._drag is None:
            super().mouseReleaseEvent(e)
            self._update_cursor(e.position())
            return
        if self.layer.active:
            self.layer.release(e)
            return
        if self._drag is None or e.button() != Qt.LeftButton:
            return
        d, live = self._drag, self._live
        self._stop_drag()
        kind = d["kind"]
        if kind == "band" and d.get("click") is not None and (d["to"] - d["from"]).manhattanLength() <= 4:
            self.select([*d["keep"], d["click"]])
        elif kind == "create":
            self._finish_create(d)
        elif kind == "ink":
            o = d.get("obj") or ink([d["points"]], **self._figure_style(INK))
            self.commit([*self.objs, o])                    # narzędzie zostaje: następna kreska
        elif live:
            self.put(live)
            self.selectionChanged.emit()
        self.viewport().update()
        self._update_cursor(e.position())

    def mouseDoubleClickEvent(self, e) -> None:
        if self.editing:
            super().mouseDoubleClickEvent(e)
            return
        if self.layer.active and not self.locked:
            self.layer.double(e)
            e.accept()
            return
        if self.mode == NODES and not self.locked and e.button() == Qt.LeftButton:
            self._drag = None
            self._add_node(e.position())
            e.accept()
            return
        o = self._hit(e.position()) if self.tool in PICKING and not self.locked and e.button() == Qt.LeftButton else None
        if o is not None and o.kind == PART:
            self._drag = None
            self._enter(o, e.position())
        elif o is not None and o.role == WATERMARK:
            self._drag = None
            self.watermarkRequested.emit()
        elif o is not None and o.kind == TEXT:
            self._drag = None
            self.begin_text(o)
        e.accept()

    def _enter(self, o: Obj, pos=None) -> None:
        """Dwuklik albo Enter: do środka grupy, do wpisu, do węzłów, do przycinania."""
        if o.part.kind == D.GROUP:
            before = self.group
            self.open_group(o)
            inner = self._hit(pos) if pos is not None and self.group != before else None
            if inner is not None:
                self.select((inner.id,))
            return
        if o.part.kind == D.TEXT:
            self.begin_line(o, pos)
            return
        self.select((o.id,))
        self.set_mode({D.PATH: NODES, D.IMAGE: CROP}.get(o.part.kind, ""))

    def _add_node(self, pos) -> None:
        if self._hit_node(pos) is not None:
            return
        dist, i, t = self._nearest_on_path(pos)
        o = self.selected()[0]
        if dist > REACH:
            self._leave_mode()
            return
        shape, self._node = nodes.split(self.content.shape(o), i, min(0.98, max(0.02, t)))
        self.put({o.id: self.content.reshaped(o, shape)})
        self.selectionChanged.emit()

    def _mouse(self) -> "QPointF | None":
        p = self.viewport().mapFromGlobal(QCursor.pos())
        return QPointF(p) if self.viewport().rect().contains(p) else None

    def _over_text(self, pos) -> bool:
        """Czy mysz jest nad poprawianym tekstem albo właśnie go zaznacza."""
        return self.scene_.mouseGrabberItem() is self._item or \
            self._item.contains(self._item.mapFromScene(self.mapToScene(pos.toPoint())))

    def _update_cursor(self, pos=None) -> None:
        shape = Qt.ArrowCursor
        if self.editing:
            if pos is not None and self._over_text(pos):
                shape = Qt.IBeamCursor
        elif self._space or self.locked:
            shape = Qt.OpenHandCursor
        elif self.layer.active:
            self.layer.cursor(pos)
            return
        elif self.tool == TEXT:
            shape = Qt.IBeamCursor
        elif self.tool not in PICKING:
            shape = Qt.CrossCursor
        elif pos is not None and self.mode == NODES and self.selected():
            if self._hit_node(pos) is not None:
                shape = Qt.SizeAllCursor
            elif self._nearest_on_path(pos)[0] <= REACH:
                shape = Qt.CrossCursor
        elif pos is not None:
            handle = self._hit_handle(pos)
            if handle == "turn":
                shape = Qt.PointingHandCursor
            elif handle is not None:
                o = self.selected()[0]
                if o.kind in LINES:
                    shape = Qt.CrossCursor
                else:
                    dx, dy = BOX[handle][0] - .5, BOX[handle][1] - .5
                    rot = self.entry.rotation if self.entry else 0
                    a = (math.degrees(math.atan2(dy, dx)) + o.angle + rot) % 180
                    shape = (Qt.SizeHorCursor, Qt.SizeFDiagCursor, Qt.SizeVerCursor, Qt.SizeBDiagCursor)[round(a / 45) % 4]
            elif (o := self._hit(pos)) is not None and not (o.kind == PART and o.id not in self.selection
                                                            and self.content.large(o.part.node)):
                shape = Qt.SizeAllCursor
        self.viewport().setCursor(QCursor(shape))

    # ------------------------------------------------------------- zmiany kształtu
    def _figure_style(self, kind: str) -> dict:
        s = self.styles.get(kind)
        return {} if s is None else {"stroke": s.stroke, "width": s.width, "dash": s.dash, "fill": s.fill, "opacity": s.opacity}

    def _created(self, x0: float, y0: float, x1: float, y1: float, mods) -> Obj:
        old = self._drag.get("obj")
        base = self.styles.get(self.tool) or Obj(self.tool, 0, 0, 1, 1)
        if self.tool in LINES:
            x1, y1 = _snapped(x0, y0, x1, y1) if mods & Qt.ShiftModifier else (x1, y1)
            return replace(base, id=old.id if old else new_id(), x=x0, y=y0, w=x1 - x0, h=y1 - y0)
        if mods & Qt.ShiftModifier and self.tool != TEXT:
            s = max(abs(x1 - x0), abs(y1 - y0))
            x1, y1 = x0 + math.copysign(s, x1 - x0), y0 + math.copysign(s, y1 - y0)
        x, y, w, h = min(x0, x1), min(y0, y1), max(abs(x1 - x0), MIN_SIZE), max(abs(y1 - y0), MIN_SIZE)
        angle = self.upright if self.tool == TEXT else 0.0
        if angle in (90.0, -90.0):                          # pole stoi prosto na ekranie, choć strona jest obrócona
            x, y, w, h = x + w / 2 - h / 2, y + h / 2 - w / 2, h, w
        o = replace(base, id=old.id if old else new_id(), x=x, y=y, w=w, h=h, angle=angle)
        # pole tekstowe w trakcie rysowania widać jako ramkę
        return replace(o, kind=RECT, stroke=self.theme.accent, width=0.8, dash="dash", fill="", text="") if self.tool == TEXT else o

    def _finish_create(self, d: dict) -> None:
        o, tool = d.get("obj"), self.tool
        self._live = {}
        x, y = d["start"]
        if tool == TEXT:
            base = self.styles.get(TEXT) or Obj(TEXT, 0, 0, 1, 1)
            if o is not None and o.w > 3 * MIN_SIZE:
                t = replace(base, id=new_id(), x=o.x, y=o.y, w=o.w, h=o.h, angle=o.angle, wrap=True, text="")
            else:
                t = typeset.measured(replace(base, id=new_id(), x=0, y=0, w=1, h=1, text="", wrap=False, angle=self.upright))
                # kliknięty punkt = początek wiersza, w połowie jego wysokości
                ax, ay = apply(t.matrix(), 0.0, t.h / 2)
                t = t.moved(x - ax, y - ay)
            self.tool = SELECT
            self.toolChanged.emit(SELECT)
            self.begin_text(t, new=True)
            self._update_cursor()
            return
        if o is None:                                       # samo kliknięcie – obiekt zwykłej wielkości
            base = self.styles.get(tool) or Obj(tool, 0, 0, 1, 1)
            w, h = (100.0, 0.0) if tool in LINES else (100.0, 70.0)
            o = replace(base, id=new_id(), x=x - w / 2, y=y - h / 2, w=w, h=h)
        self.tool = SELECT
        self.toolChanged.emit(SELECT)
        self.add(o)

    def _move(self, d: dict, x: float, y: float, mods) -> None:
        dx, dy = x - d["start"][0], y - d["start"][1]
        if mods & Qt.ShiftModifier:
            dx, dy = (dx, 0.0) if abs(dx) >= abs(dy) else (0.0, dy)
        self._guides = []
        if not mods & Qt.AltModifier:
            dx, dy = self._snap(d["objs"], dx, dy)
        self._live = {o.id: o.moved(dx, dy) for o in d["objs"]}

    def _snap(self, objs, dx: float, dy: float) -> "tuple[float, float]":
        """Przyciąganie do krawędzi i środka strony oraz innych obiektów."""
        reach = SNAP * self._px()
        boxes = [o.bounds() for o in objs]
        box = (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))
        moving = {o.id for o in objs}
        others = [o.bounds() for o in self.objs if o.id not in moving and not o.under and not (o.part and o.part.removed)]
        out = []
        for axis, shift, size in ((0, dx, self._src_w), (1, dy, self._src_h)):
            lines = [0.0, size / 2, size]
            for b in others:
                lines += [b[axis], (b[axis] + b[axis + 2]) / 2, b[axis + 2]]
            mine = (box[axis] + shift, (box[axis] + box[axis + 2]) / 2 + shift, box[axis + 2] + shift)
            best = min(((abs(t - m), t - m, t) for t in lines for m in mine), default=None)
            if best is not None and best[0] <= reach:
                shift += best[1]
                t = best[2]
                self._guides.append((t, 0.0, t, self._src_h) if axis == 0 else (0.0, t, self._src_w, t))
            out.append(shift)
        return out[0], out[1]

    def _resized(self, o: Obj, handle: int, x: float, y: float, mods) -> Obj:
        m = o.matrix()
        lx, ly = apply(inverse(m), x, y)
        hx, hy = BOX[handle]
        x0, y0, x1, y1 = 0.0, 0.0, o.w, o.h
        least = min(MIN_SIZE, o.w, o.h) if o.kind == PART else MIN_SIZE
        x0, x1 = (min(lx, o.w - least), x1) if hx == 0 else (x0, max(lx, least)) if hx == 1 else (x0, x1)
        y0, y1 = (min(ly, o.h - least), y1) if hy == 0 else (y0, max(ly, least)) if hy == 1 else (y0, y1)
        corner = hx != .5 and hy != .5
        if o.kind == TEXT and not corner:                   # bok pola tekstowego: szerokość, w której tekst się zawija
            new = replace(o, w=max(x1 - x0, 3 * MIN_SIZE), wrap=True)
            new = typeset.measured(replace(new, align=o.align))
            return anchored(o, new, (1 - hx, 0), (1 - hx, 0))
        line = o.kind == PART and o.part.kind == D.TEXT
        keep = o.kind == TEXT or line or corner and (o.kind in (IMAGE, INK, PART) or bool(o.role)) != bool(mods & Qt.ShiftModifier)
        if keep:
            s = max((x1 - x0) / o.w, (y1 - y0) / o.h)
            if o.kind == TEXT:
                size = min(1000.0, max(2.0, round(o.size * s * 2) / 2))
                new = typeset.measured(replace(o, size=size, w=o.w * size / o.size))
                return anchored(o, new, (1 - hx, 1 - hy), (1 - hx, 1 - hy))
            fixed = 1 - hx, 1 - hy
            return anchored(o, replace(o, w=max(o.w * s, least), h=max(o.h * s, least)), fixed, fixed)
        cx, cy = apply(m, (x0 + x1) / 2, (y0 + y1) / 2)
        w, h = x1 - x0, y1 - y0
        return replace(o, x=cx - w / 2, y=cy - h / 2, w=w, h=h)

    @staticmethod
    def _turned(o: Obj, x: float, y: float, mods) -> Obj:
        cx, cy = o.center
        a = math.degrees(math.atan2(y - cy, x - cx)) + 90
        if mods & Qt.ShiftModifier:
            a = round(a / 15) * 15
        elif abs(a - round(a / 90) * 90) < 3 and not mods & Qt.AltModifier:
            a = round(a / 90) * 90
        return replace(o, angle=normalized(round(a, 1)))

    @staticmethod
    def _moved_end(o: Obj, end: int, x: float, y: float, mods) -> Obj:
        (x0, y0), (x1, y1) = o.corners()
        if end == 0:
            x0, y0 = _snapped(x1, y1, x, y) if mods & Qt.ShiftModifier else (x, y)
        else:
            x1, y1 = _snapped(x0, y0, x, y) if mods & Qt.ShiftModifier else (x, y)
        return replace(o, x=x0, y=y0, w=x1 - x0, h=y1 - y0)

    # ------------------------------------------------------------- klawiatura
    def focusNextPrevChild(self, forward: bool) -> bool:
        if self.editing or self.tool == FORM and not self.locked and self.layer.fields():
            return False                                    # Tab w tekście to odstęp, w formularzu – następne pole
        return super().focusNextPrevChild(forward)

    def keyPressEvent(self, e) -> None:
        if self.editing:
            if e.key() in (Qt.Key_Tab, Qt.Key_Backtab):     # scena przeniosłaby fokus
                if e.key() == Qt.Key_Tab:
                    self._item.insert("\t")
                e.accept()
                return
            super().keyPressEvent(e)
            return
        key, mods = e.key(), e.modifiers()
        if self.locked and key not in (Qt.Key_PageUp, Qt.Key_PageDown):
            e.ignore()
            return
        if key == Qt.Key_Space and not e.isAutoRepeat() and not (self.tool == FORM and self.layer.selected() is not None):
            self._space = True
            self._update_cursor()
        elif self.layer.active and key not in (Qt.Key_PageUp, Qt.Key_PageDown) and not e.matches(QKeySequence.Paste):
            if not self.layer.key(e):
                e.ignore()
                return
        elif key == Qt.Key_Escape:
            if self._drag is not None:
                self._drag, self._live, self._guides = None, {}, []
            elif self.mode:
                self._leave_mode()
            elif self.group is not None:
                self.close_group()
            elif self.tool == CONTENT and self.selection:
                self.select(())
            elif self.tool != SELECT:
                self.set_tool(SELECT)
            else:
                self.select(())
            self.viewport().update()
        elif key in (Qt.Key_Delete, Qt.Key_Backspace):
            self.delete_selected()
        elif key in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_F2):
            sel = self.selected()
            if len(sel) == 1 and sel[0].role == WATERMARK:
                self.watermarkRequested.emit()
            elif len(sel) == 1 and sel[0].kind == TEXT:
                self.begin_text(sel[0])
            elif self.mode:
                self._leave_mode()
            elif len(sel) == 1 and sel[0].kind == PART:
                self._enter(sel[0])
        elif key in (Qt.Key_Left, Qt.Key_Right, Qt.Key_Up, Qt.Key_Down) and self.selection:
            self._nudge(key, 10.0 if mods & Qt.ShiftModifier else 1.0)
        elif key == Qt.Key_PageUp:
            self.navigate.emit(-1)
        elif key == Qt.Key_PageDown:
            self.navigate.emit(1)
        elif e.matches(QKeySequence.SelectAll):
            parts = self.content.tops(self.group) if self.tool == CONTENT and self.content is not None else ()
            self.select([*(o.id for o in self.objs if o.kind != PART and self.group is None),
                         *(id_of(i) for i in parts if self.part(id_of(i)) is not None)])
        elif mods == Qt.ControlModifier and key == Qt.Key_D:
            self.duplicate_selected()
        elif e.matches(QKeySequence.Paste):
            self.pasteRequested.emit()
        elif e.matches(QKeySequence.Copy):
            self.copyRequested.emit()
        elif e.matches(QKeySequence.Cut):
            self.cutRequested.emit()
        else:
            e.ignore()
            return
        e.accept()

    def focusOutEvent(self, e) -> None:
        self._space = False
        super().focusOutEvent(e)

    def focusInEvent(self, e) -> None:
        super().focusInEvent(e)
        if self._item is not None:
            self._item.setFocus()

    def resume_text(self) -> None:
        """Po zmianie wyglądu w panelu pisze się dalej."""
        if self._item is not None and self.side is not None and self.side.isAncestorOf(self.window().focusWidget() or self):
            self.setFocus()

    def keyReleaseEvent(self, e) -> None:
        if e.key() == Qt.Key_Space and not e.isAutoRepeat() and self._space:
            self._space = False
            self._update_cursor()
        super().keyReleaseEvent(e)

    def _nudge(self, key, step: float) -> None:
        dx, dy = {Qt.Key_Left: (-step, 0), Qt.Key_Right: (step, 0), Qt.Key_Up: (0, -step), Qt.Key_Down: (0, step)}[key]
        inv, _ = self.page_transform().inverted()           # kierunek na ekranie
        v = inv.map(QPointF(dx, dy)) - inv.map(QPointF(0, 0))
        if self.mode == NODES:
            if self._node is not None:
                o = self.selected()[0]
                shape, m = self.content.shape(o), self.content.shape_matrix(o)
                back, p = inverse(m), shape[self._node][1][-2:]
                if back is not None:
                    x, y = apply(m, *p)
                    shape = nodes.moved(shape, (self._node, len(shape[self._node][1]) - 2), *apply(back, x + v.x(), y + v.y()))
                    self.put({o.id: self.content.reshaped(o, shape)}, "nudge")
            return
        if self.mode != CROP:
            self.put({o.id: o.moved(v.x(), v.y()) for o in self.selected()}, "nudge")

    # ------------------------------------------------------------- upuszczanie plików
    def dragEnterEvent(self, e) -> None:
        if e.mimeData().hasUrls() and not self.editing and not self.locked:
            e.acceptProposedAction()
        else:
            super().dragEnterEvent(e)

    def dragMoveEvent(self, e) -> None:
        if e.mimeData().hasUrls() and not self.editing and not self.locked:
            e.acceptProposedAction()
        else:
            super().dragMoveEvent(e)

    def dropEvent(self, e) -> None:
        paths = [u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()]
        if paths and not self.editing and not self.locked:
            e.acceptProposedAction()
            self.filesDropped.emit(paths, self.at(e.position()))
        else:
            super().dropEvent(e)


def _snapped(x0: float, y0: float, x1: float, y1: float) -> "tuple[float, float]":
    """Koniec linii pod kątem będącym wielokrotnością 15°."""
    n = math.hypot(x1 - x0, y1 - y0)
    a = round(math.atan2(y1 - y0, x1 - x0) / math.radians(15)) * math.radians(15)
    return x0 + n * math.cos(a), y0 + n * math.sin(a)


def _elsewhere(o: Obj, old: Obj) -> bool:
    """Czy obiekt treści wygląda inaczej tak, że strona musi go dopiero narysować: inne miejsce, kształt, wpis albo jego kolory."""
    return part_matrix(o) != part_matrix(old) or \
        any(getattr(o.part, k) != getattr(old.part, k) for k in ("nodes", "text", "inks", "wide"))
