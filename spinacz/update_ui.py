"""Interfejs aktualizacji: pasek powiadomienia pod nagłówkiem okna i okno ustawień."""
from __future__ import annotations

import threading

from PySide6.QtCore import QDateTime, QFileInfo, QLocale, QPoint, QSize, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QGuiApplication, QIcon
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QFileIconProvider, QFrame, QHBoxLayout, QLabel, QMenu, QMessageBox,
                               QProgressBar, QPushButton, QSizePolicy, QToolButton, QVBoxLayout, QWidget)

from . import APP_NAME, CONTACT_EMAIL, __version__, i18n, icons, qtlang
from .i18n import N_, Retranslator, tr
from .sharing import mailto
from .theme import Theme
from .update import controller as uc
from .update.controller import UpdateController
from .widgets import apply_titlebar, divider

REPO_URL = "https://github.com/Kolachow/som-pdf"

FREQUENCY_TEXTS = (("start", N_("Przy każdym uruchomieniu")), ("day", N_("Raz dziennie")),
                   ("week", N_("Raz w tygodniu")), ("month", N_("Raz w miesiącu")))

# stan → zdanie na pasku (w ustawieniach to samo)
TEXTS = {
    uc.AVAILABLE: N_("Nowa wersja {version}"),
    uc.DOWNLOADING: N_("Pobieranie wersji {version}"),
    uc.VERIFYING: N_("Sprawdzanie pobranego pliku…"),
    uc.READY: N_("Wersja {version} jest gotowa do instalacji"),
    uc.SCHEDULED: N_("Wersja {version} zainstaluje się przy następnym uruchomieniu"),
    uc.DOWNLOAD_FAILED: N_("Nie udało się pobrać aktualizacji"),
    uc.BAD_FILE: N_("Pobrany plik jest nieprawidłowy – został usunięty"),
    uc.NO_SPACE: N_("Nie udało się zapisać aktualizacji na dysku"),
    uc.LAUNCHING: N_("Uruchamianie instalatora…"),
    uc.LAUNCH_FAILED: N_("Instalacja nie została rozpoczęta"),
    uc.OTHER_WINDOWS: N_("Zamknij pozostałe okna SoM PDF i spróbuj ponownie"),
}
_RETRY = (uc.DOWNLOAD_FAILED, uc.BAD_FILE, uc.NO_SPACE, uc.LAUNCH_FAILED, uc.OTHER_WINDOWS)
_DECIDE = (uc.AVAILABLE, uc.READY)


def state_text(c: UpdateController) -> str:
    """Opis stanu jednym zdaniem (pusty, gdy nie ma czego zgłosić)."""
    if c.state in TEXTS:
        return tr(TEXTS[c.state], version=c.version)
    return {
        uc.CHECKING: tr("Sprawdzanie…"),
        uc.UP_TO_DATE: tr("Masz najnowszą wersję"),
        uc.OFFLINE: tr("Brak połączenia z Internetem"),
        uc.CHECK_FAILED: tr("Nie udało się sprawdzić – spróbuj później"),
        uc.OFF: tr("Aktualizacje działają w podpisanej wersji programu"),
    }.get(c.state, "")


def megabytes(c: UpdateController) -> str:
    done, total = c.progress
    loc = qtlang.qlocale()
    return tr("{done} z {total} MB", done=loc.toString(done / 1e6, "f", 1), total=loc.toString(total / 1e6, "f", 1))


def open_url(url: str) -> None:
    QDesktopServices.openUrl(QUrl(url))


def release_page(c: UpdateController) -> str:
    return f"{REPO_URL}/releases/tag/v{c.version}" if c.version else f"{REPO_URL}/releases/latest"


class _Actions:
    """Przyciski decyzji – te same na pasku i w ustawieniach."""

    def __init__(self, c: UpdateController):
        self.c = c
        self.now = self._button(N_("Zainstaluj teraz"), c.install_now, primary=True)
        self.next = self._button(N_("Przy następnym uruchomieniu"), c.install_next)
        self.get = self._button(N_("Pobierz"), lambda: open_url(release_page(c)), primary=True)
        self.retry = self._button(N_("Spróbuj ponownie"), c.retry, primary=True)
        self.undo = self._button(N_("Cofnij"), c.undo_schedule)
        self.cancel = self._button(N_("Anuluj"), c.cancel)
        self.all = (self.cancel, self.undo, self.next, self.get, self.retry, self.now)

    @staticmethod
    def _button(text: str, slot, primary: bool = False) -> QPushButton:
        b = QPushButton()
        b.setProperty("msgid", text)
        if primary:
            b.setProperty("primary", True)
        b.setCursor(Qt.PointingHandCursor)
        b.setFocusPolicy(Qt.TabFocus)
        b.clicked.connect(lambda: slot())
        return b

    def retranslate(self) -> None:
        for b in self.all:
            b.setText(tr(b.property("msgid")))

    def refresh(self) -> None:
        st, inst = self.c.state, self.c.can_install
        self.now.setVisible(inst and st in (*_DECIDE, uc.SCHEDULED))
        self.next.setVisible(inst and st in _DECIDE)
        self.get.setVisible(not inst and st == uc.AVAILABLE)
        self.retry.setVisible(st in _RETRY)
        self.undo.setVisible(st == uc.SCHEDULED)
        self.cancel.setVisible(st == uc.DOWNLOADING)


class UpdateBar(QFrame):
    """Pasek pod nagłówkiem: nowa wersja, postęp pobierania, wynik. Niewidoczny, gdy nie ma nic do pokazania."""

    def __init__(self, c: UpdateController, theme: Theme, parent=None):
        super().__init__(parent)
        self.c = c
        self.theme = theme
        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 12, 14, 0)
        box = QFrame()
        box.setObjectName("UpdateBar")
        box.setMinimumHeight(52)
        outer.addWidget(box)
        lay = QHBoxLayout(box)
        lay.setContentsMargins(16, 8, 8, 8)
        lay.setSpacing(10)
        self.icon = QLabel()
        self.text = QLabel()
        self.text.setObjectName("UpdateText")
        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        self.bar.setRange(0, 1000)
        self.bar.setFixedHeight(8)
        self.bar.setMinimumWidth(120)
        self.bar.setMaximumWidth(260)
        self.amount = QLabel()
        self.amount.setObjectName("Muted")
        self.changes = QPushButton()
        self.changes.setObjectName("LinkButton")
        self.changes.setCursor(Qt.PointingHandCursor)
        self.changes.setFocusPolicy(Qt.TabFocus)
        self.changes.clicked.connect(lambda: open_url(release_page(c)))
        self.close_btn = QToolButton()
        self.close_btn.setAutoRaise(True)
        self.close_btn.setCursor(Qt.PointingHandCursor)
        self.close_btn.clicked.connect(c.dismiss)
        self.actions_ = _Actions(c)
        lay.addWidget(self.icon)
        lay.addWidget(self.text)
        lay.addWidget(self.changes)
        lay.addSpacing(6)
        lay.addWidget(self.bar, 1)
        lay.addWidget(self.amount)
        lay.addStretch(1)
        for b in self.actions_.all:
            lay.addWidget(b)
        lay.addWidget(self.close_btn)
        c.changed.connect(self.refresh)
        self.retranslate()
        self.set_theme(theme)

    def retranslate(self) -> None:
        self.actions_.retranslate()
        self.changes.setText(tr("Co nowego"))
        self.close_btn.setToolTip(tr("Zamknij"))
        self.refresh()

    def set_theme(self, theme: Theme) -> None:
        self.theme = theme
        self.close_btn.setIcon(icons.icon("x", theme, color=theme.muted, size=14))
        self.refresh()

    def refresh(self) -> None:
        c = self.c
        show = c.has_release and not c.dismissed
        if show:
            bad = c.state in _RETRY
            t = self.theme
            self.icon.setPixmap(icons.icon_pixmap("triangle-alert" if bad else "download",
                                                  t.warn if bad else t.accent_ink, 18, self.devicePixelRatioF(), 2))
            self.text.setText(state_text(c))
            self.changes.setVisible(c.state in (*_DECIDE, uc.SCHEDULED))
            loading = c.state == uc.DOWNLOADING
            busy = c.state in (uc.VERIFYING, uc.LAUNCHING)
            self.bar.setVisible(loading or busy)
            self.amount.setVisible(loading)
            if loading:
                done, total = c.progress
                self.bar.setRange(0, 1000)
                self.bar.setValue(int(done * 1000 / total) if total else 0)
                self.amount.setText(megabytes(c))
            elif busy:
                self.bar.setRange(0, 0)
            self.actions_.refresh()
            self.close_btn.setVisible(not (loading or busy))
        self.setVisible(show)


class LaunchDialog(QDialog):
    """Między decyzją „Zainstaluj teraz” a zamknięciem programu: okno główne jest zablokowane, żeby w tym czasie nie
    powstały zmiany, których już nikt nie zapisze. Znika samo – przy starcie instalatora albo gdy się nie uda."""

    def __init__(self, c: UpdateController, theme: Theme, parent=None):
        super().__init__(parent, Qt.Dialog | Qt.CustomizeWindowHint | Qt.WindowTitleHint)
        self.c = c
        self.theme = theme
        self.setWindowTitle(APP_NAME)
        self.setModal(True)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 24, 28, 26)
        lay.setSpacing(14)
        lay.addWidget(QLabel(tr(TEXTS[uc.LAUNCHING])))
        bar = QProgressBar()
        bar.setTextVisible(False)
        bar.setRange(0, 0)
        bar.setFixedHeight(8)
        bar.setMinimumWidth(280)
        lay.addWidget(bar)
        c.changed.connect(self._changed)

    def _changed(self) -> None:
        if self.c.state != uc.LAUNCHING:
            self.accept()

    def reject(self) -> None:
        pass

    def closeEvent(self, e) -> None:
        if self.c.state == uc.LAUNCHING:
            e.ignore()
        else:
            super().closeEvent(e)

    def showEvent(self, e) -> None:
        super().showEvent(e)
        apply_titlebar(self, self.theme)


class SettingsDialog(QDialog):
    """Ustawienia: aktualizacje i informacje o programie. Budowane od nowa przy każdym otwarciu."""
    _written = Signal(str, bool)                            # program pocztowy, czy się otworzył

    def __init__(self, c: UpdateController, theme: Theme, parent=None, *, on_shortcuts=None):
        super().__init__(parent)
        self.c = c
        self.theme = theme
        self.setWindowTitle(tr("Ustawienia"))
        self.setWindowFlag(Qt.WindowContextHelpButtonHint, False)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(26, 22, 26, 20)
        lay.setSpacing(8)
        title = QLabel(tr("Ustawienia"))
        title.setObjectName("DialogTitle")
        lay.addWidget(title)
        lay.addSpacing(6)

        lay.addWidget(self._section(tr("Aktualizacje")))
        self.auto = QCheckBox(tr("Sprawdzaj automatycznie, czy jest nowa wersja"))
        self.auto.setChecked(c.auto)
        self.auto.toggled.connect(self._auto_changed)
        lay.addWidget(self.auto)
        row = QHBoxLayout()
        row.setSpacing(12)
        self.freq_label = QLabel(tr("Jak często:"))
        self.freq = QComboBox()
        for key, text in FREQUENCY_TEXTS:
            self.freq.addItem(tr(text), key)
        self.freq.setCurrentIndex(max(0, self.freq.findData(c.frequency)))
        self.freq.activated.connect(lambda: setattr(c, "frequency", self.freq.currentData()))
        row.addSpacing(26)
        row.addWidget(self.freq_label)
        row.addWidget(self.freq, 1)
        lay.addLayout(row)
        lay.addSpacing(4)

        row = QHBoxLayout()
        row.setSpacing(12)
        self.check = QPushButton(tr("Sprawdź teraz"))
        self.check.setCursor(Qt.PointingHandCursor)
        self.check.setFocusPolicy(Qt.TabFocus)
        self.check.clicked.connect(c.check_now)
        self.status = QLabel()
        self.status.setWordWrap(True)
        self.status.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        row.addWidget(self.check)
        row.addWidget(self.status, 1)
        lay.addLayout(row)
        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(8)
        lay.addWidget(self.bar)
        self.actions_ = _Actions(c)
        self.actions_.retranslate()
        row = QHBoxLayout()
        row.setSpacing(8)
        for b in reversed(self.actions_.all):              # najważniejszy przycisk pierwszy od lewej
            row.addWidget(b)
        row.addStretch(1)
        lay.addLayout(row)
        self.last = QLabel()
        self.last.setObjectName("Hint")
        lay.addWidget(self.last)
        privacy = QLabel(tr("Program łączy się z GitHub tylko po numer wersji i plik aktualizacji. "
                            "Twoje pliki i dane nie są wysyłane."))
        privacy.setObjectName("Hint")
        privacy.setWordWrap(True)
        lay.addWidget(privacy)
        self.portable = QLabel(tr("Wersja przenośna tylko powiadamia o nowej wersji – pobierzesz ją ze strony programu."))
        self.portable.setObjectName("Hint")
        self.portable.setWordWrap(True)
        lay.addWidget(self.portable)

        lay.addSpacing(8)
        lay.addWidget(divider())
        lay.addSpacing(4)
        lay.addWidget(self._section(tr("O programie")))
        lay.addWidget(QLabel(f"{APP_NAME} {__version__}"))
        lic = QLabel(tr("Wolne oprogramowanie na licencji {name}", name="GNU AGPL-3.0"))
        lic.setObjectName("Muted")
        lay.addWidget(lic)
        row = QHBoxLayout()
        row.setSpacing(16)
        row.addWidget(self._link(tr("Kod źródłowy"), REPO_URL))
        row.addWidget(self._link(tr("Licencje składników"), REPO_URL + "/blob/main/THIRD-PARTY-NOTICES.md"))
        row.addStretch(1)
        lay.addLayout(row)
        row = QHBoxLayout()
        row.setSpacing(8)
        contact = QLabel(tr("Kontakt"))
        contact.setObjectName("Muted")
        row.addWidget(contact)
        self.contact = self._link(CONTACT_EMAIL)
        self.contact.clicked.connect(lambda _=False: self._contact_menu())
        row.addWidget(self.contact)
        self.copied = QLabel()
        self.copied.setObjectName("Hint")
        row.addWidget(self.copied)
        row.addStretch(1)
        self._written.connect(self._compose_done)
        lay.addLayout(row)
        lay.addSpacing(12)
        row = QHBoxLayout()
        if on_shortcuts is not None:
            self.shortcuts = QPushButton(icons.icon("keyboard", theme), tr("Skróty klawiszowe"))
            self.shortcuts.setIconSize(QSize(17, 17))
            self.shortcuts.setFocusPolicy(Qt.TabFocus)
            self.shortcuts.setAutoDefault(False)
            self.shortcuts.setToolTip(tr("Skróty klawiszowe (F1)"))
            self.shortcuts.clicked.connect(lambda _=False: on_shortcuts())
            row.addWidget(self.shortcuts)
        row.addStretch(1)
        ok = QPushButton(tr("Zamknij"))
        ok.setProperty("primary", True)
        ok.setFocusPolicy(Qt.TabFocus)
        ok.setDefault(True)
        ok.clicked.connect(self.accept)
        row.addWidget(ok)
        lay.addLayout(row)
        self.setMinimumWidth(500)
        c.changed.connect(self.refresh)
        self.refresh()

    @staticmethod
    def _link(text: str, url: str = "") -> QPushButton:
        b = QPushButton(text)
        b.setObjectName("LinkButton")
        b.setCursor(Qt.PointingHandCursor)
        b.setFocusPolicy(Qt.TabFocus)
        if url:
            b.setToolTip(url)
            b.clicked.connect(lambda _=False: open_url(url))
        return b

    # ------------------------------------------------------------- kontakt
    def contact_menu(self) -> QMenu:
        """Czym napisać do autora: programy pocztowe z tego komputera albo skopiowanie adresu."""
        m = QMenu(self)
        for p in mailto.programs():
            a = m.addAction(self._program_icon(p.icon), p.name.replace("&", "&&"))
            a.triggered.connect(lambda _=False, p=p: self._compose(p))
        if m.isEmpty():
            m.addAction(tr("Nie znaleziono programu pocztowego")).setEnabled(False)
        m.addSeparator()
        m.addAction(icons.icon("copy", self.theme), tr("Kopiuj adres e-mail")).triggered.connect(lambda _=False: self._copy_contact())
        return m

    def _contact_menu(self) -> None:
        m, b = self.contact_menu(), self.contact
        left = b.width() - m.sizeHint().width() if self.isRightToLeft() else 0
        self._popup(m, b.mapToGlobal(QPoint(left, b.height() + 4)))
        m.deleteLater()
        b.setDown(False)

    @staticmethod
    def _popup(m: QMenu, at: QPoint) -> None:
        m.exec(at)

    def _program_icon(self, path: str) -> QIcon:
        icon = QIcon(path)                                  # obrazek; z pliku programu ikonę podaje Windows
        if not icon.availableSizes() and path:
            icon = QFileIconProvider().icon(QFileInfo(path))
        return icon if icon.availableSizes() else icons.icon("mail", self.theme)

    def _compose(self, program: "mailto.Program") -> None:
        def work() -> None:
            ok = mailto.compose(program, CONTACT_EMAIL)
            try:
                self._written.emit(program.name, ok)
            except RuntimeError:
                pass                                        # okno już zamknięte
        threading.Thread(target=work, name="spinacz-mailto", daemon=True).start()

    def _compose_done(self, name: str, ok: bool) -> None:
        if not ok:
            QMessageBox.warning(self, APP_NAME, tr("Nie udało się otworzyć programu „{name}”.", name=name))

    def _copy_contact(self) -> None:
        QGuiApplication.clipboard().setText(CONTACT_EMAIL)
        self.copied.setText(tr("Adres skopiowany"))
        QTimer.singleShot(4000, self.copied, lambda: self.copied.setText(""))

    @staticmethod
    def _section(text: str) -> QLabel:
        lab = QLabel(i18n.upper(text))
        lab.setObjectName("SectionLabel")
        return lab

    def _auto_changed(self, on: bool) -> None:
        self.c.auto = on
        self.refresh()

    def refresh(self) -> None:
        c = self.c
        off = c.state == uc.OFF
        self.auto.setEnabled(not off)
        on = self.auto.isChecked() and not off
        self.freq.setEnabled(on)
        self.freq_label.setEnabled(on)
        self.check.setEnabled(c.state not in (uc.STARTING, uc.OFF, uc.CHECKING))
        self.check.setVisible(c.state in (uc.STARTING, uc.OFF, uc.IDLE, uc.CHECKING, uc.UP_TO_DATE, uc.OFFLINE,
                                          uc.CHECK_FAILED))
        # wynik sprawdzenia automatycznego, które się nie udało, zostaje bez komunikatu
        quiet = c.state in (uc.OFFLINE, uc.CHECK_FAILED) and not c.manual
        self.status.setText("" if quiet else state_text(c))
        loading = c.state == uc.DOWNLOADING
        self.bar.setVisible(loading or c.state in (uc.VERIFYING, uc.LAUNCHING))
        if loading:
            done, total = c.progress
            self.bar.setRange(0, 1000)
            self.bar.setValue(int(done * 1000 / total) if total else 0)
            self.status.setText(f"{state_text(c)} · {megabytes(c)}")
        else:
            self.bar.setRange(0, 0)
        self.actions_.refresh()
        when = c.last_check
        self.last.setVisible(when is not None and not off)
        if when is not None:
            dt = QDateTime.fromSecsSinceEpoch(int(when.timestamp()))
            self.last.setText(tr("Ostatnie sprawdzenie: {when}",
                                 when=qtlang.qlocale().toString(dt, QLocale.ShortFormat)))
        self.portable.setVisible(c.kind == "portable")

    def showEvent(self, e) -> None:
        super().showEvent(e)
        apply_titlebar(self, self.theme)
        self.setFocus()                                     # bez ramki fokusu na pierwszym polu
