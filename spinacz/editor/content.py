"""Oryginalna treść strony w edytorze: co da się zaznaczyć, w co trafia mysz i jak zmiany obiektów (Obj rodzaju PART)
zamieniają się na zmiany bajtów (edit.patch)."""
from __future__ import annotations

import math
from dataclasses import replace

import pymupdf as fitz
from pymupdf import mupdf
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QImage, QPainterPath, QPainterPathStroker, QTransform

from ..edit import colors, dom as D
from ..edit.delta import Delta
from ..edit.dom import Box, Matrix, Node, PageDom, apply, inverse, mul
from ..edit.isolate import Scratch
from ..edit.patch import PatchSet, paints, parse_path
from ..edit.resources import get, lookup
from ..pdfcore import FITZ_LOCK
from .objects import IMAGE, PART, UNKNOWN, WHOLE, Obj, Part, new_id, part_matrix, placed

EDITABLE = (D.IMAGE, D.PATH, D.SHADING, D.GROUP)
MIN_FRAME = 0.5                                             # pt – linia też musi mieć pole, za które da się ją złapać
PAGE_LIKE = 0.9                                             # grupa na prawie całą stronę to tylko opakowanie treści
MAX_NODES = 1500                                            # tyle węzłów da się jeszcze poprawiać ręcznie
SPRITE_PIXELS = 4_000_000


def node_of(oid: int) -> "int | None":
    """Numer węzła, którego dotyczy obiekt o tym id."""
    return -oid - 1 if oid < 0 else None


def id_of(node: int) -> int:
    return -node - 1


class Content:
    """Spis obiektów jednej strony (układ ekranu)."""

    def __init__(self, doc, pno: int, dom: PageDom, matrix: Matrix, size: "tuple[float, float]") -> None:
        self.doc, self.pno, self.dom, self.matrix, self.size = doc, pno, dom, matrix, size
        self.to_screen = inverse(matrix)
        self.parent: "dict[int, int]" = {}                  # obiekt → grupa, w której leży
        groups = {}
        for n in dom.nodes:
            if n.anchor.path:
                self.parent[n.id] = groups.get(n.anchor.path, -1)
            if n.kind == D.GROUP:
                groups[n.anchor.path + (n.anchor.start,)] = n.id
        self._objs: "dict[int, Obj | None]" = {}
        self._paths: "dict[int, QPainterPath]" = {}
        self._boxes: "dict[int, tuple]" = {}
        self._hidden = self._hidden_layers()
        self._scratch: "Scratch | None" = None
        self._sprites: "dict[tuple, tuple]" = {}
        self._wrap = {n.id for n in dom.nodes if n.kind == D.GROUP and n.children and self._page_like(n)}
        self.leaves = [n.id for n in dom.nodes if n.kind != D.GROUP and self._visible(n)]

    def close(self) -> None:
        if self._scratch is not None:
            self._scratch.close()
            self._scratch = None
        self._sprites.clear()

    # ------------------------------------------------------------- spis
    def _hidden_layers(self) -> "set[str]":
        off = {x for x, layer in (self.doc.get_ocgs() or {}).items() if not layer.get("on", True)}
        out: "set[str]" = set()
        if off:
            for n in self.dom.nodes:
                if n.layer and n.layer not in out:
                    d = lookup(n.res, "Properties", n.layer)
                    if d is not None and mupdf.pdf_to_num(d) in off:
                        out.add(n.layer)
        return out

    def _visible(self, n: Node) -> bool:
        b = n.bbox
        if n.layer and n.layer in self._hidden:
            return False
        if not all(map(math.isfinite, b)) or max(abs(v) for v in b) > 1e6:
            return n.kind in (D.SHADING, D.PATH) and max(b.x1 - b.x0, b.y1 - b.y0) > 0
        return max(b.x1 - b.x0, b.y1 - b.y0) > 0.01

    def box(self, i: int) -> "tuple[float, float, float, float]":
        """Ramka obiektu na ekranie, przycięta do strony z zapasem."""
        if i not in self._boxes:
            b, m = self.dom.nodes[i].bbox, self.to_screen
            pts = [apply(m, x, y) for x, y in ((b.x0, b.y0), (b.x1, b.y0), (b.x0, b.y1), (b.x1, b.y1))]
            s = Box.of(pts)
            self._boxes[i] = tuple(s & Box(-self.size[0], -self.size[1], 2 * self.size[0], 2 * self.size[1])) \
                if max(abs(v) for v in s) > 1e5 else tuple(s)
        return self._boxes[i]

    def _page_like(self, n: Node) -> bool:
        x0, y0, x1, y1 = self.box(n.id)
        w, h = min(x1, self.size[0]) - max(x0, 0.0), min(y1, self.size[1]) - max(y0, 0.0)
        return w > 0 and h > 0 and w * h >= PAGE_LIKE * self.size[0] * self.size[1]

    def large(self, i: int) -> bool:
        """Tło strony: przeciąganie po nim zaznacza to, co na nim leży."""
        x0, y0, x1, y1 = self.box(i)
        w, h = min(x1, self.size[0]) - max(x0, 0.0), min(y1, self.size[1]) - max(y0, 0.0)
        return w > 0 and h > 0 and w * h >= 0.8 * self.size[0] * self.size[1]

    def editable(self, i: int) -> bool:
        n = self.dom.nodes[i]
        return n.kind in EDITABLE and i not in self._wrap and self._shows(i)

    def _shows(self, i: int) -> bool:
        """Biała kartka rysowana jako tło nie jest obiektem, który ktokolwiek chciałby zaznaczyć."""
        n = self.dom.nodes[i]
        if n.kind == D.PATH and paints(n.paint) == ("f", False) and self.large(i):
            return self.color(n.fill, n) != "#FFFFFF"
        return True

    @staticmethod
    def color(c: D.NativeColor, n: Node) -> str:
        with FITZ_LOCK:
            return colors.rgb(c, n.res) or UNKNOWN

    def ancestors(self, i: int) -> "list[int]":
        """Grupy, w których leży obiekt: od najbliższej."""
        out = []
        i = self.parent.get(i, -1)
        while i >= 0:
            out.append(i)
            i = self.parent.get(i, -1)
        return out

    def outer(self, i: int, inside: "int | None") -> "int | None":
        """Obiekt, który zaznacza się kliknięciem liścia i: największa grupa (w otwartej grupie – jej część)."""
        chain = [i, *self.ancestors(i)]
        if inside is not None:
            if inside not in chain:
                return None
            chain = chain[:chain.index(inside)]
        return next((x for x in reversed(chain) if self.editable(x)), None)

    def core(self, i: int) -> int:
        """Grupa, w której naprawdę coś leży: bez opakowań, które zawierają tylko jedną następną grupę."""
        while True:
            inner = [k for k in self.dom.nodes[i].children if self.parent.get(k) == i and self._visible(self.dom.nodes[k])]
            if len(inner) != 1 or self.dom.nodes[inner[0]].kind != D.GROUP or not self.editable(inner[0]):
                return i
            i = inner[0]

    def tops(self, inside: "int | None" = None) -> "list[int]":
        """Wszystko, co można zaznaczyć na tym poziomie."""
        seen: "dict[int, None]" = {}
        for i in self.leaves:
            k = self.outer(i, inside)
            if k is not None:
                seen[k] = None
        return list(seen)

    # ------------------------------------------------------------- obiekt
    def frame(self, i: int) -> "tuple[float, float, float, float, float]":
        n = self.dom.nodes[i]
        if n.kind == D.IMAGE:
            m = mul(n.ctm, self.to_screen)
            (ux, uy), (vx, vy) = m[:2], m[2:4]
            w, h = math.hypot(ux, uy), math.hypot(vx, vy)
            whole = Box.of([apply(n.ctm, *p) for p in ((0, 0), (1, 0), (0, 1), (1, 1))])
            seen = all(abs(a - b) < 0.5 for a, b in zip(whole, n.bbox))
            if seen and w > MIN_FRAME and h > MIN_FRAME and abs(ux * vx + uy * vy) < 1e-3 * w * h and abs(ux * uy) > 1e-3 * w * w:
                a = math.degrees(math.atan2(uy, ux))        # obraz wstawiony pod kątem: ramka też
                while a > 90:
                    a -= 180
                while a <= -90:
                    a += 180
                cx, cy = apply(m, 0.5, 0.5)
                return cx - w / 2, cy - h / 2, w, h, round(a, 4)
        x0, y0, x1, y1 = self._extent(i)
        if x1 - x0 < MIN_FRAME:
            x0, x1 = (x0 + x1 - MIN_FRAME) / 2, (x0 + x1 + MIN_FRAME) / 2
        if y1 - y0 < MIN_FRAME:
            y0, y1 = (y0 + y1 - MIN_FRAME) / 2, (y0 + y1 + MIN_FRAME) / 2
        return x0, y0, x1 - x0, y1 - y0, 0.0

    def _extent(self, i: int) -> tuple:
        n = self.dom.nodes[i]
        box = Box(*self.box(i))
        if n.kind == D.GROUP:                               # tyle, ile zajmuje jej zawartość
            inner = [Box(*self.box(k)) for k in n.children if self.dom.nodes[k].kind != D.GROUP and self._visible(self.dom.nodes[k])]
            if inner:
                got = inner[0]
                for b in inner[1:]:
                    got = got | b
                box = got & box
        return box

    def obj(self, i: int) -> "Obj | None":
        """Obiekt strony taki, jaki jest."""
        if i not in self._objs:
            self._objs[i] = self._obj(i) if 0 <= i < len(self.dom.nodes) and self.editable(i) else None
        return self._objs[i]

    def _obj(self, i: int) -> Obj:
        n = self.dom.nodes[i]
        x, y, w, h, angle = full = self.frame(i)
        fill = stroke = ""
        width, can = 0.0, (False, False)
        if n.kind == D.PATH:
            f, s = paints(n.paint)
            fill = self.color(n.fill, n) if f else ""
            stroke = self.color(n.stroke, n) if s else ""
            width = round(n.width * self._unit(n), 4)
            can = (True, True)
        elif n.kind == D.IMAGE and self._stencil(n):
            fill, can = self.color(n.fill, n), (True, False)
        part = Part(i, n.kind, full, (fill, stroke, width, n.alpha), can)
        return Obj(PART, x, y, w, h, id=id_of(i), angle=angle, opacity=n.alpha, fill=fill, stroke=stroke, width=width, part=part)

    @staticmethod
    def _unit(n: Node) -> float:
        m = n.ctm
        return math.sqrt(abs(m[0] * m[3] - m[1] * m[2]))

    def _stencil(self, n: Node) -> bool:
        """Obraz jednokolorowy: kształt wypełniany bieżącym kolorem."""
        if not n.xref:
            return False
        with FITZ_LOCK:
            obj = get(mupdf.pdf_load_object(fitz._as_pdf_document(self.doc), n.xref), "ImageMask")
            return obj is not None and bool(mupdf.pdf_to_bool(obj))

    # ------------------------------------------------------------- trafianie
    def path(self, i: int) -> QPainterPath:
        """Ścieżka obiektu na ekranie."""
        if i not in self._paths:
            n = self.dom.nodes[i]
            raw = self.dom.streams[n.anchor.path][n.anchor.start:n.anchor.end]
            self._paths[i] = qt_path(parse_path(raw), mul(n.ctm, self.to_screen))
            if paints(n.paint)[0] == "f":
                self._paths[i].setFillRule(Qt.WindingFill)
        return self._paths[i]

    def _touches(self, i: int, x: float, y: float, margin: float, o: "Obj | None" = None) -> bool:
        n = self.dom.nodes[i]
        x0, y0, x1, y1 = self.box(i)
        if o is not None:
            fx, fy, fw, fh, angle = o.part.full
            if n.kind == D.IMAGE:                           # tyle, ile z niego zostało
                lx, ly = apply(inverse(placed(*o.part.full)), x, y)
                left, top, right, bottom = o.part.crop
                return left * fw - margin <= lx <= right * fw + margin and top * fh - margin <= ly <= bottom * fh + margin
            if o.part.nodes:
                x0, y0, x1, y1 = fx, fy, fx + fw, fy + fh
        if not (x0 - margin <= x <= x1 + margin and y0 - margin <= y <= y1 + margin):
            return False
        if n.kind == D.IMAGE:
            m = inverse(mul(n.ctm, self.to_screen))
            if m is None:
                return True
            lx, ly = apply(m, x, y)
            return -0.02 <= lx <= 1.02 and -0.02 <= ly <= 1.02
        if n.kind != D.PATH:
            return True
        p = self.path(i) if o is None or not o.part.nodes else qt_path(o.part.nodes, mul(n.ctm, self.to_screen))
        fill, stroke = paints(n.paint)
        width = n.width * self._unit(n)
        if o is not None:
            fill, stroke, width = o.fill, bool(o.stroke), o.width
        if fill and p.contains(QPointF(x, y)):
            return True
        if p.elementCount() > 4000:
            return bool(stroke)
        pen = QPainterPathStroker()
        pen.setWidth(max(width if stroke else 0.0, 2 * margin if stroke or min(x1 - x0, y1 - y0) < 2 * margin else 0.01))
        return pen.createStroke(p).contains(QPointF(x, y))

    def hit(self, x: float, y: float, margin: float, inside: "int | None" = None, objs: "tuple[Obj, ...]" = ()) -> "int | None":
        """Najwyżej leżący obiekt pod punktem; objs – obiekty zmienione (mogą leżeć gdzie indziej)."""
        points: "dict[int, tuple]" = {}                     # węzeł → punkt w układzie, w którym był przed zmianą
        gone: "set[int]" = set()
        changed: "dict[int, Obj]" = {}
        parts = sorted((o for o in objs if o.kind == PART), key=lambda o: len(self.dom.nodes[o.part.node].anchor.path))
        for o in parts:
            i = o.part.node
            ids = (i, *self.dom.nodes[i].children)
            if o.part.removed:
                gone.update(ids)
                continue
            changed[i] = o
            back = inverse(part_matrix(o))
            if back is not None:
                for k in ids:
                    points[k] = apply(back, *points.get(k, (x, y)))
        for i in reversed(self.leaves):
            if i in gone:
                continue
            if self._touches(i, *points.get(i, (x, y)), margin, changed.get(i)):
                k = self.outer(i, inside)
                if k is not None:
                    return k
        return None

    def shape(self, o: Obj) -> tuple:
        """Ścieżka obiektu (układ obiektu)."""
        if o.part.nodes:
            return o.part.nodes
        n = self.dom.nodes[o.part.node]
        return parse_path(self.dom.streams[n.anchor.path][n.anchor.start:n.anchor.end])

    def shape_matrix(self, o: Obj) -> Matrix:
        """Układ obiektu → ekran, z przesunięciem."""
        return mul(mul(self.dom.nodes[o.part.node].ctm, self.to_screen), part_matrix(o))

    def reshaped(self, o: Obj, shape) -> Obj:
        """Obiekt z nową ścieżką; ramka dopasowuje się do niej, a przesunięcie zostaje."""
        n = self.dom.nodes[o.part.node]
        m = part_matrix(o)
        r = qt_path(shape, mul(n.ctm, self.to_screen)).boundingRect()
        grow = max(o.width / 2, 0.3) if o.stroke else 0.0
        x, y, w, h = r.x() - grow, r.y() - grow, r.width() + 2 * grow, r.height() + 2 * grow
        if w < MIN_FRAME:
            x, w = x + (w - MIN_FRAME) / 2, MIN_FRAME
        if h < MIN_FRAME:
            y, h = y + (h - MIN_FRAME) / 2, MIN_FRAME
        nw, nh = w * o.w / o.part.full[2], h * o.h / o.part.full[3]
        cx, cy = apply(m, x + w / 2, y + h / 2)
        return replace(o, x=cx - nw / 2, y=cy - nh / 2, w=nw, h=nh,
                       part=o.part._replace(nodes=tuple(shape), full=(x, y, w, h, 0.0)))

    def within(self, x0: float, y0: float, x1: float, y1: float, inside: "int | None" = None) -> "list[int]":
        """Obiekty, które w całości mieszczą się w prostokącie."""
        out = []
        for i in self.tops(inside):
            b = self._extent(i)
            if b[0] >= x0 - .01 and b[1] >= y0 - .01 and b[2] <= x1 + .01 and b[3] <= y1 + .01:
                out.append(i)
        return out

    # ------------------------------------------------------------- zmiany
    def same(self, o: Obj) -> bool:
        """Czy obiekt niczym nie różni się od oryginału."""
        return o == self.obj(o.part.node)

    def patch(self, ps: PatchSet, o: Obj, images, place: bool = True) -> None:
        """Dokłada do łatki zmiany obiektu. place=False – bez przesunięcia (wygląd w pierwotnym miejscu)."""
        part, node = o.part, self.dom.nodes[o.part.node]
        if part.removed:
            ps.delete(node)
            return
        fill, stroke, width, alpha = part.was
        if o.fill != fill:
            ps.recolor(node, colors.native(o.fill, node.fill, False) if o.fill else D.NativeColor(b""))
        if o.stroke != stroke:
            ps.recolor(node, colors.native(o.stroke, node.stroke, True) if o.stroke else D.NativeColor(b""), True)
        if o.width != width or o.stroke and not stroke:
            ps.width(node, o.width / max(self._unit(node), 1e-9))
        if o.opacity != alpha:
            ps.alpha(node, o.opacity)
        if part.nodes:
            ps.reshape(node, part.nodes)
        to_page = self._frame_matrix(part)
        if part.crop != WHOLE:
            left, top, right, bottom = part.crop
            ps.crop(node, [apply(to_page, x, y) for x, y in ((left, top), (right, top), (right, bottom), (left, bottom))])
        if part.image:
            w, h = images.size(part.image)
            ps.replace_image(node, images.resources[part.image], mul((1 / w, 0.0, 0.0, -1 / h, 0.0, 1.0), to_page))
        if place:
            m = part_matrix(o)
            if m != (1.0, 0.0, 0.0, 1.0, 0.0, 0.0):
                ps.transform(node, mul(mul(self.to_screen, m), self.matrix))

    def _frame_matrix(self, part: Part) -> Matrix:
        """Ułamki boków pierwotnej ramki (y w dół) → strona PDF."""
        x, y, w, h, angle = part.full
        return mul(mul((w, 0.0, 0.0, h, 0.0, 0.0), placed(x, y, w, h, angle)), self.matrix)

    def delta(self, objs: "tuple[Obj, ...]", images) -> "Delta | None":
        parts = [o for o in objs if o.kind == PART]
        if not parts:
            return None
        ps = PatchSet(self.dom)
        for o in parts:
            self.patch(ps, o, images)
        return ps.delta()

    def cut(self, o: Obj) -> bool:
        """Czy obiekt w nowym miejscu byłby przycięty (leży we wspólnym przycięciu kilku obiektów albo w grupie)."""
        n = self.dom.nodes[o.part.node]
        moved = part_matrix(o) != (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
        if not moved and not o.part.nodes:
            return False
        if n.scope is None and n.cut:
            return moved
        clip = n.scope.clip if n.scope is not None else n.clip
        if clip == D.EVERYTHING:
            return False
        m = self.matrix
        box = Box.of([apply(m, *p) for p in o.corners()])
        page = Box.of([apply(m, *p) for p in ((0, 0), (self.size[0], 0), (0, self.size[1]), self.size)])
        box = box & page
        c = clip.grown(0.6)
        return not (c.x0 <= box.x0 and c.y0 <= box.y0 and c.x1 >= box.x1 and c.y1 >= box.y1)

    def alike(self, o: Obj, xref: int, objs: "tuple[Obj, ...]", source: "Content") -> "tuple[Obj, ...]":
        """Obiekty tej strony po takiej samej zmianie tego samego obrazu albo formularza jak o na stronie source."""
        new: "dict[int, Obj]" = {}
        old = source.obj(o.part.node)
        for n in self.dom.nodes:
            if n.xref != xref or n.kind != o.part.kind or not self.editable(n.id) or not self._visible(n):
                continue
            mine = self.obj(n.id)
            if mine is None:
                continue
            if o.part.removed:
                new[mine.id] = replace(mine, part=mine.part._replace(removed=True))
                continue
            sx, sy = mine.w / old.w, mine.h / old.h         # to samo względem jego własnego miejsca
            (cx, cy), (ax, ay), (bx, by) = mine.center, old.center, o.center
            w, h = o.w * sx, o.h * sy
            x, y = cx + (bx - ax) * sx, cy + (by - ay) * sy
            got = replace(mine, x=x - w / 2, y=y - h / 2, w=w, h=h, angle=mine.angle + o.angle - old.angle, opacity=o.opacity,
                          fill=o.fill, stroke=o.stroke, width=o.width, part=mine.part._replace(crop=o.part.crop, image=o.part.image))
            new[mine.id] = got
        if not new:
            return objs
        left = dict(new)
        out = [left.pop(x.id, x) for x in objs]
        return tuple([*left.values(), *out])

    # ------------------------------------------------------------- osobny obraz obiektu
    def scratch(self) -> Scratch:
        if self._scratch is None:
            self._scratch = Scratch(self.doc, self.pno, self.dom)
        return self._scratch

    def _look(self, o: Obj) -> tuple:
        return o.fill, o.stroke, o.width, o.opacity, o.part._replace(crop=WHOLE)

    def sprite(self, o: Obj, images, scale: float) -> "tuple[QImage, QRectF]":
        """Obraz samego obiektu (bez reszty strony) i jego miejsce przed przesunięciem."""
        key = self._look(o)
        have = self._sprites.get(key)
        if have is not None and have[2] >= scale * 0.7:
            return have[0], have[1]
        x, y, w, h, angle = o.part.full
        r = QRectF(x, y, w, h)
        if angle:
            t = QTransform()
            t.translate(x + w / 2, y + h / 2)
            t.rotate(angle)
            r = t.mapRect(QRectF(-w / 2, -h / 2, w, h))
        pad = 1.0 + o.width
        r = r.adjusted(-pad, -pad, pad, pad).intersected(QRectF(-self.size[0], -self.size[1], 3 * self.size[0], 3 * self.size[1]))
        ps = PatchSet(self.dom)
        self.patch(ps, replace(o, part=o.part._replace(crop=WHOLE)), images, place=False)
        z = min(max(scale, 0.5), (SPRITE_PIXELS / max(r.width() * r.height(), 1.0)) ** 0.5)
        with FITZ_LOCK:
            s = self.scratch()
            pno = s.only(ps, [o.part.node])
            try:
                pix = s.picture(pno, (r.left(), r.top(), r.right(), r.bottom()), z)
            finally:
                s.drop(pno)
        img = QImage(pix.samples, pix.width, pix.height, pix.stride, QImage.Format_RGBA8888_Premultiplied).copy()
        place = QRectF(pix.x / z, pix.y / z, pix.width / z, pix.height / z)
        if len(self._sprites) > 24:
            self._sprites.clear()
        self._sprites[key] = (img, place, z)
        return img, place

    def lifted(self, o: Obj, images) -> Obj:
        """Obiekt ze swoimi zmianami jako samodzielny obraz (wektorowy) w tym samym miejscu."""
        x, y, w, h, angle = o.part.full
        left, top, right, bottom = o.part.crop
        g = 0.0 if o.part.kind in (D.IMAGE, D.SHADING) else 0.5 + o.width
        w0, h0 = (right - left) * w, (bottom - top) * h
        ps = PatchSet(self.dom)
        self.patch(ps, replace(o, opacity=o.part.was[3]), images, place=False)
        with FITZ_LOCK:
            s = self.scratch()
            pno = s.only(ps, [o.part.node])
            try:
                form = s.form(pno, (left * w - g, top * h - g, right * w + g, bottom * h + g), placed(x, y, w, h, angle))
            finally:
                s.drop(pno)
        name, fw, fh = images.wrapped(form, w0 + 2 * g, h0 + 2 * g)
        nw, nh = fw * o.w / w0, fh * o.h / h0
        cx, cy = o.center
        return Obj(IMAGE, cx - nw / 2, cy - nh / 2, nw, nh, id=new_id(), angle=o.angle, image=name,
                   opacity=min(1.0, o.opacity / o.part.was[3]) if o.part.was[3] > 0 else o.opacity)


def qt_path(shape, m: Matrix) -> QPainterPath:
    """Ścieżka (m l c h) po przekształceniu."""
    p = QPainterPath()
    for op, v in shape:
        pts = [QPointF(*apply(m, v[k], v[k + 1])) for k in range(0, len(v), 2)]
        if op == "m":
            p.moveTo(pts[0])
        elif op == "h":
            p.closeSubpath()
        elif not p.elementCount():
            continue
        elif op == "l":
            p.lineTo(pts[0])
        else:
            p.cubicTo(*pts)
    return p
