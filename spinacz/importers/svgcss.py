"""Style SVG: arkusze CSS, kaskada, dziedziczenie, kolory, długości."""
from __future__ import annotations

import math
import re
from functools import lru_cache

from .svgpath import NUM

INHERITED = frozenset("""color fill fill-opacity fill-rule stroke stroke-width stroke-opacity stroke-linecap stroke-linejoin
stroke-miterlimit stroke-dasharray stroke-dashoffset font-family font-size font-style font-weight font-variant font-stretch
text-anchor letter-spacing word-spacing visibility clip-rule marker-start marker-mid marker-end paint-order writing-mode
dominant-baseline white-space direction color-interpolation-filters""".split())
_OWN = frozenset("""opacity clip-path mask filter display stop-color stop-opacity flood-color flood-opacity mix-blend-mode
overflow vector-effect text-decoration text-decoration-line baseline-shift alignment-baseline transform transform-origin
mask-type font marker background background-color isolation""".split())
_GEOMETRY = frozenset("x y cx cy r rx ry width height d".split())          # SVG 2: wymiary mogą być w CSS
ATTRIBUTES = INHERITED | _OWN - {"font", "marker", "background", "background-color"}

_COMMENT = re.compile(r"/\*.*?\*/", re.S)
_DECL = re.compile(r"""([-\w]+)\s*:\s*((?:[^;"'()]|"[^"]*"|'[^']*'|\((?:[^()"']|"[^"]*"|'[^']*'|\([^()]*\))*\))+)""")
_SIMPLE = re.compile(r"""(\*|[\w-]+)|\.([\w-]+)|\#([\w-]+)|\[\s*([\w:-]+)\s*(?:=\s*["']?([^"'\]]*)["']?\s*)?\]|(:[\w-]+(?:\([^)]*\))?|::[\w-]+)""")
_VAR = re.compile(r"var\(\s*(--[\w-]+)\s*(?:,\s*((?:[^()]|\([^()]*\))*))?\)")


_DYNAMIC = re.compile(r":(?:hover|focus|active|visited|link|any-link|target|checked|disabled|selection|before|after|host)|::", re.I)


def declarations(text: str) -> "list[tuple[str, str, bool]]":
    out = []
    for name, value in _DECL.findall(_COMMENT.sub("", text or "")):
        value = value.strip()
        low = value.lower()
        important = low.endswith("important") and "!" in low
        if important:
            value = value[:value.rindex("!")].strip()
        out.append((name if name.startswith("--") else name.lower(), value, important))
    return out


def _selector(text: str):
    """[(łącznik, (znacznik, klasy, id, atrybuty))] od lewej albo None (nieobsługiwany)."""
    parts = []
    comb = ""
    for tok in re.findall(r"[>+~]|[^\s>+~]+", text):
        if tok in "+~":
            return None
        if tok == ">":
            comb = ">"
            continue
        tag, classes, ids, attrs, pos = "", [], [], [], 0
        while pos < len(tok):
            m = _SIMPLE.match(tok, pos)
            if not m:
                return None
            pos = m.end()
            t, c, i, a, av, pseudo = m.groups()
            if t:
                tag = "" if t == "*" else t
            elif c:
                classes.append(c)
            elif i:
                ids.append(i)
            elif a:
                attrs.append((a, av if "=" in m.group() else None))
            elif pseudo == ":root":
                tag = "svg"
                attrs.append(("", None))                   # tylko element główny
            else:
                return None
        parts.append((comb or " ", (tag, frozenset(classes), frozenset(ids), tuple(attrs))))
        comb = ""
    return parts or None


class Sheet:
    def __init__(self) -> None:
        self.by_key: dict = {}
        self.count = 0
        self.skipped = False                               # reguły, których program nie rozumie
        self.fonts: set[str] = set()                       # czcionki dołączone do pliku (@font-face)

    def add(self, text: str, depth: int = 0) -> None:
        text = re.sub(r"<!--|-->", "", _COMMENT.sub("", text or "")) if not depth else text
        text = re.sub(r"@(?:import|charset|namespace)[^;{]*;", "", text)
        pos = 0
        while (i := text.find("{", pos)) >= 0:
            prelude = text[pos:i].strip()
            level, j = 1, i + 1
            while j < len(text) and level:
                level += {"{": 1, "}": -1}.get(text[j], 0)
                j += 1
            body = text[i + 1:j - 1]
            pos = j
            if prelude.startswith("@"):
                if depth < 4 and re.fullmatch(r"@media\s+(?:all|screen|only screen|print)(?:\s*,.*)?", prelude, re.S):
                    self.add(body, depth + 1)
                elif prelude.lower().startswith("@font-face"):
                    self.fonts |= {v.strip().strip("\"'").lower() for k, v, _ in declarations(body) if k == "font-family"}
                continue
            decls = declarations(body)
            for one in prelude.split(","):
                parts = _selector(one.strip())
                if parts is None and decls and one.strip() and not _DYNAMIC.search(one):
                    self.skipped = True
                if parts and decls:
                    tag, classes, ids, _ = parts[-1][1]
                    key = f"#{min(ids)}" if ids else f".{min(classes)}" if classes else tag or "*"
                    spec = (sum(len(p[1][2]) for p in parts), sum(len(p[1][1]) + len(p[1][3]) for p in parts),
                            sum(bool(p[1][0]) for p in parts))
                    self.by_key.setdefault(key, []).append((spec, self.count, parts, decls))
                    self.count += 1

    def match(self, el, tag: str, parents: dict) -> list:
        if not self.count:
            return []
        keys = [tag, "*"]
        if el.get("id"):
            keys.append("#" + el.get("id"))
        keys += ["." + c for c in (el.get("class") or "").split()]
        found = [r for k in keys for r in self.by_key.get(k, ()) if _matches(r[2], el, parents)]
        found.sort(key=lambda r: (r[0], r[1]))
        return found


def local(tag) -> str:
    return tag.rpartition("}")[2] if isinstance(tag, str) else ""


def _one(c, el, parents) -> bool:
    tag, classes, ids, attrs = c
    if tag and local(el.tag) != tag:
        return False
    if classes and not classes <= set((el.get("class") or "").split()):
        return False
    if ids and ids != {el.get("id")}:
        return False
    for name, value in attrs:
        if not name:
            if el in parents:
                return False
        elif el.get(name) is None or value is not None and el.get(name) != value:
            return False
    return True


def _matches(parts, el, parents) -> bool:
    if not _one(parts[-1][1], el, parents):
        return False
    if len(parts) == 1:
        return True
    up = parents.get(el)
    if parts[-1][0] == ">":
        return up is not None and _matches(parts[:-1], up, parents)
    while up is not None:
        if _matches(parts[:-1], up, parents):
            return True
        up = parents.get(up)
    return False


_FONT = re.compile(rf"((?:[\w-]+\s+)*?)({NUM}(?:px|pt|em|rem|%|mm|cm|in|pc)?)\s*(?:/\s*\S+\s*)?\s+(.+)$", re.S)
_SIZES = {"xx-small": 9.6, "x-small": 12.0, "small": 13.33, "medium": 16.0, "large": 19.2, "x-large": 25.6, "xx-large": 38.4}


_COLORS = frozenset(("color", "stop-color", "flood-color", "lighting-color"))
_NUMBERS = frozenset(("opacity", "fill-opacity", "stroke-opacity", "stop-opacity", "flood-opacity", "stroke-miterlimit"))
_LENGTHS = frozenset(("stroke-width", "stroke-dashoffset"))
_CHECKED = _COLORS | _NUMBERS | _LENGTHS | {"fill", "stroke"}
_WIDE = frozenset(("inherit", "initial", "unset", "revert", "revert-layer"))


def _light(v: str) -> str:
    """light-dark(a, b) → a (strona PDF jest jasna)."""
    for _ in range(8):
        i = v.find("light-dark(")
        if i < 0:
            break
        level, cut, j = 1, None, i + 11
        while j < len(v) and level:
            level += {"(": 1, ")": -1}.get(v[j], 0)
            if v[j] == "," and level == 1 and cut is None:
                cut = j
            j += 1
        v = v[:i] + v[i + 11:cut if cut is not None else max(i + 11, j - 1)].strip() + v[j:]
    return v


@lru_cache(4096)
def _valid(k: str, v: str) -> bool:
    """Czy wartość jest zrozumiała – tylko dla właściwości, których błędna wartość zmienia wygląd (_CHECKED)."""
    v = _light(v.strip())
    if "var(" in v or v.lower() in _WIDE:
        return True
    if k in ("fill", "stroke"):
        return valid_paint(v)
    if k in _COLORS:
        return color(v) is not None
    if k in _NUMBERS:
        return number(v, math.nan) == number(v, math.nan)
    if k in _LENGTHS:
        return length(v, 1.0, 1.0, None) is not None
    return True


def computed(el, tag: str, parent: dict, sheet: Sheet, parents: dict) -> dict:
    """Styl elementu: odziedziczone + własne (font-size jako liczba w pikselach)."""
    props: dict[str, str] = {}
    strong: dict[str, str] = {}
    for k, v in el.items():
        if k in ATTRIBUTES and (k not in _CHECKED or _valid(k, v)):
            props[k] = v.strip()
    sources = [r[3] for r in sheet.match(el, tag, parents)]
    if el.get("style"):
        sources.append(declarations(el.get("style")))
    for decls in sources:
        for k, v, important in decls:
            if k not in _CHECKED or _valid(k, v):          # nieznana wartość nie przesłania wcześniejszej dobrej
                (strong if important else props)[k] = v
    props.update(strong)

    if "font" in props and (m := _FONT.match(props.pop("font"))):
        for word in m[1].split():
            key = ("font-style" if word in ("italic", "oblique") else
                   "font-weight" if re.fullmatch(r"bold|bolder|lighter|[1-9]00", word) else
                   "font-variant" if word == "small-caps" else None)
            if key:
                props.setdefault(key, word)
        props.setdefault("font-size", m[2])
        props.setdefault("font-family", m[3])
    if "marker" in props:
        v = props.pop("marker")
        for k in ("marker-start", "marker-mid", "marker-end"):
            props.setdefault(k, v)

    out = {k: v for k, v in parent.items() if k in INHERITED or k.startswith("--")}
    size = parent.get("font-size", 16.0)
    for k, v in props.items():
        if k.startswith("--"):
            out[k] = v
    for k, v in props.items():
        if k.startswith("--"):
            continue
        for _ in range(8):
            if "var(" not in v:
                break
            v = _VAR.sub(lambda m: str(out.get(m[1], m[2] or "")).strip(), v)
        v = _light(v)
        if k == "font-size":
            low = v.lower()
            px = (_SIZES.get(low) or (size * 1.2 if low == "larger" else size / 1.2 if low == "smaller" else None)
                  or length(v, size, size, None))
            if px is not None and px >= 0:
                out[k] = px
        elif v in ("inherit", "unset") and k in INHERITED or v == "inherit":
            if k in parent:
                out[k] = parent[k]
        elif v in ("initial", "unset", "revert"):
            out.pop(k, None)
        elif k in INHERITED or k in _OWN or k in _GEOMETRY:
            if k in ("fill", "stroke") and not valid_paint(v):
                continue                                   # nieznana wartość = jakby jej nie było
            out[k] = v
    out.setdefault("font-size", 16.0)
    return out


_LENGTH = re.compile(rf"\s*({NUM})\s*([a-zA-Z%]*)\s*$")
_ABS = {"": 1.0, "px": 1.0, "pt": 4 / 3, "pc": 16.0, "mm": 96 / 25.4, "cm": 96 / 2.54, "in": 96.0, "q": 24 / 25.4}


def length(text, base: float = 0.0, em: float = 16.0, default: "float | None" = 0.0) -> "float | None":
    """Długość w jednostkach użytkownika; base – ile znaczy 100 %."""
    m = _LENGTH.match(text) if isinstance(text, str) else None
    if not m:
        return default
    v, unit = float(m[1]), m[2].lower()
    if not math.isfinite(v):
        return default
    if unit in _ABS:
        return v * _ABS[unit]
    rel = {"%": base / 100, "em": em, "ex": em * 0.5, "ch": em * 0.5, "rem": 16.0}.get(unit)
    return v * rel if rel is not None else default


def lengths(text, base: float = 0.0, em: float = 16.0) -> list[float]:
    out = []
    for part in re.split(r"[\s,]+", (text or "").strip()):
        v = length(part, base, em, None)
        if v is None:
            return out
        out.append(v)
    return out


def number(text, default: float = 1.0) -> float:
    m = _LENGTH.match(text) if isinstance(text, str) else None
    if not m or m[2] not in ("", "%") or not math.isfinite(float(m[1])):
        return default
    return float(m[1]) / (100 if m[2] else 1)


def fraction(text, default: float = 1.0) -> float:
    return min(1.0, max(0.0, number(text, default)))


# ---------------------------------------------------------------- kolory

_NAMES = """aliceblue f0f8ff antiquewhite faebd7 aqua 00ffff aquamarine 7fffd4 azure f0ffff beige f5f5dc bisque ffe4c4
black 000000 blanchedalmond ffebcd blue 0000ff blueviolet 8a2be2 brown a52a2a burlywood deb887 cadetblue 5f9ea0
chartreuse 7fff00 chocolate d2691e coral ff7f50 cornflowerblue 6495ed cornsilk fff8dc crimson dc143c cyan 00ffff
darkblue 00008b darkcyan 008b8b darkgoldenrod b8860b darkgray a9a9a9 darkgreen 006400 darkgrey a9a9a9 darkkhaki bdb76b
darkmagenta 8b008b darkolivegreen 556b2f darkorange ff8c00 darkorchid 9932cc darkred 8b0000 darksalmon e9967a
darkseagreen 8fbc8f darkslateblue 483d8b darkslategray 2f4f4f darkslategrey 2f4f4f darkturquoise 00ced1
darkviolet 9400d3 deeppink ff1493 deepskyblue 00bfff dimgray 696969 dimgrey 696969 dodgerblue 1e90ff firebrick b22222
floralwhite fffaf0 forestgreen 228b22 fuchsia ff00ff gainsboro dcdcdc ghostwhite f8f8ff gold ffd700 goldenrod daa520
gray 808080 grey 808080 green 008000 greenyellow adff2f honeydew f0fff0 hotpink ff69b4 indianred cd5c5c indigo 4b0082
ivory fffff0 khaki f0e68c lavender e6e6fa lavenderblush fff0f5 lawngreen 7cfc00 lemonchiffon fffacd lightblue add8e6
lightcoral f08080 lightcyan e0ffff lightgoldenrodyellow fafad2 lightgray d3d3d3 lightgreen 90ee90 lightgrey d3d3d3
lightpink ffb6c1 lightsalmon ffa07a lightseagreen 20b2aa lightskyblue 87cefa lightslategray 778899 lightslategrey 778899
lightsteelblue b0c4de lightyellow ffffe0 lime 00ff00 limegreen 32cd32 linen faf0e6 magenta ff00ff maroon 800000
mediumaquamarine 66cdaa mediumblue 0000cd mediumorchid ba55d3 mediumpurple 9370db mediumseagreen 3cb371
mediumslateblue 7b68ee mediumspringgreen 00fa9a mediumturquoise 48d1cc mediumvioletred c71585 midnightblue 191970
mintcream f5fffa mistyrose ffe4e1 moccasin ffe4b5 navajowhite ffdead navy 000080 oldlace fdf5e6 olive 808000
olivedrab 6b8e23 orange ffa500 orangered ff4500 orchid da70d6 palegoldenrod eee8aa palegreen 98fb98 paleturquoise afeeee
palevioletred db7093 papayawhip ffefd5 peachpuff ffdab9 peru cd853f pink ffc0cb plum dda0dd powderblue b0e0e6
purple 800080 rebeccapurple 663399 red ff0000 rosybrown bc8f8f royalblue 4169e1 saddlebrown 8b4513 salmon fa8072
sandybrown f4a460 seagreen 2e8b57 seashell fff5ee sienna a0522d silver c0c0c0 skyblue 87ceeb slateblue 6a5acd
slategray 708090 slategrey 708090 snow fffafa springgreen 00ff7f steelblue 4682b4 tan d2b48c teal 008080 thistle d8bfd8
tomato ff6347 turquoise 40e0d0 violet ee82ee wheat f5deb3 white ffffff whitesmoke f5f5f5 yellow ffff00
yellowgreen 9acd32 windowtext 000000 window ffffff canvastext 000000 canvas ffffff buttontext 000000""".split()
NAMED = {n: tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)) for n, h in zip(_NAMES[::2], _NAMES[1::2])}
_COLOR_FUNC = re.compile(r"(rgba?|hsla?|hwb|oklab|oklch|lab|lch|color|device-cmyk)\(([^()]*)\)", re.I)
_PIECE = re.compile(rf"({NUM})\s*(%|deg|rad|turn|grad)?")
_HEX = re.compile(r"#([0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3,4})(?![0-9a-fA-F])")
_URL = re.compile(r"""url\(\s*["']?\s*([^"')]*?)\s*["']?\s*\)""")


@lru_cache(4096)
def color(text: str, current=(0.0, 0.0, 0.0, 1.0)):
    """(r, g, b, krycie) w zakresie 0–1 albo None."""
    t = (text or "").strip()
    low = t.lower()
    if low == "currentcolor":
        return current
    if low == "transparent":
        return (0.0, 0.0, 0.0, 0.0)
    if m := _HEX.match(t):
        h = m[1]
        if len(h) < 6:
            h = "".join(c * 2 for c in h)
        v = [int(h[i:i + 2], 16) / 255 for i in range(0, len(h), 2)]
        return (*v[:3], v[3] if len(v) > 3 else 1.0)
    if m := _COLOR_FUNC.match(t):
        fn, args = m[1].lower(), m[2]
        if fn == "color":
            space, _, args = args.strip().partition(" ")
            if space not in ("srgb", "display-p3"):
                return None
        p = [(float(a), u) for a, u in _PIECE.findall(args)]
        if fn == "device-cmyk" and len(p) >= 4:
            c, mm, y, k = (min(1.0, max(0.0, a / 100 if u == "%" else a)) for a, u in p[:4])
            return ((1 - c) * (1 - k), (1 - mm) * (1 - k), (1 - y) * (1 - k), 1.0)
        if len(p) < 3:
            return None
        alpha = min(1.0, max(0.0, p[3][0] / (100 if p[3][1] == "%" else 1))) if len(p) > 3 else 1.0
        if fn.startswith("hsl"):
            hue = (p[0][0] * {"rad": 180 / math.pi, "turn": 360, "grad": 0.9}.get(p[0][1], 1) % 360) / 30
            s, ll = (min(1.0, max(0.0, p[i][0] / 100)) for i in (1, 2))
            a = s * min(ll, 1 - ll)
            return (*(ll - a * max(-1, min((n + hue) % 12 - 3, 9 - (n + hue) % 12, 1)) for n in (0, 8, 4)), alpha)
        if fn == "hwb":
            w, k = (min(1.0, max(0.0, p[i][0] / 100)) for i in (1, 2))
            if w + k >= 1:
                return (*(w / (w + k),) * 3, alpha)
            hue = p[0][0] * {"rad": 180 / math.pi, "turn": 360, "grad": 0.9}.get(p[0][1], 1) % 360 / 60
            pure = [min(1.0, max(0.0, abs((hue + d) % 6 - 3) - 1)) for d in (0, 4, 2)]
            return (*(c * (1 - w - k) + w for c in pure), alpha)
        if fn in ("oklab", "oklch", "lab", "lch"):
            return (*_lab(fn, p), alpha)
        full = 1 if fn == "color" else 255
        return (*(min(1.0, max(0.0, a / (100 if u == "%" else full))) for a, u in p[:3]), alpha)
    v = NAMED.get(low.split()[0] if low else "")
    return (*v, 1.0) if v else None


def _lab(fn: str, p) -> "tuple[float, float, float]":
    """oklab / oklch / lab / lch → sRGB."""
    ok = fn.startswith("ok")
    ll = p[0][0] / 100 if p[0][1] == "%" else p[0][0] / (1 if ok else 100)
    full = 0.4 if ok else 125.0 if fn == "lab" else 150.0
    if fn.endswith("ch"):
        c = p[1][0] / 100 * full if p[1][1] == "%" else p[1][0]
        hue = math.radians(p[2][0] * {"rad": 180 / math.pi, "turn": 360, "grad": 0.9}.get(p[2][1], 1))
        a, b = c * math.cos(hue), c * math.sin(hue)
    else:
        a, b = (v / 100 * full if u == "%" else v for v, u in p[1:3])
    if ok:
        lms = [(ll + x * a + y * b) ** 3 for x, y in ((0.3963377774, 0.2158037573), (-0.1055613458, -0.0638541728),
                                                      (-0.0894841775, -1.2914855480))]
        rows = ((4.0767416621, -3.3077115913, 0.2309699292), (-1.2684380046, 2.6097574011, -0.3413193965),
                (-0.0041960863, -0.7034186147, 1.7076147010))
    else:
        fy = (ll * 100 + 16) / 116
        f = (fy + a / 500, fy, fy - b / 200)
        xyz = [w * (t ** 3 if t ** 3 > 216 / 24389 else (116 * t - 16) / (24389 / 27)) for w, t in zip((0.96422, 1.0, 0.82521), f)]
        lms = xyz
        rows = ((3.1341359569, -1.6173863321, -0.4906619460), (-0.9787954765, 1.9162543773, 0.0334427376),
                (0.0719768178, -0.2289939390, 1.4053860578))
    rgb = (sum(k * v for k, v in zip(r, lms)) for r in rows)
    return tuple(min(1.0, max(0.0, 12.92 * v if v <= 0.0031308 else 1.055 * v ** (1 / 2.4) - 0.055)) for v in rgb)


def valid_paint(text: str) -> bool:
    return (text in ("none", "context-fill", "context-stroke") or text.startswith("url(") or color(text) is not None)


def url(text) -> "str | None":
    """Identyfikator z url(#id); None = brak; pusty napis = odwołanie na zewnątrz."""
    m = _URL.match(text.strip()) if isinstance(text, str) else None
    if not m:
        return None
    return m[1][1:] if m[1].startswith("#") else ""


def paint(text: str, style: dict):
    """("none",) | ("color", (r,g,b,a)) | ("url", id, zapasowy)"""
    t = (text or "").strip()
    current = color(style.get("color", "black")) or (0.0, 0.0, 0.0, 1.0)
    if t in ("none", ""):
        return ("none",)
    if t.startswith("url("):
        rest = t[t.index(")") + 1:].strip() if ")" in t else ""
        return ("url", url(t) or "", paint(rest, style) if rest else ("none",))
    c = color(t, current)
    return ("color", c) if c else ("none",)
