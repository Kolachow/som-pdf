"""Odnośniki, komentarze i pola formularza na płótnie: zaznaczanie, rysowanie ramek, zakreślanie tekstu, wpisy w polach.
Płótno (EditView) przekazuje tu zdarzenia, gdy wybrane jest jedno z tych narzędzi; historię prowadzi okno."""
from __future__ import annotations

import math
from dataclasses import replace

from PySide6.QtCore import QEvent, QObject, QPointF, QRect, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QBrush, QColor, QCursor, QFont, QKeySequence, QPainter, QPainterPath, QPen, QPolygonF, QTransform
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QFrame, QLineEdit, QListWidget, QListWidgetItem, QPlainTextEdit, QWidget)

from ..edit import annots as A
from . import notes as nt
from .notes import COMMENT, FORM, HIGHLIGHT, LINK, STICKY, STRIKE, UNDERLINE, Note

FRAME = "#3B73B9"
HANDLE = 9
REACH = 6
CLICK = 4                                                   # px – krótszy ruch to kliknięcie
MIN_LINK = 4.0                                              # pt
TEXT_REACH = 40.0                                           # pt – dalej od tekstu zakreślanie się nie zaczyna
BOX = ((0, 0), (.5, 0), (1, 0), (1, .5), (1, 1), (.5, 1), (0, 1), (0, .5))
MIN_ENTRY = (46, 22)                                        # px


class NotesLayer(QObject):
    changed = Signal(object, str)                           # zmienione obiekty (removed – usunięte), klucz łączenia zmian
    filled = Signal(object, str)                            # pole, nowa wartość
    picked = Signal()                                       # zaznaczono coś innego

    def __init__(self, view) -> None:
        super().__init__(view)
        self.view = view
        self.notes: "tuple[Note, ...]" = ()
        self.current: "int | None" = None
        self.draft: "Note | None" = None                    # nowy odnośnik, który nie ma jeszcze celu
        self.style = HIGHLIGHT                              # co powstaje narzędziem COMMENT
        self.colors = dict(nt.COLORS)
        self.author = ""
        self.text = lambda: None                            # tekst strony (ustawia okno)
        self._words: "nt.PageText | None" = None
        self._drag: "dict | None" = None
        self._live: "Note | None" = None                    # zaznaczony w trakcie przeciągania
        self._span: tuple = ()                              # zaznaczany tekst
        self._fresh: "dict[int, Note]" = {}                 # strona jeszcze ich nie pokazuje
        self._entry: "QWidget | None" = None
        self._entry_note: "Note | None" = None
        self._placing = False

    # ------------------------------------------------------------- stan
    @property
    def tool(self) -> str:
        return self.view.tool

    @property
    def active(self) -> bool:
        return self.tool in nt.NOTE_TOOLS

    def load(self, notes: "tuple[Note, ...]", keep: bool = False) -> None:
        """Adnotacje strony. keep – ta sama strona (zostaje zaznaczenie)."""
        if not keep:
            self.finish()
            self.draft = self.current = None
            self._words = None
            self.arrived()
        self._drag = self._live = None
        self._span = ()
        self.notes = tuple(notes)
        if self.current is not None and self.draft is None and self.selected() is None:
            self.current = None
            self.picked.emit()
        self.view.viewport().update()

    def arrived(self) -> None:
        """Strona jest już narysowana ze zmianami."""
        self._fresh = {}

    def selected(self) -> "Note | None":
        if self.draft is not None:
            return self.draft
        return next((n for n in self.notes if n.id == self.current), None) if self.current is not None else None

    def select(self, note: "Note | None") -> None:
        new = note.id if note is not None else None
        if self.draft is not None and (note is None or note.id != self.draft.id):
            self.draft = None                               # odnośnik bez celu
        elif new == self.current:
            return
        self.current = new
        self.picked.emit()
        self.view.viewport().update()

    def visible(self) -> "list[Note]":
        kinds = nt.OF_TOOL.get(self.tool, ())
        return [n for n in self.notes if n.kind in kinds]

    def left(self) -> None:
        """Wybrano inne narzędzie."""
        self.finish()
        self._drag = self._live = None
        self._span = ()
        self.select(None)

    def put(self, note: Note, merge: str = "", pick: bool = True) -> None:
        """Zmieniony albo nowy obiekt. pick – zostaje zaznaczony."""
        old = next((n for n in self.notes if n.id == note.id), None)
        if old == note:
            return
        if pick:
            self.draft = None
            self.current = None if note.removed else note.id
        if not note.removed and (old is None or nt.looks(old) != nt.looks(note)):
            self._fresh[note.id] = note
        elif note.removed:
            self._fresh.pop(note.id, None)
        self.notes = tuple(n for n in (*(note if n.id == note.id else n for n in self.notes), *(() if old else (note,))) if not n.removed)
        self.changed.emit((note,), f"{merge} {note.id}" if merge else "")
        self.view.viewport().update()

    def edit(self, oid: int, values: dict, merge: str = "") -> None:
        """Zmiana z panelu."""
        n = self.draft if self.draft is not None and self.draft.id == oid else next((x for x in self.notes if x.id == oid), None)
        if n is None or n.locked:
            return
        new = replace(n, **values)
        if n is self.draft and not new.target:
            self.draft = new
        else:
            self.put(new, merge, n is self.draft or self.current == oid)

    def remove(self) -> None:
        n = self.selected()
        if n is None or n.kind == A.FIELD or n.locked:
            return
        if self.draft is not None:
            self.select(None)
            return
        self.put(replace(n, removed=True))
        self.picked.emit()

    # ------------------------------------------------------------- układ
    def _rect(self, n: Note) -> QPolygonF:
        t = self.view._to_view()
        return QPolygonF([t.map(QPointF(*c)) for c in ((n.x, n.y), (n.x + n.w, n.y), (n.x + n.w, n.y + n.h), (n.x, n.y + n.h))])

    def _hit(self, pos) -> "Note | None":
        x, y = self.view.at(pos)
        m = REACH * self.view._px()
        shown = self.visible()
        top = sorted(reversed(shown), key=lambda n: (n.kind != A.NOTE, n.kind == A.OTHER))
        hit = [n for n in top if n.hit(x, y, m if n.kind != A.FIELD else 0.0)]
        small = min(hit, key=lambda n: n.w * n.h) if hit and hit[0].kind in (A.LINK, A.OTHER, A.FIELD) else None
        return small or next(iter(hit), None)

    def _hit_handle(self, pos) -> "int | None":
        n = self.selected()
        if n is None or n.kind != A.LINK or n.locked:
            return None
        t = self.view._to_view()
        best = min(((QPointF(t.map(QPointF(n.x + n.w * fx, n.y + n.h * fy))) - QPointF(pos)).manhattanLength(), k)
                   for k, (fx, fy) in enumerate(BOX))
        return best[1] if best[0] <= HANDLE else None

    def _page_text(self) -> "nt.PageText | None":
        if self._words is None:
            self._words = self.text()
        return self._words

    def _upright_icon(self, x: float, y: float) -> Note:
        s = nt.ICON
        w, h = self.view._src_w, self.view._src_h
        n = nt.sticky(x, y, self.colors[STICKY], self.author)
        return replace(n, x=min(max(x, 0.0), max(0.0, w - s)), y=min(max(y, 0.0), max(0.0, h - s)))

    # ------------------------------------------------------------- mysz
    def press(self, e) -> None:
        pos = e.position()
        x, y = self.view.at(pos)
        if self.tool == FORM:
            self._press_field(pos)
            return
        if e.button() == Qt.RightButton:
            n = self._hit(pos)
            if n is not None:
                self.select(n)
            return
        if e.button() != Qt.LeftButton:
            return
        handle = self._hit_handle(pos) if self.tool == LINK else None
        if handle is not None:
            self._drag = {"kind": "size", "note": self.selected(), "handle": handle, "pos": pos}
            return
        hit = self._hit(pos)
        if self.tool == LINK:
            if hit is not None or (self.draft is not None and self.draft.contains(x, y)):
                if hit is not None and not (self.draft is not None and self.draft.contains(x, y)):
                    self.select(hit)
                self._drag = {"kind": "move", "note": self.selected(), "pos": pos, "start": (x, y)}
            else:
                self.select(None)
                self._drag = {"kind": "new", "pos": pos, "start": (x, y)}
            return
        if hit is not None and hit.kind == A.NOTE:
            self.select(hit)
            self._drag = {"kind": "move", "note": hit, "pos": pos, "start": (x, y)}
        elif self.style == STICKY:
            self._drag = {"kind": "sticky", "pos": pos, "start": (x, y), "hit": hit}
        else:
            words = self._page_text()
            at = words.at(x, y, TEXT_REACH) if words is not None else None
            self._drag = {"kind": "text", "pos": pos, "at": at, "hit": hit}

    def move(self, e) -> None:
        pos = e.position()
        d = self._drag
        if d is None:
            self.cursor(pos)
            return
        x, y = self.view.at(pos)
        moved = (pos - d["pos"]).manhattanLength() > CLICK
        if d["kind"] == "move" and (moved or self._live is not None) and not d["note"].locked:
            self._live = self._inside(d["note"].moved(x - d["start"][0], y - d["start"][1]))
        elif d["kind"] == "size":
            self._live = _resized(d["note"], d["handle"], x, y)
        elif d["kind"] == "new" and (moved or self._live is not None):
            x0, y0 = d["start"]
            base = self._live or Note(A.LINK, 0, 0, 0, 0, subtype="Link")
            self._live = replace(base, x=min(x0, x), y=min(y0, y), w=abs(x - x0), h=abs(y - y0))
        elif d["kind"] == "text" and d["at"] is not None and (moved or self._span):
            words = self._page_text()
            to = words.at(x, y)
            self._span = words.quads(d["at"], to) if to is not None else ()
        self.view.viewport().update()

    def _inside(self, n: Note) -> Note:
        """Nie dalej niż do brzegu strony."""
        return replace(n, x=min(max(n.x, 0.0), max(0.0, self.view._src_w - n.w)), y=min(max(n.y, 0.0), max(0.0, self.view._src_h - n.h)))

    def release(self, e) -> None:
        d, live, span = self._drag, self._live, self._span
        if d is None or e.button() != Qt.LeftButton:
            return
        self._drag = self._live = None
        self._span = ()
        if d["kind"] in ("move", "size") and live is not None:
            if self.draft is not None:
                self.draft = live
                self.picked.emit()
            else:
                self.put(live)
                self.picked.emit()
        elif d["kind"] == "new" and live is not None and live.w >= MIN_LINK and live.h >= MIN_LINK:
            self.draft, self.current = live, live.id
            self.picked.emit()
        elif d["kind"] == "sticky":
            if d["hit"] is not None:
                self.select(d["hit"])
            else:
                self.put(self._upright_icon(*d["start"]))
                self.picked.emit()
        elif d["kind"] == "text":
            if span:
                self.put(nt.mark(self.style, span, self.colors[self.style], self.author))
                self.picked.emit()
            else:
                self.select(d["hit"])
        self.view.viewport().update()
        self.cursor(e.position())

    def double(self, e) -> None:
        """Dwuklik zaznacza słowo."""
        if self.tool != COMMENT or self.style == STICKY or e.button() != Qt.LeftButton or self._hit(e.position()) is not None:
            return
        words = self._page_text()
        at = words.at(*self.view.at(e.position()), TEXT_REACH / 4) if words is not None else None
        if at is not None:
            quads = words.quads(*words.word(max(0, at - (at > 0 and (at >= len(words.chars) or words.chars[at].space)))))
            if quads:
                self._drag = None
                self.put(nt.mark(self.style, quads, self.colors[self.style], self.author))
                self.picked.emit()

    def cursor(self, pos=None) -> None:
        shape = Qt.ArrowCursor
        tip = ""
        if pos is not None:
            hit = self._hit(pos)
            handle = self._hit_handle(pos) if self.tool == LINK else None
            if handle is not None:
                dx, dy = BOX[handle][0] - .5, BOX[handle][1] - .5
                turned = bool(self.view.entry and self.view.entry.rotation in (90, 270))
                if dx and dy:
                    shape = Qt.SizeFDiagCursor if (dx * dy > 0) != turned else Qt.SizeBDiagCursor
                else:
                    shape = Qt.SizeHorCursor if bool(dx) != turned else Qt.SizeVerCursor
            elif self.tool == FORM:
                if hit is not None:
                    shape = Qt.ForbiddenCursor if not hit.field.fillable else \
                        Qt.IBeamCursor if hit.field.type == A.TEXT else Qt.PointingHandCursor
                    tip = hit.field.label or ""
            elif self.tool == LINK:
                x, y = self.view.at(pos)
                shape = Qt.SizeAllCursor if hit is not None or self.draft is not None and self.draft.contains(x, y) else Qt.CrossCursor
            elif hit is not None and (hit.kind == A.NOTE or self.style == STICKY):
                shape = Qt.PointingHandCursor
            else:
                shape = Qt.CrossCursor if self.style == STICKY else Qt.IBeamCursor
            if self.tool == COMMENT and hit is not None:
                tip = "\n".join(s for s in (hit.author, hit.text) if s)
        vp = self.view.viewport()
        vp.setCursor(QCursor(shape))
        if vp.toolTip() != tip:
            vp.setToolTip(tip)

    # ------------------------------------------------------------- klawiatura
    def key(self, e) -> bool:
        key = e.key()
        if key == Qt.Key_Escape:
            if self._drag is not None or self._span:
                self._drag = self._live = None
                self._span = ()
                self.view.viewport().update()
            elif self.current is not None or self.draft is not None:
                self.select(None)
            else:
                self.view.set_tool("select")
            return True
        if key in (Qt.Key_Delete, Qt.Key_Backspace):
            self.remove()
            return True
        if self.tool == FORM and key in (Qt.Key_Tab, Qt.Key_Backtab):
            return self.next_field(key == Qt.Key_Tab)
        if self.tool == FORM and key in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space, Qt.Key_F2):
            n = self.selected()
            if n is not None:
                self._open(n)
            return True
        n = self.selected()
        if key in (Qt.Key_Left, Qt.Key_Right, Qt.Key_Up, Qt.Key_Down) and n is not None and n.kind in (A.LINK, A.NOTE) and not n.locked:
            step = 10.0 if e.modifiers() & Qt.ShiftModifier else 1.0
            dx, dy = {Qt.Key_Left: (-step, 0), Qt.Key_Right: (step, 0), Qt.Key_Up: (0, -step), Qt.Key_Down: (0, step)}[key]
            inv, _ = self.view.page_transform().inverted()
            v = inv.map(QPointF(dx, dy)) - inv.map(QPointF(0, 0))
            new = self._inside(n.moved(v.x(), v.y()))
            if self.draft is not None:
                self.draft = new
                self.view.viewport().update()
            else:
                self.put(new, "nudge")
            return True
        return False

    # ------------------------------------------------------------- pola
    def fields(self) -> "list[Note]":
        return [n for n in self.notes if n.kind == A.FIELD and n.field.fillable]

    def _press_field(self, pos) -> None:
        self.finish()
        n = self._hit(pos)
        self.select(n)
        if n is not None:
            self._open(n)

    def clear(self) -> None:
        """Puste pole."""
        n = self.selected()
        if n is not None and n.kind == A.FIELD and n.field.fillable:
            self.finish(False)
            n = self.selected()
            empty = "Off" if n.field.type in (A.CHECK, A.RADIO) else ""
            if n.value != empty:
                self.filled.emit(n, empty)

    def _open(self, n: Note) -> None:
        """Wpis w polu albo przełączenie kratki."""
        n = next((x for x in self.notes if x.id == n.id), n)
        f = n.field
        if not f.fillable:
            return
        w = f.widgets[f.this]
        if f.type in (A.CHECK, A.RADIO):
            on = w.on or "Yes"
            if n.value != on:
                self.filled.emit(n, on)
            elif f.type == A.CHECK or not f.flags & A.NO_OFF:
                self.filled.emit(n, "Off")
            return
        if f.type == A.TEXT and f.flags & A.MULTILINE:
            box = QPlainTextEdit()
            box.setPlainText(n.value)
            box.selectAll()
        elif f.type == A.TEXT:
            box = QLineEdit()
            box.setMaxLength(max(f.max_len or nt.MAX_TEXT, len(n.value)))
            box.setText(n.value.replace("\n", " "))
            box.setAlignment({1: Qt.AlignHCenter, 2: Qt.AlignRight}.get(f.align, Qt.AlignLeft) | Qt.AlignVCenter)
            box.selectAll()
        elif f.flags & A.COMBO:
            box = QComboBox()
            for value, text in f.options:
                box.addItem(text, value)
            box.setEditable(bool(f.flags & A.EDIT))
            at = next((k for k, (v, t) in enumerate(f.options) if v == n.value), next((k for k, (v, t) in enumerate(f.options) if t == n.value), -1))
            box.setCurrentIndex(at)
            if box.isEditable():
                box.setInsertPolicy(QComboBox.NoInsert)
                box.setEditText(dict(f.options).get(n.value, n.value))
                box.lineEdit().selectAll()
            box.activated.connect(lambda _i: self.finish())
        else:
            box = QListWidget()
            box.setSelectionMode(QAbstractItemView.ExtendedSelection if f.flags & A.MULTI else QAbstractItemView.SingleSelection)
            chosen = set(n.value.split("\n"))
            for value, text in f.options:
                it = QListWidgetItem(text, box)
                it.setData(Qt.UserRole, value)
                it.setSelected(value in chosen)
        box.setObjectName("FieldEntry")
        box.setParent(self.view.viewport())
        box.setAccessibleName(f.label or f.name)
        if isinstance(box, QFrame) and not isinstance(box, QComboBox):
            box.setFrameShape(QFrame.Box)
        self._entry, self._entry_note = box, n
        self._entry_was = self._entered()                   # kontrolka nie odda każdej wartości dokładnie
        box.installEventFilter(self)
        if isinstance(box, QComboBox) and box.isEditable():
            box.lineEdit().installEventFilter(self)
        self.place()
        box.show()
        box.setFocus(Qt.OtherFocusReason)
        if isinstance(box, QComboBox) and not box.isEditable():
            QTimer.singleShot(0, lambda: box.showPopup() if self._entry is box else None)
        self.view.viewport().update()

    def place(self) -> None:
        """Pole wpisu dokładnie na polu strony."""
        box, n = self._entry, self._entry_note
        if box is None:
            return
        r = self._rect(n).boundingRect()
        scale = 1.0 / self.view._px()
        w, h = (n.h, n.w) if n.sideways else (n.w, n.h)
        turned = n.sideways != (self.view.entry.rotation in (90, 270))
        rect = r.toAlignedRect()
        if turned:                                          # pole leży bokiem – wpis stoi prosto
            rect = QRect(rect.left(), rect.top(), max(rect.height(), 160), max(rect.width(), MIN_ENTRY[1]))
        rect = QRect(rect.left(), rect.top(), max(rect.width(), MIN_ENTRY[0]), max(rect.height(), MIN_ENTRY[1]))
        size = nt.field_size(n.field, n.value, max(4.0, w), max(4.0, h)) if n.field.type == A.TEXT or n.field.flags & A.COMBO else n.field.size or 10.0
        font = QFont(nt.field_family())
        font.setPixelSize(max(9, round(size * scale)))
        if box.font() != font:
            box.setFont(font)
            if isinstance(box, QComboBox):
                box.view().setFont(font)
        if box.geometry() != rect:
            box.setGeometry(rect)

    def _entered(self) -> str:
        box, f = self._entry, self._entry_note.field
        if isinstance(box, QLineEdit):
            return box.text()
        if isinstance(box, QPlainTextEdit):
            return nt.plain(box.document())[:max(f.max_len or nt.MAX_TEXT, len(self._entry_note.value))]
        if isinstance(box, QComboBox):
            if box.isEditable():
                text = box.currentText()
                if box.currentIndex() >= 0 and box.itemText(box.currentIndex()) == text:
                    return box.currentData()
                return next((v for v, t in f.options if t == text), text)
            return box.currentData() if box.currentIndex() >= 0 else self._entry_note.value
        return "\n".join(box.item(k).data(Qt.UserRole) for k in range(box.count()) if box.item(k).isSelected())

    def finish(self, keep: bool = True) -> None:
        """Koniec wpisu w polu; keep=False – bez zmiany."""
        box, n = self._entry, self._entry_note
        if box is None:
            return
        value = self._entered() if keep else n.value
        if value == self._entry_was:                        # nic nie wpisano
            value = n.value
        self._entry = self._entry_note = None
        box.removeEventFilter(self)
        focused = box.isAncestorOf(box.window().focusWidget() or box.window()) or box.hasFocus()
        box.hide()
        box.deleteLater()
        if focused:
            self.view.setFocus()
        if value != n.value:
            self.filled.emit(n, value)
        self.view.viewport().update()

    def next_field(self, forward: bool = True) -> bool:
        """Do następnego pola strony."""
        was = self._entry_note or self.selected()
        self.finish()
        fields = self.fields()
        if not fields:
            return False
        at = next((k for k, n in enumerate(fields) if was is not None and n.id == was.id), None)
        n = fields[0 if forward else -1] if at is None else fields[(at + (1 if forward else -1)) % len(fields)]
        self.select(n)
        self._reveal(n)
        if n.field.type not in (A.CHECK, A.RADIO) and not (n.field.type == A.CHOICE and n.field.flags & A.COMBO and not n.field.flags & A.EDIT):
            self._open(n)                                   # kratka i lista rozwijana czekają na spację
        else:
            self.view.setFocus()
        return True

    def _reveal(self, n: Note) -> None:
        t = self.view.page_transform()
        self.view.ensureVisible(t.mapRect(QRectF(n.x, n.y, n.w, n.h)), 30, 30)

    def eventFilter(self, obj, e) -> bool:
        box = self._entry
        if box is None:
            return False
        kind = e.type()
        if kind == QEvent.ShortcutOverride and (e.matches(QKeySequence.Undo) or e.matches(QKeySequence.Redo)):
            e.accept()                                      # cofanie liter we wpisie
            return True
        if kind == QEvent.KeyPress:
            key = e.key()
            if key in (Qt.Key_Tab, Qt.Key_Backtab):
                self.next_field(key == Qt.Key_Tab)
                return True
            if key == Qt.Key_Escape:
                self.finish(False)
                return True
            if key in (Qt.Key_Return, Qt.Key_Enter) and not (isinstance(box, QPlainTextEdit) and not e.modifiers() & Qt.ControlModifier):
                if isinstance(box, QComboBox) and not box.isEditable() and not e.modifiers():
                    box.showPopup()
                    return True
                self.finish()
                return True
        elif kind == QEvent.FocusOut and e.reason() not in (Qt.PopupFocusReason, Qt.ActiveWindowFocusReason):
            QTimer.singleShot(0, lambda: self.finish() if self._entry is box and not box.hasFocus() and
                              not (isinstance(box, QComboBox) and (box.view().isVisible() or box.isEditable() and box.lineEdit().hasFocus())) else None)
        elif kind == QEvent.Wheel and isinstance(box, QComboBox):
            return True
        return False

    # ------------------------------------------------------------- rysowanie
    def paint(self, p: QPainter) -> None:
        """Układ ekranu."""
        t = self.view._to_view()
        if not self.active:
            return
        for n in self._fresh.values():
            if self._live is None or n.id != self._live.id:
                self._paint_note(p, n, t)
        if self.tool == FORM:
            self._paint_fields(p)
        elif self.tool == LINK:
            self._paint_links(p)
        sel = self._live or self.selected()
        if self._live is not None and self._live.kind == A.NOTE:
            self._paint_note(p, self._live, t)
        if self._span:
            color = QColor(self.colors[self.style])
            self._paint_mark(p, self.style, self._span, color, t)
        if sel is None or self.tool == FORM:
            return
        accent = QColor(FRAME)
        p.setPen(QPen(accent, 1.6))
        p.setBrush(Qt.NoBrush)
        if sel.kind == A.MARK and sel.quads:
            path = QPainterPath()
            path.setFillRule(Qt.WindingFill)
            for q in sel.quads:
                path.addPolygon(_quad(q, t))
                path.closeSubpath()
            p.drawPath(path.simplified())
        else:
            p.drawPolygon(self._rect(sel))
        if sel.kind == A.LINK and not sel.locked and not (self._drag and self._drag["kind"] == "move"):
            p.setBrush(QColor("#FFFFFF"))
            for fx, fy in BOX:
                q = t.map(QPointF(sel.x + sel.w * fx, sel.y + sel.h * fy))
                p.drawRoundedRect(QRectF(q.x() - HANDLE / 2, q.y() - HANDLE / 2, HANDLE, HANDLE), 2, 2)

    def _paint_links(self, p: QPainter) -> None:
        soft = QColor(FRAME)
        soft.setAlphaF(0.10)
        p.setPen(QPen(QColor(FRAME), 1.2, Qt.DashLine))
        p.setBrush(soft)
        for n in self.visible():
            if self._live is None or n.id != self._live.id:
                p.drawPolygon(self._rect(n))
        if self.draft is not None and self._live is None or self._live is not None:
            p.drawPolygon(self._rect(self._live or self.draft))

    def _paint_fields(self, p: QPainter) -> None:
        soft = QColor(FRAME)
        soft.setAlphaF(0.16)
        off = QColor("#808080")
        off.setAlphaF(0.12)
        for n in self.visible():
            if n.kind != A.FIELD:
                continue
            p.setPen(Qt.NoPen)
            p.setBrush(soft if n.field.fillable else off)
            p.drawPolygon(self._rect(n))
            if n.field.type == A.CHOICE and n.field.flags & A.COMBO and n.field.fillable:
                self._paint_arrow(p, n)
            if n.id == self.current:
                p.setPen(QPen(QColor(FRAME), 1.8))
                p.setBrush(Qt.NoBrush)
                p.drawPolygon(self._rect(n))
        if self._entry is not None and not self._placing:
            self._placing = True
            QTimer.singleShot(0, self._replace_entry)

    def _paint_arrow(self, p: QPainter, n: Note) -> None:
        """Strzałka listy rozwijanej na końcu pola (tylko na ekranie: w pliku rysuje ją czytnik)."""
        corners, k = list(self._rect(n)), n.turn // 90
        o, right, low = (corners[(i + k) % 4] for i in (0, 1, 3))
        w, h = math.hypot(right.x() - o.x(), right.y() - o.y()), math.hypot(low.x() - o.x(), low.y() - o.y())
        side = min(h, 24.0, w * .4)
        if side < 8:
            return
        p.save()
        p.setTransform(QTransform((right.x() - o.x()) / w, (right.y() - o.y()) / w, (low.x() - o.x()) / h, (low.y() - o.y()) / h,
                                  o.x(), o.y()), True)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#DCE5F2"))
        edge = max(1.5, n.field.widgets[n.field.this].width / self.view._px() + 0.5)     # ramka pola zostaje widoczna
        p.drawRect(QRectF(w - side, edge, side - edge, h - 2 * edge))
        p.setPen(QPen(QColor("#33486B"), max(1.2, side / 14), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.setBrush(Qt.NoBrush)
        x, y, s = w - side / 2, h / 2, side / 5
        p.drawPolyline(QPolygonF([QPointF(x - s, y - s / 2), QPointF(x, y + s / 2), QPointF(x + s, y - s / 2)]))
        p.restore()

    def _replace_entry(self) -> None:
        self._placing = False
        self.place()

    def _paint_note(self, p: QPainter, n: Note, t: QTransform) -> None:
        if n.kind == A.MARK:
            self._paint_mark(p, n.subtype, n.quads, QColor(n.color), t)
        elif n.kind == A.NOTE:
            p.save()
            p.setTransform(t)
            p.translate(n.x, n.y)
            p.scale(n.w / 20.0, n.h / 20.0)
            path = QPainterPath()
            path.addRoundedRect(QRectF(1, 1, 18, 14.5), 3.5, 3.5)
            tail = QPainterPath()
            tail.addPolygon(QPolygonF([QPointF(5.5, 15), QPointF(5.5, 19), QPointF(10, 15)]))
            p.setPen(QPen(QColor("#5A4A00"), 1))
            p.setBrush(QColor(n.color or nt.COLORS[STICKY]))
            p.drawPath(path.united(tail))
            p.restore()

    @staticmethod
    def _paint_mark(p: QPainter, subtype: str, quads, color: QColor, t: QTransform) -> None:
        p.save()
        if subtype == HIGHLIGHT:
            p.setCompositionMode(QPainter.CompositionMode_Multiply)
            p.setPen(Qt.NoPen)
            p.setBrush(QBrush(color))
            for q in quads:
                p.drawPolygon(_quad(q, t))
        elif subtype in (UNDERLINE, STRIKE, "Squiggly"):
            k = 0.45 if subtype == STRIKE else 0.07
            for (ax, ay), (bx, by), (cx, cy), (dx, dy) in quads:
                a = t.map(QPointF(cx + (ax - cx) * k, cy + (ay - cy) * k))
                b = t.map(QPointF(dx + (bx - dx) * k, dy + (by - dy) * k))
                top, low = t.map(QPointF(ax, ay)), t.map(QPointF(cx, cy))
                p.setPen(QPen(color, max(1.0, ((top - low).manhattanLength()) / 16)))
                p.drawLine(a, b)
        p.restore()


def _quad(q, t: QTransform) -> QPolygonF:
    a, b, c, d = (t.map(QPointF(*v)) for v in q)
    return QPolygonF([a, b, d, c])


def _resized(n: Note, handle: int, x: float, y: float) -> Note:
    fx, fy = BOX[handle]
    x0, y0, x1, y1 = n.x, n.y, n.x + n.w, n.y + n.h
    if fx == 0:
        x0 = min(x, x1 - MIN_LINK)
    elif fx == 1:
        x1 = max(x, x0 + MIN_LINK)
    if fy == 0:
        y0 = min(y, y1 - MIN_LINK)
    elif fy == 1:
        y1 = max(y, y0 + MIN_LINK)
    return replace(n, x=x0, y=y0, w=x1 - x0, h=y1 - y0)
