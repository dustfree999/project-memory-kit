# 项目共享记忆

用户允许且进程未设置 `PROJECT_MEMORY_MODE=off` 时，运行 `python memory.py --client gemini-cli now`，通过后再运行 `python memory.py --client gemini-cli context "任务描述"`。所有记忆子命令都沿用 `--client gemini-cli`。收到暂停提示后跳过后续记忆操作，不通过控制台或文件读取记录。
遵循项目根目录 AGENTS.md、.agents/skills/project-memory/SKILL.md 与
.agent-memory/PROTOCOL.md；只引用本项目记忆。结束前 handoff，随后释放任务租约。
使用 `python memory.py dashboard` 管理记忆访问；单次隔离的新进程可设置 `PROJECT_MEMORY_MODE=off`。
记忆访问被暂停或用户要求本次无记忆时，跳过读取、写入和交接。
