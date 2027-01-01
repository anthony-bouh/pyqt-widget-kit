"""Integration tests for the opt-in regex assistant, without a model installation."""

from __future__ import annotations

import json
import os
import threading
from unittest.mock import patch

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6 import QtCore, QtWidgets
from PyQt6.QtCore import Qt
from PyQt6.QtTest import QSignalSpy, QTest

from pyqt_widget_kit import (
    OpenAIRegexAssistant, RegexLineEdit, RegexRequest, RegexSuggestion, value_adapter,
)


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


@pytest.fixture
def field(app):
    widget = RegexLineEdit(multi_regex_enabled=True, clear_button=True)
    widget.setText("old")
    widget.resize(600, widget.sizeHint().height())
    widget.show()
    app.processEvents()
    yield widget
    widget.close()
    widget.deleteLater()
    app.sendPostedEvents(None, QtCore.QEvent.Type.DeferredDelete)


def wait_for(predicate):
    timer = QtCore.QElapsedTimer()
    timer.start()
    while not predicate() and timer.elapsed() < 5000:
        QTest.qWait(10)
    assert predicate()


def test_opt_in_and_overflow(app, field):
    assert field.assistantButton() is None
    field.showAssistant()
    assert field._assistant_popup is None
    field.setAssistant(lambda request: "abc")
    field.resize(140, field.height())
    app.processEvents()
    assert field.assistantButton().isHidden()
    field._overflow.click()
    action = next(a for a in field._menu.actions() if a.text() == "Regex assistant")
    field._menu.close()
    action.trigger()
    popup = field._assistant_popup
    assert popup.isVisible() and not popup.preview.isEnabled()
    QTest.keyClick(popup.prompt, Qt.Key.Key_Escape)
    assert not popup.isVisible() and field.text() == "old"
    field.setRegexEnabled(False)
    assert not field.assistantButton().isEnabled()
    field.showAssistant("test")
    assert not popup.isVisible()
    field.setRegexEnabled(True)
    field.setAssistant(None)
    assert field.assistantButton() is None
    QTest.keyClick(field.lineEdit(), Qt.Key.Key_Escape)
    assert field.text() == ""


def test_preview_is_local_async_and_apply_is_one_undoable_change(field):
    calls = []

    def provider(request):
        calls.append((request, threading.get_ident()))
        return RegexSuggestion(r"^temp_\d+$;^rpm$", explanation="<b>Two alternatives</b>")

    field.setAssistant(provider)
    field.setSamples(["TEMP_02", "pressure", "rpm", "TEMP_02_extra"])
    field.setCaseSensitivity(False)
    changes = QSignalSpy(field.filterChanged)
    texts = QSignalSpy(field.textChanged)
    accepted = QSignalSpy(field.suggestionApplied)
    QTest.keyClick(field.lineEdit(), Qt.Key.Key_Space, Qt.KeyboardModifier.ControlModifier)
    popup = field._assistant_popup
    popup.prompt.setText("Match temperature sensors and rpm")
    assert popup.isVisible() and popup.preview.isEnabled() and not calls
    QTest.keyClick(popup.prompt, Qt.Key.Key_Return)
    wait_for(popup.preview.isEnabled)
    assert len(calls) == 1
    request, thread = calls[0]
    assert thread != threading.get_ident()
    assert request == RegexRequest("Modify", popup.prompt.text(), "old", False, True)
    assert popup.pattern.text() == r"^temp_\d+$;^rpm$"
    assert popup.message.text() == "<b>Two alternatives</b>"
    assert popup.message.textFormat() == Qt.TextFormat.PlainText
    assert popup.count.text() == "2 of 4 match"
    assert [popup.results.topLevelItem(i).text(1) for i in range(4)] == [
        "Match", "No match", "Match", "No match",
    ]
    assert len(changes) == len(texts) == len(accepted) == 0
    assert value_adapter(field).read() == "old" and field.compiledRegex().pattern == "old"
    popup.apply.click()
    assert field.text() == r"^temp_\d+$;^rpm$"
    assert len(changes) == len(texts) == len(accepted) == 1 and accepted[0] == [field.text()]
    assert field.compiledRegex().search("RPM") and not popup.isVisible()
    field.lineEdit().undo()
    assert field.text() == "old" and len(changes) == 2


def test_live_draft_checks_samples_without_requesting_ai(field, api):
    field.setAssistant(OpenAIRegexAssistant())
    field.setCaseSensitivity(False)
    field.setSamples(["OLD", "Temp_02", "rpm", "TEMP_extra"])
    changes = QSignalSpy(field.filterChanged)
    errors = QSignalSpy(field.assistanceFailed)
    field.showAssistant("an unsent instruction")
    popup = field._assistant_popup
    assert popup.pattern.text() == "old" and not popup.pattern.isReadOnly()
    wait_for(lambda: popup.count.text() == "1 of 4 match")
    assert not popup.apply.isEnabled() and popup.results.topLevelItem(0).font(1).bold()

    popup.pattern.setFocus()
    popup.pattern.selectAll()
    QTest.keyClicks(popup.pattern, "[")
    assert not popup.apply.isEnabled()
    wait_for(popup.pattern.isInvalid)
    assert "Invalid pattern" in popup.message.text() and popup.message.property("variant") == "error"
    assert all(popup.results.topLevelItem(i).text(1) == "—" for i in range(4))
    assert not popup.apply.isEnabled() and not len(errors)

    popup.pattern.selectAll()
    draft = r"^temp_\d+$;^rpm$"
    QTest.keyClicks(popup.pattern, draft)
    QTest.keyClick(popup.pattern, Qt.Key.Key_Return)
    wait_for(lambda: popup.count.text() == "2 of 4 match")
    assert not popup.pattern.isInvalid() and popup.apply.isEnabled()
    assert popup.pattern.cursorPosition() == len(draft)
    assert not popup.results.topLevelItem(0).font(1).bold()
    assert [popup.results.topLevelItem(i).text(1) for i in range(4)] == [
        "No match", "Match", "Match", "No match",
    ]
    assert not len(changes) and field.text() == "old"
    api.assert_not_called()
    popup.apply.click()
    assert field.text() == draft and len(changes) == 1
    field.lineEdit().undo()
    assert field.text() == "old"


def test_manual_and_ai_edits_share_the_draft_and_undo_history(field):
    requests = []

    def provider(request):
        requests.append(request)
        return "[0-9]" if request.action == "Fix" else request.pattern + "$"

    field.setText("")
    field.setAssistant(provider)
    field.setSamples(["1", "12", "1a", "a"])
    field.showAssistant()
    popup = field._assistant_popup
    assert popup.action.currentText() == "Generate"
    popup.action.setCurrentText("Fix")
    assert not popup.preview.isEnabled()
    popup.pattern.setText("[0-9")
    wait_for(popup.pattern.isInvalid)
    popup.preview.click()
    wait_for(popup.preview.isEnabled)
    assert requests == [RegexRequest("Fix", "", "[0-9", True, True)]
    assert popup.pattern.text() == "[0-9]" and not popup.pattern.isInvalid()
    assert popup.count.text() == "3 of 4 match"

    popup.pattern.setCursorPosition(0)
    QTest.keyClicks(popup.pattern, "^")
    popup.action.setCurrentText("Modify")
    popup.prompt.setText("Require the end of the string")
    popup.preview.click()
    wait_for(popup.preview.isEnabled)
    assert requests[-1] == RegexRequest("Modify", popup.prompt.text(), "^[0-9]", True, True)
    assert popup.pattern.text() == "^[0-9]$" and popup.count.text() == "1 of 4 match"
    popup.pattern.undo()
    wait_for(lambda: popup.count.text() == "3 of 4 match")
    assert popup.pattern.text() == "^[0-9]" and popup.apply.isEnabled()
    popup.pattern.setText("^[0-9]{2}$")
    assert not popup.apply.isEnabled()
    wait_for(popup.apply.isEnabled)
    assert popup.count.text() == "1 of 4 match" and popup.results.topLevelItem(1).text(1) == "Match"
    assert len(requests) == 2 and not field.text()
    popup.apply.click()
    assert field.text() == "^[0-9]{2}$"


def test_clearing_draft_matches_all_and_cancel_preserves_filter(field):
    field.setAssistant(lambda request: "unused")
    field.setSamples(["old", "new"])
    field.showAssistant()
    popup = field._assistant_popup
    popup.pattern.clear()
    wait_for(lambda: popup.count.text() == "2 of 2 match")
    assert popup.apply.isEnabled()
    QTest.keyClick(popup.pattern, Qt.Key.Key_Escape)
    assert field.text() == "old" and not popup.isVisible()
    field.showAssistant()
    assert popup.pattern.text() == "old"
    popup.pattern.clear()
    wait_for(popup.apply.isEnabled)
    popup.apply.click()
    assert not field.text() and field.isValid()
    field.lineEdit().undo()
    assert field.text() == "old"


def test_repair_and_explain(field):
    field.setText("[")
    field.setAssistant(lambda request: RegexSuggestion("[0-9]", explanation="An ASCII digit."))
    field.assistantButton().click()
    popup = field._assistant_popup
    assert popup.action.currentText() == "Fix" and popup.preview.isEnabled()
    popup.preview.click()
    wait_for(popup.preview.isEnabled)
    assert not field.isValid() and popup.apply.isEnabled()
    popup.apply.click()
    assert field.isValid() and field.text() == "[0-9]"
    field.setAssistant(lambda request: RegexSuggestion("unexpected change", explanation="An ASCII digit."))
    field.showAssistant()
    popup = field._assistant_popup
    popup.action.setCurrentText("Explain")
    popup.preview.click()
    wait_for(popup.preview.isEnabled)
    assert popup.message.text() == "An ASCII digit."
    assert popup.pattern.text() == field.text() and not popup.apply.isEnabled()
    popup.cancel.click()
    assert field.text() == "[0-9]"


@pytest.mark.parametrize("reply", ["[", " ", ";;", "one\ntwo", "x" * 2049, None, RuntimeError("offline")])
def test_bad_replies_and_retry_leave_the_actual_filter_valid(field, reply):
    def provider(request):
        if request.instruction == "retry":
            return "next"
        if isinstance(reply, Exception):
            raise reply
        return reply

    field.setAssistant(provider)
    errors = QSignalSpy(field.assistanceFailed)
    changes = QSignalSpy(field.filterChanged)
    field.showAssistant("ask")
    popup = field._assistant_popup
    popup.preview.click()
    wait_for(popup.preview.isEnabled)
    assert len(errors) == 1 and errors[0][0] and popup.message.property("variant") == "error"
    assert not popup.apply.isEnabled() and popup.pattern.text() == "old"
    popup.prompt.setText("retry")
    popup.preview.click()
    wait_for(popup.preview.isEnabled)
    assert popup.pattern.text() == "next" and popup.apply.isEnabled()
    popup.prompt.setText("different question")
    assert popup.apply.isEnabled() and popup.pattern.text() == "next"
    assert field.text() == "old" and field.isValid() and not len(changes)


def test_delayed_response_is_discarded_after_edit_or_dismissal(field):
    started = threading.Event()
    release = threading.Event()

    def provider(request):
        started.set()
        release.wait(5)
        return request.instruction

    field.setAssistant(provider)
    field.showAssistant("obsolete")
    popup = field._assistant_popup
    popup.preview.click()
    try:
        wait_for(started.is_set)
        assert not popup.preview.isEnabled()
        popup.prompt.setText("edited")
        popup.cancel.click()
        field.showAssistant("fresh")
    finally:
        release.set()
    assert QtCore.QThreadPool.globalInstance().waitForDone(3000)
    QTest.qWait(20)
    assert popup.isVisible() and popup.pattern.text() == "old" and not popup.apply.isEnabled()
    popup.preview.click()
    wait_for(popup.preview.isEnabled)
    assert popup.pattern.text() == "fresh" and popup.apply.isEnabled()
    field.setCaseSensitivity(False)
    assert not popup.isVisible()
    popup.apply.click()
    assert field.text() == "old"
    field.showAssistant("other")
    field.setTextWithoutValidation("external")
    assert not popup.isVisible() and field.text() == "external"


@pytest.mark.parametrize("source", ["AI", "samples"])
def test_slow_results_never_overwrite_a_newer_draft(field, source):
    started = threading.Event()
    release = threading.Event()

    def delay():
        started.set()
        release.wait(5)

    def provider(request):
        delay()
        return "obsolete"

    def check(pattern, samples):
        if source == "samples" and pattern.pattern == "old":
            delay()
        return [pattern.pattern == sample for sample in samples]

    field.setSamples(["old", "new"])
    field.setAssistant(provider)
    with patch("pyqt_widget_kit.composite._regex_preview._match_samples", side_effect=check):
        field.showAssistant("an earlier request")
        popup = field._assistant_popup
        try:
            if source == "AI":
                popup.preview.click()
            wait_for(started.is_set)
            popup.pattern.setText("new")
        finally:
            release.set()
        assert QtCore.QThreadPool.globalInstance().waitForDone(3000)
        wait_for(popup.apply.isEnabled)
        assert popup.pattern.text() == "new" and popup.count.text() == "1 of 2 match"
        assert popup.results.topLevelItem(1).text(1) == "Match"
        assert popup.preview.isEnabled() and field.text() == "old"


def test_failed_ai_request_keeps_valid_manual_draft(field):
    field.setAssistant(lambda request: "[")
    field.setSamples(["old", "new"])
    field.showAssistant("change it")
    popup = field._assistant_popup
    popup.pattern.setText("new")
    popup.preview.click()
    wait_for(popup.apply.isEnabled)
    assert popup.pattern.text() == "new" and not popup.pattern.isInvalid()
    assert popup.count.text() == "1 of 2 match"
    assert "Invalid suggested pattern" in popup.message.text()
    popup.apply.click()
    assert field.text() == "new"


def test_widget_disposal_during_request(app):
    started = threading.Event()
    release = threading.Event()

    def provider(request):
        started.set()
        release.wait(5)
        raise RuntimeError("Late failure")

    widget = RegexLineEdit(assistant=provider)
    errors = QSignalSpy(widget.assistanceFailed)
    widget.show()
    widget.showAssistant("digits")
    widget._assistant_popup.preview.click()
    try:
        wait_for(started.is_set)
        widget.deleteLater()
        app.sendPostedEvents(widget, QtCore.QEvent.Type.DeferredDelete)
    finally:
        release.set()
    assert QtCore.QThreadPool.globalInstance().waitForDone(3000)
    app.processEvents()
    assert len(errors) == 0


@pytest.fixture
def api():
    with patch("pyqt_widget_kit.composite.regex_assistant.HTTPSConnection") as connection:
        response = connection.return_value.getresponse.return_value
        response.status = 200
        result = json.dumps({"pattern": r"^sensor_temp_\d{3}$", "explanation": "Three-digit ID."})
        response.read.return_value = json.dumps({
            "status": "completed",
            "output": [
                {"type": "reasoning", "summary": []},
                {"type": "message", "content": [{"type": "output_text", "text": result}]},
            ],
        }).encode()
        yield connection


def test_chatgpt_instant_sends_only_explicit_request(api, field, monkeypatch):
    provider = OpenAIRegexAssistant(timeout=7)
    field.setAssistant(provider)
    field.setSamples(["sensor_temp_951", "private pressure reading"])
    field.setCaseSensitivity(False)
    field.showAssistant("Match temperature sensors")
    popup = field._assistant_popup
    popup.pattern.setText("^sensor_")
    popup.action.setCurrentText("Modify")
    popup.prompt.setText("Match temperature sensors with three digits")
    wait_for(lambda: popup.count.text() == "1 of 2 match")
    assert not api.called
    monkeypatch.setenv("OPENAI_API_KEY", "test-token")
    popup.preview.click()
    wait_for(popup.preview.isEnabled)
    assert popup.count.text() == "1 of 2 match", popup.message.text()
    assert popup.pattern.text() == r"^sensor_temp_\d{3}$" and popup.message.text() == "Three-digit ID."
    assert field.text() == "old"
    api.assert_called_once_with("api.openai.com", timeout=7)
    api.return_value.close.assert_called_once()
    method, path, data, headers = api.return_value.request.call_args.args
    assert (method, path, headers["Content-Type"]) == ("POST", "/v1/responses", "application/json")
    assert headers["Authorization"] == "Bearer test-token"
    assert all(value not in data for value in ("test-token", "sensor_temp_951", "private pressure reading"))
    body = json.loads(data)
    assert body["model"] == "chat-latest" and body["store"] is False
    format_ = body["text"]["format"]
    assert format_["type"] == "json_schema" and format_["strict"] is True
    assert format_["schema"]["required"] == ["pattern", "explanation"]
    assert format_["schema"]["additionalProperties"] is False
    assert json.loads(body["input"]) == {
        "action": "Modify", "instruction": popup.prompt.text(), "pattern": "^sensor_",
        "case_sensitive": False, "multiple": True,
    }
    popup.apply.click()
    assert field.compiledRegex().search("SENSOR_TEMP_951")


def test_openai_key_required_before_network_access(api, field, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    field.setAssistant(OpenAIRegexAssistant())
    field.showAssistant("Generate an ID")
    popup = field._assistant_popup
    popup.preview.click()
    wait_for(popup.preview.isEnabled)
    assert "OPENAI_API_KEY" in popup.message.text()
    assert field.text() == "old" and not popup.apply.isEnabled()
    with pytest.raises(ValueError, match="invalid characters"):
        OpenAIRegexAssistant(api_key="invalid\nheader")(RegexRequest("Generate", "ID", "", True, False))
    api.assert_not_called()


@pytest.mark.parametrize("status, data, error", [
    (400, b"", "rejected the request"),
    (401, b"private-test-key", "rejected the API key"),
    (403, b"", "permissions"),
    (404, b"", "model is unavailable"),
    (429, b"", "quota"),
    (503, b"", "HTTP 503"),
    (200, b"not JSON", "invalid suggestion"),
    (200, b'{"status":"incomplete","output":[]}', "incomplete"),
    (200, b'{"status":"completed","output":[]}', "invalid suggestion"),
    (200, b'{"status":"completed","output":[{"type":"message","content":[{"type":"refusal"}]}]}', "declined"),
    (TimeoutError(), b"", "timed out"),
    (ConnectionRefusedError(), b"", "reach OpenAI"),
])
def test_openai_errors_never_expose_keys(api, status, data, error):
    client = api.return_value
    if isinstance(status, Exception):
        client.request.side_effect = status
    else:
        client.getresponse.return_value.status = status
        client.getresponse.return_value.read.return_value = data
    provider = OpenAIRegexAssistant(api_key="private-test-key")
    with pytest.raises((ValueError, RuntimeError), match=error) as exc:
        provider(RegexRequest("Generate", "digits", "", True, False))
    assert "private-test-key" not in repr(provider) + str(exc.value)
    client.close.assert_called_once()


@pytest.mark.parametrize("code,label", [
    ("credit_balance_exhausted", "API credits"),
    ("api_key_spend_limit_exceeded", "API key reached"),
    ("project_spend_limit_exceeded", "project reached"),
    ("organization_spend_limit_exceeded", "organization reached its spend limit"),
    ("organization_usage_limit_exceeded", "organization reached its API usage limit"),
    ("billing_hard_limit_reached", "spend limit"),
    ("insufficient_quota", "API quota"),
    (None, "API quota"),
])
def test_quota_reason_takes_priority_over_broad_type_and_retry_header(api, code, label):
    response = api.return_value.getresponse.return_value
    response.status = 429
    response.getheader.return_value = "30"
    response.read.return_value = json.dumps({"error": {
        "code": code, "type": "insufficient_quota", "message": "private-key and account details",
    }}).encode()
    with pytest.raises(RuntimeError) as exc:
        OpenAIRegexAssistant(api_key="private-key")(RegexRequest("Generate", "digits", "", True, False))
    message = str(exc.value)
    assert (code or "insufficient_quota") in message and label in message
    assert "private-key" not in message and "trying again" not in message
    api.return_value.request.assert_called_once()


@pytest.mark.parametrize("headers, advice", [
    ({"Retry-After": "17"}, "17 s"),
    ({"retry-after-ms": "2200", "Retry-After": "9"}, "3 s"),
    ({"retry-after-ms": "invalid", "Retry-After": "0.3"}, "1 s"),
    ({"Retry-After": "Thu, 01 Jan 1970 00:01:00 GMT"}, "10 s"),
    ({"Retry-After": "malformed"}, "Pause"),
    ({"Retry-After": "nan"}, "Pause"),
    ({}, "Pause"),
])
def test_rate_limit_reports_wait_without_auto_retry(api, headers, advice):
    response = api.return_value.getresponse.return_value
    response.status = 429
    response.getheader.side_effect = headers.get
    response.read.return_value = b'{"error":{"code":"rate_limit_exceeded","type":"tokens"}}'
    with patch("pyqt_widget_kit.composite.regex_assistant.time.time", return_value=50):
        with pytest.raises(RuntimeError) as exc:
            OpenAIRegexAssistant(api_key="test-key")(RegexRequest("Generate", "ID", "", True, False))
    assert "token rate limit" in str(exc.value) and advice in str(exc.value)
    api.return_value.request.assert_called_once()


@pytest.mark.parametrize("error, expected", [
    ({"type": "rate_limit_error", "code": "slow_down"}, "slow_down"),
    ({"type": "requests", "code": None}, "request rate limit"),
    ({"type": "private-type", "code": "private-code", "message": "private-key"}, "unclear"),
    ({"code": ["private-key"]}, "unclear"),
    (None, "unclear"),
])
def test_429_in_popup_keeps_filter_and_redacts_unknown_fields(field, api, error, expected):
    response = api.return_value.getresponse.return_value
    response.status = 429
    response.read.return_value = json.dumps({"error": error}).encode()
    field.setAssistant(OpenAIRegexAssistant(api_key="private-key"))
    errors = QSignalSpy(field.assistanceFailed)
    field.showAssistant("digits")
    popup = field._assistant_popup
    popup.preview.click()
    wait_for(lambda: len(errors) == 1)
    message = popup.message.text()
    assert message == errors[0][0] and expected in message and "private" not in message
    assert field.text() == "old" and field.isValid() and not popup.apply.isEnabled()
    api.return_value.request.assert_called_once()


def test_gallery_previews_100_local_samples_and_uses_masked_session_key(app, api, monkeypatch):
    from pyqt_widget_kit import Button
    from pyqt_widget_kit.gallery import WidgetGallery

    monkeypatch.setenv("OPENAI_API_KEY", "environment-test-key")
    gallery = WidgetGallery()
    try:
        gallery.show()
        gallery.navigation.button(1).click()
        app.processEvents()
        page = gallery.pages.currentWidget()
        key = next(w for w in page.findChildren(QtWidgets.QLineEdit) if w.accessibleName() == "OpenAI API key")
        query = next(w for w in page.findChildren(RegexLineEdit) if w.assistantButton())
        assert key.echoMode() == QtWidgets.QLineEdit.EchoMode.Password
        assert not key.text() and "OPENAI_API_KEY" in key.placeholderText()
        key.setText("gallery-test-key")
        assert key.text() not in key.displayText() and key.text() not in gallery.status.text()
        next(w for w in page.findChildren(Button) if w.text() == "Temperature sensors").click()
        popup = query._assistant_popup
        assert popup.isVisible() and popup.prompt.text() and not api.called
        results = popup.results
        assert results.topLevelItemCount() == 100
        assert len({results.topLevelItem(i).text(0) for i in range(100)}) == 100
        wait_for(lambda: popup.count.text() == "50 of 100 match")
        assert results.verticalScrollBar().maximum() > 0
        assert results.topLevelItem(99).text(1) == "Match"
        popup.pattern.setText("^sensor_temp_")
        wait_for(lambda: popup.count.text() == "17 of 100 match")
        assert not api.called
        popup.preview.click()
        wait_for(popup.preview.isEnabled)
        assert popup.count.text() == "12 of 100 match"
        assert results.topLevelItem(99).text(1) == "No match"
        assert api.return_value.request.call_args.args[3]["Authorization"] == "Bearer gallery-test-key"
        popup.cancel.click()
        key.clear()
        query.showAssistant("one more")
        popup = query._assistant_popup
        popup.preview.click()
        wait_for(popup.preview.isEnabled)
        assert api.return_value.request.call_args.args[3]["Authorization"] == "Bearer environment-test-key"
        popup.cancel.click()
    finally:
        gallery.close()
        gallery.deleteLater()
        app.sendPostedEvents(gallery, QtCore.QEvent.Type.DeferredDelete)
