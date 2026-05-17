#!/usr/bin/env python3
"""Test the full app with new prompt."""

from pathlib import Path
from textual.pilot import Pilot

from acp_client.app import ACPClient


async def auto_exit(pilot: Pilot) -> None:
    """Auto-pilot that exits quickly."""
    await pilot.pause(0.1)
    pilot.app.exit()


if __name__ == "__main__":
    app = ACPClient(agent_data=None, project_dir=".")
    app.run(headless=True, size=(80, 24), auto_pilot=auto_exit)
    print("App test completed successfully.")
