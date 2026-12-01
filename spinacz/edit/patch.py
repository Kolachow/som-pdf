"""Zmiany obiektów strony → najmniejsza możliwa podmiana bajtów treści (Delta). Wszystko, czego zmiana nie dotyczy, zostaje
co do bajtu: kolory CMYK i dodatkowe, czcionki, wzory, oznaczenia dostępności."""
from __future__ import annotations

import hashlib
from dataclasses import dataclass

from . import lexer
from .delta import Delta, Edit
from .dom import GROUP, IDENTITY, PATH, TEXT, Matrix, NativeColor, Node, PageDom, inverse, mul


class CannotEdit(ValueError):
    """Tego obiektu nie da się tak zmienić (np. napis o rozmiarze zero)."""


@dataclass
class _Change:
    delete: bool = False
    matrix: "Matrix | None" = None
    fill: "NativeColor | None" = None
    stroke: "NativeColor | None" = None


def number(v: float) -> bytes:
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

    # ---- zamiana na bajty -------------------------------------------------------------------

    def delta(self) -> Delta:
        edits: list[Edit] = []
        paths: set = {()}
        for i, change in sorted(self.changes.items()):
            node = self.dom.nodes[i]
            path = node.anchor.path
            if self._inside_deleted(path):
                continue
            paths.update(path[:k] for k in range(len(path) + 1))
            edits += self._edits(node, change)
        digests = tuple((p, hashlib.sha256(self.dom.streams[p]).hexdigest()) for p in sorted(paths))
        return Delta(digests, tuple(edits), any(c.delete for c in self.changes.values()))

    def _inside_deleted(self, path: tuple) -> bool:
        return any(self.changes[n.id].delete and n.anchor.path + (n.anchor.start,) == path[:len(n.anchor.path) + 1]
                   for n in (self.dom.nodes[i] for i in self.changes) if n.kind == GROUP)

    def _edits(self, node: Node, change: _Change) -> "list[Edit]":
        path, start, end = node.anchor
        raw = self.dom.streams[path][start:end]
        if change.delete:
            code = self._deleted_text(node, raw) if node.kind == TEXT else self._deleted_path(raw) if node.clips else b""
            return [Edit(path, start, end, b" " + code + b" ")]
        before, after = self._colors(node, change)
        m = change.matrix
        if m is None or m == IDENTITY:
            return [Edit(path, start, start, b" " + before + b" "), Edit(path, end, end, b" " + after + b" ")] if before else []
        if node.scope is not None:                         # razem z przycięciem obiektu
            out = [Edit(path, node.scope.at, node.scope.at, b" " + numbers(*local(node.scope.ctm, m)) + b" cm ")]
            if before:
                out += [Edit(path, start, start, b" " + before + b" "), Edit(path, end, end, b" " + after + b" ")]
            return out
        if node.kind == TEXT:
            return [Edit(path, start, end, b" " + before + b" " + self._moved_text(node, raw, m) + b" " + after + b" ")]
        x = numbers(*local(node.ctm, m))
        if node.kind == PATH and node.clips:
            code = (before + b" q " + x + b" cm " + _without_clip(raw) + b" Q " + after + b" " + self._deleted_path(raw))
            return [Edit(path, start, end, b" " + code + b" ")]
        return [Edit(path, start, start, b" " + before + b" q " + x + b" cm "), Edit(path, end, end, b" Q " + after + b" ")]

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
    def _deleted_path(raw: bytes) -> bytes:
        """Ścieżka będąca przycięciem zostaje, ale niczego nie rysuje."""
        ops = list(lexer.operators(raw))
        return raw[:ops[-1].start] + b" n"

    @staticmethod
    def _deleted_text(node: Node, raw: bytes) -> bytes:
        t = node.text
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
    def _moved_text(node: Node, raw: bytes, m: Matrix) -> bytes:
        t = node.text
        unit = t.size * (1.0 if t.font is not None and t.font.wmode else t.th)
        if abs(unit) < 1e-9:
            raise CannotEdit("rozmiar")
        moved = mul(t.tm, local(node.ctm, m))
        show = raw
        if t.op in ("'", '"'):
            show = lexer.literal(next(lexer.operators(raw)).args[-1]) + b" Tj"
        code = [numbers(t.tw) + b" Tw " + numbers(t.tc) + b" Tc"] if t.op == '"' else []
        code += [numbers(*moved) + b" Tm", show, numbers(*t.tlm) + b" Tm"]
        if t.offset:
            code.append(b"[" + number(-t.offset / unit * 1000.0) + b"] TJ")
        return b" ".join(code)


def _without_clip(raw: bytes) -> bytes:
    return lexer.patched(raw, [(op.start, op.end, b" ") for op in lexer.operators(raw) if op.name in ("W", "W*")])
