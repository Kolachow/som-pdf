"""Edycja grafiki strony: wygląd, przycinanie, zamiana obrazu, węzły, wycinanie pojedynczych obiektów."""
import pickle

import pymupdf as fitz
import pytest

from spinacz import pdfcore
from spinacz.edit import colors
from spinacz.edit import dom as D
from spinacz.edit import overlay as ov
from spinacz.edit.delta import apply_delta
from spinacz.edit.interp import interpret
from spinacz.edit.isolate import Scratch
from spinacz.edit.patch import CannotEdit, PatchSet, parse_path

from test_edit import add_stream, form_doc, image_xref, pixels, put_xobject, raw, saved

SQUARE = b"0 0 1 rg 1 0 0 RG 2 w 50 50 100 100 re B 0 1 0 rg 200 200 50 50 re f"


def pix(doc, pno, x, y):
    """Kolor punktu (układ ekranu)."""
    return doc[pno].get_pixmap(dpi=144).pixel(round(x * 2), round(y * 2))


def edited(doc, pno, change):
    dom = interpret(doc, pno)
    ps = PatchSet(dom)
    change(ps, dom)
    return apply_delta(doc, pno, ps.delta())


def node(doc, kind, k=0, pno=0):
    return [n for n in interpret(doc, pno).nodes if n.kind == kind][k]


def test_line_width_colours_and_what_follows():
    doc = raw(SQUARE)
    before = pixels(doc, 0, fitz.Rect(190, 40, 260, 110))
    n = edited(doc, 0, lambda ps, dom: (ps.width(dom.nodes[0], 20.0), ps.recolor(dom.nodes[0], D.NativeColor(b"1 1 0 rg")),
                                        ps.recolor(dom.nodes[0], D.NativeColor(b"0 0 0 RG"), True)))
    assert pix(doc, n, 100, 200) == (255, 255, 0)
    assert pix(doc, n, 45, 200) == (0, 0, 0) and pix(doc, n, 39, 200) == (255, 255, 255)
    assert pixels(doc, n, fitz.Rect(190, 40, 260, 110)) == before
    got = interpret(doc, n).nodes
    assert got[0].width == 20 and got[1].width == 2 and got[1].fill.code == b"0 1 0 rg"


@pytest.mark.parametrize("fill, stroke, inside, edge", [
    (b"", None, (255, 255, 255), (255, 0, 0)), (None, b"", (0, 0, 255), (0, 0, 255)), (b"", b"", (255, 255, 255), (255, 255, 255))])
def test_fill_and_line_can_be_removed(fill, stroke, inside, edge):
    doc = raw(b"0 0 1 rg 1 0 0 RG 10 w 50 50 100 100 re B")

    def change(ps, dom):
        if fill is not None:
            ps.recolor(dom.nodes[0], D.NativeColor(fill))
        if stroke is not None:
            ps.recolor(dom.nodes[0], D.NativeColor(stroke), True)
    n = edited(doc, 0, change)
    assert pix(doc, n, 100, 200) == inside and pix(doc, n, 52, 200) == edge


def test_line_gets_a_fill_and_a_filled_shape_gets_a_line():
    doc = raw(b"1 0 0 RG 4 w 50 50 m 150 50 l 100 150 l s 0 0 1 rg 200 50 50 50 re f*")
    n = edited(doc, 0, lambda ps, dom: (ps.recolor(dom.nodes[0], D.NativeColor(b"0 1 0 rg")),
                                        ps.recolor(dom.nodes[1], D.NativeColor(b"0 0 0 RG"), True)))
    nodes = interpret(doc, n).nodes
    assert [x.paint for x in nodes] == ["b", "B*"]
    assert pix(doc, n, 100, 220) == (0, 255, 0)


def test_opacity():
    doc = raw(SQUARE)
    n = edited(doc, 0, lambda ps, dom: ps.alpha(dom.nodes[0], 0.5))
    assert pix(doc, n, 100, 200)[0] == pytest.approx(127, abs=2) and pix(doc, n, 100, 200)[2] == 255
    nodes = interpret(doc, n).nodes
    assert nodes[0].alpha == 0.5 and nodes[1].alpha == 1.0


def test_native_opacity_of_a_fill_and_of_a_line():
    doc = raw(b"/G gs 10 10 20 20 re f 10 50 m 60 50 l S", "/ExtGState<</G<</ca .25/CA .75>>>>")
    assert [round(n.alpha, 2) for n in interpret(doc, 0).nodes] == [0.25, 0.75]


def test_clipping_path_with_a_new_look_still_clips():
    doc = raw(b"0 0 1 rg 50 50 100 100 re W f 1 0 0 rg 0 100 300 10 re f")
    n = edited(doc, 0, lambda ps, dom: (ps.recolor(dom.nodes[0], D.NativeColor(b"0 1 0 rg")), ps.alpha(dom.nodes[0], 0.99)))
    assert pix(doc, n, 20, 195) == (255, 255, 255) and pix(doc, n, 100, 195) == (255, 0, 0)
    assert pix(doc, n, 100, 230)[1] > 250


def test_picture_is_cropped():
    doc = raw(b"q 200 0 0 200 50 50 cm /Im Do Q 0 0 0 rg 0 0 20 20 re f")
    put_xobject(doc, "Im", image_xref(doc))
    n = edited(doc, 0, lambda ps, dom: ps.crop(node(doc, D.IMAGE), [(50, 50), (150, 50), (150, 250), (50, 250)]))
    assert pix(doc, n, 100, 150) == (200, 30, 30) and pix(doc, n, 200, 150) == (255, 255, 255)
    # przycięcie idzie za przesunięciem
    n = edited(doc, 0, lambda ps, dom: (ps.crop(node(doc, D.IMAGE), [(50, 50), (150, 50), (150, 250), (50, 250)]),
                                        ps.transform(node(doc, D.IMAGE), (1, 0, 0, 1, 40, 0))))
    assert pix(doc, n, 60, 150) == (255, 255, 255) and pix(doc, n, 180, 150) == (200, 30, 30)
    assert pix(doc, n, 195, 150) == (255, 255, 255)


def blue():
    tmp = fitz.open()
    page = tmp.new_page(width=100, height=50)
    page.draw_rect(page.rect, color=None, fill=(0, 0, 1))
    other = fitz.open()
    q = other.new_page(width=100, height=50)
    q.show_pdf_page(q.rect, tmp, 0)
    return ov.export(other, q.xref, q.get_xobjects()[0][1])


def test_picture_is_replaced_and_the_old_one_is_not_in_the_file():
    doc = raw(b"q 200 0 0 200 50 50 cm /Im Do Q 1 0 0 rg 60 60 20 20 re f")
    put_xobject(doc, "Im", image_xref(doc, (1, 2, 3)))
    n = edited(doc, 0, lambda ps, dom: ps.replace_image(node(doc, D.IMAGE), blue(), (2, 0, 0, 4, 50, 50)))
    assert pix(doc, n, 150, 150) == (0, 0, 255) and pix(doc, n, 70, 230) == (255, 0, 0)
    assert bytes((1, 2, 3)) * 8 not in saved(doc, n)


def test_replaced_picture_moves_with_its_own_clip():
    doc = raw(b"q 50 50 100 200 re W n 200 0 0 200 50 50 cm /Im Do Q")
    put_xobject(doc, "Im", image_xref(doc))
    n = edited(doc, 0, lambda ps, dom: (ps.replace_image(node(doc, D.IMAGE), blue(), (2, 0, 0, 4, 50, 50)),
                                        ps.transform(node(doc, D.IMAGE), (1, 0, 0, 1, 100, 0))))
    assert pix(doc, n, 120, 150) == (255, 255, 255) and pix(doc, n, 200, 150) == (0, 0, 255)
    assert pix(doc, n, 260, 150) == (255, 255, 255)


def test_path_gets_new_nodes():
    doc = raw(SQUARE)
    shape = list(parse_path(b"50 50 100 100 re"))
    assert [op for op, _ in shape] == ["m", "l", "l", "l", "h"]
    shape[2] = ("l", (250, 150))
    n = edited(doc, 0, lambda ps, dom: ps.reshape(dom.nodes[0], shape))
    assert pix(doc, n, 160, 160) == (0, 0, 255) and pix(doc, 0, 160, 160) == (255, 255, 255)
    again = interpret(doc, n)
    n0 = again.nodes[0]
    assert parse_path(again.streams[()][n0.anchor.start:n0.anchor.end]) == tuple(shape)


def test_path_operators_become_curves():
    got = parse_path(b"0 0 m 1 1 2 2 v 3 3 4 4 y 1 2 3 4 5 6 c h S")
    assert got == (("m", (0, 0)), ("c", (0, 0, 1, 1, 2, 2)), ("c", (3, 3, 4, 4, 4, 4)), ("c", (1, 2, 3, 4, 5, 6)), ("h", ()))


def test_only_a_path_can_get_nodes():
    doc = raw(b"q 10 0 0 10 0 0 cm /Im Do Q")
    put_xobject(doc, "Im", image_xref(doc))
    dom = interpret(doc, 0)
    with pytest.raises(CannotEdit):
        PatchSet(dom).reshape(dom.nodes[0], [("m", (0, 0))])


def test_object_inside_a_form_gets_a_new_look_only_there():
    doc = form_doc(1)[0]
    dom = interpret(doc, 0)
    inner = next(n for n in dom.nodes if n.kind == D.PATH and n.anchor.path)
    n = edited(doc, 0, lambda ps, d: ps.alpha(d.nodes[inner.id], 0.3))
    got = interpret(doc, n)
    assert got.nodes[inner.id].alpha == pytest.approx(0.3)
    assert all(x.alpha == 1.0 for x in got.nodes if x.id != inner.id)


# ---- kolory ---------------------------------------------------------------------------------------

@pytest.mark.parametrize("code, expected", [
    (b"0.5 g", "#808080"), (b"1 0 0 RG", "#FF0000"), (b"0 0 0 0 k", "#FFFFFF"), (b"/DeviceRGB cs 0 0 1 sc", "#0000FF"),
    (b"/Pattern cs /P1 scn", None), (b"", None), (b"/Nope cs 1 scn", None), (b"/Sep cs 1 scn", "#00FF00")])
def test_native_colour_on_screen(code, expected):
    doc = raw(b"0 0 1 1 re f",
              "/ColorSpace<</Sep[/Separation/Spot/DeviceRGB<</FunctionType 2/Domain[0 1]/C0[1 1 1]/C1[0 1 0]/N 1>>]>>")
    n = interpret(doc, 0).nodes[0]
    assert colors.rgb(D.NativeColor(code), n.res) == expected


@pytest.mark.parametrize("like, stroke, color, expected", [
    (b"0 g", False, "#808080", b"0.502 g"), (b"0 g", False, "#FF0000", b"1 0 0 rg"), (b"0 0 0 1 K", True, "#000000", b"0 0 0 1 K"),
    (b"0 0 0 1 k", False, "#FF0000", b"0 1 1 0 k"), (b"/X cs 1 scn", True, "#0000FF", b"0 0 1 RG")])
def test_new_colour_stays_in_the_space_of_the_old_one(like, stroke, color, expected):
    assert colors.native(color, D.NativeColor(like), stroke).code == expected


# ---- wersje strony i proces rysujący ---------------------------------------------------------------

def test_version_with_changed_content_and_objects_on_top(tmp_path):
    path = tmp_path / "a.pdf"
    raw(SQUARE).save(path)
    src = pdfcore.open_source(str(path), 0)
    try:
        dom = interpret(src.doc, 0)
        ps = PatchSet(dom)
        ps.delete(dom.nodes[0])
        delta = ps.delta()
        v1 = pdfcore.add_version(src, ov.Version(0, None, delta))
        assert v1 == 1 and pdfcore.add_version(src, ov.Version(0, None, delta)) == 1
        piece = ov.Piece("{}", b"q 1 0 1 rg 0 0 10 10 re f Q")
        v2 = pdfcore.add_version(src, ov.Version(v1, ov.Overlay((), (piece,))))
        assert pix(src.doc, v2, 100, 200) == (255, 255, 255) and pix(src.doc, v2, 5, 295) == (255, 0, 255)
        assert src.origin(v2) == 0
        # proces rysujący dostaje te same wersje
        other = fitz.open(path)
        for pno, v in enumerate(src.versions, 1):
            ov.add_version(other, pno, pickle.loads(pickle.dumps(v)))
        assert pixels(other, v2) == pixels(src.doc, v2)
    finally:
        src.close()


def test_failed_delta_leaves_a_plain_copy():
    doc = raw(SQUARE)
    dom = interpret(doc, 0)
    ps = PatchSet(dom)
    ps.delete(dom.nodes[0])
    other = raw(b"0 0 1 1 re f")
    with pytest.raises(ValueError):
        ov.add_version(other, 1, ov.Version(0, None, ps.delta()))
    assert other.page_count == 2 and pixels(other, 1) == pixels(other, 0)


# ---- wycinanie -------------------------------------------------------------------------------------

def put(form, at=(0, 0), size=(300, 300)):
    out = fitz.open()
    out.new_page(width=size[0], height=size[1])
    body = f"q 1 0 0 1 {at[0]} {at[1]} cm /{form.name} Do Q".encode()
    return out, ov.apply(out, 0, ov.Overlay((), (ov.Piece("", body, (form.name,)),), (form,)))


def test_one_object_without_the_rest():
    doc = raw(b"BT /helv 20 Tf 50 100 Td (Tekst) Tj ET " + SQUARE)
    dom = interpret(doc, 0)
    path = next(n for n in dom.nodes if n.kind == D.PATH)
    s = Scratch(doc, 0, dom)
    n = s.only(PatchSet(dom), [path.id])
    assert [x.kind for x in interpret(s.doc, n).nodes] == [D.PATH]
    pm = s.picture(n, (40, 140, 160, 260), 1.0)
    assert (pm.width, pm.height) == (120, 120) and pm.pixel(60, 60) == (0, 0, 255, 255) and pm.pixel(2, 2)[3] == 0
    out, k = put(s.form(n, (40, 140, 160, 260)), (100, 30))
    assert pix(out, k, 160, 210) == (0, 0, 255) and pix(out, k, 250, 100) == (255, 255, 255)
    assert doc.page_count == 1 and pix(doc, 0, 225, 75) == (0, 255, 0)
    s.close()


@pytest.mark.parametrize("rotation", [0, 90, 180, 270])
def test_isolated_form_is_upright_like_on_screen(rotation):
    doc = raw(b"0 0 1 rg 50 50 100 60 re f 1 0 0 rg 50 50 20 20 re f")
    doc[0].set_rotation(rotation)
    dom = interpret(doc, 0)
    s = Scratch(doc, 0, dom)
    n = s.only(PatchSet(dom), [0, 1])
    rect = (fitz.Rect(50, 50, 150, 110) * ~fitz.Matrix(s.matrix)).normalize()
    out, k = put(s.form(n, tuple(rect)), size=(rect.width, rect.height))
    want = doc[0].get_pixmap(dpi=144, clip=rect)
    got = out[k].get_pixmap(dpi=144)
    assert (want.width, want.height) == (got.width, got.height)
    for x, y in ((6, 6), (want.width - 6, 6), (6, want.height - 6), (want.width - 6, want.height - 6)):
        assert want.pixel(x, y) == got.pixel(x, y)
    s.close()


def test_isolated_group_keeps_its_content_and_the_other_groups_vanish():
    doc = form_doc(1)[0]
    dom = interpret(doc, 0)
    groups = [n for n in dom.nodes if n.kind == D.GROUP and not n.anchor.path]
    s = Scratch(doc, 0, dom)
    n = s.only(PatchSet(dom), [groups[0].id])
    assert len(interpret(s.doc, n).nodes) == 1 + len(groups[0].children)
    s.close()


def test_isolated_child_of_a_form():
    doc = form_doc(1)[0]
    dom = interpret(doc, 0)
    child = next(n for n in dom.nodes if n.kind == D.PATH and n.anchor.path)
    s = Scratch(doc, 0, dom)
    n = s.only(PatchSet(dom), [child.id])
    assert [x.kind for x in interpret(s.doc, n).nodes if x.kind != D.GROUP] == [D.PATH]
    s.close()


def test_isolated_object_keeps_the_clip_and_the_state_before_it():
    doc = raw(b"50 50 50 50 re W n 1 0 0 rg 0 0 300 300 re f 0 1 0 rg 0 0 300 300 re f")
    dom = interpret(doc, 0)
    s = Scratch(doc, 0, dom)
    pm = s.picture(s.only(PatchSet(dom), [0]), (0, 0, 300, 300), 1.0)
    assert pm.pixel(75, 225) == (255, 0, 0, 255) and pm.pixel(10, 10)[3] == 0
    s.close()


def test_isolated_object_with_its_changes():
    doc = raw(SQUARE)
    dom = interpret(doc, 0)
    ps = PatchSet(dom)
    ps.recolor(dom.nodes[0], D.NativeColor(b"1 1 0 rg"))
    s = Scratch(doc, 0, dom)
    n = s.only(ps, [0])
    assert s.picture(n, (0, 0, 300, 300), 1.0).pixel(100, 200) == (255, 255, 0, 255)
    s.drop(n)
    assert s.doc.page_count == 1
    s.close()


def test_isolated_form_brings_fonts_and_pictures_along():
    doc = raw(b"/Fm Do 0 0 0 rg 200 200 9 9 re f")
    img = image_xref(doc, (10, 200, 10))
    font = doc.get_page_fonts(0)[0][0]
    put_xobject(doc, "Fm", add_stream(
        doc, f"<</Type/XObject/Subtype/Form/BBox[0 0 100 100]/Resources<</XObject<</I {img} 0 R>>/Font<</F {font} 0 R>>>>>>",
        b"q 50 0 0 50 0 0 cm /I Do Q BT /F 30 Tf 0 60 Td (AB) Tj ET"))
    dom = interpret(doc, 0)
    s = Scratch(doc, 0, dom)
    form = s.form(s.only(PatchSet(dom), [0]), (0, 200, 100, 300))
    s.close()
    out, k = put(form, size=(100, 100))
    assert "AB" in out[k].get_text() and pix(out, k, 20, 80) == (10, 200, 10)
