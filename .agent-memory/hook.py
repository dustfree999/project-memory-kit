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

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT_ROOT = HERE.parent
CHECKPOINT_FILE = HERE / "checkpoints" / "pending.jsonl"
MAX_CHECKPOINT_FILES = 15
MAX_DIGEST_FILES = 200
MAX_HASH_BYTES = 256 * 1024
MAX_CHECKPOINT_BYTES = 64 * 1024
KEEP_CHECKPOINT_LINES = 50
STOP_EVENTS = frozenset({"Stop", "SessionEnd", "PreCompact"})
ISOLATED_MODES = frozenset({"off", "disabled", "isolated", "no-memory", "none"})
IGNORED_MEMORY_ENTRIES = frozenset({
    "NOW.md", "MEMORY.md", "BOARD.md", "HANDOFF.md", "CURRENT.json",
    "index.sqlite3", "index.sqlite3-wal", "index.sqlite3-shm", "index.sqlite3-journal",
    ".lock", "checkpoints", "events", "records", "tasks", "archive", "versions",
})
CLIENT_ALIASES = {
    "claude": "claude-code", "claude code": "claude-code", "claude-ai": "claude-code",
    "claude-code-cli": "claude-code", "codex-cli": "codex", "codex-mcp-client": "codex",
    "openai codex": "codex", "codex cli": "codex", "codex_cli_rs": "codex",
    "gemini": "gemini-cli", "gemini cli": "gemini-cli",
    "github copilot": "copilot", "github-copilot": "copilot", "copilot-cli": "copilot",
    "github-copilot-cli": "copilot", "github copilot cli": "copilot",
    "visual studio code": "copilot", "vscode": "copilot",
    "kimi code": "kimi-code", "kimi-code-cli": "kimi-code", "kimi-cli": "kimi",
}
sys.path.insert(0, str(HERE))


def read_stdin() -> dict:
    try:
        if sys.stdin is None or sys.stdin.isatty():
            return {}
        raw = sys.stdin.read().strip()
        return json.loads(raw) if raw else {}
    except Exception:
        return {}


def _agent_key(name: str) -> str:
    key = str(name or "").strip().casefold()
    return CLIENT_ALIASES.get(key, key)


def _infer_client(payload: dict, actor: str, client_override: str | None) -> str:
    explicit = (
        client_override
        or str(payload.get("client_type") or "")
        or os.environ.get("PROJECT_MEMORY_CLIENT", "")
    ).strip()
    if explicit:
        return _agent_key(explicit)
    for profile, hints in (
        ("claude-code", ("CLAUDECODE", "CLAUDE_PROJECT_DIR")),
        ("cursor", ("CURSOR_AGENT", "CURSOR_TRACE_ID")),
        ("gemini-cli", ("GEMINI_CLI",)),
        ("codex", ("CODEX_THREAD_ID", "CODEX_SESSION_ID")),
    ):
        if any(os.environ.get(hint) for hint in hints):
            return profile
    if "kimi" in actor.casefold():
        return _agent_key(actor)
    return "claude-code"


def _fast_memory_enabled(actor: str, client: str) -> bool:
    """Check access flags without importing memory.py on high-frequency stop hooks."""
    if os.environ.get("PROJECT_MEMORY_MODE", "").strip().casefold() in ISOLATED_MODES:
        return False
    cfg_path = HERE / "config.json"
    try:
        data = json.loads(cfg_path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        return True
    except Exception:
        return False
    if not isinstance(data, dict):
        return False
    access = data.get("memory_access", {})
    if not isinstance(access, dict):
        return False
    enabled = access.get("enabled", True)
    if not isinstance(enabled, bool) or not enabled:
        return False
    agents = access.get("agents", {})
    if not isinstance(agents, dict):
        return False
    normalized = {}
    for name, setting in agents.items():
        if not isinstance(name, str):
            return False
        key = _agent_key(name)
        val = setting.get("enabled") if isinstance(setting, dict) else setting
        if val is not None and not isinstance(val, bool):
            return False
        normalized[key] = val
    for candidate in (_agent_key(actor), _agent_key(client)):
        if candidate and normalized.get(candidate) is False:
            return False
    return True


def _normalise_rel_path(raw: str, root: Path) -> str:
    text = str(raw or "").strip()
    if len(text) >= 2 and text[0] == '"' and text[-1] == '"':
        text = text[1:-1]
    if not text:
        return ""
    candidate = text.replace("\\", "/")
    if candidate.startswith("./"):
        candidate = candidate[2:]
    try:
        p = Path(candidate)
        if p.is_absolute():
            candidate = p.resolve().relative_to(root.resolve()).as_posix()
    except Exception:
        return ""
    if candidate in (".agent-memory", ".agent-memory/"):
        return ""
    if candidate.startswith(".agent-memory/"):
        rest = candidate[len(".agent-memory/"):]
        top = rest.split("/", 1)[0]
        if top in IGNORED_MEMORY_ENTRIES:
            return ""
    return candidate[:180]


def _entry_signature(rel: str, root: Path, status: str = "") -> str:
    path = root / rel
    try:
        st = path.lstat()
    except FileNotFoundError:
        return f"{status}:missing" if "D" not in status else f"{status}:deleted"
    except OSError:
        return f"{status}:unreadable"
    if path.is_dir():
        return f"{status}:dir"
    if st.st_size <= MAX_HASH_BYTES:
        try:
            digest = hashlib.sha256(path.read_bytes()).hexdigest()[:16]
            return f"{status}:sha256:{digest}"
        except OSError:
            pass
    return f"{status}:stat:{st.st_size}:{st.st_mtime_ns}"


def _compute_state_digest(entries: list[tuple[str, str]], root: Path) -> str:
    if not entries:
        return hashlib.sha256(b"clean:0").hexdigest()[:16]
    h = hashlib.sha256()
    h.update(f"count:{len(entries)}\n".encode("utf-8"))
    for rel, status in sorted(entries, key=lambda item: item[0])[:MAX_DIGEST_FILES]:
        sig = _entry_signature(rel, root, status)
        h.update(f"{rel}\t{sig}\n".encode("utf-8"))
    return h.hexdigest()[:16]


def _changed_entries_from_git(root: Path, timeout: float = 1.5) -> tuple[list[tuple[str, str]], bool]:
    if not (root / ".git").exists():
        return [], False
    try:
        proc = subprocess.run(
            ["git", "-c", "core.quotepath=false", "status", "--porcelain", "-unormal"],
            cwd=root,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except Exception:
        return [], False
    if proc.returncode != 0:
        return [], False
    entries: list[tuple[str, str]] = []
    seen: set[str] = set()
    for line in proc.stdout.splitlines():
        if len(line) < 4:
            continue
        status = line[:2].strip()
        raw = line[3:]
        if " -> " in raw:
            raw = raw.split(" -> ", 1)[1]
        rel = _normalise_rel_path(raw, root)
        if rel and rel not in seen:
            seen.add(rel)
            entries.append((rel, status))
    return entries, True


def workspace_snapshot(
    root: Path | None = None,
    *,
    explicit_files: list[str] | tuple[str, ...] | None = None,
    collect_git: bool = True,
) -> dict:
    """Collect changed file paths and a lightweight content/stat digest without importing memory.py."""
    target = Path(root) if root is not None else PROJECT_ROOT
    entries: list[tuple[str, str]] = []
    git_checked = False
    files_checked = False
    if explicit_files is not None:
        seen: set[str] = set()
        for item in explicit_files:
            rel = _normalise_rel_path(str(item), target)
            if rel and rel not in seen:
                seen.add(rel)
                entries.append((rel, ""))
        files_checked = True
    elif collect_git:
        entries, git_checked = _changed_entries_from_git(target)
        files_checked = git_checked

    files = [rel for rel, _ in entries[:MAX_CHECKPOINT_FILES]]
    state_digest = _compute_state_digest(entries, target) if files_checked else ""
    return {
        "changed_files": files,
        "changed_count": len(entries),
        "git_checked": git_checked,
        "files_checked": files_checked,
        "state_digest": state_digest,
    }


def _last_checkpoint_line(path: Path) -> dict | None:
    try:
        size = path.stat().st_size
        if size == 0:
            return None
        with path.open("rb") as handle:
            if size > 4096:
                handle.seek(size - 4096)
            chunk = handle.read().decode("utf-8", errors="ignore")
        for line in reversed(chunk.splitlines()):
            text = line.strip()
            if not text:
                continue
            obj = json.loads(text)
            return obj if isinstance(obj, dict) else None
    except Exception:
        return None
    return None


def _trim_checkpoint_file(path: Path) -> None:
    try:
        if path.stat().st_size <= MAX_CHECKPOINT_BYTES:
            return
        lines = [line for line in path.read_text(encoding="utf-8", errors="ignore").splitlines() if line.strip()]
        kept = "\n".join(lines[-KEEP_CHECKPOINT_LINES:]) + "\n"
        tmp = path.with_suffix(".jsonl.tmp")
        tmp.write_text(kept, encoding="utf-8")
        os.replace(tmp, path)
    except Exception:
        pass


def _write_checkpoint(
    payload: dict, actor: str, client: str, event: str, session: str, *, collect_git: bool = True,
) -> bool:
    if not _fast_memory_enabled(actor, client):
        return False
    raw_files = payload.get("changed_files")
    if not isinstance(raw_files, list):
        raw_files = payload.get("files")
    has_payload_files = isinstance(raw_files, list)
    snap = workspace_snapshot(
        PROJECT_ROOT,
        explicit_files=raw_files if has_payload_files else None,
        collect_git=collect_git,
    )
    files = snap["changed_files"]
    changed_count = snap["changed_count"]
    git_checked = snap["git_checked"]
    state_digest = snap["state_digest"]

    if git_checked and changed_count == 0:
        return False
    if has_payload_files and changed_count == 0:
        return False
    if not has_payload_files and not git_checked and not session:
        return False

    prev = _last_checkpoint_line(CHECKPOINT_FILE)
    if prev is not None and (
        prev.get("session_id", "") == session[:120]
        and prev.get("event", "") == event
        and prev.get("changed_files", []) == files
        and prev.get("changed_count", 0) == changed_count
        and prev.get("state_digest", "") == state_digest
    ):
        return False

    entry = {
        "ts": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
        "event": event,
        "client": client,
        "actor": _agent_key(actor) if actor else "",
        "session_id": session[:120],
        "changed_files": files,
        "changed_count": changed_count,
        "git_checked": git_checked,
        "state_digest": state_digest,
    }
    CHECKPOINT_FILE.parent.mkdir(parents=True, exist_ok=True)
    with CHECKPOINT_FILE.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(entry, ensure_ascii=False, separators=(",", ":")) + "\n")
    _trim_checkpoint_file(CHECKPOINT_FILE)
    return True


def load_context(agent: str, client: str) -> str:
    """生成要注入的文本。失败时返回空串，绝不抛给调用方。"""
    try:
        import memory

        if not memory.agent_memory_enabled(agent, client=client):
            return ""
        return memory.MemoryStore().now()
    except Exception:
        return ""


def main(
    actor_override: str | None = None,
    client_override: str | None = None,
    *,
    collect_git: bool = True,
    event_override: str | None = None,
) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")

    payload = read_stdin()
    actor = str(actor_override or payload.get("agent_name") or os.environ.get("AGENT_NAME") or "")
    client = _infer_client(payload, actor, client_override)
    event = str(payload.get("hook_event_name") or event_override or "SessionStart")
    session = str(payload.get("session_id") or "")
    if event in STOP_EVENTS:
        env_git = os.environ.get("PROJECT_MEMORY_CHECKPOINT_GIT", "").strip().casefold()
        use_git = collect_git and env_git not in ("0", "false", "no", "off")
        _write_checkpoint(payload, actor, client, event, session, collect_git=use_git)
        return 0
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

    text = load_context(actor, client)
    if not text:
        return 0

    if is_kimi:
        sys.stdout.write(text)
        if marker:
            marker_dir.mkdir(parents=True, exist_ok=True)
            marker.write_text("1", encoding="utf-8")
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
        parser = argparse.ArgumentParser(add_help=False, exit_on_error=False)
        parser.add_argument("--actor")
        parser.add_argument("--client")
        parser.add_argument("--event")
        parser.add_argument("--no-git", action="store_true")
        args, extra = parser.parse_known_args()
        raise SystemExit(
            0 if extra else main(args.actor, args.client, collect_git=not args.no_git, event_override=args.event)
        )
    except Exception:
        raise SystemExit(0)
