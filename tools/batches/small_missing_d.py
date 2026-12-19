#!/usr/bin/env python3
"""Small-missing batch D: Satori / Pixel Sorter Studio / Zaebects omissions.

Audit (docs/research/small_missing_d.md): Satori's 9 AE effects are all
already covered -> nothing new. Pixel Sorter Studio's current 20-product
docs list adds 13 missing; 11 implemented here (Face Director / Face
Swapper skipped: AI identity tools with no honest shader counterpart;
MAD PAINTER 2 is a version update of the existing MAD PAINTER).
Zaebects adds Oscilloscope, Fryer, Vectory, Slitscan and Lorenz System
(Modulation 2 is already covered by zb-modulation's v2 controls).
Writes claude-src/small_missing/<slug>/ only; refuses to overwrite a
folder whose plugin id is not one of this batch's. Reuses other_b_common
helpers (plug/preset/COMMON finishing). Own maths throughout.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from other_b_common import (  # noqa: E402
    A, B, C, E, F, I, OWN_COMMON, OWN_FINISH, P, SHARED,
    descriptions, plug, preset, validate_local,
)

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "claude-src" / "small_missing"


def L(i, label):
    return {"id": i, "type": "layerImage", "label": label}


STD = [
    I("seed", "Random Seed", 7, 0, 999),
    E("quality", "Quality", ["Fast (16 taps)", "Medium (32 taps)",
                              "High (48 taps)", "Ultra (64 taps)"], 1),
    E("edgeMode", "Edge Handling",
      ["Transparent", "Extend Edge Pixels", "Wrap Around", "Mirror"], 1),
    F("softenAmount", "Soften With Source Blur (%)", 0, 0, 100),
    F("detailEnhance", "Detail Enhance (%)", 0, -100, 200),
    F("detailRadius", "Detail Radius (px)", 6, 1, 60),
    F("chromaAmount", "Chromatic Shift (px)", 0, 0, 24),
    A("chromaAngle", "Chromatic Shift Angle", 90),
    F("highlightProtect", "Highlight Protect (%)", 0, 0, 100),
    F("shadowLift", "Shadow Lift (%)", 0, 0, 100),
    F("alphaFeather", "Alpha Feather (%)", 0, 0, 100),
    E("viewMode", "View", ["Result", "Alpha", "Luma", "Edges",
                           "Split With Original"], 0),
]

STD2 = [
    F("outBlackLevel", "Output Black Level (%)", 0, -30, 60),
    F("outWhiteLevel", "Output White Level (%)", 100, 40, 200),
    F("outAlphaGain", "Output Alpha Gain (%)", 100, 0, 200),
    F("preSharpen", "Pre Sharpen (%)", 0, 0, 150),
    F("preSharpenRadius", "Pre Sharpen Radius (px)", 3, 0.5, 20),
]

SD_COMMON = r"""
int sd_taps() { return ob_taps(quality); }
vec4 sd_src(vec2 q_uv) { return fx_src(ob_edge_uv(q_uv, edgeMode)); }
vec4 sd_blur(vec2 q_uv, float q_r) {
    if (q_r < 0.5) return sd_src(q_uv);
    vec4 q_sum = vec4(0.0); float q_w = 0.0;
    int q_taps = sd_taps();
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5) / float(q_taps);
        float q_a = float(q_i) * 2.39996323;
        float q_rr = q_r * sqrt(q_t);
        float q_ww = exp(-2.2 * q_t);
        q_sum += sd_src(q_uv + fx_uv(vec2(cos(q_a), sin(q_a)) * q_rr)) * q_ww;
        q_w += q_ww;
    }
    return q_sum / max(q_w, 1e-5);
}
// Cheap 8-tap ring blur for multi-scale work (pyramids, chroma, glow).
vec4 sd_blur8(vec2 q_uv, float q_r) {
    if (q_r < 0.5) return sd_src(q_uv);
    vec4 q_sum = sd_src(q_uv) * 2.0;
    for (int q_i = 0; q_i < 8; ++q_i) {
        float q_a = float(q_i) * 0.78539816;
        q_sum += sd_src(q_uv + fx_uv(vec2(cos(q_a), sin(q_a)) * q_r));
    }
    return q_sum / 10.0;
}
float sd_edge(vec2 q_uv) {
    vec2 q_d = fx_uv(vec2(1.5));
    float q_x = fx_luma(fx_straight(sd_src(q_uv + vec2(q_d.x, 0.0))).rgb)
              - fx_luma(fx_straight(sd_src(q_uv - vec2(q_d.x, 0.0))).rgb);
    float q_y = fx_luma(fx_straight(sd_src(q_uv + vec2(0.0, q_d.y))).rgb)
              - fx_luma(fx_straight(sd_src(q_uv - vec2(0.0, q_d.y))).rgb);
    float q_a = sd_src(q_uv + vec2(q_d.x, 0.0)).a
              - sd_src(q_uv - vec2(q_d.x, 0.0)).a;
    return clamp(length(vec2(q_x, q_y)) * 2.2 + abs(q_a), 0.0, 1.0);
}
vec2 sd_grad(vec2 q_uv, float q_r) {
    vec2 q_d = fx_uv(vec2(max(q_r, 0.5)));
    float q_x = fx_luma(fx_straight(sd_src(q_uv + vec2(q_d.x, 0.0))).rgb)
              - fx_luma(fx_straight(sd_src(q_uv - vec2(q_d.x, 0.0))).rgb);
    float q_y = fx_luma(fx_straight(sd_src(q_uv + vec2(0.0, q_d.y))).rgb)
              - fx_luma(fx_straight(sd_src(q_uv - vec2(0.0, q_d.y))).rgb);
    return vec2(q_x, q_y);
}
vec3 sd_sat(vec3 q_c, float q_amt) {
    float q_l = fx_luma(q_c);
    return max(mix(vec3(q_l), q_c, q_amt), vec3(0.0));
}
vec3 sd_hue_rot(vec3 q_c, float q_ang) {
    vec3 q_hsv = fx_rgb2hsv(max(q_c, vec3(0.0)));
    q_hsv.x = fract(q_hsv.x + q_ang / 6.2831853);
    return fx_hsv2rgb(q_hsv);
}
vec4 sd_post(vec4 q_eff, vec2 q_uv) {
    vec4 q_c = fx_straight(q_eff);
    vec4 q_src = fx_straight(sd_src(q_uv));
    if (softenAmount > 0.5) {
        vec4 q_b = fx_straight(sd_blur(q_uv, 4.0 + softenAmount * 0.22));
        q_c = mix(q_c, q_b, clamp(softenAmount * 0.01, 0.0, 1.0) * 0.85);
    }
    if (abs(detailEnhance) > 0.5) {
        vec4 q_b = fx_straight(sd_blur(q_uv, detailRadius));
        q_c.rgb += (q_src.rgb - q_b.rgb) * (detailEnhance * 0.01);
    }
    if (chromaAmount > 0.05) {
        vec2 q_off = fx_uv(fx_dir(chromaAngle) * chromaAmount);
        q_c.r += (fx_straight(sd_src(q_uv + q_off)).r - q_src.r) * 0.8;
        q_c.b += (fx_straight(sd_src(q_uv - q_off)).b - q_src.b) * 0.8;
    }
    if (shadowLift > 0.5) {
        float q_l = fx_luma(q_c.rgb);
        q_c.rgb += vec3(shadowLift * 0.01 * 0.22)
                 * pow(1.0 - clamp(q_l, 0.0, 1.0), 2.0);
    }
    if (highlightProtect > 0.5) {
        float q_k = highlightProtect * 0.01;
        q_c.rgb = mix(q_c.rgb,
                      q_c.rgb / (1.0 + max(q_c.rgb - vec3(0.75), vec3(0.0)) * 2.0),
                      q_k);
    }
    if (alphaFeather > 0.5) {
        float q_ba = sd_blur(q_uv, 2.0 + alphaFeather * 0.16).a;
        q_c.a = mix(q_c.a, q_ba, clamp(alphaFeather * 0.01, 0.0, 1.0));
    }
    if (preSharpen > 0.5) {
        vec4 q_b2 = fx_straight(sd_blur(q_uv, preSharpenRadius));
        q_c.rgb += (q_src.rgb - q_b2.rgb) * preSharpen * 0.01 * 0.8;
    }
    float q_ob = outBlackLevel * 0.01;
    float q_ow = max(outWhiteLevel * 0.01, q_ob + 0.05);
    q_c.rgb = clamp((q_c.rgb - q_ob) / (q_ow - q_ob), 0.0, 4.0)
            * (q_ow - q_ob) + q_ob;
    q_c.a = clamp(q_c.a * outAlphaGain * 0.01, 0.0, 1.0);
    int q_v = int(floor(viewMode + 0.5));
    if (q_v == 1) return fx_out(vec4(vec3(q_c.a), 1.0));
    if (q_v == 2) return fx_out(vec4(vec3(fx_luma(q_c.rgb)), 1.0));
    if (q_v == 3) return fx_out(vec4(vec3(sd_edge(q_uv)), 1.0));
    if (q_v == 4 && q_uv.x < 0.5) return sd_src(q_uv);
    return fx_out(q_c);
}
"""

SD_HIST = r"""
vec4 sd_hist(vec2 q_uv) {
    return textureLod(aurea_history, ob_edge_uv(q_uv, edgeMode), 0.0);
}
"""

WRAP = r"""
vec4 ob_effect_main(vec2 uv) { return sd_post(sd_core(uv), uv); }
"""

PLUGINS = []


def make(slug, name, vendor, vendor_disp, category, summary, core,
         presets, shader, margin=128, uses=None, deep=True):
    assert len(presets) == 13, (slug, len(presets))
    body = SD_COMMON + (SD_HIST if uses else "") + shader + WRAP
    # sd_post references every STD/STD2 param, so both always ship;
    # core must be 13-28 params to land in the 50-65 total bar.
    assert 13 <= len(core) <= 28, (slug, len(core))
    params = core + [dict(q) for q in STD] + [dict(q) for q in STD2]
    PLUGINS.append(plug(
        slug, name, vendor, vendor_disp, category, summary, params,
        [preset("Default")] + [preset(n, **kw) for n, kw in presets],
        [(1.0, body)], margin, uses=uses))


PS, PSD = "pssx", "Pixel Sorter Studio"
ZB, ZBD = "zbfx", "Zaebects"
PSCAT = "Pixel Sorter Studio"

# ================= Pixel Sorter Studio =================
make("pixel-sorter-4", "Pixel Sorter 4", PS, PSD, PSCAT,
     "The classic pixel-sorting glitch: runs of pixels inside a brightness "
     "(or saturation/hue/channel) threshold band are reordered along an "
     "angle into melting streaks, with stretch, pop, blocks, noise-broken "
     "strips, cycle/growth animation and matte/map outputs.",
     [E("sortMode", "Mode", ["Simple", "Advanced"], 1),
      F("thresholdLow", "Threshold <", 0.18, 0, 1),
      F("thresholdHigh", "Threshold >", 0.88, 0, 1),
      E("affect", "Affect (Shadows / Highlights)",
        ["Inside Thresholds", "Outside Thresholds"], 0),
      A("sortAngle", "Angle", 0),
      B("stretchOn", "Stretch", False),
      F("stretchFactor", "Stretch Factor (x)", 2, 1, 6),
      E("stretchPriority", "Stretch Priority",
        ["Sorted Pixels Win", "Source Wins"], 0),
      E("trigger", "Trigger",
        ["Luminosity", "Red", "Green", "Blue", "Minimum", "Maximum",
         "Saturation", "Hue"], 0),
      E("sortBy", "Sort By",
        ["Luminosity", "Red", "Green", "Blue", "Minimum", "Maximum",
         "Saturation", "Hue", "XOR"], 0),
      F("pop", "Pop (%)", 35, 0, 200),
      E("popWhere", "Pop Where",
        ["Everywhere", "Gradually", "Gradually Inverted"], 0),
      F("stripBlur", "Blur Along Strip (px)", 0, 0, 40),
      F("blockWidth", "Block Width (px)", 0, 0, 1024),
      F("blockHeight", "Block Height (px)", 0, 0, 256),
      B("invertSort", "Invert Sort", False),
      B("mirrorSort", "Mirror Sort", False),
      F("resolutionPct", "Resolution (%)", 100, 5, 100),
      F("cycle", "Cycle (%)", 0, -200, 200),
      F("animGrowth", "Anim Growth (%)", 100, 0, 200),
      F("stripOffset", "Offset (%)", 0, -100, 100),
      F("offsetRandom", "Offset Random (%)", 0, 0, 100),
      F("featherStart", "Feather Start (%)", 0, 0, 100),
      F("featherEnd", "Feather End (%)", 0, 0, 100),
      F("noiseAmount", "Noise Amount (%)", 12, 0, 100),
      F("noiseScale", "Noise Scale (px)", 90, 4, 600),
      E("outputMode", "Output Mode",
        ["Sorted Pixels", "Gradient", "First Pixel", "Last Pixel",
         "Matte", "Map"], 0),
      B("preserveAlpha", "Preserve Alpha Channel", True)],
     [("Simple Streaks", dict(sortMode=0, thresholdLow=0.35, sortAngle=0)),
      ("Vertical Melt", dict(sortAngle=90, thresholdLow=0.25,
                             thresholdHigh=0.95)),
      ("Diagonal Glitch", dict(sortAngle=38, pop=80, noiseAmount=35)),
      ("Dark Streaks", dict(affect=1, thresholdLow=0.55, thresholdHigh=0.9,
                            invertSort=True)),
      ("Hue Rainbow", dict(sortBy=7, trigger=6, thresholdLow=0.15,
                           thresholdHigh=1.0, pop=70)),
      ("XOR Harsh", dict(sortBy=8, pop=110, noiseAmount=45)),
      ("Stretched Smear", dict(stretchOn=True, stretchFactor=3.2,
                               thresholdLow=0.3)),
      ("Block Tiles", dict(blockWidth=180, blockHeight=42, sortAngle=0)),
      ("Chunky Pixels", dict(resolutionPct=22, blockHeight=18, pop=60)),
      ("Mirror Strips", dict(mirrorSort=True, sortAngle=90)),
      ("Flowing Cycle", dict(cycle=35, featherStart=25, featherEnd=25)),
      ("Growing Sort", dict(animGrowth=55, offsetRandom=40)),
      ("Strip Matte", dict(outputMode=4, thresholdLow=0.3))],
     r"""
float ps4_value(vec3 q_c, float q_mode) {
    int q_m = int(floor(q_mode + 0.5));
    vec3 q_s = fx_srgb(q_c);
    if (q_m == 1) return q_s.r;
    if (q_m == 2) return q_s.g;
    if (q_m == 3) return q_s.b;
    if (q_m == 4) return min(q_s.r, min(q_s.g, q_s.b));
    if (q_m == 5) return max(q_s.r, max(q_s.g, q_s.b));
    vec3 q_hsv = fx_rgb2hsv(q_s);
    if (q_m == 6) return q_hsv.y;
    if (q_m == 7) return q_hsv.x;
    if (q_m == 8) {
        float q_v = floor(fx_luma(q_s) * 255.0);
        return fract(q_v * 0.6180339 + floor(q_v / 16.0) * 0.318);
    }
    return fx_luma(q_s);
}
vec4 sd_core(vec2 uv) {
    vec2 q_uv = uv;
    if (resolutionPct < 99.0) {
        vec2 q_grid = max(aurea.region.zw * resolutionPct * 0.01, vec2(4.0));
        q_uv = (floor(uv * q_grid) + 0.5) / q_grid;
    }
    vec2 q_dir = vec2(cos(sortAngle), sin(sortAngle));
    vec2 q_perp = vec2(-q_dir.y, q_dir.x);
    if (blockHeight > 1.0) {
        float q_along = dot(fx_px(q_uv), q_dir);
        float q_across = floor(dot(fx_px(q_uv), q_perp) / blockHeight)
                       * blockHeight + blockHeight * 0.5;
        q_uv = fx_uv(q_dir * q_along + q_perp * q_across);
    }
    float q_lo = min(thresholdLow, thresholdHigh);
    float q_hi = max(thresholdLow, thresholdHigh);
    if (sortMode < 0.5) { q_lo = thresholdLow; q_hi = 1.0; }
    float q_strip_len = blockWidth > 8.0 ? blockWidth : 340.0;
    if (stretchOn > 0.5) q_strip_len *= stretchFactor;
    q_strip_len *= clamp(animGrowth * 0.01, 0.02, 2.0);
    float q_row = floor(dot(fx_px(q_uv), q_perp) / 3.0);
    float q_off = stripOffset * 0.01 * q_strip_len
                + (fx_hash(vec2(q_row, seed)) - 0.5)
                * offsetRandom * 0.01 * q_strip_len;
    vec2 q_center = q_uv + fx_uv(q_dir * q_off);
    // Sample the strip line; find the contiguous in-band run and my rank.
    float q_vals[25];
    vec4 q_cols[25];
    float q_inband[25];
    float q_step = q_strip_len / 24.0;
    for (int q_i = 0; q_i < 25; ++q_i) {
        float q_t = (float(q_i) - 12.0) * q_step;
        vec2 q_suv = q_center + fx_uv(q_dir * q_t);
        vec4 q_c = sd_src(q_suv);
        q_cols[q_i] = q_c;
        float q_trig = ps4_value(fx_straight(q_c).rgb, trigger);
        if (noiseAmount > 0.5) {
            q_trig += (fx_noise(fx_px(q_suv) / max(noiseScale, 2.0)
                                + vec2(seed)) - 0.5)
                    * noiseAmount * 0.01 * 0.9;
        }
        float q_in = step(q_lo, q_trig) * step(q_trig, q_hi);
        if (affect > 0.5) q_in = 1.0 - q_in;
        q_inband[q_i] = q_in;
        q_vals[q_i] = ps4_value(fx_straight(q_c).rgb, sortBy);
    }
    vec4 q_orig = sd_src(uv);
    if (q_inband[12] < 0.5 && outputMode < 3.5) return q_orig;
    int q_start = 12; int q_end = 12;
    for (int q_i = 11; q_i >= 0; --q_i) {
        if (q_inband[q_i] < 0.5) break;
        q_start = q_i;
    }
    for (int q_i = 13; q_i < 25; ++q_i) {
        if (q_inband[q_i] < 0.5) break;
        q_end = q_i;
    }
    float q_span = max(float(q_end - q_start), 1.0);
    float q_pos = (12.0 - float(q_start)) / q_span;
    float q_rank_target = q_pos;
    if (mirrorSort > 0.5) q_rank_target = 1.0 - abs(q_pos * 2.0 - 1.0);
    if (invertSort > 0.5) q_rank_target = 1.0 - q_rank_target;
    q_rank_target = fract(q_rank_target + cycle * 0.01 + 1.0);
    // Pick the in-band sample whose sort value sits at the target rank.
    vec4 q_best = q_cols[12];
    float q_best_err = 1e9;
    float q_first_v = 1e9; float q_last_v = -1e9;
    vec4 q_first = q_cols[12]; vec4 q_last = q_cols[12];
    for (int q_i = 0; q_i < 25; ++q_i) {
        if (q_i < q_start || q_i > q_end) continue;
        float q_below = 0.0; float q_total = 0.0;
        for (int q_j = 0; q_j < 25; ++q_j) {
            if (q_j < q_start || q_j > q_end) continue;
            q_total += 1.0;
            if (q_vals[q_j] < q_vals[q_i]) q_below += 1.0;
        }
        float q_rank = q_below / max(q_total - 1.0, 1.0);
        float q_err = abs(q_rank - q_rank_target);
        if (q_err < q_best_err) { q_best_err = q_err; q_best = q_cols[q_i]; }
        if (q_vals[q_i] < q_first_v) { q_first_v = q_vals[q_i]; q_first = q_cols[q_i]; }
        if (q_vals[q_i] > q_last_v) { q_last_v = q_vals[q_i]; q_last = q_cols[q_i]; }
    }
    int q_out = int(floor(outputMode + 0.5));
    if (q_out == 4) {
        float q_m = q_inband[12];
        return fx_out(vec4(vec3(q_m), 1.0));
    }
    if (q_out == 5) {
        return fx_out(vec4(q_pos, q_rank_target, q_inband[12], 1.0));
    }
    if (q_inband[12] < 0.5) return q_orig;
    vec4 q_res = q_best;
    if (q_out == 1) {
        vec3 q_grad = mix(fx_straight(q_first).rgb, fx_straight(q_last).rgb,
                          q_pos);
        q_res = fx_out(vec4(q_grad, q_orig.a));
    } else if (q_out == 2) q_res = q_first;
    else if (q_out == 3) q_res = q_last;
    if (stripBlur > 0.5) {
        vec4 q_b = (sd_src(q_uv + fx_uv(q_dir * stripBlur))
                  + sd_src(q_uv - fx_uv(q_dir * stripBlur))) * 0.5;
        q_res = mix(q_res, q_b, 0.45);
    }
    vec4 q_st = fx_straight(q_res);
    if (pop > 0.5) {
        float q_pw = 1.0;
        int q_pwm = int(floor(popWhere + 0.5));
        if (q_pwm == 1) q_pw = q_pos;
        else if (q_pwm == 2) q_pw = 1.0 - q_pos;
        float q_pk = pop * 0.01 * q_pw;
        q_st.rgb = sd_sat(q_st.rgb, 1.0 + q_pk * 0.9);
        q_st.rgb = (q_st.rgb - vec3(0.18)) * (1.0 + q_pk * 0.35) + vec3(0.18);
        q_st.rgb *= 1.0 + q_pk * 0.18;
    }
    float q_feather = 1.0;
    if (featherStart > 0.5)
        q_feather *= smoothstep(0.0, featherStart * 0.01, q_pos);
    if (featherEnd > 0.5)
        q_feather *= 1.0 - smoothstep(1.0 - featherEnd * 0.01, 1.0, q_pos);
    if (stretchOn > 0.5 && stretchPriority > 0.5) q_feather *= 0.75;
    q_st = mix(fx_straight(q_orig), q_st, clamp(q_feather, 0.0, 1.0));
    if (preserveAlpha > 0.5) q_st.a = q_orig.a;
    return fx_out(q_st);
}
""", margin=256)

make("voxel-sorter", "Voxel Sorter", PS, PSD, PSCAT,
     "Turns the clip into a 3D world of extruded blocks whose height comes "
     "from luma or a depth layer, then pixel-sorts the voxels along an "
     "axis, with bevels, roundness, specular, ambient occlusion and a "
     "tilt/orbit view. Depth is luma/layer based, no AI depth model.",
     [E("depthSource", "Depth", ["Use Luma", "Generate Depth (Approx)",
                                 "External Layer"], 0),
      L("depthLayer", "Depth Layer"),
      F("softenDepth", "Soften Depth (px)", 6, 0, 80),
      B("invertDepth", "Invert Depth", False),
      F("gridSize", "Grid Size (voxels across)", 88, 16, 384),
      F("adaptiveDetail", "Adaptive Detail (%)", 25, 0, 100),
      F("depthSteps", "Depth Steps", 0, 0, 32),
      F("depthAmplitude", "Depth Amplitude (%)", 130, -500, 500),
      E("fillMode", "Fill Mode", ["Skirt", "Solid", "Surface"], 0),
      B("sortEnabled", "Voxel Sort Enabled", True),
      E("sortAxis", "Sort Axis", ["X", "Y", "Z (Depth)"], 0),
      F("sortMinLuma", "Sort Min Luma", 0.15, 0, 1),
      F("sortMaxLuma", "Sort Max Luma", 0.95, 0, 1),
      B("sortReverse", "Sort Reverse", False),
      F("sortNoise", "Sort Noise (%)", 8, 0, 100),
      F("voxelSize", "Voxel Size (%)", 92, 10, 130),
      F("bevel", "Bevel (%)", 35, 0, 100),
      F("roundness", "Roundness (%)", 18, 0, 100),
      F("specular", "Specular (%)", 45, 0, 200),
      C("specTint", "Spec Tint", "#FFFFFF"),
      F("ambientOcclusion", "Ambient Occlusion (%)", 55, 0, 100),
      F("voxelSaturation", "Voxel Saturation (%)", 112, 0, 300),
      A("worldRotX", "World Rotation X", -18),
      A("worldRotY", "World Rotation Y", 12),
      F("blendPct", "Blend With Original (%)", 0, 0, 100)],
     [("Chunky Blocks", dict(gridSize=40, depthAmplitude=180)),
      ("Fine Voxels", dict(gridSize=200, voxelSize=98, bevel=15)),
      ("Sorted X", dict(sortAxis=0, sortMinLuma=0.05)),
      ("Sorted Y", dict(sortAxis=1, sortReverse=True)),
      ("Sorted Depth", dict(sortAxis=2, depthAmplitude=220)),
      ("Terraces", dict(depthSteps=7, gridSize=72)),
      ("Sphere Voxels", dict(roundness=100, voxelSize=104, specular=90)),
      ("Gappy Grid", dict(voxelSize=58, gridSize=64)),
      ("Inverted Relief", dict(invertDepth=True, depthAmplitude=160)),
      ("Top Down", dict(worldRotX=0, worldRotY=0, sortEnabled=False)),
      ("Steep Orbit", dict(worldRotX=-38, worldRotY=34)),
      ("Solid Volume", dict(fillMode=1, depthAmplitude=260)),
      ("Surface Only", dict(fillMode=2, ambientOcclusion=20))],
     r"""
float vx_height(vec2 q_cell_uv) {
    vec4 q_c = softenDepth > 14.0 ? sd_blur8(q_cell_uv, softenDepth)
                                  : sd_src(q_cell_uv);
    float q_h = fx_luma(fx_srgb(fx_straight(q_c).rgb));
    int q_ds = int(floor(depthSource + 0.5));
    if (q_ds == 2 && depthLayer_connected) {
        q_h = fx_luma(fx_srgb(fx_straight(
            textureLod(depthLayer, q_cell_uv, 0.0)).rgb));
    } else if (q_ds == 1) {
        float q_center = 1.0 - length(q_cell_uv - vec2(0.5)) * 1.1;
        q_h = clamp(q_h * 0.72 + q_center * 0.38, 0.0, 1.0);
    }
    if (invertDepth > 0.5) q_h = 1.0 - q_h;
    if (depthSteps > 0.5)
        q_h = floor(q_h * depthSteps + 0.5) / depthSteps;
    return clamp(q_h, 0.0, 1.0);
}
vec4 sd_core(vec2 uv) {
    vec2 q_view = vec2(sin(worldRotY), -sin(worldRotX) * 0.85);
    float q_amp = depthAmplitude * 0.01 * 0.16;
    vec2 q_extrude = q_view * q_amp;
    float q_cell_px = aurea.region.z / max(gridSize, 4.0);
    // March from the camera side: first column whose top covers us wins.
    vec4 q_hit = vec4(0.0);
    float q_hit_h = -1.0;
    vec2 q_hit_cell = vec2(0.0);
    vec2 q_hit_local = vec2(0.5);
    float q_side = 0.0;
    for (int q_i = 0; q_i < 28; ++q_i) {
        float q_t = float(q_i) / 27.0;
        vec2 q_suv = uv + q_extrude * (1.0 - q_t);
        vec2 q_cell = floor(q_suv * vec2(gridSize,
                        gridSize * aurea.region.w / max(aurea.region.z, 1.0)));
        vec2 q_grid = vec2(gridSize,
                        gridSize * aurea.region.w / max(aurea.region.z, 1.0));
        vec2 q_cell_uv = (q_cell + 0.5) / q_grid;
        float q_h = vx_height(q_cell_uv);
        float q_top = q_h * clamp(abs(depthAmplitude) * 0.01, 0.0, 2.0) * 0.5;
        if (q_top >= q_t * 1.0 && q_hit_h < 0.0) {
            q_hit_h = q_h;
            q_hit_cell = q_cell;
            q_hit_local = fract(q_suv * q_grid);
            q_side = q_i > 0 ? 1.0 : 0.0;
            vec4 q_c = sd_blur8(q_cell_uv, q_cell_px * 0.4
                                * (1.0 - adaptiveDetail * 0.007));
            q_hit = q_c;
            if (fillMode > 1.5 && q_side > 0.5) q_hit_h = -2.0;
            break;
        }
    }
    vec4 q_orig = sd_src(uv);
    vec4 q_bg = fx_out(vec4(fx_straight(sd_blur8(uv, 24.0)).rgb * 0.22,
                            q_orig.a));
    if (q_hit_h < -0.5) return mix(q_bg, q_orig, blendPct * 0.01);
    vec2 q_grid = vec2(gridSize,
                    gridSize * aurea.region.w / max(aurea.region.z, 1.0));
    vec2 q_cell_uv = (q_hit_cell + 0.5) / q_grid;
    // Voxel sort: re-stack colour/height by luma rank along the axis.
    vec3 q_col = fx_straight(q_hit).rgb;
    float q_h = q_hit_h;
    if (sortEnabled > 0.5) {
        int q_ax = int(floor(sortAxis + 0.5));
        if (q_ax == 2) {
            float q_l = fx_luma(fx_srgb(q_col));
            float q_sorted = clamp((q_l - sortMinLuma)
                             / max(sortMaxLuma - sortMinLuma, 0.01), 0.0, 1.0);
            if (sortReverse > 0.5) q_sorted = 1.0 - q_sorted;
            q_h = mix(q_h, q_sorted, 0.85);
        } else {
            vec2 q_axis = q_ax == 0 ? vec2(1.0, 0.0) : vec2(0.0, 1.0);
            float q_pos = q_ax == 0 ? q_cell_uv.x : q_cell_uv.y;
            if (sortReverse > 0.5) q_pos = 1.0 - q_pos;
            q_pos = clamp(q_pos + (fx_hash(q_hit_cell + seed) - 0.5)
                          * sortNoise * 0.01 * 0.5, 0.0, 1.0);
            float q_lumas[17];
            vec4 q_samples[17];
            for (int q_i = 0; q_i < 17; ++q_i) {
                float q_t = float(q_i) / 16.0;
                vec2 q_suv = q_ax == 0 ? vec2(q_t, q_cell_uv.y)
                                       : vec2(q_cell_uv.x, q_t);
                q_samples[q_i] = sd_src(q_suv);
                q_lumas[q_i] = fx_luma(fx_srgb(
                    fx_straight(q_samples[q_i]).rgb));
            }
            vec4 q_best = q_hit; float q_best_err = 1e9;
            for (int q_i = 0; q_i < 17; ++q_i) {
                float q_l = q_lumas[q_i];
                if (q_l < sortMinLuma || q_l > sortMaxLuma) continue;
                float q_below = 0.0; float q_total = 0.0;
                for (int q_j = 0; q_j < 17; ++q_j) {
                    float q_l2 = q_lumas[q_j];
                    if (q_l2 < sortMinLuma || q_l2 > sortMaxLuma) continue;
                    q_total += 1.0;
                    if (q_l2 < q_l) q_below += 1.0;
                }
                float q_rank = q_below / max(q_total - 1.0, 1.0);
                float q_err = abs(q_rank - q_pos);
                if (q_err < q_best_err) { q_best_err = q_err; q_best = q_samples[q_i]; }
            }
            float q_my_l = fx_luma(fx_srgb(q_col));
            if (q_my_l >= sortMinLuma && q_my_l <= sortMaxLuma)
                q_col = fx_straight(q_best).rgb;
        }
    }
    // Face shading: top bright, skirt/solid sides darker, bevel highlight.
    vec2 q_local = q_hit_local - 0.5;
    float q_edge_d = 0.5 - max(abs(q_local.x), abs(q_local.y));
    float q_gap = 1.0 - smoothstep(voxelSize * 0.005 - 0.03,
                                   voxelSize * 0.005 + 0.02,
                                   max(abs(q_local.x), abs(q_local.y)));
    float q_round = 1.0 - smoothstep(0.5, 0.72, length(q_local)
                                     * (1.0 + roundness * 0.01));
    float q_face = mix(1.0, 0.52, q_side);
    if (fillMode > 0.5 && fillMode < 1.5) q_face = mix(1.0, 0.68, q_side);
    float q_bevel_k = smoothstep(0.0, max(bevel * 0.01 * 0.3, 0.001), q_edge_d);
    q_face *= mix(0.72, 1.0, q_bevel_k);
    float q_ao = 1.0;
    if (ambientOcclusion > 0.5) {
        float q_nb = vx_height(q_cell_uv + vec2(1.0, 0.0) / q_grid)
                   + vx_height(q_cell_uv + vec2(0.0, 1.0) / q_grid)
                   + vx_height(q_cell_uv - vec2(1.0, 0.0) / q_grid)
                   + vx_height(q_cell_uv - vec2(0.0, 1.0) / q_grid);
        q_ao = 1.0 - clamp((q_nb * 0.25 - q_h) * 1.6, 0.0, 0.75)
             * ambientOcclusion * 0.01;
    }
    q_col = sd_sat(q_col, voxelSaturation * 0.01);
    q_col *= q_face * q_ao * (0.55 + q_h * 0.65);
    if (specular > 0.5) {
        vec2 q_g = vec2(vx_height(q_cell_uv + vec2(1.0, 0.0) / q_grid) - q_h,
                        vx_height(q_cell_uv + vec2(0.0, 1.0) / q_grid) - q_h);
        float q_spec = pow(clamp(1.0 - length(q_g) * 2.4, 0.0, 1.0), 6.0)
                     * (1.0 - q_side) * q_bevel_k;
        q_col += specTint.rgb * q_spec * specular * 0.01 * 0.55;
    }
    float q_alpha = clamp(q_gap * mix(1.0, q_round, roundness * 0.01), 0.0, 1.0);
    vec4 q_res = vec4(q_col * q_alpha
                      + fx_straight(q_bg).rgb * (1.0 - q_alpha),
                      max(q_alpha, q_bg.a));
    return mix(fx_out(q_res), q_orig, clamp(blendPct * 0.01, 0.0, 1.0));
}
""", margin=192)

make("topograph", "Topograph", PS, PSD, PSCAT,
     "Treats brightness (or a depth layer) as elevation and draws clean "
     "anti-aliased topographic contour lines at evenly spaced heights, "
     "with dashes, trim draw-on, index lines and source/gradient colour "
     "on white, black, transparent or the original. No SVG export.",
     [E("elevationSource", "Elevation Source", ["Luma", "Depth Layer"], 0),
      L("depthLayer", "Depth Layer"),
      B("invertElev", "Invert Elevation", False),
      F("smoothSource", "Smooth Source (px)", 7, 0, 80),
      F("numElevations", "Number Of Elevations", 22, 1, 100),
      F("bias", "Bias (%)", 0, -90, 90),
      F("smoothLines", "Smooth Lines (px)", 2, 0, 30),
      F("lineThickness", "Thickness (px)", 2.2, 0.2, 30),
      F("dashSpacing", "Spacing / Dash (%)", 0, 0, 100),
      F("trimStart", "Trim Start (%)", 0, 0, 100),
      F("trimEnd", "Trim End (%)", 100, 0, 100),
      F("trimOffset", "Trim Offset (%)", 0, -100, 100),
      E("colorMethod", "Colour Method",
        ["Custom Color", "Reveal Source", "Smooth Colors",
         "Elevation Length", "Gradient"], 0),
      C("lineColor", "Line Color", "#1A2A4A"),
      C("gradientColor", "Gradient End Color", "#E86A3D"),
      E("outputMode", "Output",
        ["On White", "On Black", "Over Original", "Transparent"], 0),
      F("lineOpacity", "Line Opacity (%)", 100, 0, 100),
      F("indexEvery", "Index Line Every", 5, 0, 20),
      F("indexThickness", "Index Thickness (x)", 2.2, 1, 6),
      F("elevationGamma", "Elevation Gamma", 1.0, 0.2, 3)],
     [("Classic Map", dict()),
      ("Dense Contours", dict(numElevations=55, lineThickness=1.4)),
      ("Sparse Poster", dict(numElevations=9, lineThickness=4.5,
                             lineColor="#111111")),
      ("White On Black", dict(outputMode=1, lineColor="#F2F2F2")),
      ("Over Photo", dict(outputMode=2, lineColor="#FFFFFF",
                          lineOpacity=85)),
      ("Transparent Lines", dict(outputMode=3, lineColor="#E83D6A")),
      ("Source Colour", dict(colorMethod=1, outputMode=1)),
      ("Smooth Colour", dict(colorMethod=2, outputMode=0)),
      ("Gradient Elevation", dict(colorMethod=4, numElevations=30)),
      ("Dashed Survey", dict(dashSpacing=45, lineThickness=2.6)),
      ("Draw On Trim", dict(trimStart=15, trimEnd=78, trimOffset=20)),
      ("Inverted Terrain", dict(invertElev=True, bias=35)),
      ("Bold Index", dict(indexEvery=4, indexThickness=3.5,
                          numElevations=28))],
     r"""
float tp_elev(vec2 q_uv) {
    float q_e;
    if (elevationSource > 0.5 && depthLayer_connected) {
        q_e = fx_luma(fx_srgb(fx_straight(
            textureLod(depthLayer, q_uv, 0.0)).rgb));
    } else {
        q_e = fx_luma(fx_srgb(fx_straight(
            sd_blur8(q_uv, smoothSource + smoothLines)).rgb));
    }
    if (invertElev > 0.5) q_e = 1.0 - q_e;
    q_e = pow(clamp(q_e, 0.0, 1.0), elevationGamma);
    float q_b = bias * 0.01;
    q_e = clamp(q_e + q_b * q_e * (1.0 - q_e) * 2.0, 0.0, 1.0);
    return q_e;
}
vec4 sd_core(vec2 uv) {
    float q_e = tp_elev(uv);
    float q_f = q_e * numElevations;
    vec2 q_d = fx_uv(vec2(1.0));
    float q_gx = tp_elev(uv + vec2(q_d.x, 0.0)) - tp_elev(uv - vec2(q_d.x, 0.0));
    float q_gy = tp_elev(uv + vec2(0.0, q_d.y)) - tp_elev(uv - vec2(0.0, q_d.y));
    float q_grad = length(vec2(q_gx, q_gy)) * 0.5 * numElevations;
    float q_level = floor(q_f + 0.5);
    float q_dist = abs(fract(q_f + 0.5) - 0.5) / max(q_grad, 0.0008);
    float q_thick = lineThickness;
    if (indexEvery > 0.5
        && abs(mod(q_level, floor(indexEvery + 0.5))) < 0.5)
        q_thick *= indexThickness;
    float q_line = 1.0 - smoothstep(q_thick * 0.5 - 0.7,
                                    q_thick * 0.5 + 0.7, q_dist);
    // Dash + trim parameterised around the frame centre per level.
    vec2 q_c = uv - vec2(0.5);
    float q_t = fract(atan(q_c.y, q_c.x) / 6.2831853 + 0.5
                      + trimOffset * 0.01 + q_level * 0.173);
    if (dashSpacing > 0.5) {
        float q_duty = 1.0 - dashSpacing * 0.008;
        float q_dash = 1.0 - smoothstep(q_duty - 0.03, q_duty + 0.03,
                                        fract(q_t * 36.0));
        q_line *= q_dash;
    }
    float q_lo = min(trimStart, trimEnd) * 0.01;
    float q_hi = max(trimStart, trimEnd) * 0.01;
    q_line *= smoothstep(q_lo - 0.01, q_lo + 0.01, q_t)
            * (1.0 - smoothstep(q_hi - 0.01, q_hi + 0.01, q_t));
    q_line *= lineOpacity * 0.01;
    vec3 q_col = lineColor.rgb;
    int q_cm = int(floor(colorMethod + 0.5));
    if (q_cm == 1) q_col = fx_straight(sd_src(uv)).rgb;
    else if (q_cm == 2) q_col = fx_straight(sd_blur8(uv, 26.0)).rgb;
    else if (q_cm == 3) q_col = vec3(fract(q_level * 0.618));
    else if (q_cm == 4)
        q_col = mix(lineColor.rgb, gradientColor.rgb,
                    clamp(q_e, 0.0, 1.0));
    int q_out = int(floor(outputMode + 0.5));
    vec4 q_orig = sd_src(uv);
    if (q_out == 3) return fx_out(vec4(q_col, q_line * q_orig.a));
    vec3 q_bg = vec3(1.0);
    float q_bga = 1.0;
    if (q_out == 1) q_bg = vec3(0.012);
    else if (q_out == 2) { q_bg = fx_straight(q_orig).rgb; q_bga = q_orig.a; }
    vec3 q_res = mix(q_bg, q_col, q_line);
    return fx_out(vec4(q_res, max(q_bga, q_line)));
}
""", margin=64)

make("comic-vision", "Comic Vision", PS, PSD, PSCAT,
     "Animated comic-book look: flat colour, ink lines, halftone dots in "
     "the shadows, colour plates out of register and manga speed lines, "
     "with subject/background treated differently. The subject matte is "
     "an alpha/centre/skin-tone approximation, not the original AI model.",
     [E("matteSource", "Matte Source",
        ["Auto Subject (Approx)", "Matte Layer", "None"], 0),
      L("matteLayer", "Matte Layer"),
      B("invertMatte", "Invert Matte", False),
      E("activate", "Activate", ["On Motion", "Always"], 1),
      F("motionThreshold", "Motion Threshold (%)", 8, 0, 100),
      F("flatten", "Flatten", 22, 0, 80),
      F("tones", "Tones", 5, 0, 16),
      F("comicSaturation", "Saturation (%)", 145, 0, 300),
      F("lineWidth", "Line Width (px)", 2.6, 0, 12),
      F("lineStrength", "Line Strength (%)", 85, 0, 100),
      F("backgroundLines", "Background Lines (%)", 65, 0, 100),
      C("lineColor", "Line Color", "#101018"),
      F("silhouetteWidth", "Silhouette Width (px)", 5, 0, 40),
      F("rimGlow", "Rim Glow (%)", 70, 0, 200),
      C("rimColor", "Rim Color", "#FFD23D"),
      E("screenType", "Halftone Screen", ["Dots", "Lines", "Crosshatch"], 0),
      F("dotSize", "Dot Size (px)", 11, 3, 40),
      A("screenAngle", "Screen Angle", 18),
      F("shadowLevel", "Shadow Level (%)", 55, 0, 100),
      F("dotDarkness", "Dot Darkness (%)", 75, 0, 100),
      F("subjectDots", "Subject Dots (%)", 35, 0, 100),
      F("backgroundDots", "Background Dots (%)", 90, 0, 100),
      F("backgroundSplit", "Background Split (px)", 9, 0, 60),
      F("subjectSplit", "Subject Split (px)", 2, 0, 60),
      A("splitAngle", "Split Angle", 24),
      F("speedOpacity", "Speed Lines Opacity (%)", 0, 0, 100),
      P("speedCenter", "Speed Lines Center", [0.5, 0.45]),
      C("speedColor", "Speed Lines Color", "#FFFFFF")],
     [("Spider-Verse Pop", dict(comicSaturation=185, backgroundSplit=16,
                                dotSize=13, rimGlow=110)),
      ("Manga Mono", dict(comicSaturation=0, tones=3, screenType=2,
                          speedOpacity=80, speedColor="#111111")),
      ("Newsprint", dict(dotSize=16, shadowLevel=75, backgroundDots=100,
                         subjectDots=70, comicSaturation=90)),
      ("Clean Anime", dict(flatten=38, tones=0, lineWidth=1.8,
                           backgroundDots=25, backgroundSplit=3)),
      ("Heavy Ink", dict(lineWidth=5.5, lineStrength=100, silhouetteWidth=10,
                         tones=4)),
      ("Motion Only", dict(activate=0, motionThreshold=5)),
      ("Speed Burst", dict(speedOpacity=95, backgroundSplit=20,
                           comicSaturation=170)),
      ("Halftone Shadows", dict(screenType=0, dotSize=8, shadowLevel=85,
                                dotDarkness=95)),
      ("Crosshatch Noir", dict(screenType=2, comicSaturation=35, tones=4,
                               shadowLevel=70)),
      ("Misprint Plates", dict(backgroundSplit=30, subjectSplit=10,
                               splitAngle=-35)),
      ("Rim Lit Hero", dict(rimGlow=180, rimColor="#4DD8FF",
                            silhouetteWidth=8)),
      ("Flat Poster", dict(flatten=55, tones=3, lineStrength=45,
                           backgroundDots=0, subjectDots=0)),
      ("No Matte Full Frame", dict(matteSource=2, backgroundSplit=6))],
     r"""
float cv_matte(vec2 q_uv, vec4 q_src) {
    int q_ms = int(floor(matteSource + 0.5));
    float q_m;
    if (q_ms == 2) q_m = 1.0;
    else if (q_ms == 1 && matteLayer_connected) {
        q_m = textureLod(matteLayer, q_uv, 0.0).a;
    } else {
        vec3 q_s = fx_srgb(fx_straight(q_src).rgb);
        float q_center = smoothstep(0.85, 0.25, length(q_uv - vec2(0.5, 0.45)));
        float q_skin = smoothstep(0.04, 0.16, q_s.r - q_s.b)
                     * smoothstep(0.55, 0.2, abs(q_s.r - q_s.g - 0.12));
        float q_sat = fx_rgb2hsv(q_s).y;
        q_m = clamp(q_center * 0.62 + q_skin * 0.55 + q_sat * 0.22, 0.0, 1.0)
            * q_src.a;
    }
    if (invertMatte > 0.5) q_m = 1.0 - q_m;
    return clamp(q_m, 0.0, 1.0);
}
vec4 sd_core(vec2 uv) {
    vec4 q_orig = sd_src(uv);
    float q_matte = cv_matte(uv, q_orig);
    float q_motion = 0.0;
    vec4 q_hist = sd_hist(uv);
    q_motion = clamp(length(fx_straight(q_orig).rgb
                            - fx_straight(q_hist).rgb) * 2.4, 0.0, 1.0);
    float q_active = activate > 0.5 ? 1.0
        : smoothstep(motionThreshold * 0.01,
                     motionThreshold * 0.01 + 0.18, q_motion);
    // Flatten into flat colour areas, then posterize tones.
    vec4 q_flat = sd_blur(uv, 2.0 + flatten * 0.55);
    float q_edge = sd_edge(uv);
    vec3 q_col = mix(fx_straight(q_flat).rgb, fx_straight(q_orig).rgb,
                     clamp(q_edge * 1.6, 0.0, 1.0) * 0.55);
    if (tones > 0.5) {
        vec3 q_s = fx_srgb(q_col);
        q_s = floor(q_s * tones + 0.5) / tones;
        q_col = fx_lin(q_s);
    }
    q_col = sd_sat(q_col, comicSaturation * 0.01);
    // Misregistered colour plates, stronger in the background.
    float q_split = mix(backgroundSplit, subjectSplit, q_matte)
                  + q_motion * 14.0;
    vec2 q_sdir = vec2(cos(splitAngle), sin(splitAngle));
    if (q_split > 0.2) {
        q_col.r = fx_straight(sd_blur8(uv + fx_uv(q_sdir * q_split), 2.5)).r;
        q_col.b = fx_straight(sd_blur8(uv - fx_uv(q_sdir * q_split), 2.5)).b;
    }
    // Halftone screen in the shadows.
    float q_luma = fx_luma(fx_srgb(q_col));
    float q_shadow = smoothstep(shadowLevel * 0.01 + 0.12,
                                shadowLevel * 0.01 - 0.25, q_luma);
    vec2 q_sp = fx_rot(fx_px(uv), -screenAngle) / max(dotSize, 1.0);
    float q_screen = 0.0;
    int q_st = int(floor(screenType + 0.5));
    if (q_st == 0) {
        vec2 q_cell = fract(q_sp) - 0.5;
        float q_rad = sqrt(clamp(1.0 - q_luma, 0.0, 1.0)) * 0.62;
        q_screen = 1.0 - smoothstep(q_rad - 0.08, q_rad + 0.08,
                                    length(q_cell));
    } else if (q_st == 1) {
        q_screen = 1.0 - smoothstep(0.28, 0.42, abs(fract(q_sp.y) - 0.5));
    } else {
        float q_a1 = 1.0 - smoothstep(0.3, 0.44, abs(fract(q_sp.x + q_sp.y) - 0.5));
        float q_a2 = 1.0 - smoothstep(0.3, 0.44, abs(fract(q_sp.x - q_sp.y) - 0.5));
        q_screen = max(q_a1, q_a2 * step(q_luma, 0.45));
    }
    float q_dots = mix(backgroundDots, subjectDots, q_matte) * 0.01;
    q_col = mix(q_col, q_col * (1.0 - dotDarkness * 0.01),
                q_screen * q_shadow * q_dots);
    // Ink lines + silhouette outline + rim glow from the matte edge.
    float q_ink = smoothstep(0.12, 0.55, q_edge * (0.6 + lineWidth * 0.35));
    float q_line_k = mix(backgroundLines, 100.0, q_matte) * 0.01;
    q_col = mix(q_col, lineColor.rgb,
                q_ink * lineStrength * 0.01 * q_line_k);
    vec2 q_md = fx_uv(vec2(max(silhouetteWidth, 1.0)));
    float q_matte_blur = (cv_matte(uv + vec2(q_md.x, 0.0), q_orig)
                        + cv_matte(uv - vec2(q_md.x, 0.0), q_orig)
                        + cv_matte(uv + vec2(0.0, q_md.y), q_orig)
                        + cv_matte(uv - vec2(0.0, q_md.y), q_orig)) * 0.25;
    float q_sil = clamp(abs(q_matte - q_matte_blur) * 2.6, 0.0, 1.0)
                * step(0.5, silhouetteWidth);
    q_col = mix(q_col, lineColor.rgb, q_sil * 0.9);
    float q_rim = clamp(q_matte_blur - q_matte, 0.0, 1.0);
    q_col += rimColor.rgb * q_rim * rimGlow * 0.01 * 1.4;
    // Manga speed lines wedging in from the edges.
    if (speedOpacity > 0.5) {
        vec2 q_c = uv - speedCenter;
        float q_ang = atan(q_c.y, q_c.x);
        float q_sector = fx_hash(vec2(floor(q_ang * 28.0),
                                      floor(aurea.time.x * 12.0) + seed));
        float q_wedge = step(0.55, q_sector)
                      * smoothstep(0.16, 0.62, length(q_c));
        q_col = mix(q_col, speedColor.rgb,
                    q_wedge * speedOpacity * 0.01 * (1.0 - q_matte * 0.75));
    }
    vec3 q_res = mix(fx_straight(q_orig).rgb, q_col, q_active);
    return fx_out(vec4(q_res, q_orig.a));
}
""", margin=128, uses=["history"])

make("crt-pro", "CRT Pro", PS, PSD, PSCAT,
     "Cathode-ray tube emulation from signal to glass: RGB/S-Video/"
     "composite/RF inputs with dot crawl and colour bleed, beam scan "
     "lines that widen with brightness, phosphor masks, curved glass "
     "with glow and halation, and a Power switch-off collapse.",
     [E("inputType", "Input", ["RGB", "S-Video", "Composite", "RF (Antenna)"], 2),
      F("scanLines", "Lines", 240, 60, 720),
      B("interlaced", "Interlaced", False),
      F("resolutionTVL", "Resolution (TVL)", 420, 80, 1000),
      F("colorBleed", "Color Bleed (%)", 55, 0, 200),
      F("signalNoise", "Noise (%)", 22, 0, 100),
      F("ghosting", "Ghosting (%)", 18, 0, 100),
      F("syncJitter", "Sync Jitter (%)", 12, 0, 300),
      F("verticalRoll", "Vertical Roll (rolls/sec)", 0, -2, 2),
      A("tintCRT", "Tint", 0),
      F("colorTemp", "Color Temperature (K)", 6500, 3200, 12000),
      F("tubeGamma", "Tube Gamma", 2.4, 1, 3.5),
      F("beamWidth", "Beam Width (%)", 62, 5, 130),
      F("beamBloom", "Beam Bloom (%)", 85, 0, 250),
      F("misconvergence", "Misconvergence (px)", 1.6, -12, 12),
      E("maskType", "Phosphor Mask",
        ["None", "Aperture Grille", "Slot Mask", "Shadow Mask"], 2),
      F("maskSize", "Mask Size (px)", 4.5, 2, 16),
      F("maskStrength", "Mask Strength (%)", 72, 0, 100),
      E("phosphorType", "Phosphors",
        ["Standard", "P22 (Color TV)", "White (P4)", "Green (P1)",
         "Amber (P3)"], 1),
      F("curvature", "Curvature (%)", 34, 0, 100),
      F("cornerRadius", "Corner Radius (%)", 42, 0, 100),
      F("glowCRT", "Glow (%)", 45, 0, 250),
      F("halation", "Halation (%)", 38, 0, 200),
      F("ambientLight", "Ambient Light (%)", 10, 0, 100),
      E("backgroundMode", "Background", ["Black", "Bezel", "Transparent"], 0),
      F("flicker", "Flicker (%)", 14, 0, 100),
      F("powerPct", "Power (%)", 100, 0, 100)],
     [("Arcade RGB", dict(inputType=0, scanLines=240, maskType=3,
                          resolutionTVL=700, curvature=22)),
      ("Home TV Composite", dict(inputType=2, resolutionTVL=330,
                                 colorBleed=90, signalNoise=35)),
      ("RF Antenna", dict(inputType=3, signalNoise=70, ghosting=65,
                          syncJitter=80)),
      ("Trinitron", dict(maskType=1, curvature=18, colorTemp=9300,
                         resolutionTVL=650)),
      ("Green Terminal", dict(phosphorType=3, maskType=0, inputType=0,
                              scanLines=350)),
      ("Amber Terminal", dict(phosphorType=4, maskType=0, glowCRT=90)),
      ("B&W Set", dict(phosphorType=2, maskType=0, curvature=55)),
      ("VGA Monitor", dict(scanLines=480, resolutionTVL=900, inputType=0,
                           beamWidth=85)),
      ("Worn Tube", dict(misconvergence=5.5, beamBloom=160, flicker=45,
                         ambientLight=28)),
      ("Rolling Sync", dict(verticalRoll=0.35, syncJitter=140)),
      ("Switching Off", dict(powerPct=32)),
      ("Bezel In Room", dict(backgroundMode=1, ambientLight=35)),
      ("Clean Studio", dict(inputType=0, resolutionTVL=800, maskStrength=45,
                            curvature=10, signalNoise=0, ghosting=0))],
     r"""
vec4 sd_core(vec2 uv) {
    // Power collapse: raster squashes to a line, then a dot.
    float q_power = clamp(powerPct * 0.01, 0.0, 1.0);
    vec2 q_uv = uv;
    q_uv.y = 0.5 + (uv.y - 0.5) / max(q_power, 0.004);
    q_uv.x = 0.5 + (uv.x - 0.5) / max(mix(0.02, 1.0, smoothstep(0.0, 0.35, q_power)), 0.02);
    // Curved glass.
    vec2 q_c = q_uv - 0.5;
    float q_r2 = dot(q_c, q_c);
    vec2 q_warp = q_uv + q_c * q_r2 * curvature * 0.01 * 0.85;
    // Corner rounding mask.
    vec2 q_corner = abs(q_warp - 0.5) - vec2(0.5 - cornerRadius * 0.0016);
    float q_screen = 1.0 - smoothstep(0.0, 0.012,
                        length(max(q_corner, vec2(0.0)))
                        + min(max(q_corner.x, q_corner.y), 0.0));
    q_screen *= step(0.001, q_power);
    // Signal faults: roll, jitter, ghost.
    float q_frame = floor(aurea.time.x * 24.0);
    vec2 q_suv = q_warp;
    q_suv.y = fract(q_suv.y + aurea.time.x * verticalRoll);
    float q_line_id = floor(q_suv.y * scanLines);
    q_suv.x += (fx_hash(vec2(q_line_id, q_frame + seed)) - 0.5)
             * syncJitter * 0.01 * 0.012;
    float q_soft = clamp(420.0 / max(resolutionTVL, 40.0), 0.4, 6.0);
    vec4 q_src = sd_blur8(q_suv, q_soft * 1.6);
    vec3 q_col = fx_straight(q_src).rgb;
    int q_input = int(floor(inputType + 0.5));
    if (q_input >= 1) {
        // Chroma bleed: colour smears sideways, luma stays.
        float q_bleed_px = colorBleed * 0.01 * (q_input == 1 ? 5.0 : 11.0);
        vec3 q_chroma = fx_straight(sd_blur8(
            q_suv + fx_uv(vec2(q_bleed_px * 0.5, 0.0)), q_bleed_px + 2.0)).rgb;
        float q_l = fx_luma(q_col);
        q_col = vec3(q_l) + (q_chroma - vec3(fx_luma(q_chroma)));
        q_col = max(q_col, vec3(0.0));
    }
    if (q_input >= 2) {
        // Dot crawl + rainbow fringe on fine detail.
        vec2 q_px = fx_px(q_suv);
        float q_crawl = sin((q_px.x + q_px.y) * 3.14159265
                            + aurea.time.x * 37.0) * 0.5;
        float q_detail = sd_edge(q_suv);
        q_col += vec3(q_crawl, -q_crawl * 0.6, q_crawl * 0.8)
               * q_detail * 0.16;
    }
    if (ghosting > 0.5 && q_input >= 2) {
        vec3 q_ghost = fx_straight(sd_src(
            q_suv + fx_uv(vec2(14.0 + ghosting * 0.22, 0.0)))).rgb;
        q_col += q_ghost * ghosting * 0.01 * 0.4;
    }
    if (signalNoise > 0.5 && q_input >= 2) {
        float q_n = fx_hash(floor(fx_px(q_suv) / 2.0)
                            + vec2(q_frame * 17.0, seed));
        q_col += vec3(q_n - 0.5) * signalNoise * 0.01 * 0.5;
    }
    // Misconverged beams.
    if (abs(misconvergence) > 0.05) {
        float q_edge_k = 1.0 + q_r2 * 2.4;
        vec2 q_off = fx_uv(vec2(misconvergence * q_edge_k, 0.0));
        q_col.r = fx_straight(sd_src(q_suv + q_off)).r;
        q_col.b = fx_straight(sd_src(q_suv - q_off)).b;
    }
    // Picture knobs: tint, temperature, tube gamma.
    if (abs(tintCRT) > 0.001) q_col = sd_hue_rot(q_col, tintCRT);
    float q_temp_k = (colorTemp - 6500.0) / 6500.0;
    q_col *= vec3(1.0 - q_temp_k * 0.42, 1.0 - q_temp_k * 0.14,
                  1.0 + q_temp_k * 0.30);
    q_col = pow(max(q_col, vec3(0.0)), vec3(tubeGamma / 2.2));
    // Beam scan lines widening with brightness.
    float q_luma = fx_luma(fx_srgb(q_col));
    float q_beam = clamp(beamWidth * 0.01
                   + q_luma * beamBloom * 0.01 * 0.55, 0.03, 1.6);
    float q_phase = fract(q_warp.y * scanLines);
    float q_scan = exp(-pow((q_phase - 0.5) / max(q_beam * 0.42, 0.02), 2.0));
    if (interlaced > 0.5) {
        float q_field = mod(floor(q_warp.y * scanLines) + q_frame, 2.0);
        q_scan *= mix(0.35, 1.0, q_field);
    }
    q_col *= mix(0.25, 1.25, q_scan);
    // Phosphor mask.
    vec2 q_mpx = fx_px(q_warp) / max(maskSize, 1.0);
    vec3 q_mask = vec3(1.0);
    int q_mt = int(floor(maskType + 0.5));
    if (q_mt == 1) {
        float q_p = fract(q_mpx.x);
        q_mask = vec3(smoothstep(0.42, 0.2, abs(q_p - 0.17)),
                      smoothstep(0.42, 0.2, abs(q_p - 0.5)),
                      smoothstep(0.42, 0.2, abs(q_p - 0.83)));
    } else if (q_mt == 2) {
        float q_row = mod(floor(q_mpx.y * 1.6), 2.0);
        float q_p = fract(q_mpx.x + q_row * 0.5);
        float q_v = smoothstep(0.5, 0.32, abs(fract(q_mpx.y * 1.6) - 0.5));
        q_mask = vec3(smoothstep(0.42, 0.2, abs(q_p - 0.17)),
                      smoothstep(0.42, 0.2, abs(q_p - 0.5)),
                      smoothstep(0.42, 0.2, abs(q_p - 0.83))) * q_v;
    } else if (q_mt == 3) {
        vec2 q_cell = fract(q_mpx * vec2(1.0, 1.4)) - 0.5;
        float q_d = length(q_cell * vec2(1.4, 1.0));
        float q_p = fract(q_mpx.x);
        q_mask = vec3(smoothstep(0.42, 0.2, abs(q_p - 0.17)),
                      smoothstep(0.42, 0.2, abs(q_p - 0.5)),
                      smoothstep(0.42, 0.2, abs(q_p - 0.83)))
               * smoothstep(0.62, 0.3, q_d);
    }
    q_col *= mix(vec3(1.0), q_mask * 1.7, maskStrength * 0.01);
    int q_ph = int(floor(phosphorType + 0.5));
    if (q_ph == 1) q_col *= vec3(1.06, 1.0, 1.12);
    else if (q_ph == 2) q_col = vec3(fx_luma(q_col));
    else if (q_ph == 3) q_col = vec3(0.25, 1.25, 0.4) * fx_luma(q_col);
    else if (q_ph == 4) q_col = vec3(1.3, 0.72, 0.18) * fx_luma(q_col);
    // Glass glow + halation + ambient + flicker.
    if (glowCRT > 0.5)
        q_col += fx_bright(sd_blur8(q_suv, 9.0), 0.35, 0.4).rgb
               * glowCRT * 0.01 * 0.7;
    if (halation > 0.5)
        q_col += fx_bright(sd_blur8(q_suv, 42.0), 0.3, 0.5).rgb
               * halation * 0.01 * 0.5;
    q_col += vec3(ambientLight * 0.01 * 0.09);
    q_col *= 1.0 + (fx_hash(vec2(q_frame, seed)) - 0.5)
           * flicker * 0.01 * 0.35;
    q_col *= smoothstep(0.0, 0.06, q_power) * 1.15;
    int q_bg = int(floor(backgroundMode + 0.5));
    vec3 q_bg_col = vec3(0.0);
    float q_bg_a = 1.0;
    if (q_bg == 1) {
        q_bg_col = vec3(0.055, 0.05, 0.048)
                 + fx_straight(sd_blur8(uv, 60.0)).rgb * 0.12;
    } else if (q_bg == 2) q_bg_a = 0.0;
    vec3 q_res = mix(q_bg_col, q_col, q_screen);
    float q_alpha = mix(q_bg_a, max(q_src.a, q_screen), q_screen);
    return fx_out(vec4(q_res, clamp(q_alpha, 0.0, 1.0)));
}
""", margin=96)

make("vhs-pro", "VHS Pro", PS, PSD, PSCAT,
     "Analog VHS/NTSC chain: tape speed and wear, snow, tracking noise "
     "and head-switching tears at the frame bottom, edge wave, ringing, "
     "luma smear, chroma bleed and delay, hue phase error and interlaced "
     "fields, sized to the frame like a real deck.",
     [E("tapeSpeed", "Tape Speed", ["SP", "LP", "EP"], 1),
      F("tapeWear", "Tape Wear (%)", 42, 0, 100),
      F("snow", "Snow (%)", 26, 0, 100),
      F("trackingNoise", "Tracking Noise (%)", 38, 0, 100),
      F("headSwitching", "Head Switching (%)", 55, 0, 100),
      F("edgeWave", "Edge Wave (%)", 30, 0, 100),
      F("ringing", "Ringing (%)", 40, 0, 100),
      F("lumaSmear", "Luma Smear (%)", 45, 0, 100),
      F("colorBleed", "Color Bleed (%)", 30, 0, 100),
      F("chromaDelay", "Chroma Delay (px)", 4, -20, 40),
      A("hueShift", "Hue Shift", 0),
      F("tapeSaturation", "Saturation (%)", 88, 0, 200),
      F("deckSharpen", "Sharpen (%)", 35, 0, 100),
      E("fieldsMode", "Fields", ["Interlaced", "Progressive"], 0),
      B("scaleWithSize", "Scale With Video Size", True),
      F("dropouts", "Dropouts (%)", 18, 0, 100),
      F("mixTape", "Mix (%)", 100, 0, 100)],
     [("Fresh SP Tape", dict(tapeSpeed=0, tapeWear=8, snow=5,
                             trackingNoise=8, headSwitching=25)),
      ("Worn Rental", dict(tapeWear=85, snow=55, dropouts=60,
                           tapeSaturation=62)),
      ("EP Long Play", dict(tapeSpeed=2, lumaSmear=75, snow=45)),
      ("Tracking Off", dict(trackingNoise=100, headSwitching=90)),
      ("Head Switch Tear", dict(headSwitching=100, trackingNoise=20)),
      ("Music Video Loud", dict(tapeSaturation=165, deckSharpen=80,
                                colorBleed=55)),
      ("Faded Memories", dict(tapeSaturation=45, tapeWear=60, snow=35)),
      ("Hue Phase Error", dict(hueShift=28, colorBleed=70)),
      ("Ringing Deck", dict(ringing=95, deckSharpen=70)),
      ("Snow Storm", dict(snow=100, tapeWear=90)),
      ("Clean Transfer", dict(tapeSpeed=0, tapeWear=12, snow=8,
                              lumaSmear=18, fieldsMode=1)),
      ("Bottom Noise Band", dict(trackingNoise=80, edgeWave=65)),
      ("Half Mix", dict(mixTape=50))],
     r"""
vec4 sd_core(vec2 uv) {
    float q_scale = scaleWithSize > 0.5
        ? clamp(aurea.region.w / 480.0, 0.5, 6.0) : 1.0;
    float q_frame = floor(aurea.time.x * 24.0);
    float q_speed_k = tapeSpeed < 0.5 ? 0.55 : (tapeSpeed < 1.5 ? 1.0 : 1.7);
    vec2 q_uv = uv;
    // Edge wave + tracking wobble + head-switching tear at the bottom.
    q_uv.x += sin(uv.y * 46.0 + aurea.time.x * 2.1) * edgeWave * 0.01
            * 0.0022 * q_scale;
    float q_track_band = smoothstep(0.86, 0.985, uv.y);
    float q_track_noise = fx_hash(vec2(floor(uv.y * 240.0), q_frame + seed));
    q_uv.x += (q_track_noise - 0.5) * q_track_band
            * trackingNoise * 0.01 * 0.03;
    float q_head = smoothstep(0.965, 1.0, uv.y);
    q_uv.x += q_head * headSwitching * 0.01 * 0.055
            * (0.6 + 0.4 * sin(uv.y * 900.0 + q_frame));
    if (fieldsMode < 0.5) {
        float q_field = mod(floor(uv.y * aurea.region.w / q_scale), 2.0);
        q_uv.x += (q_field - 0.5) * 0.0016 * q_scale;
    }
    // Luma smear (horizontal) + chroma bleed/delay, NTSC style.
    float q_smear = lumaSmear * 0.01 * 14.0 * q_speed_k * q_scale;
    vec4 q_base = sd_src(q_uv);
    vec3 q_col = fx_straight(q_base).rgb;
    if (q_smear > 0.4) {
        vec3 q_blur_h = (fx_straight(sd_src(q_uv + fx_uv(vec2(q_smear, 0.0)))).rgb
                       + fx_straight(sd_src(q_uv - fx_uv(vec2(q_smear, 0.0)))).rgb
                       + q_col * 2.0) * 0.25;
        float q_l = fx_luma(q_blur_h);
        q_col = vec3(q_l) + (q_col - vec3(fx_luma(q_col)));
    }
    float q_bleed = colorBleed * 0.01 * 18.0 * q_scale;
    vec3 q_chroma_src = fx_straight(sd_blur8(
        q_uv + fx_uv(vec2(chromaDelay * q_scale + q_bleed * 0.4,
                          q_bleed * 0.12)), q_bleed + 3.0)).rgb;
    float q_l2 = fx_luma(q_col);
    q_col = max(vec3(q_l2) + (q_chroma_src - vec3(fx_luma(q_chroma_src))),
                vec3(0.0));
    // Ringing + deck sharpen: edge halos from the signal filters.
    vec3 q_soft = fx_straight(sd_blur8(q_uv, 3.0 * q_scale)).rgb;
    q_col += (q_col - q_soft) * (ringing * 0.01 * 0.9
                                + deckSharpen * 0.01 * 0.7);
    // Tape wear: noise, colour dropout bands, dropouts, snow.
    float q_wear_n = fx_hash(floor(fx_px(q_uv) / (2.0 * q_scale))
                             + vec2(q_frame * 13.0, seed));
    q_col += vec3(q_wear_n - 0.5) * tapeWear * 0.01 * 0.16 * q_speed_k;
    float q_band = fx_hash(vec2(floor(uv.y * 90.0), floor(q_frame / 3.0) + seed));
    float q_dropout = step(1.0 - dropouts * 0.01 * 0.35, q_band);
    q_col = mix(q_col, vec3(fx_luma(q_col)) * 1.15, q_dropout * 0.8);
    float q_color_drop = step(1.0 - tapeWear * 0.01 * 0.22,
                              fx_hash(vec2(floor(uv.y * 60.0), q_frame + seed * 3.0)));
    q_col = mix(q_col, vec3(fx_luma(q_col)), q_color_drop * 0.65);
    float q_snow_h = fx_hash(floor(fx_px(uv) / max(q_scale, 0.6))
                             + vec2(q_frame * 29.0, seed * 7.0));
    float q_snow = step(1.0 - snow * 0.01 * 0.4, q_snow_h);
    q_col += vec3(q_snow) * (0.35 + snow * 0.01 * 0.6);
    // Tracking band noise at the bottom.
    q_col += vec3(q_track_noise - 0.5) * q_track_band
           * trackingNoise * 0.01 * 0.85;
    q_col = mix(q_col, vec3(q_track_noise), q_head * headSwitching * 0.01 * 0.55);
    if (abs(hueShift) > 0.001) q_col = sd_hue_rot(q_col, hueShift);
    q_col = sd_sat(q_col, tapeSaturation * 0.01);
    vec4 q_orig = sd_src(uv);
    vec3 q_res = mix(fx_straight(q_orig).rgb, max(q_col, vec3(0.0)),
                     clamp(mixTape * 0.01, 0.0, 1.0));
    return fx_out(vec4(q_res, q_orig.a));
}
""", margin=96)

make("jlitch", "Jlitch", PS, PSD, PSCAT,
     "Runs a JPEG-style compression of every frame, measures exactly "
     "what the compression destroyed, and blends that error back over "
     "the footage: subtle digital texture to rainbow blocks, ultrasound "
     "and CMYK blobs, shaped by threshold, blur, gamma and colour space.",
     [F("jpegQuality", "Quality", 22, 1, 100),
      L("errorSource", "Error Source Layer"),
      F("textureGrain", "Texture (pre-grain) (%)", 30, 0, 100),
      F("amplification", "Amplification (x)", 3.2, 0, 20),
      F("errorGamma", "Error Gamma", 0.72, 0.1, 3),
      E("errorColorspace", "Error Colorspace",
        ["RGB", "YCbCr", "LAB (Approx)", "HSV", "Luminance"], 1),
      F("errorThreshold", "Error Threshold (%)", 4, 0, 90),
      B("invertError", "Invert Error", False),
      F("errorBlur", "Error Blur (px)", 1.5, 0, 60),
      F("temporalSmoothing", "Temporal Smoothing (%)", 35, 0, 100),
      E("blendModeJlitch", "Blend Mode",
        ["Add", "Subtract", "Multiply", "Screen", "Overlay",
         "Difference", "Error Only"], 0),
      F("blendAmount", "Blend Amount", 1.0, 0, 2),
      F("blockSize", "Block Size (px)", 8, 4, 32),
      E("chromaSubsample", "Chroma Subsampling",
        ["4:4:4", "4:2:2", "4:2:0"], 2),
      F("dcShift", "DC Coefficient Shift (%)", 0, -100, 100),
      F("acCrush", "AC Coefficient Crush (%)", 45, 0, 100)],
     [("Subtle Texture", dict(jpegQuality=55, amplification=1.6,
                              textureGrain=15)),
      ("Rainbow Blocks", dict(jpegQuality=8, amplification=6,
                              errorColorspace=0)),
      ("Ultrasound", dict(errorBlur=22, errorColorspace=4,
                          amplification=4.5, jpegQuality=18)),
      ("CMYK Blobs", dict(errorBlur=30, errorColorspace=3,
                          amplification=5, blendModeJlitch=3)),
      ("Error Only", dict(blendModeJlitch=6, amplification=4)),
      ("Difference Ghost", dict(blendModeJlitch=5, jpegQuality=14)),
      ("Multiply Grime", dict(blendModeJlitch=2, amplification=2.4,
                              errorThreshold=12)),
      ("Sparkle Grain", dict(textureGrain=95, jpegQuality=30,
                             temporalSmoothing=0)),
      ("Frozen Error", dict(temporalSmoothing=100, textureGrain=60)),
      ("Big Blocks", dict(blockSize=24, jpegQuality=16, amplification=4)),
      ("DC Shift Melt", dict(dcShift=65, jpegQuality=20)),
      ("AC Crushed Flat", dict(acCrush=92, jpegQuality=12,
                               amplification=5.5)),
      ("Overlay Crunch", dict(blendModeJlitch=4, amplification=3.8,
                              errorGamma=0.5))],
     r"""
vec3 jl_recon(vec2 q_uv, float q_frame) {
    // JPEG-style reconstruction: per-block DC + two AC gradient terms,
    // quantised by quality; chroma subsampled. Own approximation.
    vec2 q_px = fx_px(q_uv);
    vec2 q_block = floor(q_px / blockSize);
    vec2 q_local = fract(q_px / blockSize) - 0.5;
    vec2 q_block_uv = fx_uv((q_block + 0.5) * blockSize);
    vec3 q_dc = fx_straight(sd_blur8(q_block_uv, blockSize * 0.7)).rgb;
    vec3 q_gx = fx_straight(sd_src(q_block_uv
                  + fx_uv(vec2(blockSize * 0.5, 0.0)))).rgb
              - fx_straight(sd_src(q_block_uv
                  - fx_uv(vec2(blockSize * 0.5, 0.0)))).rgb;
    vec3 q_gy = fx_straight(sd_src(q_block_uv
                  + fx_uv(vec2(0.0, blockSize * 0.5)))).rgb
              - fx_straight(sd_src(q_block_uv
                  - fx_uv(vec2(0.0, blockSize * 0.5)))).rgb;
    float q_step = mix(0.42, 0.012, jpegQuality * 0.01);
    q_dc = floor(q_dc / q_step + 0.5) * q_step;
    q_dc += vec3(dcShift * 0.01 * 0.12)
          * (fx_hash(q_block + seed) - 0.5) * 2.0;
    float q_ac_step = q_step * (1.0 + acCrush * 0.01 * 6.0);
    q_gx = floor(q_gx / q_ac_step + 0.5) * q_ac_step;
    q_gy = floor(q_gy / q_ac_step + 0.5) * q_ac_step;
    vec3 q_recon = q_dc + q_gx * q_local.x + q_gy * q_local.y;
    int q_sub = int(floor(chromaSubsample + 0.5));
    if (q_sub > 0) {
        vec2 q_chroma_uv = q_uv;
        float q_cblock = blockSize * (q_sub == 1 ? 2.0 : 4.0);
        q_chroma_uv = fx_uv((floor(q_px / q_cblock) + 0.5) * q_cblock);
        vec3 q_chroma = fx_straight(sd_blur8(q_chroma_uv, q_cblock)).rgb;
        float q_l = fx_luma(q_recon);
        q_recon = vec3(q_l) + (q_chroma - vec3(fx_luma(q_chroma)));
    }
    return max(q_recon, vec3(0.0));
}
vec4 sd_core(vec2 uv) {
    vec4 q_orig = sd_src(uv);
    float q_frame = floor(aurea.time.x * 24.0);
    float q_boil = mix(q_frame, 0.0, temporalSmoothing * 0.01);
    vec3 q_src_col = fx_straight(q_orig).rgb;
    if (errorSource_connected)
        q_src_col = fx_straight(textureLod(errorSource, uv, 0.0)).rgb;
    vec3 q_grained = q_src_col;
    if (textureGrain > 0.5) {
        float q_g = fx_hash(floor(fx_px(uv)) + vec2(q_boil * 7.0, seed));
        q_grained += vec3(q_g - 0.5) * textureGrain * 0.01 * 0.5;
    }
    vec3 q_recon = jl_recon(uv, q_boil);
    vec3 q_err = q_grained - q_recon;
    int q_cs = int(floor(errorColorspace + 0.5));
    if (q_cs == 1) {
        q_err = vec3(fx_luma(q_err),
                     (q_err.b - fx_luma(q_err)) * 1.6,
                     (q_err.r - fx_luma(q_err)) * 1.6);
    } else if (q_cs == 2) {
        q_err = vec3(fx_luma(q_err) * 1.4, q_err.r - q_err.g,
                     q_err.g - q_err.b);
    } else if (q_cs == 3) {
        vec3 q_hsv = fx_rgb2hsv(clamp(abs(q_err) * 3.0, 0.0, 1.0));
        q_err = fx_hsv2rgb(vec3(fract(q_hsv.x + 0.35), 0.9,
                                q_hsv.z)) * sign(fx_luma(q_err) + 0.001);
    } else if (q_cs == 4) {
        q_err = vec3(fx_luma(q_err));
    }
    if (errorBlur > 0.5) {
        // Blur the error field by re-measuring it at ring offsets.
        vec3 q_sum = q_err;
        for (int q_i = 0; q_i < 8; ++q_i) {
            float q_a = float(q_i) * 0.78539816;
            vec2 q_ouv = uv + fx_uv(vec2(cos(q_a), sin(q_a)) * errorBlur);
            vec3 q_o = fx_straight(sd_src(q_ouv)).rgb - jl_recon(q_ouv, q_boil);
            q_sum += q_o;
        }
        q_err = q_sum / 9.0;
    }
    float q_mag = length(q_err);
    float q_gate = smoothstep(errorThreshold * 0.01,
                              errorThreshold * 0.01 + 0.08, q_mag);
    q_err *= q_gate;
    q_err = sign(q_err) * pow(abs(q_err), vec3(errorGamma));
    if (invertError > 0.5) q_err = vec3(0.5) - q_err;
    q_err *= amplification;
    vec3 q_base = fx_straight(q_orig).rgb;
    vec3 q_res;
    int q_bm = int(floor(blendModeJlitch + 0.5));
    if (q_bm == 0) q_res = q_base + q_err * blendAmount;
    else if (q_bm == 1) q_res = q_base - q_err * blendAmount;
    else if (q_bm == 2) q_res = q_base * (vec3(1.0) + q_err * blendAmount);
    else if (q_bm == 3) q_res = q_base + abs(q_err) * blendAmount
                              * (vec3(1.0) - q_base);
    else if (q_bm == 4) q_res = fx_blend(q_base,
                                clamp(vec3(0.5) + q_err, 0.0, 1.0), 4.0);
    else if (q_bm == 5) q_res = abs(q_base - abs(q_err) * blendAmount);
    else q_res = vec3(0.5) + q_err * blendAmount;
    if (q_bm == 4) q_res = mix(q_base, q_res, clamp(blendAmount, 0.0, 1.0));
    return fx_out(vec4(max(q_res, vec3(0.0)), q_orig.a));
}
""", margin=96)

make("heatmap", "Heatmap", PS, PSD, PSCAT,
     "Thermal-camera look: a heat field estimated from the subject "
     "(centre/skin/saturation approximation, pick point or structure), "
     "refined to the edges, coloured with twelve thermal palettes and "
     "run through a simulated sensor with noise, blooming and scan lines. "
     "No AI model; the approximation is noted in the research file.",
     [E("heatSource", "Heat Source",
        ["Auto Subject (Approx)", "Pick Point", "Structure"], 0),
      P("heatPoint", "Heat Point", [0.5, 0.42]),
      F("heatSpread", "Heat Spread (%)", 55, 5, 200),
      F("sensorResolution", "Sensor Resolution", 320, 64, 1024),
      B("removeBias", "Remove Positional Bias", False),
      E("palette", "Palette",
        ["Inferno", "Magma", "Ironbow", "Rainbow", "White Hot",
         "Black Hot", "Sulphur", "Ember", "Green Phosphor",
         "White Phosphor", "Aerochrome", "Infrared"], 0),
      E("detailMode", "Detail",
        ["Blocky Sensor", "Smooth", "Edge Aware"], 2),
      F("edgeSnap", "Edge Snap (%)", 65, 0, 100),
      F("relief", "Relief (%)", 45, 0, 100),
      F("textureAmt", "Texture (%)", 30, 0, 100),
      F("materialResponse", "Material Response (%)", 35, -100, 100),
      B("invertHeat", "Invert Heat", False),
      B("sensorSim", "Enable Sensor Sim", True),
      F("thermalNoise", "Thermal Noise (%)", 26, 0, 100),
      F("fixedPattern", "Fixed Pattern (%)", 16, 0, 100),
      F("blooming", "Blooming (%)", 42, 0, 100),
      F("scanLinesHeat", "Scan Lines (%)", 22, 0, 100),
      B("autoLevels", "Auto Levels", True),
      F("blackPoint", "Black Point (%)", 8, 0, 80),
      F("whitePoint", "White Point (%)", 92, 20, 100),
      F("heatGamma", "Heat Gamma", 1.05, 0.3, 3),
      F("blendSource", "Blend With Source (%)", 0, 0, 100),
      B("readoutMarkers", "Temperature Readout Markers", False)],
     [("Inferno Subject", dict()),
      ("Ironbow Classic", dict(palette=2, sensorResolution=220)),
      ("Rainbow Weather", dict(palette=3, detailMode=1, relief=20)),
      ("White Hot", dict(palette=4, thermalNoise=40)),
      ("Black Hot", dict(palette=5, blooming=15)),
      ("Green Phosphor", dict(palette=8, scanLinesHeat=55)),
      ("Aerochrome IR", dict(palette=10, blendSource=25)),
      ("Blocky Sensor", dict(detailMode=0, sensorResolution=110,
                             fixedPattern=45)),
      ("Pick Point Hotspot", dict(heatSource=1, heatSpread=38)),
      ("Structure Heat", dict(heatSource=2, relief=75, textureAmt=60)),
      ("Clean Sensor", dict(sensorSim=False, detailMode=1)),
      ("Noisy Old Camera", dict(thermalNoise=80, fixedPattern=60,
                                scanLinesHeat=65, sensorResolution=160)),
      ("Readout Overlay", dict(readoutMarkers=True, palette=2))],
     r"""
vec3 hm_palette(float q_t, float q_mode) {
    q_t = clamp(q_t, 0.0, 1.0);
    int q_m = int(floor(q_mode + 0.5));
    vec3 q_c0; vec3 q_c1; vec3 q_c2; vec3 q_c3;
    if (q_m == 1) { q_c0 = vec3(0.01, 0.0, 0.05); q_c1 = vec3(0.35, 0.05, 0.35);
                    q_c2 = vec3(0.85, 0.3, 0.25); q_c3 = vec3(1.0, 0.95, 0.8); }
    else if (q_m == 2) { q_c0 = vec3(0.0); q_c1 = vec3(0.35, 0.0, 0.55);
                    q_c2 = vec3(0.95, 0.35, 0.05); q_c3 = vec3(1.0, 1.0, 0.85); }
    else if (q_m == 3) { q_c0 = vec3(0.0, 0.0, 0.4); q_c1 = vec3(0.0, 0.6, 0.9);
                    q_c2 = vec3(0.2, 0.9, 0.2); q_c3 = vec3(1.0, 0.15, 0.05); }
    else if (q_m == 4) { q_c0 = vec3(0.0); q_c1 = vec3(0.3); q_c2 = vec3(0.7);
                    q_c3 = vec3(1.0); }
    else if (q_m == 5) { q_c0 = vec3(1.0); q_c1 = vec3(0.7); q_c2 = vec3(0.3);
                    q_c3 = vec3(0.0); }
    else if (q_m == 6) { q_c0 = vec3(0.05, 0.0, 0.15); q_c1 = vec3(0.4, 0.1, 0.5);
                    q_c2 = vec3(0.95, 0.75, 0.15); q_c3 = vec3(1.0, 1.0, 0.9); }
    else if (q_m == 7) { q_c0 = vec3(0.02); q_c1 = vec3(0.45, 0.05, 0.0);
                    q_c2 = vec3(0.95, 0.4, 0.05); q_c3 = vec3(1.0, 0.85, 0.4); }
    else if (q_m == 8) { q_c0 = vec3(0.0, 0.03, 0.0); q_c1 = vec3(0.0, 0.3, 0.08);
                    q_c2 = vec3(0.25, 0.9, 0.35); q_c3 = vec3(0.9, 1.0, 0.9); }
    else if (q_m == 9) { q_c0 = vec3(0.05); q_c1 = vec3(0.35, 0.38, 0.4);
                    q_c2 = vec3(0.75, 0.8, 0.85); q_c3 = vec3(1.0); }
    else if (q_m == 10) { q_c0 = vec3(0.0, 0.1, 0.25); q_c1 = vec3(0.1, 0.45, 0.3);
                    q_c2 = vec3(0.9, 0.25, 0.35); q_c3 = vec3(1.0, 0.75, 0.8); }
    else if (q_m == 11) { q_c0 = vec3(0.0, 0.0, 0.2); q_c1 = vec3(0.5, 0.0, 0.4);
                    q_c2 = vec3(0.95, 0.5, 0.0); q_c3 = vec3(1.0, 1.0, 0.6); }
    else { q_c0 = vec3(0.0, 0.0, 0.08); q_c1 = vec3(0.45, 0.05, 0.35);
           q_c2 = vec3(0.95, 0.45, 0.1); q_c3 = vec3(1.0, 0.98, 0.75); }
    vec3 q_col = mix(q_c0, q_c1, smoothstep(0.0, 0.38, q_t));
    q_col = mix(q_col, q_c2, smoothstep(0.38, 0.72, q_t));
    q_col = mix(q_col, q_c3, smoothstep(0.72, 1.0, q_t));
    return fx_lin(q_col);
}
float hm_heat(vec2 q_uv) {
    vec4 q_src = sd_blur8(q_uv, 7.0);
    vec3 q_s = fx_srgb(fx_straight(q_src).rgb);
    float q_luma = fx_luma(q_s);
    float q_sat = fx_rgb2hsv(q_s).y;
    float q_skin = smoothstep(0.03, 0.16, q_s.r - q_s.b)
                 * smoothstep(0.6, 0.18, abs(q_s.r - q_s.g - 0.13));
    float q_heat;
    int q_hs = int(floor(heatSource + 0.5));
    if (q_hs == 1) {
        float q_d = length((q_uv - heatPoint)
                    * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0));
        q_heat = exp(-q_d * q_d / max(heatSpread * 0.01 * 0.22, 0.004));
        q_heat = q_heat * 0.82 + q_luma * 0.28;
    } else if (q_hs == 2) {
        q_heat = q_luma * 0.78 + q_sat * 0.3 + sd_edge(q_uv) * 0.22;
    } else {
        float q_center = removeBias > 0.5 ? 0.45
            : smoothstep(0.95, 0.2, length(q_uv - vec2(0.5, 0.44)));
        q_heat = q_center * 0.4 + q_skin * 0.5 + q_luma * 0.42
               + q_sat * 0.18;
        q_heat *= 0.35 + 0.65 * q_src.a;
    }
    q_heat += q_skin * materialResponse * 0.01 * 0.45;
    return clamp(q_heat, 0.0, 1.25);
}
vec4 sd_core(vec2 uv) {
    vec4 q_orig = sd_src(uv);
    vec2 q_grid = vec2(sensorResolution,
                       sensorResolution * aurea.region.w
                       / max(aurea.region.z, 1.0));
    vec2 q_cell_uv = (floor(uv * q_grid) + 0.5) / q_grid;
    float q_heat;
    int q_dm = int(floor(detailMode + 0.5));
    if (q_dm == 0) q_heat = hm_heat(q_cell_uv);
    else if (q_dm == 1) q_heat = hm_heat(uv) * 0.6 + hm_heat(q_cell_uv) * 0.4;
    else {
        float q_coarse = hm_heat(q_cell_uv);
        float q_fine = hm_heat(uv);
        q_heat = mix(q_coarse, q_fine, edgeSnap * 0.01);
    }
    if (relief > 0.5) {
        vec2 q_g = sd_grad(uv, 3.0);
        q_heat += dot(q_g, normalize(vec2(-0.6, -0.8)))
                * relief * 0.01 * 1.15;
    }
    if (textureAmt > 0.5) {
        float q_detail = fx_luma(fx_straight(q_orig).rgb)
                       - fx_luma(fx_straight(sd_blur8(uv, 6.0)).rgb);
        q_heat += q_detail * textureAmt * 0.01 * 1.6;
    }
    if (autoLevels > 0.5) q_heat = clamp((q_heat - 0.16) / 0.72, 0.0, 1.0);
    else q_heat = clamp((q_heat - blackPoint * 0.01)
                        / max(whitePoint * 0.01 - blackPoint * 0.01, 0.05),
                        0.0, 1.0);
    q_heat = pow(clamp(q_heat, 0.0, 1.0), heatGamma);
    if (invertHeat > 0.5) q_heat = 1.0 - q_heat;
    vec3 q_col = hm_palette(q_heat, palette);
    if (sensorSim > 0.5) {
        float q_frame = floor(aurea.time.x * 24.0);
        q_col += vec3(fx_hash(floor(uv * q_grid) + vec2(q_frame, seed)) - 0.5)
               * thermalNoise * 0.01 * 0.22;
        q_col += vec3(fx_hash(floor(uv * q_grid) + vec2(seed, 3.0)) - 0.5)
               * fixedPattern * 0.01 * 0.3;
        q_col += hm_palette(clamp(q_heat + 0.25, 0.0, 1.0), palette)
               * smoothstep(0.78, 1.0, q_heat) * blooming * 0.01 * 0.8;
        float q_scan = 0.5 + 0.5 * sin(uv.y * aurea.region.w * 3.14159265);
        q_col *= 1.0 - q_scan * scanLinesHeat * 0.01 * 0.35;
    }
    if (readoutMarkers > 0.5) {
        vec2 q_d = (uv - heatPoint) * aurea.region.zw;
        float q_cross = (1.0 - smoothstep(1.0, 2.2, abs(q_d.x)))
                      * step(abs(q_d.y), 26.0)
                      + (1.0 - smoothstep(1.0, 2.2, abs(q_d.y)))
                      * step(abs(q_d.x), 26.0);
        float q_ring = 1.0 - smoothstep(1.4, 3.0, abs(length(q_d) - 34.0));
        q_col = mix(q_col, vec3(1.0), clamp(q_cross + q_ring, 0.0, 1.0) * 0.9);
    }
    vec3 q_res = mix(q_col, fx_straight(q_orig).rgb, blendSource * 0.01);
    return fx_out(vec4(q_res, q_orig.a));
}
""", margin=64)

make("amalgam", "Amalgam", PS, PSD, PSCAT,
     "Morphs one shot into a target layer with a seamless frequency "
     "blend: both images are split into Laplacian-style bands and each "
     "band blends through a brightness/directional mask, so seams "
     "disappear. Without a target layer a mirrored, graded copy of the "
     "source stands in so the transition still reads.",
     [L("targetLayer", "Target Layer"),
      E("resizeMode", "Resize",
        ["Off", "Target To Source", "Source To Target"], 1),
      B("swapLayers", "Swap Source / Target", False),
      E("maskMode", "Mask", ["Target Brightness", "Source Brightness",
                             "Full"], 0),
      E("directionMode", "Direction",
        ["None", "Left To Right", "Right To Left", "Top To Bottom",
         "Bottom To Top", "Diagonal"], 0),
      F("transitionPct", "Transition (%)", 52, 0, 100),
      F("smoothness", "Smoothness (%)", 42, 0, 100),
      F("pyramidLevels", "Pyramid Levels", 6, 1, 10),
      B("invertMask", "Invert Mask", False),
      F("warpAmount", "Warp Toward Target (px)", 14, 0, 120),
      F("warpScale", "Warp Scale (px)", 90, 10, 500),
      F("colorMatch", "Colour Match (%)", 30, 0, 100),
      F("detailBoost", "Detail Preserve (%)", 40, 0, 100),
      F("seamGlow", "Seam Glow (%)", 0, 0, 100),
      C("seamColor", "Seam Color", "#FFD23D"),
      E("fallbackMode", "No-Target Fallback",
        ["Mirrored Grade", "Blurred Echo", "Hue Shifted"], 0)],
     [("Halfway Morph", dict(transitionPct=50)),
      ("Early Reveal", dict(transitionPct=24, smoothness=25)),
      ("Late Reveal", dict(transitionPct=78, smoothness=60)),
      ("Seamless Wipe", dict(maskMode=2, directionMode=1,
                             transitionPct=50, pyramidLevels=9)),
      ("Diagonal Wipe", dict(maskMode=2, directionMode=5,
                             transitionPct=55)),
      ("Source Luma Mask", dict(maskMode=1, transitionPct=48)),
      ("Hard Seam", dict(pyramidLevels=1, smoothness=6)),
      ("Deep Pyramid", dict(pyramidLevels=10, smoothness=75)),
      ("Warped Morph", dict(warpAmount=55, warpScale=140)),
      ("Glowing Seam", dict(seamGlow=80, smoothness=30)),
      ("Inverted Reveal", dict(invertMask=True, transitionPct=52)),
      ("Swapped Direction", dict(swapLayers=True, transitionPct=45)),
      ("Top Down Blend", dict(directionMode=3, maskMode=2,
                              transitionPct=52))],
     r"""
vec4 am_target(vec2 q_uv) {
    if (targetLayer_connected) {
        vec2 q_tuv = q_uv;
        if (resizeMode < 0.5) q_tuv = clamp(q_uv, vec2(0.0), vec2(1.0));
        return textureLod(targetLayer, q_tuv, 0.0);
    }
    int q_fb = int(floor(fallbackMode + 0.5));
    if (q_fb == 1) return sd_blur8(q_uv + fx_uv(vec2(26.0, -14.0)), 16.0);
    vec4 q_mirror = sd_src(vec2(1.0 - q_uv.x, q_uv.y));
    vec3 q_c = fx_straight(q_mirror).rgb;
    if (q_fb == 2) q_c = sd_hue_rot(q_c, 1.9);
    else q_c = sd_sat(q_c, 1.35) * vec3(1.08, 0.94, 0.82);
    return fx_out(vec4(q_c, q_mirror.a));
}
float am_mask(vec2 q_uv, float q_band_soft) {
    float q_drive;
    int q_mm = int(floor(maskMode + 0.5));
    if (q_mm == 2) q_drive = 0.5;
    else if (q_mm == 1)
        q_drive = fx_luma(fx_srgb(fx_straight(sd_blur8(q_uv, 18.0)).rgb));
    else
        q_drive = fx_luma(fx_srgb(fx_straight(am_target(q_uv)).rgb));
    float q_dir_t = 0.5;
    int q_dm = int(floor(directionMode + 0.5));
    if (q_dm == 1) q_dir_t = q_uv.x;
    else if (q_dm == 2) q_dir_t = 1.0 - q_uv.x;
    else if (q_dm == 3) q_dir_t = q_uv.y;
    else if (q_dm == 4) q_dir_t = 1.0 - q_uv.y;
    else if (q_dm == 5) q_dir_t = (q_uv.x + q_uv.y) * 0.5;
    if (q_dm > 0) q_drive = q_mm == 2 ? q_dir_t
                                     : mix(q_drive, q_dir_t, 0.55);
    if (invertMask > 0.5) q_drive = 1.0 - q_drive;
    float q_soft = max(smoothness * 0.01 * 0.55 + q_band_soft, 0.004);
    float q_edge = transitionPct * 0.01 * (1.0 + q_soft * 2.0) - q_soft;
    return smoothstep(q_edge - q_soft, q_edge + q_soft, 1.0 - q_drive);
}
vec4 sd_core(vec2 uv) {
    vec2 q_warp_uv = uv;
    if (warpAmount > 0.5) {
        vec2 q_g = sd_grad(uv, warpScale * 0.12);
        float q_mid = sin(transitionPct * 0.01 * 3.14159265);
        q_warp_uv = uv + fx_uv(normalize(q_g + vec2(0.0001))
                               * warpAmount * q_mid);
    }
    vec4 q_src = sd_src(q_warp_uv);
    vec4 q_tgt = am_target(q_warp_uv);
    if (swapLayers > 0.5) { vec4 q_tmp = q_src; q_src = q_tgt; q_tgt = q_tmp; }
    if (colorMatch > 0.5) {
        vec3 q_src_avg = fx_straight(sd_blur8(uv, 90.0)).rgb;
        vec3 q_tgt_avg = fx_straight(am_target(vec2(0.5))).rgb;
        vec3 q_shift = (q_tgt_avg - q_src_avg) * colorMatch * 0.01 * 0.6;
        q_src = fx_out(vec4(fx_straight(q_src).rgb + q_shift, q_src.a));
    }
    // Three-band Laplacian-style blend; pyramid levels widen the bands.
    float q_spread = 0.35 + pyramidLevels * 0.16;
    vec4 q_src_low = sd_blur8(q_warp_uv, 46.0 * q_spread);
    vec4 q_tgt_low = am_target(q_warp_uv);
    vec4 q_tgt_blur = sd_blur8(q_warp_uv, 46.0 * q_spread);
    if (targetLayer_connected) {
        q_tgt_low = textureLod(targetLayer, q_warp_uv, 0.0);
    }
    vec3 q_src_mid = fx_straight(sd_blur8(q_warp_uv, 9.0 * q_spread)).rgb
                   - fx_straight(q_src_low).rgb;
    vec3 q_tgt_mid = fx_straight(q_tgt_blur).rgb
                   - fx_straight(q_tgt_low).rgb;
    if (targetLayer_connected) {
        q_tgt_mid = fx_straight(q_tgt).rgb - fx_straight(q_tgt_low).rgb;
    }
    vec3 q_src_hi = fx_straight(q_src).rgb
                  - fx_straight(sd_blur8(q_warp_uv, 9.0 * q_spread)).rgb;
    vec3 q_tgt_hi = fx_straight(q_tgt).rgb
                  - fx_straight(q_tgt_blur).rgb;
    float q_m_low = am_mask(uv, 0.16 * q_spread);
    float q_m_mid = am_mask(uv, 0.05 * q_spread);
    float q_m_hi = am_mask(uv, 0.012);
    vec3 q_col = mix(fx_straight(q_src_low).rgb,
                     fx_straight(q_tgt_low).rgb, q_m_low)
               + mix(q_src_mid, q_tgt_mid, q_m_mid)
               + mix(q_src_hi, q_tgt_hi, q_m_hi)
               * (0.6 + detailBoost * 0.01 * 0.7);
    float q_alpha = mix(q_src.a, q_tgt.a, q_m_mid);
    if (seamGlow > 0.5) {
        float q_seam = q_m_mid * (1.0 - q_m_mid) * 4.0;
        q_col += seamColor.rgb * q_seam * seamGlow * 0.01 * 0.8;
    }
    return fx_out(vec4(max(q_col, vec3(0.0)), q_alpha));
}
""", margin=128)

make("real-lenses", "Real Lenses", PS, PSD, PSCAT,
     "A piece of glass in front of the footage plus the camera that "
     "films it: magnifier, crystal ball, reeded/fluted glass, prism and "
     "faceted cuts with dispersion, housing and coating, shot through "
     "ideal or classic lens models with defocus bokeh, blade shape, "
     "anamorphic squeeze and highlight boost. Analytic optics, not "
     "raytraced glass.",
     [E("shape", "Glass Shape",
        ["Biconvex (Magnifier)", "Biconcave", "Meniscus", "Ball",
         "None (Camera Only)", "Reeded Glass", "Fluted Glass",
         "Prism", "Faceted Glass"], 3),
      E("glassType", "Glass",
        ["Crown (N-BK7)", "Flint (N-SF11)", "Fused Silica",
         "Dense Flint (N-SF66)", "Diamond", "Water"], 0),
      P("lensPosition", "Glass Position", [0.5, 0.5]),
      F("distanceCm", "Distance (cm)", 42, 2, 400),
      F("diameterCm", "Diameter (cm)", 26, 2, 120),
      F("curvatureLens", "Curvature (%)", 55, 0, 100),
      F("ribs", "Ribs / Facets", 14, 2, 64),
      F("housingWidth", "Housing Width (mm)", 7, 0, 60),
      C("housingColor", "Housing Color", "#1A1A1E"),
      F("reflections", "Reflections (%)", 65, 0, 200),
      F("coating", "Coating (%)", 40, 0, 100),
      F("glassWear", "Glass Wear (%)", 0, 0, 100),
      E("lensModel", "Camera Lens Model",
        ["Ideal (Thin Lens)", "Double-Gauss 50mm f/2",
         "Cooke Triplet 50mm f/4", "Petzval Portrait 85mm f/2",
         "Retrofocus 24mm f/2.8", "Telephoto 135mm f/2.8",
         "Landscape Meniscus 50mm f/11", "Plano-Convex Singlet"], 0),
      F("focalLength", "Focal Length (mm)", 50, 14, 200),
      F("fStop", "F-Stop", 2.8, 0.95, 16),
      F("defocus", "Defocus (%)", 0, 0, 12),
      F("anamorphic", "Anamorphic Squeeze (x)", 1.0, 1, 2.4),
      F("dispersion", "Dispersion (%)", 60, 0, 300),
      F("blades", "Aperture Blades (0 = round)", 0, 0, 12),
      A("bladeRotation", "Blade Rotation", 0),
      F("bokehRim", "Bokeh Rim (%)", 25, -100, 100),
      F("catEye", "Cat Eye (%)", 20, 0, 100),
      F("highlightBoost", "Highlight Boost", 35, 0, 200),
      F("flareAmount", "Flare (%)", 30, 0, 200)],
     [("Crystal Ball", dict(shape=3, diameterCm=30, reflections=90)),
      ("Magnifier", dict(shape=0, diameterCm=34, curvatureLens=70)),
      ("Reducing Glass", dict(shape=1, diameterCm=40)),
      ("Reeded Shower Door", dict(shape=5, ribs=18, diameterCm=90,
                                  distanceCm=18)),
      ("Fluted Columns", dict(shape=6, ribs=10, diameterCm=90,
                              distanceCm=18)),
      ("Prism Rainbow", dict(shape=7, dispersion=220, glassType=4)),
      ("Faceted Cut Glass", dict(shape=8, ribs=22, dispersion=140)),
      ("Petzval Swirl", dict(shape=4, lensModel=3, defocus=4.5,
                             fStop=2, bokehRim=70)),
      ("Anamorphic Cinema", dict(shape=4, anamorphic=2, defocus=3.5,
                                 flareAmount=90)),
      ("Hex Bokeh", dict(shape=4, blades=6, defocus=5, highlightBoost=90)),
      ("Diamond Dispersion", dict(shape=3, glassType=4, dispersion=260)),
      ("Worn Vintage Glass", dict(shape=2, glassWear=75, coating=5,
                                  lensModel=7)),
      ("Camera Only Blur", dict(shape=4, defocus=6, fStop=1.4,
                                catEye=65))],
     r"""
vec4 sd_core(vec2 uv) {
    // Camera framing from focal length + lens model character.
    float q_zoom = clamp(50.0 / max(focalLength, 8.0), 0.45, 2.6);
    vec2 q_cam_uv = (uv - 0.5) * q_zoom + 0.5;
    int q_model = int(floor(lensModel + 0.5));
    float q_swirl = q_model == 3 ? 0.55 : (q_model == 7 ? 0.3 : 0.0);
    float q_distort = q_model == 4 ? -0.16 : (q_model == 2 ? 0.05
                    : (q_model == 7 ? 0.12 : 0.0));
    vec2 q_cc = q_cam_uv - 0.5;
    float q_r2 = dot(q_cc, q_cc);
    q_cam_uv += q_cc * q_r2 * q_distort;
    q_cam_uv = 0.5 + fx_rot(q_cc, q_swirl * q_r2 * 1.6);
    float q_ior = 1.52;
    int q_glass = int(floor(glassType + 0.5));
    if (q_glass == 1) q_ior = 1.78;
    else if (q_glass == 2) q_ior = 1.46;
    else if (q_glass == 3) q_ior = 1.92;
    else if (q_glass == 4) q_ior = 2.42;
    else if (q_glass == 5) q_ior = 1.33;
    float q_bend = (q_ior - 1.0) * curvatureLens * 0.01;
    // Glass object geometry.
    float q_radius = clamp(diameterCm / max(distanceCm, 2.0) * 0.42,
                           0.04, 1.4);
    vec2 q_rel = (uv - lensPosition)
               * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
    float q_dist = length(q_rel);
    int q_shape = int(floor(shape + 0.5));
    float q_inside = q_shape == 4 ? 0.0
        : 1.0 - smoothstep(q_radius - 0.004, q_radius + 0.004, q_dist);
    if (q_shape >= 5) {
        q_inside = 1.0 - smoothstep(q_radius * 1.9, q_radius * 2.0,
                                    max(abs(q_rel.x), abs(q_rel.y) * 0.72));
    }
    vec2 q_sample = q_cam_uv;
    vec2 q_local = q_rel / max(q_radius, 0.001);
    if (q_inside > 0.01) {
        if (q_shape == 0) {          // magnifier
            q_sample = lensPosition + (q_cam_uv - lensPosition)
                     / (1.0 + q_bend * 2.6 * (1.0 - q_dist / q_radius));
        } else if (q_shape == 1) {   // diverging
            q_sample = lensPosition + (q_cam_uv - lensPosition)
                     * (1.0 + q_bend * 1.7);
        } else if (q_shape == 2) {   // meniscus: gentle shift
            q_sample = q_cam_uv + q_local * q_bend * 0.05;
        } else if (q_shape == 3) {   // ball: inverted image
            vec2 q_ball = -q_local * (0.55 + q_bend * 0.5);
            q_sample = lensPosition + q_ball * q_radius
                     * vec2(aurea.region.w / max(aurea.region.z, 1.0), 1.0);
        } else if (q_shape == 5 || q_shape == 6) {  // ribs
            float q_rib = fract((uv.x - lensPosition.x)
                                * ribs / max(q_radius * 2.0, 0.01));
            float q_sign = q_shape == 5 ? 1.0 : -1.0;
            q_sample.x += (q_rib - 0.5) * q_bend * 0.16 * q_sign;
            q_sample.y += sin(q_rib * 6.2831853) * q_bend * 0.012;
        } else if (q_shape == 7) {   // prism
            q_sample = q_cam_uv + vec2(q_bend * 0.14, -q_bend * 0.05);
        } else if (q_shape == 8) {   // facets
            vec2 q_cell_id; float q_edge_d;
            fx_voronoi(uv * ribs * 0.55 + seed, q_cell_id, q_edge_d);
            vec2 q_off = fx_hash2(q_cell_id) - 0.5;
            q_sample = q_cam_uv + q_off * q_bend * 0.11;
        }
    }
    // Dispersion: per-channel radial split through the glass.
    float q_disp = dispersion * 0.01 * (q_ior - 1.0) * 0.02;
    vec3 q_col;
    vec2 q_radial = normalize(q_rel + vec2(0.0001));
    q_col.r = fx_straight(sd_src(q_sample + q_radial * q_disp * q_inside)).r;
    q_col.g = fx_straight(sd_src(q_sample)).g;
    q_col.b = fx_straight(sd_src(q_sample - q_radial * q_disp * q_inside)).b;
    float q_alpha = sd_src(q_sample).a;
    // Defocus bokeh from the camera (f-stop + defocus + anamorphic).
    float q_blur_r = defocus * 2.6 + max(2.8 - fStop, 0.0) * defocus * 0.8;
    if (q_blur_r > 0.6) {
        vec3 q_bokeh = vec3(0.0); float q_wsum = 0.0;
        int q_taps = sd_taps();
        for (int q_i = 0; q_i < 64; ++q_i) {
            if (q_i >= q_taps) break;
            float q_t = (float(q_i) + 0.5) / float(q_taps);
            float q_a = float(q_i) * 2.39996323;
            float q_rr = sqrt(q_t);
            if (blades > 2.5) {
                float q_sector = 6.2831853 / floor(blades + 0.5);
                float q_aa = mod(q_a - bladeRotation, q_sector) - q_sector * 0.5;
                q_rr *= cos(q_sector * 0.5) / max(cos(q_aa), 0.3);
            }
            vec2 q_off = vec2(cos(q_a), sin(q_a) / max(anamorphic, 0.4))
                       * q_rr * q_blur_r;
            q_off *= 1.0 - catEye * 0.01 * q_r2 * 1.4
                   * step(0.0, dot(normalize(q_off + vec2(0.0001)),
                                   normalize(q_cc + vec2(0.0001))));
            vec3 q_s = fx_straight(sd_src(q_sample + fx_uv(q_off))).rgb;
            float q_bright = smoothstep(0.55, 1.0, fx_luma(fx_srgb(q_s)));
            q_s *= 1.0 + q_bright * highlightBoost * 0.01 * 1.8;
            float q_w = 1.0 + bokehRim * 0.01 * smoothstep(0.55, 1.0, q_t) * 2.2;
            q_bokeh += q_s * q_w;
            q_wsum += q_w;
        }
        q_col = mix(q_col, q_bokeh / max(q_wsum, 0.001),
                    clamp(q_blur_r / 14.0, 0.25, 1.0));
    }
    // Housing ring, reflections, coating, wear.
    if (housingWidth > 0.5 && q_shape < 5) {
        float q_ring_w = housingWidth * 0.0016;
        float q_ring = smoothstep(q_radius + q_ring_w, q_radius, q_dist)
                     * smoothstep(q_radius - 0.004, q_radius + 0.002, q_dist);
        float q_shade = 0.65 + 0.55 * clamp(-q_rel.x / max(q_radius, 0.01)
                                            * 0.5 + 0.5, 0.0, 1.0);
        q_col = mix(q_col, housingColor.rgb * q_shade, q_ring);
        q_alpha = max(q_alpha, q_ring);
    }
    if (q_inside > 0.01 && reflections > 0.5) {
        float q_fresnel = pow(clamp(q_dist / max(q_radius, 0.001), 0.0, 1.0),
                              3.0);
        vec3 q_refl = fx_straight(sd_blur8(vec2(1.0 - uv.x, uv.y), 30.0)).rgb;
        vec3 q_coat_tint = mix(vec3(1.0), vec3(0.55, 0.6, 1.15),
                               coating * 0.01);
        q_col += q_refl * q_fresnel * reflections * 0.01 * 0.4
               * q_coat_tint * (1.0 - coating * 0.005);
        float q_glint = pow(clamp(1.0 - length(q_local - vec2(-0.42, -0.45))
                                  * 2.1, 0.0, 1.0), 5.0);
        q_col += vec3(q_glint) * reflections * 0.01 * 0.75 * q_coat_tint;
    }
    if (glassWear > 0.5 && q_inside > 0.01) {
        float q_scratch = fx_noise(fx_px(uv) * vec2(0.02, 0.6) + seed);
        float q_dust = step(0.985, fx_hash(floor(fx_px(uv) / 2.0) + seed));
        q_col += (smoothstep(0.78, 0.95, q_scratch) * 0.25 + q_dust * 0.4)
               * glassWear * 0.01;
    }
    if (flareAmount > 0.5) {
        vec3 q_flare = fx_bright(sd_blur8(uv, 70.0), 0.6, 0.3).rgb;
        q_col += q_flare * flareAmount * 0.01 * 0.55
               * vec3(1.0, 0.82, 0.62);
    }
    return fx_out(vec4(max(q_col, vec3(0.0)), q_alpha));
}
""", margin=160)

make("timefield-4d", "Timefield 4D", PS, PSD, PSCAT,
     "Stacks the frames around the current time into a 3D volume of "
     "time: solid block, translucent smoke, separated slice cards or a "
     "cross-section through time, with glass/frost, bend into a ring, "
     "point cloud and trail tint. Slices interpolate between the "
     "current and history frames available to the shader.",
     [E("renderMode", "Render Mode",
        ["Solid", "Translucent Volume", "Separated Slices",
         "Cross Section"], 1),
      E("blendModeTF", "Blend Mode",
        ["Over", "Additive", "Maximum", "Average"], 0),
      E("opacityFrom", "Opacity From",
        ["Brightness", "Luminance", "Saturation", "Alpha"], 1),
      F("opacityThreshold", "Opacity Threshold (%)", 22, 0, 95),
      F("opacitySoftness", "Opacity Softness (%)", 42, 0, 100),
      B("motionOnly", "Motion Only", False),
      F("glassAmt", "Glass (%)", 25, 0, 100),
      F("frostAmt", "Frost (%)", 18, 0, 100),
      F("edgeGlow", "Edge Glow (%)", 40, 0, 200),
      F("iridescence", "Iridescence (%)", 30, 0, 100),
      F("framesBefore", "Frames Before", 24, 0, 96),
      F("framesAfter", "Frames After", 24, 0, 96),
      F("frameStep", "Frame Step", 1, 1, 12),
      E("cutMode", "Cut", ["None", "Hide Future", "Hide Past"], 0),
      F("trailFade", "Trail Fade (%)", 55, 0, 100),
      C("trailTint", "Trail Tint", "#4DD8FF"),
      F("lengthDepth", "Length (depth %)", 62, 0, 200),
      F("bendDeg", "Bend (deg)", 0, -360, 360),
      A("rotationX", "Rotation X", -14),
      A("rotationY", "Rotation Y", 22),
      F("scaleTF", "Scale (%)", 92, 20, 200),
      F("transitionCompletion", "Transition Completion (%)", 0, 0, 100),
      E("pointCloudMode", "Point Cloud",
        ["Off", "Points Only", "Points Over Render"], 0),
      F("pointDensity", "Point Density", 90, 12, 320),
      F("pointSize", "Point Size (px)", 3, 0.5, 16),
      F("sliceGap", "Slice Gap (%)", 45, 0, 100)],
     [("Translucent Smoke", dict()),
      ("Solid Time Block", dict(renderMode=0, rotationY=32, glassAmt=10)),
      ("Slice Cards", dict(renderMode=2, sliceGap=70, rotationY=28)),
      ("Cross Section", dict(renderMode=3, rotationY=18)),
      ("Glass Panes", dict(glassAmt=90, frostAmt=8, edgeGlow=90)),
      ("Frosted Slabs", dict(frostAmt=85, glassAmt=40)),
      ("Time Ring", dict(bendDeg=320, lengthDepth=110)),
      ("Point Cloud Data", dict(pointCloudMode=1, pointDensity=150)),
      ("Points Over Volume", dict(pointCloudMode=2, pointDensity=110)),
      ("Motion Trail Only", dict(motionOnly=True, trailFade=25)),
      ("Additive Echoes", dict(blendModeTF=1, opacityThreshold=35)),
      ("Long Exposure Max", dict(blendModeTF=2, framesBefore=60)),
      ("Snap Front Transition", dict(transitionCompletion=65,
                                     rotationX=0, rotationY=0))],
     r"""
vec4 tf_slice(vec2 q_uv, float q_t) {
    // q_t 0 = oldest, 1 = newest; interpolate history -> current with
    // a directional smear so slices read as different moments.
    vec2 q_smear = fx_uv(vec2(sin(rotationY), -sin(rotationX)) * 26.0)
                 * (1.0 - q_t);
    vec4 q_old = sd_hist(q_uv + q_smear);
    vec4 q_new = sd_src(q_uv);
    vec4 q_c = mix(q_old, q_new, clamp(q_t * 1.15, 0.0, 1.0));
    if (frostAmt > 0.5)
        q_c = mix(q_c, sd_blur8(q_uv, 4.0 + frostAmt * 0.3),
                  frostAmt * 0.01 * 0.7);
    return q_c;
}
float tf_opacity(vec4 q_c, vec2 q_uv) {
    vec3 q_s = fx_srgb(fx_straight(q_c).rgb);
    int q_of = int(floor(opacityFrom + 0.5));
    float q_v = fx_luma(q_s);
    if (q_of == 0) q_v = max(q_s.r, max(q_s.g, q_s.b));
    else if (q_of == 2) q_v = fx_rgb2hsv(q_s).y;
    else if (q_of == 3) q_v = q_c.a;
    float q_o = smoothstep(opacityThreshold * 0.01,
                           opacityThreshold * 0.01
                           + max(opacitySoftness * 0.01, 0.02), q_v);
    if (motionOnly > 0.5) {
        float q_m = length(fx_straight(sd_src(q_uv)).rgb
                         - fx_straight(sd_hist(q_uv)).rgb);
        q_o *= smoothstep(0.02, 0.22, q_m);
    }
    return clamp(q_o, 0.0, 1.0) * q_c.a;
}
vec4 sd_core(vec2 uv) {
    vec4 q_orig = sd_src(uv);
    vec2 q_uv = (uv - 0.5) / max(scaleTF * 0.01, 0.05) + 0.5;
    vec2 q_depth_dir = vec2(sin(rotationY), -sin(rotationX) * 0.8);
    float q_depth = lengthDepth * 0.01 * 0.30;
    int q_rm = int(floor(renderMode + 0.5));
    vec3 q_acc = vec3(0.0);
    float q_acc_a = 0.0;
    if (q_rm == 3) {
        // Cross-section: time varies across a tilted plane.
        float q_t = clamp(0.5 + dot(q_uv - 0.5,
                          normalize(q_depth_dir + vec2(0.001))) * 1.1,
                          0.0, 1.0);
        if (cutMode > 1.5) q_t = min(q_t, 0.5);
        if (cutMode > 0.5 && cutMode < 1.5) q_t = max(q_t, 0.5);
        vec4 q_c = tf_slice(q_uv, q_t);
        q_acc = fx_straight(q_c).rgb;
        q_acc_a = q_c.a;
        q_acc = mix(q_acc, trailTint.rgb, (1.0 - q_t) * trailFade * 0.01 * 0.4);
    } else {
        int q_slices = 14;
        float q_total_frames = max(framesBefore + framesAfter, 1.0)
                             * frameStep;
        for (int q_i = 0; q_i < 14; ++q_i) {
            float q_t = float(q_i) / 13.0;
            if (cutMode > 0.5 && cutMode < 1.5 && q_t > 0.55) continue;
            if (cutMode > 1.5 && q_t < 0.45) continue;
            if (q_rm == 2) {
                float q_card = fract(q_t * 9.0);
                if (q_card > 1.0 - sliceGap * 0.01 * 0.8) continue;
            }
            vec2 q_off = q_depth_dir * q_depth * (q_t - 0.5);
            if (abs(bendDeg) > 1.0) {
                float q_ang = (q_t - 0.5) * bendDeg * 0.0174533;
                q_off = vec2(sin(q_ang), (1.0 - cos(q_ang)) * 0.7)
                      * q_depth * 1.4;
            }
            vec2 q_suv = q_uv - q_off;
            vec4 q_c = tf_slice(q_suv, q_t);
            float q_o = tf_opacity(q_c, q_suv);
            if (q_rm == 0) q_o = max(q_o, step(0.94, q_t) * q_c.a);
            float q_fade = mix(1.0 - trailFade * 0.01, 1.0, q_t);
            vec3 q_col = fx_straight(q_c).rgb;
            q_col = mix(q_col, trailTint.rgb,
                        (1.0 - q_t) * trailFade * 0.01 * 0.45);
            if (iridescence > 0.5)
                q_col = sd_hue_rot(q_col, (q_t - 0.5) * iridescence * 0.01 * 2.4);
            if (glassAmt > 0.5) {
                float q_edge = sd_edge(q_suv);
                q_col += vec3(q_edge) * edgeGlow * 0.01 * glassAmt * 0.01;
                q_o = mix(q_o, clamp(q_o + q_edge * 0.7, 0.0, 1.0),
                          glassAmt * 0.01);
            }
            float q_w = q_o * q_fade / max(q_total_frames / 48.0, 0.4);
            int q_bm = int(floor(blendModeTF + 0.5));
            if (q_bm == 1) {
                q_acc += q_col * q_w * 0.55;
                q_acc_a = max(q_acc_a, q_w);
            } else if (q_bm == 2) {
                q_acc = max(q_acc, q_col * clamp(q_w * 2.2, 0.0, 1.0));
                q_acc_a = max(q_acc_a, q_w);
            } else if (q_bm == 3) {
                q_acc += q_col * q_w;
                q_acc_a += q_w;
            } else {
                float q_a = clamp(q_w * 1.35, 0.0, 0.92);
                q_acc = q_col * q_a + q_acc * (1.0 - q_a);
                q_acc_a = q_a + q_acc_a * (1.0 - q_a);
            }
        }
        if (blendModeTF > 2.5 && blendModeTF < 3.5)
            q_acc /= max(q_acc_a, 0.001);
        q_acc_a = clamp(q_acc_a, 0.0, 1.0);
    }
    vec3 q_bg = fx_straight(sd_blur8(uv, 36.0)).rgb * 0.16;
    vec3 q_res = mix(q_bg, q_acc, clamp(q_acc_a, 0.0, 1.0));
    float q_alpha = max(q_acc_a, q_orig.a * 0.85);
    if (pointCloudMode > 0.5) {
        vec2 q_grid = vec2(pointDensity,
                           pointDensity * aurea.region.w
                           / max(aurea.region.z, 1.0));
        vec2 q_cell = floor(uv * q_grid);
        vec2 q_cell_uv = (q_cell + 0.5) / q_grid;
        float q_t = clamp(0.5 + dot(q_cell_uv - 0.5, q_depth_dir), 0.0, 1.0);
        vec3 q_pcol = fx_straight(tf_slice(q_cell_uv, q_t)).rgb;
        float q_po = tf_opacity(tf_slice(q_cell_uv, q_t), q_cell_uv);
        vec2 q_local = (fract(uv * q_grid) - 0.5)
                     * aurea.region.z / max(pointDensity, 4.0);
        float q_dot = 1.0 - smoothstep(pointSize * 0.5,
                                       pointSize * 0.5 + 1.2, length(q_local));
        if (pointCloudMode < 1.5) {
            q_res = mix(q_bg, q_pcol, q_dot * q_po);
            q_alpha = max(q_dot * q_po, 0.85);
        } else {
            q_res = mix(q_res, q_pcol * 1.25, q_dot * q_po * 0.9);
        }
    }
    vec3 q_final = mix(q_res, fx_straight(q_orig).rgb,
                       clamp(transitionCompletion * 0.01, 0.0, 1.0));
    return fx_out(vec4(max(q_final, vec3(0.0)), q_alpha));
}
""", margin=192, uses=["history"])

# ================= Zaebects =================
make("zb-oscilloscope", "Oscilloscope", ZB, ZBD, "Zaebects Generate",
     "Renders the picture, a test signal or a path as a glowing phosphor "
     "CRT beam trace: signal gain/threshold, trace construction, beam "
     "width and flicker, phosphor fade, curvature and graticule. Audio "
     "input is approximated from image columns (no audio in shader).",
     [E("signalSource", "Signal Source",
        ["Picture", "Test Signal (Lissajous)", "Audio (Approx)",
         "Path (Rose)"], 0),
      F("pictureGain", "Picture Gain (%)", 120, 0, 400),
      F("pictureThreshold", "Picture Threshold (%)", 32, 0, 95),
      F("audioGain", "Audio Gain (%)", 100, 0, 400),
      F("pathGain", "Path Gain (%)", 100, 0, 400),
      F("signalResolution", "Signal Resolution", 180, 24, 640),
      F("stepsPerLoop", "Steps Per Loop", 220, 24, 720),
      F("beamDensity", "Beam Point Density (%)", 70, 0, 100),
      F("traceFrequency", "Trace Frequency (Hz)", 1.2, 0, 12),
      F("phosphorFade", "Phosphor Fade (%)", 62, 0, 98),
      F("beamWidth", "Beam Width (px)", 2.6, 0.4, 24),
      F("beamBrightness", "Beam Brightness (%)", 125, 0, 300),
      F("flickerAmt", "Intensity Flicker (%)", 22, 0, 100),
      F("curvatureGain", "Curvature Gain (%)", 28, 0, 100),
      B("transparentOutput", "Transparent Output", False),
      C("beamColor", "Beam Color", "#5DFF8A"),
      C("backgroundColor", "Background Color", "#04140A"),
      B("graticule", "Graticule", True),
      C("graticuleColor", "Graticule Color", "#1E5C38"),
      F("compositeOriginal", "Composite On Original (%)", 12, 0, 100)],
     [("Picture Trace", dict()),
      ("Lissajous Test", dict(signalSource=1, traceFrequency=2.5)),
      ("Audio Waveform", dict(signalSource=2, audioGain=160)),
      ("Rose Path", dict(signalSource=3, pathGain=130, beamColor="#FFD23D")),
      ("Amber Scope", dict(beamColor="#FFB03D", backgroundColor="#140B02",
                           graticuleColor="#5C3A12")),
      ("Blue Phosphor", dict(beamColor="#4DD8FF", backgroundColor="#020A18")),
      ("Thick Beam", dict(beamWidth=7, beamBrightness=160)),
      ("Fine Trace", dict(beamWidth=1.2, signalResolution=420,
                          pictureThreshold=18)),
      ("Long Phosphor", dict(phosphorFade=92, traceFrequency=0.6)),
      ("Flickery Old Tube", dict(flickerAmt=75, curvatureGain=60)),
      ("Transparent Beam", dict(transparentOutput=True, compositeOriginal=0)),
      ("Over Footage", dict(compositeOriginal=75, beamBrightness=150)),
      ("No Graticule", dict(graticule=False, curvatureGain=0))],
     r"""
float os_trace_dist(vec2 q_uv) {
    int q_ss = int(floor(signalSource + 0.5));
    vec2 q_c = (q_uv - 0.5) * vec2(aurea.region.z
                 / max(aurea.region.w, 1.0), 1.0);
    if (q_ss == 0) {
        // Picture: beam follows image contours + a scanning waveform,
        // sampled on the signal-resolution grid.
        vec2 q_grid = vec2(signalResolution,
                           signalResolution * aurea.region.w
                           / max(aurea.region.z, 1.0));
        vec2 q_quv = (floor(q_uv * q_grid) + 0.5) / q_grid;
        float q_edge = sd_edge(q_quv);
        float q_beam_edge = smoothstep(pictureThreshold * 0.01,
                                       pictureThreshold * 0.01 + 0.3,
                                       q_edge * pictureGain * 0.01);
        float q_col_luma = fx_luma(fx_srgb(fx_straight(
            sd_blur8(vec2(q_uv.x, 0.5), 30.0)).rgb));
        float q_wave_y = 0.5 + (q_col_luma - 0.5) * pictureGain * 0.008;
        float q_wave = exp(-pow(abs(q_uv.y - q_wave_y)
                                * aurea.region.w / max(beamWidth, 0.4), 2.0));
        return max(q_beam_edge, q_wave * 0.55);
    }
    if (q_ss == 2) {
        // Audio approx: column energy as a waveform with harmonics.
        float q_energy = fx_luma(fx_srgb(fx_straight(
            sd_blur8(vec2(q_uv.x, 0.5), 24.0)).rgb));
        float q_wave = sin(q_uv.x * 44.0 + aurea.time.x * traceFrequency * 6.28)
                     * 0.4 + sin(q_uv.x * 113.0
                     - aurea.time.x * traceFrequency * 4.1) * 0.22;
        float q_y = 0.5 + q_wave * q_energy * audioGain * 0.006;
        return exp(-pow(abs(q_uv.y - q_y) * aurea.region.w
                        / max(beamWidth, 0.4), 2.0));
    }
    // Parametric curves: min distance to sampled points.
    float q_best = 1e9;
    float q_phase = aurea.time.x * traceFrequency;
    int q_steps = int(clamp(stepsPerLoop, 24.0, 64.0));
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_steps) break;
        float q_t = float(q_i) / float(q_steps) * 6.2831853;
        vec2 q_p;
        if (q_ss == 1) {
            q_p = vec2(sin(q_t * 3.0 + q_phase), sin(q_t * 2.0)) * 0.36;
        } else {
            float q_r = cos(q_t * 4.0 + q_phase * 0.5) * 0.34
                      * pathGain * 0.01;
            q_p = vec2(cos(q_t), sin(q_t)) * q_r;
        }
        float q_d = length(q_c - q_p);
        q_best = min(q_best, q_d);
    }
    float q_density = 0.4 + beamDensity * 0.01;
    return exp(-pow(q_best * aurea.region.w
                    / max(beamWidth, 0.4) * 0.5, 2.0)) * q_density;
}
vec4 sd_core(vec2 uv) {
    vec2 q_c = uv - 0.5;
    vec2 q_uv = uv + q_c * dot(q_c, q_c) * curvatureGain * 0.01 * 0.7;
    float q_beam = os_trace_dist(q_uv);
    float q_frame = floor(aurea.time.x * 24.0);
    q_beam *= 1.0 + (fx_hash(vec2(q_frame, seed)) - 0.5)
            * flickerAmt * 0.01 * 0.6;
    vec3 q_col = beamColor.rgb * q_beam * beamBrightness * 0.01;
    q_col += beamColor.rgb * pow(q_beam, 3.0) * 0.9;
    // Phosphor persistence from the previous frame.
    vec4 q_hist = sd_hist(uv);
    q_col = max(q_col, fx_straight(q_hist).rgb * beamColor.rgb
                        * phosphorFade * 0.01 * 1.6);
    vec3 q_bg = backgroundColor.rgb;
    if (graticule > 0.5) {
        vec2 q_grid = abs(fract(q_uv * vec2(10.0, 8.0)) - 0.5);
        float q_line = smoothstep(0.485, 0.5, max(q_grid.x, q_grid.y));
        float q_axis = max(1.0 - smoothstep(0.0, 0.004, abs(q_uv.x - 0.5)),
                           1.0 - smoothstep(0.0, 0.005, abs(q_uv.y - 0.5)));
        q_bg += graticuleColor.rgb * (q_line * 0.5 + q_axis * 0.8);
    }
    vec4 q_orig = sd_src(uv);
    vec3 q_res = q_bg + q_col;
    q_res = mix(q_res, q_res + fx_straight(q_orig).rgb * 0.85,
                compositeOriginal * 0.01);
    float q_alpha = transparentOutput > 0.5
        ? clamp(q_beam + compositeOriginal * 0.01 * q_orig.a, 0.0, 1.0)
        : 1.0;
    if (transparentOutput > 0.5)
        q_res = mix(fx_straight(q_orig).rgb, q_col + q_bg * 0.2,
                    clamp(q_beam * 1.4 + compositeOriginal * 0.01, 0.0, 1.0));
    return fx_out(vec4(max(q_res, vec3(0.0)), q_alpha));
}
""", margin=64, uses=["history"])

make("zb-fryer", "Fryer", ZB, ZBD, "Zaebects Stylize",
     "Fries the image by reprocessing it through stacked iterations: "
     "each pass crushes contrast, oversaturates, sharpens, posterizes "
     "and shifts channels, so glitch damage builds from subtle texture "
     "to complete deep-fried digital destruction.",
     [F("iterations", "Iterations", 7, 1, 16),
      F("intensity", "Intensity (%)", 62, 0, 100),
      E("processMode", "Process Mode",
        ["All Damage", "Contrast Crush", "JPEG Blocks", "Noise Fry",
         "Chroma Fry"], 0),
      F("saturationFry", "Saturation Per Pass (%)", 118, 50, 220),
      F("contrastFry", "Contrast Per Pass (%)", 112, 50, 220),
      F("sharpenFry", "Sharpen Per Pass (%)", 42, 0, 150),
      F("noiseFry", "Noise Per Pass (%)", 20, 0, 100),
      F("blockCrush", "Block Crush (px)", 6, 0, 32),
      F("hueDrift", "Hue Drift Per Pass (deg)", 4, -60, 60),
      F("channelShift", "Channel Shift (px)", 2.5, 0, 30),
      F("posterizeFry", "Posterize Levels", 0, 0, 24),
      F("glowFry", "Glow Buildup (%)", 24, 0, 100),
      F("feedbackZoom", "Feedback Zoom (%)", 101.5, 92, 112),
      A("feedbackRotate", "Feedback Rotate", 0.6),
      F("mixFry", "Mix (%)", 100, 0, 100)],
     [("Lightly Fried", dict(iterations=3, intensity=35)),
      ("Deep Fried Meme", dict(iterations=10, intensity=90,
                               saturationFry=145, contrastFry=130)),
      ("Nuclear", dict(iterations=16, intensity=100, noiseFry=55,
                       channelShift=9)),
      ("JPEG Ashes", dict(processMode=2, blockCrush=14, iterations=9)),
      ("Contrast Only", dict(processMode=1, saturationFry=100,
                             noiseFry=0)),
      ("Chroma Melt", dict(processMode=4, channelShift=14, hueDrift=14)),
      ("Noise Fry", dict(processMode=3, noiseFry=80, iterations=8)),
      ("Poster Crunch", dict(posterizeFry=5, iterations=8, intensity=75)),
      ("Feedback Spiral", dict(feedbackZoom=104, feedbackRotate=3.5,
                               iterations=12)),
      ("Glow Fry", dict(glowFry=85, iterations=9, contrastFry=120)),
      ("Hue Rotisserie", dict(hueDrift=22, iterations=10)),
      ("Subtle Texture", dict(iterations=4, intensity=22, noiseFry=10)),
      ("Half Raw", dict(mixFry=50, iterations=8))],
     r"""
vec4 sd_core(vec2 uv) {
    vec4 q_orig = sd_src(uv);
    vec3 q_acc = fx_straight(q_orig).rgb;
    vec3 q_soft = fx_straight(sd_blur8(uv, 4.0)).rgb;
    int q_mode = int(floor(processMode + 0.5));
    int q_iters = int(clamp(iterations, 1.0, 16.0));
    float q_k = intensity * 0.01;
    for (int q_i = 0; q_i < 16; ++q_i) {
        if (q_i >= q_iters) break;
        float q_t = float(q_i);
        vec2 q_fuv = (uv - 0.5) * pow(feedbackZoom * 0.01, q_t) + 0.5;
        q_fuv = 0.5 + fx_rot(q_fuv - 0.5, feedbackRotate * q_t);
        vec3 q_sample = fx_straight(sd_src(q_fuv)).rgb;
        if (channelShift > 0.1 && (q_mode == 0 || q_mode == 4)) {
            vec2 q_off = fx_uv(vec2(channelShift * (0.4 + q_t * 0.22), 0.0));
            q_sample.r = fx_straight(sd_src(q_fuv + q_off)).r;
            q_sample.b = fx_straight(sd_src(q_fuv - q_off)).b;
        }
        if (blockCrush > 0.5 && (q_mode == 0 || q_mode == 2)) {
            vec2 q_block_uv = fx_uv((floor(fx_px(q_fuv) / blockCrush)
                                     + 0.5) * blockCrush);
            vec3 q_block = fx_straight(sd_blur8(q_block_uv, blockCrush)).rgb;
            q_sample = mix(q_sample, q_block, 0.45 * q_k);
        }
        q_acc = mix(q_acc, q_sample, 0.38 * q_k + 0.08);
        if (q_mode == 0 || q_mode == 1 || q_mode == 4)
            q_acc = sd_sat(q_acc, mix(1.0, saturationFry * 0.01, q_k));
        if (q_mode == 0 || q_mode == 1)
            q_acc = (q_acc - vec3(0.18))
                  * mix(1.0, contrastFry * 0.01, q_k) + vec3(0.18);
        if (sharpenFry > 0.5)
            q_acc += (q_acc - q_soft) * sharpenFry * 0.01 * q_k * 0.55;
        if (posterizeFry > 0.5) {
            vec3 q_s = fx_srgb(max(q_acc, vec3(0.0)));
            q_s = floor(q_s * posterizeFry + 0.5) / posterizeFry;
            q_acc = fx_lin(q_s);
        }
        if (abs(hueDrift) > 0.1 && (q_mode == 0 || q_mode == 4))
            q_acc = sd_hue_rot(q_acc, hueDrift * 0.0174533 * q_k);
        if (noiseFry > 0.5 && (q_mode == 0 || q_mode == 3)) {
            float q_n = fx_hash(floor(fx_px(uv) / 2.0)
                                + vec2(q_t * 31.0, seed));
            q_acc += vec3(q_n - 0.5) * noiseFry * 0.01 * q_k * 0.4;
        }
        q_acc = clamp(q_acc, vec3(-0.2), vec3(2.4));
    }
    if (glowFry > 0.5) {
        vec3 q_glow = fx_bright(sd_blur8(uv, 26.0), 0.4, 0.4).rgb;
        q_acc += q_glow * glowFry * 0.01 * 0.9;
    }
    vec3 q_res = mix(fx_straight(q_orig).rgb, max(q_acc, vec3(0.0)),
                     clamp(mixFry * 0.01, 0.0, 1.0));
    return fx_out(vec4(q_res, q_orig.a));
}
""", margin=96)

make("zb-vectory", "Vectory", ZB, ZBD, "Zaebects Generate",
     "Turns the image into moving networks of lines: thousands of "
     "particles steered by pixel brightness draw raw points, static "
     "vectorized trails or animated fading trails, with gravity points, "
     "spawn/lifetime controls and a brightness cutoff. Streamline "
     "integration approximates the particle system in one pass.",
     [E("renderMode", "Render Mode",
        ["Particles", "Static Trails", "Animated Trails"], 1),
      F("particleDensity", "Particle Count (density)", 140, 16, 420),
      F("spawnRate", "Spawn Rate (%)", 65, 0, 100),
      F("lifetime", "Lifetime (trail length px)", 90, 4, 420),
      F("particleSize", "Particle Size (px)", 2.4, 0.4, 16),
      F("sizeVariation", "Size Variation (%)", 45, 0, 100),
      A("directionalBias", "Directional Bias", 18),
      F("fluctuation", "Fluctuation (%)", 38, 0, 100),
      F("brightnessCutoff", "Brightness Cutoff (%)", 24, 0, 95),
      P("gravityPoint", "Gravity Point", [0.5, 0.5]),
      F("gravityStrength", "Gravity Strength (%)", 0, -100, 100),
      F("lineWidthVec", "Line Width (px)", 1.8, 0.3, 12),
      E("colorMode", "Colour Mode",
        ["Source Colour", "Mono Ink", "Gradient"], 0),
      C("inkColor", "Ink Color", "#E8F2FF"),
      C("gradientColor", "Gradient End Color", "#FF5DA2"),
      E("backgroundMode", "Background",
        ["Dark Source", "Black", "Original", "Transparent"], 0),
      F("flowSpeed", "Flow Speed", 1.0, 0, 6)],
     [("Static Vector Sketch", dict()),
      ("Particle Swarm", dict(renderMode=0, particleDensity=260,
                              particleSize=3.2)),
      ("Animated Flow", dict(renderMode=2, flowSpeed=2.2, lifetime=150)),
      ("Gravity Well", dict(gravityStrength=85, directionalBias=0)),
      ("Repulsor", dict(gravityStrength=-80)),
      ("Mono Ink Lines", dict(colorMode=1, backgroundMode=1,
                              lineWidthVec=2.6)),
      ("Gradient Trails", dict(colorMode=2, lifetime=190)),
      ("Dense Network", dict(particleDensity=360, lineWidthVec=1.1,
                             brightnessCutoff=10)),
      ("Sparse Calligraphy", dict(particleDensity=55, lineWidthVec=3.6,
                                  lifetime=240, fluctuation=15)),
      ("Turbulent", dict(fluctuation=95, directionalBias=70)),
      ("Bright Only", dict(brightnessCutoff=62, spawnRate=90)),
      ("Over Original", dict(backgroundMode=2, lineWidthVec=2.2)),
      ("Transparent Lines", dict(backgroundMode=3, colorMode=1))],
     r"""
vec2 vc_flow(vec2 q_uv) {
    vec2 q_d = fx_uv(vec2(3.0));
    float q_l0 = fx_luma(fx_straight(sd_src(q_uv)).rgb);
    vec2 q_g = vec2(fx_luma(fx_straight(sd_src(q_uv + vec2(q_d.x, 0.0))).rgb) - q_l0,
                    fx_luma(fx_straight(sd_src(q_uv + vec2(0.0, q_d.y))).rgb) - q_l0);
    vec2 q_dir = vec2(-q_g.y, q_g.x);
    float q_len = length(q_dir);
    q_dir = q_len > 0.001 ? q_dir / q_len
                          : vec2(cos(directionalBias), sin(directionalBias));
    vec2 q_bias = vec2(cos(directionalBias), sin(directionalBias));
    q_dir = normalize(mix(q_dir, q_bias, 0.34));
    float q_noise_ang = (fx_noise(fx_px(q_uv) / 70.0
                                  + vec2(seed, aurea.time.x * flowSpeed * 0.14))
                         - 0.5) * fluctuation * 0.01 * 2.6;
    q_dir = fx_rot(q_dir, q_noise_ang);
    if (abs(gravityStrength) > 0.5) {
        vec2 q_to = gravityPoint - q_uv;
        q_dir = normalize(q_dir + normalize(q_to + vec2(0.0001))
                          * gravityStrength * 0.01 * 1.3
                          / (0.25 + length(q_to) * 2.2));
    }
    return q_dir;
}
vec4 sd_core(vec2 uv) {
    vec4 q_orig = sd_src(uv);
    int q_rm = int(floor(renderMode + 0.5));
    vec3 q_line_col = vec3(0.0);
    float q_line = 0.0;
    if (q_rm == 0) {
        // Particles: jittered grid points advected along the flow.
        vec2 q_grid = vec2(particleDensity,
                           particleDensity * aurea.region.w
                           / max(aurea.region.z, 1.0));
        for (int q_y = -1; q_y <= 1; ++q_y) {
            for (int q_x = -1; q_x <= 1; ++q_x) {
                vec2 q_cell = floor(uv * q_grid) + vec2(float(q_x), float(q_y));
                vec2 q_seed_uv = (q_cell + fx_hash2(q_cell + seed)) / q_grid;
                float q_bright = fx_luma(fx_srgb(fx_straight(
                    sd_src(q_seed_uv)).rgb));
                if (q_bright < brightnessCutoff * 0.01) continue;
                if (fx_hash(q_cell * 1.7 + seed) > spawnRate * 0.01) continue;
                vec2 q_pos = q_seed_uv;
                float q_phase = fract(aurea.time.x * flowSpeed * 0.22
                                      + fx_hash(q_cell + seed * 3.0));
                for (int q_i = 0; q_i < 10; ++q_i) {
                    q_pos += fx_uv(vc_flow(q_pos)
                                   * lifetime * 0.1 * q_phase);
                }
                float q_size = particleSize * (1.0 + (fx_hash(q_cell * 2.3)
                               - 0.5) * sizeVariation * 0.01 * 1.6);
                float q_d = length(fx_px(uv - q_pos));
                float q_dot = 1.0 - smoothstep(q_size * 0.5,
                                               q_size * 0.5 + 1.4, q_d);
                q_line = max(q_line, q_dot);
                q_line_col = fx_straight(sd_src(q_seed_uv)).rgb;
            }
        }
    } else {
        // Line integral convolution along brightness-steered streamlines.
        vec2 q_pos = uv;
        vec3 q_acc = vec3(0.0);
        float q_wsum = 0.0;
        float q_step_px = max(lifetime / 22.0, 1.5);
        for (int q_i = 0; q_i < 22; ++q_i) {
            float q_sign = q_i < 11 ? 1.0 : -1.0;
            if (q_i == 11) q_pos = uv;
            q_pos += fx_uv(vc_flow(q_pos) * q_step_px * q_sign);
            vec4 q_s = sd_src(q_pos);
            float q_bright = fx_luma(fx_srgb(fx_straight(q_s).rgb));
            float q_gate = smoothstep(brightnessCutoff * 0.01 - 0.08,
                                      brightnessCutoff * 0.01 + 0.14,
                                      q_bright);
            float q_w = q_gate * (1.0 - abs(float(q_i) - 11.0) / 13.0);
            q_acc += fx_straight(q_s).rgb * q_w;
            q_wsum += q_w;
        }
        vec3 q_lic = q_acc / max(q_wsum, 0.001);
        float q_bright_here = fx_luma(fx_srgb(fx_straight(q_orig).rgb));
        float q_gate_here = smoothstep(brightnessCutoff * 0.01 - 0.05,
                                       brightnessCutoff * 0.01 + 0.2,
                                       q_bright_here);
        float q_streak = clamp(length(q_lic - fx_straight(q_orig).rgb)
                               * 3.2, 0.0, 1.0);
        q_line = clamp(q_gate_here * (0.35 + q_streak)
                       * clamp(lineWidthVec / 1.8, 0.25, 2.2), 0.0, 1.0);
        q_line_col = q_lic * 1.35;
        if (q_rm == 2) {
            vec4 q_hist = sd_hist(uv);
            q_line_col = max(q_line_col,
                             fx_straight(q_hist).rgb * 0.45);
            q_line = max(q_line, q_hist.a * 0.6);
        }
    }
    int q_cm = int(floor(colorMode + 0.5));
    if (q_cm == 1) q_line_col = inkColor.rgb;
    else if (q_cm == 2)
        q_line_col = mix(inkColor.rgb, gradientColor.rgb,
                         clamp(fx_luma(fx_srgb(q_line_col)), 0.0, 1.0));
    int q_bg = int(floor(backgroundMode + 0.5));
    vec3 q_bg_col = fx_straight(sd_blur8(uv, 30.0)).rgb * 0.14;
    float q_bg_a = 1.0;
    if (q_bg == 1) q_bg_col = vec3(0.008);
    else if (q_bg == 2) q_bg_col = fx_straight(q_orig).rgb;
    else if (q_bg == 3) { q_bg_col = vec3(0.0); q_bg_a = 0.0; }
    vec3 q_res = mix(q_bg_col, q_line_col, clamp(q_line, 0.0, 1.0));
    float q_alpha = max(q_bg_a, q_line);
    return fx_out(vec4(q_res, clamp(q_alpha, 0.0, 1.0)));
}
""", margin=128, uses=["history"])

make("zb-slitscan", "Slitscan", ZB, ZBD, "Zaebects Time",
     "Classic slit-scan: thin slices of the frame show different "
     "moments, stretching time into streaked, warped imagery along a "
     "scan direction, with linear/centre/wave/radial/ring/luma time "
     "profiles, time bands and RGB time split. Slices interpolate "
     "between current and history frames.",
     [E("scanDirection", "Scan Direction",
        ["Left To Right", "Top To Bottom", "Right To Left",
         "Bottom To Top", "Custom Angle"], 0),
      A("scanAngle", "Custom Scan Angle", 32),
      F("delayAmt", "Delay / Time Depth (%)", 72, 0, 200),
      E("profile", "Time Profile",
        ["Linear Scan", "Out From Centre", "Wave / Folds",
         "Radial Scan", "Time Rings", "Luma Map"], 0),
      F("slitPosition", "Slit Position (%)", 50, 0, 100),
      F("slitWidth", "Slit Width (%)", 6, 0, 60),
      F("timeBands", "Time Bands", 0, 0, 48),
      F("waveCount", "Wave Count", 3, 0.5, 16),
      F("wavePhase", "Wave Phase (deg)", 0, -360, 360),
      F("scanSpeed", "Scan Speed", 0.35, -4, 4),
      F("maskSoftness", "Mask Softness (%)", 35, 0, 100),
      F("rgbTimeSplit", "RGB Time Split (%)", 18, 0, 100),
      B("invertScan", "Invert Scan", False),
      F("streakLength", "Streak Length (px)", 120, 0, 600),
      F("mixScan", "Mix (%)", 100, 0, 100)],
     [("Classic Sweep", dict()),
      ("Vertical Streaks", dict(scanDirection=1, delayAmt=95)),
      ("Centre Out", dict(profile=1, slitWidth=14)),
      ("Wave Folds", dict(profile=2, waveCount=4, delayAmt=110)),
      ("Radial Time", dict(profile=3, delayAmt=90)),
      ("Time Rings", dict(profile=4, waveCount=7)),
      ("Luma Time Map", dict(profile=5, delayAmt=120)),
      ("Banded Slices", dict(timeBands=14, maskSoftness=4)),
      ("RGB Time Split", dict(rgbTimeSplit=85, delayAmt=80)),
      ("Diagonal Scan", dict(scanDirection=4, scanAngle=48)),
      ("Frozen Slit", dict(slitWidth=22, slitPosition=38, delayAmt=130)),
      ("Reverse Time", dict(invertScan=True, scanSpeed=-0.8)),
      ("Long Streaks", dict(streakLength=340, delayAmt=140))],
     r"""
float ss_time_t(vec2 q_uv, vec2 q_dir) {
    float q_along = dot(q_uv - 0.5, q_dir) + 0.5;
    int q_p = int(floor(profile + 0.5));
    float q_t;
    if (q_p == 1) q_t = abs(q_along - slitPosition * 0.01) * 2.0;
    else if (q_p == 2)
        q_t = 0.5 + 0.5 * sin((q_along * waveCount
              + wavePhase / 360.0 + aurea.time.x * scanSpeed) * 6.2831853);
    else if (q_p == 3) q_t = length(q_uv - vec2(0.5)) * 1.5;
    else if (q_p == 4)
        q_t = fract(length(q_uv - vec2(0.5)) * waveCount * 1.6
                    - aurea.time.x * scanSpeed);
    else if (q_p == 5)
        q_t = fx_luma(fx_srgb(fx_straight(sd_blur8(q_uv, 12.0)).rgb));
    else q_t = q_along + aurea.time.x * scanSpeed * 0.12;
    if (timeBands > 0.5) q_t = floor(q_t * timeBands + 0.5) / timeBands;
    if (invertScan > 0.5) q_t = 1.0 - q_t;
    return clamp(q_t, 0.0, 1.0);
}
vec3 ss_sample(vec2 q_uv, vec2 q_dir, float q_t) {
    // Echo taps between history and current along the scan direction.
    vec3 q_acc = vec3(0.0);
    float q_wsum = 0.0;
    for (int q_i = 0; q_i < 8; ++q_i) {
        float q_f = float(q_i) / 7.0;
        float q_mix_t = clamp(q_t + (q_f - 0.5) * 0.34, 0.0, 1.0);
        vec2 q_off = fx_uv(q_dir * streakLength * delayAmt * 0.01
                           * (q_mix_t - 0.5) * 0.6);
        vec3 q_old = fx_straight(sd_hist(q_uv + q_off)).rgb;
        vec3 q_new = fx_straight(sd_src(q_uv + q_off * 0.35)).rgb;
        float q_w = exp(-pow((q_f - q_t) * 3.4, 2.0));
        q_acc += mix(q_old, q_new, q_mix_t) * q_w;
        q_wsum += q_w;
    }
    return q_acc / max(q_wsum, 0.001);
}
vec4 sd_core(vec2 uv) {
    vec2 q_dir;
    int q_sd = int(floor(scanDirection + 0.5));
    if (q_sd == 0) q_dir = vec2(1.0, 0.0);
    else if (q_sd == 1) q_dir = vec2(0.0, 1.0);
    else if (q_sd == 2) q_dir = vec2(-1.0, 0.0);
    else if (q_sd == 3) q_dir = vec2(0.0, -1.0);
    else q_dir = vec2(cos(scanAngle), sin(scanAngle));
    float q_t = ss_time_t(uv, q_dir) * clamp(delayAmt * 0.01, 0.0, 1.6);
    q_t = clamp(q_t, 0.0, 1.0);
    vec3 q_col;
    if (rgbTimeSplit > 0.5) {
        float q_split = rgbTimeSplit * 0.01 * 0.4;
        q_col.r = ss_sample(uv, q_dir, clamp(q_t + q_split, 0.0, 1.0)).r;
        q_col.g = ss_sample(uv, q_dir, q_t).g;
        q_col.b = ss_sample(uv, q_dir, clamp(q_t - q_split, 0.0, 1.0)).b;
    } else {
        q_col = ss_sample(uv, q_dir, q_t);
    }
    // The slit itself stays sharp/current.
    float q_along = dot(uv - 0.5, q_dir) + 0.5;
    float q_slit = 1.0 - smoothstep(slitWidth * 0.005,
                                    slitWidth * 0.005
                                    + maskSoftness * 0.01 * 0.22,
                                    abs(q_along - slitPosition * 0.01));
    vec4 q_orig = sd_src(uv);
    q_col = mix(q_col, fx_straight(q_orig).rgb, q_slit * 0.92);
    vec3 q_res = mix(fx_straight(q_orig).rgb, q_col,
                     clamp(mixScan * 0.01, 0.0, 1.0));
    return fx_out(vec4(max(q_res, vec3(0.0)), q_orig.a));
}
""", margin=192, uses=["history"])

make("zb-lorenz-system", "Lorenz System", ZB, ZBD, "Zaebects Generate",
     "Strange attractors as glowing paths: Lorenz, Rossler, Thomas and "
     "Aizawa systems integrated live in the shader, projected with "
     "rotation, trail fade, colour-by-depth and composite over the "
     "layer, like the script that turns attractors into paths.",
     [E("attractor", "Attractor",
        ["Lorenz", "Rossler", "Thomas", "Aizawa"], 0),
      F("sigma", "Sigma", 10, 0.5, 30),
      F("rho", "Rho", 28, 1, 60),
      F("beta", "Beta", 2.667, 0.2, 8),
      F("trailSteps", "Trail Steps", 56, 8, 64),
      F("stepSize", "Step Size", 0.008, 0.001, 0.05),
      F("drawSpeed", "Draw Speed", 1.0, 0, 6),
      F("lineWidthLor", "Line Width (px)", 2.4, 0.4, 20),
      E("colorMode", "Colour Mode",
        ["Gradient By Depth", "Mono", "Speed"], 0),
      C("colorA", "Colour A", "#4DD8FF"),
      C("colorB", "Colour B", "#FF5DA2"),
      A("rotationX", "Rotation X", -18),
      A("rotationY", "Rotation Y", 24),
      F("scaleLor", "Scale (%)", 100, 20, 260),
      P("centerLor", "Centre", [0.5, 0.5]),
      F("glowLor", "Glow (%)", 65, 0, 200),
      F("trajectories", "Trajectories", 2, 1, 3),
      E("backgroundMode", "Background",
        ["Black", "Dark Source", "Original", "Transparent"], 1),
      F("compositeOriginal", "Composite On Original (%)", 35, 0, 100)],
     [("Classic Butterfly", dict()),
      ("Rossler Band", dict(attractor=1, colorA="#FFD23D",
                            colorB="#FF5D3D")),
      ("Thomas Lattice", dict(attractor=2, stepSize=0.03, scaleLor=130)),
      ("Aizawa Sphere", dict(attractor=3, stepSize=0.012)),
      ("High Rho Chaos", dict(rho=44, sigma=13)),
      ("Near Fixed Point", dict(rho=24.5, drawSpeed=0.5)),
      ("Mono Neon", dict(colorMode=1, colorA="#5DFF8A",
                         backgroundMode=0)),
      ("Speed Colours", dict(colorMode=2)),
      ("Thick Ribbon", dict(lineWidthLor=7, glowLor=110)),
      ("Fine Filament", dict(lineWidthLor=1.1, trailSteps=64)),
      ("Triple Trajectory", dict(trajectories=3)),
      ("Top View", dict(rotationX=-78, rotationY=0)),
      ("Over Footage", dict(backgroundMode=2, compositeOriginal=80))],
     r"""
vec3 lz_deriv(vec3 q_p) {
    int q_a = int(floor(attractor + 0.5));
    if (q_a == 1) {
        return vec3(-q_p.y - q_p.z, q_p.x + 0.2 * q_p.y,
                    0.2 + q_p.z * (q_p.x - 5.7));
    }
    if (q_a == 2) {
        float q_b = 0.208186;
        return vec3(sin(q_p.y) - q_b * q_p.x,
                    sin(q_p.z) - q_b * q_p.y,
                    sin(q_p.x) - q_b * q_p.z) * 2.2;
    }
    if (q_a == 3) {
        float q_a1 = 0.95; float q_b1 = 0.7; float q_c1 = 0.6;
        float q_d1 = 3.5; float q_e1 = 0.25; float q_f1 = 0.1;
        float q_r2 = q_p.x * q_p.x + q_p.y * q_p.y;
        return vec3((q_p.z - q_b1) * q_p.x - q_d1 * q_p.y,
                    q_d1 * q_p.x + (q_p.z - q_b1) * q_p.y,
                    q_c1 + q_a1 * q_p.z - q_p.z * q_p.z * q_p.z / 3.0
                    - q_r2 * (1.0 + q_e1 * q_p.z)
                    + q_f1 * q_p.z * q_p.x * q_p.x * q_p.x) * 3.0;
    }
    return vec3(sigma * (q_p.y - q_p.x),
                q_p.x * (rho - q_p.z) - q_p.y,
                q_p.x * q_p.y - beta * q_p.z);
}
vec2 lz_project(vec3 q_p, out float q_depth) {
    int q_a = int(floor(attractor + 0.5));
    vec3 q_n = q_p;
    if (q_a == 0) q_n = vec3(q_p.x / 22.0, (q_p.z - 26.0) / 30.0, q_p.y / 26.0);
    else if (q_a == 1) q_n = vec3(q_p.x / 13.0, q_p.y / 13.0, (q_p.z - 6.0) / 14.0);
    else if (q_a == 2) q_n = q_p / 4.6;
    else q_n = q_p / 1.5;
    float q_cy = cos(rotationY); float q_sy = sin(rotationY);
    q_n = vec3(q_cy * q_n.x + q_sy * q_n.z, q_n.y,
               -q_sy * q_n.x + q_cy * q_n.z);
    float q_cx = cos(rotationX); float q_sx = sin(rotationX);
    q_n = vec3(q_n.x, q_cx * q_n.y - q_sx * q_n.z,
               q_sx * q_n.y + q_cx * q_n.z);
    q_depth = clamp(q_n.z * 0.5 + 0.5, 0.0, 1.0);
    vec2 q_xy = vec2(q_n.x, -q_n.y) * scaleLor * 0.01 * 0.42;
    q_xy.x *= aurea.region.w / max(aurea.region.z, 1.0);
    return centerLor + q_xy;
}
vec4 sd_core(vec2 uv) {
    vec4 q_orig = sd_src(uv);
    vec3 q_glow_acc = vec3(0.0);
    float q_beam = 0.0;
    int q_traj = int(clamp(trajectories, 1.0, 3.0));
    int q_steps = int(clamp(trailSteps, 8.0, 64.0));
    for (int q_tr = 0; q_tr < 3; ++q_tr) {
        if (q_tr >= q_traj) break;
        vec3 q_p = vec3(0.8 + float(q_tr) * 0.37, 0.6, 0.9)
                 + vec3(fx_hash(vec2(seed, float(q_tr))) * 0.2);
        if (attractor > 0.5 && attractor < 1.5) q_p = vec3(1.0, 1.0, 0.0);
        if (attractor > 2.5) q_p = vec3(0.1, 0.0, 0.0);
        float q_warm = aurea.time.x * drawSpeed;
        int q_warm_steps = int(mod(q_warm * 42.0, 130.0)) + 130;
        for (int q_i = 0; q_i < 264; ++q_i) {
            if (q_i >= q_warm_steps) break;
            vec3 q_k1 = lz_deriv(q_p);
            vec3 q_k2 = lz_deriv(q_p + q_k1 * stepSize * 0.5);
            q_p += q_k2 * stepSize;
            q_p = clamp(q_p, vec3(-60.0), vec3(60.0));
        }
        for (int q_i = 0; q_i < 64; ++q_i) {
            if (q_i >= q_steps) break;
            vec3 q_k1 = lz_deriv(q_p);
            vec3 q_k2 = lz_deriv(q_p + q_k1 * stepSize * 0.5);
            q_p += q_k2 * stepSize * 2.2;
            q_p = clamp(q_p, vec3(-60.0), vec3(60.0));
            float q_depth = 0.5;
            vec2 q_proj = lz_project(q_p, q_depth);
            float q_d = length(fx_px(uv - q_proj));
            float q_fade = float(q_i) / float(q_steps);
            float q_core = exp(-pow(q_d / max(lineWidthLor, 0.4), 2.0));
            float q_halo = exp(-pow(q_d / max(lineWidthLor * 4.5, 1.0), 2.0));
            vec3 q_col;
            int q_cm = int(floor(colorMode + 0.5));
            if (q_cm == 1) q_col = colorA.rgb;
            else if (q_cm == 2)
                q_col = mix(colorA.rgb, colorB.rgb,
                            clamp(length(q_k1) / 42.0, 0.0, 1.0));
            else q_col = mix(colorA.rgb, colorB.rgb, q_depth);
            float q_w = (0.25 + q_fade * 0.95) / float(q_traj);
            q_glow_acc += q_col * (q_core * 1.5
                                   + q_halo * glowLor * 0.01 * 0.55) * q_w;
            q_beam = max(q_beam, q_core * q_w);
        }
    }
    int q_bg = int(floor(backgroundMode + 0.5));
    vec3 q_bg_col = vec3(0.006);
    float q_bg_a = 1.0;
    if (q_bg == 1) q_bg_col = fx_straight(sd_blur8(uv, 34.0)).rgb * 0.16;
    else if (q_bg == 2) q_bg_col = fx_straight(q_orig).rgb;
    else if (q_bg == 3) { q_bg_col = vec3(0.0); q_bg_a = 0.0; }
    vec3 q_res = q_bg_col + q_glow_acc;
    q_res = mix(q_res, q_res + fx_straight(q_orig).rgb * 0.8,
                compositeOriginal * 0.01 * step(0.5, float(q_bg)));
    float q_alpha = max(q_bg_a, clamp(q_beam * 1.6, 0.0, 1.0));
    return fx_out(vec4(max(q_res, vec3(0.0)), q_alpha));
}
""", margin=96)


def write_plugins():
    targets = ["fxa", "fxb"]
    for p in PLUGINS:
        validate_local(p)
        folder = OUT / p["slug"]
        manifest_path = folder / "plugin.json"
        if manifest_path.exists():
            existing = json.loads(manifest_path.read_text(encoding="utf-8"))
            want = f"community.{p['vendor_slug']}.{p['slug']}"
            assert existing.get("id") == want, (
                p["slug"], "collision with existing", existing.get("id"))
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
            text = (f"// {p['name']} - {shader}\n"
                    f"// Generated by tools/batches/small_missing_d.py; "
                    f"edit that generator, not this file.\n"
                    + SHARED.rstrip() + "\n" + OWN_COMMON.rstrip() + "\n"
                    + body.strip() + "\n" + OWN_FINISH.strip() + "\n")
            (folder / shader).write_text(text, encoding="utf-8")
        manifest = {
            "aureaPlugin": 3.1,
            "id": f"community.{p['vendor_slug']}.{p['slug']}",
            "version": "1.0.0",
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
        manifest_path.write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8")
        print(f"{p['slug']}: {len(p['params'])} params, "
              f"{len(p['presets'])} presets, margin {p['margin']}")


if __name__ == "__main__":
    write_plugins()
    print(f"total {len(PLUGINS)} plugins -> {OUT}")
