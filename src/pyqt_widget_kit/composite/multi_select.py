"""Searchable multiple choice field with a checkable popup and removable pills."""

from __future__ import annotations

from collections.abc import Iterable

from PyQt6 import QtCore, QtGui, QtWidgets
from PyQt6.QtCore import Qt

from ..controls.buttons import Button, ClearButton, ConfirmButton
from ..controls.combo_boxes import ComboBox
from ..controls.inputs import LineEdit
from ..design.metrics import INLINE_MARGIN, INLINE_SPACING
from ..design.typography import Label
from ..layouts.boxes import HBoxLayout, VBoxLayout
from ..layouts.button_groups import equalize_widths
from .pill_selector import PillSelector


class _ChoiceButton(ComboBox):
    """Use the host's combo frame and arrow with the kit's checkable popup."""

    clicked = QtCore.pyqtSignal()

    def showPopup(self) -> None:
        self.clicked.emit()

    def click(self) -> None:
        if self.isEnabled():
            self.showPopup()

    def text(self) -> str:
        return self.currentText()

    def setText(self, text: str) -> None:
        if self.count():
            self.setItemText(0, text)
        else:
            self.addItem(text)
        self.setAccessibleName(text)


class _PillArea(QtWidgets.QScrollArea):
    """Allow a large expanded selection to scroll within the form."""

    def __init__(self, pills: PillSelector) -> None:
        super().__init__()
        self.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
        self.setWidget(pills)
        self.setAccessibleName("Selected items")
        self.setWidgetResizable(True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.viewport().setAutoFillBackground(False)
        pills.setAutoFillBackground(False)
        self.setSizePolicy(QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Fixed)

    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, width: int) -> int:
        pills = self.widget()
        height = pills.heightForWidth(width)
        if pills.isExpanded():
            height = min(height, self.screen().availableGeometry().height() // 3)
        return height

    def minimumSizeHint(self) -> QtCore.QSize:
        return self.widget().minimumSizeHint()

    def sizeHint(self) -> QtCore.QSize:
        return QtCore.QSize(self.widget().sizeHint().width(), self.heightForWidth(self.width()))

    def event(self, event) -> bool:
        handled = super().event(event)
        if event.type() == QtCore.QEvent.Type.LayoutRequest:
            self.updateGeometry()
        return handled


class MultiSelectComboBox(QtWidgets.QWidget):
    """Options have unique text. Results and signals follow insertion order."""

    selectionChanged = QtCore.pyqtSignal(list)

    def __init__(
        self, parent: QtWidgets.QWidget | None = None, *, items: Iterable[str] = (),
        placeholder: str = "Select items", max_pill_rows: int | None = 2,
    ) -> None:
        super().__init__(parent)
        self._placeholder = placeholder
        self._options: dict[str, QtWidgets.QListWidgetItem] = {}
        self._selected: list[str] = []
        self.setSizePolicy(QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Fixed)
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(INLINE_SPACING)
        self.button = _ChoiceButton()
        self.button.setObjectName("choiceButton")
        self.button.clicked.connect(self.showPopup)
        self.button.installEventFilter(self)
        self.setFocusProxy(self.button)
        layout.addWidget(self.button)
        self.pills = PillSelector()
        self.pills.setMaximumRows(max_pill_rows)
        self.pills.setContentsMargins(0, INLINE_MARGIN, 0, 0)
        self.pills.setToolTip("Click a selected item to remove it")
        self.pills.selectionChanged.connect(self.setSelectedItems)
        self._pill_area = _PillArea(self.pills)
        self._pill_area.hide()
        layout.addWidget(self._pill_area)

        self.popup = QtWidgets.QFrame(self, Qt.WindowType.Popup)
        self.popup.setObjectName("choicePopup")
        self.popup.setAttribute(Qt.WidgetAttribute.WA_NoMouseReplay)
        panel = VBoxLayout(self.popup)
        self.search = LineEdit()
        self.search.setPlaceholderText("Search options")
        self.search.setAccessibleName("Search options")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self._filter)
        self.search.installEventFilter(self)
        panel.addWidget(self.search)
        self.list_widget = QtWidgets.QListWidget()
        self.list_widget.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.NoSelection)
        self.list_widget.setUniformItemSizes(True)
        self.list_widget.setAccessibleName("Options")
        self.list_widget.itemClicked.connect(self._toggle)
        self.list_widget.installEventFilter(self)
        panel.addWidget(self.list_widget, 1)
        self._empty = Label("No matching options", variant="caption")
        self._empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        panel.addWidget(self._empty, 1)
        actions = HBoxLayout()
        self._all = Button("Select all")
        self._clear = ClearButton(text="Clear")
        done = ConfirmButton(text="Done", variant="primary")
        # Bound slots let Qt dispose of the pill area with its owner, even
        # when a layout request is still queued after clearing the selection.
        self._all.clicked.connect(self._select_matches)
        self._clear.clicked.connect(self._clear_matches)
        done.clicked.connect(self.hidePopup)
        equalize_widths(self._all, self._clear, done)
        actions.addStretch()
        for button in (self._all, self._clear, done):
            actions.addWidget(button)
        panel.addLayout(actions)
        self.addItems(items)
        self._update_button()

    def setFont(self, font: QtGui.QFont) -> None:
        super().setFont(font)
        self.button.setFont(font)

    def addItem(self, text: str) -> None:
        self.addItems([text])

    def addItems(self, items: Iterable[str]) -> None:
        for text in items:
            text = str(text)
            if text in self._options:
                continue
            item = QtWidgets.QListWidgetItem(text, self.list_widget)
            # One toggle anywhere on a row, including on the check indicator.
            item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Unchecked)
            self._options[text] = item
        self._filter(self.search.text())

    def count(self) -> int:
        return len(self._options)

    def items(self) -> list[str]:
        return list(self._options)

    def clear(self) -> None:
        self._options.clear()
        self.list_widget.clear()
        self.clearSelection()
        self._filter(self.search.text())

    def selectedItems(self) -> list[str]:
        return self._selected.copy()

    def setSelectedItems(self, items: Iterable[str]) -> None:
        wanted = set(items)
        selected = [name for name in self._options if name in wanted]
        if selected == self._selected:
            return
        for name in set(self._selected).symmetric_difference(selected):
            if name in self._options:
                state = Qt.CheckState.Checked if name in wanted else Qt.CheckState.Unchecked
                self._options[name].setCheckState(state)
        self._selected = selected
        self.pills._replace_pills(selected, checked=True)
        self._pill_area.setVisible(bool(selected))
        self._update_button()
        self.updateGeometry()
        self.selectionChanged.emit(self.selectedItems())

    def selectAll(self) -> None:
        self.setSelectedItems(self._options)

    def clearSelection(self) -> None:
        self.setSelectedItems([])

    def _update_button(self) -> None:
        count = len(self._selected)
        self.button.setText(f"{count} selected" if count else self._placeholder)
        self.button.setAccessibleDescription(", ".join(self._selected))

    def _toggle(self, item: QtWidgets.QListWidgetItem) -> None:
        self.setSelectedItems(set(self._selected) ^ {item.text()})

    def _matches(self) -> set[str]:
        return {name for name, item in self._options.items() if not item.isHidden()}

    def _select_matches(self) -> None:
        self.setSelectedItems(set(self._selected) | self._matches())

    def _clear_matches(self) -> None:
        self.setSelectedItems(set(self._selected) - self._matches())

    def _filter(self, text: str) -> None:
        query = text.strip().casefold()
        first = None
        for name, item in self._options.items():
            match = query in name.casefold()
            item.setHidden(not match)
            if match and first is None:
                first = item
        self.list_widget.setCurrentItem(first)
        self._empty.setVisible(first is None)
        self.list_widget.setVisible(first is not None)
        self._all.setText("Select matches" if query else "Select all")
        self._clear.setText("Clear matches" if query else "Clear")
        self._all.setEnabled(first is not None)
        self._clear.setEnabled(first is not None)

    def showPopup(self) -> None:
        if self.search.text():
            self.search.clear()
        else:
            self._filter("")
        screen = self.button.screen().availableGeometry()
        width = min(screen.width(), max(340, self.button.width(), self.popup.minimumSizeHint().width()))
        height = min(screen.height(), max(250, self.fontMetrics().height() * 14))
        anchor = self.button.mapToGlobal(QtCore.QPoint(0, self.button.height() + INLINE_MARGIN))
        x = max(screen.left(), min(anchor.x(), screen.right() - width + 1))
        y = anchor.y()
        if y + height > screen.bottom() + 1:
            y = max(screen.top(), y - height - self.button.height() - 2 * INLINE_MARGIN)
        self.popup.setGeometry(x, y, width, height)
        self.popup.show()
        self.search.setFocus()

    def hidePopup(self) -> None:
        self.popup.hide()
        self.button.setFocus()

    def eventFilter(self, source, event) -> bool:
        if event.type() == QtCore.QEvent.Type.KeyPress:
            key = event.key()
            if source is self.button and key in (Qt.Key.Key_Down, Qt.Key.Key_Space, Qt.Key.Key_F4):
                self.showPopup()
                return True
            if key == Qt.Key.Key_Escape and self.popup.isVisible():
                self.hidePopup()
                return True
            if source is self.search and key == Qt.Key.Key_Down:
                self.list_widget.setFocus()
                return True
            if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter) or (
                key == Qt.Key.Key_Space and source is self.list_widget
            ):
                if source is self.button:
                    self.showPopup()
                elif (item := self.list_widget.currentItem()) is not None:
                    self._toggle(item)
                return True
        return super().eventFilter(source, event)
