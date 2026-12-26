from __future__ import annotations

from PyQt6 import QtWidgets
from PyQt6.QtCore import pyqtSignal

from ._input_frame import InputFrame
from .buttons import IconButton


class DirectoryLineEdit(InputFrame):
    textChanged = pyqtSignal(str)

    def __init__(self, parent: QtWidgets.QWidget | None = None, text: str = "") -> None:
        super().__init__(parent)

        layout = self.layout()
        self._line_edit.setText(text)
        self._line_edit.setReadOnly(True)

        self._browse_button = IconButton("svg/folder.svg", "Browse for directory")
        self._browse_button.clicked.connect(self._on_browse_clicked)
        layout.addWidget(self._browse_button)
        
        self._clear_button = IconButton("svg/cross-small.svg", "Clear directory")
        self._clear_button.clicked.connect(lambda: self._line_edit.setText(''))
        layout.addWidget(self._clear_button)
        
        self._line_edit.textChanged.connect(self.textChanged)

    def _on_browse_clicked(self) -> None:
        import os
        directory = QtWidgets.QFileDialog.getExistingDirectory(self, "Select Directory", os.getcwd())
        if directory:
            self._line_edit.setText(directory)
    
    def setText(self, text: str) -> None:
        self._line_edit.setText(text)
        
    def text(self) -> str:
        return self._line_edit.text()
