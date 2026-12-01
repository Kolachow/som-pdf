"""Odnośniki stron w zapisywanym dokumencie: przepisane ze źródła w układzie strony PDF, z celami przeliczonymi na nowe strony."""
from __future__ import annotations

from typing import Callable

import pymupdf as fitz
from pymupdf import mupdf

from .edit.annots import _annots, _name, _num, _pdf, _text, own_target
from .edit.overlay import _parse
from .edit.resources import get

_LOOK = ("Rect", "QuadPoints", "Border", "BS", "C", "CA", "H", "F", "Contents")
_FILE = ("Type", "F", "UF", "FS", "DOS", "Unix", "Mac")
_VIEWS = ("XYZ", "Fit", "FitH", "FitV", "FitR", "FitB", "FitBH", "FitBV")


def _simple(obj, depth: int = 0) -> bool:
    """Same liczby, napisy i nazwy (słownik i lista też tylko z nich): nic, co ciągnęłoby za sobą strony i inne obiekty źródła."""
    if obj is None or mupdf.pdf_is_stream(obj):
        return False
    if mupdf.pdf_is_array(obj):
        return depth < 4 and mupdf.pdf_array_len(obj) <= 20000 and \
            all(_simple(mupdf.pdf_array_get(obj, i), depth + 1) for i in range(mupdf.pdf_array_len(obj)))
    if mupdf.pdf_is_dict(obj):
        return depth < 4 and all(_simple(mupdf.pdf_dict_get_val(obj, i), depth + 1) for i in range(mupdf.pdf_dict_len(obj)))
    return bool(mupdf.pdf_is_number(obj) or mupdf.pdf_is_name(obj) or mupdf.pdf_is_string(obj) or mupdf.pdf_is_bool(obj)
                or mupdf.pdf_is_null(obj))


class Links:
    def __init__(self, out: fitz.Document, uids: "dict[int, int]", places: "dict[tuple[int, int, int], int]") -> None:
        """uids – uid strony układu → miejsce w wyniku; places – (plik, strona, egzemplarz) → miejsce."""
        self.out = out
        self.pdf = _pdf(out)
        self.uids = uids
        self.places = places
        self.pages: "dict[tuple[int, int], int]" = {}       # (plik, numer obiektu strony) → numer strony źródła

    def copy(self, pno: int, doc: fitz.Document, sid: int, page: int, copy: int, log: "Callable[[str], None]") -> None:
        """Odnośniki strony page pliku (egzemplarz copy) na stronie pno wyniku."""
        made = []
        for ref in _annots(doc, page):
            if not mupdf.pdf_is_dict(ref) or _name(get(ref, "Subtype")) != "Link":
                continue
            try:
                new = self._link(doc, sid, ref, copy)
            except Exception as exc:                        # uszkodzony odnośnik nie przerywa zapisu
                log(f"link: {exc!r}")
                continue
            if new is not None:
                made.append(new)
        if not made:
            return
        owner = mupdf.pdf_lookup_page_obj(self.pdf, pno)
        arr = get(owner, "Annots")
        if arr is None or not mupdf.pdf_is_array(arr):
            mupdf.pdf_dict_puts(owner, "Annots", mupdf.pdf_new_array(self.pdf, len(made)))
            arr = mupdf.pdf_dict_gets(owner, "Annots")
        for new in made:
            mupdf.pdf_dict_puts(new, "P", mupdf.pdf_new_indirect(self.pdf, self.out.page_xref(pno), 0))
            mupdf.pdf_array_push(arr, mupdf.pdf_add_object(self.pdf, new))

    def _link(self, doc, sid: int, ref, copy: int):
        new = _parse("<</Type/Annot/Subtype/Link>>", self.pdf)
        action = get(ref, "A")
        kind = _name(get(action, "S")) if action is not None else ""
        mine = own_target(ref)
        if mine is not None:                                # cel wybrany w edytorze: strona dowolnego pliku nowego dokumentu
            at = self.uids.get(mine[2], self.places.get((mine[0], mine[1], 0)))
            if at is None:
                return None
            mupdf.pdf_dict_puts(new, "Dest", self._dest(at, f"/XYZ {self._corner(at)} null"))
        elif action is None or kind == "GoTo":
            dest = get(action, "D") if kind == "GoTo" else get(ref, "Dest")
            if dest is not None and not mupdf.pdf_is_array(dest):
                pdf = _pdf(doc)                             # nazwy – w słowniku Dests, napisy – w drzewie Names
                found = mupdf.pdf_lookup_name(pdf, mupdf.pdf_new_name("Dests"), dest) if mupdf.pdf_is_string(dest) else None
                dest = found if found is not None and found.m_internal else mupdf.pdf_lookup_dest(pdf, dest)
            if dest is not None and mupdf.pdf_is_dict(dest):
                dest = get(dest, "D")
            at = self._place(doc, sid, dest, copy)
            if at is None:
                return None
            mupdf.pdf_dict_puts(new, "Dest", self._dest(at, _view(dest)))
        elif kind == "URI":
            uri = get(action, "URI")
            if uri is None or not mupdf.pdf_is_string(uri):
                return None
            base = mupdf.pdf_dict_getp(mupdf.pdf_trailer(_pdf(doc)), "Root/URI/Base")
            made = _parse("<</S/URI>>", self.pdf)
            if base is not None and mupdf.pdf_is_string(base) and not _has_scheme(_text(uri)):
                mupdf.pdf_dict_puts(made, "URI", mupdf.pdf_new_text_string(_text(base) + _text(uri)))
            else:
                self._take(made, action, ("URI",))
            self._take(made, action, ("IsMap",))
            mupdf.pdf_dict_puts(new, "A", made)
        elif kind in ("GoToR", "Launch"):
            made = _parse(f"<</S/{kind}>>", self.pdf)
            target = get(action, "F")
            if target is not None and mupdf.pdf_is_dict(target):
                spec = _parse("<<>>", self.pdf)
                self._take(spec, target, _FILE)
                mupdf.pdf_dict_puts(made, "F", spec)
            else:
                self._take(made, action, ("F",))
            if get(made, "F") is None:
                return None
            self._take(made, action, ("NewWindow", "D") if kind == "GoToR" else ("NewWindow",))
            mupdf.pdf_dict_puts(new, "A", made)
        else:
            return None
        self._take(new, ref, _LOOK)
        return new if get(new, "Rect") is not None else None

    def _take(self, new, old, names) -> None:
        for k in names:
            v = get(old, k)
            if _simple(v):
                mupdf.pdf_dict_puts(new, k, mupdf.pdf_graft_object(self.pdf, mupdf.pdf_resolve_indirect(v)))

    def _place(self, doc, sid: int, dest, copy: int) -> "int | None":
        """Miejsce w wyniku strony, którą wskazuje cel z pliku źródłowego."""
        if dest is None or not mupdf.pdf_is_array(dest):
            return None
        first = mupdf.pdf_array_get(dest, 0)
        if mupdf.pdf_is_int(first):
            page = mupdf.pdf_to_int(first)
        else:
            num = _num(first)
            if not num:
                return None
            if (sid, num) not in self.pages:
                try:
                    self.pages[sid, num] = mupdf.pdf_lookup_page_number(_pdf(doc), first)
                except Exception:                           # strony nie ma w pliku
                    self.pages[sid, num] = -1
            page = self.pages[sid, num]
        return self.places.get((sid, page, copy), self.places.get((sid, page, 0)))

    def _dest(self, at: int, view: str):
        return _parse(f"[{self.out.page_xref(at)} 0 R{view}]", self.pdf)

    def _corner(self, at: int) -> str:
        """Lewy górny róg wyświetlanej strony w jej układzie."""
        box, ctm = mupdf.FzRect(), mupdf.FzMatrix()
        mupdf.pdf_page_obj_transform(mupdf.pdf_lookup_page_obj(self.pdf, at), box, ctm)
        p = fitz.Point(0, 0) * ~fitz.Matrix(ctm)
        return f"{p.x:.2f} {p.y:.2f}"


def _view(dest) -> str:
    """Widok celu bez strony."""
    out = []
    for i in range(1, min(6, mupdf.pdf_array_len(dest))):
        v = mupdf.pdf_array_get(dest, i)
        out.append("/" + _name(v) if mupdf.pdf_is_name(v) else f"{mupdf.pdf_to_real(v):.3f}" if mupdf.pdf_is_number(v) else "null")
    return " ".join(out) if out and out[0][1:] in _VIEWS else "/Fit"


def _has_scheme(uri: str) -> bool:
    head = uri.split(":", 1)[0] if ":" in uri else ""
    return bool(head) and head[0].isalpha() and all(c.isalnum() or c in "+-." for c in head)
