"""PCX, DCX, WebP, AVIF, PSD → PDF: kolory, przezroczystość, rozdzielczość, profile, limity, uwagi. Próbki w pamięci."""
import io
import os
import struct
import sys

import pymupdf as fitz
import pytest
from PIL import Image, ImageCms

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from spinacz import importers, pdfcore  # noqa: E402
from spinacz.importers import ConvertError, raster  # noqa: E402

RED = (200, 30, 40)
PINK = (226, 141, 146)                    # RED z kryciem 128/255 na białym
SRGB = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()


def pdf(path):
    path = str(path)
    done = importers.convert(path, importers.detect(path))
    doc = fitz.open("pdf", done.pdf)
    doc.notes = done.notes
    return doc


def middle(doc, pno=0):
    pm = doc[pno].get_pixmap()
    return pm.pixel(pm.width // 2, pm.height // 2)


def close(a, b, tol=2):
    return all(abs(x - y) <= tol for x, y in zip(a, b))


def red(mode="RGB", size=(300, 200)):
    return Image.new("RGBA", size, RED + (128,)) if mode == "RGBA" else Image.new("RGB", size, RED).convert(mode)


# ---------------------------------------------------------------- PCX, WebP, AVIF

@pytest.mark.parametrize("name, mode, kw, want", [
    ("a.pcx", "RGB", {}, RED), ("a.pcx", "P", {}, (203, 36, 46)), ("a.pcx", "L", {}, (82, 82, 82)),
    ("a.webp", "RGB", {"lossless": True}, RED), ("a.webp", "RGB", {"quality": 85}, RED),
    ("a.webp", "RGBA", {"lossless": True}, PINK), ("a.avif", "RGB", {"quality": 90}, RED),
    ("a.avif", "RGBA", {"quality": 95}, PINK),
])
def test_colours(tmp_path, name, mode, kw, want):
    p = tmp_path / name
    red(mode).save(p, **kw)
    assert importers.detect(str(p)).id == name[2:]
    d = pdf(p)
    assert d.page_count == 1 and close(middle(d), want, 4) and d.notes == ()
    smask = d[0].get_images()[0][1]
    assert bool(smask) == (mode == "RGBA")                           # przezroczystość jako maska
    assert not smask or d.xref_get_key(smask, "ColorSpace") == ("name", "/DeviceGray")     # inaczej znika w innych programach


def test_content_beats_extension(tmp_path):
    red().save(tmp_path / "zdjecie.png", "WEBP", lossless=True)
    assert importers.detect(str(tmp_path / "zdjecie.png")).id == "webp"
    s = pdfcore.open_source(str(tmp_path / "zdjecie.png"), 0)
    assert s.fmt == "webp" and s.is_image and middle(s.doc) == RED


def test_resolution(tmp_path):
    for dpi, want in ((150, (288, 144)), (600, (450, 225))):         # 600 = szerokość obrazu, nie rozdzielczość
        buf = io.BytesIO()
        red(size=(600, 300)).save(buf, "PCX")
        raw = buf.getvalue()
        (tmp_path / "a.pcx").write_bytes(raw[:12] + struct.pack("<2H", dpi, dpi) + raw[16:])
        assert pdf(tmp_path / "a.pcx")[0].rect[2:] == pytest.approx(want)
    red(size=(600, 300)).save(tmp_path / "c.webp")
    assert pdf(tmp_path / "c.webp")[0].rect[2:] == pytest.approx((450, 225))
    red(size=(4000, 3000)).save(tmp_path / "d.webp", lossless=True)
    assert max(pdf(tmp_path / "d.webp")[0].rect[2:]) == pytest.approx(842)


def test_orientation_and_profile(tmp_path):
    ex = Image.Exif()
    ex[0x0112] = 6
    for name in ("a.webp", "a.avif"):
        red().save(tmp_path / name, exif=ex)
        r = pdf(tmp_path / name)[0].rect
        assert r.height > r.width
    red().save(tmp_path / "icc.webp", lossless=True, icc_profile=SRGB)
    d = pdf(tmp_path / "icc.webp")
    assert any(d.xref_is_stream(x) and d.xref_stream(x) == SRGB for x in range(1, d.xref_length()))


def test_lossy_photo_is_not_inflated(tmp_path):
    im = Image.effect_mandelbrot((1500, 1000), (-2, -1, 1, 1), 60).convert("RGB")
    for name in ("a.webp", "a.avif"):
        im.save(tmp_path / name, quality=80)
        d = pdf(tmp_path / name)
        assert d[0].get_images()[0][8] == "DCTDecode" and len(d.tobytes()) < 600_000
    im.save(tmp_path / "b.webp", lossless=True)
    assert pdf(tmp_path / "b.webp")[0].get_images()[0][8] == "FlateDecode"


def test_animation_first_frame(tmp_path):
    blue = Image.new("RGB", (300, 200), (0, 0, 255))
    for name in ("a.webp", "a.avif", "a.gif"):
        red().save(tmp_path / name, save_all=True, append_images=[blue])
        s = pdfcore.open_source(str(tmp_path / name), 0)
        assert s.page_count == 1 and close(middle(s.doc), RED, 8) and s.notes == ("animation",), name
        assert "klatkę" in pdfcore.note_text(s.notes[0])
    red().save(tmp_path / "b.gif")
    assert pdfcore.open_source(str(tmp_path / "b.gif"), 0).notes == ()


def test_dcx_pages(tmp_path):
    parts = []
    for c in (RED, (0, 128, 0), (0, 0, 255)):
        b = io.BytesIO()
        Image.new("RGB", (64, 48), c).save(b, "PCX")
        parts.append(b.getvalue())
    offsets, pos = [], 4 + 4 * 4
    for x in parts:
        offsets.append(pos)
        pos += len(x)
    (tmp_path / "a.dcx").write_bytes(struct.pack("<5I", 0x3ADE68B1, *offsets, 0) + b"".join(parts))
    d = pdf(tmp_path / "a.dcx")
    assert [middle(d, i) for i in range(d.page_count)] == [RED, (0, 128, 0), (0, 0, 255)]


def test_fax_resolution(tmp_path):
    """Faks ma inną rozdzielczość w poziomie i w pionie."""
    Image.new("1", (1728, 1056), 1).save(tmp_path / "a.pcx", dpi=(204, 98))
    raw = bytearray((tmp_path / "a.pcx").read_bytes())
    raw[12:16] = struct.pack("<HH", 204, 98)
    (tmp_path / "a.pcx").write_bytes(raw)
    (tmp_path / "a.dcx").write_bytes(struct.pack("<3I", 0x3ADE68B1, 12, 0) + raw)
    for name in ("a.pcx", "a.dcx"):
        r = pdf(tmp_path / name)[0].rect
        assert (round(r.width), round(r.height)) == (610, 776), name


def test_time_for_large_scans():
    assert importers.BY_ID["tiff"].timeout >= 600 and importers.BY_ID["psd"].timeout >= 600
    assert importers.BY_ID["svg"].timeout <= 300


def test_hdr_note(tmp_path):
    red().save(tmp_path / "a.avif")
    raw = (tmp_path / "a.avif").read_bytes()
    i = raw.index(b"colrnclx")
    (tmp_path / "hdr.avif").write_bytes(raw[:i + 10] + b"\0\x10" + raw[i + 12:])
    assert pdf(tmp_path / "hdr.avif").notes == ("hdr",) and pdf(tmp_path / "a.avif").notes == ()


def test_limits_and_damage(tmp_path, monkeypatch):
    red().save(tmp_path / "a.webp")
    red().save(tmp_path / "a.pcx")
    monkeypatch.setattr(raster, "MAX_BYTES", 100_000)
    for name in ("a.webp", "a.pcx"):
        with pytest.raises(ConvertError) as e:
            pdf(tmp_path / name)
        assert e.value.code == "too_big"
        with pytest.raises(pdfcore.PdfError, match="zbyt duży"):
            pdfcore.open_source(str(tmp_path / name), 0)
    (tmp_path / "b.webp").write_bytes(b"RIFF\0\0\0\0WEBPVP8 " + b"\0" * 40)
    (tmp_path / "b.avif").write_bytes(b"\0\0\0\x20ftypavif" + b"\0" * 40)
    (tmp_path / "b.pcx").write_bytes(b"\x0a\5\1\x08" + b"\0" * 20)
    for name in ("b.webp", "b.avif", "b.pcx"):
        with pytest.raises(pdfcore.PdfError, match="uszkodzony"):
            pdfcore.open_source(str(tmp_path / name), 0)


# ---------------------------------------------------------------- PSD

def make_psd(mode, vals, depth=8, w=5, h=4, rle=False, version=1, layers=0, pal=b"", res=(), comp=None):
    """Mały PSD/PSB: każdy kanał jednego koloru."""
    d = struct.pack(">4sH6xHIIHH", b"8BPS", version, len(vals), h, w, depth, mode)
    r = b"".join(b"8BIM" + struct.pack(">H2xI", rid, len(x)) + x + b"\0" * (len(x) % 2) for rid, x in res)
    d += struct.pack(">I", len(pal)) + pal + struct.pack(">I", len(r)) + r
    wide = "Q" if version == 2 else "I"
    section = b""
    if layers:
        body = struct.pack(">h2x", layers)
        section = struct.pack(">" + wide, len(body)) + body + b"\0" * 8
    d += struct.pack(">" + wide, len(section)) + section
    d += struct.pack(">H", comp if comp is not None else int(rle))
    rows = []
    for v in vals:
        row = (bytes([255 if v else 0]) * ((w + 7) // 8) if depth == 1
               else struct.pack(">H", v * 257) * w if depth == 16 else bytes([v]) * (w * depth // 8))
        rows += [row] * h
    if rle:
        rows = [bytes([len(x) - 1]) + x if depth == 16 else bytes([257 - len(x), x[0]]) for x in rows]
        d += b"".join(struct.pack(">I" if version == 2 else ">H", len(x)) for x in rows)
    return d + b"".join(rows)


def open_psd(tmp_path, data, name="a.psd"):
    (tmp_path / name).write_bytes(data)
    return pdf(tmp_path / name)


LAB = (158, 168, 98)                      # L=62 a=40 b=-30
PALETTE = bytes(RED[c] if i == 7 else 0 for c in range(3) for i in range(256))
CYAN = (3, 168, 201)                      # CMYK 200,30,40,0 po zamianie przez MuPDF


@pytest.mark.parametrize("mode, vals, kw, want", [
    (1, (77,), {}, (77,) * 3), (8, (90,), {}, (90,) * 3), (3, RED, {}, RED), (2, (7,), {"pal": PALETTE}, RED),
    (4, (55, 225, 215, 255), {}, CYAN), (9, LAB, {}, (199, 122, 204)),
    (0, (1,), {"depth": 1, "w": 9}, (0,) * 3), (0, (0,), {"depth": 1, "w": 9}, (255,) * 3),
])
@pytest.mark.parametrize("rle", [False, True])
@pytest.mark.parametrize("version", [1, 2])
def test_psd_modes(tmp_path, mode, vals, kw, want, rle, version):
    if rle and kw.get("depth") == 1:
        kw = dict(kw, w=17)
    d = open_psd(tmp_path, make_psd(mode, vals, rle=rle, version=version, **kw), "a.psd" if version == 1 else "a.psb")
    assert d.notes == () and close(middle(d), want)


@pytest.mark.parametrize("mode, vals, want", [(1, (77,), (77,) * 3), (3, RED, RED), (4, (55, 225, 215, 255), CYAN),
                                              (9, LAB, (199, 122, 204))])
@pytest.mark.parametrize("rle", [False, True])
def test_psd_16_bit(tmp_path, mode, vals, want, rle):
    d = open_psd(tmp_path, make_psd(mode, vals, depth=16, rle=rle))
    assert d.notes == ("16bit",) and close(middle(d), want)


def test_psd_colour_space_stays(tmp_path):
    d = open_psd(tmp_path, make_psd(4, (55, 225, 215, 255), w=40, h=40))
    assert d.extract_image(d[0].get_images()[0][0])["colorspace"] == 4


def test_psd_extra_channels(tmp_path):
    # zapisane zaznaczenie nie jest przezroczystością
    d = open_psd(tmp_path, make_psd(3, RED + (0,)))
    assert middle(d) == RED and not d[0].get_images()[0][1]
    # przezroczystość wyniku warstw: puste miejsca białe – kolory są już zmieszane z tłem
    assert middle(open_psd(tmp_path, make_psd(3, (255, 255, 255, 0), layers=-1))) == (255, 255, 255)
    # puste miejsca czarne – trzeba użyć maski
    d = open_psd(tmp_path, make_psd(3, (0, 0, 0, 0), layers=-1))
    assert middle(d) == (255, 255, 255) and d[0].get_images()[0][1]
    d = open_psd(tmp_path, make_psd(4, (0, 0, 0, 0, 0), layers=-3))
    assert middle(d) == (255, 255, 255)
    assert middle(open_psd(tmp_path, make_psd(4, (255, 255, 255, 255, 0), layers=-3))) == (255, 255, 255)


def test_psd_resources(tmp_path):
    dpi = (1005, struct.pack(">IHHIHH", 300 << 16, 1, 1, 300 << 16, 1, 1))
    d = open_psd(tmp_path, make_psd(3, RED, w=900, h=600, res=[dpi, (1039, SRGB)]))
    assert d[0].rect[2:] == pytest.approx((216, 144))
    assert any(d.xref_is_stream(x) and d.xref_stream(x) == SRGB for x in range(1, d.xref_length()))
    d = open_psd(tmp_path, make_psd(3, RED, res=[(1057, struct.pack(">IB", 1, 0) + b"\0" * 8)]))
    assert d.notes == ("no_composite",)
    assert open_psd(tmp_path, make_psd(3, RED, res=[(1057, struct.pack(">IB", 1, 1) + b"\0" * 8)])).notes == ()


@pytest.mark.parametrize("data, code", [
    (make_psd(7, (1, 2)), "unsupported"), (make_psd(3, (1, 2, 3), depth=32), "unsupported"),
    (make_psd(3, RED, comp=2), "unsupported"), (make_psd(3, (1, 2)), "damaged"), (make_psd(3, RED)[:60], "damaged"),
    (make_psd(2, (7,), pal=b"abc"), "damaged"), (make_psd(3, RED, rle=True)[:-4], "damaged"),
    (b"8BPS\0\1" + b"\0" * 6 + struct.pack(">HIIHH", 3, 300000, 300000, 8, 3) + b"\0" * 14, "too_big"),
])
def test_psd_errors(tmp_path, data, code):
    with pytest.raises(ConvertError) as e:
        open_psd(tmp_path, data)
    assert e.value.code == code
    with pytest.raises(pdfcore.PdfError):
        pdfcore.open_source(str(tmp_path / "a.psd"), 0)


def test_psd_same_as_pillow(tmp_path):
    """Dla zwykłych plików 8-bitowych wynik jest taki jak z czytnika Pillow."""
    for mode, vals in ((1, (77,)), (3, RED), (4, (55, 225, 215, 255))):
        data = make_psd(mode, vals, w=30, h=20)
        want = Image.open(io.BytesIO(data))
        d = open_psd(tmp_path, data)
        info = d.extract_image(d[0].get_images()[0][0])
        got = Image.open(io.BytesIO(info["image"]))
        if want.mode == "CMYK":
            assert info["colorspace"] == 4
        else:
            assert got.convert(want.mode).tobytes() == want.tobytes()


def test_random_bytes_never_hang(tmp_path):
    import random
    rnd = random.Random(7)
    base = {"psd": make_psd(3, RED, w=20, h=20, rle=True, layers=-1), "pcx": b"", "webp": b"", "avif": b""}
    for k in ("pcx", "webp", "avif"):
        b = io.BytesIO()
        red(size=(40, 30)).save(b, k.upper())
        base[k] = b.getvalue()
    for k, raw in base.items():
        for _ in range(60):
            x = bytearray(raw)
            for _ in range(rnd.randint(1, 8)):
                x[rnd.randrange(8, len(x))] = rnd.randrange(256)
            p = tmp_path / f"x.{k}"
            p.write_bytes(bytes(x[:rnd.randint(len(x) // 2, len(x))]))
            try:
                importers.convert(str(p), importers.BY_ID[k])
            except (ConvertError, Exception):              # każdy błąd jest w porządku – byle nie zawieszenie
                pass
