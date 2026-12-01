"""Narzędzie „Treść”: zaznaczanie i zmiany oryginalnych obrazów, kształtów i grup strony."""
from __future__ import annotations

import os
import time
from dataclasses import replace

import pymupdf as fitz
import pytest

from spinacz.edit import dom as D
from spinacz.edit import overlay as ov
from spinacz.edit.interp import interpret
from spinacz.editor import nodes
from spinacz.editor.canvas import CONTENT, CROP, NODES, SELECT
from spinacz.editor.content import Content, id_of
from spinacz.editor.objects import IMAGE, PART, RECT, UNKNOWN, WHOLE, Obj, cropped, part_matrix, part_scale

from test_edit import add_stream, image_xref, put_xobject, raw
from test_editor import app, clip, editor, win  # noqa: F401 – wspólne przygotowanie

ID = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
# 300 × 300, układ ekranu: czerwony kwadrat 50–150 × 150–250, zielony 200–250 × 50–100, linia 20–280 na wysokości 280
PLAIN = b"1 0 0 rg 0 0 1 RG 4 w 50 50 100 100 re B 0 1 0 rg 200 200 50 50 re f 0 0 0 RG 1 w 20 20 m 280 20 l S"


def content(doc, pno=0):
    return Content(doc, pno, interpret(doc, pno), ov.page_matrix(doc, pno), (doc[pno].rect.width, doc[pno].rect.height))


def with_image(body=b"q 100 0 0 100 50 50 cm /Im Do Q", rgb=(200, 30, 30)):
    doc = raw(body)
    put_xobject(doc, "Im", image_xref(doc, rgb))
    return doc


def with_group(pages=1):
    """Logo (kwadrat i pasek) na każdej stronie: ekran 20–80 × 220–280; w środku czerwony kwadrat 20–50 × 250–280."""
    doc = raw(b"q 1 0 0 1 20 20 cm /Logo Do Q 0 1 0 rg 200 200 50 50 re f", pages=pages)
    logo = add_stream(doc, "<</Type/XObject/Subtype/Form/BBox[0 0 60 60]>>",
                      b"1 0 0 rg 0 0 30 30 re f 0 0 1 rg 40 40 20 20 re f")
    put_xobject(doc, "Logo", logo)
    return doc


# ---- spis obiektów -----------------------------------------------------------------------------------

def test_objects_know_their_place_and_look():
    c = content(raw(PLAIN))
    o = c.obj(0)
    assert (o.kind, o.id, o.part.kind) == (PART, id_of(0), D.PATH)
    assert (o.fill, o.stroke, o.width, o.opacity) == ("#FF0000", "#0000FF", 4.0, 1.0)
    assert [round(v) for v in (o.x, o.y, o.w, o.h)] == [48, 148, 104, 104] and part_matrix(o) == ID
    assert c.obj(1).stroke == "" and c.obj(2).fill == ""
    assert c.same(o) and not c.same(o.moved(1, 0))


def test_hit_uses_the_real_shape():
    c = content(raw(PLAIN))
    assert c.hit(100, 200, 2) == 0 and c.hit(225, 75, 2) == 1 and c.hit(100, 281, 2) == 2
    assert c.hit(170, 170, 2) is None and c.hit(100, 270, 2) is None
    ring = content(raw(b"0 0 0 RG 2 w 50 50 200 200 re S 1 0 0 rg 100 100 m 200 100 l 100 200 l f"))
    assert ring.hit(51, 150, 2) == 0 and ring.hit(60, 60, 2) is None
    assert ring.hit(110, 190, 2) == 1 and ring.hit(190, 110, 2) is None          # poza trójkątem


def test_hit_follows_changed_objects():
    c = content(raw(PLAIN))
    moved = c.obj(0).moved(100, -100)
    assert c.hit(100, 200, 2, None, (moved,)) is None and c.hit(170, 100, 2, None, (moved,)) == 0
    gone = replace(c.obj(0), part=c.obj(0).part._replace(removed=True))
    assert c.hit(100, 200, 2, None, (gone,)) is None


def test_groups_come_first_and_can_be_entered():
    c = content(with_group())
    g = next(n.id for n in c.dom.nodes if n.kind == D.GROUP)
    assert c.hit(30, 270, 2) == g and c.hit(70, 230, 2) == g and c.hit(60, 260, 2) is None
    inner = c.hit(30, 270, 2, g)
    assert c.dom.nodes[inner].kind == D.PATH and c.parent[inner] == g
    assert c.hit(225, 75, 2, g) is None                     # poza otwartą grupą
    assert c.tops() == [g, 3] and len(c.tops(g)) == 2
    o = c.obj(g)
    assert [round(v) for v in (o.x, o.y, o.w, o.h)] == [20, 220, 60, 60]


def test_wrapper_of_the_whole_page_is_not_a_group():
    doc = raw(b"/All Do")
    put_xobject(doc, "All", add_stream(doc, "<</Type/XObject/Subtype/Form/BBox[0 0 300 300]>>", PLAIN))
    c = content(doc)
    assert [c.dom.nodes[i].kind for i in c.tops()] == [D.PATH] * 3


def test_white_sheet_and_empty_objects_are_not_selectable():
    c = content(raw(b"1 1 1 rg 0 0 300 300 re f 0 0 0 rg 10 10 0 0 re f 0 0 1 rg 400 400 10 10 re f 20 20 30 30 re f"))
    assert c.hit(200, 200, 2) is None and c.hit(30, 270, 2) == 3


def test_coloured_background_is_large():
    c = content(raw(b"0.9 0.9 1 rg 0 0 300 300 re f 1 0 0 rg 20 20 30 30 re f"))
    assert c.hit(200, 200, 2) == 0 and c.large(0) and not c.large(1)


def test_hidden_layer_is_not_selectable():
    doc = raw(b"/OC /L BDC 1 0 0 rg 50 50 50 50 re f EMC 0 1 0 rg 200 200 50 50 re f")
    layer = doc.add_ocg("ukryta", on=False)
    res = int(doc.xref_get_key(doc.page_xref(0), "Resources")[1].split()[0])
    doc.xref_set_key(res, "Properties", f"<</L {layer} 0 R>>")
    doc = fitz.open("pdf", doc.tobytes())
    c = content(doc)
    assert c.hit(75, 225, 2) is None and c.hit(225, 75, 2) is not None


def test_tilted_picture_has_a_tilted_frame():
    c = content(with_image(b"q 70.7107 70.7107 -70.7107 70.7107 150 50 cm /Im Do Q"))
    o = c.obj(0)
    assert o.angle == -45 and (round(o.w), round(o.h)) == (100, 100)
    assert c.hit(150, 180, 2) == 0 and c.hit(100, 100, 2) is None


def test_frame_of_rotated_page():
    doc = raw(PLAIN)
    doc[0].set_rotation(90)
    c = content(doc)
    o = c.obj(1)
    assert [round(v) for v in (o.x, o.y, o.w, o.h)] == [200, 200, 50, 50] and c.hit(225, 225, 2) == 1


def test_pattern_colour_is_unknown():
    doc = raw(b"/Pattern cs /P scn 50 50 100 100 re f", "/Pattern<</P<</Type/Pattern/PatternType 2/Shading<</ShadingType 2/ColorSpace"
              "/DeviceRGB/Coords[0 0 300 0]/Function<</FunctionType 2/Domain[0 1]/C0[1 0 0]/C1[0 0 1]/N 1>>>>>>>>")
    assert content(doc).obj(0).fill == UNKNOWN


# ---- zmiany ------------------------------------------------------------------------------------------

def apply_parts(doc, *objs, images=None):
    from spinacz.edit.delta import apply_delta
    from spinacz.editor import draw
    c = content(doc)
    return apply_delta(doc, 0, c.delta(tuple(objs), images or draw.Images()))


def pix(doc, pno, x, y):
    return doc[pno].get_pixmap(dpi=144).pixel(round(x * 2), round(y * 2))


@pytest.mark.parametrize("rotation", [0, 90, 180, 270])
def test_moved_scaled_and_turned_object_lands_under_its_frame(rotation):
    doc = with_image(b"q 80 0 0 40 50 50 cm /Im Do Q")
    doc[0].set_rotation(rotation)
    c = content(doc)
    o = replace(c.obj(0), x=120.0, y=90.0, w=c.obj(0).w * 1.5, h=c.obj(0).h * 0.8, angle=30.0)
    n = apply_parts(doc, o)
    from spinacz.edit.dom import apply
    m = o.matrix()
    for fx, fy, inside in ((.05, .05, True), (.95, .95, True), (.05, .95, True), (.5, .5, True), (-.1, .5, False), (1.1, .5, False),
                           (.5, -.1, False), (.5, 1.1, False)):
        x, y = apply(m, fx * o.w, fy * o.h)
        assert (pix(doc, n, x, y) == (200, 30, 30)) == inside


def test_look_of_a_shape_changes():
    doc = raw(PLAIN)
    o = replace(content(doc).obj(0), fill="#FFFF00", stroke="", opacity=1.0)
    n = apply_parts(doc, o)
    assert pix(doc, n, 100, 200) == (255, 255, 0) and pix(doc, n, 49, 200) == (255, 255, 255)
    n = apply_parts(doc, replace(content(doc).obj(1), stroke="#000000"))
    assert pix(doc, n, 200, 75) == (0, 0, 0) and pix(doc, n, 225, 75) == (0, 255, 0)


def test_line_width_is_given_as_seen():
    doc = raw(b"q 2 0 0 2 0 0 cm 0 0 0 RG 5 w 10 75 m 140 75 l S Q")
    o = content(doc).obj(0)
    assert o.width == 10.0
    n = apply_parts(doc, replace(o, width=2.0))
    assert interpret(doc, n).nodes[0].width == 1.0
    assert part_scale(replace(o, w=o.w * 2, h=o.h * 2)) == pytest.approx(2)


def test_crop_keeps_the_rest_in_place():
    doc = with_image()
    o = cropped(content(doc).obj(0), (0.5, 0.0, 1.0, 1.0))
    assert [round(v) for v in (o.x, o.y, o.w, o.h)] == [100, 150, 50, 100] and part_matrix(o) == ID
    n = apply_parts(doc, o)
    assert pix(doc, n, 75, 200) == (255, 255, 255) and pix(doc, n, 125, 200) == (200, 30, 30)
    again = cropped(replace(o, x=10.0), WHOLE)              # cofnięte przycięcie przesuniętego obrazu
    assert [round(v) for v in (again.x, again.w)] == [-40, 100]
    n = apply_parts(doc, replace(o, x=200.0, angle=90.0))
    assert pix(doc, n, 225, 200) == (200, 30, 30) and pix(doc, n, 125, 200) == (255, 255, 255)


def test_replaced_image_is_upright_and_fits():
    from PySide6.QtGui import QColor, QImage
    from spinacz.editor import draw
    for rotation in (0, 90):
        doc = with_image()
        doc[0].set_rotation(rotation)
        images = draw.Images()
        img = QImage(40, 20, QImage.Format_RGB32)
        img.fill(QColor(0, 0, 255))
        for x in range(40):
            for y in range(10):
                img.setPixelColor(x, y, QColor(0, 255, 0))  # górna połowa zielona
        name, w, h = images.add_image(img)
        c = content(doc)
        o = c.obj(0)
        new = replace(o, y=o.y + 25, h=50.0, part=o.part._replace(image=name))
        n = apply_parts(doc, new, images=images)
        x, y = new.center
        assert pix(doc, n, x, y - 15) == (0, 255, 0) and pix(doc, n, x, y + 15) == (0, 0, 255)
        assert pix(doc, n, x, y - 35) == (255, 255, 255)


def test_stencil_takes_a_new_colour():
    doc = raw(b"q 0 0 1 rg 100 0 0 100 50 50 cm /Im Do Q")
    x = doc.get_new_xref()
    doc.update_object(x, "<</Type/XObject/Subtype/Image/Width 8/Height 8/BitsPerComponent 1/ImageMask true>>")
    doc.update_stream(x, bytes(8), new=True)
    put_xobject(doc, "Im", x)
    o = content(doc).obj(0)
    assert o.fill == "#0000FF" and o.part.paints == (True, False)
    n = apply_parts(doc, replace(o, fill="#00FF00"))
    assert pix(doc, n, 100, 200) == (0, 255, 0)
    n = apply_parts(doc, replace(o, fill="#00FF00", opacity=.5))
    assert pix(doc, n, 100, 200)[0] == pytest.approx(127, abs=2)


def test_new_nodes_keep_the_shift():
    doc = raw(PLAIN)
    c = content(doc)
    o = replace(c.obj(1), x=100.0, y=100.0, w=100.0, h=100.0)
    shape = list(c.shape(o))
    shape[2] = ("l", (260, 260))
    new = c.reshaped(o, shape)
    assert part_matrix(new) == pytest.approx(part_matrix(o))
    n = apply_parts(doc, new)
    assert pix(doc, n, 205, 95) == (0, 255, 0)              # prawy górny róg: 2 × dalej


def test_cut_objects():
    shared = content(raw(b"q 20 20 100 100 re W n 1 0 0 rg 30 30 20 20 re f 0 0 1 rg 60 60 20 20 re f Q"))
    o = shared.obj(0)
    assert not shared.cut(o) and not shared.cut(o.moved(10, -10)) and shared.cut(o.moved(100, 0))
    own = content(raw(b"q 30 30 20 20 re W n 1 0 0 rg 0 0 300 300 re f Q"))
    assert not own.cut(own.obj(0).moved(100, 0))            # przycięcie idzie razem z obiektem
    part = content(raw(b"20 20 100 100 re W n 1 0 0 rg 90 90 80 80 re f 0 0 1 rg 30 30 9 9 re f"))
    assert part.cut(part.obj(0).moved(-5, 5))               # widać tylko część – przesuwałaby się pod przycięciem


def test_lifted_object_looks_the_same():
    from spinacz.editor import draw
    from spinacz.edit.overlay import Overlay, apply
    from spinacz.editor import typeset
    doc = raw(PLAIN)
    c = content(doc)
    images = draw.Images()
    o = replace(c.obj(0).moved(80, -60), fill="#FFFF00")
    free = c.lifted(o, images)
    assert free.kind == IMAGE and free.center == pytest.approx(o.center)
    out = fitz.open()
    out.new_page(width=300, height=300)
    n = apply(out, 0, draw.compose((free,), c.matrix, typeset.FontPool(), images))
    assert isinstance(draw.compose((free,), c.matrix, typeset.FontPool(), images), Overlay)
    assert pix(out, n, 180, 140) == (255, 255, 0) and pix(out, n, 130, 140) == (0, 0, 255) and pix(out, n, 120, 140) == (255, 255, 255)
    c.close()


def test_sprite_shows_only_the_object():
    from spinacz.editor import draw
    c = content(raw(PLAIN))
    img, place = c.sprite([c.obj(0)], draw.Images(), 2.0)
    assert place.contains(50, 150) and place.width() < 130
    k = img.width() / place.width()
    inside = img.pixelColor(round((100 - place.left()) * k), round((200 - place.top()) * k))
    assert (inside.red(), inside.green(), inside.alpha()) == (255, 0, 255) and img.pixelColor(1, 1).alpha() == 0
    assert c.sprite([c.obj(0).moved(5, 5)], draw.Images(), 2.0)[0] is img      # samo przesunięcie – ten sam obraz
    c.close()
    assert c._scratch is None


# ---- węzły -------------------------------------------------------------------------------------------

BOX = (("m", (0.0, 0.0)), ("l", (10.0, 0.0)), ("l", (10.0, 10.0)), ("l", (0.0, 10.0)), ("h", ()))
CLOSED = (*BOX[:-1], ("l", (0.0, 0.0)), ("h", ()))
CURVE = (("m", (0.0, 0.0)), ("c", (0.0, 5.0, 5.0, 10.0, 10.0, 10.0)), ("c", (15.0, 10.0, 20.0, 5.0, 20.0, 0.0)))


def test_node_moves_with_its_handles_and_its_twin():
    assert nodes.ends(BOX) == [(0, 0), (1, 0), (2, 0), (3, 0)] == nodes.ends(CLOSED)
    assert nodes.moved(BOX, (2, 0), 15, 16)[2] == ("l", (15, 16))
    got = nodes.moved(CLOSED, (0, 0), -1, -2)
    assert got[0] == ("m", (-1, -2)) and got[4] == ("l", (-1, -2))
    got = nodes.moved(CURVE, (1, 4), 12, 13)
    assert got[1] == ("c", (0, 5, 7, 13, 12, 13)) and got[2] == ("c", (17, 13, 20, 5, 20, 0))
    assert nodes.moved(CURVE, (2, 0), 1, 1)[2] == ("c", (1, 1, 20, 5, 20, 0))      # sam punkt kontrolny
    assert nodes.handles(CURVE, 1) == [(1, 2), (2, 0)] and nodes.handles(CURVE, 0) == [(1, 0)]


def test_node_is_removed():
    assert nodes.without(BOX, 1) == (("m", (0, 0)), ("l", (10, 10)), ("l", (0, 10)), ("h", ()))
    assert nodes.without(BOX, 0) == (("m", (10, 0)), ("l", (10, 10)), ("l", (0, 10)), ("h", ()))
    got = nodes.without(CLOSED, 0)
    assert got[0] == ("m", (10, 0)) and got[-2] == ("l", (10, 0))
    assert nodes.without(CURVE, 1) == (("m", (0, 0)), ("c", (0, 5, 20, 5, 20, 0)))
    assert nodes.without((("m", (0, 0)), ("l", (5, 5))), 1) is None
    two = (*BOX, ("m", (50, 50)), ("l", (60, 60)))
    assert nodes.without(two, 6) == BOX


def test_node_is_added_without_changing_the_shape():
    shape, i = nodes.split(CURVE, 1, 0.5)
    assert i == 1 and len(shape) == 4 and shape[1][1][-2:] == shape[1][1][-2:] == nodes.point_at((0, 0), CURVE[1][1], 0.5)
    for t in (0.1, 0.4):
        assert nodes.point_at((0, 0), shape[1][1], 2 * t) == pytest.approx(nodes.point_at((0, 0), CURVE[1][1], t))
    shape, i = nodes.split(BOX, 4, 0.5)                     # odcinek zamykający
    assert shape[4] == ("l", (0, 5)) and shape[5] == ("h", ())
    import math
    assert nodes.nearest(BOX, 5, 1, math.dist) == (1, 1, 0.5)
    assert nodes.nearest(BOX, -1, 5, math.dist)[1] == 4


# ---- okno --------------------------------------------------------------------------------------------

def opened(editor, tmp_path, doc, **kw):
    path = tmp_path / "tresc.pdf"
    doc.save(path)
    e = editor(path=str(path), **kw)
    e.v.set_tool(CONTENT)
    assert e.v.content is not None
    return e


def shown(e):
    """Strona, którą widać, w punkcie (x, y)."""
    src = e.d.ws.source(e.d.item.sid)
    n = e.d.session.shown(e.d.item)
    return lambda x, y: pix(src.doc, n, x, y)


def test_select_move_resize_and_undo(editor, tmp_path):
    e = opened(editor, tmp_path, raw(PLAIN))
    e.click(100, 200)
    assert e.v.selection == (id_of(0),) and e.objs == ()
    e.drag((100, 200), (110, 190), (180, 120))
    (o,) = e.objs
    assert o.kind == PART and [round(v) for v in part_matrix(o)[4:]] == [80, -80]
    at = shown(e)
    assert at(180, 120) == (255, 0, 0) and at(60, 240) == (255, 255, 255) and at(225, 75) == (0, 255, 0)
    e.click(180, 120)
    assert e.v.selection == (id_of(0),)
    e.d.undo()
    assert e.objs == () and shown(e)(60, 240) == (255, 0, 0)
    e.d.redo()
    assert len(e.objs) == 1
    e.v.select((id_of(0),))
    x, y = e.v.selected()[0].corners()[2]
    e.drag((x, y), (x + 20, y + 20), (x + 52, y + 52))
    assert e.objs[0].w == pytest.approx(156, abs=2) and e.objs[0].w == pytest.approx(e.objs[0].h, abs=.1)


def test_delete_restore_and_result(editor, tmp_path):
    from PySide6.QtCore import Qt
    e = opened(editor, tmp_path, raw(PLAIN))
    e.click(225, 75)
    e.key(Qt.Key_Delete)
    assert e.objs[0].part.removed and e.v.selection == () and shown(e)(225, 75) == (255, 255, 255)
    e.click(225, 75)
    assert e.v.selection == ()
    e.d.undo()
    e.click(225, 75)
    e.d.props.fill._pick("#FF00FF")
    assert e.objs[0].fill == "#FF00FF" and shown(e)(225, 75) == (255, 0, 255)
    assert e.d.props.btn_restore.isVisibleTo(e.d.props)
    e.d.props.btn_restore.click()
    assert e.objs == () and not e.d.props.btn_restore.isVisibleTo(e.d.props)
    e.d.props.fill._pick("#FF00FF")
    e.d.accept()
    src = e.d.ws.source(e.d.item.sid)
    (n,) = e.d.result_pages.values()
    assert pix(src.doc, n, 225, 75) == (255, 0, 255) and src.origin(n) == 0


def test_second_edit_starts_from_the_changed_page(app, win, editor, tmp_path):
    from spinacz.editor.window import EditorDialog
    e = opened(editor, tmp_path, raw(PLAIN))
    e.click(225, 75)
    e.drag((225, 75), (215, 85), (175, 35 + 50))
    e.v.set_tool(SELECT)
    e.v.add(Obj(RECT, 10, 10, 20, 20, fill="#FF00FF"))
    e.d.accept()
    items = [replace(it, page=e.d.result_pages[it.uid]) for it in e.d.items]
    d = EditorDialog(win.ws, win.render, win.theme, tuple(items), 0, win._open_for_edit, win)
    try:
        assert [o.kind for o in d.session.objs(items[0])] == [RECT]
        d.view.set_tool(CONTENT)
        i = d.view.content.hit(175, 85, 2)
        assert i is not None and d.view.content.hit(240, 60, 2) is None
        o = d.view.part(id_of(i))
        d.view.put({o.id: o.moved(0, 50)})
        src = win.ws.source(items[0].sid)
        n = d.session.result()[items[0].uid]
        assert pix(src.doc, n, 175, 135) == (0, 255, 0) and pix(src.doc, n, 20, 20) == (255, 0, 255) and src.origin(n) == 0
    finally:
        d.done(0)
        d.deleteLater()


def test_rubber_band_and_background(editor, tmp_path):
    e = opened(editor, tmp_path, raw(b"0.9 0.9 1 rg 0 0 300 300 re f " + PLAIN))
    e.drag((10, 10), (100, 100), (290, 260))                # zaczęte na tle: ramka
    assert set(e.v.selection) == {id_of(1), id_of(2)} and e.objs == ()
    e.click(10, 10)
    assert e.v.selection == (id_of(0),)
    e.drag((10, 10), (15, 15), (30, 10))                    # zaznaczone tło już się przesuwa
    assert len(e.objs) == 1


def test_group_opens_and_closes(editor, tmp_path):
    from PySide6.QtCore import Qt
    e = opened(editor, tmp_path, with_group())
    e.click(30, 270)
    g = e.v.selected()[0]
    assert g.part.kind == D.GROUP and e.d.props.btn_open.isVisibleTo(e.d.props)
    e.mouse("double", 30, 270)
    e.mouse("release", 30, 270)
    inner = e.v.selected()[0]
    assert e.v.group == g.part.node and inner.part.kind == D.PATH
    e.d.props.fill._pick("#00FFFF")
    assert shown(e)(30, 270) == (0, 255, 255) and shown(e)(70, 230) == (0, 0, 255)
    e.key(Qt.Key_Escape)
    assert e.v.group is None and e.v.selected()[0].id == g.id
    e.mouse("double", 30, 270)
    e.mouse("release", 30, 270)
    e.click(225, 75)                                        # klik poza grupą zamyka ją i zaznacza to, co tam jest
    assert e.v.group is None and e.v.selected()[0].part.kind == D.PATH


def nested():
    """Logo opakowane dwa razy."""
    doc = raw(b"q 1 0 0 1 20 20 cm /Outer Do Q 0 1 0 rg 200 200 50 50 re f")
    logo = add_stream(doc, "<</Type/XObject/Subtype/Form/BBox[0 0 60 60]>>", b"1 0 0 rg 0 0 30 30 re f 0 0 1 rg 40 40 20 20 re f")
    for name in (b"/L0 Do", b"/L1 Do"):
        logo = add_stream(doc, f"<</Type/XObject/Subtype/Form/BBox[0 0 60 60]/Resources<</XObject<<{name[:3].decode()} {logo} 0 R>>>>>>", name)
    put_xobject(doc, "Outer", logo)
    return doc


def test_group_in_a_group_opens_at_once(editor, tmp_path):
    from PySide6.QtCore import Qt
    e = opened(editor, tmp_path, nested())
    e.click(30, 270)
    g = e.v.selected()[0]
    assert g.part.kind == D.GROUP and e.v.can_open(g) and len(e.v.content.ancestors(e.v.content.core(g.part.node))) == 2
    e.mouse("double", 30, 270)
    e.mouse("release", 30, 270)
    assert e.v.group == e.v.content.core(g.part.node) and e.v.selected()[0].part.kind == D.PATH
    e.d.props.fill._pick("#00FFFF")
    assert shown(e)(30, 270) == (0, 255, 255) and shown(e)(70, 230) == (0, 0, 255)
    e.key(Qt.Key_Escape)
    assert e.v.group is None and e.v.selection == (g.id,)


def test_dragged_object_leaves_a_ghost(editor, tmp_path):
    e = opened(editor, tmp_path, raw(PLAIN))
    painted = []
    real = e.v._paint_parts
    e.v._paint_parts = lambda p, objs, ghost=False: (painted.append((round(objs[0].x), ghost)), real(p, objs, ghost))
    e.click(225, 75)
    e.mouse("press", 225, 75)
    e.mouse("move", 215, 85)
    e.mouse("move", 175, 85)
    e.v.viewport().grab()
    assert painted[-2:] == [(200, True), (150, False)]      # tam, gdzie był – przygaszony, i tam, gdzie jest
    e.mouse("release", 175, 85)
    painted.clear()
    e.v.viewport().grab()
    assert painted[-2:] == [(200, True), (150, False)]      # strona jeszcze nie jest narysowana
    e.v._arrived()
    painted.clear()
    e.v.viewport().grab()
    assert painted == []


def test_moved_group_cannot_be_opened(editor, tmp_path):
    e = opened(editor, tmp_path, with_group())
    e.click(30, 270)
    e.drag((30, 270), (40, 260), (130, 170))
    assert shown(e)(130, 170) == (255, 0, 0) and shown(e)(170, 130) == (0, 0, 255)
    e.mouse("double", 130, 170)
    e.mouse("release", 130, 170)
    assert e.v.group is None and not e.d.props.btn_open.isEnabled()


def test_object_leaving_a_shared_clip_becomes_free(editor, tmp_path):
    e = opened(editor, tmp_path, raw(b"q 20 20 100 100 re W n 1 0 0 rg 30 30 20 20 re f 0 0 1 rg 60 60 20 20 re f Q"))
    e.click(40, 260)
    e.drag((40, 260), (50, 250), (200, 100))
    part, free = e.objs
    assert part.part.removed and free.kind == IMAGE and e.v.selection == (free.id,)
    e.d.accept()
    src = e.d.ws.source(e.d.item.sid)
    n = e.d.result_pages[e.d.item.uid]
    assert pix(src.doc, n, 200, 100) == (255, 0, 0) and pix(src.doc, n, 40, 260) == (255, 255, 255)


@pytest.mark.parametrize("front", [True, False])
def test_front_and_back(editor, tmp_path, front):
    e = opened(editor, tmp_path, raw(b"1 0 0 rg 50 50 100 100 re f 0 0 1 rg 100 100 100 100 re f"))
    e.click(60, 240) if front else e.click(190, 110)
    e.d._command("front" if front else "back")
    part, free = sorted(e.objs, key=lambda o: o.kind != PART)
    assert part.part.removed and free.under is not front and e.v.selection == (free.id,)
    e.d.accept()
    src = e.d.ws.source(e.d.item.sid)
    assert pix(src.doc, e.d.result_pages[e.d.item.uid], 125, 175) == (255, 0, 0)


def test_copy_paste_and_duplicate(editor, tmp_path, clip):
    from PySide6.QtCore import Qt
    e = opened(editor, tmp_path, raw(PLAIN))
    e.click(225, 75)
    e.key(Qt.Key_C, Qt.ControlModifier)
    e.key(Qt.Key_V, Qt.ControlModifier)
    (o,) = e.objs
    assert o.kind == IMAGE and o.center == pytest.approx((237, 87)) and e.v.selection == (o.id,)
    e.d.undo()
    e.click(225, 75)
    e.key(Qt.Key_D, Qt.ControlModifier)
    assert len(e.objs) == 1 and e.objs[0].kind == IMAGE
    e.d.undo()
    e.click(225, 75)
    e.key(Qt.Key_X, Qt.ControlModifier)
    assert e.objs[0].part.removed
    e.key(Qt.Key_V, Qt.ControlModifier)
    assert [o.kind for o in e.objs] == [PART, IMAGE]


def test_nodes_are_dragged_added_and_removed(editor, tmp_path):
    from PySide6.QtCore import Qt
    e = opened(editor, tmp_path, raw(PLAIN))
    e.click(225, 75)
    e.mouse("double", 225, 75)
    e.mouse("release", 225, 75)
    assert e.v.mode == NODES and e.d.props.btn_nodes.isChecked()
    e.drag((250, 50), (255, 45), (280, 20))
    (o,) = e.objs
    assert len(o.part.nodes) == 5 and shown(e)(270, 30) == (0, 255, 0) and e.v.mode == NODES
    e.mouse("double", 200, 75)                              # nowy węzeł na lewym boku
    e.mouse("release", 200, 75)
    assert len(e.objs[0].part.nodes) == 6
    e.drag((200, 75), (190, 75), (150, 75))
    assert shown(e)(170, 75) == (0, 255, 0)
    e.key(Qt.Key_Delete)
    assert len(e.objs[0].part.nodes) == 5 and shown(e)(170, 75) == (255, 255, 255)
    e.key(Qt.Key_Escape)
    assert e.v.mode == "" and e.v.selection
    e.key(Qt.Key_Escape)
    assert e.v.selection == () and e.v.tool == CONTENT
    e.key(Qt.Key_Escape)
    assert e.v.tool == SELECT and e.v.content is None


def test_crop_and_replace(editor, tmp_path, monkeypatch):
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QColor, QImage
    e = opened(editor, tmp_path, with_image())
    e.click(100, 200)
    e.d.props.btn_crop.click()
    assert e.v.mode == CROP
    e.drag((50, 200), (60, 200), (100, 200))                # lewa krawędź
    (o,) = e.objs
    assert o.part.crop[0] == pytest.approx(0.5, abs=.02) and shown(e)(75, 200) == (255, 255, 255) and e.v.mode == CROP
    e.drag((100, 200), (90, 200), (20, 200))                # nie dalej niż cały obraz
    assert e.objs == ()
    e.key(Qt.Key_Escape)
    img = QImage(30, 30, QImage.Format_RGB32)
    img.fill(QColor(0, 0, 255))
    monkeypatch.setattr(e.d, "_picked_image", lambda parent: e.d.session.images.add_image(img))
    e.d.props.btn_replace.click()
    assert e.objs[0].part.image and shown(e)(100, 200) == (0, 0, 255)


def test_same_change_on_all_pages(editor, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    said = []
    monkeypatch.setattr(QMessageBox, "information", staticmethod(lambda *a: said.append(a[2])))
    e = opened(editor, tmp_path, with_group(pages=3))
    e.click(30, 270)
    e.drag((30, 270), (35, 270), (130, 270))
    e.d._everywhere(e.v.selected()[0])
    changed = e.d.session._undo[-1].objs
    assert len(changed) == 3 and "2" in said[0]
    e.d.accept()
    src = e.d.ws.source(e.d.item.sid)
    assert len(e.d.result_pages) == 3
    for n in e.d.result_pages.values():
        assert pix(src.doc, n, 130, 270) == (255, 0, 0) and pix(src.doc, n, 30, 270) == (255, 255, 255)


def test_removed_from_all_pages(editor, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    monkeypatch.setattr(QMessageBox, "information", staticmethod(lambda *a: None))
    e = opened(editor, tmp_path, with_group(pages=3))
    e.click(30, 270)
    e.d._remove_everywhere(e.v.selected()[0])
    e.d.accept()
    src = e.d.ws.source(e.d.item.sid)
    assert [pix(src.doc, n, 30, 270) for n in e.d.result_pages.values()] == [(255, 255, 255)] * 3


def test_impossible_change_is_refused(editor, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    said = []
    monkeypatch.setattr(QMessageBox, "information", staticmethod(lambda *a: said.append(a[2])))
    e = opened(editor, tmp_path, raw(PLAIN))
    monkeypatch.setattr(e.d.session, "check", lambda *a: (_ for _ in ()).throw(ValueError("x")))
    e.click(225, 75)
    e.drag((225, 75), (215, 85), (175, 85))
    assert e.objs == () and e.v.objs == ()
    e.app.processEvents()
    assert said


def test_tool_select_knows_only_added_objects(editor, tmp_path):
    e = opened(editor, tmp_path, raw(PLAIN))
    e.v.set_tool(SELECT)
    e.click(225, 75)
    assert e.v.selection == () and e.v.content is None
    e.v.add(Obj(RECT, 210, 60, 30, 30, fill="#FF00FF"))
    e.v.set_tool(CONTENT)
    e.click(225, 75)                                        # dopisany leży na wierzchu
    assert e.v.selected()[0].kind == RECT
    e.click(204, 96)
    assert e.v.selected()[0].kind == PART


def test_page_change_takes_its_own_content(editor, tmp_path):
    e = opened(editor, tmp_path, raw(PLAIN, pages=2))
    first = e.v.content
    e.click(225, 75)
    e.drag((225, 75), (215, 85), (175, 85))
    e.d._navigate(1)
    assert e.v.content is not first and e.v.selection == ()
    e.click(225, 75)
    assert e.v.selected()[0].part.kind == D.PATH and e.objs == ()
    e.d._navigate(-1)
    assert e.v.content is first and e.v.content.hit(175, 85, 2, None, e.v.objs) == 1


def test_old_picture_stays_until_the_new_one_comes(app, editor, tmp_path):
    e = opened(editor, tmp_path, raw(PLAIN))
    end = time.monotonic() + 20
    while e.v._base_scale == 0 and time.monotonic() < end:
        app.processEvents()
        time.sleep(0.01)
    e.click(225, 75)
    e.drag((225, 75), (215, 85), (175, 85))
    assert id_of(1) in e.v._waiting and not e.v.base.pixmap().isNull()
    page = e.v.entry.page
    while e.v._waiting and time.monotonic() < end:
        app.processEvents()
        assert not e.v.base.pixmap().isNull()
        time.sleep(0.005)
    assert e.v._waiting == {} and e.v.entry.page != page
    img = e.v.base.pixmap().toImage()
    k = img.width() / 300
    assert img.pixelColor(round(175 * k), round(85 * k)).getRgb()[:3] == (0, 255, 0)


def test_large_page_is_read_and_searched_quickly():
    body = b" ".join(b"%d %d 2 2 re f" % (i % 290, i // 290 * 3 % 290) for i in range(20000))
    doc = raw(body)
    start = time.monotonic()
    c = content(doc)
    c.hit(5, 5, 2)
    first = time.monotonic() - start
    start = time.monotonic()
    for k in range(10):
        c.hit(100 + k, 200, 2)
    assert first < 4 and time.monotonic() - start < 2


@pytest.mark.skipif(not os.path.exists(os.path.join(os.path.dirname(__file__), "samples", "prezentacja.pdf")), reason="brak próbek")
def test_every_object_of_the_samples_can_be_moved_and_removed():
    from spinacz.edit.patch import PatchSet
    folder = os.path.join(os.path.dirname(__file__), "samples")
    for name in ("prezentacja.pdf", "faktura_2026_10.pdf", "raport_kwartalny.pdf"):
        doc = fitz.open(os.path.join(folder, name))
        c = content(doc)
        for i in c.tops():
            o = c.obj(i)
            ps = PatchSet(c.dom)
            c.patch(ps, replace(o, x=o.x + 5, w=o.w * 1.1, angle=10.0), None)
            assert ps.delta().edits
