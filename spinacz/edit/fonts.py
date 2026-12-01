"""Czcionki PDF: podział napisu na kody, szerokości i znaki – te same dane, z których korzysta silnik rysujący (MuPDF).

Wywołania niskiego poziomu MuPDF nie sprawdzają argumentów (zły obiekt wyłącza proces), więc każdy jest najpierw
sprawdzany; moduł ma działać w procesie pomocniczym.
"""
from __future__ import annotations

import ctypes
import re
from typing import Iterable, NamedTuple

from pymupdf import mupdf

from .resources import present

_HEX = re.compile(rb"<([0-9A-Fa-f\s]*)>")
_PAIR = re.compile(rb"<([0-9A-Fa-f\s]*)>\s*<([0-9A-Fa-f\s]*)>")
_RANGE = re.compile(rb"<([0-9A-Fa-f\s]*)>\s*<([0-9A-Fa-f\s]*)>\s*(?:<([0-9A-Fa-f\s]*)>|\[([^\[\]]*)\])")
MAX_CMAP, MAX_MEANINGS, MAX_MEANING = 4_000_000, 65_536, 16     # bajty strumienia, kody z kilkoma znakami, znaki jednego kodu
_SUBSET = re.compile(r"[A-Z]{6}\+")
_SERIFS = ("times", "serif", "roman", "georgia", "garamond", "cambria", "minion", "palatino", "bookman", "century")
_IDENTITY = mupdf.FzMatrix()                                # musi żyć tak długo, jak jej internal()
_SAME = {" ": " \xa0", "\xa0": "\xa0 ", "-": "-\xad\u2010", "\u2010": "\u2010-"}      # znaki wyglądające tak samo


class Glyph(NamedTuple):
    cid: int                        # -1 = kod bez znaku
    width: float                    # przesunięcie w jednostkach tekstu (em = 1); w piśmie pionowym – w pionie
    vx: float = 0.0                 # położenie początku pisma pionowego
    vy: float = 0.0


NO_GLYPH = Glyph(-1, 0.0)

# Predefiniowane CMap z kodami różnej długości: (fragment nazwy, [(pierwszy bajt od, do, długość)]); pozostałe bajty – 1
_MIXED = (
    ("UTF16", ((0xD8, 0xDB, 4), (0x00, 0xFF, 2))),
    ("UCS2", ((0x00, 0xFF, 2),)),
    ("UTF8", ((0xC2, 0xDF, 2), (0xE0, 0xEF, 3), (0xF0, 0xF4, 4))),
    ("UTF32", ((0x00, 0xFF, 4),)),
    ("RKSJ", ((0x81, 0x9F, 2), (0xE0, 0xFC, 2))),
    ("GBK2K", ((0x81, 0xFE, 2),)),
    ("GBK", ((0x81, 0xFE, 2),)),
    ("HKscs", ((0x87, 0xFE, 2),)),
    ("UHC", ((0x81, 0xFE, 2),)),
    ("ETen", ((0xA1, 0xFE, 2),)),
    ("B5", ((0xA1, 0xFE, 2),)),
    ("CNS-EUC", ((0x8E, 0x8E, 4), (0xA1, 0xFE, 2))),
    ("EUC", ((0x8E, 0x8E, 2), (0xA1, 0xFE, 2))),
    ("Identity", ((0x00, 0xFF, 2),)),
)


def _predefined(name: str) -> "list[int]":
    lengths = [1] * 256
    for part, ranges in _MIXED:
        if part in name:
            for lo, hi, n in reversed(ranges):
                lengths[lo:hi + 1] = [n] * (hi - lo + 1)
            return lengths
    return [2] * 256                                       # "H", "V" i nieznane


def _blocks(data: bytes, kind: bytes) -> "list[bytes]":
    """Części strumienia między begin… a end…"""
    out, at = [], 0
    data = data[:MAX_CMAP]
    while True:
        a = data.find(b"begin" + kind, at)
        b = data.find(b"end" + kind, a) if a >= 0 else -1
        if b < 0:
            return out
        out.append(data[a + len(kind) + 5:b])
        at = b + len(kind) + 3


def codespace(data: bytes) -> "list[int] | None":
    """Długość kodu według pierwszego bajtu – z osadzonej CMap; None, gdy nie podaje zakresów."""
    ranges = []
    for block in _blocks(data, b"codespacerange"):
        values = [bytes.fromhex(re.sub(rb"\s", b"", h).decode("ascii").ljust(2, "0")) for h in _HEX.findall(block)
                  if len(re.sub(rb"\s", b"", h)) % 2 == 0]
        ranges += [(a, b) for a, b in zip(values[::2], values[1::2]) if a and len(a) == len(b) <= 4]
    if not ranges:
        return None
    lengths = [min(len(a) for a, _ in ranges)] * 256
    for a, b in sorted(ranges, key=lambda r: -len(r[0])):
        lengths[a[0]:b[0] + 1] = [len(a)] * (b[0] - a[0] + 1)
    return lengths


def _code(h: bytes) -> int:
    return int(re.sub(rb"\s", b"", h) or b"0", 16)


def several(data: bytes) -> "dict[int, str]":
    """Kody, które w ToUnicode znaczą kilka znaków naraz (połączenia liter) – MuPDF podaje tylko pojedyncze."""
    out: "dict[int, str]" = {}

    def text(h: bytes) -> str:
        raw = re.sub(rb"\s", b"", h)
        return bytes.fromhex(raw[:min(len(raw) // 4, MAX_MEANING) * 4].decode("ascii")).decode("utf-16-be", "replace") if len(raw) > 4 else ""

    for block in _blocks(data, b"bfchar"):
        for a, b in _PAIR.findall(block):
            s = text(b)
            if s:
                out[_code(a)] = s
    for block in _blocks(data, b"bfrange"):
        for a, b, one, many in _RANGE.findall(block):
            if len(out) > MAX_MEANINGS:
                return out
            first = _code(a)
            if one:
                s = text(one)
                for k in range(min(_code(b) - first + 1, 256)) if s else ():
                    out[first + k] = s[:-1] + _chr(ord(s[-1]) + k)
            else:
                for k, h in enumerate(_HEX.findall(many)):
                    s = text(h)
                    if s:
                        out[first + k] = s
    return out


def mapped(data: bytes) -> "set[int] | None":
    """Kody, których znaczenie podaje ToUnicode (None: nie wszystkie są w tym strumieniu)."""
    if b"usecmap" in data:
        return None
    out: "set[int]" = set()
    for block in _blocks(data, b"bfchar"):
        out.update(_code(a) for a, _ in _PAIR.findall(block))
    total = 0
    for block in _blocks(data, b"bfrange"):
        for a, b, *_ in _RANGE.findall(block):
            row = range(_code(a), min(_code(b), 0xFFFF) + 1)
            total += len(row)
            if total > 300_000:
                return None
            out.update(row)
    return {c for c in out if c <= 0xFFFF} or None


def family(name: str) -> str:
    """Nazwa czcionki bez oznaczenia podzbioru, małymi literami i bez znaków rozdzielających."""
    return re.sub(r"[\s,_-]", "", _SUBSET.sub("", name, count=1)).lower()


class PdfFont:
    """Jedna czcionka z zasobów strony. Uszkodzona dostaje zamiennik, tak jak przy rysowaniu."""

    def __init__(self, pdf, obj) -> None:
        """obj – słownik czcionki; None = nie ma jej w zasobach strony."""
        if obj is None:
            self._substitute(pdf)
            self.style = self._style()
            return
        self.obj = obj
        self.subtype = mupdf.pdf_to_name(mupdf.pdf_dict_gets(obj, "Subtype"))
        self.name = mupdf.pdf_to_name(mupdf.pdf_dict_gets(obj, "BaseFont"))
        self.style = self._style()
        known = self.subtype in ("Type0", "Type1", "MMType1", "TrueType", "Type3")
        procs, descendants = (present(mupdf.pdf_dict_gets(obj, k)) for k in ("CharProcs", "DescendantFonts"))
        self.type3 = self.subtype == "Type3" or not known and procs              # nieznany rodzaj – tak zgaduje MuPDF
        self.composite = self.subtype == "Type0" or not known and not procs and descendants
        self._glyphs: dict[int, Glyph] = {}
        self._lengths: "list[int] | None" = None
        self._codes: "dict[str, list[bytes]] | None" = None
        self._known: "dict[str, bytes | None]" = {}
        self._shapes: "dict[int, tuple[int, bool]]" = {}
        self._several: "dict[int, str]" = {}
        self._fd = None
        tu = mupdf.pdf_dict_gets(obj, "ToUnicode")
        if mupdf.pdf_is_stream(tu):
            try:
                self._several = several(mupdf.pdf_load_stream(tu).fz_buffer_extract())
            except Exception:
                pass
        if self.type3:                                     # MuPDF bez stosu zasobów wyłącza przy nich proces
            self._load_type3(pdf)
            return
        try:
            self._fd = mupdf.ll_pdf_load_font(pdf.m_internal, None, obj.m_internal)
        except Exception:
            self._fd = mupdf.ll_pdf_load_hail_mary_font(pdf.m_internal)
        if self._fd is None:
            raise ValueError("font")
        self.wmode = self._fd.wmode
        self.ascent, self.descent = self._fd.ascent / 1000.0 or 0.8, self._fd.descent / 1000.0 or -0.2
        self._to_unicode = self._fd.to_unicode
        if self.composite:
            enc = mupdf.pdf_dict_gets(obj, "Encoding")
            lengths = None
            if mupdf.pdf_is_stream(enc):
                try:
                    lengths = codespace(mupdf.pdf_load_stream(enc).fz_buffer_extract())
                    use = mupdf.pdf_dict_gets(enc, "UseCMap")
                    if lengths is None and mupdf.pdf_is_name(use):
                        lengths = _predefined(mupdf.pdf_to_name(use))
                except Exception:
                    pass
            elif mupdf.pdf_is_name(enc):
                lengths = _predefined(mupdf.pdf_to_name(enc))
            lengths = lengths or [2] * 256
            self._lengths = None if lengths == [2] * 256 else lengths

    def _substitute(self, pdf) -> None:
        self.obj, self.subtype, self.name = None, "", ""
        self.composite = self.type3 = False
        self._glyphs, self._lengths, self._to_unicode = {}, None, None
        self._codes, self._known, self._shapes, self._several = None, {}, {}, {}
        self._fd = mupdf.ll_pdf_load_hail_mary_font(pdf.m_internal)
        if self._fd is None:
            raise ValueError("font")
        self.wmode = self._fd.wmode
        self.ascent, self.descent = self._fd.ascent / 1000.0 or 0.8, self._fd.descent / 1000.0 or -0.2

    def _load_type3(self, pdf) -> None:
        obj, get = self.obj, mupdf.pdf_dict_gets
        m = get(obj, "FontMatrix")
        m = [mupdf.pdf_array_get_real(m, i) for i in range(6)] if mupdf.pdf_is_array(m) else [0.001, 0, 0, 0.001, 0, 0]
        self.wmode = 0
        self.matrix = tuple(m)
        first, widths = mupdf.pdf_to_int(get(obj, "FirstChar")), get(obj, "Widths")
        n = min(mupdf.pdf_array_len(widths), 256) if mupdf.pdf_is_array(widths) else 0
        self._glyphs = {c: Glyph(c, 0.0) for c in range(256)}
        for i in range(n):
            if 0 <= first + i < 256:
                w = int(mupdf.pdf_array_get_real(widths, i) * m[0] * 1000)          # całe tysięczne, jak w MuPDF
                self._glyphs[first + i] = Glyph(first + i, w / 1000.0)
        box = get(obj, "FontBBox")
        ys = [mupdf.pdf_array_get_real(box, i) * m[3] for i in (1, 3)] if mupdf.pdf_is_array(box) else [0, 0]
        self.ascent, self.descent = (max(ys), min(ys)) if max(ys) > min(ys) else (0.8, -0.2)
        self._to_unicode = None
        tu = get(obj, "ToUnicode")
        if mupdf.pdf_is_stream(tu):
            try:
                self._to_unicode = mupdf.ll_pdf_load_embedded_cmap(pdf.m_internal, tu.m_internal)
            except Exception:
                pass

    def codes(self, data: bytes) -> "list[tuple[int, int]]":
        """[(kod, liczba bajtów)]"""
        if not self.composite:
            return [(c, 1) for c in data]
        if self._lengths is None:
            return [(data[i] << 8 | data[i + 1], 2) for i in range(0, len(data) - 1, 2)]
        out, i, n = [], 0, len(data)
        while i < n:
            k = self._lengths[data[i]]
            if i + k > n:
                break
            out.append((int.from_bytes(data[i:i + k], "big"), k))
            i += k
        return out

    def glyph(self, code: int) -> Glyph:
        g = self._glyphs.get(code)
        if g is None:
            g = self._glyphs[code] = self._load(code)
        return g

    def _load(self, code: int) -> Glyph:
        fd = self._fd
        if fd.encoding is None:
            return NO_GLYPH
        cid = mupdf.ll_pdf_lookup_cmap(fd.encoding, code)
        if cid < 0:
            return NO_GLYPH
        if fd.wmode:
            v = mupdf.ll_pdf_lookup_vmtx(fd, cid)
            return Glyph(cid, v.w / 1000.0, v.x / 1000.0, v.y / 1000.0)
        return Glyph(cid, mupdf.ll_pdf_lookup_hmtx(fd, cid).w / 1000.0)

    def unicode(self, code: int) -> str:
        if code in self._several:
            return self._several[code]
        if self._to_unicode is not None:
            u = mupdf.ll_pdf_lookup_cmap(self._to_unicode, code)
            if u > 0:
                return _chr(u)
        fd = self._fd
        if fd is not None and fd.cid_to_ucs is not None:
            cid = self.glyph(code).cid
            if 0 <= cid < fd.cid_to_ucs_len:
                u = ctypes.cast(int(fd.cid_to_ucs), ctypes.POINTER(ctypes.c_ushort))[cid]
                if u:
                    return _chr(u)
        return _chr(code) if not self.composite and 32 <= code < 127 else "�"

    # ---- pisanie ----------------------------------------------------------------------------

    def _meant(self) -> "Iterable[int]":
        """Kody dwubajtowe, które mogą coś znaczyć (przegląd wszystkich 65536 trwa)."""
        if self._fd is not None and self._fd.cid_to_ucs is None:
            tu = mupdf.pdf_dict_gets(self.obj, "ToUnicode")
            try:
                if mupdf.pdf_is_stream(tu) and not present(mupdf.pdf_dict_gets(tu, "UseCMap")):
                    found = mapped(mupdf.pdf_load_stream(tu).fz_buffer_extract())
                    if found is not None:
                        return sorted(found)
            except Exception:
                pass
        return range(65536)

    def _reverse(self) -> "dict[str, list[bytes]]":
        if self._codes is None:
            self._codes = {}
            sizes = [(1, range(256))] if not self.composite else \
                [(2, self._meant())] if self._lengths is None else \
                [(1, [b for b in range(256) if self._lengths[b] == 1]),
                 (2, [b << 8 | k for b in range(256) if self._lengths[b] == 2 for k in range(256)])]
            for n, codes in sizes:
                for code in codes:
                    s = self.unicode(code)
                    if s and s != "\ufffd":
                        self._codes.setdefault(s, []).append(code.to_bytes(n, "big"))
        return self._codes

    def _style(self) -> "tuple[bool, bool, bool, bool]":
        """Jaki to krój: (stała szerokość, szeryfy, pogrubiony, pochyły) – według nazwy i opisu w pliku."""
        name = _SUBSET.sub("", self.name, count=1).lower()
        flags, weight = 0, 0.0
        if self.obj is not None:
            for d in (self.obj, mupdf.pdf_array_get(mupdf.pdf_dict_gets(self.obj, "DescendantFonts"), 0)):
                fd = mupdf.pdf_dict_gets(d, "FontDescriptor") if present(d) else None
                if fd is not None and present(fd):
                    flags = mupdf.pdf_to_int(mupdf.pdf_dict_gets(fd, "Flags"))
                    weight = mupdf.pdf_to_real(mupdf.pdf_dict_gets(fd, "FontWeight"))
        bold = any(k in name for k in ("bold", "black", "heavy", "semibd", "demi")) or bool(flags & 0x40000) or weight >= 600
        italic = any(k in name for k in ("italic", "oblique")) or bool(flags & 64)
        fixed = bool(flags & 1) or any(k in name for k in ("courier", "mono", "consolas", "typewriter"))
        serif = "sans" not in name and (bool(flags & 2) or any(k in name for k in _SERIFS))
        return fixed, serif, bold, italic

    def encode(self, ch: str) -> "bytes | None":
        """Kod znaku, który da się tą czcionką napisać: jest w niej jego kształt. (Type3: tylko już użyte znaki – poza tym modułem.)"""
        if self.type3 or self._fd is None:
            return None
        if ch not in self._known:
            self._known[ch] = next((c for s in _SAME.get(ch, ch) for c in self._reverse().get(s, ()) if self.drawn(c, ch)), None)
        return self._known[ch]

    def drawn(self, data: bytes, ch: str) -> bool:
        """Czy ten kod naprawdę coś rysuje (spacja: czy ma szerokość)."""
        code = int.from_bytes(data, "big")
        g = self.glyph(code)
        if g.cid < 0 or g.width <= 0.0 and not self.wmode:
            return False
        gid, empty = self._shape(code)
        if ch.isspace():
            return empty and g.width > 0.02
        return not empty and gid > 0

    def _shape(self, code: int) -> "tuple[int, bool]":
        """(numer glifu, czy jest pusty)"""
        if code not in self._shapes:
            try:
                gid = mupdf.ll_pdf_font_cid_to_gid(self._fd, self.glyph(code).cid)
                there = 0 <= gid < self._fd.font.glyph_count
                r = mupdf.ll_fz_bound_glyph(self._fd.font, gid, _IDENTITY.internal()) if there else None
                self._shapes[code] = gid, r is None or r.x1 - r.x0 < 1e-5 or r.y1 - r.y0 < 1e-5      # MuPDF: 1e-7
            except Exception:
                self._shapes[code] = -1, False
        return self._shapes[code]

    def blank(self, code: int) -> bool:
        """Czy kod, którego znaczenia plik nie podaje, jest zwykłym odstępem."""
        return self._fd is not None and self.glyph(code).cid >= 0 and 0.1 <= self.glyph(code).width <= 1.2 and self._shape(code)[1]

    def text(self, data: bytes) -> str:
        return "".join(self.unicode(c) for c, _ in self.codes(data))


def _chr(u: int) -> str:
    return chr(u) if 0 < u < 0x110000 and not 0xD800 <= u < 0xE000 else "�"
