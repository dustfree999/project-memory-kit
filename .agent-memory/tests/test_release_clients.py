"""FICTIONAL 发布夹具：本机适配配置必须忽略，标准 Skill 必须可发布。"""
from __future__ import annotations

import importlib.util
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


def release_guard():
    spec = importlib.util.spec_from_file_location("client_release_guard", ROOT / "tools/check_release.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class ClientReleaseTests(unittest.TestCase):
    def test_all_generated_client_configs_are_rejected_even_without_paths(self):
        guard = release_guard()
        for relative in guard.LOCAL_CLIENT_CONFIGS:
            with self.subTest(path=relative):
                self.assertTrue(guard.inspect_file(relative, b"{}\n"))

    def test_manual_snippets_cannot_enter_release(self):
        guard = release_guard()
        for name in ("codex.mcp.toml", "cline.mcp.json", "kimi.mcp.json",
                     "claude-code.hook.json", "trae.instructions.md"):
            with self.subTest(name=name):
                self.assertIn("runtime memory data", guard.inspect_file(
                    ".agent-memory/integrations/" + name, b"FICTIONAL\n"))

    def test_skills_and_rules_are_publishable(self):
        guard = release_guard()
        for relative in (".agents/skills/project-memory/SKILL.md",
                         ".claude/skills/project-memory/SKILL.md",
                         ".cline/skills/project-memory/SKILL.md",
                         ".kimi/skills/project-memory/SKILL.md",
                         ".kimi-code/skills/project-memory/SKILL.md",
                         ".roo/rules/project-memory.md"):
            with self.subTest(path=relative):
                self.assertEqual(guard.inspect_file(relative, b"FICTIONAL portable workflow\n"), [])

    def test_root_ignore_blocks_configs_but_not_skill_sources(self):
        guard = release_guard()
        with tempfile.TemporaryDirectory(prefix="fictional-client-release-") as temporary:
            root = Path(temporary)
            subprocess.run(["git", "init", "-q", str(root)], check=True, capture_output=True)
            (root / ".gitignore").write_bytes((ROOT / ".gitignore").read_bytes())
            local = set(guard.LOCAL_CLIENT_CONFIGS) | {
                ".agent-memory/integrations/cline.mcp.json",
                ".agent-memory/integrations/codex.mcp.toml",
            }
            public = {".agents/skills/project-memory/SKILL.md",
                      ".claude/skills/project-memory/SKILL.md",
                      ".cline/skills/project-memory/SKILL.md",
                      ".kimi-code/skills/project-memory/SKILL.md",
                      ".roo/rules/project-memory.md"}
            for relative in local | public:
                path = root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("FICTIONAL\n", encoding="utf-8")
            actual = set(guard.candidates(root))
            self.assertEqual(actual, public | {".gitignore"})
            count, findings = guard.check(root)
            self.assertEqual(count, len(public) + 1)
            self.assertEqual(findings, [])

    def test_staged_local_config_is_still_rejected_if_worktree_is_clean(self):
        guard = release_guard()
        with tempfile.TemporaryDirectory(prefix="fictional-staged-client-") as temporary:
            root = Path(temporary)
            subprocess.run(["git", "init", "-q", str(root)], check=True, capture_output=True)
            path = root / ".codex/config.toml"
            path.parent.mkdir()
            path.write_text("# FICTIONAL local config\n", encoding="utf-8")
            subprocess.run(["git", "-C", str(root), "add", ".codex/config.toml"],
                           check=True, capture_output=True)
            count, findings = guard.check(root)
            self.assertEqual(count, 1)
            self.assertTrue(any(".codex/config.toml" in finding for finding in findings))


if __name__ == "__main__":
    unittest.main()
