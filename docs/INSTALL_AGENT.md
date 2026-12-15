# Install Project Memory Kit with a coding agent

This guide is for an agent installing the kit into the user's current project. Follow the user's instructions and the target project's `AGENTS.md` throughout the installation.

## Identify the target and runtime

Resolve the current project's root from the workspace context. In a Git checkout, `git rev-parse --show-toplevel` can identify it. Record the absolute target path before changing directories. The target directory must already exist.

Use an existing Python interpreter with version 3.10 or later. Prefer the project's interpreter when available. On macOS or Linux the command may be `python3`.

```sh
python -c "import sys; print(sys.version); raise SystemExit(0 if sys.version_info >= (3, 10) else 1)"
```

Runtime use requires the Python standard library. Use Git to obtain the source, or download the public `main` archive into a temporary directory if Git is unavailable.

## Obtain the source

Choose a new temporary checkout directory outside the target project. Replace the quoted directory placeholders below with the absolute paths you resolved. Quote paths containing spaces.

```sh
git clone --depth 1 --branch main https://github.com/dustfree999/project-memory-kit.git "<kit-directory>"
git -C "<kit-directory>" rev-parse HEAD
python "<kit-directory>/.agent-memory/memory.py" clients
```

Keep the source commit SHA for the installation report. The source checkout supplies the installer and its tool files.

## Select the client profile

Use the catalogue printed by `clients` to match the current host.

| Current host | Profile |
| --- | --- |
| Codex CLI | `codex` |
| Claude Code | `claude-code` |
| Cursor Agents Window | `cursor` |
| Gemini CLI | `gemini-cli` |
| GitHub Copilot CLI / native integration | `copilot` |
| Current Kimi Code CLI | `kimi-code` |
| Roo Code | `roo` |
| Cline, Trae, Windsurf or Aider | `cline`, `trae`, `windsurf` or `aider` |
| Other hosts using the project CLI | `generic` |

Start with the profile for the current host. Multiple profiles can be selected as a comma-separated list. The installer always includes `generic`. For OpenCode, select the `opencode-v1` or `opencode-v2` profile matching the installed host version. These two profiles are mutually exclusive.

Review the chosen profile's planned configuration.

```sh
python "<kit-directory>/.agent-memory/memory.py" clients --client "<client>"
```

Client formats and documented manual setup steps are listed in [CLIENTS.md](CLIENTS.md).

## Run the project installer

Use the existing installer from the temporary checkout. Pass the host profile before the subcommand as `--client`, and select the profiles to install with `--clients`.

```sh
python "<kit-directory>/.agent-memory/memory.py" --client "<client>" install --target "<project-directory>" --clients "<client>"
```

This command copies the tool files and generates the project's protocol, launchers, canonical skill, rules, and selected client configuration. Its JSON output includes `target`, `copied`, `configuration_ok`, and `manual`.

For an existing kit, back up locally customised tool files before upgrading. The installer copies its tool files and retains existing memory records, tasks, configuration, and custom generated documents.

If the installer reports an unmarked, nonempty `.agent-memory` directory, follow the migration guidance in [INSTALL.md](INSTALL.md) and report the exact error and required migration.

For `manual` entries, merge generated rules or snippets into the relevant project files while preserving the user's existing instructions and other connectors. Available snippets are written under `.agent-memory/integrations/`. Some profiles require the client UI to complete this step. Record each unresolved entry in the result.

Host trust, MCP approval, and loading follow the client's controls. Report the specific client action still needed.

## Check the installation

Run the installed tool through its known project path. Use the selected host profile on each memory command.

```sh
python "<project-directory>/.agent-memory/memory.py" --client "<client>" doctor
python "<project-directory>/.agent-memory/memory.py" --client "<client>" verify
python "<project-directory>/.agent-memory/memory.py" --client "<client>" clients --client "<client>" --check
python "<project-directory>/.agent-memory/memory.py" --client "<client>" now
```

Inspect the exit codes and JSON results. Resolve routine configuration issues using the generated snippets. If access is paused, retain that access policy and include the paused status in the report. The checks cover the installed tool and configuration. Validate host loading through the target client when available.

The user can open the local management dashboard from the target project.

```sh
python .agent-memory/memory.py dashboard
```

The default address is `http://127.0.0.1:8765/`.

## Report the result

Include the target directory, source commit, selected profiles, check results, unresolved `manual` entries, and any pending client approval or loading step. Include the dashboard command so the user can manage access after installation.
