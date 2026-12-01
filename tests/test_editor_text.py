"""Narzędzie „Treść”: wiersze tekstu strony – zaznaczanie, wygląd, pisanie w miejscu, czcionki zastępcze."""
from __future__ import annotations

import time
from dataclasses import replace

import pymupdf as fitz
import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QFontDatabase, QRawFont
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox

from spinacz.edit import dom as D
from spinacz.edit.delta import apply_delta
from spinacz.edit.overlay import Res
from spinacz.editor import draw, fallback, typeset
from spinacz.editor.canvas import CONTENT
from spinacz.editor.content import id_of
from spinacz.editor.objects import IMAGE, PART, RECT, UNKNOWN, Obj, part_matrix

from test_edit import add_stream, put_xobject, raw, trace
from test_edit_text import strings
from test_editor import app, clip, editor, win  # noqa: F401 – wspólne przygotowanie
from test_editor_content import apply_parts, content, opened
from test_editor_parts import differing, result

WHITE = (255, 255, 255)
# trzy wiersze: linie pisma na ekranie 100, 150 i 200
THREE = (b"BT /helv 12 Tf 20 200 Td (Pierwszy wiersz) Tj 0 -50 Td (Ala ma ) Tj (kota) Tj 0 -50 Td (Trzeci) Tj ET "
         b"1 0 0 rg 200 20 40 40 re f")


@pytest.fixture(autouse=True)
def said(monkeypatch, app):
    out: "list[str]" = []
    monkeypatch.setattr(QMessageBox, "information", staticmethod(lambda *a: out.append(a[2])))
    return out


def line(c, k=1):
    return c.obj(sorted(c.lines)[k])


def changed(doc, c, *objs):
    """Strony po zmianie: numer nowej."""
    return apply_delta(doc, 0, c.delta(tuple(objs), draw.Images()))


def settle(check, seconds=5.0):
    end = time.monotonic() + seconds
    while not check() and time.monotonic() < end:
        QApplication.processEvents()
        time.sleep(0.005)
    return check()


# ---- zaznaczanie ---------------------------------------------------------------------------------------

def test_line_is_one_object():
    c = content(raw(THREE))
    assert len(c.lines) == 3 and len(c.tops()) == 4
    o = line(c)
    assert (o.kind, o.part.kind, o.fill, o.opacity, o.angle) == (PART, D.TEXT, "#000000", 1.0, 0.0)
    assert o.x == pytest.approx(20) and o.y < 150 < o.y + o.h and c.text(o) == "Ala ma kota"
    assert c.font_size(o) == pytest.approx(12) and o.y + c.baseline(o) * o.h == pytest.approx(150)
    assert c.font_name(o) == "Helvetica" and c.same(o) and c.typable(o)


@pytest.mark.parametrize("x, y, k", [(22, 146, 1), (80, 148, 1), (50, 98, 0), (30, 197, 2)])
def test_line_is_hit_anywhere_in_its_frame(x, y, k):
    c = content(raw(THREE))
    assert c.hit(x, y, 4) == sorted(c.lines)[k]


def test_places_outside_lines():
    c = content(raw(THREE))
    assert c.hit(250, 146, 4) is None and c.hit(50, 125, 4) is None and c.hit(220, 260, 4) == len(c.dom.nodes) - 1


def test_word_above_an_underline():
    doc = raw(b"BT /helv 12 Tf 20 150 Td (Ala ma kota) Tj ET 0.5 w 20 148.5 m 85 148.5 l S")
    c = content(doc)
    assert c.hit(40, 146, 5) == 0                           # w literach
    assert c.hit(40, 155.5, 5) == 1                         # pod nimi


def test_frame_of_a_turned_line():
    c = content(raw(b"BT /helv 10 Tf 0 1 -1 0 100 50 Tm (pionowo) Tj ET"))
    o = line(c, 0)
    assert o.angle == -90 and c.font_size(o) == pytest.approx(10)
    assert c.hit(97, 240, 2) == 0 and c.hit(110, 240, 2) is None


def test_frame_on_a_turned_page():
    doc = raw(THREE)
    doc[0].set_rotation(90)
    o = line(content(doc))
    assert o.angle == 90 and o.x + o.w / 2 == pytest.approx(150, abs=6)


@pytest.mark.parametrize("body", [
    b"BT /helv 12 Tf 3 Tr 20 150 Td (Ala) Tj ET", b"BT /helv 12 Tf 7 Tr 20 150 Td (Ala) Tj ET", b"BT /helv 12 Tf 20 150 Td (   ) Tj ET",
    b"BT /helv 0 Tf 20 150 Td (Ala) Tj ET"])
def test_invisible_text_is_not_an_object(body):
    c = content(raw(body))
    assert not c.lines and not c.tops()


def test_scan_with_a_text_layer_is_still_a_sheet():
    c = content(raw(b"1 1 1 rg 0 0 300 300 re f BT /helv 12 Tf 3 Tr 20 150 Td (OCR) Tj ET"))
    assert c.sheets() is not None and c.hit(25, 147, 3) is None


def test_line_in_a_group():
    doc = raw(b"/F Do")
    font = doc.xref_get_key(int(doc.xref_get_key(doc.page_xref(0), "Resources")[1].split()[0]), "Font/helv")[1]
    put_xobject(doc, "F", add_stream(doc, f"<</Type/XObject/Subtype/Form/BBox[0 0 200 100]/Resources<</Font<</G {font}>>>>>>",
                                     b"0 g BT /G 12 Tf 20 50 Td (Ala) Tj ( ma) Tj ET 1 0 0 rg 150 10 20 20 re f"))
    c = content(doc)
    g = next(n.id for n in c.dom.nodes if n.kind == D.GROUP)
    assert c.hit(25, 247, 2) == g and c.text(c.obj(c.hit(25, 247, 2, g))) == "Ala ma"


# ---- wygląd i miejsce ----------------------------------------------------------------------------------

def test_moved_line_and_nothing_else():
    doc = raw(THREE)
    c = content(doc)
    n = changed(doc, c, line(c).moved(30, 12))
    old, new = trace(doc), trace(doc, n)
    for (ch, x, y), (ch2, x2, y2) in zip(old, new):
        dx, dy = (30, 12) if y == 150 else (0, 0)
        assert ch == ch2 and (x2, y2) == pytest.approx((x + dx, y + dy), abs=0.01)


@pytest.mark.parametrize("rotation", [0, 90, 180, 270])
def test_line_follows_its_frame(rotation):
    doc = raw(THREE)
    doc[0].set_rotation(rotation)
    c = content(doc)
    o = line(c)
    new = replace(o, x=o.x + 15, y=o.y - 20, angle=o.angle + 40)
    n = changed(doc, c, new)
    c2 = content(doc, n)
    got = next(x for x in map(c2.obj, c2.lines) if c2.text(x) == "Ala ma kota")
    assert (got.x, got.y, got.w, got.h) == pytest.approx((new.x, new.y, new.w, new.h), abs=0.05)
    assert (got.angle - new.angle + 180) % 360 - 180 == pytest.approx(0, abs=0.01)


def test_deleted_line():
    doc = raw(THREE)
    c = content(doc)
    o = line(c)
    n = changed(doc, c, replace(o, part=o.part._replace(removed=True)))
    assert strings(doc, n) == ["Pierwszy wiersz", "Trzeci"] and b"kota" not in doc[n].read_contents()
    assert [t for t in trace(doc) if t[2] != 150] == trace(doc, n)


def test_colour_and_opacity():
    doc = raw(THREE)
    c = content(doc)
    n = changed(doc, c, replace(line(c), fill="#0000FF", opacity=0.4))
    c2 = content(doc, n)
    assert [(c2.obj(i).fill, round(c2.obj(i).opacity, 2)) for i in sorted(c2.lines)] == [("#000000", 1.0), ("#0000FF", 0.4), ("#000000", 1.0)]
    assert trace(doc) == trace(doc, n) and c2.obj(max(c2.tops())).fill == "#FF0000"


def test_colour_of_outlined_letters():
    doc = raw(b"0 0 1 RG 1 0 0 rg BT /helv 40 Tf 1 Tr 20 200 Td (A) Tj 2 Tr 0 -60 Td (B) Tj 1 0 0 RG 0 -60 Td (C) Tj ET")
    c = content(doc)
    assert [line(c, k).fill for k in range(3)] == ["#0000FF", "#FF0000", "#FF0000"]
    n = changed(doc, c, *(replace(line(c, k), fill="#00FF00") for k in range(3)))
    got = [(n_.fill.code, n_.stroke.code) for n_ in content(doc, n).dom.nodes]
    assert got[0][1] != b"0 0 1 RG" and got[0][0] == b"1 0 0 rg"          # same obrysy
    assert got[1][0] != b"1 0 0 rg" and got[1][1] == b"0 0 1 RG"          # obrys innego koloru zostaje
    assert got[2][0] != b"1 0 0 rg" and got[2][1] != b"1 0 0 RG"


def test_two_colours_in_a_line():
    doc = raw(b"1 0 0 rg BT /helv 12 Tf 20 150 Td (Ala ) Tj 0 0 1 rg (ma kota) Tj ET")
    c = content(doc)
    o = line(c, 0)
    assert o.fill == UNKNOWN
    n = changed(doc, c, o.moved(10, 0))
    assert [x.fill.code for x in content(doc, n).dom.nodes if x.string] == [b"1 0 0 rg", b"0 0 1 rg"]


def test_size_is_anchored_at_the_start_of_the_baseline():
    doc = raw(THREE)
    c = content(doc)
    o = c.sized(line(c), 24)
    assert c.font_size(o) == pytest.approx(24)
    n = changed(doc, c, o)
    (a, *_), (b, *_) = ([t for t in trace(doc, k) if t[0] == "A"] for k in (0, n))
    assert a[1:] == pytest.approx(b[1:], abs=0.01)
    c2 = content(doc, n)
    assert sorted(round(c2.font_size(c2.obj(i)), 2) for i in c2.lines) == [12, 12, 24]


def test_line_cut_by_a_clip_becomes_free():
    c = content(raw(b"q 0 100 300 100 re W n BT /helv 12 Tf 20 150 Td (Ala) Tj 0 -30 Td (ma) Tj ET 1 0 0 rg 280 150 40 5 re f Q"))
    o = line(c, 0)                                          # prostokąt jest obcięty: przycięcie musi zostać
    assert not c.cut(o) and not c.cut(o.moved(10, 0)) and c.cut(o.moved(0, 80))
    c = content(raw(b"q 0 100 300 100 re W 0 0 1 rg f 0 g BT /helv 12 Tf 20 150 Td (Ala) Tj ET Q"))
    o = line(c, 0)                                          # ta ścieżka też coś rysuje
    assert not c.cut(o.moved(10, 0)) and c.cut(o.moved(0, 80))


SHARED = b"q 15 90 60 80 re W n BT /helv 12 Tf 20 150 Td (Ala ma) Tj 0 -30 Td (kota) Tj ET Q BT /helv 12 Tf 20 50 Td (nizej) Tj ET"


@pytest.mark.parametrize("cell", [b"15 90 60 80 re W n", b"15 90 60 80 re W* n q 10 80 70 95 re W n", b"15 90 m 75 90 l 75 170 l 15 170 l h W n"])
def test_clip_that_cuts_nothing_else_gives_way(cell):
    doc = raw(SHARED.replace(b"15 90 60 80 re W n", cell).replace(b" Q", b" Q" * (1 + cell.count(b"q "))))
    c = content(doc)
    free = b"BT /helv 12 Tf %b Td (%b) Tj ET BT /helv 12 Tf 20 120 Td (kota) Tj ET BT /helv 12 Tf 20 50 Td (nizej) Tj ET"
    for o, at, text in ((c.retyped(line(c, 0), "Ala ma duzego kota"), b"20 150", b"Ala ma duzego kota"),
                        (line(c, 0).moved(100, 0), b"120 150", b"Ala ma")):
        assert not c.cut(o)
        n = changed(doc, c, o)
        assert doc[n].get_pixmap(dpi=100).samples == raw(free % (at, text))[0].get_pixmap(dpi=100).samples


@pytest.mark.parametrize("other", [b"1 0 0 rg 60 100 40 10 re f", b"/F Do"])
def test_clip_that_cuts_something_else_stays(other):
    doc = raw(SHARED.replace(b"ET Q BT", b"ET " + other + b" Q BT", 1))
    put_xobject(doc, "F", add_stream(doc, "<</Type/XObject/Subtype/Form/BBox[0 0 300 300]>>", b"1 0 0 rg 60 100 40 10 re f"))
    c = content(doc)
    o = c.retyped(line(c, 0), "Ala ma duzego kota")
    assert c.cut(o)
    free = c.lifted(o, draw.Images())                       # sam wiersz, w całości
    assert free.w > 110 and free.center == pytest.approx(o.center, abs=1.0)


def test_narrow_clip_around_a_line_is_not_a_cut():
    c = content(raw(b"q 18 147 90 12 re W n BT /helv 12 Tf 20 150 Td (Ala) Tj ET 1 0 0 rg 60 147 5 5 re f Q"))
    assert not c.cut(line(c, 0).moved(1, 0))


# ---- wpis ----------------------------------------------------------------------------------------------

@pytest.mark.parametrize("new", ["Ala ma psa", "A", "Ala nie ma ani kota, ani psa"])
def test_new_wording(new):
    doc = raw(THREE)
    c = content(doc)
    old = line(c)
    o = c.retyped(old, new)
    assert (o.x, o.y, o.h) == pytest.approx((old.x, old.y, old.h)) and part_matrix(o) == D.IDENTITY and c.text(o) == new
    n = changed(doc, c, o)
    c2 = content(doc, n)
    assert strings(doc, n) == ["Pierwszy wiersz", new, "Trzeci"]
    assert line(c2).w == pytest.approx(o.w, abs=0.05)
    assert [t for t in trace(doc) if t[2] != 150] == [t for t in trace(doc, n) if t[2] != 150]


@pytest.mark.parametrize("cell", [b"q 18 146 24 14 re W* n", b"q 18 146 m 42 146 l 42 160 l 18 160 l h W n", b"q q 1 0 0 1 0 0 cm 18 146 24 14 re W n"])
def test_longer_wording_is_not_cut_by_its_cell(cell):
    body = cell + b" BT /helv 12 Tf 20 150 Td (Ala) Tj ET " + b"Q " * cell.count(b"q ") + b"BT /helv 12 Tf 20 100 Td (nizej) Tj ET"
    doc = raw(body)
    c = content(doc)
    o = c.retyped(line(c, 0), "Ala ma kota")
    assert not c.cut(o)
    n = changed(doc, c, o)
    free = raw(b"BT /helv 12 Tf 20 150 Td (Ala ma kota) Tj ET BT /helv 12 Tf 20 100 Td (nizej) Tj ET")
    assert doc[n].get_pixmap(dpi=100).samples == free[0].get_pixmap(dpi=100).samples


def test_wording_that_still_fits_keeps_its_cell():
    body = b"q 18 146 80 14 re W n BT /helv 12 Tf 20 150 Td (Ala) Tj ET Q"
    c = content(raw(body))
    d = c.delta((c.retyped(line(c, 0), "Ola"),), draw.Images())
    assert all(b"re" in body[:e.start] for e in d.edits)
    assert len(d.edits) == 1


def test_wording_typed_back_changes_nothing():
    c = content(raw(THREE))
    o = line(c)
    assert c.retyped(c.retyped(o, "coś innego"), "Ala ma kota") == o
    moved = o.moved(31.7, -4.1)
    back = c.retyped(c.retyped(moved, "coś innego"), "Ala ma kota")
    assert back.part == o.part and (back.x, back.y, back.w) == pytest.approx((moved.x, moved.y, moved.w))


def test_new_wording_of_a_changed_line():
    doc = raw(THREE)
    c = content(doc)
    o = replace(c.sized(line(c).moved(10, 30), 18), angle=25.0, fill="#FF0000")
    new = c.retyped(o, "Ala ma psa i kota")
    from spinacz.edit.dom import apply
    assert apply(new.matrix(), 0, new.h / 2) == pytest.approx(apply(o.matrix(), 0, o.h / 2))
    n = changed(doc, c, new)
    c2 = content(doc, n)
    got = next(x for x in map(c2.obj, c2.lines) if c2.text(x).startswith("Ala"))
    assert c2.text(got) == "Ala ma psa i kota" and got.angle == pytest.approx(25, abs=0.01) and got.fill == "#FF0000"
    assert (got.x, got.y, got.w, got.h) == pytest.approx((new.x, new.y, new.w, new.h), abs=0.1)


def test_hit_follows_the_new_wording():
    c = content(raw(THREE))
    o = c.retyped(line(c), "Ala ma kota i jeszcze coś")
    assert c.hit(150, 147, 1) is None and c.hit(150, 147, 1, None, (o,)) == o.part.node
    short = c.retyped(line(c), "A")
    assert c.hit(60, 147, 1, None, (short,)) is None and c.hit(24, 147, 1, None, (short,)) == o.part.node


def test_changed_line_as_a_free_object():
    doc = raw(THREE)
    c = content(doc)
    o = c.retyped(line(c), "Ala ma psa")
    img, place = c.sprite([o], draw.Images(), 2.0)
    assert not img.isNull() and place.contains(o.x + 5, o.y + 5)
    images = draw.Images()
    free = c.lifted(o, images)
    assert free.kind == IMAGE and free.center == pytest.approx(o.center, abs=0.1)


# ---- czcionka zastępcza --------------------------------------------------------------------------------

def test_missing_characters_are_written_with_a_similar_font(app):
    doc = raw(THREE)
    c = content(doc)
    o = c.retyped(line(c), "Ala ma żółwia")
    typed = c.typed(o, o.part.text)
    assert dict(typed.foreign).keys() == {"ż", "ł"} and not typed.lost        # ó jest w Helvetice
    assert len(set(dict(typed.foreign).values())) == 1
    n = changed(doc, c, o)
    doc = fitz.open("pdf", doc.tobytes())
    assert strings(doc, n)[1] == "Ala ma żółwia" and "Ala ma żółwia" in doc[n].get_text()
    fonts = {s["font"] for s in doc[n].get_texttrace() if any(chr(ch[0]) == "ż" for ch in s["chars"])}
    assert fonts and "Helvetica" not in fonts
    c2 = content(doc, n)
    assert line(c2).w == pytest.approx(o.w, abs=0.1)
    assert [t for t in trace(doc, 0) if t[2] != 150] == [t for t in trace(doc, n) if t[2] != 150]


def test_one_font_for_all_lines_of_a_page(app):
    doc = raw(THREE)
    c = content(doc)
    n = changed(doc, c, c.retyped(line(c, 0), "Pierwszy wierszż"), c.retyped(line(c, 2), "Trzecił"))
    fonts = [f for f in doc.get_page_fonts(n) if f[3] != "Helvetica"]
    assert len(fonts) == 1 and strings(doc, n) == ["Pierwszy wierszż", "Ala ma kota", "Trzecił"]


def test_characters_that_cannot_be_written(app):
    c = content(raw(THREE))
    o = line(c)
    text = "Ala ma שלום\u0007 kota"
    assert c.writable(o, text) == "Ala ma  kota" and set(c.typed(o, text).lost) == set("שלום\u0007")


def test_resource_with_a_strange_name(app):
    """Nazwa z pliku nie może udawać znacznika czcionki zastępczej."""
    doc = raw(b"BT /@x 12 Tf 20 150 Td (Ala) Tj ET")
    res = int(doc.xref_get_key(doc.page_xref(0), "Resources")[1].split()[0])
    doc.xref_set_key(res, "Font/@x", doc.xref_get_key(res, "Font/helv")[1])
    c = content(doc)
    n = changed(doc, c, c.retyped(line(c, 0), "Olaж"))
    assert strings(doc, n) == ["Olaж"]


def test_font_with_its_own_measure_has_no_substitute(app):
    """Rozmiar takiej czcionki nic nie mówi o wielkości pisma: zastępcza byłaby wielokrotnie za mała."""
    doc = raw(b"BT /T 1 Tf 20 150 Td [(A) -0.4 (B) -0.4 (C)] TJ ET")
    proc = add_stream(doc, "<<>>", b"5 0 0 0 5 7 d1 0 0 5 7 re f")
    x = doc.get_new_xref()
    doc.update_object(x, "<</Type/Font/Subtype/Type3/FontMatrix[1 0 0 1 0 0]/FontBBox[0 0 5 7]/FirstChar 65/LastChar 67/Widths[5 5 5]"
                         f"/Encoding<</Differences[65/A/B/C]>>/CharProcs<</A {proc} 0 R/B {proc} 0 R/C {proc} 0 R>>/Resources<<>>>>")
    res = int(doc.xref_get_key(doc.page_xref(0), "Resources")[1].split()[0])
    doc.xref_set_key(res, "Font/T", f"{x} 0 R")
    c = content(doc)
    o = line(c, 0)
    assert c.text(o) == "ABC"
    typed = c.typed(o, "ABCd")
    assert typed.lost == "d" and not typed.foreign
    n = changed(doc, c, c.retyped(o, "A BC"))
    at = {ch: x for ch, x, _ in trace(doc, n)}
    was = {ch: x for ch, x, _ in trace(doc)}
    assert 1.2 < at["B"] - was["B"] < 4


def test_space_between_words_does_not_stretch_other_characters(app):
    """Kod 32 jednobajtowej czcionki dostaje odstęp między wyrazami, choć w zastępczej to zwykły znak."""
    if "Bahnschrift" not in typeset.families():
        pytest.skip("brak czcionki Bahnschrift")
    pool = typeset.FontPool()
    from spinacz.editor.objects import TEXT
    text = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789"
    o = Obj(TEXT, 0, 0, 900, 30, text=text, font="Bahnschrift", size=12)
    for r in typeset.runs(o):
        for g in r.glyphs:
            pool.of(r.font).use(g[0], "x")
        codes = [c for _, part in pool.of(r.font).parts() for c in part.values()]
        assert len(set(codes)) == len(codes) and all(len(c) == 2 or c != b" " for c in codes)


def test_coloured_pictures_are_not_letters(app):
    if "Segoe UI Emoji" not in QFontDatabase.families():
        pytest.skip("brak czcionki z obrazkami")
    c = content(raw(THREE))
    o = line(c)
    if c.typed(o, "Ala 😀").lost != "😀":
        pytest.skip("inna czcionka ma ten znak bez kolorów")
    assert c.writable(o, "Ala 😀 ma") == "Ala  ma"


@pytest.mark.parametrize("name, want", [("helv", "Arial"), ("tiro", "Times New Roman"), ("cour", "Courier New")])
def test_similar_font(app, name, want):
    if want not in typeset.families():
        pytest.skip(want)
    doc = fitz.open()
    page = doc.new_page(width=300, height=300)
    page.insert_text((20, 100), "abc", fontname=name)
    assert fallback.similar(content(doc).dom.nodes[0].text.font)[0] == want


@pytest.mark.parametrize("name, want", [("ABCDEF+Calibri-Bold", ("Calibri", True, False)), ("TimesNewRomanPS-ItalicMT", ("Times New Roman", False, True)),
                                        ("ArialMT", ("Arial", False, False)), ("XYZABC+Verdana,Bold", ("Verdana", True, False)),
                                        ("SegoeUI-Semibold", ("Segoe UI", False, False))])
def test_family_found_by_the_name(app, name, want):
    if want[0] not in typeset.families():
        pytest.skip(want[0])

    class Font:
        style = (False, False, "Bold" in name, "Italic" in name)
    Font.name = name
    assert fallback.similar(Font)[0] == want[0] and fallback.similar(Font)[1:] == want[1:]


def test_glyph_without_a_shape_is_not_used(app):
    """Znak jest w tabeli kodów, ale jego kształt wycięto z osadzonej czcionki."""
    raw_font = QRawFont.fromFont(typeset.qfont(replace(__import__("spinacz.editor.objects", fromlist=["Obj"]).Obj("text", 0, 0, 1, 1))))
    a, b = raw_font.glyphIndexesForString("ab")
    res = typeset._truetype(raw_font, {a: "a"}, raw_font.unitsPerEm())
    import struct
    objects = list(res.objects)
    objects[4] = typeset._flate(typeset._to_unicode([(struct.pack(">H", a), "a"), (struct.pack(">H", b), "b")]))
    objects[1] = (objects[1][0].replace("/DW 0", "/DW 500"), None)
    res = Res.make("Font", tuple(objects))
    doc = raw(b"BT /helv 12 Tf 20 150 Td (Ala) Tj ET")
    c = content(doc)
    from spinacz.edit.patch import PatchSet
    ps = PatchSet(c.dom)
    ps.set_text(c.dom.nodes[0], [res.name, struct.pack(">H", a)])
    ps.add(res)
    n = apply_delta(doc, 0, ps.delta())
    f = content(doc, n).dom.nodes[0].text.font
    assert f.encode("a") == struct.pack(">H", a) and f.encode("b") is None


# ---- okno ----------------------------------------------------------------------------------------------

def test_select_move_and_delete(editor, tmp_path):
    e = opened(editor, tmp_path, raw(THREE))
    e.click(50, 147)
    (o,) = e.v.selected()
    assert o.part.kind == D.TEXT and e.d.props.title.text() == "Tekst" and not e.d.props.line_box.isHidden()
    assert e.d.props.line_font.text() == "Helvetica" and e.d.props.btn_edit.isEnabled()
    assert e.d.props.figure_box.isHidden() and e.d.props.text_box.isHidden()
    e.drag((50, 147), (60, 160), (80, 177))
    (moved,) = e.objs
    assert [round(v) for v in part_matrix(moved)[4:]] == [30, 30]
    e.key(Qt.Key_Delete)
    doc, n = result(e)
    assert strings(doc, n) == ["Pierwszy wiersz", "Trzeci"]


def test_panel_changes_size_and_colour(editor, tmp_path):
    e = opened(editor, tmp_path, raw(THREE))
    e.click(50, 147)
    e.d.props.line_size.setEditText("24")
    e.d.props.line_size.lineEdit().setModified(True)
    e.d.props.line_size.lineEdit().editingFinished.emit()
    e.d.props.line_fill._pick("#0000FF")
    e.d.props.opacity.setValue(50)
    (o,) = e.objs
    assert e.v.content.font_size(o) == pytest.approx(24) and (o.fill, o.opacity) == ("#0000FF", 0.5)
    assert e.d.props.line_size.currentText() == "24"
    doc, n = result(e)
    c = content(doc, n)
    (found,) = [x for x in map(c.obj, c.lines) if c.text(x) == "Ala ma kota"]
    assert (found.fill, round(found.opacity, 2)) == ("#0000FF", 0.5) and c.font_size(found) == pytest.approx(24)


def test_typing_in_place(editor, tmp_path, said):
    e = opened(editor, tmp_path, raw(THREE))
    e.click(50, 147)
    e.key(Qt.Key_Return)
    assert e.v.editing and e.v.look is not None and e.v._cover is not None and e.v._item.toPlainText() == "Ala ma kota"
    e.type("Ala ma psa")
    assert e.v.selected()[0].part.text == "Ala ma psa"
    e.key(Qt.Key_Return)
    assert not e.v.editing and e.v.look is None and e.v._cover is None
    (o,) = e.objs
    assert o.part.text == "Ala ma psa" and e.v.selection == (o.id,)
    e.d.undo()
    assert e.objs == ()
    e.d.redo()
    doc, n = result(e)
    assert strings(doc, n) == ["Pierwszy wiersz", "Ala ma psa", "Trzeci"] and not said


def test_typing_without_a_change_leaves_no_step(editor, tmp_path):
    e = opened(editor, tmp_path, raw(THREE))
    e.click(50, 147)
    e.key(Qt.Key_F2)
    e.type("x")
    e.key(Qt.Key_Z, Qt.ControlModifier)
    e.v.finish_text()
    e.click(50, 147)
    e.key(Qt.Key_F2)
    e.key(Qt.Key_Escape)
    assert not e.d.session.can_undo or e.objs == ()


def test_line_without_text_is_removed(editor, tmp_path):
    e = opened(editor, tmp_path, raw(THREE))
    e.click(50, 147)
    e.key(Qt.Key_F2)
    e.key(Qt.Key_Delete)
    e.key(Qt.Key_Escape)
    (o,) = e.objs
    assert o.part.removed and e.v.selection == ()


def test_pasted_lines_become_one(editor, tmp_path, clip):
    e = opened(editor, tmp_path, raw(THREE))
    e.click(50, 147)
    e.key(Qt.Key_F2)
    e.v._item.insert("jeden\r\ndwa\ttrzy")
    assert e.v._item.toPlainText() == "jeden dwa    trzy"
    e.v.finish_text()
    assert e.objs[0].part.text == "jeden dwa    trzy"


@pytest.mark.parametrize("what, want", [
    ("Ala\u2028ma", "Ala ma"), ("Ala\u2029ma", "Ala ma"), ("Ala\u2009ma", "Ala ma"), ("Ala\x85ma", "Ala ma"), ("Ala\u202fma", "Ala ma"),
    ("A\u200bla\ufeff", "Ala"), ("Ala\xa0ma", "Ala\xa0ma"),
])
def test_every_kind_of_space(editor, tmp_path, said, what, want):
    e = opened(editor, tmp_path, raw(THREE))
    e.click(50, 147)
    e.key(Qt.Key_F2)
    e.v._item.insert(what)
    e.v.finish_text()
    assert e.objs[0].part.text == want and not said


def test_wording_has_a_limit(editor, tmp_path):
    from spinacz.editor.canvas import MAX_LINE
    e = opened(editor, tmp_path, raw(THREE))
    e.click(50, 147)
    e.key(Qt.Key_F2)
    e.v._item.insert("漢字" * 3000)
    assert len(e.v._item.toPlainText()) == MAX_LINE
    e.v._item.insert("x")
    assert len(e.v._item.toPlainText()) == MAX_LINE
    e.key(Qt.Key_A, Qt.ControlModifier)
    e.v._item.insert("krotko")
    assert e.v._item.toPlainText() == "krotko"


def test_only_characters_that_cannot_be_written(editor, tmp_path, said):
    """Wiersza nie usuwa się dlatego, że nowego wpisu nie da się zapisać."""
    e = opened(editor, tmp_path, raw(THREE))
    e.click(50, 147)
    e.key(Qt.Key_F2)
    e.v._item.insert("مرحبا")
    e.v.finish_text()
    assert settle(lambda: bool(said)) and "م" in said[0] and e.objs == ()
    e.d.accept()
    assert not e.d.result_pages


def test_button_while_the_field_is_empty(editor, tmp_path):
    e = opened(editor, tmp_path, raw(THREE))
    e.click(50, 147)
    e.key(Qt.Key_F2)
    e.key(Qt.Key_Delete)
    e.d._command("edit")
    assert e.objs[0].part.removed and not e.v.editing


def test_size_of_lines_of_which_one_has_none(editor, tmp_path):
    doc = raw(b"BT /helv 12 Tf 20 150 Td (Ala) Tj ET BT /V 12 Tf 200 200 Td <00410042> Tj ET")
    cm = add_stream(doc, "<<>>", b"1 begincodespacerange <0000><ffff> endcodespacerange 2 beginbfchar <0041><0041> <0042><0042> endbfchar")
    x = doc.get_new_xref()
    doc.update_object(x, f"<</Type/Font/Subtype/Type0/BaseFont/Arial/Encoding/Identity-V/ToUnicode {cm} 0 R/DescendantFonts[<</Type/Font"
                         "/Subtype/CIDFontType2/BaseFont/Arial/CIDSystemInfo<</Registry(Adobe)/Ordering(Identity)/Supplement 0>>"
                         "/FontDescriptor<</Type/FontDescriptor/FontName/Arial/Flags 4>>>>]>>")
    doc.xref_set_key(int(doc.xref_get_key(doc.page_xref(0), "Resources")[1].split()[0]), "Font/V", f"{x} 0 R")
    e = opened(editor, tmp_path, doc)
    c = e.v.content
    o = next(o for o in map(c.obj, c.lines) if not c.font_size(o))
    assert c.sized(o, 24) == o
    e.v.select([id_of(i) for i in c.lines])
    assert e.d.props.line_size.isHidden()


@pytest.mark.parametrize("sheet", [
    b"1 1 1 rg 0 0 300 300 re f", b"1 1 1 rg 0 0 300 300 re f*", b"0 0 0 0 k 0 0 300 300 re f", b"1 1 1 rg 1 1 1 RG 0 0 300 300 re B",
    b"/DeviceGray cs 1 sc 0 0 300 300 re f", b"1 g 0 0 300 150 re f 0 150 300 150 re f", b"1 g 1 G 0 0 300 300 re b*",
])
def test_added_object_under_a_white_sheet(editor, tmp_path, said, sheet):
    e = opened(editor, tmp_path, raw(sheet + b" 0 g BT /helv 12 Tf 20 150 Td (Ala) Tj ET"))
    e.v.set_tool("select")
    e.v.add(Obj(RECT, 10, 100, 100, 100, id=77, fill="#FF0000", stroke=""))
    e.d._command("back")
    doc, n = result(e)
    pm = doc[n].get_pixmap(dpi=144)
    assert pm.pixel(200, 320) == (255, 0, 0) and min(sum(pm.pixel(x, 2 * 147)) for x in range(40, 80)) < 100 and not said


def test_panel_says_which_font_writes_the_missing_characters(editor, tmp_path):
    e = opened(editor, tmp_path, raw(THREE))
    e.click(50, 147)
    e.key(Qt.Key_F2)
    e.type("Ala ")
    assert e.d.props.line_note.isHidden()
    e.v._item.insert("żółw")
    note = e.d.props.line_note
    assert not note.isHidden() and "ż ł" in note.text()
    e.key(Qt.Key_Return)
    assert "ż ł" in note.text()
    e.click(50, 97)
    assert note.isHidden()


def test_characters_that_do_not_fit_are_named(editor, tmp_path, said):
    e = opened(editor, tmp_path, raw(THREE))
    e.click(50, 147)
    e.key(Qt.Key_F2)
    e.v._item.insert("Ala שלום")
    assert "ש" in e.d.props.line_note.text()
    e.key(Qt.Key_Return)
    assert settle(lambda: bool(said)) and "ש" in said[0] and e.objs[0].part.text.strip() == "Ala"


def test_line_that_cannot_be_typed(editor, tmp_path, said):
    e = opened(editor, tmp_path, raw(b"BT /helv 12 Tf -1 0 0 1 100 150 Tm (Ala ma) Tj ET"))
    e.click(80, 147)
    assert len(e.v.selection) == 1 and not e.d.props.btn_edit.isEnabled()
    e.key(Qt.Key_F2)
    assert settle(lambda: bool(said)) and not e.v.editing


def test_look_while_typing(editor, tmp_path):
    """Kolor wybrany w trakcie pisania dotyczy następnych liter, rozmiar – całości; pisze się dalej."""
    e = opened(editor, tmp_path, raw(THREE))
    e.click(50, 147)
    e.key(Qt.Key_F2)
    e.type("abc")
    e.d.props.line_fill._pick("#FF0000")
    e.d.props.line_size.setEditText("20")
    e.d.props.line_size.lineEdit().setModified(True)
    e.d.props.line_size.lineEdit().editingFinished.emit()
    assert e.v.editing
    e.type("d")
    e.v.finish_text()
    (o,) = e.objs
    assert (o.part.text, o.fill, o.part.inks) == ("abcd", "#000000", ((3, ""), (1, "#FF0000"))) and e.v.content.font_size(o) == pytest.approx(20)


def test_only_corners_and_proportions(editor, tmp_path):
    e = opened(editor, tmp_path, raw(THREE))
    e.click(50, 147)
    (o,) = e.v.selected()
    assert set(e.v._handles(o, e.v._to_view())) <= {0, 2, 4, 6}
    new = e.v._resized(o, 4, o.x + o.w * 2, o.y + o.h * 2, Qt.ShiftModifier)
    assert new.w / o.w == pytest.approx(new.h / o.h)


def test_copied_line_is_also_text(editor, tmp_path, clip):
    e = opened(editor, tmp_path, raw(THREE))
    e.click(50, 147)
    assert e.d.copy()
    assert clip.mimeData().text() == "Ala ma kota" if hasattr(clip, "mimeData") else True
    e.d.paste()
    assert [o.kind for o in e.objs] == [IMAGE]


def test_band_selects_lines(editor, tmp_path):
    e = opened(editor, tmp_path, raw(THREE))
    e.drag((5, 80), (100, 120), (190, 215))
    assert len(e.v.selection) == 3 and not e.d.props.line_box.isHidden() and not e.d.props.btn_edit.isEnabled()
    e.d.props.line_fill._pick("#00FF00")
    assert len(e.objs) == 3
    doc, n = result(e)
    c = content(doc, n)
    assert {c.obj(i).fill for i in c.lines} == {"#00FF00"}


def test_typing_ends_when_the_page_changes(editor, tmp_path):
    e = opened(editor, tmp_path, raw(THREE, pages=2))
    e.click(50, 147)
    e.key(Qt.Key_F2)
    e.type("nowy")
    e.d._navigate(1)
    assert not e.v.editing
    e.d._navigate(-1)
    assert e.objs[0].part.text == "nowy"


def test_undo_while_typing_takes_back_the_whole_line(editor, tmp_path):
    e = opened(editor, tmp_path, raw(THREE))
    e.click(50, 147)
    e.key(Qt.Key_F2)
    e.type("nowy")
    e.d.undo()
    assert not e.v.editing and e.objs == ()


def test_line_returns_to_the_original(editor, tmp_path):
    e = opened(editor, tmp_path, raw(THREE))
    e.click(50, 147)
    e.key(Qt.Key_F2)
    e.type("nowy")
    e.v.finish_text()
    e.drag((30, 147), (40, 160), (60, 170))
    assert e.objs
    e.d._command("restore")
    assert e.objs == ()


def test_double_click_puts_the_cursor_there(editor, tmp_path):
    e = opened(editor, tmp_path, raw(THREE))
    e.click(50, 147)
    e.click(50, 147)
    e.mouse("double", 20.5, 147)
    c = e.v._item.textCursor()
    assert c.position() == 0 and not c.hasSelection()
    e.v.finish_text()
    assert e.objs == ()


def test_rest_of_the_page_is_untouched(editor, tmp_path):
    """Punkt po punkcie: poza poprawionym wierszem nic się nie zmienia."""
    e = opened(editor, tmp_path, raw(THREE))
    e.click(50, 147)
    e.key(Qt.Key_F2)
    e.type("Ola ma psa")
    e.v.finish_text()
    doc, n = result(e)
    for y0, y1 in ((0, 137), (156, 300)):
        a, b = (doc[k].get_pixmap(dpi=150, clip=fitz.Rect(0, y0, 300, y1)).samples for k in (0, n))
        assert a == b
    assert differing(doc, 0, n) > 0


def test_old_wording_does_not_stay_in_the_structure(editor, tmp_path):
    """Drzewo struktury (czytniki ekranu) też powtarza tekst; zapis go nie przenosi."""
    from spinacz.pdfcore import build_document
    doc = raw(b"/P <</MCID 0>> BDC BT /helv 12 Tf 20 150 Td (Ala ma kota) Tj ET EMC")
    root, se, tree = (doc.get_new_xref() for _ in range(3))
    doc.update_object(se, f"<</Type/StructElem/S/P/P {root} 0 R/Pg {doc.page_xref(0)} 0 R/K 0/ActualText(Ala ma kota)>>")
    doc.update_object(tree, f"<</Nums[0 [{se} 0 R]]>>")
    doc.update_object(root, f"<</Type/StructTreeRoot/K[{se} 0 R]/ParentTree {tree} 0 R>>")
    doc.xref_set_key(doc.pdf_catalog(), "StructTreeRoot", f"{root} 0 R")
    doc.xref_set_key(doc.page_xref(0), "StructParents", "0")
    e = opened(editor, tmp_path, doc)
    e.click(50, 147)
    e.key(Qt.Key_F2)
    e.type("Ola ma psa")
    e.key(Qt.Key_Return)
    assert "kota" in doc.xref_object(se)
    _, n = result(e)
    out = build_document([replace(e.d.item, page=n)], {s.sid: s for s in e.d.ws.sources})
    data = out.tobytes(garbage=4, expand=255, deflate=False)
    assert b"kota" not in data and b"StructTreeRoot" not in data
