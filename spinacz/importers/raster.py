"""Obrazy rastrowe → PDF: jedna strona na obraz (TIFF – wszystkie strony), rozmiar z DPI, oryginalne dane bez
ponownej kompresji, gdy tylko się da."""
from __future__ import annotations

import io
import sys

from . import Converted, Format

# Największy dłuższy bok strony powstałej ze zdjęcia (w punktach, A4 = 842).
PAGE_LONG_SIDE = 842.0
PAGE_MIN_SIDE = 72.0
_JPEG_ROT = {3: 180, 6: 270, 8: 90}   # orientacja EXIF -> obrót przy wstawianiu (bez ponownej kompresji)


def _log(msg: str) -> None:
    try:
        if sys.stderr:
            sys.stderr.write(msg + "\n")
    except Exception:
        pass


def page_size(w: float, h: float) -> tuple[float, float]:
    long_side = max(w, h, 1e-3)
    if long_side > 1.4 * PAGE_LONG_SIDE:
        k = PAGE_LONG_SIDE / long_side
    elif long_side < PAGE_MIN_SIDE:
        k = PAGE_MIN_SIDE / long_side
    else:
        k = 1.0
    return w * k, h * k


def _prepared(path: str) -> "tuple[bytes, str] | None":
    """Obraz po korekcie orientacji EXIF (z zachowaniem DPI i przezroczystości) albo pierwsza
    klatka GIF-a. Zwraca (bajty, typ) lub None, gdy plik można wstawić bez zmian."""
    try:
        from PIL import Image, ImageOps
    except Exception:
        return None
    try:
        with Image.open(path) as im:
            is_gif = (im.format or "").upper() == "GIF"
            if not is_gif and getattr(im, "n_frames", 1) > 1:
                return None          # wielostronicowy TIFF – obsługuje MuPDF
            orientation = im.getexif().get(0x0112, 1) or 1
            if orientation == 1 and not is_gif:
                return None
            dpi = im.info.get("dpi")
            if is_gif:
                im.seek(0)
                fixed = im.convert("RGBA")
            else:
                fixed = ImageOps.exif_transpose(im)
            if dpi and orientation in (5, 6, 7, 8):
                dpi = (dpi[1], dpi[0])
            kw = {"dpi": tuple(max(1, round(v)) for v in dpi)} if dpi else {}
            buf = io.BytesIO()
            has_alpha = fixed.mode in ("RGBA", "LA", "P", "PA") or "transparency" in fixed.info
            if has_alpha or (im.format or "").upper() == "PNG":
                if fixed.mode == "P":
                    fixed = fixed.convert("RGBA")
                fixed.save(buf, "PNG", **kw)
                return buf.getvalue(), "png"
            if fixed.mode not in ("RGB", "L", "CMYK"):
                fixed = fixed.convert("RGB")
            fixed.save(buf, "JPEG", quality=95, subsampling=0, **kw)
            return buf.getvalue(), "jpg"
    except Exception as exc:
        _log(f"raster {path}: {exc!r}")
        return None


def _jpeg_rotation(path: str) -> "int | None":
    try:
        from PIL import Image
        with Image.open(path) as im:
            if (im.format or "").upper() == "JPEG":
                return _JPEG_ROT.get(im.getexif().get(0x0112, 1) or 1)
    except Exception:
        pass
    return None


def convert(path: str, fmt: "Format | None" = None) -> Converted:
    """Zamienia obraz (także wielostronicowy TIFF) na PDF w pamięci."""
    import pymupdf as fitz
    out = fitz.open()
    try:
        rot = _jpeg_rotation(path)
        if rot is not None:
            # zdjęcie z telefonu: oryginalne bajty JPEG + obrót w PDF (bez utraty jakości)
            with fitz.open(path) as img:
                r = img[0].rect        # MuPDF uwzględnia DPI i zamienia wymiary dla orientacji 5–8
            w, h = page_size(r.width, r.height)
            out.new_page(width=w, height=h).insert_image(fitz.Rect(0, 0, w, h), filename=path, rotate=rot)
            return Converted(out.tobytes(garbage=3, deflate=True))
        prepared = _prepared(path)
        with (fitz.open(*prepared[::-1]) if prepared else fitz.open(path)) as img:
            if img.page_count == 1:
                r = img[0].rect
                w, h = page_size(r.width, r.height)
                page = out.new_page(width=w, height=h)
                page.insert_image(page.rect, **({"stream": prepared[0]} if prepared else {"filename": path}))
            else:
                with fitz.open("pdf", img.convert_to_pdf()) as src:
                    for i in range(src.page_count):
                        r = src[i].rect
                        w, h = page_size(r.width, r.height)
                        page = out.new_page(width=w, height=h)
                        page.show_pdf_page(page.rect, src, i)
        return Converted(out.tobytes(garbage=3, deflate=True))
    finally:
        out.close()
