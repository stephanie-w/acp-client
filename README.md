# ACP Client

A terminal-based interactive client for the [Agent Client Protocol (ACP)](https://agentclientprotocol.com/get-started/introduction).

ACP Client allows you to interact with AI agents that implement the ACP protocol directly from your terminal, providing a rich, interactive UI for conversation, planning, and tool execution.

## Message Flow Architecture

Understanding how a message travels from an AI agent to your terminal screen:

```text
┌──────────────┐   ACP Protocol     ┌────────────────────┐
│  ACP Agent   │  ────────────────▶  │  acp/sdk_agent.py │
│ (Subprocess) │   (official SDK)    │ (Message Producer)│
└──────────────┘                     └─────────┬──────────┘
                                               │
                                     asyncio.Queue (Internal Message)
                                               │
                                               ▼
┌──────────────┐                     ┌────────────────────┐
│  Terminal    │                     │  app.py            │
│  Console     │  ◀────────────────  │ (Message Consumer) │
└──────────────┘   (ANSI Stream)     └─────────┬──────────┘
       ▲                                       │
       │                                       ▼
┌──────┴───────┐                     ┌────────────────────┐
│  ui/widgets  │  ◀────────────────  │  ui/renderers.py   │
│  (History)   │    (ANSI Text)      │  (Rich Rendering)  │
└──────────────┘                     └────────────────────┘
```

1.  **Transport**: The Agent communicates via the official ACP SDK (`agent-client-protocol`), handling protocol negotiation and message serialization.
2.  **Ingestion**: `acp/sdk_agent.py` converts SDK models to internal protocol models and wraps them in internal `AgentMessage` objects.
3.  **Queueing**: Messages are pushed into an `asyncio.Queue` to decouple protocol logic from UI rendering.
4.  **Observation**: `app.py` runs a listener task that pulls messages from the queue as they arrive.
4. **Rendering**: <TODO>
5. **Display**: <TODO>

## Project Structure

The project is organized into several modules within the `acp_client` package:

### Core Modules

- `acp_client/cli.py`: The entry point for the CLI application. Handles command-line arguments and subcommands like `run`, `acp`, `settings`, `replay`, and `about`.
- `acp_client/app.py`: The core application coordinator. It manages the `Textual` TUI framework, coordinates interactions between the user and the agent, and handles application state.
- `acp_client/agents.py`: Responsible for discovering and loading agent configurations (TOML files) from the `data/agents` directory.
- `acp_client/agent_schema.py`: Pydantic models that define the structure of agent configuration files.
- `acp_client/db.py`: Provides persistent storage for sessions and interaction history using SQLite (`aiosqlite`).
- `acp_client/paths.py`: Utility functions for managing configuration, state, and cache directory paths.
- `acp_client/constants.py`: Global constants and configuration values.

### `acp_client/acp/` (Protocol Implementation)

This subpackage contains the implementation of the Agent Client Protocol:

- `acp/protocol.py`: Defines the Pydantic models for ACP-specific messages, capabilities, and data structures (used for internal representation).
- `acp/sdk_agent.py`: High-level abstraction for an ACP agent using the official `agent-client-protocol` SDK. Manages agent lifecycle, process execution, and SDK communication.
- `acp/messages.py`: Defines internal message types used for communication between the agent handler and the UI.

### `acp_client/widgets/` (User Interface)

This subpackage handles the interactive terminal UI:

<TODO>

### `acp_client/prompt/` (Prompt Processing)

This subpackage manages prompt parsing and resource loading:

- `prompt/extract.py`: Utilities for extracting file paths and other references from user prompts.
- `prompt/resource.py`: Logic for loading and managing files and other resources referenced in prompts.

### `acp_client/data/`

- `data/agents/`: Contains default agent configuration files in TOML format. These files define how to launch and interact with specific agents.

## Getting Started

Refer to [QUICKSTART.md](./QUICKSTART.md) for detailed instructions on how to install and run ACP Client.

## Development

ACP Client is built with:
- **Python 3.14+**
- **uv** for dependency management.
- **just** for task automation.
- **Textual** for the interactive TUI framework.
- **Rich** for beautiful terminal formatting.
- **Pydantic** for data validation and protocol modeling.
- **aiosqlite** for persistent session storage.

Run `just check` to perform linting, formatting, and type checks.
Run `just test` to execute the test suite.
