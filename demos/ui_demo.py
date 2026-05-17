import asyncio

from rich.panel import Panel
from rich.text import Text
from textual import events
from textual.app import App, ComposeResult, on
from textual.binding import Binding
from textual.containers import Container, Horizontal, Vertical
from textual.widgets import Footer, Header, Input, RichLog, Static


class StatusBar(Static):
    """A custom status bar showing mode, project, and usage."""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.mode = "NORMAL"
        self.project = "acp-client-poc"
        self.usage = "0.00$"

    def render(self) -> Text:
        return StatusLineFormatter.format(self.mode, self.project, self.usage)

    def update_status(self, mode: str = None, usage: str = None):
        if mode:
            self.mode = mode
        if usage:
            self.usage = usage
        self.refresh()


class InputArea(Input):
    """Customized Input widget."""

    pass


class OutputArea(RichLog):
    """Customized RichLog widget for output."""

    pass


class PlanWidget(Static):
    """Displays the current agent plan."""

    def update_plan(self, entries: list[dict]):
        if not entries:
            self.display = False
            return

        self.display = True
        lines = [Text("📋 Current Plan", style="bold underline")]
        for entry in entries:
            icon = (
                "○"
                if entry["status"] == "pending"
                else "▶"
                if entry["status"] == "in_progress"
                else "✔"
            )
            style = (
                "green"
                if entry["status"] == "completed"
                else "yellow"
                if entry["status"] == "in_progress"
                else "dim"
            )
            lines.append(Text(f"  {icon} {entry['content']}", style=style))

        self.update(Text.join("\n", lines))


class RenderConfig:
    USER_STYLE = "bold cyan"
    AGENT_STYLE = "bold magenta"
    ERROR_STYLE = "bold red"


class UserMessageFormatter:
    @staticmethod
    def format(message: str) -> Text:
        return Text.assemble(("> ", RenderConfig.USER_STYLE), (message, ""))


class AgentMessageFormatter:
    @staticmethod
    def format(message: str) -> Text:
        return Text.assemble(("🤖 ", RenderConfig.AGENT_STYLE), (message, ""))


class StatusLineFormatter:
    @staticmethod
    def format(mode: str, project: str, usage: str) -> Text:
        mode_style = "bold white on green" if mode == "INSERT" else "bold white on blue"
        return Text.assemble(
            (f" {mode} ", mode_style),
            (f" 📁 {project} ", "white on black"),
            (f" CPU: 12% | MEM: 45MB ", "dim"),
            (
                f" {usage} ",
                "yellow on black",
            ),
            justify="left",
        )


class ACPClient(App):
    CSS = """
    #main {
        height: 1fr;
    }
    #output-log {
        height: 1fr;
        border: solid gray;
    }
    #plan {
        width: 30;
        dock: right;
        border: solid gray;
        background: $surface;
        padding: 1;
        display: none;
    }
    #input {
        height: 3;
        margin: 1 0;
    }
    #status {
        height: 1;
        background: $boost;
    }
    """

    BINDINGS = [
        Binding("q", "quit", "Quit"),
        Binding("i", "focus_input", "Insert Mode"),
        Binding("escape", "normal_mode", "Normal Mode", show=False),
        Binding("ctrl+l", "clear_history", "Clear"),
    ]

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.render_config = RenderConfig()
        self.user_formatter = UserMessageFormatter()
        self.agent_formatter = AgentMessageFormatter()
        self.status_formatter = StatusLineFormatter()

    def compose(self) -> ComposeResult:
        yield Header()
        with Container(id="main"):
            yield Static("== History ==", id="output-header")
            yield OutputArea(id="output-log", highlight=True, markup=True)
            yield PlanWidget(id="plan")
        yield InputArea(placeholder="Type a message...", id="input")
        yield StatusBar(id="status")
        yield Footer()

    def on_mount(self) -> None:
        output = self.query_one("#output-log", OutputArea)
        output.write(
            Panel(
                Text(
                    "Welcome to ACP Client (Textual PoC)",
                    justify="center",
                    style="bold magenta",
                ),
                expand=True,
            )
        )

        commands_help = [
            ("i", "Enter Insert Mode to type messages"),
            ("ESC", "Return to Normal Mode (move focus out of input)"),
            ("ctrl+l", "Clear the message history"),
            ("q", "Quit the application"),
            ("plan", "Type 'plan' to see the agent plan sidebar"),
            ("hello", "Type 'hello' for a greeting"),
            ("clear", "Type 'clear' to hide the plan sidebar"),
        ]

        output.write(Text("\nAvailable Commands & Features:", style="bold underline"))
        for cmd, desc in commands_help:
            output.write(
                Text.assemble(("  • ", "dim"), (f"{cmd:8}", "bold yellow"), (desc, ""))
            )

        # Add some filler text to ensure scrolling is triggered if the window is small
        output.write(Text("\nSystem Initialization...", style="italic dim"))
        for i in range(1, 6):
            output.write(Text(f"  [OK] Loading module {i}...", style="green dim"))

        output.write("\nPress 'i' to start typing.")

    def action_focus_input(self) -> None:
        self.query_one("#input", InputArea).focus()
        self.query_one(StatusBar).update_status(mode="INSERT")

    def action_normal_mode(self) -> None:
        self.screen.focus_next()
        self.query_one(StatusBar).update_status(mode="NORMAL")

    def action_clear_history(self) -> None:
        self.query_one("#output-log", OutputArea).clear()

    @on(Input.Submitted, "#input")
    async def handle_submit(self, event: Input.Submitted) -> None:
        message = event.value.strip()
        if not message:
            return

        output = self.query_one("#output-log", OutputArea)
        input_box = self.query_one("#input", InputArea)

        # Log user message
        output.write(self.user_formatter.format(message))
        input_box.value = ""

        # Mock agent response
        await self.mock_agent_response(message)

    async def mock_agent_response(self, user_message: str):
        output = self.query_one("#output-log", OutputArea)
        plan_widget = self.query_one("#plan", PlanWidget)

        # Simulate thinking time
        await asyncio.sleep(0.2)

        if "plan" in user_message.lower():
            plan_entries = [
                {"content": "Research Textual features", "status": "completed"},
                {"content": "Implement PoC", "status": "in_progress"},
                {"content": "Refactor codebase", "status": "pending"},
            ]
            plan_widget.update_plan(plan_entries)
            output.write(self.agent_formatter.format("I've updated the plan for you."))
        elif "hello" in user_message.lower():
            output.write(
                self.agent_formatter.format("Hello! How can I help you today?")
            )
        elif "clear" in user_message.lower():
            plan_widget.update_plan([])
            output.write(self.agent_formatter.format("Plan cleared."))
        else:
            output.write(
                self.agent_formatter.format(
                    f"You said: {user_message}. This is a mock response."
                )
            )


if __name__ == "__main__":
    app = ACPClient()
    app.run()
