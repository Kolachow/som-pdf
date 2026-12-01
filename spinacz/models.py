"""Stan aplikacji: pliki źródłowe, układany dokument, historia zmian i modele list."""
from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Sequence

from PySide6.QtCore import QAbstractListModel, QModelIndex, QObject, Qt, Signal
from PySide6.QtGui import QUndoCommand, QUndoStack

from .i18n import Lazy, N_, tr
from .pdfcore import PageItem, SourceDoc

ItemRole = Qt.UserRole + 1

# dopiski w podpowiedzi strony (tłumaczone w chwili użycia)
_ROTATION_TIPS = {90: N_("obrót w prawo"), 180: N_("obrót o 180°"), 270: N_("obrót w lewo")}
_TIP_SEP = " · "      # rozdziela niezależne, pełne elementy podpowiedzi


@dataclass(frozen=True)
class Cell:
    """To, co rysuje delegat: jedna strona w siatce."""
    sid: int
    page: int
    rotation: int = 0
    cut_after: bool = False
    uid: "int | None" = None
    number: int = 0          # numer wyświetlany pod miniaturą


class Workspace(QObject):
    """Pliki źródłowe + lista stron nowego dokumentu, z cofaniem zmian."""

    changed = Signal()          # zmieniła się lista stron
    sourcesChanged = Signal()   # zmieniła się lista plików
    selectionRequest = Signal(list)  # uid stron do zaznaczenia po zmianie

    def __init__(self, parent=None):
        super().__init__(parent)
        self.registry: dict[int, SourceDoc] = {}   # wszystkie otwarte pliki (także ukryte – do cofania)
        self.order: tuple[int, ...] = ()            # widoczne pliki, w kolejności
        self.items: tuple[PageItem, ...] = ()
        self.undo = QUndoStack(self)
        self.undo.setUndoLimit(200)
        self._color_counter = 0
        # funkcja zwracająca aktualnie zaznaczone uid (ustawia okno) – do przywracania przy cofaniu
        self.selection_provider = None

    # ----------------------------------------------------------- odczyt
    @property
    def sources(self) -> list[SourceDoc]:
        return [self.registry[s] for s in self.order if s in self.registry]

    def source(self, sid: int) -> "SourceDoc | None":
        return self.registry.get(sid)

    def next_color(self) -> int:
        c = self._color_counter
        self._color_counter += 1
        return c

    def usage(self) -> dict[tuple[int, int], int]:
        out: dict[tuple[int, int], int] = {}
        for it in self.items:
            k = (it.sid, self.origin(it))
            out[k] = out.get(k, 0) + 1
        return out

    def origin(self, it: PageItem) -> int:
        """Numer strony w pliku (zmieniona wersja strony leży w dokumencie za ostatnią stroną pliku)."""
        src = self.registry.get(it.sid)
        return src.origin(it.page) if src is not None else it.page

    def index_of(self, uid: int) -> int:
        for i, it in enumerate(self.items):
            if it.uid == uid:
                return i
        return -1

    # ------------------------------------------------------------ zmiana
    def apply(self, text: "str | Lazy", items: "Sequence[PageItem] | None" = None,
              order: "Sequence[int] | None" = None, select: "Sequence[int] | None" = None) -> None:
        """Wprowadza zmianę jako krok historii. `text` – nazwa kroku: najlepiej i18n.Lazy, żeby po
        zmianie języka retranslate() mogło ją przetłumaczyć ponownie (zwykły str zostaje bez zmian)."""
        new_items = tuple(items) if items is not None else self.items
        # cięcie za ostatnią stroną byłoby niewidoczne i wróciłoby po dołożeniu stron – usuwamy je
        if new_items and new_items[-1].cut_after:
            new_items = new_items[:-1] + (replace(new_items[-1], cut_after=False),)
        new_order = tuple(order) if order is not None else self.order
        if new_items == self.items and new_order == self.order:
            return
        current = list(self.selection_provider()) if self.selection_provider else None
        if select is None and current is not None:
            alive = {it.uid for it in new_items}
            select = [u for u in current if u in alive]
        self.undo.push(_Snapshot(self, text, (self.items, self.order), (new_items, new_order),
                                 list(select) if select is not None else None, current))

    def retranslate(self) -> None:
        """Po zmianie języka: nowe nazwy wszystkich kroków historii (z zapamiętanych etykiet Lazy).
        Podpowiedzi przycisków Cofnij/Ponów odświeża okno."""
        for i in range(self.undo.count()):
            cmd = self.undo.command(i)
            label = getattr(cmd, "label", None)
            if isinstance(label, Lazy):
                cmd.setText(str(label))

    def referenced_sids(self) -> set[int]:
        """Pliki, do których odwołuje się stan bieżący albo historia cofania."""
        live = set(self.order) | {it.sid for it in self.items}
        for i in range(self.undo.count()):
            live |= getattr(self.undo.command(i), "sids", frozenset())
        return live

    def _set_state(self, items, order, select=None) -> None:
        order_changed = order != self.order
        self.items = tuple(items)
        self.order = tuple(order)
        if order_changed:
            self.sourcesChanged.emit()
        self.changed.emit()
        if select is not None:
            self.selectionRequest.emit(list(select))

    def register(self, src: SourceDoc) -> None:
        self.registry[src.sid] = src

    def close_all(self) -> None:
        for s in self.registry.values():
            s.close()
        self.registry.clear()


class _Snapshot(QUndoCommand):
    def __init__(self, ws: Workspace, text: "str | Lazy", old, new, select, old_select):
        super().__init__(str(text))
        self.label = text            # Lazy – do ponownego tłumaczenia (Workspace.retranslate)
        self.ws, self.old, self.new, self.select = ws, old, new, select
        # pliki, do których odwołuje się to polecenie (stan jest niezmienny – liczymy raz)
        self.sids = (frozenset(old[1]) | frozenset(new[1]) | {it.sid for it in old[0]}
                     | {it.sid for it in new[0]})
        self.old_select = old_select

    def redo(self):
        self.ws._set_state(*self.new, select=self.select)

    def undo(self):
        self.ws._set_state(*self.old, select=self.old_select if self.old_select is not None else [])


class PagesModel(QAbstractListModel):
    """Strony nowego dokumentu."""

    def __init__(self, ws: Workspace):
        super().__init__()
        self.ws = ws
        self._items: tuple[PageItem, ...] = ()
        ws.changed.connect(self.sync)

    def sync(self) -> None:
        new = self.ws.items
        old = self._items
        if len(new) == len(old) and all(a.uid == b.uid for a, b in zip(old, new)):
            self._items = new
            if new:
                self.dataChanged.emit(self.index(0), self.index(len(new) - 1))
            return
        self.beginResetModel()
        self._items = new
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self._items)

    def item(self, row: int) -> PageItem:
        return self._items[row]

    def row_of(self, uid: int) -> int:
        for i, it in enumerate(self._items):
            if it.uid == uid:
                return i
        return -1

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid() or index.row() >= len(self._items):
            return None
        it = self._items[index.row()]
        if role == ItemRole:
            return Cell(it.sid, it.page, it.rotation, it.cut_after, it.uid, index.row() + 1)
        if role == Qt.ToolTipRole:
            src = self.ws.source(it.sid)
            name = src.name if src else "?"
            parts = [tr("Strona {n} · {file}, s. {page}", n=index.row() + 1, file=name, page=self.ws.origin(it) + 1)]
            if src is not None and it.page >= src.page_count:
                parts.append(tr("zmieniona"))
            if it.rotation in _ROTATION_TIPS:
                parts.append(tr(_ROTATION_TIPS[it.rotation]))
            if it.cut_after:
                parts.append(tr("cięcie za stroną"))
            return _TIP_SEP.join(parts)
        if role == Qt.AccessibleTextRole or role == Qt.DisplayRole:
            return tr("Strona {n}", n=index.row() + 1)
        return None

    def retranslate(self) -> None:
        """Teksty (podpowiedzi, opisy dostępności) liczymy na żądanie – wystarczy powiadomić widoki."""
        if self._items:
            self.dataChanged.emit(self.index(0), self.index(len(self._items) - 1))

    def flags(self, index):
        if not index.isValid():
            return Qt.ItemIsDropEnabled
        return Qt.ItemIsEnabled | Qt.ItemIsSelectable | Qt.ItemIsDragEnabled


class SourcePagesModel(QAbstractListModel):
    """Strony jednego pliku źródłowego (lewy panel)."""

    def __init__(self, ws: Workspace):
        super().__init__()
        self.ws = ws
        self.sid: "int | None" = None
        self._count = 0
        self._usage: dict[tuple[int, int], int] = {}
        ws.changed.connect(self._usage_changed)

    def set_source(self, sid: "int | None") -> None:
        self.beginResetModel()
        self.sid = sid
        src = self.ws.source(sid) if sid is not None else None
        self._count = src.page_count if src else 0
        self._usage = self.ws.usage()
        self.endResetModel()

    def _usage_changed(self) -> None:
        self._usage = self.ws.usage()
        if self._count:
            self.dataChanged.emit(self.index(0), self.index(self._count - 1))

    def used(self, page: int) -> int:
        return self._usage.get((self.sid, page), 0) if self.sid is not None else 0

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else self._count

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid() or self.sid is None or index.row() >= self._count:
            return None
        p = index.row()
        if role == ItemRole:
            return Cell(self.sid, p, 0, False, None, p + 1)
        if role == Qt.ToolTipRole:
            n = self.used(p)
            if n == 1:
                head = tr("Strona {n} · jest już w nowym dokumencie", n=p + 1)
            elif n > 1:
                head = tr("Strona {n} · w nowym dokumencie {count}×", n=p + 1, count=n)
            else:
                head = tr("Strona {n}", n=p + 1)
            return "\n".join((head, tr("Przeciągnij do dokumentu albo naciśnij Enter")))
        if role == Qt.DisplayRole or role == Qt.AccessibleTextRole:
            return tr("Strona {n}", n=p + 1)
        return None

    def retranslate(self) -> None:
        """Teksty liczymy na żądanie – wystarczy powiadomić widoki."""
        if self._count:
            self.dataChanged.emit(self.index(0), self.index(self._count - 1))

    def flags(self, index):
        if not index.isValid():
            return Qt.NoItemFlags
        return Qt.ItemIsEnabled | Qt.ItemIsSelectable | Qt.ItemIsDragEnabled
