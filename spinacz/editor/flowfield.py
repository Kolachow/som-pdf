"""Układ pola, w którym pisze się w akapicie strony: wiersze dzielą się i stoją tam, gdzie będą w pliku, a podobna czcionka
zajmuje w nich tyle miejsca, ile zajmie prawdziwa."""
from __future__ import annotations

from typing import NamedTuple

from PySide6.QtCore import QPointF, QRectF, QSizeF, Qt
from PySide6.QtGui import QAbstractTextDocumentLayout, QFont, QTextCharFormat, QTextLayout, QTextOption

from ..edit import bidi

LOOSE = 0.25                                                # o tyle najwyżej (em) rozsuwają się albo zsuwają litery


class Row(NamedTuple):
    """Wiersz: znaki pola [start, end) w jednostkach Qt i miejsce w układzie pola."""
    start: int
    end: int
    x: float
    width: float                                            # bez odstępów na końcu
    b: float                                                # linia pisma
    even: bool                                              # wyjustowany: szerokość nadają odstępy


class FlowLayout(QAbstractTextDocumentLayout):
    def __init__(self, doc, rows, rtl: bool) -> None:
        """rows() – wiersze obecnego wpisu."""
        super().__init__(doc)
        self._doc, self._rows, self._size = doc, rows, QSizeF(1.0, 1.0)
        self._option = QTextOption()
        self._option.setWrapMode(QTextOption.WrapAnywhere)
        self._option.setUseDesignMetrics(True)
        self._option.setTextDirection(Qt.RightToLeft if rtl else Qt.LeftToRight)

    def documentChanged(self, position: int, removed: int, added: int) -> None:
        self.relay()

    def relay(self) -> None:
        """Wiersze od nowa."""
        rows, text = self._rows(), self._doc.toRawText()
        size = QRectF()
        wide = self._lay(rows, [None] * len(rows), text)
        fits = self._fits(rows, wide, text)
        self._lay(rows, fits, text)
        block = self._doc.begin()
        while block.isValid():
            size = size.united(block.layout().boundingRect())
            block = block.next()
        for r in rows:
            size = size.united(QRectF(r.x, r.b - 1.0, max(r.width, 1.0), 2.0))
        self._size = QSizeF(max(1.0, size.right()), max(1.0, size.bottom()))
        self.documentSizeChanged.emit(self._size)
        self.update.emit()

    def _lay(self, rows: "list[Row]", fits: list, text: str) -> "list[float]":
        """Układa wiersze; zwraca ich szerokości bez poprawek (fits)."""
        out = [0.0] * len(rows)
        k = 0
        block = self._doc.begin()
        while block.isValid():
            at, stop = block.position(), block.position() + block.length() - 1
            first = k
            while k < len(rows) and rows[k].start <= stop:
                k += 1
            mine = list(range(first, k))
            lay = block.layout()
            formats = []
            for i in mine:
                if fits[i] is not None:
                    f = QTextLayout.FormatRange()
                    f.start, f.length, f.format = rows[i].start - at, min(rows[i].end, stop) - rows[i].start, fits[i]
                    formats.append(f)
            lay.setFormats(formats)
            lay.setTextOption(self._option)
            lay.beginLayout()
            y = rows[first - 1].b if 0 < first <= len(rows) else 0.0
            pre, extra = lay.preeditAreaPosition(), len(lay.preeditAreaText())     # tekst, który metoda wprowadzania dopiero składa
            for i in mine:
                r = rows[i]
                line = lay.createLine()
                if not line.isValid():
                    break
                end = min(r.end, stop) - at
                want = end + (extra if extra and end >= pre >= 0 else 0) - line.textStart()
                for n in range(max(1, want), 0, -1):        # liczą się znaki razem z tymi, które stoją nad nimi
                    line.setNumColumns(n)
                    if line.textLength() <= want:
                        break
                y = r.b - line.ascent()
                tail = self._tail(line, text[at:stop])
                line.setPosition(QPointF(r.x - (tail if self._option.textDirection() == Qt.RightToLeft else 0.0), y))
                out[i] = line.naturalTextWidth() - tail
                y += line.height()
            while True:                                     # nic nie może zostać bez miejsca
                line = lay.createLine()
                if not line.isValid():
                    break
                line.setLineWidth(1e6)
                line.setPosition(QPointF(0.0, y))
                y += line.height()
            lay.endLayout()
            block = block.next()
        return out

    @staticmethod
    def _tail(line, block: str) -> float:
        """Szerokość odstępów, które kończą akapit (w środku akapitu Qt ich do wiersza nie liczy)."""
        end = line.textStart() + line.textLength()
        n = len(block) - len(block.rstrip(" "))
        if not n or len(block.encode("utf-16-le", "surrogatepass")) // 2 != end or n >= line.textLength():
            return 0.0
        a, b = (x[0] if isinstance(x, tuple) else x for x in map(line.cursorToX, (end, end - n)))
        return abs(a - b)

    def _fits(self, rows: "list[Row]", wide: "list[float]", text: str) -> list:
        """Odstępy, z którymi wiersze mają swoją prawdziwą szerokość."""
        data = text.encode("utf-16-le", "surrogatepass")
        shown = [data[2 * r.start:2 * r.end].decode("utf-16-le", "replace").rstrip("   ") for r in rows]
        stiff = any(bidi.cursive(c) for s in shown for c in s)
        em = self._doc.defaultFont().pixelSize()
        free = [k for k, r in enumerate(rows) if not r.even and shown[k]]
        usual = sum(rows[k].width - wide[k] for k in free) / max(1, sum(len(shown[k]) for k in free))
        out = []
        for r, w, s in zip(rows, wide, shown):
            gaps, rest, letters, words = s.count(" "), r.width - w, 0.0, 0.0
            if s and not stiff:
                letters = usual if r.even and gaps else rest / len(s)
                letters = min(max(letters, -LOOSE * em), LOOSE * em)
            if gaps and (r.even or stiff):
                words = max((rest - letters * len(s)) / gaps, -LOOSE * em)
            f = QTextCharFormat()
            f.setFontLetterSpacingType(QFont.AbsoluteSpacing)
            f.setFontLetterSpacing(letters)
            f.setFontWordSpacing(words)
            out.append(f)
        return out

    def draw(self, p, context) -> None:
        block = self._doc.begin()
        while block.isValid():
            marked = []
            for s in context.selections:
                a, b = s.cursor.selectionStart() - block.position(), s.cursor.selectionEnd() - block.position()
                if b > 0 and a < block.length():
                    f = QTextLayout.FormatRange()
                    f.start, f.length, f.format = max(0, a), min(b, block.length()) - max(0, a), s.format
                    marked.append(f)
            block.layout().draw(p, QPointF(0, 0), marked)
            block = block.next()

    def hitTest(self, point, accuracy) -> int:
        best = None
        block = self._doc.begin()
        while block.isValid():
            lay = block.layout()
            for k in range(lay.lineCount()):
                line = lay.lineAt(k)
                far = max(line.y() - point.y(), point.y() - line.y() - line.height(), 0.0)
                if best is None or far < best[0]:
                    best = far, block.position(), line
            block = block.next()
        if best is None:
            return -1
        at = best[2].xToCursor(point.x())
        return best[1] + (at[0] if isinstance(at, tuple) else at)

    def pageCount(self) -> int:
        return 1

    def documentSize(self) -> QSizeF:
        return self._size

    def frameBoundingRect(self, frame) -> QRectF:
        return QRectF(QPointF(0, 0), self._size)

    def blockBoundingRect(self, block) -> QRectF:
        return block.layout().boundingRect() if block.isValid() else QRectF()
