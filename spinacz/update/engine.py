"""Sprawdzenie nowej wersji, pobranie, weryfikacja i uruchomienie instalatora (bez Qt; wywoływane w wątku pobocznym)."""
from __future__ import annotations

import configparser
import itertools
import os
import shutil
import sys
import time
from dataclasses import dataclass, field
from typing import Callable

from .. import APP_ID, __version__
from ..i18n import LANGUAGES
from . import authenticode, issig, pending, release, trust, winapi, winhttp
from .release import Release, Version

INSTALL_MARKER = "install.ini"                    # zapisuje instalator obok programu: [install] mode=user|admin
SETUP_MUTEX = f"{APP_ID}Setup"                    # SetupMutex w installer/SoMPDF.iss
AUTO_TIMEOUT, MANUAL_TIMEOUT = 3.0, 5.0
LAUNCH_TIMEOUT = 180.0                            # okno uprawnień Windows może czekać na użytkownika

# NOTIFY: zainstalowany program uruchomiony jako administrator – tylko powiadamia (folder aktualizacji należy do
# zwykłego użytkownika, więc instalator nie może stamtąd ruszyć bez pytania o uprawnienia)
OFF, INSTALLED, PORTABLE, NOTIFY = "off", "installed", "portable", "notify"
_counter = itertools.count(1)


class UpdateError(Exception):
    """kind: net (szczegóły w cause) | bad | disk | busy | cancelled | declined | failed"""

    def __init__(self, kind: str, detail: str = "", cause: "Exception | None" = None):
        super().__init__(f"{kind}: {detail}" if detail else kind)
        self.kind = kind
        self.cause = cause


def _trusted(file: winapi.LockedFile, cfg: "Config") -> bool:
    return authenticode.file_is_trusted(file, cfg.publishers)


@dataclass(frozen=True)
class Config:
    """Wydanie używa wyłącznie wartości domyślnych (default_config); inne podają tylko testy."""
    current: Version
    exe: str
    folder: str
    repo_url: str = trust.REPO_URL
    keys: "tuple[trust.Key, ...]" = trust.KEYS
    publishers: "tuple[trust.Publisher, ...]" = trust.PUBLISHERS
    product: str = trust.PRODUCT_NAME
    mutex: str = SETUP_MUTEX
    allow_loopback: bool = False
    trusted: "Callable[[winapi.LockedFile, Config], bool]" = field(default=_trusted)


def default_config() -> Config:
    return Config(current=Version.parse(__version__), exe=os.path.abspath(sys.executable),
                  folder=pending.update_dir())


def install_mode(cfg: Config) -> "str | None":
    """„user” / „admin” – tryb instalacji zapisany przez instalator; None = wersja przenośna."""
    path = os.path.join(os.path.dirname(cfg.exe), INSTALL_MARKER)
    if not os.path.isfile(path):
        return None
    cp = configparser.ConfigParser(interpolation=None, strict=False)
    try:
        cp.read(path, encoding="utf-8-sig")
        mode = cp.get("install", "mode", fallback="")
    except (configparser.Error, OSError, UnicodeDecodeError):
        return None
    return mode if mode in ("user", "admin") else None


def installed_copy() -> bool:
    """Czy działa kopia zainstalowana (a nie przenośna) – bez sprawdzania podpisu."""
    return install_mode(default_config()) is not None


def kind(cfg: Config) -> str:
    """Czy ta kopia programu może się aktualizować: tylko podpisany .exe z kluczami w środku."""
    if not getattr(sys, "frozen", False) or not cfg.keys or not cfg.publishers:
        return OFF
    try:
        with winapi.LockedFile(cfg.exe) as f:
            if not cfg.trusted(f, cfg):
                return OFF
    except OSError:
        return OFF
    if not install_mode(cfg):
        return PORTABLE
    return NOTIFY if winapi.elevated() else INSTALLED


def in_progress(mutex: str = SETUP_MUTEX, version: str = __version__) -> bool:
    """Czy właśnie trwa instalacja aktualizacji tego programu (stara wersja nie powinna się wtedy otwierać).
    Znaki tworzy instalator uruchomiony z /UPDATE=1: ogólny i z numerem instalowanej wersji."""
    return winapi.mutex_exists(f"{mutex}Update") and not winapi.mutex_exists(f"{mutex}Update-{version}")


def check(cfg: Config, timeout: float) -> "Release | None":
    """Nowsze wydanie albo None. Zgłasza NetError / BadSignature / BadDescription."""
    end = time.monotonic() + timeout
    url = release.description_url(cfg.repo_url)
    data = winhttp.fetch(url, release.MAX_BYTES, total_timeout=timeout, allow_loopback=cfg.allow_loopback)
    sig = winhttp.fetch(url + release.SIG_EXT, release.SIG_MAX_BYTES, allow_loopback=cfg.allow_loopback,
                        total_timeout=max(0.1, end - time.monotonic()))
    issig.verify_bytes(data, release.DESCRIPTION, sig, cfg.keys)
    r = release.parse_description(data)
    if r.version <= cfg.current or r.minbuild > winapi.windows_build():
        return None
    return r


def _prepare_folder(cfg: Config) -> None:
    parent = os.path.dirname(cfg.folder)
    os.makedirs(parent, exist_ok=True)
    if winapi.is_reparse_point(parent) or winapi.is_reparse_point(cfg.folder):
        raise UpdateError("disk", "folder aktualizacji jest dowiązaniem")
    os.makedirs(cfg.folder, exist_ok=True)


def setup_path(cfg: Config, version: "Version | str") -> str:
    return os.path.join(cfg.folder, release.setup_name(version))


def download(cfg: Config, r: Release, cancel=None, progress=None) -> str:
    """Pobiera instalator i jego podpis do folderu aktualizacji (pełna weryfikacja – verify()).
    Plik tej wersji pobrany wcześniej (np. przez inne okno) nie jest pobierany drugi raz."""
    path = setup_path(cfg, r.version)
    try:
        _prepare_folder(cfg)
        pending.sweep(cfg.folder, os.path.basename(path))
        if shutil.disk_usage(cfg.folder).free < r.size * 2 + (64 << 20):
            raise UpdateError("disk", "za mało miejsca")
    except OSError as exc:
        raise UpdateError("disk", str(exc), exc) from exc
    if os.path.isfile(path):
        try:
            with verify(cfg, r.version) as f:
                if f.sha256() == r.sha256:
                    return path
        except UpdateError:
            pass
    # własna nazwa każdego pobierania: przerwane poprzednie może jeszcze chwilę trzymać swój plik
    part = f"{path}.{os.getpid()}-{next(_counter)}.part"
    url = release.file_url(cfg.repo_url, r)
    ok = False
    try:
        sig = winhttp.fetch(url + release.SIG_EXT, release.SIG_MAX_BYTES, cancel=cancel,
                            allow_loopback=cfg.allow_loopback)
        s = issig.verify_text(sig, cfg.keys)
        if (s.name, s.size, s.sha256) != (r.file, r.size, r.sha256):
            raise UpdateError("bad", "podpis pliku nie zgadza się z opisem")
        with open(part, "xb") as fh:
            winhttp.fetch(url, r.size, sink=fh.write, progress=progress, cancel=cancel,
                          allow_loopback=cfg.allow_loopback)
            fh.flush()
            os.fsync(fh.fileno())
        if os.path.getsize(part) != r.size:
            raise UpdateError("bad", "zły rozmiar")
        if cancel is not None and cancel.is_set():
            raise UpdateError("cancelled")
        os.replace(part, path)
        with open(path + release.SIG_EXT, "wb") as fh:
            fh.write(sig)
        ok = True
        return path
    except winhttp.NetError as exc:
        if exc.kind == "cancelled":
            raise UpdateError("cancelled", "", exc) from exc
        raise UpdateError("bad" if exc.kind == "size" else "net", str(exc), exc) from exc
    except issig.BadSignature as exc:
        raise UpdateError("bad", str(exc), exc) from exc
    except OSError as exc:
        raise UpdateError("disk", str(exc), exc) from exc
    finally:
        if not ok:
            try:
                os.remove(part)
            except OSError:
                pass
            pending.remove_folder_if_empty(cfg.folder)


def verify(cfg: Config, version: "Version | str") -> winapi.LockedFile:
    """Pełna weryfikacja pobranego instalatora. Zwraca plik trzymany bez możliwości podmiany (zamyka wywołujący)."""
    version = version if isinstance(version, Version) else Version.parse(version)
    if version <= cfg.current:
        raise UpdateError("bad", "to nie jest nowsza wersja")
    if winapi.is_reparse_point(cfg.folder) or winapi.is_reparse_point(os.path.dirname(cfg.folder)):
        raise UpdateError("bad", "folder aktualizacji jest dowiązaniem")
    path = setup_path(cfg, version)
    try:
        with winapi.LockedFile(path + release.SIG_EXT) as sf:
            if sf.size > release.SIG_MAX_BYTES:
                raise UpdateError("bad", "zły podpis")
            with open(sf.path, "rb") as fh:
                sig = fh.read(release.SIG_MAX_BYTES + 1)
        s = issig.verify_text(sig, cfg.keys)
        f = winapi.LockedFile(path)
    except (OSError, issig.BadSignature) as exc:
        raise UpdateError("bad", str(exc), exc) from exc
    try:
        if s.name != os.path.basename(path) or os.path.basename(f.path) != s.name or f.size != s.size or f.sha256() != s.sha256:
            raise UpdateError("bad", "plik nie zgadza się z podpisem")
        if not cfg.trusted(f, cfg):
            raise UpdateError("bad", "zły wydawca albo podpis")
        numbers, product = winapi.version_info(f.path)
        if numbers != (version.major, version.minor, version.patch, 0) or product != cfg.product:
            raise UpdateError("bad", f"zły plik: {product} {numbers}")
        return f
    except BaseException:
        f.close()
        raise


def setup_params(cfg: Config, lang: str) -> str:
    mode = "/ALLUSERS" if install_mode(cfg) == "admin" else "/CURRENTUSER"
    lang = lang if lang in LANGUAGES else "en"
    return f"/SILENT /NOCANCEL /SP- /NORESTART {mode} /LANG={lang} /UPDATE=1 /RELAUNCH=1"


def launch(cfg: Config, file: winapi.LockedFile, lang: str, *, extra: str = "", sleep=time.sleep) -> None:
    """Uruchamia zweryfikowany (trzymany) instalator i czeka, aż się rozpocznie – dopiero wtedy program może się
    zamknąć. Odmowa w oknie uprawnień: UpdateError("declined")."""
    if winapi.mutex_exists(cfg.mutex):
        raise UpdateError("busy", "instalator już działa")
    if winapi.other_windows(cfg.exe):
        raise UpdateError("busy", "inne okna programu")
    try:
        proc = winapi.start(file.path, (setup_params(cfg, lang) + " " + extra).strip())
    except OSError as exc:
        raise UpdateError("declined" if getattr(exc, "winerror", 0) == winapi.ERROR_CANCELLED else "failed",
                          str(exc), exc) from exc
    try:
        end = time.monotonic() + LAUNCH_TIMEOUT
        while time.monotonic() < end:
            if winapi.mutex_exists(cfg.mutex):
                return
            code = proc.exited()
            if code is not None:
                # zakończył się, zanim zaczął instalować: odmowa uprawnień albo błąd
                raise UpdateError("declined", f"kod {code}")
            sleep(0.1)
        raise UpdateError("failed", "instalator się nie rozpoczął")
    finally:
        proc.close()


def install_pending(cfg: Config, lang: str, files: "list[str]") -> "tuple[bool, str]":
    """Start programu z zaplanowaną aktualizacją. (True, "") = instalator działa albo aktualizację prowadzi już inne
    uruchomienie (pliki przekazane) – program ma się zamknąć; (False, notatka) = otwórz program; notatka:
    "" | "failed" | "declined"."""
    p = pending.load(cfg.folder)
    if p is None or Version.parse(p.version) <= cfg.current:       # zły plan albo już zainstalowana
        pending.clear(cfg.folder)
        return False, ""
    if kind(cfg) != INSTALLED:
        return False, ""
    # kilka plików otwartych naraz z Eksploratora to kilka uruchomień – instaluje tylko pierwsze
    lock = winapi.NamedMutex(f"{cfg.mutex}Pending")
    try:
        if not lock.mine:
            pending.add_relaunch(files, cfg.folder)
            return True, ""
        return _install_pending_locked(cfg, pending.load(cfg.folder), lang, files)
    finally:
        lock.close()


def _install_pending_locked(cfg: Config, p: "pending.Pending | None", lang: str,
                            files: "list[str]") -> "tuple[bool, str]":
    if p is None:
        return False, ""
    if p.attempts >= pending.MAX_ATTEMPTS or p.declines >= pending.MAX_DECLINES:
        pending.clear(cfg.folder)
        return False, "failed"
    try:
        file = verify(cfg, p.version)
    except UpdateError:
        pending.clear(cfg.folder)
        return False, "failed"
    try:
        p.attempts += 1
        pending.save(p, cfg.folder)
        pending.add_relaunch(files, cfg.folder)
        launch(cfg, file, lang)
        return True, ""
    except UpdateError as exc:
        if exc.kind in ("declined", "busy"):
            p.attempts -= 1
            p.declines += exc.kind == "declined"
            if p.declines >= pending.MAX_DECLINES:
                pending.clear(cfg.folder)
                return False, "declined"
            pending.save(p, cfg.folder)
            return False, ""
        return False, "failed" if p.attempts >= pending.MAX_ATTEMPTS else ""
    except OSError:
        return False, ""
    finally:
        file.close()
