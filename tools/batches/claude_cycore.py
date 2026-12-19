#!/usr/bin/env python3
"""Regenerate all 71 Cycore CC plugins in claude-src/cycore_cc_all/.
Run from tools/batches/:  python3 claude_cycore.py [slug ...]
Effect definitions: cc_part_a.py .. cc_part_f.py (see claude_cycore_common).
"""
import sys

from claude_cycore_common import write_plugins
import cc_part_a, cc_part_b, cc_part_c, cc_part_d, cc_part_e, cc_part_f

PLUGINS = (cc_part_a.PLUGINS + cc_part_b.PLUGINS + cc_part_c.PLUGINS
           + cc_part_d.PLUGINS + cc_part_e.PLUGINS + cc_part_f.PLUGINS)

if __name__ == "__main__":
    wanted = set(sys.argv[1:])
    sel = [p for p in PLUGINS if not wanted or p["slug"] in wanted]
    assert sel, "no matching slugs"
    write_plugins(sel)
    print(f"wrote {len(sel)} plugins")
