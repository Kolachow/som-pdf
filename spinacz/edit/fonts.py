"""Czcionki PDF: podział napisu na kody, szerokości i znaki – te same dane, z których korzysta silnik rysujący (MuPDF).

Wywołania niskiego poziomu MuPDF nie sprawdzają argumentów (zły obiekt wyłącza proces), więc każdy jest najpierw
sprawdzany; moduł ma działać w procesie pomocniczym.
"""
from __future__ import annotations

import ctypes
import re
from typing import NamedTuple

from pymupdf import mupdf

from .resources import present

_RANGES = re.compile(rb"begincodespacerange(.*?)endcodespacerange", re.S)
_HEX = re.compile(rb"<([0-9A-Fa-f\s]*)>")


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


def codespace(data: bytes) -> "list[int] | None":
    """Długość kodu według pierwszego bajtu – z osadzonej CMap; None, gdy nie podaje zakresów."""
    ranges = []
    for block in _RANGES.findall(data):
        values = [bytes.fromhex(re.sub(rb"\s", b"", h).decode("ascii").ljust(2, "0")) for h in _HEX.findall(block)
                  if len(re.sub(rb"\s", b"", h)) % 2 == 0]
        ranges += [(a, b) for a, b in zip(values[::2], values[1::2]) if a and len(a) == len(b) <= 4]
    if not ranges:
        return None
    lengths = [min(len(a) for a, _ in ranges)] * 256
    for a, b in sorted(ranges, key=lambda r: -len(r[0])):
        lengths[a[0]:b[0] + 1] = [len(a)] * (b[0] - a[0] + 1)
    return lengths


class PdfFont:
    """Jedna czcionka z zasobów strony. Uszkodzona dostaje zamiennik, tak jak przy rysowaniu."""

    def __init__(self, pdf, obj) -> None:
        """obj – słownik czcionki; None = nie ma jej w zasobach strony."""
        if obj is None:
            self._substitute(pdf)
            return
        self.obj = obj
        self.subtype = mupdf.pdf_to_name(mupdf.pdf_dict_gets(obj, "Subtype"))
        self.name = mupdf.pdf_to_name(mupdf.pdf_dict_gets(obj, "BaseFont"))
        known = self.subtype in ("Type0", "Type1", "MMType1", "TrueType", "Type3")
        procs, descendants = (present(mupdf.pdf_dict_gets(obj, k)) for k in ("CharProcs", "DescendantFonts"))
        self.type3 = self.subtype == "Type3" or not known and procs              # nieznany rodzaj – tak zgaduje MuPDF
        self.composite = self.subtype == "Type0" or not known and not procs and descendants
        self._glyphs: dict[int, Glyph] = {}
        self._lengths: "list[int] | None" = None
        self._fd = None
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

    def text(self, data: bytes) -> str:
        return "".join(self.unicode(c) for c, _ in self.codes(data))


def _chr(u: int) -> str:
    return chr(u) if 0 < u < 0x110000 and not 0xD800 <= u < 0xE000 else "�"
