"""Zmiany obiektów strony → najmniejsza możliwa podmiana bajtów treści (Delta). Wszystko, czego zmiana nie dotyczy, zostaje
co do bajtu: kolory CMYK i dodatkowe, czcionki, wzory, oznaczenia dostępności."""
from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass
from typing import NamedTuple

from . import lexer
from .delta import Delta, Edit
from .dom import GROUP, IDENTITY, PATH, TEXT, Clip, Matrix, NativeColor, Node, PageDom, apply, inverse, mul
from .overlay import Res


# operatory stanu, które mogą stać między rysowaniem ścieżki a jej malowaniem (niezgodnie z normą) i dotyczą też tego, co dalej
_STATE = frozenset(("w", "J", "j", "M", "d", "ri", "i", "gs", "g", "rg", "k", "G", "RG", "K", "cs", "CS", "sc", "scn", "SC", "SCN",
                    "Tc", "Tw", "Tz", "TL", "Tf", "Tr", "Ts"))
_PATH_OPS = frozenset(("m", "l", "c", "v", "y", "h", "re", "W", "W*", "S", "s", "f", "F", "f*", "B", "B*", "b", "b*", "n"))


class CannotEdit(ValueError):
    """Tego obiektu nie da się tak zmienić (np. napis o rozmiarze zero)."""


class Seg(NamedTuple):
    """Kawałek wpisu w innym miejscu i w wyglądzie innego napisu (tego samego strumienia)."""
    node: Node                                              # czyj wygląd
    matrix: Matrix                                          # układ tekstu → strona PDF
    items: tuple                                            # jak w set_text
    fill: "NativeColor | None" = None                       # None – bez znaczenia
    stroke: "NativeColor | None" = None


class Rise(NamedTuple):
    """Od tego miejsca znaki o tyle (em) wyżej niż reszta napisu."""
    em: float


@dataclass
class _Change:
    delete: bool = False
    matrix: "Matrix | None" = None
    fill: "NativeColor | None" = None                       # bez kodu = bez wypełnienia
    stroke: "NativeColor | None" = None                     # bez kodu = bez linii
    width: "float | None" = None                            # grubość linii w układzie obiektu
    alpha: "float | None" = None
    crop: "tuple | None" = None                             # wielokąt w układzie strony PDF: tyle z obiektu zostaje
    shape: "tuple | None" = None                            # nowa ścieżka (układ obiektu): ((operator, liczby), …)
    image: "tuple[str, Matrix] | None" = None               # nowy obraz: (zasób, kwadrat jednostkowy → strona PDF)
    text: "tuple | None" = None                             # nowy napis: kody (bytes), odstępy TJ (float), czcionki (str, "" – własna)

    @property
    def styled(self) -> bool:
        return any(v is not None for v in (self.width, self.alpha, self.crop, self.shape, self.image)) \
            or any(c is not None and not c.code for c in (self.fill, self.stroke))


def number(v: float) -> bytes:
    if not math.isfinite(v) or abs(v) > 1e12:
        raise CannotEdit("liczba")
    s = f"{v:.9f}".rstrip("0").rstrip(".")
    return b"0" if s in ("-0", "") else s.encode("ascii")


def numbers(*v: float) -> bytes:
    return b" ".join(map(number, v))


def local(ctm: Matrix, moved: Matrix) -> Matrix:
    """Przekształcenie strony zapisane w układzie obiektu (do operatora cm)."""
    inv = inverse(ctm)
    if inv is None:
        raise CannotEdit("macierz")
    return mul(mul(ctm, moved), inv)


class PatchSet:
    """Zbiera zmiany jednej strony. Macierze przekształceń są w układzie strony PDF."""

    def __init__(self, dom: PageDom) -> None:
        self.dom = dom
        self.changes: "dict[int, _Change]" = {}
        self.resources: "dict[str, Res]" = {}
        self.loose: "dict[int, Clip]" = {}                  # przycięcia do usunięcia
        self.groups: "list[tuple[int, ...]]" = []           # formularze, których krycie ma dotyczyć całości

    def _change(self, node: Node) -> _Change:
        return self.changes.setdefault(node.id, _Change())

    def delete(self, node: Node) -> None:
        self._change(node).delete = True

    def transform(self, node: Node, matrix: Matrix) -> None:
        c = self._change(node)
        c.matrix = mul(c.matrix, matrix) if c.matrix else matrix

    def recolor(self, node: Node, color: NativeColor, stroke: bool = False) -> None:
        c = self._change(node)
        if stroke:
            c.stroke = color
        else:
            c.fill = color

    def width(self, node: Node, width: float) -> None:
        self._change(node).width = width

    def alpha(self, node: Node, alpha: float) -> None:
        self._change(node).alpha = alpha

    def crop(self, node: Node, polygon) -> None:
        """Z obiektu zostaje tylko to, co w wielokącie (przed przekształceniem)."""
        self._change(node).crop = tuple(polygon)

    def reshape(self, node: Node, shape) -> None:
        if node.kind != PATH:
            raise CannotEdit("rodzaj")
        self._change(node).shape = tuple(shape)

    def set_text(self, node: Node, items) -> None:
        """Nowy napis: kody, odstępy, nazwy czcionek (dodanych przez add() albo takich, które zna już ta treść), kolory i wysokości.
        To, co za nim, zostaje na miejscu; kolor i wysokość przywraca ten, kto je zmienił. Albo same kawałki (Seg)."""
        if node.kind != TEXT:
            raise CannotEdit("rodzaj")
        self._change(node).text = tuple(items)

    def unclip(self, clip: Clip) -> None:
        """Bez tego przycięcia: dłuższy albo przesunięty wpis nie może zniknąć za ramką, którą miał dawny."""
        if not clip.fixed:
            self.loose[clip.id] = clip

    def add(self, res: Res) -> None:
        self.resources[res.name] = res

    def replace_image(self, node: Node, res: Res, matrix: Matrix) -> None:
        """Inny obraz w tym samym miejscu kolejności; matrix – pole nowego obrazu (kwadrat jednostkowy) → strona PDF."""
        self.resources[res.name] = res
        self._change(node).image = (res.name, matrix)

    # ---- zamiana na bajty -------------------------------------------------------------------

    def delta(self) -> Delta:
        edits: list[Edit] = []
        paths: set = {()}
        self.groups = []
        gone = {n.anchor.path + (n.anchor.start,) for n in map(self.dom.nodes.__getitem__, self.changes)
                if n.kind == GROUP and self.changes[n.id].delete}
        for i, change in sorted(self.changes.items()):
            node = self.dom.nodes[i]
            path = node.anchor.path
            if gone and any(path[:k] in gone for k in range(1, len(path) + 1)):
                continue
            edits += self._edits(node, change)
            inside = path + (node.anchor.start,)
            if node.kind == GROUP and not change.delete and change.alpha is not None and not node.grouped and inside in self.dom.streams:
                self.groups.append(inside)
                path = inside
            paths.update(path[:k] for k in range(len(path) + 1))
        for c in self.loose.values():
            raw = self.dom.streams[c.path][c.start:c.end]
            edits += [Edit(c.path, c.start + op.start, c.start + op.end, b" ") for op in lexer.operators(raw) if op.name in _CLIPPING]
            paths.update(c.path[:k] for k in range(len(c.path) + 1))
        digests = tuple((p, hashlib.sha256(self.dom.streams[p]).hexdigest()) for p in sorted(paths))
        return Delta(self.dom.identity, digests, tuple(dict.fromkeys(edits)),
                     any(c.delete or c.image or c.text is not None for c in self.changes.values()),
                     tuple(self.resources.values()), tuple(self.groups))

    def _edits(self, node: Node, change: _Change) -> "list[Edit]":
        path, start, end = node.anchor
        raw = self.dom.streams[path][start:end]
        if node.kind == TEXT:
            return self._text_edits(node, change, raw)
        silent = [Edit(*s) for s in node.spoken] if change.delete else []
        state = b""
        if node.kind == PATH:
            state, raw = _split(raw)
        if change.delete:
            code = without_paint(raw) if node.clips else b""
            return [*silent, Edit(path, start, end, b" " + state + b" " + code + b" ")]
        m = change.matrix if change.matrix != IDENTITY else None
        out = []
        fill, stroke = paints(node.paint)
        # kolor, do którego nie da się wrócić (ustawiła go strona, w której leży formularz), też zamykamy w q … Q
        unknown = any(new is not None and not old.code for new, old in ((change.fill, node.fill), (change.stroke, node.stroke)))
        if change.styled or unknown or node.kind == PATH and (change.fill is not None and not fill
                                                              or change.stroke is not None and not stroke):
            if m and node.scope is not None:
                out.append(Edit(path, node.scope.at, node.scope.at, b" " + numbers(*local(node.scope.ctm, m)) + b" cm "))
                m = None
            if node.kind != PATH and change.image is None:  # sam operator zostaje: w formularzu też może się coś zmieniać
                return out + [Edit(path, start, start, b" " + self._opened(node, change, m) + b" "), Edit(path, end, end, b" Q ")]
            return out + [Edit(path, start, end, b" ".join((b"", state, self._restyled(node, change, raw, m), b"")))]
        before, after = self._colors(node, change)
        if m and node.scope is not None:                   # razem z przycięciem obiektu
            out.append(Edit(path, node.scope.at, node.scope.at, b" " + numbers(*local(node.scope.ctm, m)) + b" cm "))
            m = None
        if not m and not before:
            return out
        shift, back = (b"q " + numbers(*local(node.ctm, m)) + b" cm", b"Q") if m else (b"", b"")
        if state or m and node.clips:                      # stan ze środka ścieżki idzie przed nią – i tak dotyczy malowania
            shape = [shift, _without_clip(raw), back, after, without_paint(raw)] if m and node.clips else [shift, raw, back, after]
            return out + [Edit(path, start, end, b" ".join((b"", state, before, *shape, b"")))]
        return out + [Edit(path, start, start, b" ".join((b"", before, shift, b""))),
                      Edit(path, end, end, b" ".join((b"", back, after, b"")))]

    def _text_edits(self, node: Node, change: _Change, raw: bytes) -> "list[Edit]":
        path, start, end = node.anchor
        text = change.text if change.text is None or any(isinstance(x, (bytes, Seg)) for x in change.text) else ()
        deleted = change.delete or text == ()
        if node.text.render >= 4 and (deleted or change.matrix or text is not None):
            raise CannotEdit("przycięcie tekstem")          # napis jest też przycięciem dla reszty strony
        out = [Edit(*s) for s in node.spoken] if deleted or text is not None else []
        if deleted:
            return [*out, Edit(path, start, end, b" " + self.deleted_text(node, raw) + b" ")]
        before, after = self._colors(node, change)
        if change.alpha is not None:
            new, old = alpha_state(change.alpha), alpha_state(*node.text.alphas)
            self.add(new)
            self.add(old)
            before, after = (code + b" /" + res.name.encode("ascii") + b" gs" for code, res in ((before, new), (after, old)))
        m = change.matrix if change.matrix != IDENTITY else None
        if m and node.scope is not None:                    # razem z przycięciem napisu
            out.append(Edit(path, node.scope.at, node.scope.at, b" " + numbers(*local(node.scope.ctm, m)) + b" cm "))
            m = None
        if m or text is not None:
            return [*out, Edit(path, start, end, b" ".join((b"", before, self._placed_text(node, raw, m, text, change), after, b"")))]
        if not before:
            return out
        return [*out, Edit(path, start, start, b" " + before + b" "), Edit(path, end, end, b" " + after + b" ")]

    def _opened(self, node: Node, change: _Change, m: "Matrix | None") -> bytes:
        """Początek obiektu z nowym wyglądem, zamkniętego w q … Q."""
        code = [b"q"]
        if m:
            code.append(numbers(*local(node.ctm, m)) + b" cm")
        if change.crop is not None:
            inv = self._inverse(node)
            (x, y), *rest = [apply(inv, *p) for p in change.crop]
            code.append(numbers(x, y) + b" m " + b" ".join(numbers(*p) + b" l" for p in rest) + b" h W n")
        if change.alpha is not None:
            res = alpha_state(change.alpha)
            self.resources[res.name] = res
            code.append(b"/" + res.name.encode("ascii") + b" gs")
        code += [c.code for c in (change.fill, change.stroke) if c is not None and c.code]
        return b" ".join(code)

    @staticmethod
    def _inverse(node: Node) -> Matrix:
        inv = inverse(node.ctm)
        if inv is None:
            raise CannotEdit("macierz")
        return inv

    def _restyled(self, node: Node, change: _Change, raw: bytes, m: "Matrix | None") -> bytes:
        """Obiekt z nowym wyglądem zamknięty w q … Q – stan graficzny dla reszty strony zostaje taki, jaki był."""
        code = [self._opened(node, change, m)]
        if node.kind != PATH:
            name, place = change.image
            return b" ".join((*code, numbers(*mul(place, self._inverse(node))) + b" cm", b"/" + name.encode("ascii") + b" Do", b"Q"))
        if change.width is not None:
            code.append(number(max(change.width, 0.0)) + b" w")
        ops = list(lexer.operators(raw))
        build = raw[:ops[-1].start] if change.shape is None else path_code(change.shape)
        paint = _painted(ops[-1].name, change).encode("ascii")
        if not node.clips:
            return b" ".join((*code, build, paint, b"Q"))
        return b" ".join((*code, _without_clip(build), paint, b"Q", without_paint(raw)))

    @staticmethod
    def _colors(node: Node, change: _Change) -> "tuple[bytes, bytes]":
        before, after = [], []
        for new, old in ((change.fill, node.fill), (change.stroke, node.stroke)):
            if new is not None:
                if not old.code:
                    raise CannotEdit("kolor")
                before.append(new.code)
                after.append(old.code)
        return b" ".join(before), b" ".join(after)

    @staticmethod
    def deleted_text(node: Node, raw: bytes) -> bytes:
        """To, co zostaje po napisie: samo przesunięcie następnych."""
        t = node.text
        if t.font is None:
            raise CannotEdit("czcionka")
        unit = t.size * (1.0 if t.font is not None and t.font.wmode else t.th)
        if t.advance and abs(unit) < 1e-9:                 # niewidoczny napis, którego przesunięcia nie da się zapisać
            return b"3 Tr " + raw + b" " + number(t.render) + b" Tr"
        code = [numbers(t.tw) + b" Tw " + numbers(t.tc) + b" Tc"] if t.op == '"' else []
        if t.op in ("'", '"'):
            code.append(b"T*")
        if t.advance:
            code.append(b"[" + number(-t.advance / unit * 1000.0) + b"] TJ")
        return b" ".join(code)

    @staticmethod
    def _placed_text(node: Node, raw: bytes, m: "Matrix | None", text: "tuple | None", change: _Change) -> bytes:
        """Napis w nowym miejscu albo z nową treścią; to, co za nim, zostaje tam, gdzie było."""
        t = node.text
        if t.font is None:
            raise CannotEdit("czcionka")
        unit = t.size * (1.0 if t.font.wmode else t.th)
        if abs(unit) < 1e-9:
            raise CannotEdit("rozmiar")
        if text and isinstance(text[0], Seg):
            show = _segments(node, text, m, change)
        elif text is not None:
            show = _typed(node, text)
        elif t.op in ("'", '"'):
            show = lexer.literal(next(lexer.operators(raw)).args[-1]) + b" Tj"
        else:
            show = raw
        code = [numbers(t.tw) + b" Tw " + numbers(t.tc) + b" Tc"] if t.op == '"' else []
        code += [numbers(*(mul(t.tm, local(node.ctm, m)) if m else t.tm)) + b" Tm", show, numbers(*t.tlm) + b" Tm"]
        if t.offset:
            code.append(b"[" + number(-t.offset / unit * 1000.0) + b"] TJ")
        return b" ".join(code)


def _typed(node: Node, items: tuple) -> bytes:
    """Nowy napis: tablice TJ, między nimi zmiany czcionki, koloru i wysokości."""
    t = node.text
    out, part = [], []

    def flush() -> None:
        if part:
            out.append(b"[" + b"".join(part) + b"] TJ")
            part.clear()

    cur = ""
    for x in (*items, ""):                                  # na koniec z powrotem własna czcionka
        if isinstance(x, bytes):
            part.append(lexer.literal(x))
        elif isinstance(x, NativeColor):
            if not x.code:
                raise CannotEdit("kolor")
            flush()
            out.append(x.code)
        elif isinstance(x, Rise):
            flush()
            out.append(number(t.rise + x.em * t.size) + b" Ts")
        elif not isinstance(x, str):
            part.append(b" " + number(x) + b" ")
        elif x != cur:
            if not t.font_name:                             # czcionka z ExtGState: nie ma nazwy, którą dałoby się do niej wrócić
                raise CannotEdit("czcionka")
            flush()
            out.append(lexer.named(x or t.font_name) + b" " + number(t.size) + b" Tf")
            cur = x
    flush()
    return b" ".join(out)


def _segments(anchor: Node, segs: "tuple[Seg, ...]", m: "Matrix | None", change: _Change) -> bytes:
    """Kawałki, każdy w swoim miejscu; na koniec stan tekstu i kolory takie, jak przed nimi."""
    inv = inverse(anchor.ctm)
    if inv is None:
        raise CannotEdit("macierz")
    out: "list[bytes]" = []
    own = anchor.text
    cur, paint = own, [change.fill or anchor.fill, change.stroke or anchor.stroke]
    first = list(paint)
    line = anchor.width

    def width(n: Node) -> None:
        """Grubość obrysu liter (pogrubienie obrysem) taka, jak w napisie, z którego jest kawałek."""
        nonlocal line
        new = n.width * math.sqrt(abs(_det(n.ctm)) / max(abs(_det(anchor.ctm)), 1e-12))
        if n.text.render % 4 in (1, 2) and abs(new - line) > 1e-6:
            out.append(number(new) + b" w")
            line = new

    def look(t) -> None:
        nonlocal cur
        if (t.font_name, t.size) != (cur.font_name, cur.size):
            if not t.font_name or not own.font_name:
                raise CannotEdit("czcionka")
            out.append(lexer.named(t.font_name) + b" " + number(t.size) + b" Tf")
        for new, old, op in ((t.tc, cur.tc, b"Tc"), (t.tw, cur.tw, b"Tw"), (t.th * 100.0, cur.th * 100.0, b"Tz"),
                             (t.rise, cur.rise, b"Ts"), (t.render, cur.render, b"Tr")):
            if new != old:
                out.append(number(new) + b" " + op)
        cur = t

    def color(k: int, new: "NativeColor | None") -> None:
        if new is not None and new.code != paint[k].code:
            if not new.code or not first[k].code:
                raise CannotEdit("kolor")
            out.append(new.code)
            paint[k] = new

    for s in segs:
        look(s.node.text)
        width(s.node)
        color(0, s.fill)
        color(1, s.stroke)
        out.append(numbers(*mul(mul(s.matrix, m) if m else s.matrix, inv)) + b" Tm")
        out.append(_typed(s.node, s.items))
    look(own)
    if line != anchor.width:
        out.append(number(anchor.width) + b" w")
    color(0, first[0])
    color(1, first[1])
    return b" ".join(out)


def _det(m: Matrix) -> float:
    return m[0] * m[3] - m[1] * m[2]


def without_paint(raw: bytes) -> bytes:
    """Ścieżka będąca przycięciem zostaje, ale niczego nie rysuje."""
    ops = list(lexer.operators(raw))
    return raw[:ops[-1].start] + b" n"


def alpha_state(fill: float, stroke: "float | None" = None) -> Res:
    a, b = (number(min(max(v, 0.0), 1.0)).decode("ascii") for v in (fill, fill if stroke is None else stroke))
    return Res.make("ExtGState", ((f"<</Type/ExtGState/ca {a}/CA {b}>>", None),))


def path_code(shape) -> bytes:
    return b" ".join(b" ".join((numbers(*v), op.encode("ascii"))) if v else op.encode("ascii") for op, v in shape)


_CLIPPING = ("m", "l", "c", "v", "y", "h", "re", "W", "W*", "n")
_FILLS = {"f": "f", "F": "f", "f*": "f*", "B": "f", "B*": "f*", "b": "f", "b*": "f*"}


def paints(op: str) -> "tuple[str, bool]":
    """Operator rysowania ścieżki → (operator samego wypełnienia albo "", czy jest linia)."""
    return _FILLS.get(op, ""), op in ("S", "s", "B", "B*", "b", "b*")


def _painted(op: str, change: _Change) -> str:
    fill, stroke = paints(op)
    if change.fill is not None:
        fill = (fill or "f") if change.fill.code else ""
    if change.stroke is not None:
        stroke = bool(change.stroke.code)
    close = op in ("s", "b", "b*")
    if fill and stroke:
        return {"f": "b" if close else "B", "f*": "b*" if close else "B*"}[fill]
    return fill or (("s" if close else "S") if stroke else "n")


def parse_path(raw: bytes) -> "tuple[tuple[str, tuple[float, ...]], ...]":
    """Bajty ścieżki → operatory m l c h (układ obiektu)."""
    out: list = []
    cur = start = (0.0, 0.0)
    for op in lexer.operators(raw):
        v = tuple(float(a) for a in op.args[-6:] if isinstance(a, (int, float)) and not isinstance(a, bool))
        if op.name == "re" and len(v) >= 4:
            x, y, w, h = v[-4:]
            out += [("m", (x, y)), ("l", (x + w, y)), ("l", (x + w, y + h)), ("l", (x, y + h)), ("h", ())]
            cur = start = (x, y)
        elif op.name in ("m", "l") and len(v) >= 2:
            cur = v[-2:]
            if op.name == "m":
                start = cur
            out.append((op.name, cur))
        elif op.name in ("c", "v", "y") and len(v) >= (6 if op.name == "c" else 4):
            p = v[-6:] if op.name == "c" else cur + v[-4:] if op.name == "v" else v[-4:] + v[-2:]
            cur = p[-2:]
            out.append(("c", p))
        elif op.name == "h":
            out.append(("h", ()))
            cur = start
    return tuple(out)


def _split(raw: bytes) -> "tuple[bytes, bytes]":
    """(operatory stanu ze środka ścieżki, sama ścieżka)"""
    ops = list(lexer.operators(raw))
    state = [op for op in ops if op.name not in _PATH_OPS]
    if not state:
        return b"", raw
    if any(op.name not in _STATE for op in state):
        raise CannotEdit("ścieżka")
    return b" ".join(raw[op.start:op.end] for op in state), lexer.patched(raw, [(op.start, op.end, b" ") for op in state])


def _without_clip(raw: bytes) -> bytes:
    return lexer.patched(raw, [(op.start, op.end, b" ") for op in lexer.operators(raw) if op.name in ("W", "W*")])
