"""Pismo od prawej na stronie: odczyt w kolejności czytania, poprawianie wierszy i akapitów hebrajskich i arabskich."""
from __future__ import annotations

import os
import unicodedata

import pymupdf as fitz
import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from spinacz.edit import bidi
from spinacz.edit.delta import apply_delta
from spinacz.editor import draw, fallback
from spinacz.editor.canvas import written

from test_editor import app, editor, win  # noqa: F401 – wspólne przygotowanie
from test_editor_content import content, opened

ARIAL = "C:/Windows/Fonts/arial.ttf"
pytestmark = [pytest.mark.skipif(not os.path.exists(ARIAL), reason="brak czcionki Arial"), pytest.mark.usefixtures("app")]

HEBREW = ("לפני שנים רבות חי איש אחד בכפר קטן ליד הנהר, ועבד בשדה כל יום מן הבוקר ועד הערב. בשנת 2024 הוא נסע לעיר הגדולה "
          "(תל אביב) כדי לבקר את בנו, שלמד רפואה באוניברסיטה Hello my son והתגורר בבית חדש.")
ARABIC = ("كان في قديم الزمان رجل يعمل في قرية صغيرة بجانب النهر، وكان يزرع الحقل كل يوم من الصباح حتى المساء. وفي عام 2024 سافر "
          "إلى المدينة (القاهرة) مع الأولاد ثم عاد بعد شهر.")


def font():
    return fitz.Font(fontfile=ARIAL)


def drawn(text, rtl=True):
    """Znaki wiersza tak, jak leżą na papierze: litery w swoich kształtach, nawiasy obrócone."""
    shapes, out, i = bidi.shapes(text), [], 0
    while i < len(text):
        c, n = text[i], 1
        if c == "ل" and text[i + 1:i + 2] and text[i + 1] in "اأإآ":
            n = 2
        s = text[i:i + n]
        out.append((s, bidi.ready(s, bidi.form(shapes, text, i, i + n)) or s))
        i += n
    levels = bidi.levels_of([s for s, _ in out], rtl)
    out = [(s, bidi.mirrored(d) if level % 2 else d) for (s, d), level in zip(out, levels)]
    return [out[k] for k in bidi.reorder(levels)]


def width(text, size):
    f = font()
    return sum(f.glyph_advance(ord(d)) * size for _, d in drawn(text))


def broken(text, room, size):
    out = [""]
    for w in text.split(" "):
        if out[-1] and width(f"{out[-1]} {w}", size) > room:
            out.append(w)
        else:
            out[-1] = f"{out[-1]} {w}".strip()
    return out


def page(lines, meant=False, tail=b""):
    """Strona z wierszy (prawy koniec, y, rozmiar, tekst); meant – znaczeniem kodów są wpisywane znaki, a nie narysowane (jak w Wordzie)."""
    doc = fitz.open()
    p = doc.new_page(width=420, height=300)
    p.insert_font(fontname="F0", fontfile=ARIAL)
    f, code, means = font(), [b"0 g"], {}
    for x, y, size, text in lines:
        row = drawn(text)
        gids = [f.has_glyph(ord(d)) for _, d in row]
        assert all(gids), text
        means.update((g, s if meant else d) for g, (s, d) in zip(gids, row))
        data = "".join(f"{g:04x}" for g in gids).encode()
        code.append(b"BT /F0 %g Tf 1 0 0 1 %.4f %.4f Tm <%s> Tj ET" % (size, x - width(text, size), y, data))
    xref = doc.get_new_xref()
    doc.update_object(xref, "<<>>")
    rows = "\n".join(f"<{g:04x}> <{s.encode('utf-16-be').hex()}>" for g, s in means.items())
    doc.update_stream(xref, (b"/CIDInit /ProcSet findresource begin 12 dict begin begincmap /CMapName /X def /CMapType 2 def\n"
                             b"1 begincodespacerange <0000> <ffff> endcodespacerange\n%d beginbfchar\n%s\nendbfchar endcmap end end"
                             % (len(means), rows.encode())))
    doc.xref_set_key(p.get_fonts()[0][0], "ToUnicode", f"{xref} 0 R")
    doc.update_stream(p.get_contents()[0] if p.get_contents() else _contents(doc, p), b"\n".join(code) + b"\n" + tail)
    return fitz.open("pdf", doc.tobytes())


def _contents(doc, p):
    xref = doc.get_new_xref()
    doc.update_object(xref, "<<>>")
    doc.update_stream(xref, b" ")
    doc.xref_set_key(p.xref, "Contents", f"{xref} 0 R")
    return xref


def paragraph_page(text, meant=False, size=12.0, room=300.0):
    rows = broken(text, room, size)
    return page([(380, 250 - 16 * k, size, s) for k, s in enumerate(rows)] + [(380, 60, size, "סוף" if "ש" in text else "نهاية")], meant)


def read(c):
    """Wpisy strony od góry, akapity w całości."""
    out, seen = [], set()
    for i in sorted(c.lines, key=lambda i: -c.lines[i].b):
        o = c.paragraph(c.obj(i)) or c.obj(i)
        if i not in seen:
            seen |= {i, *o.part.para}
            out.append(c.text(o))
    return out


def part(c, text):
    """Akapit (albo wiersz), w którym jest ten tekst."""
    for i in c.lines:
        o = c.paragraph(c.obj(i))
        if o is not None and text in c.text(o):
            return o
    raise AssertionError(text)


def rewrite(doc, c, old, new):
    """Strona po zamianie kawałka wpisu: (odczytane wpisy, zapis)."""
    p = part(c, old)
    q = c.retyped(p, c.text(p).replace(old, new, 1))
    typed = c.typed(q, c.text(q))
    pno = apply_delta(doc, 0, c.delta(tuple(c.settled([q])), draw.Images()))
    return read(content(doc, pno)), typed, pno


# ---- odczyt ------------------------------------------------------------------------------------------

@pytest.mark.parametrize("meant", [False, True])
@pytest.mark.parametrize("text", [HEBREW, ARABIC])
def test_paragraph_is_read_the_way_it_is_typed(text, meant):
    c = content(paragraph_page(text, meant))
    assert read(c) == [text, "סוף" if text is HEBREW else "نهاية"]
    o = part(c, text)
    assert len(o.part.para) == len(broken(text, 300, 12)) > 2 and c.flow(o).rtl and c.flow(o).align in ("right", "justify")


@pytest.mark.parametrize("text", ["שורה אחת (עם) 25 ABC מספר", "سطر (واحد) 25 ABC فقط", "לא", "محمد"])
def test_line_is_read_the_way_it_is_typed(text):
    c = content(page([(380, 200, 14, text)]))
    (i,) = c.lines
    assert c.typable(c.obj(i)) and read(c) == [text] and c.flow(c.paragraph(c.obj(i))).single


def test_letters_written_backwards_are_left_alone():
    f = font()
    gids = [f.has_glyph(ord(x)) for x in "שלום"]
    body = b"".join(b"<%04x> %g " % (f.has_glyph(ord(x)), 2000 * f.glyph_advance(ord(x))) for x in "שלום")       # po każdej literze cofnięcie o dwie
    doc = page([(380, 200, 14, "שלום")], tail=b"BT /F0 14 Tf 1 0 0 1 200 100 Tm [%s] TJ ET" % body)
    c = content(doc)
    states = sorted((round(c.lines[i].b), c.typable(c.obj(i))) for i in c.lines)
    assert states == [(100, False), (200, True)]


def marked_page(split):
    """„شَمس” – samogłoska w osobnym napisie, wyżej (split) albo zaraz przed swoją literą w tym samym."""
    f = font()
    row = drawn("شمس")
    gid = {d: f.has_glyph(ord(d)) for _, d in row}
    fatha = f.has_glyph(0x064E)
    size, x, out = 20.0, 100.0, [b"0 g"]
    if split:
        out.append(b"BT /F0 20 Tf 1 0 0 1 100 200 Tm <%s> Tj ET" % "".join(f"{gid[d]:04x}" for _, d in row).encode())
        at = x + sum(f.glyph_advance(ord(d)) * size for _, d in row[:-1]) + 4
        out.append(b"BT /F0 20 Tf 1 0 0 1 %.3f 203 Tm <%04x> Tj ET" % (at, fatha))
    else:
        data = "".join(f"{gid[d]:04x}" for _, d in row[:-1])
        out.append(b"BT /F0 20 Tf 1 0 0 1 100 200 Tm [<%s> -300 <%04x> 300 <%04x>] TJ ET" % (data.encode(), fatha, gid[row[-1][1]]))
    doc = page([(380, 60, 12, "نهاية")])
    xref = doc[0].get_contents()[0]
    doc.update_stream(xref, doc.xref_stream(xref) + b"\n" + b"\n".join(out))
    return doc


def marked(split):
    """marked_page ze znaczeniem kodów samogłoski i liter."""
    doc = marked_page(split)
    cmap = int(doc.xref_get_key(doc[0].get_fonts()[0][0], "ToUnicode")[1].split()[0])
    f = font()
    extra = {f.has_glyph(0x064E): "َ"} | {f.has_glyph(ord(d)): s for s, d in drawn("شمس")}
    rows = "".join(f"<{g:04x}> <{s.encode('utf-16-be').hex()}>\n" for g, s in extra.items()).encode()
    doc.update_stream(cmap, doc.xref_stream(cmap).replace(b" endcmap", b" %d beginbfchar\n%sendbfchar endcmap" % (len(extra), rows)))
    return fitz.open("pdf", doc.tobytes())


@pytest.mark.parametrize("split", [True, False])
def test_marks_belong_to_their_letters(split):
    doc = marked(split)
    c = content(doc)
    assert len(c.lines) == 2 and read(c)[0] == "شَمس"
    got, typed, _ = rewrite(doc, c, "شَمس", "شَمس 5")                # wyraz zostaje z bajtami, które miał
    assert got[0] == "شَمس 5" and not typed.lost


def test_new_letters_do_not_take_the_height_of_a_vowel():
    """Zmiana zaczyna się na samogłosce, która ma własny napis wyżej: nowe litery stoją na linii wyrazu, nie na jej wysokości."""
    doc = marked(True)
    c = content(doc)
    got, typed, pno = rewrite(doc, c, "شَمس", "شقلم")
    assert got == ["شقلم", "نهاية"] and not typed.lost
    c2 = content(doc, pno)
    assert sorted(round(line.b) for line in c2.lines.values()) == [60, 200]


def test_mark_stays_over_its_letter_next_to_a_new_one():
    """Znak nad literą zapisany przed nią (tak piszą przeglądarki): nowa litera obok nie przesuwa ich względem siebie."""
    f = font()
    gid = {d: f.has_glyph(ord(d)) for d in "גראי\u05b8"}
    assert all(gid.values())
    wide = {d: f.glyph_advance(ord(d)) * 20 for d in gid}
    code, x, marks = [], 100.0, {}
    for d in "ארג":                                         # od lewej; nad każdą literą oprócz pierwszej (czytanej jako ostatnia) znak
        if d != "א":
            marks[d] = wide[d] / 2
            code.append(b"BT /F0 20 Tf 1 0 0 1 %.3f 200 Tm <%04x> Tj ET" % (x + wide[d] / 2, gid["\u05b8"]))
        code.append(b"BT /F0 20 Tf 1 0 0 1 %.3f 200 Tm <%04x> Tj ET" % (x, gid[d]))
        x += wide[d]
    doc = page([(380, 60, 12, "גראי \u05b8")], True)
    xref = doc[0].get_contents()[0]
    doc.update_stream(xref, doc.xref_stream(xref) + b"\n" + b"\n".join(code))
    c = content(doc)
    assert read(c)[0] == "ג\u05b8ר\u05b8א"
    got, typed, pno = rewrite(doc, c, "ג\u05b8ר\u05b8א", "ג\u05b8ר\u05b8יא")
    assert got[0] == "ג\u05b8ר\u05b8יא" and not typed.lost and not typed.foreign
    c2 = content(doc, pno)
    w = c2.typist().wording(max(c2.lines.values(), key=lambda line: line.b))
    shown = [(x.text, p) for x, p in zip(w.cells, w.pens) if x.text]
    assert "".join(s for s, _ in shown) == "אי\u05b8ר\u05b8ג"
    at = dict(shown[:2] + shown[3:4] + shown[5:])
    assert shown[2][1] - at["ר"] == pytest.approx(marks["ר"], abs=0.01) and shown[4][1] - at["ג"] == pytest.approx(marks["ג"], abs=0.01)
    assert at["י"] == pytest.approx(at["א"] + wide["א"], abs=0.05) and at["ר"] == pytest.approx(at["י"] + wide["י"], abs=0.05)


# ---- zapis -------------------------------------------------------------------------------------------

@pytest.mark.parametrize("meant", [False, True])
@pytest.mark.parametrize("old, new", [("איש אחד", "איש זקן אחד"), ("(תל אביב)", "(ירושלים)"), ("רפואה ", ""), ("2024", "1999"), ("Hello my son", "Hello [dear] son"),
                                      ("בבית חדש", "בבית (חדש) עם גינה, 3 עצים ושני כלבים גדולים")])
def test_hebrew_change_reads_back(old, new, meant):
    doc = paragraph_page(HEBREW, meant)
    c = content(doc)
    got, typed, _ = rewrite(doc, c, old, new)
    assert got == [HEBREW.replace(old, new), "סוף"] and not typed.lost


@pytest.mark.parametrize("meant", [False, True])
@pytest.mark.parametrize("old, new", [("رجل", "رجل كريم"), ("(القاهرة)", "(الجزيرة)"), ("صغيرة ", ""), ("2024", "1999"), ("مع الأولاد", "مع لا أحد"),
                                      ("الحقل", "الحل"), ("ثم عاد بعد شهر", "ثم رجع وكتب رسالة طويلة إلى صديقه القديم في تلك المدينة")])
def test_arabic_change_reads_back(old, new, meant):
    doc = paragraph_page(ARABIC, meant)
    c = content(doc)
    got, typed, _ = rewrite(doc, c, old, new)
    assert [unicodedata.normalize("NFC", s) for s in got] == [ARABIC.replace(old, new), "نهاية"] and not typed.lost


def pixels(doc, pno=0):
    pix = doc[pno].get_pixmap(dpi=100, alpha=False)
    return pix.samples


def different(a, b):
    return sum(abs(x - y) > 60 for x, y in zip(a, b))


@pytest.mark.parametrize("meant", [False, True])
def test_new_letters_look_like_the_same_text_set_at_once(meant):
    old, new = "كان الولد يكتب كل يوم", "كان الولد يلعب كل يوم"
    known = (380, 100, 12, "يلعب بالكرة")                   # z tych słów wiadomo, jak wyglądają litery
    doc = page([(380, 200, 14, old), known], meant)
    c = content(doc)
    got, typed, pno = rewrite(doc, c, "يكتب", "يلعب")
    assert got[0] == new and not typed.foreign and not typed.lost
    want = page([(380, 200, 14, new), known], meant)
    assert different(pixels(doc, pno), pixels(want)) < 30 < different(pixels(page([(380, 200, 14, old), known], meant)), pixels(want))


def test_letters_change_their_shape_next_to_new_ones():
    """Ostatnia litera wyrazu po dopisaniu staje się środkową."""
    doc = page([(380, 200, 14, "بيت"), (380, 160, 14, "بيتنا كبير"), (380, 100, 14, "بيتي")], True)
    c = content(doc)
    p = next(o for i in c.lines if (o := c.paragraph(c.obj(i))) and c.text(o) == "بيت")
    q = c.retyped(p, "بيتنا")
    typed = c.typed(q, "بيتنا")
    assert not typed.foreign and not typed.lost
    pno = apply_delta(doc, 0, c.delta(tuple(c.settled([q])), draw.Images()))
    want = page([(380, 200, 14, "بيتنا"), (380, 160, 14, "بيتنا كبير"), (380, 100, 14, "بيتي")], True)
    assert different(pixels(doc, pno), pixels(want)) < 30


def test_word_with_unknown_letters_is_written_in_a_similar_font():
    doc = page([(380, 200, 14, "كتاب جديد")], True)
    c = content(doc)
    got, typed, pno = rewrite(doc, c, "جديد", "ضخم")
    assert got == ["كتاب ضخم"] and {f for _, f in typed.foreign} == {"Arial"} and not typed.lost
    want = page([(380, 200, 14, "كتاب ضخم")], True)
    assert different(pixels(doc, pno), pixels(want)) < 30   # ta sama czcionka, te same kształty


def test_lam_and_alef_join():
    doc = page([(380, 200, 14, "سلسا")], True)
    c = content(doc)
    got, typed, pno = rewrite(doc, c, "سلسا", "سلا")
    assert got == ["سلا"] and not typed.lost
    assert different(pixels(doc, pno), pixels(page([(380, 200, 14, "سلا")], True))) < 30


def test_the_right_end_of_a_line_stays():
    doc = page([(380, 200, 14, "שורה אחת בלבד")])
    c = content(doc)
    old = c.lines[min(c.lines)].a1
    _, _, pno = rewrite(doc, c, "אחת", "ארוכה מאוד אחת")
    c2 = content(doc, pno)
    assert c2.lines[min(c2.lines)].a1 == pytest.approx(old, abs=0.3) and c2.lines[min(c2.lines)].a0 < c.lines[min(c.lines)].a0 - 50


def test_lines_before_the_change_keep_their_bytes():
    doc = paragraph_page(ARABIC)
    before = doc[0].read_contents().split(b"\n")[1]
    c = content(doc)
    _, _, pno = rewrite(doc, c, "بعد شهر", "بعد شهر طويل")
    assert before in doc[pno].read_contents()


def test_vowels_of_a_new_word_stand_at_their_heights():
    got = fallback.shape(content(page([(380, 200, 14, "كتاب")])).font(part(content(page([(380, 200, 14, "كتاب")])), "كتاب")), "كِتَابٌ")
    assert got is not None
    name, clusters = got
    assert name == "Arial" and [c.start for c in clusters] == sorted(c.start for c in clusters) and clusters[-1].end == 7
    assert sum(len(c.glyphs) > 1 for c in clusters) == 3    # litera i jej samogłoska razem
    assert sum(c.width for c in clusters) == pytest.approx(sum(g[2] for c in clusters for g in c.glyphs if g[2] > 0), abs=0.15)


@pytest.mark.parametrize("word", ["كِتَابٌ", "كَتَّبَ", "سَلَّمَ"])
def test_vowels_are_saved_and_read(word):
    doc = page([(380, 200, 14, "هذا كتاب جديد"), (380, 100, 14, "נספח")], True)
    c = content(doc)
    got, typed, pno = rewrite(doc, c, "كتاب", word)
    assert [unicodedata.normalize("NFC", s) for s in got] == [f"هذا {unicodedata.normalize('NFC', word)} جديد", "נספח"] and not typed.lost
    doc2 = fitz.open("pdf", doc.tobytes())
    got = rewrite(doc2, content(doc2, pno), "هذا", "ذلك")[0] if pno == 0 else read(content(doc2, pno))
    assert unicodedata.normalize("NFC", got[0].split(" ")[1]) == unicodedata.normalize("NFC", word)


def test_rise_is_put_back():
    """Wysokość zmieniona dla samogłosek nie zostaje dla następnych napisów."""
    doc = page([(380, 200, 14, "هذا كتاب جديد")], True, b"BT /F0 12 Tf 1 0 0 1 40 40 Tm <0024> Tj ET")
    c = content(doc)
    low = [i for i in c.lines if round(c.lines[i].b) == 40][0]
    _, _, pno = rewrite(doc, c, "كتاب", "كِتَابٌ")
    c2 = content(doc, pno)
    assert any(abs(n.text.rise) > 0.1 for n in c2.dom.nodes if n.text is not None)
    last = [i for i in c2.lines if round(c2.lines[i].b) == 40]
    assert len(last) == 1 and c2.dom.nodes[last[0]].text.rise == 0 and c.lines[low].a0 == pytest.approx(c2.lines[last[0]].a0)


def test_rewriting_the_same_text_changes_nothing():
    doc = paragraph_page(HEBREW)
    c = content(doc)
    p = part(c, HEBREW)
    assert c.same(c.retyped(p, HEBREW)) and c.rewritten(c.retyped(p, HEBREW)) is None


def test_part_of_the_paragraph_in_another_color():
    doc = paragraph_page(ARABIC)
    c = content(doc)
    p = part(c, ARABIC)
    k = ARABIC.index("صغيرة")
    q = c.retyped(p, ARABIC, ((k, ""), (5, "#ff0000")))
    pno = apply_delta(doc, 0, c.delta(tuple(c.settled([q])), draw.Images()))
    assert read(content(doc, pno))[0] == ARABIC
    red = {c_ for b in doc[pno].get_text("rawdict")["blocks"] for ln in b.get("lines", ()) for s in ln["spans"] if s["color"] == 0xFF0000
           for c_ in "".join(x["c"] for x in s["chars"])}
    assert red and {unicodedata.normalize("NFKC", x) for x in red} - {" "} == set("صغيرة")


# ---- okno --------------------------------------------------------------------------------------------

def test_typing_in_the_window(editor, tmp_path):  # noqa: F811
    v = opened(editor, tmp_path, paragraph_page(HEBREW)).v
    p = part(v.content, HEBREW)
    v.begin_line(v.content.obj(p.part.node))
    assert v.editing and v.flowing and written(v._item.document()) == HEBREW
    cur = v._item.textCursor()
    cur.setPosition(HEBREW.index("איש") + 3)
    v._item.setTextCursor(cur)
    v._item.insert(" זקן")
    assert written(v._item.document()) == HEBREW.replace("איש", "איש זקן", 1)
    rows = v._rows()
    assert len(rows) >= len(p.part.para) and max(r.x + r.width for r in rows) - min(r.x + r.width for r in rows) < 4 * 96 / 72    # prawy koniec równy
    QTest.keyClick(v, Qt.Key_Escape)
    (o,) = [o for o in v.changed().values() if o.part.into is None]
    assert o.part.text == HEBREW.replace("איש", "איש זקן", 1) and o.part.para == p.part.para


def test_enter_finishes_a_single_line(editor, tmp_path):  # noqa: F811
    v = opened(editor, tmp_path, page([(380, 200, 14, "שלום עולם"), (380, 100, 14, "סוף")])).v
    v.begin_line(v.content.obj(part(v.content, "שלום עולם").part.node))
    assert v.editing and v.flowing and not v.breaking
    v._item.insert("\nא")                                  # wklejony podział wiersza staje się odstępem
    assert "\n" not in written(v._item.document()) and written(v._item.document()).endswith("א")
    v._item.setFocus()
    QTest.keyClick(v.viewport(), Qt.Key_Return)
    assert not v.editing


def test_hebrew_font_of_a_new_letter_follows_the_line():
    doc = page([(380, 200, 14, "שלום")])
    c = content(doc)
    got, typed, _ = rewrite(doc, c, "שלום", "שלום גץ")
    assert got == ["שלום גץ"] and not typed.lost
    assert fallback.similar(c.font(part(c, "שלום")))[0] == "Arial"
