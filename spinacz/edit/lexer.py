"""Strumień treści strony PDF → operatory z dokładnym położeniem w bajtach. Niczego nie zmienia i nie zgłasza błędów:
uszkodzony fragment jest pomijany tak jak w czytnikach PDF."""
from __future__ import annotations

import re
from typing import Iterator, NamedTuple

WS = b"\x00\t\n\f\r "
_TOKEN = re.compile(rb"""
    [\x00\t\n\f\r ]+ | %[^\r\n]*
  | (?P<num>[+-]?(?:\d++\.?\d*+|\.\d++)(?=[\x00\t\n\f\r ()<>\[\]{}/%]|$))
  | /(?P<name>[^\x00\t\n\f\r ()<>\[\]{}/%]*+)
  | (?P<str>\((?:[^()\\]|\\.)*+\))
  | (?P<open>\()
  | (?P<dict><<|>>)
  | (?P<hex><)
  | (?P<sep>[\[\]])
  | (?P<word>[^\x00\t\n\f\r ()<>\[\]{}/%]++)
  | (?P<bad>.)
""", re.X | re.S)
_PAREN = re.compile(rb"[()\\]")
_ESC = re.compile(rb"\\([0-7]{1,3}|\r\n|.)", re.S)
_ESCAPES = {b"n": b"\n", b"r": b"\r", b"t": b"\t", b"b": b"\b", b"f": b"\f"}
_NAME_HEX = re.compile(rb"#([0-9A-Fa-f]{2})")
_NUM_ODD = re.compile(rb"[+-]*(\d*\.?\d*)")
MAX_ARGS = 4096
MAX_DEPTH = 64
MAX_NUMBER = 1e30                                           # większych nie ma żadna strona, a psułyby obliczenia


class Name(str):
    """Nazwa PDF bez ukośnika (bajty jako UTF-8 z surrogateescape)."""
    __slots__ = ()


class Op(NamedTuple):
    """Operator z operandami: buf[start:end] to dokładnie te bajty. args są już odczytane."""
    name: str
    args: list
    start: int
    end: int


class Inline(NamedTuple):
    """Operand operatora BI: obraz zapisany w treści strony."""
    info: dict
    start: int                      # dane obrazu
    end: int


def string(raw: bytes) -> bytes:
    """Zawartość napisu (…) po odczytaniu sekwencji z ukośnikiem."""
    if b"\r" in raw:
        raw = raw.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
    if b"\\" not in raw:
        return raw

    def sub(m):
        c = m[1]
        if c[0] in b"01234567":
            return bytes((int(c, 8) & 255,))
        if c in (b"\n", b"\r", b"\r\n"):
            return b""
        return _ESCAPES.get(c, c)
    return _ESC.sub(sub, raw)


def hexstring(raw: bytes) -> bytes:
    h = bytes(c for c in raw if c in b"0123456789abcdefABCDEF")
    return bytes.fromhex((h + b"0" if len(h) % 2 else h).decode("ascii"))


def name(raw: bytes) -> Name:
    if b"#" in raw:
        raw = _NAME_HEX.sub(lambda m: bytes((int(m[1], 16),)), raw)
    return Name(raw.decode("utf-8", "surrogateescape"))


def named(value: str) -> bytes:
    """Nazwa w zapisie PDF."""
    return b"/" + b"".join(bytes((b,)) if 33 <= b <= 126 and b not in b"#/()<>[]{}%" else b"#%02X" % b
                           for b in value.encode("utf-8", "surrogateescape"))


def number(raw: bytes) -> float:
    v = float(raw) if b"." in raw or len(raw) > 18 else int(raw)
    return max(-MAX_NUMBER, min(MAX_NUMBER, v))


def _odd_number(raw: bytes):
    """Liczby zapisane niezgodnie z normą, które czytniki przyjmują: „--5”, „1.2.3”, „5-3”."""
    if raw[0] not in b"+-.0123456789":
        return None
    m = _NUM_ODD.match(raw)
    if not m[1] or m[1] == b"." or any(c not in b"+-.0123456789" for c in raw):
        return None
    v = min(float(m[1]), MAX_NUMBER)
    return -v if raw[0] == 45 else v


def _nested(buf: bytes, i: int) -> int:
    """Koniec napisu z nawiasami w środku; i – pozycja za otwierającym nawiasem."""
    depth, n = 1, len(buf)
    while True:
        m = _PAREN.search(buf, i)
        if m is None:
            return n
        c = m[0]
        i = m.end()
        if c == b"\\":
            i += 1
        elif c == b"(":
            depth += 1
        else:
            depth -= 1
            if depth == 0:
                return i


def _inline(buf: bytes, pos: int, args: list) -> "tuple[Inline, int]":
    """Obraz w treści: args – pary klucz/wartość sprzed ID, pos – za ID. Zwraca (obraz, pozycja za EI)."""
    info = {str(k): v for k, v in zip(args[::2], args[1::2]) if isinstance(k, Name)}
    n = len(buf)
    start = pos + 1 if pos < n and buf[pos] in WS else pos
    if buf[pos:pos + 2] == b"\r\n":
        start = pos + 2
    get = lambda a, b, d=None: info.get(a, info.get(b, d))                     # noqa: E731
    size = None
    filt = get("F", "Filter")
    if filt is None or filt == []:
        w, h = get("W", "Width"), get("H", "Height")
        bits = 1 if get("IM", "ImageMask") is True else get("BPC", "BitsPerComponent", 8)
        cs = get("CS", "ColorSpace", "G")
        comps = {"G": 1, "DeviceGray": 1, "CalGray": 1, "RGB": 3, "DeviceRGB": 3, "CMYK": 4, "DeviceCMYK": 4, "I": 1,
                 "Indexed": 1}.get(cs[0] if isinstance(cs, list) and cs else cs if isinstance(cs, str) else "")
        if bits == 1 and get("IM", "ImageMask") is True:
            comps = 1
        if comps and all(isinstance(v, int) and v > 0 for v in (w, h, bits)):
            size = (w * comps * bits + 7) // 8 * h
    i = start + (size or 0)
    first = filt[0] if isinstance(filt, list) and filt else filt
    eod = {"AHx": b">", "ASCIIHexDecode": b">", "A85": b"~>", "ASCII85Decode": b"~>"}.get(first if isinstance(first, str) else "")
    if eod:                                                # znak końca danych – EI może stać tuż za nim
        j = buf.find(eod, start)
        if j >= 0:
            k = j + len(eod)
            while k < n and buf[k] in WS:
                k += 1
            if buf[k:k + 2] == b"EI":
                return Inline(info, start, j + len(eod)), k + 2
    while True:
        j = buf.find(b"EI", min(i, n))
        if j < 0:
            return Inline(info, start, n), n
        before = j == start or buf[j - 1] in WS or (size is not None and j == start + size)
        after = j + 2 >= n or buf[j + 2] in WS + b"Qq/[(<"
        if before and after and (size is not None or _looks_like_code(buf[j + 2:j + 40])):
            end = j - 1 if j > start and buf[j - 1] in WS and (size is None or j - 1 >= start + size) else j
            return Inline(info, start, end), j + 2
        i = j + 2


def _looks_like_code(tail: bytes) -> bool:
    return all(c in b"\t\n\r\f " or 32 <= c < 127 for c in tail[:24])


def operators(buf: bytes) -> Iterator[Op]:
    """Kolejne operatory strumienia."""
    args: list = []
    stack: list = []                                        # otwarte tablice i słowniki
    start = None
    inline_at = None
    pos, n = 0, len(buf)
    match = _TOKEN.match
    while pos < n:
        m = match(buf, pos)
        if m is None:
            break
        kind, at, pos = m.lastgroup, pos, m.end()
        if kind is None:
            continue
        if kind == "word":
            w = m["word"]
            v = _odd_number(w)
            if v is not None:
                value = v
            elif w == b"true":
                value = True
            elif w == b"false":
                value = False
            elif w == b"null":
                value = None
            else:
                if stack:                                  # operator w środku tablicy – tablica przepada (jak w MuPDF)
                    args = stack[-1][1]
                    stack = []
                op = w.decode("latin-1")
                first = at if start is None else start
                if op == "BI":
                    inline_at, args, start = first, [], None
                    continue
                if op == "ID" and inline_at is not None:
                    img, pos = _inline(buf, pos, args)
                    yield Op("BI", [img], inline_at, pos)
                    args, start, inline_at = [], None, None
                    continue
                yield Op(op, args, first, pos)
                args, start, inline_at = [], None, None    # BI bez ID – uszkodzony obraz
                continue
        elif kind == "num":
            value = number(m["num"])
        elif kind == "name":
            value = name(m["name"])
        elif kind == "str":
            value = string(m["str"][1:-1])
        elif kind == "open":
            pos = _nested(buf, pos)
            value = string(buf[at + 1:pos - 1] if buf[pos - 1:pos] == b")" else buf[at + 1:pos])
        elif kind == "hex":
            end = buf.find(b">", pos)
            if end < 0:                                    # niedomknięty napis: reszta treści przepada
                break
            value = hexstring(buf[pos:end])
            pos = end + 1
        elif kind == "sep" or kind == "dict":
            if start is None:
                start = at
            t = m[0]
            if t in (b"[", b"<<"):
                if len(stack) < MAX_DEPTH:
                    stack.append((t, []))
            elif stack:
                _close(stack, args)
            continue
        else:
            continue
        if start is None:
            start = at
        if stack:
            stack[-1][1].append(value)
        elif len(args) < MAX_ARGS:
            args.append(value)


def _close(stack: list, args: list) -> None:
    kind, items = stack.pop()
    value = items if kind == b"[" else {str(k): v for k, v in zip(items[::2], items[1::2])}
    (stack[-1][1] if stack else args).append(value)


class ContentMap:
    """Treść strony złożona z kilku strumieni (operator może być podzielony między strumienie tylko w złych plikach;
    norma każe czytać je tak, jakby dzieliła je spacja)."""

    def __init__(self, parts: "list[tuple[int, bytes]]") -> None:
        self.parts = parts                                 # (xref, dane)
        self.buf = b"\n".join(d for _, d in parts)

    def locate(self, pos: int) -> "tuple[int, int]":
        """(xref strumienia, położenie w nim)"""
        for xref, data in self.parts:
            if pos <= len(data):
                return xref, pos
            pos -= len(data) + 1
        return (self.parts[-1][0], len(self.parts[-1][1])) if self.parts else (0, 0)


def patched(buf: bytes, edits: "list[tuple[int, int, bytes]]") -> bytes:
    """Bajty po podmianie fragmentów [start:end). Fragmenty nie mogą na siebie zachodzić."""
    out, pos = [], 0
    for start, end, new in sorted(edits, key=lambda e: (e[0], e[1])):
        if not pos <= start <= end <= len(buf):
            raise ValueError("zachodzące zmiany")
        out += [buf[pos:start], new]
        pos = end
    out.append(buf[pos:])
    return b"".join(out)


def literal(data: bytes) -> bytes:
    """Napis w zapisie szesnastkowym – bezpieczny w każdym strumieniu."""
    return b"<" + data.hex().encode("ascii") + b">"
