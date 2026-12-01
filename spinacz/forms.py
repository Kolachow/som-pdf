"""Pola formularzy w zapisywanym dokumencie. insert_pdf kopiowało je razem z całym drzewem pól (a z nim z treścią innych
stron) i opróżniało spis pól w źródle, więc strony wstawiamy bez pól, a pola dopisujemy tutaj."""
from __future__ import annotations

import re
from typing import Callable

import pymupdf as fitz
from pymupdf import mupdf

from .edit.annots import INHERITED, MAX_DEPTH, _chain, _dest_page, _escaped, _name, _num, _pdf, _text, put
from .edit.overlay import _parse
from .edit.resources import get, keys

# czynności, które nie wskazują stron ani innych obiektów pliku
_ACTIONS = ("JavaScript", "URI", "Named", "SubmitForm", "ResetForm", "Hide", "GoToR", "Launch", "ImportData", "SetOCGState")
_FIELDS_IN = {"SubmitForm": "Fields", "ResetForm": "Fields", "Hide": "T"}
_DA_FONT = re.compile(r"/([^\s/\[\]()<>{}%]+)(\s+[-+.\d]+\s+Tf)")
_HEX = re.compile(r"#([0-9A-Fa-f]{2})")
MAX_ACTIONS = 200                                           # czynności jednego pola


class _Level:
    """Poziom drzewa nazw: nazwa → niższy poziom albo None (pole)."""

    def __init__(self, ref=None) -> None:
        self.ref = ref
        self.kids: "dict[str, _Level | None]" = {}
        self.last: "dict[str, int]" = {}                    # numer dopisany ostatnio polu o tej nazwie
        self.given: "dict[tuple, str]" = {}                 # (egzemplarz pliku, czy gałąź, nazwa) → nazwa w wyniku
        self.fields: list = []

    def free(self, name: str, branch: bool, owner: tuple) -> str:
        """Nazwa wolna na tym poziomie (gałąź może już istnieć; pola jednego pliku mogą mieć tę samą nazwę, jak w źródle)."""
        made = self.given.get((owner, branch, name))
        if made is None:
            made = name
            while made in self.kids and not (branch and self.kids[made] is not None):
                n = self.last[name] = self.last.get(name, 1) + 1
                made = f"{name} [{n}]"
            self.given[owner, branch, name] = made
        return made


def _parts(chain: list) -> "list[str]":
    return [p for obj in reversed(chain) for p in _text(get(obj, "T")).split(".") if p]


def _set(obj, key: str, value) -> None:
    if value is None:
        mupdf.pdf_dict_dels(obj, key)
    else:
        mupdf.pdf_dict_puts(obj, key, value)


def _worth(obj):
    """Wartość pola do porównania (nieznana: numer obiektu)."""
    if obj is None or mupdf.pdf_is_null(obj):
        return None
    if mupdf.pdf_is_name(obj):
        return "/" + _name(obj)
    if mupdf.pdf_is_string(obj):
        return _text(obj)
    if mupdf.pdf_is_array(obj) and mupdf.pdf_array_len(obj) <= 1000:
        return tuple(_worth(mupdf.pdf_array_get(obj, i)) if not mupdf.pdf_is_array(mupdf.pdf_array_get(obj, i)) else i
                     for i in range(mupdf.pdf_array_len(obj)))
    return _num(obj)


def _form_of(doc):
    form = mupdf.pdf_dict_getp(mupdf.pdf_trailer(_pdf(doc)), "Root/AcroForm")
    return form if mupdf.pdf_is_dict(form) else None


class Forms:
    def __init__(self, out: fitz.Document) -> None:
        self.out = out
        self.pdf = _pdf(out)
        self.root = _Level()
        self.made: "dict[tuple, object]" = {}               # (plik, egzemplarz strony, pole źródła) → pole wyniku
        self.named: "dict[tuple, object]" = {}              # … i według nazwy (kolejność obliczeń)
        self.docs: "dict[tuple[int, int], fitz.Document]" = {}
        self.fonts: "dict[int, dict[str, str]]" = {}        # czcionki przemianowane, bo pliki nazwały tak samo różne
        self.resources = None
        self.default: "list[tuple[str, object]] | None" = None
        self.redraw = False
        self.jumps: "list[tuple[int, tuple[int, int], str]]" = []       # przyciski prowadzące do strony

    def copy(self, start: int, src_doc: fitz.Document, sid: int, pages: "list[tuple[int, int]]", graft,
             origin: "Callable[[int], int]", log: "Callable[[str], None]") -> None:
        """Pola stron (numer, który egzemplarz) wstawionych od numeru start. Wywołać, zanim zamknie się mapa przeszczepów."""
        src = _pdf(src_doc)
        for k, (pno, epoch) in enumerate(pages):
            annots = get(mupdf.pdf_lookup_page_obj(src, pno), "Annots")
            if annots is None or not mupdf.pdf_is_array(annots):
                continue
            for i in range(mupdf.pdf_array_len(annots)):
                ref = mupdf.pdf_array_get(annots, i)
                if not mupdf.pdf_is_dict(ref) or _name(get(ref, "Subtype")) != "Widget":
                    continue
                try:
                    self._widget(start + k, src_doc, sid, ref, graft, epoch, origin)
                except Exception as exc:                    # uszkodzone pole nie przerywa zapisu
                    log(f"field: {exc!r}")

    # ---- pole ---------------------------------------------------------------------------------

    def _widget(self, pno: int, doc, sid: int, ref, graft, epoch: int, origin) -> None:
        chain = _chain(ref)
        if next((_name(get(o, "FT")) for o in chain if get(o, "FT") is not None), "") == "Sig" and \
                any(get(o, "V") is not None for o in chain):
            self._stamp(pno, ref, graft)
            return
        at = next((i for i, obj in enumerate(chain) if _text(get(obj, "T"))), 0)
        top, up = chain[at], chain[at:]
        key = (sid, epoch, _num(top)) if _num(top) else None
        if (sid, epoch) not in self.docs:
            self.docs[sid, epoch] = doc
            self._source(doc, sid, graft)
        if at == 0 and key in self.made:                    # ten sam obiekt na kilku stronach
            new = made = self.made[key]
        elif at == 0:                                       # pole i jego miejsce to jeden obiekt
            new = made = self._field(doc, sid, up, graft, widget=True)
            self._place(made, _parts(up), (sid, epoch))
        else:
            made = self.made.get(key) if key else None
            if made is None:
                made = self._field(doc, sid, up, graft, widget=False)
                mupdf.pdf_dict_puts(made, "Kids", mupdf.pdf_new_array(self.pdf, 2))
                self._place(made, _parts(up), (sid, epoch))
            copy = mupdf.pdf_copy_dict(mupdf.pdf_resolve_indirect(ref))
            for k in ("Parent", "Kids", "P", "T"):
                mupdf.pdf_dict_dels(copy, k)
            self._clean(doc, sid, copy)
            new = mupdf.pdf_add_object(self.pdf, mupdf.pdf_graft_mapped_object(graft, copy))
            mupdf.pdf_dict_puts(new, "Parent", made)
            mupdf.pdf_array_push(mupdf.pdf_dict_gets(made, "Kids"), new)
        if key:
            self.made.setdefault(key, made)
        self.named.setdefault((sid, epoch, ".".join(_parts(up))), made)
        self._on_page(pno, new)
        self._jump(doc, sid, ref, new, origin)

    def _on_page(self, pno: int, new) -> None:
        mupdf.pdf_dict_puts(new, "P", mupdf.pdf_new_indirect(self.pdf, self.out.page_xref(pno), 0))
        page = mupdf.pdf_lookup_page_obj(self.pdf, pno)
        arr = get(page, "Annots")
        if arr is None or not mupdf.pdf_is_array(arr):
            mupdf.pdf_dict_puts(page, "Annots", mupdf.pdf_new_array(self.pdf, 4))
            arr = mupdf.pdf_dict_gets(page, "Annots")
        mupdf.pdf_array_push(arr, new)

    def _stamp(self, pno: int, ref, graft) -> None:
        """Złożony podpis byłby w nowym pliku nieważny: zostaje sam jego widoczny znak."""
        look = get(get(ref, "AP"), "N") if get(ref, "AP") is not None else None
        if look is None or not mupdf.pdf_is_stream(look):
            return
        copy = mupdf.pdf_new_dict(mupdf.pdf_get_bound_document(look), 6)
        mupdf.pdf_dict_puts(copy, "Type", mupdf.pdf_new_name("Annot"))
        mupdf.pdf_dict_puts(copy, "Subtype", mupdf.pdf_new_name("Stamp"))
        for k in ("Rect", "F", "OC"):
            if get(ref, k) is not None:
                mupdf.pdf_dict_puts(copy, k, get(ref, k))
        ap = mupdf.pdf_new_dict(mupdf.pdf_get_bound_document(look), 1)
        mupdf.pdf_dict_puts(ap, "N", look)
        mupdf.pdf_dict_puts(copy, "AP", ap)
        self._on_page(pno, mupdf.pdf_add_object(self.pdf, mupdf.pdf_graft_mapped_object(graft, copy)))

    def _field(self, doc, sid: int, chain: list, graft, widget: bool):
        copy = mupdf.pdf_copy_dict(mupdf.pdf_resolve_indirect(chain[0]))
        for k in INHERITED:
            if get(copy, k) is None:
                _set(copy, k, next((v for v in (get(o, k) for o in chain[1:]) if v is not None), None))
        for k in ("Parent", "Kids", "P") if widget else ("Parent", "Kids", "P", "Rect", "AP", "AS", "Subtype", "Type"):
            mupdf.pdf_dict_dels(copy, k)
        kind, form = _name(get(copy, "FT")), _form_of(doc)
        if kind == "Sig":                                   # zasady podpisu odnoszą się do pliku źródłowego
            for k in ("Lock", "SV"):
                mupdf.pdf_dict_dels(copy, k)
        for k in ("DA", "Q") if kind in ("Tx", "Ch") and form is not None else ():
            if get(copy, k) is None:
                _set(copy, k, get(form, k))
        self._clean(doc, sid, copy)
        return mupdf.pdf_add_object(self.pdf, mupdf.pdf_graft_mapped_object(graft, copy))

    def _clean(self, doc, sid: int, copy) -> None:
        """Czynności bez odwołań do stron i pól źródła; nazwy czcionek według wyniku."""
        if get(copy, "A") is not None:
            _set(copy, "A", self._action(doc, get(copy, "A")))
        extra = get(copy, "AA")
        if extra is not None:
            new = mupdf.pdf_new_dict(_pdf(doc), 4)
            for k in keys(extra):
                if k.isascii():
                    _set(new, k, self._action(doc, get(extra, k)))
            _set(copy, "AA", new if keys(new) else None)
        renamed, da = self.fonts.get(sid), get(copy, "DA")
        if renamed and da is not None and mupdf.pdf_is_string(da):
            def font(m) -> str:
                name = _HEX.sub(lambda h: bytes.fromhex(h[1]).decode("utf-8", "surrogateescape"), m[1])
                name = name.encode("utf-8", "surrogateescape").decode("utf-8", "surrogateescape")
                return "/" + _escaped(renamed[name]) + m[2] if name in renamed else m[0]

            text = _DA_FONT.sub(font, mupdf.pdf_to_str_buf(da)).encode("utf-8", "surrogateescape")
            mupdf.pdf_dict_puts(copy, "DA", _parse(f"<{text.hex()}>", _pdf(doc)))

    def _action(self, doc, action, path: "tuple[int, ...]" = (), left: "list[int] | None" = None):
        """Kopia czynności bez odwołań w głąb źródła (None: nie da się jej przenieść)."""
        left = [MAX_ACTIONS] if left is None else left
        if action is None or len(path) > 16 or _num(action) and _num(action) in path or not left[0] or \
                not mupdf.pdf_is_dict(action) or _name(get(action, "S")) not in _ACTIONS:
            return None
        left[0] -= 1
        copy = mupdf.pdf_copy_dict(mupdf.pdf_resolve_indirect(action))
        key = _FIELDS_IN.get(_name(get(action, "S")))
        if key and get(copy, key) is not None:
            _set(copy, key, self._field_names(doc, get(copy, key)))
        follow = get(copy, "Next")
        if follow is not None:
            parts = [follow] if mupdf.pdf_is_dict(follow) else \
                [mupdf.pdf_array_get(follow, i) for i in range(min(50, mupdf.pdf_array_len(follow)))]
            parts = [p for p in (self._action(doc, p, (*path, _num(action)), left) for p in parts) if p is not None]
            arr = mupdf.pdf_new_array(_pdf(doc), len(parts))
            for p in parts:
                mupdf.pdf_array_push(arr, p)
            _set(copy, "Next", arr if parts else None)
        return copy

    def _field_names(self, doc, obj):
        """Pola wskazane przez czynność – po nazwach zamiast odwołań."""
        def named(v):
            return mupdf.pdf_new_text_string(".".join(_parts(_chain(v)))) if mupdf.pdf_is_dict(v) else v

        if not mupdf.pdf_is_array(obj):
            return named(obj)
        arr = mupdf.pdf_new_array(_pdf(doc), mupdf.pdf_array_len(obj))
        for i in range(mupdf.pdf_array_len(obj)):
            mupdf.pdf_array_push(arr, named(mupdf.pdf_array_get(obj, i)))
        return arr

    def _jump(self, doc, sid: int, ref, new, origin) -> None:
        """Przycisk prowadzący do strony tego samego pliku: cel znany po ułożeniu całego dokumentu."""
        action = get(ref, "A")
        dest = get(action, "D") if action is not None and _name(get(action, "S")) == "GoTo" else None
        page = _dest_page(doc, dest) if dest is not None else -1
        if page < 0:
            return
        view = []
        for i in range(1, min(6, mupdf.pdf_array_len(dest))) if mupdf.pdf_is_array(dest) else ():
            v = mupdf.pdf_array_get(dest, i)
            view.append("/" + mupdf.pdf_to_name(v) if mupdf.pdf_is_name(v) else
                        f"{mupdf.pdf_to_real(v):.2f}" if mupdf.pdf_is_number(v) else "null")
        good = view and view[0] in ("/XYZ", "/Fit", "/FitH", "/FitV", "/FitR", "/FitB", "/FitBH", "/FitBV")
        self.jumps.append((_num(new), (sid, origin(page)), " ".join(view) if good else "/Fit"))

    def _place(self, made, parts: "list[str]", owner: tuple) -> None:
        """Pole w drzewie nazw wyniku; nazwa zajęta przez pole innego pliku albo egzemplarza dostaje numer."""
        level = self.root
        for part in parts[:-1][:MAX_DEPTH]:
            name = level.free(part, True, owner)
            if name not in level.kids:
                obj = mupdf.pdf_new_dict(self.pdf, 3)
                mupdf.pdf_dict_puts(obj, "T", mupdf.pdf_new_text_string(name))
                mupdf.pdf_dict_puts(obj, "Kids", mupdf.pdf_new_array(self.pdf, 4))
                ref = mupdf.pdf_add_object(self.pdf, obj)
                self._hang(level, ref)
                level.kids[name] = _Level(ref)
            level = level.kids[name]
        same = (owner, _worth(get(made, "FT")), _worth(get(made, "V"))) if parts else (owner, _num(made))
        name = level.free(parts[-1] if parts else "Field", False, same)
        mupdf.pdf_dict_puts(made, "T", mupdf.pdf_new_text_string(name))
        level.kids[name] = None
        self._hang(level, made)

    @staticmethod
    def _hang(level: _Level, ref) -> None:
        if level.ref is None:
            level.fields.append(ref)
        else:
            mupdf.pdf_dict_puts(ref, "Parent", level.ref)
            mupdf.pdf_array_push(mupdf.pdf_dict_gets(level.ref, "Kids"), ref)

    # ---- formularz ----------------------------------------------------------------------------

    def _source(self, doc, sid: int, graft) -> None:
        """Czcionki i ustawienia formularza pliku (za pierwszym razem)."""
        form = _form_of(doc)
        if form is None or sid in self.fonts:
            return
        self.fonts[sid] = {}
        self.redraw = self.redraw or bool(mupdf.pdf_to_bool(mupdf.pdf_dict_gets(form, "NeedAppearances")))
        if self.default is None:
            self.default = [(k, mupdf.pdf_graft_mapped_object(graft, get(form, k))) for k in ("DA", "Q") if get(form, k) is not None]
        res = get(form, "DR")
        if res is None or not mupdf.pdf_is_dict(res):
            return
        new = mupdf.pdf_graft_mapped_object(graft, mupdf.pdf_resolve_indirect(res))
        if self.resources is None:
            self.resources = mupdf.pdf_new_dict(self.pdf, 4)
        for category in keys(new):
            theirs, ours = get(new, category), get(self.resources, category)
            if not mupdf.pdf_is_dict(theirs):
                if ours is None:
                    put(self.pdf, self.resources, category, theirs)
                continue
            if ours is None:
                put(self.pdf, self.resources, category, mupdf.pdf_copy_dict(mupdf.pdf_resolve_indirect(theirs)))
                continue
            for name in keys(theirs):
                value, old = get(theirs, name), get(ours, name)
                made, n = name, 1
                while old is not None and category == "Font" and not _same_font(old, value):
                    n += 1
                    made = f"{name}_{n}"
                    old = get(ours, made)
                if old is None:
                    put(self.pdf, ours, made, value)
                if made != name:
                    self.fonts[sid][name] = made

    def write(self, first_pos: "dict[tuple[int, int], int]") -> None:
        """Spis pól dokumentu i cele przycisków."""
        if not self.root.fields:
            return
        form = mupdf.pdf_new_dict(self.pdf, 6)
        fields = mupdf.pdf_new_array(self.pdf, len(self.root.fields))
        for ref in self.root.fields:
            mupdf.pdf_array_push(fields, ref)
        mupdf.pdf_dict_puts(form, "Fields", fields)
        for k, v in self.default or ():
            mupdf.pdf_dict_puts(form, k, v)
        if self.resources is not None:
            mupdf.pdf_dict_puts(form, "DR", self.resources)
        if self.redraw:
            mupdf.pdf_dict_puts(form, "NeedAppearances", mupdf.pdf_new_bool(1))
        order, seen = mupdf.pdf_new_array(self.pdf, 4), set()
        for (sid, epoch), doc in self.docs.items():         # kolejność obliczeń
            form_of = _form_of(doc)
            theirs = get(form_of, "CO") if form_of is not None else None
            for i in range(mupdf.pdf_array_len(theirs)) if theirs is not None and mupdf.pdf_is_array(theirs) else ():
                made = self.named.get((sid, epoch, ".".join(_parts(_chain(mupdf.pdf_array_get(theirs, i))))))
                if made is not None and _num(made) not in seen:
                    seen.add(_num(made))
                    mupdf.pdf_array_push(order, made)
        if seen:
            mupdf.pdf_dict_puts(form, "CO", order)
        root = mupdf.pdf_dict_gets(mupdf.pdf_trailer(self.pdf), "Root")
        mupdf.pdf_dict_puts(root, "AcroForm", mupdf.pdf_add_object(self.pdf, form))
        for num, target, view in self.jumps:
            at = first_pos.get(target)
            if at is not None:
                self.out.xref_set_key(num, "A", f"<</S/GoTo/D[{self.out.page_xref(at)} 0 R {view}]>>")


def _same_font(a, b) -> bool:
    """Czy czcionki formularzy dwóch plików to ta sama (po skopiowaniu mają różne numery)."""
    if _num(a) and _num(a) == _num(b):
        return True
    for k in ("Subtype", "BaseFont", "Encoding", "FontDescriptor", "DescendantFonts", "ToUnicode"):
        x, y = get(a, k), get(b, k)
        if (x is None) != (y is None):
            return False
        if x is not None and mupdf.pdf_objcmp_resolve(x, y):
            return False
    return True


def drop_stray_pages(out: fitz.Document) -> None:
    """Adnotacje potrafią wskazywać strony, których w nowym dokumencie nie ma – ich treść nie może zostać w pliku."""
    own = {out.page_xref(i) for i in range(out.page_count)}
    for num in list(own):
        kind, value = out.xref_get_key(num, "Parent")
        if kind == "xref":
            own.add(int(value.split()[0]))
    own.add(out.pdf_catalog())
    kind, value = out.xref_get_key(out.pdf_catalog(), "Pages")
    if kind == "xref":
        own.add(int(value.split()[0]))
    pdf = _pdf(out)
    for num in range(1, out.xref_length()):
        if num in own:
            continue
        obj = mupdf.pdf_load_object(pdf, num)
        if mupdf.pdf_is_dict(obj) and _name(get(obj, "Type")) in ("Page", "Pages", "Catalog"):
            out.update_object(num, "<<>>")
