# Changelog

All notable changes to this project are documented here. Version numbers are provisional until the first stable release; interfaces may change between 0.x versions.

## [0.1.0] - Unreleased

### Added

- Python 3.10+ standard-library-only CLI for file-based project memory, including: `init`, `install`, `now`, `context`, `search`, `get`, `list`, `remember`, `update`, `history`, `supersede`, `forget`, `ask`, `resolve`, `verify-record`, `gc`, `export`, and `events`.
- Markdown records as the source of truth, with a rebuildable SQLite index and generated projections (`NOW.md`, `MEMORY.md`, `BOARD.md`, `HANDOFF.md`, `CURRENT.json`).
- Memory kinds for facts, decisions, constraints, lessons, handoffs, questions, and notes, with keyword ranking, scopes, expiry, pinning, and file-hash staleness checks.
- Task tracking with cooperative leases, handoff records, and a `resume` command.
- stdio MCP server exposing 14 tools (including `memory_update`) and 3 resources.
- Optional session hook for hosts with `SessionStart` or `UserPromptSubmit` events.
- `init` / `install` scaffolding for root launchers, entry files, `config.json`, and best-effort `.mcp.json` / `.claude/settings.local.json` wiring.
- `install` support for adding the kit to an existing project while preserving its memory and config; it copies four tool whitelist files, refuses an unmarked non-empty `.agent-memory/`, and reports conflicts as `manual`.
- Fictional demo in the ignored `.demo/` directory, using `examples/fictional.json`, safe to re-run.
- Release preflight script at `tools/check_release.py`.
- Chinese and English READMEs, plus documentation for installation, CLI, MCP, hooks, architecture, operations, security, limitations, and provenance.

### Notes

- This is the initial public extraction from a private prototype. It is not a published release, package, or tagged version.
- No test counts, benchmarks, or performance percentages are claimed in this changelog.
- The demo and all examples are fictional. They are not records of any real project, person, or decision.
- `history` is a list of title/body snapshots, not a rollback tool; metadata changes are event-only.
- `export` is a JSON snapshot of indexed records and tasks, not a full backup. See `docs/OPERATIONS.md`.
- Generated `.mcp.json`, `.claude/settings.local.json`, and `.agent-memory/.kit-install.json` contain local absolute paths and are ignored by Git.
