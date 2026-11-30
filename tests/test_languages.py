"""Języki: tabela, formy mnogie, dobór języka, serbska łacinka, Qt, panel wyboru i pliki instalatora."""
import configparser
import json
import os
import re
import shutil
import subprocess
import sys

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts"))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "tools")]

import build_exe  # noqa: E402
import gen_installer_langs as gen  # noqa: E402
from spinacz import i18n, languages  # noqa: E402

OWN = [c for c in i18n.LANGUAGES if c not in ("pl", "en", "de", "es", "it", "uk", "ru", *languages.TRANSLITERATED)]
SYMBOLS = "✂"          # znak z tekstu źródłowego – Windows bierze go z Segoe UI Symbol
NODE = shutil.which("node") or r"C:\Program Files\nodejs\node.exe"


@pytest.fixture(scope="module")
def app():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


@pytest.fixture
def restore(app):
    from spinacz import qtlang
    yield
    i18n.set_language("pl")
    qtlang.apply_qt_language(app, "pl")


# ==========================================================================
# Tabela
# ==========================================================================

def test_table_is_consistent():
    assert set(i18n.LANGUAGES) == set(languages.TABLE) and len(i18n.LANGUAGES) == 62
    natives = [lang.native for lang in languages.TABLE.values()]
    assert len(set(natives)) == len(natives) == len({lang.english for lang in languages.TABLE.values()})
    ids = [lang.langid for lang in languages.TABLE.values() if lang.langid]
    assert len(ids) == len(set(ids))
    for code, lang in languages.TABLE.items():
        assert code == lang.code and re.fullmatch(r"[a-z]{2,3}(_[a-z]{4})?", code)
        assert lang.plural in languages.PLURAL_RULES and lang.native and lang.english and lang.polish
        path = os.path.join(ROOT, "spinacz", "locales", code + ".py")
        assert os.path.isfile(path) == (code != "pl" and code not in languages.TRANSLITERATED), code


def test_no_stray_catalogs_or_installer_files():
    catalogs = {f[:-3] for f in os.listdir(os.path.join(ROOT, "spinacz", "locales")) if f.endswith(".py")}
    assert catalogs - {"__init__"} == set(i18n.LANGUAGES) - {"pl", *languages.TRANSLITERATED}
    assert {f for f in os.listdir(gen.FOLDER)} == {c + ".isl" for c in i18n.LANGUAGES}


def test_frozen_program_contains_all_catalogs():
    wanted = {f"spinacz.locales.{c}" for c in i18n.LANGUAGES if c not in ("pl", *languages.TRANSLITERATED)}
    assert wanted == {m for m in build_exe.HIDDEN_IMPORTS if m.startswith("spinacz.locales.")}


# ==========================================================================
# Formy mnogie
# ==========================================================================

@pytest.mark.parametrize("code, numbers, expected", [
    ("fr", (0, 1, 2, 100), (0, 0, 1, 1)),
    ("cs", (0, 1, 2, 4, 5, 21, 22), (2, 0, 1, 1, 2, 2, 2)),
    ("hr", (0, 1, 2, 5, 11, 21, 22, 112), (2, 0, 1, 2, 2, 0, 1, 2)),
    ("sl", (0, 1, 2, 3, 4, 5, 101, 102, 103), (3, 0, 1, 2, 2, 3, 0, 1, 2)),
    ("lt", (0, 1, 2, 10, 11, 12, 20, 21, 22), (2, 0, 1, 2, 2, 2, 2, 0, 1)),
    ("is", (1, 2, 11, 21, 101), (0, 1, 1, 0, 0)),
    ("ro", (0, 1, 2, 19, 20, 101, 119, 120), (1, 0, 1, 1, 2, 1, 1, 2)),
    ("tt", (0, 1, 2, 100), (0, 0, 0, 0)),
    ("se", (0, 1, 2, 3), (2, 0, 1, 2)),
])
def test_plural_rules(code, numbers, expected):
    assert tuple(i18n.plural_index(code, n) for n in numbers) == expected


@pytest.mark.skipif(not os.path.isfile(NODE), reason="brak Node.js")
def test_plural_rules_match_icu():
    """Ten sam podział liczb na formy co Intl.PluralRules (CLDR) – dla języków, które zna."""
    numbers = [*range(1001), 1011, 1012, 1100, 2000, 2002, 5000, 10000, 20000, 21000, 40000, 100000]
    tags = {c: {"sr_latn": "sr-Latn", "pt": "pt-PT"}.get(c, c) for c in languages.TABLE if c != "cv"}   # cv: jedna forma
    js = ("const c=%s,ns=%s,o={};for(const [k,t] of Object.entries(c)){if(!Intl.PluralRules.supportedLocalesOf([t])"
          ".length)continue;const r=new Intl.PluralRules(t);o[k]=ns.map(n=>r.select(n))}console.log(JSON.stringify(o))"
          % (json.dumps(tags), json.dumps(numbers)))
    icu = json.loads(subprocess.run([NODE, "-e", js], capture_output=True, text=True, check=True).stdout)
    assert len(icu) > 40
    for code, names in icu.items():
        mine = [i18n.plural_index(code, n) for n in numbers]
        pairs = set(zip(mine, names))
        assert len(pairs) == len({a for a, _ in pairs}) == len({b for _, b in pairs}), (code, sorted(pairs))


# ==========================================================================
# Dobór języka
# ==========================================================================

@pytest.mark.parametrize("tags, code", [
    (["fr-CA"], "fr"), (["nb-NO"], "nb"), (["no"], "nb"), (["nn-NO"], "nn"), (["pt-BR"], "pt"), (["be-BY"], "be"),
    (["sr-Cyrl-RS"], "sr"), (["sr-Latn-RS"], "sr_latn"), (["sr"], "sr"), (["sr-ME"], "sr_latn"), (["sr_Latn_ME"], "sr_latn"),
    (["sr-Cyrl-ME"], "sr"), (["sh"], "sr_latn"), (["bs-Cyrl-BA"], "bs"), (["gsw-CH"], "de"), (["ca-ES-valencia"], "ca"),
    (["hsb-DE"], "hsb"), (["zh-Hans-CN", "ja-JP"], "en"), (["zh-CN", "mt-MT"], "mt"), (["kk-KZ"], "en"),
])
def test_match_language(tags, code):
    assert i18n.match_language(tags) == code


@pytest.mark.parametrize("langid, code", [
    (0x0415, "pl"), (0x0409, "en"), (0x0809, "en"), (0x0C07, "de"), (0x080A, "es"), (0x0C0A, "es"), (0x0416, "pt"),
    (0x0816, "pt"), (0x0414, "nb"), (0x0814, "nn"), (0x041A, "hr"), (0x141A, "bs"), (0x241A, "sr_latn"),
    (0x281A, "sr"), (0x0C1A, "sr"), (0x1C1A, "sr"), (0x0810, "it"), (0x042E, "hsb"), (0x082E, "dsb"), (0x0818, "ro"),
    (0x0411, "en"), (0x0804, "en"), (0x043F, "en"),
])
def test_installer_language_for_windows_language(langid, code):
    assert gen.language_of_windows(langid) == code


@pytest.mark.parametrize("code, text, up, low", [
    ("pl", "Pliki", "PLIKI", "pliki"), ("tr", "Dosyaları işle", "DOSYALARI İŞLE", "dosyaları işle"),
    ("tr", "Işık", "IŞIK", "ışık"), ("tr", "İptal", "İPTAL", "iptal"), ("el", "Σελίδες", "ΣΕΛΙΔΕΣ", "σελίδες"),
    ("de", "Seiten drehen", "SEITEN DREHEN", "Seiten drehen"), ("pl", "PDF w pliku", "PDF W PLIKU", "PDF w pliku"),
])
def test_letter_case(restore, code, text, up, low):
    i18n.set_language(code)
    assert i18n.upper(text) == up and i18n.lower_first(text) == low


# ==========================================================================
# Serbska łacinka
# ==========================================================================

@pytest.mark.parametrize("cyr, lat", [
    ("Додај датотеке", "Dodaj datoteke"), ("Љубав и њега", "Ljubav i njega"), ("ЉУБАВ", "LJUBAV"), ("Џеп", "Džep"),
    ("Ђорђе, ћирилица, чаша, жена, шума", "Đorđe, ćirilica, čaša, žena, šuma"), ("PDF {name} %1", "PDF {name} %1"),
])
def test_serbian_latin(cyr, lat):
    assert languages.serbian_latin(cyr) == lat


def test_transliterated_catalog_is_complete_and_latin():
    cyr, lat = i18n._catalog("sr"), i18n._catalog("sr_latn")
    assert set(cyr[0]) == set(lat[0]) and set(cyr[1]) == set(lat[1])
    texts = [*lat[0].values(), *(f for forms in lat[1].values() for f in forms),
             *i18n.extras("sr_latn")["QT"].values(), *i18n.key_names("sr_latn").values()]
    assert not any(re.search("[а-яёђјљњћџ]", t, re.I) for t in texts)


# ==========================================================================
# Pliki języków
# ==========================================================================

@pytest.mark.parametrize("code", OWN)
def test_own_qt_texts_and_keys(code):
    extras = i18n.extras(code)
    assert set(extras["QT"]) == set(i18n.extras("fr")["QT"]) and len(extras["QT"]) > 25
    for source, text in extras["QT"].items():
        assert text.strip() == text and text
        if "&" not in source:
            assert "&" not in text, (code, source, text)
    assert set(extras["KEYS"]) <= {"Ctrl", "Shift", "Alt", "Del", "Enter", "Esc", "Space", "Home", "End", "Backspace"}
    assert all(v.strip() and "+" not in v for v in extras["KEYS"].values())


@pytest.mark.parametrize("code", list(i18n.LANGUAGES))
def test_qt_speaks_every_language(app, restore, code):
    from PySide6.QtCore import QCoreApplication, QLocale

    from spinacz import qtlang
    i18n.set_language(code)
    qtlang.apply_qt_language(app)
    cancel, undo = (QCoreApplication.translate(c, s) for c, s in
                    (("QPlatformTheme", "Cancel"), ("QWidgetTextControl", "&Undo")))
    if code == "en":
        assert (cancel, undo) == ("Cancel", "&Undo")
    else:
        assert cancel != "Cancel" and undo != "&Undo"
    own = i18n.extras(code)["QT"]
    if own:
        assert cancel == own["Cancel"]
    assert QLocale() == QLocale(languages.TABLE[code].qt) and QLocale().language() != QLocale.C
    # bez plików obcego języka (kaszubski pożycza z polskiego tylko zapis liczb)
    if code == "csb":
        assert QCoreApplication.translate("QFileDialog", "Directory") == "Directory"


def test_fonts_have_all_letters(app):
    """Napisy każdego języka bez pustych prostokątów: Segoe UI ma wszystkie potrzebne znaki."""
    from PySide6.QtGui import QFontDatabase, QRawFont

    if not any(f.startswith("Segoe UI") for f in QFontDatabase.families()):
        pytest.skip("brak Segoe UI")
    path = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts", "segoeui.ttf")
    font = QRawFont(path, 12)
    missing = {}
    for code in i18n.LANGUAGES:
        messages, plurals = i18n._catalog(code)
        text = "".join([languages.TABLE[code].native, *messages.values(), *(f for v in plurals.values() for f in v),
                        *i18n.extras(code)["QT"].values(), *i18n.key_names(code).values()])
        bad = {c for c in text if c.isprintable() and not font.supportsCharacter(ord(c)) and c not in SYMBOLS}
        if bad:
            missing[code] = sorted(bad)
    assert not missing


# ==========================================================================
# Panel wyboru języka
# ==========================================================================

@pytest.fixture
def popup(app, restore):
    from PySide6.QtWidgets import QPushButton

    from spinacz import theme
    from spinacz.language_popup import LanguagePopup
    i18n.set_language("pl")
    button = QPushButton("PL")
    button.show()
    p = LanguagePopup(theme.LIGHT)
    p._system = ["pl-PL", "cs-CZ", "zh-CN"]
    p.open_below(button, theme.LIGHT)
    yield p
    p.close()
    button.close()


def test_popup_lists_suggested_then_all(popup):
    codes = popup.codes()
    assert codes[:3] == ["pl", "cs", "en"] and codes[3:] == list(i18n.LANGUAGES)
    assert popup.search.hasFocus() or popup.isVisible()
    assert popup.list.currentItem().text() == "Polski"
    rows = [popup.list.item(i).text() for i in range(popup.list.count())]
    assert rows[0] == "Proponowane" and rows[4] == "Wszystkie języki"


@pytest.mark.parametrize("needle, first", [
    ("norw", "nb"), ("cestina", "cs"), ("ČEŠ", "cs"), ("serb", "sr"), ("łużyc", "dsb"), ("luzyc", "dsb"), ("укр", "uk"),
    ("ελλ", "el"), ("german", "de"), ("walijski", "cy"), ("sr", "sr"),
])
def test_popup_search(popup, needle, first):
    popup.search.setText(needle)
    codes = popup.codes()
    assert codes and (codes[0] == first or first in codes[:3]) and len(codes) < 12
    assert popup.list.currentRow() == 0


def test_popup_nothing_found_and_back(popup):
    popup.search.setText("xyz123")
    assert popup.codes() == [] and popup.empty.isVisible() and not popup.list.isVisible()
    popup.search.setText("")
    assert len(popup.codes()) == 3 + len(i18n.LANGUAGES) and popup.list.isVisible()


def test_popup_keyboard(popup, app):
    from PySide6.QtCore import QEvent, Qt
    from PySide6.QtGui import QKeyEvent

    got = []
    popup.chosen.connect(got.append)

    def press(key):
        app.sendEvent(popup.search, QKeyEvent(QEvent.KeyPress, key, Qt.NoModifier))

    press(Qt.Key_Up)                                      # nagłówka nie da się zaznaczyć
    assert popup.list.currentItem().text() == "Polski"
    for _ in range(3):
        press(Qt.Key_Down)
    assert popup.list.currentItem().text() == next(iter(i18n.LANGUAGES.values()))     # nagłówek pominięty
    press(Qt.Key_Up)
    assert popup.list.currentItem().text() == "English"
    press(Qt.Key_PageDown)
    press(Qt.Key_PageUp)
    press(Qt.Key_Up)
    press(Qt.Key_Return)
    assert got and got[0] in i18n.LANGUAGES and not popup.isVisible()


def test_popup_click(popup):
    got = []
    popup.chosen.connect(got.append)
    popup.search.setText("maltański")
    popup.list.itemClicked.emit(popup.list.item(0))
    assert got == ["mt"] and not popup.isVisible()


def test_second_name():
    from spinacz.language_popup import second_name
    assert second_name("cs", "pl") == "czeski" and second_name("cs", "en") == "Czech"
    assert second_name("pl", "pl") == "" and second_name("en", "en") == "" and second_name("pl", "de") == "Polish"


# ==========================================================================
# Instalator
# ==========================================================================

def test_installer_files_are_current():
    for path, text in gen.outputs().items():
        assert gen.read(path) == text, f"nieaktualny {path} – tools/gen_installer_langs.py"


def _isl(code):
    path = os.path.join(gen.FOLDER, code + ".isl")
    with open(path, "rb") as fh:
        data = fh.read()
    assert data.startswith(b"\xef\xbb\xbf") and b"\r\n" in data and b"\n" not in data.replace(b"\r\n", b""), code
    out, section = {}, None
    for line in data.decode("utf-8-sig").split("\r\n"):
        if re.fullmatch(r"\[\w+\]", line):
            section = out.setdefault(line[1:-1], {})
        elif line and not line.startswith(";"):
            key, eq, value = line.partition("=")
            assert eq and value.strip() and key not in section, (code, line)
            section[key] = value
    return out


def _fields(text):
    return sorted(re.findall(r"%[1-9]|\[name(?:/ver)?\]", text))


ENGLISH = _isl("en")["CustomMessages"]


@pytest.mark.parametrize("code", list(i18n.LANGUAGES))
def test_installer_texts(code):
    data = _isl(code)
    lang = languages.TABLE[code]
    assert data["LangOptions"] == {"LanguageName": lang.native, "LanguageID": f"${lang.langid:04X}",
                                   "LanguageCodePage": "0"}
    own = {k: v for k, v in data["CustomMessages"].items() if k in ENGLISH}
    assert list(own) == list(ENGLISH)
    for key, text in own.items():
        assert _fields(text) == _fields(ENGLISH[key]), (code, key)
        assert "{" not in text and ("%" not in re.sub(r"%[1-9]", "", text)), (code, key)
    # okno wyboru języka: języki bez pliku w Inno Setup mają tu wszystkie komunikaty kreatora
    assert ("Messages" in data) == (not lang.inno)
    if not lang.inno:
        reference = _isl("el")["Messages"]
        assert set(data["Messages"]) == set(reference) and len(reference) > 180
        assert {"CreateDesktopIcon", "AdditionalIcons", "LaunchProgram"} <= set(data["CustomMessages"])


INNO = next((p for p in (r"D:\PROGRAMY\Inno Setup 6", r"C:\Program Files (x86)\Inno Setup 6") if os.path.isdir(p)), None)


@pytest.mark.skipif(INNO is None, reason="brak Inno Setup")
def test_installer_messages_match_inno():
    cfg = configparser.RawConfigParser(strict=False, delimiters=("=",), comment_prefixes=(";",), interpolation=None)
    cfg.optionxform = str
    with open(os.path.join(INNO, "Default.isl"), encoding="utf-8-sig") as fh:
        cfg.read_file(fh)
    default = dict(cfg["Messages"])
    for code, lang in languages.TABLE.items():
        if lang.inno:
            name = "Default.isl" if lang.inno == "Default" else rf"Languages\{lang.inno}.isl"
            assert os.path.isfile(os.path.join(INNO, name)), code
            continue
        for key, text in _isl(code)["Messages"].items():
            assert key in default, (code, key)
            assert _fields(text) == _fields(default[key]) or set(_fields(text)) == set(_fields(default[key])), (code, key)
