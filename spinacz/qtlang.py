"""Język interfejsu po stronie Qt: wybór przy starcie, zapis w ustawieniach, tłumaczenia
standardowych elementów Qt (OK/Anuluj, Tak/Nie, menu pól tekstowych) i format liczb."""
from __future__ import annotations

import os

from PySide6.QtCore import QLibraryInfo, QLocale, QSettings, QTranslator

from . import APP_ID, LEGACY_APP_ID, LEGACY_ORG_NAME, ORG_NAME, i18n

QT_LOCALES = {
    "pl": (QLocale.Polish, QLocale.Poland),
    "en": (QLocale.English, QLocale.UnitedStates),
    "de": (QLocale.German, QLocale.Germany),
    "es": (QLocale.Spanish, QLocale.Spain),
    "it": (QLocale.Italian, QLocale.Italy),
    "uk": (QLocale.Ukrainian, QLocale.Ukraine),
    "ru": (QLocale.Russian, QLocale.Russia),
}
SETTINGS_KEY = "language"

_translator: "QTranslator | None" = None


def qlocale(lang: "str | None" = None) -> QLocale:
    language, territory = QT_LOCALES.get(lang or i18n.language(), QT_LOCALES[i18n.FALLBACK])
    return QLocale(language, territory)


def app_settings() -> QSettings:
    """Ustawienia programu. Format domyślny (w Windows – rejestr); testy i zrzuty ekranu mogą je
    przekierować do pliku INI przez QSettings.setDefaultFormat(IniFormat) + QSettings.setPath().
    (Konstruktor QSettings(organizacja, program) zawsze używa rejestru – stąd jawny format.)"""
    return QSettings(QSettings.defaultFormat(), QSettings.UserScope, ORG_NAME, APP_ID)


def migrate_legacy_settings() -> bool:
    """Jednorazowo kopiuje ustawienia z poprzedniej nazwy programu (Spinacz PDF), gdy nowe są puste.
    Stare zostają nietknięte (gdyby ktoś uruchomił jeszcze starą wersję). Sam język nie liczy się
    jako ustawienia – zapisuje go instalator (język kreatora) jeszcze przed pierwszym uruchomieniem."""
    new = app_settings()
    present = set(new.allKeys())
    if present - {SETTINGS_KEY}:
        return False
    old = QSettings(QSettings.defaultFormat(), QSettings.UserScope, LEGACY_ORG_NAME, LEGACY_APP_ID)
    keys = [k for k in old.allKeys() if k not in present]
    if not keys:
        return False
    for k in keys:
        new.setValue(k, old.value(k))
    new.sync()
    return True


def initial_language(override: "str | None" = None) -> str:
    """Język z ustawień, a przy pierwszym uruchomieniu – z języka systemu (nieobsługiwany → angielski).
    Ustawia go w i18n i zwraca kod."""
    if override and override in i18n.LANGUAGES:
        return i18n.set_language(override)
    v = str(app_settings().value(SETTINGS_KEY, "") or "")
    if v not in i18n.LANGUAGES:
        v = i18n.match_language(QLocale.system().uiLanguages())
    return i18n.set_language(v)


def save_language(lang: str) -> None:
    app_settings().setValue(SETTINGS_KEY, lang)


def _translation_dirs() -> list[str]:
    dirs = [QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)]
    try:
        import PySide6
        dirs.append(os.path.join(os.path.dirname(PySide6.__file__), "translations"))
    except Exception:
        pass
    return [d for d in dirs if d and os.path.isdir(d)]


def apply_qt_language(app, lang: "str | None" = None) -> None:
    """Ustawia domyślny QLocale i tłumaczenie qtbase dla języka (po angielsku Qt mówi sam)."""
    global _translator
    lang = lang or i18n.language()
    loc = qlocale(lang)
    QLocale.setDefault(loc)
    if _translator is not None:
        app.removeTranslator(_translator)
        _translator.deleteLater()
        _translator = None
    if lang == "en":
        return
    tr = QTranslator(app)
    for d in _translation_dirs():
        if tr.load(loc, "qtbase", "_", d):
            app.installTranslator(tr)
            _translator = tr
            return
    tr.deleteLater()
