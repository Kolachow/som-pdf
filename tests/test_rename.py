"""Zmiana nazwy programu (Spinacz PDF → SoM PDF): przeniesienie ustawień i nazwy w plikach."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from spinacz import APP_ID, APP_NAME, LEGACY_APP_ID, LEGACY_ORG_NAME  # noqa: E402


@pytest.fixture()
def ini_settings(tmp_path, tmp_path_factory):
    from PySide6.QtCore import QSettings
    from PySide6.QtWidgets import QApplication
    # pełna QApplication (nie QCoreApplication) – kolejne testy z widżetami dostają ją z QApplication.instance()
    QApplication.instance() or QApplication([])
    old_fmt = QSettings.defaultFormat()
    QSettings.setDefaultFormat(QSettings.IniFormat)
    QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, str(tmp_path))
    # zakres systemu (w Windows: HKLM z instalacji „dla wszystkich”) – pusty katalog dla każdego testu
    QSettings.setPath(QSettings.IniFormat, QSettings.SystemScope, str(tmp_path / "system"))
    yield tmp_path
    QSettings.setDefaultFormat(old_fmt)
    # ścieżki są globalne, a Qt nie pozwala odczytać poprzednich – po teście wskazują nowe, puste katalogi,
    # żeby ustawienia z tego testu (np. język „dla wszystkich”) nie przeciekły do kolejnych
    empty = tmp_path_factory.mktemp("empty_settings")
    QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, str(empty))
    QSettings.setPath(QSettings.IniFormat, QSettings.SystemScope, str(empty / "system"))


def _legacy():
    from PySide6.QtCore import QSettings
    return QSettings(QSettings.IniFormat, QSettings.UserScope, LEGACY_ORG_NAME, LEGACY_APP_ID)


def test_names():
    assert APP_NAME == "SoM PDF"
    assert APP_ID == "SoMPDF"


def test_migrates_legacy_settings_once(ini_settings):
    from PySide6.QtCore import QByteArray
    from spinacz import qtlang
    old = _legacy()
    old.setValue("theme", "dark")
    old.setValue("geometry", QByteArray(b"\x01\x02\x03"))
    old.setValue("split/mode", "every")
    old.sync()

    assert qtlang.migrate_legacy_settings() is True
    new = qtlang.app_settings()
    assert new.value("theme") == "dark"
    assert bytes(new.value("geometry")) == b"\x01\x02\x03"
    assert new.value("split/mode") == "every"
    # stare ustawienia zostają, a drugie wywołanie niczego nie nadpisuje
    assert _legacy().value("theme") == "dark"
    new.setValue("theme", "light")
    assert qtlang.migrate_legacy_settings() is False
    assert qtlang.app_settings().value("theme") == "light"


def test_no_legacy_settings(ini_settings):
    from spinacz import qtlang
    assert qtlang.migrate_legacy_settings() is False
    assert qtlang.app_settings().allKeys() == []


def test_pdf_metadata_uses_new_name(tmp_path):
    import pymupdf as fitz
    from spinacz import pdfcore
    from spinacz.pdfcore import PageItem
    d = fitz.open()
    d.new_page()
    p = str(tmp_path / "a.pdf")
    d.save(p)
    d.close()
    src = pdfcore.open_source(p, 0)
    out = str(tmp_path / "out.pdf")
    pdfcore.write_pdf([PageItem.make(src.sid, 0, 90)], {src.sid: src}, out)
    meta = fitz.open(out).metadata
    assert meta["creator"] == APP_NAME
    assert APP_NAME in meta["producer"]
    assert not [n for n in os.listdir(tmp_path) if n.startswith("~")]


def test_migrates_when_only_installer_language_is_set(ini_settings):
    """Instalator zapisuje język przed pierwszym uruchomieniem – migracja ma się mimo to odbyć,
    a język wybrany w instalatorze zostaje."""
    from spinacz import qtlang
    old = _legacy()
    old.setValue("theme", "dark")
    old.setValue("language", "pl")
    old.sync()
    new = qtlang.app_settings()
    new.setValue("language", "de")
    new.sync()
    assert qtlang.migrate_legacy_settings() is True
    new = qtlang.app_settings()
    assert new.value("theme") == "dark"
    assert new.value("language") == "de"
    assert qtlang.migrate_legacy_settings() is False


def test_language_from_all_users_install_is_fallback(ini_settings):
    """Instalacja „dla wszystkich” zapisuje język kreatora w HKLM – program czyta go jako ustawienie zapasowe
    (QSettings: zakres użytkownika → zakres systemu), a wybór w programie (HKCU) ma pierwszeństwo."""
    from PySide6.QtCore import QSettings
    from spinacz import APP_ID, ORG_NAME, i18n, qtlang
    machine = QSettings(QSettings.IniFormat, QSettings.SystemScope, ORG_NAME, APP_ID)
    machine.setValue("language", "it")
    machine.sync()
    try:
        assert qtlang.initial_language() == "it"
        qtlang.save_language("uk")
        assert qtlang.initial_language() == "uk"
        assert QSettings(QSettings.IniFormat, QSettings.SystemScope, ORG_NAME, APP_ID).value("language") == "it"
    finally:
        i18n.set_language("pl")


def test_migration_ignores_language_from_all_users_install(ini_settings):
    from PySide6.QtCore import QSettings
    from spinacz import APP_ID, ORG_NAME, qtlang
    machine = QSettings(QSettings.IniFormat, QSettings.SystemScope, ORG_NAME, APP_ID)
    machine.setValue("language", "es")
    machine.sync()
    old = _legacy()
    old.setValue("theme", "dark")
    old.sync()
    assert qtlang.migrate_legacy_settings() is True
    assert qtlang.app_settings().value("theme") == "dark"
