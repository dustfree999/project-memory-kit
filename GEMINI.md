# 项目共享记忆

用户允许且进程未设置 `PROJECT_MEMORY_MODE=off` 时，按需选择 `python memory.py --client gemini-cli now` 看概览或 `python memory.py --client gemini-cli context "任务描述" --brief --budget 2000` 检索任务。所有记忆子命令都沿用 `--client gemini-cli`。收到暂停提示后跳过后续记忆操作，不通过控制台或文件读取记录。
已有足够上下文时直接继续。独立问答跳过记忆读写、租约和交接。
遵循项目根目录 AGENTS.md、.agents/skills/project-memory/SKILL.md 与
.agent-memory/PROTOCOL.md；只引用本项目记忆。转交任务用 `handoff --release pending --revision <revision>`，完成用 `--release done`。
使用 `python memory.py dashboard` 管理记忆访问；单次隔离的新进程可设置 `PROJECT_MEMORY_MODE=off`。
记忆访问被暂停或用户要求本次无记忆时，跳过读取、写入和交接。
