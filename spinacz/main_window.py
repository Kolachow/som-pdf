"""Główne okno programu."""
from __future__ import annotations

import os
import subprocess
import sys
import threading
import time
import traceback
from dataclasses import replace

from PySide6.QtCore import QEventLoop, QObject, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QGuiApplication, QKeySequence, QPainter, QPalette
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QCheckBox, QFileDialog, QFrame, QHBoxLayout,
                               QInputDialog, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QMenu,
                               QMessageBox, QPushButton, QSizePolicy, QSplitter, QStackedWidget,
                               QToolButton, QVBoxLayout, QWidget)

from . import APP_NAME, i18n, icons, importers, pdfcore, qtlang
from .grid import PageGridView, supported_paths
from .i18n import N_, Lazy, Retranslator, ntr, tr
from .importers import ConvertError
from .importers.service import ConvertCancelled, ConvertService
from .language_popup import LanguagePopup
from .models import PagesModel, SourcePagesModel, Workspace
from .outputs import Outputs, ShareButton
from .pdfcore import Cancelled, PageItem, PasswordCancelled, PdfError, RangeError
from .preview import PreviewDialog, PreviewEntry, PreviewPanel
from .render import RenderService
from .split_dialog import SplitDialog
from .theme import DARK, LIGHT, Theme, build_palette, build_qss
from .update.controller import UpdateController
from .update_ui import LaunchDialog, SettingsDialog, UpdateBar
from .widgets import BusyOverlay, EmptyState, FileCard, ShortcutsDialog, Slider, Toast, apply_titlebar, divider, set_prop

# teksty tłumaczone dopiero przy użyciu: tr(ROTATION_TEXT[obrót])
ROTATION_TEXT = {90: N_("obrót w prawo"), 180: N_("obrót o 180°"), 270: N_("obrót w lewo")}

MIN_WIDTH, MIN_HEIGHT = 980, 620
NARROW_WIDTH = 1180          # poniżej tej szerokości okna panel podglądu chowa się sam
BIG_FILE = 50 * 1024 * 1024
OVERLAY_DELAY = 0.4                                        # s – dłuższa zamiana pliku pokazuje okno z „Anuluj”


def _one_line(name: str) -> str:
    """Nazwa typu „PDF/A-2b”, której nie wolno dzielić między wiersze."""
    return name.replace("/", "/\u2060").replace("-", "-\u2060")


def _file_filter() -> str:
    """Filtry okna „Dodaj pliki” w bieżącym języku (każdy filtr to osobna, pełna pozycja)."""
    return ";;".join((tr("PDF i obrazy ({patterns})", patterns=importers.PATTERNS),
                      tr("Dokumenty PDF ({patterns})", patterns="*.pdf"),
                      tr("Wszystkie pliki ({patterns})", patterns="*.*")))


def _txt(text) -> str:
    """Tekst do wyświetlenia: msgid (oznaczony N_ w miejscu wywołania) albo funkcja zwracająca tekst."""
    return text() if callable(text) else tr(text)


class _ElidedLabel(QLabel):
    """Jednowierszowa etykieta skracana wielokropkiem, gdy brakuje miejsca. Rozmiar preferowany
    odpowiada pełnemu tekstowi, więc po poszerzeniu okna tekst wraca w całości."""

    def __init__(self, parent=None, mode=Qt.ElideRight, full_text_tip: bool = True):
        super().__init__(parent)
        self._mode = mode
        self._full_text_tip = full_text_tip
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)

    def minimumSizeHint(self) -> QSize:
        s = super().minimumSizeHint()
        return QSize(min(s.width(), self.fontMetrics().horizontalAdvance("M…") * 3), s.height())

    def paintEvent(self, e) -> None:
        rect = self.contentsRect()
        text = self.fontMetrics().elidedText(self.text(), self._mode, rect.width())
        tip = self.text() if text != self.text() else ""
        if self._full_text_tip and self.toolTip() != tip:
            self.setToolTip(tip)
        p = QPainter(self)
        self.style().drawItemText(p, rect, int(self.alignment()), self.palette(), self.isEnabled(), text,
                                  QPalette.WindowText)


class _JobBridge(QObject):
    progress = Signal(int, int)
    done = Signal(object)
    failed = Signal(str)


def _vdiv(h: int = 22) -> QFrame:
    f = QFrame()
    f.setObjectName("VDivider")
    f.setFixedHeight(h)
    return f


class MainWindow(QMainWindow):
    def __init__(self, initial_files: "list[str] | None" = None, theme_override: "str | None" = None):
        super().__init__()
        self.settings = qtlang.app_settings()
        self.theme = {"dark": DARK, "light": LIGHT}.get(theme_override or "") or self._initial_theme()
        # Workspace jako pierwszy potomek okna – niszczony przed przyciskami (sygnały stosu cofania)
        self.ws = Workspace(self)
        self.render = RenderService()
        self.comp_model = PagesModel(self.ws)
        self.src_model = SourcePagesModel(self.ws)
        self._busy = False
        self._job = None
        self._cancel = threading.Event()
        self._preview_ctx = "comp"
        self._preview_row = -1
        self._preview_uid: "int | None" = None
        self._preview_dialog: "PreviewDialog | None" = None
        self._saved_scroll = 0
        self._saved_items: tuple = ()
        self.saved_path = ""                     # plik ostatniego zapisu całego dokumentu
        self._icon_buttons: list[tuple[QWidget, str, str]] = []
        self._split_settings: dict = {}
        self._toast_undo_index: "int | None" = None
        self._auto_hidden = False
        self._closing = False
        self._skip_save_question = False         # aktualizacja: pytanie o zapis już było
        # aktualizacje: start() wywołuje app.py po pokazaniu okna
        self.updates = UpdateController(self.settings, self)
        self._update_items: tuple = ()
        self._launch_dialog = None
        self._converter = ConvertService()       # zamienia inne formaty na PDF (osobny proces, nie blokuje okna)
        self.outputs = Outputs(self)             # druk i udostępnianie
        self._range_selecting = False
        # stałe teksty okna – ustawiane ponownie po zmianie języka (apply_language)
        self._rt = Retranslator()
        self._lang_popup: "LanguagePopup | None" = None
        # lewa część paska stanu: funkcja tworząca tekst (po zmianie języka – w nowym języku)
        self._status_fn = None
        self._status_tag: "str | None" = None
        self._sel_count = 0

        self.setWindowTitle(APP_NAME)
        self.setWindowIcon(icons.app_icon())
        self.setMinimumSize(MIN_WIDTH, MIN_HEIGHT)
        self.setAcceptDrops(True)

        self._build_ui()
        self._build_actions()
        self._connect()
        self.ws.selection_provider = self.selected_uids
        self.apply_theme(self.theme, save=False)
        self._fit_minimum_width()
        self._restore_state()
        self._refresh_files()
        self._refresh_comp_state()
        self.btn_add_sel.installEventFilter(self)
        self.sel_label.installEventFilter(self)
        self.file_list.kb_focus = False
        self.file_list.installEventFilter(self)
        self.file_list.viewport().installEventFilter(self)
        QTimer.singleShot(0, self._initial_focus)
        if initial_files:
            QTimer.singleShot(50, lambda: self.add_files(initial_files))

    def _initial_focus(self) -> None:
        if self.comp_grid.isVisible():
            self.comp_grid.setFocus()
        else:
            self.centralWidget().setFocus()

    def eventFilter(self, obj, ev):
        if obj is self.btn_add_sel and ev.type() == ev.Type.Resize:
            QTimer.singleShot(0, self._update_add_sel_text)
        elif obj is self.sel_label and ev.type() == ev.Type.Resize:
            QTimer.singleShot(0, self._fit_sel_label)
        elif obj is self.file_list and ev.type() in (ev.Type.FocusIn, ev.Type.FocusOut):
            self.file_list.kb_focus = (ev.type() == ev.Type.FocusIn and
                                       ev.reason() in (Qt.TabFocusReason, Qt.BacktabFocusReason))
            self.file_list.viewport().update()
            for i in range(self.file_list.count()):
                card = self.file_list.itemWidget(self.file_list.item(i))
                if card:
                    card.update()
        elif obj is self.file_list.viewport() and ev.type() == ev.Type.MouseButtonPress:
            self.file_list.kb_focus = False
        return super().eventFilter(obj, ev)

    # ================================================================ UI
    def _build_ui(self) -> None:
        central = QWidget()
        central.setObjectName("Central")
        # NoFocus: klik w przycisk nie przenosi fokusu na tło (skróty siatki działają dalej);
        # setFocus() przy starcie i tak działa, więc fokus nie trafia na przycisk w nagłówku
        central.setFocusPolicy(Qt.NoFocus)
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ---------------- nagłówek
        header = QFrame()
        header.setObjectName("Header")
        header.setFixedHeight(64)
        hl = QHBoxLayout(header)
        hl.setContentsMargins(18, 10, 16, 10)
        hl.setSpacing(8)
        self.logo = QLabel()
        self.logo.setFixedSize(36, 36)
        hl.addWidget(self.logo)
        tv = QVBoxLayout()
        tv.setSpacing(0)
        t1 = QLabel(APP_NAME)
        t1.setObjectName("AppTitle")
        # podtytuł może się nie zmieścić (dłuższe tłumaczenia, wąskie okno) – wtedy jest skracany
        # wielokropkiem, zamiast poszerzać okno
        t2 = _ElidedLabel()
        t2.setObjectName("AppSubtitle")
        self.subtitle = t2
        self._rt(lambda: t2.setText(tr("Łączenie i dzielenie plików PDF")))
        tv.addStretch(1)
        tv.addWidget(t1)
        tv.addWidget(t2)
        tv.addStretch(1)
        hl.addLayout(tv)
        hl.addSpacing(14)
        self.btn_add = self._button(N_("Dodaj pliki"), "file-plus", tip=N_("Dodaj pliki PDF lub obrazy (Ctrl+O)"))
        hl.addWidget(self.btn_add)
        hl.addSpacing(4)
        # podpowiedzi Cofnij/Ponów zależą od historii zmian – ustawia je _undo_text_changed()
        self.btn_undo = self._tool("undo-2", "")
        self.btn_redo = self._tool("redo-2", "")
        self._undo_text_changed("")
        self._redo_text_changed("")
        hl.addWidget(self.btn_undo)
        hl.addWidget(self.btn_redo)
        hl.addStretch(1)
        self.btn_lang = self._build_lang_button()
        self.btn_theme = self._tool("moon", "")            # podpowiedź zależy od motywu (apply_theme)
        self.btn_settings = self._tool("settings", N_("Ustawienia"))
        self.btn_panel = self._tool("panel-right", N_("Pokaż / ukryj podgląd"), checkable=True)
        hl.addWidget(self.btn_lang)
        hl.addWidget(self.btn_theme)
        hl.addWidget(self.btn_settings)
        hl.addWidget(self.btn_panel)
        hl.addSpacing(2)
        hl.addWidget(_vdiv(26))
        hl.addSpacing(2)
        self.btn_print = self._tool("printer", N_("Drukuj (Ctrl+P)"))
        self.btn_share = self._tool("share-2", N_("Udostępnij – kliknij albo przeciągnij, aby upuścić plik w innym programie"),
                                    button=ShareButton())
        self.btn_sign = self._tool("shield-check", N_("Zapisz i podpisz cyfrowo"))
        hl.addWidget(self.btn_print)
        hl.addWidget(self.btn_share)
        hl.addWidget(self.btn_sign)
        hl.addSpacing(2)
        self.btn_split = self._button(N_("Podziel…"), "scissors", kind="soft",
                                      tip=N_("Podziel na osobne pliki (Ctrl+Shift+S)"))
        self.btn_save = self._button(N_("Zapisz PDF"), "file-down", kind="primary",
                                     tip=N_("Zapisz nowy dokument jako jeden plik PDF (Ctrl+S)"))
        hl.addWidget(self.btn_split)
        hl.addWidget(self.btn_save)
        self.header = header
        root.addWidget(header)

        # ---------------- powiadomienie o nowej wersji (zwykle niewidoczne)
        self.update_bar = UpdateBar(self.updates, self.theme)
        root.addWidget(self.update_bar)

        # ---------------- treść
        body = QWidget()
        bl = QHBoxLayout(body)
        bl.setContentsMargins(14, 14, 14, 6)
        self.splitter = QSplitter(Qt.Horizontal)
        self.splitter.setHandleWidth(12)
        self.splitter.setChildrenCollapsible(False)
        bl.addWidget(self.splitter)
        root.addWidget(body, 1)

        self.splitter.addWidget(self._build_files_panel())
        self.splitter.addWidget(self._build_doc_panel())
        self.splitter.addWidget(self._build_preview_panel())
        self.splitter.setStretchFactor(0, 0)
        self.splitter.setStretchFactor(1, 1)
        self.splitter.setStretchFactor(2, 0)
        self.splitter.setSizes([300, 740, max(400, self.preview_panel.minimumWidth())])

        # ---------------- pasek stanu
        sb = self.statusBar()
        sb.setSizeGripEnabled(False)
        self.status_left = QLabel("")
        self.status_left.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.status_right = QLabel("")
        sb.addWidget(self.status_left, 1)
        sb.addPermanentWidget(self.status_right)
        sb.setContentsMargins(14, 0, 14, 4)

        self.toast = Toast(central)
        self.overlay = BusyOverlay(central, self.theme)
        self.overlay.cancelRequested.connect(self._cancel_job)

    @staticmethod
    def _head() -> tuple[QWidget, QHBoxLayout]:
        w = QWidget()
        w.setFixedHeight(34)
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(8)
        return w, h

    @staticmethod
    def _badge(text: str) -> QLabel:
        b = QLabel(text)
        b.setObjectName("Badge")
        b.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        return b

    def _panel(self) -> tuple[QFrame, QVBoxLayout]:
        f = QFrame()
        f.setObjectName("Panel")
        lay = QVBoxLayout(f)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(8)
        return f, lay

    def _build_files_panel(self) -> QWidget:
        panel, lay = self._panel()
        panel.setMinimumWidth(260)
        hw, head = self._head()
        title = QLabel()
        title.setObjectName("PanelTitle")
        self._rt(lambda: title.setText(tr("Pliki")))
        self.files_badge = self._badge("0")
        head.addWidget(title, 0, Qt.AlignVCenter)
        head.addWidget(self.files_badge, 0, Qt.AlignVCenter)
        head.addStretch(1)
        self.btn_add_small = self._tool("plus", N_("Dodaj pliki (Ctrl+O)"))
        self.btn_add_small.setFixedSize(30, 30)
        head.addWidget(self.btn_add_small, 0, Qt.AlignVCenter)
        lay.addWidget(hw)

        self.left_split = QSplitter(Qt.Vertical)
        self.left_split.setHandleWidth(10)
        self.left_split.setChildrenCollapsible(False)

        top = QWidget()
        tl = QVBoxLayout(top)
        tl.setContentsMargins(0, 0, 0, 0)
        tl.setSpacing(4)
        self.file_list = QListWidget()
        self.file_list.setObjectName("FileList")
        self.file_list.setSelectionMode(QAbstractItemView.SingleSelection)
        self.file_list.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.file_list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.file_list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.file_list.setSpacing(1)
        self.files_empty = QLabel()
        self._rt(lambda: self.files_empty.setText(
            tr("Nie dodano jeszcze plików.\nPrzeciągnij je na okno albo kliknij +.")))
        self.files_empty.setObjectName("Muted")
        self.files_empty.setAlignment(Qt.AlignCenter)
        self.files_empty.setWordWrap(True)
        tl.addWidget(self.file_list, 1)
        tl.addWidget(self.files_empty, 1)
        self.left_split.addWidget(top)

        bottom = QWidget()
        bl = QVBoxLayout(bottom)
        bl.setContentsMargins(0, 4, 0, 0)
        bl.setSpacing(6)
        bl.addWidget(divider())
        row = QHBoxLayout()
        lab = QLabel()
        lab.setObjectName("SectionLabel")
        self._rt(lambda: lab.setText(tr("STRONY PLIKU")))
        row.addWidget(lab)
        row.addSpacing(8)
        self.src_name = _ElidedLabel(mode=Qt.ElideMiddle, full_text_tip=False)      # podpowiedź: pełna ścieżka
        self.src_name.setObjectName("Muted")
        self.src_name.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.src_name.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        row.addWidget(self.src_name, 1)
        bl.addLayout(row)
        self.src_grid = PageGridView(self.ws, self.render, self.theme, "src",
                                     int(self.settings.value("srcThumb", 96)), self)
        self.src_grid.setModel(self.src_model)
        bl.addWidget(self.src_grid, 1)
        self.src_hint = QLabel()            # tekst zależy od liczby plików (_update_files_texts)
        self.src_hint.setObjectName("Muted")
        self.src_hint.setAlignment(Qt.AlignCenter)
        self.src_hint.setWordWrap(True)
        bl.addWidget(self.src_hint, 1)
        self.range_edit = QLineEdit()
        self._rt(lambda: self.range_edit.setPlaceholderText(tr("Zaznacz strony, np. 1-3, 7")))
        self._rt(lambda: self.range_edit.setToolTip(
            tr("Wpisz numery stron do zaznaczenia; Enter dodaje je do dokumentu")))
        self.range_edit.setClearButtonEnabled(True)
        bl.addWidget(self.range_edit)
        self.range_err = QLabel("")
        self.range_err.setObjectName("ErrorText")
        self.range_err.setWordWrap(True)
        self.range_err.hide()
        bl.addWidget(self.range_err)
        brow = QHBoxLayout()
        brow.setSpacing(6)
        # tekst przycisku zależy od liczby zaznaczonych stron i szerokości (_update_add_sel_text)
        self.btn_add_sel = self._button(None, "list-plus", kind="soft",
                                        tip=N_("Dodaj zaznaczone strony na koniec dokumentu (Enter)"))
        self.btn_add_sel.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.btn_add_sel.setMinimumWidth(110)
        self.btn_add_all = self._button(lambda: tr("Wszystkie", ctx="strony pliku"), "files",
                                        tip=N_("Dodaj wszystkie strony tego pliku"))
        brow.addWidget(self.btn_add_sel, 1)
        brow.addWidget(self.btn_add_all)
        bl.addLayout(brow)
        self.left_split.addWidget(bottom)
        self.left_split.setStretchFactor(0, 1)
        self.left_split.setStretchFactor(1, 2)
        self.left_split.setSizes([200, 400])
        lay.addWidget(self.left_split, 1)

        self.auto_add = QCheckBox()
        self.auto_add.setObjectName("SmallCheck")
        self.auto_add.setFocusPolicy(Qt.TabFocus)
        self.auto_add.setChecked(self.settings.value("autoAdd", True, type=bool))
        self._rt(lambda: self.auto_add.setText(tr("Dodawaj od razu wszystkie strony")))
        self._rt(lambda: self.auto_add.setToolTip(
            tr("Po dodaniu pliku wszystkie jego strony trafią od razu na koniec nowego dokumentu.\n"
               "Wyłącz, jeśli chcesz wybierać pojedyncze strony.")))
        lay.addWidget(self.auto_add)
        return panel

    def _build_doc_panel(self) -> QWidget:
        panel, lay = self._panel()
        panel.setMinimumWidth(380)
        hw, head = self._head()
        title = QLabel()
        title.setObjectName("PanelTitle")
        self._rt(lambda: title.setText(tr("Nowy dokument")))
        self.pages_badge = self._badge("")          # liczby stron i części – _refresh_comp_state
        self.cuts_badge = self._badge("")
        # nazwy przycisku i trybu podziału jak w interfejsie
        self._rt(lambda: self.cuts_badge.setToolTip(
            tr("Dokument ma cięcia – „{split}” → „{mode}” zapisze go w częściach",
               split=tr("Podziel…"), mode=tr("W miejscach cięć"))))
        head.addWidget(title, 0, Qt.AlignVCenter)
        head.addWidget(self.pages_badge, 0, Qt.AlignVCenter)
        head.addWidget(self.cuts_badge, 0, Qt.AlignVCenter)
        head.addStretch(1)
        self.size_small = QLabel()
        self.size_big = QLabel()
        self.thumb_slider = Slider(wheel=True)
        self.thumb_slider.setRange(90, 280)
        self.thumb_slider.setSingleStep(10)
        self.thumb_slider.setPageStep(30)
        self.thumb_slider.setMinimumWidth(60)
        self.thumb_slider.setMaximumWidth(120)
        self._rt(lambda: self.thumb_slider.setToolTip(tr("Rozmiar miniatur (Ctrl + kółko myszy)")))
        self.thumb_slider.setValue(int(self.settings.value("compThumb", 150)))
        self.thumb_slider.setFocusPolicy(Qt.TabFocus)
        head.addWidget(self.size_small, 0, Qt.AlignVCenter)
        head.addWidget(self.thumb_slider, 0, Qt.AlignVCenter)
        head.addWidget(self.size_big, 0, Qt.AlignVCenter)
        lay.addWidget(hw)

        tools = QHBoxLayout()
        tools.setSpacing(2)
        self.sel_label = QLabel("")
        self.sel_label.setObjectName("Muted")
        self.sel_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.sel_label.setMinimumWidth(0)
        self.tb_edit = self._tool("square-pen", N_("Edytuj stronę (Ctrl+E)"))
        self.tb_rot_l = self._tool("rotate-ccw", N_("Obróć w lewo (Shift+R)"))
        self.tb_rot_r = self._tool("rotate-cw", N_("Obróć w prawo (R)"))
        self.tb_dup = self._tool("copy", N_("Duplikuj (Ctrl+D)"))
        self.tb_cut = self._tool("scissors", N_("Cięcie za stroną – miejsce podziału (K)"))
        self.tb_reverse = self._tool("arrow-right-left", N_("Odwróć kolejność (zaznaczonych albo wszystkich)"))
        self.tb_sort = self._tool("layers", N_("Uporządkuj według plików i numerów stron"))
        self.tb_delete = self._tool("trash-2", N_("Usuń zaznaczone strony (Del)"))
        self.tb_clear = self._tool("eraser", N_("Wyczyść cały dokument"))
        tools.addWidget(self.tb_edit)
        tools.addSpacing(4)
        tools.addWidget(_vdiv(18))
        tools.addSpacing(4)
        for w in (self.tb_rot_l, self.tb_rot_r):
            tools.addWidget(w)
        tools.addSpacing(4)
        tools.addWidget(_vdiv(18))
        tools.addSpacing(4)
        tools.addWidget(self.tb_dup)
        tools.addWidget(self.tb_cut)
        tools.addSpacing(4)
        tools.addWidget(_vdiv(18))
        tools.addSpacing(4)
        tools.addWidget(self.tb_reverse)
        tools.addWidget(self.tb_sort)
        tools.addSpacing(4)
        tools.addWidget(_vdiv(18))
        tools.addSpacing(4)
        tools.addWidget(self.tb_delete)
        tools.addSpacing(10)
        tools.addWidget(self.sel_label, 1)
        tools.addWidget(self.tb_clear)
        lay.addLayout(tools)
        lay.addWidget(divider())

        self.doc_stack = QStackedWidget()
        self.empty_state = EmptyState(self.theme)
        self.comp_grid = PageGridView(self.ws, self.render, self.theme, "comp", self.thumb_slider.value(), self)
        self.comp_grid.setModel(self.comp_model)
        self.doc_stack.addWidget(self.empty_state)
        self.doc_stack.addWidget(self.comp_grid)
        lay.addWidget(self.doc_stack, 1)

        self.doc_hint = QLabel()
        self._rt(lambda: self.doc_hint.setText(
            tr("Przeciągnij, by zmienić kolejność  ·  dwuklik – powiększenie  ·  "
               "prawy przycisk – więcej opcji")))
        self.doc_hint.setObjectName("Hint")
        self.doc_hint.setAlignment(Qt.AlignCenter)
        self.doc_hint.setWordWrap(True)
        self.doc_hint.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        lay.addWidget(self.doc_hint)
        return panel

    def _build_preview_panel(self) -> QWidget:
        panel, lay = self._panel()
        hw, head = self._head()
        title = QLabel()
        title.setObjectName("PanelTitle")
        self._rt(lambda: title.setText(tr("Podgląd")))
        head.addWidget(title, 0, Qt.AlignVCenter)
        head.addStretch(1)
        lay.addWidget(hw)
        self.preview = PreviewPanel(self.render, self.ws, self.theme)
        # klik w podgląd nie zabiera fokusu siatce (skróty Delete, R, K działają dalej)
        self.preview.view.setFocusPolicy(Qt.ClickFocus)
        lay.addWidget(self.preview, 1)
        panel.setMinimumWidth(max(280, self.preview.bar.minimumSizeHint().width() + 30))
        self.preview_panel = panel
        return panel

    def _button(self, text, icon_name: str, kind: str = "", tip="") -> QPushButton:
        """text, tip: msgid oznaczony N_() albo funkcja zwracająca tekst (np. z ctx); None/"" – ustawi
        go ktoś inny. Teksty są ponownie ustawiane po zmianie języka."""
        b = QPushButton()
        if text:
            self._rt(lambda: b.setText(_txt(text)))
        b.setIconSize(QSize(17, 17))
        b.setCursor(Qt.PointingHandCursor)
        b.setFocusPolicy(Qt.TabFocus)
        if kind:
            b.setProperty(kind, True)
        if tip:
            self._rt(lambda: b.setToolTip(_txt(tip)))
        role = {"primary": "accent_text", "soft": "accent_ink"}.get(kind, "text")
        self._icon_buttons.append((b, icon_name, role))
        return b

    def _tool(self, icon_name: str, tip, checkable: bool = False, button: "QToolButton | None" = None) -> QToolButton:
        """tip: msgid oznaczony N_() albo funkcja; "" – podpowiedź ustawiana osobno (zależy od stanu)."""
        b = button or QToolButton()
        b.setIconSize(QSize(19, 19))
        if tip:
            self._rt(lambda: (b.setToolTip(_txt(tip)), b.setAccessibleName(_txt(tip))))
        b.setCheckable(checkable)
        b.setAutoRaise(True)
        b.setCursor(Qt.PointingHandCursor)
        self._icon_buttons.append((b, icon_name, "text"))
        return b

    def _build_lang_button(self) -> QToolButton:
        """Przełącznik języka: ikona + kod bieżącego języka; otwiera panel z wyszukiwarką (language_popup.py)."""
        b = QToolButton()
        b.setObjectName("LangButton")
        b.setIconSize(QSize(19, 19))
        b.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        b.setAutoRaise(True)
        b.setCursor(Qt.PointingHandCursor)
        b.clicked.connect(self.show_languages)
        self._icon_buttons.append((b, "languages", "text"))
        self._lang_button = b
        self._update_lang_button()
        return b

    def show_languages(self) -> None:
        if self._lang_popup is None:
            self._lang_popup = LanguagePopup(self.theme, self)
            self._lang_popup.chosen.connect(self.apply_language)
        self._lang_popup.open_below(self._lang_button, self.theme)

    def _update_lang_button(self) -> None:
        lang = i18n.language()
        b = self._lang_button
        b.setText(i18n.BADGES.get(lang, lang.upper()))
        tip = tr("Język interfejsu")
        if lang != "en":
            # po angielsku też – żeby przełącznik dało się znaleźć w nieznanym języku
            tip = " · ".join((tip, "Language"))
        b.setToolTip(tip)
        b.setAccessibleName(tr("Język interfejsu: {name}", name=i18n.LANGUAGES.get(lang, lang)))

    # =========================================================== język
    def apply_language(self, lang: str, save: bool = True) -> None:
        """Zmienia język interfejsu bez ponownego uruchamiania programu."""
        lang = (lang or "").strip().lower()
        if lang == i18n.language():
            self._update_lang_button()
            return
        if self._busy:
            self.toast.show_message(self.theme, tr("Język zmienisz po zakończeniu bieżącej operacji."), "info")
            return
        lang = i18n.set_language(lang)
        qtlang.apply_qt_language(QApplication.instance(), lang)
        if save:
            qtlang.save_language(lang)
        self.retranslate()
        self.toast.show_message(self.theme, tr("Język: {name}", name=i18n.LANGUAGES.get(lang, lang)), "info")

    def _fit_minimum_width(self) -> None:
        """Przyciski nagłówka mieszczą się też w językach z dłuższymi słowami."""
        self.header.layout().activate()
        self.setMinimumWidth(max(MIN_WIDTH, self.header.minimumSizeHint().width()))

    def retranslate(self) -> None:
        """Wszystkie teksty okna w bieżącym języku (i18n.language())."""
        # 1) nazwy plików oznaczonych jako poprzednia wersja – zanim odświeżą się karty i podgląd
        for s in self.ws.registry.values():
            base = getattr(s, "stale_base", None)
            if base is not None:
                s.name = tr("{name} (poprzednia wersja)", name=base)
        # 2) stałe teksty okna i elementów
        self._rt.apply()
        self.empty_state.retranslate()
        self.preview.retranslate()
        if self._preview_dialog is not None:
            self._preview_dialog.retranslate()
        self.overlay.retranslate()
        self.update_bar.retranslate()
        self._toast_undo_index = None
        self.toast.retranslate()                # chowa powiadomienie w poprzednim języku
        self.comp_grid.retranslate()
        self.src_grid.retranslate()
        for i in range(self.file_list.count()):
            card = self.file_list.itemWidget(self.file_list.item(i))
            if card:
                card.retranslate()
        self.ws.retranslate()                   # nazwy kroków historii cofania
        # 3) akcje Cofnij/Ponów mają przedrostek ustalany przy tworzeniu – tworzymy je od nowa
        self._make_undo_actions()
        self._undo_text_changed(self.ws.undo.undoText())
        self._redo_text_changed(self.ws.undo.redoText())
        # 4) teksty zależne od stanu
        self._update_theme_tip()
        self._update_lang_button()
        self._fit_minimum_width()
        self._update_files_texts()
        self._refresh_comp_state()
        self._show_preview(self._preview_ctx, self._preview_row, force=True)
        if self.range_edit.property("error") and self.range_edit.text().strip():
            self._range_changed(self.range_edit.text())       # komunikat błędu zakresu w nowym języku
        if self._status_fn is not None:
            self.status_left.setText(self._status_fn())
        self._update_add_sel_text()
        self._fit_sel_label()
        self._update_status()
        self.header.updateGeometry()

    # =========================================================== akcje
    def _action(self, text: str, slot, shortcut=None, widget: "QWidget | None" = None,
                context=Qt.WindowShortcut) -> QAction:
        """text: msgid oznaczony N_() w miejscu wywołania."""
        a = QAction(self)
        self._rt(lambda: a.setText(tr(text)))
        if shortcut:
            if isinstance(shortcut, (list, tuple)):
                a.setShortcuts([QKeySequence(s) for s in shortcut])
            else:
                a.setShortcut(QKeySequence(shortcut))
            a.setShortcutContext(context)
        a.triggered.connect(lambda _checked=False: slot())
        (widget or self).addAction(a)
        return a

    def _build_actions(self) -> None:
        g = self.comp_grid
        wc = Qt.WidgetWithChildrenShortcut
        self.a_open = self._action(N_("Dodaj pliki…"), self.open_files, QKeySequence.Open)
        self.a_save = self._action(N_("Zapisz jako PDF…"), self.save_document, QKeySequence.Save)
        self.a_split = self._action(N_("Podziel na pliki…"), self.split_document, "Ctrl+Shift+S")
        self.a_print = self._action(N_("Drukuj…"), self.outputs.print_document, QKeySequence.Print)
        self.a_help = self._action(N_("Skróty klawiszowe"), self.show_shortcuts, "F1")
        self.a_undo = self.a_redo = None
        self._make_undo_actions()
        self.a_select_all = self._action(N_("Zaznacz wszystkie"), self.select_all_comp, QKeySequence.SelectAll,
                                         g, wc)
        self.a_delete = self._action(N_("Usuń"), self.delete_selected, [QKeySequence.Delete, "Backspace"], g, wc)
        self.a_rot_r = self._action(N_("Obróć w prawo"), lambda: self.rotate_selected(90), "R", g, wc)
        self.a_rot_l = self._action(N_("Obróć w lewo"), lambda: self.rotate_selected(-90), "Shift+R", g, wc)
        self.a_dup = self._action(N_("Duplikuj"), self.duplicate_selected, "Ctrl+D", g, wc)
        self.a_edit = self._action(N_("Edytuj stronę"), self.edit_page, "Ctrl+E")
        self.a_cut = self._action(N_("Cięcie za stroną"), self.toggle_cut, "K", g, wc)
        self.a_left = self._action(N_("Przesuń w lewo"), lambda: self.move_selected(-1), "Ctrl+Left", g, wc)
        self.a_right = self._action(N_("Przesuń w prawo"), lambda: self.move_selected(1), "Ctrl+Right", g, wc)
        self.a_home = self._action(N_("Przenieś na początek"), lambda: self.move_selected_to(0), "Ctrl+Home", g, wc)
        self.a_end = self._action(N_("Przenieś na koniec"), lambda: self.move_selected_to(None), "Ctrl+End", g, wc)
        self.a_src_all = self._action(N_("Zaznacz wszystkie"), self.src_grid.selectAll, QKeySequence.SelectAll,
                                      self.src_grid, wc)
        self.a_remove_file = self._action(N_("Usuń plik z listy"), self._remove_current_file, QKeySequence.Delete,
                                          self.file_list, wc)

        self.btn_add.clicked.connect(lambda: self.open_files())
        self.btn_add_small.clicked.connect(lambda: self.open_files())
        self.btn_save.clicked.connect(lambda: self.save_document())
        self.btn_split.clicked.connect(lambda: self.split_document())
        self.btn_undo.clicked.connect(lambda: self.ws.undo.undo())
        self.btn_redo.clicked.connect(lambda: self.ws.undo.redo())
        self.btn_print.clicked.connect(lambda: self.outputs.print_document())
        self.btn_sign.clicked.connect(lambda: self.sign_document())
        self.btn_share.clicked.connect(lambda: self.outputs.show_share_menu())
        self.btn_share.dragRequested.connect(self.outputs.drag)
        self.btn_settings.clicked.connect(lambda: self.show_settings())
        self.updates.readyToInstall.connect(self._install_update)
        self.updates.closeProgram.connect(self._close_for_update)
        self.btn_theme.clicked.connect(lambda: self.toggle_theme())
        self.btn_panel.toggled.connect(self.set_preview_visible)
        self.tb_edit.clicked.connect(lambda: self.edit_page())
        self.tb_rot_l.clicked.connect(lambda: self.rotate_selected(-90))
        self.tb_rot_r.clicked.connect(lambda: self.rotate_selected(90))
        self.tb_dup.clicked.connect(lambda: self.duplicate_selected())
        self.tb_cut.clicked.connect(lambda: self.toggle_cut())
        self.tb_reverse.clicked.connect(lambda: self.reverse_pages())
        self.tb_sort.clicked.connect(lambda: self.sort_pages())
        self.tb_delete.clicked.connect(lambda: self.delete_selected())
        self.tb_clear.clicked.connect(lambda: self.clear_document())
        self.btn_add_sel.clicked.connect(lambda: self.add_selected_src_pages())
        self.btn_add_all.clicked.connect(lambda: self.add_all_pages(self.src_model.sid))
        # metody związane (nie lambdy) – Qt rozłącza je automatycznie przy niszczeniu okna
        self.ws.undo.canUndoChanged.connect(self.btn_undo.setEnabled)
        self.ws.undo.canRedoChanged.connect(self.btn_redo.setEnabled)
        self.ws.undo.undoTextChanged.connect(self._undo_text_changed)
        self.ws.undo.redoTextChanged.connect(self._redo_text_changed)
        self.ws.undo.indexChanged.connect(self._undo_index_changed)
        self.btn_undo.setEnabled(False)
        self.btn_redo.setEnabled(False)

    def _make_undo_actions(self) -> None:
        """Akcje Cofnij/Ponów ze skrótami. Przedrostek tekstu QUndoStack ustala przy tworzeniu akcji,
        więc po zmianie języka tworzymy je od nowa (te same skróty)."""
        for a in (self.a_undo, self.a_redo):
            if a is not None:
                self.removeAction(a)
                a.deleteLater()
        self.a_undo = self.ws.undo.createUndoAction(self, tr("Cofnij"))
        self.a_undo.setShortcut(QKeySequence.Undo)
        self.a_redo = self.ws.undo.createRedoAction(self, tr("Ponów"))
        self.a_redo.setShortcuts([QKeySequence("Ctrl+Y"), QKeySequence("Ctrl+Shift+Z")])
        self.addAction(self.a_undo)
        self.addAction(self.a_redo)

    def _undo_text_changed(self, t: str) -> None:
        self.btn_undo.setToolTip(tr("Cofnij: {action} (Ctrl+Z)", action=i18n.lower_first(t)) if t else tr("Cofnij (Ctrl+Z)"))

    def _redo_text_changed(self, t: str) -> None:
        self.btn_redo.setToolTip(tr("Ponów: {action} (Ctrl+Y)", action=i18n.lower_first(t)) if t else tr("Ponów (Ctrl+Y)"))

    def _undo_index_changed(self, idx: int) -> None:
        if self._toast_undo_index is not None and idx != self._toast_undo_index:
            self._toast_undo_index = None
            self.toast.dismiss()
        QTimer.singleShot(0, self._gc_sources)

    def _connect(self) -> None:
        self.ws.changed.connect(self._refresh_comp_state)
        self.ws.sourcesChanged.connect(self._refresh_files)
        self.ws.selectionRequest.connect(self._on_selection_request)
        self.comp_model.modelAboutToBeReset.connect(self._save_scroll)
        self.comp_model.modelReset.connect(self._restore_scroll)

        g = self.comp_grid
        g.selectionModel().selectionChanged.connect(self._comp_selection_changed)
        g.selectionModel().currentChanged.connect(lambda cur, _prev: self._show_preview("comp", cur.row()))
        g.pressed.connect(lambda idx: self._show_preview("comp", idx.row()))
        g.previewRequested.connect(lambda idx: self._open_large_preview("comp", idx.row()))
        g.internalMove.connect(self._on_internal_move)
        g.sourcePagesDropped.connect(self._insert_src_pages)
        g.filesDropped.connect(lambda paths, idx: self.add_files(paths, insert_at=idx))
        g.thumbWheel.connect(lambda d: self.thumb_slider.setValue(self.thumb_slider.value() + d * 15))
        g.customContextMenuRequested.connect(self._comp_menu)

        s = self.src_grid
        s.selectionModel().selectionChanged.connect(self._src_selection_changed)
        s.selectionModel().currentChanged.connect(lambda cur, _prev: self._show_preview("src", cur.row()))
        s.pressed.connect(lambda idx: self._show_preview("src", idx.row()))
        s.previewRequested.connect(lambda idx: self._open_large_preview("src", idx.row()))
        s.activateRequested.connect(self.add_selected_src_pages)
        s.filesDropped.connect(lambda paths, _idx: self.add_files(paths))
        s.thumbWheel.connect(lambda d: self._set_src_thumb(self.src_grid.thumb + d * 12))
        s.customContextMenuRequested.connect(self._src_menu)

        self.empty_state.addRequested.connect(lambda: self.open_files())
        self.empty_state.addAllRequested.connect(lambda: self.add_all_pages(self.src_model.sid))
        self.empty_state.sourcePagesDropped.connect(self._insert_src_pages)
        self.empty_state.filesDropped.connect(lambda paths, idx: self.add_files(paths, insert_at=idx))

        self.file_list.currentRowChanged.connect(self._file_row_changed)
        self.file_list.customContextMenuRequested.connect(self._file_menu)
        self.range_edit.textChanged.connect(self._range_changed)
        self.range_edit.returnPressed.connect(self._range_enter)
        self.thumb_slider.valueChanged.connect(self._comp_thumb_changed)
        self.auto_add.toggled.connect(lambda v: self.settings.setValue("autoAdd", v))
        self.preview.navigateRequested.connect(self._navigate_preview)
        self.preview.enlargeRequested.connect(lambda: self._open_large_preview(self._preview_ctx, self._preview_row))

    # ======================================================== motyw
    def _initial_theme(self) -> Theme:
        v = self.settings.value("theme", "")
        if v == "dark":
            return DARK
        if v == "light":
            return LIGHT
        try:
            return DARK if QGuiApplication.styleHints().colorScheme() == Qt.ColorScheme.Dark else LIGHT
        except Exception:
            return LIGHT

    def toggle_theme(self) -> None:
        self.apply_theme(LIGHT if self.theme.dark else DARK)

    def apply_theme(self, theme: Theme, save: bool = True) -> None:
        self.theme = theme
        app = QApplication.instance()
        app.setPalette(build_palette(theme))
        app.setStyleSheet(build_qss(theme))
        for w, name, role in self._icon_buttons:
            if w is self.btn_theme:
                name = "sun" if theme.dark else "moon"
            w.setIcon(icons.icon(name, theme, color=getattr(theme, role)))
        self._update_theme_tip()
        dpr = self.devicePixelRatioF()
        self.logo.setPixmap(icons.app_icon_pixmap(36, dpr))
        self.size_small.setPixmap(icons.icon_pixmap("image", theme.muted, 13, dpr, 1.8))
        self.size_big.setPixmap(icons.icon_pixmap("image", theme.muted, 18, dpr, 1.6))
        self.comp_grid.set_theme(theme)
        self.src_grid.set_theme(theme)
        self.empty_state.set_theme(theme)
        self.preview.set_theme(theme)
        self.toast.set_theme(theme)
        self.update_bar.set_theme(theme)
        self.overlay.theme = theme
        if self._preview_dialog is not None:
            self._preview_dialog.set_theme(theme)
        for i in range(self.file_list.count()):
            card = self.file_list.itemWidget(self.file_list.item(i))
            if card:
                card.set_theme(theme)
        self._apply_titlebar()
        if save:
            self.settings.setValue("theme", theme.name)

    def _update_theme_tip(self) -> None:
        self.btn_theme.setToolTip(tr("Włącz motyw jasny") if self.theme.dark else tr("Włącz motyw ciemny"))

    def _apply_titlebar(self) -> None:
        apply_titlebar(self, self.theme)
        if self._preview_dialog is not None and self._preview_dialog.isVisible():
            apply_titlebar(self._preview_dialog, self.theme)

    def _preview_need(self) -> int:
        """Szerokość okna potrzebna, by trzy panele zmieściły się w swoich minimalnych rozmiarach."""
        sp = self.splitter
        m = sp.parentWidget().layout().contentsMargins()
        return (sum(max(sp.widget(i).minimumWidth(), sp.widget(i).minimumSizeHint().width())
                    for i in range(sp.count()))
                + (sp.count() - 1) * sp.handleWidth() + m.left() + m.right())

    def set_preview_visible(self, on: bool) -> None:
        self._auto_hidden = False
        if on and not (self.isMaximized() or self.isFullScreen()):
            need = self._preview_need()
            if self.width() < need:
                frame = self.frameGeometry().width() - self.width()
                if need + frame <= self.screen().availableGeometry().width():
                    self.resize(need, self.height())
                else:
                    self.btn_panel.blockSignals(True)
                    self.btn_panel.setChecked(False)
                    self.btn_panel.blockSignals(False)
                    self.toast.show_message(self.theme, tr("Za mało miejsca na panel podglądu – użyj dużego "
                                                           "podglądu (Spacja)."), "info")
                    return
        self.preview_panel.setVisible(on)
        self.settings.setValue("previewVisible", on)

    def resizeEvent(self, e) -> None:
        super().resizeEvent(e)
        narrow = self.width() < NARROW_WIDTH
        was_narrow = e.oldSize().isValid() and e.oldSize().width() < NARROW_WIDTH
        if narrow and not was_narrow and not self.preview_panel.isHidden() and not self._auto_hidden:
            self._auto_hidden = True
            self.preview_panel.hide()
            self.btn_panel.blockSignals(True)
            self.btn_panel.setChecked(False)
            self.btn_panel.blockSignals(False)
        elif not narrow and self._auto_hidden:
            self._auto_hidden = False
            self.preview_panel.show()
            self.btn_panel.blockSignals(True)
            self.btn_panel.setChecked(True)
            self.btn_panel.blockSignals(False)
        self._update_add_sel_text()

    # ======================================================== stan okna
    def _restore_state(self) -> None:
        geo = self.settings.value("geometry")
        if geo is not None:
            self.restoreGeometry(geo)
        else:
            screen = QGuiApplication.primaryScreen().availableGeometry()
            w = max(980, min(1480, int(screen.width() * 0.9)))
            h = max(620, min(900, int(screen.height() * 0.88)))
            self.resize(w, h)
            self.move(screen.x() + (screen.width() - w) // 2, screen.y() + (screen.height() - h) // 2)
        st = self.settings.value("splitter")
        if st is not None:
            self.splitter.restoreState(st)
        lst = self.settings.value("leftSplitter")
        if lst is not None:
            self.left_split.restoreState(lst)
        vis = self.settings.value("previewVisible", True, type=bool)
        self.btn_panel.blockSignals(True)
        self.btn_panel.setChecked(vis)
        self.btn_panel.blockSignals(False)
        self.preview_panel.setVisible(vis)
        self._split_settings = {
            "mode": self.settings.value("split/mode", "ranges"),
            "pattern": self._split_pattern(self.settings.value("split/pattern", "")),
            "every": int(self.settings.value("split/every", 1)),
            "parts": int(self.settings.value("split/parts", 2)),
        }

    @staticmethod
    def _split_pattern(pattern) -> str:
        """Wzorzec nazw części: pusty albo domyślny (w dowolnym języku) → domyślny w bieżącym języku."""
        p = str(pattern or "")
        return i18n.default_pattern() if not p.strip() or i18n.is_default_pattern(p) else p

    def mark_saved(self) -> None:
        self._saved_items = tuple(self.ws.items)
        self.ws.undo.setClean()

    def has_unsaved_changes(self) -> bool:
        return bool(self.ws.items) and tuple(self.ws.items) != self._saved_items

    def _ask_unsaved(self) -> str:
        """Pytanie o niezapisany dokument: "save" | "discard" | ""."""
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Question)
        box.setWindowTitle(APP_NAME)
        box.setText(tr("Nowy dokument nie został zapisany."))
        box.setInformativeText(tr("Czy zapisać go przed zamknięciem programu?"))
        save = box.addButton(tr("Zapisz…"), QMessageBox.AcceptRole)
        discard = box.addButton(tr("Zamknij bez zapisu"), QMessageBox.DestructiveRole)
        box.addButton(tr("Anuluj"), QMessageBox.RejectRole)
        box.setDefaultButton(save)
        box.exec()
        clicked = box.clickedButton()
        box.deleteLater()
        return "save" if clicked is save else "discard" if clicked is discard else ""

    # ======================================================== aktualizacja
    def _install_update(self) -> None:
        """„Zainstaluj teraz”: plik jest pobrany i sprawdzony. Niezapisany dokument – najpierw decyzja użytkownika."""
        if self._busy:
            self.updates.keep_ready()
            self.toast.show_message(self.theme, tr("Aktualizację zainstalujesz po zakończeniu bieżącej operacji."),
                                    "info")
            return
        if self.has_unsaved_changes():
            answer = self._ask_unsaved()
            if answer == "save":
                self.updates.keep_ready()
                self.save_document()               # po zapisie wystarczy ponownie kliknąć „Zainstaluj teraz”
                return
            if answer != "discard":
                self.updates.keep_ready()
                return
        self._update_items = tuple(self.ws.items)      # o tych zmianach użytkownik właśnie zdecydował
        dlg = LaunchDialog(self.updates, self.theme, QApplication.activeModalWidget() or self)
        self._launch_dialog = dlg
        dlg.finished.connect(dlg.deleteLater)
        dlg.open()
        self.updates.launch(i18n.language(), [])

    def _close_for_update(self) -> None:
        dlg, self._launch_dialog = self._launch_dialog, None
        if dlg is not None:
            dlg.accept()
        self._skip_save_question = tuple(self.ws.items) == self._update_items
        self.close()
        self._skip_save_question = False

    def show_settings(self) -> None:
        dlg = SettingsDialog(self.updates, self.theme, self, on_shortcuts=self.show_shortcuts)
        dlg.exec()
        dlg.deleteLater()

    def closeEvent(self, e) -> None:
        if self._busy:
            e.ignore()
            return
        if self.has_unsaved_changes() and not self._skip_save_question:
            answer = self._ask_unsaved()
            if answer == "save":
                e.ignore()
                self.save_document(close_after=True)
                return
            if answer != "discard":
                e.ignore()
                return
        self._closing = True
        self.updates.shutdown()
        self.settings.setValue("geometry", self.saveGeometry())
        self.settings.setValue("splitter", self.splitter.saveState())
        self.settings.setValue("leftSplitter", self.left_split.saveState())
        self.settings.setValue("compThumb", self.comp_grid.thumb)
        self.settings.setValue("srcThumb", self.src_grid.thumb)
        if self._preview_dialog is not None:
            self._preview_dialog.close()
        self.ws.undo.blockSignals(True)
        self.toast.hide()
        self.hide()
        self.render.shutdown()
        self._converter.kill()
        self.outputs.shutdown(wait=not self._skip_save_question)
        self.ws.close_all()
        e.accept()

    # ================================================ okno: przeciąganie plików
    def dragEnterEvent(self, e) -> None:
        if supported_paths(e.mimeData()):
            e.acceptProposedAction()

    def dragMoveEvent(self, e) -> None:
        e.acceptProposedAction()

    def dropEvent(self, e) -> None:
        paths = supported_paths(e.mimeData())
        if paths:
            e.acceptProposedAction()
            self.add_files(paths)

    # ======================================================== pliki
    def open_files(self) -> None:
        if self._busy:
            return
        start = self.settings.value("lastDir", os.path.join(os.path.expanduser("~"), "Documents"))
        paths, _ = QFileDialog.getOpenFileNames(self, tr("Dodaj pliki"), start, _file_filter(),
                                                options=QFileDialog.HideNameFilterDetails)
        if paths:
            self.settings.setValue("lastDir", os.path.dirname(paths[0]))
            self.add_files(paths)

    def _ask_password(self, name: str, attempt: int) -> "str | None":
        QApplication.restoreOverrideCursor()
        if attempt:
            msg = tr("Hasło do „{name}” jest nieprawidłowe. Spróbuj ponownie.\n\nHasło:", name=name)
        else:
            msg = tr("Plik „{name}” jest zabezpieczony hasłem.\n\nHasło:", name=name)
        self.overlay.stop()
        text, ok = QInputDialog.getText(QApplication.activeModalWidget() or self, tr("Plik zabezpieczony"), msg, QLineEdit.Password)
        QApplication.setOverrideCursor(Qt.WaitCursor)
        return text if ok else None

    def _find_source(self, path: str):
        """Wczytany wcześniej plik o tej ścieżce (także ukryty – do ponownego użycia)."""
        key = os.path.normcase(os.path.abspath(path))
        visible = set(self.ws.order)
        best = None
        for s in self.ws.registry.values():
            if os.path.normcase(os.path.abspath(s.path)) == key and not getattr(s, "stale", False):
                if s.sid in visible:
                    return s
                best = best or s
        return best

    def add_files(self, paths: list[str], insert_at: "int | None" = None) -> None:
        if self._busy or not paths:
            return
        empty_dirs = [os.path.abspath(p) for p in paths if os.path.isdir(p) and not pdfcore.expand_paths([p])]
        expanded = pdfcore.expand_paths(paths)
        if not expanded:
            if empty_dirs:
                self.toast.show_message(self.theme, tr("W podanym folderze nie ma plików PDF ani zdjęć."), "info")
            return
        paths = expanded
        loaded: list = []
        reused: list = []
        new_sources: list = []          # nowe i przywrócone pliki w kolejności ścieżek
        dropped: list = []              # wszystkie przyjęte pliki w kolejności ścieżek
        errors: list[str] = [tr("Folder „{folder}” nie zawiera plików PDF ani zdjęć.", folder=d)
                             for d in empty_dirs]
        skipped = 0
        seen: set[str] = set()

        def heavy(p: str) -> bool:
            try:
                return os.path.splitext(p)[1].lower() in importers.IMAGE_EXTS or os.path.getsize(p) > BIG_FILE
            except OSError:
                return False

        show_overlay = len(paths) > 3 or any(heavy(p) for p in paths)
        self._busy = True
        self._cancel.clear()
        if show_overlay:
            self.overlay.start(tr("Wczytywanie plików…"), "")
            self.overlay.bar.setRange(0, len(paths))
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            for i, path in enumerate(paths):
                detail = tr("{i} z {n}: {name}", i=i + 1, n=len(paths), name=os.path.basename(path))
                if show_overlay or self.overlay.isVisible():
                    self.overlay.set_detail(detail)
                if show_overlay:
                    self.overlay.bar.setValue(i)
                    if not self.overlay.isVisible():
                        self.overlay.start(tr("Wczytywanie plików…"), detail)
                QApplication.processEvents()
                if self._cancel.is_set():
                    break
                key = os.path.normcase(os.path.abspath(path))
                if key in seen:
                    continue
                seen.add(key)
                old = self._find_source(path)
                if old is not None and not pdfcore.file_changed(old):
                    if old.sid in self.ws.order or old in new_sources:
                        reused.append(old)
                    else:
                        new_sources.append(old)
                    if old not in dropped:
                        dropped.append(old)
                    continue
                if old is not None:
                    self._mark_stale(old)
                try:
                    fmt = importers.detect(path)
                    prepared = self._convert(path, fmt, detail)
                    src = pdfcore.open_source(path, self.ws.next_color(), self._ask_password, prepared=prepared, fmt=fmt)
                except ConvertCancelled:
                    break
                except PasswordCancelled:
                    skipped += 1
                    continue
                except PdfError as exc:
                    errors.append(str(exc))
                    continue
                except Exception as exc:  # noqa: BLE001
                    traceback.print_exc()
                    errors.append(tr("„{name}”: {error}", name=os.path.basename(path), error=exc))
                    continue
                self.ws.register(src)
                self.render.add_source(src)
                loaded.append(src)
                new_sources.append(src)
                dropped.append(src)
        finally:
            QApplication.restoreOverrideCursor()
            if show_overlay or self.overlay.isVisible():
                self.overlay.stop()
            self._busy = False

        self._converter.close()
        if insert_at is not None:
            add_pages_from = dropped
        elif self.auto_add.isChecked():
            add_pages_from = new_sources
        else:
            add_pages_from = []
        new_pages = [PageItem.make(s.sid, p) for s in add_pages_from for p in range(s.page_count)]
        if new_sources or new_pages:
            order = self.ws.order + tuple(s.sid for s in new_sources)
            items = pdfcore.insert_items(self.ws.items, new_pages,
                                         insert_at if insert_at is not None else len(self.ws.items))
            n = len(new_sources)
            label = Lazy.n(n, "Dodaj {n} plik", "Dodaj {n} pliki", "Dodaj {n} plików") if n else Lazy("Dodaj strony")
            self.ws.apply(label, items=items, order=order, select=[])
            target = new_sources[0] if new_sources else (reused[0] if reused else None)
            if target is not None:
                self._select_file(target.sid)
            fw = QApplication.focusWidget()
            if (fw is None or fw is self.centralWidget()) and self.ws.items:
                QTimer.singleShot(0, self.comp_grid.setFocus)
        if errors:
            # lista niezależnych, pełnych komunikatów
            QMessageBox.warning(self, APP_NAME, tr("Nie wszystkie pliki udało się dodać:\n\n{errors}",
                                                   errors="\n\n".join(errors)))
        if new_sources:
            n = len(new_sources)
            np_ = sum(s.page_count for s in new_sources)
            pages = ntr(np_, "{n} strona", "{n} strony", "{n} stron")
            if new_pages:
                msg = ntr(n, "Dodano {n} plik ({pages})", "Dodano {n} pliki ({pages})",
                          "Dodano {n} plików ({pages})", pages=pages)
            else:
                msg = ntr(n, "Dodano {n} plik ({pages}) – wybierz strony w panelu „{panel}”",
                          "Dodano {n} pliki ({pages}) – wybierz strony w panelu „{panel}”",
                          "Dodano {n} plików ({pages}) – wybierz strony w panelu „{panel}”",
                          pages=pages, panel=tr("Pliki"))
            noted = [s for s in new_sources if s.notes]
            if len(noted) == 1:
                name = f"{noted[0].name}: " if len(new_sources) > 1 else ""
                msg += "".join(f"\n{name}{pdfcore.note_text(c)}" for c in noted[0].notes)
            elif noted:
                msg += "\n" + tr("Uwagi do plików pokażą się po wskazaniu pliku na liście.")
            self._undo_toast(msg, *(("warn", 10000) if noted else ("ok",)))
        elif new_pages:
            n = len(new_pages)
            self._undo_toast(ntr(n, "Dodano {n} stronę", "Dodano {n} strony", "Dodano {n} stron"), "ok")
        elif reused:
            self.toast.show_message(self.theme, tr("Ten plik jest już na liście."), "info")
        elif skipped and not errors:
            self.toast.show_message(self.theme, tr("Pominięto plik zabezpieczony hasłem."), "info")
        elif self._cancel.is_set() and not errors:
            self.toast.show_message(self.theme, tr("Anulowano."), "info")

    def _convert(self, path: str, fmt, detail: str = ""):
        """Zamienia plik na PDF w osobnym procesie, pozwalając oknu się odświeżać i przerwać pracę.
        None = to PDF albo proces pomocniczy niedostępny (zamiana odbędzie się na miejscu)."""
        if fmt is None or fmt.id == "pdf" or not pdfcore.can_open(path):
            return None
        started = time.monotonic()

        def pump() -> None:
            if not self.overlay.isVisible() and not self._cancel.is_set() and time.monotonic() - started > OVERLAY_DELAY:
                self.overlay.start(tr("Wczytywanie plików…"), detail)      # np. duży obraz z rozszerzeniem .pdf
            QApplication.processEvents(QEventLoop.AllEvents, 30)
        try:
            return self._converter.convert(path, fmt, pump, self._cancel.is_set)
        except ConvertError as exc:
            raise pdfcore.convert_error(exc, os.path.basename(path))

    def _gc_sources(self) -> None:
        """Zamyka pliki, do których nie odwołuje się już ani dokument, ani historia cofania."""
        if self._busy or self._closing:
            if not self._closing:
                QTimer.singleShot(500, self._gc_sources)
            return
        live = self.ws.referenced_sids()
        for sid in list(self.ws.registry.keys() - live):
            src = self.ws.registry.pop(sid)
            self.render.forget_source(sid)
            src.close()

    def _refresh_files(self) -> None:
        cur_sid = self.src_model.sid
        self.file_list.blockSignals(True)
        self.file_list.clear()
        usage: dict[int, int] = {}
        for it in self.ws.items:
            usage[it.sid] = usage.get(it.sid, 0) + 1
        for src in self.ws.sources:
            item = QListWidgetItem()
            item.setData(Qt.UserRole, src.sid)
            item.setSizeHint(QSize(10, 64))
            self.file_list.addItem(item)
            card = FileCard(src, self.render, self.theme)
            card.set_used(usage.get(src.sid, 0))
            card.addAllRequested.connect(self.add_all_pages)
            card.removeRequested.connect(self.remove_source)
            self.file_list.setItemWidget(item, card)
        self.file_list.blockSignals(False)
        n = len(self.ws.sources)
        self._update_files_texts()
        self.file_list.setVisible(n > 0)
        self.files_empty.setVisible(n == 0)
        for w in (self.range_edit, self.btn_add_sel, self.btn_add_all):
            w.setVisible(n > 0)
        if n == 0:
            self.range_err.hide()
        sids = [s.sid for s in self.ws.sources]
        if cur_sid in sids:
            self._select_file(cur_sid)
        elif sids:
            self._select_file(sids[-1])
        else:
            self._file_row_changed(-1)
        self.empty_state.set_has_sources(n > 0)
        self._update_status()

    def _update_files_texts(self) -> None:
        """Teksty panelu „Pliki” zależne od liczby plików."""
        n = len(self.ws.sources)
        self.files_badge.setText(str(n))
        self.src_hint.setText(tr("Tu pojawią się strony wybranego pliku.") if n == 0
                              else tr("Wybierz plik z listy, aby zobaczyć jego strony."))

    def _mark_stale(self, src) -> None:
        """Plik zmieniony na dysku (albo nadpisany wynikiem) – zostaje jako poprzednia wersja.
        Pierwotna nazwa jest zapamiętana, żeby po zmianie języka utworzyć dopisek na nowo."""
        src.stale = True
        src.stale_base = src.name
        src.name = tr("{name} (poprzednia wersja)", name=src.name)

    def _select_file(self, sid: int) -> None:
        for i in range(self.file_list.count()):
            if self.file_list.item(i).data(Qt.UserRole) == sid:
                if self.file_list.currentRow() == i:
                    self._file_row_changed(i)
                else:
                    self.file_list.setCurrentRow(i)
                return

    def _file_row_changed(self, row: int) -> None:
        sid = self.file_list.item(row).data(Qt.UserRole) if 0 <= row < self.file_list.count() else None
        for i in range(self.file_list.count()):
            card = self.file_list.itemWidget(self.file_list.item(i))
            if card:
                card.set_selected(i == row)
        if sid != self.src_model.sid:
            self.src_model.set_source(sid)
            self.range_edit.blockSignals(True)
            self.range_edit.clear()
            set_prop(self.range_edit, "error", False)
            self.range_err.hide()
            self.range_edit.blockSignals(False)
            if self._preview_ctx == "src":
                self._show_preview("src", -1, force=True)
        src = self.ws.source(sid) if sid is not None else None
        has = src is not None
        self.src_grid.setVisible(has)
        self.src_hint.setVisible(not has)
        self.range_edit.setEnabled(has)
        self.btn_add_all.setEnabled(has)
        self.src_name.setText(os.path.basename(src.path) if has else "")
        self.src_name.setToolTip(src.path if has else "")
        self._src_selection_changed()

    def _remove_current_file(self) -> None:
        item = self.file_list.currentItem()
        if item is not None:
            self.remove_source(item.data(Qt.UserRole))

    def remove_source(self, sid: int) -> None:
        if self._busy:
            return
        src = self.ws.source(sid)
        if src is None:
            return
        used = sum(1 for it in self.ws.items if it.sid == sid)
        items = [it for it in self.ws.items if it.sid != sid]
        order = [s for s in self.ws.order if s != sid]
        self.ws.apply(Lazy("Usuń plik {name}", name=src.name), items=items, order=order)
        if used:
            msg = ntr(used, "Usunięto „{name}” i {n} stronę z dokumentu",
                      "Usunięto „{name}” i {n} strony z dokumentu",
                      "Usunięto „{name}” i {n} stron z dokumentu", name=src.name)
        else:
            msg = tr("Usunięto „{name}”", name=src.name)
        self._undo_toast(msg)

    def add_all_pages(self, sid: "int | None") -> None:
        if sid is None or self._busy:
            return
        src = self.ws.source(sid)
        if src is None:
            return
        pages = [PageItem.make(sid, p) for p in range(src.page_count)]
        self.ws.apply(Lazy("Dodaj strony z {name}", name=src.name), items=list(self.ws.items) + pages, select=[])
        QTimer.singleShot(0, self.comp_grid.scrollToBottom)
        n = len(pages)
        self._undo_toast(ntr(n, "Dodano {n} stronę z „{name}”", "Dodano {n} strony z „{name}”",
                             "Dodano {n} stron z „{name}”", name=src.name), "ok")

    # ================================================ lewy panel: strony pliku
    def _src_selection_changed(self, *args) -> None:
        if not self._range_selecting and self.range_edit.text().strip() and self.range_edit.property("error"):
            # ręczne zaznaczenie zastępuje błędny zakres
            self.range_edit.blockSignals(True)
            self.range_edit.clear()
            set_prop(self.range_edit, "error", False)
            self.range_err.hide()
            self.range_edit.blockSignals(False)
        n = len(self.src_grid.selected_rows()) if self.src_model.sid is not None else 0
        self.btn_add_sel.setEnabled(n > 0)
        self._update_add_sel_text()

    def _update_add_sel_text(self) -> None:
        """Najdłuższy napis, który mieści się w przycisku (tłumaczenia bywają dłuższe niż polski)."""
        n = len(self.src_grid.selected_rows()) if self.src_model.sid is not None else 0
        if n:
            full = ntr(n, "Dodaj {n} stronę", "Dodaj {n} strony", "Dodaj {n} stron")
            short, tiny = tr("Dodaj ({n})", n=n), str(n)
        else:
            full, short, tiny = tr("Dodaj zaznaczone"), tr("Dodaj", ctx="przycisk"), ""
        fm = self.btn_add_sel.fontMetrics()
        width = self.btn_add_sel.width()
        if fm.horizontalAdvance(full) + 17 + 44 <= width:
            text = full
        elif fm.horizontalAdvance(short) + 17 + 28 <= width:
            text = short
        else:
            text = tiny             # sama liczba przy ikonie (pełny opis w podpowiedzi)
        self.btn_add_sel.setText(text)

    def _range_changed(self, text: str) -> None:
        src = self.ws.source(self.src_model.sid) if self.src_model.sid is not None else None
        if src is None:
            return
        if not text.strip():
            set_prop(self.range_edit, "error", False)
            self.range_err.hide()
            return
        try:
            pages = pdfcore.parse_pages(text, src.page_count)
            set_prop(self.range_edit, "error", False)
            self.range_err.hide()
            self._range_selecting = True
            try:
                self.src_grid.select_rows(pages, pages[0] if pages else None)
            finally:
                self._range_selecting = False
        except RangeError as exc:
            set_prop(self.range_edit, "error", True)
            self.range_err.setText(str(exc))
            self.range_err.show()
            self._range_selecting = True
            try:
                self.src_grid.clearSelection()
            finally:
                self._range_selecting = False

    def _range_enter(self) -> None:
        if self.range_edit.property("error"):
            return
        self.add_selected_src_pages()

    def add_selected_src_pages(self) -> None:
        if self._busy or self.src_model.sid is None:
            return
        rows = self.src_grid.selected_rows()
        if not rows:
            return
        if self.range_edit.text().strip() and not self.range_edit.property("error"):
            # zachowaj kolejność wpisaną w polu zakresu (np. 5-1)
            src = self.ws.source(self.src_model.sid)
            try:
                typed = pdfcore.parse_pages(self.range_edit.text(), src.page_count)
                if sorted(typed) == rows:
                    rows = typed
            except RangeError:
                pass
        self._insert_src_pages([(self.src_model.sid, r) for r in rows], len(self.ws.items))

    def _insert_src_pages(self, pages: list, index: int) -> None:
        if self._busy:
            return
        new = [PageItem.make(int(sid), int(p)) for sid, p in pages if self.ws.source(int(sid)) is not None]
        if not new:
            return
        index = len(self.ws.items) if index is None or index < 0 else index
        items = pdfcore.insert_items(self.ws.items, new, index)
        n = len(new)
        self.ws.apply(Lazy.n(n, "Dodaj {n} stronę", "Dodaj {n} strony", "Dodaj {n} stron", ctx="krok cofania"), items=items,
                      select=[p.uid for p in new])
        self._set_status(lambda: ntr(n, "Dodano {n} stronę do dokumentu", "Dodano {n} strony do dokumentu",
                                     "Dodano {n} stron do dokumentu"))

    def _set_status(self, fn, tag: "str | None" = None) -> None:
        """Komunikat w lewej części paska stanu. fn – funkcja tworząca tekst (wywoływana ponownie
        po zmianie języka) albo None (pusty pasek)."""
        self._status_fn = fn
        self._status_tag = tag
        self.status_left.setText(fn() if fn is not None else "")

    def _set_src_thumb(self, v: int) -> None:
        self.src_grid.set_thumb(max(70, min(200, v)))

    # ================================================ dokument: operacje
    def _comp_thumb_changed(self, v: int) -> None:
        self.comp_grid.set_thumb(v)

    def selected_uids(self) -> list[int]:
        return [c.uid for c in self.comp_grid.selected_cells()]

    def select_all_comp(self) -> None:
        self.comp_grid.selectAll()

    def _undo_toast(self, text: str, kind: str = "info", timeout: int = 5000) -> None:
        """Powiadomienie z przyciskiem „Cofnij”, który cofa dokładnie tę operację."""
        idx = self.ws.undo.index()
        self._toast_undo_index = idx

        def undo():
            if self.ws.undo.index() == idx:
                self.ws.undo.undo()

        self.toast.show_message(self.theme, text, kind, tr("Cofnij"), undo, timeout)

    def delete_selected(self) -> None:
        if self._busy:
            return
        rows = self.comp_grid.selected_rows()
        if not rows:
            return
        uids = self.selected_uids()
        items = pdfcore.remove_items(self.ws.items, uids)
        nxt = items[min(rows[0], len(items) - 1)].uid if items else None
        n = len(uids)
        self.ws.apply(Lazy.n(n, "Usuń {n} stronę", "Usuń {n} strony", "Usuń {n} stron"), items=items,
                      select=[nxt] if nxt else [])
        self._undo_toast(ntr(n, "Usunięto {n} stronę", "Usunięto {n} strony", "Usunięto {n} stron"))

    def rotate_selected(self, delta: int) -> None:
        uids = self.selected_uids()
        if self._busy or not uids:
            return
        self.ws.apply(Lazy("Obróć strony"), items=pdfcore.rotate_items(self.ws.items, uids, delta), select=uids)

    def duplicate_selected(self) -> None:
        uids = self.selected_uids()
        if self._busy or not uids:
            return
        items, copies = pdfcore.duplicate_items(self.ws.items, uids)
        self.ws.apply(Lazy("Duplikuj strony"), items=items, select=copies)

    def toggle_cut(self) -> None:
        uids = self.selected_uids()
        if self._busy or not uids:
            return
        last = self.ws.items[-1].uid if self.ws.items else None
        if all(u == last for u in uids):
            self.toast.show_message(self.theme, tr("Za ostatnią stroną nie trzeba wstawiać cięcia."), "info")
            return
        self.ws.apply(Lazy("Cięcie za stroną"), items=pdfcore.toggle_cuts(self.ws.items, uids), select=uids)

    def clear_cuts(self) -> None:
        self.ws.apply(Lazy("Usuń cięcia"), items=pdfcore.clear_cuts(self.ws.items))

    def move_selected(self, delta: int) -> None:
        uids = self.selected_uids()
        if self._busy or not uids:
            return
        self.ws.apply(Lazy("Przesuń strony"), items=pdfcore.step_items(self.ws.items, uids, delta), select=uids)

    def move_selected_to(self, target: "int | None") -> None:
        uids = self.selected_uids()
        if self._busy or not uids:
            return
        t = len(self.ws.items) if target is None else target
        self.ws.apply(Lazy("Przenieś strony"), items=pdfcore.move_items(self.ws.items, uids, t), select=uids)

    def _on_internal_move(self, uids: list, index: int) -> None:
        if self._busy:
            return
        self.ws.apply(Lazy("Zmień kolejność"), items=pdfcore.move_items(self.ws.items, uids, index), select=uids)

    def reverse_pages(self) -> None:
        if self._busy or not self.ws.items:
            return
        uids = self.selected_uids()
        if len(uids) >= 2:
            self.ws.apply(Lazy("Odwróć kolejność zaznaczonych"), items=pdfcore.reverse_items(self.ws.items, uids),
                          select=uids)
        else:
            self.ws.apply(Lazy("Odwróć kolejność"), items=pdfcore.reverse_items(self.ws.items))

    def sort_pages(self) -> None:
        if self._busy or not self.ws.items:
            return
        self.ws.apply(Lazy("Uporządkuj według plików"), items=pdfcore.sort_by_source(self.ws.items, self.ws.order,
                                                                                          self.ws.registry))

    def clear_document(self) -> None:
        if self._busy or not self.ws.items:
            return
        n = len(self.ws.items)
        self.ws.apply(Lazy("Wyczyść dokument"), items=[], select=[])
        self._undo_toast(tr("Usunięto wszystkie strony ({n})", n=n))

    # ================================================ odświeżanie
    def _save_scroll(self) -> None:
        self._saved_scroll = self.comp_grid.verticalScrollBar().value()

    def _restore_scroll(self) -> None:
        v = self._saved_scroll
        QTimer.singleShot(0, lambda: self.comp_grid.verticalScrollBar().setValue(v))

    def _on_selection_request(self, uids: list) -> None:
        def apply():
            rows = [self.comp_model.row_of(u) for u in uids]
            rows = [r for r in rows if r >= 0]
            if rows:
                self.comp_grid.select_rows(rows, rows[0])
                self.comp_grid.scrollTo(self.comp_model.index(rows[-1]))
                self.comp_grid.scrollTo(self.comp_model.index(rows[0]))
            else:
                self.comp_grid.clearSelection()
        QTimer.singleShot(0, apply)

    def _refresh_comp_state(self) -> None:
        n = len(self.ws.items)
        self.pages_badge.setText(ntr(n, "{n} strona", "{n} strony", "{n} stron"))
        cuts = pdfcore.count_cuts(self.ws.items)
        self.cuts_badge.setVisible(cuts > 0)
        self.cuts_badge.setText(ntr(cuts + 1, "✂ {n} część", "✂ {n} części", "✂ {n} części"))
        if cuts:
            # nazwy przycisku i trybu podziału jak w interfejsie
            self._set_status(lambda: ntr(
                cuts + 1,
                "Cięcia: {cuts} – dokument można zapisać w {n} części ({split} → „{mode}”)",
                "Cięcia: {cuts} – dokument można zapisać w {n} częściach ({split} → „{mode}”)",
                "Cięcia: {cuts} – dokument można zapisać w {n} częściach ({split} → „{mode}”)",
                cuts=cuts, split=tr("Podziel…"), mode=tr("W miejscach cięć")), tag="cuts")
        elif self._status_tag == "cuts":
            self._set_status(None)
        self.doc_stack.setCurrentIndex(1 if n else 0)
        for b in (self.btn_save, self.btn_print, self.btn_share, self.btn_sign):
            b.setEnabled(n > 0)
        self.btn_split.setEnabled(n > 0 or bool(self.ws.sources))
        self.tb_clear.setEnabled(n > 0)
        self.tb_edit.setEnabled(n > 0)
        self.tb_reverse.setEnabled(n > 1)
        self.tb_sort.setEnabled(n > 1)
        self.doc_hint.setVisible(n > 0)
        usage: dict[int, int] = {}
        for it in self.ws.items:
            usage[it.sid] = usage.get(it.sid, 0) + 1
        for i in range(self.file_list.count()):
            item = self.file_list.item(i)
            card = self.file_list.itemWidget(item)
            if card:
                card.set_used(usage.get(item.data(Qt.UserRole), 0))
        self._comp_selection_changed()
        # odśwież podgląd (strona mogła zostać obrócona, przesunięta albo usunięta)
        if self._preview_ctx == "comp":
            row = self.comp_model.row_of(self._preview_uid) if self._preview_uid is not None else -1
            if row < 0 and self._preview_row >= 0 and n:
                row = min(self._preview_row, n - 1)
            self._show_preview("comp", row, force=True)
        self._update_status()

    def _comp_selection_changed(self, *args) -> None:
        k = len(self.comp_grid.selected_rows())
        for w in (self.tb_rot_l, self.tb_rot_r, self.tb_dup, self.tb_cut, self.tb_delete):
            w.setEnabled(k > 0)
        self._sel_count = k
        self._fit_sel_label()
        self._update_status()

    def _fit_sel_label(self) -> None:
        k = self._sel_count
        full = ntr(k, "zaznaczono {n}", "zaznaczono {n}", "zaznaczono {n}") if k else ""
        fm = self.sel_label.fontMetrics()
        self.sel_label.setText(full if fm.horizontalAdvance(full) <= self.sel_label.width() else (str(k) if k else ""))

    def _update_status(self) -> None:
        nf = len(self.ws.sources)
        n = len(self.ws.items)
        k = len(self.comp_grid.selected_rows())
        # niezależne, pełne pozycje rozdzielone kropką
        parts = [ntr(nf, "{n} plik", "{n} pliki", "{n} plików"),
                 ntr(n, "{n} strona w dokumencie", "{n} strony w dokumencie", "{n} stron w dokumencie")]
        if k:
            parts.append(ntr(k, "zaznaczono {n}", "zaznaczono {n}", "zaznaczono {n}"))
        self.status_right.setText("  ·  ".join(parts))

    # ================================================ podgląd
    def _entry(self, ctx: str, row: int) -> "tuple[PreviewEntry | None, int]":
        if ctx == "comp":
            items = self.ws.items
            if not (0 <= row < len(items)):
                return None, len(items)
            it = items[row]
            src = self.ws.source(it.sid)
            if src is None:
                return None, len(items)
            detail = tr("{name}, s. {page}", name=src.name, page=src.origin(it.page) + 1)
            if it.rotation:
                detail = " · ".join((detail, tr(ROTATION_TEXT[it.rotation])))
            label = tr("Strona {n} z {count}", n=row + 1, count=len(items))
            return PreviewEntry(it.sid, it.page, it.rotation, label, detail), len(items)
        sid = self.src_model.sid
        src = self.ws.source(sid) if sid is not None else None
        if src is None or not (0 <= row < src.page_count):
            return None, src.page_count if src else 0
        label = tr("Strona {n} z {count}", n=row + 1, count=src.page_count)
        return PreviewEntry(sid, row, 0, label, src.name), src.page_count

    def _show_preview(self, ctx: str, row: int, force: bool = False) -> None:
        if row < 0 and ctx != self._preview_ctx and not force:
            return
        self._preview_ctx = ctx
        self._preview_row = row
        self.preview.view.setFocusProxy(self.comp_grid if ctx == "comp" else self.src_grid)
        if ctx == "comp":
            self._preview_uid = self.ws.items[row].uid if 0 <= row < len(self.ws.items) else None
        entry, count = self._entry(ctx, row)
        self.preview.show_entry(entry, row, count)
        if self._preview_dialog is not None and self._preview_dialog.isVisible():
            self._preview_dialog.panel.show_entry(entry, row, count)

    def _navigate_preview(self, delta: int) -> None:
        ctx = self._preview_ctx
        _, count = self._entry(ctx, 0)
        if count == 0:
            return
        row = max(0, min(count - 1, self._preview_row + delta))
        if row == self._preview_row:
            return
        grid = self.comp_grid if ctx == "comp" else self.src_grid
        grid.select_rows([row], row)
        self._show_preview(ctx, row)

    def _open_large_preview(self, ctx: str, row: int) -> None:
        if row < 0:
            return
        if self._preview_dialog is None:
            dlg = PreviewDialog(self.render, self.ws, self.theme, self)
            dlg.navigateRequested.connect(self._navigate_preview)
            geo = self.settings.value("previewGeometry")
            if geo is not None:
                dlg.restoreGeometry(geo)
            else:
                scr = self.screen().availableGeometry()
                dlg.resize(int(scr.width() * 0.62), int(scr.height() * 0.86))
            dlg.finished.connect(self._preview_dialog_closed)
            self._preview_dialog = dlg
        entry, count = self._entry(ctx, row)
        self._preview_dialog.set_theme(self.theme)
        self._preview_dialog.show()
        apply_titlebar(self._preview_dialog, self.theme)
        self._preview_dialog.raise_()
        self._preview_dialog.activateWindow()
        self._show_preview(ctx, row)
        self._preview_dialog.panel.show_entry(entry, row, count)
        self._preview_dialog.panel.view.fit_page()

    def _preview_dialog_closed(self, _result: int) -> None:
        if self._preview_dialog is not None:
            self.settings.setValue("previewGeometry", self._preview_dialog.saveGeometry())

    # ================================================ edycja
    def edit_page(self, row: "int | None" = None) -> None:
        """Okno edycji: na stronie row albo bieżącej; zmienione strony to jeden krok cofania."""
        if self._busy or not self.ws.items:
            return
        if row is None:
            rows = self.comp_grid.selected_rows()
            row = rows[0] if rows else max(0, self._preview_row if self._preview_ctx == "comp" else 0)
        row = min(max(row, 0), len(self.ws.items) - 1)
        from .editor.window import EditorDialog
        dlg = EditorDialog(self.ws, self.render, self.theme, self.ws.items, row, self._open_for_edit, self)
        geo = self.settings.value("editorGeometry")
        if geo is not None:
            dlg.restoreGeometry(geo)
        else:
            scr = self.screen().availableGeometry()
            dlg.resize(int(scr.width() * 0.78), int(scr.height() * 0.88))
        try:
            done = dlg.exec() == EditorDialog.Accepted
            self.settings.setValue("editorGeometry", dlg.saveGeometry())
            pages, at = dlg.result_pages, dlg.item.uid
        finally:
            dlg.deleteLater()
        if done and pages:
            items = [replace(it, page=pages[it.uid]) if it.uid in pages else it for it in self.ws.items]
            n = len(pages)
            self.ws.apply(Lazy.n(n, "Zmień {n} stronę", "Zmień {n} strony", "Zmień {n} stron"), items=items, select=[at])

    def _open_for_edit(self, path: str, pump, cancelled):
        """Plik wstawiany w edycji jako obraz (None = przerwano albo zrezygnowano z podania hasła)."""
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            fmt = importers.detect(path)
            prepared = None
            if fmt is not None and fmt.id != "pdf" and pdfcore.can_open(path):
                prepared = self._converter.convert(path, fmt, pump, cancelled)
            return pdfcore.open_source(path, 0, self._ask_password, prepared=prepared, fmt=fmt)
        except ConvertError as exc:
            raise pdfcore.convert_error(exc, os.path.basename(path))
        except (ConvertCancelled, PasswordCancelled):
            return None
        finally:
            QApplication.restoreOverrideCursor()
            self._converter.close()

    # ================================================ menu kontekstowe
    def _menu_add(self, m: QMenu, text: str, slot, icon_name: str, shortcut=None, enabled: bool = True) -> QAction:
        a = m.addAction(icons.icon(icon_name, self.theme), text)
        if shortcut:
            seq = QKeySequence(shortcut)
            a.setShortcut(seq)
            # kolumna skrótu z nazwami klawiszy jak w podpowiedziach (Qt pokazałby własne, np. „Control+D”)
            a.setText(f"{text}\t{i18n.keys(seq.toString(QKeySequence.PortableText))}")
        a.setEnabled(enabled)
        a.triggered.connect(lambda _checked=False: slot())
        return a

    def _comp_menu(self, pos) -> None:
        idx = self.comp_grid.indexAt(pos)
        if idx.isValid() and not self.comp_grid.selectionModel().isSelected(idx):
            self.comp_grid.select_rows([idx.row()], idx.row())
        has = bool(self.selected_uids())
        m = QMenu(self)
        add = lambda *a, **k: self._menu_add(m, *a, **k)  # noqa: E731
        if has:
            add(tr("Duży podgląd"), lambda: self._open_large_preview("comp", self.comp_grid.currentIndex().row()),
                "eye", "Space")
            add(tr("Edytuj stronę…"), lambda: self.edit_page(self.comp_grid.currentIndex().row()), "square-pen", "Ctrl+E")
            m.addSeparator()
            add(tr("Obróć w prawo"), lambda: self.rotate_selected(90), "rotate-cw", "R")
            add(tr("Obróć w lewo"), lambda: self.rotate_selected(-90), "rotate-ccw", "Shift+R")
            add(tr("Duplikuj"), self.duplicate_selected, "copy", "Ctrl+D")
            add(tr("Cięcie za stroną"), self.toggle_cut, "scissors", "K")
            m.addSeparator()
            add(tr("Przenieś na początek"), lambda: self.move_selected_to(0), "chevron-left", "Ctrl+Home")
            add(tr("Przenieś na koniec"), lambda: self.move_selected_to(None), "chevron-right", "Ctrl+End")
            m.addSeparator()
            add(tr("Zapisz zaznaczone jako PDF…"), self.save_selected, "file-down")
            add(tr("Drukuj zaznaczone…"), self.outputs.print_selected, "printer")
            m.addSeparator()
            add(tr("Usuń"), self.delete_selected, "trash-2", "Delete")
        else:
            add(tr("Zaznacz wszystkie"), self.select_all_comp, "check", "Ctrl+A", enabled=bool(self.ws.items))
            add(tr("Dodaj pliki…"), self.open_files, "file-plus", "Ctrl+O")
        if pdfcore.count_cuts(self.ws.items):
            m.addSeparator()
            add(tr("Usuń wszystkie cięcia"), self.clear_cuts, "eraser")
        m.exec(self.comp_grid.viewport().mapToGlobal(pos))
        m.deleteLater()

    def _src_menu(self, pos) -> None:
        idx = self.src_grid.indexAt(pos)
        if idx.isValid() and not self.src_grid.selectionModel().isSelected(idx):
            self.src_grid.select_rows([idx.row()], idx.row())
        m = QMenu(self)
        n = len(self.src_grid.selected_rows())
        self._menu_add(m, tr("Dodaj do dokumentu ({n})", n=n) if n else tr("Dodaj do dokumentu"),
                       self.add_selected_src_pages, "list-plus", QKeySequence(Qt.Key_Enter), enabled=n > 0)
        row = idx.row()
        self._menu_add(m, tr("Duży podgląd"), lambda: self._open_large_preview("src", row), "eye", "Space",
                       enabled=idx.isValid())
        m.addSeparator()
        self._menu_add(m, tr("Zaznacz wszystkie"), self.src_grid.selectAll, "check")
        self._menu_add(m, tr("Dodaj wszystkie strony"), lambda: self.add_all_pages(self.src_model.sid), "files")
        m.exec(self.src_grid.viewport().mapToGlobal(pos))
        m.deleteLater()

    def _file_menu(self, pos) -> None:
        item = self.file_list.itemAt(pos)
        if item is None:
            return
        sid = item.data(Qt.UserRole)
        src = self.ws.source(sid)
        if src is None:
            return
        self.file_list.setCurrentItem(item)
        m = QMenu(self)
        self._menu_add(m, tr("Dodaj wszystkie strony"), lambda: self.add_all_pages(sid), "list-plus")
        self._menu_add(m, tr("Podziel ten plik…"), lambda: self.split_document(source=sid), "scissors")
        self._menu_add(m, tr("Drukuj ten plik…"), lambda: self.outputs.print_source(sid), "printer")
        reveal_icon = "folder-open"  # i18n: ignore (nazwa ikony)
        self._menu_add(m, tr("Pokaż w folderze"), lambda: self._reveal(src.path), reveal_icon)
        m.addSeparator()
        self._menu_add(m, tr("Usuń z listy"), lambda: self.remove_source(sid), "x", "Delete")
        m.exec(self.file_list.viewport().mapToGlobal(pos))
        m.deleteLater()

    # ================================================ zapis i podział
    def _suggest_name(self, items) -> str:
        sids = []
        for it in items:
            if it.sid not in sids:
                sids.append(it.sid)
        if len(sids) == 1:
            src = self.ws.source(sids[0])
            return tr("{stem}_nowy.pdf", stem=src.stem) if src else tr("dokument.pdf")
        return tr("połączony.pdf")

    def _check_target(self, path: str) -> bool:
        key = os.path.normcase(os.path.abspath(path))
        for s in self.ws.registry.values():
            if not s.in_memory and os.path.normcase(os.path.abspath(s.path)) == key:
                QMessageBox.warning(self, APP_NAME, tr("Plik „{name}” jest bardzo duży i pozostaje otwarty jako "
                                                       "źródło – nie można go nadpisać. Wybierz inną nazwę.",
                                                       name=s.name))
                return False
        return True

    def _mark_overwritten(self, paths: list[str]) -> None:
        """Pliki źródłowe nadpisane wynikiem – oznacz je jako poprzednią wersję."""
        keys = {os.path.normcase(os.path.abspath(p)) for p in paths}
        changed = False
        for s in self.ws.registry.values():
            if (os.path.normcase(os.path.abspath(s.path)) in keys and not getattr(s, "stale", False)
                    and pdfcore.file_changed(s)):
                self._mark_stale(s)
                changed = True
        if changed:
            self._refresh_files()

    def _lost_text(self, groups, sources) -> str:
        """Dopisek do powiadomienia o zapisie: utracona zgodność z PDF/A, PDF/X i podpisy."""
        formats, signature = pdfcore.lost_claims(groups, sources)
        text = ""
        if formats:
            text += "\n" + tr("Zapisany plik nie deklaruje już zgodności z {formats}.",
                                formats=", ".join(_one_line(f) for f in formats))
        if signature:
            text += "\n" + tr("Wcześniejszy podpis cyfrowy nie przeszedł do zapisanego pliku.")
        return text

    def sign_document(self) -> None:
        """Zapisz i podpisz: okno z certyfikatem, potem zwykły zapis i podpis gotowego pliku."""
        if self._busy:
            return
        items = list(self.ws.items)
        if not items:
            self.toast.show_message(self.theme, tr("Dokument jest pusty – najpierw dodaj strony."), "warn")
            return
        from .esign.dialog import SignDialog, look_for_fields    # edytor i czcionki dopiero, gdy są potrzebne
        fields, certified = look_for_fields(items, self.ws.registry)
        saved = {k: self.settings.value(f"esign/{k}", "") for k in ("cert", "place", "corner", "url")}
        saved["stamp"] = self.settings.value("esign/stamp", False, type=bool)
        dlg = SignDialog(self.theme, fields, certified, remembered=saved, parent=self)
        try:
            if dlg.exec() != SignDialog.Accepted or dlg.plan is None:
                return
            plan = dlg.plan
            for k, v in dlg.settings().items():
                self.settings.setValue(f"esign/{k}", v)
        finally:
            dlg.deleteLater()
        self.save_document(signing=plan)

    def save_document(self, *, items=None, close_after: bool = False, signing: "SignPlan | None" = None) -> None:
        if self._busy:
            return
        selected_only = items is not None
        items = list(items if items is not None else self.ws.items)
        if not items:
            self.toast.show_message(self.theme, tr("Dokument jest pusty – najpierw dodaj strony."), "warn")
            return
        start = self.settings.value("saveDir", "") or self.settings.value("lastDir", os.path.expanduser("~"))
        name = self._suggest_name(items) if signing is None else \
            tr("{stem}_podpisany.pdf", stem=os.path.splitext(self.outputs._name(items))[0])
        path, _ = QFileDialog.getSaveFileName(self, tr("Zapisz jako PDF") if signing is None else tr("Zapisz i podpisz"),
                                              os.path.join(start, name), tr("Dokument PDF ({patterns})", patterns="*.pdf"))
        if not path:
            return
        if not path.lower().endswith(".pdf"):
            path += ".pdf"
        if not self._check_target(path):
            return
        self.settings.setValue("saveDir", os.path.dirname(path))
        sources = dict(self.ws.registry)
        snapshot = tuple(self.ws.items)
        lost = self._lost_text([items], sources)
        finish = signing.finisher(int(self.winId())) if signing is not None else None

        def job(progress, cancelled):
            return pdfcore.write_pdf(items, sources, path, progress, cancelled,
                                     finish and (lambda tmp: finish(tmp, cancelled)))

        def done(_res):
            if not selected_only:
                self.outputs.signed(items, path if signing is not None else "")
                self._saved_items, self.saved_path = snapshot, path
                if tuple(self.ws.items) == snapshot:
                    self.ws.undo.setClean()
            self._mark_overwritten([path])
            n = len(items)
            if signing is not None:
                msg = tr("Zapisano i podpisano „{name}”", name=os.path.basename(path))
            else:
                msg = ntr(n, "Zapisano „{name}” · {n} strona", "Zapisano „{name}” · {n} strony",
                          "Zapisano „{name}” · {n} stron", name=os.path.basename(path))
            self.toast.show_message(self.theme, msg + lost, "warn" if lost else "ok", tr("Pokaż w folderze"),
                                    lambda: self._reveal(path), timeout=12000 if lost else 7000)
            self._set_status(lambda: tr("Zapisano: {path}", path=path))
            if close_after:
                QTimer.singleShot(0, self.close)

        self._run_job(tr("Zapisywanie dokumentu…") if signing is None else tr("Zapisywanie i podpisywanie…"), job, done)

    def save_selected(self) -> None:
        rows = self.comp_grid.selected_rows()
        if not rows:
            return
        self.save_document(items=[self.ws.items[r] for r in rows])

    def split_document(self, *, source=None) -> None:
        if self._busy:
            return
        if not self.ws.items and not self.ws.sources:
            self.toast.show_message(self.theme, tr("Najpierw dodaj plik PDF do podzielenia."), "warn")
            return
        if source is None:
            source = "comp" if self.ws.items else (self.src_model.sid or self.ws.sources[0].sid)
        src_sel = None
        if self.src_model.sid is not None:
            src_sel = (self.src_model.sid, self.src_grid.selected_rows())
        st = self._split_settings
        same = st.get("source") == source
        folder = st.get("folder", "") if (same and not st.get("folder_auto", True)) else ""  # i18n: ignore (klucz)
        # domyślny wzorzec (z dowolnego języka) – w bieżącym języku
        pattern = self._split_pattern(st.get("pattern", ""))
        dlg = SplitDialog(self.ws, self.theme, default_source=source,
                          comp_selected_rows=self.comp_grid.selected_rows(), src_selected=src_sel,
                          folder=folder, pattern=pattern, mode=st.get("mode", "ranges"),
                          every=st.get("every", 1), parts=st.get("parts", 2), ranges_text=st.get("ranges", "") if same else "",
                          parent=self)
        try:
            if dlg.exec() != SplitDialog.Accepted or dlg.plan is None:
                return
            s = dlg.settings()
            plan = dlg.plan
        finally:
            dlg.deleteLater()           # okno modalne tworzone za każdym razem od nowa
        self._split_settings.update(s)
        for k in ("mode", "pattern", "every", "parts"):
            self.settings.setValue(f"split/{k}", s[k])
        existing = [nm for nm in plan.names if os.path.exists(os.path.join(plan.folder, nm))]
        if existing:
            ne = len(existing)
            # lista nazw (pełne pozycje, po jednej w wierszu) i ewentualnie „… i N innych”
            listing = list(existing[:5])
            if ne > 5:
                listing.append(ntr(ne - 5, "… i {n} inny", "… i {n} inne", "… i {n} innych"))
            text = ntr(ne, "W folderze istnieje już {n} plik o tej nazwie:\n\n{names}\n\nZastąpić go?",
                       "W folderze istnieją już {n} pliki o tych nazwach:\n\n{names}\n\nZastąpić je?",
                       "W folderze istnieje już {n} plików o tych nazwach:\n\n{names}\n\nZastąpić je?",
                       names="\n".join(listing))
            box = QMessageBox(QMessageBox.Question, APP_NAME, text, parent=self)
            yes = box.addButton(tr("Zastąp"), QMessageBox.AcceptRole)
            box.addButton(tr("Anuluj"), QMessageBox.RejectRole)
            box.exec()
            replace = box.clickedButton() is yes
            box.deleteLater()
            if not replace:
                return
        for nm in plan.names:
            if not self._check_target(os.path.join(plan.folder, nm)):
                return
        sources = dict(self.ws.registry)
        lost = self._lost_text(plan.groups, sources)

        def job(progress, cancelled):
            return pdfcore.write_split(plan.groups, plan.names, plan.folder, sources, progress, cancelled)

        def done(paths):
            n = len(paths)
            self._mark_overwritten(paths)
            msg = ntr(n, "Zapisano {n} plik w „{folder}”", "Zapisano {n} pliki w „{folder}”",
                      "Zapisano {n} plików w „{folder}”", folder=plan.folder)
            self.toast.show_message(self.theme, msg + lost, "warn" if lost else "ok", tr("Otwórz folder"),
                                    lambda: self._open_folder(plan.folder), timeout=12000 if lost else 8000)
            self._set_status(lambda: ntr(n, "Podzielono na {n} plik: {folder}", "Podzielono na {n} pliki: {folder}",
                                         "Podzielono na {n} plików: {folder}", folder=plan.folder))

        self._run_job(tr("Dzielenie na pliki…"), job, done)

    def _run_job(self, title: str, fn, on_done) -> None:
        self._busy = True
        self._cancel.clear()
        bridge = _JobBridge()
        self._job = bridge
        self.overlay.start(title, "", cancellable=True)

        def finish():
            self._busy = False
            self._job = None
            self.overlay.stop()

        def ok(res):
            finish()
            on_done(res)

        def fail(msg):
            finish()
            if msg == "__cancel__":
                self.toast.show_message(self.theme, tr("Anulowano."), "info")
            else:
                QMessageBox.critical(self, APP_NAME, msg)

        bridge.progress.connect(self.overlay.progress)
        bridge.done.connect(ok)
        bridge.failed.connect(fail)

        def worker():
            try:
                res = fn(lambda d, t: bridge.progress.emit(d, t), self._cancel.is_set)
                bridge.done.emit(res)
            except Cancelled:
                bridge.failed.emit("__cancel__")
            except PdfError as exc:
                bridge.failed.emit(str(exc))
            except Exception as exc:  # noqa: BLE001
                traceback.print_exc()
                bridge.failed.emit(tr("Nieoczekiwany błąd: {error}", error=exc))

        threading.Thread(target=worker, name="spinacz-job", daemon=True).start()

    def _cancel_job(self) -> None:
        self._cancel.set()
        self.overlay.cancel.setEnabled(False)
        self.overlay.set_detail(Lazy("Przerywanie…"))

    # ================================================ inne
    def _reveal(self, path: str) -> None:
        try:
            subprocess.Popen(["explorer", "/select,", os.path.normpath(path)])
        except Exception:
            self._open_folder(os.path.dirname(path))

    def _open_folder(self, folder: str) -> None:
        try:
            os.startfile(folder)  # type: ignore[attr-defined]
        except Exception:
            pass

    def show_shortcuts(self) -> None:
        dlg = ShortcutsDialog(self)
        dlg.exec()
        dlg.deleteLater()
