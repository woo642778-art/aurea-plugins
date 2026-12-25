#!/usr/bin/env python3
"""Runs each .dctl as C++ on the CPU and compares the picture with the converted plugin on the GPU.

usage: dctl_ref.py CONVERTED_DIR [i/n] [text in name]       (needs clang++)"""
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import gpu  # noqa: E402

HERE = Path(__file__).resolve().parent
UI = re.compile(r"^[ \t]*DEFINE_UI_PARAMS\s*\(\s*(\w+)\s*,(.*?)DCTLUI_(\w+)(.*)$", re.M)


def cpp(src, m, over):
    """The C++ program: controls become constants, transform() runs for each pixel."""
    src = re.sub(r"/\*.*?\*/", "", src.replace("\r", ""), flags=re.S)
    src = re.sub(r"^((?:[^\n\"/]|/(?!/)|\"[^\"\n]*\")*)//[^\n]*", r"\1", src, flags=re.M)
    params = iter([p for p in m["params"] if not p["id"].startswith("axp_ax_")])

    def ui(x):
        n, kind, rest = x.group(1), x.group(3), x.group(4)
        p = next(params)
        v = over.get(p["id"], p["default"])
        if kind == "COLOR_PICKER":
            c = [int(v[i:i + 2], 16) / 255 for i in (1, 3, 5)] if isinstance(v, str) else v
            return f"static float3 {n} = {{{c[0]}f,{c[1]}f,{c[2]}f}};"
        s = "" if kind != "COMBO_BOX" else "enum {" + re.search(r"\{([^}]*)\}", rest).group(1) + "}; "
        t = "float" if kind in ("SLIDER_FLOAT", "VALUE_BOX") else "int"
        return s + f"static {t} {n} = ({t}){float(v)};"
    src = UI.sub(ui, src)
    # Every pixel starts with the values from the controls, as on a GPU.
    reset = "static void reset_(){ " + "".join(f"{n} = {v}; " for n, v in re.findall(r"^\s*(?:enum \{.*?\}; )?static (?:float3|float|int) (\w+) = ([^;]*);", src, flags=re.M)) + "}\n"
    reset = re.sub(r"= (\{[^}]*\});", r"= float3\1;", reset)
    sig = re.findall(r"\b(float[34])\s+transform\s*\(([^)]*)\)", src)[-1]
    args = [a.split() for a in sig[1].split(",")]
    call, tex, val, at = [], 0, 0, 0
    for a in args:
        if "__TEXTURE__" in a:
            call.append(str(tex)); tex += 1
        elif at < 4:
            call.append(["REF_W", "REF_H", "x", "y"][at]); at += 1
        else:
            call.append(f"IMG_[0][y][x][{val}]"); val += 1
    return (f"#define REF_W {gpu.W}\n#define REF_H {gpu.H}\n#define TIMELINE_FRAME_INDEX {round(gpu.TIME * 30)}\n#include \"{HERE}/dctl.h\"\n#line 1\n" + src +
            "\n" + reset + "static float OUT_[REF_H][REF_W][4];\nint main(){ char* p=(char*)IMG_; unsigned long n=0; for(int k;(k=read(0,p+n,sizeof(IMG_)-n))>0;) n+=k;\n"
            f"for(int y=0;y<REF_H;y++) for(int x=0;x<REF_W;x++){{ reset_(); {sig[0]} c = transform({', '.join(call)}); OUT_[y][x][0]=c.x;OUT_[y][x][1]=c.y;OUT_[y][x][2]=c.z;OUT_[y][x][3]={'c.w' if sig[0] == 'float4' else '1'}; }}\n"
            "for(unsigned long k=0;k<sizeof(OUT_);) k+=write(1,(char*)OUT_+k,sizeof(OUT_)-k); return 0; }\n")


def vary(m, rng):
    o = {}
    for p in m["params"]:
        if p["id"].startswith("axp_ax_"):
            continue
        if p["type"] in ("float", "int"):
            v = p["default"] + 0.4 * (rng.uniform(p["min"], p["max"]) - p["default"])
            o[p["id"]] = float(np.float32(v)) if p["type"] == "float" else int(round(v))
        elif p["type"] == "enum":
            o[p["id"]] = int(rng.integers(len(p["options"])))
        elif p["type"] == "bool":
            o[p["id"]] = bool(rng.integers(2))
    return o


def main():
    root = Path(sys.argv[1])
    i, n = map(int, (sys.argv[2] if len(sys.argv) > 2 else "0/1").split("/"))
    text = sys.argv[3] if len(sys.argv) > 3 else ""
    g, img, rep = gpu.GPU(), gpu.card(), [r for r in json.loads((root / "report.json").read_text()) if r["ok"]]
    dirs, used = [], {}
    for r in rep:  # the same numbering of equal ids as cli.mjs
        used[r["id"]] = used.get(r["id"], 0) + 1
        dirs.append((r, root / (r["id"] + (f"-{used[r['id']]}" if used[r["id"]] > 1 else ""))))
    ok = skip = 0
    for r, d in dirs[i::n]:
        if text not in r["file"]:
            continue
        m, name = json.loads((d / "plugin.json").read_text()), Path(r["file"]).name
        src = Path(r["file"]).read_text(errors="replace")
        if re.search(r"\btransition\s*\(|DEFINE_\w*LUT|\bRAND\b", src) or "transform" not in src:
            skip += 1
            continue
        worst = 0
        for k in range(2):
            over = vary(m, np.random.default_rng(len(name) + k)) if k else {}
            with tempfile.TemporaryDirectory() as t:
                (Path(t) / "a.cpp").write_text(cpp(src, m, over))
                c = subprocess.run(["clang++", "-std=c++17", "-O1", "-w", "-Wno-error=return-type", "-Wno-return-type", "-Wno-narrowing", "-fno-builtin", "-nostdinc", "-ferror-limit=2", "-I", str(Path(r["file"]).parent),
                                    "-o", t + "/a", t + "/a.cpp"], capture_output=True, text=True)
                if c.returncode:
                    e = [x for x in c.stderr.splitlines() if "error" in x]
                    print(f"SKIP {name}: reference does not compile: {(e or ['?'])[0][-150:]}")
                    worst = None
                    break
                q = subprocess.run([t + "/a"], input=img.tobytes() + img.tobytes(), capture_output=True, timeout=60)
            if len(q.stdout) != gpu.W * gpu.H * 16:
                print(f"SKIP {name}: reference crashed")
                worst = None
                break
            a = np.frombuffer(q.stdout, np.float32).reshape(gpu.H, gpu.W, 4)
            b = g.render(d, m, img, over)
            odd = ~np.isfinite(a).all(-1)
            x, y = np.clip(np.nan_to_num(a), 0, 1), np.nan_to_num(b)
            if "float4" in src and re.search(r"float4\s+transform", src):  # premultiplied results, over black
                y = np.concatenate([y[..., :3] * y[..., 3:], y[..., 3:]], -1)
                x[..., :3] = np.minimum(x[..., :3], x[..., 3:])
            e = np.abs(x[..., :3] - y[..., :3]).max(-1)
            e[odd] = 0
            bad = float((e > 0.02).mean())
            if not np.isfinite(b).all():
                bad = 1
            worst = max(worst, bad)
            if bad > 0.01 and len(sys.argv) > 4:
                from PIL import Image
                Image.fromarray((np.concatenate([x[..., :3], y[..., :3].clip(0, 1), np.repeat((e * 5).clip(0, 1)[..., None], 3, -1)], 1) * 255).astype("uint8")).save(f"{sys.argv[4]}/{Path(name).stem}-{k}.png")
            if bad > 0.01:
                print(f"DIFF {name} {'varied' if k else 'default'}: {100 * bad:.1f}% of pixels, mean {e.mean():.3f}")
        if worst is None:
            skip += 1
        elif worst <= 0.01:
            ok += 1
    print(f"shard {i}/{n}: {ok} match, {skip} without reference")


if __name__ == "__main__":
    main()
