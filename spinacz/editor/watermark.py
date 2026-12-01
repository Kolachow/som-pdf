"""Okno znaku wodnego: tekst albo obraz na wybranych stronach, z podglądem na prawdziwej stronie."""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (QApplication, QButtonGroup, QComboBox, QDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton,
                               QRadioButton, QSlider, QToolButton, QVBoxLayout, QWidget)

from .. import APP_NAME, icons, pdfcore
from ..i18n import N_, tr
from ..pdfcore import PageItem
from ..preview import PreviewEntry, PreviewPanel
from ..theme import Theme
from ..widgets import apply_titlebar, set_prop
from . import typeset
from .canvas import EditView
from .objects import IMAGE, TEXT, WATERMARK, Obj, normalized
from .props import ColorButton, FontBox, decimal, label, number, segments

TEXTS = (N_("KOPIA"), N_("WZÓR"), N_("POUFNE"), N_("PROJEKT"), N_("DO AKCEPTACJI"))
ANGLES = ("-45", "-30", "0", "30", "45", "90", "-90")
MARGIN = 0.04                                               # odstęp od brzegu (część krótszego boku)


@dataclass(frozen=True)
class Settings:
    kind: str = TEXT
    text: str = ""
    font: str = ""
    bold: bool = True
    color: str = "#C0281C"
    image: str = ""
    size: int = 70                                          # procent miejsca na stronie
    opacity: int = 25
    angle: float = -45.0                                    # tak, jak strona stoi na ekranie
    place: int = 4                                          # pole siatki 3 × 3
    under: bool = False


def build(s: Settings, page_w: float, page_h: float, rotation: int, images) -> "Obj | None":
    """Znak wodny dla strony o tych wymiarach (układ strony, przed obrotem w dokumencie)."""
    if s.kind == TEXT:
        if not s.text.strip():
            return None
        o = typeset.measured(Obj(TEXT, 0, 0, 1, 1, text=s.text.strip(), font=s.font, bold=s.bold, color=s.color, size=100.0,
                                 align="center"))
        w, h = o.w, o.h
    else:
        if s.image not in images.resources:
            return None
        o = Obj(IMAGE, 0, 0, 1, 1, image=s.image)
        w, h = images.size(s.image)
    turned = rotation in (90, 270)
    pw, ph = (page_h, page_w) if turned else (page_w, page_h)   # tak, jak strona stoi na ekranie
    margin = MARGIN * min(pw, ph)
    aw, ah = max(pw - 2 * margin, 1.0), max(ph - 2 * margin, 1.0)
    a = math.radians(s.angle)
    c, n = abs(math.cos(a)), abs(math.sin(a))
    k = min(aw / (w * c + h * n), ah / (w * n + h * c)) * s.size / 100
    if s.kind == TEXT:
        o = typeset.measured(replace(o, size=max(1.0, round(100 * k, 1))))
    else:
        o = replace(o, w=w * k, h=h * k)
    bw, bh = o.w * c + o.h * n, o.w * n + o.h * c
    col, row = s.place % 3, s.place // 3
    x = (margin + bw / 2, pw / 2, pw - margin - bw / 2)[col]
    y = (margin + bh / 2, ph / 2, ph - margin - bh / 2)[row]
    # punkt na ekranie → punkt strony
    x, y = {90: (y, page_h - x), 180: (page_w - x, page_h - y), 270: (page_w - y, x)}.get(rotation, (x, y))
    return replace(o, x=x - o.w / 2, y=y - o.h / 2, angle=normalized(s.angle - rotation), opacity=s.opacity / 100,
                   under=s.under, role=WATERMARK)


def settings_of(o: Obj, page_w: float, page_h: float, rotation: int, images) -> Settings:
    """Ustawienia odpowiadające wstawionemu już znakowi (wielkość i położenie – najbliższe)."""
    s = Settings(o.kind, o.text, o.font, o.bold, o.color, o.image, 100, max(5, round(o.opacity * 100)),
                 normalized(o.angle + rotation), 4, o.under)
    full = build(s, page_w, page_h, rotation, images)
    if full is None:
        return s
    s = replace(s, size=min(100, max(10, round(100 * o.h / full.h))))

    def off(place: int) -> float:
        t = build(replace(s, place=place), page_w, page_h, rotation, images)
        return math.hypot(t.center[0] - o.center[0], t.center[1] - o.center[1])
    return replace(s, place=min(range(9), key=off))


def numbers_text(rows: "list[int]") -> str:
    """Numery stron (od 1) z zakresami: „1-3, 7”."""
    out: "list[list[int]]" = []
    for r in sorted(rows):
        if out and out[-1][1] == r - 1:
            out[-1][1] = r
        else:
            out.append([r, r])
    return ", ".join(str(a + 1) if a == b else f"{a + 1}-{b + 1}" for a, b in out)


class WatermarkDialog(QDialog):
    """Wynik: settings (None = usuń znak) i pages – numery stron (od zera)."""

    def __init__(self, session, ws, render, theme: Theme, items: "tuple[PageItem, ...]", row: int, load_image, locked,
                 parent=None) -> None:
        super().__init__(parent)
        self.session, self.ws, self.theme, self.items, self.row = session, ws, theme, items, row
        self.load_image, self.locked = load_image, locked
        self.remove = False
        self.pages: "list[int]" = []
        self._image_name = ""
        self._filling = False
        self.setWindowTitle(tr("Znak wodny"))
        self.setWindowFlag(Qt.WindowContextHelpButtonHint, False)
        self.setModal(True)
        self.view = EditView(render, ws, theme, session.images, self)
        self.view.setLayoutDirection(Qt.LeftToRight)
        self.view.locked = True
        self.panel = PreviewPanel(render, ws, theme, parent=self, view=self.view)
        self.panel.navigateRequested.connect(self._navigate)
        self._settle = QTimer(self)
        self._settle.setSingleShot(True)
        self._settle.setInterval(200)
        self._settle.timeout.connect(self._show)
        self._build()
        old = self._old(items[row])
        if old is not None:
            src = ws.source(items[row].sid)
            self.fill(settings_of(old, *src.page_sizes[self.session.page(items[row]).base], items[row].rotation, session.images))
        else:
            self.fill(Settings(text=tr(TEXTS[0]), font=typeset.default_family()))
        self.btn_remove.setVisible(any(self._old(it) is not None for it in items))
        self._show()

    def _old(self, item: PageItem) -> "Obj | None":
        return next((o for o in self.session.objs(item) if o.role == WATERMARK), None)

    # ------------------------------------------------------------- budowa
    def _build(self) -> None:
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(14)
        body = QHBoxLayout()
        body.setSpacing(16)
        body.addWidget(self.panel, 1)
        side = QFrame()
        side.setObjectName("Panel")
        side.setFixedWidth(312)
        v = QVBoxLayout(side)
        v.setContentsMargins(16, 14, 16, 14)
        v.setSpacing(5)
        self.kinds, row = segments(((TEXT, tr("Tekst")), (IMAGE, tr("Obraz"))))
        self.kinds.idClicked.connect(lambda _i: self._kind_changed())
        v.addLayout(row)
        v.addSpacing(8)

        self.text_box = QWidget()
        t = QVBoxLayout(self.text_box)
        t.setContentsMargins(0, 0, 0, 0)
        t.setSpacing(5)
        self.text = QComboBox()
        self.text.setEditable(True)
        self.text.setInsertPolicy(QComboBox.NoInsert)
        self.text.addItems([tr(x) for x in TEXTS])
        self.text.lineEdit().setMaxLength(200)
        self.text.editTextChanged.connect(self._changed)
        t.addWidget(label(tr("Tekst"), self.text))
        t.addWidget(self.text)
        t.addSpacing(6)
        self.font_ = FontBox()
        self.font_.currentFontChanged.connect(self._changed)
        t.addWidget(label(tr("Czcionka"), self.font_))
        f = QHBoxLayout()
        f.setSpacing(6)
        f.addWidget(self.font_, 1)
        self.bold = QToolButton()
        self.bold.setCheckable(True)
        self.bold.setIcon(icons.icon("bold", self.theme))
        self.bold.setIconSize(QSize(18, 18))
        self.bold.setToolTip(tr("Pogrubienie"))
        self.bold.setAccessibleName(tr("Pogrubienie"))
        self.bold.toggled.connect(self._changed)
        f.addWidget(self.bold)
        t.addLayout(f)
        t.addSpacing(6)
        self.color = ColorButton(self.theme)
        self.color.picked.connect(self._changed)
        t.addWidget(label(tr("Kolor"), self.color))
        t.addWidget(self.color)
        v.addWidget(self.text_box)

        self.image_box = QWidget()
        g = QVBoxLayout(self.image_box)
        g.setContentsMargins(0, 0, 0, 0)
        g.setSpacing(6)
        self.btn_image = QPushButton(tr("Wybierz obraz…"))
        self.btn_image.setAutoDefault(False)
        self.btn_image.clicked.connect(self._choose)
        g.addWidget(self.btn_image)
        self.image_label = QLabel()
        self.image_label.setObjectName("Muted")
        self.image_label.setWordWrap(True)
        g.addWidget(self.image_label)
        v.addWidget(self.image_box)
        v.addSpacing(6)

        self.size, self.size_label = self._slider(v, tr("Wielkość"), 10)
        self.opacity, self.opacity_label = self._slider(v, tr("Krycie"), 5)
        v.addSpacing(6)
        two = QHBoxLayout()
        two.setSpacing(16)
        left = QVBoxLayout()
        left.setSpacing(5)
        self.angle = QComboBox()
        self.angle.setEditable(True)
        self.angle.setInsertPolicy(QComboBox.NoInsert)
        self.angle.addItems(ANGLES)
        self.angle.activated.connect(self._changed)
        self.angle.lineEdit().editingFinished.connect(self._changed)
        left.addWidget(label(tr("Kąt (°)"), self.angle))
        left.addWidget(self.angle)
        left.addSpacing(4)
        self.over = QRadioButton(tr("Nad treścią"))
        self.under = QRadioButton(tr("Pod treścią"))
        self.layer = QButtonGroup(self)
        for i, b in enumerate((self.over, self.under)):
            self.layer.addButton(b, i)
            left.addWidget(b)
        self.layer.idClicked.connect(self._changed)
        left.addStretch(1)
        two.addLayout(left, 1)
        right = QVBoxLayout()
        right.setSpacing(5)
        right.addWidget(label(tr("Położenie")))
        grid = QGridLayout()
        grid.setSpacing(3)
        self.places = QButtonGroup(self)
        for i in range(9):
            b = QToolButton()
            b.setObjectName("PlaceButton")
            b.setCheckable(True)
            b.setFixedSize(30, 30)
            b.setAccessibleName(f"{tr('Położenie')} {i + 1}")
            self.places.addButton(b, i)
            grid.addWidget(b, i // 3, i % 3)
        self.places.idClicked.connect(self._changed)
        right.addLayout(grid)
        right.addStretch(1)
        two.addLayout(right)
        v.addLayout(two)
        v.addSpacing(8)

        v.addWidget(label(tr("Strony")))
        self.scope = QButtonGroup(self)
        self.all = QRadioButton(tr("Wszystkie ({n})", n=len(self.items)))
        self.current = QRadioButton(tr("Tylko ta strona"))
        self.range = QRadioButton(tr("Numery:"))
        for i, b in enumerate((self.all, self.current, self.range)):
            self.scope.addButton(b, i)
        self.all.setChecked(True)
        v.addWidget(self.all)
        v.addWidget(self.current)
        r = QHBoxLayout()
        r.addWidget(self.range)
        self.range_edit = QLineEdit()
        self.range_edit.setPlaceholderText(tr("np. 1-3, 7"))
        self.range_edit.textEdited.connect(lambda _t: self.range.setChecked(True))
        self.range_edit.textChanged.connect(self._check)
        self.scope.idClicked.connect(self._check)
        r.addWidget(self.range_edit, 1)
        v.addLayout(r)
        self.error = QLabel()
        self.error.setObjectName("ErrorText")
        self.error.setWordWrap(True)
        self.error.hide()
        v.addWidget(self.error)
        v.addStretch(1)
        body.addWidget(side)
        lay.addLayout(body, 1)
        row = QHBoxLayout()
        self.btn_remove = QPushButton(tr("Usuń znak wodny"))
        self.btn_remove.setAutoDefault(False)
        self.btn_remove.clicked.connect(lambda: self._finish(True))
        row.addWidget(self.btn_remove)
        row.addStretch(1)
        cancel = QPushButton(tr("Anuluj"))
        cancel.setAutoDefault(False)
        cancel.clicked.connect(self.reject)
        self.btn_ok = QPushButton(tr("Wstaw"))
        set_prop(self.btn_ok, "primary", True)
        self.btn_ok.setDefault(True)
        self.btn_ok.clicked.connect(lambda: self._finish(False))
        row.addWidget(cancel)
        row.addWidget(self.btn_ok)
        lay.addLayout(row)
        self.resize(1080, 760)

    def _slider(self, layout, text: str, low: int) -> "tuple[QSlider, QLabel]":
        s = QSlider(Qt.Horizontal)
        s.setRange(low, 100)
        s.setPageStep(10)
        lab = QLabel()
        lab.setObjectName("Muted")
        lab.setMinimumWidth(lab.fontMetrics().horizontalAdvance("100%") + 4)
        lab.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        s.valueChanged.connect(lambda v: lab.setText(f"{v}%"))
        s.valueChanged.connect(self._changed)
        layout.addWidget(label(text, s))
        row = QHBoxLayout()
        row.addWidget(s, 1)
        row.addWidget(lab)
        layout.addLayout(row)
        return s, lab

    # ------------------------------------------------------------- stan
    def fill(self, s: Settings) -> None:
        self._filling = True
        self.kinds.button(0 if s.kind == TEXT else 1).setChecked(True)
        self.text.setEditText(s.text or tr(TEXTS[0]))
        self.font_.setCurrentFont(QFont(s.font or typeset.default_family()))
        self.bold.setChecked(s.bold)
        self.color.set_color(s.color)
        self._image_name = s.image
        self.size.setValue(s.size)
        self.opacity.setValue(s.opacity)
        for lab, sl in ((self.size_label, self.size), (self.opacity_label, self.opacity)):
            lab.setText(f"{sl.value()}%")
        self.angle.setEditText(decimal(s.angle))
        self.places.button(s.place).setChecked(True)
        (self.under if s.under else self.over).setChecked(True)
        self._filling = False
        self._kind_changed(False)

    def settings(self) -> Settings:
        angle = number(self.angle.currentText())
        return Settings(IMAGE if self.kinds.checkedId() == 1 else TEXT, self.text.currentText(), self.font_.currentFont().family(),
                        self.bold.isChecked(), self.color.color, self._image_name, self.size.value(), self.opacity.value(),
                        normalized(angle) if angle is not None else 0.0, self.places.checkedId(), self.under.isChecked())

    def _kind_changed(self, refresh: bool = True) -> None:
        image = self.kinds.checkedId() == 1
        self.text_box.setVisible(not image)
        self.image_box.setVisible(image)
        self.image_label.setVisible(not self._image_name)
        self.image_label.setText(tr("Może to być plik graficzny albo pierwsza strona pliku PDF."))
        if refresh:
            self._changed()

    def _choose(self) -> None:
        got = self.load_image(self)
        if got is not None:
            self._image_name = got[0]
            self._kind_changed()

    def _changed(self, *_a) -> None:
        if not self._filling:
            bold, _ = typeset.faces(self.font_.currentFont().family())
            self.bold.setEnabled(bold)
            self._settle.start()
            self._check()

    def _wanted(self) -> "list[int] | None":
        if self.scope.checkedId() == 0:
            return list(range(len(self.items)))
        if self.scope.checkedId() == 1:
            return [self.row]
        try:
            return pdfcore.parse_pages(self.range_edit.text(), len(self.items)) or None
        except pdfcore.RangeError as exc:
            self.error.setText(str(exc))
            self.error.setVisible(bool(self.range_edit.text().strip()))
            return None

    def _check(self, *_a) -> None:
        self.error.hide()
        pages = self._wanted()
        s = self.settings()
        ready = bool(s.text.strip() if s.kind == TEXT else s.image) and number(self.angle.currentText()) is not None
        if ready and s.kind == TEXT and not typeset.embeddable(s.font):
            ready = False
            self.error.setText(tr("Twórca czcionki „{name}” nie pozwala dołączać jej do plików PDF. Wybierz inną.", name=s.font))
            self.error.show()
        self.btn_ok.setEnabled(pages is not None and ready)
        self.btn_remove.setEnabled(pages is not None)

    # ------------------------------------------------------------- podgląd
    def marked(self, item: PageItem, s: Settings) -> "tuple[Obj, ...]":
        """Obiekty strony z nowym znakiem zamiast poprzedniego."""
        src = self.ws.source(item.sid)
        objs = tuple(o for o in self.session.objs(item) if o.role != WATERMARK)
        o = build(s, *src.page_sizes[self.session.page(item).base], item.rotation, self.session.images)
        return objs if o is None else (*objs, o) if not o.under else (o, *objs)

    def _show(self) -> None:
        it = self.items[self.row]
        src = self.ws.source(it.sid)
        objs = self.marked(it, self.settings())
        self.view.load(objs)
        entry = PreviewEntry(it.sid, self.session.shown(it, objs), it.rotation,
                             tr("Strona {n} z {count}", n=self.row + 1, count=len(self.items)),
                             tr("{name}, s. {page}", name=src.name, page=src.origin(it.page) + 1))
        self.panel.show_entry(entry, self.row, len(self.items))

    def _navigate(self, delta: int) -> None:
        self.row = min(max(self.row + delta, 0), len(self.items) - 1)
        self._show()
        self._check()

    def done(self, result: int) -> None:
        self._settle.stop()
        super().done(result)

    def _finish(self, remove: bool) -> None:
        pages = self._wanted()
        if pages:
            self.remove = remove
            QApplication.setOverrideCursor(Qt.WaitCursor)
            try:
                self.pages = [p for p in pages if not self.locked(self.items[p])]
            finally:
                QApplication.restoreOverrideCursor()
            skipped = [p for p in pages if p not in set(self.pages)]
            if skipped:
                QMessageBox.information(self, APP_NAME, tr("Pominięte strony, których nie można zmieniać: {pages}",
                                                           pages=numbers_text(skipped)))
            self.accept()

    def showEvent(self, e) -> None:
        super().showEvent(e)
        apply_titlebar(self, self.theme)
