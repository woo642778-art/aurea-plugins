#!/usr/bin/env python3
"""Generator: Claude gx_all (Red Giant, 72) quality rebuild.
Runs group generators a-f; each rewrites claude-src/gx_all/<slug>/ in place
via claude_gx_common.emit (original AE names, 50-65 params, 14 presets)."""
import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
for group in "abcdef":
    runpy.run_path(str(HERE / f"claude_gx_{group}.py"), run_name="__main__")
