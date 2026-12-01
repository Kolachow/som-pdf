"""Wygląd widocznego znaku podpisu (tekst czcionką z systemu – w wątku okna)."""
from __future__ import annotations

from dataclasses import replace

from ..edit import annots as A
from ..editor import draw, typeset
from ..editor.notes import field_family
from ..editor.objects import RECT, TEXT, Obj

SIZE = (200.0, 56.0)
ACCENT, INK, SOFT = "#3B73B9", "#14213D", "#55606E"


def look(title: str, name: str, date: str, reason: str = "", size: "tuple[float, float]" = SIZE) -> "A.Look | None":
    """title – drobny napis nad nazwą. Wszystko zmniejsza się do ramki; None, gdy ramka jest zbyt mała."""
    w, h = size
    if w < 20 or h < 10:
        return None
    base = Obj(TEXT, 0, 0, 1, 1, font=field_family())
    lines = [(title, 7.0, False, SOFT), (name, 11.0, True, INK), (date, 7.5, False, INK)] + ([(reason, 7.5, False, SOFT)] if reason else [])
    made = []
    for text, pt, bold, color in lines:
        o = typeset.measured(replace(base, text=text.replace("\n", " "), size=pt, bold=bold, color=color))
        room = SIZE[0] - 14
        if o.w > room:
            o = typeset.measured(replace(o, size=max(4.0, pt * room / o.w)))
        made.append(o)
    total = sum(o.h for o in made)
    wide = max(o.w for o in made) + 14
    k = min(1.0 if size == SIZE else 3.0, h / (total + 8), w / wide)
    y, objs = (h - total * k) / 2, []
    for o in made:
        small = typeset.measured(replace(o, size=o.size * k))
        objs.append(replace(small, x=10 * k, y=y))
        y += o.h * k
    boxes = [Obj(RECT, 0.4, 0.4, w - 0.8, h - 0.8, fill="#FFFFFF", stroke=ACCENT, width=0.8),
             Obj(RECT, 0.4, 0.4, max(1.5, 3.2 * k), h - 0.8, fill=ACCENT, stroke="")]
    pool = typeset.FontPool()
    for o in objs:
        pool.add(o)
    body, resources = [], {}
    for o in boxes + objs:
        piece, res = draw.piece(o, (1.0, 0.0, 0.0, -1.0, 0.0, h), pool, draw.Images())
        body.append(piece.content)
        resources.update((r.name, r) for r in res)
    return A.Look(b"\n".join(body), (0.0, 0.0, w, h), resources=tuple(resources.values()))
