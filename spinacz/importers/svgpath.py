"""Geometria SVG: macierze, przekształcenia, ścieżki (krzywe zostają krzywymi Béziera)."""
from __future__ import annotations

import math
import re

ID = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
NUM = r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?"
_NUM = re.compile(NUM)
_CMD = re.compile(r"([MmZzLlHhVvCcSsQqTtAa])([^MmZzLlHhVvCcSsQqTtAa]*)")
_ARC = re.compile(rf"\s*,?\s*({NUM})\s*,?\s*({NUM})\s*,?\s*({NUM})\s*,?\s*([01])\s*,?\s*([01])\s*,?\s*({NUM})\s*,?\s*({NUM})")
_FUNC = re.compile(r"([a-zA-Z]+)\s*\(([^()]*)\)")
_ARG = re.compile(rf"({NUM})\s*([a-z%]*)")
K = 0.5522847498307936                       # ćwiartka okręgu krzywą Béziera


def mul(m, n):
    """Najpierw m, potem n."""
    return (m[0] * n[0] + m[1] * n[2], m[0] * n[1] + m[1] * n[3], m[2] * n[0] + m[3] * n[2], m[2] * n[1] + m[3] * n[3],
            m[4] * n[0] + m[5] * n[2] + n[4], m[4] * n[1] + m[5] * n[3] + n[5])


def inverse(m):
    det = m[0] * m[3] - m[1] * m[2]
    if not math.isfinite(det) or abs(det) < 1e-18:
        return None
    a, b, c, d = m[3] / det, -m[1] / det, -m[2] / det, m[0] / det
    return (a, b, c, d, -m[4] * a - m[5] * c, -m[4] * b - m[5] * d)


def apply(m, x, y):
    return m[0] * x + m[2] * y + m[4], m[1] * x + m[3] * y + m[5]


def scale_of(m) -> float:
    return math.sqrt(abs(m[0] * m[3] - m[1] * m[2]))


def rect_bounds(m, box):
    """Prostokąt (x0, y0, x1, y1) po przekształceniu."""
    pts = [apply(m, x, y) for x in (box[0], box[2]) for y in (box[1], box[3])]
    return (min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts))


def union(a, b):
    if a is None or b is None:
        return a or b
    return (min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3]))


_UNITS = {"": 1.0, "px": 1.0, "pt": 4 / 3, "pc": 16.0, "mm": 96 / 25.4, "cm": 96 / 2.54, "in": 96.0, "q": 24 / 25.4}
_ANGLES = {"": 1.0, "deg": 1.0, "rad": 180 / math.pi, "grad": 0.9, "turn": 360.0}


def transform(text: str):
    """Wartość transform (atrybut albo CSS) → macierz."""
    m = ID
    for name, args in _FUNC.findall(text or ""):
        a = _ARG.findall(args)
        v = [float(x) for x, _ in a]
        ln = [float(x) * _UNITS.get(u, 1.0) for x, u in a]
        n = name.lower()
        t = ID
        try:
            if n == "matrix":
                t = tuple(v[:6]) if len(v) >= 6 else ID
            elif n == "translate":
                t = (1, 0, 0, 1, ln[0], ln[1] if len(ln) > 1 else 0.0)
            elif n == "translatex":
                t = (1, 0, 0, 1, ln[0], 0)
            elif n == "translatey":
                t = (1, 0, 0, 1, 0, ln[0])
            elif n in ("scale", "scalex", "scaley"):
                sx, sy = (v[0], v[1] if len(v) > 1 else v[0]) if n == "scale" else (v[0], 1) if n == "scalex" else (1, v[0])
                t = (sx, 0, 0, sy, 0, 0)
            elif n == "rotate":
                r = math.radians(v[0] * _ANGLES.get(a[0][1], 1.0))
                c, s = math.cos(r), math.sin(r)
                t = (c, s, -s, c, 0, 0)
                if len(v) >= 3:
                    t = mul(mul((1, 0, 0, 1, -v[1], -v[2]), t), (1, 0, 0, 1, v[1], v[2]))
            elif n == "skewx":
                t = (1, 0, math.tan(math.radians(v[0])), 1, 0, 0)
            elif n == "skewy":
                t = (1, math.tan(math.radians(v[0])), 0, 1, 0, 0)
        except IndexError:
            continue
        m = mul(t, m)
    return m if all(map(math.isfinite, m)) else ID


# ---------------------------------------------------------------- ścieżki: lista ("M",x,y) ("L",x,y) ("C",…6) ("Z",)

def _arc(x0, y0, rx, ry, phi, large, sweep, x, y):
    """Łuk eliptyczny → krzywe Béziera (dodatek B specyfikacji SVG)."""
    rx, ry = abs(rx), abs(ry)
    if (x0, y0) == (x, y):
        return []
    if rx < 1e-12 or ry < 1e-12:
        return [("L", x, y)]
    phi = math.radians(phi % 360)
    cp, sp = math.cos(phi), math.sin(phi)
    dx, dy = (x0 - x) / 2, (y0 - y) / 2
    x1, y1 = cp * dx + sp * dy, -sp * dx + cp * dy
    lam = (x1 / rx) ** 2 + (y1 / ry) ** 2
    if lam > 1:
        rx, ry = rx * math.sqrt(lam), ry * math.sqrt(lam)
    den = (rx * y1) ** 2 + (ry * x1) ** 2
    co = math.sqrt(max(0.0, ((rx * ry) ** 2 - den) / den)) if den else 0.0
    if large == sweep:
        co = -co
    cx1, cy1 = co * rx * y1 / ry, -co * ry * x1 / rx
    cx, cy = cp * cx1 - sp * cy1 + (x0 + x) / 2, sp * cx1 + cp * cy1 + (y0 + y) / 2
    t1 = math.atan2((y1 - cy1) / ry, (x1 - cx1) / rx)
    dt = math.atan2((-y1 - cy1) / ry, (-x1 - cx1) / rx) - t1
    if sweep and dt < 0:
        dt += 2 * math.pi
    elif not sweep and dt > 0:
        dt -= 2 * math.pi
    n = max(1, math.ceil(abs(dt) / (math.pi / 2) - 1e-9))
    d = dt / n
    k = 4 / 3 * math.tan(d / 4)
    out = []
    for i in range(n):
        a, b = t1 + i * d, t1 + (i + 1) * d
        ca, sa, cb, sb = math.cos(a), math.sin(a), math.cos(b), math.sin(b)
        pts = []
        for px, py in ((ca - k * sa, sa + k * ca), (cb + k * sb, sb - k * cb), (cb, sb)):
            px, py = px * rx, py * ry
            pts += [cp * px - sp * py + cx, sp * px + cp * py + cy]
        out.append(("C", *pts))
    out[-1] = out[-1][:5] + (x, y)
    return out


def parse(d: str) -> list:
    """Atrybut d. Błąd w danych kończy ścieżkę (jak w przeglądarkach)."""
    segs: list = []
    x = y = sx = sy = 0.0
    prev = ""                                # ostatnie polecenie – dla S i T
    cx = cy = 0.0
    for cmd, rest in _CMD.findall(d or ""):
        up, rel = cmd.upper(), cmd.islower()
        if up == "Z":
            if segs and segs[-1][0] != "Z":
                segs.append(("Z",))
            x, y, prev = sx, sy, "Z"
            continue
        if not segs and up != "M":
            break
        if up == "A":
            pos = 0
            while m := _ARC.match(rest, pos):
                pos = m.end()
                rx, ry, phi, la, sw, nx, ny = (float(g) for g in m.groups())
                if rel:
                    nx, ny = nx + x, ny + y
                if prev == "Z":
                    segs.append(("M", x, y))
                segs += _arc(x, y, rx, ry, phi, la, sw, nx, ny)
                x, y, prev = nx, ny, "A"
            continue
        v = [float(n) for n in _NUM.findall(rest)]
        step = {"M": 2, "L": 2, "H": 1, "V": 1, "C": 6, "S": 4, "Q": 4, "T": 2}[up]
        for i in range(0, len(v) - step + 1, step):
            p = v[i:i + step]
            if prev == "Z" and up != "M":
                segs.append(("M", x, y))
            if up == "H":
                x = p[0] + (x if rel else 0)
                segs.append(("L", x, y))
            elif up == "V":
                y = p[0] + (y if rel else 0)
                segs.append(("L", x, y))
            else:
                if rel:
                    p = [a + (y if j % 2 else x) for j, a in enumerate(p)]
                if up == "M" and i == 0:
                    sx, sy = p
                    segs.append(("M", *p))
                elif up in "ML":
                    segs.append(("L", *p))
                elif up == "C":
                    segs.append(("C", *p))
                    cx, cy = p[2], p[3]
                elif up == "S":
                    c1 = (2 * x - cx, 2 * y - cy) if prev in "CS" and prev else (x, y)
                    segs.append(("C", *c1, *p))
                    cx, cy = p[0], p[1]
                else:
                    q = (p[0], p[1]) if up == "Q" else (2 * x - cx, 2 * y - cy) if prev in "QT" and prev else (x, y)
                    ex, ey = p[-2], p[-1]
                    segs.append(("C", x + 2 / 3 * (q[0] - x), y + 2 / 3 * (q[1] - y),
                                 ex + 2 / 3 * (q[0] - ex), ey + 2 / 3 * (q[1] - ey), ex, ey))
                    cx, cy = q
                x, y = p[-2], p[-1]
            prev = up
    return [s for s in segs if all(map(math.isfinite, s[1:]))]


def moved(segs, m) -> list:
    if m == ID:
        return segs
    out = []
    for s in segs:
        pts = []
        for i in range(1, len(s), 2):
            pts += apply(m, s[i], s[i + 1])
        out.append((s[0], *pts))
    return out


def ellipse(cx, cy, rx, ry) -> list:
    kx, ky = rx * K, ry * K
    return [("M", cx + rx, cy), ("C", cx + rx, cy + ky, cx + kx, cy + ry, cx, cy + ry),
            ("C", cx - kx, cy + ry, cx - rx, cy + ky, cx - rx, cy), ("C", cx - rx, cy - ky, cx - kx, cy - ry, cx, cy - ry),
            ("C", cx + kx, cy - ry, cx + rx, cy - ky, cx + rx, cy), ("Z",)]


def rectangle(x, y, w, h, rx=0.0, ry=0.0) -> list:
    if rx <= 0 or ry <= 0:
        return [("M", x, y), ("L", x + w, y), ("L", x + w, y + h), ("L", x, y + h), ("Z",)]
    rx, ry = min(rx, w / 2), min(ry, h / 2)
    a, b = rx * (1 - K), ry * (1 - K)
    x1, y1 = x + w, y + h
    return [("M", x + rx, y), ("L", x1 - rx, y), ("C", x1 - a, y, x1, y + b, x1, y + ry), ("L", x1, y1 - ry),
            ("C", x1, y1 - b, x1 - a, y1, x1 - rx, y1), ("L", x + rx, y1), ("C", x + a, y1, x, y1 - b, x, y1 - ry),
            ("L", x, y + ry), ("C", x, y + b, x + a, y, x + rx, y), ("Z",)]


def bounds(segs):
    """Dokładny prostokąt ograniczający (z ekstremami krzywych); None = pusto."""
    xs, ys = [], []
    x = y = 0.0
    for s in segs:
        if s[0] == "Z":
            continue
        if s[0] == "C":
            for p0, p1, p2, p3, out in ((x, s[1], s[3], s[5], xs), (y, s[2], s[4], s[6], ys)):
                a, b, c = -p0 + 3 * p1 - 3 * p2 + p3, 2 * (p0 - 2 * p1 + p2), p1 - p0
                if abs(a) < 1e-12:
                    roots = [-c / b] if abs(b) > 1e-12 else []
                else:
                    disc = b * b - 4 * a * c
                    roots = [(-b + r) / (2 * a) for r in (math.sqrt(disc), -math.sqrt(disc))] if disc >= 0 else []
                for t in roots:
                    if 0 < t < 1:
                        u = 1 - t
                        out.append(u * u * u * p0 + 3 * u * u * t * p1 + 3 * u * t * t * p2 + t * t * t * p3)
        x, y = s[-2], s[-1]
        xs.append(x)
        ys.append(y)
    return (min(xs), min(ys), max(xs), max(ys)) if xs else None


def num(v: float) -> str:
    if v == int(v) and abs(v) < 1e9:
        return str(int(v))
    s = f"{v:.7g}"
    return s if "e" not in s else f"{v:.10f}".rstrip("0").rstrip(".") or "0"


_OPS = {"M": "m", "L": "l", "C": "c"}


def pdf(segs) -> str:
    return "\n".join("h" if s[0] == "Z" else " ".join([*map(num, s[1:]), _OPS[s[0]]]) for s in segs)


def has_area(segs) -> bool:
    """Czy wypełnienie ma co zamalować (linia prosta ma pole zerowe – część czytników rysuje ją wtedy jako włos)."""
    pts: list = []
    for s in [*segs, ("M", 0.0, 0.0)]:
        if s[0] != "M":
            pts += zip(s[1::2], s[2::2])
            continue
        if len(pts) > 2:
            x0, y0 = pts[0]
            fx, fy = max(((x - x0, y - y0) for x, y in pts), key=lambda d: d[0] * d[0] + d[1] * d[1])
            size = fx * fx + fy * fy
            if size > 0 and any(abs(fx * (y - y0) - fy * (x - x0)) > 1e-9 * size for x, y in pts):
                return True
        pts = [(s[1], s[2])]
    return False


def vertices(segs) -> list:
    """Wierzchołki dla znaczników (marker): (x, y, kierunek wejścia, kierunek wyjścia); brak kierunku = None."""
    out: list = []
    start = 0
    x = y = 0.0

    def direction(ax, ay, bx, by):
        return (bx - ax, by - ay) if abs(bx - ax) + abs(by - ay) > 1e-9 else None

    for s in segs:
        if s[0] == "M":
            start = len(out)
            x, y = s[1], s[2]
            out.append([x, y, None, None])
            continue
        if not out:
            continue
        if s[0] == "Z":
            fx, fy = out[start][0], out[start][1]
            d = direction(x, y, fx, fy)
            if d is not None:
                out[-1][3] = out[-1][3] or d
                out.append([fx, fy, d, out[start][3]])
            else:
                out[-1][3] = out[start][3]
            out[start][2] = out[-1][2]
            x, y = fx, fy
            continue
        pts = [(x, y)] + [(s[i], s[i + 1]) for i in range(1, len(s), 2)]
        d_out = next((d for p in pts[1:] if (d := direction(*pts[0], *p))), None)
        d_in = next((d for p in reversed(pts[:-1]) if (d := direction(*p, *pts[-1]))), None)
        out[-1][3] = out[-1][3] or d_out
        x, y = pts[-1]
        out.append([x, y, d_in, None])
    return [tuple(v) for v in out]


def flatten(segs, steps: int = 24) -> list:
    """Łamane (listy punktów) – dla tekstu na ścieżce."""
    lines: list = []
    x = y = 0.0
    for s in segs:
        if s[0] == "M":
            lines.append([(s[1], s[2])])
        elif not lines:
            continue
        elif s[0] == "Z":
            lines[-1].append(lines[-1][0])
            x, y = lines[-1][0]
            continue
        elif s[0] == "L":
            lines[-1].append((s[1], s[2]))
        else:
            for i in range(1, steps + 1):
                t = i / steps
                u = 1 - t
                lines[-1].append((u**3 * x + 3 * u * u * t * s[1] + 3 * u * t * t * s[3] + t**3 * s[5],
                                  u**3 * y + 3 * u * u * t * s[2] + 3 * u * t * t * s[4] + t**3 * s[6]))
        x, y = s[-2], s[-1]
    return lines
