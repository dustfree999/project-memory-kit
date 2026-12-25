#!/usr/bin/env python3
"""Offline, stdlib-only release guard for Git's tracked + non-ignored candidates.

This is a conservative heuristic, not a guarantee that all personal data is detected.
It never opens another project or invokes verification commands stored in memories.
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent
RUNTIME_DIRS = {"records", "tasks", "events", "archive", "versions", "integrations", "checkpoints"}
# 适配器生成的文件含本机解释器和 server 路径，不随源码发行。
LOCAL_CLIENT_CONFIGS = {
    ".mcp.json", ".claude/settings.local.json", ".claude/settings.json",
    ".codex/config.toml", ".codex/hooks.json", ".cursor/mcp.json", ".gemini/settings.json",
    ".kimi-code/mcp.json",
    ".vscode/mcp.json", ".roo/mcp.json", "opencode.json", "opencode.jsonc",
    ".agent-memory/.clients-install.json",
}
PUBLIC_SITE_BINARY_PREFIXES = ("site/assets/screenshots/",)
PUBLIC_SITE_BINARY_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}
PRIVATE_PATH = re.compile(
    r"(?<![\w])(?:[A-Za-z]:[\\/](?![@\[\](){}?*+])[^\s\"'<>]+|/(?:Users|home)/[^\s/\"'<>]+)"
)
# Match the shape, never embed a real project's record IDs in scanner rules.
PRIVATE_RECORD_ID = re.compile(
    r"\b(?:fact|decision|constraint|lesson|handoff|question|note)-\d{8}T\d{6}-[a-f0-9]{8}\b"
)
CREDENTIALS = (
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |PGP )?PRIVATE KEY-----"),
    re.compile(r"\b(?:gh[pou]_[A-Za-z0-9]{20,}|xox[baprs]-[A-Za-z0-9-]{16,}|AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{35})\b"),
    re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b"),
    re.compile(r"\b(?:postgres(?:ql)?|mysql|mongodb(?:\+srv)?|redis|amqp)://[^\s:/@]+:[^\s@]+@", re.I),
    re.compile(r"\b(?:password|passwd|api[_-]?key|secret|access[_-]?token)\s*[:=]\s*['\"]?[A-Za-z0-9_+\-/=@$]{8,}", re.I),
)


def candidates(root: Path) -> list[str]:
    result = subprocess.run(
        ["git", "-C", str(root), "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
        capture_output=True, check=True,
    )
    return sorted(set(item.decode("utf-8") for item in result.stdout.split(b"\0") if item))


def inspect_file(relative: str, content: bytes) -> list[str]:
    """Return labels only; do not print potentially private matched text."""
    path = Path(relative)
    normalised = relative.replace("\\", "/")
    parts = path.parts
    errors: list[str] = []
    if ".agent-memory" in parts:
        index = parts.index(".agent-memory")
        if any(part in RUNTIME_DIRS for part in parts[index + 1:]):
            errors.append("runtime memory data")
    if any(part in {".demo", "__pycache__"} for part in parts):
        errors.append("runtime demo/cache data")
    if path.name in {"config.json", ".kit-install.json", ".lock", "NOW.md", "MEMORY.md", "BOARD.md", "HANDOFF.md", "CURRENT.json"} and ".agent-memory" in parts:
        errors.append("local runtime/config projection")
    if path.name in {".mcp.json", ".env", "credentials.json"} or relative.replace("\\", "/") in LOCAL_CLIENT_CONFIGS:
        errors.append("local configuration may contain private paths or credentials")
    if path.suffix.lower() in {".sqlite", ".sqlite3", ".db", ".pyc"} or ".sqlite3-" in path.name or content.startswith(b"SQLite format 3\0"):
        errors.append("database/compiled runtime file")
    if path.suffix.lower() in PUBLIC_SITE_BINARY_SUFFIXES and any(
        normalised.startswith(prefix) for prefix in PUBLIC_SITE_BINARY_PREFIXES
    ):
        return errors
    try:
        text = content.decode("utf-8")
    except UnicodeDecodeError:
        # Binary files are allowed only for the static site's reviewed screenshots.
        return errors + ["unexpected binary/non-UTF-8 release content"]
    fixture = (
        (parts[:1] == ("examples",) or parts[:3] == (".agent-memory", "tests", "fixtures"))
        and "FICTIONAL" in text[:2048]
    )
    for label, pattern in (("machine-specific path", PRIVATE_PATH),
                           ("non-fixture memory record ID", PRIVATE_RECORD_ID)):
        if not fixture and pattern.search(text):
            errors.append(label)
    if any(pattern.search(text) for pattern in CREDENTIALS):
        errors.append("credential-shaped content (use placeholders even in fixtures)")
    return errors


def check(root: Path) -> tuple[int, list[str]]:
    files = candidates(root)
    findings: list[str] = []
    for relative in files:
        path = root / relative
        if path.is_symlink() or not path.resolve().is_relative_to(root.resolve()):
            findings.append(f"{relative}: symlink/outside-root candidate")
            continue
        try:
            content = path.read_bytes()
        except OSError:
            findings.append(f"{relative}: unreadable/missing candidate")
            continue
        findings.extend(f"{relative}: {label}" for label in inspect_file(relative, content))
        # A staged copy can differ from the working tree. Inspect it too, without staging anything.
        staged = subprocess.run(["git", "-C", str(root), "show", f":{relative}"], capture_output=True)
        if staged.returncode == 0 and staged.stdout != content:
            findings.extend(f"{relative} (index): {label}" for label in inspect_file(relative, staged.stdout))
    return len(files), findings


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT,
                        help="repository to inspect (default: this script's repository)")
    args = parser.parse_args()
    try:
        count, findings = check(args.root.resolve())
    except (OSError, UnicodeError, subprocess.CalledProcessError) as error:
        print(f"Release check could not run: {type(error).__name__}", file=sys.stderr)
        return 2
    if findings:
        print("Release check FAILED:")
        for finding in findings:
            print(f"- {finding}")
        return 1
    print(f"Release check passed: {count} tracked/non-ignored files scanned (working tree and available index copies).")
    print("Heuristic scan only; review the release candidates manually too.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
