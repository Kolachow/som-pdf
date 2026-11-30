import os
import sys

import pymupdf as fitz
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from spinacz import pdfcore  # noqa: E402
from spinacz.pdfcore import PageItem, RangeError  # noqa: E402


def _pdf(tmp_path, name, n, size=(595, 842)):
    d = fitz.open()
    for i in range(n):
        pg = d.new_page(width=size[0], height=size[1])
        pg.insert_text((50, 50), f"{name}-{i + 1}")
    p = tmp_path / name
    d.save(str(p))
    d.close()
    return str(p)


def test_parse_groups():
    assert pdfcore.parse_groups("1-3, 5, 7-", 8) == [[0, 1, 2], [4], [6, 7]]
    assert pdfcore.parse_groups("1-2+5; 3", 5) == [[0, 1, 4], [2]]
    assert pdfcore.parse_groups("3-1", 3) == [[2, 1, 0]]
    assert pdfcore.parse_groups("2–4", 5) == [[1, 2, 3]]
    with pytest.raises(RangeError):
        pdfcore.parse_groups("0-2", 5)
    with pytest.raises(RangeError):
        pdfcore.parse_groups("abc", 5)
    with pytest.raises(RangeError):
        pdfcore.parse_groups("", 5)


def test_plans():
    assert pdfcore.plan_every_n(5, 2) == [[0, 1], [2, 3], [4]]
    assert pdfcore.plan_equal_parts(5, 2) == [[0, 1, 2], [3, 4]]
    assert pdfcore.plan_each_page(2) == [[0], [1]]
    items = [PageItem(i, 1, i, cut_after=(i == 1)) for i in range(4)]
    assert pdfcore.plan_cuts(items) == [[0, 1], [2, 3]]


def test_move_items():
    items = [PageItem(i, 1, i) for i in range(5)]
    out = pdfcore.move_items(items, [0], 3)
    assert [it.uid for it in out] == [1, 2, 0, 3, 4]
    out = pdfcore.move_items(items, [3, 4], 0)
    assert [it.uid for it in out] == [3, 4, 0, 1, 2]
    out = pdfcore.move_items(items, [1], 5)
    assert [it.uid for it in out] == [0, 2, 3, 4, 1]


def test_split_names_unique():
    names = pdfcore.split_names("plik", "x", [[0], [1], [2]])
    assert len(set(n.lower() for n in names)) == 3


def test_write_merge_and_rotation(tmp_path):
    a = pdfcore.open_source(_pdf(tmp_path, "a.pdf", 3), 0)
    b = pdfcore.open_source(_pdf(tmp_path, "b.pdf", 2, (842, 595)), 1)
    reg = {a.sid: a, b.sid: b}
    items = [PageItem.make(b.sid, 0), PageItem.make(a.sid, 2, 90), PageItem.make(a.sid, 0)]
    out = str(tmp_path / "out.pdf")
    pdfcore.write_pdf(items, reg, out)
    d = fitz.open(out)
    assert d.page_count == 3
    assert "b.pdf-1" in d[0].get_text()
    assert "a.pdf-3" in d[1].get_text() and d[1].rotation == 90
    assert "a.pdf-1" in d[2].get_text()


def test_overwrite_source(tmp_path):
    p = _pdf(tmp_path, "a.pdf", 3)
    a = pdfcore.open_source(p, 0)
    pdfcore.write_pdf([PageItem.make(a.sid, 2)], {a.sid: a}, p)
    assert fitz.open(p).page_count == 1


def test_encrypted(tmp_path):
    p = _pdf(tmp_path, "a.pdf", 2)
    enc = str(tmp_path / "enc.pdf")
    d = fitz.open(p)
    d.save(enc, encryption=fitz.PDF_ENCRYPT_AES_256, user_pw="x", owner_pw="x")
    d.close()
    with pytest.raises(pdfcore.PasswordCancelled):
        pdfcore.open_source(enc, 0, lambda n, a: None)
    src = pdfcore.open_source(enc, 0, lambda n, a: "x")
    out = str(tmp_path / "out.pdf")
    pdfcore.write_pdf([PageItem.make(src.sid, 1)], {src.sid: src}, out)
    d = fitz.open(out)
    assert not d.needs_pass and "a.pdf-2" in d[0].get_text()


def test_image_source(tmp_path):
    pm = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 400, 300), False)
    pm.clear_with(200)
    p = str(tmp_path / "img.png")
    pm.save(p)
    src = pdfcore.open_source(p, 0)
    assert src.page_count == 1 and src.is_image
    w, h = src.page_sizes[0]
    assert abs(w / h - 4 / 3) < 0.01


def _font_pdf(tmp_path, n=40):
    font = "C:/Windows/Fonts/arial.ttf"
    if not os.path.exists(font):
        pytest.skip("brak czcionki Arial")
    d = fitz.open()
    for i in range(n):
        pg = d.new_page()
        pg.insert_font(fontname="F0", fontfile=font)
        pg.insert_text((50, 80), f"Strona {i + 1} zażółć", fontname="F0", fontsize=14)
    p = str(tmp_path / "font.pdf")
    d.save(p, garbage=3, deflate=True)
    d.close()
    return p


def test_reverse_does_not_duplicate_fonts(tmp_path):
    p = _font_pdf(tmp_path)
    src = pdfcore.open_source(p, 0)
    items = [PageItem.make(src.sid, i) for i in reversed(range(src.page_count))]
    out = str(tmp_path / "rev.pdf")
    pdfcore.write_pdf(items, {src.sid: src}, out)
    assert os.path.getsize(out) < 2 * os.path.getsize(p)
    d = fitz.open(out)
    first = d[0].get_text().replace(" ", " ")
    last = d[-1].get_text().replace(" ", " ")
    assert "Strona 40" in first and "Strona 1 " in last


def test_duplicate_pages_get_own_annotations(tmp_path):
    d = fitz.open()
    pg = d.new_page()
    pg.add_text_annot((100, 100), "notatka")
    p = str(tmp_path / "annot.pdf")
    d.save(p)
    d.close()
    src = pdfcore.open_source(p, 0)
    items = [PageItem.make(src.sid, 0), PageItem.make(src.sid, 0)]
    out = str(tmp_path / "dup.pdf")
    pdfcore.write_pdf(items, {src.sid: src}, out)
    d = fitz.open(out)
    x0 = [a.xref for a in d[0].annots()]
    x1 = [a.xref for a in d[1].annots()]
    assert x0 and x1 and set(x0).isdisjoint(x1)


def test_links_and_toc_survive_reorder(tmp_path):
    d = fitz.open()
    for i in range(6):
        d.new_page().insert_text((50, 50), f"p{i + 1}")
    d[0].insert_link({"kind": fitz.LINK_GOTO, "from": fitz.Rect(50, 100, 150, 120), "page": 4, "to": fitz.Point(0, 0)})
    d.set_toc([[1, "A", 1], [1, "E", 5], [2, "E1", 5]])
    p = str(tmp_path / "links.pdf")
    d.save(p)
    d.close()
    src = pdfcore.open_source(p, 0)
    # usuń stronę 2 i przenieś stronę 5 na początek
    order = [4, 0, 2, 3, 5]
    items = [PageItem.make(src.sid, i) for i in order]
    out = str(tmp_path / "out.pdf")
    pdfcore.write_pdf(items, {src.sid: src}, out)
    d = fitz.open(out)
    links = d[1].get_links()
    assert any(l["kind"] == fitz.LINK_GOTO and l["page"] == 0 for l in links)
    toc = d.get_toc()
    assert [t[1] for t in toc] == ["A", "E", "E1"] and toc[0][2] == 2 and toc[1][2] == 1


def test_fake_pdf_extension(tmp_path):
    pm = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 200, 100), False)
    pm.clear_with(120)
    p = str(tmp_path / "skan.pdf")
    pm.save(p, output="png")
    src = pdfcore.open_source(p, 0)
    out = str(tmp_path / "o.pdf")
    pdfcore.write_pdf([PageItem.make(src.sid, 0)], {src.sid: src}, out)
    assert fitz.open(out).page_count == 1
    html = tmp_path / "strona.pdf"
    html.write_text("<html><body>hej</body></html>", encoding="utf-8")
    with pytest.raises(pdfcore.PdfError):
        pdfcore.open_source(str(html), 0)


def test_empty_file(tmp_path):
    p = tmp_path / "pusty.pdf"
    p.write_bytes(b"")
    with pytest.raises(pdfcore.PdfError, match="pusty"):
        pdfcore.open_source(str(p), 0)


def test_bad_folder(tmp_path):
    p = _pdf(tmp_path, "a.pdf", 1)
    src = pdfcore.open_source(p, 0)
    with pytest.raises(pdfcore.PdfError):
        pdfcore.write_pdf([PageItem.make(src.sid, 0)], {src.sid: src}, "Q:/nie_ma_dysku/x/out.pdf")


def test_split_name_patterns():
    with pytest.raises(RangeError):
        pdfcore.split_names("{nazwa.upper}", "x", [[0]])
    with pytest.raises(RangeError):
        pdfcore.split_names("{nazwa", "x", [[0]])
    assert pdfcore.split_names("{nazwa}.pdf", "raport", [[0]]) == ["raport.pdf"]
    assert pdfcore.split_names("{nazwa}_{od}-{do}", "r", [[0, 1, 2]]) == ["r_1-3.pdf"]


def test_range_edge_cases():
    with pytest.raises(RangeError):
        pdfcore.parse_groups("1" * 5000, 12)
    assert pdfcore.parse_groups("5-koniec", 7) == [[4, 5, 6]]


def test_step_items():
    items = [PageItem(i, 1, i) for i in range(7)]
    out = pdfcore.step_items(items, [1, 4], -1)
    assert [it.uid for it in out] == [1, 0, 2, 4, 3, 5, 6]
    out = pdfcore.step_items(items, [5, 6], 1)
    assert [it.uid for it in out] == [0, 1, 2, 3, 4, 5, 6]


def test_cut_not_on_last_and_duplicate_moves_cut():
    items = [PageItem(i, 1, i) for i in range(3)]
    assert not pdfcore.toggle_cuts(items, [2])[-1].cut_after
    items = pdfcore.toggle_cuts(items, [0])
    dup, copies = pdfcore.duplicate_items(items, [0])
    assert [it.cut_after for it in dup] == [False, True, False, False]

