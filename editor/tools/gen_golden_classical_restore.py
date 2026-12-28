#!/usr/bin/env python3
"""Golden vectors for ClassicalRestoreCore.kt (slice 0033).

Reference: tools/classical_restore.py.  Deterministic fixture
(formula + LCG noise, identical construction in the Kotlin test),
streamed in 1024-frame blocks like GraphProcessor does.
"""
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import classical_restore as cr

RATE = 48000
FRAMES = 8192
AMOUNT = 0.75
SAMPLE_AT = [0, 100, 1023, 1024, 2048, 4096, 6000, 8191]


def fixture():
    buf = []
    seed = 12345
    for i in range(FRAMES):
        t = i / RATE
        burst = 1.0 if (i // 1200) % 2 == 0 else 0.0
        voice = burst * 0.3 * (math.sin(2 * math.pi * 220 * t)
                               + 0.4 * math.sin(2 * math.pi * 440 * t))
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        noise = (seed / 0x7FFFFFFF - 0.5) * 0.12
        side = 0.15 * math.sin(2 * math.pi * 1500 * t)
        buf += [voice + noise + side, voice + noise - side]
    return buf


def main():
    buf = fixture()
    modes = {}
    for mode in cr.MODES:
        stage = cr.ClassicalRestore(RATE, mode, AMOUNT)
        out = []
        for at in range(0, FRAMES, 1024):
            out += stage.process(buf[2 * at:2 * (at + 1024)], 1024)
        modes[mode] = {
            "samples": {str(i): [out[2 * i], out[2 * i + 1]]
                        for i in SAMPLE_AT},
            "rms": cr._rms(out),
            "peak": max(abs(x) for x in out),
        }
    golden = {
        "rate": RATE, "frames": FRAMES, "amount": AMOUNT,
        "latency": cr.LATENCY, "modes": modes,
        "pluginModes": {k: list(v) for k, v in sorted(cr.RESTORE_MAP.items())},
        "metrics": cr.run_tests(),
    }
    path = Path(__file__).resolve().parent.parent / "verify" / \
        "golden_classical_restore.json"
    path.write_text(json.dumps(golden, indent=1))
    print(f"wrote {path} modes={len(modes)} plugins={len(cr.RESTORE_MAP)}")


if __name__ == "__main__":
    main()
