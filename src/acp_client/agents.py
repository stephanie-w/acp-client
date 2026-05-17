import asyncio
from importlib.resources import files
from typing import Any

from pydantic import ValidationError

from acp_client.agent_schema import Agent


class AgentReadError(Exception):
    """Problem reading the agents."""


async def read_agents() -> dict[str, Agent]:
    """Read agent information from data/agents

    Raises:
        AgentReadError: If the files could not be read.

    Returns:
        A mapping of identity on to Agent dict.
    """
    import tomllib

    def read_agents_sync() -> list[Agent]:
        """Read agent information.

        Stored in data/agents

        Returns:
            List of agent dicts.
        """
        agents: list[Agent] = []
        try:
            for file in files("acp_client.data").joinpath("agents").iterdir():
                if not file.name.endswith(".toml"):
                    continue

                raw_data = tomllib.load(file.open("rb"))
                try:
                    agent = Agent.model_validate(raw_data)
                    if agent.active:
                        agents.append(agent)
                except ValidationError as ve:
                    print(f"Error in {file.name}: {ve}")
                    continue

        except Exception as error:
            raise AgentReadError(f"Failed to read agents; {error}") from error

        return agents

    agents = await asyncio.to_thread(read_agents_sync)
    agent_map = {agent.identity: agent for agent in agents}

    return agent_map
