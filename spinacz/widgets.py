"""Drobne elementy interfejsu: powiadomienia, nakładka postępu, karty plików, pusty stan."""
from __future__ import annotations

from PySide6.QtCore import (QEasingCurve, QEvent, QPropertyAnimation, QRectF, QSize, Qt, QTimer, Signal)
from PySide6.QtGui import QColor, QFontMetrics, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (QCheckBox, QDialog, QFrame, QGraphicsOpacityEffect, QGridLayout, QHBoxLayout,
                               QLabel, QProgressBar, QPushButton, QSizePolicy, QSlider, QStyle, QStyleOptionSlider, QToolButton,
                               QVBoxLayout, QWidget)

from . import icons
from .grid import MIME_SRC, supported_paths
from .i18n import Lazy, N_, Retranslator, keys, ntr, tr, upper
from .pdfcore import SourceDoc, human_size, note_text
from .render import RenderService
from .theme import Theme, source_color


class Slider(QSlider):
    """Poziomy suwak: kliknięcie w tor przenosi uchwyt w to miejsce, a kółko myszy bez fokusu przewija okno (wheel – zmienia wartość)."""

    def __init__(self, wheel: bool = False, parent: "QWidget | None" = None) -> None:
        super().__init__(Qt.Horizontal, parent)
        self._wheel = wheel

    def mousePressEvent(self, e) -> None:
        if e.button() == Qt.LeftButton:
            o = QStyleOptionSlider()
            self.initStyleOption(o)
            handle = self.style().subControlRect(QStyle.CC_Slider, o, QStyle.SC_SliderHandle, self)
            if not handle.contains(e.position().toPoint()):
                x = round(e.position().x() - handle.width() / 2)
                self.setSliderDown(True)                    # jak przy przeciąganiu – jedna zmiana w historii
                self.setValue(self.style().sliderValueFromPosition(self.minimum(), self.maximum(), x, self.width() - handle.width(),
                                                                   o.upsideDown))
        super().mousePressEvent(e)

    def mouseReleaseEvent(self, e) -> None:
        super().mouseReleaseEvent(e)
        if e.button() == Qt.LeftButton:
            self.setSliderDown(False)

    def wheelEvent(self, e) -> None:
        super().wheelEvent(e) if self._wheel or self.hasFocus() else e.ignore()


def apply_titlebar(widget: QWidget, theme: Theme) -> None:
    """Dopasowuje systemowy pasek tytułu Windows (10/11) do motywu programu."""
    import sys
    if sys.platform != "win32":
        return
    try:
        import ctypes
        from ctypes import wintypes
        hwnd = wintypes.HWND(int(widget.winId()))
        dwm = ctypes.windll.dwmapi
        dark = ctypes.c_int(1 if theme.dark else 0)
        dwm.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(dark), ctypes.sizeof(dark))

        def colorref(hexstr: str) -> ctypes.c_uint:
            h = hexstr.lstrip("#")
            r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
            return ctypes.c_uint(r | (g << 8) | (b << 16))

        for attr, col in ((35, theme.panel), (36, theme.text), (34, theme.border)):
            v = colorref(col)
            dwm.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(v), ctypes.sizeof(v))
    except Exception:
        pass


def round_corners(widget: QWidget) -> None:
    """Zaokrąglone rogi okienka bez ramki (Windows 11; starszy system nie zna tego ustawienia i je pomija)."""
    import sys
    if sys.platform != "win32":
        return
    try:
        import ctypes
        from ctypes import wintypes
        value = ctypes.c_int(2)                  # DWMWCP_ROUND
        ctypes.windll.dwmapi.DwmSetWindowAttribute(wintypes.HWND(int(widget.winId())), 33, ctypes.byref(value),
                                                   ctypes.sizeof(value))
    except Exception:
        pass


def set_prop(w: QWidget, name: str, value) -> None:
    w.setProperty(name, value)
    w.style().unpolish(w)
    w.style().polish(w)


def divider() -> QFrame:
    f = QFrame()
    f.setObjectName("Divider")
    return f


def _with_icon_gap(text: str) -> str:
    """Odstęp między ikoną a napisem przycisku (poza tekstem do tłumaczenia)."""
    return "  " + text


# --------------------------------------------------------------------------
# Powiadomienie (toast)
# --------------------------------------------------------------------------

class Toast(QFrame):
    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.setObjectName("Toast")
        self.setAttribute(Qt.WA_StyledBackground, True)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(16, 10, 10, 10)
        lay.setSpacing(12)
        self.icon = QLabel()
        self.text = QLabel()
        self.text.setObjectName("ToastText")
        self.text.setWordWrap(True)
        self.button = QPushButton()
        self.button.setObjectName("ToastButton")
        self.button.setCursor(Qt.PointingHandCursor)
        self.button.setFocusPolicy(Qt.NoFocus)          # Ctrl+Z cofa z klawiatury
        self.close_btn = QToolButton()
        self.close_btn.setAutoRaise(True)
        self.close_btn.setCursor(Qt.PointingHandCursor)
        self.close_btn.setFocusPolicy(Qt.NoFocus)
        self.close_btn.clicked.connect(self.dismiss)
        lay.addWidget(self.icon)
        lay.addWidget(self.text, 1)
        lay.addWidget(self.button)
        lay.addWidget(self.close_btn)
        self._effect = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self._effect)
        self._anim = QPropertyAnimation(self._effect, b"opacity", self)
        self._anim.setDuration(220)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.dismiss)
        self._callback = None
        self._hiding = False
        self._anim.finished.connect(self._anim_done)
        self.button.clicked.connect(self._on_button)
        self.hide()
        parent.installEventFilter(self)

    def _anim_done(self) -> None:
        if self._hiding:
            self.hide()

    def set_theme(self, theme: Theme) -> None:
        self._theme = theme
        kind = getattr(self, "_kind", "ok")
        name, color = {"ok": ("circle-check", theme.toast_ok), "warn": ("triangle-alert", theme.toast_warn),
                       "error": ("triangle-alert", theme.toast_error), "info": ("info", theme.toast_info)}[kind]
        dpr = self.devicePixelRatioF()
        self.icon.setPixmap(icons.icon_pixmap(name, color, 18, dpr, 2))
        self.close_btn.setIcon(icons.icon("x", theme, color=theme.toast_text, size=14))

    def show_message(self, theme: Theme, text: "str | Lazy", kind: str = "ok", action: "str | Lazy | None" = None,
                     callback=None, timeout: int = 5000) -> None:
        """text i action – już przetłumaczone (albo i18n.Lazy); po zmianie języka powiadomienie znika."""
        text = str(text)
        action = str(action) if action else None
        self._kind = kind
        self.set_theme(theme)
        self.text.setText(text)
        fm = QFontMetrics(self.text.font())
        self.text.setWordWrap(fm.horizontalAdvance(text) > 460)
        self._callback = callback
        self.button.setVisible(bool(action))
        self.button.setText(action or "")
        self.setMaximumWidth(min(640, self.parentWidget().width() - 40))
        was_visible = self.isVisible() and not self._hiding
        self._hiding = False
        self.adjustSize()
        self._place()
        self.show()
        self.raise_()
        self._anim.stop()
        self._anim.setStartValue(self._effect.opacity() if was_visible else 0.0)
        self._anim.setEndValue(1.0)
        self._anim.start()
        self._timer.start(timeout)

    def retranslate(self) -> None:
        """Po zmianie języka chowa bieżące powiadomienie (jego tekst był w poprzednim języku)."""
        self._timer.stop()
        self._anim.stop()
        self._hiding = False
        self._callback = None
        self.hide()

    def _on_button(self) -> None:
        cb = self._callback
        self.dismiss()
        if cb:
            cb()

    def dismiss(self) -> None:
        self._timer.stop()
        if not self.isVisible():
            return
        self._hiding = True
        self._anim.stop()
        self._anim.setStartValue(self._effect.opacity())
        self._anim.setEndValue(0.0)
        self._anim.start()

    def _place(self) -> None:
        p = self.parentWidget()
        self.adjustSize()
        x = (p.width() - self.width()) // 2
        y = p.height() - self.height() - 46
        self.move(max(10, x), max(10, y))

    def eventFilter(self, obj, ev):
        if obj is self.parentWidget() and ev.type() == QEvent.Resize and self.isVisible():
            self._place()
        return False

    def enterEvent(self, e):
        self._timer.stop()

    def leaveEvent(self, e):
        if self.isVisible():
            self._timer.start(2500)


# --------------------------------------------------------------------------
# Nakładka postępu
# --------------------------------------------------------------------------

class BusyOverlay(QWidget):
    cancelRequested = Signal()

    def __init__(self, parent: QWidget, theme: Theme):
        super().__init__(parent)
        self.theme = theme
        self.setAttribute(Qt.WA_NoSystemBackground, True)
        self.card = QFrame(self)
        self.card.setObjectName("OverlayCard")
        lay = QVBoxLayout(self.card)
        lay.setContentsMargins(24, 22, 24, 20)
        lay.setSpacing(12)
        # tytuł i opis zadania: tekst albo i18n.Lazy (Lazy tłumaczy się na nowo po zmianie języka)
        self._title_src: "str | Lazy | None" = None          # None = „Proszę czekać…”
        self._detail_src: "str | Lazy" = ""
        self._detail_shown = ""                               # tekst opisu ustawiony przez nakładkę
        self._progress_state: "tuple[int, int] | None" = None
        self.title = QLabel()
        self.title.setObjectName("PanelTitle")
        self.title.setWordWrap(True)                         # dłuższe tłumaczenia – w dwóch wierszach
        self.detail = QLabel("")
        self.detail.setObjectName("Muted")
        self.bar = QProgressBar()
        self.bar.setFixedHeight(8)
        self.bar.setTextVisible(False)
        self.cancel = QPushButton()
        self.cancel.setFocusPolicy(Qt.TabFocus)
        self.cancel.clicked.connect(self.cancelRequested)
        self._rt = Retranslator()
        self._rt(self._apply_title)
        self._rt(lambda: self.cancel.setText(tr("Anuluj")))
        self._prev_focus = None
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(self.cancel)
        lay.addWidget(self.title)
        lay.addWidget(self.detail)
        lay.addWidget(self.bar)
        lay.addLayout(row)
        self.card.setFixedWidth(380)
        self.hide()
        parent.installEventFilter(self)

    def start(self, title: "str | Lazy", detail: "str | Lazy" = "", cancellable: bool = True) -> None:
        """title i detail – już przetłumaczone albo i18n.Lazy (wtedy po zmianie języka tłumaczą się na nowo)."""
        from PySide6.QtWidgets import QApplication
        fw = QApplication.focusWidget()
        if fw is not None and fw is not self and not self.isAncestorOf(fw):
            self._prev_focus = fw
        self._title_src = title
        self._apply_title()
        self.set_detail(detail)
        self.bar.setRange(0, 0)
        self.cancel.setVisible(cancellable)
        self.cancel.setEnabled(True)
        self.setGeometry(self.parentWidget().rect())
        self._place()
        self.show()
        self.raise_()
        self._place()
        self.setFocus()

    def set_detail(self, detail: "str | Lazy") -> None:
        """Opis pod tytułem (tekst albo i18n.Lazy) – zastępuje licznik postępu aż do kolejnego progress()."""
        self._detail_src = detail
        self._progress_state = None
        self._show_detail(str(detail))

    def progress(self, done: int, total: int) -> None:
        if total <= 0:
            return
        self.bar.setRange(0, total)
        self.bar.setValue(done)
        self._progress_state = (done, total)
        self._show_detail(self._progress_text())

    def retranslate(self) -> None:
        """Stałe napisy w bieżącym języku; trwające zadanie zachowuje swój komunikat (tytuł/opis podane jako
        i18n.Lazy i licznik postępu tłumaczą się na nowo, zwykły tekst od wywołującego zostaje bez zmian)."""
        self._rt.apply()
        # opis ustawiony z zewnątrz bezpośrednio przez detail.setText() zostawiamy w spokoju
        if self.detail.text() == self._detail_shown:
            if self._progress_state is not None:
                self._show_detail(self._progress_text())
            else:
                self._show_detail(str(self._detail_src))
        if self.isVisible():
            self._place()

    def _apply_title(self) -> None:
        self.title.setText(tr("Proszę czekać…") if self._title_src is None else str(self._title_src))

    def _show_detail(self, text: str) -> None:
        self._detail_shown = text
        self.detail.setText(text)

    def _progress_text(self) -> str:
        done, total = self._progress_state
        return ntr(total, "{done} z {n} strony", "{done} z {n} stron", "{done} z {n} stron", done=done)

    def stop(self) -> None:
        # fokus wraca tam, gdzie był – zanim nakładka zniknie (inaczej Qt przeskoczy na kolejny przycisk)
        prev, self._prev_focus = self._prev_focus, None
        try:
            import shiboken6
            ok = prev is not None and shiboken6.isValid(prev) and prev.isVisible() and prev.isEnabled()
        except Exception:
            ok = False
        if ok:
            prev.setFocus(Qt.OtherFocusReason)
        else:
            self.parentWidget().setFocus(Qt.OtherFocusReason)
        self.hide()

    def _place(self) -> None:
        lay = self.card.layout()
        lay.invalidate()
        lay.activate()
        # tytuł zawija się przy dłuższych tłumaczeniach – wysokość liczymy dla stałej szerokości karty
        h = lay.heightForWidth(self.card.contentsRect().width()) if lay.hasHeightForWidth() else -1
        self.card.resize(self.card.width(), h if h > 0 else lay.sizeHint().height())
        self.card.move((self.width() - self.card.width()) // 2, (self.height() - self.card.height()) // 2 - 30)

    def eventFilter(self, obj, ev):
        if obj is self.parentWidget() and ev.type() == QEvent.Resize and self.isVisible():
            self.setGeometry(self.parentWidget().rect())
            self._place()
        return False

    def paintEvent(self, e):
        p = QPainter(self)
        c = QColor(self.theme.bg)
        c.setAlpha(175)
        p.fillRect(self.rect(), c)

    def mousePressEvent(self, e):
        e.accept()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape and self.cancel.isVisible():
            self.cancelRequested.emit()
        e.accept()


# --------------------------------------------------------------------------
# Karta pliku źródłowego (lewy panel)
# --------------------------------------------------------------------------

class FileCard(QFrame):
    addAllRequested = Signal(int)
    removeRequested = Signal(int)

    def __init__(self, src: SourceDoc, render: RenderService, theme: Theme, parent=None):
        super().__init__(parent)
        self.src = src
        self.render = render
        self.theme = theme
        self.selected = False
        self.hovered = False
        self.used = 0
        self.setAttribute(Qt.WA_Hover, True)
        self.setMouseTracking(True)
        self.setFixedHeight(64)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(56, 8, 8, 8)
        lay.setSpacing(4)
        texts = QVBoxLayout()
        texts.setSpacing(1)
        self.name = QLabel()
        self.name.setTextFormat(Qt.PlainText)
        f = self.name.font()
        f.setWeight(f.Weight.DemiBold)
        self.name.setFont(f)
        self.meta = QLabel()
        self.meta.setObjectName("Muted")
        for lab in (self.name, self.meta):
            lab.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.badge = QLabel(" · ".join(src.declared), self)
        self.badge.setObjectName("StdBadge")
        self.badge.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.badge.setVisible(bool(src.declared))
        line = QHBoxLayout()
        line.setSpacing(6)
        line.addWidget(self.meta, 0 if src.declared else 1)
        if src.declared:
            self.meta.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Preferred)
            line.addWidget(self.badge, 0, Qt.AlignVCenter)
            line.addStretch(1)
        texts.addStretch(1)
        texts.addWidget(self.name)
        texts.addLayout(line)
        texts.addStretch(1)
        lay.addLayout(texts, 1)
        self.pill = QLabel()
        self.pill.setObjectName("UsePill")
        self.pill.setAlignment(Qt.AlignCenter)
        self.pill.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        lay.addWidget(self.pill, 0, Qt.AlignVCenter)
        self.btn_add = QToolButton()
        self.btn_add.setObjectName("CardButton")
        self.btn_add.setIconSize(QSize(17, 17))
        self.btn_add.clicked.connect(lambda: self.addAllRequested.emit(self.src.sid))
        self.btn_remove = QToolButton()
        self.btn_remove.setObjectName("CardRemove")
        self.btn_remove.setIconSize(QSize(16, 16))
        self.btn_remove.clicked.connect(lambda: self.removeRequested.emit(self.src.sid))
        self._rt = Retranslator()
        self._rt(lambda: self.btn_add.setToolTip(tr("Dodaj wszystkie strony do dokumentu")))
        self._rt(lambda: self.btn_remove.setToolTip(tr("Usuń plik z listy")))
        lay.addWidget(self.btn_add)
        lay.addWidget(self.btn_remove)
        self.set_theme(theme)
        self._update_texts()
        self._update_buttons()
        render.thumbReady.connect(self._on_thumb)

    def set_theme(self, theme: Theme) -> None:
        self.theme = theme
        self.btn_add.setIcon(icons.icon("list-plus", theme))
        self.btn_remove.setIcon(icons.icon("x", theme, color=theme.muted))
        self.update()

    def set_used(self, n: int) -> None:
        self.used = n
        self._update_texts()

    def retranslate(self) -> None:
        """Podpowiedzi przycisków, liczba stron, rozmiar i plakietka użycia w bieżącym języku."""
        self._rt.apply()
        self._update_texts()

    def _update_texts(self) -> None:
        pages = ntr(self.src.page_count, "{n} strona", "{n} strony", "{n} stron")
        # liczba stron i rozmiar to osobne, pełne informacje – łączy je tylko separator
        self._meta_pages = pages
        self._meta_full = f"{pages} · {human_size(self.src.file_size)}" if self.src.file_size else pages
        self.pill.setText(f"✓ {self.used}" if self.used else "")
        self.pill.setToolTip(tr("Stron tego pliku w nowym dokumencie: {n}", n=self.used))
        self._elide()
        self._update_buttons()
        lines = [self.src.path, *(note_text(c) for c in self.src.notes)]
        if self.src.declared:
            lines.append(tr("Plik deklaruje zgodność z {formats}.", formats=", ".join(self.src.declared)))
        if self.src.signed:
            lines.append(tr("Plik zawiera podpis cyfrowy."))
        self.setToolTip("\n".join(lines))

    def _elide(self) -> None:
        reserve = 2 * 30 if self.hovered else (self.pill.sizeHint().width() + 6 if self.used else 0)
        w = max(40, self.width() - 56 - 12 - reserve)
        fm = QFontMetrics(self.name.font())
        self.name.setText(fm.elidedText(self.src.name, Qt.ElideMiddle, w))
        fm2 = QFontMetrics(self.meta.font())
        text = getattr(self, "_meta_full", "")
        if self.src.declared:
            w = max(24, w - self.badge.sizeHint().width() - 6)
            if fm2.horizontalAdvance(text) > w:            # obok plakietki zostaje sama liczba stron
                text = self._meta_pages
        self.meta.setText(fm2.elidedText(text, Qt.ElideRight, w))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._elide()

    def set_selected(self, on: bool) -> None:
        self.selected = on
        self._update_buttons()
        self.update()

    def _update_buttons(self) -> None:
        vis = self.hovered
        self.btn_add.setVisible(vis)
        self.btn_remove.setVisible(vis)
        self.pill.setVisible(not vis and self.used > 0)

    def enterEvent(self, e):
        self.hovered = True
        self._update_buttons()
        self._elide()
        self.update()

    def leaveEvent(self, e):
        self.hovered = False
        self._update_buttons()
        self._elide()
        self.update()

    def _on_thumb(self, sid: int, page: int) -> None:
        if sid == self.src.sid and page == 0:
            self.update()

    def paintEvent(self, e):
        t = self.theme
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        r = QRectF(self.rect()).adjusted(1, 2, -1, -2)
        if self.selected:
            p.setPen(QPen(QColor(t.accent), 1.2))
            p.setBrush(QColor(t.accent_soft))
        elif self.hovered:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(t.hover))
        else:
            p.setPen(Qt.NoPen)
            p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(r, 10, 10)
        lst = self.parentWidget().parentWidget() if self.parentWidget() else None
        if self.selected and lst is not None and lst.hasFocus() and getattr(lst, "kb_focus", False):
            pen = QPen(QColor(t.accent), 1.2, Qt.DashLine)
            pen.setDashPattern([3, 3])
            p.setPen(pen)
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(r.adjusted(2, 2, -2, -2), 9, 9)
        # pasek koloru pliku
        col = source_color(t, self.src.color_index)
        p.setPen(Qt.NoPen)
        p.setBrush(col)
        p.drawRoundedRect(QRectF(r.left() + 6, r.top() + 12, 4, r.height() - 24), 2, 2)
        # miniatura pierwszej strony
        w, h = self.src.page_sizes[0]
        box = 40.0
        s = min(box * 0.78 / w, box / h)
        pw, ph = w * s, h * s
        pr = QRectF(16 + (box * 0.78 - pw) / 2 + 2, r.center().y() - ph / 2, pw, ph)
        p.setBrush(QColor(0, 0, 0, 22 if not t.dark else 60))
        p.drawRoundedRect(pr.adjusted(-1, 0, 1, 2), 3, 3)
        p.setBrush(QColor("#FFFFFF"))
        p.drawRoundedRect(pr, 2, 2)
        pm = self.render.thumbnail(self.src.sid, 0, 128)
        if pm is not None:
            path = QPainterPath()
            path.addRoundedRect(pr, 2, 2)
            p.setClipPath(path)
            p.drawPixmap(pr, pm, QRectF(pm.rect()))
            p.setClipping(False)
        p.setPen(QPen(QColor(t.border_strong), 0.8))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(pr, 2, 2)
        if self.src.is_image:
            ic = icons.icon_pixmap("image", t.muted, 12, self.devicePixelRatioF(), 2)
            p.drawPixmap(QRectF(pr.right() - 8, pr.bottom() - 8, 12, 12), ic, QRectF(ic.rect()))


# --------------------------------------------------------------------------
# Pusty stan obszaru dokumentu
# --------------------------------------------------------------------------

class EmptyState(QWidget):
    addRequested = Signal()
    addAllRequested = Signal()
    sourcePagesDropped = Signal(list, int)
    filesDropped = Signal(list, int)

    # teksty źródłowe – tłumaczone przy wyświetlaniu (tr), bo język może się zmienić w trakcie pracy
    TITLE_NO_FILES = N_("Ułóż swój nowy dokument")
    TITLE_HAS_FILES = N_("Dokument jest pusty")
    TEXT_NO_FILES = N_("Przeciągnij tutaj pliki PDF albo zdjęcia. Strony możesz potem przestawiać, obracać, "
                       "usuwać, łączyć w jeden plik i dzielić na części.")
    TEXT_HAS_FILES = N_("Zaznacz strony w panelu „Pliki” i przeciągnij je tutaj albo dodaj od razu wszystkie "
                        "strony wybranego pliku.")

    def __init__(self, theme: Theme, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setAcceptDrops(True)
        self._drag = False
        self._has_sources = False
        self._art_w = 0
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 24, 24, 24)
        lay.setSpacing(6)
        lay.addStretch(3)
        self.art = QLabel()
        self.art.setAlignment(Qt.AlignCenter)
        lay.addWidget(self.art)
        lay.addSpacing(10)
        self.title = QLabel()
        self.title.setObjectName("HeroTitle")
        self.title.setAlignment(Qt.AlignCenter)
        self.title.setWordWrap(True)
        self.text = QLabel()
        self.text.setObjectName("Muted")
        self.text.setAlignment(Qt.AlignCenter)
        self.text.setWordWrap(True)
        self.text.setMaximumWidth(460)
        lay.addWidget(self.title)
        trow = QHBoxLayout()
        trow.addStretch(1)
        trow.addWidget(self.text, 10)
        trow.addStretch(1)
        lay.addLayout(trow)
        lay.addSpacing(14)
        row = QHBoxLayout()
        row.setSpacing(8)
        row.addStretch(1)
        self.button_all = QPushButton()
        self.button_all.setCursor(Qt.PointingHandCursor)
        self.button_all.setFocusPolicy(Qt.TabFocus)
        self.button_all.setMinimumHeight(38)
        self.button_all.setIconSize(QSize(18, 18))
        self.button_all.clicked.connect(self.addAllRequested)
        self.button = QPushButton()
        self.button.setCursor(Qt.PointingHandCursor)
        self.button.setFocusPolicy(Qt.TabFocus)
        self.button.setMinimumHeight(38)
        self.button.setIconSize(QSize(18, 18))
        self.button.clicked.connect(self.addRequested)
        row.addWidget(self.button_all)
        row.addWidget(self.button)
        row.addStretch(1)
        lay.addLayout(row)
        lay.addSpacing(8)
        self.hint = QLabel()
        self.hint.setObjectName("Hint")
        self.hint.setAlignment(Qt.AlignCenter)
        lay.addWidget(self.hint)
        lay.addStretch(4)
        self._rt = Retranslator()
        self._rt(lambda: self.button_all.setText(_with_icon_gap(tr("Dodaj wszystkie strony"))))
        self._rt(lambda: self.button.setText(_with_icon_gap(tr("Dodaj pliki"))))
        # nazwy formatów są wszędzie takie same, nazwa klawisza Ctrl – nie (Strg)
        self._rt(lambda: self.hint.setText(f"PDF · JPG · PNG · TIFF · PSD · SVG · EPS  ·  {keys('Ctrl+O')}"))  # i18n: ignore
        self.set_has_sources(False)
        self.set_theme(theme)

    def retranslate(self) -> None:
        """Nagłówek, opis i przyciski w bieżącym języku."""
        self._rt.apply()
        self._apply_texts()

    def set_theme(self, theme: Theme) -> None:
        self.theme = theme
        self._art_w = 0
        self._update_art()
        self._style_buttons()
        self.update()

    def _update_art(self) -> None:
        w = 300 if self.width() > 440 or self.width() == 0 else max(150, self.width() - 100)
        if w != self._art_w:
            self._art_w = w
            self.art.setPixmap(icons.empty_illustration(self.theme, w, self.devicePixelRatioF()))

    def _style_buttons(self) -> None:
        t = self.theme
        all_primary = self._has_sources
        set_prop(self.button_all, "primary", all_primary)
        set_prop(self.button, "primary", not all_primary)
        self.button_all.setIcon(icons.icon("files", t, color=t.accent_text))
        self.button.setIcon(icons.icon("file-plus", t, color=t.text if all_primary else t.accent_text))

    def set_has_sources(self, has: bool) -> None:
        self._has_sources = has
        self.button_all.setVisible(has)
        self._apply_texts()
        self._style_buttons()

    def _apply_texts(self) -> None:
        has = self._has_sources
        self.title.setText(tr(self.TITLE_HAS_FILES if has else self.TITLE_NO_FILES))
        self.text.setText(tr(self.TEXT_HAS_FILES if has else self.TEXT_NO_FILES))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._update_art()

    def paintEvent(self, e):
        if not self._drag:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        pen = QPen(QColor(self.theme.accent), 2, Qt.DashLine)
        pen.setDashPattern([4, 4])
        p.setPen(pen)
        c = QColor(self.theme.accent_soft)
        c.setAlpha(120)
        p.setBrush(c)
        p.drawRoundedRect(QRectF(self.rect()).adjusted(10, 10, -10, -10), 14, 14)

    def _accepts(self, e) -> bool:
        md = e.mimeData()
        return md.hasFormat(MIME_SRC) or bool(supported_paths(md))

    def dragEnterEvent(self, e):
        if self._accepts(e):
            self._drag = True
            self.update()
            e.acceptProposedAction()

    def dragMoveEvent(self, e):
        if self._accepts(e):
            e.acceptProposedAction()

    def dragLeaveEvent(self, e):
        self._drag = False
        self.update()

    def dropEvent(self, e):
        import json
        self._drag = False
        self.update()
        md = e.mimeData()
        if md.hasFormat(MIME_SRC):
            pages = [tuple(x) for x in json.loads(bytes(md.data(MIME_SRC)).decode())]
            e.acceptProposedAction()
            self.sourcePagesDropped.emit(pages, 0)
            return
        paths = supported_paths(md)
        if paths:
            e.acceptProposedAction()
            self.filesDropped.emit(paths, 0)


# --------------------------------------------------------------------------
# Okno skrótów klawiszowych
# --------------------------------------------------------------------------

# Klawisze: krotka skrótów w zapisie Qt na osobnych „klawiszach” albo napis (gest myszy – zwykły tekst
# zamiast klawiszy). Nazwy klawiszy w danym języku daje i18n.keys() (Strg, Mayús, Spacja…).
SHORTCUTS: "list[tuple[str, str, list[tuple[tuple[str, ...] | str, str]]]]" = [
    ("files", N_("Pliki"), [
        (("Ctrl+O",), N_("Dodaj pliki")),
        (("Ctrl+S",), N_("Zapisz nowy dokument jako PDF")),
        (("Ctrl+Shift+S",), N_("Podziel na osobne pliki")),
        (("Ctrl+P",), N_("Drukuj nowy dokument")),
        (("Ctrl+Z", "Ctrl+Y"), N_("Cofnij / ponów")),
        (("F1",), N_("Ta lista skrótów")),
    ]),
    ("pages", N_("Strony"), [
        (("Ctrl+A",), N_("Zaznacz wszystkie")),
        (("Del",), N_("Usuń zaznaczone strony")),
        (("R", "Shift+R"), N_("Obróć w prawo / w lewo")),
        (("Ctrl+E",), N_("Edytuj stronę")),
        (("Ctrl+D",), N_("Duplikuj zaznaczone")),
        (("Ctrl+←", "Ctrl+→"), N_("Przesuń zaznaczone o jedno miejsce")),
        (("Ctrl+Home", "Ctrl+End"), N_("Przenieś zaznaczone na początek / koniec")),
        (("K",), N_("Wstaw lub usuń cięcie za stroną")),
        (("Enter",), N_("Dodaj strony zaznaczone w panelu „Pliki”")),
    ]),
    ("preview", N_("Podgląd"), [
        (("Space",), N_("Duży podgląd strony (także dwuklik)")),
        (("←", "→"), N_("Poprzednia / następna strona (duży podgląd)")),
        (("+", "−"), N_("Powiększ / pomniejsz (duży podgląd)")),
        (("0", "W"), N_("Cała strona / dopasuj do szerokości (duży podgląd)")),
        (("Esc",), N_("Zamknij duży podgląd")),
        (N_("Ctrl + kółko myszy"), N_("Powiększenie podglądu albo rozmiar miniatur")),
    ]),
]
# sekcje w kolumnach okna (identyfikatory z SHORTCUTS)
SHORTCUT_COLUMNS = (("files", "preview"), ("pages",))


class ShortcutsDialog(QDialog):
    """Skróty w dwóch kolumnach – mieści się także na niskich ekranach laptopów.
    Budowane od nowa przy każdym otwarciu, więc zawsze w bieżącym języku."""

    DESC_MIN_WIDTH = 230

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Skróty klawiszowe"))
        self.setWindowFlag(Qt.WindowContextHelpButtonHint, False)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(26, 22, 26, 20)
        lay.setSpacing(6)
        title = QLabel(tr("Skróty klawiszowe"))
        title.setObjectName("DialogTitle")
        title.setWordWrap(True)
        lay.addWidget(title)
        cols = QHBoxLayout()
        cols.setSpacing(32)
        sections = {sid: (name, rows) for sid, name, rows in SHORTCUTS}
        descs: list[QLabel] = []
        for ids in SHORTCUT_COLUMNS:
            grid = QGridLayout()
            grid.setHorizontalSpacing(14)
            grid.setVerticalSpacing(7)
            grid.setColumnStretch(1, 1)
            row = 0
            for sid in ids:
                name, rows = sections[sid]
                lab = QLabel(upper(tr(name)))
                lab.setObjectName("SectionLabel")
                grid.addWidget(lab, row, 0, 1, 2, Qt.AlignBottom)
                grid.setRowMinimumHeight(row, 30)
                row += 1
                for caps, desc in rows:
                    kw = QWidget()
                    kl = QHBoxLayout(kw)
                    kl.setContentsMargins(0, 0, 0, 0)
                    kl.setSpacing(4)
                    if isinstance(caps, str):
                        gesture = QLabel(tr(caps))
                        gesture.setObjectName("Muted")
                        kl.addWidget(gesture, 0, Qt.AlignVCenter)
                    else:
                        for part in caps:
                            cap = QLabel(keys(part))
                            cap.setObjectName("KeyCap")
                            cap.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
                            kl.addWidget(cap, 0, Qt.AlignVCenter)
                    kl.addStretch(1)
                    d = QLabel(tr(desc))
                    d.setWordWrap(True)
                    d.setMinimumWidth(self.DESC_MIN_WIDTH)
                    descs.append(d)
                    grid.addWidget(kw, row, 0, Qt.AlignVCenter)
                    grid.addWidget(d, row, 1, Qt.AlignVCenter)
                    row += 1
            grid.setRowStretch(row, 1)
            cols.addLayout(grid, 1)
        lay.addLayout(cols)
        lay.addSpacing(14)
        brow = QHBoxLayout()
        brow.addStretch(1)
        ok = QPushButton(tr("Zamknij"))
        ok.setProperty("primary", True)
        ok.setFocusPolicy(Qt.TabFocus)
        ok.clicked.connect(self.accept)
        ok.setDefault(True)
        brow.addWidget(ok)
        lay.addLayout(brow)
        self._fit_to_content(descs)

    def _fit_to_content(self, descs: "list[QLabel]") -> None:
        """Szerokości kolumn wg treści w bieżącym języku: opis nie węższy niż jego najdłuższe słowo
        (zawijanie łamie tylko między słowami), a okno nie mniejsze niż treść – bez ucinania tekstu."""
        self.ensurePolished()
        for d in descs:
            d.setMinimumWidth(max(self.DESC_MIN_WIDTH, d.minimumSizeHint().width()))
        lay = self.layout()
        lay.activate()
        screen = self.screen()
        avail = screen.availableGeometry().size() - QSize(40, 60) if screen is not None else None
        # adjustSize() przycina okno do 2/3 ekranu – wysokość dla zawiniętych opisów liczymy sami
        w = max(self.sizeHint().width(), self.minimumSizeHint().width())
        if avail is not None:
            w = min(w, avail.width())
        h = lay.totalHeightForWidth(w) if lay.hasHeightForWidth() else self.sizeHint().height()
        size = QSize(w, max(h, self.minimumSizeHint().height()))
        if avail is not None:
            size = size.boundedTo(avail)
        self.resize(size)
        self.setMinimumSize(size)

    def showEvent(self, e):
        super().showEvent(e)
        theme = getattr(self.parent(), "theme", None)
        if theme is not None:
            apply_titlebar(self, theme)
