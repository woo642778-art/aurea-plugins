#!/usr/bin/env python3
"""Regenerate 14 ProductionCrate (LaForge) plugins in claude-src/lx_all/.

Run from repo root:  python3 tools/batches/claude_lx_b.py [slug ...]
Research: docs/research/claude_lx_b.md. Original ProductionCrate controls
come first (vendor-documented names/order where known), then effect-specific
extensions, then the common finishing section (other_b_common) last.
Own maths/presets throughout; no original code, presets or assets.
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from other_b_common import F, I, B, E, C, P, A, COMMON_PARAMS, SHARED, preset  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "claude-src" / "lx_all"
VERSION = "2.0.0"


def L(i, label):
    return {"id": i, "type": "layerImage", "label": label}


# ---- own helpers prepended to every pass (after tools/shared.glsl fx_*) ----
OWN = r"""
vec3 lb_sat(vec3 q_c, float q_amt) {
    float q_l = fx_luma(q_c);
    return max(mix(vec3(q_l), q_c, q_amt), vec3(0.0));
}
vec3 lb_hue(vec3 q_c, float q_ang) {
    vec3 q_hsv = fx_rgb2hsv(max(q_c, vec3(0.0)));
    q_hsv.x = fract(q_hsv.x + q_ang / 6.2831853);
    return fx_hsv2rgb(q_hsv);
}
int lb_taps(float q_quality) {
    int q_i = int(floor(q_quality + 0.5));
    if (q_i == 0) return 16;
    if (q_i == 1) return 32;
    if (q_i == 2) return 48;
    return 64;
}
vec2 lb_edge(vec2 q_uv, float q_mode) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 1) return clamp(q_uv, vec2(0.001), vec2(0.999));
    if (q_m == 2) return fract(q_uv);
    if (q_m == 3) {
        vec2 q_w = mod(q_uv, vec2(2.0));
        return mix(q_w, vec2(2.0) - q_w, step(vec2(1.0), q_w));
    }
    return q_uv;
}
float lb_inside(vec2 q_uv) {
    return step(0.0, q_uv.x) * step(q_uv.x, 1.0)
         * step(0.0, q_uv.y) * step(q_uv.y, 1.0);
}
float lb_bayer2(vec2 q_a) {
    q_a = floor(q_a);
    return fract(dot(q_a, vec2(0.5, q_a.y * 0.75)));
}
float lb_bayer4(vec2 q_a) { return lb_bayer2(q_a * 0.5) * 0.25 + lb_bayer2(q_a); }
float lb_tnoise(float q_t, float q_seed) {
    float q_i = floor(q_t);
    float q_f = fract(q_t);
    float q_u = q_f * q_f * (3.0 - 2.0 * q_f);
    float q_a = fx_hash1(q_i + q_seed * 17.31);
    float q_b = fx_hash1(q_i + 1.0 + q_seed * 17.31);
    return mix(q_a, q_b, q_u) * 2.0 - 1.0;
}
float lb_soft(float q_x, float q_th, float q_soft) {
    return smoothstep(q_th, q_th + max(q_soft, 0.001), q_x);
}
"""

# Common finishing wrap (grade / bloom / grain / vignette / pulse / blend /
# master mix), neutral defaults. Uses the effect's `seed` param.
FINISH = r"""
float lb_blend_mode(float q_m) {
    int q_i = int(floor(q_m + 0.5));
    if (q_i == 1) return 1.0;
    if (q_i == 2) return 3.0;
    if (q_i == 3) return 4.0;
    if (q_i == 4) return 5.0;
    if (q_i == 5) return 8.0;
    if (q_i == 6) return 2.0;
    return 0.0;
}
vec4 lb_finish(vec4 q_eff, vec2 q_uv) {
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
    q_c.rgb = lb_sat(q_c.rgb, gradeSaturation * 0.01);
    if (abs(gradeHue) > 0.001) q_c.rgb = lb_hue(q_c.rgb, gradeHue);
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
                              lb_blend_mode(masterBlendMode));
    vec3 q_col = mix(q_base.rgb, q_blended, q_mix);
    float q_a = mix(q_src.a, q_c.a, q_mix);
    if (masterBlendMode > 0.5) q_a = max(q_src.a, q_c.a * q_mix);
    return fx_out(vec4(max(q_col, vec3(0.0)), clamp(q_a, 0.0, 1.0)));
}
vec4 aurea_main(vec2 uv) { return lb_finish(lb_effect_main(uv), uv); }
"""

QUALITY = ["Fast", "Medium", "High", "Ultra"]
EDGE = ["Transparent", "Extend Edge Pixels", "Wrap Around", "Mirror"]


def plug(slug, name, category, summary, params, presets, passes, margin,
         kind="shader"):
    """params = original + extension controls (must include `seed`); the
    common finish section is appended here. passes = list of dicts with
    keys scale/target/inputs/body; the last body defines
    vec4 lb_effect_main(vec2 uv) returning premultiplied colour."""
    all_params = params + [dict(q) for q in COMMON_PARAMS]
    defaults = {q["id"]: q["default"] for q in all_params
                if q["type"] not in ("curve", "gradient", "layerImage")
                and "default" in q}
    for pr in presets:
        if not pr["set"]:
            pr["set"] = dict(defaults)
    return dict(slug=slug, name=name, category=category, summary=summary,
                params=all_params, presets=presets, passes=passes,
                margin=margin, kind=kind)


def descriptions(p):
    en = (f"{p['summary']} Independent counterpart of the ProductionCrate "
          f"tool \"{p['name']}\" for AUREA, written from scratch. Not "
          f"affiliated with or endorsed by ProductionCrate.")
    pt = (f"{p['summary']} Equivalente independente da ferramenta "
          f"\"{p['name']}\" da ProductionCrate para o AUREA, escrito do "
          f"zero. Sem vinculo com a ProductionCrate.")
    assert len(en) <= 512, (p["slug"], len(en))
    assert len(pt) <= 512, (p["slug"], len(pt))
    return {"en": en, "pt-BR": pt}


def validate_local(p):
    assert 50 <= len(p["params"]) <= 65, (p["slug"], len(p["params"]))
    assert len(p["presets"]) == 14, (p["slug"], len(p["presets"]))
    assert len(p["category"]) <= 32, p["category"]
    assert len(p["name"]) <= 64, p["name"]
    ids = [q["id"] for q in p["params"]]
    assert len(set(ids)) == len(ids), p["slug"]
    assert "seed" in ids, (p["slug"], "missing seed param")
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
        folder = OUT / p["slug"]
        folder.mkdir(parents=True, exist_ok=True)
        for old in folder.glob("*.frag"):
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
                assert body.count("vec4 lb_effect_main(vec2 uv)") == 1, p["slug"]
                body = body.rstrip() + "\n" + FINISH
            else:
                assert body.count("vec4 aurea_main(vec2 uv)") == 1, p["slug"]
            text = (f"// {p['name']} - {shader}\n"
                    f"// Generated by tools/batches/claude_lx_b.py; "
                    f"edit that generator, not this file.\n"
                    + SHARED.rstrip() + "\n" + body.strip() + "\n")
            (folder / shader).write_text(text, encoding="utf-8")
        manifest = {
            "aureaPlugin": 3.1,
            "id": f"community.lxfx.{p['slug']}",
            "version": VERSION,
            "author": "aurea-plugins (independent implementation)",
            "name": {"en": p["name"], "pt-BR": p["name"]},
            "description": descriptions(p),
            "category": p["category"],
            "kind": p["kind"],
            "params": p["params"],
            "presets": p["presets"],
            "passes": passes,
            "margin": p["margin"],
        }
        (folder / "plugin.json").write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8")
        print(f"{p['slug']}: {len(p['params'])} params, "
              f"{len(p['presets'])} presets, {n} pass(es), "
              f"kind {p['kind']}, margin {p['margin']}")


PLUGINS = []

# =====================================================================
# 1. Crates Height Relight - height/depth map -> 3D lighting, 3 lights.
# Vendor: depth from luma or depth map; up to 3 lights with colour,
# intensity, shadows, position; party / minimal graphic presets.
# =====================================================================
HR_PASS1 = r"""
float lb_height_at(vec2 q_uv) {
    vec4 q_c;
    if (heightLayer_connected) {
        q_c = textureLod(heightLayer, q_uv, 0.0);
    } else {
        q_c = fx_src(q_uv);
    }
    vec4 q_s = fx_straight(q_c);
    float q_h = fx_luma(q_s.rgb);
    int q_m = int(floor(heightSource + 0.5));
    if (q_m == 1) q_h = q_s.a;
    else if (q_m == 2) q_h = q_s.r;
    else if (q_m == 3) q_h = q_s.g;
    else if (q_m == 4) q_h = q_s.b;
    else if (q_m == 5) q_h = max(q_s.r, max(q_s.g, q_s.b));
    if (invertHeight > 0.5) q_h = 1.0 - q_h;
    q_h = clamp(q_h / max(heightWhite * 0.01, 0.01), 0.0, 1.0);
    q_h = clamp((q_h - 0.5) * (heightContrast * 0.01) + 0.5, 0.0, 1.0);
    return q_h;
}
float lb_height_blur(vec2 q_uv) {
    float q_r = heightBlur;
    if (q_r < 0.5) return lb_height_at(q_uv);
    float q_sum = lb_height_at(q_uv) * 2.0;
    float q_w = 2.0;
    for (int q_i = 0; q_i < 8; ++q_i) {
        float q_a = float(q_i) * 0.78539816;
        vec2 q_o = fx_uv(vec2(cos(q_a), sin(q_a)) * q_r);
        float q_wt = (q_i % 2 == 0) ? 1.0 : 0.6;
        q_sum += lb_height_at(q_uv + q_o) * q_wt;
        q_w += q_wt;
    }
    return q_sum / q_w;
}
vec4 aurea_main(vec2 uv) {
    float q_h = lb_height_blur(uv);
    float q_e = 2.0;
    float q_hx = lb_height_blur(uv + fx_uv(vec2(q_e, 0.0)))
               - lb_height_blur(uv - fx_uv(vec2(q_e, 0.0)));
    float q_hy = lb_height_blur(uv + fx_uv(vec2(0.0, q_e)))
               - lb_height_blur(uv - fx_uv(vec2(0.0, q_e)));
    float q_str = (depthAmount * 0.01) * (detail * 0.01) * 14.0;
    vec3 q_n = normalize(vec3(-q_hx * q_str, -q_hy * q_str, 1.0));
    return vec4(q_n * 0.5 + 0.5, q_h);
}
"""
HR_PASS2 = r"""
float lb_shadow(vec2 q_uv, vec2 q_light_uv, float q_light_h, float q_here) {
    int q_steps = 8 + int(floor(shadowQuality + 0.5)) * 4;
    float q_occ = 0.0;
    vec2 q_d = q_light_uv - q_uv;
    float q_len = length(q_d * aurea.region.zw);
    float q_reach = min(q_len, shadowLength);
    if (q_reach < 1.0) return 1.0;
    vec2 q_dir = q_d / max(length(q_d), 1e-5);
    float q_jit = fx_hash(fx_px(q_uv) + seed) * 0.7;
    for (int q_i = 0; q_i < 20; ++q_i) {
        if (q_i >= q_steps) break;
        float q_t = (float(q_i) + 0.5 + q_jit) / float(q_steps);
        float q_dist = q_t * q_reach;
        vec2 q_p = q_uv + fx_uv(q_dir * q_dist);
        float q_h = textureLod(fxa, q_p, 0.0).a;
        float q_ray_h = mix(q_here, q_light_h, q_dist / max(q_len, 1.0));
        float q_block = (q_h - q_ray_h) * (depthAmount * 0.01) * 220.0;
        q_occ = max(q_occ, clamp(q_block / max(shadowSoft, 1.0) * 8.0, 0.0, 1.0)
                            * (1.0 - q_t * 0.35));
    }
    return 1.0 - q_occ * (shadowDensity * 0.01);
}
vec3 lb_light(vec2 q_uv, vec3 q_n, float q_h, vec2 q_pos, float q_height,
              vec4 q_col, float q_int, float q_radius, float q_shadow_amt,
              float q_falloff) {
    vec2 q_dpx = (q_pos - q_uv) * aurea.region.zw;
    float q_z = q_height * (depthAmount * 0.01) * 320.0;
    vec3 q_lv = vec3(q_dpx, q_z - q_h * (depthAmount * 0.01) * 220.0);
    float q_dist = length(q_lv);
    vec3 q_l = q_lv / max(q_dist, 1.0);
    float q_diff = max(dot(q_n, q_l), 0.0);
    q_diff = pow(q_diff, 1.0);
    vec3 q_hv = normalize(q_l + vec3(0.0, 0.0, 1.0));
    float q_spec = pow(max(dot(q_n, q_hv), 0.0), max(gloss, 1.0))
                 * (specular * 0.01);
    float q_att = 1.0 / (1.0 + pow(q_dist / max(q_radius, 1.0),
                                   max(q_falloff, 0.1)) * 2.2);
    float q_sh = 1.0;
    if (q_shadow_amt > 0.5) {
        q_sh = mix(1.0, lb_shadow(q_uv, q_pos, q_height, q_h),
                   clamp(q_shadow_amt * 0.01, 0.0, 1.0));
    }
    return q_col.rgb * (q_int * 0.01) * q_att * q_sh * (q_diff + q_spec);
}
vec4 lb_effect_main(vec2 uv) {
    vec4 q_hn = textureLod(fxa, uv, 0.0);
    vec3 q_n = normalize(q_hn.rgb * 2.0 - 1.0);
    float q_h = q_hn.a;
    vec4 q_src = fx_src(uv);
    vec4 q_st = fx_straight(q_src);
    vec3 q_albedo = q_st.rgb;
    int q_am = int(floor(albedoMode + 0.5));
    if (q_am == 1) q_albedo = vec3(0.72);
    else if (q_am == 2) q_albedo = albedoColor.rgb;
    else if (q_am == 3) q_albedo = mix(vec3(0.15), albedoColor.rgb, q_h);
    vec3 q_light_sum = ambColor.rgb * (ambient * 0.01);
    if (l1On > 0.5) q_light_sum += lb_light(uv, q_n, q_h, l1Pos, l1Height,
        l1Color, l1Int, l1Radius, l1Shadow, lightFalloff);
    if (l2On > 0.5) q_light_sum += lb_light(uv, q_n, q_h, l2Pos, l2Height,
        l2Color, l2Int, l2Radius, l2Shadow, lightFalloff);
    if (l3On > 0.5) q_light_sum += lb_light(uv, q_n, q_h, l3Pos, l3Height,
        l3Color, l3Int, l3Radius, l3Shadow, lightFalloff);
    float q_ao = 1.0 - 0.35 * (1.0 - q_h) * (1.0 - q_n.z);
    vec3 q_col = q_albedo * q_light_sum * q_ao;
    q_col += rimColor.rgb * (rimAmount * 0.01)
           * pow(1.0 - clamp(q_n.z, 0.0, 1.0), 2.5);
    float q_a = q_src.a;
    if (heightLayer_connected && alphaFromHeight > 0.5) {
        q_a = max(q_a, lb_soft(q_h, 0.02, 0.08));
    }
    int q_vm = int(floor(viewMode + 0.5));
    if (q_vm == 1) return fx_out(vec4(vec3(q_h), 1.0));
    if (q_vm == 2) return fx_out(vec4(q_n * 0.5 + 0.5, 1.0));
    if (q_vm == 3) return fx_out(vec4(q_light_sum * 0.6, 1.0));
    return fx_out(vec4(q_col, q_a));
}
"""
def _light(n, pos, height, col, inten, radius, shadow, on):
    return [B(f"l{n}On", f"Light {n} On", on),
            P(f"l{n}Pos", f"Light {n} Position", pos),
            F(f"l{n}Height", f"Light {n} Height", height, 0, 3),
            C(f"l{n}Color", f"Light {n} Colour", col),
            F(f"l{n}Int", f"Light {n} Intensity (%)", inten, 0, 600),
            F(f"l{n}Radius", f"Light {n} Radius (px)", radius, 20, 4000),
            F(f"l{n}Shadow", f"Light {n} Shadows (%)", shadow, 0, 100)]
PLUGINS.append(plug(
    "crates-height-relight", "Crates Height Relight", "ProductionCrate Light",
    "Relights flat layers in 3D from their luma, alpha or a depth-map "
    "layer, with up to three coloured lights, heightfield shadows, "
    "speculars and rim light.",
    [L("heightLayer", "Height / Depth Map Layer"),
     E("heightSource", "Height Source",
       ["Luma", "Alpha", "Red", "Green", "Blue", "Max Channel"], 0),
     B("invertHeight", "Invert Height", False),
     F("depthAmount", "Depth Amount (%)", 100, 0, 400),
     F("detail", "Detail (%)", 100, 0, 400),
     F("heightBlur", "Height Blur (px)", 2, 0, 60),
     F("heightContrast", "Height Contrast (%)", 100, 0, 400),
     F("heightWhite", "Height White Point (%)", 100, 10, 100),
     E("albedoMode", "Surface Colour",
       ["Source", "Clay Grey", "Solid Colour", "Height Ramp"], 0),
     C("albedoColor", "Surface Colour Pick", "#B8C4D8"),
     C("ambColor", "Ambient Colour", "#33415E"),
     F("ambient", "Ambient (%)", 22, 0, 300),
     F("specular", "Specular (%)", 45, 0, 400),
     F("gloss", "Glossiness", 42, 1, 256),
     C("rimColor", "Rim Colour", "#7FD4FF"),
     F("rimAmount", "Rim Light (%)", 0, 0, 300),
     F("lightFalloff", "Light Falloff", 1.6, 0.2, 4)]
    + _light(1, [0.3, 0.25], 0.85, "#FFF2DF", 190, 900, 80, True)
    + _light(2, [0.78, 0.3], 0.6, "#5E9BFF", 110, 800, 45, True)
    + _light(3, [0.5, 0.85], 0.45, "#FF7AC0", 70, 700, 0, False)
    + [F("shadowLength", "Shadow Length (px)", 420, 0, 3000),
       F("shadowSoft", "Shadow Softness", 6, 0.5, 60),
       F("shadowDensity", "Shadow Density (%)", 72, 0, 100),
       E("shadowQuality", "Shadow Quality", QUALITY, 2),
         B("alphaFromHeight", "Alpha From Height", False),
       E("viewMode", "View", ["Result", "Height", "Normals", "Lighting"], 0),
       F("seed", "Seed", 7, 0, 999)],
    [preset("Default"),
     preset("Clean Minimal", albedoMode=1, l2On=False, ambient=34,
            specular=18, l1Int=150, shadowDensity=45),
     preset("Party Lights", l3On=True, l1Color="#FF4D6D", l2Color="#37E0FF",
            l3Color="#FFE74D", l1Int=230, l2Int=210, l3Int=190,
            ambient=10, albedoMode=1),
     preset("Sunset Relief", l1Pos=[0.12, 0.4], l1Color="#FF9A3D",
            l1Int=260, l1Height=0.32, l2Color="#3D5BFF", l2Int=80,
            shadowLength=900, ambient=14),
     preset("Moonlit Stone", albedoMode=1, l1Color="#BFD4FF", l1Int=150,
            l2On=False, ambient=12, specular=70, gloss=90, depthAmount=150),
     preset("Neon Rim", rimAmount=160, rimColor="#00F0FF", ambient=8,
            l1Int=90, l2Color="#FF2EA6", l2Int=150 ),
     preset("Golden Emboss", albedoMode=2, albedoColor="#C9A227",
            l1Color="#FFF6D8", specular=180, gloss=120, ambient=16,
            depthAmount=130),
     preset("Deep Carve", depthAmount=240, detail=170, shadowDensity=92,
            l1Height=0.4, l1Int=240, heightContrast=140),
     preset("Soft Studio", heightBlur=9, detail=55, ambient=48,
            l1Int=130, l2Int=110, shadowDensity=35, specular=25),
     preset("Depth Map Render", heightSource=5, alphaFromHeight=True,
            albedoMode=3, albedoColor="#8FB7FF", ambient=18),
     preset("Candy Graphics", albedoMode=3, albedoColor="#FF8FD0",
            l3On=True, l1Color="#FFFFFF", l2Color="#6DFFD8",
            l3Color="#FFD166", ambient=30, specular=90),
     preset("Hard Noon", l1Pos=[0.5, 0.08], l1Height=1.6, l1Int=280,
            l2On=False, shadowLength=180, shadowDensity=85, ambient=26),
     preset("Underlight Horror", l1Pos=[0.5, 0.95], l1Color="#9DFF57",
            l1Int=200, l1Height=0.3, l2On=False, ambient=5,
            depthAmount=170),
     preset("Normals Debug", viewMode=2)],
    [dict(target="fxa", body=HR_PASS1),
     dict(inputs=["fxa"], body=HR_PASS2)],
    32))

# =====================================================================
# 2. Crates Hologram - sci-fi hologram: colour, glow, projection rays,
# chromatic aberration, scan lines, displacement (vendor control list).
# =====================================================================
HOLO_PASS1 = r"""
vec4 aurea_main(vec2 uv) {
    float q_t = aurea.time.x;
    float q_frame = floor(q_t * max(animRate, 1.0));
    float q_burst = step(1.0 - glitchAmount * 0.01,
                         fx_hash1(q_frame * 3.1 + seed));
    vec2 q_uv = uv;
    float q_row = floor(uv.y * max(displaceScale, 1.0));
    float q_slice = fx_hash(vec2(q_row, q_frame + seed)) - 0.5;
    q_uv.x += q_slice * (displaceAmount * 0.01) * 0.08
            * (0.25 + q_burst) * step(0.5, fx_hash1(q_row + q_frame));
    q_uv.x += sin(uv.y * 40.0 + q_t * wobbleSpeed * 6.2831853)
            * (wobbleAmount * 0.01) * 0.006;
    float q_roll = fract(q_t * rollSpeed * 0.05 + fx_hash1(seed));
    float q_band = exp(-pow((uv.y - q_roll) * 9.0, 2.0));
    q_uv.x += q_band * (rollAmount * 0.01) * 0.05;
    q_uv.y = fract(q_uv.y + q_t * rollSpeed * 0.002 * (rollAmount * 0.01));
    vec2 q_ch = fx_dir(chromaAngle) * fx_uv(vec2(chromaAmount, chromaAmount));
    vec4 q_cr = fx_src(q_uv + q_ch);
    vec4 q_cg = fx_src(q_uv);
    vec4 q_cb = fx_src(q_uv - q_ch);
    vec3 q_rgb = vec3(q_cr.r, q_cg.g, q_cb.b);
    float q_a = max(q_cr.a, max(q_cg.a, q_cb.a));
    vec3 q_st = q_a > 0.001 ? q_rgb / q_a : vec3(0.0);
    float q_luma = fx_luma(q_st);
    vec3 q_tinted = holoColor.rgb * (0.25 + q_luma * 1.5);
    vec3 q_col = mix(q_tinted, q_st * holoColor.rgb * 1.6,
                     clamp(keepColor * 0.01, 0.0, 1.0));
    q_col = lb_sat(q_col, saturation * 0.01);
    float q_scan = 0.5 + 0.5 * sin((uv.y * aurea.region.w
                     / max(scanSpacing, 0.5) + q_t * scanSpeed)
                     * 6.2831853);
    q_scan = pow(q_scan, max(scanSoftness, 0.1));
    q_col *= 1.0 - (scanAmount * 0.01) * (1.0 - q_scan) * 0.85;
    float q_inter = mod(floor(uv.y * aurea.region.w), 2.0);
    q_col *= 1.0 - (interlace * 0.01) * q_inter * 0.45;
    float q_sweep_y = fract(q_t * sweepSpeed * 0.14 + fx_hash1(seed * 2.0));
    float q_sweep = exp(-pow((uv.y - q_sweep_y)
                              / max(sweepWidth * 0.01, 0.005), 2.0));
    q_col += holoColor.rgb * q_sweep * (sweepAmount * 0.01) * 0.9 * q_a;
    float q_flick = 1.0 + lb_tnoise(q_t * flickerSpeed, seed)
                  * (flickerAmount * 0.01) * 0.55;
    q_col *= q_flick * (brightness * 0.01);
    float q_noise = fx_hash(floor(fx_px(uv) / max(noiseSize, 0.5))
                            + vec2(q_frame * 7.0, seed));
    q_col += (q_noise - 0.5) * (noiseAmount * 0.01) * 0.6 * q_a;
    float q_edge = 0.0;
    if (edgeAmount > 0.5) {
        float q_e = edgeWidth;
        float q_ring = 0.0;
        q_ring += fx_src(q_uv + fx_uv(vec2(q_e, 0.0))).a;
        q_ring += fx_src(q_uv - fx_uv(vec2(q_e, 0.0))).a;
        q_ring += fx_src(q_uv + fx_uv(vec2(0.0, q_e))).a;
        q_ring += fx_src(q_uv - fx_uv(vec2(0.0, q_e))).a;
        q_edge = clamp(q_a - q_ring * 0.25, 0.0, 1.0)
               + clamp(q_ring * 0.25 - q_a, 0.0, 1.0) * 0.6;
        q_col += edgeColor.rgb * q_edge * (edgeAmount * 0.01) * 1.6;
    }
    float q_alpha = q_a * clamp(opacity * 0.01, 0.0, 1.0);
    q_alpha *= 1.0 - (scanAmount * 0.01) * (1.0 - q_scan) * 0.35;
    return fx_out(vec4(max(q_col, vec3(0.0)), clamp(q_alpha, 0.0, 1.0)));
}
"""
HOLO_PASS2 = r"""
vec4 lb_effect_main(vec2 uv) {
    vec4 q_base = textureLod(fxa, uv, 0.0);
    vec3 q_col = fx_straight(q_base).rgb;
    float q_a = q_base.a;
    if (glowAmount > 0.5) {
        vec4 q_glow = fx_blur_tex(fxa, uv, glowRadius, lb_taps(glowQuality));
        q_col += fx_straight(q_glow).rgb * q_glow.a
               * (glowAmount * 0.01) * 1.4;
        q_a = max(q_a, q_glow.a * clamp(glowAmount * 0.008, 0.0, 1.0));
    }
    if (rayAmount > 0.5) {
        vec2 q_to = emitterPos - uv;
        float q_dist = length(q_to * aurea.region.zw);
        vec3 q_rays = vec3(0.0);
        float q_wsum = 0.0;
        for (int q_i = 0; q_i < 24; ++q_i) {
            float q_t = float(q_i) / 23.0;
            vec2 q_p = uv + q_to * q_t * clamp(rayLength * 0.01, 0.0, 1.5);
            float q_w = pow(1.0 - q_t, max(rayFalloff, 0.1));
            q_rays += textureLod(fxa, q_p, 0.0).rgb * q_w;
            q_wsum += q_w;
        }
        q_rays /= max(q_wsum, 1e-4);
        float q_fade = exp(-q_dist / max(rayReach, 1.0));
        q_col += q_rays * (rayAmount * 0.01) * q_fade * 1.8;
        q_a = max(q_a, clamp(fx_luma(q_rays) * (rayAmount * 0.01)
                             * q_fade, 0.0, 1.0));
    }
    if (basePlate > 0.5) {
        vec4 q_src = fx_src(uv);
        vec3 q_bg = fx_straight(q_src).rgb * (basePlate * 0.01);
        q_col = q_bg * (1.0 - q_a) + q_col * q_a;
        q_a = max(q_a, q_src.a * clamp(basePlate * 0.01, 0.0, 1.0));
    }
    int q_vm = int(floor(viewMode + 0.5));
    if (q_vm == 1) return fx_out(vec4(q_col * q_a, q_a));
    return fx_out(vec4(q_col, clamp(q_a, 0.0, 1.0)));
}
"""
PLUGINS.append(plug(
    "crates-hologram", "Crates Hologram", "ProductionCrate Stylize",
    "One-click sci-fi hologram: tinted projection with scan lines, "
    "chromatic aberration, displacement glitches, flicker, edge glow "
    "and light rays streaming from an emitter point.",
    [C("holoColor", "Colour", "#37C8FF"),
     F("keepColor", "Keep Source Colour (%)", 25, 0, 100),
     F("brightness", "Brightness (%)", 115, 0, 400),
     F("opacity", "Opacity (%)", 92, 0, 100),
     F("saturation", "Saturation (%)", 120, 0, 300),
     F("glowAmount", "Glow (%)", 55, 0, 300),
     F("glowRadius", "Glow Radius (px)", 26, 0, 300),
     E("glowQuality", "Glow Quality", QUALITY, 1),
     F("rayAmount", "Projection Rays (%)", 45, 0, 300),
     P("emitterPos", "Emitter Position", [0.5, 1.05]),
     F("rayLength", "Ray Length (%)", 85, 0, 150),
     F("rayReach", "Ray Reach (px)", 900, 50, 4000),
     F("rayFalloff", "Ray Falloff", 1.6, 0.2, 5),
     F("chromaAmount", "Chromatic Aberration (px)", 3, 0, 60),
     A("chromaAngle", "Aberration Angle", 90),
     F("scanSpacing", "Scan Line Spacing (px)", 4, 1, 40),
     F("scanAmount", "Scan Lines (%)", 55, 0, 100),
     F("scanSpeed", "Scan Line Speed", 1.2, -10, 10),
     F("scanSoftness", "Scan Line Sharpness", 1.4, 0.2, 6),
     F("interlace", "Interlace (%)", 30, 0, 100),
     F("displaceAmount", "Displacement (%)", 35, 0, 300),
     F("displaceScale", "Displacement Rows", 90, 4, 600),
     F("glitchAmount", "Glitch Bursts (%)", 30, 0, 100),
     F("wobbleAmount", "Wobble (%)", 25, 0, 300),
     F("wobbleSpeed", "Wobble Speed (Hz)", 0.7, 0, 8),
     F("rollAmount", "Vertical Roll (%)", 12, 0, 200),
     F("rollSpeed", "Roll Speed", 0.4, -4, 4),
     F("sweepAmount", "Sweep Band (%)", 40, 0, 300),
     F("sweepSpeed", "Sweep Speed", 0.8, -4, 4),
     F("sweepWidth", "Sweep Width (%)", 6, 0.5, 60),
     F("flickerAmount", "Flicker (%)", 28, 0, 100),
     F("flickerSpeed", "Flicker Speed (Hz)", 9, 0, 60),
     F("edgeAmount", "Edge Glow (%)", 65, 0, 300),
     F("edgeWidth", "Edge Width (px)", 3, 0.5, 40),
     C("edgeColor", "Edge Colour", "#BFF1FF"),
     F("noiseAmount", "Noise (%)", 18, 0, 100),
     F("noiseSize", "Noise Size (px)", 2, 0.5, 16),
     F("animRate", "Animation Rate (fps)", 18, 1, 60),
     F("basePlate", "Show Source Underneath (%)", 0, 0, 100),
     E("viewMode", "View", ["Result", "Premultiplied"], 0),
     F("seed", "Seed", 11, 0, 999)],
    [preset("Default"),
     preset("Alarm", holoColor="#FF3B30", edgeColor="#FFD2CC",
            flickerAmount=55, sweepAmount=90, sweepSpeed=1.6,
            glitchAmount=45),
     preset("Cyberpunk", holoColor="#FF2EA6", keepColor=55,
            chromaAmount=9, glowAmount=110, saturation=170,
            glitchAmount=60, displaceAmount=70),
     preset("Submarine", holoColor="#2EE6A8", scanAmount=75,
            wobbleAmount=80, wobbleSpeed=0.4, noiseAmount=35,
            brightness=95),
     preset("Matrix", holoColor="#39FF6A", scanSpacing=3, scanAmount=80,
            interlace=60, keepColor=5, noiseAmount=30),
     preset("Warning", holoColor="#FF2020", edgeAmount=140,
            flickerAmount=70, flickerSpeed=14, brightness=140),
     preset("Classic Blue", holoColor="#4DA6FF", scanAmount=40,
            rayAmount=70, glowAmount=70, flickerAmount=18),
     preset("Ghost Signal", opacity=55, brightness=80, noiseAmount=55,
            rollAmount=70, glitchAmount=75, displaceAmount=90),
     preset("Clean UI", scanAmount=18, interlace=0, glitchAmount=4,
            flickerAmount=6, noiseAmount=4, edgeAmount=35,
            chromaAmount=1),
     preset("Golden Oracle", holoColor="#FFC84D", edgeColor="#FFF3CC",
            glowAmount=90, rayAmount=80, saturation=140),
     preset("Violet Phantom", holoColor="#9D6BFF", keepColor=40,
            wobbleAmount=60, sweepAmount=70, opacity=80),
     preset("Broken Projector", rollAmount=140, rollSpeed=1.4,
            flickerAmount=85, glitchAmount=90, displaceAmount=130,
            noiseAmount=60, brightness=90),
     preset("Emitter Below", emitterPos=[0.5, 1.25], rayAmount=120,
            rayLength=110, glowAmount=65),
     preset("Over Footage", basePlate=65, opacity=85, scanAmount=45,
            glowAmount=45)],
    [dict(target="fxa", body=HOLO_PASS1),
     dict(inputs=["fxa"], body=HOLO_PASS2)],
    160))

# =====================================================================
# 3. Crates HyperGlitch - Amount = how much of the image glitches,
# Intensity = strength; art styles switch as it animates (vendor).
# =====================================================================
GLITCH_BODY = r"""
float lb_burst(float q_t, float q_rate, float q_duty) {
    float q_cell = floor(q_t * q_rate);
    float q_on = step(1.0 - q_duty, fx_hash1(q_cell * 7.7 + seed));
    float q_env = sin(fract(q_t * q_rate) * 3.14159265);
    return q_on * q_env;
}
vec4 lb_effect_main(vec2 uv) {
    float q_t = aurea.time.x * max(speed, 0.0) + phase;
    float q_frame = floor(q_t * max(animRate, 1.0));
    float q_burst = alwaysOn > 0.5 ? 1.0
                  : lb_burst(q_t, max(burstRate, 0.05), burstDuty * 0.01);
    vec2 q_c = uv - vec2(0.5);
    vec2 q_ruv = fx_rot(q_c * aurea.region.zw, rotation) / aurea.region.zw
               + vec2(0.5);
    float q_sc = max(scale * 0.01, 0.05);
    vec2 q_px = fx_px(q_ruv);
    float q_row_h = max(sliceHeight / q_sc, 1.0);
    float q_row = floor(q_px.y / q_row_h);
    float q_row_hash = fx_hash(vec2(q_row, q_frame + seed));
    float q_amt = clamp(amount * 0.01, 0.0, 1.0);
    float q_row_on = step(1.0 - q_amt, q_row_hash);
    vec2 q_block = floor(q_px / vec2(max(blockWidth / q_sc, 2.0),
                                     max(blockHeight / q_sc, 2.0)));
    float q_block_hash = fx_hash(q_block + vec2(q_frame * 3.0, seed));
    float q_block_on = step(1.0 - q_amt * 0.85, q_block_hash);
    float q_mask = max(q_row_on, q_block_on) * q_burst;
    float q_int = intensity * 0.01;
    vec2 q_uv = uv;
    q_uv.x += (q_row_hash - 0.5) * 2.0 * (sliceAmount * 0.01) * q_int
            * q_row_on * q_burst * 0.22;
    vec2 q_bshift = fx_hash2(q_block + q_frame) - 0.5;
    q_uv += q_bshift * (displace * 0.01) * q_int * q_block_on * q_burst
          * vec2(0.16, 0.07);
    q_uv.x += lb_tnoise(q_t * 24.0, seed) * (jitterAmount * 0.01)
            * q_int * q_burst * 0.02;
    q_uv.y += (fx_hash1(q_frame + seed) - 0.5) * (verticalJump * 0.01)
            * q_int * q_burst * 0.05;
    vec2 q_split = fx_dir(splitAngle)
                 * fx_uv(vec2(rgbSplit * q_int * (0.3 + q_mask), 0.0)
                         + vec2(baseSplit, baseSplit));
    vec4 q_cr = fx_src(lb_edge(q_uv + q_split, edgeMode));
    vec4 q_cg = fx_src(lb_edge(q_uv, edgeMode));
    vec4 q_cb = fx_src(lb_edge(q_uv - q_split, edgeMode));
    vec3 q_rgb = vec3(q_cr.r, q_cg.g, q_cb.b);
    float q_a = max(q_cr.a, max(q_cg.a, q_cb.a));
    vec3 q_st = q_a > 0.001 ? q_rgb / q_a : vec3(0.0);
    float q_style = fx_hash1(floor(q_t * max(styleRate, 0.05)) + seed * 3.0);
    float q_halftone_w = (halftoneMix * 0.01)
        * (styleSwitch > 0.5 ? step(0.33, q_style) : 1.0);
    if (q_halftone_w > 0.01) {
        vec2 q_cell = fx_px(q_ruv) / max(dotSize, 1.0);
        vec2 q_f = fract(q_cell) - 0.5;
        float q_l = fx_luma(q_st);
        float q_dot = smoothstep(0.5, 0.42,
                        length(q_f) / max(sqrt(clamp(q_l, 0.0, 1.0)), 0.05));
        vec3 q_ht = mix(popColor.rgb * 0.25, popColor.rgb, q_dot);
        q_st = mix(q_st, q_ht, clamp(q_halftone_w * q_mask, 0.0, 1.0));
    }
    float q_stripe_w = (stripeMix * 0.01)
        * (styleSwitch > 0.5 ? step(0.66, q_style) : 1.0);
    if (q_stripe_w > 0.01) {
        float q_band = mod(floor(q_px.x / max(stripeWidth, 1.0)
                                 + q_frame * 0.5), 3.0);
        vec3 q_stripe_col = q_band < 0.5 ? vec3(1.0, 0.15, 0.45)
                          : (q_band < 1.5 ? vec3(0.1, 0.9, 1.0)
                                          : vec3(1.0, 0.9, 0.15));
        q_st = mix(q_st, q_stripe_col * (0.3 + fx_luma(q_st)),
                   clamp(q_stripe_w * q_mask * 0.8, 0.0, 1.0));
    }
    float q_pop = step(1.0 - colorPop * 0.01 * q_amt,
                       fx_hash(q_block + vec2(9.0, q_frame)));
    q_st = mix(q_st, popColor.rgb * (0.4 + fx_luma(q_st) * 1.4),
               q_pop * q_burst * 0.85);
    float q_inv = step(1.0 - invertChance * 0.01 * q_amt,
                       fx_hash(vec2(q_row, q_frame * 5.0 + seed)));
    q_st = mix(q_st, vec3(1.0) - q_st, q_inv * q_burst);
    float q_post = posterize;
    if (q_post > 0.5) {
        float q_levels = max(q_post, 2.0);
        q_st = mix(q_st, floor(q_st * q_levels + 0.5) / q_levels,
                   clamp(q_mask, 0.0, 1.0));
    }
    float q_noise = fx_hash(floor(q_px / max(noiseSize, 0.5))
                            + vec2(q_frame * 11.0, seed));
    q_st += (q_noise - 0.5) * (noiseAmount * 0.01) * (0.3 + q_mask);
    q_st = lb_sat(q_st, 1.0 + (saturationBoost * 0.01) * q_mask);
    if (abs(hueSpin) > 0.001) {
        q_st = lb_hue(q_st, hueSpin * q_mask * q_burst);
    }
    q_st *= 1.0 + (flashAmount * 0.01) * q_burst * q_mask * 0.6;
    return fx_out(vec4(max(q_st, vec3(0.0)), clamp(q_a, 0.0, 1.0)));
}
"""
PLUGINS.append(plug(
    "crates-hyperglitch", "Crates HyperGlitch", "ProductionCrate Stylize",
    "Animated glitch generator mixing slice displacement, block shifts, "
    "chromatic aberration, halftone dots, colour stripes and pops; "
    "Amount sets how much of the frame glitches, Intensity how hard.",
    [F("amount", "Amount (%)", 55, 0, 100),
     F("intensity", "Intensity (%)", 100, 0, 400),
     F("scale", "Scale (%)", 100, 10, 600),
     A("rotation", "Rotation", 0),
     F("speed", "Speed", 1.0, 0, 6),
     B("alwaysOn", "Always On", False),
     F("burstRate", "Burst Rate (Hz)", 1.6, 0.05, 12),
     F("burstDuty", "Burst Duty (%)", 55, 1, 100),
     B("styleSwitch", "Switch Art Styles", True),
     F("styleRate", "Style Switch Rate (Hz)", 2.2, 0.05, 12),
     F("sliceAmount", "Slice Displacement (%)", 70, 0, 300),
     F("sliceHeight", "Slice Height (px)", 26, 1, 400),
     F("blockWidth", "Block Width (px)", 90, 4, 1200),
     F("blockHeight", "Block Height (px)", 34, 2, 800),
     F("displace", "Block Displacement (%)", 60, 0, 300),
     F("jitterAmount", "Jitter (%)", 30, 0, 200),
     F("verticalJump", "Vertical Jump (%)", 18, 0, 200),
     F("rgbSplit", "Chromatic Aberration (px)", 14, 0, 160),
     A("splitAngle", "Aberration Angle", 90),
     F("baseSplit", "Base Aberration (px)", 1.5, 0, 40),
     F("halftoneMix", "Halftone Style (%)", 55, 0, 100),
     F("dotSize", "Halftone Dot Size (px)", 9, 2, 60),
     F("stripeMix", "Stripe Style (%)", 45, 0, 100),
     F("stripeWidth", "Stripe Width (px)", 16, 2, 200),
     C("popColor", "Colour App Colour", "#FF2E88"),
     F("colorPop", "Colour App (%)", 35, 0, 100),
     F("invertChance", "Invert Slices (%)", 14, 0, 100),
     F("posterize", "Posterize Levels (0=Off)", 0, 0, 32),
     F("noiseAmount", "Noise (%)", 22, 0, 100),
     F("noiseSize", "Noise Size (px)", 2, 0.5, 24),
     F("saturationBoost", "Saturation Boost (%)", 35, -100, 300),
     A("hueSpin", "Hue Spin In Glitch", 0),
     F("flashAmount", "Flash (%)", 18, 0, 200),
     F("animRate", "Animation Rate (fps)", 14, 1, 60),
     F("phase", "Phase (s)", 0, 0, 60),
     E("edgeMode", "Edge Mode", EDGE, 1),
     F("seed", "Seed", 23, 0, 999)],
    [preset("Default"),
     preset("Tilted", rotation=14, rgbSplit=30, amount=65,
            intensity=130),
     preset("Multiverse", halftoneMix=90, stripeMix=80, colorPop=65,
            saturationBoost=90, amount=75, intensity=150,
            popColor="#FFD60A"),
     preset("Jittery", jitterAmount=110, animRate=24, burstDuty=85,
            sliceAmount=55, noiseAmount=45),
     preset("Subtle", amount=22, intensity=45, rgbSplit=5,
            halftoneMix=15, stripeMix=10, colorPop=8),
     preset("Corrupt", amount=90, intensity=220, sliceAmount=160,
            verticalJump=80, invertChance=40, noiseAmount=60,
            posterize=6),
     preset("Datamosh Blocks", blockWidth=220, blockHeight=120,
            displace=140, sliceAmount=25, amount=70),
     preset("RGB Split Only", sliceAmount=0, displace=0, halftoneMix=0,
            stripeMix=0, colorPop=0, rgbSplit=42, baseSplit=6,
            alwaysOn=True),
     preset("Halftone Pop", halftoneMix=100, styleSwitch=False,
            dotSize=12, popColor="#00C2FF", amount=80),
     preset("Stripe Riot", stripeMix=100, styleSwitch=False,
            stripeWidth=10, amount=85, intensity=140),
     preset("Slow Corruption", speed=0.35, burstRate=0.5,
            burstDuty=40, styleRate=0.7, intensity=160),
     preset("Strobe Glitch", burstRate=6, burstDuty=35, flashAmount=90,
            amount=70, animRate=30),
     preset("Mono Static", saturationBoost=-100, noiseAmount=80,
            colorPop=0, stripeMix=0, halftoneMix=30,
            popColor="#FFFFFF"),
     preset("Transition Hit", amount=100, intensity=260, burstRate=0.8,
            burstDuty=30, sliceAmount=200, rgbSplit=60,
            verticalJump=100)],
    [dict(body=GLITCH_BODY)],
    120))

# =====================================================================
# 4. Crates Light Wrap - background light bleeds onto foreground edges.
# Vendor controls: Background Blur, Wrap Width, Blend Mode, Exposure,
# Tint, Luminance Bias, Linear Workflow, Premult.
# =====================================================================
LW_PASS1 = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_bg;
    if (bgLayer_connected) {
        q_bg = textureLod(bgLayer, uv, 0.0);
    } else {
        q_bg = vec4(wrapColor.rgb, 1.0);
    }
    if (bgBlur > 0.5 && bgLayer_connected) {
        vec4 q_sum = q_bg * 2.0;
        float q_w = 2.0;
        for (int q_i = 0; q_i < 16; ++q_i) {
            float q_a = float(q_i) * 2.39996323;
            float q_r = bgBlur * sqrt((float(q_i) + 0.5) / 16.0);
            float q_wt = exp(-2.0 * float(q_i) / 16.0);
            q_sum += textureLod(bgLayer,
                        uv + fx_uv(vec2(cos(q_a), sin(q_a)) * q_r), 0.0) * q_wt;
            q_w += q_wt;
        }
        q_bg = q_sum / q_w;
    }
    vec3 q_st = fx_straight(q_bg).rgb;
    if (linearWorkflow < 0.5) q_st = fx_lin(fx_srgb(q_st));
    q_st = pow(max(q_st, vec3(0.0)), vec3(max(bgGamma, 0.05)));
    q_st = (q_st - vec3(0.18)) * (bgContrast * 0.01) + vec3(0.18);
    q_st *= pow(2.0, exposure);
    q_st = lb_sat(q_st, wrapSaturation * 0.01);
    q_st *= mix(vec3(1.0), tintColor.rgb * 1.8, clamp(tintAmount * 0.01, 0.0, 1.0));
    return fx_out(vec4(q_st, clamp(q_bg.a, 0.0, 1.0)));
}
"""
LW_PASS2 = r"""
vec4 lb_effect_main(vec2 uv) {
    vec4 q_src = fx_src(uv);
    vec4 q_fg = fx_straight(q_src);
    vec4 q_bg = textureLod(fxa, uv, 0.0);
    vec3 q_bg_rgb = fx_straight(q_bg).rgb;
    float q_a = q_src.a;
    float q_ring = 0.0;
    int q_taps = lb_taps(wrapQuality);
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_taps) break;
        float q_ang = float(q_i) * 2.39996323;
        float q_r = wrapWidth * (0.35 + 0.65 * sqrt((float(q_i) + 0.5)
                                                    / float(q_taps)));
        q_ring += fx_src(uv + fx_uv(vec2(cos(q_ang), sin(q_ang)) * q_r)).a;
    }
    q_ring /= float(q_taps);
    float q_band = clamp(q_a * (1.0 - q_ring), 0.0, 1.0);
    float q_outside = clamp(q_ring * (1.0 - q_a), 0.0, 1.0);
    q_band = pow(q_band, max(edgeFalloff, 0.05));
    float q_luma = fx_luma(q_bg_rgb);
    float q_bias = pow(clamp(q_luma * 1.6, 0.0, 1.0),
                       max(lumaBias, 0.05));
    q_bias = mix(1.0, q_bias, clamp(biasAmount * 0.01, 0.0, 1.0));
    q_bias *= lb_soft(q_luma, bgThreshold * 0.01, thresholdSoft * 0.01 + 0.001);
    float q_choke = clamp((q_a - choke * 0.005)
                          / max(1.0 - abs(choke) * 0.005, 0.05), 0.0, 1.0);
    q_band *= mix(1.0, q_choke, clamp(abs(choke) * 0.02, 0.0, 1.0));
    vec2 q_grad = vec2(fx_src(uv + fx_uv(vec2(3.0, 0.0))).a
                       - fx_src(uv - fx_uv(vec2(3.0, 0.0))).a,
                       fx_src(uv + fx_uv(vec2(0.0, 3.0))).a
                       - fx_src(uv - fx_uv(vec2(0.0, 3.0))).a);
    float q_dirw = 0.5 + 0.5 * dot(normalize(q_grad + vec2(1e-4)),
                                   fx_dir(dirAngle));
    q_band *= mix(1.0, q_dirw * 1.6, clamp(dirAmount * 0.01, 0.0, 1.0));
    q_band *= mix(1.0, clamp(fx_luma(q_fg.rgb) * 2.2, 0.0, 1.0),
                  clamp(protectDark * 0.01, 0.0, 1.0));
    q_band *= 0.55 + (edgeDetail * 0.01) * 0.9;
    float q_wrap = q_band * q_bias * (wrapAmount * 0.01);
    float q_halo = q_outside * q_bias * (outerGlow * 0.01);
    vec3 q_wrap_col = q_bg_rgb * (wrapIntensity * 0.01);
    if (abs(wrapHue) > 0.001) q_wrap_col = lb_hue(q_wrap_col, wrapHue);
    if (premult < 0.5) q_wrap_col *= max(q_a, 0.001);
    int q_bm = int(floor(blendMode + 0.5));
    float q_fx_mode = q_bm == 0 ? 3.0 : (q_bm == 1 ? 1.0
                      : (q_bm == 2 ? 4.0 : 0.0));
    vec3 q_blended = fx_blend(q_fg.rgb, q_wrap_col, q_fx_mode);
    vec3 q_col = mix(q_fg.rgb, q_blended, clamp(q_wrap, 0.0, 1.0));
    q_col += q_wrap_col * q_halo;
    float q_alpha = clamp(q_a + q_halo * 0.6, 0.0, 1.0);
    int q_cm = int(floor(composite + 0.5));
    if (q_cm == 1) {
        q_col = mix(q_bg_rgb, q_col, q_alpha);
        q_alpha = max(q_alpha, q_bg.a);
    } else if (q_cm == 2) {
        q_col = q_wrap_col * clamp(q_wrap + q_halo, 0.0, 1.0);
        q_alpha = clamp(q_wrap + q_halo, 0.0, 1.0);
    } else if (q_cm == 3) {
        q_col = vec3(clamp(q_wrap + q_halo, 0.0, 1.0));
        q_alpha = 1.0;
    }
    q_col = lb_sat(q_col, fgSaturation * 0.01);
    return fx_out(vec4(max(q_col, vec3(0.0)), q_alpha));
}
"""
PLUGINS.append(plug(
    "crates-light-wrap", "Crates Light Wrap", "ProductionCrate Light",
    "Bleeds blurred background light onto the foreground edges so "
    "composites sit in the plate: wrap width, exposure, tint, "
    "luminance bias and blend controls.",
    [L("bgLayer", "Background Layer"),
     C("wrapColor", "Wrap Colour (No Background)", "#FFD9A0"),
     F("bgBlur", "Background Blur (px)", 42, 0, 600),
     F("wrapWidth", "Wrap Width (px)", 26, 0, 400),
     F("wrapAmount", "Wrap Amount (%)", 85, 0, 300),
     F("wrapIntensity", "Wrap Intensity (%)", 100, 0, 500),
     E("blendMode", "Blend Mode", ["Screen", "Add", "Overlay", "Normal"], 0),
     F("exposure", "Exposure (stops)", 0.35, -4, 4),
     C("tintColor", "Tint Colour", "#FFFFFF"),
     F("tintAmount", "Tint (%)", 0, 0, 100),
     F("lumaBias", "Luminance Bias", 1.4, 0.1, 6),
     F("biasAmount", "Bias Amount (%)", 80, 0, 100),
     B("linearWorkflow", "Linear Workflow", True),
     B("premult", "Premult", True),
     F("edgeFalloff", "Edge Falloff", 1.3, 0.2, 5),
     F("bgThreshold", "Background Threshold (%)", 4, 0, 100),
     F("thresholdSoft", "Threshold Softness (%)", 22, 0, 100),
     F("wrapSaturation", "Wrap Saturation (%)", 110, 0, 300),
     F("fgSaturation", "Foreground Saturation (%)", 100, 0, 300),
     F("outerGlow", "Outer Halo (%)", 12, 0, 200),
     E("wrapQuality", "Wrap Quality", QUALITY, 1),
     F("choke", "Choke (%)", 0, -50, 90),
     F("dirAmount", "Directional Wrap (%)", 0, 0, 100),
     A("dirAngle", "Light Direction", 45),
     F("bgGamma", "Background Gamma", 1.0, 0.2, 3),
     F("bgContrast", "Background Contrast (%)", 100, 0, 300),
     A("wrapHue", "Wrap Hue Shift", 0),
     F("protectDark", "Protect Dark Foreground (%)", 0, 0, 100),
     F("edgeDetail", "Edge Detail (%)", 50, 0, 100),
     E("composite", "Composite",
       ["Foreground Only", "Over Background", "Wrap Only", "Wrap Matte"], 0),
     F("seed", "Seed", 5, 0, 999)],
    [preset("Default"),
     preset("Golden Hour", wrapColor="#FFB35C", exposure=0.9,
            wrapWidth=44, wrapAmount=120, tintColor="#FF9A3D",
            tintAmount=45),
     preset("Subtle Seat-In", wrapAmount=38, wrapWidth=14, bgBlur=70,
            exposure=-0.2, outerGlow=4),
     preset("Neon Backlight", wrapColor="#37E0FF", wrapIntensity=190,
            blendMode=1, outerGlow=55, wrapWidth=36),
     preset("Over Background", composite=1, wrapAmount=95),
     preset("Wrap Only Check", composite=2, wrapAmount=130),
     preset("Matte Check", composite=3),
     preset("Hard Rim", wrapWidth=9, edgeFalloff=0.55, wrapAmount=150,
            bgBlur=12, lumaBias=2.4),
     preset("Soft Haze Wrap", wrapWidth=90, bgBlur=160, edgeFalloff=2.2,
            wrapAmount=65, outerGlow=40),
     preset("Bright Sky Only", bgThreshold=38, thresholdSoft=30,
            lumaBias=2.8, wrapAmount=125),
     preset("Warm Interior", wrapColor="#FFC98A", tintAmount=30,
            tintColor="#FFB066", exposure=0.5, wrapSaturation=85),
     preset("Cold Night", wrapColor="#7FA8FF", exposure=0.2,
            wrapSaturation=70, wrapAmount=75, outerGlow=25),
     preset("Additive Fire", wrapColor="#FF7A2E", blendMode=1,
            wrapIntensity=230, wrapWidth=52, outerGlow=30),
     preset("No Bias Flat", biasAmount=0, bgThreshold=0,
            wrapAmount=90, blendMode=3)],
    [dict(scale=0.5, target="fxa", body=LW_PASS1),
     dict(inputs=["fxa"], body=LW_PASS2)],
    200))

# =====================================================================
# 5. Crates Easy Godrays (Claude's "Lightray") - volumetric rays.
# Vendor: Length (default 100, negative inverts), Quality, Blurring,
# Tint; older docs: Threshold Mode/Amount/Smoothness, Exposure, Decay,
# Direction, Chromatic Aberration, Blend, View.
# =====================================================================
GR_PASS1 = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_src(uv);
    if (blurring > 0.5) {
        q_src = fx_blur_src(uv, blurring, 24);
    }
    vec3 q_st = fx_straight(q_src).rgb;
    float q_key;
    int q_m = int(floor(thresholdMode + 0.5));
    if (q_m == 1) {
        float q_mx = max(q_st.r, max(q_st.g, q_st.b));
        float q_mn = min(q_st.r, min(q_st.g, q_st.b));
        q_key = q_mx - q_mn;
    } else if (q_m == 2) {
        q_key = q_src.a;
    } else {
        q_key = fx_luma(q_st);
    }
    float q_k = lb_soft(q_key, threshold * 0.01,
                        thresholdSmooth * 0.01 + 0.001);
    vec3 q_emit = q_st * q_k;
    if (occLayer_connected) {
        float q_occ = textureLod(occLayer, uv, 0.0).a;
        q_emit *= 1.0 - q_occ * clamp(occStrength * 0.01, 0.0, 1.0);
    }
    q_emit = lb_sat(q_emit, raySaturation * 0.01);
    return vec4(q_emit, q_k * q_src.a);
}
"""
GR_PASS2 = r"""
vec4 lb_effect_main(vec2 uv) {
    int q_steps = 12 + int(floor(quality + 0.5)) * 12;
    float q_len = rayLength * 0.01;
    vec2 q_delta;
    if (directionMode > 0.5) {
        q_delta = fx_dir(rayAngle) * fx_uv(vec2(rayReach, rayReach))
                * q_len;
    } else {
        q_delta = (uv - center) * q_len;
    }
    vec3 q_sum = vec3(0.0);
    float q_wsum = 0.0;
    float q_jit = fx_hash(fx_px(uv) + seed) / float(q_steps);
    float q_ch = chromaAmount * 0.01;
    for (int q_i = 0; q_i < 48; ++q_i) {
        if (q_i >= q_steps) break;
        float q_t = (float(q_i) + 0.5) / float(q_steps) + q_jit;
        float q_w = pow(max(1.0 - q_t, 0.0), max(decay, 0.05) * 2.0);
        float q_noise = 1.0 + (fx_noise(vec2(q_t * noiseScale,
                        fx_hash(floor(fx_px(uv) * 0.02) + seed) * 40.0
                        + aurea.time.x * noiseSpeed)) - 0.5)
                        * (rayNoise * 0.01) * 1.6;
        vec2 q_p = uv - q_delta * q_t;
        vec3 q_s;
        q_s.r = textureLod(fxa, uv - q_delta * q_t * (1.0 + q_ch), 0.0).r;
        q_s.g = textureLod(fxa, q_p, 0.0).g;
        q_s.b = textureLod(fxa, uv - q_delta * q_t * (1.0 - q_ch), 0.0).b;
        q_sum += q_s * q_w * max(q_noise, 0.0);
        q_wsum += q_w;
    }
    vec3 q_rays = q_sum / max(q_wsum, 1e-4);
    float q_center_fade = 1.0;
    if (directionMode < 0.5) {
        float q_d = length((uv - center) * aurea.region.zw);
        q_center_fade = exp(-q_d / max(centerReach, 1.0)
                            * (centerFalloff * 0.01));
    }
    float q_flick = 1.0 + lb_tnoise(aurea.time.x * flickerSpeed, seed)
                  * (flickerAmount * 0.01) * 0.5;
    q_rays *= (exposure * 0.01) * q_center_fade * q_flick;
    q_rays *= mix(vec3(1.0), tintColor.rgb * 1.7,
                  clamp(tintAmount * 0.01, 0.0, 1.0));
    if (abs(rayHue) > 0.001) q_rays = lb_hue(q_rays, rayHue);
    vec4 q_src = fx_src(uv);
    vec3 q_base = fx_straight(q_src).rgb;
    int q_vm = int(floor(viewMode + 0.5));
    if (q_vm == 1) {
        return fx_out(vec4(q_rays, clamp(fx_luma(q_rays) * 2.0, 0.0, 1.0)));
    }
    float q_bm = blendMode > 0.5 ? 1.0 : 3.0;
    vec3 q_col = fx_blend(q_base, q_base + q_rays, q_bm);
    q_col = mix(q_base, q_col, clamp(rayOpacity * 0.01, 0.0, 1.0));
    float q_a = max(q_src.a, clamp(fx_luma(q_rays), 0.0, 1.0)
                              * clamp(rayOpacity * 0.01, 0.0, 1.0));
    return fx_out(vec4(max(q_col, vec3(0.0)), q_a));
}
"""
PLUGINS.append(plug(
    "crates-lightray", "Crates Easy Godrays", "ProductionCrate Light",
    "Volumetric godrays streaming from bright areas or a light point: "
    "threshold extraction, radial decay accumulation, tint, chromatic "
    "fringing and flicker.",
    [F("rayLength", "Length (%)", 100, -200, 300),
     E("quality", "Quality", QUALITY, 2),
     F("blurring", "Blurring (px)", 6, 0, 200),
     C("tintColor", "Tint Colour", "#FFE9C4"),
     F("tintAmount", "Tint (%)", 35, 0, 100),
     E("thresholdMode", "Threshold Mode", ["Luma", "Chroma", "Alpha"], 0),
     F("threshold", "Threshold (%)", 42, 0, 100),
     F("thresholdSmooth", "Threshold Smoothness (%)", 30, 0, 100),
     F("exposure", "Exposure (%)", 130, 0, 600),
     F("decay", "Decay", 1.15, 0.05, 4),
     P("center", "Light Position", [0.5, 0.32]),
     E("directionMode", "Direction", ["Radial From Light", "Parallel"], 0),
     A("rayAngle", "Ray Direction", 180),
     F("rayReach", "Parallel Reach (px)", 700, 10, 4000),
     F("chromaAmount", "Chromatic Aberration (%)", 6, 0, 60),
     E("blendMode", "Blend Mode", ["Screen", "Add"], 0),
     E("viewMode", "View", ["Final Composite", "Rays Solo"], 0),
     F("rayOpacity", "Ray Opacity (%)", 100, 0, 100),
     F("raySaturation", "Ray Saturation (%)", 110, 0, 300),
     A("rayHue", "Ray Hue Shift", 0),
     F("centerFalloff", "Centre Falloff (%)", 35, 0, 200),
     F("centerReach", "Centre Reach (px)", 1100, 50, 6000),
     F("rayNoise", "Ray Noise (%)", 22, 0, 100),
     F("noiseScale", "Noise Scale", 5, 0.5, 30),
     F("noiseSpeed", "Noise Speed", 0.25, -4, 4),
     F("flickerAmount", "Flicker (%)", 8, 0, 100),
     F("flickerSpeed", "Flicker Speed (Hz)", 2.5, 0, 30),
     L("occLayer", "Occluder Layer"),
     F("occStrength", "Occluder Strength (%)", 85, 0, 100),
     F("seed", "Seed", 9, 0, 999)],
    [preset("Default"),
     preset("Sunset Shafts", center=[0.5, 0.62], tintColor="#FF9A3D",
            tintAmount=70, threshold=30, exposure=180, rayLength=140),
     preset("Forest Canopy", center=[0.72, 0.1], threshold=48,
            decay=1.5, rayNoise=55, noiseScale=9, exposure=150),
     preset("Hologram Projector", directionMode=1, rayAngle=0,
            tintColor="#37C8FF", tintAmount=80, threshold=25,
            chromaAmount=14),
     preset("Underwater", center=[0.5, 0.05], tintColor="#4DD8FF",
            tintAmount=65, rayNoise=70, noiseSpeed=0.6, decay=1.8),
     preset("Explosion Rays", center=[0.5, 0.5], rayLength=220,
            exposure=260, threshold=55, blendMode=1, chromaAmount=18),
     preset("Soft Window Light", blurring=42, threshold=35,
            exposure=85, decay=0.8, rayNoise=12),
     preset("Rays Solo Matte", viewMode=1, exposure=170),
     preset("Inverted Suck-In", rayLength=-120, exposure=160,
            center=[0.5, 0.5]),
     preset("Chroma Streaks", chromaAmount=38, threshold=38,
            exposure=190, rayLength=160),
     preset("Candle Flicker", center=[0.5, 0.55], flickerAmount=55,
            flickerSpeed=7, tintColor="#FFB35C", tintAmount=75,
            rayLength=70, exposure=110),
     preset("Parallel Blinds", directionMode=1, rayAngle=135,
            rayReach=1100, rayNoise=65, noiseScale=14, threshold=40),
     preset("Alpha Logo Rays", thresholdMode=2, threshold=8,
            exposure=200, rayLength=180, tintAmount=20),
     preset("Faint Atmosphere", exposure=55, threshold=22,
            thresholdSmooth=70, decay=0.6, blurring=30)],
    [dict(scale=0.5, target="fxa", body=GR_PASS1),
     dict(inputs=["fxa"], body=GR_PASS2)],
    320))

# =====================================================================
# 6/7. Crates Long Gradient / Crates Long Shadow - flat-design trail
# extruded from the layer alpha along an angle (alpha march).
# =====================================================================
def _long_body(gradient):
    col = r"""
    vec3 q_trail_col;
    if (useMidColor > 0.5) {
        float q_mp = clamp(midPosition * 0.01, 0.02, 0.98);
        q_trail_col = q_t01 < q_mp
            ? mix(colorA.rgb, colorMid.rgb, q_t01 / q_mp)
            : mix(colorMid.rgb, colorB.rgb, (q_t01 - q_mp) / (1.0 - q_mp));
    } else {
        q_trail_col = mix(colorA.rgb, colorB.rgb, q_t01);
    }
    if (abs(hueAlong) > 0.001) q_trail_col = lb_hue(q_trail_col, hueAlong * q_t01);
    q_trail_col = lb_sat(q_trail_col, trailSaturation * 0.01);
""" if gradient else r"""
    vec3 q_trail_col = shadowColor.rgb;
    if (gradientShadow > 0.5) {
        q_trail_col = mix(shadowColor.rgb, shadowEndColor.rgb, q_t01);
    }
    if (abs(hueAlong) > 0.001) q_trail_col = lb_hue(q_trail_col, hueAlong * q_t01);
    q_trail_col = lb_sat(q_trail_col, trailSaturation * 0.01);
"""
    return r"""
float lb_mask_at(vec2 q_uv) {
    vec4 q_c = fx_src(q_uv);
    float q_m = q_c.a;
    if (sourceMode > 0.5) {
        q_m = fx_luma(fx_straight(q_c).rgb) * q_c.a;
    }
    return lb_soft(q_m, alphaThreshold * 0.01 - growAmount * 0.004,
                   edgeSoftness * 0.01 + 0.001);
}
vec4 lb_effect_main(vec2 uv) {
    vec4 q_src = fx_src(uv);
    vec3 q_fg = fx_straight(q_src).rgb;
    float q_self = lb_mask_at(uv);
    vec2 q_dir = fx_dir(castAngle);
    vec2 q_perp = vec2(-q_dir.y, q_dir.x);
    float q_len = max(castLength, 1.0);
    int q_steps = 16 + int(floor(quality + 0.5)) * 10;
    float q_jit = fx_hash(fx_px(uv) + seed);
    float q_hit = -1.0;
    float q_hit_a = 0.0;
    for (int q_i = 0; q_i < 46; ++q_i) {
        if (q_i >= q_steps) break;
        float q_t = (float(q_i) + q_jit) / float(q_steps);
        float q_dist = startOffset + q_t * q_len;
        float q_taper = mix(1.0, taper * 0.01, q_t);
        vec2 q_p = uv - fx_uv(q_dir * q_dist + q_perp * perpOffset);
        vec2 q_off = (uv - vec2(0.5)) * aurea.region.zw;
        q_p += fx_uv(q_perp * dot(q_off, q_perp) * (1.0 / max(q_taper, 0.05) - 1.0)
                     * step(0.001, abs(taper - 100.0)));
        float q_m = lb_mask_at(q_p);
        if (softEdges > 0.5) {
            q_m = max(q_m, lb_mask_at(q_p + fx_uv(q_perp * softEdges)) * 0.7);
            q_m = max(q_m, lb_mask_at(q_p - fx_uv(q_perp * softEdges)) * 0.7);
        }
        if (q_m > 0.02 && q_hit < 0.0) {
            q_hit = q_dist;
            q_hit_a = q_m;
        }
    }
    float q_t01 = q_hit < 0.0 ? 1.0 : clamp(q_hit / q_len, 0.0, 1.0);
    float q_fade = pow(1.0 - q_t01, max(fadeCurve, 0.05));
    q_fade = mix(1.0, q_fade, clamp(fadeAmount * 0.01, 0.0, 1.0));
    float q_end = 1.0 - lb_soft(q_t01, endFadeStart * 0.01,
                                max(1.0 - endFadeStart * 0.01, 0.01));
    float q_break = 1.0;
    if (breakupAmount > 0.5) {
        float q_n = fx_fbm(fx_px(uv) / max(breakupScale, 1.0)
                           + seed, 3);
        q_break = clamp(1.0 - (breakupAmount * 0.01)
                        * smoothstep(0.45, 0.75, q_n) * q_t01, 0.0, 1.0);
    }
    float q_jit_len = 1.0 - (lengthJitter * 0.01)
        * fx_noise(fx_px(uv) * 0.01 + seed) * q_t01;
    float q_trail_a = q_hit < 0.0 ? 0.0
        : q_hit_a * q_fade * q_end * q_break * q_jit_len
          * (trailOpacity * 0.01);
""" + col + r"""
    q_trail_col *= 1.0 - (darkenAlong * 0.01) * q_t01;
    q_trail_col = pow(max(q_trail_col, vec3(0.0)),
                      vec3(max(trailGamma, 0.05)));
    int q_cm = int(floor(composite + 0.5));
    vec3 q_col;
    float q_a;
    if (q_cm == 1) {
        q_col = q_trail_col;
        q_a = clamp(q_trail_a, 0.0, 1.0);
    } else if (q_cm == 2) {
        q_col = q_fg;
        q_a = q_src.a;
    } else {
        float q_over = clamp(q_src.a * (fgOpacity * 0.01), 0.0, 1.0);
        q_col = mix(q_trail_col, q_fg, q_over);
        q_a = clamp(q_over + q_trail_a * (1.0 - q_over), 0.0, 1.0);
    }
    if (fillAmount > 0.5 && fillLayer_connected) {
        vec4 q_fill = textureLod(fillLayer, uv, 0.0);
        q_col = mix(q_col, fx_straight(q_fill).rgb,
                    clamp(q_trail_a * (fillAmount * 0.01), 0.0, 1.0));
    }
    return fx_out(vec4(max(q_col, vec3(0.0)), q_a));
}
"""

LONG_COMMON = [
    A("castAngle", "Angle", 135),
    F("castLength", "Length (px)", 620, 0, 4000),
    F("startOffset", "Start Offset (px)", 0, -200, 1000),
    F("trailOpacity", "Opacity (%)", 100, 0, 100),
    F("fadeAmount", "Fade (%)", 55, 0, 100),
    F("fadeCurve", "Fade Curve", 1.4, 0.1, 6),
    F("endFadeStart", "End Fade Start (%)", 82, 0, 100),
    F("alphaThreshold", "Alpha Threshold (%)", 12, 0, 95),
    F("edgeSoftness", "Edge Softness (%)", 18, 0, 100),
    F("softEdges", "Trail Softness (px)", 0, 0, 60),
    F("taper", "Taper (%)", 100, 10, 400),
    E("sourceMode", "Source", ["Alpha", "Luma x Alpha"], 0),
    F("breakupAmount", "Breakup (%)", 0, 0, 100),
    F("breakupScale", "Breakup Scale (px)", 60, 4, 800),
    A("hueAlong", "Hue Shift Along Trail", 0),
    F("trailSaturation", "Trail Saturation (%)", 100, 0, 300),
    F("darkenAlong", "Darken Along Trail (%)", 0, -100, 100),
    F("fgOpacity", "Foreground Opacity (%)", 100, 0, 100),
    L("fillLayer", "Trail Fill Layer"),
    F("fillAmount", "Trail Fill (%)", 0, 0, 100),
    E("composite", "Composite",
      ["Trail + Foreground", "Trail Only", "Foreground Only"], 0),
    F("perpOffset", "Sideways Offset (px)", 0, -600, 600),
    F("growAmount", "Grow / Shrink (%)", 0, -90, 90),
    F("lengthJitter", "Length Jitter (%)", 0, 0, 100),
    F("trailGamma", "Trail Gamma", 1.0, 0.2, 3),
    E("quality", "Quality", QUALITY, 2),
    F("seed", "Seed", 3, 0, 999),
]

PLUGINS.append(plug(
    "crates-long-gradient", "Crates Long Gradient", "ProductionCrate Stylize",
    "Extends text and shapes into a long flat-design gradient trail "
    "with start, mid and end colours, fade, taper and breakup.",
    [C("colorA", "Start Colour", "#FF5E8A"),
     C("colorB", "End Colour", "#3D5BFF"),
     B("useMidColor", "Use Mid Colour", True),
     C("colorMid", "Mid Colour", "#FFB35C"),
     F("midPosition", "Mid Position (%)", 45, 2, 98)]
    + LONG_COMMON,
    [preset("Default"),
     preset("Sunset Poster", colorA="#FF7A2E", colorMid="#FF2E88",
            colorB="#5B2EE5", castAngle=135, castLength=900),
     preset("Ocean Depth", colorA="#37E0FF", colorMid="#2E7BFF",
            colorB="#0B1E5B", castAngle=160),
     preset("Candy Flat", colorA="#FFD6F2", colorMid="#FF8FD0",
            colorB="#8FD0FF", fadeAmount=25, castLength=480),
     preset("Mono Ink", colorA="#2B2B33", colorB="#8A8A96",
            useMidColor=False, trailSaturation=0),
     preset("Rainbow Run", hueAlong=300, colorA="#FF4040",
            colorMid="#FFD60A", colorB="#37E0FF", castLength=1100),
     preset("Short Stub", castLength=180, fadeAmount=80),
     preset("Endless Trail", castLength=2400, fadeAmount=35,
            endFadeStart=92),
     preset("Upwards Lift", castAngle=315, colorA="#6DFFD8",
            colorB="#2E5BFF"),
     preset("Tapered Wedge", taper=35, castLength=800),
     preset("Flared Fan", taper=260, castLength=700, fadeAmount=70),
     preset("Grunge Breakup", breakupAmount=75, breakupScale=36,
            colorA="#C9A227", colorB="#3A2E12"),
     preset("Trail Only", composite=1),
     preset("Soft Dream", softEdges=14, edgeSoftness=55,
            colorA="#FFC4E1", colorMid="#C4B5FD", colorB="#93C5FD",
            fadeAmount=75)],
    [dict(body=_long_body(True))],
    1600))

PLUGINS.append(plug(
    "crates-long-shadow", "Crates Long Shadow", "ProductionCrate Stylize",
    "Classic flat-design long shadow extruded from the layer alpha in "
    "one step, with fade, taper, gradient and breakup controls.",
    [C("shadowColor", "Shadow Colour", "#23232E"),
     B("gradientShadow", "Gradient Shadow", False),
     C("shadowEndColor", "Shadow End Colour", "#6B7280")]
    + LONG_COMMON,
    [preset("Default"),
     preset("Flat Icon", castAngle=135, castLength=420, fadeAmount=8,
            trailOpacity=88),
     preset("Poster Diagonal", castLength=1100, fadeAmount=45,
            shadowColor="#1B1B26"),
     preset("Soft Studio", softEdges=18, edgeSoftness=60,
            fadeAmount=85, trailOpacity=55),
     preset("Warm Grey", shadowColor="#5B4A3A", fadeAmount=60),
     preset("Blue Hour", shadowColor="#1E2A5A", gradientShadow=True,
            shadowEndColor="#7FA8FF"),
     preset("Short Drop", castLength=140, fadeAmount=70,
            trailOpacity=70),
     preset("Endless", castLength=2600, fadeAmount=25,
            endFadeStart=94),
     preset("Left Cast", castAngle=225, castLength=750),
     preset("Tapered", taper=40, castLength=850),
     preset("Flared", taper=240, castLength=650, fadeAmount=65),
     preset("Distressed", breakupAmount=80, breakupScale=28,
            shadowColor="#111116"),
     preset("Shadow Only", composite=1),
     preset("Coloured Pop", shadowColor="#FF2E88", gradientShadow=True,
            shadowEndColor="#FFD60A", fadeAmount=50)],
    [dict(body=_long_body(False))],
    1600))

# =====================================================================
# 8. Crates Pixelate - per-channel (R/G/B) pixel size, rotation and
# position, luma texture maps, optional blur (vendor).
# =====================================================================
PIX_BODY = r"""
vec2 lb_cell_uv(vec2 q_px, float q_size, float q_aspect, float q_rot,
                vec2 q_origin, float q_jitter, vec2 q_seed_off) {
    vec2 q_p = fx_rot(q_px - q_origin, -q_rot);
    vec2 q_cell = vec2(max(q_size, 1.0), max(q_size * q_aspect, 1.0));
    vec2 q_id = floor(q_p / q_cell);
    vec2 q_center = (q_id + 0.5) * q_cell;
    if (q_jitter > 0.5) {
        q_center += (fx_hash2(q_id + q_seed_off) - 0.5) * q_cell
                  * (q_jitter * 0.01);
    }
    return fx_rot(q_center, q_rot) + q_origin;
}
float lb_shape_mask(vec2 q_px, float q_size, float q_aspect, float q_rot,
                    vec2 q_origin) {
    vec2 q_p = fx_rot(q_px - q_origin, -q_rot);
    vec2 q_cell = vec2(max(q_size, 1.0), max(q_size * q_aspect, 1.0));
    vec2 q_f = abs(fract(q_p / q_cell) - 0.5) * 2.0;
    int q_m = int(floor(cellShape + 0.5));
    float q_d;
    if (q_m == 1) q_d = length(q_f);
    else if (q_m == 2) q_d = q_f.x + q_f.y;
    else if (q_m == 3) q_d = max(q_f.x * 0.866 + q_f.y * 0.5, q_f.y);
    else q_d = max(q_f.x, q_f.y);
    float q_r = clamp(dotSize * 0.01, 0.02, 1.6);
    return 1.0 - smoothstep(q_r - max(cellSoftness * 0.01, 0.001),
                            q_r + max(cellSoftness * 0.01, 0.001), q_d);
}
float lb_grid_line(vec2 q_px, float q_size, float q_aspect, float q_rot,
                   vec2 q_origin) {
    vec2 q_p = fx_rot(q_px - q_origin, -q_rot);
    vec2 q_cell = vec2(max(q_size, 1.0), max(q_size * q_aspect, 1.0));
    vec2 q_f = abs(fract(q_p / q_cell) - 0.5) * q_cell;
    float q_d = min(q_cell.x * 0.5 - q_f.x, q_cell.y * 0.5 - q_f.y);
    return 1.0 - smoothstep(gridWidth * 0.5, gridWidth * 0.5 + 1.0, q_d);
}
vec4 lb_effect_main(vec2 uv) {
    vec2 q_px = fx_px(uv);
    vec2 q_origin = origin * aurea.region.zw;
    float q_size = pixelSize;
    if (mapLayer_connected && mapInfluence > 0.5) {
        vec4 q_map = textureLod(mapLayer, uv, 0.0);
        float q_mv = fx_luma(fx_straight(q_map).rgb);
        if (mapInvert > 0.5) q_mv = 1.0 - q_mv;
        float q_mapped = mix(mapMinSize, mapMaxSize, q_mv);
        q_size = mix(q_size, q_mapped, clamp(mapInfluence * 0.01, 0.0, 1.0));
    }
    float q_aspect = max(aspect * 0.01, 0.05);
    vec3 q_rgb = vec3(0.0);
    float q_a = 0.0;
    vec3 q_sizes = vec3(q_size * rSize * 0.01, q_size * gSize * 0.01,
                        q_size * bSize * 0.01);
    vec3 q_rots = vec3(rotation + rRotation, rotation + gRotation,
                       rotation + bRotation);
    for (int q_ch = 0; q_ch < 3; ++q_ch) {
        float q_sz = q_ch == 0 ? q_sizes.x : (q_ch == 1 ? q_sizes.y : q_sizes.z);
        float q_rt = q_ch == 0 ? q_rots.x : (q_ch == 1 ? q_rots.y : q_rots.z);
        vec2 q_off = q_ch == 0 ? vec2(rOffsetX, rOffsetY)
                   : (q_ch == 1 ? vec2(gOffsetX, gOffsetY)
                                : vec2(bOffsetX, bOffsetY));
        vec2 q_cpx = lb_cell_uv(q_px, q_sz, q_aspect, q_rt,
                                q_origin + q_off, cellJitter,
                                vec2(float(q_ch) * 13.0, seed));
        vec2 q_cuv = fx_uv(q_cpx);
        vec4 q_s = fx_src(lb_edge(q_cuv, edgeMode));
        if (sampleAverage > 0.5) {
            vec2 q_q = fx_uv(vec2(q_sz, q_sz * q_aspect) * 0.25);
            q_s += fx_src(lb_edge(q_cuv + q_q, edgeMode));
            q_s += fx_src(lb_edge(q_cuv - q_q, edgeMode));
            q_s += fx_src(lb_edge(q_cuv + vec2(q_q.x, -q_q.y), edgeMode));
            q_s += fx_src(lb_edge(q_cuv + vec2(-q_q.x, q_q.y), edgeMode));
            q_s *= 0.2;
        }
        vec3 q_st = fx_straight(q_s).rgb;
        if (q_ch == 0) { q_rgb.r = q_st.r; q_a = max(q_a, q_s.a); }
        else if (q_ch == 1) { q_rgb.g = q_st.g; q_a = max(q_a, q_s.a); }
        else { q_rgb.b = q_st.b; q_a = max(q_a, q_s.a); }
    }
    if (preBlur > 0.5) {
        vec4 q_blur = fx_blur_src(uv, preBlur, 24);
        q_rgb = mix(q_rgb, fx_straight(q_blur).rgb,
                    clamp(blurMix * 0.01, 0.0, 1.0));
    }
    float q_mask = lb_shape_mask(q_px, q_size, q_aspect, rotation, q_origin);
    vec4 q_src = fx_src(uv);
    vec3 q_bg = fx_straight(q_src).rgb;
    if (bgMode > 0.5) q_bg = bgColor.rgb;
    q_rgb = mix(q_bg, q_rgb, q_mask);
    q_a = mix(q_src.a, q_a, q_mask);
    if (paletteLevels > 0.5) {
        float q_lv = max(paletteLevels, 2.0);
        vec3 q_q = floor(q_rgb * q_lv + 0.5) / q_lv;
        float q_dith = (lb_bayer4(q_px / max(ditherScale, 0.5)) - 0.5)
                     * (ditherAmount * 0.01) / q_lv;
        q_rgb = mix(q_rgb, q_q + q_dith, clamp(paletteMix * 0.01, 0.0, 1.0));
    }
    if (gridOpacity > 0.5 && gridWidth > 0.05) {
        float q_g = lb_grid_line(q_px, q_size, q_aspect, rotation, q_origin);
        q_rgb = mix(q_rgb, gridColor.rgb,
                    q_g * clamp(gridOpacity * 0.01, 0.0, 1.0));
        q_a = max(q_a, q_g * clamp(gridOpacity * 0.01, 0.0, 1.0));
    }
    q_rgb = lb_sat(q_rgb, saturation * 0.01);
    return fx_out(vec4(max(q_rgb, vec3(0.0)), clamp(q_a, 0.0, 1.0)));
}
"""
PLUGINS.append(plug(
    "crates-pixelate", "Crates Pixelate", "ProductionCrate Stylize",
    "Customisable pixelation with independent size, rotation and "
    "offset for each RGB channel, cell shapes, grid lines, palette "
    "quantising and luma-map driven cell size.",
    [F("pixelSize", "Pixel Size (px)", 18, 1, 400),
     F("aspect", "Pixel Aspect (%)", 100, 10, 800),
     A("rotation", "Rotation", 0),
     P("origin", "Origin", [0.5, 0.5]),
     F("rSize", "Red Size (%)", 100, 5, 800),
     A("rRotation", "Red Rotation Offset", 0),
     F("rOffsetX", "Red Offset X (px)", 0, -400, 400),
     F("rOffsetY", "Red Offset Y (px)", 0, -400, 400),
     F("gSize", "Green Size (%)", 100, 5, 800),
     A("gRotation", "Green Rotation Offset", 0),
     F("gOffsetX", "Green Offset X (px)", 0, -400, 400),
     F("gOffsetY", "Green Offset Y (px)", 0, -400, 400),
     F("bSize", "Blue Size (%)", 100, 5, 800),
     A("bRotation", "Blue Rotation Offset", 0),
     F("bOffsetX", "Blue Offset X (px)", 0, -400, 400),
     F("bOffsetY", "Blue Offset Y (px)", 0, -400, 400),
     E("cellShape", "Cell Shape", ["Square", "Circle", "Diamond", "Hexagon"], 0),
     F("dotSize", "Dot Size (%)", 100, 5, 160),
     F("cellSoftness", "Cell Softness (%)", 4, 0, 60),
     F("cellJitter", "Cell Jitter (%)", 0, 0, 100),
     F("gridWidth", "Grid Width (px)", 1, 0, 40),
     C("gridColor", "Grid Colour", "#101018"),
     F("gridOpacity", "Grid Opacity (%)", 0, 0, 100),
     E("bgMode", "Between Cells", ["Source", "Solid Colour"], 0),
     C("bgColor", "Between-Cells Colour", "#0A0A12"),
     F("paletteLevels", "Palette Levels (0=Off)", 0, 0, 64),
     F("paletteMix", "Palette Mix (%)", 100, 0, 100),
     F("ditherAmount", "Dither (%)", 40, 0, 100),
     F("ditherScale", "Dither Scale (px)", 2, 0.5, 32),
     L("mapLayer", "Texture / Luma Map Layer"),
     F("mapInfluence", "Map Influence (%)", 0, 0, 100),
     F("mapMinSize", "Map Min Size (px)", 4, 1, 400),
     F("mapMaxSize", "Map Max Size (px)", 64, 1, 800),
     B("mapInvert", "Invert Map", False),
     F("preBlur", "Blur (px)", 0, 0, 200),
     F("blurMix", "Blur Mix (%)", 50, 0, 100),
     B("sampleAverage", "Average Cell Samples", True),
     F("saturation", "Saturation (%)", 105, 0, 300),
     E("edgeMode", "Edge Mode", EDGE, 1),
     F("seed", "Seed", 4, 0, 999)],
    [preset("Default"),
     preset("Retro Game", pixelSize=12, paletteLevels=6, ditherAmount=70,
            saturation=130, sampleAverage=False),
     preset("Censor Mosaic", pixelSize=42, sampleAverage=True,
            saturation=95),
     preset("RGB Drift", rOffsetX=26, bOffsetX=-26, rSize=130,
            bSize=75, pixelSize=20),
     preset("Channel Twist", rRotation=18, gRotation=-9, bRotation=32,
            pixelSize=24),
     preset("LED Wall", cellShape=1, dotSize=72, bgMode=1,
            gridOpacity=0, pixelSize=16, saturation=140),
     preset("Diamond Tiles", cellShape=2, dotSize=95, pixelSize=30,
            gridOpacity=35, gridWidth=2),
     preset("Hex Screen", cellShape=3, dotSize=92, pixelSize=26,
            bgMode=1, bgColor="#05070D"),
     preset("Tall Pixels", aspect=320, pixelSize=14),
     preset("Wide Strips", aspect=22, pixelSize=34),
     preset("Rotated Grid", rotation=24, pixelSize=20,
            gridOpacity=45, gridWidth=2),
     preset("Poster Pixels", pixelSize=28, paletteLevels=4,
            paletteMix=90, saturation=150),
     preset("Soft Mosaic", pixelSize=22, preBlur=26, blurMix=65,
            cellSoftness=22),
     preset("Jitter Tiles", cellJitter=55, pixelSize=30,
            gridOpacity=25)],
    [dict(body=PIX_BODY)],
    80))

# =====================================================================
# 9. Crates Rain - rain on glass: droplets, refraction + variation,
# depth of field / focal point, dual highlights, fog, water tint,
# speed / friction / wind physics controls (vendor).
# =====================================================================
RAIN_PASS1 = r"""
vec4 aurea_main(vec2 uv) {
    float q_r = max(fogBlur + dofAmount * 0.35, 0.0);
    vec4 q_c = fx_blur_src(uv, q_r, 32);
    vec3 q_st = fx_straight(q_c).rgb;
    float q_fog_n = fx_fbm(fx_px(uv) / max(fogScale, 4.0) + seed, 3);
    vec3 q_fogged = mix(q_st, fogColor.rgb,
                        clamp((fogAmount * 0.01) * (0.45 + q_fog_n), 0.0, 1.0));
    return fx_out(vec4(q_fogged, q_c.a));
}
"""
RAIN_PASS2 = r"""
// One droplet layer. Returns xy = refraction normal, z = coverage,
// w = dome height. Stick-slide runners + static beads, own maths.
vec4 lb_drops(vec2 q_px, float q_scale, float q_density, float q_speed,
              float q_static, float q_seed_off) {
    vec2 q_grid = vec2(q_scale, q_scale * 1.7);
    vec2 q_id = floor(q_px / q_grid);
    vec2 q_f = fract(q_px / q_grid);
    vec3 q_h = vec3(fx_hash(q_id + q_seed_off),
                    fx_hash(q_id + q_seed_off + 19.0),
                    fx_hash(q_id + q_seed_off + 47.0));
    float q_present = step(1.0 - q_density, q_h.x);
    float q_t = aurea.time.x * q_speed * (0.35 + q_h.z)
              + q_h.y * 7.0 + phase;
    float q_cycle = fract(q_t);
    float q_slide = q_cycle * q_cycle * (3.0 - 2.0 * q_cycle);
    q_slide = pow(q_slide, 1.0 + friction * 0.02);
    float q_runner = step(q_static, q_h.z);
    vec2 q_center = vec2(0.5 + (q_h.y - 0.5) * 0.5
                         + sin(q_cycle * 12.0 + q_h.x * 20.0) * 0.05
                         + windAmount * 0.002 * q_cycle,
                         mix(0.5, -0.25 + q_slide * 1.6, q_runner));
    vec2 q_d = (q_f - q_center) * q_grid;
    q_d.x /= max(dropStretch, 0.2);
    float q_r = q_scale * (0.16 + q_h.x * 0.24) * (dropSize * 0.01)
              * mix(0.55, 1.0, q_runner);
    float q_dist = length(q_d);
    float q_cov = (1.0 - smoothstep(q_r * 0.82, q_r, q_dist)) * q_present;
    float q_hgt = sqrt(max(1.0 - pow(clamp(q_dist / max(q_r, 0.5), 0.0, 1.0),
                                     2.0), 0.0));
    vec2 q_normal = q_dist > 0.01 ? (q_d / q_dist) * (1.0 - q_hgt) : vec2(0.0);
    float q_trail = 0.0;
    if (q_runner > 0.5 && trailAmount > 0.5) {
        float q_above = q_center.y - q_f.y;
        float q_trail_w = q_r * 0.45;
        float q_lat = abs((q_f.x - q_center.x) * q_grid.x);
        q_trail = smoothstep(0.0, 0.12, q_above)
                * (1.0 - smoothstep(0.25, 0.95, q_above))
                * (1.0 - smoothstep(q_trail_w * 0.4, q_trail_w, q_lat))
                * q_present * (trailAmount * 0.01);
        float q_beads = 0.5 + 0.5 * sin(q_above * 90.0 + q_h.x * 40.0);
        q_trail *= 0.45 + q_beads * 0.55;
    }
    q_cov = max(q_cov, q_trail * 0.8);
    return vec4(q_normal * q_cov, q_cov, q_hgt * q_cov);
}
vec4 lb_effect_main(vec2 uv) {
    vec2 q_px = fx_px(uv);
    vec4 q_fogged = textureLod(fxa, uv, 0.0);
    vec4 q_src = fx_src(uv);
    float q_focus = clamp(1.0 - abs(focalPoint * 0.01 - 0.5) * 2.0, 0.0, 1.0);
    vec3 q_base = mix(fx_straight(q_src).rgb, fx_straight(q_fogged).rgb,
                      clamp((dofAmount * 0.01) * (1.0 - q_focus * 0.6)
                            + fogAmount * 0.004, 0.0, 1.0));
    vec4 q_d1 = lb_drops(q_px, max(dropScale, 8.0),
                         clamp(dropAmount * 0.01, 0.0, 1.0),
                         max(speed * 0.14, 0.0),
                         clamp(staticAmount * 0.01, 0.0, 1.0), seed);
    vec4 q_d2 = lb_drops(q_px * 1.0, max(dropScale, 8.0) * 0.45,
                         clamp(dropAmount * 0.008, 0.0, 1.0),
                         max(speed * 0.2, 0.0), 0.85, seed + 101.0);
    vec4 q_d = q_d1.z >= q_d2.z ? q_d1 : q_d2;
    float q_var = 1.0 + (fx_noise(q_px * 0.02 + seed) - 0.5)
                * (refractionVariation * 0.01);
    vec2 q_refr = q_d.xy * (refraction * 0.01) * q_var * 90.0;
    q_refr = fx_rot(q_refr, gravityAngle);
    vec2 q_ruv = uv - fx_uv(q_refr);
    vec3 q_drop_col = mix(fx_straight(fx_src(q_ruv)).rgb,
                          fx_straight(textureLod(fxa, q_ruv, 0.0)).rgb,
                          clamp((dofAmount * 0.01) * q_focus, 0.0, 1.0));
    q_drop_col *= mix(vec3(1.0), waterTint.rgb * 1.6,
                      clamp(tintAmount * 0.01, 0.0, 1.0));
    q_drop_col *= 1.0 + (dropBrightness * 0.01) * q_d.w;
    vec2 q_l1 = fx_dir(highlightAngle);
    vec2 q_l2 = fx_dir(highlight2Angle);
    float q_spec1 = pow(max(dot(normalize(q_d.xy + vec2(1e-4)), q_l1), 0.0),
                        max(highlightSharpness, 1.0));
    float q_spec2 = pow(max(dot(normalize(q_d.xy + vec2(1e-4)), q_l2), 0.0),
                        max(highlightSharpness, 1.0));
    q_drop_col += highlightColor.rgb * q_spec1 * (highlightAmount * 0.01)
                * q_d.z * 1.6;
    q_drop_col += highlight2Color.rgb * q_spec2 * (highlight2Amount * 0.01)
                * q_d.z * 1.6;
    float q_rim = smoothstep(0.55, 1.0, length(q_d.xy)) * q_d.z;
    q_drop_col *= 1.0 - q_rim * (rimDark * 0.01) * 0.7;
    vec3 q_col = mix(q_base, q_drop_col, clamp(q_d.z, 0.0, 1.0));
    if (streakAmount > 0.5) {
        vec2 q_suv = fx_rot(q_px, -streakAngle);
        float q_col_id = floor(q_suv.x / max(streakSpacing, 2.0));
        float q_sh = fx_hash(vec2(q_col_id, seed + 55.0));
        float q_fall = fract(q_suv.y / max(aurea.region.w, 1.0)
                             + aurea.time.x * streakSpeed * (0.4 + q_sh)
                             + q_sh * 9.0);
        float q_line = (1.0 - smoothstep(0.0, streakWidth,
                        abs(fract(q_suv.x / max(streakSpacing, 2.0)) - 0.5)
                        * streakSpacing))
                     * smoothstep(0.0, 0.12, q_fall)
                     * (1.0 - smoothstep(0.12, 0.3, q_fall))
                     * step(1.0 - streakAmount * 0.01, q_sh);
        q_col += streakColor.rgb * q_line * 0.55;
    }
    float q_a = max(q_src.a, clamp(q_d.z, 0.0, 1.0)
                              * clamp(dropOpacity * 0.01, 0.0, 1.0));
    int q_vm = int(floor(viewMode + 0.5));
    if (q_vm == 1) return fx_out(vec4(vec3(q_d.z), 1.0));
    if (q_vm == 2) return fx_out(vec4(q_d.xy * 0.5 + 0.5, q_d.w, 1.0));
    return fx_out(vec4(max(q_col, vec3(0.0)), clamp(q_a, 0.0, 1.0)));
}
"""
PLUGINS.append(plug(
    "crates-rain", "Crates Rain", "ProductionCrate Generate",
    "Rain on glass overlay: simulated droplets that stick, slide and "
    "leave trails, with refraction, depth of field, dual highlights, "
    "fog and water tint.",
    [F("dropAmount", "Droplet Amount (%)", 62, 0, 100),
     F("dropSize", "Droplet Size (%)", 100, 10, 400),
     F("dropScale", "Droplet Scale (px)", 130, 24, 900),
     F("staticAmount", "Static Droplets (%)", 45, 0, 100),
     F("speed", "Speed", 1.0, 0, 6),
     F("friction", "Friction (%)", 35, 0, 100),
     F("windAmount", "Wind (%)", 12, -100, 100),
     A("gravityAngle", "Gravity Angle", 0),
     F("dropStretch", "Droplet Stretch", 0.82, 0.3, 2),
     F("trailAmount", "Trails (%)", 65, 0, 100),
     F("refraction", "Refraction (%)", 85, 0, 300),
     F("refractionVariation", "Refraction Variation (%)", 30, 0, 100),
     F("dofAmount", "Depth Of Field (%)", 45, 0, 100),
     F("focalPoint", "Focal Point (%)", 50, 0, 100),
     F("highlightAmount", "Highlight (%)", 70, 0, 300),
     A("highlightAngle", "Highlight Angle", 315),
     C("highlightColor", "Highlight Colour", "#FFFFFF"),
     F("highlight2Amount", "Highlight 2 (%)", 35, 0, 300),
     A("highlight2Angle", "Highlight 2 Angle", 60),
     C("highlight2Color", "Highlight 2 Colour", "#BFD9FF"),
     F("highlightSharpness", "Highlight Sharpness", 9, 1, 60),
     F("rimDark", "Rim Darkening (%)", 45, 0, 100),
     F("dropBrightness", "Droplet Brightness (%)", 12, -100, 200),
     F("dropOpacity", "Droplet Opacity (%)", 100, 0, 100),
     F("fogAmount", "Fog Amount (%)", 32, 0, 100),
     F("fogBlur", "Fog Blur (px)", 18, 0, 300),
     C("fogColor", "Fog Colour", "#9FB4C4"),
     F("fogScale", "Fog Scale (px)", 220, 20, 2000),
     C("waterTint", "Water Tint", "#DCEEFF"),
     F("tintAmount", "Tint Amount (%)", 22, 0, 100),
     F("streakAmount", "Falling Rain Streaks (%)", 0, 0, 100),
     A("streakAngle", "Streak Angle", 8),
     F("streakSpeed", "Streak Speed", 0.9, 0, 6),
     F("streakSpacing", "Streak Spacing (px)", 26, 4, 300),
     F("streakWidth", "Streak Width (px)", 1.6, 0.3, 12),
     C("streakColor", "Streak Colour", "#CFE6FF"),
     F("phase", "Phase (s)", 0, 0, 60),
     E("viewMode", "View", ["Result", "Droplet Mask", "Normals"], 0),
     F("seed", "Seed", 17, 0, 999)],
    [preset("Default"),
     preset("Windy Lens", windAmount=65, streakAmount=45,
            streakAngle=24, speed=1.6, dropAmount=75),
     preset("Pouring Lens", dropAmount=95, speed=2.4, trailAmount=90,
            staticAmount=20, fogAmount=45),
     preset("Macro Droplets", dropScale=340, dropSize=150,
            dropAmount=45, dofAmount=75, focalPoint=65),
     preset("Light Drizzle", dropAmount=28, staticAmount=80,
            speed=0.5, fogAmount=15, streakAmount=12),
     preset("Condensation", staticAmount=95, dropScale=52,
            dropSize=60, fogAmount=70, speed=0.15),
     preset("Night Street", highlightColor="#FFB35C",
            highlightAmount=130, highlight2Color="#37C8FF",
            highlight2Amount=90, fogColor="#2A3648", tintAmount=35),
     preset("Focus On Drops", focalPoint=88, dofAmount=85,
            fogBlur=42, refraction=110),
     preset("Focus On Scene", focalPoint=12, dofAmount=80,
            dropOpacity=80, highlightAmount=45),
     preset("Storm Window", streakAmount=80, streakSpeed=1.8,
            windAmount=-55, dropAmount=88, speed=2.0),
     preset("Warm Interior", fogColor="#C4A88F", waterTint="#FFE8CC",
            highlightColor="#FFD9A0", fogAmount=40),
     preset("Frozen Rain", speed=0.05, staticAmount=90,
            refraction=45, highlightSharpness=22, tintAmount=45,
            waterTint="#EAF6FF"),
     preset("Mask Check", viewMode=1),
     preset("Normals Check", viewMode=2)],
    [dict(scale=0.5, target="fxa", body=RAIN_PASS1),
     dict(inputs=["fxa"], body=RAIN_PASS2)],
    60))

# =====================================================================
# 10. Crates Rec Overlay - REC / CCTV / camcorder UI: up to four text
# elements, border controls, built-in VHS footage FX (vendor).
# Own 5x7 bitmap glyphs generated below.
# =====================================================================
GLYPHS = {
    " ": ["     "] * 7,
    "0": [" ### ", "#  ##", "# # #", "##  #", "#   #", "#   #", " ### "],
    "1": ["  #  ", " ##  ", "# #  ", "  #  ", "  #  ", "  #  ", "#####"],
    "2": [" ### ", "#   #", "    #", "   # ", "  #  ", " #   ", "#####"],
    "3": ["#####", "   # ", "  #  ", "   # ", "    #", "#   #", " ### "],
    "4": ["   # ", "  ## ", " # # ", "#  # ", "#####", "   # ", "   # "],
    "5": ["#####", "#    ", "#### ", "    #", "    #", "#   #", " ### "],
    "6": ["  #  ", " #   ", "#    ", "#### ", "#   #", "#   #", " ### "],
    "7": ["#####", "    #", "   # ", "  #  ", " #   ", " #   ", " #   "],
    "8": [" ### ", "#   #", "#   #", " ### ", "#   #", "#   #", " ### "],
    "9": [" ### ", "#   #", "#   #", " ####", "    #", "   # ", "  #  "],
    "A": [" ### ", "#   #", "#   #", "#####", "#   #", "#   #", "#   #"],
    "B": ["#### ", "#   #", "#   #", "#### ", "#   #", "#   #", "#### "],
    "C": [" ### ", "#   #", "#    ", "#    ", "#    ", "#   #", " ### "],
    "D": ["###  ", "#  # ", "#   #", "#   #", "#   #", "#  # ", "###  "],
    "E": ["#####", "#    ", "#    ", "#### ", "#    ", "#    ", "#####"],
    "I": ["#####", "  #  ", "  #  ", "  #  ", "  #  ", "  #  ", "#####"],
    "L": ["#    ", "#    ", "#    ", "#    ", "#    ", "#    ", "#####"],
    "M": ["#   #", "## ##", "# # #", "# # #", "#   #", "#   #", "#   #"],
    "N": ["#   #", "##  #", "# # #", "#  ##", "#   #", "#   #", "#   #"],
    "O": [" ### ", "#   #", "#   #", "#   #", "#   #", "#   #", " ### "],
    "P": ["#### ", "#   #", "#   #", "#### ", "#    ", "#    ", "#    "],
    "R": ["#### ", "#   #", "#   #", "#### ", "# #  ", "#  # ", "#   #"],
    "S": [" ####", "#    ", "#    ", " ### ", "    #", "    #", "#### "],
    "T": ["#####", "  #  ", "  #  ", "  #  ", "  #  ", "  #  ", "  #  "],
    "U": ["#   #", "#   #", "#   #", "#   #", "#   #", "#   #", " ### "],
    "V": ["#   #", "#   #", "#   #", "#   #", "#   #", " # # ", "  #  "],
    "W": ["#   #", "#   #", "#   #", "# # #", "# # #", "## ##", "#   #"],
    "Y": ["#   #", "#   #", " # # ", "  #  ", "  #  ", "  #  ", "  #  "],
    ":": ["     ", "  #  ", "  #  ", "     ", "  #  ", "  #  ", "     "],
    "-": ["     ", "     ", "     ", "#####", "     ", "     ", "     "],
    ".": ["     ", "     ", "     ", "     ", "     ", " ##  ", " ##  "],
    "/": ["    #", "   # ", "   # ", "  #  ", " #   ", " #   ", "#    "],
}
GLYPH_ORDER = sorted(GLYPHS.keys())


def _rec_glyph_glsl():
    lines = ["float lb_glyph(float q_idx, vec2 q_cell) {",
             "    int q_i = int(floor(q_idx + 0.5));",
             "    int q_x = int(clamp(floor(q_cell.x * 5.0), 0.0, 4.0));",
             "    int q_y = int(clamp(floor(q_cell.y * 7.0), 0.0, 6.0));",
             "    int q_row = 0;"]
    for idx, key in enumerate(GLYPH_ORDER):
        rows = []
        for r in GLYPHS[key]:
            bits = 0
            for x, ch in enumerate(r):
                if ch == "#":
                    bits |= 1 << (4 - x)
            rows.append(bits)
        cond = "if" if idx == 0 else "else if"
        lines.append(f"    {cond} (q_i == {idx}) {{")
        for y, bits in enumerate(rows):
            lines.append(f"        if (q_y == {y}) q_row = {bits};")
        lines.append("    }")
    lines.append("    return float((q_row >> (4 - q_x)) & 1);")
    lines.append("}")
    return "\n".join(lines)


def _char_idx(ch):
    return float(GLYPH_ORDER.index(ch))


REC_TYPES = ["Off", "REC", "LIVE", "CAM A", "CAM B", "PLAY", "PAUSE",
             "REWIND", "Battery", "Timecode", "Date", "Low Battery"]
REC_STRINGS = {1: "REC", 2: "LIVE", 3: "CAM A", 4: "CAM B", 5: "PLAY",
               6: "PAUSE", 7: "REWIND", 11: "LOW BATTERY"}


def _rec_text_glsl():
    lines = [r"""
float lb_text_mask(vec2 q_px, vec2 q_pos, float q_scale, float q_type) {
    int q_ty = int(floor(q_type + 0.5));
    if (q_ty == 0) return 0.0;
    float q_cw = 6.0 * q_scale;
    float q_ch = 7.0 * q_scale;
    vec2 q_local = q_px - q_pos;
    if (q_local.x < 0.0 || q_local.y < 0.0 || q_local.y >= q_ch) return 0.0;
    int q_ci = int(floor(q_local.x / q_cw));
    vec2 q_cell = vec2(fract(q_local.x / q_cw) * 6.0 / 5.0,
                       q_local.y / q_ch);
    if (q_cell.x >= 1.0) return 0.0;
    float q_char = -1.0;
"""]
    for ty, text in REC_STRINGS.items():
        lines.append(f"    if (q_ty == {ty}) {{")
        for i, ch in enumerate(text):
            lines.append(f"        if (q_ci == {i}) q_char = {_char_idx(ch)};")
        lines.append("    }")
    lines.append(r"""
    if (q_ty == 9) {
        float q_secs = aurea.time.x * max(timeSpeed, 0.0) + timeOffset;
        int q_total = int(floor(q_secs));
        int q_hh = (q_total / 3600) % 24;
        int q_mm = (q_total / 60) % 60;
        int q_ss = q_total % 60;
        int q_ff = int(floor(fract(q_secs) * max(fps, 1.0))) % 100;
        if (q_ci == 0) q_char = float(q_hh / 10) + DIGIT0;
        else if (q_ci == 1) q_char = float(q_hh % 10) + DIGIT0;
        else if (q_ci == 2) q_char = COLON;
        else if (q_ci == 3) q_char = float(q_mm / 10) + DIGIT0;
        else if (q_ci == 4) q_char = float(q_mm % 10) + DIGIT0;
        else if (q_ci == 5) q_char = COLON;
        else if (q_ci == 6) q_char = float(q_ss / 10) + DIGIT0;
        else if (q_ci == 7) q_char = float(q_ss % 10) + DIGIT0;
        else if (q_ci == 8) q_char = COLON;
        else if (q_ci == 9) q_char = float(q_ff / 10) + DIGIT0;
        else if (q_ci == 10) q_char = float(q_ff % 10) + DIGIT0;
    }
    if (q_ty == 10) {
        int q_mo = 12;
        int q_da = 19;
        int q_yr = 2026;
        if (q_ci == 0) q_char = float(q_mo / 10) + DIGIT0;
        else if (q_ci == 1) q_char = float(q_mo % 10) + DIGIT0;
        else if (q_ci == 2) q_char = SLASH;
        else if (q_ci == 3) q_char = float(q_da / 10) + DIGIT0;
        else if (q_ci == 4) q_char = float(q_da % 10) + DIGIT0;
        else if (q_ci == 5) q_char = SLASH;
        else if (q_ci == 6) q_char = float((q_yr / 1000) % 10) + DIGIT0;
        else if (q_ci == 7) q_char = float((q_yr / 100) % 10) + DIGIT0;
        else if (q_ci == 8) q_char = float((q_yr / 10) % 10) + DIGIT0;
        else if (q_ci == 9) q_char = float(q_yr % 10) + DIGIT0;
    }
    if (q_char < 0.0) return 0.0;
    return lb_glyph(q_char, q_cell);
}
float lb_battery_mask(vec2 q_px, vec2 q_pos, float q_scale, float q_level) {
    vec2 q_local = (q_px - q_pos) / max(q_scale, 0.1);
    float q_body = step(0.0, q_local.x) * step(q_local.x, 30.0)
                 * step(0.0, q_local.y) * step(q_local.y, 14.0);
    float q_inner = step(2.5, q_local.x) * step(q_local.x, 27.5)
                  * step(2.5, q_local.y) * step(q_local.y, 11.5);
    float q_fill = step(4.0, q_local.x)
                 * step(q_local.x, 4.0 + 22.0 * clamp(q_level, 0.0, 1.0))
                 * step(4.0, q_local.y) * step(q_local.y, 10.0);
    float q_tip = step(30.0, q_local.x) * step(q_local.x, 33.0)
                * step(4.0, q_local.y) * step(q_local.y, 10.0);
    return clamp((q_body - q_inner) + q_fill + q_tip, 0.0, 1.0);
}
float lb_element_mask(vec2 q_px, vec2 q_pos, float q_scale, float q_type) {
    int q_ty = int(floor(q_type + 0.5));
    if (q_ty == 8) {
        return lb_battery_mask(q_px, q_pos, q_scale * 0.55,
                               batteryLevel * 0.01);
    }
    float q_m = lb_text_mask(q_px, q_pos, q_scale, q_type);
    if (q_ty == 1) {
        vec2 q_dot_c = q_pos + vec2(-9.0 * q_scale, 3.5 * q_scale);
        float q_dot = 1.0 - smoothstep(3.2 * q_scale, 3.8 * q_scale,
                                       length(q_px - q_dot_c));
        float q_blink = step(0.5, fract(aurea.time.x
                                         * max(blinkRate, 0.01)));
        q_m = max(q_m, q_dot * mix(1.0, q_blink,
                                   clamp(blinkAmount * 0.01, 0.0, 1.0)));
    }
    if (q_ty == 5) {
        vec2 q_tri = (q_px - q_pos) / max(q_scale, 0.1)
                   + vec2(11.0, 0.0);
        float q_in = step(0.0, q_tri.x) * step(q_tri.x, 6.0)
                   * step(abs(q_tri.y - 3.5), 3.5 - q_tri.x * 0.58);
        q_m = max(q_m, q_in);
    }
    if (q_ty == 6) {
        vec2 q_b = (q_px - q_pos) / max(q_scale, 0.1) + vec2(11.0, 0.0);
        float q_bars = (step(0.0, q_b.x) * step(q_b.x, 2.2)
                      + step(3.6, q_b.x) * step(q_b.x, 5.8))
                     * step(0.0, q_b.y) * step(q_b.y, 7.0);
        q_m = max(q_m, clamp(q_bars, 0.0, 1.0));
    }
    return q_m;
}
""")
    body = "\n".join(lines)
    body = body.replace("DIGIT0", repr(_char_idx("0")))
    body = body.replace("COLON", repr(_char_idx(":")))
    body = body.replace("SLASH", repr(_char_idx("/")))
    return body


REC_BODY = _rec_glyph_glsl() + "\n" + _rec_text_glsl() + r"""
vec4 lb_effect_main(vec2 uv) {
    vec2 q_px = fx_px(uv);
    vec2 q_res = aurea.region.zw;
    vec2 q_uv = uv;
    if (footageFx > 0.5) {
        float q_bar_y = fract(aurea.time.x * 0.05
                              + fx_hash1(seed));
        float q_bar = exp(-pow((uv.y - q_bar_y) * 14.0, 2.0));
        q_uv.x += q_bar * (trackingAmount * 0.01) * 0.05;
        q_uv.x += lb_tnoise(aurea.time.x * 18.0 + uv.y * 30.0, seed)
                * (glitchAmount * 0.01) * 0.008;
        q_uv.y = fract(q_uv.y + aurea.time.x * 0.004
                       * (rollAmount * 0.01));
    }
    vec4 q_src = fx_src(q_uv);
    vec3 q_col = fx_straight(q_src).rgb;
    float q_a = q_src.a;
    if (footageFx > 0.5) {
        if (blurAmount > 0.5) {
            vec4 q_blur = fx_blur_src(q_uv, blurAmount, 16);
            q_col = mix(q_col, fx_straight(q_blur).rgb, 0.75);
        }
        q_col = lb_sat(q_col, 0.88);
        q_col *= mix(vec3(1.0), tintColor.rgb * 1.7,
                     clamp(tintAmount * 0.01, 0.0, 1.0));
        float q_scan = 0.5 + 0.5 * sin(uv.y * q_res.y * 3.14159265
                                       / 3.0);
        q_col *= 1.0 - (scanlineAmount * 0.01) * (1.0 - q_scan) * 0.7;
        float q_frame = floor(aurea.time.x * 24.0);
        float q_grain = fx_hash(floor(q_px / 2.0)
                                + vec2(q_frame * 7.0, seed));
        q_col += (q_grain - 0.5) * (footageGrain * 0.01) * 0.5;
    }
    float q_scale = max(textSize, 0.5);
    float q_mask = 0.0;
    q_mask = max(q_mask, lb_element_mask(q_px, el1Pos * q_res,
                                         q_scale * el1Scale, el1Type));
    q_mask = max(q_mask, lb_element_mask(q_px, el2Pos * q_res,
                                         q_scale * el2Scale, el2Type));
    q_mask = max(q_mask, lb_element_mask(q_px, el3Pos * q_res,
                                         q_scale * el3Scale, el3Type));
    q_mask = max(q_mask, lb_element_mask(q_px, el4Pos * q_res,
                                         q_scale * el4Scale, el4Type));
    float q_shadow = 0.0;
    if (textShadow > 0.5) {
        vec2 q_off = vec2(textShadow, textShadow);
        q_shadow = lb_element_mask(q_px - q_off, el1Pos * q_res,
                                   q_scale * el1Scale, el1Type);
        q_shadow = max(q_shadow, lb_element_mask(q_px - q_off, el2Pos * q_res,
                                                 q_scale * el2Scale, el2Type));
        q_shadow = max(q_shadow, lb_element_mask(q_px - q_off, el3Pos * q_res,
                                                 q_scale * el3Scale, el3Type));
        q_shadow = max(q_shadow, lb_element_mask(q_px - q_off, el4Pos * q_res,
                                                 q_scale * el4Scale, el4Type));
    }
    if (boxFill > 0.5) {
        float q_box = lb_element_mask(q_px, el1Pos * q_res - vec2(6.0, 4.0),
                                      q_scale * el1Scale * 1.12, el1Type);
        q_col = mix(q_col, vec3(0.02),
                    clamp(q_box * (boxFill * 0.01), 0.0, 1.0) * 0.55);
    }
    q_col = mix(q_col, vec3(0.0), clamp(q_shadow * 0.75, 0.0, 1.0));
    vec3 q_text_col = textColor.rgb;
    float q_blink_all = 1.0;
    if (blinkText > 0.5) {
        q_blink_all = step(0.5, fract(aurea.time.x * max(blinkRate, 0.01)));
    }
    q_col = mix(q_col, q_text_col,
                clamp(q_mask * (textOpacity * 0.01) * q_blink_all, 0.0, 1.0));
    q_a = max(q_a, q_mask * clamp(textOpacity * 0.01, 0.0, 1.0));
    if (borderThickness > 0.05) {
        vec2 q_in = min(q_px, q_res - q_px) - borderPadding;
        float q_edge = min(q_in.x, q_in.y);
        float q_frame_m = (1.0 - smoothstep(borderThickness,
                                            borderThickness + 1.5, q_edge))
                        * step(0.0, q_edge);
        float q_corner = clamp(borderMasking * 0.01, 0.0, 1.0);
        vec2 q_corner_d = min(q_px, q_res - q_px);
        float q_keep = 1.0 - q_corner
            + q_corner * step(max(q_corner_d.x, q_corner_d.y),
                              cornerLength);
        q_frame_m *= q_keep;
        q_col = mix(q_col, borderColor.rgb,
                    clamp(q_frame_m * 0.9, 0.0, 1.0));
        q_a = max(q_a, q_frame_m * 0.9);
    }
    if (crosshair > 0.5) {
        vec2 q_c = abs(q_px - q_res * 0.5);
        float q_ch = (1.0 - smoothstep(1.0, 2.0, min(q_c.x, q_c.y)))
                   * step(max(q_c.x, q_c.y), 46.0)
                   * step(8.0, max(q_c.x, q_c.y));
        q_col = mix(q_col, textColor.rgb, q_ch * (crosshair * 0.01));
    }
    if (focusBox > 0.5) {
        vec2 q_fc = focusPos * q_res;
        vec2 q_d = abs(q_px - q_fc) - 90.0;
        float q_box_m = (1.0 - smoothstep(0.0, 2.0,
                            abs(max(q_d.x, q_d.y))))
                      * step(0.0, max(q_d.x, q_d.y) + 2.0);
        q_col = mix(q_col, textColor.rgb, q_box_m * (focusBox * 0.01));
    }
    if (gridAmount > 0.5) {
        vec2 q_g = abs(fract(uv * vec2(3.0, 3.0)) - 0.5);
        float q_line = 1.0 - smoothstep(0.0, 0.004, min(q_g.x, q_g.y));
        q_col = mix(q_col, textColor.rgb, q_line * (gridAmount * 0.01) * 0.6);
    }
    return fx_out(vec4(max(q_col, vec3(0.0)), clamp(q_a, 0.0, 1.0)));
}
"""
def _element(n, ty, pos, scale):
    return [E(f"el{n}Type", f"Element {n}", REC_TYPES, ty),
            P(f"el{n}Pos", f"Element {n} Position", pos),
            F(f"el{n}Scale", f"Element {n} Scale (%)", scale, 20, 600)]
PLUGINS.append(plug(
    "crates-rec-overlay", "Crates Rec Overlay", "ProductionCrate Generate",
    "Camera overlay generator: flashing REC, LIVE, CAM A/B, play and "
    "pause indicators, battery, running timecode and date, viewfinder "
    "border, plus built-in VHS footage degradation.",
    _element(1, 1, [0.06, 0.06], 100)
    + _element(2, 9, [0.72, 0.06], 100)
    + _element(3, 8, [0.86, 0.9], 100)
    + _element(4, 10, [0.06, 0.9], 90)
    + [F("textSize", "Text Size", 4.2, 0.8, 24),
       C("textColor", "Text Colour", "#FFFFFF"),
       F("textOpacity", "Text Opacity (%)", 95, 0, 100),
       F("textShadow", "Text Shadow (px)", 2.5, 0, 24),
       F("boxFill", "Box Fill (%)", 0, 0, 100),
       F("blinkRate", "Blink Rate (Hz)", 0.9, 0.05, 8),
       F("blinkAmount", "REC Dot Blink (%)", 100, 0, 100),
       B("blinkText", "Blink All Text", False),
       F("batteryLevel", "Battery Level (%)", 72, 0, 100),
       F("fps", "Timecode FPS", 25, 1, 60),
       F("timeOffset", "Timecode Offset (s)", 3723, 0, 86399),
       F("timeSpeed", "Timecode Speed", 1.0, -4, 4),
       F("borderThickness", "Border Thickness (px)", 3, 0, 60),
       F("borderMasking", "Border Masking (%)", 72, 0, 100),
       F("borderPadding", "Border Padding (px)", 22, 0, 400),
       F("cornerLength", "Corner Length (px)", 90, 0, 1200),
       C("borderColor", "Border Colour", "#FFFFFF"),
       F("crosshair", "Crosshair (%)", 0, 0, 100),
       F("focusBox", "Focus Box (%)", 0, 0, 100),
       P("focusPos", "Focus Box Position", [0.5, 0.5]),
       F("gridAmount", "Thirds Grid (%)", 0, 0, 100),
       B("footageFx", "Footage FX", True),
       F("scanlineAmount", "Scanlines (%)", 26, 0, 100),
       F("footageGrain", "Grain (%)", 22, 0, 100),
       F("trackingAmount", "Tracking Bar (%)", 30, 0, 200),
       F("glitchAmount", "Glitches (%)", 18, 0, 200),
       F("rollAmount", "Roll (%)", 0, 0, 100),
       F("blurAmount", "Blur (px)", 1.2, 0, 60),
       C("tintColor", "Tint Colour", "#BFD9FF"),
       F("tintAmount", "Tint (%)", 10, 0, 100),
       F("seed", "Seed", 6, 0, 999)],
    [preset("Default"),
     preset("Basic REC", el2Type=0, el3Type=0, el4Type=0),
     preset("Basic Pause", el1Type=6, el2Type=0, el3Type=0, el4Type=0,
            footageFx=False),
     preset("Basic Play", el1Type=5, el2Type=9, el3Type=0, el4Type=0),
     preset("Low Battery", el1Type=11, el3Type=8, batteryLevel=9,
            blinkText=True, textColor="#FFD60A"),
     preset("Cam A CCTV", el1Type=3, el2Type=9, el3Type=0, el4Type=10,
             scanlineAmount=45, footageGrain=40,
            tintColor="#CFFFE0", tintAmount=35),
     preset("Cam B CCTV", el1Type=4, el2Type=9, el3Type=0, el4Type=10,
             trackingAmount=70, blurAmount=3),
     preset("Tinted CCTV", el1Type=3, 
            tintColor="#37E0FF", tintAmount=65, scanlineAmount=55,
            crosshair=60),
     preset("Full Rewind", el1Type=7, timeSpeed=-4, trackingAmount=130,
            glitchAmount=80, rollAmount=45),
     preset("Action Replay", el1Type=5, el2Type=9, textColor="#FFD60A",
            boxFill=55, ),
     preset("Live Broadcast", el1Type=2, textColor="#FF3B30",
            boxFill=70, el3Type=0, el4Type=0,
            footageFx=False),
     preset("Horror Cam",  footageGrain=65,
            scanlineAmount=50, trackingAmount=90, glitchAmount=70,
            blurAmount=2.5, tintAmount=25),
     preset("Clean Viewfinder", footageFx=False, crosshair=70,
            focusBox=80, gridAmount=45, el2Type=0, el4Type=0),
     preset("Retro Home Video",  tintColor="#FFD9A0",
            tintAmount=30, scanlineAmount=38, footageGrain=35,
            textSize=5.2)],
    [dict(body=REC_BODY)],
    24))

# =====================================================================
# 11. Crates Ring Bokeh - lens blur with customisable out-of-focus
# light shapes (bundle-only, no product page; catalog description).
# =====================================================================
BOKEH_BODY = r"""
float lb_coc(vec2 uv) {
    float q_coc;
    if (depthLayer_connected) {
        vec4 q_d = textureLod(depthLayer, uv, 0.0);
        float q_depth = fx_luma(fx_straight(q_d).rgb);
        if (depthInvert > 0.5) q_depth = 1.0 - q_depth;
        q_coc = clamp(abs(q_depth - focusDepth * 0.01)
                      / max(focusRange * 0.01, 0.01), 0.0, 1.0);
    } else {
        float q_r = length((uv - focusCenter) * aurea.region.zw);
        q_coc = lb_soft(q_r, focusRadius, max(focusFeather, 1.0));
    }
    return pow(q_coc, max(cocCurve, 0.05));
}
vec4 lb_effect_main(vec2 uv) {
    vec4 q_src = fx_src(uv);
    vec3 q_base = fx_straight(q_src).rgb;
    float q_coc = lb_coc(uv);
    if (viewMode > 0.5) {
        return fx_out(vec4(mix(vec3(0.05, 0.1, 0.2), vec3(1.0, 0.45, 0.1),
                               q_coc), 1.0));
    }
    float q_edge_r = clamp(length((uv - focusCenter) * 2.0), 0.0, 1.4);
    float q_radius = blurRadius * q_coc * (blurAmount * 0.01)
                   * (1.0 + (edgeBlurBoost * 0.01) * q_edge_r);
    if (q_radius < 0.6) {
        return fx_out(vec4(q_base, q_src.a));
    }
    int q_taps = lb_taps(quality);
    vec2 q_cat = (uv - focusCenter) * 2.0;
    float q_squeeze = 1.0 - clamp(catEye * 0.01, 0.0, 0.9)
                    * clamp(length(q_cat), 0.0, 1.4);
    vec3 q_sum = vec3(0.0);
    float q_wsum = 0.0;
    float q_jit = fx_hash(fx_px(uv) + seed) * 6.2831853;
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5) / float(q_taps);
        float q_ang = float(q_i) * 2.39996323 + q_jit + shapeRotation;
        float q_rr = sqrt(q_t);
        int q_m = int(floor(ringMode + 0.5));
        float q_w = 1.0;
        if (q_m == 1) {
            float q_inner = clamp(innerRadius * 0.01, 0.0, 0.95);
            q_w = smoothstep(q_inner, q_inner + 0.18, q_rr)
                * (0.35 + rimBright * 0.01 * pow(q_rr, 3.0));
        } else if (q_m == 2) {
            q_w = 0.45 + (rimBright * 0.01) * pow(q_rr, 4.0);
        } else if (q_m == 3) {
            q_w = exp(-q_t * max(softness, 0.1) * 3.0);
        }
        float q_poly = 1.0;
        if (blades > 2.5) {
            float q_sector = 6.2831853 / max(blades, 3.0);
            float q_a = mod(q_ang, q_sector) - q_sector * 0.5;
            float q_edge = cos(q_sector * 0.5) / max(cos(q_a), 0.2);
            q_poly = mix(q_edge, 1.0, clamp(roundness * 0.01, 0.0, 1.0));
        }
        vec2 q_off = vec2(cos(q_ang), sin(q_ang)) * q_radius * q_rr * q_poly;
        q_off.y *= max(aspect * 0.01, 0.1);
        vec2 q_radial = length(q_cat) > 0.01 ? normalize(q_cat) : vec2(1.0, 0.0);
        float q_along = dot(q_off, q_radial);
        q_off += q_radial * q_along * (q_squeeze - 1.0);
        vec3 q_s;
        float q_fr = fringe * 0.01;
        q_s.r = fx_straight(fx_src(uv + fx_uv(q_off * (1.0 + q_fr)))).r;
        q_s.g = fx_straight(fx_src(uv + fx_uv(q_off))).g;
        q_s.b = fx_straight(fx_src(uv + fx_uv(q_off * (1.0 - q_fr)))).b;
        float q_l = fx_luma(q_s);
        float q_boost = 1.0 + (hiBoost * 0.01)
            * lb_soft(q_l, hiThreshold * 0.01, 0.25) * 3.0;
        vec3 q_tinted = mix(q_s, q_s * hiTint.rgb * 1.6,
                            clamp(hiTintAmount * 0.01, 0.0, 1.0)
                            * lb_soft(q_l, hiThreshold * 0.01, 0.25));
        q_sum += q_tinted * q_boost * q_w;
        q_wsum += q_w;
    }
    vec3 q_blur = q_sum / max(q_wsum, 1e-4);
    q_blur *= exposureGain * 0.01;
    q_blur = lb_sat(q_blur, bokehSaturation * 0.01);
    if (abs(bokehHue) > 0.001) q_blur = lb_hue(q_blur, bokehHue);
    vec3 q_col = mix(q_base, q_blur, clamp(q_coc * 1.6, 0.0, 1.0));
    return fx_out(vec4(max(q_col, vec3(0.0)), q_src.a));
}
"""
PLUGINS.append(plug(
    "crates-ring-bokeh", "Crates Ring Bokeh", "ProductionCrate Blur",
    "Lens blur with customisable out-of-focus light shapes: disc, "
    "mirror-lens ring, bubble and polygonal aperture bokeh, driven "
    "by a depth map or a radial focus falloff.",
    [F("blurRadius", "Blur Radius (px)", 46, 0, 500),
     F("blurAmount", "Blur Amount (%)", 100, 0, 300),
     E("ringMode", "Bokeh Shape",
       ["Disc", "Ring (Mirror Lens)", "Bubble", "Soft Gaussian"], 1),
     F("innerRadius", "Ring Inner Radius (%)", 58, 0, 95),
     F("rimBright", "Rim Brightness (%)", 120, 0, 500),
     F("blades", "Aperture Blades (0=Round)", 0, 0, 16),
     F("roundness", "Blade Roundness (%)", 35, 0, 100),
     A("shapeRotation", "Shape Rotation", 0),
     F("aspect", "Aspect (%)", 100, 20, 400),
     F("catEye", "Cat-Eye Squeeze (%)", 18, 0, 90),
     F("softness", "Softness", 1.2, 0.1, 6),
     F("fringe", "Chromatic Fringe (%)", 4, 0, 40),
     F("hiThreshold", "Highlight Threshold (%)", 55, 0, 100),
     F("hiBoost", "Highlight Boost (%)", 65, 0, 400),
     F("exposureGain", "Exposure Gain (%)", 104, 10, 400),
     F("bokehSaturation", "Bokeh Saturation (%)", 112, 0, 300),
     A("bokehHue", "Bokeh Hue Shift", 0),
     L("depthLayer", "Depth Map Layer"),
     F("focusDepth", "Focus Depth (%)", 50, 0, 100),
     F("focusRange", "Focus Range (%)", 22, 1, 100),
     B("depthInvert", "Invert Depth", False),
     P("focusCenter", "Focus Centre", [0.5, 0.5]),
     F("focusRadius", "Focus Radius (px)", 260, 0, 3000),
     F("focusFeather", "Focus Feather (px)", 420, 1, 3000),
     F("cocCurve", "Blur Curve", 1.15, 0.2, 4),
     E("quality", "Quality", QUALITY, 2),
     F("edgeBlurBoost", "Edge Blur Boost (%)", 0, 0, 200),
     C("hiTint", "Highlight Tint", "#FFFFFF"),
     F("hiTintAmount", "Highlight Tint Amount (%)", 0, 0, 100),
     E("viewMode", "View", ["Result", "Focus Map"], 0),
     F("seed", "Seed", 8, 0, 999)],
    [preset("Default"),
     preset("Mirror Lens Donuts", ringMode=1, innerRadius=72,
            rimBright=210, blurRadius=64, hiBoost=110),
     preset("Classic Disc", ringMode=0, blurRadius=38, hiBoost=45,
            catEye=8),
     preset("Bubble Bokeh", ringMode=2, rimBright=260, blurRadius=52,
            fringe=9),
     preset("Vintage Pentagon", blades=5, roundness=8, ringMode=0,
            blurRadius=58, shapeRotation=18),
     preset("Hexagon Night", blades=6, roundness=15, blurRadius=72,
            hiBoost=140, hiThreshold=40),
     preset("Soft Gaussian", ringMode=3, softness=1.8, blurRadius=60,
            hiBoost=15),
     preset("Portrait Falloff", focusRadius=190, focusFeather=300,
            blurRadius=42, ringMode=0),
     preset("Tilt Miniature", focusRadius=120, focusFeather=180,
            blurRadius=66, bokehSaturation=145),
     preset("Anamorphic Oval", aspect=52, blurRadius=70, catEye=35),
     preset("Depth Map Focus", focusDepth=62, focusRange=14,
            blurRadius=80),
     preset("Fringed Vintage", fringe=16, bokehSaturation=130,
            rimBright=170, blurRadius=50),
     preset("Subtle Separation", blurRadius=18, hiBoost=25,
            focusRadius=380, focusFeather=650),
     preset("Focus Map Check", viewMode=1)],
    [dict(body=BOKEH_BODY)],
    300))

# =====================================================================
# 12. Crates Star Flare - streaks, rotation, length, threshold +
# smoothness, taper, halo, RGB diffraction frequencies, flicker,
# bloom (vendor control list).
# =====================================================================
SF_PASS1 = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_src(uv);
    vec3 q_st = fx_straight(q_src).rgb;
    float q_k = lb_soft(fx_luma(q_st), threshold * 0.01,
                        thresholdSmooth * 0.01 + 0.001);
    q_k = pow(q_k, max(taper, 0.05));
    vec3 q_emit = q_st * q_k * (brightness * 0.01);
    q_emit = lb_sat(q_emit, flareSaturation * 0.01);
    q_emit *= mix(vec3(1.0), flareColor.rgb * 1.7,
                  clamp(colorize * 0.01, 0.0, 1.0));
    return vec4(q_emit, q_k * q_src.a);
}
"""
SF_PASS2 = r"""
vec4 aurea_main(vec2 uv) {
    int q_points = int(clamp(floor(streaks + 0.5), 2.0, 8.0));
    vec3 q_sum = vec3(0.0);
    float q_spin = rotation + aurea.time.x * spinSpeed;
    for (int q_s = 0; q_s < 8; ++q_s) {
        if (q_s >= q_points) break;
        float q_ang = q_spin + float(q_s) * 6.2831853 / float(q_points);
        vec2 q_dir = vec2(cos(q_ang), sin(q_ang));
        float q_uneven = 1.0 + (fx_hash1(float(q_s) * 7.0 + seed) - 0.5)
                       * (unevenness * 0.01);
        for (int q_i = 0; q_i < 6; ++q_i) {
            float q_t = (float(q_i) + 0.5) / 6.0;
            float q_dist = streakLength * q_t * q_uneven;
            float q_w = pow(1.0 - q_t, max(streakFalloff, 0.05) * 1.6
                            * (1.6 - streakSoftness * 0.012))
                      * (1.0 + streakWidth * 0.01 * (1.0 - q_t));
            vec3 q_samp;
            q_samp.r = textureLod(fxa,
                uv - fx_uv(q_dir * q_dist * (1.0 + diffRed * 0.004)), 0.0).r;
            q_samp.g = textureLod(fxa,
                uv - fx_uv(q_dir * q_dist * (1.0 + diffGreen * 0.004)), 0.0).g;
            q_samp.b = textureLod(fxa,
                uv - fx_uv(q_dir * q_dist * (1.0 + diffBlue * 0.004)), 0.0).b;
            if (spectralAmount > 0.5) {
                q_samp = mix(q_samp,
                             lb_hue(q_samp, q_t * spectralAmount * 0.06),
                             clamp(spectralAmount * 0.01, 0.0, 1.0));
            }
            q_sum += q_samp * q_w;
        }
    }
    q_sum /= float(q_points) * 2.2;
    return vec4(q_sum, clamp(fx_luma(q_sum) * 2.0, 0.0, 1.0));
}
"""
SF_PASS3 = r"""
vec4 lb_effect_main(vec2 uv) {
    vec4 q_src = fx_src(uv);
    vec3 q_base = fx_straight(q_src).rgb;
    vec3 q_streak = textureLod(fxb, uv, 0.0).rgb;
    float q_flick = 1.0 + lb_tnoise(aurea.time.x * flickerSpeed, seed)
                  * (flickerStrength * 0.01) * 0.6;
    q_streak *= q_flick * (streakIntensity * 0.01);
    vec3 q_halo = vec3(0.0);
    if (haloBrightness > 0.5) {
        vec4 q_h = fx_blur_tex(fxa, uv, haloRadius, 24);
        q_halo = q_h.rgb * haloColor.rgb * 1.5
               * (haloBrightness * 0.01) * q_flick;
    }
    vec3 q_bloom = vec3(0.0);
    if (bloomFxAmount > 0.5) {
        vec4 q_b = fx_blur_tex(fxb, uv, bloomFxRadius, 24);
        q_bloom = q_b.rgb * (bloomFxAmount * 0.01);
    }
    vec3 q_core = textureLod(fxa, uv, 0.0).rgb * (coreAmount * 0.01);
    vec3 q_flare = q_streak + q_halo + q_bloom + q_core;
    if (abs(flareHue) > 0.001) q_flare = lb_hue(q_flare, flareHue);
    q_flare = lb_sat(q_flare, flareSaturation * 0.01);
    int q_cm = int(floor(composite + 0.5));
    vec3 q_col;
    float q_a;
    if (q_cm == 1) {
        q_col = q_flare;
        q_a = clamp(fx_luma(q_flare) * 2.2, 0.0, 1.0);
    } else {
        float q_bm = q_cm == 2 ? 1.0 : 3.0;
        q_col = fx_blend(q_base, q_base + q_flare, q_bm);
        q_a = max(q_src.a, clamp(fx_luma(q_flare), 0.0, 1.0));
    }
    return fx_out(vec4(max(q_col, vec3(0.0)), clamp(q_a, 0.0, 1.0)));
}
"""
PLUGINS.append(plug(
    "crates-star-flare", "Crates Star Flare", "ProductionCrate Light",
    "Procedural star-shaped glows from bright points: adjustable "
    "streaks, rotation and length, RGB diffraction frequencies, halo, "
    "bloom and flicker, like a cross-screen filter.",
    [F("threshold", "Threshold (%)", 52, 0, 100),
     F("thresholdSmooth", "Threshold Smoothness (%)", 26, 0, 100),
     F("brightness", "Brightness (%)", 135, 0, 600),
     F("streaks", "Streaks", 4, 2, 8),
     A("rotation", "Rotation", 0),
     F("streakLength", "Length (px)", 340, 0, 3000),
     F("streakFalloff", "Falloff", 1.35, 0.1, 6),
     F("taper", "Taper", 1.2, 0.1, 6),
     F("streakIntensity", "Streak Intensity (%)", 120, 0, 600),
     F("streakWidth", "Streak Width (%)", 30, 0, 200),
     F("unevenness", "Unevenness (%)", 22, 0, 100),
     F("spinSpeed", "Spin Speed (rad/s)", 0, -3, 3),
     F("haloBrightness", "Halo Brightness (%)", 55, 0, 400),
     F("haloRadius", "Halo Radius (px)", 90, 0, 1200),
     F("diffRed", "Diffraction Red Frequency", 6, -60, 60),
     F("diffGreen", "Diffraction Green Frequency", 0, -60, 60),
     F("diffBlue", "Diffraction Blue Frequency", -6, -60, 60),
     F("spectralAmount", "Spectral Rainbow (%)", 35, 0, 100),
     F("bloomFxAmount", "Bloom (%)", 45, 0, 400),
     F("bloomFxRadius", "Bloom Radius (px)", 60, 0, 900),
     F("coreAmount", "Core Amount (%)", 70, 0, 400),
     F("flickerStrength", "Flicker Strength (%)", 14, 0, 100),
     F("flickerSpeed", "Flicker Speed (Hz)", 3.2, 0, 30),
     C("flareColor", "Flare Colour", "#FFF3D6"),
     F("colorize", "Colorize (%)", 18, 0, 100),
     F("flareSaturation", "Saturation (%)", 125, 0, 300),
     A("flareHue", "Hue Shift", 0),
     F("streakSoftness", "Streak Softness (%)", 40, 0, 100),
     C("haloColor", "Halo Colour", "#FFE9C4"),
     E("composite", "Composite", ["Screen", "Flare Only", "Add"], 0),
     F("seed", "Seed", 13, 0, 999)],
    [preset("Default"),
     preset("Cross Screen Classic", streaks=4, streakLength=520,
            threshold=45, spectralAmount=55),
     preset("Six Point Star", streaks=6, rotation=15,
            streakLength=420, brightness=150),
     preset("Eight Point Sparkle", streaks=8, streakLength=300,
            threshold=62, flickerStrength=40),
     preset("Anamorphic Pair", streaks=2, rotation=90,
            streakLength=900, colorize=55, flareColor="#4D9FFF"),
     preset("Golden Glint", flareColor="#FFC84D", colorize=70,
            haloBrightness=90, threshold=58),
     preset("Rainbow Diffraction", spectralAmount=100, diffRed=22,
            diffBlue=-22, streakLength=560, flareSaturation=170),
     preset("Subtle Cinematic", threshold=68, brightness=75,
            streakLength=220, haloBrightness=30, spectralAmount=12),
     preset("Concert Blast", threshold=32, brightness=240,
            streakLength=760, composite=2, bloomFxAmount=110),
     preset("Candle Twinkle", flickerStrength=65, flickerSpeed=6,
            streaks=6, streakLength=260, flareColor="#FFB35C",
            colorize=60),
     preset("Spinning Magic", spinSpeed=0.5, streaks=6,
            spectralAmount=70, unevenness=45),
     preset("Halo Only", streakIntensity=0, haloBrightness=170,
            haloRadius=180, bloomFxAmount=80),
     preset("Flare Only Matte", composite=1, brightness=180),
     preset("Violet Stage", flareColor="#9D6BFF", colorize=75,
            streaks=6, streakLength=640, threshold=40)],
    [dict(scale=0.5, target="fxa", body=SF_PASS1),
     dict(scale=0.5, target="fxb", inputs=["fxa"], body=SF_PASS2),
     dict(inputs=["fxa", "fxb"], body=SF_PASS3)],
    700))

# =====================================================================
# 13. Crates Unmult - remove black (or white / colour) backgrounds,
# Bias controls the transparency threshold (vendor).
# =====================================================================
UNMULT_BODY = r"""
float lb_key_alpha(vec3 q_rgb) {
    int q_m = int(floor(mode + 0.5));
    float q_a;
    if (q_m == 1) {
        q_a = 1.0 - min(q_rgb.r, min(q_rgb.g, q_rgb.b));
    } else if (q_m == 2) {
        float q_d = length(q_rgb - keyColor.rgb);
        q_a = lb_soft(q_d, keyTolerance * 0.01,
                      keySoftness * 0.01 + 0.001);
    } else {
        q_a = max(q_rgb.r, max(q_rgb.g, q_rgb.b));
    }
    q_a = clamp((q_a - bias * 0.01 - blackPoint * 0.01)
                / max(whitePoint * 0.01 - blackPoint * 0.01, 0.01),
                0.0, 1.0);
    q_a = pow(q_a, max(alphaGamma, 0.05));
    q_a = clamp(q_a * (alphaGain * 0.01), 0.0, 1.0);
    if (invertAlpha > 0.5) q_a = 1.0 - q_a;
    return q_a;
}
vec4 lb_effect_main(vec2 uv) {
    vec4 q_src = fx_src(uv);
    vec3 q_rgb = fx_straight(q_src).rgb * q_src.a;
    if (premultInput < 0.5) q_rgb = fx_straight(q_src).rgb;
    float q_a = lb_key_alpha(q_rgb);
    if (edgeRefine > 0.5) {
        float q_sum = q_a * 2.0;
        float q_w = 2.0;
        for (int q_i = 0; q_i < 8; ++q_i) {
            float q_ang = float(q_i) * 0.78539816;
            vec2 q_o = fx_uv(vec2(cos(q_ang), sin(q_ang)) * edgeRefine);
            vec4 q_n = fx_src(uv + q_o);
            vec3 q_nr = fx_straight(q_n).rgb * q_n.a;
            q_sum += lb_key_alpha(q_nr);
            q_w += 1.0;
        }
        q_a = mix(q_a, q_sum / q_w, clamp(edgeBlend * 0.01, 0.0, 1.0));
    }
    q_a = clamp((q_a - choke * 0.005)
                / max(1.0 - abs(choke) * 0.005, 0.05), 0.0, 1.0);
    vec3 q_straight;
    int q_m = int(floor(mode + 0.5));
    if (q_m == 1) {
        q_straight = q_a > 0.001
            ? clamp((q_rgb - vec3(1.0 - q_a)) / q_a, 0.0, 4.0)
            : vec3(0.0);
    } else if (q_m == 2) {
        vec3 q_despilled = q_rgb - keyColor.rgb * (1.0 - q_a)
                         * (despill * 0.01);
        q_straight = q_a > 0.001 ? max(q_despilled, vec3(0.0)) / q_a
                                 : vec3(0.0);
    } else {
        q_straight = q_a > 0.001 ? q_rgb / q_a : vec3(0.0);
    }
    if (despill > 0.5 && q_m == 0) {
        float q_l = fx_luma(q_straight);
        q_straight = mix(q_straight, vec3(q_l),
                         clamp((despill * 0.01) * (1.0 - q_a), 0.0, 1.0));
    }
    float q_sat_amt = (restoreSaturation * 0.01)
        * mix(1.0, clamp(q_a * 2.0, 0.0, 1.0),
              clamp(satProtect * 0.01, 0.0, 1.0));
    q_straight = lb_sat(q_straight, q_sat_amt);
    q_straight = clamp(q_straight, vec3(blackClamp * 0.01),
                       vec3(whiteClamp * 0.01));
    q_straight *= brightness * 0.01;
    q_straight = pow(max(q_straight, vec3(0.0)),
                     vec3(max(colorGamma, 0.05)));
    if (abs(hueShift) > 0.001) q_straight = lb_hue(q_straight, hueShift);
    q_straight = mix(q_straight, tintColor.rgb,
                     clamp(tintAmount * 0.01, 0.0, 1.0) * q_a);
    if (ditherAmount > 0.5) {
        float q_d = (lb_bayer4(fx_px(uv)) - 0.5) * (ditherAmount * 0.01);
        q_a = clamp(q_a + q_d * 0.08, 0.0, 1.0);
    }
    float q_out_a = keepAlpha > 0.5 ? max(q_a, q_src.a) : q_a;
    q_out_a *= clamp(opacity * 0.01, 0.0, 1.0);
    int q_vm = int(floor(viewMode + 0.5));
    if (q_vm == 1) return fx_out(vec4(vec3(q_out_a), 1.0));
    if (q_vm == 2) {
        vec2 q_chk = floor(fx_px(uv) / 16.0);
        float q_c = mod(q_chk.x + q_chk.y, 2.0) * 0.25 + 0.35;
        return fx_out(vec4(mix(vec3(q_c), q_straight, q_out_a), 1.0));
    }
    if (q_vm == 3) {
        vec3 q_over = mix(bgColor.rgb, q_straight, q_out_a);
        return fx_out(vec4(q_over, 1.0));
    }
    if (outputPremult < 0.5 && q_out_a > 0.001) {
        q_straight = q_straight / q_out_a;
    }
    return fx_out(vec4(max(q_straight, vec3(0.0)),
                       clamp(q_out_a, 0.0, 1.0)));
}
"""
PLUGINS.append(plug(
    "crates-unmult", "Crates Unmult", "ProductionCrate Keying",
    "Removes black backgrounds from fire, lightning and other "
    "emissive VFX while preserving colour, with Bias threshold, "
    "white and colour key modes, despill and edge refine.",
    [F("bias", "Bias (%)", 4, -50, 95),
     E("mode", "Mode", ["Black Background", "White Background",
                        "Colour Key"], 0),
     C("keyColor", "Key Colour", "#00FF00"),
     F("keyTolerance", "Key Tolerance (%)", 28, 0, 150),
     F("keySoftness", "Key Softness (%)", 22, 0, 100),
     F("blackPoint", "Black Point (%)", 0, 0, 90),
     F("whitePoint", "White Point (%)", 100, 10, 200),
     F("alphaGamma", "Alpha Gamma", 1.0, 0.2, 3),
     F("alphaGain", "Alpha Gain (%)", 100, 0, 400),
     F("choke", "Choke (%)", 0, -50, 90),
     F("edgeRefine", "Edge Refine (px)", 1.5, 0, 40),
     F("edgeBlend", "Edge Blend (%)", 45, 0, 100),
     F("despill", "Despill (%)", 35, 0, 100),
     F("restoreSaturation", "Restore Saturation (%)", 108, 0, 300),
     F("brightness", "Brightness (%)", 100, 0, 400),
     F("colorGamma", "Colour Gamma", 1.0, 0.2, 3),
     A("hueShift", "Hue Shift", 0),
     C("tintColor", "Tint Colour", "#FFFFFF"),
     F("tintAmount", "Tint (%)", 0, 0, 100),
     B("premultInput", "Premultiplied Input", True),
     B("keepAlpha", "Keep Source Alpha", False),
     B("invertAlpha", "Invert Alpha", False),
     F("opacity", "Opacity (%)", 100, 0, 100),
     F("ditherAmount", "Alpha Dither (%)", 0, 0, 100),
     C("bgColor", "Preview Background", "#3A6EA5"),
     F("whiteClamp", "White Clamp (%)", 400, 50, 800),
     F("blackClamp", "Black Clamp (%)", 0, -100, 100),
     F("satProtect", "Saturation Protect (%)", 0, 0, 100),
     B("outputPremult", "Premultiplied Output", True),
     E("viewMode", "View",
       ["Result", "Alpha Matte", "Checker Preview", "Over Colour"], 0),
     F("seed", "Seed", 2, 0, 999)],
    [preset("Default"),
     preset("Fire Element", bias=2, restoreSaturation=125,
            brightness=112, alphaGamma=0.85),
     preset("Lightning Bolt", bias=8, alphaGain=130,
            restoreSaturation=115, edgeRefine=2.5),
     preset("Smoke Wisp", bias=14, alphaGamma=1.5, despill=65,
            restoreSaturation=70),
     preset("Daylight Fire", alphaGain=165, bias=0,
            restoreSaturation=135, brightness=118),
     preset("White Background", mode=1, bias=3, despill=45),
     preset("Green Screen Key", mode=2, keyColor="#00E600",
            keyTolerance=34, despill=80, edgeRefine=2),
     preset("Blue Screen Key", mode=2, keyColor="#0040FF",
            keyTolerance=30, despill=75),
     preset("Hard Cutout", bias=22, alphaGamma=0.55, choke=18,
            edgeBlend=15),
     preset("Feathered Glow", bias=-8, alphaGamma=1.7,
            edgeRefine=6, edgeBlend=80),
     preset("Matte Check", viewMode=1),
     preset("Checker Check", viewMode=2),
     preset("Over Sky Preview", viewMode=3, bgColor="#87B5E5"),
     preset("Tinted Energy", tintColor="#37E0FF", tintAmount=45,
            restoreSaturation=140, brightness=120)],
    [dict(body=UNMULT_BODY)],
    16))

# =====================================================================
# 14. Crates VHS Master - signal-path VHS: All Effects / Noise /
# Distortion masters, static, colour noise, headswitch spikes,
# splotch + tracking noise, flagging, vertical shake, micro warps,
# sharpness, tint, saturation, black borders, signal echo (vendor).
# =====================================================================
VHS_PASS1 = r"""
vec4 aurea_main(vec2 uv) {
    float q_all = allEffects * 0.01;
    float q_dist = distortionAmount * 0.01 * q_all;
    float q_t = aurea.time.x;
    float q_frame = floor(q_t * max(animRate, 1.0));
    vec2 q_uv = uv;
    float q_line = floor(uv.y * aurea.region.w);
    q_uv.x += lb_tnoise(q_line * 0.35 + q_frame * 3.0, seed)
            * (lineJitter * 0.01) * q_dist * 0.012;
    q_uv.x += sin(uv.y * 22.0 + q_t * 2.4) * (microWarp * 0.01)
            * q_dist * 0.006;
    q_uv.x += (fx_noise(vec2(uv.y * 14.0, q_t * 0.7 + seed)) - 0.5)
            * (microWarp * 0.01) * q_dist * 0.02;
    float q_flag = exp(-pow(uv.y * 5.5, 2.0));
    q_uv.x += q_flag * (flagging * 0.01) * q_dist * 0.09
            * (0.6 + 0.4 * sin(q_t * 7.0));
    float q_track_y = fract(q_t * trackingSpeed * 0.06 + fx_hash1(seed));
    float q_track = exp(-pow((uv.y - q_track_y)
                              / max(trackingWidth * 0.01, 0.005), 2.0));
    q_uv.x += q_track * (trackingAmount * 0.01) * q_dist * 0.14
            * lb_tnoise(q_line * 0.8 + q_frame, seed + 3.0);
    q_uv.y += lb_tnoise(q_t * 9.0, seed + 5.0)
            * (verticalShake * 0.01) * q_dist * 0.012;
    float q_head = smoothstep(0.965, 1.0, uv.y);
    q_uv.x += q_head * (headSwitch * 0.01) * q_dist * 0.06
            * lb_tnoise(q_line + q_frame * 9.0, seed + 8.0);
    vec2 q_chroma_off = fx_uv(vec2(chromaDelay * q_dist, 0.0));
    vec3 q_rgb;
    vec4 q_cg = fx_src(lb_edge(q_uv, edgeMode));
    float q_blur_r = chromaBlur * q_dist;
    vec4 q_cr = fx_src(lb_edge(q_uv + q_chroma_off
                       + fx_uv(vec2(q_blur_r, 0.0)), edgeMode));
    vec4 q_cr2 = fx_src(lb_edge(q_uv + q_chroma_off
                        - fx_uv(vec2(q_blur_r, 0.0)), edgeMode));
    vec4 q_cb = fx_src(lb_edge(q_uv - q_chroma_off
                       + fx_uv(vec2(q_blur_r, 0.0)), edgeMode));
    vec4 q_cb2 = fx_src(lb_edge(q_uv - q_chroma_off
                        - fx_uv(vec2(q_blur_r, 0.0)), edgeMode));
    q_rgb.r = (q_cr.r + q_cr2.r) * 0.5;
    q_rgb.g = q_cg.g;
    q_rgb.b = (q_cb.b + q_cb2.b) * 0.5;
    float q_a = q_cg.a;
    vec3 q_st = q_a > 0.001 ? q_rgb / q_a : vec3(0.0);
    if (lumaBlur > 0.5) {
        vec4 q_soft = fx_blur_src(q_uv, lumaBlur * q_dist, 16);
        q_st = mix(q_st, fx_straight(q_soft).rgb, 0.55);
    }
    if (echoAmount > 0.5) {
        vec4 q_echo = fx_src(lb_edge(q_uv + fx_uv(vec2(echoOffset, 0.0)),
                                     edgeMode));
        q_st += fx_straight(q_echo).rgb * (echoAmount * 0.01) * q_all * 0.6;
    }
    return fx_out(vec4(max(q_st, vec3(0.0)), clamp(q_a, 0.0, 1.0)));
}
"""
VHS_PASS2 = r"""
vec4 lb_effect_main(vec2 uv) {
    float q_all = allEffects * 0.01;
    float q_noise_amt = noiseAmount * 0.01 * q_all;
    float q_t = aurea.time.x;
    float q_frame = floor(q_t * max(animRate, 1.0));
    vec4 q_base = textureLod(fxa, uv, 0.0);
    vec3 q_col = fx_straight(q_base).rgb;
    float q_a = q_base.a;
    if (sharpness > 0.5) {
        vec3 q_soft = fx_straight(fx_blur_tex(fxa, uv, 2.2, 12)).rgb;
        q_col += (q_col - q_soft) * (sharpness * 0.01) * q_all;
    }
    float q_drift = 1.0 + lb_tnoise(q_t * 1.7, seed + 21.0)
                  * (levelDrift * 0.01) * q_all * 0.35;
    q_col *= (brightness * 0.01) * q_drift;
    q_col = (q_col - vec3(0.18)) * (contrast * 0.01) + vec3(0.18);
    q_col += vec3(blackLift * 0.01) * q_all;
    q_col = lb_sat(q_col, saturation * 0.01);
    float q_hue_wob = sin(q_t * hueWobbleSpeed * 6.2831853)
                    * (hueWobble * 0.01) * 0.6;
    if (abs(q_hue_wob) > 0.001) q_col = lb_hue(q_col, q_hue_wob);
    q_col *= mix(vec3(1.0), tapeTint.rgb * 1.7,
                 clamp(tintAmount * 0.01, 0.0, 1.0));
    vec2 q_px = fx_px(uv);
    float q_snow = fx_hash(floor(q_px / max(snowSize, 0.5))
                           + vec2(q_frame * 13.0, seed));
    q_col += (q_snow - 0.5) * (snowAmount * 0.01) * q_noise_amt * 0.9;
    vec3 q_cnoise = vec3(
        fx_hash(floor(q_px / 3.0) + vec2(q_frame * 7.0, seed)),
        fx_hash(floor(q_px / 3.0) + vec2(seed, q_frame * 5.0)),
        fx_hash(floor(q_px / 3.0) + vec2(q_frame * 3.0, seed + 9.0))) - 0.5;
    q_col += q_cnoise * (chromaNoise * 0.01) * q_noise_amt * 0.55;
    float q_splotch = fx_fbm(q_px / max(splotchScale, 4.0)
                             + vec2(q_frame * 0.7, seed), 3);
    q_col += (q_splotch - 0.5) * (splotchNoise * 0.01) * q_noise_amt * 0.8;
    float q_track_y = fract(q_t * trackingSpeed * 0.06 + fx_hash1(seed));
    float q_track = exp(-pow((uv.y - q_track_y)
                              / max(trackingWidth * 0.01, 0.005), 2.0));
    q_col += (q_snow - 0.35) * q_track * (trackingNoise * 0.01)
           * q_noise_amt * 1.4;
    float q_head = smoothstep(0.955, 1.0, uv.y);
    float q_spike = step(0.72, fx_hash(vec2(floor(q_px.x / 6.0),
                                            q_frame + seed)));
    q_col = mix(q_col, vec3(q_spike), q_head
                * clamp(headSwitch * 0.01, 0.0, 1.0) * q_noise_amt * 0.8);
    float q_drop_row = floor(uv.y * 90.0);
    float q_drop = step(1.0 - dropoutAmount * 0.004,
                        fx_hash(vec2(q_drop_row, q_frame * 3.0 + seed)));
    float q_drop_len = step(fx_hash(vec2(q_drop_row, seed + 4.0)), uv.x)
                     * step(uv.x, fx_hash(vec2(q_drop_row, seed + 4.0))
                            + 0.35);
    q_col = mix(q_col, vec3(0.92), q_drop * q_drop_len
                * clamp(q_noise_amt, 0.0, 1.0) * 0.85);
    float q_scan = 0.5 + 0.5 * sin(uv.y * aurea.region.w * 3.14159265);
    q_col *= 1.0 - (scanlineAmount * 0.01) * q_all * (1.0 - q_scan) * 0.5;
    if (blueBloom > 0.5) {
        vec4 q_b = fx_blur_tex(fxa, uv, 36.0, 16);
        q_col += vec3(0.25, 0.45, 1.0) * fx_luma(q_b.rgb)
               * (blueBloom * 0.01) * q_all * 0.7;
    }
    float q_border = clamp(blackBorders * 0.01, 0.0, 0.45);
    float q_in = step(q_border, uv.x) * step(uv.x, 1.0 - q_border)
               * step(q_border * borderAspect, uv.y)
               * step(uv.y, 1.0 - q_border * borderAspect);
    q_col *= mix(1.0, q_in, step(0.001, q_border));
    q_a = mix(q_a, q_a * q_in, step(0.001, q_border));
    return fx_out(vec4(max(q_col, vec3(0.0)), clamp(q_a, 0.0, 1.0)));
}
"""
PLUGINS.append(plug(
    "crates-vhs-master", "Crates VHS Master", "ProductionCrate Stylize",
    "Analogue tape simulation: tracking errors, head-switch spikes, "
    "chroma delay and blur, static, colour and splotch noise, "
    "flagging, micro warps, signal echo and 4:3 black borders.",
    [F("allEffects", "All Effects (%)", 100, 0, 200),
     F("noiseAmount", "Noise (%)", 100, 0, 300),
     F("distortionAmount", "Distortion (%)", 100, 0, 300),
     F("snowAmount", "Static (%)", 26, 0, 100),
     F("snowSize", "Static Size (px)", 1.6, 0.5, 12),
     F("chromaNoise", "Tape Colour Noise (%)", 30, 0, 100),
     F("headSwitch", "Headswitch Spikes (%)", 45, 0, 100),
     F("splotchNoise", "Splotch Noise (%)", 24, 0, 100),
     F("splotchScale", "Splotch Scale (px)", 90, 8, 900),
     F("trackingNoise", "Tracking Noise (%)", 55, 0, 200),
     F("trackingAmount", "Tracking Warp (%)", 40, 0, 200),
     F("trackingWidth", "Tracking Width (%)", 7, 0.5, 60),
     F("trackingSpeed", "Tracking Speed", 0.8, -4, 4),
     F("flagging", "Flagging (%)", 35, 0, 200),
     F("verticalShake", "Vertical Shake (%)", 22, 0, 200),
     F("microWarp", "Micro Warps (%)", 38, 0, 200),
     F("lineJitter", "Line Jitter (%)", 30, 0, 200),
     F("chromaBlur", "Chroma Blur (px)", 7, 0, 80),
     F("chromaDelay", "Chroma Delay (px)", 5, -60, 60),
     F("lumaBlur", "Luma Blur (px)", 2.2, 0, 60),
     F("echoAmount", "Signal Echo (%)", 16, 0, 100),
     F("echoOffset", "Echo Offset (px)", 26, -300, 300),
     F("sharpness", "Sharpness (%)", 32, 0, 200),
     F("brightness", "Brightness (%)", 103, 0, 300),
     F("contrast", "Contrast (%)", 106, 0, 300),
     C("tapeTint", "Tint Colour", "#C9B8FF"),
     F("tintAmount", "Tint (%)", 16, 0, 100),
     F("saturation", "Saturation (%)", 86, 0, 300),
     F("blackLift", "Black Lift (%)", 4, 0, 60),
     F("blackBorders", "Black Borders (%)", 0, 0, 45),
     F("borderAspect", "Border Aspect", 0.55, 0, 2),
     F("hueWobble", "Hue Wobble (%)", 14, 0, 100),
     F("hueWobbleSpeed", "Hue Wobble Speed (Hz)", 0.35, 0, 6),
     F("blueBloom", "Blue Bloom (%)", 10, 0, 200),
     F("dropoutAmount", "Dropouts (%)", 22, 0, 100),
     F("levelDrift", "Level Drift (%)", 20, 0, 100),
     F("scanlineAmount", "Scanlines (%)", 18, 0, 100),
     F("animRate", "Animation Rate (fps)", 24, 1, 60),
     E("edgeMode", "Edge Mode", EDGE, 1),
     F("seed", "Seed", 19, 0, 999)],
    [preset("Default"),
     preset("Standard", allEffects=80, snowAmount=16,
            trackingAmount=22, saturation=92),
     preset("Clean", allEffects=42, snowAmount=7, chromaNoise=10,
            trackingAmount=8, headSwitch=12, sharpness=55),
     preset("Sharp", sharpness=95, lumaBlur=0.8, chromaBlur=3,
            tintAmount=5, saturation=100),
     preset("Camcorder 92", blackBorders=11, saturation=78,
            tapeTint="#FFD9B8", tintAmount=24,
            verticalShake=45),
     preset("Retro Rental", allEffects=125, snowAmount=38,
            dropoutAmount=48, levelDrift=45, blackLift=8),
     preset("Corrupted", allEffects=185, trackingAmount=150,
            trackingNoise=140, flagging=120, dropoutAmount=85,
            snowAmount=60),
     preset("Streaks", echoAmount=65, echoOffset=64, chromaDelay=22,
            chromaBlur=20, microWarp=70),
     preset("Hue Wobble", hueWobble=85, hueWobbleSpeed=0.9,
            saturation=115),
     preset("Blue Bloom", blueBloom=95, tapeTint="#8FB7FF",
            tintAmount=42, saturation=95),
     preset("Black And White", saturation=0, snowAmount=42,
            contrast=118, tintAmount=0),
     preset("Tracking Nightmare", trackingAmount=190,
            trackingWidth=16, trackingSpeed=1.8, trackingNoise=170),
     preset("Headswitch Heavy", headSwitch=100, flagging=90,
            verticalShake=60),
     preset("Faded Archive", saturation=48, blackLift=14,
            contrast=82, brightness=112, splotchNoise=60,
            dropoutAmount=40)],
    [dict(target="fxa", body=VHS_PASS1),
     dict(inputs=["fxa"], body=VHS_PASS2)],
    80))

if __name__ == "__main__":
    wanted = set(sys.argv[1:])
    sel = [p for p in PLUGINS if not wanted or p["slug"] in wanted]
    assert sel, "no matching slugs"
    assert len(PLUGINS) == 14, len(PLUGINS)
    write_plugins(sel)
    print(f"wrote {len(sel)} plugins")
