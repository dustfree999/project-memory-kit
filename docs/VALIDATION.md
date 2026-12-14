# 本地交付验收记录

这里记录实际执行的工具验收，不是虚构项目的业务事实。`examples/` 和 `.demo/` 中的任务、决定、失败路径仍全部是虚构的。

仓库源码已公开于 [dustfree999/project-memory-kit](https://github.com/dustfree999/project-memory-kit)（`main` 分支包含本轮客户端适配与标准 Skill 入口，尚无 tag 或 package）。下述本地验收记录覆盖所有已实跑的测试项，并明确列出未验证边界。

## 本轮完整回归

在 Windows、Python 3.13.9 环境，从另一个工作目录运行完整测试：

```bash
python -I -B -X utf8 -m unittest discover -s .agent-memory/tests -v
```

上面的相对路径命令供仓库根目录复验；本轮异目录执行时使用 tests 目录的绝对路径。实际结果：

```text
Ran 170 tests in 45.925s
OK (skipped=9)
```

即 **161 项通过、9 项跳过、0 项失败**。测试进程的退出码为 0，运行前后的 Python 源码指纹一致。这是主线程在硬链接覆盖与 OpenCode timeout 识别修复落盘后重新执行的完整回归，不只是实现者的测试报告。

独立复核曾在 162 项回归全绿之后复现一个漏测问题：安装 OpenCode v1 后尝试应用 v2，配置文件被正确保留，但互斥 profile 同时进入安装清单，导致 `doctor` 报错。现已修复并新增四项回归；再次独立复核通过，覆盖双向切换、重复 install/init、真实 `clients --apply`、预览/check 不写入、显式混选无写入失败，以及保留其他 manual profile 和已有记录。

版本冲突仍返回 `manual`，不会改写旧的 OpenCode 配置。安装清单记录新的显式选择，不代表配置已自动迁移或客户端已启用；需按 manual 提示完成接线。已经同时含两版本的旧清单不会由只读 `doctor` 静默修复；可显式应用其中一个 profile 恢复有效选择，并保留无关元数据与记录。

MCP 身份、释放租约和独立进程接力已通过独立复核。另一轮较早启动的审查随后返回的两个额外阻断（硬链接安装目标覆盖外部文件、OpenCode v1 同名 `timeout` 服务误判）现已修复，并通过本次 170 项完整回归和最后的独立复核。独立复核新运行 67 项针对性测试：58 项通过、9 项因符号链接权限跳过、0 项失败；未复现剩余可操作缺陷，两项阻断关闭。本轮本地实现与验收完成，但不外推真实宿主模型行为、原生跨平台或 TOCTOU 防护已验证。缺少 `ty` / `ast-grep` 仍仅记录为环境限制，不因此宣称静态诊断通过。

- 硬链接修复覆盖全部五个工具白名单目标，真实 `os.link` 测试实际执行：同目录临时副本加原子替换断开目标的共享 inode，外部哨兵字节保持不变。
- OpenCode v2 全局 `mcp.timeout` 仅接受 `startup`、`catalog`、`execution` 的正安全整数，空对象允许；布尔值不作为整数接受。v1 同名服务及未识别形状进入 `manual` 并保留原文件字节。

9 项跳过均因当前 Windows 环境缺少创建符号链接的权限（WinError 1314），不能将它们当作已验证。Windows 目录联接（junction）测试实际执行；没有为测试调整系统权限。

## 干净副本与保留性验收

不是只在开发目录测试：仅复制 Git 已跟踪或未忽略的 56 个发布候选文件，到一个名称带中文和空格的新目录，再从另一个工作目录执行：

- `init --clients claude-code,codex,cursor,gemini-cli,copilot,kimi-code,roo` 返回 `configuration_ok: true`、`manual: []`，canonical Skill 存在。
- 虚构 demo 连续执行两次，第二次确认幂等；没有向工具仓库正式记录库写入业务数据。
- 完整性 `verify` 和 Codex 配置层 `clients --check` 均通过。
- 安装到已有自定义 `AGENTS.md` 和其他 MCP 服务的临时项目；自定义规则和其他配置键保持不变。
- 已有规则需人工合并时，返回 `configuration_ok: false` 和 manual 提示；这不是自动接线成功，也不是覆盖用户规则。
- 写入一条虚构记录后再次安装，记录文件字节保持不变，目标 `verify` 通过。
- Windows CMD 包装和 Git Bash/POSIX 包装均从异目录启动成功。
- 初始化和 demo 生成运行时文件后，发布扫描仍通过，仅扫描同一批可发布源码。

另外，客户端回归已实际执行两个不同配置启动的独立 MCP 进程接力：未释放时 B 不能领取 A 的任务，A 写交接并释放后，B 能领取、恢复和读取同一项目记录。这是配置/服务层证据，不是真实宿主内模型接力。

## 原生客户端证据

完整记录见 [CLIENT-HOST-VALIDATION.md](CLIENT-HOST-VALIDATION.md)，支持层级见 [CLIENTS.md](CLIENTS.md)。

- Codex CLI 0.175.0：实际发现项目配置和标准 Skill，通过原生 app-server 连接服务、列出 15 个工具（含 `memory_task_release`），程序经客户端直接调用 `memory_now` 成功返回 NOW 热卡片。
- Claude Code 2.1.337：`mcp get project-memory` 识别项目服务，状态为 Pending approval，不能称为已连接。
- Kimi Code 0.43.1：只核验 version/help，不能算发现、连接或调用通过。
- 未发起模型推理；模型自动选择工具、遵循规则和真实宿主内 A/B 模型接力均未验证。
- 所有原生检查均使用一次性项目和隔离 HOME，没有修改用户真实登录、信任或全局配置。

## 发布检查与原型保护

- `git diff --check` 通过；Git 仅提示已有的 CRLF/LF 转换警告。
- 14 个可发布 Python 文件通过无字节码编译及 AST 语法检查。
- 34 个 Markdown 文件的围栏配对、101 个本地链接检查通过；没有据此外推外链和锚点目标均有效。
- `tools/check_release.py` 扫描 56 个已跟踪/未忽略的候选文件及可用索引副本，通过启发式发布检查。
- 客户端本机配置、manual snippets、安装清单、SQLite 和运行时记忆不在发布候选中；规则和 Skill 正文仍可发布。
- kit 的 `records/`、`tasks/`、`archive/`、`versions/` 文件数均为 0；本轮没有从来源私有项目读取或复制业务记忆。
- 初始抽取阶段曾核验原型受保护文件的 64 个指纹一致；这是历史证据，本轮没有再次访问原型来重做该检查。

这些检查不代表扫描器可以发现全部敏感信息；公开前仍需人工审阅发布候选。

## 历史基线

初始公开抽取阶段的回归记录是：113 项，105 项通过、8 项符号链接测试跳过、0 项失败。它不是当前适配分支的最终测试数量。

## 未验证与适用边界

- Python 3.10+ 是声明的最低版本范围，并非所有版本均已实跑。
- 未在原生 Linux/macOS 上执行测试；Git Bash/POSIX 包装成功不等于所有系统已验证。
- 相关 9 项符号链接测试因权限不足未执行。
- 未安装 `ty`，不声称类型检查通过。
- 配置文件、规则、Skill、`initialize.instructions` 和程序直接工具调用都不保证模型会自主遵循记忆协议。
- actor 是协作身份，不是认证；多个子 agent 复用同一 MCP 进程时仍共享 actor，没有调用级身份隔离。
- 安装路径预检不抵御恶意并发路径替换（TOCTOU），不是安全隔离或跨文件事务。
- `install` 不自动修改外部目标的根 `.gitignore`；目标项目的提交范围仍由用户决定。

## 自行复验

在仓库根目录运行，每条命令独立执行：

```bash
python demo.py
```

```bash
python memory.py init
```

```bash
python memory.py verify
```

```bash
python memory.py clients --client codex --check
```

```bash
python tools/check_release.py
```

```bash
python -I -B -X utf8 -m unittest discover -s .agent-memory/tests -v
```

`verify` 检查结构和引用，不验证记忆中业务结论的真实性；`check_release.py` 是启发式发布检查，不是完整隐私审计。
