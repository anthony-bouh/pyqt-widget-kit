from __future__ import annotations

import os

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6 import QtGui, QtWidgets
from PyQt6.QtCore import Qt
from PyQt6.QtTest import QSignalSpy, QTest
import pyqtgraph as pg

import pyqt_widget_kit.composite.graph as graph_module
from pyqt_widget_kit import FigureSettingsPanel
from pyqt_widget_kit.composite.graph import BaseFigureWidget


class FakeHDF5Dataset:
    __module__ = "h5py._hl.dataset"

    def __init__(self, values: object) -> None:
        self._values = np.asarray(values)
        self.dtype = self._values.dtype
        self.ndim = self._values.ndim
        self.shape = self._values.shape
        self.was_read = False

    def __getitem__(self, key: object) -> np.ndarray:
        if key != ():
            raise KeyError(key)
        self.was_read = True
        return self._values


@pytest.fixture(scope="module")
def qapp() -> QtWidgets.QApplication:
    app = QtWidgets.QApplication.instance()
    if app is None:
        app = QtWidgets.QApplication([])
    return app


@pytest.fixture
def figure(qapp: QtWidgets.QApplication) -> BaseFigureWidget:
    widget = BaseFigureWidget()
    yield widget
    widget.close()
    widget.deleteLater()


@pytest.mark.parametrize("y", [5, [[1, 2], [3, 4]]])
def test_add_dataset_rejects_non_1d_y(figure: BaseFigureWidget, y: object) -> None:
    with pytest.raises(ValueError, match="y must be one-dimensional"):
        figure.add_dataset(y)


@pytest.mark.parametrize("x", [5, [[1, 2]]])
def test_add_dataset_rejects_non_1d_x(figure: BaseFigureWidget, x: object) -> None:
    with pytest.raises(ValueError, match="x must be one-dimensional"):
        figure.add_dataset([1, 2], x=x)


def test_add_dataset_accepts_hdf5_dataset_like_inputs(figure: BaseFigureWidget) -> None:
    x = FakeHDF5Dataset([0, 1, 2])
    y = FakeHDF5Dataset([1, 4, 9])

    curve = figure.add_dataset(y, x=x, name="HDF5")

    assert x.was_read
    assert y.was_read
    assert curve.name() == "HDF5"
    np.testing.assert_allclose(curve.xData, [0.0, 1.0, 2.0])
    np.testing.assert_allclose(curve.yData, [1.0, 4.0, 9.0])


def test_add_dataset_numbers_unnamed_traces(figure: BaseFigureWidget) -> None:
    first = figure.add_dataset([1, 2])
    second = figure.add_dataset([3, 4])

    assert first.name() == "Trace 1"
    assert second.name() == "Trace 2"


def test_add_dataset_removes_curve_if_set_data_fails(
    figure: BaseFigureWidget,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original_new_curve = figure._new_curve

    def broken_new_curve(name: str, **kwargs: object):
        curve = original_new_curve(name, **kwargs)

        def fail_set_data(*_args, **_kwargs) -> None:
            raise RuntimeError("setData failed")

        monkeypatch.setattr(curve, "setData", fail_set_data)
        return curve

    monkeypatch.setattr(figure, "_new_curve", broken_new_curve)

    with pytest.raises(RuntimeError, match="setData failed"):
        figure.add_dataset([1, 2])

    assert figure.curves == []
    assert figure.plot.listDataItems() == []


def test_auto_range_restores_full_visible_series_in_one_click(figure, qapp):
    figure.show()
    x = np.linspace(0, 8, 400)
    figure.add_dataset(x**2, x=x)
    figure.add_dataset([2000, 3000], x=[10, 11], visible=False)
    figure.set_ranges(x=(3, 5), y=(9, 25))
    qapp.processEvents()
    figure.toolbar_buttons["auto_range"].click()
    x_range, y_range = figure.plot.viewRange()
    assert x_range[0] <= 0 and 8 <= x_range[1] < 10
    assert y_range[0] <= 0 and 64 <= y_range[1] < 100


@pytest.mark.parametrize("fixed_axis", [0, 1])
def test_auto_range_leaves_fixed_axis_alone(figure, fixed_axis):
    figure.add_dataset([1, 5, 3])
    figure.set_ranges(x=(10, 20), y=(10, 20))
    figure.auto_range(x=fixed_axis != 0, y=fixed_axis != 1)
    ranges = figure.plot.viewRange()
    assert ranges[fixed_axis] == pytest.approx((10, 20))
    assert ranges[1 - fixed_axis][0] <= 1 and ranges[1 - fixed_axis][1] >= 2


def test_unordered_samples_stay_in_input_order_when_zoomed(figure, qapp):
    figure.show()
    curve = figure.add_dataset([10, 20, 30, 40, 50, 60])
    figure.update_curve(curve, x=[1, 4, 2, 6, 3, 5])
    figure.set_ranges(x=(2.5, 4.5), y=(0, 70))
    qapp.processEvents()
    x, y = curve.getData()
    assert [(a, b) for a, b in zip(x, y) if 2.5 <= a <= 4.5] == [(4, 20), (3, 50)]
    figure.auto_range()
    assert figure.plot.viewRange()[0][0] <= 1
    assert figure.plot.viewRange()[0][1] >= 6


def test_trace_name_and_style_survive_removing_another_trace(figure):
    first = figure.add_dataset([1, 2])
    second = figure.add_dataset([2, 3])
    original_pen = QtGui.QPen(second.opts["pen"])
    figure.remove_curve(first)
    third = figure.add_dataset([3, 4])
    figure.apply_settings({"mode": "lines+markers"})
    assert figure.get_curve("Trace 2") is second
    assert figure.get_curve(third.name()) is third
    assert second.opts["pen"] == original_pen
    assert third.opts["pen"].color() != original_pen.color()
    assert third.opts["symbol"] != second.opts["symbol"]


def test_log_mode_only_restores_clipping_for_ordered_curves(figure):
    sorted_curve = figure.add_dataset([1, 2, 3])
    path = figure.add_dataset([1, 2, 3], x=[1, 3, 2])
    figure.set_log_mode(x=True)
    assert not sorted_curve.opts["clipToView"] and not path.opts["clipToView"]
    figure.set_log_mode()
    assert sorted_curve.opts["clipToView"] and not path.opts["clipToView"]


def test_narrow_toolbar_is_accessible_from_keyboard(figure, qapp):
    figure.add_dataset([1, 2, 3])
    figure.resize(240, 280)
    figure.show()
    figure.setFocus()
    qapp.processEvents()
    QTest.keyClick(figure, Qt.Key.Key_T, Qt.KeyboardModifier.AltModifier)
    qapp.processEvents()
    assert figure.toolbar_buttons["auto_range"].hasFocus()
    assert figure.rect().contains(figure.hover_toolbar.geometry())
    assert figure._overflow_button.isVisible()
    for _ in figure.toolbar_buttons:
        if figure._overflow_button.hasFocus():
            break
        QTest.keyClick(qapp.focusWidget(), Qt.Key.Key_Tab)
    assert figure._overflow_button.hasFocus()
    QTest.keyClick(figure._overflow_button, Qt.Key.Key_Space)
    menu = figure._overflow_menu
    hidden = [button.toolTip() for button in figure.toolbar_buttons.values() if button.isHidden()]
    assert [action.text() for action in menu.actions() if not action.isSeparator()] == hidden
    assert menu.actions()[-1].text() == "Clear curves"
    menu.setActiveAction(menu.actions()[-1])
    QTest.keyClick(menu, Qt.Key.Key_Return)
    assert not figure.curves


def test_png_export_writes_image_and_restores_styles(figure, qapp, tmp_path):
    figure.show()
    figure.add_dataset([1, 2])
    curve = figure.add_dataset([2, 1])
    qapp.processEvents()
    pen = QtGui.QPen(curve.opts["pen"])
    alpha = figure.grid_alpha
    path = str(tmp_path / "figure.png")
    figure.to_png(path)
    assert QtGui.QImage(path).width() == 1920
    assert curve.opts["pen"] == pen
    assert figure.grid_alpha == alpha


def test_empty_ranges_and_regions_do_not_crash(figure: BaseFigureWidget) -> None:
    assert figure.x_values_range() is None
    assert figure.y_values_range() is None
    assert figure.get_data_ranges() is None

    region = figure.add_vertical_region(1.0, 2.0)

    assert region in figure.plot.items()


def test_log_region_toolbar_bounds_and_axis_changes(figure):
    figure.add_dataset([1, 2, 3], x=[10, 100, 1000])
    figure.set_log_mode(x=True)
    figure.set_x_range(1, 3)
    figure.toolbar_buttons["add_region"].click()
    region = next(item for item in figure.plot.items() if isinstance(item, pg.LinearRegionItem))
    assert region.getRegion() == pytest.approx((1.8, 2.2))
    assert region.lines[0].bounds() == pytest.approx((1, 3))
    region.setRegion((1.5, 2.5))
    figure.plot.setLogMode(x=False)
    assert region.getRegion() == pytest.approx((10**1.5, 10**2.5))
    direct = figure.add_vertical_region(50, 150, bounds=(20, 200))
    figure.set_log_mode(x=True)
    assert direct.getRegion() == pytest.approx(np.log10([50, 150]))
    assert direct.lines[0].bounds() == pytest.approx(np.log10([20, 200]))
    figure.clear_regions()
    assert region not in figure.plot.items() and direct not in figure.plot.items()


def test_nonpositive_region_is_restored_after_log_mode(figure):
    negative = figure.add_vertical_region(-20, -1)
    crossing = figure.add_vertical_region(0, 40)
    figure.set_log_mode(x=True)
    assert not negative.isVisible()
    assert np.isfinite(crossing.getRegion()).all()
    figure.set_log_mode()
    assert negative.isVisible() and negative.getRegion() == (-20, -1)
    assert crossing.getRegion() == (0, 40)


def test_settings_panel_and_toolbar_stay_synchronized(figure):
    panel = FigureSettingsPanel(figure)
    other = FigureSettingsPanel(figure, orientation=Qt.Orientation.Vertical)
    events = QSignalSpy(figure.settingsChanged)
    figure.toolbar_buttons["legend"].click()
    panel.marker_size_spin.stepUp()
    assert len(events) == 2
    assert not panel.legend_check.isChecked() and not figure.show_legend
    assert other.marker_size_spin.value() == figure.marker_size
    figure.apply_settings({"mode": "markers", "show_grid_x": False, "line_width": 8})
    assert len(events) == 3 and events[2][0] == figure.current_settings()
    assert panel.mode_combo.currentData() == "markers"
    assert not panel.grid_x_check.isChecked()
    assert panel.line_width_spin.value() == 8
    other.crosshair_check.click()
    assert figure.crosshair_enabled and panel.crosshair_check.isChecked()
    panel.close()
    other.close()


def test_plot_style_is_initialized_without_public_theme_api(figure: BaseFigureWidget) -> None:
    assert not hasattr(figure, "set_theme")
    assert figure.plot.property("pyqtWidgetKitRole") == "base-figure-plot"
    assert figure.plot.frameShape() == QtWidgets.QFrame.Shape.NoFrame
    assert figure.plot.getPlotItem().titleLabel.isVisible() is False
    assert figure.plot.getAxis("top").style["showValues"] is False
    assert figure.plot.getAxis("right").style["showValues"] is False


def test_data_ranges_ignore_nan_values(figure: BaseFigureWidget) -> None:
    figure.add_dataset([1.0, np.nan, 3.0], x=[0.0, 1.0, 2.0])

    assert figure.x_values_range() == (0.0, 2.0)
    assert figure.y_values_range() == (1.0, 3.0)
    assert figure.get_data_ranges() == ((0.0, 2.0), (1.0, 3.0))


def test_apply_settings_preserves_omitted_titles_and_uses_grid_alpha(figure: BaseFigureWidget) -> None:
    figure.set_titles("Title", "X", "Y")

    figure.apply_settings({"show_grid_x": False, "grid_alpha": 0.6})

    assert figure.plot_title == "Title"
    assert figure.x_axis_title == "X"
    assert figure.y_axis_title == "Y"
    assert figure.show_grid_x is False
    assert figure.grid_alpha == 0.6


def test_apply_settings_coerces_persisted_scalar_values(figure: BaseFigureWidget) -> None:
    figure.apply_settings(
        {
            "mode": " Lines + markers ",
            "line_width": "3.0",
            "marker_size": "9",
            "plot_title": "Persisted Plot",
            "x_axis_title": "Elapsed",
            "y_axis_title": "Value",
            "show_legend": "false",
            "show_grid_x": "0",
            "show_grid_y": "yes",
            "grid_alpha": "0.75",
            "log_x": "on",
            "log_y": 1,
        }
    )

    assert figure.mode == "lines+markers"
    assert figure.line_width == 3
    assert figure.marker_size == 9
    assert figure.plot_title == "Persisted Plot"
    assert figure.x_axis_title == "Elapsed"
    assert figure.y_axis_title == "Value"
    assert figure.show_legend is False
    assert figure.show_grid_x is False
    assert figure.show_grid_y is True
    assert figure.grid_alpha == pytest.approx(0.75)
    assert figure.log_x is True
    assert figure.log_y is True


def test_apply_settings_rejects_ambiguous_coercions(figure: BaseFigureWidget) -> None:
    with pytest.raises(ValueError, match="show_grid_x"):
        figure.apply_settings({"show_grid_x": "sometimes"})

    with pytest.raises(ValueError, match="line_width"):
        figure.apply_settings({"line_width": "2.5"})


def test_axis_range_and_log_helpers(figure: BaseFigureWidget) -> None:
    figure.set_axis_visibility(top=False, right=False)
    figure.set_x_range(1.0, 5.0)
    figure.set_y_range(-2.0, 2.0)
    figure.set_log_mode(x=True, y=False)

    view_range = figure.plot.getViewBox().viewRange()
    assert figure.plot.getAxis("top").isVisible() is False
    assert figure.plot.getAxis("right").isVisible() is False
    assert view_range[0] == pytest.approx([1.0, 5.0])
    assert view_range[1] == pytest.approx([-2.0, 2.0])
    assert figure.log_x is True
    assert figure.log_y is False


def test_per_curve_style_overrides_survive_global_style_updates(figure: BaseFigureWidget) -> None:
    curve = figure.add_dataset(
        [1, 2, 3],
        name="Styled",
        color="#123456",
        line_width=4,
        symbol="x",
        marker_size=11,
    )

    figure.apply_settings({"mode": "lines+markers", "line_width": 1, "marker_size": 3})

    assert curve.opts["pen"].color().name() == "#123456"
    assert curve.opts["pen"].width() == 4
    assert curve.opts["symbol"] == "x"
    assert curve.opts["symbolSize"] == 11


def test_curve_management_by_name_or_handle(figure: BaseFigureWidget) -> None:
    first = figure.add_dataset([1, 2, 3], name="First")
    figure.add_dataset([3, 2, 1], name="Second")

    assert figure.curve_names() == ["First", "Second"]
    assert figure.get_curve("First") is first

    figure.update_curve("First", y=[2, 4, 6], color="#654321", visible=False)
    np.testing.assert_allclose(first.yData, [2.0, 4.0, 6.0])
    assert first.opts["pen"].color().name() == "#654321"
    assert first.isVisible() is False

    figure.set_curve_visible(first, True)
    assert first.isVisible() is True

    figure.clear_curve("First")
    assert first.xData is None or first.xData.size == 0
    assert first.yData is None or first.yData.size == 0

    removed = figure.remove_curve("Second")
    assert removed not in figure.curves
    assert figure.curve_names() == ["First"]

    with pytest.raises(KeyError, match="Unknown curve"):
        figure.require_curve("Missing")


def test_crosshair_can_be_enabled_and_disabled(figure: BaseFigureWidget) -> None:
    figure.enable_crosshair(show_label=False)

    assert figure.crosshair_enabled is True
    assert figure._crosshair_vline is not None
    assert figure._crosshair_hline is not None
    assert figure._crosshair_label is not None
    assert figure._crosshair_label.isVisible() is False

    figure.disable_crosshair()

    assert figure.crosshair_enabled is False
    assert figure._crosshair_vline.isVisible() is False
    assert figure._crosshair_hline.isVisible() is False


def test_hover_toolbar_exists_and_is_hidden_by_default(figure: BaseFigureWidget) -> None:
    expected_buttons = {
        "auto_range",
        "plot_options",
        "legend",
        "grid_x",
        "grid_y",
        "crosshair",
        "export_png",
        "add_region",
        "clear_regions",
        "clear_curves",
    }

    assert figure.hover_toolbar.parent() is figure
    assert figure.hover_toolbar.isHidden()
    assert set(figure.toolbar_buttons) == expected_buttons

    for button in figure.toolbar_buttons.values():
        assert button.parent() is figure.hover_toolbar
        assert button.icon().isNull() is False


def test_hover_toolbar_can_be_shown_and_syncs_button_state(figure: BaseFigureWidget) -> None:
    figure.set_legend_visibility(False)
    figure.set_grid(x=False, y=False)
    figure.enable_crosshair(True)

    figure._show_hover_toolbar()

    assert figure.hover_toolbar.isHidden() is False
    assert figure.toolbar_buttons["legend"].isChecked() is False
    assert figure.toolbar_buttons["grid_x"].isChecked() is False
    assert figure.toolbar_buttons["grid_y"].isChecked() is False
    assert figure.toolbar_buttons["crosshair"].isChecked() is True


def test_hover_toolbar_export_png_button_uses_save_dialog(
    figure: BaseFigureWidget,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    exported_paths: list[str] = []

    monkeypatch.setattr(
        QtWidgets.QFileDialog,
        "getSaveFileName",
        lambda *_args, **_kwargs: ("chart-export", "PNG images (*.png)"),
    )
    monkeypatch.setattr(figure, "to_png", lambda file_path: exported_paths.append(file_path))

    figure.toolbar_buttons["export_png"].click()

    assert exported_paths == ["chart-export.png"]


def test_figure_options_dialog_reads_and_returns_settings(
    figure: BaseFigureWidget,
) -> None:
    figure.apply_settings(
        {
            "mode": "markers",
            "marker_size": 8,
            "line_width": 3,
            "plot_title": "Signal preview",
            "x_axis_title": "Time",
            "y_axis_title": "Amplitude",
        }
    )
    dialog = graph_module._FigureOptionsDialog(figure.current_settings(), figure)

    assert dialog.mode_combo.currentData() == "markers"
    assert dialog.marker_size_spin.value() == 8
    assert dialog.line_width_spin.value() == 3
    assert dialog.plot_title_edit.text() == "Signal preview"
    assert dialog.x_axis_title_edit.text() == "Time"
    assert dialog.y_axis_title_edit.text() == "Amplitude"

    dialog.mode_combo.setCurrentIndex(dialog.mode_combo.findData("lines+markers"))
    dialog.marker_size_spin.setValue(12)
    dialog.line_width_spin.setValue(5)
    dialog.plot_title_edit.setText("Test results")
    dialog.x_axis_title_edit.setText("Distance")
    dialog.y_axis_title_edit.setText("Force")

    assert dialog.settings() == {
        "mode": "lines+markers",
        "marker_size": 12,
        "line_width": 5,
        "plot_title": "Test results",
        "x_axis_title": "Distance",
        "y_axis_title": "Force",
    }


def test_hover_toolbar_plot_options_applies_accepted_dialog(
    figure: BaseFigureWidget,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        graph_module._FigureOptionsDialog,
        "exec",
        lambda _dialog: QtWidgets.QDialog.DialogCode.Accepted,
    )
    monkeypatch.setattr(
        graph_module._FigureOptionsDialog,
        "settings",
        lambda _dialog: {
            "mode": "lines+markers",
            "marker_size": 10,
            "line_width": 4,
            "plot_title": "Run summary",
            "x_axis_title": "Elapsed time",
            "y_axis_title": "Temperature",
        },
    )

    figure.toolbar_buttons["plot_options"].click()

    assert figure.mode == "lines+markers"
    assert figure.marker_size == 10
    assert figure.line_width == 4
    assert figure.plot_title == "Run summary"
    assert figure.x_axis_title == "Elapsed time"
    assert figure.y_axis_title == "Temperature"


def test_hover_toolbar_buttons_call_basic_features(figure: BaseFigureWidget) -> None:
    figure.add_dataset([1, 2, 3], name="Curve")

    figure.toolbar_buttons["legend"].click()
    assert figure.show_legend is False

    figure.toolbar_buttons["grid_x"].click()
    assert figure.show_grid_x is False
    assert figure.show_grid_y is True

    figure.toolbar_buttons["grid_y"].click()
    assert figure.show_grid_x is False
    assert figure.show_grid_y is False

    figure.toolbar_buttons["crosshair"].click()
    assert figure.crosshair_enabled is True

    figure.set_x_range(0.0, 2.0)
    figure.toolbar_buttons["add_region"].click()
    regions = [item for item in figure.plot.items() if isinstance(item, pg.LinearRegionItem)]
    assert len(regions) == 1
    np.testing.assert_allclose(regions[0].getRegion(), [0.8, 1.2])

    figure.toolbar_buttons["clear_regions"].click()
    assert not any(isinstance(item, pg.LinearRegionItem) for item in figure.plot.items())

    figure.toolbar_buttons["clear_curves"].click()
    assert figure.curves == []
    assert figure.plot.listDataItems() == []
