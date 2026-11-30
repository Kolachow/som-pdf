"""Okno „Podziel na pliki”."""
from __future__ import annotations

import os
from dataclasses import dataclass

from PySide6.QtCore import QEvent, Qt, QTimer
from PySide6.QtWidgets import (QApplication, QButtonGroup, QComboBox, QDialog, QFileDialog, QFrame, QGridLayout,
                               QHBoxLayout, QLabel, QLineEdit, QPushButton, QRadioButton, QScrollArea, QSpinBox,
                               QVBoxLayout, QWidget)

from . import i18n, icons, pdfcore
from .i18n import ntr, tr
from .models import Workspace
from .pdfcore import PageItem, RangeError
from .theme import Theme
from .widgets import apply_titlebar, set_prop

LABEL_W = 170          # minimalna szerokość kolumny etykiet (rośnie z dłuższymi tłumaczeniami)
SPIN_W = 150           # minimalna szerokość pól liczbowych

# znacznik miejsca na wstawkę HTML w przetłumaczonym zdaniu (_esc go nie zmienia)
_MARK = "\ue000"


@dataclass
class SplitPlan:
    groups: list[list[PageItem]]
    names: list[str]
    folder: str


MODES = ("ranges", "every", "equal", "each", "cuts", "selected")


class SplitDialog(QDialog):
    def __init__(self, ws: Workspace, theme: Theme, *, default_source: "int | str" = "comp",
                 comp_selected_rows: "list[int] | None" = None,
                 src_selected: "tuple[int, list[int]] | None" = None,
                 folder: str = "", pattern: str = "", mode: str = "ranges",
                 every: int = 1, parts: int = 2, ranges_text: str = "", parent=None):
        super().__init__(parent)
        self.ws = ws
        self.theme = theme
        self.comp_selected_rows = comp_selected_rows or []
        self.src_selected = src_selected
        self.plan: "SplitPlan | None" = None
        self._cached = None
        self._folder_auto = not folder
        self.setWindowTitle(tr("Podziel na pliki"))
        self.setWindowFlag(Qt.WindowContextHelpButtonHint, False)
        self.setMinimumWidth(600)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(26, 22, 26, 20)
        lay.setSpacing(8)

        title = QLabel(tr("Podziel na osobne pliki PDF"))
        title.setObjectName("DialogTitle")
        title.setWordWrap(True)
        lay.addWidget(title)
        sub = QLabel(tr("Wybierz, które strony podzielić i w jaki sposób. Oryginalne pliki pozostaną bez zmian."))
        sub.setObjectName("Muted")
        sub.setWordWrap(True)
        lay.addWidget(sub)
        lay.addSpacing(8)

        form = QWidget()
        grid = QGridLayout(form)
        grid.setContentsMargins(0, 0, 8, 0)
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(8)
        grid.setColumnMinimumWidth(0, LABEL_W)
        grid.setColumnStretch(1, 1)
        row = 0

        # źródło
        grid.addWidget(QLabel(tr("Strony z:")), row, 0)
        self.source = QComboBox()
        # długie nazwy plików nie poszerzają okna (pole i tak zajmuje całą dostępną szerokość)
        self.source.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.source.setMinimumContentsLength(24)
        if ws.items:
            n = len(ws.items)
            self.source.addItem(ntr(n, "Nowy dokument  ({n} strona)", "Nowy dokument  ({n} strony)",
                                    "Nowy dokument  ({n} stron)"), "comp")
        for src in ws.sources:
            self.source.addItem(ntr(src.page_count, "{name}  ({n} strona)", "{name}  ({n} strony)",
                                    "{name}  ({n} stron)", name=src.name), src.sid)
        i = self.source.findData(default_source)
        self.source.setCurrentIndex(max(0, i))
        grid.addWidget(self.source, row, 1, 1, 2)
        row += 1

        grid.addWidget(self._section(tr("SPOSÓB PODZIAŁU", ctx="nagłówek sekcji")), row, 0, 1, 3, Qt.AlignBottom)
        grid.setRowMinimumHeight(row, 34)
        row += 1

        self.group = QButtonGroup(self)
        self.radios: dict[str, QRadioButton] = {}

        def add(mode: str, text: str, editor: "QWidget | None", hint: "str | None" = None):
            nonlocal row
            rb = QRadioButton(text)
            rb.setFocusPolicy(Qt.TabFocus)
            self.group.addButton(rb)
            self.radios[mode] = rb
            grid.addWidget(rb, row, 0, Qt.AlignVCenter)
            if editor is not None:
                grid.addWidget(editor, row, 1, 1, 2)
                editor.installEventFilter(self)
                editor.setProperty("mode", mode)
            row += 1
            if hint:
                h = QLabel(hint)
                h.setObjectName("Hint")
                h.setWordWrap(True)
                grid.addWidget(h, row, 1, 1, 2)
                row += 1
            rb.toggled.connect(self._update)

        self.ranges = QLineEdit(ranges_text)
        self.ranges.setPlaceholderText(tr("np. 1-3, 4-10, 11-"))
        self.ranges.textChanged.connect(lambda: self._select("ranges"))
        add("ranges", tr("Według zakresów"), self.ranges,
            tr("Przecinek rozdziela pliki, „+” łączy fragmenty w jeden plik (np. 1-2+5), „7-” oznacza od 7 do końca."))
        self.every = QSpinBox()
        self.every.setRange(1, 9999)
        self.every.setValue(max(1, every))
        self.every.valueChanged.connect(lambda: self._select("every"))
        self.every.valueChanged.connect(self._update_suffixes)
        add("every", tr("Co ile stron"), self._left(self.every, "every"))
        self.parts = QSpinBox()
        self.parts.setRange(2, 9999)
        self.parts.setValue(max(2, parts))
        self.parts.valueChanged.connect(lambda: self._select("equal"))
        self.parts.valueChanged.connect(self._update_suffixes)
        add("equal", tr("Na równe części"), self._left(self.parts, "equal"))
        self._update_suffixes()
        add("each", tr("Każda strona osobno"), None)
        self.cuts_label = QLabel("")
        self.cuts_label.setObjectName("Muted")
        self.cuts_label.setWordWrap(True)
        add("cuts", tr("W miejscach cięć"), self.cuts_label)
        self.sel_label = QLabel("")
        self.sel_label.setObjectName("Muted")
        self.sel_label.setWordWrap(True)
        add("selected", tr("Zaznaczone strony"), self.sel_label)

        grid.addWidget(self._section(tr("ZAPIS", ctx="nagłówek sekcji")), row, 0, 1, 3, Qt.AlignBottom)
        grid.setRowMinimumHeight(row, 34)
        row += 1
        grid.addWidget(QLabel(tr("Folder:")), row, 0)
        self.folder = QLineEdit(folder)
        self.folder.textChanged.connect(self._update)
        self.folder.textEdited.connect(lambda _t: setattr(self, "_folder_auto", False))
        grid.addWidget(self.folder, row, 1)
        self.browse = QPushButton(tr("Wybierz…"))
        self.browse.setFocusPolicy(Qt.TabFocus)
        self.browse.setIcon(icons.icon("folder-open", theme))  # i18n: ignore (nazwa ikony)
        self.browse.clicked.connect(self._browse)
        grid.addWidget(self.browse, row, 2)
        row += 1
        grid.addWidget(QLabel(tr("Nazwy plików:")), row, 0)
        # zapamiętany wzorzec domyślny (dowolnego języka) → domyślny wzorzec bieżącego języka
        if not (pattern or "").strip() or i18n.is_default_pattern(pattern):
            pattern = i18n.default_pattern()
        self.pattern = QLineEdit(pattern)
        self.pattern.textChanged.connect(self._update)
        grid.addWidget(self.pattern, row, 1, 1, 2)
        row += 1
        # {name}, {nr}, {from}, {to} w komunikacie to miejsca na nazwy pól – wstawia je program,
        # zależnie od języka ({nazwa}/{od}/{do} po polsku, {name}/{from}/{to} w pozostałych)
        ph = QLabel(tr("{name} – nazwa pliku, {nr} – numer części, {from} / {to} – pierwsza i ostatnia strona",
                       ctx="pola wzorca", **_pattern_fields()))
        ph.setObjectName("Hint")
        ph.setWordWrap(True)
        grid.addWidget(ph, row, 1, 1, 2)
        row += 1
        # formularz przewija się na niskich ekranach; tytuł, wynik i przyciski zostają widoczne
        scroll = QScrollArea()
        scroll.setWidget(form)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        # poziomy pasek pojawia się tylko wtedy, gdy formularz nie mieści się nawet w oknie szerokim na ekran
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll.setMinimumHeight(min(form.sizeHint().height(), 260))
        # okno nie może być węższe niż formularz (dłuższe tłumaczenia) – patrz też minimalna szerokość niżej
        scroll.setMinimumWidth(form.minimumSizeHint().width() + scroll.verticalScrollBar().sizeHint().width())
        self._scroll, self._form = scroll, form
        lay.addWidget(scroll, 1)

        lay.addSpacing(10)
        lay.addWidget(self._section(tr("WYNIK", ctx="nagłówek sekcji")))
        self.result = QLabel("")
        self.result.setWordWrap(True)
        self.result.setTextFormat(Qt.RichText)
        self.result.setMinimumHeight(self.result.fontMetrics().lineSpacing() * 9)
        self.result.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        lay.addWidget(self.result)

        lay.addSpacing(10)
        btns = QHBoxLayout()
        btns.addStretch(1)
        cancel = QPushButton(tr("Anuluj"))
        cancel.setFocusPolicy(Qt.TabFocus)
        cancel.clicked.connect(self.reject)
        self.ok = QPushButton(tr("Podziel"))
        self.ok.setFocusPolicy(Qt.TabFocus)
        self.ok.setProperty("primary", True)
        self.ok.setIcon(icons.icon("scissors", theme, color=theme.accent_text))
        self.ok.setDefault(True)
        self.ok.clicked.connect(self._accept)
        btns.addWidget(cancel)
        btns.addWidget(self.ok)
        lay.addLayout(btns)

        self.source.currentIndexChanged.connect(self._source_changed)
        self.radios.get(mode if mode in self.radios else "ranges").setChecked(True)
        self._source_changed()
        scr = (parent.screen() if parent is not None else QApplication.primaryScreen()).availableGeometry()
        # jawna minimalna szerokość wyłącza tę z układu – dłuższe tłumaczenia mogą wymagać szerszego okna,
        # ale nie szerszego niż ekran (wtedy formularz przewija się w poziomie)
        max_w = scr.width() - 48
        m = lay.contentsMargins()
        scroll.setMinimumWidth(min(scroll.minimumWidth(), max_w - m.left() - m.right()))
        self.setMinimumWidth(min(max(600, self.minimumSizeHint().width()), max_w))
        self.setMaximumHeight(scr.height() - 48)
        self.resize(self.width(), min(scr.height() - 60, form.sizeHint().height() + 330))

    def showEvent(self, e):
        super().showEvent(e)
        apply_titlebar(self, self.theme)
        if not getattr(self, "_height_fitted", False):
            self._height_fitted = True
            QTimer.singleShot(0, self._fit_height)

    def _fit_height(self) -> None:
        """Wysokość liczona w konstruktorze nie zna jeszcze ostatecznej szerokości (zawijane opisy, dłuższe
        tłumaczenia) – gdy formularz się nie mieści, a ekran pozwala, okno rośnie zamiast przewijać."""
        vp = self._scroll.viewport()
        lay = self._form.layout()
        need = lay.heightForWidth(vp.width()) if lay is not None and lay.hasHeightForWidth() else -1
        if need < 0:
            need = self._form.sizeHint().height()
        extra = need - vp.height()
        if extra > 0:
            self.resize(self.width(), min(self.maximumHeight(), self.height() + extra))

    # ------------------------------------------------------------------
    def _section(self, text: str) -> QLabel:
        lab = QLabel(text)
        lab.setObjectName("SectionLabel")
        return lab

    def _left(self, w: QSpinBox, mode: str) -> QWidget:
        holder = QWidget()
        l = QHBoxLayout(holder)
        l.setContentsMargins(0, 0, 0, 0)
        w.setMinimumWidth(SPIN_W)            # szersze, gdy przetłumaczony przyrostek jest dłuższy
        w.lineEdit().setTextMargins(6, 0, 0, 0)
        l.addWidget(w)
        l.addStretch(1)
        w.installEventFilter(self)
        w.setProperty("mode", mode)
        return holder

    def eventFilter(self, obj, ev):
        if ev.type() == QEvent.FocusIn:
            mode = obj.property("mode")
            if mode:
                self._select(mode)
        return super().eventFilter(obj, ev)

    def _select(self, mode: str) -> None:
        rb = self.radios.get(mode)
        if rb is not None and rb.isEnabled() and not rb.isChecked():
            rb.setChecked(True)
        self._update()

    def _update_suffixes(self, *_args) -> None:
        """Przyrostki pól liczbowych w formie zgodnej z liczbą (np. po ukraińsku 2 частини, 5 частин)."""
        _set_suffix(self.every, ntr(self.every.value(), " str.", " str.", " str.", ctx="przyrostek liczby"))
        _set_suffix(self.parts, ntr(self.parts.value(), " część", " części", " części", ctx="przyrostek liczby"))

    def _browse(self) -> None:
        d = QFileDialog.getExistingDirectory(self, tr("Wybierz folder na pliki"),
                                             self.folder.text() or os.path.expanduser("~"))
        if d:
            self._folder_auto = False
            self.folder.setText(os.path.normpath(d))

    def current_mode(self) -> str:
        for m, rb in self.radios.items():
            if rb.isChecked():
                return m
        return "ranges"

    def _sequence(self) -> list[PageItem]:
        data = self.source.currentData()
        if data == "comp":
            return list(self.ws.items)
        src = self.ws.source(data)
        if src is None:
            return []
        return [PageItem(0, src.sid, p) for p in range(src.page_count)]

    def _selected_indices(self) -> list[int]:
        data = self.source.currentData()
        if data == "comp":
            return list(self.comp_selected_rows)
        if self.src_selected and self.src_selected[0] == data:
            return list(self.src_selected[1])
        return []

    def _base_name(self) -> str:
        data = self.source.currentData()
        if data == "comp":
            sids = {it.sid for it in self.ws.items}
            if len(sids) == 1:
                src = self.ws.source(next(iter(sids)))
                if src:
                    return src.stem
            return tr("dokument", ctx="nazwa pliku")
        src = self.ws.source(data)
        return src.stem if src else tr("dokument", ctx="nazwa pliku")

    def _source_changed(self) -> None:
        data = self.source.currentData()
        seq = self._sequence()
        ncuts = pdfcore.count_cuts(seq) if data == "comp" else 0
        self.radios["cuts"].setEnabled(ncuts > 0)
        if data != "comp":
            self.cuts_label.setText(tr("dostępne dla nowego dokumentu"))
        elif ncuts:
            self.cuts_label.setText(tr("{cuts} → {files}", ctx="cięcia → pliki",
                                       cuts=ntr(ncuts, "{n} cięcie", "{n} cięcia", "{n} cięć"),
                                       files=ntr(ncuts + 1, "{n} plik", "{n} pliki", "{n} plików")))
        else:
            self.cuts_label.setText(tr("brak cięć – zaznacz stronę w dokumencie i naciśnij K"))
        nsel = len(self._selected_indices())
        self.radios["selected"].setEnabled(nsel > 0)
        self.sel_label.setText(ntr(nsel, "{n} strona → jeden plik", "{n} strony → jeden plik",
                                   "{n} stron → jeden plik") if nsel
                               else tr("brak zaznaczonych stron"))
        if not self.current_radio_enabled():
            self.radios["ranges"].setChecked(True)
        if ncuts and data == "comp" and self.current_mode() == "ranges" and not self.ranges.text().strip():
            self.radios["cuts"].setChecked(True)
        if self._folder_auto or not self.folder.text().strip():
            self.folder.setText(self._default_folder())
        self._update()

    def current_radio_enabled(self) -> bool:
        rb = self.radios.get(self.current_mode())
        return rb is not None and rb.isEnabled()

    def _default_folder(self) -> str:
        data = self.source.currentData()
        if data == "comp":
            if self.ws.items:
                src = self.ws.source(self.ws.items[0].sid)
                if src:
                    return os.path.dirname(src.path)
        else:
            src = self.ws.source(data)
            if src:
                return os.path.dirname(src.path)
        return os.path.join(os.path.expanduser("~"), "Documents")

    def _groups(self) -> list[list[int]]:
        seq = self._sequence()
        n = len(seq)
        mode = self.current_mode()
        if n == 0:
            raise RangeError(tr("Brak stron do podziału."))
        if mode == "ranges":
            return pdfcore.parse_groups(self.ranges.text(), n)
        if mode == "every":
            return pdfcore.plan_every_n(n, self.every.value())
        if mode == "equal":
            if self.parts.value() > n:
                raise RangeError(ntr(n, "Nie da się podzielić {n} strony na {parts} części.",
                                     "Nie da się podzielić {n} stron na {parts} części.",
                                     "Nie da się podzielić {n} stron na {parts} części.", parts=self.parts.value()))
            return pdfcore.plan_equal_parts(n, self.parts.value())
        if mode == "each":
            return pdfcore.plan_each_page(n)
        if mode == "cuts":
            return pdfcore.plan_cuts(seq)
        if mode == "selected":
            sel = self._selected_indices()
            if not sel:
                raise RangeError(tr("Nie zaznaczono stron."))
            return [sorted(sel)]
        return []

    def _update(self) -> None:
        t = self.theme
        self._cached = None
        if self.current_mode() == "ranges" and not self.ranges.text().strip():
            set_prop(self.ranges, "error", False)
            self.result.setText(_span(t.muted, tr("Wpisz zakresy stron, np. 1-3, 4-6, 7- "
                                                  "albo wybierz inny sposób podziału.")))
            self.ok.setEnabled(False)
            return
        try:
            groups = self._groups()
            names = pdfcore.split_names(self.pattern.text().strip() or i18n.default_pattern(),
                                        self._base_name(), groups)
            set_prop(self.ranges, "error", False)
            set_prop(self.pattern, "error", False)
        except RangeError as exc:
            if self.current_mode() == "ranges":
                set_prop(self.ranges, "error", True)
            self.result.setText(_span(t.danger, str(exc)))
            self.ok.setEnabled(False)
            return
        folder = self.folder.text().strip()
        if not folder:
            self.result.setText(_span(t.danger, tr("Wybierz folder, w którym zapisać pliki.")))
            self.ok.setEnabled(False)
            return
        if not os.path.isabs(folder):
            self.result.setText(_span(t.danger, tr("Podaj pełną ścieżkę folderu, np. C:\\Users\\…\\Dokumenty.")))
            self.ok.setEnabled(False)
            return
        n = len(groups)
        lines = []
        for nm, g in list(zip(names, groups))[:7]:
            pages = pdfcore.describe_group(g)
            desc = tr("strona {pages}", pages=pages) if len(g) == 1 else tr("strony {pages}", pages=pages)
            lines.append(_span(t.text, nm) + _span(t.muted, " — " + desc))
        if n > 7:
            lines.append(_span(t.muted, ntr(n - 7, "… i {n} więcej", "… i {n} więcej", "… i {n} więcej",
                                            ctx="lista plików")))
        # całe zdanie w jednym komunikacie (szyk zależy od języka); ścieżkę wstawiamy po escapowaniu
        sentence = ntr(n, "Powstanie {n} plik w folderze {folder}", "Powstaną {n} pliki w folderze {folder}",
                       "Powstanie {n} plików w folderze {folder}", folder=_MARK)
        head = "<b>" + _esc(sentence).replace(_MARK, "</b>" + _span(t.muted, folder) + "<b>") + "</b>"
        self.result.setText(head + "<br>" + "<br>".join(lines))
        self.ok.setEnabled(True)
        self._cached = (groups, names, folder)

    def _accept(self) -> None:
        self._update()
        if not self._cached:
            return
        groups, names, folder = self._cached
        problem = pdfcore.check_writable(folder)
        if problem:
            self.result.setText(_span(self.theme.danger, problem))
            self.ok.setEnabled(False)
            return
        seq = self._sequence()
        self.plan = SplitPlan([[seq[i] for i in g] for g in groups], names, os.path.normpath(folder))
        self.accept()

    def settings(self) -> dict:
        return {"mode": self.current_mode(), "pattern": self.pattern.text(), "every": self.every.value(),
                "parts": self.parts.value(), "ranges": self.ranges.text(),
                "folder": self.folder.text(),  # i18n: ignore (klucz ustawień)
                "folder_auto": self._folder_auto, "source": self.source.currentData()}


def _pattern_fields() -> dict[str, str]:
    """Nazwy pól wzorca do podpowiedzi w bieżącym języku: polskie tylko w polskiej wersji
    (oba zestawy działają zawsze – zob. pdfcore.split_names)."""
    name, nr, first, last = pdfcore.pattern_field_tokens()
    return {"name": name, "nr": nr, "from": first, "to": last}


def _set_suffix(w: QSpinBox, suffix: str) -> None:
    if w.suffix() != suffix:
        w.setSuffix(suffix)


def _esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _span(color: str, text: str) -> str:
    """Zwykły tekst (np. przetłumaczony komunikat, ścieżka) w kolorze – escapowany do HTML."""
    return f"<span style='color:{color}'>{_esc(text)}</span>"
