"""Ekran ładowania programu.

Ten sam rysunek służy dwóm fazom startu:
  1. statyczny obrazek PNG pokazywany przez bootloader PyInstallera podczas rozpakowywania .exe
     (generowany przy budowaniu – build_exe.py),
  2. animowany ekran Qt (LoadingScreen), który pojawia się dokładnie w tym samym miejscu, gdy tylko
     wystartuje Python, i pokazuje postęp kolejnych etapów aż do otwarcia okna programu.
Obrazek bootloadera powstaje przy budowaniu i nie zna języka użytkownika, więc jest neutralny
językowo (motyw, nazwa programu, pasek postępu, „v<wersja>”). Pierwsza klatka wersji Qt jest z nim
identyczna, a podtytuł i opis etapu w języku interfejsu łagodnie się pojawiają (TEXT_FADE_IN).
Karta ma kolory ikony aplikacji (przygaszony błękit), więc pasuje do jasnego i ciemnego motywu.
"""
from __future__ import annotations

import math
import time

from PySide6.QtCore import QEasingCurve, QPointF, QPropertyAnimation, QRectF, Qt, QTimer
from PySide6.QtGui import (QColor, QFont, QFontMetricsF, QGuiApplication, QImage, QLinearGradient, QPainter,
                           QPainterPath, QPen)
from PySide6.QtWidgets import QWidget

from . import APP_NAME, __version__
from .i18n import tr

CARD_W, CARD_H = 480, 296
RADIUS = 16
SHADOW = 26                       # margines na cień wokół karty (tylko wersja Qt)
STATIC_PROGRESS = 0.12            # tyle pokazuje statyczny obrazek bootloadera
TEXT_FADE_IN = 0.25               # s – pojawianie się napisów w języku interfejsu po przejęciu obrazka
FADE_IN = 140                     # ms – pojawianie się całego ekranu, gdy nie przejmuje obrazka bootloadera
TEXT_MARGIN = 24                  # margines napisów od brzegów karty (dłuższe tłumaczenia są skracane „…”)
FONT = "Segoe UI"

_PAGE_W, _PAGE_H, _FOLD = 54.0, 72.0, 15.0


def _page_path(x: float, y: float, w: float = _PAGE_W, h: float = _PAGE_H, f: float = _FOLD, r: float = 6.0):
    p = QPainterPath()
    p.moveTo(x + r, y)
    p.lineTo(x + w - f, y)
    p.lineTo(x + w, y + f)
    p.lineTo(x + w, y + h - r)
    p.quadTo(x + w, y + h, x + w - r, y + h)
    p.lineTo(x + r, y + h)
    p.quadTo(x, y + h, x, y + h - r)
    p.lineTo(x, y + r)
    p.quadTo(x, y, x + r, y)
    p.closeSubpath()
    return p


def _fold_path(x: float, y: float, w: float = _PAGE_W, f: float = _FOLD):
    p = QPainterPath()
    p.moveTo(x + w - f, y)
    p.lineTo(x + w - f, y + f - 4)
    p.quadTo(x + w - f, y + f, x + w - f + 4, y + f)
    p.lineTo(x + w, y + f)
    p.closeSubpath()
    return p


def _font(size: float, weight=QFont.Normal) -> QFont:
    f = QFont(FONT)
    f.setPointSizeF(size)
    f.setWeight(weight)
    f.setHintingPreference(QFont.PreferNoHinting)
    return f


def _draw_line(p: QPainter, rect: QRectF, font: QFont, color: QColor, opacity: float, text: str) -> None:
    """Jedna linia wyśrodkowanego napisu; za długa (np. po niemiecku) jest skracana wielokropkiem."""
    if not text or opacity <= 0.0:
        return
    c = QColor(color)
    c.setAlphaF(c.alphaF() * min(1.0, opacity))
    p.setPen(c)
    p.setFont(font)
    text = QFontMetricsF(font, p.device()).elidedText(text, Qt.ElideRight, rect.width())
    p.drawText(rect, Qt.AlignHCenter | Qt.AlignVCenter, text)


def paint_card(p: QPainter, origin: QPointF, progress: float, subtitle: str = "", status: str = "",
               phase: float = 0.0, shimmer: "float | None" = None, text_opacity: float = 1.0) -> None:
    """Rysuje kartę ekranu ładowania. `subtitle` i `status` – napisy w języku interfejsu (puste =
    pominięte, jak na obrazku bootloadera), `text_opacity` – ich krycie (0–1, pojawianie się),
    `phase` – czas animacji w sekundach, `shimmer` – pozycja odblasku na pasku postępu (0–1) albo None."""
    x0, y0 = origin.x(), origin.y()
    card = QRectF(x0, y0, CARD_W, CARD_H)
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.TextAntialiasing)
    p.setRenderHint(QPainter.SmoothPixmapTransform)

    clip = QPainterPath()
    clip.addRoundedRect(card, RADIUS, RADIUS)
    p.setClipPath(clip)

    # tło: łagodny gradient w kolorach ikony
    g = QLinearGradient(card.topLeft(), card.bottomRight())
    g.setColorAt(0.0, QColor("#9BB8D8"))
    g.setColorAt(0.55, QColor("#7596BE"))
    g.setColorAt(1.0, QColor("#5A7EA8"))
    p.fillRect(card, g)
    # miękkie koła dekoracyjne
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(255, 255, 255, 18))
    p.drawEllipse(QPointF(x0 + CARD_W - 40, y0 + 30), 150, 150)
    p.setBrush(QColor(255, 255, 255, 12))
    p.drawEllipse(QPointF(x0 + 30, y0 + CARD_H + 10), 120, 120)

    # motyw z ikony: dwie kartki i spinacz (przednia kartka delikatnie „unosi się”)
    float_y = math.sin(phase * 2 * math.pi / 2.6) * 1.6
    mx = x0 + CARD_W / 2 - 46
    my = y0 + 34
    bx, by = mx + 22, my + 16
    fx, fy = mx, my + float_y
    p.setBrush(QColor(30, 50, 80, 45))
    p.drawPath(_page_path(bx + 2, by + 4))
    p.setBrush(QColor(255, 255, 255, 205))
    p.drawPath(_page_path(bx, by))
    p.setBrush(QColor("#C9D7E8"))
    p.drawPath(_fold_path(bx, by))
    p.setBrush(QColor(30, 50, 80, 55))
    p.drawPath(_page_path(fx + 2, fy + 4))
    p.setBrush(QColor("#FFFFFF"))
    p.drawPath(_page_path(fx, fy))
    p.setBrush(QColor("#D9E3EE"))
    p.drawPath(_fold_path(fx, fy))
    # linijki tekstu na przedniej kartce
    p.setBrush(QColor("#DCE5EF"))
    for i, frac in enumerate((0.62, 0.74, 0.5, 0.68)):
        p.drawRoundedRect(QRectF(fx + 9, fy + 34 + i * 8, (_PAGE_W - 18) * frac, 3.0), 1.5, 1.5)
    # spinacz
    clip_path = QPainterPath()
    cx, cy = fx + 14, fy - 9
    clip_path.moveTo(cx + 7, cy + 26)
    clip_path.lineTo(cx + 7, cy + 5)
    clip_path.arcTo(QRectF(cx + 7, cy, 9, 10), 180, -180)
    clip_path.lineTo(cx + 16, cy + 30)
    clip_path.arcTo(QRectF(cx, cy + 22, 16, 16), 0, -180)
    clip_path.lineTo(cx, cy + 8)
    p.setBrush(Qt.NoBrush)
    pen = QPen(QColor("#93C8AC"), 3.6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    p.setPen(pen)
    p.drawPath(clip_path)

    # napisy
    p.setPen(QColor("#FFFFFF"))
    p.setFont(_font(20, QFont.DemiBold))
    p.drawText(QRectF(x0, y0 + 136, CARD_W, 40), Qt.AlignHCenter | Qt.AlignVCenter, APP_NAME)
    _draw_line(p, QRectF(x0 + TEXT_MARGIN, y0 + 174, CARD_W - 2 * TEXT_MARGIN, 22), _font(10),
               QColor(255, 255, 255, 215), text_opacity, subtitle)

    # pasek postępu
    bw, bh = 240.0, 4.0
    bar = QRectF(x0 + (CARD_W - bw) / 2, y0 + 220, bw, bh)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(255, 255, 255, 60))
    p.drawRoundedRect(bar, bh / 2, bh / 2)
    fill = QRectF(bar.x(), bar.y(), max(bh, bw * max(0.0, min(1.0, progress))), bh)
    p.setBrush(QColor(255, 255, 255, 235))
    p.drawRoundedRect(fill, bh / 2, bh / 2)
    if shimmer is not None:
        sx = bar.x() + (bw + 80) * shimmer - 40
        sg = QLinearGradient(QPointF(sx - 40, 0), QPointF(sx + 40, 0))
        sg.setColorAt(0.0, QColor(255, 255, 255, 0))
        sg.setColorAt(0.5, QColor(255, 255, 255, 120))
        sg.setColorAt(1.0, QColor(255, 255, 255, 0))
        p.save()
        bar_path = QPainterPath()
        bar_path.addRoundedRect(bar, bh / 2, bh / 2)
        p.setClipPath(bar_path, Qt.IntersectClip)
        p.fillRect(QRectF(sx - 40, bar.y(), 80, bh), sg)
        p.restore()

    # etap
    _draw_line(p, QRectF(x0 + TEXT_MARGIN, y0 + 232, CARD_W - 2 * TEXT_MARGIN, 22), _font(9),
               QColor(255, 255, 255, 205), text_opacity, status)
    # wersja – bez słów, więc ta sama w każdym języku (jest też na obrazku bootloadera)
    p.setPen(QColor(255, 255, 255, 140))
    p.setFont(_font(8))
    p.drawText(QRectF(x0, y0 + CARD_H - 26, CARD_W - 16, 18), Qt.AlignRight | Qt.AlignVCenter,
               "v" + __version__)
    p.restore()


def render_static(path: str) -> None:
    """Obrazek dla bootloadera PyInstallera (Tk): rogi muszą być w pełni przezroczyste albo
    w pełni kryjące – Tk zamienia przezroczystość na kolor-klucz (magenta). Bez napisów
    zależnych od języka – powstaje przy budowaniu, zanim wiadomo, jaki język wybrał użytkownik."""
    img = QImage(CARD_W, CARD_H, QImage.Format_ARGB32)
    img.fill(Qt.transparent)
    p = QPainter(img)
    paint_card(p, QPointF(0, 0), STATIC_PROGRESS)
    p.end()
    for y in list(range(0, RADIUS + 1)) + list(range(CARD_H - RADIUS - 1, CARD_H)):
        for x in list(range(0, RADIUS + 1)) + list(range(CARD_W - RADIUS - 1, CARD_W)):
            c = img.pixelColor(x, y)
            if c.alpha() < 128:
                img.setPixelColor(x, y, QColor(0, 0, 0, 0))
            elif c.alpha() < 255:
                c.setAlpha(255)
                img.setPixelColor(x, y, c)
    img.save(path)


class LoadingScreen(QWidget):
    """Animowany ekran ładowania (pojawia się tam, gdzie obrazek bootloadera)."""

    def __init__(self, fade_in: bool = False):
        """`fade_in` – łagodne pojawienie się (wersja instalowana: nie ma obrazka bootloadera, który
        ekran przejmuje, a pokazuje się on tylko przy wolniejszym starcie)."""
        super().__init__(None, Qt.SplashScreen | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setFixedSize(CARD_W + 2 * SHADOW, CARD_H + 2 * SHADOW)
        scr = QGuiApplication.primaryScreen().geometry()
        # bootloader centruje obrazek na całym ekranie – karta ma wypaść dokładnie w tym miejscu
        self.move(scr.x() + (scr.width() - CARD_W) // 2 - SHADOW, scr.y() + (scr.height() - CARD_H) // 2 - SHADOW)
        self._t0: "float | None" = None       # czas pierwszej klatki (ta jest identyczna z obrazkiem bootloadera)
        self._shown = STATIC_PROGRESS
        self._target = STATIC_PROGRESS
        self._cap = STATIC_PROGRESS
        # napisy w bieżącym języku (ekran żyje krótko – po zmianie języka nie trzeba ich odświeżać)
        self._subtitle = tr("Łączenie i dzielenie plików PDF")
        self._status = tr("Uruchamianie…")
        self._closing = False
        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._tick)
        self._timer.start()
        self._fade = None
        self._fade_in = None
        self._fade_in_started = False
        if fade_in:
            self.setWindowOpacity(0.0)
            self._fade_in = QPropertyAnimation(self, b"windowOpacity", self)
            self._fade_in.setDuration(FADE_IN)
            self._fade_in.setStartValue(0.0)
            self._fade_in.setEndValue(1.0)
            self._fade_in.setEasingCurve(QEasingCurve.OutQuad)

    def showEvent(self, e) -> None:
        super().showEvent(e)
        if self._fade_in is not None and not self._fade_in_started:
            self._fade_in_started = True
            self._fade_in.start()

    # ---------------------------------------------------------------- API
    def step(self, progress: float, status: str, cap: "float | None" = None) -> None:
        """Przechodzi do etapu: pasek płynnie dobiega do `progress` i powoli pełznie do `cap`,
        dopóki trwa praca (widać, że program żyje)."""
        self._target = max(self._target, progress)
        self._cap = max(self._target, cap if cap is not None else progress)
        self._status = status
        self.update()

    def pump(self) -> None:
        """Pozwala ekranowi odświeżyć się podczas pracy w wątku głównym."""
        from PySide6.QtWidgets import QApplication
        QApplication.processEvents()

    def finish(self, window: QWidget) -> None:
        """Dobiega do 100% i płynnie znika, gdy okno programu jest już narysowane."""
        self.step(1.0, tr("Gotowe", ctx="ładowanie"))

        def fade():
            if self._closing:
                return
            self._closing = True
            if self._fade_in is not None:
                self._fade_in.stop()
            self._fade = QPropertyAnimation(self, b"windowOpacity", self)
            self._fade.setDuration(260)
            self._fade.setStartValue(self.windowOpacity())
            self._fade.setEndValue(0.0)
            self._fade.setEasingCurve(QEasingCurve.InOutQuad)
            self._fade.finished.connect(self._done)
            self._fade.start()

        self.raise_()
        # ekran widoczny dopiero chwilę (szybki start) – bez przytrzymywania pełnego paska
        shown_for = time.monotonic() - self._t0 if self._t0 is not None else 0.0
        QTimer.singleShot(220 if shown_for > 0.6 else 80, fade)

    def _done(self) -> None:
        self._timer.stop()
        self.close()
        self.deleteLater()

    # --------------------------------------------------------- rysowanie
    def _tick(self) -> None:
        # pełzanie w stronę `cap` (najwyżej 2/3 drogi) i miękkie dobieganie do celu
        if self._cap > self._target:
            self._target += (self._cap - self._target) * 0.012
        self._shown += (self._target - self._shown) * 0.16
        self.update()

    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        # miękki cień pod kartą
        card = QRectF(SHADOW, SHADOW, CARD_W, CARD_H)
        p.setPen(Qt.NoPen)
        for i in range(10, 0, -1):
            a = int(5 + (10 - i) * 1.6)
            p.setBrush(QColor(20, 30, 50, a // 2))
            r = card.adjusted(-i * 1.6, -i * 1.0, i * 1.6, i * 2.2)
            p.drawRoundedRect(r, RADIUS + i, RADIUS + i)
        now = time.monotonic()
        if self._t0 is None:
            self._t0 = now
        phase = now - self._t0
        shimmer = (phase % 1.6) / 1.6 if self._shown < 0.995 else None
        k = min(1.0, phase / TEXT_FADE_IN)
        paint_card(p, QPointF(SHADOW, SHADOW), self._shown, self._subtitle, self._status, phase, shimmer,
                   k * k * (3.0 - 2.0 * k))
        p.end()
