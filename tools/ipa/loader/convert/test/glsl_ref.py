#!/usr/bin/env python3
"""Runs GL Transitions and single-pass ISF filters as they are, with a plain OpenGL wrapper, and compares the
picture with the converted plugin.

usage: glsl_ref.py CONVERTED_DIR [i/n] [text in name] [folder for pictures]"""
import json
import re
import sys
from pathlib import Path

import moderngl
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import gpu  # noqa: E402

W, H, T = gpu.W, gpu.H, gpu.TIME
HEAD = """#version 450
#define texture2D texture
#define texture2DRect(s, p) texture(s, (p) / vec2(textureSize(s, 0)))
"""


def zero(src):
    """Locals without a value start at zero, as WebGL guarantees."""
    return re.sub(r"(?m)^([ \t]+)(float|int|vec[234])\s+(\w+)\s*;", lambda m: f"{m[1]}{m[2]} {m[3]} = {m[2]}(0);", src)


def transition(src, m):
    u = "".join(re.sub(r"=.*|//.*", "", x).strip().rstrip(";") + ";\n" for x in re.findall(r"(?m)^\s*uniform[^\n]*", src))
    body = re.sub(r"(?m)^\s*uniform[^;]*;", "", src)
    del u
    decl = "".join(f"uniform {x[0]} {x[1]};\n" for x in re.findall(r"(?m)^\s*uniform\s+(\w+)\s+(\w+)", src) if x[1] not in ("from", "to", "progress", "ratio"))
    return (HEAD + "layout(location=0) in vec2 v_uv; out vec4 o; uniform sampler2D from_; uniform sampler2D to_; uniform float progress; uniform float ratio;\n"
            "vec4 getFromColor(vec2 p){ return texture(from_, vec2(p.x, 1.0 - p.y)); }\nvec4 getToColor(vec2 p){ return texture(to_, vec2(p.x, 1.0 - p.y)); }\n"
            + decl + zero(body) + "\nvoid main(){ o = transition(vec2(v_uv.x, 1.0 - v_uv.y)); }\n")


def isf(src, head):
    decl, G = "", {"float": "float", "bool": "bool", "event": "bool", "long": "int", "color": "vec4", "point2D": "vec2", "image": "sampler2D"}
    for i in head.get("INPUTS", []):
        decl += f"uniform {G[i['TYPE']]} {i['NAME']};\n"
        if i["TYPE"] == "image":
            decl += f"vec4 _{i['NAME']}_imgRect = vec4(0, 0, {W}, {H}); vec2 _{i['NAME']}_imgSize = vec2({W}, {H}); bool _{i['NAME']}_flip = false;\n"
    return (HEAD + f"layout(location=0) in vec2 v_uv; out vec4 o;\nvec2 RENDERSIZE = vec2({W}, {H}); float TIME = {T}; float TIMEDELTA = 1.0/30.0; int FRAMEINDEX = {round(T * 30)}; int PASSINDEX = 0; vec4 DATE = vec4(2024, 1, 1, 0);\n"
            "vec2 isf_FragNormCoord = vec2(v_uv.x, 1.0 - v_uv.y);\nvec2 vv_FragNormCoord = isf_FragNormCoord;\nvec4 ax_fc = vec4(isf_FragNormCoord * RENDERSIZE, 0, 1);\nvec4 ax_o = vec4(0);\n"
            "vec4 ax_i(sampler2D s, vec2 p){ return texture(s, vec2(p.x, 1.0 - p.y)); }\n#define IMG_NORM_PIXEL(s, p) ax_i(s, (p))\n#define IMG_PIXEL(s, p) ax_i(s, (p) / RENDERSIZE)\n"
            "#define IMG_THIS_PIXEL(s) ax_i(s, isf_FragNormCoord)\n#define IMG_THIS_NORM_PIXEL(s) ax_i(s, isf_FragNormCoord)\n#define IMG_SIZE(s) RENDERSIZE\n#define gl_FragCoord ax_fc\n#define gl_FragColor ax_o\n" + decl + "#line 1\n"
            + zero(re.sub(r"\bmain\s*\(\s*(void)?\s*\)", "ax_main()", src)) + "\nvoid main(){ ax_main(); o = ax_o; }\n")


def main():
    root = Path(sys.argv[1])
    i, n = map(int, (sys.argv[2] if len(sys.argv) > 2 else "0/1").split("/"))
    text = sys.argv[3] if len(sys.argv) > 3 else ""
    g, a, b, used, todo = gpu.GPU(), gpu.card(), gpu.card(1), {}, []
    for r in json.loads((root / "report.json").read_text()):
        if r["ok"]:
            used[r["id"]] = used.get(r["id"], 0) + 1
            todo.append((r, root / (r["id"] + (f"-{used[r['id']]}" if used[r["id"]] > 1 else ""))))
    ta, tb = g.tex(a), g.tex(b)
    for t in (ta, tb):
        t.extra = None
        t.repeat_x = t.repeat_y = False
    ok = skip = 0
    for r, d in todo[i::n]:
        if text not in r["file"]:
            continue
        name, src = Path(r["file"]).name, Path(r["file"]).read_text(errors="replace")
        m = json.loads((d / "plugin.json").read_text())
        params, is_isf, worst = {p["id"]: p for p in m["params"]}, r["format"] == "isf", 0
        if is_isf:
            x = re.search(r"/\*(.*?)\*/", src, re.S)
            try:
                head = json.loads(re.sub(r",(\s*[\]}])", r"\1", x.group(1)))
            except (ValueError, AttributeError):
                skip += 1
                continue
            kinds = [q["TYPE"] for q in head.get("INPUTS", [])]
            if len(head.get("PASSES", [])) > 1 or any("TARGET" in q for q in head.get("PASSES", [])) or head.get("IMPORTED") or Path(r["file"]).with_suffix(".vs").exists() or set(kinds) & {"audio", "audioFFT"} or kinds.count("image") > 1:
                skip += 1
                continue
            text_src = isf(src, head)
        else:
            text_src = transition(src, m)
        try:
            prog = g.ctx.program(vertex_shader=g.vs, fragment_shader=text_src)
        except moderngl.Error as e:
            print(f"SKIP {name}: {' '.join(str(e).split())[:200]}")
            skip += 1
            continue
        for k, prg in enumerate((0.3, 0.7)):
            rng, over = np.random.default_rng([len(name), k]), {}
            for p in m["params"]:
                q = p["id"]
                if q.startswith("axp_ax_") or not k or p["type"] not in ("float", "angle", "bool", "enum") or q in ("axp_auto", "axp_progress"):
                    continue
                over[q] = bool(rng.integers(2)) if p["type"] == "bool" else int(rng.integers(len(p["options"]))) if p["type"] == "enum" else \
                    float(np.float32(p["default"] + 0.3 * (rng.uniform(p.get("min", 0), p.get("max", 1)) - p["default"])))
            if not is_isf:
                over["axp_progress"] = prg
            fbo = g.ctx.framebuffer([g.ctx.texture((W, H), 4, dtype="f4")])
            fbo.use()
            g.ctx.clear_samplers()
            units, bad_uniform = 0, None
            for u in prog:
                x = prog[u]
                if not isinstance(x, moderngl.Uniform):
                    continue
                if u in ("progress", "ratio"):
                    x.value = prg if u == "progress" else W / H
                    continue
                if getattr(x, "gl_type", 0) == 0x8B5E:
                    (tb if u == "to_" else ta).use(units)
                    x.value = units
                    units += 1
                    continue
                p = next((params[z] for z in ("axp_" + u, "axp_" + u.lower()) if z in params), None)
                if p is None:
                    bad_uniform = u
                    break
                v = over.get(p["id"], p.get("default"))
                if p["type"] == "enum":
                    vals = next((q.get("VALUES") for q in head.get("INPUTS", []) if q["NAME"] == u), None) if is_isf else None
                    v = vals[int(v)] if vals else int(v)
                elif p["type"] == "color":
                    v = [int(v[z:z + 2], 16) / 255 for z in range(1, len(v), 2)] if isinstance(v, str) else list(v)
                    v = (v + [1.0] * 4)[:x.dimension]
                elif p["type"] == "point":
                    lim = next((q for q in head.get("INPUTS", []) if q["NAME"] == u), {}) if is_isf else {}
                    v = [v[0], 1 - v[1]]
                    if is_isf and not (lim.get("MAX") and max(lim["MAX"]) <= 1):
                        v = [v[0] * W, v[1] * H]
                elif p["type"] == "angle":
                    v = np.radians(v)
                else:
                    v = float(v)
                try:
                    x.value = tuple(v) if isinstance(v, list) else int(v) if x.gl_type in (0x1404, 0x8B56) else float(v)
                except Exception:
                    bad_uniform = u
            if bad_uniform:
                print(f"SKIP {name}: control {bad_uniform}")
                worst = None
                break
            g.ctx.vertex_array(prog, []).render(moderngl.TRIANGLES, vertices=3)
            x = np.frombuffer(fbo.color_attachments[0].read(), np.float32).reshape(H, W, 4)
            y = g.render(d, m, a, over, {} if is_isf else {"axp_to": b})
            odd = ~np.isfinite(x).all(-1)
            x, fin = np.clip(np.nan_to_num(x), 0, 1), np.isfinite(y).all()
            y = np.clip(np.nan_to_num(y), 0, 1)
            e = np.abs(x[..., :3] * x[..., 3:] - y[..., :3] * y[..., 3:]).max(-1)
            e[odd] = 0
            bad = float((e > 0.03).mean()) if fin else 1
            worst = max(worst, bad)
            if bad > 0.015:
                print(f"DIFF {name} {'varied' if k else 'default'}: {100 * bad:.1f}% of pixels, mean {e.mean():.3f}")
                if len(sys.argv) > 4:
                    from PIL import Image
                    z = [x[..., :3] * x[..., 3:], y[..., :3] * y[..., 3:], np.repeat((e * 4).clip(0, 1)[..., None], 3, -1)]
                    Image.fromarray((np.concatenate(z, 1) * 255).astype("uint8")).save(f"{sys.argv[4]}/{Path(name).stem}-{k}.png")
        if worst is None:
            skip += 1
        elif worst <= 0.015:
            ok += 1
    print(f"shard {i}/{n}: {ok} match, {skip} without reference")


if __name__ == "__main__":
    main()
