"""离线客户端适配测试；项目、记忆、home 和重定向均为临时虚构夹具。"""
from __future__ import annotations

import contextlib
import errno
import io
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HOME = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HOME))
import memory  # noqa: E402

clients = memory._clients()


class ClientTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="fictional-client-")
        self.addCleanup(temporary.cleanup)
        self.workspace = Path(temporary.name).resolve()
        self.root = self.workspace / "虚构 项目 with spaces"
        self.root.mkdir()
        self.fake_home = self.workspace / "fictional home"
        self.fake_home.mkdir()
        (self.fake_home / "sentinel").write_text("FICTIONAL preserve", encoding="utf-8")
        self.other_cwd = self.workspace / "其他 cwd"
        self.other_cwd.mkdir()

    def write(self, relative, text):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))
        return path

    def read(self, relative):
        return (self.root / relative).read_bytes().decode("utf-8")

    def json(self, relative):
        return json.loads(self.read(relative))

    def snapshot(self, root=None):
        root = root or self.root
        return {str(path.relative_to(root)): (path.stat().st_mtime_ns, path.read_bytes())
                for path in root.rglob("*") if path.is_file()}

    def install(self, names="generic"):
        return memory.install(self.root, clients=names)

    def apply(self, name):
        return memory.configure_clients(self.root, name, apply=True)

    def cli(self, *args):
        output, errors = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            code = memory.main(["--project-root", str(self.root), *args])
        self.assertEqual(code, 0, errors.getvalue())
        return json.loads(output.getvalue())

    def subprocess_cli(self, script, *args):
        env = {**os.environ, "HOME": str(self.fake_home), "USERPROFILE": str(self.fake_home),
               "XDG_CONFIG_HOME": str(self.fake_home / "config"), "PYTHONIOENCODING": "utf-8"}
        return subprocess.run([sys.executable, str(script), *args], cwd=self.other_cwd,
                              capture_output=True, encoding="utf-8", timeout=45, env=env)

    def decode(self, name):
        path = clients.PROFILES[name]["config_path"]
        if name == "codex":
            if clients.tomllib is None:
                self.skipTest("tomllib unavailable on Python 3.10; generation is tested separately")
            data = clients.tomllib.loads(self.read(path))
        else:
            data = self.json(path)
        for key in clients.pointer(name):
            data = data[key]
        return data

    def test_registry_profiles_and_provenance(self):
        report = self.cli("clients")
        expected = "generic claude-code codex cursor gemini-cli copilot vscode-legacy opencode-v1 opencode-v2 kimi-code kimi cline roo windsurf trae aider".split()
        self.assertEqual([item["name"] for item in report["profiles"]], expected)
        self.assertTrue(report["host_unverified"])
        for profile in report["profiles"]:
            for key in ("version", "surface", "support", "skill_discovery", "automatic_injection"):
                self.assertTrue(profile[key], (profile["name"], key))
            if profile["name"] != "generic":
                self.assertTrue(all(url.startswith("https://") for url in profile["official_sources"]))

    def test_default_keeps_claude_only_and_standard_skill(self):
        report = memory.install(self.root)
        self.assertEqual(report["manual"], [])
        self.assertTrue((self.root / clients.SKILL_PATH).is_file())
        self.assertTrue((self.root / ".claude/skills/project-memory/SKILL.md").is_file())
        self.assertTrue((self.root / ".claude/settings.local.json").is_file())
        self.assertTrue((self.root / ".mcp.json").is_file())
        for relative in (".codex", ".cursor", ".gemini", ".kimi-code", ".kimi", ".cline", ".roo", ".github"):
            self.assertFalse((self.root / relative).exists(), relative)

    def test_generic_always_has_skill_and_agents_without_host_wiring(self):
        report = self.install()
        self.assertEqual(report["manual"], [])
        self.assertTrue((self.root / clients.SKILL_PATH).exists())
        self.assertTrue((self.root / "AGENTS.md").exists())
        self.assertFalse((self.root / ".mcp.json").exists())
        self.assertFalse((self.root / ".claude").exists())

    def test_skill_metadata_links_and_workflow(self):
        self.install("claude-code,kimi,cline")
        canonical = self.read(clients.SKILL_PATH)
        self.assertRegex(canonical, r"\A---\nname: project-memory\ndescription: .+\n---\n")
        for trigger in ("开工", "决策", "更新", "交接"):
            self.assertIn(trigger, canonical.split("---")[1])
        for command in ("now", "context", "search", "update", "history", "supersede", "task-release", "task-claim", "resume"):
            self.assertIn(command, canonical)
        self.assertLess(canonical.index("--actor worker-a handoff"), canonical.index("--actor worker-a task-release"))
        self.assertLess(canonical.index("--actor worker-b task-claim"), canonical.index("--actor worker-b resume"))
        self.assertEqual(canonical, clients.SKILL_MD)
        self.assertEqual((HOME.parent / clients.SKILL_PATH).read_text(encoding="utf-8"), canonical)
        for command in ("memory_task_start", "memory_handoff", "memory_task_release", "memory_task_claim", "memory_resume"):
            self.assertIn(command, canonical)
        self.assertIn("高优先级指令", canonical)
        self.assertNotIn("${", canonical)
        self.assertNotIn("CLAUDE_SKILL_DIR", canonical)
        self.assertIn("global memory", canonical)
        for name in ("claude-code", "kimi", "cline"):
            path = self.root / clients.PROFILES[name]["shim"]
            text = path.read_text(encoding="utf-8")
            self.assertLess(len(text), 300)
            self.assertFalse(path.is_symlink())
            links = re.findall(r"\]\(([^)]+)\)", text)
            self.assertEqual(len(links), 1)
            self.assertEqual((path.parent / links[0]).resolve(), self.root / clients.SKILL_PATH)
        link = re.findall(r"\]\(([^)]+)\)", canonical)[0]
        self.assertEqual(((self.root / clients.SKILL_PATH).parent / link).resolve(), self.root / ".agent-memory/PROTOCOL.md")

    def test_each_profile_has_exact_schema_and_can_start_local_mcp(self):
        self.install()
        store = memory.MemoryStore(self.root)
        store.remember(kind="fact", title="FICTIONAL adapter marker", body="FICTIONAL shared project context", agent="fixture")
        requests = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {
                "name": "memory_context", "arguments": {"query": "adapter marker", "budget": 6000}}},
        ]
        for name, profile in clients.PROFILES.items():
            if not profile["config_path"]:
                continue
            with self.subTest(client=name):
                # 两个 schema 单独生成，避免一个测试夹具伪装同宿主版本共存。
                if name == "opencode-v2":
                    (self.root / "opencode.json").unlink()
                report = self.apply(name)
                self.assertTrue(report["host_unverified"])
                config = self.decode(name)
                self.assertEqual(config, clients.server(self.root, name))
                if name.startswith("opencode-"):
                    argv = config["command"]
                    self.assertEqual(config["type"], "local")
                    self.assertIn("environment", config)
                    if name == "opencode-v1":
                        self.assertTrue(config["enabled"])
                        self.assertNotIn("protocol", config)
                    else:
                        self.assertEqual(config["protocol"], "legacy")
                        self.assertNotIn("enabled", config)
                else:
                    argv = [config["command"], *config["args"]]
                self.assertEqual(argv[0], str(Path(sys.executable).resolve()))
                self.assertEqual(argv[1:5], ["-I", "-B", "-X", "utf8"])
                self.assertEqual(Path(argv[5]), self.root / ".agent-memory/mcp_server.py")
                result = subprocess.run(argv, cwd=self.other_cwd,
                    input="\n".join(json.dumps(item) for item in requests) + "\n",
                    capture_output=True, encoding="utf-8", timeout=45,
                    env={**os.environ, **config.get("env", config.get("environment", {})),
                         "HOME": str(self.fake_home), "USERPROFILE": str(self.fake_home)})
                self.assertEqual(result.returncode, 0, result.stderr)
                responses = [json.loads(line) for line in result.stdout.splitlines()]
                self.assertEqual(responses[0]["result"]["serverInfo"]["name"], "project-memory")
                self.assertIn("memory_update", {item["name"] for item in responses[1]["result"]["tools"]})
                self.assertIn("FICTIONAL shared project context", responses[2]["result"]["content"][0]["text"])
                self.assertFalse((self.other_cwd / ".agent-memory").exists())

    def test_two_project_servers_do_not_cross_project_or_cwd(self):
        self.install("cursor")
        first_store = memory.MemoryStore(self.root)
        first_store.remember(kind="fact", title="FICTIONAL isolation", body="FICTIONAL only alpha", agent="fixture")
        second = self.workspace / "虚构 second 项目"
        second.mkdir()
        memory.install(second, clients="opencode-v2")
        second_store = memory.MemoryStore(second)
        second_store.remember(kind="fact", title="FICTIONAL isolation", body="FICTIONAL only beta", agent="fixture")
        first = self.decode("cursor")
        second_config = json.loads((second / "opencode.json").read_text(encoding="utf-8"))["mcp"]["servers"]["project-memory"]
        request = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {
            "name": "memory_context", "arguments": {"query": "isolation", "budget": 6000}}}
        for argv, cwd, present, absent in (
                ([first["command"], *first["args"]], second, "only alpha", "only beta"),
                (second_config["command"], self.root, "only beta", "only alpha")):
            result = subprocess.run(argv, cwd=cwd, input=json.dumps(request) + "\n",
                                    capture_output=True, encoding="utf-8", timeout=45)
            self.assertEqual(result.returncode, 0, result.stderr)
            text = json.loads(result.stdout)["result"]["content"][0]["text"]
            self.assertIn(present, text)
            self.assertNotIn(absent, text)

    def test_codex_to_kimi_code_mcp_handoff_shares_records_and_releases_lease(self):
        self.install("codex,kimi-code")
        store = memory.MemoryStore(self.root)
        original = store.remember(kind="decision", title="FICTIONAL original", body="FICTIONAL preserve original record", agent="fixture")
        original_task = store.task_start(task_id="fictional-original", title="FICTIONAL original task", goal="preserve task", agent="fixture")
        preserved = [store.records_dir / f"{original.id}.md", store.tasks_dir / f"{original_task.id}.json"]
        before = {path: path.read_bytes() for path in preserved}
        alpha, beta = self.decode("codex"), self.decode("kimi-code")
        task_id = "fictional-cross-client"

        def exchange(config, actor, cwd, calls):
            requests = [{"jsonrpc": "2.0", "id": 0, "method": "initialize", "params": {}},
                        {"jsonrpc": "2.0", "method": "notifications/initialized"}]
            requests.extend({"jsonrpc": "2.0", "id": index, "method": "tools/call", "params": {
                "name": name, "arguments": arguments}} for index, (name, arguments) in enumerate(calls, 1))
            result = subprocess.run([config["command"], *config["args"]], cwd=cwd,
                input="\n".join(json.dumps(request) for request in requests) + "\n",
                capture_output=True, encoding="utf-8", timeout=45,
                env={**os.environ, **config["env"], "AGENT_NAME": actor,
                     "HOME": str(self.fake_home), "USERPROFILE": str(self.fake_home)})
            self.assertEqual(result.returncode, 0, result.stderr)
            responses = [json.loads(line) for line in result.stdout.splitlines()]
            self.assertEqual([response["id"] for response in responses], list(range(len(calls) + 1)))
            self.assertIn("memory_task_release", responses[0]["result"]["instructions"])
            return [response["result"] for response in responses[1:]]

        def text(result):
            self.assertNotIn("isError", result)
            return result["content"][0]["text"]

        home_before = self.snapshot(self.fake_home)
        started, remembered, handed = exchange(alpha, "worker-a", self.other_cwd, [
            ("memory_task_start", {"id": task_id, "title": "FICTIONAL transfer", "goal": "share handoff", "next_action": "verify in B"}),
            ("memory_remember", {"kind": "lesson", "title": "FICTIONAL cross-client marker", "body": "FICTIONAL shared verified result"}),
            ("memory_handoff", {"task": task_id, "to": "worker-b", "summary": "FICTIONAL ready for B",
                "completed": ["FICTIONAL implemented"], "tried_failed": ["FICTIONAL rejected alternate path"],
                "validation": ["FICTIONAL local verification"], "next": ["FICTIONAL recheck B"],
                "open_questions": ["FICTIONAL remaining choice"]}),
        ])
        started_task = json.loads(text(started))
        self.assertEqual(started_task["owner"], "worker-a")
        remembered_id = json.loads(text(remembered))["id"]
        handed_id = json.loads(text(handed))["id"]
        self.assertEqual(store.get(remembered_id).agent, "worker-a")
        self.assertEqual(store.get(handed_id).agent, "worker-a")
        shared_files = [store.records_dir / f"{record_id}.md" for record_id in (remembered_id, handed_id)]
        shared_before = {path: path.read_bytes() for path in shared_files}
        rejected = exchange(beta, "worker-b", self.workspace, [
            ("memory_task_claim", {"id": task_id}), ("memory_task_release", {"id": task_id}),
        ])
        for result in rejected:
            self.assertTrue(result["isError"])
            self.assertIn("PermissionError", result["content"][0]["text"])
        self.assertEqual(store.get_task(task_id).as_dict(), started_task)
        reclaimed, released = exchange(alpha, "worker-a", self.other_cwd, [
            ("memory_task_claim", {"id": task_id}),
            ("memory_task_release", {"id": task_id}),
        ])
        text(reclaimed)
        released = json.loads(text(released))
        self.assertEqual(released["state"], "pending")
        self.assertIsNone(released["owner"])
        self.assertIsNone(released["lease_until"])

        claimed, resumed, context, shared, prior, tasks = exchange(beta, "worker-b", self.workspace, [
            ("memory_task_claim", {"id": task_id, "lease_minutes": 30}),
            ("memory_resume", {"task": task_id}),
            ("memory_context", {"query": "FICTIONAL cross-client marker", "budget": 6000}),
            ("memory_get", {"id": remembered_id}), ("memory_get", {"id": original.id}), ("memory_tasks", {}),
        ])
        claimed_task = json.loads(text(claimed))
        self.assertEqual(claimed_task["owner"], "worker-b")
        self.assertEqual(claimed_task["state"], "in_progress")
        self.assertEqual(store.get_task(task_id).as_dict(), claimed_task)
        self.assertEqual({task["id"]: task["owner"] for task in json.loads(text(tasks))},
                         {task_id: "worker-b", original_task.id: "fixture"})
        for item in ("FICTIONAL rejected alternate path", "FICTIONAL local verification", "FICTIONAL recheck B", "FICTIONAL remaining choice"):
            self.assertIn(item, text(resumed))
        self.assertIn("FICTIONAL shared verified result", text(context))
        self.assertIn("FICTIONAL ready for B", text(context))
        self.assertIn("FICTIONAL shared verified result", text(shared))
        self.assertIn("FICTIONAL preserve original record", text(prior))
        self.assertEqual({path: path.read_bytes() for path in preserved}, before)
        self.assertEqual({path: path.read_bytes() for path in shared_files}, shared_before)

        isolated = self.workspace / "虚构 isolated 项目"
        isolated.mkdir()
        memory.install(isolated, clients="kimi-code")
        isolated_config = json.loads((isolated / ".kimi-code/mcp.json").read_text(encoding="utf-8"))["mcpServers"]["project-memory"]
        absent_context, absent_record, absent_task, absent_handoff = exchange(isolated_config, "worker-b", self.root, [
            ("memory_context", {"query": "FICTIONAL cross-client marker", "budget": 6000}),
            ("memory_get", {"id": remembered_id}), ("memory_task_claim", {"id": task_id}),
            ("memory_resume", {"task": task_id}),
        ])
        self.assertNotIn("FICTIONAL shared verified result", text(absent_context))
        for result in (absent_record, absent_task):
            self.assertTrue(result["isError"])
            self.assertIn("KeyError", result["content"][0]["text"])
        self.assertEqual(text(absent_handoff), "没有找到交接记录。")
        self.assertFalse((self.other_cwd / ".agent-memory").exists())
        self.assertFalse((self.workspace / ".agent-memory").exists())
        self.assertEqual(self.snapshot(self.fake_home), home_before)

    def test_standard_skill_handoff_sequence_runs_from_another_cwd(self):
        self.install()
        def run(actor, *args):
            result = self.subprocess_cli(self.root / "memory.py", "--actor", actor, *args)
            self.assertEqual(result.returncode, 0, result.stderr)
            return result.stdout
        run("worker-a", "task-start", "--id", "fictional-handoff", "--title", "FICTIONAL", "--goal", "fixture")
        run("worker-a", "task-claim", "fictional-handoff", "--lease-minutes", "30")
        run("worker-a", "handoff", "--task", "fictional-handoff", "--to", "worker-b", "--summary", "FICTIONAL ready",
            "--completed", "FICTIONAL tested", "--tried-failed", "FICTIONAL rejected path", "--next", "FICTIONAL verify")
        run("worker-a", "task-release", "fictional-handoff")
        run("worker-b", "task-claim", "fictional-handoff", "--lease-minutes", "30")
        self.assertIn("FICTIONAL rejected path", run("worker-b", "resume", "fictional-handoff"))

    def test_cli_init_selection_installs_complete_copy(self):
        result = self.subprocess_cli(HOME.parent / "memory.py", "--project-root", str(self.root),
                                     "init", "--clients", "codex,cursor,gemini-cli,copilot,roo")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((self.root / ".agent-memory/clients.py").exists())
        self.assertFalse((self.root / ".claude").exists())
        self.assertTrue((self.root / ".mcp.json").exists())
        self.assertTrue((self.root / ".codex/config.toml").exists())
        result = self.subprocess_cli(self.root / "memory.py", "clients", "--client", "cursor", "--check")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(json.loads(result.stdout)["configuration_ok"])

    def test_cli_install_accepts_selection(self):
        report = self.cli("install", "--target", str(self.root), "--clients", "generic")
        self.assertTrue(report["host_unverified"])
        self.assertFalse((self.root / ".claude").exists())

    def test_readonly_list_preview_check_do_not_construct_store_or_write(self):
        for installed in (False, True):
            if installed:
                self.install("codex")
            before = self.snapshot()
            with mock.patch.object(memory, "MemoryStore", side_effect=AssertionError("readonly constructed store")), \
                 mock.patch.object(memory, "scaffold", side_effect=AssertionError("readonly scaffold")):
                for args in (("clients",), ("clients", "--client", "codex"), ("clients", "--client", "codex", "--check")):
                    report = self.cli(*args)
                    self.assertTrue(report["host_unverified"])
            self.assertEqual(self.snapshot(), before)

    def test_installed_readonly_cli_creates_no_bytecode(self):
        self.install("codex")
        before = self.snapshot()
        for args in (("clients",), ("clients", "--client", "codex"), ("clients", "--client", "codex", "--check")):
            result = self.subprocess_cli(self.root / "memory.py", *args)
            self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.snapshot(), before)
        self.assertFalse((self.root / ".agent-memory/__pycache__").exists())

    def test_check_distinguishes_missing_files_from_host_loaded(self):
        self.install()
        report = self.cli("clients", "--client", "cursor", "--check")
        self.assertFalse(report["configuration_ok"])
        self.assertTrue(report["host_unverified"])
        self.assertFalse((self.root / ".cursor").exists())
        self.apply("cursor")
        report = self.cli("clients", "--client", "cursor", "--check")
        self.assertTrue(report["configuration_ok"])
        self.assertEqual(report["verification_layer"], "configuration-only")
        self.assertTrue(report["host_unverified"])

    def test_apply_requires_installed_kit_and_never_opens_store(self):
        with self.assertRaisesRegex(ValueError, "已安装"):
            self.apply("codex")
        self.assertEqual(list(self.root.iterdir()), [])
        self.install()
        before = self.snapshot(self.root / ".agent-memory/records")
        with mock.patch.object(memory, "MemoryStore", side_effect=AssertionError("adapter opened store")):
            self.apply("codex")
        self.assertEqual(self.snapshot(self.root / ".agent-memory/records"), before)

    def test_all_profiles_keep_fake_home_untouched_and_preserve_aider_yaml(self):
        self.install()
        yaml = self.write(".aider.conf.yml", "# FICTIONAL custom YAML\nread: [conventions.md]\n")
        before, yaml_before = self.snapshot(self.fake_home), yaml.read_bytes()
        selected = ",".join(name for name in clients.PROFILES if name != "opencode-v1")
        result = self.subprocess_cli(self.root / "memory.py", "init", "--clients", selected)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.snapshot(self.fake_home), before)
        self.assertEqual(yaml.read_bytes(), yaml_before)
        self.assertFalse((self.root / ".kimi/mcp.json").exists())
        self.assertFalse((self.root / ".cline/mcp.json").exists())
        self.assertFalse((self.root / ".windsurf/mcp_config.json").exists())
        self.assertFalse((self.root / ".devin").exists())
        self.assertFalse((self.root / ".trae").exists())
        forbidden = ("autoApprove", "alwaysAllow", '"trust": true', "allowed_tools", "approval_policy")
        report = json.loads(result.stdout)
        for path in report["wiring"]:
            for text in forbidden:
                self.assertNotIn(text, self.read(path))

    def test_kimi_code_native_config_has_no_legacy_shim_hook_or_launch_flag(self):
        self.install("kimi-code")
        profile = clients.PROFILES["kimi-code"]
        self.assertEqual(profile["config_path"], ".kimi-code/mcp.json")
        self.assertEqual(profile["schema"], "mcpServers")
        self.assertIsNone(profile["shim"])
        self.assertIn(".agents/skills", profile["skill_discovery"])
        self.assertIn(profile["config_path"], clients.paths(clients.select("kimi-code")))
        self.assertEqual(self.decode("kimi-code")["cwd"], str(self.root))
        self.assertTrue((self.root / clients.SKILL_PATH).is_file())
        self.assertEqual(list((self.root / ".kimi-code").iterdir()), [self.root / ".kimi-code/mcp.json"])
        self.assertFalse((self.root / ".kimi").exists())
        self.assertFalse((self.root / ".claude").exists())
        self.assertFalse((self.root / ".mcp.json").exists())
        self.assertFalse((self.root / clients.fallback_path("kimi-code")).exists())
        report = self.cli("clients", "--client", "kimi-code", "--check")
        self.assertTrue(report["configuration_ok"])
        self.assertTrue(report["host_unverified"])
        self.assertEqual(report["launch_commands"], [])
        self.assertEqual(report["manual"], [])
        self.assertNotIn("--mcp-config-file", json.dumps(report))
        legacy = clients.PROFILES["kimi"]
        for text in ("legacy", "Python/uv"):
            self.assertIn(text, legacy["version"])
        self.assertIn("kimi-code", legacy["manual_reason"])

    def test_manual_and_explicit_launch_reports_are_actionable(self):
        self.install()
        kimi = self.apply("kimi")
        self.assertEqual(kimi["launch_commands"], ["kimi --mcp-config-file " + json.dumps(str(self.root / ".agent-memory/integrations/kimi.mcp.json"), ensure_ascii=False)])
        self.assertTrue(any("--mcp-config-file" in item for item in kimi["manual"]))
        for name in ("cline", "windsurf", "trae"):
            report = self.apply(name)
            self.assertTrue(any(name in item and "manual" in item for item in report["manual"]))
            self.assertTrue((self.root / clients.PROFILES[name]["config_path"]).is_file())
        self.assertEqual(self.apply("aider")["launch_commands"], ["aider --read AGENTS.md"])

    def test_json_merges_other_servers_settings_and_is_byte_idempotent(self):
        self.install()
        for name in ("cursor", "gemini-cli", "kimi-code", "copilot", "vscode-legacy", "roo"):
            with self.subTest(client=name):
                relative = clients.PROFILES[name]["config_path"]
                key = clients.pointer(name)[0]
                other = {"command": "FICTIONAL unrelated", "env": {"KEEP": "yes"}}
                self.write(relative, json.dumps({"custom": [1, 2], key: {"other": other}, "hooks": {"Stop": []}}))
                self.assertEqual(self.apply(name)["manual"], [])
                data = self.json(relative)
                self.assertEqual(data[key]["other"], other)
                self.assertEqual(data["custom"], [1, 2])
                self.assertEqual(data["hooks"], {"Stop": []})
                before = self.snapshot()
                self.apply(name)
                self.assertEqual(self.snapshot(), before)

    def test_claude_copilot_share_one_server_in_either_order(self):
        self.install()
        self.apply("copilot")
        before = (self.root / ".mcp.json").read_bytes()
        self.apply("claude-code")
        self.assertEqual((self.root / ".mcp.json").read_bytes(), before)
        self.assertEqual(list(self.json(".mcp.json")["mcpServers"]), ["project-memory"])
        self.apply("copilot")
        self.assertEqual((self.root / ".mcp.json").read_bytes(), before)
        self.assertFalse((self.root / ".github/mcp.json").exists())
        self.assertFalse((self.root / ".github/skills").exists())

    def test_json_conflicts_invalid_json_and_jsonc_preserve_original_bytes(self):
        self.install()
        for text in ('{"mcpServers":{"project-memory":{"command":"FICTIONAL custom"}}}',
                     '{"mcpServers":{"project-memory":null}}', 'invalid JSON',
                     '{\n // FICTIONAL comment\n "servers": {}\n}', '{"servers": []}', '[]'):
            with self.subTest(text=text):
                name = "vscode-legacy" if "servers" in text or text == '[]' else "cursor"
                relative = clients.PROFILES[name]["config_path"]
                path = self.write(relative, text)
                before = path.read_bytes()
                report = self.apply(name)
                self.assertTrue(report["manual"])
                self.assertEqual(path.read_bytes(), before)
                self.assertTrue((self.root / clients.fallback_path(name)).is_file())

    def test_invalid_utf8_preserved_with_manual_snippet(self):
        self.install()
        path = self.write(".cursor/mcp.json", "")
        path.write_bytes(b"\xff\xfeFICTIONAL")
        report = self.apply("cursor")
        self.assertTrue(report["manual"])
        self.assertEqual(path.read_bytes(), b"\xff\xfeFICTIONAL")

    def test_manifest_updates_only_unchanged_managed_entries_and_keeps_unknown_keys(self):
        self.install("cursor")
        path = self.root / ".cursor/mcp.json"
        manifest_path = self.root / ".agent-memory/.kit-install.json"
        data, manifest = self.json(".cursor/mcp.json"), self.json(".agent-memory/.kit-install.json")
        old = dict(data["mcpServers"]["project-memory"], command="FICTIONAL previous interpreter")
        data["mcpServers"]["project-memory"] = old
        manifest["clients"]["entries"][".cursor/mcp.json"]["value"] = old
        manifest["extension"] = {"keep": [1, 2]}
        manifest["wiring"]["other-extension"] = {"keep": True}
        manifest["managed"]["unrelated"] = "preserve"
        self.write(".cursor/mcp.json", json.dumps(data))
        self.write(".agent-memory/.kit-install.json", json.dumps(manifest))
        self.assertEqual(self.apply("cursor")["manual"], [])
        self.assertEqual(self.decode("cursor"), clients.server(self.root, "cursor"))
        actual = self.json(".agent-memory/.kit-install.json")
        self.assertEqual(actual["extension"], manifest["extension"])
        self.assertEqual(actual["wiring"]["other-extension"], {"keep": True})
        self.assertEqual(actual["managed"]["unrelated"], "preserve")
        data = self.json(".cursor/mcp.json")
        data["mcpServers"]["project-memory"]["env"]["USER_EDIT"] = "keep"
        self.write(".cursor/mcp.json", json.dumps(data))
        before = path.read_bytes()
        self.assertTrue(self.apply("cursor")["manual"])
        self.assertEqual(path.read_bytes(), before)

    def test_existing_old_wiring_manifest_upgrades_without_losing_extensions(self):
        self.install("claude-code")
        desired = clients.server(self.root, "claude-code")
        old = {"command": desired["command"], "args": [desired["args"][-1]], "env": desired["env"]}
        manifest = self.json(".agent-memory/.kit-install.json")
        manifest.pop("clients")
        manifest["wiring"][".mcp.json"] = old
        manifest["old_extension"] = 7
        self.write(".mcp.json", json.dumps({"mcpServers": {"project-memory": old}}))
        self.write(".agent-memory/.kit-install.json", json.dumps(manifest))
        self.assertEqual(self.apply("claude-code")["manual"], [])
        self.assertEqual(self.decode("claude-code"), desired)
        self.assertEqual(self.json(".agent-memory/.kit-install.json")["old_extension"], 7)

    def test_conflicting_custom_skill_is_not_overwritten(self):
        self.install()
        path = self.write(clients.SKILL_PATH, "FICTIONAL custom skill")
        before = path.read_bytes()
        report = self.apply("kimi")
        self.assertTrue(any(clients.SKILL_PATH in item for item in report["manual"]))
        self.assertEqual(path.read_bytes(), before)

    def test_codex_new_toml_and_comments_crlf_are_preserved(self):
        self.install()
        original = '# FICTIONAL 注释\r\nmodel = "fictional-model"\r\n[mcp_servers.other]\r\ncommand = "unrelated"\r\n'
        path = self.write(".codex/config.toml", original)
        report = self.apply("codex")
        if clients.tomllib is None:
            self.assertTrue(report["manual"])
            self.assertEqual(path.read_bytes(), original.encode("utf-8"))
            return
        self.assertEqual(report["manual"], [])
        self.assertTrue(path.read_bytes().startswith(original.encode("utf-8")))
        self.assertEqual(self.decode("codex"), clients.server(self.root, "codex"))
        before = self.snapshot()
        self.apply("codex")
        self.assertEqual(self.snapshot(), before)

    def test_codex_existing_conflict_invalid_and_python310_conservative(self):
        self.install()
        for original in ('# FICTIONAL\n[mcp_servers."project-memory"]\ncommand = "user"\n',
                         '# FICTIONAL invalid\n[mcp_servers\n', 'mcp_servers = { other = { command = "user" } }\n'):
            with self.subTest(original=original):
                path = self.write(".codex/config.toml", original)
                self.assertTrue(self.apply("codex")["manual"])
                self.assertEqual(path.read_bytes(), original.encode("utf-8"))
                self.assertTrue((self.root / clients.fallback_path("codex")).is_file())
        path.unlink()
        with mock.patch.object(clients, "tomllib", None):
            self.assertEqual(self.apply("codex")["manual"], [])
            before = path.read_bytes()
            self.assertTrue(self.apply("codex")["manual"])
            self.assertEqual(path.read_bytes(), before)

    def test_codex_managed_block_updates_without_reformatting_other_comments(self):
        if clients.tomllib is None:
            self.skipTest("Python 3.10 cannot parse existing TOML")
        self.install("codex")
        manifest = self.json(".agent-memory/.kit-install.json")
        entry = manifest["clients"]["entries"][".codex/config.toml"]
        old_block = entry["block"].replace(entry["value"]["command"].replace("\\", "\\\\"), "FICTIONAL old python")
        entry["value"]["command"] = "FICTIONAL old python"
        entry["block"] = old_block
        original = '# FICTIONAL retained comment\r\nmodel = "fictional"\r\n\n'
        self.write(".codex/config.toml", original + old_block + '\n# FICTIONAL tail\n')
        self.write(".agent-memory/.kit-install.json", json.dumps(manifest))
        self.assertEqual(self.apply("codex")["manual"], [])
        self.assertTrue(self.read(".codex/config.toml").startswith(original))
        self.assertTrue(self.read(".codex/config.toml").endswith('# FICTIONAL tail\n'))
        self.assertEqual(self.decode("codex"), clients.server(self.root, "codex"))

    def test_opencode_versions_reject_each_other_and_preserve_other_servers(self):
        self.install()
        for first, second in (("opencode-v1", "opencode-v2"), ("opencode-v2", "opencode-v1")):
            with self.subTest(first=first):
                path = self.root / "opencode.json"
                if path.exists():
                    path.unlink()
                self.apply(first)
                data = self.json("opencode.json")
                container = data["mcp"] if first == "opencode-v1" else data["mcp"]["servers"]
                container["other"] = {"type": "local", "command": ["FICTIONAL"]}
                self.write("opencode.json", json.dumps(data))
                self.assertEqual(self.apply(first)["manual"], [])
                before = path.read_bytes()
                self.assertTrue(self.apply(second)["manual"])
                self.assertEqual(path.read_bytes(), before)
                self.assertTrue((self.root / clients.fallback_path(second)).is_file())

    def test_opencode_jsonc_never_creates_precedence_override(self):
        self.install()
        path = self.write("opencode.jsonc", '{\n // FICTIONAL retained comment\n "mcp": {}\n}\n')
        before = path.read_bytes()
        for name in ("opencode-v1", "opencode-v2"):
            self.assertTrue(self.apply(name)["manual"])
            self.assertEqual(path.read_bytes(), before)
            self.assertFalse((self.root / "opencode.json").exists())

    def test_opencode_mixed_selection_fails_before_install_writes(self):
        before = self.snapshot()
        with self.assertRaisesRegex(ValueError, "manual"):
            memory.install(self.root, clients="opencode-v1,opencode-v2")
        self.assertEqual(self.snapshot(), before)

    def test_install_upgrade_preserves_records_tasks_config_and_adapter_extensions(self):
        self.install("codex,cursor")
        store = memory.MemoryStore(self.root)
        record = store.remember(kind="decision", title="FICTIONAL preserved", body="unchanged decision", agent="a")
        store.task_start(task_id="fictional", title="FICTIONAL task", goal="preserve", agent="a")
        self.write(".agent-memory/config.json", '{"sensitive_policy":"ask","fictional":7}')
        files = [store.records_dir / f"{record.id}.md", store.tasks_dir / "fictional.json", store.config_path]
        before = {path: path.read_bytes() for path in files}
        self.install("claude-code,codex,cursor,gemini-cli,copilot,roo")
        self.assertEqual({path: path.read_bytes() for path in files}, before)
        self.assertEqual(self.subprocess_cli(self.root / "memory.py", "verify").returncode, 0)

    def test_hook_only_for_claude_and_other_settings_preserved(self):
        self.install("cursor,gemini-cli,copilot,roo,kimi-code,kimi,cline")
        self.assertFalse((self.root / ".claude/settings.local.json").exists())
        self.assertFalse((self.root / ".codex/hooks.json").exists())
        original = {"custom": 7, "hooks": {"Stop": [], "SessionStart": [{"hooks": [{"type": "command", "command": "FICTIONAL"}]}]}}
        self.write(".claude/settings.local.json", json.dumps(original))
        self.apply("claude-code")
        actual = self.json(".claude/settings.local.json")
        self.assertEqual(actual["custom"], 7)
        self.assertEqual(len(actual["hooks"]["Stop"]), 1)
        self.assertIn("--event Stop", actual["hooks"]["Stop"][0]["hooks"][0]["command"])
        self.assertEqual(actual["hooks"]["SessionStart"][0], original["hooks"]["SessionStart"][0])
        before = self.snapshot()
        self.apply("claude-code")
        self.assertEqual(self.snapshot(), before)

    def test_codex_stop_hook_merges_and_preserves_existing_hooks(self):
        original = {
            "description": "FICTIONAL codex hooks",
            "hooks": {
                "PostToolUse": [{"matcher": "Edit", "hooks": [{"type": "command", "command": "echo keep"}]}],
                "Stop": [{"hooks": [{"type": "command", "command": "echo existing-stop"}]}],
            },
        }
        self.write(".codex/hooks.json", json.dumps(original))
        self.install("codex")
        actual = self.json(".codex/hooks.json")
        self.assertEqual(actual["description"], "FICTIONAL codex hooks")
        self.assertEqual(actual["hooks"]["PostToolUse"], original["hooks"]["PostToolUse"])
        self.assertEqual(actual["hooks"]["Stop"][0], original["hooks"]["Stop"][0])
        self.assertEqual(len(actual["hooks"]["Stop"]), 2)
        hook_entry = actual["hooks"]["Stop"][1]["hooks"][0]
        self.assertIn("--client codex", hook_entry["command"])
        self.assertIn("--event Stop", hook_entry["command"])
        before = self.snapshot()
        self.apply("codex")
        self.assertEqual(self.snapshot(), before)

    def test_codex_hook_conflict_preserves_file_and_writes_snippet(self):
        original = json.dumps({"hooks": {"Stop": [{"hooks": [{"type": "command", "command": "python custom/hook.py"}]}]}})
        self.write(".codex/hooks.json", original)
        self.install()
        report = self.apply("codex")
        self.assertTrue(any(".codex/hooks.json" in item for item in report["manual"]))
        self.assertEqual(self.read(".codex/hooks.json"), original)
        self.assertTrue((self.root / ".agent-memory/integrations/codex.hook.json").is_file())

    def test_damaged_manifest_rejected_before_copying_anything(self):
        self.install()
        self.write(".agent-memory/.kit-install.json", '{"clients":{"entries":[]}}')
        before = self.snapshot()
        with self.assertRaisesRegex(ValueError, "manual"):
            self.install("cursor")
        self.assertEqual(self.snapshot(), before)

    def test_adapter_paths_are_preflighted_before_install_and_apply(self):
        if os.name != "nt":
            self.skipTest("Windows junction regression")
        relatives = (".agents/skills/project-memory", ".claude/skills", ".codex", ".cursor", ".gemini", ".github",
                     ".vscode", ".roo", ".kimi-code", ".kimi/skills", ".cline/skills", ".windsurf/rules", ".agent-memory/integrations")
        self.install()
        for index, relative in enumerate(relatives):
            with self.subTest(path=relative):
                target = self.workspace / f"FICTIONAL external {index}"
                target.mkdir()
                (target / "sentinel").write_text("FICTIONAL external preserve", encoding="utf-8")
                link = self.root / relative
                link.parent.mkdir(parents=True, exist_ok=True)
                backup = link.with_name(link.name + "-saved")
                if link.exists():
                    link.rename(backup)
                result = subprocess.run(["cmd.exe", "/d", "/c", "mklink", "/J", str(link), str(target)],
                                        capture_output=True, encoding="utf-8", errors="replace", timeout=15)
                if result.returncode:
                    self.skipTest(f"mklink /J unavailable: {result.stderr}")
                self.assertTrue(link.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT)
                try:
                    before = self.snapshot()
                    outside = self.snapshot(target)
                    names = ",".join(name for name in clients.PROFILES if name != "opencode-v1")
                    with self.assertRaisesRegex(ValueError, "manual"):
                        memory.install(self.root, clients=names)
                    self.assertEqual(self.snapshot(), before)
                    self.assertEqual(self.snapshot(target), outside)
                    # 每个选定 profile 的预检也覆盖该 profile 的全部规则/技能/回退片段。
                    profile = next(name for name in clients.PROFILES if any(Path(path).is_relative_to(relative) for path in clients.paths(clients.select(name))))
                    with self.assertRaisesRegex(ValueError, "manual"):
                        self.apply(profile)
                    self.assertEqual(self.snapshot(), before)
                finally:
                    link.rmdir()
                    if backup.exists():
                        backup.rename(link)

    def test_adapter_file_symlink_refused_without_partial_install(self):
        destination = self.workspace / "FICTIONAL sentinel.json"
        destination.write_text("{}", encoding="utf-8")
        link = self.root / ".codex/config.toml"
        link.parent.mkdir()
        try:
            link.symlink_to(destination)
        except OSError as error:
            if error.errno in (errno.EPERM, errno.EACCES, errno.ENOSYS, errno.ENOTSUP) or getattr(error, "winerror", None) in (50, 1314):
                self.skipTest(f"Filesystem symlink capability unavailable: {error}")
            raise
        self.addCleanup(link.unlink)
        before = self.snapshot()
        with self.assertRaisesRegex(ValueError, "manual"):
            self.install("codex")
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(destination.read_text(encoding="utf-8"), "{}")


if __name__ == "__main__":
    unittest.main()
