"""Motywy kolorystyczne (jasny / ciemny) i arkusz stylów Qt."""
from __future__ import annotations

import os
import tempfile
from dataclasses import dataclass

from PySide6.QtGui import QColor, QPalette

from . import APP_ID


@dataclass(frozen=True)
class Theme:
    name: str
    dark: bool
    bg: str            # tło okna
    panel: str         # tło paneli
    surface: str       # karty, pola
    surface2: str      # przyciski drugorzędne
    hover: str
    pressed: str
    border: str
    border_strong: str
    text: str
    muted: str         # tekst pomocniczy (kontrast ≥ 4,5:1)
    faint: str         # tylko elementy nieaktywne / dekoracyjne
    placeholder: str
    accent: str
    accent_hover: str
    accent_pressed: str
    accent_soft: str
    accent_text: str   # tekst na akcencie
    accent_ink: str    # tekst w kolorze akcentu na jasnym tle akcentu (plakietki)
    sage: str
    sage_soft: str
    sage_text: str
    warn: str
    danger: str
    danger_soft: str
    shadow: str        # kolor cienia (rgba)
    page_bg: str       # tło za stroną w podglądzie
    scroll: str
    scroll_hover: str
    drop: str          # znacznik wstawiania przy przeciąganiu
    toast_bg: str
    toast_text: str
    toast_ok: str
    toast_warn: str
    toast_error: str
    toast_info: str


LIGHT = Theme(
    name="light", dark=False,
    bg="#F3F1EC", panel="#FAF9F6", surface="#FFFFFF", surface2="#F4F2EE",
    hover="#ECE9E3", pressed="#E3DFD8", border="#E4E0D8", border_strong="#D3CEC4",
    text="#2E3338", muted="#666D75", faint="#A3A8AE", placeholder="#8A9097",
    accent="#52769F", accent_hover="#4A6D95", accent_pressed="#42648A",
    accent_soft="#E2EAF3", accent_text="#FFFFFF", accent_ink="#46698F",
    sage="#7FAE96", sage_soft="#E1EEE7", sage_text="#41705A",
    warn="#C98A4B",
    danger="#A0503F", danger_soft="#F6E4E0",
    shadow="rgba(60, 52, 40, 0.10)", page_bg="#ECE9E3",
    scroll="#D6D1C8", scroll_hover="#C2BCB1",
    drop="#52769F",
    toast_bg="#2E3338", toast_text="#F3F1EC",
    toast_ok="#8DC3A6", toast_warn="#E5B083", toast_error="#E59A8A", toast_info="#A9C3E2",
)

DARK = Theme(
    name="dark", dark=True,
    bg="#1C1F23", panel="#22262B", surface="#2A2F35", surface2="#2D3238",
    hover="#343A41", pressed="#3C434B", border="#353B42", border_strong="#444B53",
    text="#E4E6E8", muted="#9AA1A8", faint="#6E757C", placeholder="#7C838A",
    accent="#86A6CC", accent_hover="#93B1D4", accent_pressed="#7898BF",
    accent_soft="#2E3A48", accent_text="#14181C", accent_ink="#A9C3E2",
    sage="#8DBBA3", sage_soft="#28372F", sage_text="#A3D0B8",
    warn="#E0A86F",
    danger="#D9897A", danger_soft="#3D2B28",
    shadow="rgba(0, 0, 0, 0.35)", page_bg="#181B1E",
    scroll="#40474F", scroll_hover="#4E565F",
    drop="#93B1D4",
    toast_bg="#343A41", toast_text="#E4E6E8",
    toast_ok="#8DBBA3", toast_warn="#E0A86F", toast_error="#D9897A", toast_info="#93B1D4",
)

# Pastelowe kolory oznaczające pliki źródłowe
SOURCE_COLORS_LIGHT = ["#8FB0D6", "#93C4A7", "#E5B083", "#BFA6D9", "#E49CA6", "#D2C27A", "#86C3C3", "#B9A58E"]
SOURCE_COLORS_DARK = ["#7E9FC6", "#82B396", "#D29F72", "#AE95C8", "#D38B95", "#C1B169", "#75B2B2", "#A8947D"]


def source_color(theme: Theme, index: int) -> QColor:
    pal = SOURCE_COLORS_DARK if theme.dark else SOURCE_COLORS_LIGHT
    return QColor(pal[index % len(pal)])


def qcolor(spec: str) -> QColor:
    spec = spec.strip()
    if spec.startswith("rgba"):
        nums = [float(x) for x in spec[spec.index("(") + 1: spec.index(")")].split(",")]
        c = QColor(int(nums[0]), int(nums[1]), int(nums[2]))
        c.setAlphaF(nums[3])
        return c
    return QColor(spec)


def build_palette(t: Theme) -> QPalette:
    p = QPalette()
    roles = {
        QPalette.Window: t.bg, QPalette.WindowText: t.text, QPalette.Base: t.surface,
        QPalette.AlternateBase: t.surface2, QPalette.ToolTipBase: t.surface, QPalette.ToolTipText: t.text,
        QPalette.Text: t.text, QPalette.Button: t.surface2, QPalette.ButtonText: t.text,
        QPalette.BrightText: t.accent_text, QPalette.Highlight: t.accent, QPalette.HighlightedText: t.accent_text,
        QPalette.Link: t.accent, QPalette.PlaceholderText: t.placeholder, QPalette.Mid: t.border,
        QPalette.Midlight: t.hover, QPalette.Dark: t.border_strong, QPalette.Shadow: t.border_strong,
        QPalette.Light: t.surface,
    }
    for role, col in roles.items():
        p.setColor(role, QColor(col))
    for role in (QPalette.WindowText, QPalette.Text, QPalette.ButtonText):
        p.setColor(QPalette.Disabled, role, QColor(t.faint))
    return p


# --------------------------------------------------------------------------
# Drobne grafiki SVG używane w arkuszu stylów (strzałki, haczyk pola wyboru)
# --------------------------------------------------------------------------

_SVG = {
    "check": '<path d="M20 6 9 17l-5-5"/>',
    "chevron-down": '<path d="m6 9 6 6 6-6"/>',
    "chevron-up": '<path d="m18 15-6-6-6 6"/>',
}


def qss_assets(t: Theme) -> dict[str, str]:
    """Zapisuje potrzebne pliki SVG do katalogu tymczasowego i zwraca ścieżki (z ukośnikami)."""
    base = os.path.join(tempfile.gettempdir(), APP_ID, "qss")
    os.makedirs(base, exist_ok=True)
    out = {}
    specs = {
        "check": (t.accent_text, 3.0),
        "chevron-down": (t.muted, 2.2),
        "chevron-up": (t.muted, 2.2),
        "chevron-down-disabled": (t.faint, 2.2),
    }
    for name, (color, width) in specs.items():
        shape = _SVG[name.replace("-disabled", "")]
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" '
               f'stroke="{color}" stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round">{shape}</svg>')
        path = os.path.join(base, f"{t.name}-{name}.svg")
        try:
            if not os.path.exists(path) or open(path, encoding="utf-8").read() != svg:
                with open(path, "w", encoding="utf-8") as fh:
                    fh.write(svg)
        except OSError:
            pass
        out[name] = path.replace("\\", "/")
    return out


def build_qss(t: Theme) -> str:
    # QToolButton#LangButton – przełącznik języka w nagłówku: ikona + kod języka, bez strzałki menu
    a = qss_assets(t)
    return f"""
* {{
    outline: none;
}}
QWidget {{
    color: {t.text};
}}
QMainWindow, QDialog {{
    background: {t.bg};
}}
QWidget#Central {{
    background: {t.bg};
}}
QFrame#Header {{
    background: {t.panel};
    border-bottom: 1px solid {t.border};
}}
QLabel#AppTitle {{
    font-size: 12.5pt;
    font-weight: 600;
    color: {t.text};
}}
QLabel#AppSubtitle {{
    color: {t.muted};
    font-size: 9pt;
}}
QFrame#Panel {{
    background: {t.panel};
    border: 1px solid {t.border};
    border-radius: 14px;
}}
QLabel#PanelTitle {{
    font-size: 10.5pt;
    font-weight: 600;
}}
QLabel#HeroTitle {{
    font-size: 14pt;
    font-weight: 600;
}}
QLabel#DialogTitle {{
    font-size: 13pt;
    font-weight: 600;
}}
QLabel#SectionLabel {{
    color: {t.muted};
    font-size: 8.5pt;
    font-weight: 600;
    letter-spacing: 0.6px;
}}
QLabel#Muted {{
    color: {t.muted};
}}
QLabel#Hint {{
    color: {t.muted};
    font-size: 8.5pt;
}}
QLabel#Faint {{
    color: {t.faint};
}}
QLabel#ErrorText {{
    color: {t.danger};
    font-size: 8.5pt;
}}
QCheckBox#SmallCheck {{
    font-size: 9pt;
}}
QLabel#Badge {{
    background: {t.accent_soft};
    color: {t.accent_ink};
    border-radius: 9px;
    padding: 1px 8px;
    font-size: 8.5pt;
    font-weight: 600;
}}
QLabel#UsePill {{
    background: {t.sage_soft};
    color: {t.sage_text};
    border-radius: 9px;
    padding: 1px 8px;
    font-size: 8.5pt;
    font-weight: 600;
}}
QLabel#StdBadge {{
    background: transparent;
    color: {t.muted};
    border: 1px solid {t.border_strong};
    border-radius: 7px;
    padding: 0px 5px;
    font-size: 7.5pt;
    font-weight: 600;
}}
QFrame#Divider {{
    background: {t.border};
    max-height: 1px;
    min-height: 1px;
    border: none;
}}
QFrame#VDivider {{
    background: {t.border};
    max-width: 1px;
    min-width: 1px;
    border: none;
}}

/* ---------- przyciski ---------- */
QPushButton {{
    background: {t.surface2};
    border: 1px solid {t.border};
    border-radius: 9px;
    padding: 6px 14px;
    color: {t.text};
    min-height: 20px;
}}
QPushButton:hover {{
    background: {t.hover};
    border-color: {t.border_strong};
}}
QPushButton:pressed {{
    background: {t.pressed};
}}
QPushButton:focus {{
    border: 1px solid {t.accent};
}}
QPushButton:disabled {{
    color: {t.faint};
    background: {t.surface2};
    border-color: {t.border};
}}
QPushButton[primary="true"] {{
    background: {t.accent};
    border: 1px solid {t.accent};
    color: {t.accent_text};
    font-weight: 600;
}}
QPushButton[primary="true"]:hover {{
    background: {t.accent_hover};
    border-color: {t.accent_hover};
}}
QPushButton[primary="true"]:pressed {{
    background: {t.accent_pressed};
}}
QPushButton[primary="true"]:focus {{
    border: 2px solid {t.text};
}}
QPushButton[primary="true"]:disabled {{
    background: {t.accent_soft};
    border-color: {t.accent_soft};
    color: {t.faint};
}}
QPushButton[soft="true"] {{
    background: {t.accent_soft};
    border: 1px solid transparent;
    color: {t.accent_ink};
    font-weight: 600;
}}
QPushButton[soft="true"]:hover {{
    border-color: {t.accent};
}}
QPushButton[soft="true"]:focus {{
    border-color: {t.accent};
}}
QPushButton[soft="true"]:disabled {{
    background: {t.surface2};
    color: {t.faint};
}}
QToolButton {{
    background: transparent;
    border: 1px solid transparent;
    border-radius: 8px;
    padding: 5px;
    color: {t.text};
}}
QToolButton:hover {{
    background: {t.hover};
}}
QToolButton:pressed {{
    background: {t.pressed};
}}
QToolButton:focus {{
    border: 1px solid {t.accent};
}}
QToolButton:checked {{
    background: {t.accent_soft};
    color: {t.accent_ink};
}}
QToolButton:disabled {{
    color: {t.faint};
}}
QToolButton::menu-indicator {{
    image: none;
    width: 0px;
}}
QToolButton#EditTool {{
    padding: 5px 8px 4px 8px;
    font-size: 8.5pt;
    min-width: 46px;
}}
QToolButton#EditTool::menu-indicator {{
    image: none;
    width: 0px;
}}
QPushButton#Segment {{
    padding: 5px 10px;
    font-weight: 600;
    color: {t.muted};
    background: transparent;
}}
QPushButton#Segment:checked {{
    background: {t.accent_soft};
    border-color: {t.accent};
    color: {t.accent_ink};
}}
QPushButton#PartButton:checked {{
    background: {t.accent_soft};
    border-color: {t.accent};
    color: {t.accent_ink};
}}
QToolButton#PlaceButton {{
    background: {t.surface};
    border: 1px solid {t.border_strong};
    border-radius: 6px;
}}
QToolButton#PlaceButton:checked {{
    background: {t.accent};
    border-color: {t.accent};
}}
QToolButton#SignatureButton {{
    background: #FFFFFF;
    border: 1px solid {t.border};
}}
QToolButton#SignatureButton:hover, QToolButton#SignatureButton:focus {{
    border-color: {t.accent};
}}
QToolButton#ColorButton {{
    background: {t.surface};
    border: 1px solid {t.border};
    padding: 4px 8px;
}}
QToolButton#ColorButton:hover {{
    border-color: {t.border_strong};
}}
QToolButton#ColorButton:focus {{
    border-color: {t.accent};
}}
QToolButton#LangButton {{
    padding: 5px 7px 5px 5px;
    font-size: 8.5pt;
    font-weight: 600;
    color: {t.text};
}}
QToolButton#LangButton:disabled {{
    color: {t.faint};
}}
QToolButton#LangButton::menu-indicator {{
    image: none;
    width: 0px;
    height: 0px;
    border: none;
}}

/* ---------- listy ---------- */
QListView, QListWidget {{
    background: transparent;
    border: none;
}}
QListWidget#FileList::item {{
    border: none;
    padding: 0px;
    margin: 0px;
}}
QListWidget#FileList::item:selected {{
    background: transparent;
}}

/* ---------- pola ---------- */
QLineEdit, QSpinBox, QComboBox, QPlainTextEdit {{
    background: {t.surface};
    border: 1px solid {t.border};
    border-radius: 8px;
    padding: 5px 9px;
    selection-background-color: {t.accent};
    selection-color: {t.accent_text};
    min-height: 20px;
}}
QLineEdit:hover, QSpinBox:hover, QComboBox:hover, QPlainTextEdit:hover {{
    border-color: {t.border_strong};
}}
QLineEdit:focus, QSpinBox:focus, QComboBox:focus, QPlainTextEdit:focus {{
    border-color: {t.accent};
}}
QLineEdit:disabled, QSpinBox:disabled, QComboBox:disabled {{
    color: {t.faint};
    background: {t.surface2};
}}
QLineEdit#FieldEntry, QComboBox#FieldEntry, QPlainTextEdit#FieldEntry, QListWidget#FieldEntry {{
    background: #FFFFFF;
    color: #000000;
    border: 2px solid #3B73B9;
    border-radius: 2px;
    padding: 0px 2px;
    min-height: 0px;
    selection-background-color: #3B73B9;
    selection-color: #FFFFFF;
}}
QLineEdit[error="true"] {{
    border-color: {t.danger};
    background: {t.danger_soft};
}}
QSpinBox {{
    padding-right: 26px;
}}
QSpinBox::up-button, QSpinBox::down-button {{
    subcontrol-origin: border;
    width: 22px;
    border: none;
    background: transparent;
    margin-right: 3px;
}}
QSpinBox::up-button {{
    subcontrol-position: top right;
    margin-top: 3px;
}}
QSpinBox::down-button {{
    subcontrol-position: bottom right;
    margin-bottom: 3px;
}}
QSpinBox::up-button:hover, QSpinBox::down-button:hover {{
    background: {t.hover};
    border-radius: 4px;
}}
QSpinBox::up-arrow {{
    image: url("{a['chevron-up']}");
    width: 12px;
    height: 12px;
}}
QSpinBox::down-arrow {{
    image: url("{a['chevron-down']}");
    width: 12px;
    height: 12px;
}}
QComboBox {{
    padding-right: 28px;
}}
QComboBox::drop-down {{
    subcontrol-origin: padding;
    subcontrol-position: center right;
    border: none;
    width: 24px;
}}
QComboBox::down-arrow {{
    image: url("{a['chevron-down']}");
    width: 14px;
    height: 14px;
}}
QComboBox::down-arrow:disabled {{
    image: url("{a['chevron-down-disabled']}");
}}
QComboBox QAbstractItemView {{
    background: {t.surface};
    border: 1px solid {t.border};
    selection-background-color: {t.accent_soft};
    selection-color: {t.text};
    padding: 4px;
    outline: none;
}}
QCheckBox, QRadioButton {{
    spacing: 8px;
    background: transparent;
}}
QCheckBox::indicator, QRadioButton::indicator {{
    width: 16px;
    height: 16px;
    background: {t.surface};
    border: 1.5px solid {t.border_strong};
}}
QCheckBox::indicator {{
    border-radius: 5px;
}}
QRadioButton::indicator {{
    border-radius: 9px;
}}
QCheckBox::indicator:hover, QRadioButton::indicator:hover, QCheckBox::indicator:focus, QRadioButton::indicator:focus {{
    border-color: {t.accent};
}}
QCheckBox::indicator:checked {{
    background: {t.accent};
    border-color: {t.accent};
    image: url("{a['check']}");
}}
QCheckBox::indicator:checked:focus, QRadioButton::indicator:checked:focus {{
    border: 2px solid {t.text};
}}
QRadioButton::indicator:checked {{
    border-color: {t.accent};
    background: qradialgradient(cx:0.5, cy:0.5, radius:0.5, fx:0.5, fy:0.5,
                                stop:0 {t.accent}, stop:0.45 {t.accent}, stop:0.55 {t.surface}, stop:1 {t.surface});
}}
QCheckBox::indicator:disabled, QRadioButton::indicator:disabled {{
    background: {t.surface2};
    border-color: {t.border};
}}
QRadioButton:disabled, QCheckBox:disabled {{
    color: {t.faint};
}}

/* ---------- suwaki ---------- */
QSlider:horizontal {{
    min-height: 20px;
}}
QSlider::groove:horizontal {{
    height: 4px;
    background: {t.border};
    border-radius: 2px;
}}
QSlider::sub-page:horizontal {{
    background: {t.accent};
    border-radius: 2px;
}}
QSlider::handle:horizontal {{
    background: {t.surface};
    border: 2px solid {t.accent};
    width: 10px;
    margin: -5px 0;                 /* wysokość = rowek 4 + 2 × 5 = 14, tyle co szerokość z obwódką: koło */
    border-radius: 7px;
}}
QSlider::handle:horizontal:hover, QSlider::handle:horizontal:focus {{
    background: {t.accent_soft};
}}

/* ---------- paski przewijania ---------- */
QScrollBar:vertical {{
    background: transparent;
    width: 10px;
    margin: 2px;
}}
QScrollBar:horizontal {{
    background: transparent;
    height: 10px;
    margin: 2px;
}}
QScrollBar::handle:vertical {{
    background: {t.scroll};
    border-radius: 3px;
    min-height: 32px;
}}
QScrollBar::handle:horizontal {{
    background: {t.scroll};
    border-radius: 3px;
    min-width: 32px;
}}
QScrollBar::handle:hover {{
    background: {t.scroll_hover};
}}
QScrollBar::add-line, QScrollBar::sub-line {{
    width: 0px;
    height: 0px;
}}
QScrollBar::add-page, QScrollBar::sub-page {{
    background: transparent;
}}
QAbstractScrollArea::corner {{
    background: transparent;
    border: none;
}}

/* ---------- inne ---------- */
QSplitter::handle {{
    background: transparent;
}}
QToolTip {{
    background: {t.surface};
    color: {t.text};
    border: 1px solid {t.border_strong};
    border-radius: 6px;
    padding: 5px 8px;
}}
QFrame#LanguagePopup {{
    background: {t.surface};
    border: 1px solid {t.border_strong};
}}
QListWidget#CertList, QLabel#CertEmpty {{
    background: {t.surface};
    border: 1px solid {t.border};
    border-radius: 8px;
    outline: none;
}}
QListWidget#CertList {{
    padding: 4px;
}}
QListWidget#CertList:focus {{
    border: 1px solid {t.accent};
}}
QLabel#CertEmpty {{
    color: {t.muted};
    padding: 10px 28px;
}}
QListWidget#LanguageList {{
    background: transparent;
    border: none;
    outline: none;
}}
QMenu {{
    background: {t.surface};
    border: 1px solid {t.border};
    border-radius: 10px;
    padding: 6px;
}}
QMenu::item {{
    padding: 6px 26px 6px 12px;
    border-radius: 6px;
    background: transparent;
}}
QMenu::item:selected {{
    background: {t.accent_soft};
    color: {t.text};
}}
QMenu::item:disabled {{
    color: {t.faint};
}}
QMenu::separator {{
    height: 1px;
    background: {t.border};
    margin: 5px 8px;
}}
QMenu::icon {{
    padding-left: 8px;
}}
QProgressBar {{
    background: {t.border};
    border: none;
    border-radius: 4px;
    height: 8px;
    text-align: center;
    font-size: 1px;
    color: transparent;
}}
QProgressBar::chunk {{
    background: {t.accent};
    border-radius: 4px;
}}
QStatusBar {{
    background: {t.bg};
    color: {t.muted};
    border: none;
}}
QStatusBar QLabel {{
    color: {t.muted};
    font-size: 9pt;
}}
QFrame#Toast {{
    background: {t.toast_bg};
    border: 1px solid {t.border_strong if t.dark else t.toast_bg};
    border-radius: 12px;
}}
QLabel#ToastText {{
    color: {t.toast_text};
}}
QFrame#Toast QToolButton {{
    border-radius: 8px;
    padding: 4px;
}}
QFrame#Toast QToolButton:hover {{
    background: rgba(255, 255, 255, 0.14);
}}
QFrame#Toast QToolButton:pressed {{
    background: rgba(255, 255, 255, 0.22);
}}
QToolButton#CardButton:hover, QToolButton#CardRemove:hover {{
    background: {t.surface};
    border: 1px solid {t.border};
}}
QToolButton#CardRemove:hover {{
    background: {t.danger_soft};
}}
QPushButton#ToastButton {{
    background: transparent;
    border: none;
    color: {t.toast_info};
    font-weight: 600;
    padding: 4px 6px;
}}
QPushButton#ToastButton:hover {{
    text-decoration: underline;
}}
QFrame#UpdateBar {{
    background: {t.accent_soft};
    border: 1px solid {t.border};
    border-radius: 12px;
}}
QLabel#UpdateText {{
    font-weight: 600;
}}
QPushButton#LinkButton {{
    background: transparent;
    border: none;
    color: {t.accent_ink};
    padding: 4px 2px;
    text-align: left;
}}
QPushButton#LinkButton:hover, QPushButton#LinkButton:focus {{
    text-decoration: underline;
}}
QFrame#OverlayCard {{
    background: {t.surface};
    border: 1px solid {t.border};
    border-radius: 16px;
}}
QFrame#ZoomBar {{
    background: {t.surface};
    border: 1px solid {t.border};
    border-radius: 11px;
}}
QLabel#ZoomLabel {{
    qproperty-alignment: AlignCenter;
    color: {t.text};
    font-weight: 600;
}}
QScrollArea {{
    background: transparent;
    border: none;
}}
QScrollArea > QWidget > QWidget {{
    background: transparent;
}}
QGraphicsView {{
    background: {t.page_bg};
    border: none;
}}
QLabel#KeyCap {{
    background: {t.surface2};
    border: 1px solid {t.border_strong};
    border-bottom-width: 2px;
    border-radius: 6px;
    padding: 2px 7px;
    font-size: 9pt;
    font-weight: 600;
}}
"""
