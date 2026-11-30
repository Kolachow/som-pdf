"""Zrzuty interfejsu w wybranym języku (bez okien na pulpicie – platforma offscreen).

    python tools/i18n_shots.py KOD KATALOG [--only nazwa,nazwa]

Tworzy PNG: 01_empty, 02_files, 03_comp_menu, 04_file_menu, 05_lang_menu, 06_split, 07_shortcuts,
08_preview, 09_close_unsaved, 10_narrow, 11_dark, 12_toast. Ustawienia programu idą do tymczasowego pliku INI
(prawdziwe ustawienia użytkownika nie są ruszane).
"""
from __future__ import annotations

import argparse
import os
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("QT_QPA_FONTDIR", os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts"))

SAMPLES = os.path.join(ROOT, "tests", "samples")
SAMPLE_FILES = ["raport_kwartalny.pdf", "umowa_najmu.pdf", "faktura_2026_10.pdf", "prezentacja.pdf"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("lang")
    ap.add_argument("out")
    ap.add_argument("--only", default="")
    a = ap.parse_args()
    a.out = os.path.abspath(a.out)
    os.makedirs(a.out, exist_ok=True)
    # wirtualny ekran wielkości typowego monitora (domyślny offscreen ma 800×800 i ściska okna dialogowe);
    # ścieżka względna, bo Qt dzieli argumenty platformy po „:” (litera dysku by je rozbiła)
    os.chdir(ROOT)
    if os.environ.get("QT_QPA_PLATFORM", "offscreen") == "offscreen":
        os.environ["QT_QPA_PLATFORM"] = "offscreen:configfile=tools/offscreen_screen.json"
    only = {s.strip() for s in a.only.split(",") if s.strip()}

    from PySide6.QtCore import QSettings, QTimer
    from PySide6.QtWidgets import QApplication, QMenu

    QSettings.setDefaultFormat(QSettings.IniFormat)
    QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, tempfile.mkdtemp(prefix="spinacz_shots_"))

    app = QApplication([sys.argv[0]])
    from spinacz import APP_ID, APP_NAME, ORG_NAME, qtlang
    app.setApplicationName(APP_ID)
    app.setApplicationDisplayName(APP_NAME)
    app.setOrganizationName(ORG_NAME)
    app.setStyle("Fusion")
    qtlang.initial_language(a.lang)
    qtlang.apply_qt_language(app)
    from spinacz.app import _pick_font
    f = _pick_font()
    if f is not None:
        app.setFont(f)
    from spinacz.main_window import MainWindow

    win = MainWindow([], theme_override="light")
    win.resize(1440, 880)
    win.show()

    def pump(ms: int = 300) -> None:
        end = time.monotonic() + ms / 1000
        while time.monotonic() < end:
            app.processEvents()
            time.sleep(0.01)

    def idle(timeout: float = 30.0) -> None:
        end = time.monotonic() + timeout
        pump(200)
        while time.monotonic() < end:
            app.processEvents()
            if win.render.is_idle() and not getattr(win, "_busy", False):
                break
            time.sleep(0.03)
        pump(250)

    def want(name: str) -> bool:
        return not only or name in only

    def save(widget, name: str) -> None:
        if want(name):
            widget.grab().save(os.path.join(a.out, f"{name}.png"))
            print("zapisano", name)

    def grab_modal(name: str, delay: int = 700, accept: bool = False) -> None:
        """Zrzut okna modalnego otwieranego zaraz potem (exec) i jego zamknięcie."""
        def shot():
            w = QApplication.activeModalWidget()
            if w is None:
                for t in QApplication.topLevelWidgets():
                    if t.isVisible() and t is not win and t.isWindow() and not isinstance(t, QMenu):
                        w = t
            if w is not None:
                save(w, name)
                if hasattr(w, "reject") and not accept:
                    w.reject()
                else:
                    w.close()
        QTimer.singleShot(delay, shot)

    def grab_menu(menu: QMenu, name: str, pos) -> None:
        menu.popup(pos)
        pump(250)
        save(menu, name)
        menu.hide()

    idle()
    save(win, "01_empty")

    win.add_files([os.path.join(SAMPLES, n) for n in SAMPLE_FILES])
    idle()
    win.comp_grid.selectAll()
    idle(5)
    save(win, "02_files")

    # menu podręczne dokumentu i listy plików: exec() blokuje – zrzut i zamknięcie z timera
    def grab_popup(name: str, delay: int = 400) -> None:
        def shot():
            w = QApplication.activePopupWidget()
            if w is not None:
                save(w, name)
                w.close()
        QTimer.singleShot(delay, shot)

    if want("03_comp_menu"):
        grab_popup("03_comp_menu")
        rect = win.comp_grid.visualRect(win.comp_model.index(0, 0))
        win._comp_menu(rect.center())
    if want("04_file_menu"):
        win.file_list.setCurrentRow(0)
        grab_popup("04_file_menu")
        r = win.file_list.visualItemRect(win.file_list.item(0))
        win._file_menu(r.center())

    btn = getattr(win, "btn_lang", None)
    if btn is not None and btn.menu() is not None:
        grab_menu(btn.menu(), "05_lang_menu", btn.mapToGlobal(btn.rect().bottomLeft()))

    if want("06_split"):
        grab_modal("06_split", 900)
        win.split_document()
        pump(300)
    if want("07_shortcuts"):
        grab_modal("07_shortcuts")
        win.show_shortcuts()
        pump(300)
    if want("08_preview"):
        win._open_large_preview("comp", 0)
        idle()
        dlg = win._preview_dialog
        if dlg is not None:
            save(dlg, "08_preview")
            dlg.close()
            pump(200)
    if want("09_close_unsaved"):
        grab_modal("09_close_unsaved")
        win.close()                     # niezapisany dokument → pytanie (zamykamy je „Anuluj”)
        pump(300)
    if want("12_toast"):
        win.delete_selected()          # komunikat z „Cofnij”
        pump(350)
        save(win, "12_toast")
        win.ws.undo.undo()
        idle(5)
    if want("10_narrow"):
        win.resize(1000, 680)
        idle(5)
        save(win, "10_narrow")
        win.resize(1440, 880)
        idle(5)
    if want("11_dark"):
        win.apply_theme(__import__("spinacz.theme", fromlist=["DARK"]).DARK, save=False)
        idle(5)
        save(win, "11_dark")

    win.mark_saved()
    win.close()
    pump(200)
    return 0


if __name__ == "__main__":
    sys.exit(main())
