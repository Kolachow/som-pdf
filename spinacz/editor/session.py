"""Stan edycji: obiekty każdej strony (dopisane i zmienione oryginalne) i historia zmian (bez okien). Na koniec zmienione
strony stają się nowymi wersjami: najpierw zmieniona treść (delta), na niej dopisane obiekty (overlay)."""
from __future__ import annotations

from dataclasses import dataclass, field, replace

from .. import pdfcore
from ..edit import annots
from ..edit import overlay as ov
from ..edit.dom import Matrix
from ..edit.interp import interpret
from ..pdfcore import FITZ_LOCK, PageItem
from . import draw, notes as nt, typeset
from .content import Content
from .notes import Note
from .objects import IMAGE, PART, TEXT, Obj, from_json

Objs = "tuple[Obj, ...]"
MAX_STEPS = 300
MAX_CONTENTS = 8                                            # tyle spisów treści stron trzymanych naraz


@dataclass
class Page:
    """Strona w edycji: co było na niej na początku i z czego powstanie nowa wersja."""
    item: PageItem
    base: int                                               # strona bez dopisanych obiektów
    matrix: Matrix
    objs: "tuple[Obj, ...]" = ()
    ready: "dict[Obj, tuple[ov.Piece, list[ov.Res]]]" = field(default_factory=dict)
    kept: ov.Overlay = ov.Overlay()                         # obiekty, których ta wersja programu nie rozumie – zostają
    broken: bool = False                                    # tej strony nie da się zmienić
    content: "Content | None" = None                        # spis jej oryginalnych obiektów
    made: "tuple | None" = None                             # (zmienione obiekty treści, delta)
    listed: "tuple[annots.Item, ...] | None" = None         # adnotacje z pliku
    notes: "tuple[Note, ...]" = ()                          # one same jako obiekty edytora
    stamp: str = ""                                         # odcisk ich listy
    noted: "tuple | None" = None                            # (zmienione adnotacje, zapis zmian)


@dataclass(frozen=True)
class Step:
    uid: "int | None"                                       # strona, na której zaszła zmiana (None = wiele)
    objs: "dict[int, tuple[Obj, ...]]"                      # obiekty zmienionych stron (pozostałe: jak na początku)
    merge: str = ""
    notes: "dict[int, tuple[Note, ...]]" = field(default_factory=dict)   # zmienione, dodane i usunięte adnotacje


class PageError(Exception):
    """Nie udało się zmienić strony uid."""

    def __init__(self, uid: int, text: str) -> None:
        super().__init__(text)
        self.uid = uid


class Session:
    def __init__(self, ws, render) -> None:
        self.ws, self.render = ws, render
        self.images = draw.Images()
        self.pages: "dict[int, Page]" = {}
        self._undo: "list[Step]" = [Step(None, {})]
        self._redo: "list[Step]" = []
        self.current: "int | None" = None                   # strona w oknie – jej spis treści zostaje
        self._read: "dict[int, None]" = {}                  # strony ze spisem treści, od najdawniej użytej

    # ------------------------------------------------------------- strony
    def page(self, item: PageItem) -> Page:
        p = self.pages.get(item.uid)
        if p is None:
            try:
                p = self._load(item)
            except Exception:                               # np. uszkodzona strona
                p = Page(item, item.page, (1.0, 0.0, 0.0, 1.0, 0.0, 0.0), broken=True)
            self.pages[item.uid] = p
        return p

    def _load(self, item: PageItem) -> Page:
        src = self.ws.source(item.sid)
        with FITZ_LOCK:
            ov.check(src.doc, item.page, src.page_count + len(src.versions))
        base, found = item.page, None
        if item.page >= src.page_count:
            v = src.versions[item.page - src.page_count]
            if v.overlay is not None:
                base, found = v.base, v.overlay             # (także zmieniona wcześniej treść: to zwykła strona)
        else:
            with FITZ_LOCK:
                found = ov.read(src.doc, item.page)
            if found is not None:
                base = self.version(src, ov.Version(item.page, None))
        with FITZ_LOCK:
            page = Page(item, base, ov.page_matrix(src.doc, base))
        if found is not None:
            self._take(page, found)
        return page

    def _take(self, page: Page, found: ov.Overlay) -> None:
        res = {r.name: r for r in found.resources}
        objs, kept = [], ([], [])
        for under, pieces in ((True, found.under), (False, found.over)):
            for piece in pieces:
                o = from_json(piece.data, page.matrix)
                mine = [res[n] for n in piece.uses if n in res]
                if o is None or (o.kind == IMAGE and o.image not in res):
                    kept[0 if under else 1].append((piece, mine))
                    continue
                o = replace(o, under=under)
                if o.kind == IMAGE:
                    self.images.add(res[o.image])
                page.ready[o] = (piece, mine)
                objs.append(o)
        page.objs = tuple(objs)
        names = {r.name: r for layer in kept for _, rs in layer for r in rs}
        page.kept = ov.Overlay(tuple(p for p, _ in kept[0]), tuple(p for p, _ in kept[1]), tuple(names.values()))

    def version(self, src, version: ov.Version) -> int:
        known = len(src.versions)
        pno = pdfcore.add_version(src, version)
        if len(src.versions) > known:
            self.render.add_version(src, pno)
        return pno

    # ------------------------------------------------------------- treść
    def content(self, item: PageItem) -> Content:
        """Spis oryginalnych obiektów strony (przy dużej treści trwa to chwilę)."""
        page = self.page(item)
        if page.content is None:
            src = self.ws.source(item.sid)
            with FITZ_LOCK:
                page.content = Content(src.doc, page.base, interpret(src.doc, page.base), page.matrix, src.page_sizes[page.base])
        self._read.pop(item.uid, None)
        self._read[item.uid] = None
        for uid in [u for u in self._read if u not in (item.uid, self.current)][:max(0, len(self._read) - MAX_CONTENTS)]:
            del self._read[uid]
            p = self.pages[uid]
            if p.content is not None:
                p.content.close()
                p.content = None
        return page.content

    def close(self) -> None:
        for p in self.pages.values():
            if p.content is not None:
                p.content.close()
                p.content = None
        self._read.clear()

    def _delta(self, page: Page, objs: "tuple[Obj, ...]"):
        parts = tuple(o for o in objs if o.kind == PART)
        if not parts:
            return None
        if page.made is None or page.made[0] != parts:
            page.made = parts, self.content(page.item).delta(parts, self.images)
        return page.made[1]

    def _changed_content(self, page: Page, objs: "tuple[Obj, ...]") -> int:
        """Strona ze zmienioną oryginalną treścią (bez zmian – sama strona)."""
        delta = self._delta(page, objs)
        return page.base if delta is None else self.version(self.ws.source(page.item.sid), ov.Version(page.base, None, delta))

    def check(self, item: PageItem, objs: "tuple[Obj, ...]", draft: bool = False) -> None:
        """Rzuca wyjątek, gdy takiej zmiany treści nie da się zapisać. draft – zaraz będzie następna (suwak): bez nowej strony."""
        (self._delta if draft else self._changed_content)(self.page(item), objs)

    # ------------------------------------------------------------- zmiany
    def objs(self, item: PageItem) -> "tuple[Obj, ...]":
        changed = self._undo[-1].objs.get(item.uid)
        return changed if changed is not None else self.page(item).objs

    def set(self, changes: "dict[int, tuple[Obj, ...]]", merge: str = "", notes: "dict[int, tuple[Note, ...]] | None" = None) -> None:
        last = self._undo[-1]
        changes = {uid: objs for uid, objs in changes.items() if objs != last.objs.get(uid, self.pages[uid].objs if uid in self.pages else ())}
        notes = {uid: new for uid, new in (notes or {}).items() if new != last.notes.get(uid, ())}
        if not changes and not notes:
            return
        touched = list(dict.fromkeys((*changes, *notes)))
        step = Step(touched[0] if len(touched) == 1 else None, {**last.objs, **changes}, merge, {**last.notes, **notes})
        if merge and last.merge == merge and last.uid == step.uid and len(self._undo) > 1 and not self._redo:
            self._undo[-1] = step
        else:
            self._undo.append(step)
            del self._undo[:max(0, len(self._undo) - MAX_STEPS - 1)]
        self._redo.clear()

    @property
    def can_undo(self) -> bool:
        return len(self._undo) > 1

    @property
    def can_redo(self) -> bool:
        return bool(self._redo)

    def undo(self) -> "int | None":
        """Zwraca stronę, której dotyczyła zmiana."""
        if not self.can_undo:
            return None
        step = self._undo.pop()
        self._redo.append(step)
        return step.uid

    def redo(self) -> "int | None":
        if not self._redo:
            return None
        self._undo.append(self._redo.pop())
        return self._undo[-1].uid

    def stop_merging(self) -> None:
        self._undo[-1] = replace(self._undo[-1], merge="")

    def changed(self) -> "list[Page]":
        out, last = [], self._undo[-1]
        for uid in dict.fromkeys((*last.objs, *last.notes)):
            page = self.pages[uid]
            if last.objs.get(uid, page.objs) != page.objs or last.notes.get(uid):
                out.append(page)
        return out

    # ------------------------------------------------------------- odnośniki, komentarze, pola
    def _list(self, page: Page) -> None:
        if page.listed is None:
            doc = self.ws.source(page.item.sid).doc
            try:
                with FITZ_LOCK:
                    page.listed, page.stamp = annots.read(doc, page.base), annots.fingerprint(doc, page.base)
            except Exception:                               # np. uszkodzona lista adnotacji
                page.listed = ()
            page.notes = tuple(nt.from_item(i, page.matrix) for i in page.listed)

    def notes(self, item: PageItem) -> "tuple[Note, ...]":
        """Adnotacje strony ze wszystkimi zmianami."""
        page = self.page(item)
        self._list(page)
        changed = {n.id: n for n in self._undo[-1].notes.get(item.uid, ())}
        return tuple(n for n in (*(changed.pop(n.id, n) for n in page.notes), *changed.values()) if not n.removed)

    def set_notes(self, item: PageItem, new, merge: str = "") -> None:
        """new – zmienione, dodane albo usunięte (removed) adnotacje strony."""
        self.set({}, merge, {item.uid: self._with(item, new)})

    def _with(self, item: PageItem, new) -> "tuple[Note, ...]":
        page = self.page(item)
        self._list(page)
        old = {n.id: n for n in page.notes}
        changed = {n.id: n for n in self._undo[-1].notes.get(item.uid, ())}
        changed.update((n.id, n) for n in new)
        return tuple(n for n in changed.values() if n != old.get(n.id) and not (n.removed and n.index < 0))

    def fill(self, items: "tuple[PageItem, ...]", item: PageItem, note: Note, value: str) -> None:
        """Wartość pola – na wszystkich stronach dokumentu, na których jest to samo pole. Powtórzona strona to osobny
        egzemplarz (zapis robi z jej pól osobne pola): pierwszy łączy się z pierwszymi, drugi z drugimi."""
        here, places = self.page(item), {w.num for w in note.field.widgets if w.num}
        copy = pdfcore.copies(items, {it.sid: self.ws.source(it.sid) for it in items})
        out = {}
        for it in items:
            if it.sid != item.sid or it.uid != item.uid and (not note.field.key or copy[it.uid] != copy.get(item.uid, 0)):
                continue
            if it.uid != item.uid and self.page(it).base != here.base:
                if len(note.field.widgets) < 2:
                    continue
                with FITZ_LOCK:
                    doc = self.ws.source(it.sid).doc
                    if not places & annots.field_numbers(doc, self.page(it).base):
                        continue
            same = [replace(n, value=value) for n in self.notes(it) if n.field is not None and
                    (n.id == note.id or note.field.key and n.field.key == note.field.key)]
            if same:
                out[it.uid] = self._with(it, same)
        self.set({}, "", out)

    def _noted(self, page: Page, base: int) -> int:
        """Strona ze zmienionymi adnotacjami."""
        notes = self._undo[-1].notes.get(page.item.uid, ())
        if not notes:
            return base
        if page.noted is None or page.noted[0] != notes:
            page.noted = notes, annots.Notes(page.stamp, nt.changes(page.listed, notes, page.matrix))
        if not page.noted[1].changes:
            return base
        return self.version(self.ws.source(page.item.sid), ov.Version(base, None, None, page.noted[1]))

    # ------------------------------------------------------------- wynik
    def _overlay(self, page: Page, objs: "tuple[Obj, ...]") -> ov.Overlay:
        pool = typeset.FontPool()
        objs = tuple(o for o in objs if o.kind != PART)
        for o in objs:
            if o.kind == TEXT and o not in page.ready:
                pool.add(o)
        made = draw.compose(objs, page.matrix, pool, self.images, page.ready)
        kept = page.kept
        names = {r.name: r for r in (*kept.resources, *made.resources)}
        return ov.Overlay(kept.under + made.under, kept.over + made.over, tuple(names.values()))

    def shown(self, item: PageItem, objs: "tuple[Obj, ...] | None" = None) -> int:
        """Strona do wyświetlenia pod obiektami: z tym, co leży pod jej treścią, i z tym, czego nie da się poprawiać."""
        page = self.page(item)
        objs = self.objs(item) if objs is None else objs
        overlay = self._overlay(page, tuple(o for o in objs if o.under))
        try:
            base = self._noted(page, self._changed_content(page, objs))
            return base if not overlay.pieces else self.version(self.ws.source(item.sid), ov.Version(base, overlay))
        except Exception:
            page.broken = True
            return page.base

    def result(self, progress=None) -> "dict[int, int]":
        """{uid: numer nowej wersji strony} dla zmienionych stron."""
        out = {}
        pages = self.changed()
        for i, page in enumerate(pages):
            if progress is not None:
                progress(i, len(pages))
            src = self.ws.source(page.item.sid)
            try:
                objs = self._undo[-1].objs.get(page.item.uid, page.objs)
                overlay = self._overlay(page, objs)
                base = self._noted(page, self._changed_content(page, objs))
                out[page.item.uid] = base if not overlay.pieces else self.version(src, ov.Version(base, overlay))
            except Exception as exc:
                raise PageError(page.item.uid, str(exc)) from exc
        return out
