"""Wybrane obiekty strony bez całej reszty: jako obraz na ekran albo jako zasób, który można wstawić gdzie indziej."""
from __future__ import annotations

import re

import pymupdf as fitz
from pymupdf import mupdf

from .delta import Delta, Edit, apply_delta
from .dom import GROUP, IDENTITY, PATH, TEXT, Box, Matrix, Node, PageDom, apply, inverse, mul
from .overlay import Res, export, page_matrix
from .patch import CannotEdit, PatchSet, _split, without_paint
from .resources import identity, page_resources, present

_ONLY_PATH = re.compile(rb"[\s\d.+\-mlcvyhreWSsfFBbn*]*")
NAME = "SoMPart"


def subtree(dom: PageDom, ids) -> "set[int]":
    out: "set[int]" = set()
    for i in ids:
        out.add(i)
        out.update(dom.nodes[i].children)
    return out


def _blank(dom: PageDom, node: Node, texts: "set[tuple]") -> Edit:
    """Obiekt, który znika; texts – strumienie, w których zostają jakieś napisy."""
    path, start, end = node.anchor
    code = b" "
    if node.kind == TEXT:
        if node.text.render >= 4:                           # napis jest też przycięciem tego, co za nim
            return Edit(path, start, start, b" ")
        if path in texts:                                   # następne zostają na swoich miejscach
            try:
                code = b" " + PatchSet.deleted_text(node, dom.streams[path][start:end]) + b" "
            except CannotEdit:
                pass
    elif node.kind == PATH:
        raw = dom.streams[path][start:end]
        state = b""
        if not _ONLY_PATH.fullmatch(raw):
            try:
                state, raw = _split(raw)
            except CannotEdit:                              # np. q w środku ścieżki: zostaje wszystko oprócz rysowania
                return Edit(path, start, end, b" " + without_paint(raw) + b" ")
        code = b" " + state + b" " + (without_paint(raw) if node.clips else b"") + b" "
    return Edit(path, start, end, code)


class Scratch:
    """Kopia strony w osobnym dokumencie – na niej wycina się obiekty, a oryginał zostaje nietknięty."""

    def __init__(self, doc: fitz.Document, pno: int, dom: PageDom) -> None:
        self.dom = dom
        self.doc = fitz.open()
        self.doc.insert_pdf(doc, from_page=pno, to_page=pno, links=False, annots=False, widgets=False)
        self.identity = identity(self.doc, 0)
        self.matrix = page_matrix(self.doc, 0)              # ekran → strona PDF

    def close(self) -> None:
        self.doc.close()

    def only(self, changes: PatchSet, ids, hidden=()) -> int:
        """Nowa strona kopii: same obiekty ids ze swoimi zmianami, bez hidden (ukrytych warstw w ich wnętrzu)."""
        dom = self.dom
        keep = subtree(dom, ids) - subtree(dom, hidden)
        paths = {dom.nodes[i].anchor.path[:k] for i in keep for k in range(1, len(dom.nodes[i].anchor.path) + 1)}
        texts = {dom.nodes[i].anchor.path for i in keep if dom.nodes[i].kind == TEXT}
        gone: "set[tuple]" = set()
        edits = []
        for n in dom.nodes:
            path = n.anchor.path
            if n.id in keep or any(path[:k] in gone for k in range(1, len(path) + 1)):
                continue
            if n.kind == GROUP:
                where = path + (n.anchor.start,)
                if where in paths:
                    continue                                # w środku jest to, co zostaje
                gone.add(where)
            edits.append(_blank(dom, n, texts))
        made = changes.delta()
        edits += made.edits
        return apply_delta(self.doc, 0, Delta(self.identity, (), tuple(edits), True, made.resources, made.groups))

    def drop(self, pno: int) -> None:
        self.doc.delete_page(pno)

    def picture(self, pno: int, rect, zoom: float) -> fitz.Pixmap:
        """Obraz z przezroczystością; rect w układzie strony na ekranie."""
        return self.doc[pno].get_pixmap(matrix=fitz.Matrix(zoom, zoom), clip=fitz.Rect(rect), alpha=True, annots=False)

    def form(self, pno: int, rect, place: Matrix = IDENTITY) -> Res:
        """Fragment strony jako formularz o układzie 0 … w, 0 … h (y w górę). rect (układ strony na ekranie) jest
        wycinkiem w układzie pola place (pole → ekran), np. obróconego."""
        x0, y0, x1, y1 = rect
        page, pdf = self.doc[pno], fitz._as_pdf_document(self.doc)
        to_page = mul(place, self.matrix)
        to_local: Matrix = mul(inverse(to_page), (1.0, 0.0, 0.0, -1.0, -x0, y1))
        box = Box.of([apply(to_page, x, y) for x, y in ((x0, y0), (x1, y0), (x0, y1), (x1, y1))])
        body = page.read_contents() or b""
        res = page_resources(self.doc, page.xref)
        res = mupdf.pdf_copy_dict(res) if present(res) else mupdf.pdf_new_dict(pdf, 1)
        xref = self.doc.get_new_xref()
        self.doc.update_object(xref, "<</Type/XObject/Subtype/Form/BBox[%s]/Matrix[%s]>>" % (
            " ".join(f"{v:.6f}" for v in box), " ".join(f"{v:.9f}" for v in to_local)))
        mupdf.pdf_dict_puts(mupdf.pdf_load_object(pdf, xref), "Resources", res)
        self.doc.update_stream(xref, body, new=True)
        mine = mupdf.pdf_copy_dict(res)                     # strona: to samo i jeszcze nowy formularz
        own = mupdf.pdf_dict_gets(mine, "XObject")
        own = mupdf.pdf_copy_dict(own) if mupdf.pdf_is_dict(own) else mupdf.pdf_new_dict(pdf, 1)
        mupdf.pdf_dict_puts(own, NAME, mupdf.pdf_new_indirect(pdf, xref, 0))
        mupdf.pdf_dict_puts(mine, "XObject", own)
        mupdf.pdf_dict_puts(mupdf.pdf_load_object(pdf, page.xref), "Resources", mine)
        return export(self.doc, page.xref, NAME)
