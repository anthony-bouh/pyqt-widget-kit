"""Width matching for related Qt and kit actions."""

from __future__ import annotations

from weakref import WeakKeyDictionary

from PyQt6 import QtCore, QtWidgets, sip
from PyQt6.QtCore import QEvent

from ..design.density import design_metrics


def _hint(button: QtWidgets.QAbstractButton) -> int:
    return button.sizeHint().width() if button.text() else 0


class _WidthGroup(QtCore.QObject):
    """The buttons own the group. Losing any one button leaves the others linked."""

    def __init__(self, floor: int | None) -> None:
        super().__init__()
        self.floor = floor
        self.hints: WeakKeyDictionary[QtWidgets.QAbstractButton, int] = WeakKeyDictionary()
        self.pending = QtCore.QTimer(self)
        self.pending.setSingleShot(True)
        self.pending.timeout.connect(self.refresh)

    def add(self, button: QtWidgets.QAbstractButton) -> None:
        previous = getattr(button, "_kit_width_group", None)
        if previous is self:
            return
        if previous is not None:
            button.removeEventFilter(previous)
            button.destroyed.disconnect(previous.schedule)
            del previous.hints[button]
            previous.schedule()
        button._kit_width_group = self
        self.hints[button] = 0
        button.installEventFilter(self)
        button.destroyed.connect(self.schedule)

    def schedule(self) -> None:
        if not self.pending.isActive():
            self.pending.start(0)

    def eventFilter(self, button: QtWidgets.QAbstractButton, event: QEvent) -> bool:
        kind = event.type()
        if kind in (QEvent.Type.Show, QEvent.Type.StyleChange, QEvent.Type.FontChange, QEvent.Type.LanguageChange):
            self.schedule()
        # QPushButton has no textChanged or iconChanged. Changing the label on a
        # fixed-size button may cause only a repaint. Defer resizing until after it.
        elif kind == QEvent.Type.Paint and self.hints.get(button) != _hint(button):
            self.schedule()
        return False

    def refresh(self) -> None:
        floor = self.floor
        if floor is None:
            metrics = design_metrics()
            floor = metrics.button_min_width if metrics else 0
        members = [button for button in self.hints if not sip.isdeleted(button)]
        width = floor
        for button in members:
            self.hints[button] = hint = _hint(button)
            width = max(width, hint)
        for button in members:
            if self.hints[button] and (button.minimumWidth() != width or button.maximumWidth() != width):
                button.setFixedWidth(width)


def equalize_widths(*buttons: QtWidgets.QAbstractButton, minimum_width: int | None = None) -> None:
    """Keep labeled actions as wide as the longest natural size hint.

    The default floor follows the active design profile. Set minimum_width=0
    for the content width alone. Icon-only controls retain their own sizing.
    Calling this again moves the supplied buttons into a new group.
    """
    if minimum_width is not None and minimum_width < 0:
        raise ValueError("minimum_width must be non-negative")
    if not all(isinstance(button, QtWidgets.QAbstractButton) for button in buttons):
        raise TypeError("equalize_widths requires Qt buttons")
    group = _WidthGroup(minimum_width)
    for button in buttons:
        group.add(button)
    group.refresh()
