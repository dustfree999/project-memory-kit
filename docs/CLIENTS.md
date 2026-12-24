# 客户端适配矩阵

本文描述公开仓库 `main` 分支中客户端适配的配置层约定与支持层级。

**所有 profile 在 registry 中保留保守的 `host-not-verified` 配置层标记；这不等于所有宿主都从未做过任何原生检查。** 本轮已实际确认 Codex 0.175.0 的原生配置/Skill 发现、MCP 连接、15 工具发现和程序直接 `memory_now` 调用；Claude Code 2.1.337 识别项目服务但仍 Pending approval，尚未连接；Kimi Code 0.43.1 只检查了 version/help。详见 [原生客户端发现验证](CLIENT-HOST-VALIDATION.md)。**模型自动选择工具及宿主模型会话内 A/B 接力仍未验证；程序直接调用不代表模型推理。** 配置文件存在、原生发现、进程握手和模型行为是不同层级。

下表的“项目配置”只表示能按官方格式离线生成/检查配置，不表示已经连接或模型会自动调用工具。官方依据及版本差异见 [CLIENT-EVIDENCE.md](CLIENT-EVIDENCE.md)。

## 支持层级

| 层级 | 实际提供的能力 | 不提供的能力 |
| --- | --- | --- |
| 项目配置 | 生成规则/技能入口，按文档 schema 合并项目 MCP 配置；可离线检查计划 | 宿主信任、启用、加载和模型调用保证 |
| 手动片段 | 生成项目内 snippet/规则，由用户在 GUI 或原配置中合并 | 猜测未确认的项目路径，或声称自动接线 |
| 显式启动 | 生成片段并给出客户端显式加载命令 | 修改用户级默认配置 |
| CLI | 使用项目 CLI 或 `--read` 等文档化入口 | MCP、Skills 或 Hook 支持声明 |
| 已弃用 | 为旧宿主保留独立 schema | 当前宿主支持承诺 |

## 完整矩阵

所有选中项都会生成 `AGENTS.md` 和 canonical Skill `.agents/skills/project-memory/SKILL.md`。Claude Code、Cline 和旧 Kimi 的薄入口仅在对应 profile 被选中时生成；其他客户端只生成矩阵所列规则，不再默认铺满所有客户端入口。

| Profile / 宿主表面 | 层级与默认 | 规则 / 技能目录 | 项目 MCP 路径与格式 | 手动步骤或边界 | 官方来源 |
| --- | --- | --- | --- | --- | --- |
| `generic` / 任意可执行 CLI 的宿主 | CLI；**默认包含** | `AGENTS.md`；canonical Skill 仅供支持该目录的宿主发现 | 无 | 直接运行 `python memory.py now/context`；不假设宿主支持 Skills | 宿主无关 |
| `claude-code` / 本地 Claude Code CLI | 项目配置；**默认包含** | `CLAUDE.md`；canonical + `.claude/skills/project-memory/SKILL.md` 薄入口 | 根 `.mcp.json`，`mcpServers`，stdio | 可选本地 `SessionStart` hook；2.1.337 已用 `mcp get` 识别项目服务但 Pending approval，未连接/调用；同名入口可能重复发现 | [目录](https://code.claude.com/docs/en/claude-directory) · [Skills](https://code.claude.com/docs/en/skills) · [MCP](https://code.claude.com/docs/en/mcp) · [Hooks](https://code.claude.com/docs/en/hooks) |
| `codex` / Codex CLI 受信任项目 | 项目配置；选配 | `AGENTS.md`；`.agents/skills` | `.codex/config.toml`，`[mcp_servers.project-memory]`，stdio `command`/`args`/`cwd`/`env` | 0.175.0 已验证原生配置/Skill 发现、MCP 连接、15 工具发现及程序直接 `memory_now`；未验证模型自动选择与 A/B 模型接力。不写 home/trust/sandbox/approval；已有 TOML 不能安全更新时给 snippet | [Skills](https://developers.openai.com/codex/skills) · [MCP](https://developers.openai.com/codex/mcp) · [配置](https://developers.openai.com/codex/config-reference) |
| `cursor` / 当前本地 Agents Window | 项目配置；选配 | `.cursor/rules/agent-memory.mdc`；`.agents/skills` | `.cursor/mcp.json`，`mcpServers`，stdio | 未验证 Terminal UI、Cloud 或其他远端表面 | [MCP](https://cursor.com/docs/context/mcp) · [Skills](https://cursor.com/docs/context/skills) |
| `gemini-cli` / Gemini CLI | 项目配置；选配 | `GEMINI.md`；`.agents/skills` 项目别名 | `.gemini/settings.json`，顶层 `mcpServers`，stdio | 不设置 `trust=true`；不自动套 Claude hook | [规则](https://geminicli.com/docs/cli/gemini-md/) · [Skills](https://geminicli.com/docs/cli/skills/) · [MCP](https://geminicli.com/docs/tools/mcp-server/) |
| `copilot` / 当前 Copilot CLI + VS Code Copilot-native | 项目配置；选配 | `.github/copilot-instructions.md`；canonical `.agents/skills`，不重复生成 `.github/skills` | 根 `.mcp.json`，portable `mcpServers`，stdio | 两个当前表面共享根配置；不等于每个组织策略或远端表面均已验证 | [CLI MCP](https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/add-mcp-servers) · [CLI Skills](https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/add-skills) · [VS Code MCP](https://code.visualstudio.com/docs/agents/reference/mcp-configuration) · [VS Code Skills](https://code.visualstudio.com/docs/copilot/customization/agent-skills) |
| `vscode-legacy` / 旧 VS Code Local harness | **已弃用**；独立选配 | 不承诺旧 harness 自动发现 Skills | `.vscode/mcp.json`，顶层 **`servers`** | 不是 Copilot CLI/native 的 `mcpServers`；旧 harness 计划 2027-02 移除 | [VS Code MCP](https://code.visualstudio.com/docs/agents/reference/mcp-configuration) |
| `opencode-v1` / OpenCode V1 | 项目配置；选配，与 V2 互斥 | `AGENTS.md`；`.agents/skills` | `opencode.json`，`mcp.project-memory`，`type: local`、`command` 数组、`environment`、`enabled` | 已有 V2 schema 或 `opencode.jsonc` 时人工合并，不混写、不抹注释 | [Schema](https://opencode.ai/config.json) · [Skills](https://opencode.ai/docs/skills/) |
| `opencode-v2` / OpenCode V2 | 项目配置；选配，与 V1 互斥 | `AGENTS.md`；`.agents/skills` | `opencode.json`，`mcp.servers.project-memory`，`type: local`、`command` 数组、`environment`、`protocol: legacy` | `protocol=legacy` 用于连接本 kit 的传统 MCP；已有 V1/JSONC 时人工处理 | [MCP](https://opencode.ai/docs/mcp-servers/) · [Skills](https://opencode.ai/docs/skills/) |
| `kimi-code` / 当前 Kimi Code | 项目配置；独立选配 | `AGENTS.md`；canonical `.agents/skills`（官方也列 `.kimi-code/skills`，本适配不另造薄入口） | 根 `.kimi-code/mcp.json`，`mcpServers`，stdio `command`/`args`/`env`/`cwd` | 0.43.1 仅核验 version/help；信任由用户管理，不用旧版 `--mcp-config-file`，无已验证自动 hook/发现/调用 | [MCP](https://moonshotai.github.io/kimi-code/en/customization/mcp.html) · [Skills](https://moonshotai.github.io/kimi-code/en/customization/skills.html) · [迁移](https://moonshotai.github.io/kimi-code/en/guides/migration.html) |
| `kimi` / legacy Python/uv kimi-cli | 显式启动；独立选配 | `AGENTS.md`；`.kimi/skills/project-memory/SKILL.md` 薄入口 | `.agent-memory/integrations/kimi.mcp.json` snippet，`mcpServers` | 项目文件不会自动加载；用 `kimi --mcp-config-file <项目snippet绝对路径>`，不写 `~/.kimi/mcp.json`；不要用于当前 Kimi Code | [legacy MCP](https://moonshotai.github.io/kimi-cli/en/customization/mcp.html) · [legacy Skills](https://moonshotai.github.io/kimi-cli/en/customization/skills.html) |
| `cline` / Cline IDE | **手动片段**；选配 | `.clinerules/agent-memory.md`；`.cline/skills/project-memory/SKILL.md` 薄入口 | `.agent-memory/integrations/cline.mcp.json` snippet，`mcpServers`，stdio | 在 IDE MCP 设置 UI 合并；未确认自动项目 MCP 路径，不添加 `autoApprove` | [Skills](https://docs.cline.bot/customization/skills) · [MCP](https://docs.cline.bot/mcp/configuring-mcp-servers) |
| `roo` / Roo Code | 项目配置；选配 | `.roo/rules/project-memory.md`；项目 Skill 精确路径未确认，使用规则/CLI | `.roo/mcp.json`，`mcpServers`，stdio | 不设置 `alwaysAllow`，不宣称技能自动发现 | [MCP](https://docs.roocode.com/features/mcp/using-mcp-in-roo) · [规则](https://docs.roocode.com/features/custom-instructions) |
| `windsurf` / legacy Windsurf 与当前 Devin Local 过渡 | **手动片段**；选配 | `.windsurf/rules/project-memory.md`；当前 Devin Local 文档提到 `.agents/skills`，legacy 未验证 | `.agent-memory/integrations/windsurf.mcp.json` 仅供参考 | 新宿主完整 MCP schema 未核实；在 GUI/原配置人工合并，不自动写 legacy 用户配置，不混称两个宿主 | [Windsurf](https://docs.windsurf.com/windsurf/cascade/mcp) · [Devin Local](https://docs.devin.ai/cli/reference/configuration/read-config-from) |
| `trae` / Trae IDE | **手动片段**；选配 | `.agent-memory/integrations/trae.instructions.md`；项目 Skill 路径未确认 | `.agent-memory/integrations/trae.mcp.json` 参考 snippet | 通过 GUI 添加 Project Rules/MCP；不猜测自动加载路径 | [MCP](https://docs.trae.ai/ide/model-context-protocol) · [设置](https://docs.trae.ai/ide/ide-settings-overview) |
| `aider` / Aider CLI | CLI；选配 | `AGENTS.md`，通过 `--read` 读取；无已确认的官方 Skills/MCP 接线 | 无 | 运行 `aider --read AGENTS.md`；不改已有 `.aider.conf.yml`，不声称支持 MCP/Skills/Hook | [Conventions](https://aider.chat/docs/usage/conventions.html) · [配置](https://aider.chat/docs/config.html) |

## 选择、预览与应用

```bash
python memory.py clients
python memory.py clients --client claude-code
python memory.py clients --client claude-code --check
python memory.py clients --client claude-code --apply
```

- `clients` 只列出 profile、官方来源、支持层级和 `host_unverified` 状态。
- `clients --client NAME` 是**只读预览**，不写文件，也不创建记忆库。
- `--check` 仍只检查配置层：文件是否已符合计划、是否有冲突或 manual 项；不能证明宿主加载。
- `--apply` 只用于已经 `init`/`install` 过的项目，写适配文件和本机清单，不改记忆记录或索引。
- `init` / `install --clients CSV` 缺省为 `claude-code,generic`。显式 CSV 时始终保留 `generic`，只生成名单中的其他入口；例如 `--clients cursor,codex` 不会额外生成 Claude/Cline/Kimi 薄入口。
- `opencode-v1` 与 `opencode-v2` 在同一项目互斥。显式切换时，安装清单仅保留新选版本及其他无关 profile；已有另一 schema 的配置仍保留并报告 `manual`，不代表已经完成迁移。旧清单若误含两版本，可显式 `--apply` 其中一个恢复有效选择；只读 `doctor` 不会静默改清单。
- 当前 Kimi Code 用 `kimi-code`，旧版显式加载才用 `kimi`。

典型选配：

```bash
python memory.py init --clients cursor,codex
python memory.py install --target /path/to/existing-project --clients kimi-code
```

## 写入与发布边界

- 只写项目目录，**完全不写客户端 home 配置**；不修改 `~/.claude`、`~/.codex`、`~/.kimi` 或其他用户级文件。
- 不调整项目 trust、工具自动批准、sandbox、模型凭据或 `autoApprove`/`alwaysAllow`。
- JSON 只维护 kit 拥有的 `project-memory` 条目并保留其他键；已有冲突进入 manual，不静默覆盖。
- 已有 TOML/JSONC 无法安全保留语义或注释时，只生成 `.agent-memory/integrations/` 下的 manual snippet，保留原文件。
- 含本机绝对路径的 MCP 配置、integrations snippets、安装清单和 runtime 文件必须忽略，不发布。
- canonical Skill、薄入口和规则模板不含本机路径，可以随项目发布；它们只是工作流提示，不是宿主加载证明。

## MCP 协作身份

`AGENT_NAME` / actor 是租约和交接的协作身份，**不是认证或权限边界**。默认身份可能随 MCP 重连或新进程改变，因此收工时用 `memory_handoff` 一次传入 `revision` 和 `release`。仅在省略 `release` 后需单独释放时调用 `memory_task_release`。不要依赖下一条连接自动成为同一 owner。需要跨重启恢复同一 owner 时，为每个 agent 显式设置稳定且互不相同的 `AGENT_NAME`；多个并发 agent 不得共用同一个身份。

进程级身份也不是调用级隔离：多个子 agent 若复用同一 MCP 连接/进程，仍会共享 actor。本接口没有统一 actor 调用参数。并发时使用独立服务进程和不同 `AGENT_NAME`，或改用 CLI 显式 `--actor`；本轮验收只覆盖跨客户端/独立进程接力。

## 在真实宿主做端到端验收

配置层可离线验证，宿主验收必须由你在本机实际客户端完成。先在一个**可丢弃的临时项目**中安装并配置，不要对真实项目执行下面的写入验收；A/B 会话分别用 `AGENT_NAME=acceptance-a` / `acceptance-b` 启动 MCP server。

### 1. 只读门禁

把以下提示交给宿主，要求真实工具调用，不接受仅复述文档或用 CLI 代替：

> 这是隔离验收项目。不要新增或修改记忆记录。先调用 `memory_now`，再调用 `memory_context`，参数 `query="host acceptance"`。展示两次真实 tool call 的工具名、参数和结果摘要；如果没有实际调用 MCP 工具，明确报告未通过并停止。

只有看到宿主界面/日志中的真实 tool call 后，才继续。`initialize` 返回的工作流提示和配置中的规则/Skill 都不能替代这个检查。

### 2. 一次性写入与接力

Agent A：

> 确认当前目录是可丢弃的验收项目。依次实际调用 `memory_task_start`（`id="tmp-host-relay"`，`title="虚构宿主验收"`，`goal="验证真实 MCP 接力"`）、`memory_remember`（`kind="note"`，`title="虚构验收记录"`，`body="仅用于一次性宿主验收"`，`source="disposable host acceptance"`）、`memory_handoff`（`task="tmp-host-relay"`，`summary="A 已写入虚构记录"`，`tried_failed=["无；虚构验收"]`，`next=["B 领取并恢复"]`，`revision` 使用建任务时返回的版本，`release="pending"`）。展示每次真实 tool call 和返回 id。

Agent B：

> 确认这是同一可丢弃验收项目。实际调用 `memory_task_claim`（`id="tmp-host-relay"`，`lease_minutes=30`，`resume=true`）。展示真实 tool call、返回的 `revision` 和 `handoff` 内容；若需要单独回看交接再调用 `memory_resume`（`task="tmp-host-relay"`）。若未看到 A 的虚构记录，报告失败，不要补写来伪造成功。

验收结束后可删除整个临时目录。通过某个宿主的一次验收也只覆盖该宿主、版本和配置表面，不能外推到矩阵中的其他客户端。
