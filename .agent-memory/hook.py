#!/usr/bin/env python3
"""会话启动钩子：把 NOW.md 注入 agent 的上下文。

不同 agent 的钩子协议不一样（2026-11 实测）：

- **Claude Code / ZCode**：``SessionStart`` 钩子，stdout 必须是
  ``{"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": ...}}``
  信封；纯文本会被当成「没有结构化输出」丢弃。
- **Kimi Code**：``UserPromptSubmit`` 钩子，纯文本直接追加进上下文；
  ``SessionStart`` 的 stdout 不保证进上下文。而且它每条消息都会触发，
  必须按会话做幂等，否则每轮都重复注入。

任何异常都静默退出（exit 0）——一个记忆钩子绝不该阻塞会话。

配置示例（Claude Code 的 .claude/settings.json）：

    {
      "hooks": {
        "SessionStart": [{
          "hooks": [{"type": "command",
                     "command": "python \\"$CLAUDE_PROJECT_DIR/.agent-memory/hook.py\\"",
                     "timeout": 20}]
        }]
      }
    }
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))


def read_stdin() -> dict:
    try:
        if sys.stdin is None or sys.stdin.isatty():
            return {}
        raw = sys.stdin.read().strip()
        return json.loads(raw) if raw else {}
    except Exception:
        return {}


def load_context() -> str:
    """生成要注入的文本。失败时返回空串，绝不抛给调用方。"""
    try:
        import memory

        store = memory.MemoryStore()
        store.refresh_projections()
        return (store.home / "NOW.md").read_text(encoding="utf-8")
    except Exception:
        return ""


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")

    payload = read_stdin()
    client = str(payload.get("client_type") or os.environ.get("AGENT_NAME") or "").lower()
    event = str(payload.get("hook_event_name") or "SessionStart")
    session = str(payload.get("session_id") or "")
    is_kimi = "kimi" in client

    marker_dir = Path(tempfile.gettempdir()) / "agent-memory-hook"
    marker_key = hashlib.sha256(f"{HERE}\n{session}".encode("utf-8")).hexdigest()
    marker = marker_dir / f"{marker_key}.injected" if session else None

    # Kimi 的 UserPromptSubmit 每条消息都触发：一个会话只注入一次。
    if is_kimi:
        if event != "UserPromptSubmit":
            if marker and marker.exists():
                marker.unlink(missing_ok=True)
            return 0
        if marker and marker.exists():
            return 0

    text = load_context()
    if not text:
        return 0

    if is_kimi:
        sys.stdout.write(text)
        try:
            marker_dir.mkdir(parents=True, exist_ok=True)
            marker.write_text("1", encoding="utf-8")
        except Exception:
            pass
    else:
        sys.stdout.write(json.dumps({
            "hookSpecificOutput": {
                "hookEventName": event,
                "additionalContext": text,
            }
        }, ensure_ascii=False))
    sys.stdout.flush()
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except Exception:
        raise SystemExit(0)
