"""Mierzy czas uruchamiania zbudowanego programu (prawdziwe okna na ekranie – uruchamiać świadomie).

Użycie:  python tools/startup_timing.py ŚCIEŻKA.exe [--runs 5] [--env KLUCZ=WARTOŚĆ ...] [--lang en]

Dla każdego uruchomienia podaje (w sekundach od startu procesu):
  pierwsze  – pierwsze widoczne okno programu (ekran bootloadera albo ekran ładowania Qt),
  qt        – pierwsze okno Qt (ekran ładowania – Python już działa),
  okno      – widoczne okno główne (wysokość > 420 px logicznych),
a na końcu medianę. Program jest zamykany na siłę (bez zapisu ustawień przy zamykaniu).
"""
from __future__ import annotations

import argparse
import ctypes
import os
import statistics
import subprocess
import sys
import time
from ctypes import wintypes

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
user32.SetProcessDPIAware()

EnumWindowsProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
kernel32.OpenProcess.restype = wintypes.HANDLE


def _image_path(pid: int, cache: dict) -> str:
    if pid in cache:
        return cache[pid]
    h = kernel32.OpenProcess(0x1000, False, pid)
    path = ""
    if h:
        buf = ctypes.create_unicode_buffer(1024)
        size = wintypes.DWORD(1024)
        if kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
            path = buf.value
        kernel32.CloseHandle(h)
    cache[pid] = os.path.normcase(path)
    return cache[pid]


def _windows_of(exe: str, cache: dict):
    found = []

    def cb(hwnd, _lp):
        if not user32.IsWindowVisible(hwnd):
            return True
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if _image_path(pid.value, cache) == exe:
            r = wintypes.RECT()
            user32.GetWindowRect(hwnd, ctypes.byref(r))
            scale = (user32.GetDpiForWindow(hwnd) or 96) / 96.0
            cls = ctypes.create_unicode_buffer(64)
            user32.GetClassNameW(hwnd, cls, 64)
            # rozmiar w pikselach logicznych (niezależnie od skalowania ekranu)
            found.append((cls.value, (r.right - r.left) / scale, (r.bottom - r.top) / scale))
        return True

    user32.EnumWindows(EnumWindowsProc(cb), 0)
    return found


def run_once(exe: str, args: list[str], env: dict, timeout: float = 30.0):
    exe_n = os.path.normcase(os.path.abspath(exe))
    cache: dict = {}
    t0 = time.perf_counter()
    proc = subprocess.Popen([os.path.abspath(exe), *args], env=env)
    # rzeczywista ścieżka procesu (aplikacje z pakietu MSIX widzą AppData przekierowane do własnego folderu)
    for _ in range(200):
        real = _image_path(proc.pid, {})
        if real:
            exe_n = real
            break
        time.sleep(0.002)
    first = qt = main = None
    try:
        while time.perf_counter() - t0 < timeout:
            wins = _windows_of(exe_n, cache)
            now = time.perf_counter() - t0
            if wins and first is None:
                first = now
            qts = [(w, h) for c, w, h in wins if c.startswith("Qt")]
            if qts and qt is None:
                qt = now
            # ekran ładowania ma 532×348 px logicznych, okno główne jest wyraźnie większe
            if any(h > 420 for _w, h in qts):
                main = now
                break
            time.sleep(0.005)
            cache = {k: v for k, v in cache.items() if v}      # nowe procesy (bootloader → Python)
    finally:
        time.sleep(0.8)
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
        proc.wait(10)
        time.sleep(0.7)
    return first, qt, main


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("exe")
    ap.add_argument("--runs", type=int, default=5)
    ap.add_argument("--env", action="append", default=[])
    ap.add_argument("--lang", default=None)
    ap.add_argument("--label", default="")
    a = ap.parse_args()
    env = dict(os.environ)
    for kv in a.env:
        k, v = kv.split("=", 1)
        env[k] = v
    args = ["--lang", a.lang] if a.lang else []
    res = {"pierwsze": [], "qt": [], "okno": []}

    def fmt(v):
        return "–" if v is None else f"{v:.3f}"

    for i in range(a.runs):
        vals = dict(zip(res, run_once(a.exe, args, env)))
        print(f"  {a.label} #{i + 1}: " + ", ".join(f"{k} {fmt(v)} s" for k, v in vals.items()), flush=True)
        for k, v in vals.items():
            if v is not None:
                res[k].append(v)
    # pierwsze uruchomienie po zbudowaniu bywa wolniejsze (skanowanie antywirusowe nowych plików) – mediana
    print(f"{a.label} MEDIANA: " + ", ".join(f"{k} {statistics.median(v):.3f} s" for k, v in res.items() if v),
          flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
