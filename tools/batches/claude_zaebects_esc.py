#!/usr/bin/env python3
"""Regenerate 6 Zaebects / ElementSupply Co plugins in place.

Run from repo root:  python3 tools/batches/claude_zaebects_esc.py [slug ...]
Research: docs/research/claude_zaebects_esc.md. Original controls first,
then effect extensions, common finishing section last. Own maths/presets;
no original code, presets or assets.
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from other_b_common import F, I, B, E, C, P, A, COMMON_PARAMS, SHARED, preset  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
VERSION = "2.0.0"
# slug -> (folder under claude-src, plugin id kept from Claude build)
TARGETS = {
    "zb-jpeg-glitch": ("Zaebects_Bundle/zb-jpeg-glitch", "community.zbfx.zb-jpeg-glitch"),
    "zb-modulation": ("Zaebects_Bundle/zb-modulation", "community.zbfx.zb-modulation"),
    "zb-physarum": ("Zaebects_Bundle/zb-physarum", "community.zbfx.zb-physarum"),
    "zb-signal": ("Zaebects_Bundle/zb-signal", "community.zbfx.zb-signal"),
    "esc-glitchify": ("ElementSupply_Co/esc-glitchify", "community.esfx.esc-glitchify"),
    "esc-polytrace": ("ElementSupply_Co/esc-polytrace", "community.esfx.esc-polytrace"),
}

OWN = r"""
vec3 ze_sat(vec3 q_c, float q_amt) {
    return max(mix(vec3(fx_luma(q_c)), q_c, q_amt), vec3(0.0));
}
vec3 ze_hue(vec3 q_c, float q_ang) {
    vec3 q_hsv = fx_rgb2hsv(max(q_c, vec3(0.0)));
    q_hsv.x = fract(q_hsv.x + q_ang / 6.2831853);
    return fx_hsv2rgb(q_hsv);
}
vec2 ze_edge(vec2 q_uv, float q_mode) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 1) return clamp(q_uv, vec2(0.001), vec2(0.999));
    if (q_m == 2) return fract(q_uv);
    if (q_m == 3) {
        vec2 q_w = mod(q_uv, vec2(2.0));
        return mix(q_w, vec2(2.0) - q_w, step(vec2(1.0), q_w));
    }
    return q_uv;
}
float ze_inside(vec2 q_uv) {
    return step(0.0, q_uv.x) * step(q_uv.x, 1.0)
         * step(0.0, q_uv.y) * step(q_uv.y, 1.0);
}
float ze_bayer2(vec2 q_a) {
    q_a = floor(q_a);
    return fract(dot(q_a, vec2(0.5, q_a.y * 0.75)));
}
float ze_bayer4(vec2 q_a) { return ze_bayer2(q_a * 0.5) * 0.25 + ze_bayer2(q_a); }
int ze_taps(float q_quality) {
    int q_i = int(floor(q_quality + 0.5));
    if (q_i == 0) return 16;
    if (q_i == 1) return 32;
    if (q_i == 2) return 48;
    return 64;
}
vec3 ze_rgb2ycbcr(vec3 q_c) {
    return vec3(dot(q_c, vec3(0.299, 0.587, 0.114)),
                dot(q_c, vec3(-0.168736, -0.331264, 0.5)),
                dot(q_c, vec3(0.5, -0.418688, -0.081312)));
}
vec3 ze_ycbcr2rgb(vec3 q_c) {
    return vec3(q_c.x + 1.402 * q_c.z,
                q_c.x - 0.344136 * q_c.y - 0.714136 * q_c.z,
                q_c.x + 1.772 * q_c.y);
}
"""

FINISH = r"""
float ze_blend_mode(float q_m) {
    int q_i = int(floor(q_m + 0.5));
    if (q_i == 1) return 1.0;
    if (q_i == 2) return 3.0;
    if (q_i == 3) return 4.0;
    if (q_i == 4) return 5.0;
    if (q_i == 5) return 8.0;
    if (q_i == 6) return 2.0;
    return 0.0;
}
vec4 ze_finish(vec4 q_eff, vec2 q_uv) {
    vec4 q_src = fx_src(q_uv);
    vec4 q_base = fx_straight(q_src);
    vec4 q_c = fx_straight(q_eff);
    if (bloomAmount > 0.5 && bloomRadius > 0.5) {
        float q_th = bloomThreshold * 0.01;
        vec4 q_b = fx_bright(q_eff, q_th, 0.25);
        q_b += fx_bright(fx_src(q_uv + fx_uv(vec2(bloomRadius, 0.0))), q_th, 0.25);
        q_b += fx_bright(fx_src(q_uv - fx_uv(vec2(bloomRadius, 0.0))), q_th, 0.25);
        q_b += fx_bright(fx_src(q_uv + fx_uv(vec2(0.0, bloomRadius))), q_th, 0.25);
        q_b += fx_bright(fx_src(q_uv - fx_uv(vec2(0.0, bloomRadius))), q_th, 0.25);
        q_c.rgb += (q_b.rgb / 5.0) * (bloomAmount * 0.01);
    }
    float q_temp = gradeTemperature * 0.01;
    float q_tint = gradeTint * 0.01;
    q_c.rgb *= vec3(1.0 + q_temp * 0.35, 1.0 - q_tint * 0.22, 1.0 - q_temp * 0.35);
    q_c.rgb *= gradeBrightness * 0.01;
    q_c.rgb = (q_c.rgb - vec3(0.18)) * (gradeContrast * 0.01) + vec3(0.18);
    q_c.rgb = pow(max(q_c.rgb, vec3(0.0)), vec3(1.0 / max(gradeGamma, 0.05)));
    q_c.rgb = ze_sat(q_c.rgb, gradeSaturation * 0.01);
    if (abs(gradeHue) > 0.001) q_c.rgb = ze_hue(q_c.rgb, gradeHue);
    if (pulseAmount > 0.5) {
        float q_p = sin(aurea.time.x * pulseSpeed * 6.2831853
                        + fx_hash1(seed) * 6.2831853);
        q_c.rgb *= 1.0 + q_p * (pulseAmount * 0.01) * 0.45;
    }
    if (vignetteAmount > 0.5) {
        float q_d = length(q_uv - vec2(0.5)) * 1.4142;
        float q_r = vignetteRadius * 0.01;
        float q_soft = max(vignetteSoftness * 0.01, 0.01);
        q_c.rgb *= 1.0 - smoothstep(q_r, q_r + q_soft, q_d) * (vignetteAmount * 0.01);
    }
    if (grainAmount > 0.5) {
        float q_frame = grainAnimated > 0.5 ? floor(aurea.time.x * 24.0) : 0.0;
        vec2 q_cell = floor(fx_px(q_uv) / max(grainSize, 0.25));
        float q_g = fx_hash(q_cell + vec2(seed, q_frame * 13.7));
        float q_g2 = fx_hash(q_cell * 1.31 + vec2(q_frame * 7.1, seed));
        vec3 q_grain = vec3(q_g, mix(q_g, q_g2, 0.5), q_g2) - vec3(0.5);
        q_c.rgb += q_grain * (grainAmount * 0.01) * 0.35
                 * (0.35 + 0.65 * (1.0 - clamp(fx_luma(q_c.rgb), 0.0, 1.0)));
    }
    float q_mix = clamp(masterMix * 0.01, 0.0, 1.0);
    vec3 q_blended = fx_blend(q_base.rgb, max(q_c.rgb, vec3(0.0)),
                              ze_blend_mode(masterBlendMode));
    vec3 q_col = mix(q_base.rgb, q_blended, q_mix);
    float q_a = mix(q_src.a, q_c.a, q_mix);
    if (masterBlendMode > 0.5) q_a = max(q_src.a, q_c.a * q_mix);
    return fx_out(vec4(max(q_col, vec3(0.0)), clamp(q_a, 0.0, 1.0)));
}
vec4 aurea_main(vec2 uv) { return ze_finish(ze_effect_main(uv), uv); }
"""

QUALITY = ["Fast", "Medium", "High", "Ultra"]
EDGE = ["Transparent", "Extend Edge Pixels", "Wrap Around", "Mirror"]


def plug(slug, name, vendor, category, summary, params, presets, passes, margin):
    all_params = params + [dict(q) for q in COMMON_PARAMS]
    defaults = {q["id"]: q["default"] for q in all_params
                if q["type"] not in ("curve", "gradient", "layerImage")
                and "default" in q}
    for pr in presets:
        if not pr["set"]:
            pr["set"] = dict(defaults)
    return dict(slug=slug, name=name, vendor=vendor, category=category,
                summary=summary, params=all_params, presets=presets,
                passes=passes, margin=margin)


def descriptions(p):
    en = (f"{p['summary']} Independent counterpart of the {p['vendor']} "
          f"tool \"{p['name']}\" for AUREA, written from scratch. Not "
          f"affiliated with or endorsed by {p['vendor']}.")
    pt = (f"{p['summary']} Equivalente independente da ferramenta "
          f"\"{p['name']}\" da {p['vendor']} para o AUREA, escrito do "
          f"zero. Sem vinculo com a {p['vendor']}.")
    assert len(en) <= 512, (p["slug"], len(en))
    assert len(pt) <= 512, (p["slug"], len(pt))
    return {"en": en, "pt-BR": pt}


def validate_local(p):
    assert 50 <= len(p["params"]) <= 65, (p["slug"], len(p["params"]))
    assert len(p["presets"]) == 14, (p["slug"], len(p["presets"]))
    assert len(p["category"]) <= 32 and len(p["name"]) <= 64
    ids = [q["id"] for q in p["params"]]
    assert len(set(ids)) == len(ids) and "seed" in ids, p["slug"]
    by_id = {q["id"]: q for q in p["params"]}
    bodies = "\n".join(ps["body"] for ps in p["passes"]) + FINISH
    for q in p["params"]:
        assert len(q["label"]) <= 48, q
        assert len(q["id"]) <= 32 and "__" not in q["id"], q
        assert re.search(rf"\b{re.escape(q['id'])}\b", bodies), \
            (p["slug"], "unused param", q["id"])
    for pr in p["presets"]:
        assert pr["set"], (p["slug"], pr["name"], "empty preset set")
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
                assert isinstance(val, list) and len(val) == 2, (p["slug"], key)
            elif q["type"] == "bool":
                assert isinstance(val, bool), (p["slug"], key, val)


def write_plugins(plugins):
    for p in plugins:
        validate_local(p)
        rel, pid = TARGETS[p["slug"]]
        folder = ROOT / "claude-src" / rel
        folder.mkdir(parents=True, exist_ok=True)
        for old in list(folder.glob("*.frag")) + list(folder.glob("*.comp")):
            old.unlink()
        passes = []
        n = len(p["passes"])
        for i, ps in enumerate(p["passes"]):
            shader = f"pass{i + 1}.frag"
            entry = {"shader": shader}
            if ps.get("scale", 1.0) != 1.0:
                entry["scale"] = ps["scale"]
            if ps.get("inputs"):
                entry["inputs"] = {k: k for k in ps["inputs"]}
            if i < n - 1:
                entry["target"] = ps["target"]
            passes.append(entry)
            body = OWN.rstrip() + "\n" + ps["body"].strip()
            if i == n - 1:
                assert body.count("vec4 ze_effect_main(vec2 uv)") == 1, p["slug"]
                body = body.rstrip() + "\n" + FINISH
            else:
                assert body.count("vec4 aurea_main(vec2 uv)") == 1, p["slug"]
            text = (f"// {p['name']} - {shader}\n"
                    f"// Generated by tools/batches/claude_zaebects_esc.py; "
                    f"edit that generator, not this file.\n"
                    + SHARED.rstrip() + "\n" + body.strip() + "\n")
            (folder / shader).write_text(text, encoding="utf-8")
        manifest = {
            "aureaPlugin": 3.1,
            "id": pid,
            "version": VERSION,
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
        (folder / "plugin.json").write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8")
        print(f"{p['slug']}: {len(p['params'])} params, "
              f"{len(p['presets'])} presets, {n} pass(es), margin {p['margin']}")


PLUGINS = []

# =====================================================================
# 1. JPEG glitch (Zaebects) - real 8x8 DCT + quantization, broken stream.
# Pass 1 stores dequantized DCT coefficients (one texel per coefficient);
# pass 2 damages coefficients in raster order and inverse-transforms.
# =====================================================================
JPEG_HELP = r"""
float ze_zigzag(float q_u, float q_v) {
    float q_s = q_u + q_v;
    float q_base = q_s < 8.0 ? q_s * (q_s + 1.0) * 0.5
                             : 63.0 - (14.0 - q_s) * (15.0 - q_s) * 0.5;
    float q_off = mod(q_s, 2.0) < 0.5 ? q_v : q_u;
    if (q_s >= 8.0) q_off = mod(q_s, 2.0) < 0.5 ? 7.0 - q_u : 7.0 - q_v;
    return q_base + q_off;
}
float ze_quant(float q_u, float q_v, float q_chroma) {
    float q_f = (q_u + q_v) / 14.0;
    float q_base = mix(9.0 + 95.0 * pow(q_f, 1.7) + 6.0 * q_u,
                       14.0 + 70.0 * pow(q_f, 1.3), q_chroma);
    float q_q = clamp(quality, 1.0, 100.0);
    float q_scale = q_q < 50.0 ? 50.0 / max(q_q, 1.0) : 2.0 - q_q / 50.0;
    float q_tab = q_chroma > 0.5 ? chromaQuant : lumaQuant;
    return max(q_base * q_scale * q_tab * 0.01, 0.35);
}
float ze_frame() {
    return animateRate > 0.01 ? floor(aurea.time.x * animateRate) : 0.0;
}
"""
PLUGINS.append(plug(
    "zb-jpeg-glitch", "JPEG glitch", "Zaebects", "Zaebects Stylize",
    "Re-encodes the layer through a real 8x8 DCT and quantization table, "
    "then breaks the coefficient stream: edited quantizers, broken bytes, "
    "DC drift, desync shifts and AC garbage.",
    [
        F("quality", "Compression Quality", 30, 1, 100),
        E("subsampling", "Chroma Subsampling",
          ["4:4:4", "4:2:2", "4:2:0", "4:1:1"], 2),
        I("pixelScale", "Pixel Scale", 1, 1, 8),
        F("chromaGain", "Chroma Gain (%)", 100, 0, 300),
        F("lumaQuant", "Luma Quantizer Scale (%)", 100, 10, 400),
        F("chromaQuant", "Chroma Quantizer Scale (%)", 100, 10, 400),
        B("qtcEnable", "Edit Quantization Table", False),
        I("qtcPosition", "QTC Position (zig-zag)", 0, 0, 63),
        F("qtcValue", "QTC Value", 255, 1, 255),
        E("qtTarget", "Table", ["Both", "Luma", "Chroma"], 0),
        I("qtcRandomCount", "Random QTC Replacements", 0, 0, 64),
        F("qtcRandomMax", "Random QTC Max Value", 255, 1, 255),
        I("brokenBytes", "Broken Bytes", 10, 0, 512),
        F("brokenMax", "Broken Bytes Max Value", 180, 1, 255),
        I("errorCount", "Stream Errors", 6, 0, 16),
        F("errorBias", "Error Position Bias", 1.0, 0.1, 4),
        F("dcAmount", "DC Drift", 7, -40, 40),
        F("chromaDamage", "Chroma Drift (%)", 150, 0, 400),
        F("shiftChance", "Desync Chance (%)", 50, 0, 100),
        F("shiftMax", "Desync Shift (blocks)", 6, 0, 32),
        F("acGarbage", "AC Garbage (%)", 40, 0, 100),
        F("acGarbageSize", "AC Garbage Size", 12, 0, 64),
        F("acGarbageReach", "AC Garbage Reach (%)", 60, 0, 100),
        F("streakBlocks", "Garbage Streak (blocks)", 6, 0, 64),
        I("restartRows", "Restart Interval (block rows)", 0, 0, 64),
        F("truncateAt", "Truncate At (%)", 100, 0, 100),
        B("overflow", "Overflow Wrap", False),
        F("freqCutoff", "Kill AC Above Frequency", 14, 0, 14),
        F("hueDamage", "Hue Damage (deg)", 0, -180, 180),
        F("invertChance", "Invert Blocks (%)", 0, 0, 100),
        F("gridAmount", "Block Grid (%)", 0, 0, 100),
        C("gridColor", "Block Grid Colour", "#00FF88"),
        F("animateRate", "Re-break Per Second", 0, 0, 30),
        B("alphaMode", "Opaque Output", False),
        E("edgeMode", "Edges", EDGE, 1),
        I("seed", "Random Seed", 1, 0, 9999),
    ],
    [
        preset("Default"),
        preset("Low Quality Only", quality=8, brokenBytes=0, errorCount=0,
               acGarbage=0),
        preset("Colour Band Drift", quality=45, dcAmount=14,
               chromaDamage=320, errorCount=9, brokenBytes=4),
        preset("Desync Slide", shiftChance=90, shiftMax=14, errorCount=10,
               dcAmount=2, acGarbage=15),
        preset("Garbage Stripes", acGarbage=90, acGarbageSize=26,
               streakBlocks=18, brokenBytes=30),
        preset("Quant Table Hit", qtcEnable=True, qtcPosition=3,
               qtcValue=255, quality=70, errorCount=0, brokenBytes=0),
        preset("Broken Bytes Mosaic", brokenBytes=220, brokenMax=255,
               quality=55, pixelScale=2),
        preset("Neon Overflow", overflow=True, chromaGain=220, quality=22,
               dcAmount=18, hueDamage=40),
        preset("Truncated File", truncateAt=62, errorCount=3),
        preset("Chunky Blocks", pixelScale=4, quality=18, subsampling=3),
        preset("Restart Markers", restartRows=4, errorCount=12,
               dcAmount=12, shiftChance=70),
        preset("Animated Corruption", animateRate=8, brokenBytes=40,
               errorCount=8),
        preset("Random Quantizers", qtcRandomCount=24, qtcRandomMax=255,
               quality=60, brokenBytes=0, errorCount=0, acGarbage=0),
        preset("Acid Inversion", invertChance=35, hueDamage=120,
               chromaGain=180, overflow=True),
    ],
    [
        {"target": "zjc", "body": JPEG_HELP + r"""
vec4 aurea_main(vec2 uv) {
    float q_s = max(float(pixelScale), 1.0);
    vec2 q_px = fx_px(uv);
    vec2 q_block = floor(q_px / (8.0 * q_s));
    vec2 q_in = floor(mod(q_px, 8.0 * q_s) / q_s);
    float q_u = q_in.x;
    float q_v = q_in.y;
    vec3 q_sum = vec3(0.0);
    float q_asum = 0.0;
    for (int q_y = 0; q_y < 8; ++q_y) {
        for (int q_x = 0; q_x < 8; ++q_x) {
            vec2 q_spx = q_block * 8.0 * q_s
                       + (vec2(float(q_x), float(q_y)) + 0.5) * q_s;
            vec4 q_c = fx_straight(fx_src(ze_edge(fx_uv(q_spx), edgeMode)));
            vec3 q_ycc = ze_rgb2ycbcr(fx_srgb(q_c.rgb));
            q_ycc.x -= 0.5;
            float q_basis = cos((2.0 * float(q_x) + 1.0) * q_u * AUREA_PI / 16.0)
                          * cos((2.0 * float(q_y) + 1.0) * q_v * AUREA_PI / 16.0);
            q_sum += q_ycc * q_basis;
            q_asum += q_c.a;
        }
    }
    float q_cu = q_u < 0.5 ? 0.70710678 : 1.0;
    float q_cv = q_v < 0.5 ? 0.70710678 : 1.0;
    vec3 q_f = 0.25 * q_cu * q_cv * q_sum;
    // Chroma subsampling: attenuate chroma AC the way a subsampled
    // encoder never records it.
    float q_sub = subsampling;
    float q_kill = 0.0;
    if (q_sub > 0.5 && q_sub < 1.5) q_kill = step(3.5, q_u);
    if (q_sub > 1.5 && q_sub < 2.5) q_kill = max(step(3.5, q_u), step(3.5, q_v));
    if (q_sub > 2.5) q_kill = step(1.5, q_u);
    q_f.yz *= 1.0 - q_kill;
    if (q_u + q_v > freqCutoff) q_f = vec3(0.0);
    float q_zig = ze_zigzag(q_u, q_v);
    float q_fr = ze_frame();
    vec3 q_out = vec3(0.0);
    for (int q_ch = 0; q_ch < 3; ++q_ch) {
        float q_chroma = q_ch == 0 ? 0.0 : 1.0;
        float q_q = ze_quant(q_u, q_v, q_chroma);
        if (qtcEnable > 0.5 && abs(q_zig - float(qtcPosition)) < 0.5
            && (qtTarget < 0.5 || abs(qtTarget - 1.0 - q_chroma) < 0.5)) {
            q_q = max(qtcValue, 1.0) * 0.25;
        }
        float q_rh = fx_hash(vec2(q_zig * 3.1 + float(q_ch) * 17.0,
                                  seed + q_fr * 7.0));
        if (q_rh * 64.0 < float(qtcRandomCount)) {
            q_q = max(1.0, fx_hash(vec2(q_zig, seed + 3.0))
                    * qtcRandomMax) * 0.25;
        }
        float q_step = q_q / 255.0 * 4.0;
        float q_val = q_ch == 0 ? q_f.x : (q_ch == 1 ? q_f.y : q_f.z);
        float q_deq = floor(q_val / q_step + 0.5) * q_step;
        if (q_ch == 0) q_out.x = q_deq;
        else if (q_ch == 1) q_out.y = q_deq;
        else q_out.z = q_deq;
    }
    return vec4(q_out * 0.25, q_asum / 64.0);
}
"""},
        {"inputs": ["zjc"], "body": JPEG_HELP + r"""
vec4 ze_effect_main(vec2 uv) {
    float q_s = max(float(pixelScale), 1.0);
    vec2 q_px = fx_px(uv);
    vec2 q_block = floor(q_px / (8.0 * q_s));
    vec2 q_in = floor(mod(q_px, 8.0 * q_s) / q_s);
    vec2 q_blocks = max(floor(aurea.region.zw / (8.0 * q_s)), vec2(1.0));
    float q_total = q_blocks.x * q_blocks.y;
    float q_idx = q_block.y * q_blocks.x + q_block.x;
    float q_fr = ze_frame();
    float q_seg = restartRows > 0
        ? floor(q_block.y / float(restartRows)) : 0.0;
    // Stream errors: each error after its position drifts DC/chroma and
    // may desync the block raster until the next restart marker.
    float q_drift = 0.0;
    vec2 q_shift = vec2(0.0);
    float q_streak = 0.0;
    for (int q_k = 0; q_k < 16; ++q_k) {
        if (float(q_k) >= float(errorCount)) break;
        float q_h = fx_hash(vec2(float(q_k) * 13.7, seed + q_fr * 3.0));
        float q_pos = pow(q_h, max(errorBias, 0.05)) * q_total;
        float q_eseg = restartRows > 0
            ? floor(floor(q_pos / q_blocks.x) / float(restartRows)) : 0.0;
        if (q_idx >= q_pos && abs(q_eseg - q_seg) < 0.5) {
            float q_sign = fx_hash(vec2(float(q_k), seed + 9.0)) > 0.5
                ? 1.0 : -1.0;
            q_drift += q_sign * dcAmount * 0.004;
            if (fx_hash(vec2(float(q_k) * 3.3, seed + 5.0)) * 100.0
                    < shiftChance) {
                q_shift.x += q_sign * floor(1.0 + fx_hash(
                    vec2(float(q_k) * 7.1, seed)) * shiftMax);
            }
            if (q_idx < q_pos + streakBlocks) q_streak = 1.0;
        }
    }
    vec2 q_srcblock = q_block + q_shift;
    vec3 q_ycc = vec3(0.0);
    float q_alpha = 0.0;
    for (int q_v = 0; q_v < 8; ++q_v) {
        for (int q_u = 0; q_u < 8; ++q_u) {
            vec2 q_cpx = q_srcblock * 8.0 * q_s
                       + (vec2(float(q_u), float(q_v)) + 0.5) * q_s;
            vec4 q_coef = textureLod(zjc,
                ze_edge(fx_uv(q_cpx), edgeMode), 0.0);
            vec3 q_f = q_coef.rgb * 4.0;
            q_alpha = max(q_alpha, q_coef.a);
            float q_zig = ze_zigzag(float(q_u), float(q_v));
            // Broken bytes: random coefficient slots replaced outright.
            float q_raster = q_idx * 64.0 + q_zig;
            float q_bh = fx_hash(vec2(mod(q_raster, 4096.0),
                floor(q_raster / 4096.0) + seed * 31.0 + q_fr * 17.0));
            if (q_bh * q_total * 64.0 < float(brokenBytes) * 64.0) {
                float q_bv = (fx_hash(vec2(q_raster, seed + q_fr)) - 0.5)
                           * brokenMax / 255.0 * 4.0;
                q_f = vec3(q_bv, q_bv * 0.7, -q_bv * 0.7);
            }
            // AC garbage near stream errors / streaks.
            if ((q_u + q_v) > 0 && q_zig < acGarbageReach * 0.64) {
                float q_gh = fx_hash(vec2(q_idx * 1.7 + q_zig,
                                          seed + q_fr * 11.0));
                float q_amt = acGarbage * 0.01
                            * (0.25 + 0.75 * q_streak);
                if (q_gh < q_amt) {
                    q_f += (vec3(fx_hash(vec2(q_zig, q_idx + seed)),
                                 fx_hash(vec2(q_zig + 40.0, q_idx)),
                                 fx_hash(vec2(q_zig + 80.0, q_idx)))
                            - 0.5) * acGarbageSize * 0.02;
                }
            }
            if (q_u == 0 && q_v == 0) {
                q_f.x += q_drift * 4.0;
                q_f.yz += q_drift * chromaDamage * 0.01 * 2.4
                        * vec2(1.0, -0.8);
            }
            float q_cu = q_u == 0 ? 0.70710678 : 1.0;
            float q_cv = q_v == 0 ? 0.70710678 : 1.0;
            float q_basis = cos((2.0 * q_in.x + 1.0) * float(q_u)
                                * AUREA_PI / 16.0)
                          * cos((2.0 * q_in.y + 1.0) * float(q_v)
                                * AUREA_PI / 16.0);
            q_ycc += 0.25 * q_cu * q_cv * q_f * q_basis;
        }
    }
    q_ycc.x += 0.5;
    q_ycc.yz *= chromaGain * 0.01;
    vec3 q_rgb = ze_ycbcr2rgb(q_ycc);
    if (fx_hash(q_block + vec2(seed, q_fr)) * 100.0 < invertChance) {
        q_rgb = vec3(1.0) - q_rgb;
    }
    if (q_idx > q_total * truncateAt * 0.01) {
        q_rgb = vec3(0.5) + (vec3(fx_hash(q_block + seed),
            fx_hash(q_block + 7.0), fx_hash(q_block + 13.0)) - 0.5) * 0.35;
    }
    if (overflow > 0.5) q_rgb = fract(q_rgb);
    else q_rgb = clamp(q_rgb, vec3(0.0), vec3(1.0));
    if (abs(hueDamage) > 0.01) {
        q_rgb = ze_hue(q_rgb, hueDamage * AUREA_PI / 180.0);
    }
    vec3 q_lin = fx_lin(clamp(q_rgb, vec3(0.0), vec3(1.0)));
    if (gridAmount > 0.5) {
        vec2 q_g = step(q_in, vec2(0.5)) + step(vec2(6.5), q_in);
        float q_line = clamp(max(q_g.x, q_g.y) - 1.0, 0.0, 1.0);
        q_lin = mix(q_lin, gridColor.rgb, q_line * gridAmount * 0.01);
    }
    float q_a = alphaMode > 0.5 ? 1.0
        : max(q_alpha, fx_src(uv).a);
    return fx_out(vec4(q_lin, clamp(q_a, 0.0, 1.0)));
}
"""},
    ], 32))

# =====================================================================
# 2. Modulation 2 (Zaebects) - brightness-driven FM wave field.
# Pass 1 stores colour-mode channel values, pass 2 lowpass-blurs them,
# final pass renders carrier waves whose phase is bent by the values.
# =====================================================================
MOD_HELP = r"""
vec4 ze_mod_values(vec3 q_rgb) {
    float q_l = fx_luma(q_rgb);
    int q_m = int(floor(colorMode + 0.5));
    if (q_m == 0) return vec4(vec3(q_l), q_l);
    if (q_m == 2) return vec4(vec3(1.0) - q_rgb, q_l);
    if (q_m == 3) {
        float q_k = 1.0 - max(max(q_rgb.r, q_rgb.g), q_rgb.b);
        return vec4((vec3(1.0) - q_rgb - q_k) / max(1.0 - q_k, 0.001), q_k);
    }
    if (q_m == 4) {
        vec3 q_hsv = fx_rgb2hsv(q_rgb);
        return vec4(q_hsv, q_l);
    }
    return vec4(q_rgb, q_l);
}
float ze_wave_shape(float q_s) {
    int q_m = int(floor(waveShape + 0.5));
    if (q_m == 1) return sign(q_s) * pow(abs(q_s), 0.35);
    if (q_m == 2) return 2.0 * abs(fract(q_s * 0.15915494 + 0.5) - 0.5);
    if (q_m == 3) return step(0.0, q_s) * 2.0 - 1.0;
    return q_s;
}
"""
PLUGINS.append(plug(
    "zb-modulation", "Modulation 2", "Zaebects", "Zaebects Stylize",
    "Modulates a carrier wave by image brightness like an analog radio "
    "signal: omega, phase and distortion bend RGB, CMY, CMYK or HSV "
    "wave lines through four lowpass stages.",
    [
        F("omega", "Omega (wave scale)", 14, 0.1, 100),
        F("phaseAmt", "Phase", 120, -400, 400),
        F("distortion", "Distortion (number of waves)", 90, 1, 1000),
        E("colorMode", "Colour Mode",
          ["Greyscale", "RGB", "CMY", "CMYK", "HSV"], 1),
        E("style", "Wave Style",
          ["Lines", "Filled Bands", "Lines + Fill", "Displacement"], 0),
        E("waveShape", "Wave Shape",
          ["Sine", "Soft Square", "Triangle", "Square"], 0),
        F("amplitude", "Amplitude (%)", 85, 0, 200),
        F("lineWidth", "Line Width (px)", 2, 0.25, 24),
        F("softness", "Line Softness (%)", 35, 0, 100),
        E("direction", "Direction", ["Forward", "Backward"], 0),
        B("reverse", "Reverse Orientation", False),
        A("scanAngle", "Angle", 0),
        E("channelSwitch", "Channel Switch",
          ["Normal", "RBG", "GRB", "GBR", "BRG", "BGR"], 0),
        F("channelSpread", "Channel Phase Spread (%)", 0, 0, 100),
        B("invertInput", "Invert Input", False),
        B("invertOutput", "Invert", False),
        B("lowpass1", "Lowpass 1", False),
        B("lowpass2", "Lowpass 2", False),
        B("lowpass3", "Lowpass 3", False),
        B("lowpass4", "Lowpass 4", False),
        F("lowpass4Cutoff", "Lowpass 4 Cutoff", 0.05, 0.001, 1),
        F("valueWeight", "Amplitude From Colour (%)", 100, 0, 200),
        F("valueGamma", "Value Gamma", 1.0, 0.2, 3),
        F("gain", "Gain (%)", 100, 0, 300),
        C("inkColor", "Wave Colour", "#FFFFFF"),
        C("bgColor", "Background", "#000000"),
        F("bgAlpha", "Background Alpha (%)", 100, 0, 100),
        F("hueSwing", "Hue Swing (%)", 20, 0, 100),
        F("contourBands", "Contour Bands", 0, 0, 32),
        F("displaceAmt", "Displacement (px)", 24, 0, 200),
        F("waveSpeed", "Wave Speed (cycles/s)", 0, -10, 10),
        A("evolution", "Evolution", 0),
        F("carrierOffset", "Carrier Offset (%)", 0, -100, 100),
        B("keepAlpha", "Keep Layer Alpha", False),
        E("edgeMode", "Edges", EDGE, 1),
        I("seed", "Random Seed", 0, 0, 9999),
    ],
    [
        preset("Default"),
        preset("Greyscale Oscilloscope", colorMode=0, distortion=140,
               lineWidth=1.5, inkColor="#7DFF9A"),
        preset("CMY Print", colorMode=2, bgColor="#F4EFE4",
               inkColor="#101010", distortion=70),
        preset("CMYK Separation", colorMode=3, channelSpread=18,
               distortion=110),
        preset("HSV Wave", colorMode=4, hueSwing=70, distortion=80),
        preset("FM Stripes", style=1, distortion=46, phaseAmt=260,
               amplitude=100),
        preset("Pulse Halftone", waveShape=1, lineWidth=5, distortion=60,
               softness=10),
        preset("Fat Bars", style=1, distortion=24, lineWidth=10,
               phaseAmt=60),
        preset("Vertical Signal", reverse=True, distortion=100),
        preset("Blurry Transmission", lowpass4=True, lowpass4Cutoff=0.004,
               distortion=1000, style=1, phaseAmt=300),
        preset("Soft Lowpass", lowpass1=True, lowpass2=True, lowpass3=True,
               distortion=120),
        preset("Drifting Carrier", waveSpeed=0.6, distortion=95),
        preset("Contour Topography", contourBands=12, colorMode=0,
               distortion=8, phaseAmt=400, lineWidth=1.2),
        preset("Liquid Displacement", style=3, displaceAmt=70,
               distortion=60, phaseAmt=200),
    ],
    [
        {"target": "zvm", "scale": 0.5, "body": MOD_HELP + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_c = fx_straight(fx_src(ze_edge(uv, edgeMode)));
    vec3 q_rgb = fx_srgb(q_c.rgb);
    if (invertInput > 0.5) q_rgb = vec3(1.0) - q_rgb;
    vec4 q_v = ze_mod_values(clamp(q_rgb, vec3(0.0), vec3(1.0)));
    return vec4(pow(max(q_v.rgb, vec3(0.0)), vec3(valueGamma)), q_c.a);
}
"""},
        {"target": "zvs", "scale": 0.5, "inputs": ["zvm"], "body": MOD_HELP + r"""
vec4 aurea_main(vec2 uv) {
    float q_r = clamp(0.012 / max(lowpass4Cutoff, 0.001), 2.0, 160.0);
    vec4 q_b = fx_blur_tex(zvm, uv, q_r, 32);
    vec4 q_b2 = fx_blur_tex(zvm, uv, q_r * 0.35, 16);
    return mix(q_b2, q_b, 0.65);
}
"""},
        {"inputs": ["zvs"], "body": MOD_HELP + r"""
vec4 ze_effect_main(vec2 uv) {
    vec4 q_src = fx_straight(fx_src(ze_edge(uv, edgeMode)));
    vec3 q_rgb = clamp(fx_srgb(q_src.rgb), vec3(0.0), vec3(1.0));
    if (invertInput > 0.5) q_rgb = vec3(1.0) - q_rgb;
    vec3 q_raw = pow(max(ze_mod_values(q_rgb).rgb, vec3(0.0)),
                     vec3(valueGamma));
    vec3 q_smooth = textureLod(zvs, uv, 0.0).rgb;
    float q_lp = (lowpass1 + lowpass2 + lowpass3) / 3.0;
    vec3 q_val = mix(q_raw, q_smooth, clamp(q_lp, 0.0, 1.0));
    if (lowpass4 > 0.5) q_val = q_smooth;
    // Channel switch permutations.
    int q_sw = int(floor(channelSwitch + 0.5));
    if (q_sw == 1) q_val = q_val.rbg;
    else if (q_sw == 2) q_val = q_val.grb;
    else if (q_sw == 3) q_val = q_val.gbr;
    else if (q_sw == 4) q_val = q_val.brg;
    else if (q_sw == 5) q_val = q_val.bgr;
    vec2 q_px = fx_px(uv);
    vec2 q_dim = max(aurea.region.zw, vec2(1.0));
    vec2 q_axis = reverse > 0.5 ? vec2(0.0, 1.0) : vec2(1.0, 0.0);
    q_axis = fx_rot(q_axis, scanAngle);
    float q_coord = dot(q_px, q_axis);
    float q_span = dot(q_dim, abs(q_axis));
    float q_dir = direction > 0.5 ? -1.0 : 1.0;
    float q_time = aurea.time.x * waveSpeed * 6.2831853 + evolution;
    float q_carrier = q_dir * (q_coord / max(q_span, 1.0))
                    * distortion * 6.2831853
                    + carrierOffset * 0.062831853 + q_time;
    vec3 q_wave = vec3(0.0);
    vec3 q_line = vec3(0.0);
    for (int q_ch = 0; q_ch < 3; ++q_ch) {
        float q_v = q_ch == 0 ? q_val.r : (q_ch == 1 ? q_val.g : q_val.b);
        float q_ph = q_carrier
            + phaseAmt * 0.01 * omega * 0.12 * (q_v - 0.5) * 6.2831853
            + channelSpread * 0.01 * float(q_ch - 1) * 3.14159265;
        if (contourBands > 0.5) {
            q_ph = q_v * contourBands * 6.2831853 + q_time;
        }
        float q_s = ze_wave_shape(sin(q_ph));
        float q_amp = amplitude * 0.01
            * mix(1.0, q_v * 1.6, clamp(valueWeight * 0.01, 0.0, 1.0));
        q_wave[q_ch] = clamp(0.5 + 0.5 * q_s * q_amp, 0.0, 1.5);
        float q_w = max(lineWidth * distortion / max(q_span, 1.0)
                        * 3.14159265, 0.02);
        float q_soft = mix(0.02, 0.9, softness * 0.01);
        q_line[q_ch] = smoothstep(q_w + q_soft, q_w * (1.0 - q_soft),
                                  abs(q_s)) * clamp(q_amp, 0.0, 1.2);
    }
    int q_style = int(floor(style + 0.5));
    vec3 q_sig = q_line;
    if (q_style == 1) q_sig = q_wave;
    else if (q_style == 2) q_sig = clamp(q_wave * 0.55 + q_line, 0.0, 1.5);
    vec3 q_out;
    int q_mode = int(floor(colorMode + 0.5));
    if (q_style == 3) {
        vec2 q_perp = vec2(-q_axis.y, q_axis.x);
        vec2 q_off = q_perp * (q_val.g - 0.5) * displaceAmt
                   + q_axis * (q_wave.g - 0.5) * displaceAmt * 0.4;
        vec4 q_d = fx_straight(fx_src(ze_edge(uv + fx_uv(q_off), edgeMode)));
        q_out = fx_srgb(q_d.rgb);
        q_sig = vec3(1.0);
    } else if (q_mode == 0) {
        q_out = mix(bgColor.rgb, inkColor.rgb, clamp(q_sig.r, 0.0, 1.0));
    } else if (q_mode == 2) {
        q_out = mix(vec3(1.0), vec3(1.0) - q_sig, 0.92)
              * mix(bgColor.rgb, vec3(1.0), 0.85);
        q_out = mix(bgColor.rgb, q_out, clamp(max(q_sig.r,
                    max(q_sig.g, q_sig.b)) + 0.35, 0.0, 1.0));
    } else if (q_mode == 3) {
        vec3 q_cmy = clamp(q_sig, vec3(0.0), vec3(1.0));
        float q_k = min(q_cmy.r, min(q_cmy.g, q_cmy.b)) * 0.6;
        q_out = vec3(1.0) - min(q_cmy + q_k, vec3(1.0));
        q_out = mix(bgColor.rgb, q_out, 0.9);
    } else if (q_mode == 4) {
        float q_hue = fract(q_val.r + hueSwing * 0.01 * (q_sig.r - 0.5));
        q_out = fx_hsv2rgb(vec3(q_hue, clamp(q_val.g + 0.25, 0.0, 1.0),
                                clamp(q_sig.b, 0.0, 1.0)));
        q_out = mix(bgColor.rgb, q_out,
                    clamp(q_sig.b + 0.15, 0.0, 1.0));
    } else {
        q_out = bgColor.rgb + q_sig * inkColor.rgb;
    }
    q_out *= gain * 0.01;
    if (hueSwing > 0.5 && q_mode == 1) {
        q_out = ze_hue(q_out, hueSwing * 0.01 * (q_val.g - 0.5) * 2.4);
    }
    if (invertOutput > 0.5) q_out = vec3(1.0) - q_out;
    float q_a = keepAlpha > 0.5 ? q_src.a
        : max(bgAlpha * 0.01, q_src.a * clamp(max(q_sig.r,
              max(q_sig.g, q_sig.b)), 0.0, 1.0));
    return fx_out(vec4(fx_lin(clamp(q_out, vec3(0.0), vec3(1.5))), q_a));
}
"""},
    ], 64))

# =====================================================================
# 3. Physarum (Zaebects) - slime-mould network. AUREA shader passes have
# no persistent agent state, so the trail field is a procedural
# sense/deposit-style network (domain-warped ridged noise + Voronoi
# veins) with a growth front, attractors and layer guidance.
# =====================================================================
PHYS_HELP = r"""
float ze_trail(vec2 q_p, float q_t) {
    float q_scale = 90.0 / max(sensorDistance, 1.0);
    vec2 q_warp = vec2(fx_fbm(q_p * q_scale * 0.011 + q_t * 0.03, 4),
                       fx_fbm(q_p * q_scale * 0.011 + 31.7 - q_t * 0.025, 4))
                - 0.5;
    float q_rot = rotationAngle * AUREA_PI / 180.0;
    q_warp = fx_rot(q_warp, q_rot) * (1.6 + jitter * 0.05);
    vec2 q_q = q_p + q_warp * sensorDistance * 4.0
             + vec2(sin(headingAngle), -cos(headingAngle)) * q_t * stepSize * 2.0;
    float q_n = fx_fbm(q_q * q_scale * 0.016, 5);
    float q_ridge = pow(clamp(1.0 - abs(q_n * 2.0 - 1.0), 0.0, 1.0),
                        veinSharpness);
    vec2 q_id;
    float q_edge;
    fx_voronoi(q_q / max(sensorDistance * 2.6, 4.0), q_id, q_edge);
    float q_vein = pow(clamp(1.0 - q_edge * 2.2, 0.0, 1.0), veinSharpness * 0.8);
    float q_style = veinStyle;
    float q_field = q_style < 0.5 ? q_ridge
        : (q_style < 1.5 ? q_vein : max(q_ridge, q_vein * 0.9));
    float q_sense = sensorAngle / 45.0;
    q_field = pow(clamp(q_field, 0.0, 1.0), mix(1.4, 0.7, clamp(q_sense, 0.0, 1.5)));
    return q_field;
}
"""
PLUGINS.append(plug(
    "zb-physarum", "Physarum", "Zaebects", "Zaebects Generate",
    "Grows a slime-mould vein network from a spawn shape with sensor "
    "angle and distance, deposit and decay, attractors, layer guidance, "
    "colour ramps, relief shading and glow.",
    [
        F("growthRate", "Growth Rate (px/s)", 26, 0, 400),
        F("density", "Particle Density (%)", 55, 1, 100),
        E("spawnShape", "Spawn Shape",
          ["Disc", "Ring", "Line", "Full Frame", "Colonies"], 0),
        P("spawnCenter", "Spawn Centre", [0.5, 0.5]),
        F("spawnSize", "Spawn Size (% of height)", 38, 1, 200),
        F("colonies", "Colony Grid", 5, 1, 16),
        A("headingAngle", "Growth Direction", 0),
        F("sensorAngle", "Sensor Angle (deg)", 22.5, 1, 90),
        F("sensorDistance", "Sensor Distance (cells)", 12, 1, 60),
        F("rotationAngle", "Rotation Angle (deg)", 45, 0, 90),
        F("stepSize", "Step Size (cells)", 1.0, 0, 8),
        F("jitter", "Random Turn (%)", 18, 0, 100),
        F("deposit", "Deposit", 5, 0, 20),
        F("decay", "Decay (%)", 22, 0, 95),
        F("diffusion", "Diffusion (%)", 40, 0, 100),
        E("veinStyle", "Vein Style", ["Ridged Trails", "Cellular Veins",
                                      "Combined Network"], 2),
        F("veinSharpness", "Vein Sharpness", 3.2, 0.5, 12),
        F("layerGuide", "Layer Guidance (%)", 35, 0, 100),
        B("attr1On", "Attractor 1", False),
        P("attr1Pos", "Attractor 1 Position", [0.25, 0.5]),
        F("attr1Strength", "Attractor 1 Strength (- repels)", 5, -20, 20),
        B("attr2On", "Attractor 2", False),
        P("attr2Pos", "Attractor 2 Position", [0.75, 0.5]),
        F("attr2Strength", "Attractor 2 Strength (- repels)", 5, -20, 20),
        F("exposure", "Exposure", 2.6, 0, 12),
        F("gammaV", "Gamma", 1.0, 0.2, 3),
        B("invert", "Invert", False),
        E("colorMode", "Colour", ["Mono", "Ramp", "Layer Colour"], 1),
        C("rampLow", "Ramp Low", "#1B0F3A"),
        C("rampMidCol", "Ramp Middle", "#F2A33A"),
        C("rampHigh", "Ramp High", "#FFF6D6"),
        F("rampMid", "Middle Position (%)", 45, 1, 99),
        C("monoColor", "Mono Colour", "#F5E663"),
        F("shading", "Relief Shading (%)", 30, 0, 100),
        F("relief", "Relief Height", 6, 0, 30),
        A("lightAngle", "Light Direction", -45),
        F("specular", "Specular (%)", 12, 0, 100),
        F("glowAmount", "Glow (%)", 25, 0, 200),
        C("glowColor", "Glow Colour", "#FFB347"),
        E("composite", "Composite",
          ["Replace", "Over Layer", "Reveal Layer", "Displace Layer",
           "Multiply Layer"], 0),
        C("bgColor", "Background", "#05070A"),
        F("displaceAmount", "Displacement (px)", 20, 0, 120),
        E("edgeMode", "Edges", EDGE, 2),
        I("seed", "Random Seed", 1, 0, 9999),
    ],
    [
        preset("Default"),
        preset("Fine Veins", sensorDistance=6, veinSharpness=5,
               density=70, decay=30),
        preset("Large Cells", sensorDistance=30, veinStyle=1,
               veinSharpness=2),
        preset("Expanding Ring", spawnShape=1, growthRate=60,
               spawnSize=12),
        preset("Colonies", spawnShape=4, colonies=7, sensorDistance=9),
        preset("Cellular Islands", veinStyle=1, decay=55, density=40,
               colorMode=0, monoColor="#8FE3FF"),
        preset("Labyrinth", sensorAngle=55, rotationAngle=80,
               veinStyle=0, veinSharpness=4.5),
        preset("Bioluminescent", rampLow="#02141F", rampMidCol="#12C2A0",
               rampHigh="#E8FFF8", glowAmount=90, glowColor="#19E3C2",
               bgColor="#010608"),
        preset("Relief Mould", shading=85, relief=14, specular=45,
               colorMode=0, monoColor="#E8D44D"),
        preset("Layer Reveal", composite=2, layerGuide=80, growthRate=40),
        preset("Over Footage", composite=1, layerGuide=60, glowAmount=40),
        preset("Melting Footage", composite=3, displaceAmount=55,
               layerGuide=50),
        preset("Food Sources", attr1On=True, attr2On=True,
               attr1Strength=9, attr2Strength=9, spawnShape=3),
        preset("Golden Network", rampLow="#140A02", rampMidCol="#D98A1F",
               rampHigh="#FFF3C4", exposure=3.4, glowAmount=55),
    ],
    [
        {"target": "phf", "scale": 0.5, "body": PHYS_HELP + r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_px = fx_px(uv);
    vec2 q_dim = max(aurea.region.zw, vec2(1.0));
    float q_t = aurea.time.x + seed * 0.37;
    vec4 q_src = fx_straight(fx_src(ze_edge(uv, edgeMode)));
    float q_guide = fx_luma(fx_srgb(q_src.rgb)) * q_src.a;
    float q_field = ze_trail(q_px + seed * 131.0, q_t);
    q_field *= mix(1.0, 0.25 + q_guide * 1.5, layerGuide * 0.01);
    // Growth front from the spawn shape.
    vec2 q_c = spawnCenter * q_dim;
    float q_front = spawnSize * 0.01 * q_dim.y
                  + growthRate * (aurea.time.x + 2.5);
    float q_mask = 1.0;
    int q_shape = int(floor(spawnShape + 0.5));
    if (q_shape == 0) {
        q_mask = smoothstep(q_front, q_front * 0.72, length(q_px - q_c));
    } else if (q_shape == 1) {
        float q_r = length(q_px - q_c);
        float q_ring = spawnSize * 0.01 * q_dim.y
                     + growthRate * aurea.time.x;
        q_mask = smoothstep(90.0, 8.0, abs(q_r - q_ring));
    } else if (q_shape == 2) {
        vec2 q_dir = vec2(sin(headingAngle), -cos(headingAngle));
        float q_along = dot(q_px - q_c, q_dir)
                      + spawnSize * 0.01 * q_dim.y;
        q_mask = smoothstep(q_front, q_front * 0.8, q_along)
               * smoothstep(160.0, 20.0, abs(dot(q_px - q_c,
                    vec2(-q_dir.y, q_dir.x))));
    } else if (q_shape == 4) {
        vec2 q_cell = q_dim / max(colonies, 1.0);
        vec2 q_local = mod(q_px, q_cell) - q_cell * 0.5;
        q_mask = smoothstep(q_front * 0.45, q_front * 0.3,
                            length(q_local));
    }
    float q_attr = 0.0;
    if (attr1On > 0.5) {
        float q_d = length(q_px - attr1Pos * q_dim) / max(q_dim.y, 1.0);
        q_attr += attr1Strength * 0.08 * exp(-q_d * q_d * 22.0);
    }
    if (attr2On > 0.5) {
        float q_d = length(q_px - attr2Pos * q_dim) / max(q_dim.y, 1.0);
        q_attr += attr2Strength * 0.08 * exp(-q_d * q_d * 22.0);
    }
    float q_dens = smoothstep(1.0 - density * 0.011,
                              1.02 - density * 0.011, q_field);
    float q_trail = clamp(q_field * (0.35 + deposit * 0.16)
                        * (1.0 - decay * 0.006) + q_attr, 0.0, 2.0)
                  * q_mask * mix(0.35, 1.0, q_dens);
    return vec4(q_trail, q_guide, q_mask, q_src.a);
}
"""},
        {"target": "phg", "scale": 0.25, "inputs": ["phf"], "body": r"""
vec4 aurea_main(vec2 uv) {
    float q_r = 4.0 + diffusion * 0.55;
    return fx_blur_tex(phf, uv, q_r, 32);
}
"""},
        {"inputs": ["phf", "phg"], "body": r"""
vec4 ze_effect_main(vec2 uv) {
    vec4 q_f = textureLod(phf, uv, 0.0);
    vec4 q_g = textureLod(phg, uv, 0.0);
    vec4 q_src = fx_straight(fx_src(ze_edge(uv, edgeMode)));
    float q_v = q_f.r;
    if (invert > 0.5) q_v = clamp(1.0 - q_v, 0.0, 1.0) * q_f.b;
    float q_tone = pow(clamp(q_v * exposure * 0.42, 0.0, 1.6),
                       1.0 / max(gammaV, 0.05));
    vec3 q_col;
    int q_mode = int(floor(colorMode + 0.5));
    if (q_mode == 0) {
        q_col = monoColor.rgb * q_tone;
    } else if (q_mode == 2) {
        q_col = fx_srgb(q_src.rgb) * (0.25 + q_tone * 1.5);
    } else {
        float q_mid = rampMid * 0.01;
        q_col = q_tone < q_mid
            ? mix(rampLow.rgb, rampMidCol.rgb, q_tone / max(q_mid, 0.01))
            : mix(rampMidCol.rgb, rampHigh.rgb,
                  clamp((q_tone - q_mid) / max(1.0 - q_mid, 0.01), 0.0, 1.0));
        q_col *= clamp(q_tone * 1.7, 0.0, 1.4);
    }
    // Relief shading from the trail-field gradient.
    vec2 q_e = fx_uv(vec2(3.0));
    float q_gx = textureLod(phf, uv + vec2(q_e.x, 0.0), 0.0).r
               - textureLod(phf, uv - vec2(q_e.x, 0.0), 0.0).r;
    float q_gy = textureLod(phf, uv + vec2(0.0, q_e.y), 0.0).r
               - textureLod(phf, uv - vec2(0.0, q_e.y), 0.0).r;
    vec3 q_n = normalize(vec3(-q_gx * relief, -q_gy * relief, 1.0));
    vec3 q_l = normalize(vec3(sin(lightAngle), -cos(lightAngle), 0.75));
    float q_diff = max(dot(q_n, q_l), 0.0);
    q_col *= mix(1.0, 0.35 + q_diff * 1.15, shading * 0.01);
    q_col += vec3(1.0) * pow(max(dot(reflect(-q_l, q_n),
             vec3(0.0, 0.0, 1.0)), 0.0), 28.0) * specular * 0.01
             * clamp(q_v, 0.0, 1.0);
    q_col += glowColor.rgb * pow(clamp(q_g.r, 0.0, 1.5), 1.6)
           * glowAmount * 0.01 * 0.55;
    vec3 q_lin = fx_lin(clamp(q_col, vec3(0.0), vec3(1.6)));
    vec3 q_bg = fx_lin(bgColor.rgb);
    int q_comp = int(floor(composite + 0.5));
    vec3 q_out;
    float q_a;
    if (q_comp == 1) {
        float q_k = clamp(q_v * 1.6 + q_g.r * 0.35, 0.0, 1.0);
        q_out = mix(q_src.rgb, q_lin, q_k);
        q_a = max(q_src.a, q_k);
    } else if (q_comp == 2) {
        q_out = q_src.rgb;
        q_a = clamp(q_v * 1.8, 0.0, 1.0) * max(q_src.a, 0.001);
        if (q_src.a < 0.01) q_a = clamp(q_v * 1.8, 0.0, 1.0);
    } else if (q_comp == 3) {
        vec2 q_off = vec2(q_gx, q_gy) * displaceAmount * 2.2;
        vec4 q_d = fx_straight(fx_src(ze_edge(uv + fx_uv(q_off), edgeMode)));
        q_out = q_d.rgb + q_lin * clamp(q_v - 0.55, 0.0, 1.0) * 0.7;
        q_a = max(q_d.a, clamp(q_v, 0.0, 1.0));
    } else if (q_comp == 4) {
        q_out = q_src.rgb * (q_bg + q_lin * 1.6);
        q_a = q_src.a;
    } else {
        q_out = q_bg + q_lin;
        q_a = 1.0;
    }
    return fx_out(vec4(q_out, clamp(q_a, 0.0, 1.0)));
}
"""},
    ], 96))

# =====================================================================
# 4. Signal (Zaebects) - analog TV transmission. Pass 1 encodes a real
# composite signal (Y + quadrature chroma on a subcarrier), pass 2
# separates/decodes it with FIR + comb filtering, pass 3 finishes.
# =====================================================================
SIG_HELP = r"""
vec3 ze_rgb2yiq(vec3 q_c) {
    return vec3(dot(q_c, vec3(0.299, 0.587, 0.114)),
                dot(q_c, vec3(0.596, -0.274, -0.322)),
                dot(q_c, vec3(0.211, -0.523, 0.312)));
}
vec3 ze_yiq2rgb(vec3 q_c) {
    return vec3(q_c.x + 0.956 * q_c.y + 0.619 * q_c.z,
                q_c.x - 0.272 * q_c.y - 0.647 * q_c.z,
                q_c.x - 1.106 * q_c.y + 1.703 * q_c.z);
}
float ze_sig_time() { return aurea.time.x * timeSpeed * 0.01 + seed * 0.13; }
float ze_carrier(vec2 q_px, vec2 q_dim) {
    float q_line = floor(q_px.y / max(q_dim.y, 1.0) * lines);
    float q_frame = dotCrawl > 0.5 ? floor(ze_sig_time() * 24.0) : 0.0;
    float q_phase = q_px.x / max(q_dim.x, 1.0) * subcarrier
                  + q_line * 0.5 + q_frame * 0.5;
    q_phase += phaseNoise * 0.0028
             * (fx_hash(vec2(q_line, floor(ze_sig_time() * 24.0))) - 0.5);
    if (standard > 0.5) q_phase += q_line * 0.25;
    return q_phase * 6.2831853;
}
"""
PLUGINS.append(plug(
    "zb-signal", "Signal", "Zaebects", "Zaebects Stylize",
    "Encodes the layer as an analog composite TV signal and decodes it "
    "back: subcarrier chroma, comb separation, dot crawl, ghosting, "
    "noise, dropouts, bend and sync loss.",
    [
        E("standard", "Standard", ["NTSC", "PAL"], 0),
        F("lines", "Lines", 480, 120, 1080),
        F("subcarrier", "Subcarrier Cycles Per Line", 190, 40, 420),
        B("dotCrawl", "Dot Crawl (frame phase)", True),
        E("lumaFilter", "Luma Separation",
          ["Notch", "2-Line Comb", "3-Line Comb", "S-Video (clean)"], 1),
        F("lumaBandwidth", "Luma Low-pass (carrier periods)", 0.6, 0.1, 4),
        F("chromaBandwidth", "Chroma Bandwidth (carrier periods)", 3, 0.4, 12),
        F("chromaLevel", "Chroma Level (%)", 100, 0, 250),
        F("chromaDelay", "Chroma Delay (px)", 6, -40, 40),
        A("hue", "Hue", 0),
        F("phaseNoise", "Phase Noise (degrees)", 4, 0, 90),
        F("saturation", "Saturation (%)", 100, 0, 250),
        B("palDelayLine", "PAL Delay Line", True),
        F("crossColor", "Cross-Colour (%)", 35, 0, 100),
        F("sharpness", "Sharpness (%)", 35, 0, 200),
        F("sharpRadius", "Sharpness Radius (px)", 1.5, 0.5, 8),
        F("gain", "Gain (%)", 100, 0, 250),
        F("blackLevel", "Black Level (%)", 0, -30, 60),
        F("whiteClip", "White Clip (%)", 110, 50, 160),
        F("noiseAmt", "Noise (%)", 12, 0, 100),
        F("noiseGrain", "Noise Grain (px)", 1.5, 0.5, 8),
        F("snow", "Snow (%)", 0, 0, 100),
        F("ghostAmount", "Ghost (%)", 12, 0, 100),
        F("ghostDelay", "Ghost Delay (px)", 30, 0, 300),
        F("interference", "Interference (%)", 0, 0, 100),
        F("interferenceSize", "Interference Size (px)", 9, 1, 80),
        A("interferenceAngle", "Interference Angle", 30),
        F("interferenceSpeed", "Interference Speed", 4, 0, 30),
        F("dropouts", "Dropouts (%)", 0, 0, 100),
        F("dropLength", "Dropout Length (px)", 160, 8, 800),
        F("lineJitter", "Line Jitter (px)", 1.5, 0, 30),
        F("waveJitter", "Wave Jitter (px)", 2, 0, 40),
        F("bendAmount", "TV Bend (px)", 18, 0, 200),
        F("bendHeight", "Bend Height (%)", 8, 1, 60),
        F("bendWobble", "Bend Wobble Speed", 2, 0, 20),
        F("hHold", "Horizontal Hold (px per line)", 0, -4, 4),
        F("rollSpeed", "Vertical Roll (frames/s)", 0, -60, 60),
        F("blankBar", "Blanking Bar (%)", 8, 0, 60),
        F("signalLoss", "Signal Loss (%)", 0, 0, 100),
        F("scanlines", "Scanlines (%)", 0, 0, 100),
        F("timeSpeed", "Time Speed (%)", 100, 0, 300),
        B("keepAlpha", "Keep Layer Alpha", False),
        I("seed", "Random Seed", 1, 0, 9999),
    ],
    [
        preset("Default"),
        preset("Clean Broadcast", noiseAmt=2, ghostAmount=0, bendAmount=0,
               lineJitter=0, waveJitter=0, phaseNoise=0, lumaFilter=2),
        preset("Weak Antenna", noiseAmt=45, snow=25, ghostAmount=35,
               ghostDelay=70, signalLoss=18),
        preset("Worn VHS", chromaBandwidth=7, chromaDelay=14, noiseAmt=22,
               dropouts=35, bendAmount=30, saturation=82),
        preset("Rainbow Dot Crawl", crossColor=95, lumaFilter=0,
               subcarrier=150, sharpness=70),
        preset("Rolling Picture", rollSpeed=14, blankBar=22, bendAmount=8),
        preset("Lost Horizontal Hold", hHold=1.6, lineJitter=6,
               waveJitter=10),
        preset("RF Interference", interference=75, interferenceSize=14,
               noiseAmt=18),
        preset("PAL Broadcast", standard=1, lines=576, subcarrier=220,
               palDelayLine=True),
        preset("PAL Hue Errors", standard=1, palDelayLine=False,
               phaseNoise=38, hue=24),
        preset("Low Res Retro Feed", lines=240, subcarrier=110,
               chromaBandwidth=6, scanlines=35),
        preset("Total Signal Loss", signalLoss=85, snow=80, noiseAmt=70,
               rollSpeed=8, hHold=0.8),
        preset("S-Video Clean", lumaFilter=3, noiseAmt=4, ghostAmount=0,
               crossColor=0),
        preset("Ghost Town", ghostAmount=65, ghostDelay=120, noiseAmt=8),
    ],
    [
        {"target": "zse", "body": SIG_HELP + r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_dim = max(aurea.region.zw, vec2(1.0));
    vec2 q_px = fx_px(uv);
    float q_t = ze_sig_time();
    float q_line = floor(q_px.y / q_dim.y * lines);
    // Sync / geometry faults applied before encoding.
    float q_bend = bendAmount * exp(-pow((uv.y - 0.92)
                 / max(bendHeight * 0.01, 0.01), 2.0))
                 * (0.7 + 0.3 * sin(q_t * bendWobble * 6.2831853));
    float q_jit = (fx_hash(vec2(q_line, floor(q_t * 24.0) + seed)) - 0.5)
                * lineJitter * 2.0
                + sin(uv.y * 40.0 + q_t * 9.0) * waveJitter * 0.35;
    vec2 q_warp = q_px + vec2(q_bend + q_jit + hHold * q_line,
                              rollSpeed * q_t * 2.0);
    vec2 q_wuv = fract(q_warp / q_dim);
    vec4 q_src = fx_straight(fx_src(q_wuv));
    vec3 q_rgb = clamp(fx_srgb(q_src.rgb), vec3(0.0), vec3(1.0));
    vec3 q_yiq = ze_rgb2yiq(q_rgb);
    float q_ph = ze_carrier(q_px, q_dim);
    float q_comp = q_yiq.x + q_yiq.y * cos(q_ph) + q_yiq.z * sin(q_ph);
    return vec4(q_comp, q_yiq.x, q_src.a, q_line / max(lines, 1.0));
}
"""},
        {"target": "zsd", "inputs": ["zse"], "body": SIG_HELP + r"""
float ze_comp(vec2 q_uv, vec2 q_dim) {
    vec2 q_px = q_uv * q_dim;
    float q_c = textureLod(zse, q_uv, 0.0).r;
    float q_t = ze_sig_time();
    float q_frame = floor(q_t * 24.0);
    // Ghost: delayed echo of the composite waveform.
    if (ghostAmount > 0.5) {
        q_c += textureLod(zse, q_uv - fx_uv(vec2(ghostDelay, 0.0)), 0.0).r
             * ghostAmount * 0.01 * 0.8;
    }
    vec2 q_cell = floor(q_px / max(noiseGrain, 0.5));
    float q_n = fx_hash(q_cell + vec2(seed, q_frame * 13.0)) - 0.5;
    q_c += q_n * noiseAmt * 0.01 * 0.55;
    if (snow > 0.5) {
        float q_s = fx_hash(q_cell * 1.7 + vec2(q_frame * 7.0, seed));
        q_c = mix(q_c, q_s * 1.4 - 0.2, snow * 0.01 * 0.8);
    }
    if (interference > 0.5) {
        vec2 q_dir = vec2(sin(interferenceAngle), -cos(interferenceAngle));
        float q_w = sin(dot(q_px, q_dir) / max(interferenceSize, 1.0)
                      * 6.2831853 + q_t * interferenceSpeed * 6.2831853);
        q_c += q_w * interference * 0.01 * 0.22;
    }
    if (dropouts > 0.5) {
        float q_row = floor(q_px.y / 3.0);
        float q_seg = floor(q_px.x / max(dropLength, 8.0));
        float q_h = fx_hash(vec2(q_seg, q_row + q_frame * 3.0 + seed));
        if (q_h * 100.0 < dropouts * 0.35) q_c = mix(q_c, 0.92, 0.85);
    }
    return q_c;
}
vec4 aurea_main(vec2 uv) {
    vec2 q_dim = max(aurea.region.zw, vec2(1.0));
    vec2 q_px = fx_px(uv);
    float q_period = q_dim.x / max(subcarrier, 1.0);
    float q_step = max(q_period * 0.25, 0.5);
    float q_y = 0.0;
    float q_yw = 0.0;
    vec2 q_iq = vec2(0.0);
    float q_cw = 0.0;
    float q_sig_y = lumaBandwidth * q_period;
    float q_sig_c = chromaBandwidth * q_period * 0.5;
    for (int q_k = -12; q_k <= 12; ++q_k) {
        float q_off = float(q_k) * q_step;
        vec2 q_suv = uv + fx_uv(vec2(q_off + chromaDelay * 0.35, 0.0));
        float q_c = ze_comp(q_suv, q_dim);
        float q_wy = exp(-q_off * q_off / max(2.0 * q_sig_y * q_sig_y, 0.01));
        q_y += q_c * q_wy;
        q_yw += q_wy;
        vec2 q_tpx = q_px + vec2(q_off + chromaDelay, 0.0);
        float q_ph = ze_carrier(q_tpx, q_dim);
        float q_wc = exp(-q_off * q_off / max(2.0 * q_sig_c * q_sig_c, 0.01));
        q_iq += q_c * vec2(cos(q_ph), sin(q_ph)) * q_wc;
        q_cw += q_wc;
    }
    q_y /= max(q_yw, 0.001);
    q_iq *= 2.0 / max(q_cw, 0.001);
    // Comb separation using neighbouring lines (carrier phase flips).
    int q_filter = int(floor(lumaFilter + 0.5));
    float q_lh = q_dim.y / max(lines, 1.0);
    if (q_filter == 1 || q_filter == 2) {
        float q_up = ze_comp(uv - fx_uv(vec2(0.0, q_lh)), q_dim);
        float q_dn = ze_comp(uv + fx_uv(vec2(0.0, q_lh)), q_dim);
        float q_comb_y = q_filter == 1 ? (ze_comp(uv, q_dim) + q_up) * 0.5
            : (q_up + 2.0 * ze_comp(uv, q_dim) + q_dn) * 0.25;
        q_y = mix(q_y, q_comb_y, 0.75);
    }
    if (standard > 0.5 && palDelayLine > 0.5) {
        // PAL: average chroma with the line above (V axis alternates).
        vec2 q_prev = vec2(0.0);
        float q_pw = 0.0;
        for (int q_k = -6; q_k <= 6; ++q_k) {
            float q_off = float(q_k) * q_step * 2.0;
            vec2 q_suv = uv + fx_uv(vec2(q_off + chromaDelay, -q_lh));
            float q_c = ze_comp(q_suv, q_dim);
            float q_ph = ze_carrier(q_px + vec2(q_off + chromaDelay, -q_lh),
                                    q_dim);
            float q_wc = exp(-q_off * q_off
                           / max(2.0 * q_sig_c * q_sig_c, 0.01));
            q_prev += q_c * vec2(cos(q_ph), -sin(q_ph)) * q_wc;
            q_pw += q_wc;
        }
        q_prev *= 2.0 / max(q_pw, 0.001);
        q_iq = (q_iq + q_prev) * 0.5;
    }
    if (q_filter == 3) {
        vec4 q_clean = fx_straight(fx_src(uv));
        vec3 q_yiq = ze_rgb2yiq(clamp(fx_srgb(q_clean.rgb),
                                      vec3(0.0), vec3(1.0)));
        q_y = q_yiq.x;
        q_iq = q_yiq.yz;
    }
    // Cross-colour: high-frequency luma leaks into chroma.
    float q_hf = ze_comp(uv, q_dim) - q_y;
    float q_ph0 = ze_carrier(q_px, q_dim);
    q_iq += q_hf * vec2(cos(q_ph0), sin(q_ph0)) * crossColor * 0.01 * 0.6;
    float q_alpha = textureLod(zse, uv, 0.0).b;
    return vec4(q_y, q_iq, q_alpha);
}
"""},
        {"inputs": ["zsd"], "body": SIG_HELP + r"""
vec4 ze_effect_main(vec2 uv) {
    vec4 q_d = textureLod(zsd, uv, 0.0);
    vec2 q_dim = max(aurea.region.zw, vec2(1.0));
    float q_y = q_d.r;
    if (sharpness > 0.5) {
        vec2 q_e = fx_uv(vec2(sharpRadius, 0.0));
        float q_blur = (textureLod(zsd, uv + q_e, 0.0).r
                      + textureLod(zsd, uv - q_e, 0.0).r) * 0.5;
        q_y += (q_y - q_blur) * sharpness * 0.01;
    }
    vec2 q_iq = q_d.gb * chromaLevel * 0.01;
    float q_hue = hue;
    q_iq = fx_rot(q_iq, q_hue);
    vec3 q_rgb = ze_yiq2rgb(vec3(q_y, q_iq));
    q_rgb = ze_sat(q_rgb, saturation * 0.01);
    q_rgb = q_rgb * gain * 0.01 + blackLevel * 0.01;
    q_rgb = min(q_rgb, vec3(whiteClip * 0.01));
    if (signalLoss > 0.5) {
        float q_t = ze_sig_time();
        vec2 q_cell = floor(fx_px(uv) / 2.0);
        float q_snow = fx_hash(q_cell + vec2(floor(q_t * 24.0) * 7.0, seed));
        q_rgb = mix(q_rgb, vec3(q_snow), signalLoss * 0.01 * 0.9);
    }
    if (scanlines > 0.5) {
        float q_line = fract(uv.y * lines);
        float q_mask = smoothstep(0.0, 0.45, q_line)
                     * smoothstep(1.0, 0.55, q_line);
        q_rgb *= mix(1.0, 0.35 + 0.65 * q_mask, scanlines * 0.01);
    }
    if (blankBar > 0.5 && rollSpeed != 0.0) {
        float q_bar = fract(uv.y + ze_sig_time() * rollSpeed * 0.004);
        float q_in = step(q_bar, blankBar * 0.01);
        q_rgb = mix(q_rgb, vec3(0.02), q_in * 0.92);
    }
    float q_a = keepAlpha > 0.5 ? q_d.a : 1.0;
    return fx_out(vec4(fx_lin(clamp(q_rgb, vec3(0.0), vec3(1.4))), q_a));
}
"""},
    ], 128))

# =====================================================================
# 5. Glitchify (Element Supply Co) - burst-gated digital corruption.
# Pass 1: transform jump, multi-scale block shift, tears, tracking
# waves and directional pixel-sort streaks. Pass 2: RGB split / channel
# scale, bit crush, flashes, scanlines and noise.
# =====================================================================
GLI_HELP = r"""
float ze_gate() {
    if (alwaysOn > 0.5) return glitchAmount * 0.01;
    float q_t = (aurea.time.x + timeOffset) * max(speed, 0.001);
    float q_cycle = floor(q_t);
    float q_f = fract(q_t);
    float q_on = step(fx_hash(vec2(q_cycle, seed * 7.0)),
                      oscillation * 0.01);
    float q_env = smoothstep(0.0, 0.12, q_f) * smoothstep(1.0, 0.55, q_f);
    return glitchAmount * 0.01 * q_on * max(q_env, 0.15);
}
float ze_block_frame() {
    return floor((aurea.time.x + timeOffset) * max(blockSpeed, 0.001));
}
"""
PLUGINS.append(plug(
    "esc-glitchify", "Glitchify", "Element Supply Co",
    "ElementSupply Stylize",
    "Burst-gated digital glitch: transform jumps, block shifts, line "
    "tears, RGB split and channel scale, pixel-sort streaks, tracking "
    "waves, bit crush, flashes and scanlines.",
    [
        F("glitchAmount", "Glitchify Amount (%)", 60, 0, 100),
        F("speed", "Speed (glitches / s)", 8, 0, 60),
        F("oscillation", "Oscillation (% of time glitching)", 45, 0, 100),
        B("alwaysOn", "Always Glitching", False),
        F("timeOffset", "Time Offset (s)", 0, -10, 10),
        F("blockSpeed", "Block Refresh Rate", 12, 0, 60),
        F("transformAmount", "Transform Glitch (%)", 30, 0, 100),
        F("transformX", "Transform Jump X (px)", 60, 0, 400),
        F("transformY", "Transform Jump Y (px)", 20, 0, 400),
        F("transformScale", "Transform Scale Jump (%)", 3, 0, 50),
        F("blockAmount", "Block Shift (%)", 100, 0, 100),
        F("blockDensity", "Block Density (%)", 18, 0, 100),
        F("blockWidth", "Block Width (px)", 180, 8, 800),
        F("blockHeight", "Block Height (px)", 40, 2, 400),
        F("blockShiftX", "Block Shift X (px)", 120, 0, 600),
        F("blockShiftY", "Block Shift Y (px)", 8, 0, 200),
        F("blockRgb", "Block RGB Split (px)", 14, 0, 80),
        F("swapChance", "Channel Swap Blocks (%)", 15, 0, 100),
        F("invertChance", "Invert Blocks (%)", 8, 0, 100),
        F("dataBlocks", "Data Blocks (%)", 10, 0, 100),
        F("tearAmount", "Line Tears (px)", 40, 0, 300),
        F("tearRows", "Tear Rows", 120, 4, 600),
        F("tearDensity", "Tear Density (%)", 10, 0, 100),
        F("rgbSplit", "RGB Split (px)", 8, 0, 80),
        A("rgbAngle", "RGB Split Angle", 0),
        F("rgbJitter", "RGB Jitter (%)", 60, 0, 100),
        F("channelScale", "Channel Scale (%)", 1.5, 0, 20),
        F("sortAmount", "Pixel Sort (%)", 0, 0, 100),
        A("sortAngle", "Sort Direction", 90),
        F("sortLength", "Sort Length (px)", 300, 10, 1200),
        F("sortLow", "Sort Threshold Low (%)", 25, 0, 100),
        F("sortHigh", "Sort Threshold High (%)", 100, 0, 100),
        B("sortOrder", "Reverse Sort", False),
        F("waveAmount", "Tracking Waves (px)", 0, 0, 120),
        F("waveBands", "Wave Bands", 3, 0.5, 24),
        F("bitCrush", "Bit Crush (%)", 20, 0, 100),
        F("invertFlash", "Invert Flashes (%)", 10, 0, 100),
        F("flicker", "Opacity Flicker (%)", 0, 0, 100),
        F("scanlines", "Scan Lines (%)", 15, 0, 100),
        F("noiseAmount", "Digital Noise (%)", 10, 0, 100),
        E("edges", "Edges", EDGE, 2),
        B("showGate", "Show Burst Timing", False),
        I("seed", "Random Seed", 0, 0, 9999),
    ],
    [
        preset("Default"),
        preset("Subtle Digital", glitchAmount=28, oscillation=25,
               blockDensity=8, rgbSplit=4, noiseAmount=4),
        preset("Heavy Corruption", glitchAmount=100, oscillation=85,
               blockDensity=42, tearDensity=30, dataBlocks=35,
               bitCrush=55),
        preset("RGB Jitter Only", blockAmount=0, tearDensity=0,
               dataBlocks=0, rgbSplit=22, rgbJitter=95, scanlines=0,
               noiseAmount=0, bitCrush=0),
        preset("Block Shift", blockDensity=34, blockWidth=320,
               blockHeight=64, blockShiftX=220, rgbSplit=3),
        preset("Pixel Sort Streaks", sortAmount=85, sortAngle=90,
               blockAmount=25, glitchAmount=80, alwaysOn=True),
        preset("Horizontal Sort Melt", sortAmount=90, sortAngle=0,
               sortLength=700, sortLow=15, alwaysOn=True),
        preset("Tracking Error", waveAmount=55, waveBands=5,
               tearDensity=22, scanlines=40, blockAmount=30),
        preset("Transition Burst", speed=2.5, oscillation=30,
               glitchAmount=100, transformAmount=80),
        preset("Frozen State", speed=0.05, blockSpeed=0.05, alwaysOn=True,
               glitchAmount=75),
        preset("Broken Signal", dataBlocks=45, invertChance=25,
               swapChance=40, noiseAmount=35, flicker=30),
        preset("Data Transfer", blockHeight=14, blockWidth=520,
               tearRows=260, tearDensity=26, sortAmount=40),
        preset("Channel Scale Ghost", channelScale=8, rgbSplit=2,
               blockAmount=20, alwaysOn=True),
        preset("Strobe Invert", invertFlash=65, flicker=55, speed=14,
               oscillation=70),
    ],
    [
        {"target": "gfs", "body": GLI_HELP + r"""
vec4 aurea_main(vec2 uv) {
    float q_gate = ze_gate();
    float q_bf = ze_block_frame();
    vec2 q_px = fx_px(uv);
    vec2 q_dim = max(aurea.region.zw, vec2(1.0));
    // Transform jump (whole-layer offset + scale pop).
    vec2 q_tuv = uv;
    float q_th = fx_hash(vec2(q_bf, seed + 41.0));
    if (q_th * 100.0 < transformAmount * q_gate * 1.6) {
        vec2 q_jump = (fx_hash2(vec2(q_bf, seed + 43.0)) - 0.5) * 2.0;
        q_tuv += fx_uv(q_jump * vec2(transformX, transformY) * q_gate);
        float q_sc = 1.0 + (fx_hash(vec2(q_bf, seed + 47.0)) - 0.5)
                   * transformScale * 0.02 * q_gate;
        q_tuv = (q_tuv - 0.5) / max(q_sc, 0.2) + 0.5;
    }
    // Multi-scale block shift: coarse blocks + fine slices.
    vec2 q_off = vec2(0.0);
    float q_block_id = 0.0;
    for (int q_l = 0; q_l < 3; ++q_l) {
        float q_div = q_l == 0 ? 1.0 : (q_l == 1 ? 0.37 : 2.6);
        vec2 q_bs = vec2(blockWidth, blockHeight) * q_div;
        vec2 q_cell = floor(q_px / max(q_bs, vec2(1.0)));
        float q_h = fx_hash(q_cell + vec2(q_bf * (1.0 + float(q_l)),
                                          seed + float(q_l) * 19.0));
        if (q_h * 100.0 < blockDensity * q_gate * (q_l == 1 ? 0.6 : 1.0)) {
            vec2 q_sh = (fx_hash2(q_cell + vec2(q_bf, seed + 3.0)) - 0.5)
                      * 2.0;
            q_off += q_sh * vec2(blockShiftX, blockShiftY)
                   * blockAmount * 0.01 * q_gate / (1.0 + float(q_l));
            if (q_l == 0) q_block_id = q_h;
        }
    }
    // Line tears.
    float q_row = floor(uv.y * tearRows);
    float q_rh = fx_hash(vec2(q_row, q_bf + seed));
    if (q_rh * 100.0 < tearDensity * q_gate * 1.8) {
        q_off.x += (fx_hash(vec2(q_row, q_bf + 7.0)) - 0.5) * 2.0
                 * tearAmount * q_gate;
    }
    // Tracking waves.
    float q_wave = sin(uv.y * waveBands * 6.2831853
                     + aurea.time.x * 7.0) * waveAmount * q_gate;
    q_off.x += q_wave * smoothstep(0.4, 1.0,
               fx_noise(vec2(uv.y * waveBands * 3.0, q_bf * 0.1)));
    vec2 q_suv = ze_edge(q_tuv + fx_uv(q_off), edges);
    vec4 q_c = fx_straight(fx_src(q_suv));
    // Pixel-sort streaks: pull the extreme in-threshold sample along
    // the sort direction into this pixel.
    if (sortAmount > 0.5 && q_gate > 0.01) {
        vec2 q_dir = vec2(sin(sortAngle), -cos(sortAngle));
        vec4 q_best = q_c;
        float q_best_l = fx_luma(fx_srgb(q_c.rgb));
        for (int q_k = 1; q_k <= 24; ++q_k) {
            float q_f = float(q_k) / 24.0;
            vec2 q_puv = ze_edge(q_suv + fx_uv(q_dir * sortLength * q_f),
                                 edges);
            vec4 q_s = fx_straight(fx_src(q_puv));
            float q_l = fx_luma(fx_srgb(q_s.rgb));
            bool q_in = q_l * 100.0 >= sortLow && q_l * 100.0 <= sortHigh;
            bool q_better = sortOrder > 0.5 ? q_l < q_best_l
                                            : q_l > q_best_l;
            if (q_in && q_better) {
                q_best = q_s;
                q_best_l = q_l;
            }
        }
        q_c = mix(q_c, q_best, sortAmount * 0.01 * clamp(q_gate * 1.6, 0.0, 1.0));
    }
    // Per-block channel swap / invert / solid data blocks.
    vec2 q_cell = floor(q_px / max(vec2(blockWidth, blockHeight), vec2(1.0)));
    float q_ch = fx_hash(q_cell + vec2(q_bf * 1.3, seed + 61.0));
    if (q_ch * 100.0 < swapChance * q_gate) q_c.rgb = q_c.brg;
    if (fx_hash(q_cell + vec2(q_bf, seed + 67.0)) * 100.0
            < invertChance * q_gate) {
        q_c.rgb = fx_lin(vec3(1.0) - fx_srgb(q_c.rgb));
    }
    if (fx_hash(q_cell + vec2(q_bf * 0.7, seed + 71.0)) * 100.0
            < dataBlocks * q_gate) {
        vec3 q_data = vec3(fx_hash(q_cell + q_bf),
                           fx_hash(q_cell + q_bf + 5.0),
                           fx_hash(q_cell + q_bf + 9.0));
        q_c = vec4(fx_lin(q_data), max(q_c.a, 0.9));
    }
    return vec4(q_c.rgb, q_c.a);
}
"""},
        {"inputs": ["gfs"], "body": GLI_HELP + r"""
vec4 ze_effect_main(vec2 uv) {
    float q_gate = ze_gate();
    float q_bf = ze_block_frame();
    vec2 q_dir = vec2(sin(rgbAngle + AUREA_PI * 0.5),
                      -cos(rgbAngle + AUREA_PI * 0.5));
    float q_jit = mix(1.0, fx_hash(vec2(q_bf, seed + 83.0)) * 2.0 - 0.4,
                      rgbJitter * 0.01);
    float q_split = rgbSplit * q_gate * q_jit;
    vec2 q_cuv = (uv - 0.5) * (1.0 - channelScale * 0.01 * q_gate) + 0.5;
    vec4 q_r = textureLod(gfs, ze_edge(q_cuv + fx_uv(q_dir * q_split), edges), 0.0);
    vec4 q_g = textureLod(gfs, ze_edge(uv, edges), 0.0);
    vec4 q_b = textureLod(gfs, ze_edge(q_cuv - fx_uv(q_dir * q_split), edges), 0.0);
    vec3 q_rgb = vec3(q_r.r, q_g.g, q_b.b);
    float q_a = max(q_g.a, max(q_r.a, q_b.a) * 0.85);
    // Block-local RGB split on shifted blocks.
    vec2 q_px = fx_px(uv);
    vec2 q_cell = floor(q_px / max(vec2(blockWidth, blockHeight), vec2(1.0)));
    if (fx_hash(q_cell + vec2(q_bf, seed + 19.0)) * 100.0
            < blockDensity * q_gate && blockRgb > 0.5) {
        q_rgb.r = textureLod(gfs, ze_edge(uv + fx_uv(vec2(blockRgb * q_gate, 0.0)), edges), 0.0).r;
        q_rgb.b = textureLod(gfs, ze_edge(uv - fx_uv(vec2(blockRgb * q_gate, 0.0)), edges), 0.0).b;
    }
    vec3 q_srgb = fx_srgb(q_rgb);
    if (bitCrush > 0.5) {
        float q_levels = mix(255.0, 4.0, bitCrush * 0.01 * clamp(q_gate * 1.5, 0.0, 1.0));
        q_srgb = floor(q_srgb * q_levels + 0.5) / max(q_levels, 1.0);
    }
    if (fx_hash(vec2(q_bf, seed + 89.0)) * 100.0 < invertFlash * q_gate) {
        q_srgb = vec3(1.0) - q_srgb;
    }
    q_rgb = fx_lin(clamp(q_srgb, vec3(0.0), vec3(1.0)));
    if (scanlines > 0.5) {
        float q_line = fract(q_px.y * 0.5);
        q_rgb *= 1.0 - scanlines * 0.01 * 0.55
               * smoothstep(0.35, 0.5, abs(q_line - 0.5));
    }
    if (noiseAmount > 0.5) {
        vec2 q_cell2 = floor(q_px);
        float q_n = fx_hash(q_cell2 + vec2(q_bf * 13.0, seed));
        float q_n2 = fx_hash(q_cell2 * 0.37 + vec2(seed, q_bf * 7.0));
        q_rgb += (vec3(q_n, q_n2, q_n * 0.6 + q_n2 * 0.4) - 0.5)
               * noiseAmount * 0.01 * (0.3 + q_gate);
    }
    if (flicker > 0.5) {
        q_a *= 1.0 - flicker * 0.01 * q_gate
             * fx_hash(vec2(q_bf, seed + 97.0));
    }
    if (showGate > 0.5) {
        q_rgb = mix(q_rgb, vec3(q_gate, 1.0 - q_gate, 0.2), 0.55);
        q_a = 1.0;
    }
    return fx_out(vec4(max(q_rgb, vec3(0.0)), clamp(q_a, 0.0, 1.0)));
}
"""},
    ], 160))

# =====================================================================
# 6. Polytrace (Element Supply Co) - low-poly triangulation.
# Jittered-grid vertices, per-cell diagonal triangles with barycentric
# wireframe, centroid/vertex colour sampling from a blurred pass,
# adaptive subdivision in detailed areas, custom anchor points.
# =====================================================================
POLY_HELP = r"""
vec2 ze_vertex(vec2 q_corner, float q_cell, float q_t) {
    vec2 q_h = fx_hash2(q_corner + vec2(seed * 3.1, seed * 1.7));
    vec2 q_drift = vec2(fx_noise(q_corner * 0.35 + q_t),
                        fx_noise(q_corner * 0.35 + 47.0 - q_t)) - 0.5;
    vec2 q_off = (q_h - 0.5) * randomness * 0.01
               + q_drift * drift * 0.02;
    return (q_corner + 0.5 + q_off) * q_cell;
}
vec3 ze_bary(vec2 q_p, vec2 q_a, vec2 q_b, vec2 q_c) {
    vec2 q_v0 = q_b - q_a;
    vec2 q_v1 = q_c - q_a;
    vec2 q_v2 = q_p - q_a;
    float q_den = q_v0.x * q_v1.y - q_v1.x * q_v0.y;
    if (abs(q_den) < 0.001) return vec3(1.0, 0.0, 0.0);
    float q_u = (q_v2.x * q_v1.y - q_v1.x * q_v2.y) / q_den;
    float q_v = (q_v0.x * q_v2.y - q_v2.x * q_v0.y) / q_den;
    return vec3(1.0 - q_u - q_v, q_u, q_v);
}
void ze_tri(vec2 q_px, float q_cell, float q_t,
            out vec2 q_centroid, out vec3 q_bary,
            out vec2 q_va, out vec2 q_vb, out vec2 q_vc) {
    vec2 q_id = floor(q_px / q_cell);
    vec2 q_tl = ze_vertex(q_id, q_cell, q_t);
    vec2 q_tr = ze_vertex(q_id + vec2(1.0, 0.0), q_cell, q_t);
    vec2 q_bl = ze_vertex(q_id + vec2(0.0, 1.0), q_cell, q_t);
    vec2 q_br = ze_vertex(q_id + vec2(1.0, 1.0), q_cell, q_t);
    int q_diag = int(floor(diagonal + 0.5));
    bool q_flip = q_diag == 1 || (q_diag == 0
        && fx_hash(q_id + seed) > 0.5);
    vec2 q_a1 = q_tl; vec2 q_b1 = q_tr; vec2 q_c1 = q_flip ? q_br : q_bl;
    vec2 q_a2 = q_flip ? q_tl : q_tr; vec2 q_b2 = q_br; vec2 q_c2 = q_bl;
    if (q_flip) { q_a2 = q_tl; q_b2 = q_br; q_c2 = q_bl; }
    vec3 q_bar1 = ze_bary(q_px, q_a1, q_b1, q_c1);
    vec3 q_bar2 = ze_bary(q_px, q_a2, q_b2, q_c2);
    float q_in1 = min(q_bar1.x, min(q_bar1.y, q_bar1.z));
    float q_in2 = min(q_bar2.x, min(q_bar2.y, q_bar2.z));
    if (q_in1 >= q_in2) {
        q_va = q_a1; q_vb = q_b1; q_vc = q_c1; q_bary = q_bar1;
    } else {
        q_va = q_a2; q_vb = q_b2; q_vc = q_c2; q_bary = q_bar2;
    }
    q_centroid = (q_va + q_vb + q_vc) / 3.0;
}
"""
PLUGINS.append(plug(
    "esc-polytrace", "Polytrace", "Element Supply Co",
    "ElementSupply Stylize",
    "Traces the layer into a low-poly triangle mesh with jittered "
    "vertices, adaptive subdivision, facet shading, wireframe and "
    "vertex dots, custom anchor points and drifting geometry.",
    [
        F("cellSize", "Polygon Size (px)", 70, 8, 400),
        F("randomness", "Randomness (%)", 85, 0, 100),
        F("adaptive", "Detail Subdivision (%)", 55, 0, 100),
        E("diagonal", "Triangulation", ["Auto", "NW-SE", "NE-SW"], 0),
        F("drift", "Noise Drift (%)", 0, 0, 100),
        F("driftSpeed", "Drift Speed", 5, 0, 30),
        A("evolution", "Evolution", 0),
        E("fillMode", "Fill",
          ["Centroid Colour", "Vertex Gradient", "Mono", "Wire Only"], 0),
        C("fillColor", "Fill Colour", "#2B2F3A"),
        F("colorSoft", "Colour Smoothing (%)", 100, 0, 100),
        F("saturation", "Saturation (%)", 110, 0, 300),
        F("contrast", "Contrast (%)", 105, 0, 300),
        F("brightness", "Brightness (%)", 100, 0, 300),
        F("shading", "Facet Shading (%)", 35, 0, 100),
        F("relief", "Facet Relief", 2.0, 0, 12),
        A("lightAngle", "Light Direction", -135),
        F("facetVariation", "Facet Variation (%)", 20, 0, 100),
        F("wireOpacity", "Wireframe (%)", 0, 0, 100),
        F("wireWidth", "Wire Width (px)", 1.5, 0.25, 12),
        C("wireColor", "Wire Colour", "#FFFFFF"),
        B("wireFromFill", "Wire Uses Fill Colour", False),
        F("dotOpacity", "Vertex Dots (%)", 0, 0, 100),
        F("dotSize", "Dot Size (px)", 5, 1, 40),
        C("dotColor", "Dot Colour", "#FFFFFF"),
        B("respectAlpha", "Respect Layer Alpha", True),
        E("composite", "Composite",
          ["Replace", "Over Original", "Mesh Only"], 0),
        I("customCount", "Custom Points", 0, 0, 4),
        P("cp1", "Custom Point 1", [0.2, 0.35]),
        P("cp2", "Custom Point 2", [0.4, 0.3]),
        P("cp3", "Custom Point 3", [0.6, 0.35]),
        P("cp4", "Custom Point 4", [0.8, 0.3]),
        F("edgeSoftness", "Edge Softness (px)", 1.0, 0, 8),
        F("gradientMix", "Gradient Mix (%)", 65, 0, 100),
        F("heightFromLuma", "Height From Luma (%)", 60, 0, 100),
        E("background", "Background",
          ["Transparent", "Solid Colour", "Original"], 0),
        C("bgColor", "Background Colour", "#101216"),
        F("aspectStretch", "Cell Aspect (%)", 100, 25, 400),
        E("viewMode", "View", ["Render", "Wireframe Debug", "Facet IDs"], 0),
        I("seed", "Random Seed", 0, 0, 9999),
    ],
    [
        preset("Default"),
        preset("Large Shards", cellSize=170, randomness=95,
               facetVariation=35),
        preset("Fine Mesh", cellSize=28, adaptive=80, shading=20),
        preset("Wireframe Overlay", composite=1, wireOpacity=85,
               fillMode=3, cellSize=55),
        preset("Neon Mesh", fillMode=3, wireOpacity=100, wireWidth=2.5,
               wireColor="#35F0FF", dotOpacity=90, dotColor="#FF4FD8",
               background=1, bgColor="#05070F"),
        preset("Crystal Facets", shading=85, relief=6, saturation=140,
               facetVariation=45, lightAngle=-60),
        preset("Smooth Gradient Polys", fillMode=1, gradientMix=95,
               cellSize=110, shading=12),
        preset("Breathing Mesh", drift=55, driftSpeed=8, cellSize=80),
        preset("Uniform Grid", randomness=0, diagonal=1, cellSize=64,
               shading=15),
        preset("Glowing Edges On Art", composite=1, wireOpacity=70,
               wireFromFill=True, dotOpacity=50),
        preset("Mono Blueprint", fillMode=2, fillColor="#1D3A5F",
               wireOpacity=90, wireColor="#BFE3FF", background=1,
               bgColor="#0A1626"),
        preset("Adaptive Portrait", adaptive=95, cellSize=120,
               colorSoft=80),
        preset("Stretched Crystals", aspectStretch=240, cellSize=60,
               shading=60, relief=4),
        preset("Facet ID Map", viewMode=2, cellSize=80),
    ],
    [
        {"target": "ptb", "scale": 0.5, "body": r"""
vec4 aurea_main(vec2 uv) {
    float q_r = max(cellSize * 0.42 * colorSoft * 0.01, 1.0);
    return fx_blur_src(uv, q_r, 32);
}
"""},
        {"inputs": ["ptb"], "body": POLY_HELP + r"""
vec3 ze_sample(vec2 q_px) {
    vec4 q_c = fx_straight(textureLod(ptb, fx_uv(q_px), 0.0));
    return q_c.rgb;
}
vec4 ze_effect_main(vec2 uv) {
    vec2 q_dim = max(aurea.region.zw, vec2(1.0));
    vec2 q_px = fx_px(uv);
    q_px.x /= max(aspectStretch * 0.01, 0.05);
    float q_t = aurea.time.x * driftSpeed * 0.12 + evolution;
    float q_cell = max(cellSize, 4.0);
    // Adaptive subdivision: detailed cells split to half size.
    vec2 q_id = floor(q_px / q_cell);
    vec3 q_c0 = ze_sample((q_id + 0.5) * q_cell
                          * vec2(aspectStretch * 0.01, 1.0));
    vec3 q_c1 = ze_sample(q_px * vec2(aspectStretch * 0.01, 1.0));
    float q_var = length(q_c0 - q_c1);
    if (adaptive > 0.5 && q_var > mix(0.55, 0.06, adaptive * 0.01)) {
        q_cell *= 0.5;
    }
    vec2 q_centroid;
    vec3 q_bary;
    vec2 q_va;
    vec2 q_vb;
    vec2 q_vc;
    ze_tri(q_px, q_cell, q_t, q_centroid, q_bary, q_va, q_vb, q_vc);
    vec2 q_stretch = vec2(aspectStretch * 0.01, 1.0);
    // Custom anchor points pull the colour sample toward them.
    vec2 q_sample_px = q_centroid * q_stretch;
    vec2 q_cps[4];
    q_cps[0] = cp1 * q_dim;
    q_cps[1] = cp2 * q_dim;
    q_cps[2] = cp3 * q_dim;
    q_cps[3] = cp4 * q_dim;
    float q_cp_dot = 0.0;
    for (int q_k = 0; q_k < 4; ++q_k) {
        if (float(q_k) >= float(customCount)) break;
        float q_d = length(fx_px(uv) - q_cps[q_k]);
        float q_w = smoothstep(cellSize * 1.6, 0.0, q_d);
        q_sample_px = mix(q_sample_px, q_cps[q_k], q_w * 0.75);
        q_cp_dot = max(q_cp_dot, smoothstep(dotSize * 1.6, dotSize * 0.6, q_d));
    }
    vec3 q_centroid_col = ze_sample(q_sample_px);
    vec3 q_grad = ze_sample(q_va * q_stretch) * clamp(q_bary.x, 0.0, 1.0)
                + ze_sample(q_vb * q_stretch) * clamp(q_bary.y, 0.0, 1.0)
                + ze_sample(q_vc * q_stretch) * clamp(q_bary.z, 0.0, 1.0);
    int q_fill = int(floor(fillMode + 0.5));
    vec3 q_col = q_centroid_col;
    if (q_fill == 1) q_col = mix(q_centroid_col, q_grad, gradientMix * 0.01);
    else if (q_fill == 2) q_col = fx_lin(fillColor.rgb)
        * (0.35 + fx_luma(q_centroid_col) * 1.3);
    else if (q_fill == 3) q_col = fx_lin(fillColor.rgb) * 0.25;
    // Facet shading from vertex heights (luma + variation).
    float q_ha = fx_luma(ze_sample(q_va * q_stretch));
    float q_hb = fx_luma(ze_sample(q_vb * q_stretch));
    float q_hc = fx_luma(ze_sample(q_vc * q_stretch));
    float q_var_h = (fx_hash(floor(q_centroid / q_cell) + seed) - 0.5)
                  * facetVariation * 0.01;
    vec3 q_n = normalize(vec3((q_ha - q_hb) * relief
                            * heightFromLuma * 0.01 + q_var_h,
                              (q_ha - q_hc) * relief
                            * heightFromLuma * 0.01 - q_var_h, 1.0));
    vec3 q_l = normalize(vec3(sin(lightAngle), -cos(lightAngle), 0.8));
    q_col *= mix(1.0, 0.45 + max(dot(q_n, q_l), 0.0) * 1.05,
                 shading * 0.01);
    q_col *= brightness * 0.01;
    q_col = (q_col - vec3(0.18)) * (contrast * 0.01) + vec3(0.18);
    q_col = ze_sat(max(q_col, vec3(0.0)), saturation * 0.01);
    // Wireframe from barycentric edge distance.
    float q_edge_d = min(q_bary.x, min(q_bary.y, q_bary.z)) * q_cell;
    float q_wire = smoothstep(wireWidth + edgeSoftness,
                              max(wireWidth - edgeSoftness, 0.0), q_edge_d)
                 * wireOpacity * 0.01;
    vec3 q_wire_col = wireFromFill > 0.5
        ? ze_sat(q_centroid_col * 1.7, 1.5) : fx_lin(wireColor.rgb);
    q_col = mix(q_col, q_wire_col, clamp(q_wire, 0.0, 1.0));
    // Vertex dots.
    float q_dot_d = min(length(q_px - q_va),
                    min(length(q_px - q_vb), length(q_px - q_vc)));
    float q_dot = max(smoothstep(dotSize + edgeSoftness,
                                 max(dotSize - edgeSoftness, 0.0), q_dot_d),
                      q_cp_dot) * dotOpacity * 0.01;
    q_col = mix(q_col, fx_lin(dotColor.rgb), clamp(q_dot, 0.0, 1.0));
    vec4 q_src = fx_straight(fx_src(uv));
    float q_alpha = respectAlpha > 0.5
        ? fx_straight(textureLod(ptb, fx_uv(q_sample_px), 0.0)).a : 1.0;
    q_alpha = max(q_alpha, max(q_wire, q_dot));
    int q_comp = int(floor(composite + 0.5));
    vec3 q_out = q_col;
    float q_a = q_alpha;
    if (q_comp == 1) {
        float q_k = clamp(q_alpha, 0.0, 1.0);
        q_out = mix(q_src.rgb, q_col, q_k * 0.92);
        q_a = max(q_src.a, q_k);
    } else if (q_comp == 2) {
        q_a = clamp(max(q_wire, q_dot), 0.0, 1.0);
    }
    int q_bg = int(floor(background + 0.5));
    if (q_bg == 1 && q_comp == 0) {
        q_out = mix(fx_lin(bgColor.rgb), q_out, clamp(q_a, 0.0, 1.0));
        q_a = 1.0;
    } else if (q_bg == 2 && q_comp == 0) {
        q_out = mix(q_src.rgb, q_out, clamp(q_a, 0.0, 1.0));
        q_a = max(q_src.a, q_a);
    }
    int q_view = int(floor(viewMode + 0.5));
    if (q_view == 1) {
        q_out = vec3(clamp(q_wire + q_dot, 0.0, 1.0));
        q_a = 1.0;
    } else if (q_view == 2) {
        vec2 q_fid = floor(q_centroid / q_cell);
        q_out = fx_lin(vec3(fx_hash(q_fid + seed),
                            fx_hash(q_fid + seed + 7.0),
                            fx_hash(q_fid + seed + 13.0)));
        q_a = 1.0;
    }
    return fx_out(vec4(max(q_out, vec3(0.0)), clamp(q_a, 0.0, 1.0)));
}
"""},
    ], 64))


def main():
    wanted = sys.argv[1:]
    plugins = [p for p in PLUGINS if not wanted or p["slug"] in wanted]
    assert plugins, wanted
    write_plugins(plugins)


if __name__ == "__main__":
    main()
