"""Single horizontal slider for integer values."""

from __future__ import annotations

from PyQt6 import QtWidgets
from PyQt6.QtCore import Qt


class HorizontalSlider(QtWidgets.QSlider):
    """Horizontal slider for integer values with continuous tracking."""

    def __init__(self, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(Qt.Orientation.Horizontal, parent)
        self.setTracking(True)
