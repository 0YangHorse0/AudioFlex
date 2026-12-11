"""UI widgets: toggle, cards, sliders, stat tiles, plots, drop zone."""
from __future__ import annotations

import os

os.environ.setdefault("PYQTGRAPH_QT_LIB", "PySide6")

import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import QEvent, QObject, Property, QEasingCurve, QPropertyAnimation, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (QAbstractButton, QAbstractScrollArea, QApplication, QButtonGroup, QComboBox, QFrame, QHBoxLayout, QLabel, QPushButton,
                               QSizePolicy, QSlider, QVBoxLayout, QWidget)

from . import theme
from .icons import app_pixmap

pg.setConfigOptions(antialias=True)


def label(text: str = "", role: str | None = None) -> QLabel:
    w = QLabel(text)
    if role:
        w.setProperty("role", role)
    return w


# ---------------------------------------------------------------- wheel guard
class WheelGuard(QObject):
    """Sends mouse-wheel events from sliders and drop-down lists to the scroll area.

    Without it, scrolling the settings panel changes whichever control passes under the
    cursor (and the panel scrolls at the same time). Values change only by dragging,
    clicking or the keyboard.
    """

    def __init__(self, area: QAbstractScrollArea):
        super().__init__(area)
        self._area = area

    def install(self, root: QWidget) -> None:
        for w in (*root.findChildren(QSlider), *root.findChildren(QComboBox)):
            w.setFocusPolicy(Qt.FocusPolicy.StrongFocus)  # the wheel must not focus it either
            w.installEventFilter(self)

    def eventFilter(self, obj, e):
        if e.type() == QEvent.Type.Wheel:
            QApplication.sendEvent(self._area.verticalScrollBar(), e)
            return True
        return super().eventFilter(obj, e)


# ---------------------------------------------------------------- toggle
class Toggle(QAbstractButton):
    """Animated on/off switch."""

    def __init__(self, checked: bool = False, parent=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setChecked(checked)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(38, 22)
        self._pos = 1.0 if checked else 0.0
        self._anim = QPropertyAnimation(self, b"knob", self, duration=140,
                                        easingCurve=QEasingCurve.Type.OutCubic)
        self.toggled.connect(self._animate)

    def _animate(self, on: bool):
        self._anim.stop()
        self._anim.setStartValue(self._pos)
        self._anim.setEndValue(1.0 if on else 0.0)
        self._anim.start()

    def _get(self):
        return self._pos

    def _set(self, v):
        self._pos = v
        self.update()

    knob = Property(float, _get, _set)

    def setChecked(self, on: bool):  # no animation when set programmatically
        super().setChecked(on)
        self._pos = 1.0 if on else 0.0
        self.update()

    def sizeHint(self):
        return QSize(38, 22)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        off, on = QColor("#343a48"), QColor(theme.ACCENT)
        if not self.isEnabled():
            on = QColor(theme.FAINT)
        c = QColor(
            int(off.red() + (on.red() - off.red()) * self._pos),
            int(off.green() + (on.green() - off.green()) * self._pos),
            int(off.blue() + (on.blue() - off.blue()) * self._pos))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(c)
        p.drawRoundedRect(QRectF(0, 0, 38, 22), 11, 11)
        p.setBrush(QColor("#ffffff"))
        p.drawEllipse(QRectF(3 + self._pos * 16, 3, 16, 16))


# ---------------------------------------------------------------- card
class Card(QFrame):
    """Module card: title, hint, optional on/off switch, body."""
    toggled = Signal(bool)

    def __init__(self, title: str, hint: str = "", switch: bool | None = None, parent=None):
        super().__init__(parent)
        self.setObjectName("card")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 16)
        lay.setSpacing(10)
        head = QHBoxLayout()
        head.setSpacing(8)
        titles = QVBoxLayout()
        titles.setSpacing(1)
        titles.addWidget(label(title, "title"))
        if hint:
            h = label(hint, "small")
            h.setWordWrap(True)
            titles.addWidget(h)
        head.addLayout(titles, 1)
        self.switch: Toggle | None = None
        if switch is not None:
            self.switch = Toggle(switch)
            self.switch.toggled.connect(self._on_toggle)
            head.addWidget(self.switch, 0, Qt.AlignmentFlag.AlignTop)
        lay.addLayout(head)
        self.body = QWidget()
        self.body_layout = QVBoxLayout(self.body)
        self.body_layout.setContentsMargins(0, 0, 0, 0)
        self.body_layout.setSpacing(8)
        lay.addWidget(self.body)
        if self.switch is not None:
            self.body.setEnabled(switch)

    def add(self, w: QWidget | None = None, layout=None):
        if w is not None:
            self.body_layout.addWidget(w)
        if layout is not None:
            self.body_layout.addLayout(layout)

    def is_on(self) -> bool:
        return self.switch is None or self.switch.isChecked()

    def set_on(self, on: bool):
        if self.switch is not None:
            self.switch.blockSignals(True)
            self.switch.setChecked(on)
            self.switch.blockSignals(False)
            self.body.setEnabled(on)

    def _on_toggle(self, on: bool):
        self.body.setEnabled(on)
        self.toggled.emit(on)


# ---------------------------------------------------------------- sliders
class ParamSlider(QWidget):
    """Horizontal slider for a float value: label and value on top, slider below.
    Double-click resets it to the default."""
    valueChanged = Signal(float)

    def __init__(self, text: str, lo: float, hi: float, step: float, value: float,
                 fmt=lambda v: f"{v:g}", tip: str = "", parent=None):
        super().__init__(parent)
        self._lo, self._step, self._fmt, self._default = lo, step, fmt, value
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(0, round((hi - lo) / step))
        self.slider.setCursor(Qt.CursorShape.PointingHandCursor)
        self.name = label(text, "muted")
        self.val = label("", "value")
        self.val.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        if tip:
            self.setToolTip(tip)
        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        top.addWidget(self.name)
        top.addStretch(1)
        top.addWidget(self.val)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(2)
        lay.addLayout(top)
        lay.addWidget(self.slider)
        self.slider.valueChanged.connect(self._changed)
        self.set_value(value)

    def value(self) -> float:
        return round(self._lo + self.slider.value() * self._step, 6)

    def set_value(self, v: float) -> None:
        self.slider.blockSignals(True)
        self.slider.setValue(round((v - self._lo) / self._step))
        self.slider.blockSignals(False)
        self.val.setText(self._fmt(self.value()))

    def mouseDoubleClickEvent(self, e):
        self.set_value(self._default)
        self.valueChanged.emit(self.value())

    def _changed(self, _):
        self.val.setText(self._fmt(self.value()))
        self.valueChanged.emit(self.value())


class EqBand(QWidget):
    """Vertical EQ band: value on top, slider, frequency below.
    Double-click resets it to 0 dB."""
    valueChanged = Signal(float)

    def __init__(self, freq_label: str, parent=None):
        super().__init__(parent)
        self.slider = QSlider(Qt.Orientation.Vertical)
        self.slider.setRange(-24, 24)  # 0.5 dB steps, ±12 dB range
        self.slider.setMinimumHeight(130)
        self.slider.setCursor(Qt.CursorShape.PointingHandCursor)
        self.slider.setToolTip("Double-click to reset to 0 dB")
        self.val = label("0", "value")
        self.freq = label(freq_label, "small")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)
        for w in (self.val, self.slider, self.freq):
            lay.addWidget(w, 0, Qt.AlignmentFlag.AlignHCenter)
        self.slider.valueChanged.connect(self._changed)
        self._update_label()

    def value(self) -> float:
        return self.slider.value() / 2

    def set_value(self, v: float):
        self.slider.blockSignals(True)
        self.slider.setValue(round(v * 2))
        self.slider.blockSignals(False)
        self._update_label()

    def mouseDoubleClickEvent(self, e):
        self.set_value(0)
        self.valueChanged.emit(0.0)

    def _update_label(self):
        v = self.value()
        self.val.setText("0" if v == 0 else f"{v:+g}")
        self.val.setStyleSheet(f"color: {theme.ACCENT if v else theme.MUTED}; font-weight: {600 if v else 400};")

    def _changed(self, _):
        self._update_label()
        self.valueChanged.emit(self.value())


class Segmented(QWidget):
    """Segmented button group with a single selection."""
    changed = Signal(int)

    def __init__(self, options: list[str], index: int = 0, parent=None):
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        self.group = QButtonGroup(self)
        self.buttons: list[QPushButton] = []
        for i, text in enumerate(options):
            b = QPushButton(text)
            b.setObjectName("seg")
            b.setCheckable(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setProperty("pos", "first" if i == 0 else "last" if i == len(options) - 1 else "mid")
            b.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            self.group.addButton(b, i)
            self.buttons.append(b)
            lay.addWidget(b)
        self.buttons[index].setChecked(True)
        self.group.idClicked.connect(self.changed)

    def index(self) -> int:
        return self.group.checkedId()

    def set_index(self, i: int):
        self.buttons[i].setChecked(True)


# ---------------------------------------------------------------- stat tile
class StatTile(QFrame):
    def __init__(self, title: str, unit: str, tip: str = "", parent=None):
        super().__init__(parent)
        self.setObjectName("tile")
        if tip:
            self.setToolTip(tip)
        self.unit = unit
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 10)
        lay.setSpacing(2)
        lay.addWidget(label(title, "small"))
        self.value = QLabel("—")
        self.value.setTextFormat(Qt.TextFormat.RichText)
        lay.addWidget(self.value)
        self.set(None, None)

    def set(self, before: float | None, after: float | None):
        def f(v):
            return "—" if v is None or not np.isfinite(v) else f"{v:.1f}"
        self.value.setText(
            f"<span style='color:{theme.MUTED}; font-size:11pt'>{f(before)}</span>"
            f"<span style='color:{theme.FAINT}; font-size:11pt'>&nbsp;→&nbsp;</span>"
            f"<span style='color:{theme.TEXT}; font-size:15pt; font-weight:600'>{f(after)}</span>"
            f"<span style='color:{theme.MUTED}; font-size:9pt'>&nbsp;{self.unit}</span>")


# ---------------------------------------------------------------- plots
class TimeAxis(pg.AxisItem):
    def tickStrings(self, values, scale, spacing):
        if spacing < 1:  # sub-second ticks: show tenths so the labels stay distinct
            return [f"{m}:{s / 10:04.1f}" for m, s in (divmod(round(v * 10), 600) for v in values)]
        return [f"{m}:{s:02d}" for m, s in (divmod(round(v), 60) for v in values)]


def _style_plot(w: pg.PlotWidget):
    w.setBackground(theme.SURFACE)
    w.setMenuEnabled(False)
    w.setMouseEnabled(x=False, y=False)
    w.hideButtons()
    pi = w.getPlotItem()
    for name in ("left", "bottom"):
        ax = pi.getAxis(name)
        ax.setPen(pg.mkPen(theme.BORDER))
        ax.setTextPen(pg.mkPen(theme.MUTED))
        ax.setStyle(tickLength=0)


class WaveformView(pg.PlotWidget):
    """Waveform: processed signal filled, original outlined on top. Click to seek."""
    seekRequested = Signal(float)

    def __init__(self, parent=None):
        super().__init__(parent, axisItems={"bottom": TimeAxis("bottom")})
        _style_plot(self)
        self.hideAxis("left")
        self.setYRange(-1.05, 1.05, padding=0)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.getPlotItem().setContentsMargins(4, 6, 8, 0)
        self._items: list = []
        self.playhead = pg.InfiniteLine(pos=0, angle=90, pen=pg.mkPen(theme.PLAYHEAD, width=2))
        self.playhead.setZValue(10)
        self.addItem(self.playhead)
        self.addItem(pg.InfiniteLine(pos=0, angle=0, pen=pg.mkPen(theme.BORDER)))
        self.scene().sigMouseClicked.connect(self._click)

    def display(self, a, b=None):  # a, b: Analysis (original, processed)
        for it in self._items:
            self.removeItem(it)
        self._items.clear()
        if b is not None:
            acc = QColor(theme.ACCENT)
            hi = pg.PlotDataItem(b.env_t, b.env_hi, pen=pg.mkPen(acc, width=1))
            lo = pg.PlotDataItem(b.env_t, b.env_lo, pen=pg.mkPen(acc, width=1))
            acc.setAlpha(120)
            fill = pg.FillBetweenItem(hi, lo, brush=pg.mkBrush(acc))
            self._items += [hi, lo, fill]
        if a is not None:
            col = QColor(theme.ORIGINAL)
            if b is None:
                hi = pg.PlotDataItem(a.env_t, a.env_hi, pen=pg.mkPen(col))
                lo = pg.PlotDataItem(a.env_t, a.env_lo, pen=pg.mkPen(col))
                col.setAlpha(110)
                self._items += [hi, lo, pg.FillBetweenItem(hi, lo, brush=pg.mkBrush(col))]
            else:
                col.setAlpha(200)
                self._items += [pg.PlotDataItem(a.env_t, a.env_hi, pen=pg.mkPen(col, width=1)),
                                pg.PlotDataItem(a.env_t, a.env_lo, pen=pg.mkPen(col, width=1))]
            self.setXRange(0, float(a.env_t[-1]) if a.env_t.size else 1, padding=0)
        for it in self._items:
            self.addItem(it)

    def set_position(self, sec: float) -> None:
        self.playhead.setValue(sec)

    def _click(self, ev):
        if ev.button() == Qt.MouseButton.LeftButton:
            p = self.getPlotItem().vb.mapSceneToView(ev.scenePos())
            self.seekRequested.emit(max(0.0, p.x()))


class SpectrumView(pg.PlotWidget):
    """Smoothed before/after spectrum on a log frequency axis."""
    TICKS = [(20, "20"), (50, "50"), (100, "100"), (200, "200"), (500, "500"), (1000, "1k"),
             (2000, "2k"), (5000, "5k"), (10000, "10k"), (20000, "20k")]

    def __init__(self, parent=None):
        super().__init__(parent)
        _style_plot(self)
        self.setLogMode(x=True, y=False)
        self.setXRange(np.log10(20), np.log10(20000), padding=0)
        self.getAxis("bottom").setTicks([[(np.log10(f), t) for f, t in self.TICKS]])
        self.getAxis("left").setWidth(34)
        self.showGrid(x=True, y=True, alpha=0.08)
        self.getPlotItem().setContentsMargins(0, 6, 8, 0)
        self._items: list = []

    def display(self, a, b=None):
        for it in self._items:
            self.removeItem(it)
        self._items.clear()
        curves = [x for x in (a, b) if x is not None]
        if not curves:
            return
        floor = min(float(np.percentile(c.spec_db, 2)) for c in curves) - 6
        top = max(float(c.spec_db.max()) for c in curves) + 4
        if b is not None:
            acc = QColor(theme.ACCENT)
            acc.setAlpha(45)
            item = self.plot(b.spec_f, b.spec_db, pen=pg.mkPen(theme.ACCENT, width=2),
                             fillLevel=floor, brush=pg.mkBrush(acc))
            self._items.append(item)
        if a is not None:
            item = self.plot(a.spec_f, a.spec_db, pen=pg.mkPen(theme.ORIGINAL, width=1.5,
                                                                 style=Qt.PenStyle.DashLine if b is not None else Qt.PenStyle.SolidLine))
            self._items.append(item)
        self.setYRange(floor, top, padding=0)


# ---------------------------------------------------------------- empty state
class DropZone(QFrame):
    """Large "drop a file here" area on the start screen."""
    openRequested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("drop")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(40, 40, 40, 40)
        lay.setSpacing(10)
        lay.addStretch(1)
        logo = QLabel()
        logo.setPixmap(app_pixmap(96 * 2))
        logo.setScaledContents(True)
        logo.setFixedSize(96, 96)
        lay.addWidget(logo, 0, Qt.AlignmentFlag.AlignHCenter)
        lay.addSpacing(8)
        title = label("Drop an audio file here", "hero")
        lay.addWidget(title, 0, Qt.AlignmentFlag.AlignHCenter)
        sub = label("AudioFlex makes it cleaner, fuller and louder. Compare before and after with a single key.", "muted")
        sub.setWordWrap(True)
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(sub)  # full width: otherwise word wrap miscalculates the height and clips the text
        lay.addSpacing(12)
        self.button = QPushButton("Choose a file…")
        self.button.setObjectName("primary")
        self.button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.button.setMinimumWidth(180)
        self.button.clicked.connect(self.openRequested)
        lay.addWidget(self.button, 0, Qt.AlignmentFlag.AlignHCenter)
        lay.addSpacing(6)
        lay.addWidget(label("MP3 · WAV · FLAC · OGG · M4A · AAC · OPUS · AIFF", "small"), 0,
                      Qt.AlignmentFlag.AlignHCenter)
        lay.addStretch(1)

    def set_hover(self, on: bool):
        self.setProperty("hover", "true" if on else "false")
        self.style().unpolish(self)
        self.style().polish(self)
