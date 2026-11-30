"""Panel wyboru języka: pole szukania i lista nazw (każda w swoim języku), u góry języki proponowane."""
from __future__ import annotations

import unicodedata

from PySide6.QtCore import QEvent, QLocale, QPoint, QRect, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import (QFrame, QLabel, QLineEdit, QListWidget, QListWidgetItem, QStyledItemDelegate, QStyle,
                               QVBoxLayout)

from . import i18n, icons, languages
from .i18n import tr
from .widgets import round_corners

CODE, SECOND, HEADER = Qt.UserRole, Qt.UserRole + 1, Qt.UserRole + 2
_LETTERS = str.maketrans({"ł": "l", "ø": "o", "đ": "d", "ß": "ss", "æ": "ae", "œ": "oe", "ı": "i", "þ": "th"})  # i18n: ignore


def fold(text: str) -> str:
    """Do szukania: bez wielkości liter i znaków diakrytycznych („cestina” znajduje „Čeština”)."""
    text = unicodedata.normalize("NFD", text.casefold())
    return "".join(c for c in text if not unicodedata.combining(c)).translate(_LETTERS)


def second_name(code: str, ui: "str | None" = None) -> str:
    """Nazwa pomocnicza obok nazwy własnej: po polsku w polskim interfejsie, w pozostałych po angielsku."""
    lang = languages.TABLE[code]
    name = lang.polish if (ui or i18n.language()) == "pl" else lang.english
    return "" if fold(name) == fold(lang.native) else name


def suggested(current: str, system: "list[str] | None" = None) -> list[str]:
    """Bieżący, języki Windows (w kolejności systemu) i angielski – bez powtórzeń."""
    if system is None:
        system = list(QLocale.system().uiLanguages())
    out = [current]
    for tag in system:
        code = i18n.match_language([tag])
        if code != i18n.FALLBACK or str(tag).lower().startswith("en"):
            out.append(code)
    out.append(i18n.FALLBACK)
    return list(dict.fromkeys(out))


def matches(code: str, needle: str) -> bool:
    lang = languages.TABLE[code]
    needle = fold(needle.strip())
    return any(needle in fold(x) for x in (lang.native, lang.english, lang.polish)) or needle == code.partition("_")[0]


class _Delegate(QStyledItemDelegate):
    def __init__(self, popup: "LanguagePopup") -> None:
        super().__init__(popup)
        self.popup = popup

    def sizeHint(self, option, index) -> QSize:
        return QSize(100, 26 if index.data(HEADER) else 34)

    def paint(self, p: QPainter, option, index) -> None:
        t = self.popup.theme
        r = option.rect
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        if index.data(HEADER):
            f = QFont(option.font)
            f.setPointSizeF(max(7.5, f.pointSizeF() - 1.0))
            f.setWeight(QFont.DemiBold)
            p.setFont(f)
            p.setPen(QColor(t.muted))
            p.drawText(r.adjusted(10, 4, -10, 0), Qt.AlignLeft | Qt.AlignVCenter, index.data(Qt.DisplayRole))
            p.restore()
            return
        current = index.data(CODE) == self.popup.current
        if option.state & (QStyle.State_Selected | QStyle.State_MouseOver):
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(t.accent_soft if option.state & QStyle.State_Selected else t.hover))
            p.drawRoundedRect(r.adjusted(2, 1, -2, -1), 7, 7)
        if current:
            side = 16
            pm = icons.icon_pixmap("check", t.accent_ink, side, p.device().devicePixelRatioF())
            p.drawPixmap(QRect(r.left() + 10, r.center().y() - side // 2 + 1, side, side), pm)
        f = QFont(option.font)
        f.setWeight(QFont.DemiBold if current else QFont.Normal)
        p.setFont(f)
        fm = QFontMetrics(f)
        left = r.left() + 34
        name = index.data(Qt.DisplayRole)
        p.setPen(QPen(QColor(t.text)))
        p.drawText(QRect(left, r.top(), r.right() - left - 8, r.height()), Qt.AlignLeft | Qt.AlignVCenter, name)
        second = index.data(SECOND)
        if second:
            room = r.right() - 12 - (left + fm.horizontalAdvance(name) + 14)
            p.setFont(option.font)
            p.setPen(QPen(QColor(t.muted)))
            text = QFontMetrics(option.font).elidedText(second, Qt.ElideRight, max(0, room))
            p.drawText(QRect(left, r.top(), r.right() - 12 - left, r.height()), Qt.AlignRight | Qt.AlignVCenter, text)
        p.restore()


class LanguagePopup(QFrame):
    chosen = Signal(str)

    def __init__(self, theme, parent=None) -> None:
        super().__init__(parent, Qt.Popup)
        self.setObjectName("LanguagePopup")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.theme = theme
        self.current = i18n.language()
        self._system: "list[str] | None" = None          # testy podają własną listę
        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(8)
        self.search = QLineEdit()
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self._fill)
        self.search.installEventFilter(self)
        lay.addWidget(self.search)
        self.list = QListWidget()
        self.list.setObjectName("LanguageList")
        self.list.setFrameShape(QFrame.NoFrame)
        self.list.setMouseTracking(True)
        self.list.setItemDelegate(_Delegate(self))
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.setVerticalScrollMode(QListWidget.ScrollPerPixel)
        self.list.setFocusPolicy(Qt.NoFocus)             # klawisze obsługuje pole szukania
        self.list.itemClicked.connect(self._choose)
        lay.addWidget(self.list, 1)
        self.empty = QLabel()
        self.empty.setObjectName("Muted")
        self.empty.setAlignment(Qt.AlignCenter)
        self.empty.setWordWrap(True)
        lay.addWidget(self.empty, 1)

    # ------------------------------------------------------------------ zawartość
    def codes(self) -> list[str]:
        items = (self.list.item(i) for i in range(self.list.count()))
        return [it.data(CODE) for it in items if not it.data(HEADER)]

    def _add(self, code: str) -> None:
        it = QListWidgetItem(i18n.LANGUAGES[code])
        it.setData(CODE, code)
        it.setData(SECOND, second_name(code))
        self.list.addItem(it)

    def _add_header(self, text: str) -> None:
        it = QListWidgetItem(text)
        it.setData(HEADER, True)
        it.setFlags(Qt.NoItemFlags)
        self.list.addItem(it)

    def _fill(self) -> None:
        needle = self.search.text().strip()
        self.list.clear()
        if needle:
            found = [c for c in i18n.LANGUAGES if matches(c, needle)]
            key = fold(needle)
            # najpierw te, które się tak zaczynają
            found.sort(key=lambda c: not any(fold(x).startswith(key) for x in (
                languages.TABLE[c].native, languages.TABLE[c].english, languages.TABLE[c].polish)))
            for c in found:
                self._add(c)
        else:
            self._add_header(tr("Proponowane"))
            for c in suggested(self.current, self._system):
                self._add(c)
            self._add_header(tr("Wszystkie języki"))
            for c in i18n.LANGUAGES:
                self._add(c)
        self.list.setVisible(self.list.count() > 0)
        self.empty.setVisible(self.list.count() == 0)
        self._select(0 if needle else 1)

    def _select(self, row: int) -> None:
        if 0 <= row < self.list.count():
            self.list.setCurrentRow(row)
            self.list.scrollToItem(self.list.item(row))

    def _move(self, step: int) -> None:
        row = self.list.currentRow()
        while 0 <= row + step < self.list.count():
            row += step
            if not self.list.item(row).data(HEADER):
                self._select(row)
                if row == 1:
                    self.list.scrollToTop()
                return

    def _choose(self, item: "QListWidgetItem | None" = None) -> None:
        item = item or self.list.currentItem()
        if item is None or item.data(HEADER):
            return
        code = item.data(CODE)
        self.close()
        self.chosen.emit(code)

    def eventFilter(self, obj, ev) -> bool:
        if obj is self.search and ev.type() == QEvent.KeyPress:
            key = ev.key()
            page = max(1, self.list.viewport().height() // 34 - 1)
            if key in (Qt.Key_Down, Qt.Key_Up):
                self._move(1 if key == Qt.Key_Down else -1)
                return True
            if key in (Qt.Key_PageDown, Qt.Key_PageUp):
                for _ in range(page):
                    self._move(1 if key == Qt.Key_PageDown else -1)
                return True
            if key in (Qt.Key_Return, Qt.Key_Enter):
                self._choose()
                return True
        return super().eventFilter(obj, ev)

    # ------------------------------------------------------------------ pokazanie
    def open_below(self, button, theme) -> None:
        self.theme = theme
        self.current = i18n.language()
        hint = tr("Szukaj języka…")
        if self.current != "en":
            hint += "  Search"                   # pole ma być zrozumiałe także w nieznanym języku  # i18n: ignore
        self.search.setPlaceholderText(hint)
        self.search.setAccessibleName(tr("Szukaj języka…"))
        self.list.setAccessibleName(tr("Język interfejsu"))
        self.empty.setText(tr("Nie ma takiego języka."))
        self.search.blockSignals(True)
        self.search.clear()
        self.search.blockSignals(False)
        self._fill()
        area = button.screen().availableGeometry()
        size = QSize(360, min(540, area.height() - 120))
        pos = button.mapToGlobal(QPoint(button.width() - size.width(), button.height() + 6))
        x = min(max(area.left() + 8, pos.x()), area.right() - size.width() - 8)
        y = min(pos.y(), area.bottom() - size.height() - 8)
        self.setGeometry(QRect(QPoint(x, max(area.top() + 8, y)), size))
        round_corners(self)
        self.show()
        self.list.scrollToTop()
        self.search.setFocus(Qt.PopupFocusReason)
