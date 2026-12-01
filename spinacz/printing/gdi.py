"""Drukarki Windows (winspool) i rysowanie na nich (GDI). Wywoływane tylko w procesie drukującym."""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
from contextlib import contextmanager

from . import Caps, Device, Paper, PrintError, Setup, Values

ERROR_CANCELLED = 1223
ERROR_PRINT_CANCELLED = 63                                  # zadanie usunięte z kolejki
_DM_ORIENTATION, _DM_PAPERSIZE, _DM_PAPERLENGTH, _DM_PAPERWIDTH = 1, 2, 4, 8
_DM_COPIES, _DM_COLOR, _DM_DUPLEX, _DM_COLLATE, _DM_FORMNAME = 0x100, 0x800, 0x1000, 0x8000, 0x10000
_OUT, _PROMPT, _IN = 2, 4, 8                                # DM_OUT_BUFFER, DM_IN_PROMPT, DM_IN_BUFFER
MAX_PAPERS = 500


class DEVMODE(ctypes.Structure):
    _fields_ = [("name", wt.WCHAR * 32), ("spec", wt.WORD), ("driver", wt.WORD), ("size", wt.WORD), ("extra", wt.WORD),
                ("fields", wt.DWORD), ("orientation", ctypes.c_short), ("paper", ctypes.c_short),
                ("length", ctypes.c_short), ("width", ctypes.c_short), ("scale", ctypes.c_short),
                ("copies", ctypes.c_short), ("source", ctypes.c_short), ("quality", ctypes.c_short),
                ("color", ctypes.c_short), ("duplex", ctypes.c_short), ("yres", ctypes.c_short), ("tt", ctypes.c_short),
                ("collate", ctypes.c_short), ("form", wt.WCHAR * 32)]


class _INFO4(ctypes.Structure):
    _fields_ = [("name", wt.LPWSTR), ("server", wt.LPWSTR), ("attributes", wt.DWORD)]


class _INFO5(ctypes.Structure):
    _fields_ = [("name", wt.LPWSTR), ("port", wt.LPWSTR), ("attributes", wt.DWORD), ("t1", wt.DWORD), ("t2", wt.DWORD)]


class _DOCINFO(ctypes.Structure):
    _fields_ = [("size", ctypes.c_int), ("name", wt.LPCWSTR), ("output", wt.LPCWSTR), ("datatype", wt.LPCWSTR),
                ("type", wt.DWORD)]


class _BITMAPINFO(ctypes.Structure):
    _fields_ = [("size", wt.DWORD), ("width", wt.LONG), ("height", wt.LONG), ("planes", wt.WORD), ("bits", wt.WORD),
                ("compression", wt.DWORD), ("image", wt.DWORD), ("xppm", wt.LONG), ("yppm", wt.LONG),
                ("used", wt.DWORD), ("important", wt.DWORD), ("palette", wt.DWORD * 256)]


def _libraries():
    # tylko z folderu systemowego (LOAD_LIBRARY_SEARCH_SYSTEM32) – nie plik podłożony obok programu
    spool = ctypes.WinDLL("winspool.drv", use_last_error=True, winmode=0x800)
    gdi = ctypes.WinDLL("gdi32", use_last_error=True)
    P, S, H = ctypes.c_void_p, wt.LPCWSTR, wt.HANDLE
    for lib, name, res, args in (
            (spool, "EnumPrintersW", wt.BOOL, [wt.DWORD, S, wt.DWORD, P, wt.DWORD, P, P]),
            (spool, "GetDefaultPrinterW", wt.BOOL, [wt.LPWSTR, P]),
            (spool, "OpenPrinterW", wt.BOOL, [S, P, P]),
            (spool, "ClosePrinter", wt.BOOL, [H]),
            (spool, "GetPrinterW", wt.BOOL, [H, wt.DWORD, P, wt.DWORD, P]),
            (spool, "DocumentPropertiesW", wt.LONG, [wt.HWND, H, S, P, P, wt.DWORD]),
            (spool, "DeviceCapabilitiesW", ctypes.c_int, [S, S, wt.WORD, P, P]),
            (gdi, "CreateDCW", H, [S, S, S, P]), (gdi, "CreateICW", H, [S, S, S, P]), (gdi, "DeleteDC", wt.BOOL, [H]),
            (gdi, "ResetDCW", H, [H, P]), (gdi, "GetDeviceCaps", ctypes.c_int, [H, ctypes.c_int]),
            (gdi, "StartDocW", ctypes.c_int, [H, P]), (gdi, "EndDoc", ctypes.c_int, [H]),
            (gdi, "AbortDoc", ctypes.c_int, [H]), (gdi, "StartPage", ctypes.c_int, [H]), (gdi, "EndPage", ctypes.c_int, [H]),
            (gdi, "SetStretchBltMode", ctypes.c_int, [H, ctypes.c_int]),
            (gdi, "StretchDIBits", ctypes.c_int, [H] + [ctypes.c_int] * 8 + [P, P, wt.UINT, wt.DWORD])):
        f = getattr(lib, name)
        f.restype, f.argtypes = res, args
    return spool, gdi


_spool, _gdi = _libraries()
_GRAY = (wt.DWORD * 256)(*(i * 0x010101 for i in range(256)))
_PAPERNAME = wt.WCHAR * 64


# ------------------------------------------------------------------ drukarki

def printers() -> "list[tuple[str, bool]]":
    """(nazwa, czy domyślna) – lokalne i podłączone sieciowe; domyślna pierwsza."""
    need, count = wt.DWORD(), wt.DWORD()
    flags = 2 | 4                                           # LOCAL | CONNECTIONS
    buf = None
    for _ in range(4):                                      # lista może urosnąć między wywołaniami
        size = need.value
        buf = ctypes.create_string_buffer(size) if size else None
        if _spool.EnumPrintersW(flags, None, 4, buf, size, ctypes.byref(need), ctypes.byref(count)):
            break
        if ctypes.get_last_error() != 122:                  # ERROR_INSUFFICIENT_BUFFER
            raise PrintError("printer", f"EnumPrinters {ctypes.get_last_error()}")
    else:
        raise PrintError("printer", "EnumPrinters")
    default = _default()
    names = []
    if buf is not None:
        infos = ctypes.cast(buf, ctypes.POINTER(_INFO4))
        names = [infos[i].name for i in range(count.value) if infos[i].name]
    names = sorted(set(names), key=lambda n: (n != default, n.casefold()))
    return [(n, n == default) for n in names]


def _default() -> str:
    n = wt.DWORD()
    _spool.GetDefaultPrinterW(None, ctypes.byref(n))
    if not n.value:
        return ""
    buf = ctypes.create_unicode_buffer(n.value)
    return buf.value if _spool.GetDefaultPrinterW(buf, ctypes.byref(n)) else ""


@contextmanager
def _open(name: str):
    h = wt.HANDLE()
    if not _spool.OpenPrinterW(name, ctypes.byref(h), None):
        raise PrintError("printer", f"OpenPrinter {ctypes.get_last_error()}")
    try:
        yield h
    finally:
        _spool.ClosePrinter(h)


def _port(handle) -> str:
    need = wt.DWORD()
    _spool.GetPrinterW(handle, 5, None, 0, ctypes.byref(need))
    if not need.value:
        return ""
    buf = ctypes.create_string_buffer(need.value)
    if not _spool.GetPrinterW(handle, 5, buf, need.value, ctypes.byref(need)):
        return ""
    return ctypes.cast(buf, ctypes.POINTER(_INFO5)).contents.port or ""


def caps(name: str) -> Caps:
    with _open(name) as h:
        port = _port(h)

    def number(cap: int) -> int:
        return max(0, _spool.DeviceCapabilitiesW(name, port, cap, None, None))

    def array(cap: int, item) -> list:
        n = min(number(cap), 4096)
        if not n:
            return []
        buf = (item * (n + 64))()                           # zapas: sterownik mógł dodać formaty między wywołaniami
        got = _spool.DeviceCapabilitiesW(name, port, cap, buf, None)
        return list(buf[:max(0, min(n, got))])

    reply = _spool.DeviceCapabilitiesW(name, port, 32, None, None)             # DC_COLORDEVICE
    color = reply == 1
    if reply < 0:                                           # sterownik tego nie mówi – rozstrzyga DEVMODE
        dm = _document_properties(None, name, None, 0)
        d = DEVMODE.from_buffer_copy(dm) if dm else None
        color = d is not None and bool(d.fields & _DM_COLOR) and d.color == 2
    ids = array(2, wt.WORD)                                 # DC_PAPERS
    names = [(x if isinstance(x, str) else x.value).strip() for x in array(16, _PAPERNAME)]    # DC_PAPERNAMES
    sizes = array(3, wt.POINT)                              # DC_PAPERSIZE
    papers = tuple(Paper(i, n, s.x, s.y) for i, n, s in zip(ids, names, sizes) if n and s.x > 0 and s.y > 0)[:MAX_PAPERS]
    return Caps(duplex=number(7) == 1, color=color, copies=max(1, number(18)), collate=number(22) == 1,
                papers=papers, to_file=port.upper() == "PORTPROMPT:")


# ----------------------------------------------------------------- ustawienia

def _document_properties(hwnd, name: str, dm: "bytes | None", flags: int) -> "bytes | None":
    """Nowy DEVMODE od sterownika; None = użytkownik anulował."""
    with _open(name) as h:
        size = _spool.DocumentPropertiesW(None, h, name, None, None, 0)
        if size <= 0:
            raise PrintError("printer", f"DocumentProperties {ctypes.get_last_error()}")
        out = ctypes.create_string_buffer(size + 1024)      # niektóre sterowniki piszą poza podany rozmiar
        src = ctypes.create_string_buffer(dm, len(dm) + 1024) if dm else None
        if src is not None:
            flags |= _IN
        r = _spool.DocumentPropertiesW(hwnd, h, name, out, src, flags | _OUT)
        if r == 2:                                          # IDCANCEL
            return None
        if r < 0:
            raise PrintError("printer", f"DocumentProperties {r} {ctypes.get_last_error()}")
        head = DEVMODE.from_buffer_copy(out)
        return out.raw[:min(len(out), head.size + head.extra)]


def changed(dm: bytes, changes: dict) -> bytes:
    """DEVMODE ze zmienionymi polami."""
    buf = bytearray(dm)
    d = DEVMODE.from_buffer(buf)
    for key, value in changes.items():
        if key == "copies":
            d.copies, flag = max(1, min(int(value), 9999)), _DM_COPIES
        elif key == "collate":
            d.collate, flag = int(bool(value)), _DM_COLLATE
        elif key == "duplex":
            d.duplex, flag = int(value), _DM_DUPLEX
        elif key == "color":
            d.color, flag = 2 if value else 1, _DM_COLOR
        elif key == "landscape":
            d.orientation, flag = 2 if value else 1, _DM_ORIENTATION
        elif key == "paper":
            d.paper, flag = int(value), _DM_PAPERSIZE
            d.fields &= ~(_DM_PAPERLENGTH | _DM_PAPERWIDTH | _DM_FORMNAME)
        else:
            raise ValueError(key)
        d.fields |= flag
    return bytes(buf)


def values(dm: bytes) -> Values:
    d = DEVMODE.from_buffer_copy(dm)
    return Values(copies=max(1, d.copies) if d.fields & _DM_COPIES else 1,
                  collate=bool(d.collate) if d.fields & _DM_COLLATE else True,
                  duplex=d.duplex if d.fields & _DM_DUPLEX and d.duplex in (1, 2, 3) else 1,
                  color=d.color != 1 if d.fields & _DM_COLOR else True,
                  paper=d.paper if d.fields & _DM_PAPERSIZE else 0,
                  landscape=bool(d.fields & _DM_ORIENTATION) and d.orientation == 2)


def setup(name: str, dm: "bytes | None", changes: "dict | None" = None, hwnd: int = 0,
          prompt: bool = False) -> "Setup | None":
    """Ustawienia drukarki po zmianach (sprawdzone przez sterownik) i wymiary papieru. prompt: okno sterownika;
    None = anulowane."""
    if dm is None:
        dm = _document_properties(None, name, None, 0)
    if changes:
        dm = changed(dm, changes)
        dm = _document_properties(None, name, dm, 0) or dm
    if prompt:
        ole = ctypes.WinDLL("ole32")                        # okna nowszych sterowników używają OLE
        started = ole.OleInitialize(None) >= 0
        try:
            dm = _document_properties(hwnd or None, name, dm, _PROMPT)
        finally:
            if started:
                ole.OleUninitialize()
        if dm is None:
            return None
    dc = _gdi.CreateICW("WINSPOOL", name, None, dm)
    if not dc:
        raise PrintError("printer", f"CreateIC {ctypes.get_last_error()}")
    try:
        return Setup(dm, values(dm), _device(dc))
    finally:
        _gdi.DeleteDC(dc)


def _device(dc) -> Device:
    dev = Device(*(_gdi.GetDeviceCaps(dc, i) for i in (88, 90, 8, 10, 110, 111, 112, 113)))
    if min(dev.dpi_x, dev.dpi_y, dev.width, dev.height) <= 0:
        raise PrintError("printer", f"GetDeviceCaps {dev}")
    if dev.paper_w <= 0 or dev.paper_h <= 0:                # zwykłe urządzenie bez marginesów
        dev = Device(dev.dpi_x, dev.dpi_y, dev.width, dev.height, dev.width, dev.height, 0, 0)
    return dev


# ------------------------------------------------------------------- drukowanie

class Document:
    """Jedno zadanie drukowania."""

    def __init__(self, name: str, dm: bytes, title: str, output: str = "", wide: "bool | None" = None) -> None:
        """wide – orientacja pierwszej kartki (jak w orient)."""
        self.dm = dm
        self.fixed = False                                  # drukarka nie zmienia orientacji
        self.dc = _gdi.CreateDCW("WINSPOOL", name, None, dm)
        if not self.dc:
            raise PrintError("printer", f"CreateDC {ctypes.get_last_error()}")
        try:
            self.device = _device(self.dc)
            self.orient(wide)
        except PrintError:
            self.close()
            raise
        info = _DOCINFO(ctypes.sizeof(_DOCINFO), title[:200] or None, output or None, None, 0)
        if _gdi.StartDocW(self.dc, ctypes.byref(info)) <= 0:
            code = ctypes.get_last_error()
            self.close()
            raise PrintError("cancelled" if code == ERROR_CANCELLED else "start", f"StartDoc {code}")

    def orient(self, wide: "bool | None") -> bool:
        """Następna kartka szersza niż wyższa (True) albo wyższa niż szersza; None – bez zmian. False = drukarka tego
        nie zrobiła. Liczy się sam papier: etykieta bywa szeroka już przy orientacji pionowej."""
        if wide is None or self.device.wide in (wide, None):
            return True
        if self.fixed:
            return False
        dm = changed(self.dm, {"landscape": not values(self.dm).landscape})
        if _gdi.ResetDCW(self.dc, dm):
            self.device = _device(self.dc)
            if self.device.wide == wide:
                self.dm = dm
                return True
            _gdi.ResetDCW(self.dc, self.dm)
            self.device = _device(self.dc)
        self.fixed = True
        return False

    def _page_error(self, what: str) -> PrintError:
        code = ctypes.get_last_error()
        return PrintError("cancelled" if code in (ERROR_CANCELLED, ERROR_PRINT_CANCELLED) else "page", f"{what} {code}")

    def start_page(self) -> None:
        if _gdi.StartPage(self.dc) <= 0:
            raise self._page_error("StartPage")
        _gdi.SetStretchBltMode(self.dc, 3)                  # COLORONCOLOR

    def end_page(self) -> None:
        if _gdi.EndPage(self.dc) <= 0:
            raise self._page_error("EndPage")

    def image(self, x: int, y: int, w: int, h: int, data, sw: int, sh: int, gray: bool) -> None:
        """Obraz sw×sh (BGR albo odcienie szarości, wiersze od góry, dopełnione do 4 bajtów) w prostokącie x, y, w, h."""
        info = _BITMAPINFO(40, sw, -sh, 1, 8 if gray else 24, 0, 0, 0, 0, 256 if gray else 0, 0)
        if gray:
            info.palette = _GRAY
        # GDI_ERROR = -1; 0 oznacza wycięcie poza papier
        if _gdi.StretchDIBits(self.dc, x, y, w, h, 0, 0, sw, sh, data, ctypes.byref(info), 0, 0x00CC0020) == -1:
            raise PrintError("page", f"StretchDIBits {ctypes.get_last_error()}")

    def finish(self) -> None:
        try:
            if _gdi.EndDoc(self.dc) <= 0:
                raise PrintError("page", f"EndDoc {ctypes.get_last_error()}")
        finally:
            self.close()

    def abort(self) -> None:
        if self.dc:
            _gdi.AbortDoc(self.dc)
            self.close()

    def close(self) -> None:
        if self.dc:
            _gdi.DeleteDC(self.dc)
            self.dc = None
