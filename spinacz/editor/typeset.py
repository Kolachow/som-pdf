"""Tekst: układ robi Qt (każde pismo, także od prawej, z czcionkami zastępczymi), a PDF dostaje gotowe glify na gotowych
miejscach i tę część czcionki, której potrzebuje – ekran i plik wyglądają tak samo.

Czcionka trafia do pliku jako TrueType (podzbiór glifów). Czcionki zmienne i z krzywymi CFF są zapisywane jako kształty
(Type3), a kolorowe (emoji) – jako obrazek; w obu przypadkach tekst można dalej zaznaczyć, poza obrazkami."""
from __future__ import annotations

import hashlib
import re
import struct
import zlib
from collections import OrderedDict
from dataclasses import dataclass, replace

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QFont, QFontDatabase, QGlyphRun, QImage, QPainter, QPainterPath, QRawFont, QTextBlockFormat,
                           QTextCharFormat, QTextCursor, QTextDocument, QTextFormat, QTextLayout, QTextLine, QTextOption)

from ..edit.overlay import Res
from ..edit.patch import numbers as exact
from .objects import ALIGN, Obj

K = 10                                                      # układ liczony w dziesiątych punktu – rozmiary 0,5 pt są całkowite
EMOJI_SCALE = 5                                             # piksele na punkt w kolorowych znakach
# bez AlignAbsolute Qt zamienia strony w piśmie od prawej
_ALIGN = dict(zip(ALIGN, (Qt.AlignLeft | Qt.AlignAbsolute, Qt.AlignHCenter, Qt.AlignRight | Qt.AlignAbsolute, Qt.AlignJustify)))
RESTRICTED = 0x0002                                         # OS/2 fsType: czcionki nie wolno osadzać


def numbers(*v: float) -> bytes:
    return exact(*(round(x, 4) for x in v))


_faces: "dict[str, tuple[bool, bool]]" = {}


def faces(family: str) -> "tuple[bool, bool]":
    """Czy rodzina ma krój pogrubiony i pochyły (sztucznych nie robimy – w pliku ich nie ma)."""
    if family not in _faces:
        styles = QFontDatabase.styles(family)
        _faces[family] = (any(QFontDatabase.bold(family, s) for s in styles), any(QFontDatabase.italic(family, s) for s in styles))
    return _faces[family]


def qfont(o: Obj) -> QFont:
    f = QFont(o.font or default_family())
    f.setPixelSize(max(1, round(o.size * K)))
    f.setHintingPreference(QFont.PreferNoHinting)
    f.setStyleStrategy(QFont.PreferAntialias)
    bold, italic = faces(f.family())
    f.setBold(o.bold and bold)
    f.setItalic(o.italic and italic)
    f.setUnderline(o.underline)
    f.setKerning(True)
    return f


def default_family() -> str:
    have = set(families())
    return next((f for f in ("Arial", "Segoe UI", "Calibri") if f in have), QFont().family())


_embed: "dict[str, bool]" = {}


BITMAP_ONLY = 0x0200                                        # OS/2 fsType: wolno dołączyć tylko obrazki znaków


def embeddable(family: str) -> bool:
    """Czy twórca czcionki pozwala dołączać ją do plików."""
    if family not in _embed:
        table = bytes(QRawFont.fromFont(QFont(family)).fontTable("OS/2"))
        kind = struct.unpack(">H", table[8:10])[0] if len(table) >= 10 else 0
        _embed[family] = not (kind & RESTRICTED and not kind & 0x000C) and not kind & BITMAP_ONLY
    return _embed[family]


_families: "list[str]" = []


def families() -> "list[str]":
    """Rodziny czcionek, które można wpisać do PDF."""
    if not _families:
        for f in QFontDatabase.families():
            if f.startswith("@") or QFontDatabase.isPrivateFamily(f) or not QFontDatabase.isSmoothlyScalable(f):
                continue
            _families.append(f)
    return _families


def document(o: Obj) -> QTextDocument:
    """Dokument Qt w skali K: ten sam służy do pisania, rysowania na ekranie i zapisu."""
    d = QTextDocument()
    d.setUndoRedoEnabled(False)
    d.setDocumentMargin(0)
    d.setUseDesignMetrics(True)
    setup(d, o)
    d.setPlainText(o.text)
    style(d, o)
    return d


def setup(d: QTextDocument, o: Obj) -> None:
    d.setDefaultFont(qfont(o))
    opt = QTextOption(_ALIGN[o.align])
    opt.setWrapMode(QTextOption.WrapAtWordBoundaryOrAnywhere if o.wrap else QTextOption.NoWrap)
    opt.setUseDesignMetrics(True)
    opt.setTextDirection(Qt.LayoutDirectionAuto)            # według samego tekstu, nie języka programu
    d.setDefaultTextOption(opt)


INK = QTextFormat.UserProperty + 1                          # kolor samego kawałka tekstu; bez niego – taki jak całości


def utf16(text: str) -> int:
    """Długość w jednostkach, w których liczy Qt."""
    return len(text.encode("utf-16-le", "surrogatepass")) // 2


def charformat(o: Obj, ink: str = "") -> QTextCharFormat:
    ch = QTextCharFormat()
    ch.setFont(qfont(o))
    ch.setForeground(QColor(ink or o.color))
    if ink:
        ch.setProperty(INK, ink)
    return ch


def pieces(o: Obj) -> "list[tuple[int, int, str]]":
    """Kawałki tekstu we własnym kolorze: (od, do – w jednostkach Qt, kolor)."""
    out, at, pos = [], 0, 0
    for n, ink in o.inks:
        s = o.text[at:at + n]
        at, end = at + n, pos + utf16(s)
        if ink and s:
            out.append((pos, end, ink))
        pos = end
    return out


def style(d: QTextDocument, o: Obj) -> None:
    """Wygląd całego tekstu, kolory jego kawałków i szerokość."""
    c = QTextCursor(d)
    c.select(QTextCursor.Document)
    ch = charformat(o)
    c.setCharFormat(ch)
    c.setBlockCharFormat(ch)                                # także dla pustego wiersza
    b = QTextBlockFormat()
    b.setAlignment(_ALIGN[o.align])
    b.setLineHeight(o.spacing * 100, QTextBlockFormat.ProportionalHeight.value)
    c.setBlockFormat(b)
    last = d.characterCount() - 1
    for start, end, ink in pieces(o):
        c.setPosition(min(start, last))
        c.setPosition(min(end, last), QTextCursor.KeepAnchor)
        c.setCharFormat(charformat(o, ink))
    fit(d, o)


def fit(d: QTextDocument, o: Obj) -> None:
    if o.wrap:
        d.setTextWidth(max(1.0, o.w * K))
    else:
        d.setTextWidth(-1)
        d.setTextWidth(max(1.0, d.idealWidth()))


def size_of(d: QTextDocument, o: Obj) -> "tuple[float, float]":
    s = d.size()
    return (o.w if o.wrap else s.width() / K), s.height() / K


def baseline(d: QTextDocument) -> float:
    """Linia pisma pierwszego wiersza (od góry pola)."""
    d.documentLayout().documentSize()                       # wymusza układ
    lay = d.begin().layout()
    return (lay.position().y() + lay.lineAt(0).y() + lay.lineAt(0).ascent()) / K


_docs: "OrderedDict[tuple, QTextDocument]" = OrderedDict()


def cached(o: Obj) -> QTextDocument:
    key = (o.text, o.font, o.size, o.bold, o.italic, o.underline, o.align, o.spacing, o.color, o.inks, o.wrap, o.w if o.wrap else 0.0)
    d = _docs.get(key)
    if d is None:
        d = _docs[key] = document(o)
        while len(_docs) > 200:
            _docs.popitem(last=False)
    else:
        _docs.move_to_end(key)
    return d


def measured(o: Obj) -> Obj:
    """Obiekt tekstowy z wysokością (i szerokością, gdy się nie zawija) według treści; kotwica wyrównania zostaje."""
    w, h = size_of(cached(o), o)
    dx = {"center": (o.w - w) / 2, "right": o.w - w}.get(o.align, 0.0)
    out = replace(o, w=max(w, 1.0), h=max(h, 1.0))
    if not o.angle:
        return replace(out, x=o.x + dx)
    # przy obrocie wokół środka ma zostać na miejscu ten sam róg
    from ..edit.dom import apply
    ax, ay = apply(o.matrix(), dx, 0.0)
    bx, by = apply(out.matrix(), 0.0, 0.0)
    return out.moved(ax - bx, ay - by)


# ---- glify --------------------------------------------------------------------------------------

@dataclass
class Run:
    font: QRawFont
    size: float                                             # punkty
    glyphs: "list[tuple[int, float, float, str]]"           # (glif, x, y linii pisma, znaki) – punkty, układ obiektu
    ref: "QGlyphRun | None" = None
    offset: "tuple[float, float]" = (0.0, 0.0)
    ink: str = ""                                           # kolor


def runs(o: Obj) -> "list[Run]":
    d = cached(o)
    d.documentLayout().documentSize()                       # wymusza układ
    out: "list[Run]" = []
    own = pieces(o)

    def ink(where: int) -> str:
        return next((c for a, b, c in own if a <= where < b), o.color)
    block = d.begin()
    while block.isValid():
        lay = block.layout()
        text = block.text()
        units = text.encode("utf-16-le", "surrogatepass")               # Qt liczy znaki w jednostkach UTF-16
        at = lay.position()
        found = [(g, where) for i in range(lay.lineCount()) for g, where in _line(lay.lineAt(i))]
        stops = _stops(lay, [where for _, where in found], len(units) // 2)
        for g, where in found:
            font = g.rawFont()
            idx, pos = g.glyphIndexes(), g.positions()
            glyphs = [(gid, (p.x() + at.x()) / K, (p.y() + at.y()) / K, s)
                      for gid, p, s in zip(idx, pos, _clusters(units, where, len(idx), stops))]
            tints = [ink(block.position() + w) for w in where] if own and len(where) == len(glyphs) else [o.color] * len(glyphs)
            for c in dict.fromkeys(tints):
                out.append(Run(font, font.pixelSize() / K, [x for x, t in zip(glyphs, tints) if t == c], g, (at.x(), at.y()), c))
        block = block.next()
    return out


def _line(line: QTextLine) -> "list[tuple[QGlyphRun, list[int]]]":
    """Glify wiersza i miejsca ich znaków w tekście."""
    flags = QTextLayout.GlyphRunRetrievalFlag.RetrieveAll
    found = [(g, list(g.stringIndexes())) for g in line.glyphRuns(line.textStart(), line.textLength(), flags)]
    starts = [where[0] for _, where in found if where]
    if len(set(starts)) == len(starts):
        return found
    # gdy znak pochodzi z czcionki zastępczej, Qt podaje miejsca następnych kawałków od początku wyrazu – trzeba zapytać o każdy znak
    def key(gid, p) -> tuple:
        return gid, round(p.x(), 2), round(p.y(), 2)
    at: "dict[tuple, int]" = {}
    for i in range(line.textStart(), line.textStart() + line.textLength()):
        for g in line.glyphRuns(i, 1, flags):
            for gid, p in zip(g.glyphIndexes(), g.positions()):
                at.setdefault(key(gid, p), i)
    out = []
    for g, where in found:
        if where and starts.count(where[0]) > 1:
            where = [at.get(key(gid, p), w) for gid, p, w in zip(g.glyphIndexes(), g.positions(), where)]
        out.append((g, where))
    return out


def underlines(o: Obj) -> "list[tuple[float, float, float, float, str]]":
    """(x, y środka, długość, grubość, kolor) – jedna kreska na wiersz, według czcionki tekstu; w kolorach jego kawałków."""
    font = QRawFont.fromFont(qfont(o))
    t = max(font.lineThickness(), font.pixelSize() / 20)
    under = max(font.underlinePosition(), font.pixelSize() / 20)
    out = []
    own = pieces(o)
    block = cached(o).begin()
    while block.isValid():
        lay = block.layout()
        for i in range(lay.lineCount()):
            line = lay.lineAt(i)
            r = line.naturalTextRect()
            if line.textLength() and r.width() > 0:
                y = line.y() + line.ascent() + under + lay.position().y()
                for a, b, ink in _spans(line, block.position(), own, o.color, r) if own else ((r.left(), r.right(), o.color),):
                    out.append((*(v / K for v in (a + lay.position().x(), y, b - a, t)), ink))
        block = block.next()
    return out


def _spans(line: QTextLine, start: int, own, color: str, r: QRectF) -> "list[tuple[float, float, str]]":
    """Części wiersza o jednym kolorze: (od, do, kolor) – według miejsc glifów, bo pismo może iść w obie strony."""
    marks = sorted((p.x(), next((c for a, b, c in own if a <= start + w < b), color))
                   for g, where in _line(line) for p, w in zip(g.positions(), where))
    out: "list[tuple[float, float, str]]" = []
    for x, ink in marks:
        if out and out[-1][2] == ink:
            continue
        if out:
            out[-1] = (out[-1][0], x, out[-1][2])
        out.append((x if out else r.left(), r.right(), ink))
    return [s for s in out if s[1] > s[0]] or [(r.left(), r.right(), color)]


def clusters(o: Obj) -> "list[tuple[int, int, float, float, list]]":
    """Jeden wiersz pisma łączonego: kawałki w kolejności czytania – (od, do – znaki, lewy koniec, szerokość,
    [(czcionka, glif, x, o ile nad linią pisma)] od lewej)."""
    d = cached(o)
    d.documentLayout().documentSize()
    lay = d.begin().layout()
    if not lay.lineCount() or d.blockCount() > 1:
        return []
    line = lay.lineAt(0)
    if line.textLength() != d.begin().length() - 1:
        return []
    base = line.y() + line.ascent()
    found: "dict[int, list]" = {}
    for g, where in _line(line):
        if len(where) != len(g.glyphIndexes()):
            return []
        for gid, p, w in zip(g.glyphIndexes(), g.positions(), where):
            found.setdefault(w, []).append((g.rawFont(), gid, p.x() / K, (base - p.y()) / K))
    starts = [*sorted(found), line.textLength()]
    at = [0]                                                # Qt liczy znaki w jednostkach UTF-16
    for c in o.text:
        at.append(at[-1] + utf16(c))
    index = {u: i for i, u in enumerate(at)}
    out = []
    for a, b in zip(starts, starts[1:]):
        if a not in index or b not in index:
            return []
        x0, x1 = (_x(line, k) / K for k in (a, b))
        out.append((index[a], index[b], min(x0, x1), abs(x1 - x0), found[a]))
    return out if starts[0] == 0 else []


def _x(line: QTextLine, pos: int) -> float:
    x = line.cursorToX(pos)
    return x[0] if isinstance(x, tuple) else x


def _stops(lay: QTextLayout, runs, length: int) -> "dict[int, int]":
    """Gdzie kończą się znaki zaczynające się w danym miejscu: tam, gdzie zaczynają się następne albo kończy wiersz."""
    ends = {lay.lineAt(i).textStart() for i in range(lay.lineCount())} | {length}
    starts = sorted({i for where in runs for i in where} | ends)
    return dict(zip(starts, starts[1:]))


def _clusters(units: bytes, where, count: int, stops: "dict[int, int]") -> "list[str]":
    """Znaki każdego glifu: pierwszy glif znaku (albo połączenia znaków) dostaje wszystkie, następne – nic."""
    if len(where) != count:
        return [""] * count
    seen: "set[int]" = set()
    out = []
    for w in where:
        out.append("" if w in seen else units[2 * w:2 * min(stops.get(w, w + 1), w + 16)].decode("utf-16-le", "replace"))
        seen.add(w)
    return out


# ---- czcionki -----------------------------------------------------------------------------------

def _name(font: QRawFont) -> str:
    base = re.sub(r"[^A-Za-z0-9-]", "", f"{font.familyName()}-{font.styleName()}") or "Font"
    return base[:60]


class FontPool:
    """Czcionki użyte w jednym zapisie: najpierw wszystkie napisy zgłaszają glify, potem każda czcionka powstaje raz."""

    def __init__(self) -> None:
        self._fonts: "OrderedDict[tuple, _Font]" = OrderedDict()

    def of(self, font: QRawFont) -> "_Font":
        key = face(font)
        f = self._fonts.get(key)
        if f is None:
            f = self._fonts[key] = _Font(font)
        return f

    def add(self, o: Obj) -> None:
        for r in runs(o):
            f = self.of(r.font)
            for gid, _, _, s in r.glyphs:
                f.use(gid, s)


_made: "OrderedDict[tuple, list]" = OrderedDict()           # ten sam napis na wielu stronach = ta sama część czcionki


def face(font: QRawFont) -> tuple:
    return font.familyName(), font.styleName(), font.weight(), font.style().value


def synthetic(font: QRawFont) -> bool:
    """Czy Qt samo pochyla albo pogrubia krój, który takiej odmiany nie ma (kształt ma wtedy tylko Qt, nie plik czcionki)."""
    head, os2 = bytes(font.fontTable("head")), bytes(font.fontTable("OS/2"))
    mac = struct.unpack(">H", head[44:46])[0] if len(head) >= 46 else 0
    weight, flags = (struct.unpack(">H", os2[4:6])[0], struct.unpack(">H", os2[62:64])[0]) if len(os2) >= 64 else (400, 0)
    italic = font.style() != QFont.StyleNormal and not (mac & 2 or flags & 0x201)
    return italic or (font.weight() >= QFont.DemiBold and not mac & 1 and weight < 600)


_CODES = [bytes([i]) for i in range(1, 256) if i != 32]


class _Font:
    def __init__(self, font: QRawFont) -> None:
        self.raw = font
        self.used: "dict[int, str]" = {}
        self._parts: "list | None" = None
        tables = {t: len(font.fontTable(t)) for t in ("glyf", "loca", "fvar", "COLR", "CBDT", "sbix", "SVG ")}
        self.color = any(tables[t] for t in ("COLR", "CBDT", "sbix", "SVG "))
        self.truetype = bool(tables["glyf"] and tables["loca"]) and not tables["fvar"] and not synthetic(font)
        self.upem = font.unitsPerEm() or 1000.0

    def use(self, gid: int, text: str) -> None:
        if text and not self.used.get(gid):
            self.used[gid] = text
        else:
            self.used.setdefault(gid, "")
        self._parts = None

    def parts(self) -> "list[tuple[Res, dict[int, bytes]]]":
        """[(zasób, {glif: kod})] – Type3 mieści najwyżej 254 glify (kod 32 dostawałby odstęp między wyrazami), więc bywa ich kilka."""
        if self._parts is None:
            key = (*face(self.raw), tuple(sorted(self.used.items())))
            self._parts = _made.get(key)
            if self._parts is None:
                gids = sorted(self.used)
                if self.truetype:
                    parts = [(_truetype(self.raw, self.used, self.upem), {g: struct.pack(">H", g) for g in gids})]
                else:
                    parts = [(_type3(self.raw, part, self.used), dict(zip(part, _CODES)))
                             for part in (gids[i:i + len(_CODES)] for i in range(0, len(gids), len(_CODES)))]
                self._parts = _made[key] = parts
                while len(_made) > 50:
                    _made.popitem(last=False)
        return self._parts


def _flate(data: bytes, extra: str = "") -> "tuple[str, bytes]":
    return f"<</Filter/FlateDecode{extra}>>", zlib.compress(data, 9)


def _pdf_string(s: str) -> str:
    return s.encode("utf-16-be", "surrogatepass").hex().upper()


def _to_unicode(pairs: "list[tuple[bytes, str]]") -> bytes:
    width = len(pairs[0][0]) if pairs else 2
    rows = [f"<{code.hex().upper()}> <{_pdf_string(s)}>" for code, s in pairs if s]
    out = ["/CIDInit /ProcSet findresource begin 12 dict begin begincmap",
           "/CIDSystemInfo <</Registry (Adobe) /Ordering (UCS) /Supplement 0>> def",
           "/CMapName /Adobe-Identity-UCS def /CMapType 2 def",
           f"1 begincodespacerange <{'00' * width}> <{'FF' * width}> endcodespacerange"]
    for i in range(0, len(rows), 100):
        part = rows[i:i + 100]
        out += [f"{len(part)} beginbfchar", *part, "endbfchar"]
    out.append("endcmap CMapName currentdict /CMap defineresource pop end end")
    return "\n".join(out).encode("ascii")


def _truetype(font: QRawFont, used: "dict[int, str]", upem: float) -> Res:
    data = subset(font, set(used))
    big = QRawFont(font)
    big.setPixelSize(1000)
    gids = sorted(used)
    widths = " ".join(f"{g} [{p.x():.4g}]" for g, p in zip(gids, big.advancesForGlyphIndexes(gids)))
    head = bytes(font.fontTable("head"))
    box = " ".join(f"{v * 1000 / upem:.0f}" for v in struct.unpack(">4h", head[36:44]))
    tag = "".join(chr(65 + b % 26) for b in hashlib.sha256(data).digest()[:6])
    name = f"{tag}+{_name(font)}"
    italic = font.style() != QFont.StyleNormal
    return Res.make("Font", (
        (f"<</Type/Font/Subtype/Type0/BaseFont/{name}/Encoding/Identity-H/DescendantFonts[@1@]/ToUnicode @4@>>", None),
        (f"<</Type/Font/Subtype/CIDFontType2/BaseFont/{name}/CIDSystemInfo<</Registry(Adobe)/Ordering(Identity)/Supplement 0>>"
         f"/FontDescriptor @2@/CIDToGIDMap/Identity/DW 0/W[{widths}]>>", None),
        (f"<</Type/FontDescriptor/FontName/{name}/Flags {4 | (64 if italic else 0)}/FontBBox[{box}]"
         f"/ItalicAngle {-12 if italic else 0}/Ascent {big.ascent():.0f}/Descent {-abs(big.descent()):.0f}"
         f"/CapHeight {big.capHeight():.0f}/StemV {160 if font.weight() >= 600 else 80}/FontFile2 @3@>>", None),
        _flate(data, f"/Length1 {len(data)}"),
        _flate(_to_unicode([(struct.pack(">H", g), used[g]) for g in gids])),
    ))


def subset(font: QRawFont, gids: "set[int]") -> bytes:
    """Czcionka TrueType z samymi potrzebnymi glifami (numery zostają)."""
    def table(tag: str) -> bytes:
        return bytes(font.fontTable(tag))

    head, maxp, hhea, hmtx, loca, glyf = (bytearray(table(t)) for t in ("head", "maxp", "hhea", "hmtx", "loca", "glyf"))
    total = struct.unpack(">H", maxp[4:6])[0]
    long_loca = struct.unpack(">h", head[50:52])[0]
    offsets = (struct.unpack(f">{total + 1}I", loca[:4 * (total + 1)]) if long_loca
               else [2 * v for v in struct.unpack(f">{total + 1}H", loca[:2 * (total + 1)])])
    keep = {g for g in gids if g < total} | {0}
    todo = list(keep)
    while todo:                                             # glify złożone potrzebują swoich części
        g = todo.pop()
        a, b = offsets[g], offsets[g + 1]
        if b - a < 10 or struct.unpack(">h", glyf[a:a + 2])[0] >= 0:
            continue
        at = a + 10
        while True:
            flags, part = struct.unpack(">HH", glyf[at:at + 4])
            if part < total and part not in keep:
                keep.add(part)
                todo.append(part)
            at += 4 + (4 if flags & 1 else 2) + (2 if flags & 8 else 4 if flags & 0x40 else 8 if flags & 0x80 else 0)
            if not flags & 0x20:
                break
    count = max(keep) + 1
    body, where = bytearray(), [0]
    for g in range(count):
        if g in keep:
            body += glyf[offsets[g]:offsets[g + 1]]
            body += b"\0" * (-len(body) % 4)
        where.append(len(body))
    metrics = struct.unpack(">H", hhea[34:36])[0]
    wide = bytearray()
    for g in range(count):
        if g not in keep:
            wide += b"\0\0\0\0"
        elif g < metrics:
            wide += hmtx[4 * g:4 * g + 4]
        else:
            side = 4 * metrics + 2 * (g - metrics)
            wide += hmtx[4 * (metrics - 1):4 * (metrics - 1) + 2] + (hmtx[side:side + 2] or b"\0\0")
    struct.pack_into(">H", maxp, 4, count)
    struct.pack_into(">H", hhea, 34, count)
    struct.pack_into(">I", head, 8, 0)
    struct.pack_into(">h", head, 50, 1)
    tables = {"cvt ": table("cvt "), "fpgm": table("fpgm"), "glyf": bytes(body), "head": bytes(head), "hhea": bytes(hhea),
              "hmtx": bytes(wide), "loca": struct.pack(f">{count + 1}I", *where), "maxp": bytes(maxp), "prep": table("prep")}
    tables = {t: d for t, d in tables.items() if d}
    n = len(tables)
    power = max(p for p in range(5) if 2 ** p <= n)
    out = bytearray(struct.pack(">IHHHH", 0x00010000, n, 16 * 2 ** power, power, 16 * n - 16 * 2 ** power))
    at = 12 + 16 * n
    blob = bytearray()
    for t, d in sorted(tables.items()):
        pad = d + b"\0" * (-len(d) % 4)
        out += struct.pack(">4sIII", t.encode("ascii"), sum(struct.unpack(f">{len(pad) // 4}I", pad)) & 0xFFFFFFFF,
                           at + len(blob), len(d))
        blob += pad
    return bytes(out + blob)


def path_ops(path: QPainterPath, close: bool = True) -> bytes:
    """Ścieżka Qt jako operatory PDF (bez rysowania)."""
    out = []
    i, n = 0, path.elementCount()
    opened = False
    while i < n:
        e = path.elementAt(i)
        if e.type == QPainterPath.MoveToElement:
            if opened and close:
                out.append(b"h")
            out.append(numbers(e.x, e.y) + b" m")
            opened = True
        elif e.type == QPainterPath.LineToElement:
            out.append(numbers(e.x, e.y) + b" l")
        else:
            a, b = path.elementAt(i + 1), path.elementAt(i + 2)
            out.append(numbers(e.x, e.y, a.x, a.y, b.x, b.y) + b" c")
            i += 2
        i += 1
    if opened and close:
        out.append(b"h")
    return b"\n".join(out)


def _type3(font: QRawFont, gids: "list[int]", used: "dict[int, str]") -> Res:
    big = QRawFont(font)
    big.setPixelSize(1000)
    advances = [p.x() for p in big.advancesForGlyphIndexes(gids)]
    paths = [big.pathForGlyph(g) for g in gids]
    box = QRectF()
    for p in paths:
        box = box.united(p.boundingRect())
    procs, streams = [], []
    for i, (g, adv, p) in enumerate(zip(gids, advances, paths)):
        r = p.boundingRect()
        body = numbers(adv, 0, r.left(), r.top(), r.right(), r.bottom()) + b" d1\n" + (path_ops(p) + b"\nf" if not p.isEmpty() else b"")
        procs.append(f"/g{g} @{i + 2}@")
        streams.append(_flate(body))
    codes = _CODES[:len(gids)]
    last = codes[-1][0]
    shown, wide = ["/.notdef"] * last, ["0"] * last
    for code, g, a in zip(codes, gids, advances):
        shown[code[0] - 1], wide[code[0] - 1] = f"/g{g}", f"{a:.4g}"
    names, widths = " ".join(shown), " ".join(wide)
    return Res.make("Font", (
        (f"<</Type/Font/Subtype/Type3/Name/{_name(font)}/FontMatrix[.001 0 0 -.001 0 0]/Resources<<>>"
         f"/FontBBox[{box.left():.0f} {box.top():.0f} {box.right():.0f} {box.bottom():.0f}]"
         f"/FirstChar 1/LastChar {last}/Widths[{widths}]/Encoding<</Type/Encoding/Differences[1 {names}]>>"
         f"/CharProcs<<{''.join(procs)}>>/ToUnicode @1@>>", None),
        _flate(_to_unicode([(code, used[g]) for code, g in zip(codes, gids)])),
        *streams,
    ))


# ---- treść PDF ----------------------------------------------------------------------------------

def rgb(color: str) -> bytes:
    c = QColor(color)
    return numbers(round(c.redF(), 4), round(c.greenF(), 4), round(c.blueF(), 4))


def content(o: Obj, pool: FontPool) -> "tuple[bytes, list[Res]]":
    """Operatory rysujące tekst w układzie obiektu (y w dół) i potrzebne zasoby."""
    out, res = [rgb(o.color) + b" rg"], {}
    cur, drawn = o.color, None
    for r in runs(o):
        font = pool.of(r.font)
        if font.color:
            if r.ref is drawn:                              # obrazek ma już cały kawałek
                continue
            drawn = r.ref
            image, box = _picture(r, r.ink)
            if image is not None:
                res[image.name] = image
                out.append(b"q " + numbers(box.width(), 0, 0, -box.height(), box.left(), box.bottom())
                           + f" cm /{image.name} Do Q".encode())
        else:
            for part, codes in font.parts():
                glyphs = [g for g in r.glyphs if g[0] in codes]
                if glyphs:
                    res[part.name] = part
                    if r.ink != cur:
                        out.append(rgb(r.ink) + b" rg")
                        cur = r.ink
                    out.append(_show(part.name, r.size, glyphs, codes, font))
    if o.underline:
        for x, y, w, t, ink in underlines(o):
            if ink != cur:
                out.append(rgb(ink) + b" rg")
                cur = ink
            out.append(numbers(x, y - t / 2, w, t) + b" re f")
    return b"\n".join(out), list(res.values())


def _show(name: str, size: float, glyphs, codes, font: _Font) -> bytes:
    order = sorted(glyphs, key=lambda g: (round(g[2], 3), g[1]))          # pismo od prawej Qt podaje w kolejności czytania
    out = [f"BT /{name} ".encode() + numbers(size) + b" Tf"]
    i = 0
    while i < len(order):
        y = order[i][2]
        line = []
        while i < len(order) and abs(order[i][2] - y) < 5e-4:
            line.append(order[i])
            i += 1
        first, last, text = _unclear([g for g in glyphs if abs(g[2] - y) < 5e-4], line, font)
        out.append(numbers(1, 0, 0, -1, line[0][1], y) + b" Tm")
        at = line[0][1]
        for a, b in ((0, first), (first, last), (last, len(line))):
            parts = []
            for gid, gx, _, _ in line[a:b]:
                shift = (at - gx) * 1000 / size
                if abs(shift) >= 0.05:
                    parts.append(numbers(round(shift, 1)))
                    at -= round(shift, 1) * size / 1000
                parts.append(b"<" + codes[gid].hex().encode() + b">")
                at += advance(font.raw, gid) * size / 1000
            if not parts:
                continue
            show = b"[" + b"".join(parts) + b"] TJ"
            if a == first and text is not None:
                show = f"/Span <</ActualText <FEFF{_pdf_string(text)}>>> BDC ".encode() + show + b" EMC"
            out.append(show)
    out.append(b"ET")
    return b"\n".join(out)


def _unclear(reading, line, font: _Font) -> "tuple[int, int, str | None]":
    """Część wiersza, której tekstu nie oddają same glify (znak z kilku glifów, glif o różnych znaczeniach), i jej tekst.

    Kolejność czytania: reading, kolejność na stronie: line.
    """
    bad = [k for k, g in enumerate(reading) if not g[3] or font.used.get(g[0]) != g[3]]
    if not bad:
        return 0, 0, None
    a, b = bad[0], bad[-1] + 1
    while a > 0 and not reading[a][3]:                      # tekst całego znaku ma jego pierwszy glif
        a -= 1
    where = sorted(line.index(g) for g in reading[a:b])
    if where != list(range(where[0], where[-1] + 1)):
        a, b, where = 0, len(reading), [0, len(line) - 1]
    return where[0], where[-1] + 1, "".join(g[3] for g in reading[a:b])


_advances: "dict[tuple, float]" = {}


def advance(font: QRawFont, gid: int) -> float:
    """Szerokość glifu w tysięcznych rozmiaru – dokładnie tyle, ile trafia do pliku."""
    key = (*face(font), gid)
    if key not in _advances:
        big = QRawFont(font)
        big.setPixelSize(1000)
        p = big.advancesForGlyphIndexes([gid])
        _advances[key] = float(f"{p[0].x():.4g}") if p else 0.0
    return _advances[key]


def _picture(r: Run, color: str) -> "tuple[Res | None, QRectF]":
    """Kolorowe znaki (emoji) jako obrazek z przezroczystością."""
    b = r.ref.boundingRect()
    box = QRectF(b.left() + r.offset[0], b.top() + r.offset[1], b.width(), b.height()).adjusted(-K, -K, K, K)
    s = EMOJI_SCALE / K
    w, h = min(4000, int(box.width() * s) + 1), min(4000, int(box.height() * s) + 1)
    img = QImage(w, h, QImage.Format_ARGB32)
    img.fill(0)
    p = QPainter(img)
    p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing | QPainter.SmoothPixmapTransform)
    p.scale(w / box.width(), h / box.height())
    p.translate(-box.left(), -box.top())
    p.setPen(QColor(color))
    p.drawGlyphRun(QPointF(*r.offset), r.ref)
    p.end()
    return image(img), QRectF(box.left() / K, box.top() / K, box.width() / K, box.height() / K)


def image(img: QImage) -> "Res | None":
    """Obraz Qt (z przezroczystością) jako zasób PDF."""
    if img.isNull():
        return None
    w, h = img.width(), img.height()
    alpha = img.hasAlphaChannel()
    rgb_ = img.convertToFormat(QImage.Format_RGB888)
    lines = rgb_.bytesPerLine()
    raw = bytes(rgb_.constBits())
    raw = b"".join(raw[y * lines:y * lines + 3 * w] for y in range(h))
    objects = []
    if alpha:
        a = img.convertToFormat(QImage.Format_Alpha8)
        lines = a.bytesPerLine()
        bits = bytes(a.constBits())
        bits = b"".join(bits[y * lines:y * lines + w] for y in range(h))
        alpha = bits.count(b"\xff") != len(bits)
        if alpha:
            objects.append(_flate(bits, f"/Type/XObject/Subtype/Image/Width {w}/Height {h}/ColorSpace/DeviceGray/BitsPerComponent 8"))
    main = _flate(raw, f"/Type/XObject/Subtype/Image/Width {w}/Height {h}/ColorSpace/DeviceRGB/BitsPerComponent 8"
                       + ("/SMask @1@" if alpha else ""))
    return Res.make("XObject", [main, *objects])
