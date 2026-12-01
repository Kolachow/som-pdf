"""Siatka miniatur stron: delegat rysujący karty i widok z przeciąganiem."""
from __future__ import annotations

import json
import os

from PySide6.QtCore import QEvent, QModelIndex, QPoint, QPointF, QRect, QRectF, QSize, Qt, QTimer, Signal, QMimeData
from PySide6.QtGui import QColor, QDrag, QFont, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QAbstractItemView, QListView, QStyle, QStyledItemDelegate

from . import icons
from .models import Cell, ItemRole, Workspace
from .pdfcore import SUPPORTED_EXTS, expand_paths
from .render import RenderService, bucket_for
from .theme import Theme, qcolor, source_color

MIME_COMP = "application/x-spinacz-uids"
MIME_SRC = "application/x-spinacz-srcpages"
SHARE_MIME = "application/x-sompdf-share"                   # z przycisku „Udostępnij”; treść = numer procesu

PAD_X = 12
PAD_TOP = 10
LABEL_H = 28
PAD_BOTTOM = 4


def cell_size(thumb: int) -> QSize:
    return QSize(thumb + 2 * PAD_X, PAD_TOP + thumb + LABEL_H + PAD_BOTTOM)


def supported_paths(mime: QMimeData) -> list[str]:
    if not mime.hasUrls() or bytes(mime.data(SHARE_MIME)) == str(os.getpid()).encode():   # z własnego przycisku
        return []
    raw = [u.toLocalFile() for u in mime.urls() if u.isLocalFile()]
    out = []
    for p in expand_paths(raw):
        if os.path.splitext(p)[1].lower() in SUPPORTED_EXTS:
            out.append(p)
    return out


class PageDelegate(QStyledItemDelegate):
    def __init__(self, view: "PageGridView"):
        super().__init__(view)
        self.view = view

    def sizeHint(self, option, index):
        return self.view.gridSize()

    def page_rect(self, cell: Cell, rect: QRect) -> QRectF:
        S = self.view.thumb
        src = self.view.ws.source(cell.sid)
        w, h = src.page_sizes[cell.page] if src and cell.page < len(src.page_sizes) else (595.0, 842.0)
        if cell.rotation in (90, 270):
            w, h = h, w
        scale = min(S / w, S / h)
        pw, ph = max(8.0, w * scale), max(8.0, h * scale)
        cx = rect.x() + rect.width() / 2
        cy = rect.y() + PAD_TOP + S / 2
        return QRectF(cx - pw / 2, cy - ph / 2, pw, ph)

    def thumb_key(self, cell: Cell, rect: QRect) -> tuple[int, int, int]:
        pr = self.page_rect(cell, rect)
        return cell.sid, cell.page, bucket_for(max(pr.width(), pr.height()) * self.view.devicePixelRatioF())

    def paint(self, p: QPainter, option, index: QModelIndex) -> None:
        cell: Cell = index.data(ItemRole)
        if cell is None:
            return
        t: Theme = self.view.theme
        r = option.rect
        selected = bool(option.state & QStyle.State_Selected)
        hover = bool(option.state & QStyle.State_MouseOver)
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)

        # tło karty
        card = QRectF(r).adjusted(4, 3, -4, -2)
        if selected:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(t.accent_soft))
            p.drawRoundedRect(card, 12, 12)
        elif hover:
            c = QColor(t.hover)
            c.setAlpha(150)
            p.setPen(Qt.NoPen)
            p.setBrush(c)
            p.drawRoundedRect(card, 12, 12)
        if (option.state & QStyle.State_HasFocus) and self.view.hasFocus() and self.view.show_focus:
            pen = QPen(QColor(t.accent), 1.2, Qt.DashLine)
            pen.setDashPattern([3, 3])
            p.setPen(pen)
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(card.adjusted(1, 1, -1, -1), 11, 11)

        pr = self.page_rect(cell, r)

        # miękki cień
        sh = qcolor(t.shadow)
        p.setPen(Qt.NoPen)
        for i, a in ((6, 0.18), (4, 0.30), (2, 0.55)):
            c = QColor(sh)
            c.setAlphaF(sh.alphaF() * a)
            p.setBrush(c)
            p.drawRoundedRect(pr.adjusted(-i * 0.6, -i * 0.2, i * 0.6, i * 0.9 + 1), 3 + i * 0.5, 3 + i * 0.5)

        # strona
        clip = QPainterPath()
        clip.addRoundedRect(pr, 3, 3)
        p.setClipPath(clip)
        dpr = self.view.devicePixelRatioF()
        pm = self.view.render.thumbnail(cell.sid, cell.page, max(pr.width(), pr.height()) * dpr, owner=self.view)
        if pm is not None:
            p.fillRect(pr, QColor("#FFFFFF"))
            p.translate(pr.center())
            p.rotate(cell.rotation)
            if cell.rotation in (90, 270):
                target = QRectF(-pr.height() / 2, -pr.width() / 2, pr.height(), pr.width())
            else:
                target = QRectF(-pr.width() / 2, -pr.height() / 2, pr.width(), pr.height())
            p.drawPixmap(target, pm, QRectF(pm.rect()))
            p.resetTransform()
        elif self.view.render.is_failed(cell.sid, cell.page):
            p.fillRect(pr, QColor(t.surface))
            ic = icons.icon_pixmap("triangle-alert", t.warn, 22, dpr, 1.8)
            p.drawPixmap(QRectF(pr.center().x() - 11, pr.center().y() - 11, 22, 22), ic, QRectF(ic.rect()))
        else:
            p.fillRect(pr, QColor(t.surface))
            line = QColor(t.border)
            p.setBrush(line)
            lx = pr.x() + pr.width() * 0.14
            ly = pr.y() + pr.height() * 0.16
            for frac in (0.62, 0.72, 0.5, 0.68, 0.4):
                if ly > pr.bottom() - pr.height() * 0.12:
                    break
                p.drawRoundedRect(QRectF(lx, ly, pr.width() * 0.72 * frac, max(2.0, pr.height() * 0.025)), 1, 1)
                ly += pr.height() * 0.09
        p.setClipping(False)

        # obramowanie strony
        if selected:
            p.setPen(QPen(QColor(t.accent), 2))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(pr.adjusted(-2.5, -2.5, 2.5, 2.5), 5, 5)
        else:
            p.setPen(QPen(QColor(t.border_strong if t.dark else t.border), 1))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(pr.adjusted(0.5, 0.5, -0.5, -0.5), 3, 3)

        # znacznik „już w dokumencie” (lewy panel)
        if self.view.mode == "src":
            model = self.view.model()
            used = model.used(cell.page) if hasattr(model, "used") else 0
            if used:
                d = 19.0
                f = QFont(option.font)
                f.setPointSizeF(8.0)
                f.setBold(True)
                p.setFont(f)
                label = f"{used}×" if used > 1 else ""
                bw = max(d, p.fontMetrics().horizontalAdvance(label) + 10) if label else d
                br = QRectF(pr.right() - bw + d * 0.25, pr.top() - d * 0.25, bw, d)
                fill = QColor(t.sage if t.dark else t.sage_text)
                ink = QColor(t.accent_text if t.dark else "#FFFFFF")
                p.setPen(QPen(QColor(t.panel), 2))
                p.setBrush(fill)
                p.drawRoundedRect(br, d / 2, d / 2)
                if label:
                    p.setPen(ink)
                    p.drawText(br, Qt.AlignCenter, label)
                else:
                    ic = icons.icon_pixmap("check", ink.name(), 12, dpr, 2.6)
                    p.drawPixmap(QRectF(br.center().x() - 6, br.center().y() - 6, 12, 12), ic, QRectF(ic.rect()))

        # podpis
        label_rect = QRectF(r.x(), r.y() + PAD_TOP + self.view.thumb + 4, r.width(), LABEL_H - 6)
        f = QFont(option.font)
        f.setPointSizeF(9.0)
        if self.view.mode == "comp":
            f.setWeight(QFont.DemiBold)
            p.setFont(f)
            num = str(cell.number)
            fm = p.fontMetrics()
            tw = fm.horizontalAdvance(num)
            dot = 7.0
            gap = 6.0
            rot_w = 18.0 if cell.rotation else 0.0
            total = dot + gap + tw + rot_w
            x0 = label_rect.center().x() - total / 2
            src = self.view.ws.source(cell.sid)
            col = source_color(t, src.color_index if src else 0)
            p.setPen(Qt.NoPen)
            p.setBrush(col)
            p.drawEllipse(QRectF(x0, label_rect.center().y() - dot / 2, dot, dot))
            p.setPen(QColor(t.accent_ink if selected else t.text))
            p.drawText(QRectF(x0 + dot + gap, label_rect.y(), tw + 2, label_rect.height()),
                       Qt.AlignLeft | Qt.AlignVCenter, num)
            if cell.rotation:
                ic = icons.icon_pixmap("rotate-ccw" if cell.rotation == 270 else "rotate-cw", t.muted, 12, dpr, 2)
                p.drawPixmap(QRectF(x0 + dot + gap + tw + 6, label_rect.center().y() - 6, 12, 12), ic,
                             QRectF(ic.rect()))
        else:
            p.setFont(f)
            p.setPen(QColor(t.accent_ink if selected else t.muted))
            p.drawText(label_rect, Qt.AlignCenter, str(cell.number))
        p.restore()


class PageGridView(QListView):
    previewRequested = Signal(QModelIndex)
    activateRequested = Signal()                 # Enter w lewym panelu
    thumbWheel = Signal(int)                     # Ctrl+kółko: +1 / -1
    internalMove = Signal(list, int)             # uid, indeks docelowy
    sourcePagesDropped = Signal(list, int)       # [(sid, page)], indeks
    filesDropped = Signal(list, int)             # ścieżki, indeks

    def __init__(self, ws: Workspace, render: RenderService, theme: Theme, mode: str, thumb: int, parent=None):
        super().__init__(parent)
        self.ws = ws
        self.render = render
        self.theme = theme
        self.mode = mode  # "comp" | "src"
        self.thumb = thumb
        self.show_focus = False      # obwódka fokusu tylko przy obsłudze klawiaturą
        self._drop_index: "int | None" = None
        self._drop_pos: "QPoint | None" = None
        self._autoscroll_dir = 0
        self._autoscroll = QTimer(self)
        self._autoscroll.setInterval(16)
        self._autoscroll.timeout.connect(self._do_autoscroll)
        # odświeżanie po wyrenderowaniu miniatur (zbiorczo)
        self._repaint_timer = QTimer(self)
        self._repaint_timer.setSingleShot(True)
        self._repaint_timer.setInterval(30)
        self._repaint_timer.timeout.connect(self.viewport().update)
        render.thumbReady.connect(self._on_thumb_ready)
        render.failed.connect(self._on_thumb_ready)
        # zawężanie kolejki renderowania do widocznych stron
        self._retain_timer = QTimer(self)
        self._retain_timer.setSingleShot(True)
        self._retain_timer.setInterval(80)
        self._retain_timer.timeout.connect(self._retain_visible)
        self.verticalScrollBar().valueChanged.connect(lambda _v: self._retain_timer.start())

        self.setViewMode(QListView.IconMode)
        self.setMovement(QListView.Static)
        self.setResizeMode(QListView.Adjust)
        self.setFlow(QListView.LeftToRight)
        self.setWrapping(True)
        self.setUniformItemSizes(True)
        self.setSpacing(0)
        self.setLayoutMode(QListView.SinglePass)
        self.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.setSelectionRectVisible(True)
        self.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setMouseTracking(True)
        self.setDragEnabled(True)
        self.setAcceptDrops(True)
        self.viewport().setAcceptDrops(True)
        self.setDropIndicatorShown(False)
        self.setDragDropMode(QAbstractItemView.DragDrop)
        self.setDefaultDropAction(Qt.MoveAction if mode == "comp" else Qt.CopyAction)
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.setItemDelegate(PageDelegate(self))
        self.verticalScrollBar().setSingleStep(24)
        self._update_grid()

    def setModel(self, model) -> None:
        super().setModel(model)
        model.modelReset.connect(lambda: self._retain_timer.start())
        model.rowsInserted.connect(lambda *a: self._retain_timer.start())

    # --------------------------------------------------------- wygląd
    def set_theme(self, theme: Theme) -> None:
        self.theme = theme
        self.viewport().update()

    def retranslate(self) -> None:
        """Po zmianie języka. Siatka rysuje tylko liczby i ikony; podpowiedzi i opisy dostępności
        liczy model na żądanie – powiadamiamy go i przerysowujemy widok."""
        m = self.model()
        if m is not None and hasattr(m, "retranslate"):
            m.retranslate()
        self.viewport().update()

    def set_thumb(self, size: int) -> None:
        size = max(70, min(int(size), 320))
        if size == self.thumb:
            return
        # zachowaj widoczną stronę po zmianie rozmiaru
        anchor = self.indexAt(QPoint(10, 10))
        self.thumb = size
        self._update_grid()
        if anchor.isValid():
            self.scrollTo(anchor, QAbstractItemView.PositionAtTop)
        self._retain_timer.start()

    def _update_grid(self) -> None:
        base = cell_size(self.thumb)
        # QListView (tryb ikon, zawijanie) zawsze odejmuje szerokość paska przewijania
        # od maksymalnego obszaru widoku – liczymy dokładnie tak samo.
        extent = self.style().pixelMetric(QStyle.PM_ScrollBarExtent, None, self.verticalScrollBar())
        avail = self.maximumViewportSize().width() - extent - 2
        avail = max(base.width(), avail)
        cols = max(1, avail // base.width())
        w = max(base.width(), avail // cols)
        if self.gridSize() != QSize(w, base.height()):
            self.setGridSize(QSize(w, base.height()))
        self.viewport().update()

    def resizeEvent(self, e) -> None:
        super().resizeEvent(e)
        self._update_grid()
        self._retain_timer.start()

    def columns(self) -> int:
        m = self.model()
        if m is not None and m.rowCount() > 1:
            # policz faktyczną liczbę kolumn z położenia elementów
            y0 = self.visualRect(m.index(0)).top()
            n = m.rowCount()
            lo, hi = 1, n
            while lo < hi:
                mid = (lo + hi + 1) // 2
                if self.visualRect(m.index(mid - 1)).top() == y0:
                    lo = mid
                else:
                    hi = mid - 1
            return lo
        return max(1, self.viewport().width() // max(1, self.gridSize().width()))

    # -------------------------------------------------- renderowanie miniatur
    def _on_thumb_ready(self, *_args) -> None:
        if not self._repaint_timer.isActive():
            self._repaint_timer.start()

    def visible_rows(self, extra_screens: float = 1.0) -> range:
        m = self.model()
        if m is None or m.rowCount() == 0:
            return range(0)
        n = m.rowCount()
        g = self.gridSize()
        cols = self.columns()
        first = self.visualRect(m.index(0))
        top_y = -first.top()            # przewinięcie w pikselach
        h = self.viewport().height()
        row0 = max(0, int((top_y - h * extra_screens) // max(g.height(), 1)))
        row1 = int((top_y + h * (1 + extra_screens)) // max(g.height(), 1)) + 1
        return range(min(n, row0 * cols), min(n, row1 * cols))

    def _retain_visible(self) -> None:
        m = self.model()
        if m is None:
            return
        deleg = self.itemDelegate()
        keys = set()
        for row in self.visible_rows():
            idx = m.index(row)
            cell = idx.data(ItemRole)
            if cell is not None:
                keys.add(deleg.thumb_key(cell, self.visualRect(idx)))
        self.render.retain(self, keys)

    # ---------------------------------------------------- zaznaczenie
    def selected_rows(self) -> list[int]:
        return sorted({i.row() for i in self.selectionModel().selectedIndexes()}) if self.selectionModel() else []

    def selected_cells(self) -> list[Cell]:
        m = self.model()
        return [m.index(r).data(ItemRole) for r in self.selected_rows()]

    def select_rows(self, rows: list[int], current: "int | None" = None) -> None:
        sm = self.selectionModel()
        if sm is None:
            return
        from PySide6.QtCore import QItemSelection, QItemSelectionModel
        sel = QItemSelection()
        m = self.model()
        for r in rows:
            if 0 <= r < m.rowCount():
                idx = m.index(r)
                sel.select(idx, idx)
        sm.select(sel, QItemSelectionModel.ClearAndSelect)
        if current is not None and 0 <= current < m.rowCount():
            sm.setCurrentIndex(m.index(current), QItemSelectionModel.NoUpdate)
            self.scrollTo(m.index(current))

    # --------------------------------------------------------- zdarzenia
    def focusInEvent(self, e) -> None:
        self.show_focus = e.reason() in (Qt.TabFocusReason, Qt.BacktabFocusReason, Qt.ShortcutFocusReason)
        super().focusInEvent(e)

    def mousePressEvent(self, e) -> None:
        self.show_focus = False
        super().mousePressEvent(e)

    def wheelEvent(self, e) -> None:
        if e.modifiers() & Qt.ControlModifier:
            d = e.angleDelta().y()
            if d:
                self.thumbWheel.emit(1 if d > 0 else -1)
            e.accept()
            return
        super().wheelEvent(e)

    def mouseDoubleClickEvent(self, e) -> None:
        idx = self.indexAt(e.position().toPoint())
        if idx.isValid() and e.button() == Qt.LeftButton:
            self.previewRequested.emit(idx)
            e.accept()
            return
        super().mouseDoubleClickEvent(e)

    def keyPressEvent(self, e) -> None:
        if e.key() in (Qt.Key_Left, Qt.Key_Right, Qt.Key_Up, Qt.Key_Down, Qt.Key_Home, Qt.Key_End,
                       Qt.Key_PageUp, Qt.Key_PageDown, Qt.Key_Tab):
            self.show_focus = True
        if e.key() == Qt.Key_Space and not e.modifiers():
            idx = self.currentIndex()
            if idx.isValid():
                self.previewRequested.emit(idx)
            e.accept()
            return
        if e.key() in (Qt.Key_Return, Qt.Key_Enter) and self.mode == "src":
            self.activateRequested.emit()
            e.accept()
            return
        super().keyPressEvent(e)

    # ------------------------------------------------------ przeciąganie
    def startDrag(self, actions) -> None:
        cells = self.selected_cells()
        if not cells:
            return
        mime = QMimeData()
        if self.mode == "comp":
            mime.setData(MIME_COMP, json.dumps([c.uid for c in cells]).encode())
        else:
            mime.setData(MIME_SRC, json.dumps([[c.sid, c.page] for c in cells]).encode())
        drag = QDrag(self)
        drag.setMimeData(mime)
        pm = self._drag_pixmap(cells)
        drag.setPixmap(pm)
        drag.setHotSpot(QPoint(int(pm.width() / pm.devicePixelRatio() / 2), 18))
        drag.exec(Qt.MoveAction if self.mode == "comp" else Qt.CopyAction)
        self._clear_drop()

    def _drag_pixmap(self, cells: list[Cell]) -> QPixmap:
        dpr = self.devicePixelRatioF()
        t = self.theme
        W, H = 118, 128
        pm = QPixmap(int(W * dpr), int(H * dpr))
        pm.setDevicePixelRatio(dpr)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        show = cells[:3]
        for i, c in reversed(list(enumerate(show))):
            src = self.ws.source(c.sid)
            w, h = src.page_sizes[c.page] if src else (595, 842)
            if c.rotation in (90, 270):
                w, h = h, w
            s = min(78 / w, 100 / h)
            pw, ph = w * s, h * s
            x = 14 + i * 7 + (78 - pw) / 2
            y = 10 + i * 6 + (100 - ph) / 2
            rect = QRectF(x, y, pw, ph)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(0, 0, 0, 40))
            p.drawRoundedRect(rect.adjusted(-1, 1, 1, 4), 4, 4)
            p.setBrush(QColor("#FFFFFF"))
            p.drawRoundedRect(rect, 3, 3)
            thumb = self.render.cached_any(c.sid, c.page)
            if thumb is not None:
                p.save()
                path = QPainterPath()
                path.addRoundedRect(rect, 3, 3)
                p.setClipPath(path)
                p.translate(rect.center())
                p.rotate(c.rotation)
                tgt = QRectF(-ph / 2, -pw / 2, ph, pw) if c.rotation in (90, 270) else QRectF(-pw / 2, -ph / 2, pw, ph)
                p.drawPixmap(tgt, thumb, QRectF(thumb.rect()))
                p.restore()
            p.setPen(QPen(QColor(t.accent), 1.5))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(rect, 3, 3)
        if len(cells) > 1:
            txt = str(len(cells))
            f = QFont(self.font())
            f.setBold(True)
            f.setPointSizeF(9)
            p.setFont(f)
            bw = max(24, p.fontMetrics().horizontalAdvance(txt) + 14)
            br = QRectF(W - bw - 4, 2, bw, 24)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(t.accent))
            p.drawRoundedRect(br, 12, 12)
            p.setPen(QColor(t.accent_text))
            p.drawText(br, Qt.AlignCenter, txt)
        p.end()
        return pm

    def _accepts(self, e) -> bool:
        md = e.mimeData()
        if self.mode == "comp":
            if md.hasFormat(MIME_COMP) and e.source() is self:
                return True
            if md.hasFormat(MIME_SRC):
                return True
        return bool(supported_paths(md))

    def dragEnterEvent(self, e) -> None:
        if self._accepts(e):
            e.acceptProposedAction()
        else:
            e.ignore()

    def dragMoveEvent(self, e) -> None:
        if not self._accepts(e):
            e.ignore()
            return
        pos = e.position().toPoint()
        if self.mode == "comp":
            self._drop_index = self.insertion_index(pos)
            self._drop_pos = pos
            self.viewport().update()
        h = self.viewport().height()
        margin = 48
        if pos.y() < margin:
            self._autoscroll_dir = -max(2, (margin - pos.y()) // 3)
        elif pos.y() > h - margin:
            self._autoscroll_dir = max(2, (pos.y() - (h - margin)) // 3)
        else:
            self._autoscroll_dir = 0
        if self._autoscroll_dir and not self._autoscroll.isActive():
            self._autoscroll.start()
        elif not self._autoscroll_dir:
            self._autoscroll.stop()
        md = e.mimeData()
        if md.hasFormat(MIME_COMP) and e.source() is self:
            e.setDropAction(Qt.MoveAction)
            e.accept()
        else:
            e.acceptProposedAction()

    def dragLeaveEvent(self, e) -> None:
        self._clear_drop()

    def dropEvent(self, e) -> None:
        md = e.mimeData()
        pos = e.position().toPoint()
        index = self.insertion_index(pos) if self.mode == "comp" else -1
        self._clear_drop()
        if self.mode == "comp" and md.hasFormat(MIME_COMP) and e.source() is self:
            uids = json.loads(bytes(md.data(MIME_COMP)).decode())
            e.setDropAction(Qt.MoveAction)
            e.accept()
            self.internalMove.emit(uids, index)
            return
        if self.mode == "comp" and md.hasFormat(MIME_SRC):
            pages = [tuple(x) for x in json.loads(bytes(md.data(MIME_SRC)).decode())]
            e.acceptProposedAction()
            self.sourcePagesDropped.emit(pages, index)
            return
        paths = supported_paths(md)
        if paths:
            e.acceptProposedAction()
            self.filesDropped.emit(paths, index)
            return
        e.ignore()

    def _clear_drop(self) -> None:
        self._autoscroll.stop()
        self._autoscroll_dir = 0
        self._drop_pos = None
        if self._drop_index is not None:
            self._drop_index = None
            self.viewport().update()

    def _do_autoscroll(self) -> None:
        sb = self.verticalScrollBar()
        sb.setValue(sb.value() + int(self._autoscroll_dir))
        self.viewport().update()

    def insertion_index(self, pos: QPoint) -> int:
        m = self.model()
        n = m.rowCount() if m else 0
        if n == 0:
            return 0
        g = self.gridSize()
        first = self.visualRect(m.index(0))
        cols = self.columns()
        x = pos.x() - first.left()
        y = pos.y() - first.top()
        row = max(0, int(y // g.height()))
        col = int(round(x / g.width()))
        col = max(0, min(col, cols))
        idx = row * cols + col
        return max(0, min(idx, n))

    # ----------------------------------------------------- rysowanie nakładek
    def _page_rect_at(self, row: int) -> QRectF:
        m = self.model()
        idx = m.index(row)
        return self.itemDelegate().page_rect(idx.data(ItemRole), self.visualRect(idx))

    def _same_row(self, a: int, b: int) -> bool:
        m = self.model()
        return self.visualRect(m.index(a)).top() == self.visualRect(m.index(b)).top()

    def paintEvent(self, e) -> None:
        super().paintEvent(e)
        m = self.model()
        if m is None:
            return
        p = QPainter(self.viewport())
        p.setRenderHint(QPainter.Antialiasing)
        t = self.theme
        vp = self.viewport().rect()
        n = m.rowCount()
        # cięcia
        if self.mode == "comp":
            dpr = self.devicePixelRatioF()
            items = self.ws.items
            for row in self.visible_rows(0.2):
                if row >= len(items) or not items[row].cut_after or row == n - 1:
                    continue
                r = self.visualRect(m.index(row))
                if self._same_row(row, row + 1):
                    x = r.right() + 1
                else:
                    # koniec wiersza – znacznik tuż za stroną, nie przy krawędzi widoku
                    x = min(self._page_rect_at(row).right() + 16, vp.right() - 13)
                top = r.top() + PAD_TOP - 2
                bottom = top + self.thumb + 4
                pen = QPen(QColor(t.accent), 1.6, Qt.DashLine)
                pen.setDashPattern([3, 3])
                p.setPen(pen)
                p.drawLine(QPointF(x, top + 14), QPointF(x, bottom))
                c = QRectF(x - 11, top - 8, 22, 22)
                p.setPen(QPen(QColor(t.panel), 2))
                p.setBrush(QColor(t.accent))
                p.drawEllipse(c)
                ic = icons.icon_pixmap("scissors", t.accent_text, 13, dpr, 2.1)
                p.drawPixmap(QRectF(c.center().x() - 6.5, c.center().y() - 6.5, 13, 13), ic, QRectF(ic.rect()))
        # znacznik upuszczania
        if self._drop_index is not None and n > 0:
            k = self._drop_index
            cols = self.columns()
            at_row_end = (0 < k < n and k % cols == 0 and self._drop_pos is not None
                          and self._drop_pos.y() < self.visualRect(m.index(k)).top())
            if k >= n or at_row_end:
                r = self.visualRect(m.index(k - 1))
                x = min(self._page_rect_at(k - 1).right() + 12, vp.right() - 3)
            else:
                r = self.visualRect(m.index(k))
                if k % cols == 0:
                    x = max(self._page_rect_at(k).left() - 12, vp.left() + 3)
                else:
                    x = r.left()
            top = r.top() + PAD_TOP - 4
            h = self.thumb + 8
            col = QColor(t.drop)
            p.setPen(Qt.NoPen)
            p.setBrush(col)
            p.drawRoundedRect(QRectF(x - 1.75, top, 3.5, h), 1.75, 1.75)
            p.drawEllipse(QPointF(x, top), 4.5, 4.5)
            p.drawEllipse(QPointF(x, top + h), 4.5, 4.5)
        p.end()
