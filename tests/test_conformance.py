"""PDF/A, PDF/X i podpisy: rozpoznawanie, kopia co do bajtu, informacja o utracie."""
import os
import sys
import time

import pymupdf as fitz
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from spinacz import conformance, pdfcore  # noqa: E402
from spinacz.pdfcore import PageItem  # noqa: E402

A_ATTR = ('<rdf:Description rdf:about="" xmlns:pdfaid="http://www.aiim.org/pdfa/ns/id/" pdfaid:part="{0}" '
          'pdfaid:conformance="{1}"/>')
A_ELEM = ("<rdf:Description xmlns:q='http://www.aiim.org/pdfa/ns/id/'><q:part> {0} </q:part>"
          "<q:conformance>{1}</q:conformance></rdf:Description>")
X_ELEM = ('<rdf:Description xmlns:pdfxid="http://www.npes.org/pdfx/ns/id/"><pdfxid:GTS_PDFXVersion>PDF/X-4'
          '</pdfxid:GTS_PDFXVersion></rdf:Description>')


def make(path=None, xmp="", info=None, pages=3, sign=False, enc="utf-8", **save):
    d = fitz.open()
    for i in range(pages):
        d.new_page().insert_text((72, 72), f"strona {i + 1}")
    if xmp:
        xml = f'<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF>{xmp}</rdf:RDF></x:xmpmeta>'
        x = d.get_new_xref()
        d.update_object(x, "<</Type/Metadata/Subtype/XML>>")
        d.update_stream(x, (b"\xfe\xff" if enc == "utf-16-be" else b"") + xml.encode(enc))
        d.xref_set_key(d.pdf_catalog(), "Metadata", f"{x} 0 R")
    if info:
        x = d.get_new_xref()
        d.update_object(x, "<<" + "".join(f"/{k}({v})" for k, v in info.items()) + ">>")
        d.xref_set_key(-1, "Info", f"{x} 0 R")
    if sign:
        v = d.get_new_xref()
        d.update_object(v, "<</Type/Sig/Filter/Adobe.PPKLite/SubFilter/adbe.pkcs7.detached/ByteRange[0 10 20 10]/Contents<00>>>")
        f = d.get_new_xref()
        d.update_object(f, f"<</Type/Annot/Subtype/Widget/FT/Sig/T(Podpis1)/V {v} 0 R/Rect[10 10 100 50]/F 4/P {d[0].xref} 0 R>>")
        d.xref_set_key(d[0].xref, "Annots", f"[{f} 0 R]")
        d.xref_set_key(d.pdf_catalog(), "AcroForm", f"<</Fields[{f} 0 R]/SigFlags 3>>")
    raw = d.tobytes(**save)
    d.close()
    if path is not None:
        path.write_bytes(raw)
        return str(path)
    return fitz.open("pdf", raw)


def items(src, rows=None):
    return [PageItem.make(src.sid, i) for i in (range(src.page_count) if rows is None else rows)]


@pytest.mark.parametrize("xmp, info, want", [
    (A_ATTR.format(2, "B"), None, ("PDF/A-2b",)), (A_ELEM.format(1, "A"), None, ("PDF/A-1a",)),
    (A_ELEM.format(3, "U"), None, ("PDF/A-3u",)), (A_ATTR.format(4, "F"), None, ("PDF/A-4f",)),
    (A_ELEM.format(4, ""), None, ("PDF/A-4",)), (A_ATTR.format(2, "B") + X_ELEM, None, ("PDF/A-2b", "PDF/X-4")),
    (X_ELEM, None, ("PDF/X-4",)), ("", {"GTS_PDFXVersion": "PDF/X-3:2002"}, ("PDF/X-3",)),
    ("", {"GTS_PDFXVersion": "PDF/X-1:2001", "GTS_PDFXConformance": "PDF/X-1a:2001"}, ("PDF/X-1a",)),
    ("", {"GTS_PDFXVersion": "cokolwiek"}, ()), ("", None, ()), (A_ATTR.format("<", "B"), None, ()),
    (A_ATTR.format(2, "B").replace("aiim.org/pdfa", "example.org/x"), None, ()),
    ("<a>pdfaid:part=\"2\"</a>", None, ()),
])
def test_declared(xmp, info, want):
    assert conformance.declared(make(xmp=xmp, info=info)) == want


def test_declared_utf16_and_damage():
    assert conformance.declared(make(xmp=A_ATTR.format(2, "B"), enc="utf-16-be")) == ("PDF/A-2b",)
    d = make()
    d.xref_set_key(d.pdf_catalog(), "Metadata", "99999 0 R")
    assert conformance.declared(d) == ()
    d.xref_set_key(d.pdf_catalog(), "Metadata", "(tekst)")
    assert conformance.declared(d) == ()


def test_signed():
    assert conformance.signed(make(sign=True)) and not conformance.signed(make())
    d = make(sign=True)
    x = conformance._signature_fields(d)[0]
    d.xref_set_key(x, "V", "null")                         # pole jest, podpisu nie złożono
    assert not conformance.signed(d)
    d.xref_set_key(x, "Kids", f"[{x} 0 R]")                # pętla w drzewie pól
    assert not conformance.signed(d)


def test_whole_file_is_copied_byte_for_byte(tmp_path):
    p = make(tmp_path / "a.pdf", A_ATTR.format(2, "B"), sign=True)
    s = pdfcore.open_source(p, 0)
    assert s.declared == ("PDF/A-2b",) and s.signed
    out = str(tmp_path / "wynik.pdf")
    steps = []
    assert pdfcore.write_pdf(items(s), {s.sid: s}, out, lambda d, t: steps.append((d, t))) == out
    assert open(out, "rb").read() == open(p, "rb").read()
    assert pdfcore.lost_claims([items(s)], {s.sid: s}) == ([], False)
    # znaczniki cięcia nie zmieniają zapisu całości
    cut = [PageItem(i.uid, i.sid, i.page, 0, True) for i in items(s)]
    assert pdfcore.whole_source(cut, {s.sid: s}) is s
    # podział na „cały plik 1” i „cały plik 2”
    s2 = pdfcore.open_source(make(tmp_path / "b.pdf", pages=2), 1)
    reg = {s.sid: s, s2.sid: s2}
    names = pdfcore.write_split([items(s), items(s2)], ["x.pdf", "y.pdf"], str(tmp_path), reg)
    assert [open(n, "rb").read() for n in names] == [open(p, "rb").read(), open(s2.path, "rb").read()]


def test_source_changed_on_disk_is_saved_as_loaded(tmp_path):
    p = make(tmp_path / "a.pdf", A_ATTR.format(2, "B"))
    raw = open(p, "rb").read()
    s = pdfcore.open_source(p, 0)
    time.sleep(0.02)
    make(tmp_path / "a.pdf", pages=1)
    pdfcore.write_pdf(items(s), {s.sid: s}, p)             # zapis na miejsce zmienionego pliku
    assert open(p, "rb").read() == raw


def test_saving_over_itself_changes_nothing(tmp_path):
    p = make(tmp_path / "a.pdf")
    before = os.stat(p).st_mtime_ns
    s = pdfcore.open_source(p, 0)
    time.sleep(0.02)
    pdfcore.write_pdf(items(s), {s.sid: s}, str(tmp_path / "A.PDF"))
    assert os.stat(p).st_mtime_ns == before and not pdfcore.file_changed(s)


def test_big_file_is_copied_from_disk(tmp_path, monkeypatch):
    monkeypatch.setattr(pdfcore, "IN_MEMORY_LIMIT", 100)
    monkeypatch.setattr(pdfcore, "COPY_CHUNK", 300)
    p = make(tmp_path / "a.pdf")
    s = pdfcore.open_source(p, 0)
    assert not s.in_memory and s.data is None
    steps = []
    pdfcore.write_pdf(items(s), {s.sid: s}, str(tmp_path / "b.pdf"), lambda d, t: steps.append((d, t)))
    assert open(tmp_path / "b.pdf", "rb").read() == open(p, "rb").read()
    assert steps[-1] == (3, 3) and len(steps) > 2
    with pytest.raises(pdfcore.Cancelled):
        pdfcore.write_pdf(items(s), {s.sid: s}, str(tmp_path / "c.pdf"), None, lambda: True)
    assert sorted(os.listdir(tmp_path)) == ["a.pdf", "b.pdf"]
    s.doc.close()


@pytest.mark.parametrize("change", ["order", "subset", "rotation", "twice", "two", "password", "owner", "damaged", "image"])
def test_changed_document_is_rebuilt(tmp_path, change):
    save = {}
    if change in ("password", "owner"):
        save = {"encryption": fitz.PDF_ENCRYPT_AES_256, "owner_pw": "w", "user_pw": "u" if change == "password" else ""}
    p = make(tmp_path / "a.pdf", A_ATTR.format(2, "B") if change != "image" else "", sign=change != "image", **save)
    if change == "damaged":
        raw = open(p, "rb").read()
        (tmp_path / "a.pdf").write_bytes(raw[:raw.rindex(b"startxref")])
    if change == "image":
        fitz.open(p)[0].get_pixmap().save(str(tmp_path / "a.png"))
        p = str(tmp_path / "a.png")
    s = pdfcore.open_source(p, 0, lambda n, a: "u")
    s2 = pdfcore.open_source(make(tmp_path / "b.pdf", pages=1), 1)
    reg = {s.sid: s, s2.sid: s2}
    it = {"order": items(s, (1, 0, 2)), "subset": items(s, (0, 1)), "twice": items(s, (0, 1, 2, 0)),
          "rotation": [PageItem.make(s.sid, i, 90 if i == 1 else 0) for i in range(s.page_count)],
          "two": items(s) + items(s2)}.get(change) or items(s)
    assert pdfcore.whole_source(it, reg) is None
    out = str(tmp_path / "wynik.pdf")
    pdfcore.write_pdf(it, reg, out)
    d = fitz.open(out)
    assert not d.needs_pass and d.page_count == len(it) and not conformance.declared(d) and not conformance.signed(d)
    assert d.get_sigflags() <= 0
    if change != "image":
        assert pdfcore.lost_claims([it], reg) == (["PDF/A-2b"], True)
        assert [w.field_name for w in d[[x.page for x in it].index(0)].widgets()] == ["Podpis1"]      # pole zostaje
        assert b"ByteRange" not in d.tobytes(expand=255)
    else:
        assert pdfcore.lost_claims([it], reg) == ([], False)


# ---------------------------------------------------------------- okno programu

@pytest.fixture
def win(tmp_path, monkeypatch):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import QSettings
    from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox
    app = QApplication.instance() or QApplication([])
    from spinacz import i18n
    monkeypatch.setenv(i18n.ENV_VAR, "pl")
    i18n.set_language("pl")
    QSettings.setDefaultFormat(QSettings.IniFormat)
    QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, str(tmp_path / "ustawienia"))
    from spinacz import main_window
    for name in ("warning", "critical"):
        monkeypatch.setattr(QMessageBox, name, lambda *a, **k: pytest.fail(str(a[2])))
    w = main_window.MainWindow([], theme_override="light")
    w.target = str(tmp_path / "wynik.pdf")
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a, **k: (w.target, ""))

    def save(**kw):
        w.save_document(**kw)
        end = time.monotonic() + 10
        while w._busy and time.monotonic() < end:
            app.processEvents()
            time.sleep(0.005)
        assert not w._busy
        return w.toast.text.text()

    w.save = save
    w.show()
    yield w
    w.mark_saved()
    w.close()
    for _ in range(20):
        app.processEvents()
        time.sleep(0.01)
    w.deleteLater()
    QSettings.setDefaultFormat(QSettings.NativeFormat)


def test_window(win, tmp_path):
    p = make(tmp_path / "a.pdf", A_ATTR.format(2, "B") + X_ELEM, sign=True)
    win.add_files([p, make(tmp_path / "b.pdf", pages=1)])
    cards = [win.file_list.itemWidget(win.file_list.item(i)) for i in range(2)]
    assert cards[0].badge.text() == "PDF/A-2b · PDF/X-4" and cards[0].badge.isVisible() and not cards[1].badge.isVisible()
    tip = cards[0].toolTip().splitlines()
    assert tip[1:] == ["Plik deklaruje zgodność z PDF/A-2b, PDF/X-4.", "Plik zawiera podpis cyfrowy."]
    assert cards[1].toolTip() == str(tmp_path / "b.pdf")
    text = win.save(items=[i for i in win.ws.items if i.sid == win.ws.order[0]])
    assert "\n" not in text and win.toast._kind == "ok"
    assert open(win.target, "rb").read() == open(p, "rb").read()
    text = win.save()
    assert text.replace("\u2060", "").splitlines()[1:] == ["Zapisany plik nie deklaruje już zgodności z PDF/A-2b, PDF/X-4.",
                                     "Wcześniejszy podpis cyfrowy nie przeszedł do zapisanego pliku."]
    assert win.toast._kind == "warn"
    win.target = p                                         # zapis całości na swoje miejsce – nic się nie zmienia
    win.save(items=[i for i in win.ws.items if i.sid == win.ws.order[0]])
    assert not getattr(win.ws.registry[win.ws.order[0]], "stale", False)
