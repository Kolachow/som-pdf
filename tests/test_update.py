"""Aktualizacje: opis wydania, podpisy, pobieranie, weryfikacja, plan na następne uruchomienie."""
import dataclasses
import hashlib
import json
import os
import re
import socket
import sys
import threading
import time

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from spinacz.i18n import LANGUAGES  # noqa: E402
from spinacz.update import authenticode, engine, issig, pending, release, trust, winapi, winhttp  # noqa: E402
from spinacz.update.release import Release, Version  # noqa: E402
from update_helpers import Server, Signer, fake_setup, redirect, slow  # noqa: E402

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "update")


@pytest.fixture(scope="module")
def signer():
    return Signer()


@pytest.fixture
def server():
    s = Server()
    yield s
    s.close()


@pytest.fixture
def cfg(tmp_path, server, signer, monkeypatch):
    """Zainstalowana kopia 1.2.0 w folderze testowym; wydawca i zasoby .exe podstawione."""
    app = tmp_path / "app"
    app.mkdir()
    (app / "SoMPDF.exe").write_bytes(b"MZ")
    (app / "install.ini").write_text("[install]\nmode=user\n", encoding="utf-8")
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(winapi, "version_info", lambda path: (
        (*map(int, os.path.basename(path)[len("SoMPDF-Setup-"):-4].split(".")), 0), "SoM PDF"))
    monkeypatch.setattr(winapi, "other_windows", lambda exe: 0)
    monkeypatch.setattr(winapi, "elevated", lambda: False)
    return engine.Config(current=Version(1, 2, 0), exe=str(app / "SoMPDF.exe"), folder=str(tmp_path / "SoMPDF" / "Update"),
                         repo_url=server.url, keys=(signer.key,), allow_loopback=True, mutex="SoMPDFSetupUnitTest",
                         trusted=lambda f, c: True)


# ---------------------------------------------------------------- opis wydania
GOOD = Release(Version(1, 3, 0), "SoMPDF-Setup-1.3.0.exe", 34164039, "ab" * 32, 17763, "2026-12-01")


def test_description_round_trip():
    data = release.build_description(GOOD)
    assert release.parse_description(data) == GOOD
    assert release.parse_description(data + b"x-note=cokolwiek\n") == GOOD       # pola przyszłych wersji


@pytest.mark.parametrize("a, b", [
    (b"SoMPDF-release 1", b"SoMPDF-release 2"), (b"version=1.3.0", b"version=1.3"), (b"version=1.3.0", b"version=01.3.0"),
    (b"version=1.3.0", b"version=1.4.0"), (b"version=1.3.0", b"version=1.3.70000"),
    (b"SoMPDF-Setup-1.3.0.exe", b"..\\\\SoMPDF-Setup-1.3.0.exe"), (b"size=34164039", b"size=-1"),
    (b"size=34164039", b"size=999999999999"), (b"size=34164039", b"size=1000"), (b"ab" * 32, b"AB" * 32),
    (b"ab" * 32, b"ab" * 31), (b"minbuild=17763", b"minbuild=x"), (b"published=2026-12-01", b"published=jutro"),
    (b"\n", b"\r\n"), (b"version=", b"Version="), (b"minbuild", b"maxbuild"), (b"published=2026-12-01\n", b""),
    (b"published=2026-12-01\n", b"published=2026-12-01"), (b"published=2026-12-01\n", b"published=2026-12-01\nzzz=1\n"),
    (b"SoM", "Ś".encode())])
def test_description_rejected(a, b):
    data = release.build_description(GOOD)
    assert a in data
    with pytest.raises(release.BadDescription):
        release.parse_description(data.replace(a, b))


def test_description_size_limits():
    for data in (b"", release.build_description(GOOD) + b"x-a=" + b"z" * 200 + b"\n" * 2048):
        with pytest.raises(release.BadDescription):
            release.parse_description(data)


def test_version_order_is_numeric():
    assert Version.parse("1.10.0") > Version.parse("1.9.9") > Version.parse("1.2.30")
    for bad in ("", None, "1.2", "1.2.3.4", "v1.2.3", "1.2.3 ", "1.2.-3", "1.2.٣"):
        with pytest.raises(release.BadDescription):
            Version.parse(bad)


# ---------------------------------------------------------------- podpisy .issig
def _key_from_file() -> trust.Key:
    v = dict(line.split(" ", 1) for line in open(os.path.join(DATA, "test.ispublickey"), encoding="ascii").read()
             .splitlines())
    return trust.Key(v["key-id"], v["public-x"], v["public-y"])


def _fixture():
    read = lambda n: open(os.path.join(DATA, n), "rb").read()  # noqa: E731
    return read("latest.txt"), read("latest.txt.issig"), _key_from_file()


def test_signature_made_by_issigtool():
    """Zgodność z narzędziem Inno Setup (plik podpisany ISSigTool jednorazowym kluczem)."""
    content, sig, key = _fixture()
    issig.verify_bytes(content, "latest.txt", sig, (key,))
    assert release.parse_description(content).version == Version(9, 9, 9)


def test_changed_content_name_or_signature_rejected(signer):
    content, sig, key = _fixture()
    cases = [(content + b" ", "latest.txt", sig, (key,)), (content, "inny.txt", sig, (key,)),
             (content, "latest.txt", sig, ()), (content, "latest.txt", sig, (signer.key,)),
             (content, "latest.txt", sig.replace(b"issig-v2", b"issig-v1"), (key,)),
             (content, "latest.txt", sig.replace(b'file-tag ""', b'file-tag "x"'), (key,)),
             (content, "latest.txt", sig + b"\r\n", (key,)), (content, "latest.txt", b"", (key,)),
             (content, "latest.txt", sig.replace(b"file-size ", b"file-size 1"), (key,)),
             (content, "latest.txt", sig + b" " * 3000, (key,))]
    i = sig.index(b"sig-s ") + 6
    cases.append((content, "latest.txt", sig[:i] + (b"0" if sig[i:i + 1] != b"0" else b"1") + sig[i + 1:], (key,)))
    for c in cases:
        with pytest.raises(issig.BadSignature):
            issig.verify_bytes(*c)


def test_key_with_foreign_id_rejected(signer):
    """Identyfikator klucza musi wynikać z klucza – podmiana współrzędnych nic nie da."""
    content, sig, key = _fixture()
    forged = trust.Key(key.key_id, signer.key.x, signer.key.y)
    with pytest.raises(issig.BadSignature):
        issig.verify_bytes(content, "latest.txt", sig, (forged,))


def test_second_key_accepted(signer):
    other = Signer()
    data = b"abc"
    issig.verify_bytes(data, "latest.txt", other.sign(data, "latest.txt"), (signer.key, other.key))


# ---------------------------------------------------------------- pobieranie
@pytest.mark.parametrize("url", [
    "http://github.com/a", "https://github.com:444/a", "https://github.com.evil.com/a", "https://evilgithub.com/a",
    "https://githubusercontent.com/a", "https://u:p@github.com/a", "https://github.com/a#b", "file:///c:/a",
    "https://127.0.0.1/a", "http://127.0.0.1:80/a", "https://github.com:x/"])
def test_addresses_outside_github_rejected(url):
    with pytest.raises(winhttp.NetError) as e:
        winhttp.check_url(url)
    assert e.value.kind == "host"


def test_allowed_addresses():
    assert winhttp.check_url("https://github.com/a?b=1") == ("github.com", 443, "/a?b=1", True)
    assert winhttp.check_url("https://objects.githubusercontent.com/x")[0] == "objects.githubusercontent.com"


def test_fetch(server):
    server.files["/a"] = b"dane" * 1000
    server.files["/r"] = redirect(server.url + "/a")
    server.files["/rel"] = redirect("/a", 307)
    server.files["/zly"] = redirect("https://example.com/a")
    server.files["/petla"] = redirect("/petla")
    server.files["/bez"] = lambda h: (h.send_response(302), h.end_headers())
    get = lambda p, n=10000, **kw: winhttp.fetch(server.url + p, n, allow_loopback=True, **kw)  # noqa: E731
    assert get("/a") == get("/r") == get("/rel") == b"dane" * 1000
    for path, kind in (("/zly", "host"), ("/petla", "http"), ("/brak", "http"), ("/bez", "http")):
        with pytest.raises(winhttp.NetError) as e:
            get(path)
        assert e.value.kind == kind, path
    with pytest.raises(winhttp.NetError) as e:
        get("/a", 3999)
    assert e.value.kind == "size"


def test_fetch_truncated_or_endless_body(server):
    def short(h):
        h.send_response(200)
        h.send_header("Content-Length", "5000")
        h.end_headers()
        h.wfile.write(b"x" * 100)
        h.close_connection = True

    def endless(h):
        h.send_response(200)
        h.end_headers()
        for _ in range(100):
            h.wfile.write(b"x" * 1000)

    server.files["/short"], server.files["/endless"] = short, endless
    for p in ("/short", "/endless"):
        with pytest.raises(winhttp.NetError):
            winhttp.fetch(server.url + p, 20000, allow_loopback=True)


def test_fetch_timeout_cancel_and_no_server(server):
    server.files["/wolno"] = lambda h: time.sleep(9)
    t = time.monotonic()
    with pytest.raises(winhttp.NetError) as e:
        winhttp.fetch(server.url + "/wolno", 100, total_timeout=0.6, allow_loopback=True)
    # WinHTTP sprawdza limit oczekiwania na odpowiedź z dokładnością do ok. 4 s
    assert e.value.kind == "timeout" and time.monotonic() - t < 6
    ev = threading.Event()
    server.files["/duzy"] = slow(b"z" * (1 << 20))
    with pytest.raises(winhttp.NetError) as e:
        winhttp.fetch(server.url + "/duzy", 1 << 20, cancel=ev, allow_loopback=True, progress=lambda n: ev.set())
    assert e.value.kind == "cancelled"
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    with pytest.raises(winhttp.NetError) as e:
        winhttp.fetch(f"http://127.0.0.1:{port}/", 100, total_timeout=4, allow_loopback=True)
    assert e.value.kind in ("offline", "timeout")


def test_total_timeout_covers_slow_body(server):
    """Serwer wysyłający po kawałku nie przedłuży sprawdzania ponad limit."""
    server.files["/kapie"] = slow(b"z" * 2000, delay=0.1, chunk=20)
    t = time.monotonic()
    with pytest.raises(winhttp.NetError) as e:
        winhttp.fetch(server.url + "/kapie", 2048, total_timeout=0.7, allow_loopback=True)
    assert e.value.kind == "timeout" and time.monotonic() - t < 2


# ---------------------------------------------------------------- kto może się aktualizować
def test_source_and_unsigned_copies_never_update(cfg, monkeypatch):
    assert engine.kind(cfg) == engine.INSTALLED
    os.remove(os.path.join(os.path.dirname(cfg.exe), "install.ini"))
    assert engine.kind(cfg) == engine.PORTABLE
    for c in (dataclasses.replace(cfg, trusted=lambda f, c: False), dataclasses.replace(cfg, keys=()),
              dataclasses.replace(cfg, publishers=()), dataclasses.replace(cfg, exe=cfg.exe + ".brak")):
        assert engine.kind(c) == engine.OFF
    monkeypatch.delattr(sys, "frozen")
    assert engine.kind(cfg) == engine.OFF


@pytest.mark.parametrize("text, mode", [("[install]\nmode=user\n", "user"), ("\ufeff[install]\r\nmode=admin\r\n", "admin"),
                                        ("[install]\nmode=root\n", None), ("mode=user", None), ("", None),
                                        ("[install]\nmode=%(x)s\n", None)])
def test_install_marker(cfg, text, mode):
    with open(os.path.join(os.path.dirname(cfg.exe), "install.ini"), "w", encoding="utf-8", newline="") as fh:
        fh.write(text)
    assert engine.install_mode(cfg) == mode


def test_elevated_program_only_notifies(cfg, monkeypatch):
    monkeypatch.setattr(winapi, "elevated", lambda: True)
    assert engine.kind(cfg) == engine.NOTIFY


def test_default_config_uses_built_in_trust():
    c = engine.default_config()
    assert (c.repo_url, c.keys, c.publishers, c.allow_loopback, c.mutex) == (
        trust.REPO_URL, trust.KEYS, trust.PUBLISHERS, False, "SoMPDFSetup")
    assert c.repo_url.startswith("https://github.com/")
    for k in trust.KEYS:
        assert issig.key_id(k.x, k.y) == k.key_id


def test_mutex_matches_installer():
    iss = open(os.path.join(os.path.dirname(DATA), "..", "..", "installer", "SoMPDF.iss"), encoding="utf-8-sig").read()
    assert '#define Mutex AppId + "Setup"' in iss and "CreateMutex('{#Mutex}')" in iss
    assert "CreateMutex('{#Mutex}Update')" in iss and "CreateMutex('{#Mutex}Update-{#AppVersion}')" in iss
    assert f'#define AppUrl "{trust.REPO_URL}"' in iss
    assert "'{#AppId}-release 1'" in iss and release.HEADER == "SoMPDF-release 1"


def test_update_does_not_write_language():
    """Aktualizacja z programu nie zapisuje języka – 1.3.0 podaje instalatorowi „en” zamiast np. śląskiego."""
    iss = open(os.path.join(os.path.dirname(DATA), "..", "..", "installer", "SoMPDF.iss"), encoding="utf-8-sig").read()
    assert "Result := not IsUpdate() and (CompareText(ActiveLanguage(), OfferedLanguage) <> 0);" in iss
    assert "if WritesAsOriginalUser() or IsUpdate() then\n    Result := False" in iss
    assert "Result := IsAdminInstallMode() and not IsUpdate();" in iss


def test_update_keeps_shortcuts(cfg):
    """Inno Setup tworzy skróty od nowa (ikona zmienia wtedy miejsce na pulpicie) – każdy ma warunek Check."""
    iss = open(os.path.join(os.path.dirname(DATA), "..", "..", "installer", "SoMPDF.iss"), encoding="utf-8-sig").read()
    icons = [x for x in iss.split("[Icons]")[1].split("\n[")[0].splitlines() if x.startswith("Name:")]
    checks = {re.search(r'Name: "\{(\w+)\}', x).group(1): x.partition("; Check: ")[2] for x in icons}
    assert checks == {"autoprograms": "CreatesShortcut('{autoprograms}')", "autodesktop": "CreatesDesktopIcon",
                      "usersendto": "CreatesShortcut('{usersendto}')"}
    assert "Result := not (IsUpdate() or PointsToProgram(" in iss and "Result := not (IsUpdate() and PointsToProgram(" in iss
    assert "Result := ParamOn('UPDATE');" in iss and "/UPDATE=1 " in engine.setup_params(cfg, "pl")


def test_real_signature_is_recognised_but_not_trusted():
    """Podpis innego wydawcy (np. Pythona) jest ważny, ale nie uprawnia do aktualizacji."""
    exe = os.path.join(sys.base_prefix, "python.exe")
    with winapi.LockedFile(exe) as f:
        s = authenticode.signer(f)
        if s is None:
            pytest.skip("python.exe bez podpisu")
        assert s.organization == "Python Software Foundation" and s.timestamped
        assert not authenticode.file_is_trusted(f, trust.PUBLISHERS)


def test_unsigned_or_damaged_file_has_no_signer(tmp_path):
    p = tmp_path / "a.exe"
    p.write_bytes(b"MZ" + b"\0" * 5000)
    with winapi.LockedFile(str(p)) as f:
        assert authenticode.signer(f) is None
    exe = os.path.join(sys.base_prefix, "python.exe")
    data = bytearray(open(exe, "rb").read())
    data[len(data) // 3] ^= 0xFF
    p.write_bytes(bytes(data))
    with winapi.LockedFile(str(p)) as f:
        assert authenticode.signer(f) is None


def test_publisher_rule_compares_every_field():
    p = trust.PUBLISHERS[0]
    good = authenticode.Signer(p.common_name, p.organization, p.country, p.issuer_organization, True)
    assert authenticode.is_trusted(good, trust.PUBLISHERS)
    for bad in (dataclasses.replace(good, common_name=p.common_name + " "), dataclasses.replace(good, organization="x"),
                dataclasses.replace(good, country="US"), dataclasses.replace(good, issuer_organization="x"),
                dataclasses.replace(good, timestamped=False), None):
        assert not authenticode.is_trusted(bad, trust.PUBLISHERS)


# ---------------------------------------------------------------- sprawdzenie
def test_check_finds_only_newer(cfg, server, signer):
    for version, found in (("1.2.1", True), ("1.2.0", False), ("1.1.9", False), ("2.0.0", True)):
        server.publish(signer, version, fake_setup())
        r = engine.check(cfg, 5)
        assert (r is not None) == found, version
    assert str(r.version) == "2.0.0"


def test_check_respects_windows_build(cfg, server, signer):
    server.publish(signer, "1.3.0", fake_setup(), minbuild=999999)
    assert engine.check(cfg, 5) is None


def test_check_rejects_foreign_signature(cfg, server, signer):
    server.publish(Signer(), "1.3.0", fake_setup())
    with pytest.raises(issig.BadSignature):
        engine.check(cfg, 5)


def test_check_without_release(cfg, server):
    with pytest.raises(winhttp.NetError) as e:
        engine.check(cfg, 5)
    assert e.value.kind == "http"


def test_check_is_bounded_in_time(cfg, server, signer):
    server.publish(signer, "1.3.0", fake_setup())
    server.files["/releases/latest/download/latest.txt.issig"] = lambda h: time.sleep(9)
    t = time.monotonic()
    with pytest.raises(winhttp.NetError):
        engine.check(cfg, 1.0)
    assert time.monotonic() - t < 6


# ---------------------------------------------------------------- pobranie i weryfikacja
def _published(cfg, server, signer, version="1.3.0", data=None):
    data = data or fake_setup()
    server.publish(signer, version, data)
    return engine.check(cfg, 5), data


def test_download_and_verify(cfg, server, signer):
    r, data = _published(cfg, server, signer)
    seen = []
    path = engine.download(cfg, r, progress=seen.append)
    assert open(path, "rb").read() == data and seen[-1] == len(data) and seen == sorted(seen)
    assert sorted(os.listdir(cfg.folder)) == ["SoMPDF-Setup-1.3.0.exe", "SoMPDF-Setup-1.3.0.exe.issig"]
    with engine.verify(cfg, "1.3.0") as f:
        assert f.sha256() == hashlib.sha256(data).hexdigest()
        # plik trzymany: nie da się go zmienić, usunąć ani podmienić
        for op in (lambda: open(path, "ab"), lambda: os.remove(path), lambda: os.replace(path + ".issig", path)):
            with pytest.raises(OSError):
                op()


@pytest.mark.parametrize("damage", ["content", "short", "signature", "missing-signature", "other-key", "404"])
def test_bad_download_leaves_nothing(cfg, server, signer, damage):
    r, data = _published(cfg, server, signer)
    url = f"/releases/download/v1.3.0/{r.file}"
    if damage == "content":
        server.files[url] = data[:-1] + bytes([data[-1] ^ 1])
    elif damage == "short":
        server.files[url] = data[:-5]
    elif damage == "signature":
        server.files[url + ".issig"] = signer.sign(data + b"x", r.file)
    elif damage == "missing-signature":
        del server.files[url + ".issig"]
    elif damage == "other-key":
        server.files[url + ".issig"] = Signer().sign(data, r.file)
    else:
        del server.files[url]
    if damage == "content":                        # rozmiar się zgadza – wychwytuje to weryfikacja
        engine.download(cfg, r)
        with pytest.raises(engine.UpdateError) as e:
            engine.verify(cfg, r.version)
        assert e.value.kind == "bad"
        return
    with pytest.raises(engine.UpdateError) as e:
        engine.download(cfg, r)
    assert e.value.kind == ("net" if damage in ("missing-signature", "404") else "bad")
    assert not os.path.isdir(cfg.folder)


def test_cancelled_download_leaves_nothing(cfg, server, signer):
    r, data = _published(cfg, server, signer)
    server.files[f"/releases/download/v1.3.0/{r.file}"] = slow(data)
    ev = threading.Event()
    with pytest.raises(engine.UpdateError) as e:
        engine.download(cfg, r, cancel=ev, progress=lambda n: ev.set())
    assert e.value.kind == "cancelled" and not os.path.isdir(cfg.folder)


def test_no_space(cfg, server, signer, monkeypatch):
    r, _ = _published(cfg, server, signer)
    monkeypatch.setattr(engine.shutil, "disk_usage", lambda p: type("U", (), {"free": 1000})())
    with pytest.raises(engine.UpdateError) as e:
        engine.download(cfg, r)
    assert e.value.kind == "disk"


def test_verify_rejects(cfg, server, signer, monkeypatch):
    r, data = _published(cfg, server, signer)
    path = engine.download(cfg, r)
    engine.verify(cfg, "1.3.0").close()
    bad = lambda c=cfg, v="1.3.0": pytest.raises(engine.UpdateError, engine.verify, c, v)  # noqa: E731
    bad(v="1.2.0")                                                         # nie nowsza
    bad(v="1.4.0")                                                         # brak pliku
    bad(dataclasses.replace(cfg, keys=()))
    bad(dataclasses.replace(cfg, trusted=lambda f, c: False))              # inny wydawca
    monkeypatch.setattr(winapi, "version_info", lambda p: ((1, 3, 0, 0), "SoM PDF TEST"))
    bad()                                                                  # inny produkt
    monkeypatch.setattr(winapi, "version_info", lambda p: ((1, 2, 0, 0), "SoM PDF"))
    bad()                                                                  # inny numer w zasobach
    monkeypatch.setattr(winapi, "version_info", lambda p: ((1, 3, 0, 0), "SoM PDF"))
    engine.verify(cfg, "1.3.0").close()
    # dobrze podpisany plik innej wersji pod nazwą nowej (cofnięcie wersji)
    old = fake_setup()
    open(path, "wb").write(old)
    open(path + ".issig", "wb").write(signer.sign(old, "SoMPDF-Setup-1.1.0.exe"))
    bad()


def test_locked_file_knows_its_real_location(tmp_path):
    """Uruchamiany jest rzeczywiście sprawdzony plik, nawet gdy ścieżka prowadzi przez dowiązanie."""
    import _winapi
    real = tmp_path / "prawdziwy"
    real.mkdir()
    (real / "a.exe").write_bytes(b"MZ")
    _winapi.CreateJunction(str(real), str(tmp_path / "link"))
    with winapi.LockedFile(str(tmp_path / "link" / "a.exe")) as f:
        assert os.path.normcase(f.path) == os.path.normcase(os.path.realpath(str(real / "a.exe")))
        with pytest.raises(OSError):
            os.rename(real, tmp_path / "inny")


def test_second_download_does_not_collide(cfg, server, signer):
    """Anulowane pobieranie może jeszcze chwilę trzymać swój plik; drugie nie może mu przeszkodzić ani przez nie paść."""
    r, data = _published(cfg, server, signer)
    os.makedirs(cfg.folder)
    with open(engine.setup_path(cfg, r.version) + ".1-1.part", "wb"):
        path = engine.download(cfg, r)
    assert open(path, "rb").read() == data
    server.hits.clear()
    pending.save(pending.Pending("1.3.0"), cfg.folder)          # plan zrobiony w innym oknie
    assert engine.download(cfg, r) == path and not server.hits
    assert pending.load(cfg.folder) == pending.Pending("1.3.0")
    r2, _ = _published(cfg, server, signer, "1.4.0")
    engine.download(cfg, r2)
    assert sorted(os.listdir(cfg.folder)) == ["SoMPDF-Setup-1.4.0.exe", "SoMPDF-Setup-1.4.0.exe.issig"]


def test_linked_update_folder_rejected(cfg, server, signer, tmp_path):
    import _winapi
    r, _ = _published(cfg, server, signer)
    other = tmp_path / "gdzie_indziej"
    other.mkdir()
    (other / "wazny.txt").write_text("x")
    os.makedirs(os.path.dirname(cfg.folder))
    _winapi.CreateJunction(str(other), cfg.folder)
    with pytest.raises(engine.UpdateError):
        engine.download(cfg, r)
    with pytest.raises(engine.UpdateError):
        engine.verify(cfg, "1.3.0")
    assert os.listdir(other) == ["wazny.txt"]


# ---------------------------------------------------------------- uruchomienie instalatora
class _Proc:
    def __init__(self, code=None):
        self.code, self.closed = code, False

    def exited(self):
        return self.code

    def close(self):
        self.closed = True


def _launch(cfg, monkeypatch, mutex, proc=None, start=None):
    states = iter(mutex)
    monkeypatch.setattr(winapi, "mutex_exists", lambda n: next(states))
    started = []

    def default_start(path, params):
        started.append((path, params))
        return proc or _Proc()

    monkeypatch.setattr(winapi, "start", start or default_start)
    f = type("F", (), {"path": "C:\\x\\SoMPDF-Setup-1.3.0.exe"})()
    engine.launch(cfg, f, "pl", sleep=lambda s: None)
    return started


def test_launch_waits_for_installer(cfg, monkeypatch):
    started = _launch(cfg, monkeypatch, [False, False, False, True])
    assert started == [("C:\\x\\SoMPDF-Setup-1.3.0.exe",
                        "/SILENT /NOCANCEL /SP- /NORESTART /CURRENTUSER /LANG=pl /UPDATE=1 /RELAUNCH=1")]


def test_setup_parameters(cfg):
    with open(os.path.join(os.path.dirname(cfg.exe), "install.ini"), "w", encoding="utf-8") as fh:
        fh.write("[install]\nmode=admin\n")
    assert "/ALLUSERS /LANG=de " in engine.setup_params(cfg, "de")
    assert "/LANG=en " in engine.setup_params(cfg, "de /DIR=C:\\")
    for code in LANGUAGES:
        assert f" /LANG={code} " in engine.setup_params(cfg, code)


def test_launch_refused(cfg, monkeypatch):
    for kw, kind in (({"mutex": [True]}, "busy"), ({"mutex": [False, False], "proc": _Proc(2)}, "declined")):
        with pytest.raises(engine.UpdateError) as e:
            _launch(cfg, monkeypatch, **kw)
        assert e.value.kind == kind

    def cancelled(path, params):
        raise OSError(0, "odmowa", None, winapi.ERROR_CANCELLED)

    def broken(path, params):
        raise OSError(0, "brak pliku", None, 2)

    for start, kind in ((cancelled, "declined"), (broken, "failed")):
        with pytest.raises(engine.UpdateError) as e:
            _launch(cfg, monkeypatch, [False], start=start)
        assert e.value.kind == kind
    monkeypatch.setattr(winapi, "other_windows", lambda exe: 1)
    with pytest.raises(engine.UpdateError) as e:
        _launch(cfg, monkeypatch, [False])
    assert e.value.kind == "busy"


def test_mutex_and_own_windows():
    import ctypes
    name = f"SoMPDFUnitTest{os.getpid()}"
    assert not winapi.mutex_exists(name)
    h = ctypes.windll.kernel32.CreateMutexW(None, False, name)
    assert winapi.mutex_exists(name)
    ctypes.windll.kernel32.CloseHandle(h)
    assert winapi.other_windows(r"C:\nie\ma\takiego.exe") == 0


# ---------------------------------------------------------------- plan na następne uruchomienie
def test_pending_round_trip_and_bad_content(tmp_path):
    d = str(tmp_path / "Update")
    assert pending.load(d) is None and not pending.exists(d)
    pending.save(pending.Pending("1.3.0", 1, 2), d)
    assert pending.load(d) == pending.Pending("1.3.0", 1, 2) and pending.exists(d)
    path = os.path.join(d, "pending.json")
    for bad in ("", "[]", "{}", '{"version": "..\\\\x"}', '{"version": 5}', "x" * 70000, '{"version": "1.3"}'):
        open(path, "w").write(bad)
        assert pending.load(d) is None, bad
    for v in ('-1', '"2"', 'true', '1e3', 'null'):          # podejrzany licznik = limit prób wyczerpany
        open(path, "w").write('{"version": "1.3.0", "attempts": %s}' % v)
        assert pending.load(d).attempts == 1000


def test_clear_removes_only_own_files(tmp_path):
    d = tmp_path / "Update"
    d.mkdir()
    for n in ("pending.json", "SoMPDF-Setup-1.3.0.exe", "SoMPDF-Setup-1.3.0.exe.issig", "SoMPDF-Setup-1.3.0.exe.part",
              "moj.pdf"):
        (d / n).write_text("x")
    pending.clear(str(d), files=False)
    assert len(os.listdir(d)) == 4
    pending.clear(str(d))
    assert os.listdir(d) == ["moj.pdf"]


def test_relaunch_files(tmp_path):
    d = str(tmp_path / "Update")
    a = tmp_path / "ą.pdf"
    a.write_text("x")
    b = tmp_path / "b.pdf"
    b.write_text("x")
    pending.add_relaunch([str(a), str(tmp_path / "brak.pdf")], d)
    pending.add_relaunch([str(b), str(a)], d)                  # drugie uruchomienie w czasie aktualizacji
    assert pending.take_relaunch(d) == [str(a), str(b)] and pending.take_relaunch(d) == []
    assert not os.path.isdir(d)
    pending.add_relaunch([str(a)], d)
    path = os.path.join(d, "relaunch.json")
    for bad in ('{"time": 1, "files": ["%s"]}', '{"files": ["%s"]}', '["%s"]', '{"time": 9e12, "files": ["%s"]}', "x%s"):
        open(path, "w", encoding="utf-8").write(bad % "C:/Windows/win.ini")
        assert pending.take_relaunch(d) == [], bad             # dawne i złe wpisy niczego nie otwierają
        os.makedirs(d, exist_ok=True)


@pytest.fixture
def scheduled(cfg, server, signer):
    r, _ = _published(cfg, server, signer)
    engine.download(cfg, r)
    pending.save(pending.Pending("1.3.0"), cfg.folder)
    return cfg


def _outcome(monkeypatch, kind=None):
    calls = []

    def launch(cfg, file, lang, **kw):
        calls.append((file.path, lang))
        if kind:
            raise engine.UpdateError(kind)

    monkeypatch.setattr(engine, "launch", launch)
    return calls


def test_scheduled_update_installs(scheduled, monkeypatch, tmp_path):
    calls = _outcome(monkeypatch)
    doc = tmp_path / "a.pdf"
    doc.write_text("x")
    assert engine.install_pending(scheduled, "pl", [str(doc)]) == (True, "")
    assert calls == [(engine.setup_path(scheduled, "1.3.0"), "pl")]
    assert pending.load(scheduled.folder).attempts == 1
    assert pending.take_relaunch(scheduled.folder) == [str(doc)]


def test_scheduled_update_gives_up_after_failures(scheduled, monkeypatch):
    _outcome(monkeypatch, "failed")
    assert engine.install_pending(scheduled, "pl", []) == (False, "")
    assert engine.install_pending(scheduled, "pl", []) == (False, "failed")
    assert engine.install_pending(scheduled, "pl", []) == (False, "failed")     # limit: plan usunięty
    assert not os.path.isdir(scheduled.folder)
    assert engine.install_pending(scheduled, "pl", []) == (False, "")
    assert not os.path.isdir(scheduled.folder)


def test_scheduled_update_declined_by_user(scheduled, monkeypatch):
    _outcome(monkeypatch, "declined")
    for note in ("", "", "declined"):
        assert engine.install_pending(scheduled, "pl", []) == (False, note)
    assert not pending.exists(scheduled.folder)


def test_scheduled_update_waits_for_other_windows(scheduled, monkeypatch):
    _outcome(monkeypatch, "busy")
    for _ in range(5):
        assert engine.install_pending(scheduled, "pl", []) == (False, "")
    assert pending.load(scheduled.folder) == pending.Pending("1.3.0")


def test_several_starts_at_once_install_once(scheduled, monkeypatch, tmp_path):
    """Kilka plików otwartych z Eksploratora: instaluje pierwsze uruchomienie, pozostałe oddają mu swoje pliki."""
    calls = _outcome(monkeypatch)
    a, b = tmp_path / "a.pdf", tmp_path / "b.pdf"
    a.write_text("x")
    b.write_text("x")
    first = winapi.NamedMutex(scheduled.mutex + "Pending")
    assert first.mine
    assert engine.install_pending(scheduled, "pl", [str(b)]) == (True, "")
    assert not calls
    first.close()
    assert engine.install_pending(scheduled, "pl", [str(a)]) == (True, "")
    assert len(calls) == 1 and pending.load(scheduled.folder).attempts == 1
    assert pending.take_relaunch(scheduled.folder) == [str(b), str(a)]


def test_update_in_progress_mark():
    name = f"SoMPDFUnitTest{os.getpid()}"
    assert not engine.in_progress(name, "1.2.0")
    general = winapi.NamedMutex(name + "Update")
    assert engine.in_progress(name, "1.2.0")                    # trwa instalacja nowszej – stara się nie otwiera
    target = winapi.NamedMutex(name + "Update-1.3.0")
    assert engine.in_progress(name, "1.2.0") and not engine.in_progress(name, "1.3.0")
    general.close()
    target.close()
    assert not engine.in_progress(name, "1.2.0")


def test_scheduled_update_changed_file_is_never_run(scheduled, monkeypatch):
    calls = _outcome(monkeypatch)
    with open(engine.setup_path(scheduled, "1.3.0"), "r+b") as fh:
        fh.seek(500)
        fh.write(b"!")
    assert engine.install_pending(scheduled, "pl", []) == (False, "failed")
    assert not calls and not pending.exists(scheduled.folder)
    for _ in range(40):                            # zmieniony plik może jeszcze chwilę sprawdzać antywirus
        pending.clear(scheduled.folder)
        if not os.path.isdir(scheduled.folder):
            break
        time.sleep(0.1)
    assert not os.path.isdir(scheduled.folder)


def test_scheduled_update_already_installed(scheduled, monkeypatch):
    calls = _outcome(monkeypatch)
    newer = dataclasses.replace(scheduled, current=Version(1, 3, 0))
    assert engine.install_pending(newer, "pl", []) == (False, "")
    assert not calls and not os.path.isdir(scheduled.folder)


def test_scheduled_update_skipped_by_portable_and_unsigned(scheduled, monkeypatch):
    calls = _outcome(monkeypatch)
    assert engine.install_pending(dataclasses.replace(scheduled, trusted=lambda f, c: False), "pl", []) == (False, "")
    os.remove(os.path.join(os.path.dirname(scheduled.exe), "install.ini"))
    assert engine.install_pending(scheduled, "pl", []) == (False, "")
    assert not calls


def test_broken_plan_is_removed(cfg):
    os.makedirs(cfg.folder)
    with open(os.path.join(cfg.folder, "pending.json"), "w") as fh:
        json.dump({"version": "../../zly"}, fh)
    assert engine.install_pending(cfg, "pl", []) == (False, "")
    assert not os.path.isdir(cfg.folder)
