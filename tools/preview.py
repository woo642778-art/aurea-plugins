#!/usr/bin/env python3
"""Offline checker and previewer for Aurea shader plugins.

It rebuilds an approximation of the Aurea shader header (documented in
plugin_docs guide/4 and v3/3), compiles every pass with desktop OpenGL 4.5
(llvmpipe via EGL works headless) and renders a test frame to PNG.
It is a development aid only: the device compile at install time is the
authority.

usage: preview.py PLUGIN_DIR [--out out.png] [--size 512] [--time 1.0]
                  [--set id=value ...] [--frames N]   (N>1 feeds history)
"""
import argparse, json, math, os, sys, time
import numpy as np
import moderngl
from PIL import Image

HELPERS = r"""
const float AUREA_PI = 3.14159265358979;
float aurea_srgb_to_linear(float x){ return x <= 0.04045 ? x/12.92 : pow((x+0.055)/1.055, 2.4); }
vec3  aurea_srgb_to_linear(vec3 c){ return vec3(aurea_srgb_to_linear(c.r), aurea_srgb_to_linear(c.g), aurea_srgb_to_linear(c.b)); }
float aurea_linear_to_srgb(float x){ return x <= 0.0031308 ? x*12.92 : 1.055*pow(max(x,0.0), 1.0/2.4)-0.055; }
vec3  aurea_linear_to_srgb(vec3 c){ return vec3(aurea_linear_to_srgb(c.r), aurea_linear_to_srgb(c.g), aurea_linear_to_srgb(c.b)); }
float aurea_luma(vec3 c){ return dot(c, vec3(0.2126, 0.7152, 0.0722)); }
vec4 aurea_unpremultiply(vec4 c){ return c.a > 1e-6 ? vec4(c.rgb / c.a, c.a) : vec4(0.0); }
vec4 aurea_premultiply(vec4 c){ return vec4(c.rgb * c.a, c.a); }
float aurea_hash(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
vec2 aurea_hash2(vec2 p){ return fract(sin(vec2(dot(p, vec2(127.1,311.7)), dot(p, vec2(269.5,183.3)))) * 43758.5453); }
vec2 aurea_px_to_uv(vec2 px){ return px * aurea.layer.zw * aurea.resolution.zw; }
vec2 aurea_uv_to_px(vec2 uv){ return uv * aurea.resolution.xy / aurea.layer.zw; }
vec2 aurea_layer_uv(vec2 uv){ return (aurea.region.xy + uv * aurea.region.zw) / aurea.layer.xy; }
vec2 aurea_uv_from_layer(vec2 p){ return (p * aurea.layer.xy - aurea.region.xy) / aurea.region.zw; }
"""

def srgb2lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

def parse_color(v):
    if isinstance(v, str):
        h = v.lstrip('#')
        vals = [int(h[i:i+2], 16) / 255 for i in range(0, len(h), 2)]
    else:
        vals = list(v)
    if len(vals) == 3: vals.append(1.0)
    return [srgb2lin(vals[0]), srgb2lin(vals[1]), srgb2lin(vals[2]), vals[3]]

def build_header(manifest, inputs, npar_slots):
    lines = ["#version 450", "#define AUREA_PLUGIN 1", "in vec2 v_uv;", "out vec4 o_color;",
             "uniform sampler2D aurea_source;"]
    for n in inputs:
        lines.append(f"uniform sampler2D {n};")
    uses = manifest.get("uses", [])
    if "history" in uses:
        lines += ["#define AUREA_HISTORY 1", "uniform sampler2D aurea_history;"]
    lines.append("struct AureaBlock { vec4 resolution; vec4 time; vec4 layer; vec4 region; vec4 params[%d]; };" % max(npar_slots, 1))
    lines.append("uniform AureaBlock aurea;")
    lines.append(HELPERS)
    for i, p in enumerate(manifest.get("params", [])):
        t, pid = p["type"], p["id"]
        if t in ("float", "int", "bool", "enum", "angle"):
            lines.append(f"#define {pid} (aurea.params[{i}].x)")
        elif t == "point":
            lines.append(f"#define {pid} (aurea.params[{i}].xy)")
        elif t == "color":
            lines.append(f"#define {pid} (aurea.params[{i}])")
        elif t == "curve":
            lines.append(f"float {pid}(float t){{ return clamp(t,0.0,1.0); }}")
        elif t == "gradient":
            lines.append(f"vec4 {pid}(float t){{ return vec4(vec3(clamp(t,0.0,1.0)),1.0); }}")
        elif t == "layerImage":
            lines.append(f"uniform sampler2D {pid}; uniform bool {pid}_connected;")
        else:
            lines.append(f"#define {pid} (aurea.params[{i}].x)")
    return "\n".join(lines) + "\n#line 1\n"

VS = """#version 450
in vec2 in_pos; out vec2 v_uv;
void main(){ v_uv = vec2(in_pos.x*0.5+0.5, in_pos.y*0.5+0.5); gl_Position = vec4(in_pos,0,1); }"""

def test_source(size):
    y, x = np.mgrid[0:size, 0:size] / size
    r = x; g = y; b = 0.5 + 0.5 * np.sin(x * 20) * np.sin(y * 20)
    img = np.stack([r, g, b, np.ones_like(r)], -1)
    # checker + circle cut-out to exercise alpha
    chk = ((np.floor(x * 8) + np.floor(y * 8)) % 2) * 0.25
    img[..., :3] = np.clip(img[..., :3] * 0.75 + chk[..., None], 0, 1)
    d = np.hypot(x - 0.5, y - 0.5)
    a = np.where(d < 0.47, 1.0, 0.0)
    img[..., 3] = a
    img[..., :3] = (img[..., :3] ** 2.2) * a[..., None]  # linear premultiplied
    return img.astype('f4')

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("plugin")
    ap.add_argument("--out", default=None)
    ap.add_argument("--size", type=int, default=384)
    ap.add_argument("--time", type=float, default=1.0)
    ap.add_argument("--frames", type=int, default=1)
    ap.add_argument("--fps", type=float, default=30.0)
    ap.add_argument("--set", action="append", default=[])
    ap.add_argument("--connect", action="store_true", help="connect layerImage params to a test image")
    a = ap.parse_args()

    manifest = json.load(open(os.path.join(a.plugin, "plugin.json")))
    params = manifest.get("params", [])
    overrides = dict(s.split("=", 1) for s in a.set)
    values = []
    for p in params:
        t = p["type"]; v = overrides.get(p["id"], p.get("default"))
        if isinstance(v, str) and t not in ("color",):
            v = json.loads(v)
        if t == "point":
            v = list(v or [0.5, 0.5]) + [0, 0]
        elif t == "color":
            v = parse_color(v if v is not None else "#FFFFFF")
        elif t == "angle":
            v = [math.radians(v or 0), 0, 0, 0]
        elif t == "bool":
            v = [1.0 if v else 0.0, 0, 0, 0]
        elif t in ("curve", "gradient", "layerImage"):
            v = [0, 0, 0, 0]
        else:
            v = [float(v or 0), 0, 0, 0]
        values.append(v)
        lo, hi = p.get("min"), p.get("max")
        if t in ("float", "int") and lo is not None and hi is not None and not (lo <= p.get("default", 0) <= hi):
            print(f"WARN default of {p['id']} outside min..max")

    ctx = moderngl.create_standalone_context(backend="egl")
    S = a.size
    src = ctx.texture((S, S), 4, test_source(S).tobytes(), dtype="f4")
    src.repeat_x = src.repeat_y = False
    src.filter = (moderngl.LINEAR, moderngl.LINEAR)
    other = ctx.texture((S, S), 4, np.flip(test_source(S), 1).copy().tobytes(), dtype="f4")
    vbo = ctx.buffer(np.array([-1, -1, 3, -1, -1, 3], dtype="f4").tobytes())

    passes = manifest["passes"]
    progs = []
    for ps in passes:
        inputs = list((ps.get("inputs") or {}).keys())
        hdr = build_header(manifest, inputs, len(params))
        body = open(os.path.join(a.plugin, ps["shader"])).read()
        fs = hdr + body + "\nvoid main(){ o_color = aurea_main(v_uv); }\n"
        try:
            prog = ctx.program(vertex_shader=VS, fragment_shader=fs)
        except Exception as e:
            print(f"COMPILE ERROR in {ps['shader']}:\n{e}")
            sys.exit(1)
        vao = ctx.vertex_array(prog, [(vbo, "2f", "in_pos")])
        progs.append((ps, prog, vao, inputs))

    history = ctx.texture((S, S), 4, dtype="f4"); history.repeat_x = history.repeat_y = False
    out_img = None
    t_ms = 0
    for f in range(a.frames):
        tsec = a.time - (a.frames - 1 - f) / a.fps
        targets = {}
        for ps, prog, vao, inputs in progs:
            sc = ps.get("scale", 1.0)
            w = max(1, int(S * sc))
            tex = ctx.texture((w, w), 4, dtype="f4"); tex.repeat_x = tex.repeat_y = False
            fbo = ctx.framebuffer([tex])
            fbo.use(); ctx.viewport = (0, 0, w, w)
            unit = 0
            def bind(name, t):
                nonlocal unit
                if name in prog:
                    t.use(unit); prog[name].value = unit
                unit += 1
            bind("aurea_source", src)
            for n in inputs:
                bind(n, targets[(ps["inputs"])[n]])
            bind("aurea_history", history)
            for p in params:
                if p["type"] == "layerImage":
                    bind(p["id"], other if a.connect else src)
                    k = p["id"] + "_connected"
                    if k in prog: prog[k].value = bool(a.connect)
            def setu(n, v):
                if n in prog: prog[n].value = v
            setu("aurea.resolution", (w, w, 1 / w, 1 / w))
            setu("aurea.time", (tsec, tsec * a.fps, a.fps, 0))
            setu("aurea.layer", (S, S, sc, sc))
            setu("aurea.region", (0, 0, S, S))
            if "aurea.params" in prog and values:
                u = prog["aurea.params"]
                n = u.array_length
                flat = [tuple(v) for v in values][:n]
                flat += [(0.0, 0.0, 0.0, 0.0)] * (n - len(flat))
                u.value = flat
            t0 = time.time()
            vao.render(moderngl.TRIANGLES)
            ctx.finish()
            t_ms += (time.time() - t0) * 1000
            if "target" in ps:
                targets[ps["target"]] = tex
            else:
                out_img = np.frombuffer(tex.read(), dtype="f4").reshape(w, w, 4)  # memory row 0 = uv.y 0 (top)
                history.write(tex.read())
    alpha = out_img[..., 3:4]
    rgb = np.where(alpha > 1e-5, out_img[..., :3] / np.maximum(alpha, 1e-5), 0)
    rgb = np.clip(rgb, 0, 1) ** (1 / 2.2)
    bg = ((np.indices((S, S)).sum(0) // 16) % 2 * 0.15 + 0.2)[..., None]
    comp = rgb * alpha + bg * (1 - np.clip(alpha, 0, 1))
    img = Image.fromarray((np.clip(comp, 0, 1) * 255).astype("u1"))
    out = a.out or os.path.join("/tmp", os.path.basename(os.path.normpath(a.plugin)) + ".png")
    img.save(out)
    nan = int(np.isnan(out_img).sum())
    print(f"OK {manifest['id']} -> {out}  ({t_ms:.0f} ms total on llvmpipe, nan={nan})")

if __name__ == "__main__":
    main()
