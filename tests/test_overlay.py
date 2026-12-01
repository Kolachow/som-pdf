"""Wersje stron i dopisane obiekty: treść oryginalna bez zmian, te same numery w procesie rysującym, zapis i odczyt."""
from __future__ import annotations

import time

import pymupdf as fitz
import pytest

from spinacz import pdfcore
from spinacz.edit import overlay as ov
from spinacz.pdfcore import PageItem, add_version, build_document, open_source, write_pdf

HALF = ov.Res.make("ExtGState", [("<</Type/ExtGState/ca .5/CA .5>>", None)])


def square(x=10, y=10, color="1 0 0", data="{}", res=(HALF,)):
    body = "q " + "".join(f"/{r.name} gs " for r in res if r.category == "ExtGState") + f"{color} rg {x} {y} 40 40 re f Q"
    return ov.Piece(data, body.encode(), tuple(r.name for r in res))


def over(*pieces, res=(HALF,)):
    return ov.Overlay((), tuple(pieces), tuple(res))


def make(path, pages=3, size=(300, 200)):
    d = fitz.open()
    for i in range(pages):
        p = d.new_page(width=size[0], height=size[1])
        p.insert_text((20, 100), f"Strona {i + 1}", fontsize=20)
    d.save(path)
    d.close()
    return str(path)


def pixel(doc, pno, x, y):
    return doc[pno].get_pixmap().pixel(x, y)


@pytest.fixture(scope="module")
def app():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


@pytest.fixture
def src(tmp_path):
    s = open_source(make(tmp_path / "a.pdf"), 0)
    yield s
    s.close()


def test_version_keeps_original_content(src):
    before = src.doc[1].read_contents()
    page = add_version(src, ov.Version(1, over(square())))
    assert page == 3 and src.page_count == 3 and len(src.page_sizes) == 4
    assert src.origin(page) == 1 and src.origin(2) == 2
    assert src.doc[1].read_contents() == before                         # oryginał nietknięty
    assert before.strip() in src.doc[page].read_contents()              # treść oryginalna co do bajtu
    r, g, b = pixel(src.doc, page, 30, 170)
    assert r > 250 and 120 < g < 135 and 120 < b < 135                  # czerwień z kryciem 50 %
    assert pixel(src.doc, 1, 30, 170) == (255, 255, 255)
    assert add_version(src, ov.Version(1, over(square()))) == page      # taka sama wersja drugi raz nie powstaje


def test_version_of_version(src):
    a = add_version(src, ov.Version(2, over(square())))
    b = add_version(src, ov.Version(a, None))                           # zdjęte obiekty = oryginalna treść
    assert src.origin(b) == 2
    assert src.doc[b].read_contents().strip() == src.doc[2].read_contents().strip()
    assert HALF.name not in src.doc.xref_object(src.doc.page_xref(b))
    assert not ov.has_objects(src.doc, b)


@pytest.mark.parametrize("extra", [b" q q 3 0 0 3 5 5 cm ", b" Q Q 2 0 0 2 0 0 cm ", b" q Q Q q ", b""])
def test_unbalanced_content(tmp_path, extra):
    path = make(tmp_path / "a.pdf", 1)
    d = fitz.open(path)
    xref = d[0].get_contents()[0]
    d.update_stream(xref, d.xref_stream(xref) + extra)
    d.saveIncr()
    d.close()
    s = open_source(path, 0)
    page = add_version(s, ov.Version(0, over(square(color="0 0 1", res=()), res=())))
    assert pixel(s.doc, page, 30, 170) == (0, 0, 255) and pixel(s.doc, page, 100, 100) != (0, 0, 255)
    s.close()


@pytest.mark.parametrize("rotation", [0, 90, 180, 270])
def test_page_matrix(tmp_path, rotation):
    path = make(tmp_path / "a.pdf", 1)
    d = fitz.open(path)
    d[0].set_cropbox(fitz.Rect(10, 20, 290, 190))
    d[0].set_rotation(rotation)
    d.saveIncr()
    d.close()
    s = open_source(path, 0)
    a, b, c, dd, e, f = ov.page_matrix(s.doc, 0)
    content = f"q {a} {b} {c} {dd} {e} {f} cm 0 1 0 rg 5 7 20 10 re f Q".encode()      # 5, 7 od lewego górnego rogu ekranu
    page = add_version(s, ov.Version(0, over(ov.Piece("{}", content), res=())))
    pix = s.doc[page].get_pixmap()
    assert pix.pixel(6, 8) == (0, 255, 0) and pix.pixel(23, 15) == (0, 255, 0)
    assert pix.pixel(3, 8) == (255, 255, 255) and pix.pixel(6, 19) == (255, 255, 255)
    s.close()


def test_under_and_over(src):
    white = ov.Piece("{}", b"q 1 0 0 rg 0 0 300 200 re f Q")
    page = add_version(src, ov.Version(0, ov.Overlay((white,), (), ())))
    d = src.doc
    assert pixel(d, page, 5, 5) == (255, 0, 0)
    assert any(pixel(d, page, x, y) == (0, 0, 0) for x in range(20, 110) for y in range(80, 104))   # tekst strony na wierzchu
    page = add_version(src, ov.Version(0, ov.Overlay((), (white,), ())))
    assert {pixel(d, page, x, 95) for x in range(20, 110)} == {(255, 0, 0)}


def test_bad_overlay_leaves_document_intact(src, monkeypatch):
    def boom(*_a):
        raise RuntimeError("x")
    monkeypatch.setattr(ov, "_add_resources", boom)
    with pytest.raises(RuntimeError):
        add_version(src, ov.Version(0, over(square())))
    assert src.versions == [] and src.doc.page_count == 3
    monkeypatch.undo()
    assert add_version(src, ov.Version(0, over(square()))) == 3


# ---- zapis --------------------------------------------------------------------------------------

def test_saved_and_read_back(src, tmp_path):
    font = ov.Res.make("Font", [("<</Type/Font/Subtype/Type1/BaseFont/Helvetica/Extra @1@>>", None), ("<</A 1>>", b"abc")])
    piece = ov.Piece('{"t":"zażółć"}', f"q BT /{font.name} 12 Tf 30 30 Td (x) Tj ET Q".encode(), (font.name,))
    overlay = ov.Overlay((square(data='{"u":1}'),), (piece,), (HALF, font))
    page = add_version(src, ov.Version(1, overlay))
    out = str(tmp_path / "wynik.pdf")
    write_pdf([PageItem.make(src.sid, 0), PageItem.make(src.sid, page)], {src.sid: src}, out)
    s = open_source(out, 0)
    assert not ov.has_objects(s.doc, 0) and ov.has_objects(s.doc, 1)
    got = ov.read(s.doc, 1)
    assert got.under == overlay.under and got.over == overlay.over
    assert {r.name for r in got.resources} == {HALF.name, font.name}
    strip = add_version(s, ov.Version(1, None))
    assert s.doc[strip].read_contents().strip() == src.doc[1].read_contents().strip()
    again = add_version(s, ov.Version(strip, got))                     # te same obiekty jeszcze raz
    assert s.doc[again].read_contents().split() == s.doc[1].read_contents().split()
    assert "Extra" in s.doc.xref_object(max(x for x in range(1, s.doc.xref_length()) if "Helvetica" in s.doc.xref_object(x)
                                            and "Extra" in s.doc.xref_object(x)))
    s.close()


def test_changed_by_other_program_is_not_read(src, tmp_path):
    page = add_version(src, ov.Version(1, over(square())))
    out = str(tmp_path / "wynik.pdf")
    write_pdf([PageItem.make(src.sid, page)], {src.sid: src}, out)
    d = fitz.open(out)
    xref = d[0].get_contents()[-1]
    d.update_stream(xref, d.xref_stream(xref) + b" ")
    assert ov.read(d, 0) is None and not ov.has_objects(d, 0)
    with pytest.raises(ValueError):
        ov.strip(d, 0)
    d.close()


def test_garbage_index_is_ignored(src, tmp_path):
    page = add_version(src, ov.Version(1, over(square())))
    obj = src.doc.xref_object(src.doc.page_xref(page), compressed=True)
    private = int(obj.split("/Private ")[1].split()[0])
    for junk in (b"", b"[]", b"{", b'{"v":1}', b'{"v":1,"objects":[{}]}'):
        src.doc.update_stream(private, junk)
        assert ov.read(src.doc, page) is None and not ov.has_objects(src.doc, page)


def test_other_programs_piece_info_is_not_copied(src, tmp_path):
    xref = src.doc.page_xref(0)
    src.doc.xref_set_key(xref, "PieceInfo", "<</Illustrator<</Private<</Secret(kopia)>>/LastModified(D:2026)>>>>")
    page = add_version(src, ov.Version(0, over(square())))
    out = str(tmp_path / "wynik.pdf")
    write_pdf([PageItem.make(src.sid, page)], {src.sid: src}, out)
    d = fitz.open(out)
    assert "Illustrator" not in d.xref_object(d.page_xref(0)) and ov.has_objects(d, 0)
    d.close()


def test_whole_file_copy_is_not_used(src):
    page = add_version(src, ov.Version(1, over(square())))
    items = [PageItem.make(src.sid, p) for p in (0, page, 2)]
    assert pdfcore.whole_source(items, {src.sid: src}) is None
    assert pdfcore.whole_source([PageItem.make(src.sid, p) for p in range(3)], {src.sid: src}) is src


def test_links_outline_and_labels_follow_the_page(tmp_path):
    path = make(tmp_path / "a.pdf", 4)
    d = fitz.open(path)
    d[0].insert_link({"kind": fitz.LINK_GOTO, "from": fitz.Rect(10, 10, 60, 30), "page": 2, "to": fitz.Point(0, 50)})
    d[2].insert_link({"kind": fitz.LINK_URI, "from": fitz.Rect(10, 10, 60, 30), "uri": "https://example.com/"})
    d.set_toc([[1, "Trzy", 3], [1, "Cztery", 4]])
    d.set_page_labels([{"startpage": 0, "prefix": "A-", "style": "D", "firstpagenum": 1}])
    d.saveIncr()
    d.close()
    s = open_source(path, 0)
    v2 = add_version(s, ov.Version(2, over(square())))
    v0 = add_version(s, ov.Version(0, over(square())))
    items = [PageItem.make(s.sid, p) for p in (v0, 1, v2, 3)]
    out = build_document(items, {s.sid: s})
    assert [(x["kind"], x.get("page")) for x in out[0].get_links()] == [(fitz.LINK_GOTO, 2)]
    assert out[2].get_links()[0]["uri"] == "https://example.com/"
    assert [(t, p) for _, t, p in out.get_toc()] == [("Trzy", 3), ("Cztery", 4)]
    assert out[2].get_label() == "A-3"
    out.close()
    assert [it.page for it in pdfcore.sort_by_source(items[::-1], [s.sid], {s.sid: s})] == [v0, 1, v2, 3]
    s.close()


def test_form_and_annotations(tmp_path):
    path = make(tmp_path / "a.pdf", 2)
    d = fitz.open(path)
    w = fitz.Widget()
    w.field_type, w.field_name, w.rect, w.field_value = fitz.PDF_WIDGET_TYPE_TEXT, "imie", fitz.Rect(50, 20, 150, 40), "Ala"
    d[1].add_widget(w)
    d[1].add_highlight_annot(fitz.Rect(20, 80, 80, 104))
    d.saveIncr()
    d.close()
    s = open_source(path, 0)
    page = add_version(s, ov.Version(1, over(square())))
    assert page == 2
    # ostatnia strona pliku i jej wersja mają kolejne numery, a wspólne adnotacje – każda musi dostać własne
    out = build_document([PageItem.make(s.sid, p) for p in (1, page, 0, page)], {s.sid: s})
    annots = [[a.xref for a in p.annots()] + [x.xref for x in p.widgets()] for p in out]
    assert [len(a) for a in annots] == [2, 2, 0, 2]
    assert len({x for a in annots for x in a}) == 6
    assert [x.field_value for x in out[1].widgets()] == ["Ala"]
    out.close()
    one = build_document([PageItem.make(s.sid, page)], {s.sid: s})
    assert [(x.field_name, x.field_value) for x in one[0].widgets()] == [("imie", "Ala")]
    assert one.is_form_pdf
    one.close()
    s.close()


def test_watermark_resources_are_shared(tmp_path):
    s = open_source(make(tmp_path / "a.pdf", 40), 0)
    blob = ov.Res.make("XObject", [("<</Type/XObject/Subtype/Image/Width 100/Height 100/ColorSpace/DeviceGray"
                                    "/BitsPerComponent 8>>", bytes(range(100)) * 100)])
    piece = ov.Piece("{}", f"q 50 0 0 50 10 10 cm /{blob.name} Do Q".encode(), (blob.name,))
    items = [PageItem.make(s.sid, add_version(s, ov.Version(p, over(piece, res=(blob,))))) for p in range(40)]
    out = build_document(items, {s.sid: s})
    data = out.tobytes(garbage=2, deflate=True)
    out.close()
    d = fitz.open("pdf", data)
    assert len({im[0] for p in d for im in p.get_images()}) == 1
    d.close()
    s.close()


def test_password_file(tmp_path):
    path = str(tmp_path / "h.pdf")
    d = fitz.open(make(tmp_path / "a.pdf", 2))
    d.save(path, encryption=fitz.PDF_ENCRYPT_AES_256, owner_pw="o", user_pw="u")
    d.close()
    s = open_source(path, 0, lambda *_a: "u")
    page = add_version(s, ov.Version(0, over(square())))
    out = build_document([PageItem.make(s.sid, page)], {s.sid: s})
    d = fitz.open("pdf", out.tobytes())
    assert "Strona 1" in d[0].get_text() and ov.read(d, 0) is not None
    assert pixel(d, 0, 30, 170)[0] > 250 and pixel(d, 0, 30, 170)[1] < 140
    out.close()
    d.close()
    s.close()


# ---- proces rysujący ----------------------------------------------------------------------------

def _wait(app, fn, seconds=20.0):
    end = time.monotonic() + seconds
    while not fn():
        app.processEvents()
        time.sleep(0.02)
        assert time.monotonic() < end
    app.processEvents()


def test_renderer_draws_versions_also_after_restart(app, tmp_path):
    from spinacz.render import RenderService
    s = open_source(make(tmp_path / "a.pdf"), 0)
    r = RenderService()
    try:
        r.add_source(s)
        pages = [add_version(s, ov.Version(p, over(square(color=c, res=()), res=())))
                 for p, c in ((0, "1 0 0"), (1, "0 1 0"), (2, "0 0 1"))]
        for p in pages:
            r.add_version(s, p)

        def color(p):
            img = r.cached_any(s.sid, p).toImage()
            return img.pixelColor(int(img.width() * 0.1), int(img.height() * 0.85)).getRgb()[:3]

        _wait(app, lambda: all(r.thumbnail(s.sid, p, 128) is not None for p in pages))
        assert [color(p) for p in pages] == [(255, 0, 0), (0, 255, 0), (0, 0, 255)]
        r._proc.terminate()                                             # proces padł – wersje powstają od nowa
        r._proc.join(5)
        r._cache.clear()
        r.add_version(s, pages[0])                                      # powtórzone polecenie nic nie zmienia
        _wait(app, lambda: all(r.thumbnail(s.sid, p, 128) is not None for p in pages))
        assert [color(p) for p in pages] == [(255, 0, 0), (0, 255, 0), (0, 0, 255)]
    finally:
        r.shutdown()
        s.close()


def test_renderer_keeps_numbers_after_bad_version(monkeypatch, tmp_path):
    s = open_source(make(tmp_path / "a.pdf"), 0)
    d = fitz.open(s.path)
    with pytest.raises(ValueError):
        ov.add_version(d, 3, ov.Version(0, None))                       # strona nie ma naszych obiektów
    assert d.page_count == 4
    ov.add_version(d, 4, ov.Version(1, over(square(res=()), res=())))
    assert d.page_count == 5 and pixel(d, 4, 30, 170) == (255, 0, 0)
    d.close()
    s.close()


def test_usage_counts_original_page(app, src):
    from spinacz.models import PagesModel, Workspace
    ws = Workspace()
    ws.register(src)
    page = add_version(src, ov.Version(1, over(square())))
    ws.apply("x", items=[PageItem.make(src.sid, 1), PageItem.make(src.sid, page)], order=[src.sid])
    assert ws.usage() == {(src.sid, 1): 2}
    model = PagesModel(ws)
    model.sync()
    tip = model.data(model.index(1), 3)
    assert "s. 2" in tip and "zmieniona" in tip
    ws.undo.clear()
