"""EPS/PostScript i PCL → PDF (GhostPDL w procesie pomocniczym)."""
import ctypes
import glob
import io
import lzma
import os
import sys
import tempfile
import time
import types

import pymupdf as fitz
import pytest
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from spinacz import importers, pdfcore  # noqa: E402
from spinacz.importers import ConvertError, ghost, service  # noqa: E402

needs_lib = pytest.mark.skipif(not ghost.available(), reason="brak vendor/gpdldll64.dll (tools/ghostpdl/build.py)")
EPS = b"%!PS-Adobe-3.0 EPSF-3.0\n%%BoundingBox: 100 200 300 400\n%%EndComments\n"
RED = b"1 0 0 setrgbcolor 120 220 50 50 rectfill\n"
PCL = b"\x1bE\x1b&l0O\x1b(10U\x1b(s1p14v0s0b4148THello z PCL\r\n\x1b(s0p12h0s0b4099TCourier\x0c\x1bE"


@pytest.fixture(scope="module")
def conv():
    s = service.ConvertService()
    yield s
    s.kill()


def go(conv, path, data, name="a.eps"):
    p = path / name
    p.write_bytes(data)
    fmt = importers.detect(str(p))
    return conv.convert(str(p), fmt)


def page(done, i=0):
    return fitz.open("pdf", done.pdf)[i]


def dos_eps(ps):
    return (b"\xc5\xd0\xd3\xc6" + (30).to_bytes(4, "little") + len(ps).to_bytes(4, "little") + bytes(18) + ps
            + b"II*\0" + bytes(50))


# ---- rozpoznawanie i przygotowanie (bez biblioteki) -----------------------------------------

@pytest.mark.parametrize("name, data, want", [
    ("a.eps", EPS, "eps"), ("a.dat", EPS, "eps"), ("a.ps", b"\x04%!PS\n", "eps"),
    ("a.eps", b"\xc5\xd0\xd3\xc6" + bytes(40), "eps"), ("a.x", b"\x1bE\x1b&l2A", "pcl"),
    ("a.x", b"\x1b%-12345X@PJL\r\n", "pcl"), ("a.x", b") HP-PCL XL;2;0\n", "pcl"), ("a.x", b"\x1b@ESC/P", None),
    ("a.x", b"#!/bin/sh\n%!", None), ("a.x", b"%!/bin/x", None), ("a.prn", b"tekst", "pcl")])
def test_detect(tmp_path, name, data, want):
    p = tmp_path / name
    p.write_bytes(data)
    fmt = importers.detect(str(p))
    assert (fmt and fmt.id) == want


def test_postscript_part():
    ps = EPS + RED
    assert ghost.postscript(dos_eps(ps)) == ps
    pjl = (b"\x1b%-12345X@PJL SET COPIES=1\r\n@PJL enter language = PostScript \r\n" + ps
           + b"\x04\x1b%-12345X@PJL EOJ\r\n")
    assert ghost.jobs(pjl) == [("ps", ps + b"\x04")]
    assert ghost.postscript(b"\x04\r\n%!PS\nx") == b"%!PS\nx"
    assert ghost.postscript(PCL) is None and ghost.postscript(b"") is None
    assert ghost.postscript(b"\xc5\xd0\xd3\xc6") is None
    assert ghost.postscript(b"% opis\n1 1 add", True) == b"%!PS\n% opis\n1 1 add"
    assert ghost.postscript(b"% opis\n") is None and ghost.postscript(b"%\x00\x01", True) is None


def test_jobs_of_a_print_file():
    ps, uel = b"%!PS\nshowpage\n", b"\x1b%-12345X"
    as_ps, as_pcl = uel + b"@PJL ENTER LANGUAGE=POSTSCRIPT\r\n", uel + b"@PJL SET PAPER=A4\r\n@PJL ENTER LANGUAGE=PCL\r\n"
    assert ghost.jobs(PCL) == [("pcl", PCL)] and ghost.jobs(ps) == [("ps", ps)]
    assert ghost.jobs(as_ps + ps + as_ps + ps + uel + b"@PJL EOJ\r\n" + uel) == [("ps", ps), ("ps", ps)]
    assert ghost.jobs(as_pcl + PCL + as_ps + ps + uel) == [("pcl", as_pcl + PCL + uel), ("ps", ps)]
    assert ghost.jobs(ps + as_pcl + PCL + uel) == [("ps", ps), ("pcl", as_pcl + PCL + uel)]
    whole = as_pcl + PCL + as_pcl + PCL + uel
    assert ghost.jobs(whole) == [("pcl", whole)]                        # sam PCL – całość naraz
    assert ghost.jobs(as_ps + b"% bez znacznika\nshowpage\n" + uel)[0][0] == "ps"
    assert ghost.jobs(uel + b"@PJL RESET\r\n" + uel) == [("pcl", uel + b"@PJL RESET\r\n" + uel)]


@pytest.mark.parametrize("name", ["a.pdf", "a.dat"])
def test_old_pdf_header_is_still_pdf(tmp_path, name):
    p = tmp_path / name
    p.write_bytes(b"%!PS-Adobe-3.0 PDF-1.4\n1 0 obj\n")
    assert importers.detect(str(p)).id == "pdf"


@pytest.mark.parametrize("head, want", [
    (b"%%BoundingBox: 1 2 3 4", (1, 2, 3, 4)),
    (b"%%BoundingBox:0 0 10 10\r%%HiResBoundingBox: 0.5 0.5 9.5 9.5", (.5, .5, 9.5, 9.5)),
    (b"%%BoundingBox: (atend)\n%%EndComments\n" + b" " * 70000 + b"\n%%Trailer\n%%BoundingBox: 1 2 3 4\n", (1, 2, 3, 4)),
    (b"%%BoundingBox: (atend)\n", None), (b"", None), (b"%%BoundingBox: 5 5 5 9", None),
    (b"%%BoundingBox: a b c d", None), (b"%%BoundingBox: 0 0 nan 5", None), (b"%%BoundingBox: 0 0 1e99 5", None),
    (b"% %%BoundingBox: 1 2 3 4", None)], ids=range(10))
def test_bounding_box(head, want):
    assert ghost.bounding_box(b"%!PS-Adobe-3.0 EPSF-3.0\n" + head) == want


def test_with_box_rounds_outwards():
    out = ghost.with_box(b"%!x", (-0.5, 1.25, 9.1, 10))
    assert b"%%BoundingBox: -1 1 10 10\n%%HiResBoundingBox: -0.5000 1.2500 9.1000 10.0000\n" in out
    assert out.startswith(b"%!PS-Adobe-3.0 EPSF-3.0\n") and out.endswith(b"%!x")


def test_missing_library(tmp_path, monkeypatch):
    monkeypatch.setattr(ghost, "_lib", None)
    monkeypatch.setattr(ghost, "_library_path", lambda: (str(tmp_path / "brak.dll"), ""))
    assert not ghost.available()
    with pytest.raises(ConvertError) as e:
        ghost._library()
    assert e.value.code == "unsupported"


def test_changed_library_is_refused(tmp_path, monkeypatch):
    monkeypatch.setattr(ghost, "_lib", None)
    (tmp_path / "a.dll").write_bytes(b"MZ")
    monkeypatch.setattr(ghost, "_library_path", lambda: (str(tmp_path / "a.dll"), "0" * 64))
    with pytest.raises(ConvertError) as e:
        ghost._library()
    assert "suma" in e.value.detail


def test_portable_unpacks_once(tmp_path, monkeypatch):
    mod = types.ModuleType("spinacz.importers._gpdl")
    mod.DATA, mod.SHA256 = lzma.compress(b"biblioteka"), "ab"
    monkeypatch.setitem(sys.modules, "spinacz.importers._gpdl", mod)
    monkeypatch.setattr(importers, "_gpdl", mod, raising=False)
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path), raising=False)
    path, sha = ghost._library_path()
    assert open(path, "rb").read() == b"biblioteka" and sha == "ab" and os.listdir(tmp_path) == [ghost.DLL]
    mod.DATA = b"zle"
    assert ghost._library_path()[0] == path
    mod.DATA, mod.SHA256 = None, "cd"                      # wersja instalowana: plik obok programu
    assert ghost._library_path() == (path, "cd")


def test_stale_folders_are_removed(monkeypatch, tmp_path):
    monkeypatch.setattr(tempfile, "gettempdir", lambda: str(tmp_path))
    old, new = tmp_path / (ghost.TEMP_PREFIX + "1"), tmp_path / (ghost.TEMP_PREFIX + "2")
    old.mkdir(), new.mkdir(), (old / "x").write_bytes(b"x")
    os.utime(old, (1, 1))
    with ghost._workspace() as w:
        assert os.environ["TEMP"] == w and os.path.isdir(w) and not old.exists() and new.exists()
    assert not os.path.exists(w) and os.environ.get("TEMP") != w


# ---- zamiana --------------------------------------------------------------------------------

@needs_lib
def test_eps_keeps_colours_fonts_and_box(conv, tmp_path):
    done = go(conv, tmp_path, EPS + b"""0 1 1 0 setcmykcolor 120 220 50 50 rectfill 0.5 0 0 setrgbcolor 200 220 50 50 rectfill
        [/Separation /Gold /DeviceCMYK {dup 0.1 mul exch dup .3 mul exch .8 mul 0}] setcolorspace 1 setcolor
        120 300 50 50 rectfill 0 setgray /Helvetica findfont 12 scalefont setfont 200 300 moveto (Ala ma kota) show showpage
        %%EOF\n""")
    p = page(done)
    body, doc = p.read_contents(), p.parent
    assert p.rect == fitz.Rect(0, 0, 200, 200) and p.get_text().strip() == "Ala ma kota" and done.notes == ()
    assert b"0 1 1 0 k" in body and b"0.5 0 0 rg" in body and b" scn" in body
    assert "/Separation /Gold" in "".join(doc.xref_object(i) for i in range(1, doc.xref_length()))
    font = p.get_fonts()[0]
    assert "+Helvetica" in font[3] and len(doc.extract_font(font[0])[3]) > 500           # dołączona, podzbiór


@needs_lib
@pytest.mark.parametrize("data, size", [
    (EPS + RED, 200), (b"%!PS\n" + RED + b"showpage\n", 50),
    (b"%!PS-Adobe-3.0 EPSF-3.0\n%%BoundingBox: (atend)\n%%EndComments\n" + RED + b"showpage\n%%Trailer\n"
     b"%%BoundingBox: 120 220 170 270\n%%EOF\n", 50),
    (b"%!PS-Adobe-3.0 EPSF-3.0\n%%BoundingBox: -50 -50 50 50\n" + RED, 100),
    (b"%!PS-Adobe-2.0\r%%BoundingBox: 100 200 300 400\r" + RED, 200)])
def test_eps_page_is_the_bounding_box(conv, tmp_path, data, size):
    p = page(go(conv, tmp_path, data))
    assert abs(p.rect.width - size) < 0.2 and abs(p.rect.height - size) < 0.2


@needs_lib
def test_ps_keeps_all_pages_and_paper(conv, tmp_path):
    done = go(conv, tmp_path, b"%!PS\n<< /PageSize [300 400] >> setpagedevice\n" + (RED + b"showpage\n") * 3, "a.ps")
    d = fitz.open("pdf", done.pdf)
    assert d.page_count == 3 and d[2].rect == fitz.Rect(0, 0, 300, 400)
    assert d[0].get_pixmap().pixel(130, 150) == (255, 0, 0)


@needs_lib
def test_dos_eps_and_script_without_marker(conv, tmp_path):
    assert page(go(conv, tmp_path, dos_eps(EPS + RED))).get_pixmap().pixel(30, 170) == (255, 0, 0)
    assert page(go(conv, tmp_path, b"% opis\n" + RED + b"showpage", "b.ps")).rect.width > 500


@needs_lib
def test_jpeg_is_not_recompressed(conv, tmp_path):
    b = io.BytesIO()
    Image.effect_noise((64, 64), 60).convert("CMYK").save(b, "JPEG", quality=90)
    done = go(conv, tmp_path, EPS + b"""gsave 100 200 translate 200 200 scale /DeviceCMYK setcolorspace
        << /ImageType 1 /Width 64 /Height 64 /BitsPerComponent 8 /Decode [0 1 0 1 0 1 0 1] /ImageMatrix [64 0 0 -64 0 64]
        /DataSource currentfile /ASCIIHexDecode filter /DCTDecode filter >> image\n""" + b.getvalue().hex().encode()
              + b">\ngrestore showpage\n")
    p = page(done)
    im = p.get_images()[0]
    assert p.parent.xref_stream_raw(im[0]) == b.getvalue() and im[5] == "DeviceCMYK"


@needs_lib
def test_windows_fonts_and_substitution(conv, tmp_path):
    text = b"0 setgray /%s findfont 20 scalefont setfont 120 300 moveto (Tekst) show showpage\n"
    done = go(conv, tmp_path, EPS + text % b"ArialMT")
    font = page(done).get_fonts()[0]
    assert done.notes == () and "ArialMT" in font[3] and font[2] == "TrueType"
    assert go(conv, tmp_path, EPS + text % b"NieMaTakiejCzcionki").notes == ("fonts",)
    assert pdfcore.note_text("fonts")


@needs_lib
def test_pcl(conv, tmp_path):
    done = go(conv, tmp_path, PCL, "a.pcl")
    p = page(done)
    assert "Hello z PCL" in p.get_text() and "Courier" in p.get_text() and done.notes == ("fonts",)
    assert all("+" in f[3] for f in p.get_fonts())
    assert (abs(p.rect.width - 595) < 1) == ghost._a4()
    letter = go(conv, tmp_path, b"\x1bE\x1b&l2A\x1b(s1p14v0s0b4148TLetter\x0c\x1bE", "b.prn")
    assert abs(page(letter).rect.width - 612) < 1
    ps = go(conv, tmp_path, b"\x1b%-12345X@PJL ENTER LANGUAGE=POSTSCRIPT\r\n%!PS\n<< /PageSize [300 400] >> setpagedevice " + RED
            + b"showpage\x04\x1b%-12345X", "c.prn")
    assert page(ps).get_pixmap().pixel(130, 150) == (255, 0, 0)


@needs_lib
@pytest.mark.parametrize("code", [
    b"(C:/Windows/win.ini) (r) file", b"(@) (w) file", b"(//localhost/c$/Windows/win.ini) (r) file", b"(%pipe%cmd) (r) file",
    b"systemdict /SAFER false put", b"<< /OutputFile (@) >> setpagedevice", b"(C:/Windows/win.ini) run", b"(@) (a) file",
    b"(C:/Windows/zz.txt) deletefile", b"(C:/Windows/win.ini) (C:/Windows/w.ini) renamefile", b"(USERNAME) getenv"])
def test_eps_cannot_touch_the_computer(conv, tmp_path, code):
    target = tmp_path / "wynik.txt"
    with pytest.raises(ConvertError) as e:
        go(conv, tmp_path, EPS + code.replace(b"@", target.as_posix().encode()) + b" showpage\n")
    assert e.value.code == "damaged" and not target.exists()


@needs_lib
def test_eps_sees_no_files(conv, tmp_path):
    (tmp_path / "tajne.txt").write_bytes(b"x")
    done = go(conv, tmp_path, EPS + b"/Helvetica findfont 9 scalefont setfont 110 300 moveto (start ) show ("
              + tmp_path.as_posix().encode() + b"/*) {show} 256 string filenameforall showpage\n")
    assert page(done).get_text().strip() == "start"


@needs_lib
def test_pcl_printer_disk_commands_do_nothing(conv, tmp_path):
    root = os.path.splitdrive(os.getcwd())[0] + "/tmp/pjl0"
    before = os.path.exists(root)
    go(conv, tmp_path, b'\x1b%-12345X@PJL FSINIT VOLUME="0:"\r\n@PJL FSMKDIR NAME="0:\\x"\r\n'
       b'@PJL FSDOWNLOAD NAME="0:\\x.txt" SIZE=3\r\nabc\r\n@PJL ENTER LANGUAGE=PCL\r\n' + PCL + b"\x1b%-12345X", "a.pcl")
    assert os.path.exists(root) == before


@needs_lib
@pytest.mark.parametrize("name, data, code", [
    ("a.eps", EPS + b"nieznane showpage", "damaged"), ("a.eps", EPS + RED + b"(x showpage", "damaged"),
    ("a.eps", b"x" * 100, "unsupported"), ("a.prn", b"zwykly tekst", "unsupported"),
    ("a.pcl", b"\x1b@ESC/P drukarka", "unsupported"), ("a.ps", bytes(range(1, 256)) * 4, "unsupported")])
def test_bad_files(conv, tmp_path, name, data, code):
    with pytest.raises(ConvertError) as e:
        go(conv, tmp_path, data, name)
    assert e.value.code == code


HELLO = b"%!PS\n/Helvetica 12 selectfont 50 700 moveto (hello) show showpage\n"


@needs_lib
def test_every_job_is_converted(conv, tmp_path):
    uel = b"\x1b%-12345X"
    data = uel + b"@PJL ENTER LANGUAGE=PCL\r\n" + PCL + uel + b"@PJL ENTER LANGUAGE=POSTSCRIPT\r\n" + HELLO + uel
    doc = fitz.open("pdf", go(conv, tmp_path, data, "a.prn").pdf)
    text = [p.get_text() for p in doc]
    assert len(text) == 2 and "Hello z PCL" in text[0] and "hello" in text[1]


@needs_lib
@pytest.mark.parametrize("target", [b"(C:/x/pwned.txt)", b"(pwned.txt)", b"(%pipe%cmd)"])
def test_changed_output_device_spoils_nothing(tmp_path, target):
    """Plik, który przestawia urządzenie wyjściowe, nie psuje następnych i niczego nie zostawia."""
    service_ = service.ConvertService()
    try:
        try:
            go(service_, tmp_path, HELLO.replace(b"50 700", b"<</OutputFile " + target + b">> setpagedevice 50 700"))
        except ConvertError as exc:
            assert exc.code == "damaged"
        for _ in range(2):
            assert "hello" in page(go(service_, tmp_path, HELLO, "b.ps")).get_text()
        pid = service_._proc.pid
    finally:
        service_.close()
    assert not os.path.exists(ghost.temp_folder(pid)) and not (tmp_path / "pwned.txt").exists()


@needs_lib
@pytest.mark.parametrize("name", ["100%", "100%d", "ż 日本 (x)"])
def test_unusual_temp_folder(tmp_path, monkeypatch, name):
    folder = tmp_path / name
    folder.mkdir()
    for key in ("TEMP", "TMP", "TMPDIR"):
        monkeypatch.setenv(key, str(folder))
    monkeypatch.setattr(tempfile, "tempdir", None)
    service_ = service.ConvertService()
    try:
        assert "hello" in page(go(service_, tmp_path, HELLO, "a.ps")).get_text()
        assert "Hello" in page(go(service_, tmp_path, PCL, "a.pcl")).get_text()
    finally:
        service_.kill()
    assert os.listdir(folder) == []


@needs_lib
def test_endless_program_can_be_cancelled_and_leaves_nothing(tmp_path):
    s = service.ConvertService()
    p = tmp_path / "a.ps"
    p.write_bytes(b"%!PS\n{" + RED + b"showpage} loop")
    start = time.monotonic()
    pid = []

    def cancelled():
        pid[:] = [s._proc.pid]
        return time.monotonic() - start > 1.5
    with pytest.raises(service.ConvertCancelled):
        s.convert(str(p), importers.BY_ID["eps"], cancelled=cancelled)
    assert time.monotonic() - start < 4 and not os.path.exists(ghost.temp_folder(pid[0]))


@needs_lib
def test_many_files_in_one_process_and_unicode_path(conv, tmp_path):
    folder = tmp_path / "zażółć 测试"
    folder.mkdir()
    for i in range(25):
        assert page(go(conv, folder, EPS + RED, f"plik „{i}”.eps")).rect.width == 200
    assert not os.path.exists(ghost.temp_folder(conv._proc.pid))
    assert glob.glob(os.path.join(glob.escape(tempfile.gettempdir()), "_t*gs*")) == []


@needs_lib
def test_interpreter_never_runs_in_the_program(tmp_path):
    p = tmp_path / "a.eps"
    p.write_bytes(EPS + RED)
    src = pdfcore.open_source(str(p), 0)                  # bez przygotowanej zamiany
    assert src.page_count == 1 and src.fmt == "eps" and ghost._lib is None
    k32 = ctypes.WinDLL("kernel32")
    k32.GetModuleHandleW.restype = ctypes.c_void_p
    k32.GetModuleHandleW.argtypes = [ctypes.c_wchar_p]
    assert not k32.GetModuleHandleW(ghost.DLL)
