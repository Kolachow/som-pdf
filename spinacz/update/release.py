"""Numery wersji i opis wydania (plik latest.txt w GitHub Releases).

Opis: ASCII, wiersze zakończone LF, najwyżej 2048 bajtów, pola w stałej kolejności:

    SoMPDF-release 1
    version=1.2.0
    file=SoMPDF-Setup-1.2.0.exe
    size=34164039
    sha256=<64 znaki szesnastkowe>
    minbuild=17763
    published=2026-11-30
    x-…=…                     (pola dodatkowe przyszłych wersji – tylko na końcu, pomijane)

Opis jest przyjmowany dopiero po sprawdzeniu podpisu (latest.txt.issig).
"""
from __future__ import annotations

import re
from dataclasses import dataclass

HEADER = "SoMPDF-release 1"
MAX_BYTES = 2048
MIN_SIZE, MAX_SIZE = 1 << 20, 200 << 20          # rozmiar instalatora: 1–200 MB
DESCRIPTION = "latest.txt"
SIG_EXT = ".issig"
SIG_MAX_BYTES = 2500

_NUM = r"(0|[1-9][0-9]{0,4})"
_VERSION = re.compile(rf"{_NUM}\.{_NUM}\.{_NUM}")
_HEX64 = re.compile(r"[0-9a-f]{64}")
_INT = re.compile(r"0|[1-9][0-9]{0,15}")
_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
_EXTRA = re.compile(r"x-[a-z0-9-]{1,32}=[\x20-\x7e]{0,200}")


class BadDescription(ValueError):
    pass


@dataclass(frozen=True, order=True)
class Version:
    major: int
    minor: int
    patch: int

    @classmethod
    def parse(cls, text: str) -> "Version":
        m = _VERSION.fullmatch(text or "")
        if not m:
            raise BadDescription(f"zły numer wersji: {text!r}")
        nums = [int(g) for g in m.groups()]
        if max(nums) > 65535:
            raise BadDescription(f"zły numer wersji: {text!r}")
        return cls(*nums)

    def __str__(self) -> str:
        return f"{self.major}.{self.minor}.{self.patch}"


@dataclass(frozen=True)
class Release:
    version: Version
    file: str
    size: int
    sha256: str
    minbuild: int
    published: str


def setup_name(version: "Version | str") -> str:
    return f"SoMPDF-Setup-{version}.exe"


def portable_name(version: "Version | str") -> str:
    return f"SoMPDF-Portable-{version}.exe"


def description_url(repo_url: str) -> str:
    return f"{repo_url}/releases/latest/download/{DESCRIPTION}"


def file_url(repo_url: str, release: Release) -> str:
    return f"{repo_url}/releases/download/v{release.version}/{release.file}"


def page_url(repo_url: str, version: "Version | str | None" = None) -> str:
    return f"{repo_url}/releases/tag/v{version}" if version else f"{repo_url}/releases/latest"


def build_description(release: Release) -> bytes:
    text = (f"{HEADER}\nversion={release.version}\nfile={release.file}\nsize={release.size}\n"
            f"sha256={release.sha256}\nminbuild={release.minbuild}\npublished={release.published}\n")
    data = text.encode("ascii")
    parse_description(data)
    return data


def parse_description(data: bytes) -> Release:
    if not data or len(data) > MAX_BYTES:
        raise BadDescription("zły rozmiar opisu")
    try:
        text = data.decode("ascii")
    except UnicodeDecodeError:
        raise BadDescription("opis nie jest ASCII") from None
    if not text.endswith("\n") or "\r" in text:
        raise BadDescription("złe końce wierszy")
    lines = text[:-1].split("\n")
    if lines[0] != HEADER:
        raise BadDescription("zły nagłówek")
    names = ("version", "file", "size", "sha256", "minbuild", "published")
    if len(lines) < 1 + len(names):
        raise BadDescription("za mało pól")
    values = {}
    for name, line in zip(names, lines[1:]):
        if not line.startswith(name + "="):
            raise BadDescription(f"brak pola {name}")
        values[name] = line[len(name) + 1:]
    for line in lines[1 + len(names):]:
        if not _EXTRA.fullmatch(line):
            raise BadDescription("złe pole dodatkowe")
    version = Version.parse(values["version"])
    if values["file"] != setup_name(version):
        raise BadDescription("nazwa pliku nie zgadza się z wersją")
    if not _INT.fullmatch(values["size"]) or not MIN_SIZE <= int(values["size"]) <= MAX_SIZE:
        raise BadDescription("zły rozmiar pliku")
    if not _HEX64.fullmatch(values["sha256"]):
        raise BadDescription("zła suma kontrolna")
    if not _INT.fullmatch(values["minbuild"]) or int(values["minbuild"]) > 1_000_000:
        raise BadDescription("zły numer kompilacji Windows")
    if not _DATE.fullmatch(values["published"]):
        raise BadDescription("zła data")
    return Release(version, values["file"], int(values["size"]), values["sha256"], int(values["minbuild"]),
                   values["published"])
