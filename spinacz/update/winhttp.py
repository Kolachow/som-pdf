"""Pobieranie przez HTTPS systemową biblioteką WinHTTP: certyfikaty i pośrednik (proxy) z ustawień Windows,
bez ciasteczek, przekierowania sprawdzane jedno po drugim."""
from __future__ import annotations

import ctypes
import time
from ctypes import wintypes
from urllib.parse import urljoin, urlsplit

from .trust import ALLOWED_HOSTS, ALLOWED_SUFFIXES, USER_AGENT

MAX_REDIRECTS = 5
_CHUNK = 1 << 16

_AUTOMATIC_PROXY = 4
_FLAG_SECURE = 0x00800000
_FLAG_ESCAPE_DISABLE, _FLAG_ESCAPE_DISABLE_QUERY = 0x40, 0x80
_OPTION_DISABLE_FEATURE = 63
_DISABLE_COOKIES, _DISABLE_REDIRECTS = 1, 2
_QUERY_STATUS, _QUERY_LENGTH, _QUERY_LOCATION, _QUERY_NUMBER = 19, 5, 33, 0x20000000
_OFFLINE_ERRORS = {12007, 12029}            # nazwa nierozwiązana, nie można się połączyć
_TIMEOUT = 12002


class NetError(Exception):
    """kind: offline | timeout | http | host | size | cancelled | other"""

    def __init__(self, kind: str, detail: str = ""):
        super().__init__(f"{kind} {detail}".strip())
        self.kind = kind


def check_url(url: str, allow_loopback: bool = False) -> "tuple[str, int, str, bool]":
    """(host, port, ścieżka, https). Tylko https i tylko dozwolone serwery. allow_loopback – testy."""
    u = urlsplit(url)
    host = (u.hostname or "").lower()
    if u.username or u.password or u.fragment:
        raise NetError("host", "zły adres")
    path = (u.path or "/") + (f"?{u.query}" if u.query else "")
    try:
        port = u.port
    except ValueError:
        raise NetError("host", "zły port") from None
    if allow_loopback and u.scheme == "http" and host == "127.0.0.1" and port:
        return host, port, path, False
    if u.scheme != "https" or port not in (None, 443):
        raise NetError("host", u.scheme)
    if host not in ALLOWED_HOSTS and not any(host.endswith(s) for s in ALLOWED_SUFFIXES):
        raise NetError("host", host)
    return host, 443, path, True


def _api():
    w = ctypes.WinDLL("winhttp", use_last_error=True, winmode=0x800)
    h, dw, s = ctypes.c_void_p, wintypes.DWORD, wintypes.LPCWSTR
    for name, args, res in (
            ("WinHttpOpen", [s, dw, s, s, dw], h),
            ("WinHttpSetTimeouts", [h, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int], wintypes.BOOL),
            ("WinHttpConnect", [h, s, wintypes.WORD, dw], h),
            ("WinHttpOpenRequest", [h, s, s, s, s, h, dw], h),
            ("WinHttpSetOption", [h, dw, h, dw], wintypes.BOOL),
            ("WinHttpSendRequest", [h, s, dw, h, dw, dw, ctypes.c_size_t], wintypes.BOOL),
            ("WinHttpReceiveResponse", [h, h], wintypes.BOOL),
            ("WinHttpQueryHeaders", [h, dw, s, h, ctypes.POINTER(dw), h], wintypes.BOOL),
            ("WinHttpQueryDataAvailable", [h, ctypes.POINTER(dw)], wintypes.BOOL),
            ("WinHttpReadData", [h, h, dw, ctypes.POINTER(dw)], wintypes.BOOL),
            ("WinHttpCloseHandle", [h], wintypes.BOOL)):
        f = getattr(w, name)
        f.argtypes, f.restype = args, res
    return w


def _fail(detail: str) -> NetError:
    code = ctypes.get_last_error()
    kind = "offline" if code in _OFFLINE_ERRORS else "timeout" if code == _TIMEOUT else "other"
    return NetError(kind, f"{detail} ({code})")


def fetch(url: str, max_bytes: int, *, sink=None, progress=None, cancel=None, total_timeout: "float | None" = None,
          step_timeout: float = 15.0, allow_loopback: bool = False) -> bytes:
    """Pobiera plik (najwyżej max_bytes). sink(porcja) zapisuje zamiast zwracać; progress(pobrane);
    cancel – threading.Event; total_timeout – limit całej operacji w sekundach."""
    w = _api()
    end = time.monotonic() + total_timeout if total_timeout else None

    def left() -> float:
        if cancel is not None and cancel.is_set():
            raise NetError("cancelled")
        if end is None:
            return step_timeout
        rest = end - time.monotonic()
        if rest <= 0.02:
            raise NetError("timeout", "limit czasu")
        return min(step_timeout, rest)

    session = w.WinHttpOpen(USER_AGENT, _AUTOMATIC_PROXY, None, None, 0)
    if not session:
        raise _fail("WinHttpOpen")
    try:
        for _ in range(MAX_REDIRECTS + 1):
            host, port, path, secure = check_url(url, allow_loopback)
            ms = max(1, int(left() * 1000))
            w.WinHttpSetTimeouts(session, ms, ms, ms, ms)
            connect = w.WinHttpConnect(session, host, port, 0)
            if not connect:
                raise _fail("WinHttpConnect")
            request = None
            try:
                flags = _FLAG_ESCAPE_DISABLE | _FLAG_ESCAPE_DISABLE_QUERY | (_FLAG_SECURE if secure else 0)
                request = w.WinHttpOpenRequest(connect, "GET", path, None, None, None, flags)
                if not request:
                    raise _fail("WinHttpOpenRequest")
                off = wintypes.DWORD(_DISABLE_COOKIES | _DISABLE_REDIRECTS)
                if not w.WinHttpSetOption(request, _OPTION_DISABLE_FEATURE, ctypes.byref(off), 4):
                    raise _fail("WinHttpSetOption")
                if (not w.WinHttpSendRequest(request, None, 0, None, 0, 0, 0)
                        or not w.WinHttpReceiveResponse(request, None)):
                    raise _fail(host)
                left()
                status = _number(w, request, _QUERY_STATUS)
                if status in (301, 302, 303, 307, 308):
                    url = urljoin(url, _text(w, request, _QUERY_LOCATION))
                    continue
                if status != 200:
                    raise NetError("http", str(status))
                length = _number(w, request, _QUERY_LENGTH)
                if length is not None and length > max_bytes:
                    raise NetError("size", str(length))
                return _read(w, request, max_bytes, length, sink, progress, left)
            finally:
                if request:
                    w.WinHttpCloseHandle(request)
                w.WinHttpCloseHandle(connect)
        raise NetError("http", "za dużo przekierowań")
    finally:
        w.WinHttpCloseHandle(session)


def _read(w, request, max_bytes: int, length: "int | None", sink, progress, left) -> bytes:
    out = bytearray()
    buf = ctypes.create_string_buffer(_CHUNK)
    n = wintypes.DWORD()
    total = 0
    while True:
        left()
        # najpierw pytanie, ile już przyszło: sam odczyt czekałby na pełny bufor (wolny serwer = brak limitu czasu)
        if not w.WinHttpQueryDataAvailable(request, ctypes.byref(n)):
            raise _fail("odczyt")
        if not n.value:
            break
        if not w.WinHttpReadData(request, buf, min(n.value, _CHUNK), ctypes.byref(n)):
            raise _fail("odczyt")
        if not n.value:
            break
        total += n.value
        if total > max_bytes:
            raise NetError("size", str(total))
        part = buf.raw[: n.value]
        if sink is not None:
            sink(part)
        else:
            out += part
        if progress is not None:
            progress(total)
    if length is not None and total != length:
        raise NetError("size", f"{total} z {length}")
    return bytes(out)


def _number(w, request, what: int) -> "int | None":
    v, n = wintypes.DWORD(), wintypes.DWORD(4)
    if not w.WinHttpQueryHeaders(request, what | _QUERY_NUMBER, None, ctypes.byref(v), ctypes.byref(n), None):
        return None
    return v.value


def _text(w, request, what: int) -> str:
    n = wintypes.DWORD(0)
    w.WinHttpQueryHeaders(request, what, None, None, ctypes.byref(n), None)
    if not 2 <= n.value <= 16384:
        raise NetError("http", "brak adresu przekierowania")
    buf = ctypes.create_unicode_buffer(n.value // 2 + 1)
    if not w.WinHttpQueryHeaders(request, what, None, buf, ctypes.byref(n), None):
        raise _fail("przekierowanie")
    return buf.value
