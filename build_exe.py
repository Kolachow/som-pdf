"""Buduje SoM PDF dla Windows w dwóch wersjach: przenośnej i instalacyjnej (PyInstaller + Inno Setup).

Użycie:  .venv\\Scripts\\python.exe build_exe.py [--sign] [--no-installer | --installer-only | --test-installer [/D…]]
         (--sign: podpis cyfrowy programu, wersji przenośnej, deinstalatora i instalatora certyfikatem wydawcy
          z spinacz/update/trust.py – signtool z Windows SDK, certyfikat w magazynie użytkownika Windows,
          np. Certum SimplySign Desktop po zalogowaniu; w kopii bez podpisu aktualizacje są wyłączone;
          podpis dostają też biblioteki, których autorzy nie podpisują – SIGN_PACKAGES – w obu wersjach)
         (--installer-only: tylko nowy instalator z gotowego dist\\SoMPDF – po zmianach w installer\\SoMPDF.iss;
          wersja programu w dist musi się zgadzać z __version__;
          --test-installer: kopia testowa dist\\SoMPDF-Setup-TEST.exe – jej instalator nie dotyka prawdziwej
          instalacji ani ustawień programu (zainstalowanego programu TEST nie uruchamiać – używa zwykłych
          ustawień); dodatkowe /D… trafiają do ISCC, np. /DTestOriginalUser; do prób aktualizacji:
          --test-keys=plik.ispublickey, --test-version=9.9.9, --test-url=http://127.0.0.1:port/,
          --test-name=nazwa pliku)
Wynik (w katalogu projektu):
  SoMPDF.exe         – wersja przenośna: jeden plik bez instalacji, przy każdym starcie rozpakowuje się
                       do folderu tymczasowego (stąd ekran powitalny bootloadera),
  SoMPDF-Setup.exe   – instalator wersji szybkiej: program leży w folderze (dist\\SoMPDF), więc startuje
                       od razu, bez rozpakowywania; skrót w menu Start, deinstalator, opcjonalnie
                       „Wyślij do” i „Otwórz za pomocą”.
Obie wersje powstają z jednej analizy PyInstaller (te same moduły, te same ustawienia w rejestrze).

Skrypt generuje plik .spec, który:
  * pomija nieużywane biblioteki (programowy OpenGL, OpenSSL, AVIF, sieć Qt, zbędne wtyczki),
  * zostawia tylko tłumaczenia Qt dla języków interfejsu (spinacz/i18n.py),
  * w wersji przenośnej dodaje ekran powitalny widoczny podczas rozpakowywania (bez napisów zależnych
    od języka); wersja instalowana go nie potrzebuje – ekran ładowania Qt pojawia się od razu.
Instalator buduje Inno Setup 6 (ISCC.exe) ze skryptu installer\\SoMPDF.iss.
"""
from __future__ import annotations

import base64
import glob
import hashlib
import importlib.metadata
import io
import os
import shutil
import struct
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)

from spinacz import APP_FULL_NAME, APP_ID, APP_NAME, ORG_NAME, __version__, i18n, languages  # noqa: E402
from spinacz.update import trust  # noqa: E402

COPYRIGHT = "© 2026 Mariusz Kolasiński (Kolachow). AGPL-3.0-or-later"
TIMESTAMP_URL = "http://time.certum.pl"

PORTABLE_NAME = f"{APP_ID}-portable"          # nazwa robocza (inna niż wersji folderowej – osobne pliki .pkg)
SETUP_NAME = f"{APP_ID}-Setup"

EXCLUDES = [
    "tkinter", "unittest", "pydoc", "test", "lib2to3", "pytest", "numpy",
    "ssl", "_ssl", "_hashlib",
    "PySide6.QtNetwork", "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtPdf", "PySide6.QtOpenGL",
    "PySide6.QtDBus", "PySide6.QtSql", "PySide6.QtTest",
    "PIL.ImageTk", "PIL._imagingtk", "PIL.ImageQt",
]
DROP = ["opengl32sw.dll", "qt6network.dll", "qtuiotouchplugin.dll", "qdirect2d.dll", "qminimal.dll",
        "qmodernwindowsstyle.dll", "qwebp.dll", "qtiff.dll", "qicns.dll", "qtga.dll", "qwbmp.dll",
        "libcrypto-3.dll", "libssl-3.dll", "libcrypto-3-x64.dll", "libssl-3-x64.dll"]
# tłumaczenia Qt (OK/Anuluj, menu pól tekstowych) dla każdego języka interfejsu poza angielskim,
# w którym Qt mówi sam: qtbase_xx.qm oraz meta-plik qt_xx.qm
QT_LANGS = [code for code in i18n.LANGUAGES if code != "en"]
KEEP_QM = [f"{prefix}_{code}.qm" for prefix in ("qtbase", "qt") for code in QT_LANGS]
# moduły ładowane dopiero w trakcie działania (PyInstaller nie widzi ich w imporcie z run.py)
HIDDEN_IMPORTS = ["spinacz.renderproc", "spinacz.importers.raster", "spinacz.importers.worker", "spinacz.importers.svg", "spinacz.importers.ghost",
                  "spinacz.printing.worker", "spinacz.printing.gdi", "spinacz.print_dialog", "spinacz.sharing.mail", "spinacz.sharing.winshare",
                  "spinacz.main_window", "spinacz.splash", "spinacz.i18n", "spinacz.qtlang",
                  "spinacz.update_ui", "spinacz.update.controller", "spinacz.update.engine",
                  *(f"spinacz.locales.{code}" for code in i18n.LANGUAGES
                    if code != i18n.SOURCE and code not in languages.TRANSLITERATED)]
# licencje dołączane do programu (obie wersje)
LICENSE_FILES = [("LICENSE", "."), ("THIRD-PARTY-NOTICES.md", "."), ("licenses/*", "licenses")]

# Biblioteki bez podpisu autora: w wydaniu dostają podpis wydawcy (Smart App Control blokuje niepodpisane). Tylko te
# pakiety – każda inna niepodpisana biblioteka zatrzymuje budowanie. Pozostałe mają podpisy swoich autorów.
SIGN_PACKAGES = {"PIL": "Pillow", "pymupdf": "PyMuPDF"}          # folder -> nazwa pakietu
# EPS i PCL: biblioteka z tools/ghostpdl/build.py (wydanie – dokładnie ten plik; kopia bez --sign – dowolna kompilacja)
GPDL = os.path.join(ROOT, "vendor", "gpdldll64.dll")
GPDL_SHA256 = "21b88116d60773b728bf1af0bbed6abcfcad36b9c59c63b981019df803197320"
GPDL_SOURCE = os.path.join(ROOT, "vendor", "ghostpdl-10.08.0-sompdf-source.tar.xz")     # źródła tej biblioteki (AGPL)
GPDL_SOURCE_RELEASE = "1.5.0"                                     # wydanie, do którego są dołączone (THIRD-PARTY-NOTICES.md)
GPDL_MODULE = "spinacz.importers._gpdl"
SIGN_FILES = {os.path.basename(GPDL): GPDL_SHA256}                # plik w folderze głównym -> SHA-256 przed podpisem
LIBRARY_EXT = (".dll", ".pyd", ".exe")

# Inno Setup 6 – zmienna ISCC, PATH albo typowe miejsca instalacji
ISCC_CANDIDATES = [
    os.environ.get("ISCC", ""),
    shutil.which("ISCC") or "",
    r"D:\PROGRAMY\Inno Setup 6\ISCC.exe",
    os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Inno Setup 6", "ISCC.exe"),
    os.path.join(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"), "Inno Setup 6", "ISCC.exe"),
    os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "Inno Setup 6", "ISCC.exe"),
]


def _qt_app():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    # platforma offscreen w Windows ma pustą bazę czcionek – wskazujemy folder systemowy
    os.environ.setdefault("QT_QPA_FONTDIR", os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts"))
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def _pixmap_png(pm) -> bytes:
    from PySide6.QtCore import QBuffer, QIODevice
    buf = QBuffer()
    buf.open(QIODevice.WriteOnly)
    pm.save(buf, "PNG")
    return bytes(buf.data())


def make_icon(path: str) -> None:
    from PIL import Image

    from spinacz import icons
    _qt_app()
    images = []
    for s in (256, 128, 64, 48, 40, 32, 24, 20, 16):
        pm = icons.render_svg(icons.app_icon_svg(), s, s, 1.0)
        images.append(Image.open(io.BytesIO(_pixmap_png(pm))).convert("RGBA"))
    images[0].save(path, format="ICO", sizes=[im.size for im in images], append_images=images[1:])
    images[0].save(os.path.join(os.path.dirname(path), "icon_256.png"))


def make_splash(path: str) -> None:
    """Obrazek bootloadera: pierwsza klatka ekranu ładowania (spinacz/splash.py), z ostrymi
    przezroczystymi rogami – po starcie Pythona w tym samym miejscu pojawia się wersja animowana.
    Obrazek nie zawiera słów (powstaje przy budowaniu, nie zna języka użytkownika) – napisy
    w wybranym języku dopisuje dopiero ekran Qt."""
    _qt_app()
    from PySide6.QtGui import QFontDatabase
    if "Segoe UI" not in QFontDatabase.families():
        raise RuntimeError("Brak czcionek – ekran powitalny byłby nieczytelny.")
    from spinacz import splash
    splash.render_static(path)


def make_version_file(path: str) -> None:
    parts = (__version__.split(".") + ["0", "0", "0", "0"])[:4]
    tup = ", ".join(str(int(p)) for p in parts)
    txt = f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers=({tup}), prodvers=({tup}), mask=0x3f, flags=0x0, OS=0x40004,
                    fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[
    StringFileInfo([StringTable('040904b0', [
      StringStruct('CompanyName', '{ORG_NAME}'),
      StringStruct('FileDescription', '{APP_NAME} – {APP_FULL_NAME}'),
      StringStruct('FileVersion', '{__version__}'),
      StringStruct('InternalName', '{APP_ID}'),
      StringStruct('LegalCopyright', '{COPYRIGHT}'),
      StringStruct('OriginalFilename', '{APP_ID}.exe'),
      StringStruct('ProductName', '{APP_NAME}'),
      StringStruct('ProductVersion', '{__version__}')])]),
    VarFileInfo([VarStruct('Translation', [0x0409, 1200])])
  ]
)
"""
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(txt)


# --------------------------------------------------------------------------
# Grafiki kreatora instalacji (Inno Setup: BMP 32-bit z kanałem alfa, kilka rozmiarów dla skalowania)
# --------------------------------------------------------------------------

# Kreator „modern dynamic” (Inno Setup 6.7) ma obszar obrazka 215×412 px i ikonę nagłówka ok. 55 px przy skali 100%;
# Inno wybiera z listy najbliższy rozmiar (najlepiej nie mniejszy), więc drabinka obejmuje skale ekranu do 250%.
WIZARD_SCALES = (100, 125, 150, 175, 200, 250)
WIZARD_W, WIZARD_H = 215, 412          # duży obrazek z lewej (strona końcowa) przy 100%
SMALL_SIDE = 55                        # mała ikona w nagłówku pozostałych stron przy 100%


def _write_bmp32(img, path: str) -> None:
    """QImage → BMP 32-bit BI_RGB, wiersze od dołu, alfa wstępnie przemnożona (WizardImageAlphaFormat=premultiplied)."""
    from PySide6.QtGui import QImage
    img = img.convertToFormat(QImage.Format_ARGB32_Premultiplied)
    w, h = img.width(), img.height()
    stride = img.bytesPerLine()
    raw = bytes(img.constBits())
    rows = [raw[y * stride: y * stride + w * 4] for y in range(h)]   # w pamięci little-endian = B, G, R, A
    data = b"".join(reversed(rows))
    header = struct.pack("<2sIHHI", b"BM", 14 + 40 + len(data), 0, 0, 14 + 40)
    info = struct.pack("<IiiHHIIiiII", 40, w, h, 1, 32, 0, len(data), 3780, 3780, 0, 0)
    with open(path, "wb") as fh:
        fh.write(header + info + data)


def make_wizard_images(out_dir: str) -> dict[str, str]:
    """Obrazki kreatora w stylu ekranu ładowania: gradient w kolorach ikony, kartki ze spinaczem
    i nazwa programu (bez innych słów – kreator jest w 7 językach). Zwraca listy plików dla .iss."""
    _qt_app()
    from PySide6.QtCore import QPointF, QRectF, Qt
    from PySide6.QtGui import QColor, QFont, QImage, QLinearGradient, QPainter

    from spinacz import icons
    os.makedirs(out_dir, exist_ok=True)
    big, small = [], []
    for pct in WIZARD_SCALES:
        k = pct / 100.0
        w, h = round(WIZARD_W * k), round(WIZARD_H * k)
        img = QImage(w, h, QImage.Format_ARGB32_Premultiplied)
        img.fill(Qt.transparent)
        p = QPainter(img)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.TextAntialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        g = QLinearGradient(QPointF(0, 0), QPointF(w * 0.6, h))
        g.setColorAt(0.0, QColor("#9BB8D8"))
        g.setColorAt(0.55, QColor("#7596BE"))
        g.setColorAt(1.0, QColor("#5A7EA8"))
        p.fillRect(QRectF(0, 0, w, h), g)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 255, 255, 18))
        p.drawEllipse(QPointF(w * 1.0, h * 0.12), 140 * k, 140 * k)
        p.setBrush(QColor(255, 255, 255, 12))
        p.drawEllipse(QPointF(w * 0.05, h * 0.98), 120 * k, 120 * k)
        side = round(120 * k)
        cy = h * 0.36
        pm = icons.render_svg(icons.app_icon_svg(), side, side, 1.0)
        p.drawPixmap(round((w - side) / 2), round(cy - side / 2), pm)
        f = QFont("Segoe UI")
        f.setPixelSize(round(27 * k))
        f.setWeight(QFont.DemiBold)
        p.setFont(f)
        p.setPen(QColor("#FFFFFF"))
        p.drawText(QRectF(0, cy + side / 2 + 12 * k, w, 38 * k), Qt.AlignHCenter | Qt.AlignVCenter, APP_NAME)
        f2 = QFont("Segoe UI")
        f2.setPixelSize(round(14 * k))
        p.setFont(f2)
        p.setPen(QColor(255, 255, 255, 205))
        p.drawText(QRectF(0, cy + side / 2 + 50 * k, w, 22 * k), Qt.AlignHCenter | Qt.AlignVCenter,
                   APP_FULL_NAME)
        f3 = QFont("Segoe UI")
        f3.setPixelSize(round(12 * k))
        p.setFont(f3)
        p.setPen(QColor(255, 255, 255, 150))
        p.drawText(QRectF(0, h - 34 * k, w, 20 * k), Qt.AlignHCenter | Qt.AlignVCenter, "v" + __version__)
        p.end()
        path = os.path.join(out_dir, f"wizard_{pct}.bmp")
        _write_bmp32(img, path)
        big.append(path)

        s = round(SMALL_SIDE * k)
        simg = QImage(s, s, QImage.Format_ARGB32_Premultiplied)
        simg.fill(Qt.transparent)
        p = QPainter(simg)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.drawPixmap(0, 0, icons.render_svg(icons.app_icon_svg(), s, s, 1.0))
        p.end()
        spath = os.path.join(out_dir, f"wizard_small_{pct}.bmp")
        _write_bmp32(simg, spath)
        small.append(spath)
    return {"WizardImages": ",".join(big), "WizardSmallImages": ",".join(small)}


# --------------------------------------------------------------------------
# PyInstaller
# --------------------------------------------------------------------------

def make_spec(path: str, ico: str, ver: str, splash: str, onedir_splash: bool = False, signed: bool = False) -> None:
    # (tylko do pomiarów: --onedir-splash dodaje ekran bootloadera także do wersji folderowej)
    od_splash, od_bins = ("splash, ", "splash.binaries, ") if onedir_splash else ("", "")
    spec = f'''# -*- mode: python ; coding: utf-8 -*-
# Wygenerowane przez build_exe.py – nie edytuj ręcznie.
import os

EXCLUDES = {EXCLUDES!r}
DROP = set({DROP!r})
KEEP_QM = set({KEEP_QM!r})

a = Analysis(
    [{os.path.join(ROOT, "run.py")!r}],
    pathex=[{ROOT!r}],
    binaries={[(GPDL, ".")] if os.path.isfile(GPDL) else []!r},
    datas={[(os.path.join(ROOT, src), dest) for src, dest in LICENSE_FILES]!r},
    hiddenimports={HIDDEN_IMPORTS!r},
    excludes=EXCLUDES,
    runtime_hooks=[{os.path.join(ROOT, "rth_mpchild.py")!r}],
    noarchive=False,
)


def _keep(entry):
    dest = entry[0].replace("\\\\", "/")
    base = os.path.basename(dest).lower()
    if base in DROP:
        return False
    if "/translations/" in dest and base.endswith(".qm") and base not in KEEP_QM:
        return False
    return True


a.binaries = [e for e in a.binaries if _keep(e)]
a.datas = [e for e in a.datas if _keep(e)]

import sys
sys.path.insert(0, {ROOT!r})
import build_exe
if {signed!r}:
    # podpis przed spakowaniem, żeby obie wersje zawierały te same podpisane pliki
    a.binaries = build_exe.sign_libraries(a.binaries, {os.path.join(ROOT, "build", "signed")!r})

# EPS/PCL: wersja instalowana ma bibliotekę obok programu, przenośna – spakowaną w pliku .exe i rozpakowywaną dopiero
# przy pierwszym pliku EPS lub PCL (nie spowalnia startu)
portable_binaries, installed_module, portable_module = build_exe.gpdl_modules(a.binaries, {os.path.join(ROOT, "build", "gpdl")!r})
pyz = PYZ(a.pure, installed_module)
portable_pyz = PYZ(a.pure, portable_module, name=os.path.join(workpath, "portable.pyz"))

# 1) wersja przenośna – jeden plik; ekran powitalny bootloadera zasłania rozpakowywanie
splash = Splash({splash!r}, binaries=portable_binaries, datas=a.datas, text_pos=None, always_on_top=False)
portable = EXE(
    portable_pyz,
    a.scripts,
    splash,
    splash.binaries,
    portable_binaries,
    a.datas,
    [],
    name={PORTABLE_NAME!r},
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    icon={ico!r},
    version={ver!r},
    # rozpakowanie do własnego folderu programu (sprzątanie pozostałości w app.py)
    runtime_tmpdir=r"%LOCALAPPDATA%\\{APP_ID}\\runtime",
)

# 2) wersja do instalacji – folder: nic nie trzeba rozpakowywać, bez ekranu bootloadera (Tcl/Tk tylko by
#    spowalniał start – ekran ładowania Qt pojawia się od razu)
exe = EXE(
    pyz,
    a.scripts,
    {od_splash}[],
    exclude_binaries=True,
    name={APP_ID!r},
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    icon={ico!r},
    version={ver!r},
)
coll = COLLECT(exe, {od_bins}a.binaries, a.datas, strip=False, upx=False, name={APP_ID!r})
'''
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(spec)


def find_iscc() -> "str | None":
    for c in ISCC_CANDIDATES:
        if c and os.path.isfile(c):
            return c
    return None


def find_signtool() -> str:
    found = os.environ.get("SIGNTOOL", "") or shutil.which("signtool") or ""
    if not found:
        kits = os.path.join(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"), "Windows Kits", "10", "bin")
        found = max(glob.glob(os.path.join(kits, "10.*", "x64", "signtool.exe")), default="")
    if not found or not os.path.isfile(found):
        raise SystemExit("Brak signtool.exe (Windows SDK) – potrzebny do --sign.")
    return found


def sign_command() -> list[str]:
    """Certyfikat wybierany jest po nazwie wydawcy (trust.PUBLISHERS), więc odnowienie niczego tu nie zmienia."""
    return [find_signtool(), "sign", "/n", trust.PUBLISHERS[0].common_name, "/fd", "sha256", "/td", "sha256",
            "/tr", TIMESTAMP_URL, "/d", APP_NAME, "/du", trust.REPO_URL]


def check_signed(path: str) -> None:
    """Podpis musi przejść dokładnie tę regułę, którą program sprawdza przed aktualizacją."""
    from spinacz.update import authenticode, winapi
    with winapi.LockedFile(path) as f:
        if not authenticode.file_is_trusted(f, trust.PUBLISHERS):
            raise SystemExit(f"Podpis nie zgadza się z regułą wydawcy: {path}")


def sign(*paths: str) -> None:
    r = subprocess.run([*sign_command(), *paths], cwd=ROOT)
    if r.returncode != 0:
        raise SystemExit(f"signtool zakończył się błędem ({r.returncode}). Zaloguj się w SimplySign Desktop.")
    for p in paths:
        check_signed(p)


def has_signature(path: str) -> bool:
    """Czy plik PE ma osadzony podpis (tablica certyfikatów niepusta) – nie mówi, czy podpis jest ważny."""
    with open(path, "rb") as fh:
        head = fh.read(0x40)
        if head[:2] != b"MZ":
            raise ValueError(f"to nie jest plik PE: {path}")
        fh.seek(struct.unpack_from("<I", head, 0x3C)[0])
        pe = fh.read(24 + 112 + 5 * 8)
    if pe[:4] != b"PE\0\0":
        raise ValueError(f"to nie jest plik PE: {path}")
    tables = 24 + (112 if struct.unpack_from("<H", pe, 24)[0] == 0x20B else 96)
    return struct.unpack_from("<II", pe, tables + 4 * 8)[1] != 0           # IMAGE_DIRECTORY_ENTRY_SECURITY


def signature_is_valid(path: str) -> bool:
    """Ważny podpis dowolnego wydawcy (autora biblioteki)."""
    from spinacz.update import authenticode, winapi
    with winapi.LockedFile(path) as f:
        return authenticode.signer(f) is not None


def package_hash(package: str, path: str) -> str:
    """SHA-256 pliku zapisany w pakiecie (RECORD); pusty, gdy plik do niego nie należy."""
    for f in importlib.metadata.files(package) or ():
        if f.hash is not None and f.hash.mode == "sha256" and os.path.samefile(f.locate(), path):
            return f.hash.value
    return ""


def sign_libraries(binaries: list, out_dir: str) -> list:
    """Z pliku .spec (--sign): biblioteki bez podpisu autora zastępuje ich podpisanymi kopiami (pliki w środowisku
    zostają bez zmian). Podpisuje tylko pakiety z SIGN_PACKAGES i tylko pliki zgodne z zapisem pakietu."""
    shutil.rmtree(out_dir, ignore_errors=True)
    result, copies = [], []
    for dest, src, kind in binaries:
        if dest.lower().endswith(LIBRARY_EXT):
            if has_signature(src):
                if not signature_is_valid(src):
                    raise SystemExit(f"Nieważny podpis autora biblioteki: {src}")
            else:
                folder = dest.replace("\\", "/").partition("/")[0]
                if folder not in SIGN_PACKAGES and dest not in SIGN_FILES:
                    raise SystemExit(f"Niepodpisana biblioteka spoza listy SIGN_PACKAGES: {dest}")
                copy = os.path.join(out_dir, dest)
                os.makedirs(os.path.dirname(copy), exist_ok=True)
                shutil.copy2(src, copy)
                with open(copy, "rb") as fh:
                    digest = hashlib.file_digest(fh, "sha256")
                if dest in SIGN_FILES:
                    if digest.hexdigest() != SIGN_FILES[dest]:
                        raise SystemExit(f"Inna suma kontrolna niż zapisana w build_exe.py: {src}")
                elif base64.urlsafe_b64encode(digest.digest()).rstrip(b"=").decode() != package_hash(SIGN_PACKAGES[folder], src):
                    raise SystemExit(f"Plik różni się od zapisanego w pakiecie {SIGN_PACKAGES[folder]}: {src}")
                src = copy
                copies.append(copy)
        result.append((dest, src, kind))
    if copies:
        print("Podpis wydawcy dla bibliotek: " + ", ".join(os.path.relpath(c, out_dir) for c in copies), flush=True)
        sign(*copies)
    return result


def gpdl_modules(binaries: list, out_dir: str) -> "tuple[list, list, list]":
    """Z pliku .spec: (biblioteki wersji przenośnej, moduł z sumą kontrolną dla instalowanej, moduł z sumą i biblioteką
    dla przenośnej). Bez biblioteki (nie skompilowano jej) program po prostu nie otworzy EPS i PCL."""
    import lzma
    name = os.path.basename(GPDL)
    src = next((s for d, s, _ in binaries if d == name), None)
    if src is None:
        return list(binaries), [], []
    with open(src, "rb") as fh:
        data = fh.read()
    sha = hashlib.sha256(data).hexdigest()
    modules = []
    for sub, packed in (("installed", None), ("portable", lzma.compress(data, preset=9 | lzma.PRESET_EXTREME))):
        path = os.path.join(out_dir, sub, "_gpdl.py")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="ascii") as fh:
            fh.write(f"SHA256 = {sha!r}\nDATA = {packed!r}\n")
        modules.append([(GPDL_MODULE, path, "PYMODULE")])
    return [b for b in binaries if b[0] != name], *modules


def packed_gpdl(portable: str) -> "tuple[str, bytes]":
    """(suma kontrolna, biblioteka) schowane w wersji przenośnej; puste, gdy ich nie ma."""
    import lzma

    from PyInstaller.archive.readers import CArchiveReader
    archive = CArchiveReader(portable)
    for name in archive.toc:
        if name.endswith(".pyz") or name.startswith("PYZ"):
            inner = archive.open_embedded_archive(name)
            if GPDL_MODULE in inner.toc:
                values: dict = {}
                exec(inner.extract(GPDL_MODULE), values)             # moduł, który przed chwilą zbudowaliśmy
                return values["SHA256"], lzma.decompress(values["DATA"])
    return "", b""


def check_libraries(dist_dir: str, portable: str) -> int:
    """Każda biblioteka obu wersji ma ważny podpis (autora albo wydawcy), a w wersji przenośnej są te same pliki.
    Zwraca liczbę sprawdzonych bibliotek."""
    import tempfile

    from PyInstaller.archive.readers import CArchiveReader
    inner = os.path.join(dist_dir, "_internal")
    folder: dict[str, str] = {}
    for path in glob.glob(os.path.join(dist_dir, "**", "*"), recursive=True):
        if path.lower().endswith(LIBRARY_EXT):
            if not signature_is_valid(path):
                raise SystemExit(f"Biblioteka bez ważnego podpisu: {path}")
            with open(path, "rb") as fh:
                folder[os.path.relpath(path, inner).lower()] = hashlib.file_digest(fh, "sha256").hexdigest()
    archive = CArchiveReader(portable)
    packed: set[str] = set()
    with tempfile.TemporaryDirectory() as tmp:
        for name in archive.toc:
            if not name.lower().endswith(LIBRARY_EXT):
                continue
            data = archive.extract(name)
            key = os.path.normpath(name).lower()
            packed.add(key)
            if key in folder:
                if hashlib.sha256(data).hexdigest() != folder[key]:
                    raise SystemExit(f"Inna biblioteka w wersji przenośnej niż w folderowej: {name}")
                continue
            path = os.path.join(tmp, f"{len(packed)}.dll")          # tylko w wersji przenośnej (ekran bootloadera)
            with open(path, "wb") as fh:
                fh.write(data)
            if not signature_is_valid(path):
                raise SystemExit(f"Biblioteka wersji przenośnej bez ważnego podpisu: {name}")
    gpdl = os.path.basename(GPDL)
    if gpdl in folder:
        sha, data = packed_gpdl(portable)
        if not folder[gpdl] == sha == hashlib.sha256(data).hexdigest():
            raise SystemExit("Inna biblioteka EPS/PCL w wersji przenośnej niż w folderowej.")
        packed.add(gpdl)
    missing = {k for k in folder if not k.startswith("..")} - packed
    if missing or not packed:
        raise SystemExit(f"Brak bibliotek w wersji przenośnej: {sorted(missing)}")
    return len(packed | set(folder))


def read_public_key(path: str) -> trust.Key:
    """Klucz publiczny z pliku .ispublickey (ISSigTool export-public-key)."""
    values = {}
    with open(path, encoding="ascii") as fh:
        for line in fh:
            name, _, value = line.strip().partition(" ")
            values[name] = value
    return trust.Key(values["key-id"], values["public-x"], values["public-y"])


def write_issig_keys(keys: "tuple[trust.Key, ...]", path: str) -> None:
    """Klucze wydań dla instalatora – te same, które ma program."""
    lines = ["; Wygenerowane przez build_exe.py z spinacz/update/trust.py", "[ISSigKeys]"]
    lines += [f'Name: release{i}; RuntimeID: release{i}; KeyID: "{k.key_id}"; PublicX: "{k.x}"; PublicY: "{k.y}"'
              for i, k in enumerate(keys, 1)]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8-sig", newline="\r\n") as fh:
        fh.write("\n".join(lines) + "\n")


def build_installer(dist_dir: str, wizard: dict[str, str], ico: str, test: bool = False,
                    extra: "list[str] | None" = None, keys: "tuple[trust.Key, ...] | None" = None,
                    version: str = "", name: str = "", signed: bool = False) -> "str | None":
    """test=True: kopia testowa (/DTestBuild – osobny identyfikator, nazwa „… TEST”, osobny klucz ustawień),
    plik dist\\SoMPDF-Setup-TEST.exe; extra: dodatkowe parametry ISCC, np. /DTestOriginalUser; keys, version
    i name – tylko w kopii testowej."""
    if not test and (keys is not None or version or name):
        raise ValueError("keys, version i name tylko w kopii testowej")
    keys = trust.KEYS if keys is None else keys
    iscc = find_iscc()
    if not iscc:
        print("\nUWAGA: brak Inno Setup 6 (ISCC.exe) – instalator nie powstał. Zainstaluj go, np.:\n"
              "  winget install JRSoftware.InnoSetup --scope user --location \"D:\\PROGRAMY\\Inno Setup 6\"",
              flush=True)
        return None
    out_dir = os.path.join(ROOT, "dist")
    defines = {
        "AppVersion": version or __version__,
        "AppName": APP_NAME,
        "AppId": APP_ID,
        "AppPublisher": ORG_NAME,
        "AppUserModelID": f"{ORG_NAME}.{APP_ID}.1",        # jak w spinacz/app.py – przypięcia na pasku zadań
        "DistDir": dist_dir,
        "OutputDir": out_dir,
        "OutputName": name or SETUP_NAME + ("-TEST" if test else ""),
        "SetupIcon": ico,
        "AppUrl": trust.REPO_URL,
        "AppCopyright": COPYRIGHT,
        **wizard,
    }
    if keys:
        defines["IssigKeys"] = os.path.join(ROOT, "build", "installer", "issig_keys.iss")
        write_issig_keys(keys, defines["IssigKeys"])
    else:
        print("\nUWAGA: brak kluczy wydań (spinacz/update/trust.py) – instalator nie sprawdzi nowszej wersji.",
              flush=True)
    if test:
        defines["TestBuild"] = "1"
    options = []
    if signed:
        defines["SignName"] = "som"
        # $q = cudzysłów, $f = plik (Inno Setup)
        options = ["/Ssom=" + " ".join(f"$q{a}$q" if " " in a else a for a in sign_command()) + " $f"]
    cmd = [iscc, "/Q", *options, *(f"/D{k}={v}" for k, v in defines.items()), *(extra or []),
           os.path.join(ROOT, "installer", "SoMPDF.iss")]
    print("\n" + " ".join(f'"{c}"' if " " in c else c for c in cmd), flush=True)
    r = subprocess.run(cmd, cwd=ROOT)
    if r.returncode != 0:
        raise SystemExit(f"Inno Setup zakończył się błędem ({r.returncode}).")
    setup = os.path.join(out_dir, defines["OutputName"] + ".exe")
    if signed:
        check_signed(setup)
    return setup


def exe_version(path: str) -> str:
    """Wersja z zasobów pliku .exe (np. „1.1.0”)."""
    import ctypes
    ver = ctypes.WinDLL("version")
    size = ver.GetFileVersionInfoSizeW(path, None)
    if not size:
        return ""
    buf = ctypes.create_string_buffer(size)
    ver.GetFileVersionInfoW(path, 0, size, buf)
    ptr, n = ctypes.c_void_p(), ctypes.c_uint()
    if not ver.VerQueryValueW(buf, "\\", ctypes.byref(ptr), ctypes.byref(n)):
        return ""
    ms, ls = struct.unpack_from("<II", ctypes.string_at(ptr.value + 8, 8))     # dwFileVersionMS/LS
    parts = [ms >> 16, ms & 0xFFFF, ls >> 16, ls & 0xFFFF]
    while len(parts) > 3 and parts[-1] == 0:
        parts.pop()
    return ".".join(map(str, parts))


def option(name: str) -> str:
    return next((a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith(f"--{name}=")), "")


def installer_only(test: bool = False) -> int:
    """Nowy instalator z gotowej wersji folderowej (bez PyInstaller) – po zmianach tylko w installer\\SoMPDF.iss.
    test=True: kopia testowa, zostaje w dist (nie trafia obok plików do wydania)."""
    dist_dir = os.path.join(ROOT, "dist", APP_ID)
    exe = os.path.join(dist_dir, f"{APP_ID}.exe")
    if not os.path.isfile(exe):
        raise SystemExit(f"Brak wersji folderowej: {dist_dir} – potrzebne pełne budowanie.")
    have = exe_version(exe)
    if have != __version__:
        raise SystemExit(f"Wersja w dist ({have}) różni się od __version__ ({__version__}) – potrzebne pełne budowanie.")
    ico = os.path.join(ROOT, "assets", "icon.ico")
    wizard = make_wizard_images(os.path.join(ROOT, "build", "installer"))
    signed = "--sign" in sys.argv[1:] and not test
    if signed:
        check_signed(exe)
    args: dict = {}
    extra = []
    if test:
        extra = [a for a in sys.argv[1:] if a.startswith("/D")]
        key_file, url = option("test-keys"), option("test-url")
        args = {"keys": (read_public_key(key_file),) if key_file else (), "version": option("test-version"),
                "name": option("test-name")}
        if url:
            extra += [f"/DUpdateLatestUrl={url}latest.txt", f"/DUpdateFilesUrl={url}"]
    setup = build_installer(dist_dir, wizard, ico, test=test, extra=extra, signed=signed, **args)
    if not setup:
        return 1
    target = setup if test else os.path.join(ROOT, os.path.basename(setup))
    if not test:
        shutil.copy2(setup, target)
    print(f"\nGotowe:\n  {target}  ({os.path.getsize(target) / 1024 / 1024:.1f} MB)", flush=True)
    return 0


def main() -> int:
    sys.stdout.reconfigure(line_buffering=True)
    if "--test-installer" in sys.argv[1:]:
        return installer_only(test=True)
    if "--installer-only" in sys.argv[1:]:
        return installer_only()
    with_installer = "--no-installer" not in sys.argv[1:]
    signed = "--sign" in sys.argv[1:]
    if signed:
        sign_command()                  # brak signtool ma wyjść na jaw przed budowaniem, a nie po nim
    if not os.path.isfile(GPDL):
        if signed:
            raise SystemExit(f"Brak {GPDL} – patrz tools/ghostpdl/build.py.")
        print("UWAGA: brak vendor\\gpdldll64.dll (tools/ghostpdl/build.py) – ta kopia nie otworzy EPS i PCL.", flush=True)
    build = os.path.join(ROOT, "build")
    os.makedirs(build, exist_ok=True)
    assets = os.path.join(ROOT, "assets")
    ico = os.path.join(assets, "icon.ico")
    splash = os.path.join(assets, "splash.png")
    make_icon(ico)
    make_splash(splash)
    ver = os.path.join(build, "version_info.txt")
    make_version_file(ver)
    wizard = make_wizard_images(os.path.join(build, "installer")) if with_installer else {}
    spec = os.path.join(build, f"{APP_ID}.spec")
    make_spec(spec, ico, ver, splash, onedir_splash="--onedir-splash" in sys.argv[1:], signed=signed)

    dist = os.path.join(ROOT, "dist")
    cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean",
           "--distpath", dist, "--workpath", os.path.join(build, "pyi"), spec]
    print(" ".join(cmd), flush=True)
    r = subprocess.run(cmd, cwd=ROOT)
    if r.returncode != 0:
        return r.returncode

    # wersja przenośna pod zwykłą nazwą programu
    portable = os.path.join(dist, f"{PORTABLE_NAME}.exe")
    if signed:
        sign(portable, os.path.join(dist, APP_ID, f"{APP_ID}.exe"))
        print(f"Biblioteki z ważnym podpisem: {check_libraries(os.path.join(dist, APP_ID), portable)}", flush=True)
    target = os.path.join(ROOT, f"{APP_ID}.exe")
    shutil.copy2(portable, target)
    results = [(target, os.path.getsize(target))]

    if with_installer:
        dist_dir = os.path.join(dist, APP_ID)
        if not os.path.isfile(os.path.join(dist_dir, f"{APP_ID}.exe")):
            raise SystemExit(f"Brak wersji folderowej: {dist_dir}")
        setup = build_installer(dist_dir, wizard, ico, signed=signed)
        if setup:
            setup_target = os.path.join(ROOT, os.path.basename(setup))
            shutil.copy2(setup, setup_target)
            results.append((setup_target, os.path.getsize(setup_target)))
        folder = sum(os.path.getsize(f) for f in glob.glob(os.path.join(dist_dir, "**", "*"), recursive=True)
                     if os.path.isfile(f))
        print(f"\nWersja folderowa: {dist_dir}  ({folder / 1024 / 1024:.1f} MB po instalacji)", flush=True)

    print("\nGotowe:", flush=True)
    for path, size in results:
        print(f"  {path}  ({size / 1024 / 1024:.1f} MB)", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
