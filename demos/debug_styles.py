#!/usr/bin/env python3
"""Debug styles and dimensions."""

from pathlib import Path
from textual.pilot import Pilot

from acp_client.app import ACPClient


async def debug_styles(pilot: Pilot) -> None:
    """Debug styles and dimensions."""
    app = pilot.app

    # Wait for mount
    await pilot.pause(0.3)

    # Get prompt widget
    prompt = app.query_one("#prompt")
    screen = app.screen

    print("\n=== Styles ===")
    print(f"Screen layout: {screen.styles.layout}")
    print(f"Screen grid_rows: {screen.styles.grid_rows}")
    print(f"Screen grid_columns: {screen.styles.grid_columns}")
    print(f"Screen height: {screen.styles.height}")

    print(f"\nPrompt styles:")
    print(f"  height: {prompt.styles.height}")
    print(f"  min_height: {prompt.styles.min_height}")
    print(f"  max_height: {prompt.styles.max_height}")
    print(f"  dock: {prompt.styles.dock}")
    print(f"  layout: {prompt.styles.layout}")

    # Get internal containers
    from textual.widgets import Label

    prompt_container = prompt.query_one("#prompt-container")
    text_prompt = prompt.query_one("#text-prompt")
    info_container = prompt.query_one("#info-container")
    label = prompt.query_one("#prompt", Label)

    print(f"\nPromptContainer height: {prompt_container.styles.height}")
    print(f"TextPrompt height: {text_prompt.styles.height}")
    print(f"InfoContainer height: {info_container.styles.height}")
    print(f"Label padding: {label.styles.padding}")

    # Get text area
    from acp_client.ui.widgets.prompt import PromptTextArea

    text_area = prompt.query_one(PromptTextArea)
    print(f"\nTextArea styles:")
    print(f"  height: {text_area.styles.height}")
    print(f"  max_height: {text_area.styles.max_height}")
    print(f"  width: {text_area.styles.width}")

    # Try to get computed heights
    print(f"\n=== Computed ===")
    print(f"Screen size: {screen.size}")
    print(f"Prompt size: {prompt.size}")
    print(f"Prompt container size: {prompt_container.size}")
    print(f"Text area size: {text_area.size}")

    # Exit
    await pilot.pause(0.5)
    app.exit()


if __name__ == "__main__":
    app = ACPClient(agent_data=None, project_dir=".")
    app.run(headless=True, size=(100, 40), auto_pilot=debug_styles)
    print("\nDebug complete.")
