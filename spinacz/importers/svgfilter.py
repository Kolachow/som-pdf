"""Filtry SVG (cienie, rozmycia, zmiany kolorów) na obrazie RGBA – jedyna część SVG zapisywana jako obraz."""
from __future__ import annotations

import math

from PIL import Image, ImageChops, ImageFilter, ImageMath

from . import svgcss as css

CLEAR = (0, 0, 0, 0)
_LINEAR = [round(255 * (v / 255 / 12.92 if v <= 10 else ((v / 255 + 0.055) / 1.055) ** 2.4)) for v in range(256)]
_SRGB = [round(255 * (v / 255 * 12.92 if v / 255 <= 0.0031308 else 1.055 * (v / 255) ** (1 / 2.4) - 0.055)) for v in range(256)]
_SAME = list(range(256))


class Unsupported(Exception):
    pass


def _space(im: Image.Image, lut: list) -> Image.Image:
    return im.point(lut * 3 + _SAME)


def _pre(im: Image.Image) -> Image.Image:
    return im.convert("RGBa")


def _blur(im, sx: float, sy: float):
    if sx <= 0 and sy <= 0:
        return im
    return _pre(im).filter(ImageFilter.GaussianBlur((min(sx, 300.0), min(sy, 300.0)))).convert("RGBA")


def _offset(im, dx: float, dy: float):
    out = Image.new("RGBA", im.size, CLEAR)
    out.paste(im, (round(dx), round(dy)))
    return out


def _flood(size, style: dict, default="black", prefix="flood"):
    c = css.color(style.get(f"{prefix}-color", default), css.color(style.get("color", "black"))) or (0, 0, 0, 1)
    a = c[3] * css.fraction(style.get(f"{prefix}-opacity"), 1.0)
    return Image.new("RGBA", size, tuple(round(v * 255) for v in (*c[:3], a)))


def _lincomb(parts, k4: float = 0.0):
    """Suma (obraz L, mnożnik) + stała, obcięta do 0–255."""
    total = None
    for im, k in parts:
        if k:
            x = im.convert("F").point(lambda v, k=k: v * k + 0)
            total = x if total is None else ImageMath.lambda_eval(lambda a: a["a"] + a["b"], a=total, b=x)
    if total is None:
        return Image.new("L", parts[0][0].size, max(0, min(255, round(k4 * 255))))
    return total.point(lambda v: v * 1 + (k4 * 255 + 0.5)).convert("L")


def _composite(a, b, op: str, k=(0, 0, 0, 0)):
    if op == "over":
        return Image.alpha_composite(b, a)
    pa, pb = _pre(a).split(), _pre(b).split()
    ia, ib = ImageChops.invert(pa[3]), ImageChops.invert(pb[3])
    out = []
    for x, y in zip(pa, pb):
        if op == "in":
            z = ImageChops.multiply(x, pb[3])
        elif op == "out":
            z = ImageChops.multiply(x, ib)
        elif op == "atop":
            z = ImageChops.add(ImageChops.multiply(x, pb[3]), ImageChops.multiply(y, ia))
        elif op == "xor":
            z = ImageChops.add(ImageChops.multiply(x, ib), ImageChops.multiply(y, ia))
        elif op == "lighter":
            z = ImageChops.add(x, y)
        elif op == "arithmetic":
            z = _lincomb([(ImageChops.multiply(x, y), k[0]), (x, k[1]), (y, k[2])], k[3])
        else:
            raise Unsupported(op)
        out.append(z)
    if op == "arithmetic":                                 # kolor nie może przekroczyć krycia
        out = [ImageChops.darker(c, out[3]) for c in out[:3]] + [out[3]]
    return Image.merge("RGBa", out).convert("RGBA")


def _blend(a, b, mode: str):
    if mode == "normal":
        return Image.alpha_composite(b, a)
    fn = {"multiply": ImageChops.multiply, "screen": ImageChops.screen, "darken": ImageChops.darker,
          "lighten": ImageChops.lighter, "overlay": ImageChops.overlay, "hard-light": ImageChops.hard_light,
          "soft-light": ImageChops.soft_light, "difference": ImageChops.difference}.get(mode)
    if fn is None:
        raise Unsupported(mode)
    mixed = fn(a.convert("RGB"), b.convert("RGB"))
    both = ImageChops.multiply(a.getchannel("A"), b.getchannel("A"))
    base = Image.alpha_composite(b, a)
    mixed.putalpha(255)
    return Image.composite(mixed, base, both) if both.getbbox() else base


def _matrix(im, rows):
    ch = im.split()
    return Image.merge("RGBA", [_lincomb(list(zip(ch, r[:4])), r[4]) for r in rows])


def _color_matrix(im, kind: str, values: list):
    if kind == "matrix":
        if len(values) != 20:
            return im
        return _matrix(im, [values[i:i + 5] for i in range(0, 20, 5)])
    if kind == "luminanceToAlpha":
        return _matrix(im, [[0] * 5] * 3 + [[0.2125, 0.7154, 0.0721, 0, 0]])
    lum = (0.213, 0.715, 0.072)
    if kind == "saturate":
        s = values[0] if values else 1.0
        rows = [[lum[j] * (1 - s) + (s if i == j else 0) for j in range(3)] + [0, 0] for i in range(3)]
    else:                                                  # hueRotate
        a = math.radians(values[0] if values else 0.0)
        c, s = math.cos(a), math.sin(a)
        k = ((-0.213, -0.715, 0.928), (0.143, 0.140, -0.283), (-0.787, 0.715, 0.072))
        rows = [[lum[j] + c * ((i == j) - lum[j]) + s * k[i][j] for j in range(3)] + [0, 0] for i in range(3)]
    return _matrix(im, rows + [[0, 0, 0, 1, 0]])


def _transfer(im, el):
    ch = list(im.split())
    for f in el:
        i = {"feFuncR": 0, "feFuncG": 1, "feFuncB": 2, "feFuncA": 3}.get(css.local(f.tag))
        if i is None:
            continue
        kind = f.get("type", "identity")
        table = css.lengths(f.get("tableValues") or "")
        num = {k: css.number(f.get(k), d) for k, d in (("slope", 1), ("intercept", 0), ("amplitude", 1), ("exponent", 1),
                                                        ("offset", 0))}
        lut = []
        for v in range(256):
            c = v / 255
            if kind == "linear":
                c = num["slope"] * c + num["intercept"]
            elif kind == "gamma":
                c = num["amplitude"] * c ** num["exponent"] + num["offset"]
            elif kind == "discrete" and table:
                c = table[min(len(table) - 1, int(c * len(table)))]
            elif kind == "table" and table:
                n = len(table) - 1
                j = min(n, int(c * n)) if n else 0
                c = table[j] + (table[min(n, j + 1)] - table[j]) * (c * n - j) if n else table[0]
            lut.append(max(0, min(255, round(c * 255))))
        ch[i] = ch[i].point(lut)
    return Image.merge("RGBA", ch)


def _morphology(im, el, sx, sy):
    r = css.lengths(el.get("radius") or "0")
    rx, ry = (r[0], r[-1]) if r else (0, 0)
    n = round(max(rx * sx, ry * sy))
    if n <= 0:
        return im
    if n > 40:
        raise Unsupported("morphology")
    cls = ImageFilter.MaxFilter if el.get("operator") == "dilate" else ImageFilter.MinFilter
    return Image.merge("RGBa", [c.filter(cls(2 * n + 1)) for c in _pre(im).split()]).convert("RGBA")


def pair(text) -> "tuple[float, float]":
    v = css.lengths(text or "0")
    return (v[0], v[1] if len(v) > 1 else v[0]) if v else (0.0, 0.0)


def run(source: Image.Image, primitives: list, sx: float, sy: float, unit, style_of, origin=(0.0, 0.0),
        box=None) -> Image.Image:
    """primitives – elementy fe*; sx, sy – piksele na jednostkę; unit – (w, h) elementu dla objectBoundingBox albo None;
    origin – lewy górny róg obrazu w jednostkach użytkownika; box – prostokąt elementu."""
    size = source.size
    results: dict = {}
    last = source
    ux, uy = unit or (1.0, 1.0)

    def region(el):
        """Obszar kroku (x, y, width, height) w pikselach albo None = cały obraz."""
        if not any(el.get(n) for n in ("x", "y", "width", "height")):
            return None
        bx, by = (box[0], box[1]) if unit and box else (0.0, 0.0)
        vals = []
        for name, u, b, o, s, whole in (("x", ux, bx, origin[0], sx, size[0]), ("y", uy, by, origin[1], sy, size[1])):
            v = css.length(el.get(name), 0.0, 16.0, None) if el.get(name) and "%" not in el.get(name) else None
            vals.append(0.0 if v is None else (v * u + b - o) * s)
        for name, u, s, start, whole in (("width", ux, sx, vals[0], size[0]), ("height", uy, sy, vals[1], size[1])):
            v = css.length(el.get(name), 0.0, 16.0, None) if el.get(name) and "%" not in el.get(name) else None
            vals.append(float(whole) if v is None else start + v * u * s)
        out = [round(min(1e6, max(-1e6, v))) for v in vals]
        return (max(0, out[0]), max(0, out[1]), min(size[0], out[2]), min(size[1], out[3]))

    def get(name):
        if not name:
            return last
        if name == "SourceGraphic":
            return source
        if name == "SourceAlpha":
            black = Image.new("RGBA", size, (0, 0, 0, 255))
            black.putalpha(source.getchannel("A"))
            return black
        if name in results:
            return results[name]
        if name in ("BackgroundImage", "BackgroundAlpha"):
            return Image.new("RGBA", size, CLEAR)
        return last

    for el in primitives:
        tag = css.local(el.tag)
        if not tag.startswith("fe"):
            continue
        st = style_of(el)
        linear = st.get("color-interpolation-filters") != "sRGB" and tag not in ("feOffset", "feFlood", "feMorphology")
        conv = (lambda im: _space(im, _LINEAR)) if linear else (lambda im: im)
        a = conv(get(el.get("in")))
        if tag == "feGaussianBlur":
            x, y = pair(el.get("stdDeviation"))
            out = _blur(a, x * ux * sx, y * uy * sy)
        elif tag == "feOffset":
            out = _offset(a, css.number(el.get("dx"), 0) * ux * sx, css.number(el.get("dy"), 0) * uy * sy)
        elif tag == "feFlood":
            out = _flood(size, st)
        elif tag == "feDropShadow":
            x, y = pair(el.get("stdDeviation") or "2")
            shadow = _composite(conv(_flood(size, st)), a, "in")
            shadow = _offset(_blur(shadow, x * ux * sx, y * uy * sy), css.number(el.get("dx"), 2) * ux * sx,
                             css.number(el.get("dy"), 2) * uy * sy)
            out = Image.alpha_composite(shadow, a)
        elif tag == "feMerge":
            out = Image.new("RGBA", size, CLEAR)
            for n in el:
                if css.local(n.tag) == "feMergeNode":
                    out = Image.alpha_composite(out, conv(get(n.get("in"))))
        elif tag == "feComposite":
            out = _composite(a, conv(get(el.get("in2"))), el.get("operator", "over"),
                             [css.number(el.get(f"k{i}"), 0) for i in range(1, 5)])
        elif tag == "feBlend":
            out = _blend(a, conv(get(el.get("in2"))), el.get("mode", "normal"))
        elif tag == "feColorMatrix":
            out = _color_matrix(a, el.get("type", "matrix"), css.lengths(el.get("values") or ""))
        elif tag == "feComponentTransfer":
            out = _transfer(a, el)
        elif tag == "feMorphology":
            out = _morphology(a, el, sx, sy)
        else:
            raise Unsupported(tag)
        if linear:
            out = _space(out, _SRGB)
        area = region(el)
        if area is not None:
            cut = Image.new("RGBA", size, CLEAR)
            if area[2] > area[0] and area[3] > area[1]:
                cut.paste(out.crop(area), area[:2])
            out = cut
        last = out
        if el.get("result"):
            results[el.get("result")] = out
    return last
