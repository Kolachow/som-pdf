"""Aktualizacje w oknie programu: kiedy sprawdzać, decyzje użytkownika, pasek i okno ustawień."""
import datetime
import os
import sys
import time

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts"))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PySide6.QtCore import QSettings  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from spinacz import CONTACT_EMAIL, i18n, theme, update_ui  # noqa: E402
from spinacz.update import controller as uc  # noqa: E402
from spinacz.update import engine, pending, winapi  # noqa: E402
from spinacz.update.release import Version  # noqa: E402
from update_helpers import Server, Signer, fake_setup, slow  # noqa: E402

UTC = datetime.timezone.utc


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture(scope="module")
def signer():
    return Signer()


@pytest.fixture
def server():
    s = Server()
    yield s
    s.close()


@pytest.fixture
def cfg(tmp_path, server, signer, monkeypatch):
    folder = tmp_path / "app"
    folder.mkdir()
    (folder / "SoMPDF.exe").write_bytes(b"MZ")
    (folder / "install.ini").write_text("[install]\nmode=user\n", encoding="utf-8")
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(winapi, "version_info", lambda path: (
        (*map(int, os.path.basename(path)[len("SoMPDF-Setup-"):-4].split(".")), 0), "SoM PDF"))
    monkeypatch.setattr(winapi, "other_windows", lambda exe: 0)
    monkeypatch.setattr(winapi, "online", lambda: True)
    monkeypatch.setattr(winapi, "elevated", lambda: False)
    return engine.Config(current=Version(1, 2, 0), exe=str(folder / "SoMPDF.exe"),
                         folder=str(tmp_path / "SoMPDF" / "Update"), repo_url=server.url, keys=(signer.key,),
                         allow_loopback=True, trusted=lambda f, c: True)


@pytest.fixture
def settings(tmp_path):
    return QSettings(str(tmp_path / "ustawienia.ini"), QSettings.IniFormat)


@pytest.fixture
def make(app, cfg, settings):
    made = []

    def build(**kw):
        c = uc.UpdateController(settings, cfg=kw.get("cfg", cfg))
        made.append(c)
        return c

    yield build
    for c in made:
        c.shutdown()
    app.processEvents()


def wait(app, cond, seconds=8.0):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        app.processEvents()
        if cond():
            return True
        time.sleep(0.01)
    return False


def settle(app, seconds=0.5):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        app.processEvents()
        time.sleep(0.01)


# ---------------------------------------------------------------- kiedy sprawdzać
@pytest.mark.parametrize("freq, hours, due", [
    ("start", 0, True), ("day", 22, False), ("day", 24, True), ("week", 100, False), ("week", 169, True),
    ("month", 24 * 29, False), ("month", 24 * 31, True), ("zła", 1, True), ("month", -5, True)])
def test_frequency(freq, hours, due):
    now = datetime.datetime(2026, 12, 1, 12, tzinfo=UTC)
    assert uc.is_due(freq, now - datetime.timedelta(hours=hours), now) is due
    assert uc.is_due(freq, None, now)


def test_defaults_and_bad_settings(make, settings):
    c = make()
    assert c.auto and c.frequency == "start" and c.last_check is None
    settings.setValue(uc.KEY_FREQUENCY, "co minutę")
    settings.setValue(uc.KEY_LAST, "wczoraj")
    assert c.frequency == "start" and c.last_check is None
    c.frequency = "week"
    c.auto = False
    assert c.frequency == "week" and not c.auto


def test_checks_right_after_start(app, make, server, signer):
    server.publish(signer, "1.3.0", fake_setup())
    c = make()
    c.start()
    assert wait(app, lambda: c.state == uc.AVAILABLE)
    assert c.version == "1.3.0" and c.can_install and c.last_check is not None
    assert len(server.hits) == 2
    c.start()                                          # drugie wywołanie nic nie robi
    settle(app, 0.2)
    assert len(server.hits) == 2


@pytest.mark.parametrize("why", ["auto-off", "not-due", "offline", "unsigned", "source"])
def test_no_connection_when_not_needed(app, make, cfg, server, signer, settings, monkeypatch, why):
    import dataclasses
    server.publish(signer, "1.3.0", fake_setup())
    c = make(cfg=dataclasses.replace(cfg, trusted=lambda f, x: False)) if why == "unsigned" else make()
    if why == "auto-off":
        c.auto = False
    elif why == "not-due":
        c.frequency = "week"
        settings.setValue(uc.KEY_LAST, (uc.utc_now() - datetime.timedelta(days=2)).isoformat())
    elif why == "offline":
        monkeypatch.setattr(winapi, "online", lambda: False)
    elif why == "source":
        monkeypatch.delattr(sys, "frozen")
    c.start()
    assert wait(app, lambda: c.state not in (uc.STARTING, uc.IDLE) or why in ("auto-off", "not-due")
                and c.state == uc.IDLE)
    settle(app, 0.3)
    assert server.hits == []
    assert c.state == {"offline": uc.OFFLINE, "unsigned": uc.OFF, "source": uc.OFF}.get(why, uc.IDLE)
    assert not c.has_release
    # „Sprawdź teraz” działa zawsze, gdy kopia może się aktualizować
    c.check_now()
    if why in ("unsigned", "source"):
        assert c.state == uc.OFF
    else:
        assert wait(app, lambda: c.state == uc.AVAILABLE)


def test_silent_when_check_fails(app, make, server):
    c = make()
    c.start()
    assert wait(app, lambda: c.state == uc.CHECK_FAILED)
    bar = update_ui.UpdateBar(c, theme.LIGHT)
    assert bar.isHidden()


def test_up_to_date(app, make, server, signer):
    server.publish(signer, "1.2.0", fake_setup())
    c = make()
    c.start()
    assert wait(app, lambda: c.state == uc.UP_TO_DATE)
    assert not c.has_release


def test_manual_check_gives_up(app, make, server, monkeypatch):
    monkeypatch.setattr(engine, "MANUAL_TIMEOUT", 0.2)
    server.files["/releases/latest/download/latest.txt"] = lambda h: time.sleep(9)
    c = make()
    c.auto = False
    c.start()
    assert wait(app, lambda: c.state == uc.IDLE)
    c.check_now()
    assert c.state == uc.CHECKING
    assert wait(app, lambda: c.state == uc.CHECK_FAILED, 2)
    settle(app, 0.2)


# ---------------------------------------------------------------- decyzje
@pytest.fixture
def available(app, make, server, signer):
    data = fake_setup()
    server.publish(signer, "1.3.0", data)
    c = make()
    c.start()
    assert wait(app, lambda: c.state == uc.AVAILABLE)
    c.data = data
    c.asked, c.closed = [], []
    c.readyToInstall.connect(lambda: c.asked.append(c.state))
    c.closeProgram.connect(lambda: c.closed.append(1))
    return c


def test_install_now(app, available, cfg, monkeypatch, tmp_path):
    c = available
    launched = []
    monkeypatch.setattr(engine, "launch", lambda cfg, f, lang, **k: launched.append((f.path, f.sha256() != "", lang)))
    c.install_now()
    assert c.state == uc.DOWNLOADING
    assert wait(app, lambda: c.asked)
    with pytest.raises(OSError):                       # od sprawdzenia do uruchomienia plik jest trzymany
        open(engine.setup_path(cfg, "1.3.0"), "ab")
    doc = tmp_path / "a.pdf"
    doc.write_text("x")
    c.launch("pl", [str(doc)])
    assert wait(app, lambda: c.closed)
    assert launched == [(engine.setup_path(cfg, "1.3.0"), True, "pl")]
    assert pending.take_relaunch(cfg.folder) == [str(doc)] and not pending.exists(cfg.folder)


def test_install_at_next_start_and_undo(app, available, cfg, make):
    c = available
    c.install_next()
    assert wait(app, lambda: c.state == uc.SCHEDULED)
    assert pending.load(cfg.folder).version == "1.3.0" and not c.asked
    # następne uruchomienie bez instalacji (np. odmowa uprawnień): stan w ustawieniach, bez paska
    d = make()
    d.start()
    assert wait(app, lambda: d.state == uc.SCHEDULED)
    assert d.version == "1.3.0" and d.dismissed
    c.undo_schedule()
    assert c.state == uc.READY and not pending.exists(cfg.folder)
    assert os.path.isfile(engine.setup_path(cfg, "1.3.0"))


def test_undo_plan_from_previous_run(app, available, cfg, make):
    available.install_next()
    assert wait(app, lambda: available.state == uc.SCHEDULED)
    d = make()
    d.start()
    assert wait(app, lambda: d.state == uc.SCHEDULED)
    d.undo_schedule()
    assert not pending.exists(cfg.folder)
    assert wait(app, lambda: d.state == uc.AVAILABLE)


def test_cancel_download(app, available, server, cfg):
    c = available
    server.files["/releases/download/v1.3.0/SoMPDF-Setup-1.3.0.exe"] = slow(c.data, delay=0.2, chunk=32768)
    c.install_now()
    settle(app, 0.5)
    assert c.state == uc.DOWNLOADING
    c.cancel()
    assert c.state == uc.AVAILABLE
    settle(app, 0.8)
    assert c.state == uc.AVAILABLE and not c.asked and not os.path.isdir(cfg.folder)


def test_damaged_file_and_retry(app, available, server, cfg):
    c = available
    url = "/releases/download/v1.3.0/SoMPDF-Setup-1.3.0.exe"
    server.files[url] = c.data[:-1] + bytes([c.data[-1] ^ 1])
    c.install_now()
    assert wait(app, lambda: c.state == uc.BAD_FILE)
    assert not c.asked and not os.path.isdir(cfg.folder)
    server.files[url] = c.data
    c.retry()
    assert wait(app, lambda: c.asked)


def test_lost_connection_during_download(app, available, server):
    c = available
    c.install_next()
    server.files.clear()
    assert wait(app, lambda: c.state in (uc.DOWNLOAD_FAILED, uc.SCHEDULED))
    if c.state == uc.DOWNLOAD_FAILED:
        assert c.has_release


@pytest.mark.parametrize("kind, state", [("declined", uc.LAUNCH_FAILED), ("failed", uc.LAUNCH_FAILED),
                                         ("busy", uc.OTHER_WINDOWS)])
def test_installer_not_started(app, available, cfg, monkeypatch, kind, state):
    c = available

    def launch(*a, **k):
        raise engine.UpdateError(kind)

    monkeypatch.setattr(engine, "launch", launch)
    c.install_now()
    assert wait(app, lambda: c.asked)
    c.launch("pl", [])
    assert wait(app, lambda: c.state == state)
    assert not c.closed and c._file is None
    open(engine.setup_path(cfg, "1.3.0"), "ab").close()      # plik już nie jest trzymany
    c.retry()                                                # ponowna weryfikacja, bez pobierania
    assert wait(app, lambda: len(c.asked) == 2)


def test_user_keeps_working_after_question(app, available, cfg):
    """Pytanie o niezapisane zmiany → „Anuluj”: pobrana wersja zostaje gotowa."""
    c = available
    c.install_now()
    assert wait(app, lambda: c.asked)
    c.keep_ready()
    assert c.state == uc.READY and c._file is None
    c.install_next()
    assert c.state == uc.SCHEDULED and pending.exists(cfg.folder)


def test_plan_survives_second_thoughts(app, available, cfg, monkeypatch):
    """Plan na następne uruchomienie → „Zainstaluj teraz” → wycofanie się: plan nadal widać i można go cofnąć."""
    c = available
    c.install_next()
    assert wait(app, lambda: c.state == uc.SCHEDULED)
    c.install_now()
    assert wait(app, lambda: c.asked)
    c.keep_ready()
    assert c.state == uc.SCHEDULED
    monkeypatch.setattr(engine, "launch", lambda *a, **k: (_ for _ in ()).throw(engine.UpdateError("declined")))
    c.install_now()
    assert wait(app, lambda: len(c.asked) == 2)
    c.launch("pl", [])
    assert wait(app, lambda: c.state == uc.SCHEDULED)
    c.undo_schedule()
    assert c.state == uc.READY and not pending.exists(cfg.folder)


def test_planned_file_lost(app, available, cfg, make):
    """Plan z poprzedniego uruchomienia, ale pliku już nie ma: nowe sprawdzenie zamiast błędu."""
    available.install_next()
    assert wait(app, lambda: available.state == uc.SCHEDULED)
    d = make()
    d.start()
    assert wait(app, lambda: d.state == uc.SCHEDULED)
    os.remove(engine.setup_path(cfg, "1.3.0"))
    d.install_now()
    assert wait(app, lambda: d.state == uc.BAD_FILE)
    d.retry()
    assert wait(app, lambda: d.state == uc.AVAILABLE)


@pytest.mark.parametrize("code, remembered", [(404, True), (403, False), (500, False), (407, False)])
def test_only_missing_release_counts_as_check(app, make, server, code, remembered):
    server.files["/releases/latest/download/latest.txt"] = lambda h: h.send_error(code)
    c = make()
    c.start()
    assert wait(app, lambda: c.state == uc.CHECK_FAILED)
    assert (c.last_check is not None) is remembered


def test_window_is_blocked_until_installer_starts(app, available):
    c = available
    dlg = update_ui.LaunchDialog(c, theme.LIGHT)
    c._set(uc.LAUNCHING)
    dlg.open()
    assert dlg.isModal()
    dlg.reject()
    dlg.close()
    assert dlg.isVisible()
    c._set(uc.LAUNCH_FAILED)
    assert not dlg.isVisible()


def test_portable_only_notifies(app, make, cfg, server, signer):
    os.remove(os.path.join(os.path.dirname(cfg.exe), "install.ini"))
    server.publish(signer, "1.3.0", fake_setup())
    c = make()
    c.start()
    assert wait(app, lambda: c.state == uc.AVAILABLE)
    c.install_now()
    c.install_next()
    assert c.state == uc.AVAILABLE and not os.path.exists(cfg.folder)
    bar = update_ui.UpdateBar(c, theme.LIGHT)
    assert not bar.actions_.get.isHidden()
    assert bar.actions_.now.isHidden() and bar.actions_.next.isHidden()


def test_closing_during_download(app, available, server, cfg):
    c = available
    server.files["/releases/download/v1.3.0/SoMPDF-Setup-1.3.0.exe"] = slow(c.data, delay=0.1, chunk=32768)
    c.install_next()
    settle(app, 0.3)
    c.shutdown()
    assert wait(app, lambda: not os.path.isdir(cfg.folder), 3)
    assert c.state == uc.DOWNLOADING                         # po zamknięciu nic już się nie zmienia


# ---------------------------------------------------------------- pasek i ustawienia
def _visible(actions) -> "list[str]":
    return [b.property("msgid") for b in actions.all if not b.isHidden()]


def test_bar_follows_state(app, available):
    c = available
    bar = update_ui.UpdateBar(c, theme.LIGHT)
    assert not bar.isHidden() and bar.text.text() == "Nowa wersja 1.3.0"
    assert _visible(bar.actions_) == ["Przy następnym uruchomieniu", "Zainstaluj teraz"]
    expected = {uc.DOWNLOADING: ["Anuluj"], uc.VERIFYING: [], uc.SCHEDULED: ["Cofnij", "Zainstaluj teraz"],
                uc.DOWNLOAD_FAILED: ["Spróbuj ponownie"], uc.LAUNCHING: [], uc.OTHER_WINDOWS: ["Spróbuj ponownie"]}
    for st, buttons in expected.items():
        c._set(st)
        assert _visible(bar.actions_) == buttons, st
        assert bar.text.text()
    c._set(uc.AVAILABLE)
    bar.close_btn.click()
    assert bar.isHidden()                                    # do następnego uruchomienia
    c._set(uc.UP_TO_DATE)
    assert bar.isHidden()


def test_settings_dialog(app, available, settings):
    c = available
    d = update_ui.SettingsDialog(c, theme.LIGHT)
    assert d.auto.isChecked() and d.freq.isEnabled()
    d.auto.setChecked(False)
    assert not c.auto and not d.freq.isEnabled() and settings.value(uc.KEY_AUTO, type=bool) is False
    d.auto.setChecked(True)
    i = d.freq.findData("month")
    d.freq.setCurrentIndex(i)
    d.freq.activated.emit(i)
    assert c.frequency == "month"
    assert d.portable.isHidden()
    c._set(uc.OFF)
    assert not d.auto.isEnabled() and not d.check.isEnabled()
    assert d.status.text() == "Aktualizacje działają w podpisanej wersji programu"
    d.close()


def test_author_contact(app, available, monkeypatch):
    """Adres autora otwiera tylko listę: programy pocztowe i kopiowanie adresu."""
    written, copied, opened = [], [], []
    monkeypatch.setattr(update_ui, "open_url", opened.append)
    monkeypatch.setattr(update_ui.mailto, "programs", lambda: [update_ui.mailto.Program("A & B", "a", ""), update_ui.mailto.Program("C", "c", "")])
    monkeypatch.setattr(update_ui.mailto, "compose", lambda p, to: written.append((p.key, to)) or p.key == "c")
    warned = []
    monkeypatch.setattr(update_ui.QMessageBox, "warning", lambda parent, title, text: warned.append(text))

    class Clipboard:
        setText = copied.append
    monkeypatch.setattr(update_ui.QGuiApplication, "clipboard", lambda: Clipboard)
    d = update_ui.SettingsDialog(available, theme.LIGHT)
    assert d.contact.text() == CONTACT_EMAIL == "m.kolasinski@avioair.pl" and not d.contact.toolTip()
    shown = []
    monkeypatch.setattr(d, "_popup", lambda m, at: shown.append([a.text() for a in m.actions() if not a.isSeparator()]))
    d.contact.click()
    assert shown == [["A && B", "C", "Kopiuj adres e-mail"]] and not written and not opened and not copied
    m = d.contact_menu()
    acts = [a for a in m.actions() if not a.isSeparator()]
    acts[0].trigger()
    wait(app, lambda: warned)
    assert written == [("a", CONTACT_EMAIL)] and warned == ["Nie udało się otworzyć programu „A & B”."]
    acts[1].trigger()
    wait(app, lambda: len(written) == 2)
    for _ in range(5):
        app.processEvents()
    assert len(warned) == 1
    acts[2].trigger()
    assert copied == [CONTACT_EMAIL] and d.copied.text() == "Adres skopiowany"
    monkeypatch.setattr(update_ui.mailto, "programs", lambda: [])
    none = [a for a in d.contact_menu().actions() if not a.isSeparator()]
    assert [(a.text(), a.isEnabled()) for a in none] == [("Nie znaleziono programu pocztowego", False), ("Kopiuj adres e-mail", True)]
    d.close()


@pytest.mark.parametrize("code", list(i18n.LANGUAGES))
def test_every_state_has_text_in_every_language(app, available, code):
    c = available
    try:
        i18n.set_language(code)
        for st in (*update_ui.TEXTS, uc.CHECKING, uc.UP_TO_DATE, uc.OFFLINE, uc.CHECK_FAILED, uc.OFF):
            c._set(st)
            text = update_ui.state_text(c)
            assert text and "{" not in text
    finally:
        i18n.set_language("pl")
