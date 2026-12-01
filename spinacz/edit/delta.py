"""Delta – zapis zmian jednej strony: które bajty treści zamienić na jakie. Da się ją zapisać i odtworzyć w innym procesie
na tym samym pliku (np. po awarii). Oryginalna strona zostaje nietknięta: powstaje jej nowa wersja w tym samym dokumencie."""
from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import NamedTuple

import pymupdf as fitz
from pymupdf import mupdf

from . import lexer
from .overlay import Res, add_resources, append_page
from .resources import get, identity, keys, lookup, own, page_resources, present

# operatory -> kategoria zasobów, z której biorą nazwę
USES = {"Do": "XObject", "Tf": "Font", "sh": "Shading", "scn": "Pattern", "SCN": "Pattern"}
PRUNED = ("XObject", "Font", "Shading", "Pattern")


class Edit(NamedTuple):
    path: "tuple[int, ...]"         # strumień: () = strona, (pozycja Do, …) = formularz
    start: int
    end: int
    data: bytes


@dataclass(frozen=True)
class Delta:
    page: str                                               # odcisk strony, dla której powstała (resources.identity)
    digests: "tuple[tuple[tuple[int, ...], str], ...]"      # SHA-256 zmienianych strumieni
    edits: "tuple[Edit, ...]"
    prune: bool = False                                     # usunąć z nowej wersji zasoby, których już nic nie używa
    resources: "tuple[Res, ...]" = ()                       # nowe zasoby, do których odwołują się zmienione bajty
    groups: "tuple[tuple[int, ...], ...]" = ()              # formularze, które mają się stać grupami przezroczystości


class WrongPage(ValueError):
    """Strona jest inna niż ta, dla której powstała delta."""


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
        self.groups = set(delta.groups)
        self.paths = {p[:k] for p in (*self.edits, *self.groups) for k in range(len(p) + 1)}

    def stream(self, path: tuple, buf: bytes, stack: tuple):
        """(nowa treść, nowe zasoby) – formularze zmieniane w środku są kopiowane pod nowymi nazwami. stack – zasoby
        strumienia (pierwsze) i strumieni, w których leży."""
        want = self.digests.get(path)
        if want is not None and hashlib.sha256(buf).hexdigest() != want:
            raise WrongPage("inna treść")
        res = self.copy(stack[0])
        stack = (res, *stack[1:])
        edits = list(self.edits.get(path, ()))
        if edits and self.delta.resources:
            add_resources(self.doc, self.pdf, res, self.delta.resources)
        for child in sorted(p for p in self.paths if len(p) == len(path) + 1 and p[:-1] == path):
            at = child[-1]
            op = _do_at(buf, at)
            form = lookup(stack, "XObject", str(op.args[-1]))
            if form is None or not mupdf.pdf_is_stream(form):
                raise WrongPage("brak formularza")
            num = mupdf.pdf_to_num(form)
            # formularz bez własnych zasobów bierze je ze strony – jego kopia dostaje je na własność
            body, inner = self.stream(child, self.doc.xref_stream(num) or b"", (own(form) or (res,)) + stack)
            xobjects = self.copy(mupdf.pdf_dict_gets(res, "XObject"))
            mupdf.pdf_dict_puts(res, "XObject", xobjects)
            name = self.free_name(stack)
            mupdf.pdf_dict_puts(xobjects, name, self.copy_form(num, body, inner, child in self.groups))
            edits.append((at, at + op.end, b"/" + name.encode("ascii") + b" Do"))
        body = lexer.patched(buf, edits) if edits else buf
        if self.delta.prune:
            prune(self.doc, body, stack)
        return body, res

    def copy(self, obj):
        """Płytka kopia słownika (wspólny słownik wielu stron zostaje bez zmian)."""
        return mupdf.pdf_copy_dict(obj) if obj is not None and mupdf.pdf_is_dict(obj) else mupdf.pdf_new_dict(self.pdf, 4)

    def copy_form(self, num: int, body: bytes, res, group: bool = False):
        obj = self.copy(mupdf.pdf_load_object(self.pdf, num))
        for key in ("Filter", "DecodeParms", "Length"):
            mupdf.pdf_dict_dels(obj, key)
        mupdf.pdf_dict_puts(obj, "Resources", res)
        if group:
            kind = mupdf.pdf_new_dict(self.pdf, 1)
            mupdf.pdf_dict_puts(kind, "S", mupdf.pdf_new_name("Transparency"))
            mupdf.pdf_dict_puts(obj, "Group", kind)
        ref = mupdf.pdf_add_object(self.pdf, obj)
        self.doc.update_stream(mupdf.pdf_to_num(ref), body, new=True)
        return ref

    @staticmethod
    def free_name(stack: tuple) -> str:
        taken = {k for res in stack for k in keys(mupdf.pdf_dict_gets(res, "XObject"))}
        return next(f"SoMf{i}" for i in range(1, len(taken) + 2) if f"SoMf{i}" not in taken)


def apply_delta(doc: fitz.Document, pno: int, delta: Delta) -> int:
    """Nowa wersja strony na końcu dokumentu; zwraca jej numer. Przy błędzie dokument zostaje bez nowej strony."""
    if identity(doc, pno) != delta.page:
        raise WrongPage("inna strona")
    page = doc[pno]
    w = _Writer(doc, delta)
    body, res = w.stream((), page.read_contents() or b"", (page_resources(doc, page.xref),))
    count = doc.page_count

    def change(pdf, obj) -> None:
        contents = doc.get_new_xref()
        doc.update_object(contents, "<<>>")
        doc.update_stream(contents, body, new=True)
        mupdf.pdf_dict_puts(obj, "Contents", mupdf.pdf_new_indirect(pdf, contents, 0))
        mupdf.pdf_dict_puts(obj, "Resources", mupdf.pdf_add_object(pdf, res))

    try:
        append_page(doc, pno, change)
        doc.load_page(count)                                # strona musi się wczytywać
    except Exception:
        if doc.page_count > count:
            doc.delete_page(count)
        raise
    return count


# ---- czyszczenie zasobów ----------------------------------------------------------------------

class _Names:
    """Nazwy zasobów potrzebne treści, razem z tym, co biorą z niej formularze, wzory, maski i czcionki Type3."""

    def __init__(self, doc: fitz.Document) -> None:
        self.doc = doc
        self.known: "dict[int, dict[str, set]]" = {}        # obiekt → czego mu brakuje we własnych zasobach

    def needed(self, bodies: "list[bytes]", stack: tuple) -> "dict[str, set]":
        used: "dict[str, set]" = {c: set() for c in PRUNED}
        for buf in bodies:
            for op in lexer.operators(buf):
                category = USES.get(op.name)
                if category:
                    used[category].update(str(a) for a in op.args if isinstance(a, lexer.Name))
        for obj, streams in self.borrowers(stack[0]):
            self.add(used, self.missing(obj, streams, stack))
        todo, seen = list(used["XObject"]), set()
        while todo:
            name = todo.pop()
            if name in seen:
                continue
            seen.add(name)
            obj = lookup(stack, "XObject", name)
            if obj is not None and mupdf.pdf_is_stream(obj) and mupdf.pdf_to_name(mupdf.pdf_dict_gets(obj, "Subtype")) == "Form":
                todo += self.add(used, self.missing(obj, [mupdf.pdf_to_num(obj)], stack))
        return used

    @staticmethod
    def add(used: dict, more: dict) -> "list[str]":
        for c, names in more.items():
            used[c] |= names
        return list(more["XObject"])

    def missing(self, obj, streams: "list[int]", stack: tuple) -> "dict[str, set]":
        """Nazwy, których obiekt z własną treścią nie ma we własnych zasobach."""
        num = mupdf.pdf_to_num(obj)
        if num in self.known:
            return self.known[num]
        self.known[num] = {c: set() for c in PRUNED}        # formularz w samym sobie
        res = own(obj)
        used = self.needed([self.doc.xref_stream(n) or b"" for n in streams if n], res + stack)
        self.known[num] = {c: {n for n in names if not res or get(mupdf.pdf_dict_gets(res[0], c), n) is None}
                           for c, names in used.items()}
        return self.known[num]

    def borrowers(self, res) -> list:
        """Czcionki Type3, wzory i maski z tych zasobów: (obiekt, strumienie z treścią)."""
        out = []
        for category in ("Font", "Pattern", "ExtGState"):
            d = mupdf.pdf_dict_gets(res, category)
            for name in keys(d):
                obj = get(d, name)
                if obj is not None and category == "ExtGState":
                    mask = get(obj, "SMask")
                    obj = get(mask, "G") if mask is not None else None
                if obj is None:
                    continue
                procs = get(obj, "CharProcs") if category == "Font" else None
                if procs is not None:
                    out.append((obj, [mupdf.pdf_to_num(p) for k in keys(procs) if (p := get(procs, k)) is not None]))
                elif category != "Font" and mupdf.pdf_is_stream(obj):
                    out.append((obj, [mupdf.pdf_to_num(obj)]))
        return out


def prune(doc: fitz.Document, buf: bytes, stack: tuple) -> None:
    """Usuwa ze słownika zasobów (naszej kopii) wpisy, których treść nie używa – skasowany obraz nie trafi do pliku."""
    res = stack[0]
    for category, names in _Names(doc).needed([buf], stack).items():
        d = mupdf.pdf_dict_gets(res, category)
        if not present(d) or not mupdf.pdf_is_dict(d):
            continue
        copy = mupdf.pdf_copy_dict(d)
        for i in reversed(range(mupdf.pdf_dict_len(copy))):
            key = mupdf.pdf_dict_get_key(copy, i)
            if mupdf.pdf_to_name(key) not in names:
                mupdf.pdf_dict_del(copy, key)
        mupdf.pdf_dict_puts(res, category, copy)
