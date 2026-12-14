# 项目共享记忆

仅当用户允许且当前未请求本次无记忆时，运行 `python memory.py now` 和 `python memory.py context "任务描述"`；通过命令进入记忆系统，由命令实施访问开关，不要直接读取投影文件。
每次调用记忆命令都在子命令前传入当前宿主的 `--client` 参数。Codex 使用 `python memory.py --client codex now`，其他客户端使用各自的项目配置名。收到暂停提示或设置了 `PROJECT_MEMORY_MODE=off` 时，跳过全部记忆操作，禁止通过控制台或文件读取记录。
仅访问本项目 `.agent-memory/`，不要操作同名 global memory。
当前代码、测试和最新用户指令优先于记忆；预算按字符计算，检索可能截断。
记录事实和决策；措辞用 update/history，结论变化用 remember --supersedes。
交接顺序：A handoff 后 task-release，B task-claim 后 resume。
不手改记录或投影，不写敏感数据，不物理删除记忆。访问被暂停时，跳过记忆读取、写入和交接。
使用 `python memory.py dashboard` 管理全局与单个 Agent 的记忆访问；仅本次启动 Agent 不带记忆时，设置 `PROJECT_MEMORY_MODE=off`。

执行细节见 [标准技能](.agents/skills/project-memory/SKILL.md) 和
[统一协议](.agent-memory/PROTOCOL.md)。配置或技能存在不等于宿主已经加载或自动调用。
