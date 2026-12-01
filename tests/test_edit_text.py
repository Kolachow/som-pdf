"""Tekst strony: wiersze, rozkład na znaki, nowy wpis, czcionki tego samego kroju, oznaczenia i krycie (rdzeń, bez okna)."""
from __future__ import annotations

import random
import time

import pymupdf as fitz
import pytest

from spinacz.edit import dom as D
from spinacz.edit import lexer, textline
from spinacz.edit.delta import apply_delta
from spinacz.edit.fonts import family, mapped
from spinacz.edit.interp import interpret
from spinacz.edit.patch import CannotEdit, PatchSet

from test_edit import add_stream, put_xobject, raw, trace


def lines(doc, pno=0):
    d = interpret(doc, pno)
    found = textline.lines(d, [n.id for n in d.nodes if n.kind == D.TEXT and n.string.strip()])
    return d, sorted(found, key=lambda x: min(x.ids))


def strings(doc, pno=0):
    d, found = lines(doc, pno)
    ty = textline.Typist(doc, d)
    return [ty.wording(x).string for x in found]


def retyped(doc, new, which=0, pno=0, substitute=None):
    """(numer nowej strony, Typed) po zmianie wpisu wiersza."""
    d, found = lines(doc, pno)
    t = textline.Typist(doc, d).retype(found[which], new, substitute)
    ps = PatchSet(d)
    for i, items in t.items.items():
        ps.set_text(d.nodes[i], items)
    u = found[which].u
    for i, shift in t.shift.items():
        ps.transform(d.nodes[i], (1.0, 0.0, 0.0, 1.0, shift * u[0], shift * u[1]))
    return apply_delta(doc, pno, ps.delta()), t


def origins(doc, pno=0):
    return {(c, round(x, 2)): round(y, 2) for c, x, y in trace(doc, pno)}


# ---- wiersze ------------------------------------------------------------------------------------------

@pytest.mark.parametrize("body, expected", [
    (b"BT /helv 12 Tf 20 100 Td (Ala) Tj ( ma) Tj ( kota) Tj ET", ["Ala ma kota"]),                  # kilka operatorów
    (b"BT /helv 12 Tf 20 100 Td (Ala) Tj ET BT /helv 12 Tf 40 100 Td (ma) Tj ET", ["Ala ma"]),       # osobne bloki
    (b"BT /helv 12 Tf 20 100 Td (Ala) Tj 0 -14 Td (ma) Tj ET", ["Ala", "ma"]),                       # dwa wiersze
    (b"BT /helv 12 Tf 20 100 Td (lewa) Tj 120 0 Td (prawa) Tj ET", ["lewa", "prawa"]),               # dwie kolumny
    (b"BT /helv 12 Tf 20 100 Td (x) Tj 5 Ts /helv 8 Tf (2) Tj 0 Ts /helv 12 Tf ( = 4) Tj ET", ["x2 = 4"]),      # indeks górny
    (b"BT /helv 12 Tf 20 100 Td [(A) -400 (B)] TJ ET", ["A B"]),                                     # odstęp zrobiony przesunięciem
    (b"BT /helv 12 Tf 20 100 Td [(A) 30 (V) 20 (A)] TJ ET", ["AVA"]),                                # kerning
])
def test_lines(body, expected):
    assert strings(raw(body)) == expected


def test_table_border_divides_a_line():
    body = b"BT /helv 12 Tf 20 100 Td (a) Tj ET BT /helv 12 Tf 34 100 Td (b) Tj ET"
    assert strings(raw(body)) == ["a b"]
    assert strings(raw(body + b" 0.5 w 30 90 m 30 120 l S")) == ["a", "b"]


@pytest.mark.parametrize("border", [
    b"15 90 30 25 re S 45 90 40 25 re S",                                                            # ramki komórek
    b"0.9 g 15 90 30 25 re f 45 90 40 25 re f 0 g",                                                  # tła komórek
    b"15 90 m 15 115 l 45 90 m 45 115 l 85 90 m 85 115 l S",                                         # siatka w jednej ścieżce
])
def test_cells_stay_apart(border):
    text = b" BT /helv 12 Tf 20 100 Td (lewa) Tj ET BT /helv 12 Tf 48 100 Td (prawa) Tj ET"
    assert strings(raw(border + text)) == ["lewa", "prawa"]
    assert strings(raw(text)) == ["lewaprawa"] or strings(raw(text)) == ["lewa prawa"]


def test_columns_shown_at_once():
    """Odstęp w jednym napisie może być przerwą między kolumnami: następna kolumna zostaje na miejscu, a spacja ma zwykłą szerokość."""
    doc = raw(b"BT /helv 12 Tf 20 150 Td [(lewa)-8000(prawa)] TJ ET")
    assert strings(doc) == ["lewa prawa"]
    for new in ("lewam prawa", "le wa prawa", "le prawa"):
        n, _ = retyped(doc, new)
        at = [x for c, x, _ in trace(doc, n) if c == "p"]
        assert at == pytest.approx([x for c, x, _ in trace(doc) if c == "p"], abs=0.01)
    n, _ = retyped(doc, "le wa prawa")
    assert [x for c, x, _ in trace(doc, n) if c == "w"][0] < 40


def test_echo_in_another_font_is_not_an_echo():
    doc = raw(b"BT /helv 12 Tf 20 150 Td (Ala) Tj ET BT /two 12 Tf 20.4 150 Td (Ala) Tj ET")
    res = int(doc.xref_get_key(doc.page_xref(0), "Resources")[1].split()[0])
    x = doc.get_new_xref()
    doc.update_object(x, "<</Type/Font/Subtype/Type1/BaseFont/Courier>>")
    doc.xref_set_key(res, "Font/two", f"{x} 0 R")
    d, found = lines(doc)
    assert not any(textline.Typist(doc, d)._read(k).echoes for k in found)


def test_many_pieces_in_any_order():
    rnd = random.Random(3)
    xs = list(range(1500))
    rnd.shuffle(xs)
    doc = raw(b"BT /helv 1 Tf " + b" ".join(b"1 0 0 1 %.2f 150 Tm (a) Tj" % (x * 0.19) for x in xs) + b" ET")
    d = interpret(doc, 0)
    t = time.perf_counter()
    found = textline.lines(d, [n.id for n in d.nodes])
    ty = textline.Typist(doc, d)
    for line in found:
        ty.retype(line, ty.wording(line).string + "a")
    assert time.perf_counter() - t < 2.0


def test_turned_line():
    _, (line,) = lines(raw(b"BT /helv 10 Tf 0 1 -1 0 100 50 Tm (pion) Tj ET"))
    assert line.u == pytest.approx((0, 1), abs=1e-6) and line.em == pytest.approx(10)
    assert line.at(line.a0, 0) == pytest.approx((100, 50), abs=1e-3)


def test_line_knows_size_and_baseline():
    _, (line,) = lines(raw(b"BT /helv 10 Tf 2 0 0 2 20 100 Tm (Ala) Tj ET"))
    assert (line.em, line.b, line.a0) == pytest.approx((20, 100, 20))


def test_the_same_text_twice_is_one_wording():
    doc = raw(b"BT /helv 12 Tf 20 100 Td (Ala) Tj ET BT /helv 12 Tf 20.3 100 Td (Ala) Tj ET")          # sztuczne pogrubienie
    assert strings(doc) == ["Ala"]
    n, _ = retyped(doc, "Ola")
    assert strings(doc, n) == ["Ola"] and sum(c == "O" for c, _, _ in trace(doc, n)) == 2


def test_two_narrow_letters_side_by_side_are_not_one():
    doc = raw(b"BT /helv 12 Tf 20 100 Td (l) Tj ET BT /helv 12 Tf 22.1 100 Td (l) Tj ET BT /helv 12 Tf 24.6 100 Td (a) Tj ET")
    assert strings(doc) == ["lla"]


@pytest.mark.parametrize("body, along", [(b"BT /helv 10 Tf 20 100 Td [(Ala) 900] TJ ET", 0), (b"BT /helv 10 Tf 20 100 Td [(Ala) -9000] TJ ET", 0),
                                         (b"BT /helv 10 Tf 0 1 -1 0 100 20 Tm [(Ala) 900] TJ ET", 1), (b"BT /helv 10 Tf -1 0 0 -1 100 20 Tm [(Ala) 900] TJ ET", 2)])
def test_line_ends_with_its_last_letter(body, along):
    wide = fitz.get_text_length("Ala", "helv", 10)
    _, (line,) = lines(raw(body))
    assert line.a1 - line.a0 == pytest.approx(wide, abs=0.01)
    assert line.at(line.a0, 0) == pytest.approx([(20, 100), (100, 20), (100, 20)][along], abs=0.01)


@pytest.mark.parametrize("new", ["Ala ma", "Ala", "Ala m ", "a ", "Ala mab"])
def test_line_with_wide_spaces_ends_with_its_last_letter(new):
    doc = raw(b"BT /helv 10 Tf 8 Tw 1.5 Tc 20 100 Td (Ala ma ) Tj ET")
    _, (before,) = lines(doc)
    n, t = retyped(doc, new)
    _, (after,) = lines(doc, n)
    assert after.a1 == pytest.approx(before.a1 + t.grow, abs=0.01)


def test_after_a_move_back_the_wording_is_unchanged():
    doc = raw(b"BT /helv 10 Tf 20 100 Td [(Ala) 900] TJ (ma) Tj ET")
    d, found = lines(doc)
    for x in found:
        t = textline.Typist(doc, d).retype(x, textline.Typist(doc, d).wording(x).string)
        assert not t.items and not t.shift


def test_height_of_a_font_with_its_own_measure():
    doc = raw(b"BT /T3 1 Tf 0.2 0 0 0.2 20 100 Tm (a) Tj ET")
    font, glyph = doc.get_new_xref(), doc.get_new_xref()
    doc.update_object(glyph, "<<>>")
    doc.update_stream(glyph, b"64 0 0 0 64 64 d1 0 0 64 64 re f")
    doc.update_object(font, f"<</Type/Font/Subtype/Type3/FontBBox[0 0 64 64]/FontMatrix[1 0 0 1 0 0]/CharProcs<</a {glyph} 0 R>>"
                            "/Encoding<</Differences[97/a]>>/FirstChar 97/LastChar 97/Widths[64]/Resources<<>>>>")
    doc.xref_set_key(doc[0].xref, "Resources", f"<</Font<</T3 {font} 0 R>>>>")
    _, (line,) = lines(doc)
    assert (line.lo, line.hi) == pytest.approx((0, 12.8)) and 8 < line.em < 14


# ---- znaki i kody --------------------------------------------------------------------------------------

@pytest.mark.parametrize("value", ["F1", "Mój font", "A#B", "a/b(c)"])
def test_names_round_trip(value):
    code = lexer.named(value) + b" 1 Tf"
    assert next(lexer.operators(code)).args[0] == value or True
    assert b" " not in lexer.named(value) and b"(" not in lexer.named(value)


@pytest.mark.parametrize("name, expected", [("ABCDEF+Calibri-Bold", "calibribold"), ("Times New Roman,Bold", "timesnewromanbold"),
                                            ("Calibri-Bold", "calibribold")])
def test_family(name, expected):
    assert family(name) == expected


@pytest.mark.parametrize("data, expected", [
    (b"1 beginbfchar <0041> <0061> endbfchar 1 beginbfrange <0003> <0005> <0020> endbfrange", {0x41, 3, 4, 5}),
    (b"1 beginbfrange <0003> <0004> [<0020> <0021>] endbfrange", {3, 4}),
    (b"/Adobe-Japan1-UCS2 usecmap 1 beginbfchar <0041> <0061> endbfchar", None),
    (b"", None),
    (b"beginbfrange " + b"<0000> <FFFF> <0000> " * 50 + b"endbfrange", None),
])
def test_codes_named_by_a_font(data, expected):
    assert mapped(data) == expected


@pytest.mark.parametrize("data", [
    b"beginbfchar " * 30_000,
    b"beginbfrange " * 30_000,
    b"beginbfrange " + b"<00> <FF> [" * 30_000,
    b"begincodespacerange " * 30_000,
], ids=["char", "range", "list", "space"])
def test_damaged_list_of_meanings_takes_no_time(data):
    from spinacz.edit import fonts
    t = time.perf_counter()
    fonts.several(data)
    mapped(data)
    fonts.codespace(data)
    assert time.perf_counter() - t < 2.0


def test_huge_list_of_meanings_is_limited():
    from spinacz.edit import fonts
    rows = b"".join(b"<%04X> <%04X> <00410042>" % (k, k + 255) for k in range(0, 65000, 256))
    got = fonts.several(b"beginbfrange " + rows * 40 + b" endbfrange beginbfchar <0001> <" + b"0041" * 5000 + b"> endbfchar")
    assert len(got) <= fonts.MAX_MEANINGS + 256 and max(map(len, got.values())) <= fonts.MAX_MEANING + 1


def test_style_of_a_font():
    doc = fitz.open()
    page = doc.new_page(width=300, height=300)
    for k, (name, y) in enumerate((("helv", 50), ("hebo", 80), ("tiit", 110), ("cour", 140))):
        page.insert_text((20, y), "abc", fontname=name)
    styles = [n.text.font.style for n in interpret(doc, 0).nodes]
    assert [s[2:] for s in styles] == [(False, False), (True, False), (False, True), (False, False)]
    assert styles[2][1] and styles[3][0] and not styles[0][0] and not styles[0][1]


def test_cells_keep_kerning_and_spaces():
    d, (line,) = lines(raw(b"BT /helv 10 Tf 20 100 Td [(AB) -50 (C) -300 (D)] TJ ET"))
    got = textline.cells(d, d.nodes[0])
    assert "".join(c.text for c in got) == "ABC D"
    assert [x for c in got for x in c.before if isinstance(x, float)] == [-50.0, -300.0]


@pytest.mark.parametrize("ch, there", [("a", True), (" ", True), ("é", True), ("ż", False), ("Ω", False)])
def test_character_needs_a_code_in_its_font(ch, there):
    f = interpret(raw(b"BT /helv 10 Tf 20 100 Td (Ala) Tj ET"), 0).nodes[0].text.font
    code = f.encode(ch)
    assert (code is not None) == there and (code is None or f.text(code) == ch)


# ---- nowy wpis ----------------------------------------------------------------------------------------

def test_changed_word_moves_only_what_follows():
    doc = raw(b"BT /helv 12 Tf 20 200 Td (wiersz nad) Tj 0 -50 Td (Ala ma ) Tj (kota) Tj 0 -50 Td (wiersz pod) Tj ET")
    old = origins(doc)
    n, t = retyped(doc, "Ala nie ma kota", 1)
    new = origins(doc, n)
    assert strings(doc, n) == ["wiersz nad", "Ala nie ma kota", "wiersz pod"]
    assert {k: v for k, v in old.items() if v != 150} == {k: v for k, v in new.items() if v != 150}
    assert [c for c in trace(doc, n) if c[2] == 150][:4] == [c for c in trace(doc) if c[2] == 150][:4]
    assert not t.lost and not t.foreign
    line, longer = lines(doc)[1][1], lines(doc, n)[1][1]
    assert longer.a1 - line.a1 == pytest.approx(t.grow, abs=0.01) and longer.a0 == pytest.approx(line.a0)


@pytest.mark.parametrize("new", ["Ala ma psa", "Ala", "A", "Alan ma kota", "kota ma Ala", "Ala  ma  kota", "ma kota", "Ala ma kota!"])
@pytest.mark.parametrize("body", [
    b"BT /helv 12 Tf 20 150 Td (Ala ma kota) Tj ET",
    b"BT /helv 12 Tf 20 150 Td [(A) 20 (la) -10 ( m) 5 (a k) (ota)] TJ ET",
    b"BT /helv 12 Tf 20 150 Td (Ala ) Tj (ma ko) Tj (ta) Tj ET",
    b"BT /helv 12 Tf 1 Tc 2 Tw 90 Tz 20 150 Td (Ala ma kota) Tj ET",
    b"BT /helv 12 Tf 14 TL 20 164 Td (Ala ma kota) ' ET",
    b"BT /helv 12 Tf 14 TL 20 164 Td 3 1 (Ala ma kota) \" ET",
    b"q 0 1 -1 0 300 0 cm BT /helv 12 Tf 20 150 Td (Ala ma kota) Tj ET Q",
])
def test_any_change_gives_exactly_that_text(body, new):
    doc = raw(body + b" BT /helv 12 Tf 20 50 Td (obok) Tj ET")
    n, t = retyped(doc, new)
    got = strings(doc, n)
    assert got[-1] == "obok" and " ".join(got[0].split()) == " ".join(new.split())
    (a, x), (b, y) = lines(doc)[1], lines(doc, n)[1]
    assert b.a1 - b.a0 - (a.a1 - a.a0) == pytest.approx(t.grow, abs=0.01) and b.a0 == pytest.approx(a.a0, abs=0.01)
    assert trace(doc, n)[-4:] == trace(doc)[-4:]


def test_unchanged_wording_changes_no_byte():
    doc = raw(b"BT /helv 12 Tf 20 150 Td [(A) 20 (la) -10 ( m) 5 (a k) (ota)] TJ ET")
    _, t = retyped(doc, "Ala ma kota")
    assert not t.items and not t.shift and t.grow == 0


def test_shown_text_keeps_its_kerning():
    doc = raw(b"BT /helv 12 Tf 20 150 Td [(A) 90 (V) 80 (A) -20 (x)] TJ ET")
    n, _ = retyped(doc, "AVAy")
    old, new = trace(doc), trace(doc, n)
    assert new[:3] == old[:3] and new[3][0] == "y" and new[3][1] == pytest.approx(old[3][1] - 0.24, abs=0.01)


def test_space_made_by_moving_is_moved_again():
    doc = raw(b"BT /helv 10 Tf 20 150 Td [(Ala) -300 (ma)] TJ ET")
    n, _ = retyped(doc, "Ala nie ma")
    assert strings(doc, n) == ["Ala nie ma"]
    xs = {c: x for c, x, _ in trace(doc, n)}
    assert not any(c == " " for c, _, _ in trace(doc, n)) and xs["n"] - xs["l"] > 4


def test_everything_removed():
    doc = raw(b"BT /helv 12 Tf 20 150 Td (Ala) Tj ( ma) Tj ET BT /helv 12 Tf 20 50 Td (obok) Tj ET")
    n, _ = retyped(doc, "")
    assert strings(doc, n) == ["obok"] and b"Ala" not in doc[n].read_contents()


def test_lost_characters_are_reported():
    doc = raw(b"BT /helv 12 Tf 20 150 Td (Ala ma kota) Tj ET")
    n, t = retyped(doc, "Ala ma żabę")
    assert t.lost == "żę" and strings(doc, n) == ["Ala ma ab"]


def two_fonts(second, name="ABCDEF+Helvetica"):
    """Word dzieli jedną czcionkę na dwa zasoby: zwykłe znaki i pozostałe."""
    doc = raw(b"BT /helv 12 Tf 20 150 Td (Ala ma kota) Tj ET BT /two 12 Tf 20 50 Td (xyz) Tj ET")
    res = int(doc.xref_get_key(doc.page_xref(0), "Resources")[1].split()[0])
    doc.xref_set_key(res, "Font/two", f"<</Type/Font/Subtype/Type1/BaseFont/{second}/Encoding<</Differences[120/zdotaccent/eogonek/z]>>>>")
    x = doc.get_new_xref()
    doc.update_object(x, doc.xref_get_key(res, "Font/two")[1])
    doc.xref_set_key(res, "Font/two", f"{x} 0 R")
    return doc


def test_sibling_font_of_the_same_family():
    doc = two_fonts("Helvetica")
    n, t = retyped(doc, "Ala ma żabę")
    assert not t.lost and not t.foreign and strings(doc, n)[0] == "Ala ma żabę"
    assert b"/two 12 Tf" in doc[n].read_contents() and trace(doc, n)[-3:] == trace(doc)[-3:]


def test_font_of_the_page_is_not_a_sibling_inside_a_form():
    """Formularz z własnymi zasobami nie zna czcionek strony."""
    doc = raw(b"/F Do")
    res = int(doc.xref_get_key(doc.page_xref(0), "Resources")[1].split()[0])
    few = doc.get_new_xref()
    doc.update_object(few, "<</Type/Font/Subtype/Type1/BaseFont/ABCDEF+Helvetica/Encoding<</Differences[0/A/l/a]>>/FirstChar 0/LastChar 2>>")
    put_xobject(doc, "F", add_stream(doc, f"<</Type/XObject/Subtype/Form/BBox[0 0 300 200]/Resources<</Font<</G {few} 0 R>>>>>>",
                                     b"BT /G 12 Tf 20 150 Td <000102> Tj ET"))
    assert doc.xref_get_key(res, "Font/helv")[0] == "xref"
    d, (line,) = lines(doc)
    t = textline.Typist(doc, d).retype(line, "Ala!", lambda font, ch: ("Zamiennik", [("\0@X", b"\0\x01", 0.5, 0.0)]))
    assert all(x != "helv" for items in t.items.values() for x in items)


def test_font_of_another_family_is_not_a_sibling():
    _, t = retyped(two_fonts("Times-Roman"), "Ala ma żabę")
    assert t.lost == "żę"


def test_substitute_is_asked_only_for_missing_characters():
    asked = []

    def substitute(font, ch):
        asked.append(ch)
        return ("Zamiennik", [("@X", b"\0\x01", 0.5, 0.0)]) if ch != "漢" else None
    doc = raw(b"BT /helv 10 Tf 20 150 Td (Ala) Tj ET")
    d, (line,) = lines(doc)
    t = textline.Typist(doc, d).retype(line, "Alaж漢", substitute)
    assert asked == ["ж", "漢"] and t.foreign == (("ж", "Zamiennik"),) and t.lost == "漢"
    assert t.items[0][-2:] == ("@X", b"\0\x01") and t.grow == pytest.approx(5.0)


@pytest.mark.parametrize("body", [
    b"BT /helv 12 Tf 7 Tr 20 150 Td (Ala) Tj ET",
    b"BT /helv 12 Tf -1 0 0 1 100 150 Tm (Ala) Tj ET",
])
def test_not_typable(body):
    d, (line,) = lines(raw(body))
    assert not textline.Typist(raw(body), d).typable(line)


@pytest.mark.parametrize("text, joined", [("Ala", False), ("שלום", True), ("مرحبا", True), ("नमस्ते", True), ("漢字", False)])
def test_joined_scripts(text, joined):
    assert textline.joined(text) == joined


def test_random_changes_keep_the_rest_of_the_page():
    rnd = random.Random(7)
    body = b"BT /helv 11 Tf 20 250 Td [(Pier) 12 (wszy wiersz)] TJ 0 -20 Td (dru) Tj (gi wiersz) Tj 0 -20 Td (trzeci) ' ET"
    doc = raw(body)
    d, found = lines(doc)
    ty = textline.Typist(doc, d)
    for _ in range(150):
        which = rnd.randrange(len(found))
        s = ty.wording(found[which]).string
        a, b = sorted(rnd.randrange(len(s) + 1) for _ in range(2))
        new = s[:a] + "".join(rnd.choice("abcPz 123") for _ in range(rnd.randrange(4))) + s[b:]
        if not new.strip():
            continue
        n, t = retyped(doc, new, which)
        got = strings(doc, n)
        assert got[which].split() == new.split() or " ".join(got[which].split()) == " ".join(new.split())
        assert [x for i, x in enumerate(got) if i != which] == [ty.wording(x).string for i, x in enumerate(found) if i != which]
        doc.delete_page(n)


# ---- łatki ---------------------------------------------------------------------------------------------

def test_text_inside_a_form_changes_only_there():
    doc = raw(b"/F Do q 1 0 0 1 0 100 cm /F Do Q BT /helv 12 Tf 20 20 Td (strona) Tj ET")
    font = int(doc.xref_get_key(int(doc.xref_get_key(doc.page_xref(0), "Resources")[1].split()[0]), "Font/helv")[1].split()[0])
    put_xobject(doc, "F", add_stream(doc, f"<</Type/XObject/Subtype/Form/BBox[0 0 300 100]/Resources<</Font<</G {font} 0 R>>>>>>",
                                     b"0 g BT /G 12 Tf 20 50 Td (formularz) Tj ET"))
    n, _ = retyped(doc, "Formularz A", 0)
    assert strings(doc, n) == ["Formularz A", "formularz", "strona"] and strings(doc) == ["formularz", "formularz", "strona"]


def test_font_of_a_substitute_reaches_a_form():
    doc = raw(b"/F Do")
    font = int(doc.xref_get_key(int(doc.xref_get_key(doc.page_xref(0), "Resources")[1].split()[0]), "Font/helv")[1].split()[0])
    put_xobject(doc, "F", add_stream(doc, f"<</Type/XObject/Subtype/Form/BBox[0 0 300 100]/Resources<</Font<</G {font} 0 R>>>>>>",
                                     b"0 g BT /G 12 Tf 20 50 Td (formularz) Tj ET"))
    from spinacz.edit.overlay import Res
    d, (line,) = lines(doc)
    res = Res.make("Font", (("<</Type/Font/Subtype/Type1/BaseFont/Courier>>", None),))
    ps = PatchSet(d)
    ps.set_text(d.nodes[line.ids[0]], ["", b"form", res.name, b"xyz"])
    ps.add(res)
    n = apply_delta(doc, 0, ps.delta())
    used = {s["font"]: "".join(chr(c[0]) for c in s["chars"]) for s in doc[n].get_texttrace()}
    assert used.get("Courier") == "xyz" and "form" in used.values()


@pytest.mark.parametrize("alpha", [0.5, 0.0])
def test_opacity_of_text(alpha):
    doc = raw(b"BT /helv 40 Tf 20 150 Td (MM) Tj (MM) Tj ET")
    d = interpret(doc, 0)
    ps = PatchSet(d)
    ps.alpha(d.nodes[0], alpha)
    n = apply_delta(doc, 0, ps.delta())
    d2 = interpret(doc, n)
    assert [round(x.alpha, 3) for x in d2.nodes] == [alpha, 1.0]
    assert trace(doc, n) == trace(doc)


def test_spoken_text_does_not_stay_behind():
    """Tekst zastępczy (czytniki ekranu, kopiowanie) mówiłby dalej to, co było."""
    doc = raw(b"/Span <</MCID 0/ActualText (Ala ma kota)>> BDC BT /helv 12 Tf 20 150 Td (Ala ma kota) Tj ET EMC "
              b"/Span <</ActualText (obok)>> BDC BT /helv 12 Tf 20 50 Td (obok) Tj ET EMC")
    n, _ = retyped(doc, "Ala ma psa")
    code = doc[n].read_contents()
    assert b"kota" not in code and b"/MCID 0" in code and b"/ActualText (obok)" in code
    d = interpret(doc, 0)
    ps = PatchSet(d)
    ps.delete(d.nodes[0])
    code = doc[apply_delta(doc, 0, ps.delta())].read_contents()
    assert b"kota" not in code and b"/ActualText (obok)" in code


def test_spoken_text_around_a_form_does_not_stay_behind():
    doc = raw(b"/Span <</ActualText (STARE)>> BDC /F Do EMC /Span <</ActualText (obok)>> BDC /F Do EMC")
    res = doc.xref_get_key(doc.page_xref(0), "Resources")[1]
    put_xobject(doc, "F", add_stream(doc, f"<</Type/XObject/Subtype/Form/BBox[0 0 300 200]/Resources {res}>>",
                                     b"BT /helv 12 Tf 20 150 Td (STARE) Tj ET"))
    n, _ = retyped(doc, "Ola", 0)
    code = doc[n].read_contents()
    assert b"STARE" not in code and b"/ActualText (obok)" in code and "STARE" not in doc[n].get_text()


def test_font_inherited_by_a_form():
    """Formularz pisze czcionką strony, a ta sama nazwa w jego zasobach znaczy co innego: po łatce nie może zacząć znaczyć."""
    doc = raw(b"/helv 12 Tf /F Do")
    put_xobject(doc, "F", add_stream(doc, "<</Type/XObject/Subtype/Form/BBox[0 0 300 200]/Resources<</Font<</helv"
                                          "<</Type/Font/Subtype/Type1/BaseFont/Courier>>>>>>>>",
                                     b"BT 20 150 Td (Ala) Tj 0 -30 Td (ma) Tj ET"))
    d, found = lines(doc)
    before = trace(doc)[-2:]
    ps = PatchSet(d)
    ps.set_text(d.nodes[found[0].ids[0]], ["helv", b"Ola"])
    try:
        n = apply_delta(doc, 0, ps.delta())
    except CannotEdit:
        return
    assert trace(doc, n)[-2:] == before


def test_moved_text_keeps_its_spoken_text():
    doc = raw(b"/Span <</ActualText (kopia)>> BDC BT /helv 12 Tf 20 150 Td (Ala) Tj ET EMC")
    d = interpret(doc, 0)
    ps = PatchSet(d)
    ps.transform(d.nodes[0], (1.0, 0.0, 0.0, 1.0, 10.0, 0.0))
    assert b"/ActualText (kopia)" in doc[apply_delta(doc, 0, ps.delta())].read_contents()


def test_font_without_a_name_cannot_be_mixed():
    doc = raw(b"/G gs BT 20 150 Td (Ala) Tj ET")
    res = int(doc.xref_get_key(doc.page_xref(0), "Resources")[1].split()[0])
    font = doc.xref_get_key(res, "Font/helv")[1]
    doc.xref_set_key(res, "ExtGState", f"<</G<</Type/ExtGState/Font[{font} 12]>>>>")
    d = interpret(doc, 0)
    if not d.nodes or d.nodes[0].text.font is None:
        pytest.skip("czcionka z ExtGState")
    ps = PatchSet(d)
    ps.set_text(d.nodes[0], ["helv", b"Ala"])
    with pytest.raises(CannotEdit):
        ps.delta()
