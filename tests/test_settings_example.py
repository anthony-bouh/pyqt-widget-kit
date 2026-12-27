"""Exercise the runnable example with the same public APIs available to a host."""

import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6 import QtCore, QtWidgets

from pyqt_widget_kit import FileLineEdit, RegexLineEdit, SearchableComboBox, restore_theme


def test_independent_settings_and_live_search(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "examples"))
    from settings_integration import settings_window, theme_actions

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    themes = theme_actions(app)
    home, work = (settings_window(name, themes) for name in ("Home", "Work"))
    try:
        home.show()
        work.show()
        app.processEvents()
        buttons = {button.text(): button for button in home.findChildren(QtWidgets.QPushButton)}
        archive = home.findChild(FileLineEdit)
        archive.clearButton().click()
        buttons["Save"].click()
        assert not archive.isValid()
        archive.setText("new.sqlite3")
        buttons["Save"].click()
        assert archive.history() == ["new.sqlite3"]
        archive.setText("discard.sqlite3")
        buttons["Cancel"].click()
        assert archive.text() == "new.sqlite3" and not buttons["Save"].isEnabled()
        assert work.findChild(FileLineEdit).text() == "work.sqlite3"

        issuer = home.findChild(SearchableComboBox)
        search = home.findChild(RegexLineEdit)
        results = home.findChild(QtWidgets.QListWidget)
        counter = next(label for label in home.findChildren(QtWidgets.QLabel) if "Searches run" in label.text())
        issuer.setCurrentIndex(1)
        assert counter.text().endswith("Searches run: 0")
        search.setText("invoice")
        assert results.count() == 1
        search.clearButton().click()
        assert results.count() == 2
        buttons["Cancel"].click()
        assert issuer.currentData() is None and results.count() == 3
        assert counter.text().endswith("Searches run: 2")

        for action in themes.actions():
            action.trigger()
            app.processEvents()
            assert home.palette().base() == work.palette().base() == app.palette().base()
    finally:
        for window in (home, work):
            window.close()
            window.deleteLater()
        themes.deleteLater()
        app.sendPostedEvents(None, QtCore.QEvent.Type.DeferredDelete)
        restore_theme(app)
