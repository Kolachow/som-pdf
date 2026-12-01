"""Podpis graficzny: narysowany, wpisany albo z obrazka. Zapamiętane podpisy to zwykłe pliki w profilu użytkownika."""
from __future__ import annotations

import base64
import json
import math
import os
import uuid
from dataclasses import replace

from PySide6.QtCore import QBuffer, QIODevice, QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QIcon, QImage, QPainter, QPainterPath, QPen, QPixmap, QTransform
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QDialog, QHBoxLayout, QLabel, QLineEdit, QPushButton, QSlider, QStackedWidget,
                               QToolButton, QVBoxLayout, QWidget)

from .. import icons
from ..i18n import tr
from ..theme import Theme
from ..widgets import apply_titlebar, set_prop
from . import draw, typeset
from .objects import IMAGE, INK, SIGNATURE, TEXT, Obj, ink
from .props import label, segments, swatch

INKS = ("#14213D", "#1F3A93", "#000000")
HANDWRITING = ("Segoe Script", "Ink Free", "Lucida Handwriting", "Brush Script MT", "Bradley Hand ITC", "Mistral", "Gabriola",
               "Monotype Corsiva", "Freestyle Script", "Segoe Print", "Comic Sans MS")
WIDTH = 170.0                                               # szerokość podpisu na stronie (pt)
IMAGE_SIDE = 1600                                           # piksele
MAX_SAVED = 20


# ---- zapamiętane podpisy ------------------------------------------------------------------------

def folder() -> str:
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    return os.path.join(base, "SoMPDF", "signatures")


def _png(img: QImage) -> bytes:
    buf = QBuffer()
    buf.open(QIODevice.WriteOnly)
    img.save(buf, "PNG")
    return bytes(buf.data())


class Signature:
    """Podpis niezależny od strony: kreski, tekst albo obraz."""

    def __init__(self, kind: str, color: str = INKS[0], strokes=(), width: float = 2.0, text: str = "", font: str = "",
                 image: "QImage | None" = None, path: str = "") -> None:
        self.kind, self.color, self.strokes, self.width = kind, color, strokes, width
        self.text, self.font, self.image, self.path = text, font, image, path

    def obj(self, images: draw.Images) -> Obj:
        """Obiekt gotowy do wstawienia (położenie ustawia okno)."""
        if self.kind == INK:
            o = replace(ink(self.strokes, stroke=self.color), role=SIGNATURE)
            k = WIDTH / max(o.w, o.h * 2.2, 1.0)
            return replace(o, w=o.w * k, h=o.h * k, width=max(0.4, self.width * k))
        if self.kind == TEXT:
            o = typeset.measured(Obj(TEXT, 0, 0, 1, 1, text=self.text, font=self.font, size=40.0, color=self.color, role=SIGNATURE))
            return typeset.measured(replace(o, size=max(8.0, round(40 * WIDTH / max(o.w, 1.0) * 2) / 2)))
        name, w, h = images.add_image(self.image)
        k = WIDTH / max(w, h * 2.2, 1.0)
        return Obj(IMAGE, 0, 0, w * k, h * k, image=name, role=SIGNATURE)

    # --- plik
    def to_json(self) -> str:
        d: dict = {"v": 1, "kind": self.kind, "color": self.color}
        if self.kind == INK:
            d |= {"strokes": [[[round(x, 2), round(y, 2)] for x, y in s] for s in self.strokes], "width": self.width}
        elif self.kind == TEXT:
            d |= {"text": self.text, "font": self.font}
        else:
            d["png"] = base64.b64encode(_png(self.image)).decode("ascii")
        return json.dumps(d, ensure_ascii=False)

    @classmethod
    def from_json(cls, data: str, path: str = "") -> "Signature | None":
        try:
            d = json.loads(data)
            kind, color = d["kind"], str(d.get("color", INKS[0]))
            if not QColor(color).isValid():
                return None
            if kind == INK:
                strokes = tuple(tuple((float(x), float(y)) for x, y in s) for s in d["strokes"] if s)
                ok = strokes and all(math.isfinite(v) and abs(v) < 1e5 for s in strokes for p in s for v in p)
                return cls(INK, color, strokes, min(50.0, max(0.2, float(d["width"]))), path=path) if ok else None
            if kind == TEXT and str(d["text"]).strip():
                return cls(TEXT, color, text=str(d["text"])[:200], font=str(d["font"]), path=path)
            if kind == IMAGE:
                img = QImage.fromData(base64.b64decode(d["png"]), "PNG")
                return cls(IMAGE, color, image=img, path=path) if not img.isNull() else None
        except Exception:                                   # plik mógł się uszkodzić w dowolny sposób
            pass
        return None


def saved() -> "list[Signature]":
    out = []
    try:
        names = sorted((n for n in os.listdir(folder()) if n.endswith(".json")),
                       key=lambda n: -os.path.getmtime(os.path.join(folder(), n)))
    except OSError:
        return []
    for n in names[:MAX_SAVED]:
        path = os.path.join(folder(), n)
        try:
            with open(path, encoding="utf-8") as f:
                s = Signature.from_json(f.read(32 * 1024 * 1024), path)
        except (OSError, ValueError):
            continue
        if s is not None:
            out.append(s)
    return out


def save(s: Signature) -> bool:
    try:
        os.makedirs(folder(), exist_ok=True)
        path = os.path.join(folder(), f"{uuid.uuid4().hex}.json")
        with open(path, "x", encoding="utf-8", newline="\n") as f:
            f.write(s.to_json())
        s.path = path
        return True
    except OSError:
        return False


def forget(s: Signature) -> None:
    if s.path:
        try:
            os.remove(s.path)
        except OSError:
            pass


# ---- obraz podpisu ------------------------------------------------------------------------------

def picture(s: Signature, size: QSize, dpr: float = 1.0) -> QPixmap:
    """Podpis wpisany w pole tej wielkości."""
    pm = QPixmap(round(size.width() * dpr), round(size.height() * dpr))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing | QPainter.SmoothPixmapTransform)
    if s.kind == IMAGE:
        w, h = s.image.width(), s.image.height()
    else:
        o = s.obj(draw.Images())
        w, h = o.w, o.h
    k = min((size.width() - 8) / max(w, 1.0), (size.height() - 8) / max(h, 1.0))
    p.translate((size.width() - w * k) / 2, (size.height() - h * k) / 2)
    p.scale(k, k)
    if s.kind == IMAGE:
        p.drawImage(QRectF(0, 0, w, h), s.image)
    else:
        draw.paint(p, replace(o, x=0.0, y=0.0), draw.Images())
    p.end()
    return pm


def without_background(img: QImage, level: int) -> QImage:
    """Jasne tło staje się przezroczyste: krycie rośnie wraz z ciemnością, od progu level (0–100)."""
    img = img.convertToFormat(QImage.Format_ARGB32)
    gray = img.convertToFormat(QImage.Format_Grayscale8)
    w, h, line = img.width(), img.height(), gray.bytesPerLine()
    top = 255 - round(level * 1.6)                          # od tej jasności w górę – tło
    ramp = 48
    table = bytes(max(0, min(255, round((top - v) * 255 / ramp))) for v in range(256))
    bits = bytes(gray.constBits())
    alpha = b"".join(bits[y * line:y * line + w].translate(table) for y in range(h))
    mask = QImage(alpha, w, h, w, QImage.Format_Alpha8).copy()
    old = img.convertToFormat(QImage.Format_Alpha8)
    img = img.convertToFormat(QImage.Format_RGB32).convertToFormat(QImage.Format_ARGB32_Premultiplied)
    p = QPainter(img)
    p.setCompositionMode(QPainter.CompositionMode_DestinationIn)
    p.drawImage(0, 0, mask)
    p.drawImage(0, 0, old)
    p.end()
    return img.convertToFormat(QImage.Format_ARGB32)


def trimmed(img: QImage) -> QImage:
    """Bez pustych brzegów."""
    if not img.hasAlphaChannel():
        return img
    a = img.convertToFormat(QImage.Format_Alpha8)
    w, h, line = a.width(), a.height(), a.bytesPerLine()
    bits = bytes(a.constBits())
    rows = [bits[y * line:y * line + w] for y in range(h)]
    used = [y for y, r in enumerate(rows) if max(r, default=0) > 8]
    if not used:
        return img
    cols = [x for x in range(w) if max(b for b in (rows[y][x] for y in range(used[0], used[-1] + 1))) > 8]
    return img.copy(cols[0], used[0], cols[-1] - cols[0] + 1, used[-1] - used[0] + 1) if cols else img


# ---- okno ---------------------------------------------------------------------------------------

class Pad(QWidget):
    """Pole do rysowania podpisu myszą, piórem albo palcem."""
    changed = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.strokes: "list[list[tuple[float, float]]]" = []
        self.color, self.pen_width = INKS[0], 3.0
        self.setCursor(Qt.CrossCursor)
        self.setMinimumSize(560, 220)

    def clear(self) -> None:
        self.strokes = []
        self.changed.emit()
        self.update()

    def undo(self) -> None:
        if self.strokes:
            self.strokes.pop()
            self.changed.emit()
            self.update()

    def mousePressEvent(self, e) -> None:
        if e.button() == Qt.LeftButton:
            self.strokes.append([(e.position().x(), e.position().y())])
            self.changed.emit()
            self.update()

    def mouseMoveEvent(self, e) -> None:
        if e.buttons() & Qt.LeftButton and self.strokes:
            x, y = e.position().x(), e.position().y()
            px, py = self.strokes[-1][-1]
            if math.hypot(x - px, y - py) >= 1.5:
                self.strokes[-1].append((x, y))
                self.update()

    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor("#D3CEC4"), 1))
        p.setBrush(QColor("#FFFFFF"))                       # kartka jest biała także w ciemnym motywie
        p.drawRoundedRect(QRectF(self.rect()).adjusted(.5, .5, -.5, -.5), 10, 10)
        y = self.height() * 0.72
        p.setPen(QPen(QColor("#B9B4AA"), 1, Qt.DashLine))
        p.drawLine(QPointF(30, y), QPointF(self.width() - 30, y))
        pen = QPen(QColor(self.color), self.pen_width)
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        for s in self.strokes:
            path = QPainterPath()
            draw._smooth(path, s)
            p.drawPath(path)
        p.end()


class _Paper(QLabel):
    """Biała kartka z podglądem podpisu."""

    def __init__(self) -> None:
        super().__init__()
        self.setMinimumSize(560, 160)
        self.signature: "Signature | None" = None

    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor("#D3CEC4"), 1))
        p.setBrush(QColor("#FFFFFF"))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(.5, .5, -.5, -.5), 10, 10)
        if self.signature is not None:
            size = QSize(self.width() - 40, self.height() - 30)
            p.drawPixmap(20, 15, picture(self.signature, size, self.devicePixelRatioF()))
        p.end()


class SignatureDialog(QDialog):
    """Nowy podpis. Wynik: signature."""

    def __init__(self, theme: Theme, load_picture, parent=None) -> None:
        """load_picture(okno) → QImage albo None."""
        super().__init__(parent)
        self.theme, self.load_picture = theme, load_picture
        self.signature: "Signature | None" = None
        self._source: "QImage | None" = None
        self.setWindowTitle(tr("Nowy podpis"))
        self.setWindowFlag(Qt.WindowContextHelpButtonHint, False)
        self.setModal(True)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 18, 20, 16)
        lay.setSpacing(12)
        self.kinds, row = segments(((INK, tr("Narysuj")), (TEXT, tr("Wpisz")), (IMAGE, tr("Z obrazka"))))
        lay.addLayout(row)
        self.stack = QStackedWidget()
        self.stack.addWidget(self._draw_page())
        self.stack.addWidget(self._text_page())
        self.stack.addWidget(self._image_page())
        lay.addWidget(self.stack, 1)
        self.kinds.idClicked.connect(self._page_changed)
        self.keep = QCheckBox(tr("Zapamiętaj ten podpis na tym komputerze"))
        self.keep.setChecked(True)
        lay.addWidget(self.keep)
        note = QLabel(tr("To obraz podpisu, a nie podpis elektroniczny z certyfikatem."))
        note.setObjectName("Hint")
        note.setWordWrap(True)
        lay.addWidget(note)
        row = QHBoxLayout()
        row.addStretch(1)
        cancel = QPushButton(tr("Anuluj"))
        cancel.setAutoDefault(False)
        cancel.clicked.connect(self.reject)
        self.btn_ok = QPushButton(tr("Wstaw"))
        set_prop(self.btn_ok, "primary", True)
        self.btn_ok.setDefault(True)
        self.btn_ok.clicked.connect(self._done)
        row.addWidget(cancel)
        row.addWidget(self.btn_ok)
        lay.addLayout(row)
        self._color(INKS[0])
        self._update()

    # ------------------------------------------------------------- strony
    def _colors(self, layout) -> None:
        for c in INKS:
            b = QToolButton()
            b.setCheckable(True)
            b.setIcon(swatch(c, self.theme, 20))
            b.setIconSize(QSize(20, 20))
            b.setToolTip(c)
            b.setAccessibleName(c)
            b.clicked.connect(lambda _=False, c=c: self._color(c))
            b.setProperty("ink", c)
            layout.addWidget(b)

    def _draw_page(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(8)
        self.pad = Pad()
        self.pad.changed.connect(self._update)
        v.addWidget(self.pad, 1)
        row = QHBoxLayout()
        row.setSpacing(4)
        self._colors(row)
        row.addSpacing(12)
        self.thick = QSlider(Qt.Horizontal)
        self.thick.setRange(10, 80)
        self.thick.setValue(30)
        self.thick.setFixedWidth(130)
        self.thick.setAccessibleName(tr("Grubość kreski"))
        self.thick.setToolTip(tr("Grubość kreski"))
        self.thick.valueChanged.connect(self._thickness)
        row.addWidget(self.thick)
        row.addStretch(1)
        back = QPushButton(tr("Cofnij kreskę"))
        clear = QPushButton(tr("Wyczyść"))
        for b, fn in ((back, self.pad.undo), (clear, self.pad.clear)):
            b.setAutoDefault(False)
            b.clicked.connect(fn)
            row.addWidget(b)
        v.addLayout(row)
        return w

    def _text_page(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(8)
        self.text = QLineEdit()
        self.text.setPlaceholderText(tr("Imię i nazwisko"))
        self.text.setMaxLength(100)
        self.text.textChanged.connect(self._update)
        v.addWidget(self.text)
        self.text_paper = _Paper()
        v.addWidget(self.text_paper, 1)
        row = QHBoxLayout()
        row.setSpacing(4)
        self._colors(row)
        row.addSpacing(12)
        have = set(typeset.families())
        self.fonts = [f for f in HANDWRITING if f in have and typeset.embeddable(f)][:6] or [typeset.default_family()]
        self.font_group = QButtonGroup(self)
        for i, f in enumerate(self.fonts):
            b = QToolButton()
            b.setCheckable(True)
            b.setText("Abc")
            font = QFont(f)
            font.setPointSize(13)
            b.setFont(font)
            b.setStyleSheet(f"font-family: '{f}'; font-size: 13pt;")
            b.setToolTip(f)
            b.setAccessibleName(f)
            self.font_group.addButton(b, i)
            row.addWidget(b)
        self.font_group.button(0).setChecked(True)
        self.font_group.idClicked.connect(self._update)
        row.addStretch(1)
        v.addLayout(row)
        return w

    def _image_page(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(8)
        row = QHBoxLayout()
        b = QPushButton(tr("Wybierz obraz…"))
        b.setAutoDefault(False)
        b.clicked.connect(self._choose)
        row.addWidget(b)
        row.addStretch(1)
        v.addLayout(row)
        self.image_paper = _Paper()
        v.addWidget(self.image_paper, 1)
        self.no_bg = QCheckBox(tr("Usuń jasne tło"))
        self.no_bg.setChecked(True)
        self.no_bg.toggled.connect(self._image_changed)
        self.level = QSlider(Qt.Horizontal)
        self.level.setRange(5, 95)
        self.level.setValue(35)
        self.level.setAccessibleName(tr("Ile tła usunąć"))
        self.level.setToolTip(tr("Ile tła usunąć"))
        self.level.valueChanged.connect(self._image_changed)
        row = QHBoxLayout()
        row.addWidget(self.no_bg)
        row.addSpacing(12)
        row.addWidget(self.level, 1)
        v.addLayout(row)
        return w

    # ------------------------------------------------------------- zmiany
    def _color(self, c: str) -> None:
        self.pad.color = self._ink = c
        for b in self.findChildren(QToolButton):
            if b.property("ink"):
                b.setChecked(b.property("ink") == c)
        self.pad.update()
        self._update()

    def _thickness(self, v: int) -> None:
        self.pad.pen_width = v / 10
        self.pad.update()

    def _page_changed(self, i: int) -> None:
        self.stack.setCurrentIndex(i)
        if i == 1:
            self.text.setFocus()
        self._update()

    def _choose(self) -> None:
        img = self.load_picture(self)
        if img is not None:
            if max(img.width(), img.height()) > IMAGE_SIDE:
                img = img.scaled(IMAGE_SIDE, IMAGE_SIDE, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            self._source = img
            self._image_changed()

    def _image_changed(self, *_a) -> None:
        if self._source is not None:
            img = without_background(self._source, self.level.value()) if self.no_bg.isChecked() else self._source
            self.image_paper.signature = Signature(IMAGE, image=trimmed(img))
            self.image_paper.update()
        self.level.setEnabled(self.no_bg.isChecked())
        self._update()

    def current(self) -> "Signature | None":
        i = self.kinds.checkedId()
        if i == 0:
            return Signature(INK, self._ink, tuple(tuple(s) for s in self.pad.strokes), self.pad.pen_width) if self.pad.strokes else None
        if i == 1:
            text = self.text.text().strip()
            return Signature(TEXT, self._ink, text=text, font=self.fonts[self.font_group.checkedId()]) if text else None
        return self.image_paper.signature

    def _update(self, *_a) -> None:
        if not hasattr(self, "btn_ok"):
            return
        s = self.current()
        self.btn_ok.setEnabled(s is not None)
        if self.kinds.checkedId() == 1:
            self.text_paper.signature = s
            self.text_paper.update()

    def _done(self) -> None:
        self.signature = self.current()
        if self.signature is not None:
            if self.keep.isChecked():
                save(self.signature)
            self.accept()

    def showEvent(self, e) -> None:
        super().showEvent(e)
        apply_titlebar(self, self.theme)


class SignatureRow(QWidget):
    """Zapamiętany podpis w menu: wstaw albo usuń."""
    chosen = Signal()
    removed = Signal()

    def __init__(self, s: Signature, theme: Theme) -> None:
        super().__init__()
        lay = QHBoxLayout(self)
        lay.setContentsMargins(6, 2, 6, 2)
        lay.setSpacing(4)
        size = QSize(190, 56)
        b = QToolButton()
        b.setObjectName("SignatureButton")
        b.setIcon(QIcon(picture(s, size, 2.0)))
        b.setIconSize(size)
        b.setToolTip(tr("Wstaw podpis"))
        b.setAccessibleName(tr("Wstaw podpis"))
        b.clicked.connect(self.chosen)
        lay.addWidget(b)
        d = QToolButton()
        d.setIcon(icons.icon("trash-2", theme, size=16))
        d.setToolTip(tr("Usuń zapamiętany podpis"))
        d.setAccessibleName(tr("Usuń zapamiętany podpis"))
        d.clicked.connect(self.removed)
        lay.addWidget(d)
