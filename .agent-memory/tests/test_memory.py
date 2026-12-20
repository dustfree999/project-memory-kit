"""共享记忆层的回归测试。

运行方式（在项目根目录）：

    python -m unittest discover -s .agent-memory/tests -v
"""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import shutil
import sys
import tempfile
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import memory  # noqa: E402


class MemoryTestCase(unittest.TestCase):
    """每个用例一个独立的临时项目，互不影响。"""

    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="agent-memory-test-"))
        self.store = memory.MemoryStore(self.tmp)

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    # -- 基础事实源 --------------------------------------------------------

    def test_markdown_is_source_of_truth_and_index_rebuilds(self) -> None:
        record = self.store.remember(
            kind="fact", title="服务端口是 8080", body="后端监听 8080。",
            agent="codex",
        )
        self.assertTrue((self.store.records_dir / f"{record.id}.md").exists())
        self.store.db_path.unlink()
        self.store.reindex()
        self.assertEqual(self.store.get(record.id).title, "服务端口是 8080")

    def test_record_round_trips_all_fields(self) -> None:
        record = self.store.remember(
            kind="lesson", title="中文参数会乱码", body="需要 reconfigure utf-8。",
            agent="codex", scope="backend/auth", tags=["windows", "编码"],
            source="测试输出", confidence="high", importance=0.9,
            applies_to=["src/**/*.py"],
        )
        loaded = self.store.get(record.id)
        self.assertEqual(loaded.scope, "backend/auth")
        self.assertEqual(loaded.tags, ("windows", "编码"))
        self.assertEqual(loaded.confidence, "high")
        self.assertAlmostEqual(loaded.importance, 0.9)
        self.assertEqual(loaded.source, "测试输出")

    def test_hash_reflects_content(self) -> None:
        record = self.store.remember(
            kind="fact", title="A", body="B", agent="codex"
        )
        self.assertEqual(len(record.content_hash), 64)
        self.assertEqual(record.content_hash, self.store.content_hash(record))

    # -- 检索 --------------------------------------------------------------

    def test_search_respects_scope(self) -> None:
        self.store.remember(kind="fact", title="全局规则", body="x", agent="a", scope="project")
        self.store.remember(kind="fact", title="后端专用", body="x", agent="a", scope="backend/auth")
        self.store.remember(kind="fact", title="前端专用", body="x", agent="a", scope="frontend/ui")

        backend = self.store.search("", scope="backend/auth", limit=50)
        titles = {record.title for record in backend}
        self.assertIn("后端专用", titles)
        self.assertIn("全局规则", titles)
        self.assertNotIn("前端专用", titles)

    def test_search_respects_expiry(self) -> None:
        self.store.remember(
            kind="fact", title="已过期", body="x", agent="a",
            expires_at="2020-01-01T00:00:00+00:00",
        )
        self.store.remember(kind="fact", title="仍有效", body="x", agent="a")
        titles = {record.title for record in self.store.search("", limit=50)}
        self.assertEqual(titles, {"仍有效"})

    def test_search_respects_supersession(self) -> None:
        old = self.store.remember(kind="decision", title="用 MySQL", body="x", agent="a")
        new = self.store.remember(
            kind="decision", title="改用 PostgreSQL", body="x", agent="a",
            supersedes=[old.id],
        )
        self.assertEqual(self.store.get(old.id).status, "superseded")
        self.assertEqual(self.store.get(old.id).superseded_by, new.id)
        self.assertIn(old.id, self.store.get(new.id).supersedes)
        titles = {record.title for record in self.store.search("", limit=50)}
        self.assertEqual(titles, {"改用 PostgreSQL"})

    def test_chinese_bigram_search(self) -> None:
        self.store.remember(
            kind="lesson", title="登录流程的坑", body="会话校验顺序写反了。", agent="a"
        )
        self.assertEqual(len(self.store.search("登录")), 1)
        self.assertEqual(len(self.store.search("流程")), 1)
        self.assertEqual(len(self.store.search("会话校验")), 1)

    def test_search_can_match_kind_in_chinese(self) -> None:
        self.store.remember(kind="decision", title="选 SQLite", body="x", agent="a")
        self.store.remember(kind="fact", title="端口 8080", body="x", agent="a")
        hits = self.store.search("决策")
        self.assertEqual([record.kind for record in hits], ["decision"])

    def test_importance_and_recency_affect_ordering(self) -> None:
        self.store.remember(kind="note", title="备忘", body="x", agent="a")
        self.store.remember(kind="constraint", title="禁令", body="x", agent="a",
            source="测试用例")
        ranked = self.store.search("", limit=10)
        self.assertEqual(ranked[0].kind, "constraint")

    def test_constraint_stays_first_even_when_old(self) -> None:
        # 一条很旧的约束不能被一条刚写的笔记压下去——这是排序最危险的失败模式。
        old = self.store.remember(kind="constraint", title="禁令", body="x", agent="a",
            source="测试用例")
        path = self.store.records_dir / f"{old.id}.md"
        text = path.read_text(encoding="utf-8")
        data = json.loads(text[4:].split("\n---\n", 1)[0])
        data["updated_at"] = "2020-01-01T00:00:00+00:00"
        data["created_at"] = "2020-01-01T00:00:00+00:00"
        path.write_text(
            "---\n" + json.dumps(data, ensure_ascii=False, indent=2) + "\n---\n\nx\n",
            encoding="utf-8",
        )
        self.store.reindex()
        self.store.remember(kind="note", title="刚写的备忘", body="x", agent="a")
        self.assertEqual(self.store.search("", limit=5)[0].kind, "constraint")

    def test_long_query_still_finds_relevant_record(self) -> None:
        # 长中文句子的相邻二元组大多匹配不到，任何按覆盖率一刀切的门禁
        # 都会把它整条打成 0 分——从「排得低」变成「看不见」。
        self.store.remember(
            kind="fact", title="数据库连接池配置", body="连接池大小设为 20。", agent="a"
        )
        self.store.remember(kind="fact", title="前端构建", body="npm run build。", agent="a")
        hits = self.store.search("数据库连接池超时以后应该怎么处理", limit=5)
        self.assertEqual([record.title for record in hits], ["数据库连接池配置"])

    def test_unrelated_query_returns_nothing(self) -> None:
        self.store.remember(kind="fact", title="数据库连接池", body="大小 20。", agent="a")
        self.assertEqual(self.store.search("股票估值方法"), [])

    def test_constraint_shows_provenance(self) -> None:
        # 一条来源不明的约束会污染每次会话，所以上下文里必须带出处。
        self.store.remember(
            kind="constraint", title="不得提交密钥", body="任何凭据都不行。",
            agent="codex", source="用户 2026-11-09 指令", confidence="high",
        )
        text = self.store.context("")
        self.assertIn("codex", text)
        self.assertIn("置信度 high", text)

    def test_archived_record_is_still_gettable(self) -> None:
        old = self.store.remember(kind="fact", title="旧", body="x", agent="a")
        self.store.remember(kind="fact", title="新", body="x", agent="a", supersedes=[old.id])
        self.store.gc(archive=True)
        self.assertFalse((self.store.records_dir / f"{old.id}.md").exists())
        # 搬迁不等于删除：按 id 仍然取得到。
        self.assertEqual(self.store.get(old.id).title, "旧")

    def test_orphan_record_file_is_reconciled(self) -> None:
        # 模拟「文件已落盘、索引没提交」的崩溃残局。
        record = self.store.remember(kind="fact", title="A", body="B", agent="a")
        self.store.db_path.unlink()
        self.store = memory.MemoryStore(self.tmp)
        self.assertEqual(self.store.get(record.id).title, "A")

    def test_search_ranked_explains_score(self) -> None:
        self.store.remember(kind="fact", title="端口 8080", body="x", agent="a")
        ranked = self.store.search_ranked("端口")
        self.assertTrue(ranked)
        breakdown = ranked[0][1]
        for key in ("score", "recency", "importance", "relevance", "reasons"):
            self.assertIn(key, breakdown)
        self.assertIn("relevance", breakdown["reasons"])

    # -- 上下文预算 --------------------------------------------------------

    def test_context_always_includes_constraints(self) -> None:
        self.store.remember(
            kind="constraint", title="不得提交密钥", body="任何情况下都不行。",
            agent="a", source="用户指令",
        )
        with self.store.batch():
            for index in range(30):
                self.store.remember(
                    kind="fact", title=f"噪声 {index}", body="无关内容" * 20, agent="a"
                )
        text = self.store.context("完全无关的查询", budget=1200)
        self.assertIn("不得提交密钥", text)
        self.assertLessEqual(len(text), 1200 + 40)

    def test_context_respects_budget(self) -> None:
        with self.store.batch():
            for index in range(40):
                self.store.remember(
                    kind="fact", title=f"事实 {index}", body="很长的正文内容。" * 40, agent="a"
                )
        text = self.store.context("事实", budget=900)
        self.assertLessEqual(len(text), 940)

    # -- 任务与租约 --------------------------------------------------------

    def test_task_lease_is_exclusive(self) -> None:
        task = self.store.task_start(
            task_id="t1", title="重构", goal="不改公开 API", agent="codex"
        )
        self.assertEqual(task.state, "active")
        self.assertEqual(task.owner, "codex")
        # 租约还在，别的 agent 不能直接抢。
        with self.assertRaises(PermissionError):
            self.store.task_claim("t1", agent="claude", lease_minutes=30)
        # 主动释放后可以接管。
        self.store.task_release("t1", agent="codex", state="pending")
        claimed = self.store.task_claim("t1", agent="claude", lease_minutes=30)
        self.assertEqual(claimed.owner, "claude")

    def test_owner_without_lease_is_claimable(self) -> None:
        # 只有 owner 没有租约，说明没人在做——别人应该能直接接手。
        self.store.task_start(task_id="t1", title="重构", goal="x", agent="codex")
        task = self.store.get_task("t1")
        task.owner = "codex"
        task.lease_until = None
        self.store._write_task(task)
        claimed = self.store.task_claim("t1", agent="claude", lease_minutes=10)
        self.assertEqual(claimed.owner, "claude")

    def test_expired_lease_can_be_reclaimed(self) -> None:
        self.store.task_start(task_id="t1", title="重构", goal="x", agent="codex")
        task = self.store.get_task("t1")
        task.lease_until = "2020-01-01T00:00:00+00:00"
        task.owner = "codex"
        task.state = "in_progress"
        self.store._write_task(task)
        claimed = self.store.task_claim("t1", agent="claude", lease_minutes=10)
        self.assertEqual(claimed.owner, "claude")

    def test_task_release_and_close(self) -> None:
        self.store.task_start(task_id="t1", title="重构", goal="x", agent="codex")
        self.store.task_claim("t1", agent="codex", lease_minutes=10)
        self.store.task_release("t1", agent="codex", state="done")
        self.assertEqual(self.store.get_task("t1").state, "done")
        with self.assertRaises(ValueError):
            self.store.task_claim("t1", agent="claude")

    def test_task_update_fields(self) -> None:
        self.store.task_start(task_id="t1", title="重构", goal="x", agent="codex")
        task = self.store.task_update(
            "t1", agent="codex", summary="改了一半",
            next_action="补测试", blocked_reason="缺数据",
        )
        self.assertEqual(task.summary, "改了一半")
        self.assertEqual(task.next_action, "补测试")
        self.assertEqual(task.blocked_reason, "缺数据")
        self.assertEqual(task.revision, 2)

    def test_forget_is_soft_delete(self) -> None:
        record = self.store.remember(kind="fact", title="错的", body="x", agent="a")
        self.store.forget(record.id, agent="a", reason="写错了")
        path = self.store.records_dir / f"{record.id}.md"
        self.assertTrue(path.exists(), "软删除必须保留文件作为审计证据")
        self.assertEqual(self.store.get(record.id).status, "forgotten")
        self.assertEqual(self.store.search("错的"), [])

    def test_events_are_recorded(self) -> None:
        self.store.remember(kind="fact", title="A", body="B", agent="codex")
        events = self.store.events(limit=10)
        self.assertTrue(events)
        self.assertEqual(events[0]["actor"], "codex")
        self.assertEqual(events[0]["action"], "remember")
        # 事件也必须落到 JSONL 审计文件里
        files = list(self.store.events_dir.glob("*.jsonl"))
        self.assertTrue(files)
        self.assertIn("remember", files[0].read_text(encoding="utf-8"))

    def test_doctor_reports_wiring(self) -> None:
        self.store.remember(kind="fact", title="A", body="B", agent="a")
        report = self.store.doctor()
        self.assertEqual(report["records"], 1)
        self.assertIn("now_md_chars", report)
        self.assertIn("verify", report)

    # -- 交接 --------------------------------------------------------------

    def test_handoff_is_resumable(self) -> None:
        self.store.task_start(task_id="t1", title="重构", goal="x", agent="codex")
        self.store.handoff(
            task_id="t1", agent="codex", to_agent="claude",
            summary="校验改完，测试没跑",
            completed=["重写 token 校验"],
            next_steps=["补测试"],
            blockers=["缺测试数据"],
            files=["src/auth.py"],
            validation=["pytest -q"],
            tried_failed=["middleware 方案不可行"],
            open_questions=["refresh token 要不要一起改"],
        )
        latest = self.store.latest_handoff("t1")
        self.assertIsNotNone(latest)
        body = latest.body
        for expected in ("校验改完", "补测试", "middleware 方案不可行", "refresh token"):
            self.assertIn(expected, body)

    def test_open_only_handoff_skips_finished_tasks(self) -> None:
        # 已完成任务的交接对新会话是误导，不能出现在热卡片上。
        self.store.task_start(task_id="done-one", title="已完成", goal="x", agent="a")
        self.store.handoff(task_id="done-one", agent="a", summary="旧的")
        self.store.task_update("done-one", agent="a", state="done")
        self.store.task_start(task_id="live-one", title="进行中", goal="x", agent="a")
        self.store.handoff(task_id="live-one", agent="a", summary="新的")

        self.assertEqual(self.store.latest_handoff().task_id, "live-one")
        self.assertEqual(self.store.latest_handoff(open_only=True).task_id, "live-one")

        self.store.task_update("live-one", agent="a", state="done")
        self.assertIsNone(self.store.latest_handoff(open_only=True))

    def test_latest_handoff_prefers_newest(self) -> None:
        self.store.remember(
            kind="handoff", title="交接：t1", body="旧", agent="a", task_id="t1"
        )
        newest = self.store.remember(
            kind="handoff", title="交接：t1", body="新", agent="b", task_id="t1"
        )
        self.assertEqual(self.store.latest_handoff("t1").id, newest.id)

    # -- 完整性 ------------------------------------------------------------

    def test_crlf_does_not_look_like_tampering(self) -> None:
        # Git 或 Windows 编辑器把换行改成 CRLF，不应该被当成篡改。
        record = self.store.remember(kind="fact", title="A", body="第一行\n第二行", agent="a")
        path = self.store.records_dir / f"{record.id}.md"
        raw = path.read_text(encoding="utf-8")
        path.write_bytes(raw.replace("\n", "\r\n").encode("utf-8"))
        report = self.store.verify()
        self.assertTrue(report["ok"], report["problems"])

    def test_manual_tampering_is_detected(self) -> None:
        record = self.store.remember(kind="fact", title="A", body="B", agent="a")
        path = self.store.records_dir / f"{record.id}.md"
        path.write_text(path.read_text(encoding="utf-8").replace("B", "C"), encoding="utf-8")
        report = self.store.verify()
        self.assertFalse(report["ok"])
        self.assertIn("hash_mismatch", {item["kind"] for item in report["problems"]})

    def test_missing_file_is_detected(self) -> None:
        record = self.store.remember(kind="fact", title="A", body="B", agent="a")
        (self.store.records_dir / f"{record.id}.md").unlink()
        kinds = {item["kind"] for item in self.store.verify()["problems"]}
        self.assertIn("index_orphan", kinds)

    def test_unindexed_file_is_detected(self) -> None:
        record = self.store.remember(kind="fact", title="A", body="B", agent="a")
        (self.store.records_dir / f"{record.id}.md").unlink()
        self.store.reindex()
        self.store.records_dir.joinpath("manual.md").write_text(
            self.store.render(memory.MemoryRecord(
                id="manual", kind="fact", scope="project", title="手写",
                body="手写内容", agent="human", created_at="2026-01-01T00:00:00+00:00",
                updated_at="2026-01-01T00:00:00+00:00",
            )),
            encoding="utf-8",
        )
        kinds = {item["kind"] for item in self.store.verify()["problems"]}
        self.assertIn("unindexed", kinds)

    def test_staleness_detects_changed_files(self) -> None:
        source = self.tmp / "src"
        source.mkdir()
        target = source / "auth.py"
        target.write_text("v1", encoding="utf-8")
        record = self.store.remember(
            kind="fact", title="auth 在 src/auth.py", body="入口函数是 login",
            agent="a", applies_to=["src/**/*.py"],
        )
        self.assertTrue(self.store.get(record.id).file_hashes)
        self.assertEqual(self.store.staleness(self.store.get(record.id)), [])
        target.write_text("v2", encoding="utf-8")
        self.assertTrue(self.store.staleness(self.store.get(record.id)))

    def test_mark_verified_refreshes_staleness(self) -> None:
        source = self.tmp / "src"
        source.mkdir()
        target = source / "auth.py"
        target.write_text("v1", encoding="utf-8")
        record = self.store.remember(
            kind="fact", title="auth", body="x", agent="a", applies_to=["src/**/*.py"]
        )
        target.write_text("v2", encoding="utf-8")
        self.assertTrue(self.store.staleness(self.store.get(record.id)))
        self.store.mark_verified(record.id, agent="claude")
        self.assertEqual(self.store.staleness(self.store.get(record.id)), [])
        self.assertIsNotNone(self.store.get(record.id).verified_at)

    def test_changed_dependency_moves_record_out_of_context_until_reviewed(self) -> None:
        source = self.tmp / "src"
        source.mkdir()
        target = source / "auth.py"
        target.write_text("v1", encoding="utf-8")
        record = self.store.remember(
            kind="lesson", title="Auth route behavior", body="The handler uses route A.",
            agent="codex", applies_to=["src/**/*.py"],
        )
        target.write_text("v2", encoding="utf-8")

        self.assertEqual(self.store.search("Auth route behavior"), [])
        reviewed = self.store.get(record.id)
        self.assertEqual(reviewed.status, "needs_review")
        self.assertIn("需要人工复核", self.store.context("Auth route behavior"))

        self.store.mark_verified(record.id, agent="codex")
        self.assertEqual(self.store.get(record.id).status, "active")
        self.assertEqual([item.id for item in self.store.search("Auth route behavior")], [record.id])

    def test_stale_verify_command_moves_record_to_review_queue(self) -> None:
        record = self.store.remember(
            kind="fact", title="Endpoint availability", body="The endpoint is available.",
            agent="codex", verify_cmd="python check_endpoint.py",
        )
        path = self.store.records_dir / f"{record.id}.md"
        text = path.read_text(encoding="utf-8")
        raw, body = text[4:].split("\n---\n", 1)
        fields = json.loads(raw)
        fields["created_at"] = fields["updated_at"] = "2020-01-01T00:00:00+00:00"
        aged = memory.MemoryRecord(**{
            **record.__dict__,
            "created_at": fields["created_at"],
            "updated_at": fields["updated_at"],
        })
        fields["content_hash"] = self.store.content_hash(aged)
        path.write_text(
            "---\n" + json.dumps(fields, ensure_ascii=False, indent=2) + "\n---\n" + body,
            encoding="utf-8",
        )
        self.store.reindex()

        self.assertEqual(self.store.search("Endpoint availability"), [])
        self.assertEqual(self.store.get(record.id).status, "needs_review")

    def test_topic_key_rejects_conflicting_decision_until_superseded(self) -> None:
        old = self.store.remember(
            kind="decision", title="Map route choice", body="Use route A.",
            agent="codex", topic_key="map.route",
        )
        duplicate = self.store.remember(
            kind="decision", title="Map route choice", body="Use route A.",
            agent="codex", topic_key="map.route",
        )
        self.assertEqual(duplicate.id, old.id)
        self.assertEqual(self.store.last_write_status, "duplicate")
        with self.assertRaisesRegex(ValueError, "supersedes"):
            self.store.remember(
                kind="decision", title="Updated map route", body="Use route B.",
                agent="codex", topic_key="map.route",
            )

        new = self.store.remember(
            kind="decision", title="Updated map route", body="Use route B.",
            agent="codex", topic_key="map.route", supersedes=[old.id],
        )
        self.assertEqual(self.store.get(old.id).status, "superseded")
        self.assertEqual(self.store.get(new.id).topic_key, "map.route")

    def test_unknown_agent_cannot_write_decisions_or_constraints(self) -> None:
        with self.assertRaisesRegex(ValueError, "stable --actor"):
            self.store.remember(
                kind="decision", title="Decision", body="Use route A.",
                agent="unknown-agent",
            )
        self.store.remember(kind="fact", title="Fact", body="A fact.", agent="unknown-agent")
        self.assertTrue(any("unknown-agent" in warning for warning in self.store.last_warnings))

    def test_record_keeps_client_and_session_provenance(self) -> None:
        record = self.store.remember(
            kind="lesson", title="Session provenance", body="A test-only note.",
            agent="codex-session-123", client="codex", session_id="session-123",
        )
        loaded = self.store.get(record.id)
        self.assertEqual(loaded.agent, "codex-session-123")
        self.assertEqual(loaded.client, "codex")
        self.assertEqual(loaded.session_id, "session-123")

    def test_task_update_checks_owner_and_revision(self) -> None:
        task = self.store.task_start(task_id="cas-task", title="CAS", goal="Test CAS", agent="agent-a")
        with self.assertRaises(PermissionError):
            self.store.task_update("cas-task", agent="agent-b", summary="overwrite")
        with self.assertRaisesRegex(ValueError, "revision"):
            self.store.task_update(
                "cas-task", agent="agent-a", summary="stale update",
                expected_revision=task.revision - 1,
            )
        updated = self.store.task_update(
            "cas-task", agent="agent-a", summary="current update",
            expected_revision=task.revision,
        )
        self.assertEqual(updated.revision, task.revision + 1)

    def test_task_update_from_new_session_requires_reclaim(self) -> None:
        task = self.store.task_start(
            task_id="session-task", title="Session handoff", goal="Resume safely",
            agent="stable-agent", session_id="session-a",
        )
        with self.assertRaisesRegex(ValueError, "task-claim"):
            self.store.task_update(
                task.id, agent="stable-agent", session_id="session-b", summary="stale",
            )
        claimed = self.store.task_claim(
            task.id, agent="stable-agent", session_id="session-b",
        )
        updated = self.store.task_update(
            task.id, agent="stable-agent", session_id="session-b",
            expected_revision=claimed.revision, summary="resumed",
        )
        self.assertEqual(updated.session_id, "session-b")

    def test_closing_task_archives_handoffs_from_default_context(self) -> None:
        self.store.task_start(task_id="handoff-task", title="Handoff", goal="Test lifecycle", agent="agent-a")
        record = self.store.handoff(
            task_id="handoff-task", agent="agent-a", summary="A handoff for a live task.",
        )
        self.store.task_update("handoff-task", agent="agent-a", state="done")

        self.assertEqual(self.store.get(record.id).status, "archived")
        self.assertIsNone(self.store.latest_handoff(open_only=True))
        self.assertEqual(
            self.store.latest_handoff("handoff-task", include_archived=True).id,
            record.id,
            "Explicit task resume must retain access to the archived handoff",
        )

    def test_legacy_handoff_for_closed_task_is_archived_during_maintenance(self) -> None:
        self.store.task_start(task_id="legacy-done", title="Legacy", goal="Old task", agent="agent-a")
        record = self.store.handoff(task_id="legacy-done", agent="agent-a", summary="Old handoff")
        task = self.store.get_task("legacy-done")
        task.state = "done"
        task.lease_until = None
        self.store._write_task(task)

        self.store.refresh_review_state()

        self.assertEqual(self.store.get(record.id).status, "archived")
        self.assertIsNone(self.store.latest_handoff())
        self.assertEqual(self.store.latest_handoff("legacy-done", include_archived=True).id, record.id)

    def test_scope_registry_enforces_registered_scopes(self) -> None:
        self.store.set_scope("project", label="项目全局", default=True)
        self.store.set_scope("backend", parent="project", label="后端", enforce=True)
        self.store.remember(kind="fact", title="Global fact", body="Shared.", agent="codex")
        self.store.remember(
            kind="fact", title="Backend fact", body="Backend only.", agent="codex", scope="backend/api",
        )
        with self.assertRaisesRegex(ValueError, "未登记"):
            self.store.remember(kind="fact", title="Unknown scope", body="No.", agent="codex", scope="random")

        hits = {record.title for record in self.store.search("", scope="backend", limit=50)}
        self.assertEqual(hits, {"Global fact", "Backend fact"})

    def test_recency_decay_is_longer_for_lessons_than_handoffs(self) -> None:
        old_time = "2026-10-01T00:00:00+00:00"
        lesson = memory.MemoryRecord(
            id="lesson", kind="lesson", scope="project", title="Lesson", body="x",
            agent="codex", created_at=old_time, updated_at=old_time,
        )
        handoff = memory.MemoryRecord(
            id="handoff", kind="handoff", scope="project", title="Handoff", body="x",
            agent="codex", created_at=old_time, updated_at=old_time,
        )
        lesson_score = memory.MemoryStore._breakdown(lesson, [], "project")["recency"]
        handoff_score = memory.MemoryStore._breakdown(handoff, [], "project")["recency"]
        self.assertGreater(lesson_score, handoff_score)

    def test_legacy_record_hash_survives_schema_upgrade(self) -> None:
        home = self.tmp / ".agent-memory"
        records = home / "records"
        records.mkdir(parents=True, exist_ok=True)
        legacy_payload = {
            "id": "fact-legacy", "kind": "fact", "scope": "project",
            "title": "Legacy record", "body": "Old data stays byte-for-byte stable.",
            "tags": [], "status": "active", "confidence": "medium", "importance": 0.6,
            "agent": "codex", "source": "", "created_at": "2026-01-01T00:00:00+00:00",
            "updated_at": "2026-01-01T00:00:00+00:00", "expires_at": None,
            "verified_at": None, "verified_by": None, "applies_to": [], "file_hashes": {},
            "supersedes": [], "superseded_by": None, "task_id": None,
            "verify_cmd": "", "pinned": False,
        }
        content_hash = hashlib.sha256(
            json.dumps(legacy_payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()
        stored = {**legacy_payload, "content_hash": content_hash}
        path = records / "fact-legacy.md"
        original = "---\n" + json.dumps(stored, ensure_ascii=False, indent=2) + "\n---\n\n" + legacy_payload["body"] + "\n"
        path.write_text(original, encoding="utf-8")

        store = memory.MemoryStore(self.tmp)

        self.assertEqual(path.read_text(encoding="utf-8"), original)
        self.assertTrue(store.verify()["ok"], store.verify()["problems"])

    def test_dangling_supersede_is_detected(self) -> None:
        record = self.store.remember(kind="fact", title="A", body="B", agent="a")
        path = self.store.records_dir / f"{record.id}.md"
        text = path.read_text(encoding="utf-8")
        data = json.loads(text[4:].split("\n---\n", 1)[0])
        data["superseded_by"] = "不存在"
        path.write_text(
            "---\n" + json.dumps(data, ensure_ascii=False, indent=2) + "\n---\n\nB\n",
            encoding="utf-8",
        )
        kinds = {item["kind"] for item in self.store.verify()["problems"]}
        self.assertIn("dangling_supersede", kinds)

    def test_duplicate_titles_are_flagged(self) -> None:
        self.store.remember(kind="fact", title="端口是 8080", body="x", agent="a")
        self.store.remember(kind="fact", title="端口是 8080", body="y", agent="b")
        kinds = {item["kind"] for item in self.store.verify()["problems"]}
        self.assertIn("duplicate_title", kinds)

    def test_export_round_trip(self) -> None:
        record = self.store.remember(kind="fact", title="A", body="B", agent="a")
        payload = self.store.export()
        self.assertEqual(payload["schema"], memory.SCHEMA_VERSION)
        self.assertEqual(payload["records"][0]["id"], record.id)
        self.assertEqual(payload["records"][0]["body"], "B")
        json.dumps(payload, ensure_ascii=False)  # 必须可序列化

    # -- 安全 --------------------------------------------------------------

    def test_sensitive_content_warns_by_default(self) -> None:
        # 默认策略是 warn：本地记忆库，拦下来只会逼人绕过工具，所以只提示。
        fake_pw = "hunter2" * 3
        cases = [
            "postgres://user:" + fake_pw + "@db.internal:5432/app",
            "-----BEGIN " + "RSA PRIVATE KEY-----",
            "api_key = sk-" + "abcdefghijklmnop1234",
            "password: " + fake_pw,
            "token ghp_" + "a" * 24,
        ]
        for body in cases:
            with self.subTest(body=body[:24]):
                record = self.store.remember(
                    kind="fact", title=f"配置 {body[:6]}", body=body, agent="a"
                )
                self.assertTrue(self.store.last_warnings, msg="应当给出提示")

    def test_sensitive_policy_ask_blocks(self) -> None:
        self.store.config_path.write_text(
            '{"sensitive_policy": "ask"}', encoding="utf-8"
        )
        body = "password = " + "hunter2" * 3
        with self.assertRaises(memory.SensitiveContent):
            self.store.remember(kind="fact", title="配置", body=body, agent="a")
        record = self.store.remember(
            kind="fact", title="配置", body=body, agent="a", allow_sensitive=True
        )
        self.assertEqual(record.title, "配置")

    def test_sensitive_policy_off_is_silent(self) -> None:
        self.store.config_path.write_text(
            '{"sensitive_policy": "off"}', encoding="utf-8"
        )
        record = self.store.remember(
            kind="fact", title="配置", body="password = " + "hunter2" * 3, agent="a"
        )
        self.assertEqual(record.title, "配置")
        self.assertEqual(self.store.last_warnings, [])

    def test_constraint_requires_source(self) -> None:
        # 约束会无条件注入每次会话，没有出处就无法被推翻。
        with self.assertRaises(ValueError):
            self.store.remember(
                kind="constraint", title="不许改公开 API", body="x", agent="a"
            )
        self.store.remember(
            kind="constraint", title="不许改公开 API", body="x", agent="a",
            source="用户 2026-11-09 指令",
        )

    def test_placeholder_text_is_still_allowed(self) -> None:
        # 讲「不要写密钥」这件事本身必须能存进去。
        self.store.remember(
            kind="constraint", title="不得提交密钥",
            body="任何 <令牌> 或 <私钥> 都不许入库；连接串写成 <用户>:<密码>@<主机>。",
            agent="a", source="安全规范",
        )

    def test_duplicate_is_not_written_twice(self) -> None:
        first = self.store.remember(
            kind="fact", title="端口是 8080", body="后端监听 8080。", agent="a"
        )
        second = self.store.remember(
            kind="fact", title="端口是 8080。", body=" 后端监听 8080 ", agent="b"
        )
        self.assertEqual(first.id, second.id)
        self.assertEqual(self.store.last_write_status, "duplicate")
        self.assertEqual(len(list(self.store.records_dir.glob("*.md"))), 1)

    # -- 新鲜度 ------------------------------------------------------------

    def test_verify_cmd_goes_stale(self) -> None:
        record = self.store.remember(
            kind="fact", title="端口仍是 8080", body="x", agent="a",
            verify_cmd="grep -n 8080 src/config.py",
        )
        # 把时间改老，模拟「这条记忆写了很久没人复核」。
        path = self.store.records_dir / f"{record.id}.md"
        data = json.loads(path.read_text(encoding="utf-8")[4:].split("\n---\n", 1)[0])
        data["created_at"] = data["updated_at"] = "2020-01-01T00:00:00+00:00"
        path.write_text(
            "---\n" + json.dumps(data, ensure_ascii=False, indent=2) + "\n---\n\nx\n",
            encoding="utf-8",
        )
        self.store.reindex()
        kinds = {item["kind"] for item in self.store.verify()["problems"]}
        self.assertIn("needs_review", kinds)

        # 标记复核后应当消失
        self.store.mark_verified(record.id, agent="b")
        self.assertNotIn(
            "needs_recheck", {item["kind"] for item in self.store.verify()["problems"]}
        )

    def test_pinned_is_always_in_context(self) -> None:
        self.store.remember(
            kind="lesson", title="别动生成的代码", body="改生成器，不要手改产物。",
            agent="a", pinned=True,
        )
        with self.store.batch():
            for index in range(40):
                self.store.remember(
                    kind="fact", title=f"噪声 {index}", body="无关内容" * 30, agent="a"
                )
        text = self.store.context("完全无关的查询", budget=1500)
        self.assertIn("别动生成的代码", text)

    # -- 待决问题 ----------------------------------------------------------

    def test_ask_and_resolve(self) -> None:
        question = self.store.ask(
            title="refresh token 要不要一起迁移", body="旧表还有 3 个字段在用。", agent="a"
        )
        self.assertEqual(question.kind, "question")
        self.assertIn("待决问题", self.store.context(""))

        answer = self.store.resolve_question(
            question.id, answer="先不迁移，等旧表下线。", agent="b"
        )
        self.assertEqual(answer.kind, "decision")
        self.assertEqual(self.store.get(question.id).status, "superseded")
        self.assertEqual(self.store.get(question.id).superseded_by, answer.id)
        self.assertNotIn("待决问题", self.store.context(""))

    def test_resolve_rejects_non_question(self) -> None:
        record = self.store.remember(kind="fact", title="A", body="B", agent="a")
        with self.assertRaises(ValueError):
            self.store.resolve_question(record.id, answer="x", agent="b")

    # -- 审计日志 ----------------------------------------------------------

    def test_truncated_event_log_is_repaired(self) -> None:
        self.store.remember(kind="fact", title="A", body="B", agent="a")
        log = sorted(self.store.events_dir.glob("*.jsonl"))[0]
        log.write_bytes(log.read_bytes() + b'{"ts":"2026-01-01","act')
        self.store.remember(kind="fact", title="C", body="D", agent="a")
        for line in log.read_text(encoding="utf-8").splitlines():
            json.loads(line)  # 每一行都必须能解析

    # -- 入口漂移 ----------------------------------------------------------

    def test_doctor_reports_customised_entry_files(self) -> None:
        memory.scaffold(self.tmp, "a")
        store = memory.MemoryStore(self.tmp)
        self.assertEqual(store.doctor()["customised_entry_files"], [])
        (self.tmp / "AGENTS.md").write_text("# 我改过\n", encoding="utf-8")
        self.assertIn("AGENTS.md", store.doctor()["customised_entry_files"])

    # -- 更新 --------------------------------------------------------------

    def test_update_metadata_keeps_same_record(self) -> None:
        record = self.store.remember(
            kind="fact", title="端口 8080", body="后端监听 8080。", agent="a"
        )
        updated = self.store.update(
            record.id, agent="b", importance=0.95, tags=["网络"], pinned=True,
        )
        self.assertEqual(updated.id, record.id)
        self.assertEqual(updated.importance, 0.95)
        self.assertEqual(updated.tags, ("网络",))
        self.assertTrue(updated.pinned)
        self.assertEqual(len(list(self.store.records_dir.glob("*.md"))), 1)
        self.assertEqual(self.store.history(record.id), [])
        self.assertTrue(self.store.verify()["ok"])

    def test_update_body_snapshots_previous_version(self) -> None:
        record = self.store.remember(
            kind="fact", title="端口 8080", body="旧正文。", agent="a"
        )
        self.store.update(record.id, agent="b", body="新正文。", reason="改措辞")
        self.assertEqual(self.store.get(record.id).body, "新正文。")
        versions = self.store.history(record.id)
        self.assertEqual(len(versions), 1)
        self.assertIn("旧正文", versions[0].read_text(encoding="utf-8"))
        self.assertIn("改措辞", versions[0].name)

    def test_update_refuses_superseded_record(self) -> None:
        old = self.store.remember(kind="fact", title="旧", body="x", agent="a")
        self.store.remember(
            kind="fact", title="新", body="y", agent="a", supersedes=[old.id]
        )
        with self.assertRaises(ValueError):
            self.store.update(old.id, agent="b", body="z")

    def test_update_rejects_unknown_confidence(self) -> None:
        record = self.store.remember(kind="fact", title="A", body="B", agent="a")
        with self.assertRaises(ValueError):
            self.store.update(record.id, agent="b", confidence="maybe")

    def test_update_can_reset_expiry_and_pin(self) -> None:
        record = self.store.remember(
            kind="fact", title="A", body="B", agent="a",
            expires_at="2030-01-01T00:00:00+00:00", pinned=True,
        )
        updated = self.store.update(
            record.id, agent="b", expires_at="null", pinned=False
        )
        self.assertIsNone(updated.expires_at)
        self.assertFalse(updated.pinned)

    # -- 归档 --------------------------------------------------------------

    def test_gc_archives_superseded(self) -> None:
        old = self.store.remember(kind="fact", title="旧", body="x", agent="a")
        self.store.remember(
            kind="fact", title="新", body="x", agent="a", supersedes=[old.id]
        )
        preview = self.store.gc(archive=False)
        self.assertIn(old.id, preview["archivable"])
        self.store.gc(archive=True)
        self.assertFalse((self.store.records_dir / f"{old.id}.md").exists())
        self.assertTrue((self.store.archive_dir / f"{old.id}.md").exists())

    # -- 并发 --------------------------------------------------------------

    def test_concurrent_writes_do_not_lose_records(self) -> None:
        errors: list[Exception] = []

        def writer(index: int) -> None:
            try:
                store = memory.MemoryStore(self.tmp)
                for attempt in range(3):
                    store.remember(
                        kind="fact", title=f"并发 {index}-{attempt}",
                        body="x", agent=f"agent-{index}",
                    )
            except Exception as error:  # pragma: no cover - 失败时用于定位
                errors.append(error)

        threads = [threading.Thread(target=writer, args=(index,)) for index in range(4)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(errors, [])
        self.assertEqual(len(list(self.store.records_dir.glob("*.md"))), 12)
        self.assertTrue(self.store.verify()["ok"])

    # -- 投影 --------------------------------------------------------------

    def test_projections_are_regenerated(self) -> None:
        self.store.remember(kind="constraint", title="禁令", body="x", agent="a",
            source="测试用例")
        self.store.task_start(task_id="t1", title="任务", goal="x", agent="a")
        self.store.handoff(task_id="t1", agent="a", summary="做了一半", next_steps=["继续"])
        for name in ("NOW.md", "MEMORY.md", "BOARD.md", "HANDOFF.md", "CURRENT.json"):
            self.assertTrue((self.store.home / name).exists(), name)
        now = (self.store.home / "NOW.md").read_text(encoding="utf-8")
        self.assertIn("禁令", now)
        self.assertIn("做了一半", now)
        current = json.loads((self.store.home / "CURRENT.json").read_text(encoding="utf-8"))
        self.assertEqual(current["counts"]["tasks"], 1)

    def test_memory_index_is_capped(self) -> None:
        # 索引必须有上限：超过它会拖垮每个会话的开销。
        with self.store.batch():
            for index in range(memory.MemoryStore.INDEX_MAX_LINES + 20):
                self.store.remember(
                    kind="fact", title=f"事实 {index}", body="正文", agent="a"
                )
        text = (self.store.home / "MEMORY.md").read_text(encoding="utf-8")
        self.assertLessEqual(len(text.splitlines()), memory.MemoryStore.INDEX_MAX_LINES)
        self.assertIn("索引上限", text)

    def test_now_md_stays_small(self) -> None:
        with self.store.batch():
            for index in range(60):
                self.store.remember(
                    kind="decision", title=f"决策 {index}", body="很长的理由。" * 50, agent="a"
                )
        # 预算按字符算（中文一字三字节，按字节算会高估三倍成本）。
        text = (self.store.home / "NOW.md").read_text(encoding="utf-8")
        self.assertLessEqual(len(text), memory.DEFAULT_NOW_BUDGET + 40)

    # -- CLI ---------------------------------------------------------------

    def test_cli_round_trip(self) -> None:
        root = str(self.tmp)
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(memory.main([
                "--project-root", root, "--actor", "codex", "remember",
                "--kind", "fact", "--title", "端口", "--body", "8080",
            ]), 0)
            self.assertEqual(memory.main([
                "--project-root", root, "--actor", "claude", "search", "端口",
            ]), 0)
            self.assertEqual(memory.main([
                "--project-root", root, "--actor", "claude", "verify",
            ]), 0)
            self.assertEqual(memory.main([
                "--project-root", root, "--actor", "claude", "get", "不存在",
            ]), 2)

    def test_cli_derives_a_traceable_actor_from_client_and_session(self) -> None:
        root = str(self.tmp)
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            status = memory.main([
                "--project-root", root, "--client", "codex", "--session-id", "session-a",
                "remember", "--kind", "fact", "--title", "CLI provenance",
                "--body", "Fixture content.",
            ])
        self.assertEqual(status, 0)
        record = self.store.search("CLI provenance")[0]
        self.assertTrue(record.agent.startswith("codex-"))
        self.assertEqual(record.client, "codex")
        self.assertEqual(record.session_id, "session-a")

    def test_cli_rejects_invalid_kind(self) -> None:
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            memory.build_parser().parse_args([
                "remember", "--kind", "乱七八糟", "--title", "x", "--body", "y",
            ])

    # -- MCP ---------------------------------------------------------------

    def test_mcp_handshake_and_tools(self) -> None:
        import importlib

        server = importlib.import_module("mcp_server")
        server.ACTOR = "claude"
        server._store = lambda: self.store

        init = server.handle({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
        self.assertEqual(init["result"]["serverInfo"]["name"], "project-memory")

        listed = server.handle({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        names = {tool["name"] for tool in listed["result"]["tools"]}
        self.assertIn("memory_context", names)
        self.assertIn("memory_handoff", names)

        unknown = server.handle({"jsonrpc": "2.0", "id": 3, "method": "no/such"})
        self.assertEqual(unknown["error"]["code"], -32601)

    def test_mcp_writes_client_session_and_topic_provenance(self) -> None:
        import importlib

        server = importlib.import_module("mcp_server")
        old_actor, old_client, old_session = server.ACTOR, server.CLIENT, server.SESSION_ID
        old_store = server._store
        try:
            server.ACTOR = "fixture-mcp-agent"
            server.CLIENT = "codex"
            server.SESSION_ID = "fixture-mcp-session"
            server._store = lambda: self.store
            payload = json.loads(server.call_tool("memory_remember", {
                "kind": "decision", "title": "FICTIONAL MCP decision",
                "body": "FICTIONAL route choice.", "topic_key": "mcp.route",
            }))
            record = self.store.get(payload["id"])
            self.assertEqual(record.client, "codex")
            self.assertEqual(record.session_id, "fixture-mcp-session")
            self.assertEqual(record.topic_key, "mcp.route")
        finally:
            server.ACTOR, server.CLIENT, server.SESSION_ID = old_actor, old_client, old_session
            server._store = old_store

    def test_mcp_resources_are_readable(self) -> None:
        import importlib

        server = importlib.import_module("mcp_server")
        server._store = lambda: self.store
        self.store.remember(kind="constraint", title="禁令", body="x", agent="a",
            source="测试用例")

        listed = server.handle({"jsonrpc": "2.0", "id": 1, "method": "resources/list"})
        uris = {item["uri"] for item in listed["result"]["resources"]}
        self.assertIn("memory://now", uris)

        read = server.handle({
            "jsonrpc": "2.0", "id": 2, "method": "resources/read",
            "params": {"uri": "memory://now"},
        })
        self.assertIn("禁令", read["result"]["contents"][0]["text"])

    def test_mcp_tool_error_becomes_is_error_result(self) -> None:
        import importlib

        server = importlib.import_module("mcp_server")
        server._store = lambda: self.store
        with contextlib.redirect_stderr(io.StringIO()):
            response = server.handle({
                "jsonrpc": "2.0", "id": 9, "method": "tools/call",
                "params": {"name": "memory_get", "arguments": {"id": "不存在"}},
            })
        self.assertTrue(response["result"]["isError"])

    # -- 脚手架 ------------------------------------------------------------

    def test_install_into_fresh_project(self) -> None:
        target = self.tmp / "另一个项目"
        target.mkdir()
        report = memory.install(target, "installer")
        self.assertTrue((target / ".agent-memory" / "memory.py").exists())
        self.assertTrue((target / "AGENTS.md").exists())
        self.assertIn("CLAUDE.md", report["created"])
        # 装进去之后立刻能用
        other = memory.MemoryStore(target)
        record = other.remember(kind="fact", title="装好了", body="x", agent="t")
        self.assertEqual(other.get(record.id).title, "装好了")

    def test_install_does_not_overwrite_existing_memory(self) -> None:
        target = self.tmp / "已有记忆的项目"
        target.mkdir()
        memory.install(target, "installer")
        other = memory.MemoryStore(target)
        record = other.remember(kind="fact", title="原有记录", body="不要丢", agent="t")
        memory.install(target, "installer")  # 再装一次（升级代码）
        self.assertEqual(other.get(record.id).body, "不要丢")

    def test_scaffold_creates_entry_files_once(self) -> None:
        report = memory.scaffold(self.tmp, "codex")
        self.assertIn("AGENTS.md", report["created"])
        agent_file = self.tmp / "AGENTS.md"
        self.assertIn("memory.py", agent_file.read_text(encoding="utf-8"))
        agent_file.write_text("自定义内容", encoding="utf-8")
        second = memory.scaffold(self.tmp, "codex")
        self.assertIn("AGENTS.md", second["skipped_existing"])
        self.assertEqual(agent_file.read_text(encoding="utf-8"), "自定义内容")


if __name__ == "__main__":
    unittest.main()
