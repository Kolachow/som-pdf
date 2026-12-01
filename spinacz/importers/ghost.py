"""EPS / PostScript i PCL → PDF biblioteką GhostPDL (gpdldll64.dll z tools/ghostpdl/build.py).

Biblioteka jest ładowana tylko w procesie pomocniczym. Plik nie widzi dysku ani sieci (-dSAFER: wolno mu czytać samego
siebie i czcionki Windows), a wynik i pliki tymczasowe powstają w folderze, który znika razem z zamianą.
"""
from __future__ import annotations

import contextlib
import ctypes
import glob
import multiprocessing
import os
import re
import shutil
import sys
import tempfile
import time

from . import PCL_ESC, Converted, ConvertError, Format

DLL = "gpdldll64.dll"
MAX_INPUT = 1_000_000_000
MAX_OUTPUT = 2_000_000_000                # wynik razem z plikami tymczasowymi
TEMP_PREFIX = "SoMPDF-convert-"
STALE = 24 * 3600
LOG = 500_000
POLL = 0.5                                # co ile sekund sprawdzać rozmiar wyniku

_UEL = b"\x1b%-12345X"
_PJL = re.compile(rb"(?:[ \t\r\n\x04]*@PJL[^\n]*(?:\n|$))+", re.I)
_PJL_LANGUAGE = re.compile(rb"@PJL[ \t]+ENTER[ \t]+LANGUAGE[ \t]*=[ \t]*(\w+)", re.I)
MAX_JOBS = 1000
_DSC_BOX = re.compile(rb"(?:^|[\r\n])%%(HiRes)?BoundingBox:[ \t]*([^\r\n]*)")
_BOX = re.compile(r"%%(HiRes)?BoundingBox:\s*(\S+)\s+(\S+)\s+(\S+)\s+(\S+)")
_ERROR = re.compile(r"^(?:Error: /\w+|(?:GPL Ghostscript [\d.]+: )?(?:Unrecoverable error|\*\*\*\* (?:Unable to|Could not) open))",
                    re.M)
_SUBSTITUTED = re.compile(r"^Substituting (?:font|CID font)", re.M | re.I)
_ROP = re.compile(r"Unsupported use of RasterOP (\d+)")
_HARMLESS_ROPS = {"204", "240", "252"}                     # źródło, deseń, źródło z deseniem – wynik jest poprawny
_PRINTER_FONTS = ("Nimbus", "P052", "C059", "URWBookman", "URWGothic", "Z003", "D050000L", "StandardSymbolsPS")

_PDFWRITE = ("-sDEVICE=pdfwrite", "-dCompatibilityLevel=1.7", "-sColorConversionStrategy=LeaveColorUnchanged",
             "-dAutoRotatePages=/None", "-dEmbedAllFonts=true", "-dSubsetFonts=true",
             # obrazy bez strat: zapisane w JPEG zostają co do bajtu, pozostałe bez kompresji stratnej i bez zmniejszania
             "-dAutoFilterColorImages=false", "-dAutoFilterGrayImages=false", "-dColorImageFilter=/FlateEncode",
             "-dGrayImageFilter=/FlateEncode", "-dDownsampleColorImages=false", "-dDownsampleGrayImages=false",
             "-dDownsampleMonoImages=false")
_EMBED_ALL = ("-c", "<</NeverEmbed []>> setdistillerparams", "-f")       # także 14 czcionek podstawowych


# --------------------------------------------------------------------------
# Biblioteka
# --------------------------------------------------------------------------

_lib = None


def _library_path() -> "tuple[str, str]":
    """(plik, SHA-256 albo pusty napis, gdy program działa ze źródeł)."""
    if not getattr(sys, "frozen", False):
        root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        return os.path.join(root, "vendor", DLL), ""
    from . import _gpdl                                    # moduł dodawany przy budowaniu (build_exe.py)
    path = os.path.join(sys._MEIPASS, DLL)
    if _gpdl.DATA is not None and not os.path.isfile(path):          # wersja przenośna: rozpakowanie przy pierwszym użyciu
        import lzma
        part = f"{path}.{os.getpid()}"
        with open(part, "xb") as f:
            f.write(lzma.decompress(_gpdl.DATA))
        os.replace(part, path)
    return path, _gpdl.SHA256


def available() -> bool:
    try:
        return os.path.isfile(_library_path()[0])
    except (ImportError, OSError):
        return False


def _library():
    global _lib
    if _lib is not None:
        return _lib
    try:
        path, sha = _library_path()
        if not sha:
            lib = ctypes.WinDLL(path)
        else:
            from ..update.winapi import LockedFile
            with LockedFile(path) as f:                    # nikt nie podmieni pliku między sprawdzeniem a wczytaniem
                if f.sha256() != sha:
                    raise OSError("inna suma kontrolna")
                lib = ctypes.WinDLL(f.path)
    except (ImportError, OSError) as exc:
        raise ConvertError("unsupported", f"{DLL}: {exc}")
    inst = ctypes.c_void_p
    for name, args in (("gsapi_new_instance", [ctypes.POINTER(inst), inst]), ("gsapi_delete_instance", [inst]),
                       ("gsapi_set_stdio", [inst, _STDIO, _STDIO, _STDIO]), ("gsapi_set_poll", [inst, _POLL]),
                       ("gsapi_set_arg_encoding", [inst, ctypes.c_int]), ("gsapi_exit", [inst]),
                       ("gsapi_init_with_args", [inst, ctypes.c_int, ctypes.POINTER(ctypes.c_char_p)])):
        getattr(lib, name).argtypes = args
        getattr(lib, name).restype = None if name == "gsapi_delete_instance" else ctypes.c_int
    _lib = lib
    return lib


if sys.platform == "win32":
    _STDIO = ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.POINTER(ctypes.c_char), ctypes.c_int)
    _POLL = ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_void_p)


def run(args: "list[str]", folder: str) -> str:
    """Uruchamia interpreter; zwraca to, co wypisał. Błąd języka strony jest tylko w tekście (kod wyjścia bywa 0)."""
    lib = _library()
    out: list[bytes] = []
    size = 0
    last = time.monotonic()

    def write(_h, data, n):
        nonlocal size
        out.append(ctypes.string_at(data, n))
        size += n
        if size > 2 * LOG:                                 # ostatnia część dziennika wystarczy
            out[:] = [b"".join(out)[-LOG:]]
            size = LOG
        return n

    def poll(_h):
        nonlocal last
        now = time.monotonic()
        if now - last < POLL:
            return 0
        last = now
        total = 0
        with contextlib.suppress(OSError), os.scandir(folder) as it:
            total = sum(e.stat().st_size for e in it)
        return -1 if total > MAX_OUTPUT else 0

    writer, reader, poller = _STDIO(write), _STDIO(lambda _h, _d, _n: 0), _POLL(poll)
    inst = ctypes.c_void_p()
    if lib.gsapi_new_instance(ctypes.byref(inst), None) < 0:
        raise ConvertError("memory")
    try:
        lib.gsapi_set_stdio(inst, reader, writer, writer)
        lib.gsapi_set_poll(inst, poller)
        lib.gsapi_set_arg_encoding(inst, 1)                # UTF-8
        argv = [a.encode("utf-8") for a in ("gs", "-dSAFER", "-dBATCH", "-dNOPAUSE", "-dNOPROMPT", *args)]
        lib.gsapi_init_with_args(inst, len(argv), (ctypes.c_char_p * len(argv))(*argv))
        lib.gsapi_exit(inst)
    finally:
        lib.gsapi_delete_instance(inst)
    return b"".join(out).decode("latin-1")


# --------------------------------------------------------------------------
# Przygotowanie pliku
# --------------------------------------------------------------------------

def postscript(data: bytes, script: bool = False) -> "bytes | None":
    """Sam PostScript: bez podglądu TIFF/WMF z pliku EPS dla DOS i bez poleceń drukarki. None = to nie jest PostScript.
    script – plik z rozszerzeniem .ps lub .eps (znacznika na początku może nie być)."""
    if data[:4] == b"\xc5\xd0\xd3\xc6" and len(data) >= 30:
        at, n = int.from_bytes(data[4:8], "little"), int.from_bytes(data[8:12], "little")
        data = data[at:at + n] if n else data[at:]
    head = data[:1024].lstrip(b"\x04\x00\xef\xbb\xbf \t\r\n\f")
    if head.startswith(b"%!"):
        return data[data.index(b"%!"):]
    if script and head.startswith(b"%") and all(c >= 32 or c in b"\t\r\n\f" for c in head):
        return b"%!PS\n" + data                            # bez znacznika na początku
    return None


def jobs(data: bytes, script: bool = False) -> "list[tuple[str, bytes]]":
    """Kolejne zadania pliku wydruku: ("ps", PostScript) albo ("pcl", dane razem z poleceniami PJL)."""
    if _UEL not in data or data.startswith(b"\xc5\xd0\xd3\xc6"):
        ps = postscript(data, script)
        return [("ps", ps)] if ps is not None else [("pcl", data)]
    out: list[tuple[str, bytes]] = []
    for part in data.split(_UEL):
        m = _PJL.match(part)
        body = part[m.end():] if m else part
        if not body.strip(b"\x04\x00 \t\r\n\f"):
            continue
        lang = _PJL_LANGUAGE.findall(m[0])[-1:] if m else []
        ps = postscript(body, lang == [] and script or [x.upper() for x in lang] == [b"POSTSCRIPT"])
        out.append(("ps", ps) if ps is not None else ("pcl", _UEL + part + _UEL))
        if len(out) > MAX_JOBS:
            raise ConvertError("too_big")
    if all(kind == "pcl" for kind, _ in out):              # sam PCL: całość naraz, polecenia PJL obowiązują dalej
        return [("pcl", data)]
    return out


def _numbers(text: bytes) -> "tuple[float, ...] | None":
    try:
        v = tuple(float(x) for x in text.split()[:4])
    except ValueError:
        return None
    ok = len(v) == 4 and all(abs(x) < 1e6 for x in v) and v[2] > v[0] and v[3] > v[1]
    return v if ok else None


def bounding_box(data: bytes) -> "tuple[float, ...] | None":
    """Ramka z komentarzy EPS – dokładniejsza, gdy jest; „(atend)” – z końca pliku."""
    found: dict[bool, "tuple[float, ...] | None"] = {}
    for hires, value in _DSC_BOX.findall(data, 0, 16384):
        hires = bool(hires)
        if hires not in found:
            found[hires] = _numbers(value) if b"atend" not in value.lower() else next(
                (n for h, v in reversed(_DSC_BOX.findall(data, max(0, len(data) - 65536)))
                 if bool(h) == hires and (n := _numbers(v))), None)
    return found.get(True) or found.get(False)


def _is_eps(data: bytes, path: str) -> bool:
    first = re.split(rb"[\r\n]", data[:256], maxsplit=1)[0]
    return b"EPSF" in first or os.path.splitext(path)[1].lower() in (".eps", ".epsf")


def with_box(data: bytes, box: "tuple[float, ...]") -> bytes:
    """Nagłówek EPS z ramką – interpreter przytnie do niej stronę."""
    whole = f"{int(box[0] // 1)} {int(box[1] // 1)} {-int(-box[2] // 1)} {-int(-box[3] // 1)}"
    exact = " ".join(f"{v:.4f}" for v in box)
    return (f"%!PS-Adobe-3.0 EPSF-3.0\n%%BoundingBox: {whole}\n%%HiResBoundingBox: {exact}\n%%EndComments\n"
            .encode("ascii") + data)


def _a4() -> bool:
    """Czy w tym kraju używa się A4 – dla plików, które nie podają rozmiaru papieru."""
    try:
        buf = ctypes.create_unicode_buffer(8)
        n = ctypes.WinDLL("kernel32").GetLocaleInfoEx(None, 0x100A, buf, len(buf))     # LOCALE_IPAPERSIZE
        return n == 0 or buf.value == "9"
    except Exception:
        return True


# --------------------------------------------------------------------------
# Zamiana
# --------------------------------------------------------------------------

def temp_folder(pid: int) -> str:
    return os.path.join(tempfile.gettempdir(), f"{TEMP_PREFIX}{pid}")


def remove_temp(pid: int) -> bool:
    """Pliki tymczasowe procesu pomocniczego o tym numerze (np. po przerwaniu). False = coś zostało."""
    folder = temp_folder(pid)
    shutil.rmtree(folder, ignore_errors=True)
    return not os.path.isdir(folder)


def clean() -> bool:
    """Czy ten proces pomocniczy niczego po sobie nie zostawił (interpreter trzyma czasem plik wyniku otwarty do końca
    procesu – wtedy proces trzeba zakończyć)."""
    return not os.path.isdir(temp_folder(os.getpid()))


def _remove_stale() -> None:
    for old in glob.glob(os.path.join(glob.escape(tempfile.gettempdir()), TEMP_PREFIX + "*")):
        with contextlib.suppress(OSError):
            if time.time() - os.path.getmtime(old) > STALE:
                shutil.rmtree(old, ignore_errors=True)


@contextlib.contextmanager
def _workspace():
    """Pusty folder roboczy; pliki tymczasowe interpretera trafiają do niego."""
    _remove_stale()
    base = temp_folder(os.getpid())
    remove_temp(os.getpid())
    os.makedirs(base, exist_ok=True)
    folder = tempfile.mkdtemp(dir=base)
    before = {k: os.environ.get(k) for k in ("TEMP", "TMP")}
    os.environ.update(TEMP=folder, TMP=folder)
    try:
        yield folder
    finally:
        for k, v in before.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        remove_temp(os.getpid())


def _write(folder: str, name: str, data: bytes) -> str:
    path = os.path.join(folder, name)
    with open(path, "wb") as f:
        f.write(data)
    return path.replace("\\", "/")


def _fonts_folder() -> "list[str]":
    folder = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "Fonts").replace("\\", "/")
    return [f"-sFONTPATH={folder}"] if os.path.isdir(folder) else []


def _output(folder: str) -> str:
    return "-sOutputFile=" + os.path.join(folder, "out.pdf").replace("\\", "/").replace("%", "%%")      # % = numer strony


def _postscript_pdf(ps: bytes, path: str, folder: str) -> str:
    if _is_eps(ps, path):
        box = bounding_box(ps)
        if box is None:                                    # brak ramki: wyznaczenie z rysunku
            found = {bool(m[0]): _numbers(" ".join(m[1:]).encode())
                     for m in _BOX.findall(run(["-sDEVICE=bbox", *_fonts_folder(), _write(folder, "in.ps", ps)], folder))}
            box = found.get(True) or found.get(False)
        if box is not None:
            ps = with_box(ps, box)
    source = _write(folder, "in.ps", ps)
    return run([*_PDFWRITE, "-dEPSCrop", *_fonts_folder(), f"-sPAPERSIZE={'a4' if _a4() else 'letter'}",
                _output(folder), *_EMBED_ALL, source], folder)


def _pcl_pdf(data: bytes, folder: str) -> str:
    source = _write(folder, "in.pcl", data)
    return run([*_PDFWRITE, f"-J@PJL SET PAPER={'A4' if _a4() else 'LETTER'}", _output(folder), source], folder)


def _uses_printer_fonts(pdf: bytes) -> bool:
    import pymupdf as fitz
    with fitz.open("pdf", pdf) as doc:
        seen: set[int] = set()
        for page in doc:
            for font in page.get_fonts():
                if font[0] not in seen:
                    seen.add(font[0])
                    if font[3].partition("+")[2].startswith(_PRINTER_FONTS):
                        return True
            if len(seen) > 500:
                break
    return False


def convert(path: str, fmt: Format) -> Converted:
    if multiprocessing.parent_process() is None:           # nigdy w procesie programu – awaria zamknęłaby okno
        from .service import ConvertService
        service = ConvertService()
        try:
            done = service.convert(path, fmt)
        finally:
            service.close()
        if done is None:
            raise ConvertError("crashed")
        return done
    if os.path.getsize(path) > MAX_INPUT:
        raise ConvertError("too_big")
    with open(path, "rb") as f:
        data = f.read()
    if not (todo := jobs(data, fmt.id == "eps")) or todo[0][0] == "pcl" and not PCL_ESC.search(data, 0, 65536):
        raise ConvertError("unsupported")
    parts: list[bytes] = []
    notes: list[str] = []
    for kind, job in todo:
        with _workspace() as folder:
            log = _postscript_pdf(job, path, folder) if kind == "ps" else _pcl_pdf(job, folder)
            out = os.path.join(folder, "out.pdf")
            if _ERROR.search(log) or not os.path.isfile(out) or not os.path.getsize(out):
                raise ConvertError("damaged", log[-400:])
            if os.path.getsize(out) + sum(map(len, parts)) > MAX_OUTPUT // 2:
                raise ConvertError("too_big")
            with open(out, "rb") as f:
                parts.append(f.read())
        if _SUBSTITUTED.search(log) or kind == "pcl" and _uses_printer_fonts(parts[-1]):
            notes.append("fonts")
        if any(rop not in _HARMLESS_ROPS for rop in _ROP.findall(log)):
            notes.append("svg_partial")
    return Converted(parts[0] if len(parts) == 1 else _joined(parts), tuple(dict.fromkeys(notes)))


def _joined(parts: "list[bytes]") -> bytes:
    import pymupdf as fitz
    with fitz.open() as doc:
        for data in parts:
            with fitz.open("pdf", data) as part:
                doc.insert_pdf(part)
        return doc.tobytes()
