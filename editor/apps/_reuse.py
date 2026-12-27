"""Reuse seam for the already-implemented Group C cores.

The app cores in this package deliberately do NOT re-implement what
``editor/features/group-c`` already provides (node graph evaluation,
AE-JSON/Lottie parsing, the hash-verifying download queue, the home
config model).  They import those modules by path so the reference
implementation stays runnable from a plain checkout without installing
anything.  A host port replaces this file with its native equivalents
and keeps the app-level APIs unchanged.
"""
from __future__ import annotations

import sys
from pathlib import Path

_GROUP_C = Path(__file__).resolve().parent.parent / "features" / "group-c"
if str(_GROUP_C) not in sys.path:
    sys.path.insert(0, str(_GROUP_C))

from group_c import (  # noqa: E402,F401
    AeJsonError, Composition, CycleError, DownloadError, DownloadQueue,
    DownloadState, Easing, GraphError, HomeConfig, HomeTheme, Keyframe,
    Layer, NodeGraph, NodeType, Property, builtin_types, contrast_ratio,
    parse_ae_json,
)
from group_c.node_graph import coerce, types_compatible  # noqa: E402,F401
