#!/usr/bin/env python3
"""Test Enter key in prompt."""

from pathlib import Path
from textual.pilot import Pilot
from textual.keys import Keys

from acp_client.app import ACPClient


async def test_enter(pilot: Pilot) -> None:
    """Test Enter key."""
    app = pilot.app

    # Focus prompt
    prompt = app.query_one("#prompt")
    print(f"Prompt focused: {prompt.has_focus}")

    # Try to focus text area directly
    from acp_client.ui.widgets.prompt import PromptTextArea

    try:
        text_area = prompt.query_one(PromptTextArea)
        text_area.focus()
        print(f"TextArea focused: {text_area.has_focus}")

        # Type something
        text_area.text = "test input"
        print(f"TextArea text set to: {text_area.text}")

        # Press Enter
        print("Pressing Enter...")
        await pilot.press("enter")

        # Wait a bit
        await pilot.pause(0.5)

    except Exception as e:
        print(f"Error: {e}")
        import traceback

        traceback.print_exc()

    # Exit
    app.exit()


if __name__ == "__main__":
    app = ACPClient(agent_data=None, project_dir=".")
    app.run(headless=True, size=(100, 40), auto_pilot=test_enter)
    print("\nTest complete.")
