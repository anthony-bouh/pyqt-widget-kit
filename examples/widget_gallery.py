"""Launch the interactive gallery from an installed or editable checkout."""

import runpy


if __name__ == "__main__":
    runpy.run_module("pyqt_widget_kit.gallery", run_name="__main__")
