"""Programy, w których można napisać wiadomość e-mail (lista Windows dla adresów mailto:). Przeglądarki są pomijane, chyba że
właśnie którąś z nich użytkownik wybrał w Windows do poczty. Wybrany program pokazuje okno nowej wiadomości – wysyła ją
użytkownik. Bez Qt; układy interfejsów: Windows SDK 10.0.26100, shobjidl_core.h."""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import os
import sys
from contextlib import contextmanager
from typing import NamedTuple

from .winshare import GUID, HR, P, Ptr, ShareError, _call, _check

IID_IEnumAssocHandlers = "973810ae-9599-4b88-9e4d-6ee98c9552da"
IID_IShellItem = "43826d1e-e718-42ee-bc55-a1e261c37bfe"
IID_IDataObject = "0000010e-0000-0000-c000-000000000046"
BHID_DataObject = "b8c0bd9f-ed24-455c-83e6-d5390c4fe8c4"
MAX_PROGRAMS = 30
_IS_PROTOCOL = 0x1000                                       # ASSOCF_IS_PROTOCOL
_EXECUTABLE, _APPID = 2, 21                                 # ASSOCSTR_…


class Program(NamedTuple):
    name: str                                               # do pokazania
    key: str                                                # nazwa dla Windows: ścieżka programu albo nazwa aplikacji ze sklepu
    icon: str                                               # plik z ikoną


@contextmanager
def _apartment():
    ole = ctypes.WinDLL("ole32")
    started = ole.CoInitializeEx(None, 2) >= 0              # COINIT_APARTMENTTHREADED
    try:
        yield
    finally:
        if started:
            ole.CoUninitialize()


def _handlers(protocol: str) -> "list[Ptr]":
    f = ctypes.WinDLL("shell32").SHAssocEnumHandlersForProtocolByApplication
    f.argtypes, f.restype = [wt.LPCWSTR, P, P], HR
    out = P()
    _check(f(protocol, ctypes.byref(GUID.of(IID_IEnumAssocHandlers)), ctypes.byref(out)), "SHAssocEnumHandlers")
    every, found = Ptr(out), []
    while len(found) < MAX_PROGRAMS:
        one, n = P(), wt.ULONG()
        if _call(every.p, 3, 1, ctypes.byref(one), ctypes.byref(n), types=(wt.ULONG, P, P)) != 0 or not one.value:
            return found
        found.append(Ptr(one))
    return found


def _text(handler: Ptr, index: int, *types) -> str:
    free = ctypes.WinDLL("ole32").CoTaskMemFree
    free.argtypes, free.restype = [P], None
    s, extra = P(), ctypes.c_int()
    args = (ctypes.byref(s), ctypes.byref(extra)) if types else (ctypes.byref(s),)
    if _call(handler.p, index, *args, types=(P, *types)) < 0 or not s.value:
        return ""
    try:
        return ctypes.wstring_at(s.value)
    finally:
        free(s)


def _key(handler: Ptr) -> str:
    return _text(handler, 3)                                # GetName


def _icon(handler: Ptr) -> str:
    """Plik z ikoną; aplikacje ze sklepu podają odwołanie do zasobu."""
    path = _text(handler, 5, P)                             # GetIconLocation
    if path.startswith("@"):
        f = ctypes.WinDLL("shlwapi").SHLoadIndirectString
        f.argtypes, f.restype = [wt.LPCWSTR, wt.LPWSTR, wt.UINT, P], HR
        buf = ctypes.create_unicode_buffer(1024)
        path = buf.value if f(path, buf, len(buf), None) >= 0 else ""
    return local(path)


def local(path: str) -> str:
    """Ścieżka pliku na tym komputerze (udział sieciowy oznaczałby sięganie do sieci przy samym pokazaniu listy); inaczej pusta."""
    return path if os.path.isabs(path) and not path.replace("/", "\\").startswith("\\\\") else ""


def _default() -> "set[str]":
    """Program wybrany w Windows do poczty (ścieżka albo nazwa aplikacji)."""
    f = ctypes.WinDLL("shlwapi").AssocQueryStringW
    f.argtypes, f.restype = [wt.DWORD, ctypes.c_int, wt.LPCWSTR, wt.LPCWSTR, wt.LPWSTR, ctypes.POINTER(wt.DWORD)], HR
    out = set()
    for what in (_EXECUTABLE, _APPID):
        buf, n = ctypes.create_unicode_buffer(1024), wt.DWORD(1024)
        if f(_IS_PROTOCOL, what, "mailto", None, buf, ctypes.byref(n)) >= 0 and buf.value:
            out.add(buf.value.lower())
    return out


def choose(found: "list[Program]", browsers: "set[str]", default: "set[str]") -> "list[Program]":
    """Bez przeglądarek i powtórzeń, domyślny pierwszy."""
    out: "dict[str, Program]" = {}
    for p in found:
        mine = p.key.lower() in default
        if p.name and p.key and (mine or p.key.lower() not in browsers):
            out.setdefault(p.key.lower(), p)
    return sorted(out.values(), key=lambda p: (p.key.lower() not in default, p.name.casefold()))


def programs() -> "list[Program]":
    if sys.platform != "win32":
        return []
    with _apartment():
        try:
            found = [Program(_text(h, 4), _key(h), _icon(h)) for h in _handlers("mailto")]
            return choose(found, {_key(h).lower() for h in _handlers("https")}, _default())
        except (ShareError, OSError, AttributeError):
            return []


def compose(program: Program, address: str) -> bool:
    """Nowa wiadomość do address w wybranym programie. Wywoływać w wątku pobocznym: program bywa, że długo się uruchamia."""
    if sys.platform != "win32":
        return False
    with _apartment():                                      # wskaźniki COM znikają, zanim skończy się apartament
        try:
            return _compose(program.key, address)
        except (ShareError, OSError, AttributeError):
            return False


def _compose(key: str, address: str) -> bool:
    handler = next((h for h in _handlers("mailto") if _key(h) == key), None)
    if handler is None:
        return False
    f = ctypes.WinDLL("shell32").SHCreateItemFromParsingName
    f.argtypes, f.restype = [wt.LPCWSTR, P, P, P], HR
    out = P()
    _check(f("mailto:" + address, None, ctypes.byref(GUID.of(IID_IShellItem)), ctypes.byref(out)), "SHCreateItem")
    data = Ptr(out).get("BindToHandler", 3, None, ctypes.byref(GUID.of(BHID_DataObject)),
                        ctypes.byref(GUID.of(IID_IDataObject)), types=(P, P, P))
    handler.call("Invoke", 8, data.p, types=(P,))
    return True
