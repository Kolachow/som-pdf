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
from collections import Counter
from dataclasses import dataclass, field, replace
from typing import NamedTuple

from . import bidi
from .dom import Box
from .patch import Rise
from .textline import (_SHAPED, UNKNOWN, Cell, Ink, Line, Shaper, Substitute, Typist, Wording, _advance, _along, _measure, _shift, _unit, _width,
                       joined, rules)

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

ALEFS = "اأإآٱ"                                             # z literą ل przed sobą rysują się razem
JOINERS = "\u200c\u200d"
# te same kształty na początku i w środku wyrazu
_ALIKE = {"ي": "ی", "ی": "ي", "ه": "ھہ", "ھ": "هہ", "ہ": "هھ", "ك": "ک", "ک": "ك"}

_BULLET = re.compile(r"^\s*(?:[•‣▪▫◦·●○■□➢➤✓–—*§\-]|\(?(?:\d{1,3}|[A-Za-z]|[ivxIVX]{1,5})[.)])\s")
_HYPHENS = ("-", "‐")
_LEADER = re.compile(r"(?:\.\s?){4,}|…{2,}|(?:·\s?){4,}|_{4,}|^\s{2,}\S")      # kropki spisu treści, wcięcie spacjami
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
    flows: "Flows | None" = field(default=None, compare=False, repr=False)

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
        self._memo: "dict[tuple, object]" = {}              # to, co liczy się raz na wiersz albo kolumnę
        self._orders: "dict[tuple, list[int] | None]" = {}
        self._drawn: "dict[int, bool] | None" = None        # czcionka → czy nawiasy są takie, jakie widać
        self._shapes: "dict[tuple, bytes] | None" = None    # (czcionka, litery, kształt) → kod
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
        if rtl:
            texts = [self._reading(x, rtl) for x in column]
        out: "list[tuple]" = []
        cur, options, start = [column[0]], set(SIDES), _start(column[0], rtl)
        for i in range(1, len(column)):
            q = column[i]
            got = self._joined(cur, options, start, q, texts[i - 1], texts[i], rtl, column)
            if got is None:
                out += self._sentences(cur, rtl, options, start, column, texts[i - len(cur):i])
                cur, options, start = [q], set(SIDES), _start(q, rtl)
            else:
                cur.append(q)
                options, start = got
        out += self._sentences(cur, rtl, options, start, column, texts[len(column) - len(cur):])
        return out

    @staticmethod
    def _sentences(cur: "list[Line]", rtl: bool, options: "set[str]", start: float, column: "list[Line]",
                   texts: "list[str]") -> "list[tuple]":
        """Akapit albo – gdy każdy wiersz kończy zdanie, a następny zaczyna nowe – osobne wiersze."""
        if len(cur) > 2 and all(a.rstrip()[-1:] in ".!?:" and (b.lstrip()[:1].isupper() or b.lstrip()[:1].isdigit())
                                for a, b in zip(texts, texts[1:])):
            return [([x], rtl, set(SIDES), _start(x, rtl), column) for x in cur]
        return [(cur, rtl, options, start, column)]

    def _order(self, line: Line, rtl: bool, before: str = "", after: str = "") -> "list[int] | None":
        """Kolejność czytania znaków wiersza; None – nie da się jej odgadnąć. before, after – sąsiednie wiersze akapitu."""
        key = line.ids[0], rtl, before, after
        if key not in self._orders:
            self._orders[key] = bidi.logical([c.text for c in self.typist.wording(line).cells], rtl, before, after)
        return self._orders[key]

    def _meant(self, line: Line, rtl: bool, before: str = "", after: str = "") -> "list[str]":
        """Znaczenie znaków wiersza w kolejności czytania."""
        own = [self.typist.wording(line).cells[k] for k in self._order(line, rtl, before, after)]
        return bidi.readable([c.text for c in own], rtl, lambda k: own[k].node < 0 or self.drawn(self.dom.nodes[own[k].node].text.font),
                             before, after)

    def _reading(self, line: Line, rtl: bool) -> str:
        return self.typist.wording(line).string if self._order(line, rtl) is None else "".join(self._meant(line, rtl))

    def drawn(self, font) -> bool:
        """Czy nawiasy pisane tą czcionką od prawej są w pliku takie, jakie widać (a nie takie, jakie się wpisuje)."""
        if self._drawn is None:
            score: "dict[int, list[int]]" = {}
            for x in self._lines.values():
                w = self.typist.wording(x)
                if not bidi.right_to_left(w.string) or not any(bidi.mirrored(c) != c for c in w.string):
                    continue
                rtl = bidi.direction(w.string) == "R"
                own = [w.cells[k] for k in self._order(x, rtl) or ()]
                fonts = [id(self.dom.nodes[c.node].text.font) if c.node >= 0 and bidi.mirrored(c.text) != c.text else 0 for c in own]
                for f in set(fonts) - {0}:
                    for k in (0, 1):
                        meant = bidi.readable([c.text for c in own], rtl, lambda _: bool(k))
                        score.setdefault(f, [0, 0])[k] += _facing(meant, [g == f for g in fonts])
            self._drawn = {f: s[1] >= s[0] for f, s in score.items()}
        return self._drawn.get(id(font), True)

    def _joined(self, cur: "list[Line]", options: "set[str]", start: float, q: Line, before: str, text: str, rtl: bool,
                column: "list[Line]") -> "tuple[set[str], float] | None":
        """Czy wiersz q jest dalszym ciągiem akapitu: (możliwe wyrównania, początek wierszy)."""
        p, em = cur[-1], q.em
        near = NEAR * em
        if len(cur) >= MAX_LINES or q.ids[0] in self._marked or _BULLET.match(text) or not before.strip() or not text.strip() \
                or self._tabbed(p, before) or self._tabbed(q, text) or self._ruled(p, q):
            return None
        if len(cur) > 1 and abs(abs(q.b - p.b) - abs(cur[1].b - cur[0].b)) > EVEN * em or abs(q.b - p.b) > 1.35 * self._tight(column):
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
        far, wide, ends = self._extent(column, rtl)

        def reach(edge: float) -> bool:
            """Czy jakiś wiersz kolumny oprócz p kończy się nie bliżej niż edge."""
            return len(ends) - bisect.bisect_left(ends, edge) > (_end(p, rtl) >= edge)
        need = self._space(p, q) * em + self._first_word(q, rtl)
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
        if rtl or not first.isupper() and any(map(_cjk, opening[:4])):      # pismo bez wielkich liter
            return left, start
        if "start" in left and wide >= SHORT * em and abs(_end(p, rtl) - far) <= near and reach(far - near):
            return left, start                              # wyjustowane
        if wide >= NARROW * em and reach(far - 5 * em):
            return left, start
        return None

    def _space(self, *lines: Line) -> float:
        """Zwykły odstęp między wyrazami (em) – ten sam, którym zapis składa akapit; gdy go nie widać – trochę szerszy niż zwykle."""
        usual = [x for x in ([w / k for w, k in self._blanks(line) if w / k < 0.6] for line in lines) if x]
        return min(map(statistics.median, usual)) if usual else 0.3

    def _first_word(self, line: Line, rtl: bool) -> float:
        """Szerokość pierwszego wyrazu wiersza."""
        w = self.typist.wording(line)
        lo, hi = math.inf, -math.inf
        for k in self._order(line, rtl) or range(len(w.cells)):
            c = w.cells[k]
            if c.node >= 0 and c.text.strip():
                lo, hi = min(lo, w.pens[k]), max(hi, w.pens[k] + c.adv * _along(self.dom.nodes[c.node]))
            elif c.text and hi > lo:
                break
        return max(0.0, hi - lo)

    def _tight(self, column: "list[Line]") -> float:
        """Zwykła odległość wierszy w kolumnie: najmniejsza, która się powtarza."""
        key = "tight", id(column)
        if key not in self._memo:
            found = sorted(abs(a.b - b.b) / a.em for a, b in zip(column, column[1:]))
            self._memo[key] = next((b * column[0].em for a, b in zip(found, found[1:]) if b - a <= 0.02), math.inf)
        return self._memo[key]

    def _extent(self, column: "list[Line]", rtl: bool) -> "tuple[float, float, list[float]]":
        """Najdalszy koniec wierszy kolumny, najszerszy wiersz i końce wszystkich (rosnąco)."""
        key = "extent", id(column), rtl
        if key not in self._memo:
            ends = sorted(_end(x, rtl) for x in column)
            self._memo[key] = ends[-1], max(x.a1 - x.a0 for x in column), ends
        return self._memo[key]

    def shape(self, font, text: str, form: int) -> "bytes | None":
        """Kod, którym ta czcionka rysuje literę (albo ich połączenie) w tym kształcie – znany ze słów tej strony."""
        if self._shapes is None:
            found: "dict[tuple, Counter]" = {}
            for x in self._lines.values():
                w = self.typist.wording(x)
                rtl = bidi.direction(w.string) == "R"
                if not bidi.right_to_left(w.string) or self._order(x, rtl) is None:
                    continue
                meant = self._meant(x, rtl)
                whole, at = "".join(meant), 0
                shapes = bidi.shapes(whole)
                for k, s in zip(self._order(x, rtl), meant):
                    c = w.cells[k]
                    if c.node >= 0 and c.data and any(map(bidi.cursive, s)):
                        ready = bidi.plain(c.text)[1]
                        mine = bidi.form(shapes, whole, at, at + len(s)) if ready is None else ready
                        found.setdefault((id(self.dom.nodes[c.node].text.font), s, mine), Counter())[c.data] += 1
                    at += len(s)
            self._shapes = {key: n.most_common(1)[0][0] for key, n in found.items()}
        alike = _ALIKE.get(text, "") if form in (bidi.INITIAL, bidi.MEDIAL) else ""
        for s in (text, *alike):
            data = self._shapes.get((id(font), s, form))
            if data is None and len(s) == 1 and bidi.ready(s, form):
                data = self.typist.drawing(font, bidi.ready(s, form))
            if data is not None:
                return data
        return None

    def _tabbed(self, x: Line, text: str) -> bool:
        """Czy wiersz ma w środku przerwę jak między kolumnami tabeli (albo kropki spisu treści)."""
        blanks = self._blanks(x)
        if _LEADER.search(text) or any(k >= 3 for _, k in blanks):
            return True
        found = [w for w, _ in blanks]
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
            even = all(abs(x - end) <= near for x in ends[:-1]) and full >= (2 if n > 3 else max(2.0, 0.25 * len(column))) \
                or n > 2 and all(abs(x - end) <= 2 * near for x in ends[:-1]) and most >= 4 and most >= 0.5 * len(column)
            even = even and not self._alike(lines)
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
        flow = Flow(list(lines), rtl, side, first, start, end, lead, flows=self)
        return flow if self._read(flow) else None

    def _alike(self, lines: "list[Line]") -> bool:
        """Czy odstępy są we wszystkich wierszach takie same: równe końce wierszy to wtedy przypadek, a nie justowanie."""
        found = [[w / k for w, k in self._blanks(x) if w / k < 0.6] for x in lines]
        widths = [statistics.median(x) for x in found if x]
        return len(widths) > 1 and max(widths) - min(widths) <= 0.005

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
        mixed = len(flow.lines) > 1 and any(bidi.right_to_left(self.typist.wording(x).string) for x in flow.lines)
        read = [self._reading(x, flow.rtl).strip() if mixed else "" for x in flow.lines]
        for n, line in enumerate(flow.lines):
            w = self.typist.wording(line)
            own = [c.text for c in w.cells]
            around = (read[n - 1] + " " if n else "", " " + read[n + 1] if n + 1 < len(read) else "") if mixed else ()
            if self._order(line, flow.rtl, *around) is None:
                around = ()
            order = self._order(line, flow.rtl, *around)
            if order is None:
                return False
            home = next(c.node for c in w.cells if c.node >= 0)
            mine = []
            for k, c in enumerate(w.cells):
                kind = "glyph" if c.node >= 0 else "gap"
                home = c.node if c.node >= 0 else home
                mine.append(_FCell(n, k, c if c.node >= 0 else c._replace(node=home), kind))
            mine = [mine[k]._replace(cell=mine[k].cell._replace(text=t)) for k, t in zip(order, self._meant(line, flow.rtl, *around))]
            read[n] = "".join(c.cell.text for c in mine).strip()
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
        key = "blanks", line.ids[0]
        if key not in self._memo:
            self._memo[key] = self._gaps(line)
        return self._memo[key]

    def _gaps(self, line: Line) -> "list[tuple[float, int]]":
        seen = self.typist.visible(line)
        shown = iter(zip(seen, seen[1:]))
        out, spaces, begun = [], 0, False
        for c in self.typist.wording(line).cells:
            if c.node >= 0 and c.text.strip():
                if bidi.above(c.text):
                    continue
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
        texts = [c.cell.text for c in cells[-40:]]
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


def _facing(texts: "list[str]", counted: "list[bool]") -> int:
    """Ile nawiasów (counted) stoi swoją stroną do wyrazu, przy którym jest."""
    found = 0
    for k, s in enumerate(texts):
        if counted[k]:
            before, after = "".join(texts[max(0, k - 1):k])[-1:], "".join(texts[k + 1:k + 2])[:1]
            word = before[:1].isalnum(), after[:1].isalnum()
            found += word == ((False, True) if s in bidi.OPENING else (True, False))
    return found


# ---- skład --------------------------------------------------------------------------------------

class _Raw(NamedTuple):
    """Znak nowego wpisu: dawny (cell – numer w Flow.cells) albo nowy."""
    text: str
    cell: "int | None"
    at: int
    node: int
    ink: str


class _Unit(NamedTuple):
    """Znak (albo połączenie znaków) nowego wpisu."""
    text: str
    at: int                                                 # miejsce we wpisie
    node: int                                               # napis, którego wygląd ma
    cell: "int | None"                                      # dawny znak (numer w Flow.cells)
    parts: tuple                                            # (czcionka, kod, szerokość em, liczba TJ przed[, o ile wyżej em]);
    width: float                                            # puste – odstęp przesunięciem
    ink: str = ""
    turned: "bool | None" = None                            # nawias: czy obrócony do pisma od prawej; None – nie wiadomo


class _Row(NamedTuple):
    start: int                                              # znaki [start, end) – numery _Unit
    end: int
    old: "int | None"                                       # dawny wiersz, który zostaje
    last: bool                                              # za nim nic się nie zawija


def compose(typist: Typist, flow: Flow, text: str, substitute: "Substitute | None" = None, inks=(), wide: float = 0.0,
            shaper: "Shaper | None" = None) -> Composed:
    """Akapit z nowym wpisem; inks – kolory kawałków wpisu: (ile znaków, kolor); wide – inna szerokość szpalty."""
    return _Composer(typist, widened(flow, wide), text, substitute, inks, bool(wide), shaper).run()


def widened(flow: Flow, wide: float) -> Flow:
    return replace(flow, end=flow.start + wide) if wide and not flow.single else flow


def _bound(text: str) -> bool:
    """Czy kształt albo miejsce tych znaków zależy od sąsiednich."""
    return any(bidi.letters(c) for c in text) or bidi.above(text) or text in JOINERS


class _Composer:
    def __init__(self, typist: Typist, flow: Flow, text: str, substitute: "Substitute | None", inks, anew: bool,
                 shaper: "Shaper | None") -> None:
        self.typist, self.flow, self.dom, self.text, self.substitute, self.shaper = typist, flow, typist.dom, text, substitute, shaper
        self.anew = anew                                    # inna szerokość: wszystkie wiersze od nowa
        self.colors = [c for n, c in inks for _ in range(n)]
        self.foreign: "dict[str, str]" = {}
        self.lost: "list[str]" = []
        self.known: "dict[str, list]" = {}                  # znak, który widać → gdzie i jakim kodem jest zapisany
        self.turned: "dict[str, list]" = {}                 # nawias, który się wpisuje → to samo w piśmie od prawej
        self.raw = {k: typist.wording(flow.lines[c.line]).cells[c.k].text for k, c in enumerate(flow.cells) if c.kind == "glyph"}
        for k, c in enumerate(flow.cells):
            s = self.raw.get(k, "")
            if c.cell.data and len(s) == 1 and s not in (UNKNOWN, SOFT) and c.cell.text != SOFT:
                turned = bidi.mirrored(s) != s and flow.rtl and not self._drawn(c.cell.node)
                (self.turned if turned else self.known).setdefault(s, []).append((self.dom.nodes[c.cell.node], c.cell.data))
        full = [k for k, c in enumerate(flow.cells) if c.cell.text]
        self._rank = {k: n for n, k in enumerate(full)}
        spaces = [c for c in flow.cells if c.cell.text == " " and c.kind != "joint"]
        self._typed_spaces = not spaces or any(c.cell.data for c in spaces)
        self._looks = {r.id: (r.b - x.b, r.em) for x in flow.lines for r in x.runs}
        self.units = self._units()
        self._levels: "list[int]" = []                      # kierunek każdego znaku
        for end in [k + 1 for k, u in enumerate(self.units) if u.text == "\n" or k + 1 == len(self.units)]:
            self._levels += bidi.levels_of([u.text for u in self.units[len(self._levels):end]], flow.rtl)

    # ---- znaki ------------------------------------------------------------------------------

    def _size(self, node) -> float:
        """Ile na stronie ma tysiąc jednostek TJ."""
        return _unit(node) * _along(node)

    def _natural(self, node: int) -> float:
        return self.flow.space * self._looks[node][1]

    def _units(self) -> "list[_Unit]":
        raw: "list[_Raw]" = []
        for home, k, ch, at in Typist._compared(self.flow.wording, self.text)[1]:
            s = ch if k is None else self.flow.cells[k].cell.text
            if s:                                           # przerwa między napisami wraca jako odstęp między sąsiadami
                raw.append(_Raw(s, k, at, home, self.colors[at] if at < len(self.colors) else ""))
        whole, old = "".join(r.text for r in raw), self.flow.wording
        starts, at = [], 0
        for r in raw:
            starts.append(at)
            at += len(r.text)
        now = was = []
        if any(map(_bound, whole)):
            now, was = bidi.shapes(whole), bidi.shapes(old.string)
        out: "list[_Unit]" = []
        i = 0
        while i < len(raw):
            j = i
            while j < len(raw) and now and (_bound(raw[j].text) or j + 1 < len(raw) and bidi.above(raw[j + 1].text) and raw[j].text.strip()):
                j += 1
            if j == i:
                out += self._unit(raw[i])
                i += 1
                continue
            forms = [bidi.form(now, whole, starts[n], starts[n] + len(raw[n].text)) for n in range(i, j)]
            before = [None if r.cell is None else bidi.form(was, old.string, old.first[r.cell], old.first[r.cell] + len(r.text)) for r in raw[i:j]]
            out += self._word(raw[i:j], forms, before)
            i = j
        return out

    def _drawn(self, node: int) -> bool:
        return self.flow.flows.drawn(self.dom.nodes[node].text.font)

    def _unit(self, r: _Raw) -> "list[_Unit]":
        node = self.dom.nodes[r.node]
        if r.cell is None:
            return self._new(node, r.text, r.at, r.ink)
        c = self.flow.cells[r.cell]
        if c.kind == "joint":
            return [u._replace(cell=r.cell) for u in self._new(node, r.text, r.at, "")]
        width = c.cell.adv * (_along(node) if c.kind == "glyph" else 1.0)
        bracket = c.kind == "glyph" and bidi.mirrored(r.text) != r.text
        turned = self.raw[r.cell] != r.text if bracket and self._drawn(r.node) else None
        return [_Unit(r.text, r.at, r.node, r.cell, (), width, r.ink if r.text.strip() else "", turned)]

    def _new(self, node, ch: str, at: int, ink: str, odd: "bool | None" = None) -> "list[_Unit]":
        """Nowy znak; odd – czy w kawałku pisanym od prawej."""
        if ch in ("\n", SOFT):
            return [_Unit(ch, at, node.id, None, (), 0.0)]
        if ch == " ":
            got = self.typist.encoded(node, " ", self.known) if self._typed_spaces else None
            return [_Unit(ch, at, node.id, None, () if got is None else ((*got, 0.0),), self._natural(node.id))]
        odd = self.flow.rtl if odd is None else odd
        drawn = bidi.mirrored(ch) if odd else ch
        alone = not joined(ch, _SHAPED) and not bidi.letters(ch)
        got = None
        if drawn != ch:                                     # czcionka, w której nawiasy są zapisane tak, jak się je wpisuje
            data = next((d for n, d in self.turned.get(ch, ()) if n.text.font is node.text.font), None)
            got = None if data is None else ("", data, _width(node.text.font, data))
        got = got or (self.typist.encoded(node, drawn, self.known) if alone else None)
        parts = ((*got, 0.0),) if got is not None else ()
        if not parts:
            good = alone and self.substitute and ch.isprintable() and ch != UNKNOWN and _measure(node.text.font) == 1.0
            found = self.substitute(node.text.font, drawn) if good else None
            if found is None:
                self.lost.append(ch)
                return []
            self.foreign.setdefault(ch, found[0])
            parts = tuple(found[1])
        width = sum(_advance(node, node.text.font, data, w) - kern / 1000.0 * _unit(node) for _, data, w, kern in parts) * _along(node)
        return [_Unit(ch, at, node.id, None, parts, width, ink, odd if drawn != ch else None)]

    # ---- litery, których kształt zależy od sąsiednich ---------------------------------------

    def _beside(self, p: _Raw, q: _Raw) -> bool:
        """Czy oba znaki są dawne i tak samo stały jeden za drugim."""
        return p.cell is not None and q.cell is not None and self._rank[q.cell] == self._rank[p.cell] + 1

    def _word(self, word: "list[_Raw]", forms: "list[int]", before: "list[int | None]") -> "list[_Unit]":
        """Wyraz pisma łączonego (także litery z samogłoskami): dawny, z liter czcionki strony albo cały czcionką zastępczą."""
        if all(a == b for a, b in zip(forms, before)) and all(self._beside(p, q) for p, q in zip(word, word[1:])):
            return [u for r in word for u in self._unit(r)]
        got = self._own(word, forms, before)
        if got is None:
            got = self._whole(word)
        if got is None:
            got = []
            for r in word:
                if r.cell is not None:
                    got += self._unit(r)
                elif _bound(r.text):
                    self.lost.append(r.text)
                else:
                    got += self._new(self.dom.nodes[r.node], r.text, r.at, r.ink)
        return got

    def _own(self, word: "list[_Raw]", forms: "list[int]", before: "list[int | None]") -> "list[_Unit] | None":
        out: "list[_Unit]" = []
        same = [a == b for a, b in zip(forms, before)]
        n = 0
        while n < len(word):
            r, node = word[n], self.dom.nodes[word[n].node]
            if bidi.above(r.text):
                if not n or not same[n - 1] or not self._beside(word[n - 1], r):
                    return None
                out += self._unit(r)
                n += 1
                continue
            if r.text == "ل":
                m = n + 1
                while m < len(word) and bidi.above(word[m].text):
                    m += 1
                if m < len(word) and word[m].text in ALEFS and not all(self._beside(p, q) for p, q in zip(word[n:m], word[n + 1:m + 1])):
                    data = self.flow.flows.shape(node.text.font, r.text + word[m].text, bidi.FINAL if forms[n] in (bidi.FINAL, bidi.MEDIAL)
                                                 else bidi.ISOLATED) if m == n + 1 else None
                    if data is None:
                        return None
                    out.append(self._coded(r._replace(text=r.text + word[m].text), data))
                    n = m + 1
                    continue
            if r.cell is not None and same[n] or r.text in JOINERS:
                out += self._unit(r) if r.cell is not None else [_Unit(r.text, r.at, r.node, None, (), 0.0)]
            elif any(map(bidi.cursive, r.text)):
                data = self.flow.flows.shape(node.text.font, r.text, forms[n])
                if data is None:
                    return None
                out.append(self._coded(r, data))
            elif bidi.letters(r.text):
                return None
            else:
                out += self._new(node, r.text, r.at, r.ink)
            n += 1
        return out

    def _coded(self, r: _Raw, data: bytes) -> _Unit:
        node = self.dom.nodes[r.node]
        w = _width(node.text.font, data)
        return _Unit(r.text, r.at, r.node, None, (("", data, w, 0.0),), _advance(node, node.text.font, data, w) * _along(node), r.ink)

    def _whole(self, word: "list[_Raw]") -> "list[_Unit] | None":
        """Cały wyraz czcionką zastępczą."""
        font = self.dom.nodes[word[0].node].text.font
        text = "".join(r.text for r in word)
        got = self.shaper(font, text) if self.shaper and _measure(font) == 1.0 and UNKNOWN not in text else None
        if got is None:
            return None
        owner = [(r, k) for r in word for k in range(len(r.text))]
        for c in text:
            if not bidi.mark(c):
                self.foreign.setdefault(c, got[0])
        out = []
        for c in got[1]:
            r, k = owner[c.start]
            node = self.dom.nodes[r.node]
            out.append(_Unit(text[c.start:c.end], r.at + k, r.node, None, c.glyphs, c.width * _unit(node) * _along(node), r.ink))
        return out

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
        return self._over(right) if right.cell is not None and bidi.above(right.text) else 0.0

    def _over(self, u: _Unit) -> float:
        """O ile znak nad literą zaczyna się za początkiem swojej litery, która na papierze stoi za nim."""
        c = self.flow.cells[u.cell]
        w = self.typist.wording(self.flow.lines[c.line])
        base = next((k for k in range(c.k + 1, len(w.cells)) if w.cells[k].text and not bidi.above(w.cells[k].text)), c.k)
        return w.pens[c.k] - w.pens[base]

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
            new, a, width, even = self._set(row, self._levels[r.start:r.start + len(row)], self._opening(r.start), r.last, b)
            pieces += new
            lines.append(Placed(at(r.start), at(r.end), a, width, b, None, even))
        return Composed(lines, pieces, max(drop) if pieces else None, drop, shift, tuple(self.foreign.items()),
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
        parted: "set[int]" = set()                          # … i tego odstępu już nie ma
        for n, (c0, c1) in enumerate(flow.spans):
            have = [position.get(c) for c in range(c0, c1) if flow.cells[c].cell.text]
            if self.anew or have[0] is None or have != list(range(have[0], have[0] + len(have))) or any(units[x].ink for x in have):
                continue
            begin[n] = have[0]
            stop[n] = have[-1] + 1
            if n < total - 1 and flow.cells[c1].cell.text:
                if stop[n] < len(units) and units[stop[n]].cell == c1:
                    stop[n] += 1
                else:
                    parted.add(n)

        def follows(n: int) -> bool:
            """Czy za wierszem n jest to, co przedtem."""
            if n == total - 1:
                return stop[n] == len(units)
            c0 = next(c for c in range(*flow.spans[n + 1]) if flow.cells[c].cell.text)
            return position.get(c0) == stop[n] and n not in parted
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

    def _set(self, row: "list[_Unit]", levels: "list[int]", opening: bool, last: bool,
             b: float) -> "tuple[list[Piece], float, float, bool]":
        """Kawałki wiersza, jego lewy koniec, szerokość i czy jest wyjustowany."""
        flow = self.flow
        if row and row[-1].text == SOFT:                    # tu kreskę widać
            parts, width = self._hyphen(row[-1])
            row = [*row[:-1], row[-1]._replace(text="-", parts=parts, width=width)]
        row, levels = [u for u in row if u.text != SOFT], [x for u, x in zip(row, levels) if u.text != SOFT]
        row = [self._facing(u, x % 2 == 1) for u, x in zip(row, levels)]
        justify = flow.align == "justify"
        if justify:
            row = [u._replace(width=self._natural(u.node)) if u.text == " " else u for u in row]
        shown = [row[i] for i in bidi.reorder(levels)]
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

    def _facing(self, u: _Unit, odd: bool) -> _Unit:
        """Nawias obrócony w stronę pisma, w którym stoi."""
        if u.turned in (None, odd):
            return u
        lost = len(self.lost)
        got = self._new(self.dom.nodes[u.node], u.text, u.at, u.ink, odd)
        del self.lost[lost:]
        return got[0] if got else u

    def _pieces(self, shown: "list[_Unit]", kerns: "list[float]", extra: float, a: float, b: float) -> "list[Piece]":
        out: "list[Piece]" = []
        pen, begun, node, cur, ink, risen = a, a, None, "", "", 0.0
        items: list = []

        def close() -> None:
            if any(isinstance(x, bytes) for x in items):
                end = ((Rise(0.0),) if risen else ()) + ((Ink(""),) if ink else ())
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
                node, begun, cur, ink, risen = own, pen, "", "", 0.0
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
            for name, data, w, kern, *up in self._data(u):
                if kern:
                    items.append(kern)
                if (up[0] if up else 0.0) != risen:
                    risen = up[0] if up else 0.0
                    items.append(Rise(risen))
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
