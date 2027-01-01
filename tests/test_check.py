"""Downstream code is inspected as source, without importing or executing it."""

import subprocess
import sys
from pathlib import Path

import pytest

from pyqt_widget_kit.check import main


def test_module_checks_directories_and_files_once(tmp_path):
    nested = tmp_path / "forms"
    nested.mkdir()
    bad = nested / "main.py"
    bad.write_text(
        "from PyQt6.QtWidgets import QPushButton as Action, QWidget\n"
        "Action().setStyleSheet('color: #0aB;')\n"
        "raise RuntimeError('must never run')\n",
        encoding="utf-8",
    )
    (tmp_path / "ignore.txt").write_text("QLabel('#abc')", encoding="utf-8")
    result = subprocess.run(
        [sys.executable, "-m", "pyqt_widget_kit.check", str(tmp_path), str(bad)],
        cwd=Path(__file__).resolve().parents[1] / "src",
        capture_output=True, text=True,
    )
    assert result.returncode == 1 and not result.stderr
    first, second, third = result.stdout.splitlines()
    assert first.startswith(f"{bad}:1: ") and "pyqt_widget_kit.Button" in first and "QPushButton" in first
    assert second.startswith(f"{bad}:2: ") and "setStyleSheet" in second
    assert third.startswith(f"{bad}:2: ") and "#0aB" in third and "theme_tokens()" in third


@pytest.mark.parametrize("name", [
    "Label", "LineEdit", "TextEdit", "PlainTextEdit", "SpinBox", "DoubleSpinBox", "ComboBox",
    "VBoxLayout", "HBoxLayout", "GridLayout", "FormLayout",
])
def test_qt_replacements_for_aliased_module_attributes(tmp_path, capsys, name):
    path = tmp_path / "form.py"
    path.write_text(f"from PyQt6 import QtWidgets as W\nfactory = W.Q{name}", encoding="utf-8")
    assert main([str(path)]) == 1
    assert f"{path}:2: use pyqt_widget_kit.{name} " in capsys.readouterr().out


@pytest.mark.parametrize("source", [
    "import PyQt6 as qt\nqt.QtWidgets.QPushButton()",
    "import PyQt6.QtWidgets as widgets\nwidgets.QLabel()",
    "import PyQt6.QtWidgets\nPyQt6.QtWidgets.QLineEdit()",
    "from PyQt6.QtWidgets import *",
    "import pyqt_widget_kit.styles",
    "from pyqt_widget_kit.controls.buttons import Button",
    "from pyqt_widget_kit import composite as widgets",
    "import pyqt_widget_kit as kit\nkit.layouts.HBoxLayout()",
    "pyqt_widget_kit.design.design_metrics()",
    "from pyqt_widget_kit.theme import apply_theme",
])
def test_module_access_errors(tmp_path, capsys, source):
    path = tmp_path / "form.py"
    path.write_text(source, encoding="utf-8")
    assert main([str(path)]) == 1
    assert capsys.readouterr().out.startswith(f"{path}:{len(source.splitlines())}: ")


def test_root_api_and_intentional_exceptions_are_allowed(tmp_path, capsys):
    path = tmp_path / "form.py"
    path.write_text(
        "from PyQt6 import QtWidgets\n"
        "from pyqt_widget_kit import Button, icons, theme_tokens\n"
        "import pyqt_widget_kit as kit\n"
        "app = QtWidgets.QApplication([])\n"
        "kit.apply_theme(app, theme='system')\n"
        "Button('Go').setIcon(icons.play())\n"
        "icon = kit.icons.play()\n"
        "assert 'icons' in kit.__all__\n"
        "color = kit.theme_tokens().accent\n"
        "other.QLabel('#feedback')  # #abc\n"
        "from PyQt6.QtWidgets import QLabel  # kit: allow-raw for custom painting\n"
        "QtWidgets.QPushButton().setStyleSheet('color: #113355')  # kit: allow-raw\n"
        "from pyqt_widget_kit.styles import style_role  # kit: allow-raw\n",
        encoding="utf-8",
    )
    assert main([str(path)]) == 0
    assert not capsys.readouterr().out


def test_local_aliases_do_not_leak_between_functions(tmp_path, capsys):
    path = tmp_path / "form.py"
    path.write_text(
        "import pyqt_widget_kit as ui\n"
        "def local():\n"
        "    import PyQt6.QtWidgets as ui\n"
        "    return ui.QLabel()\n"
        "def other(ui):\n"
        "    return ui.controls.Button()\n"
        "button = ui.controls.Button()\n",
        encoding="utf-8",
    )
    assert main([str(path)]) == 1
    first, second = capsys.readouterr().out.splitlines()
    assert first.startswith(f"{path}:4: ") and "QLabel" in first
    assert second.startswith(f"{path}:7: ") and "pyqt_widget_kit.controls" in second


def test_only_inline_comments_suppress_diagnostics(tmp_path, capsys):
    path = tmp_path / "form.py"
    path.write_text(
        "# kit: allow-raw\n"
        "message = '#F03A kit: allow-raw'\n"
        'sheet = """QWidget {\n'
        '    color: #ab42FE01;\n'
        '}"""\n'
        "widget.setStyleSheet('kit: allow-raw')\n",
        encoding="utf-8",
    )
    assert main([str(path)]) == 1
    issues = capsys.readouterr().out.splitlines()
    assert len(issues) == 3
    for issue, line in zip(issues, (2, 4, 6)):
        assert issue.startswith(f"{path}:{line}: ")


def test_bad_input_fails_without_losing_other_findings(tmp_path, capsys):
    missing, invalid = tmp_path / "missing.py", tmp_path / "invalid.py"
    invalid.write_text("if True:\n    x = )", encoding="utf-8")
    assert main([str(missing), str(invalid)]) == 1
    output = capsys.readouterr().out
    assert f"{missing}:1: " in output and f"{invalid}:2: " in output
