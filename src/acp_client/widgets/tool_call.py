from collections.abc import Iterable
import re  # re2 doesn't have MULTILINE

from acp import schema as acp_schema
from rich.text import Text
from textual import containers, events, getters, on
from textual.app import ComposeResult
from textual.content import Content
from textual.css.query import NoMatches
from textual.reactive import reactive, var
from textual.widgets import Markdown, Static

from acp_client.app import ACPClientApp
from acp_client.menus import MenuItem
from acp_client.pill import pill


class TextContent(Static):
    DEFAULT_CSS = """
    TextContent
    {
        height: auto;
    }
    """


class MarkdownContent(Markdown):
    pass


class ToolCallItem(containers.HorizontalGroup):
    def compose(self) -> ComposeResult:
        yield Static(classes="icon")


class ToolCallDiff(Static):
    DEFAULT_CSS = """
    ToolCallDiff {
        height: auto;
    }
    """


class ToolCallHeader(Static):
    ALLOW_SELECT = False
    DEFAULT_CSS = """
    ToolCallHeader {
        width: auto;
        max-width: 1fr;
        &:hover {
            background: $panel;
        }
    }
    """


class ToolCall(containers.VerticalGroup):
    DEFAULT_CLASSES = "block"

    app = getters.app(ACPClientApp)
    has_content: var[bool] = var(False, toggle_class="-has-content")
    expanded: var[bool] = var(False, toggle_class="-expanded")
    tool_call: var[acp_schema.ToolCall | None] = var(None)

    def __init__(
        self,
        tool_call: acp_schema.ToolCall,
        *,
        id: str | None = None,
        classes: str | None = None,
    ) -> None:
        self.set_reactive(ToolCall.tool_call, tool_call)
        super().__init__(id=id, classes=classes)

    async def update_tool_call(self, tool_call: acp_schema.ToolCall) -> None:
        """Update the tool call and recompose the widget.

        Args:
            tool_call: New Tool call data.
        """
        self.tool_call = tool_call
        await self.recompose()

    def get_block_menu(self) -> Iterable[MenuItem]:
        if self.expanded:
            yield MenuItem("Collapse", "block.collapse", "x")
        else:
            yield MenuItem("Expand", "block.expand", "x")

    def action_collapse(self) -> None:
        self.expanded = False

    def action_expand(self) -> None:
        self.expanded = True

    def get_block_content(self, destination: str) -> str | None:
        return None

    def can_expand(self) -> bool:
        return self.has_content

    def expand_block(self) -> None:
        self.expanded = True

    def collapse_block(self) -> None:
        self.expanded = False

    def is_block_expanded(self) -> bool:
        return self.expanded

    def compose(self) -> ComposeResult:
        tool_call = self.tool_call
        assert tool_call is not None
        content: list[
            acp_schema.ContentToolCallContent
            | acp_schema.FileEditToolCallContent
            | acp_schema.TerminalToolCallContent
        ] = tool_call.content or []

        self.set_class(tool_call.status == "failed", "-failed")

        self.has_content = False
        content_update = list(self._compose_content(content))

        # Also render raw_input and raw_output if present
        raw_output_content = self._compose_raw_output(tool_call)

        yield ToolCallHeader(self.tool_call_header_content, markup=False).with_tooltip(
            "Expand to see full title"
        )
        with containers.VerticalGroup(id="tool-content"):
            yield from content_update
            yield from raw_output_content
        self.check_expand()

    def on_mount(self) -> None:
        self.check_expand()

    def check_expand(self) -> None:
        """Check if the tool call should auto-expand."""
        if not self.has_content:
            return
        tool_call = self.tool_call
        assert tool_call is not None
        if tool_call.kind == "read":
            # Don't auto expand reads, as it can generate a lot of noise
            return
        tool_call_expand = self.app.settings.get("tools.expand", str, expand=False)
        status = tool_call.status
        if tool_call_expand == "always":
            self.expanded = True
        elif tool_call_expand != "never" and status is not None:
            if tool_call_expand == "success":
                self.expanded = status == "completed"
            elif tool_call_expand == "fail":
                self.expanded = status == "failed"
            elif tool_call_expand == "both":
                self.expanded = status in ("completed", "failed")

    @property
    def tool_call_header_content(self) -> Content:
        tool_call = self.tool_call
        assert tool_call is not None
        _kind = tool_call.kind or "tool"
        title = tool_call.title or "title"
        status = tool_call.status or "pending"

        expand_icon: Content = Content()
        if self.has_content:
            expand_icon = Content.from_markup(
                "[$text-secondary]▼ " if self.expanded else "[$text-secondary]▶ "
            )
        else:
            expand_icon = Content.from_markup(
                "[$text-secondary 30%]▼ "
                if self.expanded
                else "[$text-secondary 30%]▶ "
            )

        header = Content.assemble(expand_icon, "🔧 ", title)

        if status == "pending":
            header += Content.assemble(" ⌛")
        elif status == "in_progress":
            pass
        elif status == "failed":
            header += Content.assemble(" ", pill("failed", "$error-muted", "$error"))
        elif status == "completed":
            header += Content.from_markup(" [$success]✔")
        return header

    @on(events.Click, "ToolCallHeader")
    def on_click_tool_call_header(self, event: events.Click) -> None:
        event.stop()
        if self.has_content:
            self.expanded = not self.expanded
        else:
            self.app.bell()

    def _compose_content(
        self,
        tool_call_content: list[
            acp_schema.ContentToolCallContent
            | acp_schema.FileEditToolCallContent
            | acp_schema.TerminalToolCallContent
        ],
    ) -> ComposeResult:
        for content in tool_call_content or []:
            if isinstance(content, acp_schema.ContentToolCallContent):
                block = content.content
                if isinstance(block, acp_schema.TextContentBlock):
                    text = block.text

                    # Truncate content to keep it concise, just like raw output
                    max_lines = 3
                    lines = text.splitlines()
                    if len(lines) > max_lines:
                        text = (
                            "\n".join(lines[:max_lines])
                            + f"\n... ({len(lines) - max_lines} more lines)"
                        )

                    if "\x1b" in text:
                        parsed_ansi_text = Text.from_ansi(text)
                        yield TextContent(Content.from_rich_text(parsed_ansi_text))
                    elif "```" in text or re.search(
                        r"^#{1,6}\s.*$", text, re.MULTILINE
                    ):
                        yield MarkdownContent(text)
                    else:
                        yield TextContent(text, markup=False)
                self.has_content = True

            elif isinstance(content, acp_schema.FileEditToolCallContent):
                from acp_client.widgets.diff_view import DiffView

                yield DiffView(
                    content.path, content.path, content.old_text or "", content.new_text
                )
                self.has_content = True
            elif isinstance(content, acp_schema.TerminalToolCallContent):
                terminal_id = content.terminal_id
                try:
                    from acp_client.widgets.conversation import Conversation

                    conversation = self.query_ancestor(Conversation)
                    if terminal := conversation.get_terminal(terminal_id):
                        terminal.display = True
                        self.has_content = True
                except Exception:
                    pass

    def _compose_raw_output(self, tool_call: acp_schema.ToolCall) -> ComposeResult:
        """Compose raw_output content if present."""
        raw_output = tool_call.raw_output

        if raw_output is None:
            return

        # Show raw_output (handle dict with 'output' key or strings)
        if isinstance(raw_output, dict) and "output" in raw_output:
            output_text = str(raw_output["output"])
        elif isinstance(raw_output, str):
            output_text = raw_output
        else:
            output_text = str(raw_output)

        # Deduplicate: if output_text is already in one of the content blocks, skip it
        if tool_call.content:
            for content in tool_call.content:
                if isinstance(content, acp_schema.ContentToolCallContent):
                    block = content.content
                    if isinstance(block, acp_schema.TextContentBlock):
                        if output_text.strip() == block.text.strip():
                            return

        self.has_content = True

        # Truncate output to a few lines
        max_lines = 3
        lines = output_text.splitlines()
        if len(lines) > max_lines:
            output_text = (
                "\n".join(lines[:max_lines])
                + f"\n... ({len(lines) - max_lines} more lines)"
            )

        yield Static(output_text, classes="raw-output")


if __name__ == "__main__":
    from textual.app import ComposeResult

    TOOL_CALL_READ = acp_schema.ToolCall(
        tool_call_id="write_file-1759480341499",
        status="completed",
        kind="edit",
        title="Foo",
        content=[
            acp_schema.FileEditToolCallContent(
                path="fib.py",
                old_text="",
                new_text='def fibonacci(n):\n    """Generates the Fibonacci sequence up to n terms."""\n    a, b = 0, 1\n    for _ in range(n):\n        yield a\n        a, b = b, a + b\n',
                type="diff",
            ),
            acp_schema.ContentToolCallContent(
                type="content",
                content=acp_schema.TextContentBlock(
                    type="text",
                    text="This is some text content that should be visible!",
                ),
            ),
        ],
    )

    TOOL_CALL_TERMINAL = acp_schema.ToolCall(
        tool_call_id="run_shell_command-1759480356886",
        status="completed",
        kind="execute",
        title="Run ls",
        content=[
            acp_schema.TerminalToolCallContent(
                type="terminal",
                terminal_id="terminal-1",
            ),
            acp_schema.ContentToolCallContent(
                type="content",
                content=acp_schema.TextContentBlock(
                    type="text",
                    text="Terminal output would appear here",
                ),
            ),
        ],
    )

    TOOL_CALL_EMPTY = acp_schema.ToolCall(
        tool_call_id="run_shell_command-1759480356887",
        status="completed",
        kind="execute",
        title="Bar",
        content=[],
    )

    class ToolApp(ACPClientApp):
        CSS_PATH = ""

        async def on_mount(self) -> None:
            self.theme = "dracula"

        def compose(self) -> ComposeResult:
            yield ToolCall(TOOL_CALL_READ, classes="-expanded")
            yield ToolCall(TOOL_CALL_TERMINAL, classes="-expanded")
            yield ToolCall(TOOL_CALL_EMPTY)

    ToolApp().run()
