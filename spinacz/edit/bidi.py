"""Kolejność znaków w piśmie od prawej: algorytm Unicode (UAX #9) bez znaków sterujących kierunkiem – na papierze ich nie ma –
i droga odwrotna: od kolejności na papierze do kolejności czytania.

Poziomy parzyste idą od lewej, nieparzyste od prawej."""
from __future__ import annotations

import unicodedata
from functools import lru_cache

_PAIRS = {"(": ")", "[": "]", "{": "}", "<": ">", "«": "»", "‹": "›", "⁅": "⁆", "⟨": "⟩", "⟦": "⟧", "〈": "〉", "《": "》",
          "≤": "≥", "≪": "≫", "﴾": "﴿"}
_MIRROR = {**_PAIRS, **{b: a for a, b in _PAIRS.items()}}
OPENING = frozenset(_PAIRS)
_BRACKETS = {a: b for a, b in _PAIRS.items() if a in "([{⁅⟨⟦〈"}
_CLOSING = {b: a for a, b in _BRACKETS.items()}
_NEUTRAL = frozenset(("B", "S", "WS", "ON", "BN", "LRE", "LRO", "RLE", "RLO", "PDF", "LRI", "RLI", "FSI", "PDI"))


def kind(ch: str) -> str:
    return unicodedata.bidirectional(ch) or "L"


def mirrored(ch: str) -> str:
    return _MIRROR.get(ch, ch)


def right_to_left(text: str) -> bool:
    """Czy jest tu pismo od prawej."""
    return any(kind(c) in ("R", "AL") for c in text if c > "։")


def direction(text: str) -> str:
    """Kierunek wiersza albo akapitu: tego pisma, którego jest więcej wyrazów; pierwszego wyrazu nie znamy, bo to kolejność
    na papierze."""
    if not right_to_left(text):
        return "L"
    left = right = 0
    for word in text.split():
        kinds = {kind(c) for c in word}
        right += bool(kinds & {"R", "AL"})
        left += "L" in kinds and not kinds & {"R", "AL"}
    return "R" if right >= left else "L"


def levels(text: str, rtl: bool, before: str = "", after: str = "") -> "list[int]":
    """Poziom każdego znaku wiersza (tekst w kolejności czytania); before, after – co w akapicie przed nim i po nim."""
    out = _resolved(before + text + after, rtl)[len(before):len(before) + len(text)]
    i = len(text)                                           # L1
    while i and kind(text[i - 1]) in ("WS", "BN", "B", "S"):
        i -= 1
        out[i] = int(rtl)
    return out


def _resolved(text: str, rtl: bool) -> "list[int]":
    """Poziomy znaków akapitu."""
    base = 1 if rtl else 0
    e = "R" if rtl else "L"
    t = [kind(c) for c in text]
    n = len(t)
    if not rtl and not any(x in ("R", "AL", "AN") for x in t):
        return [0] * n
    prev = e                                                # W1
    for i in range(n):
        if t[i] == "NSM":
            t[i] = prev
        prev = t[i]
    strong = e                                              # W2, W3
    for i in range(n):
        if t[i] in ("L", "R", "AL"):
            strong = t[i]
        elif t[i] == "EN" and strong == "AL":
            t[i] = "AN"
    t = ["R" if x == "AL" else x for x in t]
    for i in range(1, n - 1):                               # W4
        if t[i] == "ES" and t[i - 1] == t[i + 1] == "EN":
            t[i] = "EN"
        elif t[i] == "CS" and t[i - 1] == t[i + 1] and t[i - 1] in ("EN", "AN"):
            t[i] = t[i - 1]
    i = 0                                                   # W5
    while i < n:
        j = i
        while j < n and t[j] == "ET":
            j += 1
        if j > i:
            if i and t[i - 1] == "EN" or j < n and t[j] == "EN":
                t[i:j] = ["EN"] * (j - i)
            i = j
        else:
            i += 1
    t = ["ON" if x in ("ES", "ET", "CS") else x for x in t]  # W6
    strong = e                                              # W7
    for i in range(n):
        if t[i] in ("L", "R"):
            strong = t[i]
        elif t[i] == "EN" and strong == "L":
            t[i] = "L"
    _brackets(text, t, e)                                   # N0
    i = 0                                                   # N1, N2
    while i < n:
        j = i
        while j < n and t[j] in _NEUTRAL:
            j += 1
        if j > i:
            before = e if not i else "R" if t[i - 1] in ("EN", "AN") else t[i - 1]
            after = e if j == n else "R" if t[j] in ("EN", "AN") else t[j]
            t[i:j] = [before if before == after else e] * (j - i)
            i = j
        else:
            i += 1
    return [base + (x != "L" if rtl is False and x == "R" else 0 if x == e else 2 if not rtl else 1) for x in t]


def _brackets(text: str, t: "list[str]", e: str) -> None:
    stack: "list[tuple[str, int]]" = []
    pairs: "list[tuple[int, int]]" = []
    for i, c in enumerate(text):
        if t[i] != "ON":
            continue
        if c in _BRACKETS:
            stack.append((_BRACKETS[c], i))
        elif c in _CLOSING:
            for k in range(len(stack) - 1, -1, -1):
                if stack[k][0] == c:
                    pairs.append((stack[k][1], i))
                    del stack[k:]
                    break

    def strong(x: str) -> str:
        return "R" if x in ("R", "EN", "AN") else x
    for a, b in sorted(pairs):
        inside = {strong(x) for x in t[a + 1:b] if strong(x) in ("L", "R")}
        if not inside:
            continue
        if e in inside:
            new = e
        else:
            before = next((strong(t[i]) for i in range(a - 1, -1, -1) if strong(t[i]) in ("L", "R")), e)
            new = before if before in inside else e
        t[a] = t[b] = new


def reorder(found: "list[int]") -> "list[int]":
    """Numery znaków od lewej do prawej (L2)."""
    order = list(range(len(found)))
    for level in range(max(found, default=0), 0, -1):
        i = 0
        while i < len(order):
            j = i
            while j < len(order) and found[order[j]] >= level:
                j += 1
            if j > i:
                order[i:j] = order[i:j][::-1]
                i = j
            else:
                i += 1
    return order


def levels_of(texts: "list[str]", rtl: bool, before: str = "", after: str = "") -> "list[int]":
    """Poziomy kawałków (znaków, połączeń liter) podanych w kolejności czytania."""
    found, at, out = levels("".join(texts), rtl, before, after), 0, []
    for s in texts:
        out.append(found[at] if at < len(found) else int(rtl))
        at += len(s)
    return out


def logical(texts: "list[str]", rtl: bool, before: str = "", after: str = "") -> "list[int] | None":
    """Kolejność czytania kawałków wiersza podanych tak, jak leżą na papierze; None – nie da się jej odgadnąć."""
    n = len(texts)
    if not rtl and not right_to_left("".join(texts)):
        return list(range(n))
    full = [k for k, s in enumerate(texts) if s]
    if len(full) < n:                                       # puste o niczym nie świadczą: idą za sąsiadem
        order = logical([texts[k] for k in full], rtl, before, after)
        if order is None:
            return None
        out = []
        for k in (full[i] for i in order):
            out.append(k)
            while out[-1] + 1 < n and not texts[out[-1] + 1]:
                out.append(out[-1] + 1)
        return [*range(full[0] if full else n), *out]
    for order in (_guess(texts, rtl, True, True), _guess(texts, rtl, True, False), _guess(texts, rtl, False, True),
                  list(range(n))[::-1], list(range(n))):
        for _ in range(6):                                  # poziomy z próby → kolejność → poziomy …
            found = levels_of([texts[k] for k in order], rtl, before, after)
            if [order[i] for i in reorder(found)] == list(range(n)):
                return order
            mine = [0] * n
            for k, level in zip(order, found):
                mine[k] = level
            order = reorder(mine)
    return None


def _named(texts: "list[str]", kinds: "list[str]", a: int, b: int) -> int:
    """Koniec łacińskiej wstawki: liczba za nią należy do niej po nazwie („Windows 11”), ale nie po skrócie jednostki,
    który stoi za liczbą („16 GB” wygląda na papierze tak samo jak „GB 16”)."""
    last = max(k for k in range(a, b) if kinds[k] == "L")
    if last + 1 == b:
        return b
    first = last
    while first > a and kinds[first - 1] == "L":
        first -= 1
    return b if sum(len(s) for s in texts[first:last + 1]) > 3 else last + 1


def _guess(texts: "list[str]", rtl: bool, joined_numbers: bool, brackets: bool) -> "list[int]":
    kinds = [next((kind(c) for c in s if kind(c) not in _NEUTRAL), "ON") for s in texts]
    n = len(texts)

    def runs(inside, among, tail=frozenset()) -> "list[tuple[int, int]]":
        """Odcinki od znaku z inside do znaku z inside albo tail, w których między nimi jest tylko among."""
        out, i = [], 0
        while i < n:
            if kinds[i] not in inside:
                i += 1
                continue
            end = j = i
            while j < n and (kinds[j] in inside or kinds[j] in among):
                if kinds[j] in inside or kinds[j] in tail:
                    end = j
                j += 1
            out.append((i, end + 1))
            i = end + 1
        return out

    def whole(a: int, b: int) -> "tuple[int, int]":
        """Odcinek razem z nawiasami, których druga połowa jest w środku."""
        def lacks(k: int) -> bool:
            inside = texts[a:b]
            return brackets and 0 <= k < n and texts[k] in (_CLOSING if k >= b else _BRACKETS) and inside.count(mirrored(texts[k])) > inside.count(texts[k])
        while lacks(a - 1):
            a -= 1
        while lacks(b):
            b += 1
        return a, b

    neutral = {"ON", "WS", "CS", "ES", "ET", "NSM", "B", "S"}
    numbers = {"EN", "AN"}
    if rtl:
        order = list(range(n))[::-1]
        for a, b in runs({"L"}, neutral | numbers, numbers if joined_numbers else frozenset()):   # łacińskie wstawki z liczbami
            b = _named(texts, kinds, a, b)
            a, b = whole(a, b)
            order[n - b:n - a] = range(a, b)
        for a, b in runs(numbers, {"CS", "ES", "ET"} if joined_numbers else set()):
            while a and kinds[a - 1] == "ET":
                a -= 1
            while b < n and kinds[b] == "ET":
                b += 1
            order[n - b:n - a] = range(a, b) if order[n - b:n - a] == list(range(a, b))[::-1] else order[n - b:n - a]
        return order
    order = list(range(n))
    for a, b in runs({"R", "AL"}, neutral | numbers):
        a, b = whole(a, b)
        mine = list(range(a, b))[::-1]
        for c, d in runs(numbers, {"CS", "ES", "ET"} if joined_numbers else set()):
            if a <= c and d <= b:
                mine[b - d:b - c] = range(c, d)
        order[a:b] = mine
    return order


# ---- litery łączone ------------------------------------------------------------------------------

ISOLATED, FINAL, INITIAL, MEDIAL = range(4)
_TAGS = {"<isolated>": ISOLATED, "<final>": FINAL, "<initial>": INITIAL, "<medial>": MEDIAL}


@lru_cache(1)
def _forms() -> "tuple[dict[str, set[int]], dict[tuple[str, int], str]]":
    """Jakie kształty ma litera i który znak zapisuje dany kształt."""
    have: "dict[str, set[int]]" = {}
    code: "dict[tuple[str, int], str]" = {}
    for u in (*range(0xFB50, 0xFDFE), *range(0xFE70, 0xFEFD)):
        tag, _, rest = unicodedata.decomposition(chr(u)).partition(" ")
        if tag in _TAGS and rest:
            base = "".join(chr(int(x, 16)) for x in rest.split())
            if len(base) == 1:
                have.setdefault(base, set()).add(_TAGS[tag])
            code.setdefault((base, _TAGS[tag]), chr(u))
    return have, code


# znaki stawiane nad literami, które w plikach bywają zapisane jako osobne (z odstępem)
_SPACED = {c: s[1:] for c in map(chr, (*range(0xFC5E, 0xFC64), *range(0xFE70, 0xFE80)))
           if (s := unicodedata.normalize("NFKC", c)) != c and s[0] == " "}


def mark(ch: str) -> bool:
    """Znak stawiany nad literą albo pod nią."""
    return unicodedata.category(ch) in ("Mn", "Me")


def above(text: str) -> bool:
    """Same znaki stawiane nad literami (albo pod nimi) pisma od prawej."""
    return bool(text) and all(mark(c) and ("\u0591" <= c <= "\u08ff" or c == "\ufb1e") or c in _SPACED for c in text)


def _right(ch: str) -> bool:
    """Czy litera łączy się z poprzednią."""
    return ch in "ـ‍" or FINAL in _forms()[0].get(ch, ())


def _left(ch: str) -> bool:
    """Czy litera łączy się z następną."""
    return ch in "ـ‍" or bool(_forms()[0].get(ch, set()) & {INITIAL, MEDIAL})


def cursive(ch: str) -> bool:
    """Litera, której kształt zależy od sąsiednich."""
    return ch in _forms()[0] or ch == "ـ"


def letters(ch: str) -> bool:
    """Litera pisma łączonego – także tego, którego kształtów nie znamy."""
    return cursive(ch) or kind(ch) == "AL" and ch.isalpha() or "߀" <= ch <= "߿"


def shapes(word: str) -> "list[int]":
    """Kształt każdej litery wyrazu (kolejność czytania); znaki nad literami się nie liczą."""
    bare = [i for i, c in enumerate(word) if not mark(c)]
    out = [ISOLATED] * len(word)
    for k, i in enumerate(bare):
        before = k > 0 and _left(word[bare[k - 1]]) and _right(word[i])
        after = k + 1 < len(bare) and _left(word[i]) and _right(word[bare[k + 1]])
        out[i] = MEDIAL if before and after else FINAL if before else INITIAL if after else ISOLATED
    return out


def form(found: "list[int]", text: str, start: int, end: int) -> int:
    """Kształt połączenia liter [start, end) w wyrazie, którego litery mają kształty found."""
    bare = [i for i in range(start, end) if not mark(text[i])] or [start]
    before, after = found[bare[0]] in (FINAL, MEDIAL), found[bare[-1]] in (INITIAL, MEDIAL)
    return MEDIAL if before and after else FINAL if before else INITIAL if after else ISOLATED


def ready(ch: str, shape: int) -> str:
    """Znak, który zapisuje gotowy kształt litery; pusty – takiego nie ma."""
    return _forms()[1].get((ch, shape), "")


def plain(text: str) -> "tuple[str, int | None]":
    """Znaczenie znaku zapisanego gotowym kształtem i ten kształt."""
    if text in _SPACED:
        return _SPACED[text], None
    if len(text) == 1 and ("יִ" <= text <= "﷿" or "ﹰ" <= text <= "ﻼ"):
        tag = unicodedata.decomposition(text).partition(" ")[0]
        return unicodedata.normalize("NFKC", text), _TAGS.get(tag)
    return text, None


def readable(texts: "list[str]", rtl: bool, drawn=lambda k: True, before: str = "", after: str = "") -> "list[str]":
    """Znaczenie kawałków podanych w kolejności czytania: zwykłe litery zamiast gotowych kształtów, nawiasy w swoją stronę
    (drawn(k) – czy plik podaje kawałek k tak, jak jest narysowany)."""
    out = [plain(s)[0] if len(s) == 1 else s for s in texts]
    if not rtl and not right_to_left("".join(out)):
        return out
    found, at = levels("".join(out), rtl, before, after), 0
    for k, s in enumerate(out):
        if len(s) == 1 and found[at] % 2 and mirrored(s) != s and drawn(k):
            out[k] = mirrored(s)
        at += len(s)
    return out
