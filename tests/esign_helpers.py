"""Certyfikaty do testów: klucz i certyfikat żyją tylko w pamięci tego procesu – magazyn Windows zostaje nietknięty."""
from __future__ import annotations

import ctypes
import datetime
from ctypes import wintypes

from spinacz.esign import cms

_NCRYPT = ctypes.WinDLL("ncrypt", winmode=0x800)
_KERNEL = ctypes.WinDLL("kernel32", use_last_error=True)
_P = ctypes.c_void_p


class _SystemTime(ctypes.Structure):
    _fields_ = [(n, wintypes.WORD) for n in ("year", "month", "weekday", "day", "hour", "minute", "second", "ms")]


class _Extensions(ctypes.Structure):
    _fields_ = [("count", wintypes.DWORD), ("items", ctypes.POINTER(cms._Extension))]


class _KeyContext(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("handle", _P), ("spec", wintypes.DWORD)]


def _time(t: datetime.datetime) -> _SystemTime:
    return _SystemTime(t.year, t.month, 0, t.day, t.hour, t.minute, t.second, 0)


def _ok(status: int) -> None:
    assert status == 0, f"{status & 0xFFFFFFFF:08X}"


class TestCert:
    """Podpisany sam przez siebie certyfikat z kluczem ulotnym."""
    __test__ = False

    def __init__(self, name: str = "Jan Testowy", algorithm: str = "RSA", usage: "int | None" = 0x80, purposes: "tuple[bytes, ...]" = (),
                 days: "tuple[int, int]" = (-1, 30), critical: bool = False) -> None:
        c = cms.crypt32()
        c.CertStrToNameW.argtypes = [wintypes.DWORD, wintypes.LPCWSTR, wintypes.DWORD, _P, _P, ctypes.POINTER(wintypes.DWORD), _P]
        c.CertCreateSelfSignCertificate.argtypes = [_P, _P, wintypes.DWORD, _P, _P, _P, _P, _P]
        c.CertCreateSelfSignCertificate.restype = cms._PContext
        c.CertSetCertificateContextProperty.argtypes = [cms._PContext, wintypes.DWORD, wintypes.DWORD, _P]
        self._provider, self._key = _P(), _P()
        _NCRYPT.NCryptOpenStorageProvider.argtypes = [_P, wintypes.LPCWSTR, wintypes.DWORD]
        _NCRYPT.NCryptCreatePersistedKey.argtypes = [_P, _P, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD]
        _NCRYPT.NCryptSetProperty.argtypes = [_P, wintypes.LPCWSTR, _P, wintypes.DWORD, wintypes.DWORD]
        _NCRYPT.NCryptFinalizeKey.argtypes = [_P, wintypes.DWORD]
        _NCRYPT.NCryptFreeObject.argtypes = [_P]
        _ok(_NCRYPT.NCryptOpenStorageProvider(ctypes.byref(self._provider), "Microsoft Software Key Storage Provider", 0))
        _ok(_NCRYPT.NCryptCreatePersistedKey(self._provider, ctypes.byref(self._key), algorithm, None, 0, 0))
        if algorithm == "RSA":
            bits = wintypes.DWORD(2048)
            _ok(_NCRYPT.NCryptSetProperty(self._key, "Length", ctypes.byref(bits), 4, 0))
        _ok(_NCRYPT.NCryptFinalizeKey(self._key, 0x40))
        size = wintypes.DWORD(0)
        c.CertStrToNameW(1, f'CN="{name}", O="Firma"', 3, None, None, ctypes.byref(size), None)
        buf = ctypes.create_string_buffer(size.value)
        assert c.CertStrToNameW(1, f'CN="{name}", O="Firma"', 3, None, buf, ctypes.byref(size), None)
        subject = cms._Blob(size.value, ctypes.cast(buf, ctypes.POINTER(ctypes.c_ubyte)))
        exts = []
        if usage is not None:
            exts.append(cms._Extension(cms._OID_KEY_USAGE, True, cms._Blob.of(cms.tlv(0x03, bytes([0, usage])))))
        if purposes:
            exts.append(cms._Extension(cms._OID_EKU, critical, cms._Blob.of(cms.tlv(0x30, *(cms._oid(p) for p in purposes)))))
        array = (cms._Extension * max(1, len(exts)))(*exts)
        extensions = _Extensions(len(exts), array)
        alg = cms._Alg(b"1.2.840.113549.1.1.11" if algorithm == "RSA" else b"1.2.840.10045.4.3.2")
        now = datetime.datetime.now(datetime.timezone.utc)
        start, end = (_time(now + datetime.timedelta(days=d)) for d in days)
        self.ctx = c.CertCreateSelfSignCertificate(self._key, ctypes.byref(subject), 2, None, ctypes.byref(alg), ctypes.byref(start),
                                                   ctypes.byref(end), ctypes.byref(extensions))     # 2 = NO_KEY_INFO
        assert self.ctx, hex(ctypes.get_last_error())
        key = _KeyContext(ctypes.sizeof(_KeyContext), self._key, 0xFFFFFFFF)
        assert c.CertSetCertificateContextProperty(self.ctx, cms._KEY_CONTEXT, 1, ctypes.byref(key))    # 1 = klucza nie zwalniać

    @property
    def cert(self) -> cms.Certificate:
        return cms.describe(self.ctx)

    def signer(self) -> cms.Signer:
        return cms.Signer(self.ctx)

    def close(self) -> None:
        cms.crypt32().CertFreeCertificateContext(self.ctx)
        _NCRYPT.NCryptFreeObject(self._key)
        _NCRYPT.NCryptFreeObject(self._provider)
