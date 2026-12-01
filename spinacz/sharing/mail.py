"""Nowa wiadomość e-mail z załącznikiem w programie pocztowym (Simple MAPI). Program pocztowy pokazuje okno wiadomości –
wysyła ją użytkownik. Wywołanie odbywa się w osobnym procesie: wczytuje bibliotekę programu pocztowego i bywa, że czeka
do zamknięcia okna. Bez Qt.
"""
from __future__ import annotations

import ctypes
import multiprocessing
import os
import struct
import sys
import time
from dataclasses import dataclass

MAPI_LOGON_UI, MAPI_DIALOG = 0x1, 0x8
OK, USER_ABORT = 0, 1                                       # MAPI_E_USER_ABORT – użytkownik zamknął okno
KEYS = r"Software\Clients\Mail"
IGNORED = {"hotmail"}                                       # dawny wpis Internet Explorera
OPENING = 30.0                                              # tyle sekund program pocztowy może się uruchamiać


@dataclass(frozen=True)
class Client:
    name: str
    dll: str                                                # "" – domyślny program, biblioteka systemowa mapi32
    default: bool = False


def _value(key, name: str) -> str:
    import winreg
    try:
        v, kind = winreg.QueryValueEx(key, name)
    except OSError:
        return ""
    if not isinstance(v, str):
        return ""
    return os.path.expandvars(v) if kind == winreg.REG_EXPAND_SZ else v


def _is_x64(path: str) -> bool:
    try:
        with open(path, "rb") as fh:
            head = fh.read(4096)
        at = struct.unpack_from("<I", head, 0x3C)[0]
        return head[at:at + 4] == b"PE\0\0" and struct.unpack_from("<H", head, at + 4)[0] == 0x8664
    except (OSError, struct.error):
        return False


def clients() -> "list[Client]":
    """Programy pocztowe przyjmujące załączniki; domyślny pierwszy."""
    if sys.platform != "win32":
        return []
    import winreg
    default = ""
    names: "dict[str, str]" = {}
    for root in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        try:
            with winreg.OpenKey(root, KEYS) as key:
                default = default or _value(key, "")
                for i in range(winreg.QueryInfoKey(key)[0]):
                    name = winreg.EnumKey(key, i)
                    if name in names or name.lower() in IGNORED:
                        continue
                    with winreg.OpenKey(key, name) as sub:
                        paths = [_value(sub, "DLLPathEx"), _value(sub, "DLLPath")]
                    dll = next((p for p in paths if os.path.isabs(p) and _is_x64(p)), "")
                    if dll:
                        names[name] = dll
        except OSError:
            continue
    out = [Client(n, "" if n == default else d, n == default) for n, d in names.items()]
    return sorted(out, key=lambda c: (not c.default, c.name.casefold()))


class _File(ctypes.Structure):
    _fields_ = [("reserved", ctypes.c_ulong), ("flags", ctypes.c_ulong), ("position", ctypes.c_ulong),
                ("path", ctypes.c_wchar_p), ("name", ctypes.c_wchar_p), ("type", ctypes.c_void_p)]


class _Message(ctypes.Structure):
    _fields_ = [("reserved", ctypes.c_ulong), ("subject", ctypes.c_wchar_p), ("text", ctypes.c_wchar_p),
                ("type", ctypes.c_wchar_p), ("date", ctypes.c_wchar_p), ("thread", ctypes.c_wchar_p),
                ("flags", ctypes.c_ulong), ("sender", ctypes.c_void_p), ("recipients", ctypes.c_ulong),
                ("recipient_list", ctypes.c_void_p), ("files", ctypes.c_ulong), ("file_list", ctypes.POINTER(_File))]


class _FileA(ctypes.Structure):
    _fields_ = [(n, ctypes.c_char_p if t is ctypes.c_wchar_p else t) for n, t in _File._fields_]


class _MessageA(ctypes.Structure):
    _fields_ = [(n, ctypes.c_char_p if t is ctypes.c_wchar_p else t) for n, t in _Message._fields_[:-1]] + \
               [("file_list", ctypes.POINTER(_FileA))]


def send(dll: str, path: str, subject: str, library=None) -> int:
    """MAPISendMailW (albo MAPISendMail, gdy program zna tylko starszą wersję). Zwraca kod MAPI; 0 i 1 to nie błędy.
    library – atrapa biblioteki (testy)."""
    lib = library
    if lib is None:
        # biblioteki programu pocztowego leżą obok niego; mapi32 – tylko z folderu systemowego
        lib = ctypes.WinDLL(dll or "mapi32.dll", winmode=0x00000008 if dll else 0x800)
    name = os.path.basename(path)
    if hasattr(lib, "MAPISendMailW"):
        f = _File(0, 0, 0xFFFFFFFF, path, name, None)
        m = _Message(subject=subject, text="", files=1, file_list=ctypes.pointer(f))
        call = lib.MAPISendMailW
    else:
        def b(s: str) -> bytes:
            return s.encode("mbcs", "replace")
        f = _FileA(0, 0, 0xFFFFFFFF, b(path), b(name), None)
        m = _MessageA(subject=b(subject), text=b"", files=1, file_list=ctypes.pointer(f))
        call = lib.MAPISendMail
    call.restype = ctypes.c_ulong
    call.argtypes = [ctypes.c_size_t, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_ulong, ctypes.c_ulong]
    return call(0, 0, ctypes.byref(m), MAPI_LOGON_UI | MAPI_DIALOG, 0)


def _child(conn, dll: str, path: str, subject: str) -> None:
    try:
        ctypes.WinDLL("user32").SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
        ctypes.WinDLL("ole32").OleInitialize(None)
        code = send(dll, path, subject)
    except Exception:
        code = 2                                            # MAPI_E_FAILURE
    try:
        conn.send(code)
    except (OSError, EOFError):
        pass


class Compose:
    """Otwieranie okna wiadomości; result() – kod albo None, gdy jeszcze trwa."""

    def __init__(self, client: Client, path: str, subject: str) -> None:
        from .. import render
        self._code: "int | None" = None
        ctx = multiprocessing.get_context("spawn")
        self._conn, child = ctx.Pipe(duplex=False)
        os.environ["PYINSTALLER_SUPPRESS_SPLASH_SCREEN"] = "1"
        self._proc = ctx.Process(target=_child, args=(child, client.dll, path, subject), name="spinacz-mail", daemon=True)
        self._proc.start()
        child.close()
        render._bind_to_job(self._proc, spare_children=True)
        self.started = time.monotonic()
        try:
            ctypes.WinDLL("user32").AllowSetForegroundWindow(self._proc.pid)
        except Exception:
            pass

    def result(self) -> "int | None":
        if self._code is None:
            alive = self._proc.is_alive()                   # najpierw stan, potem odpowiedź – nie zginie po drodze
            try:
                if self._conn.poll(0):
                    self._code = int(self._conn.recv())
                elif not alive:
                    self._code = 2
            except (OSError, EOFError):
                self._code = 2
            if self._code is not None:
                self._conn.close()
        return self._code
