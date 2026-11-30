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


def _image_check(tmp: str) -> bool:
    """Konwersja zdjęcia w procesie pomocniczym – tak jak przy dodawaniu zdjęć w programie."""
    import concurrent.futures
    import multiprocessing

    from PIL import Image

    from . import pdfcore
    p = os.path.join(tmp, "zdjecie.jpg")
    Image.new("RGB", (60, 40), "white").save(p)
    os.environ["PYINSTALLER_SUPPRESS_SPLASH_SCREEN"] = "1"
    with concurrent.futures.ProcessPoolExecutor(1, mp_context=multiprocessing.get_context("spawn")) as ex:
        return ex.submit(pdfcore.image_to_pdf_bytes, p).result(timeout=60).startswith(b"%PDF")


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
        ok4 = _image_check(tmp)
        out.append(f"image: {'OK' if ok4 else 'BŁĄD'}")
        missing = _language_check()
        out.append("languages: " + (f"BŁĄD {missing}" if missing else "OK"))
        result = 0 if ok and ok2 and ok3 and ok4 and not missing else 1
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
