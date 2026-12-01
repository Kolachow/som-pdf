"""Proces drukujący (uruchamia go service.PrintService). Bez Qt.

Protokół (krotki przez multiprocessing.Pipe):
  → ("printers",)                          ← ("ok", [(nazwa, domyślna), …])
  → ("caps", nazwa)                        ← ("ok", Caps)
  → ("setup", nazwa, devmode|None, zmiany[, hwnd, okno])   ← ("ok", Setup|None)
  → ("print", Job)                         ← ("progress", strona, stron)* a na końcu ("ok", stron)
       w trakcie: → ("cancel",)            ← ("error", "cancelled", "")
  błąd                                     ← ("error", kod, opis)
  → ("quit",)
"""
from __future__ import annotations

from . import AUTO, LANDSCAPE, Job, PrintError, divisor, lies, place, sides

MEMORY_LIMIT = 3 * 1024 ** 3
BAND = 16 * 1024 * 1024                                     # ile bajtów obrazu naraz
GAP = 8                                                     # tyle białych wierszy nie rozdziela fragmentów
MAX_LINES = 4096
WHITE = b"\xff"
SCAN_DPI = 300                                              # skany o niedużej rozdzielczości nie potrzebują więcej


def _dpi_aware() -> None:
    """Okno sterownika ostre na ekranach o dużej rozdzielczości."""
    try:
        import ctypes
        ctypes.WinDLL("user32").SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    except Exception:
        pass


def pieces(data: bytes, width: int, height: int, stride: int, channels: int):
    """Niebiałe fragmenty pasa: (kolumna, wiersz, szerokość, wysokość) – białe tło nie obciąża kolejki wydruku."""
    white = WHITE * stride
    view = memoryview(data)
    start = last = -1
    for y in range(height + 1):
        ink = y < height and view[y * stride:(y + 1) * stride] != white
        if ink and start < 0:
            start = y
        if start >= 0 and not ink and (y == height or y - last > GAP):
            rows = [bytes(view[r * stride:(r + 1) * stride]) for r in range(start, last + 1)]
            left = min(stride - len(r.lstrip(WHITE)) for r in rows) // channels
            left -= left % 4
            right = min(width, -(-max(len(r.rstrip(WHITE)) for r in rows) // channels))
            if right > left:
                yield left, start, right - left, last + 1 - start
            start = -1
        if ink:
            last = y


def cut(data: bytes, stride: int, channels: int, x: int, y: int, w: int, h: int) -> "tuple[bytes, bool]":
    """Fragment pasa z wierszami dopełnionymi do 4 bajtów; kolor zamieniony na szarość, gdy to nic nie zmienia."""
    rows = [data[(y + r) * stride + x * channels:(y + r) * stride + (x + w) * channels] for r in range(h)]
    gray = channels == 1
    if channels == 3 and all(r[0::3] == r[1::3] == r[2::3] for r in rows):
        rows, gray = [r[0::3] for r in rows], True
    pad = WHITE * (-len(rows[0]) % 4)
    return pad.join(rows) + pad, gray


class Page:
    """Strona gotowa do rysowania pasami."""

    def __init__(self, doc, pno: int, gray: bool) -> None:
        from pymupdf import mupdf
        self.mupdf = mupdf
        page = doc.load_page(pno)
        self.width, self.height = page.rect.width, page.rect.height
        self.gray = gray
        self.list = mupdf.fz_new_display_list(mupdf.FzRect(0, 0, self.width, self.height))
        dev = mupdf.fz_new_list_device(self.list)
        # „Print”: adnotacje i warstwy przeznaczone do druku
        mupdf.pdf_run_page_with_usage(mupdf.pdf_page_from_fz_page(page.this), dev, mupdf.FzMatrix(), "Print",
                                      mupdf.FzCookie())
        mupdf.fz_close_device(dev)

    @staticmethod
    def scan_dpi(doc, pno: int) -> float:
        """Rozdzielczość obrazu, gdy strona to sam obraz (skan, zdjęcie; niewidoczny tekst z OCR pomijany); inaczej 0."""
        page = doc.load_page(pno)
        kinds = {row[0] for row in page.get_bboxlog()}
        if "fill-image" not in kinds or not kinds <= {"fill-image", "ignore-text"}:
            return 0
        out = 0.0
        for info in page.get_image_info():
            if info.get("has-mask"):                        # maska bywa dokładniejsza niż obraz
                return 0
            a, b, c, d, _e, _f = info["transform"]
            across, down = (a * a + b * b) ** 0.5, (c * c + d * d) ** 0.5
            if across > 0 and down > 0:
                out = max(out, info["width"] / across * 72, info["height"] / down * 72)
        return out

    def band(self, matrix, x0: int, y0: int, x1: int, y1: int):
        """(bajty, długość wiersza, kanały)"""
        m = self.mupdf
        space = m.fz_device_gray() if self.gray else m.fz_device_bgr()
        pix = m.fz_new_pixmap_with_bbox(space, m.FzIrect(x0, y0, x1, y1), m.FzSeparations(), 0)
        m.fz_clear_pixmap_with_value(pix, 255)
        dev = m.fz_new_draw_device(m.FzMatrix(), pix)
        m.fz_run_display_list(self.list, dev, matrix, m.FzRect(x0, y0, x1, y1), m.FzCookie())
        m.fz_close_device(dev)
        return bytes(m.fz_pixmap_samples_memoryview(pix)), m.fz_pixmap_stride(pix), m.fz_pixmap_components(pix)

    def matrix(self, spot, kx: int, ky: int):
        """Ze strony (punkty) na piksele obrazu: pole spot w pikselach drukarki podzielonych przez kx, ky."""
        m = self.mupdf
        w, h = (self.height, self.width) if spot.turned else (self.width, self.height)
        sx, sy = spot.w / w / kx, spot.h / h / ky
        tx, ty = spot.x / kx, spot.y / ky
        if spot.turned:                                     # o 90° w lewo: (x, y) → (y, szerokość − x)
            return m.FzMatrix(0, -sy, sx, 0, tx, ty + self.width * sy)
        return m.FzMatrix(sx, 0, 0, sy, tx, ty)


def draw(page: Page, target, spot, dpi: int, stop) -> None:
    """Rysuje stronę na otwartej kartce (target – gdi.Document albo atrapa w testach)."""
    dev = target.device
    kx, ky = divisor(dev.dpi_x, dpi), divisor(dev.dpi_y, dpi)
    matrix = page.matrix(spot, kx, ky)
    x0, y0 = max(0, int(spot.x // kx)), max(0, int(spot.y // ky))
    x1 = min(-(-dev.width // kx), int((spot.x + spot.w) // kx) + 1)
    y1 = min(-(-dev.height // ky), int((spot.y + spot.h) // ky) + 1)
    if x1 <= x0 or y1 <= y0:
        return
    lines = max(64, min(MAX_LINES, BAND // ((x1 - x0) * 3)))
    for top in range(y0, y1, lines):
        stop()
        bottom = min(y1, top + lines)
        data, stride, channels = page.band(matrix, x0, top, x1, bottom)
        for x, y, w, h in pieces(data, x1 - x0, bottom - top, stride, channels):
            part, gray = cut(data, stride, channels, x, y, w, h)
            target.image((x0 + x) * kx, (top + y) * ky, w * kx, h * ky, part, w, h, gray)


def print_job(job: Job, progress, stop, document=None) -> int:
    """Drukuje; zwraca liczbę stron. document – atrapa zamiast drukarki (testy)."""
    import pymupdf as fitz

    from . import gdi
    try:
        doc = fitz.open(job.path, filetype="pdf")
        count = doc.page_count
        boxes = [doc.load_page(i).rect for i in range(count)]
    except Exception as exc:
        raise PrintError("file", repr(exc))
    if not count:
        raise PrintError("file", "0")
    wide = [lies(r.width, r.height) for r in boxes]
    duplex = gdi.values(job.devmode).duplex != 1
    order = sides(count, job.copies, job.collate, duplex)
    total = sum(p is not None for p in order)
    first = wide[0] if job.orientation == AUTO else job.orientation == LANDSCAPE
    target = (document or gdi.Document)(job.printer, job.devmode, job.title, job.output, first)
    try:
        done = 0
        for pno in order:
            stop()
            progress(done, total)
            if pno is None:                                 # następny komplet zaczyna się na nowej kartce
                target.start_page()
                target.end_page()
                continue
            # kartki drukowane dwustronnie mają jedną orientację – inna strona jest obracana na papierze
            turn = job.orientation == AUTO and (duplex or not target.orient(wide[pno]))
            page = Page(doc, pno, job.gray)
            spot = place(page.width, page.height, target.device, job.scale, turn)
            dpi = job.dpi
            if dpi > SCAN_DPI and 0 < Page.scan_dpi(doc, pno) <= SCAN_DPI * 1.1 * spot.scale:
                dpi = SCAN_DPI                              # cztery razy mniej danych w kolejce, obraz ten sam
            target.start_page()
            draw(page, target, spot, dpi, stop)
            target.end_page()
            del page
            done += 1
        progress(total, total)
        target.finish()
    except BaseException:
        target.abort()
        raise
    finally:
        doc.close()
    return total


def worker_main(conn) -> None:
    from ..importers.worker import limit_memory
    limit_memory(MEMORY_LIMIT, spare_children=True)
    _dpi_aware()
    from . import gdi

    def stop() -> None:
        if conn.poll(0) and conn.recv()[0] == "cancel":
            raise PrintError("cancelled")

    def progress(i: int, n: int) -> None:
        conn.send(("progress", i, n))

    while True:
        try:
            msg = conn.recv()
        except (EOFError, OSError):
            break
        if msg[0] == "quit":
            break
        if msg[0] == "cancel":                              # spóźnione – zadanie już się skończyło
            continue
        try:
            if msg[0] == "printers":
                reply = ("ok", gdi.printers())
            elif msg[0] == "caps":
                reply = ("ok", gdi.caps(msg[1]))
            elif msg[0] == "setup":
                reply = ("ok", gdi.setup(*msg[1:]))
            elif msg[0] == "print":
                import pymupdf as fitz
                fitz.TOOLS.mupdf_display_errors(False)
                fitz.TOOLS.mupdf_display_warnings(False)
                reply = ("ok", print_job(msg[1], progress, stop))
            else:
                reply = ("error", "page", msg[0])
        except PrintError as exc:
            reply = ("error", exc.code, exc.detail)
        except MemoryError:
            reply = ("error", "page", "memory")
        except Exception as exc:
            reply = ("error", "page", repr(exc))
        try:
            conn.send(reply)
        except (EOFError, OSError):
            break
