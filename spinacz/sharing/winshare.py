"""Arkusz „Udostępnij” Windows 10/11 (IDataTransferManagerInterop) przez ctypes. Układy interfejsów: Windows SDK 10.0.26100,
windows.applicationmodel.datatransfer.h, windows.storage.h, shobjidl_core.h.

file(path) wolno wołać w dowolnym wątku; show() – w wątku okna.
"""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import sys
import threading
import time
import uuid
from collections import deque

P = ctypes.c_void_p
HR = ctypes.c_long

IID_IUnknown = "00000000-0000-0000-c000-000000000046"
IID_IAgileObject = "94ea2b94-e9cc-49e0-c0ff-ee64ca8f5b90"
IID_IInspectable = "af86e2e0-b12d-4c6a-9c5a-d7aa65101e90"
IID_IDataTransferManagerInterop = "3a3dcd6c-3eab-43dc-bcde-45671ce800c8"
IID_IDataTransferManager = "a5caee9b-8708-49d1-8d36-67d25a8da00c"
IID_DataRequestedHandler = "ec6f9cc8-46d0-5e0e-b4d2-7d7773ae37a0"
IID_IStorageFileStatics = "5984c710-daf2-43c8-8bb4-a4d3eacfd03f"
IID_IStorageItem = "4207a996-ca2f-42f7-bde8-8b10457a7f30"
IID_IAsyncInfo = "00000036-0000-0000-c000-000000000046"
IID_IIterable = "bb8b8418-65d1-544b-b083-6d172f568c73"      # IIterable<IStorageItem>
IID_IIterator = "05b487c2-3830-5d3c-98da-25fa11542dbd"

S_OK, E_NOINTERFACE, E_BOUNDS, E_FAIL = 0, -2147467262, -2147483637, -2147467259
FILE_TIMEOUT = 10.0


class ShareError(Exception):
    pass


class GUID(ctypes.Structure):
    _fields_ = [("b", ctypes.c_ubyte * 16)]

    @classmethod
    def of(cls, text: str) -> "GUID":
        return cls.from_buffer_copy(uuid.UUID(text).bytes_le)


def _check(hr: int, what: str) -> None:
    if hr < 0:
        raise ShareError(f"{what} 0x{hr & 0xFFFFFFFF:08x}")


_libs = None


def _com():
    global _libs
    if _libs is None:
        dll = ctypes.WinDLL("combase")
        dll.RoInitialize.argtypes = [ctypes.c_int]
        dll.RoGetActivationFactory.argtypes = [P, P, P]
        dll.RoActivateInstance.argtypes = [P, P]
        dll.WindowsCreateString.argtypes = [wt.LPCWSTR, wt.UINT, P]
        dll.WindowsDeleteString.argtypes = [P]
        for f in (dll.RoInitialize, dll.RoGetActivationFactory, dll.RoActivateInstance, dll.WindowsCreateString):
            f.restype = HR
        _libs = dll
    return _libs


class _HString:
    def __init__(self, text: str) -> None:
        self.h = P()
        n = len(text.encode("utf-16-le")) // 2
        _check(_com().WindowsCreateString(text, n, ctypes.byref(self.h)), "WindowsCreateString")

    def __enter__(self):
        return self.h

    def __exit__(self, *_exc) -> None:
        _com().WindowsDeleteString(self.h)


def _call(obj, index: int, *args, types=()) -> int:
    """Metoda numer index z tablicy obiektu COM."""
    table = ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(P)))[0]
    return ctypes.WINFUNCTYPE(HR, P, *types)(table[index])(obj, *args)


class Ptr:
    """Wskaźnik COM zwalniany razem z obiektem Pythona."""

    def __init__(self, value: P) -> None:
        self.p = value

    def call(self, what: str, index: int, *args, types=()) -> None:
        _check(_call(self.p, index, *args, types=types), what)

    def get(self, what: str, index: int, *args, types=()) -> "Ptr":
        out = P()
        _check(_call(self.p, index, *args, ctypes.byref(out), types=(*types, P)), what)
        if not out.value:
            raise ShareError(what)
        return Ptr(out)

    def query(self, iid: str) -> "Ptr":
        return self.get("QueryInterface", 0, ctypes.byref(GUID.of(iid)), types=(P,))

    def __del__(self) -> None:
        try:
            if self.p and not sys.is_finalizing():
                _call(self.p, 2)
        except Exception:
            pass


def _factory(name: str, iid: str) -> Ptr:
    out = P()
    with _HString(name) as h:
        _check(_com().RoGetActivationFactory(h, ctypes.byref(GUID.of(iid)), ctypes.byref(out)), name)
    return Ptr(out)


# --------------------------------------------------------------- obiekty Pythona

class _Object:
    """Obiekt COM w Pythonie; istnieje tak długo, jak ktoś trzyma do niego odwołanie COM albo Pythona."""
    IIDS: "tuple[str, ...]" = ()
    INSPECTABLE = False
    _alive: "dict[int, _Object]" = {}
    _dead: "deque[_Object]" = deque(maxlen=32)              # zwolnione w trakcie własnej metody – znikają później
    _lock = threading.RLock()                               # zwalnianie obiektów może zajść w trakcie zwalniania

    def __init__(self) -> None:
        self._refs = 0
        methods = [(HR, (P, P), self._query), (ctypes.c_ulong, (), self._add), (ctypes.c_ulong, (), self._release)]
        if self.INSPECTABLE:
            methods += [(HR, (P, P), self._iids), (HR, (P,), self._null), (HR, (P,), self._trust)]
        methods += self.methods()
        self._calls = [ctypes.WINFUNCTYPE(res, P, *args)(self._safe(fn, res)) for res, args, fn in methods]
        self._table = (P * len(self._calls))(*(ctypes.cast(c, P) for c in self._calls))
        self._cell = P(ctypes.addressof(self._table))
        self.address = ctypes.addressof(self._cell)
        self._known = {uuid.UUID(i).bytes_le for i in (IID_IUnknown, IID_IAgileObject, *self.IIDS)}
        if self.INSPECTABLE:
            self._known.add(uuid.UUID(IID_IInspectable).bytes_le)

    def methods(self) -> list:
        return []

    @staticmethod
    def _safe(fn, res):
        def call(_this, *args):
            try:
                return fn(*args)
            except Exception:
                return E_FAIL if res is HR else 0
        return call

    def _query(self, iid, out) -> int:
        target = ctypes.cast(out, ctypes.POINTER(P))
        if ctypes.string_at(iid, 16) in self._known:
            self._add()
            target[0] = self.address
            return S_OK
        target[0] = None
        return E_NOINTERFACE

    def _add(self) -> int:
        with _Object._lock:
            self._refs += 1
            _Object._alive[id(self)] = self
            return self._refs

    def _release(self) -> int:
        with _Object._lock:
            self._refs -= 1
            if self._refs <= 0:
                _Object._dead.append(self)
                _Object._alive.pop(id(self), None)
            return max(0, self._refs)

    @staticmethod
    def _iids(count, out) -> int:
        ctypes.cast(count, ctypes.POINTER(wt.ULONG))[0] = 0
        ctypes.cast(out, ctypes.POINTER(P))[0] = None
        return S_OK

    @staticmethod
    def _null(out) -> int:
        ctypes.cast(out, ctypes.POINTER(P))[0] = None
        return S_OK

    @staticmethod
    def _trust(out) -> int:
        ctypes.cast(out, ctypes.POINTER(ctypes.c_int))[0] = 0
        return S_OK


class _Iterator(_Object):
    IIDS = (IID_IIterator,)
    INSPECTABLE = True

    def __init__(self, items: "list[Ptr]") -> None:
        self.items, self.at = items, 0
        super().__init__()

    def methods(self) -> list:
        return [(HR, (P,), self._current), (HR, (P,), self._has), (HR, (P,), self._next),
                (HR, (ctypes.c_uint, P, P), self._many)]

    @staticmethod
    def _bool(out, value: bool) -> int:
        ctypes.cast(out, ctypes.POINTER(ctypes.c_ubyte))[0] = int(value)
        return S_OK

    def _put(self, out, index: int, item: Ptr) -> None:
        _call(item.p, 1)                                    # AddRef – odbiorca zwolni
        ctypes.cast(out, ctypes.POINTER(P))[index] = item.p

    def _current(self, out) -> int:
        if self.at >= len(self.items):
            ctypes.cast(out, ctypes.POINTER(P))[0] = None
            return E_BOUNDS
        self._put(out, 0, self.items[self.at])
        return S_OK

    def _has(self, out) -> int:
        return self._bool(out, self.at < len(self.items))

    def _next(self, out) -> int:
        self.at = min(self.at + 1, len(self.items))
        return self._bool(out, self.at < len(self.items))

    def _many(self, capacity, out, count) -> int:
        n = min(capacity, len(self.items) - self.at)
        for i in range(n):
            self._put(out, i, self.items[self.at + i])
        self.at += n
        ctypes.cast(count, ctypes.POINTER(ctypes.c_uint))[0] = n
        return S_OK


class _Iterable(_Object):
    IIDS = (IID_IIterable,)
    INSPECTABLE = True

    def __init__(self, items: "list[Ptr]") -> None:
        self.items = items
        super().__init__()

    def methods(self) -> list:
        return [(HR, (P,), self._first)]

    def _first(self, out) -> int:
        it = _Iterator(self.items)
        it._add()
        ctypes.cast(out, ctypes.POINTER(P))[0] = it.address
        return S_OK


class _Handler(_Object):
    IIDS = (IID_DataRequestedHandler,)

    def __init__(self, fn) -> None:
        self.fn = fn
        super().__init__()

    def methods(self) -> list:
        return [(HR, (P, P), self._invoke)]

    def _invoke(self, _sender, args) -> int:
        self.fn(args)
        return S_OK


# ------------------------------------------------------------------------ API

def file(path: str) -> Ptr:
    """Plik jako IStorageItem (StorageFile.GetFileFromPathAsync). Czeka – wołać w wątku pobocznym."""
    _com().RoInitialize(1)                                  # MTA; w wątku już zainicjowanym bez znaczenia
    statics = _factory("Windows.Storage.StorageFile", IID_IStorageFileStatics)
    with _HString(path) as h:
        op = statics.get("GetFileFromPathAsync", 6, h, types=(P,))
    info = op.query(IID_IAsyncInfo)
    end = time.monotonic() + FILE_TIMEOUT
    status = ctypes.c_int(0)
    while True:
        info.call("get_Status", 7, ctypes.byref(status), types=(P,))
        if status.value:
            break
        if time.monotonic() > end:
            raise ShareError("timeout")
        time.sleep(0.01)
    return op.get("GetResults", 8).query(IID_IStorageItem)


def fill(package: Ptr, items: "list[Ptr]", title: str) -> None:
    """Wkłada pliki i tytuł do DataPackage."""
    props = package.get("get_Properties", 7)
    with _HString(title) as h:
        props.call("put_Title", 7, h, types=(P,))
    package.call("put_RequestedOperation", 9, 1, types=(ctypes.c_int,))      # kopia
    it = _Iterable(items)
    it._add()
    try:
        package.call("SetStorageItemsReadOnly", 22, P(it.address), types=(P,))
    finally:
        it._release()


_managers: "dict[int, tuple]" = {}                          # okno → (menedżer, obsługa, token)


def supported() -> bool:
    try:
        _com().RoInitialize(0)
        _factory("Windows.ApplicationModel.DataTransfer.DataTransferManager", IID_IDataTransferManagerInterop)
        return True
    except (ShareError, OSError, AttributeError):
        return False


def close() -> None:
    """Przed końcem programu: Windows nie woła już naszych obiektów."""
    while _managers:
        manager, _handler, token = _managers.popitem()[1]
        try:
            _call(manager.p, 7, token, types=(ctypes.c_int64,))
        except (OSError, ValueError):
            pass


def show(hwnd: int, items: "list[Ptr]", title: str) -> None:
    """Otwiera arkusz „Udostępnij” nad oknem."""
    _com().RoInitialize(0)
    interop = _factory("Windows.ApplicationModel.DataTransfer.DataTransferManager", IID_IDataTransferManagerInterop)
    old = _managers.pop(hwnd, None)
    if old is not None:
        _call(old[0].p, 7, old[2], types=(ctypes.c_int64,))
    manager = interop.get("GetForWindow", 3, wt.HWND(hwnd), ctypes.byref(GUID.of(IID_IDataTransferManager)),
                          types=(wt.HWND, P))

    def requested(args) -> None:
        request = P()
        _check(_call(P(args), 6, ctypes.byref(request), types=(P,)), "get_Request")
        fill(Ptr(request).get("get_Data", 6), items, title)

    handler = _Handler(requested)
    handler._add()
    token = ctypes.c_int64()
    try:
        manager.call("add_DataRequested", 6, P(handler.address), ctypes.byref(token), types=(P, P))
    finally:
        handler._release()
    _managers[hwnd] = (manager, handler, token)
    interop.call("ShowShareUIForWindow", 4, wt.HWND(hwnd), types=(wt.HWND,))
