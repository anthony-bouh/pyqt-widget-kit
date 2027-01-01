"""Checkable pill control with stable width across selection changes."""

from __future__ import annotations

from PyQt6.QtCore import QSize
from PyQt6.QtGui import QFontMetrics
from PyQt6.QtWidgets import QPushButton, QSizePolicy, QWidget

from .inputs import _TextWidget


class PillButton(_TextWidget, QPushButton):
    """Checkable pill with stable width across selection changes."""

    def __init__(self, text: str, parent: QWidget | None = None) -> None:
        super().__init__(text, parent)
        self.setCheckable(True)
        self.setSizePolicy(QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)

    def sizeHint(self) -> QSize:
        # Qt measures QPushButton with its normal font even when :checked
        # paints a heavier label. Reserve the same width in both states.
        hint = super().sizeHint()
        font = self.font()
        font.setBold(True)
        extra = QFontMetrics(font).horizontalAdvance(self.text()) - self.fontMetrics().horizontalAdvance(self.text())
        hint.setWidth(hint.width() + max(0, extra) + 2)
        return hint
