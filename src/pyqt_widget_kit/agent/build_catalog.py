"""Regenerate catalog.json with python -m pyqt_widget_kit.agent.build_catalog."""

from __future__ import annotations

import inspect
import json
from collections.abc import Callable
from enum import Enum
from pathlib import Path
from types import NoneType, UnionType
from typing import Literal, Union, get_args, get_origin, get_type_hints, is_typeddict

from PyQt6.QtCore import pyqtSignal

import pyqt_widget_kit as kit


# Include common form signals without tying the catalog to a specific Qt release.
_QT_SIGNALS = {
    "activated", "clicked", "currentIndexChanged", "currentTextChanged", "editingFinished",
    "selectionChanged", "textChanged", "textEdited", "toggled", "valueChanged",
}


def _signals(cls: type) -> list[str]:
    """Include signals inherited from kit base classes without constructing a widget."""
    return sorted({
        name
        for base in cls.__mro__
        for name, member in vars(base).items()
        if isinstance(member, pyqtSignal) and not name.startswith("_")
        and (base.__module__.startswith("pyqt_widget_kit.") or name in _QT_SIGNALS)
    })


def _signature(symbol: object) -> str:
    """Render deferred annotations and enum defaults as ordinary Python syntax."""
    signature = inspect.signature(symbol)
    text = str(signature)
    for parameter in signature.parameters.values():
        annotation = parameter.annotation
        if isinstance(annotation, str):
            text = text.replace(f": {annotation!r}", f": {annotation}")
        default = parameter.default
        if isinstance(default, Enum):
            enum = annotation if isinstance(annotation, str) else type(default).__qualname__
            text = text.replace(repr(default), f"{enum}.{default.name}")
    result = signature.return_annotation
    if isinstance(result, str):
        text = text.replace(f" -> {result!r}", f" -> {result}")
    return text


def _type_name(annotation: object) -> str:
    """Keep union spelling consistent across Python releases and use root names."""
    origin = get_origin(annotation)
    if origin in (Union, UnionType):
        return " | ".join(map(_type_name, get_args(annotation)))
    if origin is Callable:
        arguments, result = get_args(annotation)
        return f"Callable[[{', '.join(map(_type_name, arguments))}], {_type_name(result)}]"
    if annotation is NoneType:
        return "None"
    if inspect.isclass(annotation) and annotation.__module__.startswith("pyqt_widget_kit."):
        return annotation.__name__
    return inspect.formatannotation(annotation)


def _describe(symbol: object) -> dict[str, object]:
    # Avoid inherited Qt docs, built-in container docs and generic typing signatures.
    result: dict[str, object] = {"docstring": "", "signature": None, "signals": []}
    if inspect.isclass(symbol) or inspect.isfunction(symbol) or inspect.ismodule(symbol):
        result["docstring"] = inspect.cleandoc(symbol.__doc__ or "")
    if get_origin(symbol) is Literal:
        result["choices"] = list(get_args(symbol))
    elif get_origin(symbol) is not None:
        result["type"] = _type_name(symbol)
    elif is_typeddict(symbol):
        result["fields"] = {key: _type_name(value) for key, value in get_type_hints(symbol).items()}
    elif inspect.isclass(symbol) or inspect.isfunction(symbol):
        result["signature"] = _signature(symbol)
        if inspect.isclass(symbol):
            result["signals"] = _signals(symbol)
    return result


def build_catalog() -> dict[str, object]:
    """Read the root API and return its JSON representation without starting Qt."""
    notes = {
        name: {"group": group, **details}
        for group, members in kit.API_GROUPS.items()
        for name, details in members.items()
    }
    return {
        "themes": list(kit.THEMES),
        "densities": list(kit.DENSITIES),
        "accents": list(kit.ACCENTS),
        "default_accent": kit.DEFAULT_ACCENT,
        "icons": list(kit.icons.names()),
        "icon_signature": _signature(kit.icons.folder),
        "symbols": {
            name: {**notes[name], **_describe(getattr(kit, name))}
            for name in kit.__all__
        },
    }


if __name__ == "__main__":
    catalog = json.dumps(build_catalog(), indent=2, ensure_ascii=False)
    Path(__file__).with_name("catalog.json").write_text(catalog + "\n", encoding="utf-8", newline="\n")
