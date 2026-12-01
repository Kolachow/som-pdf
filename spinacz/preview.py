"""Podgląd strony z powiększaniem (panel boczny i duże okno).

Strona jest rysowana w dwóch warstwach:
  * podstawa – cała strona w umiarkowanej rozdzielczości (najwyżej BASE_PIXELS),
  * szczegół – przy dużym powiększeniu ostry wycinek tylko widocznego fragmentu.
Dzięki temu nawet 600% nie wymaga renderowania gigantycznej bitmapy całej strony.
"""
from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import QPoint, QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QImage, QKeySequence, QPainter, QPixmap, QShortcut, QTransform
from PySide6.QtWidgets import (QDialog, QFrame, QGraphicsPixmapItem, QGraphicsScene, QGraphicsSimpleTextItem,
                               QGraphicsView, QHBoxLayout, QLabel, QMenu, QSizePolicy, QToolButton, QVBoxLayout,
                               QWidget)

from . import icons
from .i18n import Lazy, Retranslator, tr
from .models import Workspace
from .render import RenderService
from .theme import Theme, qcolor

SCREEN_DPI_FACTOR = 96.0 / 72.0   # 100% = rzeczywisty rozmiar strony na ekranie 96 dpi
ZOOM_MIN, ZOOM_MAX = 0.1, 6.0
FIT_MARGIN = 18
ZOOM_STEPS = [0.1, 0.25, 0.33, 0.5, 0.67, 0.75, 0.9, 1.0, 1.1, 1.25, 1.5, 1.75, 2.0, 2.5, 3.0, 4.0, 5.0, 6.0]
BASE_PIXELS = 6_000_000
DETAIL_PIXELS = 16_000_000


@dataclass(frozen=True)
class PreviewEntry:
    sid: int
    page: int
    rotation: int
    # tekst albo i18n.Lazy – Lazy jest tłumaczony przy wyświetlaniu, więc po zmianie języka
    # PreviewPanel.retranslate() pokaże go w nowym języku
    label: "str | Lazy"     # np. „Strona 3 z 12”
    detail: "str | Lazy"    # np. „raport.pdf · s. 5”


def _src_to_disp(x: float, y: float, w: float, h: float, rot: int) -> tuple[float, float]:
    """Punkt strony źródłowej → punkt strony obróconej o `rot` (zgodnie z ruchem wskazówek)."""
    if rot == 90:
        return h - y, x
    if rot == 180:
        return w - x, h - y
    if rot == 270:
        return y, w - x
    return x, y


def _disp_to_src(x: float, y: float, w: float, h: float, rot: int) -> tuple[float, float]:
    if rot == 90:
        return y, h - x
    if rot == 180:
        return w - x, h - y
    if rot == 270:
        return w - y, x
    return x, y


def _map_rect(r: QRectF, w: float, h: float, rot: int, fn) -> QRectF:
    x1, y1 = fn(r.left(), r.top(), w, h, rot)
    x2, y2 = fn(r.right(), r.bottom(), w, h, rot)
    return QRectF(QPointF(min(x1, x2), min(y1, y2)), QPointF(max(x1, x2), max(y1, y2)))


class PageView(QGraphicsView):
    """Widok jednej strony; jednostki sceny = punkty PDF (po obrocie), zoom = transformacja widoku."""

    zoomChanged = Signal(float)
    wheelNavigate = Signal(int)

    def __init__(self, render: RenderService, ws: Workspace, theme: Theme, parent=None):
        super().__init__(parent)
        self.render = render
        self.ws = ws
        self.theme = theme
        self.entry: "PreviewEntry | None" = None
        self.zoom = 1.0
        self.fit_mode = "page"   # "page" | "width" | None
        self._src_w = 595.0       # wymiary strony źródłowej (page.rect)
        self._src_h = 842.0
        self._page_w = 595.0      # wymiary po dodatkowym obrocie
        self._page_h = 842.0
        self._base_scale = 0.0    # px/pt wyświetlonej podstawy (0 = tymczasowa miniatura)
        self._base_job = 0
        self._detail_job = 0
        self._detail_rect: "QRectF | None" = None   # obszar szczegółu (współrzędne sceny)
        self._detail_scale = 0.0
        self._detail_need = 0.0
        self._pending_need = 0.0
        self._base_req = 0.0      # skala zleconej (jeszcze nie wyświetlonej) podstawy

        self.scene_ = QGraphicsScene(self)
        self.setScene(self.scene_)
        self.base = QGraphicsPixmapItem()
        self.base.setTransformationMode(Qt.SmoothTransformation)
        self.detail = QGraphicsPixmapItem()
        self.detail.setTransformationMode(Qt.SmoothTransformation)
        self.detail.setZValue(1)
        self.scene_.addItem(self.base)
        self.scene_.addItem(self.detail)
        self.fail_text = QGraphicsSimpleTextItem()
        self.fail_text.setZValue(2)
        self.fail_text.setVisible(False)
        self.scene_.addItem(self.fail_text)
        self._rt = Retranslator()
        self._rt(lambda: self.fail_text.setText(tr("Nie udało się wyświetlić tej strony")))
        self.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        self.setDragMode(QGraphicsView.ScrollHandDrag)
        # zakotwiczenie powiększenia liczymy sami (patrz _apply_zoom)
        self.setTransformationAnchor(QGraphicsView.NoAnchor)
        self.setResizeAnchor(QGraphicsView.AnchorViewCenter)
        self.setViewportUpdateMode(QGraphicsView.SmartViewportUpdate)
        self.setFrameShape(QFrame.NoFrame)
        self.setAlignment(Qt.AlignCenter)
        self.setMinimumSize(120, 120)

        self._render_timer = QTimer(self)
        self._render_timer.setSingleShot(True)
        self._render_timer.setInterval(110)
        self._render_timer.timeout.connect(self._request_render)
        self.horizontalScrollBar().valueChanged.connect(self._schedule_detail)
        self.verticalScrollBar().valueChanged.connect(self._schedule_detail)
        render.previewReady.connect(self._on_ready)
        render.previewFailed.connect(self._on_failed)
        render.thumbReady.connect(self._on_thumb)

    # --------------------------------------------------------------- API
    def set_theme(self, theme: Theme) -> None:
        self.theme = theme
        self.viewport().update()

    def retranslate(self) -> None:
        """Teksty rysowane w widoku w bieżącym języku (napis o błędzie – od nowa wyśrodkowany)."""
        self._rt.apply()
        if self.fail_text.isVisible():
            self._show_failed()
        self.viewport().update()

    def set_entry(self, entry: "PreviewEntry | None") -> None:
        same_page = (self.entry is not None and entry is not None and
                     (entry.sid, entry.page, entry.rotation) == (self.entry.sid, self.entry.page, self.entry.rotation))
        self.entry = entry
        if entry is None:
            self._clear_items()
            self.render.cancel_previews(self)
            self.scene_.setSceneRect(QRectF(0, 0, 1, 1))
            self.viewport().update()
            return
        if same_page:
            if self.fit_mode:
                self._apply_fit()
            return
        src = self.ws.source(entry.sid)
        if src is None:
            return
        self._src_w, self._src_h = src.page_sizes[entry.page]
        w, h = self._src_w, self._src_h
        if entry.rotation in (90, 270):
            w, h = h, w
        self._page_w, self._page_h = w, h
        self._clear_items()
        # natychmiast pokaż miniaturę (rozmytą), a ostrą wersję doczytaj
        thumb = self.render.cached_any(entry.sid, entry.page)
        if thumb is not None:
            self._show_base(thumb.toImage(), thumb.width() / max(self._src_w, 1.0), provisional=True)
        else:
            self.render.thumbnail(entry.sid, entry.page, 288)
        if self.fit_mode:
            self._apply_fit(request=False)
        else:
            self._apply_zoom(self.zoom, request=False)
        self._request_render()

    def zoom_in(self) -> None:
        self.set_zoom(next((z for z in ZOOM_STEPS if z > self.zoom + 1e-3), ZOOM_MAX), anchor_center=True)

    def zoom_out(self) -> None:
        self.set_zoom(next((z for z in reversed(ZOOM_STEPS) if z < self.zoom - 1e-3), ZOOM_MIN), anchor_center=True)

    def set_zoom(self, z: float, anchor_center: bool = True) -> None:
        self.fit_mode = None
        self._apply_zoom(z)

    def fit_page(self) -> None:
        self.fit_mode = "page"
        self._apply_fit()

    def fit_width(self) -> None:
        self.fit_mode = "width"
        self._apply_fit()

    # ------------------------------------------------------- wewnętrzne
    def _clear_items(self) -> None:
        self.base.setPixmap(QPixmap())
        self.detail.setPixmap(QPixmap())
        self.detail.setVisible(False)
        self.fail_text.setVisible(False)
        self._base_scale = 0.0
        self._base_req = 0.0
        self._detail_rect = None
        self._detail_scale = 0.0
        self._detail_need = 0.0
        # wyniki zadań dla poprzedniej strony nie mogą już trafić na ekran
        self._base_job = self._detail_job = 0
        self.render.cancel_previews(self)

    def _apply_fit(self, request: bool = True) -> None:
        if self.entry is None:
            return
        vw = max(50, self.viewport().width() - 2 * FIT_MARGIN - 6)
        vh = max(50, self.viewport().height() - 2 * FIT_MARGIN - 6)
        sx = vw / (self._page_w * SCREEN_DPI_FACTOR)
        sy = vh / (self._page_h * SCREEN_DPI_FACTOR)
        z = min(sx, sy) if self.fit_mode == "page" else sx
        self._apply_zoom(z, request=request)
        if self.fit_mode == "width":
            self.verticalScrollBar().setValue(self.verticalScrollBar().minimum())

    def _apply_zoom(self, z: float, request: bool = True, anchor: "QPoint | None" = None) -> None:
        """Zmienia powiększenie, utrzymując w miejscu środek widoku (albo punkt pod kursorem)."""
        z = max(ZOOM_MIN, min(ZOOM_MAX, z))
        vp_pt = anchor if anchor is not None else self.viewport().rect().center()
        scene_pt = self.mapToScene(vp_pt)
        self.zoom = z
        s = z * SCREEN_DPI_FACTOR
        margin = FIT_MARGIN / max(s, 0.05)
        self.scene_.setSceneRect(QRectF(-margin, -margin, self._page_w + 2 * margin, self._page_h + 2 * margin))
        self.setTransform(QTransform.fromScale(s, s))
        if self.fit_mode is None:
            d = self.mapFromScene(scene_pt) - vp_pt
            hs, vs = self.horizontalScrollBar(), self.verticalScrollBar()
            hs.setValue(hs.value() + d.x())
            vs.setValue(vs.value() + d.y())
        self.zoomChanged.emit(z)
        if request:
            self._render_timer.start()

    def _schedule_detail(self, *_args) -> None:
        if self.entry is not None and self._needed_scale() > self._base_scale * 1.05:
            self._render_timer.start()

    def _needed_scale(self) -> float:
        return self.zoom * SCREEN_DPI_FACTOR * self.devicePixelRatioF()

    def _base_target(self) -> float:
        cap = (BASE_PIXELS / max(self._src_w * self._src_h, 1.0)) ** 0.5
        return min(self._needed_scale(), cap)

    def _request_render(self) -> None:
        if self.entry is None:
            return
        e = self.entry
        base_need = self._base_target()
        have = self._base_req or self._base_scale       # zlecone zadanie ma pierwszeństwo
        if not have or abs(have - base_need) / base_need > 0.08:
            self._base_req = base_need
            self._base_job = self.render.request_preview(self, "base", e.sid, e.page, base_need)
            if self._base_job < 0:            # ta strona już wcześniej się nie wyrenderowała
                self._base_req = 0.0
                if self.base.pixmap().isNull():
                    self._show_failed()
        need = self._needed_scale()
        if need <= base_need * 1.05:
            self.detail.setVisible(False)
            self._detail_rect = None
            self._detail_job = 0
            return
        # widoczny fragment (+ zapas), przycięty do strony
        vis = self.mapToScene(self.viewport().rect()).boundingRect()
        page = QRectF(0, 0, self._page_w, self._page_h)
        vis = vis.intersected(page)
        if vis.isEmpty():
            return
        if (self._detail_rect is not None and self._detail_rect.contains(vis)
                and abs(self._detail_need - need) / need < 0.08):
            return
        mx, my = vis.width() * 0.25, vis.height() * 0.25
        want = vis.adjusted(-mx, -my, mx, my).intersected(page)
        # ogranicz liczbę pikseli: najpierw bez zapasu, w ostateczności niższa skala
        if want.width() * want.height() * need * need > DETAIL_PIXELS:
            want = vis
        scale = need
        area = max(want.width() * want.height(), 1e-6)
        if area * scale * scale > DETAIL_PIXELS:
            scale = (DETAIL_PIXELS / area) ** 0.5
        src_clip = _map_rect(want, self._src_w, self._src_h, e.rotation, _disp_to_src)
        self._pending_need = need
        self._detail_job = self.render.request_preview(
            self, "detail", e.sid, e.page, scale,
            (src_clip.left(), src_clip.top(), src_clip.right(), src_clip.bottom()))

    def _on_failed(self, owner, kind: str, job_id: int) -> None:
        if owner is not self or self.entry is None:
            return
        if kind == "base" and job_id == self._base_job:
            self._base_req = 0.0
            if self.base.pixmap().isNull():
                self._show_failed()

    def _show_failed(self) -> None:
        f = self.fail_text.font()
        f.setPointSizeF(max(6.0, self._page_w / 30))
        self.fail_text.setFont(f)
        self.fail_text.setBrush(QColor(self.theme.muted))
        br = self.fail_text.boundingRect()
        # tłumaczenie bywa dłuższe – zmniejsz czcionkę, żeby napis zmieścił się na szerokości strony
        avail = self._page_w * 0.9
        for _ in range(4):               # szerokość nie jest ściśle proporcjonalna do rozmiaru czcionki
            if not br.width() > avail > 0 or f.pointSizeF() <= 1.0:
                break
            f.setPointSizeF(max(1.0, f.pointSizeF() * avail / br.width() * 0.98))
            self.fail_text.setFont(f)
            br = self.fail_text.boundingRect()
        self.fail_text.setPos((self._page_w - br.width()) / 2, (self._page_h - br.height()) / 2)
        self.fail_text.setVisible(True)

    def _on_ready(self, owner, kind: str, job_id: int, img: QImage, scale: float, clip) -> None:
        if owner is not self or self.entry is None:
            return
        if kind == "base" and job_id == self._base_job:
            self._show_base(img, scale)
        elif kind == "detail" and job_id == self._detail_job and clip is not None:
            self._show_detail(img, scale, clip)

    def _on_thumb(self, sid: int, page: int) -> None:
        if self.entry and self._base_scale == 0.0 and (sid, page) == (self.entry.sid, self.entry.page):
            thumb = self.render.cached_any(sid, page)
            if thumb is not None and self.base.pixmap().isNull():
                self._show_base(thumb.toImage(), thumb.width() / max(self._src_w, 1.0), provisional=True)

    def _rotated(self, img: QImage) -> QImage:
        rot = self.entry.rotation if self.entry else 0
        if rot:
            img = img.transformed(QTransform().rotate(rot), Qt.SmoothTransformation)
        return img

    def _show_base(self, img: QImage, scale: float, provisional: bool = False) -> None:
        s = 1.0 / max(scale, 1e-6)
        self.base.setPixmap(QPixmap.fromImage(self._rotated(img)))
        self.base.setScale(s)
        # zaokrąglenie wymiarów bitmapy w górę – po obrocie nadmiar trafia na lewą/górną krawędź
        ex_w = img.width() * s - self._src_w
        ex_h = img.height() * s - self._src_h
        rot = self.entry.rotation if self.entry else 0
        dx, dy = {90: (-ex_h, 0.0), 180: (-ex_w, -ex_h), 270: (0.0, -ex_w)}.get(rot, (0.0, 0.0))
        self.base.setPos(dx, dy)
        self.fail_text.setVisible(False)
        if not provisional:
            self._base_scale = scale
            self._base_req = 0.0
        elif not self._base_scale:
            self._base_scale = 0.0
        self.viewport().update()

    def _show_detail(self, img: QImage, scale: float, clip) -> None:
        e = self.entry
        src_rect = QRectF(QPointF(clip[0], clip[1]), QPointF(clip[2], clip[3]))
        disp = _map_rect(src_rect, self._src_w, self._src_h, e.rotation, _src_to_disp)
        self.detail.setPixmap(QPixmap.fromImage(self._rotated(img)))
        self.detail.setScale(1.0 / max(scale, 1e-6))
        self.detail.setPos(disp.topLeft())
        self.detail.setVisible(True)
        self._detail_rect = disp
        self._detail_scale = scale
        self._detail_need = self._pending_need
        self.viewport().update()

    # ---------------------------------------------------------- zdarzenia
    def resizeEvent(self, e) -> None:
        super().resizeEvent(e)
        if self.fit_mode:
            self._apply_fit()
        else:
            self._schedule_detail()

    def wheelEvent(self, e) -> None:
        if e.modifiers() & Qt.ControlModifier:
            d = e.angleDelta().y()
            if d:
                factor = 1.15 if d > 0 else 1 / 1.15
                self.fit_mode = None
                self._apply_zoom(self.zoom * factor, anchor=e.position().toPoint())
            e.accept()
            return
        vs = self.verticalScrollBar()
        d = e.angleDelta().y()
        if self.entry is not None and d and vs.maximum() == vs.minimum():
            self.wheelNavigate.emit(1 if d < 0 else -1)
            e.accept()
            return
        super().wheelEvent(e)

    def drawBackground(self, p: QPainter, rect: QRectF) -> None:
        t = self.theme
        p.fillRect(rect, QColor(t.page_bg))
        if self.entry is None:
            return
        page = QRectF(0, 0, self._page_w, self._page_h)
        s = self.transform().m11()
        sh = qcolor(t.shadow)
        p.setPen(Qt.NoPen)
        for i, a in ((10, 0.15), (6, 0.25), (3, 0.45)):
            c = QColor(sh)
            c.setAlphaF(min(1.0, sh.alphaF() * a * 1.6))
            p.setBrush(c)
            d = i / s
            p.drawRoundedRect(page.adjusted(-d * 0.6, -d * 0.2, d * 0.6, d * 1.0), d, d)
        p.fillRect(page, QColor("#FFFFFF"))


class PreviewPanel(QWidget):
    """Podgląd z paskiem nawigacji i powiększenia."""

    navigateRequested = Signal(int)     # -1 / +1
    enlargeRequested = Signal()

    def __init__(self, render: RenderService, ws: Workspace, theme: Theme, large: bool = False, parent=None,
                 view: "PageView | None" = None):
        """view – inny widok strony (okno edycji): sama nawigacja i powiększenie, bez przycisku dużego podglądu."""
        super().__init__(parent)
        self.theme = theme
        self.large = large
        self._info_full = ""
        self._entry: "PreviewEntry | None" = None    # stan do odtworzenia tekstów w retranslate()
        self._index = 0
        self._count = 0
        self._rt = Retranslator()
        self.view = view if view is not None else PageView(render, ws, theme, self)
        self.view.zoomChanged.connect(self._zoom_changed)
        self.view.wheelNavigate.connect(self.navigateRequested)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)

        self.info = QLabel("")
        self.info.setObjectName("Muted")
        self.info.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.info.setTextInteractionFlags(Qt.NoTextInteraction)

        self.empty = QLabel()
        self._rt(lambda: self.empty.setText(
            tr("Brak strony do podglądu.") if large else
            tr("Kliknij stronę, aby zobaczyć ją tutaj.\nDwuklik albo spacja otwiera duży podgląd.")))
        self.empty.setObjectName("Muted")
        self.empty.setAlignment(Qt.AlignCenter)
        self.empty.setWordWrap(True)

        holder = QWidget()
        hl = QVBoxLayout(holder)
        hl.setContentsMargins(0, 0, 0, 0)
        hl.addWidget(self.view)
        hl.addWidget(self.empty)
        lay.addWidget(holder, 1)

        bar = QFrame()
        bar.setObjectName("ZoomBar")
        bl = QHBoxLayout(bar)
        bl.setContentsMargins(6, 4, 6, 4)
        bl.setSpacing(2)
        # skróty klawiszowe w podpowiedziach tylko w dużym podglądzie (tam działają)
        self.btn_prev = self._tool("chevron-left", lambda: (
            tr("Poprzednia strona (←)") if large else tr("Poprzednia strona")))
        self.btn_next = self._tool("chevron-right", lambda: (
            tr("Następna strona (→)") if large else tr("Następna strona")))
        self.page_label = QLabel("–")
        self.page_label.setObjectName("ZoomLabel")
        fm = self.page_label.fontMetrics()
        self.page_label.setMinimumWidth(fm.horizontalAdvance("888 / 888") + 8)
        self.btn_out = self._tool("zoom-out", lambda: tr("Pomniejsz (−)") if large else tr("Pomniejsz"))
        self.btn_in = self._tool("zoom-in", lambda: tr("Powiększ (+)") if large else tr("Powiększ"))
        self.btn_zoom = QToolButton()
        self.btn_zoom.setObjectName("ZoomCombo")
        self.btn_zoom.setText("100%")
        self._rt(lambda: self.btn_zoom.setToolTip(tr("Wybierz powiększenie")))
        self.btn_zoom.setPopupMode(QToolButton.InstantPopup)
        self.btn_zoom.setMinimumWidth(fm.horizontalAdvance("600%") + 18)
        self.btn_fit_w = self._tool("move-horizontal", lambda: (
            tr("Dopasuj do szerokości (W)") if large else tr("Dopasuj do szerokości")), checkable=True)
        self.btn_fit_p = self._tool("scan", lambda: (
            tr("Cała strona (0)") if large else tr("Cała strona", ctx="zoom")), checkable=True)
        self.btn_large = self._tool("maximize-2" if not large else "minimize-2", lambda: (
            tr("Duży podgląd (Spacja)") if not large else tr("Zamknij (Esc)")))
        zoom_menu = QMenu(self.btn_zoom)
        for z in (0.5, 0.75, 1.0, 1.25, 1.5, 2.0, 3.0, 4.0, 6.0):
            act = zoom_menu.addAction(f"{int(z * 100)}%")
            act.triggered.connect(lambda _=False, z=z: self.view.set_zoom(z, anchor_center=True))
        zoom_menu.addSeparator()
        act_fit_w = zoom_menu.addAction("")
        self._rt(lambda: act_fit_w.setText(tr("Dopasuj do szerokości")))
        act_fit_w.triggered.connect(self.view.fit_width)
        act_fit_p = zoom_menu.addAction("")
        self._rt(lambda: act_fit_p.setText(tr("Cała strona", ctx="zoom")))
        act_fit_p.triggered.connect(self.view.fit_page)
        self.btn_zoom.setMenu(zoom_menu)

        self.btn_prev.clicked.connect(lambda: self.navigateRequested.emit(-1))
        self.btn_next.clicked.connect(lambda: self.navigateRequested.emit(1))
        self.btn_in.clicked.connect(self.view.zoom_in)
        self.btn_out.clicked.connect(self.view.zoom_out)
        self.btn_fit_w.clicked.connect(self.view.fit_width)
        self.btn_fit_p.clicked.connect(self.view.fit_page)
        self.btn_large.clicked.connect(self.enlargeRequested)

        bl.addWidget(self.btn_prev)
        bl.addWidget(self.page_label)
        bl.addWidget(self.btn_next)
        bl.addSpacing(4)
        bl.addWidget(_vdiv())
        bl.addSpacing(4)
        bl.addWidget(self.btn_out)
        bl.addWidget(self.btn_zoom)
        bl.addWidget(self.btn_in)
        if large or view is not None:
            # w panelu bocznym dopasowania są dostępne z menu powiększenia
            bl.addSpacing(4)
            bl.addWidget(_vdiv())
            bl.addSpacing(4)
            bl.addWidget(self.btn_fit_w)
            bl.addWidget(self.btn_fit_p)
        else:
            self.btn_fit_w.hide()
            self.btn_fit_p.hide()
        bl.addStretch(1)
        bl.addWidget(self.btn_large)
        if view is not None:
            self.btn_large.hide()

        self.bar = bar
        lay.addWidget(self.info)
        lay.addWidget(bar)
        self._set_enabled(False)
        self._refresh_icons()

    def _tool(self, name: str, tip, checkable: bool = False) -> QToolButton:
        """`tip` – funkcja zwracająca podpowiedź w bieżącym języku (ponawiana w retranslate())."""
        b = QToolButton()
        b.setProperty("icon_name", name)
        self._rt(lambda: b.setToolTip(tip()))
        b.setCheckable(checkable)
        b.setIconSize(QSize(18, 18))
        b.setAutoRaise(True)
        return b

    def _refresh_icons(self) -> None:
        for b in self.findChildren(QToolButton):
            name = b.property("icon_name")
            if name:
                b.setIcon(icons.icon(name, self.theme))

    def set_theme(self, theme: Theme) -> None:
        self.theme = theme
        self.view.set_theme(theme)
        self._refresh_icons()

    def _set_enabled(self, on: bool) -> None:
        for w in (self.btn_prev, self.btn_next, self.btn_in, self.btn_out, self.btn_zoom,
                  self.btn_fit_w, self.btn_fit_p, self.btn_large):
            w.setEnabled(on)
        self.view.setVisible(on)
        self.empty.setVisible(not on)
        self.info.setVisible(on)

    def retranslate(self) -> None:
        """Stałe teksty (podpowiedzi, menu, napis pustego podglądu) i teksty bieżącej strony
        w bieżącym języku."""
        self._rt.apply()
        self.view.retranslate()
        self._update_texts()

    def show_entry(self, entry: "PreviewEntry | None", index: int = 0, count: int = 0) -> None:
        self._set_enabled(entry is not None)
        if self.large:
            self.btn_large.setEnabled(True)
        self.view.set_entry(entry)
        self._entry, self._index, self._count = entry, index, count
        self._update_texts()
        if entry is None:
            return
        self.btn_prev.setEnabled(index > 0)
        self.btn_next.setEnabled(index < count - 1)

    def _update_texts(self) -> None:
        e = self._entry
        if e is None:
            self.page_label.setText("–")
            self._set_info("")
            return
        self.page_label.setText(f"{self._index + 1} / {self._count}")
        # dwa niezależne, pełne opisy (Lazy tłumaczy się tutaj – w bieżącym języku)
        self._set_info("  ·  ".join((str(e.label), str(e.detail))))

    def _set_info(self, text: str) -> None:
        self._info_full = text
        self._elide_info()
        self.info.setToolTip(text)

    def _elide_info(self) -> None:
        fm = self.info.fontMetrics()
        self.info.setText(fm.elidedText(self._info_full, Qt.ElideMiddle, max(40, self.info.width())))

    def resizeEvent(self, e) -> None:
        super().resizeEvent(e)
        self._elide_info()

    def _zoom_changed(self, z: float) -> None:
        self.btn_zoom.setText(f"{round(z * 100)}%")
        self.btn_fit_w.setChecked(self.view.fit_mode == "width")
        self.btn_fit_p.setChecked(self.view.fit_mode == "page")


def _vdiv() -> QFrame:
    f = QFrame()
    f.setObjectName("VDivider")
    f.setFixedHeight(18)
    return f


class PreviewDialog(QDialog):
    """Duży podgląd strony (Esc zamyka, strzałki zmieniają stronę)."""

    navigateRequested = Signal(int)

    def __init__(self, render: RenderService, ws: Workspace, theme: Theme, parent=None):
        super().__init__(parent)
        self._rt = Retranslator()
        self._rt(lambda: self.setWindowTitle(tr("Podgląd strony")))
        self.setWindowFlag(Qt.WindowMaximizeButtonHint, True)
        self.setWindowFlag(Qt.WindowContextHelpButtonHint, False)
        self.setModal(False)
        self.panel = PreviewPanel(render, ws, theme, large=True, parent=self)
        self.panel.enlargeRequested.connect(self.close)
        self.panel.navigateRequested.connect(self.navigateRequested)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 16, 16, 14)
        lay.addWidget(self.panel)
        for key, fn in (
            (Qt.Key_Left, lambda: self.navigateRequested.emit(-1)),
            (Qt.Key_Right, lambda: self.navigateRequested.emit(1)),
            (Qt.Key_PageUp, lambda: self.navigateRequested.emit(-1)),
            (Qt.Key_PageDown, lambda: self.navigateRequested.emit(1)),
            (Qt.Key_Plus, self.panel.view.zoom_in),
            (Qt.Key_Equal, self.panel.view.zoom_in),
            (Qt.Key_Minus, self.panel.view.zoom_out),
            (Qt.Key_0, self.panel.view.fit_page),
            (Qt.Key_W, self.panel.view.fit_width),
            (Qt.Key_Space, self.close),
        ):
            sc = QShortcut(QKeySequence(key), self)
            sc.activated.connect(fn)
        for seq in ("Ctrl++", "Ctrl+="):
            QShortcut(QKeySequence(seq), self).activated.connect(self.panel.view.zoom_in)
        QShortcut(QKeySequence("Ctrl+-"), self).activated.connect(self.panel.view.zoom_out)

    def set_theme(self, theme: Theme) -> None:
        self.panel.set_theme(theme)
        self._theme = theme

    def retranslate(self) -> None:
        """Tytuł okna i cały panel podglądu w bieżącym języku."""
        self._rt.apply()
        self.panel.retranslate()

    def showEvent(self, e):
        super().showEvent(e)
        theme = getattr(self, "_theme", None)
        if theme is not None:
            from .widgets import apply_titlebar
            apply_titlebar(self, theme)
