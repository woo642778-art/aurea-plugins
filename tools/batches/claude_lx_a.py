#!/usr/bin/env python3
"""Regenerate 15 ProductionCrate (LaForge) plugins in claude-src/lx_all/.

Run from repo root:  python3 tools/batches/claude_lx_a.py [slug ...]
Research: docs/research/claude_lx_a.md. Original ProductionCrate controls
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
vec3 lx_sat(vec3 q_c, float q_amt) {
    float q_l = fx_luma(q_c);
    return max(mix(vec3(q_l), q_c, q_amt), vec3(0.0));
}
vec3 lx_hue(vec3 q_c, float q_ang) {
    vec3 q_hsv = fx_rgb2hsv(max(q_c, vec3(0.0)));
    q_hsv.x = fract(q_hsv.x + q_ang / 6.2831853);
    return fx_hsv2rgb(q_hsv);
}
int lx_taps(float q_quality) {
    int q_i = int(floor(q_quality + 0.5));
    if (q_i == 0) return 16;
    if (q_i == 1) return 32;
    if (q_i == 2) return 48;
    return 64;
}
vec2 lx_edge(vec2 q_uv, float q_mode) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 1) return clamp(q_uv, vec2(0.001), vec2(0.999));
    if (q_m == 2) return fract(q_uv);
    if (q_m == 3) {
        vec2 q_w = mod(q_uv, vec2(2.0));
        return mix(q_w, vec2(2.0) - q_w, step(vec2(1.0), q_w));
    }
    return q_uv;
}
float lx_inside(vec2 q_uv) {
    return step(0.0, q_uv.x) * step(q_uv.x, 1.0)
         * step(0.0, q_uv.y) * step(q_uv.y, 1.0);
}
float lx_bayer2(vec2 q_a) {
    q_a = floor(q_a);
    return fract(dot(q_a, vec2(0.5, q_a.y * 0.75)));
}
float lx_bayer4(vec2 q_a) { return lx_bayer2(q_a * 0.5) * 0.25 + lx_bayer2(q_a); }
float lx_hash3(vec3 q_p) {
    q_p = fract(q_p * vec3(0.1031, 0.1030, 0.0973));
    q_p += dot(q_p, q_p.yxz + 33.33);
    return fract((q_p.x + q_p.y) * q_p.z);
}
float lx_noise3(vec3 q_p) {
    vec3 q_i = floor(q_p);
    vec3 q_f = fract(q_p);
    vec3 q_u = q_f * q_f * (3.0 - 2.0 * q_f);
    float q_a = mix(lx_hash3(q_i), lx_hash3(q_i + vec3(1.0, 0.0, 0.0)), q_u.x);
    float q_b = mix(lx_hash3(q_i + vec3(0.0, 1.0, 0.0)),
                    lx_hash3(q_i + vec3(1.0, 1.0, 0.0)), q_u.x);
    float q_c = mix(lx_hash3(q_i + vec3(0.0, 0.0, 1.0)),
                    lx_hash3(q_i + vec3(1.0, 0.0, 1.0)), q_u.x);
    float q_d = mix(lx_hash3(q_i + vec3(0.0, 1.0, 1.0)),
                    lx_hash3(q_i + vec3(1.0, 1.0, 1.0)), q_u.x);
    return mix(mix(q_a, q_b, q_u.y), mix(q_c, q_d, q_u.y), q_u.z);
}
float lx_fbm3(vec3 q_p, int q_oct, float q_rough, float q_lac) {
    float q_s = 0.0;
    float q_amp = 0.5;
    float q_norm = 0.0;
    for (int q_k = 0; q_k < 6; ++q_k) {
        if (q_k >= q_oct) break;
        q_s += q_amp * lx_noise3(q_p);
        q_norm += q_amp;
        q_p = q_p * q_lac + vec3(17.1, 9.7, 5.3);
        q_amp *= q_rough;
    }
    return q_s / max(q_norm, 1e-4);
}
vec3 lx_rotx(vec3 q_p, float q_a) {
    float q_c = cos(q_a); float q_s = sin(q_a);
    return vec3(q_p.x, q_c * q_p.y - q_s * q_p.z, q_s * q_p.y + q_c * q_p.z);
}
vec3 lx_roty(vec3 q_p, float q_a) {
    float q_c = cos(q_a); float q_s = sin(q_a);
    return vec3(q_c * q_p.x + q_s * q_p.z, q_p.y, -q_s * q_p.x + q_c * q_p.z);
}
vec3 lx_rotz(vec3 q_p, float q_a) {
    float q_c = cos(q_a); float q_s = sin(q_a);
    return vec3(q_c * q_p.x - q_s * q_p.y, q_s * q_p.x + q_c * q_p.y, q_p.z);
}
// Procedural star field on the sphere of directions (two cell scales).
vec3 lx_stars(vec3 q_d, float q_density, float q_bright, float q_seed) {
    vec3 q_s = vec3(0.0);
    for (int q_l = 0; q_l < 2; ++q_l) {
        float q_sc = q_l == 0 ? 70.0 : 190.0;
        vec3 q_p = q_d * q_sc + q_seed * 13.7;
        vec3 q_id = floor(q_p);
        float q_h = lx_hash3(q_id + float(q_l) * 31.0);
        if (q_h < q_density * (q_l == 0 ? 0.10 : 0.28)) {
            vec3 q_c = q_id + 0.5;
            float q_dd = length(q_p - q_c);
            float q_h2 = lx_hash3(q_id + 7.0);
            float q_b = exp(-q_dd * q_dd * (q_l == 0 ? 22.0 : 46.0))
                      * (0.25 + 2.6 * pow(q_h2, 6.0));
            vec3 q_t = mix(vec3(1.0, 0.78, 0.58), vec3(0.62, 0.78, 1.0),
                           lx_hash3(q_id + 3.0));
            q_s += q_t * q_b;
        }
    }
    return q_s * q_bright;
}
vec3 lx_tonemap(vec3 q_c, float q_amt) {
    vec3 q_m = q_c / (1.0 + max(q_c, vec3(0.0)));
    return mix(q_c, q_m * 1.6, clamp(q_amt, 0.0, 1.0));
}
// 1D smooth value noise over time (camera shake / flicker), -1..1.
float lx_tnoise(float q_t, float q_seed) {
    float q_i = floor(q_t);
    float q_f = fract(q_t);
    float q_u = q_f * q_f * (3.0 - 2.0 * q_f);
    float q_a = fx_hash1(q_i + q_seed * 17.31);
    float q_b = fx_hash1(q_i + 1.0 + q_seed * 17.31);
    return mix(q_a, q_b, q_u) * 2.0 - 1.0;
}
float lx_tfbm(float q_t, float q_seed, int q_oct, float q_rough, float q_lac) {
    float q_s = 0.0; float q_amp = 1.0; float q_norm = 0.0; float q_f = 1.0;
    for (int q_k = 0; q_k < 6; ++q_k) {
        if (q_k >= q_oct) break;
        q_s += q_amp * lx_tnoise(q_t * q_f, q_seed + float(q_k) * 3.7);
        q_norm += q_amp;
        q_amp *= q_rough;
        q_f *= q_lac;
    }
    return q_s / max(q_norm, 1e-4);
}
"""

# Common finishing wrap (grade / bloom / grain / vignette / pulse / blend /
# master mix), neutral defaults. Uses the effect's `seed` param.
FINISH = r"""
float lx_blend_mode(float q_m) {
    int q_i = int(floor(q_m + 0.5));
    if (q_i == 1) return 1.0;
    if (q_i == 2) return 3.0;
    if (q_i == 3) return 4.0;
    if (q_i == 4) return 5.0;
    if (q_i == 5) return 8.0;
    if (q_i == 6) return 2.0;
    return 0.0;
}
vec4 lx_finish(vec4 q_eff, vec2 q_uv) {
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
    q_c.rgb = lx_sat(q_c.rgb, gradeSaturation * 0.01);
    if (abs(gradeHue) > 0.001) q_c.rgb = lx_hue(q_c.rgb, gradeHue);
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
                              lx_blend_mode(masterBlendMode));
    vec3 q_col = mix(q_base.rgb, q_blended, q_mix);
    float q_a = mix(q_src.a, q_c.a, q_mix);
    if (masterBlendMode > 0.5) q_a = max(q_src.a, q_c.a * q_mix);
    return fx_out(vec4(max(q_col, vec3(0.0)), clamp(q_a, 0.0, 1.0)));
}
vec4 aurea_main(vec2 uv) { return lx_finish(lx_effect_main(uv), uv); }
"""

QUALITY = ["Fast", "Medium", "High", "Ultra"]
EDGE = ["Transparent", "Extend Edge Pixels", "Wrap Around", "Mirror"]


def plug(slug, name, category, summary, params, presets, passes, margin,
         kind="shader"):
    """params = original + extension controls (must include `seed`); the
    common finish section is appended here. passes = list of dicts with
    keys scale/target/inputs/body; the last body defines
    vec4 lx_effect_main(vec2 uv) returning premultiplied colour."""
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
                assert body.count("vec4 lx_effect_main(vec2 uv)") == 1, p["slug"]
                body = body.rstrip() + "\n" + FINISH
            else:
                assert body.count("vec4 aurea_main(vec2 uv)") == 1, p["slug"]
            text = (f"// {p['name']} - {shader}\n"
                    f"// Generated by tools/batches/claude_lx_a.py; "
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
# 1. Crates 3D Displace (shader3d) - height/depth map -> 3D relief.
# Original: displaces 2D layers into 3D geometry using depth maps.
# =====================================================================
PLUGINS.append(plug(
    "crates-3d-displace", "Crates 3D Displace", "ProductionCrate 3D",
    "Turns the layer into a 3D height field from its luma, alpha or a "
    "depth/height map layer, ray-marched from an orbiting camera with "
    "lighting, shadows, grid and fog.",
    [
        E("heightSource", "Height From",
          ["Layer Luma", "Map Layer Luma", "Map Layer Alpha",
           "Layer Alpha", "Map Red Channel"], 1),
        L("mapLayer", "Depth / Height Map Layer"),
        F("heightAmount", "Height (%)", 22, 0, 200),
        F("baseOffset", "Base Offset (%)", 0, -100, 100),
        F("heightContrast", "Height Contrast (%)", 100, 0, 400),
        F("heightGamma", "Height Gamma", 1.0, 0.2, 3),
        B("invertHeight", "Invert Height", False),
        F("smoothing", "Smoothing (px)", 6, 0, 64),
        B("alphaZero", "Transparent Areas Are Low", True),
        F("edgeFade", "Edge Fade (%)", 4, 0, 50),
        A("camYaw", "Camera Yaw", -18),
        A("camPitch", "Camera Pitch", 38),
        F("camDist", "Camera Distance", 2.4, 0.4, 8),
        F("camFov", "Field Of View (deg)", 42, 10, 120),
        F("camOrbit", "Orbit Speed (deg/s)", 0, -90, 90),
        P("camTarget", "Look Offset", [0.5, 0.5]),
        A("lightAngle", "Light Direction", -40),
        {"id": "lightHeight", "type": "angle", "label": "Light Height",
         "default": 42, "min": 0, "max": 90},
        C("lightColor", "Light Colour", "#FFFFFF"),
        F("lighting", "Lighting Amount (%)", 75, 0, 200),
        F("lightIntensity", "Light Intensity (%)", 115, 0, 400),
        F("ambient", "Ambient (%)", 34, 0, 200),
        F("specular", "Specular (%)", 14, 0, 200),
        F("gloss", "Glossiness (%)", 55, 0, 100),
        B("shadowsOn", "Shadows", True),
        F("shadowAmount", "Shadow Amount (%)", 65, 0, 100),
        F("shadowSoft", "Shadow Softness", 1.0, 0.1, 4),
        F("sideShade", "Side Wall Brightness (%)", 48, 0, 200),
        E("colorMode", "Surface Colour",
          ["Layer Colour", "Height Ramp", "Mono Tint", "Normal Map"], 0),
        C("rampLow", "Ramp Low Colour", "#101828"),
        C("rampHigh", "Ramp High Colour", "#F2C879"),
        F("gridAmount", "Grid (%)", 0, 0, 100),
        F("gridLines", "Grid Lines", 28, 2, 120),
        F("gridWidth", "Grid Line Width", 1.0, 0.2, 4),
        C("gridColor", "Grid Colour", "#7FE6FF"),
        F("fogAmount", "Depth Fog (%)", 0, 0, 100),
        C("fogColor", "Fog Colour", "#0B0D12"),
        E("background", "Background",
          ["Transparent", "Solid Colour", "Gradient", "Layer"], 0),
        C("bgColor", "Background Colour", "#0B0D12"),
        C("bgTopColor", "Background Top Colour", "#1B2740"),
        B("solidSurface", "Solid Surface (ignore alpha)", False),
        E("viewMode", "View",
          ["Render", "Height Map", "Normals", "Depth"], 0),
        E("quality", "Quality", QUALITY, 1),
        I("seed", "Random Seed", 0, 0, 9999),
    ],
    [
        preset("Default"),
        preset("Terrain From Luma", heightSource=0, heightAmount=34,
               camPitch=46, camYaw=-24, colorMode=1),
        preset("Top Down Relief", camPitch=82, camYaw=0, heightAmount=16,
               lighting=55),
        preset("Hologram Grid", colorMode=2, rampHigh="#35E0FF",
               gridAmount=85, background=1, bgColor="#03121C",
               lightColor="#BFF3FF"),
        preset("Deep Extrude", heightAmount=85, camPitch=30, camDist=3.0,
               sideShade=30),
        preset("Inverted Dents", invertHeight=True, heightAmount=30,
               camPitch=44),
        preset("Slow Orbit", camOrbit=9, heightAmount=26, camPitch=40),
        preset("Low Angle Drama", camPitch=14, camDist=2.0, heightAmount=40,
               lightHeight=18, fogAmount=35),
        preset("Golden Height Ramp", colorMode=1, rampLow="#1A0E04",
               rampHigh="#FFD98A", lightIntensity=150),
        preset("Normal Map View", viewMode=2),
        preset("Height Map View", viewMode=1),
        preset("Studio Relief", background=2, lighting=95, ambient=48,
               specular=30),
        preset("Alpha Sculpture", heightSource=3, solidSurface=True,
               heightAmount=45, camYaw=22),
        preset("Foggy Peaks", heightSource=0, heightAmount=55, fogAmount=60,
               fogColor="#AFC6D8", background=2, bgTopColor="#DCE9F2",
               bgColor="#7E97AC"),
    ],
    [dict(body=r"""
float lx_height_raw(vec2 q_uv) {
    int q_m = int(floor(heightSource + 0.5));
    vec4 q_src = fx_src(q_uv);
    float q_h;
    if (q_m == 1 || q_m == 2 || q_m == 4) {
        vec4 q_map = mapLayer_connected
            ? textureLod(mapLayer, q_uv, 0.0) : q_src;
        vec4 q_st = fx_straight(q_map);
        if (q_m == 1) q_h = fx_luma(q_st.rgb) * (alphaZero > 0.5 ? q_map.a : 1.0);
        else if (q_m == 2) q_h = q_map.a;
        else q_h = q_st.r * (alphaZero > 0.5 ? q_map.a : 1.0);
    } else if (q_m == 3) {
        q_h = q_src.a;
    } else {
        vec4 q_st = fx_straight(q_src);
        q_h = fx_luma(q_st.rgb) * (alphaZero > 0.5 ? q_src.a : 1.0);
    }
    q_h = clamp((q_h - 0.5) * heightContrast * 0.01 + 0.5, 0.0, 1.0);
    q_h = pow(q_h, heightGamma);
    if (invertHeight > 0.5) q_h = 1.0 - q_h;
    float q_ef = edgeFade * 0.01;
    if (q_ef > 0.001) {
        vec2 q_e = smoothstep(vec2(0.0), vec2(q_ef), q_uv)
                 * smoothstep(vec2(1.0), vec2(1.0 - q_ef), q_uv);
        q_h *= q_e.x * q_e.y;
    }
    return baseOffset * 0.01 + q_h * heightAmount * 0.01;
}
float lx_height(vec2 q_uv) {
    if (smoothing < 0.5) return lx_height_raw(q_uv);
    vec2 q_o = fx_uv(vec2(smoothing));
    float q_s = lx_height_raw(q_uv) * 2.0;
    q_s += lx_height_raw(q_uv + vec2(q_o.x, 0.0));
    q_s += lx_height_raw(q_uv - vec2(q_o.x, 0.0));
    q_s += lx_height_raw(q_uv + vec2(0.0, q_o.y));
    q_s += lx_height_raw(q_uv - vec2(0.0, q_o.y));
    return q_s / 6.0;
}
vec4 lx_effect_main(vec2 uv) {
    float q_aspect = aurea.region.z / max(aurea.region.w, 1.0);
    vec2 q_n = vec2((uv.x - 0.5) * q_aspect, 0.5 - uv.y);
    float q_tf = tan(radians(clamp(camFov, 5.0, 170.0)) * 0.5);
    float q_yaw = camYaw + radians(camOrbit) * aurea.time.x;
    vec3 q_ro = lx_roty(lx_rotx(vec3(0.0, 0.0, -max(camDist, 0.05)),
                                -camPitch), q_yaw);
    vec3 q_rd = normalize(lx_roty(lx_rotx(
        normalize(vec3(q_n.x * 2.0 * q_tf, q_n.y * 2.0 * q_tf, 1.0)),
        -camPitch), q_yaw));
    q_ro += vec3(camTarget.x - 0.5, 0.5 - camTarget.y, 0.0) * 0.6;
    q_ro += vec3(fx_hash1(seed) - 0.5) * 0.0001;
    int q_steps = lx_taps(quality);
    float q_t = 0.0;
    float q_tmax = camDist + 3.0;
    float q_dt = q_tmax / float(q_steps);
    float q_hit = -1.0;
    float q_prev_t = 0.0;
    float q_prev_d = 1.0;
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_steps) break;
        q_t += q_dt;
        vec3 q_p = q_ro + q_rd * q_t;
        vec2 q_puv = vec2(q_p.x / max(q_aspect, 0.2) + 0.5, 0.5 - q_p.z);
        float q_h = lx_height(q_puv) * lx_inside(q_puv)
                  + (1.0 - lx_inside(q_puv)) * -0.6;
        float q_d = q_p.y - q_h;
        if (q_d < 0.0 && q_prev_d >= 0.0) {
            float q_lo = q_prev_t; float q_hi = q_t;
            for (int q_j = 0; q_j < 7; ++q_j) {
                float q_mid = (q_lo + q_hi) * 0.5;
                vec3 q_mp = q_ro + q_rd * q_mid;
                vec2 q_muv = vec2(q_mp.x / max(q_aspect, 0.2) + 0.5,
                                  0.5 - q_mp.z);
                float q_mh = lx_height(q_muv) * lx_inside(q_muv)
                           + (1.0 - lx_inside(q_muv)) * -0.6;
                if (q_mp.y - q_mh < 0.0) q_hi = q_mid; else q_lo = q_mid;
            }
            q_hit = (q_lo + q_hi) * 0.5;
            break;
        }
        q_prev_t = q_t;
        q_prev_d = q_d;
    }
    int q_bg = int(floor(background + 0.5));
    vec4 q_back = vec4(0.0);
    if (q_bg == 1) q_back = vec4(bgColor.rgb, 1.0);
    else if (q_bg == 2) q_back = vec4(mix(bgColor.rgb, bgTopColor.rgb, uv.y), 1.0);
    else if (q_bg == 3) q_back = fx_straight(fx_src(uv));
    if (q_hit < 0.0) return fx_out(q_back);
    vec3 q_p = q_ro + q_rd * q_hit;
    vec2 q_puv = vec2(q_p.x / max(q_aspect, 0.2) + 0.5, 0.5 - q_p.z);
    if (lx_inside(q_puv) < 0.5) return fx_out(q_back);
    vec4 q_src = fx_src(q_puv);
    float q_alpha = solidSurface > 0.5 ? 1.0 : max(q_src.a, 0.0);
    if (q_alpha < 0.003 && q_bg == 0) return vec4(0.0);
    float q_e = 1.5 / max(aurea.region.z, 1.0);
    float q_hl = lx_height(q_puv - vec2(q_e, 0.0));
    float q_hr = lx_height(q_puv + vec2(q_e, 0.0));
    float q_hu = lx_height(q_puv - vec2(0.0, q_e));
    float q_hd = lx_height(q_puv + vec2(0.0, q_e));
    vec3 q_nrm = normalize(vec3(-(q_hr - q_hl) / (2.0 * q_e) * 0.35, 1.0,
                                (q_hd - q_hu) / (2.0 * q_e) * 0.35));
    int q_view = int(floor(viewMode + 0.5));
    float q_h01 = clamp((q_p.y - baseOffset * 0.01)
                        / max(heightAmount * 0.01, 0.01), 0.0, 1.0);
    if (q_view == 1) return fx_out(vec4(vec3(q_h01), q_alpha));
    if (q_view == 2) return fx_out(vec4(q_nrm * 0.5 + 0.5, q_alpha));
    if (q_view == 3) {
        float q_dep = clamp(1.0 - q_hit / max(q_tmax, 0.1), 0.0, 1.0);
        return fx_out(vec4(vec3(q_dep), q_alpha));
    }
    int q_cm = int(floor(colorMode + 0.5));
    vec3 q_albedo;
    if (q_cm == 1) q_albedo = mix(rampLow.rgb, rampHigh.rgb, q_h01);
    else if (q_cm == 2) q_albedo = rampHigh.rgb * (0.25 + 0.75 * q_h01);
    else if (q_cm == 3) q_albedo = q_nrm * 0.5 + 0.5;
    else q_albedo = fx_straight(q_src).rgb;
    vec2 q_ld = fx_dir(lightAngle);
    vec3 q_l = normalize(vec3(q_ld.x * cos(lightHeight), sin(lightHeight),
                              -q_ld.y * cos(lightHeight)));
    float q_diff = max(dot(q_nrm, q_l), 0.0);
    float q_shadow = 1.0;
    if (shadowsOn > 0.5 && shadowAmount > 0.5) {
        float q_occ = 0.0;
        for (int q_i = 1; q_i <= 8; ++q_i) {
            vec3 q_sp = q_p + q_l * (float(q_i) * 0.045 * shadowSoft);
            vec2 q_suv = vec2(q_sp.x / max(q_aspect, 0.2) + 0.5,
                              0.5 - q_sp.z);
            if (lx_inside(q_suv) > 0.5) {
                float q_sh = lx_height(q_suv);
                q_occ = max(q_occ, clamp((q_sh - q_sp.y) * 6.0
                                         / shadowSoft, 0.0, 1.0));
            }
        }
        q_shadow = 1.0 - q_occ * shadowAmount * 0.01;
    }
    vec3 q_v = normalize(q_ro - q_p);
    vec3 q_hv = normalize(q_l + q_v);
    float q_spec = pow(max(dot(q_nrm, q_hv), 0.0),
                       mix(4.0, 220.0, gloss * 0.01)) * specular * 0.01;
    float q_side = mix(sideShade * 0.01, 1.0, clamp(q_nrm.y, 0.0, 1.0));
    vec3 q_col = q_albedo * q_side
        * (ambient * 0.01 + lightColor.rgb * q_diff * q_shadow
           * lightIntensity * 0.01 * lighting * 0.01)
        + q_albedo * (1.0 - lighting * 0.01) * 0.6
        + lightColor.rgb * q_spec * q_shadow;
    if (gridAmount > 0.5) {
        vec2 q_g = abs(fract(q_puv * gridLines) - 0.5);
        float q_line = 1.0 - smoothstep(0.0, gridWidth * 0.02,
                                        min(q_g.x, q_g.y));
        q_col = mix(q_col, gridColor.rgb, q_line * gridAmount * 0.01);
    }
    if (fogAmount > 0.5) {
        float q_f = 1.0 - exp(-max(q_hit - camDist * 0.55, 0.0)
                              * fogAmount * 0.012);
        q_col = mix(q_col, fogColor.rgb, clamp(q_f, 0.0, 1.0));
    }
    vec4 q_out = vec4(q_col, q_alpha);
    if (q_back.a > 0.0) {
        q_out = vec4(mix(q_back.rgb, q_col, q_alpha),
                     max(q_alpha, q_back.a));
    }
    return fx_out(q_out);
}
""")],
    160, kind="shader3d"))

# =====================================================================
# 2. Crates ASCII - character sets, random/speed, scale/spacing,
#    invert luma, tint, blend with original (vendor-documented).
# =====================================================================
GLYPHS = {
    " ": ["     "] * 7,
    ".": ["     ", "     ", "     ", "     ", "     ", "  #  ", "     "],
    ":": ["     ", "  #  ", "     ", "     ", "     ", "  #  ", "     "],
    "-": ["     ", "     ", "     ", " ### ", "     ", "     ", "     "],
    "=": ["     ", "     ", " ### ", "     ", " ### ", "     ", "     "],
    "+": ["     ", "  #  ", "  #  ", "#####", "  #  ", "  #  ", "     "],
    "*": ["     ", "# # #", " ### ", "#####", " ### ", "# # #", "     "],
    "#": [" # # ", " # # ", "#####", " # # ", "#####", " # # ", "     "],
    "%": ["##  #", "## # ", "   # ", "  #  ", " #   ", "#  ##", "#  ##"],
    "@": [" ### ", "#   #", "# ###", "# # #", "# ###", "#    ", " ### "],
    "0": [" ### ", "#  ##", "# # #", "##  #", "#   #", "#   #", " ### "],
    "1": ["  #  ", " ##  ", "# #  ", "  #  ", "  #  ", "  #  ", "#####"],
    "A": [" ### ", "#   #", "#   #", "#####", "#   #", "#   #", "#   #"],
    "M": ["#   #", "## ##", "# # #", "#   #", "#   #", "#   #", "#   #"],
    "W": ["#   #", "#   #", "#   #", "# # #", "# # #", "## ##", "#   #"],
    "/": ["    #", "   # ", "   # ", "  #  ", " #   ", " #   ", "#    "],
    "\\": ["#    ", " #   ", " #   ", "  #  ", "   # ", "   # ", "    #"],
    "|": ["  #  ", "  #  ", "  #  ", "  #  ", "  #  ", "  #  ", "  #  "],
    "b1": ["     ", "     ", "     ", "     ", "     ", "     ", "  #  "],
    "b2": ["     ", "     ", "     ", "     ", " # # ", "     ", " # # "],
    "b3": [" # # ", "     ", " # # ", "     ", " # # ", "     ", " # # "],
    "b4": ["# # #", "     ", "# # #", "     ", "# # #", "     ", "# # #"],
    "b5": ["#####", "     ", "#####", "     ", "#####", "     ", "#####"],
    "b6": ["#####", "#   #", "#####", "#   #", "#####", "#   #", "#####"],
    "tri": ["  #  ", "  #  ", " # # ", " # # ", "#   #", "#   #", "#####"],
    "cir": [" ### ", "#   #", "#   #", "#   #", "#   #", "#   #", " ### "],
    "sqr": ["#####", "#   #", "#   #", "#   #", "#   #", "#   #", "#####"],
    "dia": ["  #  ", " # # ", "#   #", "#   #", "#   #", " # # ", "  #  "],
    "cir2": ["     ", "  #  ", " # # ", " # # ", " # # ", "  #  ", "     "],
}
GLYPH_ORDER = list(GLYPHS.keys())
SETS = {
    0: [" ", ".", ":", "-", "=", "+", "*", "#", "%", "@"],
    1: [" ", "b1", "b2", "b3", "b4", "b5", "b6", "sqr"],
    2: ["0", "1"],
    3: [" ", ".", ":", "A", "M", "W", "#", "@"],
    4: [" ", ".", "-", "+", "|", "#", "sqr", "@"],
    5: [" ", ".", "cir2", "tri", "dia", "cir", "sqr", "@"],
}


def _glyph_glsl():
    lines = ["float lx_glyph(float q_idx, vec2 q_cell) {",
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
    lines.append("float lx_set_glyph(float q_set, float q_level, float q_hash) {")
    lines.append("    int q_s = int(floor(q_set + 0.5));")
    for s, keys in SETS.items():
        lines.append(f"    if (q_s == {s}) {{")
        if s == 2:
            lines.append(f"        return q_hash > 0.5 ? "
                         f"{GLYPH_ORDER.index('1')}.0 : "
                         f"{GLYPH_ORDER.index('0')}.0;")
        else:
            n = len(keys)
            lines.append(f"        int q_k = int(clamp(floor(q_level * "
                         f"{n}.0), 0.0, {n - 1}.0));")
            for k, key in enumerate(keys):
                lines.append(f"        if (q_k == {k}) return "
                             f"{GLYPH_ORDER.index(key)}.0;")
        lines.append("    }")
    lines.append(f"    return {GLYPH_ORDER.index('@')}.0;")
    lines.append("}")
    return "\n".join(lines)


PLUGINS.append(plug(
    "crates-ascii", "Crates ASCII", "ProductionCrate Stylize",
    "Turns footage into ASCII art: character sets picked by cell "
    "brightness with scale, spacing, random scramble, tint, invert "
    "luma and blend-with-original controls.",
    [
        E("charSet", "Character Set",
          ["Standard", "Block Shades", "Binary", "Letters", "Circuits",
           "Punk Shapes"], 0),
        F("cellWidth", "Character Scale (px)", 11, 4, 64),
        F("cellAspect", "Character Aspect (%)", 150, 60, 300),
        F("spacingX", "Character Margin X (%)", 8, 0, 90),
        F("spacingY", "Character Margin Y (%)", 8, 0, 90),
        F("contrast", "Contrast (%)", 118, 0, 400),
        F("brightness", "Brightness (%)", 0, -100, 100),
        F("charGamma", "Gamma", 1.0, 0.2, 3),
        B("invertLuma", "Invert Luma", False),
        E("colorMode", "Colour",
          ["Source Colour", "Tint", "Duotone", "Mono"], 0),
        C("textColor", "Text Colour", "#39FF6A"),
        C("brightColor", "Bright Text Colour", "#E8FFF0"),
        F("tintStrength", "Tint Strength (%)", 85, 0, 100),
        F("textBrightness", "Text Brightness (%)", 115, 0, 400),
        C("bgColor", "Background Colour", "#000000"),
        F("bgOpacity", "Background Opacity (%)", 100, 0, 100),
        F("randomAmount", "Random (%)", 0, 0, 100),
        F("randomSpeed", "Random Speed (per s)", 8, 0, 60),
        F("edgeChars", "Edge Characters (%)", 0, 0, 100),
        F("edgeThreshold", "Edge Threshold (%)", 18, 0, 100),
        F("boldness", "Boldness (%)", 0, 0, 100),
        F("glyphSoftness", "Glyph Softness (%)", 12, 0, 100),
        B("roundDots", "Round Dots (LED)", False),
        F("jitterAmount", "Cell Jitter (px)", 0, 0, 12),
        F("waveAmount", "Wave Amount (px)", 0, 0, 40),
        F("waveSpeed", "Wave Speed (Hz)", 0.6, 0, 8),
        F("scanlineAmount", "Scanlines (%)", 0, 0, 100),
        F("flickerAmount", "Flicker (%)", 0, 0, 100),
        P("gridOffset", "Grid Offset", [0.5, 0.5]),
        A("gridRotation", "Grid Rotation", 0),
        B("keepAlpha", "Keep Layer Alpha", True),
        F("alphaThreshold", "Alpha Threshold (%)", 4, 0, 100),
        F("prefilter", "Cell Prefilter (%)", 85, 0, 100),
        I("seed", "Random Seed", 0, 0, 9999),
    ],
    [
        preset("Default"),
        preset("Green Terminal", colorMode=1, textColor="#2BFF5E",
               bgColor="#021207", scanlineAmount=35, cellWidth=10),
        preset("Amber Monitor", colorMode=1, textColor="#FFB000",
               bgColor="#140B00", scanlineAmount=28, flickerAmount=8),
        preset("Matrix Binary", charSet=2, colorMode=1, textColor="#39FF6A",
               randomAmount=55, randomSpeed=14, cellWidth=9),
        preset("Block Shades", charSet=1, cellWidth=13, contrast=130),
        preset("Tiny Text", cellWidth=6, spacingX=2, spacingY=2,
               contrast=108),
        preset("LED Ticker", roundDots=True, cellWidth=14, colorMode=1,
               textColor="#FF4040", bgColor="#0A0000"),
        preset("Ink On Paper", colorMode=3, textColor="#141414",
               bgColor="#F4EFE2", invertLuma=True),
        preset("Corrupted", randomAmount=80, randomSpeed=22, jitterAmount=3,
               masterMix=72),
        preset("Crossword", invertLuma=True, colorMode=3,
               textColor="#0A0A0A", bgColor="#FFFFFF", contrast=170,
               tintStrength=100),
        preset("Punk Shapes", charSet=5, cellWidth=16, colorMode=2,
               textColor="#FF2E88", brightColor="#FFE74C",
               bgColor="#101018"),
        preset("Circuits", charSet=4, spacingX=0, spacingY=0, colorMode=1,
               textColor="#35E0FF", bgColor="#02141C"),
        preset("Edge Sketch", edgeChars=100, colorMode=3,
               textColor="#FFFFFF", bgColor="#000000", cellWidth=9),
        preset("Duotone Poster", colorMode=2, textColor="#1D4ED8",
               brightColor="#FDE68A", bgColor="#0B1026", cellWidth=13,
               contrast=140),
    ],
    [dict(scale=0.5, target="fxa", body=r"""
vec4 aurea_main(vec2 uv) {
    float q_r = cellWidth * 0.55 * prefilter * 0.01;
    return fx_blur_src(uv, q_r, 24);
}
"""),
     dict(inputs=["fxa"], body=_glyph_glsl() + r"""
vec4 lx_effect_main(vec2 uv) {
    vec2 q_px = fx_px(uv);
    vec2 q_origin = fx_px(gridOffset);
    vec2 q_rel = fx_rot(q_px - q_origin, -gridRotation);
    float q_t = aurea.time.x;
    q_rel.y += sin(q_rel.x * 0.02 + q_t * waveSpeed * 6.2831853)
             * waveAmount;
    vec2 q_cell_size = vec2(max(cellWidth, 2.0),
                            max(cellWidth, 2.0) * cellAspect * 0.01);
    vec2 q_cell_id = floor(q_rel / q_cell_size);
    vec2 q_cell_uv = fract(q_rel / q_cell_size);
    float q_hash = fx_hash(q_cell_id + vec2(seed, seed * 1.7));
    if (jitterAmount > 0.01) {
        q_cell_uv += (fx_hash2(q_cell_id + seed) - 0.5)
                   * jitterAmount / q_cell_size;
    }
    vec2 q_center_rel = (q_cell_id + 0.5) * q_cell_size;
    vec2 q_center_px = fx_rot(q_center_rel, gridRotation) + q_origin;
    vec2 q_center_uv = fx_uv(q_center_px);
    vec4 q_avg = textureLod(fxa, q_center_uv, 0.0);
    vec4 q_src = fx_src(q_center_uv);
    vec4 q_cell_col = mix(q_src, q_avg, prefilter * 0.01);
    vec4 q_st = fx_straight(q_cell_col);
    float q_luma = fx_luma(q_st.rgb);
    q_luma = clamp((q_luma - 0.5) * contrast * 0.01 + 0.5
                   + brightness * 0.01, 0.0, 1.0);
    q_luma = pow(q_luma, charGamma);
    if (invertLuma > 0.5) q_luma = 1.0 - q_luma;
    float q_level = q_luma;
    float q_frame = floor(q_t * max(randomSpeed, 0.01));
    float q_rhash = fx_hash(q_cell_id + vec2(seed + q_frame * 7.13,
                                             q_frame * 3.71));
    if (randomAmount > 0.5 && q_rhash < randomAmount * 0.01) {
        q_level = fx_hash(q_cell_id * 1.37 + vec2(q_frame, seed));
    }
    float q_glyph = lx_set_glyph(charSet, q_level, q_rhash);
    if (edgeChars > 0.5) {
        vec2 q_o = fx_uv(vec2(cellWidth));
        float q_gx = fx_luma(fx_straight(fx_src(q_center_uv
                     + vec2(q_o.x, 0.0))).rgb)
                   - fx_luma(fx_straight(fx_src(q_center_uv
                     - vec2(q_o.x, 0.0))).rgb);
        float q_gy = fx_luma(fx_straight(fx_src(q_center_uv
                     + vec2(0.0, q_o.y))).rgb)
                   - fx_luma(fx_straight(fx_src(q_center_uv
                     - vec2(0.0, q_o.y))).rgb);
        float q_mag = length(vec2(q_gx, q_gy));
        if (q_mag > edgeThreshold * 0.01
            && q_hash < edgeChars * 0.01) {
            float q_ang = atan(q_gy, q_gx);
            float q_sector = mod(floor((q_ang + 3.14159265)
                                       / 0.78539816 + 0.5), 4.0);
            q_glyph = q_sector < 0.5 ? 17.0
                    : (q_sector < 1.5 ? 15.0
                    : (q_sector < 2.5 ? 16.0 : 3.0));
        }
    }
    vec2 q_margin = vec2(spacingX, spacingY) * 0.005;
    vec2 q_guv = (q_cell_uv - q_margin)
               / max(vec2(1.0) - q_margin * 2.0, vec2(0.05));
    float q_ink = 0.0;
    if (q_guv.x >= 0.0 && q_guv.x <= 1.0
        && q_guv.y >= 0.0 && q_guv.y <= 1.0) {
        if (roundDots > 0.5) {
            vec2 q_dot = fract(q_guv * vec2(5.0, 7.0)) - 0.5;
            float q_on = lx_glyph(q_glyph, q_guv);
            float q_r = 0.42 + boldness * 0.002;
            q_ink = q_on * smoothstep(q_r, q_r - 0.18
                    - glyphSoftness * 0.003, length(q_dot));
        } else {
            q_ink = lx_glyph(q_glyph, q_guv);
            if (boldness > 0.5) {
                vec2 q_b = vec2(boldness * 0.0009, boldness * 0.00065);
                q_ink = max(q_ink, lx_glyph(q_glyph, q_guv + q_b));
                q_ink = max(q_ink, lx_glyph(q_glyph, q_guv - q_b));
            }
            if (glyphSoftness > 0.5) {
                vec2 q_s = vec2(glyphSoftness * 0.0011,
                                glyphSoftness * 0.0008);
                float q_avg_ink = (lx_glyph(q_glyph, q_guv + q_s)
                    + lx_glyph(q_glyph, q_guv - q_s)
                    + lx_glyph(q_glyph, q_guv + vec2(q_s.x, -q_s.y))
                    + lx_glyph(q_glyph, q_guv + vec2(-q_s.x, q_s.y)))
                    * 0.25;
                q_ink = mix(q_ink, q_avg_ink, glyphSoftness * 0.01);
            }
        }
    }
    int q_cm = int(floor(colorMode + 0.5));
    vec3 q_text;
    if (q_cm == 1) q_text = mix(q_st.rgb, textColor.rgb,
                                tintStrength * 0.01);
    else if (q_cm == 2) q_text = mix(textColor.rgb, brightColor.rgb,
                                     q_luma);
    else if (q_cm == 3) q_text = textColor.rgb;
    else q_text = q_st.rgb * (0.35 + 0.9 * q_luma);
    q_text *= textBrightness * 0.01;
    float q_flick = 1.0 + flickerAmount * 0.01
        * lx_tnoise(q_t * 24.0, seed + 4.0) * 0.5;
    vec3 q_col = mix(bgColor.rgb, q_text * q_flick, q_ink);
    if (scanlineAmount > 0.5) {
        float q_scan = 0.5 + 0.5 * sin(q_px.y * 3.14159265);
        q_col *= 1.0 - scanlineAmount * 0.01 * q_scan * 0.55;
    }
    float q_alpha = bgOpacity * 0.01;
    if (keepAlpha > 0.5) {
        float q_a = fx_src(uv).a;
        q_alpha *= smoothstep(alphaThreshold * 0.01,
                              alphaThreshold * 0.01 + 0.08, q_a);
    }
    return fx_out(vec4(q_col, clamp(q_alpha, 0.0, 1.0)));
}
""")],
    32))

# =====================================================================
# 3. Crates Aurora (shader3d) - animated aurora curtains, 3D camera.
# =====================================================================
PLUGINS.append(plug(
    "crates-aurora", "Crates Aurora", "ProductionCrate Generate",
    "Animated volumetric aurora curtains with folds, travelling rays, "
    "a sharp lower edge and colour ramp, over a starry sky or added "
    "over your footage.",
    [
        E("composite", "Composite",
          ["Over Layer (additive)", "Full Sky", "Transparent"], 1),
        F("intensity", "Intensity (%)", 110, 0, 400),
        I("bands", "Curtains", 3, 1, 5),
        F("baseHeight", "Curtain Base Height", 0.9, -1, 4),
        F("curtainHeight", "Curtain Height", 1.9, 0.2, 5),
        F("distanceAway", "Distance", 4.2, 0.5, 20),
        F("bandSpacing", "Curtain Spacing", 1.5, 0, 6),
        F("curtainWidth", "Curtain Thickness", 0.28, 0.02, 2),
        F("meander", "Meander", 2.1, 0, 6),
        F("folds", "Folds", 1.0, 0, 4),
        F("frequency", "Meander Frequency", 1.0, 0.1, 4),
        F("rayAmount", "Vertical Rays (%)", 72, 0, 100),
        F("rayDensity", "Ray Density", 7, 0.5, 30),
        F("raySpeed", "Ray Speed", 1.0, -4, 4),
        F("pulse", "Pulsing (%)", 42, 0, 100),
        F("pulseRate", "Pulse Speed", 1.2, 0, 6),
        F("topFalloff", "Top Falloff", 2.1, 0.2, 6),
        F("bottomSoft", "Lower Edge Softness", 5, 0, 40),
        F("speed", "Animation Speed (%)", 100, 0, 400),
        A("evolution", "Evolution", 0),
        I("seed", "Random Seed", 0, 0, 9999),
        C("lowColor", "Lower Colour", "#2BFF88"),
        C("midColor", "Middle Colour", "#21E0A0"),
        C("topColor", "Upper Colour", "#9A40FF"),
        C("fringeColor", "Lower Fringe Colour", "#FF3D8B"),
        F("fringe", "Lower Fringe (%)", 45, 0, 100),
        F("haze", "Distance Haze", 0.5, 0, 4),
        F("maxDistance", "Max Distance", 60, 5, 200),
        F("horizonFade", "Horizon Fade (%)", 6, 0, 60),
        C("skyTop", "Sky Top Colour", "#02040C"),
        C("skyHorizon", "Sky Horizon Colour", "#0A1A2C"),
        C("groundColor", "Ground Colour", "#010203"),
        F("starDensity", "Stars (%)", 60, 0, 100),
        F("starBright", "Star Brightness (%)", 100, 0, 400),
        F("nebula", "Nebula (%)", 18, 0, 100),
        F("skyKeyOn", "Only Over Bright Sky (%)", 0, 0, 100),
        F("skyKey", "Sky Key Luma (%)", 20, 0, 100),
        A("camYaw", "Camera Yaw", 0),
        A("camPitch", "Camera Pitch", -16),
        F("camFov", "Field Of View (deg)", 62, 15, 140),
        F("camOrbit", "Orbit Speed (deg/s)", 0, -60, 60),
        P("camTarget", "Look Offset", [0.5, 0.5]),
        E("quality", "Quality", QUALITY, 1),
    ],
    [
        preset("Default"),
        preset("Green Veil", bands=1, intensity=85, rayAmount=45,
               topColor="#1E7A5A", fringe=15),
        preset("Corona Overhead", camPitch=-52, bands=4, meander=3.2,
               intensity=150),
        preset("Red Storm", lowColor="#FF5A3D", midColor="#FF2E63",
               topColor="#7A1FA2", fringeColor="#FFD166", intensity=160,
               pulse=75),
        preset("Fast Dancing", speed=260, raySpeed=2.6, pulseRate=3.2,
               folds=1.8),
        preset("Faint Distant", intensity=38, distanceAway=9,
               starDensity=90, haze=1.4),
        preset("Over Footage", composite=0, intensity=95, skyKeyOn=55),
        preset("Pastel Dream", lowColor="#8CF5C8", midColor="#7AD7F0",
               topColor="#C4A7FF", fringeColor="#FFB3D9", intensity=80),
        preset("Arctic Night", skyTop="#000208", starDensity=95,
               starBright=160, bands=2, intensity=120),
        preset("Purple Crown", lowColor="#37F2A2", midColor="#4D7CFE",
               topColor="#B04DFF", fringe=70),
        preset("Thin Ribbons", curtainWidth=0.1, bands=5, rayAmount=90,
               rayDensity=12),
        preset("Wide Curtain Wall", curtainWidth=0.8, bands=2,
               curtainHeight=2.8, intensity=90),
        preset("Slow Breathing", speed=32, pulse=85, pulseRate=0.5,
               intensity=100),
        preset("Transparent Overlay", composite=2, intensity=130),
    ],
    [dict(scale=0.5, target="fxa", body=r"""
float lx_au_time() {
    return aurea.time.x * speed * 0.01 + evolution / 6.2831853;
}
float lx_au_density(vec3 q_p, out float q_h) {
    float q_y0 = baseHeight;
    float q_y1 = baseHeight + curtainHeight;
    q_h = (q_p.y - q_y0) / max(q_y1 - q_y0, 1e-3);
    if (q_h < 0.0 || q_h > 1.0) return 0.0;
    float q_t = lx_au_time();
    float q_sum = 0.0;
    int q_nb = int(clamp(float(bands), 1.0, 5.0));
    for (int q_i = 0; q_i < 5; ++q_i) {
        if (q_i >= q_nb) break;
        float q_fi = float(q_i);
        float q_x = q_p.x * frequency * 0.25;
        float q_zc = distanceAway + q_fi * bandSpacing
            + meander * (lx_fbm3(vec3(q_x + q_fi * 7.3, q_t * 0.13,
                                      q_fi * 3.1 + float(seed)),
                                 3, 0.5, 2.0) - 0.5) * 2.0
            + folds * 0.22 * (lx_noise3(vec3(q_x * 6.0 + q_t * 0.55,
                                             q_p.y * 0.4,
                                             q_fi * 5.7 + float(seed)))
                              - 0.5) * 2.0;
        float q_w = curtainWidth
            * (0.6 + 0.7 * lx_noise3(vec3(q_x * 2.0, q_t * 0.18,
                                          q_fi + 9.0 + float(seed))));
        float q_d = (q_p.z - q_zc) / max(q_w, 1e-3);
        float q_sheet = exp(-q_d * q_d);
        if (q_sheet < 0.003) continue;
        float q_r = lx_noise3(vec3(q_p.x * rayDensity
                                   + q_t * raySpeed * 0.35,
                                   q_fi * 13.0,
                                   q_t * 0.2 + float(seed)));
        float q_rays = mix(1.0, pow(q_r, 2.4) * 2.3, rayAmount * 0.01);
        float q_wave = 0.62 + 0.38 * sin(q_x * 3.0 - q_t * pulseRate
                                         + q_fi * 2.0);
        q_sum += q_sheet * q_rays * mix(1.0, q_wave, pulse * 0.01)
               * (1.0 - q_fi * 0.13);
    }
    float q_prof = smoothstep(0.0, 0.03 + bottomSoft * 0.0022, q_h)
                 * exp(-q_h * topFalloff);
    return q_sum * q_prof;
}
vec3 lx_au_color(float q_h) {
    vec3 q_c = q_h < 0.45
        ? mix(lowColor.rgb, midColor.rgb, smoothstep(0.0, 0.45, q_h))
        : mix(midColor.rgb, topColor.rgb, smoothstep(0.45, 1.0, q_h));
    q_c = mix(q_c, fringeColor.rgb,
              fringe * 0.01 * smoothstep(0.07, 0.0, q_h));
    return q_c;
}
vec4 aurea_main(vec2 uv) {
    float q_aspect = aurea.region.z / max(aurea.region.w, 1.0);
    vec2 q_n = vec2((uv.x - 0.5) * q_aspect, 0.5 - uv.y);
    float q_tf = tan(radians(clamp(camFov, 5.0, 170.0)) * 0.5);
    float q_yaw = camYaw + radians(camOrbit) * aurea.time.x;
    vec3 q_ro = vec3(camTarget.x - 0.5, 0.5 - camTarget.y, 0.0) * 0.8;
    vec3 q_rd = normalize(lx_roty(lx_rotx(
        normalize(vec3(q_n.x * 2.0 * q_tf, q_n.y * 2.0 * q_tf, 1.0)),
        camPitch), q_yaw));
    int q_comp = int(floor(composite + 0.5));
    vec3 q_sky = vec3(0.0);
    if (q_comp == 1) {
        float q_e = clamp(q_rd.y, 0.0, 1.0);
        q_sky = mix(skyHorizon.rgb, skyTop.rgb, pow(q_e, 0.55));
        if (q_rd.y > 0.0) {
            q_sky += lx_stars(q_rd, starDensity * 0.01,
                              starBright * 0.01, float(seed))
                   * smoothstep(0.0, 0.16, q_rd.y);
            float q_neb = lx_fbm3(q_rd * 2.6 + float(seed), 4, 0.55, 2.1);
            q_sky += mix(vec3(0.05, 0.02, 0.10), vec3(0.02, 0.07, 0.13),
                         q_neb) * q_neb * nebula * 0.01;
        } else {
            q_sky = groundColor.rgb;
        }
    }
    vec3 q_acc = vec3(0.0);
    if (q_rd.z > 0.02 || q_rd.y > 0.02) {
        float q_y0 = baseHeight;
        float q_y1 = baseHeight + curtainHeight;
        float q_t0 = 0.0;
        float q_t1 = maxDistance;
        if (abs(q_rd.y) > 1e-4) {
            float q_ta = (q_y0 - q_ro.y) / q_rd.y;
            float q_tb = (q_y1 - q_ro.y) / q_rd.y;
            q_t0 = max(min(q_ta, q_tb), 0.0);
            q_t1 = min(max(q_ta, q_tb), maxDistance);
        }
        if (q_t1 > q_t0) {
            int q_steps = lx_taps(quality);
            float q_dt = (q_t1 - q_t0) / float(q_steps);
            float q_jit = fx_hash(fx_px(uv) + fract(aurea.time.x) * 17.0);
            for (int q_i = 0; q_i < 64; ++q_i) {
                if (q_i >= q_steps) break;
                float q_t = q_t0 + (float(q_i) + q_jit) * q_dt;
                vec3 q_p = q_ro + q_rd * q_t;
                float q_h;
                float q_d = lx_au_density(q_p, q_h);
                if (q_d > 0.0) {
                    q_acc += lx_au_color(q_h) * q_d * q_dt
                           * exp(-q_t * haze * 0.045);
                }
            }
        }
    }
    q_acc *= intensity * 0.01 * 0.62;
    q_acc *= smoothstep(-0.02, horizonFade * 0.01 + 0.02, q_rd.y + 0.35);
    if (q_comp == 1) return vec4(q_sky + q_acc, 1.0);
    float q_a = clamp(max(q_acc.r, max(q_acc.g, q_acc.b)), 0.0, 1.0);
    return vec4(q_acc, q_a);
}
"""),
     dict(scale=0.25, target="fxb", inputs=["fxa"], body=r"""
vec4 aurea_main(vec2 uv) {
    return fx_blur_tex(fxa, uv, 26.0, 24);
}
"""),
     dict(inputs=["fxa", "fxb"], body=r"""
vec4 lx_effect_main(vec2 uv) {
    vec4 q_a = textureLod(fxa, uv, 0.0);
    vec4 q_glow = textureLod(fxb, uv, 0.0);
    q_a.rgb += q_glow.rgb * 0.35;
    int q_comp = int(floor(composite + 0.5));
    if (q_comp == 1) return vec4(q_a.rgb, 1.0);
    if (q_comp == 2) {
        float q_a2 = clamp(max(q_a.r, max(q_a.g, q_a.b)), 0.0, 1.0);
        return vec4(q_a.rgb, q_a2);
    }
    vec4 q_src = fx_src(uv);
    float q_key = mix(1.0, smoothstep(skyKey * 0.01 - 0.1,
                                      skyKey * 0.01 + 0.1,
                                      fx_luma(q_src.rgb)),
                      skyKeyOn * 0.01);
    return vec4(q_src.rgb + q_a.rgb * q_key * q_src.a, q_src.a);
}
""")],
    64, kind="shader3d"))

# =====================================================================
# 4. Crates Black Hole (shader3d) - bent-ray lensing, volumetric disc,
#    volumetric fog noise (scale/octaves/roughness/lacunarity).
# =====================================================================
PLUGINS.append(plug(
    "crates-black-hole", "Crates Black Hole", "ProductionCrate Generate",
    "A 3D black hole: rays bend around the shadow and photon ring "
    "through a volumetric accretion disc with Doppler beaming, "
    "redshift and fog, over stars or your footage.",
    [
        F("holeSize", "Mass / Size", 1.0, 0.2, 3),
        P("holePos", "Position", [0.5, 0.5]),
        F("lensing", "Lensing (%)", 100, 0, 300),
        B("showDisc", "Accretion Disc", True),
        F("discInner", "Disc Inner Radius", 2.6, 1.2, 8),
        F("discOuter", "Disc Outer Radius", 8.5, 2, 20),
        F("discThickness", "Disc Thickness (%)", 3.2, 0.2, 30),
        F("discDensity", "Disc Density (%)", 100, 0, 400),
        F("discOpacity", "Disc Opacity (%)", 62, 0, 100),
        F("discBrightness", "Disc Brightness (%)", 72, 0, 400),
        A("discTilt", "Disc Tilt", 0),
        A("discRoll", "Disc Roll", -7),
        F("turbulence", "Turbulence (%)", 80, 0, 200),
        F("ringDetail", "Ring Detail", 7.0, 0, 24),
        F("swirlDetail", "Swirl Detail", 2.5, 0, 10),
        F("rotSpeed", "Rotation Speed (%)", 100, -300, 300),
        B("spinDir", "Reverse Spin", False),
        A("evolution", "Evolution", 0),
        I("seed", "Random Seed", 0, 0, 9999),
        F("doppler", "Doppler Beaming (%)", 70, 0, 200),
        F("redshift", "Gravitational Redshift (%)", 80, 0, 200),
        F("tempProfile", "Temperature Profile", 1.4, 0, 4),
        C("innerColor", "Hot Colour", "#FFF4E6"),
        C("midColor", "Warm Colour", "#FFB347"),
        C("outerColor", "Cool Colour", "#B5300B"),
        F("fogAmount", "Volumetric Fog (%)", 26, 0, 200),
        F("fogScale", "Fog Scale", 1.0, 0.1, 6),
        I("fogOctaves", "Fog Octaves", 4, 1, 6),
        F("fogRoughness", "Fog Roughness (%)", 55, 5, 95),
        F("fogLacunarity", "Fog Lacunarity", 2.1, 1.2, 3.5),
        C("fogColor", "Fog Colour", "#8A5A33"),
        E("background", "Background",
          ["Stars", "Transparent", "Over Layer", "Solid Colour"], 0),
        C("bgColor", "Background Colour", "#02030A"),
        F("starDensity", "Stars (%)", 50, 0, 100),
        F("starBright", "Star Brightness (%)", 100, 0, 400),
        F("nebula", "Nebula (%)", 30, 0, 100),
        A("camYaw", "Camera Yaw", 0),
        A("camPitch", "Camera Pitch", 13),
        F("camDist", "Camera Distance", 17, 4, 60),
        F("camFov", "Field Of View (deg)", 40, 12, 110),
        F("camOrbit", "Orbit Speed (deg/s)", 0, -45, 45),
        P("camTarget", "Look Offset", [0.5, 0.5]),
        E("quality", "Quality", QUALITY, 1),
    ],
    [
        preset("Default"),
        preset("Face On", camPitch=68, discRoll=0),
        preset("Edge On", camPitch=2, discThickness=1.4, discBrightness=95),
        preset("Lens Only", showDisc=False, background=2),
        preset("Blue Hot", innerColor="#FFFFFF", midColor="#7AD7FF",
               outerColor="#1D4ED8", fogColor="#33507A"),
        preset("Thick Stormy Disc", discThickness=9, turbulence=150,
               discDensity=150, fogAmount=55),
        preset("Close Approach", camDist=8.5, camFov=52, holeSize=1.25),
        preset("Distant Giant", camDist=34, holeSize=1.6, discOuter=11),
        preset("Over Footage", background=2, discBrightness=80),
        preset("Transparent", background=1),
        preset("Photon Ring Study", discDensity=35, discOpacity=30,
               lensing=150, doppler=25),
        preset("Relativistic Jet Glow", doppler=160, redshift=130,
               discBrightness=120, bloomAmount=45, bloomRadius=60),
        preset("Quiet Embers", discBrightness=38, turbulence=35,
               rotSpeed=35, starDensity=80),
        preset("Violet Singularity", innerColor="#FFF0FF",
               midColor="#C77DFF", outerColor="#3B0764",
               fogColor="#4C1D95", nebula=65),
    ],
    [dict(scale=0.5, target="fxa", body=r"""
vec4 aurea_main(vec2 uv) {
    float q_aspect = aurea.region.z / max(aurea.region.w, 1.0);
    vec2 q_n = vec2((uv.x - holePos.x) * q_aspect, holePos.y - uv.y);
    float q_tf = tan(radians(clamp(camFov, 5.0, 170.0)) * 0.5);
    float q_yaw = camYaw + radians(camOrbit) * aurea.time.x;
    vec3 q_ro = lx_roty(lx_rotx(vec3(0.0, 0.0, -max(camDist, 1.0)),
                                -camPitch), q_yaw);
    vec3 q_rd = normalize(lx_roty(lx_rotx(
        normalize(vec3(q_n.x * 2.0 * q_tf, q_n.y * 2.0 * q_tf, 1.0)),
        -camPitch), q_yaw));
    q_ro += vec3(camTarget.x - 0.5, 0.5 - camTarget.y, 0.0);
    float q_rs = holeSize;
    float q_time = aurea.time.x * rotSpeed * 0.01
                 + evolution / 6.2831853;
    if (spinDir > 0.5) q_time = -q_time;
    int q_steps = lx_taps(quality);
    vec3 q_p = q_ro;
    vec3 q_v = q_rd;
    vec3 q_acc = vec3(0.0);
    float q_trans = 1.0;
    bool q_captured = false;
    float q_travel = 0.0;
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_steps) break;
        float q_r = length(q_p);
        if (q_r < q_rs * 1.02) { q_captured = true; break; }
        if (q_r > camDist * 2.6 && q_travel > camDist) break;
        float q_dt = clamp(q_r * 0.16, 0.045, 1.15)
                   * (64.0 / float(q_steps));
        // Schwarzschild-like photon acceleration ~ 1.5 h^2 / r^5 toward
        // the centre, h = angular momentum of the ray.
        vec3 q_hvec = cross(q_p, q_v);
        float q_h2 = dot(q_hvec, q_hvec);
        vec3 q_accel = -1.5 * q_h2 * q_p / pow(max(q_r, 0.05), 5.0)
                     * lensing * 0.01;
        q_v = normalize(q_v + q_accel * q_dt * q_rs);
        q_p += q_v * q_dt;
        q_travel += q_dt;
        if (showDisc > 0.5 && q_trans > 0.01) {
            vec3 q_dp = lx_rotz(lx_rotx(q_p, discTilt), discRoll);
            float q_cyl = length(q_dp.xz);
            float q_thick = discThickness * 0.01
                          * (0.35 + q_cyl * 0.16);
            if (q_cyl > discInner * q_rs && q_cyl < discOuter * q_rs
                && abs(q_dp.y) < q_thick * 3.0) {
                float q_vert = exp(-pow(q_dp.y / max(q_thick, 0.01), 2.0));
                float q_ang = atan(q_dp.z, q_dp.x);
                float q_orbit = q_time * 2.4
                    / pow(max(q_cyl / q_rs, 0.4), 1.5);
                float q_swirl = q_ang + q_orbit
                    + swirlDetail * 0.35 / max(q_cyl, 0.3);
                vec3 q_noise_p = vec3(cos(q_swirl) * q_cyl * 0.55,
                                      sin(q_swirl) * q_cyl * 0.55,
                                      q_dp.y * 2.0 + float(seed));
                float q_turb = lx_fbm3(q_noise_p * (0.7 + ringDetail * 0.09),
                                       4, 0.55, 2.1);
                float q_rings = 0.72 + 0.28 * sin(q_cyl * ringDetail
                    - q_turb * turbulence * 0.09);
                float q_edge = smoothstep(discInner * q_rs,
                                          discInner * q_rs * 1.35, q_cyl)
                    * smoothstep(discOuter * q_rs,
                                 discOuter * q_rs * 0.72, q_cyl);
                float q_dens = q_vert * q_edge * q_rings
                    * mix(1.0, q_turb * 1.9, turbulence * 0.005)
                    * discDensity * 0.01;
                float q_temp = pow(discInner * q_rs
                                   / max(q_cyl, 0.05), tempProfile);
                vec3 q_dcol = q_temp > 0.55
                    ? mix(midColor.rgb, innerColor.rgb,
                          smoothstep(0.55, 1.15, q_temp))
                    : mix(outerColor.rgb, midColor.rgb,
                          smoothstep(0.05, 0.55, q_temp));
                vec3 q_orb_dir = normalize(vec3(-sin(q_ang), 0.0,
                                                cos(q_ang)));
                q_orb_dir = lx_rotz(lx_rotx(q_orb_dir, -discTilt),
                                    -discRoll);
                float q_beta = clamp(0.55 * sqrt(q_rs
                                     / max(q_cyl, 0.1)), 0.0, 0.8);
                float q_dop = 1.0 + dot(q_orb_dir, -q_v) * q_beta
                            * doppler * 0.01;
                float q_red = sqrt(max(1.0 - q_rs
                                       / max(q_cyl, q_rs * 1.05), 0.02));
                q_dcol = mix(q_dcol, q_dcol * vec3(1.25, 0.62, 0.38),
                             (1.0 - q_red) * redshift * 0.01);
                float q_emit = q_dens * q_dt * discBrightness * 0.01
                             * pow(max(q_dop, 0.05), 3.0)
                             * mix(1.0, q_red, redshift * 0.01);
                float q_alpha_step = clamp(q_dens * q_dt
                                           * discOpacity * 0.045,
                                           0.0, 0.85);
                q_acc += q_trans * q_dcol * q_emit;
                q_trans *= 1.0 - q_alpha_step;
            }
        }
        if (fogAmount > 0.5 && q_trans > 0.01) {
            float q_fog = lx_fbm3(q_p * fogScale * 0.22
                                  + vec3(0.0, 0.0, float(seed)),
                                  int(clamp(float(fogOctaves), 1.0, 6.0)),
                                  fogRoughness * 0.01, fogLacunarity);
            float q_fall = exp(-length(q_p) * 0.055);
            q_acc += q_trans * fogColor.rgb * pow(q_fog, 2.6)
                   * fogAmount * 0.01 * q_dt * 0.10 * q_fall;
        }
    }
    int q_bg = int(floor(background + 0.5));
    vec3 q_back = vec3(0.0);
    float q_back_a = 0.0;
    if (!q_captured) {
        if (q_bg == 0) {
            q_back = lx_stars(normalize(q_v), starDensity * 0.01,
                              starBright * 0.01, float(seed));
            float q_neb = lx_fbm3(normalize(q_v) * 2.4 + float(seed),
                                  4, 0.55, 2.1);
            q_back += mix(vec3(0.04, 0.02, 0.09), vec3(0.02, 0.05, 0.11),
                          q_neb) * q_neb * nebula * 0.01;
            q_back_a = 1.0;
        } else if (q_bg == 3) {
            q_back = bgColor.rgb;
            q_back_a = 1.0;
        } else if (q_bg == 2) {
            vec2 q_suv = uv + (q_v.xy - q_rd.xy) * 0.22;
            vec4 q_src = fx_src(clamp(q_suv, vec2(0.0), vec2(1.0)));
            q_back = q_src.rgb;
            q_back_a = q_src.a;
        }
    } else if (q_bg == 0 || q_bg == 3) {
        q_back_a = 1.0;
    }
    vec3 q_col = q_acc + q_back * q_trans;
    float q_a = clamp(q_back_a * q_trans
                      + max(q_acc.r, max(q_acc.g, q_acc.b)), 0.0, 1.0);
    if (q_bg == 2 && !q_captured) q_a = max(q_a, q_back_a);
    if (q_captured && q_bg == 2) q_a = 1.0;
    return vec4(q_col, q_a);
}
"""),
     dict(scale=0.25, target="fxb", inputs=["fxa"], body=r"""
vec4 aurea_main(vec2 uv) {
    return fx_blur_tex(fxa, uv, 30.0, 24);
}
"""),
     dict(inputs=["fxa", "fxb"], body=r"""
vec4 lx_effect_main(vec2 uv) {
    vec4 q_a = textureLod(fxa, uv, 0.0);
    vec4 q_glow = textureLod(fxb, uv, 0.0);
    q_a.rgb += q_glow.rgb * 0.30;
    return q_a;
}
""")],
    96, kind="shader3d"))

# =====================================================================
# 5. Crates Camera Shake - X/Y intensity, rotation, speed, scale,
#    anchor, noise layers, repeat edges, gamma motion blur.
# =====================================================================
PLUGINS.append(plug(
    "crates-camera-shake", "Crates Camera Shake",
    "ProductionCrate Distort",
    "Procedural camera shake with separate X/Y, rotation and scale "
    "noise, anchor point, repeat edges and gamma-corrected sub-frame "
    "motion blur.",
    [
        F("amount", "Amount (%)", 100, 0, 400),
        F("xIntensity", "X Intensity (px)", 16, 0, 300),
        F("yIntensity", "Y Intensity (px)", 13, 0, 300),
        F("rotationAmt", "Rotation (deg)", 0.7, 0, 30),
        F("scaleAmt", "Scale (%)", 1.4, 0, 40),
        P("anchor", "Anchor Point", [0.5, 0.5]),
        F("speed", "Speed (Hz)", 2.4, 0, 30),
        F("freqX", "Frequency X (%)", 100, 10, 400),
        F("freqY", "Frequency Y (%)", 100, 10, 400),
        F("freqRot", "Frequency Rotation (%)", 80, 10, 400),
        I("noiseLayers", "Noise Layers", 3, 1, 6),
        F("roughness", "Noise Roughness (%)", 48, 0, 95),
        F("lacunarity", "Noise Lacunarity", 2.0, 1.2, 3.5),
        F("driftX", "Drift X (px/s)", 0, -200, 200),
        F("driftY", "Drift Y (px/s)", 0, -200, 200),
        F("bounceAmt", "Bounce (%)", 0, 0, 200),
        F("bounceFreq", "Bounce Frequency (Hz)", 1.6, 0, 12),
        F("springAmt", "Spring (%)", 0, 0, 200),
        F("stutter", "Stutter (fps, 0 = off)", 0, 0, 60),
        B("repeatEdges", "Repeat Edge Pixels", True),
        E("edgeMode", "Edges When Not Repeated", EDGE, 1),
        F("autoScale", "Auto Scale To Hide Edges (%)", 4, 0, 60),
        B("motionBlur", "Motion Blur", True),
        F("shutterAngle", "Shutter Angle (deg)", 180, 0, 720),
        F("shutterPhase", "Shutter Phase (deg)", -90, -360, 360),
        I("blurSamples", "Motion Blur Samples", 16, 1, 32),
        F("blurGamma", "Motion Blur Gamma", 2.2, 0.4, 4),
        F("chromaBlur", "Blur Chromatic Fringe (%)", 0, 0, 100),
        F("rampIn", "Ramp In (s)", 0, 0, 10),
        F("rampOutStart", "Ramp Out Start (s, 0 = off)", 0, 0, 120),
        F("rampOut", "Ramp Out (s)", 0.5, 0.01, 10),
        F("timeOffset", "Time Offset (s)", 0, -60, 60),
        F("impactAmt", "Impact Kick (%)", 0, 0, 400),
        F("impactTime", "Impact Time (s)", 0, 0, 60),
        I("seed", "Random Seed", 0, 0, 9999),
    ],
    [
        preset("Default"),
        preset("Handheld", xIntensity=11, yIntensity=9, speed=1.7,
               rotationAmt=0.45),
        preset("Subtle Breathing", amount=32, speed=0.7, xIntensity=8,
               yIntensity=11, scaleAmt=0.8),
        preset("Earthquake", amount=320, speed=7.5, xIntensity=34,
               yIntensity=30, rotationAmt=2.4, noiseLayers=4),
        preset("Explosion Impact", impactAmt=260, impactTime=0.4,
               amount=55, shutterAngle=270),
        preset("Car Ride", yIntensity=22, xIntensity=6, bounceAmt=55,
               bounceFreq=2.6, speed=3.4),
        preset("Boat Sway", rotationAmt=2.8, speed=0.55, bounceAmt=70,
               bounceFreq=0.5, xIntensity=5, yIntensity=8),
        preset("Running", bounceAmt=120, bounceFreq=2.9, yIntensity=20,
               xIntensity=12, speed=4.2),
        preset("Vibrate", amount=70, speed=16, xIntensity=7, yIntensity=7,
               noiseLayers=2, shutterAngle=90),
        preset("Dizzy", rotationAmt=4.5, speed=0.9, scaleAmt=5,
               springAmt=60),
        preset("Stutter Steps", stutter=8, motionBlur=False, amount=130),
        preset("Springy Cartoon", springAmt=150, speed=2.2,
               rotationAmt=1.6, scaleAmt=3.5),
        preset("Trippy Drift", driftX=26, driftY=-14, rotationAmt=1.8,
               scaleAmt=4, chromaBlur=45),
        preset("No Blur Jitter", motionBlur=False, amount=150, speed=9,
               noiseLayers=4),
    ],
    [dict(body=r"""
vec3 lx_shake_at(float q_t) {
    float q_env = amount * 0.01;
    if (rampIn > 0.01) q_env *= smoothstep(0.0, rampIn, q_t);
    if (rampOutStart > 0.01) {
        q_env *= 1.0 - smoothstep(rampOutStart,
                                  rampOutStart + rampOut, q_t);
    }
    int q_oct = int(clamp(float(noiseLayers), 1.0, 6.0));
    float q_rough = roughness * 0.01;
    float q_nx = lx_tfbm(q_t * speed * freqX * 0.01, float(seed),
                         q_oct, q_rough, lacunarity);
    float q_ny = lx_tfbm(q_t * speed * freqY * 0.01, float(seed) + 31.0,
                         q_oct, q_rough, lacunarity);
    float q_nr = lx_tfbm(q_t * speed * freqRot * 0.01, float(seed) + 57.0,
                         q_oct, q_rough, lacunarity);
    float q_ns = lx_tfbm(q_t * speed * 0.7, float(seed) + 83.0,
                         q_oct, q_rough, lacunarity);
    vec2 q_off = vec2(q_nx * xIntensity, q_ny * yIntensity);
    q_off += vec2(driftX, driftY) * q_t * 0.12;
    q_off.y += abs(sin(q_t * bounceFreq * 3.14159265))
             * bounceAmt * 0.09;
    q_off += vec2(sin(q_t * speed * 4.4), cos(q_t * speed * 3.7))
           * springAmt * 0.05;
    if (impactAmt > 0.5) {
        float q_dt = q_t - impactTime;
        if (q_dt > 0.0) {
            float q_decay = exp(-q_dt * 3.2) * impactAmt * 0.01;
            q_off += vec2(sin(q_dt * 39.0), cos(q_dt * 33.0))
                   * q_decay * 26.0;
        }
    }
    float q_rot = radians(rotationAmt) * q_nr;
    q_off += vec2(q_ns * scaleAmt * 0.12, q_ns * autoScale * 0.05);
    return vec3(q_off * q_env, q_rot * q_env);
}
float lx_shake_zoom(float q_t) {
    int q_oct = int(clamp(float(noiseLayers), 1.0, 6.0));
    float q_ns = lx_tfbm(q_t * speed * 0.7, float(seed) + 83.0,
                         q_oct, roughness * 0.01, lacunarity);
    return 1.0 + (scaleAmt * 0.01 * q_ns + autoScale * 0.01)
               * amount * 0.01;
}
vec4 lx_sample_shaken(vec2 q_uv, float q_t) {
    vec3 q_s = lx_shake_at(q_t);
    float q_zoom = lx_shake_zoom(q_t);
    vec2 q_px = fx_px(q_uv);
    vec2 q_anchor_px = fx_px(anchor);
    vec2 q_rel = (q_px - q_anchor_px) / max(q_zoom, 0.05);
    q_rel = fx_rot(q_rel, -q_s.z);
    vec2 q_src_uv = fx_uv(q_anchor_px + q_rel - q_s.xy);
    if (repeatEdges > 0.5) {
        q_src_uv = clamp(q_src_uv, vec2(0.001), vec2(0.999));
    } else {
        q_src_uv = lx_edge(q_src_uv, edgeMode);
    }
    return fx_src(q_src_uv);
}
vec4 lx_effect_main(vec2 uv) {
    float q_t = aurea.time.x + timeOffset;
    if (stutter > 0.5) q_t = floor(q_t * stutter) / stutter;
    if (motionBlur < 0.5 || blurSamples < 2 || shutterAngle < 1.0) {
        return lx_sample_shaken(uv, q_t);
    }
    float q_fps = max(aurea.time.z, 1.0);
    float q_span = shutterAngle / 360.0 / q_fps;
    float q_phase = shutterPhase / 360.0 / q_fps;
    int q_n = int(clamp(float(blurSamples), 2.0, 32.0));
    vec4 q_acc = vec4(0.0);
    for (int q_i = 0; q_i < 32; ++q_i) {
        if (q_i >= q_n) break;
        float q_f = (float(q_i) + 0.5) / float(q_n) - 0.5;
        vec4 q_c = lx_sample_shaken(uv, q_t + q_phase + q_f * q_span);
        if (chromaBlur > 0.5) {
            vec2 q_dir = fx_uv(vec2(chromaBlur * 0.06 * q_f));
            q_c.r = lx_sample_shaken(uv + q_dir,
                                     q_t + q_phase + q_f * q_span).r;
            q_c.b = lx_sample_shaken(uv - q_dir,
                                     q_t + q_phase + q_f * q_span).b;
        }
        vec4 q_st = fx_straight(q_c);
        q_acc += vec4(pow(max(q_st.rgb, vec3(0.0)),
                          vec3(blurGamma)) * q_st.a, q_st.a);
    }
    q_acc /= float(q_n);
    vec3 q_rgb = pow(max(q_acc.rgb / max(q_acc.a, 1e-4), vec3(0.0)),
                     vec3(1.0 / max(blurGamma, 0.05)));
    return fx_out(vec4(q_rgb, clamp(q_acc.a, 0.0, 1.0)));
}
""")],
    220))

# =====================================================================
# 6. Crates Chromatic Aberration - Aberration, Radial (twist),
#    Centre, Scale, Steps (vendor-documented order).
# =====================================================================
PLUGINS.append(plug(
    "crates-chromatic-aberration", "Crates Chromatic Aberration",
    "ProductionCrate Distort",
    "Lens colour fringing with aberration strength, radial twist, "
    "centre, scale and spectral steps, for blending renders into "
    "live footage or trippy colour separation.",
    [
        F("aberration", "Aberration", 14, 0, 200),
        F("radialTwist", "Radial (twist deg)", 0, -90, 90),
        P("center", "Centre", [0.5, 0.5]),
        F("scaleAmt", "Scale (%)", 0, -60, 60),
        I("steps", "Steps", 12, 3, 24),
        A("direction", "Direction", 0),
        F("lateralAmt", "Lateral Shift (%)", 100, 0, 300),
        F("falloff", "Falloff From Centre", 1.2, 0, 4),
        F("clearCenter", "Clear Centre (%)", 0, 0, 95),
        F("maskRadius", "Mask Radius (%)", 100, 5, 200),
        F("maskSoftness", "Mask Softness (%)", 35, 0, 100),
        F("smoothness", "Sample Smoothing (%)", 100, 0, 100),
        B("swapRB", "Swap Red / Blue", False),
        F("redReach", "Red Reach (%)", 100, -200, 300),
        F("greenReach", "Green Reach (%)", 0, -200, 300),
        F("blueReach", "Blue Reach (%)", -100, -200, 300),
        F("lensDistortion", "Lens Distortion (%)", 0, -60, 60),
        F("blurAmt", "Fringe Blur (px)", 0, 0, 24),
        F("saturationBoost", "Fringe Saturation (%)", 100, 0, 300),
        F("animateAmt", "Animate Amount (%)", 0, 0, 200),
        F("animateSpeed", "Animate Speed (Hz)", 0.8, 0, 10),
        F("pulseWave", "Travelling Wave (%)", 0, 0, 100),
        E("edgeMode", "Edges", EDGE, 1),
        F("alphaFringe", "Alpha Fringe (%)", 100, 0, 200),
        F("fringeGlow", "Fringe Glow (%)", 0, 0, 200),
        A("hueRotate", "Fringe Hue Rotate", 0),
        F("redBlur", "Red Fringe Blur (px)", 0, 0, 24),
        F("blueBlur", "Blue Fringe Blur (px)", 0, 0, 24),
        F("driftAmt", "Centre Drift (px)", 0, 0, 120),
        F("driftSpeed", "Centre Drift Speed (Hz)", 0.4, 0, 6),
        I("seed", "Random Seed", 0, 0, 9999),
    ],
    [
        preset("Default"),
        preset("Subtle Realistic", aberration=4, steps=16, falloff=1.8,
               clearCenter=35),
        preset("Strong Rainbow", aberration=46, steps=24, falloff=0.7),
        preset("RGB Split", steps=3, aberration=26, smoothness=0),
        preset("Twisted Trippy", radialTwist=16, aberration=22, steps=18),
        preset("Scale Zoom Fringe", scaleAmt=9, aberration=6, steps=16),
        preset("Fisheye Edge", lensDistortion=26, aberration=20,
               clearCenter=45),
        preset("Vertical Shift", direction=90, lateralAmt=0, aberration=30,
               falloff=0),
        preset("Glitch Offset", steps=3, aberration=58, smoothness=0,
               swapRB=True),
        preset("Anamorphic Fringe", direction=90, aberration=18,
               redReach=130, blueReach=-130, blurAmt=3),
        preset("Centre Burst", clearCenter=0, falloff=0, aberration=34,
               maskRadius=55),
        preset("Pulsing Lens", animateAmt=85, animateSpeed=1.6,
               aberration=16),
        preset("Wave Aberration", pulseWave=80, aberration=24, steps=20),
        preset("Vintage Soft", aberration=9, blurAmt=5,
               saturationBoost=78, lensDistortion=-9),
    ],
    [dict(body=r"""
vec3 lx_spectral(float q_t) {
    // Smooth rainbow weighting across the spectrum (own approximation).
    vec3 q_c = clamp(vec3(1.5 - abs(q_t * 4.0 - 3.0),
                          1.5 - abs(q_t * 4.0 - 2.0),
                          1.5 - abs(q_t * 4.0 - 1.0)), 0.0, 1.0);
    return q_c;
}
vec4 lx_effect_main(vec2 uv) {
    vec2 q_px = fx_px(uv);
    vec2 q_cpx = fx_px(center) + vec2(
        sin(aurea.time.x * driftSpeed * 6.2831853),
        cos(aurea.time.x * driftSpeed * 5.1)) * driftAmt;
    vec2 q_rel = q_px - q_cpx;
    float q_max_r = max(length(aurea.region.zw) * 0.5, 1.0);
    float q_r01 = length(q_rel) / q_max_r;
    float q_mask = smoothstep(maskRadius * 0.01,
                              maskRadius * 0.01
                              - maskSoftness * 0.01 - 0.001, q_r01);
    float q_clear = smoothstep(clearCenter * 0.01,
                               clearCenter * 0.01 + 0.18, q_r01);
    float q_anim = 1.0 + animateAmt * 0.01
        * lx_tnoise(aurea.time.x * animateSpeed, float(seed));
    float q_wave = 1.0 + pulseWave * 0.01
        * sin(q_r01 * 14.0 - aurea.time.x * 4.0);
    float q_amt = aberration * q_anim * q_wave * q_mask * q_clear;
    float q_fall = pow(clamp(q_r01 * 1.6, 0.0, 1.5), falloff);
    vec2 q_radial_dir = q_r01 > 1e-4 ? normalize(q_rel) : vec2(1.0, 0.0);
    vec2 q_dir = fx_dir(direction);
    int q_n = int(clamp(float(steps), 3.0, 24.0));
    vec3 q_acc = vec3(0.0);
    vec3 q_wsum = vec3(0.0);
    float q_alpha = 0.0;
    float q_lod = clamp(blurAmt * 0.35, 0.0, 5.0);
    for (int q_i = 0; q_i < 24; ++q_i) {
        if (q_i >= q_n) break;
        float q_t = q_n > 1 ? float(q_i) / float(q_n - 1) : 0.5;
        float q_s = (q_t - 0.5) * 2.0;
        if (swapRB > 0.5) q_s = -q_s;
        vec2 q_off = q_radial_dir * q_amt * q_fall * lateralAmt * 0.01
                   * q_s
                   + q_dir * q_amt * 0.55 * q_s
                   * (1.0 - lateralAmt * 0.01);
        vec2 q_p = q_rel + q_off;
        float q_twist = radians(radialTwist) * q_s * (0.35 + q_r01);
        q_p = fx_rot(q_p, q_twist);
        q_p *= 1.0 + scaleAmt * 0.01 * q_s;
        float q_r2 = dot(q_p, q_p) / (q_max_r * q_max_r);
        q_p *= 1.0 + lensDistortion * 0.01 * q_r2;
        vec2 q_suv = lx_edge(fx_uv(q_cpx + q_p), edgeMode);
        vec4 q_c = textureLod(aurea_source, q_suv, q_lod);
        if (redBlur > 0.01) {
            q_c.r = textureLod(aurea_source, q_suv,
                               clamp(redBlur * 0.35, 0.0, 5.0)).r;
        }
        if (blueBlur > 0.01) {
            q_c.b = textureLod(aurea_source, q_suv,
                               clamp(blueBlur * 0.35, 0.0, 5.0)).b;
        }
        vec3 q_w = q_n <= 3
            ? (q_i == 0 ? vec3(1.0, 0.0, 0.0)
               : (q_i == 1 ? vec3(0.0, 1.0, 0.0) : vec3(0.0, 0.0, 1.0)))
            : lx_spectral(q_t);
        q_w = mix(vec3(q_t < 0.34 ? 1.0 : 0.0,
                       q_t >= 0.34 && q_t < 0.67 ? 1.0 : 0.0,
                       q_t >= 0.67 ? 1.0 : 0.0), q_w,
                  smoothness * 0.01);
        vec3 q_reach = vec3(redReach, greenReach, blueReach) * 0.01;
        q_w *= clamp(1.0 + (q_reach - vec3(1.0, 0.0, -1.0)) * q_s,
                     0.0, 3.0);
        q_acc += q_c.rgb * q_w;
        q_wsum += q_w;
        q_alpha += q_c.a;
    }
    vec3 q_rgb = q_acc / max(q_wsum, vec3(1e-4));
    q_rgb = lx_sat(q_rgb, saturationBoost * 0.01);
    if (abs(hueRotate) > 0.001) q_rgb = lx_hue(q_rgb, hueRotate);
    q_rgb += q_rgb * fringeGlow * 0.01 * q_mask * q_clear * 0.6;
    float q_a = mix(fx_src(uv).a, q_alpha / float(q_n),
                    alphaFringe * 0.01);
    return vec4(max(q_rgb, vec3(0.0)), clamp(q_a, 0.0, 1.0));
}
""")],
    140))

# =====================================================================
# 7. CRT Factory - pixel shape/block/density/spacing/border/jitter,
#    bulge, scan lines, flicker, posterize, bulb reflection, tint,
#    inner/outer blur, aberration, glow, gamma, tone mapping.
# =====================================================================
PLUGINS.append(plug(
    "crates-crt", "CRT Factory", "ProductionCrate Stylize",
    "Instant CRT screen: curved bulging glass, phosphor pixel grid "
    "and mask, scan lines, flicker, reflections, chromatic "
    "aberration and glow with retro presets.",
    [
        E("pixelShape", "Pixel Shape",
          ["Aperture Grille", "Shadow Mask", "Slot Mask", "LCD Grid",
           "Round Dots"], 0),
        F("blockSize", "Pixel Block Size (px)", 3.2, 1.2, 24),
        F("density", "Pixel Density (%)", 78, 5, 100),
        F("spacingRatio", "Spacing Ratio (%)", 100, 40, 260),
        F("borderThreshold", "Border Threshold (%)", 42, 0, 100),
        F("pixelJitter", "Pixel Jitter (px)", 0.25, 0, 4),
        F("maskAmount", "Mask Strength (%)", 52, 0, 100),
        F("bulge", "Bulge / Curvature (%)", 34, -40, 120),
        P("bulgeCenter", "Bulge Centre", [0.5, 0.5]),
        F("cornerRadius", "Corner Rounding (%)", 26, 0, 80),
        F("scanlineAmt", "Scan Line Intensity (%)", 62, 0, 100),
        F("scanlineHeight", "Scan Line Height (px)", 4, 1.5, 24),
        F("scanlineSpeed", "Scan Line Speed", 0.6, -8, 8),
        B("interlace", "Interlace", False),
        F("flickerAmt", "Flicker (%)", 4, 0, 60),
        F("posterize", "Posterize Levels (0 = off)", 0, 0, 32),
        F("bulbReflection", "Bulb Reflection (%)", 22, 0, 100),
        C("screenTint", "Screen Tint", "#DFF5E4"),
        F("tintAmt", "Tint Amount (%)", 14, 0, 100),
        F("innerBlur", "Inner Blur (%)", 18, 0, 100),
        F("outerBlur", "Outer Blur (%)", 30, 0, 100),
        F("blurWidth", "Blur Width (px)", 16, 1, 80),
        F("blurFalloff", "Blur Falloff (%)", 55, 0, 100),
        F("blurAspect", "Blur Aspect (%)", 100, 25, 400),
        A("blurRotation", "Blur Rotation", 0),
        F("aberrationAmt", "Chromatic Aberration (px)", 1.4, 0, 24),
        F("glowAmt", "Glow (%)", 55, 0, 300),
        F("inputGamma", "Input Gamma", 1.0, 0.3, 3),
        F("toneMap", "Tone Mapping (%)", 22, 0, 100),
        F("brightness", "Brightness (%)", 112, 0, 300),
        F("autoExposure", "Auto Exposure (%)", 35, 0, 100),
        F("rollBar", "Rolling Bar (%)", 10, 0, 100),
        F("rollSpeed", "Roll Speed", 1.6, -8, 8),
        F("wobble", "Horizontal Wobble (px)", 0.4, 0, 12),
        F("noiseAmt", "Signal Noise (%)", 3, 0, 100),
        F("convergence", "Convergence Error (px)", 0.8, 0, 16),
        F("phosphorTrail", "Phosphor Trail (%)", 12, 0, 100),
        C("bezelColor", "Bezel / Black Level", "#050806"),
        B("opaqueScreen", "Opaque Screen", True),
        I("seed", "Random Seed", 0, 0, 9999),
    ],
    [
        preset("Default"),
        preset("Arcade", blockSize=4.6, bulge=52, scanlineAmt=78,
               glowAmt=85, maskAmount=68),
        preset("Degraded Video", noiseAmt=26, wobble=2.6, rollBar=42,
               convergence=3.4, flickerAmt=14),
        preset("Rave", screenTint="#FF7AD9", tintAmt=42, glowAmt=130,
               posterize=7, aberrationAmt=4),
        preset("Monitor 2000", pixelShape=2, blockSize=2.6, bulge=18,
               scanlineAmt=42),
        preset("Plasma TV", pixelShape=3, bulge=4, cornerRadius=8,
               scanlineAmt=18, brightness=126),
        preset("Broken", rollBar=75, rollSpeed=4.5, wobble=5,
               flickerAmt=30, noiseAmt=18, convergence=5),
        preset("Consumer TV", pixelShape=1, blockSize=3.8, bulge=44,
               maskAmount=62),
        preset("Green Phosphor", screenTint="#39FF6A", tintAmt=78,
               pixelShape=0, glowAmt=90),
        preset("Black And White", gradeSaturation=0, bulge=48,
               scanlineAmt=72, noiseAmt=8),
        preset("Heavy Scanlines", scanlineAmt=95, scanlineHeight=6,
               interlace=True),
        preset("Flat Broadcast", bulge=6, cornerRadius=6, maskAmount=24,
               scanlineAmt=30),
        preset("Close Up Pixels", blockSize=9, density=62, bulge=20,
               innerBlur=8),
        preset("Amber Terminal", screenTint="#FFB000", tintAmt=72,
               scanlineAmt=55, flickerAmt=7),
    ],
    [dict(scale=0.5, target="fxa", body=r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_c = fx_src(uv);
    vec4 q_b = fx_bright(q_c, 0.18, 0.45);
    return fx_blur_src(uv, blurWidth, 24) * 0.55 + q_b * 0.45;
}
"""),
     dict(inputs=["fxa"], body=r"""
vec3 lx_crt_mask(vec2 q_px, float q_shape, float q_size) {
    vec2 q_cell = q_px / max(q_size, 0.5);
    int q_m = int(floor(q_shape + 0.5));
    vec3 q_mask = vec3(1.0);
    if (q_m == 0) {
        float q_i = mod(floor(q_cell.x * 3.0), 3.0);
        q_mask = q_i < 0.5 ? vec3(1.0, 0.32, 0.32)
               : (q_i < 1.5 ? vec3(0.32, 1.0, 0.32)
                            : vec3(0.32, 0.32, 1.0));
    } else if (q_m == 1) {
        float q_i = mod(floor(q_cell.x * 3.0)
                        + mod(floor(q_cell.y), 2.0) * 1.5, 3.0);
        q_mask = q_i < 0.5 ? vec3(1.0, 0.35, 0.35)
               : (q_i < 1.5 ? vec3(0.35, 1.0, 0.35)
                            : vec3(0.35, 0.35, 1.0));
        vec2 q_f = fract(q_cell) - 0.5;
        q_mask *= smoothstep(0.72, 0.30, length(q_f * vec2(1.0, 1.25)));
    } else if (q_m == 2) {
        float q_i = mod(floor(q_cell.x * 3.0), 3.0);
        q_mask = q_i < 0.5 ? vec3(1.0, 0.36, 0.36)
               : (q_i < 1.5 ? vec3(0.36, 1.0, 0.36)
                            : vec3(0.36, 0.36, 1.0));
        float q_slot = mod(floor(q_cell.y * 2.0)
                           + mod(floor(q_cell.x), 2.0), 2.0);
        q_mask *= mix(0.35, 1.0, q_slot);
    } else if (q_m == 3) {
        vec2 q_f = abs(fract(q_cell) - 0.5);
        float q_grid = smoothstep(0.5, 0.34, max(q_f.x, q_f.y));
        float q_i = mod(floor(q_cell.x * 3.0), 3.0);
        vec3 q_sub = q_i < 0.5 ? vec3(1.0, 0.45, 0.45)
                   : (q_i < 1.5 ? vec3(0.45, 1.0, 0.45)
                                : vec3(0.45, 0.45, 1.0));
        q_mask = q_sub * mix(0.25, 1.0, q_grid);
    } else {
        vec2 q_f = fract(q_cell) - 0.5;
        float q_dot = smoothstep(0.52, 0.30, length(q_f));
        float q_i = mod(floor(q_cell.x) + floor(q_cell.y), 3.0);
        vec3 q_sub = q_i < 0.5 ? vec3(1.0, 0.5, 0.5)
                   : (q_i < 1.5 ? vec3(0.5, 1.0, 0.5)
                                : vec3(0.5, 0.5, 1.0));
        q_mask = q_sub * mix(0.18, 1.0, q_dot);
    }
    return q_mask;
}
vec4 lx_effect_main(vec2 uv) {
    vec2 q_px = fx_px(uv);
    vec2 q_cpx = fx_px(bulgeCenter);
    vec2 q_rel = (q_px - q_cpx) / max(aurea.region.zw, vec2(1.0));
    float q_r2 = dot(q_rel * vec2(1.0, aurea.region.w
                                   / max(aurea.region.z, 1.0)),
                     q_rel * vec2(1.0, aurea.region.w
                                   / max(aurea.region.z, 1.0)));
    vec2 q_warp = q_rel * (1.0 + bulge * 0.0035 * q_r2 * 4.0);
    float q_t = aurea.time.x;
    q_warp.x += sin(q_px.y * 0.045 + q_t * 7.0)
              * wobble / max(aurea.region.z, 1.0);
    vec2 q_suv = bulgeCenter + q_warp;
    float q_inside = lx_inside(q_suv);
    vec2 q_corner = abs(q_warp) * 2.0;
    float q_cr = cornerRadius * 0.01;
    float q_corner_mask = 1.0 - smoothstep(1.0 - q_cr * 0.45, 1.0,
        length(max(q_corner - vec2(1.0 - q_cr), vec2(0.0))) + 1.0 - q_cr);
    vec2 q_ab = fx_uv(vec2(aberrationAmt + convergence, 0.0));
    vec4 q_c;
    q_c.r = fx_src(q_suv + q_ab).r;
    q_c.g = fx_src(q_suv).g;
    q_c.b = fx_src(q_suv - q_ab).b;
    q_c.a = fx_src(q_suv).a;
    vec4 q_st = fx_straight(q_c);
    vec3 q_col = pow(max(q_st.rgb, vec3(0.0)), vec3(inputGamma));
    if (phosphorTrail > 0.5) {
        vec4 q_trail = fx_src(q_suv - fx_uv(vec2(blurWidth * 0.7, 0.0)));
        q_col += fx_straight(q_trail).rgb * phosphorTrail * 0.004;
    }
    vec4 q_blur = textureLod(fxa, q_suv, 0.0);
    vec2 q_bdir = fx_rot(vec2(1.0, 0.0), blurRotation);
    vec2 q_boff = fx_uv(q_bdir * blurWidth * blurAspect * 0.01);
    vec4 q_blur2 = textureLod(fxa, q_suv + q_boff, 0.0)
                 + textureLod(fxa, q_suv - q_boff, 0.0);
    q_blur = q_blur * 0.5 + q_blur2 * 0.25;
    float q_edge = clamp(q_r2 * 2.2, 0.0, 1.0);
    float q_blur_mix = clamp(innerBlur * 0.01
        + outerBlur * 0.01 * pow(q_edge, 1.0 + blurFalloff * 0.02),
        0.0, 0.92);
    q_col = mix(q_col, fx_straight(q_blur).rgb, q_blur_mix);
    q_col += fx_bright(q_blur, 0.22, 0.4).rgb * glowAmt * 0.006;
    float q_expo = mix(1.0, 1.35 / (0.35 + fx_luma(q_col)),
                       autoExposure * 0.01 * 0.45);
    q_col *= brightness * 0.01 * q_expo;
    q_col = lx_tonemap(q_col, toneMap * 0.01);
    if (posterize > 1.5) {
        float q_lv = posterize;
        vec3 q_s = fx_srgb(q_col);
        q_s = floor(q_s * q_lv) / max(q_lv - 1.0, 1.0);
        q_col = fx_lin(clamp(q_s, 0.0, 1.0));
    }
    vec2 q_jit = (fx_hash2(floor(q_px / max(blockSize, 1.0))
                           + float(seed)) - 0.5) * pixelJitter;
    vec3 q_mask = lx_crt_mask(q_px + q_jit, pixelShape,
                              blockSize * spacingRatio * 0.01);
    float q_border = smoothstep(borderThreshold * 0.01, 1.0,
                                fx_luma(q_mask));
    q_mask = mix(vec3(0.08), q_mask, density * 0.01);
    q_col *= mix(vec3(1.0), q_mask * (0.72 + 0.55 * q_border),
                 maskAmount * 0.01);
    float q_line_y = q_px.y / max(scanlineHeight, 0.5)
                   + q_t * scanlineSpeed;
    if (interlace > 0.5) {
        q_line_y += mod(floor(q_t * max(aurea.time.z, 1.0)), 2.0) * 0.5;
    }
    float q_beam = 0.5 + 0.5 * cos(fract(q_line_y) * 6.2831853);
    float q_beam_w = mix(0.35, 1.0, clamp(fx_luma(q_col), 0.0, 1.0));
    q_col *= 1.0 - scanlineAmt * 0.01
           * pow(1.0 - q_beam, mix(1.6, 0.6, q_beam_w)) * 0.85;
    float q_roll = exp(-pow(fract(uv.y - q_t * rollSpeed * 0.14)
                            - 0.5, 2.0) * 26.0);
    q_col *= 1.0 - rollBar * 0.01 * q_roll * 0.55;
    q_col *= 1.0 + flickerAmt * 0.01
           * lx_tnoise(q_t * 30.0, float(seed) + 9.0) * 0.6;
    if (noiseAmt > 0.5) {
        float q_n = fx_hash(floor(q_px) + vec2(floor(q_t * 24.0) * 13.7,
                                               float(seed)));
        q_col += (q_n - 0.5) * noiseAmt * 0.006;
    }
    q_col = mix(q_col, q_col * screenTint.rgb * 1.7, tintAmt * 0.01);
    if (bulbReflection > 0.5) {
        vec2 q_rp = q_rel - vec2(-0.18, -0.22);
        float q_refl = exp(-dot(q_rp, q_rp) * 7.0) * 0.5
                     + exp(-pow((q_rel.x + q_rel.y * 0.6 + 0.25)
                                * 3.2, 2.0)) * 0.28;
        q_col += vec3(0.85, 0.92, 1.0) * q_refl
               * bulbReflection * 0.01;
    }
    float q_alpha = q_st.a * q_inside * q_corner_mask;
    if (opaqueScreen > 0.5) {
        q_col = mix(bezelColor.rgb, q_col,
                    clamp(q_inside * q_corner_mask, 0.0, 1.0));
        q_alpha = max(q_alpha, q_inside * q_corner_mask);
    }
    return fx_out(vec4(max(q_col, vec3(0.0)), clamp(q_alpha, 0.0, 1.0)));
}
""")],
    48))

# =====================================================================
# 8. Cubic Fractal (shader3d) - Menger / Mandelbox / cube KIFS.
# =====================================================================
PLUGINS.append(plug(
    "crates-cubic-fractal", "Cubic Fractal", "ProductionCrate Generate",
    "Realtime 3D box fractals - Menger sponge, Mandelbox and cube "
    "KIFS - ray-marched with orbit-trap colour, soft shadows, "
    "ambient occlusion, rim light and fog.",
    [
        E("fractalType", "Fractal",
          ["Menger Sponge", "Mandelbox", "Cube KIFS"], 0),
        I("iterations", "Iterations", 5, 1, 9),
        F("objScale", "Object Scale", 1.0, 0.2, 3),
        A("objRotX", "Rotate X", 18),
        A("objRotY", "Rotate Y", 32),
        F("spin", "Spin (deg/s)", 7, -90, 90),
        A("foldRotA", "Fold Twist A", 0),
        A("foldRotB", "Fold Twist B", 0),
        F("animAmount", "Fold Animation (%)", 26, 0, 100),
        F("animSpeed", "Fold Animation Speed (%)", 100, 0, 400),
        A("evolution", "Evolution", 0),
        F("mbScale", "Mandelbox Scale", -1.85, -3, 3),
        F("minRadius", "Mandelbox Min Radius", 0.5, 0.1, 1.5),
        F("foldLimit", "Mandelbox Fold Limit", 1.0, 0.2, 2),
        F("kifsScale", "KIFS Scale", 2.0, 1.2, 3.5),
        F("offsetX", "KIFS Offset X", 1.0, -2, 2),
        F("offsetY", "KIFS Offset Y", 0.6, -2, 2),
        F("offsetZ", "KIFS Offset Z", 0.4, -2, 2),
        C("colorA", "Colour A", "#1B2A49"),
        C("colorB", "Colour B", "#E8C07D"),
        C("colorC", "Colour C", "#FF5A36"),
        A("lightAngle", "Light Direction", -35),
        {"id": "lightHeight", "type": "angle", "label": "Light Height",
         "default": 45, "min": 0, "max": 90},
        C("lightColor", "Light Colour", "#FFF2E0"),
        F("lightIntensity", "Light Intensity (%)", 125, 0, 400),
        F("ambient", "Ambient (%)", 34, 0, 200),
        B("shadowsOn", "Soft Shadows", True),
        F("aoAmount", "Ambient Occlusion (%)", 80, 0, 100),
        F("specular", "Specular (%)", 48, 0, 200),
        F("rim", "Rim Light (%)", 30, 0, 200),
        F("edgeGlow", "Edge Glow (%)", 0, 0, 200),
        C("glowColor", "Glow Colour", "#46A8FF"),
        F("fogAmount", "Fog", 0.8, 0, 6),
        C("fogColor", "Fog Colour", "#0B0F18"),
        E("background", "Background",
          ["Transparent", "Gradient", "Solid Colour", "Over Layer"], 1),
        C("bgBottom", "Background Bottom", "#04060A"),
        F("maxDistance", "Max Distance", 20, 4, 60),
        A("camYaw", "Camera Yaw", 24),
        A("camPitch", "Camera Pitch", 17),
        F("camDist", "Camera Distance", 3.3, 0.8, 10),
        F("camFov", "Field Of View (deg)", 44, 12, 110),
        F("camOrbit", "Orbit Speed (deg/s)", 0, -60, 60),
        E("quality", "Quality", QUALITY, 1),
        I("seed", "Random Seed", 0, 0, 9999),
    ],
    [
        preset("Default"),
        preset("Close Up Sponge", camDist=1.9, iterations=6,
               objRotY=48),
        preset("Mandelbox Temple", fractalType=1, mbScale=-2.1,
               iterations=8, camDist=4.2),
        preset("Twisted Cubes", fractalType=2, foldRotA=24, foldRotB=-14,
               animAmount=55),
        preset("Neon Wireframe Glow", edgeGlow=130, colorA="#03121C",
               colorB="#35E0FF", glowColor="#FF2E88", background=2,
               bgBottom="#01040A"),
        preset("Gold Relic", colorA="#2A1604", colorB="#F2C879",
               colorC="#FFF3D6", specular=95),
        preset("Breathing Structure", animAmount=85, animSpeed=160,
               spin=14),
        preset("Ice Crystal", colorA="#0B2A44", colorB="#BFE9FF",
               colorC="#FFFFFF", rim=70),
        preset("Lava Core", colorA="#160404", colorB="#FF5A36",
               colorC="#FFD166", edgeGlow=55, glowColor="#FF7A00"),
        preset("Monochrome Architecture", colorA="#111111",
               colorB="#EDEDED", colorC="#8A8A8A", background=2),
        preset("Pastel Toy", colorA="#7AD7F0", colorB="#FFB3D9",
               colorC="#FFE74C", ambient=65),
        preset("Deep Iteration", iterations=8, camDist=2.6),
        preset("Over Footage", background=3, edgeGlow=25),
        preset("Transparent", background=0),
    ],
    [dict(scale=0.5, target="fxa", body=r"""
float lx_box_sdf(vec3 q_p, vec3 q_b) {
    vec3 q_d = abs(q_p) - q_b;
    return length(max(q_d, vec3(0.0)))
         + min(max(q_d.x, max(q_d.y, q_d.z)), 0.0);
}
float lx_fractal(vec3 q_p, out float q_trap) {
    float q_t = aurea.time.x * animSpeed * 0.01
              + evolution / 6.2831853;
    float q_anim = animAmount * 0.01;
    float q_tw_a = foldRotA + sin(q_t * 1.7) * 0.45 * q_anim;
    float q_tw_b = foldRotB + cos(q_t * 1.3) * 0.45 * q_anim;
    int q_type = int(floor(fractalType + 0.5));
    int q_it = int(clamp(float(iterations), 1.0, 9.0));
    q_trap = 10.0;
    if (q_type == 0) {
        float q_d = lx_box_sdf(q_p, vec3(1.0));
        float q_s = 1.0;
        vec3 q_q = q_p;
        for (int q_i = 0; q_i < 9; ++q_i) {
            if (q_i >= q_it) break;
            q_q = lx_roty(lx_rotx(q_q, q_tw_a * 0.3), q_tw_b * 0.3);
            vec3 q_a = mod(q_q * q_s, 2.0) - 1.0;
            q_s *= 3.0;
            vec3 q_r = abs(1.0 - 3.0 * abs(q_a));
            float q_da = max(q_r.x, q_r.y);
            float q_db = max(q_r.y, q_r.z);
            float q_dc = max(q_r.z, q_r.x);
            float q_cross = (min(q_da, min(q_db, q_dc)) - 1.0) / q_s;
            q_d = max(q_d, q_cross);
            q_trap = min(q_trap, length(q_a));
        }
        return q_d;
    }
    if (q_type == 1) {
        vec3 q_z = q_p;
        float q_dr = 1.0;
        float q_fixed_r2 = 1.0;
        float q_min_r2 = minRadius * minRadius;
        for (int q_i = 0; q_i < 9; ++q_i) {
            if (q_i >= q_it) break;
            q_z = clamp(q_z, vec3(-foldLimit), vec3(foldLimit))
                * 2.0 - q_z;
            q_z = lx_roty(lx_rotx(q_z, q_tw_a * 0.22), q_tw_b * 0.22);
            float q_r2 = dot(q_z, q_z);
            if (q_r2 < q_min_r2) {
                float q_k = q_fixed_r2 / q_min_r2;
                q_z *= q_k;
                q_dr *= q_k;
            } else if (q_r2 < q_fixed_r2) {
                float q_k = q_fixed_r2 / q_r2;
                q_z *= q_k;
                q_dr *= q_k;
            }
            q_z = q_z * mbScale + q_p;
            q_dr = q_dr * abs(mbScale) + 1.0;
            q_trap = min(q_trap, length(q_z));
        }
        return length(q_z) / abs(q_dr);
    }
    vec3 q_z = q_p;
    float q_scale_acc = 1.0;
    for (int q_i = 0; q_i < 9; ++q_i) {
        if (q_i >= q_it) break;
        q_z = abs(q_z);
        q_z = lx_roty(lx_rotx(q_z, q_tw_a * 0.4), q_tw_b * 0.4);
        if (q_z.x < q_z.y) q_z.xy = q_z.yx;
        if (q_z.x < q_z.z) q_z.xz = q_z.zx;
        if (q_z.y < q_z.z) q_z.yz = q_z.zy;
        q_z = q_z * kifsScale
            - vec3(offsetX, offsetY, offsetZ) * (kifsScale - 1.0);
        q_scale_acc *= kifsScale;
        q_trap = min(q_trap, length(q_z) / q_scale_acc);
    }
    return lx_box_sdf(q_z, vec3(1.0)) / q_scale_acc;
}
vec3 lx_fractal_normal(vec3 q_p) {
    float q_e = 0.0016;
    float q_tr;
    vec2 q_k = vec2(1.0, -1.0);
    return normalize(q_k.xyy * lx_fractal(q_p + q_k.xyy * q_e, q_tr)
                   + q_k.yyx * lx_fractal(q_p + q_k.yyx * q_e, q_tr)
                   + q_k.yxy * lx_fractal(q_p + q_k.yxy * q_e, q_tr)
                   + q_k.xxx * lx_fractal(q_p + q_k.xxx * q_e, q_tr));
}
vec4 aurea_main(vec2 uv) {
    float q_aspect = aurea.region.z / max(aurea.region.w, 1.0);
    vec2 q_n = vec2((uv.x - 0.5) * q_aspect, 0.5 - uv.y);
    float q_tf = tan(radians(clamp(camFov, 5.0, 170.0)) * 0.5);
    float q_yaw = camYaw + radians(camOrbit) * aurea.time.x;
    vec3 q_ro = lx_roty(lx_rotx(vec3(0.0, 0.0, -max(camDist, 0.2)),
                                -camPitch), q_yaw);
    vec3 q_rd = normalize(lx_roty(lx_rotx(
        normalize(vec3(q_n.x * 2.0 * q_tf, q_n.y * 2.0 * q_tf, 1.0)),
        -camPitch), q_yaw));
        float q_spin = radians(spin) * aurea.time.x
                 + fx_hash1(float(seed)) * 0.001;
    vec3 q_ro_o = lx_rotz(lx_roty(lx_rotx(q_ro, -objRotX),
                                  -objRotY - q_spin), 0.0);
    vec3 q_rd_o = lx_rotz(lx_roty(lx_rotx(q_rd, -objRotX),
                                  -objRotY - q_spin), 0.0);
    q_ro_o /= max(objScale, 0.05);
    int q_steps = lx_taps(quality) * 2;
    if (q_steps > 64) q_steps = 64;
    float q_t = 0.0;
    float q_hit = -1.0;
    float q_trap = 10.0;
    float q_min_d = 10.0;
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_steps) break;
        vec3 q_p = q_ro_o + q_rd_o * q_t;
        float q_tr;
        float q_d = lx_fractal(q_p, q_tr);
        q_min_d = min(q_min_d, q_d);
        if (q_d < 0.0009) {
            q_hit = q_t;
            q_trap = q_tr;
            break;
        }
        q_t += max(q_d * 0.85, 0.0012);
        if (q_t > maxDistance) break;
    }
    int q_bg = int(floor(background + 0.5));
    vec4 q_back = vec4(0.0);
    if (q_bg == 1) q_back = vec4(mix(bgBottom.rgb, bgBottom.rgb * 2.4 + vec3(0.01, 0.015, 0.03), uv.y), 1.0);
    else if (q_bg == 2) q_back = vec4(bgBottom.rgb, 1.0);
    else if (q_bg == 3) q_back = fx_straight(fx_src(uv));
    vec3 q_glow = glowColor.rgb * edgeGlow * 0.01
                * exp(-q_min_d * 9.0);
    if (q_hit < 0.0) {
        vec3 q_c = q_back.rgb + q_glow;
        float q_a = max(q_back.a,
                        clamp(max(q_glow.r, max(q_glow.g, q_glow.b)),
                              0.0, 1.0));
        return vec4(q_c, q_a);
    }
    vec3 q_p = q_ro_o + q_rd_o * q_hit;
    vec3 q_nrm_o = lx_fractal_normal(q_p);
    vec3 q_nrm = lx_rotx(lx_roty(lx_rotz(q_nrm_o, 0.0),
                                 objRotY + q_spin), objRotX);
    float q_trap01 = clamp(q_trap * 1.5, 0.0, 1.0);
    vec3 q_albedo = mix(colorA.rgb, colorB.rgb,
                        smoothstep(0.0, 0.85, q_trap01));
    q_albedo = mix(q_albedo, colorC.rgb,
                   0.38
                   * smoothstep(0.55, 0.05, q_trap01));
    vec2 q_ld = fx_dir(lightAngle);
    vec3 q_l = normalize(vec3(q_ld.x * cos(lightHeight), sin(lightHeight),
                              -q_ld.y * cos(lightHeight)));
    vec3 q_l_o = lx_rotz(lx_roty(lx_rotx(q_l, -objRotX),
                                 -objRotY - q_spin), 0.0);
    float q_diff = max(dot(q_nrm, q_l), 0.0);
    float q_shadow = 1.0;
    if (shadowsOn > 0.5) {
        float q_res = 1.0;
        float q_st = 0.02;
        for (int q_i = 0; q_i < 24; ++q_i) {
            float q_tr;
            float q_d = lx_fractal(q_p + q_nrm_o * 0.004
                                   + q_l_o * q_st, q_tr);
            q_res = min(q_res, 10.0 * q_d / q_st);
            q_st += clamp(q_d, 0.012, 0.16);
            if (q_res < 0.02 || q_st > 3.2) break;
        }
        q_shadow = clamp(q_res, 0.0, 1.0);
    }
    float q_ao = 1.0;
    if (aoAmount > 0.5) {
        float q_occ = 0.0;
        for (int q_i = 1; q_i <= 4; ++q_i) {
            float q_h = float(q_i) * 0.035;
            float q_tr;
            float q_d = lx_fractal(q_p + q_nrm_o * q_h, q_tr);
            q_occ += (q_h - q_d) / pow(2.0, float(q_i));
        }
        q_ao = clamp(1.0 - aoAmount * 0.01 * q_occ * 2.6, 0.0, 1.0);
    }
    vec3 q_v = normalize(-q_rd);
    vec3 q_hv = normalize(q_l + q_v);
    float q_spec = pow(max(dot(q_nrm, q_hv), 0.0),
                       mix(5.0, 240.0, 0.6))
                 * specular * 0.01 * q_shadow;
    float q_rim = pow(1.0 - max(dot(q_nrm, q_v), 0.0), 3.0)
                * rim * 0.01;
    vec3 q_col = q_albedo * (vec3(0.16, 0.22, 0.38) * ambient * 0.01 * q_ao
        + lightColor.rgb * q_diff * q_shadow
          * lightIntensity * 0.01)
        + lightColor.rgb * q_spec
        + vec3(0.20, 0.65, 0.90) * q_rim
        + q_glow;
    float q_fog = 1.0 - exp(-max(q_hit - camDist * 0.7, 0.0)
                            * fogAmount * 0.055);
    q_col = mix(q_col, fogColor.rgb, clamp(q_fog, 0.0, 1.0));
    if (q_back.a > 0.0) {
        return vec4(mix(q_back.rgb, q_col, 1.0), 1.0);
    }
    return vec4(q_col, 1.0);
}
"""),
     dict(scale=0.25, target="fxb", inputs=["fxa"], body=r"""
vec4 aurea_main(vec2 uv) {
    return fx_blur_tex(fxa, uv, 22.0, 24);
}
"""),
     dict(inputs=["fxa", "fxb"], body=r"""
vec4 lx_effect_main(vec2 uv) {
    vec4 q_a = textureLod(fxa, uv, 0.0);
    vec4 q_glow = textureLod(fxb, uv, 0.0);
    q_a.rgb += fx_bright(q_glow, 0.45, 0.4).rgb * 0.28;
    return q_a;
}
""")],
    64, kind="shader3d"))

# =====================================================================
# 9. Crates Distortion - iterative flow displacement field.
# =====================================================================
PLUGINS.append(plug(
    "crates-distortion", "Crates Distortion", "ProductionCrate Distort",
    "Flowing distortion that follows a displacement field step by "
    "step: curl-noise liquid, map-layer luma or RG vectors, swirl, "
    "bulge and wave shaping with chromatic edges.",
    [
        F("amount", "Amount (px)", 55, -400, 400),
        I("iterations", "Iterations", 12, 1, 32),
        E("mapMode", "Displacement Source",
          ["Noise Curl", "Noise Gradient", "Map Luma Slope",
           "Map RG Vectors", "Noise + Map"], 0),
        L("mapLayer", "Displacement Map Layer"),
        F("noiseScale", "Noise Scale (px)", 260, 24, 1600),
        I("noiseDetail", "Noise Detail", 3, 1, 6),
        F("swirl", "Swirl (%)", 68, -200, 200),
        F("gradientAmt", "Gradient Flow (%)", 45, -200, 200),
        A("evolution", "Evolution", 0),
        F("evoSpeed", "Evolution Speed (deg/s)", 14, -180, 180),
        B("lockDirection", "Lock Direction", False),
        A("direction", "Direction", 0),
        F("aberration", "Aberration (%)", 14, 0, 100),
        L("maskLayer", "Amount Mask Layer"),
        B("maskInvert", "Invert Mask", False),
        E("edgeMode", "Edges", EDGE, 1),
        P("center", "Centre", [0.5, 0.5]),
        F("radius", "Effect Radius (%)", 100, 5, 200),
        F("radiusSoft", "Radius Softness (%)", 45, 0, 100),
        F("bulgeAmt", "Bulge (%)", 0, -100, 100),
        F("twistAmt", "Twist (deg)", 0, -180, 180),
        F("waveAmt", "Wave Amount (px)", 0, 0, 200),
        F("waveFreq", "Wave Frequency", 6, 0.5, 40),
        F("waveSpeed", "Wave Speed (Hz)", 0.7, -6, 6),
        F("fieldContrast", "Field Contrast (%)", 100, 0, 400),
        B("invertField", "Invert Field", False),
        F("fieldSmoothing", "Field Smoothing (px)", 2, 0, 32),
        F("zoomAmt", "Zoom (%)", 0, -60, 60),
        B("showField", "Show Field", False),
        I("seed", "Random Seed", 0, 0, 9999),
    ],
    [
        preset("Default"),
        preset("Liquid Flow", amount=80, iterations=18, swirl=85),
        preset("Heat Shimmer", amount=16, noiseScale=150, evoSpeed=42,
               waveAmt=6, waveFreq=14),
        preset("Smoky Swirl", amount=110, noiseScale=420, swirl=130,
               iterations=22),
        preset("Glass Ripple", amount=28, noiseScale=95, aberration=30,
               waveAmt=10),
        preset("Chromatic Warp", amount=65, aberration=75, iterations=14),
        preset("Streak Smear", lockDirection=True, direction=90,
               amount=120, gradientAmt=120, swirl=10),
        preset("Turbulent Detail", noiseDetail=6, noiseScale=180,
               amount=70, fieldContrast=150),
        preset("Inverse Flow", amount=-75, invertField=True),
        preset("Bulge Lens", bulgeAmt=55, amount=18, radius=62),
        preset("Twist Vortex", twistAmt=52, amount=35, radius=78),
        preset("Map Driven", mapMode=2, amount=90),
        preset("Vector Warp", mapMode=3, amount=70),
        preset("Field View", showField=True),
    ],
    [dict(body=r"""
float lx_field_noise(vec2 q_px, float q_t) {
    vec3 q_p = vec3(q_px / max(noiseScale, 8.0),
                    q_t * 0.14 + float(seed) * 0.37);
    return lx_fbm3(q_p, int(clamp(float(noiseDetail), 1.0, 6.0)),
                   0.55, 2.05);
}
vec2 lx_field(vec2 q_uv, float q_t) {
    vec2 q_px = fx_px(q_uv);
    float q_e = max(fieldSmoothing, 1.0);
    float q_n = lx_field_noise(q_px, q_t);
    float q_nx = lx_field_noise(q_px + vec2(q_e, 0.0), q_t);
    float q_ny = lx_field_noise(q_px + vec2(0.0, q_e), q_t);
    vec2 q_grad = vec2(q_nx - q_n, q_ny - q_n) / q_e * noiseScale;
    vec2 q_curl = vec2(q_grad.y, -q_grad.x);
    vec2 q_flow = q_curl * swirl * 0.01
                + q_grad * gradientAmt * 0.01;
    int q_mode = int(floor(mapMode + 0.5));
    if (q_mode >= 2 && mapLayer_connected) {
        vec2 q_o = fx_uv(vec2(max(fieldSmoothing, 1.0)));
        vec4 q_c = textureLod(mapLayer, q_uv, 0.0);
        if (q_mode == 3) {
            vec2 q_vec = fx_straight(q_c).rg * 2.0 - 1.0;
            q_flow = q_vec * 1.6;
        } else {
            float q_l = fx_luma(fx_straight(q_c).rgb);
            float q_lx = fx_luma(fx_straight(textureLod(
                mapLayer, q_uv + vec2(q_o.x, 0.0), 0.0)).rgb);
            float q_ly = fx_luma(fx_straight(textureLod(
                mapLayer, q_uv + vec2(0.0, q_o.y), 0.0)).rgb);
            vec2 q_slope = vec2(q_lx - q_l, q_ly - q_l) * 26.0;
            vec2 q_map_flow = vec2(q_slope.y, -q_slope.x) * swirl * 0.01
                            + q_slope * gradientAmt * 0.01;
            q_flow = q_mode == 4 ? q_flow + q_map_flow : q_map_flow;
        }
    } else if (q_mode == 1) {
        q_flow = q_grad * (gradientAmt + 55.0) * 0.01;
    }
    q_flow *= fieldContrast * 0.01;
    if (invertField > 0.5) q_flow = -q_flow;
    if (lockDirection > 0.5) {
        vec2 q_dir = fx_dir(direction);
        q_flow = q_dir * dot(q_flow, q_dir);
    }
    return q_flow;
}
vec4 lx_effect_main(vec2 uv) {
    float q_t = evolution / 6.2831853
              + aurea.time.x * evoSpeed / 360.0;
    vec2 q_cpx = fx_px(center);
    vec2 q_px = fx_px(uv);
    float q_r01 = length(q_px - q_cpx)
                / max(length(aurea.region.zw) * 0.5, 1.0);
    float q_mask = smoothstep(radius * 0.01,
                              radius * 0.01 - radiusSoft * 0.01 - 0.001,
                              q_r01);
    if (maskLayer_connected) {
        float q_m = textureLod(maskLayer, uv, 0.0).a;
        if (maskInvert > 0.5) q_m = 1.0 - q_m;
        q_mask *= q_m;
    }
    vec2 q_p = uv;
    vec2 q_rel = q_px - q_cpx;
    float q_twist = radians(twistAmt) * q_mask
                  * exp(-q_r01 * q_r01 * 2.2);
    q_rel = fx_rot(q_rel, q_twist);
    q_rel *= 1.0 - bulgeAmt * 0.01 * exp(-q_r01 * q_r01 * 2.6);
    q_rel /= 1.0 + zoomAmt * 0.01;
    q_p = fx_uv(q_cpx + q_rel);
    if (waveAmt > 0.01) {
        vec2 q_wave = vec2(
            sin(q_px.y / max(noiseScale, 8.0) * waveFreq
                + aurea.time.x * waveSpeed * 6.2831853),
            cos(q_px.x / max(noiseScale, 8.0) * waveFreq
                - aurea.time.x * waveSpeed * 6.2831853))
            * waveAmt * q_mask;
        q_p += fx_uv(q_wave);
    }
    int q_it = int(clamp(float(iterations), 1.0, 32.0));
    vec2 q_total = vec2(0.0);
    for (int q_i = 0; q_i < 32; ++q_i) {
        if (q_i >= q_it) break;
        vec2 q_step = lx_field(q_p, q_t) * amount * q_mask
                    / float(q_it);
        q_p += fx_uv(q_step);
        q_total += q_step;
    }
    if (showField > 0.5) {
        vec2 q_f = lx_field(uv, q_t);
        vec3 q_col = vec3(0.5 + q_f.x * 0.6, 0.5 + q_f.y * 0.6,
                          0.5 - length(q_f) * 0.4);
        return fx_out(vec4(clamp(q_col, 0.0, 1.0), 1.0));
    }
    vec2 q_ab = fx_uv(q_total * aberration * 0.004);
    vec4 q_c;
    q_c.r = fx_src(lx_edge(q_p + q_ab, edgeMode)).r;
    q_c.g = fx_src(lx_edge(q_p, edgeMode)).g;
    q_c.b = fx_src(lx_edge(q_p - q_ab, edgeMode)).b;
    q_c.a = fx_src(lx_edge(q_p, edgeMode)).a;
    return q_c;
}
""")],
    240))

# =====================================================================
# 10/14. Crates Easy Glow + Crates Glow - inverse-square octave glow.
# Original controls: Threshold, Intensity, Spread/Smoothness,
# Flicker, Tint Strength/Colour, Vibrance, Aberration, Stretch.
# =====================================================================
GLOW_EXTRACT = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_src(uv);
    vec4 q_st = fx_straight(q_src);
    int q_mode = int(floor(glowSource + 0.5));
    vec3 q_col = q_st.rgb;
    float q_key;
    if (q_mode == 1) {
        q_key = fx_luma(q_col);
        q_col = vec3(q_key);
    } else if (q_mode == 2) {
        q_key = q_st.a;
        q_col = q_col * q_st.a;
    } else if (q_mode == 3) {
        vec3 q_hsv = fx_rgb2hsv(max(q_col, vec3(0.0)));
        q_key = fx_luma(q_col) * q_hsv.y;
    } else {
        q_key = fx_luma(q_col);
    }
    float q_th = threshold * 0.01;
    float q_soft = max(softKnee * 0.01, 0.001);
    float q_k = smoothstep(q_th - q_soft, q_th + q_soft, q_key);
    q_k = pow(q_k, 1.0 / max(thresholdGamma, 0.05));
    q_col = lx_sat(q_col, vibrance * 0.01);
    q_col = mix(q_col, tintColor.rgb * max(fx_luma(q_col), 0.0),
                tintStrength * 0.01);
    float q_flick = 1.0 + flickerIntensity * 0.01
        * lx_tnoise(aurea.time.x * flickersPerSecond, float(seed));
    return vec4(max(q_col, vec3(0.0)) * q_k * q_flick
                * highlightBoost * 0.01, q_k * q_st.a);
}
"""
GLOW_BLUR_A = r"""
vec4 aurea_main(vec2 uv) {
    float q_r = max(spread * 0.16, 1.0);
    vec2 q_dir = fx_rot(vec2(1.0, 0.0), stretchRotation);
    vec4 q_c = fx_blur_tex(fxa, uv, q_r, 32);
    if (stretch > 0.5) {
        vec2 q_off = fx_uv(q_dir * spread * stretch * 0.004);
        q_c = q_c * 0.5
            + fx_blur_tex(fxa, uv + q_off, q_r, 16) * 0.25
            + fx_blur_tex(fxa, uv - q_off, q_r, 16) * 0.25;
    }
    return q_c;
}
"""
GLOW_BLUR_B = r"""
vec4 aurea_main(vec2 uv) {
    float q_r = max(spread * 0.42, 2.0);
    vec2 q_dir = fx_rot(vec2(1.0, 0.0), stretchRotation);
    vec4 q_c = fx_blur_tex(fxb, uv, q_r, 32);
    if (stretch > 0.5) {
        vec2 q_off = fx_uv(q_dir * spread * stretch * 0.010);
        q_c = q_c * 0.44
            + textureLod(fxb, uv + q_off, 0.0) * 0.28
            + textureLod(fxb, uv - q_off, 0.0) * 0.28;
    }
    return q_c;
}
"""
GLOW_COMBINE = r"""
vec3 lx_glow_combine(vec2 uv, vec3 q_reach, float q_ramp_on) {
    float q_w1 = 1.0;
    float q_w2 = pow(0.5, falloff);
    float q_w3 = pow(0.25, falloff);
    vec2 q_ab = fx_uv((uv - aberrationCenter) * aberration * 0.6);
    vec4 q_g1 = textureLod(fxa, uv, 0.0);
    vec4 q_g2 = textureLod(fxb, uv, 0.0);
    vec4 q_g3 = textureLod(fxc, uv, 0.0);
    vec3 q_glow = q_g1.rgb * q_w1 + q_g2.rgb * q_w2 + q_g3.rgb * q_w3;
    if (aberration > 0.01) {
        vec3 q_abr;
        q_abr.r = textureLod(fxb, uv + q_ab, 0.0).r;
        q_abr.g = q_g2.g;
        q_abr.b = textureLod(fxb, uv - q_ab, 0.0).b;
        q_glow = mix(q_glow, q_abr * (q_w1 + q_w2 + q_w3) * 0.8,
                     clamp(aberration * 0.04, 0.0, 0.85));
    }
    q_glow *= q_reach;
    q_glow = lx_sat(q_glow, glowSaturation * 0.01);
    q_glow *= vec3(1.0 + temperature * 0.003, 1.0,
                   1.0 - temperature * 0.003);
    q_glow = pow(max(q_glow, vec3(0.0)), vec3(glowGamma));
    return q_glow * intensity * 0.01;
}
vec4 lx_glow_finish(vec2 uv, vec3 q_glow) {
    vec4 q_src = fx_src(uv);
    vec4 q_st = fx_straight(q_src);
    vec3 q_core = q_st.rgb * coreAmount * 0.01;
    int q_comp = int(floor(composite + 0.5));
    vec3 q_col;
    float q_a;
    if (q_comp == 3) {
        q_col = q_glow;
        q_a = clamp(max(q_glow.r, max(q_glow.g, q_glow.b)), 0.0, 1.0);
    } else if (q_comp == 1) {
        q_col = q_core * sourceOpacity * 0.01 + q_glow;
        q_a = q_st.a;
    } else if (q_comp == 2) {
        vec3 q_base = q_core * sourceOpacity * 0.01;
        q_col = q_base + q_glow - q_base * clamp(q_glow, 0.0, 1.0);
        q_a = q_st.a;
    } else {
        q_col = q_core * sourceOpacity * 0.01 + q_glow;
        q_a = max(q_st.a,
                  clamp(max(q_glow.r, max(q_glow.g, q_glow.b)),
                        0.0, 1.0));
    }
    if (edgeFade > 0.5) {
        vec2 q_e = smoothstep(vec2(0.0), vec2(edgeFade * 0.01), uv)
                 * smoothstep(vec2(1.0), vec2(1.0 - edgeFade * 0.01), uv);
        q_col = mix(q_st.rgb, q_col, q_e.x * q_e.y);
    }
    return fx_out(vec4(max(q_col, vec3(0.0)), clamp(q_a, 0.0, 1.0)));
}
"""

GLOW_CORE = [
    F("intensity", "Intensity (%)", 100, 0, 600),
    F("threshold", "Threshold (%)", 32, 0, 100),
    F("spread", "Spread / Smoothness (px)", 340, 4, 1600),
    F("falloff", "Falloff (1 = inverse square)", 1.0, 0, 3),
    F("tintStrength", "Tint Strength (%)", 0, 0, 100),
    C("tintColor", "Tint Colour", "#FF9A47"),
    F("vibrance", "Vibrance (%)", 112, 0, 300),
    F("aberration", "Chromatic Aberration", 0, 0, 60),
    P("aberrationCenter", "Aberration Centre", [0.5, 0.5]),
    F("stretch", "Stretch Highlights (%)", 0, 0, 300),
    A("stretchRotation", "Stretch Rotation", 0),
    F("flickerIntensity", "Flicker Intensity (%)", 0, 0, 100),
    F("flickersPerSecond", "Flickers Per Second", 9, 0, 40),
    E("glowSource", "Glow Source",
      ["Colour", "Luminance", "Alpha", "Colourful Pixels"], 0),
    F("softKnee", "Threshold Softness (%)", 38, 0, 100),
    F("thresholdGamma", "Threshold Gamma", 1.0, 0.3, 3),
    F("highlightBoost", "Highlight Boost (%)", 100, 0, 500),
    F("glowSaturation", "Glow Saturation (%)", 100, 0, 300),
    F("glowGamma", "Glow Gamma", 1.0, 0.3, 3),
    F("temperature", "Glow Temperature (%)", 0, -100, 100),
    F("coreAmount", "Core (%)", 100, 0, 300),
    F("sourceOpacity", "Source Opacity (%)", 100, 0, 100),
    E("composite", "Composite",
      ["Over Source", "Add", "Screen", "Glow Only"], 0),
    F("edgeFade", "Edge Fade (%)", 0, 0, 50),
    I("seed", "Random Seed", 0, 0, 9999),
]

PLUGINS.append(plug(
    "crates-easy-glow", "Crates Easy Glow", "ProductionCrate Light",
    "One-step physically based glow that spreads across the whole "
    "frame with inverse-square falloff: intensity, threshold, "
    "tint, vibrance, aberration and anamorphic stretch.",
    GLOW_CORE + [
        F("haloSoftness", "Halo Softness (%)", 50, 0, 100),
        F("innerGlow", "Inner Glow (%)", 35, 0, 200),
        F("outerGlow", "Outer Glow (%)", 65, 0, 200),
        F("shadowGlow", "Shadow Glow (%)", 0, 0, 200),
        F("highlightGlow", "Highlight Glow (%)", 100, 0, 300),
        A("haloHue", "Halo Hue Rotate", 0),
        F("haloDesat", "Halo Desaturate (%)", 0, 0, 100),
    ],
    [
        preset("Default"),
        preset("Sunset", tintStrength=72, tintColor="#FF7A2E",
               intensity=125),
        preset("Retro", aberration=18, intensity=82, threshold=24,
               vibrance=78),
        preset("Colourful", glowSource=3, vibrance=165, intensity=135),
        preset("Streaks", stretch=190, stretchRotation=90, intensity=120),
        preset("Soft Bloom", threshold=18, spread=520, intensity=72,
               softKnee=70),
        preset("Neon Pop", threshold=42, intensity=185, vibrance=175,
               spread=260),
        preset("Tight Hot Core", spread=120, intensity=150, coreAmount=135,
               threshold=48),
        preset("Whole Frame Haze", spread=1100, intensity=58,
               threshold=10, falloff=0.55),
        preset("Flickering Light", flickerIntensity=48,
               flickersPerSecond=13, intensity=130),
        preset("Cold Blue", tintStrength=64, tintColor="#4D9FFF",
               temperature=-55),
        preset("Anamorphic Blue", stretch=230, stretchRotation=90,
               tintStrength=58, tintColor="#3D7BFF", aberration=10),
        preset("Glow Only", composite=3, intensity=140),
        preset("Candle Warmth", tintStrength=55, tintColor="#FFB347",
               flickerIntensity=22, flickersPerSecond=6, spread=300),
    ],
    [dict(scale=0.5, target="fxa", body=GLOW_EXTRACT),
     dict(scale=0.25, target="fxb", inputs=["fxa"], body=GLOW_BLUR_A),
     dict(scale=0.125, target="fxc", inputs=["fxb"], body=GLOW_BLUR_B),
     dict(inputs=["fxa", "fxb", "fxc"], body=GLOW_COMBINE + r"""
vec4 lx_effect_main(vec2 uv) {
    vec3 q_reach = vec3(0.55 + innerGlow * 0.01,
                        0.75 + haloSoftness * 0.005,
                        0.35 + outerGlow * 0.01);
    vec3 q_glow = lx_glow_combine(uv, q_reach, 0.0);
    float q_src_luma = fx_luma(fx_src(uv).rgb);
    q_glow *= mix(shadowGlow * 0.01 + 0.35, highlightGlow * 0.01,
                  clamp(q_src_luma * 1.6, 0.0, 1.0));
    if (abs(haloHue) > 0.001) q_glow = lx_hue(q_glow, haloHue);
    q_glow = lx_sat(q_glow, 1.0 - haloDesat * 0.01);
    return lx_glow_finish(uv, q_glow);
}
""")],
    420))

PLUGINS.append(plug(
    "crates-glow", "Crates Glow", "ProductionCrate Light",
    "Full glow engine: inverse-square octaves with per-channel "
    "reach, a colour ramp by distance, atmosphere haze, source and "
    "mask layers, lens dirt and filmic highlights.",
    GLOW_CORE + [
        F("reachR", "Red Reach (%)", 100, 0, 300),
        F("reachG", "Green Reach (%)", 100, 0, 300),
        F("reachB", "Blue Reach (%)", 100, 0, 300),
        B("rampOn", "Colour Ramp By Distance", False),
        C("rampInner", "Ramp Inner Colour", "#FFFFFF"),
        C("rampMid", "Ramp Middle Colour", "#FF9A47"),
        C("rampOuter", "Ramp Outer Colour", "#5B3BFF"),
        F("rampBias", "Ramp Bias", 0, -2, 2),
        F("hazeAmount", "Atmosphere Haze (%)", 0, 0, 200),
        C("hazeColor", "Haze Colour", "#CFE4FF"),
        L("glowLayer", "Glow Source Layer"),
        F("glowLayerMix", "Source Layer Mix (%)", 100, 0, 100),
        L("maskLayer", "Glow Mask Layer"),
        B("maskInvert", "Invert Mask", False),
        B("dirtOn", "Lens Dirt", False),
        F("dirtAmount", "Dirt Amount (%)", 80, 0, 200),
        F("dirtScale", "Dirt Scale (px)", 90, 12, 400),
        L("dirtLayer", "Dirt Layer"),
        B("filmic", "Filmic Highlights", False),
    ],
    [
        preset("Default"),
        preset("Realistic Light", threshold=38, spread=420, intensity=92,
               falloff=1.15),
        preset("Spectral Reach", reachR=170, reachG=100, reachB=55,
               intensity=130),
        preset("Sunset Ramp", rampOn=True, rampInner="#FFF3D6",
               rampMid="#FF7A2E", rampOuter="#7A1FA2", intensity=140),
        preset("Foggy Night", hazeAmount=85, hazeColor="#9FB8D8",
               spread=700, intensity=78),
        preset("Dirty Lens", dirtOn=True, dirtAmount=110, intensity=145),
        preset("Filmic HDR", filmic=True, intensity=165,
               highlightBoost=180),
        preset("Anamorphic Blue", stretch=240, stretchRotation=90,
               tintStrength=60, tintColor="#3D7BFF"),
        preset("Neon Tubes", threshold=45, vibrance=180, intensity=175,
               spread=240),
        preset("Warm Bloom", tintStrength=52, tintColor="#FFB347",
               threshold=22, spread=480),
        preset("Candle Flicker", flickerIntensity=38,
               flickersPerSecond=7, tintStrength=48,
               tintColor="#FF9A47"),
        preset("Ultraviolet Ramp", rampOn=True, rampInner="#FFFFFF",
               rampMid="#7AD7FF", rampOuter="#B04DFF", rampBias=0.6),
        preset("Masked Glow", intensity=150, threshold=28),
        preset("Glow Only", composite=3, intensity=150),
    ],
    [dict(scale=0.5, target="fxa", body=r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_src(uv);
    if (glowLayer_connected) {
        vec4 q_layer = textureLod(glowLayer, uv, 0.0);
        q_src = mix(q_src, q_layer, glowLayerMix * 0.01);
    }
    vec4 q_st = fx_straight(q_src);
    int q_mode = int(floor(glowSource + 0.5));
    vec3 q_col = q_st.rgb;
    float q_key;
    if (q_mode == 1) {
        q_key = fx_luma(q_col);
        q_col = vec3(q_key);
    } else if (q_mode == 2) {
        q_key = q_st.a;
        q_col = q_col * q_st.a;
    } else if (q_mode == 3) {
        vec3 q_hsv = fx_rgb2hsv(max(q_col, vec3(0.0)));
        q_key = fx_luma(q_col) * q_hsv.y;
    } else {
        q_key = fx_luma(q_col);
    }
    float q_th = threshold * 0.01;
    float q_soft = max(softKnee * 0.01, 0.001);
    float q_k = smoothstep(q_th - q_soft, q_th + q_soft, q_key);
    q_k = pow(q_k, 1.0 / max(thresholdGamma, 0.05));
    q_col = lx_sat(q_col, vibrance * 0.01);
    q_col = mix(q_col, tintColor.rgb * max(fx_luma(q_col), 0.0),
                tintStrength * 0.01);
    float q_flick = 1.0 + flickerIntensity * 0.01
        * lx_tnoise(aurea.time.x * flickersPerSecond, float(seed));
    return vec4(max(q_col, vec3(0.0)) * q_k * q_flick
                * highlightBoost * 0.01, q_k * q_st.a);
}
"""),
     dict(scale=0.25, target="fxb", inputs=["fxa"], body=GLOW_BLUR_A),
     dict(scale=0.125, target="fxc", inputs=["fxb"], body=GLOW_BLUR_B),
     dict(inputs=["fxa", "fxb", "fxc"], body=GLOW_COMBINE + r"""
vec4 lx_effect_main(vec2 uv) {
    vec3 q_reach = vec3(reachR, reachG, reachB) * 0.01;
    vec3 q_glow = lx_glow_combine(uv, q_reach, rampOn > 0.5 ? 1.0 : 0.0);
    if (rampOn > 0.5) {
        float q_l = clamp(fx_luma(q_glow), 0.0, 1.5);
        float q_t = clamp(pow(q_l, 0.6 + rampBias * 0.25), 0.0, 1.0);
        vec3 q_ramp = q_t < 0.5
            ? mix(rampOuter.rgb, rampMid.rgb, q_t * 2.0)
            : mix(rampMid.rgb, rampInner.rgb, q_t * 2.0 - 1.0);
        q_glow = q_ramp * q_l;
    }
    if (hazeAmount > 0.5) {
        vec4 q_wide = textureLod(fxc, uv, 0.0);
        q_glow += hazeColor.rgb * fx_luma(q_wide.rgb)
                * hazeAmount * 0.006;
    }
    if (maskLayer_connected) {
        vec4 q_m = textureLod(maskLayer, uv, 0.0);
        float q_mask = max(q_m.a,
                           fx_luma(fx_straight(q_m).rgb) * q_m.a);
        if (maskInvert > 0.5) q_mask = 1.0 - q_mask;
        q_glow *= clamp(q_mask, 0.0, 1.0);
    }
    if (dirtOn > 0.5) {
        float q_dirt;
        if (dirtLayer_connected) {
            q_dirt = fx_luma(fx_straight(
                textureLod(dirtLayer, uv, 0.0)).rgb);
        } else {
            vec2 q_p = fx_px(uv) / max(dirtScale, 4.0);
            q_dirt = lx_fbm3(vec3(q_p, float(seed) + 1.0), 4, 0.6, 2.1);
            q_dirt = pow(clamp(q_dirt * 1.5 - 0.28, 0.0, 1.0), 2.2);
            float q_speck = step(0.965, fx_hash(floor(fx_px(uv) / 3.0)
                                                 + float(seed) + 1.0));
            q_dirt = max(q_dirt, q_speck * 0.8);
        }
        q_glow *= 1.0 + q_dirt * dirtAmount * 0.012;
    }
    if (filmic > 0.5) {
        q_glow = lx_tonemap(q_glow, 0.55);
    }
    return lx_glow_finish(uv, q_glow);
}
""")],
    420))

# =====================================================================
# 11. Crates FidelityFX Upscale - honest spatial reconstruction +
#     contrast-adaptive sharpening (NOT AMD FSR; see research notes).
# =====================================================================
PLUGINS.append(plug(
    "crates-fidelityfx-upscale", "Crates FidelityFX Upscale",
    "ProductionCrate Sharpen",
    "Edge-directed spatial reconstruction for footage scaled up "
    "from a lower input scale, plus contrast-adaptive sharpening "
    "with halo and noise limiting. Not AMD FSR.",
    [
        E("qualityPreset", "Quality Preset",
          ["Custom", "Ultra Quality (77%)", "Quality (67%)",
           "Balanced (58%)", "Performance (50%)",
           "Ultra Performance (33%)"], 0),
        F("inputScale", "Input Scale (%)", 67, 20, 100),
        F("edgeAdaptivity", "Edge Adaptivity (%)", 100, 0, 200),
        F("kernelLength", "Kernel Length", 1.0, 0.4, 2.5),
        F("deringing", "De-Ringing (%)", 85, 0, 100),
        F("sharpness", "Sharpness (%)", 62, 0, 200),
        F("sharpRadius", "Sharpen Radius (px)", 1.0, 0.4, 4),
        B("limitHalos", "Limit Halos", True),
        F("haloLimit", "Halo Limit (%)", 55, 0, 100),
        F("noiseLimit", "Noise Limit (%)", 45, 0, 100),
        F("detailBoost", "Detail Boost (%)", 25, 0, 200),
        F("textureBoost", "Texture Boost (%)", 15, 0, 200),
        F("edgeThreshold", "Edge Threshold (%)", 12, 0, 100),
        F("lumaSharp", "Luma Sharpen (%)", 100, 0, 200),
        F("chromaSharp", "Chroma Sharpen (%)", 55, 0, 200),
        F("denoiseAmt", "Pre-Denoise (%)", 12, 0, 100),
        F("deblockAmt", "De-Block (%)", 0, 0, 100),
        F("gradientReversal", "Gradient Reversal (%)", 60, 0, 100),
        F("anisotropy", "Anisotropy (%)", 80, 0, 100),
        F("reconstruction", "Reconstruction Mix (%)", 100, 0, 100),
        E("viewMode", "View",
          ["Result", "Sharpened Detail", "Edge Map", "Difference"], 0),
        F("microContrast", "Micro Contrast (%)", 100, 0, 300),
        F("edgeEnhance", "Edge Enhance (%)", 30, 0, 200),
        F("flatSmooth", "Flat Area Smoothing (%)", 20, 0, 100),
        F("chromaDenoise", "Chroma Denoise (%)", 25, 0, 100),
        F("upscaleBias", "Upscale Bias (%)", 0, -60, 60),
        F("sourceGamma", "Source Gamma", 1.0, 0.4, 2.5),
        F("outputGamma", "Output Gamma", 1.0, 0.4, 2.5),
        F("maskBlur", "Sharpen Mask Blur (%)", 35, 0, 100),
        B("preserveAlpha", "Preserve Alpha", True),
        I("seed", "Random Seed", 0, 0, 9999),
    ],
    [
        preset("Default"),
        preset("Sharpen Only", inputScale=100, sharpness=55),
        preset("Strong Sharpen", inputScale=100, sharpness=130,
               detailBoost=70),
        preset("Upscale From 77%", qualityPreset=1, sharpness=55),
        preset("Upscale From 67%", qualityPreset=2, sharpness=68),
        preset("Upscale From 58%", qualityPreset=3, sharpness=78),
        preset("Upscale From 50%", qualityPreset=4, sharpness=92,
               edgeAdaptivity=130),
        preset("Upscale From 33%", qualityPreset=5, sharpness=115,
               denoiseAmt=28),
        preset("Soft Detail Boost", inputScale=85, sharpness=38,
               noiseLimit=75, haloLimit=80),
        preset("Anime Lines", edgeAdaptivity=165, sharpness=95,
               chromaSharp=90, deringing=95),
        preset("Grainy Footage Safe", denoiseAmt=45, noiseLimit=85,
               sharpness=48),
        preset("Text And UI", inputScale=50, sharpness=105,
               edgeThreshold=6, lumaSharp=140),
        preset("Detail View", viewMode=1),
        preset("Edge Map View", viewMode=2),
    ],
    [dict(target="fxa", body=r"""
float lx_lanczos2(float q_x) {
    q_x = abs(q_x);
    if (q_x < 1e-4) return 1.0;
    if (q_x >= 2.0) return 0.0;
    float q_pi = 3.14159265;
    return sin(q_pi * q_x) * sin(q_pi * q_x * 0.5)
         / (q_pi * q_pi * q_x * q_x * 0.5);
}
float lx_input_scale() {
    int q_p = int(floor(qualityPreset + 0.5));
    if (q_p == 1) return 0.77;
    if (q_p == 2) return 0.67;
    if (q_p == 3) return 0.58;
    if (q_p == 4) return 0.50;
    if (q_p == 5) return 0.33;
    return inputScale * 0.01;
}
vec4 aurea_main(vec2 uv) {
    float q_scale = clamp(lx_input_scale(), 0.15, 1.0);
    vec2 q_px = fx_px(uv);
    vec2 q_low_px = q_px * q_scale;
    vec2 q_base = floor(q_low_px - 0.5) + 0.5;
    // Edge direction from the low-res gradient (structure tensor lite).
    vec2 q_o = fx_uv(vec2(1.0 / max(q_scale, 0.15)));
    float q_lc = fx_luma(fx_src(uv).rgb);
    float q_lx = fx_luma(fx_src(uv + vec2(q_o.x, 0.0)).rgb)
               - fx_luma(fx_src(uv - vec2(q_o.x, 0.0)).rgb);
    float q_ly = fx_luma(fx_src(uv + vec2(0.0, q_o.y)).rgb)
               - fx_luma(fx_src(uv - vec2(0.0, q_o.y)).rgb);
    vec2 q_grad = vec2(q_lx, q_ly);
    float q_gmag = length(q_grad);
    vec2 q_edge_dir = q_gmag > 1e-4
        ? vec2(-q_grad.y, q_grad.x) / q_gmag : vec2(1.0, 0.0);
    vec2 q_grad_dir = q_gmag > 1e-4 ? q_grad / q_gmag : vec2(0.0, 1.0);
    float q_edge_k = clamp(q_gmag * 3.2, 0.0, 1.0)
                   * edgeAdaptivity * 0.01;
    vec4 q_acc = vec4(0.0);
    float q_wsum = 0.0;
    vec4 q_min_c = vec4(1e3);
    vec4 q_max_c = vec4(-1e3);
    for (int q_j = -1; q_j <= 2; ++q_j) {
        for (int q_i = -1; q_i <= 2; ++q_i) {
            vec2 q_tap_low = q_base + vec2(float(q_i), float(q_j));
            vec2 q_tap_px = q_tap_low / q_scale;
            vec2 q_d = (q_px - q_tap_px) * q_scale;
            float q_along = dot(q_d, q_edge_dir);
            float q_across = dot(q_d, q_grad_dir);
            float q_stretch = mix(1.0, 0.45 + upscaleBias * 0.004, anisotropy * 0.01
                                  * clamp(q_edge_k, 0.0, 1.0));
            float q_w = lx_lanczos2(q_along * q_stretch
                                    / kernelLength)
                      * lx_lanczos2(q_across / kernelLength);
            vec4 q_c = fx_src(fx_uv(q_tap_px));
            if (abs(q_i) <= 1 && abs(q_j) <= 1) {
                q_min_c = min(q_min_c, q_c);
                q_max_c = max(q_max_c, q_c);
            }
            q_acc += q_c * q_w;
            q_wsum += q_w;
        }
    }
    vec4 q_recon = q_acc / max(q_wsum, 1e-4);
    vec4 q_clamped = clamp(q_recon, q_min_c, q_max_c);
    q_recon = mix(q_recon, q_clamped, deringing * 0.01);
    // Gradient-reversal sharpening of the reconstruction itself.
    float q_rev = gradientReversal * 0.01 * clamp(q_gmag * 2.4, 0.0, 1.0);
    q_recon.rgb += (q_recon.rgb - fx_src(uv).rgb) * q_rev * 0.6;
    if (denoiseAmt > 0.5 || deblockAmt > 0.5) {
        vec4 q_blur = fx_blur_src(uv, 1.6 + deblockAmt * 0.03, 16);
        float q_flat = 1.0 - clamp(q_gmag * 4.0, 0.0, 1.0);
        q_recon = mix(q_recon, q_blur,
                      (denoiseAmt * 0.01 * q_flat
                       + deblockAmt * 0.005) * 0.7);
    }
    q_recon.a = fx_src(uv).a;
    return mix(fx_src(uv), q_recon, reconstruction * 0.01);
}
"""),
     dict(inputs=["fxa"], body=r"""
vec4 lx_effect_main(vec2 uv) {
    vec4 q_c = textureLod(fxa, uv, 0.0);
    vec2 q_o = fx_uv(vec2(sharpRadius));
    vec4 q_n = textureLod(fxa, uv + vec2(0.0, -q_o.y), 0.0);
    vec4 q_s = textureLod(fxa, uv + vec2(0.0, q_o.y), 0.0);
    vec4 q_w = textureLod(fxa, uv + vec2(-q_o.x, 0.0), 0.0);
    vec4 q_e = textureLod(fxa, uv + vec2(q_o.x, 0.0), 0.0);
    vec4 q_diag = textureLod(fxa, uv + q_o, 0.0)
                + textureLod(fxa, uv - q_o, 0.0)
                + textureLod(fxa, uv + vec2(q_o.x, -q_o.y), 0.0)
                + textureLod(fxa, uv + vec2(-q_o.x, q_o.y), 0.0);
    vec3 q_avg = (q_n.rgb + q_s.rgb + q_w.rgb + q_e.rgb) * 0.25;
    vec3 q_avg_d = q_diag.rgb * 0.25;
    vec3 q_detail = q_c.rgb - q_avg;
    vec3 q_detail_d = q_c.rgb - q_avg_d;
    float q_contrast = max(max(abs(q_detail.r), abs(q_detail.g)),
                           abs(q_detail.b));
    // Contrast-adaptive weight: strong local contrast sharpens less,
    // flat/noisy areas are limited by the noise gate.
    float q_adapt = 1.0 / (1.0 + q_contrast * 6.0);
    float q_gate = smoothstep(edgeThreshold * 0.002,
                              edgeThreshold * 0.002 + 0.05, q_contrast);
    q_gate = mix(1.0, q_gate, noiseLimit * 0.01);
    float q_amt = sharpness * 0.01 * mix(0.35, 1.0, q_adapt) * q_gate;
    vec3 q_detail_mix = mix(q_detail, q_detail_d, maskBlur * 0.01);
    vec3 q_sharp = q_c.rgb
        + q_detail_mix * q_amt * (0.7 + detailBoost * 0.01)
          * microContrast * 0.01
        + q_detail_d * q_amt * textureBoost * 0.005
        + q_detail * edgeEnhance * 0.01 * q_gate * 0.35;
    float q_flat = 1.0 - clamp(q_contrast * 7.0, 0.0, 1.0);
    q_sharp = mix(q_sharp, q_avg, flatSmooth * 0.01 * q_flat * 0.6);
    vec3 q_sharp_hsv = fx_rgb2hsv(max(q_sharp, vec3(0.0)));
    q_sharp_hsv.y *= 1.0 - chromaDenoise * 0.01 * q_flat * 0.7;
    q_sharp = fx_hsv2rgb(q_sharp_hsv);
    float q_luma_d = fx_luma(q_sharp) - fx_luma(q_c.rgb);
    vec3 q_chroma_d = (q_sharp - q_c.rgb) - vec3(q_luma_d);
    q_sharp = q_c.rgb + vec3(q_luma_d) * lumaSharp * 0.01
            + q_chroma_d * chromaSharp * 0.01;
    if (limitHalos > 0.5) {
        vec3 q_lo = min(min(q_n.rgb, q_s.rgb), min(q_w.rgb, q_e.rgb));
        vec3 q_hi = max(max(q_n.rgb, q_s.rgb), max(q_w.rgb, q_e.rgb));
        vec3 q_range = q_hi - q_lo;
        vec3 q_clamped = clamp(q_sharp,
            q_lo - q_range * (1.0 - haloLimit * 0.01),
            q_hi + q_range * (1.0 - haloLimit * 0.01));
        q_sharp = q_clamped;
    }
    int q_view = int(floor(viewMode + 0.5));
    if (q_view == 1) {
        vec3 q_d = q_detail * 4.0 + 0.5;
        return fx_out(vec4(clamp(q_d, 0.0, 1.0), 1.0));
    }
    if (q_view == 2) {
        return fx_out(vec4(vec3(clamp(q_contrast * 5.0, 0.0, 1.0)),
                           1.0));
    }
    if (q_view == 3) {
        vec3 q_d = abs(q_sharp - fx_src(uv).rgb) * 3.0;
        return fx_out(vec4(clamp(q_d, 0.0, 1.0), 1.0));
    }
    q_sharp = pow(max(q_sharp, vec3(0.0)),
                  vec3(outputGamma / max(sourceGamma, 0.05)));
    q_sharp += (fx_hash(fx_px(uv) + float(seed)) - 0.5) * 0.0004;
    float q_out_a = preserveAlpha > 0.5 ? fx_src(uv).a : q_c.a;
    return vec4(max(q_sharp, vec3(0.0)), q_out_a);
}
""")],
    16))

# =====================================================================
# 12. Crates Final Grain - film stocks, per-channel grain, luminance
#     blending, specks/dirt/hair, time stepping.
# =====================================================================
PLUGINS.append(plug(
    "crates-final-grain", "Crates Final Grain",
    "ProductionCrate Stylize",
    "Photorealistic film grain in one click: stock presets, "
    "per-channel grain size and intensity, shadow/midtone/highlight "
    "response, plus procedural specks, dirt and hair.",
    [
        E("stock", "Film Stock",
          ["Custom", "Fine 50 Daylight", "250 Daylight",
           "500 Tungsten", "65mm Fine", "16mm Modern", "16mm Pushed",
           "Super 8", "Sensor Noise"], 2),
        F("stockIntensity", "Stock Intensity (%)", 100, 0, 300),
        F("amount", "Amount (Custom)", 34, 0, 200),
        F("colorAmount", "Colour Grain (%)", 42, 0, 100),
        F("shadowsAmt", "Shadows (%)", 88, 0, 200),
        F("midsAmt", "Midtones (%)", 100, 0, 200),
        F("highlightsAmt", "Highlights (%)", 46, 0, 200),
        F("grainSizePx", "Grain Size (px)", 1.35, 0.4, 8),
        F("sizeR", "Red Grain Size (%)", 100, 30, 300),
        F("sizeG", "Green Grain Size (%)", 92, 30, 300),
        F("sizeB", "Blue Grain Size (%)", 118, 30, 300),
        F("intensityR", "Red Grain Intensity (%)", 100, 0, 300),
        F("intensityG", "Green Grain Intensity (%)", 96, 0, 300),
        F("intensityB", "Blue Grain Intensity (%)", 122, 0, 300),
        F("softness", "Grain Softness (%)", 38, 0, 100),
        F("clumping", "Grain Clumping (%)", 24, 0, 100),
        B("animated", "Animated", True),
        F("grainRate", "Grain Rate (fps)", 24, 1, 60),
        F("timeStepping", "Time Stepping (frames)", 1, 1, 30),
        F("specks", "Specks (%)", 0, 0, 100),
        F("dirt", "Dirt (%)", 0, 0, 100),
        F("hair", "Hair (%)", 0, 0, 100),
        F("halation", "Halation (%)", 0, 0, 200),
        C("halationColor", "Halation Colour", "#FF3B1F"),
        F("halationRadius", "Halation Radius (px)", 22, 2, 120),
        F("gateWeave", "Gate Weave (px)", 0, 0, 8),
        B("showGrain", "Show Grain Only", False),
        F("grainContrast", "Grain Contrast", 1.0, 0.3, 3),
        C("shadowTint", "Shadow Tint Colour", "#2A1E3A"),
        F("shadowTintAmt", "Shadow Tint (%)", 0, 0, 100),
        I("seed", "Random Seed", 0, 0, 9999),
    ],
    [
        preset("Default"),
        preset("Fine 50 Daylight", stock=1),
        preset("500 Tungsten", stock=3),
        preset("65mm Fine", stock=4, stockIntensity=85),
        preset("16mm Modern", stock=5),
        preset("16mm Pushed", stock=6, stockIntensity=130),
        preset("Super 8", stock=7, gateWeave=1.6, specks=18),
        preset("Sensor Noise", stock=8),
        preset("Animated Grit", stock=6, specks=35, dirt=30, hair=22,
               timeStepping=4),
        preset("Archive Damage", stock=7, specks=70, dirt=65, hair=55,
               timeStepping=9, gateWeave=2.4),
        preset("Heavy Mono Custom", stock=0, amount=78, colorAmount=0,
               grainSizePx=2.1),
        preset("Halation Glow", stock=3, halation=85,
               halationRadius=34),
        preset("Blue Channel Heavy", stock=0, amount=48, intensityB=210,
               sizeB=170, colorAmount=80),
        preset("Grain Plate", showGrain=True, stock=0, amount=60),
    ],
    [dict(scale=0.5, target="fxa", body=r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_c = fx_src(uv);
    vec4 q_b = fx_bright(q_c, 0.55, 0.35);
    return fx_blur_src(uv, halationRadius, 24) * 0.4 + q_b * 0.6;
}
"""),
     dict(inputs=["fxa"], body=r"""
vec3 lx_stock_params() {
    // amount, size multiplier, colour amount per stock (own values).
    int q_s = int(floor(stock + 0.5));
    if (q_s == 1) return vec3(14.0, 0.75, 30.0);
    if (q_s == 2) return vec3(30.0, 1.0, 42.0);
    if (q_s == 3) return vec3(46.0, 1.15, 55.0);
    if (q_s == 4) return vec3(10.0, 0.65, 24.0);
    if (q_s == 5) return vec3(58.0, 1.45, 48.0);
    if (q_s == 6) return vec3(88.0, 1.7, 62.0);
    if (q_s == 7) return vec3(105.0, 2.2, 70.0);
    if (q_s == 8) return vec3(38.0, 0.55, 85.0);
    return vec3(amount, 1.0, colorAmount);
}
float lx_grain_cell(vec2 q_px, float q_size, float q_frame,
                    float q_chan) {
    vec2 q_cell = floor(q_px / max(q_size, 0.2));
    float q_h = fx_hash(q_cell + vec2(float(seed) + q_chan * 19.7,
                                      q_frame * 13.13 + q_chan));
    if (softness > 0.5) {
        vec2 q_f = fract(q_px / max(q_size, 0.2));
        float q_h2 = fx_hash(q_cell + vec2(1.0, 0.0)
                             + vec2(float(seed) + q_chan * 19.7,
                                    q_frame * 13.13 + q_chan));
        float q_h3 = fx_hash(q_cell + vec2(0.0, 1.0)
                             + vec2(float(seed) + q_chan * 19.7,
                                    q_frame * 13.13 + q_chan));
        float q_h4 = fx_hash(q_cell + vec2(1.0, 1.0)
                             + vec2(float(seed) + q_chan * 19.7,
                                    q_frame * 13.13 + q_chan));
        vec2 q_u = q_f * q_f * (3.0 - 2.0 * q_f);
        float q_smooth = mix(mix(q_h, q_h2, q_u.x),
                             mix(q_h3, q_h4, q_u.x), q_u.y);
        q_h = mix(q_h, q_smooth, softness * 0.01);
    }
    if (clumping > 0.5) {
        float q_clump = lx_fbm3(vec3(q_px * 0.012, q_frame * 0.7
                                     + float(seed)), 3, 0.55, 2.1);
        q_h = mix(q_h, q_h * (0.35 + q_clump * 1.5),
                  clumping * 0.01);
    }
    return q_h - 0.5;
}
vec4 lx_effect_main(vec2 uv) {
    float q_frame = 0.0;
    if (animated > 0.5) {
        q_frame = floor(aurea.time.x * grainRate
                        / max(timeStepping, 1.0));
    }
    vec2 q_px = fx_px(uv);
    vec2 q_weave = vec2(0.0);
    if (gateWeave > 0.01) {
        q_weave = vec2(lx_tnoise(aurea.time.x * 3.0, float(seed)),
                       lx_tnoise(aurea.time.x * 2.6, float(seed) + 5.0))
                * gateWeave;
    }
    vec4 q_src = fx_src(fx_uv(q_px + q_weave));
    vec4 q_st = fx_straight(q_src);
    vec3 q_sp = lx_stock_params();
    float q_amt = q_sp.x * stockIntensity * 0.01;
    if (int(floor(stock + 0.5)) == 0) q_amt = amount;
    float q_size = grainSizePx * q_sp.y;
    float q_color_amt = int(floor(stock + 0.5)) == 0
        ? colorAmount : q_sp.z;
    float q_mono = lx_grain_cell(q_px, q_size, q_frame, 0.0);
    vec3 q_chan = vec3(
        lx_grain_cell(q_px, q_size * sizeR * 0.01, q_frame, 1.0)
            * intensityR * 0.01,
        lx_grain_cell(q_px, q_size * sizeG * 0.01, q_frame, 2.0)
            * intensityG * 0.01,
        lx_grain_cell(q_px, q_size * sizeB * 0.01, q_frame, 3.0)
            * intensityB * 0.01);
    vec3 q_grain = mix(vec3(q_mono), q_chan, q_color_amt * 0.01);
    float q_luma = clamp(fx_luma(q_st.rgb), 0.0, 1.0);
    float q_shadow_w = pow(1.0 - q_luma, 2.0);
    float q_high_w = pow(q_luma, 2.0);
    float q_mid_w = clamp(1.0 - q_shadow_w - q_high_w, 0.0, 1.0);
    float q_response = (shadowsAmt * q_shadow_w + midsAmt * q_mid_w
                        + highlightsAmt * q_high_w) * 0.01;
    q_grain = sign(q_grain) * pow(abs(q_grain) * 2.0, vec3(grainContrast))
            * 0.5;
    vec3 q_col = q_st.rgb + q_grain * q_amt * 0.0042 * q_response
               * (0.45 + 0.55 * (1.0 - q_luma * 0.6));
    if (shadowTintAmt > 0.5) {
        q_col = mix(q_col, shadowTint.rgb
                    * (0.25 + q_luma), shadowTintAmt * 0.01
                    * q_shadow_w);
    }
    if (halation > 0.5) {
        vec4 q_halo = textureLod(fxa, uv, 0.0);
        q_col += halationColor.rgb * fx_luma(q_halo.rgb)
               * halation * 0.0035;
    }
    float q_damage_frame = floor(q_frame / max(timeStepping, 1.0));
    if (specks > 0.5) {
        vec2 q_cell = floor(q_px / 2.0);
        float q_h = fx_hash(q_cell + vec2(float(seed) * 3.1,
                                          q_damage_frame * 7.7));
        float q_speck = step(1.0 - specks * 0.00045, q_h);
        q_col = mix(q_col, vec3(step(0.5, fract(q_h * 13.0))),
                    q_speck * 0.85);
    }
    if (dirt > 0.5) {
        float q_d = lx_fbm3(vec3(q_px * 0.006,
                                 q_damage_frame * 0.9 + float(seed)),
                            4, 0.6, 2.1);
        float q_dirt = smoothstep(0.78 - dirt * 0.002, 0.95, q_d);
        q_col *= 1.0 - q_dirt * 0.55;
    }
    if (hair > 0.5) {
        vec2 q_hp = q_px * vec2(0.004, 0.09);
        float q_hair_noise = lx_noise3(vec3(q_hp.x * 14.0, q_hp.y,
                                            q_damage_frame
                                            + float(seed)));
        float q_hair = smoothstep(0.93 - hair * 0.0012, 0.995,
                                  q_hair_noise);
        q_col *= 1.0 - q_hair * 0.7;
    }
    if (showGrain > 0.5) {
        q_col = vec3(0.5) + q_grain * q_amt * 0.01;
        return fx_out(vec4(clamp(q_col, 0.0, 1.0), 1.0));
    }
    return fx_out(vec4(max(q_col, vec3(0.0)), q_st.a));
}
""")],
    32))

# =====================================================================
# 13. Crates Glass - shape from texture-layer alpha, background
#     refracted through bevelled glass (vendor workflow).
# =====================================================================
PLUGINS.append(plug(
    "crates-glass", "Crates Glass", "ProductionCrate Stylize",
    "One-click liquid glass: a shape layer's alpha becomes bevelled "
    "glass refracting the background with blur, dispersion, "
    "absorption, reflections and rim light.",
    [
        L("shapeLayer", "Shape / Texture Layer (alpha)"),
        F("bevelWidth", "Bevel Width (px)", 26, 1, 160),
        F("bevelDepth", "Bevel Depth (%)", 100, 0, 300),
        E("bevelProfile", "Bevel Profile",
          ["Rounded", "Chisel", "Soft Dome", "Flat Pane"], 0),
        F("roundness", "Roundness (%)", 62, 0, 100),
        F("smoothing", "Shape Smoothing (px)", 5, 0, 48),
        F("displacement", "Displacement (px)", 34, -160, 160),
        F("ior", "Index Of Refraction", 1.45, 1.0, 2.4),
        F("thickness", "Thickness (px)", 42, 0, 240),
        F("frostBlur", "Frost Blur (px)", 7, 0, 80),
        F("aberration", "Chromatic Aberration", 16, 0, 100),
        C("absorptionColor", "Absorption Colour", "#BFE8D8"),
        F("absorption", "Absorption (%)", 26, 0, 100),
        C("tintColor", "Glass Tint", "#E8F6FF"),
        F("tintAmt", "Tint (%)", 18, 0, 100),
        F("reflection", "Reflection (%)", 55, 0, 200),
        C("envTop", "Environment Top Colour", "#DFF2FF"),
        C("envBottom", "Environment Bottom Colour", "#243447"),
        A("lightAngle", "Light Direction", -45),
        {"id": "lightHeight", "type": "angle", "label": "Light Height",
         "default": 42, "min": 0, "max": 90},
        C("lightColor", "Light Colour", "#FFFFFF"),
        F("specular", "Specular (%)", 85, 0, 300),
        F("gloss", "Glossiness (%)", 72, 0, 100),
        F("rimLight", "Rim Light (%)", 62, 0, 200),
        C("rimColor", "Rim Colour", "#FFFFFF"),
        F("shading", "Shading (%)", 38, 0, 100),
        F("innerShadow", "Inner Shadow (%)", 30, 0, 100),
        F("dropShadow", "Drop Shadow (%)", 22, 0, 100),
        A("shadowAngle", "Shadow Direction", 135),
        F("shadowDistance", "Shadow Distance (px)", 14, 0, 120),
        B("onlyForeground", "Only Foreground", False),
        F("opacity", "Glass Opacity (%)", 100, 0, 100),
        I("seed", "Random Seed", 0, 0, 9999),
    ],
    [
        preset("Default"),
        preset("Liquid Glass", bevelWidth=38, roundness=88, frostBlur=3,
               displacement=46, rimLight=95),
        preset("Liquid Glass Macro", bevelWidth=80, displacement=80,
               thickness=90, aberration=30),
        preset("Frosted Widget", frostBlur=26, bevelWidth=30,
               reflection=35, tintAmt=30),
        preset("Bubble", bevelProfile=2, roundness=100, bevelWidth=60,
               aberration=55, absorption=8),
        preset("Diamond", bevelProfile=1, ior=2.1, displacement=70,
               aberration=80, specular=160),
        preset("Rimlight", rimLight=170, frostBlur=18, shading=55,
               innerShadow=45),
        preset("Emerald", absorptionColor="#0E7A4D", absorption=72,
               tintColor="#BFF5D8"),
        preset("Blue Tinted", absorptionColor="#1D6FD8", absorption=55,
               envTop="#BFE0FF"),
        preset("Flat Pane", bevelProfile=3, bevelWidth=8, displacement=10,
               frostBlur=2),
        preset("Rainbow Prism", aberration=100, displacement=60,
               ior=1.7),
        preset("Smoked Glass", absorptionColor="#20242A", absorption=68,
               reflection=80, opacity=92),
        preset("Gel Candy", bevelProfile=2, absorptionColor="#FF5A9E",
               absorption=48, rimLight=110, gloss=90),
        preset("Glass Only", onlyForeground=True, dropShadow=0),
    ],
    [dict(scale=0.5, target="fxa", body=r"""
vec4 aurea_main(vec2 uv) {
    float q_shape = shapeLayer_connected
        ? textureLod(shapeLayer, uv, 0.0).a
        : fx_src(uv).a;
    vec4 q_bg = fx_blur_src(uv, max(frostBlur, 0.5), 24);
    float q_blur_shape = q_shape;
    float q_r = max(bevelWidth * 0.5 + smoothing, 1.0);
    vec4 q_sum = vec4(0.0);
    float q_w = 0.0;
    for (int q_i = 0; q_i < 24; ++q_i) {
        float q_t = (float(q_i) + 0.5) / 24.0;
        float q_a = float(q_i) * 2.39996323;
        vec2 q_off = fx_uv(vec2(cos(q_a), sin(q_a)) * q_r * sqrt(q_t));
        vec2 q_suv = uv + q_off;
        float q_s = shapeLayer_connected
            ? textureLod(shapeLayer, q_suv, 0.0).a
            : fx_src(q_suv).a;
        float q_weight = exp(-2.0 * q_t);
        q_sum += vec4(q_s) * q_weight;
        q_w += q_weight;
    }
    q_blur_shape = q_sum.x / max(q_w, 1e-4);
    return vec4(q_bg.rgb, q_blur_shape);
}
"""),
     dict(scale=0.5, target="fxb", inputs=["fxa"], body=r"""
vec4 aurea_main(vec2 uv) {
    return fx_blur_tex(fxa, uv, max(bevelWidth * 0.35, 1.0), 24);
}
"""),
     dict(inputs=["fxa", "fxb"], body=r"""
vec4 lx_effect_main(vec2 uv) {
    vec4 q_bg_src = fx_src(uv);
    vec4 q_bg_st = fx_straight(q_bg_src);
    float q_shape = shapeLayer_connected
        ? textureLod(shapeLayer, uv, 0.0).a
        : q_bg_src.a;
    vec4 q_a = textureLod(fxa, uv, 0.0);
    vec4 q_b = textureLod(fxb, uv, 0.0);
    float q_height_raw = mix(q_a.a, q_b.a, 0.55);
    int q_profile = int(floor(bevelProfile + 0.5));
    float q_height;
    if (q_profile == 1) q_height = clamp(q_height_raw * 1.9 - 0.25,
                                         0.0, 1.0);
    else if (q_profile == 2) q_height = sin(clamp(q_height_raw, 0.0, 1.0)
                                            * 1.5707963);
    else if (q_profile == 3) q_height = smoothstep(0.32, 0.52,
                                                   q_height_raw);
    else q_height = pow(clamp(q_height_raw, 0.0, 1.0),
                        mix(1.6, 0.55, roundness * 0.01));
    vec2 q_o = fx_uv(vec2(max(bevelWidth * 0.08, 1.0)));
    float q_hl = textureLod(fxb, uv - vec2(q_o.x, 0.0), 0.0).a;
    float q_hr = textureLod(fxb, uv + vec2(q_o.x, 0.0), 0.0).a;
    float q_hu = textureLod(fxb, uv - vec2(0.0, q_o.y), 0.0).a;
    float q_hd = textureLod(fxb, uv + vec2(0.0, q_o.y), 0.0).a;
    vec2 q_grad = vec2(q_hr - q_hl, q_hd - q_hu)
                * bevelDepth * 0.01 * 2.6;
    vec3 q_nrm = normalize(vec3(-q_grad.x, -q_grad.y, 1.0));
    float q_bend = (ior - 1.0) * displacement
                 + thickness * 0.22 * (ior - 1.0);
    vec2 q_refract = q_grad * q_bend;
    float q_disp = aberration * 0.01;
    vec3 q_through;
    vec2 q_uv_r = uv + fx_uv(q_refract * (1.0 + q_disp * 0.35));
    vec2 q_uv_g = uv + fx_uv(q_refract);
    vec2 q_uv_b = uv + fx_uv(q_refract * (1.0 - q_disp * 0.35));
    vec3 q_frost = mix(q_a.rgb, q_b.rgb,
                       clamp(frostBlur / 40.0, 0.0, 1.0));
    float q_frost_mix = clamp(frostBlur / 26.0, 0.0, 0.92);
    q_through.r = mix(fx_src(q_uv_r).r,
                      textureLod(fxa, q_uv_r, 0.0).r, q_frost_mix);
    q_through.g = mix(fx_src(q_uv_g).g,
                      textureLod(fxa, q_uv_g, 0.0).g, q_frost_mix);
    q_through.b = mix(fx_src(q_uv_b).b,
                      textureLod(fxa, q_uv_b, 0.0).b, q_frost_mix);
    q_through = mix(q_through, q_frost, q_frost_mix * 0.35);
    float q_absorb = absorption * 0.01
                   * (0.35 + 0.65 * q_height)
                   * clamp(thickness / 60.0, 0.2, 2.0);
    q_through *= mix(vec3(1.0), absorptionColor.rgb * 1.9,
                     clamp(q_absorb, 0.0, 0.92));
    q_through = mix(q_through, tintColor.rgb
                    * max(fx_luma(q_through), 0.0), tintAmt * 0.01);
    vec3 q_view = vec3(0.0, 0.0, 1.0);
    float q_fresnel = pow(1.0 - max(dot(q_nrm, q_view), 0.0), 3.0);
    vec3 q_env = mix(envBottom.rgb, envTop.rgb,
                     clamp(q_nrm.y * -0.5 + 0.5
                           + q_grad.y * 0.4, 0.0, 1.0));
    vec2 q_ld = fx_dir(lightAngle);
    vec3 q_l = normalize(vec3(q_ld.x * cos(lightHeight),
                              q_ld.y * cos(lightHeight),
                              sin(lightHeight)));
    vec3 q_hv = normalize(q_l + q_view);
    float q_spec = pow(max(dot(q_nrm, q_hv), 0.0),
                       mix(6.0, 260.0, gloss * 0.01))
                 * specular * 0.01;
    float q_diff = max(dot(q_nrm, q_l), 0.0);
    float q_rim = q_fresnel * rimLight * 0.01;
    float q_inner = smoothstep(0.55, 0.05, q_height_raw)
                  * q_shape * innerShadow * 0.01;
    vec3 q_glass = q_through
        * (1.0 - shading * 0.01 * (1.0 - q_diff) * 0.55)
        + q_env * q_fresnel * reflection * 0.01
        + lightColor.rgb * q_spec
        + rimColor.rgb * q_rim * 0.55;
    q_glass *= 1.0 - q_inner * 0.6;
    q_glass += (fx_hash(fx_px(uv) + float(seed)) - 0.5) * 0.0006;
    float q_alpha = clamp(q_shape * opacity * 0.01, 0.0, 1.0);
    if (onlyForeground > 0.5) {
        return fx_out(vec4(q_glass, q_alpha));
    }
    vec3 q_back = q_bg_st.rgb;
    if (dropShadow > 0.5) {
        vec2 q_sd = fx_dir(shadowAngle);
        vec2 q_suv = uv - fx_uv(q_sd * shadowDistance);
        float q_shadow_shape = shapeLayer_connected
            ? textureLod(shapeLayer, q_suv, 0.0).a
            : fx_src(q_suv).a;
        float q_shadow_blur = textureLod(fxb, q_suv, 0.0).a;
        float q_shadow = mix(q_shadow_shape, q_shadow_blur, 0.7)
                       * dropShadow * 0.01 * (1.0 - q_alpha);
        q_back *= 1.0 - clamp(q_shadow, 0.0, 0.85);
    }
    vec3 q_col = mix(q_back, q_glass, q_alpha);
    float q_out_a = max(q_bg_src.a, q_alpha);
    return fx_out(vec4(q_col, q_out_a));
}
""")],
    160))

# =====================================================================
# 15. Crates Halftone - CMYK/RGB/mono/duotone dot screens.
# =====================================================================
PLUGINS.append(plug(
    "crates-halftone", "Crates Halftone", "ProductionCrate Stylize",
    "Cartoon and print halftone overlays in a click: CMYK screens "
    "at classic angles, RGB light dots, mono and duotone, with dot "
    "shapes, gain, misregistration and paper texture.",
    [
        E("colorMode", "Colour Mode",
          ["CMYK Print", "RGB Light Dots", "Mono", "Duotone",
           "Source Colour Dots"], 0),
        F("cellSize", "Dot Size (px)", 10, 3, 64),
        A("screenAngle", "Screen Angle", 0),
        E("dotShape", "Dot Shape",
          ["Round", "Square", "Line", "Diamond", "Cross", "Ring"], 0),
        F("dotSoftness", "Edge Softness (%)", 14, 0, 100),
        F("dotGain", "Dot Gain (%)", 8, -50, 100),
        F("blackGen", "Black Generation (%)", 78, 0, 100),
        F("inkLimit", "Ink Limit (%)", 320, 100, 400),
        F("contrast", "Contrast (%)", 104, 0, 300),
        F("brightness", "Brightness (%)", 0, -100, 100),
        F("thresholdBias", "Threshold Bias (%)", 0, -60, 60),
        F("minDot", "Minimum Dot (%)", 0, 0, 60),
        F("maxDot", "Maximum Dot (%)", 100, 40, 100),
        C("paperColor", "Paper Colour", "#F7F2E6"),
        C("inkColor", "Ink Colour", "#1A1A1A"),
        C("ink2Color", "Second Ink (duotone)", "#E0473D"),
        A("angleC", "Cyan Angle", 15),
        A("angleM", "Magenta Angle", 75),
        A("angleY", "Yellow Angle", 0),
        A("angleK", "Black Angle", 45),
        F("misregX", "Misregistration X (px)", 0, -24, 24),
        F("misregY", "Misregistration Y (px)", 0, -24, 24),
        P("screenOrigin", "Screen Origin", [0.5, 0.5]),
        F("outlineAmt", "Comic Outline (%)", 0, 0, 100),
        F("outlineWidth", "Outline Width (px)", 2, 0.5, 12),
        F("paperTexture", "Paper Texture (%)", 12, 0, 100),
        F("inkBleed", "Ink Bleed (%)", 10, 0, 100),
        B("transparentPaper", "Transparent Paper", False),
        F("rotateSpeed", "Screen Rotate Speed (deg/s)", 0, -90, 90),
        I("seed", "Random Seed", 0, 0, 9999),
    ],
    [
        preset("Default"),
        preset("Newsprint CMYK", cellSize=8, dotGain=18,
               paperTexture=30, misregX=1.5),
        preset("Comic Big Dots", cellSize=17, outlineAmt=72,
               contrast=122, paperColor="#FFF6E0"),
        preset("Pop Art Duotone", colorMode=3, inkColor="#123B8F",
               ink2Color="#FF2E88", cellSize=14),
        preset("Mono Newspaper", colorMode=2, cellSize=7,
               paperTexture=38),
        preset("Line Screen", dotShape=2, cellSize=9, screenAngle=24),
        preset("Diamond Print", dotShape=3, cellSize=12),
        preset("RGB Light Dots", colorMode=1, paperColor="#050505",
               cellSize=11),
        preset("Cross Stitch", dotShape=4, cellSize=13, colorMode=3,
               inkColor="#7A1F1F", ink2Color="#2E6B4F"),
        preset("Ink Only", transparentPaper=True, colorMode=2),
        preset("Misregistered Press", misregX=7, misregY=-5,
               dotGain=24, cellSize=12),
        preset("Fine Magazine", cellSize=5, dotSoftness=22,
               paperTexture=5),
        preset("Billboard Dots", cellSize=34, contrast=118,
               outlineAmt=35),
        preset("Rotating Screen", rotateSpeed=14, cellSize=12),
    ],
    [dict(scale=0.5, target="fxa", body=r"""
vec4 aurea_main(vec2 uv) {
    return fx_blur_src(uv, cellSize * 0.42, 24);
}
"""),
     dict(inputs=["fxa"], body=r"""
float lx_dot_coverage(vec2 q_px, float q_angle, float q_amount,
                      vec2 q_offset) {
    vec2 q_origin = fx_px(screenOrigin);
    vec2 q_rel = fx_rot(q_px - q_origin + q_offset,
                        -q_angle - screenAngle
                        - radians(rotateSpeed) * aurea.time.x);
    vec2 q_cell = q_rel / max(cellSize, 1.0);
    vec2 q_f = fract(q_cell) - 0.5;
    float q_amt = clamp(q_amount * (1.0 + dotGain * 0.01)
                        + thresholdBias * 0.01, 0.0, 1.0);
    q_amt = mix(minDot * 0.01, maxDot * 0.01, q_amt);
    if (q_amt <= 0.003) return 0.0;
    int q_shape = int(floor(dotShape + 0.5));
    float q_dist;
    float q_radius;
    if (q_shape == 1) {
        q_dist = max(abs(q_f.x), abs(q_f.y));
        q_radius = sqrt(q_amt) * 0.5;
    } else if (q_shape == 2) {
        q_dist = abs(q_f.y);
        q_radius = q_amt * 0.5;
    } else if (q_shape == 3) {
        q_dist = abs(q_f.x) + abs(q_f.y);
        q_radius = sqrt(q_amt) * 0.72;
    } else if (q_shape == 4) {
        q_dist = min(abs(q_f.x), abs(q_f.y));
        q_radius = q_amt * 0.30;
        float q_arm = step(max(abs(q_f.x), abs(q_f.y)), 0.5);
        float q_soft = 0.02 + dotSoftness * 0.0022
                     + inkBleed * 0.0012;
        return (1.0 - smoothstep(q_radius - q_soft,
                                 q_radius + q_soft, q_dist)) * q_arm;
    } else if (q_shape == 5) {
        q_dist = abs(length(q_f) - sqrt(q_amt) * 0.42);
        q_radius = 0.10 + q_amt * 0.10;
    } else {
        q_dist = length(q_f);
        q_radius = sqrt(q_amt / 3.14159265);
    }
    float q_soft = 0.015 + dotSoftness * 0.0024 + inkBleed * 0.0014;
    return 1.0 - smoothstep(q_radius - q_soft, q_radius + q_soft,
                            q_dist);
}
vec4 lx_effect_main(vec2 uv) {
    vec2 q_px = fx_px(uv);
    vec4 q_avg = textureLod(fxa, uv, 0.0);
    vec4 q_src = fx_src(uv);
    vec4 q_st = fx_straight(mix(q_src, q_avg, 0.82));
    vec3 q_srgb = fx_srgb(q_st.rgb);
    q_srgb = clamp((q_srgb - 0.5) * contrast * 0.01 + 0.5
                   + brightness * 0.01, 0.0, 1.0);
    int q_mode = int(floor(colorMode + 0.5));
    vec3 q_col;
    float q_ink_total = 0.0;
    if (q_mode == 0) {
        vec3 q_cmy = 1.0 - q_srgb;
        float q_k = min(q_cmy.r, min(q_cmy.g, q_cmy.b))
                  * blackGen * 0.01;
        vec3 q_inks = clamp((q_cmy - q_k) / max(1.0 - q_k, 0.05),
                            0.0, 1.0);
        float q_sum = q_inks.r + q_inks.g + q_inks.b + q_k;
        float q_limit = inkLimit * 0.01;
        if (q_sum > q_limit) {
            float q_scale = q_limit / q_sum;
            q_inks *= q_scale;
            q_k *= q_scale;
        }
        vec2 q_mis = vec2(misregX, misregY);
        float q_c = lx_dot_coverage(q_px, angleC, q_inks.r, q_mis);
        float q_m = lx_dot_coverage(q_px, angleM, q_inks.g,
                                    vec2(-q_mis.y, q_mis.x));
        float q_y = lx_dot_coverage(q_px, angleY, q_inks.b,
                                    -q_mis);
        float q_kk = lx_dot_coverage(q_px, angleK, q_k, vec2(0.0));
        vec3 q_print = paperColor.rgb;
        q_print *= 1.0 - vec3(q_c, 0.0, 0.0) * 0.96;
        q_print *= 1.0 - vec3(0.0, q_m, 0.0) * 0.96;
        q_print *= 1.0 - vec3(0.0, 0.0, q_y) * 0.92;
        q_print *= 1.0 - q_kk * 0.97;
        q_col = fx_lin(clamp(q_print, 0.0, 1.0));
        q_ink_total = max(max(q_c, q_m), max(q_y, q_kk));
    } else if (q_mode == 1) {
        float q_r = lx_dot_coverage(q_px, angleC, q_srgb.r,
                                    vec2(0.0));
        float q_g = lx_dot_coverage(q_px, angleK, q_srgb.g,
                                    vec2(cellSize * 0.33, 0.0));
        float q_b = lx_dot_coverage(q_px, angleM, q_srgb.b,
                                    vec2(cellSize * 0.66, 0.0));
        q_col = paperColor.rgb + vec3(q_r, q_g, q_b) * 1.15;
        q_ink_total = max(q_r, max(q_g, q_b));
    } else if (q_mode == 4) {
        float q_luma = fx_luma(q_srgb);
        float q_cov = lx_dot_coverage(q_px, angleK, 1.0 - q_luma,
                                      vec2(0.0));
        q_col = mix(paperColor.rgb, q_st.rgb, q_cov);
        q_ink_total = q_cov;
    } else {
        float q_luma = fx_luma(q_srgb);
        float q_cov = lx_dot_coverage(q_px, angleK, 1.0 - q_luma,
                                      vec2(0.0));
        vec3 q_ink = q_mode == 3
            ? mix(inkColor.rgb, ink2Color.rgb, q_luma)
            : inkColor.rgb;
        q_col = mix(paperColor.rgb, q_ink, q_cov);
        q_ink_total = q_cov;
    }
    if (outlineAmt > 0.5) {
        vec2 q_o = fx_uv(vec2(outlineWidth));
        float q_gx = fx_luma(fx_src(uv + vec2(q_o.x, 0.0)).rgb)
                   - fx_luma(fx_src(uv - vec2(q_o.x, 0.0)).rgb);
        float q_gy = fx_luma(fx_src(uv + vec2(0.0, q_o.y)).rgb)
                   - fx_luma(fx_src(uv - vec2(0.0, q_o.y)).rgb);
        float q_edge = smoothstep(0.06, 0.30,
                                  length(vec2(q_gx, q_gy)));
        q_col = mix(q_col, inkColor.rgb,
                    q_edge * outlineAmt * 0.01);
        q_ink_total = max(q_ink_total, q_edge * outlineAmt * 0.01);
    }
    if (paperTexture > 0.5) {
        float q_tex = lx_fbm3(vec3(q_px * 0.05, float(seed)), 4,
                              0.6, 2.1);
        float q_fiber = fx_hash(floor(q_px * vec2(0.4, 2.2))
                                + float(seed));
        q_col *= 1.0 + (q_tex - 0.5) * paperTexture * 0.0035
               + (q_fiber - 0.5) * paperTexture * 0.0016;
    }
    float q_alpha = q_st.a;
    if (transparentPaper > 0.5) {
        q_alpha = clamp(q_ink_total, 0.0, 1.0) * q_st.a;
        q_col = q_ink_total > 0.01 ? q_col / max(q_ink_total, 0.35)
                                   : q_col;
    }
    return fx_out(vec4(max(q_col, vec3(0.0)), clamp(q_alpha, 0.0, 1.0)));
}
""")],
    32))


if __name__ == "__main__":
    wanted = set(sys.argv[1:])
    sel = [p for p in PLUGINS if not wanted or p["slug"] in wanted]
    assert sel, "no matching slugs"
    assert len(PLUGINS) == 15, len(PLUGINS)
    write_plugins(sel)
    print(f"wrote {len(sel)} plugins")
