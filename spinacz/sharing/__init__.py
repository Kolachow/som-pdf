"""Przekazywanie gotowego pliku innym programom: arkusz „Udostępnij” Windows (winshare.py), poczta (mail.py), schowek,
„Otwórz w innym programie”. Wszystko otwiera widoczne okno Windows albo wybranego programu – nic nie dzieje się w tle.
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
import threading
import time

from .. import APP_ID

KEEP = 24 * 3600                                            # tyle czasu plik czeka na program, który go dostał
PREFIX = "wysylka-"


# ---------------------------------------------------------------- folder plików

def base_folder() -> str:
    root = os.environ.get("LOCALAPPDATA") or tempfile.gettempdir()
    return os.path.join(root, APP_ID, "share")


def new_folder() -> str:
    """Nowy pusty folder na jeden plik (dwa wysłane pliki o tej samej nazwie się nie nadpisują)."""
    base = base_folder()
    os.makedirs(base, exist_ok=True)
    return tempfile.mkdtemp(prefix=PREFIX, dir=base)


def discard(path: str) -> None:
    """Usuwa folder utworzony przez new_folder() (podaje się folder albo plik w nim)."""
    folder = path if os.path.isdir(path) else os.path.dirname(path)
    if _ours(folder):
        shutil.rmtree(folder, ignore_errors=True)


def _ours(folder: str) -> bool:
    return (os.path.basename(folder).startswith(PREFIX)
            and os.path.normcase(os.path.dirname(folder)) == os.path.normcase(base_folder()))


def sweep(now: "float | None" = None) -> int:
    """Usuwa pliki starsze niż doba; zwraca, ile folderów zniknęło."""
    now = time.time() if now is None else now
    gone = 0
    try:
        entries = list(os.scandir(base_folder()))
    except OSError:
        return 0
    for e in entries:
        try:
            if e.is_dir(follow_symlinks=False) and _ours(e.path) and now - e.stat().st_mtime > KEEP:
                shutil.rmtree(e.path, ignore_errors=True)
                gone += not os.path.isdir(e.path)
        except OSError:
            continue
    return gone


def sweep_in_background() -> None:
    threading.Thread(target=sweep, name="spinacz-sweep", daemon=True).start()


# ------------------------------------------------------------- inny program

def open_with(path: str, hwnd: int = 0) -> bool:
    """Systemowe okno „Otwórz za pomocą”. Wywoływać w wątku pobocznym – wraca po zamknięciu okna."""
    if sys.platform != "win32":
        return False
    import ctypes
    import ctypes.wintypes as wt

    class Info(ctypes.Structure):
        _fields_ = [("file", wt.LPCWSTR), ("cls", wt.LPCWSTR), ("flags", ctypes.c_int)]

    ole, shell = ctypes.WinDLL("ole32"), ctypes.WinDLL("shell32")
    started = ole.CoInitializeEx(None, 2) >= 0              # COINIT_APARTMENTTHREADED
    try:
        f = shell.SHOpenWithDialog
        f.argtypes, f.restype = [wt.HWND, ctypes.c_void_p], ctypes.c_long
        # OAIF_EXEC | OAIF_HIDE_REGISTRATION: otwiera od razu, bez „Zawsze używaj tego programu”
        info = Info(path, None, 0x4 | 0x20)
        r = f(hwnd or None, ctypes.byref(info)) & 0xFFFFFFFF
        return r in (0, 0x800704C7)                         # otwarto albo użytkownik anulował
    except (OSError, AttributeError):
        return False
    finally:
        if started:
            ole.CoUninitialize()
