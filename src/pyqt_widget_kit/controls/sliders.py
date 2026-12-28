"""Single horizontal slider for integer values."""

from PyQt6 import QtWidgets
from PyQt6.QtCore import Qt


class HorizontalSlider(QtWidgets.QSlider):
    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        if "orientation" not in kwargs and (not args or not isinstance(args[0], Qt.Orientation)):
            self.setOrientation(Qt.Orientation.Horizontal)
        self.setTracking(True)
