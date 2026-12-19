#!/usr/bin/env python3
"""Generator: Batch 2d "Other AE Plugins" (11 effects) for AUREA.

Lockdown, Memleak, Neat Video Pro, Newton, PathBlurFX, PixDither,
Pixel Extender, Superluminal Stardust, TheSauceCode, VariFont, xCloner.

Quality rebuild (2026-12-19, user feedback: v1 far below originals):
research-first core rewrites, see docs/research/other_b.md. Effect
definitions live in ob_part_a.py (Lockdown, Neat Video Pro, Newton,
Superluminal Stardust), ob_part_b.py (Memleak, TheSauceCode, PixDither,
VariFont) and ob_part_c.py (PathBlurFX, Pixel Extender, xCloner);
shared plumbing in other_b_common.py.

Run: python3 tools/batches/other_b.py
Writes plugins/<slug>/{plugin.json,passN.frag}; shared.glsl prepended.
Quality bar: 50-65 functional params, 14 presets per effect.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from other_b_common import write_plugins  # noqa: E402
import ob_part_a  # noqa: E402
import ob_part_b  # noqa: E402
import ob_part_c  # noqa: E402

PLUGINS = ob_part_a.PLUGINS + ob_part_b.PLUGINS + ob_part_c.PLUGINS

if __name__ == "__main__":
    write_plugins(PLUGINS)
