#!/usr/bin/env python3
"""Render regression: original AUREA plugins vs converted AbsentMotion JSON.

Generalises tools/render_compare.py (the representative-5 prototype) to the
whole converted corpus. The original is rendered with the catalog's offline
renderer (aurea-plugins/tools/render_qa.py Renderer, moderngl/llvmpipe);
the converted effect's SkSL is turned back into GLSL by a mechanical shim
and rendered on the same scenes/defaults. This verifies that conversion
preserves shader logic, parameter wiring and defaults. It does NOT verify
Skia compilation (tools/sksl_check.mjs does that) or on-device rendering.

Accepted converted formats (converter is still evolving; both the
prototype format in effects/*.json and the announced corpus format work):
  {id, name, params[], presets[], passes[{target, scale, inputs, sksl}],
   x-compat{...}}
  - passes[].inputs: list of target names (uniform name == target name,
    prototype) OR dict {uniformName: targetName} (corpus). Dict values may
    also be {"target": name}.
  - params[]: type float/switch/choice/color/point (prototype) or the
    original AUREA types float/int/angle/bool/enum/color/point/curve/
    gradient/layerImage/layer. A param may carry "uniformName" when the
    shader uniform differs from the param id; "unit": "deg" marks angles.
  - x-compat may carry layerInputs[], textures{}, and a source hint
    (sourceDir/sourcePath/originalDir) pointing at the original plugin
    folder; otherwise the original is found by indexing the catalog's
    plugin.json ids (docs/, dist/, source-archive/ snapshots excluded).
  Anything else (unknown param type, unbound uniform, missing texture...)
  is stubbed generically and recorded in the row's "warnings" instead of
  aborting the run, so format drift shows up in the report, not as a crash.

Stubs, mirroring render_qa.py's offline semantics:
  layerImage -> transparent blank, <id>_connected = 0
  history shader -> the source scene; audio spectrum -> blank, audio
  scalars -> 0; curve -> identity LUT, gradient -> grey-ramp LUT (or the
  default stops when parseable), bound if declared as uniform shader;
  blurred/backdrop host inputs -> source scene (approximation, warned);
  any other declared-but-unbound shader uniform -> blank, scalar -> 0.

Usage:
  python3 tools/render_regression.py                 # sample of 20, 320x180
  python3 tools/render_regression.py --all           # whole corpus (slow)
  python3 tools/render_regression.py --count 100 --size 480x270
  python3 tools/render_regression.py --id community.sxfx.glow --id ... 
  python3 tools/render_regression.py --from-sksl-report render/sksl.json \
      --category bool-uniform                        # one failure class
Options: --converted DIR (default ../converted else ../effects),
  --catalog DIR (default ~/workspace/aurea-plugins), --scenes black,sunset,
  --seed N, --out DIR (default ../render/regression), --top-images K.
"""
import argparse, hashlib, json, math, re, sys, time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
PROTO = HERE.parent

# GLSL reserved words that are legal SkSL identifiers. Renaming them in the
# shim is a shim adaptation, not a converter fix: sksl_check.mjs is what
# judges SkSL validity. Uniform binding applies the same rename.
GLSL_RESERVED = ["sample", "filter", "smooth", "patch", "subroutine",
                 "common", "partition", "active", "asm", "class", "union",
                 "typedef", "template", "this", "goto", "inline",
                 "noinline", "volatile", "public", "static", "extern",
                 "external", "interface", "long", "short", "fixed",
                 "unsigned", "superp", "input", "output", "namespace",
                 "using", "row_major"]
RESERVED_RE = re.compile(r"\b(" + "|".join(GLSL_RESERVED) + r")\b")


def shim_name(name):
    return name + "_shim" if name in GLSL_RESERVED else name


def sksl_to_glsl(sksl):
    """Mechanical SkSL -> GLSL 4.50 (extends render_compare.py's shim)."""
    s = sksl
    s = s.replace("layout(color) uniform half4", "uniform vec4")
    s = re.sub(r"layout\([^)]*\)\s*(?=uniform)", "", s)  # other layouts
    s = re.sub(r"\bshader\b", "sampler2D", s)
    # name.eval(expr) -> textureLod(name, (expr)/size, 0.0), balanced parens
    out, i = "", 0
    while True:
        m = re.search(r"(\w+)\.eval\(", s[i:])
        if not m:
            out += s[i:]
            break
        j = i + m.start()
        out += s[i:j]
        depth, k = 0, i + m.end() - 1
        while k < len(s):
            if s[k] == "(":
                depth += 1
            elif s[k] == ")":
                depth -= 1
                if depth == 0:
                    break
            k += 1
        expr = s[i + m.end():k]
        out += f"textureLod({m.group(1)}, ({expr}) / size, 0.0)"
        i = k + 1
    s = out
    for a, b in [("float2x2", "mat2"), ("float3x3", "mat3"),
                 ("float4x4", "mat4"), ("float2", "vec2"),
                 ("float3", "vec3"), ("float4", "vec4"),
                 ("int2", "ivec2"), ("int3", "ivec3"), ("int4", "ivec4"),
                 ("bool2", "bvec2"), ("bool3", "bvec3"), ("bool4", "bvec4"),
                 ("half4", "vec4"), ("half3", "vec3"), ("half2", "vec2"),
                 ("half", "float")]:
        s = re.sub(rf"\b{a}\b", b, s)
    s = RESERVED_RE.sub(r"\1_shim", s)
    # Entry point: half4/vec4 main(float2 xy) or main()
    s = re.sub(r"\bvec4\s+main\s*\(\s*vec2\s+(\w+)\s*\)",
               r"vec4 sksl_main(vec2 \1)", s)
    s = re.sub(r"\bvec4\s+main\s*\(\s*\)",
               "vec4 sksl_main(vec2 xy)", s)
    header = ("#version 450\nlayout(location=0) in vec2 v_uv;"
              "layout(location=0) out vec4 o_color;\n")
    return header + s + "\nvoid main(){o_color=sksl_main(v_uv*size);}\n"


UNIFORM_RE = re.compile(
    r"^\s*uniform\s+(\w+)\s+(\w+)\s*(\[[^\]]*\])?\s*;", re.M)


def declared_uniforms(glsl):
    """{name: (type, is_array)} for top-level uniform declarations."""
    return {m.group(2): (m.group(1), bool(m.group(3)))
            for m in UNIFORM_RE.finditer(glsl)}


def pass_inputs(ps):
    """Normalise passes[].inputs to [(uniformName, targetName)]."""
    inp = ps.get("inputs") or []
    if isinstance(inp, dict):
        out = []
        for uname, tgt in inp.items():
            if isinstance(tgt, dict):
                tgt = tgt.get("target") or tgt.get("name")
            out.append((uname, tgt))
        return out
    return [(name, name) for name in inp]  # prototype list form


def param_uniform_name(p):
    return p.get("uniformName") or p.get("uniform") or p["id"]


def param_value(p, orig_param, rq, warnings):
    """Converted param default -> shader uniform value (or None to stub).

    Interpretation follows the converted param's own type/unit so that
    converter default/unit bugs surface as pixel differences. The original
    manifest is only consulted when the converted type is ambiguous
    (float with no unit for an original angle), and that is warned.
    """
    t, v = p.get("type"), p.get("default")
    if t in ("float", "int", "enum", "choice"):
        if p.get("unit") == "deg":
            return math.radians(float(v or 0))
        if (t == "float" and orig_param and orig_param.get("type") == "angle"
                and "unit" not in p):
            warnings.append(f"angle-unit-missing:{p['id']}")
            return math.radians(float(v or 0))
        return float(v or 0)
    if t == "angle":
        return math.radians(float(v or 0))
    if t in ("bool", "switch"):
        return 1.0 if v else 0.0
    if t == "point":
        xy = v if isinstance(v, (list, tuple)) and len(v) >= 2 else (0.5, 0.5)
        return (float(xy[0]), float(xy[1]))
    if t == "color":
        if isinstance(v, str):
            return rq.srgb_hex_to_linear(v)
        if isinstance(v, (list, tuple)):
            return tuple(float(x) for x in (list(v) + [1.0])[:4])
        return (1.0, 1.0, 1.0, 1.0)
    return None  # curve/gradient/layerImage/layer/unknown: stubbed by caller


# ------------------------------------------------------------ catalog
def index_catalog(catalog):
    """id -> original plugin folder. Snapshot trees are excluded; on
    duplicate ids the shallowest path wins (claude-src/plugins over
    nested work dirs) and the duplicate is counted."""
    index, dups = {}, 0
    skip = {"docs", "dist", "source-archive", "tools", ".vendor",
            "node_modules", ".git"}
    for pj in catalog.rglob("plugin.json"):
        rel = pj.relative_to(catalog)
        if skip & set(rel.parts):
            continue
        try:
            m = json.loads(pj.read_text())
        except Exception:
            continue
        pid = m.get("id")
        if not pid:
            continue
        folder = pj.parent
        if pid in index:
            dups += 1
            if len(folder.parts) >= len(index[pid].parts):
                continue
        index[pid] = folder
    return index, dups


def original_folder(eff, index, catalog):
    xc = eff.get("x-compat") or {}
    for key in ("sourceDir", "sourcePath", "originalDir", "originalPath"):
        hint = xc.get(key) or eff.get(key)
        if hint:
            p = Path(hint).expanduser()
            if not p.is_absolute():
                p = catalog / p
            if (p / "plugin.json").exists():
                return p, f"x-compat.{key}"
    if eff.get("id") in index:
        return index[eff["id"]], "catalog-id"
    return None, None


def lut_texture(r, moderngl, kind, default):
    """256x1 float LUT: identity for curve, grey ramp / default stops
    for gradient. Matches render_qa.py's identity/grey stubs."""
    t = np.linspace(0, 1, 256, dtype=np.float32)
    if kind == "gradient":
        stops = None
        if isinstance(default, list) and default and \
                isinstance(default[0], dict):
            try:
                stops = sorted((float(s.get("pos", s.get("position", 0))),
                                s.get("color", "#ffffff")) for s in default)
            except Exception:
                stops = None
        if stops:
            import render_qa as rq
            cols = np.array([rq.srgb_hex_to_linear(c) for _, c in stops],
                            dtype=np.float32)
            pos = np.array([p for p, _ in stops], dtype=np.float32)
            arr = np.stack([np.interp(t, pos, cols[:, ch])
                            for ch in range(4)], -1)
        else:
            arr = np.stack([t, t, t, np.ones_like(t)], -1)
    else:  # curve identity; default control points are not evaluated
        arr = np.stack([t, t, t, np.ones_like(t)], -1)
    tex = r.ctx.texture((256, 1), 4, dtype="f4")
    tex.filter = (moderngl.LINEAR, moderngl.LINEAR)
    tex.write(np.ascontiguousarray(arr[None], dtype=np.float32).tobytes())
    return tex


# ------------------------------------------------------- converted side
def render_converted(r, rq, moderngl, eff, orig_manifest, orig_folder,
                     scene_name, layer):
    """Returns (image HxWx4 float, warnings). Raises on compile failure."""
    lw, lh = layer
    warnings = []
    src_img = rq.scene(scene_name, lw, lh)
    src = r.ctx.texture((lw, lh), 4, dtype="f4")
    src.filter = (moderngl.LINEAR, moderngl.LINEAR)
    src.write(np.ascontiguousarray(src_img, dtype=np.float32).tobytes())
    orig_params = {p["id"]: p for p in orig_manifest.get("params") or []}
    xc = eff.get("x-compat") or {}
    layer_inputs = {li["id"]: li for li in xc.get("layerInputs") or []}
    # Params that exist only in the original (layerImage/layer/curve/
    # gradient dropped from converted params) still need stubs.
    conv_params = list(eff.get("params") or [])
    conv_ids = {p["id"] for p in conv_params}
    for pid, op in orig_params.items():
        if pid not in conv_ids and op.get("type") in (
                "layerImage", "layer", "curve", "gradient"):
            conv_params.append({"id": pid, "type": op["type"],
                                "default": op.get("default")})
    targets, result, owned = {}, None, []
    try:
        for idx, ps in enumerate(eff.get("passes") or []):
            if not isinstance(ps.get("sksl"), str):
                raise ValueError(f"pass {idx} has no sksl string")
            scale = float(ps.get("scale") or 1.0)
            pw, ph = max(1, round(lw * scale)), max(1, round(lh * scale))
            frag = sksl_to_glsl(ps["sksl"])
            key = ("conv", eff.get("id"), idx,
                   hashlib.md5(frag.encode()).hexdigest()[:8])
            prog = r._program(key, frag)  # raises on GLSL compile error
            decl = declared_uniforms(frag)
            tex = r.ctx.texture((pw, ph), 4, dtype="f4")
            tex.filter = (moderngl.LINEAR, moderngl.LINEAR)
            fbo = r.ctx.framebuffer(color_attachments=[tex])
            fbo.use()
            r.ctx.viewport = (0, 0, pw, ph)
            unit, samplers, bound = [0], [], set()

            def bind(name, texture):
                gname = shim_name(name)
                if gname in prog and decl.get(gname, (None,))[0] == "sampler2D":
                    prog[gname].value = unit[0]
                    smp = r.ctx.sampler(
                        repeat_x=False, repeat_y=False,
                        filter=(moderngl.LINEAR, moderngl.LINEAR),
                        border_color=(0.0, 0.0, 0.0, 0.0), texture=texture)
                    smp.use(unit[0])
                    samplers.append(smp)
                    bound.add(gname)
                unit[0] += 1

            def setu(name, value):
                gname = shim_name(name)
                if gname not in prog or gname in bound:
                    return
                utype, is_array = decl.get(gname, (None, False))
                if utype == "sampler2D":
                    return
                try:
                    if utype == "bool":
                        prog[gname].value = bool(value)
                    elif utype in ("int", "uint"):
                        prog[gname].value = int(round(float(value)))
                    elif utype and utype.startswith(("vec", "ivec", "bvec")):
                        n = int(utype[-1])
                        vals = list(value) if isinstance(
                            value, (list, tuple)) else [value]
                        vals = (vals + [0.0] * n)[:n]
                        prog[gname].value = tuple(
                            bool(x) if utype.startswith("bvec") else
                            int(x) if utype.startswith("ivec") else float(x)
                            for x in vals)
                    elif is_array:
                        prog[gname].value = value
                    else:
                        prog[gname].value = float(value)
                    bound.add(gname)
                except Exception as e:
                    warnings.append(f"uniform-set-failed:{name}:{e}")

            # host inputs + pass graph
            for host in ("image", "aurea_source", "source"):
                bind(host, src)
            for host in ("blurred", "backdrop"):
                if shim_name(host) in decl:
                    warnings.append(f"host-input-approx:{host}=source")
                    bind(host, src)
            for uname, tgt in pass_inputs(ps):
                if tgt in targets:
                    bind(uname, targets[tgt])
                else:
                    warnings.append(f"pass-input-missing:{uname}->{tgt}")
                    bind(uname, r._blank)
            # declared file textures
            for name, tdef in (xc.get("textures") or {}).items():
                try:
                    bind(name, r._texture(orig_folder, tdef))
                except Exception as e:
                    warnings.append(f"texture-missing:{name}:{e}")
                    bind(name, r._blank)
            # parameters (converted defaults; uniformName honoured)
            for p in conv_params:
                uname = param_uniform_name(p)
                t = p.get("type")
                if t == "layerImage" or p["id"] in layer_inputs and \
                        layer_inputs[p["id"]].get("kind") == "layerImage":
                    bind(uname, r._blank)
                    setu(uname + "_connected", 0.0)
                elif t == "layer":
                    setu(uname, 0.0)
                    setu(uname + "_connected", 0.0)
                elif t in ("curve", "gradient"):
                    if shim_name(uname) in decl and \
                            decl[shim_name(uname)][0] == "sampler2D":
                        lut = lut_texture(r, moderngl, t, p.get("default"))
                        owned.append(lut)
                        bind(uname, lut)
                        setu(uname + "_connected", 1.0)
                    # else: shader defines its own function; nothing to set
                else:
                    v = param_value(p, orig_params.get(p["id"]), rq, warnings)
                    if v is None:
                        warnings.append(f"unknown-param-type:{p['id']}:{t}")
                        setu(uname, 0.0)
                    else:
                        setu(uname, v)
            for li_id, li in layer_inputs.items():
                if li.get("kind") == "layerImage":
                    bind(li_id, r._blank)
                    setu(li_id + "_connected", 0.0)
                else:
                    setu(li_id, 0.0)
            # engine / host uniforms
            setu("size", (float(pw), float(ph)))
            setu("time", 0.0)
            setu("u_frame", 0.0)
            setu("u_fps", 30.0)
            setu("u_resolution", (pw, ph, 1.0 / pw, 1.0 / ph))
            setu("u_region", (0.0, 0.0, float(lw), float(lh)))
            setu("u_layer", (float(lw), float(lh), 1.0 / lw, 1.0 / lh))
            # generic stubs for anything still unbound (history/audio/...)
            for gname, (utype, is_array) in decl.items():
                if gname in bound or gname not in prog:
                    continue
                low = gname.lower()
                if utype == "sampler2D":
                    if "history" in low:
                        bind(gname, src)  # render_qa: history == source
                    else:
                        if "audio" not in low:
                            warnings.append(f"unbound-shader-stub:{gname}")
                        bind(gname, r._blank)
                elif not is_array:
                    setu(gname, 0.0)
            vao = r.ctx.vertex_array(prog, [(r.vbo, "2f", "p")])
            vao.render(moderngl.TRIANGLES, vertices=3)
            raw = np.frombuffer(fbo.read(components=4, dtype="f4"),
                                dtype=np.float32).reshape(ph, pw, 4)
            result = np.flipud(raw).copy()
            vao.release()
            fbo.release()
            for smp in samplers:
                smp.release()
            if ps.get("target"):
                # flip into top-row-first texture for the next pass
                flip = ("#version 450\nlayout(location=0) in vec2 v_uv;"
                        "layout(location=0) out vec4 o;"
                        "layout(binding=0) uniform sampler2D t;"
                        "void main(){o=texture(t,v_uv);}")
                fprog = r._program(("__flip__",), flip)
                ftex = r.ctx.texture((pw, ph), 4, dtype="f4")
                ftex.filter = (moderngl.LINEAR, moderngl.LINEAR)
                ffbo = r.ctx.framebuffer(color_attachments=[ftex])
                ffbo.use()
                r.ctx.viewport = (0, 0, pw, ph)
                fprog["t"].value = 0
                fsmp = r.ctx.sampler(
                    repeat_x=False, repeat_y=False,
                    filter=(moderngl.LINEAR, moderngl.LINEAR),
                    border_color=(0.0, 0.0, 0.0, 0.0), texture=tex)
                fsmp.use(0)
                fvao = r.ctx.vertex_array(fprog, [(r.vbo, "2f", "p")])
                fvao.render(moderngl.TRIANGLES, vertices=3)
                fvao.release(); ffbo.release(); fsmp.release()
                targets[ps["target"]] = ftex
            tex.release()
    finally:
        src.release()
        for t in targets.values():
            t.release()
        for t in owned:
            t.release()
    if result is None:
        raise ValueError("effect has no passes")
    return result, sorted(set(warnings))


# ----------------------------------------------------------------- main
def edge_alpha(img):
    border = np.concatenate([img[0, :, 3], img[-1, :, 3],
                             img[:, 0, 3], img[:, -1, 3]])
    return float(border.min())


def clear_programs(r):
    """Bound moderngl program cache growth over thousands of effects."""
    for key, prog in list(r._progs.items()):
        if key == ("__flip__",):
            continue
        try:
            prog.release()
        except Exception:
            pass
        del r._progs[key]


def load_converted(converted_dir):
    rows = []
    for f in sorted(converted_dir.rglob("*.json")):
        try:
            eff = json.loads(f.read_text())
        except Exception as e:
            rows.append({"file": f, "eff": None, "error": f"parse: {e}"})
            continue
        if not isinstance(eff, dict) or not (eff.get("passes")
                                             or eff.get("sksl")):
            continue  # panel/audio, manifest/report JSON: not renderable
        if eff.get("sksl") and not eff.get("passes"):
            eff["passes"] = [{"target": None, "scale": 1.0,
                              "inputs": {}, "sksl": eff["sksl"]}]
        rows.append({"file": f, "eff": eff, "error": None})
    return rows


def select(rows, args):
    """--all / --id / sksl-report category / seeded sample of --count."""
    if args.id:
        want = set(args.id)
        return [r for r in rows if r["eff"] and
                (r["eff"].get("id") in want or
                 r["file"].stem in want)], f"id x{len(want)}"
    if args.from_sksl_report:
        rep = json.loads(Path(args.from_sksl_report).read_text())
        want = set()
        for f in rep.get("files") or []:
            for p in f.get("passes") or []:
                if not p.get("ok") and (not args.category or
                                        p.get("category") == args.category):
                    want.add(f.get("id"))
        sel = [r for r in rows if r["eff"] and r["eff"].get("id") in want]
        return sel, f"sksl-report category={args.category or 'any-fail'}"
    if args.all:
        return rows, "all"
    import random
    pool = sorted(rows, key=lambda r: (r["eff"] or {}).get("id") or
                  str(r["file"]))
    random.Random(args.seed).shuffle(pool)
    return pool[:args.count], f"sample count={args.count} seed={args.seed}"


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--converted", default=None)
    ap.add_argument("--catalog", default=str(
        Path.home() / "workspace/aurea-plugins"))
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--count", type=int, default=20)
    ap.add_argument("--id", action="append", default=[])
    ap.add_argument("--from-sksl-report", default=None)
    ap.add_argument("--category", default=None,
                    help="sksl_check error category to select")
    ap.add_argument("--scenes", default="black,sunset")
    ap.add_argument("--size", default="320x180")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", default=str(PROTO / "render" / "regression"))
    ap.add_argument("--top-images", type=int, default=8)
    args = ap.parse_args()

    converted = Path(args.converted).expanduser() if args.converted else (
        PROTO / "converted" if (PROTO / "converted").is_dir()
        else PROTO / "effects")
    catalog = Path(args.catalog).expanduser()
    scenes = [s.strip() for s in args.scenes.split(",") if s.strip()]
    layer = tuple(int(x) for x in args.size.lower().split("x"))
    out = Path(args.out).expanduser()
    out.mkdir(parents=True, exist_ok=True)

    sys.path.insert(0, str(catalog / "tools"))
    import render_qa as rq
    rq._ensure_display()
    import moderngl

    t0 = time.time()
    index, dups = index_catalog(catalog)
    t_index = time.time() - t0
    rows = load_converted(converted)
    selected, how = select(rows, args)
    print(f"converted: {len(rows)} renderable in {converted}; "
          f"catalog index {len(index)} ids ({dups} duplicates, "
          f"{t_index:.1f}s); selected {len(selected)} ({how}); "
          f"scenes={scenes} size={layer[0]}x{layer[1]} margin=0")

    r = rq.Renderer()
    print("renderer:", r.backend, r.info)
    results, sheets = [], []  # sheets: (mean_diff, slug, scene, orig, conv)
    t_render = time.time()
    for n, row in enumerate(selected, 1):
        eff, t_eff = row["eff"], time.time()
        base = {"file": str(row["file"].relative_to(converted))
                if row["file"].is_relative_to(converted) else str(row["file"]),
                "id": (eff or {}).get("id"), "name": (eff or {}).get("name")}
        if row["error"] or eff is None:
            results.append({**base, "status": "converted-parse-fail",
                            "error": row["error"]})
            continue
        folder, via = original_folder(eff, index, catalog)
        if folder is None:
            results.append({**base, "status": "original-not-found"})
            continue
        base["original"] = str(folder.relative_to(catalog)) \
            if folder.is_relative_to(catalog) else str(folder)
        base["originalVia"] = via
        try:
            manifest = json.loads((folder / "plugin.json").read_text())
        except Exception as e:
            results.append({**base, "status": "original-manifest-fail",
                            "error": str(e)[:300]})
            continue
        for scene_name in scenes:
            rec = {**base, "scene": scene_name}
            try:
                orig, _ = r.render(folder, {}, scene_name,
                                   layer=layer, margin=0)
                rec["orig"] = {"compile": "ok",
                               "edgeAlpha": edge_alpha(orig),
                               "nan": int(np.isnan(orig).sum())}
            except Exception as e:
                rec.update(status="original-render-fail",
                           error=str(e)[:400])
                results.append(rec)
                continue
            try:
                conv, warnings = render_converted(
                    r, rq, moderngl, eff, manifest, folder,
                    scene_name, layer)
            except Exception as e:
                rec.update(status="converted-compile-fail",
                           error=str(e)[:400])
                results.append(rec)
                continue
            rec["warnings"] = warnings
            rec["conv"] = {"compile": "ok", "edgeAlpha": edge_alpha(conv),
                           "nan": int(np.isnan(conv).sum()),
                           "inf": int(np.isinf(conv).sum()),
                           "shape": list(conv.shape)}
            if conv.shape != orig.shape:
                rec["status"] = "shape-mismatch"
                rec["origShape"] = list(orig.shape)
            else:
                diff = np.abs(orig - conv)
                rec["status"] = "ok"
                rec["meanAbsDiff"] = float(diff.mean())
                rec["maxAbsDiff"] = float(diff.max())
                rec["pctPixelsOver1_255"] = float(
                    (diff.max(axis=2) > 1 / 255).mean() * 100)
                rec["pctPixelsOver0_05"] = float(
                    (diff.max(axis=2) > 0.05).mean() * 100)
                sheets.append((rec["meanAbsDiff"], base["id"], scene_name,
                               orig, conv))
            results.append(rec)
        if len(r._progs) > 60:
            clear_programs(r)
        if n % 25 == 0 or n == len(selected):
            el = time.time() - t_render
            print(f"  {n}/{len(selected)} effects, {el:.1f}s "
                  f"({el / n:.2f}s/effect)")
        results[-1]["effectSeconds"] = round(time.time() - t_eff, 3) \
            if results else None

    elapsed = time.time() - t_render
    # comparison sheets for the largest differences
    sheets.sort(key=lambda s: -s[0])
    image_files = []
    for mean_diff, eid, scene_name, orig, conv in sheets[:args.top_images]:
        diff = np.abs(orig - conv)
        diff_vis = np.clip(diff * 4, 0, 1)
        diff_vis[..., 3] = 1.0  # opaque, else diff panel renders grey
        panels = [rq.to_srgb_u8(orig), rq.to_srgb_u8(conv),
                  rq.to_srgb_u8(diff_vis)]
        sheet = np.concatenate(panels, axis=1)
        im = Image.fromarray(sheet)
        d = ImageDraw.Draw(im)
        w = orig.shape[1]
        for i, label in enumerate(("original", "converted", "diff x4")):
            d.rectangle([i * w, 0, i * w + 92, 14], fill=(0, 0, 0))
            d.text((i * w + 3, 2), label, fill=(255, 255, 0))
        slug = re.sub(r"[^A-Za-z0-9_.-]+", "_", str(eid))
        fn = out / f"compare-{slug}-{scene_name}.png"
        im.save(fn)
        image_files.append(str(fn))

    ok = [x for x in results if x.get("status") == "ok"]
    by_status = {}
    for x in results:
        by_status[x["status"]] = by_status.get(x["status"], 0) + 1
    warn_counts = {}
    for x in results:
        for w in x.get("warnings") or []:
            k = w.split(":")[0]
            warn_counts[k] = warn_counts.get(k, 0) + 1
    report = {
        "tool": "render_regression.py",
        "convertedDir": str(converted), "catalogDir": str(catalog),
        "selection": how, "scenes": scenes, "size": list(layer),
        "margin": 0, "renderer": f"{r.backend} {r.info}",
        "corpusRenderable": len(rows), "selectedEffects": len(selected),
        "indexSeconds": round(t_index, 2),
        "renderSeconds": round(elapsed, 2),
        "secondsPerEffect": round(elapsed / max(len(selected), 1), 3),
        "estimatedFullCorpusSeconds": round(
            elapsed / max(len(selected), 1) * len(rows), 1),
        "byStatus": by_status, "warningCounts": warn_counts,
        "meanOfMeanAbsDiff": float(np.mean(
            [x["meanAbsDiff"] for x in ok])) if ok else None,
        "worst": sorted(ok, key=lambda x: -x["meanAbsDiff"])[:20],
        "images": image_files, "results": results,
    }
    report_path = out / "render-regression-report.json"
    report_path.write_text(json.dumps(report, indent=1, default=str))
    print(f"\nstatus: {by_status}")
    if warn_counts:
        print(f"warnings: {warn_counts}")
    print(f"render {elapsed:.1f}s for {len(selected)} effects "
          f"({report['secondsPerEffect']}s/effect, scenes={len(scenes)}); "
          f"full corpus est. {report['estimatedFullCorpusSeconds']}s")
    for x in report["worst"][:10]:
        print(f"  diff mean={x['meanAbsDiff']:.3e} max={x['maxAbsDiff']:.3e} "
              f"{x['id']} [{x['scene']}] edgeAlpha conv="
              f"{x['conv']['edgeAlpha']:.3f} nan={x['conv']['nan']}")
    for x in results:
        if x["status"] not in ("ok",):
            print(f"  {x['status']}: {x.get('id')} [{x.get('scene','-')}] "
                  f"{(x.get('error') or '')[:160]}")
    print(f"report: {report_path}")
    print(f"images: {len(image_files)} in {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
