"""Kolejność znaków w piśmie od prawej: algorytm Unicode (UAX #9) bez znaków sterujących kierunkiem – na papierze ich nie ma –
i droga odwrotna: od kolejności na papierze do kolejności czytania.

Poziomy parzyste idą od lewej, nieparzyste od prawej."""
from __future__ import annotations

import unicodedata
from functools import lru_cache

_PAIRS = {"(": ")", "[": "]", "{": "}", "<": ">", "«": "»", "‹": "›", "⁅": "⁆", "⟨": "⟩", "⟦": "⟧", "〈": "〉", "《": "》",
          "≤": "≥", "≪": "≫", "﴾": "﴿"}
_MIRROR = {**_PAIRS, **{b: a for a, b in _PAIRS.items()}}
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


def levels(text: str, rtl: bool) -> "list[int]":
    """Poziom każdego znaku (tekst w kolejności czytania, jeden wiersz)."""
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
    out = [base + (x != "L" if rtl is False and x == "R" else 0 if x == e else 2 if not rtl else 1) for x in t]
    i = n                                                   # L1
    while i and kind(text[i - 1]) in ("WS", "BN", "B", "S"):
        i -= 1
        out[i] = base
    return out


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


def visual(texts: "list[str]", rtl: bool) -> "list[int]":
    """Kolejność na papierze kawałków (znaków, połączeń liter) podanych w kolejności czytania."""
    whole = "".join(texts)
    if not rtl and not right_to_left(whole):
        return list(range(len(texts)))
    return reorder(_levels(texts, rtl))


def _levels(texts: "list[str]", rtl: bool) -> "list[int]":
    found, at, out = levels("".join(texts), rtl), 0, []
    for s in texts:
        out.append(found[at] if at < len(found) else int(rtl))
        at += len(s)
    return out


def logical(texts: "list[str]", rtl: bool) -> "list[int] | None":
    """Kolejność czytania kawałków podanych tak, jak leżą na papierze; None – nie da się jej odgadnąć."""
    n = len(texts)
    if not rtl and not right_to_left("".join(texts)):
        return list(range(n))
    for order in (_guess(texts, rtl, True), _guess(texts, rtl, False), list(range(n))[::-1], list(range(n))):
        for _ in range(6):                                  # poziomy z próby → kolejność → poziomy …
            found = _levels([texts[k] for k in order], rtl)
            if [order[i] for i in reorder(found)] == list(range(n)):
                return order
            mine = [0] * n
            for k, level in zip(order, found):
                mine[k] = level
            order = reorder(mine)
    return None


def _guess(texts: "list[str]", rtl: bool, joined_numbers: bool) -> "list[int]":
    kinds = [next((kind(c) for c in s if kind(c) not in _NEUTRAL), "ON") for s in texts]
    n = len(texts)

    def runs(inside, among) -> "list[tuple[int, int]]":
        """Odcinki od znaku z inside do znaku z inside, w których między nimi jest tylko among."""
        out, i = [], 0
        while i < n:
            if kinds[i] not in inside:
                i += 1
                continue
            end = j = i
            while j < n and (kinds[j] in inside or kinds[j] in among):
                if kinds[j] in inside:
                    end = j
                j += 1
            out.append((i, end + 1))
            i = end + 1
        return out

    neutral = {"ON", "WS", "CS", "ES", "ET", "NSM", "B", "S"}
    numbers = {"EN", "AN"}
    if rtl:
        order = list(range(n))[::-1]
        for a, b in runs({"L"}, neutral | numbers):         # łacińskie wstawki, razem z liczbami w środku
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


def mark(ch: str) -> bool:
    """Znak stawiany nad literą albo pod nią."""
    return unicodedata.category(ch) in ("Mn", "Me")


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


def plain(text: str) -> "tuple[str, int | None]":
    """Znaczenie znaku zapisanego gotowym kształtem i ten kształt."""
    if len(text) == 1 and ("יִ" <= text <= "﷿" or "ﹰ" <= text <= "ﻼ"):
        tag = unicodedata.decomposition(text).partition(" ")[0]
        return unicodedata.normalize("NFKC", text), _TAGS.get(tag)
    return text, None


def readable(texts: "list[str]", rtl: bool) -> "list[str]":
    """Znaczenie kawałków podanych w kolejności czytania: zwykłe litery zamiast gotowych kształtów, nawiasy w swoją stronę."""
    out = [plain(s)[0] if len(s) == 1 else s for s in texts]
    if not rtl and not right_to_left("".join(out)):
        return out
    found, at = levels("".join(out), rtl), 0
    for k, s in enumerate(out):
        if len(s) == 1 and found[at] % 2:
            out[k] = mirrored(s)
        at += len(s)
    return out
