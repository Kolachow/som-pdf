"""Podpisywanie bibliotek przy budowaniu (build_exe.sign_libraries) – bez certyfikatu i bez signtool."""
import os
import shutil
import sys

import pytest

import build_exe

PYD = "_extra.pyd"


@pytest.fixture
def library():
    pymupdf = pytest.importorskip("pymupdf")
    path = os.path.join(os.path.dirname(pymupdf.__file__), PYD)
    if not os.path.isfile(path) or build_exe.has_signature(path):
        pytest.skip("pakiet PyMuPDF z podpisanymi bibliotekami")
    return path


@pytest.fixture
def signed(monkeypatch):
    calls = []
    monkeypatch.setattr(build_exe, "sign", lambda *paths: calls.append(paths))
    return calls


def python_dll():
    return os.path.join(sys.base_prefix, f"python{sys.version_info[0]}{sys.version_info[1]}.dll")


def test_has_signature(tmp_path, library):
    assert not build_exe.has_signature(library)
    assert build_exe.has_signature(python_dll())
    assert build_exe.signature_is_valid(python_dll()) and not build_exe.signature_is_valid(library)
    text = tmp_path / "x.dll"
    text.write_bytes(b"to nie jest biblioteka" * 10)
    with pytest.raises(ValueError):
        build_exe.has_signature(str(text))


def test_signs_a_copy_of_unsigned_library_only(tmp_path, library, signed):
    out = str(tmp_path / "signed")
    before = open(library, "rb").read()
    entries = [("pymupdf\\" + PYD, library, "EXTENSION"), ("python312.dll", python_dll(), "BINARY"),
               ("base_library.zip", "cokolwiek", "DATA")]
    result = build_exe.sign_libraries(list(entries), out)
    copy = os.path.join(out, "pymupdf", PYD)
    assert result == [("pymupdf\\" + PYD, copy, "EXTENSION"), entries[1], entries[2]]
    assert signed == [(copy,)]
    assert open(library, "rb").read() == before == open(copy, "rb").read()


def test_nothing_to_sign(tmp_path, signed):
    entries = [("python312.dll", python_dll(), "BINARY")]
    assert build_exe.sign_libraries(entries, str(tmp_path / "signed")) == entries and signed == []


def test_unknown_unsigned_library_stops_the_build(tmp_path, library, signed):
    for dest in ("obca\\" + PYD, PYD, "pymupdf2\\" + PYD):
        with pytest.raises(SystemExit, match="SIGN_PACKAGES"):
            build_exe.sign_libraries([(dest, library, "EXTENSION")], str(tmp_path / "signed"))
    assert signed == []


def test_file_from_outside_the_package_stops_the_build(tmp_path, library, signed):
    fake = str(tmp_path / PYD)
    shutil.copy2(library, fake)
    with pytest.raises(SystemExit, match="PyMuPDF"):
        build_exe.sign_libraries([("pymupdf\\" + PYD, fake, "EXTENSION")], str(tmp_path / "signed"))
    assert signed == []


def test_changed_file_stops_the_build(tmp_path, library, signed, monkeypatch):
    fake = str(tmp_path / PYD)
    with open(library, "rb") as src, open(fake, "wb") as dst:
        data = bytearray(src.read())
        data[-1] ^= 1
        dst.write(data)
    real = build_exe.package_hash("PyMuPDF", library)
    assert real
    monkeypatch.setattr(build_exe, "package_hash", lambda package, path: real)
    with pytest.raises(SystemExit, match="różni się"):
        build_exe.sign_libraries([("pymupdf\\" + PYD, fake, "EXTENSION")], str(tmp_path / "signed"))
    assert signed == []


def test_invalid_author_signature_stops_the_build(tmp_path, signed):
    broken = str(tmp_path / "python312.dll")
    with open(python_dll(), "rb") as src, open(broken, "wb") as dst:
        data = bytearray(src.read())
        data[len(data) // 2] ^= 1
        dst.write(data)
    assert build_exe.has_signature(broken) and not build_exe.signature_is_valid(broken)
    with pytest.raises(SystemExit, match="Nieważny podpis"):
        build_exe.sign_libraries([("python312.dll", broken, "BINARY")], str(tmp_path / "signed"))
    assert signed == []
