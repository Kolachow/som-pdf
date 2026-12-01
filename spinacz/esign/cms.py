"""Certyfikaty z magazynu Windows i podpis CMS (PAdES). Magazyn jest tylko czytany, a klucz prywatny nigdy nie opuszcza
Windows – o PIN albo kod pyta okno dostawcy certyfikatu (karta, SimplySign, Windows)."""
from __future__ import annotations

import ctypes
import datetime
import hashlib
import re
from ctypes import wintypes
from dataclasses import dataclass, field
from typing import Iterable

_X509, _PKCS7 = 0x1, 0x10000
_ENC = _X509 | _PKCS7
_STORE_SYSTEM_W, _CURRENT_USER, _READONLY, _EXISTING = 10, 1 << 16, 0x8000, 0x4000
_KEY_PROV_INFO, _NCRYPT_HANDLE, _KEY_CONTEXT = 2, 78, 5
_NAME_SIMPLE, _NAME_ISSUER = 4, 1
_OID_SHA256 = b"2.16.840.1.101.3.4.2.1"
_OID_EC, _OID_ECDSA_SHA256 = b"1.2.840.10045.2.1", b"1.2.840.10045.4.3.2"
_OID_SIGNING_CERT_V2 = b"1.2.840.113549.1.9.16.2.47"
_OID_TIMESTAMP = b"1.2.840.113549.1.9.16.2.14"
_OID_KEY_USAGE, _OID_EKU = b"2.5.29.15", b"2.5.29.37"
# cele certyfikatu, do których należy podpisywanie dokumentów: poczta, dokumenty (RFC 9336, Microsoft, Adobe), dowolny
_DOCUMENTS = {"1.3.6.1.5.5.7.3.4", "1.3.6.1.5.5.7.3.36", "1.3.6.1.4.1.311.10.3.12", "1.2.840.113583.1.1.5", "2.5.29.37.0"}
_CANCELLED = {0x800704C7, 0x8010006E, 0x80090036}           # ERROR_CANCELLED, SCARD_W_CANCELLED_BY_USER, NTE_USER_CANCELLED
_NO_KEY = {0x8009000D, 0x80090016, 0x8009000B, 0x80090014, 0x8009200B, 0x80090030, 0x80090019, 0x8010000C, 0x80100069,
           0x80100009, 0x8010002E, 0x8009001D}              # brak klucza, karty albo czytnika
_BAD_PIN = {0x8010006B, 0x8010006C, 0x80090015}             # zły PIN, karta zablokowana

_GUID = re.compile(r"[0-9A-Fa-f]{8}(-[0-9A-Fa-f]{4}){3}-[0-9A-Fa-f]{12}")

EXPIRED, FUTURE, PURPOSE = "expired", "future", "purpose"


class SignError(Exception):
    """code: cancelled, key, pin, sign, verify, timestamp, gone."""

    def __init__(self, code: str, number: int = 0) -> None:
        super().__init__(f"{code} {number:08X}")
        self.code, self.number = code, number


@dataclass(frozen=True)
class Certificate:
    subject: str
    issuer: str
    since: datetime.datetime                                # UTC
    until: datetime.datetime
    der: bytes = field(repr=False)
    reason: str = ""                                        # dlaczego nie da się nim podpisać dokumentu

    @property
    def thumb(self) -> str:
        return hashlib.sha256(self.der).hexdigest()


class _Blob(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("data", ctypes.POINTER(ctypes.c_ubyte))]

    @classmethod
    def of(cls, data: bytes) -> "_Blob":
        b = cls(len(data), ctypes.cast(ctypes.create_string_buffer(data, len(data)), ctypes.POINTER(ctypes.c_ubyte)))
        return b

    def bytes(self) -> bytes:
        return ctypes.string_at(self.data, self.size) if self.size else b""


class _Alg(ctypes.Structure):
    _fields_ = [("oid", ctypes.c_char_p), ("params", _Blob)]


class _Bits(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("data", ctypes.POINTER(ctypes.c_ubyte)), ("unused", wintypes.DWORD)]


class _PublicKey(ctypes.Structure):
    _fields_ = [("alg", _Alg), ("key", _Bits)]


class _Extension(ctypes.Structure):
    _fields_ = [("oid", ctypes.c_char_p), ("critical", wintypes.BOOL), ("value", _Blob)]


class _CertInfo(ctypes.Structure):
    _fields_ = [("version", wintypes.DWORD), ("serial", _Blob), ("alg", _Alg), ("issuer", _Blob), ("since", wintypes.FILETIME),
                ("until", wintypes.FILETIME), ("subject", _Blob), ("key", _PublicKey), ("issuer_id", _Bits), ("subject_id", _Bits),
                ("ext_count", wintypes.DWORD), ("exts", ctypes.POINTER(_Extension))]


class Context(ctypes.Structure):
    """CERT_CONTEXT."""
    _fields_ = [("encoding", wintypes.DWORD), ("data", ctypes.POINTER(ctypes.c_ubyte)), ("size", wintypes.DWORD),
                ("info", ctypes.POINTER(_CertInfo)), ("store", ctypes.c_void_p)]


_PContext = ctypes.POINTER(Context)


class _Attribute(ctypes.Structure):
    _fields_ = [("oid", ctypes.c_char_p), ("count", wintypes.DWORD), ("values", ctypes.POINTER(_Blob))]


class _SignPara(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("encoding", wintypes.DWORD), ("cert", _PContext), ("hash", _Alg),
                ("hash_aux", ctypes.c_void_p), ("cert_count", wintypes.DWORD), ("certs", ctypes.POINTER(_PContext)),
                ("crl_count", wintypes.DWORD), ("crls", ctypes.c_void_p), ("auth_count", wintypes.DWORD),
                ("auth", ctypes.POINTER(_Attribute)), ("unauth_count", wintypes.DWORD), ("unauth", ctypes.POINTER(_Attribute)),
                ("flags", wintypes.DWORD), ("content_type", wintypes.DWORD), ("key_alg", _Alg), ("key_aux", ctypes.c_void_p)]


class _VerifyPara(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("encoding", wintypes.DWORD), ("prov", ctypes.c_void_p), ("getter", ctypes.c_void_p),
                ("arg", ctypes.c_void_p)]


class _ChainElement(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("cert", _PContext), ("error", wintypes.DWORD), ("info", wintypes.DWORD)]


class _SimpleChain(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("error", wintypes.DWORD), ("info", wintypes.DWORD), ("count", wintypes.DWORD),
                ("elements", ctypes.POINTER(ctypes.POINTER(_ChainElement)))]


class _Chain(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("error", wintypes.DWORD), ("info", wintypes.DWORD), ("count", wintypes.DWORD),
                ("chains", ctypes.POINTER(ctypes.POINTER(_SimpleChain)))]


class _Usage(ctypes.Structure):
    _fields_ = [("count", wintypes.DWORD), ("oids", ctypes.POINTER(ctypes.c_char_p))]


class _ChainPara(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("type", wintypes.DWORD), ("usage", _Usage)]


class _TimestampPara(ctypes.Structure):
    _fields_ = [("policy", ctypes.c_char_p), ("certs", wintypes.BOOL), ("nonce", _Blob), ("ext_count", wintypes.DWORD),
                ("exts", ctypes.c_void_p)]


class _TimestampContext(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("data", ctypes.POINTER(ctypes.c_ubyte)), ("info", ctypes.c_void_p)]


class _Unauth(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("signer", wintypes.DWORD), ("blob", _Blob)]


def _lib(name: str, functions: dict) -> ctypes.WinDLL:
    dll = ctypes.WinDLL(name, winmode=0x800, use_last_error=True)
    for fn, (res, *args) in functions.items():
        f = getattr(dll, fn)
        f.restype, f.argtypes = res, args
    return dll


_P, _D, _B, _S = ctypes.c_void_p, wintypes.DWORD, wintypes.BOOL, ctypes.c_char_p
_PD, _PB = ctypes.POINTER(wintypes.DWORD), ctypes.POINTER(ctypes.c_ubyte)
_loaded: "dict[str, ctypes.WinDLL]" = {}


def crypt32() -> ctypes.WinDLL:
    if "crypt32" not in _loaded:
        _loaded["crypt32"] = _lib("crypt32", {
            "CertOpenStore": (_P, _P, _D, _P, _D, _P),
            "CertCloseStore": (_B, _P, _D),
            "CertEnumCertificatesInStore": (_PContext, _P, _PContext),
            "CertDuplicateCertificateContext": (_PContext, _PContext),
            "CertFreeCertificateContext": (_B, _PContext),
            "CertGetCertificateContextProperty": (_B, _PContext, _D, _P, _PD),
            "CertGetNameStringW": (_D, _PContext, _D, _D, _P, wintypes.LPWSTR, _D),
            "CertGetIntendedKeyUsage": (_B, _D, ctypes.POINTER(_CertInfo), _PB, _D),
            "CertGetEnhancedKeyUsage": (_B, _PContext, _D, _P, _PD),
            "CertGetCertificateChain": (_B, _P, _PContext, _P, _P, ctypes.POINTER(_ChainPara), _D, _P, ctypes.POINTER(ctypes.POINTER(_Chain))),
            "CertFreeCertificateChain": (None, ctypes.POINTER(_Chain)),
            "CryptAcquireCertificatePrivateKey": (_B, _PContext, _D, _P, ctypes.POINTER(ctypes.c_void_p), _PD, ctypes.POINTER(wintypes.BOOL)),
            "CryptSignMessage": (_B, ctypes.POINTER(_SignPara), _B, _D, ctypes.POINTER(_P), _PD, _P, _PD),
            "CryptVerifyDetachedMessageSignature": (_B, ctypes.POINTER(_VerifyPara), _D, _P, _D, _D, ctypes.POINTER(_P), _PD,
                                                    ctypes.POINTER(_PContext)),
            "CryptMsgOpenToDecode": (_P, _D, _D, _D, _P, _P, _P),
            "CryptMsgUpdate": (_B, _P, _P, _D, _B),
            "CryptMsgGetParam": (_B, _P, _D, _D, _P, _PD),
            "CryptMsgControl": (_B, _P, _D, _D, _P),
            "CryptMsgClose": (_B, _P),
            "CryptRetrieveTimeStamp": (_B, wintypes.LPCWSTR, _D, _D, _S, ctypes.POINTER(_TimestampPara), _P, _D,
                                       ctypes.POINTER(ctypes.POINTER(_TimestampContext)), ctypes.POINTER(_PContext), ctypes.POINTER(_P)),
            "CryptMemFree": (None, _P),
        })
    return _loaded["crypt32"]


def _failed(code: str) -> SignError:
    number = ctypes.get_last_error() & 0xFFFFFFFF
    if number in _CANCELLED:
        return SignError("cancelled", number)
    if number in _BAD_PIN:
        return SignError("pin", number)
    if code == "sign" and number in _NO_KEY:
        return SignError("key", number)
    return SignError(code, number)


# ---- certyfikaty ------------------------------------------------------------------------------

def _moment(t: wintypes.FILETIME) -> datetime.datetime:
    ticks = (t.dwHighDateTime << 32) | t.dwLowDateTime
    try:
        return datetime.datetime(1601, 1, 1, tzinfo=datetime.timezone.utc) + datetime.timedelta(microseconds=ticks // 10)
    except OverflowError:
        return datetime.datetime.max.replace(tzinfo=datetime.timezone.utc)


def _name(ctx, flags: int = 0) -> str:
    c = crypt32()
    n = c.CertGetNameStringW(ctx, _NAME_SIMPLE, flags, None, None, 0)
    buf = ctypes.create_unicode_buffer(max(1, n))
    c.CertGetNameStringW(ctx, _NAME_SIMPLE, flags, None, buf, n)
    return buf.value.strip()


def _has_key(ctx) -> bool:
    size = wintypes.DWORD(0)
    return any(crypt32().CertGetCertificateContextProperty(ctx, prop, None, ctypes.byref(size))
               for prop in (_KEY_PROV_INFO, _KEY_CONTEXT, _NCRYPT_HANDLE))


def _purpose(ctx) -> bool:
    """Czy certyfikat pozwala podpisywać dokumenty."""
    c, info = crypt32(), ctx.contents.info
    oids = {info.contents.exts[i].oid for i in range(info.contents.ext_count)}
    if _OID_KEY_USAGE in oids:
        usage = (ctypes.c_ubyte * 2)()
        c.CertGetIntendedKeyUsage(_ENC, info, usage, 2)
        if not usage[0] & 0xC0:                             # digitalSignature, nonRepudiation
            return False
    if _OID_EKU in oids:
        size = wintypes.DWORD(0)
        if not c.CertGetEnhancedKeyUsage(ctx, 2, None, ctypes.byref(size)):     # CERT_FIND_EXT_ONLY
            return False
        buf = ctypes.create_string_buffer(size.value)
        if not c.CertGetEnhancedKeyUsage(ctx, 2, buf, ctypes.byref(size)):
            return False
        u = ctypes.cast(buf, ctypes.POINTER(_Usage)).contents
        if not {u.oids[i].decode("ascii", "replace") for i in range(u.count)} & _DOCUMENTS:
            return False
    return True


def der_of(ctx) -> bytes:
    return ctypes.string_at(ctx.contents.data, ctx.contents.size)


def describe(ctx, now: "datetime.datetime | None" = None) -> Certificate:
    info = ctx.contents.info.contents
    now = now or datetime.datetime.now(datetime.timezone.utc)
    since, until = _moment(info.since), _moment(info.until)
    reason = EXPIRED if now > until else FUTURE if now < since else "" if _purpose(ctx) else PURPOSE
    return Certificate(_name(ctx), _name(ctx, _NAME_ISSUER), since, until, der_of(ctx), reason)


class _Store:
    """Osobiste certyfikaty użytkownika, tylko do odczytu."""

    def __enter__(self):
        self.handle = crypt32().CertOpenStore(_STORE_SYSTEM_W, _ENC, None, _CURRENT_USER | _READONLY | _EXISTING,
                                              ctypes.create_unicode_buffer("MY"))
        return self

    def __iter__(self) -> "Iterable":
        c, ctx = crypt32(), None
        try:
            while self.handle:
                ctx = c.CertEnumCertificatesInStore(self.handle, ctx)
                if not ctx:
                    return
                yield ctx                                   # ważny do następnego obrotu
        finally:
            if ctx:                                         # przerwane wcześniej
                c.CertFreeCertificateContext(ctx)

    def __exit__(self, *_exc) -> None:
        if self.handle:
            crypt32().CertCloseStore(self.handle, 0)


def certificates() -> "list[Certificate]":
    """Certyfikaty z kluczem prywatnym: najpierw te, którymi da się podpisać."""
    out: "dict[str, Certificate]" = {}
    with _Store() as store:
        for ctx in store:
            try:
                if _has_key(ctx):
                    cert = describe(ctx)
                    if cert.subject == cert.issuer and _GUID.search(cert.subject):
                        continue                            # techniczny certyfikat programu albo komputera
                    out[cert.thumb] = cert
            except (OSError, ValueError):
                continue
    return sorted(out.values(), key=lambda x: (bool(x.reason), x.subject.casefold(), -x.until.timestamp()))


class Signer:
    """Certyfikat gotowy do podpisu. with Signer.of(cert) as s: s.sign(…)"""

    def __init__(self, ctx) -> None:
        self.ctx = crypt32().CertDuplicateCertificateContext(ctx)
        self.der = der_of(self.ctx)

    @classmethod
    def of(cls, cert: Certificate) -> "Signer":
        with _Store() as store:
            for ctx in store:
                if der_of(ctx) == cert.der and _has_key(ctx):
                    found = cls(ctx)
                    break
            else:
                raise SignError("gone")
        return found

    def __enter__(self) -> "Signer":
        return self

    def __exit__(self, *_exc) -> None:
        if self.ctx:
            crypt32().CertFreeCertificateContext(self.ctx)
            self.ctx = None

    def open_key(self, window: int = 0) -> None:
        """Klucz prywatny (pytanie o PIN należy do okna programu). Zostaje przy certyfikacie do końca podpisywania."""
        handle, spec, free = ctypes.c_void_p(), wintypes.DWORD(), wintypes.BOOL()
        hwnd = ctypes.c_void_p(window or None)
        # CACHE | COMPARE_KEY | WINDOW_HANDLE | PREFER_NCRYPT
        flags = 0x1 | 0x4 | (0x80 if window else 0) | 0x20000
        if not crypt32().CryptAcquireCertificatePrivateKey(self.ctx, flags, ctypes.byref(hwnd) if window else None, ctypes.byref(handle),
                                                           ctypes.byref(spec), ctypes.byref(free)):
            raise _failed("key")

    def chain(self) -> list:
        """Certyfikaty pośrednie – tylko te, które są na komputerze (bez sieci), bez urzędu głównego."""
        c, para, found = crypt32(), _ChainPara(), ctypes.POINTER(_Chain)()
        para.cbSize = ctypes.sizeof(para)
        out = []
        # CACHE_ONLY_URL_RETRIEVAL | DISABLE_AIA | DISABLE_AUTH_ROOT_AUTO_UPDATE
        if c.CertGetCertificateChain(None, self.ctx, None, None, ctypes.byref(para), 0x4 | 0x2000 | 0x100, None, ctypes.byref(found)):
            try:
                if found.contents.count:
                    simple = found.contents.chains[0].contents
                    for i in range(1, min(simple.count, 10)):
                        e = simple.elements[i].contents
                        if not e.info & 0x8:                # CERT_TRUST_IS_SELF_SIGNED
                            out.append(c.CertDuplicateCertificateContext(e.cert))
            finally:
                c.CertFreeCertificateChain(found)
        return out

    def sign(self, parts: "list[memoryview]") -> bytes:
        """Podpis CMS odłączony (SHA-256) kolejnych części danych."""
        c = crypt32()
        chain = self.chain()
        try:
            certs = (_PContext * (1 + len(chain)))(self.ctx, *chain)
            value = signing_certificate(self.der)
            blob = _Blob.of(value)
            attr = _Attribute(_OID_SIGNING_CERT_V2, 1, ctypes.pointer(blob))
            para = _SignPara(cbSize=ctypes.sizeof(_SignPara), encoding=_ENC, cert=self.ctx, cert_count=len(certs), certs=certs,
                             auth_count=1, auth=ctypes.pointer(attr))
            para.hash.oid = _OID_SHA256
            if self.ctx.contents.info.contents.key.alg.oid == _OID_EC:
                para.key_alg.oid = _OID_ECDSA_SHA256        # domyślnie Windows wpisuje tylko „klucz EC”
            refs, sizes, _keep = _arrays(parts)
            size = wintypes.DWORD(32768 + sum(x.contents.size for x in certs))
            out = ctypes.create_string_buffer(size.value)
            if not c.CryptSignMessage(ctypes.byref(para), True, len(parts), refs, sizes, out, ctypes.byref(size)):
                raise _failed("sign")
            return out.raw[:size.value]
        finally:
            for x in chain:
                c.CertFreeCertificateContext(x)

    def room(self) -> int:
        """Ile bajtów zostawić na podpis bez znacznika czasu."""
        chain = self.chain()
        try:
            return 4096 + len(self.der) + sum(x.contents.size for x in chain)
        finally:
            for x in chain:
                crypt32().CertFreeCertificateContext(x)


def _arrays(parts):
    keep = [(ctypes.c_ubyte * len(p)).from_buffer(p) if not p.readonly else ctypes.create_string_buffer(bytes(p), len(p)) for p in parts]
    refs = (ctypes.c_void_p * len(parts))(*(ctypes.addressof(k) for k in keep))
    sizes = (wintypes.DWORD * len(parts))(*(len(p) for p in parts))
    return refs, sizes, keep


# ---- zapis DER --------------------------------------------------------------------------------

def tlv(tag: int, *body: bytes) -> bytes:
    data = b"".join(body)
    n = len(data)
    if n < 0x80:
        return bytes([tag, n]) + data
    size = n.to_bytes((n.bit_length() + 7) // 8, "big")
    return bytes([tag, 0x80 | len(size)]) + size + data


def signing_certificate(der: bytes) -> bytes:
    """Atrybut signingCertificateV2 (RFC 5035): skrót SHA-256 certyfikatu."""
    return tlv(0x30, tlv(0x30, tlv(0x30, tlv(0x04, hashlib.sha256(der).digest()))))


# ---- sprawdzenie i znacznik czasu -------------------------------------------------------------

def verify(cms: bytes, parts: "list[memoryview]") -> bytes:
    """Certyfikat (DER) złożonego podpisu; SignError("verify"), gdy podpis nie pasuje do danych."""
    c, found = crypt32(), _PContext()
    para = _VerifyPara(cbSize=ctypes.sizeof(_VerifyPara), encoding=_ENC)
    refs, sizes, _keep = _arrays(parts)
    if not c.CryptVerifyDetachedMessageSignature(ctypes.byref(para), 0, cms, len(cms), len(parts), refs, sizes, ctypes.byref(found)):
        raise _failed("verify")
    try:
        return der_of(found)
    finally:
        c.CertFreeCertificateContext(found)


class _Message:
    """Podpis odłączony otwarty do zmian."""

    def __init__(self, cms: bytes) -> None:
        self.c = crypt32()
        self.handle = self.c.CryptMsgOpenToDecode(_ENC, 4, 0, None, None, None)     # CMSG_DETACHED_FLAG
        if not self.handle or not self.c.CryptMsgUpdate(self.handle, cms, len(cms), True):
            error = _failed("timestamp")
            self.close()
            raise error

    def get(self, what: int) -> bytes:
        size = wintypes.DWORD(0)
        if not self.c.CryptMsgGetParam(self.handle, what, 0, None, ctypes.byref(size)):
            raise _failed("timestamp")
        buf = ctypes.create_string_buffer(size.value)
        if not self.c.CryptMsgGetParam(self.handle, what, 0, buf, ctypes.byref(size)):
            raise _failed("timestamp")
        return buf.raw[:size.value]

    def add(self, attribute: bytes) -> None:
        para = _Unauth(ctypes.sizeof(_Unauth), 0, _Blob.of(attribute))
        if not self.c.CryptMsgControl(self.handle, 0, 8, ctypes.byref(para)):       # ADD_SIGNER_UNAUTH_ATTR
            raise _failed("timestamp")

    def close(self) -> None:
        if self.handle:
            self.c.CryptMsgClose(self.handle)
            self.handle = None


def _oid(dotted: bytes) -> bytes:
    a, b, *rest = (int(x) for x in dotted.split(b"."))
    out = bytearray([40 * a + b])
    for n in rest:
        part = [n & 0x7F]
        while n := n >> 7:
            part.append(0x80 | n & 0x7F)
        out += bytes(reversed(part))
    return tlv(0x06, bytes(out))


def timestamped(cms: bytes, url: str, timeout: int = 30) -> bytes:
    """Podpis ze znacznikiem czasu z serwera podanego przez użytkownika (wychodzi do niego tylko skrót podpisu)."""
    c, msg = crypt32(), _Message(cms)
    try:
        signature = msg.get(27)                             # CMSG_ENCRYPTED_DIGEST
        nonce = hashlib.sha256(signature).digest()[:8]
        para = _TimestampPara(certs=True, nonce=_Blob.of(bytes([nonce[0] & 0x7F | 1]) + nonce[1:]))
        ts, signer, store = ctypes.POINTER(_TimestampContext)(), _PContext(), ctypes.c_void_p()
        # TIMESTAMP_VERIFY_CONTEXT_SIGNATURE | TIMESTAMP_NO_AUTH_RETRIEVAL
        if not c.CryptRetrieveTimeStamp(url, 0x20 | 0x20000, timeout * 1000, _OID_SHA256, ctypes.byref(para), signature, len(signature),
                                        ctypes.byref(ts), ctypes.byref(signer), ctypes.byref(store)):
            raise _failed("timestamp")
        try:
            token = ctypes.string_at(ts.contents.data, ts.contents.size)
        finally:
            c.CryptMemFree(ts)
            if signer:
                c.CertFreeCertificateContext(signer)
            if store:
                c.CertCloseStore(store, 0)
        msg.add(tlv(0x30, _oid(_OID_TIMESTAMP), tlv(0x31, token)))
        return msg.get(29)                                  # CMSG_ENCODED_MESSAGE
    finally:
        msg.close()
