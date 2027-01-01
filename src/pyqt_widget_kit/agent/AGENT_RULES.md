# Build the UI with PyQt Widget Kit

## Choose components before writing code

- Import kit symbols only from the root with `import pyqt_widget_kit as kit` or `from pyqt_widget_kit import Button, icons`.
- Consult `kit.API_GROUPS` or the adjacent `catalog.json` for component choices, signatures, signals and icon names.
- Use kit controls and layouts wherever available. Reserve PyQt6 imports for unwrapped types such as `QApplication`, `QMainWindow` and `QWidget`.
- Use `VBoxLayout`, `HBoxLayout`, `GridLayout`, `FormLayout` or `FlowLayout` to follow density changes.
- Pass optional configuration by keyword. Let the kit handle margins, spacing, heights and colors.
- Choose `EditableStringListWidget` for simple reorderable strings, `LineEditListWidget` for configurable row actions and insertion, or `DynamicRowListWidget` for a factory of mixed editors.
- Choose `DateLineEdit` for dates, `TimeLineEdit` for clock times and `DurationLineEdit` for elapsed seconds.
- Choose `ExpressionLineEdit` for arithmetic, `QuantityLineEdit` for unit conversion, `RangeListLineEdit` for integer ranges or `VectorLineEdit` for coordinates.
- Subclass `FormattedLineEdit` and implement `parseText()` only for a new input format.

## Set appearance at application startup

- Call `kit.apply_theme(app, theme="system", density="compact", accent="blue")` after creating the application to opt in. Skip this call to retain host styling.
- Select names from `kit.THEMES`, `kit.DENSITIES` and `kit.ACCENTS`. Call `kit.restore_theme(app)` to return to the host palette and stylesheet.
- Set `variant=` on `Button` and `IconButton` to `"default"`, `"primary"`, `"danger"`, `"flat"` or `"subtle"`.
- Set `variant=` on `Label` to `"default"`, `"title"`, `"section"`, `"caption"` or `"error"`.
- Use `kit.set_invalid(widget, invalid)` for validation feedback.
- Use `icons.<name>()` such as `icons.folder_open()` for palette-aware icons. Check `icons.names()` or use `icons.get(name)` for dynamic lookups.
- Avoid local `setStyleSheet()` calls, hard-coded hex colors and per-widget theme overrides.

## Connect application logic

- Bind each supported field with `field = kit.value_adapter(widget)`. Read with `field.read()`, write with `field.write(value)` and connect `field.changed`.
- Choose `role="data"` for combo item IDs. Pass `notify=False` to `write()` to mute adapter notifications during a load.
- Read `value()` for parsed formatted input. Use `text()` or the adapter for the editable string.
- Connect `filterChanged` on `RegexLineEdit` and `StringFilterLineEdit` to refresh results once after validation.
- Connect `SearchableComboBox.selectionCommitted` for user choices by source index.
- Connect `valuesChanged` for the list of strings from either string list widget or the two endpoints from `RangeSlider`.
- Use `toggled` for checked-state changes and `clicked` for actions.

## Extend only for genuinely custom widgets

- Assign a role with `kit.style_role(widget, "meter", variant="warning", size="small")`. Clear optional properties by passing `None`.
- Scope custom rules to selectors such as `[kitRole="meter"][kitVariant="warning"][kitSize="small"]` in `kit.apply_theme(app, theme="system", extra_qss=rules)`.
- Use `$border`, `$radius`, `$pad` and `$error` in those rules. Treat `$border` as a width.
- Read fresh colors inside `paintEvent` with `QtGui.QColor(kit.theme_tokens().accent)`. Use `kit.theme_tokens().border_color` for outlines.
- Read `metrics = kit.design_metrics()`. Use `metrics.height_for(widget)` only when `metrics is not None`. Keep Qt sizing for native density and unthemed hosts.
- Run `python -m pyqt_widget_kit.check <paths...>` on downstream UI code. Mark only intentional custom or brand exceptions with an inline `# kit: allow-raw`.
