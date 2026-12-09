# 项目共享记忆

本仓库使用 `.agent-memory/` 作为跨 agent 共享记忆。开工前读
`.agent-memory/NOW.md`，需要细节时运行
`python .agent-memory/memory.py context "<任务描述>"`；收工前运行
`python .agent-memory/memory.py handoff ...`。详见
`.agent-memory/PROTOCOL.md`。
