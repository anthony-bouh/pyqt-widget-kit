"""Layouts that follow the active density unless the host overrides spacing."""
from __future__ import annotations

from PyQt6 import QtCore, QtWidgets

from .._options import _check_flags
from ..design.density import _metrics_changed, design_metrics


class _LayoutDefaults:
    """Apply spacing and outer margins, respecting settings made through the Qt API."""

    _custom_margins = False
    _custom_spacing = False
    _outer = False

    def __init__(self, parent: QtWidgets.QWidget | None = None, *, sections: bool = False) -> None:
        _check_flags(sections=sections)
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


class _AxisSpacing(_LayoutDefaults):
    """Track independent host overrides in grid and form layouts."""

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


class FormLayout(_AxisSpacing, QtWidgets.QFormLayout):
    """Label and field pairs with density-aware row and column spacing."""


class GridLayout(_AxisSpacing, QtWidgets.QGridLayout):
    """A grid that respects explicit horizontal and vertical spacing."""
