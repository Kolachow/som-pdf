"""Ikony interfejsu (Lucide) oraz grafiki aplikacji (ikona, ilustracja pustego stanu).

Ikona aplikacji i ilustracja to wektorowe odwzorowanie koncepcji wygenerowanych w Canvie
(assets/src/canva_*.jpg) – dzięki SVG są ostre w każdym rozmiarze i dopasowują się do motywu.
"""
from __future__ import annotations

from functools import lru_cache

from PySide6.QtCore import QByteArray, QRectF, QSize, Qt
from PySide6.QtGui import QIcon, QImage, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

from .lucide_data import LUCIDE
from .theme import Theme


def _svg_doc(inner: str, color: str, stroke: float) -> bytes:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" '
        f'fill="none" stroke="{color}" stroke-width="{stroke}" stroke-linecap="round" '
        f'stroke-linejoin="round">{inner}</svg>'
    ).encode("utf-8")


def render_svg(data: bytes, w: int, h: int, dpr: float = 1.0) -> QPixmap:
    renderer = QSvgRenderer(QByteArray(data))
    img = QImage(int(w * dpr), int(h * dpr), QImage.Format_ARGB32_Premultiplied)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    renderer.render(p, QRectF(0, 0, img.width(), img.height()))
    p.end()
    pm = QPixmap.fromImage(img)
    pm.setDevicePixelRatio(dpr)
    return pm


@lru_cache(maxsize=512)
def icon_pixmap(name: str, color: str, size: int = 18, dpr: float = 1.0, stroke: float = 1.75) -> QPixmap:
    inner = LUCIDE.get(name)
    if inner is None:
        inner = LUCIDE["circle-help"]
    return render_svg(_svg_doc(inner, color, stroke), size, size, dpr)


def _screen_dprs() -> tuple[float, ...]:
    """Skale ekranów w użyciu (np. 1.0, 1.5) oraz 2.0 – ikony rysujemy tylko w tych skalach (start okna jest
    szybszy niż przy komplecie 1.0/1.25/1.5/2.0). Na ekranie podłączonym później Qt zmniejszy wersję 2.0,
    więc ikony zostają ostre."""
    try:
        from PySide6.QtGui import QGuiApplication
        vals = {round(s.devicePixelRatio(), 2) for s in QGuiApplication.screens()}
    except Exception:
        vals = set()
    return tuple(sorted(vals | {2.0}))


@lru_cache(maxsize=512)
def _icon_cached(name: str, color: str, disabled: str, active: str, size: int, stroke: float,
                 dprs: tuple[float, ...] = (1.0, 1.25, 1.5, 2.0)) -> QIcon:
    ic = QIcon()
    for dpr in dprs:
        ic.addPixmap(icon_pixmap(name, color, size, dpr, stroke), QIcon.Normal, QIcon.Off)
        ic.addPixmap(icon_pixmap(name, disabled, size, dpr, stroke), QIcon.Disabled, QIcon.Off)
        ic.addPixmap(icon_pixmap(name, active, size, dpr, stroke), QIcon.Normal, QIcon.On)
        ic.addPixmap(icon_pixmap(name, active, size, dpr, stroke), QIcon.Active, QIcon.On)
    return ic


def icon(name: str, theme: Theme, color: "str | None" = None, size: int = 18, stroke: float = 1.75) -> QIcon:
    return _icon_cached(name, color or theme.text, theme.faint, theme.accent, size, stroke, _screen_dprs())


def icon_size(size: int = 18) -> QSize:
    return QSize(size, size)


# --------------------------------------------------------------------------
# Ikona aplikacji
# --------------------------------------------------------------------------

def _page_path(x: float, y: float, w: float = 92, h: float = 126, f: float = 28, r: float = 10) -> str:
    return (f"M{x + r},{y} H{x + w - f} L{x + w},{y + f} V{y + h - r} "
            f"A{r},{r} 0 0 1 {x + w - r},{y + h} H{x + r} A{r},{r} 0 0 1 {x},{y + h - r} "
            f"V{y + r} A{r},{r} 0 0 1 {x + r},{y} Z")


def _fold_path(x: float, y: float, w: float = 92, f: float = 28) -> str:
    return f"M{x + w - f},{y} V{y + f - 8} A8,8 0 0 0 {x + w - f + 8},{y + f} H{x + w} Z"


def app_icon_svg() -> bytes:
    fx, fy = 64, 51     # przednia kartka
    bx, by = 100, 79    # tylna kartka
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="256" height="256" viewBox="0 0 256 256">
  <defs>
    <linearGradient id="tile" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#93B1D3"/>
      <stop offset="1" stop-color="#5C80AA"/>
    </linearGradient>
  </defs>
  <rect x="12" y="12" width="232" height="232" rx="58" fill="url(#tile)"/>
  <path d="{_page_path(bx + 4, by + 6)}" fill="#2C4A6E" fill-opacity="0.18"/>
  <path d="{_page_path(bx, by)}" fill="#E8EEF5"/>
  <path d="{_fold_path(bx, by)}" fill="#C8D5E5"/>
  <path d="{_page_path(fx + 4, fy + 6)}" fill="#2C4A6E" fill-opacity="0.20"/>
  <path d="{_page_path(fx, fy)}" fill="#FFFFFF"/>
  <path d="{_fold_path(fx, fy)}" fill="#D9E3EE"/>
  <path d="M96,88 V50 A8,8 0 0 1 112,50 V96 A14,14 0 0 1 84,96 V58"
        fill="none" stroke="#89BCA1" stroke-width="7.5" stroke-linecap="round" stroke-linejoin="round"/>
</svg>"""
    return svg.encode("utf-8")


@lru_cache(maxsize=16)
def app_icon_pixmap(size: int, dpr: float = 1.0) -> QPixmap:
    return render_svg(app_icon_svg(), size, size, dpr)


def app_icon() -> QIcon:
    ic = QIcon()
    for s in (16, 20, 24, 32, 40, 48, 64, 128, 256):
        ic.addPixmap(app_icon_pixmap(s))
    return ic


# --------------------------------------------------------------------------
# Ilustracja pustego stanu
# --------------------------------------------------------------------------

def _sparkle(cx: float, cy: float, r: float, color: str) -> str:
    k = r * 0.28
    return (f'<path d="M{cx},{cy - r} C{cx + k * 0.4},{cy - k} {cx + k},{cy - k * 0.4} {cx + r},{cy} '
            f'C{cx + k},{cy + k * 0.4} {cx + k * 0.4},{cy + k} {cx},{cy + r} '
            f'C{cx - k * 0.4},{cy + k} {cx - k},{cy + k * 0.4} {cx - r},{cy} '
            f'C{cx - k},{cy - k * 0.4} {cx - k * 0.4},{cy - k} {cx},{cy - r} Z" fill="{color}"/>')


def empty_illustration_svg(t: Theme) -> bytes:
    page = t.surface
    page_line = t.border
    blob = t.accent_soft
    mist = "#34404D" if t.dark else "#DCE6F0"
    sand = "#4A4136" if t.dark else "#EBDCC6"
    sand_dot = "#8A7860" if t.dark else "#E2C9A6"
    clip = t.sage
    stroke = t.border_strong
    accent = t.accent

    def pg(x, y, w, h, fill, rot=0.0, cx=None, cy=None, fold=True, lines=True):
        cx = x + w / 2 if cx is None else cx
        cy = y + h / 2 if cy is None else cy
        f = 16
        r = 6
        d = (f"M{x + r},{y} H{x + w - f} L{x + w},{y + f} V{y + h - r} A{r},{r} 0 0 1 {x + w - r},{y + h} "
             f"H{x + r} A{r},{r} 0 0 1 {x},{y + h - r} V{y + r} A{r},{r} 0 0 1 {x + r},{y} Z")
        out = [f'<g transform="rotate({rot} {cx} {cy})">',
               f'<path d="{d}" transform="translate(3 5)" fill="#000000" fill-opacity="{0.22 if t.dark else 0.06}"/>',
               f'<path d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="1"/>']
        if fold:
            out.append(f'<path d="M{x + w - f},{y} V{y + f - 5} A5,5 0 0 0 {x + w - f + 5},{y + f} H{x + w} Z" '
                       f'fill="{mist}" stroke="{stroke}" stroke-width="1" stroke-linejoin="round"/>')
        if lines:
            ly = y + 26
            for i, frac in enumerate((0.62, 0.74, 0.56, 0.70, 0.44)):
                if ly > y + h - 14:
                    break
                out.append(f'<rect x="{x + 12}" y="{ly}" width="{(w - 24) * frac:.1f}" height="4" rx="2" '
                           f'fill="{page_line}"/>')
                ly += 12
        out.append("</g>")
        return "\n".join(out)

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="360" height="240" viewBox="0 0 360 240">
  <ellipse cx="186" cy="132" rx="150" ry="92" fill="{blob}" fill-opacity="0.75"/>
  {pg(214, 70, 88, 116, sand, rot=9, fold=False, lines=False)}
  {pg(202, 74, 88, 116, mist, rot=3.5, fold=False, lines=False)}
  {pg(188, 80, 88, 116, page, rot=-2)}
  <path d="M206,96 V66 A7,7 0 0 1 220,66 V104 A12,12 0 0 1 196,104 V72"
        fill="none" stroke="{clip}" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"
        transform="rotate(-2 232 138)"/>
  {pg(58, 36, 64, 84, page, rot=-14)}
  <path d="M128,74 C152,60 172,72 180,96" fill="none" stroke="{accent}" stroke-width="2.2"
        stroke-linecap="round" stroke-dasharray="1 7"/>
  <path d="M174,90 L181,98 L184,88" fill="none" stroke="{accent}" stroke-width="2.2"
        stroke-linecap="round" stroke-linejoin="round"/>
  {_sparkle(150, 40, 9, t.sage)}
  {_sparkle(318, 86, 7, accent)}
  {_sparkle(104, 176, 8, accent)}
  {_sparkle(322, 196, 6, sand_dot)}
  <circle cx="64" cy="150" r="3" fill="{t.sage}" fill-opacity="0.8"/>
  <circle cx="300" cy="44" r="3.5" fill="{sand_dot}"/>
  <circle cx="140" cy="208" r="2.5" fill="{t.sage}"/>
  <circle cx="44" cy="96" r="2" fill="{accent}" fill-opacity="0.7"/>
</svg>"""
    return svg.encode("utf-8")


def empty_illustration(t: Theme, width: int, dpr: float) -> QPixmap:
    h = int(width * 240 / 360)
    return render_svg(empty_illustration_svg(t), width, h, dpr)
