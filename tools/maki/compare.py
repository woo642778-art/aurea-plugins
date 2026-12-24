#!/usr/bin/env python3
"""Render AUREA plugins with OpenGL and their Maki conversions with Skia (8 bit
targets, as in the app) and report the pixel difference.

usage: compare.py --plugins DIR --out result.json [--shard i/n] [--vary SEED] [--only REGEX] [--png DIR] [--modes modes.json]
"""
import argparse
import json
import re
import sys
import time
from pathlib import Path

import moderngl
import numpy as np
import skia
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "ipa")]
import glsl2sksl  # noqa: E402

W = H = 160
UNIT = 1080.0
TIME = 1.3
FRAME = np.floor(TIME * 30 + 0.01)
STUB = (HERE.parent / "ipa" / "aurea_stub.glsl").read_text()
EXTRA = "\n".join(glsl2sksl.AUREA[k] for k in ("aurea_luma", "aurea_srgb_to_linear", "aurea_linear_to_srgb", "aurea_hash", "aurea_hash2", "aurea_noise", "aurea_fbm"))


def enc(c):
    c = np.maximum(c, 0)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.maximum(c, 1e-9) ** (1 / 2.4) - 0.055)


def dec(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def card():
    """Straight sRGB test card: gradients, shapes, detail, soft edge and a hole."""
    y, x = (np.mgrid[0:H, 0:W].astype(np.float32) + 0.5)
    u, v = x / W, y / H
    img = np.stack([0.15 + 0.75 * u, 0.2 + 0.6 * v, 0.85 - 0.6 * u * v, np.ones_like(u)], -1)
    img[np.hypot(u - 0.35, v - 0.4) < 0.18] = (0.98, 0.85, 0.2, 1)
    img[(abs(u - 0.7) < 0.14) & (abs(v - 0.65) < 0.14)] = (0.1, 0.12, 0.35, 1)
    img[((x // 5 + y // 5) % 2 == 0) & (v > 0.86)] = (1, 1, 1, 1)
    img[..., 3] = np.clip((np.hypot(u - 0.8, v - 0.2) - 0.07) * 40, 0, 1)
    return (img * 255 + 0.5).astype(np.uint8).astype(np.float32) / 255


SRC = card()


def hexrgba(v):
    if isinstance(v, (list, tuple)):
        return [float(x) for x in v] + [1.0] * (4 - len(v))
    v = v.lstrip("#")
    c = [int(v[i:i + 2], 16) / 255 for i in range(0, len(v), 2)]
    return c + [1.0] * (4 - len(c))


def values(m, seed=None):
    """Plugin values: defaults, or about a third of the controls moved at random."""
    rng = np.random.default_rng([seed or 0, *m["id"].encode()])
    r = {}
    for p in m["params"]:
        t, v = p["type"], p.get("default")
        roll = seed is not None and rng.random() < 0.35
        if t == "color":
            r[p["id"]] = hexrgba(v) if not roll else [*map(float, np.round(rng.random(3) * 255) / 255), 1.0]
        elif t == "point":
            r[p["id"]] = [float(x) for x in (v or [0.5, 0.5])] if not roll else [float(x) for x in rng.uniform(0.2, 0.8, 2)]
        elif t in ("curve", "gradient", "layerImage"):
            continue
        elif t == "bool":
            r[p["id"]] = [float(bool(v)) if not roll else float(rng.integers(2))]
        elif t == "enum":
            r[p["id"]] = [float(v or 0) if not roll else float(rng.integers(len(p["options"])))]
        else:
            v = float(v or 0)
            if roll and "min" in p and "max" in p:
                v = v + 0.4 * (rng.uniform(p["min"], p["max"]) - v)
                if t == "int":
                    v = round(v)
            r[p["id"]] = [float(v)]
    return r


class GL:
    def __init__(self):
        self.ctx = moderngl.create_standalone_context(backend="egl", require=450)
        p = np.concatenate([dec(SRC[..., :3]) * SRC[..., 3:], SRC[..., 3:]], -1)
        self.src = self.wrap(self.ctx.texture((W, H), 4, p.astype("f4").tobytes(), dtype="f4"))
        self.black = self.wrap(self.ctx.texture((1, 1), 4, bytes(4)))
        self.vs = ("#version 450\nlayout(location=0) out vec2 v_uv;\nvoid main(){ vec2 p=vec2((gl_VertexID<<1)&2, gl_VertexID&2);"
                   " v_uv=p; gl_Position=vec4(p*2.0-1.0,0.0,1.0); }")

    def wrap(self, t):
        t.extra = self.ctx.sampler(border_color=(0.0,) * 4, filter=(moderngl.LINEAR, moderngl.LINEAR), texture=t)
        t.extra.repeat_x = t.extra.repeat_y = False
        t.extra.border_color = (0.0,) * 4
        return t

    def source(self, folder, m, k):
        pas = m["passes"][k]
        s = f"#version 450\n#define AUREA_PLUGIN 1\n#define AUREA_PASS_INDEX {k}\n#define AUREA_PASS_COUNT {len(m['passes'])}\n#define AUREA_COLOR_SRGB 0\n"
        s += "layout(location=0) in vec2 v_uv;\nlayout(location=0) out vec4 o_color;\nlayout(binding=0) uniform sampler2D aurea_source;\n"
        if "history" in (m.get("uses") or []):
            s += "#define AUREA_HISTORY 1\n#define aurea_history aurea_source\n#define u_prev_frame aurea_source\n"
        s += "#define AUREA_HISTORY_VALID false\n"
        b = 1
        for n in pas.get("inputs", {}):
            s += f"layout(binding={b}) uniform sampler2D {n};\n"
            b += 1
        s += STUB + EXTRA + "\n"
        for i, p in enumerate(m["params"]):
            n, t = p["id"], p["type"]
            if t == "layerImage":
                s += f"layout(binding={15}) uniform sampler2D {n};\nconst bool {n}_connected = false;\n"
            elif t == "curve":
                s += f"float {n}(float t) {{ return clamp(t, 0.0, 1.0); }}\n"
            elif t == "gradient":
                s += f"vec4 {n}(float t) {{ return vec4(vec3(clamp(t, 0.0, 1.0)), 1.0); }}\n"
            else:
                s += f"#define {n} (aurea.params[{i}]{'' if t == 'color' else '.xy' if t == 'point' else '.x'})\n"
        return s + "#line 1\n" + glsl2sksl.source(folder / pas["shader"]) + "\nvoid main(){ o_color = aurea_main(v_uv); }\n"

    def render(self, folder, m, vals):
        targets, out, junk, ranges = {}, None, [], {}
        try:
            for k, pas in enumerate(m["passes"]):
                s = pas.get("scale", 1) if "target" in pas else 1
                tw, th = max(1, int(np.ceil(W * s))), max(1, int(np.ceil(H * s)))
                block = np.zeros((4 + 256, 4), np.float32)
                block[0] = (tw, th, 1 / tw, 1 / th)
                block[1] = (TIME, FRAME, 30, 0)
                block[2] = (UNIT, UNIT, tw / UNIT, th / UNIT)
                block[3] = (0, 0, UNIT, UNIT)
                for i, p in enumerate(m["params"]):
                    v = vals.get(p["id"])
                    if v is None:
                        continue
                    if p["type"] == "color":
                        block[4 + i] = [*dec(np.array(v[:3])), v[3]]
                    else:
                        block[4 + i][:len(v)] = np.radians(v) if p["type"] == "angle" else v
                ubo = self.ctx.buffer(block.tobytes())
                ubo.bind_to_uniform_block(12)
                prog = self.ctx.program(vertex_shader=self.vs, fragment_shader=self.source(folder, m, k))
                last = "target" not in pas
                t = self.wrap(self.ctx.texture((tw, th), 4, dtype="f4" if last else "f2"))
                fbo = self.ctx.framebuffer([t])
                fbo.use()
                for i, b in enumerate([self.src] + [targets[v] for v in pas.get("inputs", {}).values()]):
                    b.use(i)
                    b.extra.use(i)
                self.black.use(15)
                self.black.extra.use(15)
                vao = self.ctx.vertex_array(prog, [])
                vao.render(moderngl.TRIANGLES, vertices=3)
                a = np.frombuffer(t.read(), "f4" if last else "f2").reshape(th, tw, 4).astype(np.float32)
                junk += [ubo, prog, t, fbo, vao]
                if last:
                    out = a.copy()
                else:
                    targets[pas["target"]] = t
                    f = a[np.isfinite(a).all(-1)]
                    if len(f):
                        ranges[pas["target"]] = [round(float(x), 4) for x in (f[:, :3].min(), f[:, :3].max(), f[:, 3].min(), f[:, 3].max())]
        finally:
            for j in junk:
                j.release()
        return out, ranges


def sk_image(straight):
    p = straight.copy()
    p[..., :3] *= p[..., 3:]
    return skia.Image.fromarray(np.ascontiguousarray((np.clip(p, 0, 1) * 255 + 0.5).astype(np.uint8)), colorType=skia.kRGBA_8888_ColorType, alphaType=skia.kPremul_AlphaType)


SK_SRC = sk_image(SRC)
KNOWN = {"size": [W, H], "screen": [0, 0, W, H], "time": [TIME], "layer": [W, H]}
MAT = "float3x3(1.0,0.0,0.0,0.0,1.0,0.0,0.0,0.0,1.0)"


def child(im, scale):
    return im.makeShader(skia.TileMode.kDecal, skia.TileMode.kDecal, skia.SamplingOptions(skia.FilterMode.kLinear), skia.Matrix.Scale(scale, scale))


def run_sksl(src, vals, targets, down, last, image=SK_SRC):
    src = re.sub(r"uniform float3x3 (\w+);", lambda m: f"const float3x3 {m.group(1)}={MAT};", src)
    b = skia.RuntimeEffectBuilder(skia.RuntimeEffect.MakeForShader(src))
    for t, n in ((t, x) for t, g in re.findall(r"uniform (\w+) ([\w,]+);", src) for x in g.split(",")):
        if t == "shader":
            if n == "image":
                b.setChild(n, child(image, 1))
            elif n in targets:
                b.setChild(n, child(*targets[n]))
            else:
                b.setChild(n, skia.Shaders.Color(0))
            continue
        v = KNOWN.get(n) or vals[n]
        b.setUniform(n, v[0] if t == "float" else skia.V2(*v) if t == "float2" else skia.V4(*v))
    w, h = int(np.ceil(W / down)), int(np.ceil(H / down))
    s = skia.Surface.MakeRaster(skia.ImageInfo.Make(w, h, skia.kRGBA_F16_ColorType if last else skia.kRGBA_8888_ColorType, skia.kPremul_AlphaType))
    c = s.getCanvas()
    c.scale(1 / down, 1 / down)
    p = skia.Paint(Shader=b.makeShader())
    p.setBlendMode(skia.BlendMode.kSrc)
    c.drawPaint(p)
    return s.makeImageSnapshot()


def premul(im):
    a = np.zeros((im.height(), im.width(), 4), np.float32)
    im.readPixels(skia.ImageInfo.Make(im.width(), im.height(), skia.kRGBA_F32_ColorType, skia.kPremul_AlphaType), a, a.strides[0], 0, 0)
    return a


def render_skia(conv, stages, vals):
    v = {}
    for i, n in conv.pid.items():
        t = conv.ptype[i]
        if t == "layerImage":
            v[n] = [0.0]
        elif i in vals:
            v[n] = vals[i]
        elif i.endswith("Start"):
            v[n] = [0.0, 0.0, 0.0, 1.0]
        else:
            v[n] = [1.0] * 4
    targets, im = {}, None
    for pas, s in zip(conv.plan, stages):
        d = conv.down.get(pas.get("target"), 1)
        im = run_sksl(s, v, targets, d, "target" not in pas)
        if "target" in pas:
            targets["T_" + pas["target"]] = (im, d)
    return premul(im)


def compare(gl, folder, seed=None, modes=None, png=None):
    m = json.loads((folder / "plugin.json").read_text(encoding="utf-8-sig"))
    row = {"id": m["id"], "passes": len(m["passes"])}
    try:
        conv, stages, _ = glsl2sksl.effect(folder, modes)
        vals = values(m, seed)
        t0 = time.time()
        g, row["ranges"] = gl.render(folder, m, vals)
        t1 = time.time()
        k = np.clip(render_skia(conv, stages, vals), 0, 1)
        row["t"] = [round(t1 - t0, 2), round(time.time() - t1, 2)]
        bad = ~np.isfinite(g).all(-1)
        row["nan"] = round(float(bad.mean()), 4)
        g = np.nan_to_num(g, nan=0.0, posinf=1.0, neginf=0.0)
        A = np.clip(enc(g[..., :3]), 0, 1)       # light over black, as displayed
        a = np.clip(g[..., 3], 0, 1)
        c = SRC[..., :3] * SRC[..., 3:]
        c = np.where(SRC[..., 3:] > 0, enc(dec(SRC[..., :3]) * SRC[..., 3:]), 0)
        # premultiplied sRGB on Maki's side: bring both to light over black
        kk = np.where(k[..., 3:] > 1e-4, enc(dec(np.clip(k[..., :3] / np.maximum(k[..., 3:], 1e-4), 0, 1)) * k[..., 3:]), 0)
        d = np.abs(A - kk).max(-1)
        d[bad] = 0
        row["mae"] = round(float(np.abs(A - kk)[~bad].mean()) if (~bad).any() else 0, 5)
        row["p95"] = round(float(np.percentile(d, 95)), 4)
        row["dc"] = round(float(np.median(A - kk)), 4)
        row["amae"] = round(float(np.abs(a - k[..., 3])[~bad].mean()) if (~bad).any() else 0, 4)
        row["refchg"] = round(float(np.abs(A - c).mean() + np.abs(a - SRC[..., 3]).mean()), 5)
        row["chg"] = round(float(np.abs(kk - c).mean() + np.abs(k[..., 3] - SRC[..., 3]).mean()), 5)
        if png:
            Image.fromarray((np.concatenate([c, A, kk], 1) * 255 + 0.5).astype(np.uint8)).save(Path(png) / f"{m['id']}.png")
    except glsl2sksl.Skip as e:
        row["skip"] = str(e)
    except Exception as e:  # noqa: BLE001
        row["error"] = f"{type(e).__name__}: {e}"[:400]
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plugins", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--shard", default="0/1")
    ap.add_argument("--vary", type=int)
    ap.add_argument("--only")
    ap.add_argument("--png")
    ap.add_argument("--modes")
    a = ap.parse_args()
    i, n = map(int, a.shard.split("/"))
    ids = [p for p in sorted(Path(a.plugins).iterdir()) if (p / "plugin.json").exists()]
    if a.only:
        ids = [p for p in ids if re.search(a.only, p.name)]
    ids = [p for p in ids if json.loads((p / "plugin.json").read_text(encoding="utf-8-sig"))["kind"] == "shader"][i::n]
    modes = json.loads(Path(a.modes).read_text()) if a.modes else {}
    if a.png:
        Path(a.png).mkdir(parents=True, exist_ok=True)
    gl, res = GL(), []
    for k, p in enumerate(ids):
        res.append(compare(gl, p, a.vary, modes.get(p.name), a.png))
        if k % 20 == 19 or k == len(ids) - 1:
            Path(a.out).write_text(json.dumps(res))


if __name__ == "__main__":
    main()
