# 架构与数据模型

## 设计契约

1. `records/*.md` 是唯一事实源。一条记忆一个文件，JSON front matter + 人可读的 Markdown 正文。
2. `tasks/*.json` 是任务事实源。
3. `events/*.jsonl` 是只追加的审计日志。它不会被回写，也不会被重新解析成状态。
4. `index.sqlite3` 是可重建的检索索引。删掉它不会丢事实。
5. `NOW.md`、`MEMORY.md`、`BOARD.md`、`HANDOFF.md`、`CURRENT.json` 是派生投影，永远不要手改。

只有 `records/` 和 `tasks/` 是事实。索引、投影、SQLite 里的 `events` 表都是可重建或可丢失的副本；审计日志文件需要自己备份。

## 目录布局

| 路径 | 性质 | 说明 |
| --- | --- | --- |
| `.agent-memory/records/<id>.md` | 事实源 | 记忆记录 |
| `.agent-memory/tasks/<id>.json` | 事实源 | 任务与租约 |
| `.agent-memory/events/YYYY-MM.jsonl` | 只追加 | 审计事件，一行一个 JSON |
| `.agent-memory/versions/<id>/` | 审计证据 | `update` 改标题/正文时的旧版本 |
| `.agent-memory/archive/<id>.md` | 归档 | `gc --apply` 搬入；不再参与检索 |
| `.agent-memory/index.sqlite3` | 派生 | 检索索引；可删除重建 |
| `.agent-memory/checkpoints/` | 临时断点 | `Stop` 钩子记录的未交接变更与 `handoff` 工作区摘要；可删除 |
| `.agent-memory/.lock` | 运行时 | 写入锁文件 |
| `.agent-memory/config.json` | 本机配置 | 预算、策略等 |
| `.agent-memory/NOW.md` | 派生 | 热卡片，默认 ≤1400 字符 |
| `.agent-memory/MEMORY.md` | 派生 | 活跃记录的一行索引，≤200 行 / 25KiB |
| `.agent-memory/BOARD.md` | 派生 | 任务看板 |
| `.agent-memory/HANDOFF.md` | 派生 | 交接记录，最新在前 |
| `.agent-memory/CURRENT.json` | 派生 | 给程序读的机器视图；含本机绝对路径 |

## 记录格式

front matter 是 **JSON**，不是 YAML，用 `---` 行分隔：

```markdown
---
{
  "id": "fact-20260101T000000-example1",
  "kind": "fact",
  "scope": "project",
  "title": "示例事实",
  "status": "active",
  "confidence": "medium",
  "importance": 0.6,
  "agent": "example-agent",
  "source": "fictional",
  "created_at": "2026-01-01T00:00:00+00:00",
  "updated_at": "2026-01-01T00:00:00+00:00",
  "tags": [],
  "applies_to": [],
  "file_hashes": {},
  "supersedes": [],
  "verify_cmd": "",
  "pinned": false,
  "topic_key": "",
  "client": "",
  "session_id": ""
}
---

这是虚构示例。请用 CLI 写入，不要手改。
```

实际写入还会包含 `content_hash` 等字段。字段说明：

| 字段 | 说明 |
| --- | --- |
| `id` | 安全文件名；默认由类型、UTC 时间和随机后缀组成 |
| `kind` | `fact`、`decision`、`constraint`、`lesson`、`handoff`、`question`、`note` |
| `scope` | 作用域，默认 `project`；支持 `backend/auth` 这类层级 |
| `title` / `body` | 标题和正文；正文只写结论 |
| `tags` | 规范化后的标签 |
| `status` | `active`、`needs_review`、`superseded`、`forgotten`、`archived` |
| `confidence` | `high`、`medium`、`low` |
| `importance` | 0–1；不填按类型默认值 |
| `agent` | 写入者；来自 `--actor` 或 `AGENT_NAME` |
| `source` | 出处；`constraint` 必填 |
| `created_at` / `updated_at` | ISO 8601 UTC |
| `expires_at` | 过期时间；过期后不进入检索 |
| `verified_at` / `verified_by` | 最近一次 `verify-record` |
| `applies_to` | 依赖文件的 glob 列表 |
| `file_hashes` | 依赖文件路径到 SHA-256 的映射；只存哈希，不存内容 |
| `supersedes` | 这条记录取代了哪些旧记录 |
| `superseded_by` | 这条记录被哪条新记录取代 |
| `task_id` | 关联任务 |
| `verify_cmd` | 可重新确认的命令；不会自动执行 |
| `pinned` | 是否置顶 |
| `topic_key` | 决策/约束的稳定主题键；用于发现同主题未结束结论冲突 |
| `client` / `session_id` | 客户端 profile 和会话来源；缺失时保持空值以兼容旧记录 |
| `content_hash` | 除自身外所有字段的 SHA-256；用于发现手工修改 |

`path` 只存在于 SQLite 索引里，不写进 Markdown。

### 类型与默认权重

| kind | 用途 | 默认重要性 |
| --- | --- | --- |
| `constraint` | 不能违反的边界 | 1.0 |
| `decision` | 已选方案 + 理由 | 0.8 |
| `lesson` | 可复用经验 | 0.7 |
| `handoff` | 任务断点 | 0.7 |
| `question` | 待决问题 | 0.65 |
| `fact` | 可核验事实 | 0.6 |
| `note` | 低价值备注，优先归档 | 0.3 |

### 状态

| 状态 | 含义 |
| --- | --- |
| `active` | 参与检索和上下文 |
| `needs_review` | 依赖文件变化或复核超期；从普通检索和有效上下文排除，等待人工复核 |
| `superseded` | 被新记录取代；仍可按 id 读取 |
| `forgotten` | 软删除；仍可按 id 读取 |
| `archived` | 可解析的预留状态；当前 `gc` 通过把文件搬到 `archive/` 实现归档，并不依赖写入这个状态 |

## 检索

检索是确定性的关键词匹配，不是向量检索。

### 分词

- 拉丁字母/数字按词切分；
- 中文连续片段：长度 ≤6 时保留整段；长度 >2 时同时输出相邻二元组；长度 2 时保留整段；
- 去重后最多 48 个查询词；
- 没有词干化、同义词、拼写纠错或语义相似度。

### 排序

字段权重：标题 3.0、标签 2.5、正文 1.0、来源 0.5、类型/作用域 1.0。

相关度使用 BM25 式 IDF 加权，并加原样短语命中加成（标题 +3.0，正文 +1.5），再乘覆盖率系数。最终分数：

```text
0.35 × 近因 + 0.35 × 重要性 + 0.30 × 相关度
```

- 近因按记录类型指数衰减：handoff/note 7 天、question 14 天、fact 30 天、lesson/decision 90 天、constraint 180 天；
- `scope` 命中时额外加 0.15；
- 没有查询词时退化为“重要性 + 近因”，并让 `constraint` 排最前；
- 默认排除过期和已取代记录；`search --include-expired` 可包含过期；
- `search --limit` 范围 1–500，默认 20。

这不是一个搜索引擎：数据量在几百到几千条时，确定性排序更容易调试、审计和迁移。规模更大时可以在 SQLite 之上加 embedding 索引，Markdown 事实层不用动。

## 上下文与预算

`context` 按“漏掉它的代价”排序，而不是单纯按分数：

1. 约束：最多占预算 40%，最多检索 50 条；
2. 置顶：最多 5 条，且仍受总预算约束；预算不足时可能被截断或省略；
3. 进行中的任务：最多 6 条；
4. 待决问题：最多 8 条；
5. 最近一条未结束任务、且未过期的交接；
6. 相关记忆：有查询词时最多 40 条，无查询词时 12 条；排除约束、交接和置顶；
7. 收尾要求。

默认字符预算 6000（`config.json` 的 `context_budget`），`--budget` 可覆盖。超限时通常会写出“预算已用尽”或截断标记；极小剩余预算可能直接省略而不加提示。

`NOW.md` 是更便宜的热卡片，默认 1400 字符（`now_budget`）：

| 区块 | 上限 |
| --- | --- |
| 活动任务 | 5 |
| 约束 | 6 |
| 待决问题 | 4 |
| 最近交接 | 1 |
| 近期决策 | 4 |
| 需要重新确认的记录 | 4 |

`MEMORY.md` 一行一条活跃记录，最多 200 行或 25KiB；被截掉的记录仍可用 `search` 找到。

## 写入、版本与取代

### update

适合改元数据（标签、作用域、重要性、置信度、置顶、过期时间、复核命令、来源）和改措辞。

- 保留同一个 id；
- 改 `title` 或 `body` 时，旧版本写入 `versions/<id>/<时间戳>-<reason>.md`；
- 只改元数据不产生版本快照，只记审计事件；
- 已 `superseded` 或 `forgotten` 的记录不能再 `update`；
- 敏感内容按 `sensitive_policy` 处理；用户明确确认后可加 `--allow-sensitive`。标题/正文改动会先通过检查，再写快照。

### supersede

结论本身变化时，写一条新记录并取代旧记录：

```bash
python .agent-memory/memory.py remember --kind decision \
  --title "新结论" --body "为什么变" --supersedes <旧id>
```

或：

```bash
python .agent-memory/memory.py supersede <旧id> <新id>
```

旧记录标记为 `superseded`，`superseded_by` 指向新记录；新记录的 `supersedes` 包含旧 id。旧记录的正文保留，仍可按 id 读取。

### 永不物理删除

| 操作 | 结果 |
| --- | --- |
| `forget` | 状态 `forgotten`，文件保留 |
| `gc --apply` | 文件搬到 `archive/`，内容保留 |
| `supersede` | 旧记录标记 `superseded`，内容保留 |

没有物理删除命令。手动删除 `records/` 文件会破坏审计链和内容哈希；不要这样做。

### versions 的边界

- 只对 `update` 改标题/正文生成快照；
- `supersede`、`forget`、`gc` 不生成 `versions/` 快照；
- `versions/` 不在 `export` 里，必须单独备份；
- `history` 只列出文件名，不打印内容；它是快照列表，不是回滚工具。元数据修改只记事件里的字段名和原因，不保证恢复每一个旧值。

## 过期检测

两种机制覆盖两类失效：

| 机制 | 写法 | 触发 |
| --- | --- | --- |
| 文件哈希 | `--applies-to "src/**/*.py"` | 写入时已记录的文件被删除或内容变化；写入后新出现的匹配文件不会被自动发现 |
| 复核命令 | `--verify-cmd "grep -n 8080 src/config.py"` | 超过 `stale_after_days`（默认 90 天）没人工复核时转入 `needs_review` |

依赖文件变化或复核超期后，记录进入 `needs_review`，不再进入普通检索或有效上下文。`verify-record` 只在人工判断后刷新 `verified_at` 和文件哈希并恢复 `active`；**它不会执行 `verify_cmd`**。命令要你自己运行，结论要你自己判断。

`decision` 和 `constraint` 可用稳定 `topic_key` 标识主题。同一作用域和主题出现多条未结束结论时，`verify` 报 `conflicting_topic`；后续结论写入需要用 `--supersedes` 取代旧结论。缺少主题键和 `unknown-agent` 会产生维护警告，不自动猜测主题或历史写入者。

可用 `scope-add` 在配置中登记作用域并启用白名单检查。未启用时，原有自由作用域行为不变。

## 任务与租约

任务存在 `tasks/<id>.json`，字段包括标题、目标、状态、owner、`lease_until`、摘要、下一步、阻塞原因、创建/更新时间、revision，以及作用域、client 和 session 来源。

- `task-start`：新建任务，默认持有 60 分钟租约；
- `task-claim`：默认 30 分钟，范围 1–1440；
- 只有“持有未过期租约且 owner 是别人”才会拒绝领取；
- 仅有 owner 没有租约，不阻止别人接管；
- 租约过期后可以被接管；
- `task-update` 检查 owner；调用方可传 `--revision` 启用并发版本检查；
- 有 session 来源的任务从新会话继续时，先 `task-claim` 再以返回 revision 更新；过期租约的其他 owner 先 claim，或显式 `--takeover`；
- 任务完成或取消后，关联 handoff 归档并退出默认上下文；显式 `resume <task-id>` 仍可读取；
- `task-release` 已有 owner 时只有当前 owner 能调用；没有 owner 时任何 agent 都可以释放；
- 任务字段（id、标题、目标、owner、摘要、下一步、阻塞原因）也经过敏感策略检查，但**没有 `--allow-sensitive` 覆盖开关**；`ask` 命中时必须脱敏；
- 租约是 agent 之间的协作约定，不是事务、分布式锁或权限系统。

## 并发与持久化

- 写入使用 `.lock` 文件锁。Windows 使用 `msvcrt.locking` 非阻塞尝试，遇到锁冲突从 2 毫秒开始退避，每次最多等待 25 毫秒，总等待期限为 10 秒。POSIX 使用 `fcntl.flock`。
- 文件写入用临时文件 + `os.replace`，Windows 上对 `PermissionError` 做短退避重试；
- SQLite 连接超时 15 秒，索引只是派生数据；
- 冷启动时如果 schema 版本落后或文件数/索引数不一致，会加锁重建；
- 批量写入可以用 `batch()` 暂缓投影重建，最后统一刷新；
- 设计目标是单机本地文件系统。多主机共享、网络文件系统、分布式事务不是支持范围。

## 审计

- 每次写入会同时插入 SQLite `events` 表，并追加到 `events/YYYY-MM.jsonl`；
- JSONL 是只追加的持久审计文件；每次追加前会切掉断电造成的半行；
- `events` 命令读取 SQLite 镜像，不自动从 JSONL 重建历史；
- 删除索引后，旧审计事件可能不在 `events` 命令里；备份 `events/` 才能保留完整历史；
- `export` 不包含审计事件。

## 备份要点

完整备份 = 复制整个 `.agent-memory/`：

- 必须：`records/`、`tasks/`、`events/`、`versions/`、`archive/`、`config.json`；
- 可选：`index.sqlite3`、`NOW.md`、`MEMORY.md`、`BOARD.md`、`HANDOFF.md`、`CURRENT.json`（可重建）；
- 复制前暂停写入，或至少确认没有 agent 正在写；
- 恢复后运行 `index`、`verify`、`doctor`；
- 定期做一次恢复演练。

`export` 只导出索引中的记录和任务，不是全量备份。详见 [OPERATIONS.md](OPERATIONS.md)。

## 示例声明

本文的 id、任务、文件、决策和端口都是虚构示例，不是任何真实项目的业务事实。
