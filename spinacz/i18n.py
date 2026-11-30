"""Tłumaczenia interfejsu (bez Qt – korzysta z nich także silnik pdfcore i procesy potomne).

Teksty źródłowe są po polsku i same są kluczami katalogów (jak w gettext):

    tr("Dodaj pliki")                                   -> "Add files"
    tr("Usuń plik {name}", name=src.name)               -> "Remove file report.pdf"
    ntr(n, "{n} strona", "{n} strony", "{n} stron")     -> "5 pages"
    tr("Wszystkie", ctx="przycisk")                     -> kontekst rozróżnia te same polskie słowa
    N_("Obróć strony")                                  -> zwraca tekst bez zmian (tłumaczy go później tr(zmienna))

Zasady:
  * tr() formatuje (str.format) tylko wtedy, gdy podano argumenty nazwane – teksty z dosłownymi
    nawiasami klamrowymi (np. pola wzorca {nazwa}) nie wymagają wtedy podwajania;
  * ntr() zawsze formatuje (dostępne {n} oraz argumenty nazwane) – dosłowne klamry trzeba podwoić;
  * każdy tekst widoczny dla użytkownika musi wystąpić w kodzie jako literał w tr(), ntr() albo N_()
    – na tej podstawie tools/i18n_tool.py zbiera komunikaty i sprawdza katalogi.

Katalog języka (spinacz/locales/<kod>.py):
    MESSAGES = {"Dodaj pliki": "Add files", ("przycisk", "Wszystkie"): "All", ...}
    PLURALS  = {"{n} strona": ("{n} page", "{n} pages"), ...}      # klucz = polska forma pojedyncza
Liczba form w PLURALS zależy od języka (PLURAL_FORMS).
"""
from __future__ import annotations

import os
import re

SOURCE = "pl"
FALLBACK = "en"
ENV_VAR = "SPINACZ_LANG"          # dziedziczą go procesy potomne (multiprocessing spawn)

# kolejność = kolejność w menu; nazwy w danym języku
LANGUAGES: dict[str, str] = {
    "pl": "Polski",
    "en": "English",
    "de": "Deutsch",
    "es": "Español",
    "it": "Italiano",
    "uk": "Українська",
    "ru": "Русский",
}

# skróty na przycisku języka (ukraiński jako „UA” – „UK” myli się z angielskim)
BADGES: dict[str, str] = {"pl": "PL", "en": "EN", "de": "DE", "es": "ES", "it": "IT", "uk": "UA", "ru": "RU"}

PLURAL_FORMS: dict[str, int] = {"pl": 3, "en": 2, "de": 2, "es": 2, "it": 2, "uk": 3, "ru": 3}


def plural_index(lang: str, n: int) -> int:
    """Numer formy mnogiej (CLDR, liczby całkowite)."""
    n = abs(int(n))
    if lang in ("uk", "ru"):
        if n % 10 == 1 and n % 100 != 11:
            return 0
        if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
            return 1
        return 2
    if lang == "pl":
        if n == 1:
            return 0
        if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
            return 1
        return 2
    return 0 if n == 1 else 1


def _initial() -> str:
    v = (os.environ.get(ENV_VAR) or "").strip().lower()
    return v if v in LANGUAGES else SOURCE


_current = _initial()
_catalogs: dict[str, tuple[dict, dict]] = {}


def _catalog(lang: str) -> tuple[dict, dict]:
    cat = _catalogs.get(lang)
    if cat is None:
        mod = None
        # importy statyczne – PyInstaller musi je zobaczyć przy budowaniu
        if lang == "en":
            from .locales import en as mod
        elif lang == "de":
            from .locales import de as mod
        elif lang == "es":
            from .locales import es as mod
        elif lang == "it":
            from .locales import it as mod
        elif lang == "uk":
            from .locales import uk as mod
        elif lang == "ru":
            from .locales import ru as mod
        cat = (getattr(mod, "MESSAGES", {}), getattr(mod, "PLURALS", {})) if mod else ({}, {})
        _catalogs[lang] = cat
    return cat


def language() -> str:
    return _current


def set_language(lang: str) -> str:
    """Ustawia język (nieznany kod → angielski). Zwraca ustawiony kod."""
    global _current
    lang = (lang or "").strip().lower()
    if lang not in LANGUAGES:
        lang = FALLBACK
    _current = lang
    os.environ[ENV_VAR] = lang
    return lang


def match_language(tags) -> str:
    """Pierwszy obsługiwany język z listy znaczników (np. QLocale.uiLanguages(): 'de-DE', 'pl'),
    w przeciwnym razie angielski."""
    for t in tags or ():
        code = re.split(r"[-_]", str(t).strip().lower(), maxsplit=1)[0]
        if code in LANGUAGES:
            return code
        if code == "be":                  # białoruski – najbliżej rosyjskiego
            return "ru"
    return FALLBACK


def _key(msgid: str, ctx: "str | None"):
    return (ctx, msgid) if ctx else msgid


def _lookup(table_index: int, key, lang: str):
    if lang == SOURCE:
        return None
    for code in (lang, FALLBACK) if lang != FALLBACK else (lang,):
        hit = _catalog(code)[table_index].get(key)
        if hit:
            return code, hit
    return None


def tr(msgid: str, ctx: "str | None" = None, **kw) -> str:
    hit = _lookup(0, _key(msgid, ctx), _current)
    text = hit[1] if hit else msgid
    if kw:
        try:
            return text.format(**kw)
        except (KeyError, IndexError, ValueError):
            return msgid.format(**kw)
    return text


def ntr(n: int, one: str, few: str, many: str, ctx: "str | None" = None, **kw) -> str:
    hit = _lookup(1, _key(one, ctx), _current)
    if hit:
        code, forms = hit
        text = forms[min(plural_index(code, n), len(forms) - 1)]
    else:
        text = (one, few, many)[plural_index(SOURCE, n)]
    try:
        return text.format(n=n, **kw)
    except (KeyError, IndexError, ValueError):
        return (one, few, many)[plural_index(SOURCE, n)].format(n=n, **kw)


def N_(msgid: str) -> str:
    """Oznacza tekst do przetłumaczenia bez tłumaczenia go teraz."""
    return msgid


class Lazy:
    """Tekst tłumaczony w chwili użycia (str(obj)) – np. nazwy kroków w historii cofania,
    które po zmianie języka mają się wyświetlać w nowym języku."""

    __slots__ = ("msgid", "ctx", "kw", "plural")

    def __init__(self, msgid: str, ctx: "str | None" = None, **kw):
        self.msgid = msgid
        self.ctx = ctx
        self.kw = kw
        self.plural = None

    @classmethod
    def n(cls, n: int, one: str, few: str, many: str, ctx: "str | None" = None, **kw) -> "Lazy":
        obj = cls(one, ctx, **kw)
        obj.plural = (n, one, few, many)
        return obj

    def __str__(self) -> str:
        if self.plural:
            n, one, few, many = self.plural
            return ntr(n, one, few, many, ctx=self.ctx, **self.kw)
        return tr(self.msgid, ctx=self.ctx, **self.kw)

    def __repr__(self) -> str:
        return f"Lazy({self.msgid!r})"


class Retranslator:
    """Zbiera funkcje ustawiające teksty stałych elementów okna. Wywołuje je od razu przy
    rejestracji i ponownie w apply() po zmianie języka.

        self._rt = Retranslator()
        self._rt(lambda: title.setText(tr("Pliki")))
        ...
        def retranslate(self): self._rt.apply()
    """

    def __init__(self) -> None:
        self._fns: list = []

    def __call__(self, fn):
        fn()
        self._fns.append(fn)
        return fn

    def apply(self) -> None:
        alive = []
        for fn in self._fns:
            try:
                fn()
            except RuntimeError as exc:          # obiekt Qt został już usunięty – pomijamy go odtąd
                if "already deleted" not in str(exc):
                    raise
                continue
            alive.append(fn)
        self._fns = alive


# --------------------------------------------------------------------------
# Nazwy klawiszy (okno skrótów, menu podręczne, podpowiedzi) – jak na klawiaturach w danym kraju
# i tak samo jak w przetłumaczonych podpowiedziach; brak wpisu = nazwa angielska (Ctrl, Shift, Del…)
# --------------------------------------------------------------------------

KEY_NAMES: dict[str, dict[str, str]] = {
    "pl": {"Space": "Spacja"},
    "de": {"Ctrl": "Strg", "Shift": "Umschalt", "Del": "Entf", "Space": "Leertaste", "Home": "Pos1",
           "End": "Ende", "Backspace": "Rücktaste"},
    "es": {"Shift": "Mayús", "Del": "Supr", "Enter": "Intro", "Space": "Espacio", "Home": "Inicio",
           "End": "Fin", "Backspace": "Retroceso"},
    "it": {"Shift": "Maiusc", "Del": "Canc", "Enter": "Invio", "Space": "Spazio", "End": "Fine"},
    "uk": {"Space": "Пропуск"},
    "ru": {"Space": "Пробел"},
}
_KEY_ALIASES = {"Delete": "Del", "Return": "Enter", "Escape": "Esc", "Control": "Ctrl", "Left": "←",
                "Right": "→", "Up": "↑", "Down": "↓", "PgUp": "PgUp", "PgDown": "PgDn"}


def keys(seq: str, lang: "str | None" = None) -> str:
    """Skrót w zapisie Qt („Ctrl+Shift+S”, „Delete”, „Space”) z nazwami klawiszy w danym języku."""
    names = KEY_NAMES.get(lang or _current, {})
    parts = seq.split("+")
    if seq.endswith("+"):                 # klawisz „+” na końcu, np. „Ctrl++”
        parts = parts[:-2] + ["+"]
    out = []
    for p in parts:
        p = _KEY_ALIASES.get(p.strip(), p.strip())
        out.append(names.get(p, p))
    return "+".join(out)


# --------------------------------------------------------------------------
# Słowa kluczowe składni wpisywanej przez użytkownika (działają w każdym języku)
# --------------------------------------------------------------------------

# „do końca” w zakresach stron, np. „5-koniec”
END_WORDS = ("koniec", "end", "ende", "fin", "fine", "кінець", "конец")

# pola wzorca nazw plików części: alias → pole kanoniczne
PATTERN_FIELDS = {
    "nazwa": "name", "name": "name",
    "nr": "nr", "n": "n",
    "od": "from", "from": "from",
    "do": "to", "to": "to",
}
# domyślny wzorzec w danym języku (pola po polsku tylko w wersji polskiej)
DEFAULT_PATTERN = {"pl": "{nazwa}_{nr}"}
DEFAULT_PATTERN_OTHER = "{name}_{nr}"


def default_pattern(lang: "str | None" = None) -> str:
    return DEFAULT_PATTERN.get(lang or _current, DEFAULT_PATTERN_OTHER)


def is_default_pattern(pattern: str) -> bool:
    p = (pattern or "").strip()
    return p in (DEFAULT_PATTERN_OTHER, *DEFAULT_PATTERN.values())
