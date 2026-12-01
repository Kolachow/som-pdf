"""Kolor zapisany w pliku ↔ kolor na ekranie (#RRGGBB)."""
from __future__ import annotations

from pymupdf import mupdf

from . import lexer
from .dom import NativeColor
from .resources import lookup

_DEVICE = {"g": mupdf.fz_device_gray, "rg": mupdf.fz_device_rgb, "k": mupdf.fz_device_cmyk,
           "DeviceGray": mupdf.fz_device_gray, "DeviceRGB": mupdf.fz_device_rgb, "DeviceCMYK": mupdf.fz_device_cmyk}


def _hex(values) -> str:
    return "#" + "".join(f"{int(min(1.0, max(0.0, v)) * 255 + 0.5):02X}" for v in values)


def rgb(color: NativeColor, res: tuple = ()) -> "str | None":
    """Kolor na ekranie; None, gdy to wzór albo kolor, którego nie da się tak pokazać."""
    try:
        ops = list(lexer.operators(color.code))
        last = ops[-1]
        values = [float(v) for v in last.args if isinstance(v, (int, float)) and not isinstance(v, bool)]
        space = last.name.lower() if last.name.lower() in _DEVICE else str(ops[0].args[-1])
        if space in _DEVICE:
            cs = _DEVICE[space]()
        else:
            obj = lookup(res, "ColorSpace", space)
            cs = mupdf.pdf_load_colorspace(obj) if obj is not None else None
        n = mupdf.fz_colorspace_n(cs) if cs is not None else 0
        if not 1 <= n <= 4 or len(values) != n:
            return None
        if space in ("g", "rg", "DeviceGray", "DeviceRGB"):
            return _hex(values if n == 3 else values * 3)
        out = mupdf.fz_convert_color(cs, values, mupdf.fz_device_rgb(), mupdf.FzColorspace(), mupdf.FzColorParams())[:3]
        return _hex(out)
    except Exception:                                       # plik może mieć dowolnie uszkodzone przestrzenie barw
        return None


def patterned(color: NativeColor, res: tuple = ()) -> bool:
    """Czy to wzór (także gradient) albo kolor nieznany – taki nie przesuwa się razem z obiektem."""
    try:
        first = next(iter(lexer.operators(color.code)))
        if first.name.lower() != "cs":
            return False
        space = str(first.args[-1])
        obj = lookup(res, "ColorSpace", space)
        if obj is not None:
            space = mupdf.pdf_to_name(mupdf.pdf_array_get(obj, 0) if mupdf.pdf_is_array(obj) else obj)
        return space == "Pattern"
    except Exception:
        return True


def native(color: str, like: NativeColor, stroke: bool) -> NativeColor:
    """Kolor z ekranu zapisany w przestrzeni dotychczasowego (szarość, CMYK), a gdy się nie da – w RGB."""
    r, g, b = (int(color[i:i + 2], 16) / 255 for i in (1, 3, 5))
    if like.space == "DeviceGray" and r == g == b:
        v, op = (r,), "g"
    elif like.space == "DeviceCMYK":
        k = 1 - max(r, g, b)
        v, op = (*((1 - x - k) / (1 - k) if k < 1 else 0.0 for x in (r, g, b)), k), "k"
    else:
        v, op = (r, g, b), "rg"
    text = " ".join(f"{x:.4f}".rstrip("0").rstrip(".") for x in v)
    return NativeColor(f"{text} {op.upper() if stroke else op}".encode("ascii"))
