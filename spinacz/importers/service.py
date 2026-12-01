"""Zamiana plików na PDF w procesie pomocniczym – z limitem czasu i przerywaniem. Bez Qt."""
from __future__ import annotations

import multiprocessing
import os
import time
from typing import Callable

from . import Converted, ConvertError, Format

TICK = 0.03


class ConvertCancelled(Exception):
    pass


class ConvertService:
    def __init__(self) -> None:
        self._proc = None
        self._conn = None

    def _start(self) -> bool:
        if self._proc is not None and self._proc.is_alive():
            return True
        self.close()
        from .. import render
        from .worker import worker_main
        try:
            ctx = multiprocessing.get_context("spawn")
            parent, child = ctx.Pipe(duplex=True)
            # proces potomny zamrożonej aplikacji nie powinien pokazywać ekranu powitalnego
            os.environ["PYINSTALLER_SUPPRESS_SPLASH_SCREEN"] = "1"
            proc = ctx.Process(target=worker_main, args=(child,), name="spinacz-converter", daemon=True)
            proc.start()
            child.close()
            render._bind_to_job(proc)                      # ginie razem z programem
        except Exception:
            return False
        self._conn, self._proc = parent, proc
        return True

    def convert(self, path: str, fmt: Format, tick: "Callable[[], None] | None" = None,
                cancelled: "Callable[[], bool] | None" = None) -> "Converted | None":
        """Zamienia plik; w trakcie woła tick() (odświeżanie okna). None = procesu nie da się uruchomić."""
        if not self._start():
            return None
        try:
            self._conn.send(("convert", path, fmt.id))
        except (OSError, EOFError):
            self.kill()
            raise ConvertError("crashed")
        end = time.monotonic() + fmt.timeout
        while True:
            try:
                reply = self._conn.recv() if self._conn.poll(TICK) else None
            except (OSError, EOFError):                    # proces się zakończył (np. uszkodzony plik)
                self.kill()
                raise ConvertError("crashed")
            if reply is not None:
                break
            if tick:
                tick()
            if cancelled and cancelled():
                self.kill()
                raise ConvertCancelled()
            if time.monotonic() > end:
                self.kill()
                raise ConvertError("timeout")
        if reply[3]:                                       # proces właśnie się kończy
            self.close()
        if reply[0] != "ok":
            raise ConvertError(reply[1], reply[2])
        return Converted(reply[1], tuple(reply[2]))

    def kill(self) -> None:
        """Przerywa zamianę natychmiast."""
        proc, conn = self._proc, self._conn
        self._proc = self._conn = None
        try:
            if proc is not None and proc.is_alive():
                proc.terminate()
                proc.join(1.0)
            if proc is not None:
                from .ghost import remove_temp
                remove_temp(proc.pid)
        except Exception:
            pass
        try:
            if conn is not None:
                conn.close()
        except Exception:
            pass

    def close(self) -> None:
        """Kończy proces pomocniczy (zajmuje sporo pamięci); przy kolejnych plikach uruchomi się ponownie."""
        try:
            if self._conn is not None:
                self._conn.send(("quit",))
                self._conn.close()
        except (OSError, EOFError):
            pass
        proc = self._proc
        self._conn = self._proc = None
        if proc is not None:
            from .ghost import remove_temp, temp_folder
            if os.path.isdir(temp_folder(proc.pid)):       # rzadko: interpreter trzymał plik do końca procesu
                proc.join(2.0)
                remove_temp(proc.pid)
