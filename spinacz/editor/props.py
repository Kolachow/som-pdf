"""Panel właściwości zaznaczonych obiektów (albo narzędzia, którym zaraz powstanie nowy)."""
from __future__ import annotations

import math
from typing import NamedTuple

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QColorDialog, QComboBox, QFontComboBox, QFrame, QGridLayout, QHBoxLayout, QLabel,
                               QMenu, QPushButton, QScrollArea, QSizePolicy, QToolButton, QVBoxLayout, QWidget,
                               QWidgetAction)

from .. import icons, pdfcore
from ..i18n import N_, language, tr
from ..theme import Theme
from ..widgets import Slider
from . import typeset
from ..edit import dom as D
from .objects import (ARROW, ELLIPSE, IMAGE, INK, LINE, LINES, PART, RECT, SIGNATURE, TEXT, UNKNOWN, WATERMARK, Obj, part_scale)

KIND_NAMES = {TEXT: N_("Tekst"), IMAGE: N_("Obraz"), RECT: N_("Prostokąt"), ELLIPSE: N_("Elipsa"), LINE: N_("Linia"),
              ARROW: N_("Strzałka"), INK: N_("Rysunek odręczny")}
PART_NAMES = {D.TEXT: N_("Tekst"), D.IMAGE: N_("Obraz"), D.PATH: N_("Kształt"), D.SHADING: N_("Gradient"), D.GROUP: N_("Grupa")}
ROLE_NAMES = {WATERMARK: N_("Znak wodny"), SIGNATURE: N_("Podpis")}
SIZES = ("6", "7", "8", "9", "10", "11", "12", "14", "16", "18", "20", "24", "28", "36", "48", "60", "72", "96", "144")
WIDTHS = ("0.5", "0.75", "1", "1.5", "2", "3", "4", "6", "8", "12")
ANGLES = ("-90", "-45", "-15", "0", "15", "45", "90", "180")
SPACINGS = ("1", "1.15", "1.25", "1.5", "2", "3")
PALETTE = ("#000000", "#4D4D4D", "#999999", "#FFFFFF", "#C0281C", "#E07B1A", "#F2C21A", "#FFF2A8",
           "#2E8B44", "#1B7F8C", "#1F4E9E", "#203080", "#7A3FA0", "#C2417F", "#8A5A2B", "#CFE3F7")
DASH_NAMES = (("", N_("Ciągła")), ("dash", N_("Kreskowana")), ("dot", N_("Kropkowana")))


def number(text: str) -> "float | None":
    try:
        v = float(text.replace(",", ".").replace("\u2212", "-").strip())
    except ValueError:
        return None
    return v if math.isfinite(v) else None


def decimal(v: float) -> str:
    """Liczba tak, jak zapisuje się ją w języku programu."""
    s = f"{v:.2f}".rstrip("0").rstrip(".")
    s = "0" if s in ("-0", "") else s
    return s if language() in pdfcore._DECIMAL_POINT_LANGS else s.replace(".", ",")


def swatch(color: str, theme: Theme, size: int = 18, dpr: float = 2.0) -> QIcon:
    pm = QPixmap(round(size * dpr), round(size * dpr))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(QPen(QColor(theme.border_strong), 1))
    p.setBrush(QColor(color) if color not in ("", UNKNOWN) else QColor(theme.surface))
    p.drawRoundedRect(1, 1, size - 2, size - 2, 4, 4)
    if not color:
        p.setPen(QPen(QColor(theme.danger), 1.6))
        p.drawLine(4, size - 4, size - 4, 4)
    p.end()
    return QIcon(pm)


def label(text: str, buddy: "QWidget | None" = None) -> QLabel:
    """Podpis nad polem."""
    lab = QLabel(text)
    lab.setObjectName("SectionLabel")
    if buddy is not None:
        lab.setBuddy(buddy)
        buddy.setAccessibleName(text)
    return lab


def segments(choices) -> "tuple[QButtonGroup, QHBoxLayout]":
    """Przełącznik: przyciski obok siebie, wciśnięty jeden."""
    group = QButtonGroup()
    row = QHBoxLayout()
    row.setSpacing(6)
    for i, (_code, text) in enumerate(choices):
        b = QPushButton(text)
        b.setCheckable(True)
        b.setAutoDefault(False)
        b.setObjectName("Segment")
        b.setCursor(Qt.PointingHandCursor)
        group.addButton(b, i)
        row.addWidget(b, 1)
    group.button(0).setChecked(True)
    return group, row


class ValueBox(QComboBox):
    closed = Signal()                                       # zamknięta lista
    _open = False

    def wheelEvent(self, e) -> None:
        super().wheelEvent(e) if self.hasFocus() else e.ignore()

    def showPopup(self) -> None:
        self._open = True
        super().showPopup()

    def hidePopup(self) -> None:
        super().hidePopup()
        if self._open:                                      # Qt woła to też bez otwartej listy
            self._open = False
            self.closed.emit()


class FontBox(QFontComboBox):
    closed = Signal()
    _open = False

    def __init__(self) -> None:
        super().__init__()
        self.setFontFilters(QFontComboBox.ScalableFonts)
        self.setMinimumContentsLength(12)
        self.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.setFocusPolicy(Qt.StrongFocus)

    def wheelEvent(self, e) -> None:
        super().wheelEvent(e) if self.hasFocus() else e.ignore()

    def showPopup(self) -> None:
        self._open = True
        super().showPopup()

    def hidePopup(self) -> None:
        super().hidePopup()
        if self._open:                                      # Qt woła to też bez otwartej listy
            self._open = False
            self.closed.emit()


class ColorButton(QToolButton):
    """Kolor: gotowe próbki, dowolny kolor, ewentualnie „brak”."""
    picked = Signal(str)

    def __init__(self, theme: Theme, none: bool = False, parent=None) -> None:
        super().__init__(parent)
        self.theme, self.none = theme, none
        self.color = "#000000"
        self.setPopupMode(QToolButton.InstantPopup)
        self.setIconSize(QSize(20, 20))
        self.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.setCursor(Qt.PointingHandCursor)
        self.setObjectName("ColorButton")
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setFocusPolicy(Qt.TabFocus)                    # kliknięcie nie kończy pisania w polu tekstowym
        menu = QMenu(self)
        grid = QWidget()
        g = QGridLayout(grid)
        g.setContentsMargins(6, 4, 6, 4)
        g.setSpacing(2)
        for i, c in enumerate(PALETTE):
            b = QToolButton()
            b.setIcon(swatch(c, theme, 20))
            b.setIconSize(QSize(20, 20))
            b.setAutoRaise(True)
            b.setAccessibleName(c)
            b.setToolTip(c)
            b.clicked.connect(lambda _=False, c=c: (menu.close(), self._pick(c)))
            g.addWidget(b, i // 8, i % 8)
        act = QWidgetAction(menu)
        act.setDefaultWidget(grid)
        menu.addAction(act)
        menu.addSeparator()
        self._none = menu.addAction(tr("Brak", ctx="kolor"))
        self._none.triggered.connect(lambda: self._pick(""))
        self._none.setVisible(none)
        menu.addAction(tr("Inny kolor…")).triggered.connect(self._other)
        self.setMenu(menu)
        self.set_color(self.color)

    def set_color(self, color: str) -> None:
        self.color = color
        self.setIcon(swatch(color, self.theme, 20))
        self.setText("…" if color == UNKNOWN else color.upper() if color else tr("Brak", ctx="kolor"))

    def set_none(self, on: bool) -> None:
        """Czy można wybrać brak koloru."""
        self._none.setVisible(on)

    def _pick(self, color: str) -> None:
        self.set_color(color)
        self.picked.emit(color)

    def _other(self) -> None:
        c = QColorDialog.getColor(QColor(self.color if self.color not in ("", UNKNOWN) else "#000000"), self.window(), tr("Kolor"))
        if c.isValid():
            self._pick(c.name())


class LineInfo(NamedTuple):
    """Wiersz tekstu strony (albo kilka naraz)."""
    font: str
    size: float                                             # 0 – nie ma jednego rozmiaru
    typable: bool                                           # czy da się poprawić wpis
    foreign: "tuple[tuple[str, str], ...]" = ()             # (czcionka zastępcza, znaki)
    lost: str = ""
    wrap: "tuple[bool, bool] | None" = None                 # czy poprawia się cały akapit i czy można to zmienić; None – nie ma wyboru


class Props(QFrame):
    changed = Signal(object, str)                           # {pole: wartość}, klucz łączenia zmian
    command = Signal(str)                                   # front back duplicate delete edit replace crop nodes open restore
    unlock = Signal()                                       # podać hasło właściciela
    chosen = Signal()                                       # skończony wybór wartości – można pisać dalej
    wrapped = Signal(bool)                                  # poprawiać cały akapit czy sam wiersz

    def __init__(self, theme: Theme, parent=None) -> None:
        super().__init__(parent)
        self.theme = theme
        self._filling = False
        self._shown: "dict[str, str]" = {}
        self.setObjectName("Panel")
        self.setFixedWidth(276)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(2, 4, 2, 4)
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        area.setFocusPolicy(Qt.NoFocus)
        outer.addWidget(area)
        body = QWidget()
        area.setWidget(body)
        self.lay = QVBoxLayout(body)
        self.lay.setContentsMargins(14, 12, 14, 12)
        self.lay.setSpacing(12)
        self.title = QLabel()
        self.title.setObjectName("PanelTitle")
        self.title.setWordWrap(True)
        self.lay.addWidget(self.title)
        self.hint = QLabel()
        self.hint.setObjectName("Muted")
        self.hint.setWordWrap(True)
        self.lay.addWidget(self.hint)
        self.btn_unlock = QPushButton(tr("Podaj hasło właściciela…"))
        self.btn_unlock.setAutoDefault(False)
        self.btn_unlock.clicked.connect(self.unlock)
        self.btn_unlock.hide()
        self.lay.addWidget(self.btn_unlock)
        self._build_part()
        self._build_line()
        self._build_text()
        self._build_figure()
        self._build_common()
        self.extra: "QWidget | None" = None                 # panel odnośnika, komentarza, pola
        self.lay.addStretch(1)

    def add(self, box: QWidget) -> None:
        self.extra = box
        self.lay.insertWidget(self.lay.count() - 1, box)
        box.hide()

    # ------------------------------------------------------------- budowa
    def _group(self) -> "tuple[QWidget, QVBoxLayout]":
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(6)
        self.lay.addWidget(w)
        return w, v

    def _row(self, layout, *pairs) -> "list[QLabel]":
        """Pola obok siebie, każde z podpisem nad sobą."""
        row = QHBoxLayout()
        row.setSpacing(10)
        labels = []
        for text, widget, stretch in pairs:
            col = QVBoxLayout()
            col.setSpacing(3)
            labels.append(label(text, widget))
            col.addWidget(labels[-1])
            col.addWidget(widget)
            row.addLayout(col, stretch)
        layout.addLayout(row)
        return labels

    def _tool(self, icon: str, tip: str, checkable: bool = False) -> QToolButton:
        b = QToolButton()
        b.setIcon(icons.icon(icon, self.theme))
        b.setIconSize(QSize(18, 18))
        b.setCheckable(checkable)
        b.setAutoRaise(True)
        b.setToolTip(tip)
        b.setAccessibleName(tip)
        b.setCursor(Qt.PointingHandCursor)
        b.setFocusPolicy(Qt.TabFocus)
        return b

    def _values(self, values, field: str, low: float, high: float) -> QComboBox:
        c = ValueBox()
        c.setEditable(True)
        c.setInsertPolicy(QComboBox.NoInsert)
        c.setMinimumContentsLength(4)
        c.setFocusPolicy(Qt.StrongFocus)
        c.addItems([decimal(float(v)) for v in values])

        def done(*_a) -> None:
            v = number(c.currentText())
            if v is None:
                c.setEditText(self._shown.get(field, ""))
            elif not self._filling:
                c.lineEdit().setModified(False)
                self._emit(field, min(high, max(low, v)))

        def typed() -> None:
            if c.lineEdit().isModified():                   # samo wejście do pola niczego nie zmienia
                done()
        c.activated.connect(done)
        c.closed.connect(self.chosen)
        c.lineEdit().returnPressed.connect(self.chosen)
        c.lineEdit().editingFinished.connect(typed)
        return c

    def _show(self, c: QComboBox, field: str, v: float) -> None:
        self._shown[field] = decimal(v)
        c.setCurrentIndex(c.findText(self._shown[field]))   # inaczej Qt po wyjściu z pola uznałoby wpis za wybrany z listy
        c.setEditText(self._shown[field])

    def _emit(self, field: str, value, merge: str = "") -> None:
        if not self._filling:
            self.changed.emit({field: value}, merge)

    def _build_part(self) -> None:
        """Obiekt oryginalnej treści: co można z nim zrobić."""
        self.part_box, v = self._group()

        def button(icon: str, text: str, name: str, checkable: bool = False) -> QPushButton:
            b = QPushButton("  " + text)                    # odstęp od ikony
            b.setAccessibleName(text)
            b.setIcon(icons.icon(icon, self.theme))
            b.setAutoDefault(False)
            b.setCheckable(checkable)
            b.setCursor(Qt.PointingHandCursor)
            b.setObjectName("PartButton")
            b.clicked.connect(lambda _=False: self.command.emit(name))
            v.addWidget(b)
            return b
        self.btn_edit = button("type", tr("Zmień tekst"), "edit")
        self.btn_replace = button("image", tr("Zamień obraz…"), "replace")
        self.btn_crop = button("crop", tr("Przytnij"), "crop", True)
        self.btn_nodes = button("spline", tr("Edytuj węzły"), "nodes", True)
        self.btn_open = button("group", tr("Otwórz grupę"), "open")
        self.btn_restore = button("rotate-ccw", tr("Przywróć oryginał"), "restore")

    def _build_line(self) -> None:
        """Wiersz tekstu strony."""
        self.line_box, v = self._group()
        self.line_wrap = QCheckBox(tr("Zmieniaj cały akapit"))
        self.line_wrap.setToolTip(tr("Tekst zawija się i przechodzi do następnych wierszy akapitu"))
        self.line_wrap.setCursor(Qt.PointingHandCursor)
        self.line_wrap.clicked.connect(lambda on: self.wrapped.emit(on))
        v.addWidget(self.line_wrap)
        v.addWidget(label(tr("Czcionka")))
        self.line_font = QLabel()
        self.line_font.setWordWrap(True)
        self.line_font.setTextFormat(Qt.PlainText)
        v.addWidget(self.line_font)
        self.line_note = QLabel()
        self.line_note.setObjectName("Muted")
        self.line_note.setWordWrap(True)
        self.line_note.setTextFormat(Qt.PlainText)
        v.addWidget(self.line_note)
        self.line_size = self._values(SIZES, "line_size", 1, 1000)
        self.line_size_label = label(tr("Rozmiar (pt)"), self.line_size)
        v.addWidget(self.line_size_label)
        v.addWidget(self.line_size)
        self.line_fill = ColorButton(self.theme)
        self.line_fill.picked.connect(lambda c: self._emit("fill", c))
        v.addWidget(label(tr("Kolor"), self.line_fill))
        v.addWidget(self.line_fill)

    def _build_text(self) -> None:
        self.text_box, v = self._group()
        self.font_ = FontBox()
        self.font_.currentFontChanged.connect(lambda f: self._emit("font", f.family()))
        self.font_.closed.connect(self.chosen)
        self.font_.lineEdit().returnPressed.connect(self.chosen)
        v.addWidget(label(tr("Czcionka"), self.font_))
        v.addWidget(self.font_)
        self.size = self._values(SIZES, "size", 2, 1000)
        self.spacing = self._values(SPACINGS, "spacing", 0.5, 5)
        self._row(v, (tr("Rozmiar (pt)"), self.size, 1), (tr("Odstęp wierszy"), self.spacing, 1))
        row = QHBoxLayout()
        row.setSpacing(2)
        self.bold = self._tool("bold", tr("Pogrubienie"), True)
        self.italic = self._tool("italic", tr("Kursywa"), True)
        self.underline = self._tool("underline", tr("Podkreślenie"), True)
        for b, f in ((self.bold, "bold"), (self.italic, "italic"), (self.underline, "underline")):
            b.clicked.connect(lambda on, f=f: self._emit(f, bool(on)))
            row.addWidget(b)
        row.addStretch(1)
        self.align = QButtonGroup(self)
        for i, (name, tip) in enumerate((("align-left", tr("Do lewej")), ("align-center", tr("Do środka")),
                                         ("align-right", tr("Do prawej")), ("align-justify", tr("Wyjustuj")))):
            b = self._tool(name, tip, True)
            self.align.addButton(b, i)
            row.addWidget(b)
        self.align.idClicked.connect(lambda i: self._emit("align", ("left", "center", "right", "justify")[i]))
        v.addLayout(row)
        self.color = ColorButton(self.theme)
        self.color.picked.connect(lambda c: self._emit("color", c))
        v.addWidget(label(tr("Kolor"), self.color))
        v.addWidget(self.color)

    def _build_figure(self) -> None:
        self.figure_box, v = self._group()
        self.stroke = ColorButton(self.theme, none=True)
        self.stroke.picked.connect(lambda c: self._emit("stroke", c))
        self.line_color = ColorButton(self.theme)
        self.line_color.picked.connect(lambda c: self._emit("stroke", c))
        self.width_ = self._values(WIDTHS, "width", 0.1, 200)
        self.width_.setMinimumWidth(84)
        self.dash = QComboBox()
        for code, name in DASH_NAMES:
            self.dash.addItem(tr(name), code)
        self.dash.activated.connect(lambda _i: self._emit("dash", self.dash.currentData()))
        self.stroke_label = label(tr("Kolor linii"), self.stroke)
        v.addWidget(self.stroke_label)
        v.addWidget(self.stroke)
        v.addWidget(self.line_color)
        self.width_label, self.dash_label = self._row(v, (tr("Grubość (pt)"), self.width_, 2), (tr("Rodzaj linii"), self.dash, 3))
        self.fill = ColorButton(self.theme, none=True)
        self.fill.picked.connect(lambda c: self._emit("fill", c))
        self.fill_label = label(tr("Wypełnienie"), self.fill)
        v.addWidget(self.fill_label)
        v.addWidget(self.fill)

    def _build_common(self) -> None:
        self.common_box, v = self._group()
        self.opacity = Slider()
        self.opacity.setRange(5, 100)
        self.opacity.setPageStep(10)
        self.opacity_label = QLabel()
        self.opacity_label.setObjectName("Muted")
        self.opacity_label.setMinimumWidth(self.opacity_label.fontMetrics().horizontalAdvance("100%") + 4)
        self.opacity_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.opacity.valueChanged.connect(self._opacity_changed)
        v.addWidget(label(tr("Krycie"), self.opacity))
        row = QHBoxLayout()
        row.addWidget(self.opacity, 1)
        row.addWidget(self.opacity_label)
        v.addLayout(row)
        self.angle = self._values(ANGLES, "angle", -180, 180)
        self.angle_label = label(tr("Obrót (°)"), self.angle)
        v.addWidget(self.angle_label)
        v.addWidget(self.angle)
        self.commands = QWidget()
        row = QHBoxLayout(self.commands)
        row.setContentsMargins(0, 6, 0, 0)
        row.setSpacing(2)
        for icon, tip, name in (("bring-to-front", tr("Przenieś na wierzch"), "front"),
                                ("send-to-back", tr("Przenieś na spód"), "back"),
                                ("copy", tr("Duplikuj (Ctrl+D)"), "duplicate"), ("trash-2", tr("Usuń (Del)"), "delete")):
            b = self._tool(icon, tip)
            b.clicked.connect(lambda _=False, n=name: self.command.emit(n))
            row.addWidget(b)
        row.addStretch(1)
        v.addWidget(self.commands)

    def _opacity_changed(self, v: int) -> None:
        self.opacity_label.setText(f"{v}%")
        self._emit("opacity", v / 100, "opacity")

    # ------------------------------------------------------------- stan
    def show_locked(self, text: str, password: bool) -> None:
        """Strony nie wolno albo nie da się zmieniać."""
        self.show_objects([], None)
        self.hint.setText(text)
        self.btn_unlock.setVisible(password)

    def show_note(self, title: str, hint: str) -> None:
        """Panel odnośnika, komentarza, pola; hint – podpowiedź pod nazwą."""
        self.show_objects([], None, note=True)
        self.title.setText(title)
        self.hint.setText(hint)
        self.hint.setVisible(bool(hint))

    def show_objects(self, objs: "list[Obj]", tool: "Obj | None", content: bool = False, mode: str = "",
                     shapes: bool = False, opens: bool = False, changed: bool = False, line: "LineInfo | None" = None,
                     note: bool = False) -> None:
        """Zaznaczone obiekty; bez nich – wzór bieżącego narzędzia; bez narzędzia – podpowiedź. content – wybiera się obiekty
        oryginalnej treści, mode – węzły albo przycinanie; shapes, opens, changed – co da się zrobić z zaznaczonym; line – same
        wiersze tekstu."""
        shown = objs or ([tool] if tool is not None else [])
        self._filling = True
        self.btn_unlock.hide()
        if self.extra is not None:
            self.extra.setVisible(note)
        try:
            if note:
                pass
            elif not shown:
                self.title.setText(tr("Właściwości"))
                self.hint.setText(tr("Kliknij tekst, obraz, kształt albo grupę na stronie – można je przesuwać, zmieniać i usuwać.\n\n"
                                     "Dwuklik – zmiana wpisu, węzły kształtu, przycinanie obrazu, wnętrze grupy.") if content else
                                  tr("Wybierz narzędzie na górze albo kliknij obiekt dopisany do strony.\n\n"
                                     "Dwuklik na tekście – zmiana wpisu."))
            elif len(objs) > 1:
                self.title.setText(tr("Zaznaczone obiekty: {n}", n=len(objs)))
            else:
                o = shown[0]
                self.title.setText(tr(PART_NAMES[o.part.kind]) if o.kind == PART else
                                   tr(ROLE_NAMES[o.role]) if o.role in ROLE_NAMES else tr(KIND_NAMES[o.kind]))
            self.hint.setVisible(not objs or bool(mode))
            if mode:
                self.hint.setText(tr("Przesuwaj węzły. Dwuklik na linii dodaje węzeł, Del usuwa zaznaczony, Esc kończy.") if mode == "nodes"
                                  else tr("Przesuń krawędzie ramki. Esc kończy. Odcięta część zostaje w pliku."))
            if shown and not objs:
                self.hint.setText({
                    TEXT: tr("Kliknij na stronie, gdzie ma być tekst, albo narysuj pole o stałej szerokości."),
                    INK: tr("Rysuj po stronie z wciśniętym przyciskiem myszy."),
                }.get(shown[0].kind, tr("Narysuj kształt na stronie (Shift – równe boki albo kąty co 15°).")))
            kinds = {o.kind for o in shown}
            texts = [o for o in shown if o.kind == TEXT]
            figures = [o for o in shown if o.kind not in (TEXT, IMAGE)]
            parts = [o for o in objs if o.kind == PART]
            self.text_box.setVisible(bool(texts) and kinds == {TEXT})
            self.figure_box.setVisible(bool(figures) and not kinds & {TEXT, IMAGE} and
                                       (not parts or kinds == {PART} and all(any(o.part.paints) and o.part.kind != D.TEXT for o in parts)))
            self._show_line(parts[0] if parts else None, line)
            self._show_part(parts[0] if parts and len(objs) == 1 else None, mode, shapes, opens)
            self.btn_edit.setEnabled(line is not None and line.typable)
            self.btn_restore.setVisible(changed)
            self.part_box.setVisible(bool(parts) and (changed or len(objs) == 1))
            self.common_box.setVisible(bool(shown))
            self.commands.setVisible(bool(objs))
            if texts:
                self._fill_text(texts[0])
            if figures:
                self._fill_figure(figures)
            if shown:
                self.opacity.setValue(round(shown[0].opacity * 100))
                self.opacity_label.setText(f"{self.opacity.value()}%")
                turn = bool(objs) and len(objs) == 1 and objs[0].kind not in LINES
                self.angle.setVisible(turn)
                self.angle_label.setVisible(turn)
                self._show(self.angle, "angle", shown[0].angle)
        finally:
            self._filling = False

    def _show_part(self, o: "Obj | None", mode: str, shapes: bool, opens: bool) -> None:
        kind = o.part.kind if o is not None else ""
        self.btn_edit.setVisible(kind == D.TEXT)
        self.btn_replace.setVisible(kind == D.IMAGE)
        self.btn_crop.setVisible(kind == D.IMAGE)
        self.btn_crop.setChecked(mode == "crop")
        self.btn_nodes.setVisible(kind == D.PATH)
        self.btn_nodes.setEnabled(shapes)
        self.btn_nodes.setChecked(mode == "nodes")
        self.btn_open.setVisible(kind == D.GROUP)
        self.btn_open.setEnabled(opens)

    def _show_line(self, o: "Obj | None", line: "LineInfo | None") -> None:
        self.line_box.setVisible(line is not None)
        if line is None:
            return
        self.line_wrap.setVisible(line.wrap is not None)
        if line.wrap is not None:
            self.line_wrap.setChecked(line.wrap[0])
            self.line_wrap.setEnabled(line.wrap[1])
        self.line_font.setText(line.font or "–")
        notes = [tr("Znaki, których nie ma w czcionkach tej strony: {chars}. Zapisuje je czcionka {font}.", chars=" ".join(chars), font=name)
                 for name, chars in line.foreign]
        if line.lost:
            notes.append(tr("Znaki, których nie da się zapisać: {chars}", chars=" ".join(line.lost)))
        self.line_note.setText("\n".join(notes))
        self.line_note.setVisible(bool(notes))
        for w in (self.line_size, self.line_size_label):
            w.setVisible(line.size > 0)
        self._show(self.line_size, "line_size", line.size)
        self.line_fill.set_color(o.fill)

    def _fill_text(self, o: Obj) -> None:
        family = o.font or typeset.default_family()
        if self.font_.currentFont().family() != family:
            self.font_.setCurrentFont(QFont(family))
        self._show(self.size, "size", o.size)
        self._show(self.spacing, "spacing", o.spacing)
        bold, italic = typeset.faces(family)
        self.bold.setEnabled(bold)
        self.italic.setEnabled(italic)
        self.bold.setChecked(o.bold and bold)
        self.italic.setChecked(o.italic and italic)
        self.underline.setChecked(o.underline)
        self.align.button(("left", "center", "right", "justify").index(o.align)).setChecked(True)
        self.color.set_color(o.color)

    def _fill_figure(self, objs: "list[Obj]") -> None:
        o = objs[0]
        part = o.kind == PART
        closed = part or all(x.kind in (RECT, ELLIPSE) for x in objs)
        lines = not part or all(x.part.paints[1] for x in objs if x.kind == PART)      # obraz jednokolorowy ma samo wypełnienie
        self.stroke.setVisible(closed and lines)
        self.line_color.setVisible(not closed)
        self.stroke_label.setVisible(lines)
        (self.stroke if closed else self.line_color).set_color(o.stroke)
        self.fill.setVisible(closed)
        self.fill_label.setVisible(closed)
        self.fill.set_color(o.fill)
        self.fill.set_none(lines)
        for w in (self.width_, self.width_label):
            w.setVisible(lines)
        for w in (self.dash, self.dash_label):
            w.setVisible(not part)
        self._show(self.width_, "width", o.width * (part_scale(o) if part else 1.0))
        self.dash.setCurrentIndex(max(0, self.dash.findData(o.dash)))
