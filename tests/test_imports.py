from pathlib import Path


def test_package_exports_match_their_owners():
    import pyqt_widget_kit as kit
    from pyqt_widget_kit import composite, controls, design, layouts

    for package in (design, controls, layouts, composite):
        for name in package.__all__:
            assert name in kit.__all__
            assert getattr(kit, name) is getattr(package, name)


def test_public_widgets_import() -> None:
    import pyqt_widget_kit

    assert pyqt_widget_kit.PillSelector.__name__ == "PillSelector"
    assert pyqt_widget_kit.RegexLineEdit.__name__ == "RegexLineEdit"
    assert pyqt_widget_kit.IconButton.__name__ == "IconButton"
    assert pyqt_widget_kit.RightLeftButton.__name__ == "RightLeftButton"
    assert pyqt_widget_kit.BaseFigureWidget.__name__ == "BaseFigureWidget"
    assert pyqt_widget_kit.FigureSettings.__name__ == "FigureSettings"
    assert pyqt_widget_kit.ScatterFigureWidget.__name__ == "ScatterFigureWidget"
    assert pyqt_widget_kit.ScatterPointPayload.__name__ == "ScatterPointPayload"
    assert not any(name.startswith("My") for name in pyqt_widget_kit.__all__)


def test_resource_path_resolves_packaged_icon() -> None:
    from pyqt_widget_kit import resource_path

    for path in ("svg/folder.svg", "svg/dummy.svg", "svg/file-icons/color/file-pdf.svg"):
        icon_path = Path(resource_path(path))
        assert icon_path.name == Path(path).name
        assert icon_path.is_file()


def test_stylesheets_are_available() -> None:
    from pyqt_widget_kit import available_stylesheets, load_stylesheet, load_stylesheets, stylesheet_path

    stylesheets = available_stylesheets()
    assert stylesheets == [
        "buttons.qss", "containers.qss", "controls.qss", "menus.qss", "scrollbars.qss", "views.qss", "widgets.qss",
    ]

    widgets_stylesheet = Path(stylesheet_path("widgets.qss"))
    assert widgets_stylesheet.name == "widgets.qss"
    assert widgets_stylesheet.exists()

    stylesheet = load_stylesheet("widgets.qss")
    assert 'InputFrame[invalid="true"]' in stylesheet
    assert "PillButton:checked" in stylesheet
    assert 'pyqtWidgetKitRole="base-figure-plot"' in stylesheet
    assert "BaseFigureWidgetHoverToolbar" in load_stylesheet("widgets.qss")
    assert load_stylesheets() == load_stylesheets("widgets.qss") == stylesheet
    assert "QScrollBar" not in stylesheet
    assert load_stylesheets("views.qss", "buttons.qss") == "\n\n".join(
        load_stylesheet(name) for name in ("views.qss", "buttons.qss")
    )
    assert "$" not in load_stylesheets(*stylesheets)
