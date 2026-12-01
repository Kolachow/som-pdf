"""Proces renderujący miniatury i podglądy.

PyMuPDF trzyma GIL przez cały czas pracy MuPDF, więc renderowanie w wątku zamrażałoby interfejs
przy ciężkich stronach. Dlatego strony renderuje osobny proces z własnymi kopiami dokumentów.
Moduł nie importuje Qt (w wersji .exe dba o to hak rth_mpchild.py).

Protokół (krotki przez multiprocessing.Pipe):
  → ("open", sid, path, data|None, password|None, stamp|None)   bez odpowiedzi
       stamp = (rozmiar, mtime_ns): plik niezmieniony – proces czyta go sam, bez przesyłania bajtów
  → ("version", sid, numer, edit.overlay.Version)               bez odpowiedzi
       zmieniona wersja strony pod podanym numerem (powtórzone polecenie nic nie robi)
  → ("close", sid)                                              bez odpowiedzi
  → ("thumb", key, sid, page, long_side_px)       ← ("thumb", key, w, h, stride, samples)
  → ("preview", job_id, sid, page, scale, clip)   ← ("preview", job_id, w, h, stride, samples, scale, clip)
  → ("quit",)
  błąd renderowania                               ← ("error", kind, key_or_job_id, opis)
"""
from __future__ import annotations

import os


def _open(fitz, path, data, password, stamp):
    if data is None and stamp is not None:
        st = os.stat(path)
        if (st.st_size, st.st_mtime_ns) == tuple(stamp):
            with open(path, "rb") as fh:          # bez trzymania uchwytu pliku
                data = fh.read()
    if data is not None:
        doc = fitz.open(stream=data, filetype="pdf")
    else:
        doc = fitz.open(path, filetype="pdf")
    if password:
        doc.authenticate(password)
    return doc


def worker_main(conn) -> None:
    import pymupdf as fitz

    from .pdfcore import render_page, render_page_fit

    try:
        fitz.TOOLS.mupdf_display_errors(False)
        fitz.TOOLS.mupdf_display_warnings(False)
    except Exception:
        pass

    docs: dict = {}
    while True:
        try:
            msg = conn.recv()
        except (EOFError, OSError):
            break
        op = msg[0]
        if op == "quit":
            break
        reply = None
        try:
            if op == "open":
                sid, path, data, password = msg[1], msg[2], msg[3], msg[4]
                stamp = msg[5] if len(msg) > 5 else None
                old = docs.pop(sid, None)
                if old is not None:
                    old.close()
                docs[sid] = _open(fitz, path, data, password, stamp)
            elif op == "version":
                from .edit import overlay
                overlay.add_version(docs[msg[1]], msg[2], msg[3])
            elif op == "close":
                doc = docs.pop(msg[1], None)
                if doc is not None:
                    doc.close()
            elif op == "thumb":
                _, key, sid, page, long_side = msg
                pix = render_page_fit(docs[sid], page, long_side)
                reply = ("thumb", key, pix.width, pix.height, pix.stride, pix.samples)
                del pix
            elif op == "preview":
                _, job_id, sid, page, scale, clip = msg
                doc = docs[sid]
                pr = doc[page].rect
                r = pr if clip is None else (fitz.Rect(clip) & pr)
                if r.is_empty:
                    r = pr
                pix = render_page(doc, page, scale, None if clip is None else r)
                actual = pix.width / max(r.width, 1e-6)
                reply = ("preview", job_id, pix.width, pix.height, pix.stride, pix.samples, actual,
                         None if clip is None else (r.x0, r.y0, r.x1, r.y1))
                del pix
        except Exception as exc:  # uszkodzony plik lub strona nie zatrzymuje procesu
            if op in ("thumb", "preview"):
                reply = ("error", op, msg[1], repr(exc))
        if reply is not None:
            try:
                conn.send(reply)
            except (EOFError, OSError):
                break
    for doc in docs.values():
        try:
            doc.close()
        except Exception:
            pass
