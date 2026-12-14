# 原生客户端发现验证

本记录是实际执行结果，不是虚构业务示例。检查时间取自本机工具输出：2026-12-09（UTC）。

## 验证方法与边界

- 仅在临时的中文、空格路径项目中安装本 kit。
- 使用独立的临时 HOME、USERPROFILE、CODEX_HOME 和 CLAUDE_CONFIG_DIR；没有编辑用户真实配置。
- Codex 的受信任项目条目只存在于一次性测试 HOME，随夹具清理；kit 安装器本身没有设置项目信任。
- 未发起 `turn/start`、模型提示或付费推理，没有使用真实业务记忆。
- 检查的是客户端**发现**，不是完整模型行为或所有客户端的端到端验收。

## 实际结果

| 客户端 | 版本 | 实际执行 | 观察结果 | 尚未证明 |
| --- | --- | --- | --- | --- |
| Codex CLI | 0.175.0 | 原生 app-server 初始化；`config/read`；`skills/list`；临时线程 `thread/start`；`mcpServerStatus/list`；`mcpServer/tool/call` | 有效配置包含 `project-memory`，Skill 精确指向临时项目 canonical 路径；客户端连接服务后列出 15 个工具（含 `memory_task_release`），程序经客户端直接调用 `memory_now` 成功返回 NOW 热卡片 | 没有发起模型推理，未验证模型选择技能/工具或真实宿主内的模型 A/B 接力 |
| Claude Code | 2.1.337 | `claude mcp get project-memory` | 退出码 0；识别项目 `.mcp.json` 的同名服务；状态为 Pending approval | 服务尚未获得批准，不能称为已连接或工具已调用 |

Codex app-server 的 `--strict-config --print-startup-config` 也已在隔离 HOME 运行，退出码 0，输出可解析 JSON。该命令本身不足以证明项目服务已连接，不能替代上表中的发现检查。

## 单次隔离验证

2026-12-14（UTC）使用 Codex CLI 0.177.3，在临时项目中通过 `install --clients codex` 生成 MCP 配置，将这份 TOML 载入独立的测试配置目录。分别启动两个 `app-server --strict-config` 进程，调用 `initialize` 和 `mcpServerStatus/list`。两次服务都已初始化。普通启动列出 15 个工具和 3 个资源，设置 `PROJECT_MEMORY_MODE=off` 后启动列出 0 个工具和 0 个资源。

本次验证覆盖新进程的 MCP 发现。桌面客户端复用后台进程时，以后台进程收到的环境变量为准。Claude Code 与 Copilot 的独立暂停通过 `clientInfo.name` 的模拟握手验证。

## 本机其他客户端的情况

- Kimi Code：`kimi --version` 实际返回 0.43.1，帮助页对应当前 `kimi-code`；不包含旧 `kimi-cli` 的 `--mcp-config-file` 参数。因此当前版与旧版必须用不同 profile。本轮未开启 Kimi 模型会话，未验证其实际发现、连接和模型调用。
- OpenCode：本机启动器引用的可执行文件缺失，`--version` 未能运行。本轮没有安装或修复客户端，不能标为宿主验证通过。
- Copilot：当前命令只是安装引导，未安装可执行的 Copilot CLI；本轮未安装，也未验证宿主连接。
- Gemini CLI、Cursor、Roo、Cline、Windsurf、Trae、Aider：本轮没有执行真实宿主的模型会话；配置层或手动接线支持见 [客户端矩阵](CLIENTS.md)。

## 如何解读

三个结论不能互相替代：

1. 生成配置并成功启动 kit 的 stdio 子进程，证明的是 kit 的配置/服务层。
2. 原生客户端列出项目配置或技能，证明的是该客户端、该版本的发现层。
3. 在目标宿主中观察到真实 `memory_*` 工具调用，再完成 A 交接释放、B 领取恢复，才是宿主内接力行为证据。

本轮已取得 Codex 的第 2 类证据，且额外通过程序直接驱动原生客户端连接并分发一次工具调用；这不是模型自主调用。本轮没有第 3 类中“模型选择与宿主内接力”的证据。独立 MCP 进程接力回归使用虚构夹具，也不能冒充真实宿主内模型接力。
