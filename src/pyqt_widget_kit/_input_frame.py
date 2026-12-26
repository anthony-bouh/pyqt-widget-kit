"""Common layout, focus and feedback for composite line edits."""

from PyQt6 import QtWidgets
from PyQt6.QtCore import QEvent

from .buttons import DEFAULT_ICON_BUTTON_SIZE


class InputFrame(QtWidgets.QFrame):
    def __init__(self, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName(type(self).__name__)
        self.setProperty("focused", False)
        self.setProperty("invalid", False)
        self.setSizePolicy(QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Fixed)
        layout = QtWidgets.QHBoxLayout(self)
        layout.setContentsMargins(2, 1, 2, 1)
        layout.setSpacing(2)
        self._line_edit = QtWidgets.QLineEdit()
        self._line_edit.setMinimumHeight(DEFAULT_ICON_BUTTON_SIZE)
        self._line_edit.installEventFilter(self)
        self.setFocusProxy(self._line_edit)
        layout.addWidget(self._line_edit, 1)

        # The marker also works when the host does not load the optional QSS.
        self._error = QtWidgets.QLabel("!")
        self._error.setStyleSheet(
            "background: #b42330; color: white; font-weight: bold; border-radius: 4px; padding: 0 5px;"
        )
        self._error.hide()
        layout.addWidget(self._error)

    def _set_state(self, name: str, enabled: bool) -> None:
        if self.property(name) != enabled:
            self.setProperty(name, enabled)
            self.style().unpolish(self)
            self.style().polish(self)
            self.update()

    def _show_status(self, tooltip: str, valid: bool) -> None:
        self._line_edit.setToolTip(tooltip)
        self._line_edit.setAccessibleDescription("" if valid else tooltip)
        self._error.setToolTip(tooltip)
        self._error.setAccessibleName(tooltip)
        self._error.setVisible(not valid)
        self._set_state("invalid", not valid)

    def eventFilter(self, obj, event) -> bool:
        if obj is self._line_edit and event.type() in (QEvent.Type.FocusIn, QEvent.Type.FocusOut):
            self._set_state("focused", event.type() == QEvent.Type.FocusIn)
        return super().eventFilter(obj, event)
