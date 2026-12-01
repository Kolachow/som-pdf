"""Okno „Zapisz i podpisz”: certyfikat, widoczny znak, powód i znacznik czasu."""
from __future__ import annotations

import datetime
from dataclasses import dataclass
from typing import Callable, Sequence

from PySide6.QtCore import QDate, QDateTime, QEvent, QRect, QSize, Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
                               QPushButton, QStackedLayout, QStyle, QStyledItemDelegate, QVBoxLayout, QWidget)

from .. import icons
from ..i18n import N_, tr
from ..pdfcore import FITZ_LOCK, Cancelled, PageItem, PdfError, SourceDoc, whole_source
from ..qtlang import qlocale
from ..theme import Theme
from ..widgets import apply_titlebar
from . import cms, mark, pdf
from .cms import EXPIRED, FUTURE, Certificate, SignError

NONE, FIRST, LAST = "none", "first", "last"
CERT = Qt.UserRole + 1
SECOND = Qt.UserRole + 2
ROW = 48

ERRORS = {
    "key": N_("Nie ma dostępu do klucza prywatnego tego certyfikatu. Włóż kartę albo zaloguj się w programie dostawcy certyfikatu "
              "i spróbuj ponownie."),
    "pin": N_("Kod PIN jest błędny albo karta jest zablokowana."),
    "gone": N_("Tego certyfikatu nie ma już w Windows. Odśwież listę i wybierz go ponownie."),
    "verify": N_("Kontrola gotowego podpisu nie powiodła się – plik nie został zapisany."),
    "timestamp": N_("Nie udało się pobrać znacznika czasu – plik nie został zapisany. Sprawdź adres serwera i połączenie z internetem "
                    "albo podpisz bez znacznika czasu."),
    "broken": N_("Tego pliku PDF nie da się podpisać."),
    "certified": N_("Autor zamknął ten plik podpisem, który nie pozwala dodać tu kolejnego."),
    "field": N_("W zapisanym pliku nie ma wybranego pola podpisu."),
}


def error_text(exc: "SignError | pdf.CannotSign") -> str:
    if exc.code in ERRORS:
        return tr(ERRORS[exc.code])
    return tr("Windows nie złożył podpisu (kod {code}).", code=f"{getattr(exc, 'number', 0):08X}")


@dataclass(frozen=True)
class SignPlan:
    cert: Certificate
    place: str = NONE
    corner: str = pdf.BR
    field: "pdf.FreeField | None" = None                    # page – numer strony wyniku
    reason: str = ""
    url: str = ""

    def finisher(self, window: int) -> "Callable[[str, Callable[[], bool]], None]":
        """Podpis gotowego pliku. Wygląd znaku powstaje tutaj (wątek okna), reszta w wątku zapisu."""
        when = datetime.datetime.now().astimezone()
        m = None
        if self.field is not None or self.place != NONE:
            date = qlocale().toString(QDateTime.fromSecsSinceEpoch(int(when.timestamp())), qlocale().FormatType.ShortFormat)
            size = self.field.size if self.field is not None else mark.SIZE
            made = mark.look(tr("Podpisano cyfrowo"), self.cert.subject, date, self.reason, size)
            if self.field is not None:
                m = pdf.Mark(made, field=(self.field.page, self.field.nth))
            elif made is not None:
                m = pdf.Mark(made, self.place == LAST, self.corner)

        def finish(path: str, cancelled: "Callable[[], bool]") -> None:
            try:
                with cms.Signer.of(self.cert) as signer:
                    signer.open_key(window)
                    if cancelled():
                        raise Cancelled()
                    pdf.sign(path, signer, mark=m, reason=self.reason, url=self.url, when=when, name=self.cert.subject)
            except SignError as exc:
                if exc.code == "cancelled":
                    raise Cancelled() from None
                raise PdfError(error_text(exc)) from exc
            except pdf.CannotSign as exc:
                raise PdfError(error_text(exc)) from exc
        return finish


def look_for_fields(items: "Sequence[PageItem]", sources: "dict[int, SourceDoc]") -> "tuple[list[pdf.FreeField], int | None]":
    """(pola podpisu z numerami stron wyniku, na co pozwala autor certyfikowanego pliku)."""
    out: "list[pdf.FreeField]" = []
    with FITZ_LOCK:
        whole = whole_source(items, sources)
        allowed = pdf.certified(whole.doc) if whole is not None else None
        forms: "dict[int, bool]" = {}
        for row, it in enumerate(items):
            src = sources.get(it.sid)
            if src is None:
                continue
            if it.sid not in forms:
                forms[it.sid] = bool(src.doc.is_form_pdf)
            if forms[it.sid]:
                out += [pdf.FreeField(row, f.nth, f.name, f.size) for f in pdf.free_fields(src.doc, it.page)]
    return out, allowed


class _Delegate(QStyledItemDelegate):
    def __init__(self, theme: Theme, parent) -> None:
        super().__init__(parent)
        self.theme = theme

    def sizeHint(self, option, index) -> QSize:
        return QSize(100, max(ROW, 2 * QFontMetrics(option.font).height() + 14))

    def paint(self, p: QPainter, option, index) -> None:
        t, r = self.theme, option.rect
        on = bool(index.flags() & Qt.ItemIsEnabled)
        chosen = bool(option.state & QStyle.State_Selected)
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        if chosen or on and option.state & QStyle.State_MouseOver:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(t.accent_soft if chosen else t.hover))
            p.drawRoundedRect(r.adjusted(2, 1, -2, -1), 7, 7)
        right = option.direction == Qt.RightToLeft
        side, pad = 18, 12
        box = QRect(0, 0, side, side)
        box.moveCenter(r.center())
        box.moveLeft(r.right() - pad - side if right else r.left() + pad)
        color = t.accent_ink if chosen else t.muted if on else t.faint
        p.drawPixmap(box, icons.icon_pixmap("shield-check", color, side, p.device().devicePixelRatioF()))
        room = r.adjusted(pad, 0, -pad - side - 10, 0) if right else r.adjusted(pad + side + 10, 0, -pad, 0)
        f = QFont(option.font)
        f.setWeight(QFont.DemiBold)
        half = r.height() // 2
        for font, role, ink, y, h in ((f, Qt.DisplayRole, t.text if on else t.faint, r.top() + 4, half - 3),
                                      (option.font, SECOND, t.muted if on else t.faint, r.top() + half - 1, half - 3)):
            p.setFont(font)
            p.setPen(QColor(ink))
            text = QFontMetrics(font).elidedText(index.data(role), Qt.ElideRight, room.width())
            p.drawText(QRect(room.left(), y, room.width(), h), (Qt.AlignRight if right else Qt.AlignLeft) | Qt.AlignAbsolute | Qt.AlignVCenter, text)
        p.restore()


class SignDialog(QDialog):
    """Wynik: plan (None – anulowano)."""

    def __init__(self, theme: Theme, fields: "list[pdf.FreeField]", certified: "int | None" = None, *, remembered: "dict | None" = None,
                 find: "Callable[[], list[Certificate]]" = cms.certificates, parent=None) -> None:
        super().__init__(parent)
        self.theme, self.fields, self.find = theme, fields, find
        self.saved = dict(remembered or {})
        self.plan: "SignPlan | None" = None
        self.refused = certified == 1 or certified is not None and not fields
        self.setWindowTitle(tr("Zapisz i podpisz"))
        self.setWindowFlag(Qt.WindowContextHelpButtonHint, False)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(26, 22, 26, 20)
        lay.setSpacing(8)
        title = QLabel(tr("Zapisz i podpisz cyfrowo"))
        title.setObjectName("DialogTitle")
        title.setWordWrap(True)
        lay.addWidget(title)
        sub = QLabel(tr("Podpis pokazuje, kto podpisał plik, i czy ktoś go potem zmienił."))
        sub.setObjectName("Muted")
        sub.setWordWrap(True)
        lay.addWidget(sub)
        lay.addSpacing(6)

        head = QHBoxLayout()
        head.setSpacing(10)
        name = QLabel(tr("Certyfikat"))
        name.setObjectName("SectionLabel")
        head.addWidget(name)
        head.addStretch(1)
        self.btn_refresh = QPushButton(tr("Odśwież"))
        self.btn_refresh.setAutoDefault(False)
        self.btn_refresh.setFocusPolicy(Qt.TabFocus)
        self.btn_refresh.setCursor(Qt.PointingHandCursor)
        self.btn_refresh.clicked.connect(self.refresh)
        head.addWidget(self.btn_refresh)
        lay.addLayout(head)
        holder = QWidget()
        self.stack = QStackedLayout(holder)
        self.stack.setContentsMargins(0, 0, 0, 0)
        self.list = QListWidget()
        self.list.setObjectName("CertList")
        self.list.setItemDelegate(_Delegate(theme, self.list))
        self.list.setMouseTracking(True)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.setVerticalScrollMode(QListWidget.ScrollPerPixel)
        self.list.setAccessibleName(tr("Certyfikat"))
        self.list.currentItemChanged.connect(lambda *_: self._update())
        self.list.itemDoubleClicked.connect(lambda _i: self._accept())
        self.empty = QLabel(tr("Nie ma tu żadnego certyfikatu z kluczem prywatnym. Włóż kartę albo zaloguj się w programie dostawcy "
                               "certyfikatu i kliknij „{button}”.", button=tr("Odśwież")))
        self.empty.setObjectName("CertEmpty")
        self.empty.setWordWrap(True)
        self.empty.setAlignment(Qt.AlignCenter)
        self.stack.addWidget(self.list)
        self.stack.addWidget(self.empty)
        holder.setFixedHeight(3 * ROW + 14)
        lay.addWidget(holder)
        lay.addSpacing(8)

        self.place = QComboBox()
        self.place.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.place.setMinimumContentsLength(24)
        if certified is None:
            for text, data in ((tr("Bez znaku"), NONE), (tr("Na pierwszej stronie"), FIRST), (tr("Na ostatniej stronie"), LAST)):
                self.place.addItem(text, data)
        for f in fields:
            self.place.addItem(tr("W polu „{name}” na stronie {page}", name=f.name, page=f.page + 1), f)
        self.corner = QComboBox()
        for text, data in ((tr("Prawy dolny róg"), pdf.BR), (tr("Lewy dolny róg"), pdf.BL), (tr("Prawy górny róg"), pdf.TR),
                           (tr("Lewy górny róg"), pdf.TL)):
            self.corner.addItem(text, data)
        self.place.currentIndexChanged.connect(lambda _i: self._update())
        lay.addWidget(self._label(tr("Widoczny znak"), self.place))
        row = QHBoxLayout()
        row.setSpacing(10)
        row.addWidget(self.place, 3)
        row.addWidget(self.corner, 2)
        lay.addLayout(row)
        lay.addSpacing(4)

        self.reason = QLineEdit()
        self.reason.setMaxLength(120)
        self.reason.setPlaceholderText(tr("np. Zatwierdzam treść"))
        lay.addWidget(self._label(tr("Powód (opcjonalnie)"), self.reason))
        lay.addWidget(self.reason)
        lay.addSpacing(6)

        self.stamp = QCheckBox(tr("Dodaj znacznik czasu z serwera"))
        self.stamp.setChecked(bool(self.saved.get("stamp")))
        self.stamp.toggled.connect(lambda on: (self._update(), self.url.setFocus() if on and not self.url.text() else None))
        lay.addWidget(self.stamp)
        self.url = QLineEdit(self.saved.get("url", ""))
        self.url.setMaxLength(500)
        self.url.setPlaceholderText("http://")
        self.url.setAccessibleName(tr("Adres serwera"))
        self.url.setLayoutDirection(Qt.LeftToRight)
        self.url.textChanged.connect(lambda _t: self._update())
        lay.addWidget(self.url)
        self.url_hint = QLabel(tr("Adres serwera podaje dostawca certyfikatu. Wychodzi do niego tylko skrót podpisu, bez dokumentu."))
        self.url_hint.setObjectName("Hint")
        self.url_hint.setWordWrap(True)
        lay.addWidget(self.url_hint)
        self.message = QLabel(tr(ERRORS["certified"]) if self.refused else "")
        self.message.setObjectName("Hint")
        self.message.setWordWrap(True)
        self.message.setVisible(self.refused)
        lay.addWidget(self.message)
        lay.addSpacing(10)

        row = QHBoxLayout()
        row.addStretch(1)
        cancel = QPushButton(tr("Anuluj"))
        cancel.setAutoDefault(False)
        cancel.setFocusPolicy(Qt.TabFocus)
        cancel.clicked.connect(self.reject)
        self.ok = QPushButton(tr("Zapisz i podpisz…"))
        self.ok.setFocusPolicy(Qt.TabFocus)
        self.ok.setProperty("primary", True)
        self.ok.setIcon(icons.icon("shield-check", theme, color=theme.accent_text))
        self.ok.setDefault(True)
        self.ok.clicked.connect(self._accept)
        row.addWidget(cancel)
        row.addWidget(self.ok)
        lay.addLayout(row)

        i = self.place.findData(self.saved.get("place", NONE))
        field = next((k for k in range(self.place.count()) if isinstance(self.place.itemData(k), pdf.FreeField)), -1)
        self.place.setCurrentIndex(field if field >= 0 else max(0, i))      # pole czeka na podpis
        self.corner.setCurrentIndex(max(0, self.corner.findData(self.saved.get("corner", pdf.BR))))
        self.refresh()
        self._fit()

    def _label(self, text: str, buddy: QWidget) -> QLabel:
        lab = QLabel(text)
        lab.setObjectName("SectionLabel")
        lab.setBuddy(buddy)
        buddy.setAccessibleName(text)
        return lab

    def _fit(self) -> None:
        self.ensurePolished()
        width = max(560, self.minimumSizeHint().width())
        for lab in self.findChildren(QLabel):
            if lab.wordWrap() and lab is not self.empty:
                lab.setMinimumHeight(max(0, lab.heightForWidth(width - 52)))
        self.setMinimumWidth(width)
        self.resize(width, self.sizeHint().height())

    def refresh(self) -> None:
        now = self.list.currentItem()
        wanted = now.data(CERT).thumb if now is not None else self.saved.get("cert", "")
        try:
            found = self.find()
        except OSError:
            found = []
        self.list.blockSignals(True)
        self.list.clear()
        chosen = None
        for c in found:
            item = QListWidgetItem(c.subject or c.issuer)
            item.setData(CERT, c)
            item.setData(SECOND, self._second(c))
            item.setData(Qt.AccessibleTextRole, f"{item.text()}, {item.data(SECOND)}")
            item.setToolTip(f"{item.text()}\n{item.data(SECOND)}")
            if c.reason:
                item.setFlags(item.flags() & ~(Qt.ItemIsEnabled | Qt.ItemIsSelectable))
            elif chosen is None or c.thumb == wanted:
                chosen = item
            self.list.addItem(item)
        self.list.blockSignals(False)
        if chosen is not None:
            self.list.setCurrentItem(chosen)
            self.list.scrollToItem(chosen)
        self.stack.setCurrentWidget(self.list if found else self.empty)
        self._update()

    @staticmethod
    def _date(when: datetime.datetime) -> str:
        local = when if when.year > 9000 else when.astimezone()
        return qlocale().toString(QDate(local.year, local.month, local.day), qlocale().FormatType.ShortFormat)

    def _second(self, c: Certificate) -> str:
        if c.reason == EXPIRED:
            return tr("Stracił ważność {date} · {issuer}", issuer=c.issuer, date=self._date(c.until))
        if c.reason == FUTURE:
            return tr("Ważny dopiero od {date} · {issuer}", issuer=c.issuer, date=self._date(c.since))
        if c.reason:
            return tr("Nie służy do podpisywania dokumentów · {issuer}", issuer=c.issuer)
        return tr("{issuer} · ważny do {date}", issuer=c.issuer, date=self._date(c.until))

    def _server(self) -> str:
        """Adres serwera znaczników ("" – niepoprawny)."""
        url = self.url.text().strip()
        scheme, _, rest = url.partition("://")
        return url if scheme.lower() in ("http", "https") and rest.strip("/") and not any(ch.isspace() for ch in url) else ""

    def _update(self) -> None:
        item = self.list.currentItem()
        self.corner.setEnabled(self.place.currentData() in (FIRST, LAST))
        self.url.setEnabled(self.stamp.isChecked())
        wrong = self.stamp.isChecked() and bool(self.url.text().strip()) and not self._server()
        if self.url.property("error") != wrong:
            self.url.setProperty("error", wrong)
            self.url.style().unpolish(self.url)
            self.url.style().polish(self.url)
        self.ok.setEnabled(not self.refused and item is not None and not item.data(CERT).reason and
                           (not self.stamp.isChecked() or bool(self._server())))

    def settings(self) -> dict:
        item = self.list.currentItem()
        place = self.place.currentData()
        return {"cert": item.data(CERT).thumb if item is not None else self.saved.get("cert", ""),
                "place": place if isinstance(place, str) else self.saved.get("place", NONE), "corner": self.corner.currentData(),
                "stamp": self.stamp.isChecked(), "url": self.url.text().strip()}

    def _accept(self) -> None:
        if not self.ok.isEnabled():
            return
        place = self.place.currentData()
        field = place if isinstance(place, pdf.FreeField) else None
        self.plan = SignPlan(self.list.currentItem().data(CERT), NONE if field is not None else place, self.corner.currentData(), field,
                             " ".join(self.reason.text().split()), self._server() if self.stamp.isChecked() else "")
        self.accept()

    def changeEvent(self, e) -> None:
        super().changeEvent(e)
        if e.type() == QEvent.ActivationChange and self.isActiveWindow() and not self.ok.isEnabled() and not self.refused:
            self.refresh()                                  # powrót z okna dostawcy certyfikatu

    def showEvent(self, e) -> None:
        super().showEvent(e)
        apply_titlebar(self, self.theme)
