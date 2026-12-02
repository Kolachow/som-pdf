"""Akapity strony: wykrywanie, nowy podział na wiersze, zapis i pisanie w oknie edytora."""
from __future__ import annotations

from collections import Counter
from dataclasses import replace

import pymupdf as fitz
import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QTextCursor
from PySide6.QtTest import QTest

from spinacz.edit import bidi
from spinacz.edit.interp import interpret
from spinacz.edit.paragraph import SOFT
from spinacz.editor import draw
from spinacz.editor.canvas import CONTENT, written
from spinacz.editor.content import id_of
from spinacz.edit.delta import apply_delta

from test_edit import raw
from test_editor import app, editor, win  # noqa: F401 – wspólne przygotowanie
from test_editor_content import content, opened
from test_editor_text import said, settle  # noqa: F401

FONT = fitz.Font("helv")
SECOND = "Drugi akapit zaraz pod pierwszym, bez wciecia i bez odstepu."
WORDS = ("Ala ma kota, a kot ma Ale i oboje mieszkaja razem w domu na skraju lasu, gdzie rano spiewaja ptaki, a wieczorem "
         "slychac tylko szum drzew i cichy plusk wody w strumieniu za plotem.")


def wide(s, size=10.0):
    return FONT.text_length(s, size)


def broken(text, width, size=10.0, first=0.0):
    """Podział na wiersze taki, jaki zrobiłby zwykły program; first – o ile dłuższy jest pierwszy wiersz."""
    out = [""]
    for w in text.split(" "):
        if out[-1] and wide(f"{out[-1]} {w}", size) > width + (first if len(out) == 1 else 0.0) + 0.1:
            out.append(w)
        else:
            out[-1] = f"{out[-1]} {w}".strip()
    return out


def show(s):
    return b"(" + s.encode("latin-1").replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)") + b")"


def set_lines(rows, x=40.0, y=250.0, lead=12.0, size=10.0, align="left", width=220.0, indent=0.0):
    out = []
    for k, s in enumerate(rows):
        left = x + (indent if k == 0 else 0.0)
        room, w = x + width - left, wide(s, size)
        tw = 0.0
        if align == "center":
            left = x + (width - w) / 2
        elif align == "right":
            left = x + width - w
        elif align == "justify" and k < len(rows) - 1:
            tw = (room - w) / s.count(" ")
        out.append(b"BT /helv %g Tf %.4f Tw 1 0 0 1 %.4f %.4f Tm %s Tj ET" % (size, tw, left, y - k * lead, show(s)))
    return b"\n".join(out)


def doc_of(*blocks):
    return raw(b"0 g\n" + b"\n".join(blocks))


def paragraphs(c):
    out, seen = [], set()
    for i in sorted(c.lines):
        if i not in seen:
            p = c.paragraph(c.obj(i))
            if p is not None and len(p.part.para) > 1:
                seen |= set(p.part.para)
                out.append(p)
    return out


def changed(doc, c, *objs):
    return apply_delta(doc, 0, c.delta(tuple(c.settled(objs)), draw.Images()))


def rows_of(doc, pno):
    """Wiersze strony: (x, y linii pisma, tekst) w układzie PDF."""
    c = content(doc, pno)
    out = []
    for i in sorted(c.lines, key=lambda i: (-c.lines[i].b, c.lines[i].a0)):
        line = c.lines[i]
        out.append((round(line.a0, 1), round(line.b, 1), c.text(c.obj(i)).strip()))
    return out


ROWS = broken(WORDS, 220)
W = max(map(wide, ROWS))                                    # szpalta ma tyle, ile najdłuższy wiersz


@pytest.fixture
def ragged():
    doc = doc_of(set_lines(["Tytul rozdzialu"], y=280, size=16), set_lines(ROWS), set_lines(["Koniec."], y=100))
    c = content(doc)
    (p,) = paragraphs(c)
    return doc, c, p


# ---- wykrywanie --------------------------------------------------------------------------------------

def test_paragraph_is_read_as_one_text(ragged):
    doc, c, p = ragged
    assert len(p.part.para) == len(ROWS) and c.text(p) == WORDS and c.flow(p).align == "left"
    assert c.typable(p) and c.same(p) and c.font_size(p) == pytest.approx(10)
    (x, y, w, h), first = (p.x, p.y, p.w, p.h), c.obj(p.part.node)
    assert x == pytest.approx(40, abs=0.1) and y == pytest.approx(first.y) and h == pytest.approx(first.h + 12 * (len(ROWS) - 1))
    assert all(c.paragraph(c.obj(k)) == p for k in p.part.para)


@pytest.mark.parametrize("align", ["left", "center", "right", "justify"])
def test_alignment(align):
    c = content(doc_of(set_lines(ROWS, align=align)))
    (p,) = paragraphs(c)
    assert c.flow(p).align == align and c.text(p) == WORDS


@pytest.mark.parametrize("indent", [15.0, -15.0])
def test_first_line_has_its_own_indent(indent):
    rows = broken(WORDS, 200, first=-indent)
    c = content(doc_of(set_lines(rows, indent=indent, x=60)))
    (p,) = paragraphs(c)
    flow = c.flow(p)
    assert flow.first - flow.start == pytest.approx(indent, abs=0.1) and len(p.part.para) == len(rows)


def test_paragraphs_under_one_another():
    c = content(doc_of(set_lines(ROWS, y=280), set_lines(ROWS[:3], y=280 - 12 * len(ROWS) - 10)))
    assert [len(p.part.para) for p in paragraphs(c)] == [len(ROWS), 3]


def test_line_ended_on_purpose_ends_the_paragraph():
    one = WORDS.replace(" w strumieniu za plotem", "")
    c = content(doc_of(set_lines([*broken(one, 220), *broken(SECOND, 210)])))
    assert [c.text(p) for p in paragraphs(c)] == [one, SECOND]


@pytest.mark.parametrize("rows", [
    ["Zakupy", "Sprzatanie", "Obiad"], ["1. Zakupy na caly tydzien, razem z mlekiem i chlebem", "2. Sprzatanie calego domu"],
    ["NAZWA", "ADRES", "MIASTO"], ["Jan Kowalski", "ul. Lesna 5", "00-001 Warszawa"],
    ["1 Wstep ......................................... 3", "2 Metody badawcze ................................ 7",
     "3 Wyniki pomiarow ................................ 12"],
    ["for item in collection: process(item) and log it", "    value = compute(item, factor=2, retries=3)",
     "    if value is None: continue to the next one"],
    ["Nazwa towaru           Ilosc     Cena netto", "olowek automatyczny     12 szt    3,50 zl", "dlugopis zelowy czarny  40 szt    2,10 zl"],
    ["Pierwsze zdanie konczy sie tutaj.", "Drugie zdanie zaczyna sie od nowej linii.", "Trzecie rowniez stoi osobno w swoim wierszu.",
     "Czwarte konczy ten krotki fragment tekstu."]])
def test_separate_lines_are_not_a_paragraph(rows):
    assert not paragraphs(content(doc_of(set_lines(rows))))


def test_line_ended_on_purpose_is_not_joined():
    """Następny wyraz zmieściłby się w wierszu zwykłym odstępem tej czcionki (0,278 em, węższym niż 0,3 em): wiersz skończono celowo."""
    rows = ["Data wystawienia 2024-01-10, Nysa", "Data dostawy i odbioru uslugi 2024-01-10"]
    indent = wide(rows[1]) - wide(rows[0]) - wide("Data") - 2.89    # zostaje 2,89 pt na odstęp przed „Data”
    assert abs(indent) < 3
    assert not paragraphs(content(doc_of(set_lines(rows, indent=indent))))


def test_bullet_starts_a_paragraph():
    two = [*broken("1. " + WORDS[:90], 200), *broken("2. " + WORDS[:100], 200)]
    c = content(doc_of(set_lines(two)))
    assert [c.text(p)[:3] for p in paragraphs(c)] == ["1. ", "2. "]


def test_table_rows_are_not_a_paragraph():
    rule = b"0.5 w " + b" ".join(b"30 %g m 270 %g l S" % (y, y) for y in (247, 235, 223, 211))
    assert len(paragraphs(content(doc_of(set_lines(ROWS))))) == 1
    assert not paragraphs(content(doc_of(set_lines(ROWS[:4]), rule)))
    columns = b"\n".join(set_lines([f"kolumna pierwsza {k}"], y=250 - 12 * k) + set_lines([f"druga dluga kolumna {k}"], y=250 - 12 * k, x=170)
                         for k in range(4))
    assert not paragraphs(content(doc_of(columns)))


def test_different_sizes_are_not_one_paragraph():
    c = content(doc_of(set_lines(ROWS[:1], size=12), set_lines(ROWS[1:], y=238)))
    assert [len(p.part.para) for p in paragraphs(c)] == [len(ROWS) - 1]


def test_divided_word():
    """Kreska na końcu wiersza znika, gdy wyraz mieści się w całości – chyba że pisze się go z kreską."""
    rows = ["To jest dlugi wiersz z wyrazem podzielonym na ko-", "niec oraz drugi wiersz, w ktorym tez jest cos dluz-",
            "szego i jeszcze biale-", "czarny obraz."]
    c = content(doc_of(set_lines(rows[:3], align="justify", width=235), set_lines(rows[3:], y=214)))
    (p,) = paragraphs(c)
    s = c.text(p)
    assert s.startswith(f"To jest dlugi wiersz z wyrazem podzielonym na ko{SOFT}niec oraz") and f"dluz{SOFT}szego" in s


def test_word_written_with_a_hyphen_elsewhere():
    rows = ["Tu stoi sobie czarno-bialy obraz, a w tym wierszu czarno-", "bialy obraz stoi na koncu, dalej juz nic nie stoi."]
    c = content(doc_of(set_lines(rows)))
    (p,) = paragraphs(c)
    assert "wierszu czarno-bialy obraz" in c.text(p) and SOFT not in c.text(p)


# ---- zapis -------------------------------------------------------------------------------------------

def inserted(text, after, what):
    k = text.index(after) + len(after)
    return text[:k] + what + text[k:]


def test_new_words_push_the_rest(ragged):
    doc, c, p = ragged
    new = inserted(WORDS, "skraju ", "bardzo starego i gestego ")
    o = c.retyped(p, new)
    n = changed(doc, c, o)
    want = broken(new, W)
    got = rows_of(doc, n)
    assert [s for *_, s in got] == ["Tytul rozdzialu", *want, "Koniec."]
    assert [(x, y) for x, y, _ in got[1:-1]] == [(40.0, 250.0 - 12 * k) for k in range(len(want))]
    assert (got[0][:2], got[-1][:2]) == ((40.0, 280.0), (40.0, 100.0))
    assert o.h == pytest.approx(p.h + 12 * (len(want) - len(ROWS))) and (o.x, o.y) == pytest.approx((p.x, p.y))


def test_lines_before_the_change_stay_as_they_are(ragged):
    doc, c, p = ragged
    n = changed(doc, c, c.retyped(p, inserted(WORDS, "wody ", "i glosy zab ")))
    before, after = doc[0].read_contents(), doc[n].read_contents()
    for s in ROWS[:2]:
        assert before[before.index(show(s)) - 60:before.index(show(s)) + 60] in after


@pytest.mark.parametrize("k", range(len(ROWS) - 1))
def test_joined_words_stay_in_one_line(ragged, k):
    """Skasowany odstęp między wierszami: złączony wyraz nie jest dalej podzielony."""
    doc, c, p = ragged
    cut = len(" ".join(ROWS[:k + 1]))
    new = WORDS[:cut] + WORDS[cut + 1:]
    got = [s for *_, s in rows_of(doc, changed(doc, c, c.retyped(p, new)))]
    assert got[1:-1] == broken(new, W)


def ink(doc, pno, y):
    """Ile ciemnych pikseli ma pas strony wokół linii pisma y (układ PDF, y w górę)."""
    pix = doc[pno].get_pixmap(dpi=72, clip=fitz.Rect(30, doc[pno].rect.height - y - 8, 280, doc[pno].rect.height - y + 1))
    return sum(1 for k in range(0, len(pix.samples), pix.n) if sum(pix.samples[k:k + 3]) < 200)


def test_new_line_is_not_cut_off_by_the_old_clip():
    doc = raw(b"0 g q 38 210 225 52 re W n " + set_lines(ROWS) + b" Q")
    c = content(doc)
    (p,) = paragraphs(c)
    new = WORDS + " Dopisany koniec akapitu, kilka slow wiecej w nowym wierszu."
    n = changed(doc, c, c.retyped(p, new))
    rows = broken(new, W)
    assert len(rows) > len(ROWS) and ink(doc, n, 250 - 12 * (len(rows) - 1)) > 50


def test_new_lines_stay_above_their_highlights():
    """Podkład (wyróżnienie) pod każdym wierszem, jak w Wordzie: tekst dalej leży na nim, a nie pod nim."""
    out = []
    for k, s in enumerate(ROWS):
        out.append(b"1 1 0 rg 40 %g 220 12 re f 0 g" % (250 - 12 * k - 2.4))
        out.append(set_lines([s], y=250 - 12 * k))
    doc = raw(b"\n".join(out))
    c = content(doc)
    (p,) = paragraphs(c)
    n = changed(doc, c, c.retyped(p, "Nowe slowa na poczatku " + WORDS))
    assert all(ink(doc, n, 250 - 12 * k) > 50 for k in range(len(ROWS)))


def test_outlined_letters_keep_their_line_width():
    """Pogrubienie obrysem (2 Tr) w drugim wierszu: kawałek dostaje swoją grubość linii, a potem wraca dotychczasowa."""
    blocks = [set_lines([s], y=250 - 12 * k) for k, s in enumerate(ROWS)]
    blocks[1] = b"q 0.2 w 0 G 2 Tr " + blocks[1] + b" Q"
    doc = raw(b"0 g\n" + b"\n".join(blocks))
    c = content(doc)
    (p,) = paragraphs(c)
    n = changed(doc, c, c.retyped(p, "Nowe " + WORDS))
    data = doc[n].read_contents()
    assert b"0.2 w" in data[data.index(b"2 Tr"):] and b" 1 w" in data[data.index(b"2 Tr"):]


def test_shorter_text_has_fewer_lines(ragged):
    doc, c, p = ragged
    new = WORDS.replace(", gdzie rano spiewaja ptaki, a wieczorem slychac tylko szum", "")
    o = c.retyped(p, new)
    got = [s for *_, s in rows_of(doc, changed(doc, c, o))]
    assert got[1:-1] == broken(new, W) and o.h < p.h


def test_line_break_of_ones_own(ragged):
    doc, c, p = ragged
    new = WORDS.replace("lasu, gdzie", "lasu,\ngdzie")
    got = [s for *_, s in rows_of(doc, changed(doc, c, c.retyped(p, new)))]
    a, b = new.split("\n")
    assert got[1:-1] == [*broken(a, W), *broken(b, W)]


def test_whole_new_lines_need_no_old_one(ragged):
    doc, c, p = ragged
    new = f"Nowy pierwszy wiersz.\n{WORDS}"
    got = [s for *_, s in rows_of(doc, changed(doc, c, c.retyped(p, new)))]
    assert got[1:-1] == ["Nowy pierwszy wiersz.", *ROWS]


def test_back_to_the_first_text(ragged):
    doc, c, p = ragged
    o = c.retyped(c.retyped(p, inserted(WORDS, "skraju ", "wielkiego ")), WORDS)
    assert o == p and c.same(o)


def test_justified_lines_stay_justified():
    doc = doc_of(set_lines(ROWS, align="justify"))
    c = content(doc)
    (p,) = paragraphs(c)
    new = inserted(WORDS, "skraju ", "bardzo starego i gestego ")
    n = changed(doc, c, c.retyped(p, new))
    c2 = content(doc, n)
    ends = [c2.typist().visible(x)[-1][2] for x in sorted(c2.lines.values(), key=lambda x: -x.b)]
    assert ends[:-1] == pytest.approx([260.0] * (len(ends) - 1), abs=0.05) and ends[-1] < 255
    assert " ".join(s for *_, s in rows_of(doc, n)) == new


@pytest.mark.parametrize("align", ["center", "right"])
def test_centered_and_right_lines(align):
    doc = doc_of(set_lines(ROWS, align=align))
    c = content(doc)
    (p,) = paragraphs(c)
    n = changed(doc, c, c.retyped(p, inserted(WORDS, "skraju ", "wielkiego ")))
    c2 = content(doc, n)
    for x in c2.lines.values():
        seen = c2.typist().visible(x)
        a, b = seen[0][1], seen[-1][2]
        assert (a + b == pytest.approx(300, abs=1.0)) if align == "center" else b == pytest.approx(260, abs=0.5)


def test_bold_word_stays_bold():
    doc = raw(b"0 g")
    page = doc[0]
    page.insert_font(fontname="hebo", fontfile=None)
    rows = broken(WORDS, 220)
    head, tail = rows[1].split(" ", 1)
    body = set_lines(rows).replace(show(rows[1]) + b" Tj", show(head + " ") + b" Tj /hebo 10 Tf " + show(tail) + b" Tj")
    xref = doc.get_new_xref()
    doc.update_object(xref, "<<>>")
    doc.update_stream(xref, b"0 g\n" + body, new=True)
    doc.xref_set_key(doc.page_xref(0), "Contents", f"{xref} 0 R")
    c = content(doc)
    (p,) = paragraphs(c)
    n = changed(doc, c, c.retyped(p, inserted(WORDS, "Ala ", "naprawde ")))
    fonts = Counter()
    for s in doc[n].get_texttrace():
        fonts[s["font"]] += sum(not chr(x[0]).isspace() for x in s["chars"])
    bold = next(v for k, v in fonts.items() if "Bold" in k)
    assert bold == sum(not x.isspace() for x in tail) and " ".join(s for *_, s in rows_of(doc, n)).startswith("Ala naprawde ma")


def test_colors_of_words(ragged):
    doc, c, p = ragged
    k = WORDS.index("kota")
    o = c.retyped(p, WORDS, ((k, ""), (4, "#FF0000"), (len(WORDS) - k - 4, "")))
    assert not c.same(o)
    n = changed(doc, c, o)
    red = "".join(chr(x[0]) for s in doc[n].get_texttrace() for x in s["chars"] if tuple(s["color"]) == (1.0, 0.0, 0.0))
    assert red == "kota" and [s for *_, s in rows_of(doc, n)][1:-1] == ROWS


def test_color_of_the_whole_paragraph(ragged):
    doc, c, p = ragged
    n = changed(doc, c, replace(c.retyped(p, WORDS + " Dalszy ciag."), fill="#0000FF"))
    found = {tuple(s["color"]): True for s in doc[n].get_texttrace()}
    assert set(found) == {(0.0,), (0.0, 0.0, 1.0)} or set(found) == {(0.0, 0.0, 0.0), (0.0, 0.0, 1.0)}


def test_moved_and_deleted_paragraph(ragged):
    doc, c, p = ragged
    n = changed(doc, c, p.moved(5, 7))
    assert [(x, y) for x, y, _ in rows_of(doc, n)[1:-1]] == [(45.0, 243.0 - 12 * k) for k in range(len(ROWS))]
    n = changed(doc, c, replace(p, part=p.part._replace(removed=True)))
    assert [s for *_, s in rows_of(doc, n)] == ["Tytul rozdzialu", "Koniec."]


def test_bigger_type_keeps_the_width(ragged):
    doc, c, p = ragged
    o = c.sized(p, 12)
    assert c.font_size(o) == pytest.approx(12) and (o.x, o.y, o.w) == pytest.approx((p.x, p.y, p.w), abs=0.5)
    got = [s for *_, s in rows_of(doc, changed(doc, c, o))]
    assert got[1:-1] == broken(WORDS, W, 12)


@pytest.mark.parametrize("rotation", [0, 90, 180, 270])
def test_paragraph_on_a_turned_page(rotation):
    doc = doc_of(set_lines(ROWS))
    doc[0].set_rotation(rotation)
    c = content(doc)
    (p,) = paragraphs(c)
    new = inserted(WORDS, "skraju ", "wielkiego ")
    n = changed(doc, c, c.retyped(p, new))
    assert [s for *_, s in rows_of(doc, n)] == broken(new, W)


def test_paragraph_in_a_turned_line():
    body = b"q 0 1 -1 0 300 0 cm " + set_lines(ROWS) + b" Q"
    doc = raw(b"0 g " + body)
    c = content(doc)
    (p,) = paragraphs(c)
    new = inserted(WORDS, "skraju ", "wielkiego ")
    n = changed(doc, c, c.retyped(p, new))
    c2 = content(doc, n)
    assert [c2.text(c2.obj(i)) for i in sorted(c2.lines, key=lambda i: -c2.lines[i].b)] == broken(new, W) and p.angle == -90


def test_lines_of_one_operator_group():
    """Wiersze jednego bloku BT … ET, z przejściami T* i '."""
    rows = [show(s) for s in ROWS]
    doc = raw(b"0 g BT /helv 10 Tf 12 TL 40 250 Td " + rows[0] + b" Tj " + b" ".join(b"T* " + r + b" Tj" for r in rows[1:-1]) + b" "
              + rows[-1] + b" ' 0 -40 Td (Koniec.) Tj ET")
    c = content(doc)
    (p,) = paragraphs(c)
    new = inserted(WORDS, "skraju ", "bardzo starego i gestego ")
    got = rows_of(doc, changed(doc, c, c.retyped(p, new)))
    assert [s for *_, s in got] == [*broken(new, W), "Koniec."] and got[-1][:2] == (40.0, 250.0 - 12 * (len(ROWS) - 1) - 40)


# ---- okno --------------------------------------------------------------------------------------------

@pytest.fixture
def page(editor, tmp_path):
    e = opened(editor, tmp_path, doc_of(set_lines(["Tytul rozdzialu"], y=280, size=16), set_lines(ROWS), set_lines(["Koniec."], y=100)))
    return e, paragraphs(e.v.content)[0]


def double(e, x, y):
    e.click(x, y)
    e.mouse("double", x, y)
    e.mouse("release", x, y)


def put_cursor(e, text):
    c = e.v._item.textCursor()
    c.setPosition(written(e.v._item.document()).index(text) + len(text))
    e.v._item.setTextCursor(c)


def test_double_click_opens_the_paragraph(page):
    e, p = page
    double(e, 60, 72)                                       # trzeci wiersz
    assert e.v.flowing and written(e.v._item.document()) == WORDS
    lay = e.v._item.document().firstBlock().layout()
    at = [lay.lineAt(k).textStart() for k in range(lay.lineCount())]
    assert [WORDS[a:b].strip() for a, b in zip(at, [*at[1:], None])] == ROWS
    assert WORDS.startswith(" ".join(ROWS[:2]), 0) and len(" ".join(ROWS[:2])) < e.v._item.textCursor().position() < len(" ".join(ROWS[:3]))
    put_cursor(e, "skraju ")
    e.type("wielkiego ")
    new = inserted(WORDS, "skraju ", "wielkiego ")
    lay = e.v._item.document().firstBlock().layout()
    assert lay.lineCount() == len(broken(new, W)) and e.v._editing.part.text == new
    e.key(Qt.Key_Escape)
    (o, *rest) = sorted(e.objs, key=lambda o: o.part.into is not None)
    assert o.part.text == new and o.part.para == p.part.para and {r.part.node for r in rest} == set(p.part.para[1:])
    assert e.v.selection == (o.id,) and settle(lambda: not e.v._waiting)
    e.d.undo()
    assert e.objs == ()


def test_unchanged_paragraph_leaves_nothing(page):
    e, p = page
    double(e, 60, 72)
    e.key(Qt.Key_Escape)
    assert e.objs == () and e.v.selection == (id_of(p.part.para[2]),)


def test_enter_breaks_the_line(page):
    e, p = page
    double(e, 60, 72)
    put_cursor(e, "lasu,")
    e.key(Qt.Key_Return)
    assert e.v.editing and written(e.v._item.document()) == WORDS.replace("lasu, ", "lasu,\n ", 1)
    e.click(250, 290)
    assert not e.v.editing and "\n" in next(o for o in e.objs if o.part.para).part.text


def test_changed_paragraph_is_one_object(page):
    e, p = page
    double(e, 60, 72)
    put_cursor(e, "skraju ")
    e.type("wielkiego ")
    e.key(Qt.Key_Escape)
    e.click(250, 290)
    assert e.v.selection == ()
    e.click(60, 84)                                         # inny wiersz tego samego akapitu
    assert e.v.selection == (p.id,)
    e.drag((60, 84), (70, 94), (75, 104))
    o = next(o for o in e.objs if o.part.para)
    assert (o.x - p.x, o.y - p.y) == pytest.approx((15, 20), abs=1.5)
    double(e, 75, 104)
    assert e.v.flowing and "wielkiego" in written(e.v._item.document())
    e.key(Qt.Key_Escape)
    e.key(Qt.Key_Delete)
    (o, *rest) = sorted(e.objs, key=lambda o: o.part.into is not None)
    assert o.part.removed and len(rest) == len(ROWS) - 1
    e.d.undo()
    e.click(80, 104)
    e.d.props.btn_restore.click()
    assert e.objs == ()


def test_line_alone(page):
    e, p = page
    box = e.d.props.line_wrap
    e.click(60, 72)
    assert box.isVisible() and box.isChecked() and box.isEnabled()
    e.click(60, 18)
    assert not box.isVisible()                              # tytuł to nie akapit
    double(e, 60, 72)
    assert e.v.flowing and box.isChecked()
    box.click()
    assert e.v.editing and not e.v.flowing and written(e.v._item.document()) == ROWS[2] and not box.isChecked()
    e.type("x")
    assert not box.isEnabled()
    e.key(Qt.Key_Return)
    (o,) = e.objs
    assert not o.part.para and o.part.node == p.part.para[2]
    e.click(60, 60)
    assert not box.isVisible()                              # w akapicie zmieniono już wiersz
    double(e, 60, 60)
    assert not e.v.flowing and written(e.v._item.document()) == ROWS[1]


def test_emptied_paragraph_disappears(page):
    e, p = page
    double(e, 60, 72)
    e.v._item.setTextCursor(e.v._item.textCursor())
    c = e.v._item.textCursor()
    c.select(QTextCursor.Document)
    e.v._item.setTextCursor(c)
    e.key(Qt.Key_Delete)
    assert e.v.editing
    e.key(Qt.Key_Escape)
    assert all(o.part.removed for o in e.objs) and len(e.objs) == len(ROWS) and e.v.selection == ()


def test_size_from_the_panel_while_writing(page):
    e, p = page
    double(e, 60, 72)
    e.v.replace_selected(lambda o: e.v.content.sized(o, 12))
    lay = e.v._item.document().firstBlock().layout()
    assert lay.lineCount() == len(broken(WORDS, W, 12))
    e.key(Qt.Key_Escape)
    o = next(o for o in e.objs if o.part.para)
    assert e.v.content.font_size(o) == pytest.approx(12) and o.w == pytest.approx(p.w, abs=0.5)


# ---- kolejność pisma -----------------------------------------------------------------------------------

@pytest.mark.parametrize("text, rtl, seen", [
    ("abc", False, "abc"), ("אבג", True, "גבא"), ("אבג abc דה", True, "הד abc גבא"), ("abc אבג דהו xyz", False, "abc והד גבא xyz"),
    ("אבג 12.5 דה", True, "הד 12.5 גבא"), ("(אב)", True, "(בא)"), ("אב, גד.", True, ".דג ,בא"), ("a (אב) c", False, "a (בא) c"),
    ("Windows 11 מותקן", True, "ןקתומ Windows 11"), ("ספר ISBN 978-3-16 חדש", True, "שדח ISBN 978-3-16 רפס")])
def test_order_on_paper(text, rtl, seen):
    order = bidi.reorder(bidi.levels(text, rtl))
    found = bidi.levels(text, rtl)
    assert "".join(bidi.mirrored(text[i]) if found[i] % 2 else text[i] for i in order) == seen
    drawn = [bidi.mirrored(text[i]) if found[i] % 2 else text[i] for i in order]
    back = bidi.logical(drawn, rtl)
    assert "".join(bidi.readable([drawn[i] for i in back], rtl)) == text
