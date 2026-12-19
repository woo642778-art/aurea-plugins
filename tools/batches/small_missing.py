#!/usr/bin/env python3
"""Aggregator: regenerates all small-vendor missing-effect plugins
(claude-src/small_missing/) by running the per-group generators.
Research/audit: docs/research/small_missing.md"""
import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
for mod in ["small_missing_a.py", "small_missing_b.py",
            "small_missing_c.py", "small_missing_d.py"]:
    print(f"== {mod}")
    runpy.run_path(str(HERE / mod), run_name="__main__")
