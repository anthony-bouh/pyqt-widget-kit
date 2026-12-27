from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Literal

from PyQt6 import QtGui, QtWidgets
from PyQt6.QtCore import QEvent, Qt, QTimer, pyqtSignal

from ._input_frame import InputFrame
from ._validation import file_error, normalize_extensions
from .buttons import BrowseButton, ClearButton
from .resources import _source_icon, resource_path
from .theme import INLINE_SPACING, _icon_size


class _FileIcon(QtWidgets.QLabel):
    """Keep the original SVG available when the field or screen changes size."""

    def __init__(self, editor: QtWidgets.QLineEdit) -> None:
        super().__init__(editor)
        editor.installEventFilter(self)
        self._source = QtGui.QIcon()
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setFixedWidth(_icon_size(self) + INLINE_SPACING)
        self.setMaximumHeight(self.width())
        self.setSizePolicy(QtWidgets.QSizePolicy.Policy.Fixed, QtWidgets.QSizePolicy.Policy.Ignored)

    def set_source(self, path: str) -> None:
        self._source = _source_icon(path)
        self._render()

    def _render(self) -> None:
        mode = QtGui.QIcon.Mode.Normal if self.isEnabled() else QtGui.QIcon.Mode.Disabled
        pixmap = self._source.pixmap(self.size(), self.devicePixelRatioF(), mode)
        if not pixmap.isNull() and self.parentWidget().palette().base().color().lightness() < 128:
            # Lift the SVG ink while preserving the transparent lettering.
            with QtGui.QPainter(pixmap) as painter:
                painter.setCompositionMode(QtGui.QPainter.CompositionMode.CompositionMode_SourceAtop)
                painter.fillRect(pixmap.rect(), QtGui.QColor(255, 255, 255, 96))
        self.setPixmap(pixmap)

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
            self.setFixedWidth(_icon_size(self) + INLINE_SPACING)
            self.setMaximumHeight(self.width())
        return super().event(event)


class DirectoryLineEdit(InputFrame):
    textChanged = pyqtSignal(str)

    def __init__(self, parent: QtWidgets.QWidget | None = None, text: str = "") -> None:
        super().__init__(parent)

        self._line_edit.setText(text)
        self._line_edit.setReadOnly(True)

        self._browse_button = BrowseButton(tooltip="Browse for directory", icon="svg/folder.svg")
        self._browse_button.clicked.connect(self._on_browse_clicked)
        self._add_action(self._browse_button)
        
        self._clear_button = ClearButton(tooltip="Clear directory")
        self._clear_button.clicked.connect(self._line_edit.clear)
        self._add_action(self._clear_button)
        
        self._line_edit.textChanged.connect(self.textChanged)

    def _on_browse_clicked(self) -> None:
        directory = QtWidgets.QFileDialog.getExistingDirectory(self, "Select Directory", self.text() or str(Path.cwd()))
        if directory:
            self._line_edit.setText(directory)
    
    def setText(self, text: str) -> None:
        self._line_edit.setText(text)
        
    def text(self) -> str:
        return self._line_edit.text()


class FileLineEdit(InputFrame):
    """Single local file picker. Save mode chooses a path without writing to it.

    An empty field is valid. Extensions are case-insensitive, with or without
    a leading dot. Paths can be typed, picked in a dialog or dropped.
    """

    textChanged = pyqtSignal(str)
    validityChanged = pyqtSignal(bool)

    def __init__(
        self, parent: QtWidgets.QWidget | None = None, text: str = "", *,
        mode: Literal["open", "save"] = "open", extensions: Sequence[str] | str = (),
    ) -> None:
        super().__init__(parent)
        self._valid = True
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
        self._browse_button = BrowseButton(tooltip="Browse for file")
        self._browse_button.clicked.connect(self.browse)
        self._clear_button = ClearButton(tooltip="Clear file")
        self._clear_button.clicked.connect(self._line_edit.clear)
        self._add_action(self._browse_button)
        self._add_action(self._clear_button)
        self._line_edit.setAcceptDrops(False)
        self.setAcceptDrops(True)
        self._line_edit.textEdited.connect(lambda: self._debounce.start())
        self._line_edit.textChanged.connect(self._on_text_changed)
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

    def text(self) -> str:
        return self._line_edit.text()

    def setText(self, text: str) -> None:
        self._debounce.stop()
        if text == self.text():
            self._validate()
        else:
            self._line_edit.setText(text)

    def lineEdit(self) -> QtWidgets.QLineEdit:
        return self._line_edit

    def isValid(self) -> bool:
        if self._debounce.isActive():
            self._validate()
        return self._valid

    def _on_text_changed(self, text: str) -> None:
        self._icon.setVisible(bool(text))
        extension = Path(text).suffix[1:].lower()
        if text and extension != self._extension:
            self._extension = extension
            name = f"svg/file-icons/color/file-{extension}.svg"
            if not extension.isalnum() or not Path(resource_path(name)).is_file():
                name = "svg/file-icons/color/file-unknown.svg"
            if name != self._icon_name:
                self._icon_name = name
                self._icon.set_source(name)
        if not text or not self._debounce.isActive():
            self._validate()
        else:
            self._show_status(text, True)
        self.textChanged.emit(text)

    def _validate(self) -> None:
        self._debounce.stop()
        text = self.text()
        error = file_error(text, self._mode, self._extensions)
        valid = not error
        self._show_status(error or text, valid)
        if valid != self._valid:
            self._valid = valid
            self.validityChanged.emit(valid)

    def browse(self) -> None:
        patterns = " ".join("*" + ext for ext in self._extensions)
        filters = f"Supported files ({patterns})" if patterns else "All files (*)"
        dialog = QtWidgets.QFileDialog
        if self._mode == "open":
            path, _ = dialog.getOpenFileName(self, "Open file", self.text(), filters)
        else:
            path, _ = dialog.getSaveFileName(self, "Save file", self.text(), filters)
            if path and len(self._extensions) == 1 and not Path(path).suffix:
                path += self._extensions[0]
        if path:
            self.setText(path)

    @staticmethod
    def _dropped_file(event) -> str:
        if not event.possibleActions() & Qt.DropAction.CopyAction:
            return ""
        urls = event.mimeData().urls()
        if len(urls) == 1 and urls[0].isLocalFile():
            path = urls[0].toLocalFile()
            if Path(path).is_file():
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
