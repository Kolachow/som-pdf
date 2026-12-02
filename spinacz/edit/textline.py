"""Wiersze tekstu strony: które napisy są jednym wierszem, z jakich znaków się składa i jak zapisać go po poprawieniu wpisu.

Znaki, które zostają, zachowują swoje bajty i odstępy; nowe dostają kod w czcionce znaku, przy którym stoją, w innej czcionce
strony tego samego kroju albo – gdy żadna ich nie ma – w czcionce zastępczej."""
from __future__ import annotations

import bisect
import difflib
import math
import re
import statistics
import unicodedata
from dataclasses import dataclass
from typing import Callable, NamedTuple

import pymupdf as fitz
from pymupdf import mupdf

from . import bidi, lexer
from .dom import PATH, TEXT, Box, Node, PageDom, apply, mul
from .fonts import PdfFont, family
from .resources import keys, lookup

SPACE = 0.2                                                 # tak szeroka przerwa (em) jest odstępem między wyrazami
JOIN = 0.7                                                  # tak szeroka (em) jeszcze nie rozdziela wiersza
WALLS = 200_000                                             # tyle bajtów ścieżek przegląda się w poszukiwaniu linii tabeli
ASCENT, DESCENT = (0.6, 1.0), (-0.35, -0.1)                 # granice wysokości ramki (w plikach bywają dowolne liczby)
UNKNOWN = "�"                                          # znak, którego znaczenia plik nie podaje
# pisma, w których kształt znaku zależy od sąsiednich albo od kierunku: wpis można przesunąć i usunąć, ale nie poprawić
_SHAPED = ((0x0900, 0x109F), (0x1780, 0x17FF), (0x1800, 0x18AF))
_JOINED = ((0x0590, 0x08FF), (0xFB1D, 0xFDFF), (0xFE70, 0xFEFC), *_SHAPED)


class _Run(NamedTuple):
    """Napis w układzie wiersza: a – wzdłuż, b – w poprzek (strona PDF)."""
    id: int
    u: "tuple[float, float]"
    up: int                                                 # -1: pismo odbite
    a0: float
    a1: float
    b: float
    lo: float
    hi: float
    em: float
    pen: float                                              # gdzie napis się zaczyna (a)


@dataclass
class Line:
    ids: "list[int]"                                        # napisy wzdłuż wiersza
    u: "tuple[float, float]"                                # kierunek pisma (strona PDF)
    up: int
    a0: float
    a1: float
    b: float                                                # linia bazowa
    lo: float
    hi: float
    em: float                                               # rozmiar pisma (strona PDF)
    runs: "list[_Run]"
    free: bool = False                                      # bez kierunku (pismo pionowe): tylko ramka
    box: "Box | None" = None
    tip: "_Run | None" = None                               # napis, który sięga najdalej

    @property
    def v(self) -> "tuple[float, float]":
        return -self.u[1], self.u[0]

    def at(self, a: float, b: float) -> "tuple[float, float]":
        """Punkt strony: a wzdłuż wiersza, b nad linią bazową."""
        b += self.b
        return a * self.u[0] + b * self.v[0], a * self.u[1] + b * self.v[1]

    def join(self, r: _Run) -> None:
        if r.a1 >= self.a1:
            self.tip = r
        self.runs.append(r)
        self.a0, self.a1 = min(self.a0, r.a0), max(self.a1, r.a1)
        self.lo, self.hi = min(self.lo, r.lo + r.b - self.b), max(self.hi, r.hi + r.b - self.b)
        if r.em > self.em * 1.02:                           # o linii bazowej decyduje największe pismo
            d = r.b - self.b
            self.em, self.b, self.lo, self.hi = r.em, r.b, self.lo - d, self.hi - d


def _reach(node: Node, u: tuple, skewed: bool, pen: float, end: float) -> "tuple[float, float]":
    """Odcinek zajęty przez znaki: napis bywa zakończony cofnięciem albo odsunięciem, którego nie widać."""
    b = node.bbox
    if skewed or min(abs(u[0]), abs(u[1])) > 1e-4:
        return min(pen, end), max(pen, end)
    if abs(u[0]) > 0.5:
        a = b.x0 * u[0], b.x1 * u[0]
    else:
        a = b.y0 * u[1], b.y1 * u[1]
    return min(a), max(a)


def _run(node: Node) -> "_Run | None":
    t = node.text
    m = mul(t.tm, node.ctm)
    long, det = math.hypot(m[0], m[1]), m[0] * m[3] - m[1] * m[2]
    if t.font is None or not t.size or not t.th or long < 1e-9 or abs(det) < 1e-12 or not all(map(math.isfinite, m)):
        return None
    s = 1 if t.size * t.th > 0 else -1
    u = m[0] / long * s, m[1] / long * s
    v = -u[1], u[0]
    tall = (m[2] * v[0] + m[3] * v[1]) * (1 if t.size > 0 else -1)
    up, em = 1 if tall > 0 else -1, abs(tall) * abs(t.size)
    a, b = m[4] * u[0] + m[5] * u[1], m[4] * v[0] + m[5] * v[1]
    end = a + t.advance * long * s
    rise = t.rise * abs(tall) * up * (1 if t.size > 0 else -1)
    k = _measure(t.font)
    if k != 1.0:                                            # własna miara: rozmiar wynika z wysokości znaków
        hi, lo = t.font.ascent * em * up, t.font.descent * em * up
        em *= k
    else:
        hi = min(max(t.font.ascent, ASCENT[0]), ASCENT[1]) * em * up
        lo = min(max(t.font.descent, DESCENT[0]), DESCENT[1]) * em * up
    a0, a1 = _reach(node, u, abs(m[2] * u[0] + m[3] * u[1]) > 1e-3 * abs(tall), a, end)
    return _Run(node.id, u, up, a0, a1, b, min(lo, hi) + rise, max(lo, hi) + rise, em, a)


def lines(dom: PageDom, ids) -> "list[Line]":
    """Wiersze z podanych napisów."""
    buckets: "dict[tuple, list[_Run]]" = {}
    out: "list[Line]" = []
    for i in ids:
        n = dom.nodes[i]
        r = _run(n) if n.text.font is not None and not n.text.font.wmode else None
        if r is None:
            out.append(Line([i], (1.0, 0.0), 1, n.bbox.x0, n.bbox.x1, n.bbox.y0, 0.0, n.bbox.y1 - n.bbox.y0,
                            n.bbox.y1 - n.bbox.y0, [], True, n.bbox))
            continue
        angle = round(math.degrees(math.atan2(r.u[1], r.u[0])), 1) % 360
        buckets.setdefault((n.anchor.path, angle, r.up, n.layers), []).append(r)
    thin = rules(dom) if any(len(runs) > 1 for runs in buckets.values()) else []     # linie tabeli rozdzielają komórki
    for (_, angle, *_), runs in buckets.items():
        out += _Grouping(dom, runs, thin if angle % 90 == 0 else []).lines()
    return out


def rules(dom: PageDom) -> "list[Box]":
    """Cienkie linie strony, także boki prostokątów."""
    thin: "list[Box]" = []
    left = WALLS
    for n in dom.nodes:
        b = n.bbox
        if n.kind != PATH or max(b.x1 - b.x0, b.y1 - b.y0) <= 3:
            continue
        if min(b.x1 - b.x0, b.y1 - b.y0) < 2.5:
            thin.append(b)
        elif left > 0 and n.anchor.end - n.anchor.start <= left:
            left -= n.anchor.end - n.anchor.start
            thin += _sides(dom, n)
    return thin


def _sides(dom: PageDom, n: Node) -> "list[Box]":
    """Boki prostokątów i linie poziome albo pionowe jednej ścieżki."""
    out: "list[Box]" = []
    cur = None

    def side(a: tuple, b: tuple) -> None:
        box = Box.of([apply(n.ctm, *a), apply(n.ctm, *b)])
        if min(box.x1 - box.x0, box.y1 - box.y0) < 0.1:
            out.append(box)
    for op in lexer.operators(dom.streams[n.anchor.path][n.anchor.start:n.anchor.end]):
        v = [x for x in op.args if isinstance(x, (int, float)) and not isinstance(x, bool)]
        if op.name == "re" and len(v) >= 4:
            x, y, w, h = v[-4:]
            side((x, y), (x, y + h))
            side((x + w, y), (x + w, y + h))
            side((x, y), (x + w, y))
            side((x, y + h), (x + w, y + h))
        elif op.name in ("m", "l") and len(v) >= 2:
            if op.name == "l" and cur is not None:
                side(cur, (v[-2], v[-1]))
            cur = v[-2], v[-1]
        elif op.name in ("c", "v", "y"):
            cur = None
    return out


class _Grouping:
    def __init__(self, dom: PageDom, runs: "list[_Run]", thin: "list[Box]") -> None:
        self.dom = dom
        marks = {r.id for r in runs if bidi.above(dom.nodes[r.id].string.strip())}
        self.runs, self.marks = [r for r in runs if r.id not in marks], [r for r in runs if r.id in marks]
        self.walls: "list[tuple[float, float, float]]" = []
        if thin and len(runs) > 1:
            u = runs[0].u
            v = -u[1], u[0]
            for b in thin:
                a = sorted((b.x0 * u[0] + b.y0 * u[1], b.x1 * u[0] + b.y1 * u[1]))
                c = sorted((b.x0 * v[0] + b.y0 * v[1], b.x1 * v[0] + b.y1 * v[1]))
                if a[1] - a[0] < 2.5 and c[1] - c[0] > 3:
                    self.walls.append(((a[0] + a[1]) / 2, *c))
            self.walls.sort()

    def lines(self) -> "list[Line]":
        found: "list[Line]" = []
        line: "Line | None" = None
        for r in sorted(self.runs):
            if line is not None and self._follows(line, r):
                line.join(r)
            else:
                line = Line([], r.u, r.up, r.a0, r.a1, r.b, r.lo, r.hi, r.em, [r])
                found.append(line)
        found = self._merged(found)
        for r in self.marks:                                # należą do wiersza, w którym jest ich litera
            near = [x for x in found if abs(r.b - x.b) <= x.em and x.a0 - 0.2 * x.em <= (r.a0 + r.a1) / 2 <= x.a1 + 0.2 * x.em]
            if near:
                min(near, key=lambda x: abs(r.b - x.b)).runs.append(r)
            else:
                found.append(Line([], r.u, r.up, r.a0, r.a1, r.b, r.lo, r.hi, r.em, [r]))
        for x in found:
            x.runs.sort(key=lambda r: (r.a0, r.id))
            x.ids = [r.id for r in x.runs]
        return found

    def _follows(self, line: Line, r: _Run) -> bool:
        """Czy napis jest dalszym ciągiem wiersza pisanego po kolei."""
        last = line.runs[-1]
        big, small = max(line.em, r.em), min(line.em, r.em)
        gap, db = r.a0 - last.a1, abs(r.b - line.b)
        if db > 0.12 * big:                                 # indeks górny albo dolny
            return small <= 0.88 * big and db <= 0.6 * big and -0.3 * small <= gap <= 0.3 * small
        return self._near(last, r, gap, min(last.em, r.em), -0.5)

    def _near(self, a: _Run, b: _Run, gap: float, em: float, least: float) -> bool:
        if gap < least * em:
            return False
        na, nb = self.dom.nodes[a.id], self.dom.nodes[b.id]
        limit = JOIN
        if na.string[-1:].isspace() or nb.string[:1].isspace():
            limit = 0.9
        elif na.mcid is not None and nb.mcid is not None and na.mcid != nb.mcid:
            limit = 0.35                                    # osobne komórki albo akapity
        if gap > limit * em:
            return False
        return gap < 0.25 * em or not self._wall(a.a1, b.a0, b.b, em)

    def _wall(self, a0: float, a1: float, b: float, em: float) -> bool:
        k = bisect.bisect_left(self.walls, (a0 - 0.05 * em,))
        while k < len(self.walls) and self.walls[k][0] <= a1 + 0.05 * em:
            if self.walls[k][1] <= b + 0.1 * em and self.walls[k][2] >= b + 0.4 * em:
                return True
            k += 1
        return False

    def _merged(self, found: "list[Line]") -> "list[Line]":
        """Kawałki jednego wiersza zapisane w innej kolejności."""
        out: "list[Line]" = []
        row: "list[Line]" = []
        for x in sorted(found, key=lambda x: x.b):
            if row and x.b - row[0].b > 0.12 * min(row[0].em, x.em):
                out += self._row(row)
                row = []
            row.append(x)
        return out + self._row(row)

    def _row(self, row: "list[Line]") -> "list[Line]":
        out: "list[Line]" = []
        last = 0.0
        for x in sorted(row, key=lambda x: (x.a0, -x.a1)):
            x.runs.sort(key=lambda r: (r.a0, r.id))
            y = out[-1] if out else None
            if y is not None and (self._echo(y, x) or self._continues(y, x)):
                for r in x.runs:
                    y.join(r)
                if x.runs[0].a0 < last:
                    y.runs.sort(key=lambda r: (r.a0, r.id))
            else:
                out.append(x)
            last = out[-1].runs[-1].a0
        return out

    def _continues(self, y: Line, x: Line) -> bool:
        if max(x.em, y.em) > 1.6 * min(x.em, y.em):
            return False
        return self._near(y.tip or y.runs[0], x.runs[0], x.a0 - y.a1, min(x.em, y.em), -0.3)

    def _echo(self, y: Line, x: Line) -> bool:
        """Ten sam napis narysowany drugi raz prawie w tym samym miejscu (sztuczne pogrubienie, cień)."""
        if x.a0 > y.a1:
            return False
        for q in x.runs:
            k = bisect.bisect_left(y.runs, q.a0 - 0.2 * max(y.em, q.em), key=lambda r: r.a0)
            while k < len(y.runs) and y.runs[k].a0 <= q.a0 + 0.2 * max(y.em, q.em):
                if _twins(self.dom, y.runs[k], q):
                    return True
                k += 1
        return False


def _twins(dom: PageDom, p: _Run, q: _Run) -> bool:
    near = min(0.2 * p.em, 0.4 * (p.a1 - p.a0))             # dwie wąskie litery obok siebie to nie powtórzenie
    if abs(p.a0 - q.a0) > near or abs(p.b - q.b) > 0.2 * p.em or abs(p.a1 - q.a1) > 1.5 * near:
        return False
    a, b = dom.nodes[p.id], dom.nodes[q.id]
    if not a.string.strip() or a.string != b.string:
        return False
    s, t = a.text, b.text
    return s.font is t.font and (s.size, s.tc, s.tw, s.th) == (t.size, t.tc, t.tw, t.th)


# ---- znaki --------------------------------------------------------------------------------------

class Cell(NamedTuple):
    node: int                                               # napis, w którym jest; -1 = przerwa między napisami
    data: bytes                                             # kod (pusty: odstęp zrobiony przesunięciem)
    text: str                                               # co znaczy
    adv: float                                              # szerokość (jednostki tekstu; przerwa: strona PDF)
    before: tuple = ()                                      # liczby TJ (i kody bez znaczenia) przed znakiem


def shown(s: str) -> str:
    """Znaczenie kodu tak, jak się je wpisuje."""
    out = []
    for c in s:
        if c == "\xa0":
            c = " "
        elif c in "\xad‑":
            c = "-"
        elif "ﬀ" <= c <= "ﬆ":
            c = unicodedata.normalize("NFKC", c)
        elif c < " " or "\x7f" <= c < "\xa0" or "" <= c <= "":
            c = UNKNOWN
        out.append(c)
    return "".join(out)


def _measure(font: PdfFont) -> float:
    """Wielkość pisma tej czcionki przy rozmiarze 1 (Type3 bywa rysowana w punktach albo pikselach)."""
    tall = font.ascent - font.descent
    return tall / 1.2 if font.type3 and not 0.5 <= tall <= 2.5 and 0.01 < tall < 200 else 1.0


def _em(node: Node) -> float:
    """Wielkość pisma w jednostkach tekstu."""
    return _unit(node) * _measure(node.text.font)


def _unit(node: Node) -> float:
    return node.text.size * node.text.th


def _advance(node: Node, font: PdfFont, data: bytes, width: float) -> float:
    t = node.text
    tw = t.tw if len(data) == 1 and data == b" " else 0.0
    return (width * t.size + t.tc + tw) * t.th


def _number(args: list):
    return args if isinstance(args, (int, float)) and not isinstance(args, bool) else None


def cells(dom: PageDom, node: Node) -> "list[Cell]":
    """Znaki jednego napisu."""
    t = node.text
    op = next(lexer.operators(dom.streams[node.anchor.path][node.anchor.start:node.anchor.end]))
    parts = op.args[-1:]
    if op.name == "TJ":
        parts = op.args[-1] if op.args and isinstance(op.args[-1], list) else []
        parts = [] if any(isinstance(p, list) for p in parts) else parts
    raw: "list[tuple[bytes, str, float, list]]" = []
    before: list = []
    for p in parts:
        if not isinstance(p, bytes):
            if _number(p) is not None and op.name == "TJ":
                before.append(float(p))
            continue
        at = 0
        for code, n in t.font.codes(p):
            data, g = p[at:at + n], t.font.glyph(code)
            at += n
            s = shown(t.font.unicode(code)) if g.cid >= 0 else ""
            if not s:
                before.append(data)
                continue
            if s == UNKNOWN and t.font.blank(code):
                s = " "
            if s == " " and raw and raw[-1][1] == " " and _shift(node, before) < -0.6 * raw[-1][2] and bidi.right_to_left(node.string):
                raw[-1] = (raw[-1][0], "", *raw[-1][2:])    # Word: odstęp na końcu wiersza, który następny przykrywa
            raw.append((data, s, _advance(node, t.font, data, g.width), before))
            before = []
    gaps = [-sum(x for x in b if isinstance(x, float)) / 1000.0 / _measure(t.font) for *_, b in raw[1:]]
    limit = SPACE
    if len(gaps) >= 4 and sum(g >= SPACE for g in gaps) > 0.6 * len(gaps):       # rozstrzelony druk
        limit = statistics.median(gaps) + 0.15
    out: "list[Cell]" = []
    for k, (data, s, adv, b) in enumerate(raw):
        if k and gaps[k - 1] >= limit and out[-1].text and not out[-1].text.endswith(" ") and not s.startswith(" ") \
                and not bidi.above(s) and not bidi.above(out[-1].text):
            out.append(Cell(node.id, b"", " ", _shift(node, b), tuple(b)))
            b = []
        out.append(Cell(node.id, data, s, adv, tuple(b)))
    return out


_TOKEN = re.compile(r"\w+\W*|\W+", re.S)                  # wyraz razem z tym, co za nim


def _opcodes(a: str, b: str) -> "list[tuple]":
    """Różnice znak po znaku; w długich tekstach najpierw wyrazami (inaczej każdy wpisany znak w długim akapicie trwałby długo)."""
    if len(a) * len(b) <= 250_000:
        return difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes()
    ta, tb = (_TOKEN.findall(x) for x in (a, b))
    at, bt = ([0] for _ in range(2))
    for t, out in ((ta, at), (tb, bt)):
        for w in t:
            out.append(out[-1] + len(w))
    ops = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, ta, tb, autojunk=False).get_opcodes():
        x1, x2, y1, y2 = at[i1], at[i2], bt[j1], bt[j2]
        if tag == "equal" or (x2 - x1) * (y2 - y1) > 250_000:
            ops.append((tag, x1, x2, y1, y2))
        else:
            ops += [(t, u + x1, v + x1, w + y1, z + y1) for t, u, v, w, z in _opcodes(a[x1:x2], b[y1:y2])]
    return ops


def _shift(node: Node, before) -> float:
    return -sum(x for x in before if isinstance(x, float)) / 1000.0 * _unit(node)


def _length(node: Node, mine: "list[Cell]") -> float:
    return sum(c.adv + (_shift(node, c.before) if c.data else 0.0) for c in mine)


def _along(node: Node) -> float:
    """Jednostka tekstu wzdłuż wiersza na stronie."""
    m = mul(node.text.tm, node.ctm)
    return math.hypot(m[0], m[1]) * (1 if _unit(node) > 0 else -1)


class Wording(NamedTuple):
    """Wpis wiersza: znaki i który z nich jest czym."""
    string: str
    cells: "list[Cell]"
    owner: "list[int]"                                      # znak wpisu → numer w cells
    first: "list[int]"                                      # numer w cells → pierwszy znak wpisu
    echoes: "dict[int, int]"                                # napis powtórzony → ten, który się czyta
    pens: "tuple[float, ...]" = ()                          # gdzie stoi każdy znak (cells) wzdłuż wiersza


class Ink(NamedTuple):
    """Od tego miejsca napisu inny kolor ("" – taki, jaki ma cały)."""
    color: str


class Typed(NamedTuple):
    """Zmiany napisów po poprawieniu wpisu."""
    items: "dict[int, tuple]"                               # napis → elementy PatchSet.set_text
    shift: "dict[int, float]"                               # napis → przesunięcie wzdłuż wiersza (strona PDF)
    grow: float                                             # o ile wiersz jest dłuższy (strona PDF)
    foreign: "tuple[tuple[str, str], ...]" = ()             # (znaki, czcionka zastępcza)
    lost: str = ""                                          # znaki, których nie da się zapisać


# (czcionka strony, znak) → (nazwa zastępczej do pokazania, [(zasób, kod, szerokość w em, liczba TJ przed glifem)]) albo None
Substitute = Callable[[PdfFont, str], "tuple[str, list[tuple[str, bytes, float, float]]] | None"]


class Cluster(NamedTuple):
    """Znaki wyrazu, które czcionka rysuje razem."""
    start: int
    end: int
    width: float                                            # em
    glyphs: tuple                                           # (zasób, kod, szerokość w em, liczba TJ przed glifem, o ile wyżej – em)


# (czcionka strony, wyraz pisma łączonego) → (nazwa zastępczej, kawałki w kolejności czytania) albo None
Shaper = Callable[[PdfFont, str], "tuple[str, list[Cluster]] | None"]


def _width(font: PdfFont, data: bytes) -> float:
    return font.glyph(int.from_bytes(data, "big")).width


def joined(s: str, among=_JOINED) -> bool:
    return any(a <= ord(c) <= b for c in s for a, b in among)


class Typist:
    """Poprawianie wpisów jednej strony. Wywołania MuPDF – pod blokadą dokumentu."""

    def __init__(self, doc: fitz.Document, dom: PageDom) -> None:
        self.dom, self.pdf = dom, fitz._as_pdf_document(doc)
        self._wordings: "dict[tuple, Wording]" = {}
        self._fonts: "dict[int, PdfFont | None]" = {}
        self._siblings: "dict[tuple, list]" = {}
        self._seen: "dict[int, dict[str, bytes]]" = {}

    # ---- wpis -------------------------------------------------------------------------------

    def wording(self, line: Line) -> Wording:
        key = tuple(line.ids)
        if key not in self._wordings:
            self._wordings[key] = self._read(line)
        return self._wordings[key]

    def _read(self, line: Line) -> Wording:
        echoes: "dict[int, int]" = {}
        for k, q in enumerate(line.runs):                   # napisy idą wzdłuż wiersza, więc powtórzenie jest tuż obok
            for j in range(k - 1, -1, -1):
                p = line.runs[j]
                if q.a0 - p.a0 > 0.2 * max(line.em, p.em):
                    break
                if p.id not in echoes and _twins(self.dom, p, q):
                    echoes[q.id] = p.id
                    break
        out: "list[Cell]" = []
        pens: "list[float]" = []
        last = None
        plain = [r for r in line.runs if not bidi.above(self.dom.nodes[r.id].string.strip())]
        for r in plain or line.runs:
            node = self.dom.nodes[r.id]
            mine = cells(self.dom, node) if r.id not in echoes else []
            if not mine:
                continue
            k = _along(node)
            start = r.pen + _shift(node, mine[0].before) * k
            if last is not None:
                gap = start - end
                reach = start                                       # znak nad literą może zaczynać się dalej niż ona
                for n, c in enumerate(mine):
                    reach += _shift(node, c.before) * k if n and c.data else 0.0
                    if not bidi.above(c.text):
                        break
                    reach += c.adv * k
                wide = reach - end >= 0.15 * min(r.em, last.em) and not out[-1].text.endswith(" ") and not mine[0].text.startswith(" ")
                out.append(Cell(-1, b"", " " if wide else "", gap))
                pens.append(end)
            end = r.pen
            for c in mine:
                end += _shift(node, c.before) * k if c.data else 0.0
                out.append(c)
                pens.append(end)
                end += c.adv * k
            last = r
        for r in sorted((r for r in line.runs if plain and r not in plain and r.id not in echoes), key=lambda r: r.id):
            self._above(out, pens, r)
        owner, first, text = [], [], []
        for k, c in enumerate(out):
            first.append(len(owner))
            owner += [k] * len(c.text)
            text.append(c.text)
        return Wording("".join(text), out, owner, first, echoes, tuple(pens))

    def _above(self, out: "list[Cell]", pens: "list[float]", r: _Run) -> None:
        """Wstawia znaki z osobnego napisu przed literę, nad którą albo pod którą stoją (tak leżą w piśmie od prawej)."""
        mid, node = (r.a0 + r.a1) / 2, self.dom.nodes[r.id]

        def width(i: int) -> float:
            return out[i].adv * (_along(self.dom.nodes[out[i].node]) if out[i].node >= 0 else 1.0)

        def off(i: int) -> float:
            return max(pens[i] - mid, mid - pens[i] - width(i), 0.0)
        new: "list[Cell]" = []
        places: "list[float]" = []
        pen = r.pen
        for c in cells(self.dom, node):
            pen += _shift(node, c.before) * _along(node) if c.data else 0.0
            new.append(c)
            places.append(pen)
            pen += c.adv * _along(node)
        letters = [i for i, c in enumerate(out) if c.node >= 0 and c.text.strip() and not bidi.above(c.text)]
        if not letters or not new:
            return
        at = min(letters, key=off)
        follows = min((i for i in letters if out[i].node > r.id), key=lambda i: (out[i].node, i), default=at)
        if off(follows) <= 0.35 * r.em:                     # litera bywa zapisana zaraz za swoim znakiem
            at = follows
        text = ""
        if at and out[at - 1].node < 0:                     # przerwa, która tu była, dzieli się na dwie
            at -= 1
            text = out.pop(at).text
            pens.pop(at)
        if at:
            end = pens[at - 1] + width(at - 1)
            new.insert(0, Cell(-1, b"", text, places[0] - end))
            places.insert(0, end)
        out[at:at] = [*new, Cell(-1, b"", "", pens[at] - pen)]
        pens[at:at] = [*places, pen]

    def visible(self, line: Line) -> "list[tuple[str, float, float]]":
        """Widoczne znaki wiersza w kolejności na papierze, bez stawianych nad literami: (znak, od, do)."""
        w = self.wording(line)
        return [(c.text, pen, pen + c.adv * _along(self.dom.nodes[c.node])) for c, pen in zip(w.cells, w.pens)
                if c.node >= 0 and c.text.strip() and not bidi.above(c.text)]

    def typable(self, line: Line) -> bool:
        """Czy wpis można poprawić w samym wierszu: jeden kierunek, pismo, w którym znaki są od siebie niezależne."""
        return self.flowing(line) and not joined(self.wording(line).string)

    def flowing(self, line: Line) -> bool:
        """To samo, ale także pismo od prawej (zapisuje je edit.paragraph)."""
        if line.free or line.up < 0:
            return False
        for r in line.runs:
            t = self.dom.nodes[r.id].text
            if t.font is None or t.font.wmode or t.render >= 4 or abs(_unit(self.dom.nodes[r.id])) < 1e-9:
                return False
        w = self.wording(line)
        if not w.string.strip() or joined(w.string, _SHAPED) or w.string.count(UNKNOWN) > len(w.string) / 2:
            return False
        reach = -math.inf
        for r in line.runs:                                 # napisy jeden na drugim
            if r.id not in w.echoes and not bidi.above(self.dom.nodes[r.id].string.strip()):
                if r.a0 < reach - 0.5 * r.em:
                    return False
                reach = max(reach, r.a1)
        return not bidi.right_to_left(w.string) or not self._backwards(w)

    def _backwards(self, w: Wording) -> bool:
        """Czy znaki jednego napisu idą po papierze wstecz."""
        prev = None
        for c in w.cells:
            if c.node < 0 or bidi.above(c.text):
                continue
            if prev is not None and prev.node == c.node and c.data and _shift(self.dom.nodes[c.node], c.before) < -(prev.adv + 0.5 * c.adv):
                return True
            prev = c
        return False

    # ---- kody -------------------------------------------------------------------------------

    def encoded(self, node: Node, ch: str, known: "dict[str, list[tuple[Node, bytes]]]") -> "tuple[str, bytes, float] | None":
        """(zasób czcionki albo "" – własna, kod, szerokość w em); known – znaki, które już są w tym wierszu."""
        font = node.text.font
        data = next((d for n, d in known.get(ch, ()) if n.text.font is font), None) or self._of(font, ch)
        if data is not None:
            return "", data, _width(font, data)
        if node.text.font_name:
            for name, other in self.siblings(node):
                data = self._of(other, ch)
                if data is not None:
                    return name, data, _width(other, data)
            for n, data in known.get(ch, ()):               # inną czcionką, ale już tu użyty (np. polskie litery z innego kroju)
                if n.text.font_name and n.res is node.res:
                    return n.text.font_name, data, _width(n.text.font, data)
        return None

    def drawing(self, font: PdfFont, ch: str) -> "bytes | None":
        """Kod, którym ta czcionka rysuje znak."""
        return self._of(font, ch)

    def _of(self, font: PdfFont, ch: str) -> "bytes | None":
        return self._used(font).get(ch) if font.type3 else font.encode(ch)

    def _used(self, font: PdfFont) -> "dict[str, bytes]":
        """Znaki, które ta czcionka już na tej stronie rysuje."""
        if id(font) not in self._seen:
            seen = self._seen[id(font)] = {}
            for n in self.dom.nodes:
                if n.kind == TEXT and n.text.font is font:
                    for c in cells(self.dom, n):
                        if c.data and len(c.text) == 1 and c.text != UNKNOWN:
                            seen.setdefault(c.text, c.data)
        return self._seen[id(font)]

    def siblings(self, node: Node) -> "list[tuple[str, PdfFont]]":
        """Inne czcionki tego samego kroju, do których ta treść umie się odwołać (Word dzieli czcionkę na dwie)."""
        font = node.text.font
        key = tuple(id(r) for r in node.res), family(font.name)
        if key not in self._siblings:
            out = self._siblings[key] = []
            own = mupdf.pdf_to_num(font.obj) if font.obj is not None else 0
            if key[1]:
                for name in dict.fromkeys(k for res in node.res[:1] for k in keys(mupdf.pdf_dict_gets(res, "Font"))
                                          if mupdf.pdf_is_dict(res)):
                    obj = lookup(node.res, "Font", name)
                    num = mupdf.pdf_to_num(obj) if obj is not None else 0
                    if not num or num == own or not mupdf.pdf_is_dict(obj):
                        continue
                    if family(mupdf.pdf_to_name(mupdf.pdf_dict_gets(obj, "BaseFont"))) != key[1]:
                        continue
                    other = self._font(num, obj)
                    if other is not None and not other.type3 and not other.wmode:
                        out.append((name, other))
        return self._siblings[key]

    def _font(self, num: int, obj) -> "PdfFont | None":
        if num not in self._fonts:
            try:
                self._fonts[num] = PdfFont(self.pdf, obj)
            except Exception:
                self._fonts[num] = None
        return self._fonts[num]

    # ---- nowy wpis --------------------------------------------------------------------------

    def retype(self, line: Line, new: str, substitute: "Substitute | None" = None, inks=()) -> Typed:
        """inks – kolory kawałków wpisu: (ile znaków, kolor)."""
        w = self.wording(line)
        kept, parts = self._compared(w, new)
        writer = _Writer(self, w, line.em, substitute, [c for n, c in inks for _ in range(n)])
        order = [r for r in line.runs if r.id not in w.echoes and any(c.node == r.id for c in w.cells)]
        items, shift, moved, tail = {}, {}, 0.0, 0.0
        own: "dict[int, list[tuple]]" = {}
        for p in parts:
            own.setdefault(p[0], []).append(p)
        for k, r in enumerate(order):
            tail = 0.0
            if k:
                gap = writer.mine[r.id][0] - 1
                if w.cells[gap].text and gap not in kept:   # usunięty odstęp między napisami
                    moved -= w.cells[gap].adv
            node = self.dom.nodes[r.id]
            mine = own.get(r.id, [])
            if moved:
                shift[r.id] = moved
            if [p[1] for p in mine] != writer.mine[r.id] or any(writer.ink(p) for p in mine):
                items[r.id], d, tail = writer.write(node, mine)
                moved += d * _along(node)
                tail *= _along(node)
        for echo, of in w.echoes.items():
            if of in items:
                items[echo] = items[of]
            if of in shift:
                shift[echo] = shift[of]
        return Typed(items, shift, moved - tail, tuple(writer.foreign.items()), "".join(dict.fromkeys(writer.lost)))

    def owners(self, w: Wording, text: str) -> "list[int]":
        """Napis, do którego należy każdy znak tego wpisu."""
        out: "list[int]" = []
        for node, i, ch, _ in self._compared(w, text)[1]:
            s = w.cells[i].text if i is not None else ch
            while len(out) < len(text) and not text.startswith(s, len(out)):
                out.append(out[-1] if out else node)        # przerwa między napisami
            out += [node] * len(s)
        return (out + [out[-1] if out else next(c.node for c in w.cells if c.node >= 0)] * len(text))[:len(text)]

    @staticmethod
    def _compared(w: Wording, new: str) -> "tuple[set[int], list[tuple]]":
        """(zachowane znaki, [(napis, numer znaku albo None, nowy znak, miejsce we wpisie)]) w kolejności nowego wpisu."""
        old = w.string
        p = 0
        while p < min(len(old), len(new)) and old[p] == new[p]:
            p += 1
        s = 0
        while s < min(len(old), len(new)) - p and old[-1 - s] == new[-1 - s]:
            s += 1
        ops = [("equal", 0, p, 0, p)] if p else []
        ops += [(t, a + p, b + p, c + p, d + p) for t, a, b, c, d in _opcodes(old[p:len(old) - s], new[p:len(new) - s])]
        if s:
            ops.append(("equal", len(old) - s, len(old), len(new) - s, len(new)))
        real = [i for i, c in enumerate(w.cells) if c.node >= 0]

        def home(k: int) -> int:
            """Napis znaku k; przerwa należy do napisu przed nią."""
            return w.cells[real[max(0, bisect.bisect_right(real, k) - 1)]].node
        marks: "dict[int, bool]" = {}                     # napisy z samych znaków nad literami i pod nimi
        for c in w.cells:
            if c.node >= 0:
                marks[c.node] = marks.get(c.node, True) and all(map(bidi.mark, c.text))

        def letter(k: int) -> int:
            """Napis dla nowej litery: nie taki, który niesie same znaki samogłosek (ma własne przesunięcie w pionie)."""
            if not marks.get(home(k)):
                return home(k)
            at = max(0, bisect.bisect_right(real, k) - 1)
            for i in [*range(at - 1, -1, -1), *range(at + 1, len(real))]:
                if not marks[w.cells[real[i]].node]:
                    return w.cells[real[i]].node
            return home(k)
        kept: "set[int]" = set()
        out: "list[tuple]" = []
        near = real[0]                                      # znak, którego wygląd dostaną następne nowe

        def after(k: int) -> int:
            """Za przerwą zaczyna się następny napis."""
            return k if w.cells[k].node >= 0 else next((i for i in real if i > k), k)
        ends = [f + len(c.text) for f, c in zip(w.first, w.cells)]
        for tag, i1, i2, j1, j2 in ops:
            if tag == "equal":
                i = i1
                while i < i2:
                    k = w.owner[i]
                    if w.first[k] >= i1 and ends[k] <= i2:
                        kept.add(k)
                        if w.cells[k].node >= 0:
                            out.append((w.cells[k].node, k, "", j1 + i - i1))
                        i = ends[k]
                    else:                                   # część połączenia liter
                        out.append((home(k), None, old[i], j1 + i - i1))
                        i += 1
                    near = after(k)
                continue
            if tag == "replace":
                near = w.owner[i1]
            elif tag == "insert" and not out and i1 < len(w.owner):
                near = w.owner[i1]
            for n, ch in enumerate(unicodedata.normalize("NFC", new[j1:j2])):
                out.append((home(near) if bidi.mark(ch) else letter(near), None, ch, min(j1 + n, j2 - 1)))
        return kept, out


class _Writer:
    """Składa elementy TJ napisów po zmianie wpisu."""

    def __init__(self, typist: Typist, w: Wording, em: float, substitute: "Substitute | None", colors: "list[str]") -> None:
        self.typist, self.w, self.substitute, self.colors = typist, w, substitute, colors
        self.foreign: "dict[str, str]" = {}
        self.lost: "list[str]" = []
        self.mine: "dict[int, list[int]]" = {}
        for i, c in enumerate(w.cells):
            if c.node >= 0:
                self.mine.setdefault(c.node, []).append(i)
        spaces = [c.adv / (_em(typist.dom.nodes[c.node]) if c.node >= 0 else em) for c in w.cells if c.text == " " and not c.data]
        spaces = [s for s in spaces if 0 < s < 0.6]         # szersze to kolumny, nie odstępy
        self.space = statistics.median(spaces) if spaces else 0.25
        self.known: "dict[str, list[tuple[Node, bytes]]]" = {}
        for c in w.cells:
            if c.data and len(c.text) == 1 and c.text != UNKNOWN:
                self.known.setdefault(c.text, []).append((typist.dom.nodes[c.node], c.data))

    def ink(self, part: tuple) -> str:
        _, i, ch, at = part
        blank = not (ch if i is None else self.w.cells[i].text).strip()
        return self.colors[at] if at < len(self.colors) and not blank else ""

    def write(self, node: Node, parts: "list[tuple]") -> "tuple[tuple, float, float]":
        """(elementy, o ile dłuższy napis, o ile z tego dłuższy odstęp za ostatnim znakiem) w jednostkach tekstu"""
        w, t = self.w, node.text
        mine = self.mine[node.id]
        items: list = []
        total, cur, last, tail, ink = 0.0, "", None, 0.0, ""

        def rest(data: bytes, width: float) -> float:
            """Ile przesunięcia znaku leży za nim (odstęp między znakami i wyrazami)."""
            return _advance(node, t.font, data, width) - width * _unit(node)

        def put(name: str, data: bytes, kern: float = 0.0) -> None:
            nonlocal cur
            if name != cur:
                items.append(name)
                cur = name
            if kern:
                items.append(kern)
            items.append(data)

        if parts:
            lead = w.cells[mine[0]].before
            items += lead
            total += _shift(node, lead)
        k = 0
        while k < len(parts):
            _, i, ch, _ = parts[k]
            if (ch if i is None else w.cells[i].text).strip() and self.ink(parts[k]) != ink:      # odstęp koloru nie zmienia
                ink = self.ink(parts[k])
                items.append(Ink(ink))
            k += 1
            if i is not None:
                c = w.cells[i]
                if c.data:
                    if last == i - 1 and i != mine[0]:      # odstęp między tymi samymi znakami co przedtem
                        for x in c.before:
                            if isinstance(x, float):
                                items.append(x)
                            else:
                                put("", x)
                        total += _shift(node, c.before)
                    put("", c.data)
                elif c.adv / _em(node) > JOIN:              # następna kolumna zostaje tam, gdzie była
                    late = total - _length(node, [w.cells[j] for j in mine if j < i])
                    adv = max(c.adv - late, min(c.adv, self.space * _em(node)))
                    items.append(round(-adv / _unit(node) * 1000.0, 4))
                    total += adv - c.adv
                else:
                    items += [x for x in c.before if isinstance(x, float)]
                total += c.adv
                tail = rest(c.data, _width(t.font, c.data)) if c.data else 0.0
                last = i
                continue
            last = None
            got = self.typist.encoded(node, ch, self.known)
            if ch == " " and (got is None or not self._types_spaces(node)):
                wide = self.space * _em(node)
                items.append(-wide / _unit(node) * 1000.0)
                total += wide
                tail = 0.0
                continue
            if got is not None and not joined(ch):
                name, data, width = got
                put(name, data)
                total += _advance(node, t.font, data, width)
                tail = rest(data, width)
                continue
            for name, data, width, kern in self._foreign(node, ch):
                put(name, data, kern)
                total += _advance(node, t.font, data, width) - kern / 1000.0 * _unit(node)
                tail = rest(data, width)
        if ink:
            items.append(Ink(""))
        if not any(isinstance(x, bytes) for x in items):
            items, total, tail = [], 0.0, 0.0
        end = w.cells[mine[-1]].data
        return tuple(items), total - _length(node, [w.cells[i] for i in mine]), tail - (rest(end, _width(t.font, end)) if end else 0.0)

    def _types_spaces(self, node: Node) -> bool:
        """Czy odstępy w tym wierszu są znakami (a nie przesunięciami)."""
        spaces = [c for c in self.w.cells if c.text == " "]
        return not spaces or any(c.data for c in spaces)

    def _foreign(self, node: Node, ch: str) -> list:
        got = None
        if self.substitute is not None and node.text.font_name and _measure(node.text.font) == 1.0 and ch.isprintable() and ch != UNKNOWN and not joined(ch):
            got = self.substitute(node.text.font, ch)
        if got is None:
            self.lost.append(ch)
            return []
        self.foreign.setdefault(ch, got[0])
        return got[1]
