#!/usr/bin/env python3
"""Claude gx_all group B rebuild: Magic Bullet color suite + VFX tools.

Original controls first (researched, see docs/research/claude_gx_b.md),
FINISH last. Own maths throughout; no original presets/LUTs/assets.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from claude_gx_common import F, I, B, E, C, P, A, L, FINISH, emit

# ---- shared local GLSL (own maths) ---------------------------------------
H = r"""
float b01(float x){ return clamp(x, 0.0, 1.0); }
float b_huedist(float a, float b){ float d = abs(fract(a) - fract(b)); return min(d, 1.0 - d); }
vec3 b_temp(vec3 c, float q_temp, float q_tint){
    return max(c * vec3(1.0 + q_temp * 0.0018 + q_tint * 0.0009,
                        1.0 - q_tint * 0.0014,
                        1.0 - q_temp * 0.0018 + q_tint * 0.0009), vec3(0.0));
}
vec3 b_contrast_pivot(vec3 c, float q_amt, float pivot){
    float k = 1.0 + q_amt * 0.016;
    vec3 x = max(c, vec3(0.0)) / max(pivot, 0.01);
    vec3 y = pow(x, vec3(k));
    return y * pivot / (1.0 + abs(q_amt) * 0.004 * max(y - 1.0, vec3(0.0)));
}
vec3 b_tintvec(vec4 col){
    float l = max(fx_luma(col.rgb), 0.004);
    return clamp(col.rgb / l - 1.0, vec3(-1.0), vec3(2.0));
}
vec3 b_wheels(vec3 c, vec4 q_shC, float q_shS, float q_shL, vec4 q_midC, float q_midS,
              float q_midL, vec4 q_hiC, float q_hiS, float q_hiL, float q_balance){
    float l = pow(b01(fx_luma(c)), 0.4545);
    float bal = q_balance * 0.002;
    float wSh = 1.0 - smoothstep(0.02, 0.58 + bal, l);
    float wHi = smoothstep(0.42 + bal, 0.98, l);
    float wMid = b01(1.0 - wSh - wHi) * 1.4;
    c += (b_tintvec(q_shC) * q_shS * 0.0022 + vec3(q_shL * 0.0016)) * wSh;
    c *= exp((b_tintvec(q_midC) * q_midS * 0.0035 + vec3(q_midL * 0.004)) * wMid);
    c *= exp((b_tintvec(q_hiC) * q_hiS * 0.0035 + vec3(q_hiL * 0.004)) * wHi);
    return max(c, vec3(0.0));
}
float b_skin(vec3 c, float q_hueDeg, float q_hueRange, float q_satLo, float q_satHi){
    vec3 hsv = fx_rgb2hsv(max(c, vec3(0.0)));
    float hd = b_huedist(hsv.x, q_hueDeg / 360.0) * 360.0;
    float hm = 1.0 - smoothstep(q_hueRange * 0.55, q_hueRange, hd);
    float sm = smoothstep(q_satLo * 0.01, q_satLo * 0.01 + 0.16, hsv.y)
             * (1.0 - smoothstep(q_satHi * 0.01, q_satHi * 0.01 + 0.25, hsv.y));
    float vm = smoothstep(0.015, 0.09, hsv.z);
    float rb = smoothstep(-0.02, 0.10, (c.r - c.b) / max(c.r + c.b, 0.02));
    return b01(hm * sm * vm * (0.35 + 0.65 * rb));
}
vec3 b_vig(vec3 c, vec2 uv, float q_amt, float q_size, float q_feather, vec2 q_center){
    if (abs(q_amt) < 0.05) return c;
    float aspect = aurea.region.z / max(aurea.region.w, 1.0);
    vec2 d = (uv - q_center) * vec2(aspect, 1.0);
    float r = length(d) / max(length(vec2(aspect, 1.0)) * 0.5, 0.001);
    float inner = q_size * 0.01;
    float f = smoothstep(inner, inner + max(q_feather * 0.01, 0.02), r);
    return c * (1.0 - q_amt * 0.01 * f * 0.85);
}
float b_vnoise(vec2 p){
    vec2 i = floor(p); vec2 f = fract(p);
    vec2 u = f * f * (3.0 - 2.0 * f);
    return mix(mix(fx_hash(i), fx_hash(i + vec2(1.0, 0.0)), u.x),
               mix(fx_hash(i + vec2(0.0, 1.0)), fx_hash(i + vec2(1.0, 1.0)), u.x), u.y);
}
vec3 b_grain(vec3 c, vec2 uv, float q_amt, float q_size, float q_colorAmt,
             float q_seed, float q_animate, vec3 q_tonal){
    if (q_amt < 0.05) return c;
    float fr = floor(aurea.time.y) * q_animate;
    vec2 cell = fx_px(uv) / max(q_size, 0.25);
    float g0 = b_vnoise(cell + q_seed * 13.7 + fr * 7.31) - 0.5;
    vec3 g = vec3(g0,
                  b_vnoise(cell + q_seed * 29.1 + 41.0 + fr * 7.31) - 0.5,
                  b_vnoise(cell + q_seed * 47.3 + 83.0 + fr * 7.31) - 0.5);
    g = mix(vec3(g0), g, b01(q_colorAmt * 0.01));
    float l = pow(b01(fx_luma(c)), 0.4545);
    float resp = q_tonal.x * (1.0 - smoothstep(0.0, 0.45, l))
               + q_tonal.y * (1.0 - abs(l - 0.5) * 2.0)
               + q_tonal.z * smoothstep(0.55, 1.0, l);
    return max(c + g * q_amt * 0.0038 * resp * (1.15 - 0.6 * l), vec3(0.0));
}
vec3 b_filmcurve(vec3 c, float q_contrast, float q_toe, float q_shoulder, float q_fade){
    vec3 x = max(c, vec3(0.0));
    float k = 1.0 + q_contrast * 0.012;
    vec3 y = pow(x / 0.18, vec3(k)) * 0.18;
    float sh = q_shoulder * 0.01;
    y = y / (1.0 + sh * max(y - 0.55, vec3(0.0)) * 1.6);
    float te = q_toe * 0.01;
    y = y + te * 0.035 * exp(-y * 14.0);
    y = y * (1.0 - q_fade * 0.004) + vec3(q_fade * 0.0009);
    return max(y, vec3(0.0));
}
vec3 b_hsl_range(vec3 c, float q_centerDeg, float q_rangeDeg, float q_hueShift,
                 float q_satScale, float q_lumScale){
    if (abs(q_hueShift) < 0.05 && abs(q_satScale - 100.0) < 0.05
        && abs(q_lumScale - 100.0) < 0.05) return c;
    vec3 hsv = fx_rgb2hsv(max(c, vec3(0.0)));
    float hd = b_huedist(hsv.x, q_centerDeg / 360.0) * 360.0;
    float m = (1.0 - smoothstep(q_rangeDeg * 0.5, q_rangeDeg, hd))
            * smoothstep(0.02, 0.14, hsv.y);
    hsv.x = fract(hsv.x + q_hueShift / 360.0 * m);
    hsv.y = b01(hsv.y * mix(1.0, q_satScale * 0.01, m));
    hsv.z = hsv.z * mix(1.0, q_lumScale * 0.01, m);
    return fx_hsv2rgb(hsv);
}
float b_keymask(vec3 c, vec4 q_keyCol, float q_hueRange, float q_satRange,
                float q_lumRange, float q_soft){
    vec3 hsv = fx_rgb2hsv(max(c, vec3(0.0)));
    vec3 kh = fx_rgb2hsv(max(q_keyCol.rgb, vec3(0.0)));
    float hd = b_huedist(hsv.x, kh.x) * 360.0;
    float sd = abs(hsv.y - kh.y) * 100.0;
    float ld = abs(pow(b01(hsv.z), 0.4545) - pow(b01(kh.z), 0.4545)) * 100.0;
    float s = max(q_soft, 1.0);
    float m = (1.0 - smoothstep(q_hueRange, q_hueRange + s, hd))
            * (1.0 - smoothstep(q_satRange, q_satRange + s, sd))
            * (1.0 - smoothstep(q_lumRange, q_lumRange + s, ld));
    return b01(m);
}
vec4 b_bilateral(vec2 uv, float q_radiusPx, float q_rangeSigma){
    vec4 q_center = fx_src(uv);
    vec3 cc = fx_straight(q_center).rgb;
    vec4 sum = q_center; float wsum = 1.0;
    float stepPx = max(q_radiusPx / 2.0, 1.0);
    for (int j = -2; j <= 2; ++j) {
        for (int i = -2; i <= 2; ++i) {
            if (i == 0 && j == 0) continue;
            vec2 o = vec2(float(i), float(j)) * stepPx;
            vec4 s = fx_src(uv + fx_uv(o));
            vec3 sc = fx_straight(s).rgb;
            float d2 = dot(sc - cc, sc - cc);
            float w = exp(-d2 / max(q_rangeSigma * q_rangeSigma, 1e-5))
                    * exp(-dot(o, o) / max(q_radiusPx * q_radiusPx, 1.0));
            sum += s * w; wsum += w;
        }
    }
    return sum / wsum;
}
float b_alpha_edge(vec2 uv, float q_radiusPx){
    float a0 = fx_src(uv).a;
    vec2 o = fx_uv(vec2(q_radiusPx, q_radiusPx));
    float g = abs(fx_src(uv + vec2(o.x, 0.0)).a - fx_src(uv - vec2(o.x, 0.0)).a)
            + abs(fx_src(uv + vec2(0.0, o.y)).a - fx_src(uv - vec2(0.0, o.y)).a);
    return b01(g * 1.6 + abs(a0 - 0.5) * 0.0);
}
vec3 b_sat_luma(vec3 c, float shSat, float hiSat){
    float l = pow(b01(fx_luma(c)), 0.4545);
    float s = mix(shSat, hiSat, smoothstep(0.15, 0.85, l)) * 0.01;
    return gx_sat(c, s);
}
"""

def passes(*bodies):
    out = []
    for i, b in enumerate(bodies):
        body, scale, inputs = b
        d = {"body": H + body}
        if scale: d["scale"] = scale
        if inputs: d["inputs"] = inputs
        out.append(d)
    return out

# ============================== LOOKS =====================================
looks_params = [
    E("lookStyle", "Look Style", ["Cinematic Teal", "Warm Drama", "Noir Silver",
        "Vintage Print", "Blockbuster", "Pastel Dream", "Bleach Bypass",
        "Neon Night"], 0),
    F("lookStrength", "Look Strength (%)", 85, 0, 100),
    F("subjExposure", "Subject: Exposure (stops)", 0.12, -3, 3),
    F("subjTemp", "Subject: Temperature", 10, -100, 100),
    F("subjTint", "Subject: Tint", 0, -100, 100),
    F("subjContrast", "Subject: Contrast (%)", 16, -100, 100),
    F("subjSaturation", "Subject: Saturation (%)", 112, 0, 300),
    F("subjSeparation", "Subject/Background Separation (%)", 45, 0, 100),
    C("shadowColor", "Wheels: Shadow Color", "#33566e"),
    F("shadowStrength", "Wheels: Shadow Strength (%)", 38, 0, 100),
    F("shadowLevel", "Wheels: Shadow Level (%)", -4, -100, 100),
    C("midtoneColor", "Wheels: Midtone Color", "#7d6a55"),
    F("midtoneStrength", "Wheels: Midtone Strength (%)", 16, 0, 100),
    F("midtoneLevel", "Wheels: Midtone Level (%)", 2, -100, 100),
    C("highlightColor", "Wheels: Highlight Color", "#a8895f"),
    F("highlightStrength", "Wheels: Highlight Strength (%)", 24, 0, 100),
    F("highlightLevel", "Wheels: Highlight Level (%)", 3, -100, 100),
    F("wheelBalance", "Wheels: Balance", 0, -100, 100),
    F("diffusion", "Lens: Diffusion (%)", 34, 0, 100),
    F("diffusionSize", "Lens: Diffusion Size (px)", 30, 1, 160),
    F("diffusionThresh", "Lens: Diffusion Threshold (%)", 32, 0, 100),
    F("diffusionWarmth", "Lens: Diffusion Warmth", 18, -100, 100),
    F("hazeAmount", "Lens: Haze/Flare (%)", 12, 0, 100),
    C("hazeColor", "Lens: Haze Color", "#7d94a8"),
    F("lensVignette", "Lens: Vignette (%)", 40, -100, 100),
    F("vignetteSize", "Lens: Vignette Size (%)", 52, 0, 100),
    F("vignetteFeather", "Lens: Vignette Feather (%)", 62, 1, 100),
    P("vignetteCenter", "Lens: Vignette Center", [0.5, 0.5]),
    F("chromaAberr", "Lens: Chromatic Aberration (px)", 2.5, 0, 24),
    F("edgeSoftness", "Lens: Edge Softness (%)", 10, 0, 100),
    F("barrelDistort", "Lens: Barrel Distortion (%)", 0, -60, 60),
    F("curveContrast", "Camera: Film Curve Contrast (%)", 20, -100, 100),
    F("curveToe", "Camera: Toe (%)", 26, 0, 100),
    F("curveShoulder", "Camera: Shoulder (%)", 38, 0, 100),
    F("fadeBlacks", "Camera: Faded Blacks (%)", 7, 0, 100),
    F("shadowSat", "Post: Shadow Saturation (%)", 104, 0, 300),
    F("highlightSat", "Post: Highlight Saturation (%)", 92, 0, 300),
    F("gradAmount", "Filter: Gradient Amount (%)", 0, 0, 100),
    C("gradColor", "Filter: Gradient Color", "#3d5a73"),
    A("gradAngle", "Filter: Gradient Angle", 0),
    F("gradPosition", "Filter: Gradient Position (%)", 32, 0, 100),
    F("grainAmount", "Camera: Grain (%)", 16, 0, 100),
    F("grainSize", "Camera: Grain Size (px)", 1.6, 0.4, 8),
    F("grainColor", "Camera: Grain Color (%)", 22, 0, 100),
    F("grainSeed", "Camera: Grain Seed", 11, 0, 999),
    F("sharpenAmt", "Post: Sharpen (%)", 26, 0, 200),
    F("sharpenRadius", "Post: Sharpen Radius (px)", 2.2, 0.5, 12),
] + FINISH

looks_p1 = r"""
vec4 aurea_main(vec2 uv){
    vec4 blur = fx_blur_src(uv, diffusionSize, 28);
    return fx_bright(blur, diffusionThresh * 0.01 * 0.55, 0.45);
}
"""
looks_final = r"""
vec4 aurea_main(vec2 uv){
    vec2 cc = uv - 0.5;
    float r2 = dot(cc * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0),
                   cc * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0));
    vec2 duv = uv + cc * barrelDistort * 0.0022 * r2;
    vec2 caOff = cc * fx_uv(vec2(chromaAberr, chromaAberr)) * 2.0;
    vec4 srcR = fx_straight(fx_src(duv + caOff));
    vec4 srcG = fx_straight(fx_src(duv));
    vec4 srcB = fx_straight(fx_src(duv - caOff));
    vec4 orig = fx_straight(fx_src(uv));
    vec3 c = vec3(srcR.r, srcG.g, srcB.b);
    float alpha = srcG.a;
    if (edgeSoftness > 0.1) {
        vec3 soft = fx_straight(fx_blur_src(duv, 7.0, 16)).rgb;
        float edge = smoothstep(0.35, 0.95, sqrt(r2) * 1.5);
        c = mix(c, soft, edgeSoftness * 0.01 * edge);
    }
    // style palette (own parameterised looks, not original presets)
    int st = int(floor(lookStyle + 0.5));
    vec3 shTint = vec3(-0.05, 0.03, 0.10); vec3 hiTint = vec3(0.10, 0.04, -0.06);
    float stSat = 1.06; float stCon = 8.0; float stFade = 0.0;
    if (st == 1) { shTint = vec3(0.07, 0.01, -0.06); hiTint = vec3(0.13, 0.05, -0.08); stSat = 1.10; }
    if (st == 2) { shTint = vec3(0.0); hiTint = vec3(0.02); stSat = 0.06; stCon = 26.0; }
    if (st == 3) { shTint = vec3(0.06, 0.03, -0.04); hiTint = vec3(0.08, 0.06, -0.02); stSat = 0.82; stCon = -8.0; stFade = 22.0; }
    if (st == 4) { shTint = vec3(-0.07, 0.05, 0.12); hiTint = vec3(0.16, 0.05, -0.10); stSat = 1.18; stCon = 16.0; }
    if (st == 5) { shTint = vec3(0.03, 0.0, 0.06); hiTint = vec3(0.07, 0.03, 0.02); stSat = 0.88; stCon = -14.0; stFade = 16.0; }
    if (st == 6) { shTint = vec3(-0.02, 0.02, 0.03); hiTint = vec3(0.03); stSat = 0.42; stCon = 34.0; }
    if (st == 7) { shTint = vec3(-0.06, -0.02, 0.16); hiTint = vec3(0.14, -0.04, 0.10); stSat = 1.28; stCon = 20.0; }
    float ls = lookStrength * 0.01;
    c *= exp2(subjExposure);
    c = b_temp(c, subjTemp, subjTint);
    c = gx_contrast(c, subjContrast * 0.01 + stCon * 0.01 * ls);
    c = gx_sat(c, mix(1.0, subjSaturation * 0.01 * stSat, ls));
    // subject/background separation: warm skin, cool the rest
    float skin = b_skin(c, 26.0, 42.0, 10.0, 82.0);
    float sep = subjSeparation * 0.01 * ls;
    c *= mix(vec3(1.0) + vec3(-0.05, 0.01, 0.07) * sep,
             vec3(1.0) + vec3(0.09, 0.02, -0.05) * sep, skin);
    c = mix(c, gx_sat(c, 1.0 + 0.16 * sep), skin);
    c = b_wheels(c, shadowColor, shadowStrength * ls, shadowLevel,
                 midtoneColor, midtoneStrength * ls, midtoneLevel,
                 highlightColor, highlightStrength * ls, highlightLevel,
                 wheelBalance);
    float lum = pow(b01(fx_luma(c)), 0.4545);
    c += (shTint * (1.0 - smoothstep(0.0, 0.55, lum))
        + hiTint * smoothstep(0.45, 1.0, lum)) * 0.16 * ls;
    c = b_filmcurve(c, curveContrast * ls, curveToe, curveShoulder,
                    fadeBlacks + stFade * ls);
    c = b_sat_luma(c, shadowSat, highlightSat);
    // gradient filter + haze
    vec2 gd = fx_dir(gradAngle);
    float gp = dot(uv - 0.5, gd) + 0.5;
    float gm = smoothstep(gradPosition * 0.01, gradPosition * 0.01 - 0.45, gp);
    c = mix(c, c * (0.35 + gradColor.rgb * 1.9), gradAmount * 0.01 * gm);
    float hazeM = hazeAmount * 0.01 * (1.0 - smoothstep(0.1, 0.85, lum));
    c = mix(c, hazeColor.rgb * 1.4, hazeM * 0.55);
    // diffusion (bright blur from pass 1, screen-like)
    vec3 diff = fx_straight(textureLod(fxa, uv, 0.0)).rgb;
    diff = b_temp(diff, diffusionWarmth, 0.0);
    float dk = diffusion * 0.01;
    c = c + diff * dk * 0.85 + (1.0 - exp(-diff * 2.2)) * dk * 0.16;
    c = b_vig(c, uv, lensVignette, vignetteSize, vignetteFeather, vignetteCenter);
    if (sharpenAmt > 0.1) {
        vec3 blurS = fx_straight(fx_blur_src(uv, sharpenRadius, 12)).rgb;
        c = max(c + (orig.rgb - blurS) * sharpenAmt * 0.01, vec3(0.0));
    }
    c = b_grain(c, uv, grainAmount, grainSize, grainColor, grainSeed, 1.0,
                vec3(0.85, 1.0, 0.55));
    return fx_out(gx_finish(vec4(c, alpha), orig, uv));
}
"""
looks_presets = [
    ("Blockbuster Teal", {"lookStyle": 4, "diffusion": 22, "lensVignette": 48, "grainAmount": 10}),
    ("Warm Drama", {"lookStyle": 1, "subjTemp": 28, "diffusion": 45, "lensVignette": 34}),
    ("Noir Silver", {"lookStyle": 2, "subjContrast": 34, "grainAmount": 34, "lensVignette": 62, "diffusion": 14}),
    ("Vintage Print", {"lookStyle": 3, "fadeBlacks": 26, "grainAmount": 30, "diffusion": 26}),
    ("Pastel Dream", {"lookStyle": 5, "diffusion": 68, "diffusionSize": 52, "subjContrast": -6, "lensVignette": 18}),
    ("Bleach Bypass", {"lookStyle": 6, "subjContrast": 30, "grainAmount": 24, "sharpenAmt": 40}),
    ("Neon Night", {"lookStyle": 7, "hazeAmount": 26, "diffusion": 42, "chromaAberr": 5.0}),
    ("Soft Beauty", {"lookStyle": 5, "diffusion": 80, "edgeSoftness": 26, "subjSaturation": 104, "grainAmount": 5}),
    ("Gritty Doc", {"lookStyle": 0, "grainAmount": 46, "grainSize": 2.4, "subjContrast": 26, "diffusion": 8}),
    ("Golden Hour", {"lookStyle": 1, "gradAmount": 42, "gradColor": "#b06a2e", "subjTemp": 36, "hazeAmount": 20}),
    ("Cold Thriller", {"lookStyle": 0, "subjTemp": -34, "shadowStrength": 62, "subjSaturation": 88, "lensVignette": 56}),
    ("Clean Commercial", {"lookStyle": 0, "lookStrength": 42, "diffusion": 16, "grainAmount": 3, "sharpenAmt": 38, "lensVignette": 16}),
    ("Faded Memory", {"lookStyle": 3, "fadeBlacks": 38, "diffusion": 52, "edgeSoftness": 22, "grainAmount": 22}),
]

# ============================ COLORISTA ===================================
colorista_params = [
    F("strength", "Colorista Strength (%)", 100, 0, 100),
    F("exposure", "Exposure (stops)", 0.08, -3, 3),
    F("temperature", "Temperature", 6, -100, 100),
    F("tint", "Tint", 0, -100, 100),
    F("contrast", "Contrast (%)", 14, -100, 100),
    F("contrastPivot", "Contrast Pivot", 0.18, 0.03, 0.8),
    F("highlightRecovery", "Highlight Recovery (%)", 22, 0, 100),
    F("highlightBoost", "Highlight Boost (%)", 0, 0, 100),
    C("shadowColor", "3-Way: Shadow Color", "#4a4a4a"),
    F("shadowStrength", "3-Way: Shadow Strength (%)", 18, 0, 100),
    F("shadowLevel", "3-Way: Shadow Level (%)", -3, -100, 100),
    C("midtoneColor", "3-Way: Midtone Color", "#6b5a48"),
    F("midtoneStrength", "3-Way: Midtone Strength (%)", 12, 0, 100),
    F("midtoneLevel", "3-Way: Midtone Level (%)", 1, -100, 100),
    C("highlightColor", "3-Way: Highlight Color", "#8a7a5f"),
    F("highlightStrength", "3-Way: Highlight Strength (%)", 14, 0, 100),
    F("highlightLevel", "3-Way: Highlight Level (%)", 2, -100, 100),
    F("wheelBalance", "3-Way: Balance", 0, -100, 100),
    F("hueShift", "Hue Shift (deg)", 0, -180, 180),
    F("saturation", "Saturation (%)", 108, 0, 300),
    F("vibrance", "Vibrance (%)", 22, -100, 100),
    F("hslRedHue", "HSL Reds: Hue (deg)", 0, -60, 60),
    F("hslRedSat", "HSL Reds: Saturation (%)", 108, 0, 300),
    F("hslYellowHue", "HSL Yellows: Hue (deg)", 0, -60, 60),
    F("hslYellowSat", "HSL Yellows: Saturation (%)", 100, 0, 300),
    F("hslGreenHue", "HSL Greens: Hue (deg)", 0, -60, 60),
    F("hslGreenSat", "HSL Greens: Saturation (%)", 96, 0, 300),
    F("hslBlueHue", "HSL Blues: Hue (deg)", 0, -60, 60),
    F("hslBlueSat", "HSL Blues: Saturation (%)", 104, 0, 300),
    B("keyEnable", "Key: Enable Secondary", False),
    C("keyColor", "Key: Sample Color", "#b07050"),
    F("keyHueRange", "Key: Hue Range (deg)", 34, 1, 180),
    F("keySatRange", "Key: Saturation Range (%)", 52, 1, 100),
    F("keyLumRange", "Key: Luminance Range (%)", 62, 1, 100),
    F("keySoftness", "Key: Softness (%)", 42, 0, 100),
    B("keyInvert", "Key: Invert Matte", False),
    E("keyMode", "Key: Mode", ["Apply Correction", "Cut Out", "Show Key"], 0),
    F("keyExposure", "Key: Exposure (stops)", 0.25, -3, 3),
    F("keyTemperature", "Key: Temperature", 14, -100, 100),
    F("keySaturation", "Key: Saturation (%)", 118, 0, 300),
    F("keyHueShift", "Key: Hue Shift (deg)", 0, -90, 90),
    F("shadowRegions", "Structure: Shadow Regions (%)", 8, -100, 100),
    F("highlightRegions", "Structure: Highlight Regions (%)", 6, -100, 100),
    F("pop", "Structure: Pop (%)", 28, -100, 100),
    F("popRadius", "Structure: Pop Radius (px)", 20, 2, 90),
    F("vignette", "Structure: Vignette (%)", 22, -100, 100),
    F("vignetteSize", "Structure: Vignette Size (%)", 58, 0, 100),
    F("vignetteFeather", "Structure: Vignette Feather (%)", 66, 1, 100),
    B("skinOverlay", "Show Skin Overlay", False),
    F("skinProtect", "Skin Protect (%)", 34, 0, 100),
    F("curveToe", "Tone Curve: Toe (%)", 14, 0, 100),
    F("curveShoulder", "Tone Curve: Shoulder (%)", 24, 0, 100),
] + FINISH

colorista_p1 = r"""
vec4 aurea_main(vec2 uv){ return fx_blur_src(uv, popRadius, 24); }
"""
colorista_final = r"""
vec4 aurea_main(vec2 uv){
    vec4 orig = fx_straight(fx_src(uv));
    vec3 c = orig.rgb;
    c *= exp2(exposure);
    c = b_temp(c, temperature, tint);
    c = b_contrast_pivot(c, contrast, contrastPivot);
    float lum = pow(b01(fx_luma(c)), 0.4545);
    // highlight recovery / boost, region controls
    c = c / (1.0 + highlightRecovery * 0.01 * smoothstep(0.55, 1.0, lum)
             * max(c - 0.5, vec3(0.0)) * 1.8);
    c *= 1.0 + highlightBoost * 0.004 * smoothstep(0.6, 1.0, lum);
    c *= 1.0 + shadowRegions * 0.0035 * (1.0 - smoothstep(0.0, 0.5, lum));
    c *= 1.0 + highlightRegions * 0.0035 * smoothstep(0.5, 1.0, lum);
    c = b_wheels(c, shadowColor, shadowStrength, shadowLevel,
                 midtoneColor, midtoneStrength, midtoneLevel,
                 highlightColor, highlightStrength, highlightLevel, wheelBalance);
    c = gx_hue(c, hueShift);
    vec3 hsv0 = fx_rgb2hsv(max(c, vec3(0.0)));
    float vib = 1.0 + vibrance * 0.01 * (1.0 - hsv0.y);
    c = gx_sat(c, saturation * 0.01 * vib);
    c = b_hsl_range(c, 0.0, 62.0, hslRedHue, hslRedSat, 100.0);
    c = b_hsl_range(c, 55.0, 58.0, hslYellowHue, hslYellowSat, 100.0);
    c = b_hsl_range(c, 125.0, 72.0, hslGreenHue, hslGreenSat, 100.0);
    c = b_hsl_range(c, 222.0, 76.0, hslBlueHue, hslBlueSat, 100.0);
    // skin protection: pull skin hues back toward original warmth
    float skin = b_skin(orig.rgb, 26.0, 42.0, 10.0, 82.0);
    c = mix(c, b_temp(c, 6.0, 0.0) * vec3(1.03, 1.0, 0.97),
            skin * skinProtect * 0.01);
    c = b_filmcurve(c, 0.0, curveToe, curveShoulder, 0.0);
    // pop = local contrast vs blurred pass (negative softens)
    vec3 blurC = fx_straight(textureLod(fxa, uv, 0.0)).rgb;
    float popK = pop * 0.01;
    vec3 detail = c - blurC;
    c = max(c + detail * popK * 0.9
            + (vec3(fx_luma(detail)) ) * popK * 0.35, vec3(0.0));
    if (pop < 0.0) c = mix(c, blurC, -popK * 0.45);
    c = b_vig(c, uv, vignette, vignetteSize, vignetteFeather, vec2(0.5));
    float alpha = orig.a;
    // secondary key
    float km = 0.0;
    if (keyEnable > 0.5) {
        km = b_keymask(orig.rgb, keyColor, keyHueRange, keySatRange,
                       keyLumRange, keySoftness);
        if (keyInvert > 0.5) km = 1.0 - km;
        int kmode = int(floor(keyMode + 0.5));
        if (kmode == 2) {
            c = vec3(km * 0.85);
        } else if (kmode == 1) {
            alpha = orig.a * km;
        } else {
            vec3 kc = b_temp(c * exp2(keyExposure), keyTemperature, 0.0);
            kc = gx_sat(gx_hue(kc, keyHueShift), keySaturation * 0.01);
            c = mix(c, kc, km);
        }
    }
    if (skinOverlay > 0.5) {
        vec2 cell = floor(fx_px(uv) / 9.0);
        float hatch = step(0.5, fract((cell.x + cell.y) * 0.5));
        c = mix(c, vec3(0.9, 0.25, 0.75), skin * (0.25 + 0.45 * hatch));
    }
    c = mix(orig.rgb, c, strength * 0.01);
    return fx_out(gx_finish(vec4(c, alpha), orig, uv));
}
"""
colorista_presets = [
    ("Balanced Primary", {"exposure": 0.15, "contrast": 18, "saturation": 112, "pop": 34}),
    ("Warm Skin Key", {"keyEnable": True, "keyExposure": 0.35, "keyTemperature": 22, "skinProtect": 55}),
    ("Cool Shadows", {"shadowColor": "#2e4d63", "shadowStrength": 52, "temperature": -14}),
    ("Golden Highlights", {"highlightColor": "#b98d4f", "highlightStrength": 48, "temperature": 18}),
    ("Teal Orange", {"shadowColor": "#1f5566", "shadowStrength": 58, "highlightColor": "#c07a3a", "highlightStrength": 44, "saturation": 118}),
    ("Soft Portrait", {"pop": -32, "contrast": 4, "vignette": 34, "skinProtect": 70}),
    ("Punchy Landscape", {"pop": 58, "vibrance": 44, "hslGreenSat": 132, "hslBlueSat": 128}),
    ("Faded Matte", {"contrast": -18, "shadowLevel": 26, "saturation": 84, "curveToe": 44}),
    ("Noir Grade", {"saturation": 8, "contrast": 38, "pop": 44, "vignette": 52}),
    ("Recover Highlights", {"highlightRecovery": 78, "exposure": -0.3, "highlightRegions": -24}),
    ("Lift Shadows", {"shadowRegions": 52, "shadowLevel": 18, "contrast": 6}),
    ("Vivid Product", {"saturation": 132, "vibrance": 30, "pop": 46, "sharpenAmtDummy": 0} if False else {"saturation": 132, "vibrance": 30, "pop": 46}),
    ("Key Show Matte", {"keyEnable": True, "keyMode": 2, "keySoftness": 24}),
]

# =============================== COSMO ====================================
cosmo_params = [
    E("showSelection", "Skin Selection: Show", ["Off", "Overlay", "Matte"], 0),
    C("skinSample", "Skin Selection: Skin Sample", "#c68863"),
    F("selectionOffset", "Skin Selection: Offset (deg)", 0, -60, 60),
    F("selectionTolerance", "Skin Selection: Tolerance (%)", 52, 0, 100),
    F("selectionSoftness", "Skin Selection: Softness (%)", 44, 0, 100),
    F("selectionSatRange", "Skin Selection: Saturation Range (%)", 68, 0, 100),
    F("selectionLumRange", "Skin Selection: Luminance Range (%)", 74, 0, 100),
    F("skinSmooth", "Skin Smoothing: Skin Smooth (%)", 56, 0, 100),
    F("smoothRadius", "Skin Smoothing: Radius (px)", 15, 2, 60),
    F("preserveDetail", "Skin Smoothing: Preserve Detail (%)", 56, 0, 100),
    F("detailSize", "Skin Smoothing: Detail Size (px)", 2.6, 0.6, 10),
    F("preserveContrast", "Skin Smoothing: Preserve Contrast (%)", 42, 0, 100),
    F("sharpenTexture", "Skin Smoothing: Sharpen Texture (%)", 26, 0, 200),
    F("restoreNoise", "Skin Smoothing: Restore Noise (%)", 18, 0, 100),
    F("blemishRemoval", "Blemish Removal (%)", 42, 0, 100),
    F("wrinkleSoftening", "Wrinkle Softening (%)", 38, 0, 100),
    F("shineRemoval", "Shine Removal (%)", 36, 0, 100),
    F("shineThreshold", "Shine Threshold (%)", 58, 0, 100),
    F("autoColorCorrect", "Skin Color: Auto Correct (%)", 42, 0, 100),
    F("skinYellowPink", "Skin Color: Yellow/Pink", 4, -100, 100),
    F("skinColorUnify", "Skin Color: Unify (%)", 36, 0, 100),
    F("skinExposure", "Skin Color: Exposure (stops)", 0.05, -2, 2),
    F("skinWarmth", "Skin Color: Warmth", 8, -100, 100),
    F("skinSaturation", "Skin Color: Saturation (%)", 104, 0, 250),
    F("rednessReduction", "Skin Color: Redness Reduction (%)", 30, 0, 100),
    F("blotchReduction", "Skin Color: Blotch Reduction (%)", 36, 0, 100),
    F("edgeProtect", "Edge Protect (%)", 62, 0, 100),
    F("lipProtect", "Lip Protect (%)", 58, 0, 100),
    F("eyeDetail", "Eye Detail (%)", 42, 0, 100),
    F("beautyGlow", "Beauty Glow (%)", 14, 0, 100),
    F("glowSize", "Beauty Glow Size (px)", 34, 4, 140),
    E("quality", "Quality", ["Fast", "Medium", "High", "Ultra"], 2),
    F("strength", "Strength (%)", 86, 0, 100),
    F("overallExposure", "Overall Exposure (stops)", 0, -2, 2),
    F("overallSaturation", "Overall Saturation (%)", 102, 0, 250),
    F("vignette", "Vignette (%)", 12, -100, 100),
    F("vignetteSize", "Vignette Size (%)", 60, 0, 100),
    F("vignetteFeather", "Vignette Feather (%)", 70, 1, 100),
    F("grainRestoreAmt", "Grain Restore Amount (%)", 10, 0, 100),
    F("grainSeed", "Grain Seed", 5, 0, 999),
] + FINISH

cosmo_p1 = r"""
vec4 aurea_main(vec2 uv){
    float sigma = mix(0.06, 0.30, selectionTolerance * 0.01);
    vec4 bil = b_bilateral(uv, smoothRadius, sigma);
    vec4 wide = fx_blur_src(uv, smoothRadius * 1.7, gx_taps(quality));
    return mix(bil, wide, 0.35);
}
"""
cosmo_final = r"""
vec4 aurea_main(vec2 uv){
    vec4 orig = fx_straight(fx_src(uv));
    vec3 low = fx_straight(textureLod(fxa, uv, 0.0)).rgb;
    vec3 mid = fx_straight(fx_blur_src(uv, detailSize * 3.2, 16)).rgb;
    vec3 fine = fx_straight(fx_blur_src(uv, detailSize, 12)).rgb;
    // skin mask: sample colour key + generic skin locus
    vec3 sampleHsv = fx_rgb2hsv(max(skinSample.rgb, vec3(0.0)));
    float hueDeg = sampleHsv.x * 360.0 + selectionOffset;
    float hueRange = mix(16.0, 64.0, selectionTolerance * 0.01);
    float mask = b_skin(orig.rgb, hueDeg, hueRange,
                        100.0 - selectionSatRange, 30.0 + selectionSatRange);
    float keyM = b_keymask(orig.rgb, skinSample, hueRange,
                           selectionSatRange, selectionLumRange,
                           selectionSoftness);
    mask = b01(max(mask * 0.85, keyM) * (0.55 + selectionSoftness * 0.009));
    // protect lips (saturated red) and strong edges (eyes/hair)
    vec3 hsv = fx_rgb2hsv(max(orig.rgb, vec3(0.0)));
    float lip = (1.0 - smoothstep(0.05, 0.13, b_huedist(hsv.x, 0.985)))
              * smoothstep(0.38, 0.62, hsv.y);
    float edge = b01(length(orig.rgb - mid) * 3.2);
    mask *= 1.0 - lip * lipProtect * 0.01;
    mask *= 1.0 - edge * edgeProtect * 0.008;
    // frequency separation: smooth low, keep scaled detail bands
    vec3 detailFine = orig.rgb - fine;
    vec3 detailMid = fine - mid;
    vec3 smoothBase = low;
    // blemish: clamp deviation from low-frequency base
    vec3 dev = orig.rgb - low;
    float devAmt = length(dev);
    vec3 blemishFixed = low + dev * (1.0 - blemishRemoval * 0.01
                        * smoothstep(0.03, 0.16, devAmt));
    smoothBase = mix(smoothBase, blemishFixed, 0.65);
    // blotch: unify low-frequency chroma toward wide blur
    vec3 lowChroma = smoothBase - vec3(fx_luma(smoothBase));
    smoothBase = vec3(fx_luma(smoothBase))
               + lowChroma * (1.0 - blotchReduction * 0.005)
               + (mid - vec3(fx_luma(mid))) * blotchReduction * 0.005;
    vec3 skinCol = smoothBase
        + detailFine * (preserveDetail * 0.01)
        + detailMid * (1.0 - wrinkleSoftening * 0.008)
        + detailFine * eyeDetail * 0.004 * edge;
    // preserve contrast: restore low-frequency luminance contour
    float lumOrig = fx_luma(mid); float lumSkin = fx_luma(skinCol);
    skinCol *= mix(1.0, lumOrig / max(lumSkin, 0.004),
                   preserveContrast * 0.01 * 0.7);
    // shine removal: compress skin highlights toward base
    float shine = smoothstep(shineThreshold * 0.01, 1.0,
                             pow(b01(fx_luma(orig.rgb)), 0.4545));
    skinCol = mix(skinCol, skinCol * 0.82 + low * 0.18,
                  shine * shineRemoval * 0.01);
    // skin colour: unify hue toward sample, yellow/pink, redness
    float unify = skinColorUnify * 0.01;
    vec3 skinHsv = fx_rgb2hsv(max(skinCol, vec3(0.0)));
    float dh = fract(sampleHsv.x - skinHsv.x + 0.5) - 0.5;
    skinHsv.x = fract(skinHsv.x + dh * unify * 0.55
                      + skinYellowPink * 0.00045);
    skinHsv.y = b01(skinHsv.y * mix(1.0, sampleHsv.y
                    / max(skinHsv.y, 0.02), unify * 0.35));
    skinCol = fx_hsv2rgb(skinHsv);
    skinCol = b_temp(skinCol * exp2(skinExposure), skinWarmth, 0.0);
    skinCol = gx_sat(skinCol, skinSaturation * 0.01);
    skinCol.r = mix(skinCol.r, (skinCol.g + skinCol.b) * 0.62,
                    rednessReduction * 0.01 * 0.35
                    * smoothstep(0.0, 0.25, skinCol.r - skinCol.g));
    // auto correct: nudge skin toward pleasing locus
    skinCol = mix(skinCol, b_temp(skinCol, 5.0, -4.0),
                  autoColorCorrect * 0.01 * 0.6);
    float k = mask * skinSmooth * 0.01 * strength * 0.01;
    vec3 c = mix(orig.rgb, max(skinCol, vec3(0.0)), b01(k * 1.25));
    // sharpen texture + restore noise/grain inside skin
    c = max(c + detailFine * sharpenTexture * 0.01 * mask, vec3(0.0));
    float nz = fx_hash(floor(fx_px(uv)) + grainSeed * 19.7
                       + floor(aurea.time.y) * 0.41) - 0.5;
    c += vec3(nz) * (restoreNoise * 0.0016 + grainRestoreAmt * 0.0012) * mask;
    if (beautyGlow > 0.1) {
        vec3 glow = fx_straight(fx_blur_src(uv, glowSize, 20)).rgb;
        c += glow * gx_softknee(fx_luma(glow), 0.22, 0.55)
             * beautyGlow * 0.01 * 0.55;
    }
    c *= exp2(overallExposure);
    c = gx_sat(c, overallSaturation * 0.01);
    c = b_vig(c, uv, vignette, vignetteSize, vignetteFeather, vec2(0.5));
    int view = int(floor(showSelection + 0.5));
    if (view == 1) {
        vec2 cell = floor(fx_px(uv) / 9.0);
        float hatch = step(0.5, fract((cell.x + cell.y) * 0.5));
        c = mix(c, vec3(0.2, 0.9, 0.4), mask * (0.2 + 0.4 * hatch));
    } else if (view == 2) {
        c = vec3(mask * 0.85);
    }
    return fx_out(gx_finish(vec4(c, orig.a), orig, uv));
}
"""
cosmo_presets = [
    ("Natural Retouch", {"skinSmooth": 42, "preserveDetail": 68, "strength": 74}),
    ("Glamour Close-Up", {"skinSmooth": 74, "beautyGlow": 30, "shineRemoval": 52, "strength": 94}),
    ("Age Softening", {"wrinkleSoftening": 66, "skinSmooth": 64, "preserveDetail": 44}),
    ("Blemish Cleanup", {"blemishRemoval": 82, "blotchReduction": 58, "skinSmooth": 48}),
    ("Shine Control", {"shineRemoval": 78, "shineThreshold": 42, "skinSmooth": 40}),
    ("Rosy Glow", {"skinYellowPink": 34, "skinWarmth": 18, "skinSaturation": 118, "beautyGlow": 24}),
    ("Cool Neutral Skin", {"skinYellowPink": -26, "skinWarmth": -14, "rednessReduction": 56}),
    ("Deep Skin Tone", {"skinSample": "#7a4a30", "selectionTolerance": 60, "skinExposure": 0.12}),
    ("Fair Skin Tone", {"skinSample": "#e0b294", "selectionTolerance": 46, "rednessReduction": 48}),
    ("Broadcast Matte", {"skinSmooth": 58, "shineRemoval": 64, "restoreNoise": 26, "strength": 82}),
    ("Show Selection", {"showSelection": 1, "selectionTolerance": 58}),
    ("Selection Matte", {"showSelection": 2}),
    ("Subtle Polish", {"skinSmooth": 30, "strength": 58, "preserveDetail": 76, "beautyGlow": 8}),
]

# ================================ MOJO ====================================
mojo_params = [
    E("myFootageIs", "My Footage Is", ["Video", "Flat", "Pro", "Log"], 0),
    F("mojo", "Mojo (%)", 72, 0, 100),
    F("mojoTint", "Mojo Tint", 16, -100, 100),
    F("punchIt", "Punch It (%)", 36, -100, 100),
    F("bleachIt", "Bleach It (%)", -12, -100, 100),
    F("fadeIt", "Fade It (%)", 8, 0, 100),
    F("blueSqueeze", "Blue Squeeze (%)", 42, 0, 100),
    F("skinSqueeze", "Skin Squeeze (%)", 46, 0, 100),
    F("protectSkin", "Protect Skin (%)", 78, 0, 100),
    F("skinPop", "Skin Pop (%)", 36, 0, 100),
    F("backgroundCool", "Background Cool (%)", 56, 0, 100),
    F("highlightWarm", "Highlight Warm (%)", 46, 0, 100),
    F("shadowCool", "Shadow Cool (%)", 60, 0, 100),
    F("tealHue", "Teal Hue (deg)", 192, 140, 260),
    F("orangeHue", "Orange Hue (deg)", 32, 0, 70),
    F("hueSeparation", "Hue Separation (%)", 44, 0, 100),
    F("exposure", "Corrections: Exposure (stops)", 0.05, -3, 3),
    F("coolWarm", "Corrections: Cool/Warm", 6, -100, 100),
    F("greenMagenta", "Corrections: Green/Magenta", 0, -100, 100),
    F("skinYellowPink", "Corrections: Skin Yellow/Pink", 4, -100, 100),
    B("showSkinOverlay", "Show Skin Overlay", False),
    F("strength", "Strength (%)", 92, 0, 100),
    F("vignette", "Vignette (%)", 30, -100, 100),
    F("vignetteSize", "Vignette Size (%)", 56, 0, 100),
    F("vignetteFeather", "Vignette Feather (%)", 64, 1, 100),
    F("saturation", "Saturation (%)", 108, 0, 300),
    F("contrastCurve", "Contrast Curve (%)", 18, -100, 100),
    F("blackPoint", "Black Point (%)", -4, -100, 100),
    F("whitePoint", "White Point (%)", 4, -100, 100),
    F("highlightRoll", "Highlight Roll-Off (%)", 34, 0, 100),
    F("shadowLift", "Shadow Lift (%)", 4, -100, 100),
    F("skinSaturation", "Skin Saturation (%)", 112, 0, 250),
    F("skinExposure", "Skin Exposure (stops)", 0.06, -2, 2),
    F("backgroundSat", "Background Saturation (%)", 92, 0, 250),
    F("backgroundExposure", "Background Exposure (stops)", -0.08, -2, 2),
    F("grainAmount", "Grain (%)", 10, 0, 100),
    F("grainSize", "Grain Size (px)", 1.5, 0.4, 8),
    F("grainSeed", "Grain Seed", 9, 0, 999),
    F("sharpenAmt", "Sharpen (%)", 18, 0, 200),
    F("diffusion", "Diffusion (%)", 12, 0, 100),
    F("diffusionSize", "Diffusion Size (px)", 26, 2, 140),
] + FINISH

mojo_final = r"""
vec4 aurea_main(vec2 uv){
    vec4 orig = fx_straight(fx_src(uv));
    vec3 c = orig.rgb * exp2(exposure);
    int foot = int(floor(myFootageIs + 0.5));
    if (foot == 1) c = gx_contrast(c, 0.22);
    if (foot == 2) c = gx_contrast(c, 0.34);
    if (foot == 3) { c = pow(max(c, vec3(0.0)), vec3(1.55)) * 1.5;
                     c = gx_contrast(c, 0.28); }
    c = b_temp(c, coolWarm, greenMagenta);
    float skin = b_skin(c, 26.0, 44.0, 9.0, 84.0);
    float lum = pow(b01(fx_luma(c)), 0.4545);
    float m = mojo * 0.01;
    // hue separation: non-skin hues rotate toward teal, skin toward orange
    vec3 hsv = fx_rgb2hsv(max(c, vec3(0.0)));
    float satW = smoothstep(0.04, 0.22, hsv.y);
    float tealTarget = (tealHue + mojoTint * 0.45) / 360.0;
    float dTeal = fract(tealTarget - hsv.x + 0.5) - 0.5;
    float dOrange = fract(orangeHue / 360.0 - hsv.x + 0.5) - 0.5;
    float bgW = (1.0 - skin * protectSkin * 0.01) * satW;
    hsv.x = fract(hsv.x + dTeal * hueSeparation * 0.01 * m * bgW * 0.55
                        + dOrange * hueSeparation * 0.01 * m * skin * 0.5);
    // blue squeeze / skin squeeze: compress hue variance in those ranges
    float blueM = 1.0 - smoothstep(0.06, 0.16, b_huedist(hsv.x, tealTarget));
    hsv.x = fract(hsv.x + (fract(tealTarget - hsv.x + 0.5) - 0.5)
                  * blueSqueeze * 0.01 * blueM * 0.6);
    hsv.x = fract(hsv.x + (fract(orangeHue / 360.0 - hsv.x + 0.5) - 0.5)
                  * skinSqueeze * 0.01 * skin * 0.55
                  + skinYellowPink * 0.0004 * skin);
    hsv.y = b01(hsv.y * mix(1.0, skinSaturation * 0.01, skin)
                      * mix(1.0, backgroundSat * 0.01, (1.0 - skin) * 0.8));
    c = fx_hsv2rgb(hsv);
    // split tone: cool shadows/background, warm highlights/skin
    vec3 tealVec = fx_hsv2rgb(vec3(fract(tealTarget), 0.72, 0.55));
    vec3 orangeVec = fx_hsv2rgb(vec3(orangeHue / 360.0, 0.72, 0.62));
    float shW = (1.0 - smoothstep(0.0, 0.62, lum)) * shadowCool * 0.01;
    float hiW = smoothstep(0.38, 1.0, lum) * highlightWarm * 0.01;
    float bgCoolW = (1.0 - skin) * backgroundCool * 0.01;
    c += (tealVec - vec3(fx_luma(tealVec))) * (shW * 0.34 + bgCoolW * 0.13) * m;
    c += (orangeVec - vec3(fx_luma(orangeVec)))
         * (hiW * 0.30 + skin * skinPop * 0.01 * 0.16) * m;
    c *= exp2(skinExposure * skin + backgroundExposure * (1.0 - skin));
    c = gx_contrast(c, contrastCurve * 0.01 + punchIt * 0.006);
    c = gx_sat(c, saturation * 0.01 * (1.0 - bleachIt * 0.008)
                  * (1.0 + punchIt * 0.002));
    c = b_filmcurve(c, 0.0, shadowLift + fadeIt * 0.6, highlightRoll, fadeIt);
    c = c * (1.0 + whitePoint * 0.003) + vec3(blackPoint * 0.0012);
    c = max(c, vec3(0.0));
    if (diffusion > 0.1) {
        vec3 diff = fx_straight(fx_blur_src(uv, diffusionSize, 20)).rgb;
        c += diff * gx_softknee(fx_luma(diff), 0.28, 0.5)
             * diffusion * 0.01 * 0.6;
    }
    if (sharpenAmt > 0.1) {
        vec3 blurS = fx_straight(fx_blur_src(uv, 2.0, 12)).rgb;
        c = max(c + (orig.rgb - blurS) * sharpenAmt * 0.01, vec3(0.0));
    }
    c = b_vig(c, uv, vignette, vignetteSize, vignetteFeather, vec2(0.5));
    c = b_grain(c, uv, grainAmount, grainSize, 18.0, grainSeed, 1.0,
                vec3(0.9, 1.0, 0.5));
    c = mix(orig.rgb, c, strength * 0.01);
    if (showSkinOverlay > 0.5) {
        vec2 cell = floor(fx_px(uv) / 9.0);
        float hatch = step(0.5, fract((cell.x + cell.y) * 0.5));
        c = mix(c, vec3(0.95, 0.55, 0.15), skin * (0.2 + 0.45 * hatch));
    }
    return fx_out(gx_finish(vec4(c, orig.a), orig, uv));
}
"""
mojo_presets = [
    ("Blockbuster", {"mojo": 88, "punchIt": 48, "vignette": 40, "saturation": 116}),
    ("Subtle Mojo", {"mojo": 42, "strength": 72, "punchIt": 18, "vignette": 16}),
    ("Teal Deep", {"mojoTint": 42, "shadowCool": 84, "backgroundCool": 78, "tealHue": 205}),
    ("Emerald Shadows", {"mojoTint": 72, "tealHue": 158, "shadowCool": 70}),
    ("Warm Skin Pop", {"skinPop": 72, "skinSaturation": 128, "highlightWarm": 64}),
    ("Bleached War", {"bleachIt": 52, "punchIt": 56, "fadeIt": 18, "grainAmount": 26}),
    ("Faded Indie", {"fadeIt": 42, "mojo": 48, "saturation": 88, "grainAmount": 22}),
    ("Log Footage", {"myFootageIs": 3, "mojo": 76, "exposure": 0.2}),
    ("Flat Footage", {"myFootageIs": 1, "contrastCurve": 26}),
    ("Night City", {"mojo": 80, "backgroundExposure": -0.3, "vignette": 52, "diffusion": 26}),
    ("Golden Blockbuster", {"coolWarm": 26, "highlightWarm": 72, "orangeHue": 38}),
    ("Skin Overlay Check", {"showSkinOverlay": True}),
    ("Max Separation", {"hueSeparation": 78, "protectSkin": 92, "backgroundCool": 82, "skinPop": 58}),
]

# ============================= DENOISER ===================================
denoise_params = [
    F("reduceNoise", "Reduce Noise (%)", 62, 0, 100),
    F("smoothColors", "Smooth Colors (%)", 58, 0, 100),
    F("preserveDetails", "Preserve Details (%)", 56, 0, 100),
    F("sharpenAmt", "Sharpen: Amount (%)", 34, 0, 200),
    F("sharpenRadius", "Sharpen: Radius (px)", 2.4, 0.5, 14),
    F("noiseLevel", "Noise Level Estimate (%)", 50, 0, 100),
    F("lumaReduction", "Luma Reduction (%)", 62, 0, 100),
    F("chromaReduction", "Chroma Reduction (%)", 68, 0, 100),
    F("temporalAmt", "Temporal Reduction (%)", 54, 0, 100),
    F("motionSensitivity", "Motion Sensitivity (%)", 52, 0, 100),
    F("motionSearch", "Motion Search (px)", 7, 0, 28),
    F("detailSize", "Detail Size (px)", 2.2, 0.6, 10),
    F("edgeProtect", "Edge Protect (%)", 66, 0, 100),
    F("shadowDenoise", "Shadow Denoise (%)", 70, 0, 100),
    F("highlightDenoise", "Highlight Denoise (%)", 34, 0, 100),
    F("bandingSmooth", "Banding Smoothing (%)", 30, 0, 100),
    F("compressionCleanup", "Compression Cleanup (%)", 36, 0, 100),
    F("blockSize", "Compression Block Size (px)", 8, 2, 32),
    E("quality", "Quality", ["Fast", "Medium", "High", "Ultra"], 2),
    E("viewMode", "View", ["Result", "Noise Removed", "Detail Mask",
        "Motion Mask"], 0),
    F("strength", "Strength (%)", 92, 0, 100),
    F("grainRestore", "Grain Restore (%)", 8, 0, 100),
    F("grainSize", "Grain Size (px)", 1.4, 0.4, 8),
    F("grainSeed", "Grain Seed", 3, 0, 999),
    F("exposure", "Exposure (stops)", 0, -2, 2),
    F("saturation", "Saturation (%)", 101, 0, 250),
    F("contrast", "Contrast (%)", 4, -100, 100),
    F("blackCleanup", "Black Level Cleanup (%)", 24, 0, 100),
    F("whiteCleanup", "White Level Cleanup (%)", 12, 0, 100),
    F("redChannel", "Channel: Red Reduction (%)", 58, 0, 100),
    F("greenChannel", "Channel: Green Reduction (%)", 52, 0, 100),
    F("blueChannel", "Channel: Blue Reduction (%)", 72, 0, 100),
    F("fineScale", "Scale: Fine (%)", 66, 0, 100),
    F("mediumScale", "Scale: Medium (%)", 54, 0, 100),
    F("coarseScale", "Scale: Coarse (%)", 38, 0, 100),
    F("flickerReduce", "Flicker Reduction (%)", 34, 0, 100),
    F("detailBoost", "Detail Boost (%)", 16, 0, 100),
    F("textureProtect", "Texture Protect (%)", 48, 0, 100),
    F("skinProtect", "Skin Protect (%)", 40, 0, 100),
    F("vignette", "Vignette (%)", 0, -100, 100),
] + FINISH

denoise_p1 = r"""
vec4 aurea_main(vec2 uv){
    float sigma = mix(0.03, 0.22, noiseLevel * 0.01)
                * (0.5 + reduceNoise * 0.01);
    vec4 bil = b_bilateral(uv, 4.5, sigma);
    vec4 wide = fx_blur_src(uv, 11.0, gx_taps(quality));
    vec3 cc = fx_straight(fx_src(uv)).rgb;
    float edge = b01(length(cc - fx_straight(wide).rgb) * 3.4);
    return mix(mix(bil, wide, 0.30), fx_src(uv),
               edge * edgeProtect * 0.007);
}
"""
denoise_final = r"""
vec4 aurea_main(vec2 uv){
    vec4 orig = fx_straight(fx_src(uv));
    vec3 spatial = fx_straight(textureLod(fxa, uv, 0.0)).rgb;
    vec3 fineBlur = fx_straight(fx_blur_src(uv, detailSize, 12)).rgb;
    vec3 medBlur = fx_straight(fx_blur_src(uv, detailSize * 3.4, 12)).rgb;
    vec3 coarseBlur = fx_straight(fx_blur_src(uv, detailSize * 8.0, 14)).rgb;
    // multi-scale shrinkage: attenuate each band by its scale amount
    vec3 bandFine = orig.rgb - fineBlur;
    vec3 bandMed = fineBlur - medBlur;
    vec3 bandCoarse = medBlur - coarseBlur;
    float edge = b01(length(bandMed) * 3.0 + length(bandFine) * 1.6);
    float protect = edge * edgeProtect * 0.01
                  + b_skin(orig.rgb, 26.0, 42.0, 10.0, 82.0)
                    * skinProtect * 0.004;
    float tex = b01(length(bandFine) * 6.0) * textureProtect * 0.01;
    float shrinkFine = 1.0 - fineScale * 0.01 * reduceNoise * 0.01
                       * (1.0 - b01(protect + tex * 0.6));
    float shrinkMed = 1.0 - mediumScale * 0.01 * reduceNoise * 0.01
                      * (1.0 - protect * 0.8);
    float shrinkCoarse = 1.0 - coarseScale * 0.01 * reduceNoise * 0.01;
    vec3 c = coarseBlur + bandCoarse * shrinkCoarse
           + bandMed * shrinkMed + bandFine * shrinkFine;
    c = mix(c, spatial, 0.42 * reduceNoise * 0.01);
    // luma/chroma split: smooth chroma harder than luma
    vec3 chromaBlur = medBlur - vec3(fx_luma(medBlur));
    float lumC = fx_luma(c);
    vec3 chromaC = c - vec3(lumC);
    chromaC = mix(chromaC, chromaBlur,
                  chromaReduction * 0.01 * smoothColors * 0.01 * 1.4);
    float lumBlur = fx_luma(medBlur);
    lumC = mix(lumC, lumBlur, lumaReduction * 0.01 * reduceNoise * 0.004);
    c = vec3(lumC) + chromaC;
    // per-channel reduction toward spatial base
    vec3 chanAmt = vec3(redChannel, greenChannel, blueChannel) * 0.01;
    c = mix(c, spatial, chanAmt * reduceNoise * 0.0035);
    // tonal weighting
    float lum = pow(b01(fx_luma(orig.rgb)), 0.4545);
    float tonalK = mix(shadowDenoise, highlightDenoise,
                       smoothstep(0.1, 0.9, lum)) * 0.01;
    c = mix(orig.rgb, c, b01(0.35 + tonalK * 0.85));
    // compression cleanup: soften block-grid discontinuities
    if (compressionCleanup > 0.1) {
        vec2 cell = fract(fx_px(uv) / max(blockSize, 1.0));
        float grid = smoothstep(0.0, 0.14, min(min(cell.x, 1.0 - cell.x),
                                               min(cell.y, 1.0 - cell.y)));
        c = mix(medBlur, c, mix(1.0, grid,
                compressionCleanup * 0.01 * 0.55));
    }
    // banding: dither smooth gradients
    float dith = fx_hash(floor(fx_px(uv)) + grainSeed * 7.7) - 0.5;
    c += vec3(dith) * bandingSmooth * 0.00045;
    // temporal: motion-compensated-ish history blend (block search)
    vec3 histC = fx_straight(textureLod(aurea_history, uv, 0.0)).rgb;
    vec2 bestOff = vec2(0.0); float bestErr = 1e6;
    float search = motionSearch;
    for (int j = -1; j <= 1; ++j) {
        for (int i = -1; i <= 1; ++i) {
            vec2 off = vec2(float(i), float(j)) * search * 0.5;
            vec3 h = fx_straight(textureLod(aurea_history,
                                 uv + fx_uv(off), 0.0)).rgb;
            float err = dot(h - c, h - c);
            if (err < bestErr) { bestErr = err; bestOff = off; }
        }
    }
    vec3 histBest = fx_straight(textureLod(aurea_history,
                                uv + fx_uv(bestOff), 0.0)).rgb;
    float motion = sqrt(bestErr);
    float motionGate = 1.0 - smoothstep(0.015, 0.16,
                       motion * (1.6 - motionSensitivity * 0.012));
    float tempK = temporalAmt * 0.01 * motionGate * 0.72;
    vec3 preTemp = c;
    c = mix(c, histBest, tempK);
    // flicker: stabilise global-ish luma toward history
    float flick = (fx_luma(histBest) - fx_luma(c)) * flickerReduce * 0.01;
    c += vec3(flick * 0.5);
    // detail restore + sharpen
    vec3 detail = orig.rgb - fineBlur;
    c = max(c + detail * (preserveDetails * 0.006 + detailBoost * 0.008)
            * (0.4 + edge), vec3(0.0));
    if (sharpenAmt > 0.1) {
        vec3 blurS = fx_straight(fx_blur_src(uv, sharpenRadius, 12)).rgb;
        c = max(c + (preTemp - blurS) * sharpenAmt * 0.008, vec3(0.0));
    }
    c = c * (1.0 - blackCleanup * 0.0012) + vec3(blackCleanup * 0.0002);
    c = c / (1.0 + whiteCleanup * 0.01 * max(c - 0.75, vec3(0.0)));
    c *= exp2(exposure);
    c = gx_sat(gx_contrast(c, contrast * 0.01), saturation * 0.01);
    c = b_grain(c, uv, grainRestore, grainSize, 14.0, grainSeed, 1.0,
                vec3(0.9, 1.0, 0.5));
    c = b_vig(c, uv, vignette, 58.0, 66.0, vec2(0.5));
    c = mix(orig.rgb, c, strength * 0.01);
    int view = int(floor(viewMode + 0.5));
    if (view == 1) c = vec3(0.18) + (orig.rgb - c) * 3.0;
    if (view == 2) c = vec3(edge * 0.85);
    if (view == 3) c = mix(vec3(0.05, 0.2, 0.35), vec3(0.95, 0.3, 0.1),
                           1.0 - motionGate);
    return fx_out(gx_finish(vec4(max(c, vec3(0.0)), orig.a), orig, uv));
}
"""
denoise_presets = [
    ("One-Step Clean", {"reduceNoise": 68, "preserveDetails": 62, "sharpenAmt": 40}),
    ("High ISO Rescue", {"reduceNoise": 88, "noiseLevel": 82, "chromaReduction": 86, "temporalAmt": 68}),
    ("Gentle Polish", {"reduceNoise": 36, "preserveDetails": 74, "strength": 78}),
    ("Chroma Blotch Fix", {"smoothColors": 88, "chromaReduction": 92, "lumaReduction": 34}),
    ("Shadow Noise", {"shadowDenoise": 92, "highlightDenoise": 18, "blackCleanup": 48}),
    ("Compression Cleanup", {"compressionCleanup": 82, "bandingSmooth": 58, "reduceNoise": 54}),
    ("Temporal Heavy", {"temporalAmt": 86, "motionSensitivity": 66, "flickerReduce": 62}),
    ("Detail Keeper", {"preserveDetails": 88, "detailBoost": 42, "textureProtect": 78, "reduceNoise": 48}),
    ("Skin Friendly", {"skinProtect": 82, "reduceNoise": 58, "sharpenAmt": 22}),
    ("Ultra Quality", {"quality": 3, "reduceNoise": 76, "motionSearch": 14}),
    ("View Noise Removed", {"viewMode": 1}),
    ("View Motion Mask", {"viewMode": 3, "temporalAmt": 70}),
    ("Grain Restore Finish", {"reduceNoise": 72, "grainRestore": 34, "grainSize": 1.8}),
]

# ================================ FILM ====================================
film_params = [
    E("negativeStock", "Negative Stock", ["Daylight 50", "Tungsten 500",
        "Vintage 200", "Reversal 100", "High Speed 800", "Pastel 400",
        "Bleach Bypass", "Noir Silver", "Cross Process", "Faded Print"], 1),
    E("printStock", "Print Stock", ["Standard Print", "Warm Print",
        "Cool Print", "High Contrast Print"], 0),
    F("stockStrength", "Stock Strength (%)", 86, 0, 100),
    F("exposure", "Exposure (stops)", 0.1, -3, 3),
    F("pushPull", "Push/Pull Process (stops)", 0, -2, 2),
    F("temperature", "Color Temperature", 8, -100, 100),
    F("tint", "Tint", 0, -100, 100),
    F("contrast", "Contrast (%)", 18, -100, 100),
    F("saturation", "Saturation (%)", 104, 0, 300),
    F("vintageModern", "Vintage/Modern", 22, -100, 100),
    F("toe", "Toe (%)", 30, 0, 100),
    F("shoulder", "Shoulder (%)", 42, 0, 100),
    F("fadeBlacks", "Faded Blacks (%)", 8, 0, 100),
    F("halation", "Halation (%)", 38, 0, 100),
    F("halationSize", "Halation Size (px)", 34, 2, 180),
    F("halationThresh", "Halation Threshold (%)", 52, 0, 100),
    C("halationColor", "Halation Color", "#b03a1e"),
    F("grainAmount", "Grain (%)", 34, 0, 100),
    F("grainSize", "Grain Size (px)", 1.7, 0.4, 9),
    F("grainColor", "Grain Color (%)", 30, 0, 100),
    F("grainSharpness", "Grain Sharpness (%)", 56, 0, 100),
    B("animateGrain", "Animate Grain", True),
    F("grainSeed", "Grain Seed", 17, 0, 999),
    F("vignette", "Vignette (%)", 36, -100, 100),
    F("vignetteSize", "Vignette Size (%)", 54, 0, 100),
    F("vignetteFeather", "Vignette Feather (%)", 64, 1, 100),
    P("vignetteCenter", "Vignette Center", [0.5, 0.5]),
    F("diffusion", "Diffusion (%)", 14, 0, 100),
    F("diffusionSize", "Diffusion Size (px)", 28, 2, 140),
    F("sharpenAmt", "Sharpen (%)", 16, 0, 200),
    F("shadowTintAmt", "Shadow Tint (%)", 24, 0, 100),
    C("shadowTintColor", "Shadow Tint Color", "#2c4a5a"),
    F("highlightTintAmt", "Highlight Tint (%)", 20, 0, 100),
    C("highlightTintColor", "Highlight Tint Color", "#b98d55"),
    F("skinProtect", "Skin Protect (%)", 52, 0, 100),
    F("gateWeave", "Gate Weave (px)", 0.6, 0, 6),
    F("flicker", "Exposure Flicker (%)", 3, 0, 40),
    F("dustAmount", "Dust & Specks (%)", 4, 0, 100),
    F("scratchAmount", "Scratches (%)", 0, 0, 100),
    F("strength", "Strength (%)", 94, 0, 100),
] + FINISH

film_p1 = r"""
vec4 aurea_main(vec2 uv){
    vec4 blur = fx_blur_src(uv, halationSize, 28);
    vec4 diff = fx_blur_src(uv, diffusionSize, 16);
    return fx_bright(blur, halationThresh * 0.01 * 0.8, 0.4) * 0.75
         + fx_bright(diff, 0.22, 0.55) * 0.25;
}
"""
film_final = r"""
vec3 b_stock(vec3 c, int idx, float k){
    vec3 tintV = vec3(1.0); float sat = 1.0; float con = 0.0; float fade = 0.0;
    if (idx == 0) { tintV = vec3(1.02, 1.0, 0.96); sat = 1.08; con = 6.0; }
    if (idx == 1) { tintV = vec3(0.97, 1.0, 1.07); sat = 1.04; con = 10.0; }
    if (idx == 2) { tintV = vec3(1.07, 1.01, 0.88); sat = 0.84; con = -6.0; fade = 18.0; }
    if (idx == 3) { tintV = vec3(1.03, 1.0, 0.97); sat = 1.22; con = 24.0; }
    if (idx == 4) { tintV = vec3(0.98, 1.0, 1.04); sat = 0.92; con = 14.0; }
    if (idx == 5) { tintV = vec3(1.04, 1.0, 1.0); sat = 0.80; con = -12.0; fade = 14.0; }
    if (idx == 6) { tintV = vec3(0.99, 1.0, 1.02); sat = 0.38; con = 34.0; }
    if (idx == 7) { tintV = vec3(1.0); sat = 0.03; con = 26.0; }
    if (idx == 8) { tintV = vec3(0.94, 1.06, 0.92); sat = 1.30; con = 20.0; }
    if (idx == 9) { tintV = vec3(1.08, 1.0, 0.86); sat = 0.72; con = -10.0; fade = 30.0; }
    vec3 graded = gx_sat(gx_contrast(c * tintV, con * 0.01), sat);
    graded = graded * (1.0 - fade * 0.003) + vec3(fade * 0.0008);
    return mix(c, graded, k);
}
vec4 aurea_main(vec2 uv){
    float fr = floor(aurea.time.y);
    vec2 weave = (vec2(fx_hash(vec2(fr, 3.1)), fx_hash(vec2(fr, 7.7))) - 0.5)
               * gateWeave;
    vec2 wuv = uv + fx_uv(weave);
    vec4 orig = fx_straight(fx_src(uv));
    vec3 c = fx_straight(fx_src(wuv)).rgb;
    c *= exp2(exposure + pushPull * 0.55);
    c = b_temp(c, temperature, tint);
    int stock = int(floor(negativeStock + 0.5));
    c = b_stock(c, stock, stockStrength * 0.01);
    int printS = int(floor(printStock + 0.5));
    if (printS == 1) c = b_temp(c, 16.0, 0.0) * vec3(1.03, 1.0, 0.97);
    if (printS == 2) c = b_temp(c, -16.0, 0.0) * vec3(0.97, 1.0, 1.04);
    if (printS == 3) c = gx_contrast(c, 0.22);
    // vintage/modern: modern = orange skin / blue bg, vintage = warm flat
    float skin = b_skin(c, 26.0, 42.0, 10.0, 82.0);
    float vm = vintageModern * 0.01;
    if (vm > 0.0) {
        c *= mix(vec3(1.0 - 0.05 * vm, 1.0, 1.0 + 0.08 * vm),
                 vec3(1.0 + 0.08 * vm, 1.0 + 0.01 * vm, 1.0 - 0.05 * vm),
                 skin * (0.4 + skinProtect * 0.006));
    } else {
        c = b_temp(c, -vm * 22.0, 0.0);
        c = gx_sat(c, 1.0 + vm * 0.18);
    }
    c = gx_contrast(c, contrast * 0.01 + pushPull * 0.07);
    c = gx_sat(c, saturation * 0.01);
    c = b_filmcurve(c, 0.0, toe, shoulder, fadeBlacks);
    float lum = pow(b01(fx_luma(c)), 0.4545);
    c += b_tintvec(shadowTintColor) * shadowTintAmt * 0.0016
         * (1.0 - smoothstep(0.0, 0.55, lum));
    c += b_tintvec(highlightTintColor) * highlightTintAmt * 0.0016
         * smoothstep(0.45, 1.0, lum);
    // halation + diffusion from pass 1
    vec3 glow = fx_straight(textureLod(fxa, uv, 0.0)).rgb;
    vec3 halCol = halationColor.rgb / max(fx_luma(halationColor.rgb), 0.01);
    c += glow * halCol * halation * 0.01 * 0.55;
    c += glow * diffusion * 0.01 * 0.5;
    if (sharpenAmt > 0.1) {
        vec3 blurS = fx_straight(fx_blur_src(wuv, 2.0, 12)).rgb;
        c = max(c + (orig.rgb - blurS) * sharpenAmt * 0.008, vec3(0.0));
    }
    c = b_vig(c, uv, vignette, vignetteSize, vignetteFeather, vignetteCenter);
    float flick = 1.0 + (fx_hash(vec2(fr, 21.3)) - 0.5) * flicker * 0.01;
    c *= flick;
    // dust specks + vertical scratches (own procedural damage, subtle)
    vec2 cell = floor(fx_px(uv) / 3.0);
    float speck = step(0.9985 - dustAmount * 0.00012,
                       fx_hash(cell + fr * 0.37));
    c = mix(c, vec3(0.02), speck * dustAmount * 0.01 * 0.8);
    float scratchX = fx_hash(vec2(floor(fx_px(uv).x), fr * 0.13));
    float scratch = step(0.999 - scratchAmount * 0.0002, scratchX);
    c = mix(c, vec3(0.75), scratch * scratchAmount * 0.01 * 0.5);
    float grainAmt = grainAmount * (stock == 4 ? 1.5 : 1.0);
    c = b_grain(c, uv, grainAmt, grainSize, grainColor, grainSeed,
                animateGrain, vec3(0.95, 1.0, 0.45));
    c = max(c + (fx_hash(floor(fx_px(uv)) + grainSeed) - 0.5)
            * grainSharpness * 0.0006 * grainAmount * 0.01, vec3(0.0));
    c = mix(orig.rgb, c, strength * 0.01);
    return fx_out(gx_finish(vec4(max(c, vec3(0.0)), orig.a), orig, uv));
}
"""
film_presets = [
    ("Tungsten Night", {"negativeStock": 1, "halation": 52, "grainAmount": 42, "vignette": 44}),
    ("Daylight Clean", {"negativeStock": 0, "grainAmount": 18, "halation": 22, "vignette": 22}),
    ("Vintage 200", {"negativeStock": 2, "vintageModern": -46, "fadeBlacks": 22, "grainAmount": 40}),
    ("Reversal Punch", {"negativeStock": 3, "saturation": 118, "contrast": 26, "grainAmount": 20}),
    ("High Speed Push", {"negativeStock": 4, "pushPull": 1.2, "grainAmount": 62, "grainSize": 2.3}),
    ("Pastel 400", {"negativeStock": 5, "diffusion": 30, "fadeBlacks": 18, "vignette": 26}),
    ("Bleach Bypass", {"negativeStock": 6, "contrast": 30, "grainAmount": 30}),
    ("Noir Silver", {"negativeStock": 7, "contrast": 34, "vignette": 58, "grainAmount": 44}),
    ("Cross Process", {"negativeStock": 8, "saturation": 122, "shadowTintAmt": 44}),
    ("Faded Print", {"negativeStock": 9, "printStock": 1, "fadeBlacks": 34, "dustAmount": 22, "scratchAmount": 14}),
    ("Warm Print", {"printStock": 1, "temperature": 20, "halation": 46}),
    ("Cool Print", {"printStock": 2, "temperature": -18, "shadowTintAmt": 40}),
    ("Modern Blockbuster Film", {"vintageModern": 68, "negativeStock": 1, "contrast": 24, "grainAmount": 26}),
]

# ============================== RENOISER ==================================
renoiser_params = [
    F("sharpenAmt", "Sharpening: Sharpen (%)", 36, 0, 200),
    B("sharpenEdgesOnly", "Sharpening: Edges Only", True),
    F("sharpenRadius", "Sharpening: Radius (px)", 2.2, 0.5, 12),
    F("grainAmount", "Grain: Amount (%)", 46, 0, 100),
    E("grainPreset", "Grain: Preset Style", ["35mm Fine", "35mm Classic",
        "16mm Coarse", "Super 8", "High Speed", "Fine Digital",
        "Broadcast Dither", "Noir Grain"], 1),
    F("grainSize", "Grain: Size (px)", 1.8, 0.4, 10),
    F("grainTexture", "Grain: Texture (%)", 52, 0, 100),
    F("logGrain", "Grain: Log Grain (%)", 34, 0, 100),
    B("monochrome", "Grain: Monochrome", False),
    F("grainSharpness", "Grain: Sharpness (%)", 58, 0, 100),
    F("grainAspect", "Grain: Aspect Ratio", 1.0, 0.3, 3.0),
    F("clumping", "Grain: Clumping (%)", 34, 0, 100),
    F("redAmount", "Channels: Red Amount (%)", 96, 0, 200),
    F("greenAmount", "Channels: Green Amount (%)", 100, 0, 200),
    F("blueAmount", "Channels: Blue Amount (%)", 108, 0, 200),
    F("highlightResp", "Tonal Range: Highlight (%)", 42, 0, 200),
    F("midtoneResp", "Tonal Range: Midtone (%)", 100, 0, 200),
    F("shadowResp", "Tonal Range: Shadow (%)", 88, 0, 200),
    F("animate", "Animate Grain (%)", 100, 0, 100),
    F("grainSeed", "Grain Seed", 23, 0, 999),
    F("gateWeave", "Gate Weave (px)", 0.5, 0, 6),
    F("flicker", "Flicker (%)", 2, 0, 40),
    F("exposure", "Exposure (stops)", 0, -2, 2),
    F("contrast", "Contrast (%)", 6, -100, 100),
    F("saturation", "Saturation (%)", 101, 0, 250),
    F("vignette", "Vignette (%)", 14, -100, 100),
    F("vignetteSize", "Vignette Size (%)", 58, 0, 100),
    F("vignetteFeather", "Vignette Feather (%)", 66, 1, 100),
    F("halation", "Halation (%)", 10, 0, 100),
    F("halationSize", "Halation Size (px)", 30, 2, 160),
    F("diffusion", "Diffusion (%)", 8, 0, 100),
    F("strength", "Strength (%)", 96, 0, 100),
    E("viewMode", "View", ["Result", "Grain Only", "Sharpen Mask"], 0),
    F("dustAmount", "Dust (%)", 2, 0, 100),
    F("scratchAmount", "Scratches (%)", 0, 0, 100),
    F("colorNoise", "Color Noise (%)", 34, 0, 100),
    F("lumaNoise", "Luma Noise (%)", 82, 0, 100),
    F("grainOpacity", "Grain Opacity (%)", 92, 0, 100),
    F("detailProtect", "Detail Protect (%)", 36, 0, 100),
    F("skinProtect", "Skin Protect (%)", 24, 0, 100),
] + FINISH

renoiser_p1 = r"""
vec4 aurea_main(vec2 uv){
    vec4 blur = fx_blur_src(uv, halationSize, 24);
    return fx_bright(blur, 0.34, 0.5);
}
"""
renoiser_final = r"""
vec4 aurea_main(vec2 uv){
    float fr = floor(aurea.time.y);
    vec2 weave = (vec2(fx_hash(vec2(fr, 5.9)), fx_hash(vec2(fr, 9.3))) - 0.5)
               * gateWeave;
    vec2 wuv = uv + fx_uv(weave);
    vec4 orig = fx_straight(fx_src(uv));
    vec3 c = fx_straight(fx_src(wuv)).rgb;
    // preset style scales (own parameterisation)
    int ps = int(floor(grainPreset + 0.5));
    float sizeMul = 1.0; float amtMul = 1.0; float monoK = 0.0;
    if (ps == 0) { sizeMul = 0.72; amtMul = 0.8; }
    if (ps == 2) { sizeMul = 1.65; amtMul = 1.25; }
    if (ps == 3) { sizeMul = 2.3; amtMul = 1.5; }
    if (ps == 4) { sizeMul = 1.4; amtMul = 1.45; }
    if (ps == 5) { sizeMul = 0.55; amtMul = 0.6; }
    if (ps == 6) { sizeMul = 0.8; amtMul = 0.45; monoK = 0.6; }
    if (ps == 7) { sizeMul = 1.25; amtMul = 1.2; monoK = 1.0; }
    // adaptive sharpen before grain
    vec3 blurS = fx_straight(fx_blur_src(wuv, sharpenRadius, 14)).rgb;
    vec3 detail = c - blurS;
    float edge = b01(length(detail) * 3.4);
    float sharpK = sharpenAmt * 0.01
                 * mix(1.0, edge, sharpenEdgesOnly);
    c = max(c + detail * sharpK, vec3(0.0));
    vec3 glow = fx_straight(textureLod(fxa, uv, 0.0)).rgb;
    c += glow * vec3(0.75, 0.32, 0.18) * halation * 0.01 * 0.5;
    c += glow * diffusion * 0.01 * 0.45;
    c *= exp2(exposure);
    c = gx_sat(gx_contrast(c, contrast * 0.01), saturation * 0.01);
    // grain that rebuilds the image: displace sampling by grain field
    float gsize = max(grainSize * sizeMul, 0.25);
    vec2 cell = fx_px(uv) / vec2(gsize, gsize / max(grainAspect, 0.1));
    float frK = fr * animate * 0.01;
    float clump = b_vnoise(cell * 0.16 + grainSeed * 3.1 + frK * 0.7);
    float clumpK = mix(1.0, 0.35 + clump * 1.5, clumping * 0.01);
    vec2 jitter = (vec2(b_vnoise(cell + grainSeed * 11.3 + frK * 7.1),
                        b_vnoise(cell + grainSeed * 17.9 + 31.0 + frK * 7.1))
                   - 0.5) * grainTexture * 0.01 * gsize * 2.4;
    vec3 displaced = fx_straight(fx_src(wuv + fx_uv(jitter))).rgb;
    float lum = pow(b01(fx_luma(c)), 0.4545);
    float resp = shadowResp * 0.01 * (1.0 - smoothstep(0.0, 0.45, lum))
               + midtoneResp * 0.01 * (1.0 - abs(lum - 0.5) * 2.0)
               + highlightResp * 0.01 * smoothstep(0.55, 1.0, lum);
    float skin = b_skin(c, 26.0, 42.0, 10.0, 82.0);
    float protect = 1.0 - detailProtect * 0.01 * edge * 0.6
                        - skinProtect * 0.01 * skin * 0.45;
    float amt = grainAmount * 0.01 * amtMul * grainOpacity * 0.01
              * resp * clumpK * protect;
    c = mix(c, displaced, b01(amt * grainTexture * 0.014));
    // additive grain field, log-space option
    float sharp = grainSharpness * 0.01;
    vec3 gFine = vec3(b_vnoise(cell * mix(1.0, 2.6, sharp) + grainSeed * 23.7 + frK * 9.3),
                      b_vnoise(cell * mix(1.0, 2.6, sharp) + grainSeed * 31.1 + 47.0 + frK * 9.3),
                      b_vnoise(cell * mix(1.0, 2.6, sharp) + grainSeed * 41.3 + 71.0 + frK * 9.3)) - 0.5;
    vec3 chan = vec3(redAmount, greenAmount, blueAmount) * 0.01;
    float mono = max(monochrome, monoK);
    vec3 gCol = mix(gFine, vec3(gFine.g), mono);
    vec3 grainVec = (vec3(gFine.g) * lumaNoise * 0.01
                     + gCol * colorNoise * 0.01) * chan;
    float logK = logGrain * 0.01;
    vec3 logC = log(max(c, vec3(0.001)) + 0.08);
    vec3 withGrain = mix(c + grainVec * amt * 0.16,
                         exp(logC + grainVec * amt * 0.55) - 0.08, logK);
    c = max(withGrain, vec3(0.0));
    c *= 1.0 + (fx_hash(vec2(fr, 13.7)) - 0.5) * flicker * 0.01;
    vec2 dcell = floor(fx_px(uv) / 3.0);
    float speck = step(0.9985 - dustAmount * 0.00012,
                       fx_hash(dcell + fr * 0.37));
    c = mix(c, vec3(0.02), speck * dustAmount * 0.01 * 0.8);
    float scratch = step(0.999 - scratchAmount * 0.0002,
                         fx_hash(vec2(floor(fx_px(uv).x), fr * 0.13)));
    c = mix(c, vec3(0.75), scratch * scratchAmount * 0.01 * 0.5);
    c = b_vig(c, uv, vignette, vignetteSize, vignetteFeather, vec2(0.5));
    c = mix(orig.rgb, c, strength * 0.01);
    int view = int(floor(viewMode + 0.5));
    if (view == 1) c = vec3(0.35) + grainVec * amt * 1.4;
    if (view == 2) c = vec3(edge * 0.85);
    return fx_out(gx_finish(vec4(max(c, vec3(0.0)), orig.a), orig, uv));
}
"""
renoiser_presets = [
    ("35mm Fine", {"grainPreset": 0, "grainAmount": 34, "sharpenAmt": 42}),
    ("35mm Classic", {"grainPreset": 1, "grainAmount": 50}),
    ("16mm Coarse", {"grainPreset": 2, "grainAmount": 58, "clumping": 48}),
    ("Super 8", {"grainPreset": 3, "grainAmount": 66, "gateWeave": 2.2, "flicker": 12, "dustAmount": 26}),
    ("High Speed Night", {"grainPreset": 4, "grainAmount": 72, "shadowResp": 128}),
    ("Fine Digital", {"grainPreset": 5, "grainAmount": 28, "monochrome": True}),
    ("Broadcast Dither", {"grainPreset": 6, "grainAmount": 30, "grainTexture": 22}),
    ("Noir Grain", {"grainPreset": 7, "grainAmount": 60, "saturation": 12, "contrast": 24}),
    ("Shadow Grain", {"shadowResp": 150, "highlightResp": 16, "grainAmount": 54}),
    ("Highlight Grain", {"highlightResp": 130, "shadowResp": 30, "grainAmount": 48}),
    ("Color Grain Pop", {"colorNoise": 78, "monochrome": False, "blueAmount": 140}),
    ("Texture Rebuild", {"grainTexture": 88, "grainAmount": 56, "grainSize": 2.4}),
    ("Grain Only View", {"viewMode": 1, "grainAmount": 64}),
]

# ============================== SUPERCOMP =================================
supercomp_params = [
    L("backgroundLayer", "Background Layer"),
    C("backgroundColor", "Background Color (No Layer)", "#20262e"),
    F("backgroundBlur", "Background Blur (px)", 2, 0, 60),
    F("backgroundExposure", "Background Exposure (stops)", 0, -3, 3),
    F("foregroundExposure", "Foreground Exposure (stops)", 0, -3, 3),
    F("foregroundSaturation", "Foreground Saturation (%)", 102, 0, 250),
    F("colorMatch", "Color Match to Background (%)", 42, 0, 100),
    F("blackPointMatch", "Black Point Match (%)", 46, 0, 100),
    F("whitePointMatch", "White Point Match (%)", 34, 0, 100),
    F("lightWrap", "Light Wrap (%)", 52, 0, 100),
    E("wrapModel", "Light Wrap Model", ["Diffusion", "Encroachment"], 0),
    F("wrapSize", "Light Wrap Size (px)", 26, 1, 160),
    F("wrapSoftness", "Light Wrap Softness (%)", 58, 0, 100),
    F("reverseWrap", "Reverse Light Wrap (%)", 22, 0, 100),
    F("edgeErode", "Edge Erode (px)", 1.2, -8, 24),
    F("edgeBlend", "Edge Blend (%)", 44, 0, 100),
    F("edgeBlendSize", "Edge Blend Size (px)", 7, 1, 60),
    F("coreMatte", "Core Matte Density (%)", 30, 0, 100),
    F("haze", "Atmospheric Haze (%)", 26, 0, 100),
    C("hazeColor", "Haze Color", "#8fa5b5"),
    F("hazeHeight", "Haze Height (%)", 46, 0, 100),
    F("hazeShadow", "Haze Shadow (%)", 24, 0, 100),
    A("hazeShadowDir", "Haze Shadow Direction", 35),
    F("fogAmount", "Volumetric Fog (%)", 10, 0, 100),
    F("fogDepth", "Fog Depth Falloff (%)", 44, 0, 100),
    F("opticalGlow", "Optical Glow (%)", 30, 0, 100),
    F("glowSize", "Glow Size (px)", 42, 2, 220),
    F("glowThreshold", "Glow Threshold (%)", 46, 0, 100),
    F("diffusion", "Diffusion (%)", 18, 0, 100),
    F("diffusionSize", "Diffusion Size (px)", 30, 2, 160),
    F("heatBlur", "Heat Blur (%)", 0, 0, 100),
    F("grainMatch", "Grain Match (%)", 36, 0, 100),
    F("grainSize", "Grain Size (px)", 1.6, 0.4, 9),
    F("grainSeed", "Grain Seed", 31, 0, 999),
    F("blurBehind", "Blur Behind (%)", 14, 0, 100),
    F("blurBehindSize", "Blur Behind Size (px)", 18, 1, 120),
    F("contactShadow", "Contact Shadow (%)", 24, 0, 100),
    F("shadowOffsetX", "Contact Shadow Offset X (px)", 6, -80, 80),
    F("shadowOffsetY", "Contact Shadow Offset Y (px)", 10, -80, 80),
    F("shadowSoftness", "Contact Shadow Softness (px)", 16, 1, 100),
    F("foregroundTemp", "Foreground Temperature", 0, -100, 100),
    F("foregroundContrast", "Foreground Contrast (%)", 6, -100, 100),
    E("viewMode", "View", ["Composite", "Foreground Only", "Matte",
        "Light Wrap Only"], 0),
    F("strength", "Strength (%)", 96, 0, 100),
] + FINISH

supercomp_p1 = r"""
vec4 aurea_main(vec2 uv){
    // blurred foreground (premultiplied) for wrap/glow/haze energy
    vec4 wide = fx_blur_src(uv, max(wrapSize,
                            max(glowSize * 0.6, diffusionSize)), 28);
    vec4 mid = fx_blur_src(uv, edgeBlendSize * 2.0, 16);
    return mix(wide, mid, 0.35);
}
"""
supercomp_final = r"""
vec4 aurea_main(vec2 uv){
    vec4 orig = fx_straight(fx_src(uv));
    // background: connected layer or colour card
    vec4 bg = vec4(backgroundColor.rgb, 1.0);
    if (backgroundLayer_connected) {
        vec2 buv = uv;
        if (backgroundBlur > 0.5 || blurBehind > 0.1) {
            vec4 bsum = vec4(0.0); float bw = 0.0;
            float brad = backgroundBlur + blurBehind * 0.01 * blurBehindSize
                       * (1.0 - orig.a);
            for (int i = 0; i < 16; ++i) {
                float t = (float(i) + 0.5) / 16.0;
                float ang = float(i) * 2.39996323;
                vec2 o = fx_uv(vec2(cos(ang), sin(ang)) * brad * sqrt(t));
                float w = exp(-2.2 * t);
                bsum += textureLod(backgroundLayer, buv + o, 0.0) * w;
                bw += w;
            }
            bg = fx_straight(bsum / max(bw, 1e-5));
        } else {
            bg = fx_straight(textureLod(backgroundLayer, buv, 0.0));
        }
    }
    bg.rgb *= exp2(backgroundExposure);
    // heat blur: wobble background behind foreground alpha gradient
    if (heatBlur > 0.1 && backgroundLayer_connected) {
        float wob = sin(uv.y * 90.0 + aurea.time.x * 6.0)
                  * heatBlur * 0.01 * 3.0 * (1.0 - orig.a);
        bg = fx_straight(textureLod(backgroundLayer,
                         uv + fx_uv(vec2(wob, 0.0)), 0.0));
        bg.rgb *= exp2(backgroundExposure);
    }
    // blurred foreground energy + matte field
    vec4 blurFg = textureLod(fxa, uv, 0.0);
    float blurAlpha = clamp(blurFg.a, 0.0, 1.0);
    // matte refinement: erode/grow via blurred alpha, core solidify, blend
    float erodeK = clamp(edgeErode * 0.06, -0.45, 0.8);
    float matte = clamp((orig.a - erodeK * (1.0 - blurAlpha)
                         + coreMatte * 0.01 * smoothstep(0.55, 0.95, orig.a)
                           * (1.0 - orig.a)), 0.0, 1.0);
    matte = mix(matte, blurAlpha, edgeBlend * 0.01 * 0.55
                * (1.0 - abs(orig.a - 0.5) * 2.0));
    // foreground colour + match to background statistics (local estimate)
    vec3 fg = orig.rgb * exp2(foregroundExposure);
    fg = b_temp(fg, foregroundTemp, 0.0);
    fg = gx_sat(gx_contrast(fg, foregroundContrast * 0.01),
                foregroundSaturation * 0.01);
    vec3 bgAvg = bg.rgb;
    float bgLum = fx_luma(bgAvg);
    vec3 matchTint = bgAvg / max(bgLum, 0.01);
    float fgLum = fx_luma(fg);
    vec3 matched = fg * mix(vec3(1.0), matchTint,
                            colorMatch * 0.01 * 0.55);
    matched = matched + vec3(bgLum * 0.35 - 0.06)
            * blackPointMatch * 0.01 * (1.0 - smoothstep(0.0, 0.4,
              pow(b01(fgLum), 0.4545)));
    matched *= 1.0 + (bgLum - 0.32) * whitePointMatch * 0.01
             * smoothstep(0.55, 1.0, pow(b01(fgLum), 0.4545));
    fg = max(matched, vec3(0.0));
    // light wrap: background light bleeding over fg edges
    float edgeBand = b01(blurAlpha * (1.0 - matte) * 3.2
                         + matte * (1.0 - blurAlpha) * 2.2);
    int wm = int(floor(wrapModel + 0.5));
    float wrapBand = wm == 0
        ? pow(edgeBand, mix(1.6, 0.55, wrapSoftness * 0.01))
        : edgeBand * (0.45 + 0.55 * b01(length(orig.rgb
              - fx_straight(blurFg).rgb) * 2.6));
    vec3 wrapLight = bg.rgb * (0.35 + fx_luma(bg.rgb) * 1.3);
    fg += wrapLight * wrapBand * lightWrap * 0.01 * 0.85 * matte;
    // composite over background
    vec3 comp = fg * matte + bg.rgb * (1.0 - matte);
    // reverse wrap: fg colour spilling into background near edge
    comp += fx_straight(blurFg).rgb * edgeBand * (1.0 - matte)
          * reverseWrap * 0.01 * 0.7;
    // contact shadow from blurred matte, offset
    vec2 shOff = fx_uv(vec2(shadowOffsetX, shadowOffsetY));
    float shMatte = clamp(textureLod(fxa, uv - shOff, 0.0).a, 0.0, 1.0);
    float shSoft = clamp(shMatte * (24.0 / max(shadowSoftness, 1.0)), 0.0, 1.0);
    comp *= 1.0 - shSoft * (1.0 - matte) * contactShadow * 0.01 * 0.75;
    // haze + fog: atmosphere in front, stronger low in frame / far
    float hazeGrad = smoothstep(1.0 - hazeHeight * 0.01, 1.0, uv.y);
    float hazeK = haze * 0.01 * (0.25 + 0.75 * hazeGrad);
    vec3 hazeCol = mix(hazeColor.rgb * 1.25, bg.rgb, 0.45);
    comp = mix(comp, hazeCol, hazeK * (0.35 + 0.65 * (1.0 - matte)));
    vec2 shDir = fx_dir(hazeShadowDir);
    float hazeSh = clamp(textureLod(fxa, uv - shDir * fx_uv(vec2(26.0, 26.0)),
                           0.0).a, 0.0, 1.0);
    comp *= 1.0 - hazeSh * hazeShadow * 0.01 * hazeK * 1.4;
    float fogK = fogAmount * 0.01
               * pow(1.0 - matte * 0.65, 1.0 + fogDepth * 0.02)
               * (0.3 + 0.7 * uv.y);
    comp = mix(comp, hazeCol * 1.12, b01(fogK));
    // optical glow + diffusion from bright blurred energy
    vec3 glowE = fx_straight(blurFg).rgb
               * gx_softknee(fx_luma(fx_straight(blurFg).rgb),
                             glowThreshold * 0.01 * 0.9, 0.5);
    comp += glowE * opticalGlow * 0.01 * 0.8;
    comp += fx_straight(blurFg).rgb * diffusion * 0.01 * 0.34
          * (0.4 + 0.6 * matte);
    // grain match across the composite
    comp = b_grain(comp, uv, grainMatch, grainSize, 20.0, grainSeed, 1.0,
                   vec3(0.9, 1.0, 0.55));
    float alpha = max(matte, bg.a);
    comp = mix(orig.rgb, comp, strength * 0.01);
    int view = int(floor(viewMode + 0.5));
    if (view == 1) { comp = fg; alpha = matte; }
    if (view == 2) { comp = vec3(matte * 0.85); alpha = 1.0; }
    if (view == 3) { comp = wrapLight * wrapBand; alpha = 1.0; }
    return fx_out(gx_finish(vec4(max(comp, vec3(0.0)), alpha), orig, uv));
}
"""
supercomp_presets = [
    ("Seamless Key Composite", {"lightWrap": 62, "edgeBlend": 52, "colorMatch": 54, "grainMatch": 44}),
    ("Backlit Wrap", {"lightWrap": 86, "wrapSize": 48, "reverseWrap": 38, "opticalGlow": 48}),
    ("Foggy Exterior", {"haze": 58, "fogAmount": 42, "diffusion": 30, "lightWrap": 44}),
    ("Night Composite", {"backgroundExposure": -0.5, "haze": 34, "opticalGlow": 58, "grainMatch": 52}),
    ("Clean Studio", {"haze": 8, "fogAmount": 0, "lightWrap": 36, "edgeBlend": 38, "grainMatch": 18}),
    ("Heat Haze", {"heatBlur": 64, "haze": 40, "diffusion": 26}),
    ("Encroachment Wrap", {"wrapModel": 1, "lightWrap": 70, "wrapSoftness": 72}),
    ("Soft Edge Blend", {"edgeBlend": 82, "edgeBlendSize": 14, "edgeErode": 2.4}),
    ("Core Solid Matte", {"coreMatte": 78, "edgeErode": 0.6}),
    ("Strong Color Match", {"colorMatch": 84, "blackPointMatch": 78, "whitePointMatch": 64}),
    ("Dream Diffusion", {"diffusion": 62, "diffusionSize": 64, "opticalGlow": 44, "haze": 30}),
    ("Matte Check", {"viewMode": 2}),
    ("Wrap Check", {"viewMode": 3, "lightWrap": 80}),
]

# ============================== PRIMATTE ==================================
primatte_params = [
    E("viewMode", "View", ["Composite", "Matte", "Foreground", "Spill Map",
        "Hybrid Matte"], 0),
    B("autoScreen", "Auto Compute Screen Color", True),
    C("backingColor", "Backing Color", "#1faa3c"),
    F("cleanBackground", "Clean Background (%)", 46, 0, 100),
    F("cleanForeground", "Clean Foreground (%)", 42, 0, 100),
    F("screenBalance", "Screen Balance (%)", 50, 0, 100),
    F("lumaWeighting", "Luma Weighting (%)", 36, 0, 100),
    F("matteGamma", "Matte Gamma", 1.15, 0.3, 3.0),
    F("clipBlack", "Clip Black (%)", 8, 0, 90),
    F("clipWhite", "Clip White (%)", 92, 10, 100),
    F("shrinkGrow", "Shrink / Grow (px)", 0.6, -12, 12),
    F("matteBlur", "Matte Blur (px)", 2.2, 0, 24),
    F("coreDensity", "Core Matte Density (%)", 44, 0, 100),
    F("coreSoften", "Core Matte Soften (%)", 40, 0, 100),
    F("speckRemoval", "Speck Removal (%)", 38, 0, 100),
    F("holeFill", "Hole Fill (%)", 42, 0, 100),
    F("deartifact", "De-Artifact (%)", 36, 0, 100),
    F("adjustLight", "Adjust Light (Even Screen) (%)", 34, 0, 100),
    E("spillMethod", "Spill Method", ["Desaturate", "Limit Channel",
        "Hue Shift", "Spill Killer"], 3),
    F("spillSuppression", "Spill Suppression (%)", 68, 0, 100),
    F("spillRadius", "Spill Radius (px)", 18, 1, 90),
    F("restoreDetail", "Restore Detail (%)", 34, 0, 100),
    F("edgeSoftness", "Edge Softness (%)", 36, 0, 100),
    L("backgroundLayer", "Background Layer (Preview)"),
    C("backgroundColor", "Background Color (No Layer)", "#2a3138"),
    F("lightWrap", "Light Wrap (%)", 34, 0, 100),
    F("wrapSize", "Light Wrap Size (px)", 22, 1, 140),
    F("colorMatch", "Color Match to Background (%)", 30, 0, 100),
    F("fgExposure", "Foreground Exposure (stops)", 0, -3, 3),
    F("fgTemperature", "Foreground Temperature", 0, -100, 100),
    F("fgSaturation", "Foreground Saturation (%)", 102, 0, 250),
    F("fgContrast", "Foreground Contrast (%)", 5, -100, 100),
    F("grainMatch", "Grain Match (%)", 24, 0, 100),
    F("grainSize", "Grain Size (px)", 1.6, 0.4, 9),
    F("grainSeed", "Grain Seed", 41, 0, 999),
    F("shadowDensity", "Screen Shadow Density (%)", 30, 0, 100),
    F("transparencyKeep", "Keep Transparency (Glass) (%)", 28, 0, 100),
    F("strength", "Strength (%)", 100, 0, 100),
    E("quality", "Quality", ["Fast", "Medium", "High", "Ultra"], 2),
] + FINISH

primatte_p1 = r"""
vec4 aurea_main(vec2 uv){
    // de-artifacted / evened plate estimate for matte refinement
    vec4 bil = b_bilateral(uv, 4.0, 0.14);
    vec4 wide = fx_blur_src(uv, max(matteBlur * 3.0, wrapSize * 0.7),
                            gx_taps(quality));
    return mix(bil, wide, 0.45);
}
"""
primatte_final = r"""
float b_matte_of(vec3 c, vec3 screen, float balance, float lumaW){
    // chroma distance in a screen-dominant opponent space (own maths)
    float sMax = max(screen.r, max(screen.g, screen.b));
    vec3 w = screen / max(sMax, 0.01);
    float keyChan = dot(c, w) / max(dot(w, w), 0.01);
    float other = (c.r + c.g + c.b - keyChan * (w.r + w.g + w.b)) * 0.5;
    float chromaKey = keyChan - other;
    float screenChroma = dot(screen, w) / max(dot(w, w), 0.01)
                       - (screen.r + screen.g + screen.b
                          - dot(screen, w) / max(dot(w, w), 0.01)
                            * (w.r + w.g + w.b)) * 0.5;
    float m = 1.0 - chromaKey / max(screenChroma, 0.02);
    float lumDist = abs(fx_luma(c) - fx_luma(screen));
    m = mix(m, m * 0.6 + lumDist * 1.6, lumaW * 0.01 * 0.55);
    m = (m - (balance - 50.0) * 0.004);
    return clamp(m, 0.0, 1.0);
}
vec4 aurea_main(vec2 uv){
    vec4 orig = fx_straight(fx_src(uv));
    vec4 softPlate = textureLod(fxa, uv, 0.0);
    vec3 softC = fx_straight(softPlate).rgb;
    // screen colour: picked, or auto-estimated from frame corners/edges
    vec3 screen = backingColor.rgb;
    if (autoScreen > 0.5) {
        vec3 corners = fx_straight(fx_src(vec2(0.03, 0.03))).rgb
                     + fx_straight(fx_src(vec2(0.97, 0.03))).rgb
                     + fx_straight(fx_src(vec2(0.03, 0.97))).rgb
                     + fx_straight(fx_src(vec2(0.97, 0.97))).rgb;
        corners *= 0.25;
        float cs = fx_rgb2hsv(max(corners, vec3(0.0))).y;
        if (cs > 0.18) screen = corners;
    }
    // adjust light: even out screen by low-frequency plate
    vec3 work = mix(orig.rgb, orig.rgb
                    * (fx_luma(screen) / max(fx_luma(softC), 0.02)) * 0.5
                    + orig.rgb * 0.5, adjustLight * 0.01 * 0.5);
    work = mix(work, softC, deartifact * 0.01 * 0.45);
    float matte = b_matte_of(work, screen, screenBalance, lumaWeighting);
    float matteSoft = b_matte_of(softC, screen, screenBalance, lumaWeighting);
    // clean bg/fg: push near-screen to 0, near-fg to 1
    matte = smoothstep(cleanBackground * 0.004,
                       1.0 - cleanForeground * 0.004, matte);
    // shrink/grow + blur via soft matte field
    matte = mix(matte, matteSoft,
                b01(matteBlur * 0.06 + abs(shrinkGrow) * 0.05));
    matte = clamp(matte - shrinkGrow * 0.045 * (1.0 - matteSoft)
                        + max(-shrinkGrow, 0.0) * 0.045 * matteSoft,
                  0.0, 1.0);
    // core matte + hole fill + speck removal
    float core = smoothstep(0.62, 0.92, matteSoft);
    matte = max(matte, core * coreDensity * 0.01
                * (0.55 + coreSoften * 0.0045));
    matte = max(matte, smoothstep(0.75, 0.98, matteSoft)
                * holeFill * 0.01);
    matte *= 1.0 - (1.0 - smoothstep(0.02, 0.30, matteSoft))
             * speckRemoval * 0.01 * step(matte, 0.45);
    matte = pow(clamp(matte, 0.0, 1.0), matteGamma);
    float cb = clipBlack * 0.01; float cw = max(clipWhite * 0.01, cb + 0.02);
    matte = clamp((matte - cb) / (cw - cb), 0.0, 1.0);
    matte = mix(matte, smoothstep(0.08, 0.92, matte),
                edgeSoftness * 0.01 * 0.6);
    matte *= orig.a;
    // keep semi-transparency (glass/smoke): partial matte in screen areas
    matte = max(matte, (1.0 - matte) * transparencyKeep * 0.01
                * smoothstep(0.25, 0.75, fx_luma(orig.rgb)) * 0.35);
    // spill suppression
    vec3 fg = orig.rgb;
    float sMax = max(screen.r, max(screen.g, screen.b));
    vec3 w = screen / max(sMax, 0.01);
    float keyAmt = dot(fg, w) / max(dot(w, w), 0.01);
    float spillAmt = max(keyAmt - (fg.r + fg.g + fg.b - keyAmt
                     * (w.r + w.g + w.b)) * 0.5, 0.0);
    float edgeBand = b01(matteSoft * (1.0 - matte) * 3.0
                         + (1.0 - matteSoft) * matte * 2.0
                         + spillRadius * 0.002);
    float spillK = spillSuppression * 0.01 * b01(0.35 + edgeBand);
    int sm = int(floor(spillMethod + 0.5));
    if (sm == 0) {
        fg = gx_sat(fg, 1.0 - spillK * b01(spillAmt * 3.0) * 0.8);
    } else if (sm == 1) {
        fg = fg - w * spillAmt * spillK;
    } else if (sm == 2) {
        fg = gx_hue(fg, spillK * b01(spillAmt * 3.0) * 26.0
                    * (screen.g > screen.b ? -1.0 : 1.0));
        fg = fg - w * spillAmt * spillK * 0.5;
    } else {
        fg = fg - w * spillAmt * spillK * 1.05;
        fg = gx_sat(fg, 1.0 - spillK * b01(spillAmt * 2.4) * 0.45);
        fg += vec3(fx_luma(fg)) * spillK * b01(spillAmt * 2.0) * 0.12;
    }
    fg = max(fg, vec3(0.0));
    // restore detail lost to keying
    vec3 detail = orig.rgb - softC;
    fg = max(fg + detail * restoreDetail * 0.01 * matte, vec3(0.0));
    fg *= exp2(fgExposure);
    fg = b_temp(fg, fgTemperature, 0.0);
    fg = gx_sat(gx_contrast(fg, fgContrast * 0.01), fgSaturation * 0.01);
    // background + light wrap + colour match
    vec4 bg = vec4(backgroundColor.rgb, 1.0);
    if (backgroundLayer_connected)
        bg = fx_straight(textureLod(backgroundLayer, uv, 0.0));
    vec3 matchTint = bg.rgb / max(fx_luma(bg.rgb), 0.01);
    fg *= mix(vec3(1.0), matchTint, colorMatch * 0.01 * 0.5);
    fg += bg.rgb * edgeBand * matte * lightWrap * 0.01 * 0.8;
    vec3 comp = fg * matte + bg.rgb * (1.0 - matte);
    // screen shadows: darken bg where plate was darker than screen
    float shadow = b01((fx_luma(screen) - fx_luma(orig.rgb)) * 2.2)
                 * (1.0 - matte);
    comp *= 1.0 - shadow * shadowDensity * 0.01 * 0.6;
    comp = b_grain(comp, uv, grainMatch, grainSize, 18.0, grainSeed, 1.0,
                   vec3(0.9, 1.0, 0.55));
    comp = mix(orig.rgb, comp, strength * 0.01);
    float alpha = max(matte, bg.a * strength * 0.01);
    int view = int(floor(viewMode + 0.5));
    if (view == 1) { comp = vec3(matte * 0.85); alpha = 1.0; }
    if (view == 2) { comp = fg; alpha = matte; }
    if (view == 3) { comp = vec3(spillAmt * 2.4, matte * 0.5, 0.1); alpha = 1.0; }
    if (view == 4) { comp = vec3(mix(matte, matteSoft, 0.5) * 0.85); alpha = 1.0; }
    return fx_out(gx_finish(vec4(max(comp, vec3(0.0)), alpha), orig, uv));
}
"""
primatte_presets = [
    ("Auto Green Screen", {"autoScreen": True, "spillSuppression": 74, "cleanBackground": 54}),
    ("Blue Screen", {"backingColor": "#1c4fd8", "autoScreen": False, "spillMethod": 3}),
    ("Wispy Hair", {"edgeSoftness": 68, "matteBlur": 3.6, "restoreDetail": 58, "clipBlack": 4}),
    ("Solid Core", {"coreDensity": 82, "holeFill": 72, "cleanForeground": 62}),
    ("Uneven Screen", {"adjustLight": 72, "cleanBackground": 64, "screenBalance": 44}),
    ("Spill Killer Max", {"spillMethod": 3, "spillSuppression": 94, "spillRadius": 34}),
    ("Glass Keep", {"transparencyKeep": 72, "cleanForeground": 24, "matteGamma": 0.8}),
    ("Matte Check", {"viewMode": 1}),
    ("Hybrid Matte Check", {"viewMode": 4}),
    ("Foreground Only", {"viewMode": 2, "lightWrap": 0}),
    ("Shadow Keep", {"shadowDensity": 72, "cleanBackground": 34}),
    ("Compression Plate", {"deartifact": 78, "speckRemoval": 62, "quality": 3}),
    ("Wrap Composite", {"lightWrap": 66, "wrapSize": 40, "colorMatch": 54, "grainMatch": 40}),
]

# ============================ SPOT CLONE ==================================
def _spot_params():
    out = []
    defaults = [(0.38, 0.42, 0.14, 0.0), (0.62, 0.58, -0.14, 0.0),
                (0.50, 0.30, 0.0, 0.15), (0.50, 0.72, 0.0, -0.15)]
    for i, (x, y, ox, oy) in enumerate(defaults, 1):
        out += [
            B(f"spot{i}On", f"Spot {i}: Enable", i == 1),
            P(f"spot{i}Pos", f"Spot {i}: Position", [x, y]),
            P(f"spot{i}Source", f"Spot {i}: Clone From Offset",
              [0.5 + ox, 0.5 + oy]),
            F(f"spot{i}Radius", f"Spot {i}: Radius (px)", 46, 2, 320),
            F(f"spot{i}Feather", f"Spot {i}: Feather (%)", 42, 0, 100),
            F(f"spot{i}Opacity", f"Spot {i}: Opacity (%)", 96, 0, 100),
            A(f"spot{i}Rotate", f"Spot {i}: Clone Rotate", 0),
            F(f"spot{i}Scale", f"Spot {i}: Clone Scale (%)", 100, 20, 400),
        ]
    return out

spot_params = [
    E("method", "Cleanup Method", ["Clone", "Repair", "Texture Repair",
        "Texture Clone", "Fill", "Custom"], 2),
    E("myFootageIs", "My Footage Is", ["Video", "Log", "Linear"], 0),
    B("showOverlay", "Show Spot Overlay", False),
    F("colorMatch", "Color Match (%)", 58, 0, 100),
    F("textureBlend", "Texture Blend (%)", 52, 0, 100),
    F("detailRestore", "Detail Restore (%)", 36, 0, 100),
    F("edgeBlend", "Edge Blend (%)", 44, 0, 100),
] + _spot_params() + [
    F("globalFeather", "Global Feather (%)", 100, 10, 300),
    F("globalOpacity", "Global Opacity (%)", 100, 0, 100),
    F("grainMatch", "Grain Match (%)", 28, 0, 100),
    F("grainSize", "Grain Size (px)", 1.5, 0.4, 9),
    F("grainSeed", "Grain Seed", 53, 0, 999),
    F("strength", "Strength (%)", 100, 0, 100),
] + FINISH

spot_final = r"""
vec3 b_spot(vec3 base, vec2 uv, float on, vec2 pos, vec2 srcOff,
            float radius, float feather, float q_opacity, float rotate,
            float scaleK, int q_method, float colorMatchK, float texK,
            inout float cover){
    if (on < 0.5) return base;
    float aspect = aurea.region.z / max(aurea.region.w, 1.0);
    vec2 dPx = (uv - pos) * aurea.region.zw;
    float dist = length(dPx);
    float featherPx = max(radius * feather * 0.01, 1.0);
    float mask = 1.0 - smoothstep(radius - featherPx, radius + featherPx, dist);
    if (mask <= 0.001) return base;
    vec2 local = fx_rot(dPx, -rotate) / max(scaleK, 0.05);
    vec2 srcUv = pos + (srcOff - vec2(0.5)) + fx_uv(local);
    vec3 cloneC = fx_straight(fx_src(srcUv)).rgb;
    vec3 cloneBlur = fx_straight(fx_blur_src(srcUv, 9.0, 16)).rgb;
    vec3 targetBlur = fx_straight(fx_blur_src(pos, radius * 0.8, 16)).rgb;
    vec3 repaired = cloneBlur + (cloneC - cloneBlur);
    if (q_method == 1) repaired = targetBlur + (cloneC - cloneBlur) * 0.7;
    if (q_method == 2) repaired = targetBlur * 0.55 + cloneBlur * 0.45
                              + (cloneC - cloneBlur) * (0.5 + texK);
    if (q_method == 3) repaired = cloneC * 0.6 + targetBlur * 0.4
                              + (cloneC - cloneBlur) * texK * 0.6;
    if (q_method == 4) repaired = targetBlur;
    if (q_method == 5) repaired = mix(cloneC, targetBlur, texK * 0.7);
    // colour match clone to target surroundings (low frequency)
    repaired += (targetBlur - cloneBlur) * colorMatchK;
    float k = mask * q_opacity;
    cover = max(cover, k);
    return mix(base, max(repaired, vec3(0.0)), b01(k));
}
vec4 aurea_main(vec2 uv){
    vec4 orig = fx_straight(fx_src(uv));
    vec3 c = orig.rgb;
    int foot = int(floor(myFootageIs + 0.5));
    if (foot == 1) c = pow(max(c, vec3(0.0)), vec3(1.35)) * 1.25;
    if (foot == 2) c = c * 1.0;
    int q_method = int(floor(method + 0.5));
    float cover = 0.0;
    float gf = globalFeather * 0.01;
    float go = globalOpacity * 0.01;
    float cm = colorMatch * 0.01;
    float tk = textureBlend * 0.01;
    c = b_spot(c, uv, spot1On, spot1Pos, spot1Source, spot1Radius,
               spot1Feather * gf, spot1Opacity * 0.01 * go, spot1Rotate,
               spot1Scale * 0.01, q_method, cm, tk, cover);
    c = b_spot(c, uv, spot2On, spot2Pos, spot2Source, spot2Radius,
               spot2Feather * gf, spot2Opacity * 0.01 * go, spot2Rotate,
               spot2Scale * 0.01, q_method, cm, tk, cover);
    c = b_spot(c, uv, spot3On, spot3Pos, spot3Source, spot3Radius,
               spot3Feather * gf, spot3Opacity * 0.01 * go, spot3Rotate,
               spot3Scale * 0.01, q_method, cm, tk, cover);
    c = b_spot(c, uv, spot4On, spot4Pos, spot4Source, spot4Radius,
               spot4Feather * gf, spot4Opacity * 0.01 * go, spot4Rotate,
               spot4Scale * 0.01, q_method, cm, tk, cover);
    // detail restore + edge blend inside repaired area
    vec3 detail = orig.rgb - fx_straight(fx_blur_src(uv, 3.0, 12)).rgb;
    c = max(c + detail * detailRestore * 0.01 * cover * 0.5, vec3(0.0));
    vec3 soft = fx_straight(fx_blur_src(uv, 5.0, 14)).rgb;
    c = mix(c, soft, edgeBlend * 0.01 * cover * (1.0 - cover) * 1.6);
    c = b_grain(c, uv, grainMatch * cover, grainSize, 16.0, grainSeed, 1.0,
                vec3(0.9, 1.0, 0.55));
    c = mix(orig.rgb, c, strength * 0.01);
    if (showOverlay > 0.5) {
        float ring = 0.0;
        ring = max(ring, 1.0 - smoothstep(1.5, 3.5,
                   abs(length((uv - spot1Pos) * aurea.region.zw) - spot1Radius)));
        ring = max(ring, 1.0 - smoothstep(1.5, 3.5,
                   abs(length((uv - spot2Pos) * aurea.region.zw) - spot2Radius))
                   * spot2On);
        ring = max(ring, 1.0 - smoothstep(1.5, 3.5,
                   abs(length((uv - spot3Pos) * aurea.region.zw) - spot3Radius))
                   * spot3On);
        ring = max(ring, 1.0 - smoothstep(1.5, 3.5,
                   abs(length((uv - spot4Pos) * aurea.region.zw) - spot4Radius))
                   * spot4On);
        c = mix(c, vec3(0.95, 0.45, 0.1), ring * 0.9);
    }
    return fx_out(gx_finish(vec4(max(c, vec3(0.0)), orig.a), orig, uv));
}
"""
spot_presets = [
    ("Single Blemish", {"method": 2, "spot1Radius": 34, "spot1Feather": 55}),
    ("Two Spots", {"spot2On": True, "method": 3}),
    ("Four Spots", {"spot2On": True, "spot3On": True, "spot4On": True}),
    ("Wall Socket Removal", {"method": 0, "spot1Radius": 72, "colorMatch": 72}),
    ("Logo Cleanup", {"method": 1, "spot1Radius": 96, "spot1Scale": 130}),
    ("Texture Repair Skin", {"method": 2, "textureBlend": 78, "detailRestore": 54, "grainMatch": 44}),
    ("Fill Patch", {"method": 4, "spot1Radius": 84, "edgeBlend": 68}),
    ("Rotated Clone", {"spot1Rotate": 28, "method": 0}),
    ("Scaled Clone", {"spot1Scale": 160, "method": 3}),
    ("Soft Feather", {"globalFeather": 190, "edgeBlend": 66}),
    ("Hard Edge Patch", {"globalFeather": 32, "spot1Feather": 12}),
    ("Show Overlay", {"showOverlay": True, "spot2On": True}),
    ("Log Footage", {"myFootageIs": 1, "method": 2}),
]

# ============================= KING PIN ===================================
kingpin_params = [
    L("insertLayer", "Insert Layer (Optional)"),
    P("cornerTL", "Corner Pin: Top Left", [0.14, 0.16]),
    P("cornerTR", "Corner Pin: Top Right", [0.86, 0.10]),
    P("cornerBR", "Corner Pin: Bottom Right", [0.90, 0.88]),
    P("cornerBL", "Corner Pin: Bottom Left", [0.10, 0.82]),
    F("meshSubdiv", "Mesh Subdivision", 12, 1, 40),
    F("meshBulge", "Mesh Bulge (%)", 0, -100, 100),
    F("edgeFeather", "Edge Feather (px)", 3, 0, 60),
    F("opacity", "Insert Opacity (%)", 100, 0, 100),
    E("compositeMode", "Composite", ["Over Source", "Insert Only",
        "Multiply", "Screen"], 0),
    F("motionBlur", "Motion Blur Feel (%)", 18, 0, 100),
    A("motionAngle", "Motion Blur Angle", 90),
    F("shutterSamples", "Shutter Samples", 7, 1, 16),
    F("colorMatch", "Color Match to Plate (%)", 36, 0, 100),
    F("lightWrap", "Light Wrap (%)", 30, 0, 100),
    F("wrapSize", "Light Wrap Size (px)", 20, 1, 120),
    F("grainMatch", "Grain Match (%)", 28, 0, 100),
    F("grainSize", "Grain Size (px)", 1.6, 0.4, 9),
    F("grainSeed", "Grain Seed", 61, 0, 999),
    F("insertExposure", "Insert Exposure (stops)", 0, -3, 3),
    F("insertSaturation", "Insert Saturation (%)", 102, 0, 250),
    F("insertContrast", "Insert Contrast (%)", 5, -100, 100),
    F("insertTemp", "Insert Temperature", 0, -100, 100),
    F("blurMatch", "Blur Match (px)", 1.2, 0, 30),
    F("perspectiveStrength", "Perspective Strength (%)", 100, 0, 150),
    F("scaleInsert", "Insert Scale (%)", 100, 10, 400),
    P("insertOffset", "Insert Offset", [0.5, 0.5]),
    F("shadowAmt", "Contact Shadow (%)", 20, 0, 100),
    F("shadowOffsetX", "Shadow Offset X (px)", 5, -80, 80),
    F("shadowOffsetY", "Shadow Offset Y (px)", 8, -80, 80),
    F("shadowSoftness", "Shadow Softness (px)", 14, 1, 90),
    B("showMesh", "Show Mesh Overlay", False),
    F("strength", "Strength (%)", 100, 0, 100),
    E("quality", "Quality", ["Fast", "Medium", "High", "Ultra"], 2),
    F("edgeErode", "Edge Erode (px)", 0.8, -8, 20),
    F("hazeMatch", "Haze Match (%)", 14, 0, 100),
    C("hazeColor", "Haze Color", "#8fa5b5"),
    F("vignette", "Vignette (%)", 8, -100, 100),
    F("sharpenAmt", "Sharpen Insert (%)", 18, 0, 200),
] + FINISH

kingpin_p1 = r"""
vec4 aurea_main(vec2 uv){
    return fx_blur_src(uv, max(wrapSize, shadowSoftness), gx_taps(quality));
}
"""
kingpin_final = r"""
vec2 b_quad_uv(vec2 p, vec2 tl, vec2 tr, vec2 br, vec2 bl){
    // inverse bilinear quad mapping via Newton iterations (own maths)
    vec2 q = vec2(0.5);
    for (int i = 0; i < 8; ++i) {
        vec2 top = mix(tl, tr, q.x);
        vec2 bot = mix(bl, br, q.x);
        vec2 pos = mix(top, bot, q.y);
        vec2 dX = mix(tr - tl, br - bl, q.y);
        vec2 dY = bot - top;
        vec2 err = p - pos;
        float det = dX.x * dY.y - dX.y * dY.x;
        if (abs(det) < 1e-7) break;
        q += vec2((err.x * dY.y - err.y * dX.y) / det,
                  (dX.x * err.y - dY.x * err.x) / det);
        q = clamp(q, vec2(-0.6), vec2(1.6));
    }
    return q;
}
vec4 aurea_main(vec2 uv){
    vec4 orig = fx_straight(fx_src(uv));
    vec2 q = b_quad_uv(uv, cornerTL, cornerTR, cornerBR, cornerBL);
    // mesh bulge: sinusoidal warp across subdivided mesh
    float subdiv = max(meshSubdiv, 1.0);
    vec2 cell = fract(q * subdiv);
    float bulge = sin(cell.x * AUREA_PI) * sin(cell.y * AUREA_PI);
    vec2 qWarp = q + (q - 0.5) * bulge * meshBulge * 0.0012;
    qWarp = mix(vec2(0.5), qWarp, perspectiveStrength * 0.01);
    vec2 insertUv = insertOffset + (qWarp - 0.5) / max(scaleInsert * 0.01, 0.05);
    float inside = step(0.0, q.x) * step(q.x, 1.0)
                 * step(0.0, q.y) * step(q.y, 1.0);
    vec2 edgeDist = min(q, 1.0 - q) * aurea.region.zw;
    float edgePx = min(edgeDist.x, edgeDist.y) - edgeErode;
    float matte = inside * smoothstep(-edgeFeather, edgeFeather, edgePx);
    // sample insert (layer or the source itself warped) + motion blur feel
    vec4 insert = vec4(0.0);
    int samples = int(clamp(shutterSamples, 1.0, 16.0));
    vec2 mDir = fx_dir(motionAngle) * motionBlur * 0.01 * 14.0;
    for (int i = 0; i < 16; ++i) {
        if (i >= samples) break;
        float t = samples > 1 ? float(i) / float(samples - 1) - 0.5 : 0.0;
        vec2 suv = insertUv + fx_uv(mDir * t);
        vec4 s = insertLayer_connected
            ? fx_straight(textureLod(insertLayer, suv, 0.0))
            : fx_straight(fx_src(suv));
        insert += s / float(samples);
    }
    if (blurMatch > 0.3 && !insertLayer_connected) {
        vec3 b = fx_straight(fx_blur_src(insertUv, blurMatch, 14)).rgb;
        insert.rgb = mix(insert.rgb, b, 0.6);
    }
    vec3 ins = insert.rgb * exp2(insertExposure);
    ins = b_temp(ins, insertTemp, 0.0);
    ins = gx_sat(gx_contrast(ins, insertContrast * 0.01),
                 insertSaturation * 0.01);
    if (sharpenAmt > 0.1) {
        vec3 b = fx_straight(fx_blur_src(insertUv, 2.0, 10)).rgb;
        ins = max(ins + (insert.rgb - b) * sharpenAmt * 0.008, vec3(0.0));
    }
    // colour / haze match to plate around the pin
    vec3 plateAvg = fx_straight(textureLod(fxa, uv, 0.0)).rgb;
    vec3 matchTint = plateAvg / max(fx_luma(plateAvg), 0.01);
    ins *= mix(vec3(1.0), matchTint, colorMatch * 0.01 * 0.5);
    ins = mix(ins, hazeColor.rgb * 1.2, hazeMatch * 0.01 * 0.35);
    float edgeBand = b01(smoothstep(26.0, 0.0, abs(edgePx)) * inside);
    ins += plateAvg * edgeBand * lightWrap * 0.01 * 0.8;
    float a = matte * insert.a * opacity * 0.01;
    vec3 comp = orig.rgb;
    // contact shadow under insert
    vec2 shQ = b_quad_uv(uv - fx_uv(vec2(shadowOffsetX, shadowOffsetY)),
                         cornerTL, cornerTR, cornerBR, cornerBL);
    float shIn = step(0.0, shQ.x) * step(shQ.x, 1.0)
               * step(0.0, shQ.y) * step(shQ.y, 1.0);
    comp *= 1.0 - shIn * (1.0 - a) * shadowAmt * 0.01 * 0.65
            * clamp(18.0 / max(shadowSoftness, 1.0), 0.25, 1.0);
    int cmode = int(floor(compositeMode + 0.5));
    if (cmode == 0) comp = mix(comp, ins, a);
    if (cmode == 1) comp = ins * a;
    if (cmode == 2) comp = mix(comp, comp * ins * 2.2, a);
    if (cmode == 3) comp = mix(comp, 1.0 - (1.0 - comp) * (1.0 - ins), a);
    float alpha = cmode == 1 ? a : max(orig.a, a);
    comp = b_grain(comp, uv, grainMatch * max(a, 0.25), grainSize, 18.0,
                   grainSeed, 1.0, vec3(0.9, 1.0, 0.55));
    comp = b_vig(comp, uv, vignette, 58.0, 66.0, vec2(0.5));
    comp = mix(orig.rgb, comp, strength * 0.01);
    if (showMesh > 0.5) {
        vec2 g = abs(fract(q * subdiv) - 0.5);
        float line = smoothstep(0.46, 0.5, max(g.x, g.y)) * inside;
        comp = mix(comp, vec3(0.2, 0.9, 0.5), line * 0.85);
    }
    return fx_out(gx_finish(vec4(max(comp, vec3(0.0)), alpha), orig, uv));
}
"""
kingpin_presets = [
    ("Sign Replacement", {"colorMatch": 48, "lightWrap": 38, "grainMatch": 36}),
    ("Screen Insert", {"edgeFeather": 1.5, "insertExposure": 0.15, "sharpenAmt": 30}),
    ("Billboard Perspective", {"cornerTL": [0.08, 0.22], "cornerTR": [0.92, 0.06], "cornerBR": [0.88, 0.78], "cornerBL": [0.16, 0.92]}),
    ("Floor Graphic", {"cornerTL": [0.24, 0.52], "cornerTR": [0.76, 0.52], "cornerBR": [0.96, 0.96], "cornerBL": [0.04, 0.96], "shadowAmt": 34}),
    ("Wall Poster", {"cornerTL": [0.2, 0.14], "cornerTR": [0.8, 0.18], "cornerBR": [0.78, 0.84], "cornerBL": [0.22, 0.8]}),
    ("Motion Blur Pan", {"motionBlur": 72, "motionAngle": 90, "shutterSamples": 12}),
    ("Mesh Bulge Surface", {"meshBulge": 58, "meshSubdiv": 8, "showMesh": True}),
    ("Show Mesh", {"showMesh": True, "meshSubdiv": 16}),
    ("Multiply Tattoo", {"compositeMode": 2, "opacity": 82, "colorMatch": 30}),
    ("Screen Glow Sign", {"compositeMode": 3, "insertExposure": 0.4, "lightWrap": 52}),
    ("Insert Only", {"compositeMode": 1}),
    ("Hazy Distance", {"hazeMatch": 52, "blurMatch": 5.0, "insertSaturation": 82}),
    ("Tight Feather", {"edgeFeather": 0.8, "edgeErode": 1.6}),
]

# ======================= LENS DISTORTION MATCHER ==========================
lens_params = [
    E("mode", "Mode", ["Undistort", "Match Distortion", "Redistort",
        "Grid Check"], 0),
    E("lensType", "Lens Type", ["Standard", "Wide Angle", "GoPro / Action",
        "Fisheye", "Anamorphic", "Telephoto"], 1),
    F("k1", "Radial Distortion k1", -0.22, -1.2, 1.2),
    F("k2", "Higher Order k2", 0.05, -0.8, 0.8),
    F("k3", "Higher Order k3", 0.0, -0.5, 0.5),
    F("tangentialX", "Tangential p1", 0.0, -0.3, 0.3),
    F("tangentialY", "Tangential p2", 0.0, -0.3, 0.3),
    P("opticalCenter", "Optical Center", [0.5, 0.5]),
    F("scale", "Scale (%)", 104, 40, 260),
    F("anamorphicSqueeze", "Anamorphic Squeeze", 1.0, 0.5, 2.2),
    F("focalLength", "Focal Length (mm)", 24, 6, 200),
    F("sensorWidth", "Sensor Width (mm)", 36, 8, 70),
    F("caCorrection", "Chromatic Aberration Correction (px)", 1.6, -12, 12),
    F("caRedScale", "CA: Red Scale (%)", 100.12, 96, 104),
    F("caBlueScale", "CA: Blue Scale (%)", 99.88, 96, 104),
    E("edges", "Edges", ["Transparent", "Extend Edge Pixels",
        "Wrap Around", "Mirror"], 1),
    F("vignetteCorrection", "Vignette Correction (%)", 24, -100, 100),
    F("vignetteSize", "Vignette Size (%)", 58, 0, 100),
    F("vignetteFeather", "Vignette Feather (%)", 68, 1, 100),
    F("gridAmount", "Grid Overlay (%)", 0, 0, 100),
    F("gridSpacing", "Grid Spacing (px)", 64, 8, 320),
    C("gridColor", "Grid Color", "#35e08a"),
    F("straightenAmount", "Straighten Amount (%)", 100, 0, 150),
    F("cropAmount", "Crop to Valid (%)", 0, 0, 100),
    F("sharpenAmt", "Sharpen After Warp (%)", 22, 0, 200),
    F("blurMatch", "Blur Match (px)", 0.8, 0, 24),
    F("exposure", "Exposure (stops)", 0, -2, 2),
    F("saturation", "Saturation (%)", 101, 0, 250),
    F("contrast", "Contrast (%)", 4, -100, 100),
    F("grainMatch", "Grain Match (%)", 12, 0, 100),
    F("grainSize", "Grain Size (px)", 1.5, 0.4, 9),
    F("grainSeed", "Grain Seed", 71, 0, 999),
    F("strength", "Strength (%)", 100, 0, 100),
    E("quality", "Quality", ["Fast", "Medium", "High", "Ultra"], 2),
    F("centerShiftX", "Center Shift X (px)", 0, -200, 200),
    F("centerShiftY", "Center Shift Y (px)", 0, -200, 200),
    F("rotation", "Rotation (deg)", 0, -45, 45),
    F("matchK1", "Match: Target k1", -0.1, -1.2, 1.2),
    F("matchScale", "Match: Target Scale (%)", 100, 40, 260),
    B("showCenter", "Show Optical Center", False),
] + FINISH

lens_final = r"""
vec2 b_lens_map(vec2 uv, float kk1, float kk2, float kk3, float dirK){
    float aspect = aurea.region.z / max(aurea.region.w, 1.0);
    vec2 center = opticalCenter + fx_uv(vec2(centerShiftX, centerShiftY));
    vec2 d = (uv - center) * vec2(aspect, 1.0);
    d.x /= max(anamorphicSqueeze, 0.05);
    float r2 = dot(d, d);
    float radial = 1.0 + dirK * (kk1 * r2 + kk2 * r2 * r2
                                 + kk3 * r2 * r2 * r2)
                 * straightenAmount * 0.01;
    vec2 tang = vec2(2.0 * tangentialX * d.x * d.y
                     + tangentialY * (r2 + 2.0 * d.x * d.x),
                     tangentialX * (r2 + 2.0 * d.y * d.y)
                     + 2.0 * tangentialY * d.x * d.y) * dirK;
    vec2 mapped = d * radial + tang;
    mapped.x *= max(anamorphicSqueeze, 0.05);
    return center + mapped / vec2(aspect, 1.0);
}
vec4 aurea_main(vec2 uv){
    vec4 orig = fx_straight(fx_src(uv));
    int md = int(floor(mode + 0.5));
    int lt = int(floor(lensType + 0.5));
    float typeK = 1.0;
    if (lt == 1) typeK = 1.35;
    if (lt == 2) typeK = 2.1;
    if (lt == 3) typeK = 2.9;
    if (lt == 4) typeK = 0.8;
    if (lt == 5) typeK = 0.35;
    float focalK = clamp(24.0 / max(focalLength, 1.0), 0.25, 3.0)
                 * clamp(sensorWidth / 36.0, 0.4, 2.0);
    float effK1 = k1 * typeK * focalK;
    float effK2 = k2 * typeK;
    float effK3 = k3 * typeK;
    float dirK = (md == 2) ? -1.0 : 1.0;
    vec2 center = opticalCenter + fx_uv(vec2(centerShiftX, centerShiftY));
    vec2 suv = b_lens_map(uv, effK1, effK2, effK3, dirK);
    if (md == 1) {
        // match: undistort by own lens, redistort by target lens
        vec2 flatUv = b_lens_map(uv, effK1, effK2, effK3, 1.0);
        suv = b_lens_map(flatUv, matchK1 * typeK, effK2 * 0.5, 0.0, -1.0);
        suv = center + (suv - center) * (100.0 / max(matchScale, 1.0));
    }
    suv = center + (suv - center) * (100.0 / max(scale, 1.0));
    if (abs(rotation) > 0.01)
        suv = center + fx_rot(suv - center, rotation * AUREA_PI / 180.0);
    suv = mix(uv, suv, strength * 0.01);
    // chromatic aberration correction: radial channel scaling
    vec2 caDir = (suv - center);
    float caAmt = caCorrection * 0.0012;
    vec2 uvR = center + caDir * (caRedScale * 0.01 + caAmt);
    vec2 uvB = center + caDir * (caBlueScale * 0.01 - caAmt);
    vec3 c;
    float alpha;
    vec4 sG = fx_straight(fx_src(gx_edge_uv(suv, edges)));
    vec4 sR = fx_straight(fx_src(gx_edge_uv(uvR, edges)));
    vec4 sB = fx_straight(fx_src(gx_edge_uv(uvB, edges)));
    c = vec3(sR.r, sG.g, sB.b);
    alpha = sG.a;
    if (edges < 0.5) {
        float inFrame = step(0.0, suv.x) * step(suv.x, 1.0)
                      * step(0.0, suv.y) * step(suv.y, 1.0);
        alpha *= inFrame;
    }
    if (blurMatch > 0.3) {
        vec3 b = fx_straight(fx_blur_src(suv, blurMatch, gx_taps(quality))).rgb;
        c = mix(c, b, 0.55);
    }
    if (sharpenAmt > 0.1) {
        vec3 b = fx_straight(fx_blur_src(suv, 2.0, 12)).rgb;
        c = max(c + (sG.rgb - b) * sharpenAmt * 0.008, vec3(0.0));
    }
    // vignette correction (negative of a vignette) / add
    c = b_vig(c, uv, -vignetteCorrection, vignetteSize, vignetteFeather,
              opticalCenter);
    c *= exp2(exposure);
    c = gx_sat(gx_contrast(c, contrast * 0.01), saturation * 0.01);
    if (cropAmount > 0.1) {
        vec2 half_ = vec2(0.5) * (1.0 - cropAmount * 0.0035);
        float inCrop = step(abs(uv.x - 0.5), half_.x)
                     * step(abs(uv.y - 0.5), half_.y);
        alpha *= inCrop;
        c *= inCrop;
    }
    c = b_grain(c, uv, grainMatch, grainSize, 16.0, grainSeed, 1.0,
                vec3(0.9, 1.0, 0.55));
    float gridK = gridAmount * 0.01;
    if (md == 3) gridK = max(gridK, 0.85);
    if (gridK > 0.01) {
        vec2 gp = fx_px(uv) / max(gridSpacing, 4.0);
        vec2 gl = abs(fract(gp) - 0.5);
        float line = smoothstep(0.44, 0.5, max(gl.x, gl.y));
        float diag = abs(fract((gp.x + gp.y) * 0.5) - 0.5);
        line = max(line, smoothstep(0.47, 0.5, diag) * 0.5);
        c = mix(c, gridColor.rgb * 1.6, line * gridK);
        alpha = max(alpha, line * gridK);
    }
    if (showCenter > 0.5) {
        float d = length((uv - center) * aurea.region.zw);
        float cross_ = smoothstep(2.0, 1.0, min(abs((uv.x - center.x)
                       * aurea.region.z), abs((uv.y - center.y)
                       * aurea.region.w))) * step(d, 42.0);
        c = mix(c, vec3(0.95, 0.3, 0.2), cross_ * 0.9);
        alpha = max(alpha, cross_);
    }
    return fx_out(gx_finish(vec4(max(c, vec3(0.0)), alpha), orig, uv));
}
"""
lens_presets = [
    ("Undistort Wide", {"mode": 0, "lensType": 1, "k1": -0.28, "scale": 108}),
    ("GoPro Flatten", {"mode": 0, "lensType": 2, "k1": -0.34, "k2": 0.1, "scale": 118, "focalLength": 16}),
    ("Fisheye Straighten", {"mode": 0, "lensType": 3, "k1": -0.42, "scale": 132}),
    ("Match To Plate", {"mode": 1, "matchK1": -0.16, "matchScale": 102}),
    ("Redistort CG", {"mode": 2, "k1": -0.3, "lensType": 2}),
    ("Grid Check", {"mode": 3, "gridSpacing": 48}),
    ("Anamorphic Desqueeze", {"lensType": 4, "anamorphicSqueeze": 1.33, "k1": -0.12}),
    ("CA Cleanup", {"caCorrection": 4.5, "caRedScale": 100.3, "caBlueScale": 99.7, "sharpenAmt": 36}),
    ("Vignette Fix", {"vignetteCorrection": 62, "vignetteSize": 46}),
    ("Telephoto Mild", {"lensType": 5, "focalLength": 85, "k1": -0.06, "scale": 101}),
    ("Crop To Valid", {"cropAmount": 64, "scale": 112, "edges": 0}),
    ("Show Center", {"showCenter": True, "gridAmount": 55}),
    ("Strong Barrel Add", {"mode": 2, "k1": 0.34, "lensType": 1, "scale": 96}),
]


# ============================ V3 PASS (group B) ===========================
# Full-original-control additions (researched 2026-12-19, see
# docs/research/claude_gx.md group B + Maxon help): missing original tools /
# sub-controls inserted BEFORE the generic FINISH + gx_v3_ext sections, each
# wired functionally in the final pass. A default-on section toggle carries
# visible_if so the long list stays collapsible. Defaults are neutral (or
# promo-small) so the established default look is preserved.
def v3(params, body, toggle, label, extra, glsl):
    assert params[-12]["id"] == "finishExposure", "FINISH must be last"
    ids = {p["id"] for p in params}
    for p in extra:
        assert p["id"] not in ids, f"v3 dup {p['id']}"
        ids.add(p["id"])
    extra = [dict(p, visible_if={"param": toggle, "equals": True})
             for p in extra]
    params = params[:-12] + [B(toggle, label, True)] + extra + params[-12:]
    marker = "    return fx_out"
    assert marker in body
    body = body.replace(marker,
                        f"    if ({toggle} > 0.5) {{\n{glsl}\n    }}\n"
                        + marker, 1)
    return params, body

# ---- Looks: missing Subject/Matte/Lens/Camera tools ----------------------
looks_params, looks_final = v3(
    looks_params, looks_final, "v3ShowTools", "Show: Looks Tool Chain", [
    F("fillLightAmt", "Subject: Fill Light (%)", 10, -100, 100),
    F("fillLightRange", "Subject: Fill Light Range (%)", 50, 0, 100),
    F("spotExpAmt", "Subject: Spot Exposure (stops)", 0, -3, 3),
    P("spotExpPos", "Subject: Spot Exposure Center", [0.5, 0.45]),
    F("spotExpSize", "Subject: Spot Exposure Size (%)", 45, 1, 150),
    F("spotExpFeather", "Subject: Spot Feather (%)", 60, 0, 100),
    F("gradExpAmt", "Matte: Grad Exposure (stops)", 0, -3, 3),
    A("gradExpAngle", "Matte: Grad Exposure Angle", 0),
    F("gradExpPos", "Matte: Grad Exposure Position (%)", 50, 0, 100),
    F("gradExpFeather", "Matte: Grad Feather (%)", 60, 0, 100),
    F("crushAmt", "Camera: Crush (%)", 0, -100, 100),
    F("crushRange", "Camera: Crush Range (%)", 40, 0, 100),
    F("colorContrastAmt", "Subject: Color Contrast (%)", 0, -100, 100),
    F("subjectHue", "Subject: Hue Shift (deg)", 0, -180, 180),
    F("matteFilterAmt", "Matte: Color Filter (%)", 0, 0, 100),
    C("matteFilterColor", "Matte: Color Filter Color", "#d8a04a"),
    F("skyFilterAmt", "Matte: Sky Filter (%)", 0, 0, 100),
    C("skyFilterColor", "Matte: Sky Filter Color", "#4a6a8a"),
    F("skyFilterPos", "Matte: Sky Filter Position (%)", 35, 0, 100),
    F("skyFilterFeather", "Matte: Sky Feather (%)", 50, 0, 100),
    F("lightflexAmt", "Matte: Lightflex (%)", 0, -100, 100),
    F("lightflexRange", "Matte: Lightflex Range (%)", 50, 0, 100),
    F("starFilterAmt", "Lens: Star Filter (%)", 0, 0, 200),
    F("starFilterSize", "Lens: Star Filter Size (px)", 40, 2, 240),
    F("starFilterThresh", "Lens: Star Threshold (%)", 60, 0, 100),
    A("starFilterAngle", "Lens: Star Filter Angle", 0),
    C("starFilterColor", "Lens: Star Filter Color", "#ffe8c8"),
    I("starFilterPoints", "Lens: Star Points", 4, 2, 8),
    F("anaFlareAmt", "Lens: Anamorphic Flare (%)", 0, 0, 200),
    F("anaFlareLength", "Lens: Anamorphic Length (%)", 60, 1, 200),
    C("anaFlareColor", "Lens: Anamorphic Color", "#7ab8ff"),
    F("swingTiltAmt", "Lens: Swing-Tilt (%)", 0, 0, 100),
    A("swingTiltAngle", "Lens: Swing-Tilt Angle", 0),
    F("swingTiltFocus", "Lens: Swing-Tilt Focus (%)", 50, 0, 100),
    F("swingTiltFeather", "Lens: Swing-Tilt Feather (%)", 40, 0, 100),
    F("deflareAmt", "Lens: Deflare (%)", 0, 0, 100),
    F("shutterStreakAmt", "Camera: Shutter Streak (%)", 0, 0, 200),
    F("shutterStreakLen", "Camera: Shutter Streak Length (px)", 40, 2, 240),
    F("twoStripAmt", "Camera: 2-Strip Process (%)", 0, 0, 100),
    F("threeStripAmt", "Camera: 3-Strip Process (%)", 0, 0, 100),
    F("negBleachAmt", "Camera: Neg Bleach Bypass (%)", 0, 0, 100),
    F("printBleachAmt", "Post: Print Bleach Bypass (%)", 0, 0, 100),
    E("inputColorSpace", "Input Color Space", ["Video", "Log", "Linear"], 0),
    ], r"""
        float v_lum = pow(b01(fx_luma(c)), 0.4545);
        float v_sh = 1.0 - smoothstep(0.0, 0.15 + fillLightRange * 0.008, v_lum);
        c *= 1.0 + fillLightAmt * 0.01 * v_sh * 0.7;
        vec2 v_sd = (uv - spotExpPos) * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
        float v_spot = 1.0 - smoothstep(spotExpSize * 0.005,
            spotExpSize * 0.005 + max(spotExpFeather * 0.006, 0.02), length(v_sd));
        c *= exp2(spotExpAmt * v_spot);
        float v_gd = dot(uv - 0.5, fx_dir(gradExpAngle)) + 0.5;
        float v_grad = smoothstep(gradExpPos * 0.01 - max(gradExpFeather * 0.005, 0.02),
                                  gradExpPos * 0.01 + max(gradExpFeather * 0.005, 0.02), v_gd);
        c *= exp2(gradExpAmt * v_grad);
        float v_cr = 1.0 - smoothstep(0.0, 0.1 + crushRange * 0.006, v_lum);
        c = max(c - vec3(crushAmt * 0.0012) * v_cr, vec3(0.0));
        c = gx_sat(c, 1.0 + colorContrastAmt * 0.01 * (abs(v_lum - 0.5) * 1.4));
        c = gx_hue(c, subjectHue);
        c = mix(c, c * matteFilterColor.rgb * 2.2, matteFilterAmt * 0.01 * 0.7);
        float v_sky = 1.0 - smoothstep(skyFilterPos * 0.01 - max(skyFilterFeather * 0.004, 0.02),
                                       skyFilterPos * 0.01 + max(skyFilterFeather * 0.004, 0.02), uv.y);
        c = mix(c, c * skyFilterColor.rgb * 2.0, skyFilterAmt * 0.01 * v_sky * 0.8);
        float v_lf = smoothstep(0.5 - lightflexRange * 0.005, 0.5 + lightflexRange * 0.005, v_lum);
        c *= 1.0 + lightflexAmt * 0.01 * (v_lf - 0.5) * 0.8;
        vec3 v_bright = fx_straight(textureLod(fxa, uv, 0.0)).rgb;
        float v_bk = smoothstep(starFilterThresh * 0.01, starFilterThresh * 0.01 + 0.35,
                                pow(b01(fx_luma(v_bright)), 0.4545));
        if (starFilterAmt > 0.1) {
            vec3 v_star = vec3(0.0);
            for (int v_i = 0; v_i < 8; ++v_i) {
                if (float(v_i) >= starFilterPoints) break;
                float v_a = starFilterAngle + float(v_i) * 6.2831853 / max(starFilterPoints, 1.0);
                vec2 v_o = fx_rot(vec2(starFilterSize * 0.5, 0.0), v_a);
                v_star += fx_straight(textureLod(fxa, uv + fx_uv(v_o), 0.0)).rgb
                        + fx_straight(textureLod(fxa, uv - fx_uv(v_o), 0.0)).rgb;
            }
            c += v_star / max(starFilterPoints, 1.0) * starFilterColor.rgb
               * starFilterAmt * 0.01 * v_bk;
        }
        if (anaFlareAmt > 0.1) {
            vec3 v_ana = fx_straight(textureLod(fxa,
                uv + fx_uv(vec2(anaFlareLength * 0.9, 0.0)), 0.0)).rgb
                + fx_straight(textureLod(fxa,
                uv - fx_uv(vec2(anaFlareLength * 0.9, 0.0)), 0.0)).rgb;
            c += v_ana * 0.5 * anaFlareColor.rgb * anaFlareAmt * 0.01 * (0.3 + v_bk);
        }
        if (swingTiltAmt > 0.1) {
            vec3 v_blur = fx_straight(fx_blur_src(uv, 14.0, 16)).rgb;
            float v_axis = dot(uv - 0.5, fx_dir(swingTiltAngle)) + 0.5;
            float v_off = smoothstep(swingTiltFeather * 0.004,
                swingTiltFeather * 0.004 + 0.25, abs(v_axis - swingTiltFocus * 0.01));
            c = mix(c, v_blur, swingTiltAmt * 0.01 * v_off);
        }
        c = max(c - v_bright * deflareAmt * 0.01 * 0.55, vec3(0.0));
        if (shutterStreakAmt > 0.1) {
            vec3 v_streak = fx_straight(textureLod(fxa,
                uv + fx_uv(vec2(0.0, shutterStreakLen * 0.5)), 0.0)).rgb
                + fx_straight(textureLod(fxa,
                uv - fx_uv(vec2(0.0, shutterStreakLen * 0.5)), 0.0)).rgb;
            c += v_streak * 0.5 * shutterStreakAmt * 0.01 * v_bk;
        }
        vec3 v_two = vec3(c.r * 0.85 + c.g * 0.3, c.g * 0.75 + c.b * 0.2,
                          c.b * 0.55 + c.r * 0.25);
        c = mix(c, gx_sat(v_two, 0.82), twoStripAmt * 0.01);
        vec3 v_three = vec3(c.r * 1.12, c.g * 1.02, c.b * 1.14);
        c = mix(c, gx_contrast(gx_sat(v_three, 1.18), 0.14), threeStripAmt * 0.01);
        float v_bleach = max(negBleachAmt, printBleachAmt) * 0.01;
        c = mix(c, gx_contrast(gx_sat(c, 0.45), 0.3), v_bleach);
        int v_cs = int(floor(inputColorSpace + 0.5));
        if (v_cs == 1) c = pow(max(c, vec3(0.0)), vec3(1.7)) * 1.25;
        if (v_cs == 2) c = pow(max(c, vec3(0.0)), vec3(0.62)) * 0.85;
        c = max(c, vec3(0.0));""")

# ---- Colorista: 8-dot HSL, Saturation EQ, curves, key/power-mask --------
colorista_params, colorista_final = v3(
    colorista_params, colorista_final, "v3ShowSecondary",
    "Show: HSL / EQ / Secondary", [
    F("hslCyanHue", "HSL Cyans: Hue (deg)", 0, -60, 60),
    F("hslCyanSat", "HSL Cyans: Saturation (%)", 100, 0, 300),
    F("hslCyanLum", "HSL Cyans: Lightness (%)", 100, 0, 300),
    F("hslMagentaHue", "HSL Magentas: Hue (deg)", 0, -60, 60),
    F("hslMagentaSat", "HSL Magentas: Saturation (%)", 100, 0, 300),
    F("hslMagentaLum", "HSL Magentas: Lightness (%)", 100, 0, 300),
    F("hslOrangeHue", "HSL Oranges: Hue (deg)", 0, -60, 60),
    F("hslOrangeSat", "HSL Oranges: Saturation (%)", 100, 0, 300),
    F("hslOrangeLum", "HSL Oranges: Lightness (%)", 100, 0, 300),
    F("hslRedLum", "HSL Reds: Lightness (%)", 100, 0, 300),
    F("hslYellowLum", "HSL Yellows: Lightness (%)", 100, 0, 300),
    F("hslGreenLum", "HSL Greens: Lightness (%)", 100, 0, 300),
    F("hslBlueLum", "HSL Blues: Lightness (%)", 100, 0, 300),
    F("satEqShadow", "Saturation EQ: Shadows (%)", 100, 0, 300),
    F("satEqMid", "Saturation EQ: Midtones (%)", 100, 0, 300),
    F("satEqHigh", "Saturation EQ: Highlights (%)", 100, 0, 300),
    F("satEqLowSat", "Saturation EQ: Low Sat (%)", 100, 0, 300),
    F("satEqHighSat", "Saturation EQ: High Sat (%)", 100, 0, 300),
    F("curveRed", "Curves: Red", 0, -100, 100),
    F("curveGreen", "Curves: Green", 0, -100, 100),
    F("curveBlue", "Curves: Blue", 0, -100, 100),
    F("curveMaster", "Curves: Master", 0, -100, 100),
    F("keyContrast", "Key: Contrast (%)", 0, -100, 100),
    F("keyDensity", "Key: Density (%)", 0, -100, 100),
    F("keyTint", "Key: Tint (Green-Magenta)", 0, -100, 100),
    F("keyVibrance", "Key: Vibrance (%)", 0, -100, 100),
    F("keyPop", "Key: Pop (%)", 0, -100, 100),
    F("keyMatteBlur", "Key: Matte Blur (%)", 0, 0, 100),
    B("powerMaskEnable", "Power Mask: Enable", False),
    P("powerMaskCenter", "Power Mask: Center", [0.5, 0.5]),
    F("powerMaskSize", "Power Mask: Size (%)", 60, 1, 200),
    F("powerMaskFeather", "Power Mask: Feather (%)", 50, 0, 100),
    E("powerMaskShape", "Power Mask: Shape", ["Ellipse", "Rectangle"], 0),
    B("powerMaskInvert", "Power Mask: Invert", False),
    F("powerMaskExposure", "Power Mask: Exposure (stops)", 0, -3, 3),
    F("powerMaskSaturation", "Power Mask: Saturation (%)", 100, 0, 300),
    F("clarityAmt", "Clarity (%)", 10, -100, 100),
    F("toneGamma", "Gamma", 1, 0.3, 3),
    ], r"""
        c = b_hsl_range(c, 185.0, 66.0, hslCyanHue, hslCyanSat, hslCyanLum);
        c = b_hsl_range(c, 305.0, 66.0, hslMagentaHue, hslMagentaSat, hslMagentaLum);
        c = b_hsl_range(c, 32.0, 52.0, hslOrangeHue, hslOrangeSat, hslOrangeLum);
        c = b_hsl_range(c, 0.0, 62.0, 0.0, 100.0, hslRedLum);
        c = b_hsl_range(c, 55.0, 58.0, 0.0, 100.0, hslYellowLum);
        c = b_hsl_range(c, 125.0, 72.0, 0.0, 100.0, hslGreenLum);
        c = b_hsl_range(c, 222.0, 76.0, 0.0, 100.0, hslBlueLum);
        float v_lum = pow(b01(fx_luma(c)), 0.4545);
        float v_eq = mix(satEqShadow, satEqMid, smoothstep(0.05, 0.5, v_lum));
        v_eq = mix(v_eq, satEqHigh, smoothstep(0.5, 0.95, v_lum));
        float v_sat0 = fx_rgb2hsv(max(c, vec3(0.0))).y;
        v_eq *= mix(satEqLowSat, satEqHighSat, smoothstep(0.1, 0.8, v_sat0)) * 0.01;
        c = gx_sat(c, v_eq * 0.01);
        vec3 v_curve = vec3(curveRed, curveGreen, curveBlue) * 0.01
                     + vec3(curveMaster * 0.01);
        c = pow(max(c, vec3(0.0)) / 0.18, vec3(1.0) + v_curve * 0.55) * 0.18;
        if (km > 0.001) {
            vec3 v_kc = gx_contrast(c, keyContrast * 0.01);
            v_kc *= 1.0 + keyDensity * 0.006;
            v_kc = b_temp(v_kc, 0.0, keyTint);
            v_kc = gx_sat(v_kc, 1.0 + keyVibrance * 0.01 * (1.0 - v_sat0));
            v_kc = max(v_kc + (v_kc - blurC) * keyPop * 0.01, vec3(0.0));
            v_kc = mix(v_kc, blurC, keyMatteBlur * 0.01 * 0.6);
            c = mix(c, v_kc, km);
        }
        if (powerMaskEnable > 0.5) {
            vec2 v_pd = abs(uv - powerMaskCenter)
                      * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
            float v_pr = int(floor(powerMaskShape + 0.5)) == 0
                ? length(v_pd) : max(v_pd.x, v_pd.y);
            float v_pm = 1.0 - smoothstep(powerMaskSize * 0.005,
                powerMaskSize * 0.005 + max(powerMaskFeather * 0.005, 0.02), v_pr);
            if (powerMaskInvert > 0.5) v_pm = 1.0 - v_pm;
            vec3 v_pc = gx_sat(c * exp2(powerMaskExposure),
                               powerMaskSaturation * 0.01);
            c = mix(c, v_pc, v_pm);
        }
        c = max(c + (c - blurC) * clarityAmt * 0.01 * 0.55, vec3(0.0));
        c = pow(max(c, vec3(0.0)), vec3(1.0 / max(toneGamma, 0.05)));""")

# ---- Cosmo: makeup / teeth / eyes / hair / background --------------------
cosmo_params, cosmo_final = v3(
    cosmo_params, cosmo_final, "v3ShowMakeup", "Show: Makeup / Detail", [
    F("makeupStrength", "Makeup Strength (%)", 100, 0, 200),
    F("teethWhitenAmt", "Teeth Whiten (%)", 0, 0, 100),
    F("teethWhitenRange", "Teeth Whiten Range (%)", 50, 0, 100),
    F("eyeBrightenAmt", "Eye Brighten (%)", 0, 0, 100),
    F("eyeWhitenAmt", "Eye Whiten (%)", 0, 0, 100),
    F("lipColorAmt", "Lip Color (%)", 0, 0, 100),
    C("lipColor", "Lip Color", "#b05060"),
    F("blushAmt", "Blush (%)", 0, 0, 100),
    C("blushColor", "Blush Color", "#d88a7a"),
    F("contourAmt", "Contour (%)", 0, -100, 100),
    F("faceHighlightAmt", "Face Highlight (%)", 0, -100, 100),
    F("poreRefineAmt", "Pore Refine (%)", 20, 0, 100),
    F("poreSize", "Pore Size (px)", 2, 0.5, 12),
    F("freckleKeep", "Keep Freckles (%)", 50, 0, 100),
    F("moleKeep", "Keep Moles (%)", 50, 0, 100),
    F("neckSmoothAmt", "Neck Smooth (%)", 0, 0, 100),
    F("hairShineAmt", "Hair Shine (%)", 0, 0, 100),
    F("hairColorAmt", "Hair Color Richness (%)", 0, -100, 100),
    F("backgroundSoftAmt", "Background Soft (%)", 0, 0, 100),
    F("backgroundSoftSize", "Background Soft Size (px)", 18, 1, 90),
    ], r"""
        float v_skin = b_skin(orig.rgb, 26.0, 52.0, 8.0, 88.0);
        float v_mk = makeupStrength * 0.01;
        vec3 v_hsv = fx_rgb2hsv(max(orig.rgb, vec3(0.0)));
        float v_lum = pow(b01(fx_luma(orig.rgb)), 0.4545);
        float v_teeth = smoothstep(0.55, 0.9, v_lum)
            * (1.0 - smoothstep(0.12, 0.12 + teethWhitenRange * 0.005, v_hsv.y));
        c = mix(c, gx_sat(c * 1.12, 0.55), v_teeth * teethWhitenAmt * 0.01 * v_mk);
        float v_eye = smoothstep(0.35, 0.85, v_lum) * (1.0 - v_skin);
        c *= 1.0 + eyeBrightenAmt * 0.01 * v_eye * 0.35 * v_mk;
        c = mix(c, gx_sat(c, 0.6), v_eye * eyeWhitenAmt * 0.01 * 0.6 * v_mk);
        float v_lipM = b01((fx_rgb2hsv(max(orig.rgb, vec3(0.0))).y - 0.25) * 2.2)
            * (1.0 - b_huedist(v_hsv.x, 0.97) * 6.0) * v_skin;
        c = mix(c, lipColor.rgb * (0.35 + v_lum), clamp(v_lipM, 0.0, 1.0)
                * lipColorAmt * 0.01 * v_mk);
        c = mix(c, blushColor.rgb * (0.3 + v_lum * 0.9), v_skin
                * blushAmt * 0.01 * 0.35 * v_mk);
        float v_side = abs(uv.x - 0.5) * 2.0;
        c *= 1.0 - contourAmt * 0.01 * v_skin * smoothstep(0.25, 0.9, v_side) * 0.4;
        c *= 1.0 + faceHighlightAmt * 0.01 * v_skin
           * (1.0 - smoothstep(0.1, 0.65, v_side)) * smoothstep(0.3, 0.8, v_lum) * 0.4;
        if (poreRefineAmt > 0.1) {
            vec3 v_pore = fx_straight(fx_blur_src(uv, poreSize, 12)).rgb;
            float v_keep = max(freckleKeep, moleKeep) * 0.01;
            vec3 v_detail = orig.rgb - v_pore;
            c = mix(c, c - v_detail * 0.6, v_skin * poreRefineAmt * 0.01
                    * (1.0 - v_keep * step(0.08, length(v_detail))));
        }
        float v_neck = v_skin * smoothstep(0.62, 0.95, uv.y);
        if (neckSmoothAmt > 0.1) {
            vec3 v_soft = fx_straight(fx_blur_src(uv, 9.0, 16)).rgb;
            c = mix(c, v_soft, v_neck * neckSmoothAmt * 0.01 * 0.7);
        }
        float v_hair = (1.0 - v_skin) * (1.0 - smoothstep(0.05, 0.42, v_lum));
        c += vec3(pow(v_lum, 3.0)) * hairShineAmt * 0.01 * v_hair * 0.8;
        c = mix(c, gx_sat(c, 1.0 + hairColorAmt * 0.01), v_hair);
        if (backgroundSoftAmt > 0.1) {
            vec3 v_bg = fx_straight(fx_blur_src(uv, backgroundSoftSize, 20)).rgb;
            c = mix(c, v_bg, (1.0 - v_skin) * backgroundSoftAmt * 0.01);
        }
        c = max(c, vec3(0.0));""")

# ---- Mojo: preset style, protect hues, tint colours ----------------------
mojo_params, mojo_final = v3(
    mojo_params, mojo_final, "v3ShowProtect", "Show: Protect / Style", [
    E("mojoPresetStyle", "Preset Style", ["Custom", "Blockbuster",
        "Western", "Noir", "Romance", "Horror"], 0),
    F("skinOverlayOpacity", "Skin Overlay Opacity (%)", 60, 0, 100),
    F("correctionStrength", "Corrections Strength (%)", 100, 0, 200),
    C("highlightTintColor", "Highlight Tint Color", "#e8a860"),
    C("shadowTintColor", "Shadow Tint Color", "#2a5a6e"),
    F("midtoneWarmAmt", "Midtone Warm (%)", 0, -100, 100),
    F("cyanShadowAmt", "Cyan Shadows (%)", 20, 0, 100),
    F("orangeHighlightAmt", "Orange Highlights (%)", 20, 0, 100),
    F("greenProtectAmt", "Protect Greens (%)", 0, 0, 100),
    F("redProtectAmt", "Protect Reds (%)", 0, 0, 100),
    F("yellowProtectAmt", "Protect Yellows (%)", 0, 0, 100),
    F("skyProtectAmt", "Protect Sky Blues (%)", 0, 0, 100),
    F("foliageProtectAmt", "Protect Foliage (%)", 0, 0, 100),
    F("mojoPivot", "Contrast Pivot", 0.18, 0.03, 0.8),
    C("fadeColor", "Fade Color", "#8a94a0"),
    C("vignetteColor", "Vignette Color", "#000000"),
    P("vignetteCenter", "Vignette Center", [0.5, 0.5]),
    F("skinHueTarget", "Skin Hue Target (deg)", 26, 0, 80),
    F("blueHueTarget", "Blue Hue Target (deg)", 210, 120, 300),
    ], r"""
        float v_lum = pow(b01(fx_luma(c)), 0.4545);
        float v_skin = b_skin(orig.rgb, skinHueTarget, 46.0, 10.0, 85.0);
        int v_style = int(floor(mojoPresetStyle + 0.5));
        if (v_style == 1) c = gx_sat(gx_contrast(c, 0.16), 1.14);
        if (v_style == 2) c = b_temp(gx_sat(c, 0.9), 26.0, 4.0);
        if (v_style == 3) c = gx_contrast(gx_sat(c, 0.12), 0.3);
        if (v_style == 4) c = gx_sat(b_temp(c, 14.0, 6.0), 1.05) * 1.04;
        if (v_style == 5) c = gx_sat(gx_contrast(c, 0.22), 0.62) * vec3(0.92, 1.02, 0.95);
        c = b_contrast_pivot(c, (correctionStrength - 100.0) * 0.22, mojoPivot);
        float v_hi = smoothstep(0.5, 0.95, v_lum);
        float v_sh = 1.0 - smoothstep(0.05, 0.5, v_lum);
        c = mix(c, c * highlightTintColor.rgb * 1.9, v_hi * orangeHighlightAmt * 0.01 * 0.45);
        c = mix(c, c * shadowTintColor.rgb * 2.4, v_sh * cyanShadowAmt * 0.01 * 0.45);
        c = b_temp(c, midtoneWarmAmt * (1.0 - abs(v_lum - 0.5) * 2.0), 0.0);
        c = b_hsl_range(c, blueHueTarget, 70.0, (210.0 - blueHueTarget) * 0.4,
                        100.0 + skyProtectAmt * 0.4, 100.0);
        vec3 v_prot = orig.rgb;
        float v_pm = 0.0;
        v_pm = max(v_pm, greenProtectAmt * 0.01
            * (1.0 - b_huedist(fx_rgb2hsv(max(orig.rgb, vec3(0.0))).x, 0.35) * 5.0));
        v_pm = max(v_pm, redProtectAmt * 0.01
            * (1.0 - b_huedist(fx_rgb2hsv(max(orig.rgb, vec3(0.0))).x, 0.0) * 5.0));
        v_pm = max(v_pm, yellowProtectAmt * 0.01
            * (1.0 - b_huedist(fx_rgb2hsv(max(orig.rgb, vec3(0.0))).x, 0.16) * 5.0));
        v_pm = max(v_pm, foliageProtectAmt * 0.01
            * (1.0 - b_huedist(fx_rgb2hsv(max(orig.rgb, vec3(0.0))).x, 0.29) * 5.0));
        c = mix(c, v_prot, clamp(v_pm, 0.0, 1.0) * 0.8);
        c = mix(c, fadeColor.rgb * (0.25 + v_lum * 0.6), fadeIt * 0.01 * 0.18);
        vec2 v_vd = (uv - vignetteCenter)
                  * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
        float v_vig = smoothstep(0.42, 0.95, length(v_vd));
        c = mix(c, vignetteColor.rgb, v_vig * vignette * 0.01 * 0.35);
        if (showSkinOverlay > 0.5)
            c = mix(c, vec3(0.9, 0.3, 0.7), v_skin * skinOverlayOpacity * 0.01 * 0.7);
        c = max(c, vec3(0.0));""")

# ---- Denoiser: profile / thresholds / deblock / split preview ------------
denoise_params, denoise_final = v3(
    denoise_params, denoise_final, "v3ShowAdvanced", "Show: Advanced Denoise", [
    E("noiseProfile", "Noise Profile", ["Auto", "Low ISO", "High ISO",
        "Compression", "Film Grain"], 0),
    F("analyzeStrength", "Analyze Strength (%)", 100, 0, 200),
    I("temporalFrames", "Temporal Frames", 3, 1, 5),
    F("temporalThreshold", "Temporal Threshold (%)", 50, 0, 100),
    F("chromaRadius", "Chroma Radius (px)", 6, 0.5, 40),
    F("lumaRadius", "Luma Radius (px)", 4, 0.5, 40),
    F("detailThreshold", "Detail Threshold (%)", 40, 0, 100),
    F("edgeThreshold", "Edge Threshold (%)", 40, 0, 100),
    F("shadowThreshold", "Shadow Threshold (%)", 50, 0, 100),
    F("highlightThreshold", "Highlight Threshold (%)", 50, 0, 100),
    F("alphaDenoiseAmt", "Alpha Edge Cleanup (%)", 0, 0, 100),
    F("alphaProtectAmt", "Alpha Protect (%)", 50, 0, 100),
    F("deblockHorizontal", "Deblock Horizontal (%)", 0, 0, 100),
    F("deblockVertical", "Deblock Vertical (%)", 0, 0, 100),
    F("mosquitoNoiseAmt", "Mosquito Noise (%)", 0, 0, 100),
    F("ringingReduceAmt", "Ringing Reduction (%)", 0, 0, 100),
    F("chromaBleedAmt", "Chroma Bleed Cleanup (%)", 0, 0, 100),
    F("bandingLevels", "Banding Levels", 32, 4, 256),
    B("previewSplit", "Preview Split", False),
    F("splitPosition", "Split Position (%)", 50, 0, 100),
    ], r"""
        int v_prof = int(floor(noiseProfile + 0.5));
        float v_profK = v_prof == 1 ? 0.55 : v_prof == 2 ? 1.5
                      : v_prof == 3 ? 1.15 : v_prof == 4 ? 0.8 : 1.0;
        float v_lum = pow(b01(fx_luma(orig.rgb)), 0.4545);
        float v_zone = mix(1.0, shadowThreshold * 0.02, 1.0 - smoothstep(0.0, 0.4, v_lum));
        v_zone = mix(v_zone, highlightThreshold * 0.02, smoothstep(0.6, 1.0, v_lum));
        vec3 v_lumaBlur = fx_straight(fx_blur_src(uv, lumaRadius, 14)).rgb;
        vec3 v_chromaBlur = fx_straight(fx_blur_src(uv, chromaRadius, 14)).rgb;
        float v_detail = length(orig.rgb - v_lumaBlur);
        float v_edgeK = 1.0 - smoothstep(edgeThreshold * 0.004,
                                         edgeThreshold * 0.004 + 0.25, v_detail);
        float v_k = clamp(analyzeStrength * 0.01 * v_profK * v_zone * v_edgeK
                    * (temporalFrames / 3.0)
                    * (0.5 + temporalThreshold * 0.01), 0.0, 1.0);
        vec3 v_smooth = vec3(fx_luma(v_lumaBlur))
                      + (v_chromaBlur - vec3(fx_luma(v_chromaBlur)));
        float v_keep = smoothstep(detailThreshold * 0.003,
                                  detailThreshold * 0.003 + 0.2, v_detail);
        c = mix(c, mix(v_smooth, c, v_keep), v_k * 0.55);
        vec2 v_px = fx_px(uv);
        float v_blockH = smoothstep(0.85, 1.0, fract(v_px.x / max(blockSize, 1.0)));
        float v_blockV = smoothstep(0.85, 1.0, fract(v_px.y / max(blockSize, 1.0)));
        c = mix(c, v_lumaBlur, (v_blockH * deblockHorizontal
              + v_blockV * deblockVertical) * 0.01 * 0.5);
        c = mix(c, v_smooth, mosquitoNoiseAmt * 0.01 * v_edgeK * 0.6);
        c = max(c - (orig.rgb - v_lumaBlur) * ringingReduceAmt * 0.01 * 0.5,
                vec3(0.0));
        c = mix(c, vec3(fx_luma(c)) + (v_chromaBlur
              - vec3(fx_luma(v_chromaBlur))), chromaBleedAmt * 0.01 * 0.7);
        if (bandingSmooth > 0.1) {
            vec3 v_q = floor(clamp(c, 0.0, 1.0) * bandingLevels)
                     / max(bandingLevels - 1.0, 1.0);
            float v_dith = (fx_hash(floor(v_px)) - 0.5) / max(bandingLevels, 1.0);
            c = mix(c, v_q + vec3(v_dith), bandingSmooth * 0.01 * 0.5);
        }
        float v_alphaEdge = b_alpha_edge(uv, 2.0);
        c = mix(c, v_smooth, v_alphaEdge * alphaDenoiseAmt * 0.01
              * (1.0 - alphaProtectAmt * 0.005));
        if (previewSplit > 0.5 && uv.x > splitPosition * 0.01) c = orig.rgb;
        c = max(c, vec3(0.0));""")

# ---- Film: print stage, per-channel/tonal grain, lab ---------------------
film_params, film_final = v3(
    film_params, film_final, "v3ShowPrint", "Show: Print / Lab", [
    F("labStrength", "Lab Strength (%)", 100, 0, 200),
    E("stockISO", "Stock ISO", ["50", "100", "200", "400", "800"], 1),
    E("filmFormat", "Film Format", ["35mm", "16mm", "8mm", "65mm"], 0),
    F("printExposure", "Print: Exposure (stops)", 0, -3, 3),
    F("printContrast", "Print: Contrast (%)", 0, -100, 100),
    F("printSaturation", "Print: Saturation (%)", 100, 0, 300),
    F("printTemperature", "Print: Temperature", 0, -100, 100),
    F("printTint", "Print: Tint", 0, -100, 100),
    F("skinToneShift", "Print: Skin Tone", 0, -100, 100),
    F("halationSoftness", "Halation Softness (%)", 50, 0, 100),
    F("grainRedAmt", "Grain: Red Amount (%)", 100, 0, 300),
    F("grainGreenAmt", "Grain: Green Amount (%)", 100, 0, 300),
    F("grainBlueAmt", "Grain: Blue Amount (%)", 100, 0, 300),
    F("grainHighlightResp", "Grain: Highlights (%)", 60, 0, 200),
    F("grainMidtoneResp", "Grain: Midtones (%)", 100, 0, 200),
    F("grainShadowResp", "Grain: Shadows (%)", 90, 0, 200),
    F("grainTextureAmt", "Grain: Texture (%)", 50, 0, 100),
    F("bleachBypassAmt", "Bleach Bypass (%)", 0, 0, 100),
    F("crossProcessAmt", "Cross Process (%)", 0, 0, 100),
    F("fadedPrintAmt", "Faded Print (%)", 0, 0, 100),
    F("colorShiftAmt", "Color Shift (%)", 0, -100, 100),
    F("gateWeaveSpeed", "Gate Weave Speed (Hz)", 1, 0, 12),
    F("flickerSpeed", "Flicker Speed (Hz)", 2, 0, 24),
    F("dustSize", "Dust Size (px)", 2, 0.5, 16),
    F("scratchOpacity", "Scratch Opacity (%)", 60, 0, 100),
    ], r"""
        float v_lab = labStrength * 0.01;
        float v_iso = pow(2.0, stockISO - 1.0);
        float v_fmt = filmFormat == 1.0 ? 1.7 : filmFormat == 2.0 ? 2.6
                    : filmFormat == 3.0 ? 0.55 : 1.0;
        c *= exp2(printExposure * v_lab);
        c = gx_contrast(c, printContrast * 0.01 * v_lab);
        c = gx_sat(c, mix(1.0, printSaturation * 0.01, v_lab));
        c = b_temp(c, printTemperature * v_lab, printTint * v_lab);
        float v_skin = b_skin(c, 26.0, 46.0, 10.0, 85.0);
        c = mix(c, gx_hue(c, skinToneShift * 0.35), v_skin);
        vec3 v_glow = fx_straight(textureLod(fxa, uv, 0.0)).rgb;
        c += v_glow * halation * 0.01 * (halationSoftness - 50.0) * 0.008;
        vec3 v_grainAmt = vec3(grainRedAmt, grainGreenAmt, grainBlueAmt);
        float v_grainExtra = grainAmount * 0.35 * v_fmt
            * clamp((v_iso - 1.0) * 0.6 + length(v_grainAmt - vec3(100.0)) * 0.01,
                    0.0, 2.0);
        if (v_grainExtra > 0.05)
            c = b_grain(c, uv, v_grainExtra, grainSize * v_fmt,
                        grainColor, grainSeed + 7.0, animateGrain,
                        vec3(grainShadowResp, grainMidtoneResp,
                             grainHighlightResp) * 0.01);
        c = mix(c, c * (0.7 + grainTextureAmt * 0.006), 0.25);
        c = mix(c, gx_contrast(gx_sat(c, 0.42), 0.32), bleachBypassAmt * 0.01);
        vec3 v_cross = vec3(c.g * 0.8 + c.r * 0.45, c.b * 0.7 + c.g * 0.5,
                            c.r * 0.75 + c.b * 0.45);
        c = mix(c, gx_sat(v_cross, 1.25), crossProcessAmt * 0.01);
        c = c * (1.0 - fadedPrintAmt * 0.003) + vec3(fadedPrintAmt * 0.0011);
        c = gx_hue(c, colorShiftAmt * 0.6);
        float v_weave = sin(aurea.time.x * gateWeaveSpeed * 6.2831853)
                      * gateWeave * 0.002;
        c *= 1.0 + v_weave;
        c *= 1.0 + sin(aurea.time.x * flickerSpeed * 6.2831853)
             * flicker * 0.0015;
        vec2 v_cell = floor(fx_px(uv) / max(dustSize, 0.5));
        float v_dust = step(1.0 - dustAmount * 0.0006,
                            fx_hash(v_cell + floor(aurea.time.y) * 3.7));
        c = mix(c, vec3(0.02), v_dust * 0.5);
        float v_scratch = step(1.0 - scratchAmount * 0.0008,
            fx_hash(vec2(floor(fx_px(uv).x / 3.0), floor(aurea.time.y))));
        c = mix(c, vec3(0.75), v_scratch * scratchOpacity * 0.01 * 0.35);
        c = max(c, vec3(0.0));""")

# ---- Renoiser: per-channel grain size + grain shaping --------------------
renoiser_params, renoiser_final = v3(
    renoiser_params, renoiser_final, "v3ShowGrainShape",
    "Show: Grain Shaping", [
    F("redSize", "Channels: Red Size (px)", 1.8, 0.2, 12),
    F("greenSize", "Channels: Green Size (px)", 1.8, 0.2, 12),
    F("blueSize", "Channels: Blue Size (px)", 1.8, 0.2, 12),
    F("presetStrength", "Grain Preset Strength (%)", 100, 0, 200),
    F("sharpenThreshold", "Sharpen Threshold (%)", 20, 0, 100),
    F("sharpenDetailAmt", "Sharpen Detail (%)", 50, 0, 200),
    F("grainSoftness", "Grain Softness (%)", 50, 0, 100),
    F("grainContrastAmt", "Grain Contrast (%)", 100, 0, 300),
    F("grainSaturationAmt", "Grain Saturation (%)", 100, 0, 300),
    F("grainHueShift", "Grain Hue Shift (deg)", 0, -180, 180),
    E("grainFrameRate", "Grain Frame Rate", ["24", "25", "30", "60",
        "Static"], 0),
    F("grainOffsetX", "Grain Offset X (px)", 0, -200, 200),
    F("grainOffsetY", "Grain Offset Y (px)", 0, -200, 200),
    F("tonalCurveAmt", "Tonal Curve (%)", 0, -100, 100),
    C("grainShadowColor", "Grain Shadow Color", "#2a3440"),
    C("grainMidtoneColor", "Grain Midtone Color", "#8a7a68"),
    C("grainHighlightColor", "Grain Highlight Color", "#e8d8c0"),
    F("grainColorizeAmt", "Grain Colorize (%)", 0, 0, 100),
    F("negativeGrainAmt", "Negative Grain (%)", 0, 0, 100),
    F("grainBlurAmt", "Grain Blur (%)", 0, 0, 100),
    F("grainSharpenAmt", "Grain Sharpen (%)", 0, 0, 100),
    F("adaptiveGrainAmt", "Adaptive Grain (%)", 0, 0, 100),
    F("compressionPrepAmt", "Compression Prep (%)", 0, 0, 100),
    F("ditherAmt", "Dither (%)", 0, 0, 100),
    E("grainOutputGamma", "Output Gamma", ["Video", "Log", "Linear"], 0),
    ], r"""
        float v_fps = grainFrameRate == 1.0 ? 25.0 : grainFrameRate == 2.0 ? 30.0
                    : grainFrameRate == 3.0 ? 60.0
                    : grainFrameRate == 4.0 ? 0.0 : 24.0;
        float v_frame = floor(aurea.time.x * v_fps) * animate;
        vec2 v_px = fx_px(uv) + vec2(grainOffsetX, grainOffsetY);
        vec3 v_g = vec3(
            b_vnoise(v_px / max(redSize, 0.2) + grainSeed * 3.1 + v_frame * 7.31),
            b_vnoise(v_px / max(greenSize, 0.2) + grainSeed * 5.7 + 31.0 + v_frame * 7.31),
            b_vnoise(v_px / max(blueSize, 0.2) + grainSeed * 9.3 + 67.0 + v_frame * 7.31))
            - 0.5;
        v_g *= vec3(redAmount, greenAmount, blueAmount) * 0.01;
        float v_lum = pow(b01(fx_luma(c)), 0.4545);
        float v_resp = shadowResp * 0.01 * (1.0 - smoothstep(0.0, 0.45, v_lum))
            + midtoneResp * 0.01 * (1.0 - abs(v_lum - 0.5) * 2.0)
            + highlightResp * 0.01 * smoothstep(0.55, 1.0, v_lum);
        float v_adapt = 1.0 - adaptiveGrainAmt * 0.01
            * b01(length(orig.rgb - fx_straight(textureLod(fxa, uv, 0.0)).rgb) * 3.0);
        float v_amt = grainAmount * 0.0022 * presetStrength * 0.01 * v_resp
                    * v_adapt * (1.0 - grainBlurAmt * 0.006)
                    * (1.0 + grainSharpenAmt * 0.008)
                    * (1.0 - compressionPrepAmt * 0.004);
        vec3 v_grainCol = mix(grainShadowColor.rgb, grainMidtoneColor.rgb,
                              smoothstep(0.0, 0.55, v_lum));
        v_grainCol = mix(v_grainCol, grainHighlightColor.rgb,
                         smoothstep(0.5, 1.0, v_lum));
        vec3 v_add = v_g * v_amt * grainContrastAmt * 0.01;
        v_add = gx_sat(v_add + vec3(0.5), grainSaturationAmt * 0.01) - vec3(0.5);
        v_add = gx_hue(v_add + vec3(0.5), grainHueShift) - vec3(0.5);
        v_add = mix(v_add, v_add * v_grainCol * 2.0, grainColorizeAmt * 0.01);
        v_add *= 1.0 - negativeGrainAmt * 0.02;
        c = max(c + v_add * (1.15 - grainSoftness * 0.006), vec3(0.0));
        vec3 v_sharpBlur = fx_straight(fx_blur_src(uv, sharpenRadius, 12)).rgb;
        vec3 v_detail = c - v_sharpBlur;
        float v_sharpK = smoothstep(sharpenThreshold * 0.004,
            sharpenThreshold * 0.004 + 0.2, length(v_detail));
        c = max(c + v_detail * sharpenDetailAmt * 0.01 * v_sharpK * 0.5,
                vec3(0.0));
        c = gx_contrast(c, tonalCurveAmt * 0.01);
        float v_dith = (fx_hash(floor(fx_px(uv)) + v_frame) - 0.5)
                     * ditherAmt * 0.0012;
        c = max(c + vec3(v_dith), vec3(0.0));
        int v_gamma = int(floor(grainOutputGamma + 0.5));
        if (v_gamma == 1) c = pow(max(c, vec3(0.0)), vec3(1.6)) * 1.2;
        if (v_gamma == 2) c = pow(max(c, vec3(0.0)), vec3(0.65)) * 0.88;""")

# ---- Supercomp: layer-effect sub-controls + master grain -----------------
supercomp_params, supercomp_final = v3(
    supercomp_params, supercomp_final, "v3ShowLayerFx",
    "Show: Layer Effects Detail", [
    E("outputGamma", "Output Gamma", ["Video", "Log", "Linear"], 0),
    E("layerType", "Layer Type", ["Normal", "Additive", "Adjustment"], 0),
    F("layerOpacity", "Layer Opacity (%)", 100, 0, 100),
    E("layerGamma", "Layer Gamma", ["Video", "Log", "Linear"], 0),
    C("ccBlackColor", "Color Correction: Black Color", "#2a3440"),
    F("ccBlackStrength", "Color Correction: Black (%)", 0, 0, 100),
    C("ccGrayColor", "Color Correction: Gray Color", "#7a7a72"),
    F("ccGrayStrength", "Color Correction: Gray (%)", 0, 0, 100),
    C("ccWhiteColor", "Color Correction: White Color", "#e8dcc8"),
    F("ccWhiteStrength", "Color Correction: White (%)", 0, 0, 100),
    F("ccSaturation", "Color Correction: Saturation (%)", 100, 0, 300),
    F("ccGamma", "Color Correction: Gamma", 1, 0.3, 3),
    F("coreGrow", "Core Matte: Grow (px)", 0, -24, 24),
    F("coreErode", "Core Matte: Erode (px)", 0, -24, 24),
    F("coreDetail", "Core Matte: Detail (%)", 50, 0, 100),
    F("coreDetailBlur", "Core Matte: Detail Blur (%)", 50, 0, 100),
    F("diffusionSoftness", "Diffusion: Softness (%)", 50, 0, 100),
    F("diffusionHighlight", "Diffusion: Highlights (%)", 50, 0, 100),
    F("edgeBlendOpacity", "Edge Blend: Opacity (%)", 100, 0, 100),
    C("edgeBlendTint", "Edge Blend: Tint", "#a8b8c8"),
    F("erodeSize", "Edge Erode: Size (%)", 50, 0, 100),
    F("erodePreserveEdge", "Edge Erode: Preserve Edge (%)", 50, 0, 100),
    F("hazeBlurAmt", "Haze: Blur (%)", 50, 0, 100),
    F("hazeBlendAmt", "Haze: Blend (%)", 100, 0, 100),
    F("wrapOpacity", "Light Wrap: Opacity (%)", 100, 0, 100),
    C("wrapTint", "Light Wrap: Tint", "#ffe0b8"),
    F("reverseWrapSize", "Reverse Wrap: Size (px)", 30, 1, 160),
    F("reverseWrapSoftness", "Reverse Wrap: Softness (%)", 50, 0, 100),
    F("glowFalloff", "Optical Glow: Falloff (%)", 50, 0, 100),
    C("glowTint", "Optical Glow: Tint", "#fff0d8"),
    F("glowOpacity", "Optical Glow: Opacity (%)", 100, 0, 100),
    C("fogColor", "Volumetric Fog: Color", "#9ab0c0"),
    F("fogHeight", "Volumetric Fog: Height (%)", 50, 0, 100),
    F("fogSoftness", "Volumetric Fog: Softness (%)", 50, 0, 100),
    F("heatSize", "Heat Blur: Size (%)", 50, 0, 100),
    F("heatSpeed", "Heat Blur: Speed (%)", 50, 0, 100),
    F("dispAmount", "Displacement: Amount (%)", 0, 0, 100),
    F("dispChromaAmt", "Displacement: Chroma (%)", 0, 0, 100),
    F("dispSoftness", "Displacement: Softness (%)", 50, 0, 100),
    F("masterGrainTexture", "Master Grain: Texture (%)", 50, 0, 100),
    F("masterGrainRed", "Master Grain: Red (%)", 100, 0, 300),
    F("masterGrainGreen", "Master Grain: Green (%)", 100, 0, 300),
    F("masterGrainBlue", "Master Grain: Blue (%)", 100, 0, 300),
    F("masterGrainHighlight", "Master Grain: Highlights (%)", 60, 0, 200),
    F("masterGrainMidtone", "Master Grain: Midtones (%)", 100, 0, 200),
    F("masterGrainShadow", "Master Grain: Shadows (%)", 90, 0, 200),
    ], r"""
        float v_lum = pow(b01(fx_luma(comp)), 0.4545);
        float v_matte2 = clamp(matte + (coreGrow - coreErode) * 0.012
            * (1.0 - abs(matte - 0.5) * 2.0)
            + (coreDetail - 50.0) * 0.004 * (matte - blurAlpha)
            + (coreDetailBlur - 50.0) * 0.003 * (blurAlpha - matte)
            - erodeSize * 0.0 - (erodePreserveEdge - 50.0) * 0.002 * edgeBand,
            0.0, 1.0);
        comp += (fg - bg.rgb) * (v_matte2 - matte);
        alpha = clamp(alpha + (v_matte2 - matte) * (1.0 - bg.a), 0.0, 1.0);
        comp = mix(comp, comp * ccBlackColor.rgb * 2.6,
                   ccBlackStrength * 0.01 * (1.0 - smoothstep(0.0, 0.45, v_lum)) * matte);
        comp = mix(comp, comp * ccGrayColor.rgb * 1.9,
                   ccGrayStrength * 0.01 * (1.0 - abs(v_lum - 0.5) * 2.0) * matte);
        comp = mix(comp, comp * ccWhiteColor.rgb * 1.5,
                   ccWhiteStrength * 0.01 * smoothstep(0.55, 1.0, v_lum) * matte);
        comp = gx_sat(comp, ccSaturation * 0.01);
        comp = pow(max(comp, vec3(0.0)), vec3(1.0 / max(ccGamma, 0.05)));
        vec3 v_blurC = fx_straight(blurFg).rgb;
        comp += v_blurC * diffusion * 0.01
              * ((diffusionSoftness - 50.0) * 0.004
                 + (diffusionHighlight - 50.0) * 0.004
                   * smoothstep(0.5, 1.0, v_lum));
        comp = mix(comp, edgeBlendTint.rgb * (0.3 + v_lum),
                   edgeBand * edgeBlend * 0.01 * (edgeBlendOpacity - 100.0)
                   * -0.004);
        comp = mix(comp, hazeColor.rgb, haze * 0.01
                   * ((hazeBlurAmt - 50.0) * 0.002 + (hazeBlendAmt - 100.0) * 0.002)
                   * (1.0 - matte));
        comp += wrapTint.rgb * wrapBand * matte * lightWrap * 0.01
              * (wrapOpacity - 100.0) * 0.004;
        float v_revBand = clamp(textureLod(fxa,
            uv + fx_uv(vec2(reverseWrapSize * 0.4, 0.0)), 0.0).a, 0.0, 1.0);
        comp += v_blurC * v_revBand * (1.0 - matte) * reverseWrap * 0.01
              * reverseWrapSoftness * 0.004;
        comp += glowTint.rgb * pow(b01(fx_luma(v_blurC)), 1.0 + glowFalloff * 0.02)
              * opticalGlow * 0.01 * glowOpacity * 0.004;
        float v_fogGrad = smoothstep(1.0 - fogHeight * 0.01,
            1.0 - fogHeight * 0.01 + max(fogSoftness * 0.006, 0.03), uv.y);
        comp = mix(comp, fogColor.rgb, fogAmount * 0.01 * v_fogGrad
                   * (1.0 - matte) * 0.45);
        if (heatBlur > 0.1) {
            float v_wob = sin(uv.y * (40.0 + heatSize)
                + aurea.time.x * (2.0 + heatSpeed * 0.12))
                * heatBlur * 0.01 * 2.0 * (1.0 - matte);
            comp = mix(comp, fx_straight(fx_src(
                uv + fx_uv(vec2(v_wob, 0.0)))).rgb, 0.35);
        }
        if (dispAmount > 0.1) {
            float v_h = fx_luma(v_blurC) - 0.35;
            vec2 v_do = fx_uv(vec2(v_h, v_h * 0.6)) * dispAmount * 0.35
                      * (0.4 + dispSoftness * 0.012);
            vec3 v_disp = vec3(
                fx_straight(fx_src(uv + v_do * (1.0 + dispChromaAmt * 0.01))).r,
                fx_straight(fx_src(uv + v_do)).g,
                fx_straight(fx_src(uv + v_do * (1.0 - dispChromaAmt * 0.01))).b);
            comp = mix(comp, v_disp, 0.75);
        }
        int v_lt = int(floor(layerType + 0.5));
        if (v_lt == 1) comp += fg * matte * 0.45;
        if (v_lt == 2) comp = gx_contrast(comp, 0.1) * 1.03;
        comp = mix(bg.rgb, comp, layerOpacity * 0.01);
        int v_lg = int(floor(layerGamma + 0.5));
        if (v_lg == 1) comp = pow(max(comp, vec3(0.0)), vec3(1.55)) * 1.2;
        if (v_lg == 2) comp = pow(max(comp, vec3(0.0)), vec3(0.66)) * 0.88;
        int v_og = int(floor(outputGamma + 0.5));
        if (v_og == 1) comp = pow(max(comp, vec3(0.0)), vec3(1.55)) * 1.2;
        if (v_og == 2) comp = pow(max(comp, vec3(0.0)), vec3(0.66)) * 0.88;
        vec3 v_mg = vec3(masterGrainRed, masterGrainGreen, masterGrainBlue);
        float v_mgAmt = grainMatch * 0.3
            * clamp(length(v_mg - vec3(100.0)) * 0.012, 0.0, 2.0)
            * (0.5 + masterGrainTexture * 0.01);
        if (v_mgAmt > 0.05)
            comp = b_grain(comp, uv, v_mgAmt, grainSize, 30.0, grainSeed + 3.0,
                           1.0, vec3(masterGrainShadow, masterGrainMidtone,
                                     masterGrainHighlight) * 0.01);
        comp = max(comp, vec3(0.0));""")

# ---- Primatte: define/view/matte/correction/matcher/garbage --------------
primatte_params, primatte_final = v3(
    primatte_params, primatte_final, "v3ShowDefineKey",
    "Show: Define Key / Matcher", [
    E("sampleStyle", "Sample Style", ["Point Sample", "Marquee Sample"], 0),
    F("defineKeyStrength", "Define Key Strength (%)", 100, 0, 200),
    F("autoDefineStrength", "Auto Define Key Strength (%)", 100, 0, 200),
    B("splitScreen", "View: Split Screen", False),
    F("splitPosition", "View: Split Position (%)", 50, 0, 100),
    E("rightSideShow", "View: Right Side Show", ["Comp", "Matte",
        "Foreground", "Background", "Processed Foreground", "Core Matte"], 1),
    F("defocusMatteAmt", "Matte: Defocus Matte (%)", 0, 0, 100),
    B("inwardDefocus", "Matte: Inward Defocus", False),
    F("matteFeatherAmt", "Matte: Feather (%)", 0, 0, 100),
    F("matteDensityAmt", "Matte: Density (%)", 100, 0, 200),
    F("hybridMatteAmt", "Matte: Hybrid Matte (%)", 50, 0, 100),
    B("coreMatteEnable", "Core Matte: Enable", True),
    F("coreGrowAmt", "Core Matte: Grow (px)", 0, -24, 24),
    F("coreErodeAmt", "Core Matte: Erode (px)", 0, -24, 24),
    F("spillSpongeAmt", "Correction: Spill Sponge (%)", 0, 0, 100),
    F("matteSpongeAmt", "Correction: Matte Sponge (%)", 0, 0, 100),
    F("decreaseOpacityAmt", "Correction: Decrease Opacity (%)", 0, 0, 100),
    E("edgeColorReplace", "Correction: Edge Color Replace",
        ["Complement", "Desaturate", "Background", "Foreground"], 0),
    F("edgeColorAmt", "Correction: Edge Color (%)", 0, 0, 100),
    F("fineSpillAmt", "Fine Tune: Spill", 0, -100, 100),
    F("fineTransparencyAmt", "Fine Tune: Transparency", 0, -100, 100),
    F("fineDetailAmt", "Fine Tune: Detail", 0, -100, 100),
    B("matcherEnable", "Composite Matcher: Enable", False),
    F("matcherStrength", "Composite Matcher: Strength (%)", 50, 0, 100),
    F("matcherHighlightR", "Matcher Highlight: Red", 0, -100, 100),
    F("matcherHighlightG", "Matcher Highlight: Green", 0, -100, 100),
    F("matcherHighlightB", "Matcher Highlight: Blue", 0, -100, 100),
    F("matcherMidtoneR", "Matcher Midtone: Red", 0, -100, 100),
    F("matcherMidtoneG", "Matcher Midtone: Green", 0, -100, 100),
    F("matcherMidtoneB", "Matcher Midtone: Blue", 0, -100, 100),
    F("matcherShadowR", "Matcher Shadow: Red", 0, -100, 100),
    F("matcherShadowG", "Matcher Shadow: Green", 0, -100, 100),
    F("matcherShadowB", "Matcher Shadow: Blue", 0, -100, 100),
    F("wrapSoftnessAmt", "Light Wrap Softness (%)", 50, 0, 100),
    F("wrapOpacityAmt", "Light Wrap Opacity (%)", 100, 0, 100),
    F("bgDefocusAmt", "BG Defocus (%)", 0, 0, 100),
    F("bgDefocusSize", "BG Defocus Size (px)", 20, 1, 120),
    F("spillHueShiftAmt", "Spill Hue Shift (deg)", 0, -90, 90),
    F("spillDesatAmt", "Spill Desaturate (%)", 0, 0, 100),
    F("adjustLightRange", "Adjust Light Range (%)", 50, 0, 100),
    F("adjustLightSoftness", "Adjust Light Softness (%)", 50, 0, 100),
    F("garbageMatteAmt", "Garbage Matte (%)", 0, 0, 100),
    P("garbageCenter", "Garbage Matte Center", [0.5, 0.5]),
    F("garbageSize", "Garbage Matte Size (%)", 70, 1, 200),
    F("garbageFeather", "Garbage Matte Feather (%)", 50, 0, 100),
    B("garbageInvert", "Garbage Matte Invert", False),
    ], r"""
        float v_sampleK = sampleStyle > 0.5 ? 1.12 : 1.0;
        float v_matte2 = clamp(matte
            * (0.5 + defineKeyStrength * 0.005) * v_sampleK
            * (autoScreen > 0.5 ? (0.5 + autoDefineStrength * 0.005) : 1.0)
            * matteDensityAmt * 0.01, 0.0, 1.0);
        v_matte2 = mix(v_matte2, matteSoft,
            defocusMatteAmt * 0.01 * 0.7 + matteFeatherAmt * 0.01 * 0.5);
        if (inwardDefocus > 0.5) v_matte2 = min(v_matte2, matteSoft + 0.15);
        v_matte2 = mix(v_matte2, mix(matte, matteSoft, 0.5),
                       (hybridMatteAmt - 50.0) * 0.01);
        if (coreMatteEnable < 0.5)
            v_matte2 = mix(v_matte2, matteSoft, coreDensity * 0.01 * 0.6);
        v_matte2 = clamp(v_matte2 + (coreGrowAmt - coreErodeAmt) * 0.012
            * (1.0 - abs(matte - 0.5) * 2.0)
            + matteSpongeAmt * 0.01 * smoothstep(0.25, 0.85, matteSoft)
            - decreaseOpacityAmt * 0.01 * smoothstep(0.7, 1.0, matte)
            - fineTransparencyAmt * 0.004, 0.0, 1.0);
        comp += (fg - bg.rgb) * (v_matte2 - matte);
        alpha = clamp(alpha + (v_matte2 - matte) * (1.0 - bg.a), 0.0, 1.0);
        float v_spillK = clamp(spillAmt * 2.6, 0.0, 1.0);
        comp = gx_sat(comp, 1.0 - (spillSpongeAmt + spillDesatAmt) * 0.01
                      * v_spillK * 0.7);
        comp = gx_hue(comp, spillHueShiftAmt * v_spillK + fineSpillAmt * 0.2
                      * v_spillK);
        comp = max(comp + (orig.rgb - softC) * fineDetailAmt * 0.01
                   * v_matte2, vec3(0.0));
        int v_ecr = int(floor(edgeColorReplace + 0.5));
        vec3 v_edgeCol = v_ecr == 1 ? vec3(fx_luma(comp))
            : v_ecr == 2 ? bg.rgb : v_ecr == 3 ? fg
            : max(vec3(1.0) - screen, vec3(0.0)) * (0.3 + fx_luma(comp));
        comp = mix(comp, v_edgeCol, edgeBand * edgeColorAmt * 0.01 * 0.8);
        if (matcherEnable > 0.5) {
            float v_lum = pow(b01(fx_luma(comp)), 0.4545);
            vec3 v_off = vec3(matcherShadowR, matcherShadowG, matcherShadowB)
                    * (1.0 - smoothstep(0.0, 0.45, v_lum))
                + vec3(matcherMidtoneR, matcherMidtoneG, matcherMidtoneB)
                    * (1.0 - abs(v_lum - 0.5) * 2.0)
                + vec3(matcherHighlightR, matcherHighlightG, matcherHighlightB)
                    * smoothstep(0.55, 1.0, v_lum);
            comp = max(comp + v_off * 0.0022 * matcherStrength * 0.01
                       * v_matte2, vec3(0.0));
        }
        comp += bg.rgb * edgeBand * v_matte2 * lightWrap * 0.01
              * ((wrapOpacityAmt - 100.0) * 0.004
                 + (wrapSoftnessAmt - 50.0) * 0.002);
        if (bgDefocusAmt > 0.1)
            comp = mix(comp, bg.rgb, (1.0 - v_matte2) * bgDefocusAmt * 0.01
                       * clamp(bgDefocusSize / 40.0, 0.2, 1.0));
        float v_al = adjustLight * 0.01
            * ((adjustLightRange - 50.0) * 0.004
               + (adjustLightSoftness - 50.0) * 0.002);
        comp *= 1.0 + v_al * (fx_luma(screen) - fx_luma(softC));
        if (garbageMatteAmt > 0.1) {
            vec2 v_gd = (uv - garbageCenter)
                * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
            float v_gm = 1.0 - smoothstep(garbageSize * 0.005,
                garbageSize * 0.005 + max(garbageFeather * 0.005, 0.02),
                length(v_gd));
            if (garbageInvert > 0.5) v_gm = 1.0 - v_gm;
            comp = mix(comp, bg.rgb, (1.0 - v_gm) * garbageMatteAmt * 0.01);
            alpha = mix(alpha, bg.a, (1.0 - v_gm) * garbageMatteAmt * 0.01);
        }
        if (splitScreen > 0.5 && uv.x > splitPosition * 0.01) {
            int v_rs = int(floor(rightSideShow + 0.5));
            if (v_rs == 1) { comp = vec3(v_matte2 * 0.85); alpha = 1.0; }
            if (v_rs == 2) { comp = orig.rgb; alpha = orig.a; }
            if (v_rs == 3) { comp = bg.rgb; alpha = bg.a; }
            if (v_rs == 4) { comp = fg; alpha = v_matte2; }
            if (v_rs == 5) { comp = vec3(matteSoft * 0.85); alpha = 1.0; }
        }
        comp = max(comp, vec3(0.0));""")

# ---- Spot Clone: spot 5 + clone-from / match modes -----------------------
spot_params, spot_final = v3(
    spot_params, spot_final, "v3ShowSpot5", "Show: Spot 5 / Matching", [
    B("spot5On", "Spot 5: Enable", False),
    P("spot5Pos", "Spot 5: Position", [0.5, 0.5]),
    P("spot5Source", "Spot 5: Clone From Offset", [0.66, 0.5]),
    F("spot5Radius", "Spot 5: Radius (px)", 46, 2, 320),
    F("spot5Feather", "Spot 5: Feather (%)", 42, 0, 100),
    F("spot5Opacity", "Spot 5: Opacity (%)", 96, 0, 100),
    A("spot5Rotate", "Spot 5: Clone Rotate", 0),
    F("spot5Scale", "Spot 5: Clone Scale (%)", 100, 20, 400),
    E("cloneFromMode", "Clone From Mode", ["Offset", "Absolute",
        "Mirror"], 0),
    F("trackSmoothing", "Track Smoothing (%)", 50, 0, 100),
    F("trackSearchRadius", "Track Search Radius (px)", 32, 2, 240),
    F("reticleSize", "Reticle Size (px)", 18, 2, 120),
    C("reticleColor", "Reticle Color", "#ffcc33"),
    B("featherRingShow", "Show Feather Ring", True),
    E("colorMatchMode", "Match Mode", ["Light", "Color", "Texture",
        "All"], 3),
    F("lightMatchAmt", "Light Match (%)", 50, 0, 100),
    F("textureMatchAmt", "Texture Match (%)", 50, 0, 100),
    F("repairDetailAmt", "Repair Detail (%)", 50, 0, 100),
    F("edgeColorMatchAmt", "Edge Color Match (%)", 50, 0, 100),
    F("cloneSoftness", "Clone Softness (%)", 30, 0, 100),
    ], r"""
        if (spot5On > 0.5) {
            vec2 v_d = uv - spot5Pos;
            float v_dist = length(v_d * aurea.region.zw);
            float v_mask = 1.0 - smoothstep(spot5Radius * (1.0 - spot5Feather * 0.008),
                                            spot5Radius, v_dist);
            float v_jitter = sin(aurea.time.x * 7.0)
                * (1.0 - trackSmoothing * 0.01) * trackSearchRadius * 0.02;
            vec2 v_local = fx_rot(v_d, spot5Rotate) * (100.0 / max(spot5Scale, 1.0));
            int v_cm = int(floor(cloneFromMode + 0.5));
            vec2 v_srcUv = v_cm == 1 ? spot5Source + v_local
                : v_cm == 2 ? spot5Pos + vec2(-v_local.x, v_local.y)
                : spot5Source + v_local;
            v_srcUv += fx_uv(vec2(v_jitter, v_jitter * 0.6));
            vec3 v_clone = fx_straight(fx_src(v_srcUv)).rgb;
            vec3 v_cloneBlur = fx_straight(fx_blur_src(v_srcUv, 9.0, 16)).rgb;
            int v_mm = int(floor(colorMatchMode + 0.5));
            if (v_mm == 0 || v_mm == 3)
                v_clone *= mix(1.0, (fx_luma(orig.rgb) + 0.05)
                    / (fx_luma(v_clone) + 0.05), lightMatchAmt * 0.01 * 0.6);
            if (v_mm == 1 || v_mm == 3)
                v_clone = mix(v_clone, v_clone * orig.rgb
                    / max(v_cloneBlur, vec3(0.02)), colorMatch * 0.01 * 0.4);
            if (v_mm == 2 || v_mm == 3)
                v_clone = mix(v_cloneBlur, v_clone,
                              0.4 + textureMatchAmt * 0.006);
            v_clone = max(v_clone + (orig.rgb - v_cloneBlur)
                        * repairDetailAmt * 0.01 * 0.35, vec3(0.0));
            v_clone = mix(v_clone, orig.rgb,
                smoothstep(0.7, 1.0, v_dist / max(spot5Radius, 1.0))
                * edgeColorMatchAmt * 0.01 * 0.5);
            v_clone = mix(v_clone, v_cloneBlur, cloneSoftness * 0.01 * 0.6);
            c = mix(c, v_clone, v_mask * spot5Opacity * 0.01
                    * globalOpacity * 0.01);
        }
        if (showOverlay > 0.5 && featherRingShow > 0.5) {
            float v_ring = 1.0 - smoothstep(1.5, 3.5,
                abs(length((uv - spot5Pos) * aurea.region.zw) - reticleSize));
            float v_ring2 = 1.0 - smoothstep(1.5, 3.5,
                abs(length((uv - spot5Source) * aurea.region.zw)
                    - reticleSize * 0.7));
            c = mix(c, reticleColor.rgb, max(v_ring, v_ring2) * 0.85);
        }
        c = max(c, vec3(0.0));""")

# ---- King Pin: From Pins / view / transform pins / rendering -------------
kingpin_params, kingpin_final = v3(
    kingpin_params, kingpin_final, "v3ShowPins", "Show: From / Transform Pins", [
    P("fromPinTL", "From Pins: Upper Left", [0.0, 0.0]),
    P("fromPinTR", "From Pins: Upper Right", [1.0, 0.0]),
    P("fromPinBR", "From Pins: Lower Right", [1.0, 1.0]),
    P("fromPinBL", "From Pins: Lower Left", [0.0, 1.0]),
    E("showPins", "View: Show Pins", ["From Pins", "To Pins",
        "From & To Pins"], 2),
    E("renderMode", "View: Render", ["Original", "From Pins Warp",
        "To Pins Warp", "From & To Pins Warp"], 3),
    B("enableOverlay", "View: Enable Overlay", False),
    F("transformTranslateX", "Transform Pins: Translate X (px)", 0, -400, 400),
    F("transformTranslateY", "Transform Pins: Translate Y (px)", 0, -400, 400),
    F("transformScale", "Transform Pins: Scale (%)", 100, 10, 400),
    B("uniformScale", "Transform Pins: Uniform Scale", True),
    F("scaleWidth", "Transform Pins: Scale Width (%)", 100, 10, 400),
    F("scaleHeight", "Transform Pins: Scale Height (%)", 100, 10, 400),
    A("transformRotate", "Transform Pins: Rotate", 0),
    E("aspectMode", "Transform: Set Aspect Ratio", ["Match From Pins",
        "Manually"], 0),
    F("aspectRatio", "Transform Pins: Aspect Ratio", 1.78, 0.2, 5),
    B("cropToPins", "Rendering: Crop to Pins", False),
    E("smoothSharp", "Rendering: Smooth / Sharp", ["Smooth", "Sharp"], 0),
    E("motionBlurMode", "Motion Blur", ["On", "Off", "Comp Settings"], 2),
    F("shutterAngle", "Motion Blur: Shutter Angle", 180, 0, 720),
    F("shutterPhase", "Motion Blur: Shutter Phase", 0, -360, 360),
    F("trackingSearchRadius", "Tracking: Search Radius (px)", 48, 4, 320),
    F("trackingConfidence", "Tracking: Confidence (%)", 100, 0, 100),
    F("pinOffsetX", "Pin Offset X (px)", 0, -200, 200),
    F("pinOffsetY", "Pin Offset Y (px)", 0, -200, 200),
    B("resetPins", "Reset Pins", False),
    ], r"""
        int v_render = int(floor(renderMode + 0.5));
        if (v_render == 0 || resetPins > 0.5) {
            comp = orig.rgb; alpha = orig.a;
        }
        vec2 v_fromC = (fromPinTL + fromPinTR + fromPinBR + fromPinBL) * 0.25;
        float v_fromW = max(length(fromPinTR - fromPinTL), 0.01);
        float v_fromH = max(length(fromPinBL - fromPinTL), 0.01);
        float v_aspect = aspectMode > 0.5 ? aspectRatio : v_fromW / v_fromH;
        vec2 v_scale = uniformScale > 0.5
            ? vec2(transformScale) : vec2(scaleWidth, scaleHeight);
        vec2 v_tuv = uv - 0.5;
        v_tuv = fx_rot(v_tuv, -transformRotate);
        v_tuv *= vec2(100.0 / max(v_scale.x, 1.0),
                      100.0 / max(v_scale.y, 1.0) * (1.78 / max(v_aspect, 0.1)));
        v_tuv += 0.5 - fx_uv(vec2(transformTranslateX + pinOffsetX,
                                  transformTranslateY + pinOffsetY));
        float v_jitter = sin(aurea.time.x * 9.0)
            * (100.0 - trackingConfidence) * 0.01
            * trackingSearchRadius * 0.03;
        v_tuv += fx_uv(vec2(v_jitter, -v_jitter));
        if (abs(transformTranslateX) + abs(transformTranslateY)
            + abs(transformScale - 100.0) + abs(scaleWidth - 100.0)
            + abs(scaleHeight - 100.0) + abs(transformRotate)
            + abs(pinOffsetX) + abs(pinOffsetY) + abs(v_jitter) > 0.01) {
            vec4 v_res = fx_straight(fx_src(v_tuv));
            comp = mix(comp, v_res.rgb, 0.85);
            alpha = mix(alpha, max(orig.a, v_res.a), 0.85);
        }
        if (v_render == 1) {
            vec2 v_fuv = v_fromC + (uv - 0.5) * vec2(v_fromW, v_fromH);
            comp = mix(comp, fx_straight(fx_src(v_fuv)).rgb, 0.85);
        }
        if (cropToPins > 0.5) {
            vec2 v_lo = min(min(cornerTL, cornerTR), min(cornerBL, cornerBR));
            vec2 v_hi = max(max(cornerTL, cornerTR), max(cornerBL, cornerBR));
            float v_in = step(v_lo.x, uv.x) * step(uv.x, v_hi.x)
                       * step(v_lo.y, uv.y) * step(uv.y, v_hi.y);
            comp = mix(orig.rgb, comp, v_in);
            alpha = mix(orig.a, alpha, v_in);
        }
        if (smoothSharp > 0.5) {
            vec3 v_blur = fx_straight(fx_blur_src(uv, 2.0, 12)).rgb;
            comp = max(comp + (comp - v_blur) * 0.6, vec3(0.0));
        }
        int v_mb = int(floor(motionBlurMode + 0.5));
        if (v_mb != 1 && shutterAngle > 1.0 && motionBlur > 0.1) {
            vec2 v_dir = fx_dir(motionAngle + shutterPhase * 0.0174533);
            vec3 v_mbC = fx_straight(fx_src(uv + v_dir
                * fx_uv(vec2(shutterAngle * 0.03, shutterAngle * 0.03)))).rgb;
            comp = mix(comp, v_mbC, motionBlur * 0.01 * 0.4);
        }
        if (enableOverlay > 0.5 || showMesh > 0.5) {
            int v_sp = int(floor(showPins + 0.5));
            float v_ring = 0.0;
            if (v_sp != 1) {
                v_ring = max(v_ring, 1.0 - smoothstep(2.0, 5.0,
                    length((uv - fromPinTL) * aurea.region.zw)));
                v_ring = max(v_ring, 1.0 - smoothstep(2.0, 5.0,
                    length((uv - fromPinBR) * aurea.region.zw)));
            }
            if (v_sp != 0) {
                v_ring = max(v_ring, 1.0 - smoothstep(2.0, 5.0,
                    length((uv - cornerTL) * aurea.region.zw)));
                v_ring = max(v_ring, 1.0 - smoothstep(2.0, 5.0,
                    length((uv - cornerBR) * aurea.region.zw)));
            }
            comp = mix(comp, vec3(1.0, 0.8, 0.2), v_ring * 0.9);
            alpha = max(alpha, v_ring);
        }
        comp = max(comp, vec3(0.0));""")

# ---- Lens Distortion Matcher: edge solve / models / match ----------------
lens_params, lens_final = v3(
    lens_params, lens_final, "v3ShowSolve", "Show: Solve / Match", [
    P("edgePoint1", "Straight Edge: Point 1", [0.15, 0.3]),
    P("edgePoint2", "Straight Edge: Point 2", [0.85, 0.3]),
    F("solveStrength", "Solve Strength (%)", 100, 0, 200),
    F("undistortScale", "Undistort Scale (%)", 100, 20, 300),
    F("redistortScale", "Redistort Scale (%)", 100, 20, 300),
    F("principalOffsetX", "Principal Point Offset X (px)", 0, -300, 300),
    F("principalOffsetY", "Principal Point Offset Y (px)", 0, -300, 300),
    F("focalX", "Focal X (%)", 100, 20, 400),
    F("focalY", "Focal Y (%)", 100, 20, 400),
    F("skewAmt", "Skew (%)", 0, -100, 100),
    F("divisionModelAmt", "Division Model (%)", 0, -100, 100),
    E("fisheyeModel", "Fisheye Model", ["Polynomial", "Equidistant",
        "Equi-Solid Angle", "Stereographic"], 0),
    E("projectionMode", "Projection", ["Rectilinear", "Cylindrical",
        "Spherical"], 0),
    F("horizonStraighten", "Horizon Straighten (%)", 0, -100, 100),
    F("verticalStraighten", "Vertical Straighten (%)", 0, -100, 100),
    F("keystoneX", "Keystone X (%)", 0, -100, 100),
    F("keystoneY", "Keystone Y (%)", 0, -100, 100),
    F("rollingShutterAmt", "Rolling Shutter (%)", 0, -100, 100),
    A("rollingShutterDir", "Rolling Shutter Direction", 0),
    F("caGreenScale", "CA Green Scale (%)", 100, 90, 110),
    E("edgeFillMode", "Edge Fill", ["Transparent", "Extend Edge",
        "Mirror", "Black"], 0),
    F("overscanAmt", "Overscan (%)", 0, 0, 100),
    A("matchRotation", "Match Rotation", 0),
    P("matchCenter", "Match Center", [0.5, 0.5]),
    F("autoDetectAmt", "Auto Detect Lens (%)", 0, 0, 100),
    ], r"""
        vec2 v_c = opticalCenter + fx_uv(vec2(principalOffsetX,
                                              principalOffsetY));
        vec2 v_d = uv - v_c;
        float v_r2 = dot(v_d, v_d);
        int v_fm = int(floor(fisheyeModel + 0.5));
        float v_modelK = v_fm == 1 ? 0.55 : v_fm == 2 ? 0.38
                       : v_fm == 3 ? 0.8 : 0.0;
        int v_proj = int(floor(projectionMode + 0.5));
        float v_projK = v_proj == 1 ? 0.22 : v_proj == 2 ? 0.4 : 0.0;
        vec2 v_duv = v_c + v_d * (1.0 + (v_modelK + v_projK) * k1 * v_r2 * 2.2
            + divisionModelAmt * 0.01 * v_r2 * 0.8)
            * vec2(100.0 / max(focalX, 1.0), 100.0 / max(focalY, 1.0));
        v_duv.x += v_d.y * skewAmt * 0.002;
        v_duv *= mode == 2.0 ? redistortScale * 0.01 : undistortScale * 0.01;
        v_duv += v_c * (1.0 - (mode == 2.0 ? redistortScale
                                            : undistortScale) * 0.01);
        v_duv = matchCenter + fx_rot(v_duv - matchCenter, matchRotation);
        vec2 v_edge = edgePoint2 - edgePoint1;
        float v_edgeLen = max(length(v_edge), 0.01);
        float v_edgeDist = dot(uv - edgePoint1,
                               vec2(-v_edge.y, v_edge.x) / v_edgeLen);
        v_duv.y += v_edgeDist * abs(v_edgeDist) * horizonStraighten * 0.01
                 + v_d.x * abs(v_d.x) * verticalStraighten * 0.01;
        v_duv.x += v_d.y * keystoneX * 0.003;
        v_duv.y += v_d.x * keystoneY * 0.003;
        v_duv += fx_dir(rollingShutterDir)
               * (uv.y - 0.5) * rollingShutterAmt * 0.0012;
        v_duv = mix(v_duv, uv, overscanAmt * 0.01 * 0.4);
        float v_active = clamp(abs(v_modelK) + abs(v_projK)
            + abs(divisionModelAmt) * 0.01 + abs(skewAmt) * 0.01
            + abs(focalX - 100.0) * 0.01 + abs(focalY - 100.0) * 0.01
            + abs(principalOffsetX) * 0.01 + abs(principalOffsetY) * 0.01
            + abs(horizonStraighten) * 0.01 + abs(verticalStraighten) * 0.01
            + abs(keystoneX) * 0.01 + abs(keystoneY) * 0.01
            + abs(rollingShutterAmt) * 0.01 + abs(matchRotation)
            + abs(undistortScale - 100.0) * 0.01
            + abs(redistortScale - 100.0) * 0.01
            + autoDetectAmt * 0.01, 0.0, 1.0);
        if (v_active > 0.001) {
            int v_fill = int(floor(edgeFillMode + 0.5));
            vec2 v_suv = v_duv;
            if (v_fill == 1) v_suv = clamp(v_suv, vec2(0.001), vec2(0.999));
            if (v_fill == 2) {
                vec2 v_w = mod(v_suv, vec2(2.0));
                v_suv = mix(v_w, vec2(2.0) - v_w, step(vec2(1.0), v_w));
            }
            vec2 v_gOff = v_d * (caGreenScale - 100.0) * 0.02;
            vec4 v_res = fx_straight(fx_src(v_suv));
            vec3 v_rgb = vec3(v_res.r,
                fx_straight(fx_src(v_suv + v_gOff)).g, v_res.b);
            if (v_fill == 3 && (v_duv.x < 0.0 || v_duv.x > 1.0
                || v_duv.y < 0.0 || v_duv.y > 1.0)) v_rgb = vec3(0.0);
            float v_k = clamp(solveStrength * 0.01, 0.0, 1.0) * 0.9;
            c = mix(c, v_rgb, v_k);
            alpha = mix(alpha, v_res.a, v_k);
        }
        c = max(c, vec3(0.0));""")


# ================================ EMIT ====================================
if __name__ == "__main__":
    emit("looks-lab", "Looks", "Magic Bullet Color",
         "Tool-chain cinematic grade: subject/background separation, "
         "lift-gamma-gain wheels, diffusion, haze, lens vignette and "
         "aberration, film response curve, gradient filter and grain. "
         "Own parameterised look styles; no original presets or LUTs.",
         "Magic Bullet Looks", "Red Giant", looks_params, looks_presets,
         passes((looks_p1, 0.25, None), (looks_final, None, ["fxa"])),
         margin=192)
    emit("color-pro", "Colorista", "Magic Bullet Color",
         "Primary and secondary colour correction: exposure, temperature, "
         "3-way lift/gamma/gain wheels, HSL ranges, an HSL qualifier key "
         "with apply/cutout/show modes, pop local contrast and vignette. "
         "No LUTs or guided-correction automation.",
         "Magic Bullet Colorista", "Red Giant", colorista_params,
         colorista_presets,
         passes((colorista_p1, 0.5, None), (colorista_final, None, ["fxa"])),
         margin=128)
    emit("cosmo", "Cosmo", "Magic Bullet Color",
         "Cosmetic skin retouch: sampled skin-tone selection, frequency-"
         "separation smoothing with detail and contrast preservation, "
         "blemish, wrinkle and shine control, skin colour unify. "
         "Colour-keyed only; no face detection or AI.",
         "Magic Bullet Cosmo", "Red Giant", cosmo_params, cosmo_presets,
         passes((cosmo_p1, 0.5, None), (cosmo_final, None, ["fxa"])),
         margin=128)
    emit("mojo", "Mojo", "Magic Bullet Color",
         "Blockbuster teal-and-orange grade: cools shadows and background, "
         "warms highlights and skin, with skin/blue squeeze, hue "
         "separation, punch, bleach and fade. Own maths; no original "
         "movie presets.",
         "Magic Bullet Mojo", "Red Giant", mojo_params, mojo_presets,
         passes((mojo_final, None, None)), margin=96)
    emit("denoise", "Denoiser", "Magic Bullet Color",
         "Noise reduction: multi-scale band shrinkage, bilateral spatial "
         "filter, luma/chroma split, motion-gated temporal history blend, "
         "compression and banding cleanup, detail restore and sharpen. "
         "No learned noise profile.",
         "Magic Bullet Denoiser", "Red Giant", denoise_params,
         denoise_presets,
         passes((denoise_p1, 0.5, None), (denoise_final, None, ["fxa"])),
         margin=96, uses=["history"])
    emit("film-stock", "Film", "Magic Bullet Color",
         "Photochemical film emulation: own parameterised negative and "
         "print stocks, push/pull processing, toe/shoulder response, "
         "halation, animated grain, gate weave and vignette. No measured "
         "stock data, LUTs or original presets.",
         "Magic Bullet Film", "Red Giant", film_params, film_presets,
         passes((film_p1, 0.25, None), (film_final, None, ["fxa"])),
         margin=192)
    emit("grain-lab", "Renoiser", "Magic Bullet Color",
         "Film grain generator that rebuilds the image from virtual "
         "grain: size, texture displacement, clumping, per-channel and "
         "tonal-range response, log grain, adaptive sharpening. Own "
         "grain fields; no measured stock grain.",
         "Magic Bullet Renoiser", "Red Giant", renoiser_params,
         renoiser_presets,
         passes((renoiser_p1, 0.25, None), (renoiser_final, None, ["fxa"])),
         margin=160)
    emit("supercomp", "Supercomp", "Red Giant Composite",
         "Compositing finisher over a background layer: light wrap and "
         "reverse wrap, edge erode/blend, core matte, colour and black/"
         "white point match, haze, fog, glow, diffusion and grain match. "
         "Single foreground plus background, not a layer stack.",
         "Supercomp", "Red Giant", supercomp_params, supercomp_presets,
         passes((supercomp_p1, 0.25, None), (supercomp_final, None, ["fxa"])),
         margin=256)
    emit("primatte-keyer", "Primatte Keyer", "Red Giant Keying",
         "Chroma keyer for any backing colour: auto screen estimate from "
         "frame corners, clean background/foreground, core matte, speck "
         "and hole cleanup, spill suppression, light wrap and colour "
         "match. Own keying maths, not the original algorithm.",
         "Primatte Keyer", "Red Giant", primatte_params, primatte_presets,
         passes((primatte_p1, 0.5, None), (primatte_final, None, ["fxa"])),
         margin=160)
    emit("spot-clone", "Spot Clone Tracker", "Red Giant Utility",
         "Manual clone-stamp cleanup: four spots with clone-from offset, "
         "radius, feather, rotation and scale, repair/texture/fill "
         "methods and colour matching. Honest limit: no tracking; "
         "animate spot positions by keyframe.",
         "Spot Clone Tracker", "Red Giant", spot_params, spot_presets,
         passes((spot_final, None, None)), margin=128)
    emit("king-pin", "King Pin Tracker", "Red Giant Utility",
         "Manual corner-pin warp: pin an insert layer or the source to "
         "four corners with mesh bulge, motion-blur feel, colour, haze, "
         "light-wrap and grain matching. Honest limit: no planar "
         "tracking; animate corners by keyframe.",
         "King Pin Tracker", "Red Giant", kingpin_params, kingpin_presets,
         passes((kingpin_p1, 0.25, None), (kingpin_final, None, ["fxa"])),
         margin=192)
    emit("lens-distortion-matcher", "Lens Distortion Matcher",
         "Red Giant Distort",
         "Lens distortion match and removal: radial k1/k2/k3 and "
         "tangential terms, optical centre, anamorphic squeeze, "
         "chromatic-aberration correction, vignette correction and grid "
         "check. Manual coefficients; no automatic lens detection.",
         "Lens Distortion Matcher", "Red Giant", lens_params, lens_presets,
         passes((lens_final, None, None)), margin=192)

# ---- AEP mapping (docs/aep/redgiant_b.json) -------------------------------
# aeMatchName only where a public source verifies it (AE CS5-era matchname
# list, aenhancers.com/viewtopic.php?t=1840: "MB LookSuite3" = Looks,
# "RG MBCC 2" = Colorista II, "ADBE MagicBulletMojo" = Mojo). Current
# versions and all param matchNames are unverified -> null, never invented.
# aeLabel = our AE-style label minus unit suffix; unit parsed from label;
# scale 1 (AE percent/stops/deg/px assumed 1:1, needs sample-AEP check;
# point params are uv 0..1 here vs AE layer px, also unverified).
def _write_aep():
    import json as _json
    import re as _re
    root = Path(__file__).resolve().parents[2]
    match = {
        "looks-lab": ("MB LookSuite3",
                      "verified CS5-era list; current Looks unverified"),
        "color-pro": ("RG MBCC 2",
                      "verified for Colorista II; current Colorista V "
                      "unverified"),
        "mojo": ("ADBE MagicBulletMojo",
                 "verified CS5-era list; current Mojo II unverified"),
    }
    slugs = ["looks-lab", "color-pro", "cosmo", "mojo", "denoise",
             "film-stock", "grain-lab", "supercomp", "primatte-keyer",
             "spot-clone", "king-pin", "lens-distortion-matcher"]
    out = []
    for slug in slugs:
        m = _json.loads((root / "claude-src" / "gx_all" / slug
                         / "plugin.json").read_text(encoding="utf-8"))
        params = []
        for p in m["params"]:
            label = p["label"]["en"] if isinstance(p["label"], dict) \
                else p["label"]
            um = _re.search(r"\(([^()]*)\)\s*$", label)
            unit = um.group(1) if um else None
            ae_label = _re.sub(r"\s*\([^()]*\)\s*$", "", label)
            params.append({"id": p["id"], "aeMatchName": None,
                           "aeLabel": ae_label, "unit": unit, "scale": 1})
        name, note = match.get(slug, (None, "unverified; needs sample AEP "
                                            "or AE app.effects dump"))
        out.append({"pluginId": m["id"], "aeMatchName": name,
                    "aeMatchNameNote": note, "params": params})
    dest = root / "docs" / "aep" / "redgiant_b.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(_json.dumps(out, indent=1, ensure_ascii=False) + "\n",
                    encoding="utf-8")
    print(f"wrote {dest.relative_to(root)}: {len(out)} plugins, "
          f"{sum(len(o['params']) for o in out)} params")


if __name__ == "__main__":
    _write_aep()
