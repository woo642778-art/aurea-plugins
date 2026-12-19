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
V3 pass (2026-12-19): complete original control sets first (Lockdown
track/mesh/depth, Newton bodies/joints/solver, Stardust emitter/particle/
replica/force/deformer/material, xCloner layers/path/object, Neat profile/
filter, etc.), then gated functional extensions; totals 90-160, big three
up to 220; 14 non-empty presets; docs/aep/mine_other_b.json written.
Research: docs/research/other_b.md (V3 section).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from other_b_common import write_aep, write_plugins  # noqa: E402
import ob_part_a  # noqa: E402
import ob_part_b  # noqa: E402
import ob_part_c  # noqa: E402

PLUGINS = ob_part_a.PLUGINS + ob_part_b.PLUGINS + ob_part_c.PLUGINS

if __name__ == "__main__":
    write_plugins(PLUGINS)
    write_aep(PLUGINS)
