"""Przechodzi kreator instalatora (prawdziwe okna) i zapisuje zrzut każdej strony.

Użycie:  python tools/installer_check.py dist\\SoMPDF-Setup-TEST.exe KATALOG_ZRZUTÓW KATALOG_INSTALACJI [--lang pl]
                                         [--choose NAZWA] [--extra PARAM] [--privileges-only] [--prefix P] [--real]

Instaluje „tylko dla mnie” (/CURRENTUSER) do KATALOG_INSTALACJI, na każdej stronie robi zrzut okna (PrintWindow)
i klika przycisk „dalej”. --privileges-only: tylko zrzut okna wyboru trybu instalacji, bez instalowania.
--lang "": okno wyboru języka (zrzut, lista, zaproponowany język; --choose NAZWA wybiera inny).
Deinstalacja – osobno (unins000.exe /VERYSILENT).

Domyślnie tylko kopia testowa (build_exe.py --test-installer → dist\\SoMPDF-Setup-TEST.exe): prawdziwy instalator
aktualizowałby zainstalowany program, nadpisał skróty i zmienił język programu. --real: świadomie inny plik.
"""
from __future__ import annotations

import argparse
import ctypes
import os
import subprocess
import sys
import time
from ctypes import wintypes

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
user32 = ctypes.WinDLL("user32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
try:
    user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))     # per-monitor v2 – zrzuty w pełnej rozdzielczości
except Exception:
    user32.SetProcessDPIAware()

WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
BM_CLICK, BM_GETCHECK, WM_GETTEXT, WM_GETTEXTLENGTH = 0x00F5, 0x00F0, 0x000D, 0x000E
LB_GETCOUNT = 0x018B


def _text(h) -> str:
    n = user32.SendMessageW(h, WM_GETTEXTLENGTH, 0, 0)
    buf = ctypes.create_unicode_buffer(n + 1)
    user32.SendMessageW(h, WM_GETTEXT, n + 1, buf)
    return buf.value


def _cls(h) -> str:
    buf = ctypes.create_unicode_buffer(128)
    user32.GetClassNameW(h, buf, 128)
    return buf.value


def top_windows(classes: tuple[str, ...]):
    out = []

    def cb(h, _):
        if user32.IsWindowVisible(h) and _cls(h) in classes:
            out.append(h)
        return True

    user32.EnumWindows(WNDENUMPROC(cb), 0)
    return out


def children(h):
    out = []

    def cb(c, _):
        out.append(c)
        return True

    user32.EnumChildWindows(h, WNDENUMPROC(cb), 0)
    return out


def capture(h, path: str) -> bool:
    from PIL import Image
    r = wintypes.RECT()
    user32.GetWindowRect(h, ctypes.byref(r))
    w, hh = r.right - r.left, r.bottom - r.top
    if w <= 0 or hh <= 0:                                          # okno właśnie się zamyka
        return False
    hdc = user32.GetWindowDC(h)
    mdc = gdi32.CreateCompatibleDC(hdc)
    bmp = gdi32.CreateCompatibleBitmap(hdc, w, hh)
    gdi32.SelectObject(mdc, bmp)
    user32.PrintWindow(h, mdc, 2)                                  # PW_RENDERFULLCONTENT
    bmi = (ctypes.c_byte * 44)()
    ctypes.memmove(bmi, (ctypes.c_int32 * 4)(40, w, -hh, 0x00200001), 16)   # biSize, w, -h, planes=1|bpp=32
    buf = (ctypes.c_byte * (w * hh * 4))()
    gdi32.GetDIBits(mdc, bmp, 0, hh, buf, bmi, 0)
    Image.frombuffer("RGBA", (w, hh), bytes(buf), "raw", "BGRA", 0, 1).convert("RGB").save(path)
    gdi32.DeleteObject(bmp)
    gdi32.DeleteDC(mdc)
    user32.ReleaseDC(h, hdc)
    return True


def visible_buttons(h):
    return [c for c in children(h) if user32.IsWindowVisible(c) and user32.IsWindowEnabled(c)
            and "Button" in _cls(c)]


def click(h) -> None:
    user32.PostMessageW(h, BM_CLICK, 0, 0)


def _from_setup(h, setup: str) -> bool:
    """Czy okno należy do instalatora (Setup.exe albo jego kopii .tmp w %TEMP%\\is-…)."""
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(h, ctypes.byref(pid))
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    hp = k32.OpenProcess(0x1000, False, pid.value)                 # PROCESS_QUERY_LIMITED_INFORMATION
    if not hp:
        return False
    try:
        buf = ctypes.create_unicode_buffer(1024)
        n = wintypes.DWORD(1024)
        if not k32.QueryFullProcessImageNameW(hp, 0, buf, ctypes.byref(n)):
            return False
        stem = os.path.splitext(os.path.basename(setup))[0].lower()
        return os.path.splitext(os.path.basename(buf.value))[0].lower() == stem
    finally:
        k32.CloseHandle(hp)


def _plain(text: str) -> str:
    return text.replace("&", "").strip("<> ").lower()


def forward_buttons() -> set[str]:
    """Napisy „Dalej”, „Zainstaluj” i „Zakończ” we wszystkich językach instalatora."""
    import gen_installer_langs as gen
    inno = next(d for d in (r"D:\PROGRAMY\Inno Setup 6", r"C:\Program Files (x86)\Inno Setup 6") if os.path.isdir(d))
    out = set()
    for code in gen.order():
        for name in gen.messages_file(code).split(","):
            path = os.path.join(inno, name[9:]) if name.startswith("compiler:") else os.path.join(gen.ROOT, "installer", name)
            for line in gen.read(path).splitlines():
                if line.startswith(("ButtonNext=", "ButtonInstall=", "ButtonFinish=")):
                    out.add(_plain(line.partition("=")[2]))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("setup")
    ap.add_argument("shots")
    ap.add_argument("target")
    ap.add_argument("--lang", default="pl", help="język kreatora (/LANG); pusty = okno wyboru języka")
    ap.add_argument("--choose", default="", help="przy oknie wyboru: nazwa języka do wybrania, np. Italiano")
    ap.add_argument("--extra", action="append", default=[], help="dodatkowy parametr instalatora, np. /TASKS=")
    ap.add_argument("--privileges-only", action="store_true")
    ap.add_argument("--prefix", default="")
    ap.add_argument("--real", action="store_true", help="pozwól na instalator inny niż kopia testowa (*-TEST.exe)")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    if not os.path.basename(a.setup).upper().endswith("-TEST.EXE") and not a.real:
        print("To nie jest kopia testowa (*-TEST.exe) – zbuduj ją: build_exe.py --test-installer, "
              "albo dodaj --real, jeśli naprawdę chodzi o ten plik.", flush=True)
        return 2
    os.makedirs(a.shots, exist_ok=True)
    forward = forward_buttons()
    args = [os.path.abspath(a.setup), f"/DIR={a.target}", *a.extra]
    if a.lang:
        args.append(f"/LANG={a.lang}")
    if not a.privileges_only:
        args.append("/CURRENTUSER")
    proc = subprocess.Popen(args)
    shot = 0

    def snap(h, name):
        nonlocal shot
        shot += 1
        p = os.path.join(a.shots, f"{a.prefix}{shot:02d}_{name}.png")
        if capture(h, p):
            print("zrzut:", p, flush=True)

    # 0) okno wyboru języka: zrzut, wypisanie listy i zaproponowanego języka, wybór --choose, OK
    if not a.lang and not a.privileges_only:
        t0 = time.time()
        dlg = None
        while time.time() - t0 < 20 and dlg is None:
            found = top_windows(("TSelectLanguageForm",))
            dlg = found[0] if found else None
            time.sleep(0.2)
        if dlg is None:
            print("BRAK okna wyboru języka", flush=True)
        else:
            time.sleep(0.6)
            snap(dlg, "jezyk")
            combo = next(c for c in children(dlg) if "Combo" in _cls(c))
            n = user32.SendMessageW(combo, 0x0146, 0, 0)                       # CB_GETCOUNT
            items = []
            for i in range(n):
                ln = user32.SendMessageW(combo, 0x0149, i, 0)                  # CB_GETLBTEXTLEN
                buf = ctypes.create_unicode_buffer(ln + 1)
                user32.SendMessageW(combo, 0x0148, i, buf)                     # CB_GETLBTEXT
                items.append(buf.value)
            cur = user32.SendMessageW(combo, 0x0147, 0, 0)                     # CB_GETCURSEL
            print("języki:", items, flush=True)
            print("zaproponowany:", items[cur] if 0 <= cur < n else None, flush=True)
            if a.choose:
                idx = items.index(a.choose)
                user32.SendMessageW(combo, 0x014E, idx, 0)                     # CB_SETCURSEL
                print("wybrano:", a.choose, flush=True)
            ok = next(c for c in visible_buttons(dlg) if _text(c).replace("&", "").upper() == "OK")
            click(ok)

    # 1) okno wyboru „dla wszystkich / tylko dla mnie” – tylko zrzut (przy --privileges-only), potem koniec
    if a.privileges_only:
        t0 = time.time()
        while time.time() - t0 < 20:
            dlg = [h for h in top_windows(("#32770", "TSelectLanguageForm", "TForm", "TTaskDialogForm"))]
            if dlg:
                time.sleep(0.8)
                snap(dlg[0], "uprawnienia")
                break
            time.sleep(0.2)
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
        return 0

    # 2) kreator: zrzut każdej strony, potem „Dalej”/„Instaluj”/„Zakończ”; okno komunikatu instalatora
    #    (Inno: TTaskDialogForm, systemowe: #32770 – z procesu instalatora) – zrzut, treść i OK
    t0 = time.time()
    last_title = None
    while time.time() - t0 < 180:
        for box in top_windows(("TTaskDialogForm", "#32770")):
            if not _from_setup(box, a.setup):
                continue
            time.sleep(0.5)
            snap(box, "komunikat")
            texts = [_text(c) for c in children(box) if _cls(c) == "Static" and _text(c)]
            print("komunikat:", " | ".join(texts), flush=True)
            btn = next((c for c in visible_buttons(box)), None)
            if btn is not None:
                click(btn)
            time.sleep(0.5)
        wins = top_windows(("TWizardForm",))
        if not wins:
            if proc.poll() is not None:
                break
            time.sleep(0.2)
            continue
        w = wins[0]
        time.sleep(0.7)
        btns = visible_buttons(w)
        texts = {c: _text(c).replace("&", "") for c in btns}
        page = "|".join(sorted(t for t in texts.values() if t))
        if page == last_title:
            time.sleep(0.4)
            continue
        last_title = page
        names = list(texts.values())
        print("strona – przyciski:", names, flush=True)
        snap(w, "strona")
        nxt = None
        for c, t in texts.items():
            tl = _plain(t)
            if tl in forward:
                nxt = c
        if nxt is None:
            time.sleep(0.5)
            continue
        click(nxt)
    proc.wait(30)
    print("instalator zakończył:", proc.returncode, flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
