# Changelog

All notable changes to this project are documented here. Version numbers are provisional until the first stable release; interfaces may change between 0.x versions.

## [0.1.0] - Unreleased

### Added

- Schema 3 memory maintenance: records move to `needs_review` when tracked dependencies change or a configured verification interval expires; `verify-record` restores them only after human validation.
- Topic-key conflict checks for decisions and constraints, with client/session provenance and task owner, session, and revision checks for safer cross-session handoffs.
- Scope registry and `maintenance` reporting for review queues, topic conflicts, unknown writers, expired leases, and archivable records.
- Dashboard maintenance queue, scope/status/kind filters, record provenance, and an explicit human-confirmed review action.
- Python 3.10+ standard-library-only CLI for file-based project memory, including: `init`, `install`, `now`, `context`, `search`, `get`, `list`, `remember`, `update`, `history`, `supersede`, `forget`, `ask`, `resolve`, `verify-record`, `gc`, `export`, and `events`.
- Markdown records as the source of truth, with a rebuildable SQLite index and generated projections (`NOW.md`, `MEMORY.md`, `BOARD.md`, `HANDOFF.md`, `CURRENT.json`).
- Memory kinds for facts, decisions, constraints, lessons, handoffs, questions, and notes, with keyword ranking, scopes, expiry, pinning, and file-hash staleness checks.
- Task tracking with cooperative leases, handoff records, and a `resume` command.
- stdio MCP server exposing 15 tools (including `memory_update` and `memory_task_release`) and 3 resources. `initialize.instructions` provides workflow hints, not enforcement.
- Optional Claude Code `SessionStart` hook wiring; legacy Kimi behavior remains manual, and current `kimi-code` has no verified automatic hook.
- Client profile registry with conservative project-local MCP merging, canonical `.agents/skills/project-memory/SKILL.md`, selected-host rules/shims, manual snippets, and read-only `clients` preview/check commands. Default selection is `claude-code,generic`; OpenCode V1/V2 are mutually exclusive.
- `init` / `install` scaffolding for root launchers, selected client entries, `config.json`, and documented project wiring. No client home config, trust, or automatic-approval settings are changed.
- `install` support for adding the kit to an existing project while preserving its memory and config; it copies five tool whitelist files (`memory.py`, `clients.py`, `mcp_server.py`, `hook.py`, `tests/test_memory.py`), refuses an unmarked non-empty `.agent-memory/`, and reports conflicts as `manual`.
- Fictional demo in the ignored `.demo/` directory, using `examples/fictional.json`, safe to re-run.
- Release preflight script at `tools/check_release.py`.
- GitHub bug, feature, and client-compatibility issue forms, a pull-request checklist, and bilingual support and conduct guidance.
- GitHub Actions testing on Ubuntu and Windows with Python 3.10 and 3.13, plus weekly Dependabot updates for GitHub Actions.
- Private vulnerability reporting enabled for the repository.
- Chinese and English READMEs, plus documentation for installation, the client matrix, CLI, MCP, hooks, architecture, operations, security, limitations, and provenance.
- Separate official-source evidence and narrowly scoped native-discovery records; native discovery is not presented as a model-session tool-call test.

### Notes

- This is the initial public extraction from a private prototype. v0.1.0 source (including the client adapters) is public on GitHub `main`, with no published package or tagged release yet.
- No test counts, benchmarks, or performance percentages are claimed in this changelog.
- The demo and all examples are fictional. They are not records of any real project, person, or decision.
- `history` is a list of title/body snapshots, not a rollback tool; metadata changes are event-only.
- `export` is a JSON snapshot of indexed records and tasks, not a full backup. See `docs/OPERATIONS.md`.
- Generated client MCP/hook configs, `.agent-memory/integrations/` snippets, and `.agent-memory/.kit-install.json` contain local absolute paths and must be ignored. Canonical Skills, shims, and rule templates are publishable but do not prove host loading.
