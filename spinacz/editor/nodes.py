"""Węzły ścieżki: przesuwanie, dodawanie i usuwanie (bez okien). Ścieżka to ((operator, liczby), …) z operatorami m l c h."""
from __future__ import annotations

import math

EPS = 1e-6


def ends(shape) -> "list[tuple[int, int]]":
    """Punkty ścieżki, przez które przechodzi: (element, pozycja w liczbach). Koniec leżący na początku figury pomijamy."""
    out = []
    start = None
    for i, (op, v) in enumerate(shape):
        if op == "m":
            start = i
            out.append((i, 0))
        elif op in "lc":
            if not (start is not None and _closing(shape, i, start)):
                out.append((i, len(v) - 2))
    return out


def _closing(shape, i: int, start: int) -> bool:
    """Czy element kończy figurę w punkcie, w którym się zaczęła."""
    last = i + 1 >= len(shape) or shape[i + 1][0] in "mh"
    v, s = shape[i][1], shape[start][1]
    return last and i > start + 1 and abs(v[-2] - s[0]) < EPS and abs(v[-1] - s[1]) < EPS


def _start_of(shape, i: int) -> int:
    while i > 0 and shape[i][0] != "m":
        i -= 1
    return i


def twin(shape, i: int) -> "int | None":
    """Element, który kończy się w punkcie początkowym i (zamknięta figura)."""
    if shape[i][0] != "m":
        return None
    k = i + 1
    while k < len(shape) and shape[k][0] in "lc":
        if _closing(shape, k, i):
            return k
        k += 1
    return None


def handles(shape, i: int) -> "list[tuple[int, int]]":
    """Punkty kontrolne krzywych po obu stronach węzła i."""
    out = []
    k = twin(shape, i) if shape[i][0] == "m" else i
    if k is not None and shape[k][0] == "c":
        out.append((k, 2))
    n = i + 1
    if n < len(shape) and shape[n][0] == "c":
        out.append((n, 0))
    return out


def moved(shape, point: "tuple[int, int]", x: float, y: float) -> tuple:
    """Ścieżka z punktem w nowym miejscu; węzeł zabiera ze sobą swoje punkty kontrolne."""
    i, k = point
    out = [list(s) for s in shape]
    v = list(out[i][1])
    dx, dy = x - v[k], y - v[k + 1]

    def shift(e: int, pos: int) -> None:
        w = list(out[e][1])
        w[pos] += dx
        w[pos + 1] += dy
        out[e][1] = tuple(w)

    shift(i, k)
    if k == len(v) - 2:                                     # węzeł, nie punkt kontrolny
        other = twin(shape, i)
        if other is not None:
            shift(other, len(out[other][1]) - 2)
        for e, pos in handles(shape, i):
            shift(e, pos)
    return tuple((op, v) for op, v in out)


def without(shape, i: int) -> "tuple | None":
    """Ścieżka bez węzła i; None, gdy nic by z niej nie zostało."""
    out = list(shape)
    if out[i][0] == "m":
        other = twin(shape, i)
        if i + 1 >= len(out) or out[i + 1][0] not in "lc":
            del out[i]
        else:
            end = out[i + 1][1][-2:]
            out[i] = ("m", end)
            if other is not None and other > i + 1:
                op, v = out[other]
                out[other] = (op, (*v[:-2], *end))
            del out[i + 1]
    else:
        # krzywa po usuniętym węźle zaczyna się tam, gdzie zaczynała się poprzednia
        if out[i][0] == "c" and i + 1 < len(out) and out[i + 1][0] == "c":
            a, b = out[i][1], out[i + 1][1]
            out[i + 1] = ("c", (*a[:2], *b[2:]))
        del out[i]
    out = _tidy(out)
    return tuple(out) if any(op in "lc" for op, _ in out) else None


def _tidy(shape) -> list:
    """Bez figur, z których został sam punkt."""
    out: list = []
    k = 0
    while k < len(shape):
        n = k + 1
        while n < len(shape) and shape[n][0] != "m":
            n += 1
        part = shape[k:n]
        if any(op in "lc" for op, _ in part):
            out += part
        k = n
    return out


def segments(shape):
    """(element, początek, liczby krzywej albo odcinka) – także odcinek, którym figura się zamyka (element h)."""
    cur = start = (0.0, 0.0)
    for i, (op, v) in enumerate(shape):
        if op == "m":
            cur = start = v
        elif op in "lc":
            yield i, cur, v
            cur = v[-2:]
        elif math.dist(cur, start) > EPS:
            yield i, cur, start
            cur = start


def point_at(a, v, t: float) -> "tuple[float, float]":
    if len(v) == 2:
        return a[0] + (v[0] - a[0]) * t, a[1] + (v[1] - a[1]) * t
    p = [a, v[:2], v[2:4], v[4:]]
    s = 1 - t
    return tuple(s ** 3 * p[0][k] + 3 * s * s * t * p[1][k] + 3 * s * t * t * p[2][k] + t ** 3 * p[3][k] for k in (0, 1))


def nearest(shape, x: float, y: float, measure) -> "tuple[float, int, float]":
    """(odległość, element, t) miejsca ścieżki najbliższego punktowi; measure(a, b) – odległość na ekranie."""
    best = (math.inf, -1, 0.0)
    for i, a, v in segments(shape):
        n = 1 if len(v) == 2 else 32
        if n == 1:
            dx, dy = v[0] - a[0], v[1] - a[1]
            d = dx * dx + dy * dy
            ts = [max(0.0, min(1.0, ((x - a[0]) * dx + (y - a[1]) * dy) / d)) if d else 0.0]
        else:
            ts = [k / n for k in range(n + 1)]
        for t in ts:
            got = measure(point_at(a, v, t), (x, y))
            if got < best[0]:
                best = (got, i, t)
    return best


def split(shape, i: int, t: float) -> "tuple[tuple, int]":
    """Nowy węzeł na elemencie i; (ścieżka, numer nowego węzła). Kształt się nie zmienia."""
    out = list(shape)
    a, v = next((a, v) for k, a, v in segments(shape) if k == i)
    if out[i][0] == "h":                                    # odcinek zamykający
        out.insert(i, ("l", point_at(a, v, t)))
        return tuple(out), i
    if out[i][0] == "l":
        out.insert(i, ("l", point_at(a, v, t)))
        return tuple(out), i

    def mid(p, q):
        return p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t
    p0, p1, p2, p3 = a, v[:2], v[2:4], v[4:]
    p01, p12, p23 = mid(p0, p1), mid(p1, p2), mid(p2, p3)
    p012, p123 = mid(p01, p12), mid(p12, p23)
    m = mid(p012, p123)
    out[i:i + 1] = [("c", (*p01, *p012, *m)), ("c", (*p123, *p23, *p3))]
    return tuple(out), i
