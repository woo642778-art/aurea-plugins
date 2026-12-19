#!/usr/bin/env python3
"""Regenerate the 9 Satori plugins in claude-src/Satori_Plugins_Bundle/.
Run from tools/batches/:  python3 claude_satori.py [slug ...]
Research: docs/research/claude_satori.md. Original Satori controls first
(exact names/order from aescripts rundowns), extensions next, common
finishing section (other_b_common.COMMON_PARAMS) last. Own maths throughout.
"""
import json
import re
from pathlib import Path

from other_b_common import (F, I, B, E, C, P, A, COMMON_PARAMS, OWN_COMMON,
                            OWN_FINISH, SHARED, preset)  # noqa: F401

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "claude-src" / "Satori_Plugins_Bundle"


def L(i, label):
    return {"id": i, "type": "layerImage", "label": label}


CHAN_OPTS = ["Luma", "RGB", "Red", "Green", "Blue", "Alpha"]
CURVE_OPTS = ["Linear Ramp Up", "Linear Ramp Down", "Sine Half Phase",
              "Sine Quarter Phase", "Triangle", "Sine Full Phase",
              "Exponential Up", "Exponential Down"]
DIR_OPTS = ["Down", "Up", "Right", "Left"]
EDGE_OPTS = ["Transparent", "Repeat Last", "Wrap Around", "Mirror"]

# Own helpers prepended to every pass (after shared.glsl + OWN_COMMON).
ST_COMMON = r"""
int st_i(float q_v) { return int(floor(q_v + 0.5)); }
// Satori luminosity curve: phase in degrees, smoothness shapes the ends,
// floor is the minimum output. Types match CURVE_OPTS order.
float st_curve(float q_x, float q_type, float q_phase, float q_smooth,
               float q_floor) {
    float q_t = fract(q_x + q_phase / 360.0);
    int q_m = st_i(q_type);
    float q_y = q_t;
    if (q_m == 1) q_y = 1.0 - q_t;
    else if (q_m == 2) q_y = 0.5 - 0.5 * cos(q_t * 6.2831853);
    else if (q_m == 3) q_y = sin(q_t * 1.5707963);
    else if (q_m == 4) q_y = 1.0 - abs(2.0 * q_t - 1.0);
    else if (q_m == 5) q_y = 0.5 - 0.5 * cos((1.0 - abs(2.0 * q_t - 1.0)) * 3.14159265);
    else if (q_m == 6) q_y = pow(q_t, 2.6);
    else if (q_m == 7) q_y = 1.0 - pow(1.0 - q_t, 2.6);
    float q_s = clamp(q_smooth, 0.0, 1.0);
    q_y = mix(q_y, q_y * q_y * (3.0 - 2.0 * q_y), q_s * 0.85);
    return clamp(q_floor + (1.0 - q_floor) * q_y, 0.0, 1.0);
}
// Intensity of a straight-alpha colour for a Channels mode (sRGB space,
// like AE). RGB mode falls back to luma here; per-channel paths use st_rgb.
float st_chan(vec4 q_s, float q_mode) {
    vec3 q_c = clamp(fx_srgb(q_s.rgb), 0.0, 1.0);
    int q_m = st_i(q_mode);
    if (q_m == 2) return q_c.r;
    if (q_m == 3) return q_c.g;
    if (q_m == 4) return q_c.b;
    if (q_m == 5) return q_s.a;
    return dot(q_c, vec3(0.2126, 0.7152, 0.0722));
}
vec3 st_rgb(vec4 q_s) { return clamp(fx_srgb(q_s.rgb), 0.0, 1.0); }
// Orthogonal direction (0 Down 1 Up 2 Right 3 Left), y down.
vec2 st_dir(float q_mode) {
    int q_m = st_i(q_mode);
    if (q_m == 1) return vec2(0.0, -1.0);
    if (q_m == 2) return vec2(1.0, 0.0);
    if (q_m == 3) return vec2(-1.0, 0.0);
    return vec2(0.0, 1.0);
}
// Edge handling for a uv: 0 Transparent 1 Repeat Last 2 Wrap 3 Mirror.
vec2 st_edge(vec2 q_uv, float q_mode) {
    int q_m = st_i(q_mode);
    if (q_m == 1) return clamp(q_uv, vec2(0.001), vec2(0.999));
    if (q_m == 2) return fract(q_uv);
    if (q_m == 3) {
        vec2 q_w = mod(q_uv, vec2(2.0));
        return mix(q_w, vec2(2.0) - q_w, step(vec2(1.0), q_w));
    }
    return q_uv;
}
float st_wrap1(float q_x, float q_mode) {
    int q_m = st_i(q_mode);
    if (q_m == 2) return fract(q_x);
    if (q_m == 3) {
        float q_w = mod(q_x, 2.0);
        return mix(q_w, 2.0 - q_w, step(1.0, q_w));
    }
    return clamp(q_x, 0.0, 1.0);
}
vec4 st_src_edge(vec2 q_uv, float q_mode) {
    vec4 q_c = fx_src(st_edge(q_uv, q_mode));
    if (st_i(q_mode) == 0) q_c *= ob_inside(q_uv);
    return q_c;
}
"""


def plug(slug, name, category, summary, params, presets, passes, margin,
         uses=None):
    all_params = params + [dict(q) for q in COMMON_PARAMS]
    defaults = {q["id"]: q["default"] for q in all_params
                if q["type"] not in ("curve", "gradient", "layerImage")
                and "default" in q}
    for pr in presets:
        if not pr["set"]:
            pr["set"] = dict(defaults)
    return dict(slug=slug, name=name, category=category, summary=summary,
                params=all_params, presets=presets, passes=passes,
                margin=margin, uses=uses)


def descriptions(p):
    en = (f"{p['summary']} Independent counterpart of the Satori tool "
          f"\"{p['name']}\" for AUREA, written from scratch. Not affiliated "
          f"with or endorsed by Satori.")
    pt = (f"{p['summary']} Equivalente independente da ferramenta "
          f"\"{p['name']}\" da Satori para o AUREA, escrito do zero. Sem "
          f"vinculo com a Satori.")
    assert len(en) <= 512, (p["slug"], len(en))
    assert len(pt) <= 512, (p["slug"], len(pt))
    return {"en": en, "pt-BR": pt}


def validate_local(p):
    assert 50 <= len(p["params"]) <= 65, (p["slug"], len(p["params"]))
    assert len(p["presets"]) == 14, (p["slug"], len(p["presets"]))
    assert len(p["category"]) <= 32 and len(p["name"]) <= 64
    ids = [q["id"] for q in p["params"]]
    assert len(set(ids)) == len(ids), p["slug"]
    assert "seed" in ids, (p["slug"], "missing seed")
    by_id = {q["id"]: q for q in p["params"]}
    bodies = "\n".join(b for _, b in p["passes"]) + OWN_FINISH
    for q in p["params"]:
        assert len(q["label"]) <= 48, q
        assert len(q["id"]) <= 32 and "__" not in q["id"], q
        assert re.search(rf"\b{re.escape(q['id'])}\b", bodies), \
            (p["slug"], "unused param", q["id"])
    for pr in p["presets"]:
        assert pr["set"], (p["slug"], pr["name"], "empty preset")
        for key, val in pr["set"].items():
            assert key in by_id, (p["slug"], pr["name"], key)
            q = by_id[key]
            if q["type"] in ("float", "int", "angle"):
                assert q["min"] <= val <= q["max"], (p["slug"], key, val)
            elif q["type"] == "enum":
                assert 0 <= val < len(q["options"]), (p["slug"], key, val)
            elif q["type"] == "color":
                assert re.fullmatch(r"#[0-9A-Fa-f]{6}", val), (p["slug"], key)
            elif q["type"] == "point":
                assert isinstance(val, list) and len(val) == 2
            elif q["type"] == "bool":
                assert isinstance(val, bool), (p["slug"], key, val)


def write_plugins(plugins):
    targets = ["fxa", "fxb", "fxc", "fxd"]
    for p in plugins:
        validate_local(p)
        folder = OUT / p["slug"]
        folder.mkdir(parents=True, exist_ok=True)
        for old in folder.glob("*.frag"):
            old.unlink()
        passes = []
        n = len(p["passes"])
        for i, (scale, body) in enumerate(p["passes"]):
            shader = f"pass{i + 1}.frag"
            entry = {"shader": shader}
            if scale != 1.0:
                entry["scale"] = scale
            if i > 0:
                entry["inputs"] = {targets[i - 1]: targets[i - 1]}
            if i < n - 1:
                entry["target"] = targets[i]
            passes.append(entry)
            text_body = OWN_COMMON.rstrip() + "\n" + ST_COMMON.strip() \
                + "\n" + body.strip()
            if i == n - 1:
                assert text_body.count("vec4 aurea_main(vec2 uv)") == 1
                text_body = text_body.replace(
                    "vec4 aurea_main(vec2 uv)", "vec4 st_effect_main(vec2 uv)")
                text_body = text_body.rstrip() + "\n" + OWN_FINISH.replace(
                    "ob_effect_main", "st_effect_main")
            text = (f"// {p['name']} - {shader}\n"
                    f"// Generated by tools/batches/claude_satori.py; "
                    f"edit that generator, not this file.\n"
                    + SHARED.rstrip() + "\n" + text_body.strip() + "\n")
            (folder / shader).write_text(text, encoding="utf-8")
        manifest = {
            "aureaPlugin": 3.1,
            "id": f"community.safx.{p['slug']}",
            "version": "2.0.0",
            "author": "aurea-plugins (independent implementation)",
            "name": {"en": p["name"], "pt-BR": p["name"]},
            "description": descriptions(p),
            "category": p["category"],
            "kind": "shader",
            "params": p["params"],
            "presets": p["presets"],
            "passes": passes,
            "margin": p["margin"],
        }
        if p["uses"]:
            manifest["uses"] = p["uses"]
        (folder / "plugin.json").write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8")
        print(f"{p['slug']}: {len(p['params'])} params, "
              f"{len(p['presets'])} presets, {n} pass(es), "
              f"margin {p['margin']}")


# ---------------------------------------------------------------- Block Swap
BLOCK_SWAP = plug(
    "block-swap", "Block Swap", "Satori Distort",
    "Randomly shuffles rectangular blocks of the image (true pair swaps) "
    "for clean noise, blocky glitches and transitions, with time-shifted "
    "blocks and a mask filter. Time shift uses the previous output and "
    "optional time layers (shader approximation).",
    [
        E("channels", "Channels", ["RGBA", "Red", "Green", "Blue", "Alpha"], 0),
        F("blockWidth", "Block Width (px)", 64, 1, 1024),
        F("blockHeight", "Block Height (px)", 64, 1, 1024),
        B("alignBlocks", "Align Blocks To Frame", False),
        F("shuffleStrength", "Shuffle Strength", 0.65, 0, 1),
        F("shuffleSpread", "Shuffle Spread", 0.45, 0, 1),
        E("spreadDirection", "Shuffle Spread Direction",
          ["All Directions", "Horizontal", "Vertical"], 0),
        F("seed", "Random Seed", 7, 0, 9999),
        # Time Shift (original section)
        I("frameCount", "Time Shift: Frame Count", 4, 0, 16),
        F("timeProbability", "Time Shift: Probability (%)", 0, 0, 100),
        F("timeStep", "Time Shift: Time Step (frames)", -4, -16, 16),
        E("edgeTimeMode", "Time Shift: Edge Time Mode",
          ["Repeat Last", "Wrap Around", "Mirror"], 0),
        L("timeLayer", "Time Shift: Frame Layer"),
        # Mask Filter (original section)
        F("maskIntensity", "Mask Filter: Intensity (%)", 0, 0, 100),
        E("maskType", "Mask Filter: Type",
          ["Threshold", "Randomized Threshold", "Randomized Mask"], 0),
        L("maskSource", "Mask Filter: Mask Source"),
        F("maskThreshold", "Mask Filter: Threshold (%)", 50, 0, 100),
        B("compositeOriginal", "Composite On Original", True),
        # Extensions
        F("gridOffsetX", "Grid Offset X (px)", 0, -512, 512),
        F("gridOffsetY", "Grid Offset Y (px)", 0, -512, 512),
        F("changesPerSecond", "Animate: Changes Per Second", 0, 0, 30),
        F("holdFrames", "Animate: Hold (frames)", 1, 1, 60),
        F("slideProgress", "Slide Progress (%)", 100, 0, 100),
        F("blockGap", "Block Gap (px)", 0, 0, 64),
        C("gapColor", "Gap Color", "#000000"),
        F("gapOpacity", "Gap Opacity (%)", 0, 0, 100),
        F("flipProbability", "Flip Blocks (%)", 0, 0, 100),
        F("channelShift", "Channel Shift (px)", 0, 0, 64),
        F("brightnessJitter", "Brightness Jitter (%)", 0, 0, 100),
        F("invertProbability", "Invert Blocks (%)", 0, 0, 100),
        F("blockOpacity", "Swapped Block Opacity (%)", 100, 0, 100),
        E("edgeMode", "Edge Mode", EDGE_OPTS, 1),
        B("showGrid", "Show Grid / Mask View", False),
    ],
    [
        preset("Default"),
        preset("Classic Shuffle", blockWidth=72, blockHeight=72,
               shuffleStrength=0.85, shuffleSpread=0.6),
        preset("Pixel Noise", blockWidth=3, blockHeight=3,
               shuffleStrength=1.0, shuffleSpread=0.15,
               changesPerSecond=12),
        preset("Wide Strips", blockWidth=320, blockHeight=28,
               shuffleStrength=0.8, shuffleSpread=0.8, spreadDirection=2),
        preset("Vertical Bars", blockWidth=36, blockHeight=360,
               shuffleStrength=0.8, shuffleSpread=0.8, spreadDirection=1),
        preset("Neighbour Jitter", blockWidth=48, blockHeight=48,
               shuffleStrength=0.5, shuffleSpread=0.05,
               changesPerSecond=8, holdFrames=2),
        preset("Far Recomposition", blockWidth=128, blockHeight=96,
               shuffleStrength=1.0, shuffleSpread=1.0, alignBlocks=True),
        preset("Masked Glitch", blockWidth=56, blockHeight=56,
               shuffleStrength=0.9, shuffleSpread=0.5, maskIntensity=85,
               maskType=1, maskThreshold=45),
        preset("Time Ghost Blocks", blockWidth=80, blockHeight=80,
               shuffleStrength=0.35, shuffleSpread=0.3,
               timeProbability=65, frameCount=8, timeStep=-6),
        preset("Red Channel Swap", channels=1, blockWidth=64,
               blockHeight=64, shuffleStrength=0.9, shuffleSpread=0.7,
               channelShift=6),
        preset("Tiled Puzzle", blockWidth=96, blockHeight=96,
               alignBlocks=True, shuffleStrength=0.55, shuffleSpread=0.25,
               blockGap=3, gapOpacity=70),
        preset("Corrupted Tiles", blockWidth=44, blockHeight=30,
               shuffleStrength=0.95, shuffleSpread=0.85,
               flipProbability=40, invertProbability=18,
               brightnessJitter=35, channelShift=10),
        preset("Transition Halfway", blockWidth=90, blockHeight=90,
               shuffleStrength=1.0, shuffleSpread=0.65, slideProgress=45),
        preset("Alpha Only Holes", channels=4, blockWidth=70,
               blockHeight=70, shuffleStrength=0.8, shuffleSpread=0.5,
               compositeOriginal=False),
    ],
    [(1.0, r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_px = fx_px(uv) + vec2(gridOffsetX, gridOffsetY);
    vec2 q_frame = max(aurea.region.zw, vec2(1.0));
    vec2 q_bsz = vec2(max(blockWidth, 1.0), max(blockHeight, 1.0));
    if (alignBlocks > 0.5) {
        q_bsz = q_frame / max(floor(q_frame / q_bsz + 0.5), vec2(1.0));
    }
    vec2 q_grid = max(floor(q_frame / q_bsz + 0.5), vec2(1.0));
    vec2 q_cell = floor(q_px / q_bsz);
    vec2 q_in = fract(q_px / q_bsz);
    float q_tick = 0.0;
    if (changesPerSecond > 0.01) {
        q_tick = floor(aurea.time.x * changesPerSecond
                       / max(holdFrames, 1.0));
    }
    float q_seed = seed + q_tick * 101.0;
    // True pair swap: XOR permutation of block indices (an involution).
    float q_maxBit = mix(1.0, 256.0, pow(clamp(shuffleSpread, 0.0, 1.0), 1.4));
    vec2 q_mask = vec2(
        floor(fx_hash(vec2(q_seed, 3.1)) * q_maxBit),
        floor(fx_hash(vec2(q_seed, 7.7)) * q_maxBit));
    if (spreadDirection > 0.5 && spreadDirection < 1.5) q_mask.y = 0.0;
    if (spreadDirection > 1.5) q_mask.x = 0.0;
    q_mask = max(q_mask, vec2(spreadDirection > 1.5 ? 0.0 : 1.0,
                              spreadDirection > 0.5 && spreadDirection < 1.5 ? 0.0 : 1.0));
    ivec2 q_ci = ivec2(q_cell);
    ivec2 q_mi = ivec2(q_mask);
    ivec2 q_pi = ivec2(q_ci.x ^ q_mi.x, q_ci.y ^ q_mi.y);
    vec2 q_partner = vec2(q_pi);
    // Reflect partner back into the grid at the borders.
    q_partner = vec2(ob_reflect(q_partner.x, 0.0, max(q_grid.x - 1.0, 0.0)),
                     ob_reflect(q_partner.y, 0.0, max(q_grid.y - 1.0, 0.0)));
    vec2 q_pairId = min(q_cell, q_partner);
    float q_roll = fx_hash(q_pairId * 1.71 + vec2(q_seed, q_seed * 0.37));
    float q_swap = step(q_roll, clamp(shuffleStrength, 0.0, 1.0));
    // Mask filter gates which blocks may swap.
    vec4 q_orig = fx_src(uv);
    float q_maskVal = fx_luma(fx_straight(q_orig).rgb);
    if (maskSource_connected) {
        q_maskVal = fx_luma(fx_straight(textureLod(maskSource, uv, 0.0)).rgb);
    }
    float q_blockMask = fx_hash(q_cell * 2.33 + vec2(q_seed * 0.61, 4.2));
    float q_gate = 1.0;
    if (maskType < 0.5) q_gate = step(maskThreshold * 0.01, q_maskVal);
    else if (maskType < 1.5)
        q_gate = step(maskThreshold * 0.01,
                      mix(q_maskVal, q_blockMask, 0.65));
    else q_gate = step(q_blockMask, q_maskVal);
    q_swap *= mix(1.0, q_gate, clamp(maskIntensity * 0.01, 0.0, 1.0));
    // Source position inside the partner block (slide interpolates).
    vec2 q_flipIn = q_in;
    float q_flipRoll = fx_hash(q_cell * 3.17 + vec2(q_seed, 9.4));
    if (q_flipRoll < flipProbability * 0.01) q_flipIn = vec2(1.0) - q_in;
    vec2 q_srcCell = mix(q_cell, q_partner, q_swap * clamp(slideProgress * 0.01, 0.0, 1.0));
    vec2 q_srcPx = (q_srcCell + mix(q_in, q_flipIn, q_swap)) * q_bsz
                   - vec2(gridOffsetX, gridOffsetY);
    vec2 q_srcUv = fx_uv(q_srcPx);
    vec4 q_swapped = st_src_edge(q_srcUv, edgeMode);
    // Time shift: some blocks come from another time (layer or history).
    float q_timeRoll = fx_hash(q_cell * 4.71 + vec2(q_seed * 1.13, 2.9));
    float q_useTime = step(q_timeRoll, timeProbability * 0.01)
                    * step(0.5, float(frameCount)) * step(0.5, abs(timeStep));
    if (q_useTime > 0.5) {
        vec4 q_tcol = q_swapped;
        if (timeLayer_connected) {
            q_tcol = textureLod(timeLayer, st_edge(q_srcUv, edgeTimeMode + 1.0), 0.0);
        }
#ifdef AUREA_HISTORY
        else {
            q_tcol = textureLod(aurea_history, st_edge(q_srcUv, edgeTimeMode + 1.0), 0.0);
        }
#endif
        float q_depth = clamp(abs(timeStep) / max(float(frameCount), 1.0), 0.0, 1.0);
        q_swapped = mix(q_swapped, q_tcol, 0.35 + 0.65 * q_depth);
    }
    // Per-block treatments.
    vec4 q_s = fx_straight(q_swapped);
    vec4 q_o = fx_straight(q_orig);
    if (channelShift > 0.5) {
        vec2 q_sh = fx_uv(vec2(channelShift, 0.0));
        q_s.r = fx_straight(st_src_edge(q_srcUv + q_sh, edgeMode)).r;
        q_s.b = fx_straight(st_src_edge(q_srcUv - q_sh, edgeMode)).b;
    }
    float q_jit = fx_hash(q_cell * 5.39 + vec2(q_seed, 6.1)) - 0.5;
    q_s.rgb *= 1.0 + q_jit * brightnessJitter * 0.02 * q_swap;
    float q_invRoll = fx_hash(q_cell * 6.83 + vec2(q_seed * 0.83, 1.7));
    if (q_invRoll < invertProbability * 0.01 && q_swap > 0.5)
        q_s.rgb = max(vec3(0.85) - q_s.rgb, vec3(0.0));
    // Channels: only the selected channel is swapped.
    vec4 q_res = q_o;
    int q_ch = st_i(channels);
    float q_amt = q_swap * clamp(blockOpacity * 0.01, 0.0, 1.0);
    if (q_ch == 0) q_res = mix(q_o, q_s, q_amt);
    else if (q_ch == 1) q_res.r = mix(q_o.r, q_s.r, q_amt);
    else if (q_ch == 2) q_res.g = mix(q_o.g, q_s.g, q_amt);
    else if (q_ch == 3) q_res.b = mix(q_o.b, q_s.b, q_amt);
    else q_res.a = mix(q_o.a, q_s.a, q_amt);
    if (compositeOriginal < 0.5 && q_swap < 0.5) q_res.a = 0.0;
    // Block gap.
    if (blockGap > 0.5) {
        vec2 q_edgePx = min(q_in, vec2(1.0) - q_in) * q_bsz;
        float q_gap = 1.0 - smoothstep(blockGap * 0.5 - 0.5,
                                       blockGap * 0.5 + 0.5,
                                       min(q_edgePx.x, q_edgePx.y));
        vec3 q_gc = fx_lin(clamp(gapColor.rgb, 0.0, 1.0));
        q_res.rgb = mix(q_res.rgb, q_gc, q_gap * gapOpacity * 0.01);
        q_res.a = mix(q_res.a, 1.0, q_gap * gapOpacity * 0.01);
    }
    if (showGrid > 0.5) {
        vec2 q_edgePx = min(q_in, vec2(1.0) - q_in) * q_bsz;
        float q_line = 1.0 - smoothstep(0.5, 1.5, min(q_edgePx.x, q_edgePx.y));
        q_res.rgb = mix(vec3(q_gate * q_swap), vec3(1.0, 0.2, 0.2), q_line);
        q_res.a = 1.0;
    }
    return fx_out(q_res);
}
""")],
    0, uses=["history"])


# -------------------------------------------------------------- Curve Tracer
CURVE_TRACER = plug(
    "curve-tracer", "Curve Tracer", "Satori Stylize",
    "Traces footage contours into hand-drawn pencil curves: Canny-style "
    "edges become main, lighting and sketch contours with halo and "
    "ghosting. Shader approximation of the original spline tracing.",
    [
        F("imageSmoothing", "Canny: Image Smoothing (px)", 2.2, 0, 12),
        F("lowLimit", "Canny: Low Limit (%)", 14, 0, 100),
        F("highLimit", "Canny: High Limit (%)", 36, 0, 100),
        F("samplingPrecision", "Canny: Sampling Precision (%)", 100, 5, 100),
        F("curveWidth", "Curve Style: Width (px)", 2.4, 0.25, 24),
        F("additionalSmooth", "Curve Style: Additional Smooth (px)", 3, 0, 24),
        F("curveDetail", "Curve Style: Detail (%)", 85, 5, 100),
        E("lineStyle", "Curve Style: Line Style", ["Solid", "Dashed"], 0),
        F("dashLength", "Curve Style: Dash Length (px)", 14, 2, 120),
        F("lineEndingLength", "Line Ending Length (px)", 18, 0, 200),
        F("lineEndingWidth", "Line Ending Width (%)", 35, 0, 100),
        C("mainColor", "Main Contour: Main Color", "#2B2620"),
        F("mainOpacity", "Main Contour: Main Opacity (%)", 92, 0, 100),
        F("mainSourceMix", "Main Contour: Source Color Mix (%)", 12, 0, 100),
        F("lightingCoverage", "Lighting Coverage (%)", 35, 0, 100),
        F("lightingScale", "Lighting Scale (%)", 90, 10, 400),
        A("lightingAngle", "Lighting Angle", -35),
        C("lightingColor", "Lighting Color", "#FFF3D6"),
        F("lightingOpacity", "Lighting Opacity (%)", 65, 0, 100),
        I("sketchingSteps", "Sketch Contour: Sketching Steps", 2, 0, 4),
        F("sketchingSmoothing", "Sketching Smoothing (px)", 6, 0, 32),
        C("sketchingColor", "Sketching Color", "#6B5D4F"),
        F("sketchingOpacity", "Sketching Opacity (%)", 38, 0, 100),
        F("sketchSourceMix", "Sketch: Source Color Mix (%)", 0, 0, 100),
        F("ghostingAmount", "Ghosting Amount (%)", 0, 0, 100),
        F("ghostingOffset", "Ghosting Offset (px)", 3, 0, 40),
        F("skipFrames", "Rendering: Skip Frame(s)", 0, 0, 12),
        F("haloMain", "Rendering: Halo Main (%)", 18, 0, 200),
        F("haloHighlight", "Rendering: Halo Highlight (%)", 25, 0, 200),
        F("haloSize", "Rendering: Halo Size (px)", 9, 0, 80),
        B("compositeOriginal", "Composite On Original", False),
        E("overlayBlending", "Blending", ["Normal", "Additive"], 0),
        # Extensions
        E("backgroundMode", "Background",
          ["Paper", "Transparent", "Original (soft)"], 0),
        C("paperColor", "Paper Color", "#F4EFE3"),
        F("paperTexture", "Paper Texture (%)", 22, 0, 100),
        F("graphiteGrain", "Graphite Grain (%)", 30, 0, 100),
        F("pressureVariation", "Pressure Variation (%)", 35, 0, 100),
        F("wobbleAmount", "Hand Wobble (px)", 1.2, 0, 12),
        F("hatchingAmount", "Tonal Hatching (%)", 0, 0, 100),
        F("hatchSpacing", "Hatch Spacing (px)", 9, 3, 48),
        A("hatchAngle", "Hatch Angle", 38),
        F("seed", "Random Seed", 11, 0, 9999),
    ],
    [
        preset("Default"),
        preset("Clean Line Art", imageSmoothing=1.4, lowLimit=18,
               highLimit=44, curveWidth=1.6, sketchingSteps=0,
               lightingCoverage=0, graphiteGrain=8, paperTexture=6),
        preset("Loose Sketch", imageSmoothing=3.4, lowLimit=9,
               highLimit=26, curveWidth=2.8, sketchingSteps=4,
               sketchingSmoothing=11, wobbleAmount=3.2,
               pressureVariation=65),
        preset("Ink Pen", mainColor="#101418", mainOpacity=100,
               curveWidth=3.4, sketchingSteps=0, lightingCoverage=12,
               graphiteGrain=4, paperColor="#FFFFFF"),
        preset("Coloured Pencil", mainSourceMix=78, sketchSourceMix=60,
               curveWidth=3.0, graphiteGrain=55, paperTexture=35,
               hatchingAmount=30),
        preset("Lines Over Footage", compositeOriginal=True,
               backgroundMode=2, mainOpacity=85, sketchingSteps=1,
               haloMain=30),
        preset("White Chalk", mainColor="#FFFFFF", sketchingColor="#CFC8BC",
               lightingColor="#FFFFFF", paperColor="#26292E",
               graphiteGrain=60, curveWidth=3.6),
        preset("Dashed Blueprint", lineStyle=1, dashLength=18,
               mainColor="#DCEEFF", paperColor="#1D3A5F",
               sketchingSteps=0, lightingCoverage=0, curveWidth=2.0),
        preset("Fine Detail Etching", imageSmoothing=0.8, lowLimit=6,
               highLimit=16, curveWidth=1.1, curveDetail=100,
               hatchingAmount=55, hatchSpacing=6),
        preset("Bold Poster Contours", imageSmoothing=4.5, lowLimit=24,
               highLimit=58, curveWidth=6.5, sketchingSteps=1,
               mainOpacity=100, paperTexture=10),
        preset("Ghosted Animation", ghostingAmount=55, ghostingOffset=6,
               skipFrames=2, sketchingSteps=3, wobbleAmount=2.4),
        preset("Glowing Contours", compositeOriginal=True,
               backgroundMode=2, overlayBlending=1, haloMain=90,
               haloHighlight=120, haloSize=18, mainColor="#FFD9A0"),
        preset("Transparent Strokes", backgroundMode=1, paperTexture=0,
               mainOpacity=95, sketchingSteps=2),
        preset("Shaded Drawing", hatchingAmount=70, hatchSpacing=8,
               hatchAngle=45, lowLimit=10, highLimit=30,
               sketchingSteps=3, graphiteGrain=45),
    ],
    [
        # pass1: smoothed source (straight colour packed premultiplied-safe)
        (1.0, r"""
vec4 aurea_main(vec2 uv) {
    float q_r = imageSmoothing + additionalSmooth * 0.35;
    vec4 q_c = fx_blur_src(uv, q_r, 32);
    return q_c;
}
"""),
        # pass2: Canny-style edge map. r=edge, g=tangent angle, b=luma, a=alpha
        (1.0, r"""
float ct_luma(vec2 q_uv) {
    vec4 q_c = textureLod(fxa, q_uv, 0.0);
    return fx_luma(fx_straight(q_c).rgb) * q_c.a;
}
vec4 aurea_main(vec2 uv) {
    vec2 q_step = fx_uv(vec2(max(24.0 / max(samplingPrecision, 5.0), 1.0)));
    float q_tl = ct_luma(uv + vec2(-q_step.x, -q_step.y));
    float q_tc = ct_luma(uv + vec2(0.0, -q_step.y));
    float q_tr = ct_luma(uv + vec2(q_step.x, -q_step.y));
    float q_ml = ct_luma(uv + vec2(-q_step.x, 0.0));
    float q_mr = ct_luma(uv + vec2(q_step.x, 0.0));
    float q_bl = ct_luma(uv + vec2(-q_step.x, q_step.y));
    float q_bc = ct_luma(uv + vec2(0.0, q_step.y));
    float q_br = ct_luma(uv + vec2(q_step.x, q_step.y));
    vec2 q_g = vec2((q_tr + 2.0 * q_mr + q_br) - (q_tl + 2.0 * q_ml + q_bl),
                    (q_bl + 2.0 * q_bc + q_br) - (q_tl + 2.0 * q_tc + q_tr));
    float q_mag = length(q_g);
    vec2 q_dir = q_mag > 1e-5 ? q_g / q_mag : vec2(1.0, 0.0);
    float q_n1 = ct_luma(uv + q_dir * q_step);
    float q_n2 = ct_luma(uv - q_dir * q_step);
    float q_c = ct_luma(uv);
    float q_nms = step(abs(q_c - q_n1) + abs(q_c - q_n2),
                       abs(q_n1 - q_n2) + q_mag * 2.0);
    float q_lo = lowLimit * 0.01 * 0.9;
    float q_hi = max(highLimit * 0.01 * 0.9, q_lo + 0.01);
    float q_edge = smoothstep(q_lo, q_hi, q_mag) * mix(0.55, 1.0, q_nms);
    float q_tang = atan(q_dir.y, q_dir.x) + 1.5707963;
    vec4 q_src = textureLod(fxa, uv, 0.0);
    return vec4(q_edge, fract(q_tang / 6.2831853), clamp(q_c, 0.0, 1.0),
                q_src.a);
}
"""),
        # pass3: stroke rendering along tangents + contours + halo + paper
        (1.0, r"""
vec4 ct_edge(vec2 q_uv) { return textureLod(fxb, q_uv, 0.0); }
// Integrate edge strength along the tangent both ways (continuous stroke),
// with a perpendicular falloff for width and tapered endings.
float ct_stroke(vec2 q_uv, float q_widthPx, float q_smoothPx, float q_seedOff) {
    vec4 q_e = ct_edge(q_uv);
    float q_ang = q_e.g * 6.2831853;
    vec2 q_tan = vec2(cos(q_ang), sin(q_ang));
    vec2 q_nor = vec2(-q_tan.y, q_tan.x);
    float q_wob = sin(dot(fx_px(q_uv), vec2(0.11, 0.073)) + q_seedOff)
                * wobbleAmount;
    vec2 q_base = q_uv + fx_uv(q_nor * q_wob);
    float q_sum = 0.0; float q_wsum = 0.0;
    float q_len = max(curveDetail * 0.01, 0.05) * 26.0;
    for (int q_i = -8; q_i <= 8; ++q_i) {
        float q_t = float(q_i) / 8.0;
        vec2 q_p = q_base + fx_uv(q_tan * q_t * q_len
                                  + q_nor * q_smoothPx * q_t);
        float q_v = ct_edge(q_p).r;
        float q_w = exp(-2.4 * q_t * q_t);
        q_sum += q_v * q_w; q_wsum += q_w;
    }
    float q_along = q_sum / max(q_wsum, 1e-5);
    // Width: sample perpendicular falloff of the raw edge.
    float q_perp = 0.0;
    for (int q_i = -2; q_i <= 2; ++q_i) {
        q_perp = max(q_perp,
                     ct_edge(q_base + fx_uv(q_nor * float(q_i)
                                            * q_widthPx * 0.5)).r);
    }
    float q_v = max(q_along, q_perp * 0.85);
    // Dashed style + tapered endings via along-track phase.
    float q_track = dot(fx_px(q_uv), q_tan);
    if (lineStyle > 0.5) {
        float q_d = fract(q_track / max(dashLength, 1.0));
        q_v *= smoothstep(0.0, 0.12, q_d) * (1.0 - smoothstep(0.55, 0.7, q_d));
    }
    float q_end = clamp(lineEndingLength, 0.0, 200.0);
    if (q_end > 0.5) {
        float q_ph = fract(q_track / (q_end * 4.0) + q_seedOff * 0.13);
        float q_taper = smoothstep(0.0, 0.25, q_ph)
                      * (1.0 - smoothstep(0.75, 1.0, q_ph));
        q_v *= mix(1.0, mix(lineEndingWidth * 0.01, 1.0, q_taper), 0.6);
    }
    return clamp(q_v, 0.0, 1.0);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_srcP = fx_src(uv);
    vec4 q_src = fx_straight(q_srcP);
    vec4 q_e = ct_edge(uv);
    float q_frame = skipFrames > 0.5
        ? floor(aurea.time.x * 24.0 / (skipFrames + 1.0)) : 0.0;
    float q_seedOff = seed + q_frame * 7.31;
    float q_main = ct_stroke(uv, curveWidth, additionalSmooth * 0.2, q_seedOff);
    // Lighting contours: edges facing the virtual light.
    float q_tang = q_e.g * 6.2831853;
    vec2 q_grad = vec2(cos(q_tang - 1.5707963), sin(q_tang - 1.5707963));
    float q_face = dot(q_grad, fx_dir(lightingAngle)) * 0.5 + 0.5;
    float q_light = ct_stroke(uv, curveWidth * lightingScale * 0.01,
                              additionalSmooth * 0.2, q_seedOff + 3.0)
                  * smoothstep(1.0 - lightingCoverage * 0.01, 1.0, q_face);
    // Sketch overlays: rougher, offset strokes.
    float q_sketch = 0.0;
    int q_steps = int(clamp(sketchingSteps, 0.0, 4.0));
    for (int q_i = 0; q_i < 4; ++q_i) {
        if (q_i >= q_steps) break;
        float q_fi = float(q_i);
        vec2 q_off = (fx_hash2(vec2(seed + q_fi * 13.7, q_frame)) - 0.5)
                   * sketchingSmoothing;
        q_sketch = max(q_sketch,
            ct_stroke(uv + fx_uv(q_off), curveWidth * 1.25,
                      sketchingSmoothing * (0.3 + 0.25 * q_fi),
                      q_seedOff + q_fi * 5.3) * (1.0 - q_fi * 0.13));
    }
    // Pressure + graphite grain modulate stroke density.
    float q_press = 1.0 - pressureVariation * 0.01 * 0.6
        * (0.5 + 0.5 * sin(dot(fx_px(uv), vec2(0.021, 0.017)) + seed));
    float q_grain = fx_hash(floor(fx_px(uv)) + vec2(seed, q_frame * 3.1));
    float q_grainK = 1.0 - graphiteGrain * 0.01 * (1.0 - q_grain) * 0.75;
    q_main *= q_press * q_grainK;
    q_sketch *= q_grainK;
    // Halo: blurred ring samples of the edge map.
    float q_halo = 0.0;
    if (haloSize > 0.5 && (haloMain > 0.5 || haloHighlight > 0.5)) {
        for (int q_i = 0; q_i < 8; ++q_i) {
            float q_a = float(q_i) * 0.7853981;
            q_halo += ct_edge(uv + fx_uv(vec2(cos(q_a), sin(q_a))
                                         * haloSize)).r;
        }
        q_halo /= 8.0;
    }
    // Background.
    vec3 q_paper = fx_lin(clamp(paperColor.rgb, 0.0, 1.0));
    float q_tex = fx_fbm(fx_px(uv) * 0.14 + seed, 3);
    q_paper *= 1.0 + (q_tex - 0.5) * paperTexture * 0.012;
    vec3 q_col = q_paper;
    float q_alpha = 1.0;
    if (backgroundMode > 0.5 && backgroundMode < 1.5) {
        q_col = vec3(0.0); q_alpha = 0.0;
    } else if (backgroundMode > 1.5) {
        q_col = mix(q_paper, q_src.rgb, 0.55); q_alpha = q_src.a;
    }
    if (compositeOriginal > 0.5) {
        q_col = q_src.rgb; q_alpha = q_src.a;
    }
    // Tonal hatching in the shadows.
    if (hatchingAmount > 0.5) {
        vec2 q_hp = fx_rot(fx_px(uv), -hatchAngle);
        float q_line = smoothstep(0.42, 0.5,
                                  abs(fract(q_hp.y / max(hatchSpacing, 1.0)) - 0.5));
        float q_dark = smoothstep(0.55, 0.12, q_e.b);
        float q_h = (1.0 - q_line) * q_dark * hatchingAmount * 0.01;
        vec3 q_ink = fx_lin(clamp(mainColor.rgb, 0.0, 1.0));
        q_col = mix(q_col, q_ink, clamp(q_h, 0.0, 1.0));
        q_alpha = max(q_alpha, clamp(q_h, 0.0, 1.0));
    }
    // Composite sketch, main, lighting (normal or additive overlay).
    vec3 q_mainCol = mix(fx_lin(clamp(mainColor.rgb, 0.0, 1.0)),
                         q_src.rgb, mainSourceMix * 0.01);
    vec3 q_sketchCol = mix(fx_lin(clamp(sketchingColor.rgb, 0.0, 1.0)),
                           q_src.rgb, sketchSourceMix * 0.01);
    vec3 q_lightCol = fx_lin(clamp(lightingColor.rgb, 0.0, 1.0));
    float q_skA = clamp(q_sketch * sketchingOpacity * 0.01, 0.0, 1.0);
    float q_mA = clamp(q_main * mainOpacity * 0.01, 0.0, 1.0);
    float q_lA = clamp(q_light * lightingOpacity * 0.01, 0.0, 1.0);
    if (overlayBlending > 0.5) {
        q_col += q_sketchCol * q_skA + q_mainCol * q_mA + q_lightCol * q_lA;
        q_alpha = max(q_alpha, max(q_mA, q_lA));
    } else {
        q_col = mix(q_col, q_sketchCol, q_skA);
        q_col = mix(q_col, q_mainCol, q_mA);
        q_col = mix(q_col, q_lightCol, q_lA);
        q_alpha = max(q_alpha, max(q_skA, max(q_mA, q_lA)));
    }
    q_col += q_mainCol * q_halo * haloMain * 0.01 * 0.35
           + q_lightCol * q_halo * haloHighlight * 0.01 * 0.35;
    // Ghosting: previous output's strokes linger, offset.
    if (ghostingAmount > 0.5) {
#ifdef AUREA_HISTORY
        vec4 q_prev = fx_straight(textureLod(aurea_history,
            uv + fx_uv(vec2(ghostingOffset, ghostingOffset * 0.6)), 0.0));
        float q_ghost = clamp(1.0 - fx_luma(q_prev.rgb), 0.0, 1.0)
                      * ghostingAmount * 0.01;
        q_col = mix(q_col, q_prev.rgb, q_ghost * 0.55);
        q_alpha = max(q_alpha, q_ghost);
#endif
    }
    return fx_out(vec4(q_col, q_alpha * max(q_src.a, step(0.5, q_alpha))));
}
"""),
    ],
    48, uses=["history"])


# ----------------------------------------------------------- Geometric Filter
GEOMETRIC = plug(
    "geometric-filter", "Geometric Filter", "Satori Stylize",
    "Rebuilds footage from many geometric shapes (lines, curves, triangles, "
    "squares, circles, rectangles) that follow similar colours and trace "
    "contours for a hand-drawn style. Shader approximation of the original "
    "proximity matching.",
    [
        F("filterIntensity", "Filter Intensity (%)", 100, 0, 100),
        E("shapeType", "Shape: Shape Type",
          ["Lines", "Curves", "Triangles", "Squares", "Circles",
           "Rectangles"], 2),
        F("shapeCount", "Shape: Count (%)", 55, 1, 100),
        I("recursionSteps", "Shape: Recursion Steps", 3, 0, 12),
        F("shapeSize", "Shape: Size (px)", 34, 4, 400),
        F("sizeGrowth", "Shape: Size Growth (%)", 45, 0, 300),
        F("lineWidth", "Shape: Line Width (px)", 3.5, 0.25, 64),
        B("shapeFill", "Shape: Fill", True),
        F("shapeOpacity", "Shape: Opacity (%)", 88, 0, 100),
        A("startingAngle", "Shape: Starting Angle", 0),
        F("angleRandomize", "Shape: Angle Randomize (%)", 35, 0, 100),
        F("angleRange", "Shape: Angle Range (deg)", 70, 0, 360),
        F("matchAccuracy", "Matching: Accuracy (%)", 62, 0, 100),
        E("fadeType", "Matching: Fade Type",
          ["None", "By Size", "By Recursion", "By Luminosity"], 1),
        F("minLuminosity", "Matching: Minimum Luminosity (%)", 0, 0, 100),
        F("maxLuminosity", "Matching: Maximum Luminosity (%)", 100, 0, 100),
        E("positionStrategy", "Starting Position Strategy",
          ["Random", "Stable Random", "Grid"], 2),
        F("gridRandomization", "Grid Randomization (%)", 45, 0, 100),
        F("seed", "Random Seed (Evolution)", 5, 0, 9999),
        B("compositeOriginal", "Composite On Original", False),
        F("skipFrames", "Skip Frame(s)", 0, 0, 12),
        # Extensions
        F("colorJitter", "Color Jitter (%)", 8, 0, 100),
        F("outlineWidth", "Outline Width (px)", 0, 0, 24),
        C("outlineColor", "Outline Color", "#1A1712"),
        F("outlineOpacity", "Outline Opacity (%)", 55, 0, 100),
        E("backgroundMode", "Background",
          ["Paper", "Transparent", "Original (soft)"], 0),
        C("paperColor", "Paper Color", "#F2EDE0"),
        F("edgeAlign", "Align To Contours (%)", 65, 0, 100),
        F("detailBoost", "Detail Areas: Extra Shapes (%)", 40, 0, 100),
        F("boilRate", "Boil Rate (Hz)", 0, 0, 24),
        F("softness", "Shape Softness (px)", 1.2, 0, 24),
        F("aspectRatio", "Shape Aspect Ratio (%)", 100, 10, 400),
        B("keepAlpha", "Keep Source Alpha", True),
    ],
    [
        preset("Default"),
        preset("Low Poly Triangles", shapeType=2, shapeSize=52,
               shapeCount=45, recursionSteps=1, matchAccuracy=70),
        preset("Circle Pointillism", shapeType=4, shapeSize=22,
               shapeCount=85, shapeOpacity=75, gridRandomization=80),
        preset("Square Tiles", shapeType=3, shapeSize=40, shapeCount=60,
               positionStrategy=2, gridRandomization=8, outlineWidth=2),
        preset("Rectangle Mosaic", shapeType=5, shapeSize=46,
               aspectRatio=190, shapeCount=55, startingAngle=0),
        preset("Contour Lines", shapeType=0, shapeSize=58, lineWidth=3,
               recursionSteps=8, shapeFill=False, edgeAlign=95,
               compositeOriginal=True, backgroundMode=2),
        preset("Curved Brush Strokes", shapeType=1, shapeSize=64,
               lineWidth=7, recursionSteps=6, shapeOpacity=70,
               angleRandomize=60),
        preset("Paper Cutouts", shapeType=2, shapeSize=70, shapeCount=38,
               outlineWidth=3, outlineOpacity=80, colorJitter=16,
               paperColor="#EFE6D2"),
        preset("Fine Detail", shapeType=4, shapeSize=15, shapeCount=95,
               matchAccuracy=85, detailBoost=75),
        preset("Big Abstract", shapeType=5, shapeSize=130, shapeCount=30,
               sizeGrowth=120, shapeOpacity=82, matchAccuracy=35),
        preset("Dark Areas Only", minLuminosity=0, maxLuminosity=42,
               shapeType=0, lineWidth=4, recursionSteps=7,
               compositeOriginal=True, backgroundMode=2),
        preset("Highlights Sketch", minLuminosity=55, maxLuminosity=100,
               shapeType=1, lineWidth=3, paperColor="#20242A",
               compositeOriginal=False),
        preset("Boiling Sketch", shapeType=0, shapeSize=44, lineWidth=3.5,
               recursionSteps=5, boilRate=8, positionStrategy=0),
        preset("Transparent Shapes", backgroundMode=1, shapeType=4,
               shapeSize=30, shapeOpacity=90, keepAlpha=False),
    ],
    [
        (0.5, r"""
vec4 aurea_main(vec2 uv) {
    // Blurred colour + detail energy in alpha for matching/gating.
    vec4 q_b = fx_blur_src(uv, max(shapeSize * 0.35, 2.0), 24);
    vec2 q_s = fx_uv(vec2(3.0));
    float q_l = fx_luma(fx_straight(q_b).rgb);
    float q_gx = fx_luma(fx_straight(fx_src(uv + vec2(q_s.x, 0.0))).rgb)
               - fx_luma(fx_straight(fx_src(uv - vec2(q_s.x, 0.0))).rgb);
    float q_gy = fx_luma(fx_straight(fx_src(uv + vec2(0.0, q_s.y))).rgb)
               - fx_luma(fx_straight(fx_src(uv - vec2(0.0, q_s.y))).rgb);
    vec4 q_s2 = fx_straight(q_b);
    return vec4(q_s2.rgb, clamp(length(vec2(q_gx, q_gy)) * 3.0, 0.0, 1.0));
}
"""),
        (1.0, r"""
float gf_shape(vec2 q_p, float q_type, float q_lineW) {
    // Signed distance-ish coverage in shape-local units (size = 1).
    int q_m = st_i(q_type);
    float q_d = 0.0;
    if (q_m == 4) q_d = length(q_p) - 0.5;                       // circle
    else if (q_m == 2) {                                          // triangle
        vec2 q_a = vec2(0.0, -0.55);
        vec2 q_b = vec2(-0.52, 0.42);
        vec2 q_c = vec2(0.52, 0.42);
        vec2 q_e0 = q_b - q_a; vec2 q_e1 = q_c - q_b; vec2 q_e2 = q_a - q_c;
        vec2 q_v0 = q_p - q_a; vec2 q_v1 = q_p - q_b; vec2 q_v2 = q_p - q_c;
        vec2 q_pq0 = q_v0 - q_e0 * clamp(dot(q_v0, q_e0) / dot(q_e0, q_e0), 0.0, 1.0);
        vec2 q_pq1 = q_v1 - q_e1 * clamp(dot(q_v1, q_e1) / dot(q_e1, q_e1), 0.0, 1.0);
        vec2 q_pq2 = q_v2 - q_e2 * clamp(dot(q_v2, q_e2) / dot(q_e2, q_e2), 0.0, 1.0);
        float q_s = sign(q_e0.x * q_e2.y - q_e0.y * q_e2.x);
        vec2 q_dd = min(min(vec2(dot(q_pq0, q_pq0), q_s * (q_v0.x * q_e0.y - q_v0.y * q_e0.x)),
                            vec2(dot(q_pq1, q_pq1), q_s * (q_v1.x * q_e1.y - q_v1.y * q_e1.x))),
                        vec2(dot(q_pq2, q_pq2), q_s * (q_v2.x * q_e2.y - q_v2.y * q_e2.x)));
        q_d = -sqrt(q_dd.x) * sign(q_dd.y);
    }
    else if (q_m == 0 || q_m == 1) {                              // line/curve
        float q_bend = q_m == 1 ? sin(q_p.x * 3.14159265) * 0.22 : 0.0;
        q_d = abs(q_p.y - q_bend) - q_lineW;
        q_d = max(q_d, abs(q_p.x) - 0.55);
    }
    else {                                                        // square/rect
        vec2 q_q = abs(q_p) - vec2(0.5);
        q_d = length(max(q_q, vec2(0.0))) + min(max(q_q.x, q_q.y), 0.0);
    }
    return q_d;
}
vec4 aurea_main(vec2 uv) {
    vec2 q_px = fx_px(uv);
    float q_frame = skipFrames > 0.5
        ? floor(aurea.time.x * 24.0 / (skipFrames + 1.0)) : 0.0;
    float q_boil = boilRate > 0.01 ? floor(aurea.time.x * boilRate) : 0.0;
    float q_seed = seed + q_frame * 17.0 + q_boil * 31.0;
    float q_cell = max(shapeSize * mix(1.9, 0.55, shapeCount * 0.01), 4.0);
    vec2 q_grid = q_px / q_cell;
    vec2 q_cellId = floor(q_grid);
    vec4 q_srcP = fx_src(uv);
    vec4 q_src = fx_straight(q_srcP);
    vec3 q_paper = fx_lin(clamp(paperColor.rgb, 0.0, 1.0));
    vec3 q_col = q_paper;
    float q_alpha = 1.0;
    if (backgroundMode > 0.5 && backgroundMode < 1.5) {
        q_col = vec3(0.0); q_alpha = 0.0;
    } else if (backgroundMode > 1.5 || compositeOriginal > 0.5) {
        vec4 q_soft = fx_blur_src(uv, 6.0, 16);
        q_col = fx_straight(q_soft).rgb;
        q_alpha = q_src.a;
    }
    vec4 q_acc = vec4(q_col, q_alpha);
    // 3x3 neighbourhood of shape cells, painted back-to-front by hash.
    for (int q_y = -1; q_y <= 1; ++q_y) {
        for (int q_x = -1; q_x <= 1; ++q_x) {
            vec2 q_id = q_cellId + vec2(float(q_x), float(q_y));
            vec2 q_rnd = fx_hash2(q_id * 1.37 + vec2(q_seed, q_seed * 0.41));
            vec2 q_rnd2 = fx_hash2(q_id * 2.91 + vec2(q_seed * 0.73, 8.8));
            vec2 q_center = (q_id + 0.5) * q_cell;
            if (positionStrategy < 0.5) {
                q_center = (q_id + q_rnd) * q_cell;
            } else if (positionStrategy < 1.5) {
                q_center = (q_id + 0.5 + (q_rnd - 0.5) * 0.7) * q_cell;
            } else {
                q_center += (q_rnd - 0.5) * q_cell
                          * gridRandomization * 0.01;
            }
            vec2 q_cUv = fx_uv(q_center);
            vec4 q_match = textureLod(fxa, q_cUv, 0.0);
            float q_lum = fx_luma(q_match.rgb);
            float q_lumS = clamp(fx_srgb(vec3(q_lum)).r, 0.0, 1.0);
            if (q_lumS * 100.0 < minLuminosity
                || q_lumS * 100.0 > maxLuminosity) continue;
            float q_detail = q_match.a;
            float q_keep = 0.35 + 0.65 * shapeCount * 0.01
                         + detailBoost * 0.01 * q_detail;
            if (q_rnd2.x > clamp(q_keep, 0.0, 1.0)) continue;
            // Accuracy: reject shapes whose colour differs from here.
            float q_diff = length(q_match.rgb - q_src.rgb);
            float q_accGate = 1.0 - smoothstep(
                mix(1.2, 0.08, matchAccuracy * 0.01),
                mix(1.6, 0.35, matchAccuracy * 0.01), q_diff);
            if (q_accGate < 0.02) continue;
            // Contour tangent from detail gradient (recursion follows it).
            vec2 q_s = fx_uv(vec2(4.0));
            float q_dx = textureLod(fxa, q_cUv + vec2(q_s.x, 0.0), 0.0).a
                       - textureLod(fxa, q_cUv - vec2(q_s.x, 0.0), 0.0).a;
            float q_dy = textureLod(fxa, q_cUv + vec2(0.0, q_s.y), 0.0).a
                       - textureLod(fxa, q_cUv - vec2(0.0, q_s.y), 0.0).a;
            float q_tang = atan(q_dy, q_dx) + 1.5707963;
            float q_ang = startingAngle
                + (q_rnd.y - 0.5) * angleRange * 0.0174533
                  * angleRandomize * 0.01;
            q_ang = mix(q_ang, q_tang,
                        edgeAlign * 0.01 * clamp(q_detail * 2.0, 0.0, 1.0));
            float q_grow = 1.0 + (q_rnd2.y - 0.3) * sizeGrowth * 0.01;
            float q_size = shapeSize * q_grow;
            float q_recurse = 1.0 + float(recursionSteps) * 0.34
                            * clamp(q_detail * 1.6 + 0.25, 0.0, 1.0);
            vec2 q_local = fx_rot(q_px - q_center, -q_ang);
            q_local.x /= max(q_size * q_recurse, 1.0);
            q_local.y /= max(q_size * aspectRatio * 0.01, 1.0);
            float q_lineW = lineWidth / max(q_size, 1.0);
            float q_d = gf_shape(q_local, shapeType, q_lineW);
            float q_soft = max(softness, 0.6) / max(q_size, 1.0);
            float q_cov;
            if (shapeFill > 0.5 || shapeType < 1.5) {
                q_cov = 1.0 - smoothstep(-q_soft, q_soft, q_d);
            } else {
                q_cov = 1.0 - smoothstep(q_lineW - q_soft, q_lineW + q_soft,
                                         abs(q_d));
            }
            if (q_cov < 0.01) continue;
            float q_fade = 1.0;
            if (fadeType > 0.5 && fadeType < 1.5)
                q_fade = clamp(1.25 - q_grow * 0.45, 0.15, 1.0);
            else if (fadeType > 1.5 && fadeType < 2.5)
                q_fade = clamp(1.0 - float(recursionSteps) * 0.05
                               * (1.0 - q_detail), 0.2, 1.0);
            else if (fadeType > 2.5)
                q_fade = 0.35 + 0.65 * q_lumS;
            vec3 q_shapeCol = q_match.rgb;
            float q_jit = fx_hash(q_id * 4.13 + vec2(q_seed, 1.9)) - 0.5;
            q_shapeCol *= 1.0 + q_jit * colorJitter * 0.02;
            float q_a = q_cov * shapeOpacity * 0.01 * q_fade * q_accGate
                      * filterIntensity * 0.01;
            q_acc.rgb = mix(q_acc.rgb, q_shapeCol, clamp(q_a, 0.0, 1.0));
            q_acc.a = max(q_acc.a, clamp(q_a, 0.0, 1.0));
            if (outlineWidth > 0.5) {
                float q_ow = outlineWidth / max(q_size, 1.0);
                float q_oc = 1.0 - smoothstep(q_ow - q_soft, q_ow + q_soft,
                                              abs(q_d));
                vec3 q_ocCol = fx_lin(clamp(outlineColor.rgb, 0.0, 1.0));
                q_acc.rgb = mix(q_acc.rgb, q_ocCol,
                                q_oc * outlineOpacity * 0.01);
            }
        }
    }
    if (keepAlpha > 0.5) q_acc.a = q_src.a;
    return fx_out(q_acc);
}
"""),
    ],
    128)


# ---------------------------------------------------------------- Pixel Melt
PIXEL_MELT = plug(
    "pixel-melt", "Pixel Melt", "Satori Distort",
    "Melts the image pixel by pixel: every pixel gets a velocity and a "
    "spread from its brightness (or separate mask layers) and moves "
    "independently, overlapping its neighbours. Scanline modulation and "
    "shading waves included.",
    [
        E("direction", "Direction", DIR_OPTS, 0),
        L("velocitySource", "Velocity Intensity Source"),
        L("spreadSource", "Spread Intensity Source"),
        F("meltIntensity", "Pixel Melt Intensity (%)", 100, 0, 100),
        F("meltStep", "Pixel: Melt Step", 60, 0, 400),
        F("velocity", "Pixel: Velocity", 1.6, 0, 8),
        F("spread", "Pixel: Spread", 0.85, 0, 4),
        F("spreadAlignment", "Pixel: Spread Alignment (%)", 0, -100, 100),
        E("shading", "Pixel: Shading",
          ["Plain", "Sine Wave", "Triangle Wave", "Linear Ramp Up",
           "Linear Ramp Down"], 0),
        F("shadingPhase", "Pixel: Shading Phase (deg)", 0, -720, 720),
        F("shadingAmount", "Pixel: Shading Amount (%)", 45, 0, 100),
        F("scanlineStep", "Scanline: Melt Step", 0, 0, 400),
        F("scanlineVelocity", "Scanline: Velocity", 0.8, 0, 8),
        F("scanlineSpread", "Scanline: Spread", 0.4, 0, 4),
        E("scanlineShading", "Scanline: Shading",
          ["Plain", "Sine Wave", "Triangle Wave", "Linear Ramp Up",
           "Linear Ramp Down"], 0),
        E("modulationFunc", "Scanline Modulation: Function",
          ["Off", "Sine Wave", "Triangle Wave", "Linear Ramp",
           "Sine Half Phase"], 0),
        F("modulationAmount", "Scanline Modulation: Amount (px)", 24, 0, 400),
        F("modulationPeriod", "Scanline Modulation: Period (px)", 90, 4, 1200),
        F("modulationPhase", "Scanline Modulation: Phase (deg)", 0, -720, 720),
        E("velocityCurve", "Velocity Curve", CURVE_OPTS, 0),
        F("velocityCurvePhase", "Velocity Curve Phase (deg)", 0, -360, 360),
        F("velocityCurveSmooth", "Velocity Curve Smoothness (%)", 15, 0, 100),
        F("velocityCurveFloor", "Velocity Curve Floor (%)", 0, 0, 100),
        E("spreadCurve", "Spread Curve", CURVE_OPTS, 0),
        F("spreadCurvePhase", "Spread Curve Phase (deg)", 0, -360, 360),
        F("spreadCurveSmooth", "Spread Curve Smoothness (%)", 15, 0, 100),
        F("spreadCurveFloor", "Spread Curve Floor (%)", 5, 0, 100),
        B("screenWrap", "Screen: Wrap", False),
        E("outputContinuity", "Screen: Output Continuity",
          ["None", "Fill Gaps (nearest)", "Fill Gaps (stretch)"], 1),
        F("fullscreenStretch", "Screen: Fullscreen Stretch (%)", 0, 0, 100),
        F("fadeStart", "Screen: Fade Start (%)", 0, 0, 100),
        F("fadeEnd", "Screen: Fade End (%)", 12, 0, 100),
        # Extensions
        F("velocityRandom", "Velocity Randomness (%)", 0, 0, 100),
        F("dripTintAmount", "Drip Tint Amount (%)", 0, 0, 100),
        C("dripTint", "Drip Tint Color", "#FF9A3C"),
        F("edgeSoftness", "Drip Edge Softness (px)", 1.5, 0, 24),
        B("meltOverOriginal", "Melt Over Original", True),
        F("seed", "Random Seed", 3, 0, 9999),
    ],
    [
        preset("Default"),
        preset("Classic Downward Melt", meltStep=90, velocity=2.2,
               spread=1.1),
        preset("Bright Drips Only", velocityCurve=6, spreadCurve=6,
               meltStep=120, velocity=2.6, spread=1.3),
        preset("Dark Drips", velocityCurve=1, spreadCurve=1, meltStep=100,
               velocity=2.0, spread=1.0),
        preset("Liquid Spread", meltStep=70, velocity=0.5, spread=2.4,
               spreadAlignment=-40),
        preset("Upward Smoke", direction=1, meltStep=110, velocity=1.8,
               spread=1.6, velocityCurve=2),
        preset("Sideways Smear", direction=2, meltStep=95, velocity=2.4,
               spread=0.9),
        preset("Wavy Scanlines", modulationFunc=1, modulationAmount=46,
               modulationPeriod=64, scanlineStep=55, meltStep=35),
        preset("Shaded Ribbons", shading=1, shadingAmount=70, meltStep=85,
               velocity=1.4, spread=1.8),
        preset("Glitch Columns", direction=0, meltStep=45, velocity=3.2,
               spread=0.25, velocityRandom=55, modulationFunc=3,
               modulationAmount=30, modulationPeriod=38),
        preset("Half Melted Transition", meltIntensity=48, meltStep=130,
               velocity=2.4, spread=1.2, fadeEnd=35),
        preset("Fullscreen Melt", fullscreenStretch=85, meltStep=80,
               velocity=2.0, spread=1.0, screenWrap=True),
        preset("Tinted Lava", dripTintAmount=42, dripTint="#FF5A1F",
               meltStep=105, velocity=1.9, spread=1.4, shading=2),
        preset("Subtle Heat Warp", meltStep=22, velocity=0.9, spread=0.7,
               modulationFunc=1, modulationAmount=9, modulationPeriod=150),
    ],
    [(1.0, r"""
float pm_intensity(vec2 q_uv, float q_which) {
    vec4 q_c;
    if (q_which < 0.5 && velocitySource_connected)
        q_c = fx_straight(textureLod(velocitySource, q_uv, 0.0));
    else if (q_which > 0.5 && spreadSource_connected)
        q_c = fx_straight(textureLod(spreadSource, q_uv, 0.0));
    else
        q_c = fx_straight(fx_src(q_uv));
    return st_chan(q_c, 0.0);
}
float pm_shade(float q_t, float q_mode, float q_phase) {
    float q_x = fract(q_t + q_phase / 360.0);
    int q_m = st_i(q_mode);
    if (q_m == 1) return 0.5 + 0.5 * sin(q_x * 6.2831853);
    if (q_m == 2) return 1.0 - abs(2.0 * q_x - 1.0);
    if (q_m == 3) return q_x;
    if (q_m == 4) return 1.0 - q_x;
    return 1.0;
}
vec4 aurea_main(vec2 uv) {
    vec2 q_dir = st_dir(direction);
    vec2 q_perp = vec2(-q_dir.y, q_dir.x);
    vec2 q_px = fx_px(uv);
    float q_along = dot(q_px, q_dir);
    float q_across = dot(q_px, q_perp);
    float q_frameLen = max(dot(aurea.region.zw, abs(q_dir)), 1.0);
    // Scanline modulation shifts whole lines sideways.
    float q_mod = 0.0;
    if (modulationFunc > 0.5) {
        float q_ph = q_across / max(modulationPeriod, 1.0)
                   + modulationPhase / 360.0;
        q_mod = (pm_shade(q_ph, modulationFunc, 0.0) - 0.5)
              * 2.0 * modulationAmount;
    }
    vec2 q_uv = uv + fx_uv(q_perp * q_mod);
    float q_inten = clamp(meltIntensity * 0.01, 0.0, 1.0);
    float q_maxReach = (velocity + spread) * meltStep * q_inten
                     + (scanlineVelocity + scanlineSpread) * scanlineStep
                       * q_inten + 8.0;
    // Backward gather: find source pixels whose [shift, shift+spread]
    // interval covers this output pixel. Exponential tap spacing.
    vec4 q_best = vec4(0.0);
    float q_bestScore = -1.0;
    float q_bestT = 0.0;
    for (int q_i = 0; q_i < 56; ++q_i) {
        float q_f = float(q_i) / 55.0;
        float q_back = q_f * q_f * max(q_maxReach, 1.0);
        vec2 q_sUv = q_uv - fx_uv(q_dir * q_back);
        if (screenWrap > 0.5) q_sUv = fract(q_sUv);
        else if (ob_inside(q_sUv) < 0.5 && q_back > 1.0) continue;
        float q_vi = pm_intensity(q_sUv, 0.0);
        float q_si = pm_intensity(q_sUv, 1.0);
        float q_vc = st_curve(q_vi, velocityCurve, velocityCurvePhase,
                              velocityCurveSmooth * 0.01,
                              velocityCurveFloor * 0.01);
        float q_sc = st_curve(q_si, spreadCurve, spreadCurvePhase,
                              spreadCurveSmooth * 0.01,
                              spreadCurveFloor * 0.01);
        float q_rnd = fx_hash(floor(fx_px(q_sUv)) + vec2(seed, 4.4));
        q_vc *= 1.0 + (q_rnd - 0.5) * velocityRandom * 0.02;
        float q_shift = velocity * q_vc * meltStep * q_inten
                      + scanlineVelocity * q_vc * scanlineStep * q_inten;
        float q_len = max(spread * q_sc * meltStep
                        + scanlineSpread * q_sc * scanlineStep, 0.0)
                    * q_inten + 1.0;
        float q_start = q_shift + spreadAlignment * 0.01 * q_len;
        float q_rel = q_back - q_start;
        if (q_rel < -edgeSoftness || q_rel > q_len + edgeSoftness) continue;
        float q_t = clamp(q_rel / max(q_len, 1.0), 0.0, 1.0);
        float q_cover = smoothstep(-edgeSoftness, edgeSoftness, q_rel)
                      * (1.0 - smoothstep(q_len - edgeSoftness,
                                          q_len + edgeSoftness, q_rel));
        // Priority: fastest / longest drips paint on top.
        float q_score = q_cover * (0.35 + q_vc) * (1.0 - q_t * 0.25);
        if (q_score > q_bestScore) {
            q_bestScore = q_score;
            q_best = fx_src(q_sUv);
            q_bestT = q_t;
        }
    }
    vec4 q_orig = fx_src(uv);
    vec4 q_res;
    if (q_bestScore < 0.0) {
        if (outputContinuity > 0.5) {
            vec2 q_fillUv = q_uv - fx_uv(q_dir * q_maxReach * 0.35
                * (outputContinuity > 1.5 ? 1.0 : 0.4));
            q_res = fx_src(screenWrap > 0.5 ? fract(q_fillUv) : q_fillUv);
        } else {
            q_res = meltOverOriginal > 0.5 ? q_orig : vec4(0.0);
        }
    } else {
        vec4 q_s = fx_straight(q_best);
        float q_sh = pm_shade(q_bestT, shading, shadingPhase);
        float q_sh2 = pm_shade(q_bestT, scanlineShading, shadingPhase);
        q_s.rgb *= mix(1.0, 0.35 + 0.85 * q_sh, shadingAmount * 0.01
                       * step(0.5, shading));
        q_s.rgb *= mix(1.0, 0.45 + 0.75 * q_sh2, shadingAmount * 0.01
                       * step(0.5, scanlineShading)
                       * step(0.5, scanlineStep));
        vec3 q_tint = fx_lin(clamp(dripTint.rgb, 0.0, 1.0));
        q_s.rgb = mix(q_s.rgb, q_tint * (0.4 + fx_luma(q_s.rgb)),
                      dripTintAmount * 0.01 * q_bestT);
        q_res = fx_out(q_s);
        if (meltOverOriginal > 0.5) {
            float q_k = clamp(q_bestScore, 0.0, 1.0);
            q_res = mix(q_orig, q_res, max(q_k, q_inten * 0.85));
        }
    }
    // Screen fades + fullscreen stretch compensation.
    float q_pos = clamp(q_along / q_frameLen, 0.0, 1.0);
    if (direction > 0.5 && direction < 1.5) q_pos = 1.0 - q_pos;
    if (direction > 2.5) q_pos = 1.0 - q_pos;
    float q_fade = smoothstep(0.0, max(fadeStart * 0.01, 0.001), q_pos)
                 * (1.0 - smoothstep(1.0 - fadeEnd * 0.01, 1.0, q_pos)
                    * step(0.5, fadeEnd));
    vec4 q_s2 = fx_straight(q_res);
    q_s2.rgb *= mix(1.0, q_fade, q_inten);
    if (fullscreenStretch > 0.5) {
        vec2 q_cUv = mix(uv, vec2(0.5) + (uv - vec2(0.5))
                         * (1.0 - fullscreenStretch * 0.004), q_inten);
        vec4 q_fs = fx_straight(fx_src(q_cUv));
        q_s2.rgb = mix(q_s2.rgb, q_fs.rgb, fullscreenStretch * 0.003);
    }
    return fx_out(q_s2);
}
""")],
    256)


# -------------------------------------------------------------- Pixel Stretch
PIXEL_STRETCH = plug(
    "pixel-stretch", "Pixel Stretch", "Satori Distort",
    "Organic nonlinear pixel stretching with subpixel accuracy: pixels "
    "grow by their brightness and the stretch is cumulative along each "
    "row or column, like an old analog TV. Driven by luma, RGB channels "
    "or an intensity layer.",
    [
        E("direction", "Direction", DIR_OPTS, 2),
        L("intensitySource", "Intensity Source"),
        E("channels", "Channels",
          ["Luma", "RGBA", "Red", "Green", "Blue", "Alpha",
           "Luma (no Alpha)", "RGB (no Alpha)"], 0),
        F("stretchIntensity", "Pixel Stretch Intensity (%)", 100, 0, 100),
        F("pixelStretch", "Pixel Stretch", 3.2, 0, 40),
        F("pixelSize", "Pixel Size", 0.65, 0.05, 8),
        E("stretchCurve", "Stretch Curve", CURVE_OPTS, 0),
        F("curvePhase", "Curve Phase (deg)", 0, -360, 360),
        F("curveSmoothness", "Curve Smoothness (%)", 15, 0, 100),
        F("curveFloor", "Curve Floor (%)", 0, 0, 100),
        F("curvePhaseSplit", "Curve Phase Split (RGB) (deg)", 0, -360, 360),
        F("stretchStartOffset", "Stretch Start Offset (%)", 0, 0, 100),
        E("distributionMode", "Distribution Mode",
          ["Constant", "Linear Ramp Up", "Linear Ramp Down"], 0),
        F("distributionRange", "Distribution Range", 2, 0, 4),
        F("imageShiftPhase", "Image Shift Phase (%)", 0, -100, 100),
        B("imageShiftSync", "Image Shift Phase Sync", True),
        E("shading", "Shading",
          ["Off", "Sine Wave", "Triangle Wave", "Linear Ramp Up",
           "Linear Ramp Down"], 0),
        F("shadingIntervalSize", "Shading Interval Size (px)", 26, 2, 400),
        F("shadingIntervalPhase", "Shading Interval Phase (deg)", 0, -720, 720),
        E("shadingChannels", "Shading Channel(s)", ["RGB", "Alpha"], 0),
        F("shadingOpacity", "Shading Opacity (%)", 35, 0, 100),
        E("edgeMode", "Edge Mode", EDGE_OPTS, 2),
        F("transparencyFeather", "Transparency Feather (px)", 8, 0, 200),
        # Extensions
        F("stretchRandom", "Per-Line Randomness (%)", 0, 0, 100),
        F("lineJitter", "Line Jitter (px)", 0, 0, 64),
        F("streakTintAmount", "Streak Tint Amount (%)", 0, 0, 100),
        C("streakTint", "Streak Tint Color", "#7FD4FF"),
        F("glowStreaks", "Streak Glow (%)", 0, 0, 200),
        B("bothDirections", "Stretch Both Directions", False),
        F("seed", "Random Seed", 9, 0, 9999),
    ],
    [
        preset("Default"),
        preset("Horizontal Highlights", direction=2, pixelStretch=4.5,
               pixelSize=0.6),
        preset("Vertical Light Streaks", direction=0, pixelStretch=5.5,
               pixelSize=0.55, stretchCurve=6),
        preset("Long Smear", direction=2, pixelStretch=11, pixelSize=0.4,
               distributionMode=1, distributionRange=0.7),
        preset("Dark Stretch", direction=3, stretchCurve=1,
               pixelStretch=4.2, pixelSize=0.7),
        preset("RGB Channel Split", channels=1, curvePhaseSplit=55,
               pixelStretch=3.8, pixelSize=0.65),
        preset("Line Stretch Right", direction=2, stretchStartOffset=52,
               pixelStretch=26, pixelSize=2.5, distributionMode=1,
               distributionRange=0.25),
        preset("Line Stretch Down", direction=0, stretchStartOffset=38,
               pixelStretch=24, pixelSize=2.2, distributionMode=1,
               distributionRange=0.3),
        preset("Analog TV Roll", direction=0, pixelStretch=2.6,
               pixelSize=0.85, shading=1, shadingIntervalSize=18,
               shadingOpacity=45, lineJitter=3),
        preset("Shaded Ribbons", direction=2, shading=2,
               shadingIntervalSize=34, shadingOpacity=55,
               pixelStretch=4.0),
        preset("Extend Narrow Image", direction=2, stretchStartOffset=68,
               distributionMode=1, distributionRange=0.15,
               pixelStretch=7, pixelSize=0.5, bothDirections=True),
        preset("Tinted Trails", direction=3, streakTintAmount=38,
               streakTint="#FF8FD0", glowStreaks=60, pixelStretch=5),
        preset("Subtle Drag", direction=2, stretchIntensity=42,
               pixelStretch=1.8, pixelSize=0.9),
        preset("Transparent Transition", direction=2, edgeMode=0,
               transparencyFeather=42, stretchStartOffset=30,
               distributionMode=1, distributionRange=0.5,
               pixelStretch=8, pixelSize=0.45),
    ],
    [(1.0, r"""
vec3 ps_intensity(vec2 q_uv) {
    vec4 q_c;
    if (intensitySource_connected)
        q_c = fx_straight(textureLod(intensitySource, q_uv, 0.0));
    else
        q_c = fx_straight(fx_src(q_uv));
    int q_m = st_i(channels);
    if (q_m == 1 || q_m == 7) return st_rgb(q_c);
    if (q_m == 2) return vec3(st_rgb(q_c).r);
    if (q_m == 3) return vec3(st_rgb(q_c).g);
    if (q_m == 4) return vec3(st_rgb(q_c).b);
    if (q_m == 5) return vec3(q_c.a);
    return vec3(st_chan(q_c, 0.0));
}
vec3 ps_factor(vec2 q_uv, float q_pos01) {
    vec3 q_i = ps_intensity(q_uv);
    vec3 q_c = vec3(
        st_curve(q_i.r, stretchCurve, curvePhase + curvePhaseSplit,
                 curveSmoothness * 0.01, curveFloor * 0.01),
        st_curve(q_i.g, stretchCurve, curvePhase,
                 curveSmoothness * 0.01, curveFloor * 0.01),
        st_curve(q_i.b, stretchCurve, curvePhase - curvePhaseSplit,
                 curveSmoothness * 0.01, curveFloor * 0.01));
    float q_dist = 1.0;
    float q_range = max(distributionRange, 0.01);
    float q_t = clamp((q_pos01 - stretchStartOffset * 0.01) / q_range,
                      0.0, 1.0);
    if (distributionMode > 0.5 && distributionMode < 1.5) q_dist = q_t;
    else if (distributionMode > 1.5) q_dist = 1.0 - q_t;
    float q_inten = clamp(stretchIntensity * 0.01, 0.0, 1.0);
    vec3 q_size = vec3(pixelSize) + q_c * pixelStretch * q_dist;
    return mix(vec3(1.0), q_size, q_inten);
}
vec4 aurea_main(vec2 uv) {
    vec2 q_dir = st_dir(direction);
    vec2 q_perp = vec2(-q_dir.y, q_dir.x);
    vec2 q_px = fx_px(uv);
    float q_frameLen = max(dot(aurea.region.zw, abs(q_dir)), 1.0);
    float q_across = dot(q_px, q_perp);
    float q_lineRnd = fx_hash(vec2(floor(q_across), seed));
    float q_jitter = (q_lineRnd - 0.5) * 2.0 * lineJitter;
    float q_randK = 1.0 + (q_lineRnd - 0.5) * stretchRandom * 0.02;
    // Position along the stretch axis, 0 at the edge we stretch away from.
    float q_pos = dot(q_px, q_dir);
    if (direction > 0.5 && direction < 1.5) q_pos = q_frameLen - q_pos;
    if (direction > 2.5) q_pos = q_frameLen - q_pos;
    float q_start = stretchStartOffset * 0.01 * q_frameLen;
    float q_shift = imageShiftPhase * 0.01 * q_frameLen;
    // Cumulative inverse map: output pos = integral of size factor over
    // source. Fixed-point: guess source, integrate factor start..guess,
    // correct. Integral sampled with 20 taps (vec3 for RGB channels).
    vec3 q_srcPos = vec3(q_pos);
    for (int q_iter = 0; q_iter < 3; ++q_iter) {
        vec3 q_avg = vec3(0.0);
        for (int q_i = 0; q_i < 20; ++q_i) {
            float q_f = (float(q_i) + 0.5) / 20.0;
            vec3 q_sp = mix(vec3(q_start), q_srcPos, q_f);
            vec2 q_sPx = q_perp * (q_across + q_jitter)
                       + q_dir * (direction > 0.5 && direction < 1.5
                                  || direction > 2.5
                                  ? q_frameLen - q_sp.x : q_sp.x);
            vec2 q_sUv = fx_uv(q_sPx);
            if (imageShiftSync < 0.5)
                q_sUv -= fx_uv(q_dir * q_shift);
            q_avg += ps_factor(q_sUv, q_sp.x / q_frameLen);
        }
        q_avg /= 20.0;
        q_avg *= q_randK;
        vec3 q_mapped = vec3(q_start)
                      + (q_srcPos - vec3(q_start)) * q_avg;
        q_srcPos += (vec3(q_pos) - q_mapped) / max(q_avg, vec3(0.05));
        q_srcPos = clamp(q_srcPos, vec3(-q_frameLen * 0.5),
                         vec3(q_frameLen * 1.5));
    }
    if (bothDirections > 0.5) {
        q_srcPos = mix(q_srcPos, vec3(q_frameLen) - q_srcPos, 0.18);
    }
    q_srcPos += q_shift;
    // Sample per channel at its own source position.
    vec3 q_col = vec3(0.0);
    float q_alpha = 0.0;
    for (int q_ch = 0; q_ch < 3; ++q_ch) {
        float q_sp = q_ch == 0 ? q_srcPos.x
                   : (q_ch == 1 ? q_srcPos.y : q_srcPos.z);
        float q_axis = (direction > 0.5 && direction < 1.5)
                    || direction > 2.5 ? q_frameLen - q_sp : q_sp;
        vec2 q_sPx = q_perp * (q_across + q_jitter) + q_dir * q_axis;
        vec2 q_sUv = fx_uv(q_sPx);
        vec4 q_c = st_src_edge(q_sUv, edgeMode);
        vec4 q_s = fx_straight(q_c);
        if (q_ch == 0) { q_col.r = q_s.r; q_alpha = q_s.a; }
        else if (q_ch == 1) q_col.g = q_s.g;
        else q_col.b = q_s.b;
        if (channels > 5.5) q_alpha = fx_src(uv).a;
    }
    // Shading pattern over the stretched image.
    if (shading > 0.5) {
        float q_ph = q_pos / max(shadingIntervalSize, 1.0)
                   + shadingIntervalPhase / 360.0;
        float q_x = fract(q_ph);
        float q_w = q_x;
        int q_m = st_i(shading);
        if (q_m == 1) q_w = 0.5 + 0.5 * sin(q_x * 6.2831853);
        else if (q_m == 2) q_w = 1.0 - abs(2.0 * q_x - 1.0);
        else if (q_m == 4) q_w = 1.0 - q_x;
        float q_dim = mix(1.0, 0.25 + 0.75 * q_w, shadingOpacity * 0.01);
        if (shadingChannels < 0.5) q_col *= q_dim;
        else q_alpha *= q_dim;
    }
    vec3 q_tint = fx_lin(clamp(streakTint.rgb, 0.0, 1.0));
    float q_lum = fx_luma(q_col);
    q_col = mix(q_col, q_tint * (0.35 + q_lum), streakTintAmount * 0.01);
    q_col += q_col * glowStreaks * 0.01 * smoothstep(0.25, 0.8, q_lum);
    if (edgeMode < 0.5 && transparencyFeather > 0.5) {
        float q_edgeDist = min(q_pos, q_frameLen - q_pos);
        q_alpha *= smoothstep(0.0, transparencyFeather, q_edgeDist);
    }
    return fx_out(vec4(q_col, q_alpha));
}
""")],
    128)


# ----------------------------------------------------------------- Pixelocybe
PIXELOCYBE = plug(
    "pixelocybe", "Pixelocybe", "Satori Stylize",
    "Hybrid mosaic/displacement filter: mosaic blocks are generated per "
    "pixel from luminosity (or a second input layer) through a curve, "
    "with per-channel modes, shading and luminosity transparency for "
    "psychedelic abstraction.",
    [
        E("channels", "Channels", CHAN_OPTS, 0),
        L("intensitySource", "Intensity Source"),
        F("mosaicWidth", "Mosaic Width (px)", 90, 1, 800),
        F("mosaicHeight", "Mosaic Height (px)", 90, 1, 800),
        E("shadingMode", "Shading",
          ["Off", "Horizontal", "Vertical", "Both Axes"], 3),
        F("shadingAmount", "Shading Amount (%)", 55, 0, 100),
        E("curveType", "Mosaic Curve Type", CURVE_OPTS, 0),
        F("curvePhase", "Mosaic Curve Phase (deg)", 0, -720, 720),
        F("curveSmoothness", "Curve Smoothness (%)", 25, 0, 100),
        F("curveFloor", "Curve Floor (%)", 4, 0, 100),
        F("curvePhaseSplit", "Curve Phase Split (RGB) (deg)", 0, -360, 360),
        F("offsetHorizontal", "Offset Horizontal (px)", 0, -800, 800),
        F("offsetVertical", "Offset Vertical (px)", 0, -800, 800),
        F("transparencyBelow", "Transparency Below (%)", 0, 0, 100),
        F("transparencyAbove", "Transparency Above (%)", 100, 0, 100),
        F("transparencyPhase", "Transparency Phase (deg)", 0, -360, 360),
        F("transparencySmoothing", "Transparency Smoothing (%)", 18, 0, 100),
        # Extensions
        F("evolutionSpeed", "Evolution Speed (deg/s)", 0, -360, 360),
        F("hueShiftSpeed", "Hue Shift Speed (deg/s)", 0, -360, 360),
        F("blockGap", "Block Gap (px)", 0, 0, 48),
        F("cornerRadius", "Block Corner Radius (%)", 0, 0, 50),
        E("gapFill", "Gap Fill", ["Transparent", "Gap Color", "Original"], 0),
        C("gapColor", "Gap Color", "#101014"),
        F("brickOffset", "Brick Offset (%)", 0, 0, 100),
        F("zoomInside", "Zoom Inside Blocks (%)", 100, 25, 400),
        F("displacement", "Extra Displacement (px)", 0, 0, 200),
        A("displaceAngle", "Displacement Angle", 45),
        F("intensityBlur", "Intensity Blur (px)", 6, 0, 80),
        F("inputBlack", "Intensity Input Black (%)", 0, 0, 100),
        F("inputWhite", "Intensity Input White (%)", 100, 0, 100),
        B("showBlocks", "Show Block Size Map", False),
        F("seed", "Random Seed", 4, 0, 9999),
    ],
    [
        preset("Default"),
        preset("Adaptive Mosaic", mosaicWidth=110, mosaicHeight=110,
               curveType=0),
        preset("Bright Detail", curveType=1, mosaicWidth=100,
               mosaicHeight=100),
        preset("Psychedelic Trip", curveType=2, curvePhase=70,
               evolutionSpeed=55, hueShiftSpeed=28, mosaicWidth=130,
               mosaicHeight=130, channels=1, curvePhaseSplit=45),
        preset("RGB Phase Split", channels=1, curvePhaseSplit=80,
               mosaicWidth=95, mosaicHeight=95),
        preset("Stepped Blocks", curveType=4, curveSmoothness=5,
               mosaicWidth=120, mosaicHeight=80),
        preset("Wide Scan Blocks", mosaicWidth=260, mosaicHeight=42,
               shadingMode=1),
        preset("Tall Column Blocks", mosaicWidth=42, mosaicHeight=260,
               shadingMode=2),
        preset("Transparency Key", transparencyBelow=28,
               transparencyAbove=88, transparencySmoothing=30,
               mosaicWidth=80, mosaicHeight=80),
        preset("Rounded Tiles", blockGap=5, cornerRadius=38, gapFill=1,
               mosaicWidth=85, mosaicHeight=85),
        preset("Brick Mosaic", brickOffset=50, mosaicWidth=120,
               mosaicHeight=60, blockGap=3, gapFill=2),
        preset("Zoomed Cells", zoomInside=230, mosaicWidth=100,
               mosaicHeight=100, displacement=18),
        preset("Fine To Coarse", curveType=6, mosaicWidth=170,
               mosaicHeight=170, curveFloor=2),
        preset("Block Map View", showBlocks=True, mosaicWidth=120,
               mosaicHeight=120, channels=1),
    ],
    [
        (0.5, r"""
vec4 aurea_main(vec2 uv) {
    // Intensity field, smoothed along the shading axes.
    vec2 q_uv = uv + fx_uv(vec2(offsetHorizontal, offsetVertical));
    vec4 q_c;
    if (intensitySource_connected)
        q_c = fx_straight(textureLod(intensitySource, q_uv, 0.0));
    else
        q_c = fx_straight(fx_src(q_uv));
    vec3 q_i = st_rgb(q_c);
    float q_r = max(intensityBlur, 0.0)
              * (0.25 + shadingAmount * 0.01);
    if (shadingMode > 0.5 && q_r > 0.5) {
        vec3 q_sum = q_i; float q_w = 1.0;
        for (int q_k = 1; q_k <= 4; ++q_k) {
            float q_off = q_r * float(q_k) * 0.5;
            float q_wk = exp(-0.45 * float(q_k));
            if (shadingMode < 1.5 || shadingMode > 2.5) {
                vec2 q_p = q_uv + fx_uv(vec2(q_off, 0.0));
                vec2 q_m = q_uv - fx_uv(vec2(q_off, 0.0));
                q_sum += (st_rgb(fx_straight(fx_src(q_p)))
                        + st_rgb(fx_straight(fx_src(q_m)))) * q_wk;
                q_w += 2.0 * q_wk;
            }
            if (shadingMode > 1.5) {
                vec2 q_p = q_uv + fx_uv(vec2(0.0, q_off));
                vec2 q_m = q_uv - fx_uv(vec2(0.0, q_off));
                q_sum += (st_rgb(fx_straight(fx_src(q_p)))
                        + st_rgb(fx_straight(fx_src(q_m)))) * q_wk;
                q_w += 2.0 * q_wk;
            }
        }
        q_i = mix(q_i, q_sum / q_w, shadingAmount * 0.01);
    }
    float q_lo = inputBlack * 0.01;
    float q_hi = max(inputWhite * 0.01, q_lo + 0.01);
    q_i = clamp((q_i - q_lo) / (q_hi - q_lo), 0.0, 1.0);
    return vec4(q_i, q_c.a);
}
"""),
        (1.0, r"""
vec2 pc_block_uv(vec2 q_px, vec2 q_block) {
    vec2 q_b = max(q_block, vec2(1.0));
    float q_row = floor(q_px.y / q_b.y);
    float q_brick = mod(q_row, 2.0) * brickOffset * 0.01 * q_b.x;
    vec2 q_p = q_px + vec2(q_brick, 0.0);
    vec2 q_cell = floor(q_p / q_b);
    vec2 q_center = (q_cell + 0.5) * q_b - vec2(q_brick, 0.0);
    vec2 q_local = (q_p - (q_cell + 0.5) * q_b) / q_b;
    vec2 q_sample = q_center + q_local * q_b
                  / max(zoomInside * 0.01, 0.05);
    q_sample += fx_dir(displaceAngle) * displacement
              * (fx_hash(q_cell + vec2(seed, 2.2)) - 0.5);
    return fx_uv(q_sample);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_inten = textureLod(fxa, uv, 0.0);
    vec2 q_px = fx_px(uv);
    float q_phase = curvePhase + aurea.time.x * evolutionSpeed;
    vec3 q_curve = vec3(
        st_curve(q_inten.r, curveType, q_phase + curvePhaseSplit,
                 curveSmoothness * 0.01, curveFloor * 0.01),
        st_curve(q_inten.g, curveType, q_phase,
                 curveSmoothness * 0.01, curveFloor * 0.01),
        st_curve(q_inten.b, curveType, q_phase - curvePhaseSplit,
                 curveSmoothness * 0.01, curveFloor * 0.01));
    float q_lumaI = dot(q_inten.rgb, vec3(0.2126, 0.7152, 0.0722));
    float q_lumaCurve = st_curve(q_lumaI, curveType, q_phase,
                                 curveSmoothness * 0.01,
                                 curveFloor * 0.01);
    int q_m = st_i(channels);
    vec3 q_amount = vec3(q_lumaCurve);
    if (q_m == 1) q_amount = q_curve;
    else if (q_m == 2) q_amount = vec3(q_curve.r);
    else if (q_m == 3) q_amount = vec3(q_curve.g);
    else if (q_m == 4) q_amount = vec3(q_curve.b);
    else if (q_m == 5) q_amount = vec3(st_curve(q_inten.a, curveType,
        q_phase, curveSmoothness * 0.01, curveFloor * 0.01));
    vec2 q_maxBlock = vec2(mosaicWidth, mosaicHeight);
    vec3 q_col = vec3(0.0);
    float q_alpha = 0.0;
    vec2 q_blockUsed = vec2(1.0);
    for (int q_ch = 0; q_ch < 3; ++q_ch) {
        float q_amt = q_ch == 0 ? q_amount.x
                    : (q_ch == 1 ? q_amount.y : q_amount.z);
        vec2 q_block = mix(vec2(1.0), q_maxBlock, clamp(q_amt, 0.0, 1.0));
        if (q_ch == 1) q_blockUsed = q_block;
        vec2 q_sUv = pc_block_uv(q_px, q_block);
        vec4 q_s = fx_straight(fx_src(q_sUv));
        if (q_ch == 0) { q_col.r = q_s.r; q_alpha = q_s.a; }
        else if (q_ch == 1) q_col.g = q_s.g;
        else q_col.b = q_s.b;
    }
    if (q_m >= 2 && q_m <= 4) {
        vec4 q_o = fx_straight(fx_src(uv));
        if (q_m == 2) q_col.gb = q_o.gb;
        else if (q_m == 3) q_col.rb = q_o.rb;
        else q_col.rg = q_o.rg;
    }
    // Block gap / rounded corners (extension).
    if (blockGap > 0.5 || cornerRadius > 0.5) {
        vec2 q_b = max(q_blockUsed, vec2(1.0));
        vec2 q_local = abs(fract(q_px / q_b) - 0.5) * q_b;
        vec2 q_half = q_b * 0.5 - vec2(blockGap * 0.5);
        float q_rad = cornerRadius * 0.01 * min(q_b.x, q_b.y);
        vec2 q_q = q_local - (q_half - q_rad);
        float q_d = length(max(q_q, vec2(0.0)))
                  + min(max(q_q.x, q_q.y), 0.0) - q_rad;
        float q_inside = 1.0 - smoothstep(-1.0, 1.0, q_d);
        if (gapFill < 0.5) q_alpha *= q_inside;
        else if (gapFill < 1.5) {
            vec3 q_gc = fx_lin(clamp(gapColor.rgb, 0.0, 1.0));
            q_col = mix(q_gc, q_col, q_inside);
        } else {
            q_col = mix(fx_straight(fx_src(uv)).rgb, q_col, q_inside);
        }
    }
    // Luminosity transparency.
    float q_tp = fract(q_lumaI + transparencyPhase / 360.0);
    float q_smooth = max(transparencySmoothing * 0.01, 0.001);
    float q_keep = smoothstep(transparencyBelow * 0.01 - q_smooth,
                              transparencyBelow * 0.01 + q_smooth, q_tp)
                 * (1.0 - smoothstep(transparencyAbove * 0.01 - q_smooth,
                                     transparencyAbove * 0.01 + q_smooth,
                                     q_tp));
    q_alpha *= q_keep;
    if (abs(hueShiftSpeed) > 0.01) {
        float q_ang = aurea.time.x * hueShiftSpeed * 0.0174533;
        q_col = ob_hue(q_col, q_ang);
    }
    if (showBlocks > 0.5) {
        q_col = q_amount;
        q_alpha = 1.0;
    }
    return fx_out(vec4(q_col, q_alpha));
}
"""),
    ],
    64)


# ------------------------------------------------------------ Recursive Mosaic
RECURSIVE = plug(
    "recursive-mosaic", "Recursive Mosaic", "Satori Stylize",
    "Pixelization that subdivides a grid recursively: detailed areas "
    "split into finer blocks while flat areas stay coarse, preserving or "
    "discarding as much detail as you like. Also great for JPEG-artifact "
    "looks.",
    [
        E("channels", "Channels",
          ["Luminosity", "RGB", "Red", "Green", "Blue", "Alpha"], 0),
        F("mosaicIntensity", "Mosaic Intensity", 0.55, 0, 1),
        L("intensitySource", "Intensity Source"),
        I("gridWidth", "Grid Width", 8, 1, 64),
        I("gridHeight", "Grid Height", 8, 1, 64),
        I("maxIterations", "Maximum Iterations", 5, 0, 10),
        E("curveType", "Curve", CURVE_OPTS, 0),
        F("curvePhase", "Curve Phase (deg)", 0, -720, 720),
        F("curveSmoothness", "Curve Smoothness (%)", 20, 0, 100),
        F("curveFloor", "Curve Floor (%)", 0, 0, 100),
        F("curvePhaseSplit", "Curve Phase Split (RGB) (deg)", 0, -360, 360),
        # Extensions
        F("detailSensitivity", "Detail Sensitivity (%)", 100, 10, 400),
        F("detailBlur", "Detail Blur (px)", 5, 0, 64),
        E("fillMode", "Block Fill",
          ["Average Color", "Center Sample", "Gradient", "JPEG-ish DCT"], 0),
        F("jpegQuality", "JPEG Quality (%)", 35, 1, 100),
        F("colorJitter", "Color Jitter (%)", 0, 0, 100),
        F("borderWidth", "Border Width (px)", 0, 0, 24),
        C("borderColor", "Border Color", "#14120E"),
        F("borderOpacity", "Border Opacity (%)", 60, 0, 100),
        F("blockGap", "Block Gap (px)", 0, 0, 32),
        F("evolutionSpeed", "Evolution Speed (deg/s)", 0, -360, 360),
        F("minBlockPx", "Minimum Block Size (px)", 2, 1, 64),
        B("showLevels", "Show Recursion Levels", False),
        B("keepAlpha", "Keep Source Alpha", True),
        F("intensityBlack", "Intensity Input Black (%)", 0, 0, 100),
        F("intensityWhite", "Intensity Input White (%)", 100, 0, 100),
        B("invertIntensity", "Invert Intensity", False),
        F("thresholdGamma", "Threshold Gamma", 1.0, 0.2, 3),
        F("blockSaturation", "Block Saturation (%)", 100, 0, 300),
        F("blockContrast", "Block Contrast (%)", 100, 0, 300),
        F("seed", "Random Seed", 6, 0, 9999),
    ],
    [
        preset("Default"),
        preset("Detail Mosaic", mosaicIntensity=0.45, maxIterations=6),
        preset("Coarse Quadtree", mosaicIntensity=0.8, gridWidth=5,
               gridHeight=5, maxIterations=3),
        preset("Fine Detail Kept", mosaicIntensity=0.3, gridWidth=12,
               gridHeight=12, maxIterations=7, detailSensitivity=150),
        preset("Almost Original", mosaicIntensity=0.12, maxIterations=8),
        preset("Largest Blocks Only", mosaicIntensity=1.0, gridWidth=6,
               gridHeight=6, maxIterations=4),
        preset("JPEG Artifacts", fillMode=3, jpegQuality=28,
               mosaicIntensity=0.6, gridWidth=16, gridHeight=16,
               maxIterations=2),
        preset("Heavy JPEG", fillMode=3, jpegQuality=8,
               mosaicIntensity=0.75, gridWidth=10, gridHeight=10,
               maxIterations=1, colorJitter=12),
        preset("Outlined Tree", borderWidth=2, borderOpacity=75,
               mosaicIntensity=0.55, maxIterations=5),
        preset("RGB Split Mosaic", channels=1, curvePhaseSplit=60,
               mosaicIntensity=0.6, maxIterations=5),
        preset("Gradient Blocks", fillMode=2, mosaicIntensity=0.5,
               maxIterations=5),
        preset("Pop Tiles", colorJitter=28, blockGap=3,
               mosaicIntensity=0.65, gridWidth=7, gridHeight=7),
        preset("Animated Evolution", evolutionSpeed=40, curveType=2,
               mosaicIntensity=0.6, maxIterations=5),
        preset("Level View", showLevels=True, mosaicIntensity=0.55,
               maxIterations=6),
    ],
    [
        (0.5, r"""
vec4 aurea_main(vec2 uv) {
    // Blurred colour (block average source) + detail energy per channel.
    vec4 q_b = fx_blur_src(uv, max(detailBlur, 1.0), 24);
    vec2 q_s = fx_uv(vec2(2.5));
    vec3 q_c = st_rgb(fx_straight(q_b));
    vec3 q_gx = st_rgb(fx_straight(fx_src(uv + vec2(q_s.x, 0.0))))
              - st_rgb(fx_straight(fx_src(uv - vec2(q_s.x, 0.0))));
    vec3 q_gy = st_rgb(fx_straight(fx_src(uv + vec2(0.0, q_s.y))))
              - st_rgb(fx_straight(fx_src(uv - vec2(0.0, q_s.y))));
    vec3 q_detail = clamp((abs(q_gx) + abs(q_gy)) * 1.6, 0.0, 1.0);
    if (intensitySource_connected) {
        vec3 q_i = st_rgb(fx_straight(
            textureLod(intensitySource, uv, 0.0)));
        q_detail = mix(q_detail, q_i, 0.65);
    }
    float q_lo = intensityBlack * 0.01;
    float q_hi = max(intensityWhite * 0.01, q_lo + 0.01);
    q_detail = clamp((q_detail - q_lo) / (q_hi - q_lo), 0.0, 1.0);
    if (invertIntensity > 0.5) q_detail = vec3(1.0) - q_detail;
    return vec4(q_detail, q_b.a);
}
"""),
        (1.0, r"""
// Descend the quadtree for one channel amount; returns cell centre uv,
// cell size px in zw via out params packed in a vec4.
vec4 rm_descend(vec2 q_px, float q_chanAmt, float q_phase) {
    vec2 q_frame = max(aurea.region.zw, vec2(1.0));
    vec2 q_cellSize = q_frame / vec2(max(float(gridWidth), 1.0),
                                     max(float(gridHeight), 1.0));
    vec2 q_cellOrigin = floor(q_px / q_cellSize) * q_cellSize;
    float q_level = 0.0;
    for (int q_i = 0; q_i < 10; ++q_i) {
        if (q_i >= maxIterations) break;
        if (min(q_cellSize.x, q_cellSize.y) * 0.5 < minBlockPx) break;
        vec2 q_center = q_cellOrigin + q_cellSize * 0.5;
        vec4 q_d = textureLod(fxa, fx_uv(q_center), 0.0);
        float q_complex = dot(q_d.rgb, vec3(0.3333));
        int q_m = st_i(channels);
        if (q_m == 1) q_complex = q_chanAmt;
        float q_thresh = st_curve(q_complex * detailSensitivity * 0.01,
                                  curveType, q_phase,
                                  curveSmoothness * 0.01,
                                  curveFloor * 0.01);
        // Subdivide while complexity beats the intensity-scaled threshold.
        q_thresh = pow(clamp(q_thresh, 0.0, 1.0),
                       1.0 / max(thresholdGamma, 0.05));
        if (q_thresh < mosaicIntensity) break;
        q_cellSize *= 0.5;
        q_cellOrigin = q_cellOrigin
            + floor((q_px - q_cellOrigin) / q_cellSize) * q_cellSize;
        q_level += 1.0;
    }
    vec2 q_center = q_cellOrigin + q_cellSize * 0.5;
    return vec4(fx_uv(q_center), q_cellSize.x, q_level);
}
vec4 aurea_main(vec2 uv) {
    vec2 q_px = fx_px(uv);
    float q_phase = curvePhase + aurea.time.x * evolutionSpeed;
    vec4 q_detailHere = textureLod(fxa, uv, 0.0);
    vec3 q_col = vec3(0.0);
    float q_alpha = fx_src(uv).a;
    float q_levelUsed = 0.0;
    vec2 q_cellUsed = vec2(8.0);
    for (int q_ch = 0; q_ch < 3; ++q_ch) {
        float q_amt = q_ch == 0 ? q_detailHere.r
                    : (q_ch == 1 ? q_detailHere.g : q_detailHere.b);
        float q_ph = q_phase + (q_ch == 0 ? curvePhaseSplit
                     : (q_ch == 2 ? -curvePhaseSplit : 0.0));
        vec4 q_cell = rm_descend(q_px, q_amt, q_ph);
        if (q_ch == 1) { q_levelUsed = q_cell.w; q_cellUsed = vec2(q_cell.z); }
        vec4 q_avg = fx_blur_src(q_cell.xy, max(q_cell.z * 0.32, 1.0), 16);
        vec4 q_s = fx_straight(q_avg);
        if (fillMode > 0.5 && fillMode < 1.5) {
            q_s = fx_straight(fx_src(q_cell.xy));
        } else if (fillMode > 1.5 && fillMode < 2.5) {
            vec2 q_local = fract(q_px / max(q_cell.z, 1.0)) - 0.5;
            q_s.rgb *= 1.0 + (q_local.x + q_local.y) * 0.55;
        } else if (fillMode > 2.5) {
            vec2 q_local = fract(q_px / max(q_cell.z, 1.0));
            float q_q = jpegQuality * 0.01;
            float q_basis = cos(q_local.x * 3.14159265)
                          * cos(q_local.y * 3.14159265);
            float q_basis2 = cos(q_local.x * 6.2831853)
                           * cos(q_local.y * 3.14159265);
            q_s.rgb *= 1.0 + (q_basis * 0.22 + q_basis2 * 0.12)
                     * (1.0 - q_q);
            q_s.rgb = floor(q_s.rgb * mix(6.0, 64.0, q_q) + 0.5)
                    / mix(6.0, 64.0, q_q);
        }
        if (q_ch == 0) q_col.r = q_s.r;
        else if (q_ch == 1) { q_col.g = q_s.g; q_alpha = q_s.a; }
        else q_col.b = q_s.b;
    }
    int q_m = st_i(channels);
    if (q_m >= 2 && q_m <= 5) {
        vec4 q_o = fx_straight(fx_src(uv));
        if (q_m == 2) q_col.gb = q_o.gb;
        else if (q_m == 3) q_col.rb = q_o.rb;
        else if (q_m == 4) q_col.rg = q_o.rg;
        else q_alpha = q_col.g;
    }
    q_col = ob_sat(q_col, blockSaturation * 0.01);
    q_col = (q_col - vec3(0.18)) * (blockContrast * 0.01) + vec3(0.18);
    float q_jit = fx_hash(floor(q_px / max(q_cellUsed, vec2(1.0)))
                          + vec2(seed, 5.5)) - 0.5;
    q_col *= 1.0 + q_jit * colorJitter * 0.02;
    if (borderWidth > 0.5 || blockGap > 0.5) {
        vec2 q_local = abs(fract(q_px / max(q_cellUsed, vec2(1.0))) - 0.5)
                     * q_cellUsed;
        float q_edge = min(q_cellUsed.x * 0.5 - q_local.x,
                           q_cellUsed.y * 0.5 - q_local.y);
        float q_bw = max(borderWidth, blockGap * 0.5);
        float q_line = 1.0 - smoothstep(q_bw - 0.5, q_bw + 0.5, q_edge);
        vec3 q_bc = fx_lin(clamp(borderColor.rgb, 0.0, 1.0));
        q_col = mix(q_col, q_bc, q_line * borderOpacity * 0.01);
        if (blockGap > borderWidth) q_alpha *= 1.0 - q_line * 0.85;
    }
    if (showLevels > 0.5) {
        float q_t = q_levelUsed / max(float(maxIterations), 1.0);
        q_col = fx_hsv2rgb(vec3(fract(q_t * 0.75 + 0.62), 0.75, 0.35 + q_t * 0.65));
        q_alpha = 1.0;
    }
    if (keepAlpha > 0.5) q_alpha = fx_src(uv).a;
    return fx_out(vec4(q_col, q_alpha));
}
"""),
    ],
    32)


# ----------------------------------------------------------------- Split Blur
SPLIT_BLUR = plug(
    "split-blur", "Split Blur", "Satori Blur & Sharpen",
    "Kaleidoscopic painterly blur: the image splits into rotating copies "
    "whose distance is driven by pixel luminosity through a curve, with "
    "grouping and luma-driven twirl rotation.",
    [
        E("channels", "Channels", CHAN_OPTS, 0),
        L("intensitySource", "Intensity Source"),
        F("blurLevel", "Blur Level (px)", 90, 0, 1024),
        I("splitCount", "Split Count", 9, 1, 32),
        A("splitsRotation", "Splits Rotation", 0),
        F("splitsGrouping", "Splits Grouping (%)", 0, 0, 100),
        E("curveType", "Curve", CURVE_OPTS, 0),
        F("curvePhase", "Curve Phase (deg)", 0, -720, 720),
        F("curveSmoothness", "Curve Smoothness (%)", 25, 0, 100),
        F("curveFloor", "Curve Floor (%)", 6, 0, 100),
        F("curvePhaseSplit", "Curve Phase Split (RGB) (deg)", 0, -360, 360),
        A("twirlAngle", "Twirl Angle", 0),
        L("twirlSource", "Twirl Intensity Source"),
        E("twirlCurve", "Twirl Curve", CURVE_OPTS, 0),
        F("twirlCurvePhase", "Twirl Curve Phase (deg)", 0, -720, 720),
        E("edgeMode", "Edge Mode", EDGE_OPTS, 3),
        # Extensions
        F("splitIntensity", "Split Intensity (%)", 100, 0, 100),
        F("preBlur", "Pre-Blur (px)", 6, 0, 80),
        F("centerWeight", "Center Copy Weight (%)", 22, 0, 100),
        F("radiusRandom", "Radius Randomness (%)", 0, 0, 100),
        F("angleRandom", "Angle Randomness (deg)", 0, 0, 180),
        F("spinSpeed", "Spin Speed (deg/s)", 0, -360, 360),
        F("spectrumAmount", "Spectral Tint (%)", 0, 0, 100),
        F("copyFade", "Copy Fade By Angle (%)", 0, 0, 100),
        E("copyBlend", "Copy Blend",
          ["Average", "Screen", "Lighten", "Additive"], 0),
        F("distanceBlur", "Blur Grows With Distance (%)", 30, 0, 100),
        B("keepAlpha", "Keep Source Alpha", True),
        F("intensityBlack", "Intensity Input Black (%)", 0, 0, 100),
        F("intensityWhite", "Intensity Input White (%)", 100, 0, 100),
        B("invertDistance", "Invert Split Distance", False),
        F("twirlSmoothness", "Twirl Curve Smoothness (%)", 25, 0, 100),
        F("distanceGamma", "Distance Gamma", 1.0, 0.2, 3),
        F("seed", "Random Seed", 8, 0, 9999),
    ],
    [
        preset("Default"),
        preset("Soft Painterly Blur", blurLevel=42, splitCount=14,
               preBlur=12, centerWeight=35),
        preset("Split Halo", blurLevel=150, splitCount=8, centerWeight=8),
        preset("Kaleidoscope", blurLevel=190, splitCount=12,
               splitsGrouping=55, curveType=2),
        preset("Twirl Flower", blurLevel=165, splitCount=10,
               twirlAngle=140, twirlCurve=0),
        preset("Ghost Pair", blurLevel=120, splitCount=2, centerWeight=45,
               splitsRotation=24),
        preset("Triangle Ghosts", blurLevel=140, splitCount=3,
               centerWeight=20),
        preset("RGB Split Blur", channels=1, curvePhaseSplit=70,
               blurLevel=130, splitCount=9),
        preset("Spectral Split", spectrumAmount=65, blurLevel=160,
               splitCount=16, copyBlend=1),
        preset("Dreamy Disc", blurLevel=85, splitCount=24, preBlur=18,
               copyBlend=1, centerWeight=15),
        preset("Crystal Shards", blurLevel=220, splitCount=6,
               splitsGrouping=80, angleRandom=22, radiusRandom=35),
        preset("Spinning Kaleido", blurLevel=175, splitCount=12,
               spinSpeed=24, twirlAngle=70),
        preset("Dark Areas Split", curveType=1, blurLevel=150,
               splitCount=10),
        preset("Double Vision", blurLevel=95, splitCount=2,
               centerWeight=0, splitsGrouping=100, splitsRotation=90),
    ],
    [
        (0.5, r"""
vec4 aurea_main(vec2 uv) {
    return fx_blur_src(uv, max(preBlur, 0.5), 24);
}
"""),
        (1.0, r"""
vec3 sb_intensity(vec2 q_uv, float q_twirl) {
    vec4 q_c;
    if (q_twirl > 0.5 && twirlSource_connected)
        q_c = fx_straight(textureLod(twirlSource, q_uv, 0.0));
    else if (q_twirl < 0.5 && intensitySource_connected)
        q_c = fx_straight(textureLod(intensitySource, q_uv, 0.0));
    else
        q_c = fx_straight(fx_src(q_uv));
    int q_m = st_i(channels);
    if (q_m == 1) return st_rgb(q_c);
    if (q_m == 2) return vec3(st_rgb(q_c).r);
    if (q_m == 3) return vec3(st_rgb(q_c).g);
    if (q_m == 4) return vec3(st_rgb(q_c).b);
    if (q_m == 5) return vec3(q_c.a);
    return vec3(st_chan(q_c, 0.0));
}
vec4 aurea_main(vec2 uv) {
    vec3 q_i = sb_intensity(uv, 0.0);
    float q_lo = intensityBlack * 0.01;
    float q_hi = max(intensityWhite * 0.01, q_lo + 0.01);
    q_i = clamp((q_i - q_lo) / (q_hi - q_lo), 0.0, 1.0);
    if (invertDistance > 0.5) q_i = vec3(1.0) - q_i;
    vec3 q_ti = sb_intensity(uv, 1.0);
    vec3 q_dist = vec3(
        st_curve(q_i.r, curveType, curvePhase + curvePhaseSplit,
                 curveSmoothness * 0.01, curveFloor * 0.01),
        st_curve(q_i.g, curveType, curvePhase,
                 curveSmoothness * 0.01, curveFloor * 0.01),
        st_curve(q_i.b, curveType, curvePhase - curvePhaseSplit,
                 curveSmoothness * 0.01, curveFloor * 0.01));
    float q_twirlAmt = st_curve(q_ti.g, twirlCurve, twirlCurvePhase,
                                twirlSmoothness * 0.01, 0.0);
    q_dist = pow(clamp(q_dist, 0.0, 1.0),
                 vec3(1.0 / max(distanceGamma, 0.05)));
    float q_baseAng = splitsRotation + twirlAngle * q_twirlAmt
                    + aurea.time.x * spinSpeed * 0.0174533;
    float q_inten = clamp(splitIntensity * 0.01, 0.0, 1.0);
    vec3 q_radius = q_dist * blurLevel * q_inten;
    int q_count = int(clamp(float(splitCount), 1.0, 32.0));
    vec3 q_sum = vec3(0.0);
    vec3 q_maxc = vec3(0.0);
    float q_wsum = 0.0;
    float q_alpha = 0.0;
    // Centre copy.
    vec4 q_center = fx_straight(textureLod(fxa, uv, 0.0));
    float q_cw = centerWeight * 0.01 * float(q_count) * 0.35;
    q_sum += q_center.rgb * q_cw;
    q_wsum += q_cw;
    q_alpha = q_center.a;
    for (int q_k = 0; q_k < 32; ++q_k) {
        if (q_k >= q_count) break;
        float q_f = float(q_k) / float(q_count);
        float q_ang = q_baseAng + q_f * 6.2831853;
        // Grouping quantises directions into fewer clusters.
        float q_groups = max(floor(float(q_count)
                             * (1.0 - splitsGrouping * 0.009)), 1.0);
        float q_gAng = floor(q_f * q_groups) / q_groups * 6.2831853;
        q_ang = mix(q_ang, q_baseAng + q_gAng, splitsGrouping * 0.01);
        float q_rnd = fx_hash(vec2(float(q_k), seed));
        q_ang += (q_rnd - 0.5) * angleRandom * 0.0174533;
        vec2 q_dirv = vec2(cos(q_ang), sin(q_ang));
        float q_fade = 1.0 - copyFade * 0.01 * q_f;
        vec3 q_copy = vec3(0.0);
        for (int q_ch = 0; q_ch < 3; ++q_ch) {
            float q_r = q_ch == 0 ? q_radius.x
                      : (q_ch == 1 ? q_radius.y : q_radius.z);
            q_r *= 1.0 + (fx_hash(vec2(float(q_k * 3 + q_ch), seed)) - 0.5)
                   * radiusRandom * 0.02;
            vec2 q_sUv = uv + fx_uv(q_dirv * q_r);
            vec4 q_s;
            if (distanceBlur > 1.0 && q_r > 24.0) {
                q_s = fx_straight(textureLod(fxa, st_edge(q_sUv, edgeMode), 0.0));
            } else {
                q_s = fx_straight(st_src_edge(q_sUv, edgeMode));
            }
            if (q_ch == 0) q_copy.r = q_s.r;
            else if (q_ch == 1) { q_copy.g = q_s.g; q_alpha = max(q_alpha, q_s.a); }
            else q_copy.b = q_s.b;
        }
        if (spectrumAmount > 0.5) {
            vec3 q_spec = fx_hsv2rgb(vec3(q_f, 0.65, 1.0));
            q_copy = mix(q_copy, q_copy * q_spec * 1.6,
                         spectrumAmount * 0.01);
        }
        q_sum += q_copy * q_fade;
        q_maxc = max(q_maxc, q_copy * q_fade);
        q_wsum += q_fade;
    }
    vec3 q_col = q_sum / max(q_wsum, 1e-5);
    if (copyBlend > 0.5 && copyBlend < 1.5)
        q_col = 1.0 - (1.0 - q_col) * (1.0 - q_maxc * 0.55);
    else if (copyBlend > 1.5 && copyBlend < 2.5)
        q_col = mix(q_col, q_maxc, 0.65);
    else if (copyBlend > 2.5)
        q_col = q_sum / max(float(q_count) * 0.45, 1.0);
    int q_m = st_i(channels);
    if (q_m >= 2 && q_m <= 4) {
        vec4 q_o = fx_straight(fx_src(uv));
        if (q_m == 2) q_col.gb = q_o.gb;
        else if (q_m == 3) q_col.rb = q_o.rb;
        else q_col.rg = q_o.rg;
    }
    if (keepAlpha > 0.5) q_alpha = fx_src(uv).a;
    return fx_out(vec4(q_col, q_alpha));
}
"""),
    ],
    384)


# ------------------------------------------------------------------ Time Bend
TIME_BEND = plug(
    "time-bend", "Time Bend", "Satori Time",
    "Better Time Displacement: a mapping source's luminosity distributes "
    "blending across a sequence of frames with editable transition curves, "
    "blend modes, overflow handling and loops. Shader version blends "
    "connected time layers plus a history echo (no arbitrary timeline "
    "access).",
    [
        E("channels", "Channels", CHAN_OPTS, 0),
        L("mappingSource", "Time Mapping Source"),
        F("bendIntensity", "Time Bend Intensity (%)", 100, 0, 100),
        I("frameCount", "Frame Count", 12, 1, 64),
        E("steppingUnit", "Stepping Unit", ["Frames", "Seconds"], 0),
        F("timeStepFrames", "Time Step (frames)", -2, -32, 32),
        F("timeStepSeconds", "Time Step (seconds)", -0.08, -2, 2),
        F("timeOffset", "Time Offset (%)", 0, -100, 100),
        E("edgeTimeMode", "Edge Time Mode",
          ["Repeat Last", "Wrap Around", "Mirror"], 1),
        E("mappingCurve", "Time Mapping Curve", CURVE_OPTS, 0),
        F("curvePhase", "Curve Phase (deg)", 0, -720, 720),
        F("curveSmoothness", "Curve Smoothness (%)", 20, 0, 100),
        F("curveFloor", "Curve Floor (%)", 0, 0, 100),
        F("curvePhaseSplit", "Curve Phase Split (RGB) (deg)", 0, -360, 360),
        E("blendMode", "Blend Mode",
          ["Normal Crossfade", "Addition", "Subtract", "Multiply",
           "Divide"], 0),
        F("blendOpacity", "Blend Opacity (%)", 100, 0, 100),
        E("sourceBlendCurve", "Source Blend Curve",
          ["Linear Ramp", "Sine Half Phase", "Sine Quarter Phase",
           "Triangle", "Sine Full Phase"], 1),
        F("sourceBlendSize", "Source Blend Size (%)", 100, 1, 400),
        F("sourceBlendOffset", "Source Blend Offset (%)", 0, -100, 100),
        E("destBlendCurve", "Destination Blend Curve",
          ["Linear Ramp", "Sine Half Phase", "Sine Quarter Phase",
           "Triangle", "Sine Full Phase"], 1),
        F("destBlendSize", "Destination Blend Size (%)", 100, 1, 400),
        F("destBlendOffset", "Destination Blend Offset (%)", 0, -100, 100),
        E("blendOverflow", "Blend Overflow",
          ["Clamp", "Bounce", "Overflow (wrap)"], 0),
        L("timeLayer1", "Frame Layer 1 (earliest)"),
        L("timeLayer2", "Frame Layer 2"),
        L("timeLayer3", "Frame Layer 3"),
        L("timeLayer4", "Frame Layer 4 (latest)"),
        # Extensions
        E("proceduralMap", "Procedural Map (no source)",
          ["Source Luminance", "Linear Gradient", "Radial Gradient",
           "Bands", "Noise"], 0),
        A("mapAngle", "Procedural Map Angle", 90),
        P("mapCenter", "Procedural Map Center", [0.5, 0.5]),
        F("mapScale", "Procedural Map Scale (%)", 100, 5, 400),
        F("mapSmoothing", "Mapping Source Smoothing (px)", 4, 0, 64),
        F("phaseSpeed", "Curve Phase Speed (deg/s)", 0, -360, 360),
        F("echoDecay", "History Echo Decay (%)", 72, 0, 98),
        F("spatialBend", "Spatial Bend (px)", 0, 0, 200),
        A("spatialBendAngle", "Spatial Bend Angle", 0),
        B("showMap", "Show Time Map", False),
        F("seed", "Random Seed", 2, 0, 9999),
    ],
    [
        preset("Default"),
        preset("Luma Time Sweep", mappingCurve=0, frameCount=16,
               timeStepFrames=-3),
        preset("Bright Areas Lag", mappingCurve=6, frameCount=20,
               timeStepFrames=-2, echoDecay=82),
        preset("Dark Areas Lag", mappingCurve=1, frameCount=20,
               timeStepFrames=-2, echoDecay=82),
        preset("Rolling Phase Wave", phaseSpeed=65, mappingCurve=2,
               frameCount=14, timeStepFrames=-2),
        preset("Stepped Slices", mappingCurve=4, curveSmoothness=4,
               frameCount=8, timeStepFrames=-4, sourceBlendSize=30,
               destBlendSize=30),
        preset("Additive Time Trails", blendMode=1, blendOpacity=70,
               frameCount=18, timeStepFrames=-1, echoDecay=86),
        preset("Multiply Ghosts", blendMode=3, blendOpacity=80,
               frameCount=12, timeStepFrames=-3),
        preset("Overflow Psychedelia", blendMode=1, blendOverflow=2,
               mappingCurve=5, curvePhase=90, frameCount=16,
               phaseSpeed=30),
        preset("Gradient Time Wipe", proceduralMap=1, mapAngle=90,
               frameCount=16, timeStepFrames=-3, phaseSpeed=45),
        preset("Radial Time Ripple", proceduralMap=2, frameCount=16,
               timeStepFrames=-2, phaseSpeed=55),
        preset("Slit Scan Bands", proceduralMap=3, mapScale=160,
               frameCount=24, timeStepFrames=-1, sourceBlendSize=45,
               destBlendSize=45),
        preset("Liquid Time Noise", proceduralMap=4, mapScale=70,
               frameCount=16, timeStepFrames=-2, spatialBend=26),
        preset("Bent Smear", spatialBend=70, spatialBendAngle=35,
               frameCount=14, timeStepFrames=-2, echoDecay=80),
    ],
    [
        (0.5, r"""
vec4 aurea_main(vec2 uv) {
    // Smoothed mapping source (or source itself) packed as rgb + alpha.
    vec4 q_c;
    if (mappingSource_connected)
        q_c = textureLod(mappingSource, uv, 0.0);
    else
        q_c = fx_src(uv);
    vec4 q_b = fx_blur_tex(aurea_source, uv, max(mapSmoothing, 0.5), 16);
    if (mappingSource_connected) {
        vec2 q_s = fx_uv(vec2(mapSmoothing));
        vec4 q_sum = q_c;
        q_sum += textureLod(mappingSource, uv + vec2(q_s.x, 0.0), 0.0);
        q_sum += textureLod(mappingSource, uv - vec2(q_s.x, 0.0), 0.0);
        q_sum += textureLod(mappingSource, uv + vec2(0.0, q_s.y), 0.0);
        q_sum += textureLod(mappingSource, uv - vec2(0.0, q_s.y), 0.0);
        return q_sum / 5.0;
    }
    return q_b;
}
"""),
        (1.0, r"""
float tb_blend_shape(float q_t, float q_mode) {
    int q_m = st_i(q_mode);
    float q_x = clamp(q_t, 0.0, 1.0);
    if (q_m == 1) return 0.5 - 0.5 * cos(q_x * 3.14159265);
    if (q_m == 2) return sin(q_x * 1.5707963);
    if (q_m == 3) return 1.0 - abs(2.0 * q_x - 1.0);
    if (q_m == 4) return 0.5 - 0.5 * cos(q_x * 6.2831853);
    return q_x;
}
vec3 tb_overflow(vec3 q_c) {
    int q_m = st_i(blendOverflow);
    if (q_m == 1) {
        vec3 q_w = mod(q_c, vec3(2.0));
        return mix(q_w, vec3(2.0) - q_w, step(vec3(1.0), q_w));
    }
    if (q_m == 2) return fract(q_c);
    return clamp(q_c, 0.0, 1.5);
}
vec4 tb_frame(float q_t, vec2 q_uv) {
    // q_t 0..1 across the frame sequence. Connected layers are the frames;
    // otherwise current frame + history echo approximate the sequence.
    vec4 q_now = fx_src(q_uv);
    vec4 q_hist = q_now;
#ifdef AUREA_HISTORY
    q_hist = textureLod(aurea_history, q_uv, 0.0);
#endif
    float q_step = steppingUnit > 0.5
        ? timeStepSeconds * max(aurea.time.z, 1.0) : timeStepFrames;
    float q_span = clamp(abs(q_step) * float(frameCount) / 48.0, 0.0, 1.0);
    vec4 q_echo = mix(q_now, q_hist,
                      clamp(echoDecay * 0.01, 0.0, 0.98) * q_span);
    if (!timeLayer1_connected && !timeLayer2_connected
        && !timeLayer3_connected && !timeLayer4_connected) {
        return mix(q_echo, q_now, q_t);
    }
    vec4 q_f0 = timeLayer1_connected
        ? textureLod(timeLayer1, q_uv, 0.0) : q_echo;
    vec4 q_f1 = timeLayer2_connected
        ? textureLod(timeLayer2, q_uv, 0.0) : mix(q_echo, q_now, 0.4);
    vec4 q_f2 = timeLayer3_connected
        ? textureLod(timeLayer3, q_uv, 0.0) : mix(q_echo, q_now, 0.75);
    vec4 q_f3 = timeLayer4_connected
        ? textureLod(timeLayer4, q_uv, 0.0) : q_now;
    float q_x = clamp(q_t, 0.0, 1.0) * 3.0;
    if (q_x < 1.0) return mix(q_f0, q_f1, q_x);
    if (q_x < 2.0) return mix(q_f1, q_f2, q_x - 1.0);
    return mix(q_f2, q_f3, q_x - 2.0);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_map = fx_straight(textureLod(fxa, uv, 0.0));
    vec3 q_mapI = st_rgb(q_map);
    if (!mappingSource_connected && proceduralMap > 0.5) {
        vec2 q_c = uv - mapCenter;
        float q_v = 0.0;
        if (proceduralMap < 1.5) {
            q_v = dot(uv - vec2(0.5), fx_dir(mapAngle)) + 0.5;
        } else if (proceduralMap < 2.5) {
            q_v = length(q_c) * 1.8;
        } else if (proceduralMap < 3.5) {
            q_v = fract(dot(fx_px(uv), fx_dir(mapAngle))
                        / max(120.0 * 100.0 / max(mapScale, 1.0), 4.0));
        } else {
            q_v = fx_fbm(fx_px(uv) * 0.008 * mapScale * 0.01
                         + vec2(seed, aurea.time.x * 0.15), 4);
        }
        q_v = clamp(q_v * mapScale * 0.01, 0.0, 1.0);
        q_mapI = vec3(q_v);
    }
    int q_m = st_i(channels);
    vec3 q_chanI = vec3(dot(q_mapI, vec3(0.2126, 0.7152, 0.0722)));
    if (q_m == 1) q_chanI = q_mapI;
    else if (q_m == 2) q_chanI = vec3(q_mapI.r);
    else if (q_m == 3) q_chanI = vec3(q_mapI.g);
    else if (q_m == 4) q_chanI = vec3(q_mapI.b);
    else if (q_m == 5) q_chanI = vec3(q_map.a);
    float q_phase = curvePhase + aurea.time.x * phaseSpeed;
    vec3 q_t = vec3(
        st_curve(q_chanI.r, mappingCurve, q_phase + curvePhaseSplit,
                 curveSmoothness * 0.01, curveFloor * 0.01),
        st_curve(q_chanI.g, mappingCurve, q_phase,
                 curveSmoothness * 0.01, curveFloor * 0.01),
        st_curve(q_chanI.b, mappingCurve, q_phase - curvePhaseSplit,
                 curveSmoothness * 0.01, curveFloor * 0.01));
    q_t += timeOffset * 0.01;
    q_t = vec3(st_wrap1(q_t.x, edgeTimeMode + 1.0),
               st_wrap1(q_t.y, edgeTimeMode + 1.0),
               st_wrap1(q_t.z, edgeTimeMode + 1.0));
    float q_inten = clamp(bendIntensity * 0.01, 0.0, 1.0);
    q_t = mix(vec3(1.0), q_t, q_inten);
    // Spatial bend shifts sampling by the time value.
    vec2 q_bendUv = uv + fx_uv(fx_dir(spatialBendAngle)
                               * spatialBend * (q_t.g - 0.5));
    vec3 q_col = vec3(0.0);
    float q_alpha = 0.0;
    for (int q_ch = 0; q_ch < 3; ++q_ch) {
        float q_tv = q_ch == 0 ? q_t.x : (q_ch == 1 ? q_t.y : q_t.z);
        // Transition between neighbouring sequence frames with blend curves.
        float q_frames = max(float(frameCount), 1.0);
        float q_fx = q_tv * (q_frames - 1.0);
        float q_f0 = floor(q_fx) / max(q_frames - 1.0, 1.0);
        float q_f1 = min(q_f0 + 1.0 / max(q_frames - 1.0, 1.0), 1.0);
        float q_frac = fract(q_fx);
        vec4 q_a = fx_straight(tb_frame(q_f0, q_bendUv));
        vec4 q_b = fx_straight(tb_frame(q_f1, q_bendUv));
        float q_srcW = 1.0 - tb_blend_shape(
            (q_frac - sourceBlendOffset * 0.01)
            / max(sourceBlendSize * 0.01, 0.01), sourceBlendCurve);
        float q_dstW = tb_blend_shape(
            (q_frac - destBlendOffset * 0.01)
            / max(destBlendSize * 0.01, 0.01), destBlendCurve);
        vec3 q_mixed;
        int q_bm = st_i(blendMode);
        if (q_bm == 1) q_mixed = q_a.rgb * q_srcW + q_b.rgb * q_dstW;
        else if (q_bm == 2) q_mixed = q_a.rgb * q_srcW - q_b.rgb * q_dstW * 0.5;
        else if (q_bm == 3) q_mixed = mix(q_a.rgb, q_a.rgb * q_b.rgb * 2.2, q_dstW);
        else if (q_bm == 4) q_mixed = mix(q_a.rgb,
                                          q_a.rgb / max(q_b.rgb, vec3(0.08)) * 0.35,
                                          q_dstW);
        else q_mixed = mix(q_a.rgb, q_b.rgb,
                           clamp(q_dstW / max(q_srcW + q_dstW, 1e-4), 0.0, 1.0));
        q_mixed = tb_overflow(q_mixed);
        vec4 q_nowS = fx_straight(fx_src(uv));
        q_mixed = mix(q_nowS.rgb, q_mixed, clamp(blendOpacity * 0.01, 0.0, 1.0));
        if (q_ch == 0) q_col.r = q_mixed.r;
        else if (q_ch == 1) { q_col.g = q_mixed.g; q_alpha = q_b.a; }
        else q_col.b = q_mixed.b;
    }
    if (q_m >= 2 && q_m <= 4) {
        vec4 q_o = fx_straight(fx_src(uv));
        if (q_m == 2) q_col.gb = q_o.gb;
        else if (q_m == 3) q_col.rb = q_o.rb;
        else q_col.rg = q_o.rg;
    }
    if (showMap > 0.5) {
        q_col = q_t;
        q_alpha = 1.0;
    }
    return fx_out(vec4(max(q_col, vec3(0.0)), q_alpha));
}
"""),
    ],
    64, uses=["history"])


PLUGINS = [BLOCK_SWAP, CURVE_TRACER, GEOMETRIC, PIXEL_MELT, PIXEL_STRETCH,
           PIXELOCYBE, RECURSIVE, SPLIT_BLUR, TIME_BEND]

if __name__ == "__main__":
    import sys
    wanted = set(sys.argv[1:])
    sel = [p for p in PLUGINS if not wanted or p["slug"] in wanted]
    assert sel, "no matching slugs"
    write_plugins(sel)
    print(f"wrote {len(sel)} plugins")
