# project-memory-kit · AI 编程助手的本地项目记忆与任务交接

**简体中文** · [English — Project memory for AI coding agents](README.en.md)

[**打开在线演示 · 中文 / English**](https://dustfree999.github.io/project-memory-kit/)

在 Claude Code 里排查问题，想换 Codex 接着做？把已经验证的结论、试过但失败的方案和下一步写进项目记忆，新会话就能从交接记录继续。想让某个 Agent 跳过本项目的记忆，可以在新建会话前，先在本地控制台暂停它的记忆读写。

多个 Agent 通过 CLI、MCP 或会话钩子共享项目目录里的 Markdown 记录。SQLite 只存放可重建的索引。运行只需 Python 3.10+ 标准库。[查看客户端配置与支持范围](docs/CLIENTS.md)

[使用讨论](https://github.com/dustfree999/project-memory-kit/discussions) · [报告缺陷](https://github.com/dustfree999/project-memory-kit/issues/new/choose) · [贡献指南](docs/CONTRIBUTING.md) · [使用支持](SUPPORT.md)

> 状态：v0.1.0 源码（含本轮客户端适配与标准 Skill 入口）已公开于 GitHub `main` 分支，但尚无 tag 或 package。接口、文件布局和默认值仍可能变化。
>
> 本仓库不附带真实记忆。README、docs、`examples/` 和 demo 里的业务任务、文件名、决策及端口示例均为虚构，不是任何真实项目或个人的业务事实。[本地验收记录](docs/VALIDATION.md)单独记录实际执行的测试结果与未验证边界。
>
> 运行时记忆、本机 `config.json`、各客户端 MCP/Hook 配置、`.agent-memory/integrations/`、`.agent-memory/.kit-install.json` 和投影文件不提交，因此 clone 不会带上作者的本机绝对路径。这些内容由 `init` 在本机生成；生成配置后，还需要在客户端显式授权/启用 MCP 或钩子，写文件本身不等于宿主已加载。

## 让 Agent 一键安装

在目标项目中打开你的编程 Agent，复制下面这段话发送给它。Agent 会读取安装指南，选择当前客户端的配置，并运行项目级安装与检查。

```text
请阅读并执行下面的安装指南，把 Project Memory Kit 安装到当前项目。
根据你当前使用的 Agent 客户端选择配置，合并项目已有规则，
完成后运行安装检查，汇报结果和需要在客户端完成的接入步骤。
https://raw.githubusercontent.com/dustfree999/project-memory-kit/main/docs/INSTALL_AGENT.md
```

需要能联网读取指南和执行本地命令的 Agent，以及 Python 3.10+。指南通过仓库现有的 `install --target ... --clients ...` 安装器接入项目，MCP 授权和加载按客户端要求完成。[查看 Agent 安装指南](docs/INSTALL_AGENT.md)

## 它解决什么问题

换一个会话、换一个模型、换一个 agent，上下文就丢了。这个工具把“下一个 agent 不知道就会做错”的东西落盘：

- `fact`：可核验的项目事实
- `decision`：选型 + 理由，尤其是“为什么不选 X”
- `constraint`：不能违反的边界
- `lesson`：踩坑后的可复用经验
- `handoff`：任务断点，含“尝试过但失败”的路径

它刻意保持小：一个 Python CLI、一个 MCP server、一个可选的会话钩子，以及一个仅供本机访问的 HTML 控制台；没有托管服务、API key 或第三方运行时依赖。

运行 `python memory.py dashboard` 可查看项目记忆、任务和写入事件，并管理项目总开关与单个 Agent 的记忆权限。控制台只监听 `127.0.0.1`，每次启动生成独立随机令牌。

面板右上角可切换青枝、夜航、暖纸、石墨和琥珀终端五种风格；浏览器会记住当前选择。

新版还提供记忆维护机制：依赖文件变化或复核周期到期时，记录进入 `needs_review` 并退出普通检索；人工检查后才能恢复。`decision` / `constraint` 可用稳定 `topic_key` 检查同主题冲突；任务更新带 owner、会话与 revision 检查，关闭任务后旧交接退出默认上下文。`maintenance` 命令和面板汇总待复核、冲突、匿名来源、过期租约与可归档项，不会调用大模型自动改写记忆。

## 控制台截图

以下图片使用虚构测试项目生成，不包含真实项目记忆。

| 项目总览 | 访问控制 | 石墨 |
|---|---|---|
| [![项目总览](site/assets/screenshots/memory-workbench.png)](site/assets/screenshots/memory-workbench.png) | [![访问控制](site/assets/screenshots/access-controls.png)](site/assets/screenshots/access-controls.png) | [![石墨主题](site/assets/screenshots/graphite-workbench.png)](site/assets/screenshots/graphite-workbench.png) |

静态产品介绍页：[中文首页](https://dustfree999.github.io/project-memory-kit/) · [English page](https://dustfree999.github.io/project-memory-kit/index.en.html)

在桌面客户端新建对话前，先在「Agent 管理」暂停对应身份，对话结束后再恢复。期间该身份的所有窗口都会暂停后续记忆读写。命令行启动独立窗口时，可复制「仅这次启动不带记忆」生成的命令。`PROJECT_MEMORY_MODE=off` 对收到该环境变量的 CLI、MCP 和项目 Hook 生效。已注入的内容、宿主自带记忆和直接文件访问由客户端管理。

```bash
python memory.py dashboard
```

## 5 分钟快速开始

### 1. 跑一遍虚构 demo

```bash
git clone https://github.com/dustfree999/project-memory-kit.git project-memory-kit
cd project-memory-kit
python demo.py
```

demo 只在被忽略的 `.demo/` 目录里操作，读取 `examples/fictional.json` 的虚构数据，可以安全重跑。它不会写入真实记忆。

### 2. 初始化并写入第一条记忆

```bash
python memory.py init
python memory.py now
python memory.py remember --kind decision \
  --title "示例：先用关键词检索" \
  --body "这是虚构示例，不是真实项目结论。" \
  --source "README quickstart"
python memory.py context "第一次使用 project-memory-kit"
```

`init` 会生成：

- `.agent-memory/` 下的 `PROTOCOL.md`、`POLICY.md`、`README.md`、`config.json` 和空布局；
- 项目根的启动器 `memory.py`、`agent-memory`、`agent-memory.cmd`；
- 默认 `claude-code,generic`：`AGENTS.md`、`CLAUDE.md`、canonical `.agents/skills/project-memory/SKILL.md` 和 Claude 薄入口；不再默认生成所有客户端入口；
- `.mcp.json` 和 `.claude/settings.local.json` 的本机接线；
- `.agent-memory/.kit`、`.agent-memory/.kit-install.json`、索引和投影文件。

用 `--clients CSV` 显式选择其他 profile；`generic` 始终保留。`clients` 列 profile，`clients --client NAME` 只读预览，`--check` 只检查配置层，`--apply` 仅用于已安装 kit。完整矩阵见 [docs/CLIENTS.md](docs/CLIENTS.md)。

已存在的自定义文件会保留，并在输出 JSON 的 `manual` 里报告；冲突不会被静默覆盖。`now` 打印约 1400 字符的热卡片；`context` 按字符预算输出一段可直接塞进提示词的 Markdown。

> 如果根目录还没有 `memory.py` 启动器，先用 `python .agent-memory/memory.py init`；启动器生成后，`python memory.py ...` 即可从项目根使用。

### 3. 换一个 agent 接力

Agent A：

```bash
python memory.py --actor agent-a task-start --id demo-relay --title "虚构任务：接力演示" \
  --goal "演示两个 agent 如何交接" --next "先写一条决策"
python memory.py --actor agent-a remember --kind decision \
  --title "虚构决策：使用关键词检索" \
  --body "这是演示数据，不是真实结论。" --source "fictional demo"
python memory.py --actor agent-a handoff --task demo-relay --to agent-b \
  --summary "演示交接" --completed "写入一条虚构决策" \
  --tried-failed "尝试把整段对话塞进记忆，发现太吵" \
  --next "读取 context 并继续" --file README.md \
  --validation "python memory.py verify"
python memory.py --actor agent-a task-release demo-relay --state pending
```

Agent B：

```bash
python memory.py --actor agent-b task-claim demo-relay --lease-minutes 30
python memory.py --actor agent-b resume demo-relay
python memory.py --actor agent-b now
python memory.py --actor agent-b context "接手 demo-relay"
```

`task-start` 默认让创建者持有 60 分钟租约；A 不释放，B 的 `task-claim` 就会被拒绝。先 `task-release` 再领取，按顺序复制示例不会抢未过期的租约。`--actor` 是全局参数，必须放在子命令之前。`handoff` 里的 `--tried-failed` 是最有价值的字段：已完成的部分下一个 agent 看代码就知道，失败过的路径不看记录一定会重走。

## 安装到已有项目

`install` 是把自己复制到另一个**已存在**的目录，并在那里生成配置和入口文件。

```bash
python memory.py install --target /path/to/existing-project
```

然后在目标项目里：

```bash
cd /path/to/existing-project
python memory.py doctor
python memory.py now
```

安装边界：

- `install` 只复制八个工具白名单文件：`memory.py`、`clients.py`、`mcp_server.py`、`hook.py`、`dashboard.py`、`dashboard.html`、`dashboard.js`、`tests/test_memory.py`；文档、启动器和入口文件由脚手架生成。
- 如果目标 `.agent-memory/` 非空且没有本工具的 `.kit` 标记，`install` 会拒绝覆盖并提示人工迁移。先备份，再决定迁移方式。
- `records/`、`tasks/`、`config.json` 永远不会被覆盖；已有记忆会保留。
- 已存在的自定义生成文件（入口文件、协议文档、根启动器等）会保留，并列入输出的 `manual`；由上次安装管理且未改动的文件会更新。
- **八个工具文件会被覆盖**；升级旧项目前，先备份对这些文件的定制。
- 选中客户端的项目配置会尝试合并；已有不同服务/钩子或不能安全保留的 TOML/JSONC 会列入 `manual`，不会静默覆盖。
- 安装不会迁移或合并配置，也不会替你判断旧记忆是否仍然成立。装完先跑 `verify` 和 `doctor`。

**`install` 不会修改目标项目根的 `.gitignore`。** 仓库里的 `.gitignore` 只保护 kit 自身；安装到别的项目后，运行时数据（`records/`、`tasks/`、`events/`、`archive/`、`versions/`）、SQLite 索引和投影文件，以及各客户端本机配置、`.agent-memory/integrations/` snippets 和 `.agent-memory/.kit-install.json` 不会自动被忽略。参考 kit 根 `.gitignore` 在目标项目补充规则，并在提交前检查 `git status`。如果你明确想把自己的记忆提交进版本库，那是显式选择；本工具不宣称能阻止秘密被提交。

完整步骤、升级与回滚见 [docs/INSTALL.md](docs/INSTALL.md)。

## CLI、MCP、Hook 的边界

| 方式 | 怎么接 | 宿主实际加载什么 | 边界 |
| --- | --- | --- | --- |
| CLI | 直接运行 `python memory.py ...`（或 `.agent-memory/memory.py`） | 你自己运行命令时的输出 | 始终可用；不依赖宿主 |
| MCP | 默认只接 `claude-code,generic`；其他宿主用 `--clients` 或 `clients --client` 显式选择 | 宿主支持、信任并加载 MCP 时，模型可调用 tools；resources 由宿主决定 | 配置层可离线检查；文件存在、握手或 instructions 都不等于宿主加载/调用 |
| Hook | 仅 `claude-code` 尝试合并 `.claude/settings.local.json` 的 `SessionStart` | 宿主执行项目钩子时，把 `NOW.md` 注入上下文 | 当前 `kimi-code` 无已验证 hook；legacy Kimi 不自动接线；非 Claude 不套 JSON 信封 |
| 规则 / Skill | 生成 `AGENTS.md`、canonical Skill 和选中宿主的规则/薄入口 | 宿主按自己的规则决定是否发现、何时读取 | 只是工作流提示；不保证加载或模型自动调用，不再默认生成所有客户端入口 |

细节：

- [docs/CLIENTS.md](docs/CLIENTS.md)：完整客户端矩阵、官方来源、支持层级和本机端到端验收提示。
- [docs/CLI.md](docs/CLI.md)：全部命令、参数、退出码。
- [docs/MCP.md](docs/MCP.md)：15 个 MCP 工具、resources、客户端配置和加载边界。
- [docs/HOOKS.md](docs/HOOKS.md)：Claude Code 自动接线、legacy Kimi 分支和协议边界。
- [docs/CLIENT-HOST-VALIDATION.md](docs/CLIENT-HOST-VALIDATION.md)：Codex 原生连接、15 工具发现和程序直接 `memory_now`，以及 Claude Pending approval 的实测；模型自动选择与 A/B 模型接力未验证。

**MCP 工具表有 15 个工具，包含 `memory_task_release` 和记录级 `memory_update`，但没有 `memory_history`。** 需要看历史版本、`gc`、`export`、`events`、`install` 时，用 CLI。`initialize.instructions` 只是工作流提示，不是强制执行。

## update、supersede 与“永不物理删除”

| 你要做什么 | 用什么 | 结果 |
| --- | --- | --- |
| 改标签、作用域、重要性、置信度、置顶、过期时间、复核命令 | `update <id>` | 同一个 id；元数据变化只记审计事件，不产生版本快照 |
| 改错别字、措辞、补充细节 | `update <id> --body ... --reason ...` | 同一个 id；旧版本自动存进 `versions/<id>/` |
| 改结论本身（端口 8080 变 9090、方案 A 改 B） | `remember --supersedes <旧id>` 或 `supersede <旧id> <新id>` | 旧记录标记 `superseded`，仍可按 id 读取，并能看到谁取代了它 |
| 结论不再成立，但要留审计 | `forget <id> --reason ...` | 状态改为 `forgotten`，文件保留 |
| 让被取代/过期/长期未动的记录退出检索 | `gc`（先预览）或 `gc --apply` | 文件搬进 `archive/`；内容保留，按 id 仍可取，但不再参与检索 |
| 回答一个待决问题 | `resolve <问题id> --answer ...` | 新建一条 `decision`，并取代原问题 |

**没有物理删除命令。** 这是保留知识历史的设计选择：Git 已提交的历史不会因为删除工作区文件而消失，软删除、归档和 `versions/` 也不会擦除秘密。它们是审计证据，不是回收站；真正清除敏感内容需要重写版本历史、清理备份/远端并轮换凭据，见 [docs/SECURITY.md](docs/SECURITY.md)。

`history` 只列出标题/正文修改前的快照，不是回滚工具；元数据修改只记事件里的字段名和原因，不保证恢复每一个旧值。已经 `superseded` 或 `forgotten` 的记录不能再 `update`；要重新表述，就写一条新记录。

## 预算、并发、备份

- **预算按字符算，不按 token 算。** `context` 默认 6000 字符，`now` 默认 1400 字符，见 `config.json` 的 `context_budget` / `now_budget`。模型的分词器和 token 计数不同，不要把字符预算当成精确的 token 预算。超限时通常会写出截断标记；极小剩余预算可能直接省略。
- **置顶有上限。** `context` 最多放 5 条置顶记录，而且仍受总字符预算约束；它不是“无论多小预算都保证出现”。约束区最多占预算的 40%。
- **并发是单机协作，不是分布式系统。** 写入用 `.lock` 文件锁 + 原子替换；SQLite 只做索引，连接超时 15 秒。任务租约是协作约定：`task-start` 默认持有 60 分钟，`task-claim` 默认 30 分钟（1–1440 分钟），过期后别人可以接管。**租约不是业务锁**，也不是权限边界。MCP actor 只是协作身份，不是认证；默认身份可能随新进程变化，交接后先 release。需要跨重启恢复同一 owner 时显式设置稳定且各 agent 不同的 `AGENT_NAME`，不要让并发 agent 共用一个身份。
- **备份要复制整个 `.agent-memory/` 目录**，包括 `records/`、`tasks/`、`events/`、`versions/`、`archive/` 和 `config.json`；索引和投影文件可重建。`export` 只导出索引中的记录和任务，**不是全量备份**：不含审计日志、历史版本、归档文件和配置，而且包含本机绝对路径。备份、恢复、审计和归档的完整说明见 [docs/OPERATIONS.md](docs/OPERATIONS.md)。

## 安全

- 不要把密钥、令牌、密码、个人身份信息写进记忆。敏感信息扫描是尽力而为的正则，不是安全边界；默认策略 `warn` 只提示，仍然会写入。
- `ask` 策略下，有终端会当场询问；无终端（agent 调用）返回退出码 3，让 agent 去问用户。`remember`、`update`、`ask`、`resolve`、`handoff` 在用户确认后可加 `--allow-sensitive`；**任务字段使用同一策略但没有覆盖开关**，命中时必须脱敏。
- `off` 完全不检查，不建议。
- 记忆是本地明文文件，没有加密、认证或访问控制。放进 Git、备份或同步盘后，历史里可能长期保留。
- `context`、`NOW.md`、MCP 工具输出和钩子注入的内容都可能进入模型上下文，进而发送给模型提供商。是否外发、保留多久，取决于宿主和提供商。
- `init`/`install` 生成的各客户端本机配置、`.agent-memory/integrations/` snippets、`.agent-memory/.kit-install.json` 和 `CURRENT.json` 含本机绝对路径；不要提交，分享前先脱敏。

详见 [docs/SECURITY.md](docs/SECURITY.md)。

## 已知限制

| 限制 | 说明 |
| --- | --- |
| 关键词检索，不是向量检索 | 没有 embedding、语义相似度或同义词理解；中文按“整段 + 二元组”切分。 |
| 预算是字符，不是 token | 中文、英文、代码的 token 比例不同；预算只能近似控制成本。 |
| 置顶最多 5 条 | 且仍受总预算约束；不能靠置顶无限塞内容。 |
| 审计和版本需要单独备份 | `export` 不是全量备份；`events/`、`versions/`、`archive/` 不会自动进入导出。 |
| `verify` 不证明事实 | 它检查哈希、孤儿、悬空取代、过期引用、重复标题和过期租约，不判断结论真假。 |
| `verify-record` 不执行命令 | 它只刷新复核时间和文件哈希；`--verify-cmd` 要你自己运行并判断。 |
| `history` 不是回滚 | 只保存标题/正文修改前的快照；元数据修改只记事件，不保证恢复旧值。 |
| 模型上下文可能外发 | 钩子、MCP 和 `context` 的输出都可能进入第三方模型。 |
| 任务租约不是业务锁 | 它是 agent 之间的协作约定，不是事务、分布式锁或权限系统。 |
| MCP 不是 CLI 的全集 | 15 个工具，包含 `memory_task_release`、`memory_update`，但没有 `memory_history`，也没有 `gc`/`export`/`events`/`install`。 |
| 宿主适配只到配置层 | 官方格式和文件生成不证明宿主发现、加载或模型调用；manual profile 还需 GUI/原配置合并。 |
| 归档会搬文件 | `gc --apply` 后内容还在，但文件从 `records/` 移到 `archive/`，不再参与检索。 |
| 安装有覆盖边界 | 八个工具文件会覆盖；自定义生成文件保留并列入 `manual`；未标记的非空 `.agent-memory` 会被拒绝。 |
| demo 是虚构的 | 不要把 demo 里的决策、任务、端口当成真实业务事实。 |

完整清单见 [docs/LIMITATIONS.md](docs/LIMITATIONS.md)。

## 目录

| 路径 | 性质 | 说明 |
| --- | --- | --- |
| `.agent-memory/records/*.md` | 事实源 | 一条记忆一个 Markdown 文件，JSON front matter + 正文 |
| `.agent-memory/tasks/*.json` | 事实源 | 任务、负责人、租约 |
| `.agent-memory/events/*.jsonl` | 只追加 | 审计日志；`events` 命令读取 SQLite 镜像 |
| `.agent-memory/versions/` | 审计证据 | `update` 改标题/正文时的旧版本快照 |
| `.agent-memory/archive/` | 归档 | `gc --apply` 搬入；不再参与检索 |
| `.agent-memory/index.sqlite3` | 派生 | 可删除、可重建 |
| `.agent-memory/NOW.md` 等 | 派生 | 热卡片、索引、看板、交接、机器视图；勿手改 |
| `.agent-memory/.kit` | 标记 | 标识该目录由本工具管理 |
| `.agent-memory/.kit-install.json` | 本机清单 | 记录受管文件哈希与接线；不要提交 |
| `.agents/skills/project-memory/SKILL.md` | canonical Skill | 统一工作流；可发布，不代表宿主自动发现/调用 |
| `memory.py` / `agent-memory` / `agent-memory.cmd` | 启动器 | 由 `init`/`install` 生成，按自身目录定位项目 |
| 各客户端 MCP/Hook 配置 | 本机接线 | 按选中 profile 合并；含绝对路径，不要提交 |
| `.agent-memory/integrations/` | 本机片段 | manual MCP/规则片段；含绝对路径，不要提交 |
| `examples/fictional.json` | 静态 fixture | 明确标注 FICTIONAL 的演示数据 |
| `demo.py` | 演示 | 虚构数据，写入被忽略的 `.demo/` |
| `tools/check_release.py` | 发布检查 | 发布前预检；具体检查项以脚本为准 |
| `docs/` | 文档 | 安装、CLI、MCP、钩子、架构、运维、安全、限制、来源说明 |

## 文档

- [5 分钟快速开始](docs/QUICKSTART.md)
- [安装、升级与宿主接线](docs/INSTALL.md)
- [客户端适配矩阵与验收](docs/CLIENTS.md)
- [原生客户端发现验证](docs/CLIENT-HOST-VALIDATION.md)
- [CLI 参考](docs/CLI.md)
- [MCP server 与工具表](docs/MCP.md)
- [会话钩子](docs/HOOKS.md)
- [架构与数据模型](docs/ARCHITECTURE.md)
- [预算、并发、备份与运维](docs/OPERATIONS.md)
- [安全](docs/SECURITY.md)
- [行为准则](CODE_OF_CONDUCT.md)
- [使用支持](SUPPORT.md)
- [已知限制](docs/LIMITATIONS.md)
- [贡献指南](docs/CONTRIBUTING.md)
- [来源与许可证说明](docs/PROVENANCE.md)
- [English README](README.en.md)

## 贡献与许可证

只用 Python 标准库，不引入运行时第三方依赖；需要 Python 3.10+。开发与验证命令：

```bash
python -m unittest discover -s .agent-memory/tests -v
python tools/check_release.py
python demo.py
```

Pull Request 会自动在 Linux 和 Windows、Python 3.10 和 3.13 上运行测试及发布内容检查。

提交前请确认没有把 `records/`、`tasks/`、`events/`、`versions/`、`archive/`、`index.sqlite3`、`.demo/`、本机配置或密钥带进仓库。详见 [docs/CONTRIBUTING.md](docs/CONTRIBUTING.md)。

本项目使用 MIT 许可证，版权归 project-memory-kit contributors。见 [LICENSE](LICENSE)。
