"""Font-aware text roles for headings, body copy, hints and validation errors."""
from __future__ import annotations

from PyQt6 import QtCore, QtWidgets

from .variants import LabelVariant, set_label_variant


class Label(QtWidgets.QLabel):
    """Use a title or section heading, supporting caption, error, or regular text."""

    _heading = False

    def __init__(
        self, text: str | QtWidgets.QWidget = "", parent: QtWidgets.QWidget | None = None,
        *, variant: LabelVariant = "default",
    ) -> None:
        if isinstance(text, QtWidgets.QWidget):
            if parent is not None:
                raise TypeError("Label received two parents")
            text, parent = "", text
        super().__init__(text, parent)
        set_label_variant(self, variant)
        self._heading = variant in ("title", "section")
        if self._heading:
            if parent is not None:
                parent.installEventFilter(self)
            self._size_heading()

    def _size_heading(self) -> None:
        parent = self.parentWidget()
        font = parent.font() if parent is not None else QtWidgets.QApplication.font(self)
        font.setBold(True)
        if self.property("variant") == "title":
            if font.pointSizeF() > 0:
                font.setPointSizeF(font.pointSizeF() * 1.4)
            else:
                font.setPixelSize(round(font.pixelSize() * 1.4))
        self.setFont(font)

    def event(self, event: QtCore.QEvent) -> bool:
        kind = event.type()
        if self._heading and kind in (
            QtCore.QEvent.Type.ParentAboutToChange, QtCore.QEvent.Type.ParentChange, QtCore.QEvent.Type.ApplicationFontChange,
        ):
            parent = self.parentWidget()
            if kind == QtCore.QEvent.Type.ParentAboutToChange:
                if parent is not None:
                    parent.removeEventFilter(self)
            else:
                if kind == QtCore.QEvent.Type.ParentChange and parent is not None:
                    parent.installEventFilter(self)
                self._size_heading()
        return super().event(event)

    def eventFilter(self, source: QtCore.QObject, event: QtCore.QEvent) -> bool:
        # Qt can skip FontChange on a child with an explicitly sized font.
        if event.type() == QtCore.QEvent.Type.FontChange and source is self.parentWidget():
            self._size_heading()
        return super().eventFilter(source, event)
