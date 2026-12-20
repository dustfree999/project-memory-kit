"""FICTIONAL tests for project, per-client and one-process memory access."""
from __future__ import annotations

import contextlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from unittest import mock

HOME = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HOME))
import memory
import mcp_server


class MemoryAccessTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="fictional-memory-access-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        self.store = memory.MemoryStore(self.root)

    def test_agent_switch_is_independent_from_project_and_other_clients(self):
        self.store.set_memory_access(False, agent="Codex")
        self.assertFalse(memory.agent_memory_enabled("worker-a", self.root, client="codex-cli"))
        self.assertTrue(memory.agent_memory_enabled("worker-b", self.root, client="claude-code"))

        self.store.set_memory_access(False)
        self.assertFalse(memory.agent_memory_enabled("worker-b", self.root, client="claude-code"))
        self.store.set_memory_access(True)
        self.assertFalse(memory.agent_memory_enabled("worker-a", self.root, client="codex"))
        self.assertTrue(memory.agent_memory_enabled("worker-b", self.root, client="claude"))

    def test_corrupt_policy_fails_closed_without_replacing_configuration(self):
        self.store.config_path.write_text("{ invalid", encoding="utf-8")
        before = self.store.config_path.read_bytes()
        with self.assertRaises(ValueError):
            memory.agent_memory_enabled("codex", self.root)
        with self.assertRaises(ValueError):
            self.store.set_memory_access(False)
        self.assertEqual(self.store.config_path.read_bytes(), before)

    def test_cli_denies_access_before_opening_memory_store(self):
        cold_root = self.root / "cold"
        home = cold_root / ".agent-memory"
        home.mkdir(parents=True)
        (home / "config.json").write_text(
            '{"memory_access":{"agents":{"codex":false}}}', encoding="utf-8")
        errors = io.StringIO()
        with mock.patch.object(memory, "MemoryStore", side_effect=AssertionError("store was opened")):
            with contextlib.redirect_stderr(errors):
                status = memory.main([
                    "--project-root", str(cold_root), "--client", "codex", "now",
                ])
        self.assertEqual(status, 2)
        self.assertIn("已暂停", errors.getvalue())
        self.assertEqual([p.name for p in home.iterdir()], ["config.json"])

    def test_one_process_override_denies_reads_without_changing_project_policy(self):
        cold_root = self.root / "cold"
        with mock.patch.dict(os.environ, {"PROJECT_MEMORY_MODE": "off"}):
            with mock.patch.object(memory, "MemoryStore", side_effect=AssertionError("store was opened")):
                errors = io.StringIO()
                with contextlib.redirect_stderr(errors):
                    status = memory.main(["--project-root", str(cold_root), "now"])
        self.assertEqual(status, 2)
        self.assertIn("本次启动", errors.getvalue())
        self.assertTrue(memory.agent_memory_enabled("worker-a", cold_root))
        self.assertFalse(cold_root.exists())

    def test_shared_mcp_config_matches_the_connecting_client(self):
        servers = memory._clients()
        shared = servers.server(self.root, "claude-code")
        self.assertEqual(shared, servers.server(self.root, "copilot"))
        self.assertNotIn("PROJECT_MEMORY_CLIENT", shared["env"])
        self.assertNotIn("AGENT_NAME", shared["env"])
        with (mock.patch.dict(os.environ, shared["env"], clear=True),
              mock.patch.object(memory, "project_path", return_value=self.root),
              mock.patch.object(mcp_server, "CLIENT", ""),
              mock.patch.object(mcp_server, "ACTOR", "fixture-worker")):
            for paused, other in (("claude-code", "copilot"), ("copilot", "claude-code")):
                self.store.set_memory_access(False, agent=paused)
                self.store.set_memory_access(None, agent=other)
                for name, profile in (("Claude Code", "claude-code"), ("GitHub Copilot CLI", "copilot")):
                    with self.subTest(paused=paused, client=name):
                        mcp_server.handle({"id": 1, "method": "initialize",
                                           "params": {"clientInfo": {"name": name}}})
                        tools = mcp_server.handle({"id": 2, "method": "tools/list"})
                        self.assertEqual(bool(tools["result"]["tools"]), profile != paused)

    def test_mcp_hides_all_surfaces_and_blocks_cached_direct_calls(self):
        previous_client = mcp_server.CLIENT
        previous_actor = mcp_server.ACTOR
        try:
            mcp_server.CLIENT = "codex"
            mcp_server.ACTOR = "worker-a"
            with (
                mock.patch.object(memory, "agent_memory_enabled", return_value=False),
                mock.patch.object(mcp_server, "_store", side_effect=AssertionError("store was opened")),
            ):
                initialized = mcp_server.handle({
                    "jsonrpc": "2.0", "id": 1, "method": "initialize",
                    "params": {"clientInfo": {"name": "Codex CLI"}},
                })["result"]
                tools = mcp_server.handle({
                    "jsonrpc": "2.0", "id": 2, "method": "tools/list",
                })["result"]["tools"]
                resources = mcp_server.handle({
                    "jsonrpc": "2.0", "id": 3, "method": "resources/list",
                })["result"]["resources"]
                read = mcp_server.handle({
                    "jsonrpc": "2.0", "id": 4, "method": "resources/read",
                    "params": {"uri": "memory://now"},
                })
                call = mcp_server.handle({
                    "jsonrpc": "2.0", "id": 5, "method": "tools/call",
                    "params": {"name": "memory_now", "arguments": {}},
                })["result"]
            self.assertIn("已暂停", initialized["instructions"])
            self.assertEqual(tools, [])
            self.assertEqual(resources, [])
            self.assertEqual(read["error"]["code"], -32002)
            self.assertTrue(call["isError"])
        finally:
            mcp_server.CLIENT = previous_client
            mcp_server.ACTOR = previous_actor

    def test_dashboard_state_and_api_keep_rules_and_record_data(self):
        import dashboard

        self.store.remember(
            kind="fact", title="FICTIONAL dashboard marker",
            body="FICTIONAL record body", agent="fixture",
        )
        self.store.set_memory_access(False, agent="codex")
        result = dashboard.state(self.store)
        self.assertEqual(result["total_records"], 1)
        self.assertEqual(result["active_records"], 1)
        self.assertEqual(result["agents"][0]["id"], "codex")
        self.assertEqual(result["agents"][0]["mode"], "off")

    def test_dashboard_includes_archived_records(self):
        import dashboard

        record = self.store.remember(
            kind="note", title="FICTIONAL archived marker",
            body="FICTIONAL archived body", agent="fixture",
        )
        original = self.store.records_dir / f"{record.id}.md"
        archived = self.store.archive_dir / original.name
        archived.write_bytes(original.read_bytes())
        original.unlink()
        with self.store._connect() as connection:
            connection.execute("DELETE FROM records WHERE id = ?", (record.id,))

        result = dashboard.state(self.store)
        self.assertEqual(result["total_records"], 1)
        self.assertEqual(result["record_counts"]["archived"], 1)
        self.assertEqual(result["records"][0]["status"], "archived")

    def test_dashboard_exposes_review_queue_and_human_confirmation(self):
        import dashboard

        source = self.root / "src"
        source.mkdir()
        target = source / "entry.py"
        target.write_text("v1", encoding="utf-8")
        record = self.store.remember(
            kind="fact", title="FICTIONAL endpoint", body="FICTIONAL route A",
            agent="fixture", applies_to=["src/*.py"], client="codex",
            session_id="fixture-session",
        )
        target.write_text("v2", encoding="utf-8")

        snapshot = dashboard.state(self.store)
        row = next(item for item in snapshot["records"] if item["id"] == record.id)
        self.assertEqual(row["status"], "needs_review")
        self.assertEqual(snapshot["maintenance"]["counts"]["needs_review"], 1)
        self.assertEqual(row["client"], "codex")
        self.assertEqual(row["session_id"], "fixture-session")

        server = ThreadingHTTPServer(
            ("127.0.0.1", 0), dashboard.make_handler(self.root, "fixture-token"),
        )
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join, 2)
        self.addCleanup(server.shutdown)
        origin = f"http://127.0.0.1:{server.server_port}"
        request = Request(
            f"{origin}/api/records/review",
            data=json.dumps({"id": record.id, "confirmed": True}).encode(),
            headers={
                "Origin": origin,
                "X-Project-Memory-Token": "fixture-token",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        with urlopen(request, timeout=5) as response:
            reviewed = json.loads(response.read())
        row = next(item for item in reviewed["records"] if item["id"] == record.id)
        self.assertEqual(row["status"], "active")

    def test_dashboard_review_requires_explicit_confirmation(self):
        import dashboard

        record = self.store.remember(
            kind="fact", title="FICTIONAL review gate", body="FICTIONAL body", agent="fixture",
        )
        server = ThreadingHTTPServer(
            ("127.0.0.1", 0), dashboard.make_handler(self.root, "fixture-token"),
        )
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join, 2)
        self.addCleanup(server.shutdown)
        origin = f"http://127.0.0.1:{server.server_port}"
        request = Request(
            f"{origin}/api/records/review",
            data=json.dumps({"id": record.id, "confirmed": False}).encode(),
            headers={
                "Origin": origin,
                "X-Project-Memory-Token": "fixture-token",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        with self.assertRaises(HTTPError) as rejected:
            urlopen(request, timeout=5)
        self.assertEqual(rejected.exception.code, 400)

    def test_dashboard_requires_token_and_persists_control_changes(self):
        import dashboard

        server = ThreadingHTTPServer(("127.0.0.1", 0), dashboard.make_handler(self.root, "fixture-token"))
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join, 2)
        self.addCleanup(server.shutdown)
        origin = f"http://127.0.0.1:{server.server_port}"

        page = urlopen(origin, timeout=5).read().decode("utf-8")
        self.assertIn('content="fixture-token"', page)
        with self.assertRaises(HTTPError) as denied:
            urlopen(f"{origin}/api/state", timeout=5)
        self.assertEqual(denied.exception.code, 403)

        request = Request(
            f"{origin}/api/agents",
            data=json.dumps({"id": "Codex", "action": "set", "enabled": False}).encode(),
            headers={
                "Origin": origin,
                "X-Project-Memory-Token": "fixture-token",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        with urlopen(request, timeout=5) as response:
            state = json.loads(response.read())
        self.assertEqual(state["agents"][0]["id"], "codex")
        self.assertEqual(state["agents"][0]["mode"], "off")
        self.assertFalse(memory.agent_memory_enabled("worker-a", self.root, client="codex"))


if __name__ == "__main__":
    unittest.main()
