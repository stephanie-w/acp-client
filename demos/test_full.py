#!/usr/bin/env python3
"""Test full layout and focus."""

from pathlib import Path
from textual.pilot import Pilot

from acp_client.app import ACPClient


async def test_layout(pilot: Pilot) -> None:
    """Test layout and focus."""
    app = pilot.app

    # Wait for mount
    await pilot.pause(0.2)

    # Check prompt focus
    prompt = app.query_one("#prompt")
    print(f"Prompt has_focus: {prompt.has_focus}")

    # Check text area focus
    from acp_client.ui.widgets.prompt import PromptTextArea

    text_area = prompt.query_one(PromptTextArea)
    print(f"TextArea has_focus: {text_area.has_focus}")
    print(f"TextArea can_focus: {text_area.can_focus}")

    # Try typing
    print("Typing 'hello'")
    text_area.text = "hello"
    await pilot.press("enter")

    await pilot.pause(0.2)

    # Exit
    app.exit()


if __name__ == "__main__":
    app = ACPClient(agent_data=None, project_dir=".")
    app.run(headless=True, size=(100, 40), auto_pilot=test_layout)
    print("\nTest complete.")
