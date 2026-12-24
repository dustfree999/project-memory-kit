# .agent-memory

跨 agent 的项目级共享记忆。仅 Python 3.10+ 标准库，不需要 pip、网络或外部模型。

运行 `python memory.py dashboard`，打开终端显示的本机地址。在「Agent 管理」中可暂停整个项目或某个身份。
仅本次启动时，可复制隔离命令。`PROJECT_MEMORY_MODE=off` 对收到该环境变量的 CLI、MCP 和 Hook 生效。
在桌面客户端创建新对话前先暂停对应身份，结束后再恢复。暂停期间跳过记忆读写、租约和交接。

```bash
python memory.py init
python memory.py --client codex now
python memory.py --client codex context "任务描述" --brief --budget 2000
python memory.py install --target "existing project"
```

开工时按需选择一条读取命令。用 `now` 查看概览，用 `context` 检索具体任务。将示例中的 `codex` 换成当前客户端的名称。

根 memory.py、agent-memory 与 agent-memory.cmd 按自身目录定位，不依赖当前工作目录。
MCP 可直接启动 `.agent-memory/mcp_server.py`；init/install 合并项目 `.mcp.json`
和 `.claude/settings.local.json`，冲突返回 manual，不覆盖已有服务/钩子/规则。
生成的是本机路径，不能提交；请检查报告、宿主信任与启用设置，必要时重启。

| 路径 | 性质 |
| --- | --- |
| records/*.md | 当前记录源 |
| tasks/*.json | 任务与协调租约，不锁业务代码 |
| events/*.jsonl | 独立审计日志；写入时可能修复损坏尾行 |
| archive/*.md | 独立归档，仍可按 id 读取 |
| versions/<id>/*.md | 标题/正文修改前快照；元数据仅事件审计，不是完整回滚 |
| index.sqlite3 | 可重建记录索引；重建不恢复完整事件查询 |
| NOW.md | 默认 1400 字符热卡片，不是 1.4KB |
| MEMORY.md | 最多 200 行/25KiB 的活跃记录索引 |
| BOARD.md / HANDOFF.md / CURRENT.json | 派生阅读视图 |
| PROTOCOL.md / POLICY.md | 使用协议与准入策略 |

预算按字符、不是 token。context 另有候选和展示条数限制，置顶/约束仍可能省略。
依赖文件变化或复核命令超期会把记录移到 `needs_review`，人工确认后运行 `verify-record <id>` 才恢复检索。
decision/constraint 使用稳定 `topic_key` 处理同主题冲突。任务更新有 owner、session 和 revision 门禁，跨会话先 claim。
`maintenance` 和控制台维护队列只汇总问题，不自动改写记忆。history 不提供 rollback。
记录索引可重建，但 events/archive/versions 不能从 records 恢复，须独立备份。
本地存储不等于离线模型：hook/MCP 内容可能进入云模型上下文。敏感信息正则不是安全保证。
warn 默认只提示；ask 策略可阻止写入，记录路径可在用户确认后显式 allow-sensitive；
任务没有覆盖开关，命中时须脱敏。没有 purge 或删除记忆内容命令。

install/init 在写入前检查全部工具、配置、规则与记忆目录，拒绝符号链接和 Windows
junction/reparse point（包括指向项目内的链接）。项目根须是已存在的实体目录，
用户输入路径及其祖先也不能含链接；不会先 resolve 再忽略输入中的重定向。
检查只针对当时的文件系统状态，不防恶意并发 TOCTOU，也不是安全隔离或跨文件事务。

install 只复制工具白名单，不带种子或来源记录。示例在 examples/（明确 FICTIONAL），
`python demo.py` 只操作仓库 .demo/，可幂等重跑，不访问真实项目。
