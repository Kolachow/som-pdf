"""Tekst w SVG: układ (pozycje, wyrównanie, tekst na ścieżce) i napisy rysowane przez Qt – dzięki temu zostają tekstem
z dołączonymi fontami, z kerningiem i pismem od prawej."""
from __future__ import annotations

import math
import os
import re
import sys
import unicodedata
from dataclasses import dataclass, field, replace

import pymupdf as fitz

from . import svgcss as css
from . import svgpath as geo

EM = 1000                                    # fonty mierzone i rysowane w tej wielkości
RES = 1200                                   # rozdzielczość dokumentu z napisami
MAX_CHARS = 200_000
_GENERIC = {"sans-serif": "Arial", "serif": "Times New Roman", "monospace": "Courier New", "cursive": "Comic Sans MS",
            "fantasy": "Impact", "system-ui": "Segoe UI", "ui-sans-serif": "Segoe UI", "ui-monospace": "Consolas",
            "ui-serif": "Times New Roman", "-apple-system": "Segoe UI", "blinkmacsystemfont": "Segoe UI",
            "arialmt": "Arial", "helvetica": "Arial", "helvetica neue": "Arial", "timesnewromanpsmt": "Times New Roman",
            "times": "Times New Roman", "courier": "Courier New", "couriernewpsmt": "Courier New",
            "dejavu sans": "Verdana", "bitstream vera sans": "Verdana", "liberation sans": "Arial",
            "liberation serif": "Times New Roman", "liberation mono": "Courier New"}
_STYLE_WORDS = {"thin": 100, "extralight": 200, "light": 300, "regular": 400, "roman": 400, "book": 400, "medium": 500,
                "semibold": 600, "demibold": 600, "demi": 600, "bold": 700, "boldmt": 700, "extrabold": 800, "black": 900,
                "heavy": 900, "it": 400, "italic": 400, "italicmt": 400, "oblique": 400}


def application():
    """Qt bez okien (proces pomocniczy nie ma jeszcze aplikacji)."""
    from PySide6.QtCore import QCoreApplication
    from PySide6.QtGui import QGuiApplication
    app = QCoreApplication.instance()
    if app is None:
        base = getattr(sys, "_MEIPASS", None)
        if base:
            QCoreApplication.addLibraryPath(os.path.join(base, "PySide6", "plugins"))
        app = QGuiApplication(["svg"])
    return app


@dataclass(frozen=True)
class FontSpec:
    families: tuple
    weight: int = 400
    italic: bool = False
    caps: bool = False
    underline: bool = False
    strike: bool = False


class Fonts:
    def __init__(self) -> None:
        self.app = application()
        from PySide6.QtGui import QFontDatabase
        self.installed = {f.lower(): f for f in QFontDatabase.families()}
        self.cache: dict = {}
        self.advances: dict = {}

    def spec(self, style: dict) -> FontSpec:
        weight = {"normal": 400, "bold": 700, "bolder": 700, "lighter": 300}.get(str(style.get("font-weight", "400")).lower())
        if weight is None:
            weight = int(min(1000, max(1, css.number(style.get("font-weight"), 400))))
        italic = str(style.get("font-style", "")).startswith(("italic", "oblique"))
        families = []
        for raw in re.findall(r"\"[^\"]*\"|'[^']*'|[^,]+", style.get("font-family") or ""):
            name = raw.strip().strip("\"'").strip()
            if not name:
                continue
            known = self.installed.get(name.lower()) or self.installed.get(_GENERIC.get(name.lower(), "").lower())
            if known is None and "-" in name:              # nazwa PostScript z programów graficznych: MyriadPro-BoldIt
                base, _, tail = name.partition("-")
                words = re.findall(r"[A-Z][a-z]+|[a-z]+", tail)
                if words and all(w.lower() in _STYLE_WORDS for w in words):
                    spaced = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", base)
                    known = next((self.installed[b.lower()] for b in (base, spaced, base.removesuffix("PS"),
                                                                     spaced.removesuffix(" PS"))
                                  if b.lower() in self.installed), None)
                    if known:
                        weight = max([_STYLE_WORDS[w.lower()] for w in words if _STYLE_WORDS[w.lower()] != 400] or [weight])
                        italic = italic or any(w.lower().startswith(("it", "obl")) for w in words)
            if known and known not in families:
                families.append(known)
        for spare in ("Times New Roman", "Segoe UI"):
            if spare.lower() in self.installed and spare not in families:
                families.append(spare)
        deco = f"{style.get('text-decoration', '')} {style.get('text-decoration-line', '')}"
        return FontSpec(tuple(families), weight, italic, style.get("font-variant") == "small-caps", "underline" in deco,
                        "line-through" in deco)

    def font(self, spec: FontSpec, letter: float = 0.0, word: float = 0.0):
        key = (spec, round(letter, 2), round(word, 2))
        f = self.cache.get(key)
        if f is None:
            from PySide6.QtGui import QFont
            f = QFont()
            if spec.families:
                f.setFamilies(list(spec.families))
            f.setPixelSize(EM)
            f.setWeight(QFont.Weight(spec.weight))
            f.setItalic(spec.italic)
            f.setHintingPreference(QFont.PreferNoHinting)
            f.setUnderline(spec.underline)
            f.setStrikeOut(spec.strike)
            if spec.caps:
                f.setCapitalization(QFont.SmallCaps)
            if letter:
                f.setLetterSpacing(QFont.AbsoluteSpacing, letter)
            if word:
                f.setWordSpacing(word)
            self.cache[key] = f
        return f

    def metrics(self, spec: FontSpec):
        """(wysokość nad linią, pod linią, wysokość małych liter) w em."""
        key = ("m", spec)
        v = self.advances.get(key)
        if v is None:
            from PySide6.QtGui import QFontMetricsF
            fm = QFontMetricsF(self.font(spec))
            v = self.advances[key] = (fm.ascent() / EM, fm.descent() / EM, fm.xHeight() / EM)
        return v

    def stretch_unit(self, device) -> float:
        """Ile razy Qt powiększa na tym urządzeniu odstęp między literami (dzieli dpi całkowicie: przy 72 dpi gubi go)."""
        from PySide6.QtGui import QFontMetricsF
        spec = FontSpec(tuple(), 400, False, False, False, False)
        a, b = (QFontMetricsF(self.font(spec, v), device).horizontalAdvance("ii") for v in (0.0, EM))
        return (b - a) / (2 * EM) if b > a else 1.0

    def advance(self, text: str, spec: FontSpec, letter: float = 0.0, word: float = 0.0) -> float:
        key = (text, spec, round(letter, 2), round(word, 2))
        v = self.advances.get(key)
        if v is None:
            from PySide6.QtGui import QFontMetricsF
            v = self.advances[key] = QFontMetricsF(self.font(spec, letter, word)).horizontalAdvance(text) / EM
        return v

    def outline(self, text: str, spec: FontSpec, letter: float = 0.0, word: float = 0.0) -> list:
        """Kształty liter w em (jak ścieżka), linia pisma = 0."""
        from PySide6.QtGui import QPainterPath
        path = QPainterPath()
        path.addText(0.0, 0.0, self.font(spec, letter, word), text)
        segs: list = []
        i, n = 0, path.elementCount()
        while i < n:
            e = path.elementAt(i)
            if e.isMoveTo():
                segs.append(("M", e.x / EM, e.y / EM))
            elif e.isLineTo():
                segs.append(("L", e.x / EM, e.y / EM))
            else:
                b, c = path.elementAt(i + 1), path.elementAt(i + 2)
                segs.append(("C", e.x / EM, e.y / EM, b.x / EM, b.y / EM, c.x / EM, c.y / EM))
                i += 2
            i += 1
        return segs


@dataclass
class Seg:
    text: str
    style: dict
    spec: FontSpec
    size: float
    x: float = 0.0
    y: float = 0.0
    angle: float = 0.0                       # stopnie
    letter: float = 0.0                      # w em fontu pomiarowego (EM)
    word: float = 0.0
    stretch: float = 1.0
    advance: float = 0.0

    def matrix(self):
        """em → układ elementu text."""
        r = math.radians(self.angle)
        c, s = math.cos(r) * self.size, math.sin(r) * self.size
        return (c * self.stretch, s * self.stretch, -s, c, self.x, self.y)

    def box(self, fonts: Fonts):
        up, down, _ = fonts.metrics(self.spec)
        w = self.advance / self.size / self.stretch if self.size and self.stretch else 0.0
        return geo.rect_bounds(self.matrix(), (0.0, -up, w, down))


@dataclass
class _Char:
    ch: str
    style: dict
    x: "float | None" = None
    y: "float | None" = None
    dx: float = 0.0
    dy: float = 0.0
    rot: "float | None" = None
    path: object = None
    seen: set = field(default_factory=set)


class Layout:
    """Układ jednego elementu <text>."""

    def __init__(self, fonts: Fonts, style_of, find, viewport) -> None:
        self.fonts, self.style_of, self.find, self.vp = fonts, style_of, find, viewport
        self.chars: list[_Char] = []
        self.space = True                                  # poprzedni znak to odstęp (początek też)

    def run(self, el, style: dict) -> "list[Seg]":
        self._collect(el, style, False, 0)
        while self.chars and self.chars[-1].ch == " " and not self._keep(el, False):
            self.chars.pop()
        return self._place(el) if self.chars else []

    @staticmethod
    def _keep(el, inherited: bool) -> bool:
        v = el.get("{http://www.w3.org/XML/1998/namespace}space")
        return inherited if v is None else v == "preserve"

    def _text(self, text: "str | None", style: dict, keep: bool, path) -> None:
        if not text:
            return
        keep = keep or str(style.get("white-space", "")).startswith(("pre", "break"))
        for ch in text:
            if ch in "\n\r\t ":
                if not keep and self.space:
                    continue
                ch = " "
                self.space = True
            elif ord(ch) < 32:
                continue
            else:
                self.space = False
            if len(self.chars) >= MAX_CHARS:
                return
            self.chars.append(_Char(ch, style, path=path))

    def _collect(self, el, style: dict, keep: bool, depth: int, path=None) -> None:
        keep = self._keep(el, keep)
        start = len(self.chars)
        if style.get("display") == "none" or depth > 50:
            return
        self._text(el.text, style, keep, path)
        for child in el:
            tag = css.local(child.tag)
            if tag in ("tspan", "a", "tref", "textPath"):
                st = self.style_of(child, style)
                st["raised"] = style.get("raised", 0.0) + self._raised(st, style["font-size"])
                own = path
                if tag == "textPath":
                    own = self._path(child, st)
                    if own is None:
                        self._text(child.tail, style, keep, path)
                        continue
                self._collect(child, st, keep, depth + 1, own)
            self._text(child.tail, style, keep, path)
        size = style["font-size"]
        w, h = self.vp
        for name, base in (("x", w), ("y", h), ("dx", w), ("dy", h)):
            values = css.lengths(el.get(name), base, size) if el.get(name) else []
            for c, v in zip(self.chars[start:], values):
                if name not in c.seen:
                    c.seen.add(name)
                    setattr(c, name, v)
        rot = css.lengths(el.get("rotate")) if el.get("rotate") else []
        if rot:
            for i, c in enumerate(self.chars[start:]):
                if c.rot is None:
                    c.rot = rot[min(i, len(rot) - 1)]

    def _path(self, el, style: dict):
        href = el.get("href") or el.get("{http://www.w3.org/1999/xlink}href") or ""
        target = self.find(href[1:]) if href.startswith("#") else None
        segs = []
        if el.get("path"):
            segs = geo.parse(el.get("path"))
        elif target is not None and css.local(target.tag) == "path":
            segs = geo.moved(geo.parse(target.get("d") or ""), geo.transform(target.get("transform") or ""))
        lines = geo.flatten(segs)
        if not lines or len(lines[0]) < 2:
            return None
        pts, dist = lines[0], [0.0]
        for a, b in zip(pts, pts[1:]):
            dist.append(dist[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
        return (pts, dist, css.length(el.get("startOffset") or "0", dist[-1], style["font-size"]) or 0.0)

    def _spacing(self, style: dict) -> "tuple[float, float]":
        size = style["font-size"] or 1.0
        out = []
        for key in ("letter-spacing", "word-spacing"):
            v = style.get(key)
            out.append((css.length(v, size, size) or 0.0) / size * EM if v and v != "normal" else 0.0)
        return out[0], out[1]

    def _shift(self, style: dict, spec: FontSpec) -> float:
        size = style["font-size"]
        up, down, xh = self.fonts.metrics(spec)
        kind = style.get("alignment-baseline") or style.get("dominant-baseline") or ""
        return {"middle": xh / 2, "central": (up - down) / 2, "hanging": up * 0.8, "text-before-edge": up, "text-top": up,
             "before-edge": up, "top": up, "text-after-edge": -down, "text-bottom": -down, "after-edge": -down, "bottom": -down,
             "ideographic": -down, "mathematical": up * 0.5}.get(kind, 0.0) * size - style.get("raised", 0.0)

    @staticmethod
    def _raised(style: dict, parent_size: float) -> float:
        """Uniesienie napisu względem otaczającego tekstu (indeksy górne i dolne)."""
        shift = style.get("baseline-shift", "")
        if shift in ("super", "sub"):
            return parent_size * (0.4 if shift == "super" else -0.2)
        if not shift or shift == "baseline":
            return 0.0
        return css.length(shift, style["font-size"], style["font-size"]) or 0.0

    def _place(self, el) -> "list[Seg]":
        segs: list[Seg] = []
        chunks: list[list] = []                            # [(Seg, x, y, dx, dy, ścieżka)]
        prev = None
        specs: dict[int, FontSpec] = {}
        for c in self.chars:
            spec = specs.get(id(c.style))
            if spec is None:
                spec = specs[id(c.style)] = self.fonts.spec(c.style)
            new_chunk = prev is None or c.x is not None or c.y is not None or c.path is not prev.path
            if new_chunk:
                chunks.append([])
            plain = not c.dx and not c.dy and c.rot is None and prev is not None and prev.rot is None and c.path is None
            joined = unicodedata.category(c.ch)[0] == "M" or c.ch in "\u200c\u200d"     # znak łączący – z literą
            if not new_chunk and c.style is prev.style and (plain or joined):
                chunks[-1][-1][0].text += c.ch
            else:
                letter, word = self._spacing(c.style)
                s = Seg(c.ch, c.style, spec, c.style["font-size"], angle=c.rot or 0.0, letter=letter, word=word)
                chunks[-1].append((s, c.x, c.y, c.dx, c.dy, c.path))
            prev = c
        px = py = 0.0
        for chunk in chunks:
            first = chunk[0]
            for s, *_ in chunk:
                s.advance = self.fonts.advance(s.text, s.spec, s.letter, s.word) * s.size
            if len(chunks) == 1 and el.get("textLength"):
                self._fit(chunk, css.length(el.get("textLength"), self.vp[0], first[0].size), el.get("lengthAdjust"))
            total = sum(s.advance + dx for s, _, _, dx, _, _ in chunk)
            anchor = first[0].style.get("text-anchor", "start")
            if first[0].style.get("direction") == "rtl":
                anchor = {"start": "end", "end": "start"}.get(anchor, anchor)
            shift = {"middle": -total / 2, "end": -total}.get(anchor, 0.0)
            if first[5] is not None:
                pen, off = first[5][2] + shift + (first[1] or 0.0), 0.0
                for s, _, _, dx, dy, path in chunk:
                    pen += dx
                    off += dy
                    if self._on_path(s, path, pen, off + self._shift(s.style, s.spec)):
                        segs.append(s)
                    pen += s.advance
                continue
            px = (first[1] if first[1] is not None else px) + shift
            py = first[2] if first[2] is not None else py
            for s, _, _, dx, dy, _ in chunk:
                px, py = px + dx, py + dy
                s.x, s.y = px, py + self._shift(s.style, s.spec)
                px += s.advance
                if s.text.strip() and s.size > 0:
                    segs.append(s)
        return segs

    def _fit(self, chunk, want, how) -> None:
        natural = sum(s.advance for s, *_ in chunk)
        n = sum(len(s.text) for s, *_ in chunk)
        if not want or want <= 0 or natural <= 0:
            return
        for s, *_ in chunk:
            if how == "spacingAndGlyphs":
                s.stretch = want / natural
                s.advance *= s.stretch
            elif n > 1 and s.size:
                s.letter += (want - natural) / (n - 1) / s.size * EM
                s.advance = self.fonts.advance(s.text, s.spec, s.letter, s.word) * s.size

    @staticmethod
    def _on_path(s: Seg, path, pen: float, off: float) -> bool:
        pts, dist, _ = path
        mid = pen + s.advance / 2
        if not 0 <= mid <= dist[-1] or not s.text.strip():
            return False
        i = next((k for k in range(1, len(dist)) if dist[k] >= mid and dist[k] > dist[k - 1]), None)
        if i is None:
            return False
        t = (mid - dist[i - 1]) / (dist[i] - dist[i - 1])
        a = math.atan2(pts[i][1] - pts[i - 1][1], pts[i][0] - pts[i - 1][0])
        x, y = (pts[i - 1][k] + t * (pts[i][k] - pts[i - 1][k]) for k in (0, 1))
        s.x = x - math.cos(a) * s.advance / 2 - math.sin(a) * off
        s.y = y - math.sin(a) * s.advance / 2 + math.cos(a) * off
        s.angle += math.degrees(a)
        return True


class TextPages:
    """Napisy w jednym kolorze kryjącym: zbierane, potem rysowane jednym dokumentem Qt (wspólne podzbiory fontów)."""

    def __init__(self, out, fonts: Fonts) -> None:
        self.out, self.fonts = out, fonts
        self.pending: list = []

    def add(self, segs: "list[tuple[Seg, tuple]]", off=(0.0, 0.0)) -> int:
        """Numer obiektu Form XObject (powstanie w flush) w układzie elementu text przesuniętym o off."""
        if off != (0.0, 0.0):
            segs = [(replace(s, x=s.x + off[0], y=s.y + off[1]), c) for s, c in segs]
        xref = self.out.get_new_xref()
        self.out.update_object(xref, "<<>>")
        self.pending.append((xref, segs))
        return xref

    def flush(self) -> None:
        if not self.pending:
            return
        from PySide6.QtCore import QBuffer, QIODevice, QMarginsF, QPointF, QSizeF
        from PySide6.QtGui import QColor, QPageSize, QPainter, QPdfWriter, QTransform
        pending, self.pending = self.pending, []
        buf = QBuffer()
        buf.open(QIODevice.WriteOnly)
        writer = QPdfWriter(buf)
        writer.setResolution(RES)
        unit, dots = self.fonts.stretch_unit(writer), RES / 72
        painter = None
        frames = []
        for xref, segs in pending:
            k = 100.0 / max(s.size for s, _ in segs)       # wygodna wielkość liter w dokumencie Qt
            box = None
            for s, _ in segs:
                box = geo.union(box, s.box(self.fonts))
            pad = max(s.size for s, _ in segs)
            x0, y0 = (box[0] - pad) * k, (box[1] - pad) * k
            w, h = (box[2] - box[0] + 2 * pad) * k, (box[3] - box[1] + 2 * pad) * k
            if max(w, h) > 14000:                          # bardzo długi wiersz
                f = 14000 / max(w, h)
                k, x0, y0, w, h = k * f, x0 * f, y0 * f, w * f, h * f
            writer.setPageSize(QPageSize(QSizeF(math.ceil(w), math.ceil(h)), QPageSize.Point, "t", QPageSize.ExactMatch))
            writer.setPageMargins(QMarginsF(0, 0, 0, 0))
            if painter is None:
                painter = QPainter(writer)
            else:
                writer.newPage()
            for s, (r, g, b) in segs:
                m = geo.mul(s.matrix(), (k / EM, 0, 0, k / EM, 0, 0))
                painter.setTransform(QTransform(m[0] * dots, m[1] * dots, m[2] * dots, m[3] * dots,
                                                (s.x * k - x0) * dots, (s.y * k - y0) * dots))
                painter.setPen(QColor.fromRgbF(r, g, b))
                painter.setFont(self.fonts.font(s.spec, s.letter / unit, s.word))
                painter.drawText(QPointF(0, 0), s.text)
            frames.append((xref, k, x0, y0))
        painter.end()
        pages = fitz.open("pdf", bytes(buf.data()))
        mu = fitz.mupdf
        src, dst = (mu.pdf_document_from_fz_document(d) for d in (pages, self.out))
        graft = mu.pdf_new_graft_map(dst)
        for i, (xref, k, x0, y0) in enumerate(frames):
            page = pages[i]
            r = page.rect
            f = 1 / k
            self.out.update_object(xref, f"<</Type/XObject/Subtype/Form/BBox[0 0 {geo.num(r.width)} {geo.num(r.height)}]"
                                   f"/Matrix[{geo.num(f)} 0 0 {geo.num(-f)} {geo.num(x0 * f)} {geo.num((y0 + r.height) * f)}]"
                                   f"/Group<</S/Transparency>>>>")
            self.out.update_stream(xref, page.read_contents())
            res = mu.pdf_dict_gets_inheritable(mu.pdf_lookup_page_obj(src, i), "Resources")
            mu.pdf_dict_puts(mu.pdf_load_object(dst, xref), "Resources", mu.pdf_graft_mapped_object(graft, res))
        pages.close()
