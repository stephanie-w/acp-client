from __future__ import annotations

import asyncio
from contextlib import suppress
from copy import deepcopy
from datetime import datetime
import json
import os
from pathlib import Path
from typing import Any, cast

import acp as acp_sdk
from acp import schema as acp_schema
import rich.repr

import acp_client
from acp_client import constants, paths
from acp_client.acp import messages
from acp_client.acp.prompt import build as build_prompt
from acp_client.agent import AgentBase, AgentFail, AgentReady
from acp_client.agent_schema import Agent as AgentData
from acp_client.answer import Answer
from acp_client.db import DB


# Union type for content blocks (not exported by SDK)
ContentBlock = (
    acp_schema.TextContentBlock
    | acp_schema.ImageContentBlock
    | acp_schema.AudioContentBlock
    | acp_schema.ResourceContentBlock
    | acp_schema.EmbeddedResourceContentBlock
)

PROTOCOL_VERSION = 1


def generate_datetime_filename(
    prefix: str, suffix: str, datetime_format: str | None = None
) -> str:
    """Generate a filename which includes the current date and time.

    Useful for ensuring a degree of uniqueness when saving files.

    Args:
        prefix: Prefix to attach to the start of the filename, before the timestamp string.
        suffix: Suffix to attach to the end of the filename, after the timestamp string.
            This should include the file extension.
        datetime_format: The format of the datetime to include in the filename.
            If None, the ISO format will be used.
    """
    if datetime_format is None:
        dt = datetime.now().isoformat()
    else:
        dt = datetime.now().strftime(datetime_format)

    file_name_stem = f"{prefix} {dt}"
    for reserved in ' <>:"/\\|?*.':
        file_name_stem = file_name_stem.replace(reserved, "_")
    return file_name_stem + suffix


@rich.repr.auto
class SdkAgent(AgentBase, acp_sdk.Client):
    """An agent that uses the ACP SDK for protocol handling."""

    def __init__(
        self,
        project_root: Path,
        agent: AgentData,
        session_id: str | None,
        session_pk: int | None = None,
    ) -> None:
        super().__init__(project_root)

        self._agent_data = agent
        self.session_id = session_id
        self.session_pk = session_pk
        self._target: Any = None

        self._agent_task: asyncio.Task[None] | None = None
        self._process: asyncio.subprocess.Process | None = None
        self._sdk_connection: acp_sdk.ClientSideConnection | None = None

        self.agent_capabilities = acp_schema.AgentCapabilities(
            load_session=False,
            prompt_capabilities=acp_schema.PromptCapabilities(
                audio=False,
                embedded_context=False,
                image=False,
            ),
        )
        self.auth_methods: list[acp_schema.AuthMethod] = []
        self.tool_calls: dict[str, acp_schema.ToolCall] = {}
        self.config_options: list[acp_schema.SessionConfigOption] = []
        self._model_state: acp_schema.SessionModelState | None = None

        self._terminal_count: int = 0
        self._usage_75_notified: bool = False
        self._usage_95_notified: bool = False

        self.message_queue: asyncio.Queue[Any] = asyncio.Queue()

        self._log_file_path: Path | None = None
        if log_path := os.environ.get("ACP_CLIENT_LOG"):
            self._log_file_path = Path(log_path).resolve().absolute()
            with suppress(OSError):
                self._log_file_path.unlink(missing_ok=True)

    @property
    def command(self) -> str | None:
        """The command used to launch the agent, or `None` if there isn't one."""
        acp_command = acp_client.get_os_matrix(
            cast(dict[str, str], self._agent_data.run_command)
        )
        return acp_command

    @property
    def supports_load_session(self) -> bool:
        """Does the agent support loading sessions?"""
        return self.agent_capabilities.load_session or False

    def __rich_repr__(self) -> rich.repr.Result:
        yield self.project_root_path
        yield self.command

    def log(self, line: str) -> None:
        """Write text to the agent log file.

        Args:
            line: Text to be logged.

        """
        if self._log_file_path is None:
            return
        try:
            with self._log_file_path.open("at") as log_file:
                log_file.write(f"{line.rstrip()}\n")
        except OSError:
            pass

    async def start(self, target: Any = None) -> None:
        """Start the agent."""
        self._target = target
        if self._log_file_path is not None:
            try:
                await asyncio.to_thread(
                    self._log_file_path.parent.mkdir, parents=True, exist_ok=True
                )
            except OSError:
                pass
        self._agent_task = asyncio.create_task(self._run_agent())

    async def send_prompt(self, prompt: str) -> str | None:
        """Send a prompt to the agent.

        !!! note
            This method blocks as it may defer to a thread to read resources.

        Args:
            prompt: Prompt text.
        """
        prompt_content_blocks = await asyncio.to_thread(
            build_prompt, self.project_root_path, prompt
        )
        return await self._sdk_prompt(prompt_content_blocks)

    async def set_mode(self, mode_id: str) -> str | None:
        """Update the current mode with the agent."""
        if not self.session_id or not self._sdk_connection:
            return None
        self.log(f"[agent] set_mode: mode_id={mode_id}")
        try:
            await self._sdk_connection.set_session_mode(mode_id, self.session_id)
        except Exception as e:
            return str(e)
        return None

    async def cancel(self) -> bool:
        """Cancel prompt."""
        if not self.session_id or not self._sdk_connection:
            return False
        self.log("[agent] cancel")
        try:
            await self._sdk_connection.cancel(self.session_id)
            return True
        except Exception:
            return False

    async def set_session_name(self, name: str) -> None:
        """Set the session name."""
        if self.session_pk is None:
            return
        db = DB()
        await db.session_update_title(self.session_pk, name)

    async def stop(self) -> None:
        """Gracefully stop the process."""
        if self.session_pk is not None:
            db = DB()
            await db.session_update_last_used(self.session_pk)

        if self._process is not None:
            try:
                self._process.terminate()
            except OSError:
                pass
        if self._sdk_connection is not None:
            await self._sdk_connection.close()

    # --------------------------------------------------------------------------
    # ACP SDK Client protocol implementation
    # --------------------------------------------------------------------------

    async def request_permission(
        self,
        options: list[acp_schema.PermissionOption],
        session_id: str,
        tool_call: acp_schema.ToolCallUpdate,
        **kwargs: Any,
    ) -> acp_schema.RequestPermissionResponse:
        """Agent requests permission to make a tool call."""
        tool_call_id = tool_call.tool_call_id
        self.log(
            f"[agent] request_permission: tool_call_id={tool_call_id}, options_count={len(options)}"
        )

        # Store tool call
        if tool_call_id in self.tool_calls:
            current_tool_call = self.tool_calls[tool_call_id]
            update_data = tool_call.model_dump(exclude_unset=True)
            merged_data = current_tool_call.model_dump()
            merged_data.update(update_data)
            self.tool_calls[tool_call_id] = acp_schema.ToolCall.model_validate(
                merged_data
            )
        else:
            # We need to create a ToolCall from ToolCallUpdate
            update_data = tool_call.model_dump(exclude_unset=True)
            if "title" not in update_data or not update_data["title"]:
                update_data["title"] = "Tool call"
            # Ensure mandatory fields for ToolCall
            if "status" not in update_data:
                update_data["status"] = "pending"
            if "kind" not in update_data:
                update_data["kind"] = "other"
            if "content" not in update_data:
                update_data["content"] = []

            self.tool_calls[tool_call_id] = acp_schema.ToolCall.model_validate(
                update_data
            )

        result_future: asyncio.Future[Answer] = asyncio.Future()
        deepcopy(self.tool_calls[tool_call_id])

        # Create a ToolCallUpdate from tool_call for messages.RequestPermission
        # Wait, messages.RequestPermission expects acp_schema.ToolCallUpdate
        message = messages.RequestPermission(
            options,
            tool_call,
            result_future,
        )
        self.post_message(message)
        await result_future
        ask_result = result_future.result()

        outcome = acp_schema.AllowedOutcome(
            option_id=ask_result.id,
            outcome="selected",
        )
        return acp_schema.RequestPermissionResponse(outcome=outcome)

    async def session_update(
        self,
        session_id: str,
        update: acp_schema.UserMessageChunk
        | acp_schema.AgentMessageChunk
        | acp_schema.AgentThoughtChunk
        | acp_schema.ToolCallStart
        | acp_schema.ToolCallProgress
        | acp_schema.AgentPlanUpdate
        | acp_schema.AvailableCommandsUpdate
        | acp_schema.CurrentModeUpdate
        | acp_schema.ConfigOptionUpdate
        | acp_schema.SessionInfoUpdate
        | acp_schema.UsageUpdate,
        **kwargs: Any,
    ) -> None:
        """Handle session updates from agent."""
        # Log the update type only (never content)
        update_type = type(update).__name__
        type_label = update_type.replace("Chunk", "").replace("Update", "")

        # Extra debug logging for thoughts and messages
        if isinstance(
            update, (acp_schema.AgentThoughtChunk, acp_schema.AgentMessageChunk)
        ):
            content_type = update.content.type if update.content else None
            self.log(
                f"[agent] session/update type={type_label}, content_type={content_type}"
            )
        elif isinstance(
            update, (acp_schema.ToolCallStart, acp_schema.ToolCallProgress)
        ):
            self.log(
                f"[agent] session/update type={type_label}, tool_call_id={update.tool_call_id}, "
                f"title={update.title}, kind={update.kind}, status={update.status}"
            )
        else:
            self.log(f"[agent] session/update type={type_label}")

        status_line: str | None = None
        if kwargs and (field_meta := kwargs.get("field_meta")) is not None:
            if (
                open_hands_metrics := field_meta.get("openhands.dev/metrics")
            ) is not None:
                status_line = open_hands_metrics.get("status_line")

        # Convert based on update type
        if isinstance(update, acp_schema.AgentMessageChunk):
            content = update.content
            if content.type == "text":
                text = content.text
                self.post_message(messages.Update("text", text))
        elif isinstance(update, acp_schema.AgentThoughtChunk):
            content = update.content
            if content.type == "text":
                text = content.text
                self.post_message(messages.Thinking("text", text))
        elif isinstance(update, acp_schema.ToolCallStart):
            self._on_tool_call(update)
        elif isinstance(update, acp_schema.ToolCallProgress):
            self._on_tool_call_update(update)
        elif isinstance(update, acp_schema.AvailableCommandsUpdate):
            self.post_message(
                messages.AvailableCommandsUpdate(update.available_commands)
            )
        elif isinstance(update, acp_schema.CurrentModeUpdate):
            self.post_message(messages.ModeUpdate(update.current_mode_id))
        elif isinstance(update, acp_schema.ConfigOptionUpdate):
            # Not currently handled
            pass
        elif isinstance(update, acp_schema.SessionInfoUpdate):
            # Not currently handled
            pass
        elif isinstance(update, acp_schema.UsageUpdate):
            used = update.used
            size = update.size
            percentage = (used / size * 100) if size > 0 else 0
            cost_str = ""
            if update.cost:
                cost_str = f" | ${update.cost.amount:.4f}"
            status_line = (
                f"Context: {used:,} / {size:,} tokens ({percentage:.1f}%){cost_str}"
            )
            self.post_message(messages.UpdateStatusLine(status_line))
            if percentage >= 95 and not self._usage_95_notified:
                self._usage_95_notified = True
                self.post_message(messages.UsageWarning(percentage))
            elif percentage >= 75 and not self._usage_75_notified:
                self._usage_75_notified = True
                self.post_message(messages.UsageWarning(percentage))
        elif isinstance(update, acp_schema.AgentPlanUpdate):
            self.post_message(messages.Plan(update.entries))
        elif isinstance(update, acp_schema.UserMessageChunk):
            # User message chunk (should not happen in normal flow)
            pass

        if status_line is not None:
            self.post_message(messages.UpdateStatusLine(status_line))

    async def write_text_file(
        self, content: str, path: str, session_id: str, **kwargs: Any
    ) -> acp_schema.WriteTextFileResponse | None:
        """Write a file in the project."""
        self.log(f"[agent] write_text_file: path={path}, content_length={len(content)}")
        write_path = self.project_root_path / path
        write_path.write_text(content, encoding="utf-8", errors="ignore")
        return None

    async def read_text_file(
        self,
        path: str,
        session_id: str,
        limit: int | None = None,
        line: int | None = None,
        **kwargs: Any,
    ) -> acp_schema.ReadTextFileResponse:
        """Read a file in the project."""
        self.log(f"[agent] read_text_file: path={path}, limit={limit}, line={line}")
        read_path = self.project_root_path / path
        try:
            text = read_path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            text = ""
        if line is not None:
            line = max(0, line - 1)
            if limit is None:
                text = "\n".join(text.splitlines()[line:])
            else:
                text = "\n".join(text.splitlines()[line : line + limit])
        return acp_schema.ReadTextFileResponse(content=text)

    async def create_terminal(
        self,
        command: str,
        session_id: str,
        args: list[str] | None = None,
        cwd: str | None = None,
        env: list[acp_schema.EnvVariable] | None = None,
        output_byte_limit: int | None = None,
        **kwargs: Any,
    ) -> acp_schema.CreateTerminalResponse:
        """Create a terminal."""
        self.log(
            f"[agent] create_terminal: command={command[:50]}..., args={args}, cwd={cwd}"
        )
        self._terminal_count += 1
        terminal_id = f"terminal-{self._terminal_count}"

        terminal_env = (
            {variable.name: variable.value for variable in env} if env else {}
        )
        result_future: asyncio.Future[bool] = asyncio.Future()
        self.post_message(
            messages.CreateTerminal(
                terminal_id,
                command=command,
                args=args,
                cwd=cwd,
                env=terminal_env,
                output_byte_limit=output_byte_limit,
                result_future=result_future,
            )
        )
        await result_future
        if not result_future.result():
            raise acp_sdk.RequestError(-32000, "Failed to create a terminal.")
        return acp_schema.CreateTerminalResponse(terminal_id=terminal_id)

    async def terminal_output(
        self, session_id: str, terminal_id: str, **kwargs: Any
    ) -> acp_schema.TerminalOutputResponse:
        """Get terminal output."""
        self.log(f"[agent] terminal_output: terminal_id={terminal_id}")
        from acp_client.acp.messages import ToolState

        result_future: asyncio.Future[ToolState] = asyncio.Future()

        if not self.post_message(messages.GetTerminalState(terminal_id, result_future)):
            raise RuntimeError("Unable to get terminal output")

        await result_future
        terminal_state = result_future.result()

        exit_status: acp_schema.TerminalExitStatus | None = None
        if (return_code := terminal_state.return_code) is not None:
            exit_status = acp_schema.TerminalExitStatus(exit_code=return_code)

        return acp_schema.TerminalOutputResponse(
            output=terminal_state.output,
            truncated=terminal_state.truncated,
            exit_status=exit_status,
        )

    async def release_terminal(
        self, session_id: str, terminal_id: str, **kwargs: Any
    ) -> acp_schema.ReleaseTerminalResponse | None:
        """Release a terminal."""
        self.log(f"[agent] release_terminal: terminal_id={terminal_id}")
        self.post_message(messages.ReleaseTerminal(terminal_id))
        return acp_schema.ReleaseTerminalResponse()

    async def wait_for_terminal_exit(
        self, session_id: str, terminal_id: str, **kwargs: Any
    ) -> acp_schema.WaitForTerminalExitResponse:
        """Wait for terminal exit."""
        self.log(f"[agent] wait_for_terminal_exit: terminal_id={terminal_id}")
        result_future: asyncio.Future[tuple[int, str | None]] = asyncio.Future()
        if not self.post_message(
            messages.WaitForTerminalExit(terminal_id, result_future)
        ):
            raise RuntimeError("Unable to wait for terminal exit; no terminal found")

        await result_future
        return_code, signal = result_future.result()
        return acp_schema.WaitForTerminalExitResponse(
            exit_code=return_code, signal=signal
        )

    async def kill_terminal(
        self, session_id: str, terminal_id: str, **kwargs: Any
    ) -> acp_schema.KillTerminalCommandResponse | None:
        """Kill a terminal."""
        self.log(f"[agent] kill_terminal: terminal_id={terminal_id}")
        self.post_message(messages.KillTerminal(terminal_id))
        return acp_schema.KillTerminalCommandResponse()

    async def ext_method(self, method: str, params: dict[str, Any]) -> dict[str, Any]:
        """Handle extended method."""
        self.log(f"[agent] ext_method: method={method}")
        raise acp_sdk.RequestError.method_not_found(method)

    async def ext_notification(self, method: str, params: dict[str, Any]) -> None:
        """Handle extended notification."""
        self.log(f"[agent] ext_notification: method={method}")

    def on_connect(self, conn: acp_sdk.Agent) -> None:
        """Called when connection is established."""
        self.log(f"[agent] on_connect: agent={conn}")

    # --------------------------------------------------------------------------
    # Internal methods
    # --------------------------------------------------------------------------

    def post_message(self, message: Any) -> bool:
        """Post a message to the message target (the Conversation)."""
        if self._target is not None:
            self._target.post_message(message)
        self.message_queue.put_nowait(message)
        return True

    def _on_tool_call(self, tool_call: acp_schema.ToolCall) -> None:
        """Handle a new tool call."""
        self.tool_calls[tool_call.tool_call_id] = tool_call
        self.post_message(messages.ToolCall(tool_call))

    def _on_tool_call_update(self, update: acp_schema.ToolCallUpdate) -> None:
        """Handle a tool call update."""
        tool_call_id = update.tool_call_id
        if tool_call_id in self.tool_calls:
            current_tool_call = self.tool_calls[tool_call_id]
            # Update the existing tool call with non-None values from the update
            update_data = update.model_dump(exclude_unset=True)

            merged_data = current_tool_call.model_dump()
            merged_data.update(update_data)
            new_tool_call = acp_schema.ToolCall.model_validate(merged_data)
            self.tool_calls[tool_call_id] = new_tool_call

            self.post_message(messages.ToolCallUpdate(new_tool_call, update))
        else:
            # The agent can send a tool call update, without previously sending the tool call
            update_data = update.model_dump(exclude_unset=True)
            if "title" not in update_data or not update_data["title"]:
                update_data["title"] = "Tool call"
            # Ensure mandatory fields for ToolCall
            if "status" not in update_data:
                update_data["status"] = "pending"
            if "kind" not in update_data:
                update_data["kind"] = "other"
            if "content" not in update_data:
                update_data["content"] = []

            current_tool_call = acp_schema.ToolCall.model_validate(update_data)
            self.tool_calls[tool_call_id] = current_tool_call
            self.post_message(messages.ToolCall(current_tool_call))

    async def _run_agent(self) -> None:
        """Task to communicate with the agent subprocess using SDK."""
        PIPE = asyncio.subprocess.PIPE
        env = os.environ.copy()
        env["ACP_CLIENT_CWD"] = str(self.project_root_path.absolute())

        if (command := self.command) is None:
            self.post_message(
                AgentFail("Failed to start agent; no run command for this OS")
            )
            return

        self.log(f"[system] command: {command}")
        self.log(f"[system] cwd: {self.project_root_path}")

        try:
            process = self._process = await asyncio.create_subprocess_shell(
                command,
                stdin=PIPE,
                stdout=PIPE,
                stderr=PIPE,
                env=env,
                cwd=str(self.project_root_path),
                limit=10 * 1024 * 1024,
            )
            self.log(f"[system] process started pid={process.pid}")
        except Exception as error:
            self.log(f"[system] failed to start process: {error}")
            self.post_message(AgentFail("Failed to start agent", details=str(error)))
            return

        assert process.stdout is not None
        assert process.stdin is not None
        assert process.stderr is not None

        # Create SDK connection
        self._sdk_connection = acp_sdk.connect_to_agent(
            self, process.stdin, process.stdout
        )

        # Initialize protocol
        await self._sdk_initialize()

        if self.session_id is None:
            # Create a new session
            await self._sdk_new_session()
        else:
            # Load existing session
            self.log(
                f"[system] Attempting to load session, load_session capability: {self.agent_capabilities.load_session}"
            )
            if not self.agent_capabilities.load_session:
                self.post_message(
                    AgentFail(
                        "Resume not supported",
                        f"{self._agent_data.name} does not currently support resuming sessions.",
                        help="no_resume",
                    )
                )
                return
            await self._sdk_load_session()
            if self.session_pk is not None:
                db = DB()
                await db.session_update_last_used(self.session_pk)

        self.log("[system] Posting AgentReady message")
        self.post_message(AgentReady())

        # Read stderr in background
        async def read_stderr() -> None:
            assert process.stderr is not None
            while line := await process.stderr.readline():
                self.log(f"[agent stderr] {line.decode('utf-8', 'replace').strip()}")

        stderr_task = asyncio.create_task(read_stderr())

        # Wait for process to exit
        await process.wait()
        stderr_task.cancel()

        if process.returncode:
            assert process.stderr is not None
            fail_details = (await process.stderr.read()).decode("utf-8", "replace")
            self.post_message(
                AgentFail(
                    f"Agent returned a failure code: [b]{process.returncode}",
                    details=fail_details,
                )
            )

        self._process = None

    async def _sdk_initialize(self) -> None:
        """Initialize agent using SDK."""
        assert self._sdk_connection is not None
        self.log("[system] _sdk_initialize started")
        response = await self._sdk_connection.initialize(
            PROTOCOL_VERSION,
            acp_schema.ClientCapabilities(
                fs=acp_schema.FileSystemCapability(
                    read_text_file=True,
                    write_text_file=True,
                ),
                terminal=True,
            ),
            acp_schema.Implementation(
                name=acp_client.NAME,
                title=acp_client.TITLE,
                version=acp_client.get_version(),
            ),
        )
        self.log(f"[system] _sdk_initialize finished: {response is not None}")

        # Store agent capabilities
        if agent_capabilities := response.agent_capabilities:
            self.agent_capabilities = agent_capabilities
            self.log(
                f"[system] Agent capabilities updated: load_session={self.agent_capabilities.load_session}"
            )
        if auth_methods := response.auth_methods:
            self.auth_methods = auth_methods

    async def _sdk_new_session(self) -> None:
        """Create a new session using SDK."""
        assert self._sdk_connection is not None
        self.log("[system] _sdk_new_session started")
        response = await self._sdk_connection.new_session(
            str(self.project_root_path),
            [],
        )
        self.log(f"[system] _sdk_new_session finished: {response is not None}")
        self.session_id = response.session_id

        if self.supports_load_session:
            db = DB()
            project_name = self.project_root_path.name
            session_name = f"{self._agent_data.name} - {project_name}"
            self.session_pk = await db.session_new(
                session_name,
                self._agent_data.name,
                self._agent_data.identity,
                self.session_id,
                protocol="acp",
                meta={
                    "cwd": str(self.project_root_path),
                    "agent_data": self._agent_data,
                },
            )

        if (modes := response.modes) is not None:
            current_mode = modes.current_mode_id
            available_modes = modes.available_modes
            modes_update = {
                mode.id: messages.Mode(mode.id, mode.name, mode.description)
                for mode in available_modes
            }
            self.post_message(messages.SetModes(current_mode, modes_update))

        if (models := response.models) is not None:
            self._model_state = models
            self.post_message(
                messages.SetModelState(models.current_model_id, models.available_models)
            )

        if response.config_options is not None:
            self.config_options = response.config_options
            self.post_message(messages.ConfigOptionsUpdate(self.config_options))

    async def _sdk_load_session(self) -> None:
        """Load existing session using SDK."""
        self.log("[system] _sdk_load_session started")
        assert self._sdk_connection is not None
        assert self.session_id is not None, "Session id must be set"
        cwd = str(self.project_root_path)
        if self.session_pk is not None:
            self.log("[system] _sdk_load_session: fetching session from DB")
            db = DB()
            if (session := await db.session_get(self.session_pk)) is not None:
                self.log("[system] _sdk_load_session: got session from DB")
                if session["meta_json"]:
                    meta = json.loads(session["meta_json"])
                    if session_cwd := meta.get("cwd", None):
                        cwd = session_cwd
                    if agent_data := meta.get("agent_data"):
                        self._agent_data = agent_data
            else:
                self.log("[system] _sdk_load_session: no session found in DB")
        else:
            self.log("[system] _sdk_load_session: no session_pk")

        self.log(
            f"[system] Calling load_session with cwd={cwd}, session_id={self.session_id}"
        )
        try:
            response = await self._sdk_connection.load_session(
                cwd=cwd,
                session_id=self.session_id,
                mcp_servers=[],
            )
        except Exception as e:
            self.log(f"[system] load_session failed with exception: {e}")
            import traceback

            self.log(f"[system] load_session traceback: {traceback.format_exc()}")
            self.post_message(
                AgentFail(
                    "Session load failed",
                    f"Failed to load session: {e}",
                )
            )
            return
        self.log(f"[system] load_session returned: {response is not None}")
        if response is None:
            return

        if (modes := response.modes) is not None:
            current_mode = modes.current_mode_id
            available_modes = modes.available_modes
            modes_update = {
                mode.id: messages.Mode(mode.id, mode.name, mode.description)
                for mode in available_modes
            }
            self.post_message(messages.SetModes(current_mode, modes_update))

        if (models := response.models) is not None:
            self._model_state = models
            self.post_message(
                messages.SetModelState(models.current_model_id, models.available_models)
            )

        if response.config_options is not None:
            self.config_options = response.config_options
            self.post_message(messages.ConfigOptionsUpdate(self.config_options))

    async def _sdk_prompt(self, prompt: list[Any]) -> str | None:
        """Send the prompt to the agent using SDK."""
        if self.session_id is None or self._sdk_connection is None:
            return None

        prompt_content_count = len(prompt)
        self.log(f"[agent] prompt: content_blocks={prompt_content_count}")

        try:
            result = await self._sdk_connection.prompt(prompt, self.session_id)
        except Exception as e:
            self.post_message(
                AgentFail(
                    "Failed to send prompt",
                    str(e),
                )
            )
            return None

        # Extract usage and stop reason
        usage = getattr(result, "usage", None)
        if usage:
            total = getattr(usage, "total_tokens", None)
            input_t = getattr(usage, "input_tokens", 0)
            output_t = getattr(usage, "output_tokens", 0)
            self.log(
                f"[agent] prompt result: total_tokens={total}, input={input_t}, output={output_t}"
            )

        stop_reason = getattr(result, "stop_reason", None)
        self.log(f"[agent] prompt result: stop_reason={stop_reason}")
        return stop_reason

    async def set_config_option(self, config_id: str, value: str) -> None:
        """Set a configuration option."""
        if not self.session_id or not self._sdk_connection:
            return

        self.log(
            f"[agent] set_config_option: config_id={config_id}, value_length={len(value)}"
        )

        try:
            await self._sdk_connection.set_config_option(
                config_id, self.session_id, value
            )
        except Exception as e:
            print(f"Error setting config: {e}")

    @property
    def model_state(self) -> acp_schema.SessionModelState | None:
        """Get the current model state."""
        return self._model_state

    async def set_model(self, model_id: str) -> None:
        """Set the session model."""
        if not self.session_id or not self._sdk_connection:
            return

        self.log(f"[agent] set_model: model_id={model_id}")

        try:
            await self._sdk_connection.set_session_model(model_id, self.session_id)
        except Exception as e:
            self.log(f"[system] error switching model: {e}")
