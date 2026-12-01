"""Podpis cyfrowy: CMS z Windows, osadzenie w PDF, certyfikaty, znacznik czasu."""
from __future__ import annotations

import ctypes
import datetime
import hashlib
import os
import re
import sys
import threading
from ctypes import wintypes
from http.server import BaseHTTPRequestHandler, HTTPServer

import pymupdf as fitz
import pytest

if sys.platform != "win32":
    pytest.skip("Windows", allow_module_level=True)

from esign_helpers import TestCert
from PySide6.QtWidgets import QApplication

from spinacz import pdfcore
from spinacz.esign import cms, mark, pdf

BLUE = (0x3B, 0x73, 0xB9)


@pytest.fixture(scope="module")
def rsa():
    t = TestCert("Żaneta Testowa")
    yield t
    t.close()


@pytest.fixture(scope="module")
def ec():
    t = TestCert("Jan Krzywa", "ECDSA_P256")
    yield t
    t.close()


@pytest.fixture(scope="module")
def look():
    QApplication.instance() or QApplication([])
    return mark.look("Podpisano cyfrowo", "Żaneta Testowa", "01.12.2026, 20:31", "Zatwierdzam")


def make(path, pages=1, **kw) -> str:
    d = fitz.open()
    for i in range(pages):
        d.new_page(width=400, height=500)
        d[i].insert_text((50, 60), f"strona {i + 1}")
    for k, v in kw.items():
        d[0].set_rotation(v) if k == "rotation" else None
    d.save(str(path), garbage=2, deflate=True, use_objstms=1)
    d.close()
    return str(path)


def signatures(path) -> "list[tuple[int, int, int, bytes]]":
    """(początek podpisu, koniec podpisu, koniec wersji pliku, certyfikat) – każdy podpis sprawdzony od nowa."""
    data = open(path, "rb").read()
    out = []
    for m in re.finditer(rb"/ByteRange\s*\[\s*0 (\d+) (\d+) (\d+)\s*\]", data):
        a, b, c = map(int, m.groups())
        assert data[a:a + 1] == b"<" and data[b - 1:b] == b">"
        raw = bytes.fromhex(data[a + 1:b - 1].decode())
        out.append((a, b, b + c, cms.verify(raw, [memoryview(data[:a]), memoryview(data[b:b + c])])))
    return out


def sign(path, cert, **kw) -> None:
    with cert.signer() as s:
        s.open_key()
        pdf.sign(str(path), s, name=cert.cert.subject, **kw)


def appended(data: bytes, start: int) -> "set[int]":
    return {int(n) for n in re.findall(rb"(?:^|\n)(\d+) 0 obj", data[start:])}


# ---------------------------------------------------------------------------------------- plik

@pytest.mark.parametrize("which", ["rsa", "ec"])
def test_signature_covers_whole_file(tmp_path, request, which):
    cert = request.getfixturevalue(which)
    path = make(tmp_path / "a.pdf")
    before = open(path, "rb").read()
    sign(path, cert, reason="Powód (ąę)\\")
    data = open(path, "rb").read()
    assert data.startswith(before)
    [(a, b, end, der)] = signatures(path)
    assert end == len(data) and der == cert.cert.der
    d = fitz.open(path)
    assert not d.is_repaired and d.get_sigflags() == 3 and d.page_count == 1
    [w] = list(d[0].widgets())
    assert w.field_name == "Signature1" and w.field_type == fitz.PDF_WIDGET_TYPE_SIGNATURE and w.is_signed
    x = int(d.xref_get_key(w.xref, "V")[1].split()[0])
    assert d.xref_get_key(x, "SubFilter") == ("name", "/ETSI.CAdES.detached") and d.xref_get_key(x, "Filter") == ("name", "/Adobe.PPKLite")
    assert d.xref_get_key(x, "Reason") == ("string", "Powód (ąę)\\") and d.xref_get_key(x, "Name") == ("string", cert.cert.subject)
    assert re.fullmatch(r"D:\d{14}[+-]\d\d'\d\d'", d.xref_get_key(x, "M")[1])
    assert d.xref_get_key(w.xref, "Rect")[1].replace(" ", "") == "[0000]" and d.xref_get_key(w.xref, "AP")[0] == "null"
    d.close()


def test_changed_file_is_rejected(tmp_path, rsa):
    path = make(tmp_path / "a.pdf")
    sign(path, rsa)
    data = bytearray(open(path, "rb").read())
    data[100] ^= 1
    open(path, "wb").write(data)
    with pytest.raises(cms.SignError) as e:
        signatures(path)
    assert e.value.code == "verify"


def test_cms_attributes(tmp_path, rsa, ec):
    """CAdES: skrót certyfikatu (signingCertificateV2), bez czasu podpisu, algorytm ECDSA zapisany wprost."""
    for cert in (rsa, ec):
        with cert.signer() as s:
            s.open_key()
            raw = s.sign([memoryview(b"abc"), memoryview(b"def")])
            assert len(raw) < s.room()
        assert cms._oid(cms._OID_SIGNING_CERT_V2) in raw and hashlib.sha256(cert.cert.der).digest() in raw
        assert cms._oid(b"1.2.840.113549.1.9.5") not in raw      # signingTime – w PAdES czas stoi w polu M
        assert cms._oid(cms._OID_SHA256) in raw and cert.cert.der in raw
    assert cms._oid(b"1.2.840.10045.4.3.2") in raw[-200:]
    assert cms.verify(raw, [memoryview(b"abcdef")]) == ec.cert.der


def test_earlier_signature_stays_valid(tmp_path, rsa, ec, look):
    path = make(tmp_path / "a.pdf", 2)
    sign(path, rsa, mark=pdf.Mark(look))
    first = open(path, "rb").read()
    sign(path, ec, mark=pdf.Mark(look, last=True, corner=pdf.TL))
    sign(path, rsa)
    data = open(path, "rb").read()
    assert data.startswith(first)
    found = signatures(path)
    assert [x[3] for x in found] == [rsa.cert.der, ec.cert.der, rsa.cert.der]
    assert found[0][2] == len(first) and found[2][2] == len(data)
    d = fitz.open(path)
    assert [[w.field_name for w in p.widgets()] for p in d] == [["Signature1", "Signature3"], ["Signature2"]]
    d.close()


def test_only_signature_objects_are_written(tmp_path, rsa, look):
    """Pola bez wyglądu i inne obiekty pliku zostają – dopisane są tylko: katalog lub formularz, strona i części podpisu."""
    d = fitz.open()
    p = d.new_page()
    w = fitz.Widget()
    w.field_name, w.field_type, w.rect, w.field_value = "t", fitz.PDF_WIDGET_TYPE_TEXT, fitz.Rect(50, 50, 200, 80), "x"
    p.add_widget(w)
    xref = next(p.widgets()).xref
    d.xref_set_key(xref, "AP", "null")
    p.add_highlight_annot(fitz.Rect(50, 100, 90, 120))
    for a in p.annots():
        d.xref_set_key(a.xref, "AP", "null")
    path = str(tmp_path / "a.pdf")
    d.save(path)
    form = int(d.xref_get_key(d.pdf_catalog(), "AcroForm")[1].split()[0]) if d.xref_get_key(d.pdf_catalog(), "AcroForm")[0] == "xref" \
        else d.pdf_catalog()
    page, top = d[0].xref, d.xref_length()
    d.close()
    size = os.path.getsize(path)
    sign(path, rsa, mark=pdf.Mark(look))
    changed = {n for n in appended(open(path, "rb").read(), size) if n < top}
    assert changed <= {form, page, fitz.open(path).pdf_catalog()} and page in changed


def _blue(path, pno=0):
    """Pasek z lewej strony znaku: (lewa, góra, prawa, dół) w punktach strony na ekranie."""
    d = fitz.open(path)
    pm = d[pno].get_pixmap(dpi=144)
    xs, ys = [], []
    for y in range(pm.height):
        for x in range(pm.width):
            if pm.pixel(x, y) == BLUE:
                xs.append(x / 2)
                ys.append(y / 2)
    rect = d[pno].rect
    text = d[pno].get_text()
    d.close()
    return (min(xs), min(ys), max(xs), max(ys)), rect, text


@pytest.mark.parametrize("rotation", [0, 90, 180, 270])
@pytest.mark.parametrize("corner", [pdf.BR, pdf.TL])
def test_mark_stands_upright_in_the_corner(tmp_path, rsa, look, rotation, corner):
    d = fitz.open()
    d.new_page(width=400, height=500)
    d[0].set_cropbox(fitz.Rect(20, 30, 400, 490))
    d[0].set_rotation(rotation)
    path = str(tmp_path / "a.pdf")
    d.save(path)
    d.close()
    sign(path, rsa, mark=pdf.Mark(look, corner=corner))
    (x0, y0, x1, y1), page, _text = _blue(path)
    w, h = mark.SIZE
    left = pdf.MARGIN if corner == pdf.TL else page.width - pdf.MARGIN - w
    top = pdf.MARGIN if corner == pdf.TL else page.height - pdf.MARGIN - h
    assert abs(x0 - left) < 2 and abs(y0 - top) < 2 and abs(x1 - left - w) < 2 and abs(y1 - top - h) < 2
    d = fitz.open(path)                                     # gruby pasek stoi z lewej
    pm = d[0].get_pixmap(dpi=144)
    mid = int((top + h / 2) * 2)
    assert all(pm.pixel(int((left + 1.5) * 2) + k, mid) == BLUE for k in range(3))
    assert pm.pixel(int((left + w - 1.8) * 2) - 2, mid) == (255, 255, 255)
    d.close()


def test_mark_on_page_with_user_unit(tmp_path, rsa, look):
    path = make(tmp_path / "a.pdf")
    d = fitz.open(path)
    d.xref_set_key(d[0].xref, "UserUnit", "2")
    d.saveIncr()
    d.close()
    sign(path, rsa, mark=pdf.Mark(look))
    (x0, y0, x1, y1), page, _text = _blue(path)
    assert abs(x1 - x0 - mark.SIZE[0]) < 2 and abs(y1 - y0 - mark.SIZE[1]) < 2 and abs(page.width - pdf.MARGIN - x1) < 2
    assert len(signatures(path)) == 1


def test_signing_leaves_other_annotations(tmp_path, rsa, look):
    """Adnotacja wpisana wprost w /Annots, bez wyglądu: wczytanie strony dopisałoby jej wygląd wskazujący obcy obiekt."""
    path = make(tmp_path / "a.pdf")
    entry = "<</Type/Annot/Subtype/Highlight/Rect[20 100 120 120]/QuadPoints[20 120 120 120 20 100 120 100]/C[1 1 0]/F 4>>"
    d = fitz.open(path)
    d.xref_set_key(d[0].xref, "Annots", f"[{entry}]")
    d.saveIncr()
    d.close()
    size = os.path.getsize(path)
    sign(path, rsa, mark=pdf.Mark(look))
    assert entry.encode() in open(path, "rb").read()[size:]


def test_shared_list_of_annotations(tmp_path, rsa, look):
    path = make(tmp_path / "a.pdf", 2)
    d = fitz.open(path)
    x = d.get_new_xref()
    d.update_object(x, "[<</Type/Annot/Subtype/Link/Rect[10 10 20 20]>>]")
    for i in range(2):
        d.xref_set_key(d[i].xref, "Annots", f"{x} 0 R")
    d.saveIncr()
    d.close()
    sign(path, rsa, mark=pdf.Mark(look))
    d = fitz.open(path)
    assert [len(list(p.widgets())) for p in d] == [1, 0]
    d.close()
    assert len(signatures(path)) == 1


def test_marks_do_not_cover_each_other(tmp_path, rsa, look):
    path = make(tmp_path / "a.pdf")
    for _ in range(3):
        sign(path, rsa, mark=pdf.Mark(look))
    d = fitz.open(path)
    rects = [w.rect for w in d[0].widgets()]
    assert len(rects) == 3 and not any(a.intersects(b) for i, a in enumerate(rects) for b in rects[i + 1:])
    assert all(r in d[0].rect for r in rects)
    d.close()


def test_mark_fits_a_tiny_page(tmp_path, rsa, look):
    d = fitz.open()
    d.new_page(width=90, height=60)
    d.save(str(tmp_path / "a.pdf"))
    d.close()
    sign(tmp_path / "a.pdf", rsa, mark=pdf.Mark(look))
    d = fitz.open(str(tmp_path / "a.pdf"))
    [w] = list(d[0].widgets())
    assert w.rect in d[0].rect
    d.close()


def test_mark_has_embedded_font_and_text(tmp_path, rsa, look):
    path = make(tmp_path / "a.pdf")
    sign(path, rsa, mark=pdf.Mark(look, corner=pdf.TL))
    d = fitz.open(path)
    [w] = list(d[0].widgets())
    ap = int(d.xref_get_key(w.xref, "AP/N")[1].split()[0])
    assert d.xref_get_key(ap, "Subtype") == ("name", "/Form") and d.xref_get_key(ap, "Resources/Font")[0] != "null"
    assert int(d.xref_get_key(w.xref, "F")[1]) == 132       # druk i blokada
    d.close()


# ------------------------------------------------------------------------------- istniejące pola

def with_field(path, rotate=0, flags=4, lock="", name="Podpis") -> str:
    d = fitz.open()
    p = d.new_page(width=400, height=500)
    x = d.get_new_xref()
    d.update_object(x, f"<</Type/Annot/Subtype/Widget/FT/Sig/T({name})/F {flags}/Rect[50 100 {150 if rotate % 180 else 250} "
                       f"{300 if rotate % 180 else 160}]/P {p.xref} 0 R/MK<</R {rotate}>>{lock}>>")
    d.xref_set_key(p.xref, "Annots", f"[{x} 0 R]")
    d.xref_set_key(d.pdf_catalog(), "AcroForm", f"<</Fields[{x} 0 R]>>")
    d.save(str(path))
    d.close()
    return str(path)


@pytest.mark.parametrize("rotate", [0, 90, 180, 270])
def test_existing_field(tmp_path, rsa, rotate):
    QApplication.instance() or QApplication([])
    path = with_field(tmp_path / "a.pdf", rotate)
    d = fitz.open(path)
    [f] = pdf.free_fields(d, 0)
    d.close()
    assert (f.page, f.nth, f.name) == (0, 0, "Podpis")
    assert f.size == pytest.approx((200, 60) if rotate % 180 == 0 else (200, 100))
    sign(path, rsa, mark=pdf.Mark(mark.look("Podpisano", "Jan", "dziś", size=f.size), field=(0, 0)))
    assert len(signatures(path)) == 1
    d = fitz.open(path)
    [w] = list(d[0].widgets())
    assert w.field_name == "Podpis" and w.is_signed and d.get_sigflags() == 3
    assert pdf.free_fields(d, 0) == []
    pm = d[0].get_pixmap(dpi=144)
    r = w.rect
    edge = {0: (r.x0 + 1.4, (r.y0 + r.y1) / 2), 90: ((r.x0 + r.x1) / 2, r.y1 - 1.4), 180: (r.x1 - 1.4, (r.y0 + r.y1) / 2),
            270: ((r.x0 + r.x1) / 2, r.y0 + 1.4)}[rotate]
    assert pm.pixel(int(edge[0] * 2), int(edge[1] * 2)) == BLUE      # pasek z lewej strony napisu
    d.close()


def test_hidden_field_gets_no_look(tmp_path, rsa):
    path = with_field(tmp_path / "a.pdf", flags=2)
    d = fitz.open(path)
    assert pdf.free_fields(d, 0)[0].size == (0, 0)
    d.close()
    assert mark.look("a", "b", "c", size=(0, 0)) is None
    sign(path, rsa, mark=pdf.Mark(None, field=(0, 0)))
    assert len(signatures(path)) == 1


def test_wrong_field_is_refused(tmp_path, rsa, look):
    path = with_field(tmp_path / "a.pdf")
    for m in (pdf.Mark(look, field=(0, 1)), pdf.Mark(look, field=(0, 0))):      # nie ma takiego; inny rozmiar
        with pytest.raises(pdf.CannotSign) as e:
            sign(path, rsa, mark=m)
        assert e.value.code == "field"


def test_field_lock(tmp_path, rsa):
    path = with_field(tmp_path / "a.pdf", lock="/Lock<</Type/SigFieldLock/Action/Include/Fields[(Kwota)]>>")
    sign(path, rsa, mark=pdf.Mark(None, field=(0, 0)))
    d = fitz.open(path)
    [w] = list(d[0].widgets())
    v = int(d.xref_get_key(w.xref, "V")[1].split()[0])
    ref = d.xref_get_key(v, "Reference")[1]
    assert "FieldMDP" in ref and "Include" in ref and "Kwota" in ref
    d.close()
    assert len(signatures(path)) == 1


def test_read_only_field_is_not_free(tmp_path):
    path = with_field(tmp_path / "a.pdf", lock="/Ff 1")
    d = fitz.open(path)
    assert pdf.free_fields(d, 0) == []
    d.close()


def certify(path, level) -> None:
    d = fitz.open(str(path))
    x = d.get_new_xref()
    d.update_object(x, f"<</Type/Sig/Filter/Adobe.PPKLite/Reference[<</Type/SigRef/TransformMethod/DocMDP/TransformParams"
                       f"<</Type/TransformParams/P {level}/V/1.2>>>>]>>")
    d.xref_set_key(d.pdf_catalog(), "Perms", f"<</DocMDP {x} 0 R>>")
    d.saveIncr()
    d.close()


@pytest.mark.parametrize("level", [1, 2, 3])
def test_certified_file(tmp_path, rsa, level):
    path = with_field(tmp_path / "a.pdf")
    certify(path, level)
    d = fitz.open(path)
    assert pdf.certified(d) == level
    d.close()
    with pytest.raises(pdf.CannotSign) as e:
        sign(path, rsa)
    assert e.value.code == "certified"
    if level == 1:
        with pytest.raises(pdf.CannotSign):
            sign(path, rsa, mark=pdf.Mark(None, field=(0, 0)))
    else:
        sign(path, rsa, mark=pdf.Mark(None, field=(0, 0)))
        assert len(signatures(path)) == 1


# --------------------------------------------------------------------------------------- odmowy

def test_files_that_cannot_be_signed(tmp_path, rsa):
    good = make(tmp_path / "a.pdf")
    data = open(good, "rb").read()
    bad = tmp_path / "bad.pdf"
    bad.write_bytes(data.replace(b"startxref", b"startxxxx"))
    d = fitz.open(good)
    locked = str(tmp_path / "pw.pdf")
    d.save(locked, encryption=fitz.PDF_ENCRYPT_AES_256, user_pw="", owner_pw="x")
    d.close()
    (tmp_path / "png.pdf").write_bytes(fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 9, 9)).tobytes("png"))
    for p in (bad, tmp_path / "png.pdf"):
        with pytest.raises(pdf.CannotSign) as e:
            sign(p, rsa)
        assert e.value.code == "broken"
    with pytest.raises(pdf.CannotSign):
        sign(locked, rsa)


def test_too_little_room(tmp_path, rsa, monkeypatch):
    path = make(tmp_path / "a.pdf")
    monkeypatch.setattr(cms.Signer, "room", lambda self: 100)
    with pytest.raises(cms.SignError) as e:
        sign(path, rsa)
    assert e.value.code == "sign"


def test_result_is_checked(tmp_path, rsa, ec, monkeypatch):
    path = make(tmp_path / "a.pdf")
    monkeypatch.setattr(cms, "verify", lambda raw, parts: ec.cert.der)          # podpisał ktoś inny
    with pytest.raises(cms.SignError) as e:
        sign(path, rsa)
    assert e.value.code == "verify"


def test_huge_file_is_refused(tmp_path, rsa, monkeypatch):
    path = make(tmp_path / "a.pdf")
    monkeypatch.setattr(pdf, "BIGGEST", 10)
    with pytest.raises(pdf.CannotSign):
        sign(path, rsa)


def test_pdf_date():
    tz = datetime.timezone(datetime.timedelta(hours=-3, minutes=-30))
    assert pdf._pdf_date(datetime.datetime(2026, 12, 1, 2, 3, 4, tzinfo=tz)) == "D:20261201020304-03'30'"
    assert pdf._pdf_date(datetime.datetime(2026, 7, 1, 2, 3, 4, tzinfo=datetime.timezone.utc)) == "D:20260701020304+00'00'"


# ---------------------------------------------------------------------------------- certyfikaty

@pytest.mark.parametrize("kw, reason", [
    ({}, ""),
    ({"usage": 0x40}, ""),                                  # nonRepudiation
    ({"usage": None}, ""),
    ({"usage": 0x20}, cms.PURPOSE),                         # tylko szyfrowanie kluczy
    ({"purposes": (b"1.3.6.1.5.5.7.3.4",)}, ""),
    ({"purposes": (b"1.3.6.1.5.5.7.3.36",)}, ""),
    ({"purposes": (b"1.3.6.1.5.5.7.3.3",)}, cms.PURPOSE),   # podpisywanie programów
    ({"purposes": (b"1.3.6.1.5.5.7.3.3", b"1.3.6.1.4.1.311.10.3.12"), "critical": True}, ""),
    ({"purposes": (b"1.3.6.1.5.5.7.3.2",)}, cms.PURPOSE),
    ({"days": (-30, -1)}, cms.EXPIRED),
    ({"days": (2, 30)}, cms.FUTURE),
])
def test_which_certificates_may_sign(kw, reason):
    t = TestCert("Ktoś", **kw)
    try:
        c = t.cert
        assert (c.subject, c.issuer, c.reason) == ("Ktoś", "Ktoś", reason)
        assert len(c.thumb) == 64 and c.since < c.until
    finally:
        t.close()


def test_list_of_certificates(monkeypatch):
    made = [TestCert("Późny", days=(-1, 10)), TestCert("Adam"), TestCert("Stary", days=(-9, -1)),
            TestCert("3f2504e0-4f89-11d3-9a0c-0305e82c3301")]

    class Store:
        def __enter__(self):
            return self

        def __iter__(self):
            return iter([t.ctx for t in made] + [made[1].ctx])

        def __exit__(self, *_):
            pass

    monkeypatch.setattr(cms, "_Store", Store)
    try:
        assert [c.subject for c in cms.certificates()] == ["Adam", "Późny", "Stary"]
        with cms.Signer.of(made[1].cert) as s:
            assert s.der == made[1].cert.der
    finally:
        for t in made:
            t.close()


def test_real_store_is_only_read():
    """Prawdziwy magazyn: lista się czyta i nic się w nim nie zmienia."""
    a = cms.certificates()
    assert [c.thumb for c in cms.certificates()] == [c.thumb for c in a]


def test_certificate_found_is_released(rsa, monkeypatch):
    """Przerwane przeglądanie magazynu zwalnia bieżący certyfikat (magazyn tylko w pamięci)."""
    c = cms.crypt32()
    c.CertAddCertificateLinkToStore.argtypes = [ctypes.c_void_p, cms._PContext, wintypes.DWORD, ctypes.c_void_p]
    handle = c.CertOpenStore(2, 0, None, 0x2000, None)                  # CERT_STORE_PROV_MEMORY
    assert c.CertAddCertificateLinkToStore(handle, rsa.ctx, 4, None)

    class Memory(cms._Store):
        def __enter__(self):
            self.handle = handle
            return self

        def __exit__(self, *_exc):
            pass
    monkeypatch.setattr(cms, "_Store", Memory)
    with cms.Signer.of(rsa.cert):
        pass
    assert c.CertCloseStore(handle, 2)                                  # CERT_CLOSE_STORE_CHECK_FLAG


def test_missing_certificate(rsa):
    with pytest.raises(cms.SignError) as e:
        cms.Signer.of(rsa.cert)                             # nie ma go w magazynie
    assert e.value.code == "gone"


@pytest.mark.parametrize("number, code, result", [
    (0x8010006E, "key", "cancelled"), (0x800704C7, "sign", "cancelled"), (0x80090036, "sign", "cancelled"),
    (0x8010006B, "sign", "pin"), (0x8010006C, "key", "pin"), (0x80090016, "sign", "key"), (0x80090005, "sign", "sign"),
    (0x80090016, "key", "key"), (5, "timestamp", "timestamp")])
def test_windows_errors(number, code, result):
    ctypes.set_last_error(ctypes.c_int32(number).value)
    e = cms._failed(code)
    assert (e.code, e.number) == (result, number)


# --------------------------------------------------------------------------------- znacznik czasu

class _Padding(ctypes.Structure):
    _fields_ = [("alg", wintypes.LPCWSTR)]


def _ncrypt_sign(cert: TestCert, digest: bytes) -> bytes:
    from esign_helpers import _NCRYPT
    _NCRYPT.NCryptSignHash.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_char_p, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD,
                                       ctypes.c_void_p, wintypes.DWORD]
    out, size, pad = ctypes.create_string_buffer(512), wintypes.DWORD(), _Padding("SHA256")
    assert _NCRYPT.NCryptSignHash(cert._key, ctypes.byref(pad), digest, len(digest), out, 512, ctypes.byref(size), 2) == 0
    return out.raw[:size.value]


def _parts(der: bytes) -> "list[tuple[int, bytes, bytes]]":
    """[(znacznik, treść, całość)]"""
    out, i = [], 0
    while i < len(der):
        tag, n, j = der[i], der[i + 1], i + 2
        if n & 0x80:
            k = n & 0x7F
            n, j = int.from_bytes(der[j:j + k], "big"), j + k
        out.append((tag, der[j:j + n], der[i:j + n]))
        i = j + n
    return out


class TSA:
    """Serwer znaczników czasu na 127.0.0.1 (RFC 3161)."""

    def __init__(self, cert: TestCert, spoil: str = "") -> None:
        tsa = self
        self.requests: "list[bytes]" = []
        self.headers: "list[dict]" = []

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                body = self.rfile.read(int(self.headers["Content-Length"]))
                tsa.requests.append(body)
                tsa.headers.append(dict(self.headers))
                answer = tsa.answer(cert, body, spoil)
                self.send_response(200 if spoil != "http" else 500)
                self.send_header("Content-Type", "application/timestamp-reply")
                self.send_header("Content-Length", str(len(answer)))
                self.end_headers()
                self.wfile.write(answer)

            def log_message(self, *_):
                pass

        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}/tsa"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self) -> None:
        self.server.shutdown()
        self.server.server_close()

    @staticmethod
    def answer(cert: TestCert, request: bytes, spoil: str) -> bytes:
        tlv, oid = cms.tlv, cms._oid
        fields = _parts(_parts(request)[0][1])
        imprint = fields[1][2]
        if spoil == "imprint":
            imprint = imprint[:-1] + bytes([imprint[-1] ^ 1])
        nonce = next((whole for tag, _b, whole in fields[2:] if tag == 0x02), b"")
        if spoil == "status":
            return tlv(0x30, tlv(0x30, tlv(0x02, b"\x02")))
        now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d%H%M%SZ").encode()
        info = tlv(0x30, tlv(0x02, b"\x01"), oid(b"1.2.3.4"), imprint, tlv(0x02, b"\x07"), tlv(0x18, now), nonce)
        sha = tlv(0x30, oid(cms._OID_SHA256), tlv(0x05))
        x509 = _parts(cert.cert.der)[0][1]
        tbs = [p for p in _parts(_parts(x509)[0][1]) if p[0] != 0xA0]
        serial, issuer = tbs[0][2], tbs[2][2]
        attrs = sorted([tlv(0x30, oid(b"1.2.840.113549.1.9.3"), tlv(0x31, oid(b"1.2.840.113549.1.9.16.1.4"))),
                        tlv(0x30, oid(b"1.2.840.113549.1.9.4"), tlv(0x31, tlv(0x04, hashlib.sha256(info).digest()))),
                        tlv(0x30, oid(b"1.2.840.113549.1.9.16.2.47"), tlv(0x31, cms.signing_certificate(cert.cert.der)))])
        digest = hashlib.sha256(tlv(0x31, *attrs)).digest()
        signature = _ncrypt_sign(cert, digest)
        if spoil == "signature":
            signature = signature[:-1] + bytes([signature[-1] ^ 1])
        signer = tlv(0x30, tlv(0x02, b"\x01"), tlv(0x30, issuer, serial), sha, tlv(0xA0, *attrs),
                     tlv(0x30, oid(b"1.2.840.113549.1.1.1"), tlv(0x05)), tlv(0x04, signature))
        signed = tlv(0x30, tlv(0x02, b"\x03"), tlv(0x31, sha), tlv(0x30, oid(b"1.2.840.113549.1.9.16.1.4"), tlv(0xA0, tlv(0x04, info))),
                     tlv(0xA0, cert.cert.der), tlv(0x31, signer))
        token = tlv(0x30, oid(b"1.2.840.113549.1.7.2"), tlv(0xA0, signed))
        return tlv(0x30, tlv(0x30, tlv(0x02, b"\x00")), token)


@pytest.fixture(scope="module")
def clock():
    t = TestCert("Zegar", purposes=(b"1.3.6.1.5.5.7.3.8",), critical=True)
    yield t
    t.close()


def test_timestamp(tmp_path, rsa, clock):
    tsa = TSA(clock)
    path = make(tmp_path / "a.pdf")
    try:
        sign(path, rsa, url=tsa.url)
    finally:
        tsa.close()
    [(a, b, end, der)] = signatures(path)
    assert der == rsa.cert.der and end == os.path.getsize(path)
    raw = bytes.fromhex(open(path, "rb").read()[a + 1:b - 1].decode())
    assert cms._oid(cms._OID_TIMESTAMP) in raw and clock.cert.der in raw
    [body] = tsa.requests                                   # wychodzi tylko skrót podpisu, bez danych użytkownika
    assert len(body) < 120
    assert "Żaneta".encode() not in body and b"Cookie" not in str(tsa.headers).encode()


@pytest.mark.parametrize("spoil", ["status", "imprint", "signature", "http"])
def test_bad_timestamp_is_refused(tmp_path, rsa, clock, spoil):
    tsa = TSA(clock, spoil)
    path = make(tmp_path / "a.pdf")
    try:
        with pytest.raises(cms.SignError) as e:
            sign(path, rsa, url=tsa.url)
    finally:
        tsa.close()
    assert e.value.code == "timestamp"


def test_no_timestamp_server(tmp_path, rsa, monkeypatch):
    path = make(tmp_path / "a.pdf")
    real = cms.timestamped
    monkeypatch.setattr(cms, "timestamped", lambda raw, url: real(raw, url, 3))
    with pytest.raises(cms.SignError) as e:
        sign(path, rsa, url="http://127.0.0.1:9/")
    assert e.value.code == "timestamp"


# -------------------------------------------------------------------------------------- zapis

def test_write_pdf_signs_the_final_file(tmp_path, rsa):
    src = pdfcore.open_source(make(tmp_path / "a.pdf", 2), 1)
    items = [pdfcore.PageItem.make(src.sid, i) for i in (1, 0)]
    free: "list[bool]" = []

    def finish(tmp: str) -> None:
        def probe():
            free.append(pdfcore.FITZ_LOCK.acquire(timeout=2))
            if free[-1]:
                pdfcore.FITZ_LOCK.release()
        t = threading.Thread(target=probe)
        t.start()
        t.join()
        sign(tmp, rsa)

    out = str(tmp_path / "b.pdf")
    pdfcore.write_pdf(items, {src.sid: src}, out, finish=finish)
    assert free == [True]                                   # w czasie pytania o PIN okno może rysować strony
    assert len(signatures(out)) == 1
    d = fitz.open(out)
    assert d[0].get_text().strip() == "strona 2"
    d.close()


def test_whole_source_keeps_its_signature(tmp_path, rsa, ec):
    path = make(tmp_path / "a.pdf", 2)
    sign(path, rsa)
    src = pdfcore.open_source(path, 1)
    items = [pdfcore.PageItem.make(src.sid, i) for i in range(2)]
    out = str(tmp_path / "b.pdf")
    pdfcore.write_pdf(items, {src.sid: src}, out, finish=lambda tmp: sign(tmp, ec))
    assert [x[3] for x in signatures(out)] == [rsa.cert.der, ec.cert.der]
    assert open(out, "rb").read().startswith(open(path, "rb").read())


def test_failure_leaves_the_old_file(tmp_path):
    src = pdfcore.open_source(make(tmp_path / "a.pdf"), 1)
    out = tmp_path / "b.pdf"
    out.write_bytes(b"stary")
    for exc in (pdfcore.PdfError("x"), pdfcore.Cancelled()):
        def finish(tmp, exc=exc):
            raise exc
        with pytest.raises(type(exc)):
            pdfcore.write_pdf([pdfcore.PageItem.make(src.sid, 0)], {src.sid: src}, str(out), finish=finish)
    assert out.read_bytes() == b"stary" and sorted(os.listdir(tmp_path)) == ["a.pdf", "b.pdf"]


def test_source_file_can_be_signed_in_place(tmp_path, rsa):
    path = make(tmp_path / "a.pdf")
    src = pdfcore.open_source(path, 1)
    pdfcore.write_pdf([pdfcore.PageItem.make(src.sid, 0)], {src.sid: src}, path, finish=lambda tmp: sign(tmp, rsa))
    assert len(signatures(path)) == 1


def test_document_built_anew(tmp_path, rsa):
    """Złożona od nowa strona z podpisem: po starym podpisie zostaje sam znak, a wolne pole dalej da się podpisać."""
    QApplication.instance() or QApplication([])
    path = str(tmp_path / "a.pdf")
    d = fitz.open()
    p = d.new_page(width=400, height=500)
    xs = []
    for i, name in enumerate(("Pierwszy", "Drugi")):
        x = d.get_new_xref()
        d.update_object(x, f"<</Type/Annot/Subtype/Widget/FT/Sig/T({name})/F 4/Rect[50 {100 + 100 * i} 250 {160 + 100 * i}]/P {p.xref} 0 R>>")
        xs.append(f"{x} 0 R")
    d.xref_set_key(p.xref, "Annots", f"[{' '.join(xs)}]")
    d.xref_set_key(d.pdf_catalog(), "AcroForm", f"<</Fields[{' '.join(xs)}]>>")
    d.save(path)
    d.close()
    look = mark.look("Podpisano", "Pierwszy", "dziś", size=(200, 60))
    sign(path, rsa, mark=pdf.Mark(look, field=(0, 0)))
    src, other = pdfcore.open_source(path, 1), pdfcore.open_source(make(tmp_path / "x.pdf"), 2)
    items = [pdfcore.PageItem.make(other.sid, 0), pdfcore.PageItem.make(src.sid, 0)]
    [f] = pdf.free_fields(src.doc, 0)
    assert (f.nth, f.name) == (0, "Drugi")
    sources = {src.sid: src, other.sid: other}
    plain, out = str(tmp_path / "p.pdf"), str(tmp_path / "b.pdf")
    pdfcore.write_pdf(items, sources, plain)
    assert b"ByteRange" not in open(plain, "rb").read()
    pdfcore.write_pdf(items, sources, out, finish=lambda tmp: sign(tmp, rsa, mark=pdf.Mark(look, field=(1, f.nth))))
    [(_a, _b, end, _der)] = signatures(out)
    d = fitz.open(out)
    assert end == os.path.getsize(out)
    assert [(w.field_name, w.is_signed) for w in d[1].widgets()] == [("Drugi", True)]
    assert [a.type[1] for a in d[1].annots()] == ["Stamp"]
    box = fitz.Rect(50, 340, 250, 400)                      # znak pierwszego podpisu: jak w pliku źródłowym
    assert d[1].get_pixmap(clip=box).samples == src.doc[0].get_pixmap(clip=box).samples
    assert len(set(d[1].get_pixmap(clip=box).samples)) > 20
    d.close()
