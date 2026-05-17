import sys

import click

from acp_client.agent_schema import Agent
from acp_client.app import ACPClientApp


def set_process_title(title: str) -> None:
    """Set the process title.

    Args:
        title: Desired title.
    """
    try:
        import setproctitle

        setproctitle.setproctitle(title)
    except Exception:
        pass


def check_directory(path: str) -> None:
    """Check a path is directory, or exit the app.

    Args:
        path: Path to check.
    """
    from pathlib import Path

    if not Path(path).resolve().is_dir():
        print(f"Not a directory: {path}")
        sys.exit(-1)


async def get_agent_data(launch_agent: str) -> Agent | None:
    launch_agent = launch_agent.lower()

    from acp_client.agents import AgentReadError, read_agents

    try:
        agents = await read_agents()
    except AgentReadError:
        agents = {}

    for agent_data in agents.values():
        if (
            agent_data.short_name.lower() == launch_agent
            or agent_data.identity.lower() == launch_agent
        ):
            launch_agent = agent_data.identity
            break

    return agents.get(launch_agent)


class DefaultCommandGroup(click.Group):
    def parse_args(self, ctx: click.Context, args: list[str]) -> list[str]:
        if "--help" in args or "-h" in args:
            return super().parse_args(ctx, args)
        if "--version" in args or "-v" in args:
            return super().parse_args(ctx, args)
        # Check if first arg is a known subcommand
        if not args or args[0] not in self.commands:
            # If not a subcommand, prepend the default command name
            args.insert(0, "run")
        return super().parse_args(ctx, args)

    def format_usage(self, ctx: click.Context, formatter: click.HelpFormatter) -> None:
        formatter.write_usage(ctx.command_path, "[OPTIONS] PATH OR COMMAND [ARGS]...")


@click.group(cls=DefaultCommandGroup, invoke_without_command=True)
@click.option("-v", "--version", is_flag=True, help="Show version and exit.")
@click.pass_context
def main(ctx: click.Context, version: bool) -> None:
    """🐸 acp_client — AI for your terminal."""
    if version:
        from acp_client import get_version

        click.echo(get_version())
        ctx.exit()
    # If no command and no version flag, let the default command handling proceed
    if ctx.invoked_subcommand is None and not version:
        pass


# @click.group(invoke_without_command=True)
# @click.pass_context
@main.command("run")
@click.argument("project_dir", metavar="PATH", required=False, default=".")
@click.option("-a", "--agent", metavar="AGENT", default="")
@click.option(
    "-p",
    "--prompt",
    metavar="PROMPT",
    default="",
    help="Initial prompt to send to the agent",
)
@click.option(
    "-m",
    "--model",
    metavar="MODEL",
    default="",
    help="Model to use for the agent",
)
@click.option(
    "-y",
    "--yolo",
    is_flag=True,
    default=False,
    help="Auto-approve all permission requests (equivalent to auto_approve=all setting)",
)
def run(
    project_dir: str = ".",
    agent: str = "",
    prompt: str = "",
    model: str = "",
    yolo: bool = False,
) -> None:
    """Run an installed agent (same as `acp_client PATH`)."""

    check_directory(project_dir)

    if agent:
        import asyncio

        agent_data = asyncio.run(get_agent_data(agent))
    else:
        agent_data = None

    app = ACPClientApp(
        agent_data=agent_data,
        project_dir=project_dir,
        initial_prompt=prompt if prompt else None,
        initial_model=model if model else None,
        yolo=yolo,
    )
    app.run()


@main.command("acp")
@click.argument("command", metavar="COMMAND")
@click.argument("project_dir", metavar="PATH", default=None)
@click.option(
    "-t",
    "--title",
    metavar="TITLE",
    help="Optional title to display in the status bar",
    default=None,
)
@click.option("-d", "--project-dir", metavar="PATH", default=None)
def acp(
    command: str,
    title: str | None,
    project_dir: str | None,
    serve: bool = False,
) -> None:
    """Run an ACP agent from a command."""

    from rich import print

    from acp_client.agent_schema import Agent as AgentData

    command_name = command.split(" ", 1)[0].lower()
    identity = f"{command_name}.custom.stephanie.ai"

    agent_data = Agent.model_validate(
        {
            "identity": identity,
            "name": title or command.partition(" ")[0],
            "short_name": "agent",
            "url": "https://example.com",
            "protocol": "acp",
            "type": "coding",
            "author_name": "Stephanie",
            "author_url": "https://example.com",
            "publisher_name": "Stephanie",
            "publisher_url": "https://example.com",
            "description": "Agent launched from CLI",
            "tags": [],
            "help": "",
            "run_command": {"*": command},
            "actions": {},
        }
    )
    app = ACPClientApp(agent_data=agent_data, project_dir=project_dir)
    app.run()

    print("")
    print("[bold magenta]Thanks for trying out acp_client!")


@main.command("settings")
def settings() -> None:
    """Settings information."""
    from acp_client import paths

    print(f"{paths.get_config() / 'acp-client.json'}")


@main.command("replay")
@click.argument("path", metavar="FILE")
def replay(path: str) -> None:
    """Replay interaction from a log file.

    This is a debugging aid. You probably won't need it unless you are building an agent.

    Run it in place of a command line to run an ACP agent:

    acp_client acp "acp_client replay acp_client.log"

    This will replay the agents output, and acp_client will update the conversation as it would a real agent.
    """
    import time

    stdout = sys.stdout.buffer
    with open(path, "rb") as replay_file:
        for line in replay_file.readlines():
            sender, _, json_line = line.partition(b" ")
            if sender == b"[agent]":
                stdout.write(json_line.strip() + b"\n")
            time.sleep(0.01)
            stdout.write(line)
            stdout.flush()


@main.command("about")
def about() -> None:
    """Show about information."""

    from acp_client import about

    app = ACPClientApp()

    print(about.render(app))


if __name__ == "__main__":
    main()
