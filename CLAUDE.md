# Claude Code 项目说明

@AGENTS.md

## Claude Code 专属补充

- init/install 尝试合并项目 `.claude/settings.local.json` 的 SessionStart 钩子
  与 `.mcp.json` 的 project-memory 服务；冲突见输出的 manual 清单。
- 是否加载取决于宿主支持、信任、启用与重启，生成配置不等于已经加载。
- 本地存储不等于离线模型：hook/MCP 返回内容可能进入远端模型上下文。
- 完成前的交接不是可选项：换一个会话就没有上文了。
