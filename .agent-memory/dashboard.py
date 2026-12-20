"""Loopback-only HTTP view and access controls for the project memory."""
from __future__ import annotations

import json
import secrets
import sqlite3
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import memory  # noqa: E402

MAX_RECORDS = 500


def state(store: memory.MemoryStore) -> dict:
    access = store.config()["memory_access"]
    maintenance = store.maintenance()
    now = memory.utc_now()
    with store._connect() as connection:
        rows = connection.execute(
            "SELECT * FROM records ORDER BY updated_at DESC, id DESC LIMIT ?", (MAX_RECORDS,)
        ).fetchall()
        totals = connection.execute(
            "SELECT status, COUNT(*) AS count FROM records GROUP BY status"
        ).fetchall()
        active_total = connection.execute(
            "SELECT COUNT(*) FROM records WHERE status = 'active' "
            "AND (expires_at IS NULL OR expires_at = '' OR expires_at > ?)", (now,),
        ).fetchone()[0]
    records = []
    for row in rows:
        item = store._row_to_record(row).as_dict()
        if item["status"] == "active" and item.get("expires_at") and item["expires_at"] <= now:
            item["status"] = "expired"
        item.pop("file_hashes", None)
        item.pop("content_hash", None)
        records.append(item)

    archive_paths = sorted(
        store.archive_dir.glob("*.md"),
        key=lambda path: path.stat().st_mtime,
        reverse=True,
    )
    archived_records = []
    for path in archive_paths[:MAX_RECORDS]:
        try:
            record = store.parse(path)
        except (OSError, ValueError, KeyError, TypeError):
            continue
        item = record.as_dict()
        item["status"] = "archived"
        item["archived"] = True
        item.pop("file_hashes", None)
        item.pop("content_hash", None)
        archived_records.append(item)
    records.extend(archived_records)
    records.sort(key=lambda item: item.get("updated_at", ""), reverse=True)
    records = records[:MAX_RECORDS]

    global_enabled = access["enabled"]
    configured_agents = access["agents"]
    agents = []
    for name in store.agent_names():
        paused = configured_agents.get(name, {}).get("enabled") is False
        agents.append({
            "id": name,
            "mode": "off" if paused else "inherit",
            "configured": name in configured_agents,
            "enabled": global_enabled and not paused,
        })

    tasks = [
        {
            "id": task.id,
            "title": task.title,
            "goal": task.goal,
            "state": task.state,
            "owner": task.owner,
            "summary": task.summary,
            "next_action": task.next_action,
            "updated_at": task.updated_at,
            "scope": task.scope,
            "revision": task.revision,
            "lease_until": task.lease_until,
            "lease_expired": bool(task.lease_until and task.lease_until <= now),
        }
        for task in store.list_tasks()
    ]
    events = [
        {key: event[key] for key in ("created_at", "actor", "action", "entity")}
        for event in store.events(40)
    ]
    return {
        "project": str(store.root),
        "project_enabled": global_enabled,
        "total_records": sum(int(item["count"]) for item in totals) + len(archive_paths),
        "active_records": int(active_total),
        "record_counts": {
            **{item["status"]: int(item["count"]) for item in totals},
            "archived": len(archive_paths),
        },
        "records_shown": len(records),
        "record_limit": MAX_RECORDS,
        "scopes": maintenance["by_scope"],
        "scope_registry": maintenance["scope_registry"],
        "maintenance": maintenance,
        "records": records,
        "tasks": tasks,
        "events": events,
        "agents": agents,
    }


def make_handler(root: Path, token: str):
    class Handler(BaseHTTPRequestHandler):
        server_version = "ProjectMemory/1"

        def log_message(self, format: str, *args) -> None:
            return

        def _local_request(self, *, require_token: bool = False) -> bool:
            host_header = self.headers.get("Host", "").casefold()
            allowed_hosts = {f"127.0.0.1:{self.server.server_port}",
                             f"localhost:{self.server.server_port}"}
            if host_header not in allowed_hosts:
                self.send_error(403, "Loopback host required")
                return False
            origin = self.headers.get("Origin")
            if origin and origin != f"http://{host_header}":
                self.send_error(403, "Same-origin request required")
                return False
            if require_token and not secrets.compare_digest(
                self.headers.get("X-Project-Memory-Token", ""), token
            ):
                self.send_error(403, "Dashboard token required")
                return False
            return True

        def _send(self, status: int, content_type: str, body: bytes) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; style-src 'self' 'unsafe-inline'; "
                "script-src 'self'; connect-src 'self'; "
                "base-uri 'none'; frame-ancestors 'none'",
            )
            self.end_headers()
            self.wfile.write(body)

        def _json(self, status: int, value: object) -> None:
            body = json.dumps(value, ensure_ascii=False).encode("utf-8")
            self._send(status, "application/json; charset=utf-8", body)

        def do_GET(self) -> None:
            if not self._local_request():
                return
            route = urlsplit(self.path).path
            if route == "/favicon.ico":
                self._send(204, "image/x-icon", b"")
                return
            if route in {"/", "/index.html", "/dashboard.html"}:
                try:
                    html = (HERE / "dashboard.html").read_text(encoding="utf-8")
                except OSError:
                    self.send_error(404, "Dashboard HTML is missing")
                    return
                html = html.replace("__PROJECT_MEMORY_TOKEN__", token)
                self._send(200, "text/html; charset=utf-8", html.encode("utf-8"))
                return
            if route == "/dashboard.js":
                try:
                    script = (HERE / "dashboard.js").read_bytes()
                except OSError:
                    self.send_error(404, "Dashboard script is missing")
                    return
                self._send(200, "text/javascript; charset=utf-8", script)
                return
            if route == "/api/state":
                if not self._local_request(require_token=True):
                    return
                try:
                    self._json(200, state(memory.MemoryStore(root)))
                except (OSError, ValueError, KeyError, sqlite3.Error) as error:
                    self._json(500, {"error": f"{type(error).__name__}: {error}"})
                return
            self.send_error(404)

        def do_POST(self) -> None:
            if not self._local_request(require_token=True):
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= 4096:
                    raise ValueError("Request body must be between 1 and 4096 bytes")
                payload = json.loads(self.rfile.read(length))
                if not isinstance(payload, dict):
                    raise ValueError("JSON body must be an object")
                store = memory.MemoryStore(root)
                route = urlsplit(self.path).path
                if route == "/api/project":
                    enabled = payload.get("enabled")
                    if not isinstance(enabled, bool):
                        raise ValueError("enabled must be a boolean")
                    store.set_memory_access(enabled)
                elif route == "/api/agents":
                    action = payload.get("action", "set")
                    name = memory.checked_agent(payload.get("id", ""))
                    if action == "remove":
                        store.set_memory_access(None, agent=name, action="remove")
                    elif action == "set":
                        enabled = payload["enabled"]
                        if enabled is not None and not isinstance(enabled, bool):
                            raise ValueError("enabled must be a boolean or null")
                        store.set_memory_access(enabled, agent=name)
                    elif action == "add":
                        store.set_memory_access(None, agent=name, action="add")
                    else:
                        raise ValueError("Unknown agent action")
                elif route == "/api/records/review":
                    record_id = str(payload.get("id", "")).strip()
                    if not record_id or payload.get("confirmed") is not True:
                        raise ValueError("必须在人工检查内容后明确确认复核")
                    store.mark_verified(record_id, agent="dashboard-user")
                else:
                    self.send_error(404)
                    return
                self._json(200, state(store))
            except (OSError, ValueError, TypeError, KeyError, sqlite3.Error) as error:
                self._json(400, {"error": f"{type(error).__name__}: {error}"})

    return Handler


def serve(project_root: str | Path | None, port: int) -> None:
    if memory.isolated_session():
        raise PermissionError("本次启动已停用项目记忆，请在普通终端启动控制台")
    root = Path(project_root).resolve() if project_root else HERE.parent.resolve()
    if not root.is_dir():
        raise ValueError(f"Project directory does not exist: {root}")
    memory.MemoryStore(root)
    token = secrets.token_urlsafe(24)
    server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(root, token))
    print(f"Project memory dashboard for {root}")
    print(f"Open http://127.0.0.1:{server.server_port}/")
    print("Only this computer can connect. Press Ctrl+C to stop.", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
