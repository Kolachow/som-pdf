"""Suwaki: okrągły, cały widoczny uchwyt i zwykłe zachowanie."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture(scope="module")
def app():
    from PySide6.QtWidgets import QApplication
    a = QApplication.instance() or QApplication([])
    yield a


@pytest.fixture
def slider(app):
    from spinacz import theme
    from spinacz.widgets import Slider
    made = []

    def make(t=None, **kw):
        s = Slider(**kw)
        s.setStyleSheet(theme.build_qss(t or theme.LIGHT) + "QSlider{background:#ff00ff}"
                        "QSlider::groove:horizontal,QSlider::sub-page:horizontal{background:transparent}")
        s.setRange(0, 100)
        s.resize(200, s.sizeHint().height())
        s.show()
        app.processEvents()
        made.append(s)
        return s
    yield make
    for s in made:
        s.close()
        s.deleteLater()


@pytest.mark.parametrize("dark", (False, True))
@pytest.mark.parametrize("value", (0, 50, 100))
def test_handle_is_a_whole_circle(slider, dark, value):
    from spinacz import theme
    s = slider(theme.DARK if dark else theme.LIGHT)
    s.setValue(value)
    im = s.grab().toImage()
    pts = [(x, y) for y in range(im.height()) for x in range(im.width())
           if abs(im.pixelColor(x, y).red() - 255) + im.pixelColor(x, y).green() + abs(im.pixelColor(x, y).blue() - 255) > 60]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    w, h = max(xs) - min(xs) + 1, max(ys) - min(ys) + 1
    assert abs(w - h) <= 1 and w >= 13
    assert min(ys) > 0 and max(ys) < im.height() - 1                    # nieprzycięty u góry i dołu
    assert min(xs) >= 0 and max(xs) <= im.width() - 1
    assert abs(min(ys) - (im.height() - 1 - max(ys))) <= 1              # pośrodku
    rows = {y: [p[0] for p in pts if p[1] == y] for y in set(ys)}
    top, mid = rows[min(ys)], rows[(min(ys) + max(ys)) // 2]
    assert len(top) < len(mid) * .75                                    # zaokrąglony, a nie ucięty płasko


def test_click_moves_the_handle_there(slider):
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest
    s = slider()
    for x, low, high in ((100, 47, 53), (198, 97, 100), (2, 0, 3)):
        QTest.mouseClick(s, Qt.LeftButton, pos=QPoint(x, s.height() // 2))
        assert low <= s.value() <= high and not s.isSliderDown()
    v = s.value()
    QTest.mouseClick(s, Qt.LeftButton, pos=QPoint(7, s.height() // 2))  # sam uchwyt
    assert s.value() == v


@pytest.mark.parametrize("wheel", (False, True))
def test_wheel_without_focus(app, slider, wheel):
    from PySide6.QtCore import QPoint, QPointF, Qt
    from PySide6.QtGui import QWheelEvent
    s = slider(wheel=wheel)
    s.setValue(50)
    s.clearFocus()
    e = QWheelEvent(QPointF(5, 5), QPointF(5, 5), QPoint(), QPoint(0, 120), Qt.NoButton, Qt.NoModifier, Qt.NoScrollPhase, False)
    app.sendEvent(s, e)
    assert (s.value() != 50) is wheel


def test_program_uses_only_this_slider():
    import glob
    root = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "spinacz")
    for path in glob.glob(os.path.join(root, "**", "*.py"), recursive=True):
        with open(path, encoding="utf-8") as f:
            assert "QSlider(Qt" not in f.read(), path
