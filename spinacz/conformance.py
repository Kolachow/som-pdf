"""Co plik PDF mówi o sobie: deklarowana zgodność z PDF/A i PDF/X oraz podpisy cyfrowe. Samej zgodności nie sprawdzamy."""
from __future__ import annotations

import re

_NS_PDFA = b"http://www.aiim.org/pdfa/ns/id/"
_NS_PDFX = b"http://www.npes.org/pdfx/ns/id/"
_PDFX = re.compile(r"PDF/X-\d{1,2}[a-z]{0,3}")
_REF = re.compile(r"(\d+) 0 R")
_MAX_XMP = 2_000_000
_MAX_FIELDS = 20_000


def _xmp(doc) -> bytes:
    kind, value = doc.xref_get_key(doc.pdf_catalog(), "Metadata")
    if kind != "xref":
        return b""
    raw = doc.xref_stream(int(value.split()[0])) or b""
    if len(raw) > _MAX_XMP:
        return b""
    for enc, first in (("utf-16-be", b"\xfe\xff"), ("utf-16-le", b"\xff\xfe")):
        if raw.startswith(first):
            return raw[2:].decode(enc, "replace").encode()
    return raw


def _prop(xmp: bytes, ns: bytes, name: bytes) -> str:
    """Wartość właściwości XMP zapisanej jako atrybut albo element."""
    for prefix in set(re.findall(rb"xmlns:([\w.-]{1,40})\s*=\s*[\"']" + re.escape(ns) + rb"[\"']", xmp)):
        q = re.escape(prefix + b":" + name)
        m = (re.search(rb"\s" + q + rb"\s*=\s*[\"']\s*([^\"'<>]{0,40}?)\s*[\"']", xmp)
             or re.search(rb"<" + q + rb"\s*>\s*([^<>]{0,40}?)\s*</", xmp))
        if m:
            return m.group(1).decode("latin-1")
    return ""


def declared(doc) -> tuple[str, ...]:
    """Np. ("PDF/A-2b", "PDF/X-4"). Wywołujący trzyma FITZ_LOCK."""
    out = []
    try:
        xmp = _xmp(doc)
        part = _prop(xmp, _NS_PDFA, b"part")
        if re.fullmatch(r"[1-9]", part):
            level = _prop(xmp, _NS_PDFA, b"conformance").lower()
            out.append(f"PDF/A-{part}{level if re.fullmatch('[abuef]', level) else ''}")
        versions = [_prop(xmp, _NS_PDFX, b"GTS_PDFXVersion")]
        kind, value = doc.xref_get_key(-1, "Info")
        if kind == "xref":
            info = int(value.split()[0])
            versions = [doc.xref_get_key(info, k)[1] for k in ("GTS_PDFXConformance", "GTS_PDFXVersion")] + versions
        m = next(filter(None, map(_PDFX.match, versions)), None)
        if m:
            out.append(m.group())
    except Exception:
        pass
    return tuple(out)


def _signature_fields(doc) -> "list[int]":
    """Numery obiektów pól ze złożonym podpisem."""
    kind, value = doc.xref_get_key(doc.pdf_catalog(), "AcroForm/Fields")
    if kind == "xref":
        value = doc.xref_object(int(value.split()[0]), compressed=True)
    elif kind != "array":
        return []
    todo = [int(n) for n in _REF.findall(value)]
    seen: set[int] = set()
    out = []
    while todo and len(seen) < _MAX_FIELDS:
        x = todo.pop()
        if x in seen or not 0 < x < doc.xref_length():
            continue
        seen.add(x)
        kind, value = doc.xref_get_key(x, "Kids")
        if kind == "array":
            todo += [int(n) for n in _REF.findall(value)]
        if doc.xref_get_key(x, "FT")[1] == "/Sig" and doc.xref_get_key(x, "V")[0] in ("xref", "dict"):
            out.append(x)
    return out


def signed(doc) -> bool:
    """Czy w pliku jest złożony podpis cyfrowy. Wywołujący trzyma FITZ_LOCK."""
    try:
        return doc.get_sigflags() > 0 and bool(_signature_fields(doc))
    except Exception:
        return False


def drop_signatures(doc) -> None:
    """Usuwa z pól wartości podpisów (w nowym pliku i tak byłyby nieważne); wygląd podpisu na stronie zostaje."""
    if doc.get_sigflags() <= 0:
        return
    for x in _signature_fields(doc):
        for key in ("V", "Lock", "SV"):
            if doc.xref_get_key(x, key)[0] != "null":
                doc.xref_set_key(x, key, "null")
    cat = doc.pdf_catalog()
    kind, value = doc.xref_get_key(cat, "AcroForm")
    if kind == "xref":
        doc.xref_set_key(int(value.split()[0]), "SigFlags", "null")
    elif kind == "dict":
        doc.xref_set_key(cat, "AcroForm/SigFlags", "null")
