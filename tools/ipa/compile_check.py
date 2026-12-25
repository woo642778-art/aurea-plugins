#!/usr/bin/env python3
"""Compile every pass of the given plugin folders with glslangValidator behind
the same AUREA header stub that tools/glsl_check.mjs uses."""
import json
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

STUB = Path(__file__).resolve().parent / "aurea_stub.glsl"


def header(m, pas, idx, desktop=False):
    s = "#version 450\n#define AUREA_PLUGIN 1\n"
    s += f"#define AUREA_PASS_INDEX {idx}\n#define AUREA_PASS_COUNT {len(m['passes'])}\n"
    s += f"#define AUREA_COLOR_SRGB {int(m.get('colorSpace') == 'srgb')}\n#define getFile(x) x\n"
    s += "layout(location=0) in vec2 v_uv;\nlayout(location=0) out vec4 o_color;\n"
    s += "layout(binding=0) uniform sampler2D aurea_source;\n"
    b = 1
    for n in list(pas.get("inputs", {})) + list(m.get("textures", {})):
        s += f"layout(binding={b}) uniform sampler2D {n};\n"
        b += 1
    s += STUB.read_text()
    if "audio" in m.get("uses", []):
        s += "float aurea_audio(float x){return 0.5;}\n#define AUREA_AUDIO_PEAK 0.5\n#define AUREA_AUDIO_VALID true\n"
        s += f"layout(binding={b}) uniform sampler2D aurea_audio_spectrum;\n#define AUREA_AUDIO 1\n"
        b += 1
    if "history" in m.get("uses", []):
        s += f"layout(binding={b}) uniform sampler2D aurea_history;\n#define AUREA_HISTORY 1\n#define AUREA_HISTORY_VALID true\n"
        b += 1
    slot = 0
    for p in m.get("params", []):
        i, t = p["id"], p["type"]
        if t == "layerImage":
            s += f"layout(binding={b}) uniform sampler2D {i};\n#define {i}_connected (aurea.params[{slot}].x > 0.5)\n"
            b += 1
        elif t == "color":
            s += f"#define {i} (aurea.params[{slot}])\n"
        elif t == "point":
            s += f"#define {i} (aurea.params[{slot}].xy)\n"
        else:
            s += f"#define {i} (aurea.params[{slot}].x)\n"
        slot += 1
    return s


def source(folder, m, k):
    pas = m["passes"][k]
    return header(m, pas, k) + "#line 1\n" + (folder / pas["shader"]).read_text() + "\nvoid main(){ o_color = aurea_main(v_uv); }\n"


def check(folder):
    m = json.loads((folder / "plugin.json").read_text())
    bad = []
    for k in range(len(m["passes"])):
        with tempfile.NamedTemporaryFile("w", suffix=".frag") as f:
            f.write(source(folder, m, k))
            f.flush()
            r = subprocess.run(["glslangValidator", "-V", "-o", "/dev/null", f.name], capture_output=True, text=True)
        if r.returncode:
            bad.append((folder.name, k + 1, "\n".join(r.stdout.splitlines()[1:4])))
    return bad


if __name__ == "__main__":
    dirs = [Path(x) for x in sys.argv[1:]]
    with ThreadPoolExecutor(4) as ex:
        fails = [b for r in ex.map(check, dirs) for b in r]
    for n, k, e in fails:
        print(f"FAIL {n} pass{k}: {e}")
    print(f"{len(dirs)} plugins, {len({f[0] for f in fails})} with errors")
    sys.exit(bool(fails))
