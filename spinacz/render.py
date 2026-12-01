"""Usługa renderowania: kolejka zadań, proces renderujący i pamięć podręczna miniatur.

Wątek pośredniczący (dispatcher) wysyła do procesu renderującego (renderproc.py) jedno zadanie
naraz i czeka na wynik – oczekiwanie na potok zwalnia GIL, więc interfejs pozostaje płynny
nawet przy bardzo ciężkich stronach. Kolejność:
  1. polecenia sterujące (otwórz / zamknij dokument),
  2. podglądy – najpierw ostre wycinki (detail), potem całe strony (base),
  3. miniatury – LIFO (najświeższe żądania = strony widoczne teraz), z odrzucaniem
     niewidocznych (retain).
Zadanie, które trwa za długo, przerywamy (restart procesu). Gdy proces renderujący ulegnie
awarii w trakcie zadania, strona zostaje oznaczona jako nieczytelna; awaria „na biegu jałowym”
nikogo nie obciąża. Proces jest powiązany z programem (Job Object), więc nie przeżyje go.
"""
from __future__ import annotations

import itertools
import multiprocessing
import os
import sys
import threading
import time
from collections import OrderedDict, deque
from dataclasses import replace

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QImage, QPixmap

from .pdfcore import SourceDoc

# Rozmiary (dłuższy bok w pikselach), w jakich renderujemy miniatury.
BUCKETS = (128, 192, 288, 432)
CACHE_BUDGET = 320 * 1024 * 1024  # bajty
MAX_PENDING = 600
MAX_RESTARTS = 20                 # kolejnych awarii bez żadnego udanego zadania
JOB_TIMEOUT = {"thumb": 20.0, "preview": 45.0}


class _Timeout(EOFError):
    """Zadanie trwało za długo (to nie awaria procesu)."""


def bucket_for(px: float) -> int:
    for b in BUCKETS:
        if px <= b:
            return b
    return BUCKETS[-1]


def _qimage(w: int, h: int, stride: int, samples: bytes) -> QImage:
    n = stride // max(w, 1)
    fmt = QImage.Format_RGB888 if n == 3 else QImage.Format_RGBA8888 if n == 4 else QImage.Format_Grayscale8
    return QImage(samples, w, h, stride, fmt).copy()


# --------------------------------------------------------------------------
# Windows: proces potomny ginie razem z programem (Job Object „kill on close”)
# --------------------------------------------------------------------------

_JOBS: "dict[bool, int]" = {}


def _bind_to_job(proc, spare_children: bool = False) -> None:
    """spare_children: programy uruchomione przez ten proces (poczta, sterownik drukarki) działają dalej."""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        import ctypes.wintypes as wt

        class _IO(ctypes.Structure):
            _fields_ = [(n, ctypes.c_ulonglong) for n in "abcdef"]

        class _BASIC(ctypes.Structure):
            _fields_ = [("a", ctypes.c_int64), ("b", ctypes.c_int64), ("LimitFlags", wt.DWORD),
                        ("c", ctypes.c_size_t), ("d", ctypes.c_size_t), ("e", wt.DWORD),
                        ("f", ctypes.c_size_t), ("g", wt.DWORD), ("h", wt.DWORD)]

        class _EXT(ctypes.Structure):
            _fields_ = [("basic", _BASIC), ("io", _IO), ("m1", ctypes.c_size_t), ("m2", ctypes.c_size_t),
                        ("m3", ctypes.c_size_t), ("m4", ctypes.c_size_t)]

        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.CreateJobObjectW.restype = wt.HANDLE
        if spare_children not in _JOBS:
            job = k32.CreateJobObjectW(None, None)
            info = _EXT()
            # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE, _SILENT_BREAKAWAY_OK
            info.basic.LimitFlags = 0x2000 | (0x1000 if spare_children else 0)
            if not job or not k32.SetInformationJobObject(wt.HANDLE(job), 9, ctypes.byref(info),
                                                          ctypes.sizeof(info)):
                return
            _JOBS[spare_children] = job
        k32.AssignProcessToJobObject(wt.HANDLE(_JOBS[spare_children]), wt.HANDLE(proc.sentinel))
    except Exception:
        pass


class RenderService(QObject):
    thumbReady = Signal(int, int)                          # sid, page
    previewReady = Signal(object, str, int, object, float, object)  # owner, kind, req, QImage, skala, clip
    previewFailed = Signal(object, str, int)               # owner, kind, req
    failed = Signal(int, int)                              # sid, page – strony nie da się wyrenderować

    def __init__(self):
        super().__init__()
        self._cache: "OrderedDict[tuple[int, int, int], QPixmap]" = OrderedDict()
        self._cache_bytes = 0
        self._images: dict[tuple[int, int, int], QImage] = {}
        self._img_lock = threading.Lock()

        self._cond = threading.Condition()
        self._control: deque = deque()
        self._sent: set = set()                  # (sid, zasób) wysłane do obecnego procesu
        self._previews: "OrderedDict[tuple, tuple]" = OrderedDict()
        self._queue: deque = deque()
        self._pending: set = set()
        self._sticky: set = set()
        self._wanted: dict = {}
        self._failed: set = set()                # (sid, page, bucket) – miniatury nie do wyrenderowania
        self._failed_preview: dict = {}          # (sid, page, kind) -> najmniejsza skala, która zawiodła
        self._slow: set = set()                  # zadania, które raz przekroczyły czas (druga próba dłużej)
        self._opened: dict[int, SourceDoc] = {}  # do ponownego otwarcia po restarcie
        self._inflight = None
        self._stop = False
        self._ready = False
        self._restarts = 0
        self._job_ids = itertools.count(1)
        self._send_lock = threading.Lock()
        self._proc = None
        self._conn = None

        self.thumbReady.connect(self._on_thumb_ready)
        self._thread = threading.Thread(target=self._run, name="spinacz-render", daemon=True)
        self._thread.start()

    # ================================================================ API
    @staticmethod
    def _open_msg(src: SourceDoc) -> tuple:
        # zawsze zawartość z pamięci: plik na dysku mógł zostać przeniesiony, zmieniony albo usunięty
        data = src.data if src.in_memory else None
        return ("open", src.sid, src.path, data, src.password, None)

    def add_source(self, src: SourceDoc) -> None:
        with self._cond:
            self._opened[src.sid] = src
            self._control.append(self._open_msg(src))
            self._cond.notify()

    def add_version(self, src: SourceDoc, pno: int) -> None:
        """Nowa wersja strony (edycja) – proces rysujący wykonuje ją na swoim egzemplarzu."""
        with self._cond:
            self._control.append(self._version_msg(src, pno - src.page_count))
            self._cond.notify()

    def _version_msg(self, src: SourceDoc, k: int) -> tuple:
        """Zasoby (czcionki, obrazy), które proces już ma, idą bez zawartości."""
        v = src.versions[k]

        def slim(resources):
            out = tuple(r._replace(objects=()) if (src.sid, r.name) in self._sent else r for r in resources)
            self._sent.update((src.sid, r.name) for r in resources)
            return out
        if v.overlay is not None:
            v = v._replace(overlay=v.overlay._replace(resources=slim(v.overlay.resources)))
        if v.delta is not None:
            v = v._replace(delta=replace(v.delta, resources=slim(v.delta.resources)))
        if v.notes is not None:
            v = v._replace(notes=v.notes._replace(changes=tuple(
                c._replace(looks=tuple(x and x._replace(resources=slim(x.resources)) for x in c.looks)) for c in v.notes.changes)))
        return "version", src.sid, src.page_count + k, v

    def forget_source(self, sid: int) -> None:
        with self._cond:
            self._opened.pop(sid, None)
            self._control.append(("close", sid))
            self._sent = {k for k in self._sent if k[0] != sid}
            self._queue = deque(k for k in self._queue if k[0] != sid)
            self._pending = {k for k in self._pending if k[0] != sid}
            self._sticky = {k for k in self._sticky if k[0] != sid}
            for key in [k for k in self._previews if self._previews[k][1] == sid]:
                del self._previews[key]
            self._cond.notify()
        with self._img_lock:
            for k in [k for k in self._images if k[0] == sid]:
                del self._images[k]
        for key in [k for k in self._cache if k[0] == sid]:
            pm = self._cache.pop(key)
            self._cache_bytes -= self._pm_bytes(pm)

    def thumbnail(self, sid: int, page: int, px: float, owner=None) -> "QPixmap | None":
        """Miniatura (może być w innym rozmiarze) albo None – wtedy zlecamy renderowanie.
        `owner` – widok, który później zawęża kolejkę metodą retain(); bez niego żądanie
        nie jest odrzucane."""
        b = bucket_for(px)
        key = (sid, page, b)
        pm = self._cache.get(key)
        if pm is not None:
            self._cache.move_to_end(key)
            return pm
        if not self._page_failed(sid, page):
            self._request(key, sticky=owner is None)
        for other in sorted(BUCKETS, key=lambda x: abs(x - b)):
            pm = self._cache.get((sid, page, other))
            if pm is not None:
                return pm
        return None

    def _page_failed(self, sid: int, page: int) -> bool:
        return (sid, page, BUCKETS[0]) in self._failed

    def is_failed(self, sid: int, page: int) -> bool:
        fs = self._failed_preview.get((sid, page, "base"))
        return self._page_failed(sid, page) or (fs is not None and fs <= 1.0)

    def cached_any(self, sid: int, page: int) -> "QPixmap | None":
        for b in reversed(BUCKETS):
            pm = self._cache.get((sid, page, b))
            if pm is not None:
                return pm
        return None

    def retain(self, owner, keys) -> None:
        """Odrzuca z kolejki miniatury, których nie potrzebuje już żaden widok."""
        with self._cond:
            self._wanted[owner] = set(keys)
            keep = set().union(*self._wanted.values()) | self._sticky
            if self._inflight is not None and len(self._inflight) == 3:
                keep.add(self._inflight)
            drop = [k for k in self._queue if k not in keep]
            if drop:
                self._queue = deque(k for k in self._queue if k in keep)
                self._pending.difference_update(drop)

    def release(self, owner) -> None:
        with self._cond:
            self._wanted.pop(owner, None)

    def request_preview(self, owner, kind: str, sid: int, page: int, scale: float, clip=None) -> int:
        fs = self._failed_preview.get((sid, page, kind))
        if fs is not None and scale >= 0.7 * fs:
            return -1             # ta skala już zawiodła; mniejsze nadal próbujemy
        job_id = next(self._job_ids)
        with self._cond:
            self._previews.pop((id(owner), kind), None)
            self._previews[(id(owner), kind)] = (job_id, sid, page, scale, clip, owner, kind)
            self._cond.notify()
        return job_id

    def cancel_previews(self, owner) -> None:
        with self._cond:
            for key in [k for k in self._previews if k[0] == id(owner)]:
                del self._previews[key]

    def is_idle(self) -> bool:
        with self._cond:
            busy = bool(self._queue or self._previews or self._control or self._inflight is not None)
        with self._img_lock:
            busy = busy or bool(self._images)
        return not busy and self._ready

    def shutdown(self) -> None:
        """Szybkie zamknięcie – proces renderujący nie ma nic do zapisania, więc go nie oszczędzamy."""
        with self._cond:
            self._stop = True
            self._cond.notify_all()
        conn, proc = self._conn, self._proc
        try:
            if conn is not None:
                with self._send_lock:
                    conn.send(("quit",))
        except Exception:
            pass
        try:
            if proc is not None:
                proc.join(timeout=0.3)
                if proc.is_alive():
                    proc.terminate()
                    proc.join(timeout=1.0)
        except Exception:
            pass
        self._thread.join(timeout=1.0)

    # ===================================================== wewnętrzne (GUI)
    def _request(self, key, sticky: bool) -> None:
        with self._cond:
            if sticky:
                self._sticky.add(key)
            if key in self._pending:
                try:
                    self._queue.remove(key)
                except ValueError:
                    return          # właśnie się renderuje albo czeka na konwersję
                self._queue.appendleft(key)
                return
            self._pending.add(key)
            self._queue.appendleft(key)
            while len(self._queue) > MAX_PENDING:
                old = self._queue.pop()
                self._pending.discard(old)
                self._sticky.discard(old)
            self._cond.notify()

    @staticmethod
    def _pm_bytes(pm: QPixmap) -> int:
        return pm.width() * pm.height() * 4

    def _on_thumb_ready(self, sid: int, page: int) -> None:
        # konwersja QImage -> QPixmap musi odbyć się w wątku GUI
        with self._img_lock:
            items = [(k, v) for k, v in self._images.items() if k[0] == sid and k[1] == page]
            for k, _ in items:
                del self._images[k]
        for key, img in items:
            pm = QPixmap.fromImage(img)
            old = self._cache.pop(key, None)
            if old is not None:
                self._cache_bytes -= self._pm_bytes(old)
            self._cache[key] = pm
            self._cache_bytes += self._pm_bytes(pm)
        with self._cond:
            for key, _ in items:
                self._pending.discard(key)
                self._sticky.discard(key)
        while self._cache_bytes > CACHE_BUDGET and len(self._cache) > 1:
            _, pm = self._cache.popitem(last=False)
            self._cache_bytes -= self._pm_bytes(pm)

    # ================================================== wątek pośredniczący
    def _start_process(self) -> bool:
        from . import renderproc
        old = self._proc
        try:
            if old is not None and old.is_alive():
                old.terminate()
        except Exception:
            pass
        try:
            ctx = multiprocessing.get_context("spawn")
            parent, child = ctx.Pipe(duplex=True)
            # proces potomny zamrożonej aplikacji nie powinien pokazywać ekranu powitalnego
            os.environ["PYINSTALLER_SUPPRESS_SPLASH_SCREEN"] = "1"
            proc = ctx.Process(target=renderproc.worker_main, args=(child,), name="spinacz-renderer", daemon=True)
            proc.start()
            child.close()
            _bind_to_job(proc)
        except Exception:
            return False
        self._conn, self._proc = parent, proc
        with self._cond:
            # po (ponownym) starcie otwórz wszystkie znane dokumenty przed innymi poleceniami
            pending_opens = {c[1] for c in self._control if c[0] == "open"}
            reopen = []
            self._sent.clear()
            for sid, src in self._opened.items():
                if sid not in pending_opens:
                    reopen.append(self._open_msg(src))
                    # te same wersje mogą jeszcze czekać w kolejce – proces wykona każdą raz
                    reopen += [self._version_msg(src, k) for k in range(len(src.versions))]
            self._control = deque(reopen + list(self._control))
            self._ready = True
            self._cond.notify_all()
        return True

    def _next_job(self):
        if self._control:
            return "control", self._control.popleft()
        if self._previews:
            key = next((k for k in self._previews if k[1] == "detail"), None)
            job = self._previews.pop(key) if key is not None else self._previews.popitem(last=False)[1]
            return "preview", job
        return "thumb", self._queue.popleft()

    def _requeue(self, kind, job) -> None:
        with self._cond:
            if kind == "thumb":
                self._queue.appendleft(job)
            elif kind == "preview":
                self._previews.setdefault((id(job[5]), job[6]), job)
            elif kind == "control":
                self._control.appendleft(job)

    def _wait_reply(self, kind, job):
        limit = JOB_TIMEOUT[kind] * (4 if self._job_key(kind, job) in self._slow else 1)
        deadline = time.monotonic() + limit
        while not self._conn.poll(0.2):
            if self._stop:
                raise EOFError("stop")
            if time.monotonic() > deadline:
                try:
                    self._proc.terminate()     # przerywa renderowanie MuPDF
                except Exception:
                    pass
                raise _Timeout("timeout")
        return self._conn.recv()

    @staticmethod
    def _job_key(kind, job):
        if kind == "thumb":
            return ("thumb", job[0], job[1])
        return ("preview", job[1], job[2], job[6])

    def _run(self) -> None:
        if not self._start_process():
            with self._cond:
                self._ready = True
            return
        while True:
            with self._cond:
                while not self._stop and not (self._control or self._previews or self._queue):
                    self._cond.wait()
                if self._stop:
                    return
                kind, job = self._next_job()
                self._inflight = job if kind != "control" else None
            sent = False
            try:
                if self._proc is not None and not self._proc.is_alive():
                    raise EOFError("dead")
                if kind == "control":
                    with self._send_lock:
                        self._conn.send(job)
                    sent = True
                    continue
                if kind == "thumb":
                    sid, page, b = job
                    msg = ("thumb", job, sid, page, b)
                else:
                    job_id, sid, page, scale, clip, owner, pkind = job
                    msg = ("preview", job_id, sid, page, scale, clip)
                with self._send_lock:
                    self._conn.send(msg)
                sent = True
                reply = self._wait_reply(kind, job)
                self._restarts = 0
                self._handle_reply(kind, job, reply)
            except _Timeout:
                if self._stop:
                    return
                key = self._job_key(kind, job)
                if key not in self._slow and kind == "thumb":
                    # wolna, ale może poprawna strona – jeszcze raz, na końcu kolejki i z dłuższym limitem
                    self._slow.add(key)
                    with self._cond:
                        self._queue.append(job)
                else:
                    self._mark_failed(kind, job)
                if not self._start_process():          # przekroczenie czasu nie liczy się jako awaria
                    return
            except (EOFError, OSError, BrokenPipeError):
                if self._stop:
                    return
                if sent and kind != "control":
                    self._crashed(kind, job)
                else:
                    self._requeue(kind, job)       # zadanie nie dotarło – nie obwiniaj strony
                if not self._restart():
                    return
            except MemoryError:
                if kind != "control":
                    self._crashed(kind, job)
            finally:
                with self._cond:
                    self._inflight = None

    def _handle_reply(self, kind, job, reply) -> None:
        tag = reply[0]
        if tag == "thumb":
            _, key, w, h, stride, samples = reply
            img = _qimage(w, h, stride, samples)
            with self._img_lock:
                self._images[key] = img
            self.thumbReady.emit(key[0], key[1])
        elif tag == "preview":
            _, job_id, w, h, stride, samples, scale, clip = reply
            img = _qimage(w, h, stride, samples)
            _, sid, page, _s, _c, owner, pkind = job
            self.previewReady.emit(owner, pkind, job_id, img, scale, clip)
        elif tag == "error":
            self._mark_failed(kind, job)

    def _mark_failed(self, kind, job) -> None:
        if kind == "thumb":
            sid, page = job[0], job[1]
            with self._cond:
                # strona zawiodła – nie próbujemy jej w żadnym innym rozmiarze
                for b in BUCKETS:
                    k = (sid, page, b)
                    self._failed.add(k)
                    self._pending.discard(k)
                    self._sticky.discard(k)
                self._queue = deque(k for k in self._queue if (k[0], k[1]) != (sid, page))
            self.failed.emit(sid, page)
        elif kind == "preview":
            job_id, sid, page, scale, _c, owner, pkind = job
            k = (sid, page, pkind)
            self._failed_preview[k] = min(scale, self._failed_preview.get(k, scale))
            self.previewFailed.emit(owner, pkind, job_id)
            if pkind == "base" and scale <= 1.0:
                self.failed.emit(sid, page)

    def _crashed(self, kind, job) -> None:
        """Proces padł albo przekroczył czas podczas zadania – oznacz to zadanie."""
        self._mark_failed(kind, job)

    def _restart(self) -> bool:
        try:
            if self._proc is not None:
                self._proc.join(timeout=0.5)
        except Exception:
            pass
        self._restarts += 1
        if self._restarts > MAX_RESTARTS:
            with self._cond:
                self._stop = True
            return False
        return self._start_process()
