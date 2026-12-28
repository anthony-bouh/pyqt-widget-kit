"""Common layout, focus and feedback for composite line edits."""

from PyQt6 import QtGui, QtWidgets
from PyQt6.QtCore import QEvent, QSize, Qt

from ..controls.buttons import IconButton
from ..controls.inputs import LineEdit
from ..design.density import _icon_size, design_metrics
from ..design.metrics import DEFAULT_ICON_BUTTON_SIZE, ICON_INSET, INLINE_MARGIN, INLINE_SPACING


class InputFrame(QtWidgets.QFrame):
    def __init__(self, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName(type(self).__name__)
        self.setProperty("focused", False)
        self.setProperty("invalid", False)
        self.setSizePolicy(QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Fixed)
        layout = QtWidgets.QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        # A real line edit owns the frame, text baseline and size hints in every
        # style. Inline actions reserve horizontal space only.
        self._line_edit = LineEdit()
        self.setFocusProxy(self._line_edit)
        layout.addWidget(self._line_edit)
        self._controls = QtWidgets.QHBoxLayout(self._line_edit)
        self._controls.setSizeConstraint(QtWidgets.QLayout.SizeConstraint.SetNoConstraint)
        self._update_control_margins()
        self._controls.setSpacing(INLINE_SPACING)
        self._secondary: dict[IconButton, str] = {}
        self._overflow: IconButton | None = None
        self._controls.addStretch()
        self._line_edit.installEventFilter(self)

        # The marker also works when the host does not load the optional QSS.
        self._error = IconButton("svg/diamond-exclamation.svg")
        self._error.setObjectName("kitInputError")
        self._error.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self._error.clicked.connect(self._show_error_tooltip)
        self._error.hide()
        self._add_action(self._error)

    def _add_action(self, button: IconButton) -> None:
        # The editor owns the size of its inset actions.
        button._inline = True
        button.setFlat(True)
        button.setAutoDefault(False)
        self._controls.addWidget(button)

    def _set_secondary_actions(self, actions: dict[IconButton, str]) -> None:
        for button in self._secondary.keys() - actions.keys():
            button.hide()
        self._secondary = actions
        if self._overflow is None:
            self._overflow = IconButton("svg/dots.svg", "More options")
            self._overflow.hide()
            self._add_action(self._overflow)
            self._overflow.clicked.connect(self._show_overflow)
            self._menu = QtWidgets.QMenu(self)
        self._update_controls()

    def _show_overflow(self) -> None:
        self._menu.clear()
        for button, label in self._secondary.items():
            action = self._menu.addAction(label)
            action.setCheckable(button.isCheckable())
            action.setChecked(button.isChecked())
            action.setEnabled(button.isEnabled())
            action.triggered.connect(button.click)
        self._menu.popup(self._overflow.mapToGlobal(self._overflow.rect().bottomLeft()))

    def _update_control_margins(self) -> None:
        metrics = design_metrics()
        margin = metrics.inline_margin if metrics else INLINE_MARGIN
        self._controls.setContentsMargins(*(margin,) * 4)

    def _update_controls(self) -> None:
        # Fit the actions to the editor without increasing its native height.
        available = self._line_edit.contentsRect().marginsRemoved(self._controls.contentsMargins())
        preferred = _icon_size(self._line_edit, inline=True) + 2 * ICON_INSET
        side = max(1, min(available.height(), DEFAULT_ICON_BUTTON_SIZE, preferred))
        size = QSize(side, side)
        if self._overflow is not None:
            # Leave space for the primary toggle, the diamond and editable text
            # before validation changes the line edit's minimum width.
            text_width = self._line_edit.fontMetrics().horizontalAdvance("0000000000")
            compact = len(self._secondary) > 1 and available.width() < (
                text_width + (2 + len(self._secondary)) * (side + INLINE_SPACING)
            )
            for button in self._secondary:
                if button.isHidden() != compact:
                    button.setHidden(compact)
            if self._overflow.isHidden() == compact:
                self._overflow.setVisible(compact)
        leading = trailing = 0
        for index in range(self._controls.count()):
            widget = self._controls.itemAt(index).widget()
            if widget is None:
                continue
            if isinstance(widget, IconButton):
                if widget.minimumSize() != size or widget.maximumSize() != size:
                    widget.setFixedSize(size)
                if not widget.isHidden():
                    trailing += side + self._controls.spacing()
            elif not widget.isHidden():
                leading += widget.width() + self._controls.spacing()
        if self.isRightToLeft():
            leading, trailing = trailing, leading
        margins = self._line_edit.textMargins()
        if (margins.left(), margins.right()) != (leading, trailing):
            self._line_edit.setTextMargins(leading, 0, trailing, 0)

    def setFont(self, font: QtGui.QFont) -> None:
        # Keep explicit field fonts on the editor across stylesheet changes.
        super().setFont(font)
        self._line_edit.setFont(font)

    def _show_error_tooltip(self) -> None:
        position = self._error.mapToGlobal(self._error.rect().bottomLeft())
        QtWidgets.QToolTip.showText(position, self._error.toolTip(), self._error)

    def _set_state(self, name: str, enabled: bool) -> None:
        if self.property(name) != enabled:
            self.setProperty(name, enabled)
            if name == "invalid":
                self._line_edit.style().unpolish(self._line_edit)
                self._line_edit.style().polish(self._line_edit)
                self._line_edit.update()

    def _show_status(self, tooltip: str, valid: bool) -> None:
        self._line_edit.setToolTip(tooltip)
        self._line_edit.setAccessibleDescription("" if valid else tooltip)
        self._error.setToolTip(tooltip)
        self._error.setAccessibleName(tooltip)
        self._error.setVisible(not valid)
        self._set_state("invalid", not valid)

    def eventFilter(self, obj, event) -> bool:
        if obj is self._line_edit:
            if event.type() in (QEvent.Type.FocusIn, QEvent.Type.FocusOut):
                self._set_state("focused", event.type() == QEvent.Type.FocusIn)
            elif event.type() == QEvent.Type.StyleChange:
                self._update_control_margins()
                self._update_controls()
            elif event.type() in (
                QEvent.Type.LayoutRequest, QEvent.Type.Resize, QEvent.Type.Show, QEvent.Type.LayoutDirectionChange,
            ):
                self._update_controls()
        return super().eventFilter(obj, event)
