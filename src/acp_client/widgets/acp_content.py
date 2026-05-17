from acp import schema as acp_schema
from textual import containers, widgets
from textual.app import ComposeResult


class ACPToolCallContent(containers.VerticalGroup):
    def __init__(
        self,
        content: list[
            acp_schema.ContentToolCallContent
            | acp_schema.FileEditToolCallContent
            | acp_schema.TerminalToolCallContent
        ],
        *,
        id: str | None = None,
        classes: str | None = None,
    ) -> None:
        self._content = content
        super().__init__(id=id, classes=classes)

    def compose(self) -> ComposeResult:
        for content in self._content:
            if isinstance(content, acp_schema.ContentToolCallContent):
                if content.content.type == "text":
                    yield widgets.Markdown(content.content.text)
            elif isinstance(content, acp_schema.FileEditToolCallContent):
                from acp_client.widgets.diff_view import DiffView

                yield DiffView(
                    content.path, content.path, content.old_text or "", content.new_text
                )
