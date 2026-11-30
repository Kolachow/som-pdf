"""Pomocnicze do testów aktualizacji: jednorazowe klucze i podpisy .issig, lokalny serwer wydań (127.0.0.1)."""
from __future__ import annotations

import ctypes
import hashlib
import http.server
import os
import threading
import time
from ctypes import c_ulong, c_void_p, c_wchar_p

from spinacz.update import issig, release
from spinacz.update.release import Release, Version
from spinacz.update.trust import Key

bcrypt = ctypes.WinDLL("bcrypt")
bcrypt.BCryptOpenAlgorithmProvider.argtypes = [c_void_p, c_wchar_p, c_wchar_p, c_ulong]
bcrypt.BCryptGenerateKeyPair.argtypes = [c_void_p, c_void_p, c_ulong, c_ulong]
bcrypt.BCryptFinalizeKeyPair.argtypes = [c_void_p, c_ulong]
bcrypt.BCryptExportKey.argtypes = [c_void_p, c_void_p, c_wchar_p, c_void_p, c_ulong, c_void_p, c_ulong]
bcrypt.BCryptSignHash.argtypes = [c_void_p, c_void_p, c_void_p, c_ulong, c_void_p, c_ulong, c_void_p, c_ulong]


class Signer:
    """Jednorazowy klucz ECDSA P-256 żyjący tylko w trakcie testów."""

    def __init__(self):
        alg, self.h = c_void_p(), c_void_p()
        assert bcrypt.BCryptOpenAlgorithmProvider(ctypes.byref(alg), "ECDSA_P256", None, 0) == 0
        assert bcrypt.BCryptGenerateKeyPair(alg, ctypes.byref(self.h), 256, 0) == 0
        assert bcrypt.BCryptFinalizeKeyPair(self.h, 0) == 0
        buf, n = ctypes.create_string_buffer(200), c_ulong()
        assert bcrypt.BCryptExportKey(self.h, None, "ECCPUBLICBLOB", buf, 200, ctypes.byref(n), 0) == 0
        x, y = buf.raw[8:40].hex(), buf.raw[40:72].hex()
        self.key = Key(issig.key_id(x, y), x, y)

    def sign(self, content: bytes, name: str) -> bytes:
        sha = hashlib.sha256(content).hexdigest()
        digest = issig.hash_to_sign(name, len(content), sha)
        sig, n = ctypes.create_string_buffer(64), c_ulong()
        assert bcrypt.BCryptSignHash(self.h, None, digest, len(digest), sig, 64, ctypes.byref(n), 0) == 0
        return (f'format issig-v2\r\nfile-name "{name}"\r\nfile-size {len(content)}\r\nfile-hash {sha}\r\n'
                f'file-tag ""\r\nkey-id {self.key.key_id}\r\nsig-r {sig.raw[:32].hex()}\r\n'
                f'sig-s {sig.raw[32:].hex()}\r\n').encode("ascii")


class Server:
    """Serwer wydań: files[ścieżka] = bajty albo funkcja(handler). Zapisuje żądania w hits."""

    def __init__(self):
        self.files: dict = {}
        self.hits: list[str] = []
        outer = self

        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                outer.hits.append(self.path)
                f = outer.files.get(self.path)
                try:
                    if f is None:
                        self.send_error(404)
                    elif callable(f):
                        f(self)
                    else:
                        self.send_response(200)
                        self.send_header("Content-Length", str(len(f)))
                        self.end_headers()
                        self.wfile.write(f)
                except OSError:
                    pass

        class S(http.server.ThreadingHTTPServer):
            daemon_threads = True

            def handle_error(self, *a):
                pass

        self.s = S(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.s.server_address[1]}"
        threading.Thread(target=self.s.serve_forever, daemon=True).start()

    def close(self):
        self.s.shutdown()
        self.s.server_close()

    def publish(self, signer: Signer, version: str, data: bytes, *, minbuild: int = 10000) -> Release:
        """Wystawia wydanie: opis, instalator i podpisy."""
        v = Version.parse(version)
        name = release.setup_name(v)
        r = Release(v, name, len(data), hashlib.sha256(data).hexdigest(), minbuild, "2026-11-30")
        d = release.build_description(r)
        self.files["/releases/latest/download/latest.txt"] = d
        self.files["/releases/latest/download/latest.txt.issig"] = signer.sign(d, "latest.txt")
        self.files[f"/releases/download/v{v}/{name}"] = data
        self.files[f"/releases/download/v{v}/{name}.issig"] = signer.sign(data, name)
        return r


def slow(data: bytes, delay: float = 0.05, chunk: int = 65536):
    """Odpowiedź wysyłana porcjami."""

    def handler(h):
        h.send_response(200)
        h.send_header("Content-Length", str(len(data)))
        h.end_headers()
        for i in range(0, len(data), chunk):
            h.wfile.write(data[i:i + chunk])
            h.wfile.flush()
            time.sleep(delay)

    return handler


def redirect(url: str, code: int = 302):
    def handler(h):
        h.send_response(code)
        h.send_header("Location", url)
        h.send_header("Content-Length", "0")
        h.end_headers()

    return handler


def fake_setup(size: int = release.MIN_SIZE + 4321) -> bytes:
    return b"MZ" + os.urandom(64) * (size // 64) + b"x" * (size % 64)
