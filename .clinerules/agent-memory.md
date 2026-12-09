# 项目共享记忆

本仓库的记忆层在 `.agent-memory/`，由多个 agent 共用。

- 开工前：`python .agent-memory/memory.py now`，再按需 `context "<任务>"`
- 收工前：`python .agent-memory/memory.py handoff --task <id> --summary "..."`
- 规则与字段说明：`.agent-memory/PROTOCOL.md`
