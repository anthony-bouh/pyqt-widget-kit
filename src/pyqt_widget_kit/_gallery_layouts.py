"""Spacing for the gallery's pages, cards and example grids."""

from PyQt6 import QtCore, QtWidgets

from .design.density import _density, _metrics_changed, design_metrics


class GallerySpacing(QtCore.QObject):
    """Use the dense profile in place of the gallery's usual presentation spacing."""

    def __init__(
        self, layout: QtWidgets.QLayout, spacing: int | tuple[int, int],
        margins: tuple[int, int, int, int] | None = None, *, sections: bool = False,
    ) -> None:
        super().__init__(layout)
        self._spacing = spacing
        self._margins = margins
        self._sections = sections
        _metrics_changed().connect(self._update)
        self._update()

    @QtCore.pyqtSlot()
    def _update(self) -> None:
        layout = self.parent()
        dense = design_metrics() if _density() == "dense" else None
        spacing = self._spacing
        if dense:
            spacing = dense.section_spacing if self._sections else dense.spacing
        if isinstance(spacing, tuple):
            layout.setHorizontalSpacing(spacing[0])
            layout.setVerticalSpacing(spacing[1])
        else:
            layout.setSpacing(spacing)
        if self._margins is not None:
            margins = (dense.margin,) * 4 if dense else self._margins
            layout.setContentsMargins(*margins)
