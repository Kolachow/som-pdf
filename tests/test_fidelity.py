"""Zapis nie zmienia wyglądu stron: ukryte warstwy zostają ukryte, a strony zachowują grupę przezroczystości."""
import os
import sys

import pymupdf as fitz
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from spinacz import pdfcore  # noqa: E402
from spinacz.pdfcore import PageItem  # noqa: E402


def _save(tmp_path, doc, name):
    p = str(tmp_path / name)
    doc.save(p)
    doc.close()
    return p


def layered(tmp_path, name, states, rgb=(1, 0, 0)):
    """Na każdej stronie prostokąt w osobnej warstwie: states[i] = czy warstwa strony i jest widoczna."""
    d = fitz.open()
    for i, on in enumerate(states):
        p = d.new_page(width=200, height=200)
        p.draw_rect((20, 20, 120, 120), fill=rgb, color=None, oc=d.add_ocg(f"{name}-{i}", on=on))
    return _save(tmp_path, d, name)


def blended(tmp_path):
    """Strona z grupą przezroczystości CMYK: bez niej mieszanie Multiply daje inne kolory."""
    d = fitz.open()
    p = d.new_page(width=100, height=100)
    gs = d.get_new_xref()
    d.update_object(gs, "<</Type/ExtGState/BM/Multiply/ca 0.8>>")
    d.xref_set_key(p.xref, "Resources", f"<</ExtGState<</G {gs} 0 R>>>>")
    d.xref_set_key(p.xref, "Group", "<</S/Transparency/CS/DeviceCMYK/I true>>")
    x = d.get_new_xref()
    d.update_object(x, "<<>>")
    d.update_stream(x, b"1 0 0 rg 0 0 100 100 re f /G gs 0 1 0.2 rg 10 10 60 60 re f 0.1 0.9 0 0.2 k 40 40 50 50 re f")
    d.xref_set_key(p.xref, "Contents", f"{x} 0 R")
    return _save(tmp_path, d, "grupa.pdf")


def pixels(doc, pno=0):
    return doc[pno].get_pixmap().samples


def out_of(tmp_path, items, sources, name="wynik.pdf"):
    path = str(tmp_path / name)
    pdfcore.write_pdf(items, sources, path)
    return fitz.open(path)


def test_hidden_layers_stay_hidden(tmp_path):
    a = pdfcore.open_source(layered(tmp_path, "a.pdf", [False, True, False]), 0)
    o = out_of(tmp_path, [PageItem(i, a.sid, i) for i in range(3)], {a.sid: a})
    for i in range(3):
        assert pixels(o, i) == pixels(a.doc, i)
    assert o[0].get_pixmap().pixel(60, 60) == (255, 255, 255) and o[1].get_pixmap().pixel(60, 60) == (255, 0, 0)
    assert {v["name"]: v["on"] for v in o.get_ocgs().values()} == {"a.pdf-0": False, "a.pdf-1": True, "a.pdf-2": False}
    assert [x["text"] for x in o.layer_ui_configs()] == ["a.pdf-0", "a.pdf-1", "a.pdf-2"]


def test_only_layers_of_copied_pages(tmp_path):
    """Nazwy warstw ze stron, których w wyniku nie ma, też do niego nie trafiają."""
    a = pdfcore.open_source(layered(tmp_path, "a.pdf", [False, True, False]), 0)
    o = out_of(tmp_path, [PageItem(0, a.sid, 2)], {a.sid: a})
    assert [v["name"] for v in o.get_ocgs().values()] == ["a.pdf-2"]
    assert pixels(o) == pixels(a.doc, 2)
    assert b"a.pdf-0" not in open(tmp_path / "wynik.pdf", "rb").read()


def test_layers_of_many_files(tmp_path):
    a = pdfcore.open_source(layered(tmp_path, "a.pdf", [False, True]), 0)
    b = pdfcore.open_source(layered(tmp_path, "b.pdf", [True, False], (0, 0, 1)), 1)
    src = {a.sid: a, b.sid: b}
    # przeplecione, powtórzone i obrócone strony
    items = [PageItem(0, a.sid, 0), PageItem(1, b.sid, 1), PageItem(2, a.sid, 1), PageItem(3, b.sid, 0),
             PageItem(4, a.sid, 0), PageItem(5, b.sid, 1, rotation=90)]
    o = out_of(tmp_path, items, src)
    for k, it in enumerate(items[:5]):
        assert pixels(o, k) == pixels(src[it.sid].doc, it.page), k
    assert o[5].get_pixmap().color_count() == 1
    tree = [(x["text"], x["type"]) for x in o.layer_ui_configs()]
    assert ("a.pdf", "label") in tree and ("b.pdf", "label") in tree
    for part in ([items[0]], [items[1], items[2]]):
        p = out_of(tmp_path, part, src, f"czesc{part[0].uid}.pdf")
        for k, it in enumerate(part):
            assert pixels(p, k) == pixels(src[it.sid].doc, it.page)


def test_base_state_radio_locked_and_order(tmp_path):
    d = fitz.open(layered(tmp_path, "w.pdf", [True, True, True]))
    x = list(d.get_ocgs())
    config = (f"<</BaseState/OFF/ON[{x[1]} 0 R]/Order[(Rysunek)[{x[0]} 0 R {x[2]} 0 R]{x[1]} 0 R]/Locked[{x[2]} 0 R]"
              f"/RBGroups[[{x[0]} 0 R {x[1]} 0 R]]/AS[<</Event/Print/Category[/Print]/OCGs[{x[0]} 0 R]>>]>>")
    d.xref_set_key(d.pdf_catalog(), "OCProperties/D", config)
    path = _save(tmp_path, d, "w2.pdf")
    a = pdfcore.open_source(path, 0)
    o = out_of(tmp_path, [PageItem(i, a.sid, i) for i in range(3)], {a.sid: a})
    for i in range(3):
        assert pixels(o, i) == pixels(a.doc, i)
    assert [v["on"] for v in o.get_ocgs().values()] == [False, True, False]
    ui = o.layer_ui_configs()
    assert [(u["text"], u["type"], bool(u["locked"]) and u["type"] != "label") for u in ui] == [
        ("Rysunek", "label", False), ("w.pdf-0", "radiobox", False), ("w.pdf-2", "checkbox", True),
        ("w.pdf-1", "radiobox", False)]
    raw = o.xref_object(o.pdf_catalog())
    assert "/Print" in raw or any("/Print" in o.xref_object(i) for i in range(1, o.xref_length()))


def test_no_layers_no_properties(tmp_path):
    d = fitz.open()
    d.new_page()
    a = pdfcore.open_source(_save(tmp_path, d, "x.pdf"), 0)
    o = out_of(tmp_path, [PageItem(0, a.sid, 0)], {a.sid: a})
    assert o.xref_get_key(o.pdf_catalog(), "OCProperties") == ("null", "null")


def test_transparency_group_kept(tmp_path):
    a = pdfcore.open_source(blended(tmp_path), 0)
    items = [PageItem(0, a.sid, 0), PageItem(1, a.sid, 0)]
    o = out_of(tmp_path, items, {a.sid: a})
    assert pixels(o, 0) == pixels(o, 1) == pixels(a.doc)
    assert "DeviceCMYK" in o.xref_get_key(o[0].xref, "Group")[1]
    # bez grupy kolory byłyby inne – test pilnuje właśnie tego
    o.xref_set_key(o[0].xref, "Group", "null")
    bare = fitz.open(stream=o.tobytes(), filetype="pdf")
    assert pixels(bare) != pixels(a.doc)


def test_broken_layer_settings_do_not_stop_saving(tmp_path):
    d = fitz.open(layered(tmp_path, "zly.pdf", [True]))
    d.xref_set_key(d.pdf_catalog(), "OCProperties", "<</OCGs 5/D[1 2]>>")
    a = pdfcore.open_source(_save(tmp_path, d, "zly2.pdf"), 0)
    o = out_of(tmp_path, [PageItem(0, a.sid, 0)], {a.sid: a})
    assert o.page_count == 1


@pytest.mark.parametrize("rotation", [0, 90])
def test_page_keys(tmp_path, rotation):
    d = fitz.open()
    p = d.new_page()
    d.xref_set_key(p.xref, "Tabs", "/S")
    d.xref_set_key(p.xref, "Dur", "4")
    a = pdfcore.open_source(_save(tmp_path, d, "k.pdf"), 0)
    o = out_of(tmp_path, [PageItem(0, a.sid, 0, rotation=rotation)], {a.sid: a})
    assert o.xref_get_key(o[0].xref, "Tabs")[1] == "/S" and o.xref_get_key(o[0].xref, "Dur")[1] == "4"
    assert o[0].rotation == rotation
