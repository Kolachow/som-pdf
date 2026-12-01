"""Szybki test działania silnika PDF (uruchamiany: SoMPDF.exe --selftest)."""
from __future__ import annotations

import os
import shutil
import sys
import tempfile


def _render_check(path: str) -> bool:
    """Uruchamia proces renderujący tak jak program i prosi o jedną miniaturę."""
    import multiprocessing

    from . import renderproc
    os.environ["PYINSTALLER_SUPPRESS_SPLASH_SCREEN"] = "1"
    ctx = multiprocessing.get_context("spawn")
    a, b = ctx.Pipe()
    pr = ctx.Process(target=renderproc.worker_main, args=(b,), daemon=True)
    pr.start()
    b.close()
    ok = False
    try:
        a.send(("open", 1, path, None, None, None))
        a.send(("thumb", "k", 1, 0, 128))
        if a.poll(60):
            r = a.recv()
            ok = r[0] == "thumb" and r[2] > 0 and r[3] > 0 and len(r[5]) == r[4] * r[3]
        a.send(("quit",))
    finally:
        pr.join(5)
        if pr.is_alive():
            pr.terminate()
    return ok


def _image_check(tmp: str) -> "list[str]":
    """Zamiana obrazów w procesie pomocniczym – tak jak przy dodawaniu w programie. Zwraca formaty, które zawiodły."""
    import struct

    import pymupdf as fitz
    from PIL import Image

    from . import importers
    from .importers import ghost
    from .importers.service import ConvertService
    color = (200, 30, 40)
    im = Image.new("RGB", (60, 40), color)
    for name, kw in (("a.png", {}), ("a.jpg", {"quality": 95}), ("a.bmp", {}), ("a.gif", {}), ("a.tif", {}),
                     ("a.webp", {"lossless": True}), ("a.avif", {"quality": 95}), ("a.pcx", {})):
        im.save(os.path.join(tmp, name), **kw)
    with open(os.path.join(tmp, "a.psd"), "wb") as fh:
        fh.write(struct.pack(">4sH6xHIIHHIIIH", b"8BPS", 1, 3, 40, 60, 8, 3, 0, 0, 0, 0)
                 + b"".join(bytes([c]) * 2400 for c in color))
    with open(os.path.join(tmp, "a.svg"), "w", encoding="utf-8") as fh:        # tekst wymaga Qt i czcionek w procesie pomocniczym
        fh.write('<svg xmlns="http://www.w3.org/2000/svg" width="600" height="400"><rect width="600" height="400" fill="#c81e28"/>'
                 '<text x="300" y="350" font-family="Arial" font-size="40">SoM PDF – żółć</text></svg>')
    with open(os.path.join(tmp, "a.eps"), "wb") as fh:
        fh.write(b"%!PS-Adobe-3.0 EPSF-3.0\n%%BoundingBox: 0 0 600 400\n200 255 div 30 255 div 40 255 div setrgbcolor "
                 b"0 0 600 400 rectfill 0 setgray /Helvetica 20 selectfont 50 50 moveto (SoM EPS) show\n")
    with open(os.path.join(tmp, "a.pcl"), "wb") as fh:
        fh.write(b"\x1bE\x1b&l0E\x1b*v6W\x00\x03\x00\x08\x08\x08\x1b*v200a30b40c1I\x1b*v1S\x1b*p0x0Y"
                 b"\x1b*c900a900b0P\x1bE")
    service = ConvertService()
    bad = []
    try:
        for fmt in importers.FORMATS[1:]:
            if fmt.handler == "ghost" and not ghost.available():
                continue                                    # kopia zbudowana bez biblioteki EPS/PCL
            path = os.path.join(tmp, "a" + fmt.exts[0])
            try:
                done = service.convert(path, importers.detect(path))
                with fitz.open("pdf", done.pdf) as doc:
                    pixel = doc[0].get_pixmap().pixel(20, 20)
                    if fmt.id == "eps" and "SoM EPS" not in doc[0].get_text():
                        bad.append("eps: brak tekstu")
                    if fmt.id == "svg" and "żółć" not in doc[0].get_text():
                        bad.append("svg: brak tekstu")
                if any(abs(a - b) > 6 for a, b in zip(pixel, color)):
                    bad.append(f"{fmt.id} {pixel}")
            except Exception as exc:
                bad.append(f"{fmt.id} {exc!r}")
    finally:
        service.kill()
    return bad


def _print_check() -> bool:
    """Proces drukujący odpowiada (drukować nie trzeba)."""
    from .printing import PrintError
    from .printing.service import PrintService
    service = PrintService()
    try:
        ok = isinstance(service.printers(), list)
        try:
            service.caps("SoM PDF – drukarka, której nie ma")
        except PrintError as exc:
            return ok and exc.code == "printer"
        return False
    finally:
        service.close()


def _share_check(path: str, tmp: str) -> "list[str]":
    """Przekazywanie pliku: obiekty arkusza „Udostępnij” i proces pocztowy (bez otwierania okien)."""
    import ctypes
    import threading
    import time

    from .sharing import mail, mailto, winshare
    bad = []
    try:
        box: list = []
        t = threading.Thread(target=lambda: box.append(winshare.file(path)))
        t.start()
        t.join(30)
        winshare._com().RoInitialize(1)
        out = winshare.P()
        with winshare._HString("Windows.ApplicationModel.DataTransfer.DataPackage") as h:
            winshare._check(winshare._com().RoActivateInstance(h, ctypes.byref(out)), "activate")
        winshare.fill(winshare.Ptr(out).query("61ebf5c7-efea-4346-9554-981d7e198ffe"), box, "SoM PDF")
        if not winshare.supported():
            bad.append("windows")
    except Exception as exc:
        bad.append(f"windows {exc!r}")
    # nieistniejąca biblioteka: proces ma się uruchomić i zgłosić błąd
    compose = mail.Compose(mail.Client("test", os.path.join(tmp, "nie ma.dll")), path, "SoM PDF")
    end = time.monotonic() + 30
    while compose.result() is None and time.monotonic() < end:
        time.sleep(0.05)
    if compose.result() != 2:
        bad.append("mail")
    with mailto._apartment():                               # lista programów pocztowych (może być pusta)
        try:
            mailto._handlers("mailto")
        except (mailto.ShareError, OSError, AttributeError) as exc:
            bad.append(f"mailto {exc!r}")
    return bad


def _language_check() -> "list[str]":
    """Języki, których brakuje w zbudowanym programie (pusta lista = wszystkie są)."""
    from . import i18n
    want = len(i18n._catalog(i18n.FALLBACK)[0])
    return [c for c in i18n.LANGUAGES if c != i18n.SOURCE and len(i18n._catalog(c)[0]) < want]


def _report(out: "list[str]", result: int) -> int:
    report = "\n".join(out)
    try:
        with open(os.path.join(os.environ.get("TEMP", "."), "spinacz_selftest.txt"), "w", encoding="utf-8") as fh:
            fh.write(report + f"\nexit={result}\n")
    except Exception:
        pass
    if sys.stdout:
        try:
            print(report)
        except Exception:
            pass
    return result


def _edit_check(path: str, tmp: str) -> bool:
    """Dopisanie tekstu, figury, znaku wodnego i podpisu; po zapisie są w pliku i dalej dają się poprawiać. Potem zmiana
    oryginalnych obiektów strony: przesunięcie, kolor, usunięcie, wyjęcie z treści i nowy wpis z czcionką zastępczą."""
    from dataclasses import replace

    from PySide6.QtGui import QColor, QGuiApplication, QImage

    from . import pdfcore
    from .editor import signature, typeset, watermark
    from .editor.objects import ARROW, RECT, TEXT, Obj, ink
    from .editor.session import Session
    from .models import Workspace
    app = QGuiApplication.instance() or QGuiApplication([])

    class Render:
        def add_version(self, *_a) -> None:
            pass

    def opened(p: str):
        src = pdfcore.open_source(p, 0)
        ws = Workspace()
        ws.register(src)
        ws.apply("", items=[pdfcore.PageItem.make(src.sid, 0)], order=(src.sid,))
        return src, ws, Session(ws, Render())
    src, ws, s = opened(path)
    it = ws.items[0]
    img = QImage(20, 10, QImage.Format_ARGB32)
    img.fill(QColor(200, 30, 40, 128))
    objs = (typeset.measured(Obj(TEXT, 72, 200, 1, 1, text="Zażółć – Привет", font=typeset.default_family(), size=18)),
            Obj(RECT, 72, 300, 90, 40, fill="#FFFF00"), Obj(ARROW, 72, 400, 90, 40), ink([[(80, 500), (120, 520), (160, 490)]]),
            signature.Signature(signature.IMAGE, image=img).obj(s.images),
            watermark.build(watermark.Settings(text="SoM", font=typeset.default_family()), *src.page_sizes[0], 0, s.images))
    s.page(it)
    s.set({it.uid: objs})
    out = os.path.join(tmp, "edycja.pdf")
    pdfcore.write_pdf([replace(it, page=s.result()[it.uid])], ws.registry, out)
    again, ws2, s2 = opened(out)
    text = again.doc[0].get_text()
    found = s2.objs(ws2.items[0])
    ok = ("Zażółć – Привет" in text and "SoM" in text and "strona 1" in text and sorted(o.kind for o in found) == sorted(o.kind for o in objs)
          and again.doc[0].get_pixmap().pixel(100, 320) == (255, 255, 0))
    src.close()
    again.close()
    return bool(ok and _content_check(tmp, opened) and app)


def _content_check(tmp: str, opened) -> bool:
    from dataclasses import replace

    import pymupdf as fitz

    from . import pdfcore
    path, out = os.path.join(tmp, "rysunek.pdf"), os.path.join(tmp, "rysunek2.pdf")
    doc = fitz.open()
    page = doc.new_page(width=300, height=300)
    for x, color in ((10, (1, 0, 0)), (110, (0, 1, 0)), (210, (0, 0, 1))):
        page.draw_rect((x, 10, x + 40, 50), color=None, fill=color)
    page.insert_text((20, 250), "Ala ma kota", fontsize=20)
    doc.save(path)
    doc.close()
    src, ws, s = opened(path)
    it = ws.items[0]
    c = s.content(it)
    red, green, blue, line = (c.obj(i) for i in c.tops())
    free = c.lifted(replace(blue, y=blue.y + 100), s.images)
    img, place = c.sprite([red, green], s.images, 1.0)
    s.set({it.uid: (replace(red, y=red.y + 100, fill="#FFFF00"), replace(green, part=green.part._replace(removed=True)),
                    replace(blue, part=blue.part._replace(removed=True)), free, c.retyped(line, "Ola ma żółwia"))})
    pdfcore.write_pdf([replace(it, page=s.result()[it.uid])], ws.registry, out)
    s.close()
    src.close()
    with fitz.open(out) as doc:
        pix, text = doc[0].get_pixmap(), doc[0].get_text()
        got = [pix.pixel(*p) for p in ((30, 30), (130, 30), (230, 30), (30, 130), (230, 130))]
    return got == [(255, 255, 255)] * 3 + [(255, 255, 0), (0, 0, 255)] and place.width() > 130 and not img.isNull() and         "Ola ma żółwia" in text and "kota" not in text


def _sign_check() -> bool:
    """Podpis cyfrowy bez klucza: lista certyfikatów, wygląd znaku i odmowa dla certyfikatu spoza Windows."""
    import datetime

    from .esign import cms, dialog, mark
    cms.certificates()
    look = mark.look("Podpisano cyfrowo", "Żaneta – Привет", "1.12.2026")
    now = datetime.datetime.now(datetime.timezone.utc)
    try:
        cms.Signer.of(cms.Certificate("", "", now, now, b"x"))
    except cms.SignError as exc:
        return exc.code == "gone" and bool(look and look.content) and bool(dialog.error_text(exc))
    return False


def run_selftest() -> int:
    import pymupdf as fitz

    from . import pdfcore
    from .pdfcore import PageItem

    tmp = tempfile.mkdtemp(prefix="spinacz_selftest_")
    out = []
    try:
        paths = []
        for name, n in (("a.pdf", 3), ("b.pdf", 2)):
            d = fitz.open()
            for i in range(n):
                pg = d.new_page()
                pg.insert_text((72, 72), f"{name} strona {i + 1}", fontsize=20)
            p = os.path.join(tmp, name)
            d.save(p)
            d.close()
            paths.append(p)
        srcs = [pdfcore.open_source(p, i) for i, p in enumerate(paths)]
        reg = {s.sid: s for s in srcs}
        items = [PageItem.make(srcs[1].sid, 1), PageItem.make(srcs[0].sid, 0, 90), PageItem.make(srcs[0].sid, 2)]
        merged = os.path.join(tmp, "merged.pdf")
        pdfcore.write_pdf(items, reg, merged)
        d = fitz.open(merged)
        ok = d.page_count == 3 and "b.pdf strona 2" in d[0].get_text() and d[1].rotation == 90
        out.append(f"merge: {'OK' if ok else 'BŁĄD'}")
        d.close()
        groups = [[PageItem.make(srcs[0].sid, 0)], [PageItem.make(srcs[0].sid, 1), PageItem.make(srcs[0].sid, 2)]]
        names = pdfcore.split_names("{nazwa}_{nr}", "a", [[0], [1, 2]])
        written = pdfcore.write_split(groups, names, tmp, reg)
        ok2 = [fitz.open(p).page_count for p in written] == [1, 2]
        out.append(f"split: {'OK' if ok2 else 'BŁĄD'}")
        ok3 = _render_check(paths[0])
        out.append(f"render: {'OK' if ok3 else 'BŁĄD'}")
        bad = _image_check(tmp)
        out.append("image: " + (f"BŁĄD {bad}" if bad else "OK"))
        from .importers import ghost
        out.append("eps/pcl: " + ("OK" if ghost.available() else "brak biblioteki"))
        printing = _print_check()
        out.append(f"print: {'OK' if printing else 'BŁĄD'}")
        unshared = _share_check(paths[0], tmp)
        out.append("share: " + (f"BŁĄD {unshared}" if unshared else "OK"))
        editing = _edit_check(paths[0], tmp)
        out.append(f"edit: {'OK' if editing else 'BŁĄD'}")
        signing = _sign_check()
        out.append(f"sign: {'OK' if signing else 'BŁĄD'}")
        missing = _language_check()
        out.append("languages: " + (f"BŁĄD {missing}" if missing else "OK"))
        result = 0 if ok and ok2 and ok3 and not bad and printing and editing and signing and not unshared and not missing else 1
    except Exception as exc:  # pragma: no cover
        out.append(f"wyjątek: {exc!r}")
        result = 2
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return _report(out, result)


def run_update_selftest() -> int:
    """Aktualizacje w zbudowanym programie (SoMPDF.exe --selftest-update): rozpoznanie kopii, sprawdzenie, pobranie
    i pełna weryfikacja ostatniego wydania z GitHub. Niczego nie instaluje, pobiera do folderu tymczasowego."""
    import dataclasses

    from .update import engine, winapi
    from .update.release import Version
    tmp = tempfile.mkdtemp(prefix="sompdf_update_")
    cfg = dataclasses.replace(engine.default_config(), current=Version(0, 0, 1),
                              folder=os.path.join(tmp, "SoMPDF", "Update"))
    out = [f"kopia: {engine.kind(cfg)}, Internet: {winapi.online()}, trwa aktualizacja: {engine.in_progress()}"]
    try:
        r = engine.check(cfg, 10)
        out.append(f"wydanie: {r.version if r else None}")
        if r is not None:
            engine.download(cfg, r)
            with engine.verify(cfg, r.version) as f:
                out.append(f"plik: {os.path.basename(f.path)} {f.size} B – podpisy OK")
        result = 0
    except Exception as exc:
        out.append(f"BŁĄD: {type(exc).__name__}: {exc}")
        result = 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return _report(out, result)
