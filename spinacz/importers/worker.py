"""Proces pomocniczy zamieniający pliki na PDF (uruchamia go service.ConvertService).

Protokół (krotki przez multiprocessing.Pipe):
  → ("convert", ścieżka, id formatu)   ← ("ok", bajty PDF, uwagi, koniec) albo ("error", kod, opis, koniec);
                                         koniec = proces kończy pracę, następny plik dostanie nowy
  → ("quit",)
"""
from __future__ import annotations

import sys

MEMORY_LIMIT = 3 * 1024 ** 3


def limit_memory(size: int, spare_children: bool = False) -> bool:
    """Najwyższe zużycie pamięci przez ten proces – złośliwy plik nie zatka komputera. spare_children: bez wpływu na
    programy, które uruchomi (np. sterownik drukarki)."""
    if sys.platform != "win32":
        return False
    try:
        import ctypes
        import ctypes.wintypes as wt

        class Basic(ctypes.Structure):
            _fields_ = [("a", ctypes.c_int64), ("b", ctypes.c_int64), ("flags", wt.DWORD), ("c", ctypes.c_size_t),
                        ("d", ctypes.c_size_t), ("e", wt.DWORD), ("f", ctypes.c_size_t), ("g", wt.DWORD), ("h", wt.DWORD)]

        class Extended(ctypes.Structure):
            _fields_ = [("basic", Basic), ("io", ctypes.c_ulonglong * 6), ("process_memory", ctypes.c_size_t),
                        ("job_memory", ctypes.c_size_t), ("m1", ctypes.c_size_t), ("m2", ctypes.c_size_t)]

        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.CreateJobObjectW.restype = wt.HANDLE
        k32.GetCurrentProcess.restype = wt.HANDLE
        job = k32.CreateJobObjectW(None, None)             # uchwyt zostaje otwarty do końca procesu
        info = Extended()
        # JOB_OBJECT_LIMIT_PROCESS_MEMORY, _SILENT_BREAKAWAY_OK
        info.basic.flags = 0x100 | (0x1000 if spare_children else 0)
        info.process_memory = size
        return bool(job and k32.SetInformationJobObject(wt.HANDLE(job), 9, ctypes.byref(info), ctypes.sizeof(info))
                    and k32.AssignProcessToJobObject(wt.HANDLE(job), wt.HANDLE(k32.GetCurrentProcess())))
    except Exception:
        return False


def worker_main(conn) -> None:
    limit_memory(MEMORY_LIMIT)
    from . import BY_ID, ConvertError, convert
    while True:
        try:
            msg = conn.recv()
        except (EOFError, OSError):
            break
        if msg[0] == "quit":
            break
        try:
            done = convert(msg[1], BY_ID[msg[2]])
            reply = ("ok", done.pdf, done.notes)
        except ConvertError as exc:
            reply = ("error", exc.code, exc.detail)
        except MemoryError:
            reply = ("error", "memory", "")
        except Exception as exc:                           # uszkodzony plik nie zatrzymuje procesu
            reply = ("error", "damaged", repr(exc))
        last = "spinacz.importers.ghost" in sys.modules and not sys.modules["spinacz.importers.ghost"].clean()
        try:
            conn.send((*reply, last))
        except (EOFError, OSError):
            break
        except MemoryError:
            conn.send(("error", "memory", "", last))
        if last:
            break
