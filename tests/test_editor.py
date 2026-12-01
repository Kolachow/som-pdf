"""Okno edycji: obiekty, tekst w pliku taki jak na ekranie, sesja z cofaniem, znak wodny, podpis i praca myszą."""
from __future__ import annotations

import json
import math
import os
import time
from dataclasses import replace

import pymupdf as fitz
import pytest

from spinacz import pdfcore
from spinacz.edit import overlay as ov
from spinacz.editor.objects import (ARROW, ELLIPSE, IMAGE, INK, LINE, RECT, SIGNATURE, TEXT, WATERMARK, Obj, from_json, ink,
                                    normalized, to_json)

os.environ.setdefault("QT_QPA_FONTDIR", os.path.join(os.environ.get("SystemRoot", ""), "Fonts"))   # gdy inny test wybrał „offscreen”

ID = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)


@pytest.fixture(scope="module")
def app():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def make(path, pages=3, size=(300, 400), rotate=0, crop=None, **save):
    d = fitz.open()
    for i in range(pages):
        p = d.new_page(width=size[0], height=size[1])
        p.insert_text((20, 100), f"Strona {i + 1}", fontsize=20)
        if crop:
            p.set_cropbox(fitz.Rect(crop))
        p.set_rotation(rotate)
    d.save(str(path), **save)
    d.close()
    return str(path)


def same(a: Obj, b: Obj) -> bool:
    return replace(a, id=0) == replace(b, id=0)


# ---------------------------------------------------------------------- obiekty

def test_json_round_trip():
    for o in (Obj(TEXT, 1, 2, 30, 40, text="Zażółć\nשלום", font="Arial", size=12.5, bold=True, angle=-30.0, opacity=.5),
              Obj(LINE, 10, 10, -5, 7, stroke="#FF0000", dash="dot"), Obj(IMAGE, 0, 0, 5, 5, image="SoMX0123", under=True),
              replace(ink([[(1, 1), (5, 8), (9, 2)], [(3, 3)]], stroke="#123456"), role=SIGNATURE)):
        assert same(from_json(to_json(o, ID), ID), o)


@pytest.mark.parametrize("data", ["", "null", "[]", "{}", '{"m":[1,0,0,1,0,0]}', '{"m":[1,0,0],"o":{"kind":"rect"}}',
                                  '{"m":[1,0,0,1,0,0],"o":{"kind":"zlo","x":0,"y":0,"w":1,"h":1}}',
                                  '{"m":[1,0,0,1,0,0],"o":{"kind":"rect","x":0,"y":0,"w":-1,"h":1}}',
                                  '{"m":[1,0,0,1,0,0],"o":{"kind":"rect","x":NaN,"y":0,"w":1,"h":1}}',
                                  '{"m":[1,0,0,1,0,0],"o":{"kind":"rect","x":1e99,"y":0,"w":1,"h":1}}',
                                  '{"m":[1,0,0,1,0,0],"o":{"kind":"ink","x":0,"y":0,"w":1,"h":1,"points":[[["a"]]]}}',
                                  '{"m":[1,0,0,1,0,0],"o":{"kind":"rect","x":0,"y":0,"w":1,"h":1,"points":5}}',
                                  '{"m":[0,0,0,0,0,0],"o":5}'])
def test_foreign_data_is_rejected(data):
    assert from_json(data, ID) is None


def test_foreign_values_are_limited():
    o = from_json(json.dumps({"m": ID, "o": {"kind": "text", "x": 0, "y": 0, "w": 9, "h": 9, "opacity": 7, "size": 1e5, "align": "x",
                                             "dash": "z", "color": "red", "stroke": "javascript:", "nieznane": 1}}), ID)
    assert (o.opacity, o.size, o.align, o.dash, o.color, o.stroke) == (1.0, 2000.0, "left", "", "#000000", "")


def test_object_follows_rotated_page():
    """Strona obrócona w innym programie: obiekt jest w tym samym miejscu treści."""
    d = fitz.open()
    d.new_page(width=300, height=400)
    before = ov.page_matrix(d, 0)
    o = Obj(RECT, 20, 30, 60, 40, angle=10.0)
    data = to_json(o, before)
    d[0].set_rotation(90)
    after = ov.page_matrix(d, 0)
    moved = from_json(data, after)
    assert normalized(moved.angle - o.angle) == 90
    from spinacz.edit.dom import apply
    old = [apply(before, *c) for c in o.corners()]
    new = [apply(after, *c) for c in moved.corners()]
    assert all(math.dist(a, b) < 1e-3 for a, b in zip(old, new))
    line = from_json(to_json(Obj(LINE, 10, 20, 50, -5), before), after)
    assert all(math.dist(apply(after, *a), apply(before, *b)) < 1e-3 for a, b in zip(line.corners(), [(10, 20), (60, 15)]))


def test_hit():
    frame = Obj(RECT, 10, 10, 100, 60, width=2.0)
    assert frame.hit(10, 40, 2) and not frame.hit(60, 40, 2)            # pusta ramka – tylko linia
    assert replace(frame, fill="#FFFFFF").hit(60, 40, 2)
    assert Obj(ELLIPSE, 0, 0, 100, 100, fill="#000000").hit(50, 50, 0)
    assert not Obj(ELLIPSE, 0, 0, 100, 100, fill="#000000").hit(3, 3, 0)
    assert Obj(LINE, 0, 0, 100, 100).hit(51, 50, 2) and not Obj(LINE, 0, 0, 100, 100).hit(70, 50, 2)
    turned = Obj(TEXT, 0, 40, 100, 20, angle=90.0)
    assert turned.hit(50, 5, 0) and not turned.hit(5, 50, 0)
    assert ink([[(0, 0), (100, 0)]], width=3.0).hit(50, 1, 1)


# ---------------------------------------------------------------------- tekst

TEXTS = ["Zażółć gęślą jaźń", "ffi AV Ta 0123", "Привет, мир", "Ελληνικά ώ", "שלום עולם", "مرحبا بالعالم", "हिन्दी", "日本語 한국어",
         "Ś\nŁ", "a  b", "Tiếng Việt", "ﷺ ﷽"]


def written(objs, app, size=(400, 400), rotate=0):
    from spinacz.editor import draw, typeset
    d = fitz.open()
    d.new_page(width=size[0], height=size[1]).set_rotation(rotate)
    pool, images = typeset.FontPool(), draw.Images()
    for o in objs:
        if o.kind == TEXT:
            pool.add(o)
    n = ov.apply(d, 0, draw.compose(tuple(objs), ov.page_matrix(d, 0), pool, images))
    return d, n


@pytest.mark.parametrize("text", TEXTS)
def test_text_can_be_read_back(app, text):
    from spinacz.editor import typeset
    o = typeset.measured(Obj(TEXT, 20, 20, 1, 1, text=text, font="Segoe UI", size=18))
    d, n = written([o], app)
    got = d[n].get_text()
    assert "".join(sorted("".join(got.split()))) == "".join(sorted("".join(text.split())))
    for f in d.get_page_fonts(n):
        assert f[1] != "n/a"                                            # osadzona
    words = d[n].get_text("words")
    assert words and all(15 < w[0] < 15 + o.w + 10 and 10 < w[1] < 25 + o.h for w in words)


@pytest.mark.parametrize("text", ["日本語 한국어 日", "नमस्ते हिन्दी क्षत्रिय किकि हि", "ab 日 क्षb 日本 ab"])
def test_text_with_substitute_fonts_keeps_order(app, text):
    from spinacz.editor import typeset
    o = typeset.measured(Obj(TEXT, 20, 20, 1, 1, text=text, font="Segoe UI", size=18))
    d, n = written([o], app, (600, 200))
    assert "".join(d[n].get_text().split()) == "".join(text.split())


def test_emoji_is_a_picture_and_text_around_stays(app):
    from spinacz.editor import typeset
    o = typeset.measured(Obj(TEXT, 20, 20, 1, 1, text="przed 😀🎉 po", font="Segoe UI", size=24))
    d, n = written([o], app)
    assert "przed" in d[n].get_text() and "po" in d[n].get_text() and d.get_page_images(n)


def test_variable_font_as_shapes(app):
    from spinacz.editor import typeset
    if "Bahnschrift" not in typeset.families():
        pytest.skip("brak czcionki")
    o = typeset.measured(Obj(TEXT, 20, 20, 1, 1, text="Zmienna ąę", font="Bahnschrift", size=24))
    d, n = written([o], app)
    assert [f[2] for f in d.get_page_fonts(n)] == ["Type3"] and "Zmienna ąę" in d[n].get_text()


def test_font_is_a_subset(app):
    from spinacz.editor import typeset
    d, n = written([typeset.measured(Obj(TEXT, 20, 20, 1, 1, text="Ala", font="Arial", size=24))], app)
    assert len(d.extract_font(d.get_page_fonts(n)[0][0])[3]) < 60_000


def test_same_font_once_for_many_objects(app):
    from spinacz.editor import typeset
    objs = [typeset.measured(Obj(TEXT, 20, 30 * i, 1, 1, text=f"wiersz {i}", font="Arial", size=12)) for i in range(5)]
    d, n = written(objs, app)
    assert len(d.get_page_fonts(n)) == 1


@pytest.mark.parametrize("text", ["\t", "a\x00b\x07c", " ", "\n\n", "\ud800", "​‏⁦", "x" * 3000])
def test_odd_text_does_not_break_the_page(app, text):
    from spinacz.editor import typeset
    from spinacz.editor.canvas import plain
    o = typeset.measured(Obj(TEXT, 20, 20, 200, 1, text=plain(text), font="Arial", size=10, wrap=True))
    d, n = written([o], app)
    d[n].get_pixmap()
    assert "\x00" not in o.text and "\t" not in o.text


def test_unknown_font_is_replaced(app):
    from spinacz.editor import typeset
    o = typeset.measured(Obj(TEXT, 20, 20, 1, 1, text="Nieznana", font="Takiej Czcionki Nie Ma 77", size=18))
    d, n = written([o], app)
    assert "Nieznana" in d[n].get_text()


def test_wrapped_text_keeps_width_and_alignment(app):
    from spinacz.editor import typeset
    o = typeset.measured(Obj(TEXT, 50, 20, 120, 1, text="kilka słów, które się nie zmieszczą w jednym wierszu", font="Arial", size=14, wrap=True))
    assert o.w == 120 and o.h > 40
    d, n = written([o], app)
    assert all(48 < w[0] and w[2] < 172 for w in d[n].get_text("words"))
    for align, side in (("left", 0), ("right", 2)):
        a = typeset.measured(replace(o, text="אב", align=align))            # strona znaczy to samo w piśmie od prawej
        d, n = written([a], app)
        x = d[n].get_text("words")[0][side]
        assert abs(x - (50 if align == "left" else 170)) < 3


def test_growing_text_keeps_its_anchor(app):
    from spinacz.editor import typeset
    o = typeset.measured(Obj(TEXT, 100, 20, 1, 1, text="ab", font="Arial", size=14, align="right"))
    longer = typeset.measured(replace(o, text="abcdef"))
    assert abs((o.x + o.w) - (longer.x + longer.w)) < 1e-6
    turned = replace(o, angle=90.0, align="left")
    longer = typeset.measured(replace(turned, text="abcdef"))
    assert math.dist(turned.corners()[0], longer.corners()[0]) < 1e-6


def test_restricted_font(app, monkeypatch):
    from spinacz.editor import typeset

    class Raw:
        def __init__(self, kind):
            self.kind = kind

        def fontTable(self, tag):
            return b"\0" * 8 + self.kind.to_bytes(2, "big") if tag == "OS/2" else b""
    for kind, ok in ((0, True), (2, False), (4, True), (8, True), (6, True)):
        typeset._embed.pop("Próbna", None)
        monkeypatch.setattr(typeset.QRawFont, "fromFont", staticmethod(lambda f, kind=kind: Raw(kind)))
        assert typeset.embeddable("Próbna") is ok
    typeset._embed.pop("Próbna", None)


@pytest.mark.parametrize("rotate", [0, 90, 180, 270])
def test_screen_and_file_look_the_same(app, rotate):
    from PySide6.QtGui import QColor, QImage, QPainter
    from spinacz.editor import draw, typeset
    objs = [typeset.measured(Obj(TEXT, 20, 20, 1, 1, text="Zażółć AV ffi", font="Arial", size=20, underline=True, color="#203080")),
            typeset.measured(Obj(TEXT, 20, 60, 150, 1, text="Tekst zawijany w polu", font="Arial", size=14, wrap=True, angle=15.0)),
            Obj(RECT, 30, 130, 100, 50, fill="#FFE0B0", stroke="#C0281C", width=4.0, opacity=.5, angle=20.0),
            Obj(ELLIPSE, 160, 130, 90, 50, width=2.0, dash="dash"), Obj(LINE, 30, 220, 120, 30, dash="dot", width=3.0),
            Obj(ARROW, 180, 260, 90, -40, width=4.0, opacity=.5), ink([[(30, 280), (60, 250), (90, 300), (130, 270)]], width=3.0)]
    w, h = (400, 320) if rotate in (90, 270) else (320, 400)
    d, n = written(objs, app, (w, h), rotate)
    pix = d[n].get_pixmap(matrix=fitz.Matrix(2, 2))
    img = QImage(pix.width, pix.height, QImage.Format_RGB888)
    img.fill(QColor("white"))
    p = QPainter(img)
    p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
    p.scale(2, 2)
    for o in objs:
        draw.paint(p, o, draw.Images())
    p.end()
    line = img.bytesPerLine()
    raw = bytes(img.constBits())
    bits = b"".join(raw[y * line:y * line + 3 * pix.width] for y in range(pix.height))
    far = sum(abs(a - b) > 110 for a, b in zip(bits, pix.samples))
    # bez okien systemu (QT_QPA_PLATFORM=offscreen) litery na ekranie rysuje FreeType, trochę inaczej niż DirectWrite
    assert far < pix.width * pix.height * (0.004 if app.platformName() == "windows" else 0.008)


def test_figure_has_one_opacity(app):
    """Wypełnienie i linia półprzezroczystej figury nie prześwitują przez siebie."""
    d, n = written([Obj(RECT, 50, 50, 100, 100, fill="#FF0000", stroke="#FF0000", width=20.0, opacity=.5)], app)
    pix = d[n].get_pixmap()
    assert pix.pixel(55, 100) == pix.pixel(100, 100) == pix.pixel(45, 100)


# ---------------------------------------------------------------------- obrazy

def test_inserted_page_keeps_orientation_and_transparency(app):
    from spinacz.editor import draw, typeset
    src = fitz.open()
    p = src.new_page(width=200, height=100)
    p.draw_rect((0, 0, 100, 100), fill=(1, 0, 0), color=None)
    p.set_rotation(90)                                                  # na ekranie: 100 × 200, czerwone na górze
    images = draw.Images()
    name, w, h = images.add_page(src)
    assert (w, h) == (100, 200)
    d = fitz.open()
    d.new_page(width=300, height=300).draw_rect((0, 0, 300, 300), fill=(0, 1, 0), color=None)
    o = Obj(IMAGE, 50, 50, 100, 200, image=name)
    n = ov.apply(d, 0, draw.compose((o,), ov.page_matrix(d, 0), typeset.FontPool(), images))
    pix = d[n].get_pixmap()
    assert pix.pixel(100, 100) == (255, 0, 0) and pix.pixel(100, 200) == (0, 255, 0)
    img = images.view(name, w, h)
    assert img.pixelColor(img.width() // 2, 5).red() == 255 and img.pixelColor(img.width() // 2, img.height() - 5).alpha() == 0


@pytest.mark.parametrize("rotate", [0, 90, 180, 270])
def test_inserted_page_turns_like_on_screen(app, rotate):
    from spinacz.editor import draw, typeset
    src = fitz.open()
    p = src.new_page(width=220, height=120)
    p.draw_rect((10, 10, 110, 60), fill=(1, 0, 0), color=None)
    p.add_rect_annot((120, 70, 200, 100)).update(fill_color=(0, 0, 1))
    p.set_cropbox(fitz.Rect(10, 10, 210, 110))
    p.set_rotation(rotate)
    seen = p.get_pixmap()
    images = draw.Images()
    name, w, h = images.add_page(src)
    assert (w, h) == (seen.width, seen.height) and src[0].rotation == rotate and len(list(src[0].annots())) == 1
    d = fitz.open()
    d.new_page(width=300, height=300)
    n = ov.apply(d, 0, draw.compose((Obj(IMAGE, 50, 50, w, h, image=name),), ov.page_matrix(d, 0), typeset.FontPool(), images))
    got = d[n].get_pixmap()
    for fx in (.2, .4, .6, .75, .9):
        for fy in (.2, .4, .6, .75, .9):
            a, b = got.pixel(int(50 + w * fx), int(50 + h * fy)), seen.pixel(int(w * fx), int(h * fy))
            assert all(abs(p - q) < 40 for p, q in zip(a, b)), (fx, fy)


def test_pasted_picture(app):
    from PySide6.QtGui import QColor, QImage
    from spinacz.editor import draw, typeset
    img = QImage(40, 20, QImage.Format_ARGB32)
    img.fill(QColor(0, 0, 255, 128))
    images = draw.Images()
    name, w, h = images.add_image(img)
    d = fitz.open()
    d.new_page(width=100, height=100)
    n = ov.apply(d, 0, draw.compose((Obj(IMAGE, 10, 10, 80, 40, image=name, opacity=.5),), ov.page_matrix(d, 0),
                                    typeset.FontPool(), images))
    r, g, b = d[n].get_pixmap().pixel(50, 30)
    assert b > 250 and 185 < r < 197 and 185 < g < 197                  # 50 % z 50 %


# ---------------------------------------------------------------------- sesja

class Render:
    def __init__(self):
        self.made = []

    def add_version(self, src, pno):
        self.made.append(pno)


@pytest.fixture
def session(tmp_path, app):
    from spinacz.editor.session import Session
    from spinacz.models import Workspace
    ws = Workspace()
    opened = []

    def start(path=None, **kw):
        src = pdfcore.open_source(path or make(tmp_path / f"s{len(opened)}.pdf", **kw), 0)
        opened.append(src)
        ws.register(src)
        ws.apply("x", items=[*ws.items, *(pdfcore.PageItem.make(src.sid, i) for i in range(src.page_count))],
                 order=(*ws.order, src.sid))
        return Session(ws, Render()), src
    yield start
    for s in opened:
        s.close()


def test_session_undo_and_merge(session):
    s, src = session()
    a, b = s.ws.items[:2]
    one = (Obj(RECT, 1, 1, 5, 5),)
    s.set({a.uid: one})
    s.set({a.uid: (replace(one[0], x=2.0),)}, "nudge")
    s.set({a.uid: (replace(one[0], x=3.0),)}, "nudge")                  # ten sam krok
    s.set({b.uid: one}, "nudge")                                        # inna strona – nowy krok
    assert s.objs(a)[0].x == 3.0 and s.undo() == b.uid and s.objs(b) == ()
    assert s.undo() == a.uid and s.objs(a) == one and s.undo() == a.uid and s.objs(a) == () and s.undo() is None
    assert s.redo() == a.uid and s.objs(a) == one
    s.set({b.uid: one})
    assert not s.can_redo
    assert {p.item.uid for p in s.changed()} == {a.uid, b.uid}


def test_session_result_and_reopen(session, tmp_path):
    """Zapis, ponowne otwarcie, poprawka, usunięcie obiektów – treść strony za każdym razem ta sama."""
    from spinacz.editor import typeset
    s, src = session(rotate=90, crop=(10, 10, 250, 350))
    content = src.doc[1].read_contents().strip()
    it = s.ws.items[1]
    text = typeset.measured(Obj(TEXT, 30, 40, 1, 1, text="Dopisek", font="Arial", size=14))
    s.page(it)
    s.set({it.uid: (text, Obj(RECT, 20, 20, 50, 60, fill="#FFEE00", under=True))})
    pages = s.result()
    assert list(pages) == [it.uid] and pages[it.uid] >= src.page_count and s.render.made
    items = [replace(x, page=pages.get(x.uid, x.page)) for x in s.ws.items]
    out = str(tmp_path / "wynik.pdf")
    pdfcore.write_pdf(items, s.ws.registry, out)
    s2, src2 = session(out)
    it2 = s2.ws.items[-2]
    got = s2.objs(it2)
    assert [o.kind for o in got] == [RECT, TEXT] and got[0].under and got[1].text == "Dopisek"
    assert abs(got[1].x - text.x) < .01 and abs(got[1].y - text.y) < .01
    assert "Dopisek" not in src2.doc[s2.page(it2).base].get_text()      # podstawa bez dopisków
    assert content in src2.doc[s2.page(it2).base].read_contents()
    s2.set({it2.uid: (replace(got[1], x=got[1].x + 10), got[0])})
    page = s2.result()[it2.uid]
    assert src2.doc[page].get_text().count("Dopisek") == 1
    s2.set({it2.uid: ()})
    assert s2.result()[it2.uid] == s2.page(it2).base


def test_unchanged_object_is_not_rebuilt(session):
    """Niezmieniony obiekt zostaje co do bajtu (np. gdy czcionki nie ma na tym komputerze)."""
    from spinacz.editor import typeset
    s, src = session()
    it = s.ws.items[0]
    s.page(it)
    s.set({it.uid: (typeset.measured(Obj(TEXT, 30, 40, 1, 1, text="Stary", font="Arial", size=14)),)})
    page = s.result()[it.uid]
    first = src.versions[page - src.page_count].overlay
    from spinacz.editor.session import Session
    s2 = Session(s.ws, Render())
    item = replace(it, page=page)
    objs = s2.objs(item)
    s2.set({item.uid: (*objs, Obj(RECT, 1, 1, 9, 9))})
    again = src.versions[s2.result()[item.uid] - src.page_count].overlay
    assert again.over[0] == first.over[0] and len(again.over) == 2
    assert src.versions[s2.result()[item.uid] - src.page_count].base == it.page   # wersja powstaje z oryginału, nie z poprzedniej


def test_objects_from_newer_program_survive(session):
    s, src = session()
    strange = ov.Piece('{"m":[1,0,0,1,0,0],"o":{"kind":"hologram"}}', b"q 1 0 0 rg 10 10 30 30 re f Q")
    page = pdfcore.add_version(src, ov.Version(0, ov.Overlay((), (strange,), ())))
    item = replace(s.ws.items[0], page=page)
    assert s.objs(item) == ()
    s.set({item.uid: (Obj(RECT, 100, 100, 20, 20),)})
    made = src.versions[s.result()[item.uid] - src.page_count].overlay
    assert made.over[0] == strange and len(made.over) == 2
    assert s.shown(item) != 0                                           # widać go też w edycji


def test_broken_page_is_locked(session, monkeypatch):
    s, src = session()
    monkeypatch.setattr(ov, "read", lambda *a: (_ for _ in ()).throw(RuntimeError("uszkodzona")))
    assert s.page(s.ws.items[0]).broken and s.objs(s.ws.items[0]) == ()


def test_watermark_on_many_pages_is_fast(session):
    from spinacz.editor import watermark
    s, src = session(pages=300)
    st = watermark.Settings(text="POUFNE – ściśle", font="Arial")
    changes = {it.uid: (watermark.build(st, *src.page_sizes[it.page], it.rotation, s.images),) for it in s.ws.items if not s.page(it).broken}
    s.set(changes)
    started = time.monotonic()
    pages = s.result()
    assert len(pages) == 300 and time.monotonic() - started < 15
    assert len({r.name for p in pages.values() for r in src.versions[p - src.page_count].overlay.resources if r.category == "Font"}) == 1


# ---------------------------------------------------------------------- znak wodny

@pytest.mark.parametrize("rotation", [0, 90, 180, 270])
@pytest.mark.parametrize("place", [0, 4, 5, 8])
def test_watermark_stays_on_page_and_upright(app, rotation, place):
    from spinacz.editor import draw, watermark
    s = watermark.Settings(text="KOPIA", font="Arial", size=100, place=place, angle=-45.0, opacity=30, under=True)
    o = watermark.build(s, 300, 400, rotation, draw.Images())
    x0, y0, x1, y1 = o.bounds()
    assert x0 >= -1 and y0 >= -1 and x1 <= 301 and y1 <= 401
    assert normalized(o.angle + rotation) == -45 and o.under and o.role == WATERMARK and o.opacity == .3
    back = watermark.settings_of(o, 300, 400, rotation, draw.Images())
    assert (back.text, back.place if s.size < 100 else place, back.angle, back.under, back.opacity) == ("KOPIA", place, -45.0, True, 30)
    assert abs(back.size - 100) <= 2


def test_watermark_size_and_place_come_back(app):
    from spinacz.editor import draw, watermark
    for place in range(9):
        s = watermark.Settings(text="WZÓR", font="Arial", size=40, place=place, angle=0.0)
        back = watermark.settings_of(watermark.build(s, 595, 842, 0, draw.Images()), 595, 842, 0, draw.Images())
        assert back.place == place and abs(back.size - 40) <= 2


def test_empty_watermark(app):
    from spinacz.editor import draw, watermark
    assert watermark.build(watermark.Settings(text="  "), 300, 400, 0, draw.Images()) is None
    assert watermark.build(watermark.Settings(kind=IMAGE, image="SoMXbrak"), 300, 400, 0, draw.Images()) is None


# ---------------------------------------------------------------------- podpis

@pytest.fixture
def folder(tmp_path, monkeypatch):
    from spinacz.editor import signature
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "lokalne"))
    return signature.folder()


def test_signature_files(app, folder):
    from PySide6.QtGui import QColor, QImage
    from spinacz.editor import draw, signature as sg
    assert sg.saved() == []
    img = QImage(60, 30, QImage.Format_ARGB32)
    img.fill(QColor(0, 0, 0, 0))
    img.setPixelColor(30, 15, QColor(10, 20, 30, 200))
    made = [sg.Signature(INK, "#14213D", (((0.0, 0.0), (10.0, 5.0)),), 3.0), sg.Signature(TEXT, "#1F3A93", text="Maria Nowak", font="Arial"),
            sg.Signature(IMAGE, image=img)]
    for s in made:
        assert sg.save(s)
    got = {s.kind: s for s in sg.saved()}
    assert set(got) == {INK, TEXT, IMAGE} and got[TEXT].text == "Maria Nowak" and got[IMAGE].image.pixelColor(30, 15).alpha() == 200
    for s in got.values():
        o = s.obj(draw.Images())
        assert o.role == SIGNATURE and 0 < o.w <= sg.WIDTH * 1.05
        assert not sg.picture(s, sg.QSize(100, 40)).isNull()
    for bad in ("", "[]", '{"kind":"ink","strokes":[]}', '{"kind":"image","png":"%%%"}', '{"kind":"text","text":" ","font":"x"}',
                '{"kind":"ink","strokes":[[["a",1]]],"width":2}', '{"kind":"text","text":"x","font":"y","color":"zle"}'):
        with open(os.path.join(folder, f"zly{abs(hash(bad))}.json"), "w", encoding="utf-8") as f:
            f.write(bad)
    assert len(sg.saved()) == 3
    for s in got.values():
        sg.forget(s)
    assert sg.saved() == []


def test_background_removal(app):
    from PySide6.QtGui import QColor, QImage, QPainter
    from spinacz.editor import signature as sg
    img = QImage(100, 60, QImage.Format_RGB32)
    img.fill(QColor(235, 235, 228))                                     # papier
    p = QPainter(img)
    p.fillRect(40, 20, 20, 10, QColor(20, 30, 90))
    p.end()
    out = sg.without_background(img, 35)
    assert out.pixelColor(5, 5).alpha() == 0 and out.pixelColor(50, 25).alpha() == 255 and out.pixelColor(50, 25).blue() > 80
    cut = sg.trimmed(out)
    assert (cut.width(), cut.height()) == (20, 10)


def test_signature_dialog(app, folder):
    from spinacz.editor import signature as sg
    from spinacz.theme import LIGHT
    d = sg.SignatureDialog(LIGHT, None)
    assert not d.btn_ok.isEnabled()
    d.pad.strokes = [[(10, 10), (40, 30), (80, 12)]]
    d.pad.changed.emit()
    assert d.btn_ok.isEnabled() and d.current().kind == INK
    d.kinds.button(1).click()
    assert not d.btn_ok.isEnabled()
    d.text.setText("Jan Kowalski")
    assert d.btn_ok.isEnabled()
    d.keep.setChecked(False)
    d._done()
    assert d.signature.text == "Jan Kowalski" and not os.path.exists(folder)
    d.deleteLater()


# ---------------------------------------------------------------------- okno

@pytest.fixture
def win(app, tmp_path, monkeypatch):
    from PySide6.QtCore import QEvent, QSettings, Qt
    from spinacz import i18n
    monkeypatch.setenv(i18n.ENV_VAR, "pl")
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "lokalne"))
    i18n.set_language("pl")
    QSettings.setDefaultFormat(QSettings.IniFormat)
    QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, str(tmp_path / "ustawienia"))
    from spinacz import main_window
    w = main_window.MainWindow([], theme_override="light")
    w.setAttribute(Qt.WA_DontShowOnScreen)
    w.show()
    yield w
    w.mark_saved()
    w.close()
    for _ in range(20):
        app.processEvents()
        time.sleep(0.01)
    w.deleteLater()
    app.sendPostedEvents(None, QEvent.DeferredDelete)
    QSettings.setDefaultFormat(QSettings.NativeFormat)


class Editor:
    """Okno edycji na dokumencie okna głównego i ruchy myszą w punktach strony."""

    def __init__(self, app, win, row=0):
        from PySide6.QtCore import Qt
        from spinacz.editor.window import EditorDialog
        self.app = app
        self.d = EditorDialog(win.ws, win.render, win.theme, win.ws.items, row, win._open_for_edit, win)
        self.d.setAttribute(Qt.WA_DontShowOnScreen)
        self.d.resize(1100, 800)
        self.d.show()
        app.processEvents()
        self.v = self.d.view

    def at(self, x, y):
        from PySide6.QtCore import QPointF
        return self.v._to_view().map(QPointF(x, y)).toPoint()

    def mouse(self, kind, x, y, mods=None, button=None):
        from PySide6.QtCore import QEvent, QPointF, Qt
        from PySide6.QtGui import QMouseEvent
        left = button or Qt.LeftButton
        pos = QPointF(self.at(x, y))
        type_, b, held = {"press": (QEvent.MouseButtonPress, left, left), "move": (QEvent.MouseMove, Qt.NoButton, left),
                          "release": (QEvent.MouseButtonRelease, left, Qt.NoButton),
                          "double": (QEvent.MouseButtonDblClick, left, left)}[kind]
        vp = self.v.viewport()
        e = QMouseEvent(type_, pos, QPointF(vp.mapToGlobal(pos.toPoint())), b, held, mods or Qt.NoModifier)
        self.app.sendEvent(vp, e)

    def drag(self, *pts, mods=None):
        self.mouse("press", *pts[0], mods)
        for p in pts[1:]:
            self.mouse("move", *p, mods)
        self.mouse("release", *pts[-1], mods)

    def click(self, x, y, mods=None):
        self.drag((x, y), mods=mods)

    def type(self, text):
        from PySide6.QtTest import QTest
        QTest.keyClicks(self.v, text)

    def key(self, key, mods=None):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        QTest.keyClick(self.v, key, mods or Qt.NoModifier)

    @property
    def objs(self):
        return self.d.session.objs(self.d.item)

    def close(self):
        from PySide6.QtWidgets import QDialog
        QDialog.reject(self.d)
        self.d.deleteLater()


@pytest.fixture
def editor(app, win, tmp_path):
    made = []

    def start(row=0, path=None, **kw):
        if not win.ws.items:
            win.add_files([path or make(tmp_path / "doc.pdf", **kw)])
        made.append(Editor(app, win, row))
        return made[-1]
    yield start
    for e in made:
        e.close()


def near(a, b, tol=1.5):
    return all(abs(x - y) <= tol for x, y in zip(a, b))


def test_draw_move_resize_rotate_delete(editor):
    from PySide6.QtCore import Qt
    e = editor()
    e.v.set_tool(RECT)
    e.drag((50, 60), (80, 90), (150, 160))
    (o,) = e.objs
    assert near((o.x, o.y, o.w, o.h), (50, 60, 100, 100)) and e.v.tool == "select" and e.v.selection == (o.id,)
    e.click(250, 350)
    assert e.v.selection == ()
    e.drag((50, 110), (60, 125), (83, 148), mods=Qt.AltModifier)         # za linię ramki
    assert near((e.objs[0].x, e.objs[0].y), (83, 98))
    e.drag((183, 198), (200, 220), (213, 238), mods=Qt.AltModifier)      # prawy dolny róg
    assert near((e.objs[0].x, e.objs[0].y, e.objs[0].w, e.objs[0].h), (83, 98, 130, 140), 2)
    t = e.v._turn_point(e.objs[0], e.v._to_view())
    from PySide6.QtCore import QPointF
    tx, ty = e.v.at(QPointF(t))
    cx, cy = e.objs[0].center
    e.drag((tx, ty), (cx + 50, cy - 10), (cx + 80, cy), mods=Qt.ShiftModifier)
    assert e.objs[0].angle == 90.0
    e.key(Qt.Key_Delete)
    assert e.objs == () and e.d.btn_undo.isEnabled()
    for n, k in ((1, 1), (2, 1), (3, 1), (4, 1), (5, 0)):
        e.d.undo()
        assert len(e.objs) == k
    e.d.redo()
    assert near((e.objs[0].x, e.objs[0].y), (50, 60))


@pytest.mark.parametrize("rotation", [0, 90, 180, 270])
def test_mouse_on_rotated_page(app, win, editor, rotation, tmp_path):
    win.add_files([make(tmp_path / "doc.pdf")])
    win.comp_grid.select_rows([0], 0)
    if rotation:
        win.rotate_selected(rotation)
    e = editor()
    e.v.set_tool(RECT)
    e.drag((40, 50), (100, 120), (140, 250))
    assert near((e.objs[0].x, e.objs[0].y, e.objs[0].w, e.objs[0].h), (40, 50, 100, 200), 2)
    e.v.set_tool(TEXT)
    e.click(200, 200)
    e.type("Abc")
    e.v.finish_text()
    o = e.objs[-1]
    assert o.text == "Abc" and normalized(o.angle + rotation) == 0       # stoi prosto na ekranie
    from spinacz.edit.dom import apply
    assert near(apply(o.matrix(), 0, o.h / 2), (200, 200), 2)


def test_lines_and_ink(editor):
    from PySide6.QtCore import Qt
    e = editor()
    e.v.set_tool(ARROW)
    e.drag((200, 200), (150, 150), (100, 120))
    o = e.objs[0]
    assert near((o.x, o.y, o.w, o.h), (200, 200, -100, -80))
    e.drag((100, 120), (90, 130), (60, 60))                             # koniec strzałki
    assert near((e.objs[0].x, e.objs[0].y, e.objs[0].w, e.objs[0].h), (200, 200, -140, -140))
    e.drag((60, 60), (70, 100), (90, 196), mods=Qt.ShiftModifier)
    o = e.objs[0]
    assert abs(math.degrees(math.atan2(o.h, o.w)) % 15) < .01 or abs(math.degrees(math.atan2(o.h, o.w)) % 15 - 15) < .01
    e.v.set_tool(INK)
    e.drag((20, 300), (40, 280), (60, 310), (80, 290))
    e.drag((100, 300), (120, 320))
    assert [x.kind for x in e.objs] == [ARROW, INK, INK] and e.v.tool == INK
    e.key(Qt.Key_Escape)
    assert e.v.tool == "select"
    e.v.set_tool(LINE)
    e.click(150, 350)                                                   # samo kliknięcie – zwykła wielkość
    assert near((e.objs[-1].w, e.objs[-1].h), (100, 0), .1)


def test_text_typing_and_editing(app, editor):
    from PySide6.QtCore import Qt
    e = editor()
    e.v.set_tool(TEXT)
    e.click(60, 80)
    assert e.v.editing and e.objs == ()
    e.type("Dzien")
    e.key(Qt.Key_Backspace)
    e.key(Qt.Key_Return)
    e.key(Qt.Key_Tab)
    e.type("drugi")
    e.click(250, 380)                                                   # kliknięcie obok kończy
    assert not e.v.editing and e.objs[0].text == "Dzie\n    drugi"
    o = e.objs[0]
    e.mouse("double", *o.center)
    assert e.v.editing
    e.type("Nowy")                                                      # zastępuje zaznaczone
    e.key(Qt.Key_Escape)
    assert e.objs[0].text == "Nowy" and e.objs[0].id == o.id
    assert near((e.objs[0].x, e.objs[0].y), (o.x, o.y), .01)
    e.mouse("double", *e.objs[0].center)
    e.key(Qt.Key_Delete)
    e.key(Qt.Key_Escape)
    assert e.objs == ()                                                 # pusty tekst znika
    e.d.undo()
    assert e.objs[0].text == "Nowy"
    e.v.set_tool(TEXT)
    e.drag((40, 200), (60, 210), (140, 230))                            # pole o stałej szerokości
    e.type("bardzo dlugi tekst ktory sie zawija")
    e.v.finish_text()
    o = e.objs[-1]
    assert o.wrap and near((o.w,), (100,)) and o.h > 30
    e.v.set_tool(TEXT)
    e.click(200, 300)
    e.v.finish_text()
    assert len(e.objs) == 2                                             # nic nie wpisano


def test_style_changes_while_typing(app, editor):
    e = editor()
    e.v.set_tool(TEXT)
    e.click(60, 80)
    e.type("Raz")
    e.d._props_changed({"size": 30.0}, "")
    e.d._props_changed({"color": "#C0281C"}, "")
    assert e.v.editing
    e.type("Dwa")
    e.v.finish_text()
    o = e.objs[0]
    assert (o.text, o.size, o.color, o.inks) == ("RazDwa", 30.0, "#000000", ((3, ""), (3, "#C0281C")))
    assert e.d.view.styles[TEXT].size == 30.0                           # następny tekst zacznie się tak samo
    e.d._props_changed({"opacity": .5}, "opacity")
    e.d._props_changed({"opacity": .4}, "opacity")
    e.d.undo()
    assert e.objs[0].opacity == 1.0                                     # przesuwanie suwaka to jeden krok


def test_marquee_nudge_order_duplicate(editor):
    from PySide6.QtCore import Qt
    e = editor()
    e.v.add(Obj(RECT, 50, 50, 40, 40, fill="#FF0000"), Obj(RECT, 120, 50, 40, 40, fill="#00FF00"), Obj(RECT, 50, 250, 40, 40))
    a, b, c = (o.id for o in e.objs)
    e.drag((20, 20), (100, 100), (200, 150))
    assert set(e.v.selection) == {a, b}
    e.key(Qt.Key_Right)
    e.key(Qt.Key_Right, Qt.ShiftModifier)
    assert [o.x for o in e.objs] == [61.0, 131.0, 50.0]
    e.click(130, 60, mods=Qt.ControlModifier)
    assert e.v.selection == (a,)
    e.v.reorder(True)
    assert [o.id for o in e.objs] == [b, c, a]
    e.v.reorder(False)
    assert [o.id for o in e.objs] == [a, b, c]
    e.key(Qt.Key_D, Qt.ControlModifier)
    assert len(e.objs) == 4 and e.objs[-1].x == 73.0 and e.v.selection == (e.objs[-1].id,)
    e.key(Qt.Key_A, Qt.ControlModifier)
    assert len(e.v.selection) == 4
    e.key(Qt.Key_Escape)
    assert e.v.selection == ()


def test_snapping(editor):
    from PySide6.QtCore import Qt
    e = editor()
    e.v.add(Obj(RECT, 20, 20, 60, 60, fill="#FF0000"))
    e.drag((50, 50), (100, 100), (151, 199))                            # prawie środek strony 300 × 400
    assert near(e.objs[0].center, (150, 200), .01)
    e.drag((150, 200), (100, 150), (103, 203), mods=Qt.AltModifier)     # Alt – bez przyciągania
    assert not near(e.objs[0].center, (103, 200), .01)


def test_resize_keeps_proportions_of_image_and_text(app, editor):
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QColor, QImage
    e = editor()
    img = QImage(80, 40, QImage.Format_RGB32)
    img.fill(QColor("red"))
    e.d.place_image(*e.d.session.images.add_image(img), (100, 100))
    o = e.objs[0]
    assert near((o.w, o.h), (40, 20), .01) and near(o.center, (100, 100), .01)
    e.drag((120, 110), (140, 115), (160, 118), mods=Qt.AltModifier)
    o = e.objs[0]
    assert abs(o.w / o.h - 2) < .01 and near((o.x, o.y), (80, 90), .01) and o.w > 70
    from spinacz.editor import typeset
    e.v.add(typeset.measured(Obj(TEXT, 50, 200, 1, 1, text="Tekst", font="Arial", size=20)))
    t = e.objs[-1]
    e.drag((t.x + t.w, t.y + t.h), (t.x + t.w * 1.5, t.y + t.h * 1.5), (t.x + t.w * 2, t.y + t.h * 2), mods=Qt.AltModifier)
    assert 36 <= e.objs[-1].size <= 44 and near((e.objs[-1].x, e.objs[-1].y), (50, 200), .01)


def test_done_is_one_undo_step(app, win, editor, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QDialog
    e = editor()
    e.v.add(Obj(RECT, 20, 20, 60, 60, fill="#FF0000"))
    e.d._navigate(1)
    assert e.d.row == 1 and e.objs == ()
    e.v.add(Obj(ELLIPSE, 20, 20, 60, 60, fill="#FF0000"))
    e.d.accept()
    pages = e.d.result_pages
    assert len(pages) == 2
    from spinacz.editor import window
    monkeypatch.setattr(window.EditorDialog, "exec", lambda self: (setattr(self, "result_pages", pages), QDialog.Accepted)[1])
    win.edit_page(0)
    src = win.ws.source(win.ws.items[0].sid)
    assert [it.page for it in win.ws.items] == [pages[win.ws.items[0].uid], pages[win.ws.items[1].uid], 2]
    out = str(tmp_path / "o.pdf")
    pdfcore.write_pdf(win.ws.items, win.ws.registry, out)
    with fitz.open(out) as d:
        assert d[0].get_pixmap().pixel(50, 50) == (255, 0, 0) and d[2].get_pixmap().pixel(50, 50) == (255, 255, 255)
    win.ws.undo.undo()
    assert [it.page for it in win.ws.items] == [0, 1, 2] and src.page_count == 3
    win.ws.undo.redo()
    e2 = Editor(app, win, 0)
    assert [o.kind for o in e2.objs] == [RECT]                          # obiekt znów do poprawienia
    e2.close()


def test_cancel_asks_only_after_changes(app, editor, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    asked = []

    def fake(self):
        asked.append(1)
        self.clicked_ = self.buttons()[0] if len(asked) > 1 else self.defaultButton()
    monkeypatch.setattr(QMessageBox, "exec", fake)
    monkeypatch.setattr(QMessageBox, "clickedButton", lambda self: self.clicked_)
    e = editor()
    e.v.add(Obj(RECT, 20, 20, 60, 60))
    e.d.reject()
    assert asked and e.d.isVisible()
    e.d.undo()
    n = len(asked)
    e.d.reject()
    assert len(asked) == n and not e.d.isVisible()


def test_owner_restriction(app, win, editor, tmp_path, monkeypatch):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QInputDialog
    path = make(tmp_path / "zakaz.pdf", encryption=fitz.PDF_ENCRYPT_AES_256, owner_pw="szef", user_pw="",
                permissions=int(fitz.PDF_PERM_PRINT | fitz.PDF_PERM_COPY))
    win.add_files([path])
    e = editor()
    assert e.v.locked and not e.d.tools[TEXT].isEnabled() and not e.d.props.btn_unlock.isHidden()
    e.drag((20, 20), (80, 80))
    e.d.paste()
    e.key(Qt.Key_V, Qt.ControlModifier)
    assert e.objs == ()
    answers = iter([("źle", True), ("szef", True)])
    seen = []
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: (seen.append(a[2]), next(answers))[1])
    e.d._unlock()
    assert len(seen) == 2 and "nie jest hasło" in seen[1] and not e.v.locked and e.d.tools[TEXT].isEnabled()
    e.v.set_tool(RECT)
    e.drag((20, 20), (50, 50), (80, 80))
    assert len(e.objs) == 1


class Clipboard:
    def __init__(self):
        self.data = None

    def setMimeData(self, m):
        self.data = m

    def mimeData(self):
        return self.data

    def text(self):
        return self.data.text() if self.data else ""


@pytest.fixture
def clip(monkeypatch):
    """Schowek użytkownika zostaje nietknięty."""
    from PySide6.QtGui import QGuiApplication
    c = Clipboard()
    monkeypatch.setattr(QGuiApplication, "clipboard", staticmethod(lambda: c))
    return c


def test_copy_paste(app, editor, clip):
    from PySide6.QtCore import QMimeData, Qt
    from PySide6.QtGui import QColor, QImage
    e = editor()
    e.v.add(Obj(RECT, 20, 20, 60, 60, fill="#FF0000"))
    e.key(Qt.Key_C, Qt.ControlModifier)
    e.key(Qt.Key_V, Qt.ControlModifier)
    assert len(e.objs) == 2 and e.objs[1].x == 32.0 and e.objs[1].id != e.objs[0].id
    e.key(Qt.Key_X, Qt.ControlModifier)
    assert len(e.objs) == 1
    e.d._navigate(1)
    e.key(Qt.Key_V, Qt.ControlModifier)
    from spinacz.editor import window
    foreign = QMimeData()
    foreign.setData(window.MARK, b"inny program")                       # skopiowane w drugim oknie programu
    own, clip.data = clip.data, foreign
    e.key(Qt.Key_V, Qt.ControlModifier)
    clip.data = own
    assert len(e.objs) == 1 and e.objs[0].x == 32.0                     # na innej stronie w tym samym miejscu
    m = QMimeData()
    m.setText("ze\tschowka\r\n" + "długi wiersz " * 20)
    clip.data = m
    e.key(Qt.Key_V, Qt.ControlModifier)
    o = e.objs[-1]
    assert o.kind == TEXT and o.text.startswith("ze    schowka\ndługi") and o.wrap
    m = QMimeData()
    img = QImage(40, 40, QImage.Format_RGB32)
    img.fill(QColor("blue"))
    m.setImageData(img)
    clip.data = m
    e.key(Qt.Key_V, Qt.ControlModifier)
    assert e.objs[-1].kind == IMAGE
    e.v.set_tool(TEXT)
    e.click(60, 300)
    m = QMimeData()
    m.setHtml("<b>grube</b>")
    m.setText("grube")
    clip.data = m
    e.key(Qt.Key_V, Qt.ControlModifier)
    e.v.finish_text()
    assert e.objs[-1].text == "grube" and not e.objs[-1].bold


def test_insert_files(app, editor, tmp_path, monkeypatch):
    from PIL import Image
    from PySide6.QtWidgets import QMessageBox
    png = str(tmp_path / "logo.png")
    Image.new("RGB", (800, 400), (255, 0, 0)).save(png)
    pdf = make(tmp_path / "inny.pdf", pages=2, size=(600, 800))
    bad = tmp_path / "zly.png"
    bad.write_bytes(b"to nie obraz")
    said = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: said.append(a[2]))
    e = editor()
    e.d._insert_files([png, pdf, str(bad)], (150, 200))
    assert [o.kind for o in e.objs] == [IMAGE, IMAGE] and len(said) == 1
    a, b = e.objs
    assert abs(a.w / a.h - 2) < .01 and a.w <= 180.1 and abs(b.w / b.h - .75) < .01 and near(a.center, (150, 200), .01)
    page = e.d.session.result()[e.d.item.uid]
    src = e.d.ws.source(e.d.item.sid)
    assert "Strona 1" in src.doc[page].get_text() and src.doc[page].get_pixmap().pixel(80, 200)[0] > 200


def test_loading_can_be_cancelled_and_blocks_the_window(app, editor, tmp_path):
    e = editor()
    seen = []

    def loader(path, pump, cancelled):
        if seen:
            raise AssertionError("drugie wczytywanie w trakcie pierwszego")
        seen.append(1)
        end = time.monotonic() + 10
        while not cancelled() and time.monotonic() < end:
            pump()
            if e.d.overlay.isVisible() and len(seen) == 1:
                seen.append((e.v.isEnabled(), e.d.tools[TEXT].isEnabled()))
                e.d._insert_files(["drugi.png"])
                e.d.accept()
                e.d.reject()                                            # zamiast zamknąć okno – przerwanie wczytywania
        return None
    e.d.loader = loader
    e.d._insert_files([str(tmp_path / "x.png")])
    assert seen == [1, (False, False)] and e.d.isVisible() and e.objs == () and e.v.isEnabled() and e.d.tools[TEXT].isEnabled()


def test_loading_stops_when_dialog_is_closed(app, win, editor):
    from PySide6.QtCore import Qt
    from spinacz.editor.signature import SignatureDialog
    e = editor()
    d = SignatureDialog(win.theme, e.d._picked_picture, e.d)
    d.setAttribute(Qt.WA_DontShowOnScreen)
    d.show()
    count = []

    def loader(path, pump, cancelled):
        while not cancelled() and len(count) < 500:
            pump()
            count.append(1)
            if len(count) == 5:
                d.reject()
    e.d.loader, e.d._ask_image = loader, lambda parent: "x.png"
    d._choose()
    assert 5 <= len(count) < 500
    d.deleteLater()


def test_watermark_dialog(app, win, editor, monkeypatch):
    from PySide6.QtWidgets import QDialog
    from spinacz.editor import window
    e = editor()
    e.d._navigate(1)
    chosen = {}

    def run(self):
        chosen.update(title=self.windowTitle(), remove=self.btn_remove.isVisibleTo(self))
        self.text.setEditText("POUFNE")
        self.under.setChecked(True)
        self.range.setChecked(True)
        self.range_edit.setText(chosen.get("range", "1, 3"))
        self._changed()
        assert self.btn_ok.isEnabled()
        self._finish(chosen.get("delete", False))
        return QDialog.Accepted
    monkeypatch.setattr(window.WatermarkDialog, "exec", run)
    e.d._watermark()
    per = [e.d.session.objs(it) for it in win.ws.items]
    assert [len(p) for p in per] == [1, 0, 1] and per[0][0].role == WATERMARK and per[0][0].under and not chosen["remove"]
    e.d._watermark()                                                    # zastępuje, nie dokłada
    assert [len(e.d.session.objs(it)) for it in win.ws.items] == [1, 0, 1] and chosen["remove"]
    src = win.ws.source(win.ws.items[0].sid)
    assert "POUFNE" in src.doc[e.d.session.shown(win.ws.items[0])].get_text()
    e.d.show_page(0)
    o = e.objs[0]
    opened = []
    e.v.watermarkRequested.disconnect()
    e.v.watermarkRequested.connect(lambda: opened.append(1))
    e.mouse("double", *o.center)
    assert opened and not e.v.editing                                   # dwuklik otwiera okno znaku, nie pole tekstowe
    chosen.update(delete=True, range="1-3")
    e.d._watermark()
    assert all(e.d.session.objs(it) == () for it in win.ws.items)
    e.d.undo()
    assert [len(e.d.session.objs(it)) for it in win.ws.items] == [1, 0, 1]   # jeden krok dla wielu stron
    chosen["range"] = "7"


def test_watermark_dialog_rejects_bad_pages(app, win, editor):
    from spinacz.editor.watermark import WatermarkDialog
    e = editor()
    d = WatermarkDialog(e.d.session, win.ws, win.render, win.theme, win.ws.items, 0, None, e.d._locked, e.d)
    for angle, ok in (("inf", False), ("abc", False), ("", False), ("30", True)):
        d.angle.setEditText(angle)
        d._check()
        assert d.btn_ok.isEnabled() is ok
    for text, ok in (("", False), ("9", False), ("1-2", True), ("x", False)):
        d.range.setChecked(True)
        d.range_edit.setText(text)
        d._check()
        assert d.btn_ok.isEnabled() is ok
    d.all.setChecked(True)
    d.text.setEditText("  ")
    d._changed()
    assert not d.btn_ok.isEnabled()
    d.kinds.button(1).click()
    assert not d.btn_ok.isEnabled() and not d.image_box.isHidden()
    d.deleteLater()


def test_signature_on_page(app, win, editor, folder):
    from spinacz.editor import signature as sg
    e = editor()
    e.d._place_signature(sg.Signature(TEXT, "#1F3A93", text="Maria Nowak", font="Arial"))
    (o,) = e.objs
    assert o.role == SIGNATURE and near(o.center, e.v.center_point(), .01) and e.v.selection == (o.id,)
    e.d._place_signature(sg.Signature(INK, "#14213D", (((0.0, 0.0), (90.0, 40.0), (180.0, 5.0)),), 3.0))
    page = e.d.session.result()[e.d.item.uid]
    assert "Maria Nowak" in win.ws.source(e.d.item.sid).doc[page].get_text()


def test_styles_are_remembered(app, win, editor):
    from spinacz.editor import window
    e = editor()
    e.v.set_tool(TEXT)
    e.d._props_changed({"size": 33.0, "color": "#C0281C"}, "")
    e.d._remember_styles()
    e2 = Editor(app, win, 0)
    assert e2.v.styles[TEXT].size == 33.0 and e2.v.styles[TEXT].color == "#C0281C"
    e2.close()
    base = window.default_styles(False)
    for bad in ("x", "[]", '{"text":5}', '{"text":{"size":"duzo"}}', '{"zly":{"size":3}}', '{"rect":{"stroke":"zle","width":-5}}'):
        got = window.load_styles(dict(base), bad)
        assert set(got) == set(base)


def test_restricted_font_is_refused(app, editor, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    from spinacz.editor import typeset, window
    said = []
    monkeypatch.setattr(QMessageBox, "information", lambda *a, **k: said.append(a[2]))
    monkeypatch.setattr(typeset, "embeddable", lambda f: False)
    e = editor()
    e.v.set_tool(TEXT)
    e.d._props_changed({"font": "Arial Black"}, "")
    assert said and e.v.styles[TEXT].font != "Arial Black"


def test_props_panel_follows_selection(app, editor):
    e = editor()
    p = e.d.props
    from spinacz.editor import typeset
    e.v.add(typeset.measured(Obj(TEXT, 20, 20, 1, 1, text="abc", font="Arial", size=17.5, bold=True)), Obj(LINE, 20, 100, 50, 50, width=3.0))
    text, line = e.objs
    e.v.select((text.id,))
    assert p.text_box.isVisibleTo(p) and not p.figure_box.isVisibleTo(p) and p.size.currentText() == "17,5" and p.bold.isChecked()
    e.v.select((line.id,))
    assert p.figure_box.isVisibleTo(p) and not p.fill.isVisibleTo(p) and not p.angle.isVisibleTo(p) and p.width_.currentText() == "3"
    def enter(combo, text):
        combo.lineEdit().selectAll()
        combo.lineEdit().insert(text)
        combo.lineEdit().editingFinished.emit()
    enter(p.width_, "4,5")
    assert e.objs[1].width == 4.5 and p.width_.currentText() == "4,5"
    for bad in ("abc", "inf", "nan", "1e400", ""):
        enter(p.width_, bad)
        assert e.objs[1].width == 4.5 and p.width_.currentText() == "4,5"
    n = len(e.d.session._undo)
    p.width_.lineEdit().editingFinished.emit()                          # wejście do pola i wyjście
    assert len(e.d.session._undo) == n
    e.v.select((text.id, line.id))
    assert not p.text_box.isVisibleTo(p) and not p.figure_box.isVisibleTo(p) and p.commands.isVisibleTo(p)
    p.opacity.setValue(40)
    assert {o.opacity for o in e.objs} == {.4}
    e.d._command("delete")
    assert e.objs == ()


def test_render_sends_resources_once(app, win, editor):
    e = editor()
    src = win.ws.source(win.ws.items[0].sid)
    win.render._sent.clear()
    res = ov.Res.make("ExtGState", [("<</Type/ExtGState/ca .31/CA .31>>", None)])
    piece = ov.Piece("{}", f"q /{res.name} gs 1 0 0 rg 10 10 30 30 re f Q".encode(), (res.name,))
    for page in (0, 1):
        pdfcore.add_version(src, ov.Version(page, ov.Overlay((), (piece,), (res,))))
    first = win.render._version_msg(src, len(src.versions) - 2)
    second = win.render._version_msg(src, len(src.versions) - 1)
    assert first[3].overlay.resources[0].objects and second[3].overlay.resources[0].objects == ()
    other = fitz.open("pdf", src.doc.tobytes())                         # tak robi proces rysujący
    n = other.page_count
    ov.add_version(other, n, first[3])
    ov.add_version(other, n + 1, second[3])
    assert other[n + 1].get_pixmap().pixel(25, 375)[1] < 250
    fresh = fitz.open("pdf", src.doc.tobytes())
    with pytest.raises(Exception):
        ov.add_version(fresh, n, second[3])
    assert fresh.page_count == n + 1                                    # zwykła kopia – numery się zgadzają


# ---------------------------------------------------------------------- po przeglądzie

@pytest.mark.parametrize("m", ["[NaN,0,0,1,0,0]", "[1,0,0,1,Infinity,0]", "[1e300,0,0,1,0,0]", "[1,0,0,1,0]", '"abcdef"'])
def test_foreign_numbers_are_finite(m):
    assert from_json('{"m":%s,"o":{"kind":"rect","x":0,"y":0,"w":1,"h":1}}' % m, ID) is None
    assert from_json('{"m":[1,0,0,1,0,0],"o":{"kind":"ink","x":0,"y":0,"w":1,"h":1,"points":[[[0,Infinity]]]}}', ID) is None
    assert from_json('{"m":[1,0,0,1,0,0],"o":' + "[" * 5000 + "]" * 5000 + "}", ID) is None


@pytest.mark.parametrize("text", ["אבג abc 123.", "abc אבג 123."])
def test_reading_direction_follows_the_text(app, text):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication
    from spinacz.editor import typeset
    got = []
    for i, way in enumerate((Qt.LeftToRight, Qt.RightToLeft)):
        QApplication.setLayoutDirection(way)
        try:
            o = typeset.measured(Obj(TEXT, 20, 20, 1, 1, text=text, font="Arial", size=18 + i * 1e-6))
            got.append([(g, round(x, 2)) for r in typeset.runs(o) for g, x, _, _ in r.glyphs])
        finally:
            QApplication.setLayoutDirection(Qt.LeftToRight)
    assert got[0] == got[1]
    glyphs = [(x, s) for r in typeset.runs(o) for _, x, _, s in r.glyphs]
    first = next(x for x, s in glyphs if s == text[0])
    last = next(x for x, s in glyphs if s == ".")
    assert (first > last) is (text[0] == "א")                           # zdanie zaczyna się od strony swojego pisma


def test_slanted_substitute_letters_look_the_same(app):
    """Litery spoza kroju Qt pochyla samo – w pliku mają być tak samo pochylone."""
    from spinacz.editor import typeset
    for family, text in (("Brush Script MT", "Żółw"), ("Arial", "★日本")):
        if family not in typeset.families():
            continue
        o = typeset.measured(Obj(TEXT, 20, 20, 1, 1, text=text, font=family, size=60, italic=True, bold=family == "Arial"))
        fakes = [r for r in typeset.runs(o) if typeset.synthetic(r.font)]
        d, n = written([o], app)
        assert not fakes or "Type3" in {f[2] for f in d.get_page_fonts(n)}
        assert "".join(sorted("".join(d[n].get_text().split()))) == "".join(sorted(text))


def test_inserted_page_keeps_its_size_when_edited_again(app, tmp_path):
    from spinacz.editor import draw
    for i, kw in enumerate(({"rotate": 90}, {"crop": (30, 20, 250, 330)}, {"rotate": 270, "crop": (30, 20, 250, 330)})):
        src = fitz.open(make(tmp_path / f"wst{i}.pdf", pages=1, **kw))
        images = draw.Images()
        name, w, h = images.add_page(src)
        again = draw.Images()
        again.add(images.resources[name])
        assert all(abs(a - b) < .01 for a, b in zip(again.size(name), (w, h))), kw


def test_hidden_layers_stay_hidden(app):
    from spinacz.editor import draw
    src = fitz.open()
    p = src.new_page(width=100, height=100)
    p.draw_rect((0, 0, 100, 100), fill=(1, 0, 0), color=None, oc=src.add_ocg("ukryta", on=False))
    p.insert_text((10, 50), "widać")
    images = draw.Images()
    img = images.view(*images.add_page(src))
    assert img.pixelColor(5, 5).alpha() == 0


def test_damaged_page_does_not_break_drawing(app):
    from spinacz.editor import draw
    src = fitz.open()
    p = src.new_page(width=100, height=100)
    p.insert_text((10, 50), "x")
    src.update_stream(p.get_contents()[0], b"q " * 4000)
    images = draw.Images()
    images.view(*images.add_page(src))                                  # bez wyjątku


@pytest.mark.parametrize("content", [b"BT (niezamkniety", b"q 1 0 0 1 0 0 cm BI /W 1 /H 1 /BPC 8 /CS /G ID xxx"])
def test_page_that_would_swallow_objects_is_locked(session, tmp_path, content):
    d = fitz.open(make(tmp_path / "zla.pdf"))
    d.update_stream(d[0].get_contents()[0], content)
    out = str(tmp_path / "zla2.pdf")
    d.save(out)
    s, src = session(out)
    assert s.page(s.ws.items[0]).broken and not s.page(s.ws.items[1]).broken


def test_missing_content_is_like_an_empty_page(session, tmp_path):
    d = fitz.open(make(tmp_path / "bez.pdf"))
    d.xref_set_key(d[0].xref, "Contents", "999 0 R")
    d.xref_set_key(d[1].xref, "Contents", f"[999 0 R {d[1].get_contents()[0]} 0 R]")
    out = str(tmp_path / "bez2.pdf")
    d.save(out)
    s, src = session(out)
    s.set({it.uid: (Obj(RECT, 20, 20, 60, 60, fill="#FF0000"),) for it in s.ws.items if not s.page(it).broken})
    pages = s.result()
    assert len(pages) == 3
    for p in pages.values():
        assert src.doc[p].get_pixmap().pixel(50, 50) == (255, 0, 0)
    assert "Strona 2" in src.doc[pages[s.ws.items[1].uid]].get_text()


def test_balance_fast_and_exact_agree():
    for buf in (b"q Q q q Q", b"Q Q q", b"(q) Tj /q gs q<71>Tj%q\nq", b"((q) Q) Tj q", b"[(Q)-3(q)]TJ q\x00Q(\\\\)q", b"<</A<71>>>BDC q EMC",
                b"BI /W 1 /H 1 /BPC 8 /CS /G ID q EI Q", b"q\rQ\nqQ Qq", b"1 0 0 1 0 0 cm/Im0 Do Q", b""):
        assert ov._balance(buf) == ov._exact_balance(buf), buf


def test_error_names_the_page(session):
    from spinacz.editor.session import PageError
    s, src = session()
    it = s.ws.items[2]
    s.page(it)
    s.set({it.uid: (Obj(IMAGE, 1, 1, 5, 5, image="SoMXbrak"),)})
    with pytest.raises(PageError) as e:
        s.result()
    assert e.value.uid == it.uid


def test_long_history_and_empty_steps(session):
    from spinacz.editor import session as mod
    s, src = session()
    it = s.ws.items[0]
    for i in range(mod.MAX_STEPS + 20):
        s.set({it.uid: (Obj(RECT, float(i), 0, 5, 5, id=1),)})
    s.set({it.uid: s.objs(it)})                                         # nic nowego
    seen = []
    while s.undo():
        seen.append(s.objs(it)[0].x)
    assert seen[0] == mod.MAX_STEPS + 18 and seen[-1] == 19 and len(seen) == mod.MAX_STEPS
    s.redo()
    s.set({it.uid: s.objs(it)})
    assert s.can_redo                                                   # zapis bez zmiany nie kasuje „ponów”


def test_tool_change_stops_dragging(app, editor):
    from PySide6.QtCore import Qt
    e = editor()
    e.v.set_tool(RECT)
    e.mouse("press", 50, 50)
    e.mouse("move", 90, 90)
    e.v.set_tool("select")
    e.mouse("move", 120, 120)
    e.mouse("release", 120, 120)
    assert e.objs == ()
    e.v.add(Obj(RECT, 50, 50, 60, 60, fill="#FF0000"))
    e.mouse("press", 80, 80)
    e.mouse("move", 100, 100)
    e.mouse("press", 100, 100, button=Qt.MiddleButton)
    e.mouse("release", 100, 100, button=Qt.MiddleButton)
    e.key(Qt.Key_Delete)
    n = len(e.d.session._undo)
    e.mouse("move", 110, 110)
    e.mouse("release", 110, 110)
    assert e.objs == () and not e.v._live and len(e.d.session._undo) == n


def test_panel_keeps_typed_text(app, editor):
    """Rozmiar można wybrać przed pisaniem – użycie panelu nie kończy pola."""
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    e = editor()
    e.d.activateWindow()
    e.v.set_tool(TEXT)
    e.click(60, 80)
    e.d.props.size.setFocus()
    app.processEvents()
    assert e.v.editing
    le = e.d.props.size.lineEdit()
    le.selectAll()
    le.insert("33")
    QTest.keyClick(le, Qt.Key_Return)
    app.processEvents()
    assert e.d.isVisible() and e.d.focusWidget() is e.v                 # Enter wraca do pisania, okno zostaje
    e.type("Duze")
    e.d.props.size.setFocus()
    app.processEvents()
    e.v.setFocus()
    e.type(" litery")
    e.v.finish_text()
    assert (e.objs[0].text, e.objs[0].size) == ("Duze litery", 33.0)


def test_hard_space_and_copied_text(app, editor, clip):
    from PySide6.QtCore import Qt
    e = editor()
    e.v.add(Obj(TEXT, 50, 50, 100, 20, text="100 zł", font="Arial", size=14))
    e.mouse("double", *e.objs[0].center)
    copied = []
    clip.setText = copied.append
    e.key(Qt.Key_C, Qt.ControlModifier)
    e.v.finish_text()
    assert e.objs[0].text == "100 zł" and copied == ["100 zł"]


def test_watermark_does_not_cover_other_objects(editor):
    e = editor()
    e.v.add(Obj(RECT, 100, 100, 60, 60, fill="#FF0000"), Obj(TEXT, 20, 50, 260, 250, text="KOPIA", role=WATERMARK))
    e.v.select(())
    e.click(130, 130)
    assert e.v.selected()[0].kind == RECT
    e.click(40, 250)
    assert e.v.selected()[0].role == WATERMARK


def test_pasted_objects_land_on_the_page(editor):
    e = editor()
    e.v.paste([Obj(RECT, 900, 1000, 50, 50)], 0.0)
    x0, y0, x1, y1 = e.objs[0].bounds()
    assert 0 < x0 < x1 < 300 and 0 < y0 < y1 < 400


def test_value_being_typed_is_not_lost(app, editor):
    from spinacz.editor import typeset
    e = editor()
    e.v.add(typeset.measured(Obj(TEXT, 50, 50, 1, 1, text="abc", font="Arial", size=14)))
    le = e.d.props.size.lineEdit()
    e.d.props.size.setFocus()
    le.selectAll()
    le.insert("40")
    assert e.d.props.size.lineEdit().isModified()
    e.d.accept()
    assert app.focusWidget() is None or e.d.session.objs(e.d.items[0])[0].size == 40.0


def test_properties_of_many_objects_stay_different(app, editor):
    e = editor()
    e.v.add(Obj(LINE, 10, 10, 50, 0, width=1.0), Obj(LINE, 10, 30, 50, 0, width=5.0))
    e.d.props.width_.lineEdit().editingFinished.emit()                  # klik w pole i wyjście
    assert [o.width for o in e.objs] == [1.0, 5.0]
    e.d.props.width_.activated.emit(0)                                  # świadomy wybór z listy
    assert len({o.width for o in e.objs}) == 1


def test_signature_of_damaged_file(folder):
    from spinacz.editor import signature as sg
    os.makedirs(folder)
    for i, bad in enumerate(("[" * 20000, '{"kind":"ink","strokes":[[[1e999,1]]],"width":1e999}', '{"kind":"text","text":"x","font":{}}')):
        with open(os.path.join(folder, f"x{i}.json"), "w", encoding="utf-8") as f:
            f.write(bad)
    sg.saved()


def test_references_inside_strings_are_kept(app):
    src = fitz.open()
    p = src.new_page(width=100, height=100)
    p.insert_text((10, 50), "x")
    x = src.get_new_xref()
    src.update_object(x, "<</Type/XObject/Subtype/Form/BBox[0 0 9 9]/Info(x 12 0 R @7@ \\( 3 0 R y)/Name/A@1@>>")
    src.update_stream(x, b"0 0 9 9 re f")
    src.xref_set_key(p.xref, "Resources", f"<</XObject<</F {x} 0 R>>>>")
    form = ov.export(src, p.xref, "F")
    assert len(form.objects) == 1 and "12 0 R @7@" in form.objects[0][0]
    d = fitz.open()
    d.new_page()
    n = ov.apply(d, 0, ov.Overlay((), (ov.Piece("{}", b"q /F Do Q", (form.name,)),), (form,)))
    assert any("12 0 R @7@" in d.xref_object(d.get_page_xobjects(n)[i][0], ascii=True) for i in range(len(d.get_page_xobjects(n))))
