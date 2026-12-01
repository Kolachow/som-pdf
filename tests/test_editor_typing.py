"""Pisanie na płótnie: kursor widoczny na każdym tle, kursor myszy nad tekstem, kolor tylko nowego albo zaznaczonego tekstu."""
from __future__ import annotations

import json
from dataclasses import replace

import pymupdf as fitz
import pytest
from PySide6.QtCore import QEvent, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QMouseEvent, QPainter, QTextCursor, qGray
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox

from spinacz.editor import draw, typeset
from spinacz.editor.canvas import evened, opposite
from spinacz.editor.objects import RECT, TEXT, UNKNOWN, Obj, from_json, ink_of, inks, to_json

from test_edit import raw
from test_edit_text import strings
from test_editor import ID, app, clip, editor, win, written  # noqa: F401 – wspólne przygotowanie
from test_editor_content import content, opened
from test_editor_parts import result
from test_editor_text import THREE, changed, line, settle

RED, BLUE = "#FF0000", "#0000FF"


@pytest.fixture(autouse=True)
def said(monkeypatch, app):
    out: "list[str]" = []
    monkeypatch.setattr(QMessageBox, "information", staticmethod(lambda *a: out.append(a[2])))
    return out


def mark(e, a: int, b: int) -> None:
    """Zaznacza w polu znaki od a do b (a = b – samo miejsce)."""
    c = e.v._item.textCursor()
    c.setPosition(a)
    c.setPosition(b, QTextCursor.KeepAnchor)
    e.v._item.setTextCursor(c)
    e.v.caret_moved()


def spans(doc, n) -> "list[tuple[str, str]]":
    """Kolejne kawałki tekstu strony i ich kolory."""
    out: "list[list[str]]" = []
    for t in doc[n].get_texttrace():
        color = "#%02X%02X%02X" % tuple(round(255 * x) for x in (t["color"] * 3 if len(t["color"]) == 1 else t["color"]))
        text = "".join(chr(c[0]) for c in t["chars"])
        if out and out[-1][1] == color:
            out[-1][0] += text
        else:
            out.append([text, color])
    return [tuple(x) for x in out]


def editing(editor, tmp_path, doc=None, at=(50, 147)):
    e = opened(editor, tmp_path, doc or raw(THREE))
    e.click(*at)
    e.key(Qt.Key_F2)
    assert e.v.editing
    return e


# ---- kolory kawałków -----------------------------------------------------------------------------------

def test_inks_are_joined():
    assert inks([(1, ""), (2, RED), (0, BLUE), (1, RED), (3, "")]) == ((1, ""), (3, RED))
    assert inks([(4, "")]) == () == inks([])
    assert [ink_of(((1, ""), (2, RED)), i) for i in range(4)] == ["", RED, RED, ""]
    assert evened("a b", [RED, "", RED]) == (RED, []) and evened("ab", ["", RED]) == ("", ["", RED])
    assert evened("ab", ["", ""]) == ("", ["", ""])


def test_colour_concerns_only_what_is_typed_next(editor, tmp_path):
    e = editing(editor, tmp_path)
    e.type("abc")
    e.d.props.line_fill._pick(RED)
    assert e.v.editing and e.d.props.line_fill.color == RED
    e.type("de")
    (o,) = [e.v.selected()[0]]
    assert (o.part.text, o.part.inks, o.fill) == ("abcde", ((3, ""), (2, RED)), "#000000")
    e.d.props.line_fill._pick(BLUE)
    e.type("f")
    e.v.finish_text()
    assert e.objs[0].part.inks == ((3, ""), (2, RED), (1, BLUE))
    assert e.d.props.line_fill.color == UNKNOWN             # wiersz w kilku kolorach
    doc, n = result(e)
    assert spans(doc, n) == [("Pierwszy wierszabc", "#000000"), ("de", RED), ("f", BLUE), ("Trzeci", "#000000")]


def test_colour_of_a_selected_fragment(editor, tmp_path):
    e = editing(editor, tmp_path)
    mark(e, 4, 6)
    e.d.props.line_fill._pick(RED)
    (o,) = e.v.selected()
    assert o.part.text is None and o.part.inks == ((4, ""), (2, RED)) and o.fill == "#000000"
    assert not e.d.props.btn_restore.isHidden()
    e.v.finish_text()
    doc, n = result(e)
    assert spans(doc, n) == [("Pierwszy wierszAla ", "#000000"), ("ma ", RED), ("kotaTrzeci", "#000000")]
    plain = raw(THREE)
    assert doc[n].get_text() == plain[0].get_text()
    a, b = doc[n].get_pixmap(), plain[0].get_pixmap()
    dots = [(x, y) for x in range(300) for y in range(300) if a.pixel(x, y) != b.pixel(x, y)]
    assert dots and all(40 < x < 64 and 135 < y < 155 for x, y in dots)       # nic poza literami „ma”


def test_whole_selection_is_the_whole_line(editor, tmp_path):
    e = editing(editor, tmp_path)
    mark(e, 0, 11)
    e.d.props.line_fill._pick(RED)
    e.v.finish_text()
    (o,) = e.objs
    assert (o.fill, o.part.inks, o.part.text) == (RED, (), None)


def test_same_colour_as_the_line_can_be_chosen(editor, tmp_path):
    e = editing(editor, tmp_path)
    mark(e, 0, 3)
    e.d.props.line_fill._pick(RED)
    mark(e, 1, 2)
    e.d.props.line_fill._pick("#000000")
    e.v.finish_text()
    assert e.objs[0].part.inks == ((1, RED), (1, "#000000"), (1, RED))


def test_colour_of_the_whole_object_clears_its_pieces(editor, tmp_path):
    e = editing(editor, tmp_path)
    mark(e, 0, 3)
    e.d.props.line_fill._pick(RED)
    e.v.finish_text()
    assert e.objs[0].part.inks
    e.d.props.line_fill._pick(BLUE)
    (o,) = e.objs
    assert (o.fill, o.part.inks) == (BLUE, ())
    e.d.undo()
    assert e.objs[0].part.inks == ((3, RED),) and e.objs[0].fill == "#000000"
    e.d.undo()
    assert not e.objs


def test_colours_come_back_in_the_field(editor, tmp_path):
    e = editing(editor, tmp_path)
    mark(e, 4, 6)
    e.d.props.line_fill._pick(RED)
    e.v.finish_text()
    e.key(Qt.Key_F2)
    assert settle(lambda: e.d.props.line_fill.color == UNKNOWN)
    mark(e, 5, 5)
    assert settle(lambda: e.d.props.line_fill.color == RED)
    e.type("X")                                             # w środku czerwonego – czerwone
    mark(e, 1, 1)
    e.type("Y")
    assert settle(lambda: e.d.props.line_fill.color == "#000000")
    e.v.finish_text()
    (o,) = e.objs
    assert (o.part.text, o.part.inks) == ("AYla mXa kota", ((5, ""), (3, RED)))


def test_untouched_again_after_the_colour_is_undone(editor, tmp_path):
    e = editing(editor, tmp_path)
    mark(e, 4, 6)
    e.d.props.line_fill._pick(RED)
    e.key(Qt.Key_Z, Qt.ControlModifier)
    e.v.finish_text()
    assert not e.objs


def test_whole_line_colour_and_pieces_together(editor, tmp_path):
    e = opened(editor, tmp_path, raw(THREE))
    e.click(50, 147)
    e.d.props.line_fill._pick(BLUE)
    e.key(Qt.Key_F2)
    assert e.v._item.textCursor().charFormat().foreground().color() == QColor(BLUE)
    mark(e, 11, 11)
    e.type("!")
    mark(e, 0, 1)
    e.d.props.line_fill._pick(RED)
    e.v.finish_text()
    (o,) = e.objs
    assert (o.fill, o.part.text, o.part.inks) == (BLUE, "Ala ma kota!", ((1, RED),))
    doc, n = result(e)
    assert spans(doc, n) == [("Pierwszy wiersz", "#000000"), ("A", RED), ("la ma kota!", BLUE), ("Trzeci", "#000000")]


def test_substitute_font_in_colour(editor, tmp_path):
    e = editing(editor, tmp_path)
    mark(e, 11, 11)
    e.d.props.line_fill._pick(RED)
    e.v._item.insert(" żółw")
    e.v.finish_text()
    doc, n = result(e)
    found = spans(doc, n)
    assert found[1][1] == RED and found[1][0].replace(" ", "") == "żółw" and found[2] == ("Trzeci", "#000000")


@pytest.mark.parametrize("before, code", [
    (b"", b"1 0 0 rg"), (b"0.5 g ", b"1 0 0 rg"), (b"0 1 0 rg ", b"1 0 0 rg"), (b"1 0 1 0 k ", b"0 1 1 0 k"),
    (b"1 Tr 0 0 1 RG ", b"1 0 0 RG"), (b"2 Tr 0 0 1 RG 0 0 1 rg ", b"1 0 0 rg 1 0 0 RG"), (b"2 Tr 0 1 0 RG 0 0 1 rg ", b"1 0 0 rg"),
])
def test_native_colour_of_a_piece(before, code):
    doc = raw(b"BT /helv 12 Tf " + before + b"20 150 Td (Ala ma) Tj 0 -30 Td (dalej) Tj ET")
    was = doc[0].get_pixmap(dpi=100)
    c = content(doc)
    o = line(c, 0)
    n = changed(doc, c, replace(o, part=o.part._replace(inks=((4, ""), (1, RED)))))
    assert code in doc.xref_stream(doc[n].get_contents()[-1]) or any(code in doc.xref_stream(x) for x in doc[n].get_contents())
    now = doc[n].get_pixmap(dpi=100)
    k = 100 / 72
    for y in range(was.height):                             # drugi wiersz i reszta strony bez zmian
        for x in range(was.width):
            if not (40 * k < x < 56 * k and 135 * k < y < 155 * k):
                assert was.pixel(x, y) == now.pixel(x, y)
    assert was.samples != now.samples and doc[n].get_text() == doc[0].get_text()
    again = content(doc, n)
    assert {again.text(again.obj(i)) for i in again.lines} == {"Ala ma", "dalej"}


def test_colour_that_cannot_be_restored_is_refused():
    doc = raw(b"/Cs8 cs /P1 scn BT /helv 12 Tf 20 150 Td (Ala ma) Tj ET",
              "/ColorSpace<</Cs8/Pattern>>/Pattern<</P1<</Type/Pattern/PatternType 2/Shading<</ShadingType 2/ColorSpace/DeviceRGB"
              "/Coords[0 0 300 0]/Extend[true true]/Function<</FunctionType 2/Domain[0 1]/C0[0 1 0]/C1[0 0 1]/N 1>>>>>>>>")
    c = content(doc)
    o = line(c, 0)
    n = changed(doc, c, replace(o, part=o.part._replace(inks=((1, RED),))))
    doc[n].get_pixmap()                                     # wzór wraca: jego kod jest znany
    assert spans(doc, n)[0] == ("A", RED)


def test_ligature_keeps_one_colour():
    from spinacz.edit import textline
    doc = raw(THREE)
    c = content(doc)
    o = line(c)
    typed = c.typed(replace(o, part=o.part._replace(inks=((2, RED),))), "Ala ma kota")
    (items,) = typed.items.values()                         # drugi napis bez zmian
    assert items[0] == textline.Ink(RED) and [x for x in items if isinstance(x, textline.Ink)] == [textline.Ink(RED), textline.Ink("")]
    assert b"".join(x for x in items if isinstance(x, bytes)) == b"Ala ma "
    assert not typed.shift and typed.grow == pytest.approx(0) and not typed.lost


def test_spaces_do_not_change_colour():
    from spinacz.edit import textline
    c = content(raw(THREE))
    o = line(c)
    typed = c.typed(replace(o, part=o.part._replace(inks=((3, RED), (1, ""), (2, RED)))), "Ala ma kota")
    (items,) = typed.items.values()
    assert sum(isinstance(x, textline.Ink) for x in items) == 2
    assert not c.typed(replace(o, part=o.part._replace(inks=((3, ""), (1, RED)))), "Ala ma kota").items


def test_lifted_and_moved_line_keeps_its_colours(editor, tmp_path, clip):
    e = editing(editor, tmp_path)
    mark(e, 0, 3)
    e.d.props.line_fill._pick(RED)
    e.v.finish_text()
    (o,) = e.objs
    e.v.put({o.id: o.moved(0, 20)})
    img, _ = e.v.content.sprite([e.objs[0]], e.v.images, 2.0)
    reds = sum(img.pixelColor(x, y).red() > 200 and img.pixelColor(x, y).alpha() > 200 and img.pixelColor(x, y).green() < 60
               for x in range(img.width()) for y in range(img.height()))
    assert reds > 20
    assert e.d.copy()
    doc, n = result(e)
    assert ("Ala ", RED) in spans(doc, n)


# ---- dopisany tekst ------------------------------------------------------------------------------------

def test_added_text_in_colours(editor):
    e = editor()
    e.v.set_tool(TEXT)
    e.click(60, 80)
    e.type("Raz ")
    e.d.props.color._pick(RED)
    e.type("dwa")
    mark(e, 0, 1)
    e.d.props.color._pick(BLUE)
    mark(e, 7, 7)
    e.v.finish_text()
    (o,) = e.objs
    assert (o.text, o.color, o.inks) == ("Raz dwa", "#000000", ((1, BLUE), (3, ""), (3, RED)))
    assert e.d.props.color.color == UNKNOWN
    d, n = written([replace(o, x=20, y=20)], None)
    assert spans(d, n)[1:] == [("R", BLUE), ("az ", "#000000"), ("dwa", RED)] or \
        spans(d, n) == [("R", BLUE), ("az ", "#000000"), ("dwa", RED)]


def test_first_colour_of_an_empty_text_is_the_colour_of_the_object(editor):
    e = editor()
    e.v.set_tool(TEXT)
    e.click(60, 80)
    e.d.props.color._pick(RED)
    assert e.d.props.color.color == RED
    e.type("Raz")
    e.v.finish_text()
    assert (e.objs[0].color, e.objs[0].inks) == (RED, ())


def test_other_looks_keep_the_colours(editor):
    e = editor()
    e.v.set_tool(TEXT)
    e.click(60, 80)
    e.type("Raz")
    e.d.props.color._pick(RED)
    e.d._props_changed({"size": 30.0}, "")                  # wybrany kolor czeka na następne litery
    e.type("dwa")
    e.d._props_changed({"bold": True}, "")
    e.type("3")
    e.v.finish_text()
    (o,) = e.objs
    assert (o.text, o.size, o.bold, o.inks) == ("Razdwa3", 30.0, True, ((3, ""), (4, RED)))
    e.d._props_changed({"size": 20.0}, "")
    assert e.objs[0].inks == ((3, ""), (4, RED))
    e.d.props.color._pick(BLUE)
    assert (e.objs[0].color, e.objs[0].inks) == (BLUE, ())


def test_colours_across_lines(editor):
    e = editor()
    e.v.set_tool(TEXT)
    e.click(60, 80)
    e.type("ab")
    e.key(Qt.Key_Return)
    e.type("cd")
    mark(e, 1, 4)
    e.d.props.color._pick(RED)
    e.v.finish_text()
    (o,) = e.objs
    assert o.text == "ab\ncd" and o.inks == ((1, ""), (3, RED))
    e.v.begin_text(o)
    e.v.finish_text()
    assert e.objs == (o,)                                   # samo otwarcie niczego nie zmienia


def test_colours_are_saved_with_the_object():
    o = Obj(TEXT, 1, 2, 30, 40, text="Zażółć\nשלום 😀x", font="Arial", inks=((3, RED), (4, ""), (6, "#12AB9f")))
    assert replace(from_json(to_json(o, ID), ID), id=0) == replace(o, id=0)
    assert "inks" not in to_json(replace(o, inks=()), ID)


@pytest.mark.parametrize("bad, good", [
    ([[3, "red"]], ()), ([[-5, RED], [2, BLUE]], ((2, BLUE),)), ([[1e9, RED]], ((10 ** 9, RED),)), ([], ()),
    ([[1, RED, 3]], None), (5, None), ([["x", RED]], None), ([[1, None]], ()), ([None], None), ({"a": 1}, None), ("ab", None),
])
def test_foreign_colours(bad, good):
    data = json.dumps({"m": ID, "o": {"kind": "text", "x": 0, "y": 0, "w": 9, "h": 9, "text": "ala", "inks": bad}})
    o = from_json(data, ID)
    assert (o is None) if good is None else o.inks == good
    if o is not None:
        assert typeset.measured(o).w > 1


@pytest.mark.parametrize("text", ["Ala ma kota", "ffi AV Ta", "שלום Ala", "مرحبا بالعالم", "a😀b", "日本語 한국어"])
def test_screen_and_file_have_the_same_colours(app, text):
    o = typeset.measured(Obj(TEXT, 20, 20, 1, 1, text=text, font="Segoe UI", size=30, underline=True, inks=((2, RED), (2, ""), (3, BLUE))))
    d, n = written([o], app)
    pm = d[n].get_pixmap(dpi=144)
    img = QImage(800, 800, QImage.Format_RGB32)
    img.fill(Qt.white)
    p = QPainter(img)
    p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
    p.scale(2, 2)
    draw.paint(p, o, draw.Images())
    p.end()

    def share(pixel, want) -> int:
        return sum(all(abs(a - b) < 60 for a, b in zip(pixel(x, y), want)) for x in range(0, 800, 2) for y in range(0, 200, 2))
    for want in ((255, 0, 0), (0, 0, 255), (0, 0, 0)):
        a = share(lambda x, y: pm.pixel(x, y), want)
        b = share(lambda x, y: img.pixelColor(x, y).getRgb()[:3], want)
        assert abs(a - b) < 60 + 0.25 * max(a, b), (want, a, b)
    assert sorted("".join(d[n].get_text().split())) == sorted(c for c in "".join(text.split()) if c != "😀") or "😀" in text


def test_underline_follows_the_colours(app):
    o = typeset.measured(Obj(TEXT, 20, 20, 1, 1, text="Ala ma", font="Segoe UI", size=30, underline=True, inks=((3, RED),)))
    (x0, y, w0, t, a), (x1, y1, w1, _, b) = typeset.underlines(o)
    assert (a, b) == (RED, "#000000") and y == y1 and x0 + w0 == pytest.approx(x1)
    (x, _, w, _, _), = typeset.underlines(replace(o, inks=()))
    assert x0 == pytest.approx(x) and x1 + w1 == pytest.approx(x + w, abs=0.5)


# ---- kursor pisania ------------------------------------------------------------------------------------

@pytest.mark.parametrize("c", ["#000000", "#FFFFFF", "#FF0000", "#00FF00", "#0000FF", "#808080", "#7F7F7F", "#FFFF00", "#3C3C50", "#777700"])
def test_opposite_colour_is_always_visible(c):
    a, b = QColor(c), opposite(QColor(c))
    assert abs(qGray(a.rgb()) - qGray(b.rgb())) >= 90


def test_opposite_colour_is_the_inverse():
    assert opposite(QColor("#FFFFFF")).name() == "#000000" and opposite(QColor("#102030")).name() == "#efdfcf"


def caret_pixels(e):
    """Kolory pikseli pod kursorem pisania: (z kursorem, bez)."""
    a, b = e.v._caret_line()
    out = []
    for on in (True, False):
        e.v._caret_on = on
        img = e.v.viewport().grab().toImage()
        k = img.devicePixelRatio()
        out.append([img.pixelColor(int(a.x() * k), int((a.y() + (b.y() - a.y()) * i / 10) * k)).name() for i in range(1, 10)])
    e.v._caret_on = True
    return out


@pytest.mark.parametrize("back, want", [(b"", "#000000"), (b"0 g 0 130 300 40 re f ", "#ffffff"), (b"0 0 0.4 rg 0 130 300 40 re f ", "#ffff99"),
                                        (b"0.5 g 0 130 300 40 re f ", "#000000")])
def test_caret_is_opposite_to_the_page(editor, tmp_path, back, want):
    e = opened(editor, tmp_path, raw(back + b"0.9 0.2 0.2 rg " + THREE))
    assert settle(lambda: e.v._base_scale)                  # ostry obraz, nie miniatura
    e.click(50, 147)
    e.key(Qt.Key_F2)
    mark(e, 11, 11)
    e.key(Qt.Key_End)
    assert settle(lambda: e.v._caret_color.name() == want), e.v._caret_color.name()
    assert not e.v._item.hasFocus()                         # okno nieaktywne: bez kursora
    on, off = caret_pixels(e)
    assert on == off and want not in on
    QApplication.sendEvent(e.v.viewport(), QEvent(QEvent.WindowActivate))
    e.v._item.setFocus()
    on, off = caret_pixels(e)
    assert on == [want] * 9 and want not in off
    e.v.finish_text()
    assert not e.v._caret_timer.isActive() and e.v._item is None


def test_caret_colour_follows_the_sharp_page(editor, tmp_path):
    """Pisanie zaczęte, zanim przyszedł ostry obraz strony."""
    e = opened(editor, tmp_path, raw(b"0 0 0.4 rg 0 130 300 40 re f 0.9 0.2 0.2 rg " + THREE))
    assert settle(lambda: e.v._base_scale)
    e.click(50, 147)
    e.key(Qt.Key_F2)
    assert settle(lambda: e.v._caret_color.name() == "#ffff99")
    sharp, scale = e.v.base.pixmap().toImage(), e.v._base_scale
    blank = sharp.copy()
    blank.fill(QColor("#202020"))
    e.v._show_base(blank, scale)
    assert settle(lambda: e.v._caret_color.name() != "#ffff99")
    e.v._show_base(sharp, scale)
    assert settle(lambda: e.v._caret_color.name() == "#ffff99")


def test_caret_blinks_and_shows_at_once_after_a_key(editor, tmp_path, monkeypatch):
    monkeypatch.setattr(QApplication, "cursorFlashTime", staticmethod(lambda: 1000))
    e = editing(editor, tmp_path)
    settle(lambda: e.v._caret_timer.isActive())
    assert e.v._caret_timer.interval() == 500 and e.v._caret_on
    e.v._blink()
    assert not e.v._caret_on
    e.key(Qt.Key_Left)
    assert settle(lambda: e.v._caret_on)
    monkeypatch.setattr(QApplication, "cursorFlashTime", staticmethod(lambda: 0))      # mruganie wyłączone w Windows
    e.v.finish_text()
    e.key(Qt.Key_F2)
    assert settle(lambda: e.v._caret_on) and not e.v._caret_timer.isActive()


def test_caret_of_an_added_text(editor):
    e = editor()
    e.v.add(Obj(RECT, 40, 60, 200, 80, fill="#000000", stroke=""))
    e.v.set_tool(TEXT)
    e.click(80, 90)
    assert settle(lambda: e.v._caret_color.name() == "#ffffff")
    e.type("Ala")
    a, b = e.v._caret_line()
    assert b.y() - a.y() > 5 and a.x() == pytest.approx(b.x())
    e.key(Qt.Key_Return)
    assert e.v._caret_line()[0].y() > a.y()
    e.v.finish_text()


# ---- pisany tekst nad innymi obiektami -----------------------------------------------------------------

def count(e, o, color: str) -> int:
    """Ile pikseli płótna w ramce obiektu ma ten kolor (prawie)."""
    img, want = e.v.viewport().grab().toImage(), QColor(color).getRgb()[:3]
    k = img.devicePixelRatio()
    box = e.v._to_view().mapRect(QRectF(o.x, o.y, o.w, o.h))
    return sum(all(abs(a - b) < 70 for a, b in zip(img.pixelColor(x, y).getRgb()[:3], want))
               for x in range(int(box.left() * k), int(box.right() * k)) for y in range(int(box.top() * k), int(box.bottom() * k)))


@pytest.mark.parametrize("opacity, back", [(1.0, "#00AA00"), (0.6, "#66CC66")])
def test_text_typed_on_an_added_shape_is_visible(editor, opacity, back):
    e = editor()
    e.v.add(Obj(RECT, 30, 50, 220, 120, fill="#00AA00", stroke="", opacity=opacity))
    e.v.set_tool(TEXT)
    e.click(60, 90)
    e.d.props.color._pick(RED)
    e.type("HHHHHH")
    (o,) = e.v.selected()
    assert count(e, o, RED) > 15 and count(e, o, back) > 50  # pod literami nadal widać kwadrat
    while_typing = count(e, o, RED)
    e.v.finish_text()
    assert abs(count(e, o, RED) - while_typing) < 0.3 * while_typing + 10
    (o,) = [x for x in e.objs if x.kind == TEXT]
    e.v.begin_text(o)                                       # jeszcze raz, jak po dwukliku
    mark(e, 6, 6)
    assert count(e, o, RED) > 15
    mark(e, 0, 6)
    assert count(e, o, RED) < 5 and count(e, o, back) < 100  # zaznaczenie też jest nad kwadratem
    e.v.finish_text()
    assert e.objs[-1] == o


def test_text_under_something_is_visible_while_typing(editor):
    e = editor()
    e.v.add(Obj(TEXT, 40, 60, 150, 30, text="HHHHHH", size=24, color=RED))
    e.v.add(Obj(RECT, 30, 50, 220, 120, fill="#000080", stroke=""))
    o = e.objs[0]
    assert count(e, o, RED) == 0
    e.v.begin_text(o)
    mark(e, 6, 6)
    assert count(e, o, RED) > 15
    e.v.finish_text()
    assert count(e, o, RED) == 0 and [x.kind for x in e.objs] == [TEXT, RECT]      # wraca na swoje miejsce


def test_line_of_the_page_under_a_shape_is_visible_while_typing(editor, tmp_path):
    e = opened(editor, tmp_path, raw(b"1 0 0 rg " + THREE))
    assert settle(lambda: e.v._base_scale)                  # ostry obraz, nie miniatura
    o = line(e.v.content)
    e.v.add(Obj(RECT, 5, 120, 250, 50, fill="#000080", stroke=""))
    e.v.begin_line(e.v.part(o.id))
    mark(e, 0, 0)
    box = e.v.selected()[0]
    area = replace(o, kind=RECT, x=15, y=135, w=70, h=20, part=None)
    assert box.id == o.id and count(e, area, RED) > 10
    e.v.finish_text()
    assert count(e, area, RED) == 0


def test_text_sent_to_the_back_is_not_doubled_while_typing(editor):
    e = editor()
    e.v.add(typeset.measured(Obj(TEXT, 40, 60, 150, 30, text="HHHHHH", size=24, color=RED)))
    e.d._reorder(False)
    o = e.objs[0]
    assert o.under and settle(lambda: not e.v._sinking and count(e, o, RED) > 15)      # rysuje go już strona
    e.v.begin_text(o)
    mark(e, 0, 6)
    e.key(Qt.Key_Delete)
    assert count(e, o, RED) == 0 and e.v._cover is not None
    e.key(Qt.Key_Z, Qt.ControlModifier)
    e.v.finish_text()
    assert e.v._cover is None and e.objs == (o,)


def test_only_the_canvas_draws_the_caret(editor):
    e = editor()
    e.v.set_tool(TEXT)
    e.click(60, 90)
    e.type("Ala")
    QApplication.sendEvent(e.v.viewport(), QEvent(QEvent.WindowActivate))
    e.v._item.setFocus()
    e.key(Qt.Key_End)

    def picture() -> QImage:
        img = QImage(300, 200, QImage.Format_RGB32)
        img.fill(Qt.white)
        p = QPainter(img)
        p.scale(0.7, 0.7)
        e.v._item.draw(p)
        p.end()
        return img
    shown = picture()
    e.v._item.clearFocus()
    assert e.v.editing and shown == picture()


# ---- kursor myszy --------------------------------------------------------------------------------------

def hover(e, x, y, buttons=Qt.NoButton):
    p = e.point(x, y) if hasattr(e, "point") else e.v._to_view().map(QPointF(x, y))
    ev = QMouseEvent(QEvent.MouseMove, QPointF(p), QPointF(e.v.viewport().mapToGlobal(QPointF(p))), Qt.NoButton, buttons, Qt.NoModifier)
    QApplication.sendEvent(e.v.viewport(), ev)
    return e.v.viewport().cursor().shape()


def test_mouse_over_the_text_being_typed(editor, tmp_path):
    e = opened(editor, tmp_path, raw(THREE))
    e.click(50, 147)
    assert hover(e, 50, 147) == Qt.SizeAllCursor            # zaznaczony wiersz można przesuwać
    e.key(Qt.Key_F2)
    assert hover(e, 50, 147) == Qt.IBeamCursor
    assert hover(e, 150, 60) == Qt.ArrowCursor
    assert hover(e, 30, 147) == Qt.IBeamCursor
    e.v.finish_text()
    assert hover(e, 50, 147) == Qt.SizeAllCursor


def test_mouse_selecting_text(editor, tmp_path):
    e = opened(editor, tmp_path, raw(THREE))
    e.click(50, 147)
    e.key(Qt.Key_F2)
    view = e.v._to_view()
    QTest.mousePress(e.v.viewport(), Qt.LeftButton, Qt.NoModifier, view.map(QPointF(25, 147)).toPoint())
    assert hover(e, 50, 60, Qt.LeftButton) == Qt.IBeamCursor        # zaznacza, także poza ramką
    QTest.mouseRelease(e.v.viewport(), Qt.LeftButton, Qt.NoModifier, view.map(QPointF(50, 60)).toPoint())
    assert hover(e, 50, 60) == Qt.ArrowCursor and e.v.editing


def test_mouse_over_an_added_text(editor):
    e = editor()
    e.v.set_tool(TEXT)
    e.click(60, 80)
    e.type("Dopisany tekst")
    (o,) = e.v.selected()
    assert hover(e, *o.center) == Qt.IBeamCursor
    assert hover(e, o.x + o.w + 60, o.y + o.h + 60) != Qt.SizeAllCursor
