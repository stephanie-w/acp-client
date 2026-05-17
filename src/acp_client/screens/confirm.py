from textual import containers, on
from textual.app import ComposeResult
from textual.binding import Binding
from textual.screen import ModalScreen
from textual.widgets import Static

from acp_client.answer import Answer
from acp_client.widgets.question import Question


class ConfirmScreen(ModalScreen[Answer]):
    BINDINGS = [
        Binding("escape", "dismiss_result", "Cancel"),
        Binding("enter", "select_allow", "Execute"),
    ]

    def __init__(
        self,
        title: str,
        warning: str,
        command: str,
        options: list[Answer],
        *,
        name: str | None = None,
        id: str | None = None,
        classes: str | None = None,
    ):
        super().__init__(name=name, id=id, classes=classes)
        self.title_text = title
        self.warning_text = warning
        self.command_text = command
        self.options = options

    def compose(self) -> ComposeResult:
        with containers.Vertical(id="confirm-container"):
            yield Static(f"[b]{self.title_text}[/b]", id="confirm-title")
            yield Static(self.warning_text, id="confirm-warning")
            yield Static(f"$ {self.command_text}", id="confirm-command")
            yield Question("", options=self.options)

    @on(Question.Answer)
    def on_answer(self, event: Question.Answer) -> None:
        self.dismiss(event.answer)

    def action_select_allow(self) -> None:
        if self.options:
            self.dismiss(self.options[0])

    def action_dismiss_result(self) -> None:
        if len(self.options) > 1:
            self.dismiss(self.options[1])
        else:
            self.dismiss(Answer("Cancel", "reject_once", kind="reject_once"))
