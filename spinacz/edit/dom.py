"""Strona jako lista obiektów. To tylko spis: każdy obiekt pamięta, które bajty treści go rysują (Anchor), a treść strony
zostaje jedyną prawdą – nietknięte bajty przechodzą przez edycję bez zmian."""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import NamedTuple

Matrix = tuple                                              # (a, b, c, d, e, f)
IDENTITY: Matrix = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)

TEXT, IMAGE, PATH, SHADING, GROUP = "text", "image", "path", "shading", "group"


def mul(a: Matrix, b: Matrix) -> Matrix:
    """Najpierw a, potem b."""
    return (a[0] * b[0] + a[1] * b[2], a[0] * b[1] + a[1] * b[3], a[2] * b[0] + a[3] * b[2], a[2] * b[1] + a[3] * b[3],
            a[4] * b[0] + a[5] * b[2] + b[4], a[4] * b[1] + a[5] * b[3] + b[5])


def inverse(m: Matrix) -> "Matrix | None":
    d = m[0] * m[3] - m[1] * m[2]
    if not math.isfinite(d) or abs(d) < 1e-12:
        return None
    return (m[3] / d, -m[1] / d, -m[2] / d, m[0] / d, (m[2] * m[5] - m[3] * m[4]) / d, (m[1] * m[4] - m[0] * m[5]) / d)


def apply(m: Matrix, x: float, y: float) -> "tuple[float, float]":
    return m[0] * x + m[2] * y + m[4], m[1] * x + m[3] * y + m[5]


class Box(NamedTuple):
    """Prostokąt w układzie strony PDF (y w górę)."""
    x0: float
    y0: float
    x1: float
    y1: float

    @classmethod
    def of(cls, points) -> "Box":
        xs, ys = zip(*points)
        return cls(min(xs), min(ys), max(xs), max(ys))

    def __or__(self, o: "Box") -> "Box":
        return Box(min(self.x0, o.x0), min(self.y0, o.y0), max(self.x1, o.x1), max(self.y1, o.y1))

    def __and__(self, o: "Box") -> "Box":
        x0, y0 = max(self.x0, o.x0), max(self.y0, o.y0)
        return Box(x0, y0, max(x0, min(self.x1, o.x1)), max(y0, min(self.y1, o.y1)))

    def grown(self, d: float) -> "Box":
        return Box(self.x0 - d, self.y0 - d, self.x1 + d, self.y1 + d)

    def contains(self, x: float, y: float) -> bool:
        return self.x0 <= x <= self.x1 and self.y0 <= y <= self.y1


EVERYTHING = Box(-1e9, -1e9, 1e9, 1e9)


class Anchor(NamedTuple):
    """Miejsce w treści: bajty [start, end) strumienia strony albo formularza. path – położenia operatorów Do, przez
    które się do niego wchodzi (pusta = sama strona)."""
    path: "tuple[int, ...]"
    start: int
    end: int


class NativeColor(NamedTuple):
    """Kolor zapisany tak jak w pliku: operatory, które go ustawiły (przestrzeń i składowe bez przeliczania)."""
    code: bytes                                             # np. b"0 1 1 0 k" albo b"/Cs8 cs 1 scn"

    @property
    def space(self) -> str:
        last = self.code.rsplit(None, 1)[-1].lower() if self.code else b""
        return {b"g": "DeviceGray", b"rg": "DeviceRGB", b"k": "DeviceCMYK"}.get(last, "other")


BLACK_FILL, BLACK_STROKE = NativeColor(b"0 g"), NativeColor(b"0 G")


class TextState(NamedTuple):
    """Stan tekstu w chwili wypisania napisu – potrzebny do łatki, która niczego za sobą nie przesunie."""
    op: str                                                 # Tj ' " TJ
    font: object                                            # fonts.PdfFont albo None
    font_name: str
    size: float
    tc: float
    tw: float
    th: float                                               # skala pozioma (1 = 100 %)
    tl: float
    rise: float
    render: int
    tm: Matrix                                              # po przejściu do nowego wiersza (' i ")
    tlm: Matrix
    advance: float                                          # przesunięcie całego napisu w jednostkach tekstu
    offset: float                                           # położenie końca napisu względem początku wiersza (tlm)
    alphas: "tuple[float, float]" = (1.0, 1.0)              # krycie wypełnienia i linii


class Glyphs(NamedTuple):
    origins: list                                           # [(x, y, kod)] w układzie strony


class Scope(NamedTuple):
    """Fragment q … Q, w którym jest tylko ten jeden obiekt razem ze swoim przycięciem."""
    at: int                                                 # pozycja zaraz za operatorem q
    ctm: Matrix
    clip: Box                                               # przycięcie sprzed q
    held: bool = False                                      # sprzed q jest też maska albo przycięcie inne niż prostokąt


MAX_CLIPS = 64                                              # tyle przycięć jednego obiektu się pamięta


class Clip(NamedTuple):
    """Przycięcie: operator W albo ramka formularza."""
    id: int
    path: "tuple[int, ...]"
    start: int                                              # ścieżka przycięcia razem z operatorem, który ją kończy
    end: int
    box: Box
    rect: bool                                              # prostokąt o bokach równoległych do boków strony
    fixed: bool                                             # nie da się go usunąć: rysuje też coś albo jest ramką formularza


@dataclass(slots=True)
class Node:
    id: int
    kind: str
    anchor: Anchor
    ctm: Matrix                                             # układ obiektu → strona
    bbox: Box
    fill: NativeColor = BLACK_FILL
    stroke: NativeColor = BLACK_STROKE
    layer: str = ""
    layers: "tuple[str, ...]" = ()                          # wszystkie warstwy, w których leży; „#n” – warstwa samego obrazu albo formularza
    mcid: "int | None" = None
    spoken: "tuple[tuple, ...]" = ()                        # oznaczenia z tekstem zastępczym: (strumień, start, koniec, to samo bez tekstu)
    name: str = ""                                          # zasób: obraz, formularz, cieniowanie
    xref: int = 0
    text: "TextState | None" = None
    string: str = ""
    glyphs: "list | None" = None
    paint: str = ""                                         # operator rysujący ścieżkę
    clips: bool = False                                     # ścieżka jest też przycięciem dla następnych obiektów
    width: float = 1.0                                      # grubość linii w układzie obiektu
    alpha: float = 1.0                                      # krycie (samej linii, jeżeli obiekt jest samą linią)
    clip: Box = EVERYTHING                                  # co z obiektu widać (ramka przycięcia)
    cut: bool = False                                       # to przycięcie coś z niego zabiera
    within: "tuple[int, ...]" = ()                          # przycięcia, w których leży (PageDom.clips)
    held: bool = False                                      # rysuje się w masce albo w przycięciu innym niż prostokąt
    grouped: bool = False                                   # formularz jest grupą przezroczystości
    res: tuple = ()                                         # zasoby, z których bierze nazwy
    scope: "Scope | None" = None
    children: "list[int]" = field(default_factory=list)     # obiekty formularza


@dataclass(slots=True)
class PageDom:
    nodes: "list[Node]"
    streams: "dict[tuple[int, ...], bytes]"                 # treść strony () i formularzy
    forms: "dict[tuple[int, ...], tuple[str, int]]"         # ścieżka → (nazwa zasobu, xref)
    identity: str                                           # odcisk strony (resources.identity)
    stats: dict
    clips: "list[Clip]" = field(default_factory=list)

    def hit(self, x: float, y: float, margin: float = 1.0) -> "Node | None":
        """Najwyżej położony obiekt pod punktem (układ strony PDF)."""
        return next((n for n in reversed(self.nodes) if n.kind != GROUP and n.bbox.grown(margin).contains(x, y)), None)

    def text(self) -> str:
        return "\n".join(n.string for n in self.nodes if n.kind == TEXT)
