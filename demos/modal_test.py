#!/usr/bin/env python3
"""Test modal screen implementation."""

from textual import on
from textual.app import App, ComposeResult
from textual.containers import Container
from textual.screen import ModalScreen
from textual.widgets import Button, Label


class TestModal(ModalScreen[str | None]):
    """Simple test modal."""

    def compose(self) -> ComposeResult:
        with Container():
            yield Label("Test Modal")
            yield Button("OK", variant="primary", id="ok-button")
            yield Button("Cancel", variant="default", id="cancel-button")

    @on(Button.Pressed, "#ok-button")
    def handle_ok(self) -> None:
        self.dismiss("OK")

    @on(Button.Pressed, "#cancel-button")
    def handle_cancel(self) -> None:
        self.dismiss(None)


class ModalTestApp(App[None]):
    """Test app for modal screens."""

    def compose(self) -> ComposeResult:
        yield Button("Show Modal", variant="primary", id="show-modal")

    @on(Button.Pressed, "#show-modal")
    async def handle_show_modal(self) -> None:
        """Show modal and wait for result."""
        print("Showing modal...")
        try:
            # Try different approaches
            result = await self.push_screen_wait(TestModal())
            print(f"Modal result: {result}")
        except Exception as e:
            print(f"Error: {e}")
            print("Trying alternative approach...")
            # Try with run_worker
            self.run_worker(self._show_modal_worker())

    async def _show_modal_worker(self) -> None:
        """Worker to show modal."""
        result = await self.push_screen_wait(TestModal())
        print(f"Worker modal result: {result}")


if __name__ == "__main__":
    app = ModalTestApp()
    app.run()
