# 预算、并发、备份与运维

本文是运维视角的完整说明。设计细节见 [ARCHITECTURE.md](ARCHITECTURE.md)，命令参数见 [CLI.md](CLI.md)。

## 每日流程

```bash
# 开工
python .agent-memory/memory.py now
python .agent-memory/memory.py context "今天要做的事"

# 干活；有结论就落盘
python .agent-memory/memory.py remember --kind decision --title "..." --body "..." --source "..."

# 多 agent 并行时领任务
python .agent-memory/memory.py task-claim <id> --lease-minutes 30

# 收工
python .agent-memory/memory.py handoff --task <id> --summary "..." \
  --tried-failed "..." --next "..."
```

`handoff` 不是可选项。换一个会话就没有上文了；`tried_failed` 能防止下一个 agent 重走死路。

## 预算

### 字符，不是 token

所有预算都按 **Unicode 字符数**计算，不是 token：

- `context` 默认 6000 字符；
- `NOW.md` 默认 1400 字符；
- `MEMORY.md` 最多 200 行或 25KiB；
- 约束区最多占 `context` 预算的 40%；
- 置顶最多 5 条；
- `context` 的相关记忆：有查询词 40 条，无查询词 12 条；
- `NOW.md` 的区块上限见 [ARCHITECTURE.md](ARCHITECTURE.md)。

中文一个字在 UTF-8 里通常是 3 字节，但 token 比例又不同。**不要用字符预算推算精确成本。** 它只是一个可预测、可调试的上限。

### 配置

`config.json` 常用键：

```json
{
  "schema": 3,
  "context_budget": 6000,
  "now_budget": 1400,
  "archive_after_days": 90,
  "sensitive_policy": "warn",
  "agents": {},
  "scope_registry": {
    "enforced": false,
    "default": "project",
    "scopes": {"project": {"label": "项目全局", "parent": ""}}
  }
}
```

- `context_budget` / `now_budget`：默认预算；
- `stale_after_days`：带 `verify_cmd` 的记录多久没复核就提醒，默认 90；
- `scope_registry`：登记作用域；只有 `enforced` 为 `true` 时才拒绝未登记作用域；
- `sensitive_policy`：`warn`、`ask`、`off`；记录命令在用户确认后可加 `--allow-sensitive`，任务字段使用同一策略但没有覆盖开关；
- `archive_after_days` 是保留的配置项；`gc` 的实际天数由 `--days` 控制，默认 90。

### 调预算的原则

- 预算太小：约束和交接被截断，agent 会重新摸索；
- 预算太大：每次会话成本上升，注意力被低价值记录占据；
- 先保证约束、任务、最近交接能放下，再增加相关记忆；
- 置顶只放“最容易踩的那条坑”，不要把所有重要记录都置顶；
- 用 `context --budget N` 做一次性试验，稳定后再改 `config.json`。

### 截断

`context` 和 `NOW.md` 超限时通常会写出截断标记；预算不足时可能截断或省略任何一类（置顶和约束也不例外），极小剩余预算可能直接省略而不加提示。看到标记时：

1. 缩小查询范围或 `--scope`；
2. 清理低价值 `note`；
3. 用 `gc` 归档过期/被取代的记录；
4. 再考虑调大预算。

## 并发

### 单机写入

- 写入用 `.lock` 文件锁串行化；Windows 用 `msvcrt`，POSIX 用 `fcntl`；
- 文件用临时文件 + 原子替换；Windows 上对杀毒软件/索引服务造成的 `PermissionError` 做短退避重试；
- SQLite 连接超时 15 秒；索引可重建；
- 冷启动时如果索引和文件数不一致，会加锁重建；
- 批量写入可以暂缓投影重建，最后统一刷新。

这些机制保护的是**同一台机器上的多个进程**。它们不是分布式锁，也不保证网络文件系统上的正确性。

### 任务租约

| 操作 | 默认 | 说明 |
| --- | --- | --- |
| `task-start` | 60 分钟 | 新建任务并持有租约 |
| `task-claim` | 30 分钟 | 范围 1–1440 分钟 |
| `task-release` | — | 已有 owner 时只有当前 owner 能释放；清除 owner 和租约 |
| `task-close` | — | 标记 `done`，写入结果 |

规则：

- 只有“持有未过期租约且 owner 是别人”才会拒绝领取；
- 仅有 owner 没有租约，不阻止别人接管；
- 租约过期后可以被接管；
- `task-update` 检查 owner；传入已读取的 `revision` 可防止并发覆盖；
- 有 session 来源的任务从新会话继续时，先 `task-claim`，再用领取后返回的 revision 更新；
- 租约过期后的其他 owner 先领取，或明确使用 `--takeover`；
- 任务字段使用同一敏感策略，但没有 `--allow-sensitive` 覆盖开关；`ask` 命中时必须脱敏；
- 租约是协作约定，**不是业务锁**，不是事务，不是权限系统；
- 时钟偏差、复制目录、网络文件系统、手改 JSON 都可能破坏假设；
- 不要把租约当成“同一时刻绝对只有一个 agent 能改业务数据”的保证。

### 多 agent 建议

- 每个 agent 用不同的 `--actor` 或 `AGENT_NAME`，审计日志才能区分；
- 开工先 `now` + `context`，再决定是否 `task-claim`；
- 长任务定期 `task-update`，让别人知道进展；
- 收工必须 `handoff`；
- 不要同时让多个 agent 对同一个 `records/` 文件做手工编辑。

## 备份

### 什么必须备份

完整备份是复制整个 `.agent-memory/`：

| 路径 | 必须 | 原因 |
| --- | --- | --- |
| `records/` | 是 | 唯一事实源 |
| `tasks/` | 是 | 任务与租约 |
| `events/` | 是 | 只追加审计日志；`export` 不含 |
| `versions/` | 是 | `update` 的历史快照；`export` 不含 |
| `archive/` | 是 | `gc` 搬走的记录；`export` 不含 |
| `config.json` | 是 | 预算、策略等本机配置 |
| `index.sqlite3` | 否 | 可从 `records/` 重建 |
| `NOW.md` / `MEMORY.md` / `BOARD.md` / `HANDOFF.md` / `CURRENT.json` | 否 | 派生投影，可重建 |

### 怎么做

1. 暂停所有 agent 写入，或至少确认没有正在进行的写操作。
2. 复制整个 `.agent-memory/` 到备份位置。
3. 如果使用文件系统快照，确认快照包含上述目录。
4. 记录备份时间和对应的代码版本/配置。
5. 定期在副本上做恢复演练。

示例（POSIX）：

```bash
cp -a .agent-memory /path/to/backup/agent-memory-$(date +%Y%m%d)
```

Windows 可以用文件资源管理器、`robocopy` 或你的备份工具；确保包含隐藏文件 `.lock` 和 `config.json`。

### 恢复

1. 停止所有 agent。
2. 把备份的 `.agent-memory/` 放回项目根目录。
3. 删除可选的 `index.sqlite3` 和投影文件，让工具重建；或保留它们。
4. 运行：

```bash
python .agent-memory/memory.py index
python .agent-memory/memory.py verify
python .agent-memory/memory.py doctor
```

5. 检查 `verify` 的 `problems`，再让 agent 继续。

### `export` 不是全量备份

`export` 输出：

- 索引中的记录（`records`）；
- 任务（`tasks`）；
- `schema`、`exported_at`、`project_root`。

它不包含：

- `events/` 审计日志；
- `versions/` 历史版本；
- `archive/` 归档记录；
- `config.json`；
- 投影文件。

而且 `project_root` 是本机绝对路径。`export` 适合迁移“当前活跃事实”，不适合灾难恢复。分享 `export` 前先脱敏。

### 审计日志的备份

`events/*.jsonl` 是只追加的审计源。`events` 命令读取 SQLite 镜像；删除索引后，旧事件不会自动从 JSONL 重建。因此：

- 备份必须包含 `events/`；
- 不要把 `events/` 当成可丢弃的缓存；
- 需要长期审计时，定期把 `events/` 复制到独立位置；
- 追加时会切掉断电造成的半行，这是有意的修复，不是完整恢复。

### versions 的备份

`versions/<id>/` 只在 `update` 改标题/正文时生成。它不包含：

- `supersede` 的旧版本快照；
- `forget` 的旧版本快照；
- `gc` 搬走的文件（在 `archive/`）。

需要完整历史时，`versions/` 和 `archive/` 都要备份。`history` 只列出标题/正文修改前的快照，不是回滚工具；元数据修改只记事件里的字段名和原因，不保证恢复每一个旧值。

## 归档

```bash
python .agent-memory/memory.py gc
python .agent-memory/memory.py gc --apply --days 90
```

预览只输出 `archivable`，不移动文件；`--apply` 才移动并输出 `archived`。

归档对象：

- `superseded`；
- `forgotten`；
- 已过期；
- 超过 `--days` 天没动过的 `note`。

活跃的 `constraint` 和 `decision` 不会因为年龄被自动归档。被取代/删除/过期的约束和决策仍可能被归档。

归档后：

- 文件在 `archive/`，内容保留；
- `get <id>` 仍可取；
- 不再参与 `search` / `context`；
- 不在 `export` 里；
- 恢复时把文件移回 `records/` 并运行 `index`。

## 升级

### 升级前

1. 备份整个 `.agent-memory/`。
2. 记录你对八个工具文件（`memory.py`、`clients.py`、`mcp_server.py`、`hook.py`、`dashboard.py`、`dashboard.html`、`dashboard.js`、`tests/test_memory.py`）、根启动器、入口文件和选中客户端配置的本地定制。
3. 在副本上先试装。

### 升级

```bash
cd project-memory-kit
python memory.py install --target /path/to/existing-project
```

`install` 只复制八个工具白名单文件，然后执行脚手架。如果目标 `.agent-memory/` 非空且没有 `.kit` 标记，会拒绝覆盖并要求人工迁移。

边界：

- `records/`、`tasks/`、`config.json` 保留；
- 已存在的自定义生成文件（入口文件、协议文档、根启动器）保留并列入 `manual`；
- 由上次安装管理且未改动的生成文件会更新；
- 八个工具文件会被覆盖；
- 选中客户端的项目配置尝试合并，冲突或不能安全保留的 TOML/JSONC 列入 `manual`。

装完：

```bash
cd /path/to/existing-project
python memory.py verify
python memory.py doctor
python -m unittest discover -s .agent-memory/tests -v
```

如果旧索引 schema 落后，工具会在启动时迁移/重建；`verify` 会报告哈希不匹配、孤儿、悬空取代等问题。不要为了“让 verify 变绿”而直接 `index` 接受手工修改；先确认修改是否可信。

### 回滚

- 恢复备份的整个 `.agent-memory/`；
- 恢复你备份的工具/文档/启动器/接线定制；
- 运行 `index`、`verify`、`doctor`；
- 不要只回滚 `memory.py` 而留下新 schema 的数据；索引可重建，但 `records/` 的 front matter 字段要兼容。

## 故障排查

### `verify` 返回 1

看 `problems` 里的 `kind`：

| kind | 含义 | 处理 |
| --- | --- | --- |
| `index_orphan` | 索引有、文件缺失 | 恢复文件，或确认后 `index` |
| `unindexed` | 文件有、索引没有 | 运行 `index` |
| `unparseable` | front matter 无法解析 | 从备份恢复；不要手改 |
| `hash_mismatch` | 文件被 CLI 之外修改 | 确认修改可信后 `index`；否则恢复 |
| `stale_reference` | 依赖文件变了 | 重新确认，必要时 `verify-record` 或写新记录 |
| `dangling_supersede` | 取代目标不存在 | 恢复目标或修正记录 |
| `expired_active` | 过期但仍活跃 | `gc` 归档，或更新过期时间 |
| `needs_review` | 依赖文件变化或复核周期到期 | 人工检查；确认后 `verify-record`，该命令不会执行 `verify_cmd` |
| `conflicting_topic` | 同作用域同主题键有多条未结束的决策/约束 | 人工检查后以 `remember --supersedes` 建立新结论 |
| `duplicate_title` | 同作用域同名活跃记录 | 人工确认是否矛盾，必要时 `supersede` |
| `missing_topic_key` | 决策/约束缺少稳定主题键 | 确认主题后使用 `update --topic-key` |
| `unknown_agent` | 写入来源身份未知 | 保留来源警告，不猜测历史写入者 |
| `unregistered_scope` | 启用白名单后仍有未登记作用域 | 登记作用域或人工调整归属 |
| `expired_lease` | 任务租约过期 | 重新 `task-claim` 或 `task-release` |

### SQLite 锁

- 等待正在写的 agent 完成；
- 确认没有多个进程长时间持有 `.lock`；
- 不要在网络文件系统上运行；
- 不要手工删除 `.lock` 来“解锁”；它是锁文件，不是锁本身；
- 如果索引损坏，停写后删除 `index.sqlite3`，再运行 `index`。

### 编码问题

Windows 上如果中文乱码：

- 确认终端是 UTF-8；
- 设置 `PYTHONIOENCODING=utf-8`；
- MCP 配置里也设置 `PYTHONIOENCODING=utf-8`；
- 工具会尝试重配 stdout/stderr，但宿主环境仍可能覆盖。

### 钩子/ MCP 不生效

见 [HOOKS.md](HOOKS.md) 和 [MCP.md](MCP.md)。先确认宿主支持、配置路径、信任/授权、重启，再怀疑代码。

### 安装到旧项目后记忆还在吗

`install` 不覆盖 `records/`、`tasks/`、`config.json`；自定义生成文件会保留并列入 `manual`。但它会覆盖八个工具文件（`memory.py`、`clients.py`、`mcp_server.py`、`hook.py`、`dashboard.py`、`dashboard.html`、`dashboard.js`、`tests/test_memory.py`），未标记的非空 `.agent-memory/` 会被拒绝。升级前备份；装完 `verify`。如果你手工改过 `records/` 文件，`verify` 会报哈希不匹配。

### 误删了文件

- 从备份恢复；
- 如果只是索引丢了，运行 `index`；
- 如果 `records/` 文件丢了，索引无法恢复正文；`archive/` 或 `versions/` 可能有副本；
- 没有物理删除命令，但手工删除不受保护。

## 示例声明

本文的命令、路径、任务和输出都是示意或虚构，不是任何真实项目的业务事实。
