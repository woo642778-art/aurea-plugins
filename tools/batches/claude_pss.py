#!/usr/bin/env python3
"""Generator: Pixel Sorter Studio bundle rebuild (9 effects).

Independent, from-scratch AUREA counterparts. Run:
  python3 tools/batches/claude_pss.py
Writes claude-src/Pixel_Sorter_Studio_Bundle/<slug>/{plugin.json,passN.frag};
shared.glsl is prepended to every pass per docs/PLUGIN_SPEC.md. Stale pass
files in those folders that the generator no longer uses are deleted.
Research: docs/research/claude_pss.md
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "claude-src" / "Pixel_Sorter_Studio_Bundle"
SHARED = (ROOT / "tools" / "shared.glsl").read_text(encoding="utf-8")
VENDOR = "Pixel Sorter Studio"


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


def L(i, label):
    return {"id": i, "type": "layerImage", "label": label}


# ---- finishing section (LAST, neutral defaults) ---------------------------
FIN_PARAMS = [
    F("finBrightness", "Finishing: Brightness (%)", 0, -100, 100),
    F("finContrast", "Finishing: Contrast (%)", 0, -100, 100),
    F("finSaturation", "Finishing: Saturation (%)", 100, 0, 300),
    F("finVibrance", "Finishing: Vibrance (%)", 0, -100, 100),
    A("finHue", "Finishing: Hue Shift"),
    F("finGamma", "Finishing: Gamma", 1.0, 0.2, 3.0),
    F("finTemperature", "Finishing: Temperature (%)", 0, -100, 100),
    F("grainAmount", "Finishing: Grain Amount (%)", 0, 0, 100),
    F("grainSize", "Finishing: Grain Size (px)", 1.5, 0.5, 8),
    I("grainSeed", "Finishing: Grain Seed", 7, 0, 999),
    F("vignetteAmount", "Finishing: Vignette (%)", 0, -100, 100),
    F("vignetteSoftness", "Finishing: Vignette Softness (%)", 60, 1, 100),
    E("blendOriginal", "Finishing: Blend With Original",
      ["Normal", "Add", "Screen", "Multiply", "Overlay", "Soft Light", "Lighten", "Darken"]),
    F("masterMix", "Finishing: Mix With Original (%)", 100, 0, 100),
]

FIN_GLSL = r"""
// ---- own finishing helpers (neutral at defaults) ----
vec3 ps_sat(vec3 q_c, float q_amt) {
    float q_l = fx_luma(q_c);
    return max(mix(vec3(q_l), q_c, q_amt), vec3(0.0));
}
vec3 ps_hue(vec3 q_c, float q_a) {
    if (abs(q_a) < 0.0001) return q_c;
    vec3 q_h = fx_rgb2hsv(max(q_c, vec3(0.0)));
    q_h.x = fract(q_h.x + q_a / 6.2831853);
    return fx_hsv2rgb(q_h);
}
float ps_blend_mode(float q_m) {
    int q_i = int(floor(q_m + 0.5));
    if (q_i == 1) return 1.0;
    if (q_i == 2) return 3.0;
    if (q_i == 3) return 2.0;
    if (q_i == 4) return 4.0;
    if (q_i == 5) return 5.0;
    if (q_i == 6) return 8.0;
    if (q_i == 7) return 7.0;
    return 0.0;
}
vec4 ps_finish(vec4 q_premult, vec2 q_uv) {
    vec4 q_c = fx_straight(q_premult);
    vec3 q_rgb = max(q_c.rgb, vec3(0.0));
    q_rgb *= 1.0 + finBrightness / 100.0;
    q_rgb = (q_rgb - 0.5) * (1.0 + finContrast / 100.0) + 0.5;
    q_rgb = pow(max(q_rgb, vec3(0.0)), vec3(1.0 / max(finGamma, 0.05)));
    q_rgb = ps_sat(q_rgb, finSaturation / 100.0);
    float q_l = fx_luma(q_rgb);
    float q_vib = 1.0 + (finVibrance / 100.0) * (1.0 - clamp(abs(q_l - 0.5) * 2.0, 0.0, 1.0));
    q_rgb = ps_sat(q_rgb, q_vib);
    q_rgb = ps_hue(q_rgb, finHue);
    q_rgb *= vec3(1.0 + finTemperature / 250.0, 1.0, 1.0 - finTemperature / 250.0);
    if (grainAmount > 0.01) {
        vec2 q_gp = floor(fx_px(q_uv) / max(grainSize, 0.25)) + float(grainSeed) * 13.7;
        float q_g = fx_hash(q_gp) - 0.5;
        q_rgb += q_g * (grainAmount / 100.0) * 0.35 * q_c.a;
    }
    if (abs(vignetteAmount) > 0.01) {
        vec2 q_d = q_uv - vec2(0.5);
        q_d.x *= aurea.region.z / max(aurea.region.w, 1.0);
        float q_v = smoothstep(0.25, 0.25 + vignetteSoftness / 100.0, length(q_d));
        q_rgb *= 1.0 - (vignetteAmount / 100.0) * q_v * 0.85;
    }
    vec4 q_out = fx_out(vec4(max(q_rgb, vec3(0.0)), q_c.a));
    float q_mix = clamp(masterMix / 100.0, 0.0, 1.0);
    if (q_mix >= 0.999 && blendOriginal < 0.5) return q_out;
    vec4 q_orig = fx_src(q_uv);
    vec4 q_blended = fx_composite(q_out, q_orig, ps_blend_mode(blendOriginal));
    return mix(q_orig, q_blended, q_mix);
}
float ps_chan(vec4 q_c, float q_mode) {
    int q_m = int(floor(q_mode + 0.5));
    vec4 q_s = fx_straight(q_c);
    if (q_m == 0) return q_s.r;
    if (q_m == 1) return q_s.g;
    if (q_m == 2) return q_s.b;
    if (q_m == 3) return q_c.a;
    if (q_m == 4) return fx_luma(q_s.rgb);
    vec3 q_h = fx_rgb2hsv(max(q_s.rgb, vec3(0.0)));
    if (q_m == 5) return q_h.x;
    if (q_m == 6) return q_h.y;
    return q_h.z;
}
// Sort/trigger key: 0 Luminosity 1 Red 2 Green 3 Blue 4 Minimum 5 Maximum
// 6 Saturation 7 Hue 8 Lightness 9 Alpha. Worked in sRGB-ish space so
// thresholds behave like the originals' 0..1 controls.
float ps_key(vec4 q_c, float q_mode) {
    int q_m = int(floor(q_mode + 0.5));
    vec4 q_s = fx_straight(q_c);
    vec3 q_rgb = fx_srgb(q_s.rgb);
    if (q_m == 1) return q_rgb.r;
    if (q_m == 2) return q_rgb.g;
    if (q_m == 3) return q_rgb.b;
    if (q_m == 4) return min(q_rgb.r, min(q_rgb.g, q_rgb.b));
    if (q_m == 5) return max(q_rgb.r, max(q_rgb.g, q_rgb.b));
    vec3 q_h = fx_rgb2hsv(q_rgb);
    if (q_m == 6) return q_h.y;
    if (q_m == 7) return q_h.x;
    if (q_m == 8) return 0.5 * (max(q_rgb.r, max(q_rgb.g, q_rgb.b)) +
                                min(q_rgb.r, min(q_rgb.g, q_rgb.b)));
    if (q_m == 9) return q_c.a;
    return dot(q_rgb, vec3(0.2126, 0.7152, 0.0722));
}
"""
KEY_OPTS = ["Luminosity", "Red", "Green", "Blue", "Minimum", "Maximum",
            "Saturation", "Hue", "Lightness", "Alpha"]
CHAN_OPTS = ["Red", "Green", "Blue", "Alpha", "Luminance", "Hue", "Saturation", "Value"]


def presets(params, looks):
    defaults = {p["id"]: p["default"] for p in params if p["type"] != "layerImage"}
    out = [{"id": "default", "name": "Default", "set": dict(defaults)}]
    by_id = {p["id"]: p for p in params}
    for name, over in looks:
        s = dict(defaults)
        for k, v in over.items():
            assert k in by_id and by_id[k]["type"] != "layerImage", (name, k)
            p = by_id[k]
            if p["type"] in ("float", "int", "angle"):
                assert p["min"] <= v <= p["max"], (name, k, v)
            if p["type"] == "enum":
                assert 0 <= v < len(p["options"]), (name, k, v)
            s[k] = v
        pid = "".join(ch if ch.isalnum() else "-" for ch in name.lower()).strip("-")
        out.append({"id": pid, "name": name, "set": s})
    return out


def write_plugin(slug, name, desc, params, looks, passes, margin, uses=None):
    """passes: list of (glsl_body, target_or_None, scale_or_None, inputs_dict)."""
    params = params + FIN_PARAMS
    assert 50 <= len(params) <= 65, (slug, len(params))
    assert len(looks) == 13, (slug, len(looks))
    assert len(passes) <= 32
    for p in params:
        assert len(p["id"]) <= 32 and "__" not in p["id"], p["id"]
        assert len(p["label"]) <= 48, p["label"]
    d = BASE / slug
    d.mkdir(parents=True, exist_ok=True)
    manifest_passes = []
    used = set()
    for idx, (body, target, scale, inputs) in enumerate(passes, 1):
        fname = "pass%d.frag" % idx
        used.add(fname)
        (d / fname).write_text(SHARED + FIN_GLSL + body.strip() + "\n", encoding="utf-8")
        mp = {"shader": fname}
        if target:
            mp["target"] = target
        if scale:
            mp["scale"] = scale
        if inputs:
            mp["inputs"] = inputs
        manifest_passes.append(mp)
    for old in list(d.glob("*.frag")) + list(d.glob("*.comp")):
        if old.name not in used:
            old.unlink()
    en = (desc + " Independent counterpart of the Pixel Sorter Studio tool \"%s\" for AUREA, "
          "written from scratch (own maths and presets; no original code or assets). "
          "Not affiliated with or endorsed by Pixel Sorter Studio." % name)
    pt = (desc + " Equivalente independente da ferramenta \"%s\" da Pixel Sorter Studio para o "
          "AUREA, escrito do zero (matematica e presets proprios). Sem vinculo com a "
          "Pixel Sorter Studio." % name)
    assert len(en) <= 512 and len(pt) <= 512, (slug, len(en), len(pt))
    manifest = {
        "aureaPlugin": 3.1,
        "id": "community.pssx." + slug,
        "version": "2.0.0",
        "author": "aurea-plugins (independent implementation)",
        "name": {"en": name, "pt-BR": name},
        "description": {"en": en, "pt-BR": pt},
        "category": VENDOR,
        "kind": "shader",
        "params": params,
        "presets": presets(params, looks),
        "passes": manifest_passes,
        "margin": margin,
    }
    if uses:
        manifest["uses"] = uses
    (d / "plugin.json").write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")
    print(slug, name, len(params), "params", len(manifest["presets"]), "presets",
          len(passes), "passes")


# ============================ BallPoint =====================================
BP_PARAMS = [
    F("detailRadius", "Simulation: Detail Radius (px)", 6, 0.5, 60),
    F("coverageEnergy", "Simulation: Coverage Energy (%)", 45, 0, 200),
    F("edgeTracking", "Simulation: Edge Tracking (%)", 60, 0, 200),
    A("strokeAngle", "Simulation: Stroke Angle"),
    A("crossAngle", "Simulation: Cross Angle", 55),
    I("randomSeed", "Simulation: Random Seed", 3, 0, 999),
    I("strokeCount", "Stroke Rendering: Stroke Count", 9000, 100, 32768),
    F("strokeLength", "Stroke Rendering: Stroke Length (px)", 42, 4, 300),
    F("strokeWidth", "Stroke Rendering: Stroke Width (px)", 1.6, 0.3, 8),
    F("subdivision", "Stroke Rendering: Subdivision (%)", 50, 0, 100),
    F("trimSegments", "Stroke Rendering: Trim Segments (%)", 30, 0, 100),
    C("inkColor", "Stroke Rendering: Ink Color", "#1B2A6B"),
    B("useOriginal", "Stroke Rendering: Use Original"),
    E("paintOn", "Stroke Rendering: Paint On",
      ["Transparent", "Original Image", "Black", "White (Paper)"], 3),
    E("blendingMode", "Stroke Rendering: Blending Mode",
      ["Max", "Min", "Add", "Multiply", "Cutout", "Normal"], 5),
    E("glowType", "Glow: Type", ["Soft", "Sharp", "Halo", "None"], 0),
    F("glowSize", "Glow: Size (px)", 12, 0, 120),
    F("glowIntensity", "Glow: Intensity (%)", 0, 0, 200),
    F("glowThreshold", "Glow: Threshold (%)", 50, 0, 100),
    F("toneBrightness", "Tone: Brightness (%)", 0, -100, 100),
    F("toneContrast", "Tone: Contrast (%)", 15, -100, 150),
    F("toneGamma", "Tone: Gamma", 1.0, 0.2, 3.0),
    I("hatchLayers", "Hatching: Layers", 4, 1, 4),
    F("crossAmount", "Hatching: Cross Amount (%)", 70, 0, 100),
    F("pressure", "Hatching: Pressure (%)", 80, 0, 200),
    F("wobble", "Hand: Wobble (px)", 1.4, 0, 12),
    F("wobbleScale", "Hand: Wobble Scale (px)", 46, 4, 300),
    F("gaps", "Hand: Pen Gaps (%)", 25, 0, 100),
    F("scribble", "Hand: Scribble (%)", 18, 0, 100),
    F("scribbleScale", "Hand: Scribble Scale (px)", 26, 4, 200),
    F("outline", "Outline: Amount (%)", 55, 0, 200),
    F("outlineWidth", "Outline: Width (px)", 2.2, 0.3, 12),
    F("inkOpacity", "Ink: Opacity (%)", 92, 0, 100),
    F("washAmount", "Ink: Colour Wash (%)", 0, 0, 100),
    C("paperColor", "Paper: Colour", "#F3EAD2"),
    F("paperGrain", "Paper: Grain (%)", 35, 0, 100),
    F("paperAge", "Paper: Age / Stains (%)", 30, 0, 100),
    E("ruling", "Paper: Ruling", ["Plain", "Lined", "Grid", "Dot Grid"], 1),
    F("ruleSpacing", "Paper: Rule Spacing (px)", 34, 8, 160),
    F("boilFps", "Animation: Boil (fps, 0=off)", 0, 0, 30),
    B("keepAlpha", "Keep Alpha", True),
]
BP_BLUR = r"""
vec4 aurea_main(vec2 uv) {
    // Detail Radius: the scale at which the image is read.
    return fx_blur_src(uv, detailRadius, 32);
}
"""
BP_MAIN = r"""
float bp_line(vec2 q_px, vec2 q_dir, float q_spacing, float q_width,
              float q_seed, float q_len) {
    vec2 q_perp = vec2(-q_dir.y, q_dir.x);
    float q_u = dot(q_px, q_perp) / q_spacing;
    float q_v = dot(q_px, q_dir);
    float q_id = floor(q_u);
    float q_jit = fx_hash(vec2(q_id, q_seed)) - 0.5;
    // Hand wobble along the stroke; Subdivision smooths its frequency.
    float q_ws = max(wobbleScale * mix(0.35, 2.2, subdivision / 100.0), 2.0);
    float q_wob = (fx_noise(vec2(q_v / q_ws, q_id * 0.37 + q_seed)) - 0.5) * 2.0 * wobble;
    float q_d = abs((fract(q_u) - 0.5 + q_jit * 0.55) * q_spacing + q_wob);
    float q_line = 1.0 - smoothstep(q_width * 0.5, q_width * 0.5 + 0.9, q_d);
    // Tapered dashes: pen lifts between strokes (Gaps), Trim cuts long runs.
    float q_seg = max(q_len, 4.0);
    float q_su = q_v / q_seg + fx_hash(vec2(q_id, q_seed + 4.7)) * 7.0;
    float q_sid = floor(q_su);
    float q_sf = fract(q_su);
    float q_keep = step(gaps / 100.0 * 0.85, fx_hash(vec2(q_sid, q_id + q_seed)));
    float q_trim = mix(1.0, 0.45, trimSegments / 100.0);
    float q_taper = smoothstep(0.0, 0.16, q_sf) * smoothstep(q_trim, q_trim - 0.2, q_sf);
    return q_line * q_keep * mix(0.35, 1.0, q_taper);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_src(uv);
    vec4 q_blur = textureLod(fxa, uv, 0.0);
    vec2 q_px = fx_px(uv);
    float q_boil = boilFps > 0.01 ? floor(aurea.time.x * boilFps) : 0.0;
    float q_seed = float(randomSeed) * 17.31 + q_boil * 3.7;
    // Gradient of the detail-blurred image -> contour flow + edge energy.
    float q_e = max(detailRadius * 0.6, 1.5);
    float q_lx = fx_luma(fx_straight(textureLod(fxa, uv + fx_uv(vec2(q_e, 0.0)), 0.0)).rgb)
               - fx_luma(fx_straight(textureLod(fxa, uv - fx_uv(vec2(q_e, 0.0)), 0.0)).rgb);
    float q_ly = fx_luma(fx_straight(textureLod(fxa, uv + fx_uv(vec2(0.0, q_e)), 0.0)).rgb)
               - fx_luma(fx_straight(textureLod(fxa, uv - fx_uv(vec2(0.0, q_e)), 0.0)).rgb);
    vec2 q_grad = vec2(q_lx, q_ly);
    float q_edge = clamp(length(q_grad) * 3.2, 0.0, 1.0);
    // Edge Tracking: read tone shifted toward the strong edge.
    vec2 q_tone_uv = uv;
    if (q_edge > 0.01)
        q_tone_uv = uv + fx_uv(normalize(q_grad + vec2(1e-5)) *
                               edgeTracking / 100.0 * detailRadius * 0.8 * q_edge);
    vec3 q_tone_rgb = fx_srgb(fx_straight(textureLod(fxa, q_tone_uv, 0.0)).rgb);
    float q_tone = dot(q_tone_rgb, vec3(0.2126, 0.7152, 0.0722));
    q_tone = clamp((q_tone - 0.5) * (1.0 + toneContrast / 100.0) + 0.5 +
                   toneBrightness / 100.0, 0.0, 1.0);
    q_tone = pow(q_tone, 1.0 / max(toneGamma, 0.05));
    float q_dark = 1.0 - q_tone;
    // Contour direction (perpendicular to gradient), curled by Coverage Energy.
    vec2 q_flow = length(q_grad) > 1e-4 ? normalize(vec2(-q_grad.y, q_grad.x))
                                        : fx_dir(strokeAngle);
    float q_curl = (fx_fbm(q_px / max(wobbleScale, 4.0) + q_seed, 3) - 0.5) *
                   coverageEnergy / 100.0 * 1.6;
    q_flow = fx_rot(q_flow, q_curl + strokeAngle);
    float q_density = clamp(log(max(float(strokeCount), 1.0)) / log(32768.0), 0.0, 1.0);
    float q_spacing = mix(17.0, 2.6, q_density);
    float q_len = strokeLength * (0.55 + coverageEnergy / 100.0 * 0.9);
    float q_ink = 0.0;
    for (int q_i = 0; q_i < 4; ++q_i) {
        if (q_i >= hatchLayers) break;
        float q_thr = 0.10 + float(q_i) * 0.21;
        float q_amt = smoothstep(q_thr, q_thr + 0.22, q_dark * pressure / 100.0);
        if (q_i > 0) q_amt *= crossAmount / 100.0;
        vec2 q_dir = fx_rot(q_flow, crossAngle * float(q_i) *
                            (q_i == 2 ? -0.6 : 1.0));
        float q_l = bp_line(q_px, q_dir, q_spacing * (1.0 + float(q_i) * 0.12),
                            strokeWidth, q_seed + float(q_i) * 31.7, q_len);
        q_ink = max(q_ink, q_l * q_amt);
    }
    // Scribble loops in the darks.
    if (scribble > 0.01) {
        vec2 q_sp = q_px / max(scribbleScale, 2.0);
        float q_n = fx_fbm(q_sp + vec2(q_seed, 0.0), 3);
        float q_loop = 1.0 - smoothstep(0.0, 0.09, abs(q_n - 0.5));
        q_ink = max(q_ink, q_loop * scribble / 100.0 *
                    smoothstep(0.25, 0.75, q_dark));
    }
    // Sketchy outline: difference of gaussians, doubled by a hash offset.
    if (outline > 0.01) {
        float q_dog = abs(fx_luma(fx_straight(q_src).rgb) -
                          fx_luma(fx_straight(q_blur).rgb));
        float q_o = smoothstep(0.02, 0.16, q_dog) *
                    clamp(outlineWidth / 2.2, 0.3, 2.5);
        q_ink = max(q_ink, clamp(q_o, 0.0, 1.0) * outline / 100.0 *
                    (0.55 + 0.45 * q_edge + edgeTracking / 400.0));
    }
    q_ink = clamp(q_ink, 0.0, 1.0) * inkOpacity / 100.0;
    // Ink colour or the image's own colours.
    vec3 q_ink_rgb = inkColor.rgb;
    if (useOriginal > 0.5)
        q_ink_rgb = mix(q_ink_rgb, fx_straight(q_blur).rgb * 0.75, 0.9);
    // Paper: colour, grain, age stains, ruling.
    vec3 q_paper = paperColor.rgb;
    float q_grain = fx_hash(floor(q_px / 1.6) + q_seed) - 0.5;
    q_paper *= 1.0 + q_grain * paperGrain / 100.0 * 0.16;
    float q_stain = fx_fbm(q_px / 260.0 + 4.2, 3);
    q_paper = mix(q_paper, q_paper * vec3(0.82, 0.72, 0.52),
                  paperAge / 100.0 * smoothstep(0.45, 0.85, q_stain));
    int q_rule = int(floor(ruling + 0.5));
    if (q_rule > 0) {
        vec2 q_rp = q_px / max(ruleSpacing, 4.0);
        float q_rl = 1.0 - smoothstep(0.0, 0.045, abs(fract(q_rp.y) - 0.5) - 0.44);
        if (q_rule == 2)
            q_rl = max(q_rl, 1.0 - smoothstep(0.0, 0.045, abs(fract(q_rp.x) - 0.5) - 0.44));
        if (q_rule == 3) {
            vec2 q_dd = abs(fract(q_rp) - 0.5) * ruleSpacing;
            q_rl = 1.0 - smoothstep(0.8, 1.8, length(q_dd));
        }
        q_paper = mix(q_paper, q_paper * vec3(0.72, 0.80, 0.98), q_rl * 0.55);
    }
    // Colour wash under the ink.
    vec3 q_wash = mix(q_paper, fx_straight(q_blur).rgb, washAmount / 100.0 * 0.8);
    int q_paint = int(floor(paintOn + 0.5));
    vec3 q_bg = q_wash;
    float q_bg_a = 1.0;
    if (q_paint == 0) { q_bg = vec3(0.0); q_bg_a = 0.0; }
    if (q_paint == 1) { q_bg = fx_straight(q_src).rgb; q_bg_a = q_src.a; }
    if (q_paint == 2) { q_bg = vec3(0.0); q_bg_a = 1.0; }
    vec3 q_rgb;
    float q_a;
    int q_blend = int(floor(blendingMode + 0.5));
    if (q_paint == 1 && q_blend != 5) {
        vec3 q_inked = mix(q_bg, q_ink_rgb, q_ink);
        if (q_blend == 0) q_rgb = mix(q_bg, max(q_bg, q_ink_rgb), q_ink);
        else if (q_blend == 1) q_rgb = mix(q_bg, min(q_bg, q_ink_rgb), q_ink);
        else if (q_blend == 2) q_rgb = q_bg + q_ink_rgb * q_ink;
        else if (q_blend == 3) q_rgb = mix(q_bg, q_bg * q_ink_rgb * 2.2, q_ink);
        else q_rgb = q_bg * q_ink;  // Cutout: footage only through strokes
        q_a = q_blend == 4 ? q_ink * q_src.a : q_bg_a;
    } else {
        q_rgb = mix(q_bg, q_ink_rgb, q_ink);
        q_a = q_bg_a + q_ink * (1.0 - q_bg_a);
    }
    // Glow around the lines (soft halo approximated from ink coverage).
    if (glowIntensity > 0.01 && glowType < 3.5) {
        float q_gt = smoothstep(glowThreshold / 100.0, 1.0, q_ink);
        float q_pow = glowType < 0.5 ? 1.0 : (glowType < 1.5 ? 2.6 : 0.55);
        float q_glow = pow(q_gt, q_pow) * glowIntensity / 100.0 *
                       clamp(glowSize / 24.0, 0.15, 2.0);
        q_rgb += q_ink_rgb * q_glow * 0.7 + vec3(q_glow * 0.18);
        q_a = clamp(q_a + q_glow * 0.4, 0.0, 1.0);
    }
    if (keepAlpha > 0.5 && q_paint != 0) q_a = max(q_a, q_src.a) * step(0.001, q_src.a + q_ink);
    return ps_finish(fx_out(vec4(max(q_rgb, vec3(0.0)), clamp(q_a, 0.0, 1.0))), uv);
}
"""
BP_LOOKS = [
    ("Blue Ballpoint Notebook", {}),
    ("Black Fineliner", {"inkColor": "#141414", "strokeWidth": 1.1, "ruling": 0,
                         "paperColor": "#FAF7EE", "paperAge": 5, "scribble": 4}),
    ("Dense Crosshatch", {"strokeCount": 26000, "hatchLayers": 4, "crossAmount": 100,
                          "pressure": 120, "strokeLength": 26}),
    ("Contour Flow", {"edgeTracking": 190, "coverageEnergy": 15, "strokeAngle": 0,
                      "crossAmount": 25, "outline": 90}),
    ("Frantic Scribble", {"scribble": 85, "scribbleScale": 18, "coverageEnergy": 170,
                          "strokeCount": 5000, "gaps": 45, "wobble": 3.2}),
    ("Red Pen Margin", {"inkColor": "#B01824", "ruling": 1, "strokeCount": 7000,
                        "paperAge": 45}),
    ("Coloured Wash Sketch", {"useOriginal": True, "washAmount": 65, "inkOpacity": 80,
                              "ruling": 0, "paperColor": "#F6F1E4"}),
    ("Cutout Strokes", {"paintOn": 1, "blendingMode": 4, "inkColor": "#101828",
                        "strokeCount": 16000, "pressure": 110}),
    ("On Original Multiply", {"paintOn": 1, "blendingMode": 3, "inkOpacity": 70,
                              "strokeCount": 8000}),
    ("Ink Only Transparent", {"paintOn": 0, "inkColor": "#0E1E5A", "strokeCount": 14000,
                              "outline": 70}),
    ("Graph Paper Study", {"ruling": 2, "ruleSpacing": 22, "inkColor": "#24306E",
                           "detailRadius": 3.5, "strokeCount": 12000}),
    ("Old Letter", {"paperAge": 85, "paperColor": "#E8D9B0", "inkColor": "#3A2E4F",
                    "toneContrast": 30, "wobble": 2.4, "gaps": 40}),
    ("Boiling Animation", {"boilFps": 12, "strokeCount": 10000, "scribble": 30,
                           "coverageEnergy": 80}),
]
write_plugin("ballpoint", "BallPoint",
             "Footage redrawn as dense hand-sketched ballpoint pen linework: strokes seek "
             "the edges, flow along contours or crosshatch at an angle, in ink or the "
             "image colours, on notebook paper.",
             BP_PARAMS, BP_LOOKS,
             [(BP_BLUR, "fxa", 0.5, None), (BP_MAIN, None, None, {"fxa": "fxa"})], 64)

# ============================ Glasswork =====================================
GW_PARAMS = [
    E("patternType", "Pattern: Pattern Type",
      ["Strips", "ZigZag", "Rhombuses", "Waves", "Custom Texture", "Grid Tiles",
       "Hex Cells", "Bubbles", "Prism Stripes"], 0),
    F("patternSize", "Pattern: Pattern Size (px)", 34, 4, 400),
    A("patternAngle", "Pattern: Pattern Angle"),
    P("patternPosition", "Pattern: Pattern Position", [0.5, 0.5]),
    F("patternSmoothness", "Pattern: Pattern Smoothness (%)", 45, 0, 100),
    F("xDisplacement", "Distortion: X Displacement (px)", 26, -200, 200),
    F("yDisplacement", "Distortion: Y Displacement (px)", 26, -200, 200),
    F("refraction", "Distortion: Refraction (%)", 70, 0, 300),
    F("ior", "Distortion: Index of Refraction", 1.5, 1.0, 2.4),
    F("chromaticAberration", "Distortion: Chromatic Aberration (px)", 2.5, 0, 40),
    F("bluriness", "Blur & Frost: Bluriness (px)", 3, 0, 60),
    I("blurSamples", "Blur & Frost: Blur Samples", 24, 4, 64),
    F("frostiness", "Blur & Frost: Frostiness (%)", 18, 0, 100),
    F("frostScale", "Blur & Frost: Frost Scale (px)", 3, 0.5, 30),
    F("specular", "Lighting: Specular (%)", 55, 0, 300),
    F("roughness", "Lighting: Roughness (%)", 35, 0, 100),
    P("lightPosition", "Lighting: Light Position", [0.32, 0.22]),
    F("lightHeight", "Lighting: Light Height", 0.65, 0.02, 3),
    C("lightColor", "Lighting: Light Color", "#FFFFFF"),
    F("lightingDepth", "Lighting: Lighting Depth (%)", 60, 0, 200),
    F("shading", "Lighting: Shading (%)", 35, 0, 100),
    B("physicalGlass", "Physical Glass: Enable", False),
    F("softboxWidth", "Physical Glass: Softbox Width (%)", 42, 2, 100),
    F("softboxHeight", "Physical Glass: Softbox Height (%)", 26, 2, 100),
    A("softboxRotation", "Physical Glass: Softbox Rotation"),
    F("envFill", "Physical Glass: Environment Fill (%)", 35, 0, 200),
    I("reflectionSamples", "Physical Glass: Reflection Samples", 8, 1, 32),
    L("customTexture", "Pattern: Custom Texture"),
    C("tintColor", "Glass: Tint Color", "#DFF2EC"),
    F("tintAmount", "Glass: Tint Amount (%)", 14, 0, 100),
    F("grooveShadow", "Glass: Groove Shadow (%)", 30, 0, 100),
    F("fresnel", "Glass: Fresnel (%)", 45, 0, 200),
    F("sheenAmount", "Glass: Sheen (%)", 22, 0, 100),
    F("elementVariation", "Glass: Element Variation (%)", 18, 0, 100),
    F("warpAmount", "Motion: Warp Amount (px)", 0, 0, 80),
    F("warpScale", "Motion: Warp Scale (px)", 160, 16, 800),
    F("scrollSpeed", "Motion: Scroll Speed (px/s)", 0, -400, 400),
    I("seed", "Motion: Seed", 5, 0, 999),
    B("keepAlpha", "Keep Alpha", True),
    E("viewMode", "View Mode", ["Result", "Height", "Normals", "Refraction Only"], 0),
    F("opacity", "Opacity (%)", 100, 0, 100),
]
GW_BLUR = r"""
vec4 aurea_main(vec2 uv) {
    float q_r = bluriness + frostiness / 100.0 * frostScale * 2.2;
    return fx_blur_src(uv, q_r, int(blurSamples));
}
"""
GW_MAIN = r"""
float gw_profile(float q_t) {
    // Rounded rib profile; Smoothness rounds the groove.
    float q_s = patternSmoothness / 100.0;
    float q_tri = 1.0 - abs(fract(q_t) * 2.0 - 1.0);
    float q_sin = 0.5 + 0.5 * sin((q_t - 0.25) * 6.2831853);
    return mix(pow(q_tri, 0.65), q_sin, q_s);
}
float gw_height(vec2 q_px, vec2 q_uv) {
    vec2 q_p = q_px - fx_px(patternPosition);
    q_p = fx_rot(q_p, -patternAngle);
    q_p.y += aurea.time.x * scrollSpeed;
    if (warpAmount > 0.01) {
        vec2 q_w = vec2(fx_fbm(q_px / max(warpScale, 8.0) + float(seed), 3),
                        fx_fbm(q_px / max(warpScale, 8.0) + 19.1 + float(seed), 3)) - 0.5;
        q_p += q_w * warpAmount * 2.0;
    }
    float q_s = max(patternSize, 2.0);
    int q_t = int(floor(patternType + 0.5));
    float q_h;
    if (q_t == 1) {           // ZigZag
        float q_row = floor(q_p.y / q_s);
        float q_off = mod(q_row, 2.0) * 0.5;
        q_h = gw_profile(q_p.x / q_s + q_off + abs(fract(q_p.y / q_s) - 0.5) * 0.7);
    } else if (q_t == 2) {    // Rhombuses
        vec2 q_d = abs(fract(q_p / q_s) - 0.5);
        q_h = clamp(1.0 - (q_d.x + q_d.y) * 1.7, 0.0, 1.0);
        q_h = mix(q_h, smoothstep(0.0, 1.0, q_h), patternSmoothness / 100.0);
    } else if (q_t == 3) {    // Waves
        q_h = 0.5 + 0.25 * sin(q_p.x / q_s * 6.2831853 + sin(q_p.y / q_s * 3.1) * 1.6)
                  + 0.25 * sin(q_p.y / q_s * 6.2831853);
    } else if (q_t == 4) {    // Custom texture (falls back to strips)
        if (customTexture_connected)
            q_h = fx_luma(fx_straight(textureLod(customTexture, q_uv, 0.0)).rgb);
        else q_h = gw_profile(q_p.x / q_s);
    } else if (q_t == 5) {    // Grid tiles
        vec2 q_d = abs(fract(q_p / q_s) - 0.5);
        q_h = smoothstep(0.5, 0.18, max(q_d.x, q_d.y));
    } else if (q_t == 6) {    // Hex cells
        vec2 q_hp = q_p / q_s;
        q_hp.x *= 1.1547;
        vec2 q_id = floor(vec2(q_hp.x, q_hp.y + 0.5 * mod(floor(q_hp.x), 2.0)));
        vec2 q_f = fract(vec2(q_hp.x, q_hp.y + 0.5 * mod(floor(q_hp.x), 2.0))) - 0.5;
        q_h = clamp(1.0 - length(q_f) * 1.9, 0.0, 1.0);
        q_h *= 0.9 + 0.1 * fx_hash(q_id + float(seed));
    } else if (q_t == 7) {    // Bubbles
        vec2 q_id; float q_edge;
        float q_f1 = fx_voronoi(q_p / q_s + float(seed) * 0.13, q_id, q_edge);
        q_h = clamp(1.0 - q_f1 * 1.7, 0.0, 1.0);
        q_h = sqrt(q_h);
    } else if (q_t == 8) {    // Prism stripes
        q_h = fract(q_p.x / q_s);
        q_h = mix(q_h, smoothstep(0.0, 1.0, q_h), patternSmoothness / 100.0 * 0.6);
    } else {                  // Strips (default ribbed glass)
        q_h = gw_profile(q_p.x / q_s);
    }
    return clamp(q_h, 0.0, 1.0);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_src(uv);
    vec2 q_px = fx_px(uv);
    float q_e = 1.6;
    float q_h = gw_height(q_px, uv);
    float q_hx = gw_height(q_px + vec2(q_e, 0.0), uv + fx_uv(vec2(q_e, 0.0)));
    float q_hy = gw_height(q_px + vec2(0.0, q_e), uv + fx_uv(vec2(0.0, q_e)));
    vec2 q_grad = vec2(q_hx - q_h, q_hy - q_h) / q_e;
    // Per-element variation of the bend.
    float q_var = 1.0 + (fx_hash(floor(q_px / max(patternSize, 2.0)) +
                                  float(seed) * 7.7) - 0.5) *
                        elementVariation / 100.0 * 1.4;
    float q_bend = refraction / 100.0 * (ior - 1.0) * patternSize * 0.55 * q_var;
    vec2 q_off = q_grad * q_bend * 10.0 +
                 vec2(q_grad.x * xDisplacement, q_grad.y * yDisplacement) * 6.0;
    vec2 q_ruv = uv + fx_uv(q_off);
    // Frost: jitter the refracted sample and mix toward the blurred copy.
    vec2 q_jit = (fx_hash2(floor(q_px / max(frostScale, 0.5)) + float(seed)) - 0.5) *
                 frostiness / 100.0 * frostScale * 2.4;
    q_ruv += fx_uv(q_jit);
    float q_ca = chromaticAberration;
    vec3 q_rgb;
    vec4 q_c0 = fx_src(q_ruv);
    vec4 q_cb = textureLod(fxa, q_ruv, 0.0);
    float q_blur_mix = clamp(bluriness / 24.0 + frostiness / 100.0 * 0.55, 0.0, 1.0);
    vec4 q_base = mix(q_c0, q_cb, q_blur_mix);
    q_rgb = fx_straight(q_base).rgb;
    if (q_ca > 0.01) {
        vec2 q_cdir = normalize(q_grad + vec2(1e-5)) * q_ca;
        q_rgb.r = fx_straight(mix(fx_src(q_ruv + fx_uv(q_cdir)),
                                  textureLod(fxa, q_ruv + fx_uv(q_cdir), 0.0),
                                  q_blur_mix)).r;
        q_rgb.b = fx_straight(mix(fx_src(q_ruv - fx_uv(q_cdir)),
                                  textureLod(fxa, q_ruv - fx_uv(q_cdir), 0.0),
                                  q_blur_mix)).b;
    }
    float q_a = q_base.a;
    // Surface normal from the height field.
    vec3 q_n = normalize(vec3(-q_grad * lightingDepth / 100.0 * 14.0, 1.0));
    vec3 q_light = normalize(vec3((lightPosition - uv) * vec2(1.6, 1.6),
                                  max(lightHeight, 0.02)));
    vec3 q_half = normalize(q_light + vec3(0.0, 0.0, 1.0));
    float q_shin = mix(220.0, 6.0, roughness / 100.0);
    float q_spec = pow(max(dot(q_n, q_half), 0.0), q_shin) * specular / 100.0;
    float q_diff = clamp(dot(q_n, q_light), 0.0, 1.0);
    q_rgb *= 1.0 - shading / 100.0 * 0.55 * (1.0 - q_diff);
    q_rgb *= 1.0 - grooveShadow / 100.0 * 0.6 * smoothstep(0.45, 0.0, q_h);
    q_rgb = mix(q_rgb, q_rgb * tintColor.rgb * 1.6, tintAmount / 100.0);
    float q_fres = pow(1.0 - q_n.z, 2.2) * fresnel / 100.0;
    q_rgb += lightColor.rgb * (q_spec * 0.85 + q_fres * sheenAmount / 100.0 * 0.8);
    if (physicalGlass > 0.5) {
        // Softbox reflection: reflected view tested against a rotated rect,
        // averaged over a few jittered samples (Reflection Samples).
        vec3 q_refl = reflect(vec3(0.0, 0.0, -1.0), q_n);
        vec2 q_rp = fx_rot(q_refl.xy / max(q_refl.z, 0.05), -softboxRotation);
        float q_acc = 0.0;
        for (int q_i = 0; q_i < 32; ++q_i) {
            if (q_i >= reflectionSamples) break;
            vec2 q_j = (fx_hash2(vec2(float(q_i), float(seed))) - 0.5) *
                       roughness / 100.0 * 0.35;
            vec2 q_d = abs(q_rp + q_j) - vec2(softboxWidth, softboxHeight) / 100.0;
            q_acc += 1.0 - smoothstep(-0.06, 0.10, max(q_d.x, q_d.y));
        }
        q_acc /= max(float(reflectionSamples), 1.0);
        q_rgb += lightColor.rgb * q_acc * envFill / 100.0 * (0.25 + q_fres);
    }
    int q_view = int(floor(viewMode + 0.5));
    if (q_view == 1) q_rgb = vec3(q_h);
    if (q_view == 2) q_rgb = q_n * 0.5 + 0.5;
    if (q_view == 3) q_rgb = fx_straight(q_base).rgb;
    if (keepAlpha > 0.5) q_a = max(q_a, q_src.a);
    vec4 q_out = fx_out(vec4(max(q_rgb, vec3(0.0)), clamp(q_a, 0.0, 1.0)));
    q_out = mix(q_src, q_out, clamp(opacity / 100.0, 0.0, 1.0));
    return ps_finish(q_out, uv);
}
"""
GW_LOOKS = [
    ("Ribbed Glass Default", {}),
    ("Thin Reeds", {"patternSize": 13, "refraction": 95, "bluriness": 1.5,
                    "chromaticAberration": 1.2}),
    ("Wide Flutes", {"patternSize": 86, "patternSmoothness": 75, "refraction": 55,
                     "specular": 80}),
    ("ZigZag Pane", {"patternType": 1, "patternSize": 44, "refraction": 80}),
    ("Rhombus Blocks", {"patternType": 2, "patternSize": 72, "refraction": 65,
                        "grooveShadow": 55, "specular": 75}),
    ("Wavy Shower Glass", {"patternType": 3, "patternSize": 58, "frostiness": 55,
                           "bluriness": 9, "refraction": 60}),
    ("Frosted Pane", {"frostiness": 90, "frostScale": 5, "bluriness": 14,
                      "patternSize": 120, "specular": 30}),
    ("Prism Stripes", {"patternType": 8, "patternSize": 26, "chromaticAberration": 9,
                       "refraction": 110}),
    ("Bubble Wrap", {"patternType": 7, "patternSize": 40, "refraction": 85,
                     "elementVariation": 45}),
    ("Hex Lenses", {"patternType": 6, "patternSize": 52, "refraction": 75,
                    "tintAmount": 25, "tintColor": "#CFE8FF"}),
    ("Physical Softbox", {"physicalGlass": True, "softboxWidth": 55, "softboxHeight": 30,
                          "envFill": 70, "roughness": 18, "specular": 90}),
    ("Diagonal Moving Glass", {"patternAngle": 38, "scrollSpeed": 55, "patternSize": 30,
                               "warpAmount": 10}),
    ("Water IOR Ripples", {"patternType": 3, "ior": 1.33, "refraction": 130,
                           "patternSize": 90, "chromaticAberration": 4}),
]
write_plugin("glasswork", "Glasswork",
             "Footage seen through ribbed, fluted or patterned glass: strips, zigzags, "
             "rhombuses and waves refract with chromatic aberration, frost, specular "
             "light and an optional softbox reflection.",
             GW_PARAMS, GW_LOOKS,
             [(GW_BLUR, "fxa", 0.5, None), (GW_MAIN, None, None, {"fxa": "fxa"})], 96)


# ============================ HydroChrome ===================================
HC_PARAMS = [
    I("iterations", "Pattern: Iterations", 7, 1, 20),
    I("seed", "Pattern: Seed", 4, 0, 999),
    B("followCompTime", "Pattern: Follow Comp Time", True),
    F("timeOffset", "Pattern: Time Offset (s)", 0, -60, 60),
    F("timeSpeed", "Pattern: Time Speed", 1.0, -4, 4),
    F("patternScale", "Pattern: Scale", 2.6, 0.3, 12),
    F("patternStretch", "Pattern: Stretch", 1.0, 0.2, 4),
    F("turbulence", "Pattern: Turbulence (%)", 55, 0, 200),
    A("flowAngle", "Pattern: Flow Angle"),
    F("smoothness", "Pattern: Smoothness (%)", 50, 0, 100),
    F("detail", "Pattern: Detail (%)", 45, 0, 100),
    F("displace", "Transform: Displace (px)", 34, 0, 300),
    B("uniformDisplace", "Transform: Uniform Displace", True),
    F("displaceX", "Transform: Displace X (px)", 34, -300, 300),
    F("displaceY", "Transform: Displace Y (px)", 34, -300, 300),
    A("displaceAngle", "Transform: Displace Angle"),
    A("hue", "Colour: Hue"),
    F("chromatic", "Colour: Chromatic (px)", 5, 0, 60),
    F("adding", "Blending: Adding (%)", 45, 0, 100),
    F("power", "Blending: Power", 1.6, 0.1, 6),
    F("multiplier", "Blending: Multiplier (%)", 80, 0, 200),
    B("outputAlpha", "Blending: Output Alpha", False),
    C("chromeTop", "Chrome: Top Colour", "#F4F8FF"),
    C("chromeMid", "Chrome: Mid Colour", "#7E93B8"),
    C("chromeBottom", "Chrome: Bottom Colour", "#10151F"),
    F("envContrast", "Chrome: Environment Contrast (%)", 65, 0, 200),
    F("horizon", "Chrome: Horizon (%)", 52, 0, 100),
    F("fresnel", "Chrome: Fresnel (%)", 50, 0, 200),
    F("specular", "Chrome: Specular (%)", 60, 0, 300),
    A("lightAngle", "Chrome: Light Angle", -35),
    F("lightHeight", "Chrome: Light Height", 0.7, 0.02, 3),
    F("edgeDark", "Chrome: Edge Darkening (%)", 35, 0, 100),
    F("footageColor", "Chrome: Colour From Footage (%)", 25, 0, 100),
    F("abstractFill", "Chrome: Abstract Fill (%)", 0, 0, 100),
    F("filmThickness", "Iridescence: Film Thickness", 1.0, 0, 4),
    F("iridescence", "Iridescence: Amount (%)", 28, 0, 100),
    F("chromeContrast", "Chrome: Contrast (%)", 20, -100, 150),
    F("chromeSaturation", "Chrome: Saturation (%)", 90, 0, 300),
    B("invertPattern", "Pattern: Invert", False),
    E("viewMode", "View Mode", ["Result", "Pattern", "Displacement", "Chrome Only"], 0),
    F("opacity", "Opacity (%)", 100, 0, 100),
]
HC_PATTERN = r"""
vec4 aurea_main(vec2 uv) {
    // Iterative liquid pattern: fold the domain onto itself (Iterations),
    // then read a flowing height field from it. Encoded: r = height,
    // g/b = warp vector, a = 1.
    float q_t = (followCompTime > 0.5 ? aurea.time.x * timeSpeed : 0.0) + timeOffset;
    vec2 q_p = (uv - 0.5) * patternScale;
    q_p.x *= aurea.region.z / max(aurea.region.w, 1.0);
    q_p.y *= patternStretch;
    q_p = fx_rot(q_p, -flowAngle);
    q_p += vec2(float(seed) * 1.37, float(seed) * 2.11);
    vec2 q_warp = vec2(0.0);
    float q_amp = 0.55 + turbulence / 100.0 * 0.75;
    for (int q_i = 0; q_i < 20; ++q_i) {
        if (q_i >= iterations) break;
        float q_f = 1.0 + float(q_i) * (0.22 + detail / 100.0 * 0.35);
        vec2 q_fold = vec2(sin(q_p.y * q_f + q_t * 0.7 + float(q_i) * 1.7),
                           cos(q_p.x * q_f - q_t * 0.6 + float(q_i) * 2.3));
        q_warp += q_fold * q_amp / float(q_i + 1);
        q_p += q_fold * q_amp * 0.42;
    }
    float q_h = 0.5 + 0.5 * sin(q_p.x * 2.1 + q_p.y * 1.4 + q_warp.x * 2.6 - q_t * 0.8);
    q_h = mix(q_h, smoothstep(0.0, 1.0, q_h), smoothness / 100.0);
    if (invertPattern > 0.5) q_h = 1.0 - q_h;
    return vec4(clamp(q_h, 0.0, 1.0), q_warp.x * 0.25 + 0.5,
                q_warp.y * 0.25 + 0.5, 1.0);
}
"""
HC_MAIN = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_src(uv);
    vec4 q_pat = textureLod(fxa, uv, 0.0);
    float q_h = q_pat.r;
    float q_e = 2.0;
    float q_hx = textureLod(fxa, uv + fx_uv(vec2(q_e, 0.0)), 0.0).r;
    float q_hy = textureLod(fxa, uv + fx_uv(vec2(0.0, q_e)), 0.0).r;
    vec2 q_grad = vec2(q_hx - q_h, q_hy - q_h) / q_e;
    vec2 q_warp = (q_pat.gb - 0.5) * 4.0;
    // Displace the footage through the liquid.
    vec2 q_disp_amt = uniformDisplace > 0.5 ? vec2(displace) : vec2(displaceX, displaceY);
    vec2 q_off = fx_rot(q_grad * 26.0 + q_warp * 0.35, displaceAngle) * q_disp_amt;
    vec2 q_duv = uv + fx_uv(q_off);
    vec4 q_disp = fx_src(q_duv);
    vec3 q_foot = fx_straight(q_disp).rgb;
    if (chromatic > 0.01) {
        vec2 q_cdir = normalize(q_grad + vec2(1e-5)) * chromatic;
        q_foot.r = fx_straight(fx_src(q_duv + fx_uv(q_cdir))).r;
        q_foot.b = fx_straight(fx_src(q_duv - fx_uv(q_cdir))).b;
    }
    // Chrome shading: reflected normal reads a top/horizon/bottom ramp.
    vec3 q_n = normalize(vec3(-q_grad * 30.0, 1.0));
    float q_refl_y = clamp(0.5 - q_n.y * 1.4 - (horizon / 100.0 - 0.5), 0.0, 1.0);
    vec3 q_chrome = q_refl_y < 0.5
        ? mix(chromeBottom.rgb, chromeMid.rgb, q_refl_y * 2.0)
        : mix(chromeMid.rgb, chromeTop.rgb, (q_refl_y - 0.5) * 2.0);
    q_chrome = mix(vec3(fx_luma(q_chrome)), q_chrome, 0.4 + envContrast / 100.0);
    q_chrome *= 0.55 + q_h * 0.9;
    // Thin-film iridescence along the ripple.
    if (iridescence > 0.01) {
        float q_film = q_h * filmThickness * 6.2831853 + length(q_grad) * 40.0;
        vec3 q_irid = 0.5 + 0.5 * cos(q_film + vec3(0.0, 2.1, 4.2));
        q_chrome = mix(q_chrome, q_irid * (0.35 + q_h), iridescence / 100.0 * 0.65);
    }
    q_chrome = ps_hue(q_chrome, hue);
    q_chrome = ps_sat(q_chrome, chromeSaturation / 100.0);
    q_chrome = (q_chrome - 0.5) * (1.0 + chromeContrast / 100.0) + 0.5;
    q_chrome = mix(q_chrome, q_chrome * fx_straight(q_src).rgb * 2.4,
                   footageColor / 100.0);
    // Specular + fresnel + edge darkening sell the metal.
    vec3 q_light = normalize(vec3(fx_dir(lightAngle) * 0.8, max(lightHeight, 0.02)));
    vec3 q_half = normalize(q_light + vec3(0.0, 0.0, 1.0));
    q_chrome += vec3(pow(max(dot(q_n, q_half), 0.0), 90.0) * specular / 100.0 * 0.8);
    float q_fres = pow(1.0 - q_n.z, 2.0) * fresnel / 100.0;
    q_chrome += q_fres * chromeTop.rgb * 0.55;
    q_chrome *= 1.0 - edgeDark / 100.0 * clamp(length(q_grad) * 26.0, 0.0, 1.0) * 0.7;
    // Blending: Power shapes the chrome mask, Multiplier its coverage,
    // Adding keeps original footage under the chrome colour.
    float q_mask = pow(clamp(q_h * multiplier / 100.0, 0.0, 1.0), max(power, 0.05));
    vec3 q_rgb = mix(q_foot, q_chrome, q_mask);
    q_rgb += q_chrome * (adding / 100.0) * q_mask * 0.55;
    q_rgb = mix(q_rgb, q_chrome, abstractFill / 100.0);
    float q_a = max(q_disp.a, q_src.a);
    if (outputAlpha > 0.5) {
        q_rgb = q_chrome;
        q_a = clamp(q_mask * (0.35 + q_h), 0.0, 1.0);
    }
    int q_view = int(floor(viewMode + 0.5));
    if (q_view == 1) { q_rgb = vec3(q_h); q_a = 1.0; }
    if (q_view == 2) { q_rgb = vec3(q_grad * 14.0 + 0.5, q_h); q_a = 1.0; }
    if (q_view == 3) { q_rgb = q_chrome; q_a = 1.0; }
    vec4 q_out = fx_out(vec4(max(q_rgb, vec3(0.0)), clamp(q_a, 0.0, 1.0)));
    q_out = mix(q_src, q_out, clamp(opacity / 100.0, 0.0, 1.0));
    return ps_finish(q_out, uv);
}
"""
HC_LOOKS = [
    ("Liquid Chrome", {}),
    ("Abstract Mercury", {"abstractFill": 100, "iterations": 10, "chromeSaturation": 25,
                          "patternScale": 2.0, "power": 1.1}),
    ("Molten Gold", {"chromeTop": "#FFF3C4", "chromeMid": "#C9932B",
                     "chromeBottom": "#2A1802", "hue": 0, "iridescence": 8}),
    ("Iridescent Oil", {"iridescence": 90, "filmThickness": 2.2, "chromatic": 12,
                        "iterations": 12, "chromeSaturation": 160}),
    ("Sky Chrome Type", {"outputAlpha": True, "chromeTop": "#FFFFFF",
                         "chromeMid": "#8FC7FF", "chromeBottom": "#12305E",
                         "envContrast": 95, "power": 1.2}),
    ("Chrome Waves", {"patternStretch": 2.4, "flowAngle": 90, "iterations": 5,
                      "displace": 55, "patternScale": 3.4}),
    ("Soft Liquid", {"smoothness": 90, "turbulence": 25, "iterations": 4,
                     "displace": 18, "power": 2.4, "adding": 25}),
    ("Dark Chrome", {"chromeTop": "#B9C4D6", "chromeMid": "#39424F",
                     "chromeBottom": "#05070A", "edgeDark": 65, "specular": 110}),
    ("Rainbow Flow", {"hue": 140, "chromeSaturation": 210, "iridescence": 60,
                      "chromatic": 16, "multiplier": 120}),
    ("Frozen Pattern", {"followCompTime": False, "timeOffset": 3.5, "iterations": 9,
                        "detail": 70}),
    ("Heavy Displacement", {"displace": 120, "chromatic": 20, "adding": 70,
                            "multiplier": 130, "turbulence": 110}),
    ("Pastel Chrome", {"chromeTop": "#FFF0F6", "chromeMid": "#C9B8F2",
                       "chromeBottom": "#5E7FB8", "chromeSaturation": 70,
                       "abstractFill": 55}),
    ("Background Generator", {"outputAlpha": True, "abstractFill": 100,
                              "patternScale": 1.6, "timeSpeed": 0.5,
                              "multiplier": 150, "power": 0.9}),
]
write_plugin("hydrochrome", "HydroChrome",
             "Liquid chrome: an animated flowing metal pattern bends your footage, "
             "splits red and blue along the ripple and blends chrome colour over it, "
             "or outputs the pattern alone as a background.",
             HC_PARAMS, HC_LOOKS,
             [(HC_PATTERN, "fxa", 0.5, None), (HC_MAIN, None, None, {"fxa": "fxa"})], 96)

# ============================ MAD PAINTER ===================================
MP_PARAMS = [
    I("seed", "Seed", 6, 0, 999),
    F("paintFrames", "Paint Over Frames", 3, 1, 24),
    B("lightEnabled", "Light: Enabled", True),
    F("normalDepth", "Light: Normal Depth (%)", 55, -200, 200),
    F("lightSpread", "Light: Spread (%)", 45, 0, 100),
    P("lightPosition", "Light: Light Position", [0.3, 0.2]),
    F("lightSpecular", "Light: Light Specular (%)", 40, 0, 200),
    E("brushType", "Brush: Type",
      ["Procedural", "Brush 1 (Round)", "Brush 2 (Flat)", "Brush 3 (Dry)",
       "Brush 4 (Bristle)", "Brush 5 (Knife)", "Brush 6 (Round Dry)"], 0),
    F("sizeFills", "Brush: Size of Fills (px)", 34, 4, 160),
    F("sizeContours", "Brush: Size of Contours (px)", 18, 3, 100),
    F("sizeDetails", "Brush: Size of Details (px)", 8, 2, 60),
    F("thickness", "Brush: Thickness (%)", 100, 10, 300),
    F("brushLength", "Brush: Length (%)", 190, 30, 500),
    F("paintThickness", "Brush: Paint Thickness (%)", 45, 0, 100),
    F("spill", "Brush: Spill (%)", 20, 0, 100),
    F("randomize", "Brush: Randomize (%)", 45, 0, 100),
    E("background", "Look: Background", ["Original", "Black", "White", "Transparent"], 2),
    F("paintAmount", "Look: Paint Amount (%)", 92, 0, 100),
    F("strokeOpacity", "Stroke: Opacity (%)", 88, 0, 100),
    F("bristles", "Stroke: Bristles (%)", 45, 0, 100),
    F("bristleDensity", "Stroke: Bristle Density", 7, 1, 30),
    F("dryBrush", "Stroke: Dry Brush (%)", 18, 0, 100),
    F("followEdges", "Stroke: Follow Edges (%)", 85, 0, 100),
    A("angleOffset", "Stroke: Angle Offset"),
    F("curvature", "Stroke: Curvature (%)", 30, 0, 100),
    F("taper", "Stroke: Taper (%)", 55, 0, 100),
    F("edgeSoftness", "Stroke: Edge Softness (%)", 35, 0, 100),
    F("colourJitter", "Colour: Jitter (%)", 22, 0, 100),
    F("hueJitter", "Colour: Hue Jitter (deg)", 7, 0, 90),
    F("satJitter", "Colour: Saturation Jitter (%)", 16, 0, 100),
    F("valueJitter", "Colour: Value Jitter (%)", 14, 0, 100),
    F("simplify", "Colour: Simplify (steps)", 0, 0, 24),
    C("canvasColor", "Canvas: Colour", "#F4EFE3"),
    F("canvasTexture", "Canvas: Texture (%)", 30, 0, 100),
    F("canvasScale", "Canvas: Scale (px)", 3, 0.5, 16),
    F("impasto", "Paint: Impasto (%)", 50, 0, 200),
    F("gloss", "Paint: Gloss (%)", 35, 0, 100),
    F("detailThreshold", "Layers: Detail Threshold (%)", 38, 0, 100),
    F("contourThreshold", "Layers: Contour Threshold (%)", 30, 0, 100),
    F("boilFps", "Animation: Boil (fps, 0=off)", 0, 0, 30),
    B("keepAlpha", "Keep Alpha", True),
]
MP_BLUR = r"""
vec4 aurea_main(vec2 uv) {
    return fx_blur_src(uv, max(sizeContours * 0.32, 2.0), 32);
}
"""
MP_MAIN = r"""
// One stroke layer: jittered grid cells, elongated tapered strokes oriented
// by the structure of the blurred image, colour sampled at the stroke centre.
vec4 mp_layer(vec2 q_uv, vec2 q_px, float q_cell, float q_seed,
              float q_cover, out float q_height) {
    vec2 q_id = floor(q_px / q_cell);
    vec4 q_acc = vec4(0.0);
    float q_wsum = 0.0;
    q_height = 0.0;
    for (int q_y = -1; q_y <= 1; ++q_y) {
        for (int q_x = -1; q_x <= 1; ++q_x) {
            vec2 q_cid = q_id + vec2(float(q_x), float(q_y));
            vec2 q_rnd = fx_hash2(q_cid + q_seed);
            vec2 q_center = (q_cid + 0.5 + (q_rnd - 0.5) * 0.85) * q_cell;
            vec2 q_cuv = fx_uv(q_center);
            // Flow direction at the stroke centre (contour of blurred image).
            float q_e = max(q_cell * 0.35, 1.5);
            float q_gx = fx_luma(fx_straight(textureLod(fxa, q_cuv + fx_uv(vec2(q_e, 0.0)), 0.0)).rgb)
                       - fx_luma(fx_straight(textureLod(fxa, q_cuv - fx_uv(vec2(q_e, 0.0)), 0.0)).rgb);
            float q_gy = fx_luma(fx_straight(textureLod(fxa, q_cuv + fx_uv(vec2(0.0, q_e)), 0.0)).rgb)
                       - fx_luma(fx_straight(textureLod(fxa, q_cuv - fx_uv(vec2(0.0, q_e)), 0.0)).rgb);
            vec2 q_flow = length(vec2(q_gx, q_gy)) > 1e-4
                ? normalize(vec2(-q_gy, q_gx)) : vec2(1.0, 0.0);
            q_flow = fx_rot(q_flow, angleOffset +
                            (q_rnd.x - 0.5) * randomize / 100.0 * 1.1);
            q_flow = mix(vec2(cos(angleOffset), sin(angleOffset)), q_flow,
                         followEdges / 100.0);
            q_flow = normalize(q_flow + vec2(1e-5));
            vec2 q_perp = vec2(-q_flow.y, q_flow.x);
            vec2 q_d = q_px - q_center;
            float q_along = dot(q_d, q_flow);
            float q_across = dot(q_d, q_perp);
            q_across += curvature / 100.0 * q_along * q_along / max(q_cell * 3.0, 4.0) *
                        (q_rnd.y - 0.5) * 2.0;
            float q_len = q_cell * brushLength / 100.0 *
                          mix(1.0, 0.45 + q_rnd.y, randomize / 100.0);
            float q_wid = q_cell * 0.52 * thickness / 100.0;
            int q_bt = int(floor(brushType + 0.5));
            if (q_bt == 2) q_wid *= 0.72;
            if (q_bt == 5) { q_wid *= 1.25; q_len *= 0.8; }
            float q_u = q_along / max(q_len, 1.0);
            float q_v = q_across / max(q_wid, 0.5);
            float q_shape = 1.0 - (q_u * q_u * mix(0.4, 1.6, taper / 100.0) + q_v * q_v);
            if (q_bt == 1 || q_bt == 6) q_shape = 1.0 - (q_u * q_u + q_v * q_v) * 1.15;
            if (q_bt == 5) q_shape = 1.0 - max(abs(q_u) * 1.5, abs(q_v));
            float q_soft = mix(0.03, 0.45, edgeSoftness / 100.0);
            float q_alpha = smoothstep(0.0, q_soft, q_shape);
            if (q_alpha < 0.003) continue;
            // Bristles + dry brush breakup.
            float q_br = 0.5 + 0.5 * sin(q_v * bristleDensity * 3.14159 +
                                         q_rnd.x * 20.0);
            float q_dry_amt = dryBrush / 100.0 + (q_bt == 3 || q_bt == 6 ? 0.35 : 0.0);
            float q_dry = fx_noise(q_px / 3.1 + q_cid * 7.3);
            q_alpha *= 1.0 - bristles / 100.0 * 0.45 * q_br *
                             (q_bt == 4 ? 1.6 : 1.0);
            q_alpha *= smoothstep(q_dry_amt * 0.75, q_dry_amt * 0.75 + 0.35, q_dry + 0.25);
            q_alpha *= q_cover * strokeOpacity / 100.0;
            // Colour: centre sample, Paint Thickness mixes neighbours,
            // Spill lets it bleed across the edge.
            vec2 q_suv = q_cuv + fx_uv(q_perp * spill / 100.0 * q_cell * 0.4 *
                                       (q_rnd.x - 0.5));
            vec3 q_col = fx_straight(fx_src(q_suv)).rgb;
            vec3 q_neigh = fx_straight(textureLod(fxa, q_suv, 0.0)).rgb;
            q_col = mix(q_col, q_neigh, paintThickness / 100.0 * 0.75);
            if (simplify > 0.5) {
                float q_steps = max(simplify, 2.0);
                q_col = floor(q_col * q_steps + 0.5) / q_steps;
            }
            // Per-stroke colour jitter.
            vec3 q_hsv = fx_rgb2hsv(max(q_col, vec3(0.0)));
            q_hsv.x = fract(q_hsv.x + (q_rnd.x - 0.5) * hueJitter / 180.0 *
                            colourJitter / 50.0);
            q_hsv.y = clamp(q_hsv.y * (1.0 + (q_rnd.y - 0.5) * satJitter / 50.0 *
                                       colourJitter / 50.0), 0.0, 1.0);
            q_hsv.z = clamp(q_hsv.z * (1.0 + (fx_hash(q_cid + q_seed + 9.1) - 0.5) *
                                       valueJitter / 50.0 * colourJitter / 50.0), 0.0, 1.0);
            q_col = fx_hsv2rgb(q_hsv);
            // Impasto height: paint piles toward the stroke end.
            float q_h = q_alpha * (0.45 + 0.55 * smoothstep(-0.6, 0.8, q_u)) *
                        impasto / 100.0;
            q_acc += vec4(q_col * q_alpha, q_alpha);
            q_wsum += q_alpha;
            q_height = max(q_height, q_h);
        }
    }
    if (q_wsum < 1e-4) return vec4(0.0);
    return vec4(q_acc.rgb / q_wsum, clamp(q_wsum, 0.0, 1.0));
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_src(uv);
    vec2 q_px = fx_px(uv);
    float q_boil = boilFps > 0.01 ? floor(aurea.time.x * boilFps) : 0.0;
    float q_seed = float(seed) * 13.73 + q_boil * 5.1;
    // Local detail / contour energy decides which stroke sizes show.
    float q_detail = clamp(abs(fx_luma(fx_straight(q_src).rgb) -
                           fx_luma(fx_straight(textureLod(fxa, uv, 0.0)).rgb)) * 4.0,
                           0.0, 1.0);
    float q_e = 2.0;
    float q_gx = fx_luma(fx_straight(textureLod(fxa, uv + fx_uv(vec2(q_e, 0.0)), 0.0)).rgb)
               - fx_luma(fx_straight(textureLod(fxa, uv - fx_uv(vec2(q_e, 0.0)), 0.0)).rgb);
    float q_gy = fx_luma(fx_straight(textureLod(fxa, uv + fx_uv(vec2(0.0, q_e)), 0.0)).rgb)
               - fx_luma(fx_straight(textureLod(fxa, uv - fx_uv(vec2(0.0, q_e)), 0.0)).rgb);
    float q_contour = clamp(length(vec2(q_gx, q_gy)) * 3.4, 0.0, 1.0);
    float q_amt = paintAmount / 100.0;
    float q_h1; float q_h2; float q_h3;
    vec4 q_fill = mp_layer(uv, q_px, sizeFills, q_seed, q_amt, q_h1);
    float q_cov2 = q_amt * smoothstep(contourThreshold / 100.0 * 0.6,
                                      contourThreshold / 100.0 + 0.35, q_contour + 0.28);
    vec4 q_cont = mp_layer(uv, q_px, sizeContours, q_seed + 41.2, q_cov2, q_h2);
    float q_cov3 = q_amt * smoothstep(detailThreshold / 100.0 * 0.6,
                                      detailThreshold / 100.0 + 0.35, q_detail + 0.22);
    vec4 q_det = mp_layer(uv, q_px, sizeDetails, q_seed + 83.9, q_cov3, q_h3);
    // Canvas weave.
    vec2 q_weave = sin(q_px / max(canvasScale, 0.4) * 3.14159);
    float q_canvas_n = 1.0 + (q_weave.x * q_weave.y) * canvasTexture / 100.0 * 0.14;
    int q_bg = int(floor(background + 0.5));
    vec3 q_rgb = canvasColor.rgb * q_canvas_n;
    float q_a = 1.0;
    if (q_bg == 0) { q_rgb = fx_straight(q_src).rgb; q_a = q_src.a; }
    if (q_bg == 1) { q_rgb = vec3(0.0); q_a = 1.0; }
    if (q_bg == 3) { q_rgb = vec3(0.0); q_a = 0.0; }
    q_rgb = mix(q_rgb, q_fill.rgb, q_fill.a);
    q_rgb = mix(q_rgb, q_cont.rgb, q_cont.a);
    q_rgb = mix(q_rgb, q_det.rgb, q_det.a);
    q_a = clamp(q_a + max(q_fill.a, max(q_cont.a, q_det.a)) * (1.0 - q_a), 0.0, 1.0);
    // Paint over frames: earlier paint smears into this frame (history).
    if (paintFrames > 1.01) {
        vec4 q_hist = fx_straight(textureLod(aurea_history, uv, 0.0));
        float q_smear = clamp((paintFrames - 1.0) / 14.0, 0.0, 0.72);
        q_rgb = mix(q_rgb, q_hist.rgb, q_smear * q_hist.a);
    }
    // Impasto lighting from accumulated paint height.
    if (lightEnabled > 0.5) {
        float q_height = max(q_h1, max(q_h2, q_h3));
        vec2 q_ldir = normalize(lightPosition - uv + vec2(1e-4));
        float q_shade = q_height * normalDepth / 100.0;
        q_rgb *= 1.0 + q_shade * (lightSpread / 100.0 * 0.5 - 0.12);
        float q_spec = pow(clamp(q_height, 0.0, 1.0), 3.0) *
                       lightSpecular / 100.0 * gloss / 100.0;
        q_rgb += vec3(q_spec * 0.55) * (0.5 + 0.5 * q_ldir.x);
    }
    q_rgb *= q_canvas_n * 0.35 + 0.65;
    if (keepAlpha > 0.5 && q_bg != 3) q_a = max(q_a, q_src.a);
    return ps_finish(fx_out(vec4(max(q_rgb, vec3(0.0)), clamp(q_a, 0.0, 1.0))), uv);
}
"""
MP_LOOKS = [
    ("Van Gogh Strokes", {}),
    ("Impressionist Dabs", {"brushLength": 95, "thickness": 130, "sizeFills": 24,
                            "sizeContours": 15, "sizeDetails": 7, "colourJitter": 55,
                            "hueJitter": 16, "followEdges": 55}),
    ("Expressionist Swirls", {"curvature": 85, "brushLength": 280, "colourJitter": 70,
                              "satJitter": 45, "sizeFills": 42, "impasto": 85}),
    ("Thick Impasto", {"impasto": 160, "normalDepth": 110, "lightSpecular": 90,
                       "gloss": 70, "thickness": 140, "paintThickness": 65}),
    ("Palette Knife", {"brushType": 5, "brushLength": 150, "thickness": 160,
                       "edgeSoftness": 8, "bristles": 5, "simplify": 7}),
    ("Pointillism", {"brushType": 1, "brushLength": 70, "sizeFills": 13, "sizeContours": 10,
                     "sizeDetails": 6, "colourJitter": 65, "followEdges": 20}),
    ("Watercolour Wash", {"strokeOpacity": 42, "paintAmount": 70, "edgeSoftness": 80,
                          "dryBrush": 5, "impasto": 8, "lightEnabled": False,
                          "canvasTexture": 55}),
    ("Dry Brush Sketch", {"brushType": 3, "dryBrush": 65, "paintAmount": 62,
                          "background": 2, "strokeOpacity": 70, "simplify": 5}),
    ("Fine Detail Portrait", {"sizeFills": 20, "sizeContours": 11, "sizeDetails": 5,
                              "detailThreshold": 18, "contourThreshold": 15,
                              "brushLength": 160}),
    ("Boiling Paint 12fps", {"boilFps": 12, "randomize": 65, "paintFrames": 2}),
    ("Diagonal Strokes", {"followEdges": 5, "angleOffset": 38, "brushLength": 240,
                          "sizeFills": 28}),
    ("Pastel On Black", {"background": 1, "strokeOpacity": 75, "edgeSoftness": 65,
                         "impasto": 20, "colourJitter": 40, "canvasColor": "#181818"}),
    ("Motion Smear Paint", {"paintFrames": 14, "brushLength": 260, "spill": 55,
                            "paintThickness": 70}),
]
write_plugin("mad-painter", "MAD PAINTER",
             "Paint like Van Gogh: GPU brush strokes follow your footage, large fills, "
             "contour strokes and fine detail dabs, lit like thick impasto paint over "
             "canvas, original, black or transparency.",
             MP_PARAMS, MP_LOOKS,
             [(MP_BLUR, "fxa", 0.5, None), (MP_MAIN, None, None, {"fxa": "fxa"})], 64,
             uses=["history"])


# ---- shared motion estimation pass (Extractor / Mosh) ---------------------
# Block search of the current frame against history (or a reference layer).
# Encodes: rg = motion vector (px, /128 + 0.5), b = speed, a = frame diff.
MOTION_PASS = r"""
vec4 ps_prev(vec2 q_uv) {
    if (refLayer_connected) return textureLod(refLayer, q_uv, 0.0);
    return textureLod(aurea_history, q_uv, 0.0);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_cur = fx_src(uv);
    vec4 q_prev = ps_prev(uv);
    float q_diff = length(fx_straight(q_cur).rgb - fx_straight(q_prev).rgb) * 0.577;
    vec2 q_best = vec2(0.0);
    float q_best_err = 1e9;
    float q_step = max(searchRadius, 2.0) / 3.0;
    vec3 q_cl = fx_straight(q_cur).rgb;
    for (int q_y = -3; q_y <= 3; ++q_y) {
        for (int q_x = -3; q_x <= 3; ++q_x) {
            vec2 q_off = vec2(float(q_x), float(q_y)) * q_step;
            vec3 q_pl = fx_straight(ps_prev(uv + fx_uv(q_off))).rgb;
            float q_err = length(q_cl - q_pl) +
                          length(q_off) / max(searchRadius, 1.0) * motionBias / 100.0 * 0.25;
            if (q_err < q_best_err) { q_best_err = q_err; q_best = q_off; }
        }
    }
    // Sub-step refine around the winner (imagePrep pre-blurs via the
    // half-res pass; smoothing blends the vector toward the local average).
    vec2 q_avg = vec2(0.0);
    for (int q_i = 0; q_i < 4; ++q_i) {
        vec2 q_o = vec2(q_i == 0 ? 6.0 : (q_i == 1 ? -6.0 : 0.0),
                        q_i == 2 ? 6.0 : (q_i == 3 ? -6.0 : 0.0));
        vec4 q_n = fx_src(uv + fx_uv(q_o));
        q_avg += q_o * clamp(length(fx_straight(q_n).rgb - q_cl), 0.0, 1.0);
    }
    q_best = mix(q_best, q_best + q_avg * 0.08, smoothing / 100.0 * 0.5);
    float q_speed = length(q_best);
    float q_conf = clamp(q_diff * 3.0 - q_best_err, 0.0, 1.0);
    q_best *= mix(0.25, 1.0, q_conf + imagePrep / 400.0);
    return vec4(clamp(q_best / 128.0 + 0.5, 0.0, 1.0),
                clamp(q_speed / max(searchRadius, 1.0), 0.0, 1.0),
                clamp(q_diff, 0.0, 1.0));
}
"""

# ============================ Motion Extractor ==============================
ME_PARAMS = [
    I("frames", "Frames", 14, 3, 50),
    F("framesOffset", "Frames Offset", 1.0, 0.1, 8),
    F("framesFade", "Frames Fade (%)", 55, 0, 100),
    E("blendingMode", "Blending Mode", ["Add", "Screen", "Max", "Average"], 0),
    E("diffAlgorithm", "Difference Algorithm", ["Difference", "Subtract", "Signed"], 0),
    F("motionAmplification", "Motion Amplification (%)", 35, 0, 300),
    F("chromaticAberration", "Chromatic Aberration (px)", 4, 0, 60),
    B("normalizeMotion", "Normalize", True),
    E("outputMode", "Output", ["Motion", "Source", "Luma", "Matte", "Signed Relief"], 0),
    F("gain", "Gain (%)", 160, 0, 600),
    F("threshold", "Threshold (%)", 4, 0, 90),
    F("softness", "Softness (%)", 30, 0, 100),
    F("denoise", "Denoise (px)", 2.5, 0, 24),
    B("lumaOnly", "Luma Only", False),
    B("invertMotion", "Invert Motion", False),
    E("background", "Background", ["Black", "Transparent", "Original (Dimmed)", "Grey"], 0),
    C("bgColor", "Background Colour", "#000000"),
    F("staticDim", "Static Dim (%)", 72, 0, 100),
    C("tintColor", "Tint Colour", "#FFFFFF"),
    F("tintAmount", "Tint Amount (%)", 0, 0, 100),
    F("edgeBoost", "Edge Boost (%)", 25, 0, 200),
    C("edgeColor", "Edge Colour", "#7FD4FF"),
    F("glowAmount", "Glow Amount (%)", 45, 0, 200),
    F("glowRadius", "Glow Radius (px)", 14, 0, 90),
    F("trailBlur", "Trail Blur (px)", 3, 0, 40),
    F("searchRadius", "Motion Search Radius (px)", 36, 4, 160),
    F("motionBias", "Motion Bias (%)", 35, 0, 100),
    F("smoothing", "Vector Smoothing (%)", 40, 0, 100),
    F("imagePrep", "Image Prep (%)", 30, 0, 100),
    L("refLayer", "Reference Layer (optional)"),
    F("refOpacity", "Reference Opacity (%)", 100, 0, 100),
    F("trailHue", "Trails: Hue Rotate (deg)", 0, -180, 180),
    F("trailSaturation", "Trails: Saturation (%)", 115, 0, 300),
    F("trailContrast", "Trails: Contrast (%)", 10, -100, 150),
    F("echoSpacing", "Trails: Echo Spacing (px)", 6, 0, 80),
    B("keepAlpha", "Keep Alpha", False),
    E("viewMode", "View Mode", ["Result", "Motion Vectors", "Difference"], 0),
    F("opacity", "Opacity (%)", 100, 0, 100),
    F("motionFloor", "Motion Floor (%)", 0, 0, 50),
    F("highlightBoost", "Highlight Boost (%)", 20, 0, 200),
    I("seed", "Seed", 2, 0, 999),
]
ME_BLUR = r"""
vec4 aurea_main(vec2 uv) {
    // Denoise + glow source: blurred motion/diff field.
    return fx_blur_tex(fxa, uv, max(denoise, glowRadius * 0.4) + trailBlur * 0.3, 24);
}
"""
ME_MAIN = r"""
vec4 me_prev(vec2 q_uv) {
    if (refLayer_connected)
        return mix(fx_src(q_uv), textureLod(refLayer, q_uv, 0.0), refOpacity / 100.0);
    return textureLod(aurea_history, q_uv, 0.0);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_src(uv);
    vec4 q_motion_tex = textureLod(fxa, uv, 0.0);
    vec4 q_blur_tex = textureLod(fxb, uv, 0.0);
    vec2 q_vec = (q_motion_tex.rg - 0.5) * 128.0;
    vec4 q_prev = me_prev(uv);
    vec3 q_cur = fx_straight(q_src).rgb;
    vec3 q_old = fx_straight(q_prev).rgb;
    int q_algo = int(floor(diffAlgorithm + 0.5));
    vec3 q_diff_rgb = abs(q_cur - q_old);
    if (q_algo == 1) q_diff_rgb = max(q_cur - q_old, vec3(0.0));
    if (q_algo == 2) q_diff_rgb = q_cur - q_old + 0.5;
    if (lumaOnly > 0.5) q_diff_rgb = vec3(fx_luma(q_diff_rgb));
    float q_mag = clamp(length(q_diff_rgb) * 0.9 + q_motion_tex.a * 0.45, 0.0, 1.5);
    // Denoise: trust the blurred field where the raw diff is speckly.
    q_mag = mix(q_mag, q_blur_tex.a * 1.4, clamp(denoise / 18.0, 0.0, 0.8));
    float q_thr = threshold / 100.0;
    float q_soft = max(softness / 100.0 * 0.35, 0.001);
    float q_gate = smoothstep(q_thr, q_thr + q_soft, q_mag);
    q_gate = max(q_gate, motionFloor / 100.0);
    vec3 q_motion_img = q_diff_rgb * gain / 100.0 * q_gate;
    // Accumulate echoes of the diff field along the motion (Frames/offset),
    // warped by Motion Amplification.
    vec2 q_dir = length(q_vec) > 0.5 ? normalize(q_vec) : vec2(0.0, 1.0);
    float q_amp = 1.0 + motionAmplification / 100.0;
    vec3 q_trail = q_motion_img;
    float q_fade = pow(1.0 - framesFade / 100.0, 0.55);
    int q_echoes = int(clamp(float(frames) / 2.0, 2.0, 14.0));
    for (int q_i = 1; q_i < 14; ++q_i) {
        if (q_i >= q_echoes) break;
        float q_k = float(q_i);
        vec2 q_euv = uv - fx_uv(q_dir * echoSpacing * framesOffset * q_k * q_amp +
                                q_vec * 0.22 * q_k +
                                (fx_hash2(vec2(q_k, float(seed))) - 0.5) * 2.0);
        vec4 q_et = textureLod(fxa, q_euv, 0.0);
        vec3 q_echo = vec3(q_et.a) * q_cur * 1.6 * gain / 100.0;
        float q_w = pow(q_fade, q_k) * (1.0 - q_k / float(q_echoes + 1));
        int q_bm = int(floor(blendingMode + 0.5));
        if (q_bm == 0) q_trail += q_echo * q_w;
        else if (q_bm == 1) q_trail = q_trail + q_echo * q_w - q_trail * q_echo * q_w;
        else if (q_bm == 2) q_trail = max(q_trail, q_echo * q_w * 1.4);
        else q_trail = mix(q_trail, q_echo, q_w * 0.5);
    }
    // Chromatic aberration split along motion.
    if (chromaticAberration > 0.01) {
        vec2 q_co = fx_uv(q_dir * chromaticAberration);
        q_trail.r = textureLod(fxa, uv + q_co, 0.0).a * gain / 100.0 * q_cur.r * 1.7 +
                    q_trail.r * 0.45;
        q_trail.b = textureLod(fxa, uv - q_co, 0.0).a * gain / 100.0 * q_cur.b * 1.7 +
                    q_trail.b * 0.45;
    }
    if (normalizeMotion > 0.5) q_trail = q_trail / (0.35 + q_trail) * 1.15;
    q_trail *= 1.0 + highlightBoost / 100.0 * smoothstep(0.5, 1.0, fx_luma(q_trail));
    // Edge emphasis on the moving contours.
    float q_edge = clamp(abs(q_motion_tex.a - q_blur_tex.a) * 5.0, 0.0, 1.0);
    q_trail += edgeColor.rgb * q_edge * edgeBoost / 100.0 * 0.6;
    // Glow from the blurred field.
    q_trail += q_blur_tex.a * glowAmount / 100.0 * vec3(0.75, 0.85, 1.0) *
               clamp(glowRadius / 30.0, 0.2, 1.6) * q_cur * 2.0;
    q_trail = ps_hue(q_trail, radians(trailHue));
    q_trail = ps_sat(q_trail, trailSaturation / 100.0);
    q_trail = (q_trail - 0.5) * (1.0 + trailContrast / 100.0) + 0.5;
    if (tintAmount > 0.01)
        q_trail = mix(q_trail, tintColor.rgb * fx_luma(q_trail) * 2.0,
                      tintAmount / 100.0);
    float q_matte = clamp(fx_luma(max(q_trail, vec3(0.0))) * 1.6 + q_gate * 0.35,
                          0.0, 1.0);
    if (invertMotion > 0.5) { q_trail = vec3(1.0) - clamp(q_trail, 0.0, 1.0);
                               q_matte = 1.0 - q_matte; }
    int q_bg = int(floor(background + 0.5));
    vec3 q_bg_rgb = bgColor.rgb;
    float q_bg_a = 1.0;
    if (q_bg == 1) q_bg_a = 0.0;
    if (q_bg == 2) { q_bg_rgb = q_cur * (1.0 - staticDim / 100.0); q_bg_a = q_src.a; }
    if (q_bg == 3) q_bg_rgb = vec3(0.18);
    int q_out_mode = int(floor(outputMode + 0.5));
    vec3 q_rgb;
    float q_a;
    if (q_out_mode == 1) {          // Source: footage only where it moves
        q_rgb = mix(q_bg_rgb, q_cur * (0.6 + q_trail), q_matte);
        q_a = mix(q_bg_a, q_src.a, q_matte);
    } else if (q_out_mode == 2) {   // Luma matte
        q_rgb = vec3(q_matte); q_a = 1.0;
    } else if (q_out_mode == 3) {   // Matte as alpha
        q_rgb = q_cur; q_a = q_matte;
    } else if (q_out_mode == 4) {   // Signed relief
        q_rgb = clamp(q_cur - q_old + 0.5, 0.0, 1.0) * q_gate + q_bg_rgb * (1.0 - q_gate);
        q_a = 1.0;
    } else {                        // Motion
        q_rgb = q_bg_rgb + q_trail;
        q_a = clamp(q_bg_a + q_matte * (1.0 - q_bg_a), 0.0, 1.0);
    }
    int q_view = int(floor(viewMode + 0.5));
    if (q_view == 1) {
        float q_ang = atan(q_vec.y, q_vec.x) / 6.2831853 + 0.5;
        q_rgb = fx_hsv2rgb(vec3(q_ang, 0.85, clamp(q_motion_tex.b * 1.6, 0.0, 1.0)));
        q_a = 1.0;
    }
    if (q_view == 2) { q_rgb = q_diff_rgb * gain / 100.0; q_a = 1.0; }
    if (keepAlpha > 0.5) q_a = q_src.a;
    vec4 q_out = fx_out(vec4(max(q_rgb, vec3(0.0)), clamp(q_a, 0.0, 1.0)));
    q_out = mix(q_src, q_out, clamp(opacity / 100.0, 0.0, 1.0));
    return ps_finish(q_out, uv);
}
"""
ME_LOOKS = [
    ("Glowing Motion Trails", {}),
    ("Long Echoes", {"frames": 42, "framesOffset": 1.6, "framesFade": 28,
                     "echoSpacing": 11, "gain": 190}),
    ("Spaced Ghosts", {"frames": 24, "framesOffset": 4.0, "echoSpacing": 22,
                       "blendingMode": 2, "motionAmplification": 10}),
    ("One-Sided Subtract", {"diffAlgorithm": 1, "gain": 220, "threshold": 2,
                            "chromaticAberration": 0}),
    ("Movers In Colour", {"outputMode": 1, "background": 2, "staticDim": 88,
                          "gain": 150, "glowAmount": 25}),
    ("Motion Matte Luma", {"outputMode": 2, "threshold": 6, "softness": 45,
                           "denoise": 5, "normalizeMotion": True}),
    ("Matte Alpha Cutout", {"outputMode": 3, "threshold": 3, "gain": 200}),
    ("Neon Outlines", {"edgeBoost": 160, "edgeColor": "#FF4FD8", "gain": 90,
                       "glowAmount": 90, "tintAmount": 35, "tintColor": "#2840FF"}),
    ("Chromatic Smear", {"motionAmplification": 190, "chromaticAberration": 22,
                         "frames": 30, "trailBlur": 9}),
    ("Faint Life Reveal", {"gain": 420, "threshold": 1, "normalizeMotion": True,
                           "denoise": 6, "highlightBoost": 60}),
    ("Static Only Invert", {"invertMotion": True, "outputMode": 1, "background": 0,
                            "gain": 120}),
    ("Signed Relief", {"outputMode": 4, "diffAlgorithm": 2, "gain": 140,
                       "background": 3}),
    ("Rainbow Trails", {"trailHue": 120, "trailSaturation": 220,
                        "chromaticAberration": 14, "frames": 36}),
]
write_plugin("motion-extractor", "Motion Extractor",
             "Reveal the motion hidden in your footage: still areas turn black and only "
             "what moves remains, accumulated into glowing trails, source-only movers "
             "or a luma motion matte. Needs moving footage.",
             ME_PARAMS, ME_LOOKS,
             [(MOTION_PASS, "fxa", 0.5, None),
              (ME_BLUR, "fxb", 0.5, {"fxa": "fxa"}),
              (ME_MAIN, None, None, {"fxa": "fxa", "fxb": "fxb"})], 96,
             uses=["history"])

# ============================ Motion Mosh ===================================
MM_PARAMS = [
    I("frames", "Motion: Frames", 12, 3, 50),
    F("framesOffset", "Motion: Frames Offset", 1.0, -8, 8),
    F("minVelocity", "Motion: Min Velocity (px)", 1.5, 0, 60),
    F("maxVelocity", "Motion: Max Velocity (px)", 90, 5, 300),
    A("motionAngle", "Motion: Motion Angle"),
    F("motionSize", "Motion: Motion Size (px)", 42, 2, 240),
    F("amount", "Look: Amount (%)", 72, 0, 100),
    F("trails", "Look: Trails (%)", 55, 0, 100),
    F("displacement", "Look: Displacement (%)", 85, 0, 300),
    F("chromatic", "Look: Chromatic (px)", 6, 0, 60),
    A("chromaticOffset", "Look: Chromatic Offset"),
    B("premultiply", "Look: Premultiply", False),
    F("blockSize", "Blocks: Block Size (px)", 16, 2, 128),
    F("blockAmount", "Blocks: Block Amount (%)", 35, 0, 100),
    F("residual", "Codec: Residual (%)", 22, 0, 100),
    E("residualMode", "Codec: Residual Mode", ["Colour", "Luma Only", "Chroma Only"], 0),
    F("heal", "Codec: Heal (%)", 18, 0, 100),
    I("refreshInterval", "Codec: Refresh Every (frames)", 0, 0, 240),
    B("insertIFrame", "Codec: Insert I-Frame", False),
    F("chromaDrift", "Codec: Chroma Drift (px)", 3, 0, 40),
    F("vectorGain", "Vectors: Gain (%)", 110, 0, 400),
    A("vectorRotate", "Vectors: Rotate"),
    F("vectorJitter", "Vectors: Jitter (px)", 2, 0, 40),
    F("drift", "Vectors: Drift (px)", 0, -80, 80),
    A("driftAngle", "Vectors: Drift Angle", 180),
    F("searchRadius", "Vectors: Search Radius (px)", 44, 4, 180),
    F("smoothing", "Vectors: Smoothing (%)", 45, 0, 100),
    F("motionBias", "Vectors: Motion Bias (%)", 35, 0, 100),
    F("imagePrep", "Vectors: Image Prep (%)", 30, 0, 100),
    L("refLayer", "Reference Layer (optional)"),
    L("maskLayer", "Mosh Mask Layer"),
    E("maskChannel", "Mask Channel", CHAN_OPTS, 4),
    B("invertMask", "Invert Mask", False),
    I("seed", "Seed", 8, 0, 999),
    B("freezeStatic", "Freeze Static Areas", False),
    F("saturationBoost", "Look: Saturation Boost (%)", 112, 0, 300),
    F("contrastBoost", "Look: Contrast Boost (%)", 8, -100, 150),
    B("keepAlpha", "Keep Alpha", True),
    E("viewMode", "View Mode", ["Result", "Motion Vectors", "Blocks", "Difference"], 0),
    F("opacity", "Opacity (%)", 100, 0, 100),
    F("edgeAware", "Vectors: Edge Aware (%)", 40, 0, 100),
]
MM_MAIN = r"""
vec4 mm_prev(vec2 q_uv) {
    if (refLayer_connected) return textureLod(refLayer, q_uv, 0.0);
    return textureLod(aurea_history, q_uv, 0.0);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_src(uv);
    vec2 q_px = fx_px(uv);
    // Block-quantised motion sampling.
    vec2 q_block_uv = uv;
    if (blockAmount > 0.01) {
        vec2 q_bp = (floor(q_px / max(blockSize, 1.0)) + 0.5) * blockSize;
        q_block_uv = mix(uv, fx_uv(q_bp), blockAmount / 100.0);
    }
    vec4 q_mt = textureLod(fxa, q_block_uv, 0.0);
    vec2 q_vec = (q_mt.rg - 0.5) * 128.0;
    float q_speed = length(q_vec);
    // Velocity window: ignore jitter below Min, cuts above Max.
    float q_gate = smoothstep(minVelocity, minVelocity + 4.0, q_speed) *
                   (1.0 - smoothstep(maxVelocity, maxVelocity * 1.5, q_speed));
    if (premultiply > 0.5) q_gate *= q_src.a;
    q_vec = fx_rot(q_vec, motionAngle + vectorRotate) * vectorGain / 100.0;
    q_vec = clamp(q_vec, vec2(-motionSize), vec2(motionSize));
    vec2 q_block_id = floor(q_px / max(blockSize, 1.0));
    q_vec += (fx_hash2(q_block_id + float(seed)) - 0.5) * vectorJitter * 2.0;
    q_vec += fx_dir(driftAngle) * drift;
    // Drag the older image along the motion, echoing over Frames.
    vec2 q_drag = q_vec * displacement / 100.0 * q_gate;
    vec3 q_mosh = vec3(0.0);
    float q_wsum = 0.0;
    int q_echoes = int(clamp(float(frames) / 2.0, 2.0, 12.0));
    float q_step_sign = framesOffset < 0.0 ? -1.0 : 1.0;
    for (int q_i = 0; q_i < 12; ++q_i) {
        if (q_i >= q_echoes) break;
        float q_k = float(q_i) / float(max(q_echoes - 1, 1));
        vec2 q_euv = uv - fx_uv(q_drag * q_k * abs(framesOffset) * q_step_sign);
        vec3 q_echo = fx_straight(mm_prev(q_euv)).rgb;
        float q_w = mix(1.0, 0.25, q_k) * (0.4 + trails / 100.0);
        q_mosh += q_echo * q_w;
        q_wsum += q_w;
    }
    q_mosh /= max(q_wsum, 1e-4);
    // Chromatic split along motion + chroma drift.
    if (chromatic > 0.01 || chromaDrift > 0.01) {
        vec2 q_cdir = fx_rot(normalize(q_vec + vec2(1e-4)), chromaticOffset);
        vec2 q_co = fx_uv(q_cdir * chromatic + vec2(chromaDrift, 0.0));
        q_mosh.r = fx_straight(mm_prev(uv - fx_uv(q_drag) + q_co)).r * 0.65 +
                   q_mosh.r * 0.35;
        q_mosh.b = fx_straight(mm_prev(uv - fx_uv(q_drag) - q_co)).b * 0.65 +
                   q_mosh.b * 0.35;
    }
    vec3 q_cur = fx_straight(q_src).rgb;
    // Residual: the true frame detail the codec would have sent.
    if (residual > 0.01) {
        vec3 q_res = q_cur - fx_straight(mm_prev(uv)).rgb;
        int q_rm = int(floor(residualMode + 0.5));
        if (q_rm == 1) q_res = vec3(fx_luma(q_res));
        if (q_rm == 2) q_res = q_res - vec3(fx_luma(q_res));
        q_mosh += q_res * residual / 100.0;
    }
    float q_mix_amt = amount / 100.0 * mix(0.35, 1.0, q_gate);
    if (freezeStatic > 0.5) q_mix_amt *= q_gate;
    vec3 q_rgb = mix(q_cur, q_mosh, clamp(q_mix_amt, 0.0, 1.0));
    // Heal toward the true frame; refresh / I-frame resets the mosh.
    q_rgb = mix(q_rgb, q_cur, heal / 100.0 * 0.6);
    float q_frame = aurea.time.y;
    if (insertIFrame > 0.5) q_rgb = q_cur;
    if (refreshInterval > 0 && mod(q_frame, float(refreshInterval)) < 0.5)
        q_rgb = q_cur;
    // Edge-aware cleanup: keep crisp edges from the current frame.
    float q_edge = clamp(q_mt.a * edgeAware / 100.0, 0.0, 0.6);
    q_rgb = mix(q_rgb, q_cur, q_edge * 0.35);
    if (maskLayer_connected) {
        float q_m = ps_chan(textureLod(maskLayer, uv, 0.0), maskChannel);
        if (invertMask > 0.5) q_m = 1.0 - q_m;
        q_rgb = mix(q_cur, q_rgb, clamp(q_m, 0.0, 1.0));
    }
    q_rgb = ps_sat(q_rgb, saturationBoost / 100.0);
    q_rgb = (q_rgb - 0.5) * (1.0 + contrastBoost / 100.0) + 0.5;
    int q_view = int(floor(viewMode + 0.5));
    if (q_view == 1) {
        float q_ang = atan(q_vec.y, q_vec.x) / 6.2831853 + 0.5;
        q_rgb = fx_hsv2rgb(vec3(q_ang, 0.85, clamp(q_mt.b * 1.7, 0.0, 1.0)));
    }
    if (q_view == 2) {
        vec2 q_f = abs(fract(q_px / max(blockSize, 1.0)) - 0.5);
        q_rgb = mix(q_rgb, vec3(1.0, 0.2, 0.8),
                    smoothstep(0.46, 0.5, max(q_f.x, q_f.y)) * 0.8);
    }
    if (q_view == 3) q_rgb = abs(q_cur - q_mosh) * 2.0;
    float q_a = keepAlpha > 0.5 ? q_src.a : 1.0;
    vec4 q_out = fx_out(vec4(max(q_rgb, vec3(0.0)), clamp(q_a, 0.0, 1.0)));
    q_out = mix(q_src, q_out, clamp(opacity / 100.0, 0.0, 1.0));
    return ps_finish(q_out, uv);
}
"""
MM_LOOKS = [
    ("Classic Datamosh", {}),
    ("Bloom", {"vectorGain": 260, "displacement": 160, "amount": 88, "trails": 80}),
    ("Melting Colour", {"displacement": 220, "chromatic": 18, "saturationBoost": 170,
                        "heal": 4, "frames": 26}),
    ("Big Blocks", {"blockSize": 42, "blockAmount": 92, "vectorJitter": 7,
                    "displacement": 120}),
    ("Fine Smear", {"blockSize": 6, "blockAmount": 12, "displacement": 95,
                    "smoothing": 75, "chromatic": 3}),
    ("Pure Smear", {"residual": 0, "heal": 0, "amount": 96, "trails": 90,
                    "frames": 34}),
    ("Chroma Split", {"chromatic": 30, "chromaDrift": 14, "chromaticOffset": 35,
                      "residualMode": 2}),
    ("Waterfall Drift", {"drift": 34, "driftAngle": 180, "displacement": 130,
                         "trails": 85}),
    ("Broken Stream", {"blockAmount": 80, "blockSize": 24, "vectorJitter": 16,
                       "refreshInterval": 48, "residual": 45}),
    ("Reverse Vectors", {"vectorRotate": 180, "displacement": 140, "amount": 85}),
    ("Slow Heal", {"heal": 55, "amount": 60, "frames": 8, "displacement": 70}),
    ("Refresh Every Second", {"refreshInterval": 24, "amount": 90,
                              "displacement": 170, "trails": 75}),
    ("Future Frames", {"framesOffset": -2.5, "displacement": 150, "chromatic": 12,
                       "frames": 20}),
]
write_plugin("motion-mosh", "Motion Mosh",
             "Datamoshing in real time with no export round trip: pixel motion is "
             "estimated over previous frames and the older image is dragged along it, "
             "melting into trails with RGB fringing. Needs moving footage.",
             MM_PARAMS, MM_LOOKS,
             [(MOTION_PASS, "fxa", 0.5, None),
              (MM_MAIN, None, None, {"fxa": "fxa"})], 128,
             uses=["history"])

# ============================ Pixel Galactic ================================
PG_PARAMS = [
    I("trailFrames", "Trails: Trail Frames", 60, 2, 400),
    F("trailFade", "Trails: Trail Fade (%)", 42, 0, 100),
    F("bufferSize", "Block Mixing: Buffer Size (%)", 38, 4, 100),
    F("blockSizeX", "Block Mixing: Block Size X (px)", 18, 2, 160),
    F("blockSizeY", "Block Mixing: Block Size Y (px)", 18, 2, 160),
    B("blockUniform", "Block Mixing: Block Size Uniform", True),
    F("blockDriftX", "Block Mixing: Block Drift X (px)", 3.5, -60, 60),
    F("blockDriftY", "Block Mixing: Block Drift Y (px)", -6, -60, 60),
    F("chromaticOffset", "Block Mixing: Chromatic Offset (px)", 4, 0, 50),
    F("noiseIntensity", "Noise: Noise Intensity (%)", 16, 0, 100),
    F("noiseLength", "Noise: Injection Length (%)", 35, 0, 100),
    B("preTrailNoise", "Noise: Pre-Trail Noise", False),
    B("motionOnlyNoise", "Noise: Motion-Only Noise", True),
    B("blendWithSource", "Motion Mask: Blend With Source", True),
    F("motionThreshold", "Motion Mask: Motion Threshold (%)", 9, 0, 90),
    F("motionFeather", "Motion Mask: Motion Feather (%)", 40, 0, 100),
    B("maskPreview", "Motion Mask: Mask Preview", False),
    F("driftRandom", "Drift: Random (%)", 55, 0, 100),
    I("changeEvery", "Drift: Change Every (frames)", 9, 1, 120),
    F("noiseDrift", "Drift: Turbulent Drift (px)", 5, 0, 60),
    F("noiseScale", "Drift: Turbulence Scale (px)", 120, 12, 600),
    F("hueWalk", "Trails: Hue Walk (deg)", 6, -90, 90),
    F("dropout", "Trails: Block Dropout (%)", 14, 0, 100),
    F("emitThreshold", "Trails: Emit Threshold (%)", 22, 0, 95),
    F("swirl", "Extras: Galaxy Swirl (deg)", 0, -180, 180),
    F("zoom", "Extras: Zoom (%)", 0, -60, 60),
    P("center", "Extras: Centre", [0.5, 0.5]),
    F("channelSpread", "Extras: Channel Spread (%)", 30, 0, 100),
    E("compositeMode", "Composite", ["Lighten", "Add", "Screen", "Over"], 0),
    E("edgeMode", "Edge Mode", ["Clamp", "Wrap", "Mirror", "Fade"], 0),
    B("resetTrail", "Reset Trail", False),
    I("seed", "Seed", 11, 0, 999),
    F("sparkle", "Extras: Sparkle (%)", 0, 0, 100),
    F("sparkleThreshold", "Extras: Sparkle Threshold (%)", 72, 0, 100),
    F("glowAmount", "Extras: Glow (%)", 26, 0, 200),
    F("pixelateAmount", "Block Mixing: Pixelate Amount (%)", 85, 0, 100),
    F("trailSaturation", "Trails: Saturation (%)", 112, 0, 300),
    F("trailContrast", "Trails: Contrast (%)", 8, -100, 150),
    B("keepAlpha", "Keep Alpha", True),
    E("viewMode", "View Mode", ["Result", "Trail Only", "Motion Mask"], 0),
    F("opacity", "Opacity (%)", 100, 0, 100),
]
PG_BLUR = r"""
vec4 aurea_main(vec2 uv) {
    return fx_blur_tex(aurea_history, uv, 10.0, 24);
}
"""
PG_MAIN = r"""
vec2 pg_edge(vec2 q_uv) {
    int q_m = int(floor(edgeMode + 0.5));
    if (q_m == 1) return fract(q_uv);
    if (q_m == 2) return 1.0 - abs(1.0 - fract(q_uv * 0.5) * 2.0);
    return clamp(q_uv, 0.0, 1.0);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_src(uv);
    vec2 q_px = fx_px(uv);
    vec3 q_cur = fx_straight(q_src).rgb;
    vec3 q_hist0 = fx_straight(textureLod(aurea_history, uv, 0.0)).rgb;
    float q_motion = length(q_cur - q_hist0) * 0.577;
    // Low-resolution buffer: pixelate the feedback coordinates.
    float q_buf = mix(1.0, max(bufferSize, 1.0), pixelateAmount / 100.0);
    vec2 q_cell = vec2(100.0 / q_buf) * 2.2;
    vec2 q_buf_px = (floor(q_px / q_cell) + 0.5) * q_cell;
    // Block scramble: per-block drift, re-rolled every Change Every frames.
    float q_bsy = blockUniform > 0.5 ? blockSizeX : blockSizeY;
    vec2 q_block = vec2(max(blockSizeX, 1.0), max(q_bsy, 1.0));
    vec2 q_bid = floor(q_px / q_block);
    float q_epoch = floor(aurea.time.y / max(float(changeEvery), 1.0));
    vec2 q_rnd = fx_hash2(q_bid + vec2(float(seed), q_epoch * 7.31));
    vec2 q_drift = vec2(blockDriftX, blockDriftY) +
                   (q_rnd - 0.5) * driftRandom / 100.0 * 22.0;
    vec2 q_turb = vec2(fx_fbm(q_px / max(noiseScale, 6.0) + float(seed), 3),
                       fx_fbm(q_px / max(noiseScale, 6.0) + 23.7, 3)) - 0.5;
    q_drift += q_turb * noiseDrift * 2.0;
    vec2 q_hpx = q_buf_px - q_drift;
    // Swirl / zoom of the trail buffer around the centre.
    vec2 q_cpx = fx_px(center);
    vec2 q_rel = q_hpx - q_cpx;
    float q_dist = length(q_rel) / max(aurea.region.w, 1.0);
    q_rel = fx_rot(q_rel, radians(swirl) * (1.0 - clamp(q_dist, 0.0, 1.0)) * 0.12);
    q_rel *= 1.0 - zoom / 100.0 * 0.012;
    vec2 q_huv = pg_edge(fx_uv(q_cpx + q_rel));
    // Per-channel separation in the buffer.
    float q_ca = chromaticOffset * (0.4 + channelSpread / 100.0);
    vec3 q_trail;
    q_trail.r = fx_straight(textureLod(aurea_history, q_huv + fx_uv(vec2(q_ca, 0.0)), 0.0)).r;
    q_trail.g = fx_straight(textureLod(aurea_history, q_huv, 0.0)).g;
    q_trail.b = fx_straight(textureLod(aurea_history, q_huv - fx_uv(vec2(q_ca, 0.0)), 0.0)).b;
    q_trail = ps_hue(q_trail, radians(hueWalk) * 0.14);
    q_trail = ps_sat(q_trail, trailSaturation / 100.0);
    q_trail = (q_trail - 0.5) * (1.0 + trailContrast / 100.0) + 0.5;
    // Block dropout: some blocks forget.
    float q_drop = step(dropout / 100.0 * 0.8,
                        fx_hash(q_bid + vec2(q_epoch, float(seed))));
    q_trail *= mix(0.25, 1.0, q_drop);
    if (edgeMode > 2.5) {
        vec2 q_oob = smoothstep(0.0, 0.06, uv) * smoothstep(1.0, 0.94, uv);
        q_trail *= q_oob.x * q_oob.y;
    }
    // Noise injection into the trail buffer.
    float q_noise_gate = motionOnlyNoise > 0.5
        ? smoothstep(motionThreshold / 100.0, motionThreshold / 100.0 + 0.25, q_motion)
        : 1.0;
    float q_static = fx_hash(floor(q_px / max(q_cell.x, 1.0)) +
                             floor(aurea.time.y) * 13.7 + float(seed));
    vec3 q_noise_rgb = vec3(q_static) * noiseIntensity / 100.0 *
                       noiseLength / 100.0 * q_noise_gate;
    if (preTrailNoise > 0.5) q_trail += q_noise_rgb;
    // Persistence from Trail Frames + Trail Fade; new frame fades in on top,
    // keyed by Emit Threshold so bright movers seed the trail.
    float q_persist = clamp(1.0 - 2.2 / max(float(trailFrames), 2.0), 0.0, 0.985);
    q_persist *= 1.0 - trailFade / 100.0 * 0.55;
    if (resetTrail > 0.5) q_persist = 0.0;
    float q_emit = smoothstep(emitThreshold / 100.0,
                              emitThreshold / 100.0 + 0.3, fx_luma(q_cur));
    vec3 q_rgb = q_trail * q_persist;
    int q_comp = int(floor(compositeMode + 0.5));
    vec3 q_seed_rgb = q_cur * mix(0.35, 1.0, q_emit);
    if (q_comp == 0) q_rgb = max(q_rgb, q_seed_rgb);
    else if (q_comp == 1) q_rgb = q_rgb + q_seed_rgb * 0.8;
    else if (q_comp == 2) q_rgb = q_rgb + q_seed_rgb - q_rgb * q_seed_rgb;
    else q_rgb = mix(q_rgb, q_cur, clamp(1.0 - q_persist, 0.0, 1.0) * 1.6);
    if (preTrailNoise < 0.5) q_rgb += q_noise_rgb * 0.7;
    // Glow from the blurred history.
    vec3 q_glow = fx_straight(textureLod(fxa, uv, 0.0)).rgb;
    q_rgb += q_glow * glowAmount / 100.0 * 0.22;
    // Optional sparkle on the brightest trail pixels (off by default).
    if (sparkle > 0.01) {
        float q_sp = step(sparkleThreshold / 100.0, fx_luma(q_rgb)) *
                     step(0.93, fx_hash(floor(q_px / 3.0) + floor(aurea.time.y * 0.5)));
        q_rgb += vec3(q_sp * sparkle / 100.0);
    }
    // Motion-mask blending: effect only where something moves.
    float q_mask = smoothstep(motionThreshold / 100.0,
                              motionThreshold / 100.0 + motionFeather / 100.0 * 0.5,
                              q_motion + fx_luma(q_trail) * 0.24);
    if (blendWithSource > 0.5) q_rgb = mix(q_cur, q_rgb, clamp(q_mask + 0.18, 0.0, 1.0));
    if (maskPreview > 0.5) q_rgb = vec3(q_mask);
    int q_view = int(floor(viewMode + 0.5));
    if (q_view == 1) q_rgb = q_trail;
    if (q_view == 2) q_rgb = vec3(q_mask);
    float q_a = keepAlpha > 0.5 ? max(q_src.a, clamp(fx_luma(q_rgb), 0.0, 1.0)) : 1.0;
    vec4 q_out = fx_out(vec4(max(q_rgb, vec3(0.0)), clamp(q_a, 0.0, 1.0)));
    q_out = mix(q_src, q_out, clamp(opacity / 100.0, 0.0, 1.0));
    return ps_finish(q_out, uv);
}
"""
PG_LOOKS = [
    ("Pixel Rise", {}),
    ("Nebula Dust", {"trailFrames": 220, "trailFade": 18, "bufferSize": 22,
                     "blockDriftY": -14, "hueWalk": 22, "noiseIntensity": 34,
                     "glowAmount": 65}),
    ("Block Memory", {"bufferSize": 55, "blockSizeX": 34, "pixelateAmount": 100,
                      "trailFrames": 90, "driftRandom": 25}),
    ("Drifting Particles", {"blockSizeX": 8, "bufferSize": 26, "driftRandom": 90,
                            "changeEvery": 4, "dropout": 38, "sparkle": 35}),
    ("Ghost Signal", {"compositeMode": 1, "trailFade": 25, "chromaticOffset": 13,
                      "noiseIntensity": 45, "motionOnlyNoise": False}),
    ("Ash Fall", {"blockDriftY": 16, "blockDriftX": 1, "trailSaturation": 35,
                  "dropout": 30, "hueWalk": 0}),
    ("Galaxy Swirl", {"swirl": 120, "zoom": 22, "trailFrames": 160,
                      "blockDriftX": 0, "blockDriftY": 0, "glowAmount": 55}),
    ("Warp Tunnel", {"zoom": 48, "swirl": 35, "trailFrames": 200, "bufferSize": 30,
                     "chromaticOffset": 9}),
    ("Rainbow Comet", {"hueWalk": 55, "chromaticOffset": 18, "channelSpread": 90,
                       "blockDriftX": -12, "trailSaturation": 190}),
    ("Digital Melt", {"blockDriftY": 22, "noiseDrift": 26, "bufferSize": 34,
                      "trailFrames": 130, "dropout": 8}),
    ("RGB Galaxy", {"chromaticOffset": 26, "channelSpread": 100, "compositeMode": 2,
                    "sparkle": 55, "sparkleThreshold": 60}),
    ("Clean Motion Only", {"blendWithSource": True, "motionThreshold": 18,
                           "motionFeather": 25, "noiseIntensity": 4,
                           "trailFrames": 40}),
    ("Static Storm", {"noiseIntensity": 90, "noiseLength": 85, "preTrailNoise": True,
                      "motionOnlyNoise": False, "changeEvery": 2, "dropout": 45}),
]
write_plugin("pixel-galactic", "Pixel Galactic",
             "Motion turned into dreamy trails: frames shrink into a low-resolution "
             "buffer scrambled in drifting pixel blocks with colour separation, so "
             "movement leaves streaming pixelated echoes. Needs moving footage.",
             PG_PARAMS, PG_LOOKS,
             [(PG_BLUR, "fxa", 0.5, None),
              (PG_MAIN, None, None, {"fxa": "fxa"})], 96,
             uses=["history"])


# ============================ Pixel Sorter 2 / 3 ============================
# Honest fragment-shader sort: walk the strip both ways at an adaptive step,
# find the threshold run containing the pixel, bucket the run samples by sort
# key (16 buckets, average colour each) and read the bucket whose cumulative
# rank matches the pixel's position in the run. Long strips are sampled, so
# thin features can be skipped at large steps — an approximation, stated in
# the research notes, not a full compare-exchange network.
def sort_params(v3):
    p = [
        F("thresholdLow", "Threshold < (%)", 32 if v3 else 28, 0, 100),
        F("thresholdHigh", "Threshold > (%)", 96, 0, 100),
        E("affect", "Affect", ["Inside Thresholds (Highlights)",
                               "Outside Thresholds (Shadows)"], 0),
        A("sortAngle", "Angle", 90 if v3 else 0),
        E("sortBy", "Sort By", KEY_OPTS, 0),
        E("trigger", "Trigger", KEY_OPTS, 0),
        B("invertSort", "Invert Sort", False),
    ]
    if v3:
        p.append(B("mirrorSort", "Mirror Sort", False))
    p += [
        B("stretch", "Stretch: Enable", v3),
        F("stretchFactor", "Stretch: Factor", 1.8, 1, 6),
        E("stretchPriority", "Stretch: Priority", ["Sorted Pixels", "Source"], 0),
        F("maxLength", "Max Length (px)", 420, 16, 2400),
        F("lengthRandom", "Length Random (%)", 35, 0, 100),
        F("sortAmount", "Sort Amount (%)", 100, 0, 100),
        F("pop", "Look: Pop (%)", 22, 0, 200),
        E("popWhere", "Look: Pop Where", ["Everywhere", "Gradually",
                                          "Gradually Inverted"], 0),
        F("stripBlur", "Look: Strip Blur (px)", 1.5, 0, 30),
        F("blockWidth", "Look: Block Width (px)", 0, 0, 800),
        F("blockHeight", "Look: Block Height (px)", 0, 0, 200),
        F("resolution", "Look: Resolution (%)", 100, 5, 100),
        B("affectBackground", "Look: Affect Background", False),
        F("cycle", "Strips: Cycle (%)", 0, -200, 200),
        F("animGrowth", "Strips: Anim Growth (%)", 100, 0, 200),
        F("stripOffset", "Strips: Offset (px)", 0, -600, 600),
        F("offsetRandom", "Strips: Offset Random (px)", 24, 0, 300),
        F("featherStart", "Strips: Feather Start (%)", 6, 0, 100),
        F("featherEnd", "Strips: Feather End (%)", 10, 0, 100),
        I("seed", "Strips: Random Seed", 9, 0, 999),
        E("outputMode", "Output: Mode",
          ["Sorted Pixels", "Gradient", "First Pixel", "Last Pixel", "Matte", "Map"], 0),
        B("preserveAlpha", "Output: Preserve Alpha", True),
        A("hueOffset", "Look: Hue Offset"),
        F("sortNoise", "Look: Sort Noise (%)", 8, 0, 100),
        F("thresholdSoftness", "Threshold Softness (%)", 12, 0, 100),
        F("gradientMix", "Look: Gradient Mix (%)", 28, 0, 100),
    ]
    if not v3:
        p += [
            F("stripJitter", "Strips: Jitter (px)", 1.2, 0, 24),
            F("matteFeather", "Output: Matte Feather (%)", 25, 0, 100),
            F("sampleStep", "Quality: Sample Step (px)", 3, 1, 24),
            F("lengthCurve", "Strips: Length Curve", 1.0, 0.2, 4),
        ]
    if v3:
        p += [
            L("maskLayer", "Constraint Mask Layer"),
            E("maskChannel", "Constraint Mask Channel", CHAN_OPTS, 4),
            B("invertMask", "Invert Constraint Mask", False),
            F("maskAmount", "Constraint Mask Amount (%)", 100, 0, 100),
            F("noiseAmount", "Noise: Amount (%)", 26, 0, 100),
            F("noiseScale", "Noise: Scale (px)", 90, 6, 600),
            F("noiseSpeed", "Noise: Speed", 0.6, 0, 6),
            F("noiseComplexity", "Noise: Complexity", 3, 1, 6),
            B("particles", "Floating Particles: Enable", False),
            F("particleSpacing", "Particles: Spacing (px)", 26, 6, 160),
            F("particleLength", "Particles: Length (px)", 90, 8, 600),
            F("particleSize", "Particles: Size (px)", 3.2, 0.5, 24),
            F("particleSpeed", "Particles: Speed", 1.0, 0, 6),
            A("particleDirection", "Particles: Direction", 90),
            F("particleBrightness", "Particles: Brightness (%)", 130, 0, 400),
        ]
    else:
        p += [
            F("dualAxis", "Second Axis Amount (%)", 0, 0, 100),
            A("dualAngle", "Second Axis Angle", 90),
            F("keyOffset", "Sort Key Offset (%)", 0, -100, 100),
            F("opacity", "Opacity (%)", 100, 0, 100),
        ]
    if v3:
        p.append(F("opacity", "Opacity (%)", 100, 0, 100))
    return p


def sort_glsl(v3):
    mask_chunk = r"""
        if (maskLayer_connected) {
            float q_m = ps_chan(textureLod(maskLayer, q_suv, 0.0), maskChannel);
            if (invertMask > 0.5) q_m = 1.0 - q_m;
            q_in *= mix(1.0, step(0.5, q_m), maskAmount / 100.0);
        }
""" if v3 else ""
    noise_chunk = r"""
        float q_nz = (fx_fbm(q_spx / max(noiseScale, 4.0) +
                              aurea.time.x * noiseSpeed * 0.35 + float(seed),
                              int(noiseComplexity)) - 0.5) * noiseAmount / 100.0;
        q_trig = clamp(q_trig + q_nz, 0.0, 1.0);
""" if v3 else ""
    mirror_chunk = r"""
    if (mirrorSort > 0.5) q_pos = 1.0 - abs(q_pos * 2.0 - 1.0);
""" if v3 else ""
    keyoff = " + keyOffset / 100.0" if not v3 else ""
    lit = (lambda a, b: a) if not v3 else (lambda a, b: b)
    return r"""
vec4 ps_sort(vec2 uv, vec2 q_dir) {
    vec4 q_src = fx_src(uv);
    vec2 q_px = fx_px(uv);
    // Resolution: chunky strips (and optionally chunky background).
    float q_cell = mix(11.0, 1.0, resolution / 100.0);
    vec2 q_snap = (floor(q_px / q_cell) + 0.5) * q_cell;
    vec2 q_base_px = affectBackground > 0.5 ? q_snap : q_px;
    vec2 q_perp = vec2(-q_dir.y, q_dir.x);
    // Block Height groups rows; per-strip random length/offset/jitter.
    float q_row = dot(q_base_px, q_perp);
    if (blockHeight > 0.5) q_row = floor(q_row / blockHeight) * blockHeight;
    float q_row_hash = fx_hash(vec2(floor(q_row / 2.0), float(seed)));
    float q_max_len = maxLength * mix(1.0, 0.25 + q_row_hash * 1.1,
                                      lengthRandom / 100.0);
    if (blockWidth > 0.5) q_max_len = min(q_max_len, blockWidth);
    q_max_len = pow(max(q_max_len, 8.0) / 420.0, __LENGTHCURVE__) * 420.0;
    float q_step = max(max(q_max_len / 52.0, __SAMPLESTEP__ * 0.55), 1.0);
    float q_off = stripOffset + (q_row_hash - 0.5) * offsetRandom;
    vec2 q_origin = q_base_px + q_dir * q_off +
                    q_perp * (q_row_hash - 0.5) * __STRIPJITTER__;
    if (blockHeight > 0.5)
        q_origin += q_perp * (q_row - dot(q_base_px, q_perp));
    // Walk the strip: 53 samples centred on this pixel.
    vec4 q_cols[53];
    float q_keys[53];
    float q_ins[53];
    float q_lo = min(thresholdLow, thresholdHigh) / 100.0;
    float q_hi = max(thresholdLow, thresholdHigh) / 100.0;
    float q_soft = thresholdSoftness / 100.0 * 0.22;
    for (int q_i = 0; q_i < 53; ++q_i) {
        float q_k = float(q_i - 26) * q_step;
        vec2 q_spx = q_origin + q_dir * q_k;
        vec2 q_suv = fx_uv(q_spx);
        vec4 q_c = fx_src(q_suv);
        q_cols[q_i] = q_c;
        float q_trig = ps_key(q_c, trigger);
__NOISE__
        float q_in = smoothstep(q_lo - q_soft, q_lo + q_soft + 0.001, q_trig) *
                     (1.0 - smoothstep(q_hi - q_soft - 0.001, q_hi + q_soft, q_trig));
        if (affect > 0.5) q_in = 1.0 - q_in;
        q_in *= step(0.02, q_c.a + 0.001);
__MASK__
        q_ins[q_i] = q_in;
        float q_key = ps_key(q_c, sortBy)__KEYOFF__;
        q_key += (fx_hash(q_spx * 0.37 + float(seed)) - 0.5) * sortNoise / 100.0 * 0.5;
        q_keys[q_i] = clamp(q_key, 0.0, 1.0);
    }
    // Find the run containing the centre sample.
    int q_start = 26;
    int q_end = 26;
    if (q_ins[26] > 0.5) {
        for (int q_i = 25; q_i >= 0; --q_i) {
            if (q_ins[q_i] > 0.5) q_start = q_i; else break;
        }
        for (int q_i = 27; q_i < 53; ++q_i) {
            if (q_ins[q_i] > 0.5) q_end = q_i; else break;
        }
    }
    float q_run_len = max(float(q_end - q_start), 1.0);
    bool q_in_run = q_ins[26] > 0.5 && q_run_len > 1.5;
    // Stretch: pixels just past a run end take its extreme sorted colour.
    vec4 q_stretch_col = q_src;
    float q_stretch_amt = 0.0;
    if (!q_in_run && stretch > 0.5 && stretchPriority < 0.5) {
        int q_behind = -1;
        for (int q_i = 25; q_i >= 0; --q_i) {
            if (q_ins[q_i] > 0.5) { q_behind = q_i; break; }
        }
        if (q_behind >= 0) {
            float q_dist = float(26 - q_behind) * q_step;
            float q_allow = q_max_len * (stretchFactor - 1.0) * 0.5;
            if (q_dist <= q_allow) {
                float q_best_key = invertSort > 0.5 ? 2.0 : -1.0;
                for (int q_i = 0; q_i < 53; ++q_i) {
                    if (q_i <= q_behind && q_ins[q_i] > 0.5) {
                        bool q_better = invertSort > 0.5
                            ? q_keys[q_i] < q_best_key : q_keys[q_i] > q_best_key;
                        if (q_better) { q_best_key = q_keys[q_i];
                                        q_stretch_col = q_cols[q_i]; }
                    }
                }
                q_stretch_amt = 1.0 - smoothstep(q_allow * 0.55, q_allow, q_dist);
            }
        }
    }
    if (!q_in_run) {
        vec4 q_bg = affectBackground > 0.5 ? fx_src(fx_uv(q_snap)) : q_src;
        return mix(q_bg, q_stretch_col, q_stretch_amt * sortAmount / 100.0);
    }
    float q_pos = float(26 - q_start) / q_run_len;
    // Anim Growth grows strips out of the image; Cycle rotates the sort.
    float q_growth = animGrowth / 100.0;
    float q_grow_gate = 1.0 - smoothstep(q_growth, q_growth + 0.12, q_pos);
    q_pos = fract(q_pos + cycle / 100.0);
    if (invertSort > 0.5) q_pos = 1.0 - q_pos;
__MIRROR__
    // Bucket sort of the run by key.
    vec3 q_bcol[16];
    float q_bcnt[16];
    float q_balpha[16];
    for (int q_b = 0; q_b < 16; ++q_b) {
        q_bcol[q_b] = vec3(0.0); q_bcnt[q_b] = 0.0; q_balpha[q_b] = 0.0;
    }
    vec3 q_min_col = vec3(0.0);
    vec3 q_max_col = vec3(0.0);
    float q_min_key = 2.0;
    float q_max_key = -1.0;
    float q_total = 0.0;
    for (int q_i = 0; q_i < 53; ++q_i) {
        if (q_i < q_start || q_i > q_end) continue;
        int q_b = int(clamp(q_keys[q_i] * 15.99, 0.0, 15.0));
        vec4 q_s = fx_straight(q_cols[q_i]);
        q_bcol[q_b] += q_s.rgb;
        q_balpha[q_b] += q_cols[q_i].a;
        q_bcnt[q_b] += 1.0;
        q_total += 1.0;
        if (q_keys[q_i] < q_min_key) { q_min_key = q_keys[q_i]; q_min_col = q_s.rgb; }
        if (q_keys[q_i] > q_max_key) { q_max_key = q_keys[q_i]; q_max_col = q_s.rgb; }
    }
    vec3 q_sorted = fx_straight(q_src).rgb;
    float q_sorted_a = q_src.a;
    float q_cum = 0.0;
    for (int q_b = 0; q_b < 16; ++q_b) {
        if (q_bcnt[q_b] < 0.5) continue;
        float q_frac = q_bcnt[q_b] / max(q_total, 1.0);
        if (q_pos <= q_cum + q_frac || q_b == 15) {
            vec3 q_bucket = q_bcol[q_b] / q_bcnt[q_b];
            // Blend toward the neighbouring bucket for smooth ramps.
            float q_local = clamp((q_pos - q_cum) / max(q_frac, 1e-4), 0.0, 1.0);
            q_sorted = q_bucket;
            q_sorted_a = q_balpha[q_b] / q_bcnt[q_b];
            q_sorted = mix(q_sorted, q_bucket * (0.92 + 0.16 * q_local), 0.35);
            break;
        }
        q_cum += q_frac;
    }
    // Gradient mix: pure min->max ramp of the run.
    vec3 q_ramp = mix(q_min_col, q_max_col, q_pos);
    q_sorted = mix(q_sorted, q_ramp, gradientMix / 100.0);
    // Strip blur along the direction.
    if (stripBlur > 0.05) {
        vec3 q_bl = fx_straight(fx_src(uv + fx_uv(q_dir * stripBlur))).rgb * 0.5 +
                    fx_straight(fx_src(uv - fx_uv(q_dir * stripBlur))).rgb * 0.5;
        q_sorted = mix(q_sorted, q_bl, clamp(stripBlur / 22.0, 0.0, 0.55));
    }
    // Pop inside the strips.
    float q_pop_w = popWhere < 0.5 ? 1.0 :
        (popWhere < 1.5 ? q_pos : 1.0 - q_pos);
    q_sorted = ps_sat(q_sorted, 1.0 + pop / 100.0 * 0.9 * q_pop_w);
    q_sorted = (q_sorted - 0.5) * (1.0 + pop / 100.0 * 0.45 * q_pop_w) + 0.5;
    q_sorted = ps_hue(q_sorted, hueOffset);
    // Feather strip ends back into the original.
    float q_feather = smoothstep(0.0, max(featherStart / 100.0, 0.001), q_pos) *
                      smoothstep(1.0, 1.0 - max(featherEnd / 100.0, 0.001), q_pos);
    float q_amt = sortAmount / 100.0 * q_grow_gate * mix(0.25, 1.0, q_feather);
    int q_out_mode = int(floor(outputMode + 0.5));
    vec3 q_rgb;
    float q_a = preserveAlpha > 0.5 ? q_src.a : q_sorted_a;
    if (q_out_mode == 1) q_rgb = q_ramp;
    else if (q_out_mode == 2) q_rgb = invertSort > 0.5 ? q_max_col : q_min_col;
    else if (q_out_mode == 3) q_rgb = invertSort > 0.5 ? q_min_col : q_max_col;
    else if (q_out_mode == 4) {
        float q_m = smoothstep(0.0, __MATTEFEATHER__ / 100.0 + 0.05, q_feather);
        q_rgb = vec3(q_m); q_a = 1.0; q_amt = 1.0;
    } else if (q_out_mode == 5) {
        q_rgb = vec3(q_pos, q_keys[26], q_run_len / 52.0); q_a = 1.0; q_amt = 1.0;
    } else q_rgb = q_sorted;
    vec3 q_orig = fx_straight(q_src).rgb;
    q_rgb = mix(q_orig, q_rgb, clamp(q_amt, 0.0, 1.0));
    return fx_out(vec4(max(q_rgb, vec3(0.0)), clamp(q_a, 0.0, 1.0)));
}
""".replace("__NOISE__", noise_chunk).replace("__MASK__", mask_chunk) \
   .replace("__MIRROR__", mirror_chunk).replace("__KEYOFF__", keyoff) \
   .replace("__STRIPJITTER__", lit("stripJitter", "1.2")) \
   .replace("__MATTEFEATHER__", lit("matteFeather", "25.0")) \
   .replace("__SAMPLESTEP__", lit("sampleStep", "3.0")) \
   .replace("__LENGTHCURVE__", lit("lengthCurve", "1.0"))


PS2_MAIN = sort_glsl(False) + r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_dir = vec2(cos(sortAngle), sin(sortAngle));
    vec4 q_out = ps_sort(uv, q_dir);
    if (dualAxis > 0.01) {
        vec2 q_dir2 = vec2(cos(dualAngle), sin(dualAngle));
        vec4 q_out2 = ps_sort(uv, q_dir2);
        q_out = mix(q_out, q_out2, dualAxis / 100.0);
    }
    q_out = mix(fx_src(uv), q_out, clamp(opacity / 100.0, 0.0, 1.0));
    return ps_finish(q_out, uv);
}
"""
PS3_PASS1 = sort_glsl(True) + r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_dir = vec2(cos(sortAngle), sin(sortAngle));
    return ps_sort(uv, q_dir);
}
"""
PS3_PASS2 = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_sorted = textureLod(fxa, uv, 0.0);
    vec3 q_rgb = fx_straight(q_sorted).rgb;
    float q_a = q_sorted.a;
    if (particles > 0.5) {
        // Floating particles drifting off the sorted streaks.
        vec2 q_px = fx_px(uv);
        vec2 q_dir = vec2(cos(particleDirection), sin(particleDirection));
        vec2 q_perp = vec2(-q_dir.y, q_dir.x);
        float q_sp = max(particleSpacing, 4.0);
        vec2 q_grid = vec2(dot(q_px, q_perp) / q_sp, dot(q_px, q_dir) / q_sp);
        vec2 q_id = floor(q_grid);
        vec3 q_pcol = vec3(0.0);
        float q_pamt = 0.0;
        for (int q_y = -1; q_y <= 1; ++q_y) {
            for (int q_x = -1; q_x <= 1; ++q_x) {
                vec2 q_cid = q_id + vec2(float(q_x), float(q_y));
                vec2 q_rnd = fx_hash2(q_cid + float(seed) * 3.1);
                float q_travel = fract(q_rnd.x + aurea.time.x * particleSpeed * 0.07);
                vec2 q_center_grid = q_cid + 0.5 +
                    vec2((q_rnd.y - 0.5) * 0.7, q_travel * particleLength / q_sp);
                vec2 q_d = (q_grid - q_center_grid) * q_sp;
                float q_dist = length(q_d * vec2(1.0, 0.55));
                float q_dot = 1.0 - smoothstep(particleSize * 0.4,
                                               particleSize * 1.4, q_dist);
                if (q_dot < 0.003) continue;
                vec2 q_origin_px = q_perp * (q_cid.x + 0.5) * q_sp +
                                   q_dir * (q_cid.y + 0.5) * q_sp;
                vec3 q_c = fx_straight(textureLod(fxa, fx_uv(q_origin_px), 0.0)).rgb;
                float q_fade = sin(q_travel * 3.14159);
                q_pcol += q_c * q_dot * q_fade;
                q_pamt += q_dot * q_fade;
            }
        }
        q_rgb += q_pcol * particleBrightness / 100.0 * 0.8;
        q_a = clamp(q_a + q_pamt * 0.5, 0.0, 1.0);
    }
    vec4 q_out = fx_out(vec4(max(q_rgb, vec3(0.0)), clamp(q_a, 0.0, 1.0)));
    q_out = mix(fx_src(uv), q_out, clamp(opacity / 100.0, 0.0, 1.0));
    return ps_finish(q_out, uv);
}
"""
PS2_LOOKS = [
    ("Classic Horizontal Sort", {}),
    ("Vertical Drip", {"sortAngle": 90, "thresholdLow": 36, "maxLength": 560}),
    ("Shadow Sort", {"affect": 1, "thresholdLow": 8, "thresholdHigh": 55,
                     "sortAngle": 90}),
    ("Hue Rainbow", {"sortBy": 7, "trigger": 6, "thresholdLow": 18,
                     "pop": 65, "gradientMix": 45}),
    ("Saturation Streaks", {"sortBy": 6, "thresholdLow": 25, "pop": 80}),
    ("Reverse Long", {"invertSort": True, "maxLength": 900, "sortAngle": 90,
                      "lengthRandom": 55}),
    ("Diagonal Melt", {"sortAngle": 42, "maxLength": 620, "stripJitter": 3}),
    ("Short Shards", {"maxLength": 120, "lengthRandom": 80, "sortNoise": 30,
                      "thresholdLow": 42}),
    ("Pixel Stretch", {"stretch": True, "stretchFactor": 3.2, "sortAngle": 90,
                       "thresholdLow": 48, "outputMode": 3}),
    ("Chunky Resolution", {"resolution": 32, "affectBackground": True,
                           "maxLength": 500, "pop": 40}),
    ("Block Tiles", {"blockWidth": 180, "blockHeight": 64, "sortAngle": 0,
                     "thresholdLow": 20}),
    ("Dual Axis Cross", {"dualAxis": 55, "dualAngle": 90, "thresholdLow": 30,
                         "maxLength": 480}),
    ("Gradient Strips", {"outputMode": 1, "gradientMix": 100, "sortAngle": 90,
                         "pop": 35}),
]
write_plugin("pixel-sorter-2", "Pixel Sorter 2",
             "The original pixel sorting glitch: threshold bands select strips of "
             "pixels along any angle and reorder them by luminosity, hue or channel "
             "into melting streaks, with stretch, pop and block controls.",
             sort_params(False), PS2_LOOKS,
             [(PS2_MAIN, None, None, None)], 128)

PS3_LOOKS = [
    ("Vertical Drip", {}),
    ("Horizontal Highlights", {"sortAngle": 0, "thresholdLow": 52, "pop": 55,
                               "maxLength": 640}),
    ("Shadow Sort", {"affect": 1, "thresholdLow": 6, "thresholdHigh": 48}),
    ("Hue Rainbow", {"sortBy": 7, "trigger": 6, "thresholdLow": 15, "pop": 85,
                     "gradientMix": 50, "noiseAmount": 35}),
    ("Mirror Loop", {"mirrorSort": True, "cycle": 25, "maxLength": 700,
                     "featherStart": 18, "featherEnd": 18}),
    ("Noisy Edges", {"noiseAmount": 78, "noiseScale": 46, "noiseComplexity": 5,
                     "thresholdLow": 38}),
    ("Diagonal Melt", {"sortAngle": 48, "maxLength": 680, "noiseAmount": 40}),
    ("Long Streaks", {"maxLength": 1400, "lengthRandom": 45, "thresholdLow": 40,
                      "stretchFactor": 2.6}),
    ("Short Shards", {"maxLength": 130, "lengthRandom": 85, "sortNoise": 38,
                      "thresholdLow": 45}),
    ("Pixel Stretch", {"stretch": True, "stretchFactor": 3.6, "thresholdLow": 55,
                       "outputMode": 3, "featherEnd": 30}),
    ("Floating Particles", {"particles": True, "particleSpacing": 20,
                            "particleLength": 150, "particleBrightness": 170,
                            "thresholdLow": 42}),
    ("Partial Sort", {"sortAmount": 55, "animGrowth": 65, "featherStart": 25,
                      "featherEnd": 35, "pop": 10}),
    ("Show Matte", {"outputMode": 4, "thresholdLow": 40, "noiseAmount": 10}),
]
write_plugin("pixel-sorter-3", "Pixel Sorter 3",
             "Pixel sorting with constraint masks, trigger noise, mirror sort and "
             "floating particles: threshold strips along any angle reorder by "
             "luminosity, hue or channel into glitch streaks that melt off the image.",
             sort_params(True), PS3_LOOKS,
             [(PS3_PASS1, "fxa", None, None),
              (PS3_PASS2, None, None, {"fxa": "fxa"})], 160)
