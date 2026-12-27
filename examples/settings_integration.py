"""Two independent forms sharing one application theme. Settings stay in memory."""

from __future__ import annotations

import sys

from PyQt6 import QtGui, QtWidgets

from pyqt_widget_kit import (
    ConfirmButton, DirectoryLineEdit, FileLineEdit, IconButton, OnOffButton,
    RegexLineEdit, SearchableComboBox, apply_theme, resource_path, restore_theme, value_adapter,
)


def theme_actions(app: QtWidgets.QApplication) -> QtGui.QActionGroup:
    group = QtGui.QActionGroup(app)
    for mode in ("system", "light", "dark"):
        action = group.addAction(mode.title())
        action.setData(mode)
        action.setCheckable(True)
        action.setChecked(mode == "system")
    group.triggered.connect(lambda action: apply_theme(app, action.data(), density="native"))
    return group


def settings_window(name: str, themes: QtGui.QActionGroup) -> QtWidgets.QWidget:
    window = QtWidgets.QWidget()
    window.setWindowTitle(f"Archive settings - {name}")
    layout = QtWidgets.QVBoxLayout(window)
    layout.setContentsMargins(18, 16, 18, 16)
    layout.setSpacing(12)

    header = QtWidgets.QHBoxLayout()
    header.addWidget(QtWidgets.QLabel(f"<b>{name}</b>"))
    header.addStretch()
    theme = QtWidgets.QPushButton("Theme")
    menu = QtWidgets.QMenu(theme)
    menu.addActions(themes.actions())
    theme.setMenu(menu)
    header.addWidget(theme)
    layout.addLayout(header)

    archive = FileLineEdit(mode="save", validation="external", confirm_overwrite=False, max_history=10)
    archive.lineEdit().setPlaceholderText("Choose an existing or new database")
    archive.browseButton().setAccessibleName("Browse for database")
    archive.clearButton().setAccessibleName("Clear database path")
    model = FileLineEdit(mode="open", validation="external")
    registry = FileLineEdit(mode="open", validation="external")
    cache = DirectoryLineEdit(editable=True)
    ocr = OnOffButton(text="Recognize text in images")
    paths = QtWidgets.QWidget()
    form = QtWidgets.QFormLayout(paths)
    form.setContentsMargins(0, 0, 0, 0)
    for label, field in (("Database", archive), ("Local model", model), ("Registry", registry), ("Cache", cache)):
        field.lineEdit().setAccessibleName(label)
        form.addRow(label, field)
    layout.addWidget(paths)
    layout.addWidget(ocr)

    collapse = IconButton(resource_path("svg/chevron-up.svg"), "Hide paths", symbolic=True, variant="flat")
    header.addWidget(collapse)

    def toggle_paths() -> None:
        show = paths.isHidden()
        paths.setVisible(show)
        collapse.setIconSource(resource_path("svg/chevron-up.svg" if show else "svg/chevron-down.svg"))
        collapse.setToolTip("Hide paths" if show else "Show paths")
        collapse.setAccessibleName(collapse.toolTip())

    collapse.clicked.connect(toggle_paths)

    issuer = SearchableComboBox(selection_only=True, empty_index=0)
    issuer.setAccessibleName("Default issuer")
    issuer.addItem("All issuers", None)
    issuer.addItem("Cabinet Lenoir", 42)
    issuer.addItem("North Bank", 0)
    search = RegexLineEdit(clear_button=True)
    search.setRegexEnabled(False)
    search.setCaseSensitivity(False)
    search.setPlaceholderText("Filter sample documents")
    search.lineEdit().setAccessibleName("Search")
    search.setMaximumWidth(280)
    filters = QtWidgets.QHBoxLayout()
    filters.addWidget(issuer)
    filters.addWidget(search, 1)
    layout.addLayout(filters)
    results = QtWidgets.QListWidget()
    layout.addWidget(results, 1)
    counter = QtWidgets.QLabel()
    layout.addWidget(counter)

    documents = [(42, "Invoice.pdf"), (42, "Contract.pdf"), (0, "Statement.pdf")]
    searches = 0

    def refresh(*, count: bool = True) -> None:
        nonlocal searches
        if count:
            searches += 1
        results.clear()
        selected = issuer.currentData()
        pattern = search.compiledRegex()
        if search.isValid():
            for issuer_id, filename in documents:
                if selected is None or issuer_id == selected:
                    if pattern is None or pattern.search(filename):
                        results.addItem(filename)
            summary = "1 match" if results.count() == 1 else f"{results.count()} matches"
        else:
            summary = "Invalid expression"
        counter.setText(f"{summary}   /   Searches run: {searches}")

    search.filterChanged.connect(refresh)
    issuer.selectionCommitted.connect(lambda index: refresh())

    fields = {key: value_adapter(field) for key, field in (
        ("database", archive), ("model", model), ("registry", registry), ("cache", cache), ("ocr", ocr),
    )}
    fields["issuer"] = value_adapter(issuer, role="data")
    saved = dict(database=f"{name.lower()}.sqlite3", model="model.joblib", registry="registry.db",
                 cache="thumbnails", ocr=True, issuer=None)
    status = QtWidgets.QLabel()
    footer = QtWidgets.QHBoxLayout()
    footer.addWidget(status, 1)
    cancel = QtWidgets.QPushButton("Cancel")
    save = ConfirmButton("Save")
    footer.addWidget(cancel)
    footer.addWidget(save)
    layout.addLayout(footer)

    def values() -> dict:
        return {key: field.read() for key, field in fields.items()}

    def update_status() -> None:
        dirty = values() != saved
        status.setText("Unsaved changes" if dirty else "In memory only")
        save.setEnabled(dirty)
        cancel.setEnabled(dirty)

    def reset() -> None:
        for key, field in fields.items():
            field.write(saved[key], notify=False)
        update_status()
        refresh(count=False)

    def commit() -> None:
        if not archive.text().strip():
            if paths.isHidden():
                toggle_paths()
            archive.setForcedInvalid(True, "Enter a database path.")
            archive.setFocus()
            status.setText("Enter a database path")
            return
        saved.update(values())
        archive.record_history()
        update_status()

    for field in fields.values():
        field.changed.connect(update_status)
    cancel.clicked.connect(reset)
    save.clicked.connect(commit)
    reset()
    window.resize(470, 440)
    return window


def main() -> int:
    app = QtWidgets.QApplication(sys.argv)
    app.setStyle("Fusion")
    apply_theme(app, "system", density="native")
    themes = theme_actions(app)
    windows = [settings_window(name, themes) for name in ("Home", "Work")]
    screen = app.primaryScreen().availableGeometry()
    for i, window in enumerate(windows):
        window.resize(min(window.width(), screen.width() // 2 - 20), window.height())
        x = screen.center().x() + (10 if i else -10 - window.width())
        window.move(x, screen.center().y() - window.height() // 2)
        window.show()
    try:
        return app.exec()
    finally:
        restore_theme(app)


if __name__ == "__main__":
    sys.exit(main())
