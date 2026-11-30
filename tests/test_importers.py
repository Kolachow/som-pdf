"""Zamiana plików na PDF: rozpoznawanie formatu, proces pomocniczy, limit czasu, przerywanie, awarie."""
import io
import os
import subprocess
import sys
import time

import pymupdf as fitz
import pytest
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from spinacz import importers, pdfcore  # noqa: E402
from spinacz.importers import ConvertError, Format, service, worker  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@pytest.fixture
def conv():
    s = service.ConvertService()
    yield s
    s.kill()


def image(path, fmt=None, size=(60, 40), color=(200, 30, 40), **kw):
    Image.new("RGB", size, color).save(path, fmt, **kw)
    return str(path)


def test_registry_is_light():
    code = ("import sys; import spinacz.importers, spinacz.importers.service; "
            "print([m for m in ('pymupdf', 'PIL', 'PySide6') if m in sys.modules])")
    r = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, timeout=60)
    assert r.stdout.strip() == "[]", r.stderr


def test_extensions_are_consistent():
    assert pdfcore.SUPPORTED_EXTS == set(importers.BY_EXT) and ".pdf" not in importers.IMAGE_EXTS
    assert all(f"*{e}" in importers.PATTERNS.split() for e in importers.BY_EXT)
    iss = open(os.path.join(ROOT, "installer", "SoMPDF.iss"), encoding="utf-8-sig").read()
    for e in importers.BY_EXT:
        assert f'#emit Ext("{e[1:]}")' in iss, e


@pytest.mark.parametrize("ext, fmt, want", [("png", "PNG", "png"), ("jpg", "JPEG", "jpeg"), ("bmp", "BMP", "bmp"),
                                            ("gif", "GIF", "gif"), ("tif", "TIFF", "tiff"), ("png", "JPEG", "jpeg")])
def test_detect_by_content(tmp_path, ext, fmt, want):
    p = image(tmp_path / f"a.{ext}", fmt)
    assert importers.detect(p).id == want


def test_detect_pdf_and_unknown(tmp_path):
    d = fitz.open()
    d.new_page()
    d.save(str(tmp_path / "a.jpg"))                       # PDF z rozszerzeniem zdjęcia
    assert importers.detect(str(tmp_path / "a.jpg")).id == "pdf"
    src = pdfcore.open_source(str(tmp_path / "a.jpg"), 0)
    assert src.page_count == 1 and not src.is_image
    (tmp_path / "x.png").write_bytes(b"to nie jest obraz")
    assert importers.detect(str(tmp_path / "x.png")).id == "png"
    (tmp_path / "x.txt").write_bytes(b"tekst")
    assert importers.detect(str(tmp_path / "x.txt")) is None
    assert importers.detect(str(tmp_path / "nie ma.bmp")).id == "bmp"


def test_worker_process(tmp_path, conv):
    ticks = []
    p = image(tmp_path / "a.png")
    done = conv.convert(p, importers.detect(p), lambda: ticks.append(1))
    doc = fitz.open("pdf", done.pdf)
    assert doc.page_count == 1 and doc[0].get_pixmap().pixel(5, 5) == (200, 30, 40) and ticks
    pid = conv._proc.pid
    (tmp_path / "zly.png").write_bytes(b"\x89PNG\r\n\x1a\n" + b"\0" * 50)
    with pytest.raises(ConvertError) as e:
        conv.convert(str(tmp_path / "zly.png"), importers.BY_ID["png"])
    assert e.value.code == "damaged"
    assert conv.convert(p, importers.detect(p)) and conv._proc.pid == pid      # ten sam proces, dalej działa


def test_cancel_and_timeout(tmp_path, conv):
    p = image(tmp_path / "a.png")
    big = str(tmp_path / "duzy.bmp")
    Image.frombytes("RGB", (5000, 4000), os.urandom(60_000_000)).save(big)
    fmt = importers.detect(p)
    conv.convert(p, fmt)
    proc = conv._proc
    t = time.monotonic()
    with pytest.raises(service.ConvertCancelled):
        conv.convert(big, importers.detect(big), cancelled=lambda: True)
    assert time.monotonic() - t < 1
    proc.join(5)
    assert not proc.is_alive()
    with pytest.raises(ConvertError) as e:
        conv.convert(big, Format("bmp", fmt.exts, fmt.sniff, fmt.handler, timeout=-1))
    assert e.value.code == "timeout"
    assert conv.convert(p, fmt).pdf.startswith(b"%PDF")    # po przerwaniu działa od nowa


def test_crashed_worker(tmp_path, conv):
    p = image(tmp_path / "a.png")
    fmt = importers.detect(p)
    conv.convert(p, fmt)
    conv._proc.terminate()
    conv._proc.join(5)
    assert conv.convert(p, fmt).pdf.startswith(b"%PDF")    # nowy proces


def test_crash_message(tmp_path):
    for code in ("damaged", "crashed", "cokolwiek"):
        assert "a.png" in str(pdfcore.convert_error(ConvertError(code), "a.png"))
    assert ".pdf" in str(pdfcore.convert_error(ConvertError("damaged"), "a.pdf"))


def test_memory_limit():
    code = ("from spinacz.importers import worker\n"
            "print(worker.limit_memory(400 * 1024 * 1024))\n"
            "try:\n    b = bytearray(900 * 1024 * 1024)\n    print('jest')\n"
            "except MemoryError:\n    print('limit')")
    r = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, timeout=60)
    assert r.stdout.split() == ["True", "limit"], r.stderr


def test_same_result_as_in_place(tmp_path, conv):
    """Wynik procesu pomocniczego i zamiany na miejscu jest taki sam (obraz i rozmiar strony)."""
    files = [image(tmp_path / "a.png", dpi=(300, 300), size=(900, 600)), image(tmp_path / "b.jpg", quality=90),
             image(tmp_path / "c.gif"), image(tmp_path / "d.bmp")]
    frames = [Image.new("RGB", (80, 50), c) for c in ("red", "green", "blue")]
    frames[0].save(tmp_path / "e.tif", save_all=True, append_images=frames[1:], dpi=(100, 100))
    files.append(str(tmp_path / "e.tif"))
    for p in files:
        a = fitz.open("pdf", conv.convert(p, importers.detect(p)).pdf)
        b = pdfcore.open_source(p, 0).doc
        assert a.page_count == b.page_count == (3 if p.endswith(".tif") else 1)
        for i in range(a.page_count):
            assert a[i].rect == b[i].rect and a[i].get_pixmap().samples == b[i].get_pixmap().samples
    assert fitz.open("pdf", conv.convert(files[0], importers.detect(files[0])).pdf)[0].rect.width == pytest.approx(216)


def test_jpeg_bytes_kept(tmp_path, conv):
    p = image(tmp_path / "foto.jpg", size=(320, 200), quality=80)
    raw = open(p, "rb").read()
    d = fitz.open("pdf", conv.convert(p, importers.detect(p)).pdf)
    assert d.extract_image(d[0].get_images()[0][0])["image"] == raw
    buf = io.BytesIO()
    ex = Image.Exif()
    ex[0x0112] = 6
    Image.open(p).save(buf, "JPEG", quality=80, exif=ex)
    (tmp_path / "obrot.jpg").write_bytes(buf.getvalue())
    q = str(tmp_path / "obrot.jpg")
    d = fitz.open("pdf", conv.convert(q, importers.detect(q)).pdf)
    assert d[0].rect.width < d[0].rect.height


def test_worker_main_loop(tmp_path):
    """Protokół: błędy wracają jako kody, „quit” kończy pętlę."""
    import multiprocessing
    import threading
    a, b = multiprocessing.Pipe()
    t = threading.Thread(target=worker.worker_main, args=(b,))
    worker_limit, worker.limit_memory = worker.limit_memory, lambda size: True
    try:
        t.start()
        a.send(("convert", image(tmp_path / "a.png"), "png"))
        assert a.recv()[0] == "ok"
        a.send(("convert", str(tmp_path / "brak.png"), "png"))
        assert a.recv()[:2] == ("error", "damaged")
        a.send(("quit",))
        t.join(5)
        assert not t.is_alive()
    finally:
        worker.limit_memory = worker_limit


# ---------------------------------------------------------------- okno programu

@pytest.fixture
def win(tmp_path, monkeypatch):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import QSettings
    from PySide6.QtWidgets import QApplication, QMessageBox
    app = QApplication.instance() or QApplication([])
    from spinacz import i18n
    monkeypatch.setenv(i18n.ENV_VAR, "pl")
    i18n.set_language("pl")
    QSettings.setDefaultFormat(QSettings.IniFormat)
    QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, str(tmp_path / "ustawienia"))
    from spinacz import main_window
    shown = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: shown.append(a[2]))
    w = main_window.MainWindow([], theme_override="light")
    w.warnings = shown
    w.show()
    yield w
    w.mark_saved()
    w.close()
    for _ in range(20):
        app.processEvents()
        time.sleep(0.01)
    w.deleteLater()
    QSettings.setDefaultFormat(QSettings.NativeFormat)


def test_add_images_in_window(win, tmp_path):
    win.add_files([image(tmp_path / "a.png"), image(tmp_path / "b.jpg")])
    assert len(win.ws.order) == 2 and len(win.ws.items) == 2 and not win.warnings
    assert win._converter._proc is None                    # proces pomocniczy zwolniony


def test_cancel_adding_in_window(win, tmp_path):
    from PySide6.QtCore import QTimer
    big = str(tmp_path / "duzy.bmp")
    Image.frombytes("RGB", (5000, 4000), os.urandom(60_000_000)).save(big)
    timer = QTimer()
    timer.timeout.connect(lambda: win.overlay.cancel.click() if win.overlay.isVisible() and win._converter._proc else None)
    timer.start(40)
    t = time.monotonic()
    win.add_files([big, image(tmp_path / "a.png")])
    timer.stop()
    assert time.monotonic() - t < 3 and not win.ws.order and not win.warnings and not win._busy
    win.add_files([image(tmp_path / "c.png")])             # następne dodawanie działa normalnie
    assert len(win.ws.order) == 1


def test_cancel_for_image_with_other_extension(win, tmp_path, monkeypatch):
    """Okno z „Anuluj” pokazuje się przy każdej dłuższej zamianie, nie tylko według rozszerzenia."""
    from PySide6.QtCore import QTimer

    from spinacz import main_window
    monkeypatch.setattr(main_window, "OVERLAY_DELAY", 0.1)
    Image.frombytes("RGB", (5000, 4000), os.urandom(60_000_000)).save(tmp_path / "duzy.bmp")
    os.rename(tmp_path / "duzy.bmp", tmp_path / "duzy.pdf")
    monkeypatch.setattr(main_window, "BIG_FILE", 1 << 40)
    shown = []
    timer = QTimer()
    timer.timeout.connect(lambda: win.overlay.isVisible() and (shown.append(win.overlay.detail.text()), win.overlay.cancel.click()))
    timer.start(40)
    win.add_files([str(tmp_path / "duzy.pdf")])
    timer.stop()
    assert shown and "duzy.pdf" in shown[0] and not win.ws.order and not win.warnings
    assert not win.overlay.isVisible() and not win._busy


def test_broken_and_missing_files_in_window(win, tmp_path):
    (tmp_path / "zly.png").write_bytes(b"\x89PNG\r\n\x1a\n" + b"\0" * 50)
    (tmp_path / "zly.pdf").write_bytes(b"\x89PNG\r\n\x1a\n" + b"\0" * 50)
    (tmp_path / "pusty.bmp").write_bytes(b"")
    win.add_files([str(tmp_path / "zly.png"), str(tmp_path / "zly.pdf"), str(tmp_path / "pusty.bmp"),
                   str(tmp_path / "brak.tif"), image(tmp_path / "ok.png")])
    assert len(win.ws.order) == 1 and len(win.warnings) == 1
    for part in ("zly.png", "jest uszkodzonym obrazem", "jest pusty", "Nie znaleziono pliku"):
        assert part in win.warnings[0]


def test_notes_in_window(win, tmp_path):
    frames = [Image.new("RGB", (60, 40), c) for c in ((200, 30, 40), (0, 0, 255))]
    frames[0].save(tmp_path / "a.gif", save_all=True, append_images=frames[1:])
    frames[0].save(tmp_path / "b.webp", save_all=True, append_images=frames[1:])
    win.add_files([str(tmp_path / "a.gif")])
    assert "Dodano tylko pierwszą klatkę animacji." in win.toast.text.text() and win.toast._kind == "warn"
    win.add_files([str(tmp_path / "b.webp"), image(tmp_path / "c.png")])
    assert win.toast.text.text().endswith("\nb.webp: Dodano tylko pierwszą klatkę animacji.")
    tips = [win.file_list.itemWidget(win.file_list.item(i)).toolTip() for i in range(win.file_list.count())]
    assert ["klatkę" in t for t in tips] == [True, True, False]
    frames[0].save(tmp_path / "e.webp", save_all=True, append_images=frames[1:])
    frames[0].save(tmp_path / "f.gif", save_all=True, append_images=frames[1:])
    win.add_files([str(tmp_path / "e.webp"), str(tmp_path / "f.gif")])
    assert "Uwagi do plików" in win.toast.text.text() and "klatkę" not in win.toast.text.text()
    win.add_files([image(tmp_path / "d.png")])
    assert win.toast._kind == "ok" and "\n" not in win.toast.text.text()


def test_every_error_and_note_has_text():
    src = "".join(open(os.path.join(ROOT, "spinacz", "importers", n), encoding="utf-8").read()
                  for n in os.listdir(os.path.join(ROOT, "spinacz", "importers")) if n.endswith(".py"))
    import re
    for code in re.findall(r'ConvertError\("(\w+)"', src):
        assert pdfcore.convert_error(ConvertError(code), "a.psd").args[0]
        assert code == "damaged" or code in pdfcore._CONVERT_ERRORS, code
    for code in re.findall(r'notes\.append\("(\w+)"', src):
        assert pdfcore.note_text(code)


def test_file_dialog_filter(win, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QFileDialog
    seen = []
    monkeypatch.setattr(QFileDialog, "getOpenFileNames",
                        lambda *a, **k: (seen.append((a, k)), ([image(tmp_path / "a.pcx")], ""))[1])
    win.open_files()
    (a, k), = seen
    assert all(p in a[3] for p in ("*.webp", "*.avif", "*.psd", "*.pcx")) and k["options"] == QFileDialog.HideNameFilterDetails
    assert len(win.ws.order) == 1
