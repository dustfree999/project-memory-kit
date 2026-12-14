"""FICTIONAL 回归：不同默认 MCP 会话不能因同名 actor 绕过协作租约。"""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HOME = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HOME))
import memory


class McpIdentityTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="fictional-mcp-identity-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        memory.install(self.root, clients="gemini-cli")
        self.config = json.loads((self.root / ".gemini/settings.json").read_text(encoding="utf-8"))["mcpServers"]["project-memory"]

    def call(self, tool, arguments, actor=None):
        env = {**os.environ, **self.config["env"]}
        env.pop("AGENT_NAME", None)
        if actor is not None:
            env["AGENT_NAME"] = actor
        request = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {
            "name": tool, "arguments": arguments}}
        process = subprocess.run([self.config["command"], *self.config["args"]],
            cwd=self.root, env=env, input=json.dumps(request) + "\n",
            capture_output=True, encoding="utf-8", timeout=30)
        self.assertEqual(process.returncode, 0, process.stderr)
        return json.loads(process.stdout)["result"]

    def start(self, task_id, actor=None):
        result = self.call("memory_task_start", {"id": task_id, "title": "FICTIONAL task", "goal": "FICTIONAL coordination"}, actor)
        self.assertFalse(result.get("isError", False), result)
        return json.loads(result["content"][0]["text"])

    def test_default_separate_processes_cannot_claim_each_others_live_lease(self):
        first = self.start("fictional-first")
        second = self.start("fictional-second")
        self.assertNotEqual(first["owner"], second["owner"],
            "默认 MCP 进程必须有独立 actor，否则租约无法区分并发客户端")
        result = self.call("memory_task_claim", {"id": "fictional-first"})
        self.assertTrue(result.get("isError"), "另一个默认进程不得重领尚未释放的租约")
        self.assertIn("PermissionError", result["content"][0]["text"])
        self.assertEqual(memory.MemoryStore(self.root).get_task("fictional-first").owner, first["owner"])

    def test_explicit_actor_can_resume_its_own_lease_across_processes(self):
        first = self.start("fictional-explicit", "fixture-worker")
        self.assertEqual(first["owner"], "fixture-worker")
        result = self.call("memory_task_claim", {"id": "fictional-explicit"}, "fixture-worker")
        self.assertFalse(result.get("isError", False), result)
        self.assertEqual(json.loads(result["content"][0]["text"])["owner"], "fixture-worker")

    def test_whitespace_actor_uses_session_default_instead_of_empty_owner(self):
        first = self.start("fictional-whitespace", "   ")
        self.assertTrue(first["owner"].strip())
        result = self.call("memory_task_claim", {"id": "fictional-whitespace"}, "   ")
        self.assertTrue(result.get("isError", False), "空白 AGENT_NAME 不能让所有进程拥有空 owner")


if __name__ == "__main__":
    unittest.main()
