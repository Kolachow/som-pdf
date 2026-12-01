"""Prototyp edycji: lekser, model strony, łatki i delty."""
import multiprocessing
import pickle
import random
import zlib

import pymupdf as fitz
import pytest

from spinacz.edit import dom as D
from spinacz.edit import lexer
from spinacz.edit.delta import WrongPage, apply_delta
from spinacz.edit.interp import interpret
from spinacz.edit.patch import CannotEdit, PatchSet

CMYK = D.NativeColor(b"0 1 1 0 k")


def add_stream(doc, obj: str, data: bytes) -> int:
    xref = doc.get_new_xref()
    doc.update_object(xref, obj)
    doc.update_stream(xref, data, new=True)
    return xref


def raw(content: bytes, resources: str = "", pages: int = 1) -> fitz.Document:
    """Dokument 300 × 300 z podaną treścią; czcionka /helv, zasoby wspólne dla wszystkich stron."""
    doc = fitz.open()
    for _ in range(pages):
        page = doc.new_page(width=300, height=300)
    page.insert_font(fontname="helv", fontfile=None)
    font = doc.get_page_fonts(pages - 1)[0][0]
    res = doc.get_new_xref()
    doc.update_object(res, f"<</Font<</helv {font} 0 R>>{resources}>>")
    for i in range(pages):
        xref = doc.page_xref(i)
        doc.xref_set_key(xref, "Contents", f"{add_stream(doc, '<<>>', content)} 0 R")
        doc.xref_set_key(xref, "Resources", f"{res} 0 R")
    return doc


def image_xref(doc, rgb=(200, 30, 30), w=8, h=8) -> int:
    xref = doc.get_new_xref()
    doc.update_object(xref, f"<</Type/XObject/Subtype/Image/Width {w}/Height {h}/BitsPerComponent 8/ColorSpace/DeviceRGB>>")
    doc.update_stream(xref, bytes(rgb) * (w * h), new=True)
    return xref


def put_xobject(doc, name, xref):
    res = int(doc.xref_get_key(doc.page_xref(0), "Resources")[1].split()[0])
    doc.xref_set_key(res, f"XObject/{name}", f"{xref} 0 R")


def trace(doc, pno=0):
    return [(chr(c[0]), round(c[2][0], 3), round(c[2][1], 3)) for s in doc[pno].get_texttrace() for c in s["chars"]]


def pixels(doc, pno, rect=None):
    return doc[pno].get_pixmap(dpi=144, clip=rect).samples


def edited(doc, pno, *changes):
    """Nowa strona po zmianach [(nazwa metody, numer obiektu, argumenty…)]."""
    base = interpret(doc, pno)
    ps = PatchSet(base)
    for name, i, *args in changes:
        getattr(ps, name)(base.nodes[i], *args)
    return apply_delta(doc, pno, ps.delta())


def kinds(doc, pno=0):
    return [n.kind for n in interpret(doc, pno).nodes]


# ---- lekser -----------------------------------------------------------------------------------

def test_operators_know_their_bytes():
    buf = b"q 1 0 0 1 10 20 cm % uwaga ) Q\n/F1 12 Tf [(a\\)b) -20 <4142>] TJ (x(y)z) Tj\nBI /W 2 /H 1 /BPC 8 /CS /G ID \x51 EI Q"
    ops = list(lexer.operators(buf))
    assert [o.name for o in ops] == ["q", "cm", "Tf", "TJ", "Tj", "BI", "Q"]
    assert ops[1].args == [1, 0, 0, 1, 10, 20] and buf[ops[1].start:ops[1].end] == b"1 0 0 1 10 20 cm"
    assert ops[3].args == [[b"a)b", -20, b"AB"]] and ops[4].args == [b"x(y)z"]
    img = ops[5].args[-1]
    assert img.info["W"] == 2 and buf[ops[6].start:] == b"Q"


def test_literal_round_trip():
    data = bytes(range(256)) + b"()\\\r\n"
    assert next(lexer.operators(lexer.literal(data) + b" Tj")).args == [data]


def test_damaged_content_never_hangs():
    rnd = random.Random(7)
    base = (b"q BT /F1 12 Tf (abc\\051) Tj [<41> -5 (x)] TJ ET /P <</MCID 0>> BDC 1 0 0 rg 0 0 5 5 re W n EMC "
            b"BI /W 2 /H 2 /BPC 8 /CS /RGB ID 123456789012 EI Q ") * 3
    for _ in range(400):
        b = bytearray(base)
        for _ in range(rnd.randint(1, 12)):
            i = rnd.randrange(len(b))
            b[i:i + rnd.randint(0, 4)] = bytes(rnd.randrange(256) for _ in range(rnd.randint(0, 4)))
        last = 0
        for op in lexer.operators(bytes(b)):
            assert last <= op.start < op.end <= len(b)
            last = op.end


def test_damaged_page_is_still_read():
    rnd = random.Random(3)
    base = b"q 2 0 0 2 10 10 cm BT /helv 12 Tf 10 50 Td (abc) Tj (def) ' ET 10 10 m 20 20 30 5 40 10 c W n 0 0 5 5 re f Q"
    for _ in range(60):
        b = bytearray(base)
        for _ in range(rnd.randint(1, 6)):
            b[rnd.randrange(len(b))] = rnd.randrange(256)
        doc = raw(bytes(b))
        interpret(doc, 0, glyphs=True)
        doc.close()


# ---- model strony -----------------------------------------------------------------------------

def test_text_positions_match_mupdf():
    doc = raw(b"q 0.8 0.2 -0.2 0.8 30 20 cm BT /helv 14 Tf 120 Tz 2 Tc 3 Tw 16 TL 4 Ts 10 100 Td (Ala ma) Tj [(ko) -300 (ta)] TJ "
              b"(nowy wiersz) ' 1 0.5 (inny) \" T* (koniec) Tj ET Q")
    got = [(round(x, 2), round(300 - y, 2)) for n in interpret(doc, 0, glyphs=True).nodes for x, y, _ in n.glyphs]
    want = [(round(x, 2), round(y, 2)) for _, x, y in trace(doc)]
    assert len(got) == len(want) and all(abs(a[0] - b[0]) < 0.02 and abs(a[1] - b[1]) < 0.02 for a, b in zip(got, want))


def test_objects_colours_layers_and_marks():
    doc = raw(b"/OC /L1 BDC 0 1 1 0 k 10 10 20 20 re f EMC /P <</MCID 5>> BDC BT /helv 10 Tf 10 100 Td (tekst) Tj ET EMC "
              b"1 0 0 RG 5 5 m 50 60 l S /GS gs")
    path, text, line = interpret(doc, 0).nodes
    assert (path.kind, path.fill.code, path.fill.space) == (D.PATH, b"0 1 1 0 k", "DeviceCMYK")
    assert path.bbox == D.Box(10, 10, 30, 30)
    assert (text.kind, text.string, text.mcid) == (D.TEXT, "tekst", 5) and text.fill.code == b"0 1 1 0 k"
    assert (line.kind, line.paint, line.stroke.code) == (D.PATH, "S", b"1 0 0 RG")


def test_hit_returns_the_top_object():
    doc = raw(b"0 0 100 100 re f 50 50 100 100 re f")
    d = interpret(doc, 0)
    assert d.hit(75, 75).id == 1 and d.hit(20, 20).id == 0 and d.hit(250, 250) is None


# ---- łatki ------------------------------------------------------------------------------------

LINES = (b"0 0.2 0.9 rg BT /helv 14 Tf 18 TL 20 200 Td (Pierwszy ) Tj (drugi ) Tj [(trz) -80 (eci )] TJ (czwarty) Tj "
         b"(nowy wiersz) ' 2 1 (z odstepem) \" ( dalej) Tj T* (ostatni) Tj ET")


@pytest.mark.parametrize("i", range(8))
def test_deleted_text_moves_nothing_else(i):
    doc = raw(LINES)
    base = interpret(doc, 0, glyphs=True)
    before = trace(doc)
    new = edited(doc, 0, ("delete", i))
    skip = sum(len(n.glyphs) for n in base.nodes[:i])
    assert trace(doc, new) == before[:skip] + before[skip + len(base.nodes[i].glyphs):]
    assert trace(doc, 0) == before                             # oryginał nietknięty


@pytest.mark.parametrize("i", range(8))
def test_moved_text_lands_exactly_and_the_rest_stays(i):
    doc = raw(b"q 1.2 0 0.1 1.2 3 4 cm " + LINES + b" Q")
    base = interpret(doc, 0, glyphs=True)
    before = trace(doc)
    new = edited(doc, 0, ("transform", i, (1, 0, 0, 1, 12.5, -30)))
    skip = sum(len(n.glyphs) for n in base.nodes[:i])
    k = len(base.nodes[i].glyphs)
    after = trace(doc, new)
    moved = [(c, round(x + 12.5, 3), round(y + 30, 3)) for c, x, y in before[skip:skip + k]]
    assert all(a[0] == b[0] and abs(a[1] - b[1]) < 0.01 and abs(a[2] - b[2]) < 0.01
               for a, b in zip(after, before[:skip] + moved + before[skip + k:], strict=True))


def test_pixels_outside_the_object_do_not_change():
    doc = raw(LINES)
    n = interpret(doc, 0).nodes[2]
    new = edited(doc, 0, ("delete", 2))
    box = fitz.Rect(n.bbox.x0, 300 - n.bbox.y1, n.bbox.x1, 300 - n.bbox.y0)
    assert pixels(doc, 0, box) != pixels(doc, new, box)
    for rect in (fitz.Rect(0, 0, 300, box.y0 - 1), fitz.Rect(0, box.y1 + 1, 300, 300), fitz.Rect(0, 0, box.x0 - 1, 300),
                 fitz.Rect(box.x1 + 1, 0, 300, 300)):
        assert pixels(doc, 0, rect) == pixels(doc, new, rect)


def test_recolour_keeps_the_native_space_and_restores_the_old_one():
    doc = raw(b"0.1 0.2 0.3 rg BT /helv 12 Tf 20 100 Td (a) Tj (b) Tj ET 10 10 5 5 re f")
    new = edited(doc, 0, ("recolor", 0, CMYK))
    a, b, p = interpret(doc, new).nodes
    assert a.fill == CMYK and b.fill.code == p.fill.code == b"0.1 0.2 0.3 rg"


def test_colour_of_a_form_drawn_in_a_page_pattern_space_is_refused():
    doc = raw(b"/Pattern cs /P1 scn /F Do")
    put_xobject(doc, "F", add_stream(doc, "<</Type/XObject/Subtype/Form/BBox[0 0 50 50]>>", b"0 0 20 20 re f"))
    base = interpret(doc, 0)
    ps = PatchSet(base)
    ps.recolor(next(n for n in base.nodes if n.kind == D.PATH), CMYK)
    with pytest.raises(CannotEdit):
        ps.delta()


def test_path_moves_and_the_following_content_stays():
    doc = raw(b"2 0 0 2 0 0 cm 10 10 20 20 re f 40 40 10 10 re S")
    new = edited(doc, 0, ("transform", 0, (1, 0, 0, 1, 50, 60)))
    a, b = interpret(doc, new).nodes
    assert a.bbox == pytest.approx((70, 80, 110, 120)) and b.bbox == interpret(doc, 0).nodes[1].bbox


def test_deleted_clipping_path_still_clips():
    doc = raw(b"10 10 50 50 re W f 0 0 300 300 re 1 0 0 rg f")
    new = edited(doc, 0, ("delete", 0))
    pm = doc[new].get_pixmap()
    assert pm.pixel(30, 300 - 30) == (255, 0, 0) and pm.pixel(150, 150) == (255, 255, 255)


def test_object_with_its_own_clip_moves_together_with_it():
    doc = raw(b"q 10 10 30 30 re W n 0 0 100 100 re 1 0 0 rg f Q 200 200 10 10 re f")
    base = interpret(doc, 0)
    node = next(n for n in base.nodes if n.kind == D.PATH and n.paint == "f" and n.scope)
    new = edited(doc, 0, ("transform", node.id, (1, 0, 0, 1, 100, 0)))
    pm = doc[new].get_pixmap()
    assert pm.pixel(125, 300 - 25) == (255, 0, 0) and pm.pixel(25, 300 - 25) == (255, 255, 255)
    assert pm.pixel(205, 300 - 205) == (0, 0, 0)


def test_image_moves_scales_and_disappears_from_the_file():
    doc = raw(b"q 50 0 0 50 20 20 cm /Im Do Q 0 0 5 5 re f")
    img = image_xref(doc, (201, 17, 99))
    put_xobject(doc, "Im", img)
    moved = edited(doc, 0, ("transform", 0, (2, 0, 0, 2, 100, 100)))
    assert interpret(doc, moved).nodes[0].bbox == pytest.approx((140, 140, 240, 240))
    gone = edited(doc, 0, ("delete", 0))
    assert kinds(doc, gone) == [D.PATH]
    out = saved(doc, gone)
    assert bytes((201, 17, 99)) * 8 not in out and bytes((201, 17, 99)) * 8 in saved(doc, 0)


def saved(doc, pno) -> bytes:
    """Wszystko, co trafi do pliku z tą jedną stroną (strumienie rozpakowane)."""
    out = fitz.open()
    out.insert_pdf(doc, from_page=pno, to_page=pno)
    data = out.tobytes(garbage=4, expand=255, deflate=False)
    out.close()
    return data


def test_deleted_text_is_not_in_the_saved_file():
    doc = raw(b"BT /helv 12 Tf 20 100 Td (tajne slowo) Tj ( jawne) Tj ET")
    new = edited(doc, 0, ("delete", 0))
    out = saved(doc, new)
    assert b"tajne" not in out and b"jawne" in out and b"tajne" in saved(doc, 0)


def test_unchanged_bytes_survive():
    content = b"% komentarz autora\n/Cs9 cs 0.123450 scn  10 10 5 5 re f*\n" + LINES + b"\n/Span <</ActualText (x)>> BDC EMC\n"
    doc = raw(content)
    n = interpret(doc, 0).nodes[3]
    new = edited(doc, 0, ("delete", 3))
    got = doc[new].read_contents()
    assert got.startswith(content[:n.anchor.start]) and got.rstrip().endswith(content[n.anchor.end:].rstrip())


def test_many_changes_at_once():
    doc = raw(LINES + b" 10 10 5 5 re f 30 10 5 5 re f")
    new = edited(doc, 0, ("delete", 0), ("transform", 1, (1, 0, 0, 1, 0, 50)), ("recolor", 2, CMYK), ("delete", 8),
                 ("transform", 9, (1, 0, 0, 1, 5, 0)), ("transform", 9, (1, 0, 0, 1, 5, 0)), ("recolor", 9, CMYK))
    nodes = [n for n in interpret(doc, new).nodes if n.string or n.kind != D.TEXT]
    assert [n.string for n in nodes[:3]] == ["drugi ", "trzeci ", "czwarty"]
    assert nodes[1].fill == CMYK and nodes[2].fill.code == b"0 0.2 0.9 rg"
    assert nodes[-1].bbox == pytest.approx((40, 10, 45, 15)) and nodes[-1].fill == CMYK


def test_text_of_size_zero():
    doc = raw(b"BT /helv 0 Tf 20 100 Td (a) Tj ET")
    base = interpret(doc, 0)
    ps = PatchSet(base)
    for n in base.nodes:
        ps.transform(n, (1, 0, 0, 1, 1, 1))
        with pytest.raises(CannotEdit):
            ps.delta()


# ---- formularze -------------------------------------------------------------------------------

def form_doc(pages=2):
    doc = raw(b"q 1 0 0 1 20 30 cm /Logo Do Q 1 0 0 1 0 100 cm /Logo Do", pages=pages)
    inner = add_stream(doc, "<</Type/XObject/Subtype/Form/BBox[0 0 100 100]>>", b"0 1 0 rg 0 0 10 10 re f 20 20 10 10 re f")
    logo = add_stream(doc, f"<</Type/XObject/Subtype/Form/BBox[0 0 100 100]/Resources<</XObject<</In {inner} 0 R>>>>>>",
                      b"1 0 0 rg 50 50 10 10 re f /In Do")
    put_xobject(doc, "Logo", logo)
    return doc, logo, inner


def test_form_is_copied_before_the_change():
    doc, logo, inner = form_doc()
    before = [pixels(doc, i) for i in range(2)]
    streams = doc.xref_stream(logo), doc.xref_stream(inner)
    node = next(n for n in interpret(doc, 0).nodes if n.kind == D.PATH and len(n.anchor.path) == 2)
    new = edited(doc, 0, ("delete", node.id))
    assert [pixels(doc, i) for i in range(2)] == before and (doc.xref_stream(logo), doc.xref_stream(inner)) == streams
    assert pixels(doc, new) != before[0]
    assert kinds(doc, new).count(D.PATH) == kinds(doc, 0).count(D.PATH) - 1      # drugie logo na tej stronie zostaje całe
    again = next(n for n in interpret(doc, new).nodes if n.kind == D.PATH and len(n.anchor.path) == 2)
    newer = edited(doc, new, ("recolor", again.id, CMYK))                        # zmiana już zmienionej strony
    assert interpret(doc, newer).nodes[again.id].fill == CMYK
    assert b"SoMf" in doc[newer].read_contents()


def test_whole_form_moves_and_is_deleted():
    doc, *_ = form_doc()
    group = next(n for n in interpret(doc, 0).nodes if n.kind == D.GROUP)
    new = edited(doc, 0, ("transform", group.id, (1, 0, 0, 1, 7, 9)))
    a, b = interpret(doc, 0).nodes, interpret(doc, new).nodes
    for i, (x, y) in enumerate(zip(a, b, strict=True)):
        d = (7, 9, 7, 9) if i <= group.children[-1] else (0, 0, 0, 0)
        assert y.bbox == pytest.approx([v + w for v, w in zip(x.bbox, d)])
    gone = edited(doc, 0, ("delete", group.id), ("recolor", group.children[0], CMYK))
    assert len(interpret(doc, gone).nodes) == len(a) // 2


# ---- delty ------------------------------------------------------------------------------------

def test_empty_delta_is_identical():
    doc = raw(LINES)
    assert pixels(doc, edited(doc, 0)) == pixels(doc, 0)


def test_delta_for_another_page_is_refused():
    doc = raw(LINES)
    other = raw(LINES + b" ")
    base = interpret(doc, 0)
    ps = PatchSet(base)
    ps.delete(base.nodes[0])
    with pytest.raises(WrongPage):
        apply_delta(other, 0, ps.delta())
    assert other.page_count == 1


def test_shared_and_inherited_resources_stay():
    doc = raw(b"q 5 0 0 5 0 0 cm /Im Do Q BT /helv 12 Tf 20 100 Td (a) Tj ET", pages=2)
    put_xobject(doc, "Im", image_xref(doc))
    res = doc.xref_get_key(doc.page_xref(0), "Resources")[1]
    parent = int(doc.xref_get_key(doc.page_xref(0), "Parent")[1].split()[0])
    doc.xref_set_key(parent, "Resources", res)
    for i in range(2):
        doc.xref_set_key(doc.page_xref(i), "Resources", "null")
    obj, before = doc.xref_object(int(res.split()[0])), pixels(doc, 1)
    new = edited(doc, 0, ("delete", 0))
    assert doc.xref_object(int(res.split()[0])) == obj and pixels(doc, 1) == before
    assert not doc.get_page_images(new) and doc.get_page_fonts(new)


def test_borrowed_resources_are_not_removed():
    """Czcionka Type3 bez własnych zasobów bierze obraz ze strony – usunięcie czegoś innego nie może jej zepsuć."""
    doc = raw(b"BT /T3 20 Tf 50 100 Td (a) Tj ET 0 0 10 10 re f")
    put_xobject(doc, "Im", image_xref(doc))
    proc = add_stream(doc, "<<>>", b"1000 0 d0 700 0 0 700 0 0 cm /Im Do")
    font = doc.get_new_xref()
    doc.update_object(font, f"<</Type/Font/Subtype/Type3/FontBBox[0 0 1000 1000]/FontMatrix[.001 0 0 .001 0 0]/FirstChar 97"
                            f"/LastChar 97/Widths[1000]/Encoding<</Type/Encoding/Differences[97/a]>>/CharProcs<</a {proc} 0 R>>>>")
    res = int(doc.xref_get_key(doc.page_xref(0), "Resources")[1].split()[0])
    doc.xref_set_key(res, "Font/T3", f"{font} 0 R")
    new = edited(doc, 0, ("delete", 1))
    assert doc.xref_get_key(doc.page_xref(new), "Resources")[0] == "xref" and doc.get_page_images(new)


def _edit_and_hang(path, out, ready):
    doc = fitz.open(path)
    base = interpret(doc, 0)
    ps = PatchSet(base)
    ps.delete(base.nodes[0])
    ps.transform(base.nodes[2], (1, 0, 0, 1, 5, 40))
    group = next(n for n in base.nodes if n.kind == D.GROUP)
    ps.recolor(base.nodes[group.children[0]], CMYK)
    delta = ps.delta()
    with open(out, "wb") as f:
        pickle.dump(delta, f)
    apply_delta(doc, 0, delta)
    ready.set()
    multiprocessing.Event().wait(60)


def test_delta_is_replayed_after_the_process_is_killed(tmp_path):
    doc = raw(LINES + b" /Logo Do")
    put_xobject(doc, "Logo", add_stream(doc, "<</Type/XObject/Subtype/Form/BBox[0 0 100 100]>>", b"1 0 0 rg 0 0 10 10 re f"))
    path, out = tmp_path / "a.pdf", tmp_path / "delta.bin"
    doc.save(path, garbage=0)
    ctx = multiprocessing.get_context("spawn")
    ready = ctx.Event()
    p = ctx.Process(target=_edit_and_hang, args=(str(path), str(out), ready))
    p.start()
    assert ready.wait(60)
    p.kill()
    p.join()
    delta = pickle.loads(out.read_bytes())
    fresh = fitz.open(path)
    new = apply_delta(fresh, 0, delta)
    nodes = interpret(fresh, new).nodes
    assert "Pierwszy" not in fresh[new].get_text() and nodes[-1].fill == CMYK
    again = fitz.open(path)
    assert pixels(again, apply_delta(again, 0, delta)) == pixels(fresh, new)
    assert pixels(fresh, 0) == pixels(doc, 0)


def test_encrypted_document():
    doc = raw(LINES)
    data = doc.tobytes(encryption=fitz.PDF_ENCRYPT_AES_256, owner_pw="w", user_pw="u")
    enc = fitz.open(stream=data, filetype="pdf")
    assert enc.authenticate("u")
    new = edited(enc, 0, ("delete", 0))
    assert "Pierwszy" not in enc[new].get_text() and "drugi" in enc[new].get_text()


def test_contents_split_in_the_middle_of_text():
    doc = raw(b"")
    cut = LINES.index(b"(drugi")
    parts = [add_stream(doc, "<<>>", p) for p in (LINES[:cut], LINES[cut:])]
    doc.xref_set_key(doc.page_xref(0), "Contents", "[" + " ".join(f"{x} 0 R" for x in parts) + "]")
    before = trace(doc)
    new = edited(doc, 0, ("delete", 1))
    assert trace(doc, new) == before[:9] + before[15:]
    assert zlib.crc32(doc.xref_stream(parts[1])) == zlib.crc32(LINES[cut:])
