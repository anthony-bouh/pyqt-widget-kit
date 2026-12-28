"""Checkable pill control with stable width across selection changes."""

from __future__ import annotations

from PyQt6.QtCore import QSize
from PyQt6.QtGui import QFontMetrics
from PyQt6.QtWidgets import QPushButton, QSizePolicy, QStyle, QWidget


def _refresh_style(widget: QWidget) -> None:
    """Unpolish and re-polish a widget's style, guarding against None."""
    style: QStyle | None = widget.style()
    if style is not None:
        style.unpolish(widget)
        style.polish(widget)


class PillButton(QPushButton):
    """
    A custom button representing a pill.
    Uses dynamic properties for QSS styling.
    """

    def __init__(self, text: str, parent: QWidget | None = None) -> None:
        super().__init__(text, parent)
        self.setCheckable(True)
        self.setProperty("selected", False)
        self.toggled.connect(self._sync_selection)
        self.setSizePolicy(QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)

    def set_selected(self, selected: bool) -> None:
        self.setChecked(selected)

    def sizeHint(self) -> QSize:
        # Qt measures QPushButton with its normal font even when :checked
        # paints a heavier label. Reserve the same width in both states.
        hint = super().sizeHint()
        font = self.font()
        font.setBold(True)
        extra = QFontMetrics(font).horizontalAdvance(self.text()) - self.fontMetrics().horizontalAdvance(self.text())
        hint.setWidth(hint.width() + max(0, extra) + 2)
        return hint

    def _sync_selection(self, selected: bool) -> None:
        self.setProperty("selected", selected)
        _refresh_style(self)
