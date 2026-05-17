#!/usr/bin/env python3
"""Debug the layout issue."""

from pathlib import Path
from textual.pilot import Pilot

from acp_client.app import ACPClient


async def debug_layout(pilot: Pilot) -> None:
    """Debug layout and exit."""
    app = pilot.app

    # Print widget tree
    print("\n=== Widget Tree ===")

    def print_tree(widget, depth=0):
        indent = "  " * depth
        classes = f" [{' '.join(widget.classes)}]" if widget.classes else ""
        print(f"{indent}{widget.__class__.__name__}(id={widget.id}){classes}")
        for child in widget.children:
            print_tree(child, depth + 1)

    print_tree(app)

    # Check prompt position
    prompt = app.query_one("#prompt")
    print(f"\n=== Prompt Info ===")
    print(f"Prompt class: {prompt.__class__.__name__}")
    print(
        f"Prompt parent: {prompt.parent.__class__.__name__ if prompt.parent else None}"
    )
    print(f"Prompt id: {prompt.id}")
    print(f"Prompt has focus: {prompt.has_focus}")

    # Check text area
    try:
        text_area = prompt.query_one("PromptTextArea")
        print(f"TextArea has focus: {text_area.has_focus}")
        print(f"TextArea text: {repr(text_area.text)}")
    except Exception as e:
        print(f"Error finding text area: {e}")

    # Exit after brief pause
    await pilot.pause(0.5)
    app.exit()


if __name__ == "__main__":
    app = ACPClient(agent_data=None, project_dir=".")
    app.run(headless=True, size=(100, 40), auto_pilot=debug_layout)
    print("\nDebug complete.")
