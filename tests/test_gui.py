"""GUI checks that need a Qt platform (run offscreen in CI)."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")
pytest.importorskip("pyqtgraph")

from PySide6.QtCore import QPoint, QPointF, Qt  # noqa: E402
from PySide6.QtGui import QWheelEvent  # noqa: E402
from PySide6.QtWidgets import QApplication, QComboBox, QScrollArea  # noqa: E402


@pytest.fixture(scope="module")
def win():
    from app.gui.main_window import MainWindow
    app = QApplication.instance() or QApplication([])
    w = MainWindow()
    w.resize(1100, 680)
    w.stack.setCurrentIndex(1)
    w.show()
    app.processEvents()
    yield w
    w.close()


def _wheel(widget, dy=-120):
    pos = QPointF(widget.rect().center())
    ev = QWheelEvent(pos, QPointF(widget.mapToGlobal(pos.toPoint())), QPoint(), QPoint(0, dy),
                     Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False)
    QApplication.sendEvent(widget, ev)


def test_wheel_scrolls_panel_without_changing_values(win):
    area = win.findChildren(QScrollArea)[0]
    bar = area.verticalScrollBar()
    assert bar.maximum() > 0
    bar.setValue(0)
    preset = win.preset_box.currentIndex()
    for w in (win.preset_box, win.clarity.slider, win.bands[0].slider, win.loud):
        before = w.currentIndex() if isinstance(w, QComboBox) else w.value()
        _wheel(w)
        after = w.currentIndex() if isinstance(w, QComboBox) else w.value()
        assert after == before, w
    assert win.preset_box.currentIndex() == preset
    assert bar.value() > 0


def test_clarity_slider_reaches_preset(win):
    win.load_preset("vocal", process=False)
    assert win.clarity.value() == pytest.approx(0.4)
    win.clarity.set_value(0.7)
    assert win.current_preset()["clarity"] == pytest.approx(0.7)
