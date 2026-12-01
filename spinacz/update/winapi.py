"""Funkcje Windows potrzebne aktualizacjom: plik trzymany bez możliwości podmiany, wersja z zasobów .exe,
stan sieci, inne okna programu, uruchomienie instalatora."""
from __future__ import annotations

import ctypes
import hashlib
import os
import struct
import sys
from ctypes import wintypes

k32 = ctypes.WinDLL("kernel32", use_last_error=True)

GENERIC_READ = 0x80000000
FILE_SHARE_READ = 1
OPEN_EXISTING = 3
FILE_FLAG_OPEN_REPARSE_POINT = 0x00200000
FILE_FLAG_SEQUENTIAL_SCAN = 0x08000000
FILE_ATTRIBUTE_DIRECTORY = 0x10
FILE_ATTRIBUTE_REPARSE_POINT = 0x400
INVALID_HANDLE = ctypes.c_void_p(-1).value

k32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD,
                            wintypes.DWORD, ctypes.c_void_p]
k32.CreateFileW.restype = ctypes.c_void_p
k32.CloseHandle.argtypes = [ctypes.c_void_p]
k32.ReadFile.argtypes = [ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD),
                         ctypes.c_void_p]
k32.GetFileInformationByHandle.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
k32.SetFilePointerEx.argtypes = [ctypes.c_void_p, ctypes.c_longlong, ctypes.c_void_p, wintypes.DWORD]
k32.GetFinalPathNameByHandleW.argtypes = [ctypes.c_void_p, wintypes.LPWSTR, wintypes.DWORD, wintypes.DWORD]
k32.OpenMutexW.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR]
k32.OpenMutexW.restype = ctypes.c_void_p
k32.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
k32.CreateMutexW.restype = ctypes.c_void_p
k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
k32.OpenProcess.restype = ctypes.c_void_p
k32.QueryFullProcessImageNameW.argtypes = [ctypes.c_void_p, wintypes.DWORD, wintypes.LPWSTR,
                                           ctypes.POINTER(wintypes.DWORD)]
k32.WaitForSingleObject.argtypes = [ctypes.c_void_p, wintypes.DWORD]
k32.GetExitCodeProcess.argtypes = [ctypes.c_void_p, ctypes.POINTER(wintypes.DWORD)]


class _FileInfo(ctypes.Structure):
    _fields_ = [("attributes", wintypes.DWORD), ("created", wintypes.FILETIME), ("accessed", wintypes.FILETIME),
                ("written", wintypes.FILETIME), ("volume", wintypes.DWORD), ("size_high", wintypes.DWORD),
                ("size_low", wintypes.DWORD), ("links", wintypes.DWORD), ("index_high", wintypes.DWORD),
                ("index_low", wintypes.DWORD)]


class LockedFile:
    """Plik otwarty do odczytu tak, że nikt nie może go w tym czasie zmienić, usunąć ani podmienić.
    Dowiązania (punkty ponownej analizy) są odrzucane, a path to rzeczywiste położenie otwartego pliku – także
    folderów nadrzędnych nie da się w tym czasie przemianować, więc uruchomiony zostanie na pewno ten plik."""

    def __init__(self, path: str):
        self.path = os.path.abspath(path)
        h = k32.CreateFileW(self.path, GENERIC_READ, FILE_SHARE_READ, None, OPEN_EXISTING,
                            FILE_FLAG_OPEN_REPARSE_POINT | FILE_FLAG_SEQUENTIAL_SCAN, None)
        if not h or h == INVALID_HANDLE:
            raise OSError(ctypes.get_last_error(), f"nie można otworzyć {self.path}")
        self.handle = h
        info = _FileInfo()
        if (not k32.GetFileInformationByHandle(h, ctypes.byref(info))
                or info.attributes & (FILE_ATTRIBUTE_DIRECTORY | FILE_ATTRIBUTE_REPARSE_POINT)):
            self.close()
            raise OSError(f"to nie jest zwykły plik: {self.path}")
        self.size = (info.size_high << 32) | info.size_low
        self.path = self._final_path()

    def _final_path(self) -> str:
        buf = ctypes.create_unicode_buffer(4096)
        n = k32.GetFinalPathNameByHandleW(self.handle, buf, len(buf), 0)
        path = buf.value if 0 < n < len(buf) else ""
        if path.startswith("\\\\?\\UNC\\"):
            path = "\\\\" + path[8:]
        elif path.startswith("\\\\?\\") and path[5:6] == ":":
            path = path[4:]
        else:
            self.close()
            raise OSError(f"nieznane położenie pliku: {self.path}")
        return path

    def sha256(self) -> str:
        if not k32.SetFilePointerEx(self.handle, 0, None, 0):
            raise OSError(ctypes.get_last_error(), "odczyt pliku")
        h = hashlib.sha256()
        buf = ctypes.create_string_buffer(1 << 20)
        n = wintypes.DWORD()
        while True:
            if not k32.ReadFile(self.handle, buf, len(buf), ctypes.byref(n), None):
                raise OSError(ctypes.get_last_error(), "odczyt pliku")
            if not n.value:
                return h.hexdigest()
            h.update(memoryview(buf)[: n.value])

    def close(self) -> None:
        h, self.handle = self.handle, None
        if h:
            k32.CloseHandle(h)

    def __enter__(self) -> "LockedFile":
        return self

    def __exit__(self, *exc) -> None:
        self.close()


def is_reparse_point(path: str) -> bool:
    try:
        return bool(os.lstat(path).st_file_attributes & FILE_ATTRIBUTE_REPARSE_POINT)
    except OSError:
        return False


def version_info(path: str) -> "tuple[tuple[int, int, int, int], str]":
    """(wersja pliku, ProductName) z zasobów .exe; brak zasobów → ((0, 0, 0, 0), "")."""
    ver = ctypes.WinDLL("version", winmode=0x800)
    empty = ((0, 0, 0, 0), "")
    size = ver.GetFileVersionInfoSizeW(path, None)
    if not size:
        return empty
    buf = ctypes.create_string_buffer(size)
    if not ver.GetFileVersionInfoW(path, 0, size, buf):
        return empty
    ptr, n = ctypes.c_void_p(), ctypes.c_uint()
    if not ver.VerQueryValueW(buf, "\\", ctypes.byref(ptr), ctypes.byref(n)) or n.value < 16:
        return empty
    ms, ls = struct.unpack_from("<II", ctypes.string_at(ptr.value + 8, 8))     # dwFileVersionMS/LS
    numbers = (ms >> 16, ms & 0xFFFF, ls >> 16, ls & 0xFFFF)
    product = ""
    if ver.VerQueryValueW(buf, "\\VarFileInfo\\Translation", ctypes.byref(ptr), ctypes.byref(n)) and n.value >= 4:
        lang, cp = struct.unpack_from("<HH", ctypes.string_at(ptr.value, 4))
        key = f"\\StringFileInfo\\{lang:04x}{cp:04x}\\ProductName"
        if ver.VerQueryValueW(buf, key, ctypes.byref(ptr), ctypes.byref(n)) and n.value:
            product = ctypes.wstring_at(ptr.value, n.value).split("\0")[0].strip()
    return numbers, product


def online() -> "bool | None":
    """True – jest Internet, False – na pewno nie ma, None – nie wiadomo (stary Windows)."""

    class _Hint(ctypes.Structure):
        _fields_ = [("level", ctypes.c_int), ("cost", ctypes.c_int), ("over_limit", ctypes.c_ubyte),
                    ("near_limit", ctypes.c_ubyte), ("roaming", ctypes.c_ubyte)]

    try:
        hint = _Hint()
        fn = ctypes.WinDLL("iphlpapi", winmode=0x800).GetNetworkConnectivityHint      # Windows 10 2004+
        if fn(ctypes.byref(hint)) == 0:
            if hint.level in (1, 2):                   # brak sieci / tylko sieć lokalna
                return False
            if hint.level in (3, 4):                   # Internet / Internet z ograniczeniami
                return True
            return None
    except (AttributeError, OSError):
        pass
    try:
        flags = wintypes.DWORD()
        return bool(ctypes.WinDLL("wininet", winmode=0x800).InternetGetConnectedState(ctypes.byref(flags), 0))
    except (AttributeError, OSError):
        return None


def mutex_exists(name: str) -> bool:
    h = k32.OpenMutexW(0x00100000, False, name)                        # SYNCHRONIZE
    if h:
        k32.CloseHandle(h)
        return True
    return ctypes.get_last_error() == 5                                # istnieje, ale bez dostępu (podniesiony instalator)


class NamedMutex:
    """Znak widoczny dla innych procesów tego użytkownika. mine = False – ma go już inny proces."""

    def __init__(self, name: str):
        self.handle = k32.CreateMutexW(None, False, name)
        self.mine = bool(self.handle) and ctypes.get_last_error() != 183       # ERROR_ALREADY_EXISTS

    def close(self) -> None:
        h, self.handle = self.handle, None
        if h:
            k32.CloseHandle(h)


def elevated() -> bool:
    """Program działa z prawami administratora."""
    try:
        return bool(ctypes.WinDLL("shell32").IsUserAnAdmin())
    except OSError:
        return False


def other_windows(exe: str) -> int:
    """Ile innych okien (z innych procesów) ma program uruchomiony z tego samego pliku .exe."""
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    proto = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    pids: "set[int]" = set()

    def cb(hwnd, _):
        if user32.IsWindowVisible(hwnd):
            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if pid.value and pid.value != os.getpid():
                pids.add(pid.value)
        return True

    user32.EnumWindows(proto(cb), 0)
    # Windows podaje położenie rzeczywiste, a program mógł zostać uruchomiony przez dowiązanie
    want = {os.path.normcase(p) for p in (os.path.abspath(exe), os.path.realpath(exe))}
    return sum(1 for pid in pids if os.path.normcase(process_image(pid)) in want)


def process_image(pid: int) -> str:
    h = k32.OpenProcess(0x1000, False, pid)                            # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return ""
    try:
        buf = ctypes.create_unicode_buffer(1024)
        n = wintypes.DWORD(len(buf))
        return buf.value if k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n)) else ""
    finally:
        k32.CloseHandle(h)


class _ShellExecuteInfo(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("fMask", ctypes.c_ulong), ("hwnd", wintypes.HWND),
                ("lpVerb", wintypes.LPCWSTR), ("lpFile", wintypes.LPCWSTR), ("lpParameters", wintypes.LPCWSTR),
                ("lpDirectory", wintypes.LPCWSTR), ("nShow", ctypes.c_int), ("hInstApp", ctypes.c_void_p),
                ("lpIDList", ctypes.c_void_p), ("lpClass", wintypes.LPCWSTR), ("hkeyClass", ctypes.c_void_p),
                ("dwHotKey", wintypes.DWORD), ("hIcon", ctypes.c_void_p), ("hProcess", ctypes.c_void_p)]


ERROR_CANCELLED = 1223


class StartedProcess:
    def __init__(self, handle):
        self.handle = handle

    def exited(self) -> "int | None":
        """Kod wyjścia albo None, gdy proces jeszcze działa."""
        if k32.WaitForSingleObject(self.handle, 0) != 0:
            return None
        code = wintypes.DWORD()
        k32.GetExitCodeProcess(self.handle, ctypes.byref(code))
        return code.value

    def close(self) -> None:
        h, self.handle = self.handle, None
        if h:
            k32.CloseHandle(h)


def start(path: str, params: str) -> StartedProcess:
    """Zwykłe uruchomienie programu („otwórz”). Zgłasza OSError (winerror 1223 = użytkownik odmówił)."""
    info = _ShellExecuteInfo()
    info.cbSize = ctypes.sizeof(info)
    info.fMask = 0x00000040 | 0x00000100 | 0x00000400       # NOCLOSEPROCESS | NOASYNC | FLAG_NO_UI
    info.lpVerb = "open"
    info.lpFile = path
    info.lpParameters = params
    info.lpDirectory = os.path.dirname(path)
    info.nShow = 1
    shell32 = ctypes.WinDLL("shell32", use_last_error=True)
    if not shell32.ShellExecuteExW(ctypes.byref(info)):
        raise ctypes.WinError(ctypes.get_last_error())
    return StartedProcess(info.hProcess)


def windows_build() -> int:
    return sys.getwindowsversion().build
