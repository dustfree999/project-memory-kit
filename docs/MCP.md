# MCP server 与工具表

`mcp_server.py` 把共享记忆暴露成 MCP（Model Context Protocol）工具，走 stdio，一行一个 JSON-RPC 消息。它只依赖标准库，导入同目录的 `memory.py`。

- server 名称：`project-memory`
- server 版本：`1.0.0`
- 协议版本：`2024-11-05`
- 传输：stdio，不是 HTTP，不监听端口
- 异常：任何工具异常都会包成 `isError: true` 的结果，进程不退出；traceback 写到 stderr

## 客户端配置

`init` / `install` 会尝试把 server 合并进项目根的 `.mcp.json`。生成的结构类似：

```json
{
  "mcpServers": {
    "project-memory": {
      "command": "<absolute-python>",
      "args": ["<absolute-project>/.agent-memory/mcp_server.py"],
      "env": {
        "PYTHONIOENCODING": "utf-8"
      }
    }
  }
}
```

它保留 `.mcp.json` 里的其他 server；如果已有不同的 `project-memory` 项，会列入输出 JSON 的 `manual`，不会静默覆盖。生成的是本机绝对路径，根 `.gitignore` 忽略 `.mcp.json`，不要提交。

如果要手动配置，或想加 `AGENT_NAME`：

```json
{
  "mcpServers": {
    "project-memory": {
      "command": "python",
      "args": ["<absolute-path-to-project>/.agent-memory/mcp_server.py"],
      "env": {
        "AGENT_NAME": "claude",
        "PYTHONIOENCODING": "utf-8"
      }
    }
  }
}
```

要点：

- `args` 必须是 `mcp_server.py` 的绝对路径，或客户端能解析的路径。MCP 客户端的工作目录不一定是项目根目录。
- `AGENT_NAME` 会写进记录的 `agent` 字段。不设置时是 `mcp-agent`。
- `PYTHONIOENCODING=utf-8` 对 Windows 和中文输出更稳。
- 如果你的 `python` 不在 PATH，用 `py -3` 或解释器绝对路径。
- 不同客户端的配置文件位置和字段名不同（Claude Code、Cursor、Cline、Claude Desktop 等）；以客户端文档为准。
- 生成 `.mcp.json` 不等于客户端已经加载；还需要客户端支持、重启/重载、信任/授权和权限允许。

## 14 个工具

| 工具 | 作用 | 主要参数 |
| --- | --- | --- |
| `memory_now` | 读取 `NOW.md` 热卡片 | 无 |
| `memory_context` | 生成有预算的上下文 | `query`、`scope`、`budget` |
| `memory_search` | 按相关度/重要性/近因检索 | `query`、`scope`、`kind`（单个）、`limit` |
| `memory_get` | 按 id 取一条记录全文 | `id`（必填） |
| `memory_remember` | 写入一条长期记忆 | `kind`、`title`、`body`（必填）；`scope`、`tags`、`source`、`confidence`、`supersedes`、`applies_to`、`allow_sensitive` |
| `memory_update` | 原地修改措辞或元数据 | `id`（必填）；`title`、`body`、`source`、`scope`、`reason`、`tags`、`importance`、`pinned`、`confidence`、`verify_cmd`、`expires_at`、`allow_sensitive` |
| `memory_forget` | 软删除一条记录 | `id`（必填）、`reason` |
| `memory_tasks` | 列出任务 | 无 |
| `memory_task_start` | 新建并持有任务 | `id`、`title`、`goal`（必填）、`next_action` |
| `memory_task_update` | 更新任务进展 | `id`（必填）、`summary`、`next_action`、`state`、`blocked_reason` |
| `memory_task_claim` | 领取任务租约 | `id`（必填）、`lease_minutes` |
| `memory_handoff` | 写入交接 | `task`、`summary`（必填）；`to`、`completed`、`next`、`blockers`、`files`、`validation`、`tried_failed`、`open_questions`、`allow_sensitive` |
| `memory_resume` | 读取最近交接 | `task`（可选） |
| `memory_verify` | 完整性检查 | 无 |

注意：

- **有 `memory_update`，但没有 `memory_history`。** `memory_task_update` 改的是任务，不是记忆记录。需要看版本、`gc`、`export`、`events`、`install` 时用 CLI。
- `memory_update` 改标题/正文时留快照；改元数据只记审计事件。它不是回滚工具。
- `memory_search` 的 `kind` 是单个枚举值，不是数组；CLI 的 `--kind` 可以重复。
- `memory_remember`、`memory_update`、`memory_handoff` 暴露 `allow_sensitive`；只应在用户明确确认后使用。任务工具没有这个开关，`ask` 策略命中时必须脱敏。
- `memory_forget` 是软删除，文件保留。
- `memory_verify` 只做一致性检查，不证明事实；它不会执行 `verify_cmd`。

## Resources

server 还暴露 3 个只读资源：

| URI | 内容 |
| --- | --- |
| `memory://now` | `NOW.md` 热卡片；不存在时重新生成投影 |
| `memory://handoff` | 最近一条未过期的交接正文；没有时返回提示文本 |
| `memory://index` | `MEMORY.md` 一行索引；不存在时重新生成投影 |

Resources 和 tools 的加载方式不同：**tools 通常由模型决定是否调用；resources 是否自动读取、何时读取由宿主决定。** 有的客户端只支持 tools，有的只支持 resources，有的两者都支持但需要用户授权。

## 宿主实际加载边界

把配置写进文件，不等于 MCP 已经生效。实际加载至少需要：

1. 客户端支持 MCP。
2. 配置写到了客户端实际读取的位置，字段名正确。
3. 客户端重启或重新加载配置。
4. 用户/组织策略允许这个 server，并完成信任或授权。
5. 客户端进程有权限启动 `python` 并读取项目文件。

常见边界：

- 某些客户端默认不自动加载项目级 MCP 配置，需要显式批准。
- 某些客户端会限制工具调用、要求每次确认，或禁用整个 server。
- resources 可能被自动注入，也可能完全不加载；不要假设模型一定看到了 `memory://now`。
- MCP server 是客户端启动的子进程，以当前用户权限运行；它能读写你的项目文件。
- 工具错误会作为结果返回，不会让 server 崩溃；客户端可能把 `isError` 展示成失败。

## 安全

- MCP 工具输出会进入客户端和模型上下文，可能被发送给模型提供商。不要通过 MCP 写入或读取密钥、令牌、个人身份信息。
- `allow_sensitive` 是显式覆盖开关，不是推荐做法；只有用户明确确认后才能传 `true`。任务工具没有这个开关。
- server 没有网络监听、认证或授权；安全边界是客户端的进程权限和文件权限。
- 只把客户端指向你信任的 `mcp_server.py` 副本。它会导入同目录的 `memory.py`。

## 最小验证

在接入客户端前，可以先手工检查 server 是否能完成握手（在项目根目录运行）：

```bash
printf '%s\n' '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{}}' \
  | python .agent-memory/mcp_server.py
```

预期得到一行 JSON，`result.serverInfo.name` 为 `project-memory`。这不是自动化测试，只是快速确认解释器、路径和 stdio 编码没有问题。

## 示例声明

本文的路径、任务、决策和配置片段都是示意或虚构，不是任何真实项目的业务事实。
