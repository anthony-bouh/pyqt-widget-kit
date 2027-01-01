"""Immutable dimensions in logical pixels for controls, layouts and composite widgets."""
from __future__ import annotations

from dataclasses import dataclass

from PyQt6 import QtCore, QtWidgets

# Shared dimensions in logical pixels. Native icons can be smaller than the cap.
ICON_INSET = 3  # One pixel for the outline and two clear pixels each side.
DEFAULT_ICON_BUTTON_SIZE = 22
NATIVE_SWITCH_HEIGHT = 16
INLINE_MARGIN = 3
INLINE_SPACING = 2
ROW_PADDING = 3
ROW_HANDLE_SIZE = 18
ROW_HANDLE_ICON = 10
TOOLBAR_MARGIN = 4
TOOLBAR_GAP = 3
PILL_MARGIN = 6


@dataclass(frozen=True, kw_only=True)
class DesignMetrics:
    """Shared logical pixels for a density. Qt scales them for the display."""

    control_height: int = 22
    button_min_width: int = 104
    icon_size: int = 16
    inline_icon_size: int = 12
    switch_height: int | None = NATIVE_SWITCH_HEIGHT
    border_width: int = 1
    border_radius: int = 4
    spacing: int = 4
    margin: int = 8
    section_spacing: int = 8
    padding: int = 5
    inner_spacing: int = 4

    @property
    def inline_margin(self) -> int:
        """Leave space for an inline icon without increasing the input height."""
        return max(1, min(INLINE_MARGIN, (self.control_height - self.inline_icon_size) // 2 - ICON_INSET))

    @property
    def small_icon_size(self) -> int:
        """Base size for indicators, slider handles and stars outside line edits."""
        return self.icon_size - 2

    def height_for(self, widget: QtWidgets.QWidget) -> int:
        """Match the content and padding of one themed row at the widget's font."""
        # QPushButton measures a label. With fractional font metrics this can
        # differ by a pixel from the separately rounded ascent and descent.
        label = widget.fontMetrics().size(QtCore.Qt.TextFlag.TextShowMnemonic, "X")
        return self.control_height + max(0, label.height() - 16)

    @property
    def vertical(self) -> int:
        """Leave 18 pixels for the content. Larger fonts expand the control."""
        return (self.control_height - 18) // 2 - self.border_width
