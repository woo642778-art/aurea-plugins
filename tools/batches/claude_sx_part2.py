#!/usr/bin/env python3
"""Rebuild Sapphire Lighting (LensFlare/LightLeak/SpotLight/Zap) + Render
generators (Caustics/Clouds/Gradient/Grid/TexturePlasma/TextureSpots).
Research: docs/research/claude_sx_part2.md. Own maths throughout."""
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from claude_sx_common import F, I, B, E, C, P, A, L, finishing, write_plugin, SRC

# ---------------------------------------------------------------- GLSL bits
ASP = r"""
float q_asp() { return aurea.region.z / max(aurea.region.w, 1.0); }
vec2 q_p(vec2 q_uv) { return vec2((q_uv.x - 0.5) * q_asp(), q_uv.y - 0.5); }
vec2 q_pt(vec2 q_v) { return vec2((q_v.x - 0.5) * q_asp(), q_v.y - 0.5); }
vec3 q_huesat(vec3 q_c, float q_hue, float q_sat) {
    vec3 q_hsv = fx_rgb2hsv(max(q_c, vec3(0.0)));
    q_hsv.x = fract(q_hsv.x + q_hue);
    q_hsv.y = clamp(q_hsv.y * q_sat, 0.0, 1.0);
    return fx_hsv2rgb(q_hsv);
}
float q_soft01(float q_x) { q_x = clamp(q_x, 0.0, 1.0); return q_x * q_x * (3.0 - 2.0 * q_x); }
"""

MASK = r"""
float q_mask_fac(vec2 q_uv) {
    if (!maskLayer_connected) return 1.0;
    vec2 q_o = fx_uv(vec2(maskBlur * 60.0));
    vec4 q_m = textureLod(maskLayer, aurea_layer_uv(q_uv), 0.0) * 0.4
        + textureLod(maskLayer, aurea_layer_uv(q_uv + vec2(q_o.x, 0.0)), 0.0) * 0.15
        + textureLod(maskLayer, aurea_layer_uv(q_uv - vec2(q_o.x, 0.0)), 0.0) * 0.15
        + textureLod(maskLayer, aurea_layer_uv(q_uv + vec2(0.0, q_o.y)), 0.0) * 0.15
        + textureLod(maskLayer, aurea_layer_uv(q_uv - vec2(0.0, q_o.y)), 0.0) * 0.15;
    vec4 q_s = fx_straight(q_m);
    float q_v = (maskUse > 0.5) ? q_s.a : sx_lum(q_s.rgb) * q_s.a;
    return (maskInvert > 0.5) ? 1.0 - clamp(q_v, 0.0, 1.0) : clamp(q_v, 0.0, 1.0);
}
"""

MATTE = r"""
float q_matte_fac(vec2 q_uv) {
    if (!matteLayer_connected) return 1.0;
    vec2 q_o = fx_uv(vec2(blurMatte * 60.0));
    vec4 q_m = textureLod(matteLayer, aurea_layer_uv(q_uv), 0.0) * 0.4
        + textureLod(matteLayer, aurea_layer_uv(q_uv + vec2(q_o.x, 0.0)), 0.0) * 0.15
        + textureLod(matteLayer, aurea_layer_uv(q_uv - vec2(q_o.x, 0.0)), 0.0) * 0.15
        + textureLod(matteLayer, aurea_layer_uv(q_uv + vec2(0.0, q_o.y)), 0.0) * 0.15
        + textureLod(matteLayer, aurea_layer_uv(q_uv - vec2(0.0, q_o.y)), 0.0) * 0.15;
    vec4 q_s = fx_straight(q_m);
    float q_v = (matteUse > 0.5) ? q_s.a : sx_lum(q_s.rgb) * q_s.a;
    return (invertMatte > 0.5) ? 1.0 - clamp(q_v, 0.0, 1.0) : clamp(q_v, 0.0, 1.0);
}
"""

# Sapphire generator Combine: 0 Only, 1 Mult, 2 Add, 3 Screen, 4 Difference, 5 Overlay
COMBINE = r"""
vec3 q_combine(vec3 q_bg, vec3 q_gen, float q_mode) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 1) return q_bg * q_gen;
    if (q_m == 2) return q_bg + q_gen;
    if (q_m == 3) return q_bg + q_gen - q_bg * q_gen;
    if (q_m == 4) return abs(q_bg - q_gen);
    if (q_m == 5) return fx_blend(q_bg, q_gen, 4.0);
    return q_gen;
}
float q_bg_alpha(float q_a) { return (inOpacity < 0.5) ? 1.0 : q_a; }
float q_out_alpha(float q_a) { return (outOpacity < 0.5) ? 1.0 : q_a; }
"""


def ramp_glsl(lo, hi, has_pos=False):
    """5-stop ramp: lo -> mid1/2/3 (optional) -> hi. t in 0..1."""
    if has_pos:
        pos = "vec3 q_pos = vec3(midPos1, midPos2, midPos3);"
    else:
        pos = "vec3 q_pos = vec3(0.25, 0.5, 0.75);"
    return r"""
vec3 q_ramp(float q_t) {
    %s
    vec3 q_cols[5];
    q_cols[0] = %s.rgb; q_cols[1] = midColor1.rgb; q_cols[2] = midColor2.rgb;
    q_cols[3] = midColor3.rgb; q_cols[4] = %s.rgb;
    float q_stops[5];
    q_stops[0] = 0.0; q_stops[1] = q_pos.x; q_stops[2] = q_pos.y;
    q_stops[3] = q_pos.z; q_stops[4] = 1.0;
    bool q_en[5];
    q_en[0] = true; q_en[1] = midEn1 > 0.5; q_en[2] = midEn2 > 0.5;
    q_en[3] = midEn3 > 0.5; q_en[4] = true;
    vec3 q_out = q_cols[4];
    float q_prev_t = 0.0; vec3 q_prev_c = q_cols[0];
    for (int q_i = 1; q_i < 5; ++q_i) {
        if (!q_en[q_i]) continue;
        if (q_t <= q_stops[q_i]) {
            float q_f = (q_t - q_prev_t) / max(q_stops[q_i] - q_prev_t, 1e-5);
            return mix(q_prev_c, q_cols[q_i], clamp(q_f, 0.0, 1.0));
        }
        q_prev_t = q_stops[q_i]; q_prev_c = q_cols[q_i];
    }
    return q_out;
}
""" % (pos, lo, hi)


def mid_params(colors=("#B2B2B2", "#808080", "#333333"), pos=False):
    out = []
    for n in (1, 2, 3):
        out.append(B(f"midEn{n}", f"Mid Color{n} Enable", False))
        out.append(C(f"midColor{n}", f"Mid Color{n}", colors[n - 1]))
        if pos:
            out.append(F(f"midPos{n}", f"Mid Color{n} Position", 0.25 * n, 0.0, 1.0))
    return out


def mask_params():
    return [L("maskLayer", "Mask"), E("maskUse", "Mask Use", ["Luma", "Alpha"], 0),
            F("maskBlur", "Blur Mask", 0.05, 0.0, 2.0), B("maskInvert", "Invert Mask", False)]


def opacity_params():
    return [E("inOpacity", "Input Opacity", ["All Opaque", "Normal", "As Premult"], 1),
            E("outOpacity", "Output Opacity", ["All Opaque", "Copy From Input"], 1)]


COMBINE_OPTS = ["Texture Only", "Mult", "Add", "Screen", "Difference", "Overlay"]

# finishing() params are consumed inside sx_finish() (SX_COMMON); note them in
# the final pass so the unused-param check sees the dependency.
from claude_sx_common import write_plugin as _write_plugin
FIN_NOTE = ("\n// Finishing via sx_finish: finBrightness finContrast finSaturation "
            "finHue finGamma finTemp finTint finFade finGrain finGrainSize "
            "finVignette finVigSoft finBlend finOpacity\n")


def write_plugin(slug, name, group, summary, params, presets, passes, margin=64):
    passes = [dict(p) for p in passes]
    passes[-1]["glsl"] = passes[-1]["glsl"] + FIN_NOTE
    return _write_plugin(slug, name, group, summary, params, presets, passes, margin=margin)


# ================================================================ LensFlare
def lens_flare():
    params = [
        L("matteLayer", "Occlusion"),
        E("lens", "Lens", ["Classic 35mm", "Anamorphic Blue", "Star Burst", "Hex Ghosts",
                           "Warm Sun", "Rainbow Halo", "Space Glint", "Soft Glow"], 0),
        F("scaleWidths", "Scale Widths", 1.15, 0.0, 4.0),
        F("relHeights", "Rel Heights", 1.0, 0.0, 4.0),
        A("raysRotate", "Rays Rotate", 0),
        P("hotspot", "Hotspot", [0.056, 0.324]),
        P("pivot", "Pivot", [0.5, 0.5]),
        F("brightness", "Brightness", 1.0, 0.0, 8.0),
        C("flareColor", "Color", "#FFFFFF"),
        F("gamma", "Gamma", 1.0, 0.1, 5.0),
        F("saturation", "Saturation", 1.0, -2.0, 8.0),
        F("hueShift", "Hue Shift", 0.0, -2.0, 2.0),
        F("hotspotBright", "Hotspot Bright", 1.0, 0.0, 8.0),
        C("hotspotColor", "Hotspot Color", "#FFFFFF"),
        F("raysBright", "Rays Brightness", 1.0, 0.0, 8.0),
        F("raysNumScale", "Rays Num Scale", 1.0, 0.0, 4.0),
        F("raysLength", "Rays Length", 1.0, 0.0, 4.0),
        F("raysThickness", "Rays Thickness", 1.0, 0.0, 4.0),
        F("otherBright", "Other Brightness", 1.0, 0.0, 8.0),
        C("otherColor", "Other Color", "#FFFFFF"),
        F("otherWidth", "Other Width", 1.0, 0.0, 4.0),
        I("ghostCount", "Ghost Count", 8, 0, 16),
        F("ghostSpread", "Ghost Spread", 1.0, 0.0, 3.0),
        F("haloBright", "Halo Brightness", 0.6, 0.0, 4.0),
        F("haloRadius", "Halo Radius", 0.35, 0.01, 2.0),
        F("streakBright", "Streak Brightness", 0.5, 0.0, 4.0),
        F("atmoAmp", "Atmosphere Amp", 0.0, 0.0, 2.0),
        F("atmoFreq", "Atmosphere Freq", 1.0, 0.1, 20.0),
        F("atmoSeed", "Atmosphere Seed", 0.123, 0.0, 100.0),
        F("atmoSpeed", "Atmosphere Speed", 1.0, -20.0, 20.0),
        F("flickerAmp", "Flicker Amp", 0.0, 0.0, 2.0),
        F("flickerSpeed", "Flicker Speed", 1.0, 0.0, 20.0),
        F("blurFlare", "Blur Flare", 0.0, 0.0, 1.0),
        F("bgBright", "Bg Brightness", 1.0, 0.0, 4.0),
        E("combine", "Combine", ["Screen", "Add", "Flare Only"], 0),
        B("tintWhites", "Tint Bg Whites", False),
        F("affectAlpha", "Affect Alpha", 1.0, 0.0, 2.0),
        F("edgeWidth", "Edge Width", 0.3, 0.0, 2.0),
        F("edgeFalloff", "Edge Falloff", 2.0, 0.01, 10.0),
        F("edgeScaleBright", "Edge Scale Brightness", 1.5, 0.0, 10.0),
        F("occlusionSoftness", "Occlusion Softness", 0.05, 0.0, 1.0),
        E("occlusionFrom", "Occlusion From", ["None", "Luma", "Alpha"], 2),
        B("invertOcclusion", "Invert Occlusion", False),
        B("useColor", "Use Color", True),
        F("diffractionGlow", "Diffraction Glow", 0.35, 0.0, 4.0),
        F("glowWidth", "Glow Width", 0.4, 0.0, 2.0),
        C("glowColor", "Glow Color", "#FFFFFF"),
        F("glowRadius", "Glow Radius", 0.2, 0.0, 2.0),
        F("occlusionScaleBright", "Occlusion Scale Brightness", 1.0, 0.0, 10.0),
        E("performance", "Performance", ["Full Flare", "Priority Only"], 0),
        E("opacityMode", "Opacity", ["All Opaque", "Normal", "As Premult"], 1),
    ] + finishing()
    pass1 = ASP + r"""
vec4 aurea_main(vec2 q_uv) {
    vec4 q_src = fx_straight(fx_src(q_uv));
    vec3 q_bright = sx_thresh(q_src.rgb, 0.55, vec3(0.0), 0.35);
    float q_rad = (glowWidth * 0.5 + glowRadius) * min(aurea.region.z, aurea.region.w) * 0.35;
    vec4 q_blur = sx_blur_aniso(aurea_source, q_uv, vec2(max(q_rad, 1.0)), 24);
    vec3 q_glow = sx_thresh(fx_straight(q_blur).rgb, 0.35, vec3(0.0), 0.4);
    return fx_out(vec4(q_bright * 0.5 + q_glow, 1.0));
}
"""
    final = ASP + r"""
float q_hexdist(vec2 q_v, float q_r) {
    q_v = abs(q_v);
    return max(dot(q_v, vec2(0.8660254, 0.5)), q_v.y) - q_r;
}
vec4 aurea_main(vec2 q_uv) {
    vec4 q_bg = fx_straight(fx_src(q_uv));
    vec2 q_pos = q_p(q_uv);
    vec2 q_hot = q_pt(hotspot);
    vec2 q_piv = q_pt(pivot);
    vec2 q_axis = q_piv - q_hot;
    int q_lens = int(floor(lens + 0.5));
    float q_soft = 1.0 + blurFlare * 2.5;
    float q_w = max(scaleWidths, 0.001);
    float q_h = max(relHeights, 0.001);
    // occlusion sampled at the hotspot
    float q_occ = 0.0; vec3 q_occ_col = vec3(1.0);
    if (matteLayer_connected && occlusionFrom > 0.5) {
        vec2 q_o = fx_uv(vec2(occlusionSoftness * 120.0));
        vec4 q_m = textureLod(matteLayer, aurea_layer_uv(hotspot), 0.0) * 0.4
            + textureLod(matteLayer, aurea_layer_uv(hotspot + vec2(q_o.x, 0.0)), 0.0) * 0.15
            + textureLod(matteLayer, aurea_layer_uv(hotspot - vec2(q_o.x, 0.0)), 0.0) * 0.15
            + textureLod(matteLayer, aurea_layer_uv(hotspot + vec2(0.0, q_o.y)), 0.0) * 0.15
            + textureLod(matteLayer, aurea_layer_uv(hotspot - vec2(0.0, q_o.y)), 0.0) * 0.15;
        vec4 q_ms = fx_straight(q_m);
        q_occ = (occlusionFrom > 1.5) ? q_ms.a : clamp(sx_lum(q_ms.rgb) * q_ms.a, 0.0, 1.0);
        if (invertOcclusion > 0.5) q_occ = 1.0 - q_occ;
        q_occ_col = max(q_ms.rgb, vec3(0.05));
    }
    float q_occ_scale = mix(1.0, 1.0 - clamp(q_occ, 0.0, 1.0), clamp(occlusionScaleBright, 0.0, 1.0));
    // edge trigger: flare grows as hotspot nears frame edge
    float q_edge_d = min(min(hotspot.x, 1.0 - hotspot.x), min(hotspot.y, 1.0 - hotspot.y));
    float q_edge = pow(clamp(1.0 - q_edge_d / max(edgeWidth, 0.001), 0.0, 1.0), edgeFalloff);
    float q_edge_scale = mix(1.0, edgeScaleBright, q_edge * 0.35);
    float q_flick = 1.0 + flickerAmp * (0.6 * sin(aurea.time.x * flickerSpeed * 6.2831)
        + 0.4 * (fx_hash(vec2(floor(aurea.time.x * max(flickerSpeed, 0.01) * 8.0), 3.7)) - 0.5) * 2.0);
    vec3 q_flare = vec3(0.0);
    vec2 q_d = q_pos - q_hot;
    vec2 q_de = vec2(q_d.x / q_w, q_d.y / (q_w * q_h));
    float q_r = length(q_de);
    float q_ang = atan(q_d.y, q_d.x);
    // hotspot core + inner glow
    float q_core_r = (q_lens == 6) ? 0.018 : 0.035;
    float q_core = exp(-q_r * q_r / (q_core_r * q_core_r * q_soft));
    float q_inner = exp(-q_r * 9.0 / q_soft) * 0.55;
    vec3 q_hot_col = hotspotColor.rgb;
    if (q_lens == 4) q_hot_col *= vec3(1.0, 0.82, 0.58);
    if (q_lens == 1) q_hot_col *= vec3(0.55, 0.75, 1.25);
    q_flare += q_hot_col * (q_core * 2.6 + q_inner) * hotspotBright;
    // rays: angular spikes with radial falloff
    float q_ray_n = max(2.0, floor(6.0 * raysNumScale + 0.5));
    if (q_lens == 2) q_ray_n = max(4.0, floor(12.0 * raysNumScale + 0.5));
    if (q_lens == 1 || q_lens == 7) q_ray_n = 2.0;
    float q_spike = pow(abs(cos((q_ang + raysRotate) * q_ray_n * 0.5)),
                        mix(60.0, 6.0, clamp(raysThickness * 0.5, 0.0, 1.0)) / q_soft);
    float q_ray_len = 0.42 * raysLength * ((q_lens == 2) ? 1.5 : 1.0);
    float q_rays = q_spike * exp(-q_r / max(q_ray_len, 0.001)) * 1.5;
    float q_ray_gain = raysBright * ((q_lens == 7) ? 0.25 : ((q_lens == 2) ? 1.6 : 1.0));
    q_flare += q_hot_col * q_rays * q_ray_gain;
    // anamorphic horizontal streak
    float q_streak_gain = streakBright * ((q_lens == 1) ? 2.6 : ((q_lens == 6) ? 1.8 : 0.55));
    float q_streak = exp(-abs(q_d.y) / (0.006 * q_soft * q_h))
                   * exp(-abs(q_d.x) / max(0.55 * raysLength * q_w, 0.001));
    vec3 q_streak_col = (q_lens == 1) ? vec3(0.35, 0.55, 1.3) : q_hot_col;
    q_flare += q_streak_col * q_streak * q_streak_gain * 0.8;
    // halo ring around hotspot
    float q_halo_r = haloRadius * q_w;
    float q_halo = exp(-pow((q_r - q_halo_r) / max(0.035 * q_soft, 0.001), 2.0));
    vec3 q_halo_col = otherColor.rgb;
    if (q_lens == 5) q_halo_col = fx_hsv2rgb(vec3(fract(q_ang / 6.2831 + q_r * 0.7), 0.75, 1.0));
    if (q_lens == 4) q_halo_col *= vec3(1.0, 0.7, 0.45);
    q_flare += q_halo_col * q_halo * haloBright * 0.35;
    // ghost chain along hotspot->pivot axis and beyond
    int q_ghosts = int(floor(ghostCount + 0.5));
    if (performance > 0.5) q_ghosts = min(q_ghosts, 4);
    for (int q_i = 0; q_i < 16; ++q_i) {
        if (q_i >= q_ghosts) break;
        float q_fi = float(q_i);
        float q_t = (0.16 + q_fi * 0.17) * ghostSpread;
        vec2 q_gc = q_hot + q_axis * 2.0 * q_t;
        float q_gr = (0.045 + 0.11 * fx_hash(vec2(q_fi * 3.1, 7.7))) * otherWidth * q_w;
        vec2 q_gd = vec2((q_pos.x - q_gc.x) / q_w, (q_pos.y - q_gc.y) / (q_w * q_h));
        float q_gdist = length(q_gd);
        float q_shape;
        if (q_lens == 3) {
            float q_hd = q_hexdist(fx_rot(q_gd, q_fi * 0.52), q_gr);
            q_shape = exp(-pow(q_hd / max(0.012 * q_soft, 0.001), 2.0)) * 0.9
                    + smoothstep(0.0, -0.02 * q_soft, q_hd) * 0.22;
        } else if (q_i % 3 == 1) {
            q_shape = exp(-pow((q_gdist - q_gr) / max(0.014 * q_soft, 0.001), 2.0)) * 0.85;
        } else {
            q_shape = exp(-q_gdist * q_gdist / max(q_gr * q_gr * q_soft, 1e-6)) * 0.5;
        }
        vec3 q_gcol = fx_hsv2rgb(vec3(fract(0.58 + q_fi * 0.13), 0.65, 1.0));
        if (q_lens == 4) q_gcol = mix(q_gcol, vec3(1.0, 0.62, 0.3), 0.65);
        if (q_lens == 1) q_gcol = mix(q_gcol, vec3(0.3, 0.55, 1.2), 0.7);
        if (q_lens == 7) q_gcol = mix(q_gcol, vec3(1.0), 0.6);
        float q_gfade = exp(-q_fi * 0.16) * ((q_lens == 7) ? 0.55 : 1.0);
        q_flare += q_gcol * otherColor.rgb * q_shape * q_gfade * otherBright * 0.55;
    }
    // atmosphere modulation + flicker + triggers
    if (atmoAmp > 0.001) {
        float q_at = sx_fbm(q_pos * atmoFreq * 3.0 + vec2(atmoSeed * 40.0)
                            + vec2(aurea.time.x * atmoSpeed * 0.15, 0.0), 4);
        q_flare *= 1.0 + atmoAmp * (q_at - 0.5) * 1.6;
    }
    q_flare *= brightness * 1.35 * q_flick * q_edge_scale * q_occ_scale;
    q_flare *= flareColor.rgb;
    if (useColor > 0.5 && matteLayer_connected) q_flare *= mix(vec3(1.0), q_occ_col * 1.6, 0.55);
    q_flare = pow(max(q_flare, vec3(0.0)), vec3(1.0 / max(gamma, 0.05)));
    q_flare = q_huesat(q_flare, hueShift, max(saturation, 0.0));
    // diffraction glow from bright-extract pass
    vec3 q_glow = fx_straight(textureLod(fxa, q_uv, 0.0)).rgb;
    q_flare += q_glow * diffractionGlow * glowColor.rgb * q_occ_scale;
    vec3 q_bg_rgb = q_bg.rgb * bgBright;
    if (tintWhites > 0.5) {
        float q_wht = smoothstep(0.55, 1.0, sx_lum(q_bg_rgb));
        q_bg_rgb = mix(q_bg_rgb, q_bg_rgb * flareColor.rgb * 1.2, q_wht);
    }
    int q_comb = int(floor(combine + 0.5));
    vec3 q_res;
    if (q_comb == 1) q_res = q_bg_rgb + q_flare;
    else if (q_comb == 2) q_res = q_flare;
    else q_res = q_bg_rgb + q_flare - q_bg_rgb * clamp(q_flare, vec3(0.0), vec3(1.0));
    float q_alpha = clamp(q_bg.a + sx_lum(q_flare) * affectAlpha * 0.6, 0.0, 1.0);
    if (opacityMode < 0.5) q_alpha = 1.0;
    if (q_comb == 2 && opacityMode > 0.5) q_alpha = clamp(sx_lum(q_flare) * affectAlpha, 0.0, 1.0);
    return sx_finish(vec4(max(q_res, vec3(0.0)), q_alpha), q_bg, q_uv);
}
"""
    presets = [
        ("Default", {}),
        ("Anamorphic Blue", {"lens": 1, "hotspot": [0.5, 0.42], "streakBright": 1.4, "brightness": 1.2}),
        ("Star Burst Sun", {"lens": 2, "hotspot": [0.78, 0.2], "raysLength": 1.8, "raysBright": 1.6, "flareColor": "#FFE8C0"}),
        ("Hex Ghosts", {"lens": 3, "hotspot": [0.2, 0.25], "ghostCount": 12, "otherBright": 1.8, "otherWidth": 1.4}),
        ("Warm Sunset", {"lens": 4, "hotspot": [0.85, 0.62], "brightness": 1.5, "haloBright": 1.2, "flareColor": "#FFC890"}),
        ("Rainbow Halo", {"lens": 5, "hotspot": [0.5, 0.5], "haloRadius": 0.5, "haloBright": 1.6, "ghostCount": 5}),
        ("Space Glint", {"lens": 6, "hotspot": [0.62, 0.35], "brightness": 1.8, "ghostCount": 4, "bgBright": 0.6}),
        ("Soft Dream Glow", {"lens": 7, "blurFlare": 0.7, "brightness": 1.3, "diffractionGlow": 1.2, "hotspot": [0.3, 0.3]}),
        ("Flare Only Black", {"combine": 2, "brightness": 1.6, "hotspot": [0.25, 0.3]}),
        ("Subtle Accent", {"brightness": 0.45, "ghostCount": 5, "otherBright": 0.6, "haloBright": 0.3}),
        ("Huge Blockbuster", {"brightness": 2.6, "scaleWidths": 1.9, "ghostCount": 14, "raysLength": 2.2, "streakBright": 1.6}),
        ("Flickering Practical", {"flickerAmp": 0.55, "flickerSpeed": 3.0, "hotspot": [0.7, 0.3], "flareColor": "#FFD9A0"}),
        ("Dusty Atmosphere", {"atmoAmp": 0.9, "atmoFreq": 2.5, "brightness": 1.4, "blurFlare": 0.35}),
        ("Cool Sci-Fi", {"lens": 1, "flareColor": "#9FD0FF", "hueShift": 0.08, "brightness": 1.7, "hotspot": [0.15, 0.7]}),
    ]
    write_plugin("lens-flare", "S_LensFlare", "Lighting",
                 "Renders a lens flare over the background, aligning hotspot, rays, halo and ghost elements between the Hotspot and Pivot.",
                 params, presets,
                 [{"glsl": pass1, "scale": 0.5, "target": "fxa"},
                  {"glsl": final, "inputs": {"fxa": "fxa"}}], margin=320)

# ================================================================ LightLeak
def light_leak():
    params = [
        F("scaleLights", "Scale Lights", 1.0, 0.0, 8.0),
        C("leakColor", "Color", "#FFFFFF"),
        F("saturation", "Saturation", 1.0, -2.0, 8.0),
        F("gamma", "Gamma", 1.0, 0.1, 5.0),
        F("speed", "Speed", 1.0, 0.0, 8.0),
        P("shift", "Shift", [0.0, 0.0]),
        F("flickerAmp", "Flicker Amp", 0.2, 0.0, 2.0),
        F("seed", "Seed", 0.123, 0.0, 100.0),
        F("bgBright", "Bg Brightness", 1.0, 0.0, 4.0),
        E("combine", "Combine", ["Screen", "Add", "Leaks Only"], 0),
        F("affectAlpha", "Affect Alpha", 1.0, 0.0, 2.0),
        F("glowBright", "Glow Brightness", 1.0, 0.0, 8.0),
        F("glowWidth", "Glow Width", 0.4, 0.0, 2.0),
        F("glowThreshold", "Glow Threshold", 0.8, 0.0, 4.0),
    ]
    els = [
        (1, True, 2.0, 2.0, 0.2, [0.88, 0.12], "#FFFF26", "#FFB24C", "#FF1A00", 2.0),
        (2, False, 2.0, 2.0, 1.0, [0.0, 1.0], "#40261A", "#B21F38", "#FFFFFF", 1.0),
        (3, False, 0.25, 1.0, 1.0, [1.0, 0.0], "#333300", "#8C6600", "#FFB200", 0.5),
    ]
    for (n, en, size, relh, bright, center, outer, mid, cen, noise) in els:
        params += [
            B(f"el{n}Enable", f"Element{n} Enable", en),
            F(f"size{n}", f"Size{n}", size, 0.0, 8.0),
            F(f"relHeight{n}", f"Rel Height{n}", relh, 0.05, 8.0),
            F(f"brightness{n}", f"Brightness{n}", bright, 0.0, 8.0),
            F(f"angle{n}", f"Angle{n} (deg)", 175.0, -360.0, 360.0),
            P(f"center{n}", f"Center{n}", center),
            C(f"outerColor{n}", f"Outer Color{n}", outer),
            C(f"midColor{n}", f"Mid Color{n}", mid),
            C(f"centerColor{n}", f"Center Color{n}", cen),
            F(f"softness{n}", f"Softness{n}", 0.4, 0.01, 2.0),
            F(f"noiseAmp{n}", f"Noise Amp{n}", noise, 0.0, 8.0),
        ]
    params += mask_params() + finishing()
    # 14 + 33 + 4 + 14 = 65 (offsetDarks dropped for the cap)
    field = ASP + r"""
vec3 q_leak_el(vec2 q_uv, float q_en, float q_size, float q_relh, float q_bright,
               float q_angle, vec2 q_center, vec3 q_outer, vec3 q_mid, vec3 q_cen,
               float q_soft, float q_noise, float q_seed_off) {
    if (q_en < 0.5 || q_bright <= 0.001) return vec3(0.0);
    float q_t = aurea.time.x * speed;
    vec2 q_dir = vec2(cos(radians(q_angle)), sin(radians(q_angle)));
    vec2 q_ctr = q_center + shift + q_dir * sin(q_t * 0.16 + q_seed_off * 2.1) * 0.16;
    vec2 q_d = q_p(q_uv) - q_pt(q_ctr);
    q_d = fx_rot(q_d, -radians(q_angle));
    q_d.y /= max(q_relh, 0.05);
    float q_warp = sx_fbm(q_p(q_uv) * 2.2 + vec2(seed * 31.0 + q_seed_off * 13.0)
                          + vec2(q_t * 0.07, -q_t * 0.05), 4) - 0.5;
    float q_r = length(q_d) / max(q_size * 0.42, 0.001) + q_warp * q_noise * 0.22;
    float q_fall = pow(clamp(1.0 - q_r, 0.0, 1.0), mix(2.6, 0.7, clamp(q_soft, 0.0, 1.0)));
    vec3 q_col = (q_r < 0.5) ? mix(q_cen, q_mid, q_soft01(q_r * 2.0))
                             : mix(q_mid, q_outer, q_soft01((q_r - 0.5) * 2.0));
    return q_col * q_fall * q_bright * 3.2;
}
vec3 q_leak_field(vec2 q_uv) {
    vec3 q_leak = vec3(0.0);
    q_leak += q_leak_el(q_uv, el1Enable, size1, relHeight1, brightness1, angle1, center1,
                        outerColor1.rgb, midColor1.rgb, centerColor1.rgb, softness1, noiseAmp1, 0.0);
    q_leak += q_leak_el(q_uv, el2Enable, size2, relHeight2, brightness2, angle2, center2,
                        outerColor2.rgb, midColor2.rgb, centerColor2.rgb, softness2, noiseAmp2, 1.0);
    q_leak += q_leak_el(q_uv, el3Enable, size3, relHeight3, brightness3, angle3, center3,
                        outerColor3.rgb, midColor3.rgb, centerColor3.rgb, softness3, noiseAmp3, 2.0);
    float q_flick = 1.0 + flickerAmp * 0.35 * sin(aurea.time.x * speed * 2.3 + seed * 20.0)
                  + flickerAmp * 0.2 * (sx_fbm(vec2(aurea.time.x * speed * 0.8, seed * 9.0), 3) - 0.5) * 2.0;
    q_leak *= scaleLights * q_flick * leakColor.rgb;
    q_leak = pow(max(q_leak, vec3(0.0)), vec3(1.0 / max(gamma, 0.05)));
    q_leak = sx_sat(q_leak, max(saturation, 0.0));
    return q_leak;
}
"""
    pass1 = field + r"""
vec4 aurea_main(vec2 q_uv) { return fx_out(vec4(q_leak_field(q_uv), 1.0)); }
"""
    final = field + MASK + r"""
vec4 aurea_main(vec2 q_uv) {
    vec4 q_bg = fx_straight(fx_src(q_uv));
    vec3 q_leak = q_leak_field(q_uv);
    float q_rad = glowWidth * min(aurea.region.z, aurea.region.w) * 0.22;
    vec3 q_glow = fx_straight(sx_blur_aniso(fxa, q_uv, vec2(max(q_rad, 1.0)), 24)).rgb;
    q_leak += sx_thresh(q_glow, glowThreshold * 0.35, vec3(0.0), 0.3) * glowBright * 0.7;
    vec3 q_bg_rgb = q_bg.rgb * bgBright;
    int q_comb = int(floor(combine + 0.5));
    vec3 q_res;
    if (q_comb == 1) q_res = q_bg_rgb + q_leak;
    else if (q_comb == 2) q_res = q_leak;
    else q_res = q_bg_rgb + q_leak - q_bg_rgb * clamp(q_leak, vec3(0.0), vec3(1.0));
    float q_alpha = clamp(q_bg.a + sx_lum(q_leak) * affectAlpha * 0.5, 0.0, 1.0);
    vec3 q_out_rgb = mix(q_bg.rgb, q_res, q_mask_fac(q_uv));
    float q_out_a = mix(q_bg.a, q_alpha, q_mask_fac(q_uv));
    return sx_finish(vec4(max(q_out_rgb, vec3(0.0)), q_out_a), q_bg, q_uv);
}
"""
    presets = [
        ("Default", {}),
        ("Warm Corner Wash", {"center1": [0.92, 0.08], "brightness1": 0.45, "size1": 1.6}),
        ("Red Film Burn", {"el2Enable": True, "brightness1": 0.12, "brightness2": 0.8, "center2": [0.05, 0.95]}),
        ("Golden Hour Leak", {"center1": [0.1, 0.15], "brightness1": 0.5, "outerColor1": "#FFD76A", "midColor1": "#FF9A3C", "centerColor1": "#FFF3D0"}),
        ("Teal Orange Split", {"el2Enable": True, "outerColor2": "#062A33", "midColor2": "#0E7C86", "centerColor2": "#BFF3FF", "center2": [0.0, 0.2], "brightness2": 0.7}),
        ("Small Hot Spot", {"el1Enable": False, "el3Enable": True, "size3": 0.9, "brightness3": 1.4, "center3": [0.85, 0.15]}),
        ("All Three Elements", {"el2Enable": True, "el3Enable": True, "brightness1": 0.3, "brightness2": 0.5, "brightness3": 0.8, "size3": 0.8}),
        ("Leaks Only", {"combine": 2, "brightness1": 0.5, "el2Enable": True, "brightness2": 0.6}),
        ("Subtle Vintage", {"scaleLights": 0.45, "saturation": 0.8, "flickerAmp": 0.35, "bgBright": 0.95}),
        ("Intense Burnout", {"scaleLights": 2.2, "brightness1": 0.8, "glowBright": 2.0, "combine": 1}),
        ("Cool Blue Leak", {"outerColor1": "#274BFF", "midColor1": "#3C8CFF", "centerColor1": "#D8F2FF", "center1": [0.9, 0.9]}),
        ("Pink Dream", {"outerColor1": "#FF7AD9", "midColor1": "#FF4C8C", "centerColor1": "#FFE0F2", "softness1": 0.8, "speed": 0.5}),
        ("Fast Flicker", {"flickerAmp": 0.9, "speed": 2.5, "brightness1": 0.4}),
        ("Edge Sliver", {"size1": 1.1, "relHeight1": 5.0, "angle1": 90.0, "center1": [0.98, 0.5], "brightness1": 0.6}),
    ]
    write_plugin("light-leak", "S_LightLeak", "Lighting",
                 "Renders abstract coloured light-leak patterns from three independently adjusted elements over the background.",
                 params, presets,
                 [{"glsl": pass1, "scale": 0.5, "target": "fxa"},
                  {"glsl": final, "inputs": {"fxa": "fxa"}}], margin=192)

# ================================================================ SpotLight
def spot_light():
    params = []
    lights = [(1, True, "#FFFFFF", [0.0, 0.139], [0.333, 0.5]),
              (2, False, "#FFE0B0", [1.0, 0.139], [0.667, 0.5])]
    for (n, en, col, pos, aim) in lights:
        params += [
            B(f"light{n}Enable", f"Light{n} Enable", en),
            F(f"light{n}Bright", f"Light{n} Bright", 0.8, -4.0, 8.0),
            C(f"light{n}Color", f"Light{n} Color", col),
            P(f"light{n}Pos", f"Light{n}", pos),
            F(f"light{n}Z", f"Light{n} Z", 0.5, 0.03, 4.0),
            P(f"aim{n}", f"Aim{n}", aim),
            F(f"spreadAngle{n}", f"Spread Angle{n} (deg)", 45.0, 0.0, 360.0),
            F(f"softness{n}", f"Softness{n}", 0.3, 0.01, 1.0),
            F(f"falloffPower{n}", f"Falloff Power{n}", 0.0, 0.0, 8.0),
        ]
    params += [
        F("ambientBright", "Ambient Bright", 0.2, -2.0, 4.0),
        C("ambientColor", "Ambient Color", "#FFFFFF"),
        F("allLightsBright", "All Lights Bright", 1.0, -4.0, 8.0),
        C("allLightsColor", "All Lights Color", "#FFFFFF"),
        P("allAimsShift", "All Aims Shift", [0.0, 0.0]),
        P("allShift", "All Shift", [0.0, 0.0]),
        E("combine", "Combine", ["Lights Only", "Mult", "Add", "Screen", "Overlay"], 1),
        F("beamHaze", "Beam Haze", 0.25, 0.0, 2.0),
        F("distanceFalloff", "Distance Falloff", 0.6, 0.0, 8.0),
        E("gobo", "Gobo Pattern", ["None", "Stripes", "Dots", "Window", "Noise"], 0),
        F("goboScale", "Gobo Scale", 6.0, 0.1, 40.0),
        A("goboRotate", "Gobo Rotate", 0),
        F("goboSoftness", "Gobo Softness", 0.3, 0.01, 1.0),
        F("flickerAmp", "Flicker Amp", 0.0, 0.0, 1.0),
        F("flickerSpeed", "Flicker Speed", 1.0, 0.0, 20.0),
        F("aimOrbitSpeed", "Aim Orbit Speed", 0.0, -4.0, 4.0),
        F("aimOrbitRadius", "Aim Orbit Radius", 0.08, 0.0, 0.5),
        F("bgBright", "Bg Brightness", 1.0, 0.0, 4.0),
        F("seed", "Seed", 0.123, 0.0, 100.0),
    ] + mask_params() + [E("opacityMode", "Opacity", ["All Opaque", "Normal", "As Premult"], 1)] + finishing()
    # 18 + 19 + 4 + 1 + 14 = 56
    glsl = ASP + MASK + r"""
float q_gobo_fac(vec2 q_local) {
    int q_g = int(floor(gobo + 0.5));
    if (q_g == 0) return 1.0;
    vec2 q_rp = fx_rot(q_local, goboRotate) * goboScale;
    float q_soft = max(goboSoftness, 0.01);
    if (q_g == 1) return smoothstep(-q_soft, q_soft, sin(q_rp.x * 6.2831)) * 0.85 + 0.15;
    if (q_g == 2) {
        vec2 q_cell = fract(q_rp) - 0.5;
        return smoothstep(0.32 + q_soft * 0.2, 0.32 - q_soft * 0.2, length(q_cell)) * 0.9 + 0.1;
    }
    if (q_g == 3) {
        vec2 q_cell = abs(fract(q_rp * 0.5) - 0.5);
        float q_bar = smoothstep(0.06 + q_soft * 0.1, 0.06, min(q_cell.x, q_cell.y));
        return 1.0 - q_bar * 0.9;
    }
    return 0.25 + 0.75 * sx_fbm(q_rp * 0.7 + vec2(seed * 17.0), 4);
}
vec3 q_spot(vec2 q_uv, float q_en, float q_bright, vec3 q_col, vec2 q_lpos,
            float q_lz, vec2 q_aim, float q_spread, float q_soft, float q_fall) {
    if (q_en < 0.5) return vec3(0.0);
    vec2 q_orbit = vec2(cos(aurea.time.x * aimOrbitSpeed * 6.2831),
                        sin(aurea.time.x * aimOrbitSpeed * 6.2831)) * aimOrbitRadius
                   * step(0.001, abs(aimOrbitSpeed));
    vec3 q_light = vec3(q_pt(q_lpos + allShift), max(q_lz, 0.03));
    vec3 q_target = vec3(q_pt(q_aim + allAimsShift + q_orbit), 0.0);
    vec3 q_point = vec3(q_p(q_uv), 0.0);
    vec3 q_axis = normalize(q_target - q_light);
    vec3 q_to_p = q_point - q_light;
    float q_dist = length(q_to_p);
    float q_cosang = dot(q_to_p / max(q_dist, 1e-5), q_axis);
    float q_cos_spread = cos(radians(clamp(q_spread, 0.0, 360.0) * 0.5));
    float q_edge = q_soft * 0.45;
    float q_cone = smoothstep(q_cos_spread - q_edge, q_cos_spread + q_edge * 0.25, q_cosang);
    q_cone = pow(q_cone, 1.0 + q_fall);
    float q_atten = 1.0 / (1.0 + distanceFalloff * q_dist * q_dist);
    vec2 q_local = (q_p(q_uv) - q_pt(q_aim + allAimsShift + q_orbit));
    float q_gobo = q_gobo_fac(q_local);
    float q_flick = 1.0 + flickerAmp * (sx_fbm(vec2(aurea.time.x * flickerSpeed * 3.0, seed * 7.0), 3) - 0.5) * 1.6;
    return q_col * q_bright * q_cone * q_atten * q_gobo * q_flick * 2.2;
}
vec4 aurea_main(vec2 q_uv) {
    vec4 q_bg = fx_straight(fx_src(q_uv));
    vec3 q_light_rgb = ambientColor.rgb * ambientBright;
    q_light_rgb += q_spot(q_uv, light1Enable, light1Bright, light1Color.rgb, light1Pos,
                          light1Z, aim1, spreadAngle1, softness1, falloffPower1);
    q_light_rgb += q_spot(q_uv, light2Enable, light2Bright, light2Color.rgb, light2Pos,
                          light2Z, aim2, spreadAngle2, softness2, falloffPower2);
    q_light_rgb *= allLightsBright * allLightsColor.rgb;
    vec3 q_bg_rgb = q_bg.rgb * bgBright;
    vec3 q_lit = q_bg_rgb * max(q_light_rgb, vec3(0.0))
               + q_light_rgb * beamHaze * 0.22 * (1.0 - clamp(sx_lum(q_bg_rgb), 0.0, 1.0));
    int q_comb = int(floor(combine + 0.5));
    vec3 q_res;
    if (q_comb == 0) q_res = max(q_light_rgb, vec3(0.0)) * 0.7;
    else if (q_comb == 2) q_res = q_bg_rgb + q_lit * 0.6;
    else if (q_comb == 3) q_res = q_bg_rgb + q_lit - q_bg_rgb * clamp(q_lit, vec3(0.0), vec3(1.0));
    else if (q_comb == 4) q_res = fx_blend(q_bg_rgb, clamp(q_lit, vec3(0.0), vec3(1.0)), 4.0);
    else q_res = q_lit;
    float q_alpha = (opacityMode < 0.5) ? 1.0 : q_bg.a;
    vec3 q_out_rgb = mix(q_bg.rgb, q_res, q_mask_fac(q_uv));
    return sx_finish(vec4(max(q_out_rgb, vec3(0.0)), q_alpha), q_bg, q_uv);
}
"""
    presets = [
        ("Default", {}),
        ("Two Stage Lights", {"light2Enable": True, "light1Color": "#FFD9A0", "light2Color": "#9FD0FF", "ambientBright": 0.08}),
        ("Narrow Beam", {"spreadAngle1": 22.0, "softness1": 0.12, "ambientBright": 0.05, "beamHaze": 0.5}),
        ("Wide Wash", {"spreadAngle1": 95.0, "softness1": 0.7, "ambientBright": 0.35}),
        ("Warm Theatre", {"light1Color": "#FFB36B", "light1Bright": 1.3, "ambientColor": "#402818", "ambientBright": 0.25}),
        ("Cool Moon Spot", {"light1Color": "#A8C8FF", "ambientBright": 0.1, "ambientColor": "#18243C", "beamHaze": 0.4}),
        ("Dark Spot", {"light1Bright": -0.9, "ambientBright": 0.9, "combine": 1}),
        ("Lights Only", {"combine": 0, "light2Enable": True, "ambientBright": 0.05}),
        ("Window Gobo", {"gobo": 3, "goboScale": 3.0, "spreadAngle1": 70.0, "ambientBright": 0.12}),
        ("Striped Blinds", {"gobo": 1, "goboScale": 9.0, "goboRotate": 18.0, "spreadAngle1": 80.0}),
        ("Dotted Disco", {"gobo": 2, "goboScale": 10.0, "light2Enable": True, "light1Color": "#FF8CD0", "light2Color": "#7AE0FF"}),
        ("Orbiting Aim", {"aimOrbitSpeed": 0.25, "aimOrbitRadius": 0.16, "beamHaze": 0.45}),
        ("Flickering Lamp", {"flickerAmp": 0.6, "flickerSpeed": 2.0, "light1Color": "#FFE2B0"}),
        ("Hard Edge Ellipse", {"softness1": 0.03, "aim1": [0.55, 0.62], "spreadAngle1": 38.0, "ambientBright": 0.15}),
    ]
    write_plugin("spotlight", "S_SpotLight", "Lighting",
                 "Lights the input with one or two 3D spotlight cones plus ambient light, from light position, aim and spread angle.",
                 params, presets, [{"glsl": glsl}], margin=64)

# ================================================================ Zap
def zap():
    params = [
        E("mode", "Mode", ["2D", "3D"], 0),
        I("bolts", "Bolts", 1, 1, 8),
        P("startPoint", "Start", [0.08, 0.14]),
        B("cp1Enable", "Point 1 Enable", False),
        P("cp1", "Control Point 1", [0.17, 0.1]),
        B("cp2Enable", "Point 2 Enable", False),
        P("cp2", "Control Point 2", [0.6, 0.25]),
        B("cp3Enable", "Point 3 Enable", True),
        P("cp3", "Control Point 3", [0.9, 0.5]),
        B("cp4Enable", "Point 4 Enable", False),
        P("cp4", "Control Point 4", [0.95, 0.83]),
        P("endPoint", "End", [0.92, 0.86]),
        F("varyEndpoint", "Vary Endpoint", 0.0, 0.0, 2.0),
        F("boltWidth", "Bolt Width", 0.07, 0.0, 1.0),
        F("varyWidth", "Vary Width", 0.0, 0.0, 1.0),
        F("endPointiness", "End Pointiness", 0.1, 0.0, 1.0),
        F("wiggleStart", "Wiggle Start", 0.0, 0.0, 2.0),
        F("wiggleSpeed", "Wiggle Speed", 1.0, 0.0, 8.0),
        F("randSeed", "Rand Seed", 0.123, 0.0, 100.0),
        F("wrinkleAmp", "Wrinkle Amp", 1.0, 0.0, 5.0),
        F("curveAmp", "Curve Amp", 0.5, 0.0, 4.0),
        F("branchiness", "Branchiness", 1.0, 0.0, 20.0),
        F("branchAngle", "Branch Angle (deg)", 65.0, 0.0, 180.0),
        F("branchLength", "Branch Length", 0.5, 0.0, 3.0),
        F("glowBright", "Glow Bright", 2.0, 0.0, 12.0),
        C("glowColor", "Glow Color", "#8080FF"),
        F("glowWidth", "Glow Width", 0.224, 0.0, 2.0),
        F("glowWidthRed", "Glow Width Red", 0.5, 0.0, 4.0),
        F("glowWidthGrn", "Glow Width Grn", 1.0, 0.0, 4.0),
        F("glowWidthBlue", "Glow Width Blue", 1.5, 0.0, 4.0),
        F("affectAlpha", "Affect Alpha", 1.0, 0.0, 2.0),
        F("zapBright", "Zap Bright", 1.0, 0.0, 12.0),
        C("zapColor", "Zap Color", "#FFFFFF"),
        F("startOffset", "Start Offset", 0.0, -1.0, 1.0),
        F("boltLength", "Length", 1.0, 0.0, 2.0),
        F("bgBright", "Bg Brightness", 1.0, 0.0, 4.0),
        E("combine", "Combine", ["Screen", "Add", "Zap Only"], 0),
        F("atmoAmp", "Atmosphere Amp", 0.0, 0.0, 2.0),
        F("atmoFreq", "Atmosphere Freq", 2.0, 0.1, 20.0),
        F("atmoSpeed", "Atmosphere Speed", 1.0, -20.0, 20.0),
        E("opacityMode", "Opacity", ["All Opaque", "Normal", "As Premult"], 1),
        E("showMode", "Show", ["Result", "ZBuffer"], 0),
        F("swivelZap", "Swivel Zap (deg)", -45.0, -180.0, 180.0),
        F("tiltZap", "Tilt Zap (deg)", -15.0, -180.0, 180.0),
        F("cameraZoom", "Camera Zoom", 0.0, -2.0, 4.0),
        F("glowFade", "Glow Fade", 0.2, 0.0, 2.0),
        L("matteLayer", "Matte"),
        E("matteUse", "Matte Use", ["Luma", "Alpha"], 0),
        F("blurMatte", "Blur Matte", 0.05, 0.0, 2.0),
        B("invertMatte", "Invert Matte", False),
    ] + finishing()
    field = ASP + MATTE + r"""
float q_noise1(float q_x, float q_seed) {
    float q_i = floor(q_x); float q_f = fract(q_x);
    float q_a = fx_hash(vec2(q_i, q_seed));
    float q_b = fx_hash(vec2(q_i + 1.0, q_seed));
    return mix(q_a, q_b, q_f * q_f * (3.0 - 2.0 * q_f)) * 2.0 - 1.0;
}
vec2 q_xform(vec2 q_v) {
    vec2 q_c = q_pt(q_v);
    if (mode > 0.5) {
        q_c.x *= cos(radians(swivelZap)) * 0.7 + 0.3;
        q_c.y *= cos(radians(tiltZap)) * 0.7 + 0.3;
        q_c *= 1.0 + cameraZoom * 0.35;
    }
    return q_c;
}
vec2 q_ctrl(float q_i, float q_bolt) {
    vec2 q_start = startPoint;
    vec2 q_end = endPoint;
    float q_step = floor(aurea.time.x * max(wiggleSpeed, 0.0) * 10.0);
    if (wiggleStart > 0.001) {
        q_start += (vec2(fx_hash(vec2(q_step, 1.3 + q_bolt)), fx_hash(vec2(q_step, 8.1 + q_bolt))) - 0.5)
                   * wiggleStart * 0.25;
    }
    if (varyEndpoint > 0.001 && q_bolt > 0.5) {
        q_end += (vec2(fx_hash(vec2(q_bolt * 7.0, randSeed * 50.0)),
                       fx_hash(vec2(q_bolt * 13.0, randSeed * 31.0))) - 0.5) * varyEndpoint * 0.4;
    }
    if (q_i < 0.5) return q_xform(q_start);
    if (q_i > 4.5) return q_xform(q_end);
    if (q_i < 1.5) return q_xform((cp1Enable > 0.5) ? cp1 : mix(q_start, q_end, 0.2));
    if (q_i < 2.5) return q_xform((cp2Enable > 0.5) ? cp2 : mix(q_start, q_end, 0.4));
    if (q_i < 3.5) return q_xform((cp3Enable > 0.5) ? cp3 : mix(q_start, q_end, 0.6));
    return q_xform((cp4Enable > 0.5) ? cp4 : mix(q_start, q_end, 0.8));
}
vec2 q_path(float q_t, float q_bolt) {
    float q_seg = clamp(q_t, 0.0, 0.9999) * 5.0;
    float q_i = floor(q_seg);
    float q_f = q_seg - q_i;
    vec2 q_p0 = q_ctrl(max(q_i - 1.0, 0.0), q_bolt);
    vec2 q_p1 = q_ctrl(q_i, q_bolt);
    vec2 q_p2 = q_ctrl(min(q_i + 1.0, 5.0), q_bolt);
    vec2 q_p3 = q_ctrl(min(q_i + 2.0, 5.0), q_bolt);
    vec2 q_cr = 0.5 * ((2.0 * q_p1) + (-q_p0 + q_p2) * q_f
        + (2.0 * q_p0 - 5.0 * q_p1 + 4.0 * q_p2 - q_p3) * q_f * q_f
        + (-q_p0 + 3.0 * q_p1 - 3.0 * q_p2 + q_p3) * q_f * q_f * q_f);
    vec2 q_straight = mix(q_ctrl(0.0, q_bolt), q_ctrl(5.0, q_bolt), q_t);
    return mix(q_straight, q_cr, clamp(curveAmp * 2.0, 0.0, 1.0));
}
vec2 q_bolt_point(float q_t, float q_bolt) {
    vec2 q_base = q_path(q_t, q_bolt);
    vec2 q_tan = normalize(q_path(min(q_t + 0.02, 1.0), q_bolt) - q_path(max(q_t - 0.02, 0.0), q_bolt) + vec2(1e-5));
    vec2 q_perp = vec2(-q_tan.y, q_tan.x);
    float q_step = floor(aurea.time.x * max(wiggleSpeed, 0.0) * 10.0);
    float q_seed = randSeed * 91.0 + q_bolt * 17.31 + q_step * 0.731;
    float q_env = sin(clamp(q_t, 0.0, 1.0) * 3.14159);
    float q_disp = q_noise1(q_t * 3.0, q_seed) * 0.055
                 + q_noise1(q_t * 7.0, q_seed + 4.7) * 0.028
                 + q_noise1(q_t * 15.0, q_seed + 9.2) * 0.013
                 + q_noise1(q_t * 31.0, q_seed + 15.9) * 0.006;
    return q_base + q_perp * q_disp * wrinkleAmp * (0.25 + 0.75 * q_env);
}
float q_seg_dist(vec2 q_pos, vec2 q_a, vec2 q_b, out float q_h) {
    vec2 q_pa = q_pos - q_a; vec2 q_ba = q_b - q_a;
    q_h = clamp(dot(q_pa, q_ba) / max(dot(q_ba, q_ba), 1e-8), 0.0, 1.0);
    return length(q_pa - q_ba * q_h);
}
vec2 q_bolt_field(vec2 q_uv) {
    vec2 q_pos = q_p(q_uv);
    float q_best = 1e5; float q_best_t = 0.0; float q_branch_best = 1e5;
    int q_nbolts = int(floor(float(bolts) + 0.5));
    for (int q_b = 0; q_b < 8; ++q_b) {
        if (q_b >= q_nbolts) break;
        float q_bolt = float(q_b);
        vec2 q_prev = q_bolt_point(0.0, q_bolt);
        for (int q_i = 1; q_i <= 20; ++q_i) {
            float q_t = float(q_i) / 20.0;
            vec2 q_cur = q_bolt_point(q_t, q_bolt);
            float q_h;
            float q_d = q_seg_dist(q_pos, q_prev, q_cur, q_h);
            if (q_d < q_best) { q_best = q_d; q_best_t = mix(float(q_i - 1) / 20.0, q_t, q_h); }
            q_prev = q_cur;
        }
        int q_nbranch = int(clamp(floor(branchiness * 3.0 + 0.5), 0.0, 10.0));
        float q_step = floor(aurea.time.x * max(wiggleSpeed, 0.0) * 10.0);
        for (int q_br = 0; q_br < 10; ++q_br) {
            if (q_br >= q_nbranch) break;
            float q_fb = float(q_br);
            float q_bt = 0.08 + 0.84 * fx_hash(vec2(q_fb * 3.7 + q_bolt * 11.0, randSeed * 43.0 + q_step * 0.37));
            vec2 q_origin = q_bolt_point(q_bt, q_bolt);
            vec2 q_tan = normalize(q_bolt_point(min(q_bt + 0.03, 1.0), q_bolt) - q_origin + vec2(1e-5));
            float q_side = (fx_hash(vec2(q_fb * 9.1, randSeed * 67.0 + q_step)) > 0.5) ? 1.0 : -1.0;
            float q_ang = radians(branchAngle) * q_side
                        * (0.45 + 0.55 * fx_hash(vec2(q_fb * 5.3, randSeed * 29.0)));
            vec2 q_dir = fx_rot(q_tan, q_ang);
            float q_blen = branchLength * 0.34 * (0.5 + fx_hash(vec2(q_fb * 7.9, randSeed * 53.0)));
            vec2 q_bp = q_origin;
            for (int q_s = 1; q_s <= 3; ++q_s) {
                float q_sf = float(q_s) / 3.0;
                vec2 q_bcur = q_origin + q_dir * q_blen * q_sf
                    + vec2(-q_dir.y, q_dir.x) * q_noise1(q_sf * 4.0 + q_fb * 3.0,
                          randSeed * 71.0 + q_step * 0.53 + q_bolt) * 0.02 * wrinkleAmp * q_sf;
                float q_h2;
                float q_d2 = q_seg_dist(q_pos, q_bp, q_bcur, q_h2);
                q_branch_best = min(q_branch_best, q_d2 + q_sf * 0.004);
                q_bp = q_bcur;
            }
        }
    }
    return vec2(min(q_best, q_branch_best * 1.15), q_best_t);
}
float q_bolt_intensity(vec2 q_uv, out float q_t_out) {
    vec2 q_f = q_bolt_field(q_uv);
    q_t_out = q_f.y;
    float q_crop = smoothstep(startOffset - 0.02, startOffset + 0.03 + glowFade * 0.05, q_f.y)
                 * (1.0 - smoothstep(startOffset + boltLength - 0.03 - glowFade * 0.05,
                                     startOffset + boltLength + 0.02, q_f.y));
    float q_taper = 1.0 - endPointiness * smoothstep(0.45, 1.0, q_f.y) * 0.85;
    float q_wvar = 1.0 + varyWidth * q_noise1(q_f.y * 9.0, randSeed * 37.0) * 0.8;
    float q_w = max(boltWidth * 0.055 * q_taper * q_wvar, 0.0006);
    float q_core = exp(-q_f.x * q_f.x / (q_w * q_w));
    float q_halo = exp(-q_f.x / (q_w * 7.0)) * 0.32;
    float q_atmo = 0.0;
    if (atmoAmp > 0.001) {
        q_atmo = atmoAmp * exp(-q_f.x * 7.0)
               * sx_fbm(q_p(q_uv) * atmoFreq * 2.5 + vec2(aurea.time.x * atmoSpeed * 0.2, 0.0), 4);
    }
    return (q_core + q_halo + q_atmo * 0.5) * q_crop * zapBright;
}
"""
    pass1 = field + r"""
vec4 aurea_main(vec2 q_uv) {
    float q_t;
    float q_i = q_bolt_intensity(q_uv, q_t) * q_matte_fac(q_uv);
    return vec4(vec3(q_i), 1.0);
}
"""
    final = field + r"""
vec4 aurea_main(vec2 q_uv) {
    vec4 q_bg = fx_straight(fx_src(q_uv));
    float q_t;
    float q_core_i = q_bolt_intensity(q_uv, q_t) * q_matte_fac(q_uv);
    float q_base_rad = glowWidth * min(aurea.region.z, aurea.region.w) * 0.30;
    vec3 q_glow;
    vec3 q_blur_r = sx_blur_aniso(fxa, q_uv, vec2(max(q_base_rad * glowWidthRed, 1.0)), 16).rgb;
    vec3 q_blur_g = sx_blur_aniso(fxa, q_uv, vec2(max(q_base_rad * glowWidthGrn, 1.0)), 16).rgb;
    vec3 q_blur_b = sx_blur_aniso(fxa, q_uv, vec2(max(q_base_rad * glowWidthBlue, 1.0)), 16).rgb;
    q_glow = vec3(q_blur_r.r, q_blur_g.g, q_blur_b.b);
    vec3 q_bolt = zapColor.rgb * q_core_i * 1.5
                + glowColor.rgb * q_glow * glowBright * 0.55;
    vec3 q_bg_rgb = q_bg.rgb * bgBright;
    int q_comb = int(floor(combine + 0.5));
    vec3 q_res;
    if (q_comb == 1) q_res = q_bg_rgb + q_bolt;
    else if (q_comb == 2) q_res = q_bolt;
    else q_res = q_bg_rgb + q_bolt - q_bg_rgb * clamp(q_bolt, vec3(0.0), vec3(1.0));
    if (showMode > 0.5) q_res = vec3(q_t) * (0.25 + q_core_i);
    float q_alpha = clamp(q_bg.a + clamp(q_core_i, 0.0, 1.0) * affectAlpha * 0.7, 0.0, 1.0);
    if (opacityMode < 0.5) q_alpha = 1.0;
    if (q_comb == 2 && opacityMode > 0.5) q_alpha = clamp(q_core_i * affectAlpha, 0.0, 1.0);
    return sx_finish(vec4(max(q_res, vec3(0.0)), q_alpha), q_bg, q_uv);
}
"""
    presets = [
        ("Default", {}),
        ("Plasma Storm", {"bolts": 5, "varyEndpoint": 0.8, "branchiness": 2.5, "glowBright": 3.0}),
        ("Single Clean Bolt", {"branchiness": 0.0, "wrinkleAmp": 0.6, "boltWidth": 0.05, "curveAmp": 0.2}),
        ("Red Sith Lightning", {"glowColor": "#FF3020", "zapColor": "#FFE8E0", "bolts": 3, "branchiness": 2.0}),
        ("Green Energy", {"glowColor": "#30FF70", "zapColor": "#E8FFF0", "glowBright": 2.6}),
        ("Golden Bolt", {"glowColor": "#FFB020", "zapColor": "#FFF6E0", "boltWidth": 0.1}),
        ("Zap Only Black", {"combine": 2, "zapBright": 1.4, "glowBright": 2.8}),
        ("Thin Crackle", {"boltWidth": 0.03, "wrinkleAmp": 1.8, "branchiness": 3.0, "wiggleSpeed": 2.0}),
        ("Thick Tesla Coil", {"boltWidth": 0.16, "bolts": 3, "varyEndpoint": 0.5, "glowWidth": 0.4}),
        ("Horizontal Strike", {"startPoint": [0.05, 0.5], "endPoint": [0.95, 0.45], "cp3": [0.5, 0.55]}),
        ("Vertical Sky Bolt", {"startPoint": [0.5, 0.02], "endPoint": [0.55, 0.98], "cp3": [0.42, 0.5], "branchiness": 2.2}),
        ("Growing Bolt", {"boltLength": 0.55, "glowFade": 0.8, "zapBright": 1.3}),
        ("Atmospheric Arc", {"atmoAmp": 1.2, "atmoFreq": 3.0, "glowBright": 3.2, "bolts": 2}),
        ("3D Swivel", {"mode": 1, "swivelZap": -30.0, "tiltZap": 20.0, "cameraZoom": 0.4, "bolts": 2}),
    ]
    write_plugin("zap", "S_Zap", "Lighting",
                 "Generates crackling lightning bolts with branches and coloured glow between Start and End spline points over the background.",
                 params, presets,
                 [{"glsl": pass1, "scale": 0.5, "target": "fxa"},
                  {"glsl": final, "inputs": {"fxa": "fxa"}}], margin=320)

# ================================================================ Caustics
def caustics():
    params = [
        L("bumpLayer", "Bumps"),
        F("rayFocus", "Ray Focus", 15.0, 0.0, 50.0),
        I("rayDensity", "Ray Density", 2, 1, 5),
        F("rayBlur", "Ray Blur", 0.02, 0.0, 0.5),
        F("frequency", "Frequency", 3.0, 0.1, 20.0),
        F("complexity", "Complexity", 2.5, 0.0, 5.0),
        P("shift", "Shift", [0.0, 0.0]),
        F("speed", "Speed", 1.0, 0.0, 10.0),
        F("seed", "Seed", 0.123, 0.0, 100.0),
        F("blurBump", "Blur Bump Image", 0.0, 0.0, 2.0),
        F("brightness1", "Brightness1", 0.5, 0.0, 8.0),
        C("color1", "Color1", "#FFFFFF"),
        C("color0", "Color0", "#000DFF"),
        F("offset0", "Offset0", 0.0, -4.0, 1.0),
        F("scaleLights", "Scale Lights", 1.0, 0.0, 8.0),
        F("hueShift", "Hue Shift", 0.0, -2.0, 2.0),
        F("saturation", "Saturation", 1.0, -2.0, 8.0),
        F("gamma", "Gamma", 1.0, 0.1, 5.0),
        F("contrast", "Contrast", 1.0, 0.0, 4.0),
        F("warpAmp", "Warp Amp", 0.6, 0.0, 4.0),
        F("chromatic", "Chromatic Fringe", 0.35, 0.0, 2.0),
        F("glowBright", "Glow Brightness", 0.5, 0.0, 4.0),
        F("shadowAmp", "Shadow Amp", 0.35, 0.0, 2.0),
        F("causticOpacity", "Caustic Opacity (%)", 100.0, 0.0, 100.0),
        A("sunAngle", "Sun Angle", 35),
        F("relFreqX", "Frequency Rel X", 1.0, 0.05, 4.0),
        F("detailScale", "Detail Scale", 1.7, 1.05, 3.0),
        B("invertPattern", "Invert Pattern", False),
        F("bgBright", "Bg Brightness", 1.0, 0.0, 4.0),
        E("bgCombine", "Bg Combine", ["Caustic Only", "Mult", "Add", "Screen", "Difference", "Overlay"], 3),
    ] + opacity_params() + mask_params() + finishing()
    # 30 + 2 + 4 + 14 = 50
    field = ASP + r"""
float q_caustic(vec2 q_uv) {
    vec2 q_pos = q_p(q_uv) + vec2(shift.x * q_asp(), shift.y);
    float q_t = aurea.time.x * speed;
    vec2 q_warp = vec2(sx_fbm(q_pos * 1.6 + vec2(seed * 23.0, q_t * 0.11), 4),
                       sx_fbm(q_pos * 1.6 + vec2(7.3, seed * 19.0 - q_t * 0.09), 4)) - 0.5;
    q_pos += q_warp * warpAmp * (0.25 + complexity * 0.14);
    if (bumpLayer_connected) {
        vec2 q_o = fx_uv(vec2(4.0 + blurBump * 80.0));
        float q_hx = sx_lum(fx_straight(textureLod(bumpLayer, aurea_layer_uv(q_uv + vec2(q_o.x, 0.0)), 0.0)).rgb)
                   - sx_lum(fx_straight(textureLod(bumpLayer, aurea_layer_uv(q_uv - vec2(q_o.x, 0.0)), 0.0)).rgb);
        float q_hy = sx_lum(fx_straight(textureLod(bumpLayer, aurea_layer_uv(q_uv + vec2(0.0, q_o.y)), 0.0)).rgb)
                   - sx_lum(fx_straight(textureLod(bumpLayer, aurea_layer_uv(q_uv - vec2(0.0, q_o.y)), 0.0)).rgb);
        q_pos += vec2(q_hx, q_hy) * 0.35;
    }
    vec2 q_sun = vec2(sin(sunAngle), -cos(sunAngle));
    q_pos += q_sun * 0.03 * sin(q_t * 0.4);
    vec2 q_p2 = vec2(q_pos.x * relFreqX, q_pos.y) * frequency + vec2(seed * 41.0);
    float q_sum = 0.0; float q_wsum = 0.0; float q_w = 1.0;
    int q_layers = int(floor(float(rayDensity) + 0.5));
    for (int q_i = 0; q_i < 5; ++q_i) {
        if (q_i >= q_layers) break;
        vec2 q_id; float q_edge;
        vec2 q_lp = fx_rot(q_p2, float(q_i) * 0.71) + vec2(q_t * 0.07 * float(q_i + 1),
                                                            -q_t * 0.05 * float(q_i + 1));
        fx_voronoi(q_lp, q_id, q_edge);
        float q_web = pow(clamp(1.0 - q_edge * 2.6, 0.0, 1.0), 1.0 + rayFocus * 0.30);
        q_sum += q_web * q_w;
        q_wsum += q_w;
        q_p2 *= detailScale;
        q_w *= 0.35 + complexity * 0.13;
    }
    float q_v = q_sum / max(q_wsum, 1e-5);
    q_v = pow(clamp(q_v * 1.9, 0.0, 1.0), 1.4);
    if (invertPattern > 0.5) q_v = 1.0 - q_v;
    return q_v;
}
"""
    pass1 = field + r"""
vec4 aurea_main(vec2 q_uv) { return vec4(vec3(q_caustic(q_uv)), 1.0); }
"""
    final = ASP + COMBINE + MASK + r"""
vec4 aurea_main(vec2 q_uv) {
    vec4 q_bg = fx_straight(fx_src(q_uv));
    float q_rad = rayBlur * min(aurea.region.z, aurea.region.w) * 0.5;
    vec3 q_blur = sx_blur_aniso(fxa, q_uv, vec2(max(q_rad, 0.5)), 20).rgb;
    vec2 q_co = fx_uv(vec2(chromatic * 6.0, chromatic * 2.0));
    float q_r = textureLod(fxa, q_uv + q_co, 0.0).r;
    float q_b = textureLod(fxa, q_uv - q_co, 0.0).b;
    vec3 q_pat = vec3(mix(q_blur.r, q_r, 0.55), q_blur.g, mix(q_blur.b, q_b, 0.55));
    float q_v = q_pat.g;
    vec3 q_gen = mix(color0.rgb, color1.rgb, clamp(q_pat + offset0, vec3(0.0), vec3(1.0)));
    q_gen *= brightness1 * 2.0 * scaleLights;
    q_gen += color1.rgb * pow(q_v, 3.0) * glowBright * 0.8;
    q_gen *= 1.0 - shadowAmp * (1.0 - q_v) * 0.45;
    q_gen = max((q_gen - 0.18) * contrast + 0.18, vec3(0.0));
    q_gen = pow(q_gen, vec3(1.0 / max(gamma, 0.05)));
    q_gen = q_huesat(q_gen, hueShift, max(saturation, 0.0));
    vec3 q_bg_rgb = q_bg.rgb * bgBright;
    vec3 q_res = q_combine(q_bg_rgb, q_gen, bgCombine);
    q_res = mix(q_bg_rgb, q_res, causticOpacity / 100.0);
    float q_alpha = q_out_alpha(q_bg_alpha(q_bg.a));
    if (bgCombine < 0.5) q_alpha = q_out_alpha(1.0);
    vec3 q_out_rgb = mix(q_bg.rgb, q_res, q_mask_fac(q_uv));
    return sx_finish(vec4(max(q_out_rgb, vec3(0.0)), q_alpha), q_bg, q_uv);
}
"""
    presets = [
        ("Default", {}),
        ("Pool Floor", {"bgCombine": 0, "frequency": 4.0, "brightness1": 0.7, "color0": "#063A8C", "color1": "#DFF6FF"}),
        ("Deep Ocean", {"color0": "#021A4D", "color1": "#7AD8FF", "rayFocus": 22.0, "speed": 0.6, "bgCombine": 0}),
        ("Golden Shallows", {"color0": "#7A4A08", "color1": "#FFE9B0", "hueShift": 0.02, "bgCombine": 0, "frequency": 2.4}),
        ("Sharp Focus Web", {"rayFocus": 38.0, "rayDensity": 3, "complexity": 3.5, "rayBlur": 0.005}),
        ("Soft Dreamy", {"rayFocus": 6.0, "rayBlur": 0.09, "warpAmp": 1.2, "glowBright": 1.2}),
        ("Multiply Onto Skin", {"bgCombine": 1, "brightness1": 1.1, "color0": "#8CA8C8", "causticOpacity": 75.0}),
        ("Additive Sparkle", {"bgCombine": 2, "brightness1": 0.35, "color0": "#000000", "glowBright": 1.4}),
        ("Fine Detail", {"frequency": 7.0, "rayDensity": 4, "detailScale": 1.45, "complexity": 4.0}),
        ("Large Slow Cells", {"frequency": 1.4, "speed": 0.4, "warpAmp": 0.35}),
        ("Chromatic Prism", {"chromatic": 1.6, "rayFocus": 26.0, "saturation": 1.6}),
        ("Inverted Cells", {"invertPattern": True, "bgCombine": 0, "color0": "#E8F4FF", "color1": "#0A3A7A"}),
        ("Turquoise Lagoon", {"color0": "#046A6A", "color1": "#CFFFF2", "bgCombine": 0, "frequency": 3.6}),
        ("Frozen Still", {"speed": 0.0, "rayFocus": 20.0, "contrast": 1.3}),
    ]
    write_plugin("caustics", "S_Caustics", "Render",
                 "Simulates animated caustic light patterns like sunlight refracted onto a pool floor, composited over the source.",
                 params, presets,
                 [{"glsl": pass1, "scale": 0.5, "target": "fxa"},
                  {"glsl": final, "inputs": {"fxa": "fxa"}}], margin=96)

# ================================================================ Clouds
def clouds():
    params = [
        F("frequency", "Frequency", 2.0, 0.01, 20.0),
        F("freqRelX", "Frequency Rel X", 0.4, 0.01, 4.0),
        I("octaves", "Octaves", 8, 1, 10),
        F("seed", "Seed", 0.234, 0.0, 100.0),
        B("boilingMode", "Boiling Mode", False),
        F("boilDetails", "Boil Details", 0.55, 0.0, 1.0),
        F("boilSpeed", "Boil Speed", 1.0, -8.0, 8.0),
        P("shiftStart", "Shift Start", [0.0, 0.0]),
        P("shiftSpeed", "Shift Speed", [0.5, 0.0]),
        F("preScaleLights", "Pre Scale Lights", 1.0, 0.0, 8.0),
        F("preOffsetDarks", "Pre Offset Darks", 0.0, -4.0, 4.0),
        F("brightness1", "Brightness1", 1.0, 0.0, 8.0),
        C("color1", "Color1", "#FFFFFF"),
    ] + mid_params() + [
        C("color0", "Color0", "#000000"),
        F("offset0", "Offset0", 0.0, -4.0, 1.0),
        F("scaleLights", "Scale Lights", 1.0, 0.0, 8.0),
        F("offsetDarks", "Offset Darks", 0.0, -8.0, 2.0),
        F("hueShift", "Hue Shift", 0.0, -2.0, 2.0),
        F("saturation", "Saturation", 1.0, -2.0, 8.0),
        F("coverage", "Coverage", 0.5, 0.0, 1.0),
        F("density", "Density", 1.0, 0.0, 4.0),
        F("softness", "Softness", 0.45, 0.01, 1.0),
        F("warpAmp", "Warp Amp", 0.8, 0.0, 4.0),
        F("billow", "Billow", 0.35, 0.0, 1.0),
        A("sunAngle", "Sun Angle", 40),
        F("sunBright", "Sun Brightness", 0.7, 0.0, 4.0),
        C("shadowColor", "Shadow Color", "#5A6B84"),
        F("lacunarity", "Lacunarity", 2.03, 1.2, 3.5),
        F("gain", "Gain", 0.5, 0.1, 0.9),
        F("cloudOpacity", "Cloud Opacity (%)", 100.0, 0.0, 100.0),
        F("bgBright", "Bg Brightness", 1.0, 0.0, 4.0),
        E("combine", "Combine", ["Clouds Only", "Mult", "Add", "Screen", "Difference", "Overlay"], 0),
    ] + opacity_params() + mask_params() + finishing()
    # 13 + 6 + 21 + 2 + 4 + 14 = 60
    field = ASP + r"""
float q_cloud_density(vec2 q_uv) {
    float q_t = aurea.time.x;
    vec2 q_pos = q_p(q_uv);
    vec2 q_shift = shiftStart + shiftSpeed * q_t * 0.08;
    vec2 q_p2 = vec2((q_pos.x + q_shift.x) * freqRelX, q_pos.y + q_shift.y) * frequency
              + vec2(seed * 37.0, seed * 53.0);
    if (boilingMode > 0.5) {
        q_p2 += vec2(sin(q_t * boilSpeed * 0.35), cos(q_t * boilSpeed * 0.29))
              * boilDetails * 0.8;
    }
    vec2 q_warp = vec2(sx_fbm(q_p2 * 0.8 + vec2(3.1, 8.7), 4),
                       sx_fbm(q_p2 * 0.8 + vec2(9.2, 1.4), 4)) - 0.5;
    vec2 q_wp = q_p2 + q_warp * warpAmp * 1.6;
    float q_v = 0.0; float q_amp = 0.5; float q_norm = 0.0;
    vec2 q_pp = q_wp;
    int q_oct = int(floor(float(octaves) + 0.5));
    for (int q_i = 0; q_i < 10; ++q_i) {
        if (q_i >= q_oct) break;
        float q_n = fx_noise(q_pp);
        float q_b = 1.0 - abs(q_n * 2.0 - 1.0);
        q_v += q_amp * mix(q_n, q_b, billow);
        q_norm += q_amp;
        q_pp = q_pp * lacunarity + vec2(17.3, 9.1);
        q_amp *= gain * 2.0 * 0.5;
        q_amp = min(q_amp, 0.5);
    }
    q_v /= max(q_norm, 1e-5);
    q_v = q_v * preScaleLights + preOffsetDarks * 0.25;
    float q_thresh = 1.0 - coverage;
    float q_d = smoothstep(q_thresh - softness * 0.5, q_thresh + softness * 0.5, q_v);
    return clamp(pow(q_d, 1.0 / max(density, 0.05)), 0.0, 1.0);
}
"""
    pass1 = field + r"""
vec4 aurea_main(vec2 q_uv) {
    float q_d = q_cloud_density(q_uv);
    vec2 q_e = fx_uv(vec2(6.0));
    float q_dx = q_cloud_density(q_uv + vec2(q_e.x, 0.0)) - q_d;
    float q_dy = q_cloud_density(q_uv + vec2(0.0, q_e.y)) - q_d;
    return vec4(q_d, clamp(q_dx * 4.0 + 0.5, 0.0, 1.0), clamp(q_dy * 4.0 + 0.5, 0.0, 1.0), 1.0);
}
"""
    final = ASP + COMBINE + MASK + ramp_glsl("color0", "color1") + r"""
vec4 aurea_main(vec2 q_uv) {
    vec4 q_bg = fx_straight(fx_src(q_uv));
    vec4 q_f = textureLod(fxa, q_uv, 0.0);
    float q_d = clamp(q_f.r * scaleLights + offsetDarks * 0.12 + offset0 * 0.2, 0.0, 1.0);
    vec2 q_grad = (q_f.gb - 0.5) * 2.0;
    vec2 q_sun = vec2(sin(sunAngle), -cos(sunAngle));
    float q_shade = clamp(0.72 + dot(q_grad, q_sun) * sunBright * 1.4, 0.15, 1.8);
    vec3 q_ramp = q_ramp(q_d);
    float q_shadow_band = (1.0 - q_d) * smoothstep(0.0, 0.4, q_d);
    vec3 q_gen = mix(q_ramp, shadowColor.rgb * max(brightness1, 0.001), q_shadow_band * 0.75);
    q_gen *= brightness1 * mix(1.0, q_shade, clamp(q_d * 1.5, 0.0, 1.0));
    q_gen = q_huesat(q_gen, hueShift, max(saturation, 0.0));
    vec3 q_bg_rgb = q_bg.rgb * bgBright;
    vec3 q_res = q_combine(q_bg_rgb, q_gen, combine);
    q_res = mix(q_bg_rgb, q_res, cloudOpacity / 100.0);
    float q_alpha = q_out_alpha(q_bg_alpha(q_bg.a));
    if (combine < 0.5) q_alpha = q_out_alpha(1.0);
    vec3 q_out_rgb = mix(q_bg.rgb, q_res, q_mask_fac(q_uv));
    return sx_finish(vec4(max(q_out_rgb, vec3(0.0)), q_alpha), q_bg, q_uv);
}
"""
    presets = [
        ("Default", {}),
        ("Blue Sky Cumulus", {"color0": "#2E6BD8", "color1": "#FFFFFF", "shadowColor": "#7A93B8", "coverage": 0.55, "midEn1": True, "midColor1": "#A8C8F0"}),
        ("Sunset Clouds", {"color0": "#2A1A4D", "color1": "#FFD9A0", "shadowColor": "#8C4A6B", "sunAngle": 75.0, "midEn2": True, "midColor2": "#FF7A59"}),
        ("Storm Front", {"color0": "#14181F", "color1": "#9AA7B8", "shadowColor": "#232B38", "coverage": 0.8, "density": 1.6, "frequency": 2.8}),
        ("Wispy Cirrus", {"coverage": 0.32, "softness": 0.85, "freqRelX": 0.16, "frequency": 3.0, "warpAmp": 1.6, "color0": "#3A7BD5"}),
        ("Boiling Psyko", {"boilingMode": True, "boilSpeed": 1.6, "hueShift": 0.12, "saturation": 1.8, "color0": "#1A0533", "color1": "#FFB0E8", "shadowColor": "#3D1A6B"}),
        ("Fog Bank", {"coverage": 0.85, "softness": 0.95, "frequency": 1.2, "color0": "#8A97A5", "color1": "#F2F5F8", "shadowColor": "#6B7885", "sunBright": 0.2}),
        ("Smoke Plume", {"color0": "#0D0D10", "color1": "#C8C8CC", "shadowColor": "#2A2A30", "billow": 0.8, "warpAmp": 1.4, "shiftSpeed": [0.0, -0.6]}),
        ("Cotton Candy", {"color0": "#7AD8FF", "color1": "#FFF0F8", "shadowColor": "#FF9AD5", "midEn1": True, "midColor1": "#FFC2E8", "coverage": 0.6}),
        ("Multiply Texture", {"combine": 1, "cloudOpacity": 70.0, "coverage": 0.65}),
        ("Screen Over Photo", {"combine": 3, "color0": "#000000", "cloudOpacity": 80.0, "coverage": 0.45}),
        ("Fine Fractal", {"frequency": 5.0, "octaves": 10, "coverage": 0.55, "billow": 0.15}),
        ("Golden Dawn", {"color0": "#3D2A6B", "color1": "#FFE9B8", "shadowColor": "#7A4A7A", "sunBright": 1.4, "sunAngle": 65.0}),
        ("Night Clouds", {"color0": "#050A18", "color1": "#8CA8D8", "shadowColor": "#101A30", "brightness1": 0.8, "coverage": 0.5}),
    ]
    write_plugin("clouds", "S_Clouds", "Render",
                 "Generates a procedural fractal cloud texture with domain warping and sun shading, optionally combined with the background.",
                 params, presets,
                 [{"glsl": pass1, "scale": 0.5, "target": "fxa"},
                  {"glsl": final, "inputs": {"fxa": "fxa"}}], margin=64)

# ================================================================ Gradient
def gradient():
    params = [
        P("startPoint", "Start", [0.5, 0.1648]),
        P("endPoint", "End", [0.5, 0.8353]),
        F("preScaleLights", "Pre Scale Lights", 1.0, 0.0, 8.0),
        F("preOffsetDarks", "Pre Offset Darks", 0.0, -4.0, 4.0),
        C("startColor", "Start Color", "#FFFFFF"),
    ] + mid_params(pos=True) + [
        C("endColor", "End Color", "#000000"),
        F("scaleLights", "Scale Lights", 1.0, 0.0, 8.0),
        F("offsetDarks", "Offset Darks", 0.0, -8.0, 2.0),
        F("hueShift", "Hue Shift", 0.0, -2.0, 2.0),
        F("saturation", "Saturation", 1.0, -2.0, 8.0),
        B("swapColors", "Swap Colors", False),
        F("brightness", "Brightness", 1.0, 0.0, 8.0),
        F("addNoise", "Add Noise", 0.0, 0.0, 2.0),
        F("smoothCurve", "Smooth Curve", 0.0, 0.0, 1.0),
        E("shape", "Shape", ["Linear", "Radial", "Conical", "Reflected", "Diamond", "Square", "Spiral"], 0),
        F("repeatCount", "Repeat", 1.0, 0.1, 32.0),
        B("mirrorRepeat", "Mirror Repeat", False),
        A("rotateAngle", "Rotate", 0),
        F("warpAmp", "Warp Amp", 0.0, 0.0, 2.0),
        F("warpFreq", "Warp Freq", 2.0, 0.1, 20.0),
        F("warpSpeed", "Warp Speed", 0.5, -8.0, 8.0),
        I("posterize", "Posterize Steps", 0, 0, 64),
        F("gradientOpacity", "Gradient Opacity (%)", 100.0, 0.0, 100.0),
        F("bgBright", "Bg Brightness", 1.0, 0.0, 4.0),
        E("combine", "Combine", ["Grad Only", "Mult", "Add", "Screen", "Difference", "Overlay"], 0),
    ] + opacity_params() + mask_params() + finishing()
    glsl = ASP + COMBINE + MASK + ramp_glsl("startColor", "endColor", has_pos=True) + r"""
vec4 aurea_main(vec2 q_uv) {
    vec4 q_bg = fx_straight(fx_src(q_uv));
    vec2 q_pos = q_p(q_uv);
    vec2 q_a = q_pt(startPoint);
    vec2 q_b = q_pt(endPoint);
    vec2 q_ab = q_b - q_a;
    float q_len = max(length(q_ab), 1e-5);
    vec2 q_dir = q_ab / q_len;
    vec2 q_rel = fx_rot(q_pos - q_a, -rotateAngle);
    float q_t;
    int q_shape = int(floor(shape + 0.5));
    if (q_shape == 1) q_t = length(q_rel) / q_len;
    else if (q_shape == 2) {
        float q_ang = atan(q_rel.y, q_rel.x) - atan(q_dir.y, q_dir.x);
        q_t = fract(q_ang / 6.2831853 + 0.5);
    } else if (q_shape == 3) q_t = abs(dot(q_pos - q_a, q_dir)) / q_len;
    else if (q_shape == 4) q_t = (abs(q_rel.x) + abs(q_rel.y)) / q_len;
    else if (q_shape == 5) q_t = max(abs(q_rel.x), abs(q_rel.y)) / q_len * 1.4142;
    else if (q_shape == 6) {
        float q_ang = atan(q_rel.y, q_rel.x);
        q_t = length(q_rel) / q_len + q_ang / 6.2831853;
    } else q_t = dot(q_pos - q_a, q_dir) / q_len;
    if (warpAmp > 0.001) {
        q_t += (sx_fbm(q_pos * warpFreq * 2.0 + vec2(aurea.time.x * warpSpeed * 0.15, 0.0), 4) - 0.5)
               * warpAmp * 0.6;
    }
    q_t = q_t * preScaleLights + preOffsetDarks * 0.2;
    float q_rep = q_t * repeatCount;
    if (mirrorRepeat > 0.5) q_rep = abs(fract(q_rep * 0.5) * 2.0 - 1.0);
    else if (repeatCount > 1.001) q_rep = fract(q_rep);
    q_t = clamp(q_rep, 0.0, 1.0);
    q_t = mix(q_t, q_soft01(q_t), smoothCurve);
    if (posterize > 0.5) {
        float q_steps = floor(float(posterize) + 0.5);
        q_t = floor(q_t * q_steps) / max(q_steps - 1.0, 1.0);
        q_t = clamp(q_t, 0.0, 1.0);
    }
    if (swapColors > 0.5) q_t = 1.0 - q_t;
    vec3 q_gen = q_ramp(q_t) * brightness * scaleLights + offsetDarks * 0.06;
    q_gen = q_huesat(max(q_gen, vec3(0.0)), hueShift, max(saturation, 0.0));
    if (addNoise > 0.001) {
        float q_n = fx_hash(floor(fx_px(q_uv))) - 0.5;
        q_gen += q_n * addNoise * 0.08;
    }
    vec3 q_bg_rgb = q_bg.rgb * bgBright;
    vec3 q_res = q_combine(q_bg_rgb, q_gen, combine);
    q_res = mix(q_bg_rgb, q_res, gradientOpacity / 100.0);
    float q_alpha = q_out_alpha(q_bg_alpha(q_bg.a));
    if (combine < 0.5) q_alpha = q_out_alpha(1.0);
    vec3 q_out_rgb = mix(q_bg.rgb, q_res, q_mask_fac(q_uv));
    return sx_finish(vec4(max(q_out_rgb, vec3(0.0)), q_alpha), q_bg, q_uv);
}
"""
    presets = [
        ("Default", {}),
        ("Sunset Ramp", {"startColor": "#FFD76A", "midEn1": True, "midColor1": "#FF7A59", "midEn2": True, "midColor2": "#B83A6B", "endColor": "#1A1A4D"}),
        ("Ocean Depth", {"startColor": "#7AD8FF", "midEn2": True, "midColor2": "#1A6BC8", "endColor": "#021A3D"}),
        ("Radial Spotlight", {"shape": 1, "startPoint": [0.5, 0.5], "endPoint": [0.5, 0.95], "startColor": "#FFF6E0", "endColor": "#201408"}),
        ("Conical Rainbow", {"shape": 2, "startPoint": [0.5, 0.5], "startColor": "#FF4040", "midEn1": True, "midColor1": "#FFD740", "midEn2": True, "midColor2": "#40C8FF", "midEn3": True, "midColor3": "#B040FF", "endColor": "#FF4040"}),
        ("Reflected Bands", {"shape": 3, "repeatCount": 3.0, "mirrorRepeat": True, "startColor": "#F2F2F2", "endColor": "#303038"}),
        ("Diamond Neon", {"shape": 4, "startPoint": [0.5, 0.5], "startColor": "#00F0FF", "endColor": "#12002E", "midEn2": True, "midColor2": "#FF2E9A"}),
        ("Square Tunnel", {"shape": 5, "startPoint": [0.5, 0.5], "repeatCount": 4.0, "startColor": "#FFFFFF", "endColor": "#000000"}),
        ("Spiral Hypno", {"shape": 6, "startPoint": [0.5, 0.5], "repeatCount": 2.0, "startColor": "#FFE9B8", "endColor": "#3D1A6B"}),
        ("Warped Aurora", {"warpAmp": 0.9, "warpFreq": 1.6, "startColor": "#0A2A1A", "midEn1": True, "midColor1": "#2EFF9A", "midEn2": True, "midColor2": "#2E7AFF", "endColor": "#050510"}),
        ("Posterized Print", {"posterize": 6, "startColor": "#F5E9D0", "endColor": "#8C2A1A", "addNoise": 0.4}),
        ("Diagonal Duotone", {"startPoint": [0.05, 0.05], "endPoint": [0.95, 0.95], "startColor": "#FFE45C", "endColor": "#1A3AB8", "smoothCurve": 0.6}),
        ("Multiply Vignette Tint", {"combine": 1, "shape": 1, "startPoint": [0.5, 0.5], "startColor": "#FFFFFF", "endColor": "#404858", "gradientOpacity": 85.0}),
        ("Dithered Studio", {"startColor": "#E8ECF2", "endColor": "#5A6474", "addNoise": 1.2, "smoothCurve": 0.8}),
    ]
    write_plugin("gradient", "S_Gradient", "Render",
                 "Makes a smooth multi-stop colour gradient between Start and End points, optionally combined with the background.",
                 params, presets, [{"glsl": glsl}], margin=64)

# ================================================================ Grid
def grid():
    params = [
        P("boxes", "Boxes", [24.0, 16.0]),
        F("gridSize", "Grid Size", 1.0, 0.05, 8.0),
        F("gridSizeX", "Grid Size X", 1.0, 0.05, 8.0),
        F("gridSizeY", "Grid Size Y", 0.75, 0.05, 8.0),
        P("shift", "Shift", [0.0, 0.0]),
        F("lineWidth", "Line Width", 1.16, 0.0, 16.0),
        F("hLineRelWidth", "H Line Rel Width", 1.0, 0.0, 8.0),
        F("vLineRelWidth", "V Line Rel Width", 1.0, 0.0, 8.0),
        I("majorSpacing", "Major Line Spacing", 4, 0, 32),
        F("majorLineWidth", "Major Line Width", 2.5, 1.0, 16.0),
        F("brightness", "Brightness", 1.0, 0.0, 8.0),
        C("gridColor", "Color", "#FFFFFF"),
        C("majorColor", "Major Line Color", "#FFFFFF"),
        F("gridOpacity", "Grid Opacity", 1.0, 0.0, 2.0),
        F("latitude", "Latitude (deg)", 0.0, -89.0, 89.0),
        F("swing", "Swing (deg)", 0.0, -89.0, 89.0),
        F("roll", "Roll (deg)", 0.0, -360.0, 360.0),
        F("zDist", "Z Dist", 1.0, 0.05, 8.0),
        F("teleLensWidth", "Tele Lens Width", 1.0, 0.1, 8.0),
        E("lineStyle", "Line Style", ["Lines", "Dots", "Crosses", "Dashed"], 0),
        F("dashLength", "Dash Length", 0.55, 0.05, 1.0),
        F("glowBright", "Glow Brightness", 0.45, 0.0, 4.0),
        F("glowWidth", "Glow Width", 0.3, 0.0, 2.0),
        C("glowColor", "Glow Color", "#9FD0FF"),
        F("fadeDistance", "Fade Distance", 0.0, 0.0, 4.0),
        F("cellFill", "Cell Fill", 0.0, 0.0, 1.0),
        C("fillColor", "Fill Color", "#0A1A33"),
        F("checkerAmp", "Checker Amp", 0.0, 0.0, 1.0),
        F("bgBright", "Bg Brightness", 1.0, 0.0, 4.0),
        E("combine", "Combine", ["Over", "Exclusion", "Grid Only"], 0),
        E("opacityMode", "Opacity", ["All Opaque", "Normal", "As Premult"], 1),
    ] + mask_params() + finishing()
    # 31 + 4 + 14 = 49 -> need 1 more
    params.insert(28, F("scrollSpeed", "Scroll Speed", 0.0, -4.0, 4.0))
    field = ASP + r"""
vec4 q_grid_field(vec2 q_uv) {
    vec2 q_pos = q_p(q_uv) - vec2(shift.x * q_asp(), shift.y);
    q_pos = fx_rot(q_pos, -radians(roll));
    float q_lat = radians(latitude);
    float q_swg = radians(swing);
    float q_persp = 1.0 + (q_pos.y * sin(q_lat) + q_pos.x * sin(q_swg)) / max(zDist, 0.05) * 0.9;
    q_persp = max(q_persp, 0.08);
    vec2 q_plane = vec2(q_pos.x / max(cos(q_swg), 0.08), q_pos.y / max(cos(q_lat), 0.08)) / q_persp;
    q_plane *= teleLensWidth;
    q_plane.y += aurea.time.x * scrollSpeed * 0.12;
    vec2 q_boxes = max(boxes, vec2(1.0));
    vec2 q_cell = q_plane * q_boxes / max(vec2(gridSize * gridSizeX, gridSize * gridSizeY), vec2(0.001))
                + q_boxes * 0.5;
    vec2 q_f = abs(fract(q_cell) - 0.5);
    vec2 q_aa = vec2(1.6) / max(aurea.region.zw, vec2(1.0)) * q_boxes / max(q_persp, 0.2);
    float q_lw = lineWidth * 0.012;
    float q_line_x = 1.0 - smoothstep(q_lw * vLineRelWidth, q_lw * vLineRelWidth + q_aa.x * 2.0, 0.5 - q_f.x);
    float q_line_y = 1.0 - smoothstep(q_lw * hLineRelWidth, q_lw * hLineRelWidth + q_aa.y * 2.0, 0.5 - q_f.y);
    float q_major = 0.0;
    if (majorSpacing > 0.5) {
        vec2 q_mf = abs(fract(q_cell / float(majorSpacing)) - 0.5) * float(majorSpacing);
        float q_mlw = q_lw * majorLineWidth;
        float q_mx = 1.0 - smoothstep(q_mlw, q_mlw + q_aa.x * 2.0, float(majorSpacing) * 0.5 - q_mf.x);
        float q_my = 1.0 - smoothstep(q_mlw, q_mlw + q_aa.y * 2.0, float(majorSpacing) * 0.5 - q_mf.y);
        q_major = max(q_mx, q_my);
    }
    int q_style = int(floor(lineStyle + 0.5));
    float q_lines = max(q_line_x, q_line_y);
    if (q_style == 1) {
        vec2 q_c = fract(q_cell) - 0.5;
        q_lines = smoothstep(0.16 + q_lw * 2.0, 0.10, length(q_c));
        q_major *= q_lines;
    } else if (q_style == 2) {
        float q_cross = max(q_line_x * smoothstep(0.30, 0.22, q_f.y),
                            q_line_y * smoothstep(0.30, 0.22, q_f.x));
        q_lines = q_cross;
    } else if (q_style == 3) {
        float q_dash_x = step(fract(q_cell.y), dashLength);
        float q_dash_y = step(fract(q_cell.x), dashLength);
        q_lines = max(q_line_x * q_dash_x, q_line_y * q_dash_y);
    }
    float q_fade = 1.0;
    if (fadeDistance > 0.001) {
        q_fade = exp(-length(q_plane) * fadeDistance * 1.6);
    }
    float q_checker = mod(floor(q_cell.x) + floor(q_cell.y), 2.0);
    vec3 q_col = mix(gridColor.rgb, majorColor.rgb, q_major) * brightness;
    float q_alpha = clamp(max(q_lines, q_major) * gridOpacity, 0.0, 1.0) * q_fade;
    vec3 q_fill = fillColor.rgb * (cellFill + checkerAmp * q_checker * 0.6) * q_fade;
    return vec4(q_col * q_alpha + q_fill, q_alpha);
}
"""
    pass1 = field + r"""
vec4 aurea_main(vec2 q_uv) { return q_grid_field(q_uv); }
"""
    final = ASP + MASK + r"""
vec4 aurea_main(vec2 q_uv) {
    vec4 q_bg = fx_straight(fx_src(q_uv));
    vec4 q_grid = textureLod(fxa, q_uv, 0.0);
    float q_rad = glowWidth * min(aurea.region.z, aurea.region.w) * 0.14;
    vec4 q_glow = sx_blur_aniso(fxa, q_uv, vec2(max(q_rad, 1.0)), 20);
    vec3 q_bg_rgb = q_bg.rgb * bgBright;
    int q_comb = int(floor(combine + 0.5));
    vec3 q_res;
    vec3 q_glow_rgb = glowColor.rgb * q_glow.a * glowBright * 0.7;
    if (q_comb == 2) q_res = q_grid.rgb + q_glow_rgb;
    else if (q_comb == 1) {
        vec3 q_ex = abs(q_bg_rgb - clamp(q_grid.rgb, vec3(0.0), vec3(1.0)));
        q_res = mix(q_bg_rgb, q_ex, clamp(q_grid.a, 0.0, 1.0)) + q_glow_rgb;
    } else {
        q_res = mix(q_bg_rgb + q_glow_rgb, max(q_grid.rgb, q_glow_rgb), clamp(q_grid.a, 0.0, 1.0));
    }
    float q_alpha = (opacityMode < 0.5) ? 1.0 : clamp(q_bg.a + q_grid.a, 0.0, 1.0);
    if (q_comb == 2 && opacityMode > 0.5) q_alpha = clamp(q_grid.a + q_glow.a * 0.5, 0.0, 1.0);
    vec3 q_out_rgb = mix(q_bg.rgb, q_res, q_mask_fac(q_uv));
    return sx_finish(vec4(max(q_out_rgb, vec3(0.0)), q_alpha), q_bg, q_uv);
}
"""
    presets = [
        ("Default", {}),
        ("Retro Synth Floor", {"latitude": 62.0, "gridColor": "#FF2E9A", "majorColor": "#FF7AD9", "glowColor": "#FF2E9A", "glowBright": 1.4, "combine": 2, "boxes": [32.0, 24.0], "scrollSpeed": 0.7, "fadeDistance": 0.55}),
        ("Blueprint", {"combine": 2, "cellFill": 0.85, "fillColor": "#0A2A5C", "gridColor": "#7AB8FF", "majorColor": "#D8ECFF", "boxes": [20.0, 14.0]}),
        ("Graph Paper", {"boxes": [40.0, 28.0], "lineWidth": 0.7, "gridColor": "#9AB8D8", "majorColor": "#4A7AB8", "glowBright": 0.0}),
        ("Neon Tron", {"combine": 2, "gridColor": "#00F0FF", "majorColor": "#B0FFFF", "glowBright": 1.6, "glowColor": "#00C8FF", "latitude": 38.0, "swing": 18.0}),
        ("Dot Matrix", {"lineStyle": 1, "boxes": [36.0, 24.0], "gridColor": "#FFE45C", "combine": 2, "glowBright": 0.8, "glowColor": "#FFB020"}),
        ("Crosshair HUD", {"lineStyle": 2, "boxes": [12.0, 8.0], "gridColor": "#5CFF9A", "majorColor": "#D8FFE8", "glowBright": 0.7, "glowColor": "#2EFF7A"}),
        ("Dashed Construction", {"lineStyle": 3, "dashLength": 0.45, "gridColor": "#FFB020", "boxes": [16.0, 12.0]}),
        ("Checker Floor", {"latitude": 55.0, "checkerAmp": 0.9, "cellFill": 0.25, "fillColor": "#202028", "boxes": [16.0, 16.0], "fadeDistance": 0.4}),
        ("Tilted Plane", {"latitude": -42.0, "swing": -24.0, "roll": 8.0, "zDist": 0.7, "gridColor": "#C8B0FF", "combine": 2}),
        ("Fine Mesh", {"boxes": [72.0, 48.0], "lineWidth": 0.55, "majorSpacing": 8, "glowBright": 0.15}),
        ("Bold Major Lines", {"boxes": [10.0, 7.0], "lineWidth": 1.6, "majorLineWidth": 4.5, "majorColor": "#FF4040", "gridColor": "#E8E8E8"}),
        ("Exclusion Invert", {"combine": 1, "boxes": [18.0, 12.0], "lineWidth": 2.2}),
        ("Scrolling Tunnel", {"latitude": 70.0, "scrollSpeed": 1.4, "fadeDistance": 0.8, "gridColor": "#7AE0FF", "combine": 2, "glowBright": 1.1}),
    ]
    write_plugin("grid", "S_Grid", "Render",
                 "Generates a perspective-capable grid of lines with major lines and glow, combined with the background.",
                 params, presets,
                 [{"glsl": pass1, "target": "fxa"},
                  {"glsl": final, "inputs": {"fxa": "fxa"}}], margin=160)

# ================================================================ TexturePlasma
def texture_plasma():
    params = [
        F("noiseFreq", "Noise Frequency", 1.2, 0.01, 20.0),
        F("noiseFreqRelX", "Noise Freq Rel X", 1.0, 0.01, 4.0),
        I("noiseOctaves", "Noise Octaves", 4, 1, 10),
        F("noiseSeed", "Noise Seed", 0.12, 0.0, 100.0),
        P("addGrad", "Add Grad", [0.1, 0.0]),
        F("layers", "Layers", 4.5, 0.0, 24.0),
        F("threshold", "Threshold", 0.5, 0.0, 4.0),
        P("shift", "Shift", [0.0, 0.0]),
        F("phaseStart", "Phase Start", 0.0, -16.0, 16.0),
        F("phaseSpeed", "Phase Speed", 1.0, -8.0, 8.0),
        F("brightness", "Brightness", 1.0, 0.0, 8.0),
        C("plasmaColor", "Color", "#FFFFFF"),
        C("deepColor", "Deep Color", "#0A1A6B"),
        C("midRampColor", "Mid Ramp Color", "#1A9AFF"),
        C("hotColor", "Hot Color", "#FFFFFF"),
        F("warpAmp", "Warp Amp", 0.9, 0.0, 4.0),
        F("filamentSharp", "Filament Sharpness", 2.2, 0.1, 12.0),
        F("contrast", "Contrast", 1.0, 0.0, 4.0),
        F("gamma", "Gamma", 1.0, 0.1, 5.0),
        F("hueShift", "Hue Shift", 0.0, -2.0, 2.0),
        F("saturation", "Saturation", 1.0, -2.0, 8.0),
        B("invertPattern", "Invert Pattern", False),
        F("boilSpeed", "Boil Speed", 0.35, -4.0, 4.0),
        F("detailAmp", "Detail Amp", 0.5, 0.0, 2.0),
        F("glowBright", "Glow Brightness", 3.0, 0.0, 12.0),
        C("glowColor", "Glow Color", "#99CCFF"),
        F("glowWidth", "Glow Width", 1.0, 0.0, 4.0),
        F("glowWidthRed", "Glow Width Red", 0.6, 0.0, 4.0),
        F("glowWidthGrn", "Glow Width Grn", 1.2, 0.0, 4.0),
        F("glowWidthBlue", "Glow Width Blue", 1.8, 0.0, 4.0),
        F("bgBright", "Bg Brightness", 1.0, 0.0, 4.0),
        E("combine", "Combine", COMBINE_OPTS, 0),
    ] + opacity_params() + mask_params() + finishing()
    field = ASP + r"""
vec3 q_plasma(vec2 q_uv) {
    vec2 q_pos = q_p(q_uv) + vec2(shift.x * q_asp(), shift.y);
    float q_t = aurea.time.x;
    vec2 q_p2 = vec2(q_pos.x * noiseFreqRelX, q_pos.y) * noiseFreq * 2.2
              + vec2(noiseSeed * 43.0, noiseSeed * 29.0);
    vec2 q_warp = vec2(sx_fbm(q_p2 * 0.9 + vec2(q_t * boilSpeed * 0.13, 4.2), 4),
                       sx_fbm(q_p2 * 0.9 + vec2(8.8, -q_t * boilSpeed * 0.11), 4)) - 0.5;
    vec2 q_wp = q_p2 + q_warp * warpAmp * 2.0;
    int q_oct = int(floor(float(noiseOctaves) + 0.5));
    float q_n = sx_fbm(q_wp, q_oct);
    float q_detail = sx_fbm(q_wp * 3.1 + vec2(5.5), 3);
    float q_phase = q_n * layers + dot(q_pos, addGrad * 4.0)
                  + phaseStart + q_t * phaseSpeed * 0.45
                  + (q_detail - 0.5) * detailAmp;
    float q_wave = sin(q_phase * 6.2831853);
    float q_fil = pow(clamp(1.0 - abs(q_wave), 0.0, 1.0), filamentSharp);
    float q_body = clamp(0.5 + q_wave * 0.5, 0.0, 1.0);
    float q_v = clamp(q_body * 0.45 + q_fil * 1.15 - threshold * 0.22, 0.0, 1.6);
    if (invertPattern > 0.5) q_v = clamp(1.1 - q_v, 0.0, 1.6);
    vec3 q_col = (q_v < 0.55) ? mix(deepColor.rgb, midRampColor.rgb, q_soft01(q_v / 0.55))
                              : mix(midRampColor.rgb, hotColor.rgb, q_soft01((q_v - 0.55) / 0.65));
    q_col *= brightness * plasmaColor.rgb;
    q_col = max((q_col - 0.18) * contrast + 0.18, vec3(0.0));
    q_col = pow(q_col, vec3(1.0 / max(gamma, 0.05)));
    q_col = q_huesat(q_col, hueShift, max(saturation, 0.0));
    return q_col;
}
"""
    pass1 = field + r"""
vec4 aurea_main(vec2 q_uv) { return vec4(q_plasma(q_uv), 1.0); }
"""
    final = ASP + COMBINE + MASK + r"""
vec4 aurea_main(vec2 q_uv) {
    vec4 q_bg = fx_straight(fx_src(q_uv));
    vec3 q_gen = textureLod(fxa, q_uv, 0.0).rgb;
    float q_base_rad = glowWidth * min(aurea.region.z, aurea.region.w) * 0.10;
    vec3 q_blur_r = sx_blur_aniso(fxa, q_uv, vec2(max(q_base_rad * glowWidthRed, 1.0)), 16).rgb;
    vec3 q_blur_g = sx_blur_aniso(fxa, q_uv, vec2(max(q_base_rad * glowWidthGrn, 1.0)), 16).rgb;
    vec3 q_blur_b = sx_blur_aniso(fxa, q_uv, vec2(max(q_base_rad * glowWidthBlue, 1.0)), 16).rgb;
    vec3 q_glow = vec3(q_blur_r.r, q_blur_g.g, q_blur_b.b);
    q_gen += glowColor.rgb * sx_thresh(q_glow, 0.28, vec3(0.0), 0.35) * glowBright * 0.35;
    vec3 q_bg_rgb = q_bg.rgb * bgBright;
    vec3 q_res = q_combine(q_bg_rgb, q_gen, combine);
    float q_alpha = q_out_alpha(q_bg_alpha(q_bg.a));
    if (combine < 0.5) q_alpha = q_out_alpha(1.0);
    vec3 q_out_rgb = mix(q_bg.rgb, q_res, q_mask_fac(q_uv));
    return sx_finish(vec4(max(q_out_rgb, vec3(0.0)), q_alpha), q_bg, q_uv);
}
"""
    presets = [
        ("Default", {}),
        ("Electric Blue", {"layers": 6.0, "filamentSharp": 3.4, "glowBright": 4.0, "deepColor": "#020A33"}),
        ("Solar Plasma", {"deepColor": "#4D0A02", "midRampColor": "#FF6A1A", "hotColor": "#FFF3C8", "glowColor": "#FFB36B", "layers": 3.6}),
        ("Toxic Green", {"deepColor": "#02260A", "midRampColor": "#1AE85C", "hotColor": "#EFFFF2", "glowColor": "#7AFFB0"}),
        ("Ultraviolet", {"deepColor": "#160233", "midRampColor": "#7A2EFF", "hotColor": "#F2E8FF", "glowColor": "#B07AFF", "layers": 5.5}),
        ("Blood Energy", {"deepColor": "#260202", "midRampColor": "#C81A1A", "hotColor": "#FFE8D8", "glowColor": "#FF5C4A"}),
        ("Soft Nebula", {"filamentSharp": 0.8, "layers": 2.4, "warpAmp": 1.7, "glowBright": 1.6, "phaseSpeed": 0.4}),
        ("Fine Filaments", {"noiseFreq": 2.4, "layers": 9.0, "filamentSharp": 5.0, "detailAmp": 0.9}),
        ("Screen Over Photo", {"combine": 3, "deepColor": "#000000", "brightness": 0.85}),
        ("Additive Energy", {"combine": 2, "deepColor": "#000000", "glowBright": 3.6}),
        ("Frozen Marble", {"phaseSpeed": 0.0, "boilSpeed": 0.0, "layers": 3.2, "deepColor": "#101820", "midRampColor": "#8CA8C8", "hotColor": "#FFFFFF"}),
        ("Inverted Plasma", {"invertPattern": True, "deepColor": "#E8F2FF", "midRampColor": "#4A7AB8", "hotColor": "#0A1A33"}),
        ("Rainbow Phase", {"hueShift": 0.22, "saturation": 1.9, "layers": 7.0, "phaseSpeed": 1.8}),
        ("Dense Reactor", {"noiseFreq": 0.8, "layers": 8.0, "threshold": 0.25, "brightness": 1.35, "glowBright": 4.5}),
    ]
    write_plugin("texture-plasma", "S_TexturePlasma", "Render",
                 "Creates an abstract electrical plasma texture with undulating glowing filaments, optionally combined with the background.",
                 params, presets,
                 [{"glsl": pass1, "target": "fxa"},
                  {"glsl": final, "inputs": {"fxa": "fxa"}}], margin=192)

# ================================================================ TextureSpots
def texture_spots():
    params = [
        F("frequency", "Frequency", 8.0, 0.1, 40.0),
        F("spotRadius", "Radius", 1.0, 0.0, 2.0),
        F("seed", "Seed", 0.23, 0.0, 100.0),
        F("randWarpAmp", "Rand Warp Amp", 0.2, 0.0, 4.0),
        F("randWarpFreq", "Rand Warp Freq", 1.0, 0.01, 20.0),
        P("shift", "Shift", [0.0, 0.0]),
        P("warpStart", "Warp Start", [0.0, 0.0]),
        P("warpSpeed", "Warp Speed", [0.5, 0.0]),
        F("preScaleLights", "Pre Scale Lights", 1.0, 0.0, 8.0),
        F("preOffsetDarks", "Pre Offset Darks", 0.0, -4.0, 4.0),
        F("brightness1", "Brightness1", 1.0, 0.0, 8.0),
        C("color1", "Color1", "#FFFFFF"),
    ] + mid_params() + [
        C("color0", "Color0", "#000000"),
        F("offset0", "Offset0", 0.0, -4.0, 1.0),
        F("scaleLights", "Scale Lights", 1.0, 0.0, 8.0),
        F("offsetDarks", "Offset Darks", 0.0, -8.0, 2.0),
        F("hueShift", "Hue Shift", 0.0, -2.0, 2.0),
        F("saturation", "Saturation", 1.0, -2.0, 8.0),
        B("invertPattern", "Invert", False),
        E("spotShape", "Spot Shape", ["Round", "Ellipse", "Ring", "Soft Blob", "Star"], 0),
        F("sizeVary", "Size Variation", 0.45, 0.0, 1.0),
        F("brightVary", "Brightness Variation", 0.35, 0.0, 1.0),
        F("hueVary", "Hue Variation", 0.0, 0.0, 1.0),
        F("edgeSoftness", "Edge Softness", 0.18, 0.01, 1.0),
        F("ringWidth", "Ring Width", 0.28, 0.02, 1.0),
        F("cellJitter", "Cell Jitter", 0.85, 0.0, 1.0),
        A("rotateAngle", "Rotate", 0),
        F("glowBright", "Glow Brightness", 0.35, 0.0, 4.0),
        F("spotsOpacity", "Spots Opacity (%)", 100.0, 0.0, 100.0),
        F("bgBright", "Bg Brightness", 1.0, 0.0, 4.0),
        E("combine", "Combine", COMBINE_OPTS, 0),
    ] + opacity_params() + mask_params() + finishing()
    # 12 + 6 + 22 + 2 + 4 + 14 = 60
    field = ASP + r"""
vec3 q_spots(vec2 q_uv) {
    vec2 q_pos = q_p(q_uv) + vec2(shift.x * q_asp(), shift.y);
    q_pos = fx_rot(q_pos, -rotateAngle);
    float q_t = aurea.time.x;
    vec2 q_warp_off = warpStart + warpSpeed * q_t * 0.08;
    vec2 q_warp = vec2(sx_fbm(q_pos * randWarpFreq * 2.0 + q_warp_off + vec2(seed * 31.0), 4),
                       sx_fbm(q_pos * randWarpFreq * 2.0 + q_warp_off + vec2(6.4, seed * 17.0), 4)) - 0.5;
    vec2 q_wp = q_pos + q_warp * randWarpAmp * 0.55;
    vec2 q_cell_p = q_wp * frequency + vec2(seed * 47.0);
    vec2 q_i = floor(q_cell_p);
    vec2 q_f = fract(q_cell_p);
    float q_best = 8.0; vec2 q_best_id = vec2(0.0); vec2 q_best_r = vec2(0.0);
    for (int q_y = -1; q_y <= 1; ++q_y) {
        for (int q_x = -1; q_x <= 1; ++q_x) {
            vec2 q_g = vec2(float(q_x), float(q_y));
            vec2 q_o = mix(vec2(0.5), fx_hash2(q_i + q_g + vec2(seed * 13.0)), cellJitter);
            vec2 q_r = q_g + q_o - q_f;
            float q_d = length(q_r);
            if (q_d < q_best) { q_best = q_d; q_best_id = q_i + q_g; q_best_r = q_r; }
        }
    }
    float q_rand = fx_hash(q_best_id + vec2(seed * 7.0));
    float q_rand2 = fx_hash(q_best_id + vec2(19.7, seed * 3.0));
    float q_rad = spotRadius * 0.42 * mix(1.0, 0.45 + q_rand * 1.1, sizeVary);
    int q_shape = int(floor(spotShape + 0.5));
    float q_v;
    if (q_shape == 1) {
        vec2 q_er = fx_rot(q_best_r, q_rand * 6.2831);
        float q_ed = length(vec2(q_er.x, q_er.y * 2.4));
        q_v = smoothstep(q_rad + edgeSoftness * 0.3, q_rad - edgeSoftness * 0.1, q_ed);
    } else if (q_shape == 2) {
        q_v = exp(-pow((q_best - q_rad) / max(ringWidth * 0.22, 0.01), 2.0));
    } else if (q_shape == 3) {
        q_v = exp(-q_best * q_best / max(q_rad * q_rad * 1.8, 1e-5));
    } else if (q_shape == 4) {
        float q_ang = atan(q_best_r.y, q_best_r.x);
        float q_star_r = q_rad * (0.55 + 0.45 * abs(cos(q_ang * 2.5 + q_rand * 6.2831)));
        q_v = smoothstep(q_star_r + edgeSoftness * 0.2, q_star_r - edgeSoftness * 0.05, q_best);
    } else {
        q_v = smoothstep(q_rad + edgeSoftness * 0.25, q_rad - edgeSoftness * 0.05, q_best);
    }
    q_v *= mix(1.0, 0.35 + q_rand2 * 1.3, brightVary);
    q_v = q_v * preScaleLights + preOffsetDarks * 0.2;
    q_v = clamp(q_v * scaleLights + offsetDarks * 0.1 + offset0 * 0.2, 0.0, 1.4);
    if (invertPattern > 0.5) q_v = clamp(1.0 - q_v, 0.0, 1.4);
    return vec3(clamp(q_v, 0.0, 1.0), q_rand, q_rand2);
}
"""
    pass1 = field + r"""
vec4 aurea_main(vec2 q_uv) { return vec4(q_spots(q_uv), 1.0); }
"""
    final = ASP + COMBINE + MASK + ramp_glsl("color0", "color1") + r"""
vec4 aurea_main(vec2 q_uv) {
    vec4 q_bg = fx_straight(fx_src(q_uv));
    vec3 q_f = textureLod(fxa, q_uv, 0.0).rgb;
    vec3 q_gen = q_ramp(q_f.r) * brightness1;
    if (hueVary > 0.001) {
        q_gen = q_huesat(q_gen, (q_f.g - 0.5) * hueVary, 1.0 + hueVary * 0.8);
    }
    q_gen = q_huesat(q_gen, hueShift, max(saturation, 0.0));
    vec4 q_glow = sx_blur_aniso(fxa, q_uv,
        vec2(max(min(aurea.region.z, aurea.region.w) * 0.03, 1.0)), 16);
    q_gen += color1.rgb * pow(clamp(q_glow.r, 0.0, 1.0), 2.0) * glowBright * 0.5;
    vec3 q_bg_rgb = q_bg.rgb * bgBright;
    vec3 q_res = q_combine(q_bg_rgb, q_gen, combine);
    q_res = mix(q_bg_rgb, q_res, spotsOpacity / 100.0);
    float q_alpha = q_out_alpha(q_bg_alpha(q_bg.a));
    if (combine < 0.5) q_alpha = q_out_alpha(1.0);
    vec3 q_out_rgb = mix(q_bg.rgb, q_res, q_mask_fac(q_uv));
    return sx_finish(vec4(max(q_out_rgb, vec3(0.0)), q_alpha), q_bg, q_uv);
}
"""
    presets = [
        ("Default", {}),
        ("Bokeh Balls", {"spotShape": 3, "frequency": 5.0, "spotRadius": 1.5, "color0": "#0A1428", "midEn1": True, "midColor1": "#3A6BC8", "glowBright": 0.9, "hueVary": 0.25}),
        ("Polka Dot Pop", {"frequency": 6.0, "spotRadius": 0.85, "cellJitter": 0.0, "color0": "#FF2E6B", "color1": "#FFFFFF", "edgeSoftness": 0.03, "sizeVary": 0.0, "brightVary": 0.0}),
        ("Leopard Print", {"frequency": 9.0, "randWarpAmp": 0.85, "color0": "#C88A3A", "color1": "#2A1608", "spotRadius": 0.8, "edgeSoftness": 0.3}),
        ("Bubbles", {"spotShape": 2, "frequency": 6.5, "color0": "#062A4D", "color1": "#BFF0FF", "ringWidth": 0.18, "glowBright": 0.8}),
        ("Starfield Sparkle", {"spotShape": 4, "frequency": 14.0, "spotRadius": 0.55, "color0": "#02040F", "hueVary": 0.3, "glowBright": 1.1}),
        ("Confetti", {"hueVary": 0.85, "frequency": 10.0, "color0": "#14141C", "saturation": 1.7, "spotRadius": 0.8}),
        ("Holes Inverted", {"invertPattern": True, "color0": "#E8E8E8", "color1": "#181818", "frequency": 7.0}),
        ("Elliptical Rain", {"spotShape": 1, "frequency": 11.0, "color0": "#0A1A2E", "color1": "#9FD8FF", "warpSpeed": [0.1, 1.2]}),
        ("Multiply Texture", {"combine": 1, "spotsOpacity": 65.0, "frequency": 12.0}),
        ("Screen Glow Dots", {"combine": 3, "color0": "#000000", "glowBright": 1.3, "frequency": 7.0}),
        ("Large Soft Blobs", {"spotShape": 3, "frequency": 3.2, "spotRadius": 1.7, "randWarpAmp": 0.6, "midEn2": True, "midColor2": "#7A9AC8", "color0": "#1A2438"}),
        ("Fine Grain Spots", {"frequency": 26.0, "spotRadius": 0.7, "sizeVary": 0.7, "brightVary": 0.6}),
        ("Warm Sunset Dots", {"color0": "#2A0A2E", "midEn1": True, "midColor1": "#FF5C3A", "color1": "#FFE9B8", "frequency": 6.0, "spotRadius": 1.2, "hueVary": 0.12}),
    ]
    write_plugin("texture-spots", "S_TextureSpots", "Render",
                 "Creates a field of cellular spots that can be warped and animated, optionally combined with the background.",
                 params, presets,
                 [{"glsl": pass1, "target": "fxa"},
                  {"glsl": final, "inputs": {"fxa": "fxa"}}], margin=96)


if __name__ == "__main__":
    for slug in ("lens-flare", "light-leak", "spotlight", "zap", "caustics",
                 "clouds", "gradient", "grid", "texture-plasma", "texture-spots"):
        d = SRC / slug
        stale = d / "main.frag"
        if stale.exists():
            stale.unlink()
        tex = d / "textures"
        if tex.is_dir():
            shutil.rmtree(tex)
    lens_flare()
    light_leak()
    spot_light()
    zap()
    caustics()
    clouds()
    gradient()
    grid()
    texture_plasma()
    texture_spots()
