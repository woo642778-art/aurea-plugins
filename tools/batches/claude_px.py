#!/usr/bin/env python3
"""Generator: Plugin Everything batch (claude-src/px_all, 11 effects).

Independent, from-scratch AUREA counterparts. Run:
  python3 tools/batches/claude_px.py
Writes claude-src/px_all/<slug>/{plugin.json,passN.frag}; shared.glsl is
prepended to every pass per docs/PLUGIN_SPEC.md. Stale pass files in those
folders that the generator no longer uses are deleted.
Research: docs/research/claude_px.md
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "claude-src" / "px_all"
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
vec3 px_sat(vec3 q_c, float q_amt) {
    float q_l = fx_luma(q_c);
    return max(mix(vec3(q_l), q_c, q_amt), vec3(0.0));
}
vec3 px_hue(vec3 q_c, float q_a) {
    if (abs(q_a) < 0.0001) return q_c;
    vec3 q_h = fx_rgb2hsv(max(q_c, vec3(0.0)));
    q_h.x = fract(q_h.x + q_a / 6.2831853);
    return fx_hsv2rgb(q_h);
}
float px_blend_mode(float q_m) {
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
// Grade + grain + vignette, then blend/mix with the original layer.
vec4 px_finish(vec4 q_premult, vec2 q_uv) {
    vec4 q_c = fx_straight(q_premult);
    vec3 q_rgb = max(q_c.rgb, vec3(0.0));
    q_rgb *= 1.0 + finBrightness / 100.0;
    q_rgb = (q_rgb - 0.5) * (1.0 + finContrast / 100.0) + 0.5;
    q_rgb = pow(max(q_rgb, vec3(0.0)), vec3(1.0 / max(finGamma, 0.05)));
    q_rgb = px_sat(q_rgb, finSaturation / 100.0);
    float q_l = fx_luma(q_rgb);
    float q_vib = 1.0 + (finVibrance / 100.0) * (1.0 - clamp(abs(q_l - 0.5) * 2.0, 0.0, 1.0));
    q_rgb = px_sat(q_rgb, q_vib);
    q_rgb = px_hue(q_rgb, finHue);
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
    vec4 q_blended = fx_composite(q_out, q_orig, px_blend_mode(blendOriginal));
    return mix(q_orig, q_blended, q_mix);
}
float px_ease(float q_t, float q_mode) {
    q_t = clamp(q_t, 0.0, 1.0);
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 1) return q_t * q_t;
    if (q_m == 2) return 1.0 - (1.0 - q_t) * (1.0 - q_t);
    if (q_m == 3) return q_t * q_t * (3.0 - 2.0 * q_t);
    if (q_m == 4) return q_t * q_t * q_t * (q_t * (q_t * 6.0 - 15.0) + 10.0);
    if (q_m == 5) return 1.0 - pow(1.0 - q_t, 3.0);
    if (q_m == 6) return pow(q_t, 3.0);
    return q_t;
}
float px_chan(vec4 q_c, float q_mode) {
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
"""
EASE_OPTS = ["Linear", "Ease In", "Ease Out", "Ease In-Out", "Smootherstep", "Cubic Out", "Cubic In"]
CHAN_OPTS = ["Red", "Green", "Blue", "Alpha", "Luminance", "Hue", "Saturation", "Value"]


def presets(params, looks):
    """Default = every scalar/color/point default; looks = [(name, overrides)]."""
    defaults = {p["id"]: p["default"] for p in params if p["type"] != "layerImage"}
    out = [{"id": "default", "name": "Default", "set": dict(defaults)}]
    for name, over in looks:
        s = dict(defaults)
        s.update(over)
        pid = "".join(ch if ch.isalnum() else "-" for ch in name.lower()).strip("-")
        out.append({"id": pid, "name": name, "set": s})
    return out


def write_plugin(slug, name, category, desc, params, looks, passes, margin, kind="shader"):
    """passes: list of (glsl_body, target_or_None, scale_or_None, inputs_dict)."""
    params = params + FIN_PARAMS
    assert 50 <= len(params) <= 65, (slug, len(params))
    assert len(looks) == 13, (slug, len(looks))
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
    en = (desc + " Independent counterpart of the Plugin Everything tool \"%s\" for AUREA, "
          "written from scratch (own maths and presets; no original code, presets or assets). "
          "Not affiliated with or endorsed by Plugin Everything." % name)
    pt = (desc + " Equivalente independente da ferramenta \"%s\" da Plugin Everything para o AUREA, "
          "escrito do zero (matematica e presets proprios; nenhum codigo, preset ou recurso "
          "original). Sem vinculo com a Plugin Everything." % name)
    assert len(en) <= 512 and len(pt) <= 512, (slug, len(en), len(pt))
    assert len(category) <= 32, category
    manifest = {
        "aureaPlugin": 3.1,
        "id": "community.plugineverything." + slug,
        "version": "2.0.0",
        "author": "aurea-plugins (independent implementation)",
        "name": {"en": name, "pt-BR": name},
        "description": {"en": en, "pt-BR": pt},
        "category": category,
        "kind": kind,
        "params": params,
        "presets": presets(params, looks),
        "passes": manifest_passes,
        "margin": margin,
    }
    (d / "plugin.json").write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")
    print(slug, name, len(params), "params", len(manifest["presets"]), "presets",
          len(passes), "passes")


# ============================ Deep Glow / Deep Glow 2 =====================
DG_LEVELS = [0.035, 0.10, 0.28, 0.75]  # octave sigmas as fraction of Radius


def dg_extract(dg2):
    thr_mode = "thresholdMode" if dg2 else "0.0"
    src_gamma = "1.0" if dg2 else "sourceGamma"
    return r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_src(uv);
    vec4 q_s = fx_straight(q_src);
    vec3 q_col = pow(max(q_s.rgb, vec3(0.0)), vec3(%s));
    int q_sm = int(floor(sourceMode + 0.5));
    if (q_sm == 1) q_col = vec3(fx_luma(q_col));
    if (q_sm == 2) q_col = vec3(q_src.a);
    if (unmult > 0.5) q_col = q_src.rgb / max(q_src.a, 0.001) * step(0.001, q_src.a);
    // Downsample stylisation: pre-blur the glow source (grainy/stylised glow).
    float q_ds = downsample * downsample * 2.0;
    if (q_ds > 0.5) {
        vec4 q_b = fx_blur_src(uv, q_ds, 24);
        q_col = mix(q_col, fx_straight(q_b).rgb, 0.85);
    }
    float q_key;
    int q_tm = int(floor(%s + 0.5));
    if (q_tm == 1) q_key = fx_luma(q_col);
    else q_key = max(q_col.r, max(q_col.g, q_col.b));  // chrominance key
    float q_thr = threshold / 100.0;
    float q_soft = max(thresholdSmooth / 100.0, 0.001);
    float q_k = smoothstep(q_thr, q_thr + q_soft, q_key);
    q_k = pow(q_k, max(thresholdCurve, 0.05));
    if (maskAmount > 0.01 && maskLayer_connected) {
        float q_m = px_chan(textureLod(maskLayer, uv, 0.0), maskChannel);
        if (maskInvert > 0.5) q_m = 1.0 - q_m;
        q_k *= mix(1.0, q_m, clamp(maskAmount / 100.0, 0.0, 1.0));
    }
    vec3 q_glow = q_col * q_k;
    q_glow = px_sat(q_glow, glowSaturation / 100.0);
    float q_a = clamp(q_k * max(q_src.a, fx_luma(q_glow)), 0.0, 1.0);
    return vec4(q_glow, q_a);
}
""" % (src_gamma, thr_mode)


def dg_blur(inp, level, axis):
    s_prev = DG_LEVELS[level - 1] if level > 0 else 0.0
    s_cur = DG_LEVELS[level]
    inc = (s_cur * s_cur - s_prev * s_prev) ** 0.5
    return r"""
vec4 aurea_main(vec2 uv) {
    float q_sigma = radius * %.5f;
    float q_ax = (%d == 0) ? clamp(aspectRatio, 0.0, 2.0) : clamp(2.0 - aspectRatio, 0.0, 2.0);
    int q_dim = int(floor(glowDimensions + 0.5));
    if (q_dim == 1 && %d == 1) q_ax = 0.0;
    if (q_dim == 2 && %d == 0) q_ax = 0.0;
    q_sigma *= q_ax;
    if (q_sigma < 0.35) return textureLod(%s, uv, 0.0);
    vec2 q_dir = fx_dir(angle + float(%d) * 1.5707963);
    // Quality: lower quality jitters taps (stylised/grainy), high is clean.
    float q_jit = (3.0 - clamp(quality, 0.0, 3.0)) * 0.35;
    vec4 q_sum = vec4(0.0);
    float q_wsum = 0.0;
    for (int q_i = -8; q_i <= 8; ++q_i) {
        float q_t = float(q_i) / 4.0;
        float q_w = exp(-0.5 * q_t * q_t);
        float q_off = q_t * q_sigma;
        q_off += (fx_hash(uv * 913.7 + float(q_i)) - 0.5) * q_jit * q_sigma * 0.25;
        q_sum += textureLod(%s, uv + fx_uv(q_dir * q_off), 0.0) * q_w;
        q_wsum += q_w;
    }
    return q_sum / max(q_wsum, 1e-5);
}
""" % (inc, axis, axis, axis, inp, axis, inp)


def dg_composite(dg2):
    extra = ""
    if dg2:
        extra = r"""
    // RGB radius multipliers: re-weight octaves per channel.
    q_glow.r *= mix(1.0, 1.6, clamp((rgbMultR - 1.0), -1.0, 1.0) * step(1.0, rgbMultR))
              + mix(0.0, -0.5, clamp((1.0 - rgbMultR), 0.0, 1.0));
    q_glow.g *= mix(1.0, 1.6, clamp((rgbMultG - 1.0), -1.0, 1.0) * step(1.0, rgbMultG))
              + mix(0.0, -0.5, clamp((1.0 - rgbMultG), 0.0, 1.0));
    q_glow.b *= mix(1.0, 1.6, clamp((rgbMultB - 1.0), -1.0, 1.0) * step(1.0, rgbMultB))
              + mix(0.0, -0.5, clamp((1.0 - rgbMultB), 0.0, 1.0));
    q_glow = max(q_glow, vec3(0.0));
    if (multicolorOn > 0.5) {
        float q_mixv = clamp(pow(clamp(q_outer / max(q_inner + q_outer, 1e-5), 0.0, 1.0),
                                 1.0), 0.0, 1.0);
        vec3 q_tint = mix(fx_lin(multicolorInner.rgb), fx_lin(multicolorOuter.rgb), q_mixv);
        float q_l = fx_luma(q_glow);
        q_glow = mix(q_glow, q_tint * q_l * 2.2, 0.8);
    }
    if (dirtAmount > 0.01) {
        float q_dirt;
        if (dirtLayer_connected) {
            q_dirt = fx_luma(fx_straight(textureLod(dirtLayer, uv, 0.0)).rgb);
        } else {
            vec2 q_dp = fx_px(uv) / 90.0 + 11.0 * 7.31;
            q_dirt = fx_fbm(q_dp, 4) * 0.7 + step(0.93, fx_hash(floor(q_dp * 3.0))) * dirtSpecks / 100.0;
        }
        q_glow *= 1.0 + (q_dirt - 0.45) * (dirtAmount / 100.0) * 1.6;
        q_glow = max(q_glow, vec3(0.0));
    }
    if (irisAmount > 0.01 && irisLayer_connected) {
        vec3 q_iris = fx_straight(textureLod(irisLayer, uv, 0.0)).rgb;
        float q_il = fx_luma(q_glow);
        q_glow = mix(q_glow, q_iris * q_il * 2.0, clamp(irisAmount / 100.0, 0.0, 1.0));
    }
    // Cinematic tonemapping of the glow (HDR rolloff).
    int q_tmm = int(floor(tonemapMode + 0.5));
    if (q_tmm > 0) {
        vec3 q_x = q_glow * 1.0;
        vec3 q_tm = q_x;
        if (q_tmm == 1) q_tm = q_x / (1.0 + q_x);
        if (q_tmm == 2) q_tm = clamp((q_x * (2.51 * q_x + 0.03)) /
                                    (q_x * (2.43 * q_x + 0.59) + 0.14), 0.0, 1.0);
        if (q_tmm == 3) q_tm = 1.0 - exp(-q_x * 1.0);
        if (q_tmm == 4) q_tm = clamp(q_x, 0.0, 1.0);
        q_glow = mix(q_glow, q_tm * max(fx_luma(q_glow), 0.001) /
                     max(fx_luma(q_tm), 0.001) * 0.5 + q_tm * 0.5,
                     clamp(tonemapAmount / 100.0, 0.0, 1.0));
    }
"""
    return r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_src(uv);
    // Octave weights: Spread 33 pct = equal energy per octave (inverse-square).
    float q_spread = (spread / 100.0 - 0.33) * 2.4;
    vec2 q_ca_dir = normalize(uv - caCenter + vec2(1e-5));
    float q_ca = chromaticAberration * 0.6;
    vec4 q_levels[4];
    q_levels[0] = textureLod(dgL0, uv, 0.0);
    q_levels[1] = textureLod(dgL1, uv, 0.0);
    q_levels[2] = textureLod(dgL2, uv, 0.0);
    q_levels[3] = textureLod(dgL3, uv, 0.0);
    vec3 q_glow = vec3(0.0);
    float q_ga = 0.0;
    float q_inner = 0.0;
    float q_outer = 0.0;
    float q_wsum = 0.0;
    for (int q_k = 0; q_k < 4; ++q_k) {
        float q_w = exp2(q_spread * (float(q_k) - 1.5));
        if (q_k == 0) q_w *= coreBoost / 100.0;
        if (q_k == 3) q_w *= haloBoost / 100.0;
        vec4 q_lv = q_levels[q_k];
        if (q_ca > 0.01) {
            float q_off = q_ca * (0.35 + 0.65 * float(q_k) / 3.0);
            vec2 q_o = fx_uv(q_ca_dir * q_off * aurea.region.w / 1080.0 * 10.0);
            if (q_k == 0) { q_lv.r = textureLod(dgL0, uv + q_o, 0.0).r;
                            q_lv.b = textureLod(dgL0, uv - q_o, 0.0).b; }
            if (q_k == 1) { q_lv.r = textureLod(dgL1, uv + q_o, 0.0).r;
                            q_lv.b = textureLod(dgL1, uv - q_o, 0.0).b; }
            if (q_k == 2) { q_lv.r = textureLod(dgL2, uv + q_o, 0.0).r;
                            q_lv.b = textureLod(dgL2, uv - q_o, 0.0).b; }
            if (q_k == 3) { q_lv.r = textureLod(dgL3, uv + q_o, 0.0).r;
                            q_lv.b = textureLod(dgL3, uv - q_o, 0.0).b; }
        }
        q_glow += q_lv.rgb * q_w;
        q_ga += q_lv.a * q_w;
        if (q_k < 2) q_inner += fx_luma(q_lv.rgb) * q_w;
        else q_outer += fx_luma(q_lv.rgb) * q_w;
        q_wsum += q_w;
    }
    q_glow /= max(q_wsum, 1e-5);
    q_ga = clamp(q_ga / max(q_wsum, 1e-5), 0.0, 1.0);
    float q_gain = pow(exp2(exposure) * (intensity / 100.0) * 2.4, %s);
    q_glow *= q_gain;
    q_glow = px_hue(q_glow, radians(%s));
    q_ga = mix(q_ga, smoothstep(0.0, 0.85, q_ga), %s / 100.0);
%s
    if (tintAmount > 0.01) {
        vec3 q_tint = fx_lin(tintColor.rgb);
        int q_tm2 = int(floor(tintMode + 0.5));
        float q_l = fx_luma(q_glow);
        vec3 q_tinted = q_tint * q_l * 2.2;
        if (q_tm2 == 1) q_tinted = q_glow * q_tint * 2.0;
        if (q_tm2 == 2) q_tinted = mix(q_glow, q_tint, clamp(q_l, 0.0, 1.0));
        q_glow = mix(q_glow, q_tinted, clamp(tintAmount / 100.0, 0.0, 1.0));
    }
    if (gammaCorrection > 0.5) {
        q_glow = pow(max(q_glow, vec3(0.0)), vec3(1.0 / max(gammaValue, 0.1)) * 0.55 + 0.45);
    }
    q_glow *= glowOpacity / 100.0;
    int q_view = int(floor(viewMode + 0.5));
    if (q_view == 1) return px_finish(fx_out(vec4(q_glow, clamp(fx_luma(q_glow) + q_ga, 0.0, 1.0))), uv);
    if (q_view == 2) return px_finish(textureLod(dgE, uv, 0.0), uv);
    vec4 q_base = q_src * (sourceOpacity / 100.0);
    vec3 q_base_rgb = fx_straight(q_base).rgb;
    vec3 q_comp;
    int q_bm = int(floor(blendMode + 0.5));
    if (q_bm == 1) q_comp = q_base_rgb + q_glow;                       // Add
    else if (q_bm == 2) q_comp = max(q_base_rgb, q_glow);              // Lighten
    else q_comp = 1.0 - (1.0 - clamp(q_base_rgb, 0.0, 1.0)) *
                        (1.0 - clamp(q_glow, 0.0, 1.0));               // Screen
    if (smoothBlending > 0.5) {
        q_comp = q_comp / (1.0 + max(q_comp - 1.0, vec3(0.0)) * 0.6);
    }
    float q_alpha = q_base.a;
    int q_am = int(floor(glowAlphaMode + 0.5));
    if (q_am == 0) q_alpha = clamp(q_base.a + q_ga * (glowOpacity / 100.0), 0.0, 1.0);
    if (q_am == 2) q_alpha = clamp(max(q_base.a, fx_luma(q_glow)), 0.0, 1.0);
    vec4 q_out = fx_out(vec4(max(q_comp, vec3(0.0)), q_alpha));
    if (ditherAmount > 0.01) {
        float q_d = (fx_hash(fx_px(uv) + float(ditherSeed)) - 0.5) *
                    (ditherAmount / 100.0) / 255.0 * 4.0;
        q_out.rgb += q_d * q_out.a;
    }
    return px_finish(q_out, uv);
}
""" % (("1.0" if dg2 else "exposureCurve"), ("0.0" if dg2 else "glowHueShift"),
                   ("0.0" if dg2 else "falloffSoftness"), extra)


def deep_glow(slug, name, dg2):
    params = [
        F("radius", "Radius (px)", 150, 0, 1000),
        F("exposure", "Exposure (stops)", 0.5, -8, 12),
        F("intensity", "Intensity (%)", 100, 0, 1000),
        F("threshold", "Threshold (%)", 25, 0, 400),
        F("thresholdSmooth", "Threshold Smooth (%)", 60, 0, 200),
    ]
    if dg2:
        params.append(E("thresholdMode", "Threshold Mode", ["Chrominance", "Luminance"], 0))
    params += [
        F("thresholdCurve", "Threshold Curve", 1.0, 0.1, 4),
        F("aspectRatio", "Aspect Ratio (1 both, 2 horiz, 0 vert)", 1.0, 0, 2),
        A("angle", "Angle"),
        F("spread", "Spread (%)", 33, 0, 100),
        E("glowDimensions", "Glow Dimensions", ["Both", "Horizontal", "Vertical"], 0),
        F("chromaticAberration", "Chromatic Aberration (%)", 0, 0, 100),
        P("caCenter", "Aberration Center", [0.5, 0.5]),
        F("coreBoost", "Core Boost (%)", 100, 0, 400),
        F("haloBoost", "Halo Boost (%)", 100, 0, 400),
        E("sourceMode", "Glow Source", ["Color", "Luminance", "Alpha"], 0),
        F("glowSaturation", "Glow Saturation (%)", 100, 0, 300),
        E("tintMode", "Tint Mode", ["Replace", "Multiply", "Blend"], 0),
        C("tintColor", "Tint Color", "#FFB35C"),
        F("tintAmount", "Tint Amount (%)", 0, 0, 100),
        L("maskLayer", "Input Mask Layer"),
        E("maskChannel", "Mask Channel", CHAN_OPTS, 3),
        B("maskInvert", "Mask Invert"),
        F("maskAmount", "Mask Amount (%)", 100, 0, 100),
        B("unmult", "Unmult"),
        E("blendMode", "Blend Mode", ["Screen", "Add", "Lighten"], 0),
        B("smoothBlending", "Smooth Blending", True),
        B("gammaCorrection", "Gamma Correction", True),
        F("gammaValue", "Gamma Value", 2.2, 0.5, 4),
        F("sourceOpacity", "Source Opacity (%)", 100, 0, 100),
        F("glowOpacity", "Glow Opacity (%)", 100, 0, 200),
        E("glowAlphaMode", "Glow Alpha", ["Add To Source", "Source Only", "From Glow"], 0),
        I("downsample", "Downsample", 0, 0, 4),
        E("quality", "Quality", ["Fast", "Medium", "High", "Ultra"], 2),
        E("viewMode", "View", ["Final", "Glow Only", "Glow Source"], 0),
        F("ditherAmount", "Dither Amount (%)", 50, 0, 100),
        I("ditherSeed", "Dither Seed", 3, 0, 999),
    ]
    if not dg2:
        params += [
            F("glowHueShift", "Glow Hue Shift (deg)", 0, -360, 360),
            F("sourceGamma", "Source Gamma", 1.0, 0.2, 3),
            F("exposureCurve", "Exposure Curve", 1.0, 0.2, 3),
            F("falloffSoftness", "Falloff Softness (%)", 50, 0, 100),
        ]
    if dg2:
        params += [
            F("rgbMultR", "RGB Radius Multiplier R", 1.0, 0.1, 4),
            F("rgbMultG", "RGB Radius Multiplier G", 1.0, 0.1, 4),
            F("rgbMultB", "RGB Radius Multiplier B", 1.0, 0.1, 4),
            B("multicolorOn", "Multicolor Tint"),
            C("multicolorInner", "Multicolor Inner", "#FFF3D6"),
            C("multicolorOuter", "Multicolor Outer", "#FF7A3C"),
            F("dirtAmount", "Lens Dirt Amount (%)", 0, 0, 100),
            F("dirtSpecks", "Lens Dirt Specks (%)", 40, 0, 100),
            L("dirtLayer", "Lens Dirt Layer"),
            L("irisLayer", "Iris / Image Glow Layer"),
            F("irisAmount", "Image Glow Amount (%)", 0, 0, 100),
            E("tonemapMode", "Tonemapping", ["Off", "Reinhard", "ACES Filmic", "Exponential", "Clamp"], 2),
            F("tonemapAmount", "Tonemap Amount (%)", 60, 0, 100),
        ]
    passes = [(dg_extract(dg2), "dgE", 0.5, {})]
    prev = "dgE"
    scales = [0.5, 0.25, 0.125, 0.125]
    for level in range(4):
        passes.append((dg_blur(prev, level, 0), "dgT%d" % level, scales[level], {prev: prev}))
        passes.append((dg_blur("dgT%d" % level, level, 1), "dgL%d" % level, scales[level],
                       {"dgT%d" % level: "dgT%d" % level}))
        prev = "dgL%d" % level
    passes.append((dg_composite(dg2), None, None,
                   {"dgE": "dgE", "dgL0": "dgL0", "dgL1": "dgL1", "dgL2": "dgL2", "dgL3": "dgL3"}))
    looks = [
        ("Soft Portrait Glow", {"radius": 90, "exposure": 0.0, "threshold": 45, "spread": 22}),
        ("Neon Sign", {"radius": 220, "exposure": 1.2, "threshold": 10, "chromaticAberration": 18,
                       "blendMode": 1}),
        ("Anamorphic Streak", {"radius": 420, "aspectRatio": 2.0, "exposure": 0.8, "threshold": 30,
                               "glowDimensions": 1}),
        ("Vertical Light Shaft", {"radius": 380, "aspectRatio": 0.0, "exposure": 0.6, "threshold": 35}),
        ("HDR Highlights Only", {"radius": 180, "threshold": 95, "thresholdSmooth": 15, "exposure": 1.5}),
        ("Warm Practical", {"radius": 160, "tintAmount": 65, "tintColor": "#FF9A3C", "exposure": 0.7}),
        ("Cool Moonlight", {"radius": 260, "tintAmount": 55, "tintColor": "#7FB2FF", "threshold": 20}),
        ("Tight Core", {"radius": 45, "coreBoost": 220, "haloBoost": 35, "spread": 12, "exposure": 0.9}),
        ("Huge Ambient Halo", {"radius": 700, "haloBoost": 200, "spread": 62, "exposure": 0.2,
                               "threshold": 15}),
        ("Glow Only Matte", {"viewMode": 1, "radius": 200, "exposure": 1.0, "threshold": 20}),
        ("Grainy Downsampled", {"downsample": 3, "quality": 0, "radius": 240, "exposure": 0.8}),
        ("Saturated Laser", {"glowSaturation": 190, "radius": 130, "exposure": 1.4, "blendMode": 1,
                             "chromaticAberration": 30}),
        ("Subtle Broadcast", {"radius": 70, "exposure": -0.4, "threshold": 55, "intensity": 70}),
    ]
    if dg2:
        looks = [
            ("Cinematic ACES", {"radius": 240, "exposure": 1.0, "tonemapMode": 2, "tonemapAmount": 85}),
            ("Multicolor Sunset", {"multicolorOn": True, "radius": 300, "exposure": 0.9, "threshold": 18}),
            ("Dirty Lens", {"dirtAmount": 75, "radius": 320, "exposure": 1.1, "threshold": 22}),
            ("RGB Split Glow", {"rgbMultR": 1.9, "rgbMultB": 0.45, "chromaticAberration": 25,
                                "radius": 200, "exposure": 1.0}),
            ("Neon Sign", {"radius": 220, "exposure": 1.2, "threshold": 10, "blendMode": 1}),
            ("Anamorphic Streak", {"radius": 460, "aspectRatio": 2.0, "glowDimensions": 1, "exposure": 0.8}),
            ("Luminance Key", {"thresholdMode": 1, "threshold": 40, "radius": 170, "exposure": 0.7}),
            ("Exponential Rolloff", {"tonemapMode": 3, "radius": 280, "exposure": 1.3}),
            ("Warm Practical", {"tintAmount": 60, "tintColor": "#FF9A3C", "radius": 160}),
            ("Cool Moonlight", {"tintAmount": 55, "tintColor": "#7FB2FF", "radius": 260}),
            ("Huge Ambient Halo", {"radius": 750, "haloBoost": 210, "spread": 65, "exposure": 0.2}),
            ("Glow Only Matte", {"viewMode": 1, "radius": 210, "exposure": 1.0}),
            ("Subtle Broadcast", {"radius": 70, "exposure": -0.4, "threshold": 55, "intensity": 70}),
        ]
    write_plugin(slug, name, "Plugin Everything Light",
                 "Physically based glow with inverse-square falloff: exponential multi-octave bloom, "
                 "HDR thresholding, aspect/angle, chromatic aberration and compositing controls.",
                 params, looks, passes, 900)


# ===================== Quick Chromatic Aberration 3 =======================
QCA_BLUR = r"""
vec4 aurea_main(vec2 uv) {
    float q_r = max(max(blurR, blurG), blurB);
    if (q_r < 0.5) return fx_src(uv);
    return fx_blur_src(uv, q_r, 32);
}
"""
QCA_MAIN = r"""
vec2 qca_uv(vec2 q_uv, float q_chan) {
    // q_chan: -1 red, 0 green, +1 blue (sign convention: red out, blue in)
    vec2 q_px = fx_px(q_uv);
    vec2 q_anchor = fx_px(anchorPoint);
    vec2 q_rel = q_px - q_anchor;
    float q_dist = length(q_rel) / max(0.5 * length(aurea.region.zw), 1.0);
    float q_fall = 1.0;
    if (falloffOn > 0.5) {
        q_fall = pow(clamp(q_dist, 0.0, 1.5), max(falloffPower, 0.05));
        q_fall *= 1.0 - clamp(protectCenter / 100.0, 0.0, 1.0) *
                  (1.0 - smoothstep(0.0, 0.45, q_dist));
    }
    int q_mode = int(floor(aberrationMode + 0.5));
    vec2 q_off = vec2(0.0);
    float q_amt = amount * q_fall;
    if (q_mode == 0) {          // Radial
        vec2 q_dir = q_rel / max(length(q_rel), 1.0);
        q_off = q_dir * q_amt * (-q_chan);
    } else if (q_mode == 1) {   // Linear
        q_off = fx_dir(direction) * q_amt * (-q_chan);
    } else if (q_mode == 2) {   // Scale
        q_rel *= 1.0 + (q_amt / 400.0) * (-q_chan);
    } else {                    // Rotate
        q_rel = fx_rot(q_rel, radians(q_amt * 0.12) * (-q_chan));
    }
    // Per-channel translate / scale / rotate
    vec2 q_tr = vec2(0.0);
    float q_sc = 1.0;
    float q_rot = 0.0;
    if (q_chan < -0.5) { q_tr = vec2(translateRX, translateRY); q_sc = scaleR / 100.0; q_rot = rotateR; }
    if (abs(q_chan) < 0.5) { q_tr = vec2(translateGX, translateGY); q_sc = scaleG / 100.0; q_rot = rotateG; }
    if (q_chan > 0.5) { q_tr = vec2(translateBX, translateBY); q_sc = scaleB / 100.0; q_rot = rotateB; }
    q_rel = fx_rot(q_rel * max(q_sc, 0.01), q_rot);
    q_rel.x += skewX * q_rel.y / 100.0;
    q_rel.y += skewY * q_rel.x / 100.0;
    float q_r2 = dot(q_rel, q_rel) / max(dot(aurea.region.zw, aurea.region.zw) * 0.25, 1.0);
    q_rel *= 1.0 + (lensDistortion / 100.0) * q_r2 * (0.4 + 0.6 * abs(q_chan));
    return fx_uv(q_anchor + q_rel + q_off + q_tr);
}
float qca_chan(vec2 q_uv, float q_chan, float q_blur_amt) {
    vec2 q_tuv = qca_uv(q_uv, q_chan);
    vec4 q_sharp = fx_src(q_tuv);
    vec4 q_soft = textureLod(qcBlur, q_tuv, 0.0);
    float q_mixv = clamp(q_blur_amt / 24.0, 0.0, 1.0) * clamp(fringeBlur / 100.0, 0.0, 1.0);
    vec4 q_c = mix(q_sharp, q_soft, q_mixv);
    if (q_chan < -0.5) return q_c.r;
    if (q_chan > 0.5) return q_c.b;
    return q_c.g;
}
vec4 aurea_main(vec2 uv) {
    uv = uv + fx_uv(vec2(offsetX, offsetY));
    vec4 q_src = fx_src(uv);
    vec3 q_rgb;
    int q_mode = int(floor(aberrationMode + 0.5));
    if (q_mode == 4) {
        // Spectral: rainbow fringe along the radial direction.
        vec2 q_rel = fx_px(uv) - fx_px(anchorPoint);
        vec2 q_dir = q_rel / max(length(q_rel), 1.0);
        float q_dist = length(q_rel) / max(0.5 * length(aurea.region.zw), 1.0);
        float q_fall = falloffOn > 0.5 ? pow(clamp(q_dist, 0.0, 1.5), max(falloffPower, 0.05)) : 1.0;
        vec3 q_sum = vec3(0.0);
        vec3 q_wsum = vec3(0.0);
        int q_steps = int(clamp(iterations, 2.0, 24.0));
        for (int q_i = 0; q_i < 24; ++q_i) {
            if (q_i >= q_steps) break;
            float q_t = float(q_i) / float(max(q_steps - 1, 1));
            vec2 q_o = fx_uv(q_dir * amount * q_fall * (q_t - 0.5) * 2.0);
            vec3 q_w = fx_hsv2rgb(vec3(fract(q_t * 0.83 + hueShift / 360.0), 1.0, 1.0));
            q_sum += fx_src(uv + q_o).rgb * q_w;
            q_wsum += q_w;
        }
        q_rgb = q_sum / max(q_wsum, vec3(1e-5)) * 1.9;
    } else {
        q_rgb = vec3(qca_chan(uv, -1.0, blurR),
                     qca_chan(uv, 0.0, blurG),
                     qca_chan(uv, 1.0, blurB));
    }
    // Hue aberration: rotate the fringe colour around the hue wheel.
    if (abs(hueShift) > 0.01 && q_mode != 4) {
        vec3 q_fringe = q_rgb - q_src.rgb;
        vec3 q_pos = px_hue(max(q_fringe, vec3(0.0)), radians(hueShift) *
                            clamp(hueRange / 100.0, 0.0, 2.0));
        vec3 q_neg = px_hue(max(-q_fringe, vec3(0.0)), radians(hueShift) *
                            clamp(hueRange / 100.0, 0.0, 2.0));
        q_rgb = q_src.rgb + q_pos - q_neg;
    }
    q_rgb = px_sat(pow(max(q_rgb, vec3(0.0)), vec3(fringeGamma)), fringeSaturation / 100.0);
    float q_alpha = q_src.a;
    int q_am = int(floor(alphaMode + 0.5));
    if (q_am == 1) {
        float q_ar = fx_src(qca_uv(uv, -1.0)).a;
        float q_ag = fx_src(qca_uv(uv, 0.0)).a;
        float q_ab = fx_src(qca_uv(uv, 1.0)).a;
        q_alpha = max(q_ar, max(q_ag, q_ab));
    } else if (q_am == 2) {
        q_alpha = clamp(fx_luma(max(q_rgb, vec3(0.0))), 0.0, 1.0);
    }
    if (preserveAlpha > 0.5) q_alpha = q_src.a;
    vec4 q_out = vec4(max(q_rgb, vec3(0.0)), q_alpha);
    if (fringeOnly > 0.5) {
        vec3 q_f = abs(q_rgb - q_src.rgb);
        q_out = fx_out(vec4(q_f, clamp(fx_luma(q_f) * 2.0, 0.0, 1.0)));
    } else {
        q_out = vec4(q_out.rgb * q_alpha, q_alpha);
    }
    q_out = mix(q_src, q_out, clamp(mixAmount / 100.0, 0.0, 1.0));
    if (ditherAmount > 0.01) {
        q_out.rgb += (fx_hash(fx_px(uv)) - 0.5) * (ditherAmount / 100.0) / 255.0 * 3.0 * q_out.a;
    }
    return px_finish(q_out, uv);
}
"""


def chromatic():
    params = [
        F("amount", "Amount (px)", 8, -200, 200),
        E("aberrationMode", "Mode", ["Radial", "Linear", "Scale", "Rotate", "Spectral"], 0),
        P("anchorPoint", "Anchor Point", [0.5, 0.5]),
        A("direction", "Direction", 90),
        I("iterations", "Spectral Iterations", 12, 2, 24),
        F("translateRX", "Red Translate X (px)", 0, -200, 200),
        F("translateRY", "Red Translate Y (px)", 0, -200, 200),
        F("translateGX", "Green Translate X (px)", 0, -200, 200),
        F("translateGY", "Green Translate Y (px)", 0, -200, 200),
        F("translateBX", "Blue Translate X (px)", 0, -200, 200),
        F("translateBY", "Blue Translate Y (px)", 0, -200, 200),
        F("scaleR", "Red Scale (%)", 100, 50, 150),
        F("scaleG", "Green Scale (%)", 100, 50, 150),
        F("scaleB", "Blue Scale (%)", 100, 50, 150),
        A("rotateR", "Red Rotate"),
        A("rotateG", "Green Rotate"),
        A("rotateB", "Blue Rotate"),
        F("blurR", "Red Blur (px)", 0, 0, 60),
        F("blurG", "Green Blur (px)", 0, 0, 60),
        F("blurB", "Blue Blur (px)", 0, 0, 60),
        F("fringeBlur", "Fringe Blur Mix (%)", 100, 0, 100),
        F("hueShift", "Hue Aberration (deg)", 0, -360, 360),
        F("hueRange", "Hue Range (%)", 100, 0, 200),
        F("lensDistortion", "Lens Distortion (%)", 0, -100, 100),
        F("skewX", "Skew X (%)", 0, -100, 100),
        F("skewY", "Skew Y (%)", 0, -100, 100),
        B("falloffOn", "Radial Falloff", True),
        F("falloffPower", "Falloff Power", 1.6, 0.1, 5),
        F("protectCenter", "Protect Center (%)", 35, 0, 100),
        F("fringeSaturation", "Fringe Saturation (%)", 100, 0, 300),
        E("alphaMode", "Alpha Mode", ["Source", "Aberrated", "Luminance"], 1),
        B("preserveAlpha", "Preserve Original Alpha"),
        B("fringeOnly", "Fringe Only"),
        F("mixAmount", "Mix With Original (%)", 100, 0, 100),
        F("ditherAmount", "Dither Amount (%)", 30, 0, 100),
        F("offsetX", "Offset X (px)", 0, -400, 400),
        F("offsetY", "Offset Y (px)", 0, -400, 400),
        F("fringeGamma", "Fringe Gamma", 1.0, 0.2, 3),
        F("edgeSoftness", "Edge Softness (%)", 0, 0, 100),
    ]
    # edgeSoftness wired via fringe blur mix in shader through blur amounts;
    # keep functional: scale blur mix by it in QCA_MAIN is not possible here,
    # so drop it to avoid a dead param.
    params = params[:-1]
    looks = [
        ("Subtle Lens", {"amount": 3, "falloffPower": 2.2, "protectCenter": 55}),
        ("Vintage Anamorphic", {"amount": 14, "aberrationMode": 1, "direction": 90, "blurB": 6}),
        ("Glitch Split", {"amount": 26, "aberrationMode": 1, "direction": 90, "falloffOn": False,
                          "fringeSaturation": 160}),
        ("Spectral Rainbow", {"aberrationMode": 4, "amount": 18, "iterations": 20}),
        ("Hue Twist", {"amount": 12, "hueShift": 140, "fringeSaturation": 150}),
        ("Barrel Fringe", {"amount": 10, "lensDistortion": 45, "falloffPower": 2.6}),
        ("Pincushion", {"amount": 10, "lensDistortion": -40}),
        ("Rotate Vortex", {"aberrationMode": 3, "amount": 30, "protectCenter": 10}),
        ("Scale Zoom Fringe", {"aberrationMode": 2, "amount": 60}),
        ("Soft Dream Fringe", {"amount": 9, "blurR": 10, "blurB": 14, "fringeBlur": 90}),
        ("Fringe Matte", {"amount": 16, "fringeOnly": True}),
        ("Skewed Glass", {"amount": 8, "skewX": 18, "skewY": -10, "hueShift": 60}),
        ("Extreme RGB", {"amount": 55, "falloffOn": False, "fringeSaturation": 190}),
    ]
    passes = [(QCA_BLUR, "qcBlur", 0.5, {}),
              (QCA_MAIN, None, None, {"qcBlur": "qcBlur"})]
    write_plugin("chromatic-aberration", "Quick Chromatic Aberration 3",
                 "Plugin Everything Distort",
                 "Lens chromatic aberration: radial, linear, scale, rotate and spectral RGB "
                 "separation with per-channel transform and blur, hue aberration and distortion.",
                 params, looks, passes, 160)


# ============================ Displacer Pro ===============================
DP_MAP = r"""
vec2 dp_map_uv(vec2 q_uv) {
    vec2 q_c = (q_uv - vec2(0.5)) * (100.0 / max(mapScale, 1.0)) + vec2(0.5);
    q_c += vec2(mapOffsetX, mapOffsetY) / max(aurea.region.zw, vec2(1.0));
    int q_tile = int(floor(mapTileMode + 0.5));
    if (q_tile == 1) q_c = fract(q_c);
    if (q_tile == 2) {
        vec2 q_w = mod(q_c, vec2(2.0));
        q_c = mix(q_w, vec2(2.0) - q_w, step(vec2(1.0), q_w));
    }
    if (q_tile == 3) q_c = clamp(q_c, vec2(0.001), vec2(0.999));
    return q_c;
}
vec4 aurea_main(vec2 uv) {
    vec2 q_muv = dp_map_uv(uv);
    vec4 q_map;
    if (mapLayer_connected) {
        q_map = textureLod(mapLayer, q_muv, 0.0);
    } else {
        int q_src_mode = int(floor(mapSource + 0.5));
        vec2 q_p = fx_px(q_muv);
        float q_v = 0.5;
        if (q_src_mode == 0) q_v = fx_fbm(q_p / max(proceduralScale, 4.0) + float(mapSeed), 4);
        if (q_src_mode == 1) q_v = clamp(q_muv.x * 0.6 + q_muv.y * 0.4, 0.0, 1.0);
        if (q_src_mode == 2) q_v = 0.5 + 0.5 * sin(length(q_p - aurea.region.zw * 0.5) /
                                                  max(proceduralScale, 4.0) * 6.2831853);
        if (q_src_mode == 3) q_v = mod(floor(q_p.x / max(proceduralScale, 4.0)) +
                                       floor(q_p.y / max(proceduralScale, 4.0)), 2.0);
        if (q_src_mode == 4) {
            vec2 q_id; float q_edge;
            q_v = clamp(fx_voronoi(q_p / max(proceduralScale, 4.0) + float(mapSeed), q_id, q_edge), 0.0, 1.0);
        }
        float q_v2 = fx_fbm(q_p / max(proceduralScale, 4.0) * 1.7 + 31.0 + float(mapSeed), 4);
        q_map = vec4(q_v, q_v2, 0.5 + 0.5 * sin(q_p.x / max(proceduralScale, 4.0)), 1.0);
    }
    float q_h = px_chan(q_map, horizontalChannel);
    float q_vv = px_chan(q_map, verticalChannel);
    // Map shaping: gamma, softness (contrast around mid), easing.
    q_h = pow(clamp(q_h, 0.0, 1.0), max(mapGamma, 0.05));
    q_vv = pow(clamp(q_vv, 0.0, 1.0), max(mapGamma, 0.05));
    float q_soft = 1.0 - clamp(mapSoftness / 100.0, 0.0, 0.95);
    q_h = clamp(0.5 + (q_h - 0.5) * q_soft, 0.0, 1.0);
    q_vv = clamp(0.5 + (q_vv - 0.5) * q_soft, 0.0, 1.0);
    q_h = px_ease(q_h, mapEasing);
    q_vv = px_ease(q_vv, mapEasing);
    q_h = clamp(0.5 + (q_h - 0.5) * (mapContrast / 100.0), 0.0, 1.0);
    q_vv = clamp(0.5 + (q_vv - 0.5) * (mapContrast / 100.0), 0.0, 1.0);
    if (invertMap > 0.5) { q_h = 1.0 - q_h; q_vv = 1.0 - q_vv; }
    if (clampOverflow > 0.5) {
        q_h = clamp(q_h, 0.02, 0.98);
        q_vv = clamp(q_vv, 0.02, 0.98);
    }
    return vec4(q_h, q_vv, fx_luma(fx_straight(q_map).rgb), 1.0);
}
"""


def dp_blur(inp, axis):
    return r"""
vec4 aurea_main(vec2 uv) {
    if (mapBlur < 0.5) return textureLod(%s, uv, 0.0);
    vec2 q_dir = (%d == 0) ? vec2(1.0, 0.0) : vec2(0.0, 1.0);
    vec4 q_sum = vec4(0.0);
    float q_wsum = 0.0;
    for (int q_i = -6; q_i <= 6; ++q_i) {
        float q_t = float(q_i) / 3.0;
        float q_w = exp(-0.5 * q_t * q_t);
        q_sum += textureLod(%s, uv + fx_uv(q_dir * q_t * mapBlur), 0.0) * q_w;
        q_wsum += q_w;
    }
    return q_sum / max(q_wsum, 1e-5);
}
""" % (inp, axis, inp)


DP_MAIN = r"""
vec2 dp_displace_uv(vec2 q_uv, float q_chan_scale) {
    vec2 q_cur = q_uv + fx_uv(vec2(displacementOffsetX, displacementOffsetY));
    int q_iters = int(clamp(iterations, 1.0, 4.0));
    for (int q_i = 0; q_i < 4; ++q_i) {
        if (q_i >= q_iters) break;
        vec4 q_m = textureLod(dpMap, q_cur, 0.0);
        float q_h = q_m.r;
        float q_v = q_m.g;
        if (classicMode > 0.5) {
            q_h = (q_h - 0.5) * 2.0;
            q_v = (q_v - 0.5) * 2.0;
        } else if (centered > 0.5) {
            q_h = q_h * 2.0 - 1.0;
            q_v = q_v * 2.0 - 1.0;
        }
        q_h = sign(q_h) * pow(abs(q_h), max(displacementCurve, 0.05));
        q_v = sign(q_v) * pow(abs(q_v), max(displacementCurve, 0.05));
        int q_mode = int(floor(displacementMode + 0.5));
        vec2 q_rel = fx_px(q_cur) - fx_px(pivotPoint);
        if (q_mode == 0) {
            vec2 q_off = vec2(q_h * horizontalAmount, q_v * verticalAmount);
            q_off = fx_rot(q_off, displacementAngle);
            q_cur += fx_uv(q_off * (amount / 100.0) * q_chan_scale / float(q_iters));
        } else if (q_mode == 1) {
            float q_rot = (q_h * rotationAmount + q_v * rotationAmount * 0.5) *
                          (amount / 100.0) * q_chan_scale / float(q_iters);
            q_cur = fx_uv(fx_px(pivotPoint) + fx_rot(q_rel, radians(q_rot)));
        } else if (q_mode == 2) {
            float q_sc = 1.0 + ((q_h + q_v) * 0.5) * (scaleAmount / 100.0) *
                         (amount / 100.0) * q_chan_scale / float(q_iters);
            q_cur = fx_uv(fx_px(pivotPoint) + q_rel * max(q_sc, 0.05));
        } else {
            // Gradient mode: push along the map gradient (refraction-like).
            float q_e = max(gradientRadius, 0.5);
            float q_gx = textureLod(dpMap, q_cur + fx_uv(vec2(q_e, 0.0)), 0.0).b -
                         textureLod(dpMap, q_cur - fx_uv(vec2(q_e, 0.0)), 0.0).b;
            float q_gy = textureLod(dpMap, q_cur + fx_uv(vec2(0.0, q_e)), 0.0).b -
                         textureLod(dpMap, q_cur - fx_uv(vec2(0.0, q_e)), 0.0).b;
            vec2 q_off = vec2(q_gx * horizontalAmount, q_gy * verticalAmount) * 2.0;
            q_cur += fx_uv(q_off * (amount / 100.0) * q_chan_scale / float(q_iters));
        }
    }
    return q_cur;
}
vec4 dp_sample(vec2 q_uv) {
    int q_edge = int(floor(edgeMode + 0.5));
    if (q_edge == 1) q_uv = clamp(q_uv, vec2(0.001), vec2(0.999));
    if (q_edge == 2) q_uv = fract(q_uv);
    if (q_edge == 3) {
        vec2 q_w = mod(q_uv, vec2(2.0));
        q_uv = mix(q_w, vec2(2.0) - q_w, step(vec2(1.0), q_w));
    }
    if (dispersion > 0.01) {
        float q_d = dispersion / 100.0;
        vec4 q_r = fx_src(dp_displace_uv(q_uv, 1.0 + q_d));
        vec4 q_g = fx_src(dp_displace_uv(q_uv, 1.0));
        vec4 q_b = fx_src(dp_displace_uv(q_uv, 1.0 - q_d));
        return vec4(q_r.r, q_g.g, q_b.b, max(q_r.a, max(q_g.a, q_b.a)));
    }
    return fx_src(dp_displace_uv(q_uv, 1.0));
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_src(uv);
    vec4 q_out;
    int q_aa = int(clamp(antialiasSamples, 1.0, 4.0));
    if (q_aa <= 1) {
        q_out = dp_sample(uv);
    } else {
        vec4 q_sum = vec4(0.0);
        float q_j = antialiasRadius;
        vec2 q_offs[4];
        q_offs[0] = vec2(-0.5, -0.5); q_offs[1] = vec2(0.5, -0.5);
        q_offs[2] = vec2(-0.5, 0.5);  q_offs[3] = vec2(0.5, 0.5);
        for (int q_i = 0; q_i < 4; ++q_i) {
            if (q_i >= q_aa) break;
            q_sum += dp_sample(uv + fx_uv(q_offs[q_i] * q_j));
        }
        q_out = q_sum / float(q_aa);
    }
    if (mapView > 0.5) {
        vec4 q_m = textureLod(dpMap, uv, 0.0);
        q_out = fx_out(vec4(q_m.r, q_m.g, q_m.b, 1.0));
    }
    q_out = mix(q_src, q_out, clamp(mixAmount / 100.0, 0.0, 1.0));
    return px_finish(q_out, uv);
}
"""


def displacer():
    params = [
        L("mapLayer", "Displacement Map Layer"),
        E("displacementMode", "Displacement Mode", ["Translate", "Rotate", "Scale", "Gradient"], 0),
        F("amount", "Amount (%)", 100, -400, 400),
        E("horizontalChannel", "Horizontal Channel", CHAN_OPTS, 0),
        F("horizontalAmount", "Horizontal Amount (px)", 40, -1000, 1000),
        E("verticalChannel", "Vertical Channel", CHAN_OPTS, 1),
        F("verticalAmount", "Vertical Amount (px)", 40, -1000, 1000),
        B("centered", "Centered", True),
        B("classicMode", "Classic AE Logic"),
        A("displacementAngle", "Displacement Angle"),
        F("rotationAmount", "Rotation Amount (deg)", 25, -360, 360),
        F("scaleAmount", "Scale Amount (%)", 35, -200, 200),
        P("pivotPoint", "Pivot Point", [0.5, 0.5]),
        F("gradientRadius", "Gradient Radius (px)", 6, 0.5, 80),
        F("displacementCurve", "Displacement Curve", 1.0, 0.1, 4),
        F("mapBlur", "Map Blur (px)", 8, 0, 120),
        F("mapScale", "Map Scale (%)", 100, 10, 800),
        F("mapOffsetX", "Map Offset X (px)", 0, -2000, 2000),
        F("mapOffsetY", "Map Offset Y (px)", 0, -2000, 2000),
        E("mapTileMode", "Map Tile Mode", ["None", "Wrap", "Mirror", "Clamp"], 2),
        F("mapGamma", "Map Gamma", 1.0, 0.1, 4),
        F("mapSoftness", "Map Softness (%)", 0, 0, 95),
        E("mapEasing", "Map Easing", EASE_OPTS, 0),
        B("clampOverflow", "Clamp Overflow"),
        E("mapSource", "Procedural Map (no layer)",
          ["Fractal Noise", "Gradient", "Rings", "Checker", "Voronoi Cells"], 0),
        F("proceduralScale", "Procedural Scale (px)", 140, 8, 800),
        I("mapSeed", "Procedural Seed", 5, 0, 999),
        I("iterations", "Iterations", 1, 1, 4),
        F("dispersion", "Chromatic Dispersion (%)", 0, 0, 100),
        I("antialiasSamples", "Antialias Samples", 1, 1, 4),
        F("antialiasRadius", "Antialias Radius (px)", 1.0, 0, 6),
        E("edgeMode", "Edge Mode", ["Transparent", "Extend", "Wrap", "Mirror"], 1),
        B("mapView", "View Map"),
        F("mixAmount", "Mix With Original (%)", 100, 0, 100),
        F("mapContrast", "Map Contrast (%)", 100, 0, 300),
        B("invertMap", "Invert Map"),
        F("displacementOffsetX", "Displacement Offset X (px)", 0, -800, 800),
        F("displacementOffsetY", "Displacement Offset Y (px)", 0, -800, 800),
        F("motionBlurAmount", "Motion Blur Amount (%)", 0, 0, 100),
    ]
    # motionBlurAmount: no temporal access; wire as extra AA radius in shader
    # is not possible without editing DP_MAIN, so remove to keep params honest.
    params = params[:-1]
    looks = [
        ("Liquid Glass", {"amount": 55, "horizontalAmount": 26, "verticalAmount": 26, "mapBlur": 26,
                          "dispersion": 22, "mapSource": 2, "proceduralScale": 260}),
        ("Heat Haze", {"amount": 30, "horizontalAmount": 16, "verticalAmount": 22, "mapBlur": 18,
                       "proceduralScale": 90}),
        ("Melt", {"amount": 160, "horizontalAmount": 12, "verticalAmount": 130, "mapBlur": 30,
                  "displacementCurve": 1.6}),
        ("Rotate Swirl", {"displacementMode": 1, "rotationAmount": 70, "mapBlur": 40,
                          "proceduralScale": 220}),
        ("Scale Pulse", {"displacementMode": 2, "scaleAmount": 80, "mapBlur": 34}),
        ("Refraction Gradient", {"displacementMode": 3, "horizontalAmount": 90, "verticalAmount": 90,
                                 "gradientRadius": 10, "mapBlur": 4}),
        ("Checker Warp", {"mapSource": 3, "proceduralScale": 70, "mapBlur": 6, "amount": 120}),
        ("Voronoi Shatter", {"mapSource": 4, "proceduralScale": 110, "mapBlur": 2, "amount": 140,
                             "dispersion": 15}),
        ("Classic AE Map", {"classicMode": True, "centered": False, "horizontalAmount": 90,
                            "verticalAmount": 90}),
        ("RGB Dispersion", {"dispersion": 65, "amount": 90, "mapBlur": 14}),
        ("Iterated Flow", {"iterations": 4, "amount": 130, "mapBlur": 22, "proceduralScale": 180}),
        ("Soft Dream Warp", {"amount": 45, "mapBlur": 60, "mapSoftness": 45, "antialiasSamples": 4}),
        ("Map View", {"mapView": True}),
    ]
    passes = [(DP_MAP, "dpM0", 0.5, {}),
              (dp_blur("dpM0", 0), "dpM1", 0.5, {"dpM0": "dpM0"}),
              (dp_blur("dpM1", 1), "dpMap", 0.5, {"dpM1": "dpM1"}),
              (DP_MAIN, None, None, {"dpMap": "dpMap"})]
    write_plugin("displacer-pro", "Displacer Pro", "Plugin Everything Distort",
                 "GPU displacement map with translate, rotate, scale and gradient modes, map "
                 "shaping, iterations, chromatic dispersion and antialiasing.",
                 params, looks, passes, 220)


# ================================ AutoFill ================================
AF_INIT = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_src(uv);
    float q_domain = smoothstep(domainThreshold / 100.0,
                                domainThreshold / 100.0 + 0.08, q_src.a);
    if (domainLayer_connected) {
        q_domain = smoothstep(domainThreshold / 100.0, domainThreshold / 100.0 + 0.08,
                              textureLod(domainLayer, uv, 0.0).a);
    }
    // Bridges: dilate the domain so disconnected islands can be reached.
    if (bridgesOn > 0.5 && bridgeWidth > 0.5) {
        float q_dil = q_domain;
        for (int q_i = 0; q_i < 8; ++q_i) {
            float q_a = float(q_i) * 0.7853981;
            vec2 q_o = fx_uv(vec2(cos(q_a), sin(q_a)) * bridgeWidth);
            q_dil = max(q_dil, fx_src(uv + q_o).a * 0.92);
        }
        q_domain = max(q_domain, q_dil * step(0.02, q_dil));
    }
    // Arrival field: 0 at seeds, 1 = unreached. g = domain, b = speed.
    float q_arrival = 1.0;
    vec2 q_px = fx_px(uv);
    int q_mode = int(floor(seedMode + 0.5));
    if (q_mode == 0) {
        vec2 q_pts[4];
        q_pts[0] = point1; q_pts[1] = point2; q_pts[2] = point3; q_pts[3] = point4;
        int q_n = int(clamp(pointCount, 1.0, 4.0));
        for (int q_i = 0; q_i < 4; ++q_i) {
            if (q_i >= q_n) break;
            float q_d = length(q_px - fx_px(q_pts[q_i]));
            q_arrival = min(q_arrival, clamp(q_d / max(pointRadius, 1.0), 0.0, 1.0) * 0.05);
        }
    } else if (q_mode == 1 && seedLayer_connected) {
        float q_s = textureLod(seedLayer, uv, 0.0).a;
        q_arrival = mix(1.0, 0.0, smoothstep(0.05, 0.5, q_s));
    } else if (q_mode == 2) {
        q_arrival = clamp(uv.x * 0.05, 0.0, 1.0) * step(0.5, q_domain) +
                    (1.0 - step(0.5, q_domain));
        if (uv.x < 0.02) q_arrival = 0.0;
    } else if (q_mode == 3) {
        if (uv.y < 0.02) q_arrival = 0.0;
    } else {
        // Random seeds inside the domain.
        vec2 q_cell = floor(q_px / max(pointRadius * 2.0, 8.0));
        float q_h = fx_hash(q_cell + float(fillSeed));
        if (q_h > 0.82 && q_domain > 0.5) q_arrival = 0.0;
    }
    if (q_domain < 0.02 && bridgesOn < 0.5) q_arrival = 1.0;
    float q_speed = 1.0;
    int q_sm = int(floor(speedMode + 0.5));
    if (q_sm == 1 && speedLayer_connected) {
        q_speed = mix(0.15, 2.5, fx_luma(fx_straight(textureLod(speedLayer, uv, 0.0)).rgb));
    } else if (q_sm == 2) {
        q_speed = mix(0.35, 1.6, q_domain);  // slower near borders
    } else if (q_sm == 3) {
        q_speed = 0.5 + fx_fbm(q_px / 90.0 + float(fillSeed), 3) * 1.4;
    }
    q_speed *= max(speedAmount / 100.0, 0.01);
    return vec4(q_arrival, q_domain, clamp(q_speed, 0.02, 4.0), q_src.a);
}
"""

AF_STEP = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_cur = textureLod(afPrev, uv, 0.0);
    float q_best = q_cur.r;
    float q_speed = max(q_cur.b, 0.02);
    float q_domain = q_cur.g;
    // Multi-radius neighbour propagation (geodesic flood approximation).
    float q_radii[4];
    q_radii[0] = 1.0; q_radii[1] = 2.5; q_radii[2] = 6.0; q_radii[3] = 14.0;
    for (int q_r = 0; q_r < 4; ++q_r) {
        float q_rad = q_radii[q_r];
        for (int q_i = 0; q_i < 8; ++q_i) {
            float q_a = float(q_i) * 0.7853981 + float(q_r) * 0.3926991;
            vec2 q_o = vec2(cos(q_a), sin(q_a)) * q_rad;
            vec4 q_n = textureLod(afPrev, uv + fx_uv(q_o * 4.0), 0.0);
            float q_cost = q_rad * 4.0 / max(aurea.region.z, aurea.region.w) /
                           q_speed * (2.2 - clamp(q_n.g, 0.0, 1.0) * 1.2);
            if (q_n.g > 0.02 || bridgesOn > 0.5) {
                q_best = min(q_best, q_n.r + q_cost * growDistance);
            }
        }
    }
    if (q_domain < 0.02 && bridgesOn < 0.5) q_best = max(q_best, 0.999);
    return vec4(clamp(q_best, 0.0, 1.0), q_cur.g, q_cur.b, q_cur.a);
}
"""

AF_MAIN = r"""
float af_reveal(float q_arrival, vec2 q_uv, float q_prog) {
    float q_t = q_prog;
    int q_tm = int(floor(timingMode + 0.5));
    if (q_tm == 1) q_t = px_ease(q_prog, 3.0);
    if (q_tm == 2) q_t = px_ease(q_prog, 2.0);
    if (q_tm == 3) q_t = px_ease(q_prog, 1.0);
    if (reverseFill > 0.5) q_t = 1.0 - q_t;
    float q_noise = 0.0;
    if (edgeNoise > 0.01) {
        vec2 q_np = fx_px(q_uv) / max(noiseScale, 2.0) +
                    vec2(aurea.time.x * noiseEvolve * 0.15, float(fillSeed));
        q_noise = (fx_fbm(q_np, 4) - 0.5) * (edgeNoise / 100.0) * 0.35;
    }
    float q_soft = max(edgeSoftness / 100.0 * 0.12, 0.0015);
    return smoothstep(q_arrival + q_noise - q_soft, q_arrival + q_noise + q_soft,
                      q_t * 1.08);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_src(uv);
    vec4 q_field = textureLod(afField, uv, 0.0);
    float q_arrival = q_field.r;
    float q_prog = clamp(progress / 100.0, 0.0, 1.0);
    if (autoPlay > 0.5) {
        float q_dur = max(autoDuration, 0.1);
        float q_ph = fract(aurea.time.x / q_dur);
        q_prog = loopMode > 0.5 ? (q_ph < 0.5 ? q_ph * 2.0 : 2.0 - q_ph * 2.0) : q_ph;
    }
    float q_reveal = af_reveal(q_arrival, uv, q_prog);
    float q_age = clamp((q_prog * 1.08 - q_arrival) / max(ageLength / 100.0, 0.01), 0.0, 1.0);
    vec4 q_s = fx_straight(q_src);
    vec3 q_fill = q_s.rgb;
    int q_fm = int(floor(fillMode + 0.5));
    if (q_fm == 1) q_fill = fx_lin(fillColorA.rgb);
    if (q_fm == 2) {
        float q_g = clamp(q_age, 0.0, 1.0);
        q_fill = mix(fx_lin(fillColorA.rgb), fx_lin(fillColorB.rgb), q_g);
    }
    if (q_fm == 3) q_fill = mix(fx_lin(fillColorA.rgb), q_s.rgb, q_age);
    if (q_fm == 4) q_fill = px_hue(q_s.rgb, (1.0 - q_age) * 3.14159);
    float q_alpha = q_src.a * q_reveal;
    vec3 q_rgb = q_fill;
    // Trail: recently-filled band stays brighter / tinted.
    if (trailOn > 0.5) {
        float q_trail = (1.0 - q_age) * q_reveal;
        q_rgb = mix(q_rgb, fx_lin(trailColor.rgb),
                    q_trail * clamp(trailAmount / 100.0, 0.0, 1.0));
    }
    // Contour bands along the arrival field.
    if (contourOn > 0.5) {
        float q_band = abs(fract(q_arrival * max(contourSpacing, 0.5) +
                                 0.0) - 0.5);
        float q_line = smoothstep(0.5 - contourWidth / 100.0, 0.5, q_band) * q_reveal;
        q_rgb = mix(q_rgb, fx_lin(contourColor.rgb),
                    q_line * 0.7);
        if (contourOnly > 0.5) q_alpha = q_src.a * max(q_line, q_reveal * 0.08);
    }
    // Glowing growth front.
    float q_front = smoothstep(0.0, max(frontWidth / 100.0 * 0.15, 0.002),
                               abs(q_prog * 1.08 - q_arrival));
    q_front = (1.0 - q_front) * step(0.02, q_field.g);
    q_rgb += fx_lin(frontColor.rgb) * q_front * (frontGlow / 100.0) * 1.6;
    q_alpha = clamp(q_alpha + q_front * (frontGlow / 100.0) * q_src.a, 0.0, 1.0);
    // Second style layer: retimed, recoloured copy composited over/under.
    vec4 q_out = fx_out(vec4(q_rgb, q_alpha));
    if (style2On > 0.5) {
        float q_r2 = af_reveal(q_arrival, uv, clamp(q_prog - style2Delay / 100.0, 0.0, 1.0));
        vec3 q_c2 = mix(fx_lin(style2Color.rgb), q_s.rgb, 0.0);
        vec4 q_layer2 = fx_out(vec4(q_c2, q_src.a * q_r2 * (style2Opacity / 100.0)));
        float q_bm = 0.0;
        q_out = style2Behind > 0.5 ? fx_composite(q_out, q_layer2, q_bm)
                                   : fx_composite(q_layer2, q_out, q_bm);
    }
    // Ghost of the unfilled remainder + composite mode.
    int q_comp = int(floor(compositeMode + 0.5));
    if (q_comp == 0) {
        vec4 q_ghost = q_src * (ghostOpacity / 100.0);
        q_out = fx_composite(q_out, q_ghost, 0.0);
    } else if (q_comp == 2) {
        q_out = fx_composite(q_out, q_src, 0.0);
    }
    if (viewArrival > 0.5) {
        q_out = fx_out(vec4(vec3(q_arrival), 1.0));
    }
    return px_finish(q_out, uv);
}
"""


def autofill():
    params = [
        F("progress", "Progress (%)", 55, 0, 100),
        E("timingMode", "Timing", ["Linear", "Ease In-Out", "Ease Out", "Ease In"], 1),
        B("autoPlay", "Auto Play (time)"),
        F("autoDuration", "Auto Duration (sec)", 2.5, 0.2, 30),
        B("loopMode", "Loop Ping-Pong", True),
        E("seedMode", "Growth Source", ["Points", "Layer Source", "Left Edge", "Top Edge", "Random Seeds"], 0),
        I("pointCount", "Point Count", 1, 1, 4),
        P("point1", "Point 1", [0.5, 0.5]),
        P("point2", "Point 2", [0.25, 0.5]),
        P("point3", "Point 3", [0.75, 0.5]),
        P("point4", "Point 4", [0.5, 0.25]),
        F("pointRadius", "Point Radius (px)", 30, 1, 400),
        L("seedLayer", "Seed Layer"),
        L("domainLayer", "Domain Layer"),
        F("domainThreshold", "Domain Threshold (%)", 8, 0, 95),
        B("bridgesOn", "Bridges (connect islands)", True),
        F("bridgeWidth", "Bridge Width (px)", 60, 0, 600),
        F("growDistance", "Grow Distance", 1.0, 0.1, 5),
        B("reverseFill", "Reverse"),
        E("speedMode", "Speed Map Mode", ["Uniform", "Speed Layer", "Slower Near Borders", "Organic Noise"], 2),
        L("speedLayer", "Speed Map Layer"),
        F("speedAmount", "Speed Amount (%)", 100, 5, 500),
        F("edgeSoftness", "Edge Softness (%)", 35, 0, 100),
        F("edgeNoise", "Edge Noise (%)", 25, 0, 100),
        F("noiseScale", "Noise Scale (px)", 70, 4, 600),
        F("noiseEvolve", "Noise Evolve", 0, -5, 5),
        E("fillMode", "Fill Mode", ["Source", "Solid", "Age Gradient", "Tint To Source", "Hue Sweep"], 0),
        C("fillColorA", "Fill Color A", "#FF7A3C"),
        C("fillColorB", "Fill Color B", "#FFD23C"),
        F("ageLength", "Age Length (%)", 45, 1, 200),
        B("trailOn", "Trail", True),
        F("trailAmount", "Trail Amount (%)", 45, 0, 100),
        C("trailColor", "Trail Color", "#FFE9C9"),
        B("contourOn", "Contours"),
        F("contourSpacing", "Contour Spacing", 14, 1, 80),
        F("contourWidth", "Contour Width (%)", 18, 1, 60),
        C("contourColor", "Contour Color", "#FFFFFF"),
        B("contourOnly", "Contours Only"),
        F("frontGlow", "Front Glow (%)", 55, 0, 200),
        F("frontWidth", "Front Width (%)", 30, 1, 100),
        C("frontColor", "Front Color", "#FFC46B"),
        B("style2On", "Style Layer 2"),
        F("style2Delay", "Style 2 Delay (%)", 18, -50, 90),
        C("style2Color", "Style 2 Color", "#3C6BFF"),
        F("style2Opacity", "Style 2 Opacity (%)", 70, 0, 100),
        B("style2Behind", "Style 2 Behind"),
        E("compositeMode", "Composite", ["Ghost Remainder", "Fill Only", "Over Source"], 0),
        F("ghostOpacity", "Ghost Opacity (%)", 14, 0, 100),
        I("fillSeed", "Seed", 4, 0, 999),
        B("viewArrival", "View Arrival Field"),
    ]
    looks = [
        ("Write-On Reveal", {"progress": 38, "frontGlow": 30, "edgeNoise": 10}),
        ("Liquid Fill", {"progress": 62, "fillMode": 2, "edgeNoise": 55, "noiseScale": 45,
                         "frontGlow": 80}),
        ("Ink Bleed", {"progress": 48, "fillMode": 1, "fillColorA": "#14141C", "edgeNoise": 80,
                       "noiseScale": 30, "trailOn": False}),
        ("Contour Topo", {"progress": 100, "contourOn": True, "contourSpacing": 20, "contourOnly": True,
                          "ghostOpacity": 25}),
        ("Neon Front", {"progress": 45, "frontGlow": 170, "frontColor": "#3CFFD2", "fillMode": 3,
                        "fillColorA": "#0B2B33"}),
        ("Two-Tone Style", {"progress": 70, "style2On": True, "style2Delay": 22, "style2Behind": True}),
        ("Left Wipe Organic", {"seedMode": 2, "progress": 55, "edgeNoise": 40}),
        ("Random Seeds Bloom", {"seedMode": 4, "progress": 40, "pointRadius": 90, "fillMode": 4}),
        ("Reverse Erase", {"progress": 35, "reverseFill": True, "ghostOpacity": 0, "compositeMode": 1}),
        ("Auto Loop", {"autoPlay": True, "autoDuration": 3.0, "fillMode": 2}),
        ("Four Points", {"pointCount": 4, "progress": 50, "frontGlow": 90}),
        ("Trail Ribbon", {"progress": 58, "trailAmount": 90, "ageLength": 25, "trailColor": "#FF5C8A"}),
        ("Arrival Debug", {"viewArrival": True}),
    ]
    passes = [(AF_INIT, "af0", 0.25, {})]
    prev = "af0"
    for i in range(8):
        tgt = "af%d" % (i + 1)
        passes.append((AF_STEP.replace("afPrev", prev), tgt, 0.25, {prev: prev}))
        prev = tgt
    passes.append((AF_MAIN, None, None, {"afField": prev}))
    # fix input name: final pass samples afField, bound to last target
    write_plugin("autofill", "AutoFill", "Plugin Everything Generate",
                 "Automatic write-on fill that floods the layer bounds from growth points, with "
                 "speed maps, bridges between islands, age gradients, contours and style layers.",
                 params, looks, passes, 80)


# ============================ Cartoon Moblur ==============================
CM_MAIN = r"""
vec2 cm_offset(float q_t) {
    // q_t: -1 (oldest) .. 0 (now). Motion is parameterised (no history access).
    vec2 q_off = vec2(velocityX, velocityY) * q_t * (shutterAngle / 360.0);
    int q_mode = int(floor(motionSource + 0.5));
    if (q_mode == 1) {
        float q_a = aurea.time.x * orbitSpeed + q_t * (shutterAngle / 360.0) * 1.6;
        float q_a0 = aurea.time.x * orbitSpeed;
        q_off = vec2(cos(q_a) - cos(q_a0), sin(q_a) - sin(q_a0)) * orbitRadius;
    } else if (q_mode == 2) {
        q_off = vec2(velocityX, velocityY) * q_t * (shutterAngle / 360.0);
        q_off.y += pathCurve * q_t * q_t * 60.0;
    }
    return q_off;
}
vec4 cm_sample(vec2 q_uv, float q_t) {
    vec2 q_anchor = fx_px(anchorPoint);
    vec2 q_rel = fx_px(q_uv) - q_anchor;
    float q_rot = radians(rotationVelocity) * q_t * (shutterAngle / 360.0);
    float q_sc = 1.0 + (scaleVelocity / 100.0) * q_t * (shutterAngle / 360.0);
    q_rel = fx_rot(q_rel, -q_rot) / max(q_sc, 0.05);
    float q_wob = sin(q_t * 12.566 + aurea.time.x * wobbleSpeed + float(trailSeed)) * wobble * q_t;
    vec2 q_off = cm_offset(q_t) * (tailLength / 100.0) + vec2(q_wob, q_wob * 0.6);
    q_rel.x *= 1.0 + (stretchAmount / 100.0) * abs(q_t) * 0.4;
    return fx_src(fx_uv(q_anchor + q_rel - q_off));
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_src(uv);
    int q_samples = int(clamp(samples, 2.0, 48.0));
    int q_style = int(floor(trailStyle + 0.5));
    vec4 q_acc = vec4(0.0);
    float q_wsum = 0.0;
    float q_phase = shutterPhase / 360.0;
    for (int q_i = 0; q_i < 48; ++q_i) {
        if (q_i >= q_samples) break;
        float q_f = float(q_i) / float(max(q_samples - 1, 1));  // 0 now .. 1 oldest
        float q_t = -(q_f) + q_phase;
        if (holdFrames > 0.5) {
            float q_steps = max(holdFrames, 1.0);
            q_t = floor(q_t * q_steps) / q_steps;
        }
        vec4 q_s = cm_sample(uv, q_t);
        float q_op = mix(opacityStart, opacityEnd, px_ease(q_f, opacityEasing)) / 100.0;
        float q_w = q_op * (fixedSampleMode > 0.5 ? 1.0 : sqrt(24.0 / float(q_samples)));
        if (q_style == 1) q_w = q_op * step(0.92, fract(q_f * echoCount));  // discrete echoes
        if (q_style == 2) q_w = q_op * (1.0 - q_f * taper / 100.0);          // tapered smear
        if (q_s.a < alphaThreshold / 100.0) continue;
        vec3 q_col = fx_straight(q_s).rgb;
        int q_cm = int(floor(colorMode + 0.5));
        if (q_cm == 1) q_col = fx_lin(trailColor.rgb);
        if (q_cm == 2) q_col = mix(fx_lin(trailColor.rgb), fx_lin(trailColor2.rgb), q_f);
        if (q_cm == 3) q_col = mix(q_col, fx_lin(trailColor.rgb),
                                    clamp(colorAmount / 100.0, 0.0, 1.0) * q_f);
        if (q_cm == 4) q_col = px_hue(q_col, q_f * hueTrail * 3.14159);
        float q_a = q_s.a * q_w;
        // Front-to-back accumulation keeps the head of the trail solid.
        q_acc.rgb += q_col * q_a * (1.0 - q_acc.a);
        q_acc.a += q_a * (1.0 - q_acc.a);
        q_wsum += q_w;
    }
    vec4 q_trail = fx_out(vec4(q_acc.rgb / max(q_acc.a, 1e-5), clamp(q_acc.a, 0.0, 1.0)));
    q_trail *= trailOpacity / 100.0;
    vec4 q_out;
    int q_comp = int(floor(compositeMode + 0.5));
    if (q_comp == 1) q_out = q_trail;
    else if (q_comp == 2) q_out = fx_composite(q_src, q_trail, 1.0);
    else q_out = fx_composite(q_src * (headOpacity / 100.0), q_trail, 0.0);
    if (smearSoftness > 0.5) {
        vec4 q_soft = fx_blur_src(uv, smearSoftness, 16);
        q_out = mix(q_out, fx_composite(q_src, q_soft * q_trail.a, 0.0),
                    clamp(smearSoftness / 40.0, 0.0, 0.6));
    }
    q_out = mix(q_src, q_out, clamp(mixAmount / 100.0, 0.0, 1.0));
    return px_finish(q_out, uv);
}
"""


def cartoon_moblur():
    params = [
        F("shutterAngle", "Shutter Angle (deg)", 360, 0, 1440),
        F("shutterPhase", "Shutter Phase (deg)", 0, -360, 360),
        I("samples", "Opacity Samples", 24, 2, 48),
        F("opacityStart", "Opacity Start (%)", 100, 0, 100),
        F("opacityEnd", "Opacity End (%)", 0, 0, 100),
        E("opacityEasing", "Opacity Easing", EASE_OPTS, 2),
        E("colorMode", "Trail Color Mode",
          ["Source", "Solid Fill", "Gradient Ramp", "Tint To Color", "Hue Trail"], 2),
        C("trailColor", "Trail Color", "#FF7A3C"),
        C("trailColor2", "Trail Color 2", "#3CA9FF"),
        F("colorAmount", "Color Amount (%)", 80, 0, 100),
        F("hueTrail", "Hue Trail Amount", 1.0, 0, 3),
        E("motionSource", "Motion Source", ["Manual Velocity", "Orbit", "Curved Path"], 0),
        F("velocityX", "Velocity X (px/frame)", 90, -1000, 1000),
        F("velocityY", "Velocity Y (px/frame)", -25, -1000, 1000),
        F("rotationVelocity", "Rotation Velocity (deg)", 0, -360, 360),
        F("scaleVelocity", "Scale Velocity (%)", 0, -200, 200),
        P("anchorPoint", "Anchor Point", [0.5, 0.5]),
        F("orbitRadius", "Orbit Radius (px)", 160, 0, 1200),
        F("orbitSpeed", "Orbit Speed", 1.6, -8, 8),
        F("pathCurve", "Path Curve", 0, -4, 4),
        E("trailStyle", "Trail Style", ["Continuous Smear", "Discrete Echoes", "Tapered Smear"], 0),
        F("echoCount", "Echo Count", 6, 1, 24),
        F("taper", "Taper (%)", 55, 0, 100),
        F("wobble", "Wobble (px)", 0, 0, 80),
        F("wobbleSpeed", "Wobble Speed", 6, 0, 30),
        I("holdFrames", "Hold Frames (stepped)", 0, 0, 12),
        F("trailOpacity", "Trail Opacity (%)", 100, 0, 200),
        F("smearSoftness", "Smear Softness (px)", 0, 0, 40),
        E("compositeMode", "Composite", ["Source Over Trail", "Trail Only", "Add Trail"], 0),
        F("mixAmount", "Mix With Original (%)", 100, 0, 100),
        B("fixedSampleMode", "Fixed Sample Mode", True),
        F("alphaThreshold", "Alpha Threshold (%)", 1, 0, 50),
        F("headOpacity", "Head Opacity (%)", 100, 0, 100),
        F("tailLength", "Tail Length (%)", 100, 10, 300),
        F("stretchAmount", "Stretch Along Motion (%)", 0, -50, 200),
        I("trailSeed", "Seed", 2, 0, 999),
    ]
    looks = [
        ("Classic Smear", {"colorMode": 0, "velocityX": 130, "velocityY": 0, "shutterAngle": 540}),
        ("Gradient Trail", {"colorMode": 2, "trailColor": "#FF5C8A", "trailColor2": "#7A3CFF",
                            "velocityX": 110, "velocityY": -40}),
        ("Orbit Ring", {"motionSource": 1, "orbitRadius": 190, "shutterAngle": 720, "colorMode": 4}),
        ("Echo Steps", {"trailStyle": 1, "echoCount": 7, "velocityX": 170, "velocityY": 30,
                        "opacityEnd": 25}),
        ("Tapered Comet", {"trailStyle": 2, "taper": 85, "velocityX": 200, "velocityY": -70,
                           "colorMode": 1, "trailColor": "#FFD23C"}),
        ("Spin Blur", {"rotationVelocity": 55, "velocityX": 0, "velocityY": 0, "shutterAngle": 720}),
        ("Zoom Trail", {"scaleVelocity": 65, "velocityX": 0, "velocityY": 0, "shutterAngle": 540}),
        ("Curved Swoosh", {"motionSource": 2, "pathCurve": 1.8, "velocityX": 150, "velocityY": 20}),
        ("Stepped Anime", {"holdFrames": 5, "samples": 30, "velocityX": 140, "colorMode": 0}),
        ("Wobbly Trail", {"wobble": 22, "velocityX": 100, "velocityY": 45}),
        ("Long Exposure", {"shutterAngle": 1260, "samples": 48, "opacityEnd": 12, "colorMode": 3}),
        ("Trail Only", {"compositeMode": 1, "velocityX": 120, "colorMode": 2}),
        ("Subtle Polish", {"shutterAngle": 180, "velocityX": 45, "velocityY": -12, "opacityEnd": 20,
                           "colorMode": 0}),
    ]
    write_plugin("cartoon-moblur", "Cartoon Moblur", "Plugin Everything Stylize",
                 "Stylised cartoon motion trail from shutter angle and phase, with solid or "
                 "gradient colour, opacity ramp, echoes and orbit/curved motion sources.",
                 params, looks, [(CM_MAIN, None, None, {})], 500)


# =============================== Discotext ================================
DT_FIELD = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_src(uv);
    float q_a = q_src.a;
    float q_e = max(strokeWidth, 1.0);
    float q_gx = fx_src(uv + fx_uv(vec2(q_e, 0.0))).a - fx_src(uv - fx_uv(vec2(q_e, 0.0))).a;
    float q_gy = fx_src(uv + fx_uv(vec2(0.0, q_e))).a - fx_src(uv - fx_uv(vec2(0.0, q_e))).a;
    float q_grad = clamp(length(vec2(q_gx, q_gy)) * 1.6, 0.0, 1.0);
    // Contour band: near the alpha edge, inside or outside per alignment.
    float q_band = q_grad;
    int q_align = int(floor(strokeAlign + 0.5));
    if (q_align == 0) q_band *= q_a;
    if (q_align == 2) q_band *= 1.0 - q_a;
    return vec4(q_a, q_band, q_grad, 1.0);
}
"""


def dt_blur(inp, axis):
    return r"""
vec4 aurea_main(vec2 uv) {
    float q_r = strokeWidth * 0.55;
    if (q_r < 0.5) return textureLod(%s, uv, 0.0);
    vec2 q_dir = (%d == 0) ? vec2(1.0, 0.0) : vec2(0.0, 1.0);
    vec4 q_sum = vec4(0.0);
    float q_wsum = 0.0;
    for (int q_i = -5; q_i <= 5; ++q_i) {
        float q_t = float(q_i) / 2.5;
        float q_w = exp(-0.5 * q_t * q_t);
        q_sum += textureLod(%s, uv + fx_uv(q_dir * q_t * q_r), 0.0) * q_w;
        q_wsum += q_w;
    }
    return q_sum / max(q_wsum, 1e-5);
}
""" % (inp, axis, inp)


DT_MAIN = r"""
float dt_order(vec2 q_uv) {
    int q_mode = int(floor(orderMode + 0.5));
    vec2 q_c = q_uv - vec2(0.5);
    if (q_mode == 1) return 1.0 - q_uv.x;
    if (q_mode == 2) return clamp(length(q_c) * 1.7, 0.0, 1.0);
    if (q_mode == 3) return clamp(1.0 - length(q_c) * 1.7, 0.0, 1.0);
    if (q_mode == 4) return clamp(atan(q_c.y, q_c.x) / 6.2831853 + 0.5, 0.0, 1.0);
    if (q_mode == 5) return q_uv.y;
    if (q_mode == 6) {
        vec2 q_cell = floor(fx_px(q_uv) / max(unitSize, 8.0));
        return fx_hash(q_cell + float(orderSeed) * 3.17);
    }
    return clamp(q_uv.x * 0.82 + q_uv.y * 0.18, 0.0, 1.0);  // reading order
}
float dt_trim_mask(float q_order, float q_unit, float q_trim_off) {
    float q_start = trimStart / 100.0;
    float q_end = trimEnd / 100.0;
    float q_off = trimOffset / 100.0 + q_trim_off;
    float q_pos = fract(q_order + q_off + q_unit * stagger / 100.0);
    float q_lo = min(q_start, q_end);
    float q_hi = max(q_start, q_end);
    float q_soft = max(capSoftness / 100.0 * 0.08, 0.0015);
    int q_cap = int(floor(capStyle + 0.5));
    if (q_cap == 1) q_soft *= 2.2;        // round caps: softer ends
    if (q_cap == 2) q_soft *= 0.35;       // square caps: harder ends
    float q_m = smoothstep(q_lo - q_soft, q_lo + q_soft, q_pos) *
                (1.0 - smoothstep(q_hi - q_soft, q_hi + q_soft, q_pos));
    if (dashOn > 0.5) {
        float q_period = max(dashLength + gapLength, 0.01);
        float q_dp = fract((q_pos * 100.0 + dashOffset) / q_period);
        float q_duty = dashLength / q_period;
        q_m *= smoothstep(q_duty + 0.04, q_duty - 0.04, q_dp);
    }
    return q_m;
}
vec4 dt_layer(vec2 q_uv, float q_clone_idx) {
    vec4 q_field = textureLod(dtBand, q_uv, 0.0);
    vec4 q_src = textLayer_connected ? textureLod(textLayer, q_uv, 0.0) : fx_src(q_uv);
    float q_order = dt_order(q_uv);
    float q_unit = floor(fx_px(q_uv).x / max(unitSize, 8.0)) +
                   floor(fx_px(q_uv).y / max(unitSize * 1.6, 8.0)) * 7.0;
    if (staggerReverse > 0.5) q_unit = -q_unit;
    float q_trim = dt_trim_mask(q_order, q_unit, q_clone_idx * cloneTrim / 100.0);
    float q_stroke_a = clamp(q_field.g * 1.5, 0.0, 1.0) * q_trim;
    vec3 q_stroke_col = fx_lin(strokeColor.rgb);
    if (gradientOn > 0.5) {
        q_stroke_col = mix(q_stroke_col, fx_lin(strokeColor2.rgb), clamp(q_order, 0.0, 1.0));
    }
    if (q_clone_idx > 0.5) {
        q_stroke_col = mix(q_stroke_col, fx_lin(cloneColor.rgb),
                           clamp(cloneTint / 100.0, 0.0, 1.0));
    }
    float q_fill_prog = clamp((trimEnd / 100.0 - fillDelay / 100.0) /
                              max(fillReveal / 100.0, 0.01), 0.0, 1.0);
    float q_fill_a = q_src.a * (fillOpacity / 100.0) *
                     smoothstep(q_order - 0.05, q_order + 0.05, q_fill_prog * 1.1);
    vec4 q_fill = fx_out(vec4(fx_straight(q_src).rgb, q_fill_a));
    if (fillColorOn > 0.5) {
        q_fill = fx_out(vec4(mix(fx_straight(q_src).rgb, fx_lin(fillColor.rgb),
                                 clamp(fillColorAmount / 100.0, 0.0, 1.0)), q_fill_a));
    }
    vec4 q_stroke = fx_out(vec4(q_stroke_col, q_stroke_a * (strokeOpacity / 100.0)));
    return fx_composite(q_stroke, q_fill, 0.0);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_src(uv);
    vec4 q_out = vec4(0.0);
    int q_clones = int(clamp(cloneCount, 0.0, 12.0));
    // Clones back-to-front, each offset/rotated/scaled (faux-3D stack).
    for (int q_i = 12; q_i >= 0; --q_i) {
        if (q_i > q_clones) continue;
        float q_f = float(q_i);
        vec2 q_anchor = fx_px(vec2(0.5));
        vec2 q_rel = fx_px(uv) - q_anchor - vec2(cloneOffsetX, cloneOffsetY) * q_f;
        q_rel = fx_rot(q_rel, -radians(cloneRotation) * q_f);
        q_rel /= pow(max(cloneScale / 100.0, 0.05), q_f);
        vec2 q_cuv = fx_uv(q_anchor + q_rel);
        vec4 q_layer = dt_layer(q_cuv, q_f);
        float q_op = q_i == 0 ? 1.0 : pow(clamp(cloneOpacity / 100.0, 0.0, 1.0), q_f);
        q_out = fx_composite(q_layer * q_op, q_out, 0.0);
    }
    // Motion blur: blend trimmed states either side of the current trim.
    if (motionBlurOn > 0.5 && mbSamples > 1.5) {
        vec4 q_acc = q_out;
        int q_n = int(clamp(mbSamples, 2.0, 8.0));
        for (int q_i = 1; q_i < 8; ++q_i) {
            if (q_i >= q_n) break;
            float q_shift = (float(q_i) / float(q_n) - 0.5 + mbPhase / 720.0) * (mbAngle / 360.0) * 0.2;
            vec4 q_s = dt_layer(uv + fx_uv(vec2(q_shift * aurea.region.z * 0.1, 0.0)), 0.0);
            q_acc = mix(q_acc, q_s, 0.35);
        }
        q_out = q_acc;
    }
    int q_comp = int(floor(compositeMode + 0.5));
    if (q_comp == 1) q_out = fx_composite(q_out, q_src, 0.0);
    if (q_comp == 2) q_out = fx_composite(q_src, q_out, 0.0);
    return px_finish(q_out, uv);
}
"""


def discotext():
    params = [
        F("trimStart", "Trim Start (%)", 0, 0, 100),
        F("trimEnd", "Trim End (%)", 62, 0, 100),
        F("trimOffset", "Trim Offset (%)", 0, -100, 100),
        E("orderMode", "Order", ["Reading (L-R)", "Right To Left", "Center Out", "Outside In",
                                 "Radial", "Top To Bottom", "Random Units"], 0),
        I("orderSeed", "Order Seed", 6, 0, 999),
        F("stagger", "Stagger Per Unit (%)", 4, -50, 50),
        B("staggerReverse", "Stagger Reverse"),
        F("unitSize", "Unit Size (px)", 90, 12, 600),
        F("strokeWidth", "Stroke Width (px)", 7, 0.5, 80),
        E("strokeAlign", "Stroke Align", ["Inside", "Center", "Outside"], 1),
        E("capStyle", "Cap Style", ["Butt", "Round", "Square"], 1),
        F("capSoftness", "Cap Softness (%)", 40, 0, 100),
        C("strokeColor", "Stroke Color", "#FFD23C"),
        F("strokeOpacity", "Stroke Opacity (%)", 100, 0, 100),
        B("gradientOn", "Stroke Gradient", True),
        C("strokeColor2", "Stroke Color 2", "#FF5C8A"),
        B("dashOn", "Dashes"),
        F("dashLength", "Dash Length (%)", 6, 0.1, 50),
        F("gapLength", "Gap Length (%)", 4, 0.1, 50),
        F("dashOffset", "Dash Offset (%)", 0, -100, 100),
        F("fillOpacity", "Fill Opacity (%)", 100, 0, 100),
        F("fillReveal", "Fill Reveal (%)", 55, 1, 100),
        F("fillDelay", "Fill Delay (%)", 8, -50, 90),
        B("fillColorOn", "Fill Color Override"),
        C("fillColor", "Fill Color", "#FFFFFF"),
        F("fillColorAmount", "Fill Color Amount (%)", 80, 0, 100),
        I("cloneCount", "Clones", 5, 0, 12),
        F("cloneOffsetX", "Clone Offset X (px)", 7, -200, 200),
        F("cloneOffsetY", "Clone Offset Y (px)", 7, -200, 200),
        F("cloneScale", "Clone Scale (%)", 100, 50, 150),
        F("cloneRotation", "Clone Rotation (deg)", 0, -45, 45),
        F("cloneOpacity", "Clone Opacity (%)", 82, 0, 100),
        F("cloneTrim", "Clone Trim Offset (%)", 3, -50, 50),
        C("cloneColor", "Clone Color", "#3C6BFF"),
        F("cloneTint", "Clone Tint (%)", 65, 0, 100),
        B("motionBlurOn", "Motion Blur"),
        F("mbAngle", "Motion Blur Angle (deg)", 180, 0, 720),
        I("mbSamples", "Motion Blur Samples", 4, 1, 8),
        F("mbPhase", "Motion Blur Phase (deg)", 0, -360, 360),
        E("compositeMode", "Composite", ["Trim Only", "Over Source", "Source Over Trim"], 0),
        L("textLayer", "Text Layer (reference)"),
    ]
    looks = [
        ("Trim Reveal", {"trimEnd": 45, "cloneCount": 0, "fillOpacity": 0}),
        ("Faux 3D Stack", {"trimEnd": 100, "cloneCount": 10, "cloneOffsetX": 6, "cloneOffsetY": 6,
                           "fillOpacity": 100}),
        ("Dashed Outline", {"dashOn": True, "trimEnd": 100, "cloneCount": 0, "strokeWidth": 5}),
        ("Center Burst", {"orderMode": 2, "trimEnd": 55, "cloneCount": 3}),
        ("Radial Sweep", {"orderMode": 4, "trimEnd": 70, "cloneCount": 0, "dashOn": True}),
        ("Random Stagger", {"orderMode": 6, "stagger": 18, "trimEnd": 65}),
        ("Neon Outline", {"strokeColor": "#3CFFD2", "strokeColor2": "#3CA9FF", "strokeWidth": 4,
                          "trimEnd": 100, "fillOpacity": 25, "cloneCount": 4, "cloneColor": "#0B3B4D"}),
        ("Gold Foil Trim", {"strokeColor": "#FFE9A8", "strokeColor2": "#B8860B", "strokeWidth": 9,
                            "trimEnd": 80}),
        ("Echo Clones", {"cloneCount": 12, "cloneOffsetX": 16, "cloneOffsetY": -10, "cloneOpacity": 55,
                         "cloneTrim": 6}),
        ("Inside Stroke", {"strokeAlign": 0, "strokeWidth": 14, "trimEnd": 100, "cloneCount": 0}),
        ("Outside Halo", {"strokeAlign": 2, "strokeWidth": 16, "trimEnd": 100, "fillOpacity": 100}),
        ("Motion Trim", {"motionBlurOn": True, "mbSamples": 8, "trimEnd": 58}),
        ("Full Outline", {"trimEnd": 100, "fillReveal": 100, "fillDelay": 0, "cloneCount": 0}),
    ]
    passes = [(DT_FIELD, "dtF", 0.5, {}),
              (dt_blur("dtF", 0), "dtB1", 0.5, {"dtF": "dtF"}),
              (dt_blur("dtB1", 1), "dtBand", 0.5, {"dtB1": "dtB1"}),
              (DT_MAIN, None, None, {"dtBand": "dtBand"})]
    write_plugin("discotext", "Discotext", "Plugin Everything Text",
                 "Trim paths for live text: start, end and offset with caps, dashes, stagger, "
                 "clones and motion blur. Shader approximation of glyph-path trimming.",
                 params, looks, passes, 320)


# ================================ Extrude =================================
EX_FIELD = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_src(uv);
    // Soft alpha field for bevel/AO estimation.
    vec4 q_soft = fx_blur_src(uv, max(bevelSize, 1.0), 24);
    return vec4(q_src.a, q_soft.a, fx_luma(fx_straight(q_src).rgb), 1.0);
}
"""
EX_MAIN = r"""
vec2 ex_dir_vec(vec2 q_uv) {
    int q_mode = int(floor(extrudeMode + 0.5));
    if (q_mode == 1) {
        // Vanishing: direction points away from the vanishing point.
        vec2 q_d = fx_px(q_uv) - fx_px(vanishingPoint);
        return q_d / max(length(q_d), 1.0);
    }
    if (q_mode == 2) {
        // 3D: direction from yaw/pitch rotation of the extrusion axis.
        return vec2(sin(rotY) * cos(rotX), -sin(rotX) + 0.35 * sin(rotY));
    }
    return fx_dir(direction + rotZ);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_src(uv);
    vec4 q_field = textureLod(exField, uv, 0.0);
    vec2 q_dir = ex_dir_vec(uv);
    float q_depth = depth * (1.0 - innerAmount / 100.0 * 1.6);
    float q_front = q_depth * clamp(frontDepth / 100.0, 0.0, 2.0);
    float q_back = q_depth * clamp(backDepth / 100.0, 0.0, 2.0);
    // March from the back face to the front face; first alpha hit = surface.
    int q_steps = int(clamp(qualitySteps, 8.0, 48.0));
    float q_hit_t = -1.0;
    float q_hit_a = 0.0;
    vec2 q_hit_uv = uv;
    float q_ao = 0.0;
    for (int q_i = 0; q_i < 48; ++q_i) {
        if (q_i >= q_steps) break;
        float q_t = float(q_i) / float(max(q_steps - 1, 1));  // 0 back .. 1 front
        float q_off = mix(q_back, -q_front, q_t);
        vec2 q_suv = uv + fx_uv(q_dir * q_off);
        // Perspective shrink toward the back in Vanishing/3D modes.
        int q_mode = int(floor(extrudeMode + 0.5));
        if (q_mode > 0) {
            vec2 q_piv = fx_px(pivotPoint);
            float q_sc = 1.0 + (1.0 - q_t) * (perspectiveAmount / 100.0) * 0.35;
            q_suv = fx_uv(q_piv + (fx_px(q_suv) - q_piv) / max(q_sc, 0.2));
        }
        float q_a = fx_src(q_suv).a;
        q_ao += q_a * (1.0 - q_t);
        if (q_a > clamp(0.45 - expandAmount / 240.0, 0.02, 0.95) && q_hit_t < 0.0) {
            q_hit_t = q_t;
            q_hit_a = q_a;
            q_hit_uv = q_suv;
        }
    }
    if (q_hit_t < 0.0) {
        return px_finish(vec4(0.0), uv);
    }
    vec4 q_face_src = fx_src(q_hit_uv);
    float q_is_face = step(0.97, q_hit_t) + step(q_hit_t, 0.03);
    q_is_face = clamp(q_is_face, 0.0, 1.0);
    // Side normal from the alpha gradient at the hit point.
    float q_e = 2.0;
    float q_gx = fx_src(q_hit_uv + fx_uv(vec2(q_e, 0.0))).a -
                 fx_src(q_hit_uv - fx_uv(vec2(q_e, 0.0))).a;
    float q_gy = fx_src(q_hit_uv + fx_uv(vec2(0.0, q_e))).a -
                 fx_src(q_hit_uv - fx_uv(vec2(0.0, q_e))).a;
    vec2 q_n2 = normalize(vec2(q_gx, q_gy) + vec2(1e-5));
    float q_side_angle = atan(q_n2.y, q_n2.x) / 6.2831853 + 0.5;
    // Shading: solid / gradient-by-angle (colour wheel) / gradient-by-depth.
    vec3 q_side = fx_lin(sideColor.rgb);
    int q_sm = int(floor(sideShading + 0.5));
    if (q_sm == 1) {
        vec3 q_wheel = fx_hsv2rgb(vec3(fract(q_side_angle + gradientOffset / 360.0),
                                       gradientSaturation / 100.0, 1.0));
        q_side = mix(q_side, q_wheel, clamp(gradientAmount / 100.0, 0.0, 1.0));
    } else if (q_sm == 2) {
        q_side = mix(fx_lin(sideColor2.rgb), fx_lin(sideColor.rgb), q_hit_t);
    } else if (q_sm == 3) {
        float q_band = step(0.5, fract(q_hit_t * max(stripeCount, 1.0)));
        q_side = mix(fx_lin(sideColor.rgb), fx_lin(sideColor2.rgb), q_band * stripeAmount / 100.0);
    }
    if (sourceSideMix > 0.01) {
        q_side = mix(q_side, fx_straight(q_face_src).rgb, clamp(sourceSideMix / 100.0, 0.0, 1.0));
    }
    // Lighting: key + fill + ambient + specular + rim.
    vec2 q_key_dir = fx_dir(keyAzimuth);
    float q_diff = clamp(dot(q_n2, q_key_dir) * 0.5 + 0.5, 0.0, 1.0);
    q_diff = pow(q_diff, max(keyFalloff, 0.05));
    vec3 q_light = fx_lin(ambientColor.rgb) * (ambientIntensity / 100.0) +
                   fx_lin(keyColor.rgb) * q_diff * (keyIntensity / 100.0) +
                   fx_lin(fillColor.rgb) * (1.0 - q_diff) * (fillIntensity / 100.0);
    float q_spec = pow(clamp(dot(q_n2, q_key_dir), 0.0, 1.0), mix(60.0, 4.0, roughness / 100.0));
    q_light += fx_lin(keyColor.rgb) * q_spec * (specular / 100.0);
    float q_rim = pow(1.0 - abs(dot(q_n2, q_dir)), 3.0);
    q_light += fx_lin(rimColor.rgb) * q_rim * (rimAmount / 100.0);
    vec3 q_side_lit = q_side * q_light * (1.0 - sideDarken / 100.0 * (1.0 - q_hit_t));
    q_ao = clamp(q_ao / float(q_steps) * 2.2, 0.0, 1.0);
    q_side_lit *= 1.0 - q_ao * (aoAmount / 100.0) * (1.0 - q_hit_t);
    // Bevel: brighten near the front edge using the soft alpha field.
    float q_bevel = smoothstep(0.25, 0.75, q_field.g) * (1.0 - smoothstep(0.75, 0.98, q_field.g));
    vec3 q_bevel_col = mix(q_side_lit, fx_lin(bevelColor.rgb),
                           q_bevel * clamp(bevelAmount / 100.0, 0.0, 1.0) * step(0.8, q_hit_t));
    // Face colour.
    vec3 q_face = fx_straight(q_face_src).rgb;
    int q_fm = int(floor(faceMode + 0.5));
    if (q_fm == 1) q_face = fx_lin(faceColor.rgb);
    if (q_fm == 2) q_face = mix(q_face, fx_lin(faceColor.rgb), clamp(faceColorAmount / 100.0, 0.0, 1.0));
    q_face *= 1.0 + (faceLight / 100.0 - 1.0) * 0.6;
    vec3 q_rgb = mix(q_bevel_col, q_face, q_is_face * clamp(faceOpacity / 100.0, 0.0, 1.0));
    float q_alpha = clamp(q_hit_a * (sideOpacity / 100.0) + q_is_face * q_face_src.a, 0.0, 1.0);
    if (q_is_face > 0.5) q_alpha = q_face_src.a;
    // Contact shadow: darkened offset silhouette behind the extrusion.
    vec4 q_out = fx_out(vec4(q_rgb, q_alpha));
    if (shadowAmount > 0.01) {
        vec2 q_sh_uv = uv - fx_uv(fx_dir(shadowAngle) * shadowDistance);
        float q_sh = fx_src(q_sh_uv).a * (shadowAmount / 100.0) * 0.55;
        vec4 q_shadow = fx_out(vec4(fx_lin(shadowColor.rgb), clamp(q_sh, 0.0, 1.0)));
        q_out = fx_composite(q_out, q_shadow, 0.0);
    }
    int q_view = int(floor(viewMode + 0.5));
    if (q_view == 1) q_out = fx_out(vec4(vec3(q_hit_t), q_alpha));
    if (q_view == 2) q_out = fx_out(vec4(q_side_lit, q_alpha));
    return px_finish(q_out, uv);
}
"""


def extrude():
    params = [
        E("extrudeMode", "Extrude Mode", ["2D Directional", "Vanishing", "3D"], 0),
        F("depth", "Depth (px)", 90, 0, 1200),
        A("direction", "Direction", 135),
        F("frontDepth", "Front Depth (%)", 15, 0, 200),
        F("backDepth", "Back Depth (%)", 85, 0, 200),
        F("innerAmount", "Inner Extrusion (%)", 0, 0, 100),
        P("pivotPoint", "Pivot Anchor", [0.5, 0.5]),
        P("vanishingPoint", "Vanishing Point", [0.5, 0.5]),
        F("perspectiveAmount", "Perspective (%)", 45, 0, 200),
        A("rotX", "3D Rotation X", 18),
        A("rotY", "3D Rotation Y", -28),
        A("rotZ", "3D Rotation Z"),
        F("expandAmount", "Expand (px)", 0, -60, 120),
        F("bevelSize", "Bevel Size (px)", 7, 0, 80),
        F("bevelAmount", "Bevel Amount (%)", 55, 0, 100),
        C("bevelColor", "Bevel Color", "#FFF3D6"),
        E("faceMode", "Face Mode", ["Source", "Solid", "Tint Source"], 0),
        C("faceColor", "Face Color", "#FFFFFF"),
        F("faceColorAmount", "Face Color Amount (%)", 70, 0, 100),
        F("faceOpacity", "Face Opacity (%)", 100, 0, 100),
        F("faceLight", "Face Light (%)", 100, 0, 300),
        E("sideShading", "Side Shading", ["Solid", "Gradient Wheel", "Gradient Depth", "Stripes"], 1),
        C("sideColor", "Side Color", "#3C6BFF"),
        C("sideColor2", "Side Color 2", "#141C3C"),
        F("gradientAmount", "Gradient Amount (%)", 75, 0, 100),
        F("gradientSaturation", "Gradient Saturation (%)", 65, 0, 100),
        F("gradientOffset", "Gradient Offset (deg)", 0, -360, 360),
        F("stripeCount", "Stripe Count", 8, 1, 48),
        F("stripeAmount", "Stripe Amount (%)", 70, 0, 100),
        F("sourceSideMix", "Source Side Mix (%)", 15, 0, 100),
        F("sideDarken", "Side Darken (%)", 45, 0, 100),
        F("sideOpacity", "Side Opacity (%)", 100, 0, 100),
        A("keyAzimuth", "Key Light Azimuth", -45),
        C("keyColor", "Key Color", "#FFF1DC"),
        F("keyIntensity", "Key Intensity (%)", 95, 0, 300),
        F("keyFalloff", "Key Falloff", 1.2, 0.1, 5),
        C("fillColor", "Fill Color", "#7FB2FF"),
        F("fillIntensity", "Fill Intensity (%)", 35, 0, 300),
        C("ambientColor", "Ambient Color", "#FFFFFF"),
        F("ambientIntensity", "Ambient Intensity (%)", 38, 0, 200),
        F("specular", "Specular (%)", 35, 0, 200),
        F("roughness", "Roughness (%)", 45, 0, 100),
        F("rimAmount", "Rim Amount (%)", 30, 0, 200),
        C("rimColor", "Rim Color", "#BFE3FF"),
        F("aoAmount", "Ambient Occlusion (%)", 45, 0, 100),
        F("shadowAmount", "Shadow Amount (%)", 40, 0, 100),
        F("shadowDistance", "Shadow Distance (px)", 26, 0, 400),
        A("shadowAngle", "Shadow Angle", 135),
        C("shadowColor", "Shadow Color", "#101018"),
        I("qualitySteps", "Quality Steps", 36, 8, 48),
        E("viewMode", "View", ["Final", "Depth", "Sides Only"], 0),
    ]
    looks = [
        ("Classic 3D Type", {"depth": 110, "direction": 135, "sideShading": 0, "sideColor": "#2B3A8F"}),
        ("Rainbow Wheel", {"depth": 130, "sideShading": 1, "gradientSaturation": 90, "gradientAmount": 95}),
        ("Vanishing Tunnel", {"extrudeMode": 1, "depth": 260, "perspectiveAmount": 90}),
        ("3D Camera Tilt", {"extrudeMode": 2, "depth": 150, "rotX": 24, "rotY": -38}),
        ("Inner Carve", {"innerAmount": 72, "depth": 120, "sideColor": "#FF7A3C"}),
        ("Gold Bevel", {"bevelAmount": 90, "bevelColor": "#FFE9A8", "sideColor": "#8A5A12",
                        "specular": 90, "roughness": 25}),
        ("Striped Sides", {"sideShading": 3, "stripeCount": 12, "sideColor": "#FF5C8A",
                           "sideColor2": "#3CA9FF", "depth": 140}),
        ("Depth Gradient", {"sideShading": 2, "sideColor": "#FFD23C", "sideColor2": "#7A1E5C",
                            "depth": 180}),
        ("Long Isometric", {"depth": 340, "direction": 150, "qualitySteps": 48}),
        ("Soft Studio", {"keyIntensity": 70, "ambientIntensity": 65, "aoAmount": 25, "shadowAmount": 55}),
        ("Neon Rim", {"rimAmount": 140, "rimColor": "#3CFFD2", "sideColor": "#101828",
                      "ambientIntensity": 18}),
        ("Flat Poster", {"depth": 55, "sideShading": 0, "sideColor": "#E63C3C", "faceMode": 1,
                         "faceColor": "#FFF6E6", "keyIntensity": 40, "ambientIntensity": 80}),
        ("Depth Matte", {"viewMode": 1, "depth": 160}),
    ]
    passes = [(EX_FIELD, "exField", 0.5, {}),
              (EX_MAIN, None, None, {"exField": "exField"})]
    write_plugin("extrude", "Extrude", "Plugin Everything 3D",
                 "Extrudes live text, shapes and masks with Directional, Vanishing and 3D modes, "
                 "inner extrusion, front/back depth, bevel and gradient shading. Shader "
                 "approximation (no AE camera).",
                 params, looks, passes, 700)


# ============================ Shadow Studio 3 =============================
SS_FIELD = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_src(uv);
    vec4 q_soft = fx_blur_src(uv, max(lightRadius, 1.0), 24);
    return vec4(q_src.a, q_soft.a, fx_luma(fx_straight(q_src).rgb), 1.0);
}
"""
SS_SHADOW = r"""
vec4 aurea_main(vec2 uv) {
    // Raymarch the alpha toward the light: occlusion + distance travelled.
    vec2 q_to_light;
    float q_max_dist = shadowLength;
    int q_lt = int(floor(lightType + 0.5));
    if (q_lt == 1) {
        vec2 q_d = fx_px(lightPosition) - fx_px(uv);
        q_max_dist = min(shadowLength, length(q_d));
        q_to_light = q_d / max(length(q_d), 1.0);
    } else {
        q_to_light = fx_dir(lightAngle);
    }
    int q_steps = int(clamp(raySteps, 8.0, 48.0));
    float q_occ = 0.0;
    float q_first = 1.0;
    vec3 q_bounce = vec3(0.0);
    for (int q_i = 1; q_i < 48; ++q_i) {
        if (q_i >= q_steps) break;
        float q_t = float(q_i) / float(q_steps);
        float q_dist = q_t * q_max_dist;
        vec2 q_suv = uv + fx_uv(q_to_light * q_dist);
        vec4 q_s = fx_src(q_suv);
        float q_a = q_s.a;
        // Height: taller occluders block more of a low light.
        float q_h = heightAmount / 100.0;
        float q_block = q_a * clamp(1.2 - q_t * (1.5 - q_h) * (1.6 - lightHeight / 125.0), 0.0, 1.0);
        if (q_block > 0.03 && q_first > 0.99) q_first = q_t;
        q_occ = max(q_occ, q_block);
        q_bounce += fx_straight(q_s).rgb * q_a * (1.0 - q_t);
    }
    q_bounce /= float(q_steps);
    float q_fall = pow(clamp(1.0 - q_first, 0.0, 1.0), max(falloffPower, 0.05));
    float q_shadow = clamp(q_occ * mix(0.35, 1.0, q_fall), 0.0, 1.0);
    if (inverseShadow > 0.5) q_shadow = clamp(q_shadow * 1.4 - 0.15, 0.0, 1.0);
    return vec4(q_shadow, q_first, q_bounce.r, q_bounce.g);
}
"""


def ss_blur(inp, axis):
    return r"""
vec4 aurea_main(vec2 uv) {
    float q_r = softness * (0.4 + softnessGrow / 100.0);
    if (q_r < 0.5) return textureLod(%s, uv, 0.0);
    vec2 q_dir = (%d == 0) ? vec2(1.0, 0.0) : vec2(0.0, 1.0);
    vec4 q_sum = vec4(0.0);
    float q_wsum = 0.0;
    for (int q_i = -6; q_i <= 6; ++q_i) {
        float q_t = float(q_i) / 3.0;
        float q_w = exp(-0.5 * q_t * q_t);
        q_sum += textureLod(%s, uv + fx_uv(q_dir * q_t * q_r), 0.0) * q_w;
        q_wsum += q_w;
    }
    return q_sum / max(q_wsum, 1e-5);
}
""" % (inp, axis, inp)


SS_MAIN = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_src(uv);
    vec4 q_field = textureLod(ssField, uv, 0.0);
    vec4 q_sh = textureLod(ssSoft, uv - fx_uv(fx_dir(lightAngle) * shadowDistance), 0.0);
    float q_shadow = clamp(q_sh.r, 0.0, 1.0);
    // Distance-based softening: far shadows are softer and lighter.
    q_shadow *= mix(1.0, 0.55, clamp(q_sh.g, 0.0, 1.0) * (fadeAmount / 100.0));
    q_shadow = pow(q_shadow, max(matteGamma, 0.05));
    q_shadow = clamp(q_shadow + alphaBias / 100.0, 0.0, 1.0);
    // Shadow colour: solid / gradient by distance / layer colour influence.
    vec3 q_sh_col = fx_lin(shadowColor.rgb);
    int q_cm = int(floor(colorMode + 0.5));
    if (q_cm == 1) {
        float q_g = clamp(pow(1.0 - q_sh.g, max(gradientEasing, 0.05)) +
                          gradientOffset / 100.0, 0.0, 1.0);
        q_sh_col = mix(fx_lin(shadowColor2.rgb), fx_lin(shadowColor.rgb), q_g);
    }
    if (fillInfluence > 0.01) {
        vec3 q_bounce = vec3(q_sh.b, q_sh.a, q_sh.b * 0.7);
        q_sh_col = mix(q_sh_col, q_bounce * 1.6, clamp(fillInfluence / 100.0, 0.0, 1.0) * q_shadow);
    }
    if (textureAmount > 0.01) {
        float q_tex = fx_fbm(fx_px(uv) / max(textureScale, 2.0) + float(textureSeed), 4);
        q_shadow *= 1.0 + (q_tex - 0.5) * (textureAmount / 100.0) * 1.2;
        q_shadow = clamp(q_shadow, 0.0, 1.0);
    }
    float q_sh_alpha = q_shadow * (shadowOpacity / 100.0);
    vec4 q_shadow_layer = fx_out(vec4(q_sh_col, clamp(q_sh_alpha, 0.0, 1.0)));
    // Inner shadow: occlusion clipped inside the layer alpha.
    vec4 q_out;
    if (innerShadow > 0.5) {
        vec3 q_rgb = fx_straight(q_src).rgb;
        q_rgb = mix(q_rgb, q_sh_col, clamp(q_sh_alpha, 0.0, 1.0) * q_src.a);
        q_out = fx_out(vec4(q_rgb, q_src.a));
    } else {
        q_out = fx_composite(q_src, q_shadow_layer, 0.0);
    }
    // Bevel light + AO + SSS + glossy reflection from the alpha field.
    float q_edge = smoothstep(0.15, 0.6, q_field.g) * (1.0 - smoothstep(0.6, 0.95, q_field.g));
    if (bevelAmount > 0.01) {
        vec2 q_ld = fx_dir(lightAngle);
        float q_gx = textureLod(ssField, uv + fx_uv(vec2(3.0, 0.0)), 0.0).g -
                     textureLod(ssField, uv - fx_uv(vec2(3.0, 0.0)), 0.0).g;
        float q_gy = textureLod(ssField, uv + fx_uv(vec2(0.0, 3.0)), 0.0).g -
                     textureLod(ssField, uv - fx_uv(vec2(0.0, 3.0)), 0.0).g;
        float q_bev = clamp(dot(normalize(vec2(q_gx, q_gy) + vec2(1e-5)), q_ld), -1.0, 1.0);
        vec3 q_rgb = fx_straight(q_out).rgb;
        q_rgb += fx_lin(bevelColor.rgb) * max(q_bev, 0.0) * q_edge * (bevelAmount / 100.0);
        q_rgb *= 1.0 - max(-q_bev, 0.0) * q_edge * (bevelAmount / 100.0) * 0.6;
        q_out = fx_out(vec4(max(q_rgb, vec3(0.0)), q_out.a));
    }
    if (aoAmount > 0.01) {
        float q_ao = (1.0 - q_field.g) * q_src.a;
        vec3 q_rgb = fx_straight(q_out).rgb * (1.0 - q_ao * (aoAmount / 100.0) * 0.7);
        q_out = fx_out(vec4(q_rgb, q_out.a));
    }
    if (sssAmount > 0.01) {
        float q_sss = q_edge * q_shadow;
        vec3 q_rgb = fx_straight(q_out).rgb + fx_lin(sssColor.rgb) * q_sss * (sssAmount / 100.0);
        q_out = fx_out(vec4(q_rgb, q_out.a));
    }
    if (glossyAmount > 0.01) {
        vec2 q_refl_uv = uv + fx_uv(fx_dir(lightAngle) * glossyDistance);
        vec3 q_refl = fx_straight(fx_src(q_refl_uv)).rgb;
        vec3 q_rgb = fx_straight(q_out).rgb + q_refl * q_edge * (glossyAmount / 100.0) * 0.6;
        q_out = fx_out(vec4(q_rgb, q_out.a));
    }
    if (lightAmount > 0.01) {
        float q_light = (1.0 - q_shadow) * q_field.g;
        vec3 q_rgb = fx_straight(q_out).rgb + fx_lin(lightColor.rgb) * q_light *
                     (lightAmount / 100.0) * 0.5;
        q_out = fx_out(vec4(q_rgb, q_out.a));
    }
    if (contactAmount > 0.01 && innerShadow < 0.5) {
        float q_contact = (1.0 - q_field.g) * smoothstep(0.0, 0.55, q_field.g);
        vec4 q_c_layer = fx_out(vec4(fx_lin(shadowColor.rgb),
                                     clamp(q_contact * contactAmount / 100.0, 0.0, 1.0)));
        q_out = fx_composite(q_out, q_c_layer, 0.0);
    }
    if (extrudeAmount > 0.5) {
        float q_ext = 0.0;
        for (int q_i = 1; q_i < 9; ++q_i) {
            vec2 q_euv = uv + fx_uv(fx_dir(lightAngle) * extrudeAmount * float(q_i) / 8.0);
            q_ext = max(q_ext, fx_src(q_euv).a * (1.0 - float(q_i) / 10.0));
        }
        vec4 q_ext_layer = fx_out(vec4(fx_lin(shadowColor2.rgb) * 0.7,
                                       clamp(q_ext * 0.85, 0.0, 1.0)));
        q_out = fx_composite(q_out, q_ext_layer, 0.0);
    }
    int q_view = int(floor(viewMode + 0.5));
    if (q_view == 1) q_out = q_shadow_layer;
    if (q_view == 2) q_out = fx_out(vec4(vec3(q_shadow), 1.0));
    q_out = mix(q_src, q_out, clamp(mixAmount / 100.0, 0.0, 1.0));
    return px_finish(q_out, uv);
}
"""


def shadow_studio():
    params = [
        E("lightType", "Light Type", ["Directional", "Point"], 0),
        A("lightAngle", "Light Angle", -45),
        P("lightPosition", "Light Position", [0.25, 0.2]),
        F("lightRadius", "Light Radius / Softness (px)", 18, 0, 200),
        F("lightHeight", "Light Height (%)", 60, 0, 200),
        F("shadowLength", "Shadow Length (px)", 320, 0, 2000),
        F("shadowDistance", "Shadow Distance (px)", 0, 0, 800),
        F("softness", "Softness (px)", 22, 0, 200),
        F("softnessGrow", "Softness Grow (%)", 45, 0, 200),
        F("falloffPower", "Falloff Power", 1.3, 0.1, 5),
        F("fadeAmount", "Fade With Distance (%)", 35, 0, 100),
        B("inverseShadow", "Inverse Shadow"),
        B("innerShadow", "Inner Shadow"),
        F("shadowOpacity", "Opacity (%)", 72, 0, 100),
        E("colorMode", "Colour Mode", ["Solid", "Gradient"], 1),
        C("shadowColor", "Shadow Colour", "#141824"),
        C("shadowColor2", "Gradient Colour 2", "#4A5A8A"),
        F("gradientOffset", "Gradient Offset (%)", 0, -100, 100),
        F("gradientEasing", "Gradient Easing", 1.0, 0.1, 4),
        F("fillInfluence", "Fill Influence (%)", 25, 0, 100),
        F("textureAmount", "Texture Amount (%)", 0, 0, 100),
        F("textureScale", "Texture Scale (px)", 60, 4, 600),
        I("textureSeed", "Texture Seed", 8, 0, 999),
        F("heightAmount", "Occluder Height (%)", 55, 0, 100),
        I("raySteps", "Ray Steps (quality)", 36, 8, 48),
        F("bevelAmount", "Bevel Amount (%)", 30, 0, 100),
        C("bevelColor", "Bevel Colour", "#FFF3D6"),
        F("aoAmount", "Ambient Occlusion (%)", 25, 0, 100),
        F("sssAmount", "Subsurface Scattering (%)", 0, 0, 100),
        C("sssColor", "SSS Colour", "#FF9A6B"),
        F("glossyAmount", "Glossy Reflection (%)", 0, 0, 100),
        F("glossyDistance", "Glossy Distance (px)", 40, 0, 400),
        F("lightAmount", "Cast Light Amount (%)", 0, 0, 100),
        C("lightColor", "Light Colour", "#FFE9C9"),
        F("alphaBias", "Alpha Bias (%)", 0, -50, 50),
        F("matteGamma", "Matte Gamma", 1.0, 0.2, 3),
        E("viewMode", "View", ["Final", "Shadow Only", "Shadow Matte"], 0),
        F("mixAmount", "Mix With Original (%)", 100, 0, 100),
        F("contactAmount", "Contact Shadow (%)", 35, 0, 100),
        F("extrudeAmount", "Built-in Extrusion (px)", 0, 0, 300),
    ]
    looks = [
        ("Soft Drop Shadow", {"shadowLength": 90, "softness": 34, "shadowOpacity": 55, "colorMode": 0}),
        ("Long Shadow", {"shadowLength": 700, "lightAngle": -60, "softness": 12, "raySteps": 48}),
        ("Point Light Radial", {"lightType": 1, "lightPosition": [0.5, 0.18], "shadowLength": 520}),
        ("Inner Pressed", {"innerShadow": True, "shadowLength": 160, "softness": 26, "bevelAmount": 55}),
        ("Inverse Glow Shadow", {"inverseShadow": True, "shadowColor": "#0B2B4D", "lightAmount": 45}),
        ("Smoky Mist", {"textureAmount": 65, "textureScale": 90, "softness": 70, "shadowOpacity": 50}),
        ("Utility Bevel", {"bevelAmount": 85, "shadowLength": 40, "softness": 10, "aoAmount": 45}),
        ("Spotlight", {"lightType": 1, "lightAmount": 70, "shadowLength": 420, "lightRadius": 40}),
        ("Colourful GI", {"fillInfluence": 85, "colorMode": 1, "shadowLength": 380}),
        ("Glossy Floor", {"glossyAmount": 70, "glossyDistance": 70, "shadowLength": 200}),
        ("SSS Wax", {"sssAmount": 80, "innerShadow": True, "shadowLength": 180}),
        ("Hard Graphic", {"softness": 2, "lightRadius": 2, "shadowOpacity": 90, "colorMode": 0,
                          "shadowLength": 260}),
        ("Shadow Matte", {"viewMode": 2, "shadowLength": 380}),
    ]
    passes = [(SS_FIELD, "ssField", 0.5, {}),
              (SS_SHADOW, "ssRaw", 0.5, {}),
              (ss_blur("ssRaw", 0), "ssB1", 0.5, {"ssRaw": "ssRaw"}),
              (ss_blur("ssB1", 1), "ssSoft", 0.5, {"ssB1": "ssB1"}),
              (SS_MAIN, None, None, {"ssField": "ssField", "ssSoft": "ssSoft"})]
    write_plugin("shadow-studio", "Shadow Studio 3", "Plugin Everything Light",
                 "Raytraced-style shadows and light from the alpha channel: directional and point "
                 "lights, inner/inverse shadows, gradients, texture, bevel, GI, AO and SSS.",
                 params, looks, passes, 800)


# ===================== bounds (jump-flood min/max) ========================
BBOX_INIT = r"""
vec4 aurea_main(vec2 uv) {
    float q_a = fx_src(uv).a;
    if (textLayer_connected) q_a = max(q_a, textureLod(textLayer, uv, 0.0).a);
    float q_on = step(alphaThreshold / 100.0, q_a);
    return mix(vec4(1.0, 0.0, 1.0, 0.0), vec4(uv.x, uv.x, uv.y, uv.y), q_on);
}
"""


def bbox_step(inp, frac):
    return r"""
vec4 aurea_main(vec2 uv) {
    ivec2 q_res = textureSize(%s, 0);
    ivec2 q_c = ivec2(uv * vec2(q_res));
    ivec2 q_off = max(ivec2(vec2(q_res) * %.5f), ivec2(1));
    vec4 q_best = texelFetch(%s, clamp(q_c, ivec2(0), q_res - 1), 0);
    for (int q_y = -1; q_y <= 1; ++q_y) {
        for (int q_x = -1; q_x <= 1; ++q_x) {
            ivec2 q_p = clamp(q_c + ivec2(q_x, q_y) * q_off, ivec2(0), q_res - 1);
            vec4 q_n = texelFetch(%s, q_p, 0);
            q_best = vec4(min(q_best.r, q_n.r), max(q_best.g, q_n.g),
                          min(q_best.b, q_n.b), max(q_best.a, q_n.a));
        }
    }
    return q_best;
}
""" % (inp, frac, inp, inp)


def bbox_passes(prefix):
    passes = [(BBOX_INIT, prefix + "0", 0.25, {})]
    prev = prefix + "0"
    for i, frac in enumerate([0.5, 0.25, 0.125, 0.0625]):
        tgt = "%s%d" % (prefix, i + 1)
        passes.append((bbox_step(prev, frac), tgt, 0.25, {prev: prev}))
        prev = tgt
    return passes, prev


# =============================== TextBox 2 ================================
TB_MAIN = r"""
float tb_sd_round_box(vec2 q_p, vec2 q_half, vec4 q_radii) {
    float q_r = q_p.x > 0.0 ? (q_p.y > 0.0 ? q_radii.z : q_radii.y)
                            : (q_p.y > 0.0 ? q_radii.w : q_radii.x);
    vec2 q_d = abs(q_p) - q_half + q_r;
    return length(max(q_d, vec2(0.0))) + min(max(q_d.x, q_d.y), 0.0) - q_r;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_src(uv);
    vec4 q_bb = textureLod(tbBounds, vec2(0.5), 0.0);
    vec2 q_min = fx_px(q_bb.rb);
    vec2 q_max = fx_px(q_bb.ga);
    if (q_max.x <= q_min.x || q_max.y <= q_min.y) {
        q_min = aurea.region.zw * 0.25;
        q_max = aurea.region.zw * 0.75;
    }
    // Expansion per edge (negative crops inward), lock asc/desc height.
    q_min -= vec2(expandLeft, expandTop);
    q_max += vec2(expandRight, expandBottom);
    if (lockHeight > 0.5) {
        float q_cy = (q_min.y + q_max.y) * 0.5;
        q_min.y = q_cy - fixedHeight * 0.5;
        q_max.y = q_cy + fixedHeight * 0.5;
    }
    q_min.x = min(q_min.x, q_max.x - 40.0);
    vec2 q_center = (q_min + q_max) * 0.5 + vec2(boxOffsetX, boxOffsetY);
    vec2 q_half = max((q_max - q_min) * 0.5, vec2(2.0));
    int q_shape = int(floor(shapeMode + 0.5));
    if (q_shape == 1) q_half = vec2(max(q_half.x, q_half.y));            // square
    if (q_shape == 2) q_half = vec2(length(q_half));                     // circle
    q_half *= boxScale / 100.0;
    vec2 q_p = fx_px(uv) - q_center;
    q_p = fx_rot(q_p, -boxRotation);
    q_p.x -= boxSkew * q_p.y / 100.0;
    float q_max_r = min(q_half.x, q_half.y);
    vec4 q_radii = vec4(roundness, roundness, roundness, roundness) / 100.0 * q_max_r;
    float q_sd;
    if (q_shape == 2) {
        q_sd = length(q_p) - q_half.x;
    } else if (q_shape == 3) {
        // Polygon: fold angle into sectors.
        float q_sides = max(polygonSides, 3.0);
        float q_ang = atan(q_p.y, q_p.x);
        float q_sector = 6.2831853 / q_sides;
        float q_fold = mod(q_ang, q_sector) - q_sector * 0.5;
        float q_rad = length(q_p) * cos(q_fold) / max(cos(q_sector * 0.5), 0.2);
        q_sd = q_rad - max(q_half.x, q_half.y);
    } else if (q_shape == 4) {
        // Underline bar beneath the text bounds.
        vec2 q_bar_c = vec2(q_p.x, q_p.y - q_half.y - 14.0);
        q_sd = tb_sd_round_box(q_bar_c, vec2(q_half.x, max(underlineHeight, 1.0) * 0.5),
                               vec4(underlineHeight * 0.5));
    } else if (q_shape == 5) {
        // Speech bubble: rounded box + tail triangle (approx by a rotated box).
        float q_box = tb_sd_round_box(q_p, q_half, q_radii);
        vec2 q_tail_p = fx_rot(q_p - vec2(-q_half.x * 0.4, q_half.y + tailLength * 0.4), 0.7853981);
        float q_tail = tb_sd_round_box(q_tail_p, vec2(tailLength * 0.45), vec4(2.0));
        q_sd = min(q_box, q_tail);
    } else {
        q_sd = tb_sd_round_box(q_p, q_half, q_radii);
    }
    if (roughness > 0.01) {
        q_sd += (fx_fbm(fx_px(uv) / 36.0 + 4.0, 3) - 0.5) * roughness;
    }
    float q_aa = max(edgeSoftness, 0.75);
    float q_fill_a = smoothstep(q_aa, -q_aa, q_sd);
    // Reveal / trim of the box outline.
    float q_ang_norm = atan(q_p.y, q_p.x) / 6.2831853 + 0.5;
    float q_reveal = 1.0;
    int q_rm = int(floor(revealMode + 0.5));
    if (q_rm == 1) q_reveal = step(q_ang_norm, revealAmount / 100.0);
    if (q_rm == 2) q_reveal = smoothstep(revealAmount / 100.0 * 1.2,
                                         revealAmount / 100.0 * 1.2 - 0.25,
                                         clamp((q_p.x / max(q_half.x, 1.0)) * 0.5 + 0.5, 0.0, 1.0));
    if (q_rm == 3) q_reveal = clamp(revealAmount / 100.0, 0.0, 1.0);
    q_fill_a *= q_reveal;
    // Fill colour / gradient.
    vec3 q_fill = fx_lin(fillColor.rgb);
    if (gradientOn > 0.5) {
        float q_g;
        int q_gm = int(floor(gradientMode + 0.5));
        if (q_gm == 1) {
            q_g = clamp(length(q_p) / max(length(q_half), 1.0), 0.0, 1.0);
        } else {
            vec2 q_gdir = fx_dir(gradientAngle);
            q_g = clamp(dot(q_p, q_gdir) / max(2.0 * length(q_half), 1.0) + 0.5, 0.0, 1.0);
        }
        q_fill = mix(q_fill, fx_lin(fillColor2.rgb), q_g);
    }
    float q_fill_op = (fillOpacity / 100.0) * q_fill_a;
    vec4 q_box = fx_out(vec4(q_fill, clamp(q_fill_op, 0.0, 1.0)));
    // Border with dashes and trim.
    if (borderOn > 0.5 && borderWidth > 0.05) {
        float q_bdist = abs(q_sd);
        float q_border_a = smoothstep(borderWidth * 0.5 + q_aa, borderWidth * 0.5 - q_aa, q_bdist);
        if (borderDashOn > 0.5) {
            float q_per = max(dashLength + dashGap, 1.0);
            float q_dp = fract((q_ang_norm * 6.2831853 * max(length(q_half), 1.0) + dashOffset) / q_per);
            float q_duty = dashLength / q_per;
            float q_cap_soft = 0.10;
            q_border_a *= smoothstep(q_duty + q_cap_soft, q_duty - q_cap_soft, q_dp);
        }
        if (borderTrimOn > 0.5) {
            float q_tp = fract(q_ang_norm + borderTrimOffset / 100.0);
            q_border_a *= step(borderTrimStart / 100.0, q_tp) *
                          step(q_tp, borderTrimEnd / 100.0);
        }
        vec4 q_border = fx_out(vec4(fx_lin(borderColor.rgb),
                                    clamp(q_border_a * (borderOpacity / 100.0) * q_reveal, 0.0, 1.0)));
        q_box = fx_composite(q_border, q_box, 0.0);
    }
    // Box shadow.
    vec4 q_out = q_box;
    if (shadowOn > 0.5 && shadowOpacity > 0.01) {
        vec2 q_sh_off = fx_dir(shadowAngle) * shadowDistance;
        vec2 q_sp = q_p - q_sh_off;
        float q_ssd = tb_sd_round_box(q_sp, q_half, q_radii);
        float q_sh_a = smoothstep(shadowSoftness, -shadowSoftness, q_ssd) *
                       (shadowOpacity / 100.0) * q_reveal;
        vec4 q_shadow = fx_out(vec4(fx_lin(shadowColor.rgb), clamp(q_sh_a, 0.0, 1.0)));
        q_out = fx_composite(q_box, q_shadow, 0.0);
    }
    // Matting / composite with the text.
    vec4 q_text = q_src;
    if (textColorOn > 0.5) {
        q_text = fx_out(vec4(mix(fx_straight(q_src).rgb, fx_lin(textColor.rgb),
                                 1.0), q_src.a));
    }
    int q_comp = int(floor(compositeMode + 0.5));
    if (q_comp == 0) q_out = fx_composite(q_text, q_out, 0.0);          // box behind text
    else if (q_comp == 1) q_out = fx_composite(q_out, q_text, 0.0);     // box over text
    else if (q_comp == 2) {                                             // knockout
        q_out = q_box;
        q_out.a *= 1.0 - q_src.a;
        q_out.rgb *= 1.0 - q_src.a;
        q_out = fx_composite(q_text, q_out, 0.0);
    } else if (q_comp == 3) {                                           // box only
        q_out = q_box;
    }
    return px_finish(q_out, uv);
}
"""


def text_box():
    params = [
        E("shapeMode", "Shape", ["Auto (Rounded Rect)", "Square", "Circle", "Polygon",
                                 "Underline", "Speech Bubble"], 0),
        F("expandLeft", "Expansion Left (px)", 36, -200, 600),
        F("expandRight", "Expansion Right (px)", 36, -200, 600),
        F("expandTop", "Expansion Top (px)", 20, -200, 600),
        F("expandBottom", "Expansion Bottom (px)", 20, -200, 600),
        B("lockHeight", "Lock Ascenders/Descenders"),
        F("fixedHeight", "Fixed Height (px)", 120, 10, 1200),
        F("boxOffsetX", "Box Offset X (px)", 0, -800, 800),
        F("boxOffsetY", "Box Offset Y (px)", 0, -800, 800),
        F("boxScale", "Box Scale (%)", 100, 10, 400),
        A("boxRotation", "Box Rotation"),
        F("boxSkew", "Box Skew (%)", 0, -100, 100),
        F("roundness", "Round Corners (%)", 28, 0, 100),
        F("polygonSides", "Polygon Sides", 6, 3, 12),
        F("underlineHeight", "Underline Height (px)", 10, 1, 120),
        F("tailLength", "Bubble Tail Length (px)", 42, 0, 300),
        F("roughness", "Roughness (px)", 0, 0, 40),
        F("edgeSoftness", "Edge Softness (px)", 1.2, 0.2, 20),
        C("fillColor", "Fill Color", "#FFD23C"),
        F("fillOpacity", "Fill Opacity (%)", 100, 0, 100),
        B("gradientOn", "Gradient Fill"),
        E("gradientMode", "Gradient Mode", ["Linear", "Radial"], 0),
        C("fillColor2", "Fill Color 2", "#FF7A3C"),
        A("gradientAngle", "Gradient Angle", 90),
        B("borderOn", "Border"),
        F("borderWidth", "Border Width (px)", 5, 0, 80),
        C("borderColor", "Border Color", "#14141C"),
        F("borderOpacity", "Border Opacity (%)", 100, 0, 100),
        B("borderTrimOn", "Border Trim Paths"),
        F("borderTrimStart", "Border Trim Start (%)", 0, 0, 100),
        F("borderTrimEnd", "Border Trim End (%)", 100, 0, 100),
        F("borderTrimOffset", "Border Trim Offset (%)", 0, -100, 100),
        B("borderDashOn", "Border Dashes"),
        F("dashLength", "Dash Length (px)", 26, 1, 300),
        F("dashGap", "Dash Gap (px)", 16, 1, 300),
        F("dashOffset", "Dash Offset (px)", 0, -600, 600),
        B("shadowOn", "Shadow", True),
        C("shadowColor", "Shadow Color", "#101018"),
        F("shadowOpacity", "Shadow Opacity (%)", 42, 0, 100),
        F("shadowDistance", "Shadow Distance (px)", 14, 0, 400),
        A("shadowAngle", "Shadow Angle", 135),
        F("shadowSoftness", "Shadow Softness (px)", 12, 0.5, 120),
        E("revealMode", "Reveal Mode", ["Off", "Trim Around", "Wipe", "Fade"], 0),
        F("revealAmount", "Reveal Amount (%)", 100, 0, 100),
        E("compositeMode", "Composite", ["Behind Text", "Over Text", "Knockout", "Box Only"], 0),
        B("textColorOn", "Text Color Override"),
        C("textColor", "Text Color", "#14141C"),
        F("alphaThreshold", "Alpha Threshold (%)", 12, 0, 95),
        L("textLayer", "Text Layer (bounds)"),
    ]
    looks = [
        ("Lower Third", {"fillColor": "#14141C", "textColorOn": True, "textColor": "#FFFFFF",
                         "roundness": 12, "expandLeft": 48, "expandRight": 48}),
        ("Caption Pill", {"roundness": 100, "fillColor": "#000000", "fillOpacity": 72,
                          "textColorOn": True, "textColor": "#FFFFFF"}),
        ("Speech Bubble", {"shapeMode": 5, "fillColor": "#FFFFFF", "borderOn": True,
                           "borderWidth": 4, "roundness": 35}),
        ("Underline Accent", {"shapeMode": 4, "fillColor": "#FF5C8A", "underlineHeight": 12}),
        ("Gradient Banner", {"gradientOn": True, "fillColor": "#7A3CFF", "fillColor2": "#3CA9FF",
                             "textColorOn": True, "textColor": "#FFFFFF", "roundness": 18}),
        ("Polygon Badge", {"shapeMode": 3, "polygonSides": 6, "fillColor": "#FFD23C",
                           "expandLeft": 70, "expandRight": 70, "expandTop": 55, "expandBottom": 55}),
        ("Circle Stamp", {"shapeMode": 2, "fillColor": "#E63C3C", "textColorOn": True,
                          "textColor": "#FFFFFF", "boxRotation": -8}),
        ("Dashed Border", {"fillOpacity": 0, "borderOn": True, "borderDashOn": True,
                           "borderWidth": 6, "borderColor": "#3C6BFF"}),
        ("Trim Reveal", {"revealMode": 1, "revealAmount": 55, "borderOn": True, "borderTrimOn": True,
                         "borderTrimEnd": 55}),
        ("Knockout Type", {"compositeMode": 2, "fillColor": "#FF7A3C", "roundness": 8}),
        ("Rough Marker", {"roughness": 9, "fillColor": "#FFF3A8", "roundness": 6, "boxRotation": -2}),
        ("Isometric Tilt", {"boxSkew": 22, "boxRotation": -6, "shadowDistance": 30}),
        ("Minimal Outline", {"fillOpacity": 8, "borderOn": True, "borderWidth": 3,
                             "borderColor": "#FFFFFF", "shadowOn": False}),
    ]
    passes, bounds = bbox_passes("tbB")
    passes.append((TB_MAIN, None, None, {"tbBounds": bounds}))
    write_plugin("text-box", "TextBox 2", "Plugin Everything Text",
                 "Draws a perfectly sized customisable shape behind your text that updates with "
                 "the text bounds: expansion, corners, gradients, borders, trim and matting.",
                 params, looks, passes, 420)


# =============================== TextDelay ================================
TD_BLUR = r"""
vec4 aurea_main(vec2 uv) {
    if (blurAmount < 0.5) return fx_src(uv);
    return fx_blur_src(uv, blurAmount, 32);
}
"""
TD_MAIN = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_bb = textureLod(tdBounds, vec2(0.5), 0.0);
    vec2 q_min = fx_px(q_bb.rb);
    vec2 q_max = fx_px(q_bb.ga);
    if (q_max.x <= q_min.x) { q_min = aurea.region.zw * 0.2; q_max = aurea.region.zw * 0.8; }
    vec2 q_px = fx_px(uv);
    // Unit index by character / word / line grid inside the text bounds.
    int q_by = int(floor(delayBy + 0.5));
    vec2 q_unit_size = vec2(max(charWidth, 6.0), max(lineHeight, 8.0));
    if (q_by == 1) q_unit_size.x = max(wordWidth, 12.0);
    if (q_by == 2) q_unit_size.x = max(q_max.x - q_min.x, 12.0);
    vec2 q_cell = floor((q_px - q_min) / q_unit_size);
    float q_cols = max(floor((q_max.x - q_min.x) / q_unit_size.x), 1.0);
    float q_rows = max(floor((q_max.y - q_min.y) / q_unit_size.y), 1.0);
    float q_index = q_cell.y * q_cols + q_cell.x;
    float q_total = max(q_cols * q_rows, 1.0);
    float q_norm = clamp(q_index / q_total, 0.0, 1.0);
    // Order modifiers.
    int q_order = int(floor(orderMode + 0.5));
    float q_rank = q_norm;
    if (q_order == 1) q_rank = 1.0 - q_norm;
    if (q_order == 2) q_rank = fx_hash(q_cell + float(orderSeed) * 5.31);
    if (q_order == 3) q_rank = abs(q_norm - 0.5) * 2.0;          // inside out
    if (q_order == 4) q_rank = 1.0 - abs(q_norm - 0.5) * 2.0;    // outside in
    if (q_order == 5) q_rank = fract(q_norm * max(incrementSteps, 1.0));
    // Range selector: only units inside the range receive delay.
    float q_in_range = step(rangeStart / 100.0, q_norm) * step(q_norm, rangeEnd / 100.0);
    float q_delay = q_rank * (delayAmount / 100.0) * q_in_range;
    q_delay += (fx_hash(q_cell + 91.7) - 0.5) * (randomDelay / 100.0) * q_in_range;
    float q_prog = clamp(progress / 100.0, 0.0, 1.0);
    if (autoPlay > 0.5) {
        float q_ph = fract(aurea.time.x / max(autoDuration, 0.1));
        q_prog = loopMode > 0.5 ? (q_ph < 0.5 ? q_ph * 2.0 : 2.0 - q_ph * 2.0) : q_ph;
    }
    float q_local = clamp((q_prog - q_delay) / max(unitDuration / 100.0, 0.01), 0.0, 1.0);
    float q_e = px_ease(q_local, easingMode);
    float q_inv = 1.0 - q_e;  // 1 = start state, 0 = settled
    // Per-unit transform (inverse sampled around the unit anchor).
    vec2 q_unit_center = q_min + (q_cell + vec2(anchorX / 100.0, anchorY / 100.0)) * q_unit_size;
    vec2 q_rel = q_px - q_unit_center;
    vec2 q_off = vec2(positionX, positionY) * q_inv;
    float q_sc = mix(1.0, max(scaleAmount / 100.0, 0.02), q_inv);
    float q_scx = mix(1.0, max(scaleX / 100.0, 0.02), q_inv);
    float q_scy = mix(1.0, max(scaleY / 100.0, 0.02), q_inv);
    q_rel = fx_rot(q_rel, -radians(rotationAmount) * q_inv);
    q_rel.x -= skewAmount * q_rel.y / 100.0 * q_inv;
    q_rel /= vec2(q_sc * q_scx, q_sc * q_scy);
    q_rel.x -= trackingAmount * q_inv * (q_cell.x - q_cols * 0.5) * 0.12;
    vec2 q_suv = fx_uv(q_unit_center + q_rel - q_off);
    vec4 q_sharp = fx_src(q_suv);
    vec4 q_soft = textureLod(tdBlur, q_suv, 0.0);
    float q_blur_mix = clamp(q_inv * (blurAmount / 24.0), 0.0, 1.0);
    vec4 q_out = mix(q_sharp, q_soft, q_blur_mix);
    float q_op = mix(1.0, clamp(opacityAmount / 100.0, 0.0, 1.0), q_inv);
    q_out *= q_op;
    if (colorAmount > 0.01 || abs(hueShift) > 0.01) {
        vec3 q_rgb = fx_straight(q_out).rgb;
        q_rgb = mix(q_rgb, fx_lin(tintColor.rgb), clamp(colorAmount / 100.0, 0.0, 1.0) * q_inv);
        q_rgb = px_hue(q_rgb, radians(hueShift) * q_inv);
        q_out = fx_out(vec4(q_rgb, q_out.a));
    }
    // Motion blur along the unit's travel.
    if (motionBlurOn > 0.5 && mbSamples > 1.5) {
        vec4 q_acc = q_out;
        int q_n = int(clamp(mbSamples, 2.0, 8.0));
        for (int q_i = 1; q_i < 8; ++q_i) {
            if (q_i >= q_n) break;
            float q_f = float(q_i) / float(q_n) - 0.5;
            vec2 q_muv = q_suv + fx_uv(vec2(positionX, positionY) * q_f *
                                       (shutterAngle / 360.0) * 0.35);
            q_acc = mix(q_acc, fx_src(q_muv) * q_op, 0.4);
        }
        q_out = q_acc;
    }
    if (viewUnits > 0.5) {
        vec3 q_dbg = fx_hsv2rgb(vec3(fract(q_rank), 0.75, 0.9));
        q_out = fx_out(vec4(mix(q_dbg, fx_straight(q_out).rgb, 0.35), max(q_out.a, 0.85)));
    }
    return px_finish(q_out, uv);
}
"""


def text_delay():
    params = [
        F("progress", "Progress (%)", 62, 0, 100),
        F("unitDuration", "Unit Duration (%)", 38, 2, 100),
        E("easingMode", "Easing", EASE_OPTS, 4),
        B("autoPlay", "Auto Play (time)"),
        F("autoDuration", "Auto Duration (sec)", 2.2, 0.2, 30),
        B("loopMode", "Loop Ping-Pong", True),
        E("delayBy", "Delay By", ["Character", "Word", "Line"], 0),
        F("delayAmount", "Delay Amount (%)", 55, -100, 200),
        E("orderMode", "Order Modifier",
          ["Forward", "Reverse", "Random", "Inside Out", "Outside In", "Increment"], 0),
        I("orderSeed", "Order Seed", 9, 0, 999),
        F("incrementSteps", "Increment Steps", 4, 1, 24),
        F("randomDelay", "Random Delay (%)", 0, 0, 100),
        F("rangeStart", "Range Start (%)", 0, 0, 100),
        F("rangeEnd", "Range End (%)", 100, 0, 100),
        F("positionX", "Position X (px)", 0, -1200, 1200),
        F("positionY", "Position Y (px)", 90, -1200, 1200),
        F("scaleAmount", "Scale (%)", 40, 0, 400),
        F("scaleX", "Scale X (%)", 100, 0, 400),
        F("scaleY", "Scale Y (%)", 100, 0, 400),
        F("rotationAmount", "Rotation (deg)", -14, -360, 360),
        F("skewAmount", "Skew (%)", 0, -100, 100),
        F("opacityAmount", "Opacity (%)", 0, 0, 100),
        F("blurAmount", "Blur (px)", 14, 0, 80),
        F("trackingAmount", "Tracking (px)", 0, -200, 400),
        F("anchorX", "Anchor X (%)", 50, 0, 100),
        F("anchorY", "Anchor Y (%)", 50, 0, 100),
        F("colorAmount", "Color Amount (%)", 0, 0, 100),
        C("tintColor", "Tint Color", "#FF7A3C"),
        F("hueShift", "Hue Shift (deg)", 0, -360, 360),
        F("charWidth", "Character Width (px)", 64, 8, 600),
        F("wordWidth", "Word Width (px)", 220, 24, 1600),
        F("lineHeight", "Line Height (px)", 110, 12, 800),
        B("motionBlurOn", "Motion Blur"),
        F("shutterAngle", "Shutter Angle (deg)", 180, 0, 720),
        I("mbSamples", "Motion Blur Samples", 4, 1, 8),
        B("viewUnits", "View Units / Order"),
        F("alphaThreshold", "Alpha Threshold (%)", 12, 0, 95),
        L("textLayer", "Text Layer (bounds)"),
    ]
    looks = [
        ("Cascade Rise", {"progress": 55, "positionY": 130, "delayAmount": 65}),
        ("Word By Word", {"delayBy": 1, "progress": 60, "positionY": 70, "scaleAmount": 70}),
        ("Line Reveal", {"delayBy": 2, "progress": 58, "positionX": -160, "positionY": 0}),
        ("Inside Out Pop", {"orderMode": 3, "scaleAmount": 0, "positionY": 0, "progress": 60}),
        ("Outside In", {"orderMode": 4, "rotationAmount": 35, "progress": 58}),
        ("Random Scatter", {"orderMode": 2, "randomDelay": 35, "positionY": 110, "progress": 62}),
        ("Reverse Cascade", {"orderMode": 1, "positionY": -110, "progress": 55}),
        ("Blur Focus In", {"blurAmount": 42, "positionY": 0, "scaleAmount": 115, "opacityAmount": 35,
                           "progress": 60}),
        ("Hue Wave", {"hueShift": 160, "colorAmount": 45, "progress": 58, "positionY": 40}),
        ("Tracking Expand", {"trackingAmount": 160, "positionY": 0, "scaleAmount": 100,
                             "opacityAmount": 20, "progress": 60}),
        ("Skew Slide", {"skewAmount": 38, "positionX": -220, "positionY": 0, "progress": 57}),
        ("Auto Loop Type", {"autoPlay": True, "autoDuration": 2.6, "positionY": 100}),
        ("Order Debug", {"viewUnits": True, "progress": 100}),
    ]
    passes, bounds = bbox_passes("tdB")
    passes.append((TD_BLUR, "tdBlur", 0.5, {}))
    passes.append((TD_MAIN, None, None, {"tdBounds": bounds, "tdBlur": "tdBlur"}))
    write_plugin("text-delay", "TextDelay", "Plugin Everything Text",
                 "Delays text animation by character, word or line while keeping the easing, "
                 "with order modifiers, range selector and per-unit transform, opacity, hue and blur.",
                 params, looks, passes, 460)


if __name__ == "__main__":
    autofill()
    cartoon_moblur()
    chromatic()
    deep_glow("deep-glow", "Deep Glow", False)
    deep_glow("deep-glow-2", "Deep Glow 2", True)
    discotext()
    displacer()
    extrude()
    shadow_studio()
    text_box()
    text_delay()
