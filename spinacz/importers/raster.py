"""Obrazy rastrowe → PDF: jedna strona na obraz (TIFF – wszystkie strony), rozmiar z DPI, oryginalne dane bez
ponownej kompresji, gdy tylko się da."""
from __future__ import annotations

import io
import sys

from . import Converted, ConvertError, Format

# Największy dłuższy bok strony powstałej ze zdjęcia (w punktach, A4 = 842).
PAGE_LONG_SIDE = 842.0
PAGE_MIN_SIDE = 72.0
MAX_BYTES = 1_000_000_000              # obraz po rozpakowaniu
MAX_PAGES = 500
DPI_DEFAULT = 96.0                     # jak MuPDF, gdy plik nie podaje rozdzielczości
_PIL_FORMATS = {"pcx": ("PCX", "DCX"), "webp": ("WEBP",), "avif": ("AVIF",)}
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


def _animated_gif(path: str) -> bool:
    try:
        from PIL import Image
        with Image.open(path, formats=("GIF",)) as im:
            return getattr(im, "n_frames", 1) > 1
    except Exception:
        return False


def _jpeg_rotation(path: str) -> "int | None":
    try:
        from PIL import Image
        with Image.open(path) as im:
            if (im.format or "").upper() == "JPEG":
                return _JPEG_ROT.get(im.getexif().get(0x0112, 1) or 1)
    except Exception:
        pass
    return None


def check_size(width: int, height: int, size: int) -> None:
    if width > 65500 or height > 65500 or size > MAX_BYTES:
        raise ConvertError("too_big", f"{width}×{height}")


def eight_bits(im):
    """(obraz z 8 bitami na kolor, czy zmniejszono głębię). Pillow przy zwykłej zamianie obcina wartości zamiast je przeliczyć."""
    if im.mode.startswith("I"):
        top = 65535 if im.mode != "I" or im.getextrema()[1] > 255 else 255
        return im.convert("F").point(lambda v, k=255 / top: v * k + 0.5).convert("L"), top > 255
    return im, False


def _add_page(out, im, dpi, alpha=None, icc: "bytes | None" = None, lossy: bool = False) -> None:
    """Strona z obrazem Pillow. Bezstratnie; obraz, który był już skompresowany stratnie – JPEG (inaczej rósłby
    kilkanaście razy). dpi – liczba, para (poziomo, pionowo) albo None."""
    im, _ = eight_bits(im)
    if im.mode in ("RGBA", "LA", "PA") or "transparency" in im.info:
        im = im.convert("RGBA")
        alpha = im.getchannel("A")
        im = im.convert("RGB")
    if alpha is not None and alpha.getextrema() == (255, 255):
        alpha = None
    if im.mode not in ("1", "L", "P", "RGB", "CMYK"):
        im = im.convert("RGB")
    kw = {"icc_profile": icc} if icc else {}
    buf = io.BytesIO()
    if im.mode == "CMYK":
        im.save(buf, "TIFF", compression="tiff_lzw", **kw)
    elif lossy and im.mode in ("L", "RGB") and im.width * im.height > 250_000:
        im.save(buf, "JPEG", quality=95, subsampling=0, **kw)
    else:
        im.save(buf, "PNG", **kw)
    dx, dy = dpi if isinstance(dpi, tuple) else (dpi, dpi)
    if not dx or not dy or not (10 <= dx <= 10000 and 10 <= dy <= 10000):
        dx = dy = DPI_DEFAULT
    w, h = page_size(im.width * 72 / dx, im.height * 72 / dy)
    page = out.new_page(width=w, height=h)
    mask = None
    if alpha is not None:
        m = io.BytesIO()
        alpha.convert("L").save(m, "PNG")
        mask = m.getvalue()
    xref = page.insert_image(page.rect, stream=buf.getvalue(), mask=mask)
    if mask is not None:                                   # PDF wymaga tu DeviceGray; MuPDF wpisuje profil i inne programy
        kind, value = out.xref_get_key(xref, "SMask")      # nie pokazują wtedy obrazu
        if kind == "xref":
            out.xref_set_key(int(value.split()[0]), "ColorSpace", "/DeviceGray")


def _pillow(out, path: str, fmt: Format) -> list[str]:
    from PIL import Image, ImageOps
    Image.MAX_IMAGE_PIXELS = None                          # własny limit: check_size
    notes: list[str] = []
    with open(path, "rb") as fh:
        head = fh.read(65536)
    with Image.open(path, formats=_PIL_FORMATS[fmt.id]) as im:
        frames = getattr(im, "n_frames", 1)
        if fmt.id == "pcx":
            if frames > MAX_PAGES:
                raise ConvertError("too_many", str(frames))
        elif frames > 1:
            notes.append("animation")
            frames = 1
        if fmt.id == "avif":
            i = head.find(b"colrnclx")
            if i >= 0 and head[i + 10:i + 12] in (b"\0\x10", b"\0\x12"):            # PQ, HLG
                notes.append("hdr")
        for k in range(frames):
            im.seek(k)
            check_size(im.width, im.height, im.width * im.height * len(im.getbands()))
            dpi = im.info.get("dpi")
            x = (float(dpi[0]), float(dpi[1])) if dpi else None
            if fmt.id != "pcx":
                x = x and x[0]
            elif x and (x[0] in (im.width, im.height) or x[1] in (im.width, im.height)):
                x = None                                   # stare programy wpisywały tu rozmiar ekranu
            icc = im.info.get("icc_profile")
            page = im.copy() if fmt.id == "pcx" else ImageOps.exif_transpose(im)
            lossy = fmt.id == "avif" or (fmt.id == "webp" and b"VP8L" not in head[:4096])
            _add_page(out, page, x, icc=icc, lossy=lossy)
    return notes


def _psd(out, path: str) -> list[str]:
    from . import psd
    p = psd.read(path, check_size)
    _add_page(out, p.image, p.dpi, p.alpha, p.icc)
    return p.notes


def convert(path: str, fmt: "Format | None" = None) -> Converted:
    """Zamienia obraz (także wielostronicowy TIFF) na PDF w pamięci."""
    import pymupdf as fitz
    out = fitz.open()
    try:
        if fmt is not None and (fmt.id == "psd" or fmt.id in _PIL_FORMATS):
            notes = _psd(out, path) if fmt.id == "psd" else _pillow(out, path, fmt)
            return Converted(out.tobytes(garbage=3, deflate=True), tuple(notes))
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
        return Converted(out.tobytes(garbage=3, deflate=True), ("animation",) if _animated_gif(path) else ())
    finally:
        out.close()
