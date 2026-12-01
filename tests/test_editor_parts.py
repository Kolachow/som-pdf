"""Narzędzie „Treść”: maski, wzory, grupy, warstwy, wyjmowanie z treści i zmiany wielu obiektów naraz."""
from __future__ import annotations

import time
from dataclasses import replace

import pymupdf as fitz
import pytest
from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QMessageBox

from spinacz.edit import dom as D
from spinacz.edit import overlay as ov
from spinacz.edit.delta import apply_delta
from spinacz.editor import draw, typeset
from spinacz.editor.canvas import CONTENT, CROP, MANY, NODES
from spinacz.editor.content import id_of
from spinacz.editor.objects import IMAGE, PART, RECT, Obj, part_matrix
from spinacz.editor.session import MAX_CONTENTS
from spinacz.theme import LIGHT, build_qss
from spinacz.widgets import Slider

from test_edit import add_stream, image_xref, put_xobject, raw
from test_editor import app, clip, editor, win  # noqa: F401 – wspólne przygotowanie
from test_editor_content import PLAIN, apply_parts, content, opened, pix, shown, with_group

WHITE = (255, 255, 255)
GRADIENT = ("/Pattern<</P<</Type/Pattern/PatternType 2/Shading<</ShadingType 2/ColorSpace/DeviceRGB/Coords[50 0 100 0]"
            "/Extend[true true]/Function<</FunctionType 2/Domain[0 1]/C0[1 0 0]/C1[0 0 1]/N 1>>>>>>>>")


@pytest.fixture(autouse=True)
def said(monkeypatch):
    out: "list[str]" = []
    monkeypatch.setattr(QMessageBox, "information", staticmethod(lambda *a: out.append(a[2])))
    return out


def gone(c, i):
    o = c.obj(i)
    return replace(o, part=o.part._replace(removed=True))


def result(e):
    """(dokument, numer strony) po przyciśnięciu „Gotowe”."""
    e.d.accept()
    (n,) = e.d.result_pages.values()
    return e.d.ws.source(e.d.item.sid).doc, n


def over(doc, pno, c, images, *objs):
    return ov.apply(doc, pno, draw.compose(objs, c.matrix, typeset.FontPool(), images))


def differing(doc, a, b, level=60):
    """Punkty wyraźnie różne na obu stronach."""
    p, q = (doc[n].get_pixmap(dpi=100).samples for n in (a, b))
    return sum(abs(x - y) > level for x, y in zip(p, q))


def mask(doc, data=b"1 g 50 50 100 100 re f"):
    m = add_stream(doc, "<</Type/XObject/Subtype/Form/BBox[0 0 300 300]/Group<</S/Transparency/CS/DeviceGray>>>>", data)
    res = int(doc.xref_get_key(doc.page_xref(0), "Resources")[1].split()[0])
    doc.xref_set_key(res, "ExtGState", f"<</GM<</Type/ExtGState/SMask<</Type/Mask/S/Luminosity/G {m} 0 R>>>>>>")
    return doc


# ---- to, co zostaje w miejscu: maski, przycięcia napisem, wzory -------------------------------------------

@pytest.mark.parametrize("body", [b"q /GM gs 100 0 0 100 50 50 cm /Im Do Q", b"q /GM gs 1 0 0 rg 50 50 100 100 re f Q"])
def test_soft_mask_goes_with_its_object(body):
    doc = raw(body)
    put_xobject(doc, "Im", image_xref(doc))
    mask(doc)
    c = content(doc)
    before = pix(doc, 0, 100, 200)
    n = apply_parts(doc, c.obj(0).moved(120, 0))
    assert pix(doc, n, 220, 200) == before and pix(doc, n, 100, 200) == WHITE


def test_object_sharing_a_mask_is_lifted():
    doc = mask(raw(b"/GM gs 1 0 0 rg 50 50 40 40 re f 0 0 1 rg 100 100 40 40 re f"))
    c = content(doc)
    assert c.cut(c.obj(0).moved(120, 0)) and not c.cut(c.obj(0))


def test_object_clipped_by_text_is_lifted():
    c = content(raw(b"q BT /helv 90 Tf 40 100 Td 7 Tr (AB) Tj ET 1 0 0 rg 0 0 300 300 re f 0 0 1 rg 60 100 20 20 re f Q"))
    i = next(n.id for n in c.dom.nodes if n.kind == D.PATH)
    assert c.cut(c.obj(i).moved(50, 0))


@pytest.mark.parametrize("body", [b"/Pattern cs /P scn 50 50 50 50 re f", b"/Pattern CS /P SCN 20 w 60 60 30 30 re S"])
def test_object_filled_with_a_pattern_is_lifted(body):
    c = content(raw(body, GRADIENT))
    o = c.obj(0)
    assert c.cut(o.moved(150, 0)) and not c.cut(o)
    assert not c.cut(replace(o, fill="#00FF00" if o.part.paints[0] else "", stroke="#00FF00" if o.part.paints[1] else "").moved(9, 0))


def test_gradient_is_kept_when_dragged(editor, tmp_path):
    e = opened(editor, tmp_path, raw(b"/Pattern cs /P scn 50 50 50 50 re f", GRADIENT))
    before = [pix(e.d.ws.source(e.d.item.sid).doc, 0, x, 225) for x in (52, 75, 98)]
    e.click(75, 225)
    e.drag((75, 225), (90, 225), (225, 225))
    assert [o.kind for o in e.objs] == [PART, IMAGE]
    doc, n = result(e)
    got = [pix(doc, n, x + 150, 225) for x in (52, 75, 98)]
    assert got[0] == pytest.approx(before[0], abs=8) and got[2] == pytest.approx(before[2], abs=8) and pix(doc, n, 75, 225) == WHITE


# ---- krycie -------------------------------------------------------------------------------------------

def test_opacity_of_a_group_is_one_for_all_its_objects():
    doc = raw(b"/Logo Do")
    put_xobject(doc, "Logo", add_stream(doc, "<</Type/XObject/Subtype/Form/BBox[0 0 60 60]>>",
                                        b"1 0 0 rg 0 0 30 30 re f 0 0 1 rg 10 10 30 30 re f"))
    c = content(doc)
    n = apply_parts(doc, replace(c.obj(0), opacity=.5))
    assert pix(doc, n, 20, 280) == pytest.approx((127, 127, 255), abs=2)      # czerwone nie prześwituje


def test_opacity_of_a_group_that_sets_its_own():
    doc = raw(b"q 1 0 0 1 20 20 cm /Logo Do Q")
    put_xobject(doc, "Logo", add_stream(doc, "<</Type/XObject/Subtype/Form/BBox[0 0 60 60]/Resources<</ExtGState<</G<</ca 1/CA 1>>>>>>>>",
                                        b"/G gs 1 0 0 rg 0 0 30 30 re f"))
    c = content(doc)
    n = apply_parts(doc, replace(c.obj(0), opacity=.3))
    assert pix(doc, n, 24, 276) == pytest.approx((255, 178, 178), abs=2)


def test_opacity_of_a_group_and_a_change_inside():
    doc = with_group()
    c = content(doc)
    g = next(n.id for n in c.dom.nodes if n.kind == D.GROUP)
    n = apply_delta(doc, 0, c.delta((gone(c, g + 1), replace(c.obj(g), opacity=.5)), draw.Images()))
    assert pix(doc, n, 30, 270) == WHITE and pix(doc, n, 70, 230) == pytest.approx((127, 127, 255), abs=2)


def test_object_in_a_transparency_group_has_its_own_opacity():
    doc = raw(b"/G1 gs /Logo Do", "/ExtGState<</G1<</ca 0.5>>>>")
    put_xobject(doc, "Logo", add_stream(doc, "<</Type/XObject/Subtype/Form/BBox[0 0 60 60]/Group<</S/Transparency>>>>",
                                        b"1 0 0 rg 0 0 30 30 re f 0 0 1 rg 40 40 20 20 re f"))
    c = content(doc)
    inner = next(n.id for n in c.dom.nodes if n.kind == D.PATH)
    assert c.obj(inner).opacity == 1.0
    n = apply_parts(doc, replace(c.obj(inner), opacity=.2))
    assert pix(doc, n, 15, 285) == pytest.approx((255, 230, 230), abs=2) and pix(doc, n, 50, 250) == pytest.approx((127, 127, 255), abs=2)


@pytest.mark.parametrize("alpha", [1.0, 0.1])
def test_opacity_of_a_lifted_object(alpha):
    doc = raw(b"/G1 gs 1 0 0 rg 50 50 100 100 re f", "/ExtGState<</G1<</ca 0.3>>>>")
    c, images = content(doc), draw.Images()
    o = replace(c.obj(0), opacity=alpha)
    n = over(doc, apply_parts(doc, gone(c, 0)), c, images, c.lifted(o, images))
    assert pix(doc, n, 100, 200) == pytest.approx(pix(doc, apply_parts(doc, o), 100, 200), abs=2)


# ---- grupy --------------------------------------------------------------------------------------------

def test_removed_part_of_a_group_stays_removed_in_front(editor, tmp_path):
    e = opened(editor, tmp_path, with_group())
    e.v._enter(e.v.part(id_of(0)))
    e.v.select((id_of(1),))
    e.key(Qt.Key_Delete)
    e.key(Qt.Key_Escape)
    e.v.select((id_of(0),))
    e.v.reorder(True)
    doc, n = result(e)
    assert pix(doc, n, 30, 270) == WHITE and pix(doc, n, 70, 230) == (0, 0, 255)


def test_sprite_of_a_group_shows_changes_inside():
    c = content(with_group())
    g = next(n.id for n in c.dom.nodes if n.kind == D.GROUP)

    def pixel(changed):
        img, place = c.sprite([c.obj(g)], draw.Images(), 2.0, changed)
        k = img.width() / place.width()
        got = img.pixelColor(round((30 - place.left()) * k), round((270 - place.top()) * k))
        return got.red(), got.green(), got.alpha()
    inner = replace(c.obj(g + 1), fill="#FFFF00")
    assert [pixel({}), pixel({inner.id: inner}), pixel({inner.id: gone(c, g + 1)})] == [(255, 0, 255), (255, 255, 255), (0, 0, 0)]
    c.close()


def test_opened_group_closes_when_undo_moves_it(editor, tmp_path):
    e = opened(editor, tmp_path, with_group())
    e.click(30, 270)
    e.drag((30, 270), (40, 270), (130, 270))
    e.d.undo()
    e.v._enter(e.v.part(id_of(0)))
    assert e.v.group == 0
    e.d.redo()
    assert e.v.group is None and part_matrix(e.objs[0])[4] == 100
    e.click(130, 270)
    assert [o.part.node for o in e.v.selected()] == [0]


# ---- warstwy, ostre naroża, białe tło ------------------------------------------------------------------

def test_hidden_layer_is_not_in_the_lifted_object():
    doc = raw(b"/Logo Do 0 g 200 200 9 9 re f")
    off = doc.add_ocg("ukryta", on=False)
    put_xobject(doc, "Logo", add_stream(doc, f"<</Type/XObject/Subtype/Form/BBox[0 0 100 100]/Resources<</Properties<</H {off} 0 R>>>>>>",
                                        b"1 1 0 rg 0 0 100 100 re f /OC /H BDC 0 0 1 rg 20 20 40 40 re f EMC"))
    doc = fitz.open("pdf", doc.tobytes())
    c, images = content(doc), draw.Images()
    assert pix(doc, 0, 40, 260) == (255, 255, 0)
    n = over(doc, apply_parts(doc, gone(c, 0)), c, images, c.lifted(c.obj(0), images))
    doc = fitz.open("pdf", doc.tobytes())
    assert pix(doc, n, 40, 260) == (255, 255, 0)


def test_sharp_corners_are_lifted_whole():
    doc = raw(b"0 0 0 RG 12 w 50 100 m 150 115 l 50 130 l S")
    c, images = content(doc), draw.Images()
    n = over(doc, apply_parts(doc, gone(c, 0)), c, images, c.lifted(c.obj(0), images))
    assert differing(doc, 0, n) == 0


def test_path_with_a_saved_state_inside():
    doc = raw(b"1 0 0 rg 50 50 20 20 re f 0 0 m q 10 10 l S Q")
    c, images = content(doc), draw.Images()
    n = over(doc, apply_parts(doc, gone(c, 0)), c, images, c.lifted(c.obj(0), images))
    assert pix(doc, n, 60, 240) == (255, 0, 0)


def test_object_sent_to_back_is_not_hidden_by_the_sheet(editor, tmp_path):
    e = opened(editor, tmp_path, raw(b"1 1 1 rg 0 0 300 300 re f 1 0 0 rg 50 50 100 100 re f 0 0 1 rg 100 100 100 100 re f"))
    e.click(60, 240)
    e.v.reorder(False)
    assert len(e.d.session._undo) == 2                      # jeden krok
    e.d.undo()
    assert e.objs == ()
    e.d.redo()
    doc, n = result(e)
    assert pix(doc, n, 60, 240) == (255, 0, 0) and pix(doc, n, 125, 175) == (0, 0, 255)


def added(e, o):
    from spinacz.editor.canvas import SELECT
    e.v.set_tool(SELECT)
    e.v.add(o)


@pytest.mark.parametrize("tool", ["select", "content"])
def test_added_object_goes_under_the_page_content_and_back(editor, tmp_path, tool):
    """Decyzja użytkownika (1.9): „na spód” chowa obiekt dopisany także pod oryginalną treść."""
    e = opened(editor, tmp_path, raw(b"1 1 1 rg 0 0 300 300 re f 0 0 1 rg 100 100 100 100 re f"))
    added(e, Obj(RECT, 50, 50, 100, 100, fill="#FF0000", stroke=""))
    i = e.v.selection
    if tool == "content":
        e.v.set_tool(CONTENT)
        e.v.select(i)
    e.d._command("back")
    assert e.v.selection == i and len(e.d.session._undo) == 3           # dodanie i jeden krok
    red = next(o for o in e.objs if o.id == i[0])
    assert red.under
    doc, n = result(e)
    assert pix(doc, n, 60, 60) == (255, 0, 0) and pix(doc, n, 125, 125) == (0, 0, 255)
    e.d.undo()
    assert not e.objs[0].under and len(e.objs) == 1
    e.d.redo()
    e.click(60, 60)
    assert e.v.selection == i                                           # da się go zaznaczyć
    e.d._command("front")
    doc, n = result(e)
    assert pix(doc, n, 60, 60) == (255, 0, 0) and pix(doc, n, 125, 125) == (255, 0, 0)


def test_unreadable_content_still_lets_the_object_go_under(editor, tmp_path, monkeypatch):
    e = opened(editor, tmp_path, raw(b"0 0 1 rg 100 100 100 100 re f"))
    added(e, Obj(RECT, 50, 50, 100, 100, fill="#FF0000"))
    monkeypatch.setattr(e.d, "_page_content", lambda: None)
    e.d._command("back")
    assert e.objs[0].under


def test_white_sheet_in_the_middle_refuses_send_to_back(editor, tmp_path, said):
    e = opened(editor, tmp_path, raw(b"1 0 0 rg 50 50 100 100 re f 1 1 1 rg 0 0 300 300 re f 0 0 1 rg 60 60 20 20 re f"))
    e.click(70, 230)
    e.v.reorder(False)
    e.app.processEvents()
    assert len(said) == 1 and e.objs == ()


# ---- wiele obiektów ------------------------------------------------------------------------------------

def grid(n, extra=b""):
    return extra + b" ".join(b"0.5 0 0 rg %d %d 2 2 re f" % (10 + i % 70 * 4, 10 + i // 70 * 4) for i in range(n))


def test_many_objects_move_quickly(editor, tmp_path):
    e = opened(editor, tmp_path, raw(grid(2000)))
    start = time.monotonic()
    e.key(Qt.Key_A, Qt.ControlModifier)
    assert len(e.v.selection) == 2000
    e.key(Qt.Key_Right)
    e.v._live = {o.id: o.moved(5, 5) for o in e.v.selected()}
    for _ in range(3):
        e.v.viewport().grab()
    assert len(e.v.content._sprites) <= 2 and time.monotonic() - start < 8


def test_many_objects_leaving_a_clip_become_one(editor, tmp_path):
    e = opened(editor, tmp_path, raw(b"q 0 0 290 60 re W n " + grid(MANY + 6) + b" Q 0 0 1 rg 200 200 50 50 re f"))
    e.v.select(tuple(id_of(i) for i in range(MANY + 6)))
    e.v.put({o.id: o.moved(20, -150) for o in e.v.selected()})
    (free,) = [o for o in e.objs if o.kind == IMAGE]
    assert e.v.selection == (free.id,) and all(o.part.removed for o in e.objs if o.kind == PART)
    doc, n = result(e)
    assert pix(doc, n, 31, 139) == pytest.approx((128, 0, 0), abs=2) and pix(doc, n, 11, 289) == WHITE


def test_many_objects_copied_as_one(editor, tmp_path):
    e = opened(editor, tmp_path, raw(grid(MANY + 1)))
    e.key(Qt.Key_A, Qt.ControlModifier)
    got = e.v.detached(e.v.selected())
    assert len(got) == 1 and got[0].kind == IMAGE
    e.v.select(e.v.selection[:MANY])
    assert len(e.v.detached(e.v.selected())) == MANY


def test_removing_many_objects_is_linear():
    c = content(raw(grid(4000)))
    start = time.monotonic()
    c.delta(tuple(gone(c, i) for i in range(4000)), draw.Images())
    assert time.monotonic() - start < 3


def test_rubber_band_follows_changed_objects(editor, tmp_path):
    e = opened(editor, tmp_path, raw(PLAIN))
    e.click(225, 75)
    e.drag((225, 75), (215, 85), (225, 135))
    e.v.select(())
    e.drag((190, 100), (200, 110), (262, 172))
    assert e.v.selection == (id_of(1),)
    e.v.select(())
    e.drag((190, 40), (200, 50), (262, 98))
    assert e.v.selection == ()


def test_order_is_kept_when_brought_to_front(editor, tmp_path):
    e = opened(editor, tmp_path, raw(b"1 0 0 rg 50 50 100 100 re f 0 0 1 rg 100 100 100 100 re f"))
    e.v.select((id_of(1), id_of(0)))
    e.v.reorder(True)
    doc, n = result(e)
    assert pix(doc, n, 125, 175) == (0, 0, 255)


def test_failed_lift_changes_nothing(editor, tmp_path, said, monkeypatch, clip):
    e = opened(editor, tmp_path, raw(PLAIN))
    e.click(225, 75)

    def broken(*a, **kw):
        raise ValueError
    monkeypatch.setattr(e.v.content, "lifted", broken)
    e.v.duplicate_selected()
    e.v.reorder(True)
    e.d.cut()
    e.app.processEvents()
    assert e.objs == () and len(said) == 3


# ---- okno ----------------------------------------------------------------------------------------------

def test_same_change_keeps_other_looks():
    doc = raw(b"q 0 0 1 rg 100 0 0 100 50 50 cm /Im Do Q", pages=2)
    x = doc.get_new_xref()
    doc.update_object(x, "<</Type/XObject/Subtype/Image/Width 8/Height 8/BitsPerComponent 1/ImageMask true>>")
    doc.update_stream(x, bytes(8), new=True)
    put_xobject(doc, "Im", x)
    doc.xref_set_key(doc.page_xref(1), "Contents", f"{add_stream(doc, '<<>>', b'q 1 0 0 rg 100 0 0 100 50 50 cm /Im Do Q')} 0 R")
    c0, c1 = content(doc, 0), content(doc, 1)
    (got,) = c1.alike(c0.obj(0).moved(20, 0), x, (), c0)
    assert got.fill == "#FF0000" and got.x == 70
    (got,) = c1.alike(replace(c0.obj(0), fill="#00FF00"), x, (), c0)
    assert got.fill == "#00FF00"


def test_removing_everywhere_is_one_step(editor, tmp_path):
    e = opened(editor, tmp_path, with_group(pages=3))
    e.click(30, 270)
    e.d._remove_everywhere(e.v.selected()[0])
    assert len(e.d.session.changed()) == 3 and shown(e)(30, 270) == WHITE
    e.d.undo()
    assert not e.d.session.changed() and shown(e)(30, 270) == (255, 0, 0)


def test_menu_does_not_read_other_pages(editor, tmp_path):
    e = opened(editor, tmp_path, with_group(pages=40))
    e.click(30, 270)
    names = []

    def close():
        menu = e.app.activePopupWidget()
        names.extend(a.text() for a in menu.actions())
        menu.close()
    QTimer.singleShot(50, close)
    e.d._menu(QPoint(5, 5))
    assert "Usuń ze wszystkich stron" in names and len(e.d.session.pages) < 5


def test_undo_on_another_page_selects_nothing_of_its_content(editor, tmp_path):
    e = opened(editor, tmp_path, raw(PLAIN, pages=2))
    e.click(225, 75)
    e.drag((225, 75), (215, 85), (175, 85))
    e.d._navigate(1)
    e.click(100, 200)
    assert e.v.selection == (id_of(0),)
    e.d.undo()
    assert e.d.row == 0 and e.v.selection == ()


def test_cut_while_editing_nodes_removes_the_object(editor, tmp_path, clip):
    e = opened(editor, tmp_path, raw(PLAIN))
    e.click(225, 75)
    e.v.set_mode(NODES)
    e.v._node = 2
    e.d.cut()
    assert [o.part.removed for o in e.objs] == [True]


def test_content_of_the_current_page_is_kept(editor, tmp_path):
    e = opened(editor, tmp_path, with_group(pages=MAX_CONTENTS + 4))
    e.click(30, 270)
    e.drag((30, 270), (40, 270), (130, 270))
    c = e.v.content
    e.d._everywhere(e.v.selected()[0])
    assert e.d.session.page(e.d.item).content is c
    assert sum(p.content is not None for p in e.d.session.pages.values()) <= MAX_CONTENTS + 1
    c.sprite(e.v.selected(), e.v.images, 1.0)
    e.d.done(0)
    assert c._scratch is None


def test_slider_steps_make_no_pages(editor, tmp_path):
    e = opened(editor, tmp_path, raw(PLAIN))
    e.click(225, 75)
    doc = e.d.ws.source(e.d.item.sid).doc
    n = len(doc)
    for v in range(90, 40, -5):
        e.d.props.opacity.setValue(v)
    assert len(doc) == n and e.objs[0].opacity == .45
    e.d._show_under()
    assert len(doc) == n + 1 and shown(e)(225, 75) == pytest.approx((140, 255, 140), abs=3)


def test_page_is_not_redrawn_while_another_thread_reads(editor, tmp_path):
    e = opened(editor, tmp_path, raw(PLAIN))
    e.d._busy = True
    e.d._settle.start(0)
    e.d._show_under()
    assert e.d._settle.isActive()
    e.d._busy = False
    e.d._show_under()
    assert not e.d._settle.isActive()


def test_crop_frame_shows_the_whole_picture(editor, tmp_path):
    doc = raw(b"q 100 0 0 100 50 50 cm /Im Do Q")
    put_xobject(doc, "Im", image_xref(doc))
    e = opened(editor, tmp_path, doc)
    e.click(100, 200)
    e.v.set_mode(CROP)
    e.drag((150, 200), (140, 200), (100, 200))
    assert e.objs[0].part.crop[2] == pytest.approx(.5, abs=.02)
    e.v.viewport().grab()
    img, place = e.v.content.sprite(e.v.selected(), e.v.images, 1.0, e.v.changed(), True)
    assert place.width() > 95                               # przycięta połowa nadal widoczna w trakcie przycinania
    e.v.set_mode("")


def test_right_button_does_not_release_the_slider(app):
    s = Slider()
    s.setStyleSheet(build_qss(LIGHT))
    s.setRange(5, 100)
    s.resize(200, 24)
    s.show()
    QTest.mousePress(s, Qt.LeftButton, Qt.NoModifier, QPoint(150, 12))
    QTest.mouseClick(s, Qt.RightButton, Qt.NoModifier, QPoint(150, 12))
    assert s.isSliderDown()
    QTest.mouseRelease(s, Qt.LeftButton, Qt.NoModifier, QPoint(150, 12))
    assert not s.isSliderDown()
    s.hide()


def test_refused_move_returns_the_object(editor, tmp_path, said, monkeypatch):
    e = opened(editor, tmp_path, raw(b"q 20 20 100 100 re W n 1 0 0 rg 30 30 20 20 re f 0 0 1 rg 60 60 20 20 re f Q"))

    def broken(*a, **kw):
        raise ValueError
    monkeypatch.setattr(e.v.content, "lifted", broken)
    e.click(40, 260)
    e.drag((40, 260), (60, 250), (200, 100))
    e.app.processEvents()
    assert e.objs == () and len(said) == 1 and not e.v._live and e.v.selected()[0].bounds()[0] == pytest.approx(30)


def test_objects_added_under_and_over_keep_their_place(editor, tmp_path):
    e = opened(editor, tmp_path, raw(PLAIN))
    a, b = Obj(RECT, 10, 10, 20, 20, id=901, under=True, fill="#00FF00"), Obj(RECT, 40, 10, 20, 20, id=902, fill="#00FF00")
    e.v.commit((b, a))
    e.v.select((902, id_of(2), id_of(0), 901))
    assert [o.id for o in e.v.selected()] == [901, id_of(0), id_of(2), 902]
    e.v.set_tool(CONTENT)
