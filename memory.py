#!/usr/bin/env python3
"""Project Memory Kit launcher; resolves the project from this file, not cwd."""
from pathlib import Path
import runpy
import sys

if __name__ == "__main__":
    if sys.version_info < (3, 10):
        raise SystemExit("Python 3.10+ required")
    runpy.run_path(str(Path(__file__).resolve().parent / ".agent-memory" / "memory.py"),
                   run_name="__main__")
