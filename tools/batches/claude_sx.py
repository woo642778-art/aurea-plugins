#!/usr/bin/env python3
"""Regenerate all 58 rebuilt Sapphire plugins in claude-src/sx_all/.
Runs the six part generators (each uses claude_sx_common.py)."""
import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
for part in range(1, 7):
    print(f"--- claude_sx_part{part} ---")
    runpy.run_path(str(HERE / f"claude_sx_part{part}.py"), run_name="__main__")
