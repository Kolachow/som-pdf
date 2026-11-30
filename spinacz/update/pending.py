"""Aktualizacja zaplanowana na następne uruchomienie: %LOCALAPPDATA%\\SoMPDF\\Update\\pending.json.

Zawartość folderu nie jest zaufana: numer wersji jest sprawdzany, nazwa pliku wynika z numeru, a sam instalator
przechodzi pełną weryfikację podpisów tuż przed uruchomieniem. Moduł jest lekki – wczytywany przy każdym starcie."""
from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass

from .. import APP_ID

FILE = "pending.json"
RELAUNCH = "relaunch.json"
RELAUNCH_MAX_AGE = 15 * 60          # pliki do ponownego otwarcia starsze niż tyle sekund są pomijane
MAX_ATTEMPTS = 2          # tyle nieudanych prób i koniec
MAX_DECLINES = 3          # tyle odmów w oknie uprawnień i przestajemy pytać


def update_dir() -> str:
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    return os.path.join(base, APP_ID, "Update")


def exists(folder: "str | None" = None) -> bool:
    return os.path.isfile(os.path.join(folder or update_dir(), FILE))


@dataclass
class Pending:
    version: str
    attempts: int = 0
    declines: int = 0


def _read_json(path: str):
    try:
        with open(path, "rb") as fh:
            raw = fh.read(65537)
        return json.loads(raw.decode("utf-8")) if len(raw) <= 65536 else None
    except (OSError, ValueError):
        return None


def _write_json(path: str, data) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh)
    os.replace(tmp, path)


def load(folder: "str | None" = None) -> "Pending | None":
    from .release import BadDescription, Version
    d = _read_json(os.path.join(folder or update_dir(), FILE))
    if not isinstance(d, dict):
        return None
    try:
        version = str(Version.parse(d.get("version")))
    except (BadDescription, TypeError):
        return None

    def count(key: str) -> int:
        v = d.get(key)
        return v if type(v) is int and 0 <= v <= 1000 else 1000

    return Pending(version, count("attempts"), count("declines"))


def save(p: Pending, folder: "str | None" = None) -> None:
    _write_json(os.path.join(folder or update_dir(), FILE),
                {"version": p.version, "attempts": p.attempts, "declines": p.declines})


def clear(folder: "str | None" = None, files: bool = True) -> None:
    """Usuwa plan (files: także pobrane pliki) – tylko własne nazwy w folderze aktualizacji."""
    d = folder or update_dir()
    try:
        names = os.listdir(d)
    except OSError:
        return
    for n in names:
        if n == FILE or (files and n.startswith("SoMPDF-Setup-") and n.endswith((".exe", ".issig", ".part"))):
            try:
                os.remove(os.path.join(d, n))
            except OSError:
                pass
    if files:
        try:
            os.rmdir(d)
        except OSError:
            pass


def sweep(folder: str, keep: str) -> None:
    """Sprząta pozostałości innych wersji niż keep (nazwa instalatora); plan innej wersji – też."""
    p = load(folder)
    plan_kept = p is not None and f"SoMPDF-Setup-{p.version}.exe" == keep
    try:
        names = os.listdir(folder)
    except OSError:
        return
    for n in names:
        old = n.startswith("SoMPDF-Setup-") and n.endswith((".exe", ".issig", ".part")) and not n.startswith(keep)
        if old or (n == FILE and not plan_kept):
            try:
                os.remove(os.path.join(folder, n))
            except OSError:
                pass


def remove_folder_if_empty(folder: str) -> None:
    try:
        os.rmdir(folder)
    except OSError:
        pass


def add_relaunch(files: "list[str]", folder: "str | None" = None) -> None:
    """Dopisuje pliki, które program ma otworzyć po aktualizacji (także z innych, równoczesnych uruchomień)."""
    if not files:
        return
    path = os.path.join(folder or update_dir(), RELAUNCH)
    all_files = _relaunch_files(path)
    all_files += [f for f in files if f not in all_files]
    _write_json(path, {"time": time.time(), "files": all_files[:500]})


def _relaunch_files(path: str) -> "list[str]":
    d = _read_json(path)
    if not isinstance(d, dict) or not isinstance(d.get("files"), list) or not isinstance(d.get("time"), (int, float)):
        return []
    if not 0 <= time.time() - d["time"] <= RELAUNCH_MAX_AGE:
        return []
    return [f for f in d["files"] if isinstance(f, str)]


def take_relaunch(folder: "str | None" = None) -> "list[str]":
    path = os.path.join(folder or update_dir(), RELAUNCH)
    if not os.path.isfile(path):
        return []
    files = _relaunch_files(path)
    try:
        os.remove(path)
    except OSError:
        pass
    remove_folder_if_empty(os.path.dirname(path))
    return [f for f in files if os.path.exists(f)]
