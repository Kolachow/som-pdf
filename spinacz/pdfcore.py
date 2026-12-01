"""Operacje na dokumentach PDF – bez zależności od Qt.

Wszystkie wywołania PyMuPDF (fitz) w procesie programu odbywają się pod blokadą FITZ_LOCK
(MuPDF nie jest bezpieczny wielowątkowo). Miniatury i podglądy renderuje osobny proces
(renderproc.py), więc ciężkie strony nie blokują interfejsu.
"""
from __future__ import annotations

import itertools
import os
import re
import secrets
import sys
import threading
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING, Callable, Iterable, Sequence

from . import APP_ID, APP_NAME, conformance, i18n, importers
from .i18n import N_, tr
from .importers import IMAGE_EXTS, PDF_EXTS, Converted, ConvertError, Format

if TYPE_CHECKING:
    from .edit.overlay import Version


def load_pymupdf():
    """Wczytuje PyMuPDF (jeśli jeszcze nie) i podmienia nim zastępnik `fitz` w tym module."""
    global fitz
    import pymupdf
    fitz = pymupdf
    return pymupdf


class _LazyPyMuPDF:
    """Zastępnik modułu PyMuPDF wczytujący go przy pierwszym użyciu. Import trwa ok. 0,1–0,2 s, więc
    okno programu pojawia się szybciej; app.py wczytuje go w tle zaraz po pokazaniu okna (zanim
    użytkownik zdąży dodać plik). Wiele wątków naraz – bezpieczne (blokada importu Pythona)."""

    __slots__ = ()

    def __getattr__(self, name):
        return getattr(load_pymupdf(), name)


fitz = _LazyPyMuPDF()

FITZ_LOCK = threading.RLock()

SUPPORTED_EXTS = PDF_EXTS | IMAGE_EXTS

# Pliki mniejsze od tego progu wczytujemy do pamięci – nie blokujemy ich wtedy
# na dysku i można nadpisać plik źródłowy wynikiem.
IN_MEMORY_LIMIT = 300 * 1024 * 1024

# Ile stron wstawiać jednym wywołaniem insert_pdf (postęp i anulowanie między porcjami).
INSERT_CHUNK = 40

_uid_counter = itertools.count(1)
_sid_counter = itertools.count(1)


def new_uid() -> int:
    return next(_uid_counter)


def _log(msg: str) -> None:
    try:
        if sys.stderr:
            sys.stderr.write(msg + "\n")
    except Exception:
        pass


class PdfError(Exception):
    """Błąd z komunikatem gotowym do pokazania użytkownikowi (w języku bieżącym w chwili zgłoszenia)."""


class PasswordCancelled(PdfError):
    pass


# --------------------------------------------------------------------------
# Model
# --------------------------------------------------------------------------

@dataclass(eq=False)
class SourceDoc:
    sid: int
    path: str
    name: str
    doc: fitz.Document
    page_count: int
    page_sizes: list[tuple[float, float]]
    color_index: int
    file_size: int
    is_image: bool = False
    in_memory: bool = True
    data: "bytes | None" = None        # zawartość PDF w pamięci (dla procesu renderującego)
    password: "str | None" = None
    mtime_ns: int = 0
    fmt: str = "pdf"                   # format pliku (importers.FORMATS)
    notes: tuple[str, ...] = ()        # uwagi z zamiany na PDF (klucze NOTE_TEXTS)
    declared: tuple[str, ...] = ()     # deklarowana zgodność, np. ("PDF/A-2b",)
    signed: bool = False               # ma podpis cyfrowy
    # zmienione wersje stron (edycja): strona page_count + k dokumentu powstała według versions[k]; page_sizes też je ma
    versions: "list[Version]" = field(default_factory=list)

    @property
    def stem(self) -> str:
        return os.path.splitext(self.name)[0]

    def origin(self, page: int) -> int:
        """Strona pliku, z której powstała ta wersja (dla zwykłej strony – ona sama)."""
        while page >= self.page_count:
            page = self.versions[page - self.page_count].base
        return page

    def close(self) -> None:
        with FITZ_LOCK:
            try:
                self.doc.close()
            except Exception:
                pass
        self.data = None


@dataclass(frozen=True)
class PageItem:
    """Jedna strona w układanym dokumencie (odwołanie do strony pliku źródłowego)."""
    uid: int
    sid: int
    page: int                 # indeks strony w pliku źródłowym (od 0)
    rotation: int = 0         # dodatkowy obrót: 0/90/180/270
    cut_after: bool = False   # znacznik podziału za tą stroną

    @staticmethod
    def make(sid: int, page: int, rotation: int = 0) -> "PageItem":
        return PageItem(new_uid(), sid, page, rotation % 360)


# --------------------------------------------------------------------------
# Otwieranie plików
# --------------------------------------------------------------------------

PasswordCallback = Callable[[str, int], "str | None"]


def expand_paths(paths: Iterable[str]) -> list[str]:
    """Rozwija foldery do listy obsługiwanych plików (alfabetycznie)."""
    out: list[str] = []
    for p in paths:
        p = os.path.abspath(p)
        if os.path.isdir(p):
            try:
                names = sorted(os.listdir(p), key=str.lower)
            except OSError:
                names = []
            out += [os.path.join(p, n) for n in names
                    if os.path.splitext(n)[1].lower() in SUPPORTED_EXTS and os.path.isfile(os.path.join(p, n))]
        else:
            out.append(p)
    return out


# kod błędu zamiany → komunikat
_CONVERT_ERRORS = {
    "damaged": N_("Nie udało się otworzyć „{name}” – plik jest uszkodzony lub ma nieobsługiwany format."),
    "crashed": N_("Nie udało się przetworzyć „{name}”."),
    "unsupported": N_("„{name}”: ta odmiana formatu nie jest obsługiwana."),
    "too_big": N_("„{name}”: plik jest zbyt duży, żeby zamienić go na PDF."),
    "timeout": N_("„{name}”: zamiana na PDF trwała zbyt długo i została przerwana."),
}
_CONVERT_ERRORS["too_many"] = _CONVERT_ERRORS["memory"] = _CONVERT_ERRORS["too_big"]

NOTE_TEXTS = {
    "16bit": N_("Obraz 16-bitowy zapisano z 8 bitami na kolor."),
    "animation": N_("Dodano tylko pierwszą klatkę animacji."),
    "hdr": N_("Obraz HDR – kolory mogą wyglądać inaczej."),
    "svg_external": N_("Pominięto elementy wczytywane z innych plików."),
    "svg_partial": N_("Pominięto część efektów, których program nie obsługuje."),
    "fonts": N_("Część czcionek zastąpiono podobnymi."),
    "no_composite": N_("Plik zapisano bez podglądu złożonych warstw – strona może być pusta."),
}


def note_text(code: str) -> str:
    return tr(NOTE_TEXTS[code])


def can_open(path: str) -> bool:
    """Czy warto zaczynać zamianę – w przeciwnym razie open_source poda przyczynę."""
    try:
        return (os.path.splitext(path)[1].lower() in SUPPORTED_EXTS and os.path.isfile(path)
                and os.path.getsize(path) > 0)
    except OSError:
        return False


def convert_error(exc: ConvertError, name: str) -> PdfError:
    if os.path.splitext(name)[1].lower() in PDF_EXTS:
        return PdfError(tr("„{name}” ma rozszerzenie .pdf, ale jest uszkodzonym obrazem.", name=name))
    return PdfError(tr(_CONVERT_ERRORS.get(exc.code, _CONVERT_ERRORS["damaged"]), name=name))


def open_source(path: str, color_index: int, password_cb: "PasswordCallback | None" = None,
                prepared: "Converted | None" = None, fmt: "Format | None" = None) -> SourceDoc:
    """Otwiera plik PDF lub plik zamieniany na PDF. Rzuca PdfError z komunikatem w bieżącym języku.
    `prepared` – wynik zamiany (ConvertService), żeby nie robić jej tutaj; `fmt` – rozpoznany już format."""
    path = os.path.abspath(path)
    name = os.path.basename(path)
    ext = os.path.splitext(path)[1].lower()
    if os.path.isdir(path):
        raise PdfError(tr("„{path}” jest folderem.", path=path))
    if not os.path.isfile(path):
        raise PdfError(tr("Nie znaleziono pliku „{path}”.", path=path))
    if ext not in SUPPORTED_EXTS:
        raise PdfError(tr("„{name}” nie jest plikiem PDF ani obrazem.", name=name))
    try:
        st = os.stat(path)
        size, mtime = st.st_size, st.st_mtime_ns
    except OSError:
        size, mtime = 0, 0
    if size == 0:
        raise PdfError(tr("Plik „{name}” jest pusty (0 B).", name=name))

    fmt = fmt or importers.detect(path)
    is_image = fmt is not None and fmt.id != "pdf"
    in_memory = True
    data: "bytes | None" = None
    notes: tuple[str, ...] = ()
    with FITZ_LOCK:
        try:
            if is_image:
                converted = prepared or importers.convert(path, fmt)
                doc, notes = fitz.open("pdf", converted.pdf), converted.notes
            elif size <= IN_MEMORY_LIMIT:
                with open(path, "rb") as fh:
                    data = fh.read()
                doc = fitz.open(stream=data, filetype="pdf")
            else:
                doc = fitz.open(path, filetype="pdf")
                in_memory = False
        except PermissionError:
            raise PdfError(tr("Brak dostępu do pliku „{name}”. Może jest otwarty w innym programie?",
                              name=name))
        except Exception as exc:
            _log(f"open_source {path}: {exc!r}")
            if is_image:
                raise convert_error(exc if isinstance(exc, ConvertError) else ConvertError("damaged"), name)
            raise PdfError(tr("Nie udało się otworzyć „{name}”: plik jest uszkodzony lub to nie jest PDF.",
                              name=name))

        if not doc.is_pdf:
            doc.close()
            raise PdfError(tr("„{name}” ma rozszerzenie .pdf, ale nie jest dokumentem PDF.", name=name))

        password = None
        if doc.needs_pass:
            attempt = 0
            while True:
                pw = password_cb(name, attempt) if password_cb else None
                if pw is None:
                    doc.close()
                    raise PasswordCancelled(tr("Pominięto zabezpieczony plik „{name}”.", name=name))
                if doc.authenticate(pw):
                    password = pw
                    break
                attempt += 1

        count = doc.page_count
        if count == 0:
            doc.close()
            raise PdfError(tr("Plik „{name}” nie zawiera żadnych stron.", name=name))

        sizes: list[tuple[float, float]] = []
        for i in range(count):
            try:
                r = doc.load_page(i).rect
                sizes.append((max(r.width, 1.0), max(r.height, 1.0)))
            except Exception:
                sizes.append((595.0, 842.0))
        declared: tuple[str, ...] = ()
        signed = False
        if is_image:
            data = doc.tobytes()
        else:
            declared, signed = conformance.declared(doc), conformance.signed(doc)

    return SourceDoc(
        sid=next(_sid_counter), path=path, name=name, doc=doc, page_count=count,
        page_sizes=sizes, color_index=color_index, file_size=size, is_image=is_image,
        in_memory=in_memory, data=data, password=password, mtime_ns=mtime,
        fmt=fmt.id if fmt else "pdf", notes=tuple(n for n in notes if n in NOTE_TEXTS),
        declared=declared, signed=signed,
    )


def add_version(src: SourceDoc, version: "Version") -> int:
    """Nowa wersja strony; zwraca jej numer w dokumencie pliku. Rzuca wyjątek, gdy strony nie da się zmienić."""
    from .edit import overlay

    with FITZ_LOCK:
        if version in src.versions:
            return src.page_count + src.versions.index(version)
        pno = src.page_count + len(src.versions)
        try:
            overlay.add_version(src.doc, pno, version)
        except Exception:
            while overlay.page_count(src.doc) > pno:
                src.doc.delete_page(overlay.page_count(src.doc) - 1)
            raise
        src.page_sizes.append(src.page_sizes[version.base])
        src.versions.append(version)
    return pno


def file_changed(src: SourceDoc) -> bool:
    """Czy plik na dysku zmienił się od czasu wczytania."""
    try:
        st = os.stat(src.path)
    except OSError:
        return False
    return (st.st_mtime_ns, st.st_size) != (src.mtime_ns, src.file_size)


# --------------------------------------------------------------------------
# Renderowanie (używane przez proces renderujący i testy)
# --------------------------------------------------------------------------

MAX_RENDER_PIXELS = 48_000_000


def render_page(doc: fitz.Document, pno: int, zoom: float, clip=None) -> fitz.Pixmap:
    """Renderuje stronę w skali `zoom` (1.0 = 72 dpi), opcjonalnie tylko wycinek `clip`."""
    page = doc.load_page(pno)
    r = page.rect if clip is None else (fitz.Rect(clip) & page.rect)
    px = r.width * r.height * zoom * zoom
    if px > MAX_RENDER_PIXELS:
        zoom *= (MAX_RENDER_PIXELS / px) ** 0.5
    kw = {"clip": r} if clip is not None else {}
    return page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False, annots=True, **kw)


def render_page_fit(doc: fitz.Document, pno: int, long_side_px: int) -> fitz.Pixmap:
    page = doc.load_page(pno)
    r = page.rect
    zoom = long_side_px / max(r.width, r.height, 1.0)
    return page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False, annots=True)


def max_scale_for(w_pt: float, h_pt: float) -> float:
    """Największa skala (piksele na punkt), z jaką render_page wyrenderuje całą stronę."""
    return (MAX_RENDER_PIXELS / max(w_pt * h_pt, 1.0)) ** 0.5


# --------------------------------------------------------------------------
# Operacje na liście stron (czyste funkcje – łatwe do cofania i testowania)
# --------------------------------------------------------------------------

def move_items(items: Sequence[PageItem], uids: Iterable[int], target: int) -> list[PageItem]:
    """Przenosi strony o podanych uid tak, by stanęły przed pozycją `target`
    (liczoną w liście PRZED przeniesieniem, 0..len)."""
    uid_set = set(uids)
    target = max(0, min(target, len(items)))
    moving = [it for it in items if it.uid in uid_set]
    if not moving:
        return list(items)
    before = sum(1 for it in items[:target] if it.uid in uid_set)
    rest = [it for it in items if it.uid not in uid_set]
    pos = target - before
    return rest[:pos] + moving + rest[pos:]


def step_items(items: Sequence[PageItem], uids: Iterable[int], delta: int) -> list[PageItem]:
    """Przesuwa każdą zaznaczoną stronę o jedno miejsce (bez sklejania zaznaczenia w blok)."""
    out = list(items)
    sel = {i for i, it in enumerate(out) if it.uid in set(uids)}
    order = sorted(sel) if delta < 0 else sorted(sel, reverse=True)
    for r in order:
        j = r + (1 if delta > 0 else -1)
        if 0 <= j < len(out) and j not in sel:
            out[r], out[j] = out[j], out[r]
            sel.discard(r)
            sel.add(j)
    return out


def insert_items(items: Sequence[PageItem], new: Sequence[PageItem], target: int) -> list[PageItem]:
    target = max(0, min(target, len(items)))
    return list(items[:target]) + list(new) + list(items[target:])


def remove_items(items: Sequence[PageItem], uids: Iterable[int]) -> list[PageItem]:
    uid_set = set(uids)
    return [it for it in items if it.uid not in uid_set]


def rotate_items(items: Sequence[PageItem], uids: Iterable[int], delta: int) -> list[PageItem]:
    uid_set = set(uids)
    return [replace(it, rotation=(it.rotation + delta) % 360) if it.uid in uid_set else it for it in items]


def duplicate_items(items: Sequence[PageItem], uids: Iterable[int]) -> tuple[list[PageItem], list[int]]:
    """Wstawia kopię każdej zaznaczonej strony tuż za oryginałem. Zwraca (lista, uid kopii).
    Cięcie za stroną przechodzi na kopię, żeby podział pozostał w tym samym miejscu."""
    uid_set = set(uids)
    out: list[PageItem] = []
    copies: list[int] = []
    for it in items:
        if it.uid in uid_set:
            out.append(replace(it, cut_after=False))
            c = replace(it, uid=new_uid())
            out.append(c)
            copies.append(c.uid)
        else:
            out.append(it)
    return out, copies


def reverse_items(items: Sequence[PageItem], uids: "Iterable[int] | None" = None) -> list[PageItem]:
    """Odwraca kolejność wszystkich stron albo tylko zaznaczonych (na ich miejscach)."""
    if uids is None:
        return list(reversed(items))
    uid_set = set(uids)
    positions = [i for i, it in enumerate(items) if it.uid in uid_set]
    if len(positions) < 2:
        return list(items)
    out = list(items)
    picked = [items[i] for i in positions][::-1]
    for i, it in zip(positions, picked):
        out[i] = it
    return out


def toggle_cuts(items: Sequence[PageItem], uids: Iterable[int]) -> list[PageItem]:
    uid_set = set(uids)
    if items:
        uid_set.discard(items[-1].uid)   # za ostatnią stroną cięcie nie ma sensu
    sel = [it for it in items if it.uid in uid_set]
    # jeśli wszystkie zaznaczone mają cięcie – zdejmij, w przeciwnym razie ustaw
    value = not all(it.cut_after for it in sel) if sel else False
    return [replace(it, cut_after=value) if it.uid in uid_set else it for it in items]


def clear_cuts(items: Sequence[PageItem]) -> list[PageItem]:
    return [replace(it, cut_after=False) if it.cut_after else it for it in items]


def count_cuts(items: Sequence[PageItem]) -> int:
    return sum(1 for it in items[:-1] if it.cut_after)


def sort_by_source(items: Sequence[PageItem], source_order: Sequence[int],
                   sources: "dict[int, SourceDoc] | None" = None) -> list[PageItem]:
    rank = {sid: i for i, sid in enumerate(source_order)}
    return sorted(items, key=lambda it: (rank.get(it.sid, 1 << 30), _origin(it, sources or {})))


# --------------------------------------------------------------------------
# Zakresy stron i plany podziału
# --------------------------------------------------------------------------

class RangeError(PdfError):
    pass


_DASHES = re.compile(r"[‒–—−]")
# „do końca” w każdym języku (np. „5-koniec”, „5-end”, „5-Ende”, „5-конец”); \b we wzorcach str
# obejmuje litery Unicode, więc działa też cyrylica. Dłuższe słowa najpierw („fine” przed „fin”).
_END_WORD = re.compile(
    r"\b(" + "|".join(re.escape(w) for w in sorted(i18n.END_WORDS, key=len, reverse=True)) + r")\b",
    re.IGNORECASE)


def _parse_part(part: str, n: int) -> list[int]:
    p = part.strip().lower()
    if not p:
        return []
    p = _END_WORD.sub(str(n), p)
    m = re.fullmatch(r"(\d{0,9})\s*-\s*(\d{0,9})", p)
    if m:
        a = int(m.group(1)) if m.group(1) else 1
        b = int(m.group(2)) if m.group(2) else n
        if a < 1 or b < 1 or a > n or b > n:
            raise RangeError(tr("Zakres „{part}” wykracza poza strony 1–{n}.", part=part.strip(), n=n))
        step = 1 if b >= a else -1
        return list(range(a - 1, b - 1 + step, step))
    if re.fullmatch(r"\d{1,9}", p):
        v = int(p)
        if v < 1 or v > n:
            raise RangeError(tr("Strona {page} nie istnieje (dostępne 1–{n}).", page=v, n=n))
        return [v - 1]
    raise RangeError(tr("Nie rozumiem fragmentu „{part}”. Przykład: 1-3, 5, 8-", part=part.strip()[:30]))


def parse_groups(text: str, n: int) -> list[list[int]]:
    """'1-3, 4+7, 9-' → [[0,1,2],[3,6],[8..n-1]] (indeksy od 0).
    Grupy oddziela przecinek, średnik lub nowa linia; '+' łączy fragmenty w jedną grupę."""
    text = _DASHES.sub("-", text or "")
    groups: list[list[int]] = []
    for chunk in re.split(r"[,;\n]+", text):
        if not chunk.strip():
            continue
        g: list[int] = []
        for part in chunk.split("+"):
            g.extend(_parse_part(part, n))
        if g:
            groups.append(g)
    if not groups:
        raise RangeError(tr("Wpisz zakresy stron, np. 1-3, 4-6, 7-"))
    return groups


def parse_pages(text: str, n: int) -> list[int]:
    """Spłaszczona lista stron (bez powtórzeń, w kolejności wpisania)."""
    seen: set[int] = set()
    out: list[int] = []
    for g in parse_groups(text.replace(";", ",").replace("+", ","), n):
        for i in g:
            if i not in seen:
                seen.add(i)
                out.append(i)
    return out


def plan_each_page(n: int) -> list[list[int]]:
    return [[i] for i in range(n)]


def plan_every_n(n: int, k: int) -> list[list[int]]:
    k = max(1, int(k))
    return [list(range(i, min(i + k, n))) for i in range(0, n, k)]


def plan_equal_parts(n: int, parts: int) -> list[list[int]]:
    parts = max(1, min(int(parts), n))
    base, extra = divmod(n, parts)
    out, start = [], 0
    for i in range(parts):
        size = base + (1 if i < extra else 0)
        out.append(list(range(start, start + size)))
        start += size
    return out


def plan_cuts(items: Sequence[PageItem]) -> list[list[int]]:
    out: list[list[int]] = []
    cur: list[int] = []
    for i, it in enumerate(items):
        cur.append(i)
        if it.cut_after and i != len(items) - 1:
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    return out


def describe_group(g: Sequence[int]) -> str:
    """[0,1,2,5] → '1–3, 6'"""
    if not g:
        return ""
    parts = []
    start = prev = g[0]
    for v in list(g[1:]) + [None]:
        if v is not None and v == prev + 1:
            prev = v
            continue
        parts.append(f"{start + 1}" if start == prev else f"{start + 1}–{prev + 1}")
        if v is not None:
            start = prev = v
    return ", ".join(parts)


# --------------------------------------------------------------------------
# Nazwy plików
# --------------------------------------------------------------------------

_INVALID = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def sanitize_filename(name: str) -> str:
    name = _INVALID.sub("_", name).strip().rstrip(".")
    return name or tr("dokument", ctx="domyślna nazwa pliku")


# pole w nawiasach z atrybutem, indeksem, konwersją albo formatem ({nazwa.upper}, {nr!r}, {od:03}) – odrzucamy
_PATTERN_SPEC = re.compile(r"\{[^}]*[.\[!:]")
# pola pokazywane użytkownikowi: po polsku tylko w wersji polskiej (działają zawsze oba zestawy,
# zob. i18n.PATTERN_FIELDS)
_PATTERN_SHOWN_PL = ("nazwa", "nr", "od", "do")  # i18n: ignore – nazwy pól (składnia), nie tekst
_PATTERN_SHOWN_OTHER = ("name", "nr", "from", "to")


def pattern_field_tokens(lang: "str | None" = None) -> tuple[str, str, str, str]:
    """Pola wzorca nazw części w danym języku: ('{nazwa}', '{nr}', '{od}', '{do}') po polsku,
    w pozostałych językach ('{name}', '{nr}', '{from}', '{to}')."""
    shown = _PATTERN_SHOWN_PL if (lang or i18n.language()) == i18n.SOURCE else _PATTERN_SHOWN_OTHER
    name, nr, first, last = ("{" + f + "}" for f in shown)
    return name, nr, first, last


def _pattern_hint_kw() -> dict[str, str]:
    name, nr, first, last = pattern_field_tokens()
    return {"name_field": name, "nr_field": nr, "from_field": first, "to_field": last}


def _pattern_values(base: str, i: int, width: int, first: int, last: int) -> dict:
    """Wartości wszystkich aliasów pól wzorca (polskie i angielskie oraz dawne {n})."""
    canon = {"name": base, "nr": str(i).zfill(width), "n": i, "from": first, "to": last}
    values = {alias: canon[field] for alias, field in i18n.PATTERN_FIELDS.items() if field in canon}
    values.setdefault("n", i)
    return values


def split_names(pattern: str, base: str, groups: Sequence[Sequence[int]]) -> list[str]:
    """Nazwy plików części wg wzorca z polami {nazwa}/{name}, {nr}, {od}/{from}, {do}/{to}
    (oraz dawnym {n} – numer bez zer). Pusty wzorzec = domyślny w bieżącym języku. Rzuca RangeError."""
    pattern = (pattern or "").strip() or i18n.default_pattern()
    if _PATTERN_SPEC.search(pattern):
        raise RangeError(tr("Wzorzec nazwy może zawierać tylko pola {name_field}, {nr_field}, {from_field} "
                            "i {to_field}.", **_pattern_hint_kw()))
    width = max(2, len(str(len(groups))))
    names = []
    for i, g in enumerate(groups, 1):
        first = g[0] + 1 if g else 0
        last = g[-1] + 1 if g else 0
        try:
            stem = pattern.format(**_pattern_values(base, i, width, first, last))
        except Exception:
            raise RangeError(tr("Niepoprawny wzorzec nazwy – sprawdź nawiasy {braces} i nazwy pól "
                                "({name_field}, {nr_field}, {from_field}, {to_field}).",
                                braces="{ }", **_pattern_hint_kw()))
        stem = re.sub(r"\.pdf$", "", stem.strip(), flags=re.I)
        names.append(sanitize_filename(stem) + ".pdf")
    # zapobiegaj zduplikowanym nazwom (np. wzorzec bez {nr})
    seen: dict[str, int] = {}
    out = []
    for nm in names:
        key = nm.lower()
        if key in seen:
            seen[key] += 1
            stem, ext = os.path.splitext(nm)
            nm = f"{stem}_{seen[key]}{ext}"
        else:
            seen[key] = 1
        out.append(nm)
    return out


# --------------------------------------------------------------------------
# Zapis
# --------------------------------------------------------------------------

ProgressCallback = Callable[[int, int], None]


class Cancelled(Exception):
    pass


def _origin(it: PageItem, sources: "dict[int, SourceDoc]") -> int:
    src = sources.get(it.sid)
    return src.origin(it.page) if src is not None else it.page


def _runs(items: Sequence[PageItem], sources: "dict[int, SourceDoc]") -> list[list[PageItem]]:
    """Grupuje kolejne strony z tego samego pliku (rosnąco, ten sam obrót). Dwie wersje tej samej strony mają wspólne
    adnotacje, więc nie mogą trafić do jednej grupy."""
    runs: list[list[PageItem]] = []
    run: list[PageItem] = []
    for it in items:
        if (run and it.sid == run[-1].sid and it.page == run[-1].page + 1 and it.rotation == run[-1].rotation
                and _origin(it, sources) > _origin(run[-1], sources)):
            run.append(it)
        else:
            if run:
                runs.append(run)
            run = [it]
    if run:
        runs.append(run)
    return runs


def _to_pdf_space(page) -> "fitz.Matrix":
    """Przestrzeń get_links()/get_toc() strony -> surowe współrzędne PDF (obrót, CropBox, MediaBox)."""
    cb, mb = page.cropbox, page.mediabox
    return page.derotation_matrix * fitz.Matrix(1, 0, 0, -1, cb.x0, mb.y1 - cb.y0)


def _first_pages(items: Sequence[PageItem], sources: dict[int, SourceDoc]) -> "dict[tuple[int, int], int]":
    """Gdzie w wyniku leży (pierwszy raz) strona pliku."""
    first: dict[tuple[int, int], int] = {}
    for k, it in enumerate(items):
        first.setdefault((it.sid, _origin(it, sources)), k)
    return first


def _copy_links(out: fitz.Document, items: Sequence[PageItem], sources: dict[int, SourceDoc]) -> None:
    """Odtwarza linki (także wewnętrzne, z przeliczonymi numerami stron)."""
    from .edit import annots

    first_pos = _first_pages(items, sources)
    for k, it in enumerate(items):
        src = sources.get(it.sid)
        if src is None:
            continue
        try:
            spg = src.doc[it.page]
            links = spg.get_links()
        except Exception:
            continue
        for lnk in links:
            try:
                xref = lnk.get("xref", 0)
                lnk = {key: v for key, v in lnk.items() if key not in ("xref", "id")}
                kind = lnk.get("kind")
                named = False
                mine = annots.page_target(src.doc, xref)
                if mine is not None:                      # cel wybrany w edytorze: strona dowolnego pliku nowego dokumentu
                    tgt = first_pos.get(mine)
                    if tgt is None:
                        continue
                    lnk = {"kind": fitz.LINK_GOTO, "page": tgt, "to": fitz.Point(0, 0),
                           "from": fitz.Rect(lnk["from"]) * _to_pdf_space(spg) * out[k].transformation_matrix}
                    out[k].insert_link(lnk)
                    continue
                if kind == fitz.LINK_NAMED and lnk.get("page", -1) is not None and lnk.get("page", -1) >= 0:
                    kind = lnk["kind"] = fitz.LINK_GOTO
                    named = True              # cel nazwany: „to” jest już w surowych współrzędnych PDF
                if kind == fitz.LINK_GOTO:
                    tgt = first_pos.get((it.sid, lnk.get("page", -1)))
                    if tgt is None:
                        continue
                    if lnk.get("to") is not None:
                        p = fitz.Point(lnk["to"])
                        raw = p if named else p * _to_pdf_space(src.doc[lnk["page"]])
                        lnk["to"] = raw * out[tgt].transformation_matrix
                    lnk["page"] = tgt
                    lnk.pop("nameddest", None)
                elif kind not in (fitz.LINK_URI, fitz.LINK_LAUNCH, fitz.LINK_GOTOR):
                    continue
                # insert_link odwraca transformation_matrix strony wynikowej
                lnk["from"] = fitz.Rect(lnk["from"]) * _to_pdf_space(spg) * out[k].transformation_matrix
                out[k].insert_link(lnk)
            except Exception as exc:
                _log(f"link: {exc!r}")


def _copy_outline(out: fitz.Document, items: Sequence[PageItem], sources: dict[int, SourceDoc]) -> None:
    first_pos = _first_pages(items, sources)
    toc, seen = [], set()
    for it in items:
        if it.sid in seen:
            continue
        seen.add(it.sid)
        src = sources.get(it.sid)
        if src is None:
            continue
        try:
            entries = src.doc.get_toc(simple=False)
        except Exception:
            continue
        stack: list[int] = []        # poziomy zachowanych przodków
        for entry in entries:
            lvl, title, pno = entry[0], entry[1], entry[2]
            dest = entry[3] if len(entry) > 3 else None
            while stack and stack[-1] >= lvl:
                stack.pop()
            tgt = first_pos.get((it.sid, pno - 1))
            if tgt is None:
                continue
            row = [len(stack) + 1, title, tgt + 1]
            stack.append(lvl)
            to = dest.get("to") if isinstance(dest, dict) else None
            kind = dest.get("kind") if isinstance(dest, dict) else None
            if to is not None and kind in (fitz.LINK_GOTO, fitz.LINK_NAMED):
                try:
                    # cel nazwany: współrzędne są już surowe (PDF)
                    raw = (fitz.Point(to) if kind == fitz.LINK_NAMED
                           else fitz.Point(to) * _to_pdf_space(src.doc[pno - 1]))
                    opg = out[tgt]
                    q = raw * ~opg.rotation_matrix          # set_toc mnoży przez tę macierz ponownie
                    row.append({"kind": fitz.LINK_GOTO, "zoom": dest.get("zoom") or 0,
                                "to": fitz.Point(q.x, opg.cropbox.height - q.y)})
                except Exception:
                    pass
            toc.append(row)
    if toc:
        try:
            out.set_toc(toc)
        except Exception as exc:
            _log(f"toc: {exc!r}")


def _unmojibake(s: str) -> str:
    """PyMuPDF 1.28 zwraca nazwy załączników jako UTF-8 odczytane jako Latin-1."""
    try:
        return s.encode("latin-1").decode("utf-8")
    except UnicodeError:
        return s


def _copy_catalog_extras(out: fitz.Document, items: Sequence[PageItem], sources: dict[int, SourceDoc],
                         attach_sids: "set[int] | None" = None) -> None:
    sids = []
    for it in items:
        if it.sid not in sids:
            sids.append(it.sid)
    if len(sids) == 1:
        src = sources.get(sids[0])
        if src is not None:
            whole = [src.origin(it.page) for it in items] == list(range(src.page_count))
            try:
                if whole:
                    labels = src.doc.get_page_labels()
                    if labels:
                        out.set_page_labels(labels)
            except Exception as exc:
                _log(f"labels: {exc!r}")
            try:
                lang = src.doc.language
                if lang:
                    out.set_language(lang)
            except Exception:
                pass
    used_names: set[str] = set()
    for sid in sids:
        src = sources.get(sid)
        if src is None or (attach_sids is not None and sid not in attach_sids):
            continue
        try:
            names = src.doc.embfile_names()
        except Exception:
            continue
        for nm in names:
            try:
                info = src.doc.embfile_info(nm)
                nice = _unmojibake(nm)
                new, k = nice, 2
                while new in used_names:
                    new = f"{nice} ({k})"
                    k += 1
                used_names.add(new)
                out.embfile_add(new, src.doc.embfile_get(nm),
                                filename=_unmojibake(info.get("filename") or nm),
                                ufilename=_unmojibake(info.get("ufilename") or nm),
                                desc=_unmojibake(info.get("description") or info.get("desc") or ""))
            except Exception as exc:
                _log(f"embfile: {exc!r}")


# klucze strony, których insert_pdf nie kopiuje: grupa przezroczystości (bez niej mieszanie kolorów – np. CMYK – wychodzi
# inaczej), kolejność pól, przejście i czas pokazu, skale pomiarowe
_PAGE_KEYS = ("Group", "Tabs", "Trans", "Dur", "VP")


def _pdf(doc: fitz.Document):
    return fitz.mupdf.pdf_document_from_fz_document(doc)


def _copy_page_keys(out: fitz.Document, start: int, src: SourceDoc, pages: Sequence[int], graft) -> None:
    """Dopisuje stronom wstawionym od numeru start to, co pominęło insert_pdf (ta sama mapa przeszczepów)."""
    mu = fitz.mupdf
    dst_pdf, src_pdf = _pdf(out), _pdf(src.doc)
    for k, pno in enumerate(pages):
        try:
            old = mu.pdf_lookup_page_obj(src_pdf, pno)
            for key in _PAGE_KEYS:
                value = mu.pdf_dict_gets(old, key)
                if not mu.pdf_is_null(value):
                    new = mu.pdf_lookup_page_obj(dst_pdf, start + k)
                    mu.pdf_dict_puts(new, key, mu.pdf_graft_mapped_object(graft, value))
            # spis dopisanych obiektów – tylko nasz (inne programy potrafią tu trzymać kopię całej strony)
            mine = mu.pdf_dict_gets(old, "PieceInfo")
            mine = mu.pdf_dict_gets(mine, "SoMPDF") if mu.pdf_is_dict(mine) else mine
            if mu.pdf_is_dict(mine):
                new = mu.pdf_lookup_page_obj(dst_pdf, start + k)
                info = mu.pdf_new_dict(dst_pdf, 1)
                mu.pdf_dict_puts(info, "SoMPDF", mu.pdf_graft_mapped_object(graft, mine))
                mu.pdf_dict_puts(new, "PieceInfo", info)
                mu.pdf_dict_puts(new, "LastModified", mu.pdf_dict_gets(mine, "LastModified"))
        except Exception as exc:
            _log(f"page keys {src.name}: {exc!r}")


class _Layers:
    """Ustawienia warstw (OCProperties) wyniku. Bez nich warstwy ukryte w pliku źródłowym byłyby widoczne."""

    def __init__(self, out: fitz.Document) -> None:
        self.out = out
        self.groups: list = []                   # warstwy w wyniku
        self.off: list = []                      # … ukryte domyślnie
        self.locked: list = []
        self.order: list[tuple[str, list]] = []  # (nazwa pliku, drzewo)
        self.radio: list[list] = []              # grupy wykluczające się
        self.auto: list[tuple] = []              # (zdarzenie, kategorie, warstwy)

    def collect(self, src: SourceDoc, graft) -> None:
        """Warstwy użyte na skopiowanych stronach; wywołać, zanim zamknie się mapa przeszczepów."""
        mu = fitz.mupdf
        src_pdf, dst_pdf = _pdf(src.doc), _pdf(self.out)
        props = mu.pdf_dict_getp(mu.pdf_trailer(src_pdf), "Root/OCProperties")
        ocgs = mu.pdf_dict_gets(props, "OCGs")
        used: dict[int, object] = {}
        for i in range(mu.pdf_array_len(ocgs)):
            old = mu.pdf_array_get(ocgs, i)
            if not mu.pdf_is_indirect(old) or not mu.pdf_is_dict(old):
                continue
            size = mu.pdf_xref_len(dst_pdf)
            new = mu.pdf_graft_mapped_object(graft, old)
            if mu.pdf_to_num(new) < size:        # była już w wyniku = użyta na którejś ze stron
                used[mu.pdf_to_num(old)] = new
        if not used:
            return
        config = mu.pdf_dict_gets(props, "D")

        def members(array) -> list:
            found = (mu.pdf_array_get(array, i) for i in range(mu.pdf_array_len(array)))
            return [used[mu.pdf_to_num(o)] for o in found if mu.pdf_to_num(o) in used]

        def tree(array, depth: int = 0) -> list:
            found: list = []
            for i in range(mu.pdf_array_len(array) if depth < 32 else 0):
                o = mu.pdf_array_get(array, i)
                if mu.pdf_is_array(o):
                    sub = tree(o, depth + 1)
                    if any(not isinstance(x, str) for x in sub):
                        found.append(sub)
                elif mu.pdf_is_string(o):
                    found.append(mu.pdf_to_text_string(o))
                elif mu.pdf_to_num(o) in used:
                    found.append(used[mu.pdf_to_num(o)])
            return found

        base = mu.pdf_to_name(mu.pdf_dict_gets(config, "BaseState"))
        on = {mu.pdf_to_num(o) for o in members(mu.pdf_dict_gets(config, "ON"))}
        off = {mu.pdf_to_num(o) for o in members(mu.pdf_dict_gets(config, "OFF"))}
        for new in used.values():
            num = mu.pdf_to_num(new)
            self.groups.append(new)
            if num in off or (base == "OFF" and num not in on):
                self.off.append(new)
        self.locked += members(mu.pdf_dict_gets(config, "Locked"))
        self.order.append((src.name, tree(mu.pdf_dict_gets(config, "Order"))))
        radio = mu.pdf_dict_gets(config, "RBGroups")
        self.radio += filter(None, (members(mu.pdf_array_get(radio, i)) for i in range(mu.pdf_array_len(radio))))
        auto = mu.pdf_dict_gets(config, "AS")
        for i in range(mu.pdf_array_len(auto)):
            entry = mu.pdf_array_get(auto, i)
            names = mu.pdf_dict_gets(entry, "Category")
            self.auto.append((mu.pdf_to_name(mu.pdf_dict_gets(entry, "Event")),
                              [mu.pdf_to_name(mu.pdf_array_get(names, k)) for k in range(mu.pdf_array_len(names))],
                              members(mu.pdf_dict_gets(entry, "OCGs"))))

    def write(self) -> None:
        if not self.groups:
            return
        mu = fitz.mupdf
        pdf = _pdf(self.out)

        def array(values: Sequence):
            obj = mu.pdf_new_array(pdf, max(1, len(values)))
            for o in values:
                mu.pdf_array_push(obj, array(o) if isinstance(o, list)
                                  else mu.pdf_new_text_string(o) if isinstance(o, str) else o)
            return obj

        off = {mu.pdf_to_num(o) for o in self.off}
        trees = [(name, t) for name, t in self.order if t]
        config = mu.pdf_new_dict(pdf, 6)
        mu.pdf_dict_puts(config, "ON", array([o for o in self.groups if mu.pdf_to_num(o) not in off]))
        mu.pdf_dict_puts(config, "OFF", array(self.off))
        mu.pdf_dict_puts(config, "Order", array(trees[0][1] if len(trees) == 1 else [[n, *t] for n, t in trees]))
        if self.locked:
            mu.pdf_dict_puts(config, "Locked", array(self.locked))
        if self.radio:
            mu.pdf_dict_puts(config, "RBGroups", array(self.radio))
        entries = []
        for event, names, members in self.auto:
            if members:
                entry = mu.pdf_new_dict(pdf, 3)
                mu.pdf_dict_puts(entry, "Event", mu.pdf_new_name(event))
                mu.pdf_dict_puts(entry, "Category", array([mu.pdf_new_name(n) for n in names]))
                mu.pdf_dict_puts(entry, "OCGs", array(members))
                entries.append(entry)
        if entries:
            mu.pdf_dict_puts(config, "AS", array(entries))
        props = mu.pdf_new_dict(pdf, 2)
        mu.pdf_dict_puts(props, "OCGs", array(self.groups))
        mu.pdf_dict_puts(props, "D", config)
        mu.pdf_dict_puts(mu.pdf_dict_gets(mu.pdf_trailer(pdf), "Root"), "OCProperties", props)


def build_document(items: Sequence[PageItem], sources: dict[int, SourceDoc],
                   progress: "ProgressCallback | None" = None,
                   cancelled: "Callable[[], bool] | None" = None,
                   base_done: int = 0, total: "int | None" = None,
                   attach_sids: "set[int] | None" = None) -> fitz.Document:
    """Składa nowy dokument z listy stron. Wywołujący trzyma FITZ_LOCK."""
    from . import forms

    total = total if total is not None else len(items)
    out = fitz.open()
    done = base_done
    runs = _runs(items, sources)

    # Mapa przeszczepów (graft map) PyMuPDF dzieli wspólne zasoby (czcionki, obrazy) między
    # kolejnymi wstawieniami z tego samego pliku. Zamykamy ją („final”) dopiero przy ostatnim
    # fragmencie danego pliku albo gdy ta sama strona ma trafić do wyniku ponownie – wtedy
    # kopia musi dostać własne obiekty (adnotacje, pola formularzy).
    next_same: dict[int, "int | None"] = {}
    last_seen: dict[int, int] = {}
    for i in range(len(runs) - 1, -1, -1):
        sid = runs[i][0].sid
        next_same[i] = last_seen.get(sid)
        last_seen[sid] = i
    epoch_pages: dict[int, set[int]] = {}
    epoch: dict[int, int] = {}                # która z kolei kopia obiektów pliku
    layers = _Layers(out)
    fields = forms.Forms(out)
    own_cache: dict[tuple[int, int], bool] = {}

    def needs_own_copy(src: SourceDoc, pno: int) -> bool:
        """Strona z adnotacjami lub polami formularza musi mieć własne obiekty przy powtórzeniu.
        Pozostałe strony mogą dzielić treść i zasoby (linki odtwarzamy osobno)."""
        key = (src.sid, pno)
        if key not in own_cache:
            try:
                pg = src.doc[pno]
                own_cache[key] = pg.first_widget is not None or any(
                    a.type[0] != fitz.PDF_ANNOT_LINK for a in pg.annots())
            except Exception:
                own_cache[key] = True
        return own_cache[key]

    try:
        for i, run in enumerate(runs):
            sid = run[0].sid
            src = sources.get(sid)
            if src is None:
                raise PdfError(tr("Brakuje pliku źródłowego dla części stron."))
            pages = epoch_pages.setdefault(sid, set())
            pages.update(src.origin(it.page) for it in run if needs_own_copy(src, it.page))
            j = next_same[i]
            final = j is None or any(src.origin(it.page) in pages for it in runs[j])
            if final:
                epoch_pages[sid] = set()
            for k in range(0, len(run), INSERT_CHUNK):
                if cancelled and cancelled():
                    raise Cancelled()
                part = run[k:k + INSERT_CHUNK]
                start_count = out.page_count
                try:
                    out.insert_pdf(src.doc, from_page=part[0].page, to_page=part[-1].page,
                                   links=False, annots=True, widgets=False, final=0)
                except RuntimeError as exc:
                    _log(f"insert_pdf {src.name}: {exc!r}")
                    raise PdfError(tr("Nie udało się skopiować stron z „{name}”.", name=src.name))
                graft = out.Graftmaps[src.doc._graft_id].this
                _copy_page_keys(out, start_count, src, [it.page for it in part], graft)
                fields.copy(start_count, src.doc, sid, [it.page for it in part], graft, epoch.get(sid, 0), src.origin,
                            lambda text, name=src.name: _log(f"{name}: {text}"))
                rot = run[0].rotation
                if rot:
                    for pno in range(start_count, out.page_count):
                        pg = out[pno]
                        pg.set_rotation((pg.rotation + rot) % 360)
                done += len(part)
                if progress:
                    progress(done, total)
            if final:
                try:
                    layers.collect(src, out.Graftmaps[src.doc._graft_id].this)
                except Exception as exc:
                    _log(f"layers {src.name}: {exc!r}")
                out.Graftmaps[src.doc._graft_id] = None
                epoch[sid] = epoch.get(sid, 0) + 1
        if cancelled and cancelled():
            raise Cancelled()
        try:
            layers.write()
        except Exception as exc:
            _log(f"layers: {exc!r}")
        try:
            fields.write(_first_pages(items, sources))
            if any(own_cache.values()):
                forms.drop_stray_pages(out)
        except Exception as exc:
            _log(f"forms: {exc!r}")
        _copy_links(out, items, sources)
        _copy_outline(out, items, sources)
        _copy_catalog_extras(out, items, sources, attach_sids)
        try:
            conformance.drop_signatures(out)
        except Exception as exc:
            _log(f"signatures: {exc!r}")
    except BaseException:
        out.close()
        raise
    return out


def _metadata_for(items: Sequence[PageItem], sources: dict[int, SourceDoc], out_path: str) -> dict:
    meta: dict = {}
    sids = {it.sid for it in items}
    if len(sids) == 1:
        src = sources.get(next(iter(sids)))
        if src is not None:
            try:
                meta = {k: v for k, v in (src.doc.metadata or {}).items()
                        if k in ("author", "subject", "keywords") and v}
            except Exception:
                meta = {}
    meta.update({"title": os.path.splitext(os.path.basename(out_path))[0],
                 "producer": f"{APP_NAME} (PyMuPDF)", "creator": APP_NAME})
    return meta


def _create_temp(folder: str) -> str:
    """Tworzy pusty plik tymczasowy w folderze docelowym; brak uprawnień -> PermissionError od razu."""
    flags = os.O_RDWR | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOINHERIT", 0)
    for _ in range(50):
        tmp = os.path.join(folder, f"~{APP_ID.lower()}_{secrets.token_hex(6)}.pdf")
        try:
            os.close(os.open(tmp, flags, 0o600))
            return tmp
        except FileExistsError:
            continue
    raise PermissionError(folder)


def check_writable(folder: str) -> "str | None":
    """Zwraca komunikat błędu, jeśli do folderu nie da się zapisać (None = w porządku)."""
    if not os.path.isdir(folder):
        return None if os.path.isabs(folder) else tr("Podaj pełną ścieżkę folderu.")
    try:
        tmp = _create_temp(folder)
        os.remove(tmp)
        return None
    except PermissionError:
        return tr("Brak uprawnień do zapisu w folderze „{folder}”. Wybierz inny folder.", folder=folder)
    except OSError:
        return tr("Nie można użyć folderu „{folder}”.", folder=folder)


def _save_atomic(doc: fitz.Document, out_path: str, meta: "dict | None" = None,
                 finish: "Callable[[str], None] | None" = None) -> None:
    def write(tmp: str) -> None:
        with FITZ_LOCK:
            if meta:
                try:
                    doc.set_metadata(meta)
                except Exception:
                    pass
            doc.save(tmp, garbage=2, deflate=True, use_objstms=1)
        if finish is not None:
            finish(tmp)

    _write_atomic(out_path, write)


def _write_atomic(out_path: str, write: "Callable[[str], None]") -> None:
    """write(plik tymczasowy w folderze docelowym), potem zamiana w jednym kroku."""
    folder = os.path.dirname(os.path.abspath(out_path)) or "."
    base = os.path.basename(out_path)
    try:
        os.makedirs(folder, exist_ok=True)
        tmp = _create_temp(folder)
    except PermissionError:
        raise PdfError(tr("Brak uprawnień do zapisu w folderze „{folder}”. Wybierz inny folder.", folder=folder))
    except OSError:
        raise PdfError(tr("Nie można użyć folderu „{folder}” – sprawdź, czy ścieżka jest poprawna.",
                          folder=folder))
    try:
        write(tmp)
        try:
            os.replace(tmp, out_path)
        except PermissionError:
            raise PdfError(tr("Nie można zapisać „{name}” – plik jest otwarty w innym programie "
                              "albo brak uprawnień do folderu.", name=base))
        except OSError as exc:
            # opis błędu pochodzi z systemu (w języku systemu Windows)
            raise PdfError(tr("Nie można zapisać „{name}”: {reason}.", name=base, reason=exc.strerror or exc))
    except (PdfError, Cancelled):
        raise
    except PermissionError:
        raise PdfError(tr("Brak uprawnień do zapisu w folderze „{folder}”.", folder=folder))
    except Exception as exc:
        _log(f"save {out_path}: {exc!r}")
        raise PdfError(tr("Zapis „{name}” nie powiódł się. Sprawdź, czy na dysku jest wolne miejsce.",
                          name=base))
    finally:
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass


COPY_CHUNK = 4 * 1024 * 1024


def print_allowed(src: SourceDoc) -> bool:
    """Czy właściciel pliku pozwala go drukować (plik otwarty hasłem właściciela pozwala zawsze)."""
    with FITZ_LOCK:
        return bool(src.doc.permissions & fitz.PDF_PERM_PRINT)


def modify_allowed(src: SourceDoc) -> bool:
    """Czy właściciel pliku pozwala zmieniać treść stron (plik otwarty hasłem właściciela pozwala zawsze)."""
    with FITZ_LOCK:
        return bool(src.doc.permissions & fitz.PDF_PERM_MODIFY)


def is_owner_password(src: SourceDoc, password: str) -> bool:
    """Sprawdzane na osobnym egzemplarzu: nieudana próba nie może zepsuć otwartego dokumentu."""
    with FITZ_LOCK:
        try:
            doc = fitz.open(stream=src.data, filetype="pdf") if src.data is not None else fitz.open(src.path)
        except Exception:
            return False
        try:
            return bool(doc.authenticate(password) & 4)
        finally:
            doc.close()


def whole_source(items: Sequence[PageItem], sources: dict[int, SourceDoc]) -> "SourceDoc | None":
    """Plik, którego strony to dokładnie cały wynik, bez żadnych zmian – można go skopiować co do bajtu (zgodność
    z PDF/A i PDF/X, podpisy i cała reszta zostają). Pliki z hasłem lub uszkodzone składamy od nowa."""
    src = sources.get(items[0].sid) if items else None
    if src is None or src.is_image or src.password is not None or len(items) != src.page_count:
        return None
    if any(it.sid != src.sid or it.page != i or it.rotation % 360 for i, it in enumerate(items)):
        return None
    try:
        if src.doc.is_repaired or src.doc.xref_get_key(-1, "Encrypt")[0] != "null":
            return None
    except Exception:
        return None
    return src if src.data is not None or not file_changed(src) else None


def _copy_source(src: SourceDoc, out_path: str, progress, cancelled, finish=None) -> None:
    if finish is None and not file_changed(src):
        try:
            if os.path.samefile(src.path, out_path):
                return                     # ten sam, niezmieniony plik
        except OSError:
            pass

    def write(tmp: str) -> None:
        done = 0
        if src.data is not None:
            with open(tmp, "wb") as fh:
                fh.write(src.data)
        else:
            with open(src.path, "rb") as a, open(tmp, "wb") as b:
                while chunk := a.read(COPY_CHUNK):
                    if cancelled and cancelled():
                        raise Cancelled()
                    b.write(chunk)
                    done += len(chunk)
                    if progress:
                        progress(min(src.page_count, done * src.page_count // max(1, src.file_size)), src.page_count)
        if finish is not None:
            finish(tmp)

    _write_atomic(out_path, write)


def lost_claims(groups: Iterable[Sequence[PageItem]], sources: dict[int, SourceDoc]) -> "tuple[list[str], bool]":
    """Co przepada przy zapisie: deklarowane zgodności plików źródłowych i (czy) podpisy cyfrowe."""
    formats: list[str] = []
    signature = False
    for items in groups:
        if not items or whole_source(items, sources) is not None:
            continue
        for sid in dict.fromkeys(it.sid for it in items):
            src = sources.get(sid)
            if src is not None:
                formats += [x for x in src.declared if x not in formats]
                signature |= src.signed
    return formats, signature


def write_pdf(items: Sequence[PageItem], sources: dict[int, SourceDoc], out_path: str,
              progress: "ProgressCallback | None" = None,
              cancelled: "Callable[[], bool] | None" = None,
              finish: "Callable[[str], None] | None" = None) -> str:
    """finish(gotowy plik tymczasowy) – ostatnia zmiana, zanim plik stanie na swoim miejscu (podpis); bez FITZ_LOCK,
    bo może czekać na użytkownika. Zgłasza tylko PdfError albo Cancelled."""
    if not items:
        raise PdfError(tr("Dokument nie ma żadnych stron."))
    with FITZ_LOCK:
        whole = whole_source(items, sources)
    if whole is not None:
        _copy_source(whole, out_path, progress, cancelled, finish)
        return out_path
    with FITZ_LOCK:
        doc = build_document(items, sources, progress, cancelled)
        meta = _metadata_for(items, sources, out_path)
    try:
        if cancelled and cancelled():
            raise Cancelled()
        _save_atomic(doc, out_path, meta, finish)
    finally:
        with FITZ_LOCK:
            doc.close()
    return out_path


def write_split(groups: Sequence[Sequence[PageItem]], names: Sequence[str], folder: str,
                sources: dict[int, SourceDoc],
                progress: "ProgressCallback | None" = None,
                cancelled: "Callable[[], bool] | None" = None) -> list[str]:
    total = sum(len(g) for g in groups)
    done = 0
    written: list[str] = []
    attached: set[int] = set()
    for g, nm in zip(groups, names):
        if not g:
            continue
        if cancelled and cancelled():
            raise Cancelled()
        path = os.path.join(folder, nm)
        new_sids = {it.sid for it in g} - attached
        attached |= new_sids
        with FITZ_LOCK:
            whole = whole_source(g, sources)
            if whole is None:
                doc = build_document(g, sources, progress, cancelled, base_done=done, total=total,
                                     attach_sids=new_sids)
                try:
                    _save_atomic(doc, path, _metadata_for(g, sources, path))
                finally:
                    doc.close()
        if whole is not None:
            _copy_source(whole, path, None, cancelled)
        done += len(g)
        written.append(path)
    return written


# --------------------------------------------------------------------------
# Rozmiary plików
# --------------------------------------------------------------------------

# języki z kropką dziesiętną (pozostałe obsługiwane – pl, de, es, it, uk, ru – używają przecinka)
_DECIMAL_POINT_LANGS = {"en"}


def _decimal(v: float) -> str:
    s = f"{v:.1f}"
    return s if i18n.language() in _DECIMAL_POINT_LANGS else s.replace(".", ",")


def human_size(n: int) -> str:
    """Rozmiar pliku w bieżącym języku: „1,5 MB” / „1.5 MB” / „1,5 МБ”."""
    v = float(n)
    if v < 1024:
        return tr("{size} B", ctx="rozmiar pliku", size=int(v))
    v /= 1024
    if v < 1024:
        return tr("{size} KB", ctx="rozmiar pliku", size=_decimal(v))
    v /= 1024
    if v < 1024:
        return tr("{size} MB", ctx="rozmiar pliku", size=_decimal(v))
    return tr("{size} GB", ctx="rozmiar pliku", size=_decimal(v / 1024))
