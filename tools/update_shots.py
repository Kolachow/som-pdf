"""Zrzuty paska aktualizacji i okna ustawień (offscreen, bez sieci i bez prawdziwych ustawień).

    python tools/update_shots.py KOD KATALOG [--dark] [--width 1440] [--only nazwa,nazwa]
"""
from __future__ import annotations

import argparse
import datetime
import os
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("QT_QPA_FONTDIR", os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts"))
SAMPLES = os.path.join(ROOT, "tests", "samples")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("lang")
    ap.add_argument("out")
    ap.add_argument("--dark", action="store_true")
    ap.add_argument("--width", type=int, default=1440)
    ap.add_argument("--only", default="")
    a = ap.parse_args()
    a.out = os.path.abspath(a.out)
    os.makedirs(a.out, exist_ok=True)
    os.chdir(ROOT)
    os.environ["QT_QPA_PLATFORM"] = "offscreen:configfile=tools/offscreen_screen.json"

    from PySide6.QtCore import QSettings
    from PySide6.QtWidgets import QApplication
    QSettings.setDefaultFormat(QSettings.IniFormat)
    QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, tempfile.mkdtemp(prefix="som_shots_"))
    app = QApplication([sys.argv[0]])
    from spinacz import APP_ID, ORG_NAME, qtlang
    app.setApplicationName(APP_ID)
    app.setOrganizationName(ORG_NAME)
    app.setStyle("Fusion")
    qtlang.initial_language(a.lang)
    qtlang.apply_qt_language(app)
    from spinacz.app import _pick_font
    f = _pick_font()
    if f is not None:
        app.setFont(f)
    from spinacz.main_window import MainWindow
    from spinacz.update import controller as uc
    from spinacz.update.release import Release, Version
    from spinacz.update_ui import SettingsDialog

    win = MainWindow([], theme_override="dark" if a.dark else "light")
    win.resize(a.width, 820)
    win.show()

    def pump(ms: int = 250) -> None:
        end = time.monotonic() + ms / 1000
        while time.monotonic() < end:
            app.processEvents()
            time.sleep(0.01)

    win.add_files([os.path.join(SAMPLES, n) for n in ("raport_kwartalny.pdf", "umowa_najmu.pdf")])
    end = time.monotonic() + 20
    pump(300)
    while time.monotonic() < end and not win.render.is_idle():
        pump(50)
    win.toast.hide()
    c = win.updates
    r = Release(Version(1, 3, 0), "SoMPDF-Setup-1.3.0.exe", 34164039, "0" * 64, 17763, "2026-12-20")

    def save(w, name: str) -> None:
        if not a.only or name in a.only.split(","):
            pump()
            w.grab().save(os.path.join(a.out, f"{name}.png"))
            print("zapisano", name, f"{w.width()}x{w.height()}")

    def state(st, kind="installed", release=r, progress=(0, 0)):
        c.kind, c.release, c.progress, c.manual, c.dismissed = kind, release, progress, True, False
        c._set(st)
        pump(80)

    state(uc.AVAILABLE)
    save(win, "01_nowa_wersja")
    for st, name in ((uc.DOWNLOADING, "02_pobieranie"), (uc.SCHEDULED, "03_zaplanowana"), (uc.READY, "04_gotowa"),
                     (uc.DOWNLOAD_FAILED, "05_blad"), (uc.BAD_FILE, "06_zly_plik"), (uc.OTHER_WINDOWS, "07_inne_okna"),
                     (uc.LAUNCHING, "08_uruchamianie")):
        state(st, progress=(14600000, r.size))
        save(win.update_bar, name)
    state(uc.AVAILABLE, kind="portable")
    save(win.update_bar, "09_przenosna")

    win.settings.setValue(uc.KEY_LAST, datetime.datetime(2026, 11, 30, 13, 10, tzinfo=datetime.timezone.utc).isoformat())
    for st, name, kind in ((uc.UP_TO_DATE, "10_ust_najnowsza", "installed"), (uc.AVAILABLE, "11_ust_nowa", "installed"),
                           (uc.DOWNLOADING, "12_ust_pobieranie", "installed"), (uc.OFFLINE, "13_ust_offline", "installed"),
                           (uc.OFF, "14_ust_niepodpisana", "off"), (uc.UP_TO_DATE, "15_ust_przenosna", "portable")):
        state(st, kind=kind, progress=(14600000, r.size))
        d = SettingsDialog(c, win.theme, win)
        d.show()
        pump()
        d.adjustSize()
        save(d, name)
        d.close()
        d.deleteLater()
    win.mark_saved()
    win.close()
    pump(200)
    return 0


if __name__ == "__main__":
    sys.exit(main())
