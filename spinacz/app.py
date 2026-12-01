"""Uruchamianie aplikacji."""
from __future__ import annotations

import argparse
import datetime
import os
import re
import sys
import traceback

from . import APP_ID, LEGACY_APP_ID, ORG_NAME, __version__, i18n
from .i18n import tr

_GUI_ACTIVE = {"on": False}   # czy wolno pokazywać okna błędów (tylko gdy działa pętla zdarzeń)


def _log_dir() -> str:
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    d = os.path.join(base, APP_ID)
    os.makedirs(d, exist_ok=True)
    return d


def _install_excepthook() -> None:
    def hook(exc_type, exc, tb):
        text = "".join(traceback.format_exception(exc_type, exc, tb))
        try:
            with open(os.path.join(_log_dir(), "bledy.log"), "a", encoding="utf-8") as fh:
                fh.write(f"\n--- {datetime.datetime.now():%Y-%m-%d %H:%M:%S} ---\n{text}")
        except Exception:
            pass
        try:
            if sys.__stderr__:
                sys.__stderr__.write(text)
        except Exception:
            pass
        if not _GUI_ACTIVE["on"]:
            return
        try:
            from PySide6.QtWidgets import QApplication, QMessageBox
            if QApplication.instance() is not None and not QApplication.closingDown():
                QMessageBox.critical(None, tr("Błąd"),
                                     tr("Wystąpił nieoczekiwany błąd:\n\n{error}\n\n"
                                        "Szczegóły zapisano w pliku:\n{path}",
                                        error=exc, path=os.path.join(_log_dir(), "bledy.log")))
        except Exception:
            pass
    sys.excepthook = hook


def _pick_font():
    from PySide6.QtGui import QFont, QFontDatabase
    fams = set(QFontDatabase.families())
    for name in ("Segoe UI Variable Text", "Segoe UI", "Inter", "Noto Sans", "Arial"):
        if name in fams:
            f = QFont(name)
            f.setPointSizeF(10)
            f.setHintingPreference(QFont.PreferNoHinting if "Variable" in name else QFont.PreferDefaultHinting)
            return f
    return None


_MEI_RE = re.compile(r"^_MEI([0-9a-f]{8})\d*(?:\.old)?$", re.I)


def _pid_alive(pid: int) -> bool:
    """Czy proces o danym PID działa (brak dostępu też oznacza, że istnieje)."""
    import ctypes
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.OpenProcess.restype = ctypes.c_void_p
    h = k32.OpenProcess(0x1000, False, pid)            # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return ctypes.get_last_error() == 5
    try:
        code = ctypes.c_ulong()
        return bool(k32.GetExitCodeProcess(ctypes.c_void_p(h), ctypes.byref(code))) and code.value == 259
    finally:
        k32.CloseHandle(ctypes.c_void_p(h))


def _folder_in_use(d: str) -> bool:
    """Załadowana biblioteka Pythona nie da się otworzyć do zapisu – folder jest używany."""
    dll = os.path.join(d, f"python{sys.version_info[0]}{sys.version_info[1]}.dll")
    try:
        with open(dll, "r+b"):
            return False
    except FileNotFoundError:
        return False
    except OSError:
        return True


def _sweep_runtime_leftovers() -> None:
    """Usuwa foldery rozpakowania pozostałe po przerwanych uruchomieniach (tylko we własnym folderze
    i w folderze programu sprzed zmiany nazwy). Folder innego, działającego okna programu nigdy nie jest
    ruszany: jego bootloader (PID zapisany w nazwie folderu) żyje albo biblioteka Pythona w środku jest
    załadowana."""
    meipass = getattr(sys, "_MEIPASS", None)
    if not getattr(sys, "frozen", False) or not meipass or sys.platform != "win32":
        return
    base = os.path.dirname(meipass)
    if os.path.basename(base).lower() != "runtime" or os.path.basename(os.path.dirname(base)).lower() != APP_ID.lower():
        return
    _sweep_dir(base, meipass)
    # poprzednia nazwa programu (%LOCALAPPDATA%/SpinaczPDF/runtime) – pusty folder też znika
    legacy = os.path.join(os.path.dirname(os.path.dirname(base)), LEGACY_APP_ID, "runtime")
    if os.path.isdir(legacy):
        _sweep_dir(legacy, meipass)
        try:
            os.rmdir(legacy)
        except OSError:
            pass


def _sweep_dir(base: str, meipass: str) -> None:
    import glob
    import shutil
    for d in glob.glob(os.path.join(base, "_MEI*")):
        if os.path.normcase(d) == os.path.normcase(meipass):
            continue
        m = _MEI_RE.match(os.path.basename(d))
        if not m:
            continue
        try:
            if _pid_alive(int(m.group(1), 16)) or _folder_in_use(d):
                continue
        except Exception:
            continue
        shutil.rmtree(d, ignore_errors=True)


# Wersja instalowana (folder, bez ekranu bootloadera) startuje w ok. pół sekundy – ekran ładowania pojawia się
# tylko wtedy, gdy okno nie jest gotowe po tym czasie (np. pierwszy start po włączeniu komputera).
LOADING_DELAY_MS = 350


def _boot_splash_active() -> bool:
    """Czy bootloader PyInstallera pokazuje statyczny obrazek ekranu ładowania (wersja przenośna – jeden plik)."""
    return bool(os.environ.get("_PYI_SPLASH_IPC"))


def _close_splash() -> None:
    if not _boot_splash_active():         # bez ekranu bootloadera import pyi_splash zgłasza błąd
        return
    try:
        import pyi_splash  # type: ignore
        pyi_splash.close()
    except Exception:
        pass


def _preload_pdf_engine() -> None:
    """PyMuPDF wczytywany w tle po pokazaniu okna (pdfcore wczytuje go leniwie) – gotowy, zanim
    użytkownik doda pierwszy plik."""
    import threading

    def work():
        try:
            from . import pdfcore
            pdfcore.load_pymupdf()
        except Exception:
            pass

    threading.Thread(target=work, name="spinacz-preload", daemon=True).start()


def _sweep_shared() -> None:
    try:
        from . import sharing
        sharing.sweep_in_background()
    except Exception:
        pass


def _import_main_window(app):
    """Wczytuje moduły okna (m.in. silnik PDF) w wątku pobocznym, żeby ekran ładowania mógł się
    w tym czasie animować. Klasy Qt tworzymy dopiero w wątku głównym."""
    import threading

    result: dict = {}

    def work():
        try:
            # import statyczny (nie importlib) – PyInstaller musi go zobaczyć przy budowaniu
            from . import main_window
            result["mod"] = main_window
        except BaseException as exc:  # przekażemy do wątku głównego
            result["err"] = exc

    t = threading.Thread(target=work, name="spinacz-import", daemon=True)
    t.start()
    while t.is_alive():
        t.join(0.015)
        app.processEvents()
    if "err" in result:
        raise result["err"]
    return result["mod"].MainWindow


def _install_pending_update(files: "list[str]") -> "tuple[bool, str]":
    """Aktualizacja zaplanowana na to uruchomienie. (True, …) – instalator już działa, program ma się zamknąć.
    Gdy trwa instalacja aktualizacji, stara wersja się nie otwiera: przekazuje pliki nowej."""
    if not getattr(sys, "frozen", False):
        return False, ""
    try:
        from .update import pending
        if _update_in_progress():
            pending.add_relaunch(files)
            return True, ""
        if not pending.exists():                   # zwykły start: sprawdzenie jednego pliku
            return False, ""
        from .update import engine
        return engine.install_pending(engine.default_config(), i18n.language(), files)
    except Exception:
        return False, ""


def _update_in_progress() -> bool:
    import ctypes
    from ctypes import wintypes
    k32 = ctypes.WinDLL("kernel32")
    k32.OpenMutexW.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR]
    k32.OpenMutexW.restype = ctypes.c_void_p
    h = k32.OpenMutexW(0x00100000, False, f"{APP_ID}SetupUpdate")       # szybkie pytanie przy każdym starcie
    if not h:
        return False
    k32.CloseHandle.argtypes = [ctypes.c_void_p]
    k32.CloseHandle(h)
    from .update import engine
    return engine.installed_copy() and engine.in_progress()


def main(argv: "list[str] | None" = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    parser = argparse.ArgumentParser(prog=APP_ID, add_help=True)
    parser.add_argument("files", nargs="*")
    parser.add_argument("--screenshot", help=argparse.SUPPRESS)
    parser.add_argument("--theme", choices=["light", "dark"], help=argparse.SUPPRESS)
    parser.add_argument("--size", help=argparse.SUPPRESS)
    parser.add_argument("--script", help=argparse.SUPPRESS)
    parser.add_argument("--selftest", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--selftest-update", action="store_true", help=argparse.SUPPRESS)
    # język interfejsu bez zapisywania go w ustawieniach (testy, zrzuty ekranu)
    parser.add_argument("--lang", choices=list(i18n.LANGUAGES), help=argparse.SUPPRESS)
    # uruchomienie przez instalator po aktualizacji
    parser.add_argument("--updated", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--update-failed", action="store_true", help=argparse.SUPPRESS)
    args, _unknown = parser.parse_known_args(argv)

    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(f"{ORG_NAME}.{APP_ID}.1")
        except Exception:
            pass

    _install_excepthook()
    try:
        _sweep_runtime_leftovers()
    except Exception:
        pass

    if args.selftest:
        _close_splash()
        if args.lang:
            i18n.set_language(args.lang)
        from .selftest import run_selftest
        return run_selftest()
    if args.selftest_update:
        _close_splash()
        from .selftest import run_update_selftest
        return run_update_selftest()

    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication

    from . import APP_NAME, icons, qtlang
    app = QApplication([sys.argv[0]])
    app.setApplicationName(APP_ID)
    app.setApplicationDisplayName(APP_NAME)
    app.setOrganizationName(ORG_NAME)
    app.setStyle("Fusion")
    # ustawienia sprzed zmiany nazwy programu (Spinacz PDF) – jednorazowo
    try:
        qtlang.migrate_legacy_settings()
    except Exception:
        pass
    # język interfejsu (ustawienia → język systemu → angielski) – zanim pojawi się pierwszy napis
    qtlang.initial_language(args.lang)

    files = [os.path.abspath(p) for p in args.files]
    update_note = ""
    testing = bool(args.screenshot or args.script)
    if args.updated:
        from .update import pending
        files += pending.take_relaunch()
    elif not testing:
        # po nieudanej aktualizacji program tylko się otwiera – bez natychmiastowej kolejnej próby
        started, update_note = (False, "failed") if args.update_failed else _install_pending_update(files)
        if started:
            _close_splash()
            return 0
        if getattr(sys, "frozen", False):
            # pliki odłożone na czas aktualizacji, która się nie udała, albo z uruchomień w jej trakcie
            from .update import pending
            files += [f for f in pending.take_relaunch() if f not in files]

    # Ekran ładowania. Wersja przenośna: od razu, w miejscu statycznego obrazka bootloadera (widać go podczas
    # rozpakowywania). Wersja instalowana: tylko gdy okno nie jest gotowe po LOADING_DELAY_MS.
    loading = {"screen": None, "stage": (0.2, tr("Uruchamianie…"), 0.28)}

    def show_loading(fade_in: bool) -> None:
        if loading["screen"] is not None:
            return
        try:
            from .splash import LoadingScreen
            s = LoadingScreen(fade_in=fade_in)
            s.show()
            s.step(*loading["stage"])
            s.repaint()
            loading["screen"] = s
            app.processEvents()
        except Exception:
            loading["screen"] = None

    def step(progress: float, status: str, cap: "float | None" = None) -> None:
        loading["stage"] = (progress, status, cap)
        s = loading["screen"]
        if s is not None:
            s.step(progress, status, cap)
            s.repaint()
            app.processEvents()

    delayed = None
    if _boot_splash_active():
        show_loading(fade_in=False)
        _close_splash()
    else:
        delayed = QTimer()
        delayed.setSingleShot(True)
        delayed.timeout.connect(lambda: show_loading(fade_in=True))
        delayed.start(LOADING_DELAY_MS)

    try:
        # standardowe napisy Qt (OK/Anuluj, Tak/Nie, menu pól tekstowych) i format liczb
        qtlang.apply_qt_language(app)
        f = _pick_font()
        if f is not None:
            app.setFont(f)
        app.setWindowIcon(icons.app_icon())

        step(0.3, tr("Wczytywanie silnika PDF…"), cap=0.62)
        MainWindow = _import_main_window(app)
        if delayed is not None:
            delayed.stop()            # moduły gotowe – samo okno buduje się już krótko
        step(0.66, tr("Przygotowywanie okna…"), cap=0.9)
        # foldery rozwija add_files (z komunikatem, gdy są puste)
        win = MainWindow(files, theme_override=args.theme)
        if args.size:
            w, h = (int(x) for x in args.size.lower().split("x"))
            win.resize(w, h)
        if loading["screen"] is not None:
            loading["screen"].step(0.95, tr("Otwieranie plików…") if files else tr("Gotowe", ctx="ładowanie"))
        win.show()
    except BaseException:
        if loading["screen"] is not None:
            loading["screen"].close()
        raise
    screen = loading["screen"]
    if screen is not None:
        QTimer.singleShot(0, lambda: screen.finish(win))
    # silnik PDF w procesie okna – w tle, gdy okno jest już narysowane
    QTimer.singleShot(120, _preload_pdf_engine)
    if not testing:
        # nowa wersja programu – sprawdzenie w tle zaraz po uruchomieniu (okno na nie nie czeka)
        QTimer.singleShot(400, win.updates.start)
        # udostępnione pliki sprzed ponad doby
        QTimer.singleShot(3000, _sweep_shared)
        if args.updated:
            QTimer.singleShot(700, lambda: win.toast.show_message(
                win.theme, tr("Zaktualizowano do wersji {version}", version=__version__), "ok"))
        elif update_note == "failed":
            QTimer.singleShot(700, lambda: win.toast.show_message(
                win.theme, tr("Nie udało się zainstalować aktualizacji"), "warn", timeout=8000))

    if args.screenshot or args.script:
        from .automation import run_script
        QTimer.singleShot(400, lambda: run_script(win, args.script, args.screenshot))

    _GUI_ACTIVE["on"] = True
    try:
        return app.exec()
    finally:
        _GUI_ACTIVE["on"] = False


if __name__ == "__main__":
    sys.exit(main())
