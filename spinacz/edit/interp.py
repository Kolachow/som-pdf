"""Treść strony → PageDom: śledzi stan graficzny dokładnie tak, jak robi to silnik rysujący."""
from __future__ import annotations

from collections import Counter

import pymupdf as fitz
from pymupdf import mupdf

from . import lexer
from .dom import (BLACK_FILL, BLACK_STROKE, EVERYTHING, GROUP, IDENTITY, IMAGE, MAX_CLIPS, PATH, SHADING, TEXT, Anchor, Box, Clip, Matrix,
                  NativeColor, Node, PageDom, Scope, TextState, apply, mul)
from .fonts import PdfFont
from .resources import identity, lookup, own, page_resources, present

MAX_FORMS = 12
MAX_STACK = 512
MAX_OPS = 3_000_000
_CONSTRUCT = frozenset(("m", "l", "c", "v", "y", "h", "re"))
_PAINT = frozenset(("S", "s", "f", "F", "f*", "B", "B*", "b", "b*", "n"))
_STROKES = frozenset(("S", "s", "B", "B*", "b", "b*"))
_SPOKEN = ("ActualText", "Alt", "E")
_DEVICE = {"g": b"/DeviceGray cs", "rg": b"/DeviceRGB cs", "k": b"/DeviceCMYK cs",
           "G": b"/DeviceGray CS", "RG": b"/DeviceRGB CS", "K": b"/DeviceCMYK CS"}
_DEVICE_SPACES = frozenset(_DEVICE.values())


class _State:
    """Stan graficzny zapamiętywany przez q."""
    __slots__ = ("ctm", "clip", "fill", "stroke", "fill_space", "stroke_space", "width", "ca", "stroke_ca", "mask", "odd", "font",
                 "font_name", "size", "tc", "tw", "th", "tl", "rise", "render", "within")

    def __init__(self, ctm: Matrix) -> None:
        self.ctm, self.clip = ctm, EVERYTHING
        self.fill, self.stroke, self.fill_space, self.stroke_space = BLACK_FILL, BLACK_STROKE, _DEVICE["g"], _DEVICE["G"]
        self.width = self.ca = self.stroke_ca = 1.0
        self.mask = self.odd = False                       # maska przezroczystości; przycięcie inne niż prostokąt
        self.font, self.font_name, self.size = None, "", 0.0
        self.tc = self.tw = self.tl = self.rise = 0.0
        self.th, self.render = 1.0, 0
        self.within: "tuple[int, ...]" = ()                 # numery przycięć (Interpreter.clips)

    def copy(self) -> "_State":
        s = _State.__new__(_State)
        for k in _State.__slots__:
            setattr(s, k, getattr(self, k))
        return s


class _Frame:
    """q … Q w jednym strumieniu."""
    __slots__ = ("at", "ctm", "clip", "held", "nodes", "clips")

    def __init__(self, at: int, st: _State) -> None:
        self.at, self.ctm, self.clip, self.held, self.nodes, self.clips = at, st.ctm, st.clip, st.mask or st.odd, [], False


def _num(args: list, i: int = -1) -> float:
    v = args[i] if -len(args) <= i < len(args) else 0.0
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else 0.0


def _nums(args: list, n: int) -> "tuple[float, ...] | None":
    v = args[-n:]
    if len(v) < n or any(not isinstance(x, (int, float)) or isinstance(x, bool) for x in v):
        return None
    return tuple(map(float, v))


def _code(buf: bytes, op: lexer.Op) -> bytes:
    return b" ".join(buf[op.start:op.end].split())


def _matrix(obj) -> Matrix:
    if not mupdf.pdf_is_array(obj) or mupdf.pdf_array_len(obj) < 6:
        return IDENTITY
    return tuple(mupdf.pdf_array_get_real(obj, i) for i in range(6))


def _transformed(m: Matrix, box: Box) -> Box:
    return Box.of([apply(m, box.x0, box.y0), apply(m, box.x1, box.y0), apply(m, box.x0, box.y1), apply(m, box.x1, box.y1)])


def _is_rect(points: list, names: set, m: Matrix) -> bool:
    """Czy ścieżka jest jednym prostokątem o bokach równoległych do boków strony."""
    pts = [apply(m, *p) for p in (points if len(points) < 6 else points[:6])]
    if len(pts) == 5 and max(abs(pts[0][0] - pts[4][0]), abs(pts[0][1] - pts[4][1])) < 1e-3:
        pts.pop()
    if len(pts) != 4 or names - {"re", "m", "l", "h"} or "re" in names and len(names - {"h"}) > 1:
        return False
    if "re" in names:                                       # punkty leżą po skosie: x y, x+w y, x y+h, x+w y+h
        pts = [pts[0], pts[1], pts[3], pts[2]]
    flat = [abs(a[1] - b[1]) < 1e-3 for a, b in zip(pts, pts[1:] + pts[:1])]
    tall = [abs(a[0] - b[0]) < 1e-3 for a, b in zip(pts, pts[1:] + pts[:1])]
    return all(flat[::2]) and all(tall[1::2]) or all(tall[::2]) and all(flat[1::2])


class _Interpreter:
    def __init__(self, doc: fitz.Document, want_glyphs: bool) -> None:
        self.doc = doc
        self.pdf = fitz._as_pdf_document(doc)
        self.want_glyphs = want_glyphs
        self.nodes: list[Node] = []
        self.streams: dict = {}
        self.forms: dict = {}
        self.fonts: dict = {}
        self.data: dict = {}                               # treść formularzy
        self.stats: Counter = Counter()
        self.ops = 0
        self.res: tuple = ()
        self.clips: "list[Clip]" = []
        self.said: tuple = ()                               # oznaczenia z tekstem zastępczym wokół formularza

    # ---- zasoby -----------------------------------------------------------------------------

    def font(self, obj):
        if obj is not None and not mupdf.pdf_is_dict(obj):
            obj = None
        key = None if obj is None else mupdf.pdf_to_num(obj) or id(obj)
        if key not in self.fonts:
            try:
                self.fonts[key] = PdfFont(self.pdf, obj)
            except Exception:
                self.fonts[key] = None
                self.stats["bad_font"] += 1
        return self.fonts[key]

    # ---- obiekty ----------------------------------------------------------------------------

    def add(self, kind: str, path: tuple, start: int, end: int, st: _State, bbox: Box, frames: list, marks: list, **kw) -> Node:
        node = Node(len(self.nodes), kind, Anchor(path, start, end), st.ctm, bbox & st.clip if kind != TEXT else bbox,
                    st.fill, st.stroke, width=st.width, clip=st.clip, within=st.within, res=self.res,
                    alpha=st.stroke_ca if kw.get("paint") in ("S", "s") else st.ca, **kw)
        node.cut = kind == SHADING or any(abs(a - b) > 0.5 for a, b in zip(node.bbox, bbox))
        node.held = st.mask or st.odd
        for layer, mcid, spoken in reversed(marks):
            if layer:
                node.layer = node.layer or layer
                node.layers += (layer,)
            if mcid is not None and node.mcid is None:
                node.mcid = mcid
            if spoken is not None:
                node.spoken += ((path, *spoken),)
        node.spoken += self.said
        self.nodes.append(node)
        for f in frames:
            f.nodes.append(node)
        return node

    def clip(self, st: _State, path: tuple, start: "int | None", end: int, box: Box, rect: bool, fixed: bool) -> "tuple[int, ...]":
        self.clips.append(Clip(len(self.clips), path, -1 if start is None else start, end, box, rect, fixed or start is None))
        return (st.within + (len(self.clips) - 1,))[:MAX_CLIPS]

    def run(self, buf: bytes, res: tuple, st: _State, path: tuple, depth: int) -> None:
        self.streams[path] = buf
        self.res = res
        stack: list[_State] = []
        frames: list[_Frame] = []
        marks: list = []                                   # (warstwa, MCID, tekst zastępczy)
        tm = tlm = IDENTITY
        points: list = []
        names: set = set()                                 # operatory bieżącej ścieżki
        start = None
        clip_pending = False
        cur = (0.0, 0.0)
        wrapped = 0.0                                      # położenie końca napisu względem początku wiersza

        def show(data: bytes, glyphs: "list | None") -> "tuple[float, Box | None, str]":
            """Rysuje jeden napis; zwraca (przesunięcie, ramka, tekst)."""
            nonlocal tm
            font = st.font
            if font is None:
                self.stats["no_font"] += 1
                return 0.0, None, ""
            total = 0.0
            base = mul((st.size * st.th, 0, 0, st.size, 0, st.rise), mul(tm, st.ctm))
            step = 0.0                                     # w układzie tekstu
            lo, hi = font.descent, font.ascent
            pts = []
            for code, n in font.codes(data):
                g = font.glyph(code)
                if g.cid < 0:
                    self.stats["no_glyph"] += 1
                    continue
                if font.wmode:
                    m4 = base[4] + step * (tm[2] * st.ctm[0] + tm[3] * st.ctm[2])
                    m5 = base[5] + step * (tm[2] * st.ctm[1] + tm[3] * st.ctm[3])
                    ox, oy = m4 - g.vx * base[0] - g.vy * base[2], m5 - g.vx * base[1] - g.vy * base[3]
                    adv = g.width * st.size + st.tc
                else:
                    ox = base[4] + step * (tm[0] * st.ctm[0] + tm[1] * st.ctm[2])
                    oy = base[5] + step * (tm[0] * st.ctm[1] + tm[1] * st.ctm[3])
                    adv = (g.width * st.size + st.tc) * st.th
                if code == 32 and n == 1:
                    adv += st.tw if font.wmode else st.tw * st.th
                step += adv
                if glyphs is not None:
                    glyphs.append((ox, oy, code))
                w = g.width if not font.wmode else 1.0
                if not pts or font.wmode:
                    pts += [(ox + lo * base[2], oy + lo * base[3]), (ox + hi * base[2], oy + hi * base[3])]
                end = (ox + w * base[0], oy + w * base[1])
                last = [(end[0] + lo * base[2], end[1] + lo * base[3]), (end[0] + hi * base[2], end[1] + hi * base[3])]
                if font.wmode:
                    pts += last
            if pts and not font.wmode:
                pts += last
            tm = mul((1, 0, 0, 1, 0, step), tm) if font.wmode else mul((1, 0, 0, 1, step, 0), tm)
            total += step
            return total, (Box.of(pts) if pts else None), font.text(data)

        def move(x: float, y: float) -> None:
            nonlocal tm, tlm, wrapped
            tm = tlm = mul((1, 0, 0, 1, x, y), tlm)
            wrapped = 0.0

        for op in lexer.operators(buf):
            self.ops += 1
            if self.ops > MAX_OPS:
                self.stats["too_long"] += 1
                return
            name, args = op.name, op.args
            # ---- stan -----------------------------------------------------------------------
            if name == "q":
                if len(stack) < MAX_STACK:
                    stack.append(st)
                    st = st.copy()
                    frames.append(_Frame(op.end, st))
            elif name == "Q":
                if stack:
                    st = stack.pop()
                    f = frames.pop()
                    if f.clips and len(f.nodes) == 1:       # większy zakres zastępuje mniejszy
                        f.nodes[0].scope = Scope(f.at, f.ctm, f.clip, f.held)
            elif name == "cm":
                m = _nums(args, 6)
                if m:
                    st.ctm = mul(m, st.ctm)
            elif name == "w":
                st.width = abs(_num(args))
            elif name == "gs":
                d = lookup(res, "ExtGState", str(args[-1]) if args else "")
                if d is not None and mupdf.pdf_is_dict(d):
                    f = mupdf.pdf_dict_gets(d, "Font")
                    if mupdf.pdf_is_array(f) and mupdf.pdf_array_len(f) >= 2:
                        st.font, st.font_name = self.font(mupdf.pdf_array_get(f, 0)), ""
                        st.size = mupdf.pdf_array_get_real(f, 1)
                    lw = mupdf.pdf_dict_gets(d, "LW")
                    if mupdf.pdf_is_number(lw):
                        st.width = abs(mupdf.pdf_to_real(lw))
                    for key, attr in (("ca", "ca"), ("CA", "stroke_ca")):
                        v = mupdf.pdf_dict_gets(d, key)
                        if mupdf.pdf_is_number(v):
                            setattr(st, attr, min(1.0, max(0.0, mupdf.pdf_to_real(v))))
                    mask = mupdf.pdf_dict_gets(d, "SMask")
                    if mupdf.pdf_is_dict(mask):
                        st.mask = True
                        for f in frames[-1:]:
                            f.clips = True                  # przesuwa się razem z obiektem – tak jak przycięcie
                    elif mupdf.pdf_is_name(mask):
                        st.mask = False
            # ---- kolory ---------------------------------------------------------------------
            elif name in ("g", "rg", "k"):
                st.fill, st.fill_space = NativeColor(_code(buf, op)), _DEVICE[name]
            elif name in ("G", "RG", "K"):
                st.stroke, st.stroke_space = NativeColor(_code(buf, op)), _DEVICE[name]
            elif name == "cs":
                st.fill_space = _code(buf, op)
                st.fill = NativeColor(st.fill_space)
            elif name == "CS":
                st.stroke_space = _code(buf, op)
                st.stroke = NativeColor(st.stroke_space)
            elif name in ("sc", "scn"):
                st.fill = NativeColor(st.fill_space and st.fill_space + b" " + _code(buf, op))
            elif name in ("SC", "SCN"):
                st.stroke = NativeColor(st.stroke_space and st.stroke_space + b" " + _code(buf, op))
            # ---- ścieżki --------------------------------------------------------------------
            elif name in _CONSTRUCT:
                if start is None:
                    start = op.start
                names.add(name)
                if name == "re":
                    v = _nums(args, 4)
                    if v:
                        x, y, w, h = v
                        points += [(x, y), (x + w, y), (x, y + h), (x + w, y + h)]
                        cur = (x, y)
                elif name != "h":
                    v = _nums(args, {"m": 2, "l": 2, "c": 6, "v": 4, "y": 4}[name])
                    if v:
                        if name == "v":
                            points.append(cur)
                        points += list(zip(v[::2], v[1::2]))
                        cur = v[-2:]
            elif name in ("W", "W*"):
                clip_pending = True
            elif name in _PAINT:
                box = Box.of([apply(st.ctm, x, y) for x, y in points]) if points else None
                if start is not None and box is not None and name != "n":
                    if name in _STROKES:
                        grow = st.width / 2 * max(abs(st.ctm[0]) + abs(st.ctm[2]), abs(st.ctm[1]) + abs(st.ctm[3]))
                        box = box.grown(max(grow, 0.3))
                    self.add(PATH, path, start, op.end, st, box, frames, marks, paint=name, clips=clip_pending)
                if clip_pending:
                    area = box or Box(0, 0, 0, 0)
                    rect = not points or _is_rect(points, names, st.ctm)
                    st.within = self.clip(st, path, start, op.end, area, rect, name != "n")
                    st.clip = st.clip & area
                    st.odd = st.odd or not rect
                    for f in frames[-1:]:
                        f.clips = True
                points, names, start, clip_pending = [], set(), None, False
            # ---- tekst ----------------------------------------------------------------------
            elif name == "BT":
                tm = tlm = IDENTITY
                wrapped = 0.0
            elif name == "Tf":
                if len(args) >= 2:
                    st.font_name = str(args[-2])
                    st.font = self.font(lookup(res, "Font", st.font_name))
                    st.size = _num(args)
            elif name == "Tc":
                st.tc = _num(args)
            elif name == "Tw":
                st.tw = _num(args)
            elif name == "TL":
                st.tl = _num(args)
            elif name == "Ts":
                st.rise = _num(args)
            elif name == "Tz":
                st.th = _num(args) / 100.0
            elif name == "Tr":
                st.render = int(_num(args))
            elif name in ("Td", "TD"):
                v = _nums(args, 2)
                if v:
                    if name == "TD":
                        st.tl = -v[1]
                    move(*v)
            elif name == "Tm":
                m = _nums(args, 6)
                if m:
                    tm = tlm = m
                    wrapped = 0.0
            elif name == "T*":
                move(0, -st.tl)
            elif name in ("Tj", "TJ", "'", '"'):
                if name == '"' and len(args) >= 3:
                    st.tw, st.tc = _num(args, -3), _num(args, -2)
                if name in ("'", '"'):
                    move(0, -st.tl)
                at, before, box, text = tm, wrapped, None, []
                glyphs: "list | None" = [] if self.want_glyphs else None
                advance = 0.0
                parts = args[-1:]
                if name == "TJ":                            # wymaga tablicy (bez tablic w środku), pozostałe – napisu
                    parts = args[-1] if args and isinstance(args[-1], list) else []
                    parts = [] if any(isinstance(p, list) for p in parts) else parts
                for part in parts:
                    if isinstance(part, bytes):
                        step, b, s = show(part, glyphs)
                        box = b if box is None else box | b if b is not None else box
                        text.append(s)
                        advance += step
                    elif isinstance(part, (int, float)) and not isinstance(part, bool) and name == "TJ":
                        vertical = st.font is not None and st.font.wmode
                        d = -part / 1000.0 * st.size * (1.0 if vertical else st.th)
                        tm = mul((1, 0, 0, 1, 0, d), tm) if vertical else mul((1, 0, 0, 1, d, 0), tm)
                        advance += d
                        if part < -200 and text:
                            text.append(" ")
                wrapped = before + advance
                if box is None:
                    x, y = apply(mul(at, st.ctm), 0, 0)
                    box = Box(x, y, x, y)
                self.add(TEXT, path, op.start, op.end, st, box, frames, marks, string="".join(text), glyphs=glyphs,
                         text=TextState(name, st.font, st.font_name, st.size, st.tc, st.tw, st.th, st.tl, st.rise, st.render,
                                        at, tlm, advance, wrapped, (st.ca, st.stroke_ca)))
                if st.render >= 4:
                    st.odd = True                           # napis przycina to, co za nim
            # ---- obrazy, formularze, cieniowanie ----------------------------------------------
            elif name == "BI":
                self.add(IMAGE, path, op.start, op.end, st, _transformed(st.ctm, Box(0, 0, 1, 1)), frames, marks)
            elif name == "sh":
                self.add(SHADING, path, op.start, op.end, st, st.clip, frames, marks, name=str(args[-1]) if args else "")
            elif name == "Do" and args:
                self.xobject(str(args[-1]), op, res, st, path, depth, frames, marks)
            # ---- oznaczenia -----------------------------------------------------------------
            elif name in ("BMC", "BDC"):
                marks.append(self.mark(op, res) if name == "BDC" else ("", None, None))
            elif name == "EMC":
                if marks:
                    marks.pop()

    def mark(self, op: lexer.Op, res: tuple) -> tuple:
        args = op.args
        if len(args) < 2:
            return "", None, None
        tag, props = str(args[-2]), args[-1]
        if isinstance(props, dict):
            mcid, words = props.get("MCID"), any(k in props for k in _SPOKEN)
            mcid = mcid if isinstance(mcid, int) else None
            return "", mcid, self.silent(op, tag, mcid) if words else None
        d = lookup(res, "Properties", str(props))
        if tag == "OC":
            return str(props), None, None
        if d is None or not mupdf.pdf_is_dict(d):
            return "", None, None
        mcid = mupdf.pdf_dict_gets(d, "MCID")
        mcid = mupdf.pdf_to_int(mcid) if mupdf.pdf_is_int(mcid) else None
        words = any(present(mupdf.pdf_dict_gets(d, k)) for k in _SPOKEN)
        return "", mcid, self.silent(op, tag, mcid) if words else None

    @staticmethod
    def silent(op: lexer.Op, tag: str, mcid: "int | None") -> "tuple[int, int, bytes]":
        """To samo oznaczenie bez tekstu zastępczego (po zmianie napisu byłby nieprawdziwy)."""
        code = lexer.named(tag) + (b" <</MCID %d>> BDC" % mcid if mcid is not None else b" BMC")
        return op.start, op.end, b" " + code + b" "

    @staticmethod
    def own_layer(node: Node, obj) -> None:
        layer = mupdf.pdf_to_num(mupdf.pdf_dict_gets(obj, "OC"))
        if layer:
            node.layers += (f"#{layer}",)
            node.layer = node.layer or f"#{layer}"

    def xobject(self, name: str, op: lexer.Op, res: tuple, st: _State, path: tuple, depth: int, frames: list, marks: list) -> None:
        obj = lookup(res, "XObject", name)
        if obj is None or not mupdf.pdf_is_stream(obj):
            self.stats["no_xobject"] += 1
            return
        num = mupdf.pdf_to_num(obj)
        if mupdf.pdf_to_name(mupdf.pdf_dict_gets(obj, "Subtype")) == "Image":
            node = self.add(IMAGE, path, op.start, op.end, st, _transformed(st.ctm, Box(0, 0, 1, 1)), frames, marks, name=name, xref=num)
            self.own_layer(node, obj)
            return
        inner = st.copy()
        # kolor spoza przestrzeni urządzenia ma nazwę z zasobów strony – w formularzu nie da się do niego wrócić
        if st.fill_space not in _DEVICE_SPACES:
            inner.fill, inner.fill_space = NativeColor(b""), b""
        if st.stroke_space not in _DEVICE_SPACES:
            inner.stroke, inner.stroke_space = NativeColor(b""), b""
        inner.ctm = mul(_matrix(mupdf.pdf_dict_gets(obj, "Matrix")), st.ctm)
        bbox = mupdf.pdf_dict_gets(obj, "BBox")
        area = st.clip
        if mupdf.pdf_is_array(bbox) and mupdf.pdf_array_len(bbox) >= 4:
            v = [mupdf.pdf_array_get_real(bbox, i) for i in range(4)]
            area = _transformed(inner.ctm, Box(min(v[0], v[2]), min(v[1], v[3]), max(v[0], v[2]), max(v[1], v[3])))
            inner.clip = inner.clip & area
            flat = min(abs(inner.ctm[0]), abs(inner.ctm[1])) < 1e-6 and min(abs(inner.ctm[2]), abs(inner.ctm[3])) < 1e-6
            inner.within = self.clip(inner, path, None, op.end, area, flat, True)
        if own(obj):
            inner.font_name = ""                            # nazwa z zasobów strony może tu znaczyć inną czcionkę
        group = self.add(GROUP, path, op.start, op.end, st, area, frames, marks, name=name, xref=num)
        self.own_layer(group, obj)
        kind = mupdf.pdf_dict_gets(obj, "Group")
        if mupdf.pdf_is_dict(kind) and mupdf.pdf_to_name(mupdf.pdf_dict_gets(kind, "S")) == "Transparency":
            group.grouped = True
            inner.ca = inner.stroke_ca = 1.0                # krycie dotyczy już całej grupy
        self.stats["forms"] += 1
        where = path + (op.start,)
        if depth >= MAX_FORMS or any(self.forms.get(where[:i], ("", 0))[1] == num for i in range(1, len(where))):
            self.stats["deep"] += 1                         # formularz w samym sobie
            return
        self.forms[where] = (name, num)
        first = len(self.nodes)
        if num not in self.data:
            try:
                self.data[num] = self.doc.xref_stream(num) or b""
            except Exception:
                self.data[num] = b""
                self.stats["bad_form"] += 1
        said = self.said
        self.said = tuple((path, *s) for *_, s in marks if s is not None) + said
        self.run(self.data[num], own(obj) + res, inner, where, depth + 1)
        self.res, self.said = res, said
        group.children = list(range(first, len(self.nodes)))


def interpret(doc: fitz.Document, pno: int, glyphs: bool = False) -> PageDom:
    page = doc[pno]
    it = _Interpreter(doc, glyphs)
    it.run(page.read_contents() or b"", (page_resources(doc, page.xref),), _State(IDENTITY), (), 0)
    it.stats["ops"] = it.ops
    return PageDom(it.nodes, it.streams, it.forms, identity(doc, pno), dict(it.stats), it.clips)
