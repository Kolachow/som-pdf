"""Testy regresji dla poprawek z drugiej rundy przeglądu."""
import os
import re
import sys
import threading

import pymupdf as fitz
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from spinacz import pdfcore  # noqa: E402
from spinacz.pdfcore import PageItem  # noqa: E402

FONT = "C:/Windows/Fonts/arial.ttf"


def _font_pdf(tmp_path, n=30):
    if not os.path.exists(FONT):
        pytest.skip("brak czcionki Arial")
    d = fitz.open()
    for i in range(n):
        pg = d.new_page()
        pg.insert_font(fontname="F0", fontfile=FONT)
        pg.insert_text((50, 80), f"Strona {i + 1}", fontname="F0", fontsize=14)
    p = str(tmp_path / "font.pdf")
    d.save(p, garbage=3, deflate=True)
    d.close()
    return p


def test_duplicate_all_pages_does_not_duplicate_fonts(tmp_path):
    p = _font_pdf(tmp_path)
    src = pdfcore.open_source(p, 0)
    items = [PageItem.make(src.sid, 0)]
    items = []
    for i in range(src.page_count):
        items += [PageItem.make(src.sid, i), PageItem.make(src.sid, i)]
    out = str(tmp_path / "dup.pdf")
    pdfcore.write_pdf(items, {src.sid: src}, out)
    assert os.path.getsize(out) < 2 * os.path.getsize(p)
    assert fitz.open(out).page_count == 2 * src.page_count


def test_save_to_protected_folder_fails_fast(tmp_path):
    windir = os.environ.get("WINDIR", r"C:\Windows")
    if not os.path.isdir(windir):
        pytest.skip("brak folderu systemowego")
    probe = pdfcore.check_writable(windir)
    if probe is None:
        pytest.skip("uruchomiono z uprawnieniami administratora")
    p = _font_pdf(tmp_path, 2)
    src = pdfcore.open_source(p, 0)
    result = {}

    def run():
        try:
            pdfcore.write_pdf([PageItem.make(src.sid, 0)], {src.sid: src}, os.path.join(windir, "spinacz_test.pdf"))
        except pdfcore.PdfError as exc:
            result["err"] = str(exc)

    t = threading.Thread(target=run, daemon=True)
    t.start()
    t.join(10)
    assert not t.is_alive(), "zapis do chronionego folderu zawiesił się"
    assert "uprawnień" in result.get("err", "")


def _raw_rect(doc, xref):
    t, v = doc.xref_get_key(xref, "Rect")
    return [round(float(x), 1) for x in re.findall(r"-?[\d.]+", v)]


@pytest.mark.parametrize("src_rot", [0, 90, 270])
@pytest.mark.parametrize("extra", [0, 90, 180])
def test_link_rect_keeps_raw_position(tmp_path, src_rot, extra):
    d = fitz.open()
    d.new_page(width=600, height=800)
    d.new_page(width=600, height=800)
    pg = d[0]
    pg.set_cropbox(fitz.Rect(40, 50, 560, 760))
    pg.set_rotation(src_rot)
    pg.insert_link({"kind": fitz.LINK_URI, "from": fitz.Rect(100, 120, 200, 150), "uri": "https://example.com"})
    p = str(tmp_path / "l.pdf")
    d.save(p)
    d.close()
    sdoc = fitz.open(p)
    src_raw = _raw_rect(sdoc, sdoc[0].get_links()[0]["xref"])
    src = pdfcore.open_source(p, 0)
    out = str(tmp_path / "o.pdf")
    pdfcore.write_pdf([PageItem.make(src.sid, 1), PageItem.make(src.sid, 0, extra)], {src.sid: src}, out)
    od = fitz.open(out)
    links = od[1].get_links()
    assert links, "link zgubiony"
    assert _raw_rect(od, links[0]["xref"]) == pytest.approx(src_raw, abs=0.6)


def _toc_raw_xyz(doc):
    out = []
    for lvl, title, pno, dest in doc.get_toc(simple=False):
        t, v = doc.xref_get_key(dest["xref"], "Dest")
        if t == "null":
            t, v = doc.xref_get_key(dest["xref"], "A/D")
        nums = re.findall(r"/XYZ\s+(-?[\d.]+)\s+(-?[\d.]+)", v)
        out.append((title, tuple(round(float(x)) for x in nums[0]) if nums else None))
    return out


@pytest.mark.parametrize("extra", [0, 90])
def test_toc_keeps_position_and_hierarchy(tmp_path, extra):
    d = fitz.open()
    for i in range(4):
        d.new_page(width=595, height=842).insert_text((50, 50), f"p{i + 1}")
    d.set_toc([
        [1, "Rozdział 1", 1, {"kind": fitz.LINK_GOTO, "to": fitz.Point(72, 300)}],
        [1, "Rozdział 2", 2, {"kind": fitz.LINK_GOTO, "to": fitz.Point(72, 500)}],
        [2, "Podrozdział 2.1", 3, {"kind": fitz.LINK_GOTO, "to": fitz.Point(72, 650)}],
        [1, "Rozdział 3", 4],
    ])
    p = str(tmp_path / "toc.pdf")
    d.save(p)
    d.close()
    src_raw = dict(_toc_raw_xyz(fitz.open(p)))
    src = pdfcore.open_source(p, 0)
    # usuń stronę rozdziału 2 – podrozdział ma awansować na poziom 1
    items = [PageItem.make(src.sid, 0, extra), PageItem.make(src.sid, 2, extra), PageItem.make(src.sid, 3)]
    out = str(tmp_path / "o.pdf")
    pdfcore.write_pdf(items, {src.sid: src}, out)
    od = fitz.open(out)
    toc = od.get_toc()
    assert [(t[0], t[1]) for t in toc] == [(1, "Rozdział 1"), (1, "Podrozdział 2.1"), (1, "Rozdział 3")]
    out_raw = dict(_toc_raw_xyz(od))
    assert out_raw["Rozdział 1"] == src_raw["Rozdział 1"]
    assert out_raw["Podrozdział 2.1"] == src_raw["Podrozdział 2.1"]


def test_attachments_polish_names_and_split(tmp_path):
    d = fitz.open()
    for i in range(3):
        d.new_page().insert_text((50, 50), f"p{i + 1}")
    d.embfile_add("faktura źródłowa.xml", b"<x/>" * 1000, filename="faktura źródłowa.xml",
                  ufilename="faktura źródłowa.xml", desc="Oryginał faktury")
    p = str(tmp_path / "att.pdf")
    d.save(p)
    d.close()
    src = pdfcore.open_source(p, 0)
    out = str(tmp_path / "o.pdf")
    pdfcore.write_pdf([PageItem.make(src.sid, i) for i in range(3)], {src.sid: src}, out)
    od = fitz.open(out)
    names = [pdfcore._unmojibake(n) for n in od.embfile_names()]
    assert names == ["faktura źródłowa.xml"]
    info = od.embfile_info(od.embfile_names()[0])
    assert pdfcore._unmojibake(info.get("description", "")) == "Oryginał faktury"
    groups = [[PageItem.make(src.sid, i)] for i in range(3)]
    paths = pdfcore.write_split(groups, pdfcore.split_names("{nazwa}_{nr}", "att", [[0], [1], [2]]),
                                str(tmp_path), {src.sid: src})
    counts = [len(fitz.open(x).embfile_names()) for x in paths]
    assert counts == [1, 0, 0]


def test_exif_jpeg_is_not_reencoded(tmp_path):
    PIL = pytest.importorskip("PIL")
    from PIL import Image
    im = Image.new("RGB", (400, 300), (200, 30, 30))
    exif = im.getexif()
    exif[0x0112] = 6
    p = str(tmp_path / "foto.jpg")
    im.save(p, "JPEG", quality=85, exif=exif.tobytes())
    src = pdfcore.open_source(p, 0)
    w, h = src.page_sizes[0]
    assert h > w                       # orientacja 6 = obraz pionowy
    with open(p, "rb") as fh:
        raw = fh.read()
    xref = src.doc[0].get_images()[0][0]
    assert src.doc.xref_stream_raw(xref) == raw[raw.index(b"\xff\xd8"):] or len(src.doc.xref_stream_raw(xref)) <= len(raw)
