from __future__ import annotations

from asyncio import Future
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, NamedTuple, TYPE_CHECKING

from acp import schema as acp_schema
import rich.repr
from textual.message import Message

from acp_client.acp.encode_tool_call_id import encode_tool_call_id
from acp_client.answer import Answer


class Mode(NamedTuple):
    """An agent mode."""

    id: str
    name: str
    description: str | None


class ToolState(NamedTuple):
    """The state of a terminal tool."""

    output: str
    truncated: bool
    return_code: int | None


class AgentMessage(Message):
    """Base class for messages originating from the Agent."""

    pass


@dataclass
class Thinking(AgentMessage):
    """The agent is reporting its thought process."""

    type: str
    text: str


@dataclass
class UpdateStatusLine(AgentMessage):
    """The agent is requesting an update to the status bar."""

    status_line: str


@dataclass
class Update(AgentMessage):
    """The agent is reporting a text content chunk."""

    type: str
    text: str


@dataclass
class UserMessage(Message):
    """Message from the user to the agent."""

    type: str
    text: str


@dataclass
@rich.repr.auto
class RequestPermission(AgentMessage):
    """The agent is requesting permission for a tool call."""

    options: list[acp_schema.PermissionOption]
    tool_call: acp_schema.ToolCallUpdate
    result_future: Future[Answer]


@dataclass
class Plan(AgentMessage):
    """The agent is reporting its plan for the current turn."""

    entries: list[acp_schema.PlanEntry]


@dataclass
class ToolCall(AgentMessage):
    """The agent is reporting a new tool call."""

    tool_call: acp_schema.ToolCall

    @property
    def tool_id(self) -> str:
        """An id suitable for use as a terminal or UI identifier."""
        return encode_tool_call_id(self.tool_call.tool_call_id)


@dataclass
class ToolCallUpdate(AgentMessage):
    """The agent is reporting an update to an existing tool call."""

    tool_call: acp_schema.ToolCall
    update: acp_schema.ToolCallUpdate

    @property
    def tool_id(self) -> str:
        """An id suitable for use as a terminal or UI identifier."""
        return encode_tool_call_id(self.tool_call.tool_call_id)


@dataclass
class AvailableCommandsUpdate(AgentMessage):
    """The agent is reporting its available slash commands."""

    commands: list[acp_schema.AvailableCommand]


@dataclass
class CreateTerminal(AgentMessage):
    """Request a terminal in the conversation."""

    terminal_id: str
    command: str
    result_future: Future[bool]
    args: list[str] | None = None
    cwd: str | None = None
    env: Mapping[str, str] | None = None
    output_byte_limit: int | None = None


@dataclass
class KillTerminal(AgentMessage):
    """Kill a terminal process."""

    terminal_id: str


@dataclass
class GetTerminalState(AgentMessage):
    """Get the state of a terminal."""

    terminal_id: str
    result_future: Future[ToolState]


@dataclass
class ReleaseTerminal(AgentMessage):
    """Release a terminal."""

    terminal_id: str


@dataclass
class WaitForTerminalExit(AgentMessage):
    """Wait for a terminal to exit."""

    terminal_id: str
    result_future: Future[tuple[int, str | None]]


@rich.repr.auto
@dataclass
class SetModes(AgentMessage):
    """Set the available and current modes from the agent."""

    current_mode: str
    modes: dict[str, Mode]


@dataclass
class ModeUpdate(AgentMessage):
    """Agent informed us about a mode change."""

    current_mode: str


@dataclass
class ConfigOptionsUpdate(AgentMessage):
    """The agent is reporting its available configuration options."""

    config_options: list[acp_schema.SessionConfigOption]


@dataclass
class UsageWarning(AgentMessage):
    """The agent reported token usage has crossed a warning threshold."""

    percentage: float


@dataclass
class SetModelState(AgentMessage):
    """The agent is reporting its available models."""

    current_model_id: str
    available_models: list[acp_schema.ModelInfo]
