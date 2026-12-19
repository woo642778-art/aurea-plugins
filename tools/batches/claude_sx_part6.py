#!/usr/bin/env python3
"""Rebuild 10 Sapphire transition plugins (part 6): DissolveBlur/Distort/
Glow/Speckle + WipeLine/Blobs/Checker/Circle/Pixelate/Stripes.

Original control names/order/defaults researched from Boris FX Sapphire
AE documentation (see docs/research/claude_sx_part6.md); all maths own.
Percent defaults to 50 so the mid-transition look is visible immediately.
When Background is not connected a visibly different B clip is synthesised
from the source (flip/zoom/hue) so the transition is demonstrable.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from claude_sx_common import (F, I, B, E, C, P, A, L, BLEND_OPTS, SRC,
                              QUALITY_OPTS, EDGE_OPTS, finishing, write_plugin)

FIN_COMMENT = ("// sx_finish applies the finishing section: finBrightness finContrast "
               "finSaturation finHue finGamma finTemp finTint finFade finGrain "
               "finGrainSize finVignette finVigSoft finBlend finOpacity\n")

# ---- shared transition GLSL (own maths) -----------------------------------
TR = r"""
float tr_aspect() { return aurea.region.z / max(aurea.region.w, 1.0); }
vec2 tr_coord(vec2 q_uv) { return vec2((q_uv.x - 0.5) * tr_aspect(), q_uv.y - 0.5); }
float tr_t() {
    float q_p = percent / 100.0;
    if (autoTrans > 0.5) q_p = clamp((aurea.time.x - autoStart) / max(autoDur, 0.01), 0.0, 1.0);
    if (transDir > 0.5) q_p = 1.0 - q_p;
    float q_e = q_p * q_p * (3.0 - 2.0 * q_p);
    float q_w = clamp(mix(slowIn, slowOut, q_p), 0.0, 1.0);
    return clamp(mix(q_p, q_e, q_w), 0.0, 1.0);
}
float tr_env(float q_t) { return sin(AUREA_PI * clamp(q_t, 0.0, 1.0)); }
vec4 tr_adjust(vec4 q_c, float q_bright, float q_sat) {
    q_c.rgb = sx_sat(max(q_c.rgb, vec3(0.0)) * q_bright, q_sat);
    return q_c;
}
vec4 tr_fg(vec2 q_uv) {
    vec4 q_c = fx_src(sx_edge_uv(q_uv, edgeMode));
    vec4 q_s = opacityMode > 1.5 ? q_c : fx_straight(q_c);
    return tr_adjust(q_s, fgBrightness, fgSaturation);
}
vec4 tr_synth(vec2 q_uv) {
    vec2 q_u = q_uv;
    if (synthFlip > 0.5) q_u.x = 1.0 - q_u.x;
    q_u = (q_u - 0.5) / max(synthZoom, 0.05) + 0.5;
    vec4 q_c = fx_src(sx_edge_uv(q_u, edgeMode));
    vec4 q_s = opacityMode > 1.5 ? q_c : fx_straight(q_c);
    vec3 q_hsv = fx_rgb2hsv(max(q_s.rgb, vec3(0.0)));
    q_hsv.x = fract(q_hsv.x + synthHue / 6.2831853);
    q_hsv.y = clamp(q_hsv.y * 1.3, 0.0, 1.0);
    q_s.rgb = fx_hsv2rgb(q_hsv);
    q_s.rgb = mix(q_s.rgb, vec3(1.0) - clamp(q_s.rgb, vec3(0.0), vec3(1.0)), synthInvert);
    return q_s;
}
vec4 tr_bg(vec2 q_uv) {
    vec2 q_u = q_uv - 0.5 - bgOffset;
    q_u = fx_rot(q_u, -bgRotate) / max(bgScale, 0.01) + 0.5;
    vec4 q_s;
    if (bgLayer_connected) {
        vec4 q_c = textureLod(bgLayer, sx_edge_uv(q_u, edgeMode), 0.0);
        q_s = opacityMode > 1.5 ? q_c : fx_straight(q_c);
    } else {
        q_s = tr_synth(q_u);
    }
    return tr_adjust(q_s, bgBrightness, bgSaturation);
}
float tr_matte_factor(vec2 q_uv) {
    if (!matteLayer_connected) return 1.0;
    vec4 q_m = fx_straight(textureLod(matteLayer, q_uv, 0.0));
    float q_v = clamp(sx_lum(q_m.rgb) * q_m.a, 0.0, 1.0);
    if (matteInvert > 0.5) q_v = 1.0 - q_v;
    return mix(1.0, q_v, matteAmount);
}
float tr_matte_field(float q_field, vec2 q_uv) {
    return q_field + (1.0 - tr_matte_factor(q_uv)) * 0.6;
}
float tr_field_mix(float q_field, float q_t, float q_soft) {
    float q_s = max(q_soft, 0.0015);
    return smoothstep(q_field - q_s, q_field + q_s, q_t * (1.0 + 2.0 * q_s) - q_s);
}
float tr_grad(vec2 q_uv, float q_gradAdd, float q_gradAngle) {
    float q_proj = dot(tr_coord(q_uv), fx_dir(q_gradAngle));
    return q_proj * q_gradAdd * 0.12;
}
vec4 tr_mix(vec4 q_fg, vec4 q_bg, float q_m) {
    vec3 q_pm = mix(q_fg.rgb * q_fg.a, q_bg.rgb * q_bg.a, q_m);
    float q_a = mix(q_fg.a, q_bg.a, q_m);
    return vec4(q_pm / max(q_a, 1e-5), q_a);
}
vec4 tr_out(vec4 q_res, vec4 q_fg, vec4 q_bg, float q_field, vec2 q_uv) {
    int q_v = int(floor(viewMode + 0.5));
    if (q_v == 1) q_res = vec4(vec3(clamp(q_field, 0.0, 1.0)), 1.0);
    else if (q_v == 2) q_res = q_fg;
    else if (q_v == 3) q_res = q_bg;
    else if (q_v == 4) q_res = vec4(vec3(tr_field_mix(q_field, tr_t(), 0.01)), 1.0);
    if (opacityMode < 0.5) q_res.a = 1.0;
    return sx_finish(q_res, fx_straight(fx_src(q_uv)), q_uv);
}
"""

# Border / edge-glow group GLSL (Sapphire wipe border + noise controls).
BORDER = r"""
float tr_noise_jitter(vec2 q_uv) {
    float q_n = fx_noise(vec2(q_uv.x * tr_aspect(), q_uv.y) * noiseFreq
                         + vec2(aurea.time.x * noiseSpeed, seedJitter()));
    return (q_n - 0.5) * noiseAmp * 0.004;
}
vec4 tr_border(vec4 q_res, float q_field, float q_t, vec2 q_uv) {
    float q_d = q_t - (q_field + borderShift * 0.05);
    float q_bw = borderW * 0.04;
    float q_soft = max(borderSoft * 0.02, 0.0015);
    float q_band = (1.0 - smoothstep(q_bw, q_bw + q_soft, abs(q_d)))
                 * clamp(q_bw * 60.0, 0.0, 1.0);
    int q_oct = 1 + int(floor(quality + 0.5));
    float q_n = sx_fbm(vec2(q_uv.x * tr_aspect(), q_uv.y) * noiseFreq
                       + vec2(aurea.time.x * noiseSpeed, 3.7), q_oct);
    float q_nmod = mix(1.0, clamp(q_n * 2.0, 0.0, 2.0), clamp(noiseAmp * 0.35, 0.0, 1.0));
    float q_ba = clamp(q_band * borderOpacity * q_nmod, 0.0, 1.0);
    q_res.rgb = mix(q_res.rgb, max(borderColor.rgb, vec3(0.0)), q_ba);
    q_res.a = max(q_res.a, q_ba);
    vec3 q_gw = max(glowWidth, 0.001) * 0.08
              * vec3(max(widthR, 0.01), max(widthG, 0.01), max(widthB, 0.01));
    vec3 q_glow = exp(-vec3(abs(q_d)) / q_gw) * borderGlow * q_nmod;
    q_res.rgb += max(glowColor.rgb, vec3(0.0)) * q_glow * 0.35;
    q_res.a = max(q_res.a, clamp(max(q_glow.r, max(q_glow.g, q_glow.b)) * 0.5, 0.0, 1.0)
                          * step(0.001, borderGlow));
    return q_res;
}
"""
# seedJitter() is defined per-effect (seed param where the original has one,
# else a constant) so the border group can be shared verbatim.


def head(label):
    return [
        F("percent", label, 50, 0, 100),
        L("bgLayer", "Background"),
        L("matteLayer", "Matte"),
        E("transDir", "Transition Dir", ["Off to Bg", "On from Bg"], 0),
        B("autoTrans", "Auto Trans", False),
        F("autoStart", "Auto Start (s)", 0, 0, 60),
        F("autoDur", "Auto Duration (s)", 1, 0.05, 60),
    ]


def shared(slow=0.0):
    return [
        F("slowIn", "Slow In", slow, 0, 1),
        F("slowOut", "Slow Out", slow, 0, 1),
        F("bgScale", "Bg Scale", 1, 0.1, 4),
        P("bgOffset", "Bg Offset", [0, 0]),
        A("bgRotate", "Bg Rotate (deg)", 0),
        F("bgBrightness", "Bg Brightness", 1, 0, 4),
        F("bgSaturation", "Bg Saturation", 1, 0, 4),
        F("fgBrightness", "Fg Brightness", 1, 0, 4),
        F("fgSaturation", "Fg Saturation", 1, 0, 4),
        A("synthHue", "Synth B Hue (deg)", 140),
        F("synthZoom", "Synth B Zoom", 1.35, 0.2, 4),
        B("synthFlip", "Synth B Flip", True),
        F("synthInvert", "Synth B Invert", 0, 0, 1),
        F("matteAmount", "Matte Amount", 1, 0, 1),
        B("matteInvert", "Matte Invert", False),
        E("opacityMode", "Opacity", ["All Opaque", "Normal", "As Premult"], 1),
        E("quality", "Quality", QUALITY_OPTS, 1),
        E("edgeMode", "Edge Mode", EDGE_OPTS, 3),
        E("viewMode", "View", ["Result", "Field", "From Clip", "To Clip",
                               "Transition Matte"], 0),
    ]


def border_params():
    return [
        F("borderW", "Border Width", 0, 0, 4),
        C("borderColor", "Border Color", "#BF0000"),
        F("borderOpacity", "Border Opacity", 1, 0, 1),
        F("borderSoft", "Border Softness", 0, 0, 4),
        F("borderShift", "Border Shift", 0, -4, 4),
        F("borderGlow", "Border Glow", 0, 0, 20),
        F("glowWidth", "Glow Width", 0.1, 0, 4),
        F("widthR", "Width Red", 1, 0, 10),
        F("widthG", "Width Green", 1.2, 0, 10),
        F("widthB", "Width Blue", 1.4, 0, 10),
        C("glowColor", "Glow Color", "#FFFFFF"),
        F("noiseAmp", "Noise Amp", 1, 0, 10),
        F("noiseFreq", "Noise Freq", 16, 0.1, 20),
        F("noiseSpeed", "Noise Speed", 2, -20, 20),
    ]


def presets(*items):
    assert len(items) == 14 and items[0][0] == "Default"
    return list(items)


# ---- S_DissolveBlur --------------------------------------------------------
def dissolve_blur():
    params = head("Dissolve Percent (%)") + [
        F("blurAmt", "Blur Amount", 2, 0, 10),
        F("blurRelX", "Blur Rel X", 1, 0, 4),
        F("blurRelY", "Blur Rel Y", 0, 0, 4),
        F("blurRelFrom", "Blur Rel From", 1, 0, 4),
        F("blurRelTo", "Blur Rel To", 1, 0, 4),
        E("blurFilter", "Blur Filter", ["Box", "Triangle", "Gauss"], 2),
        F("blurCurve", "Blur Curve", 1, 0.1, 4),
        F("blurZoom", "Mid Zoom", 0, -1, 1),
        A("blurRotateMid", "Mid Rotate (deg)", 0),
        F("blurBoost", "Mid Brightness Boost", 0, 0, 2),
        F("blurSatMid", "Mid Saturation", 1, 0, 4),
        F("blurSharpMix", "Sharp Mix", 0, 0, 1),
        F("blurChroma", "Chroma Split (px)", 0, 0, 20),
        F("blurGamma", "Blur Gamma", 1, 0.2, 4),
    ] + shared(slow=0.2) + finishing()
    clip_fg = TR + "vec4 aurea_main(vec2 uv) { return fx_out(tr_fg(uv)); }\n"
    clip_bg = TR + "vec4 aurea_main(vec2 uv) { return fx_out(tr_bg(uv)); }\n"
    final = TR + FIN_COMMENT + r"""
vec4 aurea_main(vec2 uv) {
    float q_t = tr_t();
    float q_env = pow(tr_env(q_t), blurCurve);
    float q_fmul = blurFilter < 0.5 ? 1.35 : (blurFilter < 1.5 ? 1.15 : 1.0);
    float q_base = blurAmt * 15.0 * q_fmul;
    vec2 q_rel = vec2(blurRelX, blurRelY);
    vec2 q_rfg = q_base * q_rel * blurRelFrom * pow(q_t, 0.7);
    vec2 q_rbg = q_base * q_rel * blurRelTo * pow(1.0 - q_t, 0.7);
    int q_taps = max(sx_taps(quality) / 2, 8);
    vec2 q_ufg = fx_rot(uv - 0.5, -blurRotateMid * q_env)
               / (1.0 + blurZoom * q_env * 0.35) + 0.5;
    vec2 q_ubg = fx_rot(uv - 0.5, blurRotateMid * q_env * 0.6)
               / (1.0 - blurZoom * q_env * 0.2) + 0.5;
    vec4 q_fg = fx_straight(sx_blur_aniso(fxa, sx_edge_uv(q_ufg, edgeMode), q_rfg, q_taps));
    vec4 q_bg = fx_straight(sx_blur_aniso(fxb, sx_edge_uv(q_ubg, edgeMode), q_rbg, q_taps));
    q_fg = mix(q_fg, fx_straight(textureLod(fxa, q_ufg, 0.0)), blurSharpMix * q_env);
    q_bg = mix(q_bg, fx_straight(textureLod(fxb, q_ubg, 0.0)), blurSharpMix * q_env);
    float q_m = clamp(q_t * tr_matte_factor(uv), 0.0, 1.0);
    vec4 q_res = tr_mix(q_fg, q_bg, q_m);
    if (blurChroma > 0.01) {
        vec2 q_off = fx_uv(vec2(blurChroma * q_env, 0.0));
        vec4 q_sharp = tr_mix(fx_straight(textureLod(fxa, uv + q_off, 0.0)),
                              fx_straight(textureLod(fxb, uv + q_off, 0.0)), q_m);
        vec4 q_sharp2 = tr_mix(fx_straight(textureLod(fxa, uv - q_off, 0.0)),
                               fx_straight(textureLod(fxb, uv - q_off, 0.0)), q_m);
        float q_cm = clamp(blurChroma / 20.0, 0.0, 1.0) * q_env;
        q_res.r = mix(q_res.r, q_sharp.r, q_cm);
        q_res.b = mix(q_res.b, q_sharp2.b, q_cm);
    }
    q_res.rgb = pow(max(q_res.rgb, vec3(0.0)), vec3(mix(1.0, blurGamma, q_env)));
    q_res.rgb *= 1.0 + blurBoost * q_env;
    q_res.rgb = sx_sat(q_res.rgb, mix(1.0, blurSatMid, q_env));
    return tr_out(q_res, tr_fg(uv), tr_bg(uv), 1.0 - tr_matte_factor(uv), uv);
}
"""
    write_plugin(
        "dissolve-blur", "S_DissolveBlur", "Transitions",
        "Transitions between two clips while blurring each: the outgoing clip "
        "blurs and fades out as the incoming clip unblurs and fades in.",
        params,
        presets(
            ("Default", {}),
            ("Soft Crossfade", {"percent": 35, "blurAmt": 0.8, "blurRelY": 1}),
            ("Horizontal Streak", {"percent": 50, "blurAmt": 4, "blurRelY": 0}),
            ("Vertical Streak", {"percent": 55, "blurAmt": 3.5, "blurRelX": 0, "blurRelY": 1}),
            ("Dream Zoom", {"percent": 50, "blurAmt": 2.5, "blurRelY": 1, "blurZoom": 0.8,
                            "blurBoost": 0.5, "blurSatMid": 1.6}),
            ("Box Blur Early", {"percent": 25, "blurFilter": 0, "blurAmt": 3}),
            ("Late Arrival", {"percent": 75, "blurAmt": 3, "blurRelTo": 2, "blurRelY": 0.6}),
            ("Sharp Ghost", {"percent": 50, "blurAmt": 5, "blurSharpMix": 0.55, "blurRelY": 1}),
            ("Chroma Smear", {"percent": 45, "blurAmt": 3, "blurChroma": 14}),
            ("Spin Blur", {"percent": 50, "blurAmt": 2, "blurRelY": 1, "blurRotateMid": 18}),
            ("Gamma Glow Blur", {"percent": 50, "blurAmt": 3, "blurRelY": 1,
                                 "blurGamma": 0.55, "blurBoost": 0.7}),
            ("From Only Blur", {"percent": 60, "blurAmt": 3, "blurRelTo": 0}),
            ("To Only Blur", {"percent": 40, "blurAmt": 3, "blurRelFrom": 0}),
            ("Warm Film Blur", {"percent": 50, "blurAmt": 2.2, "blurRelY": 0.8,
                                "finTemp": 0.5, "finGrain": 18, "finVignette": 25}),
        ),
        [{"glsl": clip_fg, "target": "fxa", "scale": 0.5},
         {"glsl": clip_bg, "target": "fxb", "scale": 0.5},
         {"glsl": final, "inputs": {"fxa": "fxa", "fxb": "fxb"}}],
        margin=256)


# ---- S_DissolveDistort -----------------------------------------------------
def dissolve_distort():
    params = head("Dissolve Percent (%)") + [
        F("amplitude", "Amplitude", 1, -4, 4),
        F("relFrom", "Rel Amp From", 1, -4, 4),
        F("relTo", "Rel Amp To", -1, -4, 4),
        F("smoothness", "Smoothness", 0.25, 0, 4),
        A("rotateWarp", "Rotate Warp Dir (deg)", 0),
        B("filterOn", "Filter", True),
        E("gradSource", "Gradient Source", ["Luma", "RGB", "Alpha"], 0),
        F("gradGamma", "Gradient Gamma", 1, 0.2, 4),
        F("warpScale", "Warp Scale", 1, 0, 4),
        F("chromaSplit", "Chroma Split (px)", 0, 0, 30),
        F("warpZoom", "Mid Zoom", 0, -1, 1),
        A("warpRotate", "Mid Rotate (deg)", 0),
        F("distortSat", "Mid Saturation", 1, 0, 4),
        F("edgeGlowAmt", "Edge Glow", 0, 0, 2),
        C("edgeGlowColor", "Edge Glow Color", "#FFFFFF"),
    ] + shared(slow=0.2) + finishing()
    glsl = TR + FIN_COMMENT + r"""
float tr_grad_val(vec4 q_c) {
    float q_v = gradSource < 0.5 ? sx_lum(q_c.rgb)
              : (gradSource < 1.5 ? max(q_c.r, max(q_c.g, q_c.b)) : q_c.a);
    return pow(clamp(q_v, 0.0, 2.0), gradGamma);
}
vec2 tr_grad_fg(vec2 q_uv, float q_step) {
    vec2 q_e = fx_uv(vec2(q_step));
    return vec2(tr_grad_val(tr_fg(q_uv + vec2(q_e.x, 0.0)))
              - tr_grad_val(tr_fg(q_uv - vec2(q_e.x, 0.0))),
                tr_grad_val(tr_fg(q_uv + vec2(0.0, q_e.y)))
              - tr_grad_val(tr_fg(q_uv - vec2(0.0, q_e.y))));
}
vec2 tr_grad_bg(vec2 q_uv, float q_step) {
    vec2 q_e = fx_uv(vec2(q_step));
    return vec2(tr_grad_val(tr_bg(q_uv + vec2(q_e.x, 0.0)))
              - tr_grad_val(tr_bg(q_uv - vec2(q_e.x, 0.0))),
                tr_grad_val(tr_bg(q_uv + vec2(0.0, q_e.y)))
              - tr_grad_val(tr_bg(q_uv - vec2(0.0, q_e.y))));
}
vec4 aurea_main(vec2 uv) {
    float q_t = tr_t();
    float q_env = tr_env(q_t);
    float q_step = 1.0 + smoothness * 14.0;
    vec2 q_gbg = tr_grad_bg(uv, q_step);
    vec2 q_gfg = tr_grad_fg(uv, q_step);
    if (filterOn > 0.5) {
        q_gbg = 0.5 * (q_gbg + tr_grad_bg(uv, q_step * 2.7));
        q_gfg = 0.5 * (q_gfg + tr_grad_fg(uv, q_step * 2.7));
        if (quality > 1.5) {
            q_gbg = 0.5 * (q_gbg + tr_grad_bg(uv, q_step * 5.1));
            q_gfg = 0.5 * (q_gfg + tr_grad_fg(uv, q_step * 5.1));
        }
    }
    float q_k = amplitude * warpScale * 0.09;
    vec2 q_ufg = fx_rot(uv - 0.5, -warpRotate * q_env) / (1.0 + warpZoom * q_env * 0.3) + 0.5
               + fx_rot(q_gbg, rotateWarp) * (q_k * relFrom * q_t);
    vec2 q_ubg = fx_rot(uv - 0.5, warpRotate * q_env * 0.6) / (1.0 - warpZoom * q_env * 0.18) + 0.5
               + fx_rot(q_gfg, rotateWarp) * (q_k * relTo * (1.0 - q_t));
    vec4 q_fg = tr_fg(q_ufg);
    vec4 q_bg = tr_bg(q_ubg);
    float q_m = clamp(q_t * tr_matte_factor(uv), 0.0, 1.0);
    vec4 q_res = tr_mix(q_fg, q_bg, q_m);
    if (chromaSplit > 0.01) {
        vec2 q_off = fx_uv(vec2(chromaSplit * q_env, 0.0));
        float q_cm = clamp(chromaSplit / 30.0, 0.0, 1.0) * q_env;
        q_res.r = mix(q_res.r, tr_mix(tr_fg(q_ufg + q_off), tr_bg(q_ubg + q_off), q_m).r, q_cm);
        q_res.b = mix(q_res.b, tr_mix(tr_fg(q_ufg - q_off), tr_bg(q_ubg - q_off), q_m).b, q_cm);
    }
    q_res.rgb = sx_sat(q_res.rgb, mix(1.0, distortSat, q_env));
    float q_edge = length(q_gbg) + length(q_gfg);
    q_res.rgb += max(edgeGlowColor.rgb, vec3(0.0)) * q_edge * edgeGlowAmt * q_env * 0.6;
    return tr_out(q_res, tr_fg(uv), tr_bg(uv), 1.0 - tr_matte_factor(uv), uv);
}
"""
    write_plugin(
        "dissolve-distort", "S_DissolveDistort", "Transitions",
        "Transitions between two clips while distorting each using the "
        "gradient of the other: one warps away as the other unwarps into place.",
        params,
        presets(
            ("Default", {}),
            ("Gentle Melt", {"percent": 40, "amplitude": 0.5, "smoothness": 0.8}),
            ("Heavy Warp", {"percent": 50, "amplitude": 2.5, "smoothness": 0.15}),
            ("Fine Detail Warp", {"percent": 50, "amplitude": 1.6, "smoothness": 0.02,
                                  "filterOn": False}),
            ("Rotated Warp", {"percent": 50, "amplitude": 1.8, "rotateWarp": 90}),
            ("Reverse Melt", {"percent": 55, "amplitude": -1.8}),
            ("Alpha Warp", {"percent": 50, "gradSource": 2, "amplitude": 2}),
            ("RGB Warp", {"percent": 45, "gradSource": 1, "amplitude": 1.7, "gradGamma": 0.6}),
            ("Zoom Warp", {"percent": 50, "amplitude": 1.4, "warpZoom": 0.8, "warpRotate": 10}),
            ("Chroma Melt", {"percent": 50, "amplitude": 1.6, "chromaSplit": 18}),
            ("Edge Glow Melt", {"percent": 50, "amplitude": 1.5, "edgeGlowAmt": 1.2,
                                "edgeGlowColor": "#66CCFF"}),
            ("Early Warp", {"percent": 25, "amplitude": 2.2}),
            ("Late Unwarp", {"percent": 75, "amplitude": 2.2, "relTo": -2}),
            ("Saturated Liquid", {"percent": 50, "amplitude": 1.8, "distortSat": 2.2,
                                  "finContrast": 1.15}),
        ),
        [{"glsl": glsl}], margin=128)


# ---- S_DissolveGlow --------------------------------------------------------
def dissolve_glow():
    params = head("Dissolve Percent (%)") + [
        F("dissolveSpeed", "Dissolve Speed", 3, 1, 20),
        F("glowBright", "Glow Brightness", 6, 0, 40),
        F("glowThr", "Glow Threshold", 0.2, 0, 2),
        C("glowColor", "Glow Color", "#FFFFFF"),
        F("glowWidth", "Glow Width", 0.4, 0, 4),
        F("widthX", "Width X", 1, 0, 10),
        F("widthY", "Width Y", 1, 0, 10),
        F("widthR", "Width Red", 1, 0, 10),
        F("widthG", "Width Green", 1.2, 0, 10),
        F("widthB", "Width Blue", 1.4, 0, 10),
        F("relFromBright", "Rel From Brightness", 1, 0, 10),
        F("relFromWidth", "Rel From Width", 1, 0, 10),
        F("fromOffThr", "From Offset Threshold", 0, -2, 2),
        C("relFromColor", "Rel From Color", "#FFFFFF"),
        F("relToBright", "Rel To Brightness", 1, 0, 10),
        F("relToWidth", "Rel To Width", 1, 0, 10),
        F("toOffThr", "To Offset Threshold", 0, -2, 2),
        C("relToColor", "Rel To Color", "#FFFFFF"),
        F("glowSoft", "Threshold Softness", 0.25, 0, 2),
        F("glowGamma", "Glow Gamma", 1, 0.2, 4),
        F("flashAmt", "Flash Amount", 0.35, 0, 4),
        C("flashColor", "Flash Color", "#FFFFFF"),
        E("glowBlend", "Glow Blend", ["Add", "Screen", "Max"], 0),
    ] + shared(slow=0.2) + finishing()
    extract_from = TR + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_fg = tr_fg(uv);
    vec3 q_e = sx_thresh(q_fg.rgb, glowThr + fromOffThr, vec3(0.0), glowSoft)
             * max(relFromColor.rgb, vec3(0.0));
    return fx_out(vec4(q_e, q_fg.a));
}
"""
    extract_to = TR + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_bg = tr_bg(uv);
    vec3 q_e = sx_thresh(q_bg.rgb, glowThr + toOffThr, vec3(0.0), glowSoft)
             * max(relToColor.rgb, vec3(0.0));
    return fx_out(vec4(q_e, q_bg.a));
}
"""
    final = TR + FIN_COMMENT + r"""
vec3 tr_glow_shape(vec3 q_g) {
    vec3 q_w = vec3(max(widthR, 0.05), max(widthG, 0.05), max(widthB, 0.05));
    return pow(max(q_g, vec3(0.0)), vec3(1.0) / q_w);
}
vec4 aurea_main(vec2 uv) {
    float q_t = tr_t();
    float q_env = tr_env(q_t);
    float q_fromEnv = pow(tr_env(clamp(q_t * 1.2, 0.0, 1.0)), 1.2);
    float q_toEnv = pow(tr_env(clamp((q_t - 0.15) / 0.85, 0.0, 1.0)), 1.2);
    int q_taps = max(sx_taps(quality) / 2, 8);
    vec2 q_rfrom = glowWidth * 80.0 * vec2(widthX, widthY) * relFromWidth;
    vec2 q_rto = glowWidth * 80.0 * vec2(widthX, widthY) * relToWidth;
    vec3 q_gfrom = tr_glow_shape(fx_straight(
        sx_blur_aniso(fxa, uv, q_rfrom, q_taps)).rgb)
        * (glowBright * relFromBright * q_fromEnv * 0.20);
    vec3 q_gto = tr_glow_shape(fx_straight(
        sx_blur_aniso(fxb, uv, q_rto, q_taps)).rgb)
        * (glowBright * relToBright * q_toEnv * 0.20);
    vec3 q_glow = (q_gfrom + q_gto) * max(glowColor.rgb, vec3(0.0));
    q_glow = pow(max(q_glow, vec3(0.0)), vec3(glowGamma));
    float q_m0 = clamp(0.5 + (q_t - 0.5) * dissolveSpeed, 0.0, 1.0);
    float q_m = clamp(q_m0 * q_m0 * (3.0 - 2.0 * q_m0) * tr_matte_factor(uv), 0.0, 1.0);
    vec4 q_fg = tr_fg(uv);
    vec4 q_bg = tr_bg(uv);
    vec4 q_res = tr_mix(q_fg, q_bg, q_m);
    float q_matte = tr_matte_factor(uv);
    q_glow *= q_matte;
    if (glowBlend < 0.5) q_res.rgb += q_glow;
    else if (glowBlend < 1.5) q_res.rgb = 1.0 - (1.0 - q_res.rgb) * (1.0 - clamp(q_glow, vec3(0.0), vec3(1.0)));
    else q_res.rgb = max(q_res.rgb, q_glow);
    q_res.rgb += max(flashColor.rgb, vec3(0.0)) * flashAmt * pow(q_env, 3.0) * 0.45 * q_matte;
    q_res.a = max(q_res.a, clamp(sx_lum(q_glow) * 0.6, 0.0, 1.0));
    return tr_out(q_res, q_fg, q_bg, 1.0 - q_matte, uv);
}
"""
    write_plugin(
        "dissolve-glow", "S_DissolveGlow", "Transitions",
        "Transitions between two clips using a bright glowing flash: each "
        "clip glows as it ramps up and down through the dissolve.",
        params,
        presets(
            ("Default", {}),
            ("Soft Halo", {"percent": 40, "glowBright": 3, "glowWidth": 0.8, "flashAmt": 0}),
            ("Flash Frame Cut", {"percent": 50, "dissolveSpeed": 10, "glowBright": 10,
                                 "flashAmt": 1.6}),
            ("Golden Flash", {"percent": 50, "glowColor": "#FFCC66", "flashColor": "#FFAA33",
                              "flashAmt": 0.9}),
            ("Cool Blue Glow", {"percent": 55, "glowColor": "#88BBFF", "flashColor": "#AACCFF"}),
            ("Highlights Only", {"percent": 50, "glowThr": 0.75, "glowBright": 9}),
            ("Everything Glows", {"percent": 50, "glowThr": 0, "glowBright": 4,
                                  "glowWidth": 0.25}),
            ("Wide Anamorphic", {"percent": 50, "widthX": 3, "widthY": 0.25, "glowWidth": 0.5}),
            ("Vertical Glow", {"percent": 50, "widthX": 0.2, "widthY": 2.5}),
            ("From Burns Out", {"percent": 35, "relFromBright": 2.2, "relToBright": 0.3,
                                "relFromColor": "#FF8844"}),
            ("To Ignites", {"percent": 65, "relToBright": 2.2, "relFromBright": 0.3,
                            "relToColor": "#66FFCC"}),
            ("Screen Glow", {"percent": 50, "glowBlend": 1, "glowBright": 8}),
            ("Max Glow", {"percent": 50, "glowBlend": 2, "glowBright": 7, "glowGamma": 0.7}),
            ("Slow Dream Glow", {"percent": 50, "dissolveSpeed": 1, "glowWidth": 1.1,
                                 "glowBright": 4.5, "finSaturation": 1.3}),
        ),
        [{"glsl": extract_from, "target": "fxa", "scale": 0.5},
         {"glsl": extract_to, "target": "fxb", "scale": 0.5},
         {"glsl": final, "inputs": {"fxa": "fxa", "fxb": "fxb"}}],
        margin=256)


# ---- S_DissolveSpeckle -----------------------------------------------------
def dissolve_speckle():
    params = head("Dissolve Percent (%)") + [
        F("frequency", "Frequency", 40, 0.1, 200),
        F("freqRelY", "Frequency Rel Y", 1, 0.01, 10),
        I("octaves", "Octaves", 1, 1, 10),
        F("seed", "Seed", 0.23, 0, 100),
        F("edgeSoft", "Edge Softness", 0, 0, 4),
        E("speckleShape", "Speckle Shape", ["Noise", "Cells", "Grain", "Dither"], 0),
        F("fieldContrast", "Field Contrast", 1, 0.1, 8),
        F("gradAdd", "Grad Add", 0, -10, 10),
        A("gradAngle", "Grad Angle (deg)", 0),
    ] + border_params() + shared() + finishing()
    glsl = TR + "float seedJitter() { return seed * 31.7; }\n" + BORDER + FIN_COMMENT + r"""
float tr_bayer(vec2 q_cell) {
    vec2 q_m = mod(q_cell, vec2(4.0));
    float q_i = q_m.x + q_m.y * 4.0;
    float q_v = mod(q_i * 7.0 + floor(q_i / 4.0) * 3.0, 16.0);
    return q_v / 16.0;
}
vec4 aurea_main(vec2 uv) {
    float q_t = tr_t();
    vec2 q_p = vec2(uv.x * tr_aspect(), uv.y * freqRelY) * frequency * 0.35
             + vec2(seed * 47.3, seed * 19.1);
    float q_field;
    int q_shape = int(floor(speckleShape + 0.5));
    if (q_shape == 1) {
        vec2 q_id; float q_edge;
        q_field = clamp(fx_voronoi(q_p * 0.6, q_id, q_edge) * 1.5, 0.0, 1.0);
    } else if (q_shape == 2) {
        q_field = fx_hash(floor(q_p * 2.5) + seed * 91.0);
    } else if (q_shape == 3) {
        q_field = tr_bayer(floor(vec2(uv.x * tr_aspect(), uv.y) * frequency * 1.4));
    } else {
        q_field = sx_fbm(q_p, int(floor(octaves + 0.5)));
    }
    q_field = clamp(0.5 + (q_field - 0.5) * fieldContrast, 0.0, 1.0);
    q_field = clamp(q_field + tr_grad(uv, gradAdd, gradAngle)
                  + tr_noise_jitter(uv), 0.0, 1.0);
    q_field = tr_matte_field(q_field, uv);
    float q_m = tr_field_mix(q_field, q_t, edgeSoft * 0.03);
    vec4 q_fg = tr_fg(uv);
    vec4 q_bg = tr_bg(uv);
    vec4 q_res = tr_mix(q_fg, q_bg, q_m);
    q_res = tr_border(q_res, q_field, q_t, uv);
    return tr_out(q_res, q_fg, q_bg, q_field, uv);
}
"""
    write_plugin(
        "dissolve-speckle", "S_DissolveSpeckle", "Transitions",
        "Transitions between two clips using a speckled noise pattern that "
        "eats through the outgoing clip grain by grain.",
        params,
        presets(
            ("Default", {}),
            ("Fine Speckle", {"percent": 50, "frequency": 90}),
            ("Coarse Blotches", {"percent": 50, "frequency": 12, "octaves": 3}),
            ("Cellular Speckle", {"percent": 50, "speckleShape": 1, "frequency": 28}),
            ("Film Grain Dissolve", {"percent": 45, "speckleShape": 2, "frequency": 60,
                                     "finGrain": 12}),
            ("Dither Dissolve", {"percent": 50, "speckleShape": 3, "frequency": 36}),
            ("Soft Speckle", {"percent": 50, "edgeSoft": 2.5, "frequency": 30}),
            ("Hard Threshold", {"percent": 50, "fieldContrast": 3.5, "frequency": 34}),
            ("Sweeping Speckle", {"percent": 50, "gradAdd": 4, "gradAngle": 90,
                                  "frequency": 30}),
            ("Glowing Speckle Edge", {"percent": 50, "borderW": 0.6, "borderColor": "#FFCC44",
                                      "borderGlow": 2.5, "glowColor": "#FFAA22"}),
            ("Early Speckle", {"percent": 22, "frequency": 44, "seed": 0.71}),
            ("Late Speckle", {"percent": 78, "frequency": 44, "seed": 0.71}),
            ("Stretched Speckle", {"percent": 50, "freqRelY": 0.25, "frequency": 48}),
            ("New Seed Storm", {"percent": 50, "seed": 3.7, "octaves": 4, "frequency": 24,
                                "finSaturation": 1.35}),
        ),
        [{"glsl": glsl}], margin=64)


# ---- S_WipeLine (slug wipe-bands) ------------------------------------------
def wipe_line():
    params = head("Wipe Percent (%)") + [
        F("edgeSoft", "Edge Softness", 0, 0, 4),
        A("angle", "Angle (deg)", 45),
        P("center", "Center", [0.5, 0.5]),
        I("bandCount", "Band Count", 1, 1, 24),
        F("bandDuty", "Band Duty", 0.5, 0.05, 0.95),
        F("lineCurve", "Line Curve", 1, 0.2, 4),
    ] + border_params() + shared() + finishing()
    glsl = TR + "float seedJitter() { return 7.3; }\n" + BORDER + FIN_COMMENT + r"""
vec4 aurea_main(vec2 uv) {
    float q_t = tr_t();
    vec2 q_c = tr_coord(uv) - tr_coord(center);
    float q_proj = dot(q_c, fx_dir(angle));
    float q_field = clamp(0.5 + q_proj * 0.72, 0.0, 1.0);
    if (bandCount > 1.5) {
        float q_b = fract(q_field * bandCount);
        q_field = clamp(q_b / max(bandDuty * 2.0, 0.05), 0.0, 1.0);
    }
    q_field = pow(q_field, lineCurve);
    q_field = clamp(q_field + tr_noise_jitter(uv), 0.0, 1.0);
    q_field = tr_matte_field(q_field, uv);
    float q_m = tr_field_mix(q_field, q_t, edgeSoft * 0.025);
    vec4 q_fg = tr_fg(uv);
    vec4 q_bg = tr_bg(uv);
    vec4 q_res = tr_mix(q_fg, q_bg, q_m);
    q_res = tr_border(q_res, q_field, q_t, uv);
    return tr_out(q_res, q_fg, q_bg, q_field, uv);
}
"""
    write_plugin(
        "wipe-bands", "S_WipeLine", "Transitions",
        "Performs a simple line wipe transition between two clips, with an "
        "optional coloured, glowing border travelling along the wipe edge.",
        params,
        presets(
            ("Default", {}),
            ("Horizontal Wipe", {"percent": 50, "angle": 90}),
            ("Vertical Wipe", {"percent": 50, "angle": 0}),
            ("Soft Diagonal", {"percent": 50, "angle": 30, "edgeSoft": 3}),
            ("Red Border Line", {"percent": 50, "borderW": 0.8, "borderColor": "#BF0000"}),
            ("Glowing Edge", {"percent": 50, "borderW": 0.35, "borderColor": "#FFFFFF",
                              "borderGlow": 3, "glowColor": "#FFCC66", "glowWidth": 0.35}),
            ("Neon Sweep", {"percent": 45, "angle": 65, "borderW": 0.5,
                            "borderColor": "#00FFCC", "borderGlow": 4,
                            "glowColor": "#00CCFF"}),
            ("Five Bands", {"percent": 50, "bandCount": 5, "angle": 90}),
            ("Many Thin Bands", {"percent": 50, "bandCount": 14, "bandDuty": 0.35,
                                 "angle": 45}),
            ("Off-Center Line", {"percent": 50, "center": [0.3, 0.65], "angle": 120}),
            ("Early Line", {"percent": 22, "angle": 45, "borderW": 0.5,
                            "borderColor": "#FFAA00"}),
            ("Late Line", {"percent": 78, "angle": 45, "borderW": 0.5,
                           "borderColor": "#FFAA00"}),
            ("Noisy Edge", {"percent": 50, "noiseAmp": 6, "noiseFreq": 8,
                            "borderW": 0.7, "borderGlow": 2}),
            ("Reverse Direction", {"percent": 50, "transDir": 1, "angle": 45,
                                   "finSaturation": 1.25}),
        ),
        [{"glsl": glsl}], margin=128)


# ---- S_WipeBlobs -----------------------------------------------------------
def wipe_blobs():
    params = head("Wipe Percent (%)") + [
        F("edgeSoft", "Edge Softness", 0, 0, 4),
        F("frequency", "Frequency", 6, 0.1, 60),
        F("relWidth", "Rel Width", 1, 0.01, 10),
        I("octaves", "Octaves", 1, 1, 10),
        F("seed", "Seed", 0.432, 0, 100),
        P("shift", "Shift", [0, 0]),
        F("gradAdd", "Grad Add", 0, -10, 10),
        A("gradAngle", "Grad Angle (deg)", 0),
        F("blobContrast", "Blob Contrast", 1, 0.1, 8),
        F("blobWarp", "Blob Warp", 0, 0, 4),
    ] + border_params() + shared() + finishing()
    glsl = TR + "float seedJitter() { return seed * 31.7; }\n" + BORDER + FIN_COMMENT + r"""
vec4 aurea_main(vec2 uv) {
    float q_t = tr_t();
    vec2 q_p = vec2((uv.x + shift.x) * tr_aspect() / max(relWidth, 0.01),
                    uv.y + shift.y) * frequency * 0.55
             + vec2(seed * 53.1, seed * 27.7);
    if (blobWarp > 0.01) {
        vec2 q_w = vec2(sx_fbm(q_p * 0.7 + 11.3, 3), sx_fbm(q_p * 0.7 + 47.9, 3)) - 0.5;
        q_p += q_w * blobWarp * 2.2;
    }
    float q_field = sx_fbm(q_p, int(floor(octaves + 0.5)));
    q_field = clamp(0.5 + (q_field - 0.5) * blobContrast, 0.0, 1.0);
    q_field = clamp(q_field + tr_grad(uv, gradAdd, gradAngle)
                  + tr_noise_jitter(uv), 0.0, 1.0);
    q_field = tr_matte_field(q_field, uv);
    float q_m = tr_field_mix(q_field, q_t, edgeSoft * 0.03);
    vec4 q_fg = tr_fg(uv);
    vec4 q_bg = tr_bg(uv);
    vec4 q_res = tr_mix(q_fg, q_bg, q_m);
    q_res = tr_border(q_res, q_field, q_t, uv);
    return tr_out(q_res, q_fg, q_bg, q_field, uv);
}
"""
    write_plugin(
        "wipe-blobs", "S_WipeBlobs", "Transitions",
        "Performs a wipe transition between two clips using a pattern of "
        "blobs generated by a noise function, with an optional border.",
        params,
        presets(
            ("Default", {}),
            ("Large Blobs", {"percent": 50, "frequency": 2.5}),
            ("Small Blobs", {"percent": 50, "frequency": 14, "octaves": 2}),
            ("Cloudy Blobs", {"percent": 50, "frequency": 4, "octaves": 5,
                              "edgeSoft": 2}),
            ("Hard Blobs", {"percent": 50, "blobContrast": 3}),
            ("Warped Blobs", {"percent": 50, "blobWarp": 1.6, "frequency": 5}),
            ("Sweeping Blobs", {"percent": 50, "gradAdd": 4, "gradAngle": 90}),
            ("Red Blob Border", {"percent": 50, "borderW": 0.7, "borderColor": "#BF0000"}),
            ("Glowing Blob Edge", {"percent": 50, "borderW": 0.3, "borderColor": "#FFFFFF",
                                   "borderGlow": 3, "glowColor": "#66FFAA"}),
            ("Stretched Blobs", {"percent": 50, "relWidth": 2.5, "frequency": 7}),
            ("Early Blobs", {"percent": 24, "seed": 1.9}),
            ("Late Blobs", {"percent": 76, "seed": 1.9}),
            ("Shifted Pattern", {"percent": 50, "shift": [0.35, -0.2], "seed": 0.9}),
            ("Ink Blobs", {"percent": 50, "frequency": 3.5, "blobContrast": 1.8,
                           "finContrast": 1.2, "finSaturation": 1.3}),
        ),
        [{"glsl": glsl}], margin=128)


# ---- S_WipeChecker ---------------------------------------------------------
def wipe_checker():
    params = head("Wipe Percent (%)") + [
        E("checkers", "Checkers", ["Shrink", "Grow"], 1),
        F("edgeSoft", "Edge Softness", 0, 0, 4),
        A("angle", "Angle (deg)", 45),
        F("frequency", "Frequency", 6, 0.1, 60),
        F("relWidth", "Rel Width", 1, 0.1, 10),
        F("relWidPre", "Rel Wid Pre Rot", 1, 0.1, 10),
        P("shift", "Shift", [0, 0]),
        F("gradAdd", "Grad Add", 0, -10, 10),
        A("gradAngle", "Grad Angle (deg)", 0),
        E("cellShape", "Cell Shape", ["Square", "Circle", "Diamond", "Rounded"], 0),
        F("altAmt", "Alternate Amount", 0, 0, 1),
    ] + border_params() + shared() + finishing()
    glsl = TR + "float seedJitter() { return 13.1; }\n" + BORDER + FIN_COMMENT + r"""
vec4 aurea_main(vec2 uv) {
    float q_t = tr_t();
    vec2 q_c = tr_coord(uv);
    q_c.x /= max(relWidPre, 0.01);
    q_c = fx_rot(q_c, -angle);
    q_c.x *= relWidth;
    vec2 q_p = q_c * frequency + shift * frequency;
    vec2 q_cell = floor(q_p);
    vec2 q_l = abs(fract(q_p) - 0.5);
    int q_shape = int(floor(cellShape + 0.5));
    float q_d;
    if (q_shape == 1) q_d = length(q_l) * 1.4142;
    else if (q_shape == 2) q_d = (q_l.x + q_l.y);
    else if (q_shape == 3) q_d = mix(max(q_l.x, q_l.y), length(q_l) * 1.4142, 0.5);
    else q_d = max(q_l.x, q_l.y);
    float q_field = clamp(q_d * 2.0, 0.0, 1.0);
    if (checkers < 0.5) q_field = 1.0 - q_field;
    float q_parity = mod(q_cell.x + q_cell.y, 2.0);
    q_field = clamp(q_field * (1.0 - altAmt) + q_parity * altAmt, 0.0, 1.0);
    q_field = clamp(q_field + tr_grad(uv, gradAdd, gradAngle)
                  + tr_noise_jitter(uv), 0.0, 1.0);
    q_field = tr_matte_field(q_field, uv);
    float q_m = tr_field_mix(q_field, q_t, edgeSoft * 0.03);
    vec4 q_fg = tr_fg(uv);
    vec4 q_bg = tr_bg(uv);
    vec4 q_res = tr_mix(q_fg, q_bg, q_m);
    q_res = tr_border(q_res, q_field, q_t, uv);
    return tr_out(q_res, q_fg, q_bg, q_field, uv);
}
"""
    write_plugin(
        "wipe-checker", "S_WipeChecker", "Transitions",
        "Performs a wipe transition between two clips using a grid of "
        "growing or shrinking checkers, with an optional border.",
        params,
        presets(
            ("Default", {}),
            ("Axis Aligned", {"percent": 50, "angle": 0}),
            ("Shrinking Checkers", {"percent": 50, "checkers": 0}),
            ("Big Checkers", {"percent": 50, "frequency": 3, "angle": 0}),
            ("Small Checkers", {"percent": 50, "frequency": 14, "angle": 20}),
            ("Circle Cells", {"percent": 50, "cellShape": 1, "angle": 0}),
            ("Diamond Cells", {"percent": 50, "cellShape": 2, "angle": 0}),
            ("Rounded Cells", {"percent": 50, "cellShape": 3, "edgeSoft": 1.5}),
            ("Alternating Board", {"percent": 50, "altAmt": 0.55, "angle": 0}),
            ("Sweeping Checkers", {"percent": 50, "gradAdd": 3.5, "gradAngle": 90,
                                   "angle": 0}),
            ("Red Checker Border", {"percent": 50, "borderW": 0.6,
                                    "borderColor": "#BF0000", "angle": 0}),
            ("Glowing Checkers", {"percent": 50, "borderW": 0.3, "borderGlow": 3,
                                  "glowColor": "#FFCC44", "angle": 45}),
            ("Early Checkers", {"percent": 24, "angle": 45}),
            ("Late Checkers", {"percent": 76, "angle": 45, "finSaturation": 1.3}),
        ),
        [{"glsl": glsl}], margin=128)


# ---- S_WipeCircle ----------------------------------------------------------
def wipe_circle():
    params = head("Wipe Percent (%)") + [
        E("wipeDir", "Wipe Direction", ["Circle In", "Circle Out"], 0),
        F("edgeSoft", "Edge Softness", 0, 0, 4),
        F("relWidth", "Rel Width", 1, 0.1, 10),
        A("rotate", "Rotate (deg)", 0),
        P("center", "Center", [0.5, 0.5]),
        E("shape", "Shape", ["Circle", "Square", "Diamond", "Star"], 0),
        I("starPoints", "Star Points", 5, 3, 12),
        I("ringCount", "Ring Count", 1, 1, 12),
        F("radiusScale", "Radius Scale", 1, 0.1, 4),
    ] + border_params() + shared() + finishing()
    glsl = TR + "float seedJitter() { return 5.9; }\n" + BORDER + FIN_COMMENT + r"""
vec4 aurea_main(vec2 uv) {
    float q_t = tr_t();
    vec2 q_c = tr_coord(uv) - tr_coord(center);
    q_c = fx_rot(q_c, -rotate);
    q_c.x /= max(relWidth, 0.01);
    int q_shape = int(floor(shape + 0.5));
    float q_d;
    if (q_shape == 1) q_d = max(abs(q_c.x), abs(q_c.y)) * 1.2;
    else if (q_shape == 2) q_d = (abs(q_c.x) + abs(q_c.y)) * 0.85;
    else if (q_shape == 3) {
        float q_a = atan(q_c.y, q_c.x);
        q_d = length(q_c) * (1.0 + 0.28 * cos(q_a * starPoints));
    } else q_d = length(q_c);
    float q_field = clamp(q_d / (0.72 * max(radiusScale, 0.01)), 0.0, 1.0);
    if (wipeDir > 0.5) q_field = 1.0 - q_field;
    if (ringCount > 1.5) q_field = fract(q_field * ringCount);
    q_field = clamp(q_field + tr_noise_jitter(uv), 0.0, 1.0);
    q_field = tr_matte_field(q_field, uv);
    float q_m = tr_field_mix(q_field, q_t, edgeSoft * 0.025);
    vec4 q_fg = tr_fg(uv);
    vec4 q_bg = tr_bg(uv);
    vec4 q_res = tr_mix(q_fg, q_bg, q_m);
    q_res = tr_border(q_res, q_field, q_t, uv);
    return tr_out(q_res, q_fg, q_bg, q_field, uv);
}
"""
    write_plugin(
        "wipe-circle", "S_WipeCircle", "Transitions",
        "Performs a wipe transition between two clips using a growing or "
        "shrinking circle, with an optional coloured, glowing border.",
        params,
        presets(
            ("Default", {}),
            ("Circle Out", {"percent": 50, "wipeDir": 1}),
            ("Soft Iris", {"percent": 50, "edgeSoft": 3.5}),
            ("Ellipse Wipe", {"percent": 50, "relWidth": 2.2}),
            ("Tall Ellipse", {"percent": 50, "relWidth": 0.45}),
            ("Square Iris", {"percent": 50, "shape": 1, "rotate": 20}),
            ("Diamond Iris", {"percent": 50, "shape": 2}),
            ("Star Iris", {"percent": 50, "shape": 3, "starPoints": 7, "rotate": 15}),
            ("Concentric Rings", {"percent": 50, "ringCount": 5}),
            ("Red Ring Border", {"percent": 50, "borderW": 0.8, "borderColor": "#BF0000"}),
            ("Glowing Ring", {"percent": 50, "borderW": 0.35, "borderColor": "#FFFFFF",
                              "borderGlow": 3.5, "glowColor": "#FFAA33",
                              "glowWidth": 0.3}),
            ("Off-Center Iris", {"percent": 50, "center": [0.32, 0.38]}),
            ("Early Iris", {"percent": 24, "borderW": 0.5, "borderColor": "#FFCC44"}),
            ("Late Iris", {"percent": 76, "borderW": 0.5, "borderColor": "#FFCC44",
                           "finVignette": 30}),
        ),
        [{"glsl": glsl}], margin=128)


# ---- S_WipePixelate --------------------------------------------------------
def wipe_pixelate():
    params = head("Wipe Percent (%)") + [
        F("edgeWidth", "Edge Width", 1, 0.0138, 10),
        A("angle", "Angle (deg)", 0),
        F("pixFreq", "Pixel Frequency", 20, 0.1, 200),
        F("pixRelW", "Pixel Rel Width", 1, 0.01, 10),
        F("chunky", "Chunky", 0, 0, 4),
        F("seed", "Seed", 0.23, 0, 100),
        E("sortMode", "Block Order", ["Random", "Gradient", "Luma", "Radial"], 0),
        F("pixGrow", "Pixel Grow", 1, 0, 4),
        F("pixMax", "Max Pixel Size (px)", 48, 2, 256),
    ] + border_params() + shared() + finishing()
    glsl = TR + "float seedJitter() { return seed * 31.7; }\n" + BORDER + FIN_COMMENT + r"""
vec4 aurea_main(vec2 uv) {
    float q_t = tr_t();
    vec2 q_p = vec2(uv.x * tr_aspect() / max(pixRelW, 0.01), uv.y) * pixFreq;
    vec2 q_cell = floor(q_p);
    float q_hash = fx_hash(q_cell + seed * 91.7);
    float q_grad = clamp(0.5 + dot(tr_coord(uv), fx_dir(angle)) * 0.8, 0.0, 1.0);
    int q_sort = int(floor(sortMode + 0.5));
    float q_timing;
    if (q_sort == 1) q_timing = clamp(q_grad + (q_hash - 0.5) * 0.35, 0.0, 1.0);
    else if (q_sort == 2) {
        vec2 q_cuv = (q_cell + 0.5) / vec2(pixFreq * tr_aspect() / max(pixRelW, 0.01), pixFreq);
        q_timing = clamp(1.0 - sx_lum(tr_fg(q_cuv).rgb) + (q_hash - 0.5) * 0.2, 0.0, 1.0);
    } else if (q_sort == 3) {
        q_timing = clamp(length(tr_coord(uv)) * 1.3 + (q_hash - 0.5) * 0.3, 0.0, 1.0);
    } else q_timing = q_hash;
    float q_field = clamp(0.5 + (q_timing - 0.5) * (2.0 / (1.0 + edgeWidth)), 0.0, 1.0);
    if (chunky > 0.01) {
        float q_steps = max(2.0, 14.0 - chunky * 3.0);
        q_field = floor(q_field * q_steps) / q_steps;
    }
    q_field = clamp(q_field + tr_noise_jitter(uv), 0.0, 1.0);
    q_field = tr_matte_field(q_field, uv);
    float q_m = tr_field_mix(q_field, q_t, 0.004);
    float q_block = pixGrow * tr_env(q_t) * pixMax * (0.35 + chunky * 0.3);
    vec2 q_quv = uv;
    if (q_block > 1.5) {
        vec2 q_px = fx_px(uv);
        q_quv = fx_uv((floor(q_px / q_block) + 0.5) * q_block);
    }
    vec4 q_fg = tr_fg(q_quv);
    vec4 q_bg = tr_bg(q_quv);
    vec4 q_res = tr_mix(q_fg, q_bg, q_m);
    q_res = tr_border(q_res, q_field, q_t, uv);
    return tr_out(q_res, tr_fg(uv), tr_bg(uv), q_field, uv);
}
"""
    write_plugin(
        "wipe-pixelate", "S_WipePixelate", "Transitions",
        "Transitions between two clips by adding blocks of pixels of one "
        "clip onto the other in a semi-random order, pixelating mid-wipe.",
        params,
        presets(
            ("Default", {}),
            ("Fine Blocks", {"percent": 50, "pixFreq": 48, "pixMax": 24}),
            ("Chunky Blocks", {"percent": 50, "pixFreq": 10, "chunky": 2.5,
                                "pixMax": 96}),
            ("Gradient Blocks", {"percent": 50, "sortMode": 1, "angle": 90}),
            ("Diagonal Blocks", {"percent": 50, "sortMode": 1, "angle": 45,
                                 "edgeWidth": 0.4}),
            ("Luma Blocks", {"percent": 50, "sortMode": 2, "pixFreq": 26}),
            ("Radial Blocks", {"percent": 50, "sortMode": 3, "pixFreq": 24}),
            ("No Pixel Grow", {"percent": 50, "pixGrow": 0, "pixFreq": 22}),
            ("Huge Pixels", {"percent": 50, "pixGrow": 2.2, "pixMax": 160,
                             "pixFreq": 14}),
            ("Wide Blocks", {"percent": 50, "pixRelW": 2.5, "pixFreq": 18}),
            ("Glowing Block Edge", {"percent": 50, "borderW": 0.5,
                                    "borderColor": "#FFFFFF", "borderGlow": 2.5,
                                    "glowColor": "#66CCFF"}),
            ("Early Blocks", {"percent": 24, "seed": 1.4}),
            ("Late Blocks", {"percent": 76, "seed": 1.4}),
            ("Retro Pixel Wipe", {"percent": 50, "pixFreq": 16, "chunky": 1.5,
                                  "finSaturation": 1.4, "finContrast": 1.1}),
        ),
        [{"glsl": glsl}], margin=64)


# ---- S_WipeStripes ---------------------------------------------------------
def wipe_stripes():
    params = head("Wipe Percent (%)") + [
        F("edgeSoft", "Edge Softness", 0, 0, 4),
        A("angle", "Angle (deg)", 45),
        F("frequency", "Frequency", 6, 0.1, 60),
        F("shiftStripes", "Shift Stripes", 0, -10, 10),
        F("gradAdd", "Grad Add", 0, -10, 10),
        A("gradAngle", "Grad Angle (deg)", 0),
        F("stripeDuty", "Stripe Duty", 0.5, 0.05, 0.95),
        E("stripeMode", "Stripe Mode", ["Grow", "Slide", "Alternate"], 0),
        F("altAmt", "Alternate Amount", 0.5, 0, 1),
    ] + border_params() + shared() + finishing()
    glsl = TR + "float seedJitter() { return 9.4; }\n" + BORDER + FIN_COMMENT + r"""
vec4 aurea_main(vec2 uv) {
    float q_t = tr_t();
    float q_s = dot(tr_coord(uv), fx_dir(angle)) * frequency + shiftStripes;
    float q_stripe = floor(q_s);
    float q_local = fract(q_s);
    int q_mode = int(floor(stripeMode + 0.5));
    float q_field;
    if (q_mode == 1) {
        q_field = clamp(q_local / max(stripeDuty * 2.0, 0.05), 0.0, 1.0);
    } else if (q_mode == 2) {
        float q_parity = mod(q_stripe, 2.0);
        float q_dirLocal = mix(q_local, 1.0 - q_local, q_parity);
        float q_grow = clamp(abs(q_local - 0.5) * 2.0 / max(stripeDuty * 2.0, 0.05), 0.0, 1.0);
        q_field = mix(q_grow, clamp(q_dirLocal / max(stripeDuty * 2.0, 0.05), 0.0, 1.0), altAmt);
    } else {
        q_field = clamp(abs(q_local - 0.5) * 2.0 / max(stripeDuty * 2.0, 0.05), 0.0, 1.0);
    }
    q_field = clamp(q_field + tr_grad(uv, gradAdd, gradAngle)
                  + tr_noise_jitter(uv), 0.0, 1.0);
    q_field = tr_matte_field(q_field, uv);
    float q_m = tr_field_mix(q_field, q_t, edgeSoft * 0.03);
    vec4 q_fg = tr_fg(uv);
    vec4 q_bg = tr_bg(uv);
    vec4 q_res = tr_mix(q_fg, q_bg, q_m);
    q_res = tr_border(q_res, q_field, q_t, uv);
    return tr_out(q_res, q_fg, q_bg, q_field, uv);
}
"""
    write_plugin(
        "wipe-stripes", "S_WipeStripes", "Transitions",
        "Performs a wipe transition between two clips using a series of "
        "stripes, with an optional coloured, glowing border on the edges.",
        params,
        presets(
            ("Default", {}),
            ("Horizontal Stripes", {"percent": 50, "angle": 0}),
            ("Vertical Stripes", {"percent": 50, "angle": 90}),
            ("Many Stripes", {"percent": 50, "frequency": 16}),
            ("Few Wide Stripes", {"percent": 50, "frequency": 2.5, "stripeDuty": 0.7}),
            ("Sliding Stripes", {"percent": 50, "stripeMode": 1, "angle": 90}),
            ("Alternating Stripes", {"percent": 50, "stripeMode": 2, "altAmt": 1,
                                     "angle": 90}),
            ("Sweeping Stripes", {"percent": 50, "gradAdd": 3.5, "gradAngle": 90}),
            ("Soft Stripes", {"percent": 50, "edgeSoft": 2.5, "frequency": 8}),
            ("Red Stripe Border", {"percent": 50, "borderW": 0.6,
                                   "borderColor": "#BF0000"}),
            ("Glowing Stripes", {"percent": 50, "borderW": 0.3, "borderGlow": 3,
                                 "glowColor": "#FF66AA", "borderColor": "#FFFFFF"}),
            ("Shifted Stripes", {"percent": 50, "shiftStripes": 0.4, "angle": 30}),
            ("Early Stripes", {"percent": 24, "angle": 45}),
            ("Late Stripes", {"percent": 76, "angle": 45, "finSaturation": 1.3}),
        ),
        [{"glsl": glsl}], margin=128)


if __name__ == "__main__":
    dissolve_blur()
    dissolve_distort()
    dissolve_glow()
    dissolve_speckle()
    wipe_line()
    wipe_blobs()
    wipe_checker()
    wipe_circle()
    wipe_pixelate()
    wipe_stripes()
    # Remove stale single-file shaders from the previous Claude version
    # (write_plugin only clears pass*.frag).
    for slug in ("dissolve-speckle", "wipe-bands", "wipe-blobs", "wipe-checker",
                 "wipe-circle", "wipe-pixelate", "wipe-stripes"):
        stale = SRC / slug / "main.frag"
        if stale.exists():
            stale.unlink()
