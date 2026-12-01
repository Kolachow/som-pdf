"""Formaty plików, które można dodać, i ich zamiana na PDF.

Każdy plik spoza PDF zamienia się przy dodawaniu na strony PDF – dalej program zna już tylko PDF. Zamianę wykonuje
osobny proces (worker.py): uszkodzony plik nie wyłącza programu, a „Anuluj” działa od razu. Ten moduł jest lekki
(bez Qt, PyMuPDF i Pillow) – wczytuje się przy starcie programu.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass
from typing import Callable

HEAD = 4096                               # tyle bajtów wystarcza do rozpoznania zawartości


@dataclass(frozen=True)
class Format:
    id: str
    exts: tuple[str, ...]
    sniff: Callable[[bytes], bool]
    handler: str = ""                     # moduł w spinacz.importers z funkcją convert(path, fmt); "" = PDF
    timeout: float = 1800.0               # sekundy na zamianę jednego pliku (duży skan trwa minuty – jest „Anuluj”)


class ConvertError(Exception):
    """Zamiana się nie udała. code: damaged | unsupported | too_big | too_many | memory | timeout | crashed"""

    def __init__(self, code: str, detail: str = "") -> None:
        super().__init__(code, detail)
        self.code, self.detail = code, detail


@dataclass(frozen=True)
class Converted:
    pdf: bytes
    notes: tuple[str, ...] = ()           # uwagi dla użytkownika: klucze pdfcore.NOTE_TEXTS


_BMP = re.compile(rb"BM.{4}\0\0\0\0", re.S)
_PCX = re.compile(rb"\x0a[\0\2-\5][\0\1][\1\2\4\x08].{60}\0", re.S)
_SVG = re.compile(rb"<(?:\w+:)?svg[\s>]|<\0s\0v\0g\0")
_PDF = re.compile(rb"%PDF-|%!PS-Adobe-\d\.\d PDF-\d")        # drugi nagłówek: stary zapis PDF
_PS = re.compile(rb"[\x04\0\t\r\n\f ]{0,32}%!(?!/|PS-Adobe-\d\.\d PDF-)|\xc5\xd0\xd3\xc6")
# polecenia PCL: reset, zmiana języka, parametry (np. ESC&l2A, ESC(s3T, ESC*p100X); nagłówek PCL XL
PCL_ESC = re.compile(rb"\x1b(?:E|%-?\d+[ABX]|[&*()][a-z]?-?\d*[A-Z@])|[)(] HP-PCL XL")
_PCL = re.compile(rb"[\0\t\r\n\f ]{0,32}(?:" + PCL_ESC.pattern + rb")")
_AVIF = re.compile(rb"....ftyp(avif|avis|.{4,60}avif)", re.S)

FORMATS: tuple[Format, ...] = (
    Format("pdf", (".pdf",), lambda h: bool(_PDF.search(h[:1024]))),
    Format("png", (".png",), lambda h: h.startswith(b"\x89PNG\r\n\x1a\n"), "raster"),
    Format("jpeg", (".jpg", ".jpeg"), lambda h: h.startswith(b"\xff\xd8\xff"), "raster"),
    Format("bmp", (".bmp",), lambda h: bool(_BMP.match(h)), "raster"),
    Format("gif", (".gif",), lambda h: h[:6] in (b"GIF87a", b"GIF89a"), "raster"),
    Format("tiff", (".tif", ".tiff"), lambda h: h[:4] in (b"II*\0", b"MM\0*", b"II+\0", b"MM\0+"), "raster"),
    Format("webp", (".webp",), lambda h: h[:4] == b"RIFF" and h[8:12] == b"WEBP", "raster"),
    Format("avif", (".avif",), lambda h: bool(_AVIF.match(h)), "raster"),
    Format("psd", (".psd", ".psb"), lambda h: h[:6] in (b"8BPS\0\1", b"8BPS\0\2"), "raster"),
    Format("pcx", (".pcx", ".dcx"), lambda h: h[:4] == b"\xb1\x68\xde\x3a" or bool(_PCX.match(h)), "raster"),
    Format("eps", (".eps", ".epsf", ".ps"), lambda h: bool(_PS.match(h)), "ghost", 120.0),
    Format("pcl", (".pcl", ".pxl", ".prn"), lambda h: bool(_PCL.match(h)), "ghost", 120.0),
    Format("svg", (".svg", ".svgz"), lambda h: bool(_SVG.search(h)) and b"<html" not in h[:500].lower(), "svg", 180.0),
)

BY_ID = {f.id: f for f in FORMATS}
BY_EXT = {e: f for f in FORMATS for e in f.exts}
PDF_EXTS = frozenset(BY_ID["pdf"].exts)
IMAGE_EXTS = frozenset(BY_EXT) - PDF_EXTS
PATTERNS = " ".join(f"*{e}" for f in FORMATS for e in f.exts)


def by_extension(path: str) -> "Format | None":
    return BY_EXT.get(os.path.splitext(path)[1].lower())


def detect(path: str) -> "Format | None":
    """Format według zawartości pliku; gdy zawartość nic nie mówi – według rozszerzenia."""
    try:
        with open(path, "rb") as fh:
            head = fh.read(HEAD)
    except OSError:
        head = b""
    return next((f for f in FORMATS if f.sniff(head)), None) or by_extension(path)


def convert(path: str, fmt: Format) -> Converted:
    """Zamiana w bieżącym procesie (w programie robi to proces pomocniczy – service.ConvertService)."""
    import importlib
    return importlib.import_module("." + fmt.handler, __name__).convert(path, fmt)
