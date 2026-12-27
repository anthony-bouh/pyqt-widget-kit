"""Horizontal numeric sliders with editable values and optional units."""

from __future__ import annotations

import math

from PyQt6 import QtCore, QtGui, QtWidgets
from PyQt6.QtCore import Qt, pyqtSignal

from .theme import _icon_size, _layout_spacing


class HorizontalSlider(QtWidgets.QSlider):
    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        if "orientation" not in kwargs and (not args or not isinstance(args[0], Qt.Orientation)):
            self.setOrientation(Qt.Orientation.Horizontal)
        self.setTracking(True)


class _Track(QtWidgets.QWidget):
    """Paint one or two handles. The spin boxes own the actual numeric values."""

    def __init__(self, owner: _NumericSlider) -> None:
        super().__init__(owner)
        self.owner = owner
        self.active = 0
        self.dragging = False
        self._joined_at: float | None = None
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setSizePolicy(QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Fixed)
        self.setMinimumWidth(56)
        self.setAccessibleName("Adjust value" if len(owner._boxes) == 1 else "Adjust interval")
        tip = "Use arrow keys to adjust."
        if len(owner._boxes) == 2:
            tip += " Space switches between range handles."
        self.setToolTip(tip)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def sizeHint(self) -> QtCore.QSize:
        return QtCore.QSize(164, self.owner._boxes[0].sizeHint().height())

    def _x(self, value: float) -> float:
        lo, hi = self.owner.minimum(), self.owner.maximum()
        fraction = (value - lo) / (hi - lo) if hi > lo else 0
        if self.isRightToLeft():
            fraction = 1 - fraction
        return 10 + fraction * (self.width() - 20)

    def paintEvent(self, event) -> None:
        centers = [self._x(box.value()) for box in self.owner._boxes]
        y = self.height() / 2
        radius = min(_icon_size(self) / 2 - 1, y - 2)
        palette = self.palette()
        accent = palette.highlight().color()
        rail = palette.text().color()
        rail.setAlpha(48)
        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(rail)
        painter.drawRoundedRect(QtCore.QRectF(8, y - 2, self.width() - 16, 4), 2, 2)
        start = centers[0] if len(centers) == 2 else self._x(self.owner.minimum())
        end = centers[-1]
        painter.setBrush(accent)
        painter.drawRoundedRect(QtCore.QRectF(min(start, end), y - 2, abs(end - start), 4), 2, 2)
        for index in sorted(range(len(centers)), key=lambda i: i == self.active):
            point = QtCore.QPointF(centers[index], y)
            focused = self.hasFocus() and index == self.active
            if focused or (self.underMouse() and self.isEnabled()):
                halo = QtGui.QColor(accent)
                halo.setAlpha(65 if focused else 35)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(halo)
                painter.drawEllipse(point, 10, 10)
            painter.setBrush(palette.base())
            painter.setPen(QtGui.QPen(accent, 3 if focused else 2))
            painter.drawEllipse(point, radius, radius)
        painter.end()

    def enterEvent(self, event) -> None:
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self.update()
        super().leaveEvent(event)

    def focusInEvent(self, event: QtGui.QFocusEvent) -> None:
        super().focusInEvent(event)
        self.update()

    def focusOutEvent(self, event: QtGui.QFocusEvent) -> None:
        super().focusOutEvent(event)
        self.update()

    def mousePressEvent(self, event: QtGui.QMouseEvent) -> None:
        if event.button() != Qt.MouseButton.LeftButton:
            event.ignore()
            return
        x = event.position().x()
        self._joined_at = None
        if len(self.owner._boxes) == 2:
            a, b = [self._x(box.value()) for box in self.owner._boxes]
            if a == b:
                # When both handles overlap, let the direction of the first
                # movement decide which end to reopen.
                self._joined_at = x if abs(x - a) <= 6 else a
            else:
                self.active = int(abs(x - b) < abs(x - a))
        self.dragging = True
        self._move_to(x)

    def mouseMoveEvent(self, event: QtGui.QMouseEvent) -> None:
        if self.dragging:
            self._move_to(event.position().x())

    def mouseReleaseEvent(self, event: QtGui.QMouseEvent) -> None:
        if self.dragging and event.button() == Qt.MouseButton.LeftButton:
            self._move_to(event.position().x())
            self.dragging = False

    def _move_to(self, x: float) -> None:
        if self._joined_at is not None:
            if abs(x - self._joined_at) < 1:
                return
            self.active = int((x > self._joined_at) != self.isRightToLeft())
            self._joined_at = None
        if self.isRightToLeft():
            x = self.width() - x
        ratio = (x - 10) / (self.width() - 20)
        lo, hi = self.owner.minimum(), self.owner.maximum()
        step = self.owner.singleStep()
        ratio = max(0.0, min(1.0, ratio))
        value = hi if ratio == 1 else lo + round(ratio * (hi - lo) / step) * step
        self.owner._boxes[self.active].setValue(value)
        self.update()

    def keyPressEvent(self, event: QtGui.QKeyEvent) -> None:
        key = event.key()
        box = self.owner._boxes[self.active]
        if key == Qt.Key.Key_Space and len(self.owner._boxes) == 2:
            self.active = 1 - self.active
            self.update()
        elif key == Qt.Key.Key_Home:
            box.setValue(box.minimum())
        elif key == Qt.Key.Key_End:
            box.setValue(box.maximum())
        elif key in (Qt.Key.Key_Left, Qt.Key.Key_Right, Qt.Key.Key_Up, Qt.Key.Key_Down):
            up = key in (Qt.Key.Key_Right, Qt.Key.Key_Up)
            if self.isRightToLeft() and key in (Qt.Key.Key_Left, Qt.Key.Key_Right):
                up = not up
            box.stepBy(1 if up else -1)
        else:
            super().keyPressEvent(event)


class _NumericSlider(QtWidgets.QWidget):
    def __init__(
        self, parent, *, count: int, minimum: float, maximum: float, decimals: int,
        step: float | None, suffix: str,
    ) -> None:
        super().__init__(parent)
        self.setSizePolicy(QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Fixed)
        self._boxes = [QtWidgets.QDoubleSpinBox(self) for _ in range(count)]
        self.slider = _Track(self)
        self.setFocusProxy(self.slider)
        layout = QtWidgets.QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self._update_spacing()
        if count == 2:
            layout.addWidget(self._boxes[0])
        layout.addWidget(self.slider, 1)
        layout.addWidget(self._boxes[-1])
        self._last_values: tuple[float, ...] = ()
        self._auto_step = step is None
        for box in self._boxes:
            box.setKeyboardTracking(False)
            box.setSuffix(suffix)
            box.setButtonSymbols(QtWidgets.QAbstractSpinBox.ButtonSymbols.NoButtons)
            box.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._set_precision(decimals, step)
        self.setRange(minimum, maximum)
        for box in self._boxes:
            box.valueChanged.connect(self._sync)

    def _update_spacing(self) -> None:
        self.layout().setSpacing(_layout_spacing())
        self.slider.updateGeometry()

    def changeEvent(self, event: QtCore.QEvent) -> None:
        super().changeEvent(event)
        if event.type() == QtCore.QEvent.Type.StyleChange and hasattr(self, "slider"):
            self._update_spacing()
            self._size_editors()

    def setFont(self, font: QtGui.QFont) -> None:
        super().setFont(font)
        for box in self._boxes:
            box.setFont(font)
        self._size_editors()

    def _set_precision(self, decimals: int, step: float | None) -> None:
        if not 0 <= decimals <= 15:
            raise ValueError("decimals must be between 0 and 15")
        quantum = 10.0 ** -decimals
        if step is None:
            step = quantum
        if not math.isfinite(step) or step < quantum:
            raise ValueError("step must fit the selected decimal precision")
        for box in self._boxes:
            with QtCore.QSignalBlocker(box):
                box.setDecimals(decimals)
                box.setSingleStep(step)

    def decimals(self) -> int:
        return self._boxes[0].decimals()

    def setDecimals(self, decimals: int) -> None:
        self._set_precision(decimals, None if self._auto_step else self.singleStep())
        self.setRange(self.minimum(), self.maximum())

    def setSuffix(self, suffix: str) -> None:
        for box in self._boxes:
            box.setSuffix(suffix)
        self._size_editors()

    def _size_editors(self) -> None:
        if len(self._boxes) == 2:
            width = max(box.sizeHint().width() for box in self._boxes)
            for box in self._boxes:
                box.setMinimumWidth(width)

    def suffix(self) -> str:
        return self._boxes[0].suffix()

    def setSingleStep(self, step: float) -> None:
        self._set_precision(self.decimals(), step)
        self._auto_step = False

    def singleStep(self) -> float:
        return self._boxes[0].singleStep()

    def minimum(self) -> float:
        return self._boxes[0].minimum()

    def maximum(self) -> float:
        return self._boxes[-1].maximum()

    def setRange(self, minimum: float, maximum: float) -> None:
        if not math.isfinite(minimum) or not math.isfinite(maximum) or minimum > maximum:
            raise ValueError("Expected finite minimum <= maximum")
        for box in self._boxes:
            with QtCore.QSignalBlocker(box):
                box.setRange(minimum, maximum)
        self._size_editors()
        self._sync()

    def _sync(self) -> None:
        values = tuple(box.value() for box in self._boxes)
        if len(values) == 2:
            self._boxes[0].setMaximum(values[1])
            self._boxes[1].setMinimum(values[0])
        self.slider.update()
        if self._last_values != values:
            self._last_values = values
            if len(values) == 1:
                self.valueChanged.emit(values[0])
            else:
                self.valuesChanged.emit(*values)


class FloatSlider(_NumericSlider):
    """A horizontal slider paired with a decimal editor."""

    valueChanged = pyqtSignal(float)

    def __init__(
        self, parent: QtWidgets.QWidget | None = None, *, minimum: float = 0,
        maximum: float = 1, value: float | None = None, decimals: int = 2,
        step: float | None = None, suffix: str = "",
    ) -> None:
        super().__init__(parent, count=1, minimum=minimum, maximum=maximum,
                         decimals=decimals, step=step, suffix=suffix)
        self.spin_box = self._boxes[0]
        self.spin_box.setAccessibleName("Value")
        self.setValue(minimum if value is None else value)

    def value(self) -> float:
        return self.spin_box.value()

    def setValue(self, value: float) -> None:
        if not math.isfinite(value):
            raise ValueError("Expected a finite value")
        self.spin_box.setValue(value)


class RangeSlider(_NumericSlider):
    """Two draggable endpoints. Use Space to switch the active keyboard handle."""

    valuesChanged = pyqtSignal(float, float)

    def __init__(
        self, parent: QtWidgets.QWidget | None = None, *, minimum: float = 0,
        maximum: float = 100, values: tuple[float, float] | None = None,
        decimals: int = 0, step: float | None = None, suffix: str = "",
    ) -> None:
        super().__init__(parent, count=2, minimum=minimum, maximum=maximum,
                         decimals=decimals, step=step, suffix=suffix)
        self.lower_spin, self.upper_spin = self._boxes
        self.lower_spin.setAccessibleName("Lower value")
        self.upper_spin.setAccessibleName("Upper value")
        self.setValues(*(values if values is not None else (minimum, maximum)))

    def values(self) -> tuple[float, float]:
        return self.lower_spin.value(), self.upper_spin.value()

    def setValues(self, lower: float, upper: float) -> None:
        if not math.isfinite(lower) or not math.isfinite(upper) or lower > upper:
            raise ValueError("Expected finite lower <= upper")
        with QtCore.QSignalBlocker(self.lower_spin), QtCore.QSignalBlocker(self.upper_spin):
            self.lower_spin.setMaximum(self.maximum())
            self.upper_spin.setMinimum(self.minimum())
            self.lower_spin.setValue(lower)
            self.upper_spin.setValue(upper)
        self._sync()
