"""SVG → PDF: kształty, kolory, gradienty, maski, wzory, filtry i tekst; tekst zostaje tekstem, nic nie jest wczytywane
spoza pliku, pliki złośliwe i uszkodzone są odrzucane."""
import base64
import gzip
import io
import os
import socket
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
if sys.platform == "win32":
    os.environ.setdefault("QT_QPA_FONTDIR", os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "Fonts"))

import pymupdf as fitz
import pytest
from PIL import Image
from PySide6.QtWidgets import QApplication

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from spinacz import importers, pdfcore  # noqa: E402
from spinacz.importers import ConvertError, service, svg  # noqa: E402
from spinacz.importers import svgcss as css, svgpath as geo  # noqa: E402

R, G, B, W, K = (255, 0, 0), (0, 128, 0), (0, 0, 255), (255, 255, 255), (0, 0, 0)
NS = 'xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink"'
H = f'<svg {NS} width="100" height="100" viewBox="0 0 100 100">'


@pytest.fixture(scope="module", autouse=True)
def app():
    return QApplication.instance() or QApplication([])


def draw(text, head=H):
    """Dokument PDF z rysunku; uwagi w .notes."""
    data = text if isinstance(text, bytes) else ((head + text + "</svg>") if head else text).encode("utf-8")
    out = fitz.open()
    notes = svg.render(data, out)
    doc = fitz.open("pdf", out.tobytes(garbage=3, deflate=True))
    doc.notes = notes
    return doc


def points(doc, pts, tol=6):
    z = 100 / doc[0].rect.width
    pm = doc[0].get_pixmap(matrix=fitz.Matrix(z, z))
    for (x, y), want in pts:
        got = pm.pixel(x, y)
        assert all(abs(a - b) <= tol for a, b in zip(got, want)), f"{(x, y)}: {got}, ma być {want}"


# ---------------------------------------------------------------- rysunek

CASES = {
    "rect": ('<rect x="10" y="10" width="80" height="80" fill="red"/>', [((50, 50), R), ((5, 5), W)]),
    "style attr": ('<rect x="10" y="10" width="80" height="80" style="fill:#f00;stroke:none"/>', [((50, 50), R)]),
    "css class": ('<style>.a{fill:#00f} rect.b{fill:green}</style><rect class="a" width="50" height="100"/><rect class="b" x="50" width="50" height="100"/>', [((25, 50), B), ((75, 50), G)]),
    "css id/desc": ('<style type="text/css"><![CDATA[#x{fill:#00f} g .c{fill:red}]]></style><rect id="x" width="50" height="100"/><g><rect class="c" x="50" width="50" height="100"/></g>', [((25, 50), B), ((75, 50), R)]),
    "css :root/var": ('<style>:root{--c:#00f} rect{fill:var(--c)}</style><rect width="100" height="100"/>', [((50, 50), B)]),
    "css multi class": ('<style>.a{fill:red}.b{fill:blue}</style><rect class="a b" width="100" height="100"/>', [((50, 50), B)]),
    "css selector list": ('<style>.a,.b{fill:blue}</style><rect class="b" width="100" height="100"/>', [((50, 50), B)]),
    "lin gradient": ('<defs><linearGradient id="g"><stop offset="0" stop-color="red"/><stop offset="0.5" stop-color="red"/><stop offset="0.5" stop-color="blue"/><stop offset="1" stop-color="blue"/></linearGradient></defs><rect width="100" height="100" fill="url(#g)"/>', [((20, 50), R), ((80, 50), B)]),
    "gradient after use": ('<rect width="100" height="100" fill="url(#g)"/><defs><linearGradient id="g"><stop offset="0" stop-color="red"/><stop offset="1" stop-color="red"/></linearGradient></defs>', [((50, 50), R)]),
    "gradient href": ('<defs><linearGradient id="a"><stop offset="0" stop-color="red"/><stop offset="1" stop-color="red"/></linearGradient><linearGradient id="g" href="#a"/></defs><rect width="100" height="100" fill="url(#g)"/>', [((50, 50), R)]),
    "gradient xlink": ('<defs><linearGradient id="a"><stop offset="0" stop-color="red"/><stop offset="1" stop-color="red"/></linearGradient><linearGradient id="g" xlink:href="#a"/></defs><rect width="100" height="100" fill="url(#g)"/>', [((50, 50), R)]),
    "stop style": ('<defs><linearGradient id="g"><stop offset="0%" style="stop-color:#f00;stop-opacity:1"/><stop offset="100%" style="stop-color:#f00"/></linearGradient></defs><rect width="100" height="100" fill="url(#g)"/>', [((50, 50), R)]),
    "radial gradient": ('<defs><radialGradient id="g" cx="50%" cy="50%" r="50%"><stop offset="0.5" stop-color="red"/><stop offset="0.5" stop-color="blue"/></radialGradient></defs><rect width="100" height="100" fill="url(#g)"/>', [((50, 50), R), ((8, 50), B)]),
    "stop-opacity": ('<defs><linearGradient id="g"><stop offset="0" stop-color="red" stop-opacity=".5"/><stop offset="1" stop-color="red" stop-opacity=".5"/></linearGradient></defs><rect width="100" height="100" fill="url(#g)"/>', [((50, 50), (255, 128, 128))]),
    "opacity": ('<rect width="100" height="100" fill="red" opacity="0.5"/>', [((50, 50), (255, 128, 128))]),
    "fill-opacity": ('<rect width="100" height="100" fill="red" fill-opacity="0.5"/>', [((50, 50), (255, 128, 128))]),
    "group opacity": ('<g opacity="0.5"><rect width="100" height="100" fill="red"/><rect width="100" height="100" fill="blue"/></g>', [((50, 50), (128, 128, 255))]),
    "rgba": ('<rect width="100" height="100" fill="rgba(255,0,0,0.5)"/>', [((50, 50), (255, 128, 128))]),
    "#rrggbbaa": ('<rect width="100" height="100" fill="#ff000080"/>', [((50, 50), (255, 127, 127))]),
    "rgb %": ('<rect width="100" height="100" fill="rgb(100%,0%,0%)"/>', [((50, 50), R)]),
    "rgb spaces": ('<rect width="100" height="100" fill="rgb(255 0 0)"/>', [((50, 50), R)]),
    "hsl": ('<rect width="100" height="100" fill="hsl(0,100%,50%)"/>', [((50, 50), R)]),
    "currentColor": ('<g color="red"><rect width="100" height="100" fill="currentColor"/></g>', [((50, 50), R)]),
    "transparent": ('<rect width="100" height="100" fill="transparent"/>', [((50, 50), W)]),
    "clipPath": ('<defs><clipPath id="c"><circle cx="50" cy="50" r="30"/></clipPath></defs><rect width="100" height="100" fill="red" clip-path="url(#c)"/>', [((50, 50), R), ((5, 5), W)]),
    "clipPath group": ('<clipPath id="c"><rect x="0" width="50" height="100"/></clipPath><g clip-path="url(#c)"><rect width="100" height="100" fill="red"/></g>', [((25, 50), R), ((75, 50), W)]),
    "clipPath bbox": ('<clipPath id="c" clipPathUnits="objectBoundingBox"><rect width="0.5" height="1"/></clipPath><rect width="100" height="100" fill="red" clip-path="url(#c)"/>', [((25, 50), R), ((75, 50), W)]),
    "mask": ('<mask id="m"><rect width="50" height="100" fill="white"/></mask><rect width="100" height="100" fill="red" mask="url(#m)"/>', [((25, 50), R), ((75, 50), W)]),
    "mask userSpace": ('<mask id="m" maskUnits="userSpaceOnUse" x="0" y="0" width="100" height="100"><rect width="50" height="100" fill="white"/></mask><g mask="url(#m)"><rect width="100" height="100" fill="red"/></g>', [((25, 50), R), ((75, 50), W)]),
    "use": ('<defs><rect id="r" width="50" height="100" fill="red"/></defs><use href="#r" x="50"/>', [((75, 50), R), ((25, 50), W)]),
    "use xlink": ('<defs><rect id="r" width="50" height="100" fill="red"/></defs><use xlink:href="#r" x="50"/>', [((75, 50), R), ((25, 50), W)]),
    "symbol": ('<symbol id="s" viewBox="0 0 10 10"><rect width="10" height="10" fill="red"/></symbol><use href="#s" x="50" y="0" width="50" height="50"/>', [((75, 25), R), ((25, 25), W), ((75, 75), W)]),
    "nested svg": ('<svg x="50" y="50" width="50" height="50" viewBox="0 0 10 10"><rect width="10" height="10" fill="red"/></svg>', [((75, 75), R), ((25, 25), W)]),
    "switch": ('<switch><rect systemLanguage="xx" width="100" height="100" fill="blue"/><rect width="100" height="100" fill="red"/></switch>', [((50, 50), R)]),
    "pattern": ('<pattern id="p" width="10" height="10" patternUnits="userSpaceOnUse"><rect width="10" height="10" fill="red"/></pattern><rect width="100" height="100" fill="url(#p)"/>', [((50, 50), R)]),
    "marker": ('<marker id="m" markerWidth="6" markerHeight="6" refX="3" refY="3" markerUnits="userSpaceOnUse"><rect width="6" height="6" fill="red"/></marker><path d="M50 50L80 50" marker-start="url(#m)" stroke="none"/>', [((49, 50), R)]),
    "stroke dash": ('<line x1="0" y1="50" x2="100" y2="50" stroke="red" stroke-width="10" stroke-dasharray="20 20"/>', [((10, 50), R), ((30, 50), W)]),
    "vector-effect": ('<g transform="scale(10)"><line x1="0" y1="5" x2="10" y2="5" stroke="red" stroke-width="2" vector-effect="non-scaling-stroke"/></g>', [((50, 50), R), ((50, 56), W)]),
    "transform": ('<g transform="translate(50,0) rotate(0) scale(1,2)"><rect width="50" height="50" fill="red"/></g>', [((75, 90), R), ((25, 50), W)]),
    "transform-origin": ('<rect x="0" y="0" width="50" height="50" fill="red" transform="rotate(180)" transform-origin="50 50"/>', [((75, 75), R), ((25, 25), W)]),
    "evenodd": ('<path fill-rule="evenodd" fill="red" d="M0 0H100V100H0Z M25 25H75V75H25Z"/>', [((10, 10), R), ((50, 50), W)]),
    "arc": ('<path fill="red" d="M50 10A40 40 0 1 1 49.9 10Z"/>', [((50, 50), R)]),
    "arc compact": ('<path fill="red" d="M50 10a40 40 0 1150 80z"/>', [((88, 60), R)]),
    "display none": ('<rect width="100" height="100" fill="red" display="none"/><rect width="100" height="100" fill="red" visibility="hidden"/>', [((50, 50), W)]),
    "text": ('<text x="5" y="70" font-size="60" font-family="Arial" font-weight="bold" fill="red">III</text>', [((14, 50), R)]),
    "tspan": ('<text font-size="60" font-family="Arial" font-weight="bold" fill="red"><tspan x="5" y="70">I</tspan><tspan x="55" y="70" fill="blue">I</tspan></text>', [((14, 50), R), ((64, 50), B)]),
    "text-anchor": ('<text x="50" y="70" text-anchor="middle" font-size="60" font-family="Arial" font-weight="bold" fill="red">I</text>', [((50, 50), R)]),
    "text multi x": ('<text x="5 55" y="70" font-size="60" font-family="Arial" font-weight="bold" fill="red">II</text>', [((14, 50), R), ((64, 50), R)]),
    "text dy": ('<text x="5" y="10" font-size="60" font-family="Arial" font-weight="bold" fill="red"><tspan dy="60">I</tspan></text>', [((14, 50), R)]),
    "filter blur": ('<filter id="f"><feGaussianBlur stdDeviation="2"/></filter><rect x="20" y="20" width="60" height="60" fill="red" filter="url(#f)"/>', [((50, 50), R), ((2, 2), W)]),
    "filter flood": ('<filter id="f" x="0" y="0" width="1" height="1"><feFlood flood-color="blue"/></filter><rect width="100" height="100" fill="red" filter="url(#f)"/>', [((50, 50), B)]),
    "blend": ('<rect width="100" height="100" fill="red"/><rect width="100" height="100" fill="blue" style="mix-blend-mode:multiply"/>', [((50, 50), K)]),
    "image data": ('<image width="100" height="100" xlink:href="data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="/>', [((50, 50), (255, 129, 129))]),
    "image href": ('<image width="100" height="100" href="data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="/>', [((50, 50), (255, 129, 129))]),
    "units mm": ('<rect width="13.229mm" height="26.458mm" fill="red"/>', [((25, 50), R), ((75, 50), W)]),
    "percent": ('<rect width="50%" height="100%" fill="red"/>', [((25, 50), R), ((75, 50), W)]),
    "paint-order": ('<rect x="20" y="20" width="60" height="60" fill="red" stroke="blue" stroke-width="20" style="paint-order:stroke"/>', [((25, 50), R), ((15, 50), B)]),
    "a link": ('<a href="https://example.com"><rect width="100" height="100" fill="red"/></a>', [((50, 50), R)]),
    "foreignObject": ('<foreignObject width="100" height="100"><p xmlns="http://www.w3.org/1999/xhtml">x</p></foreignObject><rect width="100" height="100" fill="red"/>', [((50, 50), R)]),
    "stroke gradient": ('<linearGradient id="g"><stop offset="0" stop-color="red"/><stop offset="1" stop-color="red"/></linearGradient><path d="M0 50H100" stroke="url(#g)" stroke-width="20"/><path d="M0 10L100 20" stroke="url(#g)" stroke-width="5"/>', [((50, 15), R)]),
    "fill fallback": ('<rect width="100" height="100" fill="url(#brak) red"/>', [((50, 50), R)]),
    "!important": ('<style>rect{fill:red !important}</style><rect width="100" height="100" style="fill:blue"/>', [((50, 50), R)]),
    "icc-color": ('<rect width="100" height="100" fill="#ff0000 icc-color(x, 1, 0, 0, 0)"/>', [((50, 50), R)]),
    "pattern in group opacity": ('<pattern id="p" width="10" height="10" patternUnits="userSpaceOnUse"><rect width="10" height="10" fill="red"/></pattern><g opacity=".5"><rect width="100" height="100" fill="url(#p)"/></g>', [((50, 50), (255, 128, 128))]),
    "nested clip": ('<clipPath id="a"><rect width="50" height="100"/></clipPath><clipPath id="b" clip-path="url(#a)"><rect width="100" height="50"/></clipPath><rect width="100" height="100" fill="red" clip-path="url(#b)"/>', [((25, 25), R), ((75, 25), W), ((25, 75), W)]),
    "spread reflect": ('<linearGradient id="g" x2=".25" spreadMethod="reflect"><stop stop-color="red"/><stop offset=".5" stop-color="red"/><stop offset=".5" stop-color="blue"/><stop offset="1" stop-color="blue"/></linearGradient><rect width="100" height="100" fill="url(#g)"/>', [((5, 50), R), ((25, 50), B), ((50, 50), R), ((75, 50), B)]),
    "drop-shadow": ('<rect x="20" y="20" width="30" height="30" fill="red" style="filter:drop-shadow(40px 0 0 blue)"/>', [((35, 35), R), ((75, 35), B), ((5, 5), W)]),
    "filter functions": ('<g style="filter:grayscale(1)"><rect width="30" height="100" fill="#f00"/></g><rect x="30" width="30" height="100" fill="#f00" style="filter:invert(100%)"/><rect x="60" width="40" height="100" fill="#f00" style="filter:opacity(50%)"/>', [((15, 50), (54, 54, 54)), ((45, 50), (0, 255, 255)), ((80, 50), (255, 128, 128))]),
    "filter hue": ('<rect width="50" height="100" fill="#f00" style="filter:hue-rotate(120deg)"/><rect x="50" width="50" height="100" fill="#804020" style="filter:brightness(2)"/>', [((25, 50), (0, 113, 0)), ((75, 50), (255, 128, 64))]),
    "colour matrix": ('<filter id="f" x="0" y="0" width="1" height="1" color-interpolation-filters="sRGB"><feColorMatrix values="0 0 1 0 0 0 1 0 0 0 1 0 0 0 0 0 0 0 1 0"/></filter><rect width="100" height="100" fill="red" filter="url(#f)"/>', [((50, 50), B)]),
    "cmyk": ('<rect width="100" height="100" fill="device-cmyk(0 1 1 0)"/>', [((50, 50), R)]),
    "media print": ('<style>rect{fill:red}@media (max-width:1px){rect{fill:blue}}</style><rect width="100" height="100"/>', [((50, 50), R)]),
    "textPath": ('<path id="p" d="M5 70H95"/><text font-size="60" font-family="Arial" font-weight="bold" fill="red"><textPath href="#p">I</textPath></text>', [((14, 50), R)]),
    "superscript": ('<text x="5" y="90" font-size="50" font-family="Arial" font-weight="bold" fill="red">I<tspan baseline-shift="50%" fill="blue">I</tspan></text>', [((12, 80), R), ((26, 45), B)]),
    "data svg": ('<image width="100" height="100" href="data:image/svg+xml,%3Csvg xmlns=%22http://www.w3.org/2000/svg%22 viewBox=%220 0 1 1%22%3E%3Crect width=%221%22 height=%221%22 fill=%22red%22/%3E%3C/svg%3E"/>', [((50, 50), R)]),
}


CUTS = ('<clipPath id="c"><rect width="30" height="100"/><rect x="15" width="20" height="100"/></clipPath>'
        '<clipPath id="d"><rect width="100" height="50"/><circle cx="30" cy="30" r="20"/></clipPath>'
        '<mask id="m"><rect width="100" height="100" fill="#fff"/></mask><mask id="h"><rect width="100" height="100" fill="#808080"/></mask>'
        '<linearGradient id="g"><stop stop-color="red"/><stop offset="1" stop-color="red" stop-opacity=".99"/></linearGradient>')
BOX = '<rect width="100" height="100" fill="red"/>'
MASKS = {                                                     # kolejna maska nie może skasować poprzedniej
    "clip + mask": ('<rect width="100" height="100" fill="red" clip-path="url(#c)" mask="url(#m)"/>', [((20, 50), R), ((60, 50), W)]),
    "mask in clip": (f'<g clip-path="url(#c)"><g mask="url(#m)">{BOX}</g></g>', [((20, 50), R), ((60, 50), W)]),
    "clip in clip": (f'<g clip-path="url(#c)"><g clip-path="url(#d)">{BOX}</g></g>', [((20, 25), R), ((60, 25), W), ((20, 75), W)]),
    "moved clip in clip": (f'<g clip-path="url(#c)"><g transform="translate(20 10) scale(2)"><g clip-path="url(#d)">{BOX}</g></g></g>',
                           [((25, 50), R), ((10, 50), W), ((60, 50), W)]),
    "clip of clip": ('<clipPath id="e" clip-path="url(#c)"><rect width="100" height="50"/><rect x="5" width="10" height="100"/></clipPath>'
                     '<rect width="100" height="100" fill="red" clip-path="url(#e)"/>', [((25, 25), R), ((60, 25), W), ((25, 75), W), ((10, 75), R)]),
    "clip + gradient": ('<rect width="100" height="100" fill="url(#g)" clip-path="url(#c)"/>', [((20, 50), R), ((60, 50), W)]),
    "mask in mask": ('<g mask="url(#h)"><rect width="100" height="100" fill="red" mask="url(#h)"/></g>', [((50, 50), (255, 190, 190))]),
    "after mask": ('<rect width="30" height="100" fill="red" mask="url(#m)"/><rect x="60" width="30" height="100" fill="blue"/>',
                   [((15, 50), R), ((75, 50), B)]),
}


@pytest.mark.parametrize("name", MASKS)
def test_masks_add_up(name):
    body, pts = MASKS[name]
    points(draw(CUTS + body), pts, 8)


FAR = f'<svg {NS} width="100" height="100" viewBox="4500000 5500000 10 10">'
FAR_CASES = {                                                 # mapy: wartości większe, niż mieści liczba w PDF
    "shapes": ('<rect x="4500004" y="5500001" width=".4" height="5" fill="blue"/><rect x="4500002.5" y="5500001" width="1" height="5" fill="red"/>',
               [((42, 33), B), ((30, 33), R), ((37, 33), W), ((46, 33), W)]),
    "groups": ('<g transform="translate(4500000 5500000)"><g transform="scale(2)"><rect x="2" y="1" width=".2" height="2" fill="blue"/></g></g>',
               [((42, 33), B), ((46, 33), W)]),
    "clip": ('<clipPath id="k"><rect x="4500001" y="5500001" width="1" height="1"/></clipPath>'
             '<rect x="4500000" y="5500000" width="5" height="5" fill="red" clip-path="url(#k)"/>', [((15, 15), R), ((25, 25), W)]),
    "opacity": ('<g opacity=".5"><rect x="4500006" y="5500001" width=".4" height="1" fill="red"/>'
                '<rect x="4500006" y="5500001" width=".4" height="1" fill="blue"/></g>', [((62, 15), (128, 128, 255))]),
    "gradient": ('<linearGradient id="q" gradientUnits="userSpaceOnUse" x1="4500000" x2="4500010" y1="0" y2="0"><stop offset=".5" stop-color="red"/>'
                 '<stop offset=".5" stop-color="blue"/></linearGradient><rect x="4500000" y="5500000" width="10" height="10" fill="url(#q)"/>',
                 [((47, 33), R), ((53, 33), B)]),
    "pattern": ('<pattern id="q" patternUnits="userSpaceOnUse" x="4500000" y="5500000" width="2" height="2"><rect x="4500000" y="5500000" width="1" '
                'height="2" fill="red"/></pattern><rect x="4500000" y="5500000" width="10" height="10" fill="url(#q)"/>',
                [((5, 33), R), ((15, 33), W), ((25, 33), R)]),
    "filter": ('<filter id="f"><feOffset dx="1" dy="0"/></filter><rect x="4500001" y="5500001" width="2" height="2" fill="red" filter="url(#f)"/>',
               [((15, 20), W), ((25, 20), R)]),
}


@pytest.mark.parametrize("name", FAR_CASES)
def test_large_coordinates(name):
    body, pts = FAR_CASES[name]
    points(draw(body, FAR), pts, 8)


def test_text_at_large_coordinates():
    doc = draw('<text x="4500001" y="5500005" font-size="2" font-family="Arial">Tekst</text>', FAR)
    word = doc[0].get_text("words")[0]
    assert word[4] == "Tekst" and word[0] == pytest.approx(7.5, abs=.3)


def test_lines_are_not_filled():
    """Wypełnienie kreski bez pola – inne programy rysują je jako czarną linię."""
    body = '<line x1="0" y1="50" x2="100" y2="50" stroke="red" stroke-dasharray="5 20"/><path d="M0 70H100M5 5L9 9"/><polyline points="0,0 9,9 20,20"/>'
    doc = draw(body)
    assert not any(line in (b"f", b"f*", b"B", b"B*", b"b", b"b*") for line in doc[0].read_contents().split(b"\n"))
    points(doc, [((15, 50), W), ((50, 70), W)])
    assert b"\nf" in draw('<path d="M0 0L50 50Z M0 0H9V9Z"/>')[0].read_contents()


def test_css_like_in_browsers():
    """Niezrozumiała deklaracja nie kasuje wcześniejszej; draw.io zapisuje kolory jako light-dark()."""
    points(draw('<rect width="50" height="50" fill="#fff" stroke="#000" style="fill: light-dark(#00ff00, var(--x, #121212)); '
                'stroke: light-dark(rgb(0, 0, 255), rgb(1,2,3));" stroke-width="10"/>'
                '<rect x="60" width="30" height="30" style="fill:red;fill:nieznane(1)"/>'
                '<rect x="60" y="35" width="30" height="30" style="fill:oklch(62.8% 0.2577 29.23)"/>'
                '<rect x="60" y="70" width="30" height="30" fill="lab(54.29 80.8 69.89)"/>'
                '<rect y="60" width="30" height="30" style="fill:hwb(240 0% 0%)"/>'),
           [((25, 25), (0, 255, 0)), ((2, 25), B), ((75, 15), R), ((75, 50), R), ((75, 85), R), ((15, 75), B)], 8)


def test_filter_colour_space():
    """Filtry liczą w świetle liniowym, chyba że plik wskaże sRGB – tak jak przeglądarki."""
    grey = '<feColorMatrix type="saturate" values="0"/></filter>'
    half = "".join(f'<feFunc{c} type="linear" slope=".5"/>' for c in "RGB")
    area = 'x="0" y="0" width="1" height="1"'
    points(draw(f'<filter id="f" {area}>{grey}<rect width="30" height="30" fill="red" filter="url(#f)"/>'
                f'<filter id="h" {area}><feComponentTransfer>{half}</feComponentTransfer></filter><rect x="40" width="30" height="30" fill="#fff" filter="url(#h)"/>'
                f'<g style="color-interpolation-filters:sRGB"><filter id="s" {area}>{grey}</g><rect y="60" width="30" height="30" fill="red" filter="url(#s)"/>'),
           [((15, 15), (127, 127, 127)), ((55, 15), (188, 188, 188)), ((15, 75), (54, 54, 54))])


def test_filter_step_area():
    points(draw('<filter id="f" x="0" y="0" width="1" height="1"><feFlood flood-color="blue" x="0" y="0" width="30" height="100"/></filter>'
                '<rect width="100" height="100" fill="red" filter="url(#f)"/>'), [((15, 50), B), ((60, 50), W)])
    points(draw('<filter id="f" x="0" y="0" width="1" height="1" primitiveUnits="objectBoundingBox"><feFlood flood-color="blue" x=".5" y="0" width=".5" '
                'height="1"/></filter><rect x="20" width="60" height="100" fill="red" filter="url(#f)"/>'), [((30, 50), W), ((65, 50), B)])


def test_gradient_inside_filter():
    points(draw('<linearGradient id="q" gradientUnits="userSpaceOnUse" x1="20" x2="60"><stop offset=".5" stop-color="red"/><stop offset=".5" '
                'stop-color="blue"/></linearGradient><filter id="f"><feOffset dx="0" dy="10"/></filter>'
                '<rect x="20" y="20" width="40" height="40" fill="url(#q)" filter="url(#f)"/>'), [((30, 50), R), ((50, 50), B), ((30, 25), W)])


def test_masks_readable_by_every_program():
    """Maska obrazu zawsze w DeviceGray – z profilem obraz znika w innych programach."""
    b = io.BytesIO()
    Image.new("RGBA", (9, 9), (255, 0, 0, 128)).save(b, "PNG")
    png = base64.b64encode(b.getvalue()).decode()
    for body in ('<rect x="20" y="20" width="30" height="30" fill="red" style="filter:drop-shadow(4px 4px 2px #000)"/>',
                 f'<image width="100" height="100" href="data:image/png;base64,{png}"/>'):
        doc = draw(body)
        masks = [x for x in range(1, doc.xref_length()) if doc.xref_get_key(x, "SMask")[0] == "xref"
                 and doc.xref_get_key(x, "Subtype")[1] == "/Image"]
        assert masks
        for x in masks:
            assert doc.xref_get_key(int(doc.xref_get_key(x, "SMask")[1].split()[0]), "ColorSpace") == ("name", "/DeviceGray")


def test_16_bit_image_in_drawing():
    b = io.BytesIO()
    Image.new("I;16", (9, 9), 0x4000).save(b, "PNG")
    doc = draw(f'<image width="100" height="100" href="data:image/png;base64,{base64.b64encode(b.getvalue()).decode()}"/>')
    points(doc, [((50, 50), (64, 64, 64))])
    assert doc.notes == {"16bit"}


@pytest.mark.parametrize("body", [
    '<style>@font-face{font-family:Moja;src:url(data:font/woff2;base64,AA)}</style><text y="50" font-family="Moja">x</text>',
    '<text y="50" writing-mode="tb">x</text>',
    '<style>rect:nth-child(2){fill:red}</style><rect width="9" height="9"/>',
    '<rect width="9" height="9" style="clip-path:inset(5px)"/>',
])
def test_changed_look_is_announced(body):
    assert draw(body).notes == {"svg_partial"}


def test_no_needless_notes():
    assert draw('<style>rect:hover{fill:red}a:link{}@font-face{font-family:Inna;src:url(data:,)}</style><rect width="9" height="9"/>').notes == set()


@pytest.mark.parametrize("name", CASES)
def test_drawing(name):
    body, pts = CASES[name]
    doc = draw(body)
    assert doc.page_count == 1 and doc[0].rect[:] == (0, 0, 75, 75)
    points(doc, pts)
    assert doc.notes == ({"svg_partial"} if name == "foreignObject" else set())


def test_vectors_stay_vectors():
    """Przycięcia, maski, gradienty i wzory nie zamieniają się w obrazek."""
    for name in ("clipPath", "mask", "lin gradient", "stop-opacity", "pattern", "group opacity", "marker"):
        doc = draw(CASES[name][0])
        assert not doc[0].get_images(full=True), name


def test_filter_is_a_picture():
    assert draw(CASES["filter blur"][0])[0].get_images(full=True)


def test_unsupported_filter_draws_without_it():
    doc = draw('<filter id="f"><feTurbulence baseFrequency=".1"/></filter><rect width="100" height="100" fill="red" filter="url(#f)"/>')
    points(doc, [((50, 50), R)])
    assert doc.notes == {"svg_partial"}


def test_image_bytes_kept():
    """JPEG osadzony w SVG trafia do PDF bez ponownej kompresji."""
    import base64
    buf = io.BytesIO()
    Image.effect_noise((40, 30), 60).convert("RGB").save(buf, "JPEG", quality=70)
    doc = draw(f'<image width="80" height="60" href="data:image/jpeg;base64,{base64.b64encode(buf.getvalue()).decode()}"/>')
    xref = doc[0].get_images(full=True)[0][0]
    assert doc.xref_stream_raw(xref) == buf.getvalue()


def test_many_texts():
    """Ponad 100 napisów: słownik zasobów z ponad setką wpisów nie gubi się przy zapisie."""
    doc = draw("".join(f'<text x="{i % 10 * 10}" y="{i // 10 * 6 + 5}" font-size="3" fill="red">w{i}</text>' for i in range(150)))
    words = doc[0].get_text().split()
    assert sorted(words) == sorted(f"w{i}" for i in range(150))


# ---------------------------------------------------------------- tekst

def test_text_is_text():
    doc = draw('<text x="5" y="20" font-family="Arial" font-size="10">Zażółć gęślą jaźń</text>'
               '<text x="5" y="50" font-family="Times New Roman" font-size="10" fill="blue">Łódź &amp; “µ”</text>')
    assert "Zażółć gęślą jaźń" in doc[0].get_text() and "Łódź & “µ”" in doc[0].get_text()
    fonts = {f[3].split("+")[-1] for f in doc[0].get_fonts(full=True)}
    assert len(fonts) == 2
    for xref, *_ in doc[0].get_fonts(full=True):
        assert doc.extract_font(xref)[3], "font niedołączony"


def test_letter_spacing_and_text_length():
    def width(attrs):
        doc = draw(f'<text x="0" y="50" font-family="Arial" font-size="10" {attrs}>abcdef</text>')
        xs = [s["bbox"] for b in doc[0].get_text("dict")["blocks"] for ln in b["lines"] for s in ln["spans"]]
        return (max(b[2] for b in xs) - min(b[0] for b in xs)) / 0.75
    plain = width("")
    assert abs(width('letter-spacing="2"') - plain - 10) < 0.2             # bez odstępu po ostatniej literze
    assert abs(width('textLength="80"') - 80) < 0.5
    assert abs(width('textLength="80" lengthAdjust="spacingAndGlyphs"') - 80) < 0.5


def test_white_space():
    doc = draw('<text x="0" y="20" font-size="10">  a\n   b  </text><text x="0" y="60" font-size="10" xml:space="preserve">c    d</text>')
    boxes = {w[4]: w for w in doc[0].get_text("words")}
    assert boxes["a"][0] < 1                               # odstępy na początku pominięte
    assert boxes["b"][0] - boxes["a"][2] < 3 < 6 < boxes["d"][0] - boxes["c"][2]


def test_right_to_left_text():
    doc = draw('<text x="95" y="50" font-family="Arial" font-size="14" direction="rtl">שלום</text>')
    words = doc[0].get_text("words")
    assert words and all(w[2] <= 95 * 0.75 + 1 for w in words) and max(w[2] for w in words) > 65


def test_gradient_text_becomes_shapes():
    doc = draw('<linearGradient id="g"><stop stop-color="red"/></linearGradient>'
               '<text x="5" y="70" font-size="60" font-family="Arial" font-weight="bold" fill="url(#g)">III</text>')
    points(doc, [((14, 50), R)])


# ---------------------------------------------------------------- strona

@pytest.mark.parametrize("attrs, size", [
    ('width="100" height="50"', (75, 37.5)), ('width="210mm" height="297mm"', (595.28, 841.89)),
    ('width="8.5in" height="11in"', (612, 792)), ('width="200pt" height="100pt"', (200, 100)),
    ('width="10cm" height="2pc"', (283.46, 24)), ('viewBox="0 0 400 100"', (300, 75)),
    ('width="100" viewBox="0 0 400 100"', (75, 18.75)), ('width="100%" height="100%" viewBox="5 5 80 40"', (72, 36)),
    ('style="width:100px;height:60px"', (75, 45)), ('viewBox="0,0,96,96"', (72, 72)), ("", (72, 72)),                 # bez rozmiaru: strona wielkości rysunku
    ('width="0" height="0" viewBox="0 0 96 96"', (72, 72)), ('width="xyz" height="-4" viewBox="0 0 96 96"', (72, 72)),
])
def test_page_size(attrs, size):
    doc = draw('<rect width="10" height="10"/>', f"<svg {NS} {attrs}>")
    assert all(abs(a - b) < 0.1 for a, b in zip(doc[0].rect[2:], size)), doc[0].rect


def test_huge_and_tiny_pages():
    for side in ("1000000000", "0.0001", "1e300", "nan", "inf"):
        doc = draw('<rect width="10" height="10" fill="red"/>', f'<svg {NS} width="{side}" height="{side}" viewBox="0 0 10 10">')
        assert 1 <= doc[0].rect.width <= svg.MAX_PAGE and 1 <= doc[0].rect.height <= svg.MAX_PAGE
        points(doc, [((50, 50), R)])


def test_preserve_aspect_ratio():
    doc = draw('<rect width="100" height="100" fill="red"/>', f'<svg {NS} width="200" height="100" viewBox="0 0 100 100">')
    points(doc, [((50, 25), R), ((10, 25), W)])
    doc = draw('<rect width="100" height="100" fill="red"/>', f'<svg {NS} width="200" height="100" viewBox="0 0 100 100" preserveAspectRatio="none">')
    points(doc, [((10, 25), R)])


# ---------------------------------------------------------------- bezpieczeństwo

def test_nothing_is_read_from_outside(tmp_path, monkeypatch):
    """Odwołania do plików, sieci i zasobów sieciowych są pomijane, a użytkownik dostaje uwagę."""
    secret = tmp_path / "tajne.png"
    Image.new("RGB", (4, 4), R).save(secret)
    (tmp_path / "x.svg").write_text(H + '<rect id="r" width="100" height="100" fill="red"/></svg>', encoding="utf-8")
    uri = secret.as_uri()
    body = "".join(f'<image width="100" height="100" {a}="{h}"/>' for a in ("href", "xlink:href") for h in (
        uri, str(secret), "tajne.png", "file://serwer/udzial/a.png", r"\\serwer\udzial\a.png", "http://127.0.0.1:9/a.png",
        "//127.0.0.1/a.png", "data:image/svg+xml,%3Csvg xmlns=%22http://www.w3.org/2000/svg%22%3E%3Cimage width=%229%22 height=%229%22 href=%22" + uri + "%22/%3E%3C/svg%3E"))
    body += (f'<use href="{(tmp_path / "x.svg").as_uri()}#r"/><use href="x.svg#r"/>'
             f'<style>@import url("{uri}"); @font-face{{font-family:F;src:url({uri})}} rect{{fill:url({uri}#g)}}</style>'
             '<rect width="100" height="100" fill="url(http://127.0.0.1:9/a.svg#g)" filter="url(http://127.0.0.1:9/f.svg#f)"/>'
             f'<filter id="f"><feImage href="{uri}"/></filter><rect width="100" height="100" style="fill:none" filter="url(#f)"/>'
             '<script>throw 1</script><text x="1" y="9" font-family="F" font-size="5">tekst</text>')
    opened = []
    real_open = open

    def spy(file, *a, **kw):
        opened.append(str(file))
        return real_open(file, *a, **kw)
    monkeypatch.setattr("builtins.open", spy)
    monkeypatch.setattr(io, "open", spy)
    monkeypatch.setattr(Image, "open", lambda f, *a, _real=Image.open, **kw: _real(f, *a, **kw) if not isinstance(f, (str, os.PathLike)) else pytest.fail(f))
    monkeypatch.setattr(socket, "socket", lambda *a, **kw: pytest.fail("sieć"))
    monkeypatch.setattr(socket, "create_connection", lambda *a, **kw: pytest.fail("sieć"))
    monkeypatch.chdir(tmp_path)
    doc = draw(body)
    assert "svg_external" in doc.notes
    assert not [f for f in opened if "tajne" in f or "x.svg" in f or "serwer" in f]
    points(doc, [((50, 50), W)])                           # czerwień z pliku obok się nie pojawia
    assert "tekst" in doc[0].get_text()


@pytest.mark.parametrize("dtd", [
    '<!DOCTYPE svg [<!ENTITY x SYSTEM "file:///C:/Windows/win.ini">]>', '<!DOCTYPE svg [<!ENTITY x PUBLIC "a" "http://127.0.0.1:9/x">]>'])
def test_external_entities_are_never_read(dtd):
    try:
        text = draw((dtd + H + '<text x="5" y="20" font-size="10">a&x;b</text></svg>').encode())[0].get_text()
    except ConvertError as exc:
        assert exc.code == "damaged"
    else:
        assert text.split() in (["ab"], ["a", "b"])


def test_external_dtd_is_ignored():
    doc = draw(('<?xml version="1.0"?><!DOCTYPE svg PUBLIC "-//W3C//DTD SVG 1.1//EN" "http://127.0.0.1:9/svg11.dtd">' + H
                + '<rect width="100" height="100" fill="red"/></svg>').encode())
    points(doc, [((50, 50), R)])


def test_internal_entities_from_graphics_programs():
    doc = draw(('<!DOCTYPE svg [<!ENTITY st0 "fill:#FF0000;"><!ENTITY ns "http://www.w3.org/2000/svg">]>'
                '<svg xmlns="&ns;" width="100" height="100"><rect style="&st0;" width="100" height="100"/></svg>').encode())
    points(doc, [((50, 50), R)])


def test_entity_bomb():
    dtd = '<!DOCTYPE svg [<!ENTITY a0 "aaaaaaaaaaaaaaaaaaaa">' + "".join(
        f'<!ENTITY a{i} "{f"&a{i - 1};" * 20}">' for i in range(1, 10)) + "]>"
    t = time.perf_counter()
    with pytest.raises(ConvertError) as e:
        draw((dtd + H + "<text>&a9;</text></svg>").encode())
    assert e.value.code in ("damaged", "too_big") and time.perf_counter() - t < 10


def test_use_bombs():
    draw('<g id="a"><use href="#a"/><rect width="100" height="100" fill="red"/></g>')
    draw('<g id="a"><use href="#b"/></g><g id="b"><use href="#a"/></g>')
    t = time.perf_counter()
    with pytest.raises(ConvertError) as e:
        draw('<defs><rect id="u0" width="1" height="1"/>' + "".join(
            f'<g id="u{i}">' + f'<use href="#u{i - 1}"/>' * 10 + "</g>" for i in range(1, 10)) + '</defs><use href="#u9"/>')
    assert e.value.code == "too_big" and time.perf_counter() - t < 40


@pytest.mark.parametrize("body", [
    '<pattern id="p" width="10" height="10" patternUnits="userSpaceOnUse"><rect width="10" height="10" fill="url(#p)"/></pattern><rect width="100" height="100" fill="url(#p)"/>',
    '<mask id="m"><rect width="100" height="100" fill="white" mask="url(#m)"/></mask><rect width="100" height="100" mask="url(#m)"/>',
    '<clipPath id="c" clip-path="url(#c)"><rect width="100" height="100"/></clipPath><rect width="100" height="100" clip-path="url(#c)"/>',
    '<marker id="m" markerWidth="5" markerHeight="5"><path d="M0 0L5 5" marker-start="url(#m)" stroke="red"/></marker><path d="M0 0L50 50" marker-start="url(#m)" stroke="red"/>',
    '<linearGradient id="a" href="#b"/><linearGradient id="b" href="#a"/><rect width="100" height="100" fill="url(#a)"/>',
    '<filter id="f"><feImage href="#r"/></filter><rect id="r" width="100" height="100" filter="url(#f)"/>',
    '<style>rect{--a:var(--b);--b:var(--a);fill:var(--a)}</style><rect width="100" height="100"/>',
    '<symbol id="s"><use href="#s"/></symbol><use href="#s"/>',
])
def test_loops(body):
    t = time.perf_counter()
    draw(body)
    assert time.perf_counter() - t < 10


def test_depth():
    draw("<g>" * 5000 + '<rect width="1" height="1"/>' + "</g>" * 5000)
    try:
        draw("<g>" * 300_000 + "</g>" * 300_000)
    except ConvertError as exc:
        assert exc.code in ("damaged", "too_big", "memory")


@pytest.mark.parametrize("body", [
    '<path d="M0 0 L"/>', '<path d="M0 0 C 1 2 3"/>', '<path d="M 1e999 1e999 L nan 5"/>', '<path d=""/>', '<path d="Z"/>',
    '<path d="m10 10 a 0 0 0 0 0 5 5 a 1 1 0 2 9 1 1"/>', '<rect width="-5" height="10"/>', '<rect width="1e308" height="1e308" fill="none"/>',
    '<circle r="abc"/>', '<polygon points="1,2,3"/>', '<polyline points="x"/>', '<g transform="scale(0)"><rect width="5" height="5"/></g>',
    '<g transform="matrix(1 2 3)"><rect width="5" height="5"/></g>', '<g transform="rotate(1e99)"><rect width="5" height="5"/></g>',
    '<text font-size="0">a</text>', '<text font-size="1e9">a</text>', '<text x="1e30" y="5">a</text>', "<text/>", '<text rotate="x">a</text>',
    '<image width="10" height="10" href="data:image/png;base64,!!!!"/>', '<image width="10" height="10" href="data:;base64,"/>', "<image/>",
    '<use/>', '<use href="#"/>', '<use href="#brak"/>', '<style>@media{{{</style><rect width="5" height="5"/>', '<style>}}}a{b</style>',
    '<rect width="10" height="10" fill="rgb(,,)" stroke="#12" stroke-width="-1" stroke-dasharray="0 0"/>',
    '<rect width="10" height="10" stroke="red" stroke-dasharray="-1 2"/>', '<linearGradient id="g"/><rect width="5" height="5" fill="url(#g)"/>',
    '<radialGradient id="g" r="0"><stop stop-color="red"/></radialGradient><rect width="5" height="5" fill="url(#g)"/>',
    '<filter id="f" width="0" height="0"><feFlood/></filter><rect width="5" height="5" filter="url(#f)"/>',
    '<filter id="f"><feGaussianBlur stdDeviation="1e9"/></filter><rect width="5" height="5" filter="url(#f)"/>',
    '<pattern id="p" width="1e-9" height="1e-9" patternUnits="userSpaceOnUse"><rect width="1" height="1"/></pattern><rect width="100" height="100" fill="url(#p)"/>',
    '<svg viewBox="0 0 0 0"><rect width="5" height="5"/></svg>', '<svg viewBox="a b c d"/>', "<!-- x --><?pi x?><unknown><rect/></unknown>",
    "<text x='1' y='9' font-size='5'>\u200d\u0301\U0001f600\ufffe</text>".replace("\ufffe", ""), '<clipPath id="c"/><rect width="5" height="5" clip-path="url(#c)"/>',
])
def test_odd_values_do_not_stop_drawing(body):
    doc = draw('<rect x="90" y="90" width="10" height="10" fill="blue"/>' + body + '<rect y="90" width="10" height="10" fill="blue"/>')
    points(doc, [((5, 95), B)])


@pytest.mark.parametrize("data", [
    b"", b"<svg", b"<svg xmlns='http://www.w3.org/2000/svg'><g></svg>", b"\x1f\x8bnie gzip", b"<html><body/></html>",
    H.encode() + b"<rect \xff\xfe/></svg>", gzip.compress(H.encode() + b"</svg>")[:-9], b"<?xml version='1.0' encoding='nieznane'?><svg/>",
])
def test_damaged(data, tmp_path):
    p = tmp_path / "a.svg"
    p.write_bytes(data)
    with pytest.raises(ConvertError) as e:
        importers.convert(str(p), importers.BY_ID["svg"])
    assert e.value.code == "damaged"


def test_gzip_bomb(tmp_path, monkeypatch):
    monkeypatch.setattr(svg, "MAX_XML", 1_000_000)
    p = tmp_path / "a.svgz"
    p.write_bytes(gzip.compress(H.encode() + b" " * 5_000_000 + b"</svg>"))
    with pytest.raises(ConvertError) as e:
        importers.convert(str(p), importers.BY_ID["svg"])
    assert e.value.code == "too_big"


# ---------------------------------------------------------------- w programie

@pytest.mark.parametrize("name, data", [
    ("a.svg", (H + '<rect width="100" height="100" fill="red"/></svg>').encode()),
    ("b.svg", ("\ufeff<?xml version='1.0' encoding='utf-8'?>\n<!-- opis -->\n" + H + '<rect width="100" height="100" fill="red"/></svg>').encode()),
    ("c.svg", ("<?xml version='1.0' encoding='utf-16'?>" + H + '<rect width="100" height="100" fill="red"/></svg>').encode("utf-16")),
    ("d.svg", b'<s:svg xmlns:s="http://www.w3.org/2000/svg" width="100" height="100"><s:rect width="100" height="100" fill="red"/></s:svg>'),
    ("e.svgz", gzip.compress((H + '<rect width="100" height="100" fill="red"/></svg>').encode())),
    ("f.svg", gzip.compress((H + '<rect width="100" height="100" fill="red"/></svg>').encode())),
    ("bez", (H + '<rect width="100" height="100" fill="red"/></svg>').encode()),
])
def test_detect_and_convert_in_worker(tmp_path, name, data):
    p = tmp_path / name
    p.write_bytes(data)
    fmt = importers.detect(str(p))
    assert fmt.id == "svg"
    conv = service.ConvertService()
    try:
        done = conv.convert(str(p), fmt)
    finally:
        conv.kill()
    points(fitz.open("pdf", done.pdf), [((50, 50), R)])
    assert done.notes == ()


def test_html_with_inline_svg_is_not_svg(tmp_path):
    p = tmp_path / "a.html"
    p.write_text("<!doctype html><html><body>" + H + "</svg></body></html>", encoding="utf-8")
    assert importers.detect(str(p)) is None


def test_saved_with_other_pages(tmp_path):
    """Rysunek przechodzi przez zwykły zapis programu: tekst zostaje, obraz ten sam."""
    p = tmp_path / "a.svg"
    p.write_text(H + CASES["mask"][0] + '<text x="5" y="95" font-family="Arial" font-size="9">podpis</text></svg>', encoding="utf-8")
    done = importers.convert(str(p), importers.detect(str(p)))
    src = tmp_path / "a.pdf"
    src.write_bytes(done.pdf)
    a = pdfcore.open_source(str(src), 0)
    out = tmp_path / "w.pdf"
    pdfcore.write_pdf([pdfcore.PageItem.make(a.sid, 0), pdfcore.PageItem.make(a.sid, 0, 90)], {a.sid: a}, str(out))
    d = fitz.open(out)
    assert d[0].get_pixmap().samples == fitz.open("pdf", done.pdf)[0].get_pixmap().samples
    assert "podpis" in d[0].get_text() and "podpis" in d[1].get_text()


# ---------------------------------------------------------------- części

def test_path_parser():
    assert geo.parse("M1 2L3-4 5.5.5h1v-2z")[:3] == [("M", 1, 2), ("L", 3, -4), ("L", 5.5, .5)]
    assert geo.parse("m1 1 2 2")[1] == ("L", 3, 3)                        # po m kolejne pary to linie
    assert geo.parse("M0 0A5 5 0 0110 0")[-1][-2:] == pytest.approx((10, 0))    # flagi łuku bez odstępów
    assert geo.parse("M0 0Q5 5 10 0T20 0")[-1][-2:] == (20, 0)


def test_colours():
    for text, want in (("#f00", (1, 0, 0)), ("RED", (1, 0, 0)), ("rgb(255,0,0)", (1, 0, 0)), ("hsl(120deg 100% 50%)", (0, 1, 0))):
        c = css.color(text)
        assert c is not None and tuple(c)[:3] == pytest.approx(want), text
    assert css.color("nie-kolor") is None
