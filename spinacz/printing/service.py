"""Rozmowa z procesem drukującym. Bez Qt; wywołania czekają na odpowiedź (z wątku pobocznego)."""
from __future__ import annotations

import multiprocessing
import os
import threading
import time
from typing import Callable

from . import Caps, Job, PrintCancelled, PrintError, Setup

TICK = 0.05
REPLY = 40.0                                                # sekund na odpowiedź sterownika (drukarki sieciowe)
GRACE = 4.0                                                 # po anulowaniu – potem proces jest zamykany
PATIENCE = 0.6                                              # szybkie polecenie kończy się samo, choć wynik jest już zbędny


class PrintService:
    def __init__(self) -> None:
        self._proc = None
        self._conn = None
        self._lock = threading.Lock()                       # jedno polecenie naraz
        self._abort = False

    def _start(self) -> None:
        if self._proc is not None and self._proc.is_alive():
            return
        self._drop()
        from .. import render
        from .worker import worker_main
        try:
            ctx = multiprocessing.get_context("spawn")
            parent, child = ctx.Pipe(duplex=True)
            # proces potomny zamrożonej aplikacji nie powinien pokazywać ekranu powitalnego
            os.environ["PYINSTALLER_SUPPRESS_SPLASH_SCREEN"] = "1"
            proc = ctx.Process(target=worker_main, args=(child,), name="spinacz-printer", daemon=True)
            proc.start()
            child.close()
            render._bind_to_job(proc, spare_children=True)  # ginie razem z programem
        except Exception as exc:
            raise PrintError("crashed", repr(exc))
        self._conn, self._proc = parent, proc

    def _ask(self, msg: tuple, timeout: "float | None" = REPLY, on_progress=None, cancelled=None, foreground=False,
             stale=None):
        """cancelled() – przerwij porządnie (zadanie drukowania); stale() – wynik już zbędny, przerwij od razu."""
        with self._lock:
            if stale and stale():
                raise PrintCancelled()
            self._abort = False
            self._start()
            if foreground:                                  # okno sterownika na wierzchu, nie za oknem programu
                self._allow_foreground()
            try:
                self._conn.send(msg)
                begun = time.monotonic()
                end = begun + timeout if timeout else None
                asked = False
                while True:
                    if self._conn.poll(TICK):
                        reply = self._conn.recv()
                        if reply[0] == "progress":
                            if on_progress:
                                on_progress(reply[1], reply[2])
                            continue
                        break
                    if self._abort or (stale and time.monotonic() - begun > PATIENCE and stale()):
                        self._drop()
                        raise PrintCancelled()
                    if cancelled and not asked and cancelled():
                        asked = True
                        self._conn.send(("cancel",))
                        end = time.monotonic() + GRACE
                    if end and time.monotonic() > end:
                        self._drop()                        # niedokończone zadanie znika z kolejki razem z procesem
                        raise PrintCancelled() if asked else PrintError("printer", "timeout")
            except (OSError, EOFError):
                self._drop()
                raise PrintError("crashed")
        if reply[0] == "ok":
            return reply[1]
        if reply[1] == "cancelled":
            raise PrintCancelled()
        raise PrintError(reply[1], reply[2])

    # ------------------------------------------------------------ polecenia
    def printers(self) -> "list[tuple[str, bool]]":
        return self._ask(("printers",))

    def caps(self, name: str, stale: "Callable[[], bool] | None" = None) -> Caps:
        return self._ask(("caps", name), stale=stale)

    def setup(self, name: str, devmode: "bytes | None" = None, changes: "dict | None" = None,
              stale: "Callable[[], bool] | None" = None) -> Setup:
        return self._ask(("setup", name, devmode, changes or {}), stale=stale)

    def properties(self, name: str, devmode: "bytes | None", hwnd: int) -> "Setup | None":
        """Okno sterownika drukarki; None = anulowane."""
        return self._ask(("setup", name, devmode, {}, hwnd, True), timeout=None, foreground=True)

    def print(self, job: Job, progress: "Callable[[int, int], None] | None" = None,
              cancelled: "Callable[[], bool] | None" = None) -> int:
        # sterownik może zapytać np. o nazwę pliku
        return self._ask(("print", job), timeout=None, on_progress=progress, cancelled=cancelled, foreground=True)

    # -------------------------------------------------------------------
    def _allow_foreground(self) -> None:
        try:
            import ctypes
            ctypes.WinDLL("user32").AllowSetForegroundWindow(self._proc.pid)
        except Exception:
            pass

    def _drop(self) -> None:
        proc, conn = self._proc, self._conn
        self._proc = self._conn = None
        try:
            if conn is not None:
                conn.close()
            if proc is not None and proc.is_alive():
                proc.terminate()
                proc.join(1.0)
        except Exception:
            pass

    def interrupt(self) -> None:
        """Przerywa trwające polecenie (z innego wątku); proces jest zamykany."""
        self._abort = True

    def close(self) -> None:
        """Kończy proces (wczytane sterowniki zajmują pamięć); przy kolejnym użyciu uruchomi się ponownie."""
        self._abort = True
        with self._lock:
            try:
                if self._conn is not None:
                    self._conn.send(("quit",))
                    self._proc.join(1.0)
            except (OSError, EOFError, AttributeError):     # okno właśnie się zamyka
                pass
            self._drop()
