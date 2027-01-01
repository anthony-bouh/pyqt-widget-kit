"""Whole-star ratings with pointer previews and native slider accessibility."""

from __future__ import annotations

from PyQt6 import QtCore, QtGui, QtWidgets
from PyQt6.QtCore import Qt

from .._resources import _source_icon, _tinted_pixmap
from ..design.metrics import ICON_INSET, INLINE_SPACING
from ..design.density import _icon_size, design_metrics


class StarRatingWidget(QtWidgets.QSlider):
    """Choose zero (unrated) through max_stars. Use value(), setValue() and valueChanged."""

    def __init__(
        self, parent: QtWidgets.QWidget | None = None, *, max_stars: int = 5, value: int = 0,
    ) -> None:
        if type(max_stars) is not int or max_stars < 1:
            raise ValueError("max_stars must be a positive integer")
        super().__init__(Qt.Orientation.Horizontal, parent)
        self._icon = _source_icon("svg/star.svg")
        self._preview: int | None = None
        self.setRange(0, max_stars)
        self.setPageStep(1)
        self.setValue(value)
        self.setTracking(False)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setSizePolicy(QtWidgets.QSizePolicy.Policy.Fixed, QtWidgets.QSizePolicy.Policy.Fixed)
        self.setAccessibleName(self.tr("Star rating"))
        self.setToolTip(self.tr("Click a star or use the arrow keys to rate. Press Home to clear."))

    def clear(self) -> None:
        """Return to the unrated state."""
        self._preview = None
        self.setValue(0)
        self.update()

    def sizeHint(self) -> QtCore.QSize:
        metrics = design_metrics()
        slot = max(_icon_size(self) + INLINE_SPACING, self.fontMetrics().height()) + 2 * ICON_INSET
        return QtCore.QSize(slot * self.maximum(), max(slot, metrics.height_for(self)) if metrics else slot)

    def minimumSizeHint(self) -> QtCore.QSize:
        return self.sizeHint()

    def sliderChange(self, change) -> None:
        super().sliderChange(change)
        if change == self.SliderChange.SliderRangeChange:
            self._preview = None
            self.updateGeometry()
        elif change == self.SliderChange.SliderValueChange:
            self._preview = None

    def _reversed(self) -> bool:
        return self.isRightToLeft() != self.invertedAppearance()

    def _star_at(self, point: QtCore.QPoint) -> int | None:
        if not self.rect().contains(point) or self.maximum() <= 0:
            return None
        x = self.width() - 1 - point.x() if self._reversed() else point.x()
        return 1 + x * self.maximum() // self.width()

    def paintEvent(self, event) -> None:
        count = self.maximum()
        if count <= 0:
            return
        slot = self.width() / count
        edge = max(1, int(min(slot, self.height())) - 2 * ICON_INSET)
        size = QtCore.QSize(edge, edge) * self.devicePixelRatioF()
        palette = self.palette()
        filled = palette.highlight().color() if self.isEnabled() else palette.buttonText().color()
        empty = palette.text().color()
        empty.setAlpha(120)
        rating = self.sliderPosition()
        if self._preview is not None and self.isEnabled():
            rating = self._preview
            filled.setAlpha(185)
        full = _tinted_pixmap(self._icon, size, filled)
        outline = _tinted_pixmap(self._icon, size, empty, outline=True)
        reverse = self._reversed()
        with QtGui.QPainter(self) as painter:
            for i in range(count):
                x = round((i + 0.5) * slot - edge / 2)
                rect = QtCore.QRect(x, (self.height() - edge) // 2, edge, edge)
                number = count - i if reverse else i + 1
                painter.drawPixmap(rect, full if number <= rating else outline)
            if self.hasFocus():
                painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
                painter.setPen(QtGui.QPen(palette.highlight().color(), 1, Qt.PenStyle.DashLine))
                painter.drawRoundedRect(QtCore.QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 4, 4)

    def mousePressEvent(self, event: QtGui.QMouseEvent) -> None:
        star = self._star_at(event.pos())
        if event.button() != Qt.MouseButton.LeftButton or star is None:
            event.ignore()
            return
        self._preview = None
        self.setSliderDown(True)
        self.setSliderPosition(star)
        self.update()

    def mouseMoveEvent(self, event: QtGui.QMouseEvent) -> None:
        star = self._star_at(event.pos())
        if self.isSliderDown():
            self.setSliderPosition(self.value() if star is None else star)
        elif star != self._preview:
            self._preview = star
            self.update()

    def mouseReleaseEvent(self, event: QtGui.QMouseEvent) -> None:
        if event.button() != Qt.MouseButton.LeftButton or not self.isSliderDown():
            event.ignore()
            return
        star = self._star_at(event.pos())
        self.setSliderPosition(self.value() if star is None else star)
        self.setSliderDown(False)
        self.update()

    def leaveEvent(self, event) -> None:
        self._preview = None
        self.update()
        super().leaveEvent(event)

    def keyPressEvent(self, event: QtGui.QKeyEvent) -> None:
        self._preview = None
        self.update()
        if event.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
            self.clear()
        else:
            super().keyPressEvent(event)
