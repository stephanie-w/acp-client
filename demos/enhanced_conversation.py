from __future__ import annotations

import asyncio
from typing import Any

from rich.text import Text
from textual import on, work
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Container, Horizontal, VerticalScroll
from textual.reactive import var
from textual.widgets import (
    Button,
    Input,
    Markdown,
    MarkdownViewer,
    RichLog,
    Static,
    TabbedContent,
    TabPane,
)


class MarkdownMessage(Markdown):
    """A message widget that renders markdown content from agent responses."""

    DEFAULT_CSS = """
    MarkdownMessage {
        margin: 0 0 1 0;
        padding: 0 1;
        border-left: solid blue;
    }

    MarkdownMessage.-user {
        border-left: solid cyan;
        background: $surface-darken-1 10%;
    }

    MarkdownMessage.-system {
        border-left: solid magenta;
        background: $surface 20%;
    }
    """

    def __init__(
        self, content: str, *, user: bool = False, system: bool = False, **kwargs: Any
    ) -> None:
        super().__init__(content, **kwargs)
        if user:
            self.add_class("-user")
        elif system:
            self.add_class("-system")


class ThoughtMessage(Markdown):
    """A widget for agent thinking/thoughts displayed in the reasoning tab."""

    DEFAULT_CSS = """
    ThoughtMessage {
        margin: 0 0 1 0;
        padding: 1;
        background: $surface-darken-1 30%;
        border-left: solid yellow;
    }

    ThoughtMessage.-thinking {
        border-left: dashed yellow;
    }

    ThoughtMessage.-completed {
        border-left: solid green;
    }
    """

    def __init__(
        self,
        content: str,
        *,
        thinking: bool = False,
        completed: bool = False,
        **kwargs: Any,
    ) -> None:
        super().__init__(content, **kwargs)
        if thinking:
            self.add_class("-thinking")
        if completed:
            self.add_class("-completed")


class ToolCallNotification(Static):
    """A notification widget for tool call events with status indicators."""

    DEFAULT_CSS = """
    ToolCallNotification {
        margin: 0 0 1 0;
        padding: 0 1;
        background: $surface 20%;
        border-left: solid blue;
    }

    ToolCallNotification.-pending {
        border-left: solid gray;
        background: $surface-darken-1 10%;
    }

    ToolCallNotification.-in-progress {
        border-left: solid yellow;
        background: $surface-darken-1 20%;
    }

    ToolCallNotification.-completed {
        border-left: solid green;
        background: $surface-darken-1 10%;
    }

    ToolCallNotification.-failed {
        border-left: solid red;
        background: $surface-darken-1 30%;
    }

    .tool-call-icon {
        margin-right: 1;
    }

    .tool-call-title {
        text-style: bold;
    }

    .tool-call-status {
        margin-left: 1;
        padding: 0 1;
        background: $surface-darken-2;
    }

    .tool-call-path {
        margin-left: 1;
        color: gray;
    }
    """

    ICON_MAP = {
        "read": "📖",
        "edit": "📝",
        "delete": "🗑️",
        "move": "🚚",
        "search": "🔍",
        "execute": "🚀",
        "think": "🧠",
        "fetch": "🌐",
        "switch_mode": "🔄",
        "other": "🛠️",
    }

    def __init__(
        self,
        title: str,
        kind: str = "other",
        status: str = "pending",
        path: str | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self.title = title
        self.kind = kind
        self.status = status
        self.path = path
        self.update_content()

    def update_content(self) -> None:
        """Update the widget content based on current state."""
        icon = self.ICON_MAP.get(self.kind, "🛠️")

        parts = [
            f"[{icon} .tool-call-icon]",
            f"[{self.title} .tool-call-title]",
        ]

        # Add status indicator
        status_text = self.status.replace("_", " ")
        parts.append(f"[{status_text} .tool-call-status]")

        # Add path if available
        if self.path:
            parts.append(f"[({self.path}) .tool-call-path]")

        content = " ".join(parts)
        self.update(content)

        # Update status class
        self.remove_class("-pending")
        self.remove_class("-in-progress")
        self.remove_class("-completed")
        self.remove_class("-failed")
        self.add_class(
            f"-{self.status}"
            if self.status in ["pending", "in_progress", "completed", "failed"]
            else "-pending"
        )


class EnhancedHistoryArea(VerticalScroll):
    """Enhanced history area that can accept different message types."""

    DEFAULT_CSS = """
    EnhancedHistoryArea {
        height: 1fr;
    }
    """

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.can_focus = True

    def add_message(
        self, content: str | Text, *, user: bool = False, system: bool = False
    ) -> None:
        """Add a markdown message."""
        if isinstance(content, Text):
            content = content.plain

        msg = MarkdownMessage(content, user=user, system=system)
        self.mount(msg)
        self.call_after_refresh(self.scroll_end)

    def add_thought(
        self, content: str, *, thinking: bool = False, completed: bool = False
    ) -> None:
        """Add a thought message."""
        thought = ThoughtMessage(content, thinking=thinking, completed=completed)
        self.mount(thought)
        self.call_after_refresh(self.scroll_end)

    def add_tool_call(
        self,
        title: str,
        kind: str = "other",
        status: str = "pending",
        path: str | None = None,
    ) -> None:
        """Add a tool call notification."""
        tool_call = ToolCallNotification(title, kind=kind, status=status, path=path)
        self.mount(tool_call)
        self.call_after_refresh(self.scroll_end)

    def clear_history(self) -> None:
        """Clear all messages."""
        for child in self.children:
            child.remove()


class EnhancedConversationDemo(App):
    """Demo app showing enhanced conversation widgets."""

    CSS = """
    Screen {
        background: $surface;
    }

    #main-container {
        height: 1fr;
        padding: 1;
    }

    #left-panel {
        width: 1fr;
        height: 1fr;
        margin-right: 1;
        border: round $surface-lighten-1;
        background: $surface-darken-1;
    }

    #control-panel {
        width: 30%;
        height: 1fr;
        border: round $surface-lighten-1;
        background: $surface-darken-1;
        padding: 1;
    }

    .control-group {
        margin-bottom: 1;
        border-bottom: solid $surface-lighten-1;
        padding-bottom: 1;
    }

    .control-title {
        text-style: bold;
        margin-bottom: 1;
    }

    #input-area {
        width: 100%;
        height: auto;
        min-height: 3;
        margin: 0 1 1 1;
        border: round $surface-lighten-1;
        background: $background;
    }

    #input-area:focus-within {
        border: round $primary;
    }

    #input {
        width: 100%;
        border: none;
        background: transparent;
    }

    #input:focus {
        outline: none;
    }
    """

    BINDINGS = [
        Binding("ctrl+q", "quit", "Quit"),
        Binding("ctrl+c", "clear_history", "Clear History"),
        Binding("ctrl+t", "add_test_messages", "Add Test Messages"),
    ]

    def compose(self) -> ComposeResult:
        with Container(id="main-container"):
            with Horizontal():
                # Left panel with tabs
                with Container(id="left-panel"):
                    with TabbedContent():
                        with TabPane("Chat", id="chat-tab"):
                            yield EnhancedHistoryArea(id="chat-history")
                        with TabPane("Reasoning", id="reasoning-tab"):
                            yield EnhancedHistoryArea(id="reasoning-history")
                        with TabPane("Logs", id="logs-tab"):
                            yield RichLog(id="rpc-log", highlight=True, markup=True)

                # Control panel
                with Container(id="control-panel"):
                    with Container(classes="control-group"):
                        yield Static(
                            "[bold]User Messages[/bold]", classes="control-title"
                        )
                        yield Button("Add User Input", variant="primary", id="add-user")
                        yield Button(
                            "Simulate Prompt", variant="default", id="simulate-prompt"
                        )

                    with Container(classes="control-group"):
                        yield Static(
                            "[bold]Agent Responses[/bold]", classes="control-title"
                        )
                        yield Button(
                            "Add Agent Response", variant="primary", id="add-agent"
                        )
                        yield Button(
                            "Add Markdown Response",
                            variant="default",
                            id="add-markdown",
                        )

                    with Container(classes="control-group"):
                        yield Static("[bold]Thoughts[/bold]", classes="control-title")
                        yield Button(
                            "Start Thinking", variant="warning", id="start-thinking"
                        )
                        yield Button(
                            "Complete Thought", variant="success", id="complete-thought"
                        )

                    with Container(classes="control-group"):
                        yield Static("[bold]Tool Calls[/bold]", classes="control-title")
                        yield Button(
                            "Add Tool Call (Pending)",
                            variant="default",
                            id="tool-pending",
                        )
                        yield Button(
                            "Add Tool Call (In Progress)",
                            variant="default",
                            id="tool-in-progress",
                        )
                        yield Button(
                            "Add Tool Call (Completed)",
                            variant="success",
                            id="tool-completed",
                        )
                        yield Button(
                            "Add Tool Call (Failed)", variant="error", id="tool-failed"
                        )

                    yield Static("", id="status-message")

        # Input area at bottom
        with Container(id="input-area"):
            yield Input(placeholder="Type a message and press Enter...", id="input")

    def on_mount(self) -> None:
        """Initialize the demo with welcome messages."""
        chat = self.query_one("#chat-history", EnhancedHistoryArea)
        reasoning = self.query_one("#reasoning-history", EnhancedHistoryArea)
        logs = self.query_one("#rpc-log", RichLog)

        # Welcome message
        chat.add_message("Welcome to Enhanced Conversation Demo!", system=True)
        chat.add_message(
            "Use the control buttons on the right or type in the input below.",
            system=True,
        )
        chat.add_message(
            "Press Ctrl+T to add test messages, Ctrl+C to clear history.", system=True
        )

        # Initial thoughts
        reasoning.add_thought(
            "Initializing enhanced conversation demo...", thinking=True
        )

        # Log initial setup
        logs.write("[dim]System initialized[/dim]")
        logs.write("[dim]Enhanced widgets ready[/dim]")

        self.input = self.query_one("#input", Input)
        self.input.focus()

    @on(Button.Pressed, "#add-user")
    def add_user_message(self) -> None:
        """Add a user message to the chat."""
        chat = self.query_one("#chat-history", EnhancedHistoryArea)
        chat.add_message(
            "User: Let's analyze the current codebase structure.", user=True
        )
        self._update_status("Added user message")

    @on(Button.Pressed, "#simulate-prompt")
    @work
    async def simulate_prompt(self) -> None:
        """Simulate a full prompt flow with thinking and response."""
        chat = self.query_one("#chat-history", EnhancedHistoryArea)
        reasoning = self.query_one("#reasoning-history", EnhancedHistoryArea)
        logs = self.query_one("#rpc-log", RichLog)

        # User input
        chat.add_message(
            "User: How can I improve the UI of this application?", user=True
        )

        # Thinking
        reasoning.add_thought(
            "User asked about UI improvements. Analyzing current UI structure...",
            thinking=True,
        )
        await asyncio.sleep(0.5)
        reasoning.add_thought(
            "Current UI uses Static widgets for history. Could enhance with markdown support.",
            thinking=True,
        )
        await asyncio.sleep(0.5)

        # Tool call
        chat.add_tool_call(
            "Analyze UI Components",
            kind="read",
            status="in_progress",
            path="src/acp_client/ui/",
        )
        await asyncio.sleep(0.3)
        chat.add_tool_call(
            "Analyze UI Components",
            kind="read",
            status="completed",
            path="src/acp_client/ui/",
        )

        # Complete thought
        reasoning.add_thought(
            "Analysis complete. Recommending markdown support and better visual hierarchy.",
            completed=True,
        )

        # Agent response
        chat.add_message("""Based on my analysis, here are UI improvements:

1. **Add markdown support** for agent responses
2. **Better visual distinction** between message types
3. **Tool call notifications** with status indicators
4. **Thought visualization** in separate reasoning tab

Would you like me to implement any of these?""")

        logs.write("[blue]Simulated prompt flow completed[/blue]")
        self._update_status("Simulated complete prompt flow")

    @on(Button.Pressed, "#add-agent")
    def add_agent_response(self) -> None:
        """Add a simple agent response."""
        chat = self.query_one("#chat-history", EnhancedHistoryArea)
        chat.add_message(
            "I've completed the task you requested. The code has been refactored and tests are passing."
        )
        self._update_status("Added agent response")

    @on(Button.Pressed, "#add-markdown")
    def add_markdown_response(self) -> None:
        """Add a markdown-formatted agent response."""
        chat = self.query_one("#chat-history", EnhancedHistoryArea)
        chat.add_message("""## Analysis Complete

Here's what I found:

### Current Issues
- Static widgets don't support markdown
- No visual distinction between message types
- Tool calls show as plain text

### Recommended Changes
1. **Replace HistoryArea** with enhanced widgets
2. **Add markdown support** for rich formatting
3. **Add status indicators** for tool calls
4. **Better thought visualization**

```python
# Example enhanced widget
class MarkdownMessage(Markdown):
    def __init__(self, content: str):
        super().__init__(content)
```""")
        self._update_status("Added markdown response")

    @on(Button.Pressed, "#start-thinking")
    @work
    async def start_thinking(self) -> None:
        """Start a thinking process."""
        reasoning = self.query_one("#reasoning-history", EnhancedHistoryArea)
        logs = self.query_one("#rpc-log", RichLog)

        reasoning.add_thought("Processing user request...", thinking=True)
        await asyncio.sleep(0.3)
        reasoning.add_thought(
            "Analyzing code structure and dependencies...", thinking=True
        )
        await asyncio.sleep(0.3)
        reasoning.add_thought("Checking for potential improvements...", thinking=True)

        logs.write("[yellow]Thinking process started[/yellow]")
        self._update_status("Started thinking process")

    @on(Button.Pressed, "#complete-thought")
    def complete_thought(self) -> None:
        """Complete the current thinking process."""
        reasoning = self.query_one("#reasoning-history", EnhancedHistoryArea)
        reasoning.add_thought(
            "Analysis complete. Ready to provide recommendations.", completed=True
        )
        self._update_status("Completed thought process")

    @on(Button.Pressed, "#tool-pending")
    def add_tool_pending(self) -> None:
        """Add a pending tool call."""
        chat = self.query_one("#chat-history", EnhancedHistoryArea)
        chat.add_tool_call(
            "Read File", kind="read", status="pending", path="src/app.py"
        )
        self._update_status("Added pending tool call")

    @on(Button.Pressed, "#tool-in-progress")
    def add_tool_in_progress(self) -> None:
        """Add an in-progress tool call."""
        chat = self.query_one("#chat-history", EnhancedHistoryArea)
        chat.add_tool_call(
            "Edit File", kind="edit", status="in_progress", path="src/ui/widgets.py"
        )
        self._update_status("Added in-progress tool call")

    @on(Button.Pressed, "#tool-completed")
    def add_tool_completed(self) -> None:
        """Add a completed tool call."""
        chat = self.query_one("#chat-history", EnhancedHistoryArea)
        chat.add_tool_call(
            "Search Code", kind="search", status="completed", path="src/**/*.py"
        )
        self._update_status("Added completed tool call")

    @on(Button.Pressed, "#tool-failed")
    def add_tool_failed(self) -> None:
        """Add a failed tool call."""
        chat = self.query_one("#chat-history", EnhancedHistoryArea)
        chat.add_tool_call(
            "Execute Command", kind="execute", status="failed", path="build.sh"
        )
        self._update_status("Added failed tool call")

    @on(Input.Submitted, "#input")
    def handle_input(self, event: Input.Submitted) -> None:
        """Handle text input."""
        text = event.value.strip()
        if not text:
            return

        chat = self.query_one("#chat-history", EnhancedHistoryArea)
        chat.add_message(f"User: {text}", user=True)

        self.input.value = ""
        self._update_status(f"Added user input: {text[:30]}...")

    def action_clear_history(self) -> None:
        """Clear all history areas."""
        chat = self.query_one("#chat-history", EnhancedHistoryArea)
        reasoning = self.query_one("#reasoning-history", EnhancedHistoryArea)
        logs = self.query_one("#rpc-log", RichLog)

        chat.clear_history()
        reasoning.clear_history()
        logs.clear()

        chat.add_message("History cleared.", system=True)
        self._update_status("All history cleared")

    def action_add_test_messages(self) -> None:
        """Add a set of test messages to demonstrate all features."""
        chat = self.query_one("#chat-history", EnhancedHistoryArea)
        reasoning = self.query_one("#reasoning-history", EnhancedHistoryArea)
        logs = self.query_one("#rpc-log", RichLog)

        # Clear first
        chat.clear_history()
        reasoning.clear_history()
        logs.clear()

        # Add test messages
        chat.add_message("Test session started", system=True)
        chat.add_message("User: Run full analysis on the project", user=True)

        reasoning.add_thought("Starting comprehensive analysis...", thinking=True)
        reasoning.add_thought("Scanning directory structure...", thinking=True)

        chat.add_tool_call("Scan Project", kind="read", status="in_progress", path=".")
        chat.add_tool_call(
            "Analyze Dependencies",
            kind="search",
            status="completed",
            path="pyproject.toml",
        )
        chat.add_tool_call(
            "Check Tests", kind="execute", status="failed", path="tests/"
        )

        reasoning.add_thought(
            "Analysis complete. Found 3 issues to address.", completed=True
        )

        chat.add_message("""## Analysis Results

**Issues Found:**
1. Missing type hints in 2 files
2. Unused imports in 3 modules
3. Test coverage at 78% (target: 85%)

**Recommendations:**
- Run `mypy` to fix type issues
- Use `ruff check --fix` for imports
- Add unit tests for edge cases""")

        logs.write("[green]Test messages added[/green]")
        self._update_status("Added test messages")

    def _update_status(self, message: str) -> None:
        """Update status message."""
        status = self.query_one("#status-message", Static)
        status.update(f"[dim]{message}[/dim]")


if __name__ == "__main__":
    app = EnhancedConversationDemo()
    app.run()
