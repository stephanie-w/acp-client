from collections.abc import Iterable

from textual.widgets import Markdown
from textual.widgets._markdown import MarkdownBlock, MarkdownFence

from acp_client.menus import MenuItem


class ConversationCodeFence(MarkdownFence):
    def get_block_menu(self) -> Iterable[MenuItem]:
        yield from ()

    def get_block_content(self, destination: str) -> str | None:
        if destination == "clipboard":
            return str(self._content.plain)
        return str(self.source)


CUSTOM_BLOCKS = {"fence": ConversationCodeFence}


class ConversationMarkdown(Markdown):
    """Markdown widget with custom blocks."""

    def get_block_class(self, block_name: str) -> type[MarkdownBlock]:
        if (custom_block := CUSTOM_BLOCKS.get(block_name)) is not None:
            return custom_block
        return super().get_block_class(block_name)
