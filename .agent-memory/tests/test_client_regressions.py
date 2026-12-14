"""FICTIONAL 回归：OpenCode V2 全局 MCP timeout 不应误判成 V1 server。"""
from pathlib import Path
import json
import sys
import tempfile
import unittest

HOME = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HOME))
import memory


class OpenCodeV2SettingsTests(unittest.TestCase):
    def test_shipped_portable_sources_equal_the_generator(self):
        root = HOME.parent
        clients = memory._clients()
        for relative, expected in clients.templates(tuple(clients.PROFILES)).items():
            if relative.startswith(".agent-memory/integrations/"):
                continue
            with self.subTest(path=relative):
                self.assertEqual((root / relative).read_bytes(), expected.encode("utf-8"),
                    "发行规则/Skill 不能与生成器漂移，否则干净 clone 的 init 会报自定义冲突")

    def test_doctor_does_not_report_unselected_client_rules_as_missing(self):
        with tempfile.TemporaryDirectory(prefix="fictional-selected-client-doctor-") as temporary:
            root = Path(temporary).resolve()
            memory.install(root, clients="generic")
            result = memory.MemoryStore(root).doctor()
            self.assertEqual(result["missing_entry_files"], [],
                "只安装 generic 时，其他客户端入口并不是缺失的必装文件")
            self.assertEqual(result["entry_files"], ["AGENTS.md"])
            memory.configure_clients(root, "codex", apply=True)
            self.assertEqual(memory.MemoryStore(root).doctor()["missing_entry_files"], [])

    def test_doctor_detects_missing_rule_added_by_clients_apply(self):
        with tempfile.TemporaryDirectory(prefix="fictional-applied-client-doctor-") as temporary:
            root = Path(temporary).resolve()
            memory.install(root, clients="generic")
            memory.configure_clients(root, "cursor", apply=True)
            rule = ".cursor/rules/agent-memory.mdc"
            result = memory.MemoryStore(root).doctor()
            self.assertEqual(result["entry_files"], ["AGENTS.md", rule],
                "clients --apply 写入清单后，doctor 必须采用新增 profile")
            (root / rule).unlink()
            result = memory.MemoryStore(root).doctor()
            self.assertEqual(result["entry_files"], ["AGENTS.md"])
            self.assertEqual(result["missing_entry_files"], [rule],
                "已选 profile 的入口被删除后仍必须报告真正缺失")

    def test_v2_server_merge_preserves_documented_global_timeout(self):
        with tempfile.TemporaryDirectory(prefix="fictional-opencode-v2-") as temporary:
            root = Path(temporary).resolve()
            memory.install(root, clients="generic")
            existing = {"mcp": {"timeout": {"startup": 45000, "catalog": 30000}, "servers": {
                "fixture-server": {"type": "local", "command": ["FICTIONAL"]}}},
                "fixture-custom": {"preserve": True}}
            path = root / "opencode.json"
            path.write_text(json.dumps(existing), encoding="utf-8")
            result = memory.configure_clients(root, "opencode-v2", apply=True)
            self.assertEqual(result["manual"], [], "官方 V2 mcp.timeout 不是 V1 直接服务器条目")
            current = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(current["mcp"]["timeout"], existing["mcp"]["timeout"])
            self.assertEqual(current["mcp"]["servers"]["fixture-server"], existing["mcp"]["servers"]["fixture-server"])
            self.assertEqual(current["fixture-custom"], existing["fixture-custom"])
            self.assertIn("project-memory", current["mcp"]["servers"])
            before = path.read_bytes()
            memory.configure_clients(root, "opencode-v2", apply=True)
            self.assertEqual(path.read_bytes(), before)

    def test_v2_accepts_documented_timeout_boundaries_and_empty_object(self):
        for timeout in ({}, {"execution": 1}, {"startup": 9007199254740991}):
            with self.subTest(timeout=timeout), tempfile.TemporaryDirectory(
                    prefix="fictional-opencode-v2-valid-timeout-") as temporary:
                root = Path(temporary).resolve()
                memory.install(root, clients="generic")
                path = root / "opencode.json"
                path.write_text(json.dumps({"mcp": {"timeout": timeout}}), encoding="utf-8")
                result = memory.configure_clients(root, "opencode-v2", apply=True)
                self.assertEqual(result["manual"], [])
                self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["mcp"]["timeout"], timeout)
                before = path.read_bytes()
                memory.configure_clients(root, "opencode-v2", apply=True)
                self.assertEqual(path.read_bytes(), before)

    def test_v2_rejects_v1_server_named_timeout_in_either_enabled_state(self):
        for enabled in (True, False):
            with self.subTest(enabled=enabled), tempfile.TemporaryDirectory(
                    prefix="fictional-opencode-v1-timeout-server-") as temporary:
                root = Path(temporary).resolve()
                memory.install(root, clients="generic")
                path = root / "opencode.json"
                original = json.dumps({"mcp": {"timeout": {
                    "type": "local", "command": ["FICTIONAL"], "enabled": enabled}}},
                    indent=2).encode("utf-8") + b"\n"
                path.write_bytes(original)

                def snapshot():
                    return {str(item.relative_to(root)): item.read_bytes()
                            for item in root.rglob("*") if item.is_file()}

                for mode in ({"apply": False}, {"check": True}):
                    before = snapshot()
                    result = memory.configure_clients(root, "opencode-v2", **mode)
                    self.assertFalse(result["configuration_ok"])
                    self.assertTrue(any("opencode.json" in item for item in result["manual"]))
                    self.assertEqual(snapshot(), before, "preview/check 不得写配置、片段或清单")
                result = memory.configure_clients(root, "opencode-v2", apply=True)
                self.assertFalse(result["configuration_ok"])
                self.assertTrue(result["manual"])
                self.assertEqual(path.read_bytes(), original)
                self.assertNotIn("servers", json.loads(path.read_text(encoding="utf-8"))["mcp"])

    def test_v2_rejects_malformed_or_unrecognized_global_timeout(self):
        invalid = (
            None, True, 1, "45000", [],
            {"startup": 0}, {"catalog": -1}, {"execution": 1.5}, {"startup": False},
            {"catalog": None}, {"execution": []}, {"startup": 9007199254740992},
            {"unknown": 1}, {"startup": 45000, "type": "local"},
        )
        with tempfile.TemporaryDirectory(prefix="fictional-opencode-v2-bad-timeout-") as temporary:
            root = Path(temporary).resolve()
            memory.install(root, clients="generic")
            path = root / "opencode.json"
            for timeout in invalid:
                with self.subTest(timeout=timeout):
                    original = json.dumps({"mcp": {"timeout": timeout}}, indent=2).encode("utf-8") + b"\n"
                    path.write_bytes(original)
                    before = {str(item.relative_to(root)): item.read_bytes()
                              for item in root.rglob("*") if item.is_file()}
                    for mode in ({"apply": False}, {"check": True}):
                        result = memory.configure_clients(root, "opencode-v2", **mode)
                        self.assertFalse(result["configuration_ok"])
                        self.assertTrue(any("opencode.json" in item for item in result["manual"]))
                        after = {str(item.relative_to(root)): item.read_bytes()
                                 for item in root.rglob("*") if item.is_file()}
                        self.assertEqual(after, before, "preview/check 不得写配置、片段或清单")
                    result = memory.configure_clients(root, "opencode-v2", apply=True)
                    self.assertFalse(result["configuration_ok"])
                    self.assertTrue(result["manual"])
                    self.assertEqual(path.read_bytes(), original)

    def test_opencode_switch_replaces_only_the_conflicting_profile(self):
        for first, second in (("opencode-v1", "opencode-v2"), ("opencode-v2", "opencode-v1")):
            with self.subTest(first=first, second=second), tempfile.TemporaryDirectory(
                    prefix="fictional-opencode-switch-") as temporary:
                root = Path(temporary).resolve()
                memory.install(root, clients=f"{first},cline,trae")
                record = memory.MemoryStore(root).remember(
                    kind="fact", title="FICTIONAL preserved switch record",
                    body="FICTIONAL preserve original record", agent="fixture")
                record_path = root / ".agent-memory/records" / f"{record.id}.md"
                config_path = root / "opencode.json"
                original_config = config_path.read_bytes()
                original_record = record_path.read_bytes()

                def snapshot():
                    return {str(path.relative_to(root)): path.read_bytes()
                            for path in root.rglob("*") if path.is_file()}

                for mode in ({"apply": False}, {"check": True}):
                    before = snapshot()
                    memory.configure_clients(root, second, **mode)
                    self.assertEqual(snapshot(), before, "preview/check 不得修复清单或写配置")

                result = memory.configure_clients(root, second, apply=True)
                self.assertTrue(result["manual"], "已有另一 schema 时仍必须保留配置并报告 manual")
                self.assertEqual(config_path.read_bytes(), original_config)
                self.assertEqual(record_path.read_bytes(), original_record)
                manifest = json.loads((root / ".agent-memory/.kit-install.json").read_text(encoding="utf-8"))
                self.assertEqual(manifest["clients"]["profiles"], ["generic", "cline", "trae", second],
                                 "显式选择的新 schema 替换旧 schema，其他 manual profile 必须保留")
                self.assertEqual(memory.MemoryStore(root).doctor()["missing_entry_files"], [])

    def test_repeated_install_and_init_replace_opencode_profile_without_touching_records(self):
        for first, second in (("opencode-v1", "opencode-v2"), ("opencode-v2", "opencode-v1")):
            for operation in ("install", "init"):
                with self.subTest(first=first, operation=operation), tempfile.TemporaryDirectory(
                        prefix="fictional-opencode-repeat-") as temporary:
                    root = Path(temporary).resolve()
                    memory.install(root, clients=first)
                    record = memory.MemoryStore(root).remember(
                        kind="fact", title="FICTIONAL preserved repeat record",
                        body="FICTIONAL preserve original record", agent="fixture")
                    record_path = root / ".agent-memory/records" / f"{record.id}.md"
                    config_path = root / "opencode.json"
                    original_config = config_path.read_bytes()
                    original_record = record_path.read_bytes()
                    result = (memory.install(root, clients=second) if operation == "install"
                              else memory.scaffold(root, "fixture", clients=second))
                    self.assertTrue(result["manual"])
                    self.assertEqual(config_path.read_bytes(), original_config)
                    self.assertEqual(record_path.read_bytes(), original_record)
                    manifest = json.loads((root / ".agent-memory/.kit-install.json").read_text(encoding="utf-8"))
                    self.assertEqual(manifest["clients"]["profiles"], ["generic", second])
                    memory.MemoryStore(root).doctor()

    def test_explicit_mixed_opencode_request_fails_without_any_writes(self):
        with tempfile.TemporaryDirectory(prefix="fictional-opencode-explicit-mix-") as temporary:
            root = Path(temporary).resolve()
            memory.install(root, clients="generic")
            before = {str(path.relative_to(root)): path.read_bytes()
                      for path in root.rglob("*") if path.is_file()}
            operations = (
                lambda: memory.install(root, clients="opencode-v1,opencode-v2"),
                lambda: memory.scaffold(root, "fixture", clients="opencode-v1,opencode-v2"),
                lambda: memory.configure_clients(root, "opencode-v1,opencode-v2", apply=True),
            )
            for operation in operations:
                with self.assertRaisesRegex(ValueError, "opencode-v1.*opencode-v2"):
                    operation()
                after = {str(path.relative_to(root)): path.read_bytes()
                         for path in root.rglob("*") if path.is_file()}
                self.assertEqual(after, before)

    def test_poisoned_opencode_manifest_requires_explicit_recovery(self):
        with tempfile.TemporaryDirectory(prefix="fictional-opencode-poisoned-") as temporary:
            root = Path(temporary).resolve()
            memory.install(root, clients="opencode-v1")
            config_path = root / "opencode.json"
            original_config = config_path.read_bytes()
            manifest_path = root / ".agent-memory/.kit-install.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["clients"]["profiles"].append("opencode-v2")
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            poisoned = manifest_path.read_bytes()
            with self.assertRaisesRegex(ValueError, "opencode-v1.*opencode-v2"):
                memory.MemoryStore(root).doctor()
            self.assertEqual(manifest_path.read_bytes(), poisoned,
                             "doctor 不得猜测要删除哪个历史 profile")

            result = memory.configure_clients(root, "opencode-v2", apply=True)
            self.assertTrue(result["manual"])
            self.assertEqual(config_path.read_bytes(), original_config)
            recovered = json.loads(manifest_path.read_text(encoding="utf-8"))
            self.assertEqual(recovered["clients"]["profiles"], ["generic", "opencode-v2"])
            memory.MemoryStore(root).doctor()


if __name__ == "__main__":
    unittest.main()
