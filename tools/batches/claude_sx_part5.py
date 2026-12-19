#!/usr/bin/env python3
"""Rebuild 9 Sapphire Distort plugins in claude-src/sx_all/ (part 5).
Run: python3 tools/batches/claude_sx_part5.py
Research: docs/research/claude_sx_part5.md. Original controls first in
documented order/defaults; own deep controls; finishing() last.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from claude_sx_common import F, I, B, E, C, P, A, L, EDGE_OPTS, finishing, write_plugin

MATTE_USE = ["Luma", "Red", "Green", "Blue", "Alpha", "Max RGB", "Min RGB"]
VIEW_OPTS = ["Result", "Warp Field", "Matte", "Difference"]
Q_OPTS = ["Fast (4 taps)", "Medium (8 taps)", "High (16 taps)", "Ultra (24 taps)"]


def tail(wrap_x=3, wrap_y=3, chroma=0.0):
    """Shared resampling/matte/view section (16 params, before finishing)."""
    return [
        E("wrapX", "Wrap X", EDGE_OPTS, wrap_x),
        E("wrapY", "Wrap Y", EDGE_OPTS, wrap_y),
        B("filterOn", "Filter (Supersample)", True),
        E("quality", "Quality", Q_OPTS, 1),
        F("aaRadius", "Antialias Radius (px)", 0.7, 0.0, 4.0),
        F("chromaAmt", "Chromatic Split", chroma, 0.0, 3.0),
        A("chromaDir", "Chromatic Direction", 0),
        F("sharpenAmt", "Sharpen", 0.0, 0.0, 3.0),
        F("blurAmt", "Softness Blur", 0.0, 0.0, 2.0),
        L("matteLayer", "Matte Layer"),
        F("blurMatte", "Blur Matte", 0.0, 0.0, 2.0),
        B("invertMatte", "Invert Matte", False),
        E("matteUse", "Matte Use", MATTE_USE, 0),
        F("matteOpacity", "Matte Opacity (%)", 100.0, 0.0, 100.0),
        F("mixAmt", "Mix With Original (%)", 100.0, 0.0, 100.0),
        E("viewMode", "View", VIEW_OPTS, 0),
    ]


# Shared GLSL for this part. References tail() params; shake uses D5_CORE
# plus its own sampler (no chroma/sharpen/blur params there).
D5_CORE = r"""
// Finishing params consumed by sx_finish(): finBrightness finContrast
// finSaturation finHue finGamma finTemp finTint finFade finGrain
// finGrainSize finVignette finVigSoft finBlend finOpacity
float d5_aspect() { return aurea.region.z / max(aurea.region.w, 1.0); }
vec2 d5_edge(vec2 q_uv) {
    return vec2(sx_edge_uv(vec2(q_uv.x, 0.0), wrapX).x,
                sx_edge_uv(vec2(0.0, q_uv.y), wrapY).y);
}
vec4 d5_fetch(vec2 q_uv) { return textureLod(aurea_source, d5_edge(q_uv), 0.0); }
vec2 d5_p(vec2 q_uv, vec2 q_cen) {
    vec2 q_d = q_uv - q_cen; q_d.x *= d5_aspect(); return q_d;
}
vec2 d5_unp(vec2 q_p, vec2 q_cen) {
    q_p.x /= d5_aspect(); return q_cen + q_p;
}
int d5_taps() {
    if (filterOn < 0.5) return 1;
    int q_q = int(floor(quality + 0.5));
    if (q_q == 0) return 4;
    if (q_q == 1) return 8;
    if (q_q == 2) return 16;
    return 24;
}
float d5_matte_val(vec4 q_m) {
    int q_u = int(floor(matteUse + 0.5));
    vec3 q_s = fx_straight(q_m).rgb;
    float q_v = sx_lum(q_s);
    if (q_u == 1) q_v = q_s.r;
    if (q_u == 2) q_v = q_s.g;
    if (q_u == 3) q_v = q_s.b;
    if (q_u == 4) q_v = q_m.a;
    if (q_u == 5) q_v = max(q_s.r, max(q_s.g, q_s.b));
    if (q_u == 6) q_v = min(q_s.r, min(q_s.g, q_s.b));
    return clamp(q_v, 0.0, 1.0);
}
float d5_matte(vec2 q_uv) {
    if (!matteLayer_connected) return 1.0;
    vec4 q_m = textureLod(matteLayer, q_uv, 0.0);
    if (blurMatte > 0.001) {
        vec2 q_e = fx_uv(vec2(blurMatte * 14.0));
        q_m = (q_m + textureLod(matteLayer, q_uv + vec2(q_e.x, 0.0), 0.0)
             + textureLod(matteLayer, q_uv - vec2(q_e.x, 0.0), 0.0)
             + textureLod(matteLayer, q_uv + vec2(0.0, q_e.y), 0.0)
             + textureLod(matteLayer, q_uv - vec2(0.0, q_e.y), 0.0)) * 0.2;
    }
    float q_v = d5_matte_val(q_m);
    if (invertMatte > 0.5) q_v = 1.0 - q_v;
    return mix(1.0, q_v, matteOpacity / 100.0);
}
vec4 d5_done(vec4 q_warped, vec2 q_uv, float q_field) {
    vec4 q_orig = fx_straight(fx_src(q_uv));
    vec4 q_res = fx_straight(q_warped);
    q_res = mix(q_orig, q_res, clamp(mixAmt / 100.0, 0.0, 1.0));
    int q_view = int(floor(viewMode + 0.5));
    if (q_view == 1) {
        float q_f = clamp(q_field, 0.0, 1.0);
        q_res = vec4(mix(vec3(0.02, 0.05, 0.25), vec3(1.0, 0.45, 0.08), q_f), 1.0);
    } else if (q_view == 2) {
        float q_m = d5_matte(q_uv);
        q_res = vec4(vec3(q_m), 1.0);
    } else if (q_view == 3) {
        q_res = vec4(clamp(abs(q_res.rgb - q_orig.rgb) * 3.0, 0.0, 1.0), 1.0);
    }
    return sx_finish(q_res, q_orig, q_uv);
}
"""

D5_SAMPLE = r"""
vec4 d5_sample(vec2 q_uv) {
    int q_taps = d5_taps();
    float q_rad = (filterOn > 0.5) ? aaRadius + blurAmt * 16.0 : blurAmt * 16.0;
    vec2 q_coff = fx_rot(vec2(1.0, 0.0), chromaDir) * chromaAmt * 0.006;
    vec4 q_sum = vec4(0.0); float q_wsum = 0.0; vec4 q_ctr = vec4(0.0);
    for (int q_i = 0; q_i < 24; ++q_i) {
        if (q_i >= q_taps) break;
        vec2 q_off = vec2(0.0);
        if (q_taps > 1 && q_rad > 0.01) {
            float q_t = (float(q_i) + 0.5) / float(q_taps);
            float q_a = float(q_i) * 2.39996323;
            q_off = fx_uv(vec2(cos(q_a), sin(q_a)) * sqrt(q_t) * q_rad);
        }
        vec2 q_u = q_uv + q_off;
        vec4 q_c;
        if (chromaAmt > 0.001) {
            vec4 q_cr = d5_fetch(q_u + q_coff);
            vec4 q_cg = d5_fetch(q_u);
            vec4 q_cb = d5_fetch(q_u - q_coff);
            q_c = vec4(q_cr.r, q_cg.g, q_cb.b, q_cg.a);
        } else {
            q_c = d5_fetch(q_u);
        }
        if (q_i == 0) q_ctr = q_c;
        float q_w = (q_taps > 1) ? exp(-1.6 * (float(q_i) + 0.5) / float(q_taps)) : 1.0;
        q_sum += q_c * q_w; q_wsum += q_w;
    }
    vec4 q_res = q_sum / max(q_wsum, 1e-5);
    if (sharpenAmt > 0.001) {
        vec2 q_e = fx_uv(vec2(1.5));
        vec4 q_ring = (d5_fetch(q_uv + vec2(q_e.x, 0.0)) + d5_fetch(q_uv - vec2(q_e.x, 0.0))
                     + d5_fetch(q_uv + vec2(0.0, q_e.y)) + d5_fetch(q_uv - vec2(0.0, q_e.y))) * 0.25;
        q_res.rgb += (q_ctr.rgb - q_ring.rgb) * sharpenAmt;
        q_res.rgb = max(q_res.rgb, vec3(0.0));
    }
    return q_res;
}
"""

D5 = D5_CORE + D5_SAMPLE

LENS_GLSL = r"""
float d5_lens_raw(vec2 q_uv) {
    vec2 q_lu = vec2(0.5) + fx_rot(q_uv - vec2(0.5), lensRotate);
    q_lu = vec2(0.5) + (q_lu - vec2(0.5)) / max(lensScale, 0.01)
         + vec2(lensShiftX, lensShiftY);
    vec4 q_c = lensLayer_connected ? textureLod(lensLayer, q_lu, 0.0) : d5_fetch(q_lu);
    vec3 q_s = fx_straight(q_c).rgb;
    int q_u = int(floor(lensUse + 0.5));
    float q_h = sx_lum(q_s);
    if (q_u == 1) q_h = q_s.r;
    if (q_u == 2) q_h = q_s.g;
    if (q_u == 3) q_h = q_s.b;
    if (q_u == 4) q_h = q_c.a;
    if (q_u == 5) q_h = max(q_s.r, max(q_s.g, q_s.b));
    if (maskLens > 0.5) q_h *= d5_matte(q_uv);
    if (noiseAmt > 0.001) {
        float q_n = sx_fbm(q_lu * vec2(d5_aspect(), 1.0) * noiseFreq
                    + vec2(seed * 13.7, seed * 7.1) + aurea.time.x * noiseSpeed, 3);
        q_h = mix(q_h, q_n, clamp(noiseAmt, 0.0, 1.0));
    }
    q_h = pow(clamp(q_h, 0.0, 1.0), max(lensGamma, 0.01));
    q_h = clamp((q_h - 0.5) * lensContrast + 0.5, 0.0, 1.0);
    if (lensThreshold > 0.001)
        q_h = smoothstep(lensThreshold, lensThreshold + max(lensSoft, 0.001), q_h);
    if (lensInvert > 0.5) q_h = 1.0 - q_h;
    return q_h;
}
float d5_lens_h(vec2 q_uv) {
    if (blurLens < 0.001) return d5_lens_raw(q_uv);
    vec2 q_e = fx_uv(vec2(blurLens * 12.0));
    return (d5_lens_raw(q_uv)
          + d5_lens_raw(q_uv + vec2(q_e.x, 0.0)) + d5_lens_raw(q_uv - vec2(q_e.x, 0.0))
          + d5_lens_raw(q_uv + vec2(0.0, q_e.y)) + d5_lens_raw(q_uv - vec2(0.0, q_e.y))) * 0.2;
}
vec2 d5_lens_grad(vec2 q_uv) {
    vec2 q_e = fx_uv(vec2(max(gradStep, 0.25)));
    return vec2(d5_lens_h(q_uv + vec2(q_e.x, 0.0)) - d5_lens_h(q_uv - vec2(q_e.x, 0.0)),
                d5_lens_h(q_uv + vec2(0.0, q_e.y)) - d5_lens_h(q_uv - vec2(0.0, q_e.y)));
}
vec2 d5_lens_disp(vec2 q_uv, float q_amt) {
    int q_mode = int(floor(gradMode + 0.5));
    vec2 q_disp = vec2(0.0);
    if (q_mode != 1) q_disp += fx_rot(d5_lens_grad(q_uv), rotWarp) * 0.14;
    if (q_mode != 0) {
        float q_h = d5_lens_h(q_uv);
        q_disp += fx_rot(vec2(1.0, 0.0), rotWarp) * (q_h - 0.5) * heightAmt * 0.08;
    }
    q_disp *= q_amt;
    if (maxDisp > 0.001) {
        float q_l = length(q_disp);
        if (q_l > maxDisp) q_disp *= maxDisp / q_l;
    }
    return q_disp;
}
"""


def lens_deep():
    return [
        E("lensUse", "Lens Use", MATTE_USE, 0),
        B("lensInvert", "Invert Lens", False),
        F("lensGamma", "Lens Gamma", 1.0, 0.1, 4.0),
        F("lensContrast", "Lens Contrast", 1.0, 0.0, 3.0),
        F("lensThreshold", "Lens Threshold", 0.0, 0.0, 1.0),
        F("lensSoft", "Lens Threshold Softness", 0.25, 0.01, 1.0),
        F("gradStep", "Gradient Step (px)", 3.0, 0.5, 24.0),
        E("gradMode", "Displacement Mode",
          ["Gradient", "Height Offset", "Gradient + Height"], 0),
        F("heightAmt", "Height Amount", 0.5, -2.0, 2.0),
        F("lensScale", "Lens Scale", 1.0, 0.1, 4.0),
        F("lensShiftX", "Lens Shift X", 0.0, -0.5, 0.5),
        F("lensShiftY", "Lens Shift Y", 0.0, -0.5, 0.5),
        A("lensRotate", "Lens Rotate", 0),
        F("noiseAmt", "Procedural Noise Mix", 0.0, 0.0, 1.0),
        F("noiseFreq", "Noise Frequency", 6.0, 0.5, 40.0),
        F("noiseSpeed", "Noise Speed", 0.0, -2.0, 2.0),
        F("seed", "Seed", 0.23, 0.0, 10.0),
        F("maxDisp", "Max Displacement (0=off)", 0.35, 0.0, 1.0),
    ]


def distort():
    params = [
        L("lensLayer", "Lens Layer"),
        B("maskLens", "Mask Lens", False),
        F("amount", "Amount", 1.0, -4.0, 4.0),
        B("fine", "Fine", False),
        F("blurLens", "Blur Lens", 0.4, 0.0, 2.0),
        A("rotWarp", "Rotate Warp Dir", 0),
        P("amountRel", "Amount Rel", [1, 1]),
    ] + lens_deep() + tail() + finishing()
    glsl = D5 + LENS_GLSL + r"""
vec4 aurea_main(vec2 uv) {
    float q_amt = amount * ((fine > 0.5) ? 0.01 : 1.0);
    vec2 q_disp = d5_lens_disp(uv, q_amt) * amountRel;
    float q_m = (maskLens > 0.5) ? 1.0 : d5_matte(uv);
    vec2 q_wuv = uv - q_disp * q_m;
    return d5_done(d5_sample(q_wuv), uv, length(q_disp) * 5.0);
}
"""
    presets = [
        ("Default", {}),
        ("Optical Glass", {"amount": 1.6, "blurLens": 0.8, "gradStep": 6.0, "chromaAmt": 0.4}),
        ("Subtle Matte Edge", {"fine": True, "amount": 2.5, "blurLens": 0.15, "gradStep": 1.5}),
        ("Inverted Lens", {"amount": -1.4, "blurLens": 0.6, "lensContrast": 1.4}),
        ("Twisted Warp", {"amount": 1.8, "rotWarp": 65.0, "blurLens": 0.5}),
        ("Height Shove", {"gradMode": 1, "heightAmt": 1.6, "amount": 1.2, "rotWarp": 20.0}),
        ("Gradient Plus Height", {"gradMode": 2, "heightAmt": 1.0, "amount": 1.3}),
        ("Threshold Shapes", {"lensThreshold": 0.45, "lensSoft": 0.08, "amount": 2.0, "blurLens": 0.25}),
        ("Procedural Glass", {"noiseAmt": 0.85, "noiseFreq": 4.0, "amount": 1.5, "blurLens": 0.7}),
        ("Animated Melt", {"noiseAmt": 0.7, "noiseFreq": 3.0, "noiseSpeed": 0.35, "amount": 1.7}),
        ("Horizontal Smear", {"amountRel": [2.2, 0.25], "amount": 1.4}),
        ("Vertical Smear", {"amountRel": [0.25, 2.2], "amount": 1.4}),
        ("Alpha Lens", {"lensUse": 4, "amount": 2.2, "blurLens": 0.9, "gradStep": 8.0}),
        ("Extreme Refraction", {"amount": 3.2, "blurLens": 0.3, "chromaAmt": 1.2, "finSaturation": 1.25}),
    ]
    write_plugin("distort", "S_Distort", "Distort",
                 "Warps the layer through the gradient of a lens image, like optical glass.",
                 params, presets, [{"glsl": glsl}], margin=256)


def distort_rgb():
    params = [
        L("lensLayer", "Lens Layer"),
        B("maskLens", "Mask Lens", False),
        F("amount", "Amount", 1.0, -4.0, 4.0),
        F("blurLens", "Blur Lens", 0.4, 0.0, 2.0),
        A("rotWarp", "Rotate Warp Dir", 0),
        F("warpRed", "Warp Red", 0.5, -3.0, 3.0),
        F("warpGreen", "Warp Green", 0.75, -3.0, 3.0),
        F("warpBlue", "Warp Blue", 1.0, -3.0, 3.0),
        F("warpAlpha", "Warp Alpha", 0.75, -3.0, 3.0),
        P("amountRel", "Amount Rel", [1, 1]),
    ] + lens_deep() + [
        A("rotRed", "Rotate Red Warp", 0),
        A("rotGreen", "Rotate Green Warp", 0),
        A("rotBlue", "Rotate Blue Warp", 0),
        F("sepBoost", "Separation Boost", 1.0, 0.0, 3.0),
        E("alphaFrom", "Alpha From", ["Warp Alpha", "Green", "Max Channel", "Original"], 0),
    ] + tail() + finishing()
    glsl = D5 + LENS_GLSL + r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_base = d5_lens_disp(uv, amount) * amountRel * sepBoost;
    float q_m = (maskLens > 0.5) ? 1.0 : d5_matte(uv);
    q_base *= q_m;
    vec2 q_coff = fx_rot(vec2(1.0, 0.0), chromaDir) * chromaAmt * 0.006;
    vec2 q_uvr = uv - fx_rot(q_base, rotRed) * warpRed + q_coff;
    vec2 q_uvg = uv - fx_rot(q_base, rotGreen) * warpGreen;
    vec2 q_uvb = uv - fx_rot(q_base, rotBlue) * warpBlue - q_coff;
    vec2 q_uva = uv - q_base * warpAlpha;
    int q_taps = d5_taps();
    float q_rad = (filterOn > 0.5) ? aaRadius + blurAmt * 16.0 : blurAmt * 16.0;
    vec4 q_sum = vec4(0.0); float q_wsum = 0.0; vec4 q_ctr = vec4(0.0);
    for (int q_i = 0; q_i < 24; ++q_i) {
        if (q_i >= q_taps) break;
        vec2 q_off = vec2(0.0);
        if (q_taps > 1 && q_rad > 0.01) {
            float q_t = (float(q_i) + 0.5) / float(q_taps);
            float q_a = float(q_i) * 2.39996323;
            q_off = fx_uv(vec2(cos(q_a), sin(q_a)) * sqrt(q_t) * q_rad);
        }
        vec4 q_c = vec4(d5_fetch(q_uvr + q_off).r, d5_fetch(q_uvg + q_off).g,
                        d5_fetch(q_uvb + q_off).b, d5_fetch(q_uva + q_off).a);
        if (q_i == 0) q_ctr = q_c;
        float q_w = (q_taps > 1) ? exp(-1.6 * (float(q_i) + 0.5) / float(q_taps)) : 1.0;
        q_sum += q_c * q_w; q_wsum += q_w;
    }
    vec4 q_res = q_sum / max(q_wsum, 1e-5);
    if (sharpenAmt > 0.001) {
        vec2 q_e = fx_uv(vec2(1.5));
        vec4 q_ring = (d5_fetch(q_uvg + vec2(q_e.x, 0.0)) + d5_fetch(q_uvg - vec2(q_e.x, 0.0))
                     + d5_fetch(q_uvg + vec2(0.0, q_e.y)) + d5_fetch(q_uvg - vec2(0.0, q_e.y))) * 0.25;
        q_res.rgb = max(q_res.rgb + (q_ctr.rgb - q_ring.rgb) * sharpenAmt, vec3(0.0));
    }
    int q_af = int(floor(alphaFrom + 0.5));
    if (q_af == 1) q_res.a = d5_fetch(q_uvg).a;
    if (q_af == 2) q_res.a = max(q_res.r, max(q_res.g, q_res.b));
    if (q_af == 3) q_res.a = fx_src(uv).a;
    return d5_done(q_res, uv, length(q_base) * 5.0);
}
"""
    presets = [
        ("Default", {}),
        ("Prism Glass", {"amount": 1.8, "sepBoost": 1.6, "blurLens": 0.7}),
        ("Subtle Fringe", {"amount": 0.45, "warpRed": 0.8, "warpGreen": 1.0, "warpBlue": 1.2}),
        ("Opposite Channels", {"warpRed": -1.0, "warpGreen": 0.0, "warpBlue": 1.4, "amount": 1.5}),
        ("Rotated Spectrum", {"rotRed": -35.0, "rotBlue": 35.0, "amount": 1.6, "sepBoost": 1.4}),
        ("Twisted RGB", {"rotWarp": 80.0, "amount": 1.7, "blurLens": 0.5}),
        ("Threshold Prism", {"lensThreshold": 0.4, "lensSoft": 0.06, "amount": 2.2}),
        ("Procedural Prism", {"noiseAmt": 0.9, "noiseFreq": 5.0, "amount": 1.6, "sepBoost": 1.5}),
        ("Animated Chroma Melt", {"noiseAmt": 0.75, "noiseSpeed": 0.4, "noiseFreq": 3.5, "amount": 1.8}),
        ("Height Split", {"gradMode": 2, "heightAmt": 1.2, "amount": 1.3}),
        ("Blue Heavy", {"warpRed": 0.1, "warpGreen": 0.4, "warpBlue": 2.2, "amount": 1.4}),
        ("Red Heavy", {"warpRed": 2.2, "warpGreen": 0.5, "warpBlue": 0.1, "amount": 1.4}),
        ("Alpha Ghost", {"alphaFrom": 2, "amount": 2.0, "sepBoost": 1.8}),
        ("Extreme Spectrum", {"amount": 3.0, "sepBoost": 2.2, "chromaAmt": 1.0, "finSaturation": 1.3}),
    ]
    write_plugin("distort-rgb", "S_DistortRGB", "Distort",
                 "Warps each colour channel by a different amount through a lens gradient.",
                 params, presets, [{"glsl": glsl}], margin=256)

def shake():
    axis = []
    specs = [("x", "X", 0.2, 2.5), ("y", "Y", 0.1, 2.5),
             ("z", "Z", 0.0, 3.5), ("tilt", "Tilt", 0.0, 3.5)]
    for pre, lab, ramp, wfreq in specs:
        axis += [
            F(pre + "RandAmp", lab + " Rand Amp", ramp, 0.0, 3.0),
            F(pre + "RandFreq", lab + " Rand Freq", 1.0, 0.0, 8.0),
            F(pre + "WaveAmp", lab + " Wave Amp", 0.0, 0.0, 3.0),
            F(pre + "WaveFreq", lab + " Wave Freq", wfreq, 0.0, 16.0),
            F(pre + "Phase", lab + " Phase", 0.0, -10.0, 10.0),
        ]
    params = [
        E("style", "Style", ["Normal", "Twitchy", "Jumpy"], 0),
        F("amplitude", "Amplitude", 1.0, 0.0, 6.0),
        F("frequency", "Frequency", 8.0, 0.0, 40.0),
        F("phase", "Phase", 0.0, -10.0, 10.0),
        F("stillness", "Stillness", 0.7, 0.0, 1.0),
        F("twitchFreq", "Twitch Frequency", 2.0, 0.0, 20.0),
        F("drift", "Drift", 0.3, 0.0, 1.0),
        F("centerBias", "Center Bias", 0.0, 0.0, 2.0),
        F("zDist", "Z Dist", 1.0, 0.2, 3.0),
        B("moBlur", "Motion Blur", False),
        F("moBlurLen", "Mo Blur Length", 1.0, 0.0, 4.0),
        F("seed", "Seed", 0.0, 0.0, 100.0),
    ] + axis + [
        F("redAmp", "Red Amp", 1.0, 0.0, 3.0),
        F("greenAmp", "Green Amp", 1.0, 0.0, 3.0),
        F("blueAmp", "Blue Amp", 1.0, 0.0, 3.0),
        F("rgbRand", "RGB Randomness", 0.0, 0.0, 2.0),
        F("rgbFreq", "RGB Frequency", 2.0, 0.0, 20.0),
        B("flipV", "Flip Vertical", False),
        E("wrapX", "Wrap X", EDGE_OPTS, 3),
        E("wrapY", "Wrap Y", EDGE_OPTS, 3),
        B("filterOn", "Filter (Supersample)", True),
        E("quality", "Quality", Q_OPTS, 1),
        F("aaRadius", "Antialias Radius (px)", 0.7, 0.0, 4.0),
        L("matteLayer", "Mask Layer"),
        F("blurMatte", "Blur Mask", 0.0, 0.0, 2.0),
        B("invertMatte", "Invert Mask", False),
        E("matteUse", "Mask Use", MATTE_USE, 0),
        F("matteOpacity", "Mask Opacity (%)", 100.0, 0.0, 100.0),
        F("mixAmt", "Mix With Original (%)", 100.0, 0.0, 100.0),
        E("viewMode", "View", VIEW_OPTS, 0),
    ] + finishing()
    glsl = D5_CORE + r"""
float d5_noise1(float q_x) {
    float q_i = floor(q_x); float q_f = fract(q_x);
    float q_u = q_f * q_f * (3.0 - 2.0 * q_f);
    return mix(fx_hash(vec2(q_i, 17.31)), fx_hash(vec2(q_i + 1.0, 17.31)), q_u) * 2.0 - 1.0;
}
float d5_axis(float q_t, float q_seed_off, float q_rand_amp, float q_rand_freq,
              float q_wave_amp, float q_wave_freq, float q_phase) {
    float q_tt = q_t - q_phase - phase;
    float q_v = q_rand_amp * d5_noise1(q_tt * frequency * 0.14 * q_rand_freq + seed * 7.13 + q_seed_off)
              + q_wave_amp * sin(6.2831853 * q_tt * q_wave_freq * frequency * 0.06 + q_seed_off);
    return q_v * amplitude;
}
vec4 d5_shake_xform(float q_t) {
    int q_style = int(floor(style + 0.5));
    float q_gate = 1.0;
    float q_tt = q_t;
    if (q_style == 1) {
        float q_g = d5_noise1(q_t * twitchFreq + seed * 3.7) * 0.5 + 0.5;
        q_gate = smoothstep(stillness, min(stillness + 0.25, 1.0), q_g);
        q_tt = q_t * 2.2;
    }
    float q_x = d5_axis(q_tt, 0.0, xRandAmp, xRandFreq, xWaveAmp, xWaveFreq, xPhase);
    float q_y = d5_axis(q_tt, 31.7, yRandAmp, yRandFreq, yWaveAmp, yWaveFreq, yPhase);
    float q_z = d5_axis(q_tt, 57.3, zRandAmp, zRandFreq, zWaveAmp, zWaveFreq, zPhase);
    float q_tilt = d5_axis(q_tt, 83.9, tiltRandAmp, tiltRandFreq, tiltWaveAmp, tiltWaveFreq, tiltPhase);
    if (q_style == 2) {
        float q_step = max(frequency * 0.35, 0.05);
        float q_id = floor(q_t * q_step);
        float q_fr = fract(q_t * q_step);
        float q_jx = (fx_hash(vec2(q_id, seed + 1.7)) * 2.0 - 1.0) * xRandAmp * amplitude;
        float q_jy = (fx_hash(vec2(q_id, seed + 9.2)) * 2.0 - 1.0) * yRandAmp * amplitude;
        float q_back = step(fx_hash(vec2(q_id, seed + 4.4)), clamp(centerBias, 0.0, 1.0));
        q_jx *= (1.0 - q_back); q_jy *= (1.0 - q_back);
        float q_drift_k = drift * q_fr;
        q_x = q_jx + q_x * q_drift_k;
        q_y = q_jy + q_y * q_drift_k;
        q_gate = 1.0;
    }
    return vec4(q_x * q_gate, q_y * q_gate, q_z * q_gate, q_tilt * q_gate);
}
vec2 d5_shake_uv(vec2 q_uv, float q_t, float q_chan_amp, float q_chan_off) {
    vec4 q_s = d5_shake_xform(q_t + q_chan_off);
    float q_rgb = rgbRand * d5_noise1(q_t * rgbFreq + seed * 5.1 + q_chan_off * 37.0);
    vec2 q_off = vec2(q_s.x, q_s.y) * 0.11 * q_chan_amp
               + vec2(q_rgb, q_rgb * 0.63) * 0.03;
    vec2 q_cen = vec2(0.5);
    vec2 q_p = d5_p(q_uv, q_cen);
    float q_zoom = max(zDist + q_s.z * 0.35 * q_chan_amp, 0.05);
    q_p = fx_rot(q_p, q_s.w * 0.10 * q_chan_amp) * q_zoom;
    vec2 q_wuv = d5_unp(q_p, q_cen) - q_off;
    if (flipV > 0.5) q_wuv.y = 1.0 - q_wuv.y;
    return q_wuv;
}
vec4 aurea_main(vec2 uv) {
    float q_t = aurea.time.x;
    float q_m = d5_matte(uv);
    bool q_split = rgbRand > 0.001 || abs(redAmp - greenAmp) > 0.001
                || abs(blueAmp - greenAmp) > 0.001;
    int q_taps = (moBlur > 0.5) ? d5_taps() * 2 : d5_taps();
    float q_fps = max(aurea.time.z, 1.0);
    vec4 q_sum = vec4(0.0); float q_wsum = 0.0;
    for (int q_i = 0; q_i < 48; ++q_i) {
        if (q_i >= q_taps) break;
        float q_fr = (q_taps > 1) ? float(q_i) / float(q_taps - 1) : 0.0;
        float q_tt = q_t;
        vec2 q_jit = vec2(0.0);
        if (moBlur > 0.5) {
            q_tt = q_t - (q_fr - 0.5) * moBlurLen / q_fps;
        } else if (q_taps > 1 && aaRadius > 0.01) {
            float q_a = float(q_i) * 2.39996323;
            q_jit = fx_uv(vec2(cos(q_a), sin(q_a)) * sqrt((float(q_i) + 0.5) / float(q_taps)) * aaRadius);
        }
        vec2 q_base = uv + q_jit;
        vec4 q_c;
        if (q_split) {
            vec2 q_ur = mix(q_base, d5_shake_uv(q_base, q_tt, redAmp, 0.0), q_m);
            vec2 q_ug = mix(q_base, d5_shake_uv(q_base, q_tt, greenAmp, 0.37), q_m);
            vec2 q_ub = mix(q_base, d5_shake_uv(q_base, q_tt, blueAmp, 0.71), q_m);
            q_c = vec4(d5_fetch(q_ur).r, d5_fetch(q_ug).g, d5_fetch(q_ub).b, d5_fetch(q_ug).a);
        } else {
            vec2 q_wuv = mix(q_base, d5_shake_uv(q_base, q_tt, 1.0, 0.0), q_m);
            q_c = d5_fetch(q_wuv);
        }
        float q_w = exp(-1.2 * abs(q_fr - 0.5));
        q_sum += q_c * q_w; q_wsum += q_w;
    }
    vec4 q_res = q_sum / max(q_wsum, 1e-5);
    vec4 q_s = d5_shake_xform(q_t);
    return d5_done(q_res, uv, clamp(length(q_s.xy) * 2.2, 0.0, 1.0));
}
"""
    presets = [
        ("Default", {}),
        ("Handheld Documentary", {"amplitude": 0.7, "frequency": 5.0, "xRandAmp": 0.3, "yRandAmp": 0.22, "tiltRandAmp": 0.12, "zDist": 0.96}),
        ("Earthquake", {"amplitude": 3.2, "frequency": 14.0, "xRandAmp": 0.45, "yRandAmp": 0.4, "tiltRandAmp": 0.5, "moBlur": True, "moBlurLen": 1.4}),
        ("Twitchy Horror", {"style": 1, "amplitude": 2.0, "frequency": 12.0, "stillness": 0.55, "twitchFreq": 3.5, "moBlur": True}),
        ("Jumpy Glitch Cut", {"style": 2, "amplitude": 2.4, "frequency": 10.0, "drift": 0.15, "centerBias": 0.4, "xRandAmp": 0.5, "yRandAmp": 0.3}),
        ("Slow Drift Boat", {"amplitude": 0.8, "frequency": 2.0, "xWaveAmp": 0.35, "xWaveFreq": 1.2, "yWaveAmp": 0.3, "yWaveFreq": 0.9, "tiltWaveAmp": 0.2}),
        ("Zoom Pulse Shake", {"zRandAmp": 0.35, "zWaveAmp": 0.2, "amplitude": 1.6, "frequency": 10.0, "zDist": 0.92}),
        ("Tilt Roll", {"tiltRandAmp": 0.9, "tiltWaveAmp": 0.4, "amplitude": 1.5, "xRandAmp": 0.1, "yRandAmp": 0.08}),
        ("RGB Channel Shake", {"rgbRand": 1.2, "rgbFreq": 6.0, "redAmp": 1.6, "blueAmp": 0.5, "amplitude": 1.8, "moBlur": True}),
        ("Impact Hit", {"amplitude": 4.0, "frequency": 18.0, "moBlur": True, "moBlurLen": 2.2, "zDist": 0.9, "tiltRandAmp": 0.6}),
        ("Subtle Breathing", {"amplitude": 0.35, "frequency": 3.0, "xWaveAmp": 0.2, "yWaveAmp": 0.18, "zWaveAmp": 0.08}),
        ("Vertical Rumble", {"xRandAmp": 0.05, "yRandAmp": 0.55, "yRandFreq": 2.5, "amplitude": 2.0, "frequency": 16.0}),
        ("Horizontal Whip", {"xRandAmp": 0.6, "xRandFreq": 2.0, "yRandAmp": 0.04, "amplitude": 2.2, "moBlur": True, "moBlurLen": 1.8}),
        ("Seeded Chaos", {"seed": 42.0, "amplitude": 2.6, "frequency": 11.0, "style": 1, "stillness": 0.35, "rgbRand": 0.7, "finGrain": 18.0}),
    ]
    write_plugin("shake", "S_Shake", "Distort",
                 "Repeatable random camera shake with translation, zoom, tilt and motion blur.",
                 params, presets, [{"glsl": glsl}], margin=256)


def warp_bubble():
    params = [
        F("amplitude", "Amplitude", 0.25, -2.0, 2.0),
        F("frequency", "Frequency", 16.0, 0.1, 80.0),
        F("freqRelX", "Frequency Rel X", 1.0, 0.05, 8.0),
        I("octaves", "Octaves", 1, 1, 8),
        F("seed", "Seed", 0.23, 0.0, 10.0),
        A("rotWarp", "Rotate Warp Dir", 0),
        P("shiftStart", "Shift Start", [0, 0]),
        P("shiftSpeed", "Shift Speed", [0.1, 0]),
        F("zDist", "Z Dist", 1.0, 0.2, 3.0),
        E("bubbleMode", "Bubble Mode",
          ["Noise Gradient", "Curl Flow", "Cellular Bubbles", "Domain Warp"], 0),
        F("freqRelY", "Frequency Rel Y", 1.0, 0.05, 8.0),
        F("detailAmt", "Detail Amount", 0.35, 0.0, 2.0),
        F("detailFreq", "Detail Frequency", 2.7, 0.2, 12.0),
        F("flowAngleAmt", "Flow Swirl", 0.0, -2.0, 2.0),
        P("falloffCenter", "Falloff Center", [0.5, 0.5]),
        F("falloffRadius", "Falloff Radius", 1.2, 0.05, 3.0),
        F("falloffSoft", "Falloff Softness", 0.6, 0.01, 2.0),
        F("falloffAmt", "Falloff Amount", 0.0, 0.0, 1.0),
        F("dispLimit", "Max Displacement", 0.4, 0.0, 1.0),
        F("heatRise", "Heat Rise Speed", 0.0, -2.0, 2.0),
        F("secondAmt", "Second Layer Amount", 0.0, 0.0, 2.0),
        F("secondFreq", "Second Layer Frequency", 0.45, 0.05, 4.0),
        F("secondSpeed", "Second Layer Speed", -0.6, -3.0, 3.0),
    ] + tail() + finishing()
    glsl = D5 + r"""
float d5_bubble_pot(vec2 q_p) {
    int q_mode = int(floor(bubbleMode + 0.5));
    if (q_mode == 2) {
        vec2 q_id; float q_edge;
        float q_f1 = fx_voronoi(q_p, q_id, q_edge);
        return q_f1 * 1.4 + smoothstep(0.25, 0.0, q_edge) * 0.35;
    }
    vec2 q_pp = q_p;
    if (q_mode == 3) {
        q_pp += vec2(sx_fbm(q_p * 0.7 + 3.1, 3), sx_fbm(q_p * 0.7 + 9.4, 3)) * 1.6 - 0.8;
    }
    float q_v = sx_fbm(q_pp, int(clamp(octaves, 1.0, 8.0)));
    q_v += detailAmt * 0.4 * (sx_fbm(q_pp * detailFreq + 5.7, 3) - 0.5);
    return q_v;
}
vec2 d5_bubble_grad(vec2 q_p) {
    float q_e = 0.06;
    return vec2(d5_bubble_pot(q_p + vec2(q_e, 0.0)) - d5_bubble_pot(q_p - vec2(q_e, 0.0)),
                d5_bubble_pot(q_p + vec2(0.0, q_e)) - d5_bubble_pot(q_p - vec2(0.0, q_e)))
           / (2.0 * q_e);
}
vec4 aurea_main(vec2 uv) {
    vec2 q_cen = vec2(0.5);
    vec2 q_base = d5_unp(d5_p(uv, q_cen) * zDist, q_cen);
    vec2 q_shift = shiftStart + shiftSpeed * aurea.time.x
                 + vec2(0.0, -heatRise * aurea.time.x);
    vec2 q_p = (q_base + q_shift) * vec2(d5_aspect() * freqRelX, freqRelY)
             * frequency * 0.16 + vec2(seed * 19.7, seed * 11.3);
    vec2 q_grad = d5_bubble_grad(q_p);
    int q_mode = int(floor(bubbleMode + 0.5));
    vec2 q_disp = q_grad;
    if (q_mode == 1) q_disp = vec2(-q_grad.y, q_grad.x);
    q_disp = fx_rot(q_disp, rotWarp + flowAngleAmt * (d5_bubble_pot(q_p) - 0.5));
    if (secondAmt > 0.001) {
        vec2 q_p2 = q_p * secondFreq + vec2(aurea.time.x * secondSpeed, 4.2);
        q_disp += d5_bubble_grad(q_p2) * secondAmt;
    }
    q_disp *= amplitude * 0.045;
    float q_r = length(d5_p(uv, falloffCenter));
    float q_fall = mix(1.0, smoothstep(falloffRadius, falloffRadius - falloffSoft, q_r),
                       clamp(falloffAmt, 0.0, 1.0));
    q_disp *= q_fall * d5_matte(uv);
    float q_l = length(q_disp);
    if (dispLimit > 0.001 && q_l > dispLimit) q_disp *= dispLimit / q_l;
    vec2 q_wuv = q_base - q_disp;
    return d5_done(d5_sample(q_wuv), uv, clamp(length(q_disp) * 9.0, 0.0, 1.0));
}
"""
    presets = [
        ("Default", {}),
        ("Heat Haze", {"amplitude": 0.35, "frequency": 22.0, "heatRise": 0.25, "freqRelY": 0.6, "shiftSpeed": [0.02, 0.0]}),
        ("Underwater", {"amplitude": 0.55, "frequency": 7.0, "octaves": 3, "shiftSpeed": [0.06, 0.03], "finSaturation": 1.1, "finTemp": -0.3}),
        ("Big Soft Bubbles", {"amplitude": 0.8, "frequency": 4.0, "octaves": 2, "detailAmt": 0.15}),
        ("Fine Diffusion", {"amplitude": 0.18, "frequency": 38.0, "octaves": 4, "detailAmt": 0.7}),
        ("Curl Smoke Warp", {"bubbleMode": 1, "amplitude": 0.6, "frequency": 9.0, "octaves": 3, "flowAngleAmt": 0.8}),
        ("Cellular Glass", {"bubbleMode": 2, "amplitude": 0.5, "frequency": 12.0, "chromaAmt": 0.5}),
        ("Domain Melt", {"bubbleMode": 3, "amplitude": 0.9, "frequency": 6.0, "octaves": 3, "secondAmt": 0.5}),
        ("Two Layer Currents", {"secondAmt": 0.9, "secondFreq": 0.35, "amplitude": 0.45, "frequency": 11.0}),
        ("Centered Bubble Field", {"falloffAmt": 1.0, "falloffRadius": 0.55, "falloffSoft": 0.35, "amplitude": 0.85, "frequency": 8.0}),
        ("Anisotropic Streaks", {"freqRelX": 3.2, "freqRelY": 0.4, "amplitude": 0.5, "frequency": 14.0}),
        ("Inverted Warp", {"amplitude": -0.6, "frequency": 10.0, "rotWarp": 30.0}),
        ("Fast Rising Heat", {"heatRise": 0.8, "amplitude": 0.45, "frequency": 18.0, "freqRelY": 0.5}),
        ("Extreme Liquid", {"amplitude": 1.5, "frequency": 8.0, "octaves": 4, "bubbleMode": 3, "chromaAmt": 0.8}),
    ]
    write_plugin("warp-bubble", "S_WarpBubble", "Distort",
                 "Smooth noise warp for heat diffusion and underwater distortion.",
                 params, presets, [{"glsl": glsl}], margin=192)


def warp_fish_eye():
    params = [
        F("amount", "Amount", 1.0, -3.0, 4.0),
        P("center", "Center", [0.5, 0.5]),
        F("zDist", "Z Dist", 1.0, 0.2, 4.0),
        A("rotate", "Rotate", 0),
        P("shiftOrig", "Shift Orig", [0, 0]),
        E("lensMode", "Lens Mode",
          ["Fish-Eye Sphere", "Barrel", "Pincushion", "Stereographic", "Equisolid"], 0),
        F("radius", "Lens Radius", 1.0, 0.1, 3.0),
        F("aspectRel", "Aspect Rel", 1.0, 0.2, 4.0),
        F("curvePower", "Curve Power", 1.6, 0.2, 6.0),
        F("centerMag", "Center Magnification", 1.0, 0.0, 3.0),
        F("edgePull", "Edge Pull", 0.0, -2.0, 2.0),
        F("cropAmt", "Crop Amount", 0.0, 0.0, 1.0),
        F("edgeFade", "Edge Fade", 0.08, 0.0, 1.0),
        F("glassShade", "Glass Shading", 0.0, 0.0, 1.0),
        C("shadeColor", "Shading Color", "#10203a"),
        F("reflectAmt", "Glass Reflection", 0.0, 0.0, 1.0),
        C("reflectColor", "Reflection Color", "#cfe6ff"),
        A("reflectAngle", "Reflection Angle", -35),
        F("radialChroma", "Radial Chromatic", 0.0, 0.0, 3.0),
        F("pulseAmt", "Pulse Amount", 0.0, 0.0, 1.0),
        F("pulseSpeed", "Pulse Speed", 1.0, 0.0, 8.0),
    ] + tail() + finishing()
    glsl = D5 + r"""
vec4 aurea_main(vec2 uv) {
    float q_amt = amount * (1.0 + pulseAmt * 0.35 * sin(aurea.time.x * pulseSpeed * 6.2831853));
    vec2 q_d = d5_p(uv, center);
    q_d.x *= aspectRel;
    q_d = fx_rot(q_d, rotate);
    float q_r = length(q_d);
    float q_rn = q_r / max(radius * 0.72, 0.01);
    int q_mode = int(floor(lensMode + 0.5));
    float q_scale = 1.0;
    if (q_mode == 0) {
        q_scale = mix(1.0 / (1.0 + q_amt * 0.85 * centerMag), 1.0,
                      pow(clamp(q_rn, 0.0, 1.4), curvePower) * 0.72);
    } else if (q_mode == 1) {
        q_scale = 1.0 - q_amt * 0.38 * centerMag * exp(-q_rn * q_rn * curvePower);
    } else if (q_mode == 2) {
        q_scale = 1.0 + abs(q_amt) * 0.42 * centerMag * exp(-q_rn * q_rn * curvePower);
    } else if (q_mode == 3) {
        float q_theta = atan(q_rn * (0.6 + abs(q_amt) * 0.55));
        q_scale = (q_r > 0.0001) ? (tan(q_theta * 0.5) * 2.0 / max(q_rn, 0.001)) * 0.62 : 1.0;
        q_scale = mix(1.0, q_scale, clamp(abs(q_amt) * centerMag, 0.0, 1.5));
        if (q_amt < 0.0) q_scale = 2.0 - q_scale;
    } else {
        float q_s = sin(clamp(q_rn, 0.0, 1.5) * (0.7 + abs(q_amt) * 0.4));
        q_scale = (q_r > 0.0001) ? q_s / max(q_rn, 0.001) * 0.85 : 1.0;
        q_scale = mix(1.0, q_scale, clamp(abs(q_amt) * centerMag, 0.0, 1.5));
        if (q_amt < 0.0) q_scale = 2.0 - q_scale;
    }
    q_scale *= 1.0 + edgePull * smoothstep(0.55, 1.3, q_rn);
    q_scale = clamp(q_scale, 0.02, 6.0);
    float q_m = d5_matte(uv);
    vec2 q_src_d = q_d * mix(1.0, q_scale * zDist, q_m);
    q_src_d.x /= aspectRel;
    vec2 q_wuv = d5_unp(q_src_d, center) + shiftOrig;
    vec2 q_coff = (q_r > 0.0001) ? normalize(q_d) * radialChroma * q_rn * 0.01 : vec2(0.0);
    vec4 q_res;
    if (radialChroma > 0.001) {
        vec4 q_cr = d5_sample(q_wuv + q_coff);
        vec4 q_cg = d5_sample(q_wuv);
        vec4 q_cb = d5_sample(q_wuv - q_coff);
        q_res = vec4(q_cr.r, q_cg.g, q_cb.b, q_cg.a);
    } else {
        q_res = d5_sample(q_wuv);
    }
    float q_crop_r = radius * (1.05 - cropAmt * 0.45);
    float q_alpha_k = mix(1.0, smoothstep(q_crop_r, q_crop_r - max(edgeFade, 0.001), q_r),
                          clamp(cropAmt * 2.0, 0.0, 1.0));
    q_res *= q_alpha_k;
    if (glassShade > 0.001) {
        float q_sh = smoothstep(0.35, 1.25, q_rn) * glassShade;
        q_res.rgb = mix(q_res.rgb, shadeColor.rgb * q_res.a, q_sh * 0.55);
    }
    if (reflectAmt > 0.001) {
        vec2 q_rd = fx_rot(vec2(1.0, 0.0), reflectAngle);
        float q_band = exp(-pow(dot(q_d, q_rd) * 2.6 - 0.35, 2.0) * 3.0)
                     * smoothstep(1.25, 0.25, q_rn);
        q_res.rgb += reflectColor.rgb * q_band * reflectAmt * 0.35 * max(q_res.a, 0.25);
    }
    return d5_done(q_res, uv, clamp(abs(1.0 - q_scale), 0.0, 1.0));
}
"""
    presets = [
        ("Default", {}),
        ("Classic Fish-Eye", {"amount": 1.6, "radius": 0.95, "cropAmt": 0.35, "edgeFade": 0.12}),
        ("Bug Eye", {"amount": -1.4, "zDist": 2.2, "centerMag": 1.4}),
        ("Peephole", {"amount": 2.4, "radius": 0.62, "cropAmt": 0.8, "edgeFade": 0.06, "glassShade": 0.7}),
        ("Barrel Lens", {"lensMode": 1, "amount": 1.3, "curvePower": 2.2}),
        ("Pincushion", {"lensMode": 2, "amount": 1.5, "centerMag": 1.2}),
        ("Stereographic Planet", {"lensMode": 3, "amount": 1.8, "radius": 1.15}),
        ("Equisolid Dome", {"lensMode": 4, "amount": 1.6, "glassShade": 0.4, "reflectAmt": 0.35}),
        ("Glass Orb", {"amount": 2.0, "radius": 0.8, "cropAmt": 0.65, "glassShade": 0.55, "reflectAmt": 0.7, "radialChroma": 0.8}),
        ("Wide Anamorphic", {"aspectRel": 1.7, "amount": 1.4, "radius": 1.2}),
        ("Off Center Lens", {"center": [0.36, 0.42], "amount": 1.7, "rotate": 18.0}),
        ("Pulsing Lens", {"pulseAmt": 0.8, "pulseSpeed": 1.6, "amount": 1.5}),
        ("Subtle Correction Warp", {"amount": 0.35, "centerMag": 0.7, "curvePower": 2.6}),
        ("Extreme Dome", {"amount": 3.2, "radius": 1.25, "radialChroma": 1.6, "finVignette": 35.0}),
    ]
    write_plugin("warp-fish-eye", "S_WarpFishEye", "Distort",
                 "Expands the centre of the layer as if viewed through a fish-eye lens.",
                 params, presets, [{"glsl": glsl}], margin=512)

def warp_polar():
    params = [
        A("angle", "Angle", 0),
        F("angleRep", "Angle Repeats", 1.0, 0.05, 24.0),
        P("center", "Center", [0.5, 0.5]),
        P("stretch", "Stretch", [1, 1]),
        F("innerR", "Inner Radius", 0.028, -0.5, 2.0),
        F("outerR", "Outer Radius", 0.84, 0.02, 3.0),
        F("softOuter", "Soften Outer Edge", 0.0, 0.0, 1.0),
        F("softInner", "Soften Inner Edge", 0.0, 0.0, 1.0),
        E("softMode", "Soften Edge Mode", ["Blur", "Fade", "Blur + Fade"], 0),
        F("softSeam", "Soften Seam", 0.0, 0.0, 1.0),
        E("polarMode", "Polar Mode",
          ["Disk", "Inverse Polar", "Spiral Disk", "Log Polar"], 0),
        F("spiralAmt", "Spiral Amount", 0.35, -4.0, 4.0),
        F("logAmt", "Log Amount", 1.0, 0.05, 6.0),
        F("radiusCurve", "Radius Curve", 1.0, 0.1, 5.0),
        F("angleSpeed", "Angle Speed (deg/s)", 0.0, -180.0, 180.0),
        B("flipVertical", "Flip Vertical", False),
        B("flipHorizontal", "Flip Horizontal", False),
        B("repeatMirror", "Mirror Repeats", False),
        F("bgOpacity", "Background Opacity (%)", 0.0, 0.0, 100.0),
        C("bgColor", "Background Color", "#0a0d18"),
        F("edgeGlow", "Edge Glow", 0.0, 0.0, 2.0),
        C("glowColor", "Glow Color", "#7fb4ff"),
        F("centerHoleFade", "Center Hole Fade", 0.0, 0.0, 1.0),
    ] + tail(wrap_x=2, wrap_y=0) + finishing()
    glsl = D5 + r"""
vec4 aurea_main(vec2 uv) {
    int q_mode = int(floor(polarMode + 0.5));
    float q_ang = angle + radians(angleSpeed) * aurea.time.x;
    vec2 q_wuv;
    float q_field = 0.5;
    float q_edge_k = 1.0;
    float q_seam_k = 0.0;
    if (q_mode == 1) {
        vec2 q_d = uv - vec2(0.5);
        float q_u = fract(atan(q_d.y, q_d.x) / 6.2831853 * angleRep + q_ang / 6.2831853);
        float q_v = clamp(length(q_d) * 2.0, 0.0, 1.0);
        q_v = pow(q_v, radiusCurve);
        q_wuv = vec2(q_u, q_v);
        q_field = q_v;
    } else {
        vec2 q_d = d5_p(uv, center) / max(stretch, vec2(0.01));
        float q_r = length(q_d) * 2.0;
        float q_theta = atan(q_d.y, q_d.x);
        float q_v = (q_r - innerR) / max(outerR - innerR, 0.001);
        if (q_mode == 3) q_v = log(1.0 + max(q_v, 0.0) * logAmt) / log(1.0 + logAmt);
        q_v = pow(clamp(q_v, -0.5, 1.5), radiusCurve);
        float q_u = (q_theta / 6.2831853 + 0.5) * angleRep + q_ang / 6.2831853;
        if (q_mode == 2) q_u += spiralAmt * q_v;
        if (repeatMirror > 0.5) {
            float q_rep = floor(q_u);
            q_u = fract(q_u);
            if (mod(q_rep, 2.0) > 0.5) q_u = 1.0 - q_u;
        }
        float q_su = flipHorizontal > 0.5 ? 1.0 - q_u : q_u;
        float q_sv = flipVertical > 0.5 ? q_v : 1.0 - q_v;
        q_wuv = vec2(q_su, q_sv);
        q_field = clamp(q_v, 0.0, 1.0);
        float q_soft_o = max(softOuter, 0.0001);
        float q_soft_i = max(softInner, 0.0001);
        int q_sm = int(floor(softMode + 0.5));
        if (q_sm != 0) {
            q_edge_k = smoothstep(1.0 + q_soft_o, 1.0 - q_soft_o * 0.25, q_v)
                     * smoothstep(-q_soft_i, q_soft_i * 0.25, q_v);
            if (softOuter < 0.001) q_edge_k *= step(q_v, 1.0);
            if (softInner < 0.001) q_edge_k *= step(0.0, q_v);
        }
        if (centerHoleFade > 0.001)
            q_edge_k *= smoothstep(0.0, centerHoleFade * 0.4, q_v);
        float q_frac_u = abs(fract(q_u) - 0.5) * 2.0;
        q_seam_k = smoothstep(1.0, 1.0 - max(softSeam, 0.0001), q_frac_u)
                 * step(0.001, softSeam);
    }
    float q_m = d5_matte(uv);
    q_wuv = mix(uv, q_wuv, q_m);
    vec4 q_res = d5_sample(q_wuv);
    if (q_seam_k > 0.001) {
        vec2 q_mirror = vec2(2.0 * floor(q_wuv.x) + 1.0 - q_wuv.x, q_wuv.y);
        q_res = mix(q_res, d5_sample(q_mirror), q_seam_k * 0.5);
    }
    q_res *= mix(1.0, q_edge_k, q_m);
    if (bgOpacity > 0.01) {
        float q_bg = (bgOpacity / 100.0) * (1.0 - clamp(q_res.a, 0.0, 1.0));
        q_res.rgb += bgColor.rgb * q_bg;
        q_res.a = clamp(q_res.a + q_bg, 0.0, 1.0);
    }
    if (edgeGlow > 0.001) {
        float q_g = exp(-pow((q_field - 1.0) * 9.0, 2.0))
                  + exp(-pow(q_field * 9.0, 2.0)) * 0.6;
        q_res.rgb += glowColor.rgb * q_g * edgeGlow * 0.22;
        q_res.a = clamp(q_res.a + q_g * edgeGlow * 0.12, 0.0, 1.0);
    }
    return d5_done(q_res, uv, q_field);
}
"""
    presets = [
        ("Default", {}),
        ("Tiny Planet", {"innerR": 0.02, "outerR": 0.95, "angle": 25.0, "flipVertical": True}),
        ("Donut Ring", {"innerR": 0.42, "outerR": 0.92, "softInner": 0.08, "softMode": 2, "edgeGlow": 0.7}),
        ("Triple Repeat Disk", {"angleRep": 3.0, "innerR": 0.12, "outerR": 0.9, "repeatMirror": True}),
        ("Spiral Galaxy Disk", {"polarMode": 2, "spiralAmt": 1.4, "angleSpeed": 12.0, "innerR": 0.05}),
        ("Log Tunnel", {"polarMode": 3, "logAmt": 3.2, "innerR": 0.0, "outerR": 1.15}),
        ("Inverse Unwrap", {"polarMode": 1, "radiusCurve": 1.4, "wrapY": 3}),
        ("Ellipse Disk", {"stretch": [1.45, 0.72], "outerR": 0.95, "angle": -20.0}),
        ("Soft Seam Wrap", {"angleRep": 2.0, "softSeam": 0.55, "softOuter": 0.12, "softMode": 2}),
        ("Dark Backdrop Disk", {"bgOpacity": 100.0, "outerR": 0.8, "edgeGlow": 1.1, "finVignette": 25.0}),
        ("Center Hole Portal", {"innerR": 0.3, "centerHoleFade": 0.8, "softInner": 0.15, "softMode": 1, "edgeGlow": 1.4}),
        ("Spinning Mandala", {"angleRep": 6.0, "repeatMirror": True, "angleSpeed": 24.0, "innerR": 0.08}),
        ("Flipped Horizon Disk", {"flipVertical": True, "flipHorizontal": True, "angle": 140.0, "outerR": 0.88}),
        ("Extreme Spiral", {"polarMode": 2, "spiralAmt": 3.2, "angleRep": 2.0, "radiusCurve": 0.55, "chromaAmt": 0.7}),
    ]
    write_plugin("warp-polar", "S_WarpPolar", "Distort",
                 "Warps the layer into a rounded polar disk between inner and outer radii.",
                 params, presets, [{"glsl": glsl}], margin=512)


def warp_puddle():
    params = [
        F("amplitude", "Amplitude", 0.1, -1.0, 1.0),
        F("frequency", "Frequency", 8.0, 0.1, 60.0),
        F("relHeight", "Rel Height", 0.75, 0.05, 4.0),
        A("rotPuddle", "Rotate Puddle", 0),
        P("center", "Center", [0.5, 0.5]),
        F("phaseStart", "Phase Start", 0.0, -10.0, 10.0),
        F("phaseSpeed", "Phase Speed", 1.0, -8.0, 8.0),
        F("innerR", "Inner Radius", 0.0, -0.5, 2.0),
        F("innerSoft", "Inner Softness", 0.1, 0.005, 2.0),
        F("outerR", "Outer Radius", 1.4, 0.02, 4.0),
        F("outerSoft", "Outer Softness", 0.42, 0.005, 2.0),
        F("zDist", "Z Dist", 1.0, 0.2, 3.0),
        E("waveMode", "Wave Mode",
          ["Concentric", "Ripple Rings", "Square Puddle", "Reflection Mix"], 0),
        F("decayAmt", "Decay Amount", 0.35, 0.0, 4.0),
        F("waveSharp", "Wave Sharpness", 1.0, 0.2, 6.0),
        F("harmonicAmt", "Harmonic Amount", 0.25, 0.0, 2.0),
        F("harmonicFreq", "Harmonic Frequency", 2.3, 0.2, 10.0),
        P("secondCenter", "Second Center", [0.72, 0.38]),
        F("secondAmt", "Second Ripple Amount", 0.0, 0.0, 2.0),
        F("secondPhase", "Second Phase", 0.0, -10.0, 10.0),
        F("reflectAmt", "Reflection Amount", 0.0, 0.0, 1.0),
        F("tintAmt", "Water Tint Amount", 0.0, 0.0, 1.0),
        C("tintColor", "Water Tint Color", "#1c4d66"),
        F("specAmt", "Specular Amount", 0.0, 0.0, 2.0),
        C("specColor", "Specular Color", "#dff4ff"),
    ] + tail() + finishing()
    glsl = D5 + r"""
vec3 d5_puddle_wave(vec2 q_uv, vec2 q_cen, float q_phase_off) {
    vec2 q_d = d5_p(q_uv, q_cen);
    q_d = fx_rot(q_d, rotPuddle);
    q_d.y /= max(relHeight, 0.01);
    int q_mode = int(floor(waveMode + 0.5));
    float q_r = (q_mode == 2) ? max(abs(q_d.x), abs(q_d.y)) : length(q_d);
    float q_phase = q_r * frequency * 6.2831853
                  - aurea.time.x * phaseSpeed * 6.2831853
                  + phaseStart * 6.2831853 + q_phase_off;
    float q_wave = cos(q_phase)
                 + harmonicAmt * cos(q_phase * harmonicFreq + 1.3);
    q_wave = sign(q_wave) * pow(abs(q_wave), waveSharp);
    if (q_mode == 1) q_wave *= exp(-abs(sin(q_phase * 0.5)) * 2.2);
    float q_fall = smoothstep(innerR - innerSoft, innerR + innerSoft, q_r)
                 * smoothstep(outerR + outerSoft, outerR - outerSoft, q_r);
    q_fall *= exp(-decayAmt * q_r);
    vec2 q_dir = (q_r > 0.0001) ? normalize(q_d) : vec2(1.0, 0.0);
    q_dir = fx_rot(q_dir, -rotPuddle);
    q_dir.x /= d5_aspect();
    return vec3(q_dir * q_wave * q_fall, q_wave * q_fall);
}
vec4 aurea_main(vec2 uv) {
    vec3 q_w = d5_puddle_wave(uv, center, 0.0);
    if (secondAmt > 0.001)
        q_w += d5_puddle_wave(uv, secondCenter, secondPhase * 6.2831853) * secondAmt;
    vec2 q_disp = q_w.xy * amplitude * 0.16 * d5_matte(uv);
    vec2 q_base = d5_unp(d5_p(uv, center) * zDist, center);
    vec2 q_wuv = q_base - q_disp;
    vec4 q_res = d5_sample(q_wuv);
    int q_mode = int(floor(waveMode + 0.5));
    float q_refl = reflectAmt + ((q_mode == 3) ? 0.45 : 0.0);
    if (q_refl > 0.001) {
        vec2 q_mirror = vec2(q_wuv.x, 2.0 * center.y - q_wuv.y);
        q_res = mix(q_res, d5_sample(q_mirror), clamp(q_refl, 0.0, 1.0) * 0.55);
    }
    if (tintAmt > 0.001)
        q_res.rgb = mix(q_res.rgb, tintColor.rgb * max(q_res.a, 0.001),
                        tintAmt * 0.45 * clamp(abs(q_w.z) + 0.25, 0.0, 1.0));
    if (specAmt > 0.001) {
        float q_spec = pow(clamp(q_w.z, 0.0, 1.0), 6.0) * specAmt;
        q_res.rgb += specColor.rgb * q_spec * 0.35 * max(q_res.a, 0.2);
    }
    return d5_done(q_res, uv, clamp(abs(q_w.z), 0.0, 1.0));
}
"""
    presets = [
        ("Default", {}),
        ("Rain Puddle", {"amplitude": 0.16, "frequency": 13.0, "phaseSpeed": 1.6, "secondAmt": 0.7, "specAmt": 0.7}),
        ("Deep Pond", {"amplitude": 0.22, "frequency": 6.0, "tintAmt": 0.55, "reflectAmt": 0.4, "phaseSpeed": 0.6}),
        ("Tight Ripples", {"frequency": 22.0, "amplitude": 0.08, "decayAmt": 0.8, "waveSharp": 1.8}),
        ("Single Ring Pulse", {"waveMode": 1, "frequency": 5.0, "amplitude": 0.3, "phaseSpeed": 1.4, "innerR": 0.08}),
        ("Square Puddle", {"waveMode": 2, "frequency": 9.0, "amplitude": 0.18, "rotPuddle": 24.0}),
        ("Reflection Pool", {"waveMode": 3, "reflectAmt": 0.6, "amplitude": 0.14, "tintAmt": 0.35}),
        ("Elliptical Lake", {"relHeight": 0.42, "frequency": 10.0, "amplitude": 0.18, "rotPuddle": -14.0}),
        ("Center Calm", {"innerR": 0.32, "innerSoft": 0.22, "amplitude": 0.24, "frequency": 9.0}),
        ("Edge Only Waves", {"innerR": 0.55, "innerSoft": 0.3, "outerR": 1.1, "amplitude": 0.26}),
        ("Inward Waves", {"phaseSpeed": -1.8, "amplitude": 0.18, "frequency": 11.0}),
        ("Two Drops", {"secondAmt": 1.0, "secondCenter": [0.28, 0.66], "amplitude": 0.17, "specAmt": 0.5}),
        ("Frozen Ripple", {"phaseSpeed": 0.0, "amplitude": 0.2, "frequency": 12.0, "finSaturation": 0.65, "finTemp": -0.4}),
        ("Storm Surface", {"amplitude": 0.42, "frequency": 16.0, "harmonicAmt": 0.8, "phaseSpeed": 2.6, "specAmt": 1.2, "chromaAmt": 0.5}),
    ]
    write_plugin("warp-puddle", "S_WarpPuddle", "Distort",
                 "Concentric puddle waves radiating from a centre over time.",
                 params, presets, [{"glsl": glsl}], margin=256)

def warp_vortex():
    params = [
        F("vortexStart", "Vortex Start (deg)", 36.0, -1080.0, 1080.0),
        F("vortexSpeed", "Vortex Speed (deg/s)", 0.0, -720.0, 720.0),
        A("angleOffset", "Angle Offset", 0),
        P("center", "Center", [0.5, 0.5]),
        F("zDist", "Z Dist", 1.0, 0.2, 3.0),
        F("innerRadius", "Inner Radius", 0.042, 0.0, 1.5),
        E("vortexMode", "Vortex Mode",
          ["Classic Vortex", "Spiral Galaxy", "Twirl Pinch", "Counter Vortex"], 0),
        F("falloffPower", "Falloff Power", 1.35, 0.1, 6.0),
        F("falloffRadius", "Falloff Radius", 0.85, 0.05, 3.0),
        F("outerRadius", "Outer Radius", 1.6, 0.1, 4.0),
        F("outerSoft", "Outer Softness", 0.5, 0.01, 2.0),
        F("radialPull", "Radial Pull", 0.0, -2.0, 2.0),
        F("pinchAmt", "Pinch Amount", 0.0, -2.0, 2.0),
        F("spiralTight", "Spiral Tightness", 1.0, 0.0, 8.0),
        F("centerZoom", "Center Zoom", 0.0, -2.0, 3.0),
        F("aspectRel", "Aspect Rel", 1.0, 0.2, 4.0),
        F("edgeFade", "Edge Fade", 0.0, 0.0, 1.0),
        F("glowAmt", "Core Glow", 0.0, 0.0, 2.0),
        C("glowColor", "Core Glow Color", "#9fd0ff"),
        F("radialChroma", "Radial Chromatic", 0.0, 0.0, 3.0),
        F("pulseAmt", "Pulse Amount", 0.0, 0.0, 1.0),
    ] + tail() + finishing()
    glsl = D5 + r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_d = d5_p(uv, center);
    q_d.x *= aspectRel;
    float q_r = length(q_d);
    float q_total = radians(vortexStart + vortexSpeed * aurea.time.x);
    q_total *= 1.0 + pulseAmt * 0.3 * sin(aurea.time.x * 6.2831853);
    int q_mode = int(floor(vortexMode + 0.5));
    float q_fall = pow(clamp(1.0 - q_r / max(falloffRadius, 0.01), 0.0, 1.0), falloffPower);
    q_fall = mix(q_fall, 1.0, 0.22);
    q_fall *= smoothstep(outerRadius + outerSoft, outerRadius - outerSoft, q_r);
    q_fall *= smoothstep(0.0, max(innerRadius, 0.0001), q_r) * 0.85 + 0.15;
    float q_twist = q_total * (0.35 + q_fall * 2.4);
    if (q_mode == 1) q_twist += spiralTight * exp(-q_r * 2.2) * sign(q_total + 0.0001);
    if (q_mode == 3) q_twist = q_total * (q_fall * 3.2 - 0.9);
    float q_m = d5_matte(uv);
    q_twist *= q_m;
    float q_pull = 1.0 + radialPull * q_fall * 0.35 * q_m;
    if (q_mode == 2) q_pull *= 1.0 - pinchAmt * exp(-q_r * q_r * 7.0) * 0.45;
    else q_pull *= 1.0 - pinchAmt * exp(-q_r * q_r * 7.0) * 0.2;
    q_pull *= 1.0 / (1.0 + centerZoom * exp(-q_r * q_r * 5.0));
    vec2 q_src_d = fx_rot(q_d, -q_twist - angleOffset * q_m) * q_pull * zDist;
    q_src_d.x /= aspectRel;
    vec2 q_wuv = d5_unp(q_src_d, center);
    vec2 q_coff = (q_r > 0.0001) ? normalize(q_d) * radialChroma * 0.008 : vec2(0.0);
    vec4 q_res;
    if (radialChroma > 0.001) {
        vec4 q_cr = d5_sample(q_wuv + q_coff);
        vec4 q_cg = d5_sample(q_wuv);
        vec4 q_cb = d5_sample(q_wuv - q_coff);
        q_res = vec4(q_cr.r, q_cg.g, q_cb.b, q_cg.a);
    } else {
        q_res = d5_sample(q_wuv);
    }
    if (edgeFade > 0.001)
        q_res *= mix(1.0, smoothstep(outerRadius, outerRadius - 0.35, q_r), edgeFade);
    if (glowAmt > 0.001) {
        float q_g = exp(-q_r * q_r * 14.0) * glowAmt;
        q_res.rgb += glowColor.rgb * q_g * 0.3;
        q_res.a = clamp(q_res.a + q_g * 0.15, 0.0, 1.0);
    }
    return d5_done(q_res, uv, clamp(abs(q_twist) * 0.45, 0.0, 1.0));
}
"""
    presets = [
        ("Default", {}),
        ("Gentle Swirl", {"vortexStart": 18.0, "falloffPower": 1.8, "falloffRadius": 0.7}),
        ("Whirlpool", {"vortexStart": 150.0, "radialPull": 0.7, "pinchAmt": 0.8, "centerZoom": 0.6}),
        ("Spiral Galaxy", {"vortexMode": 1, "vortexStart": 90.0, "spiralTight": 2.6, "vortexSpeed": 14.0, "glowAmt": 0.9}),
        ("Twirl Pinch", {"vortexMode": 2, "vortexStart": 210.0, "pinchAmt": 1.4, "falloffRadius": 0.62}),
        ("Counter Vortex", {"vortexMode": 3, "vortexStart": 120.0, "falloffPower": 0.9}),
        ("Spinning Vortex", {"vortexStart": 45.0, "vortexSpeed": 95.0, "radialChroma": 0.7}),
        ("Reverse Spin", {"vortexStart": -70.0, "vortexSpeed": -60.0, "glowAmt": 0.5}),
        ("Off Center Storm", {"center": [0.34, 0.4], "vortexStart": 130.0, "aspectRel": 1.25}),
        ("Tight Core", {"innerRadius": 0.16, "falloffRadius": 0.45, "vortexStart": 240.0, "centerZoom": 1.2}),
        ("Wide Slow Twist", {"falloffRadius": 1.6, "falloffPower": 0.7, "vortexStart": 55.0, "outerRadius": 2.4}),
        ("Pulsing Portal", {"pulseAmt": 0.85, "vortexStart": 110.0, "glowAmt": 1.3, "edgeFade": 0.5}),
        ("Rotated Vortex", {"angleOffset": 55.0, "vortexStart": 95.0, "radialPull": -0.6}),
        ("Extreme Maelstrom", {"vortexStart": 420.0, "spiralTight": 3.5, "vortexMode": 1, "radialChroma": 1.5, "finSaturation": 1.25}),
    ]
    write_plugin("warp-twist", "S_WarpVortex", "Distort",
                 "Twists the layer into a vortex about a centre point.",
                 params, presets, [{"glsl": glsl}], margin=512)


def warp_waves():
    params = [
        F("amplitude", "Amplitude", 0.1, -1.0, 1.0),
        F("frequency", "Frequency", 8.0, 0.1, 60.0),
        A("angle", "Angle", 45),
        A("dispAngle", "Displace Angle", 90),
        F("phaseStart", "Phase Start", 0.0, -10.0, 10.0),
        F("phaseSpeed", "Phase Speed", 0.0, -8.0, 8.0),
        F("zDist", "Z Dist", 1.0, 0.2, 3.0),
        E("waveMode", "Wave Shape",
          ["Sine", "Triangle", "Soft Square", "Sawtooth", "Noise Waves"], 0),
        F("waveSharp", "Wave Sharpness", 1.0, 0.2, 6.0),
        F("harmonicAmt", "Harmonic Amount", 0.0, 0.0, 2.0),
        F("harmonicFreq", "Harmonic Frequency", 2.0, 0.2, 12.0),
        F("harmonicPhase", "Harmonic Phase", 0.0, -10.0, 10.0),
        F("secondAmt", "Second Wave Amount", 0.0, 0.0, 2.0),
        F("secondFreq", "Second Wave Frequency", 5.0, 0.1, 40.0),
        A("secondAngle", "Second Wave Angle", -30),
        F("secondSpeed", "Second Wave Speed", 0.5, -8.0, 8.0),
        F("envAmt", "Envelope Amount", 0.0, 0.0, 1.0),
        F("envFreq", "Envelope Frequency", 1.5, 0.05, 20.0),
        P("decayCenter", "Decay Center", [0.5, 0.5]),
        F("decayRadius", "Decay Radius", 0.9, 0.05, 3.0),
        F("decayAmt", "Decay Amount", 0.0, 0.0, 1.0),
        F("crestAmt", "Crest Highlight", 0.0, 0.0, 2.0),
        C("crestColor", "Crest Color", "#e8f6ff"),
    ] + tail() + finishing()
    glsl = D5 + r"""
float d5_wave_shape(float q_phase) {
    int q_mode = int(floor(waveMode + 0.5));
    float q_s = sin(q_phase);
    float q_v = q_s;
    if (q_mode == 1) q_v = asin(clamp(q_s, -1.0, 1.0)) * 0.63662;
    if (q_mode == 2) q_v = tanh(q_s * 2.6);
    if (q_mode == 3) q_v = fract(q_phase / 6.2831853) * 2.0 - 1.0;
    if (q_mode == 4) q_v = sx_fbm(vec2(q_phase * 0.22, 3.7), 3) * 2.0 - 1.0;
    return sign(q_v) * pow(abs(q_v), waveSharp);
}
vec4 aurea_main(vec2 uv) {
    vec2 q_cen = vec2(0.5);
    vec2 q_p = d5_p(uv, q_cen);
    vec2 q_wave_dir = fx_rot(vec2(1.0, 0.0), angle);
    vec2 q_disp_dir = fx_rot(vec2(1.0, 0.0), angle + dispAngle);
    float q_coord = dot(q_p, q_wave_dir);
    float q_phase = q_coord * frequency * 6.2831853
                  + phaseStart * 6.2831853
                  - aurea.time.x * phaseSpeed * 6.2831853;
    float q_wave = d5_wave_shape(q_phase)
                 + harmonicAmt * d5_wave_shape(q_phase * harmonicFreq
                                               + harmonicPhase * 6.2831853);
    float q_env = mix(1.0, 0.5 + 0.5 * sin(dot(q_p, vec2(-q_wave_dir.y, q_wave_dir.x))
                    * envFreq * 6.2831853), clamp(envAmt, 0.0, 1.0));
    float q_decay = mix(1.0, smoothstep(decayRadius, decayRadius * 0.25,
                        length(d5_p(uv, decayCenter))), clamp(decayAmt, 0.0, 1.0));
    vec2 q_disp = q_disp_dir * q_wave * q_env * q_decay;
    if (secondAmt > 0.001) {
        vec2 q_dir2 = fx_rot(vec2(1.0, 0.0), secondAngle);
        vec2 q_ddir2 = fx_rot(vec2(1.0, 0.0), secondAngle + dispAngle);
        float q_ph2 = dot(q_p, q_dir2) * secondFreq * 6.2831853
                    - aurea.time.x * secondSpeed * 6.2831853;
        q_disp += q_ddir2 * d5_wave_shape(q_ph2) * secondAmt;
    }
    q_disp *= amplitude * 0.22 * d5_matte(uv);
    q_disp.x /= d5_aspect();
    vec2 q_base = d5_unp(q_p * zDist, q_cen);
    vec4 q_res = d5_sample(q_base - q_disp);
    if (crestAmt > 0.001) {
        float q_crest = pow(clamp(q_wave, 0.0, 1.0), 8.0) * crestAmt;
        q_res.rgb += crestColor.rgb * q_crest * 0.28 * max(q_res.a, 0.2);
    }
    return d5_done(q_res, uv, clamp(abs(q_wave) * 0.7, 0.0, 1.0));
}
"""
    presets = [
        ("Default", {}),
        ("Gentle Flag Wave", {"amplitude": 0.14, "frequency": 4.0, "angle": 0.0, "dispAngle": 90.0, "phaseSpeed": 0.7}),
        ("Heat Shimmer Lines", {"amplitude": 0.05, "frequency": 26.0, "angle": 90.0, "phaseSpeed": 1.8}),
        ("Diagonal Ripple", {"angle": 45.0, "dispAngle": 45.0, "amplitude": 0.18, "frequency": 10.0, "phaseSpeed": 0.9}),
        ("Triangle Zigzag", {"waveMode": 1, "amplitude": 0.2, "frequency": 9.0, "waveSharp": 0.7}),
        ("Soft Square Bands", {"waveMode": 2, "amplitude": 0.16, "frequency": 6.0, "crestAmt": 0.6}),
        ("Sawtooth Shear", {"waveMode": 3, "amplitude": 0.22, "frequency": 7.0, "angle": 20.0}),
        ("Noise Waves", {"waveMode": 4, "amplitude": 0.24, "frequency": 6.0, "phaseSpeed": 0.5}),
        ("Cross Waves", {"secondAmt": 0.9, "secondAngle": -55.0, "amplitude": 0.15, "frequency": 8.0, "phaseSpeed": 0.8}),
        ("Harmonic Water", {"harmonicAmt": 0.65, "harmonicFreq": 2.7, "amplitude": 0.15, "frequency": 7.0, "crestAmt": 0.8, "phaseSpeed": 1.1}),
        ("Envelope Swell", {"envAmt": 0.9, "envFreq": 2.2, "amplitude": 0.26, "frequency": 9.0}),
        ("Center Decay Ripple", {"decayAmt": 0.95, "decayRadius": 0.75, "amplitude": 0.3, "frequency": 11.0}),
        ("Longitudinal Stretch", {"dispAngle": 0.0, "amplitude": 0.2, "frequency": 8.0, "angle": 30.0}),
        ("Extreme Wave Warp", {"amplitude": 0.5, "frequency": 13.0, "harmonicAmt": 0.8, "secondAmt": 0.7, "chromaAmt": 0.8, "phaseSpeed": 1.6}),
    ]
    write_plugin("warp-waves", "S_WarpWaves", "Distort",
                 "Warps the layer by a travelling wave pattern at any angle.",
                 params, presets, [{"glsl": glsl}], margin=256)


if __name__ == "__main__":
    distort()
    distort_rgb()
    shake()
    warp_bubble()
    warp_fish_eye()
    warp_polar()
    warp_puddle()
    warp_vortex()
    warp_waves()
