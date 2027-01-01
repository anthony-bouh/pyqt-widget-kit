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

Install the latest development version from GitHub.

```bash
python -m pip install "git+https://github.com/anthony-bouh/pyqt-widget-kit.git"
```

To install a specific revision, choose a tag from [Releases](https://github.com/anthony-bouh/pyqt-widget-kit/releases).
This example uses `v6.0.0`.

```bash
python -m pip install "git+https://github.com/anthony-bouh/pyqt-widget-kit.git@v6.0.0"
```

Check the version currently installed in the active Python environment:

```bash
python -m pip show pyqt-widget-kit
```

You can also download the wheel or source archive from
[GitHub Releases](https://github.com/anthony-bouh/pyqt-widget-kit/releases/latest).

When upgrading, follow the [6.0 migration notes](CHANGELOG.md#breaking-changes-in-60)
for root imports, keyword-only options, signals and styling.

## Quick Use

After installation, run the interactive gallery to try the controls, switch
the palette and density, and inspect live values.

```bash
python -m pyqt_widget_kit.gallery
```

The following example opens a standalone pill selector.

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

## Public API and agent integration

Import from `pyqt_widget_kit` only. Use Qt directly for unwrapped types such
as `QApplication` and `QWidget`. Choose a kit control, layout and variant,
then connect your application logic. Importing the kit and creating controls
preserve the host application's appearance.

The root's `__all__` lists the supported names. `API_GROUPS[group][name]`
explains each symbol's purpose and when to use it. The groups are `controls`,
`composite`, `layouts`, `theme`, `design`, `values`, `icons` and `extension_points`.
For example, find the right kind of editable list and load the guide shipped
with the installed version.

```python
import json
import pyqt_widget_kit as kit

for name, notes in kit.API_GROUPS["composite"].items():
    if name.endswith("ListWidget"):
        print(name, notes["when_to_use"])

guide = kit.agent_guide_path()
print(guide.read_text(encoding="utf-8"))
catalog = json.loads(guide.with_name("catalog.json").read_text(encoding="utf-8"))
print(catalog["symbols"]["RegexLineEdit"]["signals"])
```

Point downstream agents to [AGENT_RULES.md](src/pyqt_widget_kit/agent/AGENT_RULES.md)
and the adjacent [catalog.json](src/pyqt_widget_kit/agent/catalog.json).
The catalog includes signatures, signals, docstrings, theme choices and icon
names. After changing the API in a development checkout, regenerate it with
`python -m pyqt_widget_kit.agent.build_catalog` and commit the updated JSON.

Run `python -m pyqt_widget_kit.check app/ui dialogs.py` against Python files
and directories. The checker reads source without executing it, reports
`file:line: message` and exits with status 1 for violations. It flags wrapped
Qt widgets and layouts, internal kit imports, local stylesheet calls and hex
colors. Add `# kit: allow-raw` on a reported line only for an intentional
custom widget or brand exception.

## Consistent forms

Run `python -m pyqt_widget_kit.gallery` and open **Design guide**. Change
**Density** to compare the measured heights of Qt and kit controls.

![The design guide with 22 px fields and five action variants](docs/themes/design-dense.png)

Use the same theme for standard Qt editors and kit widgets. The following
example keeps the Save and Cancel buttons equally wide as their labels change.

```python
from PyQt6 import QtWidgets
import pyqt_widget_kit as kit

app = QtWidgets.QApplication([])
app.setStyle("Fusion")
kit.apply_theme(app, "system", density="dense", accent="blue")

window = QtWidgets.QWidget()
layout = kit.VBoxLayout(window, sections=True)
layout.addWidget(kit.Label("Export settings", variant="title"))
form = kit.FormLayout()
form.addRow("File name", kit.LineEdit())
copies = kit.SpinBox()
copies.setWheelEnabled(False)
form.addRow("Copies", copies)
form.addRow("Directory", kit.DirectoryLineEdit(editable=True))
layout.addLayout(form)

actions = kit.HBoxLayout()
actions.addStretch()
cancel = kit.Button("Cancel")
save = kit.ConfirmButton("Save", variant="primary")
kit.equalize_widths(cancel, save)
actions.addWidget(cancel)
actions.addWidget(save)
layout.addLayout(actions)
window.show()
app.exec()
```

- Pass a label to `Button("Save")` and an optional `icon=icons.disk()`. Use
  `variant="primary"` for the main action, `"danger"` for destructive actions,
  `"flat"` for borderless controls or `"subtle"` for secondary actions.
  The default is `"default"`. The same variants work on icon and action buttons.
- `equalize_widths(*buttons)` follows the widest label and icon, with a 104 px
  floor in the three sized profiles. Pass `minimum_width=0` for content sizing
  or a custom minimum. Icon-only buttons remain square.
- `Label` supports `title`, `section`, `caption`, `error` and `default`. Heading
  fonts scale with their parent. Error text uses the theme's error color.
- `LineEdit`, `TextEdit`, `PlainTextEdit`, `SpinBox`, `DoubleSpinBox` and
  `ComboBox` support `setInvalid(True)` for application validation. Use
  `set_invalid(editor, True)` for an ordinary Qt field. Disable wheel edits
  on spin boxes and combos with `setWheelEnabled(False)` in scrollable forms.
- `VBoxLayout`, `HBoxLayout`, `GridLayout` and `FormLayout` follow live density changes.
  Only outer layouts add margins. Use `sections=True` between groups.
  `FlowLayout` uses the profile's inner spacing for wrapping rows.
  Explicit Qt spacing and margins take precedence.
- `design_metrics()` returns the active, immutable `DesignMetrics` or `None`
  for native or host sizing. Look up a profile with `design_metrics(density="dense")`.
  For custom controls, use `metrics.height_for(widget)` to allow for larger fonts.

## Action buttons

Use `AddButton`, `RemoveButton`, `DeleteButton`, `DuplicateButton`,
`ClearButton`, `BrowseButton` or `ConfirmButton` for common actions. Each
inherits from `IconButton` and supports the usual `QPushButton` signals.
See [the buttons and switch](docs/themes/action-buttons.png) or open **Menus &
buttons** in the gallery.

```python
from pyqt_widget_kit import AddButton, DeleteButton, EditableStringListWidget, RemoveButton

rows = EditableStringListWidget()
add = AddButton(text="Add row")
remove = RemoveButton(tooltip="Remove selected row")
delete = DeleteButton(text="Delete file", tooltip="Permanently delete the file")

add.clicked.connect(lambda: rows.addRow())
remove.clicked.connect(lambda: rows.remove(rows.currentItem()))
```

**Remove** uses a neutral minus for taking an item out of a collection.
**Delete** uses a red trash icon for destructive actions. Your application
handles confirmation and deletion in the connected slot. Clicking a standalone
button only emits the usual Qt signals.

Buttons start square with an SVG, a tooltip and an accessible name.
Pass `text=` or call `setText()` to show a label. Clearing the label restores
the square shape. Automatic squares follow the themed row height. For a fixed
edge length, pass `button_size=22`. Use `button_size=None` for layout sizing, `icon_size`
for the artwork size, and `icon` for a custom path or `QIcon`. For example,
`BrowseButton(icon=icons.folder(), tooltip="Choose a directory")` uses the
closed folder icon.

### On/off toggle

![Switches off and on at heights from 16 to 32 px](docs/themes/on-off.png)

`OnOffButton()` starts off with a gray track. Turning it on slides the
white thumb across and fills the track with the theme accent color.
Use `checked=True` to start on and `text` for a clickable label.

In the gallery, open **Menus & buttons** and choose a **Toggle height**.
The labeled switch above the samples previews your choice. Select the
Python snippet beside the heading to copy it. **Auto** uses a 16 px track
in Native and Dense modes and matches a standard push button in Compact
and Comfortable modes.

```python
from pyqt_widget_kit import OnOffButton

standalone = OnOffButton()
updates = OnOffButton(text="Live updates", checked=True)
updates.toggled.connect(lambda on: print("Updates enabled" if on else "Updates paused"))
updates.setChecked(False)
```

Read the state with `isChecked()` or flip it with `toggle()`. Clicking or
pressing Space flips the switch. Use `toggled(bool)` on all three toggle
buttons, including `UpDownButton` and `RightLeftButton`.

Use `OnOffButton(button_size="control")` to match the current control height
as the font and density change. Use `OnOffButton(button_size=22)` for a 22 px track or call
`setSwitchHeight(22)` on an existing switch. Pass `None` to restore automatic
sizing. The track mirrors in right-to-left layouts. Pass a custom `icon`
if you prefer a checkable icon button.

## Integrating a settings window

Run `python examples/settings_integration.py` from an editable checkout.
[The example](examples/settings_integration.py) opens two independent forms
with a shared theme. Save and Cancel work in memory. Filter the sample files
and watch the search count as you accept an issuer or edit the query.
To give users appearance controls, add the
[runtime appearance panel](#change-mode-and-accent-at-runtime) to your settings window.

### Host validation and form values

Use this pattern when a path may point at a disconnected network share.
Create the controls after the application and keep them in your form.

```python
from pyqt_widget_kit import DirectoryLineEdit, FileLineEdit, OnOffButton, value_adapter

archive = FileLineEdit(
    mode="save", validation="external", confirm_overwrite=False, max_history=10,
)
cache = DirectoryLineEdit(editable=True)
ocr = OnOffButton()
archive.browseButton().setAccessibleName("Choose database")
archive.clearButton().setAccessibleName("Clear database path")
cache.lineEdit().setAccessibleName("Thumbnail cache")

fields = {"database": value_adapter(archive), "ocr": value_adapter(ocr)}
saved = {"database": "archive.sqlite3", "ocr": True}
draft = {}
for key, field in fields.items():
    field.changed.connect(lambda value, key=key: draft.update({key: value}))
    field.write(saved[key], notify=False)
assert not draft
```

- With `validation="external"`, the picker never probes the entered path.
  An explicit Browse opens a dialog. On Save, check the value in your app
  and call `archive.setForcedInvalid(True, reason=message)` on failure. A new path
  clears that error. Use `setForcedInvalid(False)` to clear it yourself.
  Here `isValid()` means the host has reported no error. It does not imply
  the file exists. Both pickers expose `browse()` and their inline controls.
- `confirm_overwrite=False` is useful when selecting an existing database
  to open. It suppresses the save dialog's overwrite question. The picker
  never writes a file. The default still asks for confirmation.
- Positive `max_history` enables per-field completion. Enter or
  `record_history()` remembers a path. Use `history()` and `set_history(paths)`
  to persist recent entries yourself. By default file validation is automatic,
  directories are read-only and history is off.
- `value_adapter(widget)` returns the same widget-owned adapter for each role.
  Read with `read()` and listen to `changed(value)`. A silent write suppresses
  only that adapter's notifications. Native signals, validation and dependent
  UI updates still run. The adapter follows the lifetime of the widget.
  Supported fields include text and path inputs, checkable buttons, spin boxes,
  sliders, ratings, combo boxes, pills and multi-selects. Combo boxes return
  text by default. In `role="data"`, writes look up item data, including
  `None` and `0`. Unknown IDs raise `ValueError`.

### One search per edit or selection

```python
from pyqt_widget_kit import RegexLineEdit, SearchableComboBox, value_adapter

query = RegexLineEdit(clear_button=True)
query.setRegexEnabled(False)
query.filterChanged.connect(lambda: print(query.isValid(), query.compiledRegex()))

issuer = SearchableComboBox(selection_only=True, empty_index=0)
issuer.addItem("All issuers", None)
issuer.addItem("Cabinet Lenoir", 42)
issuer.selectionCommitted.connect(lambda index: print(issuer.itemData(index)))
value_adapter(issuer, role="data").write(42, notify=False)
```

Use `filterChanged()` in place of connecting the same callback to several
text, mode and validity signals. It runs after validation. The optional Clear
button shares the inline layout and moves into overflow on narrow fields.
In selection-only mode, typing narrows suggestions. A confirmed choice emits
`selectionCommitted(index)`. Unmatched edits revert, and clearing selects
`empty_index` (default `-1`). Loading choices in code never commits a search.

Both `RegexLineEdit` and `StringFilterLineEdit` emit `filterChanged()` for
changes to filtering options. Use `textChanged(str)` for the text alone.

## Inputs and editable lists

Create these widgets after constructing a `QApplication`.

```python
from pyqt_widget_kit import FileLineEdit, FloatSlider, MultiSelectComboBox, RangeSlider

source = FileLineEdit(mode="open", extensions=["csv", "h5"])
output = FileLineEdit(mode="save", extensions=["csv"])
source.validityChanged.connect(print)

gain = FloatSlider(minimum=-12, maximum=12, value=3.5, decimals=1, step=0.1, suffix=" dB")
window = RangeSlider(minimum=0, maximum=120, values=(20, 85), suffix=" s")
gain.valueChanged.connect(print)
window.valuesChanged.connect(lambda low, high: print(low, high))

channels = MultiSelectComboBox(items=["Temperature", "Pressure", "Humidity"])
channels.setSelectedItems(["Temperature"])
channels.selectionChanged.connect(print)
```

- By default, `FileLineEdit` accepts typed paths and single local file drops. An empty
  field is valid. Open mode checks for an existing file. Save mode checks
  the parent directory and never writes a file. The save dialog appends
  a missing extension when exactly one is allowed. Check `text()` and
  `isValid()` before using the path. File checks run after a 180 ms pause
  in typing. Pressing Enter, leaving the field, calling `setText()` or
  checking `isValid()` completes pending validation immediately.
- File icons follow the extension regardless of case. SQLite databases
  such as `archive.sqlite3` and `registry.db` use the bundled
  [database icons](src/pyqt_widget_kit/svg/file-icons/README.md#database-files).
- Read or write sliders with `value()` and `setValue(x)`, or `values()` and
  `setValues(low, high)`. Both support `setRange`, `setDecimals`, `setSingleStep`
  and `setSuffix`. Use the arrow keys to step, Home and End to move to a
  limit, and Space to switch between range handles.
- `MultiSelectComboBox` uses unique option labels. Search filters the list.
  **Select matches** and **Clear matches** affect visible results only.
  Press Enter to toggle a match, Esc to close, or click a pill to remove it.
  The methods `selectAll()` and `clearSelection()` act on the full list.
  `selectedItems()` returns selections in their original order. Selected pills
  wrap to two rows by default. Tab to **+N more** and press Space to expand
  them. Long expanded selections scroll within the form. Use
  `max_pill_rows=None` to always show all pills. A standalone
  `PillSelector` shows all pills unless you call `setMaximumRows(n)`.
- `RegexLineEdit` and `StringFilterLineEdit` update their validity before
  emitting `textChanged`. An invalid filter matches no records. An empty or
  disabled filter matches every record. When space is tight, open **More
  options** in the regex field to change case or multiple-pattern settings.
- `SearchableComboBox` searches existing items. Accepting a suggestion emits
  `activated` once. Pressing Enter on free text leaves the list unchanged.
  The dropdown and filtered suggestions show up to 10 rows by default.
  Use `SearchableComboBox(max_visible_items=15)` or call `setMaxVisibleItems(15)`
  to change both limits. Try searching for `0999` in the gallery under
  **Menus & buttons** to see all measurements for one sensor.
- In `HistoryComboBox`, press Up to browse older entries and Down to return
  to the draft.

### ChatGPT Instant regex assistant (beta)

Run `python -m pyqt_widget_kit.gallery` and open **Files & filters**.
Under **ChatGPT Instant**, enter your OpenAI API key in the masked field.
The gallery uses it for this session and never saves it to settings.
If you have set `OPENAI_API_KEY`, leave the key field empty.

Focus the pattern field and press **Ctrl+Space** or click the lightbulb.
The panel opens with a copy of the active filter. Edit **Pattern** to see
**Match** or **No match** beside each sample as you type. Scroll through
100 local examples, including mixed case, different ID lengths and extra
suffixes. Change `^sensor_` to `^sensor_temp_` to narrow the results from
50 matches to 17. A syntax error disables **Apply** until you fix it.

To revise that draft, choose **Modify**, type “Require exactly three
digits at the end” and click **Ask AI**. The pattern `^sensor_temp_\d{3}$`
matches 12 examples. You can edit the response, undo it in **Pattern**,
or ask for another change. **Fix**, **Simplify** and
**Explain** also use the current draft. To start fresh, choose **Generate**
or **From examples**. The gallery's **Temperature sensors** button fills
in an example instruction.

![Regex assistant showing 12 matches out of 100 local samples using a simulated response](docs/themes/regex-assistant.png)

To enable the assistant in your own application, set `OPENAI_API_KEY` in
its environment and create the widget after constructing a `QApplication`.

```python
from pyqt_widget_kit import OpenAIRegexAssistant, RegexLineEdit

field = RegexLineEdit(assistant=OpenAIRegexAssistant(), clear_button=True)
field.setSamples(["sensor_temp_001", "sensor_temp_024", "sensor_pressure_003", "motor_speed_001"])
field.suggestionApplied.connect(print)
field.assistanceFailed.connect(print)
```

- The default model is [ChatGPT Instant (`chat-latest`)](https://developers.openai.com/api/docs/models/chat-latest).
  The provider calls the OpenAI Responses API over HTTPS with `store=False`.
  [API usage is billed separately from ChatGPT](https://developers.openai.com/api/docs/quickstart).
  You can supply a specific model with `model=` and an in-memory key with
  `api_key=`. Keep credentials out of source code and distributed applications.
- For [HTTP 429](https://help.openai.com/en/articles/5955604-troubleshooting-api-rate-limits-and-429-errors),
  the panel shows the recognized OpenAI error code. Wait for the suggested
  interval on a temporary rate limit. For quota or spending errors, check
  [API billing](https://platform.openai.com/account/billing/overview) and
  [limits](https://platform.openai.com/settings/organization/limits) for the
  organization and project that own the key. The widget never retries automatically.
- Only **Ask AI** or Enter in the instruction field sends the action,
  instruction, draft pattern and case and multiple-pattern settings to
  OpenAI. Examples typed into the instruction are sent too.
- The widget keeps the first 100 strings from `setSamples()` on your
  machine. After a 150 ms pause in typing, it checks them with Python
  `re.search` in a separate interpreter with a two-second timeout. The
  timeout only covers the preview. Omit samples in frozen applications
  without a Python interpreter.
- **Apply** commits the draft in one undoable edit and emits
  `filterChanged()` and `suggestionApplied(str)` once. **Esc** discards the
  draft. Editing the pattern, changing the request or dismissing the
  panel discards late AI replies. An API request already sent can still
  complete.
- Assistance is off by default and available in regex mode. The lightbulb
  moves to **More options** on narrow fields. Pass `None` to `setAssistant()`
  to remove it. To integrate a custom backend, supply a callable accepting a
  `RegexRequest` on a worker thread. Return a pattern string or
  `RegexSuggestion(pattern, explanation=message)`. **Explain** requires an
  explanation and keeps the current draft.

### Formatted inputs

Open **Formatted inputs** in the [gallery](docs/themes/formatted-inputs.png)
to try the seven `FormattedLineEdit` controls. Type or paste a shortcut and
press Enter or Tab. Each field keeps the original text while you edit and
formats it before `editingFinished` fires.

| Widget | Input | Formatted text | Python value from `value()` |
| --- | --- | --- | --- |
| `ExpressionLineEdit` | `100/3` | `33.333` | `33.333` |
| `QuantityLineEdit(target_unit="Hz")` | `2kHz` | `2000 Hz` | `2000.0` |
| `RangeListLineEdit` | `1,3,7-9` | `[1, 3, 7, 8, 9]` | `[1, 3, 7, 8, 9]` |
| `VectorLineEdit(dimensions=3)` | `(1;2;3)` | `(1, 2, 3)` | `(1.0, 2.0, 3.0)` |
| `DateLineEdit` | `2/6/26` | `02/06/2026` | `datetime.date(2026, 6, 2)` |
| `TimeLineEdit` | `930` | `09:30:00` | `datetime.time(9, 30)` |
| `DurationLineEdit` | `1h30` | `01:30:00` | `5400.0` seconds |

```python
from pyqt_widget_kit import DurationLineEdit, QuantityLineEdit, value_adapter

interval = QuantityLineEdit(target_unit="ms")
interval.setText("1.5s")
assert interval.value() == 1500
assert value_adapter(interval).read() == "1500 ms"

duration = DurationLineEdit("2h15m30s")
assert duration.value() == 8130
```

`text()` and `value_adapter()` read the current string, including a draft.
`setText()` and constructor text format immediately. A blank field is valid.
If an entry is invalid, the field preserves it for correction and marks it on
Enter or focus loss. `value()` returns `None` for blank or invalid input.
Check `isValid()` to distinguish them.

- **Expressions** support parentheses, `+`, `-`, `*`, `/`, `%`, `^` or `**`,
  `sqrt`, `abs`, `pi` and `e`. Both `2,5` and `2.5` work. The calculator
  rounds to three decimal places by default. Change this with
  `ExpressionLineEdit(decimals=6)`. Expressions are limited to 256 characters.
- **Quantities** accept a bare number in the target unit (default `ms`) or
  convert a compatible measurement. Use `setTargetUnit("s")` to convert a
  time field. Units are case-sensitive. Supported groups are time
  (`ns`, `µs`, `ms`, `s`, `min`, `h`), frequency (`mHz` through `GHz`),
  length (`nm`, `µm`, `mm`, `cm`, `m`, `km`), mass (`µg`, `mg`, `g`, `kg`),
  voltage (`µV`, `mV`, `V`, `kV`) and current (`µA`, `mA`, `A`, `kA`).
  You can type `u` for `µ`.
- **Integer ranges** include both ends in `1-5`. Python slices exclude the
  stop, so `0:10:2` gives `[0, 2, 4, 6, 8]`. Order and duplicates are
  preserved. Selections above 64 items keep their shorthand on screen.
  The maximum is 10,000 integers.
- **Vectors** accept commas, spaces or semicolons with optional parentheses
  or brackets. Use semicolons for decimal commas, as in `1,5; 2,5`.
  Omit `dimensions` to allow a variable number of coordinates.
- **Times** accept a 24-hour clock, including `9`, `9:5`, `930` and `143025`.
  **Durations** can exceed 24 hours. Enter seconds, `HH:MM[:SS]`, or units
  such as `90s`, `1.5h`, `2h15m30s` and `250ms`. Precision is one millisecond.

To define a new format, subclass `FormattedLineEdit` and override
`parseText(text)`. It receives trimmed, nonempty input and returns a pair
of display text and Python value. Accept the formatted text on subsequent
edits and raise `ValueError` on invalid input.

### Quick date entry

`DateLineEdit` is a plain `QLineEdit` with no calendar popup. Type or paste a
date, then press Enter or leave the field to expand it to `DD/MM/YYYY`.
Calling `setText()` formats the string immediately.

```python
from pyqt_widget_kit import DateLineEdit

field = DateLineEdit()
field.setText("2/6/26")
assert field.text() == "02/06/2026"
```

| Input order | Examples for 2 June |
| --- | --- |
| Day/month/year or day.month.year | `2/6`, `2/6/26`, `2.6.2026` |
| Year-month-day | `6-2`, `26-6-2`, `2026-06-02` |
| DDMM, DDMMYY or DDMMYYYY | `0206`, `020626`, `02062026` |

Omitting the year uses the current year. Two-digit years mean 2000 to 2099.
Invalid dates such as `31/4` stay visible for correction and `isValid()`
returns `False`. An empty field is valid. Try **Date** under **Values & choices**
in the gallery.

### Star ratings

`StarRatingWidget` defaults to five stars. Pass a positive integer as
`max_stars` to change the scale. The initial value is zero for an unrated item.

```python
from pyqt_widget_kit import StarRatingWidget

rating = StarRatingWidget()
score = StarRatingWidget(max_stars=10, value=7)
rating.valueChanged.connect(print)
rating.setValue(4)
```

Hover to preview a whole-star rating. Click or drag and release to commit it.
Use the arrow keys to step, End to select all stars, or Home to clear.
Read the current rating with `value()` and reset it with `clear()`.
See the [five- and ten-star examples](docs/themes/star-ratings.png) under
**Values & choices** in the gallery.

### Settings lists

`LineEditListWidget` displays one string per row. The application controls
insertion, including when the list is empty. Try **Excluded files** on the
gallery's **Editable lists** page.

![Excluded files with edit, duplicate and delete actions on the first row](docs/themes/settings-list.png)

```python
from pyqt_widget_kit import LineEditListWidget

patterns = LineEditListWidget(
    items=["**/.svn", "**/.hg", "**/.DS_Store", "**/Thumbs.db"],
    reorderable=False,
    read_only=False,
    actions=("edit", "duplicate", "delete"),
    fit_to_contents=True,
)
patterns.valuesChanged.connect(print)
patterns.addRow("**/__pycache__", row=0)
excluded_files = patterns.to_list()
```

- Connect an application action to `patterns.addAndEditRow` to append a blank
  row and focus it. Enter accepts the edit. Escape restores the previous text
  or discards a new row.
- Hover or focus a row to reveal its actions on the right, in the order
  supplied. Use `"remove"` for a minus icon or `"delete"` for a trash icon.
  Both remove the entry from the list and support undo. Neither touches files.
  With `"edit"`, use the pencil, double-click, F2 or Enter to edit. Omit
  `"edit"` for single-click editing or use `actions=()` to hide all actions.
- `setReorderable(True)` enables drag handles and Alt+Up or Alt+Down.
  `setReadOnly(True)` locks editing, row actions and reordering. You can
  still select and copy text, and the application can refresh the data.
- The height follows the rows by default. Call `setFixedHeight(120)` for a
  scrolling list. Toggle `setFitToContents(True)` and `setFitToContents(False)`
  to switch between content height and the previous height limits.
- Use `from_list(strings)` and `to_list()` to load and save settings, or
  `value_adapter(patterns)` for form integration. `valuesChanged` sends the
  current list on each change, including text while typing.

Row indices start at zero. Use `rowText(i)`, `setRowText(i, text)`,
`editRow(i)`, `duplicateRow(i)`, `removeRow(i)` and `moveRow(i, destination)`.
`addRow(text)` appends by default. Pass `row=i` to insert at a specific
position. `lineEdit(i)` keeps a live `QLineEdit` on that row for custom
configuration. Other rows create their editors on demand.

### Reorderable lists

The two lists below append when you omit the row number. Use `row=0` to
insert at the beginning. Click **Add row** in an empty list. Select a row
and press F2 or Enter to edit it. Use Alt+Up or Alt+Down to move the row,
or drag its handle. Delete removes the selected row when the list has focus.

Call `undo()` and `redo()` to reverse or repeat removals and moves. The list
accepts the platform undo and redo shortcuts when focused. Text editors keep
their own editing shortcuts. Clearing or replacing the list resets row history.

- `EditableStringListWidget` paints idle rows and creates editors on demand.
- `DynamicRowListWidget.from_list()` expects one value per editor in factory
  order. If a row cannot be restored, the existing rows stay intact. Spin
  box values must fit the configured range, and `QSpinBox` requires a whole
  number. Use combo labels, booleans for switches, plain strings for text
  editors and lists of labels for pill selections.
- For large lists with a uniform factory, use
  `DynamicRowListWidget(factory, lazy=True)`. The kit validates imports with
  one representative row and creates editors as rows scroll into view.
  Every factory call must return the same field types, choices and ranges.
  Store values that round-trip through `to_list()` and `from_list()`.
  Use eager mode for factories with per-row configuration or extra state.
  Calling `itemWidget(item)` keeps that row's editor alive.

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

For live inputs, submit arrays to `queue_points` on the GUI thread. The
default 33 ms timer groups updates by series and fits the plot once. Use
`auto_range=False` to preserve the current zoom. The synchronous
`add_points` method still returns indices immediately.

```python
figure.set_update_interval(50)
figure.queue_points([3.0], [5.0], series_name="Batch A", metadata=[{"filepath": "c.h5"}])
figure.flush_points()  # Optional when you need the new points immediately
```

Clearing the chart also discards pending points. Renaming a series keeps
its queued samples. By default, each series retains every point. Use
`ScatterFigureWidget(max_points=10_000)` to retain the newest 10,000 samples
per series. The limit also bounds pending batches. When older samples expire,
indices start at zero again. Use a metadata field for a stable sample ID.
`add_points()` returns the indices of newly added samples retained after trimming.

`BaseFigureWidget` includes a toolbar for changing the plot title, axis titles,
lines, and markers.

```python
from pyqt_widget_kit import BaseFigureWidget

figure = BaseFigureWidget()
figure.add_dataset([2.0, 3.5, 3.0], name="Measurements")
figure.set_titles(x="Sample", y="Value")
figure.show()
```

Hover over the chart or focus it and press **Alt+T** to reach the toolbar.
Use **Tab** to move between controls, **Space** to activate one, and **Esc**
to leave the toolbar. On narrow charts, open **More plot actions** for the
remaining controls. The gear opens plot options. **Auto range** fits the
visible series in one step.

`FigureSettingsPanel(figure)` creates a reusable control strip for either
figure class. Add it and the figure to the same layout. Pass
`orientation=Qt.Orientation.Vertical` to create a sidebar. Each control
updates only its setting. The panel follows `figure.settingsChanged` when
the toolbar, a second panel, or application code changes the plot.
See the [line chart](examples/base_figure_demo.py) and
[scatter plot](examples/scatter_figure_demo.py) examples.

`add_vertical_region(start, end, bounds=...)` takes data coordinates on
linear and log axes. The returned pyqtgraph item's `getRegion()` uses
view coordinates, which are base-10 exponents on log X.

## Icons

Import `icons` to use the bundled SVGs anywhere Qt accepts a `QIcon`.
Type `icons.` in your editor to browse the available names. Each call
returns a separate icon backed by cached artwork. The kit loads the SVG
when Qt first draws it.

```python
from PyQt6 import QtCore, QtGui, QtWidgets
from pyqt_widget_kit import Button, icons

app = QtWidgets.QApplication([])
window = QtWidgets.QMainWindow()
window.setWindowIcon(icons.analytics())
button = Button("Open folder", icon=icons.folder())
button.setIconSize(QtCore.QSize(24, 24))
window.setCentralWidget(button)
toolbar = window.addToolBar("Tools")
toolbar.addAction(QtGui.QAction(icons.edit(), "Edit", window))
toolbar.addAction(icons.trash(), "Delete")
toolbar.addAction(icons.settings(size=24), "Settings")
window.show()
app.exec()
```

- `icons.names()` lists the available Python names. Use `icons.get("folder_open")`
  for dynamic lookups, or call `icons.folder_open()` directly.
- Interface icons and monochrome file icons follow the application palette.
  Compare `icons.file_csv()` with `icons.file_csv_mono()`. Colored file icons
  retain their format colors and brighten on dark backgrounds.
- Set `color=` to a Qt color string or `QColor` to override the normal tint.
  The optional `size=` limits the icon's edge in logical pixels. Qt widgets
  still control the space they allocate with `setIconSize()`.

Open **Icons** in the [gallery](#quick-use) to search all 161 icons,
filter by category and preview sizes and colors. Select **Copy code** to
copy the import and the call for the selected icon.

![The icon gallery with search, preview controls and a Python example](docs/themes/icons.png)

### Custom and path-based icons

Use `IconButton(icons.folder(), tooltip="Browse")` for the bundled folder
icon. See [icons.md](icons.md)
for the list and chart icons and how to add artwork.

For a toolbar, use `IconButton(my_svg, tooltip="Expand", symbolic=True, variant="flat")`.
The icon follows the widget palette and display scale, including disabled
and checked states. Call `button.setIconSource(other_svg)` to swap artwork
without managing a paint event or reapplying a stylesheet. The tint choice
persists across swaps. Pass `symbolic=False` to show the original colors.
Custom files and `QIcon` objects keep their colors by default.

## Themes and stylesheets

**Existing applications** can construct kit widgets directly. They inherit the
host's Qt style, palette and font. Importing the package and creating controls
leave the application's appearance settings untouched.

**Application-wide styling** is opt-in. Set your Qt style and font first, then
call `apply_theme` on your existing `QApplication`. It replaces the palette and
stylesheet for open and future widgets. Layout margins set by the application
remain under its control.

```python
from pyqt_widget_kit import apply_theme, restore_theme

apply_theme(
    app, theme="system", density="compact", accent="blue",
)

# Later, in a settings handler
apply_theme(app, theme="dark")  # Keep the density, accent and extra QSS
apply_theme(app, theme="light", accent=None, error=None)  # Use default colors
restore_theme(app)  # Return to the palette and QSS saved on the first call
```

Choose `"light"`, `"dark"` or `"system"`. System mode follows Qt's color
scheme at startup and while running, with light as the fallback for an
unknown scheme. Choosing light or dark or calling `restore_theme(app)`
stops tracking system changes.

Use a name from `ACCENTS` (`teal`, `blue`, `plum`) for a shade that follows
light and dark backgrounds, or pass a hex color for a fixed choice.
`accent_color("blue", "dark")` returns the dark shade for a preview.
`THEMES` and `DENSITIES` supply the other choices shown by the gallery.
Application rules in `extra_qss` can reference the same tokens as the kit,
including `$border`, `$radius`, `$pad` and `$error`. The theme resolves them
again whenever the density or color scheme changes.

### Custom widgets

Use `style_role` for an app-specific component. It sets `kitRole`,
`kitVariant` and `kitSize` and refreshes the widget's style. Omit an optional
property or pass `None` to clear it. Scope the component's
rules to these properties in the application's `extra_qss`.

```python
from PyQt6 import QtCore, QtGui, QtWidgets
import pyqt_widget_kit as kit


class StatusLight(QtWidgets.QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        kit.style_role(self, "status", variant="live", size="small")

    def sizeHint(self):
        metrics = kit.design_metrics()
        side = metrics.height_for(self) if metrics is not None else self.fontMetrics().height()
        return QtCore.QSize(side, side)

    def paintEvent(self, event):
        super().paintEvent(event)
        tokens = kit.theme_tokens()
        with QtGui.QPainter(self) as painter:
            painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
            painter.setPen(QtCore.Qt.PenStyle.NoPen)
            painter.setBrush(QtGui.QColor(tokens.accent))
            radius = min(self.width(), self.height()) // 4
            painter.drawEllipse(self.rect().center(), radius, radius)


app = QtWidgets.QApplication([])
rules = """
QFrame[kitRole="status"][kitVariant="live"][kitSize="small"] {
    background: $base;
    border: $border solid $border_color;
    border-radius: $radius;
    padding: $pad;
}
"""
kit.apply_theme(app, theme="system", extra_qss=rules)
light = StatusLight()
light.show()
app.exec()
```

Read the immutable `ThemeTokens` snapshot inside `paintEvent` so repaints
pick up theme changes. Colors such as `base`, `text`, `muted`, `accent`,
`border_color` and `error` are strings accepted by `QColor`. The QSS dimensions
`border`, `radius`, `pad` and `gap` include `px`. For arithmetic use
`design_metrics()`. It returns `None` for native density and unthemed hosts,
where QSS dimensions use comfortable defaults. Before applying a theme and
after `restore_theme(app)`, colors follow the current application palette.

### Change mode and accent at runtime

Run this example on its own or call `layout.addWidget(appearance_panel(app))`
in your settings window. Use your existing `QApplication` so changes reach
both standard Qt controls and kit widgets in every open window.

The kit defines a default teal for each theme. The gallery offers Teal,
Blue and Plum as presets. Your app can pass any color string that `QColor`
accepts, such as `accent="#276cc9"`. The **Choose color** button opens
Qt's color picker and previews the selected accent.

```python
from PyQt6 import QtWidgets
import pyqt_widget_kit as kit


def appearance_panel(app):
    panel = QtWidgets.QWidget()
    form = kit.FormLayout(panel)

    mode = kit.ComboBox()
    for name in kit.THEMES:
        mode.addItem(name.title(), name)
    form.addRow("&Mode", mode)

    density = kit.ComboBox()
    for name in kit.DENSITIES:
        density.addItem(name.title(), name)
    density.setCurrentIndex(density.findData("comfortable"))
    form.addRow("&Density", density)

    choose = kit.Button("Choose color", variant="primary")
    reset = kit.Button("Theme default")
    buttons = kit.HBoxLayout()
    buttons.addWidget(choose)
    buttons.addWidget(reset)
    form.addRow("Accent", buttons)

    def update_appearance():
        kit.apply_theme(app, theme=mode.currentData(), density=density.currentData())

    def choose_accent():
        current = app.palette().highlight().color()
        color = QtWidgets.QColorDialog.getColor(current, panel, "Choose accent")
        if color.isValid():
            kit.apply_theme(app, theme=mode.currentData(), accent=color.name())

    mode.currentIndexChanged.connect(update_appearance)
    density.currentIndexChanged.connect(update_appearance)
    choose.clicked.connect(choose_accent)
    reset.clicked.connect(lambda: kit.apply_theme(app, theme=mode.currentData(), accent=None))
    update_appearance()
    return panel


if __name__ == "__main__":
    app = QtWidgets.QApplication([])
    app.setStyle("Fusion")
    window = appearance_panel(app)
    window.setWindowTitle("Appearance")
    window.show()
    app.exec()
```

The panel starts in **System** mode with **Comfortable** spacing. Omitting
`accent` when switching modes keeps the user's color. **Theme default**
passes `accent=None` to restore the current theme's accent. Canceling the
color dialog leaves the selection unchanged.

### Density and sizing

Sizes are in logical pixels. Qt handles display scaling. The row heights
below are minimums for single-line controls. They grow with larger fonts.
Changing colors alone leaves the geometry intact.

| Density | Row | Icon / inline icon | Layout gap | Outer margin | Section gap |
| --- | ---: | ---: | ---: | ---: | ---: |
| `dense` | 22 | 16 / 12 | 4 | 8 | 8 |
| `compact` | 26 | 16 / 14 | 8 | 12 | 16 |
| `comfortable` (default) | 32 | 18 / 16 | 10 | 16 | 20 |
| `native` | Qt | Qt | Qt | Qt | Qt |

The layout gap applies to the kit's layout classes. In **Dense** mode,
the gallery uses the same 4 px gap between controls and 8 px between
sections. Native mode retains the host style's geometry
for standard widgets, a 22 px kit icon button and a 16 px switch track.
Compare the [light](docs/themes/comparison-light.png),
[dark](docs/themes/comparison-dark.png) and
[native](docs/themes/comparison-native.png) references.

On Windows the OS style can paint pale menus and headers over a dark
application palette. If you want all Qt controls to follow the kit theme,
choose Fusion once at startup, before the first theme call.

```python
app.setStyle("Fusion")
apply_theme(app, theme="system", density="native")
```

The host chooses the base style and whether to use OS dialogs. When the
application stops using the theme, `restore_theme(app)` disconnects system
tracking and restores the original palette and stylesheet. The host's
choice of base style stays in place.

### Stylesheet order and overrides

Dense, compact and comfortable themes load `controls.qss`, `buttons.qss`,
`containers.qss`, `views.qss`, `menus.qss`, `scrollbars.qss`, then `widgets.qss`.
Native density keeps Qt sizes and loads `widgets.qss` and a tooltip color
rule. With Fusion, pills, panels, item views and multiline editors use the
same neutral border color as an unfocused line edit.

In every density, `extra_qss` comes last. Use targeted selectors with
sufficient specificity for app-specific overrides. Omitted options keep their
previous values across theme changes.
Pass `extra_qss=""` to clear overrides or `None` for either color to reset it.

### Visual checks

Run `python -m pyqt_widget_kit.gallery` and open **Qt comparison**. Switch
between **Host defaults**, **Kit only** and **Application theme** in the
sidebar. The other tabs show [standard controls](docs/themes/controls-light.png)
and [views and menus](docs/themes/views-dark.png). To regenerate the
reference images from an editable checkout, run `python tests/render_gallery.py`
with Segoe UI installed. It uses Qt Fusion, 9 pt at 96 DPI, and offscreen rendering.
The [native](docs/themes/inputs-native.png), [dense](docs/themes/inputs-dense.png),
[compact](docs/themes/inputs-compact.png)
and [comfortable](docs/themes/inputs-comfortable.png) input references cover
a narrow invalid regex, dark file icons, a long selection and mirrored pills.

Run `python tests/render_gallery.py --check` to compare the reference images
without overwriting them. Use the same Qt version and fonts for pixel comparisons.
Run `python tests/benchmark_widgets.py` for median timings over three local runs
of pill removal, list construction and queued scatter updates.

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

GitHub releases include the changelog entry and a summary of merged pull
requests. Use labels such as `breaking-change`, `enhancement`, `bug`,
`documentation`, and `dependencies` to group changes in the release notes.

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
