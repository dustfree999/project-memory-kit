# 安装、升级与宿主接线

本文覆盖在 kit 仓库试用、安装到已有项目和升级旧项目。客户端路径与支持层级见 [CLIENTS.md](CLIENTS.md)。

让编程 Agent 执行安装时，可复制 README 中的「让 Agent 一键安装」提示。完整流程见 [Agent 安装指南](INSTALL_AGENT.md)。

## 前置条件

- Python 3.10 或更新版本，无第三方运行时依赖。
- 单机本地文件系统；多主机和网络文件系统不在支持范围。
- `install` 的目标项目根目录必须已经存在。

## 在 kit 仓库试用

```bash
git clone https://github.com/dustfree999/project-memory-kit.git project-memory-kit
cd project-memory-kit
python demo.py
python memory.py init
python memory.py now
```

如果根目录还没有 `memory.py` 启动器，先运行 `python .agent-memory/memory.py init`。`init` 会创建记忆布局、协议/策略文档、根启动器、`.agent-memory/.kit`、索引和投影，并生成选中客户端的配置与入口。

默认只选择 `claude-code,generic`：生成 `AGENTS.md`、canonical Skill `.agents/skills/project-memory/SKILL.md`、Claude 的 `CLAUDE.md` 与 `.claude/skills/.../SKILL.md` 薄入口，并尝试合并 `.mcp.json` 和 `.claude/settings.local.json`。不再默认生成 Gemini、Cursor、Trae、Cline、Copilot 等其他入口。

显式选择客户端：

```bash
python memory.py init --clients cursor,codex
python memory.py clients --client cursor
python memory.py clients --client cursor --check
python memory.py clients --client cursor --apply
```

显式 CSV 时始终保留 `generic`，其他入口只按名单生成。`clients --client` 是只读预览；`--check` 只检查配置层；`--apply` 仅适用于已安装 kit 的项目。三者都不验证真实宿主是否发现、加载或调用。

## 安装到已有项目

```bash
cd project-memory-kit
python memory.py install --target /path/to/existing-project --clients claude-code
```

`install` 依次检查目标、复制八个工具白名单文件，再执行与 `init` 相同的脚手架：

- `.agent-memory/memory.py`
- `.agent-memory/clients.py`
- `.agent-memory/mcp_server.py`
- `.agent-memory/hook.py`
- `.agent-memory/dashboard.py`
- `.agent-memory/dashboard.html`
- `.agent-memory/dashboard.js`
- `.agent-memory/tests/test_memory.py`

### 覆盖边界

- 目标 `.agent-memory/` 非空且没有本工具 `.kit` 标记时拒绝覆盖，要求先备份并人工迁移。
- `records/`、`tasks/`、`config.json` 永不覆盖。
- 自定义生成文件保留并列入 `manual`；上次安装管理且未改动的文件会更新。
- **八个工具文件会覆盖**，不做三方合并；升级前备份本地定制。
- 八个工具目标若是多链接普通文件，会先复制到同目录临时文件再替换目标目录项，避免原地截断硬链接所共享的外部文件；不会删除其他硬链接。既有符号链接/目录联接预检保持不变；不承诺抵御并发路径替换（TOCTOU）或提供跨文件事务。
- JSON 中其他 server 和键保留；不同的 `project-memory` 条目或未知结构进入 `manual`。
- 已有 TOML/JSONC 不能安全修改时保留原文件，改为生成 `.agent-memory/integrations/` 下的 manual snippet。

安装后在目标项目运行：

```bash
cd /path/to/existing-project
python memory.py doctor
python memory.py verify
python memory.py now
```

`doctor` 和 `verify` 不启动 MCP 客户端、不执行 hook，也不证明宿主加载。

## 配置安全与版本控制

- 所有写入都留在项目目录；完全不写客户端 home 配置。
- 不调整项目 trust、自动批准、sandbox、模型凭据，也不添加 `autoApprove`/`alwaysAllow`。
- 含本机绝对路径的 MCP 配置、`.claude/settings.local.json`、`.agent-memory/integrations/` snippets、`.agent-memory/.kit-install.json` 和 runtime 文件必须忽略，不发布。
- canonical Skill、薄入口和规则模板可以发布，但它们只是工作流提示，不是加载证明。
- `install` **不修改目标项目根 `.gitignore`**。参考 kit 根 `.gitignore`，在目标项目忽略记忆数据、索引、投影和上述本机文件，并在提交前检查 `git status`。

## 宿主接线

### CLI

任何能执行 shell 的 agent 都可直接运行：

```bash
python memory.py now
python memory.py context "接下来要做的事"
```

`generic` 始终可用；Aider 可用 `aider --read AGENTS.md`，不因此获得 MCP/Skills/Hook 能力。

### MCP

默认 Claude 配置使用根 `.mcp.json` 的 `mcpServers`。其他宿主的路径和 schema 不同：Codex 是 TOML，OpenCode V1/V2 互斥，旧 VS Code 使用 `servers`，legacy Kimi 需要显式 `--mcp-config-file`，Cline/Windsurf/Trae 只提供手动片段。不要复制一个 `.mcp.json` 给所有宿主，详见 [CLIENTS.md](CLIENTS.md) 和 [MCP.md](MCP.md)。

### Hook

只有 `claude-code` profile 会尝试合并项目 `.claude/settings.local.json` 的 `SessionStart`。共享 `.claude/settings.json` 已含 `hook.py` 或已有不同命令时报告 `manual`。旧 Kimi 仅保留 legacy 代码分支，不自动接线；当前 `kimi-code` 没有已验证的自动 hook。其他宿主不得直接套 Claude JSON 信封，见 [HOOKS.md](HOOKS.md)。

### 规则与技能

`AGENTS.md`、宿主规则和 Skill 只引用统一协议，不复制记忆。文件存在不等于宿主会读取，也不等于模型会自动调用。canonical 与同名薄入口可能被多宿主重复发现，出现重复时由用户按宿主设置选择，工具不改全局配置。

## 升级与回滚

1. 备份整个 `.agent-memory/`，至少包含 `records/`、`tasks/`、`events/`、`versions/`、`archive/`、`config.json`。
2. 备份八个工具文件、根启动器、入口和接线的本地定制。
3. 在项目副本试装，检查旧记录可 `get`/`search`，并解释所有 `manual` 项。
4. 正式安装后运行 `verify`、`doctor` 和项目测试。
5. 回滚时恢复整个备份及工具/入口/接线，再运行 `index`、`verify`、`doctor`；不要只回滚一个脚本而留下不兼容数据。

## 卸载与清理

没有自动卸载命令。备份后，按实际选择过的 profile 移除 `.agent-memory/`、根启动器、规则/Skill 薄入口、MCP server 条目和 Claude hook，并检查 Git 历史与备份。不要为清理单条记忆而物理删除记录；用 `forget`、`gc`、`supersede` 保留审计。

## 常见问题

- **“未标记且非空”**：先备份并人工迁移，不要伪造 `.kit`。
- **“工具白名单文件缺失”**：用包含八个白名单文件的完整 kit 安装。
- **配置进入 `manual`**：原文件已保留；使用生成的 snippet 人工合并，不要强行覆盖。
- **MCP/Hook 不生效**：检查宿主版本、实际配置路径、信任/授权和重启；配置文件本身不是验收证据。
- **真实宿主验收**：按 [CLIENTS.md](CLIENTS.md) 的只读门禁和一次性 A/B 接力提示，在可丢弃项目中检查真实 tool call。

## 示例声明

本文路径、任务和配置片段均为示意或虚构，不是任何真实项目的业务事实。
