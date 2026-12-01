"""Pola formularzy w zapisanym dokumencie: komplet pól, nazwy, brak treści innych stron, źródło bez zmian."""
from __future__ import annotations

import pymupdf as fitz
import pytest

from spinacz import forms, pdfcore
from spinacz.pdfcore import PageItem, build_document, open_source


def obj(doc, source: str) -> int:
    x = doc.get_new_xref()
    doc.update_object(x, source)
    return x


def saved(doc, path):
    doc.save(str(path))
    doc.close()
    return str(path)


def built(items, *sources, **save):
    """items: (który plik, strona)."""
    doc = build_document([PageItem(k + 1, sources[n].sid, page) for k, (n, page) in enumerate(items)], {s.sid: s for s in sources})
    data = doc.tobytes(garbage=2, deflate=False, **save)
    doc.close()
    return fitz.open("pdf", data)


def names(doc):
    return [[w.field_name for w in p.widgets()] for p in doc]


def dump(doc) -> bytes:
    return b"\n".join(doc.xref_object(x).encode() + (doc.xref_stream(x) or b"" if doc.xref_is_stream(x) else b"")
                      for x in range(1, doc.xref_length()))


@pytest.fixture
def opened():
    made = []

    def open_(path):
        made.append(open_source(str(path), 0))
        return made[-1]
    yield open_
    for s in made:
        s.close()


def nested(path, pages=3):
    """Pole z zagnieżdżoną nazwą na każdej stronie: „gora.strona<n>.wpis”, treść każdej strony inna."""
    d = fitz.open()
    root = obj(d, "<</T(gora)>>")
    tops = []
    for i in range(pages):
        page = d.new_page()
        page.insert_text((72, 72), f"TAJNE{i}", fontname="cour", fontsize=10)
        top = obj(d, f"<</T(strona{i})/Parent {root} 0 R>>")
        w = obj(d, f"<</Type/Annot/Subtype/Widget/FT/Tx/T(wpis)/V(wartosc{i})/Rect[72 600 200 620]/F 4/P {page.xref} 0 R/Parent {top} 0 R>>")
        d.xref_set_key(top, "Kids", f"[{w} 0 R]")
        d.xref_set_key(page.xref, "Annots", f"[{w} 0 R]")
        tops.append(top)
    d.xref_set_key(root, "Kids", "[" + " ".join(f"{x} 0 R" for x in tops) + "]")
    acro = obj(d, f"<</Fields[{root} 0 R]/DA(/Helv 11 Tf 0 g)/XFA(stary opis)/SigFlags 3>>")
    d.xref_set_key(d.pdf_catalog(), "AcroForm", f"{acro} 0 R")
    return saved(d, path)


def flat(path, name="pole", font="Helvetica", value="v", pages=1):
    """Jednostronicowy formularz: AcroForm jako osobny obiekt, czcionka formularza „F”."""
    d = fitz.open()
    f = obj(d, f"<</Type/Font/Subtype/Type1/BaseFont/{font}>>")
    fields = []
    for i in range(pages):
        page = d.new_page()
        w = obj(d, f"<</Type/Annot/Subtype/Widget/FT/Tx/T({name}{i or ''})/V({value})/DA(/F 10 Tf 0 g)/Rect[72 600 200 620]/F 4/P {page.xref} 0 R>>")
        d.xref_set_key(page.xref, "Annots", f"[{w} 0 R]")
        fields.append(w)
    acro = obj(d, f"<</Fields[{' '.join(f'{x} 0 R' for x in fields)}]/DR<</Font<</F {f} 0 R>>>>/DA(/F 0 Tf 0 g)>>")
    d.xref_set_key(d.pdf_catalog(), "AcroForm", f"{acro} 0 R")
    return saved(d, path)


def test_every_save_has_all_fields(tmp_path, opened):
    """1.9.0: pierwszy zapis opróżniał spis pól źródła, więc następne nie miały pól wcale."""
    s = opened(flat(tmp_path / "a.pdf", pages=3))
    before = {x: s.doc.xref_object(x) for x in range(1, s.doc.xref_length())}
    for _ in range(3):
        assert names(built([(0, 0), (0, 1), (0, 2)], s)) == [["pole"], ["pole1"], ["pole2"]]
    assert {x: s.doc.xref_object(x) for x in before} == before
    assert names(built([(0, 2), (0, 0), (0, 1)], s)) == [["pole2"], ["pole"], ["pole1"]]


def test_separated_pages_and_many_pages(tmp_path, opened, monkeypatch):
    s = opened(flat(tmp_path / "a.pdf", pages=7))
    t = opened(flat(tmp_path / "b.pdf", name="inne"))
    assert names(built([(0, 0), (1, 0), (0, 1)], s, t)) == [["pole"], ["inne"], ["pole1"]]
    monkeypatch.setattr(pdfcore, "INSERT_CHUNK", 2)
    out = built([(0, i) for i in range(7)], s)
    assert [n[0] for n in names(out)] == ["pole"] + [f"pole{i}" for i in range(1, 7)]


def test_only_own_pages(tmp_path, opened):
    s = opened(nested(tmp_path / "a.pdf"))
    out = built([(0, 1)], s)
    assert names(out) == [["gora.strona1.wpis"]]
    text = dump(out)
    for i in (0, 2):
        assert f"TAJNE{i}".encode().hex().encode() not in text.lower() and f"wartosc{i}".encode() not in text
    assert b"XFA" not in text and b"SigFlags" not in text
    w = next(out[0].widgets())
    assert w.field_value == "wartosc1" and out.xref_get_key(w.xref, "P") == ("xref", f"{out[0].xref} 0 R")
    assert out.xref_get_key(w.xref, "DA")[0] == "string"
    out = built([(0, 2), (0, 0), (0, 1)], s)
    assert names(out) == [["gora.strona2.wpis"], ["gora.strona0.wpis"], ["gora.strona1.wpis"]]
    fields = out.xref_get_key(out.pdf_catalog(), "AcroForm/Fields")[1]
    assert fields.count("R") == 1                                       # jedno drzewo nazw


def test_repeated_page_gets_own_field(tmp_path, opened):
    s = opened(nested(tmp_path / "a.pdf"))
    out = built([(0, 0), (0, 0), (0, 0)], s)
    assert names(out) == [["gora.strona0.wpis"], ["gora.strona0.wpis [2]"], ["gora.strona0.wpis [3]"]]
    assert len({next(p.widgets()).xref for p in out}) == 3


def test_field_on_two_pages_stays_one(tmp_path, opened):
    d = fitz.open()
    for _ in range(2):
        d.new_page()
    p, q = d[0], d[1]
    top = obj(d, "<</FT/Tx/T(wspolne)/V(raz)/DA(/Helv 10 Tf 0 g)>>")
    kids = [obj(d, f"<</Type/Annot/Subtype/Widget/Parent {top} 0 R/Rect[10 10 90 30]/P {x} 0 R>>") for x in (p.xref, q.xref)]
    d.xref_set_key(top, "Kids", f"[{kids[0]} 0 R {kids[1]} 0 R]")
    for x, k in zip((p.xref, q.xref), kids):
        d.xref_set_key(x, "Annots", f"[{k} 0 R]")
    d.xref_set_key(d.pdf_catalog(), "AcroForm", f"<</Fields[{top} 0 R]>>")
    s = opened(saved(d, tmp_path / "a.pdf"))
    t = opened(flat(tmp_path / "b.pdf", name="wspolne"))
    out = built([(0, 0), (1, 0), (0, 1)], s, t)
    assert names(out) == [["wspolne"], ["wspolne [2]"], ["wspolne"]]
    parents = {out.xref_get_key(next(out[i].widgets()).xref, "Parent")[1] for i in (0, 2)}
    assert len(parents) == 1
    assert out.xref_get_key(int(parents.pop().split()[0]), "Kids")[1].count("R") == 2


def test_same_font_name_in_two_files(tmp_path, opened):
    s = opened(flat(tmp_path / "a.pdf", name="a"))
    t = opened(flat(tmp_path / "b.pdf", name="b", font="Courier"))
    u = opened(flat(tmp_path / "c.pdf", name="c"))
    out = built([(0, 0), (1, 0), (2, 0)], s, t, u)
    das = [out.xref_get_key(next(p.widgets()).xref, "DA")[1] for p in out]
    assert das == ["/F 10 Tf 0 g", "/F_2 10 Tf 0 g", "/F 10 Tf 0 g"]
    fonts = out.xref_get_key(out.pdf_catalog(), "AcroForm")[1]
    form = int(fonts.split()[0])
    assert out.xref_get_key(form, "DA")[1] == "/F 0 Tf 0 g"
    res = out.xref_get_key(form, "DR/Font/F_2")[1]
    assert "Courier" in out.xref_object(int(res.split()[0]))


def test_actions_do_not_drag_the_source(tmp_path, opened):
    d = fitz.open()
    for _ in range(3):
        d.new_page()
    pages = [d[i] for i in range(3)]
    for i, p in enumerate(pages):
        p.insert_text((72, 72), f"TAJNE{i}", fontname="cour", fontsize=10)
    far = obj(d, f"<</Type/Annot/Subtype/Widget/FT/Tx/T(daleko)/V(x)/Rect[0 0 9 9]/P {pages[2].xref} 0 R>>")
    d.xref_set_key(pages[2].xref, "Annots", f"[{far} 0 R]")
    acts = [f"<</S/GoTo/D[{pages[1].xref} 0 R/XYZ 10 20.5 null]>>", f"<</S/GoTo/D[{pages[2].xref} 0 R/Fit]>>",
            f"<</S/ResetForm/Fields[{far} 0 R(inne)]/Next[<</S/GoTo/D[{pages[2].xref} 0 R/Fit]>><</S/Named/N/Print>>]>>",
            f"<</S/Rendition/AN {far} 0 R>>", "<</S/JavaScript/JS(app.alert\\(1\\))>>", f"<</S/Hide/T {far} 0 R>>"]
    ws = [obj(d, f"<</Type/Annot/Subtype/Widget/FT/Btn/Ff 65536/T(b{i})/Rect[{20 * i} 0 {20 * i + 9} 9]/A {a}"
                 f"/AA<</D<</S/GoTo/D[{pages[2].xref} 0 R/Fit]>>/K<</S/JavaScript/JS(x)>>>>>>") for i, a in enumerate(acts)]
    d.xref_set_key(pages[0].xref, "Annots", "[" + " ".join(f"{x} 0 R" for x in ws) + "]")
    d.xref_set_key(d.pdf_catalog(), "AcroForm", "<</Fields[" + " ".join(f"{x} 0 R" for x in [*ws, far]) + f"]/CO[{far} 0 R {ws[0]} 0 R]>>")
    s = opened(saved(d, tmp_path / "a.pdf"))
    out = built([(0, 1), (0, 0)], s)
    got = {w.field_name: out.xref_object(w.xref, compressed=True) for w in out[1].widgets()}
    assert f"/A<</S/GoTo/D[{out[0].xref} 0 R/XYZ 10 20.5" in got["b0"]
    assert "/A<<" not in got["b1"] and "/A<<" not in got["b3"]
    assert "/Fields[(daleko)(inne)]" in got["b2"] and "/Next[<</S/Named/N/Print>>]" in got["b2"]
    assert "app.alert" in got["b4"] and "/T(daleko)" in got["b5"]
    assert all("/AA<</K<</S/JavaScript/JS(x)>>>>" in v for v in got.values())
    assert b"TAJNE2".hex().encode() not in dump(out).lower()
    order = out.xref_get_key(out.pdf_catalog(), "AcroForm/CO")[1]
    assert order.count("R") == 1 and int(order.strip("[]").split()[0]) == next(out[1].widgets()).xref


def test_annotation_leading_elsewhere_leaves_nothing(tmp_path, opened):
    """Adnotacja (nie pole), która wskazuje inną stronę: jej treść nie trafia do pliku."""
    d = fitz.open()
    for _ in range(2):
        d.new_page()
    pages = [d[i] for i in range(2)]
    for i, p in enumerate(pages):
        p.insert_text((72, 72), f"TAJNE{i}", fontname="cour", fontsize=10)
    a = obj(d, f"<</Type/Annot/Subtype/Screen/Rect[0 0 20 20]/A<</S/GoTo/D[{pages[1].xref} 0 R/Fit]>>>>")
    d.xref_set_key(pages[0].xref, "Annots", f"[{a} 0 R]")
    s = opened(saved(d, tmp_path / "a.pdf"))
    out = built([(0, 0)], s)
    assert b"TAJNE1".hex().encode() not in dump(out).lower() and "TAJNE0" in out[0].get_text()
    assert out.page_count == 1 and not out.is_repaired


def test_signature_is_dropped(tmp_path, opened):
    d = fitz.open()
    p = d.new_page()
    v = obj(d, "<</Type/Sig/Filter/Adobe.PPKLite/Contents<00>/ByteRange[0 1 2 3]>>")
    w = obj(d, f"<</Type/Annot/Subtype/Widget/FT/Sig/T(podpis)/V {v} 0 R/Lock<</Action/All>>/Rect[0 0 50 20]/P {p.xref} 0 R>>")
    d.xref_set_key(p.xref, "Annots", f"[{w} 0 R]")
    d.xref_set_key(d.pdf_catalog(), "AcroForm", f"<</Fields[{w} 0 R]/SigFlags 3>>")
    s = opened(saved(d, tmp_path / "a.pdf"))
    out = built([(0, 0)], s)
    assert not list(out[0].widgets()) and not list(out[0].annots()) and out.get_sigflags() <= 0
    assert b"PPKLite" not in dump(out)
    # widoczny znak zostaje jako zwykła adnotacja, wolne pole – jako pole bez zasad pliku źródłowego
    look = obj(s.doc, "<</Type/XObject/Subtype/Form/BBox[0 0 50 20]>>")
    s.doc.update_stream(look, b"1 0 0 rg 0 0 50 20 re f")
    s.doc.xref_set_key(w, "AP", f"<</N {look} 0 R>>")
    x = obj(s.doc, f"<</Type/Annot/Subtype/Widget/FT/Sig/T(wolne)/Lock<</Action/All>>/SV<</Ff 1>>/Rect[60 0 90 20]>>")
    s.doc.xref_set_key(s.doc[0].xref, "Annots", f"[{w} 0 R {x} 0 R]")
    s.doc.xref_set_key(s.doc.pdf_catalog(), "AcroForm", f"<</Fields[{w} 0 R {x} 0 R]>>")
    out = built([(0, 0)], s)
    page = out[0]
    [field] = list(page.widgets())
    [stamp] = list(page.annots())
    text = out.xref_object(field.xref, compressed=True)
    assert field.field_name == "wolne" and "/Lock" not in text and "/SV" not in text
    assert stamp.type[1] == "Stamp" and page.get_pixmap().pixel(25, int(page.rect.height) - 10) == (255, 0, 0)
    assert b"PPKLite" not in dump(out) and b"podpis" not in dump(out)


def test_damaged_fields(tmp_path, opened):
    d = fitz.open()
    p = d.new_page()
    loop = d.get_new_xref()
    d.update_object(loop, f"<</Type/Annot/Subtype/Widget/FT/Tx/T(petla)/Parent {loop} 0 R/Rect[0 0 9 9]>>")
    ws = [loop] + [obj(d, t) for t in (
        "<</Subtype/Widget/FT/Tx/Rect[0 0 9 9]>>", "<</Subtype/Widget/FT/Tx/T()/Rect[0 0 9 9]>>",
        "<</Subtype/Widget/FT/Tx/T(a..b.)/Rect[0 0 9 9]>>", "<</Subtype/Widget/FT/Tx/T(a)/Rect[0 0 9 9]>>",
        "<</Subtype/Widget/T(x)/Parent 9999 0 R/A 5/AA[1]/DA/Nazwa>>", "<</Subtype/Widget/FT/Tx/T(a.b)/Rect[0 0 9 9]>>")]
    d.xref_set_key(p.xref, "Annots", "[" + " ".join(f"{x} 0 R" for x in ws) + f" null 7 {ws[4]} 0 R]")
    d.xref_set_key(d.pdf_catalog(), "AcroForm", "<</Fields 5/DR 7/CO 3/DA[1]>>")
    s = opened(saved(d, tmp_path / "a.pdf"))
    out = built([(0, 0), (0, 0)], s)
    got = names(out)
    assert len(got[0]) == len(got[1]) == 8
    assert got[0][:1] == ["petla"] and got[0].count("a.b") == 2         # dwa pola o tej nazwie, jak w źródle
    assert not set(got[0]) & set(got[1])                                # druga kopia strony ma własne nazwy


def test_no_form_stays_without_form(tmp_path, opened):
    d = fitz.open()
    d.new_page().insert_text((72, 72), "x")
    s = opened(saved(d, tmp_path / "a.pdf"))
    out = built([(0, 0)], s)
    assert out.xref_get_key(out.pdf_catalog(), "AcroForm")[0] == "null"


def test_field_names_are_numbered_fast():
    level = forms._Level()
    for _ in range(5000):
        level.kids[level.free("pole", False, (1, _))] = None
    assert len(level.kids) == 5000 and "pole [5000]" in level.kids


def widgets(path, *entries, font="", pages=1):
    """Pola jedno pod drugim na pierwszej stronie."""
    d = fitz.open()
    for _ in range(pages):
        d.new_page(width=400, height=500)
    xs = [obj(d, f"<</Type/Annot/Subtype/Widget/F 4/Rect[20 {400 - 30 * i} 120 {420 - 30 * i}]{e}>>") for i, e in enumerate(entries)]
    refs = " ".join(f"{x} 0 R" for x in xs)
    d.xref_set_key(d[0].xref, "Annots", f"[{refs}]")
    d.xref_set_key(d.pdf_catalog(), "AcroForm", f"<</Fields[{refs}]/DA(/Helv 0 Tf 0 g){font}>>")
    return saved(d, path)


def test_one_widget_on_two_pages_stays_one(tmp_path, opened):
    path = widgets(tmp_path / "a.pdf", "/FT/Tx/T(a)/V(x)", pages=2)
    d = fitz.open(path)
    d.xref_set_key(d[1].xref, "Annots", d.xref_get_key(d[0].xref, "Annots")[1])
    d.saveIncr()
    d.close()
    out = built([(0, 0), (0, 1)], opened(path))
    assert names(out) == [["a"], ["a"]] and len({w.xref for p in out for w in p.widgets()}) == 1
    out = built([(0, 0), (0, 1), (0, 0)], opened(path))                 # druga kopia strony – osobne pole
    assert names(out) == [["a"], ["a"], ["a [2]"]]


def test_empty_name_is_no_name(tmp_path, opened):
    """Kółka grupy z pustym T() zostają jedną grupą."""
    d = fitz.open()
    d.new_page(width=400, height=500)
    radio = obj(d, "<</FT/Btn/Ff 49152/T(plec)/V/K>>")
    xs = [obj(d, f"<</Type/Annot/Subtype/Widget/Parent {radio} 0 R/T()/AS/{s}/Rect[{20 + 30 * i} 400 {40 + 30 * i} 420]/F 4>>")
          for i, s in enumerate(("K", "Off"))]
    refs = " ".join(f"{x} 0 R" for x in xs)
    d.xref_set_key(radio, "Kids", f"[{refs}]")
    d.xref_set_key(d[0].xref, "Annots", f"[{refs}]")
    d.xref_set_key(d.pdf_catalog(), "AcroForm", f"<</Fields[{radio} 0 R]>>")
    out = built([(0, 0)], opened(saved(d, tmp_path / "a.pdf")))
    assert names(out) == [["plec", "plec"]]
    assert all(out.xref_get_key(w.xref, "T")[0] == "null" for w in out[0].widgets())


def test_same_name_in_one_file(tmp_path, opened):
    """Osobne obiekty o tej samej nazwie to dla czytnika jedno pole – chyba że mają różne wartości albo rodzaje."""
    s = opened(widgets(tmp_path / "a.pdf", "/FT/Tx/T(imie)/V(Jan)", "/FT/Tx/T(imie)/V(Jan)", "/FT/Tx/T(imie)/V(Ewa)", "/FT/Btn/T(imie)",
                       "/FT/Tx/T(imie)/V(Jan)"))
    assert names(built([(0, 0)], s)) == [["imie", "imie", "imie [2]", "imie [3]", "imie"]]
    t = opened(widgets(tmp_path / "b.pdf", "/FT/Tx/T(imie)/V(Jan)", "/FT/Tx/T(imie)/V(Jan)"))
    t.sid = 1
    assert names(built([(0, 0), (1, 0)], s, t))[1] == ["imie [4]", "imie [4]"]


def test_branch_number_is_shared(tmp_path, opened):
    s = opened(widgets(tmp_path / "a.pdf", "/FT/Tx/T(a)"))
    path = nested(tmp_path / "b.pdf", 2)
    d = fitz.open(path)
    d.xref_set_key(next(x for x in range(1, d.xref_length()) if d.xref_get_key(x, "T")[1] == "gora"), "T", "(a)")
    d.saveIncr()
    d.close()
    t = opened(path)
    t.sid = 1
    assert names(built([(0, 0), (1, 0), (1, 1)], s, t)) == [["a"], ["a [2].strona0.wpis"], ["a [2].strona1.wpis"]]


def test_names_outside_utf8(tmp_path, opened):
    """Nazwy czcionek (Shift-JIS) i pól, które nie są poprawnym tekstem."""
    def font(kind):
        return f"/DR<</Font<</#82l#82r <</Type/Font/Subtype/Type1/BaseFont/{kind}>>>>>>"
    s = opened(widgets(tmp_path / "a.pdf", "/FT/Tx/T(jeden)/DA(/#82l#82r 10 Tf 0 g)", font=font("Courier")))
    t = opened(widgets(tmp_path / "b.pdf", "/FT/Tx/T(dwa)/DA(/#82l#82r 10 Tf 0 g)", "/FT/Tx/T<FEFFD800>/DA(/Helv 10 Tf 0 g)",
                       font=font("Helvetica")))
    t.sid = 1
    out = built([(0, 0), (1, 0)], s, t)
    assert [len(n) for n in names(out)] == [1, 2] and names(out)[1][0] == "dwa"
    fonts = out.xref_get_key(out.pdf_catalog(), "AcroForm/DR/Font")[1]
    assert fonts.count("/#82l#82r") == 2 and "/#82l#82r_2" in fonts
    assert [out.xref_get_key(w.xref, "DA")[1].split()[0] for w in out[1].widgets()][0] == "/#82l#82r_2"


def test_looping_actions(tmp_path, opened):
    """Czynność wskazująca kilka razy samą siebie nie zatrzymuje zapisu."""
    d = fitz.open()
    d.new_page(width=400, height=500)
    a = obj(d, "<</S/JavaScript/JS(a)>>")
    d.xref_set_key(a, "Next", f"[{a} 0 R {a} 0 R {a} 0 R]")
    chain = [obj(d, "<</S/JavaScript/JS(b)>>") for _ in range(6)]
    for x, y in zip(chain, chain[1:]):
        d.xref_set_key(x, "Next", "[" + f"{y} 0 R " * 20 + "]")
    xs = [obj(d, f"<</Type/Annot/Subtype/Widget/FT/Btn/T(p{i})/Rect[20 {400 - 30 * i} 40 {420 - 30 * i}]/F 4/A {n} 0 R>>")
          for i, n in enumerate((a, chain[0]))]
    refs = " ".join(f"{x} 0 R" for x in xs)
    d.xref_set_key(d[0].xref, "Annots", f"[{refs}]")
    d.xref_set_key(d.pdf_catalog(), "AcroForm", f"<</Fields[{refs}]>>")
    out = built([(0, 0)], opened(saved(d, tmp_path / "a.pdf")))
    assert names(out) == [["p0", "p1"]] and len(dump(out)) < 100000


def test_more_fields_than_listed(tmp_path, opened, monkeypatch):
    from spinacz.edit import annots
    monkeypatch.setattr(annots, "MAX_LISTED", 5)
    s = opened(widgets(tmp_path / "a.pdf", *[f"/FT/Tx/T(p{i})" for i in range(12)]))
    assert len(annots.read(s.doc, 0)) == 5 and len(names(built([(0, 0)], s))[0]) == 12
