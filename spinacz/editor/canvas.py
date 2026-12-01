"""Płótno edytora: strona z podglądu (PageView) i dopisane obiekty na wierzchu – zaznaczanie, przesuwanie, uchwyty, rysowanie
i pisanie w miejscu. Płótno nie trzyma historii: każda skończona zmiana to sygnał committed z nową listą obiektów."""
from __future__ import annotations

import math
from dataclasses import replace

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import (QColor, QCursor, QGuiApplication, QKeySequence, QPainter, QPen, QTextCursor, QTextDocument, QTransform)
from PySide6.QtWidgets import QApplication, QGraphicsItem, QGraphicsTextItem, QGraphicsView, QWidget

from ..edit.dom import apply, inverse
from ..preview import PageView
from . import draw, typeset
from .objects import (ARROW, ELLIPSE, IMAGE, INK, LINE, LINES, MIN_SIZE, RECT, TEXT, WATERMARK, Obj, ink, new_id, normalized)

SELECT = "select"
TOOLS = (SELECT, TEXT, RECT, ELLIPSE, LINE, ARROW, INK)
HANDLE = 9                                                  # px
REACH = 6                                                   # px – jak blisko trzeba trafić
TURN = 26                                                   # px – odległość uchwytu obrotu
FRAME = "#3B73B9"                                           # kartka jest biała w obu motywach
SNAP = 6                                                    # px
MAX_TEXT = 20000
PASTE_STEP = 12.0                                           # pt
BOX = ((0, 0), (.5, 0), (1, 0), (1, .5), (1, 1), (.5, 1), (0, 1), (0, .5))


def plain(text: str) -> str:
    """Tekst bez znaków sterujących (tabulator → odstępy)."""
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\t", "    ")
    return "".join(c for c in text if c == "\n" or c >= " ")[:MAX_TEXT]


def written(d: QTextDocument) -> str:
    """Wpisany tekst; toPlainText() zamieniłoby twarde spacje na zwykłe."""
    return d.toRawText().replace("\u2029", "\n").replace("\u2028", "\n").replace("\ufdd0", "").replace("\ufdd1", "")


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
        if e.key() == Qt.Key_Escape:
            self.view.finish_text()
            self.view.setFocus()
            e.accept()
            return
        if e.matches(QKeySequence.Copy) or e.matches(QKeySequence.Cut):      # sam tekst: na płótnie jest powiększony
            c = self.textCursor()
            if c.hasSelection():
                QGuiApplication.clipboard().setText(c.selectedText().replace("\u2029", "\n").replace("\u2028", "\n"))
                if e.matches(QKeySequence.Cut):
                    c.removeSelectedText()
            e.accept()
            return
        if e.matches(QKeySequence.Paste):                   # sam tekst, bez cudzego formatowania
            self.textCursor().insertText(plain(QGuiApplication.clipboard().text()))
            e.accept()
            return
        super().keyPressEvent(e)

    def dropEvent(self, e) -> None:
        if e.mimeData().hasText():
            self.textCursor().insertText(plain(e.mimeData().text()))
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
        self._panning: "QPointF | None" = None
        self._pan_button = Qt.LeftButton
        self._space = False
        self.side: "QWidget | None" = None                  # panel, którego użycie nie kończy pisania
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

    # ------------------------------------------------------------- stan
    def load(self, objs: "tuple[Obj, ...]", selection: "tuple[int, ...]" = ()) -> None:
        self._drop_text()
        self._stop_drag()
        self.objs = objs
        ids = {o.id for o in objs}
        self.select(tuple(i for i in selection if i in ids), force=True)
        self.viewport().update()

    def selected(self) -> "list[Obj]":
        if self._editing is not None:
            return [self._editing]
        return [o for o in self.objs if o.id in self.selection]

    def select(self, ids, force: bool = False) -> None:
        ids = tuple(ids)
        if ids != self.selection or force:
            self.selection = ids
            self.selectionChanged.emit()
            self.viewport().update()

    def _stop_drag(self) -> None:
        self._live, self._drag, self._guides = {}, None, []

    def set_tool(self, tool: str) -> None:
        self.finish_text()
        self._stop_drag()
        if tool != self.tool:
            self.tool = tool
            if tool != SELECT:
                self.select(())
            self.toolChanged.emit(tool)
        self._update_cursor()

    def commit(self, objs, merge: str = "") -> None:
        objs = tuple(objs)
        self._stop_drag()
        if objs != self.objs:
            self.objs = objs
            # łączą się tylko zmiany tych samych obiektów
            self.committed.emit(objs, f"{merge} {self.selection}" if merge else "")
        self.viewport().update()

    def replace_selected(self, fn, merge: str = "") -> None:
        """Zmiana zaznaczonych (z panelu): fn(obj) → obj."""
        if self._editing is not None:
            o = fn(self._editing)
            self._editing = replace(o, text=written(self._item.document()))
            typeset.setup(self._item.document(), self._editing)
            self._restyle()
            self.selectionChanged.emit()
            return
        if self.selection:
            self.commit([self._fit(fn(o)) if o.id in self.selection else o for o in self.objs], merge)
            self.selectionChanged.emit()

    @staticmethod
    def _fit(o: Obj) -> Obj:
        return typeset.measured(o) if o.kind == TEXT else o

    def add(self, *objs: Obj) -> None:
        self.finish_text()
        self.commit([*self.objs, *objs])
        self.select([o.id for o in objs])

    def delete_selected(self) -> None:
        if self._editing is None and self.selection:
            keep = [o for o in self.objs if o.id not in self.selection]
            self.selection = ()
            self.commit(keep)
            self.selectionChanged.emit()

    def duplicate_selected(self) -> None:
        self.paste([o for o in self.objs if o.id in self.selection])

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

    def reorder(self, to_front: bool) -> None:
        sel = [o for o in self.objs if o.id in self.selection]
        rest = [o for o in self.objs if o.id not in self.selection]
        self.commit([*rest, *sel] if to_front else [*sel, *rest])

    # ------------------------------------------------------------- tekst
    def begin_text(self, o: Obj, new: bool = False) -> None:
        self.finish_text()
        self._stop_drag()
        self._editing, self._new_text = o, new
        item = self._item = _TextItem(self)
        d = item.document()
        d.setDocumentMargin(0)
        d.setUseDesignMetrics(True)
        typeset.setup(d, o)
        d.setPlainText(o.text)
        self._restyle()
        d.contentsChanged.connect(self._text_changed)
        item.left.connect(self.finish_text)
        self.scene_.addItem(item)
        self._place_text()
        self.select((o.id,))
        self.setFocus()
        item.setFocus(Qt.MouseFocusReason)
        c = item.textCursor()
        c.movePosition(QTextCursor.End)
        if not new:
            c.select(QTextCursor.Document)
        item.setTextCursor(c)
        self.viewport().update()

    def _restyle(self) -> None:
        d = self._item.document()
        d.blockSignals(True)
        d.setUndoRedoEnabled(False)                         # cofanie w polu dotyczy samego tekstu
        typeset.style(d, self._editing)
        c = self._item.textCursor()
        ch = c.charFormat()
        ch.setFont(typeset.qfont(self._editing))
        ch.setForeground(QColor(self._editing.color))
        c.setCharFormat(ch)
        d.setUndoRedoEnabled(True)
        d.blockSignals(False)
        self._text_changed()

    def _text_changed(self) -> None:
        if self._item is None:
            return
        self._editing = typeset.measured(replace(self._editing, text=written(self._item.document())))
        d = self._item.document()
        d.blockSignals(True)
        typeset.fit(d, self._editing)
        d.blockSignals(False)
        self._place_text()
        self.viewport().update()

    def _place_text(self) -> None:
        o = self._editing
        t = QTransform.fromScale(1 / typeset.K, 1 / typeset.K) * draw.transform(o) * self.page_transform()
        self._item.setTransform(t)
        self._item.setOpacity(max(0.35, o.opacity))

    def _drop_text(self) -> None:
        item, self._item, self._editing = self._item, None, None
        if item is not None:
            item.left.disconnect()
            item.document().contentsChanged.disconnect(self._text_changed)
            self.scene_.removeItem(item)

    def finish_text(self) -> None:
        if self._item is None:
            return
        o = typeset.measured(replace(self._editing, text=written(self._item.document())))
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
        for o in self.objs:
            live = self._live.get(o.id)
            if (o.under and live is None) or (self._editing is not None and o.id == self._editing.id):
                continue
            draw.paint(p, live or o, self.images)
        for o in self._live.values():
            if all(x.id != o.id for x in self.objs):
                draw.paint(p, o, self.images)               # właśnie powstaje
        p.restore()
        if self._guides:
            p.setPen(QPen(QColor(self.theme.sage), 0))
            for g in self._guides:
                p.drawLine(QPointF(*g[:2]), QPointF(*g[2:]))
        p.restore()
        p.save()
        p.resetTransform()
        p.setRenderHint(QPainter.Antialiasing)
        self._draw_selection(p)
        p.restore()

    def _draw_selection(self, p: QPainter) -> None:
        t = self._to_view()
        accent = QColor(FRAME)
        line = QPen(accent, 1.4)
        shown = [self._editing] if self._editing is not None else [self._live.get(o.id, o) for o in self.selected()]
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
        use = (0, 2, 3, 4, 6, 7) if o.kind == TEXT else range(8)
        pts = {i: t.map(QPointF(*apply(m, BOX[i][0] * o.w, BOX[i][1] * o.h))) for i in use}
        # bardzo mały obiekt: zostają tylko narożniki, żeby dało się go złapać
        wide = math.hypot(pts[2].x() - pts[0].x(), pts[2].y() - pts[0].y())
        tall = math.hypot(pts[6].x() - pts[0].x(), pts[6].y() - pts[0].y())
        return {i: q for i, q in pts.items() if i % 2 == 0 or (wide if i in (1, 5) else tall) > 3.2 * HANDLE}

    def _turn_point(self, o: Obj, t: QTransform) -> "QPointF | None":
        if o.kind in LINES:
            return None
        m = o.matrix()
        a, b = t.map(QPointF(*apply(m, o.w / 2, 0))), t.map(QPointF(*apply(m, o.w / 2, o.h)))
        d = math.hypot(a.x() - b.x(), a.y() - b.y()) or 1.0
        return QPointF(a.x() + (a.x() - b.x()) / d * TURN, a.y() + (a.y() - b.y()) / d * TURN)

    # ------------------------------------------------------------- mysz
    def _hit_handle(self, pos: QPointF):
        sel = self.selected()
        if len(sel) != 1 or self._editing is not None:
            return None
        t = self._to_view()
        turn = self._turn_point(sel[0], t)
        if turn is not None and math.hypot(turn.x() - pos.x(), turn.y() - pos.y()) <= HANDLE:
            return "turn"
        return next((i for i, q in self._handles(sel[0], t).items()
                     if abs(q.x() - pos.x()) <= HANDLE and abs(q.y() - pos.y()) <= HANDLE), None)

    def _hit(self, pos) -> "Obj | None":
        x, y = self.at(pos)
        m = REACH * self._px()
        # znak wodny zajmuje pół strony: najpierw to, co poza nim
        top = sorted(reversed(self.objs), key=lambda o: (o.role == WATERMARK, o.under))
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
            inside = self._item.contains(self._item.mapFromScene(self.mapToScene(pos.toPoint())))
            if inside:
                super().mousePressEvent(e)
                return
            self.finish_text()
        if e.button() != Qt.LeftButton:
            if e.button() == Qt.RightButton and self.tool == SELECT:
                o = self._hit(pos)
                if o is not None and o.id not in self.selection:
                    self.select((o.id,))
            e.accept()
            return
        self.setFocus(Qt.MouseFocusReason)
        x, y = self.at(pos)
        if self.tool == SELECT:
            self._press_select(e, pos, x, y)
        elif self.tool == INK:
            self._drag = {"kind": "ink", "points": [(x, y)]}
        else:
            self._drag = {"kind": "create", "start": (x, y), "pos": pos}
        e.accept()

    def _press_select(self, e, pos, x: float, y: float) -> None:
        handle = self._hit_handle(pos)
        if handle is not None:
            o = self.selected()[0]
            kind = "turn" if handle == "turn" else "end" if o.kind in LINES else "resize"
            self._drag = {"kind": kind, "obj": o, "handle": handle, "start": (x, y)}
            return
        o = self._hit(pos)
        multi = bool(e.modifiers() & (Qt.ShiftModifier | Qt.ControlModifier))
        if o is None:
            if not multi:
                self.select(())
            self._drag = {"kind": "band", "from": pos, "to": pos, "keep": self.selection}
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
        if kind == "move":
            self._move(d, x, y, mods)
        elif kind == "resize":
            self._live = {d["obj"].id: self._resized(d["obj"], d["handle"], x, y, mods)}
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
            hit = [o.id for o in self.objs if band.intersects(QRectF(QPointF(*o.bounds()[:2]), QPointF(*o.bounds()[2:]))
                                                              .adjusted(-.01, -.01, .01, .01))]
            self.select([*(i for i in d["keep"] if i not in hit), *hit])
        self.viewport().update()

    def mouseReleaseEvent(self, e) -> None:
        if self._panning is not None:
            if e.button() == self._pan_button:
                self._panning = None
                self._update_cursor()
            return
        if self.editing and self._drag is None:
            super().mouseReleaseEvent(e)
            return
        if self._drag is None or e.button() != Qt.LeftButton:
            return
        d, live = self._drag, self._live
        self._stop_drag()
        kind = d["kind"]
        if kind == "create":
            self._finish_create(d)
        elif kind == "ink":
            o = d.get("obj") or ink([d["points"]], **self._figure_style(INK))
            self.commit([*self.objs, o])                    # narzędzie zostaje: następna kreska
        elif live:
            self.commit([live.get(o.id, o) for o in self.objs])
            self.selectionChanged.emit()
        self.viewport().update()
        self._update_cursor(e.position())

    def mouseDoubleClickEvent(self, e) -> None:
        if self.editing:
            super().mouseDoubleClickEvent(e)
            return
        o = self._hit(e.position()) if self.tool == SELECT and not self.locked else None
        if o is not None and o.role == WATERMARK:
            self._drag = None
            self.watermarkRequested.emit()
        elif o is not None and o.kind == TEXT:
            self._drag = None
            self.begin_text(o)
        e.accept()

    def _update_cursor(self, pos=None) -> None:
        if self.editing:
            self.viewport().unsetCursor()
            return
        shape = Qt.ArrowCursor
        if self._space or self.locked:
            shape = Qt.OpenHandCursor
        elif self.tool == TEXT:
            shape = Qt.IBeamCursor
        elif self.tool != SELECT:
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
            elif self._hit(pos) is not None:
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
        others = [o.bounds() for o in self.objs if o.id not in moving and not o.under]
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
        x0, x1 = (min(lx, o.w - MIN_SIZE), x1) if hx == 0 else (x0, max(lx, MIN_SIZE)) if hx == 1 else (x0, x1)
        y0, y1 = (min(ly, o.h - MIN_SIZE), y1) if hy == 0 else (y0, max(ly, MIN_SIZE)) if hy == 1 else (y0, y1)
        corner = hx != .5 and hy != .5
        if o.kind == TEXT and not corner:                   # bok pola tekstowego: szerokość, w której tekst się zawija
            new = replace(o, w=max(x1 - x0, 3 * MIN_SIZE), wrap=True)
            new = typeset.measured(replace(new, align=o.align))
            return _anchored(o, new, (1 - hx, 0))
        keep = o.kind == TEXT or corner and (o.kind in (IMAGE, INK) or bool(o.role)) != bool(mods & Qt.ShiftModifier)
        if keep:
            s = max((x1 - x0) / o.w, (y1 - y0) / o.h)
            if o.kind == TEXT:
                size = min(1000.0, max(2.0, round(o.size * s * 2) / 2))
                new = typeset.measured(replace(o, size=size, w=o.w * size / o.size))
                return _anchored(o, new, (1 - hx, 1 - hy))
            return _anchored(o, replace(o, w=max(o.w * s, MIN_SIZE), h=max(o.h * s, MIN_SIZE)), (1 - hx, 1 - hy))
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
        return False if self.editing else super().focusNextPrevChild(forward)     # Tab w tekście to odstęp

    def keyPressEvent(self, e) -> None:
        if self.editing:
            if e.key() in (Qt.Key_Tab, Qt.Key_Backtab):     # scena przeniosłaby fokus
                if e.key() == Qt.Key_Tab:
                    self._item.textCursor().insertText("    ")
                e.accept()
                return
            super().keyPressEvent(e)
            return
        key, mods = e.key(), e.modifiers()
        if self.locked and key not in (Qt.Key_PageUp, Qt.Key_PageDown):
            e.ignore()
            return
        if key == Qt.Key_Space and not e.isAutoRepeat():
            self._space = True
            self._update_cursor()
        elif key == Qt.Key_Escape:
            if self._drag is not None:
                self._drag, self._live, self._guides = None, {}, []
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
        elif key in (Qt.Key_Left, Qt.Key_Right, Qt.Key_Up, Qt.Key_Down) and self.selection:
            self._nudge(key, 10.0 if mods & Qt.ShiftModifier else 1.0)
        elif key == Qt.Key_PageUp:
            self.navigate.emit(-1)
        elif key == Qt.Key_PageDown:
            self.navigate.emit(1)
        elif e.matches(QKeySequence.SelectAll):
            self.select([o.id for o in self.objs])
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
        self.commit([o.moved(v.x(), v.y()) if o.id in self.selection else o for o in self.objs], "nudge")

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


def _anchored(old: Obj, new: Obj, corner: "tuple[float, float]") -> Obj:
    """Nowy rozmiar, a wskazany róg (ułamki boków) zostaje na miejscu."""
    ax, ay = apply(old.matrix(), corner[0] * old.w, corner[1] * old.h)
    bx, by = apply(new.matrix(), corner[0] * new.w, corner[1] * new.h)
    return new.moved(ax - bx, ay - by)
