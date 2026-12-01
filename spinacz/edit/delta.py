"""Delta – zapis zmian jednej strony: które bajty treści zamienić na jakie. Da się ją zapisać i odtworzyć w innym procesie
na tym samym pliku (np. po awarii). Oryginalna strona zostaje nietknięta: powstaje jej nowa wersja w tym samym dokumencie."""
from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import NamedTuple

import pymupdf as fitz
from pymupdf import mupdf

from . import lexer
from .interp import page_resources

PRUNED = {"XObject": ("Do",), "Font": ("Tf",), "Shading": ("sh",), "Pattern": ("scn", "SCN")}


class Edit(NamedTuple):
    path: "tuple[int, ...]"         # strumień: () = strona, (pozycja Do, …) = formularz
    start: int
    end: int
    data: bytes


@dataclass(frozen=True)
class Delta:
    digests: "tuple[tuple[tuple[int, ...], str], ...]"      # SHA-256 zmienianych strumieni – czy to na pewno ta strona
    edits: "tuple[Edit, ...]"
    prune: bool = False                                     # usunąć z nowej wersji zasoby, których już nic nie używa


class WrongPage(ValueError):
    """Treść strony jest inna niż ta, dla której powstała delta."""


def _do_at(buf: bytes, pos: int) -> "lexer.Op":
    op = next(iter(lexer.operators(buf[pos:])), None)
    if op is None or op.name != "Do" or not op.args or op.start != 0:
        raise WrongPage("brak formularza")
    return op


class _Writer:
    def __init__(self, doc: fitz.Document, delta: Delta) -> None:
        self.doc, self.delta = doc, delta
        self.pdf = fitz._as_pdf_document(doc)
        self.digests = dict(delta.digests)
        self.edits: "dict[tuple, list]" = {}
        for e in delta.edits:
            self.edits.setdefault(e.path, []).append((e.start, e.end, e.data))
        self.paths = {p[:k] for p in self.edits for k in range(len(p) + 1)}

    def stream(self, path: tuple, buf: bytes, res):
        """(nowa treść, nowe zasoby) – formularze zmieniane w środku są kopiowane pod nowymi nazwami."""
        want = self.digests.get(path)
        if want is not None and hashlib.sha256(buf).hexdigest() != want:
            raise WrongPage("inna treść")
        res = self.own(res)
        edits = list(self.edits.get(path, ()))
        for child in sorted(p for p in self.paths if len(p) == len(path) + 1 and p[:-1] == path):
            at = child[-1]
            op = _do_at(buf, at)
            xobjects = self.own(mupdf.pdf_dict_gets(res, "XObject"))
            mupdf.pdf_dict_puts(res, "XObject", xobjects)
            form = mupdf.pdf_dict_gets(xobjects, str(op.args[-1]))
            if not mupdf.pdf_is_stream(form):
                raise WrongPage("brak formularza")
            num = mupdf.pdf_to_num(form)
            own = mupdf.pdf_dict_gets(form, "Resources")
            body, inner = self.stream(child, self.doc.xref_stream(num) or b"", own if mupdf.pdf_is_dict(own) else res)
            name = self.free_name(xobjects)
            mupdf.pdf_dict_puts(xobjects, name, self.copy_form(num, body, inner))
            edits.append((at, at + op.end, b"/" + name.encode("ascii") + b" Do"))
        return (lexer.patched(buf, edits) if edits else buf), res

    def own(self, obj):
        """Płytka kopia słownika (wspólny słownik wielu stron zostaje bez zmian)."""
        return mupdf.pdf_copy_dict(obj) if mupdf.pdf_is_dict(obj) else mupdf.pdf_new_dict(self.pdf, 4)

    def copy_form(self, num: int, body: bytes, res):
        obj = self.own(mupdf.pdf_load_object(self.pdf, num))
        for key in ("Filter", "DecodeParms", "Length"):
            mupdf.pdf_dict_dels(obj, key)
        mupdf.pdf_dict_puts(obj, "Resources", res)
        ref = mupdf.pdf_add_object(self.pdf, obj)
        self.doc.update_stream(mupdf.pdf_to_num(ref), body, new=True)
        return ref

    @staticmethod
    def free_name(d) -> str:
        taken = {mupdf.pdf_to_name(mupdf.pdf_dict_get_key(d, i)) for i in range(mupdf.pdf_dict_len(d))}
        return next(f"SoMf{i}" for i in range(1, len(taken) + 2) if f"SoMf{i}" not in taken)


def apply_delta(doc: fitz.Document, pno: int, delta: Delta) -> int:
    """Nowa wersja strony na końcu dokumentu; zwraca jej numer. Przy błędzie dokument zostaje bez nowej strony."""
    page = doc[pno]
    w = _Writer(doc, delta)
    body, res = w.stream((), page.read_contents() or b"", page_resources(doc, page.xref))
    if delta.prune:
        prune(doc, body, res)
    doc.fullcopy_page(pno, -1)
    new = doc.page_count - 1
    obj = mupdf.pdf_load_object(w.pdf, doc.page_xref(new))
    contents = doc.get_new_xref()
    doc.update_object(contents, "<<>>")
    doc.update_stream(contents, body, new=True)
    mupdf.pdf_dict_puts(obj, "Contents", mupdf.pdf_new_indirect(w.pdf, contents, 0))
    mupdf.pdf_dict_puts(obj, "Resources", mupdf.pdf_add_object(w.pdf, res))
    doc.load_page(new)                                      # strona musi się wczytywać
    return new


def _borrows(obj) -> bool:
    """Obiekt z własną treścią, ale bez własnych zasobów – bierze je ze strony."""
    return not mupdf.pdf_is_dict(mupdf.pdf_dict_gets(obj, "Resources"))


def _borrowing(res) -> bool:
    """Czcionki Type3, wzory i maski, które korzystają z zasobów strony – wtedy niczego z niej nie usuwamy."""
    for category in ("Font", "Pattern", "ExtGState"):
        d = mupdf.pdf_dict_gets(res, category)
        for i in range(mupdf.pdf_dict_len(d) if mupdf.pdf_is_dict(d) else 0):
            obj = mupdf.pdf_dict_get_val(d, i)
            if category == "ExtGState":
                mask = mupdf.pdf_dict_gets(obj, "SMask")
                obj = mupdf.pdf_dict_gets(mask, "G") if mupdf.pdf_is_dict(mask) else None
                if obj is not None and mupdf.pdf_is_stream(obj) and _borrows(obj):
                    return True
            elif category == "Pattern":
                if mupdf.pdf_is_stream(obj) and _borrows(obj):
                    return True
            elif mupdf.pdf_to_name(mupdf.pdf_dict_gets(obj, "Subtype")) == "Type3" and _borrows(obj):
                return True
    return False


def used_names(doc: fitz.Document, buf: bytes, res, depth: int = 0) -> "dict[str, set] | None":
    """Nazwy zasobów używane w treści (i w formularzach bez własnych zasobów); None = treści nie da się sprawdzić."""
    used: dict[str, set] = {c: set() for c in PRUNED}
    if depth > 8 or (depth == 0 and _borrowing(res)):
        return None
    for op in lexer.operators(buf):
        for category, names in PRUNED.items():
            if op.name in names:
                used[category].update(str(a) for a in op.args if isinstance(a, lexer.Name))
    xobjects = mupdf.pdf_dict_gets(res, "XObject")
    for name in list(used["XObject"]):
        obj = mupdf.pdf_dict_gets(xobjects, name) if mupdf.pdf_is_dict(xobjects) else None
        if (obj is not None and mupdf.pdf_is_stream(obj) and _borrows(obj)
                and mupdf.pdf_to_name(mupdf.pdf_dict_gets(obj, "Subtype")) == "Form"):
            inner = used_names(doc, doc.xref_stream(mupdf.pdf_to_num(obj)) or b"", res, depth + 1)
            if inner is None:
                return None
            for c, names in inner.items():
                used[c] |= names
    return used


def prune(doc: fitz.Document, buf: bytes, res) -> None:
    """Usuwa ze słownika zasobów (naszej kopii) wpisy, których treść nie używa – skasowany obraz nie trafi do pliku."""
    used = used_names(doc, buf, res)
    if used is None:
        return
    for category, names in used.items():
        d = mupdf.pdf_dict_gets(res, category)
        if not mupdf.pdf_is_dict(d):
            continue
        copy = mupdf.pdf_copy_dict(d)
        for i in reversed(range(mupdf.pdf_dict_len(copy))):
            key = mupdf.pdf_to_name(mupdf.pdf_dict_get_key(copy, i))
            if key not in names:
                mupdf.pdf_dict_dels(copy, key)
        mupdf.pdf_dict_puts(res, category, copy)
