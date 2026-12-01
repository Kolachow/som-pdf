"""Okno „Zapisz i podpisz” i podpis z głównego okna."""
from __future__ import annotations

import datetime
import os
import sys
import time

import pymupdf as fitz
import pytest

if sys.platform != "win32":
    pytest.skip("Windows", allow_module_level=True)

from esign_helpers import TestCert
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox

from spinacz import pdfcore
from spinacz.esign import cms, dialog, mark, pdf
from spinacz.theme import DARK, LIGHT
from test_esign import make, signatures, with_field


@pytest.fixture(scope="module")
def app():
    yield QApplication.instance() or QApplication([])


@pytest.fixture(scope="module")
def rsa():
    t = TestCert("Żaneta Testowa")
    yield t
    t.close()


@pytest.fixture(autouse=True)
def polish():
    from spinacz import i18n
    i18n.set_language("pl")


def cert(name="Jan", days=100, reason="", issuer="Urząd") -> cms.Certificate:
    now = datetime.datetime.now(datetime.timezone.utc)
    return cms.Certificate(name, issuer, now - datetime.timedelta(days=5), now + datetime.timedelta(days=days), name.encode(), reason)


def make_dialog(found=(), fields=(), certified=None, **remembered) -> dialog.SignDialog:
    return dialog.SignDialog(LIGHT, list(fields), certified, remembered=remembered, find=lambda: list(found))


# ------------------------------------------------------------------------------------------ okno

def test_list(app):
    d = make_dialog([cert("Jan"), cert("Ewa"), cert("Kod", reason=cms.PURPOSE), cert("Stary", -3, cms.EXPIRED), cert("Nowy", 9, cms.FUTURE)])
    assert [d.list.item(i).text() for i in range(5)] == ["Jan", "Ewa", "Kod", "Stary", "Nowy"]
    assert [bool(d.list.item(i).flags() & Qt.ItemIsEnabled) for i in range(5)] == [True, True, False, False, False]
    texts = [d.list.item(i).data(dialog.SECOND) for i in range(5)]
    assert texts[0].startswith("Urząd · ważny do ") and texts[2] == "Nie służy do podpisywania dokumentów · Urząd"
    assert texts[3].startswith("Stracił ważność ") and texts[4].startswith("Ważny dopiero od ")
    assert d.ok.isEnabled() and d.list.currentItem().text() == "Jan"
    d.list.setCurrentRow(1)
    d.reason.setText("  Zatwierdzam \t treść ")
    d._accept()
    assert d.plan == dialog.SignPlan(d.plan.cert, dialog.NONE, pdf.BR, None, "Zatwierdzam treść", "")
    assert d.plan.cert.subject == "Ewa"


def test_empty_list_and_refresh(app):
    found: "list[cms.Certificate]" = []
    d = dialog.SignDialog(LIGHT, [], find=lambda: list(found))
    assert d.stack.currentWidget() is d.empty and not d.ok.isEnabled()
    d._accept()
    assert d.plan is None
    found.append(cert("Jan"))
    d.btn_refresh.click()
    assert d.stack.currentWidget() is d.list and d.ok.isEnabled()
    found.insert(0, cert("Adam"))
    d.btn_refresh.click()
    assert d.list.currentItem().text() == "Jan"             # wybór zostaje


def test_broken_store(app):
    def find():
        raise OSError("x")
    d = dialog.SignDialog(LIGHT, [], find=find)
    assert d.stack.currentWidget() is d.empty


def test_only_unusable_certificates(app):
    d = make_dialog([cert("Kod", reason=cms.PURPOSE)])
    assert d.stack.currentWidget() is d.list and not d.ok.isEnabled()


def test_remembered_settings(app):
    many = [cert("Jan"), cert("Ewa")]
    d = make_dialog(many, cert=many[1].thumb, place="last", corner=pdf.TL, stamp=True, url="https://czas.pl/x")
    assert d.list.currentItem().text() == "Ewa" and d.place.currentData() == dialog.LAST and d.corner.currentData() == pdf.TL
    assert d.corner.isEnabled() and d.ok.isEnabled()
    d._accept()
    assert d.plan.url == "https://czas.pl/x" and d.plan.place == dialog.LAST
    assert d.settings() == {"cert": many[1].thumb, "place": "last", "corner": pdf.TL, "stamp": True, "url": "https://czas.pl/x"}
    d = make_dialog(many, place="nonsens", corner="?", cert="?")
    assert d.place.currentData() == dialog.NONE and d.corner.currentData() == pdf.BR and d.list.currentRow() == 0


@pytest.mark.parametrize("url, ok", [("http://a.pl", True), ("https://a.pl/b?c=1", True), ("HTTP://A.PL", True), (" http://a.pl ", True),
                                     ("", False), ("http://", False), ("ftp://a.pl", False), ("a.pl", False), ("file:///c:/a", False),
                                     ("http://a b", False), (r"\\serwer\x", False)])
def test_timestamp_address(app, url, ok):
    d = make_dialog([cert()])
    d.url.setText(url)
    assert d.ok.isEnabled() and not d.url.isEnabled()       # wyłączony znacznik nie przeszkadza
    d.stamp.setChecked(True)
    assert d.ok.isEnabled() is ok and d.url.isEnabled()
    if ok:
        d._accept()
        assert d.plan.url == url.strip()
    d.stamp.setChecked(False)
    d.plan = None
    d._accept()
    assert d.plan.url == ""


def test_field_is_offered_first(app):
    f = pdf.FreeField(2, 1, "Kierownik", (180, 50))
    d = make_dialog([cert()], [f], place="last")
    assert d.place.currentText() == "W polu „Kierownik” na stronie 3" and not d.corner.isEnabled()
    d._accept()
    assert d.plan.field == f and d.plan.place == dialog.NONE
    assert d.settings()["place"] == "last"                  # zwykłe miejsce zostaje zapamiętane


def test_certified_file(app):
    f = pdf.FreeField(0, 0, "P", (10, 10))
    d = make_dialog([cert()], [f], 1)
    assert not d.ok.isEnabled() and not d.message.isHidden()
    d = make_dialog([cert()], [], 2)
    assert not d.ok.isEnabled()
    d = make_dialog([cert()], [f], 2)
    assert d.ok.isEnabled() and d.place.count() == 1


@pytest.mark.parametrize("theme", [LIGHT, DARK])
@pytest.mark.parametrize("lang", ["pl", "el", "yi"])
def test_rows_are_drawn(app, theme, lang):
    from spinacz import i18n
    if lang not in i18n.LANGUAGES:
        pytest.skip(lang)
    i18n.set_language(lang)
    d = dialog.SignDialog(theme, [], find=lambda: [cert("Jan Bardzo Długie Nazwisko " * 8), cert("Kod", reason=cms.PURPOSE)])
    d.setLayoutDirection(Qt.RightToLeft if lang == "yi" else Qt.LeftToRight)
    d.show()
    app.processEvents()
    assert not d.grab().isNull() and d.width() < 900
    d.close()


# ------------------------------------------------------------------------------------- wykonanie

def plan(c: TestCert, **kw) -> dialog.SignPlan:
    return dialog.SignPlan(c.cert, **kw)


@pytest.fixture
def own(rsa, monkeypatch):
    """Certyfikat testowy zamiast magazynu Windows."""
    monkeypatch.setattr(cms.Signer, "of", classmethod(lambda cls, c: cls(rsa.ctx)))
    return rsa


def test_finisher(app, own, tmp_path):
    path = make(tmp_path / "a.pdf", 2)
    plan(own, place=dialog.LAST, corner=pdf.TR, reason="Bo tak").finisher(0)(path, lambda: False)
    [(_a, _b, end, der)] = signatures(path)
    assert der == own.cert.der and end == os.path.getsize(path)
    d = fitz.open(path)
    assert not list(d[0].widgets())
    [w] = list(d[1].widgets())
    assert w.rect.x1 == pytest.approx(400 - pdf.MARGIN, abs=0.1) and w.rect.y0 == pytest.approx(pdf.MARGIN, abs=0.1)
    d.close()


def test_finisher_signs_field(app, own, tmp_path):
    path = with_field(tmp_path / "a.pdf")
    src = pdfcore.open_source(path, 1)
    items = [pdfcore.PageItem.make(src.sid, 0)]
    fields, certified = dialog.look_for_fields(items, {src.sid: src})
    assert certified is None and [(f.page, f.name) for f in fields] == [(0, "Podpis")]
    out = str(tmp_path / "b.pdf")
    run = plan(own, field=fields[0]).finisher(0)
    pdfcore.write_pdf(items, {src.sid: src}, out, finish=lambda tmp: run(tmp, lambda: False))
    assert len(signatures(out)) == 1
    d = fitz.open(out)
    assert next(d[0].widgets()).field_name == "Podpis"
    d.close()


def test_look_for_fields(app, own, tmp_path):
    path = with_field(tmp_path / "a.pdf")
    src, other = pdfcore.open_source(path, 1), pdfcore.open_source(make(tmp_path / "x.pdf"), 2)
    sources = {src.sid: src, other.sid: other}
    one, two = pdfcore.PageItem.make(src.sid, 0), pdfcore.PageItem.make(other.sid, 0)
    assert [(f.page, f.nth, f.name) for f in dialog.look_for_fields([two, one], sources)[0]] == [(1, 0, "Podpis")]
    signed = with_field(tmp_path / "b.pdf")
    plan(own, field=pdf.FreeField(0, 0, "Podpis", (0, 0))).finisher(0)(signed, lambda: False)
    src = pdfcore.open_source(signed, 1)
    assert dialog.look_for_fields([pdfcore.PageItem.make(src.sid, 0)], {src.sid: src})[0] == []


@pytest.mark.parametrize("code", ["key", "pin", "gone", "sign", "verify", "timestamp"])
def test_errors_become_messages(app, own, tmp_path, monkeypatch, code):
    path = make(tmp_path / "a.pdf")

    def fail(*_a, **_k):
        raise cms.SignError(code, 0x80090005)
    monkeypatch.setattr(pdf, "sign", fail)
    with pytest.raises(pdfcore.PdfError) as e:
        plan(own).finisher(0)(path, lambda: False)
    assert len(str(e.value)) > 20 and ("80090005" in str(e.value)) is (code == "sign")


def test_refusals_become_messages(app, own, tmp_path, monkeypatch):
    for code in ("broken", "certified", "field"):
        def fail(*_a, **_k):
            raise pdf.CannotSign(code)
        monkeypatch.setattr(pdf, "sign", fail)
        with pytest.raises(pdfcore.PdfError):
            plan(own).finisher(0)("x", lambda: False)


def test_cancelled(app, own, tmp_path, monkeypatch):
    path = make(tmp_path / "a.pdf")
    with pytest.raises(pdfcore.Cancelled):
        plan(own).finisher(0)(path, lambda: True)

    def fail(*_a, **_k):
        raise cms.SignError("cancelled")
    monkeypatch.setattr(cms.Signer, "open_key", fail)
    with pytest.raises(pdfcore.Cancelled):
        plan(own).finisher(0)(path, lambda: False)


def test_mark_texts_of_any_length(app):
    for name in ("Al", "Bardzo Długie Nazwisko-Podwójne, Doktor Habilitowany Nauk Wszelakich " * 3, "Иван Петров", "张三", "أحمد"):
        a = mark.look("Podpisano cyfrowo", name, "1.12.2026", "Powód " * 20)
        assert a.box == (0, 0, *mark.SIZE) and a.content
    assert mark.look("a", "b", "c", size=(19, 40)) is None
    assert mark.look("a", "b", "c", size=(25, 12)).box == (0, 0, 25, 12)


# ----------------------------------------------------------------------------------- główne okno

@pytest.fixture
def win(app, tmp_path, monkeypatch):
    from PySide6.QtCore import QEvent, QSettings

    from spinacz import i18n, main_window, sharing
    monkeypatch.setenv(i18n.ENV_VAR, "pl")
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))
    QSettings.setDefaultFormat(QSettings.IniFormat)
    QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, str(tmp_path / "ustawienia"))
    w = main_window.MainWindow([], theme_override="light")
    w.show()
    yield w
    w.mark_saved()
    w.close()
    for _ in range(20):
        app.processEvents()
        time.sleep(0.01)
    w.deleteLater()
    app.sendPostedEvents(None, QEvent.DeferredDelete)
    QSettings.setDefaultFormat(QSettings.NativeFormat)


def settle(app, win, limit=20.0) -> None:
    end = time.monotonic() + limit
    while time.monotonic() < end:
        app.processEvents()
        if not win._busy:
            break
        time.sleep(0.01)
    for _ in range(5):
        app.processEvents()


def test_sign_document(app, win, own, tmp_path, monkeypatch):
    assert not win.btn_sign.isEnabled()
    win.sign_document()                                     # pusty dokument – tylko powiadomienie
    win.add_files([make(tmp_path / "a.pdf", 2)])
    settle(app, win)
    assert win.btn_sign.isEnabled()
    out = str(tmp_path / "wynik.pdf")
    asked: "list[str]" = []
    monkeypatch.setattr(dialog.SignDialog, "exec", lambda self: (self.list.setCurrentRow(0), self._accept(), dialog.SignDialog.Accepted)[-1])
    real = dialog.SignDialog.__init__
    monkeypatch.setattr(dialog.SignDialog, "__init__", lambda self, *a, **k: real(self, *a, **{**k, "find": lambda: [own.cert]}))
    monkeypatch.setattr(QFileDialog, "getSaveFileName", staticmethod(lambda _p, title, path, _f: (asked.extend((title, path)), (out, ""))[1]))
    win.btn_sign.click()
    settle(app, win)
    assert asked[0] == "Zapisz i podpisz" and os.path.basename(asked[1]) == "a_podpisany.pdf"
    assert len(signatures(out)) == 1
    assert win.toast.text.text() == "Zapisano i podpisano „wynik.pdf”"
    assert win.settings.value("esign/cert") == own.cert.thumb
    # udostępniany jest podpisany plik, nie kopia bez podpisu
    items = list(win.ws.items)
    ready = win.outputs._build(items, "wynik.pdf", dict(win.ws.registry))
    assert open(ready, "rb").read() == open(out, "rb").read()
    # zmieniony od tamtej pory plik albo dokument – zwykła kopia
    ready = win.outputs._build(items[::-1], "wynik.pdf", dict(win.ws.registry))
    assert b"/ByteRange" not in open(ready, "rb").read()
    with open(out, "ab") as f:
        f.write(b" ")
    ready = win.outputs._build(items, "wynik.pdf", dict(win.ws.registry))
    assert open(ready, "rb").read() != open(out, "rb").read()


def test_sign_error_keeps_old_file(app, win, own, tmp_path, monkeypatch):
    win.add_files([make(tmp_path / "a.pdf", 2)])
    settle(app, win)
    out = tmp_path / "wynik.pdf"
    out.write_bytes(b"stary")
    shown: "list[str]" = []
    monkeypatch.setattr(QMessageBox, "critical", staticmethod(lambda _p, _t, text: shown.append(text)))
    monkeypatch.setattr(QFileDialog, "getSaveFileName", staticmethod(lambda *_a: (str(out), "")))

    def fail(*_a, **_k):
        raise cms.SignError("key", 5)
    monkeypatch.setattr(cms.Signer, "open_key", fail)
    win.save_document(signing=plan(own))
    settle(app, win)
    assert shown and "klucza prywatnego" in shown[0] and out.read_bytes() == b"stary"
    assert not win.saved_path and win.outputs._signed is None


def test_normal_save_forgets_signed_file(app, win, own, tmp_path, monkeypatch):
    win.add_files([make(tmp_path / "a.pdf", 2)])
    settle(app, win)
    target = [str(tmp_path / "p.pdf")]
    monkeypatch.setattr(QFileDialog, "getSaveFileName", staticmethod(lambda *_a: (target[0], "")))
    win.save_document(signing=plan(own))
    settle(app, win)
    assert win.outputs._signed is not None
    win.save_document(items=win.ws.items[:1])               # zapis samego zaznaczenia nic nie zmienia
    settle(app, win)
    assert win.outputs._signed is not None
    target[0] = str(tmp_path / "z.pdf")
    win.save_document()
    settle(app, win)
    assert win.outputs._signed is None and b"/ByteRange" not in open(target[0], "rb").read()
