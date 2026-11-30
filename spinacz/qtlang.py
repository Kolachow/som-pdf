"""Język interfejsu po stronie Qt: wybór przy starcie, zapis w ustawieniach, tłumaczenia
standardowych elementów Qt (OK/Anuluj, Tak/Nie, menu pól tekstowych) i format liczb."""
from __future__ import annotations

import os

from PySide6.QtCore import QLibraryInfo, QLocale, QSettings, QTranslator

from . import APP_ID, LEGACY_APP_ID, LEGACY_ORG_NAME, ORG_NAME, i18n, languages

SETTINGS_KEY = "language"

_translators: list[QTranslator] = []


def qlocale(lang: "str | None" = None) -> QLocale:
    return QLocale(languages.TABLE[lang or i18n.language()].qt)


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


class _OwnTranslator(QTranslator):
    """Teksty elementów Qt i nazwy klawiszy z pliku języka (Qt ma tłumaczenia tylko części języków)."""

    def __init__(self, lang: str, parent=None) -> None:
        super().__init__(parent)
        data = i18n.extras(lang)
        self._texts = data["QT"]
        names = i18n.key_names(lang)
        self._keys = {**names, "Return": names.get("Enter", ""), "Delete": names.get("Del", "")}

    def isEmpty(self) -> bool:
        return not self._texts and not self._keys

    def translate(self, context, source, disambiguation=None, n=-1):
        text = self._keys.get(source) if context == "QShortcut" else None
        return text or self._texts.get(source) or None          # None = szuka dalej (qtbase, potem angielski)


def apply_qt_language(app, lang: "str | None" = None) -> None:
    """Ustawia domyślny QLocale i tłumaczenia Qt dla języka (po angielsku Qt mówi sam): plik qtbase, jeśli Qt ma ten
    język, a przed nim teksty z pliku języka programu."""
    lang = lang or i18n.language()
    loc = qlocale(lang)
    QLocale.setDefault(loc)
    while _translators:
        old = _translators.pop()
        app.removeTranslator(old)
        old.deleteLater()
    if lang == i18n.FALLBACK:
        return
    # język, którego Qt nie zna, ma QLocale podobnego – ale nie jego tłumaczenia
    if loc.name().partition("_")[0] == lang.partition("_")[0]:
        qt = QTranslator(app)
        if any(qt.load(loc, "qtbase", "_", d) for d in _translation_dirs()):
            app.installTranslator(qt)
            _translators.append(qt)
        else:
            qt.deleteLater()
    if i18n.extras(lang)["QT"]:
        own = _OwnTranslator(lang, app)
        app.installTranslator(own)
        _translators.append(own)
