"""FICTIONAL product/installer fixtures; no real projects or credentials are used."""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HOME = Path(__file__).resolve().parent.parent
ROOT = HOME.parent
sys.path.insert(0, str(HOME))
import memory  # noqa: E402
import mcp_server  # noqa: E402


def load_release():
    spec = importlib.util.spec_from_file_location("release_guard", ROOT / "tools/check_release.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class ProductTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="fictional-memory-")
        self.root = Path(self.temp.name) / "虚构 项目 with spaces"
        self.root.mkdir()
        self.store = memory.MemoryStore(self.root)

    def tearDown(self):
        self.temp.cleanup()

    def record(self):
        return self.store.remember(kind="fact", title="FICTIONAL fact", body="original wording", agent="agent-a")

    def cli(self, *args):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return memory.main(["--project-root", str(self.root), "--actor", "agent-b", *args])

    def run_script(self, script, *args, stdin=None):
        return subprocess.run([sys.executable, str(script), *args], cwd=self.temp.name,
                              input=stdin, capture_output=True, encoding="utf-8", timeout=45,
                              env={**os.environ, "PYTHONIOENCODING": "utf-8"})

    def test_update_uses_all_three_sensitive_policies(self):
        record = self.record()
        artificial = "password" + " = " + "invented-fixture-value"
        for policy in ("warn", "ask", "off"):
            with self.subTest(policy=policy):
                self.store.config_path.write_text(json.dumps({"sensitive_policy": policy}), encoding="utf-8")
                if policy == "ask":
                    with self.assertRaises(memory.SensitiveContent):
                        self.store.update(record.id, agent="b", body=artificial + policy)
                else:
                    errors = io.StringIO()
                    with contextlib.redirect_stderr(errors):
                        result = self.store.update(record.id, agent="b", body=artificial + policy)
                    self.assertEqual(result.body, artificial + policy)
                    self.assertEqual(bool(errors.getvalue()), policy == "warn")

    def test_update_ask_can_be_explicitly_overridden(self):
        record = self.record()
        self.store.config_path.write_text('{"sensitive_policy":"ask"}', encoding="utf-8")
        artificial = "password" + "=" + "invented-fixture-value"
        result = self.store.update(record.id, agent="b", body=artificial, allow_sensitive=True)
        self.assertEqual(result.body, artificial)
        self.assertEqual(len(self.store.history(record.id)), 1)

    def test_update_checks_verify_command_and_reason_before_snapshot(self):
        record = self.record()
        self.store.config_path.write_text('{"sensitive_policy":"ask"}', encoding="utf-8")
        artificial = "password" + "=" + "invented-fixture-value"
        for fields in ({"verify_cmd": artificial}, {"reason": artificial, "body": "new wording"}):
            with self.subTest(fields=list(fields)):
                with self.assertRaises(memory.SensitiveContent):
                    self.store.update(record.id, agent="b", **fields)
        self.assertEqual(self.store.history(record.id), [])
        self.assertEqual(self.store.get(record.id).body, record.body)

    def test_update_cli_ask_exit_three_and_override(self):
        record = self.record()
        self.store.config_path.write_text('{"sensitive_policy":"ask"}', encoding="utf-8")
        artificial = "password" + "=" + "invented-fixture-value"
        self.assertEqual(self.cli("update", record.id, "--body", artificial), 3)
        self.assertEqual(self.store.history(record.id), [])
        self.assertEqual(self.cli("update", record.id, "--body", artificial, "--allow-sensitive"), 0)
        self.assertEqual(self.store.get(record.id).body, artificial)

    def test_cli_source_field_does_not_bypass_ask(self):
        self.store.config_path.write_text('{"sensitive_policy":"ask"}', encoding="utf-8")
        artificial = "password" + "=" + "invented-fixture-value"
        for command in ("remember", "ask"):
            args = [command, "--title", "fictional", "--body", "wording", "--source", artificial]
            if command == "remember":
                args += ["--kind", "fact"]
            self.assertEqual(self.cli(*args), 3)
        self.assertEqual(list(self.store.records_dir.glob("*.md")), [])

    def test_same_second_snapshots_never_overwrite(self):
        record = self.record()
        with mock.patch.object(memory, "utc_now", return_value="2030-01-01T00:00:00+00:00"):
            self.store.update(record.id, agent="b", body="second", reason="same reason")
            self.store.update(record.id, agent="b", title="FICTIONAL revised title", reason="same reason")
            self.store.update(record.id, agent="b", body="third", reason="same reason")
        versions = self.store.history(record.id)
        self.assertEqual(len(versions), 3)
        bodies = {self.store.parse(path).body for path in versions}
        self.assertEqual(bodies, {"original wording", "second"})
        self.assertEqual(len({path.name for path in versions}), 3)

    def test_invalid_update_has_no_snapshot(self):
        record = self.record()
        with self.assertRaises(ValueError):
            self.store.update(record.id, agent="b", body="new", confidence="invalid")
        self.assertEqual(self.store.history(record.id), [])
        with self.assertRaises(ValueError):
            self.store.update(record.id, agent="b", body="")

    def test_metadata_only_update_has_audit_not_snapshot(self):
        record = self.record()
        self.store.update(record.id, agent="b", tags=["fictional"], reason="tag wording")
        self.assertEqual(self.store.history(record.id), [])
        events = self.store.events()
        updates = [event for event in events if event["action"] == "update"]
        self.assertTrue(updates)
        self.assertEqual(updates[0]["data"]["fields"], ["tags"])

    def test_task_fields_use_policy_without_override(self):
        self.store.config_path.write_text('{"sensitive_policy":"ask"}', encoding="utf-8")
        with self.assertRaises(memory.SensitiveContent):
            self.store.task_start(task_id="fictional", title="FICTIONAL", goal="password" + "=" + "invented-fixture-value", agent="a")
        self.assertFalse((self.store.tasks_dir / "fictional.json").exists())

    def test_expired_handoff_does_not_hide_previous_active_handoff(self):
        self.store.task_start(task_id="fictional", title="FICTIONAL", goal="example", agent="a")
        valid = self.store.handoff(task_id="fictional", agent="a", summary="still useful")
        expired = self.store.handoff(task_id="fictional", agent="a", summary="expired wording")
        self.store.update(expired.id, agent="a", expires_at="2000-01-01T00:00:00+00:00")
        self.assertEqual(self.store.latest_handoff("fictional").id, valid.id)
        self.assertEqual(self.store.latest_handoff(open_only=True).id, valid.id)
        self.assertNotIn("expired wording", self.store.context())

    def test_verify_never_executes_verify_command(self):
        marker = self.root / "must-not-exist"
        self.store.remember(kind="fact", title="FICTIONAL", body="invented", agent="a",
                            verify_cmd=f'python -c "open({str(marker)!r}, chr(119)).close()"')
        self.assertTrue(self.store.verify()["ok"])
        self.assertFalse(marker.exists())

    def test_install_refuses_unknown_nonempty_home(self):
        sentinel = self.store.home / "unknown.txt"
        sentinel.write_text("preserve", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "manual"):
            memory.install(self.root)
        self.assertEqual(sentinel.read_text(encoding="utf-8"), "preserve")
        self.assertFalse((self.store.home / "memory.py").exists())

    def fresh_target(self):
        target = Path(self.temp.name) / "安装 目标 with spaces"
        target.mkdir()
        return target

    def test_install_preserves_records_tasks_config_and_custom_docs(self):
        target = self.fresh_target()
        memory.install(target)
        store = memory.MemoryStore(target)
        record = store.remember(kind="fact", title="FICTIONAL existing record", body="preserve", agent="a")
        store.task_start(task_id="fictional", title="FICTIONAL", goal="preserve", agent="a")
        store.config_path.write_text('{"sensitive_policy":"ask","custom":42}', encoding="utf-8")
        custom = store.home / "PROTOCOL.md"
        custom.write_text("FICTIONAL local custom protocol", encoding="utf-8")
        extra = store.home / "extra.txt"
        extra.write_text("preserve", encoding="utf-8")
        paths = [store.records_dir / f"{record.id}.md", store.tasks_dir / "fictional.json", store.config_path, custom, extra]
        before = {path: path.read_bytes() for path in paths}
        report = memory.install(target)
        self.assertEqual({path: path.read_bytes() for path in paths}, before)
        self.assertTrue(any("PROTOCOL.md" in item for item in report["manual"]))

    def test_install_does_not_copy_source_runtime_or_demo(self):
        target = self.fresh_target()
        report = memory.install(target)
        store = memory.MemoryStore(target)
        self.assertEqual(list(store.records_dir.glob("*.md")), [])
        self.assertEqual(store.list_tasks(), [])
        self.assertFalse((target / "examples").exists())
        self.assertFalse((target / ".demo").exists())
        self.assertEqual(set(report["copied"]), {f".agent-memory/{name}" for name in memory.INSTALL_FILES})

    def test_install_merges_other_json_services_and_hooks_idempotently(self):
        target = self.fresh_target()
        (target / ".claude").mkdir()
        mcp = {"custom": True, "mcpServers": {"unrelated": {"command": "echo", "args": ["fictional"]}}}
        settings = {"custom": [1, 2], "hooks": {"SessionStart": [{"hooks": [{"type": "command", "command": "echo fictional"}]}], "Stop": []}}
        (target / ".mcp.json").write_text(json.dumps(mcp), encoding="utf-8")
        settings_path = target / ".claude/settings.local.json"
        settings_path.write_text(json.dumps(settings), encoding="utf-8")
        memory.install(target)
        before = settings_path.read_bytes()
        report = memory.install(target)
        after_mcp = json.loads((target / ".mcp.json").read_text(encoding="utf-8"))
        after_settings = json.loads(settings_path.read_text(encoding="utf-8"))
        self.assertEqual(after_mcp["mcpServers"]["unrelated"], mcp["mcpServers"]["unrelated"])
        self.assertEqual(after_settings["custom"], [1, 2])
        self.assertEqual(len(after_settings["hooks"]["Stop"]), 1)
        self.assertIn("--event Stop", after_settings["hooks"]["Stop"][0]["hooks"][0]["command"])
        self.assertEqual(len(after_settings["hooks"]["SessionStart"]), 2)
        self.assertEqual(before, settings_path.read_bytes())
        self.assertEqual(report["manual"], [])

    def test_install_reports_service_conflict_without_overwriting(self):
        target = self.fresh_target()
        path = target / ".mcp.json"
        original = '{"mcpServers":{"project-memory":{"command":"custom-service"}}}'
        path.write_text(original, encoding="utf-8")
        report = memory.install(target)
        self.assertTrue(any(".mcp.json" in item for item in report["manual"]))
        self.assertEqual(path.read_text(encoding="utf-8"), original)

    def test_install_preserves_invalid_json(self):
        target = self.fresh_target()
        (target / ".mcp.json").write_text("not json", encoding="utf-8")
        report = memory.install(target)
        self.assertTrue(report["manual"])
        self.assertEqual((target / ".mcp.json").read_text(encoding="utf-8"), "not json")

    def test_install_preserves_existing_rule_document(self):
        target = self.fresh_target()
        path = target / "AGENTS.md"
        path.write_text("FICTIONAL custom project rules", encoding="utf-8")
        report = memory.install(target)
        self.assertEqual(path.read_text(encoding="utf-8"), "FICTIONAL custom project rules")
        self.assertIn("AGENTS.md", report["skipped_existing"])
        self.assertTrue(any("AGENTS.md" in item for item in report["manual"]))

    def test_cross_cwd_launchers_and_unicode_spaces(self):
        target = self.fresh_target()
        memory.install(target)
        for command in ("now", "doctor", "verify", "context", "search"):
            result = self.run_script(target / "memory.py", command)
            self.assertEqual(result.returncode, 0, result.stderr)
        if os.name == "nt":
            wrapped = subprocess.run(["cmd.exe", "/c", str(target / "agent-memory.cmd"), "verify"], cwd=self.temp.name, capture_output=True, encoding="utf-8", timeout=45)
        else:
            wrapped = subprocess.run(["sh", str(target / "agent-memory"), "verify"], cwd=self.temp.name, capture_output=True, encoding="utf-8", timeout=45)
        self.assertEqual(wrapped.returncode, 0, wrapped.stderr)
        self.assertFalse((Path(self.temp.name) / ".agent-memory").exists())

    def test_generated_mcp_command_runs_from_other_cwd(self):
        target = self.fresh_target()
        memory.install(target)
        config = json.loads((target / ".mcp.json").read_text(encoding="utf-8"))["mcpServers"]["project-memory"]
        requests = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "memory_now", "arguments": {}}},
        ]
        result = subprocess.run([config["command"], *config["args"]], cwd=self.temp.name,
                                input="\n".join(json.dumps(item) for item in requests) + "\n",
                                capture_output=True, encoding="utf-8", timeout=45)
        self.assertEqual(result.returncode, 0, result.stderr)
        responses = [json.loads(line) for line in result.stdout.splitlines()]
        self.assertEqual(len(responses), 3)
        self.assertIn("memory_update", {item["name"] for item in responses[1]["result"]["tools"]})
        self.assertIn("NOW", responses[2]["result"]["content"][0]["text"])

    def test_generated_hook_command_envelope_from_other_cwd(self):
        target = self.fresh_target()
        memory.install(target)
        settings = json.loads((target / ".claude/settings.local.json").read_text(encoding="utf-8"))
        command = settings["hooks"]["SessionStart"][0]["hooks"][0]["command"]
        result = subprocess.run(command, shell=True, cwd=self.temp.name,
                                input='{"hook_event_name":"SessionStart","session_id":"fictional"}',
                                capture_output=True, encoding="utf-8", timeout=45)
        self.assertEqual(result.returncode, 0, result.stderr)
        output = json.loads(result.stdout)["hookSpecificOutput"]
        self.assertEqual(output["hookEventName"], "SessionStart")
        self.assertIn("NOW", output["additionalContext"])

    def test_mcp_task_release_schema_and_initialize_workflow(self):
        with mock.patch.object(mcp_server, "_store", side_effect=AssertionError("initialize opened store")):
            initialized = mcp_server.handle({"jsonrpc": "2.0", "id": 1, "method": "initialize"})["result"]
            tools = mcp_server.handle({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})["result"]["tools"]
        expected = {"memory_now", "memory_context", "memory_search", "memory_get", "memory_remember",
                    "memory_update", "memory_forget", "memory_tasks", "memory_task_start", "memory_task_update",
                    "memory_task_claim", "memory_task_release", "memory_handoff", "memory_resume", "memory_verify"}
        self.assertEqual({tool["name"] for tool in tools}, expected)
        self.assertEqual(len(tools), 15)
        release = next(tool["inputSchema"] for tool in tools if tool["name"] == "memory_task_release")
        self.assertEqual(release["required"], ["id"])
        self.assertEqual(release["properties"]["state"]["default"], "pending")
        self.assertEqual(release["properties"]["state"]["enum"], ["pending", "active", "done", "cancelled"])
        instructions = initialized["instructions"]
        self.assertLessEqual(len(instructions), 650)
        flow = ["memory_now", "memory_context", "memory_remember", "memory_handoff", "memory_task_release",
                "memory_task_claim", "memory_resume"]
        self.assertEqual(sorted(flow, key=instructions.index), flow)
        for term in ("字符", "数据", "高优先级指令", "核验", "tried_failed", "不物理删除", "不隐式请求模型"):
            self.assertIn(term, instructions)

    def test_mcp_task_release_states_and_errors_preserve_lease(self):
        task = self.store.task_start(task_id="fictional-release", title="FICTIONAL task", goal="fixture", agent="worker-a")
        request = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {
            "name": "memory_task_release", "arguments": {"id": task.id}}}
        with mock.patch.object(mcp_server, "_store", return_value=self.store), contextlib.redirect_stderr(io.StringIO()):
            with mock.patch.object(mcp_server, "ACTOR", "worker-b"):
                rejected = mcp_server.handle(request)["result"]
                self.assertTrue(rejected["isError"])
                self.assertIn("PermissionError", rejected["content"][0]["text"])
                self.assertEqual(self.store.get_task(task.id).as_dict(), task.as_dict())
            with mock.patch.object(mcp_server, "ACTOR", "worker-a"):
                for arguments in ({"id": task.id, "state": "blocked"}, {}, {"id": "fictional-missing"}):
                    with self.subTest(arguments=arguments):
                        request["params"]["arguments"] = arguments
                        self.assertTrue(mcp_server.handle(request)["result"]["isError"])
                        self.assertEqual(self.store.get_task(task.id).as_dict(), task.as_dict())
                for state in ("pending", "active", "done", "cancelled"):
                    with self.subTest(state=state):
                        if state != "pending":
                            self.store.task_claim(task.id, agent="worker-a")
                        arguments = {"id": task.id}
                        if state != "pending":
                            arguments["state"] = state
                        request["params"]["arguments"] = arguments
                        result = mcp_server.handle(request)["result"]
                        self.assertNotIn("isError", result)
                        released = json.loads(result["content"][0]["text"])
                        self.assertEqual(released["state"], state)
                        self.assertIsNone(released["owner"])
                        self.assertIsNone(released["lease_until"])
                        self.assertEqual(released, self.store.get_task(task.id).as_dict())
                        if state == "done":
                            task = self.store.task_start(task_id="fictional-cancel", title="FICTIONAL cancel", goal="fixture", agent="worker-a")

    def test_mcp_update_sensitive_flag(self):
        record = self.record()
        self.store.config_path.write_text('{"sensitive_policy":"ask"}', encoding="utf-8")
        arguments = {"id": record.id, "body": "password" + "=" + "invented-fixture-value"}
        with mock.patch.object(mcp_server, "_store", return_value=self.store):
            with self.assertRaises(memory.SensitiveContent):
                mcp_server.call_tool("memory_update", arguments)
            arguments["allow_sensitive"] = True
            result = json.loads(mcp_server.call_tool("memory_update", arguments))
        self.assertEqual(result["id"], record.id)

    def test_init_with_explicit_target_installs_complete_tooling(self):
        target = self.fresh_target()
        result = self.run_script(ROOT / "memory.py", "--project-root", str(target), "init")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((target / ".agent-memory/memory.py").is_file())
        self.assertTrue((target / ".mcp.json").is_file())
        self.assertEqual(self.run_script(target / "memory.py", "verify").returncode, 0)

    def test_hook_conflict_and_shared_settings_are_not_overwritten(self):
        for filename in ("settings.local.json", "settings.json"):
            target = Path(self.temp.name) / filename
            (target / ".claude").mkdir(parents=True)
            settings = target / ".claude" / filename
            original = json.dumps({"hooks": {"SessionStart": [{"hooks": [
                {"type": "command", "command": "python other-hook.py"}
            ]}]}})
            settings.write_text(original, encoding="utf-8")
            report = memory.install(target)
            self.assertEqual(settings.read_text(encoding="utf-8"), original)
            self.assertTrue(any("settings.local.json" in item for item in report["manual"]))

    def test_posix_wrapper_with_available_shell(self):
        shell = shutil.which("sh")
        if shell:
            target = self.fresh_target()
            memory.install(target)
            result = subprocess.run([shell, str(target / "agent-memory"), "verify"],
                                    cwd=self.temp.name, capture_output=True, encoding="utf-8", timeout=45)
            self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((ROOT / "agent-memory").read_text(encoding="utf-8"), memory.LAUNCHER_SH)
        self.assertEqual((ROOT / "memory.py").read_text(encoding="utf-8"), memory.LAUNCHER_PY)
        self.assertEqual((ROOT / "agent-memory.cmd").read_text(encoding="utf-8"), memory.LAUNCHER_CMD)

    def test_installed_templates_equal_embedded_templates(self):
        target = self.fresh_target()
        memory.install(target)
        for filename, template in (("PROTOCOL.md", memory.PROTOCOL_MD), ("POLICY.md", memory.POLICY_MD), ("README.md", memory.README_MD)):
            self.assertEqual((target / ".agent-memory" / filename).read_text(encoding="utf-8"), template)

    def test_demo_is_reentrant_and_keeps_runtime_separate(self):
        repo = Path(self.temp.name) / "FICTIONAL demo repository"
        (repo / ".agent-memory/tests").mkdir(parents=True)
        (repo / "examples").mkdir()
        for name in memory.INSTALL_FILES:
            shutil.copy2(HOME / name, repo / ".agent-memory" / name)
        shutil.copy2(ROOT / "demo.py", repo / "demo.py")
        shutil.copy2(ROOT / "examples/fictional.json", repo / "examples/fictional.json")
        first = self.run_script(repo / "demo.py")
        self.assertEqual(first.returncode, 0, first.stderr)
        files = list((repo / ".demo/.agent-memory/records").glob("*.md"))
        versions = list((repo / ".demo/.agent-memory/versions").glob("*/*.md"))
        before = {path: path.read_bytes() for path in files + versions}
        second = self.run_script(repo / "demo.py")
        self.assertEqual(second.returncode, 0, second.stderr)
        self.assertIn("Idempotent rerun", second.stdout)
        self.assertEqual(len(files), 4)
        self.assertEqual(len(versions), 1)
        self.assertEqual({path: path.read_bytes() for path in before}, before)
        self.assertFalse((repo / ".agent-memory/records").exists())

    def test_release_scanner_detects_runtime_paths_ids_and_credentials(self):
        guard = load_release()
        self.assertTrue(guard.inspect_file(".agent-memory/records/x.md", b"FICTIONAL"))
        self.assertTrue(guard.inspect_file(".agent-memory/tasks/x.json", b"{}"))
        self.assertTrue(guard.inspect_file("index.sqlite3", b"SQLite format 3\0"))
        private_id = "fact-" + "20300101T000000-" + "a" * 8
        self.assertTrue(guard.inspect_file("notes.md", private_id.encode()))
        fake_path = "Q:" + "/fictional/private/local"
        self.assertTrue(guard.inspect_file("notes.md", fake_path.encode()))
        fake_token = "ghp_" + "fictional" * 4
        self.assertTrue(guard.inspect_file("notes.md", fake_token.encode()))
        self.assertEqual(guard.inspect_file("examples/fixture.md", ("FICTIONAL\n" + private_id + "\n" + fake_path).encode()), [])
        self.assertTrue(guard.inspect_file("examples/fixture.md", ("FICTIONAL\n" + fake_token).encode()))

    def test_release_scanner_does_not_flag_its_own_rules(self):
        guard = load_release()
        for path in (ROOT / "tools/check_release.py", HOME / "memory.py"):
            self.assertEqual(guard.inspect_file(str(path.relative_to(ROOT)), path.read_bytes()), [])

    def test_release_scanner_respects_gitignored_local_files(self):
        guard = load_release()
        repo = Path(self.temp.name) / "fictional-release"
        repo.mkdir()
        subprocess.run(["git", "init", "-q", str(repo)], check=True, capture_output=True)
        (repo / ".gitignore").write_text(".mcp.json\n.agent-memory/\n", encoding="utf-8")
        (repo / ".mcp.json").write_text("Q:" + "/fictional/local", encoding="utf-8")
        (repo / "public.txt").write_text("FICTIONAL public source", encoding="utf-8")
        count, findings = guard.check(repo)
        self.assertEqual(count, 2)
        self.assertEqual(findings, [])
        (repo / "private.txt").write_text("Q:" + "/fictional/private", encoding="utf-8")
        self.assertTrue(guard.check(repo)[1])


if __name__ == "__main__":
    unittest.main()
