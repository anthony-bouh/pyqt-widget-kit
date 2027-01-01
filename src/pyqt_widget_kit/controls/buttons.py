from __future__ import annotations

from pathlib import Path
from typing import Literal

from PyQt6 import QtCore, QtGui, QtWidgets
from PyQt6.QtCore import QEvent, QSize
from PyQt6.QtGui import QIcon

from .._options import _check_flags, _check_size
from ..design.colors import _error_color
from ..design.density import _density, _icon_size, design_metrics
from ..design.metrics import DEFAULT_ICON_BUTTON_SIZE, ICON_INSET, NATIVE_SWITCH_HEIGHT
from ..design.variants import ButtonVariant, _set_button_variant
from .._resources import _source_icon, _tinted_pixmap
from .inputs import _TextWidget


class _SymbolicIconEngine(QtGui.QIconEngine):
    """Render a monochrome SVG at the requested scale using the current palette."""

    def __init__(
        self, source: QIcon, palette: QtGui.QPalette, *, destructive: bool, checked_fill: bool, flat: bool,
    ) -> None:
        super().__init__()
        self.source = source
        self.palette = palette
        self.destructive = destructive
        self.checked_fill = checked_fill
        self.flat = flat

    def clone(self) -> _SymbolicIconEngine:
        return _SymbolicIconEngine(
            self.source, self.palette, destructive=self.destructive, checked_fill=self.checked_fill, flat=self.flat,
        )

    def paint(self, painter: QtGui.QPainter, rect: QtCore.QRect, mode: QIcon.Mode, state: QIcon.State) -> None:
        size = rect.size() * painter.device().devicePixelRatioF()
        painter.drawPixmap(rect, self.pixmap(size, mode, state))

    def pixmap(self, size: QSize, mode: QIcon.Mode, state: QIcon.State) -> QtGui.QPixmap:
        group = QtGui.QPalette.ColorGroup
        disabled = mode == QIcon.Mode.Disabled
        color = self.palette.color(group.Disabled if disabled else group.Active, QtGui.QPalette.ColorRole.ButtonText)
        if not disabled:
            if state == QIcon.State.On and (self.flat or (self.checked_fill and design_metrics() is not None)):
                color = self.palette.highlightedText().color()
            elif self.destructive:
                color = QtGui.QColor(_error_color(self.palette))

        return _tinted_pixmap(self.source, size, color, mode, state)


ButtonSize = int | None | Literal["auto"]
SwitchSize = int | None | Literal["control"]


class Button(_TextWidget, QtWidgets.QPushButton):
    """Standard Qt push button with optional emphasis from the kit theme."""

    def __init__(
        self, text: str = "", parent: QtWidgets.QWidget | None = None, *,
        icon: QIcon | None = None, variant: ButtonVariant = "default",
    ) -> None:
        super().__init__(text, parent)
        if icon is not None:
            self.setIcon(icon)
        _set_button_variant(self, variant)


class IconButton(_TextWidget, QtWidgets.QPushButton):
    """Use symbolic=True to tint a custom icon and variant="flat" for borderless actions."""

    _destructive = False
    _checked_fill = False

    def __init__(
        self, icon: str | Path | QIcon, parent: QtWidgets.QWidget | None = None, *,
        tooltip: str = "", text: str = "", button_size: ButtonSize = "auto",
        icon_size: int | None = None, symbolic: bool | None = None, variant: ButtonVariant = "default",
    ) -> None:
        if button_size != "auto":
            _check_size("button_size", button_size)
        _check_size("icon_size", icon_size)
        if symbolic is not None:
            _check_flags(symbolic=symbolic)
        super().__init__(text, parent)
        _set_button_variant(self, variant)
        self._icon_palette = self.palette()
        self._symbolic = symbolic
        self._flat_variant = variant == "flat"
        self.setIcon(self._button_icon(icon))
        self._button_size = button_size
        self._fixed_button = button_size is not None and not self.text()
        self._inline = False
        self._auto_icon_size = icon_size is None
        self._update_square()
        if icon_size is None:
            self._update_auto_icon_size()
        else:
            self.setIconSize(QSize(icon_size, icon_size))
        if tooltip:
            self.setToolTip(tooltip)
            self.setAccessibleName(tooltip)

    def setIconSource(self, icon: str | Path | QIcon, *, symbolic: bool | None = None) -> None:
        """Replace the artwork, retaining the current tint policy unless explicitly changed."""
        if symbolic is not None:
            _check_flags(symbolic=symbolic)
            self._symbolic = symbolic
        self.setIcon(self._button_icon(icon))

    def _button_icon(self, icon: str | Path | QIcon) -> QIcon:
        """Only kit interface SVGs are symbolic by default."""
        if isinstance(icon, QIcon):
            source = icon
            interface = destructive = False
        else:
            source = _source_icon(str(icon))
            path = Path(icon)
            interface = path.parent == Path("svg") and path.suffix == ".svg"
            destructive = interface and path.name in ("trash.svg", "diamond-exclamation.svg")
            if interface and source.isNull():
                source = _source_icon("svg/dummy.svg")
        tint = interface if self._symbolic is None else self._symbolic
        if not tint or source.isNull():
            return source
        return QIcon(_SymbolicIconEngine(
            source, self._icon_palette, destructive=self._destructive or destructive,
            checked_fill=self._checked_fill, flat=self._flat_variant,
        ))

    def paintEvent(self, event: QtGui.QPaintEvent) -> None:
        if not self._flat_variant:
            super().paintEvent(event)
            return
        # Native styles can draw a bevel on checked flat buttons. Keep Qt's label
        # rendering (including shortcuts and icon state), drawing only the fill here.
        option = QtWidgets.QStyleOptionButton()
        self.initStyleOption(option)
        palette = option.palette
        with QtGui.QPainter(self) as painter:
            painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
            painter.setPen(QtCore.Qt.PenStyle.NoPen)
            if self.isEnabled() and (self.isChecked() or self.isDown() or self.underMouse() or self.hasFocus()):
                if self.isChecked():
                    painter.setBrush(palette.highlight())
                    palette.setBrush(QtGui.QPalette.ColorRole.ButtonText, palette.highlightedText())
                else:
                    painter.setBrush(palette.mid())
                inset = 2 if self.isDown() else 0
                painter.drawRoundedRect(self.rect().adjusted(inset, inset, -inset, -inset), 4, 4)
            self.style().drawControl(QtWidgets.QStyle.ControlElement.CE_PushButtonLabel, option, painter, self)

    def sizeHint(self) -> QSize:
        if getattr(self, "_fixed_button", False):
            return self.maximumSize()
        return super().sizeHint()

    def _update_square(self) -> None:
        """Explicit dimensions and embedded actions retain their own sizing."""
        if not self._fixed_button or self._inline:
            return
        edge = self._button_size
        if edge == "auto":
            metrics = design_metrics()
            edge = metrics.height_for(self) if metrics else DEFAULT_ICON_BUTTON_SIZE
        if self.minimumSize() != QSize(edge, edge) or self.maximumSize() != QSize(edge, edge):
            self.setFixedSize(edge, edge)

    def setText(self, text: str) -> None:
        had_label = bool(self.text())
        super().setText(text)
        if had_label == bool(text) or not hasattr(self, "_button_size"):
            return
        # The stylesheet has different padding for icon-only buttons.
        self.style().unpolish(self)
        if self._fixed_button:
            self.setMinimumSize(0, 0)
            self.setMaximumSize(QtWidgets.QWIDGETSIZE_MAX, QtWidgets.QWIDGETSIZE_MAX)
        self._fixed_button = not text and self._button_size is not None
        self.style().polish(self)
        self._update_square()
        self._update_auto_icon_size()
        self.updateGeometry()

    def _update_auto_icon_size(self) -> None:
        if not getattr(self, "_auto_icon_size", False):
            return
        metrics = design_metrics()
        # Reserve space inside the hover border independently of the editor margin.
        available = min(self.width(), self.height()) - 2 * ICON_INSET
        if metrics:
            preferred = metrics.inline_icon_size if self._inline else metrics.icon_size
            if self.text():
                preferred = min(preferred, 16)
        else:
            preferred = _icon_size(self)
        edge = min(preferred, max(1, available))
        size = QSize(edge, edge)
        if self.iconSize() != size:
            self.setIconSize(size)

    def event(self, event: QEvent) -> bool:
        handled = super().event(event)
        kind = event.type()
        if kind == QEvent.Type.PaletteChange and hasattr(self, "_icon_palette"):
            # Keep the palette shared with the icon engine, without retaining the widget.
            self._icon_palette.swap(self.palette())
        elif kind in (QEvent.Type.Polish, QEvent.Type.StyleChange, QEvent.Type.FontChange):
            if getattr(self, "_fixed_button", False):
                self._update_square()
            self._update_auto_icon_size()
        elif kind == QEvent.Type.Resize:
            self._update_auto_icon_size()
        return handled


class _ActionButton(IconButton):
    """Use a square button for a standalone icon and Qt's layout for a label."""

    _label: str
    _svg: str
    _checked_fill = True

    def __init__(
        self, text: str = "", parent: QtWidgets.QWidget | None = None, *,
        tooltip: str | None = None, icon: str | Path | QIcon | None = None,
        button_size: ButtonSize = "auto", icon_size: int | None = None,
        symbolic: bool | None = None, variant: ButtonVariant = "default",
    ) -> None:
        super().__init__(
            self._svg if icon is None else icon, parent, text=text, button_size=button_size,
            icon_size=icon_size, symbolic=symbolic, variant=variant,
        )
        self._default_label = self.tr(self._label)
        self._auto_tooltip = tooltip is None
        self.setToolTip((self.text() or self._default_label) if tooltip is None else tooltip)
        self.setAccessibleName(self.text() or self.toolTip() or self._default_label)

    def setText(self, text: str) -> None:
        previous = self.text()
        old_name = previous or self.toolTip() or self._default_label
        super().setText(text)
        if self._auto_tooltip and self.toolTip() == (previous or self._default_label):
            self.setToolTip(text or self._default_label)
        if self.accessibleName() == old_name:
            self.setAccessibleName(text or self.toolTip() or self._default_label)


class AddButton(_ActionButton):
    """Add an item to a collection."""

    _label = "Add"
    _svg = "svg/plus-small.svg"


class RemoveButton(_ActionButton):
    """Remove an item from a collection without implying deletion."""

    _label = "Remove"
    _svg = "svg/minus-small.svg"


class DeleteButton(_ActionButton):
    """Indicate a destructive action. The application handles confirmation."""

    _label = "Delete"
    _svg = "svg/trash.svg"
    _destructive = True


class DuplicateButton(_ActionButton):
    """Make a copy of an item."""

    _label = "Duplicate"
    _svg = "svg/duplicate.svg"


class ClearButton(_ActionButton):
    """Clear a field or selection."""

    _label = "Clear"
    _svg = "svg/cross-small.svg"


class BrowseButton(_ActionButton):
    """Browse for a file or directory."""

    _label = "Browse"
    _svg = "svg/folder-open.svg"


class ConfirmButton(_ActionButton):
    """Accept an action or selection."""

    _label = "Confirm"
    _svg = "svg/check.svg"


class OnOffButton(_ActionButton):
    """A sliding switch with an optional label and Qt's checked-state signals.

    The track is 16 px high in native and dense modes and matches a push
    button in other modes. Use button_size="control" to always match a button
    or supply a height in logical pixels for a fixed track.
    Supplying a custom icon requests a checkable icon button instead.
    """

    _label = "Off"
    _svg = "svg/toggle-off.svg"

    def __init__(
        self, text: str = "", parent: QtWidgets.QWidget | None = None, *,
        checked: bool = False, tooltip: str | None = None, icon: str | Path | QIcon | None = None,
        button_size: SwitchSize = None, icon_size: int | None = None,
        symbolic: bool | None = None, variant: ButtonVariant = "default",
    ) -> None:
        _check_flags(checked=checked)
        self._icons = None
        self._switch_height = self._validate_height(button_size)
        size = button_size if isinstance(button_size, int) else "auto"
        super().__init__(
            text, parent, tooltip=tooltip, icon=icon, button_size=size if icon is not None else None,
            icon_size=icon_size, symbolic=symbolic, variant=variant,
        )
        if icon is None:
            self.setProperty("pyqtWidgetKitRole", "switch")
            self._icons = (self.icon(), self._button_icon("svg/toggle-on.svg"))
            self._slide = QtCore.QVariantAnimation(self)
            self._slide.setStartValue(0.0)
            self._slide.setEndValue(1.0)
            self._slide.setDuration(140)
            self._slide.setEasingCurve(QtCore.QEasingCurve.Type.InOutCubic)
            self._slide.valueChanged.connect(self.update)
            self.setSizePolicy(QtWidgets.QSizePolicy.Policy.Fixed, QtWidgets.QSizePolicy.Policy.Fixed)
            self.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
            self.setAutoDefault(False)
        self.setCheckable(True)
        self.toggled.connect(self._sync_state)
        self.setChecked(checked)

    @staticmethod
    def _validate_height(height: SwitchSize) -> SwitchSize:
        if height != "control":
            _check_size("Switch height", height)
        return height

    def setSwitchHeight(self, height: SwitchSize) -> None:
        """Set a pixel height or "control". None restores the density default."""
        if self._icons is not None and height != self._switch_height:
            self._switch_height = self._validate_height(height)
            self.updateGeometry()
            self.update()

    def _track_height(self, control_height: int) -> int:
        if self._switch_height == "control":
            return control_height
        if self._switch_height is not None:
            return self._switch_height
        if not self._auto_icon_size:
            return self.iconSize().height()
        if _density() == "native":
            return NATIVE_SWITCH_HEIGHT
        metrics = design_metrics()
        if metrics is not None and metrics.switch_height is not None:
            return metrics.switch_height
        return control_height

    def _track_size(self, control_height: int) -> QSize:
        height = max(1, self._track_height(control_height))
        return QSize(round(height * 36 / 16), height)

    def sizeHint(self) -> QSize:
        if self._icons is None:
            return super().sizeHint()
        # Measure a text button even for a standalone switch. Qt otherwise
        # sizes an icon-only button from its icon, ignoring the font height.
        label = self.fontMetrics().size(QtCore.Qt.TextFlag.TextShowMnemonic, self.text() or "X")
        metrics = design_metrics()
        if metrics:
            height = metrics.height_for(self)
        else:
            option = QtWidgets.QStyleOptionButton()
            option.initFrom(self)
            option.text = self.text() or "X"
            height = self.style().sizeFromContents(
                QtWidgets.QStyle.ContentsType.CT_PushButton, option, label, self,
            ).height()
        size = self._track_size(height)
        if self.text():
            size.setWidth(size.width() + self._label_gap() + label.width())
            size.setHeight(max(size.height(), label.height()))
        return size

    def minimumSizeHint(self) -> QSize:
        return self.sizeHint() if self._icons is not None else super().minimumSizeHint()

    def _label_gap(self) -> int:
        metrics = design_metrics()
        if metrics:
            return metrics.inner_spacing
        return max(0, self.style().pixelMetric(QtWidgets.QStyle.PixelMetric.PM_CheckBoxLabelSpacing, None, self))

    def paintEvent(self, event) -> None:
        if self._icons is None:
            super().paintEvent(event)
            return
        track = self._track_size(self.height())
        direction = self.layoutDirection()
        area = QtCore.QRect(0, (self.height() - track.height()) // 2, track.width(), track.height())
        if not self.text():
            area.moveCenter(self.rect().center())
        with QtGui.QPainter(self) as painter:
            if self.text():
                label = self.rect().adjusted(area.width() + self._label_gap(), 0, 0, 0)
                flags = QtCore.Qt.AlignmentFlag.AlignVCenter | QtCore.Qt.AlignmentFlag.AlignLeading
                self.style().drawItemText(
                    painter, QtWidgets.QStyle.visualRect(direction, self.rect(), label),
                    int(flags) | QtCore.Qt.TextFlag.TextShowMnemonic.value,
                    self.palette(), self.isEnabled(), self.text(), QtGui.QPalette.ColorRole.WindowText,
                )
            area = QtWidgets.QStyle.visualRect(direction, self.rect(), area)
            painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
            accent = self.palette().highlight().color()

            # Scale the track and thumb together at every height.
            painter.translate(area.topLeft())
            painter.scale(area.width() / 36, area.height() / 16)
            if self.isRightToLeft():
                painter.translate(36, 0)
                painter.scale(-1, 1)
            if not self.isEnabled():
                painter.setOpacity(0.55)
            self._draw_switch(painter, accent)

    def _draw_switch(self, painter: QtGui.QPainter, accent: QtGui.QColor) -> None:
        pos = self._slide.currentValue() if self._slide.state() == self._slide.State.Running else float(self.isChecked())
        palette = self.palette()
        # A neutral track keeps the off state distinct from the host's accent.
        gray = 0.78 * palette.window().color().lightnessF() + 0.22 * palette.windowText().color().lightnessF()
        color = QtGui.QColor.fromRgbF(*(gray + (c - gray) * pos for c in accent.getRgbF()[:3]))
        if self.isDown():
            color = color.darker(115)
        elif self.underMouse() and self.isEnabled():
            color = color.darker(106) if color.lightness() > 128 else color.lighter(115)
        painter.setPen(QtCore.Qt.PenStyle.NoPen)
        painter.setBrush(color)
        painter.drawRoundedRect(QtCore.QRectF(0, 0, 36, 16), 8, 8)

        thumb = QtCore.QRectF(1.25 + 13 * pos, 1.25, 20.5, 13.5)
        painter.setBrush(QtGui.QColor(0, 0, 0, 24))
        painter.drawRoundedRect(thumb.translated(0, 0.6), 6.75, 6.75)
        painter.setBrush(QtCore.Qt.GlobalColor.white)
        painter.drawRoundedRect(thumb, 6.75, 6.75)

        if self.hasFocus() and self.window().testAttribute(QtCore.Qt.WidgetAttribute.WA_KeyboardFocusChange):
            painter.setBrush(QtCore.Qt.BrushStyle.NoBrush)
            painter.setPen(QtGui.QPen(palette.windowText().color(), 1))
            painter.drawRoundedRect(QtCore.QRectF(0.5, 0.5, 35, 15), 7.5, 7.5)

    def checkStateSet(self) -> None:
        super().checkStateSet()
        if self.signalsBlocked():
            self._sync_state(self.isChecked())

    def nextCheckState(self) -> None:
        # Mouse releases can skip checkStateSet. Keep silent clicks in sync too.
        super().nextCheckState()
        if self.signalsBlocked():
            self._sync_state(self.isChecked())

    def _sync_state(self, checked: bool) -> None:
        if self._icons is not None:
            self.setIcon(self._icons[checked])
            animate = self.style().styleHint(QtWidgets.QStyle.StyleHint.SH_Widget_Animate, None, self)
            if self.isVisible() and self.isEnabled() and not self.signalsBlocked() and animate:
                direction = QtCore.QAbstractAnimation.Direction
                self._slide.setDirection(direction.Forward if checked else direction.Backward)
                if self._slide.state() != self._slide.State.Running:
                    self._slide.start()
            else:
                self._slide.stop()
            self.update()
        previous = self._default_label
        self._default_label = self.tr("On") if checked else self.tr("Off")
        if not self.text():
            if self._auto_tooltip and self.toolTip() == previous:
                self.setToolTip(self._default_label)
            if self.accessibleName() == previous:
                self.setAccessibleName(self._default_label)


class IconMenuButton(IconButton):
    """Open a QMenu from a dots button with an optional label."""

    def __init__(
        self, menu: QtWidgets.QMenu, parent: QtWidgets.QWidget | None = None, *,
        tooltip: str = "", text: str = "", button_size: ButtonSize = "auto",
        icon_size: int | None = None, symbolic: bool | None = None, variant: ButtonVariant = "default",
    ) -> None:
        super().__init__(
            "svg/dots.svg", parent, tooltip=tooltip, text=text, button_size=button_size,
            icon_size=icon_size, symbolic=symbolic, variant=variant,
        )
        self.setMenu(menu)

    def initStyleOption(self, option: QtWidgets.QStyleOptionButton) -> None:
        super().initStyleOption(option)
        # The dots already indicate a menu. Qt's arrow shifts them off center.
        if not option.text:
            option.features &= ~QtWidgets.QStyleOptionButton.ButtonFeature.HasMenu


class _DirectionButton(IconButton):
    _directions: tuple[str, str]

    def __init__(
        self, parent: QtWidgets.QWidget | None = None, *, text: str = "",
        button_size: ButtonSize = "auto", icon_size: int | None = None,
        symbolic: bool | None = None, variant: ButtonVariant = "default",
    ) -> None:
        direction = self._directions[0]
        super().__init__(
            f"svg/arrow-small-{direction}.svg", parent, tooltip=direction.title(), text=text,
            button_size=button_size, icon_size=icon_size, symbolic=symbolic, variant=variant,
        )
        self.setCheckable(True)
        self.toggled.connect(self._on_toggled)

    def _on_toggled(self, checked: bool) -> None:
        direction = self._directions[checked]
        self.setIconSource(f"svg/arrow-small-{direction}.svg")
        self.setToolTip(direction.title())
        self.setAccessibleName(self.toolTip())


class UpDownButton(_DirectionButton):
    """Show an up arrow when unchecked and a down arrow when checked."""

    _directions = ("up", "down")


class RightLeftButton(_DirectionButton):
    """Show a right arrow when unchecked and a left arrow when checked."""

    _directions = ("right", "left")
