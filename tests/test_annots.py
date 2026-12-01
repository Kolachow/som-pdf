"""Odnośniki, komentarze i pola formularza: odczyt, zmiany w nowej wersji strony (oryginał bez zmian), zapis."""
from __future__ import annotations

import os
import pickle
import time
from dataclasses import replace

import pymupdf as fitz
import pytest

from spinacz import pdfcore
from spinacz.edit import annots as A
from spinacz.edit import overlay as ov
from spinacz.editor import notes as nt
from spinacz.pdfcore import PageItem, add_version, build_document, open_source

os.environ.setdefault("QT_QPA_FONTDIR", os.path.join(os.environ.get("SystemRoot", ""), "Fonts"))


@pytest.fixture(scope="module")
def app():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def obj(doc, source: str) -> int:
    x = doc.get_new_xref()
    doc.update_object(x, source)
    return x


def form(doc, ops: bytes, box="[0 0 20 20]") -> int:
    x = doc.get_new_xref()
    doc.update_object(x, f"<</Type/XObject/Subtype/Form/BBox{box}/Resources<<>>>>")
    doc.update_stream(x, ops, new=True)
    return x


def make(path, rotate=0, crop=None, **save):
    """Dwie strony: 1. – odnośniki, komentarze i pola, 2. – drugie miejsce pola „nazwa”."""
    d = fitz.open()
    for i in range(2):
        d.new_page(width=400, height=500)
    p, q = d[0], d[1]
    p.insert_text((20, 40), "Pierwszy wiersz tekstu", fontsize=14)
    p.insert_text((20, 64), "Drugi wiersz", fontsize=14)
    helv = obj(d, "<</Type/Font/Subtype/Type1/BaseFont/Helvetica/Encoding/WinAnsiEncoding>>")
    px, qx = p.xref, q.xref
    on, off = form(d, b"q 1 0 0 rg 2 2 16 16 re f Q"), form(d, b"")
    ap = f"/AP<</N<</%s {on} 0 R/Off {off} 0 R>>>>"
    out, fields = [], []

    def add(source: str, field=False) -> int:
        x = obj(d, source)
        out.append(x)
        if field:
            fields.append(x)
        return x
    add("<</Type/Annot/Subtype/Link/Rect[20 420 120 440]/Border[0 0 0]/A<</S/URI/URI(https://example.com/a)>>>>")      # 0
    add(f"<</Type/Annot/Subtype/Link/Rect[20 395 120 415]/Border[0 0 0]/Dest[{qx} 0 R/Fit]>>")                          # 1
    add("<</Type/Annot/Subtype/Link/Rect[20 370 120 390]/A<</S/Launch/F(zly.exe)>>>>")                                  # 2
    note = add("<</Type/Annot/Subtype/Text/Rect[300 400 320 420]/Contents(Uwaga)/T(Anna)/M(D:20260102030405+01'00')/C[1 1 0]/F 28>>")  # 3
    popup = add("<</Type/Annot/Subtype/Popup/Rect[330 300 390 400]/Parent %d 0 R>>" % note)                             # 4
    d.xref_set_key(note, "Popup", f"{popup} 0 R")
    add(f"<</Type/Annot/Subtype/Text/Rect[300 400 320 420]/Contents(Odpowiedz)/IRT {note} 0 R/F 28>>")                  # 5
    add("<</Type/Annot/Subtype/Highlight/Rect[20 450 100 470]/QuadPoints[20 470 100 470 20 450 100 450]/C[0 1 0]/F 4>>")  # 6
    add("<</Type/Annot/Subtype/Square/Rect[200 400 250 450]/C[1 0 0]/F 4>>")                                            # 7
    add(f"<</Type/Annot/Subtype/Widget/FT/Tx/T(wpis)/V(Stary)/DA(/Helv 0 Tf 0 0 1 rg)/Rect[20 300 220 320]/F 4"
        f"/MK<</BG[.9 .9 .9]/BC[0 0 0]>>/P {px} 0 R>>", True)                                                           # 8
    parent = obj(d, "<</FT/Tx/T(nazwa)/V(Razem)/DA(/Helv 10 Tf 0 g)>>")                                                 # wspólne pole
    up = obj(d, f"<</T(osoba)/Kids[{parent} 0 R]>>")
    d.xref_set_key(parent, "Parent", f"{up} 0 R")
    fields.append(up)
    k1 = add(f"<</Type/Annot/Subtype/Widget/Parent {parent} 0 R/Rect[20 270 220 290]/F 4/P {px} 0 R>>")                  # 9
    k2 = obj(d, f"<</Type/Annot/Subtype/Widget/Parent {parent} 0 R/Rect[20 270 220 290]/F 4/P {qx} 0 R>>")
    d.xref_set_key(parent, "Kids", f"[{k1} 0 R {k2} 0 R]")
    d.xref_set_key(qx, "Annots", f"[{k2} 0 R]")
    add(f"<</Type/Annot/Subtype/Widget/FT/Btn/T(zgoda)/V/Off/AS/Off/Rect[20 240 40 260]/F 4{ap % 'Tak'}>>", True)        # 10
    radio = obj(d, "<</FT/Btn/Ff 49152/T(plec)/V/K>>")
    fields.append(radio)
    r1 = add(f"<</Type/Annot/Subtype/Widget/Parent {radio} 0 R/AS/K/Rect[60 240 80 260]/F 4{ap % 'K'}>>")                # 11
    r2 = add(f"<</Type/Annot/Subtype/Widget/Parent {radio} 0 R/AS/Off/Rect[90 240 110 260]/F 4{ap % 'M'}>>")             # 12
    d.xref_set_key(radio, "Kids", f"[{r1} 0 R {r2} 0 R]")
    add("<</Type/Annot/Subtype/Widget/FT/Ch/Ff 131072/T(kraj)/V(PL)/Opt[[(PL)(Polska)][(CZ)(Czechy)]]/DA(/Helv 10 Tf 0 g)"
        "/Rect[20 210 120 230]/F 4>>", True)                                                                             # 13
    add("<</Type/Annot/Subtype/Widget/FT/Ch/Ff 2097152/T(lista)/V[(a)]/I[0]/Opt[(a)(b)(c)]/DA(/Helv 10 Tf 0 g)"
        "/Rect[140 190 220 230]/F 4>>", True)                                                                            # 14
    add("<</Type/Annot/Subtype/Widget/FT/Tx/Ff 1/T(stale)/V(X)/Rect[20 160 120 180]/F 4>>", True)                        # 15
    add("<</Type/Annot/Subtype/Widget/FT/Sig/T(podpis)/Rect[140 160 220 180]/F 4>>", True)                               # 16
    add("<</Type/Annot/Subtype/Widget/FT/Tx/Ff 4096/T(opis)/DA(/Helv 10 Tf 0 g)/Rect[20 100 220 150]/F 4>>", True)        # 17
    add("<</Type/Annot/Subtype/Widget/FT/Tx/Ff 16777216/MaxLen 5/T(kod)/DA(/Helv 10 Tf 0 g)/Rect[240 100 340 120]/F 4"
        "/MK<</R 90>>>>", True)                                                                                          # 18
    add("<</Type/Annot/Subtype/Widget/FT/Btn/T(golas)/Rect[240 240 260 260]/F 4>>", True)                                # 19 bez wyglądu
    d.xref_set_key(px, "Annots", "[" + " ".join(f"{x} 0 R" for x in out) + "]")
    acro = obj(d, f"<</Fields[{' '.join(f'{x} 0 R' for x in fields)}]/DA(/Helv 12 Tf 0 g)/DR<</Font<</Helv {helv} 0 R>>>>>>")
    d.xref_set_key(d.pdf_catalog(), "AcroForm", f"{acro} 0 R")
    for pg in (p, q):
        if crop:
            pg.set_cropbox(fitz.Rect(crop))
        pg.set_rotation(rotate)
    d.save(str(path), **save)
    d.close()
    return str(path)


@pytest.fixture
def src(tmp_path):
    s = open_source(make(tmp_path / "a.pdf"), 0)
    yield s
    s.close()


def items(src, page=0):
    return {i.index: i for i in A.read(src.doc, page)}


def notes(src, page=0):
    m = ov.page_matrix(src.doc, page)
    return {i.index: nt.from_item(i, m) for i in A.read(src.doc, page)}


def version(src, *changed, page=0):
    m = ov.page_matrix(src.doc, page)
    base = A.read(src.doc, page)
    return add_version(src, ov.Version(page, None, None, A.Notes(A.fingerprint(src.doc, page), nt.changes(base, tuple(changed), m))))


def built(src, *pages):
    """Zapisany i ponownie otwarty dokument z podanych stron."""
    doc = build_document([PageItem(k + 1, src.sid, p) for k, p in enumerate(pages)], {src.sid: src})
    out = fitz.open(stream=doc.tobytes())
    doc.close()
    return out


def values(page):
    return {w.field_name: w.field_value for w in page.widgets()}


def red(page, rect):
    pix = page.get_pixmap(clip=fitz.Rect(rect))
    return sum(1 for y in range(pix.height) for x in range(pix.width) if pix.pixel(x, y)[:3] == (255, 0, 0))


# ---------------------------------------------------------------------- odczyt

def test_read(src):
    got = items(src)
    kinds = {i: (x.kind, x.field.type if x.field else x.subtype) for i, x in got.items()}
    assert kinds == {0: ("link", "Link"), 1: ("link", "Link"), 2: ("link", "Link"), 3: ("note", "Text"), 6: ("mark", "Highlight"),
                     7: ("other", "Square"), 8: ("field", "text"), 9: ("field", "text"), 10: ("field", "check"), 11: ("field", "radio"),
                     12: ("field", "radio"), 13: ("field", "choice"), 14: ("field", "choice"), 15: ("field", "text"), 16: ("field", "sign"),
                     17: ("field", "text"), 18: ("field", "text"), 19: ("field", "check")}
    assert [got[i].target for i in range(3)] == ["uri:https://example.com/a", "page:1", "other:Launch"]
    assert (got[3].text, got[3].author, got[3].color) == ("Uwaga", "Anna", "#FFFF00")
    assert got[6].quads == ((20, 470, 100, 470, 20, 450, 100, 450),)
    f = got[8].field
    assert (f.name, f.value, f.size, f.color, f.widgets[0].border) == ("wpis", "Stary", 0, "#0000FF", "#000000")
    assert f.widgets[0].back in ("#E5E5E5", "#E6E6E6")
    f = got[9].field
    assert (f.name, f.value, len(f.widgets), f.this, f.size) == ("osoba.nazwa", "Razem", 2, 0, 10)
    assert got[11].field.value == got[12].field.value == "K" and got[11].field.key == got[12].field.key
    assert [w.on for w in got[11].field.widgets] == ["K", "M"]
    assert got[13].field.options == (("PL", "Polska"), ("CZ", "Czechy")) and got[14].field.value == "a"
    assert [got[i].field.fillable for i in (8, 10, 15, 16)] == [True, True, False, False]
    assert got[18].field.widgets[0].rotate == 90 and got[18].field.max_len == 5


def test_read_survives_damage(tmp_path):
    d = fitz.open()
    p = d.new_page()
    loop = d.get_new_xref()
    d.update_object(loop, f"<</Type/Annot/Subtype/Widget/FT/Tx/T(a)/Parent {loop} 0 R/Rect[0 0 9 9]>>")
    bad = [obj(d, s) for s in ("[1 2]", "<<>>", "<</Subtype/Link/Rect(x)/A 5>>", "<</Subtype/Widget/FT/Tx/Parent 999 0 R/Rect[1 2]>>",
                               "<</Subtype/Highlight/QuadPoints[1 2 3]/Rect[0 0 1 1]/C[(a)]>>",
                               "<</Subtype/Widget/FT/Ch/T(b)/Opt[1 [(x)] null]/V[1 (z)]/Rect[0 0 5 5]>>",
                               "<</Subtype/Text/Contents 7/T<</a 1>>/Rect[5 5 1 1]>>")]
    d.xref_set_key(p.xref, "Annots", "[" + " ".join(f"{x} 0 R" for x in [loop, *bad]) + " null 12]")
    got = A.read(d, 0)
    assert {i.subtype for i in got} >= {"Link", "Text"}
    A.fingerprint(d, 0)
    m = ov.page_matrix(d, 0)
    for i in got:
        nt.from_item(i, m)
    d.close()


# ---------------------------------------------------------------------- zmiany

def test_original_untouched(src, app):
    before = {x: src.doc.xref_object(x) for x in range(1, src.doc.xref_length())}
    n = notes(src)
    version(src, replace(n[0], target="uri:https://example.org/"), replace(n[3], text="Inny"), replace(n[8], value="Nowy"),
            replace(n[6], removed=True), replace(n[11], value="M"))
    for x, s in before.items():
        if "/Type/Pages" not in s.replace(" ", ""):
            assert src.doc.xref_object(x) == s


def test_links(src, app):
    n = notes(src)
    new = nt.Note(A.LINK, 200, 300, 60, 20, subtype="Link", target=f"to:{src.sid}:1")
    web = nt.Note(A.LINK, 200, 330, 60, 20, subtype="Link", target=nt.web_target("example.org/ż?a=1"))
    moved = replace(n[0].moved(10, 5), target=nt.mail_target("ktos@example.com"))
    page = version(src, moved, replace(n[2], removed=True), new, web)
    got = [i for i in items(src, page).values() if i.kind == A.LINK]
    assert [i.target for i in got] == ["uri:mailto:ktos@example.com", "page:1", f"to:{src.sid}:1", "uri:https://example.org/%C5%BC?a=1"]
    assert got[0].rect == (30, 415, 130, 435)
    out = built(src, page, 1)
    links = out[0].get_links()
    assert sorted((x["kind"], x.get("uri", ""), x.get("page", -1)) for x in links) == \
        [(1, "", 1), (1, "", 1), (2, "https://example.org/%C5%BC?a=1", -1), (2, "mailto:ktos@example.com", -1)]
    assert not any("SoMTo" in out.xref_object(x) for x in range(1, out.xref_length()))
    out = built(src, 1, page)                                           # inna kolejność
    assert {x["page"] for x in out[1].get_links() if x["kind"] == 1} == {0}
    out = built(src, page)                                              # strony celu nie ma
    assert [x for x in out[0].get_links() if x["kind"] == 1] == []


def test_link_to_other_file(src, tmp_path, app):
    d = fitz.open()
    for _ in range(3):
        d.new_page(width=200, height=100)
    d.save(tmp_path / "b.pdf")
    d.close()
    other = open_source(str(tmp_path / "b.pdf"), 1)
    page = version(src, nt.Note(A.LINK, 10, 10, 60, 20, subtype="Link", target=f"to:{other.sid}:2"))
    doc = build_document([PageItem(1, src.sid, page), PageItem(2, other.sid, 0), PageItem(3, other.sid, 2)], {src.sid: src, other.sid: other})
    out = fitz.open(stream=doc.tobytes())
    (x,) = [x for x in out[0].get_links() if x["kind"] == 1]
    assert x["page"] == 2 and near(x["from"], (10, 10, 70, 30))
    other.close()


def near(a, b, tol=1.0):
    return all(abs(x - y) <= tol for x, y in zip(a, b))


def test_comment_delete_takes_popup_and_replies(src, app):
    n = notes(src)
    page = version(src, replace(n[3], removed=True))
    names = [src.doc.xref_get_key(x, "Subtype")[1] for x in range(1, 1)] or [i.subtype for i in A.read(src.doc, page)]
    assert "Text" not in names and "Highlight" in names
    assert len(A._annots(src.doc, page)) == len(A._annots(src.doc, 0)) - 3
    out = built(src, page)
    assert [x.type[1] for x in out[0].annots()] == ["Highlight", "Square"]


def test_comments(src, app):
    n = notes(src)
    words = nt.PageText(src.doc[0])
    end = next(i for i, c in enumerate(words.chars) if i and c.line == 2)
    a, b = words.at(21, 36), words.at(150, 60)              # pod tekstem wiersza drugiego, na prawo od niego
    assert (a, b) == (0, end)
    new = replace(nt.mark(nt.HIGHLIGHT, words.quads(a, b), "#FF0000", "Ola"), text="Ważne\nbardzo")
    page = version(src, replace(n[3], text="Zmienione", color="#00FF00"), replace(n[6], color="#FF0000"), new,
                   nt.sticky(350, 450, "#FF0000", "Ola"))
    got = {(i.subtype, i.color): i for i in A.read(src.doc, page) if i.kind in (A.MARK, A.NOTE)}
    assert got[("Text", "#00FF00")].text == "Zmienione" and got[("Text", "#00FF00")].author == "Anna"
    marks = [i for i in A.read(src.doc, page) if i.kind == A.MARK]
    assert [len(i.quads) for i in marks] == [1, 2] and marks[1].text == "Ważne\nbardzo" and marks[1].author == "Ola"
    assert nt.date_text(marks[1].date)
    assert red(src.doc[page], (20, 30, 60, 50)) > 100                   # tło zakreślenia
    assert red(src.doc[page], (350, 450, 370, 470)) > 50                # znaczek notatki
    out = built(src, page)
    kinds = [x.type[1] for x in out[0].annots()]
    assert kinds == ["Text", "Highlight", "Square", "Highlight", "Text"]
    assert [x.info["content"] for x in out[0].annots()][3].replace("\r", "\n") == "Ważne\nbardzo"
    assert red(out[0], (20, 30, 60, 50)) > 100


@pytest.mark.parametrize("style", [nt.UNDERLINE, nt.STRIKE])
def test_lines_under_text(src, app, style):
    words = nt.PageText(src.doc[0])
    i = words.at(60, 36)
    page = version(src, nt.mark(style, words.quads(*words.word(i)), "#FF0000"))
    assert items(src, page)[max(items(src, page))].subtype == style
    pix = src.doc[page].get_pixmap(clip=fitz.Rect(15, 25, 120, 48), dpi=216)
    assert sum(1 for y in range(pix.height) for x in range(pix.width) if pix.pixel(x, y)[0] > 200 > 90 > pix.pixel(x, y)[1]) > 60


def test_text_fields(src, app):
    n = notes(src)
    page = version(src, replace(n[8], value="Zażółć gęślą"), replace(n[17], value="Jeden\nDwa"), replace(n[18], value="AB12"))
    assert "Zażółć gęślą" in src.doc[page].get_text()
    out = built(src, page)
    got = values(out[0])
    assert got["wpis"] == "Zażółć gęślą" and got["opis"].replace("\r", "\n") == "Jeden\nDwa" and got["kod"] == "AB12"
    assert "Zażółć gęślą" in out[0].get_text() and "Stary" not in out[0].get_text()
    assert items(src, page)[17].field.value == "Jeden\nDwa"
    w = next(w for w in out[0].widgets() if w.field_name == "wpis")
    pix = out[0].get_pixmap(clip=w.rect)
    colors = {pix.pixel(x, y)[:3] for y in range(pix.height) for x in range(pix.width)}
    assert any(c[2] > 150 and c[0] < 80 for c in colors)                # niebieskie pismo z /DA
    assert any(len(set(c)) == 1 and 226 <= c[0] <= 231 for c in colors)  # tło pola


def test_shared_field(src, app):
    """Pole na dwóch stronach: obie wersje dzielą tę samą kopię pola."""
    a = version(src, replace(notes(src)[9], value="Nowe"))
    b = version(src, replace(notes(src, 1)[0], value="Nowe"), page=1)
    out = built(src, a, b)
    assert [values(out[k])["osoba.nazwa"] for k in (0, 1)] == ["Nowe", "Nowe"]
    assert "Nowe" in out[0].get_text() and "Nowe" in out[1].get_text()
    assert items(src, a)[9].field.key == items(src, b)[0].field.key != items(src)[9].field.key
    again = version(src, replace(notes(src, a)[9], value="Trzecie"), page=a)
    assert values(built(src, again)[0])["osoba.nazwa"] == "Trzecie"


def test_buttons(src, app):
    n = notes(src)
    page = version(src, replace(n[10], value="Tak"), replace(n[11], value="M"), replace(n[12], value="M"), replace(n[19], value="Yes"))
    got = items(src, page)
    assert [got[i].field.value for i in (10, 11, 12, 19)] == ["Tak", "M", "M", "Yes"]
    assert red(src.doc[page], (20, 240, 40, 260)) > 100 and red(src.doc[page], (60, 240, 80, 260)) == 0 < red(src.doc[page], (90, 240, 110, 260))
    out = built(src, page)
    assert red(out[0], (20, 240, 40, 260)) > 100 and red(out[0], (60, 240, 80, 260)) == 0 < red(out[0], (90, 240, 110, 260))
    states = {(round(w.rect.x0), w.field_name): w.field_value for w in out[0].widgets() if w.field_name in ("zgoda", "plec", "golas")}
    assert states[(20, "zgoda")] == "Tak" and states[(90, "plec")] == "M" and states[(60, "plec")] in ("Off", False, "M")
    back = version(src, replace(notes(src, page)[10], value="Off"), page=page)
    assert red(src.doc[back], (20, 240, 40, 260)) == 0


def test_choices(src, app):
    n = notes(src)
    page = version(src, replace(n[13], value="CZ"), replace(n[14], value="b\nc"))
    assert "Czechy" in src.doc[page].get_text()
    out = built(src, page)
    got = values(out[0])
    assert got["kraj"] == "CZ"
    x = next(w.xref for w in out[0].widgets() if w.field_name == "lista")
    assert out.xref_get_key(x, "V")[1].replace(" ", "") == "[(b)(c)]" and out.xref_get_key(x, "I")[0] == "null"
    assert items(src, page)[14].field.value == "b\nc"


@pytest.mark.parametrize("rotate,crop", [(0, None), (90, None), (180, None), (270, None), (90, (20, 10, 380, 480)), (0, (20, 10, 380, 480))])
def test_places_on_rotated_and_cropped_pages(tmp_path, app, rotate, crop):
    src = open_source(make(tmp_path / "a.pdf", rotate, crop), 0)
    try:
        n = notes(src)
        page = src.doc[0]
        wanted = {w.field_name: w.rect * page.rotation_matrix for w in page.widgets()}
        got = {x.field.name: x for x in n.values() if x.field is not None and x.field.name in ("wpis", "kraj")}
        for name, x in got.items():
            assert near((x.x, x.y, x.x + x.w, x.y + x.h), tuple(wanted[name].normalize()))
        link = nt.Note(A.LINK, 30, 40, 50, 12, subtype="Link", target="uri:https://example.com/x")
        words = nt.PageText(page)
        tr = fitz.Point(40, 36) * fitz.Matrix(1, 1) if not crop else fitz.Point(40 - crop[0], 36 - crop[1])
        tr = tr * page.rotation_matrix
        quads = words.quads(*words.word(words.at(tr.x, tr.y)))
        pno = version(src, link, nt.mark(nt.HIGHLIGHT, quads, "#FF0000"), nt.sticky(100, 100, "#FF0000"))
        back = [x for x in notes(src, pno).values()]
        made = next(x for x in back if x.target == "uri:https://example.com/x")
        assert near((made.x, made.y, made.w, made.h), (30, 40, 50, 12))
        x, y, w, h = nt._box([p for q in quads for p in q])
        assert red(src.doc[pno], (x, y, x + w, y + h)) > 50
        assert red(src.doc[pno], (100, 100, 120, 120)) > 50
        out = built(src, pno)
        got = next(x for x in out[0].get_links() if x.get("uri") == "https://example.com/x")
        assert near(tuple((got["from"] * out[0].rotation_matrix).normalize()), (30, 40, 80, 52)) or near(tuple(got["from"]), (30, 40, 80, 52))
        assert red(out[0], (x, y, x + w, y + h)) > 50 and red(out[0], (100, 100, 120, 120)) > 50
    finally:
        src.close()


def simple(path, *entries):
    """Strona z podanymi adnotacjami; napis zaczynający się od < – wpisana wprost do /Annots."""
    d = fitz.open()
    d.new_page(width=400, height=500)
    refs = [e if e.startswith("<") else f"{obj(d, '<</Type/Annot' + e + '>>')} 0 R" for e in entries]
    d.xref_set_key(d[0].xref, "Annots", "[" + " ".join(refs) + "]")
    d.xref_set_key(d.pdf_catalog(), "AcroForm", f"<</Fields[{' '.join(r for r in refs if r.endswith('R'))}]/DA(/Helv 0 Tf 0 g)>>")
    d.save(str(path))
    d.close()
    return str(path)


def test_state_name_outside_utf8(tmp_path, app):
    """Kratka ze stanem /M#E4nnlich (zwykła nazwa z Acrobata w językach z ogonkami)."""
    d = fitz.open()
    d.new_page(width=400, height=500)
    on, off = form(d, b"q 1 0 0 rg 2 2 16 16 re f Q"), form(d, b"")
    x = obj(d, "<</Type/Annot/Subtype/Widget/FT/Btn/T(plec)/V/Off/AS/Off/Rect[60 240 80 260]/F 4"
               f"/AP<</N<</M#E4nnlich {on} 0 R/Off {off} 0 R>>>>>>")
    d.xref_set_key(d[0].xref, "Annots", f"[{x} 0 R]")
    d.xref_set_key(d.pdf_catalog(), "AcroForm", f"<</Fields[{x} 0 R]>>")
    d.save(str(tmp_path / "a.pdf"))
    d.close()
    s = open_source(str(tmp_path / "a.pdf"), 0)
    n = notes(s)[0]
    out = built(s, version(s, replace(n, value=n.field.widgets[0].on)))
    assert red(out[0], (60, 240, 80, 260)) > 100
    [w] = [w.xref for w in out[0].widgets()]
    assert out.xref_get_key(w, "AS")[1] == out.xref_get_key(w, "V")[1] == "/M\udce4nnlich"
    s.close()


def test_direct_annotations(tmp_path, app):
    """Adnotacje wpisane wprost w /Annots (bez numeru obiektu): zmiana jednej zostawia pozostałe."""
    field = "<</Type/Annot/Subtype/Widget/FT/Tx/T(%s)/V(%s)/DA(/Helv 10 Tf 0 g)/Rect[20 %d 120 %d]/F 4/AP<<>>>>"
    s = open_source(simple(tmp_path / "a.pdf", field % ("p1", "a", 400, 420), field % ("p2", "b", 360, 380),
                           "<</Type/Annot/Subtype/Link/Rect[20 300 120 320]/A<</S/URI/URI(http://x.pl)>>>>"), 0)
    first = next(n for n in notes(s).values() if n.kind == A.FIELD and n.field.name == "p1")
    v = version(s, replace(first, value="nowe"))
    after = A.read(s.doc, v)
    assert {n.field.name: n.field.value for n in after if n.field is not None} == {"p1": "nowe", "p2": "b"}
    assert len(after) == 3 and [n["uri"] for n in s.doc[v].get_links()] == ["http://x.pl"]
    s.close()


def test_long_list_of_annotations_is_kept(tmp_path, app, monkeypatch):
    monkeypatch.setattr(A, "MAX_LISTED", 10)
    s = open_source(simple(tmp_path / "a.pdf", *[f"/Subtype/Link/Rect[20 {10 + i} 30 {20 + i}]/A<</S/URI/URI(http://x.pl/{i})>>"
                                                 for i in range(25)]), 0)
    assert len(A.read(s.doc, 0)) == 10
    out = built(s, version(s, nt.sticky(20, 20, "#FFD24D")))
    assert len(out[0].get_links()) == 25 and len(list(out[0].annots())) == 1
    s.close()


def test_fingerprint_without_object_numbers(tmp_path, app):
    """Proces rysujący ma inne numery obiektów po zmianie, która w programie się nie udała."""
    link = "<</Type/Annot/Subtype/Link/Rect[20 300 120 320]>>"
    path = simple(tmp_path / "a.pdf", "/Subtype/Text/Rect[20 400 40 420]/Contents(x)", link)
    a, b = fitz.open(path), fitz.open(path)
    old = int(b.xref_get_key(b[0].xref, "Annots")[1][1:].split()[0])
    obj(b, "<</Cos 1>>")
    b.xref_set_key(b[0].xref, "Annots", f"[{obj(b, b.xref_object(old))} 0 R{link}]")
    assert A.fingerprint(a, 0) == A.fingerprint(b, 0)
    b.xref_set_key(b[0].xref, "Annots", f"[{link}]")
    assert A.fingerprint(a, 0) != A.fingerprint(b, 0)
    a.close()
    b.close()


def repeated(d, pages, per_page):
    """Jedno pole z miejscami na każdej stronie."""
    for _ in range(pages):
        d.new_page(width=300, height=300)
    up = obj(d, "<</FT/Tx/T(imie)/DA(/Helv 10 Tf 0 g)>>")
    kids = [obj(d, f"<</Type/Annot/Subtype/Widget/Parent {up} 0 R/Rect[60 100 180 120]/F 4>>") for _ in range(pages * per_page)]
    for i in range(pages):
        d.xref_set_key(d[i].xref, "Annots", "[" + " ".join(f"{k} 0 R" for k in kids[i * per_page:(i + 1) * per_page]) + "]")
    d.xref_set_key(up, "Kids", "[" + " ".join(f"{k} 0 R" for k in kids) + "]")
    d.xref_set_key(d.pdf_catalog(), "AcroForm", f"<</Fields[{up} 0 R]/DA(/Helv 0 Tf 0 g)>>")


def test_field_repeated_on_every_page_is_fast(tmp_path, app):
    d = fitz.open()
    repeated(d, 200, 1)
    d.save(str(tmp_path / "a.pdf"))
    d.close()
    s = open_source(str(tmp_path / "a.pdf"), 0)
    start = time.perf_counter()
    made = [version(s, replace(notes(s, i)[0], value="Jan"), page=i) for i in range(200)]
    assert time.perf_counter() - start < 12
    assert {v for p in made for v in values(s.doc[p]).values()} == {"Jan"}
    s.close()


def test_huge_field_does_not_hang():
    from spinacz.esign import pdf as sign_pdf
    d = fitz.open()
    repeated(d, 1, 1500)
    start = time.perf_counter()
    assert len(A.read(d, 0)) == 1500 and sign_pdf._free(d, 0) == []
    assert time.perf_counter() - start < 3
    d.close()


def test_wrong_page(src, app):
    with pytest.raises(A.WrongPage):
        A.apply(src.doc, 0, A.Notes("0" * 32, (A.Change(0, "delete"),)))
    with pytest.raises(A.WrongPage):
        A.apply(src.doc, 0, A.Notes(A.fingerprint(src.doc, 0), (A.Change(99, "delete"),)))


def test_with_overlay_and_delta_order(src, app):
    """Adnotacje pod dopisanymi obiektami: wersja na wersji."""
    a = version(src, replace(notes(src)[8], value="Tekst"))
    b = add_version(src, ov.Version(a, ov.Overlay((), (ov.Piece("{}", b"q 1 0 0 rg 0 0 5 5 re f Q", ()),), ())))
    assert src.origin(b) == 0 and items(src, b)[8].field.value == "Tekst"
    out = built(src, b)
    assert values(out[0])["wpis"] == "Tekst"
    found = ov.read(out, 0)
    assert found is not None and len(found.over) == 1


def test_render_process_shows_the_same(tmp_path, app):
    from PySide6.QtCore import QEventLoop, QTimer
    from spinacz.render import RenderService
    src = open_source(make(tmp_path / "a.pdf"), 0)
    service = RenderService()
    try:
        service.add_source(src)
        page = version(src, replace(notes(src)[10], value="Tak"), nt.sticky(350, 450, "#FF0000"))
        msg = service._version_msg(src, page - src.page_count)
        assert len(pickle.dumps(msg)) < 100_000
    finally:
        loop = QEventLoop()
        QTimer.singleShot(50, loop.quit)
        loop.exec()
        service.shutdown()
        src.close()


# ---------------------------------------------------------------------- adresy

@pytest.mark.parametrize("text,wanted", [("example.com", "uri:https://example.com"), ("http://example.com/a b", None),
                                         ("example.com/ż", "uri:https://example.com/%C5%BC"), ("https://ex.com/%20x", "uri:https://ex.com/%20x"),
                                         ("", None), ("javascript:alert(1)", None), ("file:///c:/x.exe", None), ("localhost:8080/x", "uri:https://localhost:8080/x"),
                                         ("https://", None), ("ftp://x.y", None), ("tel:+48123", "uri:tel:+48123"), ("zażółć.pl", "uri:https://xn--zaoc-osa4ce6d2c.pl")])
def test_web_target(text, wanted):
    got = nt.web_target(text)
    if wanted is not None and "xn--" in wanted:
        assert got is not None and got.startswith("uri:https://xn--")
    else:
        assert got == wanted


@pytest.mark.parametrize("text,wanted", [("a@b.pl", "uri:mailto:a@b.pl"), ("mailto:a@b.pl", "uri:mailto:a@b.pl"), ("a@b", None), ("a b@c.pl", None),
                                         ("", None), ("a@b.pl?subject=x", None)])
def test_mail_target(text, wanted):
    assert nt.mail_target(text) == wanted


def test_shown_target():
    assert nt.shown_target("uri:mailto:a@b.pl") == "a@b.pl" and nt.shown_target("uri:https://example.org/%C5%BC") == "https://example.org/ż"
    assert nt.target_kind("uri:javascript:x") == "other" and nt.target_kind("to:1:2") == "page" and nt.target_kind("uri:tel:1") == "web"
