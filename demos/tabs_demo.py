import asyncio

from textual import on, work
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.widgets import Input, RichLog, TabbedContent, TabPane


class TabsDemo(App):
    CSS = """
        Input { dock: bottom; }
    """
    BINDINGS = [
        Binding("ctrl+right", "next_tab", "Next Tab"),
        Binding("ctrl+left", "previous_tab", "Previous Tab"),
    ]

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.tab_list = ["chat-tab", "reasoning-tab", "logs-tab"]

    def action_previous_tab(self) -> None:
        current_index = self.tab_list.index(self.query_one(TabbedContent).active)
        previous_index = (current_index - 1) % len(self.tab_list)
        self.query_one(TabbedContent).active = self.tab_list[previous_index]

    def action_next_tab(self) -> None:
        current_index = self.tab_list.index(self.query_one(TabbedContent).active)
        next_index = (current_index + 1) % len(self.tab_list)
        self.query_one(TabbedContent).active = self.tab_list[next_index]

    def compose(self) -> ComposeResult:
        with TabbedContent():
            with TabPane("Chat", id="chat-tab"):
                yield RichLog(id="chat-log")
            with TabPane("Reasoning", id="reasoning-tab"):
                yield RichLog(id="reasoning-log")
            with TabPane("Logs", id="logs-tab"):
                yield RichLog(id="rpc-log")
        yield Input(placeholder="Type here...")

    @on(Input.Submitted)
    @work
    async def handle_input(self, event: Input.Submitted) -> None:
        user_text = event.value
        event.input.value = ""

        chat_log = self.query_one("#chat-log", RichLog)
        reasoning_log = self.query_one("#reasoning-log", RichLog)

        chat_log.write(f"USER: {user_text}")

        reasoning_log.write(f" --- Thinking about {user_text} ---")
        for i in range(5):
            await asyncio.sleep(0.4)
            reasoning_log.write(f"STEP {i + 1}: Analyzing dependencies...")

        chat_log.write("AGENT: Here is your answer")


if __name__ == "__main__":
    TabsDemo().run()
