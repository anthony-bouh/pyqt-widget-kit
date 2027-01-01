"""Check downstream UI code with python -m pyqt_widget_kit.check <paths...>."""

from __future__ import annotations

import argparse
import ast
import io
import re
import tokenize
from pathlib import Path

_KIT = "pyqt_widget_kit"
_WIDGETS = "PyQt6.QtWidgets"
_REPLACEMENTS = {
    "QPushButton": "Button", "QLabel": "Label", "QLineEdit": "LineEdit",
    "QTextEdit": "TextEdit", "QPlainTextEdit": "PlainTextEdit", "QSpinBox": "SpinBox",
    "QDoubleSpinBox": "DoubleSpinBox", "QComboBox": "ComboBox", "QVBoxLayout": "VBoxLayout",
    "QHBoxLayout": "HBoxLayout", "QGridLayout": "GridLayout", "QFormLayout": "FormLayout",
}
_INTERNAL = {
    "agent", "check", "composite", "controls", "design", "gallery", "layouts",
    "resources", "styles", "theme", "values",
}
_HEX = re.compile(r"#[0-9a-fA-F]{3,8}(?!\w)")


class _Checker(ast.NodeVisitor):
    def __init__(self, source: str) -> None:
        # A string containing the opt-out text must not suppress a diagnostic.
        self.allowed = {
            token.start[0] for token in tokenize.generate_tokens(io.StringIO(source).readline)
            if token.type == tokenize.COMMENT and "kit: allow-raw" in token.string
        }
        self.aliases = {"QtWidgets": _WIDGETS}
        self.issues: list[tuple[int, str]] = []

    def _report(self, line: int, message: str) -> None:
        if line not in self.allowed:
            self.issues.append((line, message))

    def _submodule(self, line: int, name: str) -> None:
        self._report(line, f"import from the {_KIT} root instead of {name}")

    def _member(self, line: int, module: str, name: str) -> None:
        if module == _WIDGETS and name in _REPLACEMENTS:
            self._report(line, f"use {_KIT}.{_REPLACEMENTS[name]} instead of {_WIDGETS}.{name}")
        elif module == _KIT and (name in _INTERNAL or name.startswith("_") and not name.startswith("__")):
            self._submodule(line, f"{_KIT}.{name}")

    def visit_Import(self, node: ast.Import) -> None:
        for alias in node.names:
            if alias.name.startswith(_KIT + "."):
                self._submodule(alias.lineno, alias.name)
            else:
                module, _, name = alias.name.rpartition(".")
                self._member(alias.lineno, module, name)
            if alias.asname:
                self.aliases[alias.asname] = alias.name
            else:
                root = alias.name.split(".")[0]
                self.aliases[root] = root

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        module = "." * node.level + (node.module or "")
        if module.startswith(_KIT + "."):
            self._submodule(node.lineno, module)
        for alias in node.names:
            if module == _WIDGETS and alias.name == "*":
                self._report(alias.lineno, f"import wrapped controls and layouts from {_KIT} instead of {_WIDGETS}.*")
            self._member(alias.lineno, module, alias.name)
            self.aliases[alias.asname or alias.name] = f"{module}.{alias.name}"

    def _visit_scope(self, node: ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef) -> None:
        # A local import cannot change what an alias means in the enclosing scope.
        enclosing = self.aliases
        self.aliases = enclosing.copy()
        self.generic_visit(node)
        self.aliases = enclosing

    visit_FunctionDef = visit_AsyncFunctionDef = visit_ClassDef = _visit_scope

    def visit_arg(self, node: ast.arg) -> None:
        self.generic_visit(node)
        self.aliases[node.arg] = ""

    def _qualified(self, node: ast.expr) -> str:
        if isinstance(node, ast.Name):
            return self.aliases.get(node.id, node.id)
        if isinstance(node, ast.Attribute):
            return f"{self._qualified(node.value)}.{node.attr}"
        return ""

    def visit_Attribute(self, node: ast.Attribute) -> None:
        self._member(node.end_lineno, self._qualified(node.value), node.attr)
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> None:
        if isinstance(node.func, ast.Attribute) and node.func.attr == "setStyleSheet":
            self._report(node.func.end_lineno, "use apply_theme(..., extra_qss=...) instead of .setStyleSheet()")
        self.generic_visit(node)

    def visit_Constant(self, node: ast.Constant) -> None:
        if isinstance(node.value, str):
            for offset, text in enumerate(node.value.split("\n")):
                if match := _HEX.search(text):
                    line = min(node.lineno + offset, node.end_lineno)
                    self._report(line, f"use theme_tokens() instead of hard-coded color {match.group()}")


def _check_file(path: Path) -> list[tuple[int, str]]:
    try:
        with tokenize.open(path) as stream:
            source = stream.read()
        tree = ast.parse(source, filename=str(path))
        checker = _Checker(source)
        checker.visit(tree)
        return sorted(checker.issues)
    except SyntaxError as exc:
        return [(exc.lineno or 1, exc.msg)]
    except (OSError, UnicodeError) as exc:
        return [(1, str(exc))]


def main(argv: list[str] | None = None) -> int:
    """Check Python files or directories recursively. Return 1 for any violation."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="+", type=Path)
    args = parser.parse_args(argv)
    files = set()
    for path in args.paths:
        if path.is_dir():
            files.update(p for p in path.rglob("*") if p.suffix in {".py", ".pyw"} and p.is_file())
        else:
            files.add(path)
    failed = False
    for path in sorted(files):
        for line, message in _check_file(path):
            print(f"{path}:{line}: {message}")
            failed = True
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
