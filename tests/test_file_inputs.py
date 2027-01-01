from __future__ import annotations

import os
from pathlib import Path
from unittest.mock import Mock

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6 import QtCore, QtGui, QtWidgets
from PyQt6.QtCore import Qt
from PyQt6.QtTest import QSignalSpy, QTest

from pyqt_widget_kit import DirectoryLineEdit, FileLineEdit


@pytest.fixture(scope="module")
def qapp() -> QtWidgets.QApplication:
    app = QtWidgets.QApplication.instance()
    if app is None:
        app = QtWidgets.QApplication([])
    return app


def test_directory_line_edit_tracks_line_edit_focus(
    qapp: QtWidgets.QApplication,
) -> None:
    widget = DirectoryLineEdit()

    assert widget.property("focused") is False

    qapp.sendEvent(widget.lineEdit(), QtGui.QFocusEvent(QtGui.QFocusEvent.Type.FocusIn))
    assert widget.property("focused") is True

    qapp.sendEvent(widget.lineEdit(), QtGui.QFocusEvent(QtGui.QFocusEvent.Type.FocusOut))
    assert widget.property("focused") is False

    widget.close()
    widget.deleteLater()


def test_external_validation_never_checks_the_supplied_path(qapp, monkeypatch):
    # Resource icons may be loaded from disk. No call should target the supplied share.
    probes = []
    for method in ("is_file", "is_dir", "exists", "stat"):
        original = getattr(Path, method)

        def watch(path, *args, _check=original, **kwargs):
            if "offline-share" in str(path):
                probes.append(path)
                return False
            return _check(path, *args, **kwargs)

        monkeypatch.setattr(Path, method, watch)

    root = "//offline-share/archive/"
    field = FileLineEdit(text=root + "old.db", validation="external", extensions="db")
    field.show()
    try:
        editor = field.lineEdit()
        editor.setFocus()
        qapp.processEvents()
        QTest.keyClicks(editor, "x")
        QTest.qWait(240)
        assert field.isValid()
        # Only use a virtual clipboard so a native Windows run preserves user data.
        if qapp.platformName() == "offscreen":
            qapp.clipboard().setText(root + "pasted.txt")
            editor.selectAll()
            editor.paste()
            assert field.text() == root + "pasted.txt"
        field.clearButton().setFocus()
        qapp.processEvents()
        assert field.isValid()

        url = QtCore.QUrl.fromLocalFile(root + "missing.db")
        for urls, expected in (([url], True), ([url, url], False), ([QtCore.QUrl("https://example.org/a")], False)):
            mime = QtCore.QMimeData()
            mime.setUrls(urls)
            args = (Qt.DropAction.CopyAction, mime, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
            drag = QtGui.QDragEnterEvent(QtCore.QPoint(2, 2), *args)
            field.dragEnterEvent(drag)
            drop = QtGui.QDropEvent(QtCore.QPointF(2, 2), *args)
            field.dropEvent(drop)
            assert drag.isAccepted() == drop.isAccepted() == expected
            assert field.text() == url.toLocalFile()
        field.setMode("save")
        new_db = root + "missing-parent/new.db"
        field.setText(new_db)
        assert field.isValid() and field.text() == new_db
        assert probes == []
    finally:
        field.close()


@pytest.mark.parametrize("create", [
    lambda: FileLineEdit(validation="external"),
    lambda: DirectoryLineEdit(editable=True),
])
def test_host_errors_survive_same_path_and_clear_once_on_change(qapp, create):
    field = create()
    editor = field.lineEdit()
    field.setText("unchanged")
    changes = QSignalSpy(field.textChanged)
    validity = QSignalSpy(field.validityChanged)
    field.setForcedInvalid(True, reason="Read error")
    field.setForcedInvalid(True, reason="Offline")
    field.setText(field.text())
    assert not field.isValid() and field.property("invalid")
    assert editor.toolTip() == editor.accessibleDescription() == "Offline"
    assert not field._error.isHidden()
    assert len(changes) == 0 and list(validity) == [[False]]

    QTest.keyClicks(editor, "x")
    assert field.isValid() and not field.property("invalid")
    assert editor.toolTip() == "unchangedx" and not editor.accessibleDescription()
    assert field._error.isHidden()
    field.setForcedInvalid()
    field.setForcedInvalid(False)
    assert list(validity) == [[False], [True], [False], [True]]
    assert list(changes) == [["unchangedx"]]


@pytest.mark.parametrize("mode, confirm", [("open", False), ("save", True), ("save", False)])
def test_dialog_options_cancel_and_selection(qapp, monkeypatch, tmp_path, mode, confirm):
    selected = tmp_path / "missing-parent" / "new.db"
    dialog = Mock(side_effect=[("", ""), (str(selected), "")])
    method = "getOpenFileName" if mode == "open" else "getSaveFileName"
    monkeypatch.setattr(QtWidgets.QFileDialog, method, dialog)
    field = FileLineEdit(text="old.db", mode=mode, validation="external", confirm_overwrite=confirm)
    field.setForcedInvalid(True, reason="Offline")
    changed = QSignalSpy(field.textChanged)
    validity = QSignalSpy(field.validityChanged)
    field.browseButton().click()
    assert field.text() == "old.db" and len(changed) == len(validity) == 0
    assert not field.isValid()
    options = dialog.call_args.kwargs.get("options", QtWidgets.QFileDialog.Option(0))
    assert bool(options & QtWidgets.QFileDialog.Option.DontConfirmOverwrite) == (mode == "save" and not confirm)
    field.browse()
    assert list(changed) == [[str(selected)]] and list(validity) == [[True]]
    assert not selected.parent.exists()
    field.clearButton().click()
    assert field.text() == ""


def test_directory_defaults_and_browse(qapp, monkeypatch):
    field = DirectoryLineEdit(text="original")
    assert field.lineEdit().isReadOnly()
    changed = QSignalSpy(field.textChanged)
    monkeypatch.setattr(QtWidgets.QFileDialog, "getExistingDirectory", Mock(side_effect=["", "chosen"]))
    field.browseButton().click()
    assert field.text() == "original" and not changed
    field.browse()
    field.clearButton().click()
    assert list(changed) == [["chosen"], [""]]
    with pytest.raises(ValueError, match="validation"):
        FileLineEdit(validation="invalid")


@pytest.mark.parametrize("create", [
    lambda **kwargs: FileLineEdit(validation="external", **kwargs),
    lambda **kwargs: DirectoryLineEdit(editable=True, **kwargs),
])
def test_history_is_local_bounded_and_keeps_current_value(qapp, create):
    field = create(text="Draft", max_history=2)
    other = create(max_history=2)
    changes = QSignalSpy(field.textChanged)
    field.set_history(["", " Older ", "older", "second", "third"])
    assert field.history() == ["Older", "second"]
    QTest.keyClick(field.lineEdit(), Qt.Key.Key_Return)
    assert field.lineEdit().completer().model().stringList() == ["Draft", "Older"]
    field.record_history()
    assert field.history() == ["Draft", "Older"]
    assert field.text() == "Draft" and not changes and other.history() == []
    disabled = create(text="Draft")
    disabled.set_history(["old"])
    disabled.record_history()
    assert disabled.history() == [] and disabled.lineEdit().completer() is None
