"""Podpisy .issig (Inno Setup, format issig-v2): ECDSA P-256 nad nazwą, rozmiarem i SHA-256 pliku.

Sprawdzanie przez systemową bibliotekę CNG (bcrypt.dll) – bez OpenSSL. Ten sam plik sprawdzają program
i instalator (funkcje ISSigVerify w Inno Setup)."""
from __future__ import annotations

import hashlib
import re
import struct
from dataclasses import dataclass

from .trust import Key

MAX_TEXT = 2500

_TEXT = re.compile(
    r'format issig-v2\r?\n'
    r'file-name "(?P<name>[\x20-\x21\x23-\x7e]{1,200})"\r?\n'
    r'file-size (?P<size>0|[1-9][0-9]{0,15})\r?\n'
    r'file-hash (?P<hash>[0-9a-f]{64})\r?\n'
    r'file-tag "(?P<tag>)"\r?\n'
    r'key-id (?P<key>[0-9a-f]{64})\r?\n'
    r'sig-r (?P<r>[0-9a-f]{64})\r?\n'
    r'sig-s (?P<s>[0-9a-f]{64})\r?\n')


class BadSignature(ValueError):
    pass


@dataclass(frozen=True)
class Signed:
    """Co podpisano: nazwa, rozmiar i suma pliku (już po sprawdzeniu podpisu)."""
    name: str
    size: int
    sha256: str


def key_id(x: str, y: str) -> str:
    return hashlib.sha256(bytes.fromhex(x) + bytes.fromhex(y)).hexdigest()


def hash_to_sign(name: str, size: int, sha256: str, tag: str = "") -> bytes:
    h = hashlib.sha256()
    for s in (name, tag):
        raw = s.encode("utf-8")
        h.update(struct.pack("<I", len(raw)) + raw)
    h.update(struct.pack("<q", size))
    h.update(bytes.fromhex(sha256))
    return h.digest()


def verify_text(data: bytes, keys: "tuple[Key, ...]") -> Signed:
    """Sprawdza treść pliku .issig. Zwraca podpisane dane albo zgłasza BadSignature."""
    if not data or len(data) > MAX_TEXT:
        raise BadSignature("zły rozmiar podpisu")
    try:
        text = data.decode("ascii")
    except UnicodeDecodeError:
        raise BadSignature("podpis nie jest ASCII") from None
    m = _TEXT.fullmatch(text)
    if not m:
        raise BadSignature("zły format podpisu")
    key = next((k for k in keys if k.key_id == m["key"]), None)
    if key is None or key_id(key.x, key.y) != key.key_id:
        raise BadSignature("nieznany klucz")
    digest = hash_to_sign(m["name"], int(m["size"]), m["hash"])
    if not _ecdsa_p256_verify(key, digest, bytes.fromhex(m["r"] + m["s"])):
        raise BadSignature("podpis nie zgadza się z treścią")
    return Signed(m["name"], int(m["size"]), m["hash"])


def verify_bytes(content: bytes, name: str, sig: bytes, keys: "tuple[Key, ...]") -> None:
    """Sprawdza mały plik trzymany w pamięci (opis wydania)."""
    s = verify_text(sig, keys)
    if s.name != name or s.size != len(content) or s.sha256 != hashlib.sha256(content).hexdigest():
        raise BadSignature("podpis dotyczy innego pliku")


def _ecdsa_p256_verify(key: Key, digest: bytes, sig: bytes) -> bool:
    import ctypes
    from ctypes import c_ulong, c_void_p, c_wchar_p

    bcrypt = ctypes.WinDLL("bcrypt", winmode=0x800)
    for fn, args in (("BCryptOpenAlgorithmProvider", [c_void_p, c_wchar_p, c_wchar_p, c_ulong]),
                     ("BCryptImportKeyPair", [c_void_p, c_void_p, c_wchar_p, c_void_p, c_void_p, c_ulong, c_ulong]),
                     ("BCryptVerifySignature", [c_void_p, c_void_p, c_void_p, c_ulong, c_void_p, c_ulong, c_ulong]),
                     ("BCryptDestroyKey", [c_void_p]),
                     ("BCryptCloseAlgorithmProvider", [c_void_p, c_ulong])):
        f = getattr(bcrypt, fn)
        f.argtypes = args
        f.restype = ctypes.c_long
    # BCRYPT_ECCKEY_BLOB: 'ECS1' (klucz publiczny ECDSA P-256), długość współrzędnej, X, Y
    blob = struct.pack("<II", 0x31534345, 32) + bytes.fromhex(key.x) + bytes.fromhex(key.y)
    alg, hkey = c_void_p(), c_void_p()
    if bcrypt.BCryptOpenAlgorithmProvider(ctypes.byref(alg), "ECDSA_P256", None, 0) != 0:
        return False
    try:
        if bcrypt.BCryptImportKeyPair(alg, None, "ECCPUBLICBLOB", ctypes.byref(hkey), blob, len(blob), 0) != 0:
            return False
        try:
            return bcrypt.BCryptVerifySignature(hkey, None, digest, len(digest), sig, len(sig), 0) == 0
        finally:
            bcrypt.BCryptDestroyKey(hkey)
    finally:
        bcrypt.BCryptCloseAlgorithmProvider(alg, 0)
