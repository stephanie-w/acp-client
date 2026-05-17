from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field, HttpUrl, model_validator


class AgentType(StrEnum):
    """Agent type"""

    CODING = "coding"
    CHAT = "chat"


class OS(StrEnum):
    """Operating System identifier"""

    DARWIN = "darwin"
    LINUX = "linux"
    WINDOWS = "windows"
    ALL = "*"


class Command(BaseModel):
    """Used to perform an action associate with an Agent."""

    description: str
    """Describes what the script will do. For example: 'Install Claude Code'."""
    command: str
    """Command to run."""
    bootstrap_uv: bool = False
    """Bootstrap UV installer (set to `true` if the command users `uv`)."""


class Agent(BaseModel):
    """Describes an agent which the client can connect to. Currently only Agent Client Protocol is supported.

    This information is stoed within TOML files, where the filename is the "identity" key plus the extension ".toml"

    """

    active: bool = True
    """If `True` (default), the agent will be shown in the UI. If `False` the agent will be removed from the UI."""
    recommended: bool = False
    """Agent is in recommended set. Set to `True` in main branch only if previously agreed with Will McGugan."""
    identity: str = Field(default="Unknown", min_length=3)
    """A unique identifier for this agent. Should be a domain the agent developer owns,
    although it doesn't have to resolve to anything. Must be useable in a filename on all platforms.
    For example: 'claude.anthropic.ai'"""
    name: str
    """The name of the agent. For example: 'Claude Code'."""
    short_name: str
    """A short name, usable on the command line. Try to make it unique. For example: 'claude'."""
    url: HttpUrl
    """A URL for the agent."""
    protocol: Literal["acp"]
    """The protocol used by the agent. Currently only 'acp' is supported."""
    type: AgentType
    """The type of the agent. Currently "coding" or "chat". More types TBD."""
    author_name: str = ""
    """The author of the agent. For example 'Anthropic'."""
    author_url: str = ""
    """The authors homepage. For example 'https://www.anthropic.com/'."""
    publisher_name: str = ""
    """The publisher's name (individual or organization that wrote this data)."""
    publisher_url: str = ""
    """The publisher's url."""
    description: str
    """A description of the agent. A few sentences max. May contain content markup (https://textual.textualize.io/guide/content/#markup) if used subtly."""
    tags: list[str] = Field(default_factory=list)
    """Tags to categorize the agent (e.g, 'open-source', 'reasoning'). Should be empty for now."""
    help: str = ""
    """A Markdown document with additional details regarding the agent."""
    welcome: str = "# Welcome"
    """A Markdown document shown to the user when the conversation starts. Should contain a welcome message and any advice on getting started."""
    run_command: dict[OS, str] = Field(default_factory=dict)
    """Command to run the agent, by OS or wildcard."""
    actions: dict[OS, dict[str, Command]] = Field(default_factory=dict)
    """Scripts to perform actions, typically at least to install the agent."""

    @model_validator(mode="after")
    def check_run_command(self) -> "Agent":
        if not self.run_command:
            raise ValueError("run_command cannot be empty")
        return self
