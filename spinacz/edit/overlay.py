"""Dopisane obiekty (tekst, obrazy, figury, znak wodny, podpis): leżą w osobnych strumieniach przed treścią strony i za nią.
Treść oryginalna zostaje co do bajtu. Każda zmiana to nowa wersja strony na końcu tego samego dokumentu – tę samą funkcję
wykonuje program i proces rysujący, więc numery stron są w obu takie same.

Spis obiektów trafia też do pliku (PieceInfo strony – miejsce na dane programu, który ją zmienił), dzięki czemu po
zapisaniu i ponownym otwarciu obiekty znów można poprawiać."""
from __future__ import annotations

import hashlib
import json
import re
import zlib
from typing import NamedTuple

import pymupdf as fitz
from pymupdf import mupdf

from . import lexer
from .resources import get, keys, page_resources, present

APP_KEY = "SoMPDF"
FORMAT = 1
PREFIX = "SoM"                                              # nazwy naszych zasobów zaczynają się od tego
CATEGORIES = ("Font", "XObject", "ExtGState")
MAX_INDEX = 32 * 1024 * 1024
MAX_OBJECTS = 5000                                          # obiekty jednego zasobu (np. wstawionej strony PDF)
_TEXT = r"(\((?:[^()\\]|\\.)*\)|/[^\s/<>\[\](){}%]*)"                # napisy i nazwy: w nich to, co wygląda jak odwołanie, nim nie jest
_REF = re.compile(_TEXT + r"|@(\d+)@", re.S)
_XREF = re.compile(_TEXT + r"|\b(\d+) 0 R\b", re.S)
_STATES = re.compile(rb"\((?:[^()\\]|\\.)*\)|%[^\r\n]*|<<|>>|<[0-9A-Fa-f\s]*>"
                     rb"|(?<![^\s\x00\[\]()<>{}])([qQ]|BI)(?![^\s\x00\[\]()<>{}/%])|([()<])", re.S)
_PIECE = re.compile(rb"/Artifact <</SoM \d+>> BDC\n(.*)\nEMC\n", re.S)


class Res(NamedTuple):
    """Zasób gotowy do wstawienia w dowolny dokument: obiekty PDF, w których „@k@” to odwołanie do k-tego z nich.
    Pierwszy jest tym, do którego odwołuje się treść. Nazwa wynika z zawartości, więc równa nazwa = ten sam zasób."""
    category: str                                           # jedna z CATEGORIES
    name: str
    objects: "tuple[tuple[str, bytes | None], ...]"         # (słownik, strumień zakodowany tak, jak mówi Filter)

    @classmethod
    def make(cls, category: str, objects) -> "Res":
        objects = tuple(objects)
        h = hashlib.sha256(category.encode())
        for text, data in objects:
            h.update(b"\0" + text.encode("utf-8") + b"\0" + (data if data is not None else b"-"))
        return cls(category, f"{PREFIX}{category[0]}{h.hexdigest()[:16]}", objects)


class Piece(NamedTuple):
    """Jeden obiekt: opis do ponownej edycji (JSON) i to, co rysuje (układ strony PDF, zamknięte w q … Q)."""
    data: str
    content: bytes
    uses: "tuple[str, ...]" = ()


class Overlay(NamedTuple):
    under: "tuple[Piece, ...]" = ()
    over: "tuple[Piece, ...]" = ()
    resources: "tuple[Res, ...]" = ()

    @property
    def pieces(self) -> "tuple[Piece, ...]":
        return self.under + self.over


class CannotEdit(ValueError):
    """Do tej strony nie da się nic dopisać (np. uszkodzona treść)."""


class Version(NamedTuple):
    """Jak powstała dodatkowa strona dokumentu: z której strony i co na niej zrobiono (None = zdjęto dopisane obiekty
    albo – z delta – zmieniono oryginalną treść, albo – z notes – adnotacje)."""
    base: int
    overlay: "Overlay | None"
    delta: "object | None" = None                           # delta.Delta
    notes: "object | None" = None                           # annots.Notes


def _pdf(doc: fitz.Document):
    return fitz._as_pdf_document(doc)


def page_count(doc: fitz.Document) -> int:
    return mupdf.pdf_count_pages(_pdf(doc))


# ---- strona jako kopia innej ------------------------------------------------------------------

def append_page(doc: fitz.Document, base: int, change=None) -> int:
    """Dokłada na końcu kopię strony (treść, zasoby i adnotacje są wspólne z oryginałem); change(pdf, słownik) ją zmienia."""
    pdf = _pdf(doc)
    old = mupdf.pdf_lookup_page_obj(pdf, base)
    obj = mupdf.pdf_copy_dict(mupdf.pdf_resolve_indirect(old))
    for key in ("Resources", "MediaBox", "CropBox", "Rotate"):
        value = mupdf.pdf_dict_get_inheritable(old, mupdf.pdf_new_name(key))
        if present(value):
            mupdf.pdf_dict_puts(obj, key, value)
    if change is not None:
        change(pdf, obj)
    mupdf.pdf_insert_page(pdf, -1, mupdf.pdf_add_object(pdf, obj))
    doc._reset_page_refs()
    return page_count(doc) - 1


def add_version(doc: fitz.Document, pno: int, version: Version) -> None:
    """Wykonuje wersję, która ma dostać numer pno. Gdy się nie uda, w jej miejscu jest zwykła kopia – numery następnych
    wersji muszą się zgadzać."""
    count = page_count(doc)
    if count > pno:
        return                                              # już wykonana
    if count < pno:
        raise ValueError("brakuje wcześniejszej wersji strony")
    try:
        if version.delta is not None:
            from .delta import apply_delta
            apply_delta(doc, version.base, version.delta)
        elif version.notes is not None:
            from .annots import apply as apply_notes
            apply_notes(doc, version.base, version.notes)
        elif version.overlay is None:
            strip(doc, version.base)
        else:
            apply(doc, version.base, version.overlay)
        doc.load_page(pno)                                  # strona musi się wczytywać
    except Exception:
        while page_count(doc) > count:
            doc.delete_page(page_count(doc) - 1)
        append_page(doc, version.base)
        raise


# ---- wstawianie -------------------------------------------------------------------------------

def _balance(buf: bytes) -> "tuple[int, int]":
    """(ile razy treść zdejmuje więcej stanów, niż zapisała; ile zostawia niezdjętych)."""
    depth = low = 0
    for m in _STATES.finditer(buf):
        name = m.group(1)
        if name == b"q":
            depth += 1
        elif name == b"Q":
            depth -= 1
            low = min(low, depth)
        elif name or m.group(2):                            # obraz w treści, zagnieżdżone nawiasy – potrzebny pełny odczyt
            return _exact_balance(buf)
    return -low, depth - low


def _exact_balance(buf: bytes) -> "tuple[int, int]":
    depth = low = 0
    last = None
    for last in lexer.operators(buf + b"\n/SoM MP\n"):
        if last.name == "q":
            depth += 1
        elif last.name == "Q":
            depth -= 1
            low = min(low, depth)
    if last is None or last.name != "MP":                   # niezamknięty napis albo obraz pochłonąłby to, co dopiszemy
        raise CannotEdit("niezamknięta treść strony")
    return -low, depth - low


def _states(doc: fitz.Document, pno: int) -> "tuple[int, int]":
    """_balance treści strony (liczone raz)."""
    obj = mupdf.pdf_resolve_indirect(mupdf.pdf_lookup_page_obj(_pdf(doc), pno))
    streams = _contents(obj)
    key = tuple(mupdf.pdf_to_num(s) for s in streams)
    known = doc.__dict__.setdefault("_som_states", {})
    if key not in known:
        try:
            known[key] = _balance(b"\n".join(doc.xref_stream(n) or b"" for n in key))
        except Exception as exc:
            known[key] = exc
    if isinstance(known[key], Exception):
        raise CannotEdit(str(known[key])) from known[key]
    return known[key]


def check(doc: fitz.Document, pno: int, following: int) -> None:
    """Rzuca wyjątek, gdy stronie pno nie da się zrobić wersji (o numerze following)."""
    if page_count(doc) < following:
        raise CannotEdit("spis stron nie zgadza się z plikiem")
    _states(doc, pno)


def _contents(obj) -> list:
    """Strumienie treści; wpisy, które nimi nie są, MuPDF też pomija."""
    c = mupdf.pdf_dict_gets(obj, "Contents")
    if not present(c):
        return []
    items = [mupdf.pdf_array_get(c, i) for i in range(mupdf.pdf_array_len(c))] if mupdf.pdf_is_array(c) else [c]
    return [x for x in items if mupdf.pdf_is_stream(x)]


def _parse(text: str, pdf):
    return fitz.JM_pdf_obj_from_str(pdf, text)


def _buffer(data: bytes):
    return mupdf.fz_new_buffer_from_copied_data(data)


def _add_stream(pdf, data: bytes):
    """Nowy strumień (spakowany, gdy to się opłaca)."""
    obj = mupdf.pdf_new_dict(pdf, 2)
    packed = zlib.compress(data, 6)
    if len(packed) < len(data):
        mupdf.pdf_dict_puts(obj, "Filter", mupdf.pdf_new_name("FlateDecode"))
        data = packed
    ref = mupdf.pdf_add_object(pdf, obj)
    mupdf.pdf_update_stream(pdf, ref, _buffer(data), 1)
    return ref


def _install(doc: fitz.Document, res: Res):
    """Odwołanie do zasobu w tym dokumencie (raz wstawiony służy wszystkim stronom)."""
    pdf = _pdf(doc)
    known = doc.__dict__.setdefault("_som_resources", {})
    num = known.get(res.name)
    if num is None:
        if not res.objects:
            raise KeyError(res.name)                        # miał już tu być (render.RenderService._version_msg)
        nums = [mupdf.pdf_create_object(pdf) for _ in res.objects]
        for n, (text, data) in zip(nums, res.objects):
            mupdf.pdf_update_object(pdf, n, _parse(_REF.sub(lambda m: m.group(1) or f"{nums[int(m.group(2))]} 0 R", text), pdf))
            if data is not None:
                mupdf.pdf_update_stream(pdf, mupdf.pdf_new_indirect(pdf, n, 0), _buffer(data), 1)
        num = known[res.name] = nums[0]
    return mupdf.pdf_new_indirect(pdf, num, 0)


def add_resources(doc: fitz.Document, pdf, res, resources: "tuple[Res, ...]") -> None:
    """Dokłada zasoby do słownika (naszej kopii)."""
    for category in CATEGORIES:
        new = [r for r in resources if r.category == category]
        if not new:
            continue
        d = mupdf.pdf_dict_gets(res, category)
        d = mupdf.pdf_copy_dict(d) if mupdf.pdf_is_dict(d) else mupdf.pdf_new_dict(pdf, len(new))
        for r in new:
            mupdf.pdf_dict_puts(d, r.name, _install(doc, r))
        mupdf.pdf_dict_puts(res, category, d)


def _add_resources(doc: fitz.Document, pdf, obj, resources: "tuple[Res, ...]") -> None:
    old = mupdf.pdf_dict_gets(obj, "Resources")
    res = mupdf.pdf_copy_dict(old) if mupdf.pdf_is_dict(old) else mupdf.pdf_new_dict(pdf, 4)
    add_resources(doc, pdf, res, resources)
    mupdf.pdf_dict_puts(obj, "Resources", mupdf.pdf_add_object(pdf, res))


def _array(pdf, items):
    out = mupdf.pdf_new_array(pdf, len(items))
    for x in items:
        mupdf.pdf_array_push(out, x)
    return out


def _digest(data) -> str:
    return hashlib.sha256(bytes(data)).hexdigest()


def apply(doc: fitz.Document, base: int, overlay: Overlay) -> int:
    """Nowa strona: kopia base z dopisanymi obiektami. base nie może mieć ich sama (strip)."""
    def change(pdf, obj) -> None:
        low, extra = _states(doc, base)
        head, tail = bytearray(), bytearray(b"\n" + b"Q\n" * (1 + extra))
        index = []
        for i, piece in enumerate(overlay.pieces):
            under = i < len(overlay.under)
            buf = head if under else tail
            start = len(buf)
            # w dokumencie oznaczonym znacznikami (dostępność) to ozdoba, nie część treści
            buf += b"/Artifact <</SoM %d>> BDC\n" % i + piece.content.strip() + b"\nEMC\n"
            index.append({"d": piece.data, "u": int(under), "s": start, "n": len(buf) - start, "r": list(piece.uses)})
        head += b"q\n" * (1 + low)
        mupdf.pdf_dict_puts(obj, "Contents", _array(pdf, [_add_stream(pdf, bytes(head)), *_contents(obj),
                                                          _add_stream(pdf, bytes(tail))]))
        _add_resources(doc, pdf, obj, overlay.resources)
        private = json.dumps({"v": FORMAT, "head": _digest(head), "tail": _digest(tail), "objects": index},
                             ensure_ascii=True, separators=(",", ":"))
        mine = _parse(f"<</LastModified {fitz.get_pdf_str(fitz.get_pdf_now())}>>", pdf)
        mupdf.pdf_dict_puts(obj, "LastModified", mupdf.pdf_dict_gets(mine, "LastModified"))   # strona z PieceInfo musi ją mieć
        mupdf.pdf_dict_puts(mine, "Private", _add_stream(pdf, private.encode("ascii")))
        info = mupdf.pdf_dict_gets(obj, "PieceInfo")
        info = mupdf.pdf_copy_dict(info) if mupdf.pdf_is_dict(info) else mupdf.pdf_new_dict(pdf, 1)
        mupdf.pdf_dict_puts(info, APP_KEY, mine)
        mupdf.pdf_dict_puts(obj, "PieceInfo", info)

    return append_page(doc, base, change)


# ---- odczyt z pliku ---------------------------------------------------------------------------

def _stored(doc: fitz.Document, pno: int):
    """(spis, treść przed, treść za, strumienie strony), jeżeli strona ma nasze obiekty i nikt ich od zapisu nie ruszał."""
    obj = mupdf.pdf_resolve_indirect(mupdf.pdf_lookup_page_obj(_pdf(doc), pno))
    mine = get(mupdf.pdf_dict_gets(obj, "PieceInfo"), APP_KEY)
    private = get(mine, "Private") if mine is not None else None
    streams = _contents(obj)
    if private is None or not mupdf.pdf_is_stream(private) or len(streams) < 2:
        return None
    ends = [mupdf.pdf_to_num(streams[0]), mupdf.pdf_to_num(streams[-1])]
    raw = doc.xref_stream(mupdf.pdf_to_num(private)) or b""
    if not all(ends) or len(raw) > MAX_INDEX:
        return None
    info = json.loads(raw)
    if not isinstance(info, dict) or info.get("v") != FORMAT:
        return None
    head, tail = (doc.xref_stream(n) or b"" for n in ends)
    if _digest(head) != info.get("head") or _digest(tail) != info.get("tail"):
        return None
    return info, head, tail, streams


def has_objects(doc: fitz.Document, pno: int) -> bool:
    try:
        return _stored(doc, pno) is not None
    except Exception:                                       # plik może być dowolnie uszkodzony
        return False


def read(doc: fitz.Document, pno: int) -> "Overlay | None":
    """Obiekty dopisane kiedyś przez nas do tej strony."""
    try:
        found = _stored(doc, pno)
        if found is None:
            return None
        info, head, tail, _ = found
        pieces: "tuple[list, list]" = ([], [])
        names: "dict[str, None]" = {}
        for o in info["objects"]:
            under = bool(o["u"])
            buf, start, n = (head if under else tail), int(o["s"]), int(o["n"])
            m = _PIECE.fullmatch(buf[start:start + n]) if start >= 0 and n > 0 else None
            if m is None:
                return None
            uses = tuple(str(x) for x in o["r"])
            names.update(dict.fromkeys(uses))
            pieces[0 if under else 1].append(Piece(str(o["d"]), m.group(1), uses))
        obj = mupdf.pdf_resolve_indirect(mupdf.pdf_lookup_page_obj(_pdf(doc), pno))
        res = mupdf.pdf_dict_gets(obj, "Resources")
        return Overlay(tuple(pieces[0]), tuple(pieces[1]), tuple(_export(doc, res, n) for n in names))
    except Exception:
        return None


def export(doc: fitz.Document, page_xref: int, name: str) -> Res:
    """Zasób strony z wszystkim, do czego się odwołuje."""
    return _export(doc, page_resources(doc, page_xref), name)


def shift(text: str, by: int) -> str:
    """Odwołania przesunięte, gdy obiekty zasobu stają się częścią większego."""
    return _REF.sub(lambda m: m.group(1) or f"@{int(m.group(2)) + by}@", text)


def _export(doc: fitz.Document, resources, name: str) -> Res:
    for category in CATEGORIES:
        obj = get(mupdf.pdf_dict_gets(resources, category), name)
        if obj is not None and mupdf.pdf_to_num(obj):
            break
    else:
        raise KeyError(name)
    order = [mupdf.pdf_to_num(obj)]
    index = {order[0]: 0}
    objects = []
    for n in order:                                         # rośnie w trakcie: kolejne odwołania
        if len(order) > MAX_OBJECTS:
            raise ValueError("zbyt wiele obiektów")
        text = re.sub(r"/Length \d+( 0 R)?", "", doc.xref_object(n, compressed=True, ascii=True))
        for m in _XREF.finditer(text):
            if m.group(2) and index.setdefault(int(m.group(2)), len(order)) == len(order):
                order.append(int(m.group(2)))
        text = _XREF.sub(lambda m: m.group(1) or f"@{index[int(m.group(2))]}@", text)
        objects.append((text, doc.xref_stream_raw(n) if doc.xref_is_stream(n) else None))
    return Res(category, name, tuple(objects))


def strip(doc: fitz.Document, base: int) -> int:
    """Nowa strona: base bez naszych obiektów (dokładnie taka treść, jaka była przed ich dopisaniem)."""
    found = _stored(doc, base)
    if found is None:
        raise ValueError("strona nie ma dopisanych obiektów")
    info, _, _, streams = found
    names = {str(x) for o in info["objects"] for x in o["r"]}

    def change(pdf, obj) -> None:
        mupdf.pdf_dict_puts(obj, "Contents", _array(pdf, streams[1:-1]))
        res = mupdf.pdf_dict_gets(obj, "Resources")
        if mupdf.pdf_is_dict(res):
            res = mupdf.pdf_copy_dict(res)
            for category in CATEGORIES:
                d = mupdf.pdf_dict_gets(res, category)
                mine = names & set(keys(d)) if mupdf.pdf_is_dict(d) else ()
                if mine:
                    d = mupdf.pdf_copy_dict(d)
                    for n in mine:
                        mupdf.pdf_dict_dels(d, n)
                    mupdf.pdf_dict_puts(res, category, d)
            mupdf.pdf_dict_puts(obj, "Resources", mupdf.pdf_add_object(pdf, res))
        piece = mupdf.pdf_copy_dict(mupdf.pdf_dict_gets(obj, "PieceInfo"))
        mupdf.pdf_dict_dels(piece, APP_KEY)
        if mupdf.pdf_dict_len(piece):
            mupdf.pdf_dict_puts(obj, "PieceInfo", piece)
        else:
            mupdf.pdf_dict_dels(obj, "PieceInfo")

    return append_page(doc, base, change)


def _transform(doc: fitz.Document, pno: int):
    """Bez wczytywania strony – wczytując ją, MuPDF dopisuje wygląd niektórym adnotacjom."""
    box, ctm = mupdf.FzRect(), mupdf.FzMatrix()
    mupdf.pdf_page_obj_transform(mupdf.pdf_lookup_page_obj(_pdf(doc), pno), box, ctm)
    return box, fitz.Matrix(ctm)


def page_size(doc: fitz.Document, pno: int) -> "tuple[float, float]":
    """Wymiary strony na ekranie (punkty)."""
    box, ctm = _transform(doc, pno)
    r = fitz.Rect(box.x0, box.y0, box.x1, box.y1) * ctm
    return r.width, r.height


def page_matrix(doc: fitz.Document, pno: int) -> "tuple[float, ...]":
    """Układ strony na ekranie (punkty, y w dół, po obrocie strony) → układ treści PDF."""
    _, ctm = _transform(doc, pno)
    return tuple(~ctm)
