#!/usr/bin/env python3
"""Run the offline FICTIONAL handoff example in this repository's .demo/ only."""
from __future__ import annotations

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / ".agent-memory"))
import memory  # noqa: E402


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    target = ROOT / ".demo"
    marker = target / ".fictional-demo"
    if target.is_symlink() or target.resolve().parent != ROOT:
        raise ValueError("Refusing a .demo path outside this repository")
    if target.exists() and not marker.is_file():
        raise ValueError("Refusing an existing unmarked .demo directory")
    if marker.exists() and marker.read_text(encoding="utf-8") != "FICTIONAL demo v1\n":
        raise ValueError("Unknown .demo marker; no files changed")
    seed = json.loads((ROOT / "examples/fictional.json").read_text(encoding="utf-8"))
    if not seed["notice"].startswith("FICTIONAL:"):
        raise ValueError("Example must be explicitly FICTIONAL")
    target.mkdir(exist_ok=True)
    memory.atomic_write(marker, "FICTIONAL demo v1\n")
    memory.install(target, "demo")
    store = memory.MemoryStore(target)
    task_id = seed["task"]["id"]
    try:
        task = store.get_task(task_id)
    except KeyError:
        task = store.task_start(task_id=task_id, title=seed["task"]["title"],
                                goal=seed["task"]["goal"], agent="agent-a")

    print("FICTIONAL offline example; only repository .demo/ is used.")
    if task.state != "done":
        if task.owner == "agent-a":
            for key in ("decision", "lesson"):
                item = seed[key]
                try:
                    store.get(item["id"])
                except KeyError:
                    store.remember(kind=item["kind"], record_id=item["id"],
                                   title=item["title"], body=item["body"], agent="agent-a",
                                   source="examples/fictional.json (FICTIONAL)")
            if store.latest_handoff(task_id) is None:
                store.handoff(task_id=task_id, agent="agent-a", to_agent="agent-b",
                              summary=seed["handoff"]["summary"],
                              completed=["FICTIONAL initial decision and failed approach recorded"],
                              tried_failed=seed["handoff"]["tried_failed"],
                              next_steps=seed["handoff"]["next"])
            store.task_release(task_id, agent="agent-a")
            print("agent-a: decision + failed approach + handoff recorded; lease released.")
        task = store.task_claim(task_id, agent="agent-b")
        handoff = store.latest_handoff(task_id)
        if handoff is None:
            raise ValueError("Demo handoff is missing; preserve .demo/ and inspect it")
        print("agent-b: claimed and resumed the handoff, including the failed approach.")
        original = store.get(seed["decision"]["id"])
        if original.status == "active" and original.body != seed["updated_body"]:
            store.update(original.id, agent="agent-b", body=seed["updated_body"],
                         reason="FICTIONAL wording clarification")
        item = seed["replacement"]
        try:
            store.get(item["id"])
        except KeyError:
            store.remember(kind=item["kind"], record_id=item["id"], title=item["title"],
                           body=item["body"], agent="agent-b", supersedes=[original.id],
                           source="examples/fictional.json (FICTIONAL)")
        store.task_release(task_id, agent="agent-b", state="done")
        print("agent-b: wording snapshot saved; changed conclusion supersedes the old one; released done.")
    else:
        print("Idempotent rerun: completed demo reused; no duplicate records or snapshots.")

    print(json.dumps({
        "resumed_handoff": store.latest_handoff(task_id, include_archived=True).id,
        "history_snapshots": len(store.history(seed["decision"]["id"])),
        "search": [record.id for record in store.search("cache")],
        "verify": store.verify(),
    }, ensure_ascii=False, indent=2))
    print("verify checks integrity only, not the truth of these invented observations.")
    return 0 if store.verify()["ok"] else 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, KeyError, PermissionError) as error:
        print(f"demo.py: {error}", file=sys.stderr)
        raise SystemExit(2)
