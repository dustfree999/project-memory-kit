# 项目记忆协议（所有 agent 通用）

本项目使用 `.agent-memory/` 作为跨 agent 的共享记忆。开工先读，收工先写。

## 开工（每次会话，成本极低）

```bash
python .agent-memory/memory.py now                  # 默认 1400 字符的热卡片
python .agent-memory/memory.py context "<任务描述>"   # 带预算的上下文
```

`context` 的顺序是「约束 → 进行中任务 → 最近交接 → 相关记忆」，
有字符预算和候选条数限制；预算不足时可能省略或截断。不是 token 预算。

## 铁律

1. **记忆不是真相。** 当前代码、测试输出、用户最新指令的优先级永远高于记忆。
   发现记忆与现实冲突：结论变了就用 `remember --supersedes <旧id>` 写新记录；
   措辞或元数据用 `update <id>`；标题/正文改动前留快照，元数据仅审计，不提供回滚。
2. **不要只把结论留在对话里。** 换一个 agent 就全丢了。用 `remember` 落盘：
   `fact`（可核验事实）、`decision`（选型 + 理由）、`constraint`（不能违反的边界）、
   `lesson`（踩坑经验）。
3. **结束前必须交接。** 运行 `handoff`，写清摘要、已完成、**尝试过但失败**、
   下一步、待决问题。`tried_failed` 是最有价值的字段——已完成的部分下一个
   agent 看代码就知道，失败过的路径不看记录一定会重走。
4. **不要手改** `NOW.md` / `MEMORY.md` / `BOARD.md` / `HANDOFF.md` / `CURRENT.json`，
   它们由命令生成。
5. **不要写入密钥、令牌或个人身份信息。**

## 并行工作

多个 agent 同时干活时，先领任务租约，避免重复劳动：

```bash
python .agent-memory/memory.py task-claim <id> --lease-minutes 30
```

完整协议见 `.agent-memory/PROTOCOL.md`，准入策略见 `.agent-memory/POLICY.md`。
