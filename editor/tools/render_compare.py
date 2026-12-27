#!/usr/bin/env python3
"""Render original AUREA plugins vs converted SkSL (via a GLSL shim).

No Skia/SkSL runtime is available in this environment (skia-python
needs libEGL, which is absent), so the converted SkSL is compiled
through a mechanical shim back to GLSL 4.50 and rendered on llvmpipe
with the same scenes/defaults as the original. This verifies that
the conversion preserves shader logic and parameter wiring; it does
NOT verify Skia compilation or on-device rendering.
"""
import json, math, re, struct, sys
from pathlib import Path

ROOT = Path.home() / "workspace/aurea-plugins"
sys.path.insert(0, str(ROOT / "tools"))
import render_qa as rq  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402
import moderngl  # noqa: E402

PLUGINS = [
    ("optical-flares", ROOT / "claude-src/vx_all/optical-flares"),
    ("multi-star", ROOT / "claude-src/cx_missing2/multi-star"),
    ("streakmachine", ROOT / "claude-src/extra_missing2/streakmachine"),
    ("lens-flare", ROOT / "claude-src/sx_all/lens-flare"),
    ("glow", ROOT / "claude-src/sx_all/glow"),
]
EFFECTS = Path(__file__).resolve().parent.parent / "effects"
OUT = Path(__file__).resolve().parent.parent / "render"

def sksl_to_glsl(sksl):
    s = sksl
    s = s.replace("layout(color) uniform half4", "uniform vec4")
    s = re.sub(r"\bshader\b", "sampler2D", s)
    # name.eval(expr) -> textureLod(name, (expr)/size, 0.0), balanced parens
    out, i = "", 0
    while True:
        m = re.search(r"(\w+)\.eval\(", s[i:])
        if not m:
            out += s[i:]; break
        j = i + m.start(); out += s[i:j]
        depth, k = 0, i + m.end() - 1
        while k < len(s):
            if s[k] == "(": depth += 1
            elif s[k] == ")":
                depth -= 1
                if depth == 0: break
            k += 1
        expr = s[i + m.end():k]
        out += f"textureLod({m.group(1)}, ({expr}) / size, 0.0)"
        i = k + 1
    s = out
    for a, b in [("float2x2", "mat2"), ("float3x3", "mat3"), ("float4x4", "mat4"),
                 ("float2", "vec2"), ("float3", "vec3"), ("float4", "vec4"),
                 ("int2", "ivec2"), ("int3", "ivec3"), ("int4", "ivec4"),
                 ("bool2", "bvec2"), ("bool3", "bvec3"), ("bool4", "bvec4"),
                 ("half4", "vec4"), ("half3", "vec3"), ("half2", "vec2"),
                 ("half", "float")]:
        s = re.sub(rf"\b{a}\b", b, s)
    s = s.replace("vec4 main(vec2 xy)", "vec4 sksl_main(vec2 xy)")
    header = ("#version 450\nlayout(location=0) in vec2 v_uv;"
              "layout(location=0) out vec4 o_color;\n")
    return header + s + "\nvoid main(){o_color=sksl_main(v_uv*size);}\n"

def defaults(m):
    vals = {}
    for p in m["params"]:
        if "default" in p:
            vals[p["id"]] = p["default"]
    return vals

def render_converted(r, eff, m, scene_name, layer=(480, 270)):
    lw, lh = layer
    src_img = rq.scene(scene_name, lw, lh)
    src = r.ctx.texture((lw, lh), 4, dtype="f4")
    src.filter = (moderngl.LINEAR, moderngl.LINEAR)
    src.write(np.ascontiguousarray(src_img, dtype=np.float32).tobytes())
    vals = defaults(m)
    targets, result = {}, None
    for idx, ps in enumerate(eff["passes"]):
        scale = float(ps.get("scale") or 1.0)
        pw, ph = max(1, round(lw * scale)), max(1, round(lh * scale))
        frag = sksl_to_glsl(ps["sksl"])
        prog = r._program((eff["id"], idx), frag)
        tex = r.ctx.texture((pw, ph), 4, dtype="f4")
        tex.filter = (moderngl.LINEAR, moderngl.LINEAR)
        fbo = r.ctx.framebuffer(color_attachments=[tex])
        fbo.use(); r.ctx.viewport = (0, 0, pw, ph)
        unit = 0; samplers = []
        def bind(name, texture):
            nonlocal unit
            if name in prog:
                prog[name].value = unit
                smp = r.ctx.sampler(repeat_x=False, repeat_y=False,
                    filter=(moderngl.LINEAR, moderngl.LINEAR),
                    border_color=(0.0, 0.0, 0.0, 0.0), texture=texture)
                smp.use(unit); samplers.append(smp)
            unit += 1
        bind("image", src)
        for name in ps["inputs"]:
            bind(name, targets[name])
        for name in eff["x-compat"].get("textures", {}):
            bind(name, r._texture(PLUGINS[[p[0] for p in PLUGINS].index(
                eff["id"].split(".")[-1])][1], eff["x-compat"]["textures"][name]))
        for li in eff["x-compat"]["layerInputs"]:
            if li["kind"] == "layerImage":
                bind(li["id"], r._blank)
        # scalar/vector uniforms
        def setu(name, value):
            if name in prog:
                try: prog[name].value = value
                except Exception: pass
        setu("size", (float(pw), float(ph)))
        setu("time", 0.0); setu("u_frame", 0.0); setu("u_fps", 30.0)
        setu("u_resolution", (pw, ph, 1.0 / pw, 1.0 / ph))
        setu("u_region", (0.0, 0.0, float(lw), float(lh)))
        setu("u_layer", (float(lw), float(lh), 1.0 / lw, 1.0 / lh))
        for p in m["params"]:
            pid, t = p["id"], p["type"]
            v = vals.get(pid)
            if t in ("float", "int", "enum"):
                setu(pid, float(v or 0))
            elif t == "bool":
                setu(pid, 1.0 if v else 0.0)
            elif t == "angle":
                setu(pid, math.radians(float(v or 0)))
            elif t == "point":
                setu(pid, tuple(v or [0.5, 0.5]))
            elif t == "color":
                lin = rq.srgb_hex_to_linear(v or "#ffffff")
                setu(pid, (lin[0], lin[1], lin[2], 1.0))
            elif t == "layerImage":
                setu(pid + "_connected", False)
            elif t == "layer":
                setu(pid, 0.0)
        vao = r.ctx.vertex_array(prog, [(r.vbo, "2f", "p")])
        vao.render(moderngl.TRIANGLES, vertices=3)
        raw = np.frombuffer(fbo.read(components=4, dtype="f4"),
                            dtype=np.float32).reshape(ph, pw, 4)
        result = np.flipud(raw).copy()
        if ps.get("target"):
            # flip into top-row-first texture like render_qa does
            flip = ("#version 450\nlayout(location=0) in vec2 v_uv;"
                    "layout(location=0) out vec4 o;"
                    "layout(binding=0) uniform sampler2D t;"
                    "void main(){o=texture(t,v_uv);}")
            fprog = r._program(("__flip__",), flip)
            ftex = r.ctx.texture((pw, ph), 4, dtype="f4")
            ftex.filter = (moderngl.LINEAR, moderngl.LINEAR)
            ffbo = r.ctx.framebuffer(color_attachments=[ftex])
            ffbo.use(); r.ctx.viewport = (0, 0, pw, ph)
            fprog["t"].value = 0
            fsmp = r.ctx.sampler(repeat_x=False, repeat_y=False,
                filter=(moderngl.LINEAR, moderngl.LINEAR),
                border_color=(0.0, 0.0, 0.0, 0.0), texture=tex)
            fsmp.use(0)
            fvao = r.ctx.vertex_array(fprog, [(r.vbo, "2f", "p")])
            fvao.render(moderngl.TRIANGLES, vertices=3)
            fvao.release(); ffbo.release(); fsmp.release()
            targets[ps["target"]] = ftex
        vao.release(); fbo.release()
        for smp in samplers: smp.release()
        if not ps.get("target"):
            tex.release()
    src.release()
    for t in targets.values(): t.release()
    return result

def main():
    rq._ensure_display()
    r = rq.Renderer()
    print("renderer:", r.backend, r.info)
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    for slug, folder in PLUGINS:
        m = json.loads((folder / "plugin.json").read_text())
        eff = json.loads((EFFECTS / f"{slug}.json").read_text())
        for scene_name in ("black", "sunset"):
            orig, _ = r.render(folder, {}, scene_name, layer=(480, 270), margin=0)
            try:
                conv = render_converted(r, eff, m, scene_name)
                diff = np.abs(orig - conv)
                row = {"effect": slug, "scene": scene_name, "compile": "ok",
                       "mean_abs_diff": float(diff.mean()),
                       "max_abs_diff": float(diff.max()),
                       "edge_alpha_orig": float(orig[0, :, 3].min()),
                       "edge_alpha_conv": float(conv[0, :, 3].min()),
                       "nan_conv": int(np.isnan(conv).sum())}
                panels = [rq.to_srgb_u8(orig), rq.to_srgb_u8(conv),
                          rq.to_srgb_u8(np.clip(diff * 4, 0, 1))]
                sheet = np.concatenate(panels, axis=1)
                Image.fromarray(sheet).save(OUT / f"compare-{slug}-{scene_name}.png")
            except Exception as e:
                row = {"effect": slug, "scene": scene_name,
                       "compile": f"FAIL: {str(e)[:400]}"}
            rows.append(row)
            print(row)
    (OUT / "compare-results.json").write_text(json.dumps(rows, indent=1))

if __name__ == "__main__":
    main()
