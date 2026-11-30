"""Stan aktualizacji dla interfejsu (Qt). Praca odbywa się w wątkach pobocznych; moduł engine jest wczytywany
dopiero tam, żeby nie spowalniać uruchamiania programu."""
from __future__ import annotations

import datetime
import threading

from PySide6.QtCore import QObject, QTimer, Signal

# stany
STARTING = "starting"                # jeszcze nie wiadomo, czy ta kopia może się aktualizować
OFF = "off"                          # kopia niepodpisana albo uruchomiona ze źródeł
IDLE = "idle"
CHECKING = "checking"
UP_TO_DATE = "up_to_date"
OFFLINE = "offline"
CHECK_FAILED = "check_failed"
AVAILABLE = "available"
DOWNLOADING = "downloading"
VERIFYING = "verifying"
READY = "ready"                      # pobrana i sprawdzona, czeka na decyzję
SCHEDULED = "scheduled"              # zainstaluje się przy następnym uruchomieniu
DOWNLOAD_FAILED = "download_failed"
BAD_FILE = "bad_file"
NO_SPACE = "no_space"
LAUNCHING = "launching"
LAUNCH_FAILED = "launch_failed"
OTHER_WINDOWS = "other_windows"

FREQUENCIES = ("start", "day", "week", "month")
_HOURS = {"start": 0, "day": 23, "week": 7 * 24, "month": 30 * 24}

KEY_AUTO, KEY_FREQUENCY, KEY_LAST = "update/auto", "update/frequency", "update/lastCheck"
_BUSY = (CHECKING, DOWNLOADING, VERIFYING, LAUNCHING)
# w tych stanach znana jest nowsza wersja
_WITH_RELEASE = (AVAILABLE, DOWNLOADING, VERIFYING, READY, SCHEDULED, DOWNLOAD_FAILED, BAD_FILE, NO_SPACE, LAUNCHING,
                 LAUNCH_FAILED, OTHER_WINDOWS)


def utc_now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


def is_due(frequency: str, last: "datetime.datetime | None", now: datetime.datetime) -> bool:
    """Czy pora na sprawdzenie automatyczne; data z przyszłości (zmieniony zegar) – tak."""
    hours = _HOURS.get(frequency, 0)
    if not hours or last is None or last > now:
        return True
    return now - last >= datetime.timedelta(hours=hours)


class UpdateController(QObject):
    changed = Signal()                       # zmienił się stan albo postęp
    readyToInstall = Signal()                # „zainstaluj teraz”: plik sprawdzony – okno pyta o niezapisane zmiany
    closeProgram = Signal()                  # instalator działa – zamknąć program
    _result = Signal(int, str, object)

    def __init__(self, settings, parent=None, cfg=None):
        super().__init__(parent)
        self.settings = settings
        self.state = STARTING
        self.kind = OFF                      # engine: off | installed | portable | notify
        self.release = None
        self.progress = (0, 0)
        self.manual = False                  # wynik sprawdzenia „Sprawdź teraz” (pokazać także błędy)
        self.dismissed = False               # pasek zamknięty krzyżykiem – do następnego uruchomienia
        self._want = ""                      # co po pobraniu: "now" | "next"
        self._cfg = cfg
        self._gen = 0
        self._cancel = threading.Event()
        self._file = None                    # zweryfikowany plik (LockedFile)
        self._auto_done = False
        self._closed = False
        self._result.connect(self._on_result)

    # ------------------------------------------------------------ ustawienia
    @property
    def auto(self) -> bool:
        return self.settings.value(KEY_AUTO, True, type=bool)

    @auto.setter
    def auto(self, on: bool) -> None:
        self.settings.setValue(KEY_AUTO, bool(on))

    @property
    def frequency(self) -> str:
        v = str(self.settings.value(KEY_FREQUENCY, "start") or "")
        return v if v in FREQUENCIES else "start"

    @frequency.setter
    def frequency(self, v: str) -> None:
        self.settings.setValue(KEY_FREQUENCY, v if v in FREQUENCIES else "start")

    @property
    def last_check(self) -> "datetime.datetime | None":
        try:
            d = datetime.datetime.fromisoformat(str(self.settings.value(KEY_LAST, "") or ""))
            return d if d.tzinfo else d.replace(tzinfo=datetime.timezone.utc)
        except ValueError:
            return None

    # ------------------------------------------------------------ start
    def start(self) -> None:
        """Po pokazaniu okna: rozpoznaje kopię programu i – jeśli pora – sprawdza nową wersję w tle."""
        if self.state != STARTING:
            return
        due = self.auto and is_due(self.frequency, self.last_check, utc_now())
        gen = self._next()

        def work():
            from . import engine, pending, winapi
            cfg = self._cfg or engine.default_config()
            kind = engine.kind(cfg)
            self._cfg = cfg
            scheduled = None
            if kind == engine.INSTALLED:
                p = pending.load(cfg.folder)
                if p is not None and engine.Version.parse(p.version) > cfg.current:
                    scheduled = p.version
                elif not winapi.other_windows(cfg.exe):
                    pending.clear(cfg.folder)              # pozostałości po zakończonej aktualizacji
            self._emit(gen, "kind", (kind, scheduled))
            if kind == engine.OFF or not due or scheduled or self._auto_done:
                return
            self._auto_done = True
            if winapi.online() is False:
                self._emit(gen, "auto_offline", None)
                return
            self._check(gen, engine.AUTO_TIMEOUT)

        self._thread(work, "update-start")

    def check_now(self) -> None:
        """„Sprawdź teraz” – próbuje także wtedy, gdy Windows zgłasza brak sieci."""
        if self.state in (STARTING, OFF) or self.state in _BUSY or self.state == SCHEDULED:
            return
        from . import engine
        self.manual = True
        self._auto_done = True
        gen = self._next()
        self._set(CHECKING)
        # odpowiedź systemu może się spóźnić (DNS) – po tym czasie przestajemy na nią czekać
        QTimer.singleShot(int(engine.MANUAL_TIMEOUT * 1000) + 600, lambda: self._check_timeout(gen))
        self._thread(lambda: self._check(gen, engine.MANUAL_TIMEOUT), "update-check")

    def _check(self, gen: int, timeout: float) -> None:
        from . import engine, winhttp
        try:
            self._emit(gen, "checked", engine.check(self._cfg, timeout))
        except winhttp.NetError as exc:
            # 404: serwer odpowiedział, wydania jeszcze nie ma; inne odpowiedzi (np. pośrednika) – jak brak sprawdzenia
            self._emit(gen, "check_failed", "none" if str(exc) == "http 404" else exc.kind)
        except Exception:                                  # zły podpis albo opis
            self._emit(gen, "check_failed", "bad")

    def _check_timeout(self, gen: int) -> None:
        if gen == self._gen and self.state == CHECKING:
            self._next()
            self._set(CHECK_FAILED)

    # ------------------------------------------------------------ decyzje użytkownika
    @property
    def version(self) -> str:
        return str(self.release.version) if self.release is not None else self._scheduled_version

    _scheduled_version = ""

    @property
    def has_release(self) -> bool:
        return self.state in _WITH_RELEASE

    @property
    def can_install(self) -> bool:
        return self.kind == "installed"

    def install_now(self) -> None:
        if not self.can_install:
            return
        if self.state in (READY, SCHEDULED, LAUNCH_FAILED, OTHER_WINDOWS):
            self._want = "now"
            self._verify()
        elif self.state in (AVAILABLE, DOWNLOAD_FAILED, BAD_FILE, NO_SPACE):
            self._want = "now"
            self._download()

    def install_next(self) -> None:
        if not self.can_install:
            return
        self._want = "next"
        if self.state in (READY, LAUNCH_FAILED, OTHER_WINDOWS):
            self._schedule()
        elif self.state in (AVAILABLE, DOWNLOAD_FAILED, BAD_FILE, NO_SPACE):
            self._download()

    def retry(self) -> None:
        if self._want == "next":
            self.install_next()
        else:
            self.install_now()

    def cancel(self) -> None:
        """Przerywa pobieranie."""
        if self.state == DOWNLOADING:
            self._next()
            self._set(AVAILABLE)

    def undo_schedule(self) -> None:
        if self.state != SCHEDULED:
            return
        from . import pending
        pending.clear(self._cfg.folder, files=self.release is None)
        if self.release is not None:
            self._set(READY)
        else:
            # plan z poprzedniego uruchomienia – opis wydania pobierze następne sprawdzenie
            self._scheduled_version = ""
            self._set(IDLE)
            self.check_now()

    def dismiss(self) -> None:
        self.dismissed = True
        self.changed.emit()

    def keep_ready(self) -> None:
        """Użytkownik wycofał się z instalowania teraz (np. ma niezapisany dokument)."""
        self._release_file()
        self._set(SCHEDULED if self._planned() else READY)

    def _planned(self) -> bool:
        """Czy jest plan na następne uruchomienie (wtedy obowiązuje dalej, z przyciskiem „Cofnij”)."""
        from . import pending
        return self._cfg is not None and pending.exists(self._cfg.folder)

    # ------------------------------------------------------------ praca w tle
    def _download(self) -> None:
        if self.release is None:
            # plan z poprzedniego uruchomienia, którego plik zniknął – potrzebny jest nowy opis wydania
            self._scheduled_version = ""
            self._set(IDLE)
            self.check_now()
            return
        gen = self._next()
        cancel = self._cancel
        r, cfg = self.release, self._cfg
        self.progress = (0, r.size)
        self.dismissed = False
        self._set(DOWNLOADING)

        def work():
            from . import engine
            last = [0]

            def progress(done: int) -> None:
                if done - last[0] >= 256 << 10 or done == r.size:
                    last[0] = done
                    self._emit(gen, "progress", done)

            try:
                engine.download(cfg, r, cancel=cancel, progress=progress)
                self._emit(gen, "verifying", None)
                file = engine.verify(cfg, r.version)
                if self._want == "now":
                    self._emit(gen, "locked", file)        # zostaje trzymany do uruchomienia
                else:
                    file.close()
                    self._emit(gen, "verified", None)
            except engine.UpdateError as exc:
                if exc.kind == "bad":
                    from . import pending
                    pending.clear(cfg.folder)
                self._emit(gen, "download_failed", exc.kind)
            except Exception:
                self._emit(gen, "download_failed", "net")

        self._thread(work, "update-download")

    def _verify(self) -> None:
        """Ponowna weryfikacja tuż przed uruchomieniem; plik zostaje trzymany (nie da się go podmienić)."""
        gen = self._next()
        cfg, version = self._cfg, self.version
        self._release_file()
        self._set(VERIFYING)

        def work():
            from . import engine, pending
            try:
                self._emit(gen, "locked", engine.verify(cfg, version))
            except engine.UpdateError:
                pending.clear(cfg.folder)
                self._emit(gen, "download_failed", "bad")
            except Exception:
                self._emit(gen, "download_failed", "bad")

        self._thread(work, "update-verify")

    def _schedule(self) -> None:
        from . import pending
        try:
            pending.save(pending.Pending(self.version), self._cfg.folder)
        except OSError:
            self._set(NO_SPACE)
            return
        self._set(SCHEDULED)

    def launch(self, lang: str, files: "list[str]") -> None:
        """Uruchamia trzymany instalator (po zgodzie okna). Po jego starcie – closeProgram."""
        if self._file is None:
            return
        gen = self._next()
        cfg, file = self._cfg, self._file
        self._set(LAUNCHING)

        def work():
            from . import engine, pending
            try:
                pending.add_relaunch(files, cfg.folder)
                # plan na następne uruchomienie zostaje do czasu, aż nowa wersja wystartuje
                engine.launch(cfg, file, lang)
                self._emit(gen, "launched", None)
            except engine.UpdateError as exc:
                pending.take_relaunch(cfg.folder)
                self._emit(gen, "launch_failed", exc.kind)
            except Exception:
                self._emit(gen, "launch_failed", "failed")

        self._thread(work, "update-launch")

    # ------------------------------------------------------------ wyniki (wątek okna)
    def _on_result(self, gen: int, what: str, data) -> None:
        if gen != self._gen or self._closed:
            if what == "locked" and data is not None:
                data.close()
            return
        if what == "kind":
            self.kind, scheduled = data
            if self.kind == "off":
                self._set(OFF)
            elif scheduled:
                self._scheduled_version = scheduled
                self.dismissed = True                      # pasek pokazuje się tylko przy decyzji; stan – w ustawieniach
                self._set(SCHEDULED)
            elif self.state == STARTING:
                self._set(IDLE)
        elif what == "checked":
            self._remember_check()
            self.release = data
            if data is not None:
                self.dismissed = False
            self._set(AVAILABLE if data is not None else UP_TO_DATE)
        elif what == "check_failed":
            if data == "none":
                self._remember_check()
            self._set(OFFLINE if data == "offline" else CHECK_FAILED)
        elif what == "auto_offline":
            self._set(OFFLINE)
        elif what == "progress":
            self.progress = (data, self.progress[1])
            self.changed.emit()
        elif what == "verifying":
            self._set(VERIFYING)
        elif what == "verified":
            self._schedule()
        elif what == "locked":
            self._file = data
            self.readyToInstall.emit()
        elif what == "download_failed":
            self._set({"bad": BAD_FILE, "disk": NO_SPACE, "cancelled": AVAILABLE}.get(data, DOWNLOAD_FAILED))
        elif what == "launched":
            self.closeProgram.emit()
        elif what == "launch_failed":
            self._release_file()
            self._set(OTHER_WINDOWS if data == "busy" else SCHEDULED if data == "declined" and self._planned()
                      else LAUNCH_FAILED)

    def _remember_check(self) -> None:
        self.settings.setValue(KEY_LAST, utc_now().isoformat(timespec="seconds"))

    # ------------------------------------------------------------ pomocnicze
    def _set(self, state: str) -> None:
        self.state = state
        self.changed.emit()

    def _next(self) -> int:
        """Nowe zadanie: wyniki poprzedniego są pomijane, a jego pobieranie przerywane."""
        self._cancel.set()
        self._cancel = threading.Event()
        self._gen += 1
        return self._gen

    def _emit(self, gen: int, what: str, data) -> None:
        try:
            self._result.emit(gen, what, data)
        except RuntimeError:                               # okno już zamknięte
            if what == "locked" and data is not None:
                data.close()

    def _release_file(self) -> None:
        f, self._file = self._file, None
        if f is not None:
            f.close()

    @staticmethod
    def _thread(fn, name: str) -> None:
        threading.Thread(target=fn, name=name, daemon=True).start()

    def shutdown(self) -> None:
        """Zamykanie okna: przerwij pobieranie (niedokończony plik znika)."""
        self._closed = True
        self._next()
        self._release_file()
