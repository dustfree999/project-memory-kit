# 已知限制

这份清单是刻意的，不是待办事项的借口。使用前请确认这些边界符合你的场景。

## 1. 关键词检索，不是向量检索

- 没有 embedding、语义相似度、同义词、词干化、拼写纠错或跨语言检索。
- 中文按“短片段整段 + 长片段二元组”切分；英文按词切分。
- 排序是启发式分数：近因、重要性、关键词相关度、作用域加成。
- 数据量大、查询模糊或需要“意思相近”时，命中率会下降。

应对：用具体词、`--scope`、`--kind`；把关键结论写成明确标题；规模更大时在 SQLite 之上加 embedding 索引，但 Markdown 事实层不变。

## 2. 预算是字符，不是 token

- `context` 默认 6000 字符，`NOW.md` 默认 1400 字符。
- 中文、英文、代码的 token 比例不同；字符预算只能近似控制模型成本。
- 约束区最多占 40%，置顶最多 5 条；这些上限也会影响实际内容。

应对：用 `--budget` 试验；不要把字符数当成 token 数；重要内容放在约束/交接/置顶，而不是依赖长尾相关记忆。

## 3. 置顶有上限

- `context` 最多放 5 条置顶记录。
- 置顶仍受总字符预算约束；在极小预算下不保证出现。
- `NOW.md` 不包含置顶区。

应对：只置顶“最容易踩的那条坑”；不要把置顶当收藏夹。

## 4. 审计和版本需要单独备份

- `events/*.jsonl` 是只追加审计日志；`events` 命令读取 SQLite 镜像，删除索引后不会自动从 JSONL 重建历史。
- `versions/` 只在 `update` 改标题/正文时生成；`supersede`、`forget`、`gc` 不生成版本快照。
- `history` 只列标题/正文快照，不是回滚工具；元数据修改只记事件，不保证恢复旧值。
- `archive/` 里的记录不在索引和 `export` 里。

应对：完整备份复制整个 `.agent-memory/`，包括 `events/`、`versions/`、`archive/`、`config.json`。

## 5. `export` 不是全量备份

- `export` 只包含索引中的记录和任务。
- 不含 `events/`、`versions/`、`archive/`、`config.json`、投影文件。
- 包含 `project_root` 本机绝对路径。

应对：灾难恢复用目录备份；`export` 只用于迁移当前活跃事实。分享前脱敏。

## 6. `verify` 不证明事实

- 它检查索引/文件一致性、内容哈希、孤儿、悬空取代、过期引用、重复标题、过期租约。
- 它不判断一条决策是否仍然正确，也不判断来源是否可信。
- `verify` 通过只说明存储没有明显不一致。

应对：把记忆当线索，不当指令；当前代码、测试输出、用户最新指令优先。

## 7. `verify-record` 不执行命令

- 它只刷新 `verified_at`/`verified_by` 和依赖文件哈希。
- `--verify-cmd` 只是记录，不会被自动运行。
- 你不运行命令就调用 `verify-record`，等于谎报复核。

应对：自己运行 `verify_cmd`，确认结论后，再调用 `verify-record`。

## 8. 模型上下文可能外发

- `context`、`NOW.md`、MCP 输出、钩子注入内容都可能进入模型上下文。
- 是否发送给第三方、保留多久，取决于宿主和提供商。
- 本地文件不等于不会离开本机。

应对：不要把密钥、个人身份信息、客户数据写进记忆；需要时脱敏。

## 9. 任务租约不是业务锁

- 租约是 agent 之间的协作约定，不是事务、分布式锁、权限系统或安全边界。
- 只有“持有未过期租约且 owner 是别人”才会拒绝领取；owner 没有租约不阻止接管。
- 时钟偏差、复制目录、网络文件系统、手改 JSON 都可能破坏假设。
- 文件锁只保护同一台机器上的协作写入，不防恶意进程。
- MCP actor 是协作身份，不是认证。默认身份可能随重连/新进程变化；先 handoff/release。跨重启恢复同一 owner 时，为每个 agent 设置稳定且不同的 `AGENT_NAME`，并发 agent 不共享身份。

应对：不要把租约用于真实业务数据、资金操作或多主机互斥；需要强一致时用数据库/事务。

## 10. MCP 不是 CLI 的全集

MCP 有 15 个工具，包含 `memory_task_release` 和记录级 `memory_update`，但**没有 `memory_history`，也没有 `gc`、`export`、`events`、`install`**。`memory_task_release` 的 `id` 必填，`state` 可选 `pending`/`active`/`done`/`cancelled`，默认 `pending`。

应对：这些操作用 CLI。不要把 MCP 工具表写成比实现更多；`memory_task_update` 是任务更新，不是记录更新。`initialize.instructions` 只是工作流提示，不是宿主强制执行。

## 11. 归档保留内容，但文件会搬位置

- `gc --apply` 把文件从 `records/` 移到 `archive/`。
- 内容保留，`get <id>` 仍可取；不再参与检索，不在 `export` 里。
- 恢复要手动移回 `records/` 并运行 `index`。

应对：把归档当“退出检索”，不是“删除”；备份 `archive/`。

## 12. 维护检查不能替人判断事实

- 跟踪依赖发生变化或复核期限到期后，记录会标记为 `needs_review` 并退出普通检索。
- `maintenance` 和维护面板负责列出待复核项、主题冲突、未知来源与过期租约。它们不会判定旧结论是否仍然正确，也不会自动改写或合并记忆。
- 只有检查当前代码、测试或相关来源后，才用 `verify-record` 或面板中的人工确认操作恢复记录。

## 13. 安装有覆盖边界

- `install` 只复制八个工具白名单文件：`memory.py`、`clients.py`、`mcp_server.py`、`hook.py`、`dashboard.py`、`dashboard.html`、`dashboard.js`、`tests/test_memory.py`；文档、启动器和入口文件由脚手架生成。
- 如果目标 `.agent-memory/` 非空且没有 `.kit` 标记，`install` 会拒绝覆盖，要求人工迁移。
- `records/`、`tasks/`、`config.json` 保留；已存在的自定义生成文件保留并列入 `manual`；由上次安装管理且未改动的文件会更新。
- 八个工具文件会被覆盖；不做三方合并，不保留旧工具文件副本。
- 选中客户端的项目配置会尝试合并；冲突或不能安全保留的 TOML/JSONC 列入 `manual`，原文件保留。

应对：升级前备份定制；在副本上试装；检查 `manual` 清单；装完跑 `verify`/`doctor`/测试。

## 14. 没有加密、认证或访问控制

- 记忆是本地明文文件。
- 没有用户认证、权限模型、加密存储或安全擦除。
- 文件权限由操作系统决定；同用户进程能读文件就能读记忆。
- `forget`/`gc` 不擦除字节；Git 历史、备份、同步盘可能长期保留。
- 任务字段使用同一敏感策略，但没有 `--allow-sensitive` 覆盖开关；`ask` 命中必须脱敏。
- `init`/`install` 生成的各客户端本机配置、`.agent-memory/integrations/` snippets 和 `.agent-memory/.kit-install.json` 含本机绝对路径；不要提交。

应对：把记忆放在受控磁盘/账户；使用全盘加密、备份加密和访问控制；不要把秘密写进去。

## 15. 单机本地文件系统

- 文件锁使用 `msvcrt`/`fcntl`，只保证同一台机器上的协作写入。
- SQLite 索引适合本地文件系统。
- 多主机共享、网络文件系统、分布式事务不是支持范围。

应对：每个项目在一台机器上运行；需要多机协作时，用 Git/同步工具明确同步策略，并避免并发写。

## 16. `index` 会接受手工修改

- `index` 从 `records/` 重建索引，并重新计算内容哈希。
- 这会把“文件被 CLI 之外修改”变成“当前状态被接受”。
- `verify` 之前报的 `hash_mismatch` 在 `index` 后可能消失。

应对：先确认修改可信，再 `index`；不要把 `index` 当橡皮擦。需要追溯时看 `versions/`、`events/` 和备份。

## 17. 去重只处理“一字不差”

- 同类型、同作用域下，标题+正文忽略空白和标点后完全相同，才判定重复。
- 近重复、改写、翻译不会自动合并。

应对：人工检查 `verify` 的 `duplicate_title`；结论变化用 `supersede`，不要堆副本。

## 18. demo 是虚构的

- demo 里的任务、决策、端口、文件名、测试输出都是虚构。
- 不要把 demo 数据当成仓库的真实业务事实，也不要复制到真实记忆里。

应对：把 demo 当功能演示，不当项目文档。

## 19. 没有托管服务或新依赖

- 这是一个本地 CLI + stdio MCP + 可选钩子 + loopback HTML 控制台的工具包。
- 没有托管服务、云同步或账号系统。
- 访问开关覆盖本工具的 CLI、MCP 和 Hook。它不能阻止其他进程读取项目文件、清理宿主已有上下文或关闭宿主自己的记忆功能。
- 运行时只用 Python 3.10+ 标准库。

应对：需要这些能力时，另建项目；不要为了一个演示引入新依赖。

## 20. 客户端适配不等于宿主内兼容

- 默认只生成 `claude-code,generic`；其他规则、Skill 薄入口和配置仅在选中时生成。
- 官方 schema、配置文件存在、MCP 握手、原生配置/Skill 发现、宿主连接和模型工具调用是不同证据层级，不能互相推断。
- Codex 已有原生连接、15 工具发现和程序直接 `memory_now` 记录，Claude 仍 Pending approval；模型自动选择与 A/B 模型接力仍未验证，见 [CLIENT-HOST-VALIDATION.md](CLIENT-HOST-VALIDATION.md)。
- Cline/Windsurf/Trae 等 manual profile 只提供片段；旧 Kimi 要显式启动，OpenCode V1/V2 互斥，旧 VS Code schema 已弃用。
- 适配器不写 home 配置，不修改 trust/自动批准；已有 TOML/JSONC 不能安全修改时保留原文件。

应对：按 [CLIENTS.md](CLIENTS.md) 选择精确 profile，并在可丢弃项目用真实宿主先完成只读 tool call 门禁，再做一次性接力验收；不要宣称“主流客户端全面支持”。

## 示例声明

本文的路径、任务、决策和端口都是虚构示例，不是任何真实项目的业务事实。
