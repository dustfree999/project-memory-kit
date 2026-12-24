# 项目共享记忆

仅当用户允许且项目工作需要记忆时，按需读取一次。看概览用 `now`，具体任务直接用 `context "任务描述" --brief --budget 2000`。信息不足时再扩大预算或检索。
同一任务已有足够上下文（包括 Hook 或 MCP 注入）时直接继续。独立问答跳过记忆读写、租约和交接。由命令检查访问开关，禁止直接读取投影文件。
每次调用记忆命令都在子命令前传入当前宿主的 `--client` 参数。Codex 使用 `python memory.py --client codex now`，其他客户端使用各自的项目配置名。收到暂停提示或设置了 `PROJECT_MEMORY_MODE=off` 时，跳过全部记忆操作，禁止通过控制台或文件读取记录。
仅访问本项目 `.agent-memory/`，不要操作同名 global memory。
当前代码、测试和最新用户指令优先于记忆；预算按字符计算，检索可能截断。
记录事实和决策；措辞用 update/history，结论变化用 remember --supersedes。
转交时用 `handoff --release pending --revision <revision>`。接手者用 `task-claim <id> --resume` 同时领取并取得交接。完成时用 `handoff --release done --revision <revision>`。合并调用成功后跳过 `task-release`。
不手改记录或投影，不写敏感数据，不物理删除记忆。访问被暂停时，跳过记忆读取、写入和交接。
使用 `python memory.py dashboard` 管理全局与单个 Agent 的记忆访问；仅本次启动 Agent 不带记忆时，设置 `PROJECT_MEMORY_MODE=off`。

执行细节见 [标准技能](.agents/skills/project-memory/SKILL.md) 和
[统一协议](.agent-memory/PROTOCOL.md)。配置或技能存在不等于宿主已经加载或自动调用。
