# GEMINI.md - acp-client

## Mandatory Operational Protocols
**CRITICAL:** All development must strictly adhere to the guidelines defined in [AGENTS.md](./AGENTS.md).

### Conversational Coding Workflow
Before implementation, you MUST:
1.  **Research & Analysis**: Investigate codebase and dependencies.
2.  **Proposed Strategy**: Provide a concise summary:
    *   **Why**: Technical rationale.
    *   **How**: Files to be modified and new logic.
    *   **Impact**: Side effects or architectural considerations.
3.  **Review & Confirmation**: **Wait for user approval** before writing any code.

### Development Standards
- **Commits**: Use Conventional Commits (e.g., `feat(scope): desc`).
- **Safety**: No hardcoded secrets or absolute paths. Read `pyproject.toml` before changes.
- **Verification**: Always run `just fix`, `just typecheck`, and `just test-fast` before completion.

## Project Overview
...

`acp-client` is an interactive CLI client for [Agent Client Protocol (ACP)](https://agentclientprotocol.com/get-started/introduction) agents. It provides a terminal interface for interacting with various AI agents, built with modern Python tools and best practices.

### Main Technologies
- **Language:** Python 3.14+
- **Dependency Management:** [uv](https://docs.astral.sh/uv/)
- **Task Runner:** [just](https://github.com/casey/just)
- **CLI Framework:** [click](https://click.palletsprojects.com/)
- **Interactive UI:** [Textual](https://textual.textualize.io/)
- **Rich Output:** [rich](https://rich.readthedocs.io/)

### Architecture
- `src/acp_client/cli.py`: Entry point for the CLI application, handles command-line arguments and subcommands (`run`, `acp`, `settings`, `replay`, `about`).
- `src/acp_client/app.py`: Core application logic coordinating the UI event loop (`Textual`) and agent interactions.
- `src/acp_client/acp/`: Core implementation of the Agent Client Protocol.
- `src/acp_client/data/agents/`: Configuration files (TOML) for pre-defined agents.

---

## Building and Running

### Prerequisites
- Python 3.14+
- `uv` (Fast Python package manager)
- `just` (Command runner)

### Setup
```bash
# Initialize development environment (syncs deps and installs pre-commit hooks)
just init
```

### Key Commands
- **Run the client:** `uv run acp_client` (or `acp_client [PATH]`)
- **Quality Checks:** `just check` (runs formatting, linting, type checks, and security scans)
- **Auto-fix:** `just fix` (automatically fixes formatting and linting issues)
- **Tests:** `just test` (runs pytest)
- **Documentation:** `just docs-serve` (builds and serves documentation)

---

## Development Conventions

### Coding Style
- **Formatting & Linting:** Uses `ruff`. Code should adhere to the configuration in `pyproject.toml` (88 char line length, specific lint rules).
- **Type Checking:** Uses `mypy` with strict settings (mandatory type hints, no implicit optional, etc.).
- **Security:** Uses `bandit` for security scanning.

### Testing Practices
- Tests are located in the `tests/` directory.
- `pytest` is used as the test runner.
- Coverage reports can be generated using `just test-cov`.

### Workflow
1. Use `uv sync` via `just init` or `just install-dev` to manage dependencies.
2. Run `just check` before committing to ensure all standards are met.
3. Use `just fix` to automatically resolve formatting and linting errors.
4. Add tests for all new features and bug fixes.
