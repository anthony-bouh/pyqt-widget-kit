# PyQt Widget Kit

[![Latest release](https://img.shields.io/github/v/release/anthony-bouh/pyqt-widget-kit?sort=semver)](https://github.com/anthony-bouh/pyqt-widget-kit/releases/latest)
[![Changelog](https://img.shields.io/badge/changelog-Keep%20a%20Changelog-blue)](CHANGELOG.md)

Reusable PyQt6 widgets and graph helpers packaged for installation from GitHub
or as a local editable dependency.

## Install

For local development:

```bash
python -m pip install -e ".[dev]"
```

From GitHub after publishing the repository:

```bash
python -m pip install "git+https://github.com/anthony-bouh/pyqt-widget-kit.git"
```

To install a specific revision, choose a tag from [Releases](https://github.com/anthony-bouh/pyqt-widget-kit/releases).
This example uses `v3.0.3`.

```bash
python -m pip install "git+https://github.com/anthony-bouh/pyqt-widget-kit.git@v3.0.3"
```

Check the version currently installed in the active Python environment:

```bash
python -m pip show pyqt-widget-kit
```

Check the latest version available for download from PyPI:

```bash
python -m pip index versions pyqt-widget-kit
```

## Quick Use

```python
from PyQt6 import QtWidgets
from pyqt_widget_kit import PillSelector

app = QtWidgets.QApplication([])

selector = PillSelector()
selector.set_pills(["Python", "Qt", "PyQt6", "GUI"])
selector.set_selection_mode("multi")
selector.selectionChanged.connect(print)
selector.show()

app.exec()
```

## Inputs and editable lists

- `RegexLineEdit` and `StringFilterLineEdit` update their validity before
  emitting `textChanged`. An invalid filter matches no records. An empty or
  disabled filter matches every record.
- `SearchableComboBox` searches existing items. Accepting a suggestion emits
  `activated` once. Pressing Enter on free text leaves the list unchanged.
- In `HistoryComboBox`, press Up to browse older entries and Down to return
  to the draft.
- `DynamicRowListWidget.from_list()` expects one value per editor in factory
  order. If a row cannot be restored, the existing rows stay intact. Spin
  box values must fit the configured range, and `QSpinBox` requires a whole
  number.

## Charts

Use `ScatterFigureWidget` for points with metadata, click signals, or
rectangular selection.

```python
from pyqt_widget_kit import ScatterFigureWidget

figure = ScatterFigureWidget()
figure.add_points(
    [1.0, 2.0],
    [3.0, 4.0],
    series_name="Batch A",
    metadata=[{"filepath": "a.h5"}, {"filepath": "b.h5"}],
)
figure.pointClicked.connect(print)
figure.show()
```

Point clicks and rectangle selections return the original data coordinates,
including on logarithmic axes. The fields `series`, `index`, `x`, `y`, and
`metadata` are reserved. The full caller-supplied dictionary is available in
`point["metadata"]`. Other keys such as `filepath` are also available directly.
Selection ignores hidden series and emits an empty list when cleared.

`BaseFigureWidget` includes a toolbar for changing the plot title, axis titles,
lines, and markers.

```python
from pyqt_widget_kit import BaseFigureWidget

figure = BaseFigureWidget()
figure.add_dataset([2.0, 3.5, 3.0], name="Measurements")
figure.set_titles("", "Sample", "Value")
figure.show()
```

Hover over the chart or focus it and press **Alt+T** to reach the toolbar.
Use **Tab** to move between controls, **Space** to activate one, and **Esc**
to leave the toolbar. On narrow charts, open **More plot actions** for the
remaining controls. The gear opens plot options. **Auto range** fits the
visible series in one step.

## Icons

Use a package-relative SVG path for a button that follows the Qt palette.
For example, `IconButton("svg/folder.svg", "Browse")` uses the bundled folder
icon. Missing interface icons display `svg/dummy.svg`. See [icons.md](icons.md)
for the list and chart icons and how to add artwork.

## Stylesheets

Input fields and list rows follow the font size. Invalid inputs show an
error indicator and expose the reason to assistive technology even without
the optional stylesheet.

Load the bundled stylesheet to add palette-based borders, focus outlines,
and distinct styles for selected pills.

```python
from PyQt6 import QtWidgets
from pyqt_widget_kit import load_stylesheets

app = QtWidgets.QApplication([])
app.setStyleSheet(load_stylesheets("widgets.qss"))
```

Available stylesheets:

```python
from pyqt_widget_kit import available_stylesheets

print(available_stylesheets())
```

## Releases and Updates

New public versions are announced on
[GitHub Releases](https://github.com/anthony-bouh/pyqt-widget-kit/releases).
To receive notifications, open the repository on GitHub and choose
`Watch` -> `Custom` -> `Releases`.

The project follows [Semantic Versioning](https://semver.org/) for release
numbers:

- `MAJOR` changes can break existing user code.
- `MINOR` changes add backward-compatible features.
- `PATCH` changes fix bugs without changing the public API.

From `1.0.0` onward, breaking public API changes should use a new major
version. Breaking changes are called out in the release notes and in the
[changelog](CHANGELOG.md).

GitHub release notes are generated from merged pull requests. Use labels such
as `breaking-change`, `enhancement`, `bug`, `documentation`, and
`dependencies` to place changes in the right release-note section.

To publish a release, update `pyproject.toml` and `CHANGELOG.md` and commit
the changes. The following commands read the installed project version from
an up-to-date editable installation and push the matching tag.

```bash
tag="v$(python -c 'from importlib.metadata import version; print(version("pyqt-widget-kit"))')"
git tag -a "$tag" -m "$tag"
git push origin main "$tag"
```

The release workflow runs automatically for pushed `vX.Y.Z` tags. If the tag
event was missed, run the `Release` workflow manually from the commit you want
to release and provide the same tag. If that tag does not exist yet, the manual
workflow creates it from the selected commit before publishing the release.

## Project Layout

```text
src/pyqt_widget_kit/        Package source code
src/pyqt_widget_kit/svg/    Bundled interface and file-type icons
tests/                    Automated tests
examples/                 Small runnable examples
```
