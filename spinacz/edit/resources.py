"""Słowniki zasobów. Nazwy to bajty – w programie napisy UTF-8 z surrogateescape, tak jak podaje je MuPDF."""
from __future__ import annotations

import hashlib

import pymupdf as fitz
from pymupdf import mupdf

MAX_HASHED = 64                     # ile obrazów strony porównywać co do bajtu


def present(obj) -> bool:
    return obj is not None and obj.m_internal is not None and not mupdf.pdf_is_null(obj)


def keys(d) -> "list[str]":
    return [mupdf.pdf_to_name(mupdf.pdf_dict_get_key(d, i)) for i in range(mupdf.pdf_dict_len(d))] if mupdf.pdf_is_dict(d) else []


def get(d, name: str):
    """Wartość albo None."""
    if not mupdf.pdf_is_dict(d):
        return None
    try:
        obj = mupdf.pdf_dict_gets(d, name)
    except (TypeError, ValueError):                         # nazwa, która nie jest poprawnym UTF-8
        i = next((i for i, k in enumerate(keys(d)) if k == name), None)
        obj = mupdf.pdf_dict_get_val(d, i) if i is not None else None
    return obj if present(obj) else None


def lookup(stack: tuple, category: str, name: str):
    """Zasób o tej nazwie: najpierw z formularza, potem ze stron i formularzy, w których leży (tak jak MuPDF)."""
    for res in stack:
        obj = get(mupdf.pdf_dict_gets(res, category), name) if mupdf.pdf_is_dict(res) else None
        if obj is not None:
            return obj
    return None


def own(obj) -> tuple:
    """Własne zasoby obiektu jako początek stosu (pusty, gdy ich nie ma)."""
    res = mupdf.pdf_dict_gets(obj, "Resources")
    return (res,) if mupdf.pdf_is_dict(res) else ()


def page_resources(doc: fitz.Document, xref: int):
    pdf = fitz._as_pdf_document(doc)
    return mupdf.pdf_dict_get_inheritable(mupdf.pdf_load_object(pdf, xref), mupdf.PDF_ENUM_NAME_Resources)


def identity(doc: fitz.Document, pno: int) -> str:
    """Odcisk strony: treść, obrazy i czcionki. Skany mają zwykle jednakową treść („narysuj Im”), a różne obrazy."""
    page = doc[pno]
    h = hashlib.sha256(page.read_contents() or b"")
    h.update(repr((tuple(page.mediabox), page.rotation)).encode())
    res = page_resources(doc, page.xref)
    for category in ("XObject", "Font"):
        d = mupdf.pdf_dict_gets(res, category) if mupdf.pdf_is_dict(res) else None
        for i, name in enumerate(sorted(keys(d)) if d is not None else ()):
            obj = get(d, name)
            if obj is None:
                continue
            h.update(f"\0{category}/{name}\0".encode("utf-8", "surrogateescape"))
            if category == "Font":
                h.update(mupdf.pdf_to_name(mupdf.pdf_dict_gets(obj, "BaseFont")).encode("utf-8", "surrogateescape"))
            elif mupdf.pdf_is_stream(obj):
                h.update(repr([mupdf.pdf_to_int(mupdf.pdf_dict_gets(obj, k)) for k in ("Width", "Height", "Length")]).encode())
                if i < MAX_HASHED and mupdf.pdf_to_num(obj):
                    h.update(doc.xref_stream_raw(mupdf.pdf_to_num(obj)) or b"")
    return h.hexdigest()
