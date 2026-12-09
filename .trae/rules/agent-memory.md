---
description: 项目共享记忆——开工前读取，收工前交接
alwaysApply: true
---

本项目使用 `.agent-memory/` 作为跨 agent 共享记忆。

开工前运行 `python .agent-memory/memory.py now`，再按需运行
`python .agent-memory/memory.py context "<任务描述>"`。
收工前运行 `python .agent-memory/memory.py handoff ...`。
规则见 `.agent-memory/PROTOCOL.md`。
