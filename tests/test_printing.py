"""Drukowanie: rozmieszczenie stron, pasy obrazu, zadanie na atrapie drukarki, okno „Drukuj”, zakaz druku."""
import ctypes
import os
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import fitz
import pytest

from spinacz import pdfcore, printing
from spinacz.pdfcore import PageItem
from spinacz.printing import Caps, Device, Job, Paper, PrintCancelled, PrintError, Setup, Values, gdi, worker
from spinacz.printing.service import PrintService

A4 = Device(600, 600, 4760, 6816, 4960, 7016, 100, 100)     # margines 100 pikseli z każdej strony


# ------------------------------------------------------------- rozmieszczenie

def test_shrink_keeps_small_pages():
    p = printing.place(288, 288, A4, printing.SHRINK, True)
    assert (p.turned, p.scale, p.w, p.h) == (False, 1.0, 2400, 2400)
    assert p.x == (4760 - 2400) / 2 and p.y == (6816 - 2400) / 2


def test_shrink_and_fit_big_pages():
    for scale in (printing.SHRINK, printing.FIT):
        p = printing.place(595.2, 841.92, A4, scale, True)
        assert p.scale < 1 and p.w <= 4760 + 1e-6 and p.h <= 6816 + 1e-6
        assert p.h == pytest.approx(6816) or p.w == pytest.approx(4760)
    assert printing.place(100, 100, A4, printing.FIT, True).w == pytest.approx(4760)


def test_actual_size_is_centred_on_paper():
    p = printing.place(595.2, 841.92, A4, printing.ACTUAL, True)
    assert p.scale == 1.0 and p.x == pytest.approx(-100, abs=1) and p.y == pytest.approx(-100, abs=1)


def test_turned_page():
    p = printing.place(842, 595, A4, printing.FIT, True)
    assert p.turned and p.h > p.w
    assert not printing.place(842, 595, A4, printing.FIT, False).turned
    assert not printing.place(500, 500, A4, printing.FIT, True).turned


def test_different_resolutions_keep_proportions():
    dev = Device(600, 300, 4760, 3408, 4960, 3508, 100, 50)
    p = printing.place(200, 100, dev, printing.ACTUAL, False)
    assert p.w / 600 == pytest.approx(2 * p.h / 300)


@pytest.mark.parametrize("dpi,limit,out", [(600, 600, 1), (600, 300, 2), (720, 600, 1), (1200, 600, 2), (2400, 600, 4),
                                           (300, 600, 1), (203, 300, 1), (1440, 300, 5)])
def test_divisor(dpi, limit, out):
    assert printing.divisor(dpi, limit) == out


def test_sheets():
    assert [printing.sheets(n, True) for n in (0, 1, 2, 3, 22)] == [0, 1, 1, 2, 11]
    assert printing.sheets(3, False) == 3


# -------------------------------------------------------------------- pasy

def band(w, h, channels, ink=()):
    stride = w * channels
    data = bytearray(b"\xff" * stride * h)
    for x, y, color in ink:
        data[y * stride + x * channels:y * stride + (x + 1) * channels] = bytes(color)
    return bytes(data), stride


def test_white_is_skipped():
    data, stride = band(64, 50, 3)
    assert list(worker.pieces(data, 64, 50, stride, 3)) == []


def test_pieces_cover_all_ink():
    ink = [(5, 3, (1, 2, 3)), (60, 4, (9, 9, 9)), (33, 40, (0, 0, 255))]
    data, stride = band(64, 50, 3, ink)
    parts = list(worker.pieces(data, 64, 50, stride, 3))
    assert len(parts) == 2                                  # wiersze 3–4 i 40
    for x, y, _c in ink:
        assert any(px <= x < px + w and py <= y < py + h for px, py, w, h in parts)
    assert all(px % 4 == 0 for px, *_ in parts)


def test_near_rows_stay_together():
    data, stride = band(16, 30, 1, [(2, 1, (0,)), (2, 1 + worker.GAP, (0,))])
    assert len(list(worker.pieces(data, 16, 30, stride, 1))) == 1


def test_cut_turns_gray_colour_into_gray():
    data, stride = band(10, 3, 3, [(1, 1, (7, 7, 7))])
    part, gray = worker.cut(data, stride, 3, 0, 1, 5, 1)
    assert gray and part == bytes([255, 7, 255, 255, 255, 255, 255, 255])      # dopełnienie do 8
    data, stride = band(10, 3, 3, [(1, 1, (7, 8, 7))])
    part, gray = worker.cut(data, stride, 3, 0, 1, 5, 2)
    assert not gray and len(part) == 2 * 16 and part[3:6] == bytes([7, 8, 7])


# ------------------------------------------------------------------ DEVMODE

def devmode(extra=b"prywatne dane sterownika", **kw):
    d = gdi.DEVMODE()
    d.size, d.extra = ctypes.sizeof(gdi.DEVMODE), len(extra)
    return gdi.changed(bytes(d) + extra, kw)


def test_devmode_changes():
    dm = devmode(copies=3, collate=True, duplex=printing.LONG_EDGE, color=False, landscape=True, paper=8)
    v = gdi.values(dm)
    assert v == Values(3, True, 2, False, 8, True)
    assert dm.endswith(b"prywatne dane sterownika")
    assert gdi.values(gdi.changed(dm, {"landscape": False})).landscape is False
    assert gdi.values(devmode()) == Values()                # pola bez znacznika są pomijane
    with pytest.raises(ValueError):
        gdi.changed(dm, {"inne": 1})


# ------------------------------------------------------------------ zadanie

class Canvas:
    """Atrapa drukarki: kartki jako obrazy."""
    can_turn = True
    fail_on = None
    last = None

    def __init__(self, name, dm, title, output="", wide=None):
        self.name, self.dm, self.title, self.output = name, dm, title, output
        self.pages, self.state = [], "open"
        self.wide = gdi.values(dm).landscape
        self.device = self._dev()
        self.orient(wide)
        Canvas.last = self

    def _dev(self):
        return Device(72, 72, 842, 595, 842, 595, 0, 0) if self.wide else Device(72, 72, 595, 842, 595, 842, 0, 0)

    def orient(self, wide):
        if wide is not None and wide != self.wide:
            if not self.can_turn:
                return False
            self.wide = wide
            self.device = self._dev()
        return True

    def start_page(self):
        if self.fail_on == len(self.pages):
            raise PrintError("page", "atrapa")
        self.pages.append((self.device.width, self.device.height,
                           bytearray(b"\xff" * self.device.width * self.device.height * 3)))

    def end_page(self):
        pass

    def image(self, x, y, w, h, data, sw, sh, gray):
        pw, ph, buf = self.pages[-1]
        step = sw if gray else sw * 3
        step += -step % 4
        assert len(data) == step * sh and (w, h) == (sw, sh)
        for r in range(sh):
            if not 0 <= y + r < ph:
                continue
            row = data[r * step:r * step + (sw if gray else sw * 3)]
            if gray:
                row = bytes(v for v in row for _ in range(3))
            n = min(sw, pw - x)
            o = ((y + r) * pw + x) * 3
            buf[o:o + n * 3] = row[:n * 3]

    def finish(self):
        self.state = "finished"

    def abort(self):
        self.state = "aborted"

    def pixel(self, page, x, y):
        w, _h, buf = self.pages[page]
        b, g, r = buf[(y * w + x) * 3:(y * w + x) * 3 + 3]
        return r, g, b


def make_pdf(path, sizes):
    d = fitz.open()
    for i, (w, h) in enumerate(sizes):
        pg = d.new_page(width=w, height=h)
        pg.draw_rect(fitz.Rect(0, 0, 100, 50), color=None, fill=(1, 0, 0))         # lewy górny róg
        pg.draw_rect(fitz.Rect(w - 60, h - 60, w, h), color=None, fill=(0, 0, 1))  # prawy dolny róg
        pg.draw_rect(fitz.Rect(200, 200, 200 + 10 * (i + 1), 210), color=None, fill=(0, 0, 0))
    d.save(str(path))
    d.close()
    return str(path)


def run(path, canvas=Canvas, dm=None, **kw):
    steps = []
    job = Job(path, "atrapa", dm or devmode(), "tytuł", **{"dpi": 600, **kw})
    n = worker.print_job(job, lambda i, k: steps.append((i, k)), lambda: None, document=canvas)
    return n, Canvas.last, steps


def test_print_pages(tmp_path):
    n, c, steps = run(make_pdf(tmp_path / "a.pdf", [(595, 842), (842, 595)]))
    assert n == 2 and c.state == "finished" and steps[-1] == (2, 2)
    assert [p[:2] for p in c.pages] == [(595, 842), (842, 595)]        # orientacja dobrana do strony
    for i, (w, h) in enumerate([(595, 842), (842, 595)]):
        assert c.pixel(i, 20, 20) == (255, 0, 0) and c.pixel(i, w - 20, h - 20) == (0, 0, 255)
        assert c.pixel(i, w // 2, 20) == (255, 255, 255)


def test_turned_when_printer_keeps_orientation(tmp_path):
    class Fixed(Canvas):
        can_turn = False
    _n, c, _s = run(make_pdf(tmp_path / "a.pdf", [(595, 842), (842, 595)]), Fixed)
    assert [p[:2] for p in c.pages] == [(595, 842), (595, 842)]
    # obrót o 90° w lewo: lewy górny róg strony trafia w lewy dolny róg kartki
    assert c.pixel(1, 20, 842 - 20) == (255, 0, 0) and c.pixel(1, 595 - 20, 20) == (0, 0, 255)


def test_duplex_keeps_one_orientation_and_new_sheet_per_copy(tmp_path):
    path = make_pdf(tmp_path / "a.pdf", [(595, 842), (842, 595), (595, 842)])
    _n, c, _s = run(path, dm=devmode(duplex=printing.LONG_EDGE), copies=2)
    assert len(c.pages) == 7                                # 3 + pusta + 3
    assert {p[:2] for p in c.pages} == {(595, 842)}
    assert set(c.pages[3][2]) == {255}


def test_fixed_orientation(tmp_path):
    _n, c, _s = run(make_pdf(tmp_path / "a.pdf", [(595, 842)]), dm=devmode(landscape=True),
                    orientation=printing.LANDSCAPE)
    assert c.pages[0][:2] == (842, 595)
    left = (842 - 595 * 595 / 842) / 2
    assert c.pixel(0, int(left) + 10, 10) == (255, 0, 0)     # pomniejszona, nieobrócona


def test_natively_wide_paper(tmp_path):
    """Etykieta szeroka już przy orientacji pionowej: szeroka strona zostaje, wysoka obraca papier."""
    class Label(Canvas):
        turned = False

        def _dev(self):
            return Device(72, 72, 144, 288, 144, 288, 0, 0) if self.turned else Device(72, 72, 288, 144, 288, 144, 0, 0)

        def orient(self, wide):
            if wide is not None and self.device.wide != wide:
                self.turned = not self.turned
                self.device = self._dev()
            return True
    path = make_pdf(tmp_path / "a.pdf", [(288, 144), (144, 288)])
    _n, c, _s = run(path, Label)
    assert [p[:2] for p in c.pages] == [(288, 144), (144, 288)]
    assert c.pixel(0, 280, 140) == (0, 0, 255) and c.pixel(1, 140, 280) == (0, 0, 255)


class FakeGdi:
    """Sterownik, którego papier jest szeroki przy orientacji pionowej (native) i który umie albo nie umie go obrócić."""

    def __init__(self, native_wide, can_turn=True):
        self.native, self.can_turn, self.resets, self.landscape, self.begun = native_wide, can_turn, [], False, 0

    def CreateDCW(self, _d, _n, _o, dm):
        self.landscape = gdi.values(dm).landscape
        return 1

    def ResetDCW(self, _dc, dm):
        self.resets.append(gdi.values(dm).landscape)
        self.landscape = gdi.values(dm).landscape
        return 1

    def GetDeviceCaps(self, _dc, i):
        wide = self.native != (self.landscape and self.can_turn)
        w, h = (288, 144) if wide else (144, 288)
        return {88: 72, 90: 72, 8: w, 10: h, 110: w, 111: h, 112: 0, 113: 0}[i]

    def StartDocW(self, _dc, _info):
        self.begun += 1
        return 1

    def DeleteDC(self, _dc):
        return 1

    def AbortDoc(self, _dc):
        return 1


@pytest.mark.parametrize("native", [False, True])
def test_orientation_follows_real_paper(monkeypatch, native):
    g = FakeGdi(native)
    monkeypatch.setattr(gdi, "_gdi", g)
    d = gdi.Document("x", devmode(), "t", wide=True)
    assert d.device.wide is True and g.resets == ([] if native else [True]) and g.begun == 1
    assert d.orient(False) and d.device.wide is False and d.orient(None) and d.orient(False)
    assert len(g.resets) == (1 if native else 2)
    d.close()


def test_orientation_driver_refuses(monkeypatch):
    g = FakeGdi(False, can_turn=False)
    monkeypatch.setattr(gdi, "_gdi", g)
    d = gdi.Document("x", devmode(), "t")
    assert d.orient(True) is False and d.device.wide is False and g.resets == [True, False]     # przywrócona
    assert d.orient(True) is False and len(g.resets) == 2   # drugi raz nie próbuje
    assert d.orient(False)
    d.close()


def test_sides():
    s = printing.sides
    assert s(3, 2, True, False) == [0, 1, 2, 0, 1, 2] and s(3, 2, False, False) == [0, 0, 1, 1, 2, 2]
    assert s(3, 2, True, True) == [0, 1, 2, None, 0, 1, 2]
    assert s(3, 2, False, True) == [0, 1, 0, 1, 2, None, 2]
    assert s(2, 2, False, True) == [0, 1, 0, 1] and s(1, 3, True, True) == [0, None, 0, None, 0]
    for collate in (True, False):                           # tyle kartek, ile zapowiada okno
        assert printing.sheets(len(s(5, 3, collate, True)), True) == 3 * printing.sheets(5, True)


def test_duplex_without_collating(tmp_path):
    path = make_pdf(tmp_path / "a.pdf", [(595, 842)] * 3)
    n, c, steps = run(path, dm=devmode(duplex=printing.LONG_EDGE), copies=2, collate=False)
    got = [next((x for x in range(200, 300) if c.pixel(i, x, 205) != (0, 0, 0)), 0) - 200 for i in range(len(c.pages))]
    assert got == [10, 20, 10, 20, 30, 0, 30] and n == 6 and steps[-1] == (6, 6)


def test_square_paper_does_not_turn():
    dev = Device(300, 300, 900, 900, 900, 900, 0, 0)
    assert dev.wide is None and not printing.place(300, 200, dev, printing.FIT, True).turned


def test_scans_are_sent_in_their_own_resolution(tmp_path):
    import io

    from PIL import Image

    def png(w, h, mode="RGB"):
        b = io.BytesIO()
        Image.new(mode, (w, h), (200, 100, 50, 80)[:len(mode)]).save(b, "PNG")
        return b.getvalue()
    d = fitz.open()
    for size, mode, text, mask in (((833, 1166), "RGB", False, True), ((833, 1166), "RGB", True, False),
                                   ((2500, 3500), "RGB", False, False), ((833, 1166), "RGBA", False, False)):
        pg = d.new_page(width=200, height=280)              # 300 i 900 dpi
        pg.insert_image(pg.rect, stream=png(*size, mode))
        if mask:
            pg.insert_text((20, 50), "ocr", render_mode=3)
        if text:
            pg.insert_text((20, 50), "tekst")
    d.save(str(tmp_path / "a.pdf"))
    d.close()
    with fitz.open(str(tmp_path / "a.pdf")) as d:
        dpi = [worker.Page.scan_dpi(d, i) for i in range(4)]
    assert dpi[0] == pytest.approx(300, rel=0.01) and dpi[1] == 0 and dpi[2] == pytest.approx(900, rel=0.01) and dpi[3] == 0

    class Big(Canvas):
        steps = []

        def _dev(self):
            return Device(600, 600, 1667, 2334, 1667, 2334, 0, 0)

        def start_page(self):
            self.steps.append(set())
            self.pages.append((0, 0, b""))

        def image(self, x, y, w, h, data, sw, sh, gray):
            self.steps[-1].add(w // sw)
    run(str(tmp_path / "a.pdf"), Big)
    assert Big.steps == [{2}, {1}, {1}, {1}]


@pytest.mark.parametrize("collate,widths", [(True, [10, 20, 10, 20]), (False, [10, 10, 20, 20])], ids=range(2))
def test_copies_order(tmp_path, collate, widths):
    path = make_pdf(tmp_path / "a.pdf", [(595, 842), (595, 842)])
    _n, c, _s = run(path, copies=2, collate=collate)
    got = [next(x for x in range(200, 300) if c.pixel(i, x, 205) != (0, 0, 0)) - 200 for i in range(4)]
    assert got == widths


def test_gray(tmp_path):
    _n, c, _s = run(make_pdf(tmp_path / "a.pdf", [(595, 842)]), gray=True)
    r, g, b = c.pixel(0, 20, 20)
    assert r == g == b and 0 < r < 255


def test_lower_quality_divides_evenly(tmp_path):
    class Big(Canvas):
        seen = False

        def _dev(self):
            return Device(144, 144, 1190, 1684, 1190, 1684, 0, 0)

        def image(self, x, y, w, h, data, sw, sh, gray):
            assert (w, h) == (2 * sw, 2 * sh) and x % 2 == 0 and y % 2 == 0
            self.seen = True
    _n, c, _s = run(make_pdf(tmp_path / "a.pdf", [(595, 842)]), Big, dpi=72)
    assert c.seen


def test_error_and_cancel_abort(tmp_path):
    path = make_pdf(tmp_path / "a.pdf", [(595, 842)] * 3)

    class Bad(Canvas):
        fail_on = 1
    with pytest.raises(PrintError):
        run(path, Bad)
    assert Canvas.last.state == "aborted"

    def stop():
        raise PrintError("cancelled")
    with pytest.raises(PrintError) as e:
        worker.print_job(Job(path, "x", devmode()), lambda *a: None, stop, document=Canvas)
    assert e.value.code == "cancelled" and Canvas.last.state == "aborted"


def test_broken_file(tmp_path):
    bad = tmp_path / "a.pdf"
    bad.write_bytes(b"to nie jest PDF")
    with pytest.raises(PrintError) as e:
        run(str(bad))
    assert e.value.code == "file"


def test_screen_only_annotation_is_not_printed(tmp_path):
    d = fitz.open()
    pg = d.new_page()
    for x, flags in ((100, 4), (300, 0)):                   # 4 = Print
        a = pg.add_rect_annot(fitz.Rect(x, 100, x + 100, 200))
        a.set_colors(fill=(0, 0.5, 0), stroke=(0, 0.5, 0))
        a.set_flags(flags)
        a.update()
    path = str(tmp_path / "a.pdf")
    d.save(path)
    d.close()
    _n, c, _s = run(path)
    assert c.pixel(0, 150, 150) != (255, 255, 255) and c.pixel(0, 350, 150) == (255, 255, 255)


# ------------------------------------------------------------------- proces

@pytest.mark.skipif(sys.platform != "win32", reason="drukarki Windows")
def test_service_errors_and_restart():
    s = PrintService()
    try:
        assert isinstance(s.printers(), list)
        with pytest.raises(PrintError) as e:
            s.caps("drukarka, której nie ma 7f3a")
        assert e.value.code == "printer"
        proc = s._proc
        s._proc.terminate()
        s._proc.join(5)
        assert isinstance(s.printers(), list) and s._proc is not proc          # uruchomiony ponownie
    finally:
        s.close()
    assert s._proc is None


class _Conn:
    """Proces, który nigdy nie odpowiada."""

    def send(self, _m):
        pass

    def poll(self, t):
        time.sleep(min(t, 0.02))
        return False

    def close(self):
        pass


class _Proc:
    pid = 0

    def is_alive(self):
        return True

    def terminate(self):
        pass

    def join(self, _t):
        pass


def test_service_interrupt_and_timeout():
    import threading
    s = PrintService()
    s._start = lambda: None
    s._conn, s._proc = _Conn(), _Proc()
    threading.Timer(0.2, s.interrupt).start()
    with pytest.raises(PrintCancelled):
        s.caps("x")
    s._conn, s._proc = _Conn(), _Proc()
    with pytest.raises(PrintError) as e:
        s._ask(("caps", "x"), timeout=0.1)
    assert e.value.code == "printer"


def test_service_stale_query_is_dropped():
    s = PrintService()
    s._start = lambda: None
    s._conn, s._proc = _Conn(), _Proc()
    flag, begun = [False], time.monotonic()
    import threading
    threading.Timer(0.9, lambda: flag.__setitem__(0, True)).start()
    with pytest.raises(PrintCancelled):
        s.setup("x", None, {}, lambda: flag[0])
    assert time.monotonic() - begun < 5 and s._proc is None
    s._start = lambda: pytest.fail("zbędne polecenie nie powinno ruszyć")
    with pytest.raises(PrintCancelled):
        s.caps("x", lambda: True)


@pytest.mark.skipif(sys.platform != "win32", reason="zadania Windows")
def test_programs_started_by_helper_survive_it():
    """Program pocztowy uruchomiony przez proces pomocniczy nie ginie razem z SoM PDF."""
    import ctypes.wintypes as wt
    import multiprocessing

    from spinacz import render
    ctx = multiprocessing.get_context("spawn")
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.OpenProcess.restype = wt.HANDLE
    for spare in (True, False):
        a, b = ctx.Pipe()
        p = ctx.Process(target=_starts_program, args=(b,), daemon=True)
        p.start()
        render._bind_to_job(p, spare_children=spare)
        a.send("start")
        assert a.poll(20)
        pid = a.recv()
        h = wt.HANDLE(k32.OpenProcess(0x101000 | 1, False, pid))    # SYNCHRONIZE | QUERY_LIMITED | TERMINATE
        inside = wt.BOOL()
        assert k32.IsProcessInJob(h, wt.HANDLE(render._JOBS[spare]), ctypes.byref(inside))
        k32.TerminateProcess(h, 0)
        k32.CloseHandle(h)
        p.terminate()
        p.join(5)
        assert bool(inside.value) is not spare


def _starts_program(conn):
    import subprocess
    conn.recv()
    q = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"], creationflags=0x08000000)
    conn.send(q.pid)
    time.sleep(60)


# --------------------------------------------------------------------- okno

@pytest.fixture(scope="module")
def app():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def base_devmode():
    return devmode(paper=9, color=True, duplex=1, copies=1)


class FakeService:
    fail = ""
    caps_ = Caps(True, True, 99, True, (Paper(9, "A4", 2100, 2970), Paper(8, "A3", 2970, 4200)))

    def __init__(self, names=(("Pierwsza", True), ("Druga", False))):
        self.names, self.calls, self.interrupted = list(names), [], 0

    def printers(self):
        return self.names

    def caps(self, name, stale=None):
        if name == "Zepsuta":
            raise PrintError("printer")
        return self.caps_

    def setup(self, name, dm=None, changes=None, stale=None):
        if self.fail:
            raise PrintError(self.fail)
        self.calls.append((name, dm, dict(changes or {})))
        out = gdi.changed(dm or base_devmode(), changes or {})
        return Setup(out, gdi.values(out), A4)

    def interrupt(self):
        self.interrupted += 1


@pytest.fixture
def dialog(app):
    from spinacz import i18n
    i18n.set_language("pl")
    from spinacz.print_dialog import PrintDialog
    from spinacz.render import RenderService
    from spinacz.theme import LIGHT
    made, render = [], RenderService()

    def make(n=5, service=None, **kw):
        items = [PageItem.make(1, i) for i in range(n)]
        d = PrintDialog(service or FakeService(), render, LIGHT, items, lambda it: (595.0, 842.0), **kw)
        made.append(d)
        end = time.monotonic() + 5
        while time.monotonic() < end and d.devmode is None and (not d._busy_text or d._busy_text.endswith("…")):
            app.processEvents()
            time.sleep(0.01)
        return d
    yield make
    for d in made:
        d.done(0)
        d.deleteLater()
    from PySide6.QtCore import QEvent
    app.sendPostedEvents(None, QEvent.DeferredDelete)
    render.shutdown()


def test_dialog_defaults(dialog):
    d = dialog(selected=[1, 2], current=1)
    assert d.printer.currentText() == "Pierwsza (domyślna)"
    assert d.ok.isEnabled() and d.total.text() == "5 stron · 5 kartek"
    d._accept()
    p = d.plan
    assert len(p.items) == 5 and p.scale == printing.SHRINK and p.orientation == printing.AUTO and not p.gray
    assert p.copies == 1 and p.changes["copies"] == 1 and p.dpi == 600 and not p.to_file


def test_remembered_printer(dialog):
    assert dialog(remembered={"printer": "Druga"}).printer.currentData() == "Druga"
    assert dialog(remembered={"printer": "usunięta"}).printer.currentData() == "Pierwsza"


def test_dialog_ranges(dialog):
    d = dialog(n=10, selected=[2, 4], current=5)
    d.radios["selected"].setChecked(True)
    assert d.rows() == [2, 4] and d.total.text().startswith("2 strony")
    d.radios["current"].setChecked(True)
    assert d.rows() == [5]
    d.range.setText("1-3, 7")
    assert d.radios["range"].isChecked() and d.rows() == [0, 1, 2, 6] and d.ok.isEnabled()
    d.range.setText("8-20")
    assert d.rows() is None and not d.ok.isEnabled() and d.message.text() and d.message.objectName() == "ErrorText"
    d._accept()
    assert d.plan is None
    d.range.setText("")
    assert not d.ok.isEnabled() and not d.range_error
    d.radios["all"].setChecked(True)
    assert d.ok.isEnabled()


def test_hidden_choices(dialog):
    d = dialog(n=3, selected=[1], current=1)
    assert d.radios["current"].isHidden() and not d.radios["selected"].isHidden()   # to ta sama strona
    d = dialog(n=3, current=-1)
    assert d.radios["current"].isHidden() and d.radios["selected"].isHidden()
    d = dialog(n=3, selected=[0, 2], only_selected=True)
    assert d.radios["selected"].isChecked() and d.rows() == [0, 2]


def test_copies_by_printer_or_program(dialog):
    d = dialog()
    d.copies.setValue(4)
    assert d.total.text() == "5 stron · 20 kartek" and d.collate.isEnabled()
    assert d._copy_changes() == ({"copies": 4, "collate": True}, 1)
    d.copies.setValue(200)                                  # więcej, niż drukarka potrafi sama
    assert d._copy_changes() == ({"copies": 1}, 200)


def test_duplex_colour_and_remembered(dialog):
    d = dialog(n=5, remembered={"duplex": 2, "gray": True, "dpi": 300, "scale": printing.FIT})
    assert d.duplex.currentData() == 2 and d.color.currentData() is False and d.total.text() == "5 stron · 3 kartki"
    d._accept()
    assert d.plan.gray and d.plan.dpi == 300 and d.plan.scale == printing.FIT and d.plan.changes["duplex"] == 2
    assert d.settings()["gray"] is True and d.settings()["duplex"] == 2


class SimpleService(FakeService):
    caps_ = Caps(False, False, 1, False, (), True)


def test_simple_printer(dialog):
    d = dialog(service=SimpleService(), remembered={"duplex": 2})
    assert d.duplex.isHidden() and not d.color.isEnabled() and "Zapisz PDF" in d.message.text()
    assert d.settings()["duplex"] == 2                       # ustawienie innej drukarki zostaje
    d.copies.setValue(2)
    d._accept()
    assert d.plan.to_file and d.plan.copies == 2 and "duplex" not in d.plan.changes


def test_no_printers_and_broken_printer(dialog):
    d = dialog(service=FakeService([]))
    assert not d.ok.isEnabled() and "Brak drukarek" in d.message.text()
    d = dialog(service=FakeService([("Zepsuta", True)]))
    assert not d.ok.isEnabled() and "Zepsuta" in d.message.text()


def test_cancel_does_not_wait_for_printer(dialog):
    s = FakeService()
    d = dialog(service=s)
    d.reject()
    assert s.interrupted


def test_paper_change_asks_driver(dialog, app):
    s = FakeService()
    d = dialog(service=s)
    d.paper.setCurrentIndex(1)
    end = time.monotonic() + 3
    while time.monotonic() < end and not any(c[2].get("paper") == 8 for c in s.calls):
        app.processEvents()
        time.sleep(0.01)
    assert any(c[2].get("paper") == 8 for c in s.calls)


def spin(app, cond, timeout=5):
    end = time.monotonic() + timeout
    while not cond() and time.monotonic() < end:
        app.processEvents()
        time.sleep(0.01)
    assert cond()


class CustomPaper(FakeService):
    """Domyślny papier własny: numer 256, którego sterownik nie wymienia na liście albo wymienia bez wymiarów."""

    def setup(self, name, dm=None, changes=None, stale=None):
        s = super().setup(name, dm or devmode(paper=256), changes)
        if s.values.paper != 256:
            return s
        return Setup(s.devmode, s.values, Device(300, 300, 1181, 1772, 1181, 1772, 0, 0))


@pytest.mark.parametrize("listed", [False, True])
def test_custom_paper_stays(dialog, app, listed):
    s = CustomPaper()
    s.caps_ = Caps(True, True, 99, True, (Paper(9, "A4", 2100, 2970),
                                          *([Paper(256, "Definiowany", 2100, 2970)] if listed else [])))
    d = dialog(service=s)
    assert d.paper.currentData() == 256
    assert d.paper.currentText() == ("Definiowany" if listed else "Własny (100 × 150 mm)")
    assert "paper" not in d._changes()                      # numer papieru wyzerowałby wymiary
    d.paper.setCurrentIndex(d.paper.findData(9))
    assert d._changes()["paper"] == 9
    spin(app, lambda: d._values.paper == 9)
    assert "paper" not in d._changes()                      # już jest w DEVMODE
    d.paper.setCurrentIndex(d.paper.findData(256))
    spin(app, lambda: d._values.paper == 256)


def test_failed_paper_change_keeps_working(dialog, app):
    s = FakeService()
    d = dialog(service=s)
    s.fail = "printer"
    d.paper.setCurrentIndex(d.paper.findData(8))
    spin(app, lambda: d._fail_text)
    assert "niedostępna" in d.message.text() and d.message.objectName() == "ErrorText"
    assert d.paper.currentData() == 9                       # poprzedni papier
    assert all(w.isEnabled() for w in (d.paper, d.duplex, d.color, d.more, d.ok))
    s.fail = ""
    d.paper.setCurrentIndex(d.paper.findData(8))
    spin(app, lambda: d._values.paper == 8)
    assert not d.message.text()


def test_list_of_printers_fails(dialog):
    class NoSpooler(FakeService):
        def printers(self):
            raise PrintError("printer", "EnumPrinters 1722")
    d = dialog(service=NoSpooler())
    assert d.message.text() == "Nie udało się odczytać listy drukarek." and not d.ok.isEnabled()

    class Odd(FakeService):
        def caps(self, name, stale=None):
            raise KeyError("x")
    d = dialog(service=Odd())
    assert d.message.text() and not d.ok.isEnabled()


def test_dead_printer_does_not_hold_next_one(dialog, app):
    class Slow(FakeService):
        def caps(self, name, stale=None):
            end = time.monotonic() + 3
            while name == "Druga" and time.monotonic() < end:
                if stale():
                    raise PrintCancelled()
                time.sleep(0.01)
            return super().caps(name)
    d = dialog(service=Slow())
    d.printer.setCurrentIndex(1)                            # nie odpowiada
    spin(app, lambda: d._busy_text)
    begun = time.monotonic()
    d.printer.setCurrentIndex(0)
    spin(app, d.ok.isEnabled)
    assert time.monotonic() - begun < 2 and not d.message.text()


def test_tab_key_does_not_change_pages(dialog, app):
    from PySide6.QtCore import QEvent, Qt
    from PySide6.QtGui import QFocusEvent
    d = dialog()
    app.sendEvent(d.range, QFocusEvent(QEvent.FocusIn, Qt.TabFocusReason))
    assert d.radios["all"].isChecked() and d.ok.isEnabled()
    app.sendEvent(d.range, QFocusEvent(QEvent.FocusIn, Qt.MouseFocusReason))
    assert d.radios["range"].isChecked()


def test_wheel_over_form_changes_nothing(dialog, app):
    from PySide6.QtCore import QPoint, QPointF, Qt
    from PySide6.QtGui import QWheelEvent
    d = dialog()
    for w in (d.scale, d.quality, d.paper, d.copies):
        before = w.currentIndex() if hasattr(w, "currentIndex") else w.value()
        app.sendEvent(w, QWheelEvent(QPointF(5, 5), QPointF(5, 5), QPoint(0, 0), QPoint(0, -120), Qt.NoButton,
                                     Qt.NoModifier, Qt.NoScrollPhase, False))
        assert (w.currentIndex() if hasattr(w, "currentIndex") else w.value()) == before


def test_fits_small_screen(dialog):
    d = dialog()
    assert d.minimumSizeHint().height() <= 460 and d.minimumSizeHint().width() <= 880


def test_names_for_screen_readers(dialog):
    from PySide6.QtGui import QAccessible
    d = dialog()
    for w in (d.printer, d.copies, d.range, d.paper, d.orientation, d.scale, d.duplex, d.color, d.quality, d.prev, d.next):
        assert QAccessible.queryAccessibleInterface(w).text(QAccessible.Name)


def test_mono_printer_keeps_colour_choice_of_others(dialog):
    assert dialog(service=SimpleService(), remembered={"gray": True}).settings()["gray"] is True
    assert dialog(service=SimpleService()).settings()["gray"] is False


class Driver(FakeService):
    """Okno sterownika zmieniające wybrane pola."""
    chosen = {}

    def properties(self, name, dm, hwnd):
        if self.chosen is None:
            return None
        out = gdi.changed(dm, self.chosen)
        v = gdi.values(out)
        return Setup(out, v, A4 if not v.landscape else Device(600, 600, 6816, 4760, 7016, 4960, 100, 100))


def test_driver_window(dialog, app):
    s = Driver()
    d = dialog(service=s)
    d._properties()
    spin(app, d.isEnabled)
    assert d.orientation.currentData() == printing.AUTO     # bez zmian w oknie sterownika
    s.chosen = {"landscape": True, "duplex": 3, "copies": 4, "collate": False}
    d._properties()
    spin(app, d.isEnabled)
    assert d.orientation.currentData() == printing.LANDSCAPE and d.duplex.currentData() == 3
    assert d.copies.value() == 4 and not d.collate.isChecked() and "Pierwsza" in d.devmodes
    s.chosen = None                                         # Anuluj
    d._properties()
    spin(app, d.isEnabled)
    assert d.copies.value() == 4 and d.orientation.currentData() == printing.LANDSCAPE


# ------------------------------------------------------------ zakaz drukowania

def restricted(path, perm):
    d = fitz.open()
    d.new_page()
    d.save(str(path), encryption=fitz.PDF_ENCRYPT_AES_256, owner_pw="wlasciciel", user_pw="", permissions=perm)
    d.close()
    return pdfcore.open_source(str(path), 1)


def test_print_permission(tmp_path):
    src = restricted(tmp_path / "a.pdf", fitz.PDF_PERM_COPY)
    assert not pdfcore.print_allowed(src)
    assert not pdfcore.is_owner_password(src, "inne") and not pdfcore.is_owner_password(src, "")
    assert pdfcore.is_owner_password(src, "wlasciciel")
    assert src.doc[0].get_pixmap().width > 0                # otwarty dokument działa dalej
    src.close()
    src = restricted(tmp_path / "b.pdf", fitz.PDF_PERM_PRINT)
    assert pdfcore.print_allowed(src)
    src.close()
    src = pdfcore.open_source(make_pdf(tmp_path / "c.pdf", [(300, 300)]), 3)
    assert pdfcore.print_allowed(src)
    src.close()


# --------------------------------------------------------- z głównego okna

@pytest.fixture
def win(app, tmp_path, monkeypatch):
    from PySide6.QtCore import QEvent, QSettings
    from spinacz import i18n
    monkeypatch.setenv(i18n.ENV_VAR, "pl")
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "lokalne"))
    i18n.set_language("pl")
    QSettings.setDefaultFormat(QSettings.IniFormat)
    QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, str(tmp_path / "ustawienia"))
    from spinacz import main_window
    w = main_window.MainWindow([], theme_override="light")
    w.show()
    yield w
    w.mark_saved()
    w.close()
    for _ in range(20):
        app.processEvents()
        time.sleep(0.01)
    w.deleteLater()
    app.sendPostedEvents(None, QEvent.DeferredDelete)       # bez pętli zdarzeń samo się nie usunie
    QSettings.setDefaultFormat(QSettings.NativeFormat)


def wait(app, w, timeout=15):
    end = time.monotonic() + timeout
    while w._busy and time.monotonic() < end:
        app.processEvents()
        time.sleep(0.01)
    assert not w._busy


class FakePrinter(FakeService):
    def __init__(self, error=None, names=None):
        super().__init__(names or (("Pierwsza", True),))
        self.error, self.jobs, self.closed = error, [], 0

    def print(self, job, progress=None, cancelled=None):
        with fitz.open(job.path) as d:
            self.jobs.append((job, d.page_count))
        if self.error:
            raise self.error
        return self.jobs[-1][1]

    def close(self):
        self.closed += 1

    def _drop(self):
        pass


@pytest.fixture
def auto(monkeypatch):
    """Okno „Drukuj”, które od razu drukuje wybrany zakres."""
    from PySide6.QtWidgets import QApplication, QDialog
    from spinacz import print_dialog
    choice = {"range": "", "accept": True}

    class Auto(print_dialog.PrintDialog):
        def exec(self):
            choice["seen"] = self
            end = time.monotonic() + 10
            while self.devmode is None and time.monotonic() < end:
                QApplication.processEvents()
                time.sleep(0.005)
            choice["hidden"] = self.radios["selected"].isHidden()
            if not choice["accept"]:
                self.reject()
                return QDialog.Rejected
            if choice["range"]:
                self.range.setText(choice["range"])
            self._accept()
            return QDialog.Accepted
    monkeypatch.setattr(print_dialog, "PrintDialog", Auto)
    return choice


def test_print_from_window(app, win, auto, tmp_path):
    from spinacz import sharing
    assert not win.btn_print.isEnabled() and not win.btn_share.isEnabled()
    win.add_files([make_pdf(tmp_path / "raport.pdf", [(595, 842)] * 4)])
    assert win.btn_print.isEnabled() and win.btn_share.isEnabled()
    p = win.outputs.printer = FakePrinter()
    auto["range"] = "2-3"
    win.outputs.print_document()
    wait(app, win)
    job, pages = p.jobs[0]
    assert pages == 2 and job.printer == "Pierwsza" and job.title == "raport_nowy"
    assert "Wysłano do drukarki „Pierwsza” · 2 strony" in win.toast.text.text()
    assert os.listdir(sharing.base_folder()) == []          # nic nie zostaje na dysku
    assert win.settings.value("print/printer") == "Pierwsza"
    auto["range"] = ""
    win.outputs.print_document()
    wait(app, win)
    assert p.jobs[1][0].title == "raport" and p.jobs[1][1] == 4


def test_print_selected_and_source(app, win, auto, tmp_path):
    win.add_files([make_pdf(tmp_path / "a.pdf", [(595, 842)] * 4), make_pdf(tmp_path / "b.pdf", [(595, 842)] * 2)])
    p = win.outputs.printer = FakePrinter()
    win.comp_grid.select_rows([0, 5], 0)
    win.outputs.print_selected()
    wait(app, win)
    assert p.jobs[0][1] == 2 and not auto["hidden"]
    win.outputs.print_source(win.ws.order[1])
    wait(app, win)
    assert p.jobs[1][1] == 2 and p.jobs[1][0].title == "b" and auto["hidden"]


def test_print_errors(app, win, auto, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    shown = []
    monkeypatch.setattr(QMessageBox, "critical", lambda *a, **k: shown.append(a[2]))
    win.add_files([make_pdf(tmp_path / "a.pdf", [(595, 842)])])
    win.outputs.printer = FakePrinter(PrintError("start"))
    win.outputs.print_document()
    wait(app, win)
    assert shown == ["Drukarka „Pierwsza” nie przyjęła wydruku."]
    win.outputs.printer = FakePrinter(PrintCancelled())
    win.outputs.print_document()
    wait(app, win)
    assert len(shown) == 1 and win.toast.text.text() == "Anulowano."
    auto["accept"] = False
    p = win.outputs.printer = FakePrinter()
    win.outputs.print_document()
    assert not win._busy and not p.jobs
    end = time.monotonic() + 3
    while not p.closed and time.monotonic() < end:
        time.sleep(0.01)
    assert p.closed


def test_empty_document(win, auto):
    win.outputs.print_document()
    assert "pusty" in win.toast.text.text() and "seen" not in auto


def test_restricted_file_needs_owner_password(app, win, auto, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QInputDialog
    restricted(tmp_path / "a.pdf", fitz.PDF_PERM_COPY).close()
    win.add_files([str(tmp_path / "a.pdf")])
    p = win.outputs.printer = FakePrinter()
    asked, answers = [], [("złe", True), ("", False)]
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: (asked.append(a[2]), answers.pop(0))[1])
    win.outputs.print_document()
    assert len(asked) == 2 and "nie pozwala" in asked[0] and "To nie jest" in asked[1] and not p.jobs
    answers[:] = [("wlasciciel", True)]
    win.outputs.print_document()
    wait(app, win)
    assert len(p.jobs) == 1
    win.outputs.print_document()                            # drugi raz bez pytania
    wait(app, win)
    assert len(p.jobs) == 2 and len(asked) == 3


def test_print_to_file_asks_for_name(app, win, auto, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QFileDialog
    win.add_files([make_pdf(tmp_path / "raport.pdf", [(595, 842)])])
    p = win.outputs.printer = FakePrinter(names=[("Microsoft Print to PDF", True)])
    p.caps_ = Caps(False, True, 1, False, (Paper(9, "A4", 2100, 2970),), True)
    asked = []
    out = {"path": ""}
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a, **k: (asked.append(a[2]), (out["path"], ""))[1])
    win.outputs.print_document()
    assert os.path.basename(asked[0]) == "raport.pdf" and not p.jobs and not win._busy
    out["path"] = str(tmp_path / "wydruk")
    win.outputs.print_document()
    wait(app, win)
    assert p.jobs[0][0].output == str(tmp_path / "wydruk.pdf") and "wydruk.pdf" in win.toast.text.text()


def test_shortcut_listed_and_bound(win):
    from PySide6.QtGui import QKeySequence
    from spinacz.widgets import SHORTCUTS
    assert win.a_print.shortcut() == QKeySequence("Ctrl+P")
    assert any(("Ctrl+P",) == caps for _s, _n, rows in SHORTCUTS for caps, _d in rows)
