# 5 分钟快速开始

目标：从 clone 到两个 agent 能接力，只走最短路径。所有示例数据都是虚构的。

## 前置条件

- Python 3.10 或更新版本。根启动器会检查版本。
- 不需要 `pip install`，没有第三方运行时依赖。
- Windows、macOS、Linux 都可以；并发和锁按单机本地文件系统设计。

## 路径 A：只跑虚构 demo

```bash
git clone <repository-url> project-memory-kit
cd project-memory-kit
python demo.py
```

demo 只在被忽略的 `.demo/` 目录里操作，读取 `examples/fictional.json` 的虚构数据，可以安全重跑。它不会碰真实记忆，也不代表任何真实项目。

## 路径 B：在 kit 仓库里直接试用

```bash
cd project-memory-kit
python memory.py init
python memory.py now
```

如果根目录还没有 `memory.py` 启动器，先用 `python .agent-memory/memory.py init`；生成后即可从项目根使用 `python memory.py ...`。

`init` 会：

- 创建 `.agent-memory/records/`、`tasks/`、`events/`、`archive/`、`versions/`；
- 创建 `.agent-memory/PROTOCOL.md`、`POLICY.md`、`README.md`、`config.json`（如果不存在）；
- 创建根启动器 `memory.py`、`agent-memory`、`agent-memory.cmd`；
- 在项目根创建 `AGENTS.md`、`CLAUDE.md`、`GEMINI.md`、`.cursor/rules/agent-memory.mdc`、`.trae/rules/agent-memory.md`、`.clinerules/agent-memory.md`、`.github/copilot-instructions.md`；
- 尝试合并 `.mcp.json` 和 `.claude/settings.local.json` 的本机接线；
- 创建 `.agent-memory/.kit`、`.agent-memory/.kit-install.json`、索引和投影文件。

已存在的自定义文件会保留，并在输出 JSON 的 `manual` 里报告；由上次安装管理且未改动的文件会更新。`now` 打印约 1400 字符的热卡片。此时还没有任何真实记忆，只有空布局和本机配置。

> 生成的是本机路径（尤其是 `.mcp.json`、`.claude/settings.local.json`、`.agent-memory/.kit-install.json` 和 `CURRENT.json`），kit 仓库的根 `.gitignore` 已排除。不要提交；`install` 到其它项目不会修改目标 `.gitignore`，见路径 C。

## 路径 C：安装到已有项目（推荐）

目标目录必须已经存在。

```bash
cd project-memory-kit
python memory.py install --target /path/to/existing-project
```

安装完成后，在目标项目里：

```bash
cd /path/to/existing-project
python memory.py doctor
python memory.py now
```

`install` 只复制四个工具白名单文件（`memory.py`、`mcp_server.py`、`hook.py`、`tests/test_memory.py`），然后调用与 `init` 相同的脚手架。它保留目标项目已有的 `records/`、`tasks/` 和 `config.json`；已存在的自定义生成文件会保留并列入 `manual`；四个工具文件会被覆盖。升级旧项目之前，先备份对这些文件的定制。

如果目标 `.agent-memory/` 非空且没有 `.kit` 标记，`install` 会拒绝覆盖并提示人工迁移。先备份，再决定迁移方式。

> **`install` 不会修改目标项目根的 `.gitignore`。** kit 仓库里的规则只保护 kit 自身；到目标项目后，按 kit 根 `.gitignore` 为运行时数据（`records/`、`tasks/`、`events/`、`archive/`、`versions/`）、SQLite 索引和投影文件，以及 `.mcp.json`、`.claude/settings.local.json`、`.agent-memory/.kit-install.json` 补充忽略规则，提交前检查 `git status`。如果你想版本化自己的记忆，那是显式选择；工具不保证秘密不会被提交。

## 写入第一条记忆

在已安装的项目里：

```bash
python memory.py remember --kind fact \
  --title "示例事实" \
  --body "这是虚构示例，不是真实项目事实。" \
  --source "docs/QUICKSTART.md"
```

输出会给出记录 id，例如 `fact-...`。然后：

```bash
python memory.py get <id>
python memory.py search "示例"
python memory.py context "继续快速开始"
```

`context` 的顺序是：

1. 约束（最多占预算 40%，候选最多 50）
2. 置顶记忆（最多 5 条）
3. 进行中的任务（最多 6 条）
4. 待决问题（最多 8 条）
5. 最近一条未结束任务的交接
6. 相关记忆（有查询词时最多 40 条，无查询词时 12 条）
7. 收尾要求

默认字符预算是 6000。预算不足时可能截断或省略，置顶也不例外；极小剩余预算可能直接省略而不加提示。

## 两个 agent 接力

Agent A 开始任务并写入结论：

```bash
python memory.py --actor agent-a task-start --id auth-refactor \
  --title "重构登录校验" --goal "替换旧 token 校验" \
  --next "先读 src/auth.py"
python memory.py --actor agent-a remember --kind decision \
  --title "登录校验放到中间件" \
  --body "理由：路由层会提前解析 body，中间件更合适。这是虚构示例。" \
  --source "src/auth.py:42"
```

Agent A 收工：

```bash
python memory.py --actor agent-a handoff --task auth-refactor --to agent-b \
  --summary "中间件方案已定，未写测试" \
  --completed "确定方案" \
  --tried-failed "在路由层注入失败：body 已被提前解析" \
  --next "补 tests/test_auth.py 并运行测试" \
  --file src/auth.py \
  --validation "python -m unittest discover -s tests -v"
python memory.py --actor agent-a task-release auth-refactor --state pending
```

Agent B 接手：

```bash
python memory.py --actor agent-b task-claim auth-refactor --lease-minutes 30
python memory.py --actor agent-b resume auth-refactor
python memory.py --actor agent-b now
python memory.py --actor agent-b context "接手 auth-refactor"
```

`task-start` 默认让创建者持有 60 分钟租约；A 不释放，B 的 `task-claim` 就会被拒绝。先 `task-release` 再领取，按顺序复制示例不会抢未过期的租约。`--actor` 是全局参数，必须放在子命令之前。`resume` 读取该任务最新的、未过期的交接正文；`context` 会把最近一条未结束任务的交接压缩后放进去。

## 接上宿主

CLI 不需要额外配置。要让 agent 自动使用记忆，按宿主能力选择：

- **MCP**：`init`/`install` 会尝试合并 `.mcp.json`；仍需要在客户端重启、批准/信任 server。详见 [MCP.md](MCP.md)。
- **Hook**：`init`/`install` 会尝试合并 `.claude/settings.local.json` 的 `SessionStart` 钩子；仍需要项目被信任、钩子被允许。详见 [HOOKS.md](HOOKS.md)。
- **入口文件**：`init` 生成的 `AGENTS.md`、`CLAUDE.md` 等只是提示文件；宿主是否读取、何时读取由宿主决定。

写配置文件不等于宿主已经加载。确认客户端支持、配置路径正确、项目被信任、服务/钩子被允许，并重启客户端。

## 常见问题

**`python` 找不到？** Windows 上可以试 `py -3`；把文档里的 `python` 换成你的解释器。

**`init` 装到了错误的位置？** 根启动器按自身目录定位；`init` 默认用 `.agent-memory/` 的父目录。要安装到另一个项目，用 `install --target`，不要手工复制四个文件。

**`install` 报“未标记且非空”？** 目标 `.agent-memory/` 已有文件但没有本工具的 `.kit` 标记。先备份，再人工迁移；不要伪造标记。

**`install` 报“工具白名单文件缺失”？** 运行 `install` 的 `.agent-memory/` 必须包含四个白名单文件；用完整的 kit 运行。

**`context` 被截断？** 这是设计行为。调大 `config.json` 的 `context_budget`，或缩小查询范围；不要把预算当成 token 精确值。

**搜索不到？** 检索是关键词匹配，不是向量检索。换更具体的词、加 `--scope`、检查记录是否过期或被取代。中文短词会保留整段，长中文会切二元组。

**写入被拒绝？** 可能是 `constraint` 没写 `--source`，或 `sensitive_policy=ask` 时检测到疑似敏感内容。记录命令在用户明确同意后可加 `--allow-sensitive`；任务命令没有这个开关，必须脱敏。

**`verify` 返回 1？** 说明发现了完整性问题或需要重新确认的记录。看输出里的 `kind`，再决定 `index`、`verify-record` 或修正记录。

## 清理

- 删除 `.demo/` 可以清掉 demo 状态，下次重跑会重新生成。
- 删除 `.agent-memory/index.sqlite3` 和投影文件不会丢事实；下次运行会重建。
- 不要用物理删除清理 `records/`。用 `forget`、`gc` 或 `supersede`，保留审计证据。
- 删除整个 `.agent-memory/` 前先备份；里面可能有 `events/`、`versions/` 和 `archive/`。
