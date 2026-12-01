"""Podpis cyfrowy pliku .exe (Authenticode): czy jest ważny, ma znacznik czasu i kto jest wydawcą."""
from __future__ import annotations

import ctypes
from ctypes import wintypes
from dataclasses import dataclass

from .trust import Publisher
from .winapi import LockedFile


@dataclass(frozen=True)
class Signer:
    common_name: str
    organization: str
    country: str
    issuer_organization: str
    timestamped: bool


class _Guid(ctypes.Structure):
    _fields_ = [("a", wintypes.DWORD), ("b", wintypes.WORD), ("c", wintypes.WORD), ("d", ctypes.c_ubyte * 8)]


class _FileInfo(ctypes.Structure):
    _fields_ = [("cbStruct", wintypes.DWORD), ("path", wintypes.LPCWSTR), ("handle", ctypes.c_void_p),
                ("subject", ctypes.c_void_p)]


class _TrustData(ctypes.Structure):
    _fields_ = [("cbStruct", wintypes.DWORD), ("policy", ctypes.c_void_p), ("sip", ctypes.c_void_p),
                ("ui", wintypes.DWORD), ("revocation", wintypes.DWORD), ("union", wintypes.DWORD),
                ("file", ctypes.POINTER(_FileInfo)), ("state_action", wintypes.DWORD), ("state", ctypes.c_void_p),
                ("url", wintypes.LPCWSTR), ("flags", wintypes.DWORD), ("context", wintypes.DWORD),
                ("signature_settings", ctypes.c_void_p)]


class _ProvSigner(ctypes.Structure):
    _fields_ = [("cbStruct", wintypes.DWORD), ("verify_as_of", wintypes.FILETIME), ("cert_count", wintypes.DWORD),
                ("certs", ctypes.c_void_p), ("signer_type", wintypes.DWORD), ("signer", ctypes.c_void_p),
                ("error", wintypes.DWORD), ("counter_count", wintypes.DWORD), ("counters", ctypes.c_void_p),
                ("chain", ctypes.c_void_p)]


class _ProvCert(ctypes.Structure):
    _fields_ = [("cbStruct", wintypes.DWORD), ("cert", ctypes.c_void_p)]


# WINTRUST_ACTION_GENERIC_VERIFY_V2
_ACTION = _Guid(0x00AAC56B, 0xCD44, 0x11D0, (ctypes.c_ubyte * 8)(0x8C, 0xC2, 0x00, 0xC0, 0x4F, 0xC2, 0x95, 0xEE))
_UI_NONE, _REVOKE_NONE, _CHOICE_FILE, _VERIFY, _CLOSE = 2, 0, 1, 1, 2
_NAME_ATTR, _NAME_ISSUER = 3, 1
_OID_CN, _OID_O, _OID_C = b"2.5.4.3", b"2.5.4.10", b"2.5.4.6"


def _name(crypt32, cert, oid: bytes, flags: int = 0) -> str:
    n = crypt32.CertGetNameStringW(cert, _NAME_ATTR, flags, oid, None, 0)
    if n <= 1:
        return ""
    buf = ctypes.create_unicode_buffer(n)
    crypt32.CertGetNameStringW(cert, _NAME_ATTR, flags, oid, buf, n)
    return buf.value


def signer(file: LockedFile) -> "Signer | None":
    """Wydawca ważnego podpisu trzymanego pliku; None, gdy podpisu nie ma albo jest nieważny."""
    wintrust = ctypes.WinDLL("wintrust", winmode=0x800)
    crypt32 = ctypes.WinDLL("crypt32", winmode=0x800)
    wintrust.WinVerifyTrust.argtypes = [wintypes.HWND, ctypes.c_void_p, ctypes.c_void_p]
    wintrust.WinVerifyTrust.restype = ctypes.c_long
    wintrust.WTHelperProvDataFromStateData.argtypes = [ctypes.c_void_p]
    wintrust.WTHelperProvDataFromStateData.restype = ctypes.c_void_p
    wintrust.WTHelperGetProvSignerFromChain.argtypes = [ctypes.c_void_p, wintypes.DWORD, wintypes.BOOL,
                                                        wintypes.DWORD]
    wintrust.WTHelperGetProvSignerFromChain.restype = ctypes.POINTER(_ProvSigner)
    wintrust.WTHelperGetProvCertFromChain.argtypes = [ctypes.c_void_p, wintypes.DWORD]
    wintrust.WTHelperGetProvCertFromChain.restype = ctypes.POINTER(_ProvCert)
    crypt32.CertGetNameStringW.argtypes = [ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, ctypes.c_char_p,
                                           wintypes.LPWSTR, wintypes.DWORD]
    crypt32.CertGetNameStringW.restype = wintypes.DWORD

    fi = _FileInfo(ctypes.sizeof(_FileInfo), file.path, file.handle, None)
    td = _TrustData(cbStruct=ctypes.sizeof(_TrustData), ui=_UI_NONE, revocation=_REVOKE_NONE, union=_CHOICE_FILE,
                    file=ctypes.pointer(fi), state_action=_VERIFY)
    result = wintrust.WinVerifyTrust(None, ctypes.byref(_ACTION), ctypes.byref(td))
    try:
        if result != 0:
            return None
        prov = wintrust.WTHelperProvDataFromStateData(td.state)
        if not prov:
            return None
        sgn = wintrust.WTHelperGetProvSignerFromChain(prov, 0, False, 0)
        if not sgn or sgn.contents.error != 0 or sgn.contents.cert_count < 1:
            return None
        pc = wintrust.WTHelperGetProvCertFromChain(sgn, 0)
        if not pc or not pc.contents.cert:
            return None
        cert = pc.contents.cert
        return Signer(_name(crypt32, cert, _OID_CN), _name(crypt32, cert, _OID_O), _name(crypt32, cert, _OID_C),
                      _name(crypt32, cert, _OID_O, _NAME_ISSUER), sgn.contents.counter_count > 0)
    finally:
        td.state_action = _CLOSE
        wintrust.WinVerifyTrust(None, ctypes.byref(_ACTION), ctypes.byref(td))


def is_trusted(s: "Signer | None", publishers: "tuple[Publisher, ...]") -> bool:
    """Ważny podpis ze znacznikiem czasu, złożony przez jednego z dozwolonych wydawców."""
    return (s is not None and s.timestamped and any(
        (s.common_name, s.organization, s.country, s.issuer_organization)
        == (p.common_name, p.organization, p.country, p.issuer_organization) for p in publishers))


def file_is_trusted(file: LockedFile, publishers: "tuple[Publisher, ...]") -> bool:
    return is_trusted(signer(file), publishers)
