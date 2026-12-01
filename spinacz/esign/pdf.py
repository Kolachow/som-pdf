"""Podpis w pliku PDF (PAdES B-B / B-T). Pole podpisu dopisujemy przyrostowo, więc wcześniejsze bajty pliku – i podpisy,
które już w nim są – zostają nietknięte."""
from __future__ import annotations

import datetime
import os
import re
from dataclasses import dataclass

import pymupdf as fitz
from pymupdf import mupdf

from ..edit import annots as A
from ..edit.dom import apply
from ..edit.overlay import _parse, page_matrix, page_size
from ..edit.resources import get
from ..pdfcore import FITZ_LOCK
from . import cms

TL, TR, BL, BR = "tl", "tr", "bl", "br"
MARGIN = 24.0
GAP = 6.0
TIMESTAMP_ROOM = 16384
BIGGEST = 1 << 31                                           # bajty pliku
_PLACE = 9999999999
_RANGE = re.compile(rb"/ByteRange\s*\[\s*0\s+%d\s+%d\s+%d\s*\]" % (_PLACE, _PLACE, _PLACE))


class CannotSign(Exception):
    """code: broken (nie da się dopisać bez zapisania od nowa), certified (autor pliku na to nie pozwala), field (pole zajęte)."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class FreeField:
    """Niepodpisane pole podpisu."""
    page: int
    nth: int                                                # które z niepodpisanych pól strony
    name: str
    size: "tuple[float, float]"                             # (0, 0) – pole niewidoczne


@dataclass(frozen=True)
class Mark:
    """Widoczny znak podpisu."""
    look: "A.Look | None"                                   # wygląd w ramce (0, 0, szerokość, wysokość)
    last: bool = False
    corner: str = BR
    field: "tuple[int, int] | None" = None                  # (strona, które niepodpisane pole)


def free_fields(doc: fitz.Document, pno: int) -> "list[FreeField]":
    """Niepodpisane pola podpisu strony. Wywołujący trzyma FITZ_LOCK."""
    return [FreeField(pno, i, ".".join(n for n in reversed([A._text(get(o, "T")) for o in node.chain]) if n), _size(ref))
            for i, (ref, node) in enumerate(_free(doc, pno))]


def _free(doc, pno: int) -> list:
    out = []
    for ref in A._annots(doc, pno):
        if A._name(get(ref, "Subtype")) == "Widget" and any(A._name(get(o, "FT")) == "Sig" for o in A._chain(ref)):
            node = A._terminal(ref)
            if node is not None and A._name(A._inherited(node, "FT")) == "Sig" and A._inherited(node, "V") is None and \
                    not A._int(A._inherited(node, "Ff")) & A.READ_ONLY:
                out.append((ref, node))
    return out


def _turn(ref) -> int:
    mk = get(ref, "MK")
    return A._int(get(mk, "R")) % 360 if mk is not None else 0


def _size(ref) -> "tuple[float, float]":
    """Miejsce na znak w polu, (0, 0) – pole niewidoczne."""
    if A._int(get(ref, "F")) & 2:
        return 0.0, 0.0
    x0, y0, x1, y1 = A._rect(ref)
    return (y1 - y0, x1 - x0) if _turn(ref) % 180 else (x1 - x0, y1 - y0)


def certified(doc) -> "int | None":
    """Na co pozwala autor certyfikowanego pliku: 1 – na nic, 2 – pola i podpisy, 3 – także komentarze (None: nie jest certyfikowany)."""
    sig = mupdf.pdf_dict_getp(mupdf.pdf_trailer(A._pdf(doc)), "Root/Perms/DocMDP")
    if not mupdf.pdf_is_dict(sig):
        return None
    refs = get(sig, "Reference")
    for i in range(mupdf.pdf_array_len(refs)) if refs is not None and mupdf.pdf_is_array(refs) else ():
        params = get(mupdf.pdf_array_get(refs, i), "TransformParams")
        if A._name(get(mupdf.pdf_array_get(refs, i), "TransformMethod")) == "DocMDP" and params is not None:
            return A._int(get(params, "P")) or 2
    return 2


def _field_name(form) -> str:
    """Wolna nazwa pola."""
    fields, taken = get(form, "Fields"), set()
    for i in range(mupdf.pdf_array_len(fields)) if fields is not None and mupdf.pdf_is_array(fields) else ():
        taken.add(A._text(get(mupdf.pdf_array_get(fields, i), "T")))
    n = 1
    while f"Signature{n}" in taken:
        n += 1
    return f"Signature{n}"


def _pdf_date(when: datetime.datetime) -> str:
    offset = when.utcoffset() or datetime.timedelta(0)
    minutes = int(offset.total_seconds() // 60)
    sign, minutes = ("+" if minutes >= 0 else "-"), abs(minutes)
    return when.strftime("D:%Y%m%d%H%M%S") + f"{sign}{minutes // 60:02d}'{minutes % 60:02d}'"


def _value(pdf, room: int, name: str, reason: str, when: datetime.datetime):
    text = f"<</Type/Sig/Filter/Adobe.PPKLite/SubFilter/ETSI.CAdES.detached/M{fitz.get_pdf_str(_pdf_date(when))}" \
           f"/Name{fitz.get_pdf_str(name)}" + (f"/Reason{fitz.get_pdf_str(reason)}" if reason else "") + \
           f"/Prop_Build<</App<</Name/SoM#20PDF>>>>/Contents<{'00' * room}>>>"
    obj = _parse(text, pdf)
    places = mupdf.pdf_new_array(pdf, 4)
    for n in (0, _PLACE, _PLACE, _PLACE):
        mupdf.pdf_array_push(places, mupdf.pdf_new_int(n))
    mupdf.pdf_dict_puts(obj, "ByteRange", places)
    return mupdf.pdf_add_object(pdf, obj)


def _lock(pdf, field, value, root) -> None:
    """Pole może wskazywać pola, które podpis zamyka (Lock)."""
    lock = get(field, "Lock")
    action = A._name(get(lock, "Action")) if lock is not None and mupdf.pdf_is_dict(lock) else ""
    if action not in ("All", "Include", "Exclude"):
        return
    params = _parse(f"<</Type/TransformParams/V/1.2/Action/{action}>>", pdf)
    names = get(lock, "Fields")
    if action != "All" and names is not None and mupdf.pdf_is_array(names):
        mupdf.pdf_dict_puts(params, "Fields", mupdf.pdf_copy_array(names))
    ref = _parse("<</Type/SigRef/TransformMethod/FieldMDP>>", pdf)
    mupdf.pdf_dict_puts(ref, "TransformParams", params)
    mupdf.pdf_dict_puts(ref, "Data", root)
    refs = mupdf.pdf_new_array(pdf, 1)
    mupdf.pdf_array_push(refs, ref)
    mupdf.pdf_dict_puts(value, "Reference", refs)


def _appearance(doc, pdf, look: A.Look, matrix):
    ap = mupdf.pdf_new_dict(pdf, 1)
    mupdf.pdf_dict_puts(ap, "N", A._form(doc, pdf, look._replace(matrix=matrix[:4] + (0.0, 0.0))))
    return ap


def _mark_rect(doc, pno: int, mark: Mark) -> "tuple[tuple[float, float, float, float], tuple[float, ...]]":
    """(prostokąt w układzie strony PDF, macierz wyglądu): znak stoi prosto i nie zasłania wcześniejszych podpisów."""
    (width, height), m = page_size(doc, pno), page_matrix(doc, pno)
    _, _, w, h = mark.look.box
    k = min(1.0, max(0.1, (width - 2 * MARGIN) / w), max(0.1, (height - 2 * MARGIN) / h))
    w, h = w * k, h * k
    x = MARGIN if mark.corner in (TL, BL) else width - MARGIN - w
    y = MARGIN if mark.corner in (TL, TR) else height - MARGIN - h
    step = (h + GAP) * (1 if mark.corner in (TL, TR) else -1)
    others = [fitz.Rect(A._rect(r)) for r in A._annots(doc, pno) if A._name(get(r, "Subtype")) == "Widget"
              and A._name(get(r, "FT")) == "Sig"]
    for _ in range(20):
        pts = [apply(m, *p) for p in ((x, y), (x + w, y), (x + w, y + h), (x, y + h))]
        raw = min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts)
        if not any(fitz.Rect(raw).intersects(o) for o in others if not o.is_empty) or not 0 <= y + step <= height - h:
            break
        y += step
    return raw, tuple(float((v > 1e-6) - (v < -1e-6)) for v in (m[0], m[1], -m[2], -m[3]))     # obrót o wielokrotność 90°


def _shared(pdf, count: int, pno: int, arr) -> bool:
    """Czy listę adnotacji strony ma też inna strona (pole podpisu byłoby na obu)."""
    num = A._num(arr)
    return bool(num) and any(i != pno and A._num(get(mupdf.pdf_lookup_page_obj(pdf, i), "Annots")) == num for i in range(count))


def _add(doc: fitz.Document, room: int, name: str, mark: "Mark | None", reason: str, when: datetime.datetime) -> None:
    pdf = A._pdf(doc)
    allowed = certified(doc)
    if allowed == 1 or allowed is not None and (mark is None or mark.field is None):
        raise CannotSign("certified")
    root = mupdf.pdf_dict_gets(mupdf.pdf_trailer(pdf), "Root")
    form = get(root, "AcroForm")
    if form is None or not mupdf.pdf_is_dict(form):
        form = mupdf.pdf_new_dict(pdf, 2)
        mupdf.pdf_dict_puts(root, "AcroForm", mupdf.pdf_add_object(pdf, form))
        form = get(root, "AcroForm")
    value = _value(pdf, room, name, reason, when)
    mupdf.pdf_dict_puts(form, "SigFlags", mupdf.pdf_new_int(3))
    if mark is not None and mark.field is not None:
        free = _free(doc, mark.field[0])
        if mark.field[1] >= len(free):
            raise CannotSign("field")
        ref, node = free[mark.field[1]]
        if mark.look is not None and any(abs(a - b) > 1 for a, b in zip(_size(ref), mark.look.box[2:])):
            raise CannotSign("field")                       # to nie jest wybrane pole
        _lock(pdf, node.obj, value, root)
        mupdf.pdf_dict_puts(node.obj, "V", value)
        if mark.look is not None:
            turn = {90: (0, 1, -1, 0), 180: (-1, 0, 0, -1), 270: (0, -1, 1, 0)}.get(_turn(ref), (1, 0, 0, 1))
            mupdf.pdf_dict_puts(ref, "AP", _appearance(doc, pdf, mark.look, turn))
        return
    pno = doc.page_count - 1 if mark is not None and mark.last else 0
    page = mupdf.pdf_lookup_page_obj(pdf, pno)
    rect, matrix = _mark_rect(doc, pno, mark) if mark is not None else ((0.0, 0.0, 0.0, 0.0), ())
    nums = " ".join(f"{v:.3f}" for v in rect)
    widget = _parse(f"<</Type/Annot/Subtype/Widget/FT/Sig/T{fitz.get_pdf_str(_field_name(form))}/F 132/Rect[{nums}]"
                    f"/P {doc.page_xref(pno)} 0 R>>", pdf)
    mupdf.pdf_dict_puts(widget, "V", value)
    if mark is not None:
        mupdf.pdf_dict_puts(widget, "AP", _appearance(doc, pdf, mark.look, matrix))
    ref = mupdf.pdf_add_object(pdf, widget)
    for owner, key in ((form, "Fields"), (page, "Annots")):
        arr = get(owner, key)
        if arr is None or not mupdf.pdf_is_array(arr):
            mupdf.pdf_dict_puts(owner, key, mupdf.pdf_new_array(pdf, 2))
            arr = get(owner, key)
        elif key == "Annots" and _shared(pdf, doc.page_count, pno, arr):
            mupdf.pdf_dict_puts(owner, key, mupdf.pdf_copy_array(mupdf.pdf_resolve_indirect(arr)))
            arr = get(owner, key)
        mupdf.pdf_array_push(arr, ref)


def sign(path: str, signer: cms.Signer, *, mark: "Mark | None" = None, reason: str = "", url: str = "",
         when: "datetime.datetime | None" = None, name: str = "") -> None:
    """Podpisuje plik na miejscu (wołający daje plik tymczasowy). Po błędzie plik nadaje się tylko do skasowania."""
    when = when or datetime.datetime.now().astimezone()
    start = os.path.getsize(path)
    room = signer.room() + (TIMESTAMP_ROOM if url else 0)
    if start > BIGGEST:
        raise CannotSign("broken")
    with FITZ_LOCK:
        try:
            doc = fitz.open(path)
        except Exception:
            raise CannotSign("broken") from None
        try:
            if not doc.is_pdf or doc.is_repaired or doc.xref_get_key(-1, "Encrypt")[0] != "null" or not doc.page_count or \
                    not doc.can_save_incrementally():
                raise CannotSign("broken")
            _add(doc, room, name, mark, reason, when)
            doc.save(path, incremental=True, encryption=fitz.PDF_ENCRYPT_KEEP)
        finally:
            doc.close()
    with open(path, "r+b") as f:
        data = bytearray(f.read())
        places = list(_RANGE.finditer(data, start))
        hole = b"<" + b"0" * (2 * room) + b">"
        a = data.find(hole, start)
        if len(places) != 1 or a < 0 or data.find(hole, a + 1) >= 0:
            raise CannotSign("broken")
        b = a + len(hole)
        text = b"/ByteRange[0 %d %d %d]" % (a, b, len(data) - b)
        at, end = places[0].span()
        data[at:end] = text.ljust(end - at)
        with memoryview(data) as view, view[:a] as first, view[b:] as second:
            parts = [first, second]
            done = signer.sign(parts)
            if url:
                done = cms.timestamped(done, url)
            if len(done) > room:
                raise cms.SignError("sign")
            if cms.verify(done, parts) != signer.der:
                raise cms.SignError("verify")
        f.seek(at)
        f.write(data[at:end])
        f.seek(a + 1)
        f.write(done.hex().upper().encode())
        f.flush()
        os.fsync(f.fileno())
