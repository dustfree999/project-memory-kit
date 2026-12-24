# 跨 Agent 项目记忆协议

这套记忆的目标只有一个：**换一个 agent、换一个模型、换一个会话，工作能直接接上**，
不需要重新摸索项目、不需要用户再解释一遍。

记忆访问需要用户允许且项目/Agent 开关开启。用户要求本次不读记忆或访问暂停时，
跳过本协议中所有记忆读取、写入、任务租约和交接步骤，不直接打开记忆投影。
本机控制台运行 `python .agent-memory/memory.py dashboard`。只隔离新启动进程时设置
`PROJECT_MEMORY_MODE=off`。下面的记忆命令在子命令前加上当前宿主的 `--client` 参数，
`--actor` 单独标识任务负责人。收到暂停提示就结束记忆流程。

## 三层结构

| 层 | 位置 | 谁能改 | 作用 |
| --- | --- | --- | --- |
| 事实源 | `records/*.md` | 只能通过 CLI | 长期事实、决策、约束、经验、交接 |
| 审计源 | `events/YYYY-MM.jsonl` | 只追加 | 谁在什么时候写了什么 |
| 派生层 | `index.sqlite3`、`NOW.md`、`MEMORY.md`、`BOARD.md`、`HANDOFF.md`、`CURRENT.json` | 只能由 `memory.py index` 重建 | 快速检索与阅读 |

`records/` 是当前记录、`tasks/` 是任务源。SQLite 记录索引和阅读投影可重建，
但 `events/`、`archive/`、`versions/` 不能仅从 records 恢复，必须分别备份。
事件库查询在重建后不保证完整，原始 JSONL 是独立审计材料。

## 开工协议（记忆访问开启时）

用户要求本次无记忆、进程设置 `PROJECT_MEMORY_MODE=off` 或访问暂停时，跳过全部记忆读写、租约和交接。禁止通过管理页、投影或记录文件获取记忆。
下文命令在子命令前加上当前宿主的 `--client` 参数，例如 `python memory.py --client codex now`。`--actor` 单独标识任务负责人。

1. 独立问答跳过记忆读写、租约和交接。同一任务已有足够的上下文时直接继续，包括 Hook、CLI 或 MCP 已提供的内容。
2. 需要项目记忆时按任务选择一个入口。查看概览用 `python .agent-memory/memory.py --client codex now`。检索具体任务直接用 `python .agent-memory/memory.py --client codex context "任务描述" --brief --budget 2000`。
   同时需要两者时用 `now --context "任务描述" --brief --budget 2000`。需要指定作用域时用 `context "任务描述" --scope <scope> --budget 2000`。两个入口都会检查访问开关。收到暂停提示就结束记忆流程。若关键约束或交接被截断，按需扩大预算或定向检索。
3. 如果要多 agent 并行，先 `task-claim <id> --lease-minutes 30` 领租约。
4. `decision` / `constraint` 使用稳定 `--actor` 和 `--topic-key`。同一作用域、同一主题已有未结束结论时，必须通过 `--supersedes` 明确取代。
5. **记忆不是真相**：当前代码、测试输出、用户最新指令的优先级高于记忆。
   发现记忆过时时，用一条新记录 `supersede` 旧记录，而不是无视它。

## 收工协议（记忆访问开启时）

1. 有新结论 → `remember`，别只留在对话里。
2. 任务进度有变化时用 `task-update --revision <revision> --summary ... --next ...`，后续使用返回的新版本。
3. 转交用 `handoff --release pending --revision <revision>`，完成用 `--release done`。填入最近一次创建、领取或更新返回的版本。仅在交接时省略了 `--release` 且需要另行释放时使用 `task-release`。

```bash
python .agent-memory/memory.py --client codex --actor worker-a handoff   --task auth-refactor --revision 1 --release pending   --to claude   --summary "登录校验已改完，未跑测试"   --completed "重写 token 校验"   --tried-failed "用 middleware 注入失败：框架在路由前就解析了 body"   --next "补 tests/test_auth.py 并跑 pytest -q"   --open-question "refresh token 是否要一并迁移？"   --file src/auth.py --validation "pytest -q"
```

`--tried-failed` 是最有价值的一个字段：它让下一个 agent 不再走一遍死路。
任务关闭或取消时，关联交接自动退出默认检索；`resume <task-id>` 仍可回看。

## 记录类型

| kind | 用途 | 默认权重 |
| --- | --- | --- |
| `constraint` | 不能违反的边界（不提交密钥、不改公开 API） | 1.0 |
| `decision` | 已选方案 + 理由（为什么不用 X） | 0.8 |
| `lesson` | 踩坑后的可复用经验 | 0.7 |
| `handoff` | 任务断点 | 0.7 |
| `question` | 待决问题，用 `resolve` 答复后自动失效 | 0.65 |
| `fact` | 可核验的项目事实（端口、格式、版本） | 0.6 |
| `note` | 低价值备注，会被优先归档 | 0.3 |

## 排序与预算

检索分数 = `0.35 × 近因 + 0.35 × 重要性 + 0.30 × 关键词相关度`
近因按 14 天半衰期指数衰减。`context` 有硬字符预算（默认 6000，见
`config.json` 的 `context_budget`），不是 token 预算。NOW 默认 1400 字符，
不是 1.4KB。候选和展示另有条数限制：约束候选 50、约束子预算 40%（最少 400），
置顶从前 200 候选取至多 5、任务 6、问题 8、相关候选有查询 40/无查询 12。
预算不足可能截断或省略（极小剩余预算不添加提示）；置顶和约束均不保证出现。
MEMORY 索引最多 200 行/25KiB，截断不影响 `search`。

## 写入闸门

写入前有两道自动检查，不靠 agent 自觉：

1. **敏感信息**：私钥块、带凭据的连接串、常见平台令牌、明文口令赋值、JWT。
   由 `config.json` 的 `sensitive_policy` 决定处理方式：

   | 策略 | 行为 |
   | --- | --- |
   | `warn`（默认） | 照写，只在 stderr 提示一行 |
   | `ask` | 有终端就当场问；无终端返回退出码 3，agent 去问用户后加 `--allow-sensitive` |
   | `off` | 完全不检查 |

   remember/update/ask/resolve/handoff 共用策略；CLI 的 ask 策略非交互返回 3，
   经过用户确认才可用 `--allow-sensitive`。MCP 用 `allow_sensitive` 显式覆盖。
   任务字段也使用同一策略，但无覆盖开关：ask 命中须脱敏。warn 只提示，不是安全边界。
   正则不能发现所有隐私。文件虽在本地，hook/MCP/复制内容仍可能进入云模型。

2. **约束必须写出处**：`constraint` 优先进入上下文但受预算限制，没有 `--source`
   就无法判断该不该遵守、也无从推翻。
3. **完全重复**：同一作用域下标题+正文（忽略空白和标点）完全相同的活跃记录不会写第二遍，
   命令会告诉你已有记录的 id。

## 改一条记忆：update 还是 supersede

这两种更新看起来像，但后果完全不同，选错会让记忆失去可信度。

| 你要改的 | 用什么 | 为什么 |
| --- | --- | --- |
| 标签、作用域、重要性、置信度、置顶、过期时间、复核命令 | `update` | 不改变「这条记忆主张什么」 |
| 错别字、措辞、补充细节 | `update` | 旧版本自动存进 `versions/<id>/`，可回溯 |
| **结论本身**（端口从 8080 变 9090、方案从 A 改 B） | `remember --supersedes` | 原地改会让「当时相信什么」消失 |

```bash
# 改元数据：同一个 id，不产生新记录
python .agent-memory/memory.py update <id> --importance 0.9 --tag network --reason "补充标签"

# 改措辞：同一个 id，旧版本进 versions/
python .agent-memory/memory.py update <id> --body "新的表述" --reason "改措辞"

# 看历史版本
python .agent-memory/memory.py history <id>
```

`history` 只列标题/正文修改前的快照，不是 rollback。元数据修改仅记事件里的字段名
与原因，不保证恢复每一个旧值；工具不提供自动回滚。

已经 `superseded` 或 `forgotten` 的记录不能再 `update`——已经结束的结论
不该被续命，要重新表述就写新记录。

## 会过期的事实

两种机制，覆盖两类不同的失效：

- **文件哈希**（`--applies-to "src/**/*.py"`）：文件变了就提醒。适合「这条记忆讲的是这段代码」。
- **复核命令**（`--verify-cmd "grep -n 8080 src/config.py"`）：超过 `stale_after_days`（默认 90 天）
  没复核就提醒。适合「这条记忆讲的是外部事实」——价格区间、接口约定、第三方限制，
  哈希覆盖不到的东西。
- **置顶**（`--pinned`）：普通记录之前展示，仍受候选、条数和字符预算约束。

依赖文件变化或复核命令超期后，记录会退出有效检索和上下文，进入 `needs_review` 维护队列。
人工确认仍成立后运行 `verify-record <id>`，刷新哈希和复核时间并恢复有效。该命令不会运行 `verify_cmd`。

任务更新会检查 owner 和 revision。跨会话继续时用 `task-claim <id> --resume` 一次领取并读取交接，再使用返回的 revision 执行
`task-update --revision`。过期 owner 需要显式接管。`scope-add` 可以登记作用域并启用白名单，
`maintenance` 汇总待复核、主题冲突、匿名来源、过期租约和可归档项。

## 移除：永不物理删除

记忆是只增不删的——「当时为什么这么想」和「结论是什么」一样有价值。
所有「移除」都是**标记或搬迁**，文件永远留在磁盘上：

| 命令 | 做什么 | 还能查到吗 | 什么时候用 |
| --- | --- | --- | --- |
| `forget <id> --reason "..."` | 状态改 `forgotten`，文件保留 | 能（按 id） | 结论不再成立，但要留审计 |
| `gc --apply` | 搬进 `archive/` | 能（按 id），不再参与检索 | 被取代、过期、长期未动 |
| `remember --supersedes <旧id>` | 旧记录标 `superseded` | 能，且能看到谁取代了它 | 结论变了 |

**没有物理删除命令。** 这是刻意的：记忆目录往往会被提交进版本库，
一旦物理删除，历史就真的没了；而软删除在审计、复盘、追责上的价值远高于
省下的那点磁盘。

写错了怎么办：用 `update` 改（旧版本自动进 `versions/`），或者用
`supersede` 写一条更正。**不要手改 `records/` 下的文件**，那会破坏内容哈希。

**注意区分两种「不删」**：记忆记录的只增不删说的是这个工具；
项目自己的实验数据、结果文件、文档由项目规则管，那里的「只添加不删除」
往往是更硬的约束（比如科研项目的可复现性）。

## 防止记忆污染

- 只写可复述的事实。不确定的写 `--confidence low`，不要写成断言。
- 每条记录都有 `agent` 和 `source`，出了问题能追溯。
- 时间敏感的信息设置 `--expires-at`，过期后不再进入检索。
- 新记录用 `--supersedes <old-id>` 取代旧记录，旧记录保留但不再生效。
- `forget` 是软删除，文件留在磁盘上作为审计证据。
- 写入 `--applies-to "src/**/*.py"` 会记录这些文件的哈希；
  `verify` 会在文件变动后提示「这条记忆需要重新确认」。

## 命令速查

```bash
# 读
python .agent-memory/memory.py now
python .agent-memory/memory.py context "任务描述" [--scope backend]
python .agent-memory/memory.py search "关键词" [--kind decision] [--json]
python .agent-memory/memory.py get <id>
python .agent-memory/memory.py resume [task-id]

# 写
python .agent-memory/memory.py remember --kind decision --title "..." --body "..."
python .agent-memory/memory.py update <id> --body "..." --reason "..."
python .agent-memory/memory.py history <id>
python .agent-memory/memory.py supersede <old> <new>
python .agent-memory/memory.py forget <id> --reason "..."

# 待决问题
python .agent-memory/memory.py ask --title "..." --body "..."
python .agent-memory/memory.py resolve <id> --answer "..."

# 任务
python .agent-memory/memory.py task-start --id <id> --title "..." --goal "..."
python .agent-memory/memory.py task-claim <id> --lease-minutes 30
python .agent-memory/memory.py task-update <id> --summary "..." --next "..."
python .agent-memory/memory.py task-close <id> --outcome "..."
python .agent-memory/memory.py tasks

# 维护
python .agent-memory/memory.py index
python .agent-memory/memory.py verify
python .agent-memory/memory.py doctor
python .agent-memory/memory.py gc [--apply]
python .agent-memory/memory.py maintenance
python .agent-memory/memory.py scopes
python .agent-memory/memory.py scope-add backend --parent project --label "后端" --enforce
```

全局参数 `--actor <agent-id>` 和 `--project-root <path>` 放在子命令之前。

Windows 上也可以直接用根目录的 `agent-memory.cmd` 代替
`python .agent-memory/memory.py`（POSIX 用 `./agent-memory`）。

## 并发

两个 agent 同时写不会互相覆盖：写入走文件锁和原子替换，任务有租约与 revision 门禁。
租约过期后其他 agent 可以接管。`handoff --release pending` 会在保存交接后释放租约。工具不锁业务代码，也不阻止外部程序修改文件。
