# 项目共享记忆

开工运行 `python memory.py now` 和 `python memory.py context "任务描述"`。
仅访问本项目 `.agent-memory/`，不要操作同名 global memory。
当前代码、测试和最新用户指令优先于记忆；预算按字符计算，检索可能截断。
记录事实和决策；措辞用 update/history，结论变化用 remember --supersedes。
交接顺序：A handoff 后 task-release，B task-claim 后 resume。
不手改记录或投影，不写敏感数据，不物理删除记忆。

执行细节见 [标准技能](.agents/skills/project-memory/SKILL.md) 和
[统一协议](.agent-memory/PROTOCOL.md)。配置或技能存在不等于宿主已经加载或自动调用。
