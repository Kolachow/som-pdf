"""Przygotowuje pliki wydania dla GitHub Releases z podpisanych plików (build_exe.py --sign).

    python tools/release.py               → dist/release/v1.2.0/ (pliki, podpisy .issig, latest.txt)

Klucz prywatny wydań: plik wskazany zmienną ISSIGTOOL_KEY_FILE (poza repozytorium, nigdy w kodzie).
Skrypt niczego nie publikuje – na końcu wypisuje polecenie gh. Wydanie jest odrzucane, gdy pliki nie są podpisane
przez wydawcę z spinacz/update/trust.py, mają inny numer wersji, są kopią testową albo klucz nie pasuje.
"""
from __future__ import annotations

import datetime
import hashlib
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import build_exe  # noqa: E402
from spinacz import APP_ID, __version__  # noqa: E402
from spinacz.update import engine, issig, release, trust, winapi  # noqa: E402
from spinacz.update.release import Release, Version  # noqa: E402

MIN_WINDOWS_BUILD = 17763                     # Windows 10 1809 – najstarszy wspierany przez Qt 6


def fail(text: str):
    raise SystemExit("NIE: " + text)


def check_exe(path: str) -> None:
    if not os.path.isfile(path):
        fail(f"brak pliku {path}")
    build_exe.check_signed(path)
    numbers, product = winapi.version_info(path)
    v = Version.parse(__version__)
    if numbers != (v.major, v.minor, v.patch, 0) or product != trust.PRODUCT_NAME:
        fail(f"{path}: {product} {numbers}, a ma być {trust.PRODUCT_NAME} {__version__}")


def sign(path: str) -> None:
    tool = os.path.join(os.path.dirname(build_exe.find_iscc() or ""), "ISSigTool.exe")
    if not os.path.isfile(tool):
        fail("brak ISSigTool.exe (Inno Setup 6.5+)")
    subprocess.run([tool, "--allow-overwrite", "--quiet", "sign", path], check=True)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    key = os.environ.get("ISSIGTOOL_KEY_FILE", "")
    if not trust.KEYS:
        fail("spinacz/update/trust.py nie zawiera kluczy wydań")
    if not os.path.isfile(key):
        fail("ustaw ISSIGTOOL_KEY_FILE na plik z kluczem prywatnym wydań")
    if os.path.normcase(os.path.realpath(key)).startswith(os.path.normcase(os.path.realpath(ROOT)) + os.sep):
        fail("klucz prywatny leży w folderze projektu – przenieś go poza repozytorium")
    setup_src = os.path.join(ROOT, f"{APP_ID}-Setup.exe")
    portable_src = os.path.join(ROOT, f"{APP_ID}.exe")
    for p in (setup_src, portable_src):
        check_exe(p)
    count = build_exe.check_libraries(os.path.join(ROOT, "dist", APP_ID), portable_src)
    print(f"Biblioteki z ważnym podpisem: {count}")

    out = os.path.join(ROOT, "dist", "release", f"v{__version__}")
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out)
    setup = os.path.join(out, release.setup_name(__version__))
    portable = os.path.join(out, release.portable_name(__version__))
    shutil.copy2(setup_src, setup)
    shutil.copy2(portable_src, portable)
    with open(setup, "rb") as fh:
        sha = hashlib.file_digest(fh, "sha256").hexdigest()
    r = Release(Version.parse(__version__), os.path.basename(setup), os.path.getsize(setup), sha, MIN_WINDOWS_BUILD,
                datetime.date.today().isoformat())
    latest = os.path.join(out, release.DESCRIPTION)
    with open(latest, "wb") as fh:
        fh.write(release.build_description(r))
    for p in (setup, portable, latest):
        sign(p)

    # kontrola tym samym kodem, którym sprawdza program
    for p in (setup, portable, latest):
        with open(p, "rb") as fh, open(p + release.SIG_EXT, "rb") as sf:
            issig.verify_bytes(fh.read(), os.path.basename(p), sf.read(), trust.KEYS)
    cfg = engine.Config(current=Version(0, 0, 1), exe=portable_src, folder=out)
    engine.verify(cfg, __version__).close()

    files = [setup, setup + release.SIG_EXT, portable, portable + release.SIG_EXT, latest, latest + release.SIG_EXT]
    if __version__ == build_exe.GPDL_SOURCE_RELEASE:
        if not os.path.isfile(build_exe.GPDL_SOURCE):
            fail(f"brak źródeł biblioteki EPS/PCL: {build_exe.GPDL_SOURCE} (tools/ghostpdl/build.py --source)")
        files.append(shutil.copy2(build_exe.GPDL_SOURCE, out))
    print("\nWydanie gotowe:", out)
    for p in files:
        print(f"  {os.path.basename(p):40} {os.path.getsize(p):>12,}")
    print("\nPublikacja (latest.txt musi trafić razem z resztą plików – najpierw szkic, potem publikacja):\n"
          f"  gh release create v{__version__} --draft --title \"SoM PDF {__version__}\" --notes-file NOTATKI.md "
          + " ".join(os.path.relpath(p, ROOT).replace(os.sep, "/") for p in files)
          + f"\n  gh release edit v{__version__} --draft=false --latest")
    return 0


if __name__ == "__main__":
    sys.exit(main())
