"""FICTIONAL installer path fixtures; all redirects stay in one temporary tree."""
from __future__ import annotations

import contextlib
import errno
import io
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import memory  # noqa: E402


class InstallPathTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="fictional-install-paths-")
        self.addCleanup(temporary.cleanup)
        self.workspace = Path(temporary.name).resolve()
        self.counter = 0

    def fixture(self, marked=True):
        case = self.workspace / str(self.counter)
        self.counter += 1
        target, outside = case / "project with spaces", case / "external with spaces"
        target.mkdir(parents=True)
        outside.mkdir()
        for home in ([target / ".agent-memory", outside] if marked else [outside]):
            home.mkdir(exist_ok=True)
            (home / ".kit").write_text(f"{memory.KIT_MARKER} {memory.KIT_VERSION}\n", encoding="utf-8")
            for name in memory.INSTALL_FILES:
                path = home / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("FICTIONAL preserve installed or external tool\n", encoding="utf-8")
        (outside / "test_memory.py").write_text("FICTIONAL external sentinel\n", encoding="utf-8")
        return target, outside

    def symlink(self, link, destination, directory=False):
        link.parent.mkdir(parents=True, exist_ok=True)
        try:
            link.symlink_to(destination, target_is_directory=directory)
        except OSError as error:
            if error.errno in (errno.EPERM, errno.EACCES, errno.ENOSYS, errno.ENOTSUP) or getattr(error, "winerror", None) in (50, 1314):
                self.skipTest(f"Filesystem symlink capability unavailable: {error}")
            raise
        self.addCleanup(link.unlink)

    def require_symlinks(self):
        # Probe outside subTest so an unavailable privilege produces one skip per test.
        self.symlink(self.workspace / "symlink-probe", self.workspace / "absent")

    def directory_redirect(self, link, destination, kind):
        link.parent.mkdir(parents=True, exist_ok=True)
        if link.exists():
            link.rename(link.with_name(link.name + "-original"))
        if kind == "symlink":
            self.symlink(link, destination, directory=True)
            return
        self.assertEqual(os.name, "nt")
        result = subprocess.run(
            ["cmd.exe", "/d", "/c", "mklink", "/J", str(link), str(destination)],
            capture_output=True, encoding="utf-8", errors="replace", timeout=15,
        )
        if result.returncode:
            self.skipTest(f"mklink /J capability unavailable ({result.returncode}): {result.stdout} {result.stderr}")
        # Remove only this junction, before TemporaryDirectory can recursively clean fixtures.
        self.addCleanup(link.rmdir)
        self.assertFalse(link.is_symlink())
        self.assertTrue(link.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT)

    def snapshot(self):
        result = {}
        pending = [self.workspace]
        while pending:
            path = pending.pop()
            info = path.lstat()
            key = str(path.relative_to(self.workspace))
            if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
                result[key] = ("redirect", os.readlink(path))
            elif stat.S_ISDIR(info.st_mode):
                result[key] = ("directory", info.st_mtime_ns)
                pending.extend(path.iterdir())
            else:
                result[key] = ("file", info.st_mode, info.st_mtime_ns, path.read_bytes())
        return result

    def assert_rejected_without_writes(self, target):
        before = self.snapshot()
        # 入口现在按 profile 选择；本套路径用例显式选择所有非互斥 profile。
        selected = ",".join(name for name in memory._clients().PROFILES if name != "opencode-v1")
        for entry in ("install", "scaffold", "init-cli", "install-cli"):
            with self.subTest(entry=entry):
                if entry in ("install", "scaffold"):
                    with self.assertRaisesRegex(ValueError, "manual"):
                        getattr(memory, entry)(target, "fixture-installer", clients=selected)
                else:
                    args = (["--project-root", str(target), "init", "--clients", selected] if entry == "init-cli"
                            else ["install", "--target", str(target), "--clients", selected])
                    errors = io.StringIO()
                    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(errors):
                        self.assertEqual(memory.main(args), 2)
                    self.assertIn("manual", errors.getvalue())
                self.assertEqual(self.snapshot(), before, "Rejected input must not change target or external fixtures")

    def home_redirect(self, kind):
        target, outside = self.fixture()
        self.directory_redirect(target / ".agent-memory", outside, kind)
        self.assert_rejected_without_writes(target)

    def _tests_redirect(self, kind):
        target, outside = self.fixture()
        self.directory_redirect(target / ".agent-memory/tests", outside, kind)
        self.assert_rejected_without_writes(target)

    def client_redirects(self, kind):
        for relative in (".claude", ".cursor", ".cursor/rules", ".agent-memory/integrations", ".clinerules", ".github"):
            with self.subTest(path=relative):
                target, outside = self.fixture()
                self.directory_redirect(target / relative, outside, kind)
                self.assert_rejected_without_writes(target)

    def data_redirects(self, kind):
        for relative in ("records", "tasks", "events", "archive", "versions", "versions/nested"):
            with self.subTest(path=relative):
                target, outside = self.fixture()
                self.directory_redirect(target / ".agent-memory" / relative, outside, kind)
                self.assert_rejected_without_writes(target)

    def root_redirects(self, kind):
        for form in ("root", "ancestor", "dotdot"):
            with self.subTest(form=form):
                target, outside = self.fixture()
                alias = target.parent / "redirect"
                destination = target if form == "root" else target.parent if form == "ancestor" else outside
                self.directory_redirect(alias, destination, kind)
                supplied = alias if form == "root" else alias / target.name if form == "ancestor" else alias / ".." / target.name
                self.assert_rejected_without_writes(supplied)

    @unittest.skipUnless(os.name == "nt", "Windows junctions require Windows")
    def test_home_junction(self):
        self.home_redirect("junction")

    @unittest.skipUnless(os.name == "nt", "Windows junctions require Windows")
    def test_tests_junction(self):
        self._tests_redirect("junction")

    @unittest.skipUnless(os.name == "nt", "Windows junctions require Windows")
    def test_client_ancestor_junctions(self):
        self.client_redirects("junction")

    @unittest.skipUnless(os.name == "nt", "Windows junctions require Windows")
    def test_memory_data_junctions(self):
        self.data_redirects("junction")

    @unittest.skipUnless(os.name == "nt", "Windows junctions require Windows")
    def test_root_junctions_and_dotdot(self):
        self.root_redirects("junction")

    def test_home_symlink(self):
        self.require_symlinks()
        self.home_redirect("symlink")

    def test_tests_symlink(self):
        self.require_symlinks()
        self._tests_redirect("symlink")

    def test_client_ancestor_symlinks(self):
        self.require_symlinks()
        self.client_redirects("symlink")

    def test_memory_data_symlinks(self):
        self.require_symlinks()
        self.data_redirects("symlink")

    def test_root_symlinks_and_dotdot(self):
        self.require_symlinks()
        self.root_redirects("symlink")

    def test_file_symlinks(self):
        self.require_symlinks()
        relatives = [
            *(f".agent-memory/{name}" for name in (
                *memory.INSTALL_FILES, ".kit", ".kit-install.json", "config.json", ".lock",
                "index.sqlite3", "index.sqlite3-journal", "index.sqlite3-wal", "index.sqlite3-shm",
                "PROTOCOL.md", "POLICY.md", "README.md", "NOW.md", "MEMORY.md", "BOARD.md",
                "HANDOFF.md", "CURRENT.json", "records/fixture.md", "tasks/fixture.json",
                "events/fixture.jsonl", "versions/nested/fixture.md", "checkpoints/pending.jsonl",
            )),
            "memory.py", "agent-memory", "agent-memory.cmd", *memory.ENTRY_FILES,
            ".mcp.json", ".claude/settings.local.json", ".claude/settings.json", ".codex/hooks.json",
        ]
        for relative in relatives:
            with self.subTest(path=relative):
                target, outside = self.fixture()
                destination = outside / "fixture-file"
                content = f"{memory.KIT_MARKER} {memory.KIT_VERSION}\n" if relative == ".agent-memory/.kit" else "{}\n"
                destination.write_text(content, encoding="utf-8")
                link = target / relative
                if link.exists():
                    link.unlink()
                self.symlink(link, destination)
                self.assert_rejected_without_writes(target)

    def test_dangling_file_symlinks(self):
        self.require_symlinks()
        for relative in (".agent-memory/tests/test_memory.py", ".agent-memory/index.sqlite3", ".claude/settings.local.json"):
            with self.subTest(path=relative):
                target, outside = self.fixture()
                link = target / relative
                if link.exists():
                    link.unlink()
                destination = outside / "must-not-be-created"
                self.symlink(link, destination)
                self.assert_rejected_without_writes(target)
                self.assertFalse(destination.exists())

    def test_internal_symlink_is_also_refused(self):
        self.require_symlinks()
        target, _ = self.fixture()
        destination = target / "innocent.txt"
        destination.write_text("FICTIONAL preserve internal sentinel", encoding="utf-8")
        self.symlink(target / "memory.py", destination)
        self.assert_rejected_without_writes(target)

    def test_fresh_install_and_repeated_scaffold_remain_valid(self):
        target, _ = self.fixture(marked=False)
        report = memory.install(target)
        self.assertEqual(report["manual"], [])
        self.assertEqual(len(report["copied"]), len(memory.INSTALL_FILES))
        store = memory.MemoryStore(target)
        record = store.remember(kind="fact", title="FICTIONAL", body="preserve", agent="fixture")
        self.assertEqual(memory.scaffold(target, "fixture")["manual"], [])
        self.assertEqual(memory.install(target)["manual"], [])
        self.assertEqual(store.get(record.id).body, "preserve")

    def test_reinstall_detaches_hardlinked_tools_from_external_files(self):
        for name in memory.INSTALL_FILES:
            with self.subTest(path=name):
                target, outside = self.fixture()
                memory.install(target)
                destination = target / ".agent-memory" / name
                sentinel = outside / "hardlink-sentinel"
                original = f"FICTIONAL external sentinel for {name}\n".encode("utf-8")
                sentinel.write_bytes(original)
                destination.unlink()
                try:
                    os.link(sentinel, destination)
                except OSError as error:
                    if error.errno in (errno.EPERM, errno.EACCES, errno.ENOSYS, errno.ENOTSUP):
                        self.skipTest(f"Filesystem hard link capability unavailable: {error}")
                    raise
                self.assertTrue(os.path.samefile(sentinel, destination))

                memory.install(target)

                self.assertEqual(sentinel.read_bytes(), original)
                self.assertEqual(destination.read_bytes(), (Path(memory.__file__).parent / name).read_bytes())
                self.assertFalse(os.path.samefile(sentinel, destination))

    def test_missing_project_root_is_not_created(self):
        self.assert_rejected_without_writes(self.workspace / "nonexistent")


if __name__ == "__main__":
    unittest.main()
