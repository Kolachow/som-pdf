"""Udostępnianie: folder plików, arkusz Windows (bez okna), poczta (atrapa MAPI), menu, schowek, przeciąganie."""
import ctypes
import gc
import os
import sys
import threading
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import fitz
import pytest

from spinacz import sharing
from spinacz.sharing import mail, mailto, winshare

windows = pytest.mark.skipif(sys.platform != "win32", reason="Windows")


def make_pdf(path, pages=1):
    d = fitz.open()
    for i in range(pages):
        d.new_page().insert_text((72, 72), f"strona {i + 1}")
    d.save(str(path))
    d.close()
    return str(path)


# ------------------------------------------------------------ folder plików

@pytest.fixture
def local(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "lokalne"))
    return tmp_path / "lokalne"


def test_folder_and_discard(local):
    a, b = sharing.new_folder(), sharing.new_folder()
    assert a != b and os.path.dirname(a) == sharing.base_folder() and str(local) in a
    open(os.path.join(a, "x.pdf"), "wb").close()
    sharing.discard(os.path.join(a, "x.pdf"))
    assert not os.path.exists(a) and os.path.isdir(b)


def test_discard_touches_only_own_folders(local, tmp_path):
    other = tmp_path / "wysylka-cudza"
    other.mkdir()
    (other / "x.pdf").write_bytes(b"1")
    sharing.discard(str(other / "x.pdf"))
    sharing.discard(str(other))
    assert (other / "x.pdf").exists()


def test_sweep(local):
    old, new = sharing.new_folder(), sharing.new_folder()
    foreign = os.path.join(sharing.base_folder(), "nie nasze")
    os.mkdir(foreign)
    for f in (old, foreign):
        os.utime(f, (time.time() - 2 * sharing.KEEP,) * 2)
    assert sharing.sweep() == 1
    assert not os.path.exists(old) and os.path.isdir(new) and os.path.isdir(foreign)
    assert sharing.sweep(time.time() + 2 * sharing.KEEP) == 1


def test_sweep_without_folder(local):
    assert sharing.sweep() == 0


# ------------------------------------------------------------ arkusz Windows

def package():
    out = winshare.P()
    with winshare._HString("Windows.ApplicationModel.DataTransfer.DataPackage") as h:
        winshare._check(winshare._com().RoActivateInstance(h, ctypes.byref(out)), "activate")
    return winshare.Ptr(out).query("61ebf5c7-efea-4346-9554-981d7e198ffe")


@windows
def test_files_reach_windows_package(tmp_path):
    path = make_pdf(tmp_path / "zażółć gęślą.pdf")
    box = []
    t = threading.Thread(target=lambda: box.append(winshare.file(path)))
    t.start()
    t.join()
    winshare._com().RoInitialize(1)
    pkg = package()
    winshare.fill(pkg, [box[0], box[0]], "Tytuł – żółć")
    view = pkg.get("GetView", 6)
    op = view.get("GetStorageItemsAsync", 19)
    info, status = op.query(winshare.IID_IAsyncInfo), ctypes.c_int(0)
    for _ in range(300):
        info.call("get_Status", 7, ctypes.byref(status), types=(winshare.P,))
        if status.value:
            break
        time.sleep(0.01)
    assert status.value == 1
    items, n = op.get("GetResults", 8), ctypes.c_uint()
    items.call("get_Size", 7, ctypes.byref(n), types=(winshare.P,))
    assert n.value == 2
    item = items.get("GetAt", 6, 1, types=(ctypes.c_uint,)).query(winshare.IID_IStorageItem)
    s = winshare.P()
    item.call("get_Path", 12, ctypes.byref(s), types=(winshare.P,))
    dll = winshare._com()
    dll.WindowsGetStringRawBuffer.restype = ctypes.c_wchar_p
    dll.WindowsGetStringRawBuffer.argtypes = [winshare.P, winshare.P]
    assert os.path.samefile(dll.WindowsGetStringRawBuffer(s, None), path)
    dll.WindowsDeleteString(s)
    del pkg, view, op, info, items, item
    gc.collect()
    assert not winshare._Object._alive                      # Windows oddał nasze obiekty


@windows
def test_missing_file(tmp_path):
    with pytest.raises(winshare.ShareError):
        winshare.file(str(tmp_path / "nie ma.pdf"))


@windows
def test_iterator_contract():
    it = winshare._Iterator([])
    it._add()
    me = winshare.P(it.address)
    flag, item = ctypes.c_ubyte(9), winshare.P(5)
    assert winshare._call(me, 7, ctypes.byref(flag), types=(winshare.P,)) == 0 and flag.value == 0
    assert winshare._call(me, 6, ctypes.byref(item), types=(winshare.P,)) == winshare.E_BOUNDS and not item.value
    n = ctypes.c_uint(7)
    assert winshare._call(me, 9, 3, None, ctypes.byref(n), types=(ctypes.c_uint, winshare.P, winshare.P)) == 0
    assert n.value == 0
    out = winshare.P()
    iid = winshare.GUID.of("00000000-1111-2222-3333-444444444444")
    assert winshare._call(me, 0, ctypes.byref(iid), ctypes.byref(out), types=(winshare.P, winshare.P)) \
        == winshare.E_NOINTERFACE and not out.value
    iid = winshare.GUID.of(winshare.IID_IIterator)
    assert winshare._call(me, 0, ctypes.byref(iid), ctypes.byref(out), types=(winshare.P, winshare.P)) == 0
    assert out.value == it.address and it._refs == 2
    it._release()
    it._release()
    assert id(it) not in winshare._Object._alive


@windows
def test_error_in_our_object_is_a_code():
    def boom(_args):
        raise RuntimeError
    h = winshare._Handler(boom)
    h._add()
    assert winshare._call(winshare.P(h.address), 3, None, None, types=(winshare.P, winshare.P)) == winshare.E_FAIL
    h._release()


# ------------------------------------------------------------------- poczta

class Lib:
    """Atrapa biblioteki programu pocztowego."""

    def __init__(self, code=0, wide=True):
        self.seen = []

        def call(session, window, message, flags, reserved):
            kind = mail._Message if wide else mail._MessageA
            m = ctypes.cast(message, ctypes.POINTER(kind))[0]
            self.seen.append((m.subject, m.files, m.file_list[0].path, m.file_list[0].name, m.file_list[0].position,
                              m.recipients, flags))
            return code
        setattr(self, "MAPISendMailW" if wide else "MAPISendMail", _Func(call))


class _Func:
    def __init__(self, fn):
        self.fn, self.restype, self.argtypes = fn, None, None

    def __call__(self, *a):
        return self.fn(*a)


@windows
def test_mail_message(tmp_path):
    lib = Lib()
    path = str(tmp_path / "zażółć.pdf")
    assert mail.send("", path, "Zażółć", library=lib) == 0
    assert lib.seen == [("Zażółć", 1, path, "zażółć.pdf", 0xFFFFFFFF, 0, 9)]       # okno wiadomości, bez odbiorcy


@windows
def test_mail_old_library(tmp_path):
    lib = Lib(code=1, wide=False)
    assert mail.send("", str(tmp_path / "a.pdf"), "temat", library=lib) == mail.USER_ABORT
    assert lib.seen[0][0] == b"temat" and lib.seen[0][3] == b"a.pdf"


class FakeRegistry:
    """Moduł winreg z drzewem w pamięci."""
    HKEY_CURRENT_USER, HKEY_LOCAL_MACHINE, REG_EXPAND_SZ = "HKCU", "HKLM", 2

    class Key(str):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            pass

    def __init__(self, tree):
        self.tree = tree

    def OpenKey(self, key, sub):
        path = f"{key}\\{sub}"
        if path not in self.tree:
            raise OSError(path)
        return self.Key(path)

    def _subs(self, key):
        return [k[len(key) + 1:] for k in self.tree if k.startswith(key + "\\") and "\\" not in k[len(key) + 1:]]

    def QueryInfoKey(self, key):
        return (len(self._subs(key)), 0, 0)

    def EnumKey(self, key, i):
        return self._subs(key)[i]

    def QueryValueEx(self, key, name):
        if name not in self.tree[key]:
            raise OSError(name)
        return self.tree[key][name]


def fake_dll(path, machine=0x8664):
    import struct
    head = bytearray(256)
    head[0x3C:0x40] = struct.pack("<I", 128)
    head[128:132] = b"PE\0\0"
    head[132:134] = struct.pack("<H", machine)
    path.write_bytes(bytes(head))
    return str(path)


@windows
def test_mail_clients(tmp_path, monkeypatch):
    x64, x86 = fake_dll(tmp_path / "a.dll"), fake_dll(tmp_path / "b.dll", 0x14C)
    key = r"Software\Clients\Mail"
    tree = {f"HKLM\\{key}": {"": ("Outlook", 1)},
            f"HKLM\\{key}\\Outlook": {"DLLPathEx": (x64, 1), "DLLPath": ("mapi32.dll", 1)},
            f"HKLM\\{key}\\Hotmail": {"DLLPath": (x64, 1)},
            f"HKLM\\{key}\\Stary 32": {"DLLPath": (x86, 1)},
            f"HKLM\\{key}\\Bez biblioteki": {},
            f"HKLM\\{key}\\Skasowany": {"DLLPath": (str(tmp_path / "nie ma.dll"), 1)},
            f"HKCU\\{key}": {},
            f"HKCU\\{key}\\Poczta": {"DLLPath": (r"%POCZTA%\a.dll", 2)}}
    monkeypatch.setenv("POCZTA", str(tmp_path))
    monkeypatch.setitem(sys.modules, "winreg", FakeRegistry(tree))
    found = mail.clients()
    assert [(c.name, c.default) for c in found] == [("Outlook", True), ("Poczta", False)]
    assert found[0].dll == "" and found[1].dll == x64       # domyślny przez bibliotekę systemową
    tree[f"HKCU\\{key}"][""] = ("Poczta", 1)                # wybór użytkownika ma pierwszeństwo
    assert [c.name for c in mail.clients()] == ["Poczta", "Outlook"]
    monkeypatch.setitem(sys.modules, "winreg", FakeRegistry({}))
    assert mail.clients() == []


@windows
def test_compose_reports_failure(tmp_path):
    c = mail.Compose(mail.Client("Nie ma", str(tmp_path / "nie ma.dll")), make_pdf(tmp_path / "a.pdf"), "a")
    end = time.monotonic() + 30
    while (code := c.result()) is None and time.monotonic() < end:
        time.sleep(0.05)
    assert code == 2


# ---------------------------------------------------------------------- okno

@pytest.fixture(scope="module")
def app():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


@pytest.fixture
def win(app, local, tmp_path, monkeypatch):
    from PySide6.QtCore import QEvent, QSettings
    from spinacz import i18n
    monkeypatch.setenv(i18n.ENV_VAR, "pl")
    i18n.set_language("pl")
    QSettings.setDefaultFormat(QSettings.IniFormat)
    QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, str(tmp_path / "ustawienia"))
    from spinacz import main_window
    w = main_window.MainWindow([], theme_override="light")
    w.show()
    # schowek użytkownika zostaje nietknięty
    w.clip = []
    monkeypatch.setattr(w.outputs, "_to_clipboard", w.clip.append)
    yield w
    w.mark_saved()
    w.close()
    for _ in range(20):
        app.processEvents()
        time.sleep(0.01)
    w.deleteLater()
    app.sendPostedEvents(None, QEvent.DeferredDelete)       # bez pętli zdarzeń samo się nie usunie
    QSettings.setDefaultFormat(QSettings.NativeFormat)


def wait(app, cond, timeout=15):
    end = time.monotonic() + timeout
    while not cond() and time.monotonic() < end:
        app.processEvents()
        time.sleep(0.01)
    assert cond()


def test_copy_whole_file_is_unchanged(app, win, tmp_path):
    path = make_pdf(tmp_path / "umowa.pdf", 3)
    win.add_files([path])
    win.outputs.share_copy()
    wait(app, lambda: win.clip)
    got = win.clip[0]
    assert os.path.basename(got) == "umowa.pdf" and open(got, "rb").read() == open(path, "rb").read()
    assert "schowku" in win.toast.text.text() and os.path.dirname(os.path.dirname(got)) == sharing.base_folder()


def test_file_is_reused_until_something_changes(app, win, tmp_path):
    win.add_files([make_pdf(tmp_path / "a.pdf", 3)])
    for n in range(2):
        win.outputs.share_copy()
        wait(app, lambda: len(win.clip) == n + 1)
    assert win.clip[0] == win.clip[1]
    with open(win.clip[0], "ab") as fh:                     # zmieniony w innym programie
        fh.write(b"%")
    win.outputs.share_copy()
    wait(app, lambda: len(win.clip) == 3)
    assert win.clip[2] != win.clip[0]
    win.comp_grid.select_rows([0], 0)
    win.rotate_selected(90)
    win.outputs.share_copy()
    wait(app, lambda: len(win.clip) == 4)
    assert win.clip[3] != win.clip[2] and os.path.basename(win.clip[3]) == "a_nowy.pdf"
    with fitz.open(win.clip[3]) as d:
        assert d[0].rotation == 90


def test_saved_name_is_used(app, win, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QFileDialog
    win.add_files([make_pdf(tmp_path / "a.pdf", 1), make_pdf(tmp_path / "b.pdf", 1)])
    assert win.outputs._name(win.ws.items) == "połączony.pdf"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a, **k: (str(tmp_path / "Oferta 2026.pdf"), ""))
    win.save_document()
    wait(app, lambda: not win._busy)
    assert win.outputs._name(win.ws.items) == "Oferta 2026.pdf"
    win.comp_grid.select_rows([0], 0)
    win.delete_selected()
    assert win.outputs._name(win.ws.items) == "b.pdf"


def menu_texts(win, monkeypatch, found, supported=True):
    from PySide6.QtWidgets import QMenu
    from spinacz import outputs
    seen = []

    class Menu(QMenu):
        def exec(self, *a):
            seen.extend(x.text() for x in self.actions() if not x.isSeparator())
    monkeypatch.setattr(outputs, "QMenu", Menu)
    monkeypatch.setattr(mail, "clients", lambda: found)
    monkeypatch.setattr(winshare, "supported", lambda: supported)
    win.outputs.show_share_menu()
    return seen


def test_share_menu(win, tmp_path, monkeypatch):
    a, b = mail.Client("Outlook", "", True), mail.Client("Thunderbird", "x.dll")
    assert menu_texts(win, monkeypatch, [a]) == []          # pusty dokument
    win.add_files([make_pdf(tmp_path / "a.pdf")])
    rest = ["Kopiuj plik", "Otwórz w innym programie…"]
    assert menu_texts(win, monkeypatch, [a, b]) == ["Udostępnij w Windows…", "Wyślij e-mailem (Outlook)…",
                                                     "Wyślij e-mailem (Thunderbird)…"] + rest
    win.outputs._win_share = None
    assert menu_texts(win, monkeypatch, [a], False) == ["Wyślij e-mailem…"] + rest
    assert menu_texts(win, monkeypatch, [b]) == ["Wyślij e-mailem (Thunderbird)…"] + rest      # nie domyślny
    assert menu_texts(win, monkeypatch, []) == ["Wyślij e-mailem…"] + rest          # bez sprawdzania drugi raz


class FakeCompose:
    code = None
    made = []

    def __init__(self, client, path, subject):
        self.started = time.monotonic()
        FakeCompose.made.append((client, path, subject))

    def result(self):
        return FakeCompose.code


def test_mail_flow(app, win, tmp_path, monkeypatch):
    from PySide6.QtGui import QDesktopServices
    opened = []
    monkeypatch.setattr(QDesktopServices, "openUrl", lambda u: opened.append(u.toString()))
    monkeypatch.setattr(mail, "Compose", FakeCompose)
    FakeCompose.made.clear()
    FakeCompose.code = None
    win.add_files([make_pdf(tmp_path / "Umowa nr 1.pdf")])
    client = mail.Client("Outlook", "", True)
    win.outputs.share_mail(client)
    wait(app, lambda: FakeCompose.made)
    assert FakeCompose.made[0][2] == "Umowa nr 1" and "Outlook" in win.toast.text.text()
    FakeCompose.code = mail.USER_ABORT                      # użytkownik zamknął wiadomość
    wait(app, lambda: not win.outputs._mails)
    assert not opened and not win.clip and not win.outputs._mail_timer.isActive()
    FakeCompose.code = 2                                    # błąd programu pocztowego
    win.outputs.share_mail(client)
    wait(app, lambda: opened)
    assert opened[0].startswith("mailto:?subject=Umowa") and os.path.basename(win.clip[0]) == "Umowa nr 1.pdf"
    win.outputs.share_mail(None)                            # brak programu pocztowego
    assert len(opened) == 2 and "schowku" in win.toast.text.text()


def test_closing_waits_until_mail_opens(win, monkeypatch):
    class Opening(FakeCompose):
        def result(self):
            return 0 if time.monotonic() - self.started > 0.4 else None
    win.outputs._mails.append((Opening(None, "", ""), ""))
    begun = time.monotonic()
    win.outputs.shutdown()
    assert 0.3 < time.monotonic() - begun < 5

    class Stuck(FakeCompose):
        def result(self):
            return None
    c = Stuck(None, "", "")
    c.started -= mail.OPENING + 1                           # okno wiadomości od dawna otwarte – bez czekania
    win.outputs._mails[:] = [(c, "")]
    begun = time.monotonic()
    win.outputs.shutdown()
    c.started = time.monotonic()
    win.outputs.shutdown(wait=False)                        # zamykanie do aktualizacji
    assert time.monotonic() - begun < 2
    win.outputs._mails.clear()


def test_closing_removes_old_files(win):
    old = sharing.new_folder()
    os.utime(old, (time.time() - 2 * sharing.KEEP,) * 2)
    win.outputs.shutdown()
    assert not os.path.exists(old)


def test_long_name_is_shortened(app, win, tmp_path, monkeypatch):
    win.add_files([make_pdf(tmp_path / "a.pdf", 2)])
    monkeypatch.setattr(win.outputs, "_name", lambda items: "ż" * 119 + " . bardzo długa nazwa.pdf")
    win.outputs.share_copy()
    wait(app, lambda: win.clip)
    assert os.path.basename(win.clip[0]) == "ż" * 119 + ".pdf"


def test_windows_share_flow(app, win, tmp_path, monkeypatch):
    calls = []
    win.add_files([make_pdf(tmp_path / "a.pdf")])
    monkeypatch.setattr(winshare, "file", lambda p: ("plik", p))
    monkeypatch.setattr(winshare, "show", lambda hwnd, items, title: calls.append((hwnd, items, title)))
    win.outputs.share_windows()
    wait(app, lambda: calls)
    assert calls[0][0] == int(win.winId()) and calls[0][2] == "a.pdf" and calls[0][1][0][0] == "plik"

    def fail(_p):
        raise winshare.ShareError("x")
    monkeypatch.setattr(winshare, "file", fail)
    win.outputs.share_windows()
    wait(app, lambda: "Nie udało się otworzyć okna" in win.toast.text.text())


def test_open_with_flow(app, win, tmp_path, monkeypatch):
    calls = []
    win.add_files([make_pdf(tmp_path / "a.pdf")])
    monkeypatch.setattr(sharing, "open_with", lambda p: (calls.append(p), True)[1])
    win.outputs.share_open()
    wait(app, lambda: calls)
    monkeypatch.setattr(sharing, "open_with", lambda p: False)
    win.outputs.share_open()
    wait(app, lambda: "listy programów" in win.toast.text.text())


def test_drag_from_button(app, win, tmp_path, monkeypatch):
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest
    from spinacz import outputs
    from spinacz.grid import supported_paths
    drags, menus = [], []

    class Drag:
        def __init__(self, src): pass
        def setMimeData(self, m): drags.append(m)
        def setPixmap(self, p): pass
        def setHotSpot(self, p): pass
        def exec(self, a): assert a == Qt.CopyAction
    monkeypatch.setattr(outputs, "QDrag", Drag)
    monkeypatch.setattr(outputs, "_button_held", lambda: True)
    monkeypatch.setattr(win.outputs, "show_share_menu", lambda: menus.append(1))
    path = make_pdf(tmp_path / "a.pdf", 2)
    win.add_files([path])
    b = win.btn_share
    QTest.mousePress(b, Qt.LeftButton, Qt.NoModifier, QPoint(10, 10))
    from PySide6.QtCore import QEvent, QPointF
    from PySide6.QtGui import QMouseEvent
    for x in (12, 40):
        e = QMouseEvent(QEvent.MouseMove, QPointF(x, 10), b.mapToGlobal(QPointF(x, 10)), Qt.NoButton, Qt.LeftButton,
                        Qt.NoModifier)
        app.sendEvent(b, e)
    QTest.mouseRelease(b, Qt.LeftButton, Qt.NoModifier, QPoint(40, 10))
    assert len(drags) == 1 and not menus and not b.isDown()
    urls = [u.toLocalFile() for u in drags[0].urls()]
    assert os.path.basename(urls[0]) == "a.pdf" and open(urls[0], "rb").read() == open(path, "rb").read()
    assert supported_paths(drags[0]) == []                  # upuszczony na własne okno nic nie dodaje
    drags[0].setData(outputs.SHARE_MIME, b"1")              # z innego okna SoM PDF – zwykłe dodanie pliku
    assert [os.path.basename(p) for p in supported_paths(drags[0])] == ["a.pdf"]
    monkeypatch.setattr(outputs, "_button_held", lambda: False)
    win.outputs.drag()
    assert len(drags) == 1


def test_drag_of_damaged_document_shows_error(win, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QApplication, QMessageBox
    from spinacz import pdfcore
    shown = []
    win.add_files([make_pdf(tmp_path / "a.pdf", 2)])

    def fail(*a, **k):
        raise pdfcore.PdfError("błąd zapisu")
    monkeypatch.setattr(pdfcore, "write_pdf", fail)
    monkeypatch.setattr(QMessageBox, "critical", lambda *a, **k: shown.append(a[2]))
    win.outputs.drag()
    assert shown == ["błąd zapisu"] and QApplication.overrideCursor() is None
    assert os.listdir(sharing.base_folder()) == []


def test_settings_open_shortcuts(win, app):
    from spinacz.update_ui import SettingsDialog
    opened = []
    d = SettingsDialog(win.updates, win.theme, win, on_shortcuts=lambda: opened.append(1))
    d.shortcuts.click()
    assert opened == [1]
    d.deleteLater()


def test_mail_programs_of_the_system():
    """Przeglądarki odpadają (chyba że wybrane do poczty), powtórzenia też; domyślny program jest pierwszy."""
    P = mailto.Program
    found = [P("Zed", r"C:\z.exe", ""), P("Edge", r"C:\Edge.exe", ""), P("Alfa", "Alfa", ""), P("alfa", "alfa", ""), P("", "x", ""), P("Opera", r"C:\o.exe", "")]
    browsers = {r"c:\edge.exe", r"c:\o.exe"}
    assert [p.name for p in mailto.choose(found, browsers, {r"c:\z.exe"})] == ["Zed", "Alfa"]
    assert [p.name for p in mailto.choose(found, browsers, {r"c:\o.exe"})] == ["Opera", "Alfa", "Zed"]
    for _ in range(3):
        for p in mailto.programs():
            assert p.name and p.key and (not p.icon or os.path.isabs(p.icon))


def test_unknown_mail_program_is_not_started():
    assert not mailto.compose(mailto.Program("Nie ma", r"C:\nie ma takiego.exe", ""), "a@b.pl")


@pytest.mark.skipif(sys.platform != "win32", reason="Windows")
@pytest.mark.parametrize("path, ok", [(r"C:\Program Files\Mail\mail.exe", True), (r"\\serwer\udzial\mail.exe", False),
                                      ("//serwer/udzial/mail.exe", False), ("mail.exe", False), ("", False)])
def test_icon_of_a_mail_program_is_a_local_file(path, ok):
    assert mailto.local(path) == (path if ok else "")


def test_chosen_mail_program_gets_the_address(monkeypatch):
    """Wywołanie idzie do wybranego programu z danymi adresu; niczego nie uruchamia (atrapa metody Invoke)."""
    calls = []

    class Handler:
        def __init__(self, key):
            self.key = key

        def call(self, what, index, data, types=()):
            calls.append((self.key, what, index, bool(data)))
    monkeypatch.setattr(mailto, "_handlers", lambda protocol: [Handler("a"), Handler("b")])
    monkeypatch.setattr(mailto, "_key", lambda h: h.key)
    done = []
    t = threading.Thread(target=lambda: done.append(mailto.compose(mailto.Program("B", "b", ""), "a@b.pl")))     # jak w oknie
    t.start()
    t.join()
    assert done == [True] and calls == [("b", "Invoke", 8, True)]
