"""Odnośniki, komentarze i pola formularza w edytorze (bez okien): z adnotacji strony na obiekty ekranu i z powrotem na
zmiany (edit.annots). Położenie – układ strony na ekranie, tak jak w objects.Obj. Obiekty są niezmienne."""
from __future__ import annotations

import datetime
import functools
import itertools
import math
import re
from dataclasses import dataclass, field, replace
from typing import NamedTuple

import pymupdf as fitz
from PySide6.QtCore import QUrl

from ..edit import annots as A
from ..edit import overlay as ov
from ..edit.dom import Matrix, apply, inverse
from . import draw, typeset
from .objects import RECT, TEXT, Obj

LINK, COMMENT, FORM = "link", "comment", "form"             # narzędzia
NOTE_TOOLS = (LINK, COMMENT, FORM)
OF_TOOL = {LINK: (A.LINK,), COMMENT: (A.MARK, A.NOTE, A.OTHER), FORM: (A.FIELD,)}
ICON = 20.0                                                 # bok znaczka notatki (pt)
HIGHLIGHT, UNDERLINE, STRIKE, STICKY = "Highlight", "Underline", "StrikeOut", "Text"
COLORS = {HIGHLIGHT: "#FFE14D", UNDERLINE: "#2E9E5B", STRIKE: "#D0342C", STICKY: "#FFD24D"}
SCHEMES = ("http", "https", "mailto", "tel")
MAX_TEXT = 4000
MAX_LINES = 1500                                            # przy większej liczbie wierszy kolumn nie szukamy
PAD = 2.0                                                   # odstęp wpisu od brzegu pola

_ids = itertools.count(1)
Box = "tuple[float, float, float, float]"


@dataclass(frozen=True)
class Note:
    kind: str                                               # annots.LINK MARK NOTE FIELD OTHER
    x: float
    y: float
    w: float
    h: float
    id: int = field(default_factory=lambda: next(_ids))
    index: int = -1                                         # miejsce na liście adnotacji strony (-1: nowa)
    subtype: str = ""
    quads: "tuple[tuple[tuple[float, float], ...], ...]" = ()    # czworokąty: górne lewy i prawy, dolne lewy i prawy róg
    text: str = ""
    author: str = ""
    date: str = ""
    color: str = ""
    target: str = ""                                        # odnośnik – jak annots.Item.target
    removed: bool = False
    locked: bool = False
    field: "A.Field | None" = None
    value: str = ""
    turn: int = 0                                           # o ile wpis w polu jest obrócony (zgodnie z zegarem)

    @property
    def sideways(self) -> bool:
        return self.turn in (90, 270)

    def contains(self, x: float, y: float, margin: float = 0.0) -> bool:
        return self.x - margin <= x <= self.x + self.w + margin and self.y - margin <= y <= self.y + self.h + margin

    def hit(self, x: float, y: float, margin: float) -> bool:
        if self.kind == A.MARK and self.quads:
            return any(_inside(x, y, q, margin) for q in self.quads)
        return self.contains(x, y, margin)

    def moved(self, dx: float, dy: float) -> "Note":
        return replace(self, x=self.x + dx, y=self.y + dy)


def _inside(x: float, y: float, quad, margin: float) -> bool:
    xs, ys = [p[0] for p in quad], [p[1] for p in quad]
    if not (min(xs) - margin <= x <= max(xs) + margin and min(ys) - margin <= y <= max(ys) + margin):
        return False
    a, b, c, d = quad[0], quad[1], quad[3], quad[2]         # dookoła
    sides = [(q[0] - p[0]) * (y - p[1]) - (q[1] - p[1]) * (x - p[0]) for p, q in ((a, b), (b, c), (c, d), (d, a))]
    slack = margin * max(1.0, max(math.dist(a, b), math.dist(b, c)))
    return all(s >= -slack for s in sides) or all(s <= slack for s in sides)


def _box(points) -> "tuple[float, float, float, float]":
    xs, ys = zip(*points)
    return min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)


def _corners(x0, y0, x1, y1):
    return ((x0, y0), (x1, y0), (x1, y1), (x0, y1))


def looks(n: Note) -> tuple:
    """To, co widać na stronie."""
    return (True,) if n.removed else () if n.kind == A.LINK else (n.x, n.y, n.w, n.h, n.quads, n.color, n.value)


# ---- z adnotacji ------------------------------------------------------------------------------

def from_item(item: A.Item, page: Matrix) -> Note:
    """page – ov.page_matrix: ekran → układ strony PDF."""
    screen = inverse(page)
    if item.kind == A.NOTE:                                 # ikona zawsze stoi prosto, zaczepiona lewym górnym rogiem
        (x, y), w, h = apply(screen, item.rect[0], item.rect[3]), item.rect[2] - item.rect[0], item.rect[3] - item.rect[1]
    else:
        x, y, w, h = _box([apply(screen, *p) for p in _corners(*item.rect)])
    quads = tuple(tuple(apply(screen, *q[k:k + 2]) for k in (0, 2, 4, 6)) for q in item.quads)
    return Note(item.kind, x, y, w, h, index=item.index, subtype=item.subtype, quads=quads, text=item.text, author=item.author,
                date=item.date, color=item.color, target=item.target, locked=item.locked, field=item.field,
                value=item.field.value if item.field is not None else "",
                turn=_turn(screen, item.field.widgets[item.field.this].rotate) if item.field is not None else 0)


def _turn(screen: Matrix, rotate: int) -> int:
    """Kierunek pisania w polu na ekranie: 0, 90, 180 albo 270 (zgodnie z zegarem)."""
    a = math.radians(rotate)
    vx, vy = math.cos(a), math.sin(a)
    return round(math.degrees(math.atan2(screen[1] * vx + screen[3] * vy, screen[0] * vx + screen[2] * vy)) / 90) * 90 % 360


def date_text(pdf_date: str) -> str:
    m = re.match(r"D:(\d{4})(\d\d)(\d\d)(\d\d)?(\d\d)?", pdf_date)
    if not m:
        return ""
    try:
        return datetime.datetime(*(int(v or 0) for v in m.groups())).strftime("%d.%m.%Y, %H:%M")
    except ValueError:
        return ""


# ---- odnośniki --------------------------------------------------------------------------------

def target_kind(target: str) -> str:
    """web, mail, page albo other."""
    if target.startswith("uri:mailto:"):
        return "mail"
    if target.startswith("uri:"):
        return "web" if QUrl(target[4:]).scheme().lower() in SCHEMES or not QUrl(target[4:]).scheme() else "other"
    return "page" if target.startswith(("page:", "to:")) else "other"


def web_target(text: str) -> "str | None":
    """Adres wpisany przez użytkownika → cel odnośnika (None: to nie jest adres)."""
    text = text.strip()
    if not text or any(c.isspace() for c in text) or len(text) > 2000:
        return None
    if not re.match(r"[A-Za-z][A-Za-z0-9+.-]*:(?!\d)", text):
        text = "https://" + text
    url = QUrl(text, QUrl.StrictMode if "%" in text else QUrl.TolerantMode)
    if not url.isValid():
        url = QUrl(text, QUrl.TolerantMode)
    scheme = url.scheme().lower()
    if not url.isValid() or scheme not in SCHEMES:
        return None
    if scheme in ("http", "https") and not url.host():
        return None
    return "uri:" + bytes(url.toEncoded()).decode("ascii")


def mail_target(text: str) -> "str | None":
    text = text.strip()
    if text.lower().startswith("mailto:"):
        text = text[7:]
    if not re.fullmatch(r"[^@\s<>\"(),;:\\?&]+@[^@\s<>\"(),;:\\?&]+\.[^@\s<>\"(),;:\\?&]+", text) or len(text) > 250:
        return None
    return "uri:" + bytes(QUrl("mailto:" + text).toEncoded()).decode("ascii")


def shown_target(target: str) -> str:
    """Adres do pokazania w polu panelu."""
    if not target.startswith("uri:"):
        return ""
    url = QUrl(target[4:])
    text = url.toDisplayString() if url.isValid() else target[4:]
    return text[7:] if text.lower().startswith("mailto:") else text


# ---- tekst strony pod zakreślenia -------------------------------------------------------------

class Char(NamedTuple):
    line: int
    box: "tuple[float, float, float, float]"                # w układzie wiersza (wzdłuż, w poprzek)
    space: bool


class Line(NamedTuple):
    dir: "tuple[float, float]"
    first: int
    last: int


class PageText:
    """Znaki strony w kolejności czytania (układ ekranu)."""

    def __init__(self, page: fitz.Page) -> None:
        self.chars: "list[Char]" = []
        self.lines: "list[Line]" = []
        self._areas: "list[tuple[float, float, float, float]] | None" = None
        flags = fitz.TEXT_PRESERVE_WHITESPACE | fitz.TEXT_PRESERVE_LIGATURES | fitz.TEXT_MEDIABOX_CLIP
        # page.get_text() na chwilę zmieniłoby obrót strony w dokumencie
        tp = fitz.TextPage(page._get_textpage(None, flags, fitz.Matrix(1, 0, 0, 1, 0, 0)))
        for block in tp.extractRAWDICT().get("blocks", ()):
            for line in block.get("lines", ()):
                dx, dy = line["dir"]
                first = len(self.chars)
                for span in line["spans"]:
                    for ch in span["chars"]:
                        along = [(x * dx + y * dy, -x * dy + y * dx) for x, y in _corners(*ch["bbox"])] \
                            if abs(dx) > 0.999 or abs(dy) > 0.999 else self._tilted(line, span, ch)
                        us, vs = zip(*along)
                        self.chars.append(Char(len(self.lines), (min(us), min(vs), max(us), max(vs)), ch["c"].isspace()))
                if len(self.chars) > first:
                    self.lines.append(Line((dx, dy), first, len(self.chars)))

    @staticmethod
    def _tilted(line, span, ch):
        dx, dy = line["dir"]
        q = fitz.recover_char_quad(line["dir"], span, ch)
        return [(p.x * dx + p.y * dy, -p.x * dy + p.y * dx) for p in (q.ul, q.ur, q.ll, q.lr)]

    def _columns(self) -> "list[tuple[float, float, float, float]]":
        """Obszar każdego wiersza; na szerokość taki, jak najdłuższy z sąsiednich wierszy tej samej kolumny."""
        boxes = []
        for line in self.lines:
            part = [c.box for c in self.chars[line.first:line.last]]
            boxes.append((min(b[0] for b in part), min(b[1] for b in part), max(b[2] for b in part), max(b[3] for b in part)))
        out = []
        for line, (u0, v0, u1, v1) in zip(self.lines, boxes):
            lo, hi, gap = u0, u1, 2 * (v1 - v0)
            for other, (a0, b0, a1, b1) in zip(self.lines, boxes) if len(boxes) <= MAX_LINES else ():
                if other.dir == line.dir and b0 - gap <= v1 and v0 <= b1 + gap and \
                        min(u1, a1) - max(u0, a0) >= min(u1 - u0, a1 - a0) / 2:
                    lo, hi = min(lo, a0), max(hi, a1)
            out.append((lo, v0, hi, v1))
        return out

    def at(self, x: float, y: float, far: float = math.inf) -> "int | None":
        """Miejsce między znakami najbliższe punktowi (None: w pobliżu nie ma tekstu)."""
        if self._areas is None:
            self._areas = self._columns()
        best, found = (math.inf, math.inf), None
        for line, (u0, v0, u1, v1) in zip(self.lines, self._areas):
            dx, dy = line.dir
            u, v = x * dx + y * dy, -x * dy + y * dx
            across = max(v0 - v, 0.0, v - v1)
            row = [c.box for c in self.chars[line.first:line.last]]
            d = math.hypot(max(u0 - u, 0.0, u - u1), 3 * across), max(row[0][0] - u, 0.0, u - row[-1][2])
            if d < best:
                best, found = d, (line, u, across)
        if found is None:
            return None
        line, u, across = found
        i = min(range(line.first, line.last), key=lambda k: max(self.chars[k].box[0] - u, 0.0, u - self.chars[k].box[2]))
        u0, _, u1, _ = self.chars[i].box
        return i + (u > (u0 + u1) / 2) if math.hypot(max(u0 - u, 0.0, u - u1), across) <= far else None

    def quads(self, a: int, b: int) -> tuple:
        """Czworokąty tekstu między dwoma miejscami – po jednym na wiersz."""
        a, b = min(a, b), max(a, b)
        out = []
        for line in self.lines:
            part = self.chars[max(a, line.first):min(b, line.last)]
            while part and part[0].space:
                part = part[1:]
            while part and part[-1].space:
                part = part[:-1]
            if not part:
                continue
            u0, v0 = min(c.box[0] for c in part), min(c.box[1] for c in part)
            u1, v1 = max(c.box[2] for c in part), max(c.box[3] for c in part)
            dx, dy = line.dir
            out.append(tuple((u * dx - v * dy, u * dy + v * dx) for u, v in ((u0, v0), (u1, v0), (u0, v1), (u1, v1))))
        return tuple(out)

    def word(self, i: int) -> "tuple[int, int]":
        """Słowo, w którym jest to miejsce."""
        if not self.chars:
            return 0, 0
        i = min(i, len(self.chars) - 1)
        a = b = i
        line = self.chars[i].line
        while a > 0 and self.chars[a - 1].line == line and not self.chars[a - 1].space:
            a -= 1
        while b < len(self.chars) and self.chars[b].line == line and not self.chars[b].space:
            b += 1
        return a, b


def mark(subtype: str, quads: tuple, color: str, author: str = "") -> Note:
    return Note(A.MARK, *_box([p for q in quads for p in q]), subtype=subtype, quads=quads, color=color, author=author)


def sticky(x: float, y: float, color: str, author: str = "") -> Note:
    return Note(A.NOTE, x, y, ICON, ICON, subtype=STICKY, color=color, author=author)


# ---- zmiany -----------------------------------------------------------------------------------

def plain(document) -> str:
    """Tekst pola wielowierszowego (toPlainText zamienia twarde spacje na zwykłe)."""
    return document.toRawText().replace("\u2029", "\n").replace("\u2028", "\n")


def _pdf_text(s: str) -> str:
    return fitz.get_pdf_str(s.replace("\n", "\r"))


def _ascii(s: str) -> str:
    return "(" + s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)") + ")"


def _color(color: str) -> str:
    return "[" + typeset.rgb(color).decode() + "]"


def _nums(values) -> str:
    return "[" + " ".join(f"{v:.3f}".rstrip("0").rstrip(".") for v in values) + "]"


def _raw_box(n: Note, back: Matrix) -> "tuple[float, float, float, float]":
    if n.kind == A.NOTE:
        x, y = apply(back, n.x, n.y)
        return x, y - n.h, x + n.w, y
    x, y, w, h = _box([apply(back, *p) for p in _corners(n.x, n.y, n.x + n.w, n.y + n.h)])
    return x, y, x + w, y + h


def target_entries(target: str) -> "tuple[tuple[str, str], ...]":
    if target.startswith("uri:"):
        return ("A", f"<</S/URI/URI{_ascii(target[4:])}>>"), ("Dest", "null"), (A.TARGET, "null")
    if target.startswith("to:"):                            # strona nowego dokumentu: numer zna dopiero zapis
        numbers = " ".join(str(int(v)) for v in target.split(":")[1:])
        return ("A", "null"), ("Dest", "[0/Fit]"), (A.TARGET, f"[{numbers}]")
    return ()


def changes(base: "tuple[A.Item, ...]", notes: "tuple[Note, ...]", page: Matrix) -> "tuple[A.Change, ...]":
    """Zmiany adnotacji strony. notes – tylko zmienione i nowe."""
    items = {i.index: i for i in base}
    stamp = fitz.get_pdf_now()
    out = []
    for n in notes:
        old = items.get(n.index) if n.index >= 0 else None
        if n.index >= 0 and old is None:
            continue
        if n.removed:
            if old is not None:
                out.append(A.Change(n.index, "delete"))
            continue
        if n.kind == A.FIELD:
            if old is not None and old.field is not None and n.value != old.field.value:
                out.append(A.Change(n.index, "value", looks=field_looks(n.field, n.value), value=n.value))
            continue
        entries: "list[tuple[str, str]]" = []
        looks: tuple = ()
        rect = _raw_box(n, page)
        if old is None:
            entries += [("Type", "/Annot"), ("Subtype", "/" + n.subtype), ("F", "28" if n.kind == A.NOTE else "4")]
        was = from_item(old, page) if old is not None else None
        moved = was is None or any(abs(getattr(was, k) - getattr(n, k)) > 0.01 for k in "xywh")
        if n.kind == A.LINK:
            if moved:
                entries.append(("Rect", _nums(rect)))
            if was is None:
                entries.append(("Border", "[0 0 0]"))
            if was is None or was.target != n.target:
                entries += target_entries(n.target)
        else:
            if was is None or was.text != n.text:
                entries += [("Contents", _pdf_text(n.text)), ("RC", "null")]
            if was is None or was.author != n.author:
                entries.append(("T", _pdf_text(n.author) if n.author else "null"))
            if n.kind == A.MARK and (was is None or was.color != n.color):
                raw = [[apply(page, *p) for p in q] for q in n.quads]
                entries.append(("C", _color(n.color)))
                if was is None:
                    entries.append(("QuadPoints", _nums([v for q in raw for p in q for v in p])))
                look = mark_look(n.subtype, raw, n.color)
                if look is not None:
                    entries.append(("Rect", _nums(look.box)))
                    looks = (look,)
            elif n.kind == A.NOTE and (moved or was.color != n.color):
                entries += [("C", _color(n.color)), ("Rect", _nums(rect))]
                if was is None:
                    entries.append(("Name", "/Comment"))
                looks = (note_look(n),)
            if entries:
                entries.append(("M", fitz.get_pdf_str(stamp)))
        if entries:
            out.append(A.Change(n.index, "add" if old is None else "set", tuple(entries), looks))
    return tuple(out)


# ---- wygląd -----------------------------------------------------------------------------------

def mark_look(subtype: str, quads, color: str) -> "A.Look | None":
    """quads – układ strony PDF: rogi górne lewy i prawy, dolne lewy i prawy."""
    body, points, res = [], [], ()
    paint = typeset.rgb(color)
    for (ax, ay), (bx, by), (cx, cy), (dx, dy) in quads:
        h = math.hypot(cx - ax, cy - ay)
        points += [(ax, ay), (bx, by), (cx, cy), (dx, dy)]
        if subtype == HIGHLIGHT:
            body.append(typeset.numbers(ax, ay) + b" m " + typeset.numbers(bx, by) + b" l " + typeset.numbers(dx, dy) + b" l "
                        + typeset.numbers(cx, cy) + b" l h f")
        elif subtype in (UNDERLINE, STRIKE, "Squiggly"):
            k = 0.45 if subtype == STRIKE else 0.07         # ile wysokości nad dolnym brzegiem
            x0, y0, x1, y1 = cx + (ax - cx) * k, cy + (ay - cy) * k, dx + (bx - dx) * k, dy + (by - dy) * k
            width = max(0.5, h / 16)
            body.append(typeset.numbers(width) + b" w " + typeset.numbers(x0, y0) + b" m " + typeset.numbers(x1, y1) + b" l S")
        else:
            return None
    if not points:
        return None
    if subtype == HIGHLIGHT:
        gs = ov.Res.make("ExtGState", [("<</Type/ExtGState/BM/Multiply>>", None)])
        res = (gs,)
        content = b"/" + gs.name.encode() + b" gs " + paint + b" rg\n" + b"\n".join(body)
    else:
        content = paint + b" RG\n" + b"\n".join(body)
    x, y, w, h = _box(points)
    return A.Look(content, (x - 1, y - 1, x + w + 1, y + h + 1), resources=res)


def note_look(n: Note) -> A.Look:
    """Znaczek notatki: kartka z trzema kreskami."""
    s = n.w / 20.0
    ink = "#5A4A00" if n.color.upper() == COLORS[STICKY].upper() else "#333333"
    body = [typeset.rgb(n.color) + b" rg " + typeset.rgb(ink) + b" RG 1 w",
            b"1 4.5 m 1 2.6 2.6 1 4.5 1 c 15.5 1 l 17.4 1 19 2.6 19 4.5 c 19 12 l 19 13.9 17.4 15.5 15.5 15.5 c 10 15.5 l 5.5 19 l "
            b"5.5 15.5 l 4.5 15.5 l 2.6 15.5 1 13.9 1 12 c h B",
            b"1.3 w 1 J 5 5.4 m 15 5.4 l 5 8.3 m 15 8.3 l 5 11.2 m 11.5 11.2 l S"]
    content = b"q " + typeset.numbers(s, 0, 0, -s, 0, n.h) + b" cm\n" + b"\n".join(body) + b"\nQ"
    return A.Look(content, (0.0, 0.0, n.w, n.h))


def field_family(size: float = 0.0) -> str:
    return next((f for f in ("Arial", "Segoe UI") if f in typeset.families()), typeset.default_family())


def field_size(f: A.Field, value: str, w: float, h: float) -> float:
    """Wysokość pisma wpisu: podana w polu albo dobrana do jego wysokości."""
    if f.size > 0:
        return f.size
    if f.type == A.TEXT and f.flags & A.MULTILINE:
        size = 12.0
        while size > 4 and typeset.measured(Obj(TEXT, 0, 0, max(8.0, w - 2 * PAD), 1, text=value or " ", font=field_family(), size=size,
                                                wrap=True)).h > h - 2 * PAD:
            size -= 0.5
        return size
    size = max(4.0, min(12.0, (h - 2 * 1.0) / 1.25))
    while size > 4 and value and not f.flags & A.COMB and \
            typeset.measured(Obj(TEXT, 0, 0, 1, 1, text=value, font=field_family(), size=size)).w > w - 2 * PAD:
        size -= 0.5
    return size


def field_looks(f: A.Field, value: str) -> "tuple[A.Look | None, ...]":
    """Wygląd każdego miejsca pola z tą wartością (kratka bez własnego wyglądu dostaje zwykły znak)."""
    return _field_looks(f._replace(this=0), value)          # pole na wielu stronach: raz dla wszystkich


@functools.lru_cache(maxsize=32)
def _field_looks(f: A.Field, value: str) -> "tuple[A.Look | None, ...]":
    if f.type in (A.CHECK, A.RADIO):
        return tuple(None if w.on else _tick(w, f) for w in f.widgets)
    return tuple(_text_look(f, value, w) for w in f.widgets)


def _turned(w: A.Widget) -> "tuple[float, float, tuple[float, ...]]":
    """(szerokość, wysokość, macierz) wyglądu miejsca, które może być obrócone."""
    dx, dy = w.rect[2] - w.rect[0], w.rect[3] - w.rect[1]
    if w.rotate == 90:
        return dy, dx, (0.0, 1.0, -1.0, 0.0, dx, 0.0)
    if w.rotate == 180:
        return dx, dy, (-1.0, 0.0, 0.0, -1.0, dx, dy)
    if w.rotate == 270:
        return dy, dx, (0.0, -1.0, 1.0, 0.0, 0.0, dy)
    return dx, dy, (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)


def _tick(w: A.Widget, f: A.Field) -> A.Look:
    dx, dy, m = _turned(w)
    s = min(dx, dy)
    body = b"q " + typeset.rgb(f.color) + b" RG " + typeset.numbers(s * 0.12) + b" w 1 J 1 j " + \
        typeset.numbers(dx / 2 - s * 0.28, dy / 2) + b" m " + typeset.numbers(dx / 2 - s * 0.08, dy / 2 - s * 0.22) + b" l " + \
        typeset.numbers(dx / 2 + s * 0.3, dy / 2 + s * 0.26) + b" l S Q"
    return A.Look(body, (0.0, 0.0, dx, dy), m)


def _frame(w: A.Widget, dx: float, dy: float, cells: int = 0) -> bytes:
    """Tło, ramka i przegródki pola."""
    out = b""
    if w.back:
        out += b"q " + typeset.rgb(w.back) + b" rg " + typeset.numbers(0, 0, dx, dy) + b" re f Q\n"
    if w.border and w.width > 0:
        k = w.width / 2
        out += b"q " + typeset.rgb(w.border) + b" RG " + typeset.numbers(w.width) + b" w " + \
            typeset.numbers(k, k, dx - 2 * k, dy - 2 * k) + b" re" + \
            b"".join(b" " + typeset.numbers(dx * i / cells, 0) + b" m " + typeset.numbers(dx * i / cells, dy) + b" l" for i in range(1, cells)) + b" S Q\n"
    return out


def _text_look(f: A.Field, value: str, w: A.Widget) -> A.Look:
    dx, dy, m = _turned(w)
    flip = (1.0, 0.0, 0.0, -1.0, 0.0, dy)                   # układ ekranu → układ wyglądu
    edge = PAD + (w.width if w.border else 0.0)
    size = field_size(f, value, dx, dy)
    align = ("left", "center", "right")[f.align] if 0 <= f.align <= 2 else "left"
    base = Obj(TEXT, edge, 0, max(2.0, dx - 2 * edge), 1, font=field_family(), size=size, color=f.color, align=align)
    objs: "list[Obj]" = []
    if f.type == A.CHOICE and not f.flags & A.COMBO:
        objs, rects = _list(f, value, base, dx, dy, edge)
    else:
        rects = []
        text = dict(f.options).get(value, value) if f.type == A.CHOICE else value
        if f.type == A.TEXT and f.flags & A.COMB and f.max_len and not f.flags & A.MULTILINE:
            cell = dx / f.max_len
            for i, ch in enumerate(text[:f.max_len]):
                o = typeset.measured(replace(base, text=ch, align="left"))
                objs.append(replace(o, x=cell * (i + 0.5) - o.w / 2, y=(dy - o.h) / 2))
        elif text.strip():
            if f.type == A.TEXT and f.flags & A.MULTILINE:
                objs.append(replace(typeset.measured(replace(base, text=text, wrap=True)), y=edge))
            else:
                o = typeset.measured(replace(base, text=text.replace("\n", " "), align="left"))
                x = {"left": edge, "center": (dx - o.w) / 2, "right": dx - edge - o.w}[align]
                objs.append(replace(o, x=x, y=(dy - o.h) / 2))
    pool = typeset.FontPool()
    for o in objs:
        pool.add(o)
    body, resources = [], {}
    for o in rects + objs:
        piece, res = draw.piece(o, flip, pool, draw.Images())
        body.append(piece.content)
        resources.update((r.name, r) for r in res)
    inner = typeset.numbers(1, 1, max(0.1, dx - 2), max(0.1, dy - 2))
    cells = f.max_len if f.type == A.TEXT and f.flags & A.COMB and not f.flags & A.MULTILINE else 0
    content = _frame(w, dx, dy, min(cells, 200)) + b"/Tx BMC\nq " + inner + b" re W n\n" + b"\n".join(body) + b"\nQ\nEMC"
    return A.Look(content, (0.0, 0.0, dx, dy), m, tuple(resources.values()))


def _list(f: A.Field, value: str, base: Obj, dx: float, dy: float, edge: float) -> "tuple[list[Obj], list[Obj]]":
    """Lista: widoczne pozycje, zaznaczone na tle."""
    size = base.size if f.size > 0 else 10.0
    chosen = set(value.split("\n"))
    rows = [(v, typeset.measured(replace(base, text=t or " ", size=size, align="left"))) for v, t in f.options]
    step = max((o.h for _, o in rows), default=12.0)
    fits = max(1, int((dy - 2 * edge) / step))
    at = next((i for i, (v, _) in enumerate(rows) if v in chosen), 0)
    first = max(0, min(at - fits // 2, len(rows) - fits))
    objs, rects = [], []
    for k, (v, o) in enumerate(rows[first:first + fits]):
        y = edge + k * step
        if v in chosen:
            rects.append(Obj(RECT, 1, y, dx - 2, step, fill="#B7CDE8", stroke=""))
        objs.append(replace(o, x=edge, y=y))
    return objs, rects
