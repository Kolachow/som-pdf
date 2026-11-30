"""Testy warstwy tłumaczeń: formy mnogie, formatowanie, łańcuch zastępczy, Lazy, Retranslator
oraz test pseudo-języka całego okna (przełączanie języka na żywo == świeże uruchomienie)."""
import importlib.util
import os
import re
import sys
import time
from collections import Counter

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts"))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from spinacz import APP_NAME, i18n  # noqa: E402
from spinacz.i18n import Lazy, N_, Retranslator, ntr, tr  # noqa: E402

SAMPLES = os.path.join(ROOT, "tests", "samples")
# bez pliku zabezpieczonego hasłem (okno pytania o hasło) i bez dużego (nakładka postępu)
SAMPLE_FILES = ["raport_kwartalny.pdf", "umowa_najmu.pdf", "faktura_2026_10.pdf"]

OPEN, CLOSE = "⟦", "⟧"


@pytest.fixture
def lang(monkeypatch):
    """Język polski na starcie i po teście (także zmienna środowiskowa dla procesów potomnych)."""
    monkeypatch.setenv(i18n.ENV_VAR, "pl")
    i18n.set_language("pl")
    yield i18n.set_language
    i18n.set_language("pl")


# ==========================================================================
# Jednostkowe
# ==========================================================================

NUMBERS = (1, 2, 4, 5, 11, 12, 14, 21, 22, 25, 101, 111, 112)
PLURAL_EXPECTED = {
    #       1  2  4  5 11 12 14 21 22 25 101 111 112
    "pl": (0, 1, 1, 2, 2, 2, 2, 2, 1, 2, 2, 2, 2),
    "uk": (0, 1, 1, 2, 2, 2, 2, 0, 1, 2, 0, 2, 2),
    "ru": (0, 1, 1, 2, 2, 2, 2, 0, 1, 2, 0, 2, 2),
    "en": (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1),
}


@pytest.mark.parametrize("code", sorted(PLURAL_EXPECTED))
def test_plural_index(code):
    assert tuple(i18n.plural_index(code, n) for n in NUMBERS) == PLURAL_EXPECTED[code]
    assert i18n.plural_index(code, 0) == (1 if code == "en" else 2)
    assert i18n.plural_index(code, -2) == i18n.plural_index(code, 2)


def test_plural_forms_match_plural_index():
    for code, nforms in i18n.PLURAL_FORMS.items():
        assert code in i18n.LANGUAGES
        assert max(i18n.plural_index(code, n) for n in range(200)) == nforms - 1


def test_tr_formats_only_with_kwargs(lang):
    assert tr("Pola {nazwa}_{nr}") == "Pola {nazwa}_{nr}"          # bez argumentów – klamry zostają
    assert tr("Usuń plik {name}", name="a.pdf") == "Usuń plik a.pdf"
    assert tr("Wszystkie", ctx="przycisk") == "Wszystkie"
    assert N_("Obróć strony") == "Obróć strony"


def test_ntr_polish_forms(lang):
    forms = ("Powstanie {n} plik", "Powstaną {n} pliki", "Powstanie {n} plików")
    got = [ntr(n, *forms) for n in (0, 1, 2, 4, 5, 12, 22, 25)]
    assert got == ["Powstanie 0 plików", "Powstanie 1 plik", "Powstaną 2 pliki", "Powstaną 4 pliki",
                   "Powstanie 5 plików", "Powstanie 12 plików", "Powstaną 22 pliki", "Powstanie 25 plików"]
    assert ntr(3, "{n} z {{x}}", "{n} z {{x}}", "{n} z {{x}}") == "3 z {x}"      # ntr zawsze formatuje
    assert ntr(2, "{done} z {n} strony", "{done} z {n} stron", "{done} z {n} stron", done=1) == "1 z 2 stron"


def test_translation_and_fallback_chain(lang, monkeypatch):
    monkeypatch.setitem(i18n._catalogs, "en", (
        {"Plik": "File", "Tylko po angielsku": "English only", ("ctx", "Plik"): "File (ctx)",
         "Zły {x}": "Bad {y}"},
        {"{n} plik": ("{n} file", "{n} files"), "Tylko {n} angielski": ("Only {n} English", "Only {n} English")},
    ))
    monkeypatch.setitem(i18n._catalogs, "de", (
        {"Plik": "Datei"},
        {"{n} plik": ("{n} Datei", "{n} Dateien")},
    ))
    lang("de")
    assert tr("Plik") == "Datei"
    assert tr("Tylko po angielsku") == "English only"            # brak w de → en
    assert tr("Nie ma nigdzie") == "Nie ma nigdzie"               # brak w de i en → polski tekst źródłowy
    assert tr("Plik", ctx="ctx") == "File (ctx)"                  # kontekst to osobny klucz
    assert ntr(1, "{n} plik", "{n} pliki", "{n} plików") == "1 Datei"
    assert ntr(5, "{n} plik", "{n} pliki", "{n} plików") == "5 Dateien"
    # forma z katalogu angielskiego liczona wg reguł angielskich, nie niemieckich
    assert ntr(2, "Tylko {n} angielski", "x", "y") == "Only 2 English"
    # nieznana forma: polskie formy wg polskich reguł
    assert ntr(22, "{n} strona", "{n} strony", "{n} stron") == "22 strony"
    # tłumaczenie z błędnym polem → tekst źródłowy zamiast wyjątku
    lang("en")
    assert tr("Zły {x}", x=1) == "Zły 1"
    assert tr("Plik") == "File"
    lang("pl")
    assert tr("Plik") == "Plik" and ntr(1, "{n} plik", "{n} pliki", "{n} plików") == "1 plik"


def test_set_language_and_env(lang):
    assert lang("de") == "de" and i18n.language() == "de" and os.environ[i18n.ENV_VAR] == "de"
    assert lang("  RU ") == "ru"
    assert lang("xx") == i18n.FALLBACK                           # nieznany kod → angielski
    assert lang("pl") == "pl" and os.environ[i18n.ENV_VAR] == "pl"


def test_lazy_translates_at_use_time(lang, monkeypatch):
    monkeypatch.setitem(i18n._catalogs, "en", (
        {"Obróć strony": "Rotate pages", "Usuń plik {name}": "Remove file {name}", "Krok: {step}": "Step: {step}"},
        {"Usuń {n} stronę": ("Delete {n} page", "Delete {n} pages")},
    ))
    a = Lazy("Obróć strony")
    b = Lazy("Usuń plik {name}", name="x.pdf")
    c = Lazy.n(3, "Usuń {n} stronę", "Usuń {n} strony", "Usuń {n} stron")
    assert (str(a), str(b), str(c)) == ("Obróć strony", "Usuń plik x.pdf", "Usuń 3 strony")
    lang("en")
    assert (str(a), str(b), str(c)) == ("Rotate pages", "Remove file x.pdf", "Delete 3 pages")
    # Lazy jako wartość pola innego komunikatu (str.format → str(obj))
    assert tr("Krok: {step}", step=a) == "Step: Rotate pages"
    lang("pl")
    assert str(c) == "Usuń 3 strony" and "Obróć strony" in repr(a)


def test_match_language():
    assert i18n.match_language(["de-DE", "en-US"]) == "de"
    assert i18n.match_language(["pt-BR", "uk_UA"]) == "uk"
    assert i18n.match_language(["PL"]) == "pl"
    assert i18n.match_language(["zh-Hans-CN", "it-IT"]) == "it"
    assert i18n.match_language(["be-BY"]) == "ru"                 # białoruski → rosyjski
    assert i18n.match_language(["fr-FR"]) == "en"                 # nieobsługiwany → angielski
    assert i18n.match_language([]) == "en" and i18n.match_language(None) == "en"


def test_patterns_and_end_words(lang):
    assert i18n.default_pattern("pl") == "{nazwa}_{nr}" and i18n.default_pattern("ru") == "{name}_{nr}"
    assert i18n.is_default_pattern(" {name}_{nr} ") and not i18n.is_default_pattern("{nazwa}-{od}")
    assert {"koniec", "end"} <= set(i18n.END_WORDS)
    assert set(i18n.PATTERN_FIELDS.values()) == {"name", "nr", "n", "from", "to"}


@pytest.fixture(scope="module")
def qapp():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def test_retranslator_runs_now_and_skips_deleted_objects(qapp):
    import shiboken6
    from PySide6.QtWidgets import QLabel

    calls = []
    keep, gone = QLabel(), QLabel()
    rt = Retranslator()
    rt(lambda: (calls.append("keep"), keep.setText("a")))
    rt(lambda: (calls.append("gone"), gone.setText("b")))
    assert calls == ["keep", "gone"] and gone.text() == "b"
    shiboken6.delete(gone)
    rt.apply()                                   # usunięty obiekt Qt – bez wyjątku, pomijany odtąd
    rt.apply()
    assert calls == ["keep", "gone", "keep", "gone", "keep"]
    assert len(rt._fns) == 1

    def boom():
        raise RuntimeError("inny błąd")
    rt2 = Retranslator()
    with pytest.raises(RuntimeError):
        rt2(boom)
    rt3 = Retranslator()
    rt3._fns.append(boom)
    with pytest.raises(RuntimeError, match="inny błąd"):    # inne błędy nie są połykane
        rt3.apply()


# ==========================================================================
# Pseudo-język: całe okno
# ==========================================================================

def _wrap(s: str) -> str:
    return OPEN + s + CLOSE


def _load_tool():
    spec = importlib.util.spec_from_file_location("spinacz_i18n_tool", os.path.join(ROOT, "tools", "i18n_tool.py"))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod                 # potrzebne dla @dataclass w module narzędzia
    spec.loader.exec_module(mod)
    return mod


def pseudo_catalog() -> tuple[dict, dict]:
    """Każdy komunikat z kodu → ⟦komunikat⟧ (pola {…} bez zmian; formy mnogie – dwie, jak po angielsku).
    Dodatkowo ⟦x⟧ → ⟦⟦x⟧⟧, żeby podwójne tłumaczenie tr(tr(x)) było widoczne."""
    msgs, problems = _load_tool().extract()
    assert not problems, problems
    messages: dict = {}
    plurals: dict = {}
    for key, m in msgs.items():
        if m.plural:
            one, _few, many = m.plural
            plurals[key] = (_wrap(one), _wrap(many))
        else:
            messages[key] = _wrap(m.msgid)
            twice = (m.ctx, _wrap(m.msgid)) if m.ctx else _wrap(m.msgid)
            messages.setdefault(twice, _wrap(_wrap(m.msgid)))
    return messages, plurals


def _pump(ms: int = 100) -> None:
    from PySide6.QtCore import QEvent
    from PySide6.QtWidgets import QApplication
    end = time.monotonic() + ms / 1000
    while time.monotonic() < end:
        QApplication.processEvents()
        # deleteLater() spoza pętli zdarzeń (test) – usuń obiekty od razu, jak zrobiłaby to app.exec()
        QApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        time.sleep(0.005)


def _wait(cond, timeout: float = 15.0) -> bool:
    from PySide6.QtWidgets import QApplication
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        QApplication.processEvents()
        if cond():
            return True
        time.sleep(0.01)
    return cond()


def collect(win, with_toast: bool = True) -> list[tuple[str, str, str]]:
    """Wszystkie teksty okna (także ukrytych elementów i okna dużego podglądu): (rodzaj, kto, tekst)."""
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QAction
    from PySide6.QtWidgets import QAbstractButton, QLabel, QLineEdit, QMenu, QWidget

    def who(o) -> str:
        return f"{type(o).__name__}#{o.objectName()}" if o.objectName() else type(o).__name__

    def skip(o) -> bool:
        if with_toast:
            return False
        w = o if isinstance(o, QWidget) else o.parent()
        return isinstance(w, QWidget) and (w is win.toast or win.toast.isAncestorOf(w))

    out = []

    def add(kind, o, text):
        if text and str(text).strip():
            out.append((kind, who(o), str(text)))

    for w in [win] + win.findChildren(QWidget):
        if skip(w):
            continue
        if w.isWindow():
            add("windowTitle", w, w.windowTitle())
        add("toolTip", w, w.toolTip())
        add("statusTip", w, w.statusTip())
        add("accessibleName", w, w.accessibleName())
        add("accessibleDescription", w, w.accessibleDescription())
        if isinstance(w, QLabel):
            add("label", w, w.text())
        if isinstance(w, QAbstractButton):
            add("button", w, w.text())
        if isinstance(w, QLineEdit):
            add("placeholder", w, w.placeholderText())
        if isinstance(w, QMenu):
            add("menuTitle", w, w.title())
    for a in win.findChildren(QAction):
        if skip(a):
            continue
        add("action", a, a.text())
        if a.toolTip() != a.text().replace("&", ""):
            add("actionTip", a, a.toolTip())
        add("actionStatusTip", a, a.statusTip())
    for name, model in (("comp", win.comp_model), ("src", win.src_model)):
        for r in range(model.rowCount()):
            idx = model.index(r)
            for role, kind in ((Qt.ToolTipRole, "modelTip"), (Qt.DisplayRole, "modelText"),
                               (Qt.AccessibleTextRole, "modelAccessible")):
                add(kind, model, model.data(idx, role))
    return out


def _data_tokens() -> list[str]:
    toks = [APP_NAME, *i18n.LANGUAGES.values(), *i18n.BADGES.values()]
    for f in SAMPLE_FILES:
        toks += [os.path.join(SAMPLES, f), f, os.path.splitext(f)[0]]
    toks += [SAMPLES, SAMPLES.replace("\\", "/")]
    return sorted(set(toks), key=len, reverse=True)


_SHORTCUT = re.compile(r"(?:\b(?:Ctrl|Shift|Alt)\s*\+\s*)+[^\s)]+")
_KEYS = re.compile(r"\b(Ctrl|Shift|Alt|Del|Delete|Esc|Enter|Space|Home|End|Backspace|F\d{1,2})\b")
_FORMATS = re.compile(r"\b(PDF|JPG|PNG|TIFF)\b")


def _letters_outside_pseudo(text: str) -> str:
    """Litery poza segmentami ⟦…⟧ – po usunięciu danych (nazwy plików, ścieżki, marka, nazwy języków,
    skróty klawiszowe, nazwy formatów). Coś zostaje → tekst nieprzetłumaczony albo sklejony z kawałków."""
    depth, outside = 0, []
    for ch in text:
        if ch == OPEN:
            depth += 1
            outside.append(" ")
        elif ch == CLOSE:
            depth = max(0, depth - 1)
            outside.append(" ")
        elif depth == 0:
            outside.append(ch)
    t = "".join(outside)
    for tok in _data_tokens():
        t = t.replace(tok, " ")
    # nazwy plików skrócone wielokropkiem w środku („raport_k…ny.pdf”)
    t = re.sub(r"[\w.-]*…[\w.-]*\.pdf", " ", t)
    # reszta nazwy pliku wynikowego, np. „⟦dokument⟧_03.pdf”
    t = re.sub(r"[\w.-]*\.pdf\b", " ", t, flags=re.I)
    t = _SHORTCUT.sub(" ", t)
    t = _KEYS.sub(" ", t)
    t = _FORMATS.sub(" ", t)
    return re.sub(r"[\W\d_]+", "", t)


def _wrapped_twice(text: str) -> bool:
    """⟦⟦x⟧⟧ – ten sam tekst przetłumaczony dwa razy."""
    for i in range(len(text) - 1):
        if text[i] == OPEN and text[i + 1] == OPEN:
            depth = 0
            for j in range(i + 1, len(text)):
                if text[j] == OPEN:
                    depth += 1
                elif text[j] == CLOSE:
                    depth -= 1
                    if depth == 0:
                        if j + 1 < len(text) and text[j + 1] == CLOSE:
                            return True
                        break
    return False


@pytest.fixture
def gui(qapp, lang, monkeypatch, tmp_path):
    """Ustawienia programu w tymczasowym pliku INI (nigdy w rejestrze użytkownika), pseudo-katalog jako „en”."""
    from PySide6.QtCore import QSettings

    from spinacz import qtlang

    tmp = str(tmp_path / "settings")
    windows = []

    def in_tmp(settings) -> bool:
        return (settings.format() == QSettings.IniFormat and
                os.path.normcase(os.path.abspath(settings.fileName())).startswith(os.path.normcase(tmp)))

    def make():
        from spinacz.main_window import MainWindow
        win = MainWindow([], theme_override="light")
        windows.append(win)
        assert in_tmp(win.settings), win.settings.fileName()
        return win

    QSettings.setDefaultFormat(QSettings.IniFormat)
    QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, tmp)
    try:
        assert in_tmp(qtlang.app_settings()), qtlang.app_settings().fileName()
        monkeypatch.setitem(i18n._catalogs, "en", pseudo_catalog())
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


def _prepare(win) -> None:
    """Ten sam stan w każdym oknie: 3 pliki, obrót, cięcia, usunięcie, błędny zakres, duży podgląd."""
    win.resize(1440, 900)
    win.show()
    _pump(100)
    win.add_files([os.path.join(SAMPLES, f) for f in SAMPLE_FILES])
    assert _wait(lambda: len(win.ws.sources) == len(SAMPLE_FILES) and win.ws.items and not win._busy)
    g = win.comp_grid
    g.select_rows([0, 1], 0)
    win.rotate_selected(90)
    win.toggle_cut()
    g.select_rows([2], 2)
    win.delete_selected()
    win.range_edit.setText("1-99")              # błąd zakresu (komunikat z silnika)
    _pump(50)
    assert win.range_err.isVisibleTo(win) and win.range_err.text()
    win._open_large_preview("comp", 0)
    _pump(300)
    assert win._preview_dialog is not None and win._preview_dialog.isVisible()


def _texts(items) -> Counter:
    return Counter((kind, text) for kind, _who, text in items)


def _diff(a: Counter, b: Counter) -> str:
    only_a = sorted((a - b).elements())
    only_b = sorted((b - a).elements())
    return f"\n tylko po lewej: {only_a[:25]}\n tylko po prawej: {only_b[:25]}"


def test_pseudo_language_live_switch(gui, qapp):
    win = gui()
    _prepare(win)
    polish = collect(win, with_toast=False)
    assert len(polish) > 60
    assert not any(OPEN in t for _k, _w, t in polish)

    win.apply_language("en", save=False)
    _pump(200)
    assert i18n.language() == "en"
    switched = collect(win)
    problems = []
    for kind, who, text in switched:
        rest = _letters_outside_pseudo(text)
        if rest:
            problems.append(f"{kind} {who}: {text!r} (poza ⟦⟧: {rest!r})")
        if _wrapped_twice(text):
            problems.append(f"{kind} {who}: podwójne tłumaczenie {text!r}")
    assert not problems, "\n".join(problems)
    # kontrola samego testu: tłumaczenie naprawdę objęło okno
    assert sum(OPEN in t for _k, _w, t in switched) > 60
    assert win.btn_lang.text() == "EN" and win._lang_actions["en"].isChecked()
    assert win.toast.isVisible() and win.toast.text.text() == _wrap("Język: {name}").format(name="English")
    assert win.ws.undo.undoText().startswith(OPEN)

    # świeże okno w pseudo-języku: te same teksty co po przełączeniu na żywo
    fresh = gui()
    _prepare(fresh)
    a, b = _texts(collect(win, with_toast=False)), _texts(collect(fresh, with_toast=False))
    assert a == b, "przełączenie na żywo ≠ świeże uruchomienie" + _diff(a, b)
    fresh.mark_saved()
    fresh.close()

    # z powrotem po polsku: dokładnie te same teksty co na początku
    win.apply_language("pl", save=False)
    _pump(200)
    back = collect(win, with_toast=False)
    assert _texts(back) == _texts(polish), "powrót do polskiego ≠ stan początkowy" + _diff(
        _texts(back), _texts(polish))
    assert win.btn_lang.text() == "PL" and win._lang_actions["pl"].isChecked()


def test_language_switch_refused_while_busy_and_same_language_noop(gui):
    win = gui()
    win.show()
    _pump(50)
    win._busy = True
    try:
        win.apply_language("en", save=False)
        assert i18n.language() == "pl" and win._lang_actions["pl"].isChecked()
        assert win.toast.isVisible()
    finally:
        win._busy = False
    tip = win.btn_lang.toolTip()
    win.apply_language("pl", save=False)              # ten sam język – nic się nie dzieje
    assert i18n.language() == "pl" and win.btn_lang.toolTip() == tip


def test_split_dialog_in_pseudo_language(gui):
    """Okno podziału budowane od nowa – w całości w bieżącym języku."""
    from PySide6.QtWidgets import QAbstractButton, QComboBox, QLabel, QLineEdit, QSpinBox

    from spinacz.split_dialog import SplitDialog

    win = gui()
    _prepare(win)
    win.apply_language("en", save=False)
    dlg = SplitDialog(win.ws, win.theme, default_source="comp", comp_selected_rows=[0], parent=win)
    dlg.show()
    _pump(100)
    texts = [dlg.windowTitle()]
    for w in dlg.findChildren(QLabel):
        texts.append(w.text())
    for w in dlg.findChildren(QAbstractButton):
        texts += [w.text(), w.toolTip()]
    for w in dlg.findChildren(QLineEdit):
        texts.append(w.placeholderText())
    for w in dlg.findChildren(QSpinBox):
        texts.append(w.suffix())
    for w in dlg.findChildren(QComboBox):
        texts += [w.itemText(i) for i in range(w.count())]
    bad = [t for t in texts if t and t.strip() and _letters_outside_pseudo(re.sub(r"<[^>]+>", " ", t))]
    dlg.close()
    assert not bad, bad
    assert dlg.pattern.text() == "{name}_{nr}"


def test_shortcuts_dialog_in_pseudo_language(gui):
    from PySide6.QtWidgets import QAbstractButton, QLabel

    from spinacz.widgets import ShortcutsDialog

    win = gui()
    win.show()
    _pump(50)
    win.apply_language("en", save=False)
    dlg = ShortcutsDialog(win)
    dlg.show()
    _pump(50)
    texts = [dlg.windowTitle()] + [w.text() for w in dlg.findChildren(QLabel)]
    texts += [w.text() for w in dlg.findChildren(QAbstractButton)]
    dlg.close()
    # pojedyncze litery to klawisze (R, K, W)
    bad = [t for t in texts if len(t.strip()) > 1 and _letters_outside_pseudo(t)]
    assert not bad, bad
    assert "Space" in texts                               # nazwa klawisza w języku interfejsu (i18n.keys)
    assert _wrap("Pliki").upper() in texts                # nagłówek sekcji wielkimi literami


def test_header_language_menu(gui):
    win = gui()
    win.show()
    _pump(50)
    menu = win.btn_lang.menu()
    names = [a.text() for a in menu.actions()]
    assert names == list(i18n.LANGUAGES.values())
    assert [a.data() for a in menu.actions()] == list(i18n.LANGUAGES)
    assert sum(a.isChecked() for a in menu.actions()) == 1 and win._lang_actions["pl"].isChecked()
    assert win.btn_lang.toolTip() == "Język interfejsu · Language"
    win._lang_actions["en"].trigger()                    # wybór z menu – przez apply_language (zapis do INI)
    _pump(50)
    assert i18n.language() == "en" and win.btn_lang.text() == "EN"
    assert win.settings.value("language") == "en"
