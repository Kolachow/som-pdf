"""Oryginalna treść strony w edytorze: co da się zaznaczyć, w co trafia mysz i jak zmiany obiektów (Obj rodzaju PART)
zamieniają się na zmiany bajtów (edit.patch)."""
from __future__ import annotations

import math
import re
from dataclasses import replace

import pymupdf as fitz
from pymupdf import mupdf
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QImage, QPainterPath, QPainterPathStroker, QTransform

from ..edit import colors, dom as D, paragraph, textline
from ..edit.delta import Delta
from ..edit.dom import Box, Matrix, Node, PageDom, apply, inverse, mul
from ..edit.isolate import Scratch
from ..edit.patch import PatchSet, Seg, paints, parse_path
from ..edit.resources import get, lookup
from ..pdfcore import FITZ_LOCK
from . import fallback
from .objects import IMAGE, PART, UNKNOWN, WHOLE, Obj, Part, anchored, ink_of, new_id, part_matrix, part_scale, placed

EDITABLE = (D.IMAGE, D.PATH, D.SHADING, D.GROUP)
MIN_FRAME = 0.5                                             # pt – linia też musi mieć pole, za które da się ją złapać
PAGE_LIKE = 0.9                                             # grupa na prawie całą stronę to tylko opakowanie treści
MAX_NODES = 1500                                            # tyle węzłów da się jeszcze poprawiać ręcznie
SPRITE_PIXELS = 4_000_000
SPRITE_MEMORY = 24_000_000                                  # pikseli razem
MITERS = 300                                                # w tylu liniach grupy szuka się wystających naroży


def node_of(oid: int) -> "int | None":
    """Numer węzła, którego dotyczy obiekt o tym id."""
    return -oid - 1 if oid < 0 else None


def id_of(node: int) -> int:
    return -node - 1


def _inside(box: Box, clip: Box) -> bool:
    c = clip.grown(0.6)
    return c.x0 <= box.x0 and c.y0 <= box.y0 and c.x1 >= box.x1 and c.y1 >= box.y1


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
        self.lines: "dict[int, textline.Line]" = {}         # pierwszy napis → cały wiersz (w edytorze jeden obiekt)
        self.line_of: "dict[int, int]" = {}
        self._objs: "dict[int, Obj | None]" = {}
        self._paths: "dict[int, QPainterPath]" = {}
        self._boxes: "dict[int, tuple]" = {}
        self._hidden = self._hidden_nodes()
        self._scratch: "Scratch | None" = None
        self._sprites: "dict[tuple, tuple]" = {}
        self._wrap = {n.id for n in dom.nodes if n.kind == D.GROUP and n.children and self._page_like(n)}
        self.leaves = [n.id for n in dom.nodes if n.kind != D.GROUP and self._visible(n)]
        with FITZ_LOCK:
            for line in textline.lines(dom, [i for i in self.leaves if self._legible(dom.nodes[i])]):
                first = min(line.ids)
                self.lines[first] = line
                self.line_of.update(dict.fromkeys(line.ids, first))
        self._typist: "textline.Typist | None" = None
        self._typed: "dict[tuple, textline.Typed | paragraph.Composed]" = {}
        self._flows: "paragraph.Flows | None" = None
        self._alone: "dict[int, paragraph.Flow | None]" = {}
        self._paragraphs: "dict[tuple[int, bool], Obj | None]" = {}

    def close(self) -> None:
        with FITZ_LOCK:
            scratch, self._scratch = self._scratch, None
            if scratch is not None:
                scratch.close()
            self._typist = self._flows = None
        self._sprites.clear()

    # ------------------------------------------------------------- spis
    def _hidden_nodes(self) -> "set[int]":
        """Obiekty w wyłączonych warstwach, razem z wnętrzem takich grup."""
        off = {x for x, layer in (self.doc.get_ocgs() or {}).items() if not layer.get("on", True)}
        out: "set[int]" = set()
        if off:
            pdf = fitz._as_pdf_document(self.doc)
            for n in self.dom.nodes:
                for layer in n.layers:
                    d = mupdf.pdf_load_object(pdf, int(layer[1:])) if layer[:1] == "#" else lookup(n.res, "Properties", layer)
                    if d is not None and _is_off(d, off):
                        out.update((n.id, *n.children))
        return out

    def _visible(self, n: Node) -> bool:
        b = n.bbox
        if n.id in self._hidden:
            return False
        if not all(map(math.isfinite, b)) or max(abs(v) for v in b) > 1e6:
            return n.kind in (D.SHADING, D.PATH) and max(b.x1 - b.x0, b.y1 - b.y0) > 0
        return max(b.x1 - b.x0, b.y1 - b.y0) > 0.01

    @staticmethod
    def _legible(n: Node) -> bool:
        """Napis, który widać i który da się zmienić (nie warstwa tekstu pod skanem ani przycięcie z liter)."""
        return n.kind == D.TEXT and n.text.font is not None and n.text.render < 3 and bool(n.string.strip()) \
            and abs(n.text.size * n.text.th) > 1e-9

    def members(self, i: int) -> "list[int]":
        """Obiekty strony, z których składa się obiekt edytora."""
        line = self.lines.get(i)
        return [i] if line is None else line.ids

    def nodes_of(self, o: Obj) -> "list[int]":
        """Obiekty strony, które zmienia ten obiekt edytora."""
        if o.part.para:
            return [k for i in o.part.para for k in self.lines[i].ids]
        return self.members(o.part.node)

    def box(self, i: int) -> "tuple[float, float, float, float]":
        """Ramka obiektu na ekranie, przycięta do strony z zapasem."""
        if i not in self._boxes:
            b, m = self.dom.nodes[i].bbox, self.to_screen
            for k in self.members(i):
                b = b | self.dom.nodes[k].bbox
            pts = [apply(m, x, y) for x, y in ((b.x0, b.y0), (b.x1, b.y0), (b.x0, b.y1), (b.x1, b.y1))]
            s = Box.of(pts)
            self._boxes[i] = tuple(s & Box(-self.size[0], -self.size[1], 2 * self.size[0], 2 * self.size[1])) \
                if max(abs(v) for v in s) > 1e5 else tuple(s)
        return self._boxes[i]

    def _page_like(self, n: Node) -> bool:
        x0, y0, x1, y1 = self.box(n.id)
        w, h = min(x1, self.size[0]) - max(x0, 0.0), min(y1, self.size[1]) - max(y0, 0.0)
        return w > 0 and h > 0 and w * h >= PAGE_LIKE * self.size[0] * self.size[1]

    def large(self, i: int, o: "Obj | None" = None) -> bool:
        """Tło strony: przeciąganie po nim zaznacza to, co na nim leży."""
        x0, y0, x1, y1 = self.box(i) if o is None or self.same(o) else o.bounds()
        w, h = min(x1, self.size[0]) - max(x0, 0.0), min(y1, self.size[1]) - max(y0, 0.0)
        return w > 0 and h > 0 and w * h >= 0.8 * self.size[0] * self.size[1]

    def editable(self, i: int) -> bool:
        n = self.dom.nodes[i]
        if n.kind == D.TEXT:
            return i in self.lines
        return n.kind in EDITABLE and i not in self._wrap and self._shows(i)

    def _shows(self, i: int) -> bool:
        """Biała kartka rysowana jako tło nie jest obiektem, który ktokolwiek chciałby zaznaczyć."""
        return not (self.dom.nodes[i].kind == D.PATH and self.large(i) and self._white(self.dom.nodes[i]))

    def _white(self, n: Node) -> bool:
        fill, line = paints(n.paint)
        return bool(fill) and n.alpha >= 1.0 and self.color(n.fill, n) == "#FFFFFF" and (not line or self.color(n.stroke, n) == "#FFFFFF")

    def sheets(self) -> "list[int] | None":
        """Białe kartki pod całą treścią; None, gdy taka kartka leży wyżej i zakrywa to, co pod nią."""
        out, last = [], True
        for i in self.leaves:
            n = self.dom.nodes[i]
            if not self._shows(i):
                if not last:
                    return None
                out.append(i)
            elif last and n.kind == D.PATH and self._part_of_sheet(n):
                out.append(i)
            else:
                last = False
        return out

    def _part_of_sheet(self, n: Node) -> bool:
        """Kawałek białej kartki złożonej z kilku: na samym spodzie i tak go nie widać."""
        x0, y0, x1, y1 = self.box(n.id)
        w, h = min(x1, self.size[0]) - max(x0, 0.0), min(y1, self.size[1]) - max(y0, 0.0)
        return w > 0 and h > 0 and w * h >= 0.05 * self.size[0] * self.size[1] and self._white(n)

    def sheet(self, i: int) -> Obj:
        """Biała kartka do usunięcia ze strony."""
        o = self._obj(i)
        return replace(o, part=o.part._replace(removed=True))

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
        chain = [self.line_of.get(i, i), *self.ancestors(i)]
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
        if i in self.lines and not self.lines[i].free:
            return self._line_frame(self.lines[i])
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

    def _line_frame(self, line: textline.Line) -> "tuple[float, float, float, float, float]":
        """Ramka wiersza wzdłuż jego linii pisma."""
        return self._along_frame(line, line.a0, line.a1, line.hi, line.lo)

    def _along_frame(self, line: textline.Line, a0: float, a1: float, hi: float, lo: float) -> "tuple[float, float, float, float, float]":
        """Ramka w kierunku pisma; hi i lo – od linii pisma tego wiersza."""
        m = self.to_screen
        (ax, ay), (bx, by), (cx, cy) = (apply(m, *line.at(a, b)) for a, b in ((a0, hi), (a1, hi), (a0, lo)))
        w, h = max(math.hypot(bx - ax, by - ay), MIN_FRAME), max(math.hypot(cx - ax, cy - ay), MIN_FRAME)
        angle = round(math.degrees(math.atan2(by - ay, bx - ax)), 4)
        mx, my = (bx + cx) / 2, (by + cy) / 2
        return mx - w / 2, my - h / 2, w, h, 0.0 if abs(angle) < 0.01 else angle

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
        elif n.kind == D.TEXT:
            used = {self.color(*self._ink(self.dom.nodes[k])) for k in self.members(i)}
            fill, can = used.pop() if len(used) == 1 else UNKNOWN, (True, False)
        part = Part(i, n.kind, full, (fill, stroke, width, n.alpha), can)
        return Obj(PART, x, y, w, h, id=id_of(i), angle=angle, opacity=n.alpha, fill=fill, stroke=stroke, width=width, part=part)

    @staticmethod
    def _ink(n: Node) -> "tuple[D.NativeColor, Node]":
        """Kolor liter (albo samych ich obrysów)."""
        return n.stroke if n.text.render == 1 else n.fill, n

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
            elif o.part.text is not None or o.part.para:    # ramka po zmianie wpisu
                x0, y0, x1, y1 = replace(o, x=fx, y=fy, w=fw, h=fh, angle=angle).bounds()
        if not (x0 - margin <= x <= x1 + margin and y0 - margin <= y <= y1 + margin):
            return False
        if n.kind == D.IMAGE:
            m = inverse(mul(n.ctm, self.to_screen))
            if m is None:
                return True
            lx, ly = apply(m, x, y)
            return -0.02 <= lx <= 1.02 and -0.02 <= ly <= 1.02
        if n.kind == D.TEXT:
            full = o.part.full if o is not None else self.frame(i)
            lx, ly = apply(inverse(placed(*full)), x, y)
            return -margin <= lx <= full[2] + margin and -margin <= ly <= full[3] + margin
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
        thin = loose = None                                 # linia trafiona z zapasem i wiersz trafiony z zapasem
        seen: "set[int]" = set()
        for i in reversed(self.leaves):
            i = self.line_of.get(i, i)
            if i in gone or i in seen:
                continue
            kind, at, o = self.dom.nodes[i].kind, points.get(i, (x, y)), changed.get(i)
            if kind == D.TEXT:
                seen.add(i)
            elif thin is not None:                          # wpis nad podkreśleniem jest ważniejszy niż ono, reszta nie
                continue
            if not self._touches(i, *at, margin, o):
                continue
            k = self.outer(i, inside)
            if k is None:
                continue
            exact = self._touches(i, *at, 0.0, o)
            if kind == D.TEXT:
                if exact:
                    return k
                loose = k if loose is None else loose
            elif kind == D.PATH and not exact:
                thin = k
            else:
                return loose if loose is not None and self.large(i) else k
        return thin if thin is not None else loose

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

    def within(self, x0: float, y0: float, x1: float, y1: float, inside: "int | None" = None, objs: "tuple[Obj, ...]" = ()) -> "list[int]":
        """Obiekty, które w całości mieszczą się w prostokącie (zmienione – tam, gdzie są teraz)."""
        out = []
        changed = {o.part.node: o for o in objs if o.kind == PART}
        for i in self.tops(inside):
            o = changed.get(i)
            if o is not None and o.part.removed:
                continue
            b = self._extent(i) if o is None else o.bounds()
            if b[0] >= x0 - .01 and b[1] >= y0 - .01 and b[2] <= x1 + .01 and b[3] <= y1 + .01:
                out.append(i)
        return out

    # ------------------------------------------------------------- tekst
    def typist(self) -> textline.Typist:
        if self._typist is None:
            self._typist = textline.Typist(self.doc, self.dom)
        return self._typist

    def _wording(self, o: Obj) -> textline.Wording:
        flow = self.flow(o)
        return flow.wording if flow is not None else self.typist().wording(self.lines[o.part.node])

    def text(self, o: Obj) -> str:
        """Wpis wiersza albo akapitu."""
        if o.part.text is not None:
            return o.part.text
        with FITZ_LOCK:
            return self._wording(o).string

    def typable(self, o: Obj) -> bool:
        if o.part.kind != D.TEXT:
            return False
        if o.part.para:
            return True
        with FITZ_LOCK:
            return self.typist().typable(self.lines[o.part.node]) or self.paragraph(o) is not None

    # ---- akapity ------------------------------------------------------------------------------
    def flow(self, o: Obj) -> "paragraph.Flow | None":
        """Akapit, którym jest ten obiekt."""
        return self._flow_of(o.part.node, len(o.part.para) == 1) if o.part.para else None

    def _flow_of(self, i: int, alone: bool) -> "paragraph.Flow | None":
        with FITZ_LOCK:
            if self._flows is None:
                self._flows = paragraph.Flows(self.typist(), list(self.lines.values()))
            line = self.lines[i]
            if not alone:
                return None if line.free else self._flows.of(line)
            if i not in self._alone:
                self._alone[i] = None if line.free or not self.typist().flowing(line) else self._flows.alone(line)
            return self._alone[i]

    def paragraph(self, o: Obj, alone: bool = False) -> "Obj | None":
        """Akapit, w którym jest ten wiersz (alone – sam wiersz, jeżeli jest w nim pismo od prawej); None – poprawia się go zwyczajnie."""
        if o.part.para:
            return o
        key = o.part.node, alone
        if key not in self._paragraphs:
            self._paragraphs[key] = self._paragraph(o.part.node, alone)
        return self._paragraphs[key]

    def _paragraph(self, i: int, alone: bool) -> "Obj | None":
        flow = self._flow_of(i, alone)
        if flow is None:
            return None if alone else self.paragraph(self.obj(i), True)
        firsts = [min(x.ids) for x in flow.lines]
        if any(self.obj(k) is None for k in firsts):
            return None
        used = {self.color(*self._ink(self.dom.nodes[k])) for k in flow.ids}
        fill = used.pop() if len(used) == 1 else UNKNOWN
        x, y, w, h, angle = full = self._flow_frame(flow, [paragraph.Placed(0, 0, s.a0, s.a1 - s.a0, s.b) for s in flow.lines])
        base = self.obj(firsts[0])
        part = base.part._replace(full=full, was=(fill, *base.part.was[1:]), para=tuple(firsts))
        return replace(base, x=x, y=y, w=w, h=h, angle=angle, fill=fill, part=part)

    def _flow_frame(self, flow: paragraph.Flow, placed) -> "tuple[float, float, float, float, float]":
        line, last = flow.lines[0], flow.lines[-1]
        a0, a1 = min(p.a for p in placed), max(p.a + p.width for p in placed)
        if not flow.single:
            left, right = flow.sides
            a0, a1 = min(a0, left), max(a1, right)
        return self._along_frame(line, a0, a1, line.hi, placed[-1].b + last.lo - line.b)

    def as_paragraph(self, o: Obj) -> "Obj | None":
        """Akapit, w którym jest ten wiersz, razem ze zmianami samego wiersza; None – poprawia się go zwyczajnie."""
        base = self.paragraph(o)
        line = self.obj(o.part.node)
        if base is None or base is o or o == line:
            return base
        if len(base.part.para) > 1 or o.part.text is not None or o.part.inks:
            base = self.paragraph(o, True)
            if base is None or o.part.text is not None or o.part.inks:
                return None
        s, (cx, cy) = part_scale(o), apply(part_matrix(o), *base.center)
        return replace(base, x=cx - base.w * s / 2, y=cy - base.h * s / 2, w=base.w * s, h=base.h * s, angle=base.angle + o.angle - line.angle,
                       opacity=o.opacity, fill=o.fill if o.fill != line.fill else base.fill)

    def settled(self, objs) -> "list[Obj]":
        """Obiekty po zmianie: wiersze akapitów są częścią swoich akapitów i niczym więcej."""
        mine = {k: o.part.node for o in objs if o.kind == PART for k in o.part.para[1:]}
        out = []
        for o in objs:
            if o.kind == PART and o.part.node in mine:
                continue
            if o.kind != PART or o.part.into is None:
                out.append(o)
        lines = []
        for k, i in mine.items():
            o = self.obj(k)
            lines.append(replace(o, part=o.part._replace(removed=True, into=i)))
        return [*lines, *out]

    def placed(self, o: Obj, text: str) -> "list[tuple[int, int, float, float, float, bool]]":
        """Wiersze akapitu z tym wpisem: (od, do – znaki, lewy koniec, szerokość, linia pisma, czy wyjustowany) w układzie jego ramki
        przed zmianą rozmiaru."""
        flow = self._wide(o)
        got = self.typed(o, text)
        k = math.hypot(*self.to_screen[:2])
        a0 = min([p.a for p in got.lines] + ([] if flow.single else [flow.sides[0]]))
        top = flow.lines[0].b + flow.lines[0].hi
        return [(p.start, p.end, (p.a - a0) * k, p.width * k, abs(top - p.b) * k, p.even) for p in got.lines]

    def _wide(self, o: Obj) -> paragraph.Flow:
        return paragraph.widened(self.flow(o), o.part.wide)

    def reflowed(self, o: Obj, text: str, inks=(), wide: "float | None" = None) -> Obj:
        """Akapit z nowym wpisem, kolorami kawałków albo szerokością; jego początek zostaje na miejscu."""
        base = self.paragraph(self.obj(o.part.node), len(o.part.para) == 1)
        flow = self.flow(o)
        wide = o.part.wide if wide is None else wide
        if flow.single or abs(wide - (flow.end - flow.start)) < 1e-6:
            wide = 0.0
        part = o.part._replace(text=None if text == flow.wording.string else text, inks=tuple(inks), wide=wide)
        full = base.part.full
        if part.text is not None or part.inks or wide:
            o2 = replace(o, part=part)
            full = self._flow_frame(self._wide(o2), self.typed(o2, text).lines)
        part = part._replace(full=full)
        _, _, w, h, _ = o.part.full                         # to samo przekształcenie, co dotąd: wiersze bez zmian zostają na miejscu
        cx, cy = apply(part_matrix(o), full[0] + full[2] / 2, full[1] + full[3] / 2)
        w, h = o.w * full[2] / w, o.h * full[3] / h
        new = replace(o, x=cx - w / 2, y=cy - h / 2, w=w, h=h, part=part)
        if all(abs(getattr(new, k) - v) < 1e-6 for k, v in zip("xywh", full)):     # nie przesunięty
            new = replace(new, x=full[0], y=full[1], w=full[2], h=full[3])
        return new

    def typed(self, o: Obj, text: str) -> "textline.Typed | paragraph.Composed":
        """Jak zapisać wiersz albo akapit z tym wpisem: czym i czego się nie da."""
        key = o.part.node, text, o.part.inks, o.part.para, o.part.wide
        if key not in self._typed:
            with FITZ_LOCK:
                flow = self.flow(o)
                if flow is not None:
                    got = paragraph.compose(self.typist(), flow, text, fallback.write, o.part.inks, o.part.wide, fallback.shape)
                else:
                    got = self.typist().retype(self.lines[o.part.node], text, fallback.write, o.part.inks)
            self._typed[key] = got
            while len(self._typed) > 500:
                del self._typed[next(iter(self._typed))]
        return self._typed[key]

    def writable(self, o: Obj, text: str) -> str:
        """Wpis bez znaków, których nie da się zapisać."""
        lost = self.typed(o, text).lost
        with FITZ_LOCK:
            old = self._wording(o).string
        return "".join(c for c in text if c not in lost or c in old)

    def font(self, o: Obj):
        """Czcionka, którą napisana jest największa część wpisu."""
        nodes = [self.dom.nodes[k] for k in self.nodes_of(o)]
        return max(nodes, key=lambda n: len(n.string.strip())).text.font

    def rewritten(self, o: Obj) -> "textline.Typed | paragraph.Composed | None":
        """Nowy zapis, jeżeli trzeba pisać od nowa (inny wpis, kolory jego kawałków, szerokość akapitu)."""
        if o.part.kind != D.TEXT or o.part.removed or o.part.text is None and not o.part.inks and not o.part.wide:
            return None
        return self.typed(o, self.text(o))

    def looks(self, o: Obj, text: str) -> "list[tuple[int, object, float, str, str]]":
        """Kawałki wpisu o jednym wyglądzie: (ile znaków, czcionka, rozmiar względem wiersza, kolor, kolor samego kawałka)."""
        line = self.lines[o.part.node]
        size = {r.id: r.em / line.em for k in o.part.para or (o.part.node,) for r in self.lines[k].runs}
        with FITZ_LOCK:
            owners = self.typist().owners(self._wording(o), text)
        known: "dict[int, tuple]" = {}
        out: "list[tuple]" = []
        for i, k in enumerate(owners):
            if k not in known:
                n = self.dom.nodes[k]
                known[k] = n.text.font, size.get(k, 1.0), self.color(*self._ink(n)) if o.fill == o.part.was[0] else o.fill
            ink = ink_of(o.part.inks, i)
            look = (*known[k][:2], ink or known[k][2], ink)
            if out and out[-1][1:] == look:
                out[-1] = (out[-1][0] + 1, *look)
            else:
                out.append((1, *look))
        return out

    def font_name(self, o: Obj) -> str:
        return re.sub(r"^[A-Z]{6}\+", "", self.font(o).name).replace(",", "-")

    def font_size(self, o: Obj) -> float:
        """Rozmiar pisma na ekranie; 0 – nie ma jednego (pismo pionowe)."""
        line = self.lines[o.part.node]
        if o.part.para:
            return line.em * math.hypot(*self.to_screen[:2]) * o.h / o.part.full[3]
        return 0.0 if line.free else line.em / (line.hi - line.lo) * o.h

    def baseline(self, o: Obj) -> float:
        """Linia pisma jako ułamek wysokości ramki."""
        line = self.lines[o.part.node]
        if o.part.para:
            return line.hi * math.hypot(*self.to_screen[:2]) / o.part.full[3]
        return line.hi / (line.hi - line.lo)

    def sized(self, o: Obj, size: float) -> Obj:
        """Inny rozmiar pisma; początek wiersza zostaje na miejscu."""
        if not self.font_size(o):
            return o
        k = size / self.font_size(o)
        if o.part.para and not self.flow(o).single:         # szerokość zostaje, wiersze dzielą się od nowa
            flow = self.flow(o)
            at = (1.0, 0.0) if flow.rtl else (0.0, 0.0)
            big = anchored(o, replace(o, w=o.w * k, h=o.h * k), at, at)
            return self.reflowed(big, self.text(o), o.part.inks, (o.part.wide or flow.end - flow.start) / k)
        at = (1.0 if o.part.para and self.flow(o).rtl else 0.0, self.baseline(o))
        return anchored(o, replace(o, w=o.w * k, h=o.h * k), at, at)

    def retyped(self, o: Obj, text: str, inks=()) -> Obj:
        """Wiersz z nowym wpisem i kolorami jego kawałków; początek wiersza zostaje na miejscu."""
        if o.part.para:
            return self.reflowed(o, text, inks)
        i = o.part.node
        x, y, w, h, angle = old = self.obj(i).part.full
        part = o.part._replace(text=None, full=old, inks=tuple(inks))
        with FITZ_LOCK:
            if text != self.typist().wording(self.lines[i]).string:
                grow = self.typed(o, text).grow * math.hypot(*self.to_screen[:2])
                wide = max(w + grow, MIN_FRAME)
                a, b = Obj(PART, x, y, w, h, angle=angle), Obj(PART, x, y, wide, h, angle=angle)
                b = anchored(a, b, (0.0, 0.5), (0.0, 0.5))
                part = part._replace(text=text, full=(b.x, b.y, wide, h, angle))
        if part.full == o.part.full:
            return replace(o, part=part)
        new = anchored(o, replace(o, w=part.full[2] * o.w / o.part.full[2], part=part), (0.0, 0.5), (0.0, 0.5))
        was = self.obj(i)                                   # przywrócony wpis: dokładnie to samo miejsce
        if all(abs(getattr(new, k) - getattr(was, k)) < 1e-6 for k in "xywh"):
            new = replace(new, x=was.x, y=was.y, w=was.w, h=was.h)
        return new

    # ------------------------------------------------------------- zmiany
    def same(self, o: Obj) -> bool:
        """Czy obiekt niczym nie różni się od oryginału."""
        return o == self.obj(o.part.node) or bool(o.part.para) and o == self.paragraph(self.obj(o.part.node), len(o.part.para) == 1)

    def patch(self, ps: PatchSet, o: Obj, images, place: bool = True, fonts: "fallback.Substitutes | None" = None) -> None:
        """Dokłada do łatki zmiany obiektu. place=False – bez przesunięcia (wygląd w pierwotnym miejscu)."""
        part, node = o.part, self.dom.nodes[o.part.node]
        if part.into is not None:                           # zapisuje go akapit
            return
        if part.kind == D.TEXT:
            self._patch_line(ps, o, place, fonts)
            return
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
        fonts = fallback.Substitutes()
        for o in parts:
            self._collect(o, fonts)
        for o in parts:
            self.patch(ps, o, images, fonts=fonts)
        return ps.delta()

    def _collect(self, o: Obj, fonts: "fallback.Substitutes") -> None:
        """Znaki, które wiersz napisze czcionkami zastępczymi."""
        typed = self.rewritten(o)
        if typed is not None:
            chars = "".join(ch for ch, _ in typed.foreign)
            for k, items in [(p.node, p.items) for p in typed.pieces] if o.part.para else typed.items.items():
                fonts.use(self.dom.nodes[k].text.font, chars, items)

    def _patch_line(self, ps: PatchSet, o: Obj, place: bool, fonts: "fallback.Substitutes | None") -> None:
        part, line = o.part, self.lines[o.part.node]
        typed = self.rewritten(o)
        if typed is not None and fonts is None:
            fonts = fallback.Substitutes()
            self._collect(o, fonts)
        m = part_matrix(o) if place else D.IDENTITY
        for c in self._loose(o, not place) or () if not part.removed else ():
            ps.unclip(c)
        whole = o.fill if o.fill != part.was[0] else ""

        def written(n: Node, items) -> list:
            """Napis z prawdziwymi czcionkami i kolorami."""
            items, res = fonts.resolve(items)
            for r in res:
                ps.add(r)
            return [y for x in items for y in ([c for c, _ in self._native(n, x.color or whole)] if isinstance(x, textline.Ink) else [x])]
        for n in (self.dom.nodes[k] for k in self.nodes_of(o)):
            if part.removed or typed is not None and part.para and n.id in typed.drop and n.id != typed.anchor:
                ps.delete(n)
                continue
            if whole:
                for c, stroke in self._native(n, whole):
                    ps.recolor(n, c, stroke)
            if o.opacity != part.was[3]:
                ps.alpha(n, o.opacity)
            if typed is not None and part.para:
                if n.id == typed.anchor:
                    ps.set_text(n, [self._seg(line, p, written(self.dom.nodes[p.node], p.items), whole) for p in typed.pieces])
                d = typed.shift.get(n.id, (0.0, 0.0))
                d = d[0] * line.u[0] + d[1] * line.v[0], d[0] * line.u[1] + d[1] * line.v[1]
                if d != (0.0, 0.0):
                    ps.transform(n, (1.0, 0.0, 0.0, 1.0, *d))
            elif typed is not None:
                if n.id in typed.items:
                    ps.set_text(n, written(n, typed.items[n.id]))
                d = typed.shift.get(n.id, 0.0)
                if d:
                    ps.transform(n, (1.0, 0.0, 0.0, 1.0, d * line.u[0], d * line.u[1]))
            if m != D.IDENTITY:
                ps.transform(n, mul(mul(self.to_screen, m), self.matrix))

    def _seg(self, line: textline.Line, p: paragraph.Piece, items: list, whole: str) -> Seg:
        """Kawałek akapitu w swoim miejscu strony i swoim kolorze."""
        n = self.dom.nodes[p.node]
        t = mul(n.text.tm, n.ctm)
        colors_ = dict((stroke, c) for c, stroke in self._native(n, whole))
        x, y = line.at(p.a, p.b - line.b)
        return Seg(n, (*t[:4], x, y), tuple(items), colors_.get(False), colors_.get(True))

    def _native(self, n: Node, color: str) -> "list[tuple[D.NativeColor, bool]]":
        """Kolor liter napisu ("" – dotychczasowy) tak, jak zapisuje się go w tym napisie: [(kolor, czy obrysu)]."""
        out = []
        if n.text.render != 1:
            out.append((colors.native(color, n.fill, False) if color else n.fill, False))
        if n.text.render == 1 or n.text.render == 2 and self.color(n.stroke, n) == self.color(n.fill, n):
            out.append((colors.native(color, n.stroke, True) if color else n.stroke, True))
        return out

    def cut(self, o: Obj) -> bool:
        """Czy obiekt w nowym miejscu wyglądałby inaczej: leży we wspólnym przycięciu kilku obiektów, w grupie albo w masce
        albo jest wypełniony wzorem (wzór nie przesuwa się z obiektem)."""
        moved = part_matrix(o) != D.IDENTITY
        if not moved and not o.part.nodes and o.part.text is None and not o.part.wide:
            return False
        if moved and self._patterned(o):
            return True
        if o.part.kind == D.TEXT:
            return self._loose(o) is None
        return self._cut(self.dom.nodes[o.part.node], o, moved)

    def _loose(self, o: Obj, alone: bool = False) -> "list[D.Clip] | None":
        """Przycięcia do usunięcia, żeby wiersz było widać w całości; None – któregoś usunąć nie można, bo obcina coś innego
        (alone: niczego innego tam nie ma)."""
        line = self.lines[o.part.node]
        ids = self.nodes_of(o)
        moved, grown = not alone and part_matrix(o) != D.IDENTITY, None
        if o.part.para:
            if self.rewritten(o) is not None:
                pad, at = 0.25 * self.font_size(o) / max(part_scale(o), 1e-6), placed(*o.part.full)
                _, _, w, h, _ = o.part.full
                grown = Box.of([apply(self.matrix, *apply(at, x / w, y / h)) for x in (0.0, w) for y in (pad, h - pad)])
        elif o.part.text is not None:
            grow = self.typed(o, o.part.text).grow
            if grow > 0:
                pad = 0.25 * (line.hi - line.lo)            # ramka wiersza jest wyższa od liter
                grown = Box.of([line.at(a, b) for a in (line.a0, line.a1 + grow) for b in (line.lo + pad, line.hi - pad)])
        if not moved and grown is None:
            return []
        new = grown
        if moved:
            pad, at = 0.25 * o.h, o.matrix()
            new = Box.of([apply(self.matrix, *apply(at, x, y)) for x in (0.0, o.w) for y in (pad, o.h - pad)])
        page = Box.of([apply(self.matrix, *p) for p in ((0, 0), (self.size[0], 0), (0, self.size[1]), self.size)])
        out: "dict[int, D.Clip]" = {}
        for n in map(self.dom.nodes.__getitem__, ids):
            s = n.scope
            if moved and (s.held if s is not None else n.held):
                return None
            if len(n.within) >= D.MAX_CLIPS and not alone and not _inside(new & page, n.clip):
                return None
            for c in (self.dom.clips[k] for k in n.within):
                if s is not None and c.path == n.anchor.path and c.start >= s.at:      # przesuwa się razem z napisem
                    if grown is not None and not _inside(grown, c.box):
                        out[c.id] = c
                elif not _inside(new & page, c.box):
                    if not c.fixed and (alone or self._idle(c, ids)):
                        out[c.id] = c
                    elif not alone:
                        return None
        return list(out.values())

    def _idle(self, c: D.Clip, ids) -> bool:
        """Czy to przycięcie niczego poza napisami ids nie obcina."""
        for n in self.dom.nodes:
            if c.id not in n.within or n.id in ids:
                continue
            if not c.rect or n.cut:
                return False
            if n.kind == D.TEXT:
                b = n.bbox
                pad = 0.25 * min(b.x1 - b.x0, b.y1 - b.y0)
                if not _inside(Box(b.x0 + pad, b.y0 + pad, b.x1 - pad, b.y1 - pad), c.box):
                    return False
        return True

    def _cut(self, n: Node, o: Obj, moved: bool) -> bool:
        if moved and (n.scope.held if n.scope is not None else n.held):
            return True
        if n.scope is None and n.cut:
            return moved
        clip = n.scope.clip if n.scope is not None else n.clip
        if clip == D.EVERYTHING:
            return False
        m = self.matrix
        at = o.matrix()
        box = Box.of([apply(m, *apply(at, x, y)) for x in (0.0, o.w) for y in (0.0, o.h)])
        page = Box.of([apply(m, *p) for p in ((0, 0), (self.size[0], 0), (0, self.size[1]), self.size)])
        return not _inside(box & page, clip)

    def _patterned(self, o: Obj) -> bool:
        n, (fill, stroke, *_) = self.dom.nodes[o.part.node], o.part.was
        if n.kind == D.PATH:
            f, s = paints(n.paint)
            used = [(n.fill, f and o.fill == fill), (n.stroke, s and o.stroke == stroke)]
        elif n.kind == D.TEXT:
            used = [(self._ink(self.dom.nodes[k])[0], o.fill == fill) for k in self.members(n.id)]
        else:
            used = [(n.fill, o.part.paints[0] and o.fill == fill)]
        with FITZ_LOCK:
            return any(on and colors.patterned(c, n.res) for c, on in used)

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
            look = {k: getattr(o, k) for k in ("opacity", "fill", "stroke", "width") if getattr(o, k) != getattr(old, k)}
            new[mine.id] = replace(mine, x=x - w / 2, y=y - h / 2, w=w, h=h, angle=mine.angle + o.angle - old.angle,
                                   part=mine.part._replace(crop=o.part.crop, image=o.part.image), **look)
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

    def _all(self, objs) -> "list[int]":
        return [k for o in objs for k in self.nodes_of(o)]

    def _inner(self, o: Obj, objs: "dict[int, Obj]") -> "list[Obj]":
        """Zmienione obiekty z wnętrza grupy."""
        inside = self.dom.nodes[o.part.node].children
        if not inside or not objs:
            return []
        if len(inside) > len(objs):
            inside = [i for i in map(node_of, objs) if i is not None and inside[0] <= i <= inside[-1]]
        return [objs[id_of(i)] for i in inside if id_of(i) in objs]

    def _region(self, o: Obj) -> QRectF:
        """Miejsce obiektu przed przesunięciem, z wystającymi narożami linii."""
        x, y, w, h, angle = o.part.full
        r = QRectF(x, y, w, h)
        if angle:
            t = QTransform()
            t.translate(x + w / 2, y + h / 2)
            t.rotate(angle)
            r = t.mapRect(QRectF(-w / 2, -h / 2, w, h))
        pad = 1.0 + self._overshoot(o)
        return r.adjusted(-pad, -pad, pad, pad)

    def _overshoot(self, o: Obj) -> float:
        """O ile ostre naroża linii wystają poza ramkę."""
        n = self.dom.nodes[o.part.node]
        x, y, w, h, _ = o.part.full
        own = QRectF(x, y, w, h)
        found = [own]
        if n.kind == D.TEXT:                                # litery wystają ponad ramkę wiersza i poza jego końce
            return min(0.5 * h, self.font_size(o) / max(part_scale(o), 1e-6)) if o.part.para else 0.5 * h
        if n.kind == D.PATH and o.stroke:
            found.append(self._stroked(qt_path(self.shape(o), mul(n.ctm, self.to_screen)), o.width))
        elif n.kind == D.GROUP:
            lines = [k for k in n.children if self.dom.nodes[k].kind == D.PATH and paints(self.dom.nodes[k].paint)[1]]
            clip = QRectF(*self._clip(n))
            for k in lines[:MITERS]:
                c = self.dom.nodes[k]
                found.append(self._stroked(self.path(k), c.width * self._unit(c)).intersected(clip))
        all_ = found[0]
        for r in found[1:]:
            all_ = all_.united(r)
        return max(0.0, own.left() - all_.left(), own.top() - all_.top(), all_.right() - own.right(), all_.bottom() - own.bottom())

    def _clip(self, n: Node) -> tuple:
        """Przycięcie formularza na ekranie: x, y, w, h."""
        x0, y0, x1, y1 = self.box(n.id)
        return x0, y0, x1 - x0, y1 - y0

    @staticmethod
    def _stroked(p: QPainterPath, width: float) -> QRectF:
        if p.elementCount() > 4000 or width <= 0:
            return p.boundingRect()
        pen = QPainterPathStroker()
        pen.setWidth(width)
        pen.setJoinStyle(Qt.MiterJoin)
        pen.setMiterLimit(5.0)                              # w PDF zwykle 10 połówek grubości
        pen.setCapStyle(Qt.SquareCap)
        return pen.createStroke(p).boundingRect()

    def sprite(self, objs: "list[Obj]", images, scale: float, changed: "dict[int, Obj] | None" = None, whole: bool = False) -> "tuple[QImage, QRectF]":
        """Obraz samych obiektów (bez reszty strony) i jego miejsce przed przesunięciem. whole – bez przycięcia."""
        changed = changed or {}
        key = (whole, *((o.fill, o.stroke, o.width, o.opacity, o.part._replace(crop=WHOLE) if whole else o.part,
                         tuple(self._inner(o, changed))) for o in objs))
        page = QRectF(-self.size[0], -self.size[1], 3 * self.size[0], 3 * self.size[1])
        r = QRectF()
        for o in objs:
            r = r.united(self._region(o).intersected(page))
        z = min(max(scale, 0.5), (SPRITE_PIXELS / max(r.width() * r.height(), 1.0)) ** 0.5)
        have = self._sprites.pop(key, None)
        if have is not None and have[2] >= z * 0.7:
            self._sprites[key] = have                       # ostatnio użyty
            return have[0], have[1]
        ps = PatchSet(self.dom)
        for o in objs:
            self.patch(ps, replace(o, part=o.part._replace(crop=WHOLE)) if whole else o, images, place=False)
            for k in self._inner(o, changed):
                self.patch(ps, k, images)
        with FITZ_LOCK:
            s = self.scratch()
            pno = s.only(ps, self._all(objs), self._hidden)
            try:
                pix = s.picture(pno, (r.left(), r.top(), r.right(), r.bottom()), z)
            finally:
                s.drop(pno)
        img = QImage(pix.samples, pix.width, pix.height, pix.stride, QImage.Format_RGBA8888_Premultiplied).copy()
        place = QRectF(pix.x / z, pix.y / z, pix.width / z, pix.height / z)
        self._sprites[key] = (img, place, z)
        while len(self._sprites) > 1 and sum(i.width() * i.height() for i, *_ in self._sprites.values()) > SPRITE_MEMORY:
            del self._sprites[next(iter(self._sprites))]
        return img, place

    def lifted(self, o: Obj, images, changed: "dict[int, Obj] | None" = None) -> Obj:
        """Obiekt ze swoimi zmianami (i zmianami w swoim wnętrzu) jako samodzielny obraz (wektorowy) w tym samym miejscu."""
        x, y, w, h, angle = o.part.full
        left, top, right, bottom = o.part.crop
        was = o.part.was[3]
        clipped = o.part.kind in (D.IMAGE, D.SHADING)
        g = 0.0 if clipped else 0.5 + self._overshoot(o)
        w0, h0 = (right - left) * w, (bottom - top) * h
        fades = was > 0 and o.opacity <= was                # zmniejszone krycie zostaje do zmiany w panelu
        ps = PatchSet(self.dom)
        self.patch(ps, replace(o, opacity=was) if fades else o, images, place=False)
        for k in self._inner(o, changed or {}):
            self.patch(ps, k, images)
        with FITZ_LOCK:
            s = self.scratch()
            pno = s.only(ps, self._all([o]), self._hidden)
            try:
                form = s.form(pno, (left * w - g, top * h - g, right * w + g, bottom * h + g), placed(x, y, w, h, angle))
            finally:
                s.drop(pno)
        name, fw, fh = images.wrapped(form, w0 + 2 * g, h0 + 2 * g)
        nw, nh = fw * o.w / w0, fh * o.h / h0
        cx, cy = o.center
        return Obj(IMAGE, cx - nw / 2, cy - nh / 2, nw, nh, id=new_id(), angle=o.angle, image=name, opacity=o.opacity / was if fades else 1.0)

    def lifted_together(self, objs: "list[Obj]", images, changed: "dict[int, Obj]", shift: "Matrix | None" = None) -> Obj:
        """Wiele obiektów jako jeden samodzielny obraz: tam, gdzie są, albo (shift) przesunięte razem o tyle samo."""
        ps = PatchSet(self.dom)
        r = QRectF()
        for o in objs:
            self.patch(ps, o, images, place=shift is None)
            x0, y0, x1, y1 = o.bounds()
            g = 0.5 + self._overshoot(o) * part_scale(o)
            r = r.united(QRectF(x0 - g, y0 - g, x1 - x0 + 2 * g, y1 - y0 + 2 * g))
            for k in self._inner(o, changed):
                self.patch(ps, k, images)
        dx, dy = (shift[4], shift[5]) if shift is not None else (0.0, 0.0)
        with FITZ_LOCK:
            s = self.scratch()
            pno = s.only(ps, self._all(objs), self._hidden)
            try:
                form = s.form(pno, (r.left() - dx, r.top() - dy, r.right() - dx, r.bottom() - dy))
            finally:
                s.drop(pno)
        name, w, h = images.wrapped(form, r.width(), r.height())
        return Obj(IMAGE, r.x(), r.y(), w, h, id=new_id(), image=name)


def _is_off(d, off: "set[int]") -> bool:
    """Czy warstwa (albo zestaw warstw) jest wyłączona."""
    if mupdf.pdf_to_name(mupdf.pdf_dict_gets(d, "Type")) != "OCMD":
        return mupdf.pdf_to_num(d) in off
    of = mupdf.pdf_dict_gets(d, "OCGs")
    nums = [mupdf.pdf_to_num(mupdf.pdf_array_get(of, i)) for i in range(mupdf.pdf_array_len(of))] if mupdf.pdf_is_array(of) else \
        [mupdf.pdf_to_num(of)]
    state = [n not in off for n in nums if n]
    if not state:
        return False
    rule = mupdf.pdf_to_name(mupdf.pdf_dict_gets(d, "P")) or "AnyOn"
    return not {"AllOn": all(state), "AnyOff": not all(state), "AllOff": not any(state)}.get(rule, any(state))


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
