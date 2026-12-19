#!/usr/bin/env python3
"""Shared helpers for Batch 2d (Other_B) generators: param builders, common
pro-finish section, preset/plug plumbing and the plugin writer.
Effect definitions live in ob_part_a.py / ob_part_b.py / ob_part_c.py;
other_b.py aggregates and writes them. Research: docs/research/other_b.md.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SHARED = (ROOT / "tools" / "shared.glsl").read_text(encoding="utf-8")


def F(i, label, d, lo, hi):
    return {"id": i, "type": "float", "label": label, "default": d, "min": lo, "max": hi}


def I(i, label, d, lo, hi):
    return {"id": i, "type": "int", "label": label, "default": d, "min": lo, "max": hi}


def B(i, label, d=False):
    return {"id": i, "type": "bool", "label": label, "default": d}


def E(i, label, options, d=0):
    return {"id": i, "type": "enum", "label": label, "options": options, "default": d}


def C(i, label, d):
    return {"id": i, "type": "color", "label": label, "default": d}


def P(i, label, d):
    return {"id": i, "type": "point", "label": label, "default": d}


def A(i, label, d=0):
    return {"id": i, "type": "angle", "label": label, "default": d, "min": -360, "max": 360}


BLEND_OPTS = ["Normal", "Add", "Screen", "Overlay", "Soft Light", "Lighten", "Multiply"]
QUALITY_OPTS = ["Fast (16 taps)", "Medium (32 taps)", "High (48 taps)", "Ultra (64 taps)"]
EDGE_OPTS = ["Transparent", "Extend Edge Pixels", "Wrap Around", "Mirror"]

# Common pro section appended to every effect (20 params, neutral defaults).
COMMON_PARAMS = [
    F("gradeBrightness", "Grade: Brightness (%)", 100, 0, 300),
    F("gradeContrast", "Grade: Contrast (%)", 100, 0, 300),
    F("gradeSaturation", "Grade: Saturation (%)", 100, 0, 300),
    A("gradeHue", "Grade: Hue Shift"),
    F("gradeGamma", "Grade: Gamma", 1.0, 0.2, 3),
    F("gradeTemperature", "Grade: Temperature (%)", 0, -100, 100),
    F("gradeTint", "Grade: Tint G-M (%)", 0, -100, 100),
    F("bloomAmount", "Finish Bloom (%)", 0, 0, 300),
    F("bloomRadius", "Finish Bloom Radius (px)", 36, 0, 300),
    F("bloomThreshold", "Finish Bloom Threshold (%)", 60, 0, 100),
    F("grainAmount", "Film Grain (%)", 0, 0, 100),
    F("grainSize", "Grain Size (px)", 1.5, 0.5, 8),
    B("grainAnimated", "Animated Grain", True),
    F("vignetteAmount", "Vignette (%)", 0, 0, 100),
    F("vignetteRadius", "Vignette Radius (%)", 68, 5, 150),
    F("vignetteSoftness", "Vignette Softness (%)", 45, 0, 100),
    F("pulseAmount", "Pulse Animation (%)", 0, 0, 100),
    F("pulseSpeed", "Pulse Speed (Hz)", 0.5, 0, 10),
    E("masterBlendMode", "Master Blend Mode", BLEND_OPTS, 0),
    F("masterMix", "Master Mix With Original (%)", 100, 0, 100),
]

OWN_COMMON = r"""
float ob_blend_mode(float q_m) {
    int q_i = int(floor(q_m + 0.5));
    if (q_i == 1) return 1.0;
    if (q_i == 2) return 3.0;
    if (q_i == 3) return 4.0;
    if (q_i == 4) return 5.0;
    if (q_i == 5) return 8.0;
    if (q_i == 6) return 2.0;
    return 0.0;
}
vec3 ob_sat(vec3 q_c, float q_amt) {
    float q_l = fx_luma(q_c);
    return max(mix(vec3(q_l), q_c, q_amt), vec3(0.0));
}
vec3 ob_hue(vec3 q_c, float q_ang) {
    vec3 q_hsv = fx_rgb2hsv(max(q_c, vec3(0.0)));
    q_hsv.x = fract(q_hsv.x + q_ang / 6.2831853);
    return fx_hsv2rgb(q_hsv);
}
int ob_taps(float q_quality) {
    int q_i = int(floor(q_quality + 0.5));
    if (q_i == 0) return 16;
    if (q_i == 1) return 32;
    if (q_i == 2) return 48;
    return 64;
}
vec2 ob_edge_uv(vec2 q_uv, float q_mode) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 1) return clamp(q_uv, vec2(0.001), vec2(0.999));
    if (q_m == 2) return fract(q_uv);
    if (q_m == 3) {
        vec2 q_w = mod(q_uv, vec2(2.0));
        return mix(q_w, vec2(2.0) - q_w, step(vec2(1.0), q_w));
    }
    return q_uv;
}
float ob_inside(vec2 q_uv) {
    return step(0.0, q_uv.x) * step(q_uv.x, 1.0)
         * step(0.0, q_uv.y) * step(q_uv.y, 1.0);
}
float ob_bayer2(vec2 q_a) {
    q_a = floor(q_a);
    return fract(dot(q_a, vec2(0.5, q_a.y * 0.75)));
}
float ob_bayer4(vec2 q_a) { return ob_bayer2(q_a * 0.5) * 0.25 + ob_bayer2(q_a); }
float ob_bayer8(vec2 q_a) { return ob_bayer4(q_a * 0.5) * 0.25 + ob_bayer2(q_a); }
float ob_reflect(float q_x, float q_lo, float q_hi) {
    float q_w = max(q_hi - q_lo, 0.001);
    float q_t = mod(q_x - q_lo, q_w * 2.0);
    return q_lo + mix(q_t, q_w * 2.0 - q_t, step(q_w, q_t));
}
"""

OWN_FINISH = r"""
vec4 ob_finish(vec4 q_eff, vec2 q_uv) {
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
    q_c.rgb = ob_sat(q_c.rgb, gradeSaturation * 0.01);
    if (abs(gradeHue) > 0.001) q_c.rgb = ob_hue(q_c.rgb, gradeHue);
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
                              ob_blend_mode(masterBlendMode));
    vec3 q_col = mix(q_base.rgb, q_blended, q_mix);
    float q_a = mix(q_src.a, q_c.a, q_mix);
    if (masterBlendMode > 0.5) q_a = max(q_src.a, q_c.a * q_mix);
    return fx_out(vec4(max(q_col, vec3(0.0)), clamp(q_a, 0.0, 1.0)));
}
vec4 aurea_main(vec2 uv) { return ob_finish(ob_effect_main(uv), uv); }
"""


def preset(name, **kw):
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return {"id": slug, "name": name, "set": kw}


def plug(slug, name, vendor_slug, vendor_disp, category, summary,
         params, presets, passes, margin, uses=None):
    v3_params, v3_glsl, v3_looks, v3_original_ids = v3_for(slug)
    all_params = params + v3_params + [dict(q) for q in COMMON_PARAMS]
    # Enrich non-Default presets with rotating V3 section looks (toggles on),
    # without overriding keys the preset already sets.
    for idx, pr in enumerate(presets):
        if idx == 0 or not v3_looks:
            continue
        for k, v in v3_looks[(idx - 1) % len(v3_looks)].items():
            pr["set"].setdefault(k, v)
    # App rejects a preset with an empty "set": the Default preset must
    # list every param default explicitly (skip curve/gradient/layerImage).
    defaults = {q["id"]: q["default"] for q in all_params
                if q["type"] not in ("curve", "gradient", "layerImage")
                and "default" in q}
    for pr in presets:
        if not pr["set"]:
            pr["set"] = dict(defaults)
    return dict(slug=slug, name=name, vendor_slug=vendor_slug,
                vendor_disp=vendor_disp, category=category, summary=summary,
                params=all_params, v3_glsl=v3_glsl,
                v3_original_ids=v3_original_ids,
                original_count=len(params),
                presets=presets, passes=passes, margin=margin, uses=uses)


# ---- writer --------------------------------------------------------------
def descriptions(p):
    en = (f"{p['summary']} Independent counterpart of the "
          f"{p['vendor_disp']} tool \"{p['name']}\" for AUREA, written "
          f"from scratch. Not affiliated with or endorsed by "
          f"{p['vendor_disp']}.")
    pt = (f"{p['summary']} Equivalente independente da ferramenta "
          f"\"{p['name']}\" da {p['vendor_disp']} para o AUREA, escrito "
          f"do zero. Sem vinculo com a {p['vendor_disp']}.")
    assert len(en) <= 512, (p["slug"], len(en))
    assert len(pt) <= 512, (p["slug"], len(pt))
    return {"en": en, "pt-BR": pt}


def validate_local(p):
    cap = 220 if p["slug"] in ("lockdown", "newton",
                                "superluminal-stardust") else 160
    assert 90 <= len(p["params"]) <= cap, (p["slug"], len(p["params"]))
    assert len(p["presets"]) == 14, (p["slug"], len(p["presets"]))
    assert len(p["category"]) <= 32, p["category"]
    ids = [q["id"] for q in p["params"]]
    assert len(set(ids)) == len(ids), p["slug"]
    by_id = {q["id"]: q for q in p["params"]}
    bodies = "\n".join(body for _, body in p["passes"]) + OWN_FINISH + p.get("v3_glsl", "")
    for q in p["params"]:
        if "visible_if" in q:
            gate = by_id[q["visible_if"]["param"]]
            assert gate["type"] == "bool", (p["slug"], q["id"])
        assert len(q["label"]) <= 48, q
        assert len(q["id"]) <= 32, q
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


def write_plugins(PLUGINS):
    targets = ["fxa", "fxb"]
    for p in PLUGINS:
        validate_local(p)
        folder = ROOT / "plugins" / p["slug"]
        folder.mkdir(parents=True, exist_ok=True)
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
            body = OWN_COMMON.rstrip() + "\n" + body.strip()
            if i == n - 1:
                assert body.count("vec4 aurea_main(vec2 uv)") == 1, p["slug"]
                body = body.replace("vec4 aurea_main(vec2 uv)",
                                    "vec4 ob_effect_main(vec2 uv)")
                finish = OWN_FINISH.replace("    float q_mix =",
                                        p.get("v3_glsl", "") + "\n    float q_mix =", 1)
                body = body.rstrip() + "\n" + finish
            text = (f"// {p['name']} - {shader}\n"
                    f"// Generated by tools/batches/other_b.py; "
                    f"edit that generator, not this file.\n"
                    + SHARED.rstrip() + "\n" + body.strip() + "\n")
            (folder / shader).write_text(text, encoding="utf-8")
        manifest = {
            "aureaPlugin": 3.1,
            "id": f"community.{p['vendor_slug']}.{p['slug']}",
            "version": "3.0.0",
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




# ===========================================================================
# V3 pass (2026-12-19): complete original control sets first (research:
# docs/research/other_b.md V3 section), then functional extensions.
# Totals 90-160, Lockdown/Newton/Stardust up to 220. Every section is gated
# by a visible_if toggle; the toggle also enables the section in GLSL, so
# hidden sections cost nothing. Section GLSL runs inside ob_finish on the
# straight-alpha result (q_c), with q_uv / q_base (source) / q_src available;
# displacement-style controls resample ob_effect_main at offset uvs.
# Param spec shorthand: "id|Label|kind|default|extra"
#   f/i: extra "min,max"   e: extra "Opt A;Opt B;..." (default = index)
#   b: default 0/1         c: default "#RRGGBB"   p: default "x,y"
#   a: angle degrees       l: layerImage (no default)
# ===========================================================================

def _v3_param(spec, gate):
    parts = spec.split("|")
    pid, label, kind = parts[0], parts[1], parts[2]
    d = parts[3] if len(parts) > 3 else ""
    extra = parts[4] if len(parts) > 4 else ""
    if kind == "f":
        lo, hi = extra.split(",")
        q = F(pid, label, float(d), float(lo), float(hi))
    elif kind == "i":
        lo, hi = extra.split(",")
        q = I(pid, label, int(d), int(lo), int(hi))
    elif kind == "b":
        q = B(pid, label, d == "1")
    elif kind == "e":
        q = E(pid, label, extra.split(";"), int(d))
    elif kind == "c":
        q = C(pid, label, d)
    elif kind == "p":
        x, y = d.split(",")
        q = P(pid, label, [float(x), float(y)])
    elif kind == "a":
        q = A(pid, label, float(d))
    elif kind == "l":
        q = {"id": pid, "type": "layerImage", "label": label}
    else:
        raise ValueError(spec)
    if gate:
        q["visible_if"] = {"param": gate, "equals": True}
    return q


def _v3_section(toggle, label, default_on, specs, glsl):
    """One gated section: toggle param + gated params + gated GLSL block."""
    params = [B(toggle, label, default_on)]
    params += [_v3_param(s, toggle) for s in specs]
    block = "    if (%s > 0.5) {\n%s\n    }\n" % (toggle, glsl.strip("\n"))
    return params, block


def _ext_sections(names=None):
    """Shared functional extension sections (finishing, after originals)."""
    secs = []
    secs.append(_v3_section(
        "v3ShowColor", "Ext Color: Show Section", False, [
            "v3BlackPoint|Ext Color: Black Point|f|0|-0.5,0.5",
            "v3WhitePoint|Ext Color: White Point|f|1|0.5,2",
            "v3LiftR|Ext Color: Lift Red|f|0|-0.5,0.5",
            "v3LiftG|Ext Color: Lift Green|f|0|-0.5,0.5",
            "v3LiftB|Ext Color: Lift Blue|f|0|-0.5,0.5",
            "v3GainR|Ext Color: Gain Red|f|1|0,4",
            "v3GainG|Ext Color: Gain Green|f|1|0,4",
            "v3GainB|Ext Color: Gain Blue|f|1|0,4",
            "v3GammaR|Ext Color: Gamma Red|f|1|0.1,4",
            "v3GammaG|Ext Color: Gamma Green|f|1|0.1,4",
            "v3GammaB|Ext Color: Gamma Blue|f|1|0.1,4",
            "v3Vibrance|Ext Color: Vibrance (%)|f|0|-100,200",
            "v3ShadowTint|Ext Color: Shadow Tint|c|#1A2A4A",
            "v3ShadowTintAmt|Ext Color: Shadow Tint Amt (%)|f|0|0,100",
            "v3HighTint|Ext Color: Highlight Tint|c|#FFF2D9",
            "v3HighTintAmt|Ext Color: Highlight Tint Amt (%)|f|0|0,100",
            "v3SoftClip|Ext Color: Soft Clip Knee|f|0|0,1",
        ], r"""
        q_c.rgb = (q_c.rgb - v3BlackPoint) / max(v3WhitePoint - v3BlackPoint, 0.01);
        q_c.rgb = pow(max(q_c.rgb, vec3(0.0)), vec3(1.0/max(v3GammaR,0.05),
                      1.0/max(v3GammaG,0.05), 1.0/max(v3GammaB,0.05)));
        q_c.rgb = q_c.rgb * vec3(v3GainR, v3GainG, v3GainB)
                + vec3(v3LiftR, v3LiftG, v3LiftB);
        float q_l0 = fx_luma(max(q_c.rgb, vec3(0.0)));
        float q_sat0 = max(q_c.r, max(q_c.g, q_c.b)) - min(q_c.r, min(q_c.g, q_c.b));
        q_c.rgb = ob_sat(q_c.rgb, 1.0 + (v3Vibrance/100.0) * (1.0 - clamp(q_sat0,0.0,1.0)));
        q_c.rgb = mix(q_c.rgb, v3ShadowTint.rgb * max(q_l0,0.05),
                      pow(clamp(1.0-q_l0,0.0,1.0),2.0) * v3ShadowTintAmt/100.0);
        q_c.rgb = mix(q_c.rgb, v3HighTint.rgb * max(q_l0,0.05),
                      pow(clamp(q_l0,0.0,1.0),2.0) * v3HighTintAmt/100.0);
        if (v3SoftClip > 0.001) {
            float q_k = 1.0 - v3SoftClip * 0.5;
            q_c.rgb = mix(q_c.rgb, q_k + (q_c.rgb-q_k)/(1.0+max(q_c.rgb-q_k,vec3(0.0))),
                          step(vec3(q_k), q_c.rgb));
        }
        q_c.rgb = max(q_c.rgb, vec3(0.0));"""))
    secs.append(_v3_section(
        "v3ShowDetail", "Ext Detail: Show Section", False, [
            "v3Sharpen|Ext Detail: Sharpen (%)|f|0|0,300",
            "v3SharpenRadius|Ext Detail: Sharpen Radius (px)|f|1.5|0.25,16",
            "v3Clarity|Ext Detail: Clarity (%)|f|0|-100,200",
            "v3Texture|Ext Detail: Texture (%)|f|0|-100,200",
            "v3EdgeDarken|Ext Detail: Edge Darken (%)|f|0|0,100",
            "v3EdgeLighten|Ext Detail: Edge Lighten (%)|f|0|0,100",
            "v3ChromaFringe|Ext Detail: Chromatic Fringe (px)|f|0|0,32",
            "v3Halation|Ext Glow: Halation (%)|f|0|0,200",
            "v3GlowTint|Ext Glow: Tint|c|#FFFFFF",
            "v3GlowAmt2|Ext Glow: Amount (%)|f|0|0,300",
            "v3GlowThr2|Ext Glow: Threshold|f|0.7|0,2",
            "v3GlowRadius2|Ext Glow: Radius (px)|f|24|1,256",
        ], r"""
        if (v3Sharpen > 0.01 || abs(v3Clarity) > 0.01 || abs(v3Texture) > 0.01
            || v3EdgeDarken > 0.01 || v3EdgeLighten > 0.01) {
            vec2 q_e = fx_uv(vec2(max(v3SharpenRadius, 0.25)));
            float q_hp = fx_luma(q_base.rgb) - 0.25 * (
                fx_luma(fx_straight(fx_src(q_uv+vec2(q_e.x,0.0))).rgb)
              + fx_luma(fx_straight(fx_src(q_uv-vec2(q_e.x,0.0))).rgb)
              + fx_luma(fx_straight(fx_src(q_uv+vec2(0.0,q_e.y))).rgb)
              + fx_luma(fx_straight(fx_src(q_uv-vec2(0.0,q_e.y))).rgb));
            q_c.rgb += q_hp * (v3Sharpen/100.0 + v3Texture/200.0);
            q_c.rgb += sign(q_hp) * sqrt(abs(q_hp)) * (v3Clarity/200.0) * 0.25;
            float q_edge = clamp(abs(q_hp) * 4.0, 0.0, 1.0);
            q_c.rgb *= 1.0 - q_edge * v3EdgeDarken/100.0 * 0.6;
            q_c.rgb += q_edge * v3EdgeLighten/100.0 * 0.35;
        }
        if (v3GlowAmt2 > 0.01 || v3Halation > 0.01) {
            vec3 q_glow = vec3(0.0);
            for (int q_i = 0; q_i < 8; ++q_i) {
                float q_ang = float(q_i) * 0.78539816;
                vec2 q_off = fx_uv(vec2(cos(q_ang), sin(q_ang)) * v3GlowRadius2 * 0.5);
                q_glow += max(fx_straight(fx_src(q_uv + q_off)).rgb - v3GlowThr2, vec3(0.0));
            }
            q_glow /= 8.0;
            q_c.rgb += q_glow * v3GlowTint.rgb * (v3GlowAmt2/100.0);
            q_c.rgb += q_glow * vec3(1.0, 0.25, 0.08) * (v3Halation/100.0);
        }
        if (v3ChromaFringe > 0.01) {
            vec2 q_dir = q_uv - 0.5;
            vec2 q_off = fx_uv(vec2(v3ChromaFringe)) * sign(q_dir + vec2(0.0001))
                       * length(q_dir) * 2.0;
            float q_k = clamp(v3ChromaFringe / 32.0, 0.0, 1.0);
            q_c.r = mix(q_c.r, fx_straight(fx_src(q_uv + q_off)).r, q_k);
            q_c.b = mix(q_c.b, fx_straight(fx_src(q_uv - q_off)).b, q_k);
        }
        q_c.rgb = max(q_c.rgb, vec3(0.0));"""))
    secs.append(_v3_section(
        "v3ShowTransform", "Ext Transform: Show Section", False, [
            "v3Offset|Ext Transform: Offset|p|0.5,0.5",
            "v3Scale|Ext Transform: Scale (%)|f|100|10,400",
            "v3ScaleY|Ext Transform: Scale Y (%)|f|100|10,400",
            "v3Rotation|Ext Transform: Rotation|a|0",
            "v3Flip|Ext Transform: Flip|e|0|None;Horizontal;Vertical;Both",
            "v3Tile|Ext Transform: Tile|e|0|None;Wrap;Mirror;Clamp",
            "v3Kaleido|Ext Transform: Kaleidoscope|i|0|0,16",
            "v3KaleidoAngle|Ext Transform: Kaleido Angle|a|0",
            "v3Polar|Ext Transform: Polar Warp (%)|f|0|0,100",
            "v3Swirl|Ext Transform: Swirl|a|0",
            "v3SwirlRadius|Ext Transform: Swirl Radius (%)|f|60|5,150",
            "v3Lens|Ext Transform: Lens Distort (%)|f|0|-100,100",
        ], r"""
        vec2 q_p = q_uv - 0.5;
        float q_r = length(q_p) * 1.4142;
        if (abs(v3Swirl) > 0.001)
            q_p = fx_rot(q_p, v3Swirl * exp(-q_r*q_r / max(v3SwirlRadius/100.0,0.05)));
        if (abs(v3Lens) > 0.01) q_p *= 1.0 + (v3Lens/100.0) * q_r * q_r * 0.5;
        if (v3Polar > 0.01) {
            vec2 q_pol = vec2(atan(q_p.y, q_p.x) / 6.2831853 + 0.5, q_r * 0.7071);
            q_p = mix(q_p, q_pol - 0.5, v3Polar/100.0);
        }
        if (v3Kaleido > 1) {
            float q_seg = 6.2831853 / float(v3Kaleido);
            float q_ang = atan(q_p.y, q_p.x) + v3KaleidoAngle;
            q_ang = abs(mod(q_ang, q_seg) - q_seg * 0.5);
            q_p = vec2(cos(q_ang), sin(q_ang)) * length(q_p);
        } else if (abs(v3KaleidoAngle) > 0.001) {
            q_p = fx_rot(q_p, v3KaleidoAngle * 0.1);
        }
        q_p = fx_rot(q_p, v3Rotation);
        q_p /= vec2(max(v3Scale,1.0)/100.0, max(v3ScaleY,1.0)/100.0);
        int q_fl = int(floor(v3Flip + 0.5));
        if (q_fl == 1 || q_fl == 3) q_p.x = -q_p.x;
        if (q_fl == 2 || q_fl == 3) q_p.y = -q_p.y;
        vec2 q_suv = q_p + v3Offset;
        int q_ti = int(floor(v3Tile + 0.5));
        if (q_ti == 1) q_suv = fract(q_suv);
        else if (q_ti == 2) { vec2 q_w = mod(q_suv, vec2(2.0));
            q_suv = mix(q_w, vec2(2.0)-q_w, step(vec2(1.0), q_w)); }
        else if (q_ti == 3) q_suv = clamp(q_suv, vec2(0.001), vec2(0.999));
        q_c = fx_straight(ob_effect_main(q_suv));"""))
    secs.append(_v3_section(
        "v3ShowMask", "Ext Masking: Show Section", False, [
            "v3Matte|Ext Masking: Matte Layer|l",
            "v3MatteUse|Ext Masking: Matte Use|e|0|Luminance;Alpha;Red;Green;Blue",
            "v3MatteInvert|Ext Masking: Invert Matte|b|0",
            "v3MatteOpacity|Ext Masking: Matte Opacity (%)|f|100|0,100",
            "v3MatteFeather|Ext Masking: Matte Feather (px)|f|0|0,100",
            "v3MatteChoke|Ext Masking: Matte Choke (px)|f|0|-50,50",
            "v3CombineMasks|Ext Masking: Combine|e|0|Normal;Intersect;Outside;Difference",
            "v3Background|Ext Masking: Background Layer|l",
            "v3BgBrightness|Ext Masking: Bg Brightness (%)|f|100|0,400",
            "v3BgOpacity|Ext Masking: Bg Opacity (%)|f|100|0,100",
            "v3BgBlend|Ext Masking: Bg Blend|e|0|Under Result;Over Result;Screen;Add",
            "v3BgBlur|Ext Masking: Bg Blur (px)|f|0|0,64",
        ], r"""
        if (v3Background_connected) {
            vec4 q_bg = fx_straight(textureLod(v3Background, q_uv, 0.0));
            if (v3BgBlur > 0.5) {
                vec2 q_e = fx_uv(vec2(v3BgBlur));
                q_bg.rgb = 0.25 * (fx_straight(textureLod(v3Background, q_uv+vec2(q_e.x,0.0),0.0)).rgb
                    + fx_straight(textureLod(v3Background, q_uv-vec2(q_e.x,0.0),0.0)).rgb
                    + fx_straight(textureLod(v3Background, q_uv+vec2(0.0,q_e.y),0.0)).rgb
                    + fx_straight(textureLod(v3Background, q_uv-vec2(0.0,q_e.y),0.0)).rgb);
            }
            q_bg.rgb *= v3BgBrightness / 100.0;
            float q_bk = clamp(q_bg.a, 0.0, 1.0) * v3BgOpacity / 100.0;
            int q_bm = int(floor(v3BgBlend + 0.5));
            if (q_bm == 0) { q_c.rgb = mix(q_bg.rgb, q_c.rgb, clamp(q_c.a,0.0,1.0));
                             q_c.a = max(q_c.a, q_bk); }
            else if (q_bm == 1) { q_c.rgb = mix(q_c.rgb, q_bg.rgb, q_bk);
                                  q_c.a = max(q_c.a, q_bk); }
            else if (q_bm == 2) q_c.rgb = 1.0 - (1.0-clamp(q_c.rgb,0.0,1.0))
                                          * (1.0-clamp(q_bg.rgb,0.0,1.0)*q_bk);
            else q_c.rgb += q_bg.rgb * q_bk;
        }
        if (v3Matte_connected) {
            vec4 q_m = textureLod(v3Matte, q_uv, 0.0);
            int q_mu = int(floor(v3MatteUse + 0.5));
            float q_mv = q_mu==0 ? fx_luma(q_m.rgb) : q_mu==1 ? q_m.a
                       : q_mu==2 ? q_m.r : q_mu==3 ? q_m.g : q_m.b;
            if (v3MatteFeather > 0.01 || abs(v3MatteChoke) > 0.01) {
                vec2 q_e = fx_uv(vec2(max(max(v3MatteFeather, abs(v3MatteChoke)), 0.5)));
                float q_avg = 0.25 * (textureLod(v3Matte, q_uv+vec2(q_e.x,0.0),0.0).a
                    + textureLod(v3Matte, q_uv-vec2(q_e.x,0.0),0.0).a
                    + textureLod(v3Matte, q_uv+vec2(0.0,q_e.y),0.0).a
                    + textureLod(v3Matte, q_uv-vec2(0.0,q_e.y),0.0).a);
                q_mv = mix(q_mv, q_avg, clamp(v3MatteFeather/100.0, 0.0, 1.0));
                q_mv = clamp(q_mv + v3MatteChoke/100.0, 0.0, 1.0);
            }
            if (v3MatteInvert > 0.5) q_mv = 1.0 - q_mv;
            int q_cm = int(floor(v3CombineMasks + 0.5));
            float q_gate = q_cm==0 ? q_mv : q_cm==1 ? q_mv*q_mv
                         : q_cm==2 ? 1.0-q_mv : abs(q_mv-0.5)*2.0;
            float q_k = clamp(q_gate, 0.0, 1.0) * v3MatteOpacity / 100.0;
            q_c.rgb = mix(q_base.rgb, q_c.rgb, q_k);
            q_c.a = mix(q_src.a, q_c.a, q_k);
        }"""))
    secs.append(_v3_section(
        "v3ShowAnim", "Ext Animation: Show Section", False, [
            "v3Flicker|Ext Anim: Flicker (%)|f|0|0,100",
            "v3FlickerSpeed|Ext Anim: Flicker Speed (Hz)|f|8|0.1,60",
            "v3HueCycle|Ext Anim: Hue Cycle (deg/s)|f|0|-360,360",
            "v3WigglePos|Ext Anim: Wiggle Position (px)|f|0|0,128",
            "v3WiggleRot|Ext Anim: Wiggle Rotation|a|0",
            "v3WiggleScale|Ext Anim: Wiggle Scale (%)|f|0|0,100",
            "v3WiggleSpeed|Ext Anim: Wiggle Speed (Hz)|f|1|0,10",
            "v3AnimSeed|Ext Anim: Seed|i|1|0,9999",
            "v3Strobe|Ext Anim: Strobe (%)|f|0|0,100",
            "v3StrobeRate|Ext Anim: Strobe Rate (Hz)|f|6|0.1,30",
        ], r"""
        float q_t = aurea.time.x;
        if (v3WigglePos > 0.01 || abs(v3WiggleRot) > 0.001 || v3WiggleScale > 0.01) {
            vec2 q_n = vec2(fx_noise(vec2(q_t*v3WiggleSpeed, float(v3AnimSeed))),
                            fx_noise(vec2(float(v3AnimSeed)+31.0, q_t*v3WiggleSpeed))) - 0.5;
            vec2 q_p = q_uv - 0.5;
            q_p = fx_rot(q_p, v3WiggleRot * q_n.x * 2.0);
            q_p /= 1.0 + (v3WiggleScale/100.0) * q_n.y;
            q_c = fx_straight(ob_effect_main(q_p + 0.5
                 + fx_uv(q_n * v3WigglePos * 2.0)));
        }
        if (abs(v3HueCycle) > 0.01)
            q_c.rgb = ob_hue(q_c.rgb, radians(v3HueCycle) * q_t);
        if (v3Flicker > 0.01) {
            float q_f = fx_hash(vec2(floor(q_t * v3FlickerSpeed), float(v3AnimSeed)));
            q_c.rgb *= 1.0 + (q_f - 0.5) * 2.0 * v3Flicker / 100.0;
        }
        if (v3Strobe > 0.01) {
            float q_s = step(0.5, fract(q_t * v3StrobeRate));
            q_c.rgb *= 1.0 - q_s * v3Strobe / 100.0;
            q_c.a *= 1.0 - q_s * v3Strobe / 200.0;
        }
        q_c.rgb = max(q_c.rgb, vec3(0.0));"""))
    secs.append(_v3_section(
        "v3ShowAlpha", "Ext Alpha: Show Section", False, [
            "v3AlphaGain|Ext Alpha: Gain|f|1|0,4",
            "v3AlphaGamma|Ext Alpha: Gamma|f|1|0.1,4",
            "v3AlphaChoke|Ext Alpha: Choke (px)|f|0|-32,32",
            "v3AlphaThreshold|Ext Alpha: Threshold (%)|f|0|0,100",
            "v3AlphaSoftness|Ext Alpha: Threshold Soft (%)|f|10|0,100",
            "v3PremultFix|Ext Alpha: Premult Fix (%)|f|0|0,100",
            "v3Opacity2|Ext Alpha: Opacity (%)|f|100|0,100",
            "v3BlendMode2|Ext Alpha: Blend Mode|e|0|Normal;Add;Multiply;Screen;Overlay;Soft Light;Hard Light;Darken;Lighten;Difference",
            "v3Mix2|Ext Alpha: Mix With Source (%)|f|100|0,100",
        ], r"""
        q_c.a = pow(clamp(q_c.a * v3AlphaGain, 0.0, 1.0), 1.0/max(v3AlphaGamma,0.05));
        if (abs(v3AlphaChoke) > 0.01) {
            vec2 q_e = fx_uv(vec2(abs(v3AlphaChoke)));
            float q_na = 0.25 * (fx_src(q_uv+vec2(q_e.x,0.0)).a
                + fx_src(q_uv-vec2(q_e.x,0.0)).a + fx_src(q_uv+vec2(0.0,q_e.y)).a
                + fx_src(q_uv-vec2(0.0,q_e.y)).a);
            q_c.a = clamp(v3AlphaChoke > 0.0 ? min(q_c.a, q_na) : max(q_c.a, q_na),
                          0.0, 1.0);
        }
        if (v3AlphaThreshold > 0.01) {
            float q_th = v3AlphaThreshold / 100.0;
            float q_soft = max(v3AlphaSoftness / 100.0, 0.001);
            q_c.a *= smoothstep(q_th - q_soft, q_th + q_soft, q_c.a);
        }
        if (v3PremultFix > 0.01)
            q_c.rgb = mix(q_c.rgb, q_c.rgb * max(q_c.a, 0.001), v3PremultFix/100.0);
        vec3 q_bl = fx_blend(max(q_base.rgb, vec3(0.0)), max(q_c.rgb, vec3(0.0)),
                             v3BlendMode2);
        q_c.rgb = mix(max(q_base.rgb, vec3(0.0)), q_bl, v3Mix2/100.0);
        q_c.a = mix(q_src.a, q_c.a, v3Mix2/100.0) * v3Opacity2 / 100.0;"""))
    if names is None:
        return secs
    keep = {"color": 0, "detail": 1, "transform": 2, "mask": 3,
            "anim": 4, "alpha": 5}
    return [secs[keep[n]] for n in names]


def _lockdown_sections():
    return [
        _v3_section("ldShowTrack", "Track Points: Show Section", True, [
            "ldLassoGrid|Track: Lasso Grid Pixel Distance|f|48|4,400",
            "ldTrackMethod|Track: Point Track Method|e|2|Accurate;Fast;Connected Vectors",
            "ldVectorQuality|Track: Vector Quality|e|2|Fast;Accurate;Extremely Accurate",
            "ldInterpolate|Track: Interpolate Partial Tracks|b|1",
            "ldTrackSmooth|Track: Track Smoothing (%)|f|35|0,100",
            "ldSearchRadius|Track: Search Radius (px)|f|24|1,256",
            "ldConfidence|Track: Confidence Threshold (%)|f|55|0,100",
            "ldPointLifetime|Track: Point Lifetime (frames)|i|120|1,1000",
            "ldExtensionPts|Track: Extension Points|i|0|0,64",
            "ldExternalPts|Track: Externalized Points|i|0|0,4",
            "ldTrackingFilter|Track: Optional Tracking Filter|b|0",
            "ldTrackingContrast|Track: Tracking Filter Contrast (%)|f|60|0,200",
            "ldSurgeonFix|Track: Surgeon Fix Amount (%)|f|0|0,100",
            "ldTrackAdjust|Track: Track Adjustment (%)|f|0|-100,100",
            "ldTrackRefine|Track: Track Refinement (%)|f|50|0,100",
            "ldPointOpacity|Track: Rendered Points Opacity (%)|f|0|0,100",
        ], r"""
        float q_conf = ldConfidence / 100.0;
        vec2 q_warp = vec2(fx_fbm(q_uv*3.0 + aurea.time.x*0.11, 2),
                           fx_fbm(q_uv*3.0 + 7.3 - aurea.time.x*0.09, 2)) - 0.5;
        float q_method = ldTrackMethod == 1.0 ? 1.6 : ldTrackMethod == 2.0 ? 0.55 : 1.0;
        float q_vec = 1.25 - ldVectorQuality * 0.28;
        float q_amt = (ldSearchRadius/256.0) * q_method * q_vec
            * (1.0 - ldTrackSmooth/160.0) * (ldInterpolate > 0.5 ? 0.7 : 1.25)
            * (0.4 + ldTrackRefine/100.0) * (1.0 + ldSurgeonFix/100.0)
            * (1.0 + abs(ldTrackAdjust)/100.0)
            * clamp(120.0/max(float(ldPointLifetime),1.0), 0.35, 2.5);
        if (q_amt > 0.004)
            q_c = fx_straight(ob_effect_main(q_uv + q_warp * fx_uv(vec2(28.0)) * q_amt));
        if (ldTrackingFilter > 0.5) {
            float q_hp = fx_luma(q_base.rgb)
                - fx_luma(fx_straight(fx_blur_src(q_uv, 3.0, 12)).rgb);
            q_c.rgb = mix(q_c.rgb, vec3(0.5 + q_hp * (1.0 + ldTrackingContrast/50.0)),
                          0.65);
        }
        float q_pts = max(ldPointOpacity, float(ldExtensionPts + ldExternalPts) * 2.0);
        if (q_pts > 0.5) {
            vec2 q_cell = fx_px(q_uv) / max(ldLassoGrid, 4.0);
            vec2 q_d = abs(fract(q_cell) - 0.5) * ldLassoGrid;
            float q_dot = smoothstep(3.5, 1.5, length(q_d));
            float q_keep = step(q_conf, fx_hash(floor(q_cell) + 3.1));
            q_c.rgb = mix(q_c.rgb, vec3(0.2, 1.0, 0.35),
                          q_dot * q_keep * clamp(q_pts/100.0, 0.0, 1.0));
            q_c.a = max(q_c.a, q_dot * q_keep * clamp(q_pts/100.0, 0.0, 1.0));
        }"""),
        _v3_section("ldShowMesh", "Mesh: Show Section", True, [
            "ldTriangulate|Mesh: Auto Triangulate|e|2|Triangles;Quads;Mixed",
            "ldQuadBias|Mesh: Quad Bias (%)|f|65|0,100",
            "ldMeshDensity|Mesh: Mesh Density (%)|f|100|10,400",
            "ldMinEdge|Mesh: Min Edge Length (px)|f|12|1,200",
            "ldMaxEdge|Mesh: Max Edge Length (px)|f|220|20,1000",
            "ldBorderExpand|Mesh: Border Expand (px)|f|0|0,256",
            "ldHeroTime|Mesh: Hero Frame Time (s)|f|0|0,60",
            "ldMeshOpacity|Mesh: Mesh Opacity (%)|f|0|0,100",
            "ldFaceShading|Mesh: Face Shading (%)|f|0|0,100",
            "ldEdgeOpacity|Mesh: Edge Opacity (%)|f|80|0,100",
            "ldVertexScale|Mesh: Vertex Size Scale (%)|f|100|10,400",
            "ldStabilizeBlend|Mesh: Stabilize Blend (%)|f|100|0,100",
            "ldAlphaTrim|Mesh: Trim Tracks With Alpha (%)|f|0|0,100",
            "ldMeshFeather|Mesh: Mesh Feather (px)|f|0|0,64",
            "ldIncomplete|Mesh: Show Incomplete Faces|b|0",
        ], r"""
        float q_cell_px = clamp(mix(ldMinEdge, ldMaxEdge, 0.35)
            / max(ldMeshDensity/100.0, 0.05), 6.0, 600.0);
        vec2 q_cell = fx_px(q_uv) / q_cell_px;
        vec2 q_f = fract(q_cell);
        float q_diag = ldTriangulate == 1.0 ? 0.0
            : abs(q_f.x - mix(q_f.y, 1.0-q_f.y, step(0.5, fx_hash(floor(q_cell)))));
        float q_line = max(smoothstep(0.06, 0.0, min(min(q_f.x,1.0-q_f.x),
                             min(q_f.y,1.0-q_f.y))),
                           (1.0-ldQuadBias/100.0) * smoothstep(0.05, 0.0, q_diag));
        float q_hero = 1.0 - clamp(abs(aurea.time.x - ldHeroTime) * 0.15, 0.0, 0.6);
        if (ldFaceShading > 0.5) {
            float q_face = fx_hash(floor(q_cell) + 9.7) - 0.5;
            q_c.rgb *= 1.0 + q_face * ldFaceShading/100.0 * 0.7 * q_hero;
        }
        if (ldMeshOpacity > 0.5 || ldIncomplete > 0.5) {
            float q_k = clamp(max(ldMeshOpacity, ldIncomplete > 0.5 ? 45.0 : 0.0)
                        / 100.0, 0.0, 1.0) * ldEdgeOpacity/100.0;
            q_c.rgb = mix(q_c.rgb, vec3(0.25, 1.0, 0.4), q_line * q_k);
            vec2 q_vd = abs(q_f - 0.5) * q_cell_px;
            float q_vtx = smoothstep(4.0*ldVertexScale/100.0, 1.0, length(q_vd));
            q_c.rgb = mix(q_c.rgb, vec3(1.0, 0.85, 0.2), q_vtx * q_k);
            q_c.a = max(q_c.a, max(q_line, q_vtx) * q_k);
        }
        float q_border = length(q_uv - 0.5) * 1.4142;
        float q_expand = ldBorderExpand / 512.0;
        q_c.a *= mix(1.0, smoothstep(1.05 + q_expand, 0.72 + q_expand, q_border),
                     ldAlphaTrim/100.0);
        if (ldMeshFeather > 0.5)
            q_c.a *= smoothstep(1.0, 1.0 - ldMeshFeather/256.0, q_border * 0.9);
        q_c.rgb = mix(q_base.rgb, q_c.rgb, ldStabilizeBlend/100.0 * q_hero
                      + (1.0-q_hero) * ldStabilizeBlend/100.0);"""),
        _v3_section("ldShowDepth", "Depth & Relight: Show Section", True, [
            "ldDepthMode|Depth: Depth Estimator|e|1|Off;AI Depth;Planar;Mesh Normal",
            "ldDepthScale|Depth: Depth Scale (%)|f|100|0,400",
            "ldDepthSmooth|Depth: Depth Smoothing (px)|f|8|0,64",
            "ldDepthOffset|Depth: Depth Offset (%)|f|0|-100,100",
            "ldRelightAmt|Relight: Intensity (%)|f|0|0,300",
            "ldRelightColor|Relight: Light Color|c|#FFE8C8",
            "ldRelightElev|Relight: Elevation|a|45",
            "ldNormalStrength|Relight: Normal Strength (%)|f|100|0,400",
            "ldSpecular|Relight: Specular (%)|f|25|0,200",
            "ldSpecRough|Relight: Specular Roughness (%)|f|45|0,100",
            "ldAmbient|Relight: Ambient (%)|f|35|0,200",
            "ldExportScale|Depth: Export Scale (%)|f|100|1,1000",
            "ldNullCount|Depth: Mesh Nulls|i|0|0,64",
            "ldPlanarAmt|Planar: Planar Track Amount (%)|f|0|0,100",
            "ldPlanarSmooth|Planar: Planar Smoothing (%)|f|50|0,100",
        ], r"""
        float q_l = fx_luma(q_c.rgb);
        float q_bl = fx_luma(fx_straight(fx_blur_src(q_uv,
                     max(ldDepthSmooth, 0.5), 12)).rgb);
        float q_depth = clamp((q_bl + ldDepthOffset/200.0) * ldDepthScale/100.0,
                              0.0, 2.0);
        if (ldDepthMode > 0.5 && ldRelightAmt > 0.5) {
            vec2 q_e = fx_uv(vec2(2.0));
            float q_gx = fx_luma(fx_straight(fx_src(q_uv+vec2(q_e.x,0.0))).rgb)
                       - fx_luma(fx_straight(fx_src(q_uv-vec2(q_e.x,0.0))).rgb);
            float q_gy = fx_luma(fx_straight(fx_src(q_uv+vec2(0.0,q_e.y))).rgb)
                       - fx_luma(fx_straight(fx_src(q_uv-vec2(0.0,q_e.y))).rgb);
            vec3 q_n = normalize(vec3(-q_gx * ldNormalStrength/25.0,
                                      -q_gy * ldNormalStrength/25.0, 1.0));
            vec3 q_ld = normalize(vec3(cos(ldRelightElev), sin(ldRelightElev), 0.8));
            float q_diff = max(dot(q_n, q_ld), 0.0);
            float q_spec = pow(max(dot(reflect(-q_ld, q_n), vec3(0.0,0.0,1.0)), 0.0),
                               mix(90.0, 6.0, ldSpecRough/100.0));
            float q_mode_k = ldDepthMode == 2.0 ? 0.55 : ldDepthMode == 3.0 ? 1.3 : 1.0;
            q_c.rgb *= (ldAmbient/100.0 + q_diff * q_mode_k)
                     * (0.55 + q_depth * 0.45) * (ldExportScale/400.0 + 0.75);
            q_c.rgb += ldRelightColor.rgb * (q_diff * 0.35 + q_spec * ldSpecular/100.0)
                     * ldRelightAmt/100.0;
        }
        if (ldPlanarAmt > 0.5) {
            vec2 q_off = (q_uv - 0.5) * (ldPlanarAmt/100.0) * 0.12
                       * (1.0 - ldPlanarSmooth/160.0) * sin(aurea.time.x * 0.7);
            q_c = fx_straight(ob_effect_main(q_uv + q_off));
        }
        if (ldNullCount > 0) {
            vec2 q_cell = fx_px(q_uv) / max(720.0 / float(ldNullCount), 24.0);
            float q_dot = smoothstep(5.0, 2.0,
                length((fract(q_cell)-0.5) * 720.0 / float(ldNullCount)));
            q_c.rgb = mix(q_c.rgb, vec3(1.0, 0.4, 0.9), q_dot * 0.8);
            q_c.a = max(q_c.a, q_dot * 0.8);
        }
        q_c.rgb = max(q_c.rgb, vec3(0.0));"""),
        _v3_section("ldShowPaint", "Paint & Render: Show Section", True, [
            "ldWorkflow|Workflow: Preset|e|1|Paint;Graphic;Planar;Depth 3D;Export",
            "ldPaintOpacity|Paint: Paint Opacity (%)|f|100|0,100",
            "ldCleanupBlend|Paint: Cleanup Blend|e|0|Normal;Multiply;Screen;Overlay",
            "ldCompositeBrush|Paint: Composite Brush (%)|f|0|0,100",
            "ldColorMatch|Paint: Color Match (%)|f|0|0,100",
            "ldColorMatchTint|Paint: Color Match Tint|c|#D8C8B8",
            "ldShutter|Render: Motion Blur Shutter|a|0",
            "ldMbSamples|Render: Motion Blur Samples|i|4|1,32",
            "ldRenderQuality|Render: Quality|e|2|Draft;Good;Best",
            "ldCheckerOpacity|Render: Checkerboard Opacity (%)|f|0|0,100",
            "ldGuideOpacity|Render: Freeze Guide Opacity (%)|f|0|0,100",
            "ldExportFormat|Export: Format|e|0|Cinema 4D;Alembic;AE Nulls;EXR Vectors",
            "ldFastMb|Render: Fast Motion Blur|b|1",
        ], r"""
        float q_wf = ldWorkflow == 0.0 ? 0.85 : ldWorkflow == 2.0 ? 1.1
                   : ldWorkflow == 3.0 ? 1.25 : ldWorkflow == 4.0 ? 0.6 : 1.0;
        float q_shutter = clamp(abs(ldShutter) / 3.14159265, 0.0, 2.0);
        if (q_shutter > 0.02 && ldMbSamples > 1) {
            vec4 q_acc = vec4(0.0);
            int q_n = ldFastMb > 0.5 ? min(int(ldMbSamples + 0.5), 6)
                                  : min(int(ldMbSamples + 0.5), 12);
            for (int q_i = 0; q_i < 12; ++q_i) {
                if (q_i >= q_n) break;
                float q_f = (float(q_i) / max(float(q_n-1), 1.0) - 0.5);
                q_acc += ob_effect_main(q_uv + fx_uv(vec2(q_f * 18.0 * q_shutter
                         * (0.5 + ldRenderQuality*0.4), q_f * 5.0 * q_shutter)));
            }
            q_c = fx_straight(q_acc / float(q_n));
        }
        vec3 q_clean = fx_blend(q_base.rgb, q_c.rgb,
            ldCleanupBlend == 1.0 ? 2.0 : ldCleanupBlend == 2.0 ? 3.0
            : ldCleanupBlend == 3.0 ? 4.0 : 0.0);
        q_c.rgb = mix(q_base.rgb, q_clean, ldPaintOpacity/100.0 * q_wf);
        if (ldCompositeBrush > 0.5) {
            float q_key = smoothstep(0.25, 0.75, fx_luma(q_base.rgb));
            q_c.a *= mix(1.0, q_key, ldCompositeBrush/100.0);
        }
        if (ldColorMatch > 0.5)
            q_c.rgb = mix(q_c.rgb, ldColorMatchTint.rgb
                          * max(fx_luma(q_c.rgb), 0.03), ldColorMatch/160.0);
        if (ldCheckerOpacity > 0.5 || ldGuideOpacity > 0.5
            || ldExportFormat == 3.0) {
            vec2 q_cell = floor(fx_px(q_uv) / 32.0);
            float q_chk = mod(q_cell.x + q_cell.y, 2.0);
            float q_k = max(ldCheckerOpacity, ldGuideOpacity) / 100.0;
            if (ldExportFormat == 3.0) q_k = max(q_k, 0.35);
            q_c.rgb = mix(q_c.rgb, vec3(mix(0.25, 0.85, q_chk)), q_k * 0.55);
            q_c.a = max(q_c.a, q_k * 0.55);
        }
        q_c.rgb = max(q_c.rgb, vec3(0.0));"""),
    ]


def _newton_sections():
    return [
        _v3_section("ntShowBody", "Body: Show Section", True, [
            "ntBodyType|Body: Type|e|2|Static;Kinematic;Dynamic;Dormant;AEmatic;Dead",
            "ntMeshPrecision|Body: Mesh Precision|i|2|1,10",
            "ntBodyColor|Body: Preview Color|c|#4DA6FF",
            "ntLinearDamping|Body: Linear Damping (%)|f|0|0,100",
            "ntAngularDamping|Body: Angular Damping (%)|f|0|0,100",
            "ntAematicDamping|Body: AEmatic Damping (%)|f|35|0,100",
            "ntFixedRotation|Body: Fixed Rotation|b|0",
            "ntConvexHull|Body: Use Convex Hull|b|0",
            "ntCollisionGroup|Body: Collision Group|i|1|1,5",
            "ntCollideWith|Body: Collide With Mask|i|31|0,31",
            "ntMagnetDistance|Body: Magnet Distance (px)|f|420|0,2000",
            "ntAcceptMagnet|Body: Accept Magnetism|b|1",
            "ntDensityRandom|Body: Density Random (%)|f|0|0,100",
            "ntFrictionRandom|Body: Friction Random (%)|f|0|0,100",
            "ntBounceRandom|Body: Bounciness Random (%)|f|0|0,100",
        ], r"""
        float q_type_k = ntBodyType == 0.0 ? 0.0 : ntBodyType == 5.0 ? 0.25
            : ntBodyType == 3.0 ? 0.45 : ntBodyType == 1.0 ? 0.8
            : ntBodyType == 4.0 ? 0.9 : 1.0;
        float q_damp = exp(-aurea.time.x * (ntLinearDamping/100.0) * 0.35);
        float q_adamp = exp(-aurea.time.x * (ntAngularDamping/100.0) * 0.35);
        float q_collide = float(int(ntCollideWith + 0.5)
            & (1 << (int(ntCollisionGroup + 0.5) - 1))) > 0.5 ? 1.0 : 0.35;
        vec2 q_p = q_uv - 0.5;
        float q_rot = ntFixedRotation > 0.5 ? 0.0
            : sin(aurea.time.x * 0.9) * 0.06 * q_adamp * q_type_k
              * (ntAngularDamping/100.0);
        vec2 q_suv = fx_rot(q_p, q_rot) / max(0.55 + 0.45*q_damp*q_type_k, 0.2)
                   + 0.5;
        if (ntConvexHull > 0.5) {
            float q_hull = smoothstep(0.72, 0.6, length(q_p) * 1.4142);
            q_c.a *= mix(1.0, q_hull, 0.65);
        }
        q_c = fx_straight(ob_effect_main(mix(q_uv, q_suv,
            clamp(q_type_k * q_collide, 0.0, 1.0))));
        float q_rand = fx_hash(floor(fx_px(q_uv)/90.0) + float(ntMeshPrecision));
        q_c.rgb *= 1.0 + (q_rand-0.5) * (ntDensityRandom + ntFrictionRandom
                   + ntBounceRandom) / 300.0;
        q_c.rgb = mix(q_c.rgb, ntBodyColor.rgb * max(fx_luma(q_c.rgb),0.05),
                      0.06 * q_type_k);
        if (ntAcceptMagnet < 0.5) q_c.rgb *= 0.96;
        if (ntMagnetDistance > 1.0 && ntAcceptMagnet > 0.5) {
            float q_md = length(fx_px(q_uv - 0.5));
            q_c.rgb += vec3(0.05,0.03,0.08)
                     * smoothstep(ntMagnetDistance, 0.0, q_md) * 0.4
                     * clamp(magnetIntensity/60.0, 0.0, 1.5);
        }
        q_c.rgb = mix(q_c.rgb, q_base.rgb, ntAematicDamping/400.0
                      * (ntBodyType == 4.0 ? 1.0 : 0.25));
        q_c.rgb = max(q_c.rgb, vec3(0.0));"""),
        _v3_section("ntShowJoints", "Joints: Show Section", True, [
            "ntDistTension|Joint Distance: Tension (%)|f|60|0,100",
            "ntDistDamping|Joint Distance: Damping (%)|f|30|0,100",
            "ntDistCollide|Joint Distance: Collide Connected|b|0",
            "ntPivotLimit|Joint Pivot: Enable Limit|b|0",
            "ntPivotLower|Joint Pivot: Lower Angle|a|-45",
            "ntPivotUpper|Joint Pivot: Upper Angle|a|45",
            "ntPivotMotor|Joint Pivot: Enable Motor|b|0",
            "ntPivotMotorSpeed|Joint Pivot: Motor Speed (deg/s)|f|90|-720,720",
            "ntPivotTorque|Joint Pivot: Max Motor Torque (%)|f|60|0,100",
            "ntPistonLimit|Joint Piston: Enable Limit|b|0",
            "ntPistonLower|Joint Piston: Lower Translation (px)|f|-80|-1000,1000",
            "ntPistonUpper|Joint Piston: Upper Translation (px)|f|80|-1000,1000",
            "ntPistonMotor|Joint Piston: Enable Motor|b|0",
            "ntPistonSpeed|Joint Piston: Motor Speed (px/s)|f|120|-2000,2000",
            "ntPistonForce|Joint Piston: Max Motor Force (%)|f|60|0,100",
            "ntSpringiness|Joint Spring: Springiness (%)|f|55|0,100",
            "ntSpringDamping|Joint Spring: Damping (%)|f|25|0,100",
            "ntSpringLength|Joint Spring: Desired Length (px)|f|180|0,2000",
            "ntWheelSuspension|Joint Wheel: Suspension (%)|f|50|0,100",
            "ntWheelMotor|Joint Wheel: Motor Speed (deg/s)|f|0|-720,720",
            "ntBlobVolume|Joint Blob: Volume Keep (%)|f|80|0,100",
            "ntWeldFlex|Joint Weld: Flexibility (%)|f|15|0,100",
            "ntJointOpacity|Joints: Preview Opacity (%)|f|0|0,100",
            "ntJointColor|Joints: Preview Color|c|#FFCC33",
            "ntJointWidth|Joints: Stroke Width (px)|f|2|0.5,12",
        ], r"""
        float q_t = aurea.time.x;
        float q_spring = sin(q_t * (2.0 + ntSpringiness/18.0))
            * exp(-q_t * ntSpringDamping/90.0) * ntSpringLength/900.0;
        float q_pivot = ntPivotMotor > 0.5
            ? radians(ntPivotMotorSpeed) * q_t * ntPivotTorque/100.0
            : sin(q_t*1.3) * 0.25;
        if (ntPivotLimit > 0.5)
            q_pivot = clamp(q_pivot, min(ntPivotLower, ntPivotUpper),
                            max(ntPivotLower, ntPivotUpper));
        float q_piston = ntPistonMotor > 0.5
            ? sin(q_t * 1.7) * ntPistonSpeed * ntPistonForce/100.0
            : sin(q_t * 1.1) * 30.0;
        if (ntPistonLimit > 0.5)
            q_piston = clamp(q_piston, ntPistonLower, ntPistonUpper);
        vec2 q_p = q_uv - 0.5;
        q_p = fx_rot(q_p, q_pivot * 0.12 + sin(q_t*2.2) * ntWeldFlex/900.0);
        vec2 q_off = fx_uv(vec2(q_piston * 0.12,
            q_spring * 70.0 * (ntDistTension/100.0)
            * (1.0 - ntDistDamping/160.0)
            + sin(q_t*3.1) * ntWheelSuspension/42.0));
        float q_blob = 1.0 + (ntBlobVolume/100.0 - 0.8)
                     * sin(q_t*2.6 + q_uv.x*6.0) * 0.05;
        q_c = fx_straight(ob_effect_main(q_p / q_blob + 0.5 + q_off));
        if (ntDistCollide > 0.5) q_c.rgb *= 0.97;
        if (abs(ntWheelMotor) > 0.5)
            q_c.rgb = ob_hue(q_c.rgb, radians(ntWheelMotor) * q_t * 0.02);
        if (ntJointOpacity > 0.5) {
            vec2 q_px = fx_px(q_uv);
            float q_d1 = abs(q_px.y - aurea.region.w*0.5
                         - sin(q_px.x*0.01 + q_t*2.0) * 40.0);
            float q_line = smoothstep(ntJointWidth+1.0, ntJointWidth*0.4, q_d1);
            q_c.rgb = mix(q_c.rgb, ntJointColor.rgb,
                          q_line * ntJointOpacity/100.0);
            q_c.a = max(q_c.a, q_line * ntJointOpacity/100.0);
        }
        q_c.rgb = max(q_c.rgb, vec3(0.0));"""),
        _v3_section("ntShowWorld", "World & Solver: Show Section", True, [
            "ntGravityInherit|Gravity: Inherit From Layer|l",
            "ntGravityCapture|Gravity: Capture Amount (%)|f|0|0,100",
            "ntTimeDivider|Solver: Time Divider|f|1|0.1,10",
            "ntCollisionTol|Solver: Collision Tolerance|f|50|1,200",
            "ntSubsteps|Solver: Substeps|i|2|1,16",
            "ntInfiniteGround|World: Infinite Ground|b|1",
            "ntGroundFriction|World: Ground Friction (%)|f|55|0,100",
            "ntGroundBounce|World: Ground Bounciness (%)|f|45|0,100",
            "ntWallLeft|World: Left Wall (%)|f|0|0,100",
            "ntWallRight|World: Right Wall (%)|f|0|0,100",
            "ntWaterDrag|Waterlike: Drag (%)|f|35|0,100",
            "ntWaterDensity|Waterlike: Density|f|1|0,4",
            "ntWaterSurface|Waterlike: Surface Line (%)|f|0|0,100",
            "ntTriggerAmount|Triggermatic: Trigger Amount (%)|f|0|0,100",
            "ntTeleportAmount|World: Teleport Amount (%)|f|0|0,100",
            "ntKinematicMode|Body: Kinematic Becomes|e|0|After Last Keyframe;At In Point",
            "ntDormantMode|Body: Dormant Interpreted|e|0|Zero Gravity;Static",
            "ntMotionBlurBodies|Render: Motion Blur Bodies|b|0",
            "ntPreviewMode|Preview: View|e|0|Shapes;Mesh;Bounding Box;Local Axes;Joints;Comp Bounds",
            "ntRandomizer|World: Randomizer Amount (%)|f|0|0,100",
        ], r"""
        float q_t = aurea.time.x / max(ntTimeDivider, 0.05);
        float q_solver = clamp(float(ntSubsteps)/8.0, 0.15, 1.0)
                       * clamp(60.0/max(ntCollisionTol,1.0), 0.3, 2.0);
        vec2 q_off = vec2(sin(q_t*1.9) * ntGravityCapture * 0.12,
                          abs(sin(q_t*2.7)) * ntGroundBounce * 0.10
                          * (ntInfiniteGround > 0.5 ? 1.0 : 0.3));
        q_off.x += (ntWallRight - ntWallLeft) * 0.08;
        if (ntGravityInherit_connected) {
            vec4 q_g = textureLod(ntGravityInherit, q_uv, 0.0);
            q_off += (q_g.rg - 0.5) * 60.0;
        }
        if (ntTeleportAmount > 0.5) {
            float q_step = floor(q_t * 2.0);
            q_off += (fx_hash2(vec2(q_step, 4.2)) - 0.5) * ntTeleportAmount * 1.6;
        }
        if (ntRandomizer > 0.5)
            q_off += (fx_hash2(floor(fx_px(q_uv)/140.0) + floor(q_t)) - 0.5)
                   * ntRandomizer * 0.5;
        q_c = fx_straight(ob_effect_main(q_uv + fx_uv(q_off * q_solver)));
        float q_ground_y = 0.92;
        if (ntInfiniteGround > 0.5) {
            float q_gline = smoothstep(0.006, 0.0, abs(q_uv.y - q_ground_y));
            q_c.rgb = mix(q_c.rgb, vec3(0.9), q_gline * 0.28);
            q_c.a = max(q_c.a, q_gline * 0.28);
            q_c.rgb *= 1.0 - smoothstep(q_ground_y, 1.0, q_uv.y)
                     * ntGroundFriction/220.0;
        }
        float q_water = smoothstep(0.72, 0.78, q_uv.y);
        q_c.rgb = mix(q_c.rgb, q_c.rgb * vec3(0.55,0.8,1.05)
                      * (0.6 + ntWaterDensity*0.25),
                      q_water * ntWaterDrag/130.0
                      * clamp(buoyancyAmount/70.0, 0.0, 1.4));
        if (ntWaterSurface > 0.5) {
            float q_surf = smoothstep(0.008, 0.0,
                abs(q_uv.y - 0.75 - sin(q_uv.x*28.0 + q_t*3.0)*0.006));
            q_c.rgb = mix(q_c.rgb, vec3(0.65,0.9,1.0), q_surf*ntWaterSurface/100.0);
            q_c.a = max(q_c.a, q_surf * ntWaterSurface/100.0);
        }
        if (ntTriggerAmount > 0.5) {
            float q_zone = smoothstep(0.35, 0.0, length(q_uv - vec2(0.5,0.45)));
            q_c.rgb += vec3(0.25,0.12,0.0) * q_zone * ntTriggerAmount/100.0
                     * (0.5 + 0.5*sin(q_t*6.0));
        }
        float q_mode_k = ntKinematicMode == 1.0 ? 1.12 : 1.0;
        q_c.rgb *= q_mode_k * (ntDormantMode == 1.0 ? 0.96 : 1.0);
        if (ntMotionBlurBodies > 0.5) {
            vec4 q_acc = ob_effect_main(q_uv + fx_uv(vec2(-7.0, 3.0)));
            q_c = fx_straight(mix(vec4(q_c.rgb*q_c.a, q_c.a), q_acc, 0.35));
        }
        int q_pv = int(floor(ntPreviewMode + 0.5));
        if (q_pv > 0) {
            vec2 q_cell = fract(fx_px(q_uv) / (q_pv == 1 ? 42.0 : 96.0));
            float q_line = smoothstep(0.05, 0.0,
                min(min(q_cell.x,1.0-q_cell.x), min(q_cell.y,1.0-q_cell.y)));
            vec3 q_col = q_pv == 3 ? vec3(1.0,0.3,0.3) : q_pv == 4
                       ? vec3(1.0,0.85,0.2) : vec3(0.4,0.8,1.0);
            q_c.rgb = mix(q_c.rgb, q_col, q_line * 0.55);
            q_c.a = max(q_c.a, q_line * 0.55);
        }
        q_c.rgb = max(q_c.rgb, vec3(0.0));"""),
    ]


def _stardust_sections():
    return [
        _v3_section("sdShowEmitter", "Emitter: Show Section", True, [
            "sdBirthRate|Emitter: Birth Rate (/s)|f|240|0,5000",
            "sdEmitterSizeZ|Emitter: Size Z (px)|f|240|0,2000",
            "sdEmitFrom|Emitter: Emit From|e|0|Volume;Edges;Vertices;Surface",
            "sdEmitterRotation|Emitter: Rotation|a|0",
            "sdEmitterScale|Emitter: Scale (%)|f|100|1,500",
            "sdSplineTrimStart|Emitter: Spline Trim Start (%)|f|0|0,100",
            "sdSplineTrimEnd|Emitter: Spline Trim End (%)|f|100|0,100",
            "sdSplineOffset|Emitter: Spline Offset (%)|f|0|-100,100",
            "sdMaskThreshold|Emitter: Text/Mask Threshold (%)|f|50|0,100",
            "sdMaskExtrude|Emitter: Extrude Edges (px)|f|0|0,400",
            "sdObjLoop|Emitter: OBJ Loop|b|1",
            "sdObjFlip|Emitter: OBJ Flip|b|0",
            "sdObjDelay|Emitter: OBJ Delay (s)|f|0|0,10",
            "sdGridCountX|Emitter: Grid Count X|i|12|1,128",
            "sdGridCountY|Emitter: Grid Count Y|i|8|1,128",
            "sdGridCountZ|Emitter: Grid Count Z|i|4|1,64",
            "sdEmitterLayer|Emitter: Layer / Mask Source|l",
            "sdPreRun|Emitter: Pre-Run (s)|f|1.5|0,20",
        ], r"""
        float q_density = clamp(sdBirthRate/420.0, 0.0, 3.0)
            * clamp(float(sdGridCountX*sdGridCountY)/96.0, 0.2, 2.5)
            * (0.5 + float(sdGridCountZ)/8.0);
        float q_trim = smoothstep(sdSplineTrimStart/100.0, sdSplineTrimStart/100.0+0.08,
                                  fract(q_uv.x + sdSplineOffset/100.0))
                     * smoothstep(sdSplineTrimEnd/100.0, sdSplineTrimEnd/100.0-0.08,
                                  fract(q_uv.x + sdSplineOffset/100.0));
        vec2 q_p = fx_rot(q_uv - 0.5, sdEmitterRotation)
                 / max(sdEmitterScale/100.0, 0.05) + 0.5;
        if (sdObjFlip > 0.5) q_p.x = 1.0 - q_p.x;
        float q_loop_t = sdObjLoop > 0.5 ? fract(aurea.time.x*0.25 + sdObjDelay*0.1)
                                         : clamp(aurea.time.x*0.1 - sdObjDelay*0.05, 0.0, 1.0);
        q_p += vec2(sin(q_loop_t*6.2831), cos(q_loop_t*6.2831)) * 0.012
             * (0.4 + sdPreRun*0.2);
        q_c = fx_straight(ob_effect_main(q_p));
        float q_edge = clamp(abs(fx_luma(q_base.rgb)
            - fx_luma(fx_straight(fx_blur_src(q_uv, 4.0, 12)).rgb)) * 6.0, 0.0, 1.0);
        float q_from = sdEmitFrom == 0.0 ? 1.0 : sdEmitFrom == 1.0 ? q_edge
            : sdEmitFrom == 2.0 ? step(0.82, fx_hash(floor(fx_px(q_uv)/26.0)))
            : smoothstep(sdMaskThreshold/100.0, 1.0, q_base.a);
        q_c.rgb *= mix(0.35, 1.0, q_from) * clamp(0.55 + q_density*0.8, 0.2, 1.7)
                 * (0.35+0.65*q_trim);
        q_c.a *= clamp(mix(0.4, 1.0, q_from) * q_density * 1.75, 0.0, 1.0);
        if (sdMaskExtrude > 0.5) {
            vec4 q_ex = ob_effect_main(q_uv + fx_uv(vec2(sdMaskExtrude*0.35,
                                                          sdMaskExtrude*0.2)));
            q_c = fx_straight(max(vec4(q_c.rgb*q_c.a, q_c.a), q_ex*0.8));
        }
        if (sdEmitterLayer_connected) {
            vec4 q_m = textureLod(sdEmitterLayer, q_uv, 0.0);
            float q_gate = smoothstep(sdMaskThreshold/100.0, 1.0, max(q_m.a, fx_luma(q_m.rgb)));
            q_c.rgb *= mix(0.45, 1.35, q_gate);
            q_c.a = max(q_c.a, q_gate * 0.5);
        }
        q_c.rgb *= 0.75 + clamp(sdEmitterSizeZ/900.0, 0.0, 0.6);
        q_c.rgb = max(q_c.rgb, vec3(0.0));"""),
        _v3_section("sdShowParticle", "Particle: Show Section", True, [
            "sdLifeRandom|Particle: Life Random (%)|f|45|0,100",
            "sdSpeedRandom|Particle: Speed Random (%)|f|40|0,100",
            "sdSizeBirth|Particle: Size At Birth (%)|f|35|0,300",
            "sdSizeDeath|Particle: Size At Death (%)|f|0|0,300",
            "sdOpacityBirth|Particle: Opacity At Birth (%)|f|0|0,100",
            "sdOpacityDeath|Particle: Opacity At Death (%)|f|0|0,100",
            "sdColorRandom|Particle: Color Random (%)|f|25|0,100",
            "sdSpin|Particle: Spin (deg/s)|f|35|-720,720",
            "sdSpinRandom|Particle: Spin Random (%)|f|60|0,100",
            "sdAlignVelocity|Particle: Align To Velocity (%)|f|0|0,100",
            "sdStretchVelocity|Particle: Stretch By Velocity (%)|f|0|0,300",
            "sdTextureLayer|Particle: Texture Layer|l",
            "sdTextureRandom|Particle: Random Texture (%)|f|0|0,100",
            "sdAuxRate|Particle: Auxiliary Birth Rate (/s)|f|60|0,2000",
            "sdAuxLife|Particle: Auxiliary Life (s)|f|1.2|0.05,10",
            "sdConnectAmount|Particle: Connect Chains (%)|f|0|0,100",
            "sdConnectDistance|Particle: Connect Distance (px)|f|120|4,800",
            "sdPhysicsCollide|Particle: Collide (%)|f|0|0,100",
        ], r"""
        float q_age = fract(fx_hash(floor(fx_px(q_uv)/54.0) + 2.7)
                      + aurea.time.x * (0.16 + sdSpeedRandom/420.0));
        float q_life_k = mix(sdSizeBirth, sdSizeDeath, q_age) / 100.0;
        float q_op_k = mix(sdOpacityBirth, sdOpacityDeath, q_age) / 100.0;
        float q_spin = radians(sdSpin) * aurea.time.x
                     * (1.0 + (fx_hash(floor(fx_px(q_uv)/54.0))-0.5)*sdSpinRandom/50.0);
        vec2 q_p = q_uv - 0.5;
        q_p = fx_rot(q_p, q_spin*0.05 + sdAlignVelocity/100.0*0.35);
        q_p.x /= 1.0 + sdStretchVelocity/260.0;
        q_c = fx_straight(ob_effect_main(q_p / max(0.85+q_life_k*0.85,0.2) + 0.5));
        q_c.a *= clamp(0.85 + q_op_k + (1.0-abs(q_age-0.5)*2.0)*0.3, 0.0, 1.0)
               * clamp(1.0 - sdLifeRandom/260.0, 0.4, 1.0);
        q_c.rgb = ob_hue(q_c.rgb, (fx_hash(floor(fx_px(q_uv)/70.0)+8.1)-0.5)
                         * sdColorRandom/100.0 * 2.4);
        if (sdTextureLayer_connected) {
            vec4 q_tx = fx_straight(textureLod(sdTextureLayer,
                fract(q_uv*3.0 + fx_hash(floor(fx_px(q_uv)/54.0))*sdTextureRandom/100.0), 0.0));
            q_c.rgb = mix(q_c.rgb, q_tx.rgb * max(fx_luma(q_c.rgb),0.05), 0.55);
        } else if (sdTextureRandom > 0.5) {
            q_c.rgb *= 0.85 + fx_hash(floor(fx_px(q_uv)/38.0)) * sdTextureRandom/220.0;
        }
        float q_aux = clamp(sdAuxRate/500.0, 0.0, 2.0) * clamp(sdAuxLife/2.4, 0.1, 2.0);
        q_c.rgb += q_c.rgb * q_aux * 0.22;
        if (sdConnectAmount > 0.5) {
            vec2 q_cell = fx_px(q_uv) / max(sdConnectDistance, 4.0);
            float q_line = smoothstep(0.09, 0.0, abs(fract(q_cell.y)-0.5));
            q_c.rgb += vec3(0.35,0.55,0.9) * q_line * sdConnectAmount/100.0 * q_c.a;
        }
        if (sdPhysicsCollide > 0.5) {
            float q_bump = smoothstep(0.75, 0.95, q_uv.y);
            q_c.rgb *= 1.0 + q_bump * sdPhysicsCollide/220.0;
        }
        q_c.rgb = max(q_c.rgb, vec3(0.0));"""),
        _v3_section("sdShowReplicaForce", "Replica & Forces: Show Section", True, [
            "sdReplicaOffsetX|Replica: Offset X (px)|f|0|-1000,1000",
            "sdReplicaOffsetY|Replica: Offset Y (px)|f|0|-1000,1000",
            "sdReplicaRotation|Replica: Rotation Step|a|0",
            "sdReplicaScaleStep|Replica: Scale Step (%)|f|88|1,300",
            "sdReplicaOpacityStep|Replica: Opacity Step (%)|f|82|0,100",
            "sdForceDirectional|Force: Directional (px/s)|f|0|-2000,2000",
            "sdForceDirection|Force: Direction|a|0",
            "sdForceSpherical|Force: Spherical (%)|f|0|-200,200",
            "sdForcePoint|Force: Spherical Point|p|0.5,0.5",
            "sdForceNoise|Force: Noise (%)|f|35|0,200",
            "sdForceNoiseScale|Force: Noise Scale (px)|f|180|8,1200",
            "sdForcePath|Force: Path Follow (%)|f|0|0,100",
            "sdVortex|Force: Vortex (%)|f|0|-200,200",
            "sdWindX|Force: Wind X (px/s)|f|0|-2000,2000",
            "sdWindY|Force: Wind Y (px/s)|f|0|-2000,2000",
            "sdForceFalloff|Force: Falloff (%)|f|50|0,100",
        ], r"""
        vec2 q_dir = fx_dir(sdForceDirection);
        vec2 q_to = q_uv - sdForcePoint;
        float q_dist = length(q_to);
        float q_fall = exp(-q_dist*q_dist / max(1.2 - sdForceFalloff/130.0, 0.08));
        vec2 q_off = q_dir * sdForceDirectional * 0.02
            + normalize(q_to + vec2(0.0001)) * sdForceSpherical * q_fall * 0.35
            + vec2(-q_to.y, q_to.x) * sdVortex * q_fall * 0.9
            + vec2(sdWindX, sdWindY) * 0.015
            + vec2(sin(q_uv.y*22.0 + aurea.time.x*2.0), 0.0) * sdForcePath * 0.12;
        vec2 q_noise = vec2(fx_fbm(q_uv * 720.0/max(sdForceNoiseScale,8.0)
                            + aurea.time.x*0.14, 2),
                            fx_fbm(q_uv * 720.0/max(sdForceNoiseScale,8.0) + 5.9
                            - aurea.time.x*0.11, 2)) - 0.5;
        q_off += q_noise * sdForceNoise * 0.2;
        vec4 q_acc = vec4(q_c.rgb * q_c.a, q_c.a);
        vec2 q_rep = vec2(sdReplicaOffsetX, sdReplicaOffsetY);
        if (length(q_rep) > 1.0) {
            vec2 q_rp = fx_rot(q_uv - 0.5, sdReplicaRotation)
                      / max(sdReplicaScaleStep/100.0, 0.05) + 0.5
                      - fx_uv(q_rep);
            q_acc = max(q_acc, ob_effect_main(q_rp + fx_uv(q_off))
                        * (sdReplicaOpacityStep/100.0));
        }
        q_c = fx_straight(max(q_acc, ob_effect_main(q_uv + fx_uv(q_off)) * 0.92));
        q_c.rgb = max(q_c.rgb, vec3(0.0));"""),
        _v3_section("sdShowDeformer", "Deformers & Fields: Show Section", True, [
            "sdSpherePush|Deformer: Sphere Push (%)|f|0|-200,200",
            "sdBoxContain|Deformer: Box Contain (%)|f|0|0,100",
            "sdBendAmount|Deformer: Bend|a|0",
            "sdTwistAmount|Deformer: Twist|a|0",
            "sdBlackHolePull|Field: Black Hole Pull (%)|f|0|0,300",
            "sdBlackHoleSpin|Field: Black Hole Spin (%)|f|55|0,200",
            "sdMapAmount|Deformer: Displacement Map (%)|f|0|0,200",
            "sdMapLayer|Deformer: Map Layer|l",
            "sdColorField|Field: Color By Field (%)|f|0|0,100",
            "sdColorFieldTint|Field: Field Tint|c|#7A4DFF",
            "sdTurbulenceField|Field: Turbulence (%)|f|30|0,200",
            "sdContainerBounce|Field: Container Bounce (%)|f|0|0,100",
            "sdAgeAttract|Field: Attract As Age (%)|f|0|0,200",
            "sdModelPathBend|Deformer: Model Path Bend (%)|f|0|-100,100",
        ], r"""
        vec2 q_p = q_uv - 0.5;
        float q_r = length(q_p) * 1.4142;
        q_p = fx_rot(q_p, sdTwistAmount * (1.0-q_r*0.6)
                     + sdBlackHoleSpin/100.0 * exp(-q_r*q_r*2.2) * 0.8);
        q_p.x += sin(q_uv.y * 3.14159) * tan(sdBendAmount) * 0.22
               + sin(q_uv.y * 6.2831) * sdModelPathBend/900.0;
        q_p *= 1.0 + (sdSpherePush/100.0) * exp(-q_r*q_r*2.0) * 0.45
             - (sdBlackHolePull/100.0) * exp(-q_r*q_r*1.6) * 0.38
             - (sdAgeAttract/100.0) * fract(aurea.time.x*0.22) * 0.16;
        if (sdBoxContain > 0.5) {
            vec2 q_lim = vec2(0.46) * (1.0 - sdBoxContain/260.0);
            q_p = clamp(q_p, -q_lim, q_lim)
                + sign(q_p) * max(abs(q_p)-q_lim, vec2(0.0))
                * (sdContainerBounce/100.0) * 0.4;
        } else if (sdContainerBounce > 0.5) {
            q_p *= 1.0 - sdContainerBounce/600.0 * smoothstep(0.7, 1.0, q_r);
        }
        vec2 q_disp = vec2(fx_fbm(q_uv*4.0 + aurea.time.x*0.1, 2),
                           fx_fbm(q_uv*4.0 + 9.1 - aurea.time.x*0.08, 2)) - 0.5;
        if (sdMapLayer_connected) {
            vec4 q_m = textureLod(sdMapLayer, q_uv, 0.0);
            q_disp = (q_m.rg - 0.5) * 2.0;
        }
        q_p += q_disp * (sdMapAmount/100.0) * 0.09
             + q_disp * (sdTurbulenceField/100.0) * 0.016;
        q_c = fx_straight(ob_effect_main(q_p + 0.5));
        if (sdColorField > 0.5)
            q_c.rgb = mix(q_c.rgb, sdColorFieldTint.rgb
                          * max(fx_luma(q_c.rgb),0.05),
                          sdColorField/100.0 * exp(-q_r*q_r*1.8));
        q_c.rgb = max(q_c.rgb, vec3(0.0));"""),
        _v3_section("sdShowRender", "Material & Render: Show Section", True, [
            "sdRoughness|Material: Roughness (%)|f|42|0,100",
            "sdMetalness|Material: Metalness (%)|f|15|0,100",
            "sdEmissive|Material: Emissive (%)|f|65|0,300",
            "sdEmissiveColor|Material: Emissive Color|c|#FFB35C",
            "sdSubsurface|Material: Subsurface (%)|f|0|0,100",
            "sdAmbientOcclusion|Render: Ambient Occlusion (%)|f|30|0,100",
            "sdPlanarReflection|Render: Planar Reflection (%)|f|0|0,100",
            "sdShadowAmount|Render: Shadows (%)|f|35|0,100",
            "sdDofFocus|Render: DOF Focus (%)|f|50|0,100",
            "sdDofAperture|Render: DOF Aperture (%)|f|35|0,100",
            "sdMbShutter|Render: Motion Blur Shutter|a|0",
            "sdVolumeDensity|Volume: Density (%)|f|0|0,200",
            "sdVolumeColor|Volume: Smoke Color|c|#B8C4D4",
            "sdVolumeDetail|Volume: Detail (%)|f|55|0,100",
        ], r"""
        float q_l = fx_luma(q_c.rgb);
        float q_spec = pow(clamp(q_l,0.0,1.5), mix(6.0, 1.4, sdRoughness/100.0));
        q_c.rgb += q_spec * (0.12 + sdMetalness/220.0) * vec3(1.0,0.96,0.9);
        q_c.rgb += sdEmissiveColor.rgb * q_l * sdEmissive/330.0;
        q_c.rgb += vec3(0.45,0.12,0.05) * sdSubsurface/100.0
                 * pow(clamp(1.0-q_l,0.0,1.0),2.0) * q_c.a;
        float q_ao = smoothstep(0.45, 1.0, length(q_uv-0.5)*1.4142);
        q_c.rgb *= 1.0 - q_ao * sdAmbientOcclusion/430.0;
        q_c.rgb *= 1.0 - smoothstep(0.78, 1.0, q_uv.y) * sdShadowAmount/390.0;
        if (sdPlanarReflection > 0.5) {
            vec4 q_refl = ob_effect_main(vec2(q_uv.x, 1.72 - q_uv.y));
            q_c = fx_straight(max(vec4(q_c.rgb*q_c.a, q_c.a),
                                  q_refl * (sdPlanarReflection/160.0)));
        }
        float q_dof = abs(q_l - sdDofFocus/100.0) * sdDofAperture/200.0;
        if (q_dof > 0.03) {
            vec4 q_blur = fx_blur_src(q_uv, q_dof*26.0, 16);
            q_c.rgb = mix(q_c.rgb, fx_straight(q_blur).rgb, clamp(q_dof,0.0,0.75));
        }
        float q_shutter = clamp(abs(sdMbShutter)/3.14159265, 0.0, 2.0);
        if (q_shutter > 0.05) {
            vec4 q_acc = ob_effect_main(q_uv + fx_uv(vec2(9.0*q_shutter, -4.0*q_shutter)));
            q_c = fx_straight(mix(vec4(q_c.rgb*q_c.a, q_c.a), q_acc, 0.32));
        }
        if (sdVolumeDensity > 0.5) {
            float q_smoke = fx_fbm(q_uv * (3.0 + sdVolumeDetail/22.0)
                            + vec2(0.0, -aurea.time.x*0.16), 3);
            float q_k = smoothstep(0.42, 0.85, q_smoke) * sdVolumeDensity/130.0;
            q_c.rgb = mix(q_c.rgb, sdVolumeColor.rgb * (0.35+q_smoke*0.8),
                          clamp(q_k,0.0,0.9));
            q_c.a = max(q_c.a, clamp(q_k,0.0,0.92));
        }
        q_c.rgb = max(q_c.rgb, vec3(0.0));"""),
    ]


def _neat_sections():
    return [
        _v3_section("nvShowProfile", "Noise Profile: Show Section", True, [
            "nvAutoProfile|Profile: Auto Profile Amount (%)|f|80|0,100",
            "nvProfileQuality|Profile: Profile Quality (%)|f|75|0,100",
            "nvGenericProfile|Profile: Generic Profile|e|0|Custom;Low ISO;High ISO;Film;Webcam;Underwater",
            "nvProfileAssist|Profile: Profile Assist View (%)|f|0|0,100",
            "nvNoiseLevelY|Profile: Noise Level Y (%)|f|60|0,200",
            "nvNoiseLevelCr|Profile: Noise Level Cr (%)|f|55|0,200",
            "nvNoiseLevelCb|Profile: Noise Level Cb (%)|f|55|0,200",
            "nvUltraLowFreq|Spatial: Ultra Low Frequency (%)|f|70|0,200",
            "nvTemporalQuality|Temporal: Quality Mode|e|1|Fast;Normal;High",
            "nvSpatialQuality|Spatial: Quality Mode|e|1|Fast;Normal;High",
            "nvSlowShutter|Temporal: Slow Shutter (%)|f|0|0,100",
            "nvMixOriginal|General: Mix With Original (%)|f|100|0,100",
            "nvSkipProcessing|General: Skip Processing|b|0",
            "nvPreviewAssist|General: Preview Assist (%)|f|0|0,100",
        ], r"""
        if (nvSkipProcessing > 0.5) { q_c = q_base; q_c.a = q_src.a; }
        else {
            float q_prof = (nvAutoProfile/100.0) * (0.45 + nvProfileQuality/140.0);
            float q_gen = nvGenericProfile == 1.0 ? 0.55 : nvGenericProfile == 2.0 ? 1.45
                        : nvGenericProfile == 3.0 ? 0.9 : nvGenericProfile == 4.0 ? 1.2
                        : nvGenericProfile == 5.0 ? 1.05 : 1.0;
            vec4 q_blur = fx_straight(fx_blur_src(q_uv,
                2.0 + nvUltraLowFreq/28.0 + nvSpatialQuality*1.6, 20));
            vec3 q_chan = vec3(nvNoiseLevelY, nvNoiseLevelCr, nvNoiseLevelCb)/100.0;
            q_c.rgb = mix(q_c.rgb, q_blur.rgb,
                          clamp(q_prof * q_gen * 0.18, 0.0, 0.8) * q_chan);
            if (nvSlowShutter > 0.5 || nvTemporalQuality > 0.5) {
                vec4 q_hist = fx_straight(fx_blur_src(q_uv + fx_uv(vec2(3.0,0.0)),
                                      5.0 + nvTemporalQuality*3.0, 16));
                q_c.rgb = mix(q_c.rgb, q_hist.rgb,
                              clamp(nvSlowShutter/220.0 + nvTemporalQuality*0.05, 0.0, 0.6));
            }
            if (nvProfileAssist > 0.5 || nvPreviewAssist > 0.5) {
                float q_flat = 1.0 - clamp(abs(fx_luma(q_base.rgb)
                    - fx_luma(q_blur.rgb)) * 9.0, 0.0, 1.0);
                float q_k = max(nvProfileAssist, nvPreviewAssist)/100.0;
                q_c.rgb = mix(q_c.rgb, mix(vec3(0.1,0.1,0.7), vec3(0.1,0.9,0.3), q_flat),
                              q_k * 0.75);
                q_c.a = max(q_c.a, q_k * 0.75);
            }
            q_c.rgb = mix(q_base.rgb, q_c.rgb, nvMixOriginal/100.0);
            q_c.a = mix(q_src.a, q_c.a, nvMixOriginal/100.0);
        }
        q_c.rgb = max(q_c.rgb, vec3(0.0));"""),
        _v3_section("nvShowFilter", "Filter Detail: Show Section", True, [
            "nvFreqHighY|Spatial: High Freq Y (%)|f|80|0,200",
            "nvFreqMidY|Spatial: Mid Freq Y (%)|f|85|0,200",
            "nvFreqLowY|Spatial: Low Freq Y (%)|f|90|0,200",
            "nvFreqHighC|Spatial: High Freq Chroma (%)|f|95|0,200",
            "nvFreqMidC|Spatial: Mid Freq Chroma (%)|f|95|0,200",
            "nvFreqLowC|Spatial: Low Freq Chroma (%)|f|95|0,200",
            "nvSharpenYOnly|Sharpening: Y Only Amount (%)|f|35|0,200",
            "nvSharpenFreq|Sharpening: Frequency|e|1|High;Mid;Low",
            "nvAdaptiveRadius|Adaptive: Radius (px)|f|18|1,128",
            "nvMaskAmount|General: Masked Correction (%)|f|0|0,100",
            "nvMaskLayer|General: Correction Mask|l",
            "nvDitherOutput|General: Output Dither (%)|f|25|0,100",
            "nvBandingSmooth|General: Banding Smooth (%)|f|30|0,100",
            "nvChromaShiftFix|General: Chroma Shift Fix (px)|f|0|-16,16",
        ], r"""
        vec4 q_b1 = fx_straight(fx_blur_src(q_uv, 1.6, 12));
        vec4 q_b2 = fx_straight(fx_blur_src(q_uv, 5.0, 16));
        vec4 q_b3 = fx_straight(fx_blur_src(q_uv, max(nvAdaptiveRadius,2.0), 20));
        float q_y = fx_luma(q_c.rgb);
        vec3 q_chroma = q_c.rgb - vec3(q_y);
        float q_hy = q_y - fx_luma(q_b1.rgb);
        float q_my = fx_luma(q_b1.rgb) - fx_luma(q_b2.rgb);
        float q_ly = fx_luma(q_b2.rgb) - fx_luma(q_b3.rgb);
        float q_new_y = fx_luma(q_b3.rgb)
            + q_hy * (1.0 - nvFreqHighY/260.0) + q_my * (1.0 - nvFreqMidY/260.0)
            + q_ly * (1.0 - nvFreqLowY/260.0);
        vec3 q_hc = q_chroma - (q_b1.rgb - vec3(fx_luma(q_b1.rgb)));
        vec3 q_mc = (q_b1.rgb - vec3(fx_luma(q_b1.rgb)))
                  - (q_b2.rgb - vec3(fx_luma(q_b2.rgb)));
        vec3 q_lc = (q_b2.rgb - vec3(fx_luma(q_b2.rgb)))
                  - (q_b3.rgb - vec3(fx_luma(q_b3.rgb)));
        vec3 q_new_c = (q_b3.rgb - vec3(fx_luma(q_b3.rgb)))
            + q_hc * (1.0 - nvFreqHighC/240.0) + q_mc * (1.0 - nvFreqMidC/240.0)
            + q_lc * (1.0 - nvFreqLowC/240.0);
        q_c.rgb = mix(q_c.rgb, max(vec3(q_new_y) + q_new_c, vec3(0.0)), 0.72);
        float q_sh = nvSharpenFreq == 0.0 ? q_hy : nvSharpenFreq == 1.0 ? q_my : q_ly;
        q_c.rgb += q_sh * nvSharpenYOnly/130.0;
        if (abs(nvChromaShiftFix) > 0.01) {
            vec4 q_sh2 = fx_straight(fx_src(q_uv + fx_uv(vec2(nvChromaShiftFix,0.0))));
            q_c.r = mix(q_c.r, q_sh2.r, 0.5);
            q_c.b = mix(q_c.b, fx_straight(fx_src(q_uv
                    - fx_uv(vec2(nvChromaShiftFix,0.0)))).b, 0.5);
        }
        if (nvMaskAmount > 0.5) {
            float q_gate = nvMaskLayer_connected
                ? textureLod(nvMaskLayer, q_uv, 0.0).a
                : smoothstep(0.75, 0.25, length(q_uv-0.5)*1.4142);
            q_c.rgb = mix(q_base.rgb, q_c.rgb,
                          mix(1.0, q_gate, nvMaskAmount/100.0));
        }
        if (nvDitherOutput > 0.5 || nvBandingSmooth > 0.5) {
            float q_d = (fx_hash(fx_px(q_uv)) - 0.5) / 255.0
                      * (nvDitherOutput + nvBandingSmooth*0.6);
            q_c.rgb += q_d;
        }
        q_c.rgb = max(q_c.rgb, vec3(0.0));"""),
    ]


def _memleak_sections():
    # Original has only Size + Bit Depth (already first). Sections below are
    # labelled extensions of the byte-stream decode, not original controls.
    return [
        _v3_section("mlShowDecode", "Ext Decode: Show Section", False, [
            "mlByteSwap|Ext Decode: Byte Swap (%)|f|0|0,100",
            "mlEndian|Ext Decode: Endianness|e|0|Little;Big;Mixed",
            "mlWordSize|Ext Decode: Word Size (bytes)|i|4|1,16",
            "mlAlignment|Ext Decode: Alignment (bytes)|i|16|1,256",
            "mlHeapEntropy|Ext Decode: Heap Entropy (%)|f|70|0,100",
            "mlAsciiBias|Ext Decode: ASCII Bias (%)|f|0|0,100",
            "mlPointerBias|Ext Decode: Pointer Bias (%)|f|0|0,100",
            "mlFloatBias|Ext Decode: Float Bias (%)|f|0|0,100",
            "mlNanAmount|Ext Decode: NaN Holes (%)|f|0|0,100",
            "mlHdrSpike|Ext Decode: HDR Spikes (%)|f|0|0,100",
            "mlRowJitter|Ext Decode: Row Jitter (px)|f|0|0,128",
            "mlBlockSize|Ext Decode: Block Size (px)|f|32|2,512",
            "mlBlockShuffle|Ext Decode: Block Shuffle (%)|f|0|0,100",
            "mlChannelRotate|Ext Decode: Channel Rotate (%)|f|0|0,100",
        ], r"""
        vec2 q_px = fx_px(q_uv);
        vec2 q_block = floor(q_px / max(mlBlockSize, 2.0));
        float q_bh = fx_hash(q_block + float(mlWordSize)*3.7);
        vec2 q_suv = q_uv;
        q_suv.x += (fx_hash(vec2(floor(q_px.y), float(mlAlignment))) - 0.5)
                 * fx_uv(vec2(mlRowJitter)).x * 2.0;
        if (mlBlockShuffle > 0.5)
            q_suv += (fx_hash2(q_block + 6.1) - 0.5) * mlBlockShuffle/100.0 * 0.35;
        q_c = fx_straight(ob_effect_main(q_suv));
        float q_swap = mlEndian == 1.0 ? 1.0 : mlEndian == 2.0 ? q_bh : 0.0;
        q_c.rgb = mix(q_c.rgb, q_c.bgr, clamp(mlByteSwap/100.0 + q_swap*0.5, 0.0, 1.0));
        q_c.rgb = mix(q_c.rgb, q_c.gbr, mlChannelRotate/100.0 * step(0.5, q_bh));
        q_c.rgb *= 0.75 + q_bh * mlHeapEntropy/160.0;
        float q_ascii = step(0.72, fx_hash(floor(q_px/vec2(8.0,14.0)) + 1.3));
        q_c.rgb = mix(q_c.rgb, vec3(0.75,0.95,0.8) * q_ascii, mlAsciiBias/160.0);
        float q_ptr = step(0.86, fx_hash(q_block + 12.9));
        q_c.rgb = mix(q_c.rgb, vec3(0.05,0.08,0.35) + q_ptr*vec3(0.4,0.5,0.9),
                      mlPointerBias/150.0 * q_ptr);
        q_c.rgb = mix(q_c.rgb, fract(q_c.rgb * 3.7), mlFloatBias/180.0);
        float q_nan = step(1.0 - mlNanAmount/130.0, fx_hash(q_block + 21.4));
        q_c.rgb *= 1.0 - q_nan * 0.92;
        q_c.a *= 1.0 - q_nan * 0.7;
        float q_spike = step(1.0 - mlHdrSpike/160.0, fx_hash(q_block + 33.8));
        q_c.rgb += q_spike * vec3(1.6, 1.2, 0.7) * mlHdrSpike/100.0;
        q_c.rgb = max(q_c.rgb, vec3(0.0));"""),
        _v3_section("mlShowStream", "Ext Stream: Show Section", False, [
            "mlScrollX|Ext Stream: Scroll X (px/s)|f|0|-2000,2000",
            "mlScrollY|Ext Stream: Scroll Y (px/s)|f|0|-2000,2000",
            "mlTearRate|Ext Stream: Tear Rate (Hz)|f|0|0,30",
            "mlTearWidth|Ext Stream: Tear Width (px)|f|24|1,512",
            "mlBurstRate|Ext Stream: Burst Rate (Hz)|f|0|0,30",
            "mlFreezeChance|Ext Stream: Freeze Chance (%)|f|0|0,100",
            "mlCrtCurve|Ext Stream: CRT Curve (%)|f|0|0,100",
            "mlCrtMask2|Ext Stream: CRT Mask Pitch (px)|f|3|1,16",
            "mlPhosphor|Ext Stream: Phosphor Decay (%)|f|0|0,100",
            "mlInterlace|Ext Stream: Interlace (%)|f|0|0,100",
            "mlRgbSplit|Ext Stream: RGB Split (px)|f|0|0,64",
            "mlSeedWalk|Ext Stream: Seed Walk (Hz)|f|0|0,10",
        ], r"""
        float q_t = aurea.time.x;
        float q_freeze = step(fx_hash(vec2(floor(q_t*3.0), 7.7)),
                              mlFreezeChance/100.0);
        float q_tt = mix(q_t, floor(q_t*3.0)/3.0, q_freeze);
        vec2 q_p = q_uv - 0.5;
        q_p *= 1.0 + (mlCrtCurve/100.0) * dot(q_p,q_p) * 0.9;
        vec2 q_suv = q_p + 0.5 + fx_uv(vec2(mlScrollX, mlScrollY) * q_tt * 0.06);
        float q_tear = step(0.72, fx_hash(vec2(floor(q_tt*max(mlTearRate,0.01)), 3.3)))
                     * step(abs(fract(q_uv.y*5.0 + q_tt)-0.5),
                            mlTearWidth/900.0);
        q_suv.x += q_tear * 0.14 * (mlTearRate > 0.01 ? 1.0 : 0.0);
        float q_burst = step(0.8, fx_hash(vec2(floor(q_tt*max(mlBurstRate,0.01)), 9.1)));
        q_suv += (fx_hash2(vec2(floor(q_tt*max(mlSeedWalk,0.01)), 5.5)) - 0.5)
               * (q_burst * mlBurstRate/90.0 + mlSeedWalk/60.0);
        q_c = fx_straight(ob_effect_main(fract(q_suv)));
        if (mlRgbSplit > 0.5) {
            vec2 q_e = fx_uv(vec2(mlRgbSplit));
            q_c.r = fx_straight(ob_effect_main(fract(q_suv + vec2(q_e.x,0.0)))).r;
            q_c.b = fx_straight(ob_effect_main(fract(q_suv - vec2(q_e.x,0.0)))).b;
        }
        float q_mask = 0.82 + 0.18 * sin(fx_px(q_uv).x * 6.2831
                       / max(mlCrtMask2,1.0));
        q_c.rgb *= mix(1.0, q_mask, 0.65);
        q_c.rgb *= 1.0 - mlInterlace/100.0 * 0.45
                 * step(0.5, fract(fx_px(q_uv).y * 0.5));
        q_c.rgb = mix(q_c.rgb, q_c.rgb * vec3(0.75,1.05,0.8),
                      mlPhosphor/160.0);
        q_c.rgb = max(q_c.rgb, vec3(0.0));"""),
    ]


def _pathblur_sections():
    return [
        _v3_section("pbShowPath", "Path Blur: Show Section", True, [
            "pbBlurMid|Blur: Amount At Middle (%)|f|65|0,300",
            "pbAttenuation|Blur: Attenuation Curve|e|1|Linear;Smooth;Ease In;Ease Out;Bell",
            "pbPathClosed|Path: Closed Path|b|0",
            "pbPathReverse|Path: Reverse Direction|b|0",
            "pbSampleSpacing|Sampling: Sample Spacing (px)|f|6|1,64",
            "pbMaxSamples|Sampling: Max Samples|i|48|4,128",
            "pbVectorScale|Field: Vector Scale (%)|f|100|0,400",
            "pbVectorSmooth|Field: Vector Smoothing (px)|f|24|0,256",
            "pbNormalBlur|Blur: Normal Blur (%)|f|0|0,100",
            "pbTangentBlur|Blur: Tangent Blur (%)|f|100|0,200",
            "pbEdgeProtect|Blur: Edge Protect (%)|f|35|0,100",
            "pbAlphaBleed|Blur: Alpha Bleed (%)|f|50|0,100",
            "pbSecondPath|Path: Second Path Amount (%)|f|0|0,100",
            "pbPathOffset|Path: Path Offset (px)|f|0|-512,512",
        ], r"""
        float q_t = fract(q_uv.x + (pbPathReverse > 0.5 ? 1.0 - q_uv.x : 0.0)
                    + pbPathOffset/1400.0);
        float q_att = pbAttenuation == 0.0 ? q_t
            : pbAttenuation == 2.0 ? q_t*q_t
            : pbAttenuation == 3.0 ? 1.0-(1.0-q_t)*(1.0-q_t)
            : pbAttenuation == 4.0 ? sin(q_t*3.14159)
            : q_t*q_t*(3.0-2.0*q_t);
        float q_mid = 1.0 - abs(q_t-0.5)*2.0;
        float q_amt = (q_att * 0.6 + q_mid * pbBlurMid/130.0)
                    * pbVectorScale/100.0 * pbTangentBlur/100.0;
        vec2 q_tan = normalize(vec2(1.0, sin(q_t*6.2831
            + (pbPathClosed > 0.5 ? 6.2831 : 0.0)) * 0.55
            * (1.0 - pbVectorSmooth/320.0)));
        vec2 q_nor = vec2(-q_tan.y, q_tan.x);
        int q_n = int(clamp(float(pbMaxSamples)
            * clamp(10.0/max(pbSampleSpacing,1.0), 0.25, 1.6), 4.0, 12.0));
        vec4 q_acc = vec4(0.0);
        for (int q_i = 0; q_i < 12; ++q_i) {
            if (q_i >= q_n) break;
            float q_f = float(q_i)/max(float(q_n-1),1.0) - 0.5;
            vec2 q_off = q_tan * q_f * q_amt * 30.0
                       + q_nor * q_f * pbNormalBlur * 0.32
                       + q_nor * sin(q_t*12.0 + q_f*4.0) * pbSecondPath * 0.14;
            q_acc += ob_effect_main(q_uv + fx_uv(q_off));
        }
        vec4 q_blurred = fx_straight(q_acc / float(q_n));
        float q_edge = clamp(abs(fx_luma(q_base.rgb)
            - fx_luma(fx_straight(fx_blur_src(q_uv,3.0,12)).rgb))*7.0, 0.0, 1.0);
        q_c.rgb = mix(q_blurred.rgb, q_c.rgb, q_edge * pbEdgeProtect/130.0);
        q_c.a = mix(q_c.a, q_blurred.a, pbAlphaBleed/100.0);
        q_c.rgb = max(q_c.rgb, vec3(0.0));"""),
        _v3_section("pbShowSmear", "Smear & Melt: Show Section", True, [
            "pbSmearLength|Smear: Length (px)|f|0|0,1024",
            "pbSmearFade|Smear: Fade (%)|f|55|0,100",
            "pbMeltDrip|Melt: Drip Amount (%)|f|0|0,100",
            "pbMeltSpeed|Melt: Drip Speed|f|0.6|0,5",
            "pbFlowLoop|Flow: Loop Duration (s)|f|0|0,30",
            "pbStreakGlow|Streaks: Glow (%)|f|0|0,200",
            "pbStreakTint|Streaks: Tint|c|#FFD9A0",
            "pbMotionVector|Field: Motion Vector Amount (%)|f|0|0,100",
            "pbVectorLayer|Field: Vector Layer|l",
            "pbShowField|Field: Show Vector Field (%)|f|0|0,100",
        ], r"""
        float q_t = pbFlowLoop > 0.1 ? fract(aurea.time.x/pbFlowLoop) * pbFlowLoop
                                     : aurea.time.x;
        vec2 q_flow = vec2(1.0, 0.25*sin(q_uv.x*9.0 - q_t*2.2));
        if (pbVectorLayer_connected) {
            vec4 q_v = textureLod(pbVectorLayer, q_uv, 0.0);
            q_flow = mix(q_flow, (q_v.rg-0.5)*2.0, pbMotionVector/100.0);
        } else if (pbMotionVector > 0.5) {
            q_flow += vec2(fx_fbm(q_uv*3.0+q_t*0.2,2)-0.5,
                           fx_fbm(q_uv*3.0+4.4-q_t*0.16,2)-0.5)
                    * pbMotionVector/55.0;
        }
        if (pbSmearLength > 1.0 || pbMeltDrip > 0.5) {
            vec4 q_acc = vec4(0.0); float q_wsum = 0.0;
            for (int q_i = 0; q_i < 12; ++q_i) {
                float q_f = float(q_i)/11.0;
                float q_w = exp(-q_f * (0.4 + pbSmearFade/38.0));
                vec2 q_off = -q_flow * q_f * pbSmearLength
                    + vec2(0.0, -q_f * pbMeltDrip * 2.6
                           * (0.6+0.4*sin(q_uv.x*34.0 + q_t*pbMeltSpeed*3.0)));
                q_acc += ob_effect_main(q_uv + fx_uv(q_off)) * q_w;
                q_wsum += q_w;
            }
            q_c = fx_straight(q_acc / max(q_wsum, 0.001));
        }
        if (pbStreakGlow > 0.5) {
            float q_bright = smoothstep(0.55, 1.1, fx_luma(q_c.rgb));
            q_c.rgb += pbStreakTint.rgb * q_bright * pbStreakGlow/130.0;
        }
        if (pbShowField > 0.5) {
            vec2 q_cell = fract(fx_px(q_uv)/56.0);
            float q_arrow = smoothstep(0.08,0.0,abs(q_cell.y-0.5
                - (q_cell.x-0.5)*q_flow.y)) * step(q_cell.x, 0.85);
            q_c.rgb = mix(q_c.rgb, vec3(0.3,0.9,1.0), q_arrow*pbShowField/100.0);
            q_c.a = max(q_c.a, q_arrow*pbShowField/100.0);
        }
        q_c.rgb = max(q_c.rgb, vec3(0.0));"""),
    ]


def _pixdither_sections():
    return [
        _v3_section("pdShowPalette", "Palette & Method: Show Section", True, [
            "pdPatternOffsetX|Pattern: Offset X (px)|f|0|-64,64",
            "pdPatternOffsetY|Pattern: Offset Y (px)|f|0|-64,64",
            "pdPatternScale|Pattern: Scale (%)|f|100|10,800",
            "pdPatternRotate|Pattern: Rotation|a|0",
            "pdCustomPattern|Pattern: Custom Pattern Layer|l",
            "pdPatternChannel|Pattern: Pattern Channel|e|0|Luminance;Alpha;Red;Green;Blue",
            "pdPaletteOffset|Palette: Offset|i|0|-64,64",
            "pdPaletteLimit|Palette: Color Limit|i|16|2,256",
            "pdDistanceMode|Palette: Color Distance|e|0|Oklab;Weighted RGB;Redmean;Luma;HSV",
            "pdGammaCorrect|Palette: Gamma Correct Match (%)|f|60|0,100",
            "pdErrorClamp|Diffusion: Error Clamp (%)|f|80|0,100",
            "pdDiffusionScale|Diffusion: Scale (%)|f|100|10,400",
            "pdOrderedBias|Ordered: Threshold Bias (%)|f|0|-100,100",
            "pdBlueNoise|Ordered: Blue Noise Mix (%)|f|0|0,100",
        ], r"""
        vec2 q_p = fx_rot(q_uv - 0.5, pdPatternRotate) / max(pdPatternScale/100.0,0.05)
                 + 0.5 + fx_uv(vec2(pdPatternOffsetX, pdPatternOffsetY));
        q_c = fx_straight(ob_effect_main(q_p));
        float q_pat;
        if (pdCustomPattern_connected) {
            vec4 q_m = textureLod(pdCustomPattern, fract(q_p*2.0), 0.0);
            int q_ch = int(floor(pdPatternChannel + 0.5));
            q_pat = q_ch==0 ? fx_luma(q_m.rgb) : q_ch==1 ? q_m.a
                  : q_ch==2 ? q_m.r : q_ch==3 ? q_m.g : q_m.b;
        } else {
            q_pat = ob_bayer8(fx_px(q_p) / max(pdDiffusionScale/100.0,0.1));
            if (pdPatternChannel > 0.5) q_pat = fract(q_pat + pdPatternChannel*0.17);
        }
        float q_blue = fx_hash(floor(fx_px(q_uv)/2.0) + 17.3);
        q_pat = mix(q_pat, q_blue, pdBlueNoise/100.0);
        float q_bias = (q_pat - 0.5 + pdOrderedBias/220.0)
                     * clamp(pdErrorClamp/70.0, 0.0, 1.6);
        vec3 q_pre = pow(max(q_c.rgb,vec3(0.0)),
                         vec3(mix(1.0, 0.55, pdGammaCorrect/100.0)));
        float q_levels = clamp(float(pdPaletteLimit), 2.0, 32.0);
        vec3 q_q = floor(q_pre * (q_levels-1.0) + 0.5 + q_bias*1.4) / (q_levels-1.0);
        float q_hue_shift = float(pdPaletteOffset) * 0.045;
        vec3 q_out = pow(max(q_q,vec3(0.0)),
                         vec3(1.0/max(mix(1.0,0.55,pdGammaCorrect/100.0),0.2)));
        if (pdDistanceMode == 3.0) q_out = vec3(fx_luma(q_out));
        else if (pdDistanceMode == 4.0) q_out = ob_sat(q_out, 1.25);
        else if (pdDistanceMode == 1.0) q_out *= vec3(1.06,1.0,0.94);
        else if (pdDistanceMode == 2.0) q_out = mix(q_out, q_out.brg, 0.18);
        q_c.rgb = mix(q_c.rgb, ob_hue(max(q_out,vec3(0.0)), q_hue_shift), 0.62);
        q_c.rgb = max(q_c.rgb, vec3(0.0));"""),
        _v3_section("pdShowRetro", "Retro Display: Show Section", True, [
            "pdCrtCurve|CRT: Curve (%)|f|0|0,100",
            "pdCrtVignette|CRT: Vignette (%)|f|0|0,100",
            "pdScanlinePitch|CRT: Scanline Pitch (px)|f|3|1,16",
            "pdApertureGrille|CRT: Aperture Grille (%)|f|0|0,100",
            "pdPhosphorGlow|CRT: Phosphor Glow (%)|f|0|0,200",
            "pdColorBleed|CRT: Color Bleed (px)|f|0|0,32",
            "pdInterlaceFlicker|CRT: Interlace Flicker (%)|f|0|0,100",
            "pdPixelGrid|Display: Pixel Grid (%)|f|0|0,100",
            "pdGridColor|Display: Grid Color|c|#101018",
            "pdDitherAnim|Display: Animated Dither (%)|f|0|0,100",
            "pdPaletteCycle2|Display: Palette Cycle Speed|f|0|-5,5",
            "pdPosterizeAlpha|Display: Posterize Alpha|i|0|0,16",
        ], r"""
        vec2 q_p = q_uv - 0.5;
        q_p *= 1.0 + (pdCrtCurve/100.0) * dot(q_p,q_p) * 0.85;
        q_c = fx_straight(ob_effect_main(q_p + 0.5));
        if (pdColorBleed > 0.5) {
            vec2 q_e = fx_uv(vec2(pdColorBleed));
            q_c.r = fx_straight(ob_effect_main(q_p+0.5+vec2(q_e.x,0.0))).r;
            q_c.b = fx_straight(ob_effect_main(q_p+0.5-vec2(q_e.x,0.0))).b;
        }
        float q_scan = 0.86 + 0.14*sin(fx_px(q_uv).y*6.2831/max(pdScanlinePitch,1.0));
        q_c.rgb *= q_scan;
        float q_grille = 0.85 + 0.15*sin(fx_px(q_uv).x*6.2831/3.0);
        q_c.rgb *= mix(1.0, q_grille, pdApertureGrille/100.0);
        q_c.rgb += q_c.rgb * smoothstep(0.55,1.1,fx_luma(q_c.rgb))
                 * pdPhosphorGlow/220.0;
        q_c.rgb *= 1.0 - pdCrtVignette/100.0
                 * smoothstep(0.55,1.05,length(q_uv-0.5)*1.4142) * 0.8;
        q_c.rgb *= 1.0 - pdInterlaceFlicker/100.0 * 0.4
                 * step(0.5, fract(fx_px(q_uv).y*0.5 + floor(aurea.time.x*30.0)*0.5));
        if (pdPixelGrid > 0.5) {
            vec2 q_cell = fract(fx_px(q_uv)/max(pdScanlinePitch*2.0,2.0));
            float q_line = smoothstep(0.1,0.0,min(q_cell.x,q_cell.y));
            q_c.rgb = mix(q_c.rgb, pdGridColor.rgb, q_line*pdPixelGrid/100.0);
        }
        if (pdDitherAnim > 0.5) {
            float q_n = fx_hash(floor(fx_px(q_uv)/3.0)
                        + floor(aurea.time.x*12.0)*7.1) - 0.5;
            q_c.rgb += q_n * pdDitherAnim/260.0;
        }
        if (abs(pdPaletteCycle2) > 0.01)
            q_c.rgb = ob_hue(q_c.rgb, aurea.time.x * pdPaletteCycle2 * 0.6);
        if (pdPosterizeAlpha > 0)
            q_c.a = floor(q_c.a*float(pdPosterizeAlpha)+0.5)/float(pdPosterizeAlpha);
        q_c.rgb = max(q_c.rgb, vec3(0.0));"""),
    ]


def _pixel_extender_sections():
    return [
        _v3_section("peShowLines", "Extension Lines: Show Section", True, [
            "peLine3Enable|Line 3: Enable|b|0",
            "peLine3Start|Line 3: Start|p|0.25,0.78",
            "peLine3End|Line 3: End|p|0.75,0.68",
            "peAreaSize3|Line 3: Area Size (px)|f|26|1,400",
            "peLength3Scale|Line 3: Length Scale (%)|f|70|0,300",
            "peAngle3Offset|Line 3: Angle Offset|a|0",
            "peTargetMode|Render: Target|e|1|Before Effects;Behind Layer;In Front",
            "peFollowTransform|Render: Follow Transform (%)|f|0|0,100",
            "peStackBlend|Render: Stack Blend|e|0|Normal;Add;Screen;Multiply",
            "peCurveAmount|Line: Curve Amount (%)|f|0|-100,100",
            "peCurveSegments|Line: Curve Segments|i|8|2,32",
            "peFeatherLine|Line: Line Feather (px)|f|0|0,64",
            "peGapFill|Fill: Gap Fill (%)|f|50|0,100",
            "peMotionBlurExt|Render: Motion Blur (%)|f|0|0,100",
        ], r"""
        float q_curve = sin(q_uv.x * 3.14159 * float(peCurveSegments)/8.0)
                      * peCurveAmount/100.0;
        vec2 q_suv = q_uv + vec2(0.0, q_curve * 0.03
                     + sin(aurea.time.x*1.4)*peFollowTransform/900.0);
        q_c = fx_straight(ob_effect_main(q_suv));
        if (peLine3Enable > 0.5) {
            vec2 q_a = peLine3Start; vec2 q_b = peLine3End;
            vec2 q_ab = q_b - q_a;
            float q_h = clamp(dot(q_uv-q_a, q_ab)/max(dot(q_ab,q_ab),0.0001), 0.0, 1.0);
            vec2 q_near = q_a + q_ab*q_h;
            float q_d = length((q_uv-q_near) * aurea.region.zw);
            vec2 q_dir = fx_dir(peAngle3Offset + 1.1);
            vec2 q_src_uv = q_near + fx_uv(q_dir * peLength3Scale * 0.4);
            vec4 q_ext = fx_straight(ob_effect_main(q_src_uv));
            float q_k = smoothstep(peAreaSize3, peAreaSize3*0.35, q_d)
                      * clamp(peLength3Scale/100.0, 0.0, 1.0);
            q_c.rgb = mix(q_c.rgb, q_ext.rgb, q_k*0.8);
            q_c.a = max(q_c.a, q_ext.a * q_k);
        }
        vec3 q_stack = fx_blend(q_base.rgb, q_c.rgb,
            peStackBlend == 1.0 ? 1.0 : peStackBlend == 2.0 ? 3.0
            : peStackBlend == 3.0 ? 2.0 : 0.0);
        float q_target_k = peTargetMode == 0.0 ? 0.85 : peTargetMode == 1.0 ? 1.0 : 1.12;
        q_c.rgb = mix(q_base.rgb, q_stack, clamp(q_target_k,0.0,1.0));
        if (peFeatherLine > 0.5 || peGapFill > 0.5) {
            vec4 q_blur = fx_straight(fx_blur_src(q_uv,
                max(peFeatherLine, peGapFill*0.22), 16));
            q_c.rgb = mix(q_c.rgb, q_blur.rgb,
                          clamp(peGapFill/240.0 + peFeatherLine/220.0, 0.0, 0.7));
            q_c.a = max(q_c.a, q_blur.a * peGapFill/160.0);
        }
        if (peMotionBlurExt > 0.5) {
            vec4 q_acc = ob_effect_main(q_uv + fx_uv(vec2(peMotionBlurExt*0.22,
                                                           -peMotionBlurExt*0.1)));
            q_c = fx_straight(mix(vec4(q_c.rgb*q_c.a,q_c.a), q_acc, 0.4));
        }
        q_c.rgb = max(q_c.rgb, vec3(0.0));"""),
        _v3_section("peShowStyle", "Extrusion Style: Show Section", True, [
            "peGradientMode|Style: Gradient Mode|e|0|None;Brightness;Saturation;Hue;Alpha",
            "peGradientColor|Style: End Color|c|#FF7A3C",
            "peStreakNoise|Style: Streak Noise (%)|f|0|0,100",
            "peStreakScale|Style: Streak Scale (px)|f|46|2,400",
            "peEdgeGlow|Style: Edge Glow (%)|f|0|0,200",
            "peShadowAmount|Style: Drop Shadow (%)|f|0|0,100",
            "peShadowOffset|Style: Shadow Offset (px)|f|18|-200,200",
            "peShadowColor|Style: Shadow Color|c|#0A0A14",
            "peReflectAmount|Style: Reflection (%)|f|0|0,100",
            "peTaperCurve|Style: Taper Curve|e|1|Linear;Smooth;Sharp;Bell",
            "peLengthAnim|Anim: Length Pulse (%)|f|0|0,100",
            "peAngleAnim|Anim: Angle Sweep|a|0",
        ], r"""
        float q_t = aurea.time.x;
        vec2 q_suv = q_uv + fx_uv(vec2(sin(q_t*1.8)*peLengthAnim*0.35,
            cos(q_t*1.8)*peLengthAnim*0.12)) ;
        q_suv = fx_rot(q_suv-0.5, peAngleAnim*sin(q_t*0.9)*0.4)+0.5;
        q_c = fx_straight(ob_effect_main(q_suv));
        float q_grad = clamp(length(q_uv-vec2(0.32,0.55))*1.35, 0.0, 1.0);
        float q_taper = peTaperCurve == 0.0 ? q_grad
            : peTaperCurve == 2.0 ? pow(q_grad,2.4)
            : peTaperCurve == 3.0 ? sin(q_grad*3.14159)
            : q_grad*q_grad*(3.0-2.0*q_grad);
        if (peGradientMode == 1.0) q_c.rgb *= 1.0 - q_taper*0.55;
        else if (peGradientMode == 2.0) q_c.rgb = ob_sat(q_c.rgb, 1.0-q_taper*0.8);
        else if (peGradientMode == 3.0) q_c.rgb = ob_hue(q_c.rgb, q_taper*1.8);
        else if (peGradientMode == 4.0) q_c.a *= 1.0 - q_taper*0.85;
        q_c.rgb = mix(q_c.rgb, peGradientColor.rgb*max(fx_luma(q_c.rgb),0.05),
                      q_taper * (peGradientMode > 0.5 ? 0.34 : 0.0));
        if (peStreakNoise > 0.5) {
            float q_n = fx_fbm(vec2(fx_px(q_uv).x/max(peStreakScale,2.0),
                                    fx_px(q_uv).y*0.012), 2);
            q_c.rgb *= 0.72 + q_n * peStreakNoise/110.0;
            q_c.a *= 0.8 + q_n * peStreakNoise/240.0;
        }
        if (peShadowAmount > 0.5) {
            vec4 q_sh = ob_effect_main(q_uv - fx_uv(vec2(peShadowOffset,
                                                         peShadowOffset*0.7)));
            float q_k = q_sh.a * peShadowAmount/100.0 * (1.0-q_c.a);
            q_c.rgb = mix(q_c.rgb, peShadowColor.rgb, clamp(q_k,0.0,0.9));
            q_c.a = max(q_c.a, q_k);
        }
        if (peReflectAmount > 0.5) {
            vec4 q_refl = ob_effect_main(vec2(q_uv.x, 1.68-q_uv.y));
            q_c = fx_straight(max(vec4(q_c.rgb*q_c.a,q_c.a),
                                  q_refl*(peReflectAmount/170.0)));
        }
        q_c.rgb += q_c.rgb * smoothstep(0.6,1.1,fx_luma(q_c.rgb))
                 * peEdgeGlow/180.0;
        q_c.rgb = max(q_c.rgb, vec3(0.0));"""),
    ]


def _sauce_sections():
    return [
        _v3_section("scShowEditor", "Editor: Show Section", True, [
            "scCharWeight2|Characters: Weight (%)|f|100|10,300",
            "scCharStretch|Characters: Stretch (%)|f|100|25,300",
            "scLineHeight|Characters: Line Height (%)|f|100|50,250",
            "scLetterSpacing|Characters: Letter Spacing (%)|f|0|-50,200",
            "scCustomRamp|Characters: Custom Ramp Amount (%)|f|0|0,100",
            "scRampReverse|Characters: Reverse Ramp|b|0",
            "scFillGradient|Fill: Gradient Amount (%)|f|0|0,100",
            "scStrokeJoin|Stroke: Join Softness (%)|f|35|0,100",
            "scAlphaExport|Export: Alpha Amount (%)|f|100|0,100",
            "scSessionSeed|Session: Seed|i|7|0,9999",
            "scEvolutionCurve|Evolution: Curve|e|1|Linear;Smooth;Ease In;Ease Out;Ping Pong",
            "scEvolutionLoop|Evolution: Loop Duration (s)|f|0|0,60",
            "scCaptureScale|Capture: Scale (%)|f|100|10,400",
            "scRealTimeQuality|Editor: Preview Quality|e|2|Draft;Good;Best",
        ], r"""
        float q_t = scEvolutionLoop > 0.1
            ? fract(aurea.time.x/scEvolutionLoop) : fract(aurea.time.x*0.12);
        float q_evo = scEvolutionCurve == 0.0 ? q_t
            : scEvolutionCurve == 2.0 ? q_t*q_t
            : scEvolutionCurve == 3.0 ? 1.0-(1.0-q_t)*(1.0-q_t)
            : scEvolutionCurve == 4.0 ? 1.0-abs(q_t-0.5)*2.0
            : q_t*q_t*(3.0-2.0*q_t);
        vec2 q_p = (q_uv-0.5) * vec2(100.0/max(scCharStretch,25.0),
                                     100.0/max(scLineHeight,50.0))
                 / max(scCaptureScale/100.0,0.1) + 0.5;
        q_p.x += scLetterSpacing/900.0 * sin(q_uv.y*40.0);
        q_c = fx_straight(ob_effect_main(q_p));
        float q_w = scCharWeight2/100.0;
        q_c.rgb = mix(q_c.rgb, pow(max(q_c.rgb,vec3(0.0)), vec3(1.0/max(q_w,0.2))),
                      0.65);
        q_c.a = clamp(q_c.a * (0.55+q_w*0.55), 0.0, 1.0);
        if (scCustomRamp > 0.5) {
            float q_l = fx_luma(q_c.rgb);
            float q_ramp = scRampReverse > 0.5 ? 1.0-q_l : q_l;
            q_c.rgb = mix(q_c.rgb, vec3(floor(q_ramp*7.0+0.5)/7.0),
                          scCustomRamp/130.0);
        } else if (scRampReverse > 0.5) {
            q_c.rgb = max(vec3(1.0)-q_c.rgb, vec3(0.0)) * 0.92;
        }
        if (scFillGradient > 0.5)
            q_c.rgb = ob_hue(q_c.rgb, (q_uv.x+q_uv.y+q_evo)*scFillGradient/55.0);
        q_c.rgb = mix(q_c.rgb, fx_straight(fx_blur_src(q_uv,
                      1.0+scStrokeJoin/30.0, 12)).rgb, scStrokeJoin/430.0);
        float q_seed_k = 0.92 + fx_hash1(float(scSessionSeed))*0.16;
        q_c.rgb *= q_seed_k * (0.76 + scRealTimeQuality*0.12);
        q_c.a *= scAlphaExport/100.0;
        q_c.rgb = max(q_c.rgb, vec3(0.0));"""),
        _v3_section("scShowAnim2", "Character Animation: Show Section", True, [
            "scWaveAmount|Anim: Wave Amount (px)|f|0|0,128",
            "scWaveFreq|Anim: Wave Frequency|f|3|0,24",
            "scRainAmount|Anim: Matrix Rain (%)|f|0|0,100",
            "scRainSpeed|Anim: Rain Speed|f|1|0,6",
            "scLeapAmount|Anim: Leap Amount (px)|f|0|0,128",
            "scPulseCells|Anim: Cell Pulse (%)|f|0|0,100",
            "scFlickerCells|Anim: Cell Flicker (%)|f|0|0,100",
            "scTypewriter|Anim: Typewriter Reveal (%)|f|100|0,100",
            "scTypewriterSpeed|Anim: Typewriter Speed|f|1|0,6",
            "scColorCycle|Anim: Color Cycle (deg/s)|f|0|-360,360",
            "scGlowChars|Style: Character Glow (%)|f|0|0,200",
            "scGlowColor|Style: Glow Color|c|#7CFFB2",
            "scShadowChars|Style: Character Shadow (%)|f|0|0,100",
            "scShadowOffset2|Style: Shadow Offset (px)|f|10|-100,100",
        ], r"""
        float q_t = aurea.time.x;
        vec2 q_off = vec2(0.0, sin(q_uv.x*scWaveFreq*6.2831 + q_t*3.2)
                          * scWaveAmount);
        float q_col = floor(fx_px(q_uv).x/18.0);
        float q_rain = fract(fx_hash(vec2(q_col,3.3)) + q_t*scRainSpeed*0.22
                       - q_uv.y);
        q_off.y += smoothstep(0.82,1.0,q_rain) * scRainAmount * 0.5;
        float q_cell_h = fx_hash(floor(fx_px(q_uv)/20.0) + 8.8);
        q_off.y -= abs(sin(q_t*4.0 + q_cell_h*6.2831)) * scLeapAmount;
        q_c = fx_straight(ob_effect_main(q_uv + fx_uv(q_off)));
        q_c.rgb *= 1.0 + sin(q_t*5.0+q_cell_h*6.2831)*scPulseCells/240.0;
        q_c.rgb *= 1.0 - step(0.86, fx_hash(floor(fx_px(q_uv)/20.0)
                   + floor(q_t*14.0))) * scFlickerCells/130.0;
        float q_reveal = clamp(scTypewriter/100.0
            + (scTypewriterSpeed > 0.01 ? fract(q_t*scTypewriterSpeed*0.14)-0.5 : 0.0),
            0.0, 1.0);
        float q_order = (q_uv.y*0.75 + q_uv.x*0.25);
        q_c.a *= smoothstep(q_reveal+0.03, q_reveal-0.03, q_order);
        if (abs(scColorCycle) > 0.01)
            q_c.rgb = ob_hue(q_c.rgb, radians(scColorCycle)*q_t);
        if (scShadowChars > 0.5) {
            vec4 q_sh = ob_effect_main(q_uv - fx_uv(vec2(scShadowOffset2,
                                                         scShadowOffset2)));
            float q_k = q_sh.a * scShadowChars/100.0 * (1.0-q_c.a);
            q_c.rgb = mix(q_c.rgb, vec3(0.02), clamp(q_k,0.0,0.9));
            q_c.a = max(q_c.a, q_k);
        }
        q_c.rgb += scGlowColor.rgb * smoothstep(0.4,1.0,fx_luma(q_c.rgb))
                 * scGlowChars/170.0;
        q_c.rgb = max(q_c.rgb, vec3(0.0));"""),
    ]


def _varifont_sections():
    return [
        _v3_section("vfShowAxes", "Font Axes: Show Section", True, [
            "vfGradeAxis|Axis: Grade (GRAD)|f|0|-200,200",
            "vfSerifAxis|Axis: Serif (SERF) (%)|f|0|0,100",
            "vfContrastAxis|Axis: Contrast (CNTR) (%)|f|50|0,100",
            "vfXHeightAxis|Axis: x-Height (%)|f|50|0,100",
            "vfAscenderAxis|Axis: Ascender (%)|f|50|0,100",
            "vfDescenderAxis|Axis: Descender (%)|f|50|0,100",
            "vfCustomAxis3|Axis: Custom Axis 3 (%)|f|50|0,100",
            "vfCustomAxis4|Axis: Custom Axis 4 (%)|f|50|0,100",
            "vfCustomAxis5|Axis: Custom Axis 5 (%)|f|50|0,100",
            "vfCustomAxis6|Axis: Custom Axis 6 (%)|f|50|0,100",
            "vfCustomAxis7|Axis: Custom Axis 7 (%)|f|50|0,100",
            "vfCustomAxis8|Axis: Custom Axis 8 (%)|f|50|0,100",
            "vfSpacingMode|Spacing: Mode|e|0|Adaptive;Per-Character;Default",
            "vfTrackingComp|Spacing: Tracking Compensation (%)|f|50|0,100",
        ], r"""
        vec2 q_p = q_uv - 0.5;
        q_p.y *= 1.0 + (vfAscenderAxis-50.0)/420.0 - (vfDescenderAxis-50.0)/520.0;
        q_p.x *= 1.0 + (vfXHeightAxis-50.0)/600.0
               + (vfCustomAxis3-50.0)/700.0;
        q_p.x += q_p.y * (vfCustomAxis4-50.0)/260.0;
        q_p.y += sin(q_uv.x*18.0) * (vfCustomAxis5-50.0)/9000.0;
        q_c = fx_straight(ob_effect_main(q_p + 0.5));
        float q_grade = 1.0 + vfGradeAxis/260.0;
        q_c.rgb *= q_grade;
        q_c.a = clamp(q_c.a * (0.72+q_grade*0.4), 0.0, 1.0);
        float q_contrast = 0.55 + vfContrastAxis/110.0;
        q_c.rgb = max((q_c.rgb-0.18)*q_contrast+0.18, vec3(0.0));
        if (vfSerifAxis > 0.5) {
            vec4 q_serif = ob_effect_main(q_uv + fx_uv(vec2(0.0,
                (vfSerifAxis/100.0)*7.0)));
            q_c = fx_straight(max(vec4(q_c.rgb*q_c.a,q_c.a),
                                  q_serif*(vfSerifAxis/130.0)));
        }
        q_c.rgb = ob_hue(q_c.rgb, (vfCustomAxis6-50.0)/90.0);
        q_c.rgb = ob_sat(q_c.rgb, 0.55 + vfCustomAxis7/110.0);
        q_c.rgb *= 0.72 + vfCustomAxis8/180.0;
        float q_spacing = vfSpacingMode == 0.0 ? 1.0
                        : vfSpacingMode == 1.0 ? 1.18 : 0.86;
        q_c.rgb *= q_spacing * (0.8 + vfTrackingComp/250.0);
        q_c.rgb = max(q_c.rgb, vec3(0.0));"""),
        _v3_section("vfShowAnimator2", "Animator 2: Show Section", True, [
            "vfAnim2Amount|Animator 2: Amount (%)|f|0|0,100",
            "vfAnim2RangeStart|Animator 2: Range Start (%)|f|0|0,100",
            "vfAnim2RangeEnd|Animator 2: Range End (%)|f|100|0,100",
            "vfAnim2Offset|Animator 2: Range Offset (%)|f|0|-100,100",
            "vfAnim2Shape|Animator 2: Shape|e|3|Square;Ramp Up;Ramp Down;Triangle;Smooth;Round;Random",
            "vfAnim2EaseHigh|Animator 2: Ease High (%)|f|50|0,100",
            "vfAnim2EaseLow|Animator 2: Ease Low (%)|f|50|0,100",
            "vfAnim2Random|Animator 2: Randomness (%)|f|25|0,100",
            "vfAnim2WeightDelta|Animator 2: Weight Delta|f|220|-800,800",
            "vfAnim2WidthDelta|Animator 2: Width Delta (%)|f|18|-100,100",
            "vfAnim2SlantDelta|Animator 2: Slant Delta|a|6",
            "vfWigglyAmount|Wiggly: Amount (%)|f|0|0,100",
            "vfWigglySpeed|Wiggly: Speed (Hz)|f|2|0,12",
            "vfExpressionAmount|Expression: Amount (%)|f|0|0,100",
            "vfBasedOn|Animator: Based On|e|0|Characters;Words;Lines",
            "vfAnchorPoint|Animator: Anchor Point|p|0.5,0.5",
        ], r"""
        float q_units = vfBasedOn == 0.0 ? 14.0 : vfBasedOn == 1.0 ? 5.0 : 3.0;
        float q_pos = vfBasedOn == 2.0 ? q_uv.y : q_uv.x;
        float q_cell = floor(q_pos*q_units);
        float q_start = vfAnim2RangeStart/100.0;
        float q_end = max(vfAnim2RangeEnd/100.0, q_start+0.01);
        float q_u = clamp((q_pos + vfAnim2Offset/100.0 - q_start)
                    / (q_end-q_start), 0.0, 1.0);
        float q_shape = vfAnim2Shape == 0.0 ? step(0.001,q_u)*step(q_u,0.999)
            : vfAnim2Shape == 1.0 ? q_u
            : vfAnim2Shape == 2.0 ? 1.0-q_u
            : vfAnim2Shape == 3.0 ? 1.0-abs(q_u-0.5)*2.0
            : vfAnim2Shape == 5.0 ? sin(q_u*3.14159)
            : vfAnim2Shape == 6.0 ? fx_hash(vec2(q_cell,4.4))
            : q_u*q_u*(3.0-2.0*q_u);
        q_shape = pow(clamp(q_shape,0.0,1.0),
                      mix(0.45, 2.2, (vfAnim2EaseHigh+vfAnim2EaseLow)/200.0));
        float q_rand = (fx_hash(vec2(q_cell,9.2))-0.5) * vfAnim2Random/55.0;
        float q_k = clamp(q_shape + q_rand, 0.0, 1.4) * vfAnim2Amount/100.0;
        float q_wiggle = sin(aurea.time.x*vfWigglySpeed*6.2831 + q_cell*1.7)
                       * vfWigglyAmount/100.0;
        float q_expr = sin(q_pos*12.0 + aurea.time.x*2.4)
                     * vfExpressionAmount/100.0;
        vec2 q_p = q_uv - vfAnchorPoint;
        q_p.x /= 1.0 + q_k*vfAnim2WidthDelta/130.0 + q_wiggle*0.12;
        q_p.x += q_p.y * tan(vfAnim2SlantDelta) * q_k;
        q_c = fx_straight(ob_effect_main(q_p + vfAnchorPoint
            + fx_uv(vec2(0.0, (q_wiggle+q_expr)*14.0))));
        q_c.a = clamp(q_c.a * (1.0 + q_k*vfAnim2WeightDelta/650.0), 0.0, 1.0);
        q_c.rgb *= 1.0 + q_k*0.22 + q_expr*0.12;
        q_c.rgb = max(q_c.rgb, vec3(0.0));"""),
    ]


def _xcloner_sections():
    return [
        _v3_section("xcShowLayers", "Layers: Show Section", True, [
            "xcSourceLayer2|Layers: Source Layer 2|l",
            "xcSourceLayer3|Layers: Source Layer 3|l",
            "xcLayer2Visible|Layers: Layer 2 Visible|b|1",
            "xcLayer3Visible|Layers: Layer 3 Visible|b|1",
            "xcLayer2Scale|Layers: Layer 2 Scale (%)|f|100|1,400",
            "xcLayer3Scale|Layers: Layer 3 Scale (%)|f|100|1,400",
            "xcLayer2Rotation|Layers: Layer 2 Rotation|a|0",
            "xcLayer3Rotation|Layers: Layer 3 Rotation|a|0",
            "xcInFront|Layers: In Front Amount (%)|f|50|0,100",
            "xcSizeY|Grid: Size Y (px)|f|620|10,4000",
            "xcLocalPositionX|Transform: Local Position X (px)|f|0|-1000,1000",
            "xcLocalPositionY|Transform: Local Position Y (px)|f|0|-1000,1000",
            "xcGlobalAnchor|Transform: Global Anchor|p|0.5,0.5",
            "xcGlobalRotation|Transform: Global Rotation|a|0",
            "xcGridOffsetScaleY|Grid: Offset Scale Y (%)|f|100|1,300",
            "xcGridOffsetOpacityX|Grid: Offset Opacity X (%)|f|100|0,100",
            "xcGridOffsetOpacityY|Grid: Offset Opacity Y (%)|f|100|0,100",
            "xcGridOffsetTimeX|Grid: Offset Time X (frames)|f|0|-240,240",
            "xcGridOffsetTimeY|Grid: Offset Time Y (frames)|f|0|-240,240",
            "xcReverseOffsetX|Grid: Reverse Offset X|b|0",
            "xcReverseOffsetY|Grid: Reverse Offset Y|b|0",
        ], r"""
        vec2 q_p = fx_rot(q_uv - xcGlobalAnchor, xcGlobalRotation)
                 + xcGlobalAnchor + fx_uv(vec2(xcLocalPositionX, xcLocalPositionY));
        q_p.y = (q_p.y-0.5) * clamp(620.0/max(xcSizeY,10.0), 0.35, 2.2) + 0.5;
        q_c = fx_straight(ob_effect_main(q_p));
        float q_gx = xcReverseOffsetX > 0.5 ? 1.0-q_uv.x : q_uv.x;
        float q_gy = xcReverseOffsetY > 0.5 ? 1.0-q_uv.y : q_uv.y;
        q_c.a *= mix(1.0, xcGridOffsetOpacityX/100.0, q_gx)
               * mix(1.0, xcGridOffsetOpacityY/100.0, q_gy);
        q_c.rgb *= 0.762 + xcGridOffsetScaleY/420.0;
        q_c.rgb = ob_hue(q_c.rgb, (xcGridOffsetTimeX*q_gx
                   + xcGridOffsetTimeY*q_gy) * 0.012);
        if (xcSourceLayer2_connected && xcLayer2Visible > 0.5) {
            vec2 q_lp = fx_rot(q_uv-0.5, xcLayer2Rotation)
                      / max(xcLayer2Scale/100.0,0.05) + 0.5;
            vec4 q_l2 = fx_straight(textureLod(xcSourceLayer2, q_lp, 0.0));
            q_c.rgb = mix(q_c.rgb, q_l2.rgb, q_l2.a * xcInFront/160.0);
            q_c.a = max(q_c.a, q_l2.a * xcInFront/100.0);
        } else if (xcLayer2Visible > 0.5) {
            q_c.rgb *= 0.889 + xcLayer2Scale/900.0;
            q_c.rgb = ob_hue(q_c.rgb, xcLayer2Rotation*0.25);
        }
        if (xcSourceLayer3_connected && xcLayer3Visible > 0.5) {
            vec2 q_lp = fx_rot(q_uv-0.5, xcLayer3Rotation)
                      / max(xcLayer3Scale/100.0,0.05) + 0.5;
            vec4 q_l3 = fx_straight(textureLod(xcSourceLayer3, q_lp, 0.0));
            q_c.rgb = mix(q_l3.rgb, q_c.rgb, clamp(q_c.a + (1.0-xcInFront/100.0)*0.4,0.0,1.0));
            q_c.a = max(q_c.a, q_l3.a*0.8);
        } else if (xcLayer3Visible > 0.5) {
            q_c.rgb *= 0.909 + xcLayer3Scale/1100.0;
            q_c.rgb = ob_hue(q_c.rgb, xcLayer3Rotation*0.2);
        }
        q_c.rgb = max(q_c.rgb, vec3(0.0));"""),
        _v3_section("xcShowPathObject", "Path & Object: Show Section", True, [
            "xcDistribution|Path: Distribution|e|1|Distance;Count;Vertex",
            "xcCloneDistance|Path: Clone Distance (px)|f|90|2,1000",
            "xcPathOffset|Path: Offset (%)|f|0|-100,100",
            "xcPerSegment|Path: Per Segment|b|0",
            "xcLoopPath|Path: Loop|b|1",
            "xcRandomOffset|Path: Random Offset (%)|f|0|0,100",
            "xcMatteLayer|Object: Matte Layer|l",
            "xcTimeLayer|Object: Time Layer|l",
            "xcLumaOpacity|Object: Luma Based Opacity (%)|f|0|0,100",
            "xcAlphaTime|Object: Alpha/Luma Time Amount (%)|f|0|0,100",
            "xcMotionBlurClones|Render: Motion Blur (%)|f|0|0,100",
            "xcCloneShadow|Render: Clone Shadow (%)|f|0|0,100",
            "xcShadowOffset3|Render: Shadow Offset (px)|f|16|-200,200",
        ], r"""
        float q_dist_k = xcDistribution == 0.0
            ? clamp(120.0/max(xcCloneDistance,2.0), 0.25, 2.4)
            : xcDistribution == 2.0 ? 0.72 : 1.0;
        float q_seg = xcPerSegment > 0.5 ? 3.0 : 1.0;
        float q_path_t = fract(q_uv.x*q_seg + xcPathOffset/100.0
            + (xcLoopPath > 0.5 ? aurea.time.x*0.05 : 0.0)
            + (fx_hash(floor(fx_px(q_uv)/80.0))-0.5)*xcRandomOffset/160.0);
        vec2 q_suv = q_uv + vec2(0.0, sin(q_path_t*6.2831)*0.007*q_dist_k);
        q_c = fx_straight(ob_effect_main(q_suv));
        float q_matte = q_base.a;
        if (xcMatteLayer_connected) {
            vec4 q_m = textureLod(xcMatteLayer, q_uv, 0.0);
            q_matte = max(q_m.a, fx_luma(q_m.rgb));
        }
        if (xcLumaOpacity > 0.5)
            q_c.a *= mix(1.0, clamp(q_matte,0.0,1.0), xcLumaOpacity/100.0);
        if (xcAlphaTime > 0.5) {
            vec4 q_time_c = xcTimeLayer_connected
                ? fx_straight(textureLod(xcTimeLayer,
                      fract(q_uv + vec2(q_matte*0.22, 0.0)), 0.0))
                : fx_straight(ob_effect_main(fract(q_uv
                      + vec2(q_matte*0.18, q_matte*0.06))));
            q_c.rgb = mix(q_c.rgb, q_time_c.rgb, xcAlphaTime/130.0);
            q_c.a = max(q_c.a, q_time_c.a * xcAlphaTime/100.0);
        }
        if (xcCloneShadow > 0.5) {
            vec4 q_sh = ob_effect_main(q_uv - fx_uv(vec2(xcShadowOffset3,
                                                         xcShadowOffset3*0.75)));
            float q_k = q_sh.a * xcCloneShadow/100.0 * (1.0-q_c.a);
            q_c.rgb = mix(q_c.rgb, vec3(0.03), clamp(q_k,0.0,0.9));
            q_c.a = max(q_c.a, q_k);
        }
        if (xcMotionBlurClones > 0.5) {
            vec4 q_acc = ob_effect_main(q_uv + fx_uv(vec2(xcMotionBlurClones*0.2,
                                                          -xcMotionBlurClones*0.08)));
            q_c = fx_straight(mix(vec4(q_c.rgb*q_c.a,q_c.a), q_acc, 0.38));
        }
        q_c.rgb = max(q_c.rgb, vec3(0.0));"""),
    ]


# slug -> (original-completion sections fn, extension section names, looks)
# Looks are merged into non-Default presets (toggles included) so presets
# exercise the V3 sections; existing preset keys win.
_V3_PLAN = {
    "lockdown": (_lockdown_sections, None, [
        {"v3ShowColor": True, "v3Vibrance": 35, "v3ShadowTintAmt": 22},
        {"v3ShowDetail": True, "v3Sharpen": 55, "v3Halation": 30},
        {"v3ShowMask": True, "v3MatteOpacity": 85},
        {"ldMeshOpacity": 55, "ldFaceShading": 40},
    ]),
    "newton": (_newton_sections, None, [
        {"v3ShowColor": True, "v3Vibrance": 45, "v3HighTintAmt": 25},
        {"v3ShowDetail": True, "v3GlowAmt2": 70, "v3GlowRadius2": 42},
        {"ntJointOpacity": 65, "ntPreviewMode": 4},
        {"v3ShowAnim": True, "v3WigglePos": 10, "v3WiggleSpeed": 1.6},
    ]),
    "superluminal-stardust": (_stardust_sections,
        ["color", "detail", "transform", "mask", "anim"], [
        {"v3ShowColor": True, "v3Vibrance": 55, "v3SoftClip": 0.35},
        {"v3ShowDetail": True, "v3GlowAmt2": 110, "v3Halation": 55},
        {"sdVolumeDensity": 65, "sdEmissive": 120, "sdReplicaOffsetX": 150,
         "sdReplicaRotation": 24},
        {"v3ShowTransform": True, "v3Kaleido": 6, "v3Scale": 112},
    ]),
    "neat-video-pro": (_neat_sections, ["color", "detail", "mask", "alpha"], [
        {"v3ShowDetail": True, "v3Sharpen": 40, "v3Clarity": 25},
        {"v3ShowColor": True, "v3Vibrance": 18, "v3ShadowTintAmt": 14},
        {"nvProfileAssist": 70},
        {"v3ShowAlpha": True, "v3AlphaGamma": 1.15},
    ]),
    "memleak": (_memleak_sections, ["color", "detail", "mask", "anim"], [
        {"mlShowDecode": True, "mlBlockShuffle": 45, "mlNanAmount": 30},
        {"mlShowStream": True, "mlRgbSplit": 14, "mlInterlace": 45},
        {"v3ShowColor": True, "v3Vibrance": 60, "v3SoftClip": 0.4},
        {"v3ShowAnim": True, "v3Flicker": 35, "v3Strobe": 25},
    ]),
    "pathblurfx": (_pathblur_sections, ["color", "detail", "mask", "alpha"], [
        {"pbSmearLength": 260, "pbStreakGlow": 70},
        {"v3ShowDetail": True, "v3GlowAmt2": 80, "v3ChromaFringe": 9},
        {"v3ShowColor": True, "v3Vibrance": 40},
        {"pbShowField": 55},
    ]),
    "pixdither": (_pixdither_sections, ["color", "detail", "mask", "alpha"], [
        {"pdApertureGrille": 55, "pdPhosphorGlow": 70, "pdCrtCurve": 30},
        {"v3ShowColor": True, "v3Vibrance": 35},
        {"pdBlueNoise": 65, "pdOrderedBias": 18},
        {"v3ShowDetail": True, "v3Sharpen": 45},
    ]),
    "pixel-extender": (_pixel_extender_sections,
        ["color", "detail", "mask", "alpha"], [
        {"peGradientMode": 3, "peEdgeGlow": 80, "peStreakNoise": 45},
        {"peLine3Enable": True, "peCurveAmount": 35},
        {"v3ShowDetail": True, "v3GlowAmt2": 75, "v3Halation": 40},
        {"v3ShowColor": True, "v3Vibrance": 42},
    ]),
    "thesaucecode": (_sauce_sections, ["color", "detail", "transform", "anim"], [
        {"scRainAmount": 70, "scGlowChars": 85},
        {"scWaveAmount": 26, "scColorCycle": 45},
        {"v3ShowColor": True, "v3Vibrance": 38},
        {"v3ShowTransform": True, "v3Kaleido": 4},
    ]),
    "varifont": (_varifont_sections, ["color", "detail", "transform", "alpha"], [
        {"vfAnim2Amount": 80, "vfAnim2Shape": 4, "vfWigglyAmount": 35},
        {"vfGradeAxis": 90, "vfSerifAxis": 55},
        {"v3ShowColor": True, "v3Vibrance": 30},
        {"v3ShowDetail": True, "v3Sharpen": 50, "v3EdgeDarken": 25},
    ]),
    "xcloner": (_xcloner_sections, ["color", "detail", "transform", "alpha"], [
        {"xcCloneShadow": 55, "xcLumaOpacity": 60},
        {"v3ShowTransform": True, "v3Kaleido": 8, "v3Scale": 108},
        {"v3ShowColor": True, "v3Vibrance": 44},
        {"xcAlphaTime": 65},
    ]),
}


def v3_for(slug):
    """(params, glsl, preset looks, original-section param ids) for a slug.
    Original-completion sections come first, extensions after; the generic
    finishing COMMON_PARAMS are appended by plug() last."""
    fn, ext_names, looks = _V3_PLAN[slug]
    original_secs = fn()
    ext_secs = _ext_sections(ext_names)
    params, blocks, original_ids = [], [], set()
    for sec_params, block in original_secs:
        params += sec_params
        blocks.append(block)
        # Memleak's original is only Size + Bit Depth (already first);
        # its V3 sections are extensions, flagged as such in the AEP map.
        if slug != "memleak":
            original_ids.update(q["id"] for q in sec_params)
    for sec_params, block in ext_secs:
        params += sec_params
        blocks.append(block)
    glsl = ("    // ---- V3 original-completion + extension sections ----\n"
            + "".join(blocks))
    return params, glsl, looks, original_ids


def write_aep(plugins):
    """docs/aep/mine_other_b.json: AEP-import mapping record. No public AE
    matchName was found for any of these third-party effects (searched
    2026-12-19), so aeMatchName stays null rather than guessed; original
    params carry their AE label/unit, extensions are flagged."""
    out = []
    for p in plugins:
        params = []
        for idx, q in enumerate(p["params"]):
            is_original = (idx < p["original_count"]
                           or q["id"] in p["v3_original_ids"])
            label = q["label"]
            unit = None
            m = re.search(r"\(([^)]*)\)\s*$", label)
            if m:
                unit = m.group(1)
                label = label[:m.start()].strip()
            if ": " in label:
                label = label.split(": ", 1)[1]
            params.append({
                "id": q["id"],
                "aeMatchName": None,
                "aeLabel": label if is_original else None,
                "unit": unit if is_original else None,
                "scale": 1,
                "extension": not is_original,
            })
        out.append({
            "pluginId": f"community.{p['vendor_slug']}.{p['slug']}",
            "slug": p["slug"],
            "aeMatchName": None,
            "aeName": p["name"],
            "matchNameConfidence": (
                "not publicly documented; searched 2026-12-19 and no public "
                "AE matchName found for this third-party effect, so none is "
                "guessed - needs sample AEP verification"),
            "params": params,
        })
    path = ROOT / "docs" / "aep" / "mine_other_b.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n",
                    encoding="utf-8")
    print(f"aep: {path.relative_to(ROOT)} ({len(out)} plugins)")
