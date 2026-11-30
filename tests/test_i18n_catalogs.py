"""Prawdziwe katalogi tłumaczeń: kompletność i brak polskich resztek w oknie po przełączeniu języka."""
import os
import re
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts"))

from spinacz import i18n  # noqa: E402
from test_i18n import (_FORMATS, _KEYS, _SHORTCUT, SAMPLES, _data_tokens, _load_tool,  # noqa: E402
                       _prepare, _pump, collect)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TARGETS = [code for code in i18n.LANGUAGES if code != "pl"]
RUSSIAN_ONLY = re.compile(r"[ыэъёЫЭЪЁ]")
UKRAINIAN_ONLY = re.compile(r"[іїєґІЇЄҐ]")


def _tool():
    return _load_tool()


polish_letters = _tool().polish_letters      # litery polskie, których ten język sam nie ma


def test_all_catalogs_complete_and_valid(capsys):
    assert _tool().check(TARGETS, verbose=True) == 0, capsys.readouterr().out[-4000:]


@pytest.mark.parametrize("code", TARGETS)
def test_plurals_render_for_many_numbers(code):
    tool = _tool()
    msgs, _ = tool.extract()
    i18n.set_language(code)
    try:
        for key, m in msgs.items():
            if not m.plural:
                continue
            for n in (0, 1, 2, 3, 5, 11, 12, 21, 22, 25, 101, 111):
                kw = {f: "X" for f in set().union(*(tool._fields(f) for f in m.plural)) if f != "n"}
                text = i18n.ntr(n, *m.plural, ctx=m.ctx, **kw)
                assert "{" not in text.replace("{{", ""), (code, key, n, text)
                assert polish_letters(text, code) is None, (code, key, n, text)
    finally:
        i18n.set_language("pl")


@pytest.fixture(scope="module")
def qapp():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


@pytest.fixture
def real_gui(qapp, monkeypatch, tmp_path):
    """Okno z prawdziwymi katalogami; ustawienia w tymczasowym INI."""
    from PySide6.QtCore import QSettings

    from spinacz import qtlang

    monkeypatch.setenv(i18n.ENV_VAR, "pl")
    i18n.set_language("pl")
    QSettings.setDefaultFormat(QSettings.IniFormat)
    QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, str(tmp_path / "settings"))
    windows = []

    def make():
        from spinacz.main_window import MainWindow
        win = MainWindow([], theme_override="light")
        windows.append(win)
        return win

    try:
        yield make
    finally:
        for win in windows:
            if win._preview_dialog is not None:
                win._preview_dialog.close()
            win.mark_saved()
            win.close()
            _pump(50)
            win.deleteLater()
        _pump(100)
        QSettings.setDefaultFormat(QSettings.NativeFormat)
        i18n.set_language("pl")
        qtlang.apply_qt_language(qapp, "pl")


def _strip_data(text: str) -> str:
    for tok in _data_tokens():
        text = text.replace(tok, " ")
    text = text.replace(SAMPLES, " ")
    # nazwy formatów i skróty klawiszowe są takie same w każdym języku
    return _FORMATS.sub(" ", _KEYS.sub(" ", _SHORTCUT.sub(" ", text)))


def test_no_polish_left_after_switch(real_gui):
    win = real_gui()
    _prepare(win)
    polish = {t for _k, _w, t in collect(win, with_toast=False)}
    problems = []
    for code in TARGETS:
        win.apply_language(code, save=False)
        _pump(150)
        messages, plurals = i18n._catalog(code)
        # tak samo jak po polsku, ale z katalogu (np. „Folder:” po angielsku, „Strona 1” po górnołużycku)
        values = {*messages.values(), *(f for forms in plurals.values() for f in forms)}
        values = {v for v in values if re.search(r"[^\W\d_]{4}", re.sub(r"{[^{}]*}", "", v))}
        same_ok = re.compile("|".join(re.sub(r"\\{[^{}]*\\}", ".*", re.escape(v)) for v in values), re.S)
        for kind, who, text in collect(win):
            t = _strip_data(text)
            if polish_letters(t, code):
                problems.append(f"[{code}] {kind} {who}: polskie litery: {text!r}")
            elif text in polish and not same_ok.fullmatch(text) and re.search(r"[^\W\d_]{4,}", t):
                # identyczny z polskim – dopuszczalne tylko, gdy to dane (nazwa pliku, liczby, skróty)
                problems.append(f"[{code}] {kind} {who}: tekst jak po polsku: {text!r}")
            if "{n}" in text:
                problems.append(f"[{code}] {kind} {who}: niewypełnione pole: {text!r}")
            if code == "uk" and RUSSIAN_ONLY.search(t):
                problems.append(f"[uk] {kind} {who}: litery rosyjskie: {text!r}")
            if code == "ru" and UKRAINIAN_ONLY.search(t):
                problems.append(f"[ru] {kind} {who}: litery ukraińskie: {text!r}")
    win.apply_language("pl", save=False)
    _pump(100)
    assert not problems, "\n".join(problems[:60])


@pytest.mark.parametrize("code, seq, expected", [
    ("de", "Ctrl+Shift+S", "Strg+Umschalt+S"),
    ("de", "Delete", "Entf"),
    ("de", "Ctrl+Home", "Strg+Pos1"),
    ("es", "Shift+R", "Mayús+R"),
    ("es", "Space", "Espacio"),
    ("it", "Del", "Canc"),
    ("ru", "Space", "Пробел"),
    ("uk", "Ctrl+D", "Ctrl+D"),
    ("pl", "Space", "Spacja"),
    ("en", "Ctrl++", "Ctrl++"),
    ("en", "+", "+"),
])
def test_key_names(code, seq, expected):
    assert i18n.keys(seq, code) == expected


@pytest.mark.parametrize("code", TARGETS)
def test_tooltip_key_names_match_key_table(code):
    """Skróty w przetłumaczonych podpowiedziach używają tych samych nazw klawiszy co okno skrótów i menu."""
    messages, _ = i18n._catalog(code)
    names = i18n.key_names(code)
    local = set(names.values())
    replaced = {k for k in names if k not in ("Space", "Home", "End", "Backspace")}
    for v in messages.values():
        for sc in re.findall(r"\(((?:[^()\s]+\+)+[^()\s]+)\)", v):
            for part in sc.split("+")[:-1]:
                assert part not in replaced, (code, v)        # np. „Shift+R” zamiast „Mayús+R”
                assert part in local or part in ("Ctrl", "Shift", "Alt"), (code, v)
