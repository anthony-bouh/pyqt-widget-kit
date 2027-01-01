"""Verify that installed agent guidance describes the current root API."""

import ast
import json
from typing import get_args

import pyqt_widget_kit as kit
from pyqt_widget_kit.agent.build_catalog import build_catalog


def test_agent_guide_is_readable():
    guide = kit.agent_guide_path()
    assert guide.name == "AGENT_RULES.md"
    rules = guide.read_text(encoding="utf-8")
    assert 0 < len(rules.splitlines()) < 120
    for term in (
        "pyqt_widget_kit", "apply_theme", "variant=", "value_adapter", "filterChanged",
        "selectionCommitted", "valuesChanged", "icons.<name>()", "style_role", "theme_tokens",
    ):
        assert term in rules


def test_bundled_catalog_is_current():
    path = kit.agent_guide_path().with_name("catalog.json")
    assert json.loads(path.read_text(encoding="utf-8")) == build_catalog(), (
        "Run python -m pyqt_widget_kit.agent.build_catalog to refresh catalog.json"
    )


def test_catalog_describes_public_choices_and_inherited_signals():
    catalog = build_catalog()
    assert catalog["themes"] == list(kit.THEMES)
    assert catalog["densities"] == list(kit.DENSITIES)
    assert catalog["accents"] == list(kit.ACCENTS)
    assert catalog["icons"] == list(kit.icons.names())
    symbols = catalog["symbols"]
    assert set(symbols) == set(kit.__all__)
    for group, members in kit.API_GROUPS.items():
        for name, notes in members.items():
            assert symbols[name]["group"] == group
            assert symbols[name]["purpose"] == notes["purpose"]
            assert symbols[name]["when_to_use"] == notes["when_to_use"]
    assert symbols["ButtonVariant"]["choices"] == list(get_args(kit.ButtonVariant))
    assert "auto" in symbols["ButtonSize"]["type"]
    assert "variant" in symbols["Button"]["signature"]
    assert "RegexRequest" in symbols["RegexProvider"]["type"]
    assert "mode" in symbols["FigureSettings"]["fields"]
    for name, info in symbols.items():
        if info["signature"] is not None:
            ast.parse(f"def {name}{info['signature']}: ...")
    assert symbols["apply_theme"]["docstring"]
    assert "filterChanged" in symbols["RegexLineEdit"]["signals"]
    assert "selectionCommitted" in symbols["SearchableComboBox"]["signals"]
    assert "valuesChanged" in symbols["EditableStringListWidget"]["signals"]
    assert "clicked" in symbols["Button"]["signals"]
