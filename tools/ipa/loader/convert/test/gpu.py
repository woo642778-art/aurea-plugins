"""Runs a converted plugin (linear colour, any kind of input) with OpenGL, the way AUREA does."""
import sys
from pathlib import Path

import moderngl
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import compile_check  # noqa: E402

W, H, TIME = 192, 128, 1.3


def dec(c):
    a = np.abs(c)
    return np.sign(c) * np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)


def enc(c):
    a = np.abs(c)
    return np.sign(c) * np.where(a <= 0.0031308, a * 12.92, 1.055 * np.maximum(a, 1e-9) ** (1 / 2.4) - 0.055)


def card(k=0, hole=False):
    """Straight-alpha display-colour test picture."""
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    u, v = (x + 0.5) / W, (y + 0.5) / H
    if k:
        img = np.stack([0.9 - 0.7 * v, 0.25 + 0.5 * u, 0.2 + 0.7 * (1 - u) * v, np.ones_like(u)], -1)
        img[np.abs(u - v * W / H * 0.6) < 0.05] = (0.95, 0.95, 0.9, 1)
    else:
        img = np.stack([0.12 + 0.8 * u, 0.2 + 0.6 * v, 0.85 - 0.6 * u * v, np.ones_like(u)], -1)
        img[np.hypot((u - 0.33) * W / H, v - 0.42) < 0.2] = (0.98, 0.8, 0.25, 1)
        img[(abs(u - 0.7) < 0.12) & (abs(v - 0.6) < 0.16)] = (0.1, 0.12, 0.4, 1)
        img[((x // 8 + y // 8) % 2 == 0) & (v > 0.86)] = (1, 1, 1, 1)
    if hole:
        img[np.hypot((u - 0.85) * W / H, v - 0.2) < 0.12] = 0
    return img.astype(np.float32)


class GPU:
    def __init__(self):
        self.ctx = moderngl.create_standalone_context(backend="egl", require=450)
        self.vs = ("#version 450\nlayout(location=0) out vec2 v_uv;\nvoid main(){ vec2 p=vec2((gl_VertexID<<1)&2, gl_VertexID&2);"
                   " v_uv=p; gl_Position=vec4(p*2.0-1.0,0.0,1.0); }")

    def tex(self, a, nearest=False):
        a = np.ascontiguousarray(a)
        t = self.ctx.texture((a.shape[1], a.shape[0]), 4, a.tobytes(), dtype="f4" if a.dtype == np.float32 else "f1")
        return self.wrap(t, nearest)

    def wrap(self, t, nearest=False):
        f = (moderngl.NEAREST,) * 2 if nearest else (moderngl.LINEAR,) * 2
        t.filter = f
        t.extra = self.ctx.sampler(border_color=(0.0,) * 4, filter=f, texture=t)
        return t

    @staticmethod
    def light(img):
        """Straight display colour to the linear premultiplied values AUREA hands to a linear plugin."""
        return np.concatenate([dec(img[..., :3]) * img[..., 3:], img[..., 3:]], -1).astype(np.float32)

    def render(self, folder, m, src, over=None, layers=None, time=TIME):
        """Returns straight display colour. layers: param id -> picture."""
        folder, over, layers = Path(folder), over or {}, layers or {}
        b = np.zeros((4 + 1024, 4), np.float32)
        b[0] = (W, H, 1 / W, 1 / H)
        b[1] = (time, round(time * 30), 30, 0)
        b[2] = (W, H, 1, 1)
        b[3] = (0, 0, W, H)
        for i, p in enumerate(m["params"]):
            v = over.get(p["id"], p.get("default", 0))
            if p["type"] == "color":
                c = [int(v[k:k + 2], 16) / 255 for k in range(1, len(v), 2)] if isinstance(v, str) else list(v)
                b[4 + i] = [*dec(np.array(c[:3])), *(c[3:] or [1.0])]
            elif p["type"] == "point":
                b[4 + i][:2] = v
            elif p["type"] == "angle":
                b[4 + i][0] = np.radians(v)
            elif p["type"] == "layerImage":
                b[4 + i][0] = p["id"] in layers
            else:
                b[4 + i][0] = float(v)
        ubo = self.ctx.buffer(b.tobytes())
        ubo.bind_to_uniform_block(12)
        s = self.tex(self.light(src))
        files = [self.tex(np.asarray(Image.open(folder / t["file"]).convert("RGBA")), t.get("filter") == "nearest") for t in m.get("textures", {}).values()]
        extra = []
        if "audio" in m.get("uses", []):
            extra.append(self.tex(np.tile(np.linspace(1, 0.1, 64, dtype=np.float32)[None, :, None], (1, 1, 4))))
        if "history" in m.get("uses", []):
            extra.append(s)
        extra += [self.tex(self.light(layers[p["id"]])) if p["id"] in layers else s for p in m["params"] if p["type"] == "layerImage"]
        junk, targets, out = [ubo, s, *files, *[e for e in extra if e is not s]], {}, None
        for k, q in enumerate(m["passes"]):
            prog = self.ctx.program(vertex_shader=self.vs, fragment_shader=compile_check.source(folder, m, k))
            z, last = q.get("scale", 1), "target" not in q
            t = self.wrap(self.ctx.texture((max(1, int(W * z)), max(1, int(H * z))), 4, dtype="f4" if last else "f2"))
            fbo = self.ctx.framebuffer([t])
            fbo.use()
            for i, x in enumerate([s] + [targets[v] for v in q.get("inputs", {}).values()] + files + extra):
                x.use(i)
                x.extra.use(i)
            vao = self.ctx.vertex_array(prog, [])
            vao.render(moderngl.TRIANGLES, vertices=3)
            if last:
                out = np.frombuffer(t.read(), np.float32).reshape(H, W, 4).copy()
            else:
                targets[q["target"]] = t
            junk += [prog, t, fbo, vao]
        for j in junk:
            j.release()
        a = out[..., 3:]
        return np.concatenate([enc(out[..., :3] / np.where(a > 0, a, 1)), a], -1)
