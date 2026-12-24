#!/usr/bin/env python3
"""Render each source effect with Skia and its AUREA port with OpenGL at the
default settings, and report the pixel difference.

usage: compare_render.py --maki APP --tm APP --ports DIR --report ports.json --out DIR [--shard i/n]
                         [--vary SEED] [--only TEXT]
With --vary every control gets a random value inside its range, on both sides.
"""
import argparse
import base64
import json
import re
import sys
import time
from pathlib import Path

import moderngl
import numpy as np
import skia
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
import compile_check  # noqa: E402
import port_sksl  # noqa: E402

W, H, TIME = 256, 256, 1.3


def test_image():
    """Straight-alpha sRGB test card: gradients, shapes, detail and a transparent hole."""
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    u, v = x / W, y / H
    img = np.stack([0.15 + 0.75 * u, 0.2 + 0.6 * v, 0.85 - 0.6 * u * v, np.ones_like(u)], -1)
    d = np.hypot(u - 0.35, v - 0.4)
    img[d < 0.18] = (0.98, 0.85, 0.2, 1)
    img[(abs(u - 0.7) < 0.14) & (abs(v - 0.65) < 0.14)] = (0.1, 0.12, 0.35, 1)
    chk = ((x // 8 + y // 8) % 2 == 0) & (v > 0.86)
    img[chk] = (1, 1, 1, 1)
    img[np.hypot(u - 0.8, v - 0.2) < 0.08] = (0, 0, 0, 0)
    return img


SRC = test_image()


def to_skia(straight):
    p = straight.copy()
    p[..., :3] *= p[..., 3:]
    a = np.ascontiguousarray((np.clip(p, 0, 1) * 255 + 0.5).astype(np.uint8))
    return skia.Image.fromarray(a, colorType=skia.kRGBA_8888_ColorType)


SK_SRC = to_skia(SRC)


def sk_shader(img):
    return img.makeShader(skia.TileMode.kDecal, skia.TileMode.kDecal, skia.SamplingOptions(skia.FilterMode.kLinear))


def color4(v):
    v = v.lstrip("#")
    if len(v) == 8:
        v = v[2:] + v[:2]
    c = [int(v[i:i + 2], 16) / 255 for i in range(0, len(v), 2)]
    return c + [1.0] * (4 - len(c))


def values(d):
    r = {}
    for q in d["params"]:
        v = q["default"]
        t = q["type"]
        r[q["id"]] = color4(v) if t == "color" else [float(x) for x in v] if t == "point" else [float(v)] if t != "text" else [0]
    return r


def vary(d, m, seed):
    """Random control values: (source uniform values, port overrides)."""
    rng = np.random.default_rng([seed, len(d["id"]), *d["id"].encode()])
    vals, over, ids = values(d), {}, {p["id"]: p for p in m["params"]}
    for q in d["params"]:
        base = "p_" + re.sub(r"_+", "_", re.sub(r"\W", "", q["id"]))[:24].strip("_")
        cut = lambda t: "p_" + re.sub(r"_+", "_", re.sub(r"\W", "", q["id"] + t))[:24].strip("_")  # noqa: E731
        if q["type"] == "point" and cut("X") in ids and cut("Y") in ids:
            v = []
            for i in (cut("X"), cut("Y")):
                x = ids[i]["default"] + 0.35 * (rng.uniform(ids[i]["min"], ids[i]["max"]) - ids[i]["default"])
                over[i] = x
                v.append(float(x))
            vals[q["id"]] = v
            continue
        p = ids.get(base)
        if p is None or q["type"] == "text":
            continue
        if p["type"] in ("float", "angle"):
            x = float(p["default"] + 0.5 * (rng.uniform(p["min"], p["max"]) - p["default"]))
            vals[q["id"]] = [x]
        elif p["type"] == "bool":
            x = bool(rng.integers(2))
            vals[q["id"]] = [float(x)]
        elif p["type"] == "enum":
            x = int(rng.integers(len(p["options"])))
            vals[q["id"]] = [float(x)]
        elif p["type"] == "point":
            x = [float(z) for z in rng.uniform(0.2, 0.8, 2)]
            vals[q["id"]] = x
        elif p["type"] == "color":
            x = "#%02X%02X%02X" % tuple(int(z) for z in rng.integers(0, 256, 3))
            vals[q["id"]] = color4(x)
        else:
            continue
        over[base] = x
    return vals, over


def render_skia(d, tex, vals):
    known = {"size": [W, H], "screen": [0, 0, W, H], "time": [TIME], "layer": [W, H],
             "fromLayer": [1, 0, 0, 0, 1, 0, 0, 0, 1], "toLayer": [1, 0, 0, 0, 1, 0, 0, 0, 1],
             "orient": [1, 0, 0, 0, 1, 0, 0, 0, 1], "pixel": [1.0], "sourceInset": [0.0]}
    if any("blur" in x or "when" in x for x in d.get("passes", [])):
        return None
    n = int(vals[d["repeat"]][0] + 0.5) if d.get("repeat") else 1
    image = SK_SRC
    stages = d.get("passes", []) + ([{"sksl": d["sksl"]}] if d.get("sksl") else [])
    for _ in range(n):
        targets = {}
        if any("shader blurred" in x["sksl"] for x in stages):
            sigma = vals["blur"][0] / 3
            surf = skia.Surface.MakeRaster(skia.ImageInfo.Make(W, H, skia.kRGBA_F16_ColorType, skia.kPremul_AlphaType))
            surf.getCanvas().drawImage(image, 0, 0, skia.SamplingOptions(), skia.Paint(
                ImageFilter=skia.ImageFilters.Blur(sigma, sigma)))
            targets["blurred"] = surf.makeImageSnapshot()
        for k, x in enumerate(stages):
            src = re.sub(r"^\s*#version[^\n]*\n", "", x["sksl"])
            # skia-python has no matrix setter; the matrices are constant here anyway.
            src = re.sub(r"\buniform\s+(?:float|half)3x3\s+(\w+)\s*;",
                         lambda m: "const float3x3 " + m.group(1) + " = float3x3(" +
                         ",".join(f"{float(z)}" for z in known[m.group(1)]) + ");", src)
            eff = skia.RuntimeEffect.MakeForShader(src)
            if not isinstance(eff, skia.RuntimeEffect):
                eff = eff[0] if isinstance(eff, tuple) else eff.effect
            b = skia.RuntimeEffectBuilder(eff)
            clean = re.sub(r"//[^\n]*", "", src)
            for m in re.finditer(r"\buniform\s+(\w+)\s+([^;]+);", clean):
                for name in (z.strip() for z in m.group(2).split(",")):
                    if m.group(1) == "shader":
                        im = image if name == "image" else targets.get(name) or tex.get(name)
                        b.setChild(name, sk_shader(im) if im else skia.Shaders.Color(0))
                        continue
                    v = vals.get(name, known.get(name))
                    t = m.group(1)
                    if t == "int":
                        b.setUniform(name, int(np.floor(v[0] + 0.5)))
                    else:
                        size = {"float": 1, "half": 1, "2": 2, "3": 3, "4": 4}[t if t in ("float", "half") else t[-1]]
                        v = v[:size]
                        b.setUniform(name, v[0] if size == 1 else skia.V2(*v) if size == 2 else skia.V3(*v) if size == 3 else skia.V4(*v))
            surf = skia.Surface.MakeRaster(skia.ImageInfo.Make(W, H, skia.kRGBA_F16_ColorType, skia.kPremul_AlphaType))
            p = skia.Paint(Shader=b.makeShader())
            p.setBlendMode(skia.BlendMode.kSrc)
            surf.getCanvas().drawPaint(p)
            im = surf.makeImageSnapshot()
            if k < len(stages) - 1:
                targets[x["target"]] = im
            else:
                image = im
    a = image.toarray(colorType=skia.kRGBA_8888_ColorType).astype(np.float32) / 255
    return a  # toarray gives straight alpha


class GL:
    def __init__(self):
        self.ctx = moderngl.create_standalone_context(backend="egl", require=450)
        self.src = self.tex(SRC.astype(np.float32))
        self.vs = ("#version 450\nlayout(location=0) out vec2 v_uv;\nvoid main(){ vec2 p=vec2((gl_VertexID<<1)&2, gl_VertexID&2);"
                   " v_uv=p; gl_Position=vec4(p*2.0-1.0,0.0,1.0); }")

    def tex(self, arr, repeat=False):
        t = self.ctx.texture((arr.shape[1], arr.shape[0]), 4, arr.tobytes(), dtype="f4" if arr.dtype == np.float32 else "f1")
        self.border(t)
        return t

    def border(self, t):
        t.filter = (moderngl.LINEAR, moderngl.LINEAR)
        t.repeat_x = t.repeat_y = False
        s = self.ctx.sampler(border_color=(0.0, 0.0, 0.0, 0.0), filter=(moderngl.LINEAR, moderngl.LINEAR), texture=t)
        t.extra = s

    def render(self, folder, m, time_s=TIME, overrides=None):
        block = np.zeros((4 + 256, 4), np.float32)
        block[0] = (W, H, 1 / W, 1 / H)
        block[1] = (time_s, time_s * 30, 30, 0)
        block[2] = (W, H, 1, 1)
        block[3] = (0, 0, W, H)
        for i, p in enumerate(m["params"]):
            v = (overrides or {}).get(p["id"], p.get("default", 0))
            if p["type"] == "color":
                c = [int(v[k:k + 2], 16) / 255 for k in range(1, len(v), 2)]
                block[4 + i] = c + [1.0] * (4 - len(c))
            elif p["type"] == "point":
                block[4 + i][:2] = v
            elif p["type"] == "angle":
                block[4 + i][0] = np.radians(v)
            else:
                block[4 + i][0] = float(v)
        ubo = self.ctx.buffer(block.tobytes())
        ubo.bind_to_uniform_block(12)
        files = {n: self.tex(np.asarray(Image.open(folder / t["file"]).convert("RGBA"))) for n, t in m.get("textures", {}).items()}
        targets, out, junk = {}, None, [ubo, *files.values()]
        for k, pas in enumerate(m["passes"]):
            prog = self.ctx.program(vertex_shader=self.vs, fragment_shader=compile_check.source(folder, m, k))
            s = pas.get("scale", 1)
            t = self.ctx.texture((max(1, int(W * s)), max(1, int(H * s))), 4, dtype="f2" if k < len(m["passes"]) - 1 else "f4")
            self.border(t)
            fbo = self.ctx.framebuffer([t])
            fbo.use()
            binds = [self.src] + [targets[v] for v in pas.get("inputs", {}).values()] + list(files.values())
            for i, b in enumerate(binds):
                b.use(i)
                b.extra.use(i)
            vao = self.ctx.vertex_array(prog, [])
            vao.render(moderngl.TRIANGLES, vertices=3)
            if "target" in pas:
                targets[pas["target"]] = t
            else:
                out = np.frombuffer(t.read(), np.float32).reshape(H, W, 4).copy()
            junk += [prog, t, fbo, vao]
        for j in junk:
            j.release()
        return out


def main():
    ap = argparse.ArgumentParser()
    for a in ("--maki", "--tm", "--ports", "--report", "--out"):
        ap.add_argument(a, required=True)
    ap.add_argument("--shard", default="0/1")
    ap.add_argument("--vary", type=int)
    ap.add_argument("--only")
    a = ap.parse_args()
    si, sn = map(int, a.shard.split("/"))
    src = {f"{p}/{d['id']}": d for p, d in port_sksl.load(a.maki, a.tm)}
    rep = json.load(open(a.report))["ported"][si::sn]
    if a.only:
        rep = [r for r in rep if re.search(a.only, r[0])]
    out = Path(a.out)
    out.mkdir(exist_ok=True, parents=True)
    gl = GL()
    res = []
    for key, name, pid, folder in rep:
        d, f = src[key], Path(a.ports) / folder
        m = json.loads((f / "plugin.json").read_text())
        row = {"key": key, "folder": folder}
        try:
            t0 = time.time()
            vals, over = vary(d, m, a.vary) if a.vary else (values(d), None)
            g = gl.render(f, m, overrides=over)
            row["ms"] = round((time.time() - t0) * 1000)
            gp = g.copy()
            row["finite"] = bool(np.isfinite(g).all())
            gp = np.nan_to_num(gp)
            row["changed"] = round(float(np.abs(gp - SRC).mean()), 4)
            tex = {}
            for k, v in (d.get("images") or {}).items():
                if not v.endswith((".png", ".jpg", ".webp")):
                    im = Image.open(__import__("io").BytesIO(base64.b64decode(v))).convert("RGBA")
                    tex[k] = to_skia(np.asarray(im).astype(np.float32) / 255)
            s = render_skia(d, tex, vals)
            if s is None:
                row["skia"] = "n/a"
            else:
                A, B = gp.copy(), s.copy()
                A[..., :3] *= A[..., 3:]
                B[..., :3] *= B[..., 3:]
                diff = np.abs(A - B)
                row["mae"] = round(float(diff.mean()), 5)
                pair = np.concatenate([B, A], 1)
                Image.fromarray((np.clip(pair[..., :3], 0, 1) * 255).astype(np.uint8)).save(out / f"{folder}.png")
        except Exception as e:  # noqa: BLE001
            row["error"] = f"{type(e).__name__}: {e}"[:300]
        res.append(row)
    json.dump(res, open(out / f"result{si}.json", "w"), indent=0)


if __name__ == "__main__":
    main()
