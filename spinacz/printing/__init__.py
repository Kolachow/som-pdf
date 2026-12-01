"""Drukowanie: ustawienia, rozmieszczenie strony na papierze. Bez Qt i bez wywołań systemu.

Drukuje osobny proces (worker.py), bo sterowniki drukarek to obcy kod wczytywany do programu; rysuje strony MuPDF
i przekazuje je drukarce pasami przez GDI (gdi.py).
"""
from __future__ import annotations

from dataclasses import dataclass

# rozmiar strony na papierze
FIT, SHRINK, ACTUAL = "fit", "shrink", "actual"
SCALES = (SHRINK, FIT, ACTUAL)
# orientacja papieru
AUTO, PORTRAIT, LANDSCAPE = "auto", "portrait", "landscape"
# druk dwustronny (jak w DEVMODE)
SIMPLEX, LONG_EDGE, SHORT_EDGE = 1, 2, 3
QUALITIES = (600, 300)                                      # dpi


class PrintError(Exception):
    """code: printer – drukarka niedostępna, start – nie przyjęła zadania, page – błąd w trakcie, file – plik,
    crashed – proces drukowania zakończył się."""

    def __init__(self, code: str, detail: str = "") -> None:
        super().__init__(code, detail)
        self.code, self.detail = code, detail


class PrintCancelled(Exception):
    pass


@dataclass(frozen=True)
class Paper:
    id: int
    name: str
    width: int                                              # 0,1 mm
    height: int


@dataclass(frozen=True)
class Caps:
    """Co potrafi drukarka."""
    duplex: bool = False
    color: bool = False
    copies: int = 1                                         # ile kopii robi sama
    collate: bool = False
    papers: "tuple[Paper, ...]" = ()
    to_file: bool = False                                   # drukarka „do pliku” (trzeba podać nazwę)


@dataclass(frozen=True)
class Values:
    """Ustawienia z DEVMODE."""
    copies: int = 1
    collate: bool = True
    duplex: int = SIMPLEX
    color: bool = True
    paper: int = 0
    landscape: bool = False


@dataclass(frozen=True)
class Device:
    """Papier w pikselach drukarki; (0, 0) = lewy górny róg obszaru zadruku."""
    dpi_x: int
    dpi_y: int
    width: int                                              # obszar zadruku
    height: int
    paper_w: int
    paper_h: int
    off_x: int                                              # margines, którego drukarka nie zadrukuje
    off_y: int

    @property
    def wide(self) -> "bool | None":
        return lies(self.paper_w / self.dpi_x * 72, self.paper_h / self.dpi_y * 72)


@dataclass(frozen=True)
class Setup:
    devmode: bytes
    values: Values
    device: Device


@dataclass(frozen=True)
class Job:
    path: str                                               # gotowy PDF
    printer: str
    devmode: bytes
    title: str = ""
    output: str = ""                                        # plik wyniku (drukarka „do pliku”)
    copies: int = 1                                         # ile razy powtarza program (drukarka nie umie)
    collate: bool = True
    scale: str = SHRINK
    orientation: str = AUTO
    gray: bool = False
    dpi: int = 600


def lies(w: float, h: float) -> "bool | None":
    """Czy prostokąt (punkty) jest szerszy niż wyższy; None – kwadrat, orientacja nie ma znaczenia."""
    return None if abs(w - h) < 1 else w > h


def sides(pages: int, copies: int, collate: bool, duplex: bool) -> "list[int | None]":
    """Kolejność stron przy kopiach robionych przez program; None – pusty tył kartki."""
    if not duplex:
        return [p for _ in range(copies) for p in range(pages)] if collate else \
            [p for p in range(pages) for _ in range(copies)]
    pairs = [[s, s + 1 if s + 1 < pages else None] for s in range(0, pages, 2)]
    out = [p for _ in range(copies) for pair in pairs for p in pair] if collate else \
        [p for pair in pairs for _ in range(copies) for p in pair]
    return out[:-1] if out and out[-1] is None else out


@dataclass(frozen=True)
class Placement:
    """Gdzie leży strona (piksele drukarki względem obszaru zadruku)."""
    turned: bool                                            # obrócona o 90° (w lewo)
    scale: float
    x: float
    y: float
    w: float
    h: float


def place(page_w: float, page_h: float, dev: Device, scale: str, turn: bool) -> Placement:
    """page_w, page_h – punkty; turn – wolno obrócić stronę, gdy papier ma inną orientację."""
    page_w, page_h = max(page_w, 1.0), max(page_h, 1.0)
    page, paper = lies(page_w, page_h), dev.wide
    turned = turn and None not in (page, paper) and page != paper
    w, h = (page_h, page_w) if turned else (page_w, page_h)
    px, py = dev.dpi_x / 72, dev.dpi_y / 72
    fit = min(dev.width / (w * px), dev.height / (h * py))
    s = 1.0 if scale == ACTUAL else min(fit, 1.0) if scale == SHRINK else fit
    dw, dh = w * px * s, h * py * s
    if scale == ACTUAL:                                     # środek arkusza, nie obszaru zadruku
        x, y = (dev.paper_w - dw) / 2 - dev.off_x, (dev.paper_h - dh) / 2 - dev.off_y
    else:
        x, y = (dev.width - dw) / 2, (dev.height - dh) / 2
    return Placement(turned, s, x, y, dw, dh)


def divisor(dpi: int, limit: int) -> int:
    """Ile pikseli drukarki przypada na piksel obrazu (całkowita liczba – bez przeskalowania o ułamki)."""
    return 1 if dpi <= limit * 1.25 else -(-dpi // limit)


def sheets(pages: int, duplex: bool) -> int:
    return (pages + 1) // 2 if duplex else pages
