"""Supported visual roles for kit controls and typography."""

from typing import Literal, get_args

from PyQt6 import QtCore, QtWidgets

ButtonVariant = Literal["default", "primary", "danger", "flat", "subtle"]
LabelVariant = Literal["default", "title", "section", "caption", "error"]


def _set_button_variant(button: QtWidgets.QPushButton, variant: ButtonVariant) -> None:
    """Configure a button's role before Qt polishes the widget."""
    if variant not in get_args(ButtonVariant):
        raise ValueError(f"Unknown button variant {variant!r}")
    button.setProperty("variant", variant)
    if variant == "flat":
        button.setFlat(True)
        button.setAttribute(QtCore.Qt.WidgetAttribute.WA_Hover)


def _set_label_variant(label: QtWidgets.QLabel, variant: LabelVariant) -> None:
    """Validate the label role used by the typography and stylesheet rules."""
    if variant not in get_args(LabelVariant):
        raise ValueError(f"Unknown label variant {variant!r}")
    label.setProperty("variant", variant)
