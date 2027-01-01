from __future__ import annotations

from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import Literal

from PyQt6 import QtGui, QtWidgets
from PyQt6.QtCore import QEvent, QStringListModel, Qt, QTimer, pyqtSignal

from ._input_frame import InputFrame
from ._validation import file_error, normalize_extensions
from .._options import _check_flags
from ..controls.buttons import BrowseButton, ClearButton
from .._resources import _file_pixmap, _source_icon, _resource_path
from ..design.metrics import INLINE_SPACING
from ..design.density import _icon_size


class _FileIcon(QtWidgets.QLabel):
    """Keep the original SVG available when the field or screen changes size."""

    def __init__(self, editor: QtWidgets.QLineEdit) -> None:
        super().__init__(editor)
        editor.installEventFilter(self)
        self._source = QtGui.QIcon()
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setFixedWidth(_icon_size(self, inline=True) + INLINE_SPACING)
        self.setMaximumHeight(self.width())
        self.setSizePolicy(QtWidgets.QSizePolicy.Policy.Fixed, QtWidgets.QSizePolicy.Policy.Ignored)

    def set_source(self, path: str) -> None:
        self._source = _source_icon(path)
        self._render()

    def _render(self) -> None:
        mode = QtGui.QIcon.Mode.Normal if self.isEnabled() else QtGui.QIcon.Mode.Disabled
        dark = self.parentWidget().palette().base().color().lightness() < 128
        self.setPixmap(_file_pixmap(self._source, self.size(), self.devicePixelRatioF(), mode,
                                   QtGui.QIcon.State.Off, dark=dark))

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._render()

    def eventFilter(self, source, event) -> bool:
        # The label itself has a transparent base in the kit stylesheet.
        if event.type() == QEvent.Type.PaletteChange:
            self._render()
        return super().eventFilter(source, event)

    def event(self, event) -> bool:
        if event.type() in (QEvent.Type.DevicePixelRatioChange, QEvent.Type.EnabledChange):
            self._render()
        elif event.type() == QEvent.Type.StyleChange:
            self.setFixedWidth(_icon_size(self, inline=True) + INLINE_SPACING)
            self.setMaximumHeight(self.width())
        return super().event(event)


class _PathLineEdit(InputFrame):
    """Common actions, host errors and optional in-memory path completion."""

    textChanged = pyqtSignal(str)
    validityChanged = pyqtSignal(bool)

    def __init__(
        self, parent: QtWidgets.QWidget | None, *, browse: BrowseButton, clear_tooltip: str, max_history: int,
    ) -> None:
        if type(max_history) is not int or max_history < 0:
            raise ValueError("max_history must be a non-negative integer")
        super().__init__(parent)
        self._valid = True
        self._forced_error = ""
        self._browse_button = browse
        self._browse_button.clicked.connect(self.browse)
        self._clear_button = ClearButton(tooltip=clear_tooltip)
        self._clear_button.clicked.connect(self._line_edit.clear)
        self._add_action(self._browse_button)
        self._add_action(self._clear_button)
        self._line_edit.textChanged.connect(self._on_text_changed)

        self._max_history = max_history
        self._history: QStringListModel | None = None
        if max_history > 0:
            self._history = QStringListModel(self)
            completer = QtWidgets.QCompleter(self._history, self)
            completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
            self._line_edit.setCompleter(completer)
            self._line_edit.returnPressed.connect(self.record_history)

    def lineEdit(self) -> QtWidgets.QLineEdit:
        return self._line_edit

    def browseButton(self) -> BrowseButton:
        return self._browse_button

    def clearButton(self) -> ClearButton:
        return self._clear_button

    def browse(self) -> None:
        raise NotImplementedError

    def text(self) -> str:
        return self._line_edit.text()

    def setText(self, text: str) -> None:
        self._line_edit.setText(text)

    def history(self) -> list[str]:
        """Return recent paths, most recent first. History is disabled by default."""
        return self._history.stringList() if self._history is not None else []

    def set_history(self, entries: Iterable[str]) -> None:
        """Restore bounded, case-insensitive suggestions without replacing the editor text."""
        if self._history is None:
            return
        unique: dict[str, str] = {}
        for entry in entries:
            text = entry.strip()
            if text:
                unique.setdefault(text.casefold(), text)
                if len(unique) >= self._max_history:
                    break
        self._history.setStringList(list(unique.values()))

    def record_history(self) -> None:
        """Record the current path, as pressing Enter does when history is enabled."""
        if self._history is not None and self.text().strip():
            self.set_history([self.text(), *self.history()])

    def setForcedInvalid(self, invalid: bool = True, *, reason: str | None = None) -> None:
        """Show a host error until the path changes or the host clears the error."""
        self._forced_error = (reason or "Invalid path.") if invalid else ""
        self._validate()

    def isValid(self) -> bool:
        return self._valid

    def _on_text_changed(self, text: str) -> None:
        self._forced_error = ""
        self._refresh_text(text)
        self.textChanged.emit(text)

    def _refresh_text(self, text: str) -> None:
        self._validate()

    def _validate(self) -> None:
        self._set_error(self._forced_error)

    def _set_error(self, error: str) -> None:
        valid = not error
        self._show_status(error or self.text(), valid)
        if valid != self._valid:
            self._valid = valid
            self.validityChanged.emit(valid)


class DirectoryLineEdit(_PathLineEdit):
    """Directory picker. Set editable=True to type a path and let the host validate it."""

    def __init__(
        self, parent: QtWidgets.QWidget | None = None, *, text: str = "",
        editable: bool = False, max_history: int = 0,
    ) -> None:
        _check_flags(editable=editable)
        super().__init__(
            parent, browse=BrowseButton(tooltip="Browse for directory", icon="svg/folder.svg"),
            clear_tooltip="Clear directory", max_history=max_history,
        )
        self._line_edit.setReadOnly(not editable)
        self.setText(text)

    def browse(self) -> None:
        directory = QtWidgets.QFileDialog.getExistingDirectory(self, "Select Directory", self.text() or str(Path.cwd()))
        if directory:
            self.setText(directory)


class FileLineEdit(_PathLineEdit):
    """Single local file picker. Save mode chooses a path without writing to it.

    An empty field is valid. Extensions are case-insensitive, with or without
    a leading dot. Paths can be typed, picked in a dialog or dropped.
    With validation="external", only the host checks the supplied path.
    Use setForcedInvalid() to report the result. Set max_history to a positive
    limit for recent path suggestions. History is never persisted by the kit.
    """

    def __init__(
        self, parent: QtWidgets.QWidget | None = None, *, text: str = "",
        mode: Literal["open", "save"] = "open", extensions: Sequence[str] | str = (),
        validation: Literal["auto", "external"] = "auto", confirm_overwrite: bool = True,
        max_history: int = 0,
    ) -> None:
        _check_flags(confirm_overwrite=confirm_overwrite)
        if validation not in ("auto", "external"):
            raise ValueError("validation must be 'auto' or 'external'")
        super().__init__(
            parent, browse=BrowseButton(tooltip="Browse for file"), clear_tooltip="Clear file", max_history=max_history,
        )
        self._external = validation == "external"
        self._confirm_overwrite = confirm_overwrite
        self._extensions: tuple[str, ...] = ()
        self._icon = _FileIcon(self._line_edit)
        self._extension: str | None = None
        self._icon_name = ""
        self._debounce = QTimer(self)
        self._debounce.setSingleShot(True)
        self._debounce.setInterval(180)
        self._debounce.timeout.connect(self._validate)
        self._icon.hide()
        self._controls.insertWidget(0, self._icon)
        self._line_edit.setAcceptDrops(False)
        self.setAcceptDrops(True)
        if not self._external:
            self._line_edit.textEdited.connect(lambda: self._debounce.start())
            self._line_edit.editingFinished.connect(self._validate)
        self.setMode(mode)
        self.setExtensions(extensions)
        self.setText(text)

    def setMode(self, mode: Literal["open", "save"]) -> None:
        if mode not in ("open", "save"):
            raise ValueError("mode must be 'open' or 'save'")
        self._mode = mode
        self._line_edit.setPlaceholderText("Choose a file" if mode == "open" else "Choose an output file")
        self._validate()

    def setExtensions(self, extensions: Sequence[str] | str) -> None:
        self._extensions = normalize_extensions(extensions)
        self._validate()

    def setText(self, text: str) -> None:
        self._debounce.stop()
        if text == self.text():
            self._validate()
        else:
            self._line_edit.setText(text)

    def isValid(self) -> bool:
        if self._debounce.isActive():
            self._validate()
        return self._valid

    def _refresh_text(self, text: str) -> None:
        self._icon.setVisible(bool(text))
        extension = Path(text).suffix[1:].lower()
        if text and extension != self._extension:
            self._extension = extension
            name = f"svg/file-icons/color/file-{extension}.svg"
            if not extension.isalnum() or not Path(_resource_path(name)).is_file():
                name = "svg/file-icons/color/file-unknown.svg"
            if name != self._icon_name:
                self._icon_name = name
                self._icon.set_source(name)
        if not text or not self._debounce.isActive():
            self._validate()
        else:
            self._show_status(text, True)

    def _validate(self) -> None:
        self._debounce.stop()
        error = self._forced_error
        if not error and not self._external:
            error = file_error(self.text(), self._mode, self._extensions)
        self._set_error(error)

    def browse(self) -> None:
        patterns = " ".join("*" + ext for ext in self._extensions)
        filters = f"Supported files ({patterns})" if patterns else "All files (*)"
        dialog = QtWidgets.QFileDialog
        if self._mode == "open":
            path, _ = dialog.getOpenFileName(self, "Open file", self.text(), filters)
        else:
            args = (self, "Save file", self.text(), filters)
            if self._confirm_overwrite:
                path, _ = dialog.getSaveFileName(*args)
            else:
                path, _ = dialog.getSaveFileName(*args, options=dialog.Option.DontConfirmOverwrite)
            if path and len(self._extensions) == 1 and not Path(path).suffix:
                path += self._extensions[0]
        if path:
            self.setText(path)

    def _dropped_file(self, event: QtGui.QDropEvent) -> str:
        if not event.possibleActions() & Qt.DropAction.CopyAction:
            return ""
        urls = event.mimeData().urls()
        if len(urls) == 1 and urls[0].isLocalFile():
            path = urls[0].toLocalFile()
            if self._external or Path(path).is_file():
                return path
        return ""

    def dragEnterEvent(self, event: QtGui.QDragEnterEvent) -> None:
        if self._dropped_file(event):
            event.setDropAction(Qt.DropAction.CopyAction)
            event.accept()
        else:
            event.ignore()

    def dropEvent(self, event: QtGui.QDropEvent) -> None:
        path = self._dropped_file(event)
        if path:
            self.setText(path)
            event.setDropAction(Qt.DropAction.CopyAction)
            event.accept()
        else:
            event.ignore()
