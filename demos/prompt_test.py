#!/usr/bin/env python3
"""Test the new prompt widget."""

import asyncio
from pathlib import Path

from textual.app import App, ComposeResult
from textual.pilot import Pilot
from textual.widgets import Static

from acp_client.ui.widgets.prompt import PromptArea


class PromptTestApp(App):
    """Simple app to test the prompt widget."""

    CSS = """
    Screen {
        align: center middle;
    }
    #container {
        width: 80%;
        height: 80%;
        border: solid $primary;
    }
    """

    def compose(self) -> ComposeResult:
        """Compose the test UI."""
        yield Static("Prompt Widget Test", id="title")
        yield PromptArea(project_dir=Path("."), id="prompt")

    async def on_mount(self) -> None:
        """Focus the prompt on mount."""
        self.query_one(PromptArea).focus()
        # Exit after a short delay for testing
        self.set_timer(0.5, self.exit)

    async def on_unmount(self) -> None:
        """Cleanup."""
        print("Prompt test completed successfully.")


if __name__ == "__main__":
    app = PromptTestApp()
    app.run(headless=True, size=(80, 24))
