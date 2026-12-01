"""Odnośniki w zapisanym dokumencie: miejsce, wygląd i adres jak w źródle, cele na nowych stronach."""
from __future__ import annotations

import pymupdf as fitz
import pytest

from spinacz.edit import annots as A
from spinacz.editor import notes as nt
from spinacz.pdfcore import PageItem, build_document

from test_annots import version
from test_forms import built, obj, opened, saved  # noqa: F401 – wspólne przygotowanie


def linked(path, *links, pages=3, base="", **keys):
    d = fitz.open()
    for _ in range(pages):
        d.new_page(width=400, height=500)
    xs = [obj(d, f"<</Type/Annot/Subtype/Link/Rect[100 100 150 120]{link.replace('STRONA', str(d[min(2, pages - 1)].xref) + ' 0 R')}>>") for link in links]
    d.xref_set_key(d[0].xref, "Annots", "[" + " ".join(f"{x} 0 R" for x in xs) + "]")
    for k, v in keys.items():
        d.xref_set_key(d[0].xref, k, v)
    if base:
        d.xref_set_key(d.pdf_catalog(), "URI", f"<</Base({base})>>")
    return saved(d, path)


def found(doc, pno=0):
    """(Rect, rodzaj czynności, adres albo strona celu) odnośników strony, wprost z pliku."""
    out = []
    for x in [int(n) for n in doc.xref_get_key(doc[pno].xref, "Annots")[1].strip("[]").replace(" 0 R", "").split()] \
            if doc.xref_get_key(doc[pno].xref, "Annots")[0] == "array" else []:
        dest = doc.xref_get_key(x, "Dest")[1]
        page = next((i for i in range(doc.page_count) if dest.startswith(f"[{doc[i].xref} 0 R")), None)
        out.append((doc.xref_get_key(x, "Rect")[1], doc.xref_get_key(x, "A/S")[1], doc.xref_get_key(x, "A/URI")[1] if page is None else page))
    return out


@pytest.mark.parametrize("keys", [{}, {"Rotate": "90"}, {"CropBox": "[30 40 380 480]"}, {"UserUnit": "2"},
                                  {"UserUnit": "2", "Rotate": "270", "CropBox": "[30 40 380 480]"}])
def test_place_and_address_stay(tmp_path, opened, keys):
    uris = [r"http://x.pl/a\)b", r"http://x.pl/\(a", "http://x.pl/Link/a", "www.x.pl", "file:///c:/a.txt", "mailto:a@b.pl", "http://x.pl/%20a%5C"]
    s = opened(linked(tmp_path / "a.pdf", *[f"/A<</S/URI/URI({u})>>" for u in uris], **keys))
    wanted = [("[100 100 150 120]", "/URI", u.replace("\\", "")) for u in uris]
    assert found(built([(0, 0)], s)) == wanted
    assert found(built([(0, 1), (0, 0), (0, 0)], s), 2) == wanted


def test_look_of_link(tmp_path, opened):
    s = opened(linked(tmp_path / "a.pdf", "/A<</S/URI/URI(http://x.pl)>>/Border[0 0 3[4 2]]/C[1 0 0]/BS<</W 2/S/U>>/H/N/F 4/Contents(opis)"
                      "/QuadPoints[100 120 150 120 100 100 150 100]/StructParent 5/PA<</S/URI/URI(http://sledzi.pl)>>/Wlasne STRONA"))
    out = built([(0, 0)], s)
    x = int(out.xref_get_key(out[0].xref, "Annots")[1].strip("[]").split()[0])
    assert [out.xref_get_key(x, k)[1] for k in ("Border", "C", "BS/S", "H", "F", "Contents")] == ["[0 0 3[4 2]]", "[1 0 0]", "/U", "/N", "4", "opis"]
    assert out.xref_get_key(x, "QuadPoints")[0] == "array" and out.xref_get_key(x, "P")[1] == f"{out[0].xref} 0 R"
    assert not set(out.xref_get_keys(x)) & {"StructParent", "PA", "Wlasne"} and out.page_count == 1


def test_base_address(tmp_path, opened):
    s = opened(linked(tmp_path / "a.pdf", "/A<</S/URI/URI(dzial/a.html)>>", "/A<</S/URI/URI(https://inny.pl/b)>>", base="https://x.pl/"))
    assert [u for _, _, u in found(built([(0, 0)], s))] == ["https://x.pl/dzial/a.html", "https://inny.pl/b"]


def test_target_pages(tmp_path, opened):
    """Cel na stronie wyniku; strony nie ma – odnośnika też; egzemplarz strony prowadzi do swojego egzemplarza."""
    s = opened(linked(tmp_path / "a.pdf", "/Dest[STRONA/XYZ 10 20 2]", "/A<</S/GoTo/D[STRONA/FitH 30]>>", "/A<</S/GoTo/D[2/Fit]>>", "/Dest[999 0 R/Fit]",
                      "/Dest[STRONA/Zly 1]"))
    out = built([(0, 2), (0, 0)], s)
    assert [p for _, _, p in found(out, 1)] == [0, 0, 0, 0]
    x = [int(n) for n in out.xref_get_key(out[1].xref, "Annots")[1].strip("[]").replace(" 0 R", "").split()]
    assert [out.xref_get_key(n, "Dest")[1].split("R", 1)[1] for n in x] == ["/XYZ 10 20 2]", "/FitH 30]", "/Fit]", "/Fit]"]
    assert found(built([(0, 0), (0, 1)], s)) == []
    out = built([(0, 0), (0, 2), (0, 0), (0, 2)], s)
    assert [p for _, _, p in found(out)] == [1] * 4 and [p for _, _, p in found(out, 2)] == [3] * 4


def test_named_target(tmp_path, opened):
    path = linked(tmp_path / "a.pdf", "/A<</S/GoTo/D(cel)>>", "/Dest/stary", "/A<</S/GoTo/D(brak)>>")
    d = fitz.open(path)
    d.xref_set_key(d.pdf_catalog(), "Names", f"<</Dests<</Names[(cel)<</D[{d[2].xref} 0 R/FitV 7]>>]>>>>")
    d.xref_set_key(d.pdf_catalog(), "Dests", f"<</stary[{d[1].xref} 0 R/Fit]>>")
    d.saveIncr()
    d.close()
    s = opened(path)
    assert [p for _, _, p in found(built([(0, 0), (0, 1), (0, 2)], s))] == [2, 1]
    assert found(built([(0, 0)], s)) == []
    path = linked(tmp_path / "b.pdf", "/Dest(stary)", "/A<</S/GoTo/D(brak)>>", "/A<</S/GoTo/D/stary>>")
    d = fitz.open(path)
    d.xref_set_key(d.pdf_catalog(), "Dests", f"<</stary[{d[1].xref} 0 R/Fit]>>")
    d.saveIncr()
    d.close()
    assert [p for _, _, p in found(built([(0, 0), (0, 1)], opened(path)))] == [1, 1]


def test_other_actions(tmp_path, opened):
    s = opened(linked(tmp_path / "a.pdf", "/A<</S/GoToR/F(inny.pdf)/D[3/Fit]>>", "/A<</S/Launch/F<</Type/Filespec/F(plik.txt)/UF(plik.txt)/EF<</F STRONA>>>>>>",
                      "/A<</S/JavaScript/JS(app.alert\(1\))>>", "/A<</S/Named/N/NextPage>>", "/A<</S/GoToR/D[0/Fit]>>", ""))
    out = built([(0, 0)], s)
    x = [int(n) for n in out.xref_get_key(out[0].xref, "Annots")[1].strip("[]").replace(" 0 R", "").split()]
    assert [out.xref_get_key(n, "A/S")[1] for n in x] == ["/GoToR", "/Launch"]
    assert out.xref_get_key(x[0], "A/F")[1] == "inny.pdf" and out.xref_get_key(x[0], "A/D")[1] == "[3/Fit]"
    assert out.xref_get_key(x[1], "A/F/UF")[1] == "plik.txt" and out.xref_get_key(x[1], "A/F/EF")[0] == "null"


def pages_with(s, target):
    """Wersja 1. strony z nowym odnośnikiem."""
    return version(s, nt.Note(A.LINK, 100, 100, 80, 20, subtype="Link", target=target))


@pytest.mark.parametrize("extra", ["", "/A<</S/JavaScript/JS(a)>>", "/A<</S/Named/N/NextPage>>", "/A<</S/GoTo/D(nie ma)>>", "/Dest[999 0 R/Fit]"])
def test_own_target_next_to_unusual_links(tmp_path, opened, extra):
    """Odnośnik do strony, wybrany w edytorze, obok odnośników, których MuPDF nie wczytuje."""
    s = opened(linked(tmp_path / "a.pdf", extra, pages=4))
    n = pages_with(s, f"to:{s.sid}:2")
    assert [p for _, _, p in found(built([(0, n), (0, 1), (0, 2), (0, 3)], s))][-1] == 2
    assert [p for _, _, p in found(built([(0, 1), (0, n), (0, 2)], s), 1)][-1] == 2
    assert all(p is None or isinstance(p, str) for _, _, p in found(built([(0, n)], s)))


def test_own_target_of_a_copy(tmp_path, opened):
    """Dwie kopie strony 2.: odnośnik prowadzi do tej, którą wybrano."""
    s = opened(linked(tmp_path / "a.pdf", pages=2))
    n = pages_with(s, f"to:{s.sid}:1:30")
    items = [PageItem(10, s.sid, n), PageItem(20, s.sid, 1), PageItem(30, s.sid, 1)]
    doc = build_document(items, {s.sid: s})
    assert [p for _, _, p in found(doc)] == [2]
    doc.close()
    doc = build_document(items[:2], {s.sid: s})                         # wybranej kopii już nie ma: pierwsza
    assert [p for _, _, p in found(doc)] == [1]
    doc.close()
