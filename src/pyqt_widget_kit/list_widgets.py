from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from copy import deepcopy

from PyQt6 import QtGui, QtWidgets
from PyQt6.QtCore import QEvent, QModelIndex, QPersistentModelIndex, QPoint, QRectF, Qt, QTimer, pyqtSignal

from .buttons import AddButton, DuplicateButton, IconButton, RemoveButton
from .multi_select import MultiSelectComboBox
from .rating import StarRatingWidget
from .sliders import FloatSlider, RangeSlider
from .theme import INLINE_SPACING, ROW_ACTION_SIZE, ROW_HANDLE_ICON, ROW_HANDLE_SIZE, ROW_PADDING


class _ListRow(QtWidgets.QWidget):
    """Keep row actions accessible by keyboard as well as on hover."""

    focusLeft = pyqtSignal()

    def __init__(self, editors: Sequence[QtWidgets.QWidget]) -> None:
        super().__init__()
        self.editors = list(editors)
        self.index = QPersistentModelIndex()
        self.setObjectName("itemWidget")
        # Leave the list background visible, including in an offscreen grab.
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        layout = QtWidgets.QHBoxLayout(self)
        layout.setContentsMargins(INLINE_SPACING, ROW_PADDING, INLINE_SPACING, ROW_PADDING)
        layout.setSpacing(ROW_PADDING)

        handle = IconButton(
            "svg/grip-lines-horizontal.svg", "Reorder row", button_size=ROW_HANDLE_SIZE, icon_size=ROW_HANDLE_ICON,
        )
        self.handle = handle
        handle.setObjectName("reorderButton")
        handle.setFlat(True)
        handle.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        handle.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        layout.addWidget(handle)

        fields = QtWidgets.QWidget()
        fields.setObjectName("widgets_container")
        field_layout = QtWidgets.QHBoxLayout(fields)
        field_layout.setContentsMargins(0, 0, 0, 0)
        field_layout.setSpacing(ROW_PADDING)
        for editor in self.editors:
            field_layout.addWidget(editor)
        layout.addWidget(fields, 1)

        self.remove_button = RemoveButton(tooltip="Remove row", button_size=ROW_ACTION_SIZE)
        self.remove_button.setObjectName("binButton")
        self.duplicate_button = DuplicateButton(tooltip="Duplicate row", button_size=ROW_ACTION_SIZE)
        self.duplicate_button.setObjectName("dupButton")
        self._actions = (self.remove_button, self.duplicate_button)
        for button in self._actions:
            button.setFlat(True)
            effect = QtWidgets.QGraphicsOpacityEffect(button)
            effect.setOpacity(0)
            button.setGraphicsEffect(effect)
            layout.addWidget(button)
        for widget in self.findChildren(QtWidgets.QWidget):
            widget.installEventFilter(self)

    def _show_actions(self, visible: bool) -> None:
        for button in self._actions:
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
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setMinimumSize(200, 30)
        self.itemHeight = 30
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
        layout = QtWidgets.QHBoxLayout(self._empty)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addStretch()
        layout.addWidget(QtWidgets.QLabel("No items yet"))
        add = AddButton(text="Add row")
        add.clicked.connect(self._add_first)
        layout.addWidget(add)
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
        for key, step in (("Alt+Up", -1), ("Alt+Down", 1)):
            shortcut = QtGui.QShortcut(QtGui.QKeySequence(key), self)
            shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            shortcut.activated.connect(lambda offset=step: self._move_current(offset))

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
        widget.remove_button.clicked.connect(lambda: self.remove(item))
        widget.duplicate_button.clicked.connect(lambda: self.duplicate(item))
        widget.index = QPersistentModelIndex(self.indexFromItem(item))
        self.setItemWidget(item, widget)
        item.setSizeHint(widget.sizeHint())
        if self._prototype is not None and self.isVisible():
            # Hit testing can follow activation in the same mouse event.
            widget.setGeometry(self.visualItemRect(item))
        return widget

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

    def updateHeight(self) -> None:
        """Fit the current row heights, including the list frame."""
        height = sum(self.sizeHintForRow(i) for i in range(self.count()))
        if not self.count():
            height = self._empty.sizeHint().height()
        self.setFixedHeight(max(self.itemHeight, height + 2 * self.frameWidth()))

    def clear(self) -> None:
        self._undo.clear()
        self._redo.clear()
        super().clear()

    def _record_move(self, parent, start, end, target, destination) -> None:
        if not self._replaying and start == end:
            position = destination - int(destination > start)
            self._undo.append((self.item(position), start, position))
            self._redo.clear()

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
        if event.matches(QtGui.QKeySequence.StandardKey.Undo):
            self.undo()
        elif event.matches(QtGui.QKeySequence.StandardKey.Redo):
            self.redo()
        elif self.currentItem() and event.key() in (Qt.Key.Key_F2, Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self._focus_editor(self.currentItem())
        elif self.currentItem() and event.key() == Qt.Key.Key_Delete:
            self.remove(self.currentItem())
        else:
            super().keyPressEvent(event)


class EditableStringListWidget(_RowListWidget):
    """Paint inactive strings with the delegate, editing one row at a time."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setMaximumHeight(200)
        self._active = QPersistentModelIndex()
        self._set_prototype(self._make_row([""]))

    def _make_row(self, values: Sequence) -> _ListRow:
        edit = QtWidgets.QLineEdit(values[0])
        edit.setObjectName("lineEdit")
        edit.setFrame(False)
        return _ListRow([edit])

    def addRow(self, text: str = "", row: int | None = None) -> None:
        item = _RowItem([text])
        item.setData(Qt.ItemDataRole.AccessibleTextRole, text)
        self._insert_row(item, row)

    def _values(self, item: _RowItem) -> list[str]:
        widget = self.indexWidget(self.indexFromItem(item))
        return [widget.editors[0].text()] if widget else item.values

    def duplicate(self, item: _RowItem) -> None:
        if item is not None and self.row(item) >= 0:
            self.addRow(self._values(item)[0], self.row(item) + 1)

    def to_list(self) -> list[str]:
        return [self._values(self.item(i))[0] for i in range(self.count())]

    def _layout_row(self, size) -> _ListRow:
        # Use the same geometry for hit testing, painting and live controls.
        row = self._prototype
        row.resize(size)
        row.layout().activate()
        return row

    def _paint_inactive(self, painter, option, index) -> None:
        row = self._layout_row(option.rect.size())
        painter.save()
        painter.translate(option.rect.topLeft())
        buttons = [row.handle]
        if option.state & QtWidgets.QStyle.StateFlag.State_MouseOver:
            buttons.extend(row._actions)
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
        if row and not item.pinned:
            item.values = self._values(item)
            item.setData(Qt.ItemDataRole.AccessibleTextRole, item.values[0])
            self.removeItemWidget(item)

    def _focus_editor(self, item: _RowItem) -> None:
        self._release_editor()
        row = self._editor(item)
        if not item.pinned and self._active != row.index:
            self._active = row.index
            row.focusLeft.connect(self._release_editor, Qt.ConnectionType.QueuedConnection)
        row.editors[0].setFocus()

    def mousePressEvent(self, event) -> None:
        point = event.position().toPoint()
        item = self.itemAt(point)
        if item is not None and event.button() == Qt.MouseButton.LeftButton:
            rect = self.visualItemRect(item)
            local = point - rect.topLeft()
            row = self._layout_row(rect.size())
            if row.remove_button.geometry().contains(local):
                self.remove(item)
                return
            if row.duplicate_button.geometry().contains(local):
                self.duplicate(item)
                return
            if row.editors[0].parentWidget().geometry().contains(local):
                self.setCurrentItem(item)
                self._focus_editor(item)
                edit = self._editor(item).editors[0]
                edit.setCursorPosition(edit.cursorPositionAt(edit.mapFrom(self.viewport(), point)))
                return
        super().mousePressEvent(event)


class DynamicRowListWidget(_RowListWidget):
    """Reorderable factory rows. Set lazy=True for uniform, restorable fields."""

    def __init__(
        self, widget_factory: Callable[[], list[QtWidgets.QWidget]], parent=None, *, lazy: bool = False,
    ) -> None:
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
        return [self._get_widget_value(widget) for widget in row.editors]

    def _values(self, item: _RowItem) -> list:
        row = self.indexWidget(self.indexFromItem(item))
        return self._read(row) if row else deepcopy(item.values)

    def _populate(self, row: _ListRow, values: Sequence) -> None:
        editors = row.editors
        if not isinstance(values, Sequence) or isinstance(values, (str, bytes)):
            raise TypeError("Expected a sequence of values per row")
        if len(values) != len(editors):
            raise ValueError(f"Expected {len(editors)} values per row, got {len(values)}")
        for widget, value in zip(editors, values):
            self._set_widget_value(widget, value)

    def _make_row(self, values: Sequence) -> _ListRow:
        row = _ListRow(self.widget_factory())
        self._populate(row, values)
        return row

    def addRow(self, row: int | None = None) -> None:
        """Insert at the requested position, appending by default."""
        if self._prototype is None:
            self._insert_row(_RowItem([]), row, _ListRow(self.widget_factory()))
        else:
            self._insert_row(_RowItem(list(self._defaults)), row)

    @staticmethod
    def _get_widget_value(widget: QtWidgets.QWidget):
        if isinstance(widget, RangeSlider):
            return widget.values()
        if isinstance(widget, MultiSelectComboBox):
            return widget.selectedItems()
        if isinstance(widget, QtWidgets.QComboBox):
            return widget.currentText()
        if isinstance(widget, QtWidgets.QCheckBox):
            return widget.isChecked()
        if isinstance(widget, (QtWidgets.QSpinBox, QtWidgets.QDoubleSpinBox)):
            return widget.value()
        if hasattr(widget, "text"):
            return widget.text()
        if hasattr(widget, "value"):
            return widget.value()
        return str(widget)

    @staticmethod
    def _set_widget_value(widget: QtWidgets.QWidget, value) -> None:
        if isinstance(widget, RangeSlider):
            lower, upper = value
            if not widget.minimum() <= lower <= upper <= widget.maximum():
                raise ValueError(f"Invalid slider interval: {value!r}")
            widget.setValues(lower, upper)
        elif isinstance(widget, MultiSelectComboBox):
            if isinstance(value, str) or not isinstance(value, Sequence):
                raise TypeError("Expected a sequence of option labels")
            if not set(value).issubset(widget.items()):
                raise ValueError(f"Unknown option in {value!r}")
            widget.setSelectedItems(value)
        elif isinstance(widget, QtWidgets.QComboBox):
            if isinstance(value, int):
                if not -1 <= value < widget.count():
                    raise ValueError(f"Unknown combo box index {value}")
                widget.setCurrentIndex(value)
            else:
                index = widget.findText(str(value))
                if index >= 0:
                    widget.setCurrentIndex(index)
                elif widget.isEditable():
                    widget.setEditText(str(value))
                elif not value:
                    widget.setCurrentIndex(-1)
                else:
                    raise ValueError(f"Unknown combo box value {value!r}")
        elif isinstance(widget, (QtWidgets.QSpinBox, QtWidgets.QDoubleSpinBox, FloatSlider, StarRatingWidget)):
            number = float(value)
            if not math.isfinite(number) or not widget.minimum() <= number <= widget.maximum():
                raise ValueError(f"Numeric value out of range: {value!r}")
            if isinstance(widget, (QtWidgets.QSpinBox, StarRatingWidget)):
                if not number.is_integer():
                    raise ValueError(f"Expected an integer, got {value!r}")
                widget.setValue(int(number))
            else:
                widget.setValue(number)
        elif isinstance(widget, QtWidgets.QCheckBox):
            widget.setChecked(bool(value))
        elif hasattr(widget, "setText"):
            widget.setText(str(value))
        elif hasattr(widget, "setValue"):
            widget.setValue(value)

    def _get_row_widgets(self, row_index: int) -> list[QtWidgets.QWidget]:
        item = self.item(row_index)
        row = self.itemWidget(item) if item is not None else None
        return row.editors if isinstance(row, _ListRow) else []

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
            for widget, value in zip(row.editors, values):
                self._set_widget_value(widget, value)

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
