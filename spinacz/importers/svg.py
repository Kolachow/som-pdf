"""SVG → PDF. Wszystko zostaje wektorem: krzywe jako krzywe Béziera, przycięcia, gradienty, wzory, maski i przezroczystość
jako obiekty PDF, tekst jako tekst (svgtext). Obrazem stają się tylko filtry (svgfilter). Plik nie sięga na zewnątrz:
żadne odwołanie do innego pliku ani adresu nie jest odczytywane."""
from __future__ import annotations

import base64
import gzip
import io
import math
import re
import urllib.parse
import xml.etree.ElementTree as ET
import zlib

import pymupdf as fitz

from . import Converted, ConvertError, Format
from . import svgcss as css
from . import svgpath as geo
from .raster import _add_page, check_size, eight_bits, page_size
from .svgpath import ID, num

MAX_XML = 200_000_000                        # rozpakowany plik
MAX_DRAWN = 400_000                          # narysowane elementy (z powtórzeniami przez <use>)
MAX_DEPTH = 100
MAX_PAGE = 14_400.0                          # największy bok strony PDF
FILTER_DPI = 300
FILTER_SIDE = 3000
XLINK = "{http://www.w3.org/1999/xlink}href"
SHAPES = frozenset("path rect circle ellipse line polyline polygon".split())
CONTAINERS = frozenset(("g", "a", "svg", "switch"))
BLEND = {"multiply": "Multiply", "screen": "Screen", "overlay": "Overlay", "darken": "Darken", "lighten": "Lighten",
         "color-dodge": "ColorDodge", "color-burn": "ColorBurn", "hard-light": "HardLight", "soft-light": "SoftLight",
         "difference": "Difference", "exclusion": "Exclusion", "hue": "Hue", "saturation": "Saturation", "color": "Color",
         "luminosity": "Luminosity"}


FAR = 50_000.0
_CSS_SHAPE = re.compile(r"\s*(inset|circle|ellipse|polygon|path|rect|xywh)\(")


class Canvas:
    """Jeden strumień treści (strona, formularz, kafelek wzoru) z własnymi zasobami.

    off – przesunięcie dodawane do współrzędnych. Przy dużych przesunięciach (mapy, rysunki CAD) w strumieniu zostaje
    sama skala z obrotem: czytniki PDF liczą w pojedynczej precyzji i gubiłyby szczegóły.
    """

    def __init__(self, outer=ID, off=(0.0, 0.0)) -> None:
        self.ops: list[str] = []
        self.res: dict[str, dict[str, int]] = {}
        self.ctm = ID                                      # względem początku tego strumienia
        self.outer = outer                                 # początek strumienia → strona
        self.off = self.start = off
        self.mask = None                                   # (stan graficzny z maską, ctm) – nałożona maska
        self.stack: list = []

    def name(self, kind: str, xref: int) -> str:
        table = self.res.setdefault(kind, {})
        prefix = {"ExtGState": "G", "XObject": "X", "Pattern": "P", "Shading": "S"}[kind]
        return table.setdefault(f"{prefix}{xref}", xref) and f"/{prefix}{xref}"

    def push(self, m=ID) -> None:
        self.stack.append((self.ctm, self.off, self.mask))
        self.ops.append("q")
        self.cm(m)

    def cm(self, m) -> None:
        if m == ID:
            return
        self.ctm = geo.mul(m, self.ctm)
        e, g = m[4] + self.off[0], m[5] + self.off[1]
        inv = geo.inverse((*m[:4], 0.0, 0.0)) if self.off != (0.0, 0.0) or max(abs(e), abs(g)) > FAR else None
        if inv is None:
            self.ops.append(" ".join(map(num, (*m[:4], e, g))) + " cm")
            self.off = (0.0, 0.0)
            return
        if m[:4] != ID[:4]:
            self.ops.append(" ".join(map(num, (*m[:4], 0.0, 0.0))) + " cm")
        self.off = geo.apply(inv, e, g)

    def pattern(self, m):
        """Macierz gradientu albo wzoru: układ m w bieżącym układzie → początek strumienia."""
        return geo.mul(geo.mul(m, self.ctm), (1, 0, 0, 1, *self.start))

    def path(self, segs) -> str:
        return geo.pdf(segs if self.off == (0.0, 0.0) else geo.moved(segs, (1, 0, 0, 1, *self.off)))

    def rect(self, w: float, h: float) -> str:
        return f"{num(self.off[0])} {num(self.off[1])} {num(w)} {num(h)} re"

    def do(self, xref: int) -> None:
        """Formularz narysowany w bieżącym układzie bez przesunięcia off."""
        if self.off != (0.0, 0.0):
            self.ops.append(f"1 0 0 1 {num(self.off[0])} {num(self.off[1])} cm")
        self.ops.append(self.name("XObject", xref) + " Do")

    def pop(self) -> None:
        self.ops.append("Q")
        self.ctm, self.off, self.mask = self.stack.pop()

    def full(self):
        return geo.mul(self.ctm, self.outer)

    def resources(self) -> str:
        # nazwy posortowane: MuPDF 1.28 sortuje duże słowniki w trakcie przenumerowania obiektów i gubi odwołania
        return "<<" + "".join(f"/{kind}<<" + "".join(f"/{n} {x} 0 R" for n, x in sorted(table.items())) + ">>"
                              for kind, table in self.res.items()) + ">>"

    def data(self) -> bytes:
        return "\n".join(self.ops).encode("latin-1")


class Svg:
    def __init__(self, root, out) -> None:
        self.root, self.out = root, out
        self.notes: set[str] = set()
        self.parents = {c: p for p in root.iter() for c in p}
        self.ids: dict = {}
        self.sheet = css.Sheet()
        for el in root.iter():
            if el.get("id"):
                self.ids.setdefault(el.get("id"), el)
            if css.local(el.tag) == "style" and (el.get("type") or "text/css") == "text/css":
                self.sheet.add("".join(el.itertext()))
        if self.sheet.skipped:
            self.notes.add("svg_partial")
        self.gstates: dict = {}
        self.images: dict = {}
        self.drawn = 0
        self.depth = 0
        self.using: list = []
        self._fonts = None
        self._pages = None
        self.context = None                                # (wypełnienie, obrys) elementu ze znacznikami
        self.viewport = (300.0, 150.0)
        self.nested = 0

    # ------------------------------------------------------------ drobne

    @property
    def fonts(self):
        if self._fonts is None:
            from . import svgtext
            self._fonts = svgtext.Fonts()
        return self._fonts

    @property
    def pages(self):
        if self._pages is None:
            from . import svgtext
            self._pages = svgtext.TextPages(self.out, self.fonts)
        return self._pages

    def style(self, el, parent: dict) -> dict:
        return css.computed(el, css.local(el.tag), parent, self.sheet, self.parents)

    def href(self, el) -> str:
        return (el.get("href") or el.get(XLINK) or "").strip()

    def find(self, ident):
        return self.ids.get(ident) if ident else None

    def ref(self, el):
        h = self.href(el)
        if h.startswith("#"):
            return self.find(h[1:])
        if h and not h.startswith("data:"):
            self.notes.add("svg_external")
        return None

    def target(self, text, tags):
        """Element wskazany przez url(#id); odwołanie na zewnątrz – tylko uwaga."""
        if not text or text == "none":
            return None
        ident = css.url(text)
        if ident == "":
            self.notes.add("svg_external")
        el = self.find(ident)
        return el if el is not None and css.local(el.tag) in tags else None

    def own_style(self, el) -> dict:
        """Styl elementu z definicji (gradient, wzór, maska…) – z dziedziczeniem po jego przodkach."""
        chain = [el]
        while (p := self.parents.get(chain[-1])) is not None and len(chain) < MAX_DEPTH:
            chain.append(p)
        st: dict = {}
        for e in reversed(chain):
            st = self.style(e, st)
        return st

    def len(self, el, name, st, axis="w", default=0.0):
        v = st.get(name) if name in css._GEOMETRY and st.get(name) is not None else el.get(name)
        w, h = self.viewport
        base = {"w": w, "h": h, "d": math.hypot(w, h) / math.sqrt(2)}[axis]
        r = css.length(v, base, st["font-size"], None) if v is not None else None
        return default if r is None else r

    def obj(self, text: str, data: "bytes | None" = None) -> int:
        x = self.out.get_new_xref()
        self.out.update_object(x, text)
        if data is not None:
            self.out.update_stream(x, data)
        return x

    def gstate(self, cv: Canvas, **kw) -> int:
        text = "".join(f"/{k} {v}" for k, v in sorted(kw.items()))
        x = self.gstates.get(text)
        if x is None:
            x = self.gstates[text] = self.obj(f"<</Type/ExtGState{text}>>")
        cv.ops.append(cv.name("ExtGState", x) + " gs")
        return x

    def area(self, ctm) -> "tuple | None":
        """Widoczny obszar w bieżącym układzie – BBox grup i masek."""
        inv = geo.inverse(ctm)
        if inv is None:
            return None
        x0, y0, x1, y1 = geo.rect_bounds(inv, self.visible)
        dx, dy = (x1 - x0) * 0.05 + 1e-6, (y1 - y0) * 0.05 + 1e-6
        return (x0 - dx, y0 - dy, x1 + dx, y1 + dy)

    def form(self, cv: Canvas, box, group="<</S/Transparency/CS/DeviceRGB/I true>>") -> int:
        dx, dy = cv.start
        box = (box[0] + dx, box[1] + dy, box[2] + dx, box[3] + dy)
        return self.obj(f"<</Type/XObject/Subtype/Form/BBox[{' '.join(map(num, box))}]"
                        f"{'/Group' + group if group else ''}/Resources{cv.resources()}>>", cv.data())

    def sub(self, cv: Canvas, draw) -> "int | None":
        """Formularz (grupa przezroczystości) z tym, co narysuje draw(canvas) – w bieżącym układzie."""
        box = self.area(cv.ctm)
        if box is None:
            return None
        inner = Canvas(cv.full(), cv.off)
        visible, self.visible = self.visible, box
        try:
            draw(inner)
        finally:
            self.visible = visible
        return self.form(inner, box)

    def soft_mask(self, cv: Canvas, form: int, kind="Luminosity") -> None:
        """Nakłada maskę. Nowa maska w PDF zastępuje poprzednią, więc poprzednia wchodzi do środka nowej."""
        inv = geo.inverse(cv.ctm)
        box = self.area(cv.ctm)
        if cv.mask is not None and inv is not None and box is not None:
            before, ctm, off = cv.mask
            rel = geo.mul(ctm, inv)                        # układ, w którym nałożono poprzednią maskę → bieżący
            back = geo.inverse(rel)
            if back is not None:
                inner = Canvas(cv.full(), cv.off)
                inner.push(rel)
                inner.ops.append(f"1 0 0 1 {num(inner.off[0] - off[0])} {num(inner.off[1] - off[1])} cm")
                inner.ops.append(inner.name("ExtGState", before) + " gs")
                inner.ops.append(f"1 0 0 1 {num(off[0] - inner.off[0])} {num(off[1] - inner.off[1])} cm")
                inner.cm(back)
                inner.ops.append(f"1 0 0 1 {num(inner.off[0] - cv.off[0])} {num(inner.off[1] - cv.off[1])} cm")
                inner.ops.append(inner.name("XObject", form) + " Do")
                inner.pop()
                form = self.form(inner, box)
        bc = "/BC[0 0 0]" if kind == "Luminosity" else ""
        cv.mask = (self.gstate(cv, SMask=f"<</Type/Mask/S/{kind}/G {form} 0 R{bc}>>"), cv.ctm, cv.off)

    # ------------------------------------------------------------ rysowanie elementów

    def draw(self, el, parent: dict, cv: Canvas) -> None:
        tag = css.local(el.tag)
        if tag not in SHAPES and tag not in CONTAINERS and tag not in ("use", "text", "image"):
            if tag == "foreignObject":
                self.notes.add("svg_partial")
            return
        if self.depth >= MAX_DEPTH:
            self.notes.add("svg_partial")
            return
        self.drawn += 1
        if self.drawn > MAX_DRAWN:
            raise ConvertError("too_big", "svg")
        st = self.style(el, parent)
        if st.get("display") == "none":
            return
        if _CSS_SHAPE.match(st.get("clip-path") or ""):
            self.notes.add("svg_partial")
        if tag in CONTAINERS and tag != "svg" and not len(el):
            return
        self.depth += 1
        try:
            self._effects(el, tag, st, cv)
        finally:
            self.depth -= 1

    def _matrix(self, el, st):
        t = st.get("transform")
        if not t or t == "none":
            return ID
        m = geo.transform(t)
        origin = st.get("transform-origin")
        if origin and m != ID:
            w, h = self.viewport
            words = origin.replace("left", "0").replace("top", "0").replace("right", "100%").replace("bottom", "100%")
            o = words.replace("center", "50%").split()
            ox = css.length(o[0], w, st["font-size"]) or 0.0
            oy = css.length(o[1], h, st["font-size"]) or 0.0 if len(o) > 1 else h / 2 if o[0].endswith("%") else 0.0
            m = geo.mul(geo.mul((1, 0, 0, 1, -ox, -oy), m), (1, 0, 0, 1, ox, oy))
        return m

    def _effects(self, el, tag, st, cv) -> None:
        m = self._matrix(el, st)
        if geo.inverse(m) is None:
            return
        opacity = css.fraction(st.get("opacity"), 1.0) if "opacity" in st else 1.0
        if opacity <= 0:
            return
        clip = self.target(st.get("clip-path"), ("clipPath",))
        mask = self.target(st.get("mask"), ("mask",))
        blend = BLEND.get(st.get("mix-blend-mode", ""))
        filt = self._filter(st)
        cv.push(m)
        try:
            if clip is not None and not self._clip(el, clip, cv):
                return
            leaf = tag in SHAPES or tag == "image"
            simple = mask is None and blend is None and filt is None
            if simple and (opacity >= 1 or leaf and self._single_paint(tag, st)):
                self._content(el, tag, st, cv, opacity)
                return
            if simple and tag == "text":
                self._content(el, tag, st, cv, opacity)
                return
            if mask is not None and not self._mask(el, mask, st, cv):
                return
            form = self.sub(cv, lambda c: self._filtered(el, tag, st, c, filt) if filt is not None
                            else self._content(el, tag, st, c, 1.0))
            if form is None:
                return
            kw = {}
            if opacity < 1:
                kw.update(ca=num(opacity), CA=num(opacity))
            if blend:
                kw["BM"] = "/" + blend
            if kw:
                self.gstate(cv, **kw)
            cv.ops.append(cv.name("XObject", form) + " Do")
        finally:
            cv.pop()

    def _single_paint(self, tag, st) -> bool:
        if tag == "image":
            return True
        fill = css.paint(st.get("fill", "black"), st)[0] != "none"
        stroke = css.paint(st.get("stroke", "none"), st)[0] != "none"
        marks = any(st.get(k, "none") != "none" for k in ("marker-start", "marker-mid", "marker-end"))
        return not (fill and stroke) and not marks

    def _content(self, el, tag, st, cv, alpha) -> None:
        if tag in SHAPES:
            self._shape(el, tag, st, cv, alpha)
        elif tag == "text":
            self._draw_text(el, st, cv, alpha)
        elif tag == "image":
            self._image(el, st, cv, alpha)
        elif tag == "use":
            self._use(el, st, cv)
        elif tag == "svg":
            self._viewport(el, st, cv, el, self.len(el, "x", st), self.len(el, "y", st, "h"),
                           self.len(el, "width", st, "w", self.viewport[0]), self.len(el, "height", st, "h", self.viewport[1]))
        elif tag == "switch":
            child = next((c for c in el if self._supported(c)), None)
            if child is not None:
                self.draw(child, st, cv)
        else:
            for child in el:
                self.draw(child, st, cv)

    @staticmethod
    def _supported(el) -> bool:
        if css.local(el.tag) == "foreignObject" or el.get("requiredExtensions"):
            return False
        lang = el.get("systemLanguage")
        return lang is None or any(p.strip().lower().startswith(("en", "pl")) for p in lang.split(","))

    # ------------------------------------------------------------ układy współrzędnych

    def view_matrix(self, el, w, h, default_box=None):
        """viewBox + preserveAspectRatio → (macierz, rozmiar wnętrza, czy przyciąć „slice”)."""
        box = css.lengths(el.get("viewBox") or "")
        if len(box) != 4 or box[2] <= 0 or box[3] <= 0:
            if default_box is None:
                return ID, (w, h)
            box = default_box
        sx, sy = w / box[2], h / box[3]
        par = (el.get("preserveAspectRatio") or "xMidYMid").replace("defer", "").split() or ["xMidYMid"]
        if par[0] == "none":
            return (sx, 0, 0, sy, -box[0] * sx, -box[1] * sy), (box[2], box[3])
        s = max(sx, sy) if "slice" in par else min(sx, sy)
        fx = 0.0 if "xMin" in par[0] else 1.0 if "xMax" in par[0] else 0.5
        fy = 0.0 if "YMin" in par[0] else 1.0 if "YMax" in par[0] else 0.5
        return (s, 0, 0, s, (w - box[2] * s) * fx - box[0] * s, (h - box[3] * s) * fy - box[1] * s), (box[2], box[3])

    def _viewport(self, el, st, cv, content, x, y, w, h) -> None:
        if w <= 0 or h <= 0:
            return
        m, inner = self.view_matrix(content, w, h)
        cv.push((1, 0, 0, 1, x, y))
        if st.get("overflow") not in ("visible", "auto"):
            cv.ops.append(cv.rect(w, h) + " W n")
        cv.cm(m)
        old, self.viewport = self.viewport, inner
        try:
            if geo.inverse(m) is not None:
                for child in content:
                    self.draw(child, st, cv)
        finally:
            self.viewport = old
            cv.pop()

    def _use(self, el, st, cv) -> None:
        target = self.ref(el)
        if target is None or target in self.using or len(self.using) > 30:
            return
        tag = css.local(target.tag)
        cv.push((1, 0, 0, 1, self.len(el, "x", st), self.len(el, "y", st, "h")))
        self.using.append(target)
        try:
            if tag in ("symbol", "svg"):
                s = self.style(target, st)
                if s.get("display") == "none" and tag == "svg":
                    return
                w, h = self.viewport
                src = el if el.get("width") or st.get("width") else target
                ws = self.len(src, "width", st if src is el else s, "w", w)
                src = el if el.get("height") or st.get("height") else target
                hs = self.len(src, "height", st if src is el else s, "h", h)
                x, y = (self.len(target, "x", s), self.len(target, "y", s, "h"))
                if tag == "symbol":
                    x += -self._ref_point(target, "refX", s, ws, hs)
                    y += -self._ref_point(target, "refY", s, ws, hs)
                self._viewport(target, s, cv, target, x, y, ws, hs)
            else:
                self.draw(target, st, cv)
        finally:
            self.using.pop()
            cv.pop()

    def _ref_point(self, el, name, st, w, h) -> float:
        v = el.get(name)
        if not v:
            return 0.0
        m, _ = self.view_matrix(el, w, h)
        size = w if name == "refX" else h
        kind = {"left": 0.0, "top": 0.0, "center": 0.5, "right": 1.0, "bottom": 1.0}.get(v)
        if kind is not None:
            return size * kind
        return (css.length(v, size, st["font-size"]) or 0.0) * (m[0] if name == "refX" else m[3])

    # ------------------------------------------------------------ kształty

    def geometry(self, el, tag, st) -> list:
        if tag == "path":
            d = st.get("d") or el.get("d") or ""
            if d.startswith("path("):
                d = d[5:].strip(" \"')")
            return geo.parse(d)
        if tag == "rect":
            w, h = self.len(el, "width", st), self.len(el, "height", st, "h")
            if w <= 0 or h <= 0:
                return []
            rx, ry = self.len(el, "rx", st, "w", None), self.len(el, "ry", st, "h", None)
            rx, ry = (ry if rx is None else rx) or 0.0, (rx if ry is None else ry) or 0.0
            return geo.rectangle(self.len(el, "x", st), self.len(el, "y", st, "h"), w, h, rx, ry)
        if tag in ("circle", "ellipse"):
            cx, cy = self.len(el, "cx", st), self.len(el, "cy", st, "h")
            if tag == "circle":
                rx = ry = self.len(el, "r", st, "d")
            else:
                rx, ry = self.len(el, "rx", st, "w", None), self.len(el, "ry", st, "h", None)
                rx, ry = (ry if rx is None else rx) or 0.0, (rx if ry is None else ry) or 0.0
            return geo.ellipse(cx, cy, rx, ry) if rx > 0 and ry > 0 else []
        if tag == "line":
            return [("M", self.len(el, "x1", st), self.len(el, "y1", st, "h")),
                    ("L", self.len(el, "x2", st), self.len(el, "y2", st, "h"))]
        v = [float(n) for n in re.findall(geo.NUM, el.get("points") or "")]
        pts = list(zip(v[::2], v[1::2]))
        if len(pts) < 2 and tag == "polygon" or not pts:
            return []
        return [("M" if i == 0 else "L", *p) for i, p in enumerate(pts)] + ([("Z",)] if tag == "polygon" else [])

    def _shape(self, el, tag, st, cv, alpha) -> None:
        segs = self.geometry(el, tag, st)
        if len(segs) < 2:
            return
        if st.get("visibility") not in ("hidden", "collapse"):
            order = st.get("paint-order", "")
            self.paint_path(segs, st, cv, alpha, stroke_first=order.startswith("stroke") or order.startswith("markers stroke"))
            if tag in ("path", "line", "polyline", "polygon"):
                self._markers(segs, st, cv)

    def paint_path(self, segs, st, cv, alpha=1.0, stroke_first=False, box=None, what="fs") -> None:
        fill = self._resolve(st.get("fill", "black"), st) if "f" in what else ("none",)
        stroke = self._resolve(st.get("stroke", "none"), st) if "s" in what else ("none",)
        width = css.length(st.get("stroke-width", "1"), math.hypot(*self.viewport) / math.sqrt(2), st["font-size"], 1.0)
        steps = []
        if fill[0] != "none" and geo.has_area(segs):
            steps.append(lambda: self._fill(segs, fill, st, cv, alpha * css.fraction(st.get("fill-opacity"), 1.0), box))
        if stroke[0] != "none" and width and width > 0:
            steps.append(lambda: self._stroke(segs, stroke, width, st, cv,
                                              alpha * css.fraction(st.get("stroke-opacity"), 1.0), box))
        for step in reversed(steps) if stroke_first else steps:
            step()

    def _resolve(self, text, st):
        p = css.paint(text, st)
        if text in ("context-fill", "context-stroke"):
            return (self.context or (("none",), ("none",)))[text == "context-stroke"]
        return p

    def _fill(self, segs, paint, st, cv, alpha, box) -> None:
        cv.push()
        if self._set_paint(paint, segs, cv, alpha, box, False):
            cv.ops.append(cv.path(segs))
            cv.ops.append("f*" if st.get("fill-rule") == "evenodd" else "f")
        cv.pop()

    def _stroke(self, segs, paint, width, st, cv, alpha, box) -> None:
        cv.push()
        if st.get("vector-effect") == "non-scaling-stroke":
            rel = geo.mul(cv.full(), geo.inverse(self.screen) or ID)
            inv = geo.inverse(rel)
            if inv is not None:
                segs, box = geo.moved(segs, rel), None
                cv.cm(inv)
        if self._set_paint(paint, segs, cv, alpha, box, True):
            ops = [num(width) + " w"]
            cap = {"round": 1, "square": 2}.get(st.get("stroke-linecap"), 0)
            join = {"round": 1, "bevel": 2}.get(st.get("stroke-linejoin"), 0)
            ops += [f"{cap} J"] if cap else []
            ops += [f"{join} j"] if join else []
            if join == 0:
                ops.append(num(max(1.0, css.number(st.get("stroke-miterlimit"), 4.0))) + " M")
            dash = st.get("stroke-dasharray", "none")
            if dash not in ("none", ""):
                diag = math.hypot(*self.viewport) / math.sqrt(2)
                d = css.lengths(dash, diag, st["font-size"])
                if d and min(d) >= 0 and sum(d) > 0:
                    d = d * 2 if len(d) % 2 else d
                    off = css.length(st.get("stroke-dashoffset", "0"), diag, st["font-size"]) or 0.0
                    off %= sum(d)
                    ops.append(f"[{' '.join(map(num, d))}] {num(off)} d")
            cv.ops += ops + [cv.path(segs), "S"]
        cv.pop()

    def _set_paint(self, paint, segs, cv, alpha, box, stroke: bool) -> bool:
        """Ustawia kolor, gradient albo wzór. False = nic nie rysować."""
        kind = paint[0]
        if kind == "url":
            el = self.find(paint[1])
            tag = css.local(el.tag) if el is not None else ""
            if paint[1] == "":
                self.notes.add("svg_external")
            if tag in ("linearGradient", "radialGradient"):
                box = box or geo.bounds(segs)
                done = self._gradient(el, tag, cv, alpha, box, stroke)
                if done is not None:
                    return done
            elif tag == "pattern":
                box = box or geo.bounds(segs)
                done = self._pattern(el, cv, alpha, box, stroke)
                if done is not None:
                    return done
            paint = paint[2]
            kind = paint[0]
        if kind != "color":
            return False
        r, g, b, a = paint[1]
        a *= alpha
        if a <= 0:
            return False
        if a < 1:
            self.gstate(cv, **{"CA" if stroke else "ca": num(round(a, 5))})
        cv.ops.append(f"{num(round(r, 5))} {num(round(g, 5))} {num(round(b, 5))} {'RG' if stroke else 'rg'}")
        return True

    # ------------------------------------------------------------ gradienty i wzory

    def _chain(self, el, tags) -> list:
        out = [el]
        while len(out) < 20:
            nxt = self.ref(out[-1])
            if nxt is None or nxt in out or css.local(nxt.tag) not in tags:
                break
            out.append(nxt)
        return out

    @staticmethod
    def _attr(chain, name, only=None):
        for e in chain:
            if e.get(name) is not None and (only is None or css.local(e.tag) == only):
                return e.get(name)
        return None

    def _stops(self, chain) -> list:
        src = next((e for e in chain if any(css.local(c.tag) == "stop" for c in e)), None)
        out: list = []
        for s in src if src is not None else ():
            if css.local(s.tag) != "stop":
                continue
            st = self.own_style(s)
            c = css.color(st.get("stop-color", "black"), css.color(st.get("color", "black"))) or (0, 0, 0, 1)
            off = css.fraction(s.get("offset"), 0.0)
            out.append((max(off, out[-1][0] if out else 0.0), c[:3], c[3] * css.fraction(st.get("stop-opacity"), 1.0)))
        return out

    def _gradient(self, el, tag, cv, alpha, box, stroke) -> "bool | None":
        """None = użyć koloru zapasowego."""
        tags = ("linearGradient", "radialGradient")
        chain = self._chain(el, tags)
        stops = self._stops(chain)
        if not stops:
            return None
        flat = ("color", (*stops[-1][1], stops[-1][2]))
        if len(stops) == 1:
            return self._set_paint(flat, None, cv, alpha, None, stroke)
        user = self._attr(chain, "gradientUnits") == "userSpaceOnUse"
        m = geo.transform(self._attr(chain, "gradientTransform") or "")
        if not user:
            if box is None or box[2] - box[0] <= 0 or box[3] - box[1] <= 0:
                return None
            m = geo.mul(m, (box[2] - box[0], 0, 0, box[3] - box[1], box[0], box[1]))
        w, h = self.viewport if user else (1.0, 1.0)
        d = math.hypot(w, h) / math.sqrt(2)
        em = 16.0

        def val(name, default, base):
            return css.length(self._attr(chain, name, tag) or default, base, em, 0.0)
        if tag == "linearGradient":
            a = (val("x1", "0%", w), val("y1", "0%", h))
            b = (val("x2", "100%", w), val("y2", "0%", h))
            coords = [*a, *b]
            if a == b:
                return self._set_paint(flat, None, cv, alpha, None, stroke)
        else:
            cx, cy, r = val("cx", "50%", w), val("cy", "50%", h), val("r", "50%", d)
            fx, fy = (css.length(self._attr(chain, n, tag), b_, em, None) for n, b_ in (("fx", w), ("fy", h)))
            fx, fy, fr = cx if fx is None else fx, cy if fy is None else fy, val("fr", "0%", d)
            if r <= 0:
                return self._set_paint(flat, None, cv, alpha, None, stroke)
            dist = math.hypot(fx - cx, fy - cy)
            if dist + fr > r * 0.999 and dist > 0:           # ognisko poza okręgiem – na jego brzeg
                k = max(0.0, (r * 0.999 - fr)) / dist
                fx, fy = cx + (fx - cx) * k, cy + (fy - cy) * k
            coords = [fx, fy, fr, cx, cy, r]
        if geo.inverse(m) is None:
            return None
        spread = self._attr(chain, "spreadMethod")
        if spread in ("reflect", "repeat"):
            coords, stops = self._spread(tag, coords, stops, spread, m, box)
        ox, oy = coords[0], coords[1]
        coords = [v - (ox, oy, 0, ox, oy, 0)[i] if tag == "radialGradient" else v - (ox, oy)[i % 2] for i, v in enumerate(coords)]
        m = geo.mul((1, 0, 0, 1, ox, oy), m)
        matrix = " ".join(map(num, cv.pattern(m)))
        shading = self._shading(tag, coords, [(o, c) for o, c, _ in stops], "/DeviceRGB")
        pattern = self.obj(f"<</Type/Pattern/PatternType 2/Matrix[{matrix}]/Shading {shading} 0 R>>")
        cs, sc = ("/Pattern CS", "SCN") if stroke else ("/Pattern cs", "scn")
        if any(a < 1 for _, _, a in stops):
            gray = self._shading(tag, coords, [(o, (a,)) for o, _, a in stops], "/DeviceGray")

            def draw(c):
                c.cm(m)
                if c.off != (0.0, 0.0):
                    c.ops.append(f"1 0 0 1 {num(c.off[0])} {num(c.off[1])} cm")
                c.ops.append(c.name("Shading", gray) + " sh")
            form = self.sub(cv, draw)
            if form is None:
                return False
            self.soft_mask(cv, form)
        if alpha < 1:
            self.gstate(cv, **{"CA" if stroke else "ca": num(round(alpha, 5))})
        cv.ops.append(f"{cs} {cv.name('Pattern', pattern)} {sc}")
        return alpha > 0

    @staticmethod
    def _spread(tag, coords, stops, how, m, box):
        """Powtórzenie gradientu: dłuższy odcinek (większy okrąg) i powielone kolory."""
        inv = geo.inverse(m)
        pts = [geo.apply(inv, x, y) for x in (box[0], box[2]) for y in (box[1], box[3])] if box else []
        if tag == "linearGradient":
            x1, y1, x2, y2 = coords
            dd = (x2 - x1) ** 2 + (y2 - y1) ** 2
            ts = [((x - x1) * (x2 - x1) + (y - y1) * (y2 - y1)) / dd for x, y in pts] or [0, 1]
            lo, hi = max(-60, math.floor(min(ts))), min(60, math.ceil(max(ts)))
            hi = max(hi, lo + 1)
            out = [x1 + lo * (x2 - x1), y1 + lo * (y2 - y1), x1 + hi * (x2 - x1), y1 + hi * (y2 - y1)]
        else:
            fx, fy, fr, cx, cy, r = coords
            far = max([math.hypot(x - cx, y - cy) for x, y in pts] or [r])
            lo, hi = 0, max(1, min(60, math.ceil((far + math.hypot(fx - cx, fy - cy)) / max(r - fr, 1e-9))))
            out = [fx, fy, fr, fx + (cx - fx) * hi, fy + (cy - fy) * hi, fr + (r - fr) * hi]
        new = []
        n = hi - lo
        for i in range(lo, hi):
            flip = how == "reflect" and i % 2
            for o, c, a in reversed(stops) if flip else stops:
                new.append(((i - lo + (1 - o if flip else o)) / n, c, a))
        return out, new

    def _shading(self, tag, coords, stops, cs) -> int:
        if stops[0][0] > 0:
            stops = [(0.0, stops[0][1])] + stops
        if stops[-1][0] < 1:
            stops = stops + [(1.0, stops[-1][1])]

        def vec(c):
            return "[" + " ".join(num(round(v, 5)) for v in c) + "]"
        parts = [(a, b) for a, b in zip(stops, stops[1:])]
        fns = [f"<</FunctionType 2/Domain[0 1]/N 1/C0{vec(a[1])}/C1{vec(b[1])}>>" for a, b in parts]
        if len(fns) == 1:
            fn = fns[0]
        else:
            fn = (f"<</FunctionType 3/Domain[0 1]/Functions[{''.join(fns)}]/Bounds[{' '.join(num(p[1][0]) for p in parts[:-1])}]"
                  f"/Encode[{' '.join(['0 1'] * len(fns))}]>>")
        kind = 2 if tag == "linearGradient" else 3
        return self.obj(f"<</ShadingType {kind}/ColorSpace{cs}/Coords[{' '.join(map(num, coords))}]/Function{fn}/Extend[true true]>>")

    def _pattern(self, el, cv, alpha, box, stroke) -> "bool | None":
        chain = self._chain(el, ("pattern",))
        if el in self.using:
            return None
        user = self._attr(chain, "patternUnits") == "userSpaceOnUse"
        content_box = self._attr(chain, "patternContentUnits") == "objectBoundingBox"
        if box is None or not user and (box[2] - box[0] <= 0 or box[3] - box[1] <= 0):
            return None
        bw, bh = box[2] - box[0], box[3] - box[1]
        vw, vh = self.viewport

        def val(name, base, ubase):
            v = self._attr(chain, name) or "0"
            return css.length(v, ubase if user else 1.0, 16.0, 0.0) * (1.0 if user else base)
        x, y, w, h = val("x", bw, vw), val("y", bh, vh), val("width", bw, vw), val("height", bh, vh)
        if w <= 0 or h <= 0:
            return None
        if not user:
            x, y = x + box[0], y + box[1]
        src = next((e for e in chain if len(e)), None)
        if src is None:
            return None
        outer = geo.transform(self._attr(chain, "patternTransform") or "")
        view = next((e for e in chain if e.get("viewBox")), None)
        if view is not None:
            inner, size = self.view_matrix(view, w, h)
        elif content_box:
            inner, size = geo.mul((bw, 0, 0, bh, 0, 0), (1, 0, 0, 1, box[0] - x, box[1] - y)), (1.0, 1.0)
        else:
            inner, size = (1, 0, 0, 1, -x, -y), self.viewport
        matrix = cv.pattern(geo.mul((1, 0, 0, 1, x, y), outer))
        if geo.inverse(matrix) is None:
            return None
        tile = Canvas(geo.mul(geo.mul(matrix, (1, 0, 0, 1, -cv.start[0], -cv.start[1])), cv.outer))
        saved = self.visible, self.viewport
        self.visible, self.viewport = (-w, -h, 2 * w, 2 * h), size
        self.using.append(el)
        self.depth += 1
        try:
            if self.depth < MAX_DEPTH:
                self.gstate(tile, CA="1", ca="1", BM="/Normal", SMask="/None")     # MuPDF przenosi tu krycie całej grupy
                tile.push(inner)
                st = self.own_style(src)
                for child in src:
                    self.draw(child, st, tile)
                tile.pop()
        finally:
            self.depth -= 1
            self.using.pop()
            self.visible, self.viewport = saved
        px = self.obj(f"<</Type/Pattern/PatternType 1/PaintType 1/TilingType 1/BBox[0 0 {num(w)} {num(h)}]/XStep {num(w)}"
                      f"/YStep {num(h)}/Matrix[{' '.join(map(num, matrix))}]/Resources{tile.resources()}>>", tile.data())
        if alpha <= 0:
            return False
        if alpha < 1:
            self.gstate(cv, **{"CA" if stroke else "ca": num(round(alpha, 5))})
        cs, sc = ("/Pattern CS", "SCN") if stroke else ("/Pattern cs", "scn")
        cv.ops.append(f"{cs} {cv.name('Pattern', px)} {sc}")
        return True

    # ------------------------------------------------------------ znaczniki (marker)

    def _markers(self, segs, st, cv) -> None:
        marks = [self.target(st.get(k), ("marker",)) for k in ("marker-start", "marker-mid", "marker-end")]
        if not any(m is not None for m in marks):
            return
        pts = geo.vertices(segs)
        if not pts:
            return
        diag = math.hypot(*self.viewport) / math.sqrt(2)
        width = css.length(st.get("stroke-width", "1"), diag, st["font-size"], 1.0)
        context = self.context
        self.context = (self._resolve(st.get("fill", "black"), st), self._resolve(st.get("stroke", "none"), st))
        for i, (x, y, din, dout) in enumerate(pts):
            for which in ([0] if i == 0 else []) + ([1] if 0 < i < len(pts) - 1 else []) + ([2] if i == len(pts) - 1 else []):
                el = marks[which]
                if el is None or el in self.using:
                    continue
                dirs = [math.atan2(d[1], d[0]) for d in (din, dout) if d]
                if which == 0 and dout:
                    ang = math.atan2(dout[1], dout[0])
                elif which == 2 and din:
                    ang = math.atan2(din[1], din[0])
                elif len(dirs) == 2:
                    ang = math.atan2(math.sin(dirs[0]) + math.sin(dirs[1]), math.cos(dirs[0]) + math.cos(dirs[1]))
                else:
                    ang = dirs[0] if dirs else 0.0
                self._marker(el, x, y, ang, width, which, cv)
        self.context = context

    def _marker(self, el, x, y, angle, width, which, cv) -> None:
        st = self.own_style(el)
        w = css.length(el.get("markerWidth") or "3", 0, 16.0, 3.0)
        h = css.length(el.get("markerHeight") or "3", 0, 16.0, 3.0)
        if w <= 0 or h <= 0:
            return
        orient = (el.get("orient") or "0").strip()
        if orient == "auto-start-reverse":
            angle += math.pi if which == 0 else 0.0
        elif orient != "auto":
            m = re.match(rf"({geo.NUM})(deg|rad|grad|turn)?", orient)
            angle = math.radians(float(m[1]) * {"rad": 180 / math.pi, "grad": 0.9, "turn": 360}.get(m[2], 1)) if m else 0.0
        s = 1.0 if el.get("markerUnits") == "userSpaceOnUse" else width
        m, inner = self.view_matrix(el, w, h)
        rx, ry = (geo.apply((m[0], 0, 0, m[3], 0, 0), self._marker_ref(el, "refX", inner[0]), self._marker_ref(el, "refY", inner[1])))
        rx, ry = rx + (m[4] if el.get("viewBox") else 0), ry + (m[5] if el.get("viewBox") else 0)
        c, sn = math.cos(angle) * s, math.sin(angle) * s
        cv.push(geo.mul((1, 0, 0, 1, -rx, -ry), (c, sn, -sn, c, x, y)))
        if st.get("overflow") not in ("visible", "auto"):
            cv.ops.append(cv.rect(w, h) + " W n")
        cv.cm(m)
        old, self.viewport = self.viewport, inner
        self.using.append(el)
        self.depth += 1
        try:
            if self.depth < MAX_DEPTH and geo.inverse(m) is not None and s:
                for child in el:
                    self.draw(child, st, cv)
        finally:
            self.depth -= 1
            self.using.pop()
            self.viewport = old
            cv.pop()

    @staticmethod
    def _marker_ref(el, name, size) -> float:
        v = el.get(name) or "0"
        kind = {"left": 0.0, "top": 0.0, "center": 0.5, "right": 1.0, "bottom": 1.0}.get(v)
        return size * kind if kind is not None else css.length(v, size, 16.0, 0.0)

    # ------------------------------------------------------------ przycięcia i maski

    def _units(self, el, name, cv_el, m=ID):
        """Macierz objectBoundingBox dla elementu cv_el albo None, gdy element jest pusty."""
        if el.get(name) != "objectBoundingBox":
            return m
        box = self.box(cv_el)
        if box is None:
            return None
        return (box[2] - box[0], 0, 0, box[3] - box[1], box[0], box[1])

    def _clip(self, el, clip, cv) -> bool:
        """Ustawia przycięcie; False = nic nie będzie widać."""
        if clip in self.using:
            return True
        st = self.own_style(clip)
        unit = self._units(clip, "clipPathUnits", el)
        if unit is None:
            return False
        m = geo.mul(self._matrix(clip, st), unit)
        self.using.append(clip)
        try:
            own = self.target(st.get("clip-path"), ("clipPath",))
            if own is not None and not self._clip(el, own, cv):
                return False
            parts: list = []                               # (ścieżka, evenodd, dodatkowe przycięcie, element, macierz, …)
            for child in clip:
                self._clip_part(child, st, m, parts, 0)
            if not parts:
                return False
            boxes = [geo.bounds(p[0]) for p in parts]
            apart = all(a is None or b is None or a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1]
                        for i, a in enumerate(boxes) for b in boxes[:i]) if len(parts) <= 60 else False
            if (len(parts) == 1 or apart and len({p[1] for p in parts}) == 1) and not any(p[2] for p in parts):
                cv.ops.append("\n".join(cv.path(p[0]) for p in parts))
                cv.ops.append("W* n" if parts[0][1] else "W n")
                return True

            def draw(c):
                c.ops.append("1 1 1 rg")
                for segs, even, extra, child, cm, raw in parts:
                    c.push(cm if extra is not None else ID)
                    if extra is None or self._clip(child, extra, c):
                        c.ops += [c.path(segs if extra is None else raw), "f*" if even else "f"]
                    c.pop()
            form = self.sub(cv, draw)
            if form is None:
                return False
            self.soft_mask(cv, form)
            return True
        finally:
            self.using.pop()

    def _clip_part(self, el, parent, m, parts, depth) -> None:
        tag = css.local(el.tag)
        if tag not in SHAPES and tag not in ("use", "text") or depth > 10 or len(parts) > 20_000:
            return
        st = self.style(el, parent)
        if st.get("display") == "none" or st.get("visibility") in ("hidden", "collapse"):
            return
        m = geo.mul(self._matrix(el, st), m)
        extra = self.target(st.get("clip-path"), ("clipPath",))
        if tag == "use":
            target = self.ref(el)
            if target is not None and target not in self.using:
                m = geo.mul((1, 0, 0, 1, self.len(el, "x", st), self.len(el, "y", st, "h")), m)
                self._clip_part(target, st, m, parts, depth + 1)
            return
        if tag == "text":
            segs = []
            for s in self._layout(el, st):
                segs += geo.moved(self.fonts.outline(s.text, s.spec, s.letter, s.word), s.matrix())
            even = False
        else:
            segs, even = self.geometry(el, tag, st), st.get("clip-rule") == "evenodd"
        if len(segs) > 1:
            parts.append((geo.moved(segs, m), even, extra, el, m, segs))

    def _mask(self, el, mask, st, cv) -> bool:
        if mask in self.using:
            return True
        box = self.box(el)
        ms = self.own_style(mask)
        user = mask.get("maskUnits") == "userSpaceOnUse"
        unit = ID
        if not user or mask.get("maskContentUnits") == "objectBoundingBox":
            if box is None or box[2] <= box[0] or box[3] <= box[1]:
                return False
            unit = (box[2] - box[0], 0, 0, box[3] - box[1], box[0], box[1])
        vw, vh = self.viewport
        x, y, w, h = (css.length(mask.get(n) or d, b, 16.0, 0.0) for n, d, b in (
            ("x", "-10%", vw if user else 1), ("y", "-10%", vh if user else 1),
            ("width", "120%", vw if user else 1), ("height", "120%", vh if user else 1)))
        region = geo.rectangle(x, y, w, h)
        if not user:
            region = geo.moved(region, unit)
        content = unit if mask.get("maskContentUnits") == "objectBoundingBox" else ID
        if w <= 0 or h <= 0 or geo.inverse(content) is None:
            return False

        def draw(c):
            c.push()
            c.ops += [c.path(region), "W n"]
            c.cm(content)
            old = self.viewport
            if content is not ID:
                self.viewport = (1.0, 1.0)
            if self._nested_mask(mask, ms, c):
                for child in mask:
                    self.draw(child, ms, c)
            self.viewport = old
            c.pop()
        self.using.append(mask)
        self.depth += 1
        try:
            form = self.sub(cv, draw) if self.depth < MAX_DEPTH else None
        finally:
            self.depth -= 1
            self.using.pop()
        if form is None:
            return False
        self.soft_mask(cv, form, "Alpha" if ms.get("mask-type") == "alpha" else "Luminosity")
        return True

    def _nested_mask(self, mask, ms, cv) -> bool:
        inner = self.target(ms.get("mask"), ("mask",))
        clip = self.target(ms.get("clip-path"), ("clipPath",))
        if clip is not None and not self._clip(mask, clip, cv):
            return False
        return inner is None or self._mask(mask, inner, ms, cv)

    # ------------------------------------------------------------ prostokąt ograniczający

    def box(self, el, m=ID, parent=None, depth=0):
        """Prostokąt elementu w jego układzie (bez jego własnego przekształcenia, bez obrysu)."""
        tag = css.local(el.tag)
        st = self.style(el, parent) if parent is not None else self.own_style(el)
        if st.get("display") == "none" or depth > 40:
            return None
        if depth:
            m = geo.mul(self._matrix(el, st), m)
        if tag in SHAPES:
            segs = self.geometry(el, tag, st)
            return geo.bounds(geo.moved(segs, m)) if segs else None
        if tag == "text":
            out = None
            for s in self._layout(el, st):
                out = geo.union(out, geo.rect_bounds(m, s.box(self.fonts)))
            return out
        if tag == "image":
            x, y = self.len(el, "x", st), self.len(el, "y", st, "h")
            w, h = self.len(el, "width", st), self.len(el, "height", st, "h")
            return geo.rect_bounds(m, (x, y, x + w, y + h)) if w > 0 and h > 0 else None
        if tag == "use":
            t = self.ref(el)
            if t is None or t in self.using:
                return None
            m = geo.mul((1, 0, 0, 1, self.len(el, "x", st), self.len(el, "y", st, "h")), m)
            self.using.append(t)
            try:
                return self.box(t, m, st, depth + 1)
            finally:
                self.using.pop()
        if tag in CONTAINERS or tag == "symbol":
            if tag in ("svg", "symbol") and depth:
                w, h = self.len(el, "width", st, "w", self.viewport[0]), self.len(el, "height", st, "h", self.viewport[1])
                v, _ = self.view_matrix(el, w, h)
                m = geo.mul(geo.mul(v, (1, 0, 0, 1, self.len(el, "x", st), self.len(el, "y", st, "h"))), m)
            out = None
            for child in el:
                if css.local(child.tag) in SHAPES or css.local(child.tag) in CONTAINERS or css.local(child.tag) in ("use", "text", "image"):
                    out = geo.union(out, self.box(child, m, st, depth + 1))
            return out
        return None

    # ------------------------------------------------------------ tekst

    def _layout(self, el, st) -> list:
        from . import svgtext
        return svgtext.Layout(self.fonts, self.style, self.find, self.viewport).run(el, st)

    def _lost_font(self, families: str) -> bool:
        """Czy napis miał być czcionką dołączoną do pliku (takich program nie wczytuje)."""
        first = families.split(",")[0].strip().strip("\"'").lower()
        return first in self.sheet.fonts and first not in self.fonts.installed

    def _draw_text(self, el, st, cv, alpha) -> None:
        segs = self._layout(el, st)
        if str(st.get("writing-mode", "")).startswith(("tb", "vertical")) or any(s.style.get("font-family") is not None and self._lost_font(s.style["font-family"]) for s in segs):
            self.notes.add("svg_partial")
        box = None
        batch: list = []
        batch_alpha = 1.0

        def flush():
            nonlocal batch
            if batch:
                form = self.pages.add(batch, cv.off)
                cv.push()
                if batch_alpha < 1:
                    self.gstate(cv, ca=num(batch_alpha), CA=num(batch_alpha))
                cv.ops.append(cv.name("XObject", form) + " Do")
                cv.pop()
                batch = []
        for s in segs:
            t = s.style
            if t.get("visibility") in ("hidden", "collapse"):
                continue
            own = css.fraction(t.get("opacity"), 1.0) if t is not st and "opacity" in t else 1.0
            fill = self._resolve(t.get("fill", "black"), t)
            stroke = self._resolve(t.get("stroke", "none"), t)
            first = t.get("paint-order", "").startswith("stroke")
            paths = []
            if stroke[0] != "none" or fill[0] == "url":
                if box is None:
                    for q in segs:
                        box = geo.union(box, q.box(self.fonts))
                paths = geo.moved(self.fonts.outline(s.text, s.spec, s.letter, s.word), s.matrix())
            if stroke[0] != "none" and first and paths:
                flush()
                self.paint_path(paths, t, cv, alpha * own, box=box, what="s")
            if fill[0] == "color":
                r, g, b, a = fill[1]
                a = round(a * alpha * own * css.fraction(t.get("fill-opacity"), 1.0), 4)
                if batch and a != batch_alpha:
                    flush()
                batch_alpha = a
                if a > 0:
                    batch.append((s, (r, g, b)))
            elif fill[0] == "url" and paths:
                flush()
                self.paint_path(paths, t, cv, alpha * own, box=box, what="f")
            if stroke[0] != "none" and not first and paths:
                flush()
                self.paint_path(paths, t, cv, alpha * own, box=box, what="s")
        flush()

    # ------------------------------------------------------------ obrazy

    def _image(self, el, st, cv, alpha) -> None:
        h = self.href(el)
        if not h or st.get("visibility") in ("hidden", "collapse"):
            return
        if not h.startswith("data:"):
            self.notes.add("svg_external")
            return
        got = self.images.get(h)
        if got is None:
            try:
                got = self.images[h] = self._load_image(h)
            except ConvertError:
                raise
            except Exception:
                got = self.images[h] = ()
        if not got:
            self.notes.add("svg_partial")
            return
        xref, iw, ih = got
        x, y = self.len(el, "x", st), self.len(el, "y", st, "h")
        w = self.len(el, "width", st, "w", None)
        hh = self.len(el, "height", st, "h", None)
        if w is None:
            w = hh * iw / ih if hh is not None else iw
        if hh is None:
            hh = w * ih / iw
        if w <= 0 or hh <= 0:
            return
        m, _ = self.view_matrix(_NoView(el), w, hh, (0.0, 0.0, iw, ih))
        cv.push((1, 0, 0, 1, x, y))
        cv.ops.append(cv.rect(w, hh) + " W n")
        if alpha < 1:
            self.gstate(cv, ca=num(alpha), CA=num(alpha))
        cv.cm(geo.mul((iw, 0, 0, -ih, 0, ih), m))
        cv.do(xref)
        cv.pop()

    def _load_image(self, uri: str):
        """(numer formularza 1×1, szerokość, wysokość) obrazu z data:…"""
        head, _, body = uri.partition(",")
        data = base64.b64decode(re.sub(r"\s+", "", urllib.parse.unquote(body)), validate=False) if ";base64" in head \
            else urllib.parse.unquote_to_bytes(body)
        tmp = fitz.open()
        if b"<svg" in data[:2000] or data[:2] == b"\x1f\x8b":
            if self.nested >= 3:
                return ()
            notes = render(data, tmp, self.nested + 1)
            self.notes |= notes
            r = tmp[0].rect
            w, h = r.width / 0.75, r.height / 0.75
        else:
            from PIL import Image, ImageOps
            Image.MAX_IMAGE_PIXELS = None
            with Image.open(io.BytesIO(data), formats=("PNG", "JPEG", "GIF", "WEBP", "BMP", "TIFF", "AVIF")) as im:
                w, h = im.size
                check_size(w, h, w * h * len(im.getbands()))
                if im.format == "JPEG" and (im.getexif().get(0x0112, 1) or 1) == 1:
                    tmp.new_page(width=w, height=h).insert_image((0, 0, w, h), stream=data)
                else:
                    im, deep = eight_bits(ImageOps.exif_transpose(im))
                    if deep:
                        self.notes.add("16bit")
                    w, h = im.size
                    _add_page(tmp, im, 72.0, icc=im.info.get("icc_profile"), lossy=im.format in ("WEBP", "AVIF"))
        scratch = self.out.new_page(width=100, height=100)
        r = tmp[0].rect
        inner = scratch.show_pdf_page(fitz.Rect(0, 0, r.width, r.height), tmp, 0)
        self.out.delete_page(scratch.number)
        tmp.close()
        xref = self.obj(f"<</Type/XObject/Subtype/Form/BBox[0 0 1 1]/Matrix[1 0 0 1 0 0]"
                        f"/Resources<</XObject<</t {inner} 0 R>>>>>>",
                        f"{num(1 / r.width)} 0 0 {num(1 / r.height)} 0 0 cm /t Do".encode())
        return (xref, float(w), float(h))

    # ------------------------------------------------------------ filtry

    def _filter(self, st):
        """Element <filter>, lista funkcji CSS albo None."""
        v = st.get("filter")
        if not v or v == "none":
            return None
        if v.startswith("url("):
            el = self.target(v, ("filter",))
            return el if el is not None and len(el) else None
        prims, margin = [], 0.0
        for fn, args in re.findall(r"([a-z-]+)\(((?:[^()]|\([^()]*\))*)\)", v):
            if fn == "blur":
                size = css.length(args, 0, st["font-size"], 0.0)
                prims.append(ET.Element("feGaussianBlur", stdDeviation=num(size)))
                margin += 3 * max(0.0, size)
            elif fn == "drop-shadow":
                colors = re.findall(r"(?:rgba?|hsla?)\([^()]*\)|#\w+|\b[a-z]{3,}\b(?!\()", args)
                values = [css.length(a, 0, st["font-size"], None) for a in re.sub(r"(?:rgba?|hsla?)\([^()]*\)|#\w+", " ", args).split()]
                values = [a for a in values if a is not None] + [0.0, 0.0, 0.0]
                prims.append(ET.Element("feDropShadow", {"dx": num(values[0]), "dy": num(values[1]), "stdDeviation": num(values[2]),
                                                         "flood-color": colors[0] if colors else st.get("color", "black")}))
                margin += max(abs(values[0]), abs(values[1])) + 3 * max(0.0, values[2])
            elif (prim := _css_filter(fn, args)) is not None:
                prims.append(prim)
            else:
                self.notes.add("svg_partial")
        if not prims:
            return None
        box = ET.Element("filter", {"margin": num(margin)})
        for p in prims:
            p.set("color-interpolation-filters", "sRGB")
            box.append(p)
        return box

    def _filtered(self, el, tag, st, cv, filt) -> None:
        """Element z filtrem: wynik filtra jako obraz pod spodem, a sam element – gdy filtr kończy się nim – jako wektor."""
        from PIL import Image

        from . import svgfilter
        box = self.box(el)
        user = filt.get("filterUnits") == "userSpaceOnUse"
        if box is None and not user:
            return
        vw, vh = self.viewport
        x, y, w, h = (css.length(filt.get(n) or d, b, 16.0, 0.0) for n, d, b in (
            ("x", "-10%", vw if user else 1), ("y", "-10%", vh if user else 1),
            ("width", "120%", vw if user else 1), ("height", "120%", vh if user else 1)))
        if filt.get("margin") is not None:                    # funkcja CSS: tyle miejsca, ile trzeba na efekt
            d = css.number(filt.get("margin"), 0.0) + 0.02 * max(box[2] - box[0], box[3] - box[1])
            x, y, w, h = box[0] - d, box[1] - d, box[2] - box[0] + 2 * d, box[3] - box[1] + 2 * d
        elif not user:
            bw, bh = box[2] - box[0], box[3] - box[1]
            x, y, w, h = box[0] + x * bw, box[1] + y * bh, w * bw, h * bh
        prims = [e for e in filt if css.local(e.tag).startswith("fe")]
        area = self.area(cv.ctm)
        if w <= 0 or h <= 0 or area is None or x + w < area[0] or y + h < area[1] or x > area[2] or y > area[3]:
            return
        if not self._filter_supported(prims):
            self.notes.add("svg_partial")
            self._content(el, tag, st, cv, 1.0)
            return
        # rozdzielczość: 300 dpi na stronie, najwyżej FILTER_SIDE pikseli
        unit = geo.scale_of(cv.full())
        k = min(FILTER_DPI / 72 * unit, FILTER_SIDE / max(w, h))
        pw, ph = max(1, math.ceil(w * k)), max(1, math.ceil(h * k))
        inner = Canvas(cv.full(), (-x, -y))
        visible, self.visible = self.visible, (x, y, x + w, y + h)
        self._content(el, tag, st, inner, 1.0)
        self.visible = visible
        form = self.form(inner, (x, y, x + w, y + h), None)
        self._flush_text()
        page = self.out.new_page(width=pw, height=ph)
        c = self.out.get_new_xref()
        self.out.update_object(c, "<<>>")
        self.out.update_stream(c, f"q {num(k)} 0 0 {num(-k)} 0 {ph} cm /F Do Q".encode())
        self.out.xref_set_key(page.xref, "Contents", f"{c} 0 R")
        self.out.xref_set_key(page.xref, "Resources", f"<</XObject<</F {form} 0 R>>>>")
        page = self.out.reload_page(page)
        pm = page.get_pixmap(alpha=True)
        src = Image.frombytes("RGBa", (pm.width, pm.height), pm.samples).convert("RGBA")
        self.out.delete_page(page.number)
        top = self._vector_on_top(prims, self.own_style(prims[-1]).get("color-interpolation-filters", "linearRGB"))
        unit_box = (box[2] - box[0], box[3] - box[1]) if filt.get("primitiveUnits") == "objectBoundingBox" and box else None
        try:
            result = svgfilter.run(src, top[1] if top else prims, k, k, unit_box, self.own_style, (x, y), box)
        except svgfilter.Unsupported:
            self.notes.add("svg_partial")
            self._content(el, tag, st, cv, 1.0)
            return
        if result.getchannel("A").getbbox():
            tmp = fitz.open()
            _add_page(tmp, result, 72.0)
            scratch = self.out.new_page(width=100, height=100)
            r = tmp[0].rect
            ix = scratch.show_pdf_page(fitz.Rect(0, 0, r.width, r.height), tmp, 0)
            self.out.delete_page(scratch.number)
            cv.push((w / r.width, 0, 0, -h / r.height, x, y + h))
            cv.do(ix)
            cv.pop()
        if top:
            self._content(el, tag, st, cv, 1.0)

    def _filter_supported(self, prims) -> bool:
        known = {"feGaussianBlur", "feOffset", "feFlood", "feDropShadow", "feMerge", "feComposite", "feBlend", "feColorMatrix",
                 "feComponentTransfer", "feMorphology"}
        return bool(prims) and all(css.local(e.tag) in known for e in prims)

    @staticmethod
    def _vector_on_top(prims, space):
        """Czy wynik = coś + SourceGraphic na wierzchu (cień). Zwraca (True, elementy bez ostatniego kroku)."""
        last = prims[-1]
        tag = css.local(last.tag)
        if any(last.get(n) for n in ("x", "y", "width", "height")):
            return None
        if tag == "feMerge":
            nodes = [n for n in last if css.local(n.tag) == "feMergeNode"]
            if len(nodes) >= 2 and nodes[-1].get("in") == "SourceGraphic":
                merge = ET.Element("feMerge", {"color-interpolation-filters": space})
                merge.extend(nodes[:-1])
                return True, prims[:-1] + [merge]
        if tag in ("feBlend", "feComposite") and last.get("in") == "SourceGraphic" and last.get("in2") \
                and last.get("mode", "normal") == "normal" and last.get("operator", "over") == "over":
            merge = ET.Element("feMerge", {"color-interpolation-filters": space})
            ET.SubElement(merge, "feMergeNode", {"in": last.get("in2")})
            return True, prims[:-1] + [merge]
        if tag == "feDropShadow" and last.get("in") in (None, "SourceGraphic") and len(prims) == 1:
            x = {k: v for k, v in last.attrib.items() if k not in ("in", "dx", "dy", "stdDeviation", "result")}
            flood = ET.Element("feFlood", {**x, "result": "_f"})
            cut = ET.Element("feComposite", {"in": "_f", "in2": "SourceAlpha", "operator": "in"})
            blur = ET.Element("feGaussianBlur", {"stdDeviation": last.get("stdDeviation", "2")})
            off = ET.Element("feOffset", {"dx": last.get("dx", "2"), "dy": last.get("dy", "2")})
            return True, [flood, cut, blur, off]
        return None

    def _flush_text(self) -> None:
        if self._pages is not None:
            self._pages.flush()

    # ------------------------------------------------------------ cały plik

    def render(self) -> None:
        root, st = self.root, self.style(self.root, {})
        box = css.lengths(root.get("viewBox") or "")
        box = box if len(box) == 4 and box[2] > 0 and box[3] > 0 else None
        dims, absolute = [], True
        for name in ("width", "height"):
            v = st.get(name) or root.get(name) or ""
            px = None if v.strip().endswith("%") else css.length(v, 0.0, st["font-size"], None)
            dims.append(px if px and px > 0 else None)
            absolute = absolute and bool(re.search(r"(mm|cm|in|pt|pc|q)\s*$", v, re.I))
        w, h = dims
        if box:
            if w is None and h is None:
                w, h = box[2], box[3]
            elif w is None:
                w = h * box[2] / box[3]
            elif h is None:
                h = w * box[3] / box[2]
        elif w is None or h is None:
            self.viewport = (w or 300.0, h or 150.0)
            found = self.box(root)                         # bez rozmiaru: strona wielkości rysunku
            if found:
                pad = max(found[2] - found[0], found[3] - found[1]) * 0.02
                box = [found[0] - pad, found[1] - pad, found[2] - found[0] + 2 * pad, found[3] - found[1] + 2 * pad]
                w, h = max(box[2], 1.0), max(box[3], 1.0)
            else:
                w, h = w or 300.0, h or 150.0
        pw, ph = (w * 0.75, h * 0.75) if absolute and max(w, h) * 0.75 <= MAX_PAGE else page_size(w * 0.75, h * 0.75)
        pw, ph = max(pw, 1.0), max(ph, 1.0)
        page = self.out.new_page(width=pw, height=ph).xref
        sx, sy = pw / w, ph / h
        m, inner = self.view_matrix(root, w, h, box)
        base = geo.mul(m, (sx, 0, 0, -sy, 0, ph))
        self.visible = (0.0, 0.0, pw, ph)
        self.screen = (sx, 0, 0, -sy, 0, ph)
        self.viewport = inner
        cv = Canvas()
        back = css.color(st.get("background-color") or st.get("background") or "", None)
        if back and back[3] > 0:
            cv.ops.append(f"{num(back[0])} {num(back[1])} {num(back[2])} rg 0 0 {num(pw)} {num(ph)} re f")
        if geo.inverse(base) is not None:
            cv.push(base)
            opacity = css.fraction(st.get("opacity"), 1.0) if "opacity" in st else 1.0

            def children(c):
                for child in root:
                    self.draw(child, st, c)
            if opacity < 1:
                form = self.sub(cv, children)
                if form is not None:
                    self.gstate(cv, ca=num(opacity), CA=num(opacity))
                    cv.ops.append(cv.name("XObject", form) + " Do")
            else:
                children(cv)
            cv.pop()
        self._flush_text()
        c = self.out.get_new_xref()
        self.out.update_object(c, "<<>>")
        self.out.update_stream(c, cv.data())
        self.out.xref_set_key(page, "Contents", f"{c} 0 R")
        self.out.xref_set_key(page, "Resources", cv.resources())
        if self.gstates:
            self.out.xref_set_key(page, "Group", "<</S/Transparency/CS/DeviceRGB>>")


def _css_filter(fn: str, args: str):
    """Funkcja filtra z CSS jako element SVG (albo None)."""
    text = args.strip()
    a = max(0.0, css.number(text.rstrip("% "), 1.0) / (100 if text.endswith("%") else 1))
    if fn == "grayscale" or fn == "saturate":
        return ET.Element("feColorMatrix", type="saturate", values=num(max(0.0, 1 - min(a, 1.0) if fn == "grayscale" else a)))
    if fn == "hue-rotate":
        m = re.match(r"\s*([-+.\d]+)\s*(deg|rad|grad|turn)?", args)
        k = {"rad": 180 / math.pi, "grad": 0.9, "turn": 360.0}.get(m[2], 1.0) if m else 0.0
        return ET.Element("feColorMatrix", type="hueRotate", values=num(css.number(m[1], 0.0) * k if m else 0.0))
    if fn == "sepia":
        k = 1 - min(a, 1.0)
        rows = ((.393 + .607 * k, .769 - .769 * k, .189 - .189 * k), (.349 - .349 * k, .686 + .314 * k, .168 - .168 * k),
                (.272 - .272 * k, .534 - .534 * k, .131 + .869 * k))
        return ET.Element("feColorMatrix", values=" ".join(f"{num(r)} {num(g)} {num(b)} 0 0" for r, g, b in rows) + " 0 0 0 1 0")
    funcs = {"opacity": ("A", dict(type="linear", slope=num(min(a, 1.0)))), "brightness": ("RGB", dict(type="linear", slope=num(a))),
             "contrast": ("RGB", dict(type="linear", slope=num(a), intercept=num(0.5 - a / 2))),
             "invert": ("RGB", dict(type="table", tableValues=f"{num(min(a, 1.0))} {num(1 - min(a, 1.0))}"))}.get(fn)
    if funcs is None:
        return None
    el = ET.Element("feComponentTransfer")
    el.extend(ET.Element("feFunc" + c, funcs[1]) for c in funcs[0])
    return el


class _NoView:
    """Obraz nie ma viewBox – preserveAspectRatio liczy się względem jego wymiarów."""

    def __init__(self, el) -> None:
        self.el = el

    def get(self, name):
        return None if name == "viewBox" else self.el.get(name)


def parse(data: bytes):
    if data[:2] == b"\x1f\x8b":
        try:
            with gzip.GzipFile(fileobj=io.BytesIO(data)) as fh:
                data = fh.read(MAX_XML + 1)
        except (OSError, EOFError, zlib.error) as exc:
            raise ConvertError("damaged", repr(exc))
    if len(data) > MAX_XML:
        raise ConvertError("too_big", "svg")
    try:
        root = ET.fromstring(data)
    except (ET.ParseError, LookupError, ValueError) as exc:
        raise ConvertError("damaged", repr(exc))
    if css.local(root.tag) != "svg":
        raise ConvertError("damaged", "svg")
    return root


def render(data: bytes, out, nested: int = 0) -> "set[str]":
    """Dopisuje do out stronę z rysunkiem. Zwraca uwagi."""
    svg = Svg(parse(data), out)
    svg.nested = nested
    svg.render()
    return svg.notes


def convert(path: str, fmt: "Format | None" = None) -> Converted:
    with open(path, "rb") as fh:
        data = fh.read(MAX_XML + 1)
    if len(data) > MAX_XML:
        raise ConvertError("too_big", "svg")
    out = fitz.open()
    try:
        try:
            notes = render(data, out)
        except RecursionError:
            raise ConvertError("too_big", "recursion")
        return Converted(out.tobytes(garbage=3, deflate=True), tuple(sorted(notes)))
    finally:
        out.close()
