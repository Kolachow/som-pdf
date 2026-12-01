"""Akapity strony: które wiersze są jednym akapitem (podzielonym tam, gdzie skończyło się miejsce) i jak go zapisać po zmianie
wpisu – z nowym podziałem na wiersze. Tak samo zapisuje się pojedyncze wiersze z pismem od prawej.

Wiersze, których zmiana nie dotyczy, zostają bajt w bajt (najwyżej przesunięte w całości). Pozostałe zapisuje jeden napis – kotwica –
kawałkami, z których każdy ma swoje miejsce i wygląd napisu, z którego pochodzi; dawne napisy tych wierszy znikają."""
from __future__ import annotations

import bisect
import math
import re
import statistics
import unicodedata
from dataclasses import dataclass, field, replace
from typing import NamedTuple

from . import bidi
from .dom import Box
from .textline import UNKNOWN, Cell, Ink, Line, Substitute, Typist, Wording, _advance, _along, _shift, _unit, _width, joined, rules

NEAR = 0.3                                                  # em – tak blisko to ta sama krawędź
LEAD = (0.8, 2.3)                                           # em – odległość wierszy jednego akapitu
EVEN = 0.1                                                  # em – tyle może się różnić
INDENT = 8.0                                                # em – największe wcięcie pierwszego wiersza
HANG = 4.0                                                  # em – największe wysunięcie pierwszego wiersza
NARROW = 18.0                                               # em – w tak wąskiej szpalcie o podziale świadczy dopiero mała litera
SHORT = 12.0                                                # em – tak krótkie wiersze jeden pod drugim to raczej lista
SHRINK = 0.35                                               # o tyle najwyżej wolno ścieśnić odstępy w wyjustowanym wierszu
SOFT = "\xad"                                               # dzielenie wyrazu: widać je tylko na końcu wiersza
MAX_LINES = 400
SIDES = ("start", "center", "end")

_BULLET = re.compile(r"^\s*(?:[•‣▪▫◦·●○■□➢➤✓–—*§\-]|\(?(?:\d{1,3}|[A-Za-z]|[ivxIVX]{1,5})[.)])\s")
_HYPHENS = ("-", "‐")
_WORD = re.compile(r"[^\W\d_]+(?:[-‐][^\W\d_]+)*")
_HEAD, _TAIL = re.compile(r"[^\W\d_]*"), re.compile(r"[^\W\d_]*$")


def _cjk(ch: str) -> bool:
    return "⺀" <= ch <= "鿿" and ch != "　" or "豈" <= ch <= "﫿" or "＀" <= ch <= "｠" \
        or "가" <= ch <= "힣" or ch >= "\U00020000"


class _FCell(NamedTuple):
    """Znak akapitu."""
    line: int
    k: int                                                  # numer w wierszu (w kolejności na papierze); -1 – koniec wiersza
    cell: Cell
    kind: str                                               # glyph, gap (przerwa między napisami), joint (koniec wiersza)


@dataclass
class Flow:
    """Akapit: wiersze od góry. Miejsca wzdłuż pisma: first, start, end – w kierunku czytania."""
    lines: "list[Line]"
    rtl: bool
    align: str                                              # left, right, center, justify (strony kartki, nie pisma)
    first: float                                            # gdzie zaczyna się pierwszy wiersz
    start: float                                            # … i następne
    end: float                                              # gdzie kończy się szpalta
    lead: float                                             # odległość wierszy
    cells: "list[_FCell]" = field(default_factory=list)
    wording: "Wording | None" = None
    space: float = 0.0                                      # zwykły odstęp (em)
    shrink: float = 0.0                                     # o jaką część dokument ścieśnia odstępy
    cut: bool = False                                       # ostatni wiersz też był wyjustowany (dalszy ciąg jest gdzie indziej)
    spans: "list[tuple[int, int]]" = field(default_factory=list)     # znaki każdego wiersza (numery cells)

    @property
    def single(self) -> bool:
        """Jeden wiersz: nie ma szerokości, w której by się zawijał."""
        return len(self.lines) == 1

    @property
    def ids(self) -> "list[int]":
        return [i for x in self.lines for i in x.ids]

    @property
    def em(self) -> float:
        return self.lines[0].em

    def baseline(self, k: int) -> float:
        """Linia pisma wiersza k, także takiego, którego jeszcze nie było."""
        n = len(self.lines)
        return self.lines[k].b if k < n else self.lines[-1].b - self.lines[0].up * self.lead * (k - n + 1)

    @property
    def sides(self) -> "tuple[float, float]":
        """Lewa i prawa krawędź szpalty."""
        return (-self.end, -self.start) if self.rtl else (self.start, self.end)


class Placed(NamedTuple):
    """Wiersz złożonego akapitu."""
    start: int                                              # znaki wpisu [start, end)
    end: int
    a: float                                                # lewy koniec
    width: float
    b: float                                                # linia pisma
    kept: "int | None" = None                               # dawny wiersz, który został bez zmian
    even: bool = False                                      # wyjustowany


class Piece(NamedTuple):
    """Kawałek wiersza w wyglądzie jednego napisu."""
    node: int
    a: float
    b: float
    items: tuple                                            # jak w PatchSet.set_text


class Composed(NamedTuple):
    lines: "list[Placed]"
    pieces: "list[Piece]"
    anchor: "int | None"                                    # napis, który zapisze kawałki
    drop: "frozenset[int]"                                  # napisy, które znikają
    shift: "dict[int, tuple[float, float]]"                 # napisy przesunięte (wzdłuż, w poprzek)
    foreign: "tuple[tuple[str, str], ...]"
    lost: str


# ---- wykrywanie ---------------------------------------------------------------------------------

class Flows:
    """Akapity jednej strony. Wywołania – pod blokadą dokumentu."""

    def __init__(self, typist: Typist, lines: "list[Line]") -> None:
        self.typist, self.dom = typist, typist.dom
        self._flows: "dict[int, Flow | None]" = {}
        self._columns: "dict[int, list[Line]]" = {}         # pierwszy napis wiersza → kolumna wierszy, w której jest
        self._marked: "set[int]" = set()                    # wiersze, obok których stoi znak wyliczenia
        self._rules: "list[Box] | None" = None
        self._words: "set[str] | None" = None
        groups: "dict[tuple, list[Line]]" = {}
        self._lines: "dict[int, Line]" = {}                 # pierwszy napis → wiersz bez odstępów na końcach
        for x in lines:
            if not x.free:
                seen = typist.visible(x)
                a0, a1 = min((s[1] for s in seen), default=x.a0), max((s[2] for s in seen), default=x.a1)
                x = self._lines[x.ids[0]] = replace(x, a0=a0, a1=a1) if a0 < a1 else x
                n = self.dom.nodes[x.ids[0]]
                angle = round(math.degrees(math.atan2(x.u[1], x.u[0])), 1) % 360
                groups.setdefault((n.anchor.path, angle, x.up, n.layers, n.text.alphas), []).append(x)
        for group in groups.values():
            self._link(group)

    def _link(self, group: "list[Line]") -> None:
        """Łączy wiersze w kolumny: każdy z tym, który leży zaraz pod nim."""
        group.sort(key=lambda x: -x.b * x.up)
        depth = [-x.b * x.up for x in group]
        below: "dict[int, int]" = {}
        above: "dict[int, list[int]]" = {}
        for i, p in enumerate(group):
            around = 0.15 * p.em
            for k in range(bisect.bisect_left(depth, depth[i] - around), bisect.bisect_right(depth, depth[i] + around)):
                r = group[k]
                if r is not p and r.a1 - r.a0 < 2.5 * p.em and (0 <= p.a0 - r.a1 < 3 * p.em or 0 <= r.a0 - p.a1 < 3 * p.em):
                    self._marked.add(p.ids[0])
            found: "list[int]" = []
            top = None
            for k in range(i + 1, len(group)):
                q, d = group[k], depth[k] - depth[i]
                if d > LEAD[1] * p.em or top is not None and d > top + 0.3 * p.em:
                    break
                if d < around or min(p.a1, q.a1) - max(p.a0, q.a0) <= 0.2 * min(p.em, q.em):
                    continue
                top = d if top is None else top
                found.append(k)
            if len(found) == 1:
                above.setdefault(found[0], []).append(i)
                if LEAD[0] * p.em <= depth[found[0]] - depth[i] and abs(p.em - group[found[0]].em) <= 0.03 * p.em:
                    below[i] = found[0]
        below = {i: k for i, k in below.items() if len(above[k]) == 1}
        lower = set(below.values())
        for i in range(len(group)):
            if i in lower:
                continue
            chain = [i]
            while chain[-1] in below:
                chain.append(below[chain[-1]])
            column = [group[k] for k in chain]
            for x in column:
                self._columns[x.ids[0]] = column

    def of(self, line: Line) -> "Flow | None":
        """Akapit, do którego należy wiersz; None – wiersz poprawia się sam."""
        key = line.ids[0]
        if key not in self._flows:
            for group in self._groups(self._columns[key]):
                flow = self._flow(*group)
                for x in group[0]:
                    self._flows[x.ids[0]] = flow
        return self._flows[key]

    def alone(self, line: Line) -> "Flow | None":
        """Sam wiersz z pismem od prawej."""
        line = self._lines[line.ids[0]]
        return self._flow([line], bidi.direction(self.typist.wording(line).string) == "R", set(SIDES), 0.0, [line])

    # ---- podział kolumny na akapity ------------------------------------------------------------

    def _groups(self, column: "list[Line]") -> "list[tuple]":
        texts = [self.typist.wording(x).string for x in column]
        rtl = bidi.direction(" ".join(texts)) == "R"
        out: "list[tuple]" = []
        cur, options, start = [column[0]], set(SIDES), _start(column[0], rtl)
        for i in range(1, len(column)):
            q = column[i]
            got = self._joined(cur, options, start, q, texts[i - 1], texts[i], rtl, column)
            if got is None:
                out.append((cur, rtl, options, start, column))
                cur, options, start = [q], set(SIDES), _start(q, rtl)
            else:
                cur.append(q)
                options, start = got
        out.append((cur, rtl, options, start, column))
        return out

    def _joined(self, cur: "list[Line]", options: "set[str]", start: float, q: Line, before: str, text: str, rtl: bool,
                column: "list[Line]") -> "tuple[set[str], float] | None":
        """Czy wiersz q jest dalszym ciągiem akapitu: (możliwe wyrównania, początek wierszy)."""
        p, em = cur[-1], q.em
        near = NEAR * em
        if len(cur) >= MAX_LINES or q.ids[0] in self._marked or _BULLET.match(text) or not before.strip() or not text.strip() \
                or self._tabbed(p, before) or self._tabbed(q, text) or self._ruled(p, q):
            return None
        if len(cur) > 1 and abs(abs(q.b - p.b) - abs(cur[1].b - cur[0].b)) > EVEN * em:
            return None
        left, s = set(options), _start(q, rtl)
        if len(cur) > 1:
            if abs(s - start) > near:
                left.discard("start")
        else:
            d = _start(p, rtl) - s                          # > 0: pierwszy wiersz wcięty, < 0: wysunięty przed następne
            if not -HANG * em <= d <= INDENT * em or abs(d) > near and not any(     # … co musi potwierdzać jeszcze jakiś wiersz
                    x is not p and x is not q and min(abs(_start(x, rtl) - s), abs(d + s - _start(x, rtl))) <= near for x in column):
                left.discard("start")
            start = s
        e = _end(q, rtl)
        if any(abs(_end(x, rtl) - e) > near for x in cur):
            left.discard("end")
        if any(abs(_end(x, rtl) + _start(x, rtl) - e - s) > 2 * near for x in cur):
            left.discard("center")
        far, wide = max(_end(x, rtl) for x in column), max(x.a1 - x.a0 for x in column)
        need = 0.3 * em + _first_word(q, text)
        if need <= far - _end(p, rtl):                      # następny wyraz by się zmieścił: wiersz skończono celowo
            left.discard("start")
        if need <= wide - (p.a1 - p.a0):
            left -= {"center", "end"}
        if not left:
            return None
        opening = text.lstrip()
        first = next((c for c in opening if c.isalpha()), "A")
        if before.rstrip()[-1:] in _HYPHENS or first.islower() and not opening[0].isdigit() and wide >= SHORT * em:
            return left, start
        if not first.isupper() and (bidi.right_to_left(opening[:8]) or any(map(_cjk, opening[:4]))):     # pismo bez wielkich liter
            return left, start
        if "start" in left and wide >= SHORT * em and abs(_end(p, rtl) - far) <= near \
                and any(x is not p and abs(_end(x, rtl) - far) <= near for x in column):
            return left, start                              # wyjustowane
        if wide >= NARROW * em and any(x is not p and _end(x, rtl) >= far - 5 * em for x in column):
            return left, start
        return None

    def _tabbed(self, x: Line, text: str) -> bool:
        """Czy wiersz ma w środku przerwę jak między kolumnami tabeli."""
        found = [w for w, _ in self._blanks(x)]
        if _BULLET.match(text):
            found = found[1:]
        return bool(found) and max(found) > max(1.5, 2.5 * statistics.median(found) if len(found) > 1 else 0.0)

    def _ruled(self, p: Line, q: Line) -> bool:
        """Czy wiersze rozdziela linia (np. tabeli)."""
        if self._rules is None:
            self._rules = rules(self.dom)
        u, v = p.u, p.v
        lo, hi = sorted((p.b - p.up * 0.3 * p.em, q.b + p.up * 0.55 * q.em))
        a0, a1 = max(p.a0, q.a0) + 0.2 * p.em, min(p.a1, q.a1) - 0.2 * p.em
        for r in self._rules:
            c = sorted((r.x0 * v[0] + r.y0 * v[1], r.x1 * v[0] + r.y1 * v[1]))
            if c[1] - c[0] < 2.5 and lo <= (c[0] + c[1]) / 2 <= hi:
                a = sorted((r.x0 * u[0] + r.y0 * u[1], r.x1 * u[0] + r.y1 * u[1]))
                if a[0] <= a0 and a[1] >= a1:
                    return True
        return False

    # ---- akapit --------------------------------------------------------------------------------

    def _flow(self, lines: "list[Line]", rtl: bool, options: "set[str]", start: float, column: "list[Line]") -> "Flow | None":
        if len(lines) == 1 and not bidi.right_to_left(self.typist.wording(lines[0]).string) or not self._usable(lines):
            return None
        near, n = NEAR * lines[0].em, len(lines)
        starts, ends = [_start(x, rtl) for x in lines], [_end(x, rtl) for x in lines]
        end, first = max(ends), starts[0]
        if n == 1:
            align, start = "start", starts[0]
        elif "start" in options:
            full = sum(abs(_end(x, rtl) - end) <= near for x in column)
            most = sum(abs(_end(x, rtl) - end) <= 2 * near for x in column)
            even = all(abs(x - end) <= near for x in ends[:-1]) and full >= 2 \
                or n > 2 and all(abs(x - end) <= 2 * near for x in ends[:-1]) and most >= 4 and most >= 0.5 * len(column)
            align = "justify" if even else "start"
            if not even:                                    # szpalta bywa szersza niż najdłuższy wiersz tego akapitu
                end = max(_end(x, rtl) for x in column if abs(_start(x, rtl) - start) <= near or x in lines)
        else:
            align = "center" if "center" in options else "end"
            wide = max(b - a for a, b in zip(starts, ends))
            if align == "center":
                mid = statistics.mean(a + b for a, b in zip(starts, ends)) / 2
                start, end = mid - wide / 2, mid + wide / 2
            else:
                start = end - wide
            first = start
        side = {"start": "right" if rtl else "left", "end": "left" if rtl else "right"}.get(align, align)
        lead = statistics.median(abs(a.b - b.b) for a, b in zip(lines, lines[1:])) if n > 1 else 1.2 * lines[0].em
        flow = Flow(list(lines), rtl, side, first, start, end, lead)
        return flow if self._read(flow) else None

    def _usable(self, lines: "list[Line]") -> bool:
        nodes = [self.dom.nodes[r.id] for x in lines for r in x.runs]
        alike = nodes[0]
        return all(n.text.font_name and n.text.alphas == alike.text.alphas and len(n.res) == len(alike.res) for n in nodes) \
            and all(self.typist.flowing(x) and not self.typist.wording(x).echoes for x in lines)

    def _read(self, flow: Flow) -> bool:
        """Wpis akapitu: znaki kolejnych wierszy w kolejności czytania, między wierszami odstęp albo dzielenie wyrazu."""
        cells: "list[_FCell]" = []
        spaces: "list[list[float]]" = []
        texts = []
        for n, line in enumerate(flow.lines):
            w = self.typist.wording(line)
            own = [c.text for c in w.cells]
            order = bidi.logical(own, flow.rtl)
            if order is None:
                return False
            home = next(c.node for c in w.cells if c.node >= 0)
            mine = []
            for k, c in enumerate(w.cells):
                kind = "glyph" if c.node >= 0 else "gap"
                home = c.node if c.node >= 0 else home
                mine.append(_FCell(n, k, c if c.node >= 0 else c._replace(node=home), kind))
            mine = [mine[k]._replace(cell=mine[k].cell._replace(text=t))
                    for k, t in zip(order, bidi.readable([own[k] for k in order], flow.rtl))]
            spaces.append([w / k for w, k in self._blanks(line)])
            if n:                                           # początek następnego wiersza mówi, jak skończył się poprzedni
                cells.append(self._joint(flow, n - 1, cells, mine))
            flow.spans.append((len(cells), len(cells) + len(mine)))
            cells += mine
            texts.append(own)
        flow.cells = cells
        usual = [x for x in ([v for v in x if v < 0.6] for x in spaces) if x]
        widths = [statistics.median(x) for x in usual]
        if flow.align == "justify" and usual:               # zwykłe odstępy ma tylko ostatni wiersz
            loose = spaces[-1] == usual[-1] and abs(_end(flow.lines[-1], flow.rtl) - flow.end) > NEAR * flow.em
            flow.space = widths[-1] if loose else min(widths)
            flow.shrink = min(max(0.02, 1.0 - min(widths) / flow.space), SHRINK)
            flow.cut = not loose and widths[-1] > 1.1 * flow.space
        else:
            flow.space = statistics.median(v for x in usual for v in x) if usual else 0.25
        owner, first = [], []
        for k, c in enumerate(cells):
            first.append(len(owner))
            owner += [k] * len(c.cell.text)
        flow.wording = Wording("".join(c.cell.text for c in cells), [c.cell for c in cells], owner, first, {})
        return bool(flow.wording.string.strip())

    def _blanks(self, line: Line) -> "list[tuple[float, int]]":
        """Przerwy między wyrazami wiersza: (szerokość w em, z ilu odstępów)."""
        seen = self.typist.visible(line)
        shown = iter(zip(seen, seen[1:]))
        out, spaces, begun = [], 0, False
        for c in self.typist.wording(line).cells:
            if c.node >= 0 and c.text.strip():
                if begun:
                    p, q = next(shown)
                    if spaces:
                        out.append(((q[1] - p[2]) / line.em, spaces))
                begun, spaces = True, 0
            else:
                spaces += c.text.count(" ")
        return [x for x in out if x[0] > 0]

    def _joint(self, flow: Flow, n: int, cells: "list[_FCell]", following: "list[_FCell]") -> _FCell:
        """Przejście do następnego wiersza. Kreska na końcu dzieli wyraz albo jest jego częścią."""
        texts = [c.cell.text for c in cells]
        last, opening = texts[-1], next((c.cell.text for c in following if c.cell.text), " ")
        text = " "
        if last[-1:] == " " or opening[:1] == " " or _cjk(last[-1:] or " ") and _cjk(opening[:1]):
            text = ""
        elif last in _HYPHENS and len(texts) > 1 and texts[-2][-1:].isalnum():
            text = ""
            if texts[-2][-1:].isalpha() and opening[:1].islower():
                head = _TAIL.search("".join(texts[-40:-1])).group()
                rest = _HEAD.match("".join(c.cell.text for c in following[:40])).group()
                whole, split = (head + rest).lower(), f"{head}-{rest}".lower()
                words = self._vocabulary()
                if whole in words or split not in words and flow.align == "justify":
                    cells[-1] = cells[-1]._replace(cell=cells[-1].cell._replace(text=SOFT))
        return _FCell(n, -1, Cell(cells[-1].cell.node, b"", text, 0.0), "joint")

    def _vocabulary(self) -> "set[str]":
        """Wyrazy strony (kreska w środku jest częścią wyrazu)."""
        if self._words is None:
            self._words = {w.lower() for x in self._lines.values() for w in _WORD.findall(self.typist.wording(x).string)}
        return self._words


def _start(x: Line, rtl: bool) -> float:
    return -x.a1 if rtl else x.a0


def _end(x: Line, rtl: bool) -> float:
    return -x.a0 if rtl else x.a1


def _first_word(line: Line, text: str) -> float:
    """Szerokość pierwszego wyrazu wiersza."""
    word = text.lstrip().split(" ", 1)[0]
    return (line.a1 - line.a0) * len(word) / max(1, len(text.strip()))


# ---- skład --------------------------------------------------------------------------------------

class _Unit(NamedTuple):
    """Znak (albo połączenie znaków) nowego wpisu."""
    text: str
    at: int                                                 # miejsce we wpisie
    node: int                                               # napis, którego wygląd ma
    cell: "int | None"                                      # dawny znak (numer w Flow.cells)
    parts: tuple                                            # (czcionka, kod, szerokość em, liczba TJ przed); puste – odstęp przesunięciem
    width: float
    ink: str = ""


class _Row(NamedTuple):
    start: int                                              # znaki [start, end) – numery _Unit
    end: int
    old: "int | None"                                       # dawny wiersz, który zostaje
    last: bool                                              # za nim nic się nie zawija


def compose(typist: Typist, flow: Flow, text: str, substitute: "Substitute | None" = None, inks=(), wide: float = 0.0) -> Composed:
    """Akapit z nowym wpisem; inks – kolory kawałków wpisu: (ile znaków, kolor); wide – inna szerokość szpalty."""
    return _Composer(typist, widened(flow, wide), text, substitute, inks, bool(wide)).run()


def widened(flow: Flow, wide: float) -> Flow:
    return replace(flow, end=flow.start + wide) if wide and not flow.single else flow


class _Composer:
    def __init__(self, typist: Typist, flow: Flow, text: str, substitute: "Substitute | None", inks, anew: bool) -> None:
        self.typist, self.flow, self.dom, self.text, self.substitute = typist, flow, typist.dom, text, substitute
        self.anew = anew                                    # inna szerokość: wszystkie wiersze od nowa
        self.colors = [c for n, c in inks for _ in range(n)]
        self.foreign: "dict[str, str]" = {}
        self.lost: "list[str]" = []
        self.known: "dict[str, list]" = {}
        for c in flow.cells:
            if c.kind == "glyph" and c.cell.data and len(c.cell.text) == 1 and c.cell.text not in (UNKNOWN, SOFT):
                self.known.setdefault(c.cell.text, []).append((self.dom.nodes[c.cell.node], c.cell.data))
        spaces = [c for c in flow.cells if c.cell.text == " " and c.kind != "joint"]
        self._typed_spaces = not spaces or any(c.cell.data for c in spaces)
        self._looks = {r.id: (r.b - x.b, r.em) for x in flow.lines for r in x.runs}
        self.units = self._units()

    # ---- znaki ------------------------------------------------------------------------------

    def _size(self, node) -> float:
        """Ile na stronie ma tysiąc jednostek TJ."""
        return _unit(node) * _along(node)

    def _natural(self, node: int) -> float:
        return self.flow.space * self._looks[node][1]

    def _units(self) -> "list[_Unit]":
        out: "list[_Unit]" = []
        for home, k, ch, at in Typist._compared(self.flow.wording, self.text)[1]:
            node = self.dom.nodes[home]
            ink = self.colors[at] if at < len(self.colors) else ""
            if k is None:
                out += self._new(node, ch, at, ink)
                continue
            c = self.flow.cells[k]
            s = c.cell.text
            if not s:
                continue                                    # przerwa między napisami wraca jako odstęp między sąsiadami
            if c.kind == "joint":
                out += [u._replace(cell=k) for u in self._new(node, s, at, "")]
                continue
            width = c.cell.adv * (_along(node) if c.kind == "glyph" else 1.0)
            out.append(_Unit(s, at, home, k, (), width, ink if s.strip() else ""))
        return out

    def _new(self, node, ch: str, at: int, ink: str) -> "list[_Unit]":
        if ch in ("\n", SOFT):
            return [_Unit(ch, at, node.id, None, (), 0.0)]
        if ch == " ":
            got = self.typist.encoded(node, " ", self.known) if self._typed_spaces else None
            return [_Unit(ch, at, node.id, None, () if got is None else ((*got, 0.0),), self._natural(node.id))]
        drawn = bidi.mirrored(ch) if self.flow.rtl else ch
        alone = not joined(ch)
        got = self.typist.encoded(node, drawn, self.known) if alone else None
        parts = ((*got, 0.0),) if got is not None else ()
        if not parts:
            found = self.substitute(node.text.font, drawn) if alone and self.substitute and ch.isprintable() and ch != UNKNOWN else None
            if found is None:
                self.lost.append(ch)
                return []
            self.foreign.setdefault(ch, found[0])
            parts = tuple(found[1])
        width = sum(_advance(node, node.text.font, data, w) - kern / 1000.0 * _unit(node) for _, data, w, kern in parts) * _along(node)
        return [_Unit(ch, at, node.id, None, parts, width, ink)]

    # ---- odstępy między sąsiadami -----------------------------------------------------------

    def _before(self, left: _Unit, right: _Unit) -> "tuple | None":
        """Liczby TJ między znakami, które i przedtem stały obok siebie na papierze; None – nie stały."""
        if left.cell is None or right.cell is None:
            return None
        p, q = self.flow.cells[left.cell], self.flow.cells[right.cell]
        if p.line == q.line and 0 <= p.k == q.k - 1 and p.kind == q.kind == "glyph" and q.cell.data:
            return q.cell.before
        return None

    def _kern(self, left: _Unit, right: _Unit) -> float:
        """To samo w jednostkach strony, także przez przerwę między napisami."""
        if self._even(left, right):
            return 0.0
        before = self._before(left, right)
        if before is not None:
            node = self.dom.nodes[right.node]
            return _shift(node, before) * _along(node)
        if left.cell is not None and right.cell is not None:
            p, q = self.flow.cells[left.cell], self.flow.cells[right.cell]
            if p.line == q.line and 0 <= p.k == q.k - 2:
                gap = self.typist.wording(self.flow.lines[p.line]).cells[p.k + 1]
                if gap.node < 0 and not gap.text:
                    return gap.adv
        return 0.0

    def _even(self, left: _Unit, right: _Unit) -> bool:
        """Czy odstęp między nimi jest tu ustalany od nowa."""
        return self.flow.align == "justify" and " " in (left.text, right.text)

    def _pair(self, a: _Unit, b: _Unit) -> float:
        """Odstęp między sąsiadami w kolejności czytania."""
        if a.cell is not None and b.cell is not None and self.flow.cells[a.cell].k > self.flow.cells[b.cell].k:
            return self._kern(b, a)
        return self._kern(a, b)

    # ---- wiersze ----------------------------------------------------------------------------

    def run(self) -> Composed:
        flow, units = self.flow, self.units
        rows = self._rows()
        kept = {r.old for r in rows}
        if len(kept) > len(flow.lines):                     # nowe są tylko całe wiersze: zapisze je któryś z dawnych
            k = next(k for k, r in enumerate(rows) if r.old is None)
            k += 1 if k + 1 < len(rows) and rows[k + 1].old is not None else -1
            kept.discard(rows[k].old)
            rows[k] = rows[k]._replace(old=None)
        drop = frozenset(i for n, line in enumerate(flow.lines) if n not in kept for i in line.ids)
        pieces: "list[Piece]" = []
        lines: "list[Placed]" = []
        shift: "dict[int, tuple[float, float]]" = {}

        def at(i: int) -> int:
            return units[i].at if i < len(units) else len(self.text)
        for k, r in enumerate(rows):
            b = flow.baseline(k)
            if r.old is not None:
                line = flow.lines[r.old]
                if b != line.b:
                    shift.update((x, (0.0, b - line.b)) for x in line.ids)
                even = flow.align == "justify" and (r.old < len(flow.lines) - 1 or flow.cut)
                lines.append(Placed(at(r.start), at(r.end), line.a0, line.a1 - line.a0, b, r.old, even))
                continue
            row = units[r.start:r.end]
            while row and row[-1].text in (" ", "\n"):
                row.pop()
            new, a, width, even = self._set(row, self._opening(r.start), r.last, b)
            pieces += new
            lines.append(Placed(at(r.start), at(r.end), a, width, b, None, even))
        return Composed(lines, pieces, min(drop) if pieces else None, drop, shift, tuple(self.foreign.items()),
                        "".join(dict.fromkeys(self.lost)))

    def _opening(self, i: int) -> bool:
        """Czy znak i zaczyna akapit."""
        return i == 0 or self.units[i - 1].text == "\n"

    def _rows(self) -> "list[_Row]":
        flow, units = self.flow, self.units
        total = len(flow.lines)
        position = {u.cell: n for n, u in enumerate(units) if u.cell is not None}
        begin: "dict[int, int]" = {}                        # dawny wiersz → pierwszy znak, jeżeli cały jest bez zmian
        stop: "dict[int, int]" = {}                         # … i pierwszy znak za nim (razem z odstępem, który go kończy)
        for n, (c0, c1) in enumerate(flow.spans):
            have = [position.get(c) for c in range(c0, c1) if flow.cells[c].cell.text]
            if self.anew or have[0] is None or have != list(range(have[0], have[0] + len(have))) or any(units[x].ink for x in have):
                continue
            begin[n] = have[0]
            stop[n] = have[-1] + 1
            if n < total - 1 and flow.cells[c1].cell.text and stop[n] < len(units) and units[stop[n]].cell == c1:
                stop[n] += 1

        def follows(n: int) -> bool:
            """Czy za wierszem n jest to, co przedtem."""
            if n == total - 1:
                return stop[n] == len(units)
            c0 = next(c for c in range(*flow.spans[n + 1]) if flow.cells[c].cell.text)
            return position.get(c0) == stop[n]
        rest = [False] * (total + 1)                        # od wiersza n do końca nic się nie zmieniło
        for n in range(total - 1, -1, -1):
            rest[n] = n in begin and follows(n) and (n == total - 1 or rest[n + 1])
        starting = {x: n for n, x in begin.items()}
        indented = abs(flow.first - flow.start) > 1e-6
        out: "list[_Row]" = []
        at, changed = 0, False
        while at < len(units) or not out:
            n = starting.get(at)
            if n is not None and indented and (n == 0) != self._opening(at):
                n = None
            if n is not None and rest[n]:
                return out + [_Row(begin[k], stop[k], k, k == total - 1) for k in range(n, total)]
            if n is not None and not changed and n == len(out) and n + 1 < total and follows(n) and self._same_word(n + 1, position):
                out.append(_Row(at, stop[n], n, False))
                at = stop[n]
                continue
            changed = True
            end, last = self._break(at)
            same = n is not None and end == stop[n] and (n == total - 1) == last
            out.append(_Row(at, end, n if same else None, last))
            at = end
            if at == len(units) and units and units[-1].text == "\n":
                out.append(_Row(at, at, None, True))
        return out

    def _same_word(self, n: int, position: "dict[int, int]") -> bool:
        """Czy pierwszy wyraz wiersza n jest bez zmian (krótszy mógłby się zmieścić w poprzednim)."""
        pos = None
        for c in range(*self.flow.spans[n]):
            s = self.flow.cells[c].cell.text
            if not s:
                continue
            if pos is None:
                pos = position.get(c)
            if pos is None or pos >= len(self.units) or self.units[pos].cell != c:
                return False
            if s == " ":
                return True
            pos += 1
        return pos is not None and (pos == len(self.units) or not self.units[pos].text.strip() or self.units[pos].cell is not None)

    def _break(self, at: int) -> "tuple[int, bool]":
        """Gdzie kończy się wiersz zaczynający się w at i czy nic się za nim nie zawija."""
        flow, units = self.flow, self.units
        justify = flow.align == "justify"
        room = math.inf if flow.single else flow.end - (flow.first if self._opening(at) else flow.start)
        room += 0.02 * flow.em
        used = held = slack = 0.0                           # zajęte; odstępy, za którymi jeszcze nic nie ma; o ile da się je ścieśnić
        best: "int | None" = None
        for i in range(at, len(units)):
            u = units[i]
            if u.text == "\n":
                return i + 1, True
            if u.text == " ":
                width = self._natural(u.node) if justify else u.width
                best = i + 1 if i > at else best
                held += width + (self._pair(units[i - 1], u) if i > at else 0.0)
                slack += flow.shrink * width
                continue
            if u.text == SOFT:
                if i > at and used + self._hyphen(u)[1] <= room + slack:
                    best = i + 1
                continue
            kern = self._pair(units[i - 1], u) if i > at else 0.0
            if i > at and (_cjk(u.text[0]) or _cjk(units[i - 1].text[-1])) and unicodedata.category(u.text[0])[0] != "P":
                best = i
            if i > at and used + held + kern + u.width > room + slack:
                return (best if best is not None else i), False
            used += held + kern + u.width
            held = 0.0
            if u.text in ("-", "‐", "–") and i > at and units[i - 1].text[-1:].isalpha() and i + 1 < len(units) and units[i + 1].text[:1].isalpha():
                best = i + 1
        return len(units), True

    def _hyphen(self, u: _Unit) -> "tuple[tuple, float]":
        """Kreska na końcu wiersza podzielonego w środku wyrazu."""
        node = self.dom.nodes[u.node]
        if u.cell is not None:
            c = self.flow.cells[u.cell].cell
            return (("", c.data, _width(node.text.font, c.data), 0.0),), c.adv * _along(node)
        lost = len(self.lost)
        got = self._new(node, "-", u.at, u.ink)
        del self.lost[lost:]
        return (got[0].parts, got[0].width) if got else ((), 0.0)

    # ---- jeden wiersz -----------------------------------------------------------------------

    def _set(self, row: "list[_Unit]", opening: bool, last: bool, b: float) -> "tuple[list[Piece], float, float, bool]":
        """Kawałki wiersza, jego lewy koniec, szerokość i czy jest wyjustowany."""
        flow = self.flow
        if row and row[-1].text == SOFT:                    # tu kreskę widać
            parts, width = self._hyphen(row[-1])
            row = [*row[:-1], row[-1]._replace(text="-", parts=parts, width=width)]
        row = [u for u in row if u.text != SOFT]
        justify = flow.align == "justify"
        if justify:
            row = [u._replace(width=self._natural(u.node)) if u.text == " " else u for u in row]
        shown = [row[i] for i in bidi.visual([u.text for u in row], flow.rtl)]
        kerns = [self._kern(p, q) for p, q in zip(shown, shown[1:])]
        width = sum(u.width for u in shown) + sum(kerns)
        left, right = flow.sides
        if opening:
            left, right = (left, -flow.first) if flow.rtl else (flow.first, right)
        extra, gaps = 0.0, sum(u.text == " " for u in shown)
        if justify and gaps and (not last or width > right - left or flow.cut and width > 0.7 * (right - left)):
            extra = (right - left - width) / gaps
            width = right - left
        if flow.single:
            line = flow.lines[0]
            a = line.a1 - width if flow.rtl else line.a0
        elif flow.align == "center":
            a = (left + right - width) / 2
        else:
            a = right - width if flow.align == "right" or justify and flow.rtl else left
        return self._pieces(shown, kerns, extra, a, b), a, width, bool(extra)

    def _pieces(self, shown: "list[_Unit]", kerns: "list[float]", extra: float, a: float, b: float) -> "list[Piece]":
        out: "list[Piece]" = []
        pen, begun, node, cur, ink = a, a, None, "", ""
        items: list = []

        def close() -> None:
            if any(isinstance(x, bytes) for x in items):
                end = (Ink(""),) if ink else ()
                out.append(Piece(node.id, begun, b + self._looks[node.id][0], (*items, *end)))
            items.clear()

        def put(name: str, data: bytes) -> None:
            nonlocal cur
            if name != cur:
                items.append(name)
                cur = name
            items.append(data)

        for n, u in enumerate(shown):
            own = self.dom.nodes[u.node]
            before = self._before(shown[n - 1], u) if n and not self._even(shown[n - 1], u) else None
            pen += kerns[n - 1] if n else 0.0
            if own is not node:
                close()
                node, begun, cur, ink = own, pen, "", ""
            elif before is not None:                        # te same liczby i kody co przedtem
                for x in before:
                    if isinstance(x, float):
                        items.append(x)
                    else:
                        put("", x)
            elif n and kerns[n - 1]:
                items.append(-kerns[n - 1] / self._size(node) * 1000.0)
            if u.text.strip() and u.ink != ink:
                ink = u.ink
                items.append(Ink(ink))
            real = 0.0
            for name, data, w, kern in self._data(u):
                if kern:
                    items.append(kern)
                put(name, data)
                real += _advance(node, node.text.font, data, w) * _along(node) - kern / 1000.0 * self._size(node)
            wide = u.width + (extra if u.text == " " else 0.0)
            if abs(wide - real) > 1e-6:
                items.append(-(wide - real) / self._size(node) * 1000.0)
            pen += wide
        close()
        return out

    def _data(self, u: _Unit) -> tuple:
        if u.parts or u.cell is None:
            return u.parts
        c = self.flow.cells[u.cell]
        if c.kind != "glyph" or not c.cell.data:
            return ()
        return (("", c.cell.data, _width(self.dom.nodes[u.node].text.font, c.cell.data), 0.0),)
