"""On-demand assistant panel for RegexLineEdit."""

from __future__ import annotations

from typing import TYPE_CHECKING

from PyQt6 import QtCore, QtGui, QtWidgets
from PyQt6.QtCore import Qt

from ..controls.buttons import Button
from ..controls.combo_boxes import ComboBox
from ..controls.inputs import LineEdit
from ..design.metrics import INLINE_MARGIN
from ..design.typography import Label
from ..layouts.boxes import HBoxLayout, VBoxLayout
from ._regex_preview import PreviewJob
from .regex_assistant import OpenAIRegexAssistant, RegexProvider, RegexRequest

if TYPE_CHECKING:
    from .line_edits import RegexLineEdit


_PROMPTS = {
    "Generate": "Describe what to match",
    "From examples": "For example, match temp_01 and temp_02 but skip rpm_01",
    "Modify": "How should the pattern change?",
    "Fix": "Describe the intended match (optional)",
    "Simplify": "Add any constraints (optional)",
    "Explain": "What would you like explained? (optional)",
}


class RegexAssistantPopup(QtWidgets.QFrame):
    def __init__(self, field: RegexLineEdit, provider: RegexProvider) -> None:
        super().__init__(field, Qt.WindowType.Popup)
        self.setObjectName("regexAssistant")
        self.setAccessibleName("Regex assistant")
        self.setAttribute(Qt.WidgetAttribute.WA_NoMouseReplay)
        self.setFrameShape(QtWidgets.QFrame.Shape.StyledPanel)
        self.field = field
        self.provider = provider
        self._ai_job: PreviewJob | None = None
        self._check_job: PreviewJob | None = None
        self._result: PreviewJob | None = None
        self._request_error = ""
        self._timer = QtCore.QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._check_draft)
        self._samples: tuple[str, ...] = ()
        panel = VBoxLayout(self)
        header = HBoxLayout()
        header.addWidget(Label("Regex assistant", variant="section"))
        backend = Label(variant="caption")
        backend.setTextFormat(Qt.TextFormat.PlainText)
        backend.setText(str(getattr(provider, "name", "Custom provider")))
        header.addStretch()
        header.addWidget(backend)
        panel.addLayout(header)

        inputs = HBoxLayout()
        self.action = ComboBox()
        self.action.setAccessibleName("Assistant action")
        self.action.setWheelEnabled(False)
        self.action.addItems(list(_PROMPTS))
        self.prompt = LineEdit()
        self.prompt.setAccessibleName("Instructions for the assistant")
        self.prompt.setMaxLength(2048)
        self.preview = Button("Ask AI")
        inputs.addWidget(self.action)
        inputs.addWidget(self.prompt, 1)
        inputs.addWidget(self.preview)
        panel.addLayout(inputs)

        draft = HBoxLayout()
        self.pattern = LineEdit()
        self.pattern.setAccessibleName("Regex pattern")
        self.pattern.setPlaceholderText("Type a pattern or ask AI to generate one")
        self.pattern.setFont(QtGui.QFontDatabase.systemFont(QtGui.QFontDatabase.SystemFont.FixedFont))
        label = Label("&Pattern")
        label.setBuddy(self.pattern)
        draft.addWidget(label)
        draft.addWidget(self.pattern, 1)
        panel.addLayout(draft)
        self.message = Label()
        self.message.setTextFormat(Qt.TextFormat.PlainText)
        self.message.setWordWrap(True)
        self.message.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.message.setSizePolicy(QtWidgets.QSizePolicy.Policy.Ignored, QtWidgets.QSizePolicy.Policy.Preferred)
        panel.addWidget(self.message)

        self.results = QtWidgets.QTreeWidget()
        self.results.setAccessibleName("Local sample matches")
        self.results.setRootIsDecorated(False)
        self.results.setUniformRowHeights(True)
        self.results.setHeaderLabels(["Local sample", "Result"])
        self.results.header().setStretchLastSection(False)
        self.results.header().setSectionResizeMode(0, QtWidgets.QHeaderView.ResizeMode.Stretch)
        self.results.header().setSectionResizeMode(1, QtWidgets.QHeaderView.ResizeMode.ResizeToContents)
        panel.addWidget(self.results)

        footer = HBoxLayout()
        self.count = Label()
        self.cancel = Button("Cancel")
        self.apply = Button("Apply", variant="primary")
        footer.addWidget(self.count)
        footer.addStretch()
        footer.addWidget(self.cancel)
        footer.addWidget(self.apply)
        panel.addLayout(footer)

        self.pattern.textChanged.connect(self._draft_changed)
        self.action.currentTextChanged.connect(self._request_changed)
        self.prompt.textChanged.connect(self._request_changed)
        self.prompt.returnPressed.connect(self._request)
        self.preview.clicked.connect(self._request)
        self.cancel.clicked.connect(self._dismiss)
        self.apply.clicked.connect(self._apply)

    def openPanel(self, instruction: str, samples: tuple[str, ...]) -> None:
        self._samples = samples
        self.results.clear()
        for sample in samples:
            self.results.addTopLevelItem(QtWidgets.QTreeWidgetItem([sample, "—"]))
        self.results.setVisible(bool(samples))
        action = "Generate"
        if not instruction and self.field.text().strip():
            action = "Modify" if self.field.isValid() else "Fix"
        with (
            QtCore.QSignalBlocker(self.action),
            QtCore.QSignalBlocker(self.prompt),
            QtCore.QSignalBlocker(self.pattern),
        ):
            self.action.setCurrentText(action)
            self.prompt.setText(instruction)
            self.pattern.setReadOnly(self.field.lineEdit().isReadOnly())
            self.pattern.setText(self.field.text())
            self.pattern.setCursorPosition(0)
        self.ensurePolished()
        # Reserve space so the editor stays still as matches and syntax errors change.
        self.message.setMinimumHeight(2 * self.message.fontMetrics().height())
        if samples:
            rows = min(8, len(samples))
            metrics = self.results.fontMetrics()
            self.results.header().setMinimumSectionSize(metrics.horizontalAdvance("No match") + metrics.height())
            self.results.setFixedHeight(
                self.results.header().sizeHint().height() + rows * self.results.sizeHintForRow(0)
                + self.results.frameWidth() * 2
            )
        self._draft_changed(delay=0)
        self._position()
        self.show()
        self.prompt.setFocus()
        self.prompt.selectAll()

    def _position(self) -> None:
        screen = self.field.screen().availableGeometry()
        width = min(screen.width(), max(520, self.minimumSizeHint().width(), self.field.width()))
        height = min(screen.height(), self.layout().totalHeightForWidth(width))
        anchor = self.field.mapToGlobal(QtCore.QPoint(0, self.field.height() + INLINE_MARGIN))
        x = max(screen.left(), min(anchor.x(), screen.right() - width + 1))
        y = anchor.y()
        if y + height > screen.bottom() + 1:
            y = max(screen.top(), y - height - self.field.height() - 2 * INLINE_MARGIN)
        self.setGeometry(x, y, width, height)

    def _message(self, text: str, *, error: bool = False) -> None:
        text = text if len(text) <= 600 else text[:599] + "…"
        variant = "error" if error else "default"
        if self.message.text() == text and self.message.property("variant") == variant:
            return
        self.message.setText(text)
        if self.message.property("variant") != variant:
            self.message.setProperty("variant", variant)
            self.message.style().unpolish(self.message)
            self.message.style().polish(self.message)
        if self.isVisible():
            self._position()

    def _refresh(self) -> None:
        action = self.action.currentText()
        self.prompt.setPlaceholderText(_PROMPTS[action])
        has_input = bool(self.prompt.text().strip()) or action in ("Fix", "Simplify", "Explain")
        has_pattern = bool(self.pattern.text().strip()) or action in ("Generate", "From examples")
        self.preview.setEnabled(self._ai_job is None and has_input and has_pattern)
        suggestion = self._result.suggestion if self._result else None
        self.apply.setEnabled(
            self._ai_job is None and suggestion is not None and suggestion.pattern == self.pattern.text()
            and suggestion.pattern != self.field.text() and not self.field.lineEdit().isReadOnly()
        )
        if self._ai_job is not None:
            self._message("Waiting for the assistant…")
        elif self._request_error:
            self._message(self._request_error, error=True)
        elif self._result and self._result.error:
            self._message(self._result.error, error=True)
        elif suggestion and suggestion.explanation:
            self._message(suggestion.explanation)
        elif isinstance(self.provider, OpenAIRegexAssistant):
            self._message("Edit the pattern for a live preview. Ask AI sends your pattern and instructions to OpenAI. "
                          "API charges may apply. Samples stay local.")
        else:
            self._message("Edit the pattern for a live preview. Ask AI sends your pattern and instructions "
                          "to the provider. Samples stay local.")

    def _request_changed(self) -> None:
        # A new instruction supersedes an AI request, but the draft is still usable.
        self._ai_job = None
        self._request_error = ""
        self._refresh()

    def _draft_changed(self, *, delay: int = 150) -> None:
        self._check_job = None
        self._show_results(None)
        self._request_changed()
        self._timer.start(delay)

    def _snapshot(self) -> RegexRequest:
        return RegexRequest(
            self.action.currentText(), self.prompt.text().strip(), self.pattern.text(),
            self.field.isCaseSensitive(), self.field.isMultiRegexEnabled(),
        )

    def _check_draft(self) -> None:
        if not self.isVisible():
            return
        job = PreviewJob(None, self._snapshot(), self._samples)
        self._check_job = job
        job.finished.connect(self._checked, Qt.ConnectionType.QueuedConnection)
        QtCore.QThreadPool.globalInstance().start(job.run)

    @QtCore.pyqtSlot(object)
    def _checked(self, job: PreviewJob) -> None:
        if job is not self._check_job or not self.isVisible():
            return
        self._check_job = None
        self._show_results(job)
        self._refresh()

    def _request(self) -> None:
        if not self.preview.isEnabled() or not self.isVisible():
            return
        job = PreviewJob(self.provider, self._snapshot(), self._samples)
        self._ai_job = job
        self._request_error = ""
        self._refresh()
        job.finished.connect(self._finished, Qt.ConnectionType.QueuedConnection)
        QtCore.QThreadPool.globalInstance().start(job.run)

    @QtCore.pyqtSlot(object)
    def _finished(self, job: PreviewJob) -> None:
        if job is not self._ai_job or job.request != self._snapshot() or not self.isVisible():
            return
        self._ai_job = None
        suggestion = job.suggestion
        if suggestion is None:
            self._request_error = job.error
            self._refresh()
            self.field.assistanceFailed.emit(job.error)
            return
        self._timer.stop()
        self._check_job = None
        if suggestion.pattern != self.pattern.text():
            # Keep the user's undo history. This job already checked the replacement.
            with QtCore.QSignalBlocker(self.pattern):
                self.pattern.selectAll()
                self.pattern.insert(suggestion.pattern)
                self.pattern.setCursorPosition(0)
        self._show_results(job)
        self._refresh()

    def _show_results(self, job: PreviewJob | None) -> None:
        self._result = job
        self.pattern.setInvalid(bool(job and job.error))
        matches = job.matches if job else []
        self.count.setText("Checking…" if job is None else "")
        if matches:
            self.count.setText(f"{sum(matches)} of {len(matches)} match")
        for i in range(len(self._samples)):
            item = self.results.topLevelItem(i)
            match = matches[i] if matches else None
            font = self.results.font()
            font.setBold(bool(match))
            item.setFont(1, font)
            item.setText(1, "—" if match is None else "Match" if match else "No match")

    def _apply(self) -> None:
        editor = self.field.lineEdit()
        if (not self.isVisible() or not self.apply.isEnabled()
                or not self.field.isRegexEnabled() or editor.isReadOnly() or not editor.isEnabled()):
            return
        pattern = self.pattern.text()
        if len(pattern.encode("utf-16-le")) // 2 > editor.maxLength():
            self._message("The pattern is too long for this field.", error=True)
            return
        self._dismiss()
        # A single normal editing operation preserves undo and existing validation.
        editor.selectAll()
        editor.insert(pattern)
        if editor.text() == pattern:
            self.field.suggestionApplied.emit(pattern)

    def _dismiss(self) -> None:
        self.hide()
        self.field.lineEdit().setFocus()

    def hideEvent(self, event: QtGui.QHideEvent) -> None:
        self._timer.stop()
        self._ai_job = None
        self._check_job = None
        super().hideEvent(event)

    def keyPressEvent(self, event: QtGui.QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self._dismiss()
        else:
            super().keyPressEvent(event)
