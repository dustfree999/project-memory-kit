# 贡献指南

## 项目边界

这个项目刻意保持小：

- 运行时只用 Python 标准库，不引入第三方依赖；
- 单机、本地文件系统、文件即事实；
- SQLite 只做可重建索引；
- CLI 是完整能力，MCP 是子集；
- 不做云服务、云同步、账号系统或分布式锁。本机 loopback 控制台只操作当前项目。

提交前先问：这个改动是否让事实源、索引、投影的边界更清晰？是否让单机/跨平台行为更可预测？如果只是增加便利但破坏这些边界，先开 issue 讨论。

## 开发环境

```bash
git clone https://github.com/dustfree999/project-memory-kit.git project-memory-kit
cd project-memory-kit
python demo.py
```

需要 Python 3.10+。不需要 `pip install`。

## 测试

从仓库根目录运行：

```bash
python -m unittest discover -s .agent-memory/tests -v
```

测试应使用临时目录，不依赖真实记忆、真实用户目录或网络。新增行为时补对应测试；修 bug 时先写能复现的测试。

GitHub Pull Request 会自动在 Linux 和 Windows、Python 3.10 和 3.13 上运行这组测试和发布内容检查。结果不通过时，请先在对应平台复现并在 PR 中说明。

不要在文档、README 或 CHANGELOG 里写未经核实的测试数量、覆盖率、基准或百分比。

## Demo

```bash
python demo.py
```

demo 必须：

- 只操作被忽略的 `.demo/` 目录；
- 读取 `examples/fictional.json`，并明确标注 FICTIONAL；
- 使用虚构数据；
- 可以安全重跑；
- 不写入真实 `.agent-memory/records/`；
- 不依赖网络或第三方包。

如果 demo 的输出会变化，文档里只描述行为，不要粘贴易过期的完整输出。

## 发布检查

```bash
python tools/check_release.py
```

发布前运行，并处理失败项。它是仓库预检，不替代测试套件；具体检查项以脚本为准。

## 代码约定

- 只用标准库；不要新增运行时依赖。
- 保持安装白名单文件可原样复制到项目的 `.agent-memory/`；客户端路径、模板和合并策略集中在 `clients.py` registry。
- 文件写入使用临时文件 + 原子替换；不要直接覆盖可能被其他进程读取的文件。
- 需要并发写入时使用现有 `.lock` 机制；不要引入新的锁协议。
- Windows 和 POSIX 都要考虑：文件锁、路径分隔符、编码、换行、`os.replace` 的权限错误。
- 时间统一用 UTC ISO 8601；用户可见的截断要尽量明确写出，极小剩余预算的省略也应有可解释的行为。
- 错误信息要能指导下一步；不要静默吞掉会影响数据一致性的错误。
- 不要物理删除记忆文件；用状态、归档和版本。
- 不要手改派生的 `NOW.md`、`MEMORY.md`、`BOARD.md`、`HANDOFF.md`、`CURRENT.json`；改生成逻辑。
- 记录格式是 JSON front matter，不是 YAML；解析要兼容 CRLF。
- 任何新增的 CLI/MCP 接口要同步更新文档和测试；MCP 工具表必须与实现一致（当前 15 个工具，包含 `memory_update`、`memory_task_release`，没有 `memory_history`），不能声称存在尚未实现的工具。

## 文档约定

- 中文 README 是主文档；`README.en.md` 覆盖同样的安装、边界和限制。
- 命令示例要能在仓库当前布局下执行；路径用占位符，不写本机绝对路径。
- 不写真实项目名、人名、客户名或内部目录。
- 示例数据必须明确标注“虚构”。
- 限制要写清楚：关键词检索不是向量检索；预算是字符；置顶有上限；`export` 不是全量备份；`verify` 不证明事实；`verify-record` 不执行命令；`history` 不是回滚；模型上下文可能外发；任务租约不是业务锁；MCP 有 `memory_update`/`memory_task_release` 但没有 `memory_history`；归档会搬文件。
- 客户端文档必须区分官方格式、配置/进程检查、原生发现、宿主连接和模型调用；不能从文件存在推断宿主兼容。manual 理由、host 未验证项和官方来源见 [CLIENTS.md](CLIENTS.md)。
- 不要编造第三方许可证、原创性保证或法务结论。来源说明见 [PROVENANCE.md](PROVENANCE.md)。

## 不要提交的内容

根 `.gitignore` 已排除：

- `.agent-memory/records/`、`tasks/`、`events/`、`archive/`、`versions/`；
- `index.sqlite3`、`.lock`、投影文件；
- `.agent-memory/config.json`；
- `.agent-memory/.kit-install.json`；
- `.demo/`；
- `.venv/`、缓存、`.env`；
- 本机客户端 MCP/Hook 配置和 `.agent-memory/integrations/` snippets；canonical Skill、薄入口和规则模板不属于本机路径清单。

提交前检查：

```bash
git status --short
```

确认没有真实记忆、密钥、本机路径或生成文件。`.gitignore` 不是安全边界；不要用 `git add -f` 绕过。

## 提交与 PR

- 一个 PR 聚焦一件事；行为变化要说明动机、边界和验证方式。
- 附上实际运行过的测试命令和结果；不要写未运行的命令。
- 跨平台改动要说明在哪些平台验证过；未验证的要明确写出来。
- 更新相关文档和 CHANGELOG。
- 不要在没有用户要求的情况下提交、打 tag 或发布。
- 不要添加与改动无关的格式化噪音。

GitHub 上的缺陷、功能建议和客户端兼容性报告使用对应的 Issue 表单。使用问题与开放式体验交流放在 Discussions。提交前阅读 [行为准则](../CODE_OF_CONDUCT.md) 和 [使用支持](../SUPPORT.md)。

## 许可证

项目使用 MIT 许可证。贡献按同一许可证分发；见 [LICENSE](../LICENSE)。本仓库当前没有 CLA 流程，也没有虚构的法务承诺。

## 示例声明

本文的命令、路径和任务都是示意或虚构，不是任何真实项目的业务事实。
