# acp-client TODO

## Session Management Reactivation

### Metadata
- **Status**: in_progress
- **Priority**: high
- **Created**: 2026-03-19
- **Updated**: 2026-03-19

### Goal
Reactivate session persistence using the existing `SessionTracker` (in-memory) and `DB` (SQLite) infrastructure, connecting them to the slash commands and UI.

### Context Files
`src/acp_client/session_tracker.py`, `src/acp_client/db.py`, `src/acp_client/app.py`, `src/acp_client/widgets/conversation.py`, `src/acp_client/widgets/session_tabs.py`, `src/acp_client/screens/sessions.py`

### Thought Process

#### Exploration
- `SessionTracker` (in-memory) and `DB` (SQLite) both exist and are fully functional
- `sdk_agent._sdk_new_session()` already creates a DB record on session creation
- `sdk_agent._sdk_load_session()` already loads from a DB record
- `Messages.SessionNew/Close/Switch` all exist in `messages.py`
- Slash command handlers exist but are commented out (`session-close`, `session-new` is uncommented)
- `SessionsTabs` UI exists but may not be wired to the tracker

#### Protocol Compliance
The `db.py` fields (`title`, `updatedAt`, `meta_json`) map cleanly to the protocol's `SessionInfo`. The main gap is exposing this to the UI via `session/list`.

---

#### [ ] Phase 1: Fix `new_session_screen` to use `SessionTracker`
- **Status**: in_progress
- **Files**: `src/acp_client/app.py`
- **Goal**: Uncomment `self._session_tracker.new_session()` in `new_session_screen()`, remove hardcoded UUID workaround
- **Verification**: Multiple `/acpc:session-new` calls should create unique `session-N` modes

#### [ ] Phase 2: Wire `session-close` handler + tracker
- **Status**: pending
- **Files**: `src/acp_client/widgets/conversation.py`, `src/acp_client/app.py`
- **Goal**: Uncomment `acpc:session-close` handler and `self._session_tracker.close_session()` in `on_session_close()`
- **Verification**: `/acpc:session-close` removes the session from the tracker and switches away

#### [ ] Phase 3: Re-enable `SessionsTabs` UI
- **Status**: pending
- **Files**: `src/acp_client/app.py`, `src/acp_client/screens/main.py`, `src/acp_client/widgets/session_tabs.py`
- **Goal**: Mount `SessionsTabs` in the main layout, wire it to the session tracker signal
- **Verification**: Tabs appear and update when sessions are created/closed

#### [ ] Phase 4: Re-enable session rename
- **Status**: pending
- **Files**: `src/acp_client/widgets/conversation.py`
- **Goal**: Uncomment `acpc:rename` handler (agent already calls `set_session_name()` → `db.session_update_title()`)
- **Verification**: `/acpc:rename "name"` updates the session title in the DB

#### [ ] Phase 5b: Add git branch to session metadata
- **Status**: pending
- **Files**: `src/acp_client/acp/sdk_agent.py`, `src/acp_client/widgets/conversation.py`
- **Goal**: Capture current git branch when session is created and display in session UI
- **Verification**: Sessions show git branch in their metadata/subtitle

#### [ ] Phase 5a: Wire `session/list` to `SessionsScreen`
- **Status**: pending
- **Files**: `src/acp_client/app.py`, `src/acp_client/screens/sessions.py`
- **Goal**: Implement sessions list that queries `DB.session_get_recent()`, connect to `action_sessions`
- **Verification**: Sessions screen shows persisted sessions from the DB

### Links
- DB location: `$XDG_STATE_HOME/acp-client/acp_client.db` (~/.local/state/acp-client/acp_client.db on Linux)

---

## Security Settings Implementation

### Metadata
- **Status**: in_progress
- **Priority**: high
- **Created**: 2026-03-20
- **Updated**: 2026-03-20 (Phase 6: agent.auto_approve)

### Context
Bandit scan found `shell=True` at `src/acp_client/widgets/conversation.py:1382`. Existing security framework (`danger.py`, `prompt.py`) has highlighting but no enforcement before execution.

### Current Security Settings (to implement/enforce)
- `shell.warn_dangerous` - Visual highlighting only (needs enforcement)
- `shell.allow_commands` - Whitelist for shell mode triggers (already implemented in `prompt.py`)

### New Security Settings

#### Shell Settings (extend existing `shell` section)
| Setting | Type | Default | Description |
|---------|------|---------|-------------|
| `shell.confirmation_required` | choices | `"dangerous"` | When to require confirmation: `"never"`, `"dangerous"`, `"destructive"`, `"always"` |
| `shell.allow_shell_commands` | boolean | `True` | Master switch to enable/disable `!` prefix command execution |
| `shell.restrict_cwd` | boolean | `False` | Restrict `/acpc:cd` and shell `cd` to project directory |

#### Agent Settings (extend existing `agent` section)
| Setting | Type | Default | Description |
|---------|------|---------|-------------|
| `agent.auto_approve` | choices | `"none"` | Auto-approve permission requests: `"none"`, `"safe"`, `"all"` |
| `agent.confirm_new_session` | boolean | `False` | Confirm before creating new session |

#### UI Settings (extend existing `ui` section)
| Setting | Type | Default | Description |
|---------|------|---------|-------------|
| `ui.confirm_quit` | boolean | `False` | Confirm before closing the application |

### Implementation

#### [x] Phase 1: Add new shell security settings to schema
- **Status**: completed (2026-03-20)
- **Files**: `src/acp_client/settings_schema.py`
- **Settings**:
  - `shell.confirmation_required`: choices - `"never"`, `"dangerous"`, `"destructive"`, `"always"`
  - `shell.allow_shell_commands`: boolean - default `True`
  - `shell.restrict_cwd`: boolean - default `False`
- **Verification**: ✅ Settings appear in settings UI

#### [x] Phase 2: Implement `shell.allow_shell_commands`
- **Status**: completed (2026-03-20)
- **Files**: `src/acp_client/widgets/conversation.py`
- **Goal**: When `False`, reject `!` prefix commands with a message
- **Verification**: ✅ With setting `False`, `!ls` shows warning notification

#### [x] Phase 3: Implement `shell.confirmation_required`
- **Status**: completed (2026-03-20)
- **Files**: `src/acp_client/widgets/conversation.py`, `src/acp_client/screens/confirm.py`
- **New files**: `confirm.py`, `confirm.tcss` for confirmation dialog
- **Implementation**:
  - `_needs_confirmation()` - checks danger level against setting threshold
  - `_confirm_shell_command()` - shows ConfirmScreen modal
  - `_confirm_and_execute_shell()` - worker for async confirmation flow
- **Mapping**:
  - `"never"` → never confirm
  - `"dangerous"` → confirm if `>= DANGEROUS`
  - `"destructive"` → confirm if `>= DESTRUCTIVE`
  - `"always"` → always confirm
- **Verification**: ✅ `!rm foo` shows dialog, `!ls` executes immediately

#### [ ] Phase 4: Implement `shell.restrict_cwd`
- **Status**: pending
- **Files**: `src/acp_client/widgets/conversation.py`
- **Goal**: Restrict directory changes to project directory
- **Implementation**: Check `shell.restrict_cwd` setting for `/acpc:cd` and shell `cd` commands
- **Verification**:
  - `/acpc:cd /tmp` with `restrict_cwd=True` → shows error
  - `/acpc:cd ../lib` with `restrict_cwd=True` → allowed if within project

#### [x] Phase 5: Add new agent security settings to schema
- **Status**: completed (2026-03-20)
- **Files**: `src/acp_client/settings_schema.py`
- **Settings**:
  - `agent.auto_approve`: choices - `"none"`, `"safe"`, `"all"`
  - `agent.confirm_new_session`: boolean - default `False`
- **Verification**: ✅ Settings appear in settings UI

#### [x] Phase 6: Implement `agent.auto_approve`
- **Status**: completed (2026-03-20)
- **Files**: `src/acp_client/widgets/conversation.py`
- **Goal**: Auto-approve certain permission requests
- **Implementation**: In `request_permissions()`, check setting before showing dialog
- **Verification**:
  - `"none"` → always show dialog
  - `"safe"` → auto-approve non-edit (read-only) operations
  - `"all"` → auto-approve all without asking

#### [ ] Phase 7: Implement `agent.confirm_new_session`
- **Status**: pending
- **Files**: `src/acp_client/widgets/conversation.py`
- **Goal**: Confirm before creating new session from `/acpc:session-new`
- **Implementation**: Show confirmation dialog with session details before creating
- **Verification**: Dialog appears before new session creation

#### [ ] Phase 8: Add `ui.confirm_quit` to schema
- **Status**: pending
- **Files**: `src/acp_client/settings_schema.py`, `src/acp_client/app.py`
- **Goal**: Confirm before closing the application
- **Implementation**: Check setting in `action_quit()` method
- **Verification**: Dialog appears when closing app (if setting enabled)

---

## Settings UI

### Metadata
- **Status**: completed
- **Priority**: medium
- **Created**: 2026-03-20
- **Updated**: 2026-03-20

### Files
- `src/acp_client/screens/settings.py`
- `src/acp_client/screens/settings.tcss`
- `src/acp_client/app.py` (binding)

### Implementation
- **Binding**: `f2` key opens settings screen
- **Action**: `action_settings()` → `_open_settings_worker()` (runs in worker context)
- **Screen**: Reads from `settings_schema.py` and `acp_client.settings` to generate form dynamically

### Notes
- Settings file location: `~/.config/acp-client/acpc.json` (not `settings.json`)
- Settings changes are saved automatically on blur/change events

---

## `/acpc:cd` Slash Command

### Metadata
- **Status**: pending
- **Priority**: medium
- **Created**: 2026-03-20
- **Updated**: 2026-03-20

### Goal
Add a slash command `/acpc:cd <directory>` to change the current working directory in both the UI and shell.

### Context Files
`src/acp_client/widgets/conversation.py`

### Implementation

#### [ ] Phase 1: Add SlashCommand definition
- **Status**: pending
- **Files**: `src/acp_client/widgets/conversation.py`
- **Goal**: Add `SlashCommand("/acpc:cd", "Change current working directory", "<directory path>")` in `_build_slash_commands()`
- **Verification**: `/acpc:cd` appears in slash command autocomplete

#### [ ] Phase 2: Add handler in `slash_command()` method
- **Status**: pending
- **Files**: `src/acp_client/widgets/conversation.py`
- **Goal**: Implement handler that:
  1. Validates path is provided
  2. Resolves relative to `working_directory`
  3. Validates directory exists and is a directory
  4. Updates UI (`self.working_directory`) and shell (`await self.shell.send_input(f"cd {shlex.quote(path)}")`)
  5. Flashes appropriate success/error messages
- **Implementation details**:
  - Add `import shlex` at top of file
  - Use `shlex.quote()` to safely escape path for shell
- **Verification**:
  - `/acpc:cd ../` changes directory
  - `/acpc:cd nonexistent` shows error
  - Shell's cwd matches UI's working_directory
