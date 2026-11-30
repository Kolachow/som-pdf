"""Szybki start: silnik PDF wczytywany leniwie, ikony tylko w potrzebnych skalach, ekran ładowania z pojawianiem się."""
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts"))

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _run(code: str) -> str:
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen")
    r = subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=env, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-3000:]
    return r.stdout.strip()


def test_window_modules_do_not_load_pymupdf():
    """Okno programu można zbudować bez PyMuPDF – wczytuje go dopiero app.py w tle albo pierwsze użycie."""
    out = _run("import sys; import spinacz.main_window, spinacz.pdfcore; print('pymupdf' in sys.modules)")
    assert out == "False"


def test_pymupdf_loads_on_first_use():
    out = _run("import sys; from spinacz import pdfcore\n"
               "d = pdfcore.fitz.open(); d.new_page(); print('pymupdf' in sys.modules, d.page_count,"
               " pdfcore.fitz is sys.modules['pymupdf'])")
    assert out == "True 1 True"


def test_preload_in_background():
    out = _run("import sys, time; from spinacz import app\n"
               "app._preload_pdf_engine()\n"
               "t = time.time()\n"
               "while 'pymupdf' not in sys.modules and time.time() - t < 30: time.sleep(0.01)\n"
               "from spinacz import pdfcore\n"
               "pdfcore.fitz.open().close(); print('pymupdf' in sys.modules)")
    assert out == "True"


def _qapp():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def _pump(ms: int) -> None:
    from PySide6.QtWidgets import QApplication
    end = time.monotonic() + ms / 1000
    while time.monotonic() < end:
        QApplication.processEvents()
        time.sleep(0.005)


def test_icons_rendered_for_screen_scales_only():
    _qapp()
    from spinacz import icons, theme
    dprs = icons._screen_dprs()
    assert 2.0 in dprs and dprs == tuple(sorted(dprs))
    ic = icons.icon("plus", theme.LIGHT)
    for dpr in dprs:
        pm = ic.pixmap(icons.icon_size(18), dpr)
        assert not pm.isNull() and abs(pm.devicePixelRatio() - dpr) < 0.01


def test_loading_screen_fades_in_and_out():
    _qapp()
    from PySide6.QtWidgets import QWidget

    from spinacz.splash import LoadingScreen
    s = LoadingScreen(fade_in=True)
    assert s.windowOpacity() == 0.0
    s.show()
    _pump(400)
    assert s.windowOpacity() > 0.95
    win = QWidget()
    win.show()
    s.finish(win)
    _pump(700)
    import shiboken6
    assert not shiboken6.isValid(s) or not s.isVisible()       # zamknięty i usunięty (deleteLater)
    win.close()


def test_boot_splash_detection(monkeypatch):
    from spinacz import app
    monkeypatch.delenv("_PYI_SPLASH_IPC", raising=False)
    assert app._boot_splash_active() is False
    monkeypatch.setenv("_PYI_SPLASH_IPC", "50001")
    assert app._boot_splash_active() is True
