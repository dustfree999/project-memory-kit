# 安装、升级与宿主接线

本文覆盖三种场景：在 kit 仓库里试用、安装到新项目、升级已有记忆的旧项目。

## 前置条件

- Python 3.10 或更新版本。根启动器会检查版本。
- 不需要安装第三方包。
- 单机本地文件系统；多主机/网络文件系统不是支持范围。
- 目标项目目录必须已经存在（`install` 不会替你创建项目根）。

## 场景一：在 kit 仓库里试用

```bash
git clone <repository-url> project-memory-kit
cd project-memory-kit
python demo.py
python memory.py init
python memory.py now
```

如果根目录还没有 `memory.py` 启动器（例如你只复制了 `.agent-memory/`），先运行：

```bash
python .agent-memory/memory.py init
```

`init` 根据 `memory.py` 的位置推断项目根目录：`.agent-memory/` 的父目录；也可以用 `--project-root` 显式指定。它会：

- 创建 `records/`、`tasks/`、`events/`、`archive/`、`versions/`；
- 创建 `.agent-memory/PROTOCOL.md`、`POLICY.md`、`README.md`、`config.json`（不存在时）；
- 创建根启动器 `memory.py`、`agent-memory`、`agent-memory.cmd`；
- 创建入口文件：`AGENTS.md`、`CLAUDE.md`、`GEMINI.md`、`.cursor/rules/agent-memory.mdc`、`.trae/rules/agent-memory.md`、`.clinerules/agent-memory.md`、`.github/copilot-instructions.md`；
- 尝试合并 `.mcp.json` 和 `.claude/settings.local.json` 的本机接线；
- 创建 `.agent-memory/.kit`、`.agent-memory/.kit-install.json`、索引和投影文件。

输出 JSON 包含 `memory_home`、`created`、`skipped_existing`、`manual`、`wiring`、`host_activation`、`next`。已存在的自定义文件会保留，并在 `manual` 里报告；不要忽略这个清单。

生成的是本机路径（尤其是 `.mcp.json`、`.claude/settings.local.json`、`.agent-memory/.kit-install.json` 和 `CURRENT.json`），kit 仓库的根 `.gitignore` 已排除它们。不要提交。安装到其它项目时，目标项目的 `.gitignore` 不会被修改，见下文。

## 场景二：安装到新项目

```bash
cd project-memory-kit
python memory.py install --target /path/to/existing-project
```

`install` 做三件事：

1. 检查目标 `.agent-memory/`：如果非空且没有本工具的 `.kit` 标记，拒绝覆盖并提示人工迁移；
2. 只复制四个工具白名单文件：`memory.py`、`mcp_server.py`、`hook.py`、`tests/test_memory.py`；
3. 在目标项目执行与 `init` 相同的脚手架。

输出 JSON 包含 `copied`、`target`、`memory_home`、`created`、`skipped_existing`、`manual`、`wiring`、`host_activation`、`next`。

### 不覆盖什么

- `records/`：已有记忆保留；
- `tasks/`：已有任务保留；
- `config.json`：已有配置保留；
- 已存在的自定义生成文件：入口文件、协议文档、根启动器等，保留并列入 `manual`；
- `.mcp.json` / `.claude/settings.local.json` 里的其他内容：保留；冲突项列入 `manual`。

### 会覆盖什么

- 四个工具文件会被复制覆盖：`memory.py`、`mcp_server.py`、`hook.py`、`tests/test_memory.py`。
- 由上次安装管理、且之后没有改动的生成文件会更新为新模板。
- 其余自定义文件不会被静默覆盖。

**升级旧项目前，先备份四个工具文件的定制。** 安装器不做三方合并，也不保留旧工具文件的副本。

### 目标项目的 `.gitignore`

`install` 不会修改目标项目根的 `.gitignore`；kit 仓库里的规则只保护 kit 自身。安装后，目标项目不会自动忽略运行时记忆和本机配置。参考 kit 根 `.gitignore`，至少为以下内容补充规则：

- `records/`、`tasks/`、`events/`、`archive/`、`versions/`；
- `index.sqlite3`（含 `-journal`/`-wal`/`-shm`）和 `NOW.md`、`MEMORY.md`、`BOARD.md`、`HANDOFF.md`、`CURRENT.json` 等投影；
- `.mcp.json`、`.claude/settings.local.json`、`.agent-memory/.kit-install.json`（以及本机 `config.json`）。

提交前检查 `git status`。如果你明确想把自己的记忆提交进版本库，这是你的显式选择；本工具不宣称能阻止秘密被提交。

### 安装后

```bash
cd /path/to/existing-project
python memory.py doctor
python memory.py verify
python memory.py now
```

`doctor` 报告环境、预算、入口文件状态，并附带 `verify` 结果。它不会启动 MCP 客户端或执行钩子；宿主接线要单独确认。

## 场景三：升级已有记忆的旧项目

### 1. 备份

复制整个 `.agent-memory/`，至少包含：

- `records/`
- `tasks/`
- `events/`
- `versions/`
- `archive/`
- `config.json`

同时备份你对四个工具文件、根启动器、入口文件和 `.mcp.json` / `.claude/settings.local.json` 的定制。

### 2. 在副本上试装

先复制一份项目，在副本上运行 `install`，确认：

- 旧记录还能 `get` / `search`；
- `verify` 没有新增无法解释的问题；
- 你的定制入口文件没有被覆盖；
- `manual` 清单里的每一项都能解释；
- 测试能跑。

### 3. 正式安装

```bash
cd project-memory-kit
python memory.py install --target /path/to/existing-project
```

如果目标 `.agent-memory/` 非空但没有 `.kit` 标记，安装会拒绝。先备份，再决定是人工迁移还是用本工具重新初始化；不要为了绕过检查手工伪造标记。

### 4. 验证

```bash
cd /path/to/existing-project
python memory.py verify
python memory.py doctor
python -m unittest discover -s .agent-memory/tests -v
```

如果 schema 落后，工具会在启动时迁移/重建索引。`verify` 报哈希不匹配时，先确认文件是否被手工改过；不要为了变绿直接 `index` 接受修改。

### 5. 回滚

- 恢复备份的整个 `.agent-memory/`；
- 恢复工具/文档/启动器/接线定制；
- 运行 `index`、`verify`、`doctor`；
- 不要只回滚 `memory.py` 而留下不兼容的数据/索引。

## 宿主接线

### CLI

不需要接线。任何能执行 shell 的 agent 都可以运行：

```bash
python memory.py now
python memory.py context "..."
```

根启动器按自身目录定位项目，不依赖当前工作目录。

### MCP

`init` / `install` 会尝试合并 `.mcp.json`：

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

如果已有不同的 `project-memory` 项，安装器会列入 `manual`，不覆盖。生成配置后，仍需要在客户端重启、批准/信任 server。详见 [MCP.md](MCP.md)。

### Hook

`init` / `install` 会尝试把 `SessionStart` 钩子合并进 `.claude/settings.local.json`。如果共享的 `.claude/settings.json` 已包含 `hook.py`，或已有不同的钩子命令，会列入 `manual`。Claude Code 需要项目被信任、钩子被允许；Kimi Code 使用 `UserPromptSubmit`，配置方式不同。详见 [HOOKS.md](HOOKS.md)。

### 入口文件

`init` 生成的 `AGENTS.md`、`CLAUDE.md`、`GEMINI.md`、`.cursor/rules/...`、`.trae/rules/...`、`.clinerules/...`、`.github/copilot-instructions.md` 是给各宿主读取的提示文件。**宿主是否读取、何时读取、是否支持，由宿主决定。** 写文件不等于加载。

## 验证安装

```bash
python memory.py doctor
python memory.py verify
```

`doctor` 的 `entry_files` / `missing_entry_files` / `customised_entry_files` 可以快速看出入口文件是否齐全、是否被定制。`verify` 的 `problems` 为空时退出码 0；否则为 1。

## 卸载与清理

没有自动卸载命令。要移除：

1. 先备份整个 `.agent-memory/`；
2. 删除 `.agent-memory/`；
3. 删除根启动器 `memory.py`、`agent-memory`、`agent-memory.cmd`；
4. 删除 `init` 生成的入口文件（`AGENTS.md`、`CLAUDE.md` 等）；
5. 从 `.mcp.json` 移除 `project-memory`；
6. 从 `.claude/settings.local.json` / `.claude/settings.json` 移除钩子配置；
7. 检查 Git 历史和备份里是否还有记忆内容。

不要用物理删除清理单条记忆；用 `forget`、`gc`、`supersede` 保留审计证据。

## 常见问题

**`install` 报“未标记且非空”。** 目标 `.agent-memory/` 已有文件但没有本工具的 `.kit` 标记。先备份，再人工迁移；不要伪造标记。

**`install` 报“工具白名单文件缺失”。** 运行 `install` 的 `.agent-memory/` 必须包含 `memory.py`、`mcp_server.py`、`hook.py`、`tests/test_memory.py`。用完整的 kit 运行。

**`init` 装到了错误的位置。** 根启动器按自身目录定位；`init` 默认用 `.agent-memory/` 的父目录。要安装到另一个项目，用 `install --target`，或显式传 `--project-root`（但工具文件仍需复制到目标 `.agent-memory/`）。

**我的入口文件/协议文档被改了。** 安装器只更新“上次安装管理且未改动”的文件；自定义文件会保留并列入 `manual`。看输出清单。

**我的 `memory.py` 定制被覆盖了。** 四个工具文件会覆盖。升级前备份；需要长期定制时，把改动放到独立包装脚本或 fork 中。

**安装后 MCP 不生效。** `.mcp.json` 已生成或被 `manual` 跳过；还需要客户端支持、重启、信任/授权。见 [MCP.md](MCP.md)。

**安装后钩子不生效。** 检查 `.claude/settings.local.json`、项目信任、钩子允许、命令路径和 `python`。见 [HOOKS.md](HOOKS.md)。

## 示例声明

本文的路径、任务、决策和配置片段都是示意或虚构，不是任何真实项目的业务事实。
