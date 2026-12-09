# 会话钩子

`hook.py` 的目标只有一个：在会话开始时，把 `.agent-memory/NOW.md` 注入 agent 的上下文。它不写记忆记录，也不执行用户命令。

它做这些事：

1. 读取 stdin 里的宿主事件 JSON（没有 stdin 时当作空对象）。
2. 从 `client_type` 或环境变量 `AGENT_NAME` 判断客户端，从 `hook_event_name` 判断事件，从 `session_id` 判断会话。
3. 导入同目录的 `memory.py`，重建投影文件，读取 `NOW.md`。
4. 按宿主协议输出；任何异常都静默退出，退出码 0。

**一个记忆钩子绝不该阻塞会话。** 出错时它什么都不输出，而不是让宿主卡住或报错。

## Claude Code

`init` / `install` 会尝试把 `SessionStart` 钩子合并进 `.claude/settings.local.json`。生成的结构类似：

```json
{
  "hooks": {
    "SessionStart": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "<absolute-python> \"<absolute-project>/.agent-memory/hook.py\"",
            "timeout": 20
          }
        ]
      }
    ]
  }
}
```

实际命令由当前解释器和 hook.py 的绝对路径组成；Windows 和 POSIX 的引号规则不同。生成的是本机路径，根 `.gitignore` 忽略 `.claude/settings.local.json`，不要提交。

Claude Code 的 `SessionStart` 钩子要求 stdout 是结构化信封：

```json
{
  "hookSpecificOutput": {
    "hookEventName": "SessionStart",
    "additionalContext": "……NOW.md 内容……"
  }
}
```

纯文本会被当成“没有结构化输出”而丢弃，所以 `hook.py` 对非 Kimi 客户端输出这个信封。

边界：

- 写入 `.claude/settings.local.json` 不等于 Claude Code 会执行它。项目需要被信任，钩子需要被允许；组织策略也可能禁用钩子。
- `init` / `install` 只合并本工具的 `SessionStart` 项，保留 `.claude/settings.local.json` 里的其他 JSON 内容；已有不同的 `hook.py` 命令会列入 `manual`，不会静默覆盖。
- 如果共享的 `.claude/settings.json` 里已经有包含 `hook.py` 的钩子，安装器不会重复写 `.claude/settings.local.json`，而是报告 `manual`，让你人工确认。
- 钩子命令在宿主的环境里运行，`python` 必须是生成时的绝对解释器路径，或你手工改成宿主可用的路径。
- 修改 `.claude/settings.local.json` 后重启或重新加载宿主。
- 生成的 `CLAUDE.md` 用 `@AGENTS.md` 导入共享协议，因为 Claude Code 在存在 `CLAUDE.md` 时可能不读 `AGENTS.md`。

## Kimi Code

Kimi Code 的钩子语义不同：

- 使用 `UserPromptSubmit`，不是 `SessionStart`；
- 纯文本会直接追加进上下文，不需要 JSON 信封；
- 每条用户消息都会触发，所以必须按会话幂等，否则每一轮都会重复注入。

`hook.py` 的处理：

- 当 `client_type` 或 `AGENT_NAME` 包含 `kimi` 时，只接受 `UserPromptSubmit`；其他事件直接退出。
- 用 `session_id` 在系统临时目录的 `agent-memory-hook/` 下写一个 `.injected` 标记；标记名是“项目路径 + 会话 id”的哈希，避免不同项目的同名会话互相污染。同一项目、同一会话只注入一次。
- 如果宿主没有提供 `session_id`，没有可靠的幂等键，可能会重复注入。此时应在宿主侧确认能拿到会话 id，或不要使用该钩子。

Kimi 客户端的配置文件位置和字段以 Kimi 文档为准；本仓库不假设固定路径。

## 其他宿主

没有通用的钩子协议。`hook.py` 只针对上述两类行为做了适配：

- 非 Kimi 客户端：输出 `hookSpecificOutput` 信封，事件名取自输入或默认 `SessionStart`。
- Kimi 客户端：输出纯文本，按项目 + 会话去重。

其他宿主如果支持自定义命令钩子，需要确认：

- 事件名是什么；
- stdout 是追加到上下文，还是必须返回结构化 JSON；
- 是否每条消息都触发；
- 是否提供会话 id；
- 是否允许项目级钩子。

不满足这些条件时，优先用 CLI 或 MCP，不要假设钩子会自动工作。

## 安装与升级

- `init` / `install` 会尝试合并 `.claude/settings.local.json`；已有不同钩子会列入 `manual`，不覆盖。
- 如果共享的 `.claude/settings.json` 已包含 `hook.py`，安装器会报告 `manual`，避免重复注入。
- 升级时四个工具文件会被覆盖，钩子逻辑会更新；但宿主里的配置不会自动合并。
- 修改 `.claude/settings.local.json` 后重启或重新加载宿主。
- 根 `.gitignore` 把 `.claude/settings.json` 和 `.claude/settings.local.json` 当作本机配置忽略。团队要共享钩子配置时，提交一份 review 过的模板到其他路径，不要直接提交本机文件。

## 失败行为

- 导入 `memory.py` 失败：返回空字符串，不注入，退出 0。
- 读取 `NOW.md` 失败：返回空字符串，不注入，退出 0。
- stdin 不是合法 JSON：当作空对象。
- 输出失败：异常被最外层捕获，退出 0。
- 钩子会调用 `refresh_projections()`，因此可能更新 `NOW.md`、`MEMORY.md`、`BOARD.md`、`HANDOFF.md`、`CURRENT.json` 等派生文件；它不会创建 `records/` 记录。

如果钩子没有生效，按顺序检查：宿主是否信任项目、钩子是否被禁用、命令路径是否正确、`python` 是否可用、事件名是否匹配、stdout 格式是否符合宿主协议。

## 安全

- 注入的内容来自 `NOW.md`，会进入模型上下文，可能被发送给模型提供商。
- `NOW.md` 可能包含敏感信息；写入时的敏感扫描不是加密，也不是访问控制。
- 钩子以当前用户权限运行，能读取项目文件。只在你信任的项目里启用。
- 钩子不会执行 `verify_cmd`，也不会运行项目脚本；它只导入 `memory.py` 并读文件。

## 示例声明

本文的路径、事件和配置片段都是示意，不是任何真实项目的业务事实。
