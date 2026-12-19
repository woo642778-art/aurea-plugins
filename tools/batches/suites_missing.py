#!/usr/bin/env python3
"""Suites Claude omitted: DigiEffects, Ignite Pro, OLM, Omino.
Aggregates the four suite modules and regenerates
claude-src/suites_missing/<slug>/ (47 plugins).
Research: docs/research/suites_missing.md"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import suites_digieffects
import suites_ignite
import suites_olm
import suites_omino
from suites_common import write_plugins

PLUGINS = (suites_digieffects.PLUGINS + suites_ignite.PLUGINS
           + suites_olm.PLUGINS + suites_omino.PLUGINS)

if __name__ == "__main__":
    slugs = [p["slug"] for p in PLUGINS]
    assert len(set(slugs)) == len(slugs), "duplicate slugs"
    write_plugins(PLUGINS)
    print(f"total: {len(PLUGINS)} plugins")
