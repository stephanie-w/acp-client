from collections.abc import Mapping
from typing import Any


NAME = "acp-client"
TITLE = "ACP Client"


def get_version() -> str:
    return "0.1.0"


def get_os_matrix(matrix: dict[str, str]) -> str | None:
    """Get the correct command for the current OS."""
    import sys

    if sys.platform == "win32":
        return matrix.get("win32") or matrix.get("*")
    return matrix.get("linux") or matrix.get("darwin") or matrix.get("*")


class About:
    def render(self, app: Any) -> str:
        return f"{TITLE} v{get_version()}"


about = About()
