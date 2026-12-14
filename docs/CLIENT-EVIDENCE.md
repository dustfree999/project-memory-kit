# 客户端适配依据与实现边界

核对日期：2026-12-09。本文件记录适配器实现所用的官方来源，不代表这些宿主已实际运行或都选择了技能。

## 兼容不等于文件存在

分开记录以下事实：

1. **官方文档确认**：客户端识别什么项目规则、技能目录和配置格式。
2. **配置/进程测试**：本工具能生成并安全合并相应配置，按配置启动本地 MCP 并完成握手。
3. **宿主验证**：真实客户端是否发现规则/技能、是否加载服务器并调用工具。
4. **模型行为验证**：在一次真实模型会话中是否按协议检索、更新、交接。

后两项不得由前两项推断。工具不可自行修改用户级设置、项目信任、自动批准列表、模型凭据或调用付费模型。

## 官方来源及选择

### Claude Code

- https://code.claude.com/docs/en/claude-directory
- https://code.claude.com/docs/en/skills
- https://code.claude.com/docs/en/mcp
- https://code.claude.com/docs/en/hooks

项目规则 `CLAUDE.md`，项目技能 `.claude/skills/<name>/SKILL.md`，MCP 项目 `.mcp.json` 的 `mcpServers`，stdio 使用 `command`/`args`/`env`。项目启动钩子使用 `.claude/settings.local.json` 的 `hooks.SessionStart`，输出 `hookSpecificOutput.additionalContext`。纯文本成功 stdout 也可能提供上下文，不应声称一定被丢弃。本项目使用已实现的 JSON 信封，不给其他客户端默认套此协议。

### Codex

- https://developers.openai.com/codex/skills
- https://developers.openai.com/codex/mcp
- https://developers.openai.com/codex/config-reference

规则 `AGENTS.md`；项目技能 `.agents/skills/`；已信任的项目可用 `.codex/config.toml` 的 `[mcp_servers.<name>]`，stdio 字段 `command`、`args`、`env`、`cwd`。`codex mcp add` 默认写用户配置，不能拿来当本工具的项目级安装步骤。本工具不设置项目 trust，也不更改 sandbox/approval/model。

### Cursor / 当前官网 Agents Window

- https://cursor.com/docs/context/mcp
- https://cursor.com/docs/context/skills

规则 `.cursor/rules/*.mdc`；项目技能 `.agents/skills` 或 `.cursor/skills`。MCP `.cursor/mcp.json` 的 `mcpServers`，本地 server 可用 `type: stdio`、`command`、`args`、`env`。官网已区分 Agents Window、Terminal UI、Cloud 等表面；项目规则/配置验证不能宣称所有远端或云宿主加载。

### Gemini CLI

- https://geminicli.com/docs/cli/gemini-md/
- https://geminicli.com/docs/cli/skills/
- https://geminicli.com/docs/tools/mcp-server/
- https://geminicli.com/docs/get-started/configuration/

规则 `GEMINI.md`；技能 `.agents/skills` 为 `.gemini/skills` 的项目别名。MCP `.gemini/settings.json` 顶层 `mcpServers`，本地字段 `command`、`args`、`env`、`cwd`。不得设 `trust: true` 绕过确认。即使 hooks 另有官方机制，本轮若未实测其输出协议也不要自动套 Claude 钩子。

### GitHub Copilot：CLI 与 VS Code 必须分开

- https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/add-mcp-servers
- https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/add-skills
- https://code.visualstudio.com/docs/agents/reference/mcp-configuration
- https://code.visualstudio.com/docs/copilot/customization/agent-skills

规则 `.github/copilot-instructions.md` / `AGENTS.md`；技能可用 `.github/skills`（部分当前表面也识别 `.agents/skills`）。Copilot CLI 读根 `.mcp.json` / `.github/mcp.json` 的 `mcpServers`；当前 VS Code Copilot-native 也使用根 `.mcp.json` 的 portable `mcpServers` / `type: stdio`。

旧 VS Code Local harness 使用 `.vscode/mcp.json` 顶层 `servers`，不是 `mcpServers`；Copilot CLI 不读这种格式。旧 Local harness 文档已标 deprecated、计划 2027-02 移除。因此独立提供 legacy profile，不把旧编辑器 schema 当通用 Copilot 格式。

### OpenCode：v1 与 v2 不能混写

- https://opencode.ai/docs/mcp-servers/
- https://opencode.ai/config.json
- https://opencode.ai/docs/skills/

技能可用 `.agents/skills` / `.opencode/skills`，规则 `AGENTS.md`。当前官方文档展示 V2 `mcp.servers.<name>`、`type: local`、`command: [executable, ...args]`、`environment`、`disabled`，可设 `protocol: legacy` 连接本 kit 的传统 MCP。

同日公开 schema 仍包含 V1 `mcp.<name>`、`enabled` 等旧形态。适配器必须显式区分 v1/v2，或让已有配置冲突进入 manual；不能凭一个“OpenCode”名称自动断定版本。`opencode.jsonc` 中注释不应被 JSON 全量重写抹去。

### Kimi Code：当前版与 legacy kimi-cli 分开

- https://moonshotai.github.io/kimi-code/en/customization/mcp.html
- https://moonshotai.github.io/kimi-code/en/customization/skills.html
- https://moonshotai.github.io/kimi-code/en/guides/migration.html
- https://moonshotai.github.io/kimi-cli/en/customization/mcp.html

本机 `kimi --version` 实测为 0.43.1，帮助页指向新版 kimi-code，并不提供旧版 `--mcp-config-file` 参数。当前版官方文档确认：项目 MCP 为仓库根 `.kimi-code/mcp.json`，顶层 `mcpServers`，stdio 用 `command`/`args`/`env`/`cwd`；项目技能支持 `.kimi-code/skills` 与 `.agents/skills`。项目配置依赖工作区信任，本工具不得自动修改 trust 或环境绕过。源码与页面对额外兼容 `.mcp.json` 的细节有差异，本工具采用文档明确的 `.kimi-code/mcp.json`，不依赖未确认兼容路径。

旧版 Python/uv 的 kimi-cli 默认 MCP 在用户级 `~/.kimi/mcp.json`，项目文件必须通过 `kimi --mcp-config-file <项目文件>` 显式加载，技能用 `.kimi/skills` 等旧目录。因此应分别注册 `kimi-code`（当前版）和 `kimi`/`kimi-legacy`（旧版）profile，不把旧版显式参数推荐给新版可执行文件。本轮不生成任何未经官方协议核验的 Kimi 启动钩子，也不更改用户配置。

### Cline IDE

- https://docs.cline.bot/customization/skills
- https://docs.cline.bot/mcp/configuring-mcp-servers

项目技能推荐 `.cline/skills/<name>/SKILL.md`，另支持 `.clinerules/skills` / `.claude/skills`。MCP 官方手动配置使用 IDE 菜单打开的 settings JSON，键 `mcpServers`，stdio `command`/`args`/`env`；CLI 默认是用户级配置文件。没有证据时不虚构项目自动加载路径，提供项目内 snippet 和 UI 合并说明。不要添加 `autoApprove`。

### Roo Code

- https://docs.roocode.com/features/mcp/using-mcp-in-roo
- https://docs.roocode.com/features/custom-instructions

项目规则 `.roo/rules/`；MCP `.roo/mcp.json` 的 `mcpServers`，stdio `command`/`args`/`env`/`cwd`。不设置 `alwaysAllow`。项目 Skill 精确发现位置若未独立确认，先保留规则/CLI，不宣称已实现技能自动发现。

### Windsurf legacy 与当前 Devin Local

- https://docs.windsurf.com/windsurf/cascade/mcp
- https://docs.devin.ai/cli/reference/configuration/read-config-from

Windsurf 文档入口已重定向至 Devin Local 自定义说明。新宿主与 legacy 不可混称：当前页列出 `.devin/mcp_config.json` 项目设置及 `.agents/skills`，同时可导入 `.windsurf/rules` / `.windsurf/skills`。本轮未取得新 MCP 文件完整 schema 时只生成手动片段，legacy 用户配置也不自动写入。

### Trae 与 Aider

- https://docs.trae.ai/ide/model-context-protocol
- https://docs.trae.ai/ide/ide-settings-overview
- https://aider.chat/docs/usage/conventions.html
- https://aider.chat/docs/config.html

Trae 官方可确认 GUI 的 Project Rules、MCP 能力，但没有确认的项目 MCP/技能路径不得猜测；给 manual profile 和 CLI 兜底。

Aider 通过 `--read AGENTS.md` / `/read` 等读取约定；项目 `.aider.conf.yml` 可以配置 read，但已有 YAML 需保留。不宣称其有官方 MCP/Skills/启动钩子支持。

## 合并规则

- 所有适配留在项目目录，不向 home 写入。
- 规则入口与 Skill 只引用统一协议，不复制记忆记录。
- 规范 Skill 放 `.agents/skills/project-memory/SKILL.md`；其他宿主只加发现所需的薄适配，不使用 symlink。
- JSON 只改 kit 拥有的 server 条目，保留其他键；冲突报告，不设置自动批准。
- TOML/JSONC 不能无损处理时不覆盖：输出 snippet、明确 manual，而不是假装集成完成。
- 本机绝对路径配置、snippet、清单和 runtime 不进入发布；源码、标准 Skill 和规则应可发布。
- 核心 MCP 进程能握手不等于宿主实际加载；任何“兼容”声明必须写明版本与验证层级。
