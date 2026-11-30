"""Testy warstwy tłumaczeń w silniku: wzorce nazw części, słowa „koniec” w zakresach,
język komunikatów błędów i ponowne tłumaczenie historii cofania."""
import os
import sys

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from spinacz import i18n, pdfcore  # noqa: E402
from spinacz.i18n import Lazy  # noqa: E402
from spinacz.pdfcore import PageItem, RangeError  # noqa: E402

# mały katalog „angielski” tylko na czas testu
EN_MESSAGES = {
    "Strona {page} nie istnieje (dostępne 1–{n}).": "Page {page} does not exist (available 1–{n}).",
    "Nie znaleziono pliku „{path}”.": "File “{path}” was not found.",
    "Wzorzec nazwy może zawierać tylko pola {name_field}, {nr_field}, {from_field} i {to_field}.":
        "The name pattern can only contain the fields {name_field}, {nr_field}, {from_field} and {to_field}.",
    ("rozmiar pliku", "{size} MB"): "{size} MB",
    ("domyślna nazwa pliku", "dokument"): "document",
    "Obróć strony": "Rotate pages",
    "Strona {n} · {file}, s. {page}": "Page {n} · {file}, p. {page}",
    "obrót w prawo": "rotated right",
    "Strona {n}": "Page {n}",
}
EN_PLURALS = {
    "Usuń {n} stronę": ("Delete {n} page", "Delete {n} pages"),
}


@pytest.fixture
def lang(monkeypatch):
    """Podmienia katalog angielski i przywraca polski (oraz zmienną środowiskową) po teście."""
    monkeypatch.setitem(i18n._catalogs, "en", (dict(EN_MESSAGES), dict(EN_PLURALS)))
    monkeypatch.setenv(i18n.ENV_VAR, "pl")
    i18n.set_language("pl")
    yield i18n.set_language
    i18n.set_language("pl")


# --------------------------------------------------------------------------
# Wzorce nazw części
# --------------------------------------------------------------------------

def test_split_names_polish_fields():
    assert pdfcore.split_names("{nazwa}_{nr}", "raport", [[0], [1, 2]]) == ["raport_01.pdf", "raport_02.pdf"]
    assert pdfcore.split_names("{nazwa}_{od}-{do}", "r", [[0, 1, 2], [3]]) == ["r_1-3.pdf", "r_4-4.pdf"]


def test_split_names_english_fields():
    assert pdfcore.split_names("{name}_{nr}", "report", [[0], [1, 2]]) == ["report_01.pdf", "report_02.pdf"]
    assert pdfcore.split_names("{name}_{from}-{to}", "r", [[0, 1, 2], [3, 4]]) == ["r_1-3.pdf", "r_4-5.pdf"]


def test_split_names_mixed_and_legacy_fields():
    names = pdfcore.split_names("{name}-{od}_{to}_{n}_{nr}", "x", [[0, 1], [2]])
    assert names == ["x-1_2_1_01.pdf", "x-3_3_2_02.pdf"]
    assert pdfcore.split_names("{nazwa}_{from}-{do}", "y", [[4, 5]]) == ["y_5-6.pdf"]


@pytest.mark.parametrize("code", ["pl", "en", "de", "ru"])
def test_split_names_work_in_every_language(lang, code):
    lang(code)
    groups = [[0], [1, 2]]
    assert pdfcore.split_names("{nazwa}_{nr}", "a", groups) == ["a_01.pdf", "a_02.pdf"]
    assert pdfcore.split_names("{name}_{from}-{to}", "a", groups) == ["a_1-1.pdf", "a_2-3.pdf"]
    # pusty wzorzec = domyślny w bieżącym języku – wynik ten sam
    assert pdfcore.split_names("", "a", groups) == ["a_01.pdf", "a_02.pdf"]


def test_default_pattern_follows_language(lang):
    assert i18n.default_pattern() == "{nazwa}_{nr}"
    lang("en")
    assert i18n.default_pattern() == "{name}_{nr}"
    assert i18n.is_default_pattern("{nazwa}_{nr}") and i18n.is_default_pattern("{name}_{nr}")


def test_split_names_errors_name_fields_of_current_language(lang):
    with pytest.raises(RangeError) as e:
        pdfcore.split_names("{nazwa.upper}", "x", [[0]])
    assert "{nazwa}" in str(e.value) and "{od}" in str(e.value) and "{do}" in str(e.value)
    with pytest.raises(RangeError) as e:
        pdfcore.split_names("{nieznane}", "x", [[0]])
    assert "{nazwa}" in str(e.value) and "{ }" in str(e.value)
    lang("en")
    with pytest.raises(RangeError) as e:
        pdfcore.split_names("{name!r}", "x", [[0]])
    assert str(e.value) == "The name pattern can only contain the fields {name}, {nr}, {from} and {to}."
    with pytest.raises(RangeError) as e:          # brak tłumaczenia – tekst źródłowy, ale pola angielskie
        pdfcore.split_names("{name", "x", [[0]])
    assert "{name}" in str(e.value) and "{from}" in str(e.value) and "{nazwa}" not in str(e.value)


def test_pattern_field_tokens():
    assert pdfcore.pattern_field_tokens("pl") == ("{nazwa}", "{nr}", "{od}", "{do}")
    assert pdfcore.pattern_field_tokens("uk") == ("{name}", "{nr}", "{from}", "{to}")


# --------------------------------------------------------------------------
# „Do końca” w zakresach stron
# --------------------------------------------------------------------------

@pytest.mark.parametrize("text", ["5-koniec", "5-end", "5-Ende", "5-fin", "5-fine", "5-конец", "5-кінець",
                                  "5-KONIEC", "5 - Конец", "5–END"])
@pytest.mark.parametrize("code", ["pl", "en", "ru"])
def test_end_words_in_ranges(lang, code, text):
    lang(code)
    assert pdfcore.parse_groups(text, 7) == [[4, 5, 6]]


def test_end_word_alone_and_reversed():
    assert pdfcore.parse_groups("кінець", 4) == [[3]]
    assert pdfcore.parse_groups("Ende-2", 4) == [[3, 2, 1]]
    assert pdfcore.parse_pages("1, 3-end", 5) == [0, 2, 3, 4]


def test_end_word_needs_whole_word():
    with pytest.raises(RangeError):
        pdfcore.parse_groups("5-endx", 7)
    with pytest.raises(RangeError):
        pdfcore.parse_groups("5-конецц", 7)


# --------------------------------------------------------------------------
# Język komunikatów
# --------------------------------------------------------------------------

def test_range_error_follows_language(lang):
    with pytest.raises(RangeError, match="Strona 9 nie istnieje"):
        pdfcore.parse_groups("9", 5)
    lang("en")
    with pytest.raises(RangeError) as e:
        pdfcore.parse_groups("9", 5)
    assert str(e.value) == "Page 9 does not exist (available 1–5)."
    # brak tłumaczenia w katalogu → tekst źródłowy (nie wyjątek)
    with pytest.raises(RangeError, match="Wpisz zakresy"):
        pdfcore.parse_groups("", 5)
    lang("pl")
    with pytest.raises(RangeError, match="Strona 9 nie istnieje"):
        pdfcore.parse_groups("9", 5)


def test_pdf_error_follows_language(lang, tmp_path):
    missing = str(tmp_path / "brak.pdf")
    lang("en")
    with pytest.raises(pdfcore.PdfError) as e:
        pdfcore.open_source(missing, 0)
    assert str(e.value).startswith("File “") and "was not found" in str(e.value)
    lang("pl")
    with pytest.raises(pdfcore.PdfError, match="Nie znaleziono pliku"):
        pdfcore.open_source(missing, 0)


def test_human_size_and_default_file_name(lang):
    assert pdfcore.human_size(1536 * 1024) == "1,5 MB"
    assert pdfcore.human_size(512) == "512 B"
    assert pdfcore.sanitize_filename("...") == "dokument"
    lang("en")
    assert pdfcore.human_size(1536 * 1024) == "1.5 MB"
    assert pdfcore.sanitize_filename("") == "document"
    lang("de")                       # brak w katalogu niemieckim → angielski (z przecinkiem dziesiętnym)
    assert pdfcore.human_size(1536 * 1024) == "1,5 MB"


# --------------------------------------------------------------------------
# Historia cofania i modele (Qt, bez okien)
# --------------------------------------------------------------------------

@pytest.fixture(scope="module")
def qapp():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def test_workspace_retranslate_lazy_labels(qapp, lang):
    from spinacz.models import Workspace

    ws = Workspace()
    a, b, c = PageItem(1, 1, 0), PageItem(2, 1, 1), PageItem(3, 1, 2)
    ws.apply(Lazy("Obróć strony"), items=[a, b, c])
    ws.apply(Lazy.n(2, "Usuń {n} stronę", "Usuń {n} strony", "Usuń {n} stron"), items=[a])
    ws.apply("Zwykły tekst", items=[a, b])
    u = ws.undo
    assert [u.text(i) for i in range(u.count())] == ["Obróć strony", "Usuń 2 strony", "Zwykły tekst"]

    lang("en")
    ws.retranslate()
    assert [u.text(i) for i in range(u.count())] == ["Rotate pages", "Delete 2 pages", "Zwykły tekst"]
    u.undo()
    assert u.undoText() == "Delete 2 pages" and u.redoText() == "Zwykły tekst"

    lang("pl")
    ws.retranslate()
    assert [u.text(i) for i in range(u.count())] == ["Obróć strony", "Usuń 2 strony", "Zwykły tekst"]
    assert u.undoText() == "Usuń 2 strony"


def test_model_tooltips_follow_language(qapp, lang, tmp_path):
    import pymupdf as fitz
    from PySide6.QtCore import Qt

    from spinacz.models import PagesModel, SourcePagesModel, Workspace

    d = fitz.open()
    for _ in range(3):
        d.new_page()
    p = str(tmp_path / "zrodlo.pdf")
    d.save(p)
    d.close()
    src = pdfcore.open_source(p, 0)
    ws = Workspace()
    ws.register(src)
    comp, srcm = PagesModel(ws), SourcePagesModel(ws)
    ws.apply(Lazy("Obróć strony"), items=[PageItem(1, src.sid, 2, rotation=90)], order=[src.sid])
    srcm.set_source(src.sid)
    tip = comp.data(comp.index(0), Qt.ToolTipRole)
    assert tip == "Strona 1 · zrodlo.pdf, s. 3 · obrót w prawo"
    assert srcm.data(srcm.index(2), Qt.ToolTipRole).startswith("Strona 3 · jest już w nowym dokumencie\n")

    changed = []
    comp.dataChanged.connect(lambda *a: changed.append(a))
    lang("en")
    comp.retranslate()
    assert changed
    assert comp.data(comp.index(0), Qt.ToolTipRole) == "Page 1 · zrodlo.pdf, p. 3 · rotated right"
    assert comp.data(comp.index(0), Qt.DisplayRole) == "Page 1"
    # brak tłumaczenia → tekst źródłowy, bez wyjątku
    assert srcm.data(srcm.index(0), Qt.ToolTipRole).startswith("Page 1\n")
    src.close()
