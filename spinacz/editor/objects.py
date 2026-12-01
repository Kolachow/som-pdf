"""Obiekty dopisywane do strony i zmieniane obiekty samej strony (PART). Położenie: układ strony na ekranie (punkty, od lewego górnego rogu, y w dół, po obrocie
zapisanym w pliku). Obiekty są niezmienne – każda zmiana to nowy obiekt, więc cofanie to zwykłe listy."""
from __future__ import annotations

import itertools
import json
import math
from dataclasses import dataclass, field, fields, replace
from typing import NamedTuple

from ..edit.dom import Matrix, apply, inverse, mul

TEXT, IMAGE, RECT, ELLIPSE, LINE, ARROW, INK = "text", "image", "rect", "ellipse", "line", "arrow", "ink"
KINDS = (TEXT, IMAGE, RECT, ELLIPSE, LINE, ARROW, INK)
PART = "part"                                               # obiekt oryginalnej treści strony
UNKNOWN = "?"                                               # kolor, którego nie da się pokazać (np. wzór)
WHOLE = (0.0, 0.0, 1.0, 1.0)
LINES = (LINE, ARROW)                                       # od (x, y) do (x + w, y + h); w i h mogą być ujemne
WATERMARK, SIGNATURE = "watermark", "signature"
ALIGN = ("left", "center", "right", "justify")
DASHES = {"": (), "dash": (4.0, 2.5), "dot": (0.01, 2.0)}   # w grubościach linii
MIN_SIZE = 2.0

_ids = itertools.count(1)


class Part(NamedTuple):
    """Obiekt oryginalnej treści: skąd jest i co się w nim zmienia (poza położeniem, kolorami, grubością i kryciem – te
    są w Obj, a w was takie, jakie były)."""
    node: int                                               # numer w PageDom
    kind: str                                               # rodzaj z edit.dom
    full: "tuple[float, float, float, float, float]"        # miejsce przed zmianami: x, y, w, h, kąt
    was: "tuple[str, str, float, float]" = ("", "", 0.0, 1.0)    # wypełnienie, linia, grubość, krycie
    paints: "tuple[bool, bool]" = (False, False)            # czy może mieć wypełnienie i linię
    crop: "tuple[float, float, float, float]" = WHOLE       # co z niego zostaje (ułamki boków)
    removed: bool = False
    image: str = ""                                         # zasób, który go zastępuje
    nodes: tuple = ()                                       # nowa ścieżka: ((operator, liczby), …) w układzie obiektu
    text: "str | None" = None                               # nowy wpis wiersza
    inks: tuple = ()                                        # kolory kawałków wpisu: ((ile znaków, kolor albo "" – jak cały), …)
    para: "tuple[int, ...]" = ()                            # akapit: pierwsze napisy jego wierszy (node to pierwszy z nich)
    into: "int | None" = None                               # wiersz jest częścią akapitu, który zaczyna ten napis
    wide: float = 0.0                                       # nowa szerokość akapitu (strona PDF); 0 – taka, jaka była


@dataclass(frozen=True)
class Obj:
    kind: str
    x: float
    y: float
    w: float
    h: float
    id: int = field(default_factory=lambda: next(_ids))
    angle: float = 0.0                  # stopnie, zgodnie z ruchem wskazówek, wokół środka
    opacity: float = 1.0
    under: bool = False                 # pod treścią strony
    role: str = ""                      # WATERMARK albo SIGNATURE
    # tekst
    text: str = ""
    font: str = ""
    size: float = 14.0
    bold: bool = False
    italic: bool = False
    underline: bool = False
    align: str = "left"
    spacing: float = 1.0                # odstęp wierszy względem zwykłego
    wrap: bool = False                  # szerokość stała (tekst się zawija) albo według treści
    color: str = "#000000"
    inks: "tuple[tuple[int, str], ...]" = ()                # kawałki w innym kolorze: (ile znaków, kolor albo "" – jak cały)
    # figury
    stroke: str = "#1F4E9E"             # "" = bez linii
    width: float = 1.5
    dash: str = ""
    fill: str = ""                      # "" = bez wypełnienia
    points: "tuple[tuple[tuple[float, float], ...], ...]" = ()   # kreski rysunku jako ułamki boków
    # obraz
    image: str = ""                     # nazwa zasobu (edit.overlay.Res)
    part: "Part | None" = None

    @property
    def center(self) -> "tuple[float, float]":
        return self.x + self.w / 2, self.y + self.h / 2

    def matrix(self) -> Matrix:
        """Układ obiektu (od lewego górnego rogu pola) → układ strony."""
        if self.kind in LINES or not self.angle:            # także PART
            return (1.0, 0.0, 0.0, 1.0, self.x, self.y)
        return mul(mul((1.0, 0.0, 0.0, 1.0, -self.w / 2, -self.h / 2), rotation(self.angle)),
                   (1.0, 0.0, 0.0, 1.0, *self.center))

    def corners(self) -> "list[tuple[float, float]]":
        if self.kind in LINES:
            return [(self.x, self.y), (self.x + self.w, self.y + self.h)]
        m = self.matrix()
        return [apply(m, *p) for p in ((0, 0), (self.w, 0), (self.w, self.h), (0, self.h))]

    def bounds(self) -> "tuple[float, float, float, float]":
        xs, ys = zip(*self.corners())
        return min(xs), min(ys), max(xs), max(ys)

    def hit(self, x: float, y: float, margin: float) -> bool:
        if self.kind in LINES:
            return _distance(x, y, *self.corners()) <= margin + self.width / 2
        m = inverse(self.matrix())
        if m is None:
            return False
        lx, ly = apply(m, x, y)
        if not (-margin <= lx <= self.w + margin and -margin <= ly <= self.h + margin):
            return False
        if self.kind == INK:
            reach = margin + self.width / 2
            return any(_distance(lx, ly, a, b) <= reach for a, b in self.segments())
        if self.kind == RECT and not self.fill:             # pusta ramka: klika się w linię, nie w środek
            d = margin + self.width / 2
            return not (d < lx < self.w - d and d < ly < self.h - d)
        if self.kind == ELLIPSE:
            rx, ry = self.w / 2 + margin, self.h / 2 + margin
            dx, dy = lx - self.w / 2, ly - self.h / 2
            if (dx / rx) ** 2 + (dy / ry) ** 2 > 1:
                return False
            rx, ry = self.w / 2 - margin - self.width, self.h / 2 - margin - self.width
            return bool(self.fill) or rx <= 0 or ry <= 0 or (dx / rx) ** 2 + (dy / ry) ** 2 >= 1
        return True

    def segments(self):
        for s in self.points:
            p = [(a * self.w, b * self.h) for a, b in s]
            yield from zip(p, p[1:] or p)

    def moved(self, dx: float, dy: float) -> "Obj":
        return replace(self, x=self.x + dx, y=self.y + dy)


def new_id() -> int:
    return next(_ids)


def inks(parts) -> "tuple[tuple[int, str], ...]":
    """Kolory kolejnych kawałków – bez pustych, z równymi sąsiadami razem; () – cały w jednym kolorze."""
    out: "list[tuple[int, str]]" = []
    for n, c in parts:
        if n <= 0:
            continue
        if out and out[-1][1] == c:
            n += out.pop()[0]
        out.append((n, c))
    if out and not out[-1][1]:
        out.pop()
    return tuple(out)


def ink_of(colors, i: int) -> str:
    """Kolor znaku numer i ("" – taki jak całości)."""
    for n, c in colors:
        if i < n:
            return c
        i -= n
    return ""


def rotation(angle: float) -> Matrix:
    a = math.radians(angle)
    return (math.cos(a), math.sin(a), -math.sin(a), math.cos(a), 0.0, 0.0)


def placed(x: float, y: float, w: float, h: float, angle: float) -> Matrix:
    """Układ pola (od jego lewego górnego rogu) → układ strony."""
    return mul(mul((1.0, 0.0, 0.0, 1.0, -w / 2, -h / 2), rotation(angle)), (1.0, 0.0, 0.0, 1.0, x + w / 2, y + h / 2))


def part_matrix(o: Obj) -> Matrix:
    """Przekształcenie obiektu treści względem miejsca, w którym był (układ strony na ekranie)."""
    x, y, w, h, angle = o.part.full
    left, top, right, bottom = o.part.crop
    if (o.x, o.y, o.w, o.h, o.angle) == (x + left * w, y + top * h, (right - left) * w, (bottom - top) * h, angle) and not angle:
        return (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
    sx, sy = o.w / ((right - left) * w), o.h / ((bottom - top) * h)
    m = mul(mul(inverse(placed(x, y, w, h, angle)), (sx, 0.0, 0.0, sy, -left * w * sx, -top * h * sy)), placed(o.x, o.y, o.w, o.h, o.angle))
    return m if any(abs(a - b) > 1e-7 for a, b in zip(m, (1, 0, 0, 1))) or max(abs(m[4]), abs(m[5])) > 1e-5 else (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)


def part_scale(o: Obj) -> float:
    m = part_matrix(o)
    return math.sqrt(abs(m[0] * m[3] - m[1] * m[2]))


def cropped(o: Obj, crop) -> Obj:
    """Inne przycięcie tego samego obiektu treści – to, co widać w obu, zostaje na miejscu."""
    left, top, right, bottom = o.part.crop
    bw, bh = o.w / (right - left), o.h / (bottom - top)     # całość w obecnej skali
    m = o.matrix()
    cx, cy = apply(m, ((crop[0] + crop[2]) / 2 - left) * bw, ((crop[1] + crop[3]) / 2 - top) * bh)
    w, h = (crop[2] - crop[0]) * bw, (crop[3] - crop[1]) * bh
    return replace(o, x=cx - w / 2, y=cy - h / 2, w=w, h=h, part=o.part._replace(crop=tuple(crop)))


def anchored(old: Obj, new: Obj, at: "tuple[float, float]", to: "tuple[float, float]") -> Obj:
    """Nowy obiekt tak przesunięty, żeby jego punkt to leżał tam, gdzie punkt at starego (ułamki boków)."""
    ax, ay = apply(old.matrix(), at[0] * old.w, at[1] * old.h)
    bx, by = apply(new.matrix(), to[0] * new.w, to[1] * new.h)
    return new.moved(ax - bx, ay - by)


def _distance(x: float, y: float, a, b) -> float:
    (x0, y0), (x1, y1) = a, b
    dx, dy = x1 - x0, y1 - y0
    d = dx * dx + dy * dy
    t = max(0.0, min(1.0, ((x - x0) * dx + (y - y0) * dy) / d)) if d else 0.0
    return math.hypot(x - x0 - t * dx, y - y0 - t * dy)


def ink(strokes, **style) -> Obj:
    """Rysunek z kresek w układzie strony."""
    xs = [p[0] for s in strokes for p in s]
    ys = [p[1] for s in strokes for p in s]
    x, y = min(xs), min(ys)
    w, h = max(max(xs) - x, MIN_SIZE), max(max(ys) - y, MIN_SIZE)
    return Obj(INK, x, y, w, h, points=tuple(tuple((round((a - x) / w, 5), round((b - y) / h, 5)) for a, b in s)
                                             for s in strokes), **style)


# ---- zapis --------------------------------------------------------------------------------------

_FIELDS = {f.name: f for f in fields(Obj) if f.name not in ("id", "part")}


def to_json(o: Obj, matrix: Matrix) -> str:
    """Opis obiektu; matrix (układ strony na ekranie → PDF) pozwala go odnaleźć także po obróceniu strony."""
    out = {}
    for name, f in _FIELDS.items():
        v = getattr(o, name)
        if f.default is None or v != f.default:
            out[name] = round(v, 4) if isinstance(v, float) else v
    return json.dumps({"m": [round(v, 6) for v in matrix], "o": out}, ensure_ascii=True, separators=(",", ":"))


def from_json(data: str, matrix: Matrix) -> "Obj | None":
    """Dane z pliku są cudze: wszystko inne niż oczekiwane pomijamy."""
    try:
        d = json.loads(data)
        src, old = d["o"], tuple(float(v) for v in d["m"])
        if src["kind"] not in KINDS or len(old) != 6 or not all(math.isfinite(v) and abs(v) < 1e6 for v in old):
            return None
        kw: dict = {}
        for name, v in src.items():
            f = _FIELDS.get(name)
            if f is None:
                continue
            if name == "inks":
                kw[name] = inks((int(n), _color(str(c))) for n, c in v)
                continue
            sample = f.default if isinstance(f.default, (bool, str, float, tuple)) else 0.0 if name in "xywh" else ""
            if isinstance(sample, bool):
                kw[name] = bool(v)
            elif isinstance(sample, float):
                v = float(v)
                if not math.isfinite(v) or abs(v) > 1e6:
                    return None
                kw[name] = v
            elif isinstance(sample, tuple):
                kw[name] = tuple(tuple((float(a), float(b)) for a, b in s) for s in v if s)
                if not all(math.isfinite(c) and abs(c) < 1e6 for s in kw[name] for p in s for c in p):
                    return None
            else:
                kw[name] = str(v)
        o = Obj(**kw)
    except (KeyError, TypeError, ValueError, OverflowError, RecursionError, AttributeError):
        return None
    if o.kind not in LINES and (o.w <= 0 or o.h <= 0):
        return None
    o = replace(o, opacity=min(1.0, max(0.0, o.opacity)), width=min(1000.0, max(0.0, o.width)),
                size=min(2000.0, max(1.0, o.size)), spacing=min(5.0, max(0.5, o.spacing)),
                align=o.align if o.align in ALIGN else "left", dash=o.dash if o.dash in DASHES else "",
                color=_color(o.color) or "#000000", stroke=_color(o.stroke), fill=_color(o.fill))
    back = inverse(matrix)
    return _placed(o, mul(old, back)) if back is not None else None


def _color(c: str) -> str:
    return c if len(c) == 7 and c[0] == "#" and all(x in "0123456789abcdefABCDEF" for x in c[1:]) else ""


def _placed(o: Obj, m: Matrix) -> Obj:
    """Obiekt po przeniesieniu strony (obrót o wielokrotność 90° i przesunięcie)."""
    if o.kind in LINES:
        (x0, y0), (x1, y1) = (apply(m, *p) for p in o.corners())
        return replace(o, x=x0, y=y0, w=x1 - x0, h=y1 - y0)
    cx, cy = apply(m, *o.center)
    turn = math.degrees(math.atan2(m[1], m[0]))
    return replace(o, x=cx - o.w / 2, y=cy - o.h / 2, angle=normalized(o.angle + turn))


def normalized(angle: float) -> float:
    a = round((angle + 180.0) % 360.0 - 180.0, 4)
    return 180.0 if a == -180.0 else a + 0.0
