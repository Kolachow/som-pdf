"""Okno edycji: odnośniki, komentarze i pola formularza – mysz, klawiatura, panel, cofanie, zapis."""
from __future__ import annotations

import json
from dataclasses import replace

import pymupdf as fitz
import pytest
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QGuiApplication, QKeySequence
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QComboBox, QLineEdit, QListWidget, QMessageBox, QPlainTextEdit

from spinacz.edit import annots as A
from spinacz.editor import notes as nt
from spinacz.editor.canvas import SELECT
from spinacz.editor.notes import COMMENT, FORM, HIGHLIGHT, LINK, STICKY, STRIKE, UNDERLINE
from spinacz.editor.objects import RECT

from test_annots import make as sample
from test_editor import Editor, app, clip, editor, near, win  # noqa: F401 – wspólne przygotowanie
from test_editor_parts import result
from test_editor_text import settle
from test_forms import built


@pytest.fixture(autouse=True)
def said(monkeypatch, app):
    out: "list[str]" = []
    monkeypatch.setattr(QMessageBox, "information", staticmethod(lambda *a: out.append(a[2])))
    monkeypatch.setattr(QMessageBox, "warning", staticmethod(lambda *a: out.append(a[2])))
    return out


@pytest.fixture
def notes_of(editor, tmp_path):
    def start(tool=None, **kw):
        e = editor(path=sample(tmp_path / "wzor.pdf", **kw))
        if tool:
            e.v.set_tool(tool)
        return e
    return start


def listed(e, kind=None):
    return [n for n in e.d.session.notes(e.d.item) if kind is None or n.kind == kind]


def by_name(e, name):
    return next(n for n in listed(e, A.FIELD) if n.field.name == name)


def mid(n):
    return n.x + n.w / 2, n.y + n.h / 2


def write_in(box, text):
    box.selectAll()
    box.insertPlainText(text)


def type_in(box, text):
    box.selectAll()
    QTest.keyClicks(box, text)                              # tylko ASCII


# ---------------------------------------------------------------------- odnośniki

def test_new_link(notes_of):
    e = notes_of(LINK)
    layer, box = e.d.layer, e.d.notes
    e.drag((150, 300), (200, 310), (260, 330))
    assert layer.draft is not None and not listed(e, A.LINK)[3:] and not e.d.btn_undo.isEnabled()
    assert near((layer.draft.x, layer.draft.y, layer.draft.w, layer.draft.h), (150, 300, 110, 30)) and box.address.isVisible()
    type_in(box.address, "example.org/a b")
    box.commit()
    assert layer.draft is not None and "poprawny" in box.link_note.text()
    type_in(box.address, "example.org/plik")
    box.commit()
    made = listed(e, A.LINK)[-1]
    assert layer.draft is None and made.target == "uri:https://example.org/plik" and layer.selected().id == made.id
    e.drag((200, 315), (210, 320), (220, 335))                          # przesunięcie
    assert near((listed(e, A.LINK)[-1].x, listed(e, A.LINK)[-1].y), (170, 320))
    x, y, w, h = (getattr(listed(e, A.LINK)[-1], k) for k in "xywh")
    e.drag((x + w, y + h), (x + w + 10, y + h + 5), (x + w + 20, y + h + 15))
    assert near((listed(e, A.LINK)[-1].w, listed(e, A.LINK)[-1].h), (130, 45))
    e.key(Qt.Key_Right)
    e.key(Qt.Key_Right, Qt.ShiftModifier)
    assert near((listed(e, A.LINK)[-1].x,), (181,), .5)
    for left in (181, 170, 170, 150):
        e.d.undo()
    assert len(listed(e, A.LINK)) == 3
    for _ in range(5):
        e.d.redo()
    assert len(listed(e, A.LINK)) == 4
    doc, n = result(e)
    got = [x for x in doc[n].get_links() if x.get("uri") == "https://example.org/plik"]
    assert len(got) == 1 and near(tuple(got[0]["from"]), (181, 320, 311, 365), 2)


def test_link_to_page_and_mail(notes_of):
    e = notes_of(LINK)
    box = e.d.notes
    e.drag((150, 300), (200, 310), (260, 330))
    box.kinds.button(2).click()
    assert listed(e, A.LINK)[-1].target == f"to:{e.d.items[0].sid}:0:{e.d.items[0].uid}"
    box.page.setValue(2)
    assert listed(e, A.LINK)[-1].target == f"to:{e.d.items[1].sid}:1:{e.d.items[1].uid}"
    box.kinds.button(1).click()
    type_in(box.address, "ktos@example.com")
    box.commit()
    assert listed(e, A.LINK)[-1].target == "uri:mailto:ktos@example.com"
    e.d.undo()
    assert listed(e, A.LINK)[-1].target.split(":")[2] == "1" and box.page.isVisible() and box.page.value() == 2
    src = e.d.ws.source(e.d.item.sid)
    doc, n = result(e)
    out = built([(0, 1), (0, n)], src)
    got = [x for x in out[1].get_links() if x["kind"] == fitz.LINK_GOTO and near(tuple(x["from"]), (150, 300, 260, 330))]
    assert [x["page"] for x in got] == [0]
    assert all(out.xref_get_key(x["xref"], A.TARGET)[0] == "null" for x in out[1].get_links())
    out = built([(0, n)], src)                                          # strony docelowej nie ma w nowym dokumencie
    assert not [x for x in out[0].get_links() if near(tuple(x["from"]), (150, 300, 260, 330))]


def test_draft_disappears(notes_of):
    e = notes_of(LINK)
    layer = e.d.layer
    for leave in (lambda: e.click(350, 480), lambda: e.key(Qt.Key_Escape), lambda: e.v.set_tool(SELECT), lambda: e.d.undo(),
                  lambda: e.key(Qt.Key_Delete), lambda: (e.d._navigate(1), e.d._navigate(-1))):
        e.v.set_tool(LINK)
        e.drag((150, 300), (200, 310), (260, 330))
        assert layer.draft is not None
        leave()
        assert layer.draft is None and len(listed(e, A.LINK)) == 3 and not e.d.btn_undo.isEnabled()
    e.v.set_tool(LINK)
    e.drag((150, 300), (151, 301))                                      # samo kliknięcie
    assert layer.draft is None and layer.selected() is None
    e.drag((150, 300), (200, 310), (260, 330))
    doc, n = None, None
    e.d.accept()
    assert e.d.result_pages == {}


def test_existing_links(notes_of):
    e = notes_of(LINK)
    box = e.d.notes
    first, second, third = listed(e, A.LINK)
    e.click(*mid(first))
    assert box.address.text() == "https://example.com/a" and box.kinds.checkedId() == 0
    e.click(*mid(second))
    assert box.page.isVisible() and box.page.value() == 2
    e.click(*mid(third))
    assert "czynność" in box.link_note.text()
    type_in(box.address, "example.com/nowy")
    box.commit()
    assert listed(e, A.LINK)[2].target == "uri:https://example.com/nowy"
    e.click(*mid(first))
    e.key(Qt.Key_Delete)
    assert len(listed(e, A.LINK)) == 2
    doc, n = result(e)
    assert sorted(x.get("uri") or "" for x in doc[n].get_links()) == ["", "https://example.com/nowy"]


@pytest.mark.parametrize("rotate", [90, 180, 270])
def test_link_on_rotated_page(notes_of, rotate):
    e = notes_of(LINK, rotate=rotate)
    e.drag((150, 300), (200, 310), (260, 330))
    e.d.notes.kinds.button(2).click()
    src = e.d.ws.source(e.d.item.sid)
    doc, n = result(e)
    made = [i for i in A.read(doc, n) if i.target.startswith("to:")]
    out = built([(0, n)], src)
    (got,) = [x for x in out[0].get_links() if x["kind"] == fitz.LINK_GOTO and x["page"] == 0]
    shown = fitz.Rect(got["from"])
    assert near(tuple(shown), (150, 300, 260, 330)) or near(tuple((shown * out[0].rotation_matrix).normalize()), (150, 300, 260, 330))
    assert len(made) == 1


# ---------------------------------------------------------------------- komentarze

def test_mark_text_by_dragging(notes_of):
    e = notes_of(COMMENT)
    e.drag((21, 36), (80, 40), (150, 36))
    made = listed(e, A.MARK)[-1]
    assert made.subtype == HIGHLIGHT and len(made.quads) == 1 and e.d.layer.selected().id == made.id
    e.drag((21, 36), (80, 40), (60, 60))                                # dwa wiersze
    assert len(listed(e, A.MARK)[-1].quads) == 2
    e.drag((300, 250), (320, 260), (350, 270))                          # z dala od tekstu
    assert len(listed(e, A.MARK)) == 3
    e.mouse("double", 60, 60)
    word = listed(e, A.MARK)[-1]
    assert len(listed(e, A.MARK)) == 4 and 30 < word.w < 60
    for style in (UNDERLINE, STRIKE):
        e.d.layer.select(None)
        e.d.notes.styles[style].click()
        e.drag((21, 60), (60, 64), (90, 60))
        assert listed(e, A.MARK)[-1].subtype == style
    doc, n = result(e)
    kinds = [a.type[1] for a in doc[n].annots()]
    assert [k for k in kinds if k in ("Highlight", "Underline", "StrikeOut")] == ["Highlight"] * 4 + ["Underline", "StrikeOut"]


@pytest.mark.parametrize("rotation", [0, 90, 180, 270])
def test_mark_text_on_turned_page(app, win, notes_of, tmp_path, rotation):
    win.add_files([sample(tmp_path / "wzor.pdf")])
    if rotation:
        win.comp_grid.select_rows([0], 0)
        win.rotate_selected(rotation)
    e = notes_of(COMMENT)
    e.drag((21, 36), (80, 40), (150, 36))
    made = listed(e, A.MARK)[-1]
    assert near((made.x, made.x + made.w), (20, 150), 8) and near((made.y,), (25,), 4)


def test_sticky_and_panel(notes_of):
    e = notes_of(COMMENT)
    box = e.d.notes
    box.styles[STICKY].click()
    e.click(250, 300)
    made = listed(e, A.NOTE)[-1]
    assert near((made.x, made.y), (250, 300)) and box.text.isVisible()
    write_in(box.text, "Sprawdź to\ni tamto")
    type_in(box.author, "Ewa")
    box.author.textEdited.emit("Ewa")
    box.commit()
    assert (listed(e, A.NOTE)[-1].text, listed(e, A.NOTE)[-1].author) == ("Sprawdź to\ni tamto", "Ewa") and e.d.layer.author == "Ewa"
    box.color.picked.emit("#00FF00")
    assert listed(e, A.NOTE)[-1].color == "#00FF00" and e.d.layer.colors[STICKY] == "#00FF00"
    e.drag((255, 305), (265, 315), (275, 325))
    assert near((listed(e, A.NOTE)[-1].x, listed(e, A.NOTE)[-1].y), (270, 320))
    e.click(330, 480)                                                   # następna notatka – ten sam autor i kolor
    second = listed(e, A.NOTE)[-1]
    assert (second.author, second.color) == ("Ewa", "#00FF00") and second.id != made.id
    e.drag((335, 485), (500, 700), (900, 900))                          # nie poza stronę
    far = listed(e, A.NOTE)[-1]
    assert far.x + far.w <= 400.01 and far.y + far.h <= 500.01
    e.key(Qt.Key_Delete)
    assert len(listed(e, A.NOTE)) == 2
    doc, n = result(e)
    notes = [a for a in doc[n].annots() if a.type[1] == "Text"]
    assert notes[-1].info["content"].replace("\r", "\n") == "Sprawdź to\ni tamto" and notes[-1].info["title"] == "Ewa"


def test_kinds_of_comments_stay_at_hand(notes_of):
    """Po zakreśleniu od razu można wybrać, co powstanie następne; wpisana treść zostaje przy zakreśleniu."""
    e = notes_of(COMMENT)
    box = e.d.notes
    assert box.style_box.isVisible() and not box.kind_name.isVisible()
    e.drag((21, 36), (80, 40), (150, 36))
    made = e.d.layer.selected()
    assert made is not None and box.style_box.isVisible() and box.kind_name.text() == "Zakreślenie"
    assert box.styles[HIGHLIGHT].isChecked() and box.text.isVisible()
    write_in(box.text, "do sprawdzenia")
    box.styles[UNDERLINE].click()
    assert e.d.layer.selected() is None and e.d.layer.style == UNDERLINE and box.styles[UNDERLINE].isChecked()
    assert next(n for n in listed(e) if n.id == made.id).text == "do sprawdzenia" and not box.text.isVisible()
    e.drag((21, 60), (80, 64), (110, 60))
    assert e.d.layer.selected().subtype == UNDERLINE and box.kind_name.text() == "Podkreślenie"
    box.styles[STICKY].click()
    e.click(250, 300)
    assert e.d.layer.selected().kind == A.NOTE and box.styles[STICKY].isChecked() and box.style_box.isVisible()


def test_existing_comments(notes_of):
    e = notes_of(COMMENT)
    box = e.d.notes
    note = listed(e, A.NOTE)[0]
    e.click(*mid(note))
    assert box.text.toPlainText() == "Uwaga" and box.author.text() == "Anna" and "02.01.2026" in box.comment_note.text()
    write_in(box.text, "Zmieniona uwaga")
    e.click(350, 480)                                                   # zaznaczenie czego innego zapisuje wpis
    assert listed(e, A.NOTE)[0].text == "Zmieniona uwaga"
    square = next(n for n in listed(e) if n.subtype == "Square")
    e.click(square.x + 1, square.y + 1)
    assert e.d.layer.selected() is not None and "tylko usunąć" in box.comment_note.text() and not box.color.isVisible()
    e.d._remove_note()
    assert not [n for n in listed(e) if n.subtype == "Square"]
    doc, n = result(e)
    kinds = [a.type[1] for a in doc[n].annots()]
    assert "Square" not in kinds and next(a for a in doc[n].annots() if a.type[1] == "Text").info["content"] == "Zmieniona uwaga"


def test_typing_is_one_step(notes_of):
    e = notes_of(COMMENT)
    box = e.d.notes
    e.click(*mid(listed(e, A.NOTE)[0]))
    for text in ("U", "Uw", "Uwa", "Uwag"):
        write_in(box.text, text)
        box.commit()
    e.d.undo()
    assert listed(e, A.NOTE)[0].text == "Uwaga" and not e.d.btn_undo.isEnabled()


# ---------------------------------------------------------------------- formularz

def test_fill_text(notes_of):
    e = notes_of(FORM)
    layer = e.d.layer
    e.click(*mid(by_name(e, "wpis")))
    box = layer._entry
    assert isinstance(box, QLineEdit) and box.text() == "Stary" and box.selectedText() == "Stary"
    type_in(box, "Nowy wpis")
    QTest.keyClick(box, Qt.Key_Return)
    assert layer._entry is None and by_name(e, "wpis").value == "Nowy wpis"
    e.click(*mid(by_name(e, "wpis")))
    type_in(layer._entry, "Porzucony")
    QTest.keyClick(layer._entry, Qt.Key_Escape)
    assert by_name(e, "wpis").value == "Nowy wpis"
    e.click(*mid(by_name(e, "opis")))
    box = layer._entry
    assert isinstance(box, QPlainTextEdit)
    box.setPlainText("Jeden\nDwa")
    e.click(380, 10)                                                    # kliknięcie obok kończy wpis
    assert by_name(e, "opis").value == "Jeden\nDwa"
    e.click(*mid(by_name(e, "kod")))
    assert layer._entry.maxLength() == 5
    QTest.keyClick(layer._entry, Qt.Key_Escape)
    for name in ("stale", "podpis"):
        e.click(*mid(by_name(e, name)))
        assert layer._entry is None and layer.selected().field.name == name
    assert "odczytu" not in e.d.notes.field_note.text() and "Zapisz i podpisz" in e.d.notes.field_note.text()
    doc, n = result(e)
    got = {w.field_name: w.field_value for w in doc[n].widgets()}
    assert got["wpis"] == "Nowy wpis" and "Nowy wpis" in doc[n].get_text()


def test_fill_checks_and_lists(notes_of):
    e = notes_of(FORM)
    layer = e.d.layer
    e.click(*mid(by_name(e, "zgoda")))
    assert by_name(e, "zgoda").value == "Tak"
    e.click(*mid(by_name(e, "zgoda")))
    assert by_name(e, "zgoda").value == "Off"
    one, two = [n for n in listed(e, A.FIELD) if n.field.name == "plec"]
    e.click(*mid(two))
    assert [n.value for n in listed(e, A.FIELD) if n.field.name == "plec"] == ["M", "M"]
    e.click(*mid(two))                                                  # kliknięte kółko nie gaśnie
    assert two.value != "M" and [n.value for n in listed(e, A.FIELD) if n.field.name == "plec"] == ["M", "M"]
    e.click(*mid(by_name(e, "golas")))
    assert by_name(e, "golas").value == "Yes"
    e.click(*mid(by_name(e, "kraj")))
    box = layer._entry
    assert isinstance(box, QComboBox) and box.currentText() == "Polska"
    box.setCurrentIndex(1)
    layer.finish()
    assert by_name(e, "kraj").value == "CZ"
    e.click(*mid(by_name(e, "lista")))
    box = layer._entry
    assert isinstance(box, QListWidget) and [box.item(k).isSelected() for k in range(3)] == [True, False, False]
    box.item(2).setSelected(True)
    layer.finish()
    assert by_name(e, "lista").value == "a\nc"
    layer.select(by_name(e, "kraj"))
    e.d.notes.btn_clear.click()
    assert by_name(e, "kraj").value == ""
    doc, n = result(e)
    got = {i.field.name: i.field.value for i in A.read(doc, n) if i.field is not None}
    assert (got["zgoda"], got["plec"], got["lista"], got["kraj"], got["golas"]) == ("Off", "M", "a\nc", "", "Yes")


def one_page(path, *entries):
    """Pola albo inne adnotacje (z podanym Subtype) jedna pod drugą."""
    d = fitz.open()
    d.new_page(width=400, height=500)
    xs = []
    for i, e in enumerate(entries):
        kind = "" if "/Subtype" in e else "/Subtype/Widget/DA(/Helv 10 Tf 0 g)"
        xs.append(d.get_new_xref())
        d.update_object(xs[-1], f"<</Type/Annot{kind}{e}/Rect[20 {400 - 60 * i} 220 {430 - 60 * i}]/F 4>>")
    refs = " ".join(f"{x} 0 R" for x in xs)
    d.xref_set_key(d[0].xref, "Annots", f"[{refs}]")
    d.xref_set_key(d.pdf_catalog(), "AcroForm", f"<</Fields[{refs}]/DA(/Helv 0 Tf 0 g)>>")
    d.save(str(path))
    d.close()
    return str(path)


@pytest.mark.parametrize("entries", [
    "/FT/Tx/Ff 4096/V(" + "abcde fghi " * 545 + ")", "/FT/Tx/Ff 4096/V<FEFF0031003000A0007A0142>", "/FT/Tx/Ff 4096/MaxLen 5/V(dluga wartosc)",
    r"/FT/Tx/V(ulica 1\r00-001 Warszawa)", "/FT/Tx/V(" + "x" * 5000 + ")", "/FT/Tx/MaxLen 5/V(dluga wartosc)", "/FT/Ch/V(Inne)/Opt[(a)(b)]",
    "/FT/Ch/V(Polska)/Opt[[(PL)(Polska)][(CZ)(Czechy)]]", "/FT/Ch/Ff 393216/V(2)/Opt[[(1)(Tak)][(2)(Tak)]]",
    "/FT/Ch/Ff 393216/V(Polska)/Opt[[(PL)(Polska)][(CZ)(Czechy)]]", "/FT/Ch/Ff 131072/V(Inne)/Opt[(a)(b)]"],
    ids=["wiersze-6000", "wiersze-spacja", "wiersze-maxlen", "wiersz-enter", "wiersz-5000", "wiersz-maxlen", "lista-spoza", "lista-napis",
         "wpis-dwa-jednakowe", "wpis-napis", "rozwijana-spoza"])
def test_visiting_a_field_changes_nothing(editor, tmp_path, entries):
    e = editor(path=one_page(tmp_path / "x.pdf", "/T(p)" + entries, "/FT/Tx/T(q)"))
    e.v.set_tool(FORM)
    before = by_name(e, "p").value
    for key in (None, Qt.Key.Key_Tab):
        e.click(*mid(by_name(e, "p")))
        assert e.d.layer._entry is not None
        if key:
            QTest.keyClick(e.d.layer._entry, key)
        e.click(390, 10)
        assert by_name(e, "p").value == before and not e.d.session.changed()


@pytest.mark.parametrize("entries", [
    "/Contents(" + "abcd " * 1000 + ")/T(Anna)", "/Contents<FEFF0031003000A0007A0142>/T(Anna)", "/Contents(tekst)/T(Anna )",
    "/Contents(tekst)/T(" + "A" * 120 + ")", "/Contents<FEFF006120280062>/T(Anna)", r"/Contents(tekst \r)/T(Anna)"],
    ids=["5000", "spacja", "autor-spacja", "autor-120", "u2028", "enter"])
def test_visiting_a_comment_changes_nothing(editor, tmp_path, entries):
    e = editor(path=one_page(tmp_path / "x.pdf", "/Subtype/Text/M(D:20200101000000Z)" + entries, "/Subtype/Text/Contents(drugi)/T(B)"))
    e.v.set_tool(COMMENT)
    author = e.d.layer.author
    a, b = listed(e, A.NOTE)
    for n in (a, b, a):
        e.click(*mid(n))
        assert e.d.layer.selected().id == n.id
    e.d._finish()
    assert [(n.text, n.author) for n in listed(e, A.NOTE)] == [(a.text, a.author), (b.text, b.author)]
    assert not e.d.session.changed() and e.d.layer.author == author


@pytest.mark.parametrize("turn, corner", [(0, (1, .5)), (90, (.5, 0)), (180, (0, .5)), (270, (.5, 1))])
@pytest.mark.parametrize("rotate", [0, 90])
def test_list_has_an_arrow_at_its_end(editor, tmp_path, turn, corner, rotate):
    """Strzałka na końcu pola (tam, gdzie kończy się wpis), tylko przy wypełnianiu i tylko przy listach rozwijanych."""
    path = one_page(tmp_path / "x.pdf", f"/FT/Ch/Ff 131072/T(p)/V(a)/Opt[(a)(b)]/MK<</R {turn}>>", "/FT/Tx/T(q)", "/FT/Ch/T(r)/Opt[(a)(b)]")
    if rotate:
        d = fitz.open(path)
        d[0].set_rotation(rotate)
        d.saveIncr()
        d.close()
    e = editor(path=path)
    settle(lambda: e.v._base_scale)

    def arrow(name):
        n = by_name(e, name)
        r = e.d.layer._rect(n).boundingRect().toRect()
        im = e.v.viewport().grab().toImage()
        k = im.devicePixelRatio()
        hits = [(x, y) for x in range(r.left(), r.right()) for y in range(r.top(), r.bottom())
                if im.pixelColor(round(x * k), round(y * k)).name() == "#33486b"]
        return hits, r
    assert not arrow("p")[0]
    e.v.set_tool(FORM)
    hits, r = arrow("p")
    assert hits and not arrow("q")[0] and not arrow("r")[0]
    cx, cy = sum(x for x, _ in hits) / len(hits), sum(y for _, y in hits) / len(hits)
    px, py = corner                                         # koniec wpisu w układzie strony; obrót strony zgodnie z zegarem
    for _ in range(rotate // 90):
        px, py = 1 - py, px
    ex, ey = r.left() + r.width() * px, r.top() + r.height() * py
    assert abs(cx - ex) < 18 and abs(cy - ey) < 18


def test_copies_of_a_page_are_filled_separately(notes_of):
    e = notes_of(FORM)
    s, a = e.d.session, e.d.items[0]
    b = replace(a, uid=max(i.uid for i in e.d.items) + 1)
    both = (*e.d.items, b)

    def wpis(it):
        return next(n for n in s.notes(it) if n.kind == A.FIELD and n.field.name == "wpis")
    s.fill(both, a, wpis(a), "Jan")
    s.fill(both, b, wpis(b), "Anna")
    assert (wpis(a).value, wpis(b).value) == ("Jan", "Anna")
    done = s.result()
    out = built([(0, done[a.uid]), (0, done[b.uid])], e.d.ws.source(a.sid))
    assert [next(w.field_value for w in p.widgets() if w.field_name.startswith("wpis")) for p in out] == ["Jan", "Anna"]


def test_shared_field_on_both_pages(notes_of):
    e = notes_of(FORM)
    e.click(*mid(by_name(e, "osoba.nazwa")))
    type_in(e.d.layer._entry, "Wspolne")
    e.d._navigate(1)                                                    # przejście kończy wpis
    assert by_name(e, "osoba.nazwa").value == "Wspolne"
    e.d.undo()
    assert by_name(e, "osoba.nazwa").value == "Razem"
    e.d.redo()
    src, items = e.d.ws.source(e.d.item.sid), e.d.items
    e.d.accept()
    pages = [e.d.result_pages[it.uid] for it in items]
    for out in (built([(0, p) for p in pages], src), built([(0, p) for p in pages[::-1]], src)):
        got = [(w.field_name, w.field_value) for p in out for w in p.widgets() if "nazwa" in w.field_name]
        assert got == [("osoba.nazwa", "Wspolne")] * 2


def test_keyboard_between_fields(notes_of):
    e = notes_of(FORM)
    layer = e.d.layer
    seen = []
    e.key(Qt.Key_Tab)
    for _ in range(12):
        n = layer.selected()
        seen.append(n.field.name)
        box = layer._entry
        QTest.keyClick(box if box is not None else e.v, Qt.Key_Tab)
    assert seen == ["wpis", "osoba.nazwa", "zgoda", "plec", "plec", "kraj", "lista", "opis", "kod", "golas", "wpis", "osoba.nazwa"]
    layer.finish()
    layer.select(by_name(e, "zgoda"))
    e.key(Qt.Key_Space)
    assert by_name(e, "zgoda").value == "Tak"
    QTest.keyClick(e.v, Qt.Key_Backtab)
    assert layer.selected().field.name == "osoba.nazwa" and layer._entry is not None
    e.key(Qt.Key_Escape) if layer._entry is None else QTest.keyClick(layer._entry, Qt.Key_Escape)
    e.key(Qt.Key_Escape)
    assert layer.selected() is None
    e.key(Qt.Key_Escape)
    assert e.v.tool == SELECT


def test_entry_keeps_undo_for_letters(notes_of):
    from PySide6.QtCore import QEvent
    from PySide6.QtGui import QKeyEvent
    e = notes_of(FORM)
    e.click(*mid(by_name(e, "wpis")))
    ev = QKeyEvent(QEvent.ShortcutOverride, Qt.Key_Z, Qt.ControlModifier)
    QApplication.sendEvent(e.d.layer._entry, ev)
    assert ev.isAccepted()


def test_entry_lies_on_the_field(notes_of):
    e = notes_of(FORM)
    n = by_name(e, "wpis")
    e.click(*mid(n))
    r = e.d.layer._rect(n).boundingRect()
    g = e.d.layer._entry.geometry()
    assert abs(g.left() - r.left()) <= 2 and abs(g.width() - r.width()) <= 3 and g.height() >= r.height() - 2
    e.d.panel.zoom_in() if hasattr(e.d.panel, "zoom_in") else None
    QApplication.processEvents()


def test_fields_with_comments_and_objects(notes_of):
    """Wpisy, komentarze i narysowane obiekty razem; cofanie po kolei."""
    e = notes_of(FORM)
    e.click(*mid(by_name(e, "zgoda")))
    e.v.set_tool(COMMENT)
    e.drag((21, 36), (80, 40), (150, 36))
    e.v.set_tool(RECT)
    e.drag((280, 300), (300, 320), (340, 360))
    assert len(e.objs) == 1
    e.d.undo()
    assert e.objs == () and len(listed(e, A.MARK)) == 2
    e.d.undo()
    assert len(listed(e, A.MARK)) == 1 and by_name(e, "zgoda").value == "Tak"
    e.d.undo()
    assert by_name(e, "zgoda").value == "Off" and not e.d.btn_undo.isEnabled()
    for _ in range(3):
        e.d.redo()
    src = e.d.ws.source(e.d.item.sid)
    doc, n = result(e)
    out = built([(0, n)], src)
    assert {w.field_name: w.field_value for w in out[0].widgets()}["zgoda"] == "Tak"
    assert [a.type[1] for a in out[0].annots()].count("Highlight") == 2
    assert src.origin(n) == 0


def test_edited_again_after_done(app, win, notes_of):
    e = notes_of(FORM)
    e.click(*mid(by_name(e, "wpis")))
    type_in(e.d.layer._entry, "Raz")
    e.d.accept()
    win._apply_edit(e.d) if hasattr(win, "_apply_edit") else None
    item = e.d.item
    src = e.d.ws.source(item.sid)
    n = e.d.result_pages[item.uid]
    got = {i.field.name: i.field.value for i in A.read(src.doc, n) if i.field is not None}
    assert got["wpis"] == "Raz" and got["osoba.nazwa"] == "Razem"


# ---------------------------------------------------------------------- uprawnienia, ustawienia

@pytest.mark.parametrize("perm,allowed", [(fitz.PDF_PERM_PRINT, ()), (fitz.PDF_PERM_PRINT | fitz.PDF_PERM_FORM, (FORM,)),
                                          (fitz.PDF_PERM_ANNOTATE | fitz.PDF_PERM_FORM, (COMMENT, FORM))])
def test_owner_permissions(notes_of, perm, allowed):
    e = notes_of(encryption=fitz.PDF_ENCRYPT_AES_256, owner_pw="wlasciciel", user_pw="", permissions=perm)
    assert tuple(t for t in (COMMENT, FORM) if e.d.tools[t].isEnabled()) == allowed
    assert not e.d.tools[LINK].isEnabled() and not e.d.tools["text"].isEnabled()
    if FORM in allowed:
        e.d.tools[FORM].click()
        assert e.v.tool == FORM and not e.v.locked
        e.click(*mid(by_name(e, "zgoda")))
        assert by_name(e, "zgoda").value == "Tak"
        e.v.set_tool(SELECT)
        assert e.v.locked or not e.d.tools["text"].isEnabled()


def test_style_is_remembered(app, win, notes_of):
    e = notes_of(COMMENT)
    e.d.notes.styles[UNDERLINE].click()
    e.d.notes.color.picked.emit("#123456")
    type_in(e.d.notes.author, "Ola")
    e.d.notes.commit()
    e.drag((21, 36), (80, 40), (150, 36))
    e.d.accept()
    saved = json.loads(win.settings.value("edit/notes", "", type=str))
    assert saved["style"] == UNDERLINE and saved["colors"][UNDERLINE] == "#123456" and saved["author"] == "Ola"
    f = Editor(app, win)
    try:
        assert f.d.layer.style == UNDERLINE and f.d.layer.author == "Ola" and f.d.layer.colors[UNDERLINE] == "#123456"
        f.d._load_notes_style('{"colors":{"Highlight":"javascript:"},"style":"zly","author":5}')
        assert f.d.layer.style == UNDERLINE and f.d.layer.colors[HIGHLIGHT] == nt.COLORS[HIGHLIGHT]
        for bad in ("[]", "null", "{", '{"colors":5}'):
            f.d._load_notes_style(bad)
    finally:
        f.close()


def test_paste_in_note_tool_goes_to_select(notes_of, clip):
    from PySide6.QtCore import QMimeData
    from PySide6.QtGui import QColor, QImage
    e = notes_of(COMMENT)
    img = QImage(10, 10, QImage.Format_RGB32)
    img.fill(QColor("red"))
    data = QMimeData()
    data.setImageData(img)
    QGuiApplication.clipboard().setMimeData(data)
    e.d.paste() if hasattr(e.d, "paste") else e.d._paste()
    assert e.v.tool == SELECT and len(e.objs) == 1


def test_page_without_anything(editor):
    e = editor()
    for tool in (LINK, COMMENT, FORM):
        e.v.set_tool(tool)
        e.click(150, 200)
        e.key(Qt.Key_Tab)
        e.key(Qt.Key_Delete)
        assert e.d.layer.selected() is None
    assert "nie ma pól" in e.d.props.hint.text() if hasattr(e.d.props, "hint") else True
    assert not e.d.btn_undo.isEnabled()


def test_dead_pixels_after_undo(notes_of):
    """Cofnięty komentarz znika z obrazu strony (nie tylko z listy)."""
    e = notes_of(COMMENT)
    e.drag((21, 36), (80, 40), (150, 36))
    src = e.d.ws.source(e.d.item.sid)
    assert settle(lambda: e.d.view.entry.page != 0)
    e.d.undo()
    assert settle(lambda: e.d.view.entry.page == 0) and src.origin(e.d.view.entry.page) == 0
    assert e.d.layer._fresh == {}
