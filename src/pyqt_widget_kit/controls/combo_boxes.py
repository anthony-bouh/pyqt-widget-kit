from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from PyQt6 import QtGui, QtWidgets
from PyQt6.QtCore import QEvent, QSettings, QSize, QSortFilterProxyModel, Qt, pyqtSignal

from .._options import _check_flags
from ..design.density import _icon_size, _metrics_changed, design_metrics
from .inputs import _WheelField


class ComboBox(_WheelField, QtWidgets.QComboBox):
    """Standard Qt choices with error feedback and configurable wheel changes."""


class AutoWidthComboBox(ComboBox):
    """Track the widest label, measuring only new rows during insertion."""

    def __init__(self, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self._widest = 0
        self.setEditable(True)
        line_edit = self.lineEdit()
        if line_edit:
            line_edit.setPlaceholderText("Select an option...")
        self._watch_model()

    def _watch_model(self, *, disconnect: bool = False) -> None:
        model = self.model()
        for signal, slot in (
            (model.rowsInserted, self._measure_inserted),
            (model.rowsRemoved, self.adjustMinimumWidth),
            (model.modelReset, self.adjustMinimumWidth),
            (model.dataChanged, self._data_changed),
        ):
            if disconnect:
                signal.disconnect(slot)
            else:
                signal.connect(slot)

    def setModel(self, model) -> None:
        self._watch_model(disconnect=True)
        super().setModel(model)
        self._watch_model()
        self.adjustMinimumWidth()

    def setModelColumn(self, column: int) -> None:
        super().setModelColumn(column)
        self.adjustMinimumWidth()

    def changeEvent(self, event) -> None:
        super().changeEvent(event)
        if event.type() in (QEvent.Type.FontChange, QEvent.Type.StyleChange) and hasattr(self, "_widest"):
            self.adjustMinimumWidth()

    def addItems(self, items: Iterable[str]) -> None:
        super().addItems([str(item) for item in items])

    def addItem(self, item: str, userData: Any = None) -> None:
        super().addItem(str(item), userData)

    def _data_changed(self, first, last, roles) -> None:
        if not roles or Qt.ItemDataRole.DisplayRole in roles or Qt.ItemDataRole.EditRole in roles:
            self.adjustMinimumWidth()

    def _measure_inserted(self, parent, first: int, last: int) -> None:
        if parent != self.rootModelIndex():
            return
        metrics = self.fontMetrics()
        width = max((metrics.horizontalAdvance(self.itemText(i)) for i in range(first, last + 1)), default=0)
        self._widest = max(self._widest, width)
        self.setMinimumWidth(self._widest + 40)

    def adjustMinimumWidth(self) -> None:
        self._widest = 0
        self._measure_inserted(self.rootModelIndex(), 0, self.count() - 1)


class SearchableComboBox(ComboBox):
    """Filter choices as you type. Optionally require a known selection.

    With selection_only, unmatched edits revert when editing ends. An empty
    edit selects empty_index (-1 clears the selection). selectionCommitted
    carries the source row for user choices, never programmatic changes.
    """

    selectionCommitted = pyqtSignal(int)

    def __init__(
        self, parent: QtWidgets.QWidget | None = None, *, max_visible_items: int = 10,
        selection_only: bool = False, empty_index: int = -1,
    ) -> None:
        if type(max_visible_items) is not int or max_visible_items <= 0:
            raise ValueError("max_visible_items must be a positive integer")
        if type(empty_index) is not int or empty_index < -1:
            raise ValueError("empty_index must be -1 or a non-negative row")
        _check_flags(selection_only=selection_only)
        super().__init__(parent)
        self._selection_only = selection_only
        self._empty_index = empty_index
        self._last_commit: int | None = None

        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setEditable(True)
        # QComboBox already activates the matching row when a completion is
        # accepted. Inserting the edit on Return would activate it again.
        self.setInsertPolicy(QtWidgets.QComboBox.InsertPolicy.NoInsert)

        # Bound width for long matches without reserving more height than
        # Qt's minimum text row when the system uses a small font.
        self.setSizeAdjustPolicy(QtWidgets.QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self._auto_icon_size = True
        self._update_icon_size()
        _metrics_changed().connect(self._update_icon_size)
        self.setMinimumContentsLength(20)

        # add a filter model to filter matching items
        self._filter_model = QSortFilterProxyModel(self)
        self._filter_model.setFilterCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self._filter_model.setSourceModel(self.model())

        # add a completer, which uses the filter model
        completer = QtWidgets.QCompleter(self._filter_model, self)
        completer.setCompletionMode(QtWidgets.QCompleter.CompletionMode.UnfilteredPopupCompletion)
        completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)

        # QCompleter owns a separate window outside the combo's stylesheet scope.
        popup = completer.popup()
        popup.setProperty("pyqtWidgetKitRole", "combo-completion")
        popup.setMouseTracking(True)
        popup.setTextElideMode(self.view().textElideMode())
        popup.setIconSize(self.iconSize())
        self.view().iconSizeChanged.connect(popup.setIconSize)

        # connect signals
        if self.lineEdit() is None:
            raise RuntimeError("LineEdit is not set for the combo box.")

        line_edit = self.lineEdit()
        line_edit.setPlaceholderText("Type to filter...") # pyright: ignore[reportOptionalMemberAccess]
        line_edit.textEdited.connect(self._filter_choices)
        self.currentIndexChanged.connect(self._reset_commit)
        self.activated.connect(self._commit)
        if selection_only:
            line_edit.editingFinished.connect(self._finish_selection)
            # While a completion popup is active, Qt can transfer focus
            # directly to a sibling without sending the combo FocusOut.
            QtWidgets.QApplication.instance().focusChanged.connect(self._focus_changed)
        self.setCompleter(completer)
        self.setMaxVisibleItems(max_visible_items)
        self.textActivated.connect(self._on_completer_activated)

        # Enable text elision in the line edit for long text
        if line_edit:
            line_edit.setCursorPosition(0)  # Show beginning of text when too long

    def setMaxVisibleItems(self, maxItems: int) -> None:
        """Use the same row limit for the dropdown and filtered suggestions."""
        super().setMaxVisibleItems(maxItems)
        if (completer := self.completer()) is not None:
            completer.setMaxVisibleItems(self.maxVisibleItems())

    def setIconSize(self, size: QSize) -> None:
        """Preserve caller-specified icon dimensions across density changes."""
        self._auto_icon_size = not size.isValid()
        if self._auto_icon_size:
            self._update_icon_size()
        else:
            super().setIconSize(size)

    def _update_icon_size(self) -> None:
        if not self._auto_icon_size:
            return
        edge = _icon_size(self)
        if design_metrics() is None:
            edge = min(edge, max(1, self.fontMetrics().height() - 2))
        super().setIconSize(QSize(edge, edge))

    def isSelectionOnly(self) -> bool:
        return self._selection_only

    def emptyIndex(self) -> int:
        return self._empty_index

    def _reset_commit(self) -> None:
        self._last_commit = None

    def _filter_choices(self, text: str) -> None:
        self._reset_commit()
        if self._selection_only and not text:
            # Empty input must not activate the first suggestion on Return.
            self._filter_model.setFilterRegularExpression("(?!)")
        else:
            self._filter_model.setFilterFixedString(text)
        self._sync_completion_popup()

    def _sync_completion_popup(self) -> None:
        popup = self._completion_popup()
        if popup is None or popup.property("pyqtWidgetKitRole") != "combo-completion":
            return
        if popup.font() != self.font():
            popup.setFont(self.font())
        if popup.layoutDirection() != self.layoutDirection():
            popup.setLayoutDirection(self.layoutDirection())
        # QCompleter reserves extra frame space that can expose part of the next row.
        rows = min(self.maxVisibleItems(), self._filter_model.rowCount())
        if rows:
            popup.setMaximumHeight(rows * popup.sizeHintForRow(0) + 2 * popup.frameWidth())

    def _commit(self, index: int) -> None:
        # An exact match can be activated by both QComboBox and QCompleter
        # on the very same Return key. Start fresh on a new edit or row.
        if index != self._last_commit:
            self._last_commit = index
            self.selectionCommitted.emit(index)

    def _completion_popup(self) -> QtWidgets.QAbstractItemView | None:
        completer = self.completer()
        return completer.popup() if completer is not None else None

    def _focus_changed(
        self, previous: QtWidgets.QWidget | None, current: QtWidgets.QWidget | None,
    ) -> None:
        if previous is not self:
            return
        popup = self._completion_popup()
        if popup is not None and popup.isVisible() and current is not popup:
            popup.hide()
            self._finish_selection()

    def _matching_index(self, text: str) -> int:
        text = text.strip()
        if not text:
            return self._empty_index if self._empty_index < self.count() else -1
        match = self.findText(text, Qt.MatchFlag.MatchFixedString)
        return match if match != -1 else self.currentIndex()

    def _finish_selection(self) -> None:
        editor = self.lineEdit()
        if editor is None:
            return
        index = self.currentIndex()
        if editor.text() == self.itemText(index):
            return
        # Return can finish the edit before the popup activates its row.
        popup = self._completion_popup()
        if self.hasFocus() and popup is not None and popup.isVisible():
            return

        # Highlighting a suggestion previews its label via setText(), which
        # clears isModified(). Leaving that preview is not an acceptance.
        target = self._matching_index(editor.text()) if editor.isModified() else index
        self.setCurrentIndex(target)
        if target != index:
            self._commit(target)

    def focusOutEvent(self, event: QtGui.QFocusEvent) -> None:
        if self._selection_only and event.reason() != Qt.FocusReason.PopupFocusReason:
            # Resolve programmatic edits before Qt interprets them as user selections.
            self._finish_selection()
        super().focusOutEvent(event)

    def addItem(self, text: str, userData=None) -> None:
        """Override addItem to add tooltip for long items."""
        super().addItem(text, userData)
        index = self.count() - 1
        if len(text) > 50:  # If text is longer than 50 characters, add tooltip
            self.setItemData(index, text, Qt.ItemDataRole.ToolTipRole)

    def addItems(self, texts) -> None:
        """Override addItems to add tooltips for long items."""
        for text in texts:
            self.addItem(text)

    def _on_completer_activated(self, text: str) -> None:
        """Show the start of long labels after Qt accepts the completion."""
        if self.lineEdit() is not None:
            self.lineEdit().setCursorPosition(0)

    def setModel(self, model) -> None:
        # on model change, update the models of the filter and completer as well
        super(SearchableComboBox, self).setModel(model)
        self._filter_model.setSourceModel(model)
        if self.completer() is not None:
            self.completer().setModel(self._filter_model)

    def setModelColumn(self, column) -> None:
        # on model column change, update the model column of the filter and completer as well
        if self.completer() is not None:
            self.completer().setCompletionColumn(column)
        self._filter_model.setFilterKeyColumn(column)
        super(SearchableComboBox, self).setModelColumn(column)

    def setCurrentIndex(self, index: int) -> None:
        """Override to scroll to beginning when selecting an item."""
        super().setCurrentIndex(index)
        line_edit = self.lineEdit()
        if line_edit:
            line_edit.setCursorPosition(0)

    def setCurrentText(self, text: str) -> None:
        """Override to scroll to beginning when setting text."""
        if self._selection_only:
            self.setCurrentIndex(self._matching_index(text))
            return
        super().setCurrentText(text)
        line_edit = self.lineEdit()
        if line_edit:
            line_edit.setCursorPosition(0)


class HistoryComboBox(ComboBox):
    """
    Editable QComboBox with text history.

    Features:
    - User can type free text.
    - Press Enter to submit/store text.
    - Most recent entries are shown first.
    - Duplicate entries are moved to the top.
    - History length is limited.
    - Optional persistence with QSettings.
    - Up/Down arrows browse history when the popup is closed.
    """

    historySubmitted = pyqtSignal(str)

    def __init__(
        self,
        parent: QtWidgets.QWidget | None = None,
        *,
        max_history: int = 50,
        settings: QSettings | None = None,
        settings_key: str = "history",
        case_sensitive: bool = False,
    ) -> None:
        _check_flags(case_sensitive=case_sensitive)
        if type(max_history) is not int or max_history <= 0:
            raise ValueError("max_history must be a positive integer")
        super().__init__(parent)

        self._max_history = max_history
        self._settings = settings
        self._settings_key = settings_key
        self._case_sensitive = case_sensitive

        self._browse_index = -1
        self._draft_text = ""

        self.setEditable(True)

        # We manage history insertion ourselves.
        self.setInsertPolicy(QtWidgets.QComboBox.InsertPolicy.NoInsert)

        # Prevent user-created duplicates through normal QComboBox behavior.
        # Programmatic insertion still needs to be handled manually.
        self.setDuplicatesEnabled(False)

        self.lineEdit().returnPressed.connect(self.commit_text)
        self.lineEdit().textEdited.connect(self._reset_browsing)

        if self._settings is not None:
            self.load_history()

    def _key(self, text: str) -> str:
        return text if self._case_sensitive else text.casefold()

    def history(self) -> list[str]:
        return [self.itemText(i) for i in range(self.count())]

    def set_history(self, items: Iterable[str]) -> None:
        cleaned: list[str] = []
        seen: set[str] = set()

        for item in items:
            text = str(item).strip()
            if not text:
                continue

            key = self._key(text)
            if key in seen:
                continue

            cleaned.append(text)
            seen.add(key)

            if len(cleaned) >= self._max_history:
                break

        old_state = self.blockSignals(True)
        self.clear()
        self.addItems(cleaned)
        self.setCurrentIndex(-1)
        self.setEditText("")
        self.blockSignals(old_state)

        self._browse_index = -1
        self._draft_text = ""

    def add_to_history(self, text: str) -> None:
        text = text.strip()
        if not text:
            return

        key = self._key(text)

        # Remove existing duplicate so it can be moved to the top.
        for i in range(self.count()):
            if self._key(self.itemText(i)) == key:
                self.removeItem(i)
                break

        self.insertItem(0, text)

        while self.count() > self._max_history:
            self.removeItem(self.count() - 1)

        self.setCurrentIndex(0)
        self.save_history()

    def record_history(self) -> None:
        text = self.currentText().strip()
        if not text:
            return

        self.add_to_history(text)
        self.setEditText(text)

        self._browse_index = -1
        self._draft_text = ""

    def commit_text(self) -> None:
        text = self.currentText().strip()
        if not text:
            return

        self.record_history()
        self.historySubmitted.emit(text)

    def clear_history(self) -> None:
        self.clear()
        self.setEditText("")
        self._browse_index = -1
        self._draft_text = ""
        self.save_history()

    def load_history(self) -> None:
        if self._settings is None:
            return

        value = self._settings.value(self._settings_key, [])

        if value is None:
            items = []
        elif isinstance(value, str):
            items = [value]
        else:
            items = list(value)

        self.set_history(items)

    def save_history(self) -> None:
        if self._settings is not None:
            self._settings.setValue(self._settings_key, self.history())

    def keyPressEvent(self, event: QtGui.QKeyEvent) -> None:
        # Let the popup handle navigation normally when visible.
        if self.view().isVisible():
            super().keyPressEvent(event)
            return

        key = event.key()

        if key == Qt.Key.Key_Up:
            self._browse_previous()
            return

        if key == Qt.Key.Key_Down:
            self._browse_next()
            return

        super().keyPressEvent(event)

    def _reset_browsing(self) -> None:
        self._browse_index = -1
        self._draft_text = ""

    def _browse_previous(self) -> None:
        if self.count() == 0:
            return

        if self._browse_index == -1:
            self._draft_text = self.currentText()
            self._browse_index = 0
        else:
            self._browse_index = min(self.count() - 1, self._browse_index + 1)

        self.setEditText(self.itemText(self._browse_index))

    def _browse_next(self) -> None:
        if self.count() == 0 or self._browse_index == -1:
            return

        if self._browse_index == 0:
            self._browse_index = -1
            self.setEditText(self._draft_text)
        else:
            self._browse_index -= 1
            self.setEditText(self.itemText(self._browse_index))
