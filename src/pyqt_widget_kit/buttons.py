from __future__ import annotations

from pathlib import Path

from PyQt6 import QtCore, QtGui, QtWidgets
from PyQt6.QtCore import QEvent, QSize
from PyQt6.QtGui import QIcon

from .resources import _source_icon, _tinted_pixmap
from .theme import DEFAULT_ICON_BUTTON_SIZE, ICON_INSET, _error_color, _icon_size, _metrics


class _SymbolicIconEngine(QtGui.QIconEngine):
    """Render a monochrome SVG at the requested scale using the current palette."""

    def __init__(
        self, source: QIcon, palette: QtGui.QPalette, *, destructive: bool, checked_fill: bool,
    ) -> None:
        super().__init__()
        self.source = source
        self.palette = palette
        self.destructive = destructive
        self.checked_fill = checked_fill

    def clone(self) -> _SymbolicIconEngine:
        return _SymbolicIconEngine(
            self.source, self.palette, destructive=self.destructive, checked_fill=self.checked_fill,
        )

    def paint(self, painter: QtGui.QPainter, rect: QtCore.QRect, mode: QIcon.Mode, state: QIcon.State) -> None:
        size = rect.size() * painter.device().devicePixelRatioF()
        painter.drawPixmap(rect, self.pixmap(size, mode, state))

    def pixmap(self, size: QSize, mode: QIcon.Mode, state: QIcon.State) -> QtGui.QPixmap:
        group = QtGui.QPalette.ColorGroup
        disabled = mode == QIcon.Mode.Disabled
        color = self.palette.color(group.Disabled if disabled else group.Active, QtGui.QPalette.ColorRole.ButtonText)
        if not disabled:
            if self.checked_fill and state == QIcon.State.On and _metrics() is not None:
                color = self.palette.highlightedText().color()
            elif self.destructive:
                color = QtGui.QColor(_error_color(self.palette))

        return _tinted_pixmap(self.source, size, color, mode, state)


class IconButton(QtWidgets.QPushButton):
    _destructive = False
    _checked_fill = False

    def __init__(
        self,
        icon: str | Path | QIcon,
        tooltip: str = "",
        *args,
        button_size: int | None = DEFAULT_ICON_BUTTON_SIZE,
        icon_size: int | None = None,
        **kwargs,
    ) -> None:
        super().__init__(*args, **kwargs)
        self._icon_palette = self.palette()
        self.setIcon(icon if isinstance(icon, QIcon) else self._button_icon(str(icon)))
        self._fixed_button = button_size is not None
        self._auto_icon_size = icon_size is None
        if button_size is not None:
            self.setFixedSize(button_size, button_size)
        if icon_size is None:
            self._update_auto_icon_size()
        else:
            self.setIconSize(QSize(icon_size, icon_size))
        if tooltip:
            self.setToolTip(tooltip)
            self.setAccessibleName(tooltip)

    def _button_icon(self, path: str) -> QIcon:
        """Tint the kit's interface icons and leave custom and file-type icons as supplied."""
        source = _source_icon(path)
        name = Path(path)
        if name.parent == Path("svg") and name.suffix == ".svg":
            if source.isNull():
                source = _source_icon("svg/dummy.svg")
            destructive = self._destructive or name.name in ("trash.svg", "diamond-exclamation.svg")
            source = QIcon(_SymbolicIconEngine(
                source, self._icon_palette, destructive=destructive, checked_fill=self._checked_fill,
            ))
        return source

    def _update_auto_icon_size(self) -> None:
        if not getattr(self, "_auto_icon_size", False):
            return
        available = min(self.width(), self.height()) - 2 * ICON_INSET
        edge = min(_icon_size(self), max(1, available))
        size = QSize(edge, edge)
        if self.iconSize() != size:
            self.setIconSize(size)

    def event(self, event: QEvent) -> bool:
        handled = super().event(event)
        kind = event.type()
        if kind == QEvent.Type.PaletteChange and hasattr(self, "_icon_palette"):
            # Keep the palette shared with the icon engine, without retaining the widget.
            self._icon_palette.swap(self.palette())
        elif kind in (QEvent.Type.Polish, QEvent.Type.StyleChange):
            # Host QPushButton rules can replace the minimum set by setFixedSize.
            if getattr(self, "_fixed_button", False) and self.minimumSize() != self.maximumSize():
                self.setFixedSize(self.maximumSize())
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
        self,
        *args,
        text: str | None = None,
        tooltip: str | None = None,
        icon: str | Path | QIcon | None = None,
        button_size: int | None = DEFAULT_ICON_BUTTON_SIZE,
        icon_size: int | None = None,
        **kwargs,
    ) -> None:
        # Forward the usual QPushButton overloads, including (text, parent).
        super().__init__(self._svg if icon is None else icon, "", *args,
                         button_size=None, icon_size=icon_size, **kwargs)
        if text is not None:
            super().setText(text)
        self._action_size = button_size
        self._default_label = self.tr(self._label)
        self._auto_tooltip = tooltip is None
        self.setToolTip((self.text() or self._default_label) if tooltip is None else tooltip)
        self.setAccessibleName(self.text() or self.toolTip() or self._default_label)
        if not self.text() and button_size is not None:
            self._fixed_button = True
            self.setFixedSize(button_size, button_size)
            self._update_auto_icon_size()

    def setText(self, text: str) -> None:
        previous = self.text()
        old_name = previous or self.toolTip() or self._default_label
        super().setText(text)
        if self._auto_tooltip and self.toolTip() == (previous or self._default_label):
            self.setToolTip(text or self._default_label)
        if self.accessibleName() == old_name:
            self.setAccessibleName(text or self.toolTip() or self._default_label)
        if bool(previous) == bool(text):
            return
        # The stylesheet has different padding for icon-only buttons.
        self.style().unpolish(self)
        if self._fixed_button:
            self.setMinimumSize(0, 0)
            self.setMaximumSize(QtWidgets.QWIDGETSIZE_MAX, QtWidgets.QWIDGETSIZE_MAX)
        self._fixed_button = not text and self._action_size is not None
        self.style().polish(self)
        if self._fixed_button:
            self.setFixedSize(self._action_size, self._action_size)
        self._update_auto_icon_size()
        self.updateGeometry()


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

    The track matches a push button's height unless button_size is set.
    Supplying a custom icon requests a checkable icon button instead.
    """

    _label = "Off"
    _svg = "svg/toggle-off.svg"
    switch = QtCore.pyqtSignal(bool)

    def __init__(
        self, *args, checked: bool = False, icon: str | Path | QIcon | None = None,
        button_size: int | None = None, **kwargs,
    ) -> None:
        # Keep explicit icon overrides as regular checkable icon buttons.
        self._icons = None
        self._switch_height = button_size
        size = (button_size or DEFAULT_ICON_BUTTON_SIZE) if icon is not None else None
        super().__init__(*args, icon=icon, button_size=size, **kwargs)
        if icon is None:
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
        self.toggled.connect(self.switch)
        self.setChecked(checked)

    def _track_size(self, height: int) -> QSize:
        if self._switch_height is not None:
            height = self._switch_height
        elif not self._auto_icon_size:
            height = self.iconSize().height()
        height = max(1, height)
        return QSize(round(height * 36 / 16), height)

    def sizeHint(self) -> QSize:
        if self._icons is None:
            return super().sizeHint()
        # Measure a text button even for a standalone switch. Qt otherwise
        # sizes an icon-only button from its icon, ignoring the font height.
        label = self.fontMetrics().size(QtCore.Qt.TextFlag.TextShowMnemonic, self.text() or "X")
        metrics = _metrics()
        if metrics:
            height = max(metrics.height, label.height() + 2 * (metrics.vertical + metrics.border))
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
        metrics = _metrics()
        if metrics:
            return metrics.gap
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

            # Use a single logical coordinate system for the thumb and both marks.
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

        # Fade out the old mark as the thumb passes over it.
        painter.setBrush(QtCore.Qt.BrushStyle.NoBrush)
        if pos < 0.5:
            ink = QtGui.QColor(255, 255, 255, round(205 * (1 - 2 * pos)))
            painter.setPen(QtGui.QPen(ink, 1.1))
            painter.drawEllipse(QtCore.QPointF(28.8, 8), 2.4, 2.4)
        else:
            ink = palette.highlightedText().color()
            ink.setAlphaF(2 * pos - 1)
            pen = QtGui.QPen(ink, 1.3)
            pen.setCapStyle(QtCore.Qt.PenCapStyle.RoundCap)
            painter.setPen(pen)
            painter.drawLine(QtCore.QLineF(7.2, 5.6, 7.2, 10.4))

        thumb = QtCore.QRectF(1.25 + 13 * pos, 1.25, 20.5, 13.5)
        painter.setPen(QtCore.Qt.PenStyle.NoPen)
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
    def __init__(self, menu: QtWidgets.QMenu, tooltip: str = "", *args, **kwargs) -> None:
        super().__init__("svg/dots.svg", tooltip, *args, **kwargs)
        self.setMenu(menu)


class UpDownButton(IconButton):
    """A toggle button that switches between up and down states with corresponding icons and tooltips."""
    switch = QtCore.pyqtSignal(bool)  # Emitted with True for down, False for up
    
    def __init__(self, *args, **kwargs) -> None:
        super().__init__("svg/arrow-small-up.svg", "Up", *args, **kwargs)
        self.setCheckable(True)
        self.setChecked(False)
        self.toggled.connect(self._on_toggled)
        
    def _on_toggled(self, checked: bool) -> None:
        self.setIcon(self._button_icon("svg/arrow-small-down.svg" if checked else "svg/arrow-small-up.svg"))
        self.setToolTip('Down' if checked else 'Up')
        self.setAccessibleName(self.toolTip())
        self.switch.emit(checked)


class RightLeftButton(IconButton):
    """A toggle button that switches between right and left states with corresponding icons and tooltips."""
    switch = QtCore.pyqtSignal(bool)  # Emitted with True for left, False for right

    def __init__(self, *args, **kwargs) -> None:
        super().__init__("svg/arrow-small-right.svg", "Right", *args, **kwargs)
        self.setCheckable(True)
        self.setChecked(False)
        self.toggled.connect(self._on_toggled)

    def _on_toggled(self, checked: bool) -> None:
        self.setIcon(self._button_icon("svg/arrow-small-left.svg" if checked else "svg/arrow-small-right.svg"))
        self.setToolTip('Left' if checked else 'Right')
        self.setAccessibleName(self.toolTip())
        self.switch.emit(checked)
