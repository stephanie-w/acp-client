# Quickstart Guide

This guide will help you set up your development environment and get started with `acp-client`.

## Prerequisites

- [Python 3.14+](https://www.python.org/)
- [uv](https://docs.astral.sh/uv/) - Fast Python package manager
- [just](https://github.com/casey/just) - Task runner

## Installation & Setup

1. **Clone the repository:**
   ```bash
   git clone <repository-url>
   cd acp-client
   ```

2. **Initialize the development environment:**
   This command syncs dependencies and installs pre-commit hooks.
   ```bash
   just init
   ```

## Development Workflow

### Running the Client

You can run the `acp-client` directly using `uv`:

```bash
# Run with default settings
uv run acp_client

# Run a specific agent in a project directory
uv run acp_client run /path/to/project --agent my-agent
```

### Debugging & Logging

To enable agent logging, set the `ACP_CLIENT_LOG` environment variable:

```bash
# Log to a specific file
ACP_CLIENT_LOG=/tmp/agent.log uv run acp_client

# Or any path you prefer
ACP_CLIENT_LOG=./debug.log uv run acp_client
```

The log file captures:
- Agent actions (tool calls, session updates)
- System events (process start/stop, errors)
- Agent stderr output

### Quality Checks & Linting

Before committing code, ensure it passes all quality checks:

```bash
# Run all checks (formatting, linting, types, security)
just check

# Automatically fix formatting and linting issues
just fix
```

### Testing

Run the test suite to ensure everything is working correctly:

```bash
# Run all tests
just test

# Run tests with coverage report
just test-cov
```

## Available Commands

Run `just` to see a list of all available tasks:

- `just init`: Set up the development environment.
- `just check`: Run all quality checks.
- `just fix`: Auto-fix formatting and linting.
- `just test`: Run the test suite.
- `just clean`: Remove build artifacts and caches.
- `just build`: Build the package.

## Project Structure

- `src/acp_client/cli.py`: CLI entry point.
- `src/acp_client/app.py`: Core application logic (manage UI and Agent connection).
- `src/acp_client/acp/`: Implementation of the Agent Client Protocol.
- `.gemini/tours/`: Structured code walkthroughs.
