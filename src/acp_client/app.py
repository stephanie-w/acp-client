import asyncio
from collections.abc import Callable
from functools import cached_property
from importlib.resources import files
import json
import os
from pathlib import Path
from time import monotonic
from typing import Any, ClassVar, TYPE_CHECKING

from rich import terminal_theme
from textual import events, on, work
from textual.app import App
from textual.binding import Binding, BindingType
from textual.content import Content
from textual.notifications import Notify
from textual.reactive import reactive, var
from textual.screen import Screen
from textual.signal import Signal
from textual.timer import Timer

import acp_client
from acp_client import messages, paths
from acp_client.acp import messages as acp_messages
from acp_client.agent_schema import Agent as AgentData
from acp_client.session_tracker import SessionDetails, SessionTracker
from acp_client.settings import Schema, Settings
from acp_client.settings_schema import SCHEMA


def _get_sessions_screen() -> Screen:
    from acp_client.screens.sessions import SessionsScreen

    return SessionsScreen()


if TYPE_CHECKING:
    from acp_client.screens.main import MainScreen

DRACULA_TERMINAL_THEME = terminal_theme.TerminalTheme(
    background=(40, 42, 54),  # #282A36
    foreground=(248, 248, 242),  # #F8F8F2
    normal=[
        (33, 34, 44),  # black - #21222C
        (255, 85, 85),  # red - #FF5555
        (80, 250, 123),  # green - #50FA7B
        (241, 250, 140),  # yellow - #F1FA8C
        (189, 147, 249),  # blue - #BD93F9
        (255, 121, 198),  # magenta - #FF79C6
        (139, 233, 253),  # cyan - #8BE9FD
        (248, 248, 242),  # white - #F8F8F2
    ],
    bright=[
        (98, 114, 164),  # bright black - #6272A4
        (255, 110, 110),  # bright red - #FF6E6E
        (105, 255, 148),  # bright green - #69FF94
        (255, 255, 165),  # bright yellow - #FFFFA5
        (214, 172, 255),  # bright blue - #D6ACFF
        (255, 146, 223),  # bright magenta - #FF92DF
        (164, 255, 255),  # bright cyan - #A4FFFF
        (255, 255, 255),  # bright white - #FFFFFF
    ],
)

QUOTES = [
    "I'll be back.",
    "Hasta la vista, baby.",
    "Come with me if you want to live.",
]


class ACPClientApp(App, inherit_bindings=False):
    CSS_PATH = "app.tcss"

    SCREENS = {
        "sessions": _get_sessions_screen,
        "settings": lambda: __import__(
            "acp_client.screens.settings", fromlist=["SettingsScreen"]
        ).SettingsScreen(),
    }
    BINDING_GROUP_TITLE = "System"
    BINDINGS: ClassVar[list[BindingType]] = [
        Binding(
            "ctrl+q",
            "quit",
            "Quit",
            tooltip="Quit the app and return to the command prompt.",
            show=False,
            priority=True,
        ),
        Binding("ctrl+c", "help_quit", show=False, system=True),
        Binding("ctrl+s", "sessions", "Sessions"),
        Binding("f1", "toggle_help_panel", "Help", priority=True),
        Binding(
            "f2",
            "settings",
            "Settings",
            tooltip="Settings screen",
        ),
    ]
    ALLOW_IN_MAXIMIZED_VIEW = ""

    _settings: var[dict[str, Any]] = var({})
    column: reactive[bool] = reactive(False)
    column_width: reactive[int] = reactive(100)
    scrollbar: reactive[str] = reactive("normal")
    last_ctrl_c_time = reactive(0.0)
    update_required: reactive[bool] = reactive(False)
    terminal_title: var[str] = var("ACP Client")
    terminal_title_icon: var[str] = var("🐸")
    terminal_title_flash = var(0)
    terminal_title_blink = var(False)
    project_dir = var(Path(""))
    show_sessions = var(False, toggle_class="-show-sessions-bar")

    HORIZONTAL_BREAKPOINTS = [(0, "-narrow"), (100, "-wide")]

    PAUSE_GC_ON_SCROLL = True

    def __init__(
        self,
        agent_data: AgentData | None = None,
        project_dir: str | None = None,
        mode: str | None = None,
        initial_prompt: str | None = None,
        initial_model: str | None = None,
        yolo: bool = False,
    ) -> None:
        """ACP Client app.

        Args:
            agent_data: Agent data to run.
            project_dir: Project directory.
            mode: Initial mode.
            initial_prompt: Initial prompt to send to the agent on startup.
            initial_model: Model to use for the agent.
            yolo: If True, auto-approve all permission requests.
        """
        self.agent_data = agent_data
        self._initial_mode = mode
        self._initial_prompt = initial_prompt
        self._initial_model = initial_model
        self._yolo = yolo
        self._supports_pyperclip: bool | None = None
        self._terminal_title_flash_timer: Timer | None = None

        self._session_update_signal: Signal[tuple[str, SessionDetails | None]] = Signal(
            self, "session_update"
        )
        self._session_tracker = SessionTracker(self._session_update_signal)
        self.temporary_background_screen: Screen | None = None
        super().__init__()
        self.project_dir = Path(project_dir or "./").expanduser().resolve()
        self.start_time = monotonic()
        """Time app was started."""

    @property
    def config_path(self) -> Path:
        return paths.get_config()

    @property
    def settings_path(self) -> Path:
        return paths.get_config() / "acpc.json"

    @property
    def _background_screens(self) -> list[Screen]:
        background_screens = super()._background_screens
        if self.temporary_background_screen:
            background_screens.append(self.temporary_background_screen)
        return background_screens

    # async def get_db(self) -> DB:
    #     """Get an instance of the database."""
    #     db = DB()
    #     return db

    @cached_property
    def settings_schema(self) -> Schema:
        return Schema(SCHEMA)

    # @cached_property
    # def version(self) -> str:
    #     """Version of the app."""
    #     from acp_client import get_version
    #
    #     return get_version()

    @cached_property
    def settings(self) -> Settings:
        """App settings"""
        return Settings(self.settings_schema, self._settings)

    # @cached_property
    # def anon_id(self) -> str:
    #     """An anonymous ID for usage collection."""
    #     if not (anon_id := self.settings.get("anon_id", str, expand=False)):
    #         # Create a random UUID on demand
    #         import uuid
    #
    #         anon_id = str(uuid.uuid4())
    #         self.settings.set("anon_id", anon_id)
    #         self._save_settings()
    #         self.call_later(self.capture_event, "acpc-install")
    #     return anon_id

    @property
    def session_update_signal(self) -> Signal[tuple[str, SessionDetails | None]]:
        return self._session_update_signal

    @property
    def session_tracker(self) -> SessionTracker:
        return self._session_tracker

    def copy_to_clipboard(self, text: str) -> None:
        """Override copy to clipboard to use pyperclip first, then OSC 52.

        Args:
            text: Text to copy.
        """
        if self._supports_pyperclip is None:
            try:
                import pyperclip
            except ImportError:
                self._supports_pyperclip = False
            else:
                self._supports_pyperclip = True

        if self._supports_pyperclip:
            import pyperclip

            try:
                pyperclip.copy(text)
            except Exception:
                pass
        super().copy_to_clipboard(text)

    def update_terminal_title(self) -> None:
        """Update the terminal title."""
        screen_title = self.screen.title

        title = (
            f"{self.terminal_title} — {screen_title}"
            if screen_title
            else self.terminal_title
        )
        icon = self.terminal_title_icon
        blink = self.terminal_title_blink

        if self.terminal_title_flash:
            if blink:
                terminal_title = f"{icon} {title}"
            else:
                terminal_title = f"👉 {title}" if title else icon
        else:
            terminal_title = f"{icon} {title}"

        if driver := self._driver:
            driver.write(f"\033]0;{terminal_title}\007")

    def watch_terminal_title_blink(self) -> None:
        self.update_terminal_title()

    def watch_terminal_title_flash(self, terminal_title_flash: int) -> None:

        if not self.settings.get("notifications.blink_title", bool):
            # Ignore if blink title is disabled
            return

        def toggle_blink() -> None:
            self.terminal_title_blink = not self.terminal_title_blink

        if terminal_title_flash:
            if self._terminal_title_flash_timer is None:
                self._terminal_title_flash_timer = self.set_interval(0.5, toggle_blink)
        else:
            if self._terminal_title_flash_timer is not None:
                self._terminal_title_flash_timer.stop()
                self.terminal_title_blink = False
                self._terminal_title_flash_timer = None
        self.update_terminal_title()

    def watch_terminal_title(self, title: str) -> None:
        self.update_terminal_title()

    def terminal_alert(self, flash: bool = True) -> None:
        if flash:
            self.terminal_title_flash += 1
        else:
            self.terminal_title_flash -= 1

    @cached_property
    def term_program(self) -> str:
        """An identifier for the terminal software."""
        if term_program := os.environ.get("TERM_PROGRAM"):
            return term_program

        # Windows Terminal
        if "WT_SESSION" in os.environ:
            return "Windows Terminal"

        # Kitty
        if "KITTY_WINDOW_ID" in os.environ:
            return "Kitty"

        # Alacritty
        if "ALACRITTY_SOCKET" in os.environ or "ALACRITTY_LOG" in os.environ:
            return "Alacritty"

        # VTE-based terminals (GNOME Terminal, Tilix, etc.)
        if "VTE_VERSION" in os.environ:
            return "VTE-based (GNOME Terminal/Tilix/etc.)"

        # Konsole
        if "KONSOLE_VERSION" in os.environ:
            return "Konsole"

        return "Unknown"

    async def capture_event(self, event_name: str, **properties: Any) -> None:
        """Capture an event.

        Args:
            event_name: Name of the event.
            **properties: Additional data associated with the event.
        """
        return

    @work(thread=True, exit_on_error=False)
    def system_notify(
        self, message: str, *, title: str = "", sound: str | None = None
    ) -> None:
        """Use OS level notifications.

        Args:
            message: Message to display.
            title: Title of the notificaiton.
            sound: filename (minus .wav) of a sound effect in the sounds/ directory.
        """
        system_notifications = self.settings.get("notifications.system", str)
        if not (
            system_notifications == "always"
            or (system_notifications == "blur" and not self.app_focus)
        ):
            return

        from notifypy import Notify

        notification = Notify()
        notification.message = message
        notification.title = title
        notification.application_name = "ACP Client"
        if sound and self.settings.get("notifications.enable_sounds", bool):
            sound_path = str(files("acp_client.data").joinpath(f"sounds/{sound}.wav"))
            notification.audio = sound_path

        # notification.icon =

        notification.send()

    def on_notify(self, event: Notify) -> None:
        """Handle Textual Notify messages by forwarding them as OS notifications.

        Textual displays notifications via its built-in system, but when
        ``notifications.system`` is enabled, this handler bridges them to OS-level
        notifications via ``notifypy``. This ensures notifications are visible
        even when the app is not in focus."""
        system_notifications = self.settings.get("notifications.system", str)
        if system_notifications == "always" or (
            system_notifications == "blur" and not self.app_focus
        ):
            hide_low_severity = self.settings.get(
                "notifications.hide_low_severity", bool
            )
            if event.notification.markup:
                # Strip content markup
                message = Content.from_markup(event.notification.message).plain
            else:
                message = event.notification.message
            if not (hide_low_severity and event.notification.severity == "information"):
                self.system_notify(message, title=event.notification.title)
        self._notifications.add(event.notification)
        self._refresh_notifications()

    @on(acp_messages.UsageWarning)
    def on_usage_warning(self, event: acp_messages.UsageWarning) -> None:
        self.notify(
            f"Token usage is at {event.percentage:.0f}%",
            title="Usage Warning",
            severity="warning",
        )

    async def save_settings(self, force: bool = False) -> None:
        """Save settings to disk.

        Args:
            force: Force saving, even when no change detected.
        """
        await asyncio.to_thread(self._save_settings, force=force)

    def _save_settings(self, force: bool = False) -> None:
        """Save the settings if they have changed."""
        if force or self.settings.changed:
            path = self.settings_path
            try:
                import tempfile

                dir_path = path.parent
                dir_path.mkdir(parents=True, exist_ok=True)
                fd, tmp_path = tempfile.mkstemp(dir=str(dir_path), suffix=".tmp")
                try:
                    os.write(fd, self.settings.json.encode("utf-8"))
                    os.close(fd)
                    os.replace(tmp_path, path)
                except Exception:
                    os.close(fd)
                    if Path(tmp_path).exists():
                        Path(tmp_path).unlink()
                    raise
            except Exception as error:
                self.notify(str(error), title="Settings", severity="error")
            else:
                self.settings.up_to_date()

    #
    # def setting_updated(self, key: str, value: object) -> None:
    #     if key == "ui.column":
    #         if isinstance(value, bool):
    #             self.column = value
    #     elif key == "ui.column-width":
    #         if isinstance(value, int):
    #             self.column_width = value
    #     elif key == "ui.theme":
    #         if isinstance(value, str):
    #             self.theme = value
    #     elif key == "ui.scrollbar":
    #         if isinstance(value, str):
    #             self.scrollbar = value
    #     elif key == "ui.compact-input":
    #         self.set_class(bool(value), "-compact-input")
    #     elif key == "ui.footer":
    #         self.set_class(not bool(value), "-hide-footer")
    #     elif key == "ui.status-line":
    #         self.set_class(not bool(value), "-hide-status-line")
    #     elif key == "ui.agent-title":
    #         self.set_class(not bool(value), "-hide-agent-title")
    #     elif key == "ui.info-bar":
    #         self.set_class(not bool(value), "-hide-info-bar")
    #     elif key == "agent.thoughts":
    #         self.set_class(not bool(value), "-hide-thoughts")
    #     elif key == "sidebar.hide":
    #         self.set_class(bool(value), "-hide-sidebar")
    #     elif key == "ui.sessions-bar":
    #         self.update_show_sessions()
    #
    #     self.settings_changed_signal.publish((key, value))

    async def on_load(self) -> None:
        settings_path = self.settings_path
        if settings_path.exists():
            settings = json.loads(settings_path.read_text("utf-8"))
        else:
            settings = {}
            settings_path.write_text(
                json.dumps(settings, indent=4, separators=(", ", ": ")), "utf-8"
            )
            self.notify(f"Wrote default settings to {settings_path}", title="Settings")
        if self._yolo:
            settings.setdefault("agent", {})["auto_approve"] = "all"
        self.ansi_theme_dark = DRACULA_TERMINAL_THEME
        self._settings = settings
        self.settings.set_all()

    async def new_session_screen(
        self,
        get_screen: Callable[[], Screen],
    ) -> SessionDetails:
        session_details = self._session_tracker.new_session()
        self.update_show_sessions()
        self.session_update_signal.publish((session_details.mode_name, session_details))

        def make_screen() -> Screen:
            screen = get_screen()
            screen.id = session_details.mode_name
            return screen

        self.add_mode(session_details.mode_name, make_screen)
        await self.switch_mode(session_details.mode_name)
        return session_details

    async def on_mount(self) -> None:
        if mode := self._initial_mode:
            self.switch_mode(mode)
        else:
            await self.new_session_screen(self.get_main_screen)
        self.update_terminal_title()
        # self.set_timer(1, self.run_version_check)
        self.set_process_title()
        # self.update_show_sessions()

    @work(thread=True, exit_on_error=False)
    def set_process_title(self) -> None:
        try:
            import setproctitle

            setproctitle.setproctitle("acpc")
        except Exception:
            pass

    def run_on_exit(self) -> None:
        return

    @on(events.TextSelected)
    async def on_text_selected(self) -> None:
        if self.settings.get("ui.auto_copy", bool):
            if (selection := self.screen.get_selected_text()) is not None:
                self.copy_to_clipboard(selection)
                self.notify(
                    "Copied selection to clipboard (see settings)",
                    title="Automatic copy",
                )

    def get_main_screen(self) -> MainScreen:
        """Make the default screen.

        Returns:
            Instance of `MainScreen`
        """
        from acp_client.screens.main import MainScreen

        project_path = Path(self.project_dir or "./").resolve().absolute()
        return MainScreen(
            project_path,
            self.agent_data,
            initial_prompt=self._initial_prompt,
            initial_model=self._initial_model,
        ).data_bind(
            column=ACPClientApp.column,
            column_width=ACPClientApp.column_width,
            scrollbar=ACPClientApp.scrollbar,
        )

    async def action_settings(self) -> None:
        self._open_settings_worker()

    @work
    async def _open_settings_worker(self) -> None:
        await self.push_screen_wait("settings")

    async def action_quit(self) -> None:
        """An [action](/guide/actions) to quit the app as soon as possible."""
        self.screen.set_focus(None)
        self.exit()

    def action_help_quit(self) -> None:
        if (time := monotonic()) - self.last_ctrl_c_time <= 5.0:
            self.exit()
        self.last_ctrl_c_time = time
        self.notify(
            "Press [b]ctrl+c[/b] again to quit the app", title="Do you want to quit?"
        )

    def action_toggle_help_panel(self) -> None:
        if self.screen.query("HelpPanel"):
            self.action_hide_help_panel()
        else:
            self.action_show_help_panel()

    def update_show_sessions(self) -> None:
        match self.settings.get("ui.sessions-bar", str):
            case "always":
                self.show_sessions = True
            case "never":
                self.show_sessions = False
            case "multiple":
                # self.show_sessions = self.session_tracker.session_count > 1
                self.show_sessions = False

    # @on(messages.SessionNavigate)
    # def on_session_navigate(self, event: messages.SessionNavigate) -> None:
    #     new_mode = self._session_tracker.session_cursor_move(
    #         event.mode_name, event.direction
    #     )
    #     if new_mode is not None:
    #         self.switch_mode(new_mode)

    @on(messages.SessionSwitch)
    def on_session_switch(self, event: messages.SessionSwitch) -> None:
        self.switch_mode(event.mode_name)

    @on(messages.SessionNew)
    def on_session_new(self, event: messages.SessionNew) -> None:
        self.launch_agent(
            event.agent, project_path=Path(event.path), initial_prompt=event.prompt
        )

    @work
    async def on_resume_session(self, _event: messages.ResumeSession) -> None:
        from acp_client.db import Session
        from acp_client.screens.session_resume_modal import SessionResumeModal

        modal = SessionResumeModal()
        session = await self.push_screen_wait(modal)
        if session is None:
            return
        identity = session["agent_identity"]
        agent_session_id = session["agent_session_id"]
        session_pk = session["id"]
        cwd = self.project_dir or os.getcwd()
        if meta_json := session["meta_json"]:
            try:
                import json

                cwd = json.loads(meta_json).get("cwd", cwd)
            except Exception:
                pass
        self.launch_agent(
            identity,
            agent_session_id=agent_session_id,
            session_pk=session_pk,
            project_path=Path(cwd),
        )

    @on(messages.SessionClose)
    def on_session_close(self, event: messages.SessionClose) -> None:
        mode_name = event.name
        self._session_tracker.close_session(mode_name)
        self.remove_mode(mode_name)
        if self._session_tracker.session_count > 0:
            next_mode = self._session_tracker.ordered_sessions[-1].mode_name
            self.switch_mode(next_mode)
        self.update_show_sessions()

    @work
    async def action_sessions(self) -> None:
        if (session_screen_name := await self.push_screen_wait("sessions")) is not None:
            try:
                self.app.switch_mode(session_screen_name)
            except KeyError:
                pass

    @work
    async def launch_agent(
        self,
        agent_identity: str,
        *,
        agent_session_id: str | None = None,
        session_pk: int | None = None,
        project_path: Path | None = None,
        initial_prompt: str | None = None,
    ) -> None:
        from acp_client.agent_schema import Agent
        from acp_client.agents import read_agents
        from acp_client.screens.main import MainScreen

        agent: Agent | None = None
        # if session_pk is not None:
        #     db = DB()
        #     session = await db.session_get(session_pk)
        #     if session is not None:
        #         meta = json.loads(session["meta_json"])
        #         if agent_data := meta.get("agent_data"):
        #             agent = agent_data

        if agent is None:
            agents = await read_agents()
            try:
                agent = agents[agent_identity]
            except KeyError:
                self.notify("Agent not found", title="Launch agent", severity="error")
                return
        if project_path is None:
            project_path = Path(self.project_dir or os.getcwd())

        def get_screen() -> MainScreen:
            screen = MainScreen(
                project_path,
                agent,
                agent_session_id,
                session_pk=session_pk,
                initial_prompt=initial_prompt,
            ).data_bind(
                column=ACPClientApp.column,
                column_width=ACPClientApp.column_width,
            )

            return screen

        await self.new_session_screen(get_screen)
