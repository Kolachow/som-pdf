"""Kompiluje gpdldll64.dll (PostScript/EPS i PCL → PDF) z niezmienionych źródeł GhostPDL, bez czcionek na licencji AFPL.

    python tools/ghostpdl/build.py --archive ghostpdl-10.08.0.tar.xz --fonts KATALOG_URW_BASE35 --work KATALOG
                                   [--only-prepare | --only-build] [--source]

Wynik: vendor/gpdldll64.dll, a z --source także vendor/ghostpdl-10.08.0-sompdf-source.tar.xz (źródła dokładnie tej
biblioteki, do opublikowania razem z programem – AGPL).

Archiwum: https://github.com/ArtifexSoftware/ghostpdl-downloads/releases/tag/gs10080 (AGPL-3.0).
Czcionki: https://github.com/ArtifexSoftware/urw-base35-fonts, wersja 20200910 (AGPL-3.0 z wyjątkiem na osadzanie w PDF).

Zmiany względem oryginału (patrz prepare()):
- pcl/urwfonts (AFPL, zakaz użytku komercyjnego) pominięte; w ich miejscu 35 czcionek URW Base 35, a tabela czcionek drukarki
  wskazuje najbliższy odpowiednik;
- zostają tylko języki PostScript i PCL oraz zapis PDF; bez XPS, PDF, obrazów, OCR, drukarek i uruchamiania poleceń (%pipe%);
- opis pliku mówi, że to zmieniona wersja.
"""
from __future__ import annotations

import argparse
import glob
import hashlib
import os
import re
import shutil
import subprocess
import sys

VERSION = "10.08.0"
ARCHIVE_SHA256 = "94943e3c4adb7115d132b3c28b913672f2e62e6a9d802f7e754e716b1634174a"
HERE = os.path.dirname(os.path.abspath(__file__))
VENDOR = os.path.join(os.path.dirname(os.path.dirname(HERE)), "vendor")
NOTICE = "GhostPDL: PostScript and PCL to PDF. Modified for SoM PDF 2026-12-01 (subset of languages, URW Base 35 fonts)"
VCVARS = r"C:\Program Files (x86)\Microsoft Visual Studio\18\BuildTools\VC\Auxiliary\Build\vcvars64.bat"

# czcionka drukarki (nazwa z tabeli GhostPCL) → czcionka URW Base 35
FONTS = {
    "NimbusMono-": ("NimbusMonoPS-", {}),
    "NimbusRomanNo4-": ("NimbusRoman-", {}),
    "NimbusRomanNo9-": ("NimbusRoman-", {}),
    "NimbusSansNo2-": ("NimbusSans-", {}),
    "URWClassico-": ("NimbusSans-", {}),                       # CG Omega
    "URWClassicSans-": ("NimbusSans-", {"RegularItalic": "Italic"}),          # Univers
    "URWClassicSansCond-": ("NimbusSansNarrow-", {"Italic": "Oblique", "BoldItalic": "BoldOblique"}),
    "AntiqueOlive-": ("NimbusSans-", {}),
    "Garamond-": ("P052-", {"Antiqua": "Roman", "Halbfett": "Bold", "Kursiv": "Italic", "KursivHalbfett": "BoldItalic"}),
    "LetterGothic-": ("NimbusMonoPS-", {}),
}
SINGLE = {"C093-Regular": "Z003-MediumItalic", "Mauritius-Regular": "Z003-MediumItalic", "C011Condensed-Bold": "C059-Bold",
          "Algiers-Medium": "URWGothic-Book", "Algiers-ExtraBold": "URWGothic-Demi", "Symbols": "StandardSymbolsPS",
          "URWDings": "D050000L", "ArtLinePrinter": "NimbusMonoPS-Regular",
          "NimbusSans-Oblique": "NimbusSans-Italic", "NimbusSans-BoldOblique": "NimbusSans-BoldItalic"}


def replacement(name: str) -> str:
    if name in SINGLE:
        return SINGLE[name]
    for prefix, (new, styles) in FONTS.items():
        if name.startswith(prefix):
            style = name[len(prefix):]
            return new + styles.get(style, style)
    return name


def edit(path: str, *changes: "tuple[str, str]") -> None:
    with open(path, encoding="latin-1", newline="") as f:
        s = f.read()
    for a, b in changes:
        if s.count(a) < 1:
            raise SystemExit(f"{path}: brak fragmentu {a!r}")
        s = s.replace(a, b)
    with open(path, "w", encoding="latin-1", newline="") as f:
        f.write(s)


def prepare(archive: str, fonts: str, work: str) -> str:
    with open(archive, "rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != ARCHIVE_SHA256:
            raise SystemExit("Inna suma kontrolna archiwum GhostPDL.")
    src = os.path.join(work, f"ghostpdl-{VERSION}")
    if os.path.exists(src):
        raise SystemExit(f"Katalog już istnieje: {src}")
    os.makedirs(work, exist_ok=True)
    skip = [f"--exclude=ghostpdl-{VERSION}/{d}" for d in ("pcl/urwfonts", "pcl/COPYING.AFPL", "tesseract", "leptonica")]   # OCR
    subprocess.run([os.path.join(os.environ["SystemRoot"], "System32", "tar.exe"), "-xf", archive, "-C", work, *skip], check=True)

    os.makedirs(os.path.join(src, "pcl", "urwfonts"))
    names = set()
    for path in sorted(glob.glob(os.path.join(fonts, "*.ttf"))):
        shutil.copy2(path, os.path.join(src, "pcl", "urwfonts"))
        names.add(os.path.splitext(os.path.basename(path))[0])
    if len(names) != 35:
        raise SystemExit(f"Czcionek powinno być 35, jest {len(names)}.")

    table = os.path.join(src, "pcl", "pl", "plftable.c")
    with open(table, encoding="latin-1", newline="") as f:
        s = f.read()

    def row(m):
        new = replacement(m[2])
        if new not in names:
            raise SystemExit(f"Brak czcionki dla {m[2]} → {new}")
        return m[1] + new + m[3]
    s, n = re.subn(r'(\{\s*"[^"]*",\s*"[^"]*",\s*")([^"]+)("\s*\},\s*\{\')', row, s)
    if n < 80:
        raise SystemExit(f"Tabela czcionek: zmieniono tylko {n} wierszy.")
    with open(table, "w", encoding="latin-1", newline="") as f:
        f.write(s)

    edit(os.path.join(src, "gpdl", "gpdl.mak"), *[(line, "") for line in (
        "\t$(D_)PDF_INCLUDED$(_D)\\\n", "\t$(D_)XPS_INCLUDED$(_D)\\\n", "\t$(ENABLE_URF)\\\n", "\t$(D_)JPG_INCLUDED$(_D)\\\n",
        "\t$(D_)PWG_INCLUDED$(_D)\\\n", "\t$(ENABLE_TIFF)\\\n", "\t$(D_)JBIG2_INCLUDED$(_D)\\\n", "\t$(D_)JP2K_INCLUDED$(_D)\\\n",
        "\t$(D_)PNG_INCLUDED$(_D)\\\n", "\t$(ENABLE_SO)\\\n", "\t$(D_)TXT_INCLUDED$(_D)\\\n",
        *(f"\t$(GPDL_{x}_TOP_OBJ)\\\n" for x in ("PNG", "JP2K", "JBIG2", "TIFF", "PWG", "JPG", "URF", "SO", "TXT")))])
    edit(os.path.join(src, "psi", "msvc.mak"),
         ("FEATURE_DEVS=$(FEATURE_DEVS) $(PSD)msprinter.dev $(GLD)pipe.dev", "FEATURE_DEVS=$(FEATURE_DEVS)"),
         ("FEATURE_DEVS=$(GLD)pipe.dev $(GLD)gsnogc.dev", "FEATURE_DEVS=$(GLD)gsnogc.dev"))
    edit(os.path.join(src, "psi", "gsdll32.rc"),
         ('VALUE "ProductName",      GS_PRODUCT', 'VALUE "ProductName",      GS_PRODUCT\n'
          f'            VALUE "FileDescription",  "{NOTICE}\\0"'))
    return src


def source_archive(src: str) -> str:
    """Archiwum źródeł po zmianach, bez wyników kompilacji."""
    out = os.path.join(VENDOR, f"ghostpdl-{VERSION}-sompdf-source.tar.xz")
    base = os.path.basename(src)
    skip = [f"--exclude={base}/{d}" for d in ("obj64", "bin", "_som_build.bat", "_som_build.log")]
    subprocess.run([os.path.join(os.environ["SystemRoot"], "System32", "tar.exe"), "-cJf", out, *skip, "-C",
                    os.path.dirname(src), base], check=True)
    return out


def build(src: str) -> str:
    args = " ".join(["WIN64=", "MSVC_VERSION=17", "DEVSTUDIO=", "BUILD_XPS=0", "BUILD_PDF=0", "XPS_FEATURE_DEVS=",
                     "PDF_FEATURE_DEVS=", "GS_DEV_DEFAULT=pdfwrite", '"DEVICE_DEVS=$(DD)pdfwrite.dev $(DD)bbox.dev"', "gpdl"])
    bat = os.path.join(src, "_som_build.bat")
    with open(bat, "w", encoding="ascii", newline="\r\n") as f:
        f.write(f'@echo off\ncall "{VCVARS}" || exit /b 1\ncd /d "{src}"\nnmake /nologo -f psi\\msvc.mak {args}\nexit /b %ERRORLEVEL%\n')
    log = os.path.join(src, "_som_build.log")
    with open(log, "wb") as f:
        r = subprocess.run(["cmd", "/d", "/c", bat], stdout=f, stderr=subprocess.STDOUT)
    dll = os.path.join(src, "bin", "gpdldll64.dll")
    if r.returncode or not os.path.isfile(dll):
        raise SystemExit(f"Kompilacja nieudana ({r.returncode}), dziennik: {log}")
    os.makedirs(VENDOR, exist_ok=True)
    return shutil.copy2(dll, VENDOR)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--archive", required=True)
    ap.add_argument("--fonts", required=True)
    ap.add_argument("--work", required=True)
    ap.add_argument("--only-prepare", action="store_true")
    ap.add_argument("--only-build", action="store_true")
    ap.add_argument("--source", action="store_true")
    a = ap.parse_args()
    src = os.path.join(a.work, f"ghostpdl-{VERSION}") if a.only_build else prepare(os.path.abspath(a.archive),
                                                                                  os.path.abspath(a.fonts), os.path.abspath(a.work))
    if a.only_prepare:
        print(src)
        return 0
    dll = build(os.path.abspath(src))
    with open(dll, "rb") as f:
        print(dll, os.path.getsize(dll), hashlib.file_digest(f, "sha256").hexdigest())
    if a.source:
        out = source_archive(os.path.abspath(src))
        print(out, os.path.getsize(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
