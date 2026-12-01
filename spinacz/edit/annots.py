"""Adnotacje strony: odnośniki, komentarze i pola formularza – odczyt i zmiany. Oryginalne obiekty zostają nietknięte:
nowa wersja strony ma własną listę adnotacji z kopiami tych, które się zmieniły."""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from typing import NamedTuple

import pymupdf as fitz
from pymupdf import mupdf

from .overlay import Res, _add_resources, _add_stream, _parse, append_page
from .resources import get, keys, present

LINK, MARK, NOTE, FIELD, OTHER = "link", "mark", "note", "field", "other"
MARKS = ("Highlight", "Underline", "StrikeOut", "Squiggly")
TEXT, CHECK, RADIO, CHOICE, PUSH, SIGN = "text", "check", "radio", "choice", "push", "sign"     # rodzaje pól
TARGET = "SoMTo"                                            # cel odnośnika: [numer pliku, strona, uid] – rozwiązuje go pdfcore
MAX_LISTED = 5000                                           # ile adnotacji strony pokazuje edytor
MAX_KIDS = 2000
MAX_DEPTH = 32
INHERITED = ("FT", "Ff", "V", "DV", "DA", "Q", "MaxLen", "Opt", "TU", "TM", "I", "TI", "DS", "AA")

# flagi pól (PDF 12.7)
READ_ONLY, MULTILINE, PASSWORD, RADIO_FLAG, PUSH_FLAG, COMBO, EDIT, FILE, MULTI, COMB, RICH = \
    1 << 0, 1 << 12, 1 << 13, 1 << 15, 1 << 16, 1 << 17, 1 << 18, 1 << 20, 1 << 21, 1 << 24, 1 << 25
NO_OFF = 1 << 14                                            # kliknięte kółko nie gaśnie


class Widget(NamedTuple):
    """Jedno miejsce pola na stronie."""
    rect: "tuple[float, float, float, float]"
    rotate: int = 0
    on: str = ""                                            # stan „włączone” kratki albo kółka
    num: int = 0                                            # numer obiektu
    back: str = ""                                          # tło i ramka pola
    border: str = ""
    width: float = 0.0


class Field(NamedTuple):
    name: str                                               # pełna nazwa
    type: str
    flags: int
    value: str                                              # wpis albo stan ("Off" – wyłączone)
    widgets: "tuple[Widget, ...]"                           # wszystkie miejsca pola (także na innych stronach)
    this: int                                               # które z nich to ta adnotacja
    label: str = ""
    options: "tuple[tuple[str, str], ...]" = ()             # lista: (wartość, napis)
    max_len: int = 0
    align: int = 0
    size: float = 0.0                                       # 0 = według wysokości pola
    color: str = "#000000"
    key: int = 0                                            # numer obiektu pola (to samo pole na innych stronach)

    @property
    def fillable(self) -> bool:
        """Czy to pole da się wypełnić."""
        return self.type in (TEXT, CHECK, RADIO, CHOICE) and not self.flags & READ_ONLY and \
            not (self.type == TEXT and self.flags & (PASSWORD | FILE))


class Item(NamedTuple):
    """Adnotacja strony (prostokąty i quady: układ strony PDF)."""
    index: int                                              # miejsce na liście adnotacji strony
    kind: str
    subtype: str
    rect: "tuple[float, float, float, float]"
    quads: "tuple[tuple[float, ...], ...]" = ()
    text: str = ""
    author: str = ""
    date: str = ""
    color: str = ""
    target: str = ""                                        # odnośnik: "uri:…", "page:n", "to:plik:n:uid", "other:…"
    locked: bool = False
    field: "Field | None" = None


class Change(NamedTuple):
    """Zmiana jednej adnotacji."""
    index: int                                              # -1 = nowa
    action: str                                             # "add", "set", "delete", "value"
    entries: "tuple[tuple[str, str], ...]" = ()             # wpisy słownika: (klucz, zapis PDF; "null" usuwa)
    looks: "tuple[Look | None, ...]" = ()                   # nowy wygląd (pole: kolejnych miejsc; None – bez zmian)
    value: str = ""


class Look(NamedTuple):
    content: bytes
    box: "tuple[float, float, float, float]"
    matrix: "tuple[float, ...]" = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
    resources: "tuple[Res, ...]" = ()


class Notes(NamedTuple):
    page: str                                               # odcisk listy adnotacji, dla której powstały zmiany
    changes: "tuple[Change, ...]"


@dataclass
class _Node:
    """Pole końcowe: jego słownik i słowniki miejsc na stronach."""
    obj: object
    kids: list
    chain: list                                             # od pola w górę


class WrongPage(ValueError):
    """Lista adnotacji jest inna niż ta, dla której powstały zmiany."""


# ---- odczyt -----------------------------------------------------------------------------------

def _pdf(doc: fitz.Document):
    return fitz._as_pdf_document(doc)


def _numbers(obj) -> "tuple[float, ...]":
    return tuple(mupdf.pdf_to_real(mupdf.pdf_array_get(obj, i)) for i in range(mupdf.pdf_array_len(obj))) if obj is not None else ()


def _text(obj) -> str:
    try:
        text = mupdf.pdf_to_text_string(obj) if obj is not None and mupdf.pdf_is_string(obj) else ""
    except Exception:                                       # błędny zapis
        return ""
    return text.encode("utf-8", "replace").decode("utf-8")  # bez połówek znaków UTF-16


def _lines(obj) -> str:
    return _text(obj).replace("\r\n", "\n").replace("\r", "\n")


def _name(obj) -> str:
    return mupdf.pdf_to_name(obj) if obj is not None and mupdf.pdf_is_name(obj) else ""


def _rect(obj) -> "tuple[float, float, float, float]":
    n = _numbers(get(obj, "Rect"))
    if len(n) != 4:
        return (0.0, 0.0, 0.0, 0.0)
    return min(n[0], n[2]), min(n[1], n[3]), max(n[0], n[2]), max(n[1], n[3])


def _hex(n: "tuple[float, ...]") -> str:
    if len(n) == 1:
        n = n * 3
    elif len(n) == 4:
        c, m, y, k = n
        n = tuple((1 - v) * (1 - k) for v in (c, m, y))
    if len(n) != 3:
        return ""
    return "#%02X%02X%02X" % tuple(round(255 * min(1.0, max(0.0, v))) for v in n)


def _annots(doc: fitz.Document, pno: int) -> list:
    """Adnotacje strony w kolejności (odwołania)."""
    arr = get(mupdf.pdf_lookup_page_obj(_pdf(doc), pno), "Annots")
    if arr is None or not mupdf.pdf_is_array(arr):
        return []
    return [mupdf.pdf_array_get(arr, i) for i in range(mupdf.pdf_array_len(arr))]


def fingerprint(doc: fitz.Document, pno: int) -> str:
    """Bez numerów obiektów: po nieudanej zmianie w programie i w procesie rysującym bywają różne."""
    h = hashlib.sha256()
    for ref in _annots(doc, pno):
        h.update(repr((_name(get(ref, "Subtype")), _rect(ref), _text(get(ref, "T")), _text(get(ref, "NM")))).encode("utf-8", "replace"))
    return h.hexdigest()[:32]


def read(doc: fitz.Document, pno: int) -> "tuple[Item, ...]":
    """Adnotacje strony, z którymi da się coś zrobić. Wywołujący trzyma FITZ_LOCK."""
    out = []
    for i, ref in enumerate(_annots(doc, pno)[:MAX_LISTED]):
        try:
            item = _item(doc, i, ref)
        except Exception:                                   # uszkodzona adnotacja zostaje taka, jaka jest
            item = None
        if item is not None:
            out.append(item)
    return tuple(out)


def _item(doc, i: int, ref) -> "Item | None":
    subtype = _name(get(ref, "Subtype"))
    if not mupdf.pdf_is_dict(ref) or subtype in ("", "Popup"):
        return None
    rect = _rect(ref)
    flags = mupdf.pdf_to_int(get(ref, "F")) if get(ref, "F") is not None else 0
    if flags & 2 and subtype != "Link":                     # ukryta
        return None
    locked = bool(flags & (64 | 128))
    common = {"text": _lines(get(ref, "Contents")), "author": _text(get(ref, "T")), "date": _text(get(ref, "M")),
              "color": _hex(_numbers(get(ref, "C"))), "locked": locked}
    if subtype == "Link":
        return Item(i, LINK, subtype, rect, target=_target(doc, ref), locked=locked)
    if subtype == "Widget":
        field = _field(doc, ref)
        return Item(i, FIELD, subtype, rect, locked=locked, field=field) if field is not None else None
    if get(ref, "IRT") is not None:                         # odpowiedź w dyskusji – należy do swojego komentarza
        return None
    if subtype in MARKS:
        n = _numbers(get(ref, "QuadPoints"))
        quads = tuple(n[k:k + 8] for k in range(0, len(n) - 7, 8))
        return Item(i, MARK, subtype, rect, quads, **common)
    return Item(i, NOTE if subtype == "Text" else OTHER, subtype, rect, **common)


def _target(doc, ref) -> str:
    mine = own_target(ref)
    if mine is not None:
        return "to:%d:%d" % mine[:2] + (f":{mine[2]}" if mine[2] else "")
    action = get(ref, "A")
    kind = _name(get(action, "S")) if action is not None else ""
    if kind == "URI":
        uri = get(action, "URI")
        raw = mupdf.pdf_to_text_string(uri) if uri is not None and mupdf.pdf_is_string(uri) else ""
        return "uri:" + raw
    dest = get(ref, "Dest") if action is None else get(action, "D") if kind == "GoTo" else None
    if dest is not None:
        page = _dest_page(doc, dest)
        return f"page:{page}" if page >= 0 else "other:GoTo"
    return "other:" + kind


def own_target(ref) -> "tuple[int, int, int] | None":
    """(numer pliku, strona, uid w układzie) odnośnika do strony wybranej w edytorze."""
    n = _numbers(get(ref, TARGET))
    return (int(n[0]), int(n[1]), int(n[2]) if len(n) > 2 else 0) if len(n) in (2, 3) else None


def _dest_page(doc, dest) -> int:
    """Strona celu wewnątrz pliku (-1: nie wiadomo)."""
    try:
        if mupdf.pdf_is_array(dest):
            first = mupdf.pdf_array_get(dest, 0)
            if mupdf.pdf_is_int(first):
                return mupdf.pdf_to_int(first)
            return mupdf.pdf_lookup_page_number(_pdf(doc), first)
        name = mupdf.pdf_to_name(dest) if mupdf.pdf_is_name(dest) else mupdf.pdf_to_text_string(dest)
        found = doc.resolve_names().get(name)
        return int(found.get("page", -1)) if found else -1
    except Exception:
        return -1


def _num(obj) -> int:
    return mupdf.pdf_to_num(obj) if obj is not None else 0


def _chain(ref) -> list:
    """Pole i jego rodzice: od miejsca na stronie w górę."""
    out, seen, obj = [], set(), ref
    while obj is not None and mupdf.pdf_is_dict(obj) and len(out) < MAX_DEPTH and _num(obj) not in seen:
        if _num(obj):
            seen.add(_num(obj))
        out.append(obj)
        obj = get(obj, "Parent")
    return out


def _top(ref):
    """Pole, do którego należy to miejsce: samo albo jego rodzic (pusta nazwa to brak nazwy)."""
    if get(ref, "T") is not None and (_text(get(ref, "T")) or get(ref, "Parent") is None):
        return ref
    up = get(ref, "Parent")
    return up if up is not None and mupdf.pdf_is_dict(up) else None


def _terminal(ref) -> "_Node | None":
    """Pole, do którego należy to miejsce, razem z listą jego miejsc."""
    top = _top(ref)
    if top is None:
        return None
    chain, kids = _chain(top), get(top, "Kids")
    if top is ref or kids is None or not mupdf.pdf_is_array(kids):
        return _Node(top, [ref], chain)
    found = [mupdf.pdf_array_get(kids, k) for k in range(min(MAX_KIDS, mupdf.pdf_array_len(kids)))]
    found = [k for k in found if mupdf.pdf_is_dict(k)]
    if not _num(ref) or not any(_num(k) == _num(ref) for k in found):       # niespójny plik
        return None
    return _Node(top, found, chain)


def _inherited(node: _Node, key: str):
    return next((v for v in (get(o, key) for o in node.chain) if v is not None), None)


def _int(obj) -> int:
    return mupdf.pdf_to_int(obj) if obj is not None else 0


def states(ref) -> "list[str]":
    """Stany wyglądu poza „Off”."""
    n = get(get(ref, "AP"), "N") if get(ref, "AP") is not None else None
    return [k for k in keys(n) if k != "Off"] if n is not None and mupdf.pdf_is_dict(n) and not mupdf.pdf_is_stream(n) else []


_DA_FONT = re.compile(rb"([-+.\d]+)\s+Tf")
_DA_COLOR = re.compile(rb"((?:[-+.\d]+\s+){1,4})(g|rg|k)(?![A-Za-z])")


def _look_of(da: bytes) -> "tuple[float, str]":
    """(rozmiar, kolor) z domyślnego wyglądu."""
    size, color = 0.0, "#000000"
    m = _DA_FONT.search(da)
    try:
        if m:
            size = abs(float(m[1]))
        for m in _DA_COLOR.finditer(da):
            n = tuple(float(v) for v in m[1].split())
            if len(n) == {b"g": 1, b"rg": 3, b"k": 4}[m[2]]:
                color = _hex(n) or color
    except ValueError:
        pass
    return min(size, 300.0), color


def _value_text(v) -> str:
    if v is None:
        return ""
    if mupdf.pdf_is_name(v):
        return mupdf.pdf_to_name(v)
    if mupdf.pdf_is_stream(v):
        return ""
    if mupdf.pdf_is_array(v):                               # lista z kilkoma zaznaczonymi
        return "\n".join(_text(mupdf.pdf_array_get(v, i)) for i in range(mupdf.pdf_array_len(v)))
    return _lines(v)


def _field(doc, ref) -> "Field | None":
    """Pole miejsca na stronie. Odczyt jest wspólny dla wszystkich jego miejsc: pola nigdy nie zmieniamy w pliku na miejscu."""
    known = doc.__dict__.setdefault("_som_read", {})        # numer pola → (numer miejsca: które to miejsce; pole)
    top = _top(ref)
    num, at = _num(top), _num(ref)
    if not num or not at:                                   # pole zapisane wprost na liście strony
        return _read_field(doc, ref)
    if num not in known:
        if len(known) > 20000:
            known.clear()
        kids, listed = get(top, "Kids"), [ref]
        if num != at and kids is not None and mupdf.pdf_is_array(kids):
            listed = [mupdf.pdf_array_get(kids, k) for k in range(min(MAX_KIDS, mupdf.pdf_array_len(kids)))]
            listed = [k for k in listed if mupdf.pdf_is_dict(k)]
        first = next((k for k in listed if _num(k)), None)
        try:
            found = _read_field(doc, first) if first is not None else None
        except Exception:                                   # uszkodzone pole
            found = None
        known[num] = {_num(k): i for i, k in reversed(list(enumerate(listed)))}, found
    places, found = known[num]
    return found._replace(this=places[at]) if found is not None and at in places else None


def _read_field(doc, ref) -> "Field | None":
    node = _terminal(ref)
    if node is None:
        return None
    kind = _name(_inherited(node, "FT"))
    flags = _int(_inherited(node, "Ff"))
    if kind == "Btn":
        type_ = PUSH if flags & PUSH_FLAG else RADIO if flags & RADIO_FLAG else CHECK
    else:
        type_ = {"Tx": TEXT, "Ch": CHOICE, "Sig": SIGN}.get(kind, "")
    if not type_:
        return None
    widgets = []
    for k in node.kids:
        on = next(iter(states(k)), "") if type_ in (CHECK, RADIO) else ""
        mk, bs = get(k, "MK"), get(k, "BS")
        back, border = (_hex(_numbers(get(mk, key))) if mk is not None else "" for key in ("BG", "BC"))
        width = get(bs, "W") if bs is not None else None
        widgets.append(Widget(_rect(k), _int(get(mk, "R")) % 360 if mk is not None else 0, on, _num(k), back, border,
                              min(20.0, abs(mupdf.pdf_to_real(width))) if width is not None else 1.0))
    this = next(i for i, k in enumerate(node.kids) if k is ref or _num(k) == _num(ref))
    options = []
    opt = _inherited(node, "Opt") if type_ == CHOICE else None
    if opt is not None and mupdf.pdf_is_array(opt):
        for k in range(min(MAX_KIDS, mupdf.pdf_array_len(opt))):
            o = mupdf.pdf_array_get(opt, k)
            if mupdf.pdf_is_array(o):
                options.append((_text(mupdf.pdf_array_get(o, 0)), _text(mupdf.pdf_array_get(o, 1))))
            else:
                options.append((_text(o), _text(o)))
    if type_ in (CHECK, RADIO):
        shown = [_name(get(k, "AS")) for k in node.kids]
        value = next((s for s in shown if s not in ("", "Off")), "Off" if any(shown) else _value_text(_inherited(node, "V")) or "Off")
    else:
        value = _value_text(_inherited(node, "V"))
    da = _inherited(node, "DA")
    if da is None:
        da = _form_default(doc)
    size, color = _look_of(mupdf.pdf_to_str_buf(da).encode("latin-1", "replace") if da is not None and mupdf.pdf_is_string(da) else b"")
    names = [_text(get(o, "T")) for o in node.chain]
    return Field(".".join(n for n in reversed(names) if n), type_, flags, value, tuple(widgets), this,
                 _text(_inherited(node, "TU")), tuple(options), max(0, _int(_inherited(node, "MaxLen"))),
                 _int(_inherited(node, "Q")), size, color, _num(node.obj))


def calculates(doc) -> bool:
    """Czy formularz ma pola wyliczane przez skrypt (program skryptów nie uruchamia)."""
    order = mupdf.pdf_dict_getp(mupdf.pdf_trailer(_pdf(doc)), "Root/AcroForm/CO")
    return bool(order is not None and mupdf.pdf_is_array(order) and mupdf.pdf_array_len(order))


def field_numbers(doc, pno: int) -> "set[int]":
    """Numery obiektów pól na stronie."""
    out = set()
    for ref in _annots(doc, pno):
        if _name(get(ref, "Subtype")) == "Widget":
            out.add(_num(ref))
    return out


def _form_default(doc):
    return mupdf.pdf_dict_getp(mupdf.pdf_trailer(_pdf(doc)), "Root/AcroForm/DA")


# ---- zmiany -----------------------------------------------------------------------------------

def apply(doc: fitz.Document, base: int, notes: Notes) -> int:
    """Nowa wersja strony z innymi adnotacjami; zwraca jej numer."""
    if fingerprint(doc, base) != notes.page:
        raise WrongPage("inne adnotacje")
    refs = _annots(doc, base)

    def change(pdf, obj) -> None:
        gone: "set[int]" = set()
        out: "list" = list(refs)
        added = []
        swapped: "dict[int, object]" = {}                   # numer dawnego miejsca pola → nowe
        direct: "dict[int, object]" = {}                    # … miejsca bez numeru: kolejność na liście → nowe
        for c in notes.changes:
            if c.action == "add":
                added.append(_made(doc, pdf, mupdf.pdf_new_dict(pdf, 8), c))
            elif not 0 <= c.index < len(refs):
                raise WrongPage("brak adnotacji")
            elif c.action == "delete":
                gone.add(c.index)
            elif c.action == "value":
                made = _valued(doc, pdf, refs[c.index], c)
                if 0 in made:
                    direct[c.index] = made.pop(0)
                swapped.update(made)
            else:
                copy = mupdf.pdf_copy_dict(mupdf.pdf_resolve_indirect(refs[c.index]))
                out[c.index] = _made(doc, pdf, copy, c)
        numbers = {_num(refs[i]) for i in gone if _num(refs[i])}
        arr = mupdf.pdf_new_array(pdf, len(out) + len(added))
        for i, ref in enumerate(out):
            if i in gone or any(_num(get(ref, k)) in numbers for k in ("IRT", "Parent")
                                if get(ref, k) is not None and _name(get(ref, "Subtype")) != "Widget"):
                continue                                    # z komentarzem znika jego okienko i odpowiedzi
            mupdf.pdf_array_push(arr, direct.get(i, swapped.get(_num(ref), ref)) if out[i] is refs[i] else ref)
        for ref in added:
            mupdf.pdf_array_push(arr, ref)
        mupdf.pdf_dict_puts(obj, "Annots", mupdf.pdf_add_object(pdf, arr))

    return append_page(doc, base, change)


def _put(pdf, obj, entries) -> None:
    for key, source in entries:
        if source == "null":
            mupdf.pdf_dict_dels(obj, key)
        else:
            mupdf.pdf_dict_puts(obj, key, _parse(source, pdf))


def _form(doc, pdf, look: Look):
    """Wygląd adnotacji jako formularz XObject."""
    ref = _add_stream(pdf, look.content)
    obj = mupdf.pdf_resolve_indirect(ref)
    nums = " ".join(f"{v:.4f}".rstrip("0").rstrip(".") for v in look.box)
    entries = [("Type", "/XObject"), ("Subtype", "/Form"), ("BBox", f"[{nums}]")]
    if look.matrix != (1.0, 0.0, 0.0, 1.0, 0.0, 0.0):
        entries.append(("Matrix", "[" + " ".join(f"{v:.6f}" for v in look.matrix) + "]"))
    _put(pdf, obj, entries)
    _add_resources(doc, pdf, obj, look.resources)
    return ref


def _made(doc, pdf, obj, c: Change):
    """Nowa albo skopiowana adnotacja z wpisami zmiany."""
    _put(pdf, obj, c.entries)
    for key in ("P", "Popup"):                              # należą do oryginału
        mupdf.pdf_dict_dels(obj, key)
    for look in c.looks[:1]:
        if look is not None:
            ap = mupdf.pdf_new_dict(pdf, 1)
            mupdf.pdf_dict_puts(ap, "N", _form(doc, pdf, look))
            mupdf.pdf_dict_puts(obj, "AP", ap)
            mupdf.pdf_dict_dels(obj, "AS")
    return mupdf.pdf_add_object(pdf, obj)


def _valued(doc, pdf, ref, c: Change) -> "dict[int, object]":
    """Kopia całego pola z nową wartością: {dawne miejsce: nowe}. Strony z tym samym polem i tą samą wartością dzielą kopię."""
    node = _terminal(ref)
    if node is None:
        raise WrongPage("brak pola")
    known = doc.__dict__.setdefault("_som_fields", {})
    key = (_num(node.obj), tuple(_num(k) for k in node.kids), c.value, c.looks)
    if key[0] and key in known:
        return {old: mupdf.pdf_new_indirect(pdf, new, 0) for old, new in known[key]}
    kind = _name(_inherited(node, "FT"))
    names = [_text(get(o, "T")) for o in node.chain]
    full = ".".join(n for n in reversed(names) if n)
    single = len(node.kids) == 1 and _num(node.kids[0]) == _num(node.obj)
    top = mupdf.pdf_copy_dict(mupdf.pdf_resolve_indirect(node.obj))
    for k in INHERITED:
        if get(top, k) is None and (v := _inherited(node, k)) is not None:
            mupdf.pdf_dict_puts(top, k, v)
    for k in ("Parent", "Kids", "P", "RV", "I"):
        mupdf.pdf_dict_dels(top, k)
    mupdf.pdf_dict_puts(top, "T", _parse(fitz.get_pdf_str(full), pdf))
    button = kind == "Btn"
    value = f"/{_escaped(c.value)}" if button else fitz.get_pdf_str(c.value.replace("\n", "\r"))
    if kind == "Ch" and "\n" in c.value:                    # kilka pozycji listy
        value = "[" + "".join(fitz.get_pdf_str(v) for v in c.value.split("\n")) + "]"
    _put(pdf, top, [("V", value)])
    top_ref = mupdf.pdf_add_object(pdf, top)
    made = []
    kids = mupdf.pdf_new_array(pdf, len(node.kids))
    for i, old in enumerate(node.kids):
        if single:
            obj, new = mupdf.pdf_resolve_indirect(top_ref), top_ref
        else:
            obj = mupdf.pdf_copy_dict(mupdf.pdf_resolve_indirect(old))
            mupdf.pdf_dict_puts(obj, "Parent", top_ref)
            mupdf.pdf_dict_dels(obj, "P")
            for k in ("V", "T", "RV"):
                mupdf.pdf_dict_dels(obj, k)
            new = None
        look = c.looks[i] if i < len(c.looks) else None
        if button:
            on = states(old)
            state = c.value if c.value in on else "Off"
            if not on and look is not None:                 # pole bez wyglądu: dostaje nasz
                ap, n = mupdf.pdf_new_dict(pdf, 1), mupdf.pdf_new_dict(pdf, 2)
                mupdf.pdf_dict_puts(n, "Yes", _form(doc, pdf, look))
                mupdf.pdf_dict_puts(n, "Off", _form(doc, pdf, look._replace(content=b"", resources=())))
                mupdf.pdf_dict_puts(ap, "N", n)
                mupdf.pdf_dict_puts(obj, "AP", ap)
                state = c.value if c.value == "Yes" else "Off"
            mupdf.pdf_dict_puts(obj, "AS", name_obj(pdf, state))
        elif look is not None:
            ap = mupdf.pdf_new_dict(pdf, 1)
            mupdf.pdf_dict_puts(ap, "N", _form(doc, pdf, look))
            mupdf.pdf_dict_puts(obj, "AP", ap)
        if new is None:
            new = mupdf.pdf_add_object(pdf, obj)
            mupdf.pdf_array_push(kids, new)
        made.append((_num(old), mupdf.pdf_to_num(new)))
    if not single:
        mupdf.pdf_dict_puts(mupdf.pdf_resolve_indirect(top_ref), "Kids", kids)
    if key[0]:
        known[key] = made
    return {old: mupdf.pdf_new_indirect(pdf, new, 0) for old, new in made}


def name_obj(pdf, name: str):
    """Nazwa PDF, także taka, która nie jest poprawnym UTF-8."""
    return _parse("/" + _escaped(name), pdf)


def put(pdf, d, name: str, value) -> None:
    """Wpis słownika o nazwie z pliku."""
    mupdf.pdf_dict_put(d, name_obj(pdf, name), value)


def _escaped(name: str) -> str:
    return "".join(ch if ch.isascii() and (ch.isalnum() or ch in "_-.+") else "".join(f"#{b:02X}" for b in ch.encode("utf-8", "surrogateescape"))
                   for ch in name)
