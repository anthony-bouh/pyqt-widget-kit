from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from copy import deepcopy
from typing import Literal

from PyQt6 import QtGui, QtWidgets
from PyQt6.QtCore import (
    QEvent, QModelIndex, QPersistentModelIndex, QPoint, QRectF, QSignalBlocker, QSize, Qt, QTimer, pyqtSignal,
)

from .._options import _check_flags
from ..controls.buttons import AddButton, DeleteButton, DuplicateButton, IconButton, RemoveButton
from ..controls.inputs import LineEdit
from ..design.density import design_metrics
from ..design.metrics import DEFAULT_ICON_BUTTON_SIZE, INLINE_SPACING, ROW_HANDLE_ICON, ROW_HANDLE_SIZE, ROW_PADDING
from ..design.typography import Label
from ..layouts.boxes import HBoxLayout

RowAction = Literal["edit", "remove", "delete", "duplicate"]
_DEFAULT_ACTIONS = ("remove", "duplicate")
_ACTION_BUTTONS = {
    "edit": ("editButton", lambda: IconButton("svg/edit.svg", tooltip="Edit row")),
    "remove": ("binButton", lambda: RemoveButton(tooltip="Remove row")),
    "delete": ("deleteButton", lambda: DeleteButton(tooltip="Delete row")),
    "duplicate": ("dupButton", lambda: DuplicateButton(tooltip="Duplicate row")),
}


class _ListRow(QtWidgets.QWidget):
    """Keep row actions accessible by keyboard as well as on hover."""

    focusLeft = pyqtSignal()

    def __init__(self, editors: Sequence[QtWidgets.QWidget], actions: Sequence[RowAction] = _DEFAULT_ACTIONS) -> None:
        super().__init__()
        self.editors = list(editors)
        self.index = QPersistentModelIndex()
        self.setObjectName("itemWidget")
        # Leave the list background visible, including in an offscreen grab.
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        layout = QtWidgets.QHBoxLayout(self)
        layout.setContentsMargins(INLINE_SPACING, ROW_PADDING, INLINE_SPACING, ROW_PADDING)

        handle = IconButton(
            "svg/grip-lines-horizontal.svg", tooltip="Reorder row", button_size=ROW_HANDLE_SIZE, icon_size=ROW_HANDLE_ICON,
        )
        self.handle = handle
        handle.setObjectName("reorderButton")
        handle.setFlat(True)
        handle.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        handle.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        layout.addWidget(handle)

        fields = QtWidgets.QWidget()
        fields.setObjectName("widgets_container")
        self._field_layout = QtWidgets.QHBoxLayout(fields)
        self._field_layout.setContentsMargins(0, 0, 0, 0)
        self._update_spacing()
        for editor in self.editors:
            self._field_layout.addWidget(editor)
        layout.addWidget(fields, 1)

        self._actions: dict[str, IconButton] = {}
        for action in actions:
            name, create = _ACTION_BUTTONS[action]
            button = create()
            self._actions[action] = button
            button.setObjectName(name)
            button.setProperty("rowAction", action)
            button.setFlat(True)
            effect = QtWidgets.QGraphicsOpacityEffect(button)
            effect.setOpacity(0)
            button.setGraphicsEffect(effect)
            layout.addWidget(button)
        self.remove_button = self._actions.get("remove")
        self.duplicate_button = self._actions.get("duplicate")
        for widget in self.findChildren(QtWidgets.QWidget):
            widget.installEventFilter(self)

    def _update_spacing(self) -> None:
        metrics = design_metrics()
        gap = metrics.inner_spacing if metrics else ROW_PADDING
        self.layout().setSpacing(gap)
        self._field_layout.setSpacing(gap)

    def changeEvent(self, event) -> None:
        super().changeEvent(event)
        if event.type() == QEvent.Type.StyleChange and hasattr(self, "_field_layout"):
            self._update_spacing()

    def _show_actions(self, visible: bool) -> None:
        for button in self._actions.values():
            button.graphicsEffect().setOpacity(1 if visible else 0)

    def sizeHint(self):
        # A list stretches each row to the viewport. Only require horizontal
        # scrolling when the editors cannot shrink any further.
        hint = super().sizeHint()
        hint.setWidth(self.minimumSizeHint().width())
        return hint

    def enterEvent(self, event) -> None:
        super().enterEvent(event)
        self._show_actions(True)

    def leaveEvent(self, event) -> None:
        super().leaveEvent(event)
        self._show_actions(self.focusWidget() is not None and self.focusWidget().hasFocus())

    def eventFilter(self, source, event) -> bool:
        if event.type() == QEvent.Type.FocusIn:
            self._show_actions(True)
        elif event.type() == QEvent.Type.FocusOut:
            self._show_actions(self.underMouse())
            self.focusLeft.emit()
        return super().eventFilter(source, event)


class _RowItem(QtWidgets.QListWidgetItem):
    """Keep values with the item as Qt moves it between model indices."""

    def __init__(self, values: list) -> None:
        super().__init__()
        self.values = values
        self.pinned = False


class _RowDelegate(QtWidgets.QStyledItemDelegate):
    def sizeHint(self, option, index):
        view = self.parent()
        if view._prototype is not None and view.indexWidget(index) is None:
            return view._prototype.sizeHint()
        return super().sizeHint(option, index)

    def paint(self, painter, option, index) -> None:
        view = self.parent()
        row = view.indexWidget(index)
        state = QtWidgets.QStyle.StateFlag
        outline = state.State_Selected | state.State_HasFocus
        # A selection fill would only show in the gaps between opaque editors.
        plain = QtWidgets.QStyleOptionViewItem(option)
        plain.state &= ~(outline | state.State_MouseOver)
        super().paint(painter, plain, index)
        preview = not isinstance(painter.device(), QtWidgets.QWidget)
        if preview:
            painter.fillRect(option.rect, option.palette.base())
        if row is None:
            view._paint_inactive(painter, option, index)
        elif preview:
            painter.drawPixmap(option.rect.topLeft(), row.grab())
        if option.state & outline:
            painter.save()
            painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
            painter.setPen(option.palette.highlight().color())
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(QRectF(option.rect).adjusted(1.5, 1.5, -1.5, -1.5), 5, 5)
            painter.restore()


class _RowListWidget(QtWidgets.QListWidget):
    _read_only = False
    _row_actions = _DEFAULT_ACTIONS
    _show_empty_add = True

    def __init__(self, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self._prototype: _ListRow | None = None
        self.setBackgroundRole(QtGui.QPalette.ColorRole.Base)
        self.setAutoFillBackground(True)
        self.setItemDelegate(_RowDelegate(self))
        self.setDragDropMode(self.DragDropMode.InternalMove)
        self.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.setSelectionMode(self.SelectionMode.SingleSelection)
        self.setResizeMode(self.ResizeMode.Adjust)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setMouseTracking(True)

        self._empty = QtWidgets.QWidget(self.viewport())
        layout = HBoxLayout(self._empty)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addStretch()
        layout.addWidget(Label("No items yet", variant="caption"))
        if self._show_empty_add:
            self._empty_add = AddButton(text="Add row")
            self._empty_add.clicked.connect(self._add_first)
            layout.addWidget(self._empty_add)
        layout.addStretch()
        self.model().rowsInserted.connect(self._update_empty)
        self.model().rowsRemoved.connect(self._update_empty)
        self.model().modelReset.connect(self._update_empty)

        # A missing destination represents removal. Keep the actual item so
        # earlier moves still refer to it after undoing a later removal.
        self._undo: list[tuple[_RowItem, int, int | None]] = []
        self._redo: list[tuple[_RowItem, int, int | None]] = []
        self._replaying = False
        self.model().rowsMoved.connect(self._record_move)
        self._move_shortcuts = []
        for key, slot in (("Alt+Up", self._move_up), ("Alt+Down", self._move_down)):
            shortcut = QtGui.QShortcut(QtGui.QKeySequence(key), self)
            shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            shortcut.activated.connect(slot)
            self._move_shortcuts.append(shortcut)

    def _set_prototype(self, row: _ListRow) -> None:
        self._prototype = row
        row.setParent(self)
        row.hide()
        row.ensurePolished()
        row.installEventFilter(self)

    def _update_empty(self) -> None:
        self._empty.setVisible(self.count() == 0)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._empty.setGeometry(self.viewport().rect())

    def _add_first(self) -> None:
        self.addRow()
        self.setCurrentRow(0)
        self._focus_editor(self.currentItem())

    def _attach(self, item: _RowItem, widget: _ListRow) -> _ListRow:
        for button in widget._actions.values():
            button.clicked.connect(self._button_clicked)
        widget.index = QPersistentModelIndex(self.indexFromItem(item))
        self.setItemWidget(item, widget)
        item.setSizeHint(widget.sizeHint())
        if self._prototype is not None and self.isVisible():
            # Hit testing can follow activation in the same mouse event.
            widget.setGeometry(self.visualItemRect(item))
        return widget

    def _button_clicked(self) -> None:
        button = self.sender()
        index = button.parentWidget().index
        if index.isValid():
            self._run_action(self.item(index.row()), button.property("rowAction"))

    def _run_action(self, item: _RowItem, action: str) -> None:
        if self._read_only:
            return
        if action == "edit":
            self.setCurrentItem(item)
            self._focus_editor(item)
        elif action == "duplicate":
            self.duplicate(item)
        elif action in ("remove", "delete"):
            self.remove(item)

    def _insert_row(self, item: _RowItem, row: int | None, widget: _ListRow | None = None) -> None:
        if not self._replaying:
            self._redo.clear()
        if row is None or not 0 <= row <= self.count():
            row = self.count()
        self.insertItem(row, item)
        if widget is not None:
            self._attach(item, widget)

    def _editor(self, item: _RowItem) -> _ListRow:
        return super().itemWidget(item) or self._attach(item, self._make_row(item.values))

    def itemWidget(self, item):
        """Explicit access keeps a live editor attached to the requested row."""
        if isinstance(item, _RowItem) and self.row(item) >= 0:
            item.pinned = True
            return self._editor(item)
        return super().itemWidget(item)

    def _focus_editor(self, item: _RowItem) -> None:
        row = self._editor(item)
        if row.editors:
            row.editors[0].setFocus()

    def _paint_inactive(self, painter, option, index) -> None:
        pass

    def eventFilter(self, source, event) -> bool:
        # Fonts and styles may change after insertion.
        if isinstance(source, _ListRow) and event.type() == QEvent.Type.LayoutRequest:
            if source is self._prototype:
                self.scheduleDelayedItemsLayout()
            elif source.index.isValid():
                item = self.item(source.index.row())
                if item is not None and item.sizeHint() != source.sizeHint():
                    item.setSizeHint(source.sizeHint())
        return super().eventFilter(source, event)

    def minimumSizeHint(self) -> QSize:
        # Reserve a complete action row even for an empty, shrinkable list.
        metrics = design_metrics()
        height = metrics.height_for(self) if metrics else DEFAULT_ICON_BUTTON_SIZE
        return QSize(200, height + 2 * (ROW_PADDING + self.frameWidth()))

    def updateHeight(self) -> None:
        """Fit the current row heights, including the list frame."""
        height = sum(self.sizeHintForRow(i) for i in range(self.count()))
        if not self.count():
            height = self._empty.sizeHint().height()
        super().setFixedHeight(max(self.minimumSizeHint().height(), height + 2 * self.frameWidth()))

    def clear(self) -> None:
        self._undo.clear()
        self._redo.clear()
        super().clear()

    def _record_move(self, parent, start, end, target, destination) -> None:
        if not self._replaying and start == end:
            position = destination - int(destination > start)
            self._undo.append((self.item(position), start, position))
            self._redo.clear()

    def _move_up(self) -> None:
        self._move_current(-1)

    def _move_down(self) -> None:
        self._move_current(1)

    def _move_current(self, offset: int) -> None:
        focus = QtWidgets.QApplication.focusWidget()
        owner = focus
        while owner and owner is not self and not isinstance(owner, _ListRow):
            owner = owner.parentWidget()
        source = owner.index.row() if isinstance(owner, _ListRow) else self.currentRow()
        if source >= 0 and 0 <= source + offset < self.count():
            self.setCurrentRow(source)
            self._move(source, source + offset)
            if focus is not None:
                focus.setFocus()

    def _move(self, source: int, target: int) -> None:
        destination = target + int(target > source)
        self.model().moveRow(QModelIndex(), source, QModelIndex(), destination)
        self.scrollToItem(self.item(target))

    def remove(self, item: _RowItem) -> None:
        if item is None or (row := self.row(item)) < 0:
            return
        if not self._replaying:
            self._undo.append((item, row, None))
            self._redo.clear()
        item.values = self._values(item)
        self.takeItem(row)

    def _replay(self, *, undo: bool) -> None:
        history, opposite = (self._undo, self._redo) if undo else (self._redo, self._undo)
        if not history:
            return
        item, before, after = history[-1]
        self._replaying = True
        try:
            if after is not None:
                self._move(self.row(item), before if undo else after)
            elif undo:
                widget = self._make_row(item.values) if self._prototype is None or item.pinned else None
                self._insert_row(item, before, widget)
                self.setCurrentItem(item)
            else:
                self.remove(item)
            opposite.append(history.pop())
        finally:
            self._replaying = False

    def undo(self) -> None:
        self._replay(undo=True)

    def redo(self) -> None:
        self._replay(undo=False)

    def keyPressEvent(self, event) -> None:
        # Child editors get first refusal on their native editing shortcuts.
        if self._read_only:
            super().keyPressEvent(event)
        elif event.matches(QtGui.QKeySequence.StandardKey.Undo):
            self.undo()
        elif event.matches(QtGui.QKeySequence.StandardKey.Redo):
            self.redo()
        elif self.currentItem() and event.key() in (Qt.Key.Key_F2, Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self._focus_editor(self.currentItem())
        elif (self.currentItem() and event.key() == Qt.Key.Key_Delete
              and ("remove" in self._row_actions or "delete" in self._row_actions)):
            self.remove(self.currentItem())
        else:
            super().keyPressEvent(event)


class LineEditListWidget(_RowListWidget):
    """Single-line settings with optional row actions and application-owned insertion.

    With an edit action, double-click or press F2 to start editing. Without
    it, a single click edits the text. Read-only mode locks user changes
    while still allowing the host to load values.
    """

    valuesChanged = pyqtSignal(list)
    _show_empty_add = False

    def __init__(
        self, parent: QtWidgets.QWidget | None = None, *, items: Iterable[str] = (),
        reorderable: bool = False, read_only: bool = False,
        actions: Sequence[RowAction] = ("edit", "duplicate", "delete"), fit_to_contents: bool = True,
    ) -> None:
        _check_flags(reorderable=reorderable, read_only=read_only, fit_to_contents=fit_to_contents)
        super().__init__(parent)
        self._row_actions = tuple(actions)
        if any(action not in _ACTION_BUTTONS for action in self._row_actions):
            raise ValueError(f"Unknown row action. Choose from {tuple(_ACTION_BUTTONS)}")
        if len(set(self._row_actions)) != len(self._row_actions):
            raise ValueError("Row actions must be unique")
        self._read_only = read_only
        self._reorderable = reorderable
        self._height_limits: tuple[int, int, Qt.ScrollBarPolicy] | None = None
        self._height_timer = QTimer(self)
        self._height_timer.setSingleShot(True)
        self._height_timer.timeout.connect(self.updateHeight)
        self._active = QPersistentModelIndex()
        self._new_item = QPersistentModelIndex()
        self._pressed_action: tuple[QPersistentModelIndex, IconButton] | None = None
        self._set_prototype(self._make_row([""]))
        self._update_interaction()
        model = self.model()
        for signal in (model.rowsInserted, model.rowsRemoved, model.modelReset, model.rowsMoved):
            signal.connect(self._notify_values)
        for signal in (model.rowsInserted, model.rowsRemoved, model.modelReset, model.dataChanged):
            signal.connect(self._schedule_height)
        self.from_list(items)
        self.setFitToContents(fit_to_contents)

    def isReadOnly(self) -> bool:
        return self._read_only

    def setReadOnly(self, read_only: bool) -> None:
        if self._read_only != read_only:
            if read_only and self._active.isValid():
                self.setFocus()
                self._release_editor()
            self._read_only = read_only
            self._update_interaction()

    def isReorderable(self) -> bool:
        return self._reorderable

    def setReorderable(self, reorderable: bool) -> None:
        if self._reorderable != reorderable:
            self._reorderable = reorderable
            self._update_interaction()

    def _configure_row(self, row: _ListRow) -> None:
        row.handle.setVisible(self._reorderable and not self._read_only)
        row.editors[0].setReadOnly(self._read_only)
        for button in row._actions.values():
            button.setVisible(not self._read_only)

    def _update_interaction(self) -> None:
        can_move = self._reorderable and not self._read_only
        self.setDragDropMode(self.DragDropMode.InternalMove if can_move else self.DragDropMode.NoDragDrop)
        for shortcut in self._move_shortcuts:
            shortcut.setEnabled(can_move)
        if self._show_empty_add:
            self._empty_add.setVisible(not self._read_only)
        for row in self.findChildren(_ListRow):
            self._configure_row(row)
        self.scheduleDelayedItemsLayout()
        self.viewport().update()
        self._schedule_height()

    def fitsToContents(self) -> bool:
        return self._height_limits is not None

    def setFitToContents(self, enabled: bool) -> None:
        """Track the rows' total height, or restore the previous height limits."""
        if enabled and not self.fitsToContents():
            self._height_limits = self.minimumHeight(), self.maximumHeight(), self.verticalScrollBarPolicy()
            # Keep right-aligned actions still while a batch of insertions
            # waits for the next layout pass.
            self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            self.updateHeight()
        elif not enabled and self._height_limits is not None:
            self._height_timer.stop()
            minimum, maximum, policy = self._height_limits
            self._height_limits = None
            self.setVerticalScrollBarPolicy(policy)
            self.setMinimumHeight(minimum)
            self.setMaximumHeight(maximum)

    def setFixedHeight(self, height: int) -> None:
        """Switch from fitting content to a fixed viewport with automatic scrolling."""
        self.setFitToContents(False)
        super().setFixedHeight(height)

    def _schedule_height(self) -> None:
        if self.fitsToContents():
            self._height_timer.start(0)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        # Hidden pages can miss layout requests during density changes.
        self._schedule_height()

    def _notify_values(self) -> None:
        if not self.signalsBlocked() and self.receivers(self.valuesChanged):
            self.valuesChanged.emit(self.to_list())

    def _make_row(self, values: Sequence) -> _ListRow:
        edit = LineEdit(values[0])
        edit.setObjectName("lineEdit")
        edit.setFrame(False)
        row = _ListRow([edit], self._row_actions)
        self._configure_row(row)
        edit.installEventFilter(self)
        edit.textChanged.connect(self._notify_values)
        return row

    def addRow(self, text: str = "", *, row: int | None = None) -> None:
        """Insert at row, appending by default. This does not take focus."""
        if not isinstance(text, str):
            raise TypeError("Expected a string")
        item = _RowItem([text])
        item.setData(Qt.ItemDataRole.AccessibleTextRole, text)
        self._insert_row(item, row)

    def addAndEditRow(self) -> None:
        """Append a blank row and focus it. Escape abandons the new row."""
        if not self._read_only:
            self.addRow()
            self.editRow(self.count() - 1)
            self._new_item = QPersistentModelIndex(self.currentIndex())

    def _item_at(self, row: int) -> _RowItem:
        item = self.item(row)
        if item is None:
            raise IndexError(row)
        return item

    def editRow(self, row: int) -> None:
        """Start editing a row using the same action as the pencil button."""
        self._run_action(self._item_at(row), "edit")

    def lineEdit(self, row: int) -> LineEdit:
        """Keep a live QLineEdit on this row for direct access."""
        return self.itemWidget(self._item_at(row)).editors[0]

    def rowText(self, row: int) -> str:
        return self._values(self._item_at(row))[0]

    def setRowText(self, row: int, text: str) -> None:
        """Update a value without creating an editor for an inactive row."""
        if not isinstance(text, str):
            raise TypeError("Expected a string")
        item = self._item_at(row)
        widget = self.indexWidget(self.indexFromItem(item))
        if widget:
            widget.editors[0].setText(text)
        elif item.values[0] != text:
            item.values = [text]
            item.setData(Qt.ItemDataRole.AccessibleTextRole, text)
            self._notify_values()

    def removeRow(self, row: int) -> None:
        self.remove(self._item_at(row))

    def duplicateRow(self, row: int) -> None:
        self.duplicate(self._item_at(row))

    def moveRow(self, source: int, target: int) -> None:
        """Move a row to its final zero-based position."""
        self._item_at(source)
        self._item_at(target)
        if source != target:
            self._move(source, target)

    def from_list(self, data: Iterable[str]) -> None:
        """Validate all values before replacing the list and resetting history."""
        if isinstance(data, (str, bytes)):
            raise TypeError("Expected an iterable of strings")
        values = list(data)
        if not all(isinstance(value, str) for value in values):
            raise TypeError("Expected an iterable of strings")
        with QSignalBlocker(self):
            self.clear()
            for text in values:
                self.addRow(text)
        self._notify_values()

    def _values(self, item: _RowItem) -> list[str]:
        widget = self.indexWidget(self.indexFromItem(item))
        return [widget.editors[0].text()] if widget else item.values

    def duplicate(self, item: _RowItem) -> None:
        if item is not None and self.row(item) >= 0:
            self.addRow(self._values(item)[0], row=self.row(item) + 1)

    def to_list(self) -> list[str]:
        return [self._values(self.item(i))[0] for i in range(self.count())]

    def _layout_row(self, size) -> _ListRow:
        # Use the same geometry for hit testing, painting and live controls.
        row = self._prototype
        row.resize(size)
        row.layout().activate()
        row.layout().setGeometry(row.rect())
        return row

    def _paint_inactive(self, painter, option, index) -> None:
        row = self._layout_row(option.rect.size())
        painter.save()
        painter.translate(option.rect.topLeft())
        state = QtWidgets.QStyle.StateFlag
        if option.state & state.State_MouseOver:
            painter.fillRect(row.rect(), option.palette.alternateBase())
        buttons = [] if row.handle.isHidden() else [row.handle]
        if not self._read_only and option.state & (state.State_MouseOver | state.State_HasFocus):
            buttons.extend(row._actions.values())
        for button in buttons:
            target = button.geometry()
            target.setSize(button.iconSize())
            target.moveCenter(button.geometry().center())
            button.icon().paint(painter, target, Qt.AlignmentFlag.AlignCenter,
                                QtGui.QIcon.Mode.Normal if self.isEnabled() else QtGui.QIcon.Mode.Disabled)
        rect = row.editors[0].parentWidget().geometry().adjusted(INLINE_SPACING, 0, -INLINE_SPACING, 0)
        text = self.item(index.row()).values[0]
        painter.setFont(option.font)
        painter.setPen(option.palette.text().color())
        painter.drawText(rect, Qt.AlignmentFlag.AlignLeading | Qt.AlignmentFlag.AlignVCenter,
                         option.fontMetrics.elidedText(text, Qt.TextElideMode.ElideRight, rect.width()))
        painter.restore()

    def _release_editor(self) -> None:
        if not self._active.isValid():
            return
        item = self.item(self._active.row())
        row = self.indexWidget(QModelIndex(self._active))
        if row and row.isAncestorOf(QtWidgets.QApplication.focusWidget()):
            return
        self._active = QPersistentModelIndex()
        self._new_item = QPersistentModelIndex()
        if row and not item.pinned:
            item.values = self._values(item)
            item.setData(Qt.ItemDataRole.AccessibleTextRole, item.values[0])
            self.removeItemWidget(item)

    def _focus_editor(self, item: _RowItem) -> None:
        if self._read_only:
            return
        if self._active.isValid() and self._active.row() != self.row(item):
            self.setFocus()
        self._release_editor()
        self.scrollToItem(item)
        row = self._editor(item)
        if not item.pinned and self._active != row.index:
            self._active = row.index
            row.focusLeft.connect(self._release_editor, Qt.ConnectionType.QueuedConnection)
        row.editors[0].setFocus()
        if "edit" in self._row_actions:
            row.editors[0].selectAll()

    def keyPressEvent(self, event) -> None:
        if self.currentItem() and event.matches(QtGui.QKeySequence.StandardKey.Copy):
            QtWidgets.QApplication.clipboard().setText(self.rowText(self.currentRow()))
            return
        super().keyPressEvent(event)

    def eventFilter(self, source, event) -> bool:
        if isinstance(source, _ListRow) and event.type() == QEvent.Type.LayoutRequest:
            self._schedule_height()
        elif isinstance(source, LineEdit) and not self._read_only:
            if event.type() == QEvent.Type.FocusIn:
                source.setProperty("originalText", source.text())
            elif event.type() == QEvent.Type.KeyPress and event.key() in (
                Qt.Key.Key_Escape, Qt.Key.Key_Return, Qt.Key.Key_Enter,
            ):
                if event.key() == Qt.Key.Key_Escape:
                    new_row = self.indexWidget(QModelIndex(self._new_item)) if self._new_item.isValid() else None
                    if new_row and new_row.isAncestorOf(source):
                        self.takeItem(self._new_item.row())
                    elif (text := source.property("originalText")) is not None:
                        source.setText(text)
                self.setFocus()
                self._release_editor()
                return True
        return super().eventFilter(source, event)

    def _action_at(self, point: QPoint) -> IconButton | None:
        item = self.itemAt(point)
        if item is None or self._read_only:
            return None
        rect = self.visualItemRect(item)
        local = point - rect.topLeft()
        row = self._layout_row(rect.size())
        return next((button for button in row._actions.values() if button.geometry().contains(local)), None)

    def viewportEvent(self, event) -> bool:
        if event.type() == QEvent.Type.ToolTip and (button := self._action_at(event.pos())):
            QtWidgets.QToolTip.showText(event.globalPos(), button.toolTip(), self.viewport())
            return True
        return super().viewportEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:
        point = event.position().toPoint()
        item = self.itemAt(point)
        if (item and not self._read_only and "edit" in self._row_actions
                and event.button() == Qt.MouseButton.LeftButton and not self._action_at(point)):
            self.editRow(self.row(item))
            return
        super().mouseDoubleClickEvent(event)

    def mousePressEvent(self, event) -> None:
        self._pressed_action = None
        point = event.position().toPoint()
        item = self.itemAt(point)
        if item is not None and not self._read_only and event.button() == Qt.MouseButton.LeftButton:
            if button := self._action_at(point):
                self._pressed_action = QPersistentModelIndex(self.indexFromItem(item)), button
                return
            rect = self.visualItemRect(item)
            local = point - rect.topLeft()
            row = self._layout_row(rect.size())
            if "edit" not in self._row_actions and row.editors[0].parentWidget().geometry().contains(local):
                self.setCurrentItem(item)
                self._focus_editor(item)
                edit = self._editor(item).editors[0]
                edit.setCursorPosition(edit.cursorPositionAt(edit.mapFrom(self.viewport(), point)))
                return
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        # A painted action should cancel on release outside, just like a real button.
        if self._pressed_action is not None and event.button() == Qt.MouseButton.LeftButton:
            index, button = self._pressed_action
            self._pressed_action = None
            point = event.position().toPoint()
            if index.isValid() and index == self.indexAt(point) and button is self._action_at(point):
                self._run_action(self.item(index.row()), button.property("rowAction"))
            return
        super().mouseReleaseEvent(event)


class EditableStringListWidget(LineEditListWidget):
    """Single-click editing with the original reorder, remove and duplicate controls."""

    _show_empty_add = True

    def __init__(self, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent, reorderable=True, actions=_DEFAULT_ACTIONS, fit_to_contents=False)
        self.setMaximumHeight(200)


class DynamicRowListWidget(_RowListWidget):
    """Reorderable factory rows. Set lazy=True for uniform, restorable fields."""

    def __init__(
        self, widget_factory: Callable[[], list[QtWidgets.QWidget]], parent: QtWidgets.QWidget | None = None, *, lazy: bool = False,
    ) -> None:
        _check_flags(lazy=lazy)
        if not callable(widget_factory):
            raise TypeError("widget_factory must be callable")
        super().__init__(parent)
        self.widget_factory = widget_factory
        self._visible: list[QPersistentModelIndex] = []
        self._refresh = QTimer(self)
        self._refresh.setSingleShot(True)
        self._refresh.timeout.connect(self._sync_editors)
        if lazy:
            self._set_prototype(_ListRow(widget_factory()))
            self._defaults = self._read(self._prototype)
            for signal in (self.model().rowsInserted, self.model().rowsRemoved, self.model().rowsMoved):
                signal.connect(self._schedule_refresh)
            self.verticalScrollBar().rangeChanged.connect(self._schedule_refresh)

    def _schedule_refresh(self) -> None:
        if self._prototype is not None and self.isVisible():
            self._refresh.start(0)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._schedule_refresh()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._schedule_refresh()

    def scrollContentsBy(self, dx, dy) -> None:
        super().scrollContentsBy(dx, dy)
        self._schedule_refresh()

    def _sync_editors(self) -> None:
        """Only keep visible rows, explicit requests and the focused row live."""
        first = max(0, self.indexAt(QPoint(0, 0)).row())
        visible = []
        for i in range(first, self.count()):
            item = self.item(i)
            if self.visualItemRect(item).top() >= self.viewport().height():
                break
            visible.append(self._editor(item).index)
        for index in self._visible:
            if not index.isValid() or index in visible:
                continue
            item = self.item(index.row())
            if item.pinned:
                continue
            row = self.indexWidget(QModelIndex(index))
            if row and row.isAncestorOf(QtWidgets.QApplication.focusWidget()):
                visible.append(index)
            elif row:
                item.values = self._read(row)
                self.removeItemWidget(item)
        self._visible = visible

    def _read(self, row: _ListRow) -> list:
        from ..values import _read_value

        return [_read_value(widget) for widget in row.editors]

    @staticmethod
    def _write_editors(editors: Sequence[QtWidgets.QWidget], values: Sequence) -> None:
        from ..values import _write_value

        for widget, value in zip(editors, values):
            _write_value(widget, value)

    def _values(self, item: _RowItem) -> list:
        row = self.indexWidget(self.indexFromItem(item))
        return self._read(row) if row else deepcopy(item.values)

    def _populate(self, row: _ListRow, values: Sequence) -> None:
        editors = row.editors
        if not isinstance(values, Sequence) or isinstance(values, (str, bytes)):
            raise TypeError("Expected a sequence of values per row")
        if len(values) != len(editors):
            raise ValueError(f"Expected {len(editors)} values per row, got {len(values)}")
        self._write_editors(editors, values)

    def _make_row(self, values: Sequence) -> _ListRow:
        row = _ListRow(self.widget_factory())
        self._populate(row, values)
        return row

    def addRow(self, *, row: int | None = None) -> None:
        """Insert at the requested position, appending by default."""
        if self._prototype is None:
            self._insert_row(_RowItem([]), row, _ListRow(self.widget_factory()))
        else:
            self._insert_row(_RowItem(list(self._defaults)), row)

    def duplicate(self, item: _RowItem) -> None:
        if item is not None and self.row(item) >= 0:
            values = self._values(item)
            widget = self._make_row(values) if self._prototype is None else None
            self._insert_row(_RowItem(values), self.row(item) + 1, widget)

    def to_list(self) -> list[list]:
        """Return the values of each row in factory order."""
        return [self._values(self.item(i)) for i in range(self.count())]

    def set_row_values(self, row_index: int, values: list) -> None:
        """Set the supplied fields of one row in factory order."""
        item = self.item(row_index)
        if item is None:
            return
        row = self.indexWidget(self.indexFromItem(item))
        if row is None:
            # Updating a deferred row should not pin a new editor offscreen.
            merged = list(item.values)
            for i, value in enumerate(values[:len(merged)]):
                merged[i] = value
            self._populate(self._prototype, merged)
            item.values = self._read(self._prototype)
        else:
            self._write_editors(row.editors, values)

    def from_list(self, data: list[list]) -> None:
        """Validate every row before replacing the current contents."""
        if self._prototype is None:
            rows = [self._make_row(values) for values in data]
            self.clear()
            for row in rows:
                self._insert_row(_RowItem([]), None, row)
        else:
            # One representative factory row supplies validation and coercion.
            pending = []
            for values in data:
                self._populate(self._prototype, values)
                pending.append(_RowItem(self._read(self._prototype)))
            self.clear()
            self._visible.clear()
            for item in pending:
                self._insert_row(item, None)
