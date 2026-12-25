from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
import memory  # noqa: E402


class HookCheckpointTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="pmk-cp-")
        self.root = Path(self.temp.name)
        self.mem_dir = self.root / ".agent-memory"
        self.mem_dir.mkdir()
        shutil.copy2(HERE / "memory.py", self.mem_dir / "memory.py")
        shutil.copy2(HERE / "hook.py", self.mem_dir / "hook.py")
        shutil.copy2(HERE / "clients.py", self.mem_dir / "clients.py")
        self.store = memory.MemoryStore(self.root)
        self.checkpoint_file = self.mem_dir / "checkpoints" / "pending.jsonl"

    def tearDown(self) -> None:
        self.temp.cleanup()

    def _run_hook(
        self,
        payload: dict,
        *,
        args: list[str] | None = None,
        env_extra: dict[str, str] | None = None,
    ) -> subprocess.CompletedProcess[str]:
        env = os.environ.copy()
        for key in ("PROJECT_MEMORY_MODE", "PROJECT_MEMORY_CLIENT", "PROJECT_MEMORY_CHECKPOINT_GIT",
                    "AGENT_NAME", "CLAUDECODE", "CLAUDE_PROJECT_DIR", "CODEX_THREAD_ID", "CODEX_SESSION_ID"):
            env.pop(key, None)
        if env_extra:
            env.update(env_extra)
        cmd = [sys.executable, "-X", "utf8", "-B", str(self.mem_dir / "hook.py"), *(args or [])]
        return subprocess.run(
            cmd,
            cwd=self.root,
            input=json.dumps(payload, ensure_ascii=False),
            capture_output=True,
            text=True,
            encoding="utf-8",
            env=env,
            timeout=15,
        )

    def _init_git_repo(self) -> None:
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        subprocess.run(["git", "config", "user.name", "Test"], cwd=self.root, check=True)
        subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=self.root, check=True)
        (self.root / "app.py").write_text("print('v1')\n", encoding="utf-8")
        subprocess.run(["git", "add", "app.py"], cwd=self.root, check=True)
        subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=self.root, check=True)

    def test_stop_hook_respects_isolation_pause_and_corrupt_config(self) -> None:
        payload = {"hook_event_name": "Stop", "session_id": "s-off", "changed_files": ["a.py"]}
        res = self._run_hook(payload, args=["--client", "codex"], env_extra={"PROJECT_MEMORY_MODE": "off"})
        self.assertEqual(res.returncode, 0)
        self.assertEqual(res.stdout, "")
        self.assertFalse(self.checkpoint_file.exists())

        self.store.set_memory_access(agent="codex", enabled=False)
        res = self._run_hook(payload, args=["--client", "codex"])
        self.assertEqual(res.returncode, 0)
        self.assertFalse(self.checkpoint_file.exists())

        # Another allowed client still records.
        res = self._run_hook(payload, args=["--client", "claude-code"])
        self.assertEqual(res.returncode, 0)
        self.assertTrue(self.checkpoint_file.exists())

        self.checkpoint_file.unlink()
        (self.mem_dir / "config.json").write_text("{broken json", encoding="utf-8")
        res = self._run_hook(payload, args=["--client", "claude-code"])
        self.assertEqual(res.returncode, 0)
        self.assertFalse(self.checkpoint_file.exists())

    def test_stop_hook_git_capture_filters_runtime_files_and_skips_clean_tree(self) -> None:
        self._init_git_repo()
        # Untracked .agent-memory/ folder alone should not emit a false-positive checkpoint.
        res = self._run_hook({"hook_event_name": "Stop", "session_id": "s-clean"}, args=["--client", "codex"])
        self.assertEqual(res.returncode, 0)
        self.assertEqual(res.stdout, "")
        self.assertFalse(self.checkpoint_file.exists())

        # Track tool scripts as a committed repo would; runtime files remain untracked.
        subprocess.run(["git", "add", ".agent-memory/memory.py", ".agent-memory/hook.py", ".agent-memory/clients.py"],
                       cwd=self.root, check=True)
        subprocess.run(["git", "commit", "-q", "-m", "track memory tools"], cwd=self.root, check=True)

        # Modify real code file and a tool source file inside .agent-memory/.
        (self.root / "app.py").write_text("print('v2')\n", encoding="utf-8")
        (self.mem_dir / "hook.py").write_text(
            (self.mem_dir / "hook.py").read_text(encoding="utf-8") + "\n# touch\n",
            encoding="utf-8",
        )
        res = self._run_hook({"hook_event_name": "Stop", "session_id": "s-dirty"}, args=["--client", "codex"])
        self.assertEqual(res.returncode, 0)
        lines = [json.loads(line) for line in self.checkpoint_file.read_text(encoding="utf-8").splitlines() if line.strip()]
        self.assertEqual(len(lines), 1)
        self.assertEqual(lines[0]["changed_files"], [".agent-memory/hook.py", "app.py"])
        self.assertEqual(lines[0]["changed_count"], 2)
        self.assertTrue(lines[0]["git_checked"])
        self.assertEqual(lines[0]["client"], "codex")

        # Duplicate stop in same session with identical changes is skipped.
        res = self._run_hook({"hook_event_name": "Stop", "session_id": "s-dirty"}, args=["--client", "codex"])
        self.assertEqual(res.returncode, 0)
        lines = [line for line in self.checkpoint_file.read_text(encoding="utf-8").splitlines() if line.strip()]
        self.assertEqual(len(lines), 1)

    def test_checkpoint_surfaces_in_now_context_and_session_start_until_handoff(self) -> None:
        # Write checkpoint with explicit changed_files (fast no-git mode).
        res = self._run_hook(
            {"hook_event_name": "Stop", "session_id": "sess-a", "changed_files": ["src/main.py", "README.md"]},
            args=["--client", "codex", "--no-git"],
        )
        self.assertEqual(res.returncode, 0)
        self.assertTrue(self.checkpoint_file.exists())

        now_text = self.store.now()
        self.assertIn("未交接断点", now_text)
        self.assertIn("src/main.py", now_text)

        brief_text = self.store.context("continue", include_now=True, brief=True, budget=2000)
        self.assertIn("未交接断点", brief_text)
        self.assertLessEqual(len(brief_text), 2000)

        full_text = self.store.context("continue")
        self.assertIn("未交接断点", full_text)

        # SessionStart hook exposes the checkpoint to the next Claude Code session.
        start = self._run_hook({"hook_event_name": "SessionStart", "session_id": "sess-b"}, args=["--client", "claude-code"])
        self.assertEqual(start.returncode, 0)
        envelope = json.loads(start.stdout)
        self.assertIn("未交接断点", envelope["hookSpecificOutput"]["additionalContext"])

        # Once a newer formal handoff is written, the checkpoint is suppressed automatically.
        task = self.store.task_start(task_id="t-1", title="Demo", goal="verify", agent="worker-a")
        self.store.handoff(
            task_id=task.id,
            agent="worker-a",
            summary="done cleanly",
            session_id="sess-b",
            release="done",
            expected_revision=task.revision,
        )
        self.assertIsNone(self.store.pending_checkpoint())
        self.assertNotIn("未交接断点", self.store.now())
        self.assertNotIn("未交接断点", self.store.context("continue", include_now=True, brief=True))

    def test_same_session_handoff_suppresses_trailing_stop_checkpoint(self) -> None:
        self._init_git_repo()
        subprocess.run(
            ["git", "add", ".agent-memory/memory.py", ".agent-memory/hook.py", ".agent-memory/clients.py"],
            cwd=self.root, check=True,
        )
        subprocess.run(["git", "commit", "-q", "-m", "track memory tools"], cwd=self.root, check=True)
        (self.root / "app.py").write_text("print('v2-handed-off')\n", encoding="utf-8")
        task = self.store.task_start(task_id="t-same", title="Same session", goal="verify", agent="worker-a", session_id="sess-same")
        self.store.handoff(
            task_id=task.id,
            agent="worker-a",
            summary="already handed off",
            session_id="sess-same",
            release="done",
            expected_revision=task.revision,
        )
        # Trailing Stop fires after handoff inside the same session with unchanged workspace.
        res = self._run_hook(
            {"hook_event_name": "Stop", "session_id": "sess-same"},
            args=["--client", "codex"],
        )
        self.assertEqual(res.returncode, 0)
        self.assertTrue(self.checkpoint_file.exists())
        self.assertIsNone(self.store.pending_checkpoint())

    def test_same_session_second_edit_after_handoff_surfaces_checkpoint(self) -> None:
        self._init_git_repo()
        subprocess.run(
            ["git", "add", ".agent-memory/memory.py", ".agent-memory/hook.py", ".agent-memory/clients.py"],
            cwd=self.root, check=True,
        )
        subprocess.run(["git", "commit", "-q", "-m", "track memory tools"], cwd=self.root, check=True)
        # First edit + formal handoff in sess-long.
        (self.root / "app.py").write_text("print('v2-handed-off')\n", encoding="utf-8")
        task = self.store.task_start(
            task_id="t-long", title="Long session", goal="verify", agent="worker-a", session_id="sess-long",
        )
        self.store.handoff(
            task_id=task.id,
            agent="worker-a",
            summary="first handoff",
            session_id="sess-long",
            release="pending",
            expected_revision=task.revision,
        )
        # Trailing Stop with identical content stays suppressed.
        res = self._run_hook({"hook_event_name": "Stop", "session_id": "sess-long"}, args=["--client", "codex"])
        self.assertEqual(res.returncode, 0)
        self.assertIsNone(self.store.pending_checkpoint())

        # Second edit in the SAME session modifies app.py in place (same filename, new bytes).
        (self.root / "app.py").write_text("print('v3-unhanded')\n", encoding="utf-8")
        res = self._run_hook({"session_id": "sess-long"}, args=["--client", "codex", "--event", "Stop"])
        self.assertEqual(res.returncode, 0)
        cp = self.store.pending_checkpoint()
        self.assertIsNotNone(cp)
        self.assertEqual(cp["changed_files"], ["app.py"])
        self.assertIn("未交接断点", self.store.context("continue", include_now=True, brief=True))

        # Claim again and hand off the second edit -> suppressed again.
        claimed = self.store.task_claim(task.id, agent="worker-a", session_id="sess-long")
        self.store.handoff(
            task_id=task.id,
            agent="worker-a",
            summary="second handoff",
            session_id="sess-long",
            release="done",
            expected_revision=claimed.revision,
        )
        self.assertIsNone(self.store.pending_checkpoint())

    def test_same_session_edit_after_clean_handoff_and_no_git_second_edit(self) -> None:
        target = self.root / "notes.md"
        target.write_text("version 1\n", encoding="utf-8")
        task = self.store.task_start(
            task_id="t-nogit", title="No git", goal="verify", agent="worker-a", session_id="sess-ng",
        )
        self.store.handoff(
            task_id=task.id,
            agent="worker-a",
            summary="v1 done",
            files=["notes.md"],
            session_id="sess-ng",
            release="pending",
            expected_revision=task.revision,
        )
        self._run_hook(
            {"hook_event_name": "Stop", "session_id": "sess-ng", "changed_files": ["notes.md"]},
            args=["--client", "codex", "--no-git"],
        )
        self.assertIsNone(self.store.pending_checkpoint())

        target.write_text("version 2\n", encoding="utf-8")
        self._run_hook(
            {"hook_event_name": "Stop", "session_id": "sess-ng", "changed_files": ["notes.md"]},
            args=["--client", "codex", "--no-git"],
        )
        cp = self.store.pending_checkpoint()
        self.assertIsNotNone(cp)
        self.assertEqual(cp["changed_files"], ["notes.md"])

    def test_legacy_same_session_handoff_without_snapshot_still_suppresses(self) -> None:
        task = self.store.task_start(
            task_id="t-legacy", title="Legacy", goal="verify", agent="worker-a", session_id="sess-leg",
        )
        self.store.handoff(
            task_id=task.id,
            agent="worker-a",
            summary="legacy handoff",
            session_id="sess-leg",
            release="done",
            expected_revision=task.revision,
        )
        snap_file = self.mem_dir / "checkpoints" / "last-handoff.json"
        if snap_file.exists():
            snap_file.unlink()
        self._run_hook(
            {"hook_event_name": "Stop", "session_id": "sess-leg", "changed_files": ["legacy.py"]},
            args=["--client", "codex", "--no-git"],
        )
        self.assertIsNone(self.store.pending_checkpoint())

    def test_stop_hook_trims_large_checkpoint_file(self) -> None:
        self.checkpoint_file.parent.mkdir(parents=True, exist_ok=True)
        # Exceed 64KB cap with dummy historical lines.
        dummy = json.dumps({"ts": "2026-12-01T00:00:00+00:00", "event": "Stop", "session_id": "old", "changed_files": ["x" * 120], "changed_count": 1})
        self.checkpoint_file.write_text("\n".join([dummy] * 400) + "\n", encoding="utf-8")
        self.assertGreater(self.checkpoint_file.stat().st_size, 64 * 1024)

        res = self._run_hook(
            {"hook_event_name": "Stop", "session_id": "latest", "changed_files": ["final.py"]},
            args=["--client", "codex", "--no-git"],
        )
        self.assertEqual(res.returncode, 0)
        lines = [json.loads(line) for line in self.checkpoint_file.read_text(encoding="utf-8").splitlines() if line.strip()]
        self.assertEqual(len(lines), 50)
        self.assertEqual(lines[-1]["session_id"], "latest")


if __name__ == "__main__":
    unittest.main()
