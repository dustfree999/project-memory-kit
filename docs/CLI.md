# CLI 参考

`memory.py` 是入口。项目根的 `memory.py` 启动器会转发到 `.agent-memory/memory.py`，按自身目录定位项目，不依赖当前工作目录。所有命令都只用 Python 标准库。

## 调用方式

在项目根目录，推荐使用根启动器：

```bash
python memory.py <command> [options]
```

根启动器由 `init` / `install` 生成；也可以直接用 `.agent-memory/memory.py`：

```bash
python .agent-memory/memory.py <command> [options]
```

或者进入 `.agent-memory/`：

```bash
cd .agent-memory
python memory.py <command> [options]
```

POSIX 下还有 `./agent-memory`，Windows 下还有 `agent-memory.cmd`，它们都按自身目录定位项目。

> 下文示例多用 `python .agent-memory/memory.py`，它在任何安装形态下都有效；根启动器生成后，可以用 `python memory.py` 替代。

`memory.py` 根据自身位置推断项目根目录：如果文件在 `.agent-memory/` 里，项目根就是它的父目录。`--project-root` 可以显式指定一个**已经安装好**的项目的根目录，主要用于自动化和测试；它不是安装命令。

全局参数必须放在子命令之前：

| 参数 | 默认值 | 说明 |
| --- | --- | --- |
| `--project-root PATH` | 从脚本位置推断 | 指定项目根目录 |
| `--actor NAME` | 环境变量 `AGENT_NAME`，否则 `unknown-agent` | 写入时记录是谁调用的 |
| `--client NAME` | 自动识别或空 | 匹配记忆访问规则的客户端身份，与任务租约 actor 分开 |

所有记忆子命令都应显式传入当前宿主对应的 `--client`，例如 `python memory.py --client codex now`。`--actor` 是写入者/租约身份；没有明确 `--actor` 时，CLI 在同时获得 client 和 session id 的情况下会派生可追踪的会话身份。

### `dashboard`

```bash
python memory.py dashboard
```

启动本机项目记忆控制台，浏览记忆记录、活动任务和最近写入事件，并管理项目总开关及每个 Agent 的访问规则。服务只监听 `127.0.0.1`，每次启动生成独立令牌。直接双击 `dashboard.html` 只会显示启动提示，须通过该命令加载数据及访问控制。

访问开关同样可用于新启动的单个进程：

```powershell
$oldMemoryMode = [Environment]::GetEnvironmentVariable("PROJECT_MEMORY_MODE", "Process")
$env:PROJECT_MEMORY_MODE = "off"
try { codex } finally { $env:PROJECT_MEMORY_MODE = $oldMemoryMode }
```

macOS/Linux 可运行 `PROJECT_MEMORY_MODE=off codex`。单次开关作用于收到该环境变量的进程，包含它启动的记忆服务。Codex 的新配置通过 `env_vars = ["PROJECT_MEMORY_MODE"]` 传递该变量。控制台也需要从正常终端启动。

在复用后台进程的桌面应用中，新建对话前先在「Agent 管理」暂停该身份，结束对话后再恢复。暂停期间，该身份的所有窗口都暂停后续记忆读写。项目总开关关闭时，控制台仍可查看记录和恢复访问。已注入的内容、宿主自带记忆和直接文件访问由客户端管理。

自定义身份可使用 `python memory.py --client research-agent now` 或设置 `PROJECT_MEMORY_CLIENT=research-agent`。名称须与管理页中的规则匹配。看不到宿主身份时，可在新建对话前关闭项目总开关。

CLI 会在打开记忆库前检查项目开关。MCP 暂停时会隐藏 tools/resources，并拒绝缓存工具列表后的直接请求。Hook 会在读取热卡片前检查开关。`--client` 负责匹配管理规则，`--actor` 继续标识任务租约和记录写入者。

示例：

```bash
python .agent-memory/memory.py --actor claude remember \
  --kind fact --title "示例" --body "虚构内容"
```

## 命令总览

| 分组 | 命令 |
| --- | --- |
| 安装与检查 | `init`、`install`、`clients`、`dashboard`、`doctor`、`verify`、`index`、`maintenance` |
| 读取 | `now`、`context`、`resume`、`search`、`get`、`list`、`tasks` |
| 写入记忆 | `remember`、`update`、`history`、`supersede`、`forget`、`ask`、`resolve`、`verify-record` |
| 任务与交接 | `task-start`、`task-update`、`task-claim`、`task-release`、`task-close`、`handoff` |
| 维护 | `maintenance`、`scopes`、`scope-add`、`gc`、`export`、`events` |

## 安装与检查

### `init`

```bash
python memory.py init
```

为当前项目生成记忆布局、`config.json`、协议/策略文档、根启动器和选中客户端的规则/Skill/配置。它还会创建 `.agent-memory/.kit`、`.agent-memory/.kit-install.json`、索引和投影文件。

`--clients CSV` 缺省为 `claude-code,generic`。显式 CSV 时始终保留 `generic`，只生成名单中的其他入口，不再默认铺满所有客户端。默认 Claude 接线尝试合并 `.mcp.json` 和 `.claude/settings.local.json`；其他路径/schema 见 [CLIENTS.md](CLIENTS.md)。

已存在的自定义文件会保留并列入 `manual`；由上次安装管理且未改动的文件会更新。输出 JSON 包含 `memory_home`、`created`、`skipped_existing`、`manual`、`wiring`、`host_activation`、`next`。生成配置不等于宿主已经加载。

### `install --target PATH`

```bash
python memory.py install --target /path/to/existing-project
```

目标目录必须已经存在。如果目标 `.agent-memory/` 非空且没有本工具的 `.kit` 标记，`install` 会拒绝覆盖并提示人工迁移。

`install --clients CSV` 的默认值和选择规则与 `init` 相同。它只复制八个工具白名单文件，然后执行与 `init` 相同的脚手架。

边界：

- 不覆盖 `records/`、`tasks/`、`config.json`。
- 已存在的自定义生成文件（入口文件、协议文档、根启动器等）保留，并列入 `manual`；由上次安装管理且未改动的文件会更新。
- 八个工具文件会被覆盖。
- 选中客户端的项目配置会尝试合并；冲突或不能安全修改的 TOML/JSONC 列入 `manual`，原文件保留。
- 输出 JSON，包含 `copied`、`target`、`memory_home`、`created`、`skipped_existing`、`manual`、`wiring`、`host_activation`、`next`。

### `clients`

```bash
python memory.py clients
python memory.py clients --client cursor
python memory.py clients --client cursor --check
python memory.py clients --client cursor --apply
```

- 不带参数：列出 profile、规则/技能目录、MCP schema、支持层级、manual 理由和官方来源。
- `--client NAME`：只读预览所选 profile 与通用入口，不写文件、不创建记忆库。
- `--check`：只读检查配置是否符合计划、是否存在冲突/manual；不证明宿主发现、连接或模型调用。
- `--apply`：仅对已 `init`/`install` 的项目写适配配置和本机清单，不改记忆记录或索引。
- `--apply` 与 `--check` 互斥，并且都要求 `--client`。
- 完全不写客户端 home，不调整 trust/自动批准；完整 profile 矩阵见 [CLIENTS.md](CLIENTS.md)。

### `doctor`

```bash
python .agent-memory/memory.py doctor
```

报告 Python/SQLite 版本、编码、记录和任务数量、`NOW.md` 字符数、预算、入口文件是否存在/是否被定制，并附带一次 `verify` 结果。它**不会**启动 MCP 客户端、执行钩子或验证宿主接线；这些需要你在宿主里实际测试。

### `verify`

```bash
python .agent-memory/memory.py verify
```

检查存储可能“悄悄出错”的情况：

- 索引里有、Markdown 文件缺失；
- 文件存在、索引里没有；
- front matter 无法解析；
- 内容哈希不匹配（文件被 CLI 之外修改）；
- 活跃记录中已记录哈希的依赖文件缺失/变动；
- `superseded_by` 指向不存在的记录；
- 已过期但仍活跃；
- 依赖变更或复核超期而进入 `needs_review`；
- 同一作用域下重复的活跃标题（交接和笔记除外）；
- 同一作用域和 `topic_key` 下存在多条未结束的决策/约束；
- 决策/约束缺少 `topic_key`，或写入者为 `unknown-agent`；
- 启用作用域白名单后仍有未登记作用域；
- `in_progress` 任务的租约已过期。

输出 JSON，包含 `ok`、`records`、`tasks`、`problems`。有问题时退出码为 1。**`verify` 只检查一致性，不证明记忆内容为真。**

### `index`

```bash
python .agent-memory/memory.py index
```

从 `records/*.md` 重建 SQLite 索引和投影文件。重建时会重新计算内容哈希；这等于“接受当前文件状态”，所以手工改过的文件在 `index` 后不再报哈希不匹配。不要用它掩盖未经确认的修改。

## 读取

### `now [--context QUERY] [--budget N]`

```bash
python .agent-memory/memory.py now
```

每次复核记录后刷新并打印 `NOW.md` 热卡片。默认上限 1400 字符，见 `config.json` 的 `now_budget`。内容包括活动任务、约束、待决问题、最近交接、近期决策和需要重新确认的记录。复核引起状态变化时同步更新其余投影。

只需任务上下文时直接运行 `python .agent-memory/memory.py --client codex context "任务描述" --budget 2000`。按宿主替换 `codex`。上下文不足时再扩大预算或定向检索。

若项目协议要求先看概览再检索任务，用一条命令完成两步，两段输出共用一次复核和任务列表。

```bash
python .agent-memory/memory.py --client codex now --context "接手登录重构" --budget 2000
```

`--budget` 仅设置后半段任务上下文的字符上限。概览仍使用 `now_budget`。

### `context [query]`

```bash
python .agent-memory/memory.py context "接手登录重构"
python .agent-memory/memory.py context --scope backend/auth --budget 4000
```

生成有硬字符预算的上下文。默认 6000 字符，见 `context_budget`；`--budget` 覆盖本次调用。`--brief` 去重并按全文预算截断，默认取项目预算与 2000 字符中的较小值。`--scope` 限定作用域；`--json` 输出 `{"context": "..."}`。

顺序和上限：

- 约束：最多占预算 40%，最多检索 50 条；
- 置顶：最多 5 条；
- 进行中的任务：最多 6 条；
- 待决问题：最多 8 条；
- 最近一条未结束任务的交接；
- 相关记忆：有查询词时最多 40 条，无查询词时 12 条；
- 收尾要求。

超限时通常会写出截断标记；极小剩余预算可能直接省略而不加提示。预算按字符算，不是 token。

### `resume [task-id]`

```bash
python .agent-memory/memory.py resume
python .agent-memory/memory.py resume auth-refactor
```

打印最近一条交接正文。带任务 id 时只看该任务；不带时看全局最新。没有交接时退出码为 1。

### `search [query]`

```bash
python .agent-memory/memory.py search "token 校验"
python .agent-memory/memory.py search --kind decision --scope backend --limit 10
python .agent-memory/memory.py search "登录" --explain
```

按“相关度 + 重要性 + 近因”排序。`--kind` 可重复；`--limit` 范围 1–500，默认 20；`--include-expired` 包含已过期记录；`--explain` 显示分数拆解；`--json` 输出完整字段和 `_why`。

检索是关键词匹配，不是向量/语义检索。中文短词保留整段，长中文切二元组；没有同义词和词干处理。

### `get <id>`

```bash
python .agent-memory/memory.py get decision-...
```

打印一条记录的 Markdown 全文。`--json` 输出字段 JSON。归档到 `archive/` 的记录仍可按 id 取到。

### `list`

```bash
python .agent-memory/memory.py list --kind constraint
python .agent-memory/memory.py list --scope backend --limit 50 --json
```

按类型/作用域列出活跃记录。`--kind` 可重复；`--limit` 默认 100。

### `tasks`

```bash
python .agent-memory/memory.py tasks
```

以 JSON 列出所有任务。

## 写入记忆

### `remember`

```bash
python .agent-memory/memory.py remember \
  --kind decision \
  --title "登录校验放到中间件" \
  --body "理由：路由层会提前解析 body。这是虚构示例。" \
  --source "src/auth.py:42" \
  --tag auth --tag middleware \
  --confidence high \
  --importance 0.8
```

必填：`--kind`、`--title`、`--body`。

| 参数 | 说明 |
| --- | --- |
| `--kind {fact,decision,constraint,lesson,handoff,question,note}` | 记录类型 |
| `--title TEXT` | 标题 |
| `--body TEXT` | 正文；只写结论，不要贴整段对话 |
| `--scope SCOPE` | 默认 `project`；允许字母、数字、`.`、`_`、`/`、`-`，不允许 `..` |
| `--tag TAG` | 可重复；会被规范化为 slug |
| `--source TEXT` | 出处；`constraint` 必填 |
| `--confidence {high,medium,low}` | 默认 `medium` |
| `--importance FLOAT` | 建议 0–1；不填按类型默认值（`update` 会夹紧到 0–1） |
| `--expires-at ISO8601` | 过期时间；过期后不再进入检索 |
| `--applies-to GLOB` | 可重复；记录匹配文件的哈希，用于过期检测 |
| `--supersedes ID` | 可重复；旧记录必须存在 |
| `--task-id ID` | 关联任务 |
| `--id ID` | 自定义记录 id；必须是安全文件名 |
| `--verify-cmd CMD` | 一条可重新确认的命令；不会自动执行 |
| `--pinned` | 置顶；`context` 最多放 5 条 |
| `--topic-key KEY` | 决策/约束的稳定主题标识；同主题后续结论应显式 `--supersedes` |
| `--allow-sensitive` | 用户明确同意后，允许写入疑似敏感内容 |
| `--json` | 输出完整记录 JSON |

类型默认重要性：`constraint` 1.0、`decision` 0.8、`lesson` 0.7、`handoff` 0.7、`question` 0.65、`fact` 0.6、`note` 0.3。

写入闸门：

- 完全相同的标题+正文（忽略空白和标点）在同类型、同作用域下不会重复写入；命令会告诉你已有 id。
- `constraint` 必须写 `--source`。
- 敏感信息按 `config.json` 的 `sensitive_policy` 处理：`warn` 照写并提示，`ask` 有终端时询问、无终端返回 3，`off` 不检查。

### `update <id>`

```bash
python .agent-memory/memory.py update decision-... \
  --importance 0.9 --tag auth --reason "补充标签"
python .agent-memory/memory.py update decision-... \
  --body "新的措辞" --reason "改措辞"
```

原地修改，保留同一个 id。适合改元数据（标签、作用域、重要性、置信度、置顶、过期时间、复核命令、来源）和改措辞。

- 改 `--title` 或 `--body` 时，旧版本写入 `versions/<id>/`。
- 只改元数据不产生版本快照，只记审计事件。
- 已 `superseded` 或 `forgotten` 的记录不能 `update`；写新记录。
- `--pinned` / `--no-pinned` 切换置顶；`--expires-at ""` 或 `--expires-at null` 清除过期时间。
- 敏感信息按 `sensitive_policy` 处理；用户明确确认后可加 `--allow-sensitive`。标题/正文改动会先通过检查，再写快照。

### `history <id>`

```bash
python .agent-memory/memory.py history decision-...
```

列出 `versions/<id>/` 里的历史版本文件名，最新在前。没有版本时打印“没有历史版本”。**`history` 不是回滚工具**：它只保存标题/正文修改前的快照；元数据修改只记事件里的字段名和原因，不保证恢复每一个旧值。

### `supersede <old-id> <new-id>`

```bash
python .agent-memory/memory.py supersede decision-old decision-new
```

把旧记录标记为 `superseded`，并让新记录记住它取代了谁。两条记录都必须存在。结论变化优先用这个，而不是原地改 `update`。

### `forget <id> --reason TEXT`

```bash
python .agent-memory/memory.py forget fact-... --reason "结论已不成立"
```

软删除：状态改为 `forgotten`，文件保留。仍可按 id 读取；不再进入检索。没有物理删除命令。

### `ask` 与 `resolve`

```bash
python .agent-memory/memory.py ask \
  --title "refresh token 是否要一并迁移？" \
  --body "这是虚构示例。" --source "handoff"

python .agent-memory/memory.py resolve question-... \
  --answer "先迁移 access token，refresh token 下一阶段处理。" \
  --title "分阶段迁移 token"
```

`ask` 写入 `question`；`resolve` 新建一条 `decision` 并取代问题。问题本身保留为来由。两者都接受 `--allow-sensitive`，仅在用户明确确认后使用。

### `verify-record <id>`

```bash
python .agent-memory/memory.py verify-record fact-...
```

刷新 `verified_at`/`verified_by`，并重新记录依赖文件的哈希。**它不会执行 `--verify-cmd`。** 你要自己运行命令、判断结论是否仍成立，再调用它。

## 记忆主题与作用域

### `topic-key`

`decision` 和 `constraint` 可通过 `--topic-key` 声明稳定主题键。`verify` 会检查同一作用域和主题键下的冲突；写入同主题的新结论时，应使用 `--supersedes` 明确替代旧记录。匿名的 `unknown-agent` 不能创建决策或约束。缺少主题键会产生维护警告，旧记录仍可读取。

```bash
python memory.py --client codex remember --kind decision \
  --title "虚构决策" --body "虚构结论与理由" --source "示例来源" \
  --topic-key "auth.token.validation"
```

### `scopes` 和 `scope-add`

`scopes` 列出项目的作用域登记表。`scope-add` 新增或调整一个作用域，可选择启用白名单验证。未启用时保留现有自由作用域行为。

```bash
python memory.py --client codex scopes
python memory.py --client codex scope-add backend --parent project --label "后端" --enforce
```

## 任务与交接

### `task-start`

```bash
python .agent-memory/memory.py task-start --id auth-refactor \
  --title "重构登录校验" --goal "替换旧 token 校验" \
  --next "先读 src/auth.py"
```

新建任务并持有默认 60 分钟租约。任务 id 必须是安全文件名。任务字段（id、标题、目标、owner、摘要、下一步、阻塞原因）也使用同一敏感策略，但**没有 `--allow-sensitive` 开关**；`ask` 命中时必须脱敏。

### `task-update <id>`

```bash
python .agent-memory/memory.py task-update auth-refactor \
  --summary "中间件方案已定" --next "补测试" --state in_progress
```

可更新 `--summary`、`--next`、`--state`、`--blocker`。状态可选 `pending`、`active`、`in_progress`、`blocked`、`done`、`cancelled`。
更新会检查任务 owner；传入先前读取到的 `--revision` 可拒绝并发覆盖。任务有会话标识且当前调用来自新会话时，先运行 `task-claim`，再用返回 revision 更新。租约过期后的其他 owner 必须先 claim，或显式使用 `--takeover`。

### `task-claim <id>`

```bash
python .agent-memory/memory.py task-claim auth-refactor --lease-minutes 30
```

原子领取租约。`--lease-minutes` 范围 1–1440，默认 30。只有“持有未过期租约且 owner 是别人”才会拒绝；仅有 owner 没有租约不阻止接管。租约是协作约定，不是业务锁。

### `task-release <id>`

```bash
python .agent-memory/memory.py task-release auth-refactor --state pending
```

只有已有 owner 时，才只允许当前 owner 释放；没有 owner 时任何 agent 都可以释放。清除 owner 和租约；状态可选 `pending`、`active`、`done`、`cancelled`。

### `task-close <id> --outcome TEXT`

```bash
python .agent-memory/memory.py task-close auth-refactor --outcome "已完成并验证"
```

把任务状态设为 `done`，并把结果写进 `summary`。

### `handoff`

```bash
python .agent-memory/memory.py handoff \
  --task auth-refactor \
  --to claude \
  --summary "中间件方案已定，未写测试" \
  --completed "确定方案" \
  --tried-failed "在路由层注入失败：body 已被提前解析" \
  --next "补 tests/test_auth.py 并运行测试" \
  --blocker "没有阻塞" \
  --file src/auth.py \
  --validation "python -m unittest discover -s tests -v" \
  --open-question "refresh token 是否一起迁移？" \
  --source "handoff"
```

必填：`--task`、`--summary`。其余字段可重复。`--tried-failed` 是最有价值的字段；`--open-question` 防止疑问跟着交接一起烂掉。`handoff` 接受 `--allow-sensitive`，仅在用户明确确认后使用。

收工或转交时可附加 `--release {pending,active,done,cancelled}` 与 `--revision INT`，在同一次加锁调用中校验任务状态、owner、session 与版本后写入交接并释放租约。若任务文件写入失败，已提交的交接仍保留，重试时通过指纹去重避免产生重复记录。

任务进入 `done` 或 `cancelled` 后，关联 handoff 会归档并离开默认上下文；显式 `resume <task-id>` 仍可回看。

## 维护

### `maintenance`

```bash
python memory.py --client codex maintenance
```

汇总 `verify` 问题和警告、`needs_review` 数量、过期租约、未知写入者、作用域分布和可归档记录。该命令只报告，不自动改写记录或调用模型。

### `gc`

```bash
python .agent-memory/memory.py gc
python .agent-memory/memory.py gc --apply --days 90
```

预览/执行归档。默认只预览，输出 `archivable`；`--apply` 真正移动文件并输出 `archived`。归档对象：被取代、被删除、已过期、以及超过 `--days` 天没动过的 `note`。活跃的 `constraint` 和 `decision` 不会因为年龄被自动归档。

归档后内容仍在 `archive/`，`get <id>` 仍可取，但不再进入检索，也不在 `export` 里。恢复时把文件移回 `records/` 并运行 `index`。

### `export`

```bash
python .agent-memory/memory.py export --output backup.json
python .agent-memory/memory.py export
```

导出索引中的记录和任务为 JSON。**不是全量备份**：不含 `events/`、`versions/`、`archive/`、`config.json` 和投影文件；包含本机绝对路径。完整备份请复制整个 `.agent-memory/`。

### `events`

```bash
python .agent-memory/memory.py events --limit 40
python .agent-memory/memory.py events --limit 100 --json
```

查看审计事件。它读取 SQLite 的 `events` 表；`events/*.jsonl` 是只追加的持久审计文件。删除索引后，`events` 命令不会自动从 JSONL 重建历史；要保留审计，请备份 `events/`。

## 退出码

| 退出码 | 含义 |
| --- | --- |
| 0 | 成功 |
| 1 | `verify` 发现问题，或 `resume` 没有找到交接 |
| 2 | 可处理的错误：记录不存在、参数值非法、权限不足、文件已存在、I/O 错误；argparse 用法错误也是 2 |
| 3 | 检测到疑似敏感内容且未确认：`ask` 策略下无终端/用户拒绝；任务命令没有覆盖开关，命中直接返回 3 |

MCP server 不沿用这些退出码：工具错误会变成 `isError: true` 的结果，进程继续服务。

## 与 MCP 的差距

MCP 暴露 15 个工具，包含 `memory_task_release` 和记录级 `memory_update`，但没有 `memory_history`，也没有 `gc`、`export`、`events`、`install`。需要这些操作时用 CLI。`memory_task_release` 的 `id` 必填，`state` 可选 `pending`/`active`/`done`/`cancelled`，默认 `pending`。详见 [MCP.md](MCP.md)。

## 示例声明

本文所有任务、文件名、决策、端口和命令输出均为虚构示例，不是任何真实项目的业务事实。

## 精简开工与接手

`python memory.py --client codex now --context "任务描述" --brief` 返回合并后的概览和检索结果。指定作用域时用 `python memory.py --client codex context "任务描述" --scope backend --brief`。精简模式默认取项目预算与 2000 字符中的较小值，`--budget` 可指定全文上限。需要完整内容时省略 `--brief` 或按编号 `get`。

`python memory.py --client codex --actor worker-b task-claim <id> --resume` 在领取时返回新的 `revision` 和 `handoff` 正文。没有有效交接时该字段为 `null`。历史交接可用 `resume <id>` 回看。
