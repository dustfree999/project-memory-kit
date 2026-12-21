# project-memory-kit · Local project memory and handoffs for AI coding agents

[简体中文（主文档）](README.md) · **English**

[**Open the live demo · 中文 / English**](https://dustfree999.github.io/project-memory-kit/index.en.html)

Switching from Claude Code to Codex halfway through debugging? Save what you verified, what failed, and what to try next. A new session can pick up the handoff, or you can pause memory access for a specific agent in the local dashboard to start without project memory.

Agents share Markdown records in your project directory through the CLI, MCP, or a session hook. SQLite holds a rebuildable index. The kit uses only the Python 3.10+ standard library. [Client setup and support levels (in Chinese)](docs/CLIENTS.md)

[Discussions](https://github.com/dustfree999/project-memory-kit/discussions) · [Report a bug](https://github.com/dustfree999/project-memory-kit/issues/new/choose) · [Contributing](docs/CONTRIBUTING.md) · [Support](SUPPORT.md)

> Status: v0.1.0 source (including client adapters and canonical Skill entries) is public on GitHub `main`, with no tag or package yet. Interfaces, file layout, and defaults may still change.
>
> This repository ships no real memory. Business tasks, file names, decisions, and port examples in the README, docs, `examples/`, and demo are fictional. Do not treat them as facts about any real project or person. The separate [local validation report](docs/VALIDATION.md) records actual test results and unverified boundaries.
>
> Runtime memory, local `config.json`, client MCP/hook configs, `.agent-memory/integrations/`, `.agent-memory/.kit-install.json`, and projections are not committed, so a clone does not carry the author's absolute paths. `init` creates them locally; after that, MCP or hooks still need explicit client approval/enabling. Writing a config file does not mean the host has loaded it.

## Install with your agent

Open your coding agent in the target project and send it the prompt below. The agent reads the guide, selects its client profile, installs the kit into the project, and checks the result.

```text
Read and follow this installation guide to install Project Memory Kit into the current project.
Select the profile for your current agent client and merge the existing project instructions.
Run the installation checks, then report the results and any remaining client setup steps.
https://raw.githubusercontent.com/dustfree999/project-memory-kit/main/docs/INSTALL_AGENT.md
```

Your agent needs network access and local command execution, with Python 3.10+. The guide uses the existing `install --target ... --clients ...` installer. Complete MCP approval and loading through the client's controls. [Read the agent installation guide](docs/INSTALL_AGENT.md)

## What it solves

A new session, model, or agent starts without the context the previous one had. This kit persists the things the next agent would otherwise get wrong:

- `fact`: a verifiable project fact
- `decision`: a choice plus the reason, especially "why not X"
- `constraint`: a boundary that must not be violated
- `lesson`: a reusable lesson from a mistake
- `handoff`: a task checkpoint, including paths that were tried and failed

The kit stays small: a Python CLI, one MCP server, an optional session hook, and a loopback-only HTML console. No hosted service, API key, or third-party runtime dependency.

Run `python memory.py dashboard` to view project memory, tasks, and write events, and to manage project-wide or per-agent access. The console binds only to `127.0.0.1` and generates a random token for each launch.

The dashboard uses a restrained local workbench layout with optional theme accents. Your browser remembers the selected style.

The kit also includes deterministic memory maintenance. When tracked files change or a verification interval expires, a record moves to `needs_review` and leaves normal retrieval until a person checks it. Decisions and constraints can use stable `topic_key` values to detect same-topic conflicts. Task updates check owner, session, and revision, and handoffs for closed tasks leave the default context. The `maintenance` command and dashboard report review items, conflicts, unknown writers, expired leases, and archivable records without invoking an LLM to rewrite memory.

## Dashboard screenshots

These screenshots use a fictional test project and contain no real project memory.

| Project overview | Access controls | Graphite |
|---|---|---|
| [![Project overview](site/assets/screenshots/memory-workbench.png)](site/assets/screenshots/memory-workbench.png) | [![Access controls](site/assets/screenshots/access-controls.png)](site/assets/screenshots/access-controls.png) | [![Graphite theme](site/assets/screenshots/graphite-workbench.png)](site/assets/screenshots/graphite-workbench.png) |

Static product introduction: [中文首页](https://dustfree999.github.io/project-memory-kit/) · [English page](https://dustfree999.github.io/project-memory-kit/index.en.html)

For a desktop client, pause its identity in Agent Management before opening a new conversation. Resume access when you finish. The pause covers subsequent reads and writes from all windows using that identity. For an independent terminal window, copy the one-time launch command. `PROJECT_MEMORY_MODE=off` applies to the kit's CLI, MCP server, and project hook when they receive the variable. The host manages previously injected context, native memory, and direct file access.

```bash
python memory.py dashboard
```

## Five-minute quickstart

### 1. Run the fictional demo

```bash
git clone https://github.com/dustfree999/project-memory-kit.git project-memory-kit
cd project-memory-kit
python demo.py
```

The demo works only inside the ignored `.demo/` directory, reads the fictional fixture in `examples/fictional.json`, and is safe to re-run. It does not write real memory.

### 2. Initialize and write a first record

```bash
python memory.py init
python memory.py now
python memory.py remember --kind decision \
  --title "Example: start with keyword search" \
  --body "Fictional example, not a real project conclusion." \
  --source "README quickstart"
python memory.py context "first use of project-memory-kit"
```

`init` creates:

- `.agent-memory/PROTOCOL.md`, `POLICY.md`, `README.md`, `config.json`, and an empty layout;
- root launchers `memory.py`, `agent-memory`, and `agent-memory.cmd`;
- default `claude-code,generic`: `AGENTS.md`, `CLAUDE.md`, canonical `.agents/skills/project-memory/SKILL.md`, and the Claude shim; it no longer generates every client entry by default;
- local wiring in `.mcp.json` and `.claude/settings.local.json`;
- `.agent-memory/.kit`, `.agent-memory/.kit-install.json`, the index, and projections.

Use `--clients CSV` for other profiles; `generic` is always retained. `clients` lists profiles, `clients --client NAME` is a read-only preview, `--check` checks only configuration, and `--apply` requires an installed kit. See the full [client matrix](docs/CLIENTS.md).

Existing custom files are preserved and reported in the JSON `manual` list; conflicts are not silently overwritten. `now` prints the roughly 1400-character hot card. `context` prints Markdown that fits a hard character budget.

> If the root `memory.py` launcher does not exist yet, run `python .agent-memory/memory.py init` first. After the launcher is generated, `python memory.py ...` works from the project root.

### 3. Relay between two agents

Agent A:

```bash
python memory.py --actor agent-a task-start --id demo-relay --title "Fictional task: relay demo" \
  --goal "show how two agents hand off work" --next "write a decision first"
python memory.py --actor agent-a remember --kind decision \
  --title "Fictional decision: use keyword search" \
  --body "Demo data, not a real conclusion." --source "fictional demo"
python memory.py --actor agent-a handoff --task demo-relay --to agent-b \
  --summary "demo handoff" --completed "wrote a fictional decision" \
  --tried-failed "dumping the whole conversation into memory was too noisy" \
  --next "read context and continue" --file README.md \
  --validation "python memory.py verify"
python memory.py --actor agent-a task-release demo-relay --state pending
```

Agent B:

```bash
python memory.py --actor agent-b task-claim demo-relay --lease-minutes 30
python memory.py --actor agent-b resume demo-relay
python memory.py --actor agent-b now
python memory.py --actor agent-b context "take over demo-relay"
```

`task-start` gives the creator a 60-minute lease by default. If A does not release it, B's `task-claim` is refused. Release before claiming so the copy-paste order cannot take a live lease. `--actor` is a global flag and must come before the subcommand. `--tried-failed` is the most valuable handoff field. The next agent can read the code to see what is done; without a record, it will walk the failed path again.

## Install into an existing project

`install` copies the kit into another **existing** directory and scaffolds config and entry files there.

```bash
python memory.py install --target /path/to/existing-project
```

Then, in the target project:

```bash
cd /path/to/existing-project
python memory.py doctor
python memory.py now
```

Install boundaries:

- `install` copies only eight tool whitelist files: `memory.py`, `clients.py`, `mcp_server.py`, `hook.py`, `dashboard.py`, `dashboard.html`, `dashboard.js`, and `tests/test_memory.py`. Documentation, launchers, and entry files are generated by the scaffold.
- If the target `.agent-memory/` is non-empty and has no `.kit` marker, `install` refuses to overwrite and asks for manual migration. Back up first.
- `records/`, `tasks/`, and `config.json` are never overwritten. Existing memory is preserved.
- Existing custom generated files (entry files, protocol docs, root launchers) are preserved and listed in the JSON `manual` output. Files managed by a previous install and unchanged since then are updated.
- **The eight tool files are overwritten.** Back up local customizations before upgrading an old project.
- Selected project configs are merged conservatively. Different existing services/hooks and TOML/JSONC that cannot be updated safely are listed in `manual`, not silently replaced.
- Install does not migrate or merge configuration, and does not decide whether old memory is still true. Run `verify` and `doctor` after installing.

**`install` does not modify the target project's root `.gitignore`.** The repository `.gitignore` protects only the kit itself. After installing into another project, runtime data (`records/`, `tasks/`, `events/`, `archive/`, `versions/`), the SQLite index and projections, local client configs, `.agent-memory/integrations/` snippets, and `.agent-memory/.kit-install.json` are not ignored automatically. Add rules to the target project based on the kit's root `.gitignore`, and check `git status` before committing. If you deliberately want to version your own memory, that is your explicit choice; this tool does not claim to prevent secrets from being committed.

See [docs/INSTALL.md](docs/INSTALL.md) for the full procedure, upgrades, and rollback. The document is currently in Chinese.

## CLI, MCP, and hook boundaries

| Path | How to connect | What the host actually loads | Boundary |
| --- | --- | --- | --- |
| CLI | Run `python memory.py ...` (or `.agent-memory/memory.py`) | The output of the command you ran | Always available; no host integration |
| MCP | Default is `claude-code,generic`; select other hosts with `--clients` or `clients --client` | If the host supports, trusts, and loads MCP, the model can call tools; resource loading is host-dependent | Config can be checked offline; files, handshake, and instructions do not prove host loading or calls |
| Hook | Only `claude-code` attempts to merge `SessionStart` into `.claude/settings.local.json` | If the host runs the project hook, `NOW.md` is injected into context | Current `kimi-code` has no verified hook; legacy Kimi is not auto-wired; non-Claude hosts must not reuse the JSON envelope |
| Rules / Skills | Generates `AGENTS.md`, canonical Skill, and selected host rules/shims | Each host decides whether and when to discover/read them | Workflow hints only; no loading or automatic model-call guarantee, and not every client entry is generated by default |

Details:

- [docs/CLIENTS.md](docs/CLIENTS.md): full client matrix, official sources, support tiers, and local end-to-end acceptance prompts.
- [docs/CLI.md](docs/CLI.md): all commands, flags, and exit codes.
- [docs/MCP.md](docs/MCP.md): the 15 MCP tools, resources, client config, and loading boundary.
- [docs/HOOKS.md](docs/HOOKS.md): Claude Code auto-wiring, the legacy Kimi branch, and protocol boundaries.
- [docs/CLIENT-HOST-VALIDATION.md](docs/CLIENT-HOST-VALIDATION.md): Codex native connection, 15-tool discovery, and direct programmatic `memory_now`, plus Claude Pending approval; automatic model tool selection and model-driven A/B relay remain unverified.

**The MCP surface has 15 tools, including `memory_task_release` and record-level `memory_update`, but no `memory_history`.** Use the CLI for version history, `gc`, `export`, `events`, and `install`. `initialize.instructions` is a workflow hint, not enforcement.

## update, supersede, and "never physically delete"

| Goal | Command | Result |
| --- | --- | --- |
| Change tags, scope, importance, confidence, pin, expiry, or verify command | `update <id>` | Same id; metadata changes only add audit events, no version snapshot |
| Fix wording, typos, or add detail | `update <id> --body ... --reason ...` | Same id; the previous version is saved under `versions/<id>/` |
| Change the conclusion itself (port 8080 to 9090, plan A to B) | `remember --supersedes <old-id>` or `supersede <old-id> <new-id>` | The old record becomes `superseded`; it remains readable by id and shows what replaced it |
| The conclusion no longer holds, but the audit trail matters | `forget <id> --reason ...` | Status becomes `forgotten`; the file stays |
| Remove superseded, expired, or dormant records from retrieval | `gc` (preview) or `gc --apply` | Files move to `archive/`; content is kept, `get <id>` still works, but search no longer sees them |
| Answer an open question | `resolve <question-id> --answer ...` | Creates a `decision` that supersedes the question |

**There is no physical-delete command.** This is a design choice to preserve knowledge history: committed Git history does not disappear when you delete a working-tree file, and soft deletion, archive, and `versions/` do not erase secrets. They are audit evidence, not a recycle bin; removing sensitive content requires rewriting history, cleaning backups/remotes, and rotating credentials separately. See [docs/SECURITY.md](docs/SECURITY.md).

`history` lists snapshots taken before title/body edits; it is not a rollback tool. Metadata changes only record field names and reasons in events, and do not guarantee restoring every old value. A record that is already `superseded` or `forgotten` cannot be updated. Write a new record instead.

## Budgets, concurrency, and backups

- **Budgets are characters, not tokens.** `context` defaults to 6000 characters and `now` to 1400, configured by `context_budget` and `now_budget` in `config.json`. Model tokenizers differ; do not treat a character budget as an exact token budget. Truncation is usually marked; a very small remainder may be dropped without a marker.
- **Pinning is capped.** `context` includes at most 5 pinned records, and they still count against the total character budget. Pinning is not a guarantee under an arbitrarily small budget. Constraints may take at most 40% of the budget.
- **Concurrency is single-machine cooperation, not a distributed system.** Writes use a `.lock` file plus atomic replacement; SQLite is only an index with a 15-second connection timeout. Task leases are cooperative: `task-start` holds a 60-minute lease by default; `task-claim` defaults to 30 minutes (range 1–1440). An expired lease can be reclaimed. **A lease is not a business lock** or a permission boundary. MCP actor identity is coordination metadata, not authentication; the default identity may change with a new process, so hand off and release first. To resume the same owner across restarts, set an explicit stable `AGENT_NAME`, distinct for each agent; never share one identity across concurrent agents.
- **Back up the whole `.agent-memory/` directory**, including `records/`, `tasks/`, `events/`, `versions/`, `archive/`, and `config.json`. The index and projections can be rebuilt. `export` contains only indexed records and tasks and is **not a full backup**: it excludes audit logs, version snapshots, archived files, and config, and it contains absolute local paths. See [docs/OPERATIONS.md](docs/OPERATIONS.md).

## Security

- Do not write secrets, tokens, passwords, or personal data into memory. Sensitive-content scanning is best-effort regex matching, not a security boundary. The default `warn` policy only warns and still writes.
- Under `ask`, a terminal prompts; without a terminal (agent invocation) the command exits 3 so the agent can ask the user. `remember`, `update`, `ask`, `resolve`, and `handoff` accept `--allow-sensitive` after user confirmation; **task fields use the same policy but have no override**, so they must be redacted.
- `off` disables scanning and is not recommended.
- Memory is plaintext local files. There is no encryption, authentication, or access control. Once committed, backed up, or synced, it may persist in history.
- `context`, `NOW.md`, MCP tool output, and hook-injected content can all enter a model context and be sent to a model provider. Whether and how long it is retained depends on the host and provider.
- Local client configs, `.agent-memory/integrations/` snippets, `.agent-memory/.kit-install.json`, and `CURRENT.json` generated by `init`/`install` contain absolute local paths. Do not commit them; redact before sharing.

See [docs/SECURITY.md](docs/SECURITY.md). The document is currently in Chinese.

## Known limitations

| Limitation | Meaning |
| --- | --- |
| Keyword search, not vector search | No embeddings, semantic similarity, or synonym understanding. Chinese is split into whole runs plus bigrams. |
| Character budgets, not token budgets | Chinese, English, and code tokenize differently; the budget is only an approximation of cost. |
| At most 5 pinned records | Pinned records still count against the total budget; pinning cannot bypass it. |
| Audit logs and versions need separate backups | `export` is not a full backup; `events/`, `versions/`, and `archive/` are not included. |
| `verify` does not prove facts | It checks hashes, orphans, dangling supersedes, stale references, duplicate titles, and expired leases; it does not judge whether a claim is true. |
| `verify-record` does not run commands | It only refreshes the verification time and file hashes; you must run `--verify-cmd` yourself and judge the result. |
| `history` is not rollback | It only saves snapshots before title/body edits; metadata changes are event-only and do not guarantee restoring old values. |
| Model context may leave the machine | Hook, MCP, and `context` output can enter third-party models. |
| Task leases are not business locks | They are cooperative conventions, not transactions, distributed locks, or authorization. |
| MCP is not the full CLI | 15 tools, including `memory_task_release` and `memory_update`, but no `memory_history`, and no `gc`/`export`/`events`/`install`. |
| Client adapters are configuration-only | Official formats and generated files do not prove host discovery, loading, or model calls; manual profiles still require GUI/original-config merging. |
| Archive moves files | After `gc --apply`, content remains but files move from `records/` to `archive/` and leave search. |
| Install has overwrite boundaries | The eight tool files are overwritten; custom generated files are preserved and listed in `manual`; an unmarked non-empty `.agent-memory` is refused. |
| The demo is fictional | Do not treat its decisions, tasks, or ports as real business facts. |

The full list is in [docs/LIMITATIONS.md](docs/LIMITATIONS.md).

## Layout

| Path | Nature | Purpose |
| --- | --- | --- |
| `.agent-memory/records/*.md` | Source of truth | One Markdown file per memory: JSON front matter plus body |
| `.agent-memory/tasks/*.json` | Source of truth | Tasks, owners, leases |
| `.agent-memory/events/*.jsonl` | Append-only | Audit log; the `events` command reads the SQLite mirror |
| `.agent-memory/versions/` | Audit evidence | Snapshots when `update` changes title or body |
| `.agent-memory/archive/` | Archive | Moved by `gc --apply`; no longer searchable |
| `.agent-memory/index.sqlite3` | Derived | Safe to delete and rebuild |
| `.agent-memory/NOW.md` and other projections | Derived | Hot card, index, board, handoff, machine view; do not edit |
| `.agent-memory/.kit` | Marker | Identifies a directory managed by this kit |
| `.agent-memory/.kit-install.json` | Local manifest | Tracks managed file hashes and wiring; do not commit |
| `.agents/skills/project-memory/SKILL.md` | Canonical Skill | Shared workflow; publishable, but not proof of host discovery or calls |
| `memory.py` / `agent-memory` / `agent-memory.cmd` | Launchers | Generated by `init`/`install`; resolve the project from their own location |
| Client MCP/hook configs | Local wiring | Merged for selected profiles; contain absolute paths, do not commit |
| `.agent-memory/integrations/` | Local snippets | Manual MCP/rule snippets; contain absolute paths, do not commit |
| `examples/fictional.json` | Static fixture | Explicitly FICTIONAL demo data |
| `demo.py` | Demo | Fictional data under the ignored `.demo/` |
| `tools/check_release.py` | Release check | Pre-release preflight; see the script for exact checks |
| `docs/` | Documentation | Install, CLI, MCP, hooks, architecture, operations, security, limitations, provenance |

## Documentation

- [Five-minute quickstart](docs/QUICKSTART.md)
- [Install, upgrade, and host wiring](docs/INSTALL.md)
- [Client matrix and acceptance](docs/CLIENTS.md)
- [Native client discovery checks](docs/CLIENT-HOST-VALIDATION.md)
- [CLI reference](docs/CLI.md)
- [MCP server and tool table](docs/MCP.md)
- [Session hooks](docs/HOOKS.md)
- [Architecture and data model](docs/ARCHITECTURE.md)
- [Budgets, concurrency, backups, and operations](docs/OPERATIONS.md)
- [Security](docs/SECURITY.md)
- [Code of Conduct](CODE_OF_CONDUCT.md)
- [Support](SUPPORT.md)
- [Known limitations](docs/LIMITATIONS.md)
- [Contributing](docs/CONTRIBUTING.md)
- [Provenance and licensing note](docs/PROVENANCE.md)
- [中文 README](README.md)

## Contributing and license

Use the Python standard library only; do not add runtime third-party dependencies. Python 3.10+ is required. Development and verification commands:

```bash
python -m unittest discover -s .agent-memory/tests -v
python tools/check_release.py
python demo.py
```

Pull requests automatically run the test suite and release-content check on Linux and Windows with Python 3.10 and 3.13.

Before committing, make sure no `records/`, `tasks/`, `events/`, `versions/`, `archive/`, `index.sqlite3`, `.demo/`, local client config, or secrets are included. See [docs/CONTRIBUTING.md](docs/CONTRIBUTING.md).

This project is released under the MIT License, copyright project-memory-kit contributors. See [LICENSE](LICENSE).
