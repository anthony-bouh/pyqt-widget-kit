"""Font-aware text roles and ordinary Qt layouts with optional density defaults."""

from __future__ import annotations

from typing import Literal

from PyQt6 import QtCore, QtGui, QtWidgets

from .theme import _metrics_changed, design_metrics

LabelVariant = Literal["default", "title", "section", "caption", "error"]


class Label(QtWidgets.QLabel):
    """Use a title or section heading, supporting caption, error, or regular text."""

    _heading = False

    def __init__(
        self, text: str = "", parent: QtWidgets.QWidget | None = None, *, variant: LabelVariant = "default",
    ) -> None:
        if variant not in ("default", "title", "section", "caption", "error"):
            raise ValueError(f"Unknown label variant {variant!r}")
        super().__init__(text, parent)
        self.setProperty("variant", variant)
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


class _LayoutDefaults:
    """Apply spacing and outer margins, respecting settings made through the Qt API."""

    _custom_margins = False
    _custom_spacing = False
    _outer = False

    def __init__(self, parent: QtWidgets.QWidget | None = None, *, sections: bool = False) -> None:
        self._sections = sections
        super().__init__(parent)
        self._update_defaults()
        _metrics_changed().connect(self._update_defaults)

    def setContentsMargins(self, *args: int | QtCore.QMargins) -> None:
        super().setContentsMargins(*args)
        self._custom_margins = True

    def unsetContentsMargins(self) -> None:
        self._custom_margins = False
        self._update_defaults()

    def setSpacing(self, spacing: int) -> None:
        self._custom_spacing = True
        super().setSpacing(spacing)

    def invalidate(self) -> None:
        # QWidget.setLayout() also supports a layout created without a parent.
        if not self._outer and isinstance(self.parent(), QtWidgets.QWidget):
            self._update_defaults()
        super().invalidate()

    @QtCore.pyqtSlot()
    def _update_defaults(self) -> None:
        metrics = design_metrics()
        self._outer = isinstance(self.parent(), QtWidgets.QWidget)
        if not self._custom_margins:
            if self._outer and metrics is not None:
                margin = metrics.margin
                super().setContentsMargins(margin, margin, margin, margin)
            else:
                super().unsetContentsMargins()
        if not self._custom_spacing:
            spacing = -1
            if metrics is not None:
                spacing = metrics.section_spacing if self._sections else metrics.spacing
            self._apply_spacing(spacing)

    def _apply_spacing(self, spacing: int) -> None:
        super().setSpacing(spacing)


class VBoxLayout(_LayoutDefaults, QtWidgets.QVBoxLayout):
    """Vertical layout. Use sections=True for the gap between groups of controls."""


class HBoxLayout(_LayoutDefaults, QtWidgets.QHBoxLayout):
    """Horizontal layout. Use sections=True for the gap between groups of controls."""


class FormLayout(_LayoutDefaults, QtWidgets.QFormLayout):
    """Label and field pairs. Set either Qt spacing independently to override it."""

    _custom_horizontal = False
    _custom_vertical = False

    def setHorizontalSpacing(self, spacing: int) -> None:
        self._custom_horizontal = True
        super().setHorizontalSpacing(spacing)

    def setVerticalSpacing(self, spacing: int) -> None:
        self._custom_vertical = True
        super().setVerticalSpacing(spacing)

    def _apply_spacing(self, spacing: int) -> None:
        if not self._custom_horizontal:
            super().setHorizontalSpacing(spacing)
        if not self._custom_vertical:
            super().setVerticalSpacing(spacing)
