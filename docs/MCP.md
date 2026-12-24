# MCP server 与工具表

`mcp_server.py` 把共享记忆暴露成 MCP（Model Context Protocol）工具，走 stdio，一行一个 JSON-RPC 消息。它只依赖标准库，并导入同目录的 `memory.py`。

- server：`project-memory`，版本 `1.0.0`
- 协议：`2024-11-05`
- 传输：stdio，不是 HTTP，不监听端口
- 工具异常：返回 `isError: true`，traceback 写 stderr，进程继续服务

## 客户端配置

`init` / `install` 默认只接 `claude-code,generic`；其他宿主必须用 `--clients` 或 `clients --client NAME --apply` 显式选择。完整路径、schema、manual 理由和官方链接见 [CLIENTS.md](CLIENTS.md)。Codex 0.175.0 已验证原生连接、15 工具发现和程序直接 `memory_now` 调用，Claude 仍 Pending approval；模型自动选择与 A/B 模型接力未验证，见 [CLIENT-HOST-VALIDATION.md](CLIENT-HOST-VALIDATION.md)。程序直接调用不等于模型推理。

Claude Code、Cursor、当前 Copilot 等使用 `mcpServers` 的表面，配置结构类似：

```json
{
  "mcpServers": {
    "project-memory": {
      "type": "stdio",
      "command": "<absolute-python>",
      "args": [
        "-I",
        "-B",
        "-X",
        "utf8",
        "<absolute-project>/.agent-memory/mcp_server.py"
      ],
      "env": {
        "PROJECT_MEMORY_CLIENT": "codex",
        "PYTHONIOENCODING": "utf-8"
      }
    }
  }
}
```

不要把这个结构当成通用格式：Codex 使用 TOML；OpenCode V1/V2 使用不同且互斥的结构；旧 VS Code Local harness 使用 `servers`；legacy Kimi 需要显式 `kimi --mcp-config-file <项目snippet路径>`；Cline/Windsurf/Trae 只提供手动片段。当前 Kimi Code 使用项目 `.kimi-code/mcp.json`，不要对它套旧版启动参数。

配置要点：

- 使用宿主可执行的 Python 和 `mcp_server.py` 绝对路径；客户端工作目录不一定是项目根。
- `AGENT_NAME` 是记录与租约使用的协作 actor，不是访问策略身份或认证。默认值按 MCP 进程生成，不同进程使用不同 lease owner。需要跨重启恢复同一 owner 时，为每个并发进程设置稳定且不同的 `AGENT_NAME`。
- `PROJECT_MEMORY_CLIENT` 用于匹配控制台中的 Agent 访问规则。共享 Claude/Copilot 配置可按 MCP `clientInfo.name` 识别客户端。不要用 `PROJECT_MEMORY_CLIENT` 代替并发窗口各自的 `AGENT_NAME`。
- 进程级身份不等于调用者隔离：宿主若让多个子 agent 复用同一 MCP 连接/进程，它们仍共享 actor。本接口没有调用级统一 actor 参数；并发时使用独立服务进程和不同 `AGENT_NAME`，或改用 CLI 显式 `--actor`。
- `PYTHONIOENCODING=utf-8` 用于稳定中文 stdio 输出。
- 适配器只写项目目录，不写 home 配置，不调整 trust 或自动批准。
- JSON 冲突、不能安全保留的 TOML/JSONC 都进入 manual；原文件保留并生成 snippet。
- 本机配置和 snippets 含绝对路径，必须忽略，不提交。

## initialize 工作流提示

`initialize` 结果的 `instructions` 字段提供服务端工作流提示，例如开工读取上下文、收工交接。暂停时，tools/resources 列表为空，已缓存工具的直接调用也会被拒绝。工作流提示**不等于宿主强制执行、不等于规则已加载，也不保证模型自动调用工具**。验收必须观察真实 tool call。

## 15 个工具

| 工具 | 作用 | 主要参数 |
| --- | --- | --- |
| `memory_now` | 复核记录后刷新并返回项目概览 | 无 |
| `memory_context` | 生成有字符预算的上下文 | `query`、`scope`、`budget`、`brief` |
| `memory_search` | 按相关度/重要性/近因检索 | `query`、`scope`、`kind`（单个）、`limit` |
| `memory_get` | 按 id 取记录全文 | `id`（必填） |
| `memory_remember` | 写入长期记忆 | `kind`、`title`、`body`（必填）；`scope`、`tags`、`source`、`confidence`、`supersedes`、`topic_key`、`applies_to`、`allow_sensitive` |
| `memory_update` | 原地修改措辞或元数据 | `id`（必填）；`title`、`body`、`source`、`scope`、`reason`、`tags`、`importance`、`pinned`、`confidence`、`verify_cmd`、`expires_at`、`topic_key`、`allow_sensitive` |
| `memory_forget` | 软删除记录 | `id`（必填）、`reason` |
| `memory_tasks` | 列出任务 | 无 |
| `memory_task_start` | 新建并持有任务 | `id`、`title`、`goal`（必填）、`next_action`、`scope` |
| `memory_task_update` | 更新任务进展 | `id`（必填）、`summary`、`next_action`、`state`、`blocked_reason`、`revision`、`takeover` |
| `memory_task_claim` | 领取任务租约 | `id`（必填）、`lease_minutes`、`resume` |
| `memory_task_release` | 交接后释放任务租约 | `id`（必填）；`state` 可选 `pending`/`active`/`done`/`cancelled`，默认 `pending` |
| `memory_handoff` | 写入交接 | `task`、`summary`（必填）；`release`、`revision`、`to`、`completed`、`next`、`blockers`、`files`、`validation`、`tried_failed`、`open_questions`、`allow_sensitive` |
| `memory_resume` | 读取最近交接 | `task`（可选）、`include_archived` |
| `memory_verify` | 完整性检查 | 无 |

注意：

- **MCP 没有 `memory_history`。** 记录版本历史只能用 CLI `history`；`memory_task_update` 改任务，`memory_update` 改记录，都不是历史查询或回滚。
- `gc`、`export`、`events`、`install` 也只走 CLI。
- `memory_search.kind` 是单个枚举值；CLI `--kind` 可重复。
- `allow_sensitive` 只在用户明确确认后使用；任务工具没有此开关，`ask` 命中时必须脱敏。
- MCP 写入会自动记录 client 和 session 来源。跨会话更新带任务 `revision`，接手时先调用 `memory_task_claim`；关闭任务的交接可对指定任务使用 `include_archived` 回看。
- `decision` / `constraint` 建议提供稳定 `topic_key`。同一主题的结论变化时，通过 `supersedes` 明确替代旧记录。
- `memory_forget` 保留文件；`memory_verify` 不证明事实，也不执行 `verify_cmd`。

## Resources

| URI | 内容 |
| --- | --- |
| `memory://now` | 和 `memory_now` 共用实时复核和概览生成逻辑 |
| `memory://handoff` | 最近一条未过期交接正文；没有时返回提示 |
| `memory://index` | `MEMORY.md` 一行索引；不存在时重建投影 |

Tools 通常由模型决定是否调用；resources 是否自动读取由宿主决定。不要假设模型一定看到 `memory://now`。

## 宿主加载边界

配置生效至少需要宿主支持 MCP、读取到正确路径和 schema、重启/重载、策略允许并完成信任/授权，且进程能启动 Python、读写项目文件。配置文件存在、server 能握手或 `initialize.instructions` 已返回，都不能替代真实宿主验收。

按 [CLIENTS.md](CLIENTS.md) 的验收顺序操作：先在可丢弃项目中实际调用 `memory_now`/`memory_context` 并检查 tool call，再执行一次性 A start/remember/handoff/release、B claim/resume。不要污染真实项目。

## 最小 stdio 检查

在项目根目录可手工检查解释器、路径和 stdio 编码：

```bash
printf '%s\n' '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{}}' \
  | python .agent-memory/mcp_server.py
```

预期一行 JSON 的 `result.serverInfo.name` 为 `project-memory`。这不是宿主加载测试，也不证明后续工具调用成功。

## 安全

- 工具输出会进入宿主和模型上下文，可能发送给模型提供商；不要读写密钥、令牌或个人身份信息。
- MCP stdio server 没有网络监听。Agent 管理控制台是单独的 loopback 服务，受本机每次启动生成的随机令牌保护，不提供用户账户系统。
- 只把客户端指向信任的 `mcp_server.py` 副本；它会导入同目录 `memory.py`。

## 示例声明

本文路径、任务和配置片段均为示意或虚构，不是任何真实项目的业务事实。

## 精简开工与接手

`memory_context` 的 `brief: true` 返回一份去重上下文，默认最多 2000 字符，`budget` 覆盖全文。`memory_task_claim` 的 `resume: true` 在领取成功时同时返回 `revision` 和 `handoff`，后者为对应任务的有效交接正文或 `null`。
