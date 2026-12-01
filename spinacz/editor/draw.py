"""Obiekty na ekranie (QPainter) i w pliku (treść PDF). Obie strony korzystają z tych samych kształtów."""
from __future__ import annotations

import contextlib
import math

import pymupdf as fitz
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QImage, QPainter, QPainterPath, QPainterPathStroker, QPen, QTransform

from ..edit import overlay as ov
from ..edit.dom import Matrix, mul
from ..pdfcore import FITZ_LOCK
from . import typeset
from .objects import ARROW, DASHES, ELLIPSE, IMAGE, INK, LINES, RECT, TEXT, Obj, to_json
from .typeset import numbers

ROUND = 2.0
PREVIEW_PIXELS = 24_000_000


# ---- kształty -----------------------------------------------------------------------------------

def shape(o: Obj) -> QPainterPath:
    """Kształt figury w układzie obiektu."""
    p = QPainterPath()
    if o.kind == RECT:
        p.addRect(0, 0, o.w, o.h)
    elif o.kind == ELLIPSE:
        p.addEllipse(QRectF(0, 0, o.w, o.h))
    elif o.kind in LINES:
        p.moveTo(0, 0)
        p.lineTo(*(_shaft(o) if o.kind == ARROW else (o.w, o.h)))
    elif o.kind == INK:
        for s in o.points:
            _smooth(p, [(a * o.w, b * o.h) for a, b in s])
    return p


def _smooth(p: QPainterPath, pts) -> None:
    """Wygładzona kreska: krzywe przez środki odcinków."""
    p.moveTo(*pts[0])
    if len(pts) < 3:
        p.lineTo(*pts[-1])
        return
    for (x0, y0), (x1, y1) in zip(pts[1:], pts[2:]):
        p.quadTo(x0, y0, (x0 + x1) / 2, (y0 + y1) / 2)
    p.lineTo(*pts[-1])


def head_size(o: Obj) -> float:
    return min(max(6.0, 4.5 * o.width), max(1.0, math.hypot(o.w, o.h) * 0.8))


def _shaft(o: Obj) -> "tuple[float, float]":
    """Koniec trzonu strzałki – pod grotem, żeby gruba linia nie wystawała przed czubek."""
    n = math.hypot(o.w, o.h) or 1.0
    k = max(0.0, 1 - head_size(o) * 0.6 / n)
    return o.w * k, o.h * k


def head(o: Obj) -> QPainterPath:
    """Grot strzałki."""
    n = math.hypot(o.w, o.h) or 1.0
    ux, uy = o.w / n, o.h / n
    s = head_size(o)
    p = QPainterPath()
    p.moveTo(o.w, o.h)
    p.lineTo(o.w - ux * s - uy * s * 0.45, o.h - uy * s + ux * s * 0.45)
    p.lineTo(o.w - ux * s * 0.75, o.h - uy * s * 0.75)
    p.lineTo(o.w - ux * s + uy * s * 0.45, o.h - uy * s - ux * s * 0.45)
    p.closeSubpath()
    return p


def pen(o: Obj) -> QPen:
    if not o.stroke or o.width <= 0:
        return QPen(Qt.NoPen)
    q = QPen(QColor(o.stroke), o.width)
    round_ends = o.kind == INK or o.dash == "dot"
    q.setCapStyle(Qt.RoundCap if round_ends else Qt.FlatCap)
    q.setJoinStyle(Qt.RoundJoin if o.kind == INK else Qt.MiterJoin)
    q.setMiterLimit(10)
    if DASHES[o.dash]:
        q.setDashPattern(list(DASHES[o.dash]))
    return q


# ---- obrazy -------------------------------------------------------------------------------------

class Images:
    """Obrazy użyte w edycji: zasób PDF (formularz) i jego podgląd na ekran."""

    def __init__(self) -> None:
        self.resources: "dict[str, ov.Res]" = {}
        self._size: "dict[str, tuple[float, float]]" = {}
        self._view: "dict[str, QImage | None]" = {}

    def add(self, res: ov.Res) -> None:
        self.resources[res.name] = res

    def add_page(self, src: fitz.Document, pno: int = 0) -> "tuple[str, float, float]":
        """Strona dokumentu (także z zamienionego pliku graficznego) jako formularz: (nazwa, szerokość, wysokość)."""
        tmp, one = fitz.open(), fitz.open()
        try:
            if any(not layer.get("on", True) for layer in src.get_ocgs().values()):
                # wyłączone warstwy zostałyby w formularzu widoczne – tylko to, co widać
                one.close()
                one = fitz.open("pdf", src.convert_to_pdf(pno, pno + 1))
            else:
                one.insert_pdf(src, from_page=pno, to_page=pno)
            turn = one[0].rotation
            r = one[0].rect
            one[0].set_rotation(0)                          # show_pdf_page źle liczy strony z własnym obrotem
            with contextlib.suppress(Exception):
                one.bake()                                  # adnotacje i pola też widać
            page = tmp.new_page(width=r.width, height=r.height)
            page.show_pdf_page(page.rect, one, 0, rotate=-turn)
            name = page.get_xobjects()[0][1] if page.get_xobjects() else ""
            form = ov.export(tmp, page.xref, name) if name else None
        finally:
            tmp.close()
            one.close()
        if form is None:
            raise ValueError("pusta strona")
        return self.wrapped(form, r.width, r.height)

    def wrapped(self, form: ov.Res, w: float, h: float) -> "tuple[str, float, float]":
        """Formularz o układzie 0 … w, 0 … h jako obraz do wstawienia."""
        return self._wrapped(form, b"/I Do", w, h)

    def add_image(self, img: QImage) -> "tuple[str, float, float]":
        """Obraz ze schowka albo podpis: (nazwa, szerokość, wysokość w punktach przy 144 dpi)."""
        inner = typeset.image(img)
        w, h = img.width() / 2, img.height() / 2
        return self._wrapped(inner, numbers(w, 0, 0, h, 0, 0) + b" cm /I Do", w, h)

    def _wrapped(self, inner: ov.Res, body: bytes, w: float, h: float) -> "tuple[str, float, float]":
        """Zasób w formularzu o wymiarach w × h od zera (takim znajdzie go ponowna edycja) i z jednym kryciem całości."""
        shifted = tuple((ov.shift(text, 1), data) for text, data in inner.objects)
        res = ov.Res.make("XObject", ((f"<</Type/XObject/Subtype/Form/BBox[0 0 {w:.4f} {h:.4f}]/Group<</S/Transparency>>"
                                       "/Resources<</XObject<</I @1@>>>>>>", body), *shifted))
        self.add(res)
        self._size[res.name] = (w, h)
        return res.name, w, h

    def size(self, name: str) -> "tuple[float, float]":
        """Wymiary formularza (jego BBox od zera)."""
        if name not in self._size:
            import re
            m = re.search(r"/BBox\s*\[\s*([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)", self.resources[name].objects[0][0])
            self._size[name] = (float(m.group(3)), float(m.group(4))) if m else (100.0, 100.0)
        return self._size[name]

    def view(self, name: str, w: float, h: float) -> "QImage | None":
        """Podgląd; im więcej obrazów, tym mniejszy (razem mieszczą się w pamięci, więc żadnego nie trzeba rysować drugi raz)."""
        if name in self._view:
            return self._view[name]
        if name not in self.resources:
            return None
        img = None
        with contextlib.suppress(Exception), FITZ_LOCK:     # np. strona, której MuPDF nie umie narysować
            bw, bh = self.size(name)
            doc = fitz.open()
            try:
                doc.new_page(width=max(bw, 1), height=max(bh, 1))
                piece = ov.Piece("", f"q /{name} Do Q".encode(), (name,))
                n = ov.apply(doc, 0, ov.Overlay((), (piece,), (self.resources[name],)))
                z = min(4.0, (PREVIEW_PIXELS / max(len(self.resources), 6) / max(bw * bh, 1.0)) ** 0.5)
                pix = doc[n].get_pixmap(matrix=fitz.Matrix(z, z), alpha=True)
                img = QImage(pix.samples, pix.width, pix.height, pix.stride, QImage.Format_RGBA8888_Premultiplied).copy()
            finally:
                doc.close()
        self._view[name] = img
        return img


# ---- ekran --------------------------------------------------------------------------------------

def transform(o: Obj) -> QTransform:
    return QTransform(*o.matrix())


def paint(p: QPainter, o: Obj, images: Images) -> None:
    """Rysuje obiekt w układzie strony."""
    p.save()
    p.setTransform(transform(o), True)
    p.setOpacity(p.opacity() * o.opacity)
    if o.kind == TEXT:
        p.scale(1 / typeset.K, 1 / typeset.K)
        typeset.cached(o).drawContents(p)
    elif o.kind == IMAGE:
        img = images.view(o.image, o.w, o.h)
        if img is not None:
            p.setRenderHint(QPainter.SmoothPixmapTransform)
            p.drawImage(QRectF(0, 0, o.w, o.h), img)
        else:
            p.setPen(QPen(QColor("#999999"), 0.7, Qt.DashLine))
            p.drawRect(QRectF(0, 0, o.w, o.h))
    else:
        q, path = pen(o), shape(o)
        filled = bool(o.fill) and o.kind in (RECT, ELLIPSE)
        outline = QPainterPath()
        if q.style() != Qt.NoPen and (o.kind == ARROW or (filled and o.opacity < 1)):
            outline = QPainterPathStroker(q).createStroke(path)         # części nie nakładają się na siebie: jedno krycie
        if filled:
            p.fillPath(path.subtracted(outline) if not outline.isEmpty() else path, QBrush(QColor(o.fill)))
        if o.kind == ARROW and not outline.isEmpty():
            outline = outline.united(head(o))
        if not outline.isEmpty():
            p.fillPath(outline, QBrush(QColor(o.stroke)))
        elif q.style() != Qt.NoPen:
            p.strokePath(path, q)
    p.restore()


# ---- plik ---------------------------------------------------------------------------------------

def _figure(o: Obj) -> bytes:
    out = [b""]
    stroked = bool(o.stroke) and o.width > 0
    filled = bool(o.fill) and o.kind in (RECT, ELLIPSE)
    if stroked:
        out.append(typeset.rgb(o.stroke) + b" RG " + numbers(o.width) + b" w")
        round_ends = o.kind == INK or o.dash == "dot"
        out.append(b"%d J %d j 10 M" % (1 if round_ends else 0, 1 if o.kind == INK else 0))
        if DASHES[o.dash]:
            out.append(b"[" + numbers(*(v * o.width for v in DASHES[o.dash])) + b"] 0 d")
    if filled:
        out.append(typeset.rgb(o.fill) + b" rg")
    if not (stroked or filled):
        return b""
    out.append(typeset.path_ops(shape(o), close=o.kind in (RECT, ELLIPSE)))
    out.append(b"B" if stroked and filled else b"S" if stroked else b"f")
    if o.kind == ARROW:
        out.append(typeset.rgb(o.stroke) + b" rg\n" + typeset.path_ops(head(o)) + b"\nf")
    return b"\n".join(out).strip()


def piece(o: Obj, page: Matrix, pool: typeset.FontPool, images: Images) -> "tuple[ov.Piece, list[ov.Res]]":
    """Obiekt gotowy do wpisania w stronę (page – jej overlay.page_matrix)."""
    resources: "list[ov.Res]" = []
    if o.kind == TEXT:
        body, resources = typeset.content(o, pool)
    elif o.kind == IMAGE:
        res = images.resources[o.image]
        bw, bh = images.size(o.image)
        resources = [res]
        body = numbers(o.w / bw, 0, 0, -o.h / bh, 0, o.h) + f" cm /{res.name} Do".encode()
    else:
        body = _figure(o)
        if o.opacity < 1 and body and (o.kind == ARROW or (o.fill and o.stroke)):
            # wypełnienie i linia nakładają się – krycie ma dotyczyć całej figury
            m = o.width * 5 + 10
            x0, x1, y0, y1 = min(0, o.w) - m, max(0, o.w) + m, min(0, o.h) - m, max(0, o.h) + m
            form = ov.Res.make("XObject", [(f"<</Type/XObject/Subtype/Form/BBox[{x0:.3f} {y0:.3f} {x1:.3f} {y1:.3f}]"
                                            "/Group<</S/Transparency>>/Resources<<>>>>", body)])
            resources = [form]
            body = f"/{form.name} Do".encode()
    start = b"q " + numbers(*mul(o.matrix(), page)) + b" cm"
    if o.opacity < 1:
        v = f"{o.opacity:.3g}"
        gs = ov.Res.make("ExtGState", [(f"<</Type/ExtGState/ca {v}/CA {v}>>", None)])
        resources = [*resources, gs]
        start += f" /{gs.name} gs".encode()
    names = tuple(dict.fromkeys(r.name for r in resources))
    return ov.Piece(to_json(o, page), start + b"\n" + body + b"\nQ", names), resources


def compose(objs: "tuple[Obj, ...]", page: Matrix, pool: typeset.FontPool, images: Images,
            ready: "dict[Obj, tuple[ov.Piece, list[ov.Res]]] | None" = None) -> ov.Overlay:
    """Wszystkie obiekty strony. ready – niezmienione obiekty wczytane z pliku (zostają takie, jakie były)."""
    layers: "tuple[list, list]" = ([], [])
    resources: "dict[str, ov.Res]" = {}
    for o in objs:
        got, res = (ready or {}).get(o) or piece(o, page, pool, images)
        layers[0 if o.under else 1].append(got)
        resources.update((r.name, r) for r in res)
    return ov.Overlay(tuple(layers[0]), tuple(layers[1]), tuple(resources.values()))
