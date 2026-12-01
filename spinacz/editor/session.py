"""Stan edycji: obiekty każdej strony i historia zmian (bez okien). Na koniec zmienione strony stają się nowymi wersjami."""
from __future__ import annotations

from dataclasses import dataclass, field, replace

from .. import pdfcore
from ..edit import overlay as ov
from ..edit.dom import Matrix
from ..pdfcore import FITZ_LOCK, PageItem
from . import draw, typeset
from .objects import IMAGE, TEXT, Obj, from_json

Objs = "tuple[Obj, ...]"
MAX_STEPS = 300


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


@dataclass(frozen=True)
class Step:
    uid: "int | None"                                       # strona, na której zaszła zmiana (None = wiele)
    objs: "dict[int, tuple[Obj, ...]]"                      # obiekty zmienionych stron (pozostałe: jak na początku)
    merge: str = ""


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
                base, found = v.base, v.overlay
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

    # ------------------------------------------------------------- zmiany
    def objs(self, item: PageItem) -> "tuple[Obj, ...]":
        changed = self._undo[-1].objs.get(item.uid)
        return changed if changed is not None else self.page(item).objs

    def set(self, changes: "dict[int, tuple[Obj, ...]]", merge: str = "") -> None:
        last = self._undo[-1]
        changes = {uid: objs for uid, objs in changes.items() if objs != last.objs.get(uid, self.pages[uid].objs if uid in self.pages else ())}
        if not changes:
            return
        step = Step(next(iter(changes)) if len(changes) == 1 else None, {**last.objs, **changes}, merge)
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
        out = []
        for uid, objs in self._undo[-1].objs.items():
            page = self.pages[uid]
            if objs != page.objs:
                out.append(page)
        return out

    # ------------------------------------------------------------- wynik
    def _overlay(self, page: Page, objs: "tuple[Obj, ...]") -> ov.Overlay:
        pool = typeset.FontPool()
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
        under = tuple(o for o in (self.objs(item) if objs is None else objs) if o.under)
        overlay = self._overlay(page, under)
        if not overlay.pieces:
            return page.base
        try:
            return self.version(self.ws.source(item.sid), ov.Version(page.base, overlay))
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
                overlay = self._overlay(page, self._undo[-1].objs[page.item.uid])
                out[page.item.uid] = page.base if not overlay.pieces else self.version(src, ov.Version(page.base, overlay))
            except Exception as exc:
                raise PageError(page.item.uid, str(exc)) from exc
        return out
