"""Znaki, których nie ma w czcionkach strony: pisze je czcionka z tego komputera – tego samego kroju, a gdy jej nie ma, podobna.
Do czasu zapisu napis ma w miejscu zasobu nazwę zaczynającą się od MARK, a kodem jest numer glifu."""
from __future__ import annotations

import re
import struct
from collections import OrderedDict
from functools import lru_cache

from PySide6.QtGui import QRawFont

from ..edit.fonts import PdfFont, family
from ..edit.overlay import Res
from . import typeset
from .objects import TEXT, Obj

MARK = "\0@"                                                # takiej nazwy w pliku być nie może
SIZE = 100.0                                                # punkty: setna em = punkt
_ENDING = re.compile(r"(psmt|mt|ps|std|pro|regular|roman|normal|book|semibold|bold|italic|oblique|demi|light|medium|black|heavy|it)$")
_KNOWN = {"helvetica": "arial", "times": "timesnewroman", "courier": "couriernew", "nimbussans": "arial", "nimbusroman": "timesnewroman",
          "nimbusmono": "couriernew", "liberationsans": "arial", "liberationserif": "timesnewroman", "liberationmono": "couriernew",
          "carlito": "calibri", "caladea": "cambria"}

_raw: "dict[str, QRawFont]" = {}                            # nazwa z MARK → czcionka
_glyphs: "OrderedDict[tuple, tuple | None]" = OrderedDict()
_names: "dict[str, str]" = {}


def _compact(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.lower())


def _installed() -> "dict[str, str]":
    if not _names:
        _names.update((_compact(f), f) for f in typeset.families())
    return _names


def similar(font: PdfFont) -> "tuple[str, bool, bool]":
    """(rodzina z tego komputera, pogrubienie, pochylenie) najbliższa czcionce strony."""
    return _similar(font.name, font.style)


@lru_cache(512)
def _similar(name: str, style: "tuple[bool, bool, bool, bool]") -> "tuple[str, bool, bool]":
    fixed, serif, bold, italic = style
    have = _installed()
    tries = [_compact(family(name))]
    while (shorter := _ENDING.sub("", tries[-1])) not in ("", tries[-1]):
        tries.append(shorter)
    tries += [_KNOWN[t] for t in tries if t in _KNOWN]
    tries += [_compact(f) for f in (("Courier New", "Consolas") if fixed else ("Times New Roman", "Cambria") if serif else ())]
    found = next((have[t] for t in tries if t in have and typeset.embeddable(have[t])), None)
    return found or typeset.default_family(), bold, italic


def write(font: PdfFont, ch: str) -> "tuple[str, list[tuple[str, bytes, float, float]]] | None":
    """Znak czcionką zastępczą (edit.textline.Substitute)."""
    key = (*similar(font), ch)
    if key not in _glyphs:
        _glyphs[key] = _write(*key)
        while len(_glyphs) > 5000:
            _glyphs.popitem(last=False)
    return _glyphs[key]


def _write(name: str, bold: bool, italic: bool, ch: str):
    out, shown, pen = [], "", 0.0
    for r in typeset.runs(Obj(TEXT, 0, 0, 1, 1, text=ch, font=name, size=SIZE, bold=bold, italic=italic)):
        if any(len(r.font.fontTable(t)) for t in ("COLR", "CBDT", "sbix", "SVG ")) or not typeset.embeddable(r.font.familyName()):
            return None                                     # kolorowe obrazki albo czcionka, której nie wolno dołączyć
        key = MARK + "|".join(map(str, typeset.face(r.font)))
        _raw.setdefault(key, r.font)
        shown = shown or r.font.familyName()
        for gid, x, _, _ in r.glyphs:
            if not gid:
                return None
            width = typeset.advance(r.font, gid)
            kern = round((pen - x) * 1000.0 / SIZE, 1)
            out.append((key, struct.pack(">H", gid), width / 1000.0, kern if abs(kern) >= 0.5 else 0.0))
            pen = x + width * SIZE / 1000.0
    return (shown, out) if out else None


class Substitutes:
    """Czcionki zastępcze jednego zapisu: najpierw wszystkie napisy zgłaszają znaki, potem każda czcionka powstaje raz."""

    def __init__(self) -> None:
        self.pool = typeset.FontPool()

    def use(self, font: PdfFont, chars: str, items) -> None:
        """Znaki (chars – te, które może pisać czcionka zastępcza) użyte w napisie."""
        used, cur = set(), ""
        for x in items:
            if isinstance(x, str):
                cur = x
            elif isinstance(x, bytes) and cur in _raw:
                used.add((cur, x))
        for ch in chars if used else ():
            got = write(font, ch)
            for k, (name, data, _, _) in enumerate(got[1] if got else ()):
                if (name, data) in used:
                    self.pool.of(_raw[name]).use(struct.unpack(">H", data)[0], ch if not k else "")

    def resolve(self, items) -> "tuple[list, list[Res]]":
        """Napis z prawdziwymi zasobami i kodami."""
        out: list = []
        res: "dict[str, Res]" = {}
        cur, last = "", ""
        for x in items:
            if isinstance(x, str):
                cur = x
                continue
            name = cur
            if isinstance(x, bytes) and cur in _raw:
                gid = struct.unpack(">H", x)[0]
                part, codes = next(p for p in self.pool.of(_raw[cur]).parts() if gid in p[1])
                res[part.name] = part
                name, x = part.name, codes[gid]
            if isinstance(x, bytes) and name != last:
                out.append(name)
                last = name
            out.append(x)
        return out, list(res.values())
