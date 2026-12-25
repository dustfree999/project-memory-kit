# 会话钩子

`hook.py` 负责两类低开销会话钩子。启动事件（`SessionStart` 或 legacy Kimi 的 `UserPromptSubmit`）把 `.agent-memory/NOW.md` 注入上下文；结束事件（`Stop`、`SessionEnd`、`PreCompact`）在不导入 `memory.py` 的前提下向 `.agent-memory/checkpoints/pending.jsonl` 追加一行轻量变更断点。所有路径都会先检查项目与客户端访问开关，暂停时不打开记忆库并静默跳过；异常时静默退出 0，避免阻塞会话。

## 自动接线范围

- 选中 `claude-code` 时，`init` / `install` / `clients --apply` 会合并项目 `.claude/settings.local.json` 的 `SessionStart` 与 `Stop`。默认包含 `claude-code`。
- 选中 `codex` 时，会合并项目 `.codex/hooks.json` 的 `Stop`（含 Windows 下的 `commandWindows`），不修改用户级 `~/.codex/hooks.json`。
- legacy `kimi` 的旧 `UserPromptSubmit` 代码分支仍保留，但**不自动接线**，只供明确使用旧版的用户人工核验。
- 当前 `kimi-code` 没有已验证的 hook，不生成 Kimi hook 配置。
- 其他宿主不自动生成 hook 配置，优先使用 CLI 或 MCP。

写入设置不等于宿主执行。项目信任、钩子许可、组织策略和重启/重载仍由用户与宿主管理，工具不修改这些安全设置。

## Stop 自动断点与同会话二次修改

`Stop`、`SessionEnd` 和 `PreCompact` 命中快速路径，跳过 `import memory`，只读取 `config.json` 检查开关，并通过 `git status --porcelain -unormal` 或载荷中的 `changed_files` 计算改动文件列表与轻量内容摘要 `state_digest`（单文件不超过 256 KB 时取 SHA-256 前 16 位，更大文件使用大小与修改时间）。

- 忽略 `.agent-memory/` 下派生与运行时路径（包括折叠的 `.agent-memory/` 目录项）。
- 工作区干净或与上一条同会话同摘要重复时跳过写入；超过 64 KB 自动裁剪至最近 50 行。
- 正式调用 `handoff()` 成功后，会在 `.agent-memory/checkpoints/last-handoff.json` 记录当前工作区摘要（按 `session_id` 保留最近 20 个会话）。
- 下一会话运行 `now`、`context`、`context --brief` 或 `SessionStart` 时，`pending_checkpoint()` 仅在存在未交接断点时附带一行摘要。同一会话内，若尾随 `Stop` 的 `state_digest` 与该会话 `handoff` 一致则静默抑制；若 `handoff` 之后又修改了文件导致 `state_digest` 变化，断点会重新展示。
- 可通过 CLI 参数 `--no-git` 或环境变量 `PROJECT_MEMORY_CHECKPOINT_GIT=0` 关闭 Git 状态扫描。

## Claude Code

生成的项目本地配置类似：

```json
{
  "hooks": {
    "SessionStart": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "<absolute-python> -I -B -X utf8 <absolute-project>/.agent-memory/hook.py --client claude-code",
            "timeout": 20
          }
        ]
      }
    ],
    "Stop": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "<absolute-python> -I -B -X utf8 <absolute-project>/.agent-memory/hook.py --client claude-code --event Stop",
            "timeout": 10
          }
        ]
      }
    ]
  }
}
```

实际命令按 Windows 或 POSIX 规则引用绝对路径。`.claude/settings.local.json` 含本机路径，必须忽略，不提交。

`hook.py` 对 Claude `SessionStart` 输出本项目选择的 JSON 信封：

```json
{
  "hookSpecificOutput": {
    "hookEventName": "SessionStart",
    "additionalContext": "……NOW.md 内容……"
  }
}
```

**不能据此声称 Claude Code 只支持这一种 stdout。** 官方文档也描述了成功的纯文本 stdout 可提供上下文；JSON 信封是本实现为明确传递 `additionalContext` 所作的选择，不是所有客户端通用格式。

合并边界：

- 只维护本工具的 `SessionStart` 与 `Stop` 项，保留其他 JSON 内容与已有钩子。
- 已有不同 `hook.py` 命令或未知结构时报告 `manual`，不静默覆盖。
- 共享 `.claude/settings.json` 已含 `hook.py` 时报告 `manual`，避免重复注入。
- 生成的 `CLAUDE.md` 用 `@AGENTS.md` 导入共享协议；宿主是否读取仍由宿主决定。

## Codex

选中 `codex` 后生成的 `.codex/hooks.json` 类似：

```json
{
  "hooks": {
    "Stop": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "<absolute-python> -I -B -X utf8 <absolute-project>/.agent-memory/hook.py --client codex --event Stop",
            "timeout": 10,
            "statusMessage": "Saving memory checkpoint"
          }
        ]
      }
    ]
  }
}
```

Windows 环境下会同时写入 `commandWindows`。`.codex/hooks.json` 含本机路径，已加入 `.gitignore` 与发布检查。项目级钩子仅在受信任项目中加载，需在 Codex CLI 的 `/hooks` 中审核启用；已知非交互 `codex exec` 存在不派发仓库级钩子的限制。

## legacy Kimi 分支

旧代码分支在 `client_type` 或 `AGENT_NAME` 包含 `kimi` 时，只接受 `UserPromptSubmit`，输出纯文本，并用“项目路径 + `session_id`”哈希在系统临时目录记录 `.injected` 标记，避免同一会话重复注入。没有 `session_id` 时可能重复。

这段行为只描述 legacy 代码兼容路径，不代表当前 Kimi Code 官方协议已核验，也不是安装器自动提供的能力。当前版与旧版客户端选择见 [CLIENTS.md](CLIENTS.md)。

## 其他宿主

没有通用 hook 协议。人工适配前必须分别确认事件名、stdout 语义、触发频率、会话 id 和项目级权限。未确认时不要复制 Claude 信封或 legacy Kimi 分支，也不要把“生成了规则/Skill”当成 hook 已生效。

## 失败与排查

- stdin 不是合法 JSON 时按空对象处理。
- 导入 `memory.py`、读取 `NOW.md` 或输出失败时不注入，退出 0。
- 刷新 `NOW.md` 等派生投影可能写文件，但不会创建 `records/` 记录。
- 未生效时依次检查宿主版本和事件、项目信任、钩子许可、绝对命令路径、Python 可用性及 stdout 协议。
- 配置文件存在不是运行证据；需要在真实宿主日志/上下文中确认。当前矩阵中的宿主行为仍未验证。

## 安全

- 注入内容会进入模型上下文，可能发送给模型提供商。
- `NOW.md` 可能含敏感信息；写入扫描不是加密或访问控制。
- hook 以当前用户权限读取项目文件，只在信任的项目中启用。
- 升级会覆盖八个工具白名单文件，包括 `hook.py`、`clients.py` 和 dashboard 文件；先备份定制。

## 示例声明

本文路径、事件和配置片段均为示意，不是任何真实项目的业务事实。
