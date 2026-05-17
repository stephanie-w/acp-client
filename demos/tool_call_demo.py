"""Demo for ToolCall widget.

Note: The ToolCall widget requires ACPClientApp for settings (tools.expand).
It can only be fully tested within the full application context with an agent.

Run the full app with: uv run acp-client
"""

from acp import schema as acp_schema


TOOL_CALL_DIFF = acp_schema.ToolCall(
    tool_call_id="write_file-1",
    status="completed",
    kind="edit",
    title="Write fib.py",
    content=[
        acp_schema.FileEditToolCallContent(
            path="fib.py",
            old_text="",
            new_text='def fibonacci(n):\n    """Generates the Fibonacci sequence."""\n    a, b = 0, 1\n    for _ in range(n):\n        yield a\n        a, b = b, a + b\n',
            type="diff",
        ),
    ],
)

TOOL_CALL_TEXT = acp_schema.ToolCall(
    tool_call_id="read_file-1",
    status="completed",
    kind="read",
    title="Read config.yaml",
    content=[
        acp_schema.ContentToolCallContent(
            type="content",
            content=acp_schema.TextContentBlock(
                type="text",
                text="database:\n  host: localhost\n  port: 5432",
            ),
        ),
    ],
)

TOOL_CALL_IN_PROGRESS = acp_schema.ToolCall(
    tool_call_id="shell-1",
    status="in_progress",
    kind="execute",
    title="Run npm install",
    content=[],
)

TOOL_CALL_FAILED = acp_schema.ToolCall(
    tool_call_id="fail-1",
    status="failed",
    kind="execute",
    title="Failed command",
    content=[
        acp_schema.ContentToolCallContent(
            type="content",
            content=acp_schema.TextContentBlock(
                type="text",
                text="Error: Command not found",
            ),
        ),
    ],
)

TOOL_CALL_EMPTY = acp_schema.ToolCall(
    tool_call_id="empty-1",
    status="completed",
    kind="execute",
    title="Empty tool (no content)",
    content=[],
)
