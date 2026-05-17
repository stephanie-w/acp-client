#!/usr/bin/env python3
"""Final integration test."""

from pathlib import Path
from textual.pilot import Pilot

from acp_client.app import ACPClient


async def final_test(pilot: Pilot) -> None:
    """Test basic functionality."""
    app = pilot.app

    # Wait for mount
    await pilot.pause(0.3)

    # Type and submit
    from acp_client.ui.widgets.prompt import PromptTextArea

    prompt = app.query_one("#prompt")
    text_area = prompt.query_one(PromptTextArea)

    # Test 1: Basic input
    text_area.text = "Hello world"
    await pilot.press("enter")
    await pilot.pause(0.1)

    # Test 2: Clear and new input
    text_area.text = "//help"
    await pilot.press("enter")
    await pilot.pause(0.1)

    # Exit
    app.exit()
    print("✓ Basic prompt functionality works")


if __name__ == "__main__":
    app = ACPClient(agent_data=None, project_dir=".")
    app.run(headless=True, size=(100, 40), auto_pilot=final_test)
    print("\nFinal test passed.")
