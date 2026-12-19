#!/usr/bin/env python3
"""CC rebuild part B: Bend It, Bender, Flo Motion, Griddler, Lens, Page
Turn, Power Pin, Ripple Pulse, Slant, Smear, Split, Split 2.
Original controls first (Cycore manual / AE documented names, order,
ranges, defaults; promo default where the original default is identity,
noted per effect), then effect-specific extensions, then a shared
warp-quality section; common finish appended by plug().
Research: docs/research/cc_part_b.md. Own maths throughout."""
from claude_cycore_common import plug, preset, F, I, B, E, C, P, A  # noqa: F401


def LAYER(i, label):
    return {"id": i, "type": "layerImage", "label": label}


# Shared warp-quality / finishing extensions (15), same ids every effect.
def EXT():
    return [
        I("seed", "Random Seed", 1, 0, 9999),
        E("quality", "Quality",
          ["Fast (16 taps)", "Medium (32 taps)", "High (48 taps)",
           "Ultra (64 taps)"], 1),
        E("edgeMode", "Edge Mode",
          ["Transparent", "Extend Edge Pixels", "Wrap Around", "Mirror"], 0),
        F("edgeFeather", "Edge Feather (px)", 1, 0, 40),
        F("sampleSoftness", "Sample Softness (px)", 0, 0, 40),
        F("chromaticAberration", "Chromatic Aberration (px)", 0, -40, 40),
        F("sharpenAmount", "Sharpen (%)", 0, 0, 300),
        F("effectOpacity", "Effect Opacity (%)", 100, 0, 100),
        F("noiseWarp", "Noise Warp (px)", 0, 0, 200),
        F("noiseScale", "Noise Scale (%)", 100, 5, 800),
        F("noiseSpeed", "Noise Speed (Hz)", 0, 0, 10),
        E("viewMode", "View",
          ["Result", "Displacement", "Alpha Matte", "Original"], 0),
        E("backgroundMode", "Background",
          ["Transparent", "Color", "Original Layer"], 0),
        C("backgroundColor", "Background Color", "#101418"),
        F("backgroundOpacity", "Background Opacity (%)", 100, 0, 100),
    ]


# Shared GLSL: layer-px space helpers, premultiplied warp sampling with
# edge handling / softness / chromatic aberration / sharpening, and the
# final opacity/background/view stage. fx_* and ob_* helpers are prepended
# by the framework.
CCB = r"""
vec2 ccb_lp(vec2 q_p) { return aurea_layer_uv(q_p) * aurea.layer.xy; }
float ccb_aa(float q_d) { return clamp(0.5 - q_d * aurea.layer.z, 0.0, 1.0); }
float ccb_cover(vec2 q_p) {
    vec2 q_d = min(q_p, aurea.layer.xy - q_p);
    float q_f = max(edgeFeather, 0.05);
    return smoothstep(-q_f, q_f, min(q_d.x, q_d.y));
}
vec2 ccb_noise_warp(vec2 q_p) {
    if (noiseWarp < 0.01) return q_p;
    float q_s = noiseScale * 0.01;
    float q_t = aurea.time.x * noiseSpeed;
    vec2 q_base = q_p / max(min(aurea.layer.x, aurea.layer.y), 1.0)
                * 4.0 * q_s + vec2(seed * 0.173, seed * 0.311);
    float q_n1 = fx_fbm(q_base + vec2(q_t * 0.7, -q_t * 0.5), 4);
    float q_n2 = fx_fbm(q_base + vec2(19.7 + q_t * 0.6, 7.3 - q_t * 0.8), 4);
    return q_p + (vec2(q_n1, q_n2) - 0.5) * 2.0 * noiseWarp;
}
vec4 ccb_raw(vec2 q_suv) {
    if (sampleSoftness > 0.5) {
        int q_taps = ob_taps(quality);
        if (abs(chromaticAberration) > 0.01) q_taps = max(q_taps / 3, 8);
        return fx_blur_src(q_suv, sampleSoftness, q_taps);
    }
    return fx_src(q_suv);
}
vec4 ccb_sample(vec2 q_srcPx, vec2 q_qPx) {
    vec2 q_p = ccb_noise_warp(q_srcPx);
    vec2 q_luv = q_p / aurea.layer.xy;
    float q_cover = 1.0;
    vec2 q_eluv = q_luv;
    if (edgeMode < 0.5) q_cover = ccb_cover(q_p);
    else q_eluv = ob_edge_uv(q_luv, edgeMode);
    vec2 q_suv = aurea_uv_from_layer(q_eluv);
    vec4 q_c;
    if (abs(chromaticAberration) > 0.01) {
        vec2 q_dir = q_p - q_qPx;
        float q_dl = length(q_dir);
        q_dir = q_dl > 0.5 ? q_dir / q_dl
              : normalize(q_p - aurea.layer.xy * 0.5 + vec2(0.001, 0.0));
        vec2 q_off = fx_uv(q_dir * chromaticAberration);
        vec4 q_cr = ccb_raw(q_suv + q_off);
        vec4 q_cg = ccb_raw(q_suv);
        vec4 q_cb = ccb_raw(q_suv - q_off);
        q_c = vec4(q_cr.r, q_cg.g, q_cb.b, q_cg.a);
    } else {
        q_c = ccb_raw(q_suv);
    }
    if (sharpenAmount > 0.5) {
        vec2 q_e = fx_uv(vec2(1.0));
        vec4 q_avg = 0.25 * (fx_src(q_suv + vec2(q_e.x, 0.0))
                           + fx_src(q_suv - vec2(q_e.x, 0.0))
                           + fx_src(q_suv + vec2(0.0, q_e.y))
                           + fx_src(q_suv - vec2(0.0, q_e.y)));
        float q_k = sharpenAmount * 0.01;
        q_c.rgb += (q_c.rgb - q_avg.rgb) * q_k;
        q_c.a += (q_c.a - q_avg.a) * q_k * 0.5;
    }
    return vec4(max(q_c.rgb, vec3(0.0)), clamp(q_c.a, 0.0, 1.0)) * q_cover;
}
vec4 ccb_final(vec4 q_c, vec2 q_uv, vec2 q_srcPx, vec2 q_qPx) {
    q_c *= effectOpacity * 0.01;
    int q_vm = int(floor(viewMode + 0.5));
    if (q_vm == 3) return fx_src(q_uv);
    if (q_vm == 2) return vec4(vec3(q_c.a), q_c.a);
    if (q_vm == 1) {
        vec2 q_d = (q_srcPx - q_qPx)
                 / max(min(aurea.layer.x, aurea.layer.y), 1.0) * 4.0;
        return vec4(clamp(vec3(0.5 + q_d.x, 0.5 + q_d.y, 0.5),
                          vec3(0.0), vec3(1.0)), 1.0);
    }
    if (backgroundMode > 0.5) {
        vec4 q_bg = backgroundMode < 1.5
            ? vec4(backgroundColor.rgb, 1.0) * (backgroundOpacity * 0.01)
            : fx_src(q_uv);
        q_c = q_c + q_bg * (1.0 - q_c.a);
    }
    return q_c;
}
float ccb_ease(float q_t, float q_mode) {
    int q_m = int(floor(q_mode + 0.5));
    q_t = clamp(q_t, 0.0, 1.0);
    if (q_m == 1) return q_t * q_t;
    if (q_m == 2) return 1.0 - (1.0 - q_t) * (1.0 - q_t);
    if (q_m == 3) return q_t * q_t * (3.0 - 2.0 * q_t);
    return q_t;
}
"""

PLUGINS = []

# ---------------------------------------------------------------- Bend It
# Original: Bend (angle, promo 55; identity 0), Start, End,
# Render Prestart (None/Static/Bend/Mirror), Distort (Legal cuts beyond
# End, Extended continues rigidly). Promo Distort=Extended so the whole
# layer stays visible bent.
PLUGINS.append(plug(
    "bend-it", "CC Bend It", "CC Distort",
    "Bends the layer along a true circular arc between the Start and End "
    "handles, like bending a steel bar until the ends meet.",
    [A("bend", "Bend", 55),
     P("startPoint", "Start", [0.5, 0.2]),
     P("endPoint", "End", [0.5, 0.8]),
     E("renderPrestart", "Render Prestart",
       ["None", "Static", "Bend", "Mirror"], 1),
     E("distortMode", "Distort", ["Legal", "Extended"], 1),
     F("curvatureScale", "Curvature Scale (%)", 100, 0, 400),
     F("lengthScale", "Length Scale (%)", 100, 10, 400),
     F("axisOffset", "Axis Offset (px)", 0, -1000, 1000),
     F("twistAmount", "Twist (deg)", 0, -360, 360),
     F("taperAmount", "Taper (%)", 0, -90, 300),
     F("innerCompression", "Inner Compression (%)", 0, -100, 100),
     F("waveAmount", "Flag Wave (px)", 0, 0, 300),
     F("waveFrequency", "Wave Frequency", 3, 0, 30),
     F("waveSpeed", "Wave Speed (Hz)", 0.5, 0, 10),
     F("shadingAmount", "Bend Shading (%)", 35, 0, 200),
     A("lightDirection", "Light Direction", -45),
     F("specularAmount", "Specular (%)", 20, 0, 200),
     F("shadowAmount", "Crease Shadow (%)", 25, 0, 100),
     F("shadowSoftness", "Shadow Softness (px)", 40, 1, 500),
     ] + EXT(),
    [preset("Default"),
     preset("Steel Bar", bend=150, distortMode=0, shadingAmount=60,
            specularAmount=70),
     preset("Flag Wave", bend=25, waveAmount=45, waveFrequency=4,
            waveSpeed=1.2, startPoint=[0.08, 0.5], endPoint=[0.92, 0.5]),
     preset("Full Curl", bend=320, distortMode=1, renderPrestart=2),
     preset("Mirror Fold", bend=110, renderPrestart=3, shadingAmount=50),
     preset("Gentle Arc", bend=28, shadingAmount=18, specularAmount=8),
     preset("Reverse Bend", bend=-95, lightDirection=60),
     preset("Horizontal Bend", bend=80, startPoint=[0.15, 0.5],
            endPoint=[0.85, 0.5]),
     preset("Twisted Ribbon", bend=70, twistAmount=140, taperAmount=35),
     preset("Tapered Peel", bend=120, taperAmount=-45,
            innerCompression=40),
     preset("No Prestart", bend=90, renderPrestart=0, shadowAmount=60),
     preset("Chrome Pipe", bend=180, shadingAmount=90, specularAmount=140,
            chromaticAberration=3),
     preset("Soft Paper", bend=45, sampleSoftness=2, shadingAmount=25,
            shadowSoftness=120),
     preset("Storm Flag", bend=40, waveAmount=80, waveFrequency=6,
            waveSpeed=2.5, noiseWarp=18, noiseSpeed=1.5)],
    [(1.0, CCB + r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_q = ccb_lp(uv);
    vec2 q_S = ccb_lp(startPoint); vec2 q_E = ccb_lp(endPoint);
    float q_L = max(length(q_E - q_S), 1.0);
    vec2 q_a = (q_E - q_S) / q_L; vec2 q_n = vec2(-q_a.y, q_a.x);
    q_S += q_n * axisOffset; q_E += q_n * axisOffset;
    float q_th = bend * curvatureScale * 0.01;
    if (q_th < 0.0) { q_n = -q_n; q_th = -q_th; }
    int q_pre = int(floor(renderPrestart + 0.5));
    float q_us = dot(q_q - q_S, q_a);
    bool q_mir = q_pre == 3 && q_us < 0.0;
    vec2 q_qq = q_q;
    if (q_mir) { q_qq -= 2.0 * q_us * q_a; q_us = -q_us; }
    vec2 q_src = q_qq;
    float q_keep = 1.0;
    float q_ph = 0.0;
    if (q_th > 1e-4) {
        float q_R = q_L / q_th;
        vec2 q_C = q_S + q_n * q_R;
        vec2 q_w = q_qq - q_C;
        float q_rho = length(q_w);
        q_ph = atan(dot(q_w, q_a), -dot(q_w, q_n));
        vec2 q_PE = q_S + q_R * (q_a * sin(q_th) + q_n * (1.0 - cos(q_th)));
        vec2 q_TE = q_a * cos(q_th) + q_n * sin(q_th);
        vec2 q_NE = -q_a * sin(q_th) + q_n * cos(q_th);
        float q_ue = dot(q_qq - q_PE, q_TE);
        float q_perp = (q_R - q_rho)
                     * (1.0 + innerCompression * 0.01
                        * clamp((q_R - q_rho) / max(q_R, 1.0), -1.0, 1.0));
        if (q_ph >= 0.0 && q_ph <= q_th) {
            q_src = q_S + q_a * (q_ph * q_R) + q_n * q_perp;
        } else if (q_ue > 0.0 && q_ph > q_th) {
            if (distortMode < 0.5) q_keep = ccb_aa(q_ue);
            q_src = q_S + q_a * (q_L + q_ue) + q_n * dot(q_qq - q_PE, q_NE);
            q_ph = q_th;
        } else if (q_us <= 0.0) {
            if (q_pre == 2)
                q_src = q_S + q_a * (q_ph * q_R) + q_n * q_perp;
            else if (q_pre == 0) q_keep = ccb_aa(-q_us);
            q_ph = 0.0;
        } else {
            q_keep = 0.0;
        }
    } else if (q_us < 0.0 && q_pre == 0) {
        q_keep = ccb_aa(-q_us);
    }
    if (q_mir) q_src -= 2.0 * dot(q_src - q_S, q_a) * q_a;
    // extensions in axis space: length, taper, twist, flag wave
    vec2 q_rel = q_src - q_S;
    float q_u = dot(q_rel, q_a); float q_v = dot(q_rel, q_n);
    float q_tn = clamp(q_u / q_L, -1.0, 2.0);
    q_u *= lengthScale * 0.01;
    q_v *= 1.0 + taperAmount * 0.01 * q_tn;
    q_v += tan(clamp(twistAmount * 0.0174533, -1.4, 1.4) * q_tn)
         * q_v * 0.35;
    q_v += sin(q_tn * waveFrequency * 6.2831853
               - aurea.time.x * waveSpeed * 6.2831853)
         * waveAmount * clamp(q_tn, 0.0, 1.0);
    q_src = q_S + q_a * q_u + q_n * q_v;
    vec4 q_c = ccb_sample(q_src, q_q) * q_keep;
    // cylindrical shading from the local bend angle
    vec2 q_ld = fx_dir(lightDirection);
    float q_ndl = cos(q_ph) * (-q_ld.y) + sin(q_ph) * q_ld.x;
    float q_shade = 1.0 + (q_ndl - 0.55) * shadingAmount * 0.01;
    q_shade -= shadowAmount * 0.01
             * exp(-abs(q_us) / max(shadowSoftness, 1.0)) * 0.6;
    float q_spec = pow(max(q_ndl, 0.0), 24.0) * specularAmount * 0.01;
    q_c.rgb = q_c.rgb * max(q_shade, 0.0) + vec3(q_spec) * q_c.a;
    return ccb_final(q_c, uv, q_src, q_q);
}
""")],
    900))

# ----------------------------------------------------------------- Bender
# Original: Amount (promo 35; identity 0), Style Bend/Marilyn/Sharp/Boxer,
# Adjust To Distance (off), Top, Base.
PLUGINS.append(plug(
    "bender", "CC Bender", "CC Distort",
    "Bends the layer sideways between a Base and a Top point in four "
    "styles, from a parabolic bend to a smooth S-curve.",
    [F("amount", "Amount", 35, -200, 200),
     E("style", "Style", ["Bend", "Marilyn", "Sharp", "Boxer"], 0),
     B("adjustToDistance", "Adjust To Distance", False),
     P("topPoint", "Top", [0.5, 0.0]),
     P("basePoint", "Base", [0.5, 1.0]),
     F("profilePower", "Profile Power", 1, 0.1, 5),
     F("profileBias", "Profile Bias (%)", 0, -90, 90),
     F("baseLock", "Base Lock (%)", 100, 0, 100),
     F("topLock", "Top Lock (%)", 0, 0, 100),
     F("bulgeAmount", "Mid Bulge (px)", 0, -600, 600),
     F("taperAmount", "Taper (%)", 0, -90, 300),
     F("lengthScale", "Length Scale (%)", 100, 10, 400),
     A("axisTilt", "Axis Tilt", 0),
     F("waveAmount", "Wave (px)", 0, 0, 300),
     F("waveFrequency", "Wave Frequency", 3, 0, 30),
     F("waveSpeed", "Wave Speed (Hz)", 0.5, 0, 10),
     F("shadingAmount", "Bend Shading (%)", 30, 0, 200),
     A("lightDirection", "Light Direction", -45),
     F("specularAmount", "Specular (%)", 15, 0, 200),
     F("endFade", "End Fade (px)", 0, 0, 500),
     ] + EXT(),
    [preset("Default"),
     preset("Marilyn Curve", style=1, amount=55, shadingAmount=45),
     preset("Sharp Kink", style=2, amount=45, profileBias=25),
     preset("Boxer S", style=3, amount=70, bulgeAmount=-60),
     preset("Adjust Distance", amount=60, adjustToDistance=True),
     preset("Lean Left", amount=-50, axisTilt=-12),
     preset("Waving Banner", amount=20, waveAmount=55, waveFrequency=4,
            waveSpeed=1.4, basePoint=[0.08, 0.5], topPoint=[0.92, 0.5]),
     preset("Extreme Bend", amount=140, shadingAmount=70,
            specularAmount=60),
     preset("Locked Top", style=1, amount=65, topLock=100, baseLock=20),
     preset("Tapered Tower", amount=40, taperAmount=-55),
     preset("Horizontal Shear", amount=45, basePoint=[0.5, 0.08],
            topPoint=[0.5, 0.92], style=2),
     preset("Chrome Column", amount=80, shadingAmount=95,
            specularAmount=150, chromaticAberration=2),
     preset("Soft Sway", amount=18, waveAmount=25, waveSpeed=0.4,
            sampleSoftness=2),
     preset("Glitch Bend", amount=90, style=2, noiseWarp=35,
            noiseScale=260, chromaticAberration=8)],
    [(1.0, CCB + r"""
float bd_profile(float q_t, int q_s) {
    if (q_s == 0) return q_t <= 0.0 ? 0.0
                       : (q_t <= 1.0 ? q_t * q_t : 1.0 + 2.0 * (q_t - 1.0));
    if (q_s == 1) { float q_c = clamp(q_t, 0.0, 1.0);
                    return 0.5 - 0.5 * cos(6.2831853 * q_c); }
    if (q_s == 2) return q_t <= 0.0 ? 0.0 : q_t;
    float q_c = clamp(q_t, 0.0, 1.0);
    return q_c * q_c * (3.0 - 2.0 * q_c);
}
vec4 aurea_main(vec2 uv) {
    vec2 q_q = ccb_lp(uv);
    vec2 q_B = ccb_lp(basePoint); vec2 q_T = ccb_lp(topPoint);
    float q_L = max(length(q_T - q_B), 1.0);
    vec2 q_a = fx_rot((q_T - q_B) / q_L, axisTilt);
    vec2 q_n = vec2(-q_a.y, q_a.x);
    vec2 q_rel = q_q - q_B;
    float q_t = dot(q_rel, q_a) / q_L;
    float q_v = dot(q_rel, q_n);
    float q_tb = clamp(q_t + profileBias * 0.01, -2.0, 3.0);
    float q_f = bd_profile(q_tb, int(floor(style + 0.5)));
    q_f = sign(q_f) * pow(abs(q_f), profilePower);
    float q_lock = mix(1.0 - baseLock * 0.01, 1.0, smoothstep(0.0, 0.35, q_t))
                 * mix(1.0, 1.0 - topLock * 0.01, smoothstep(0.65, 1.0, q_t));
    float q_D = amount * 0.01 * (adjustToDistance > 0.5 ? q_L * 0.5 : 400.0);
    float q_shift = q_D * q_f * q_lock
        + bulgeAmount * sin(clamp(q_t, 0.0, 1.0) * 3.14159265)
        + sin(q_t * waveFrequency * 6.2831853
              - aurea.time.x * waveSpeed * 6.2831853)
          * waveAmount * clamp(q_t, 0.0, 1.0);
    float q_u = q_t * q_L * lengthScale * 0.01;
    float q_vv = q_v * (1.0 + taperAmount * 0.01 * clamp(q_t, 0.0, 1.0));
    vec2 q_src = q_B + q_a * q_u + q_n * (q_vv + q_shift);
    vec4 q_c = ccb_sample(q_src, q_q);
    if (endFade > 0.5) {
        float q_dEnd = min(q_t, 1.0 - q_t) * q_L;
        q_c *= smoothstep(-endFade, endFade, q_dEnd);
    }
    float q_slope = clamp(q_shift / max(q_L, 1.0), -1.5, 1.5);
    vec2 q_ld = fx_dir(lightDirection);
    float q_ndl = clamp(0.75 + q_slope * q_ld.x * 1.6, 0.0, 1.6);
    float q_shade = 1.0 + (q_ndl - 0.75) * shadingAmount * 0.01;
    float q_spec = pow(max(q_ndl - 0.35, 0.0), 6.0) * specularAmount * 0.01;
    q_c.rgb = q_c.rgb * max(q_shade, 0.0) + vec3(q_spec) * q_c.a;
    return ccb_final(q_c, uv, q_src, q_q);
}
""")],
    900))

# ------------------------------------------------------------- Flo Motion
# Original: Finer Controls, Knot 1/Amount 1, Knot 2/Amount 2 (typed range
# -400..100, positive pulls into the knot), Tile Edges (on), Antialiasing,
# Falloff (default 2).
PLUGINS.append(plug(
    "flo-motion", "CC Flo Motion", "CC Distort",
    "Pulls or pushes the image around two knots like a vortex, sucking "
    "pixels in or blowing them out with a smooth falloff.",
    [B("finerControls", "Finer Controls", False),
     P("knot1", "Knot 1", [0.25, 0.5]),
     F("amount1", "Amount 1", 50, -400, 100),
     P("knot2", "Knot 2", [0.75, 0.5]),
     F("amount2", "Amount 2", -50, -400, 100),
     B("tileEdges", "Tile Edges", True),
     E("antialiasing", "Antialiasing", ["Low", "Medium", "High"], 1),
     F("falloff", "Falloff", 2, 0.01, 10),
     F("knot1Radius", "Knot 1 Radius (%)", 100, 5, 600),
     F("knot2Radius", "Knot 2 Radius (%)", 100, 5, 600),
     F("swirl1", "Knot 1 Swirl (deg)", 0, -720, 720),
     F("swirl2", "Knot 2 Swirl (deg)", 0, -720, 720),
     P("knot3", "Knot 3 (Extension)", [0.5, 0.22]),
     F("amount3", "Amount 3 (Extension)", 0, -400, 100),
     F("knot3Radius", "Knot 3 Radius (%)", 100, 5, 600),
     F("swirl3", "Knot 3 Swirl (deg)", 0, -720, 720),
     F("flowPulse", "Flow Pulse (%)", 0, 0, 200),
     F("flowSpeed", "Flow Speed (Hz)", 0.5, 0, 10),
     F("vortexSharpness", "Vortex Sharpness (%)", 100, 10, 400),
     F("shadingAmount", "Flow Shading (%)", 25, 0, 200),
     F("highlightAmount", "Flow Highlight (%)", 15, 0, 200),
     F("globalPull", "Global Pull (%)", 0, -100, 100),
     ] + EXT(),
    [preset("Default"),
     preset("Twin Vortices", amount1=85, amount2=85, swirl1=160,
            swirl2=-160),
     preset("Black Hole", amount1=100, knot1=[0.5, 0.5], amount2=0,
            knot1Radius=160, shadingAmount=70),
     preset("Explosion", amount1=-260, knot1=[0.5, 0.5], amount2=-120,
            chromaticAberration=5),
     preset("Liquid Swirl", swirl1=300, swirl2=300, amount1=35,
            amount2=35, falloff=3.5),
     preset("Fine Ripple", finerControls=True, amount1=90, amount2=-90,
            falloff=0.7),
     preset("Three Knots", amount3=70, amount1=45, amount2=-45,
            swirl3=120),
     preset("Pulsing Flow", flowPulse=80, flowSpeed=1.1, amount1=65,
            amount2=-65),
     preset("No Tile", tileEdges=False, amount1=80, amount2=-160,
            edgeMode=0),
     preset("Mirror Tile", tileEdges=True, amount1=-180, amount2=-180,
            falloff=4),
     preset("Tight Knots", knot1Radius=35, knot2Radius=35, amount1=90,
            amount2=90, vortexSharpness=220),
     preset("Wide Wash", knot1Radius=280, knot2Radius=280, falloff=6,
            amount1=40, amount2=-40),
     preset("Chrome Flow", shadingAmount=90, highlightAmount=120,
            swirl1=90, swirl2=-90),
     preset("Chaotic Current", noiseWarp=45, noiseScale=180,
            noiseSpeed=1.2, amount1=70, amount2=70, swirl1=200)],
    [(1.0, CCB + r"""
vec2 fm_knot(vec2 q_p, vec2 q_k, float q_amt, float q_radPct,
             float q_swirlDeg, float q_e, inout float q_jac) {
    vec2 q_d = q_p - q_k;
    float q_r = length(q_d);
    float q_R0 = 0.35 * min(aurea.layer.x, aurea.layer.y)
               * max(q_radPct * 0.01, 0.02);
    float q_g = pow(1.0 / (1.0 + (q_r / q_R0) * (q_r / q_R0)), q_e);
    float q_s = 1.0 + clamp(q_amt * 0.01, -0.98, 4.0) * q_g;
    q_jac += (q_s - 1.0) * 2.0;
    vec2 q_out = q_k + fx_rot(q_d, q_swirlDeg * 0.0174533 * q_g) * q_s;
    return q_out;
}
vec4 fm_sample(vec2 q_q, vec2 q_uv) {
    float q_fine = finerControls > 0.5 ? 0.05 : 1.0;
    float q_pulse = 1.0 + flowPulse * 0.01
        * sin(aurea.time.x * flowSpeed * 6.2831853 + seed * 0.37);
    float q_e = (1.0 / (0.25 + 0.75 * max(falloff, 0.0)))
              * vortexSharpness * 0.01;
    float q_jac = 0.0;
    vec2 q_p = q_q;
    q_p = fm_knot(q_p, ccb_lp(knot3), amount3 * q_fine * q_pulse,
                  knot3Radius, swirl3, q_e, q_jac);
    q_p = fm_knot(q_p, ccb_lp(knot2), amount2 * q_fine * q_pulse,
                  knot2Radius, swirl2, q_e, q_jac);
    q_p = fm_knot(q_p, ccb_lp(knot1), amount1 * q_fine * q_pulse,
                  knot1Radius, swirl1, q_e, q_jac);
    vec2 q_ctr = aurea.layer.xy * 0.5;
    q_p = q_ctr + (q_p - q_ctr) * (1.0 + globalPull * 0.01);
    vec4 q_c;
    if (tileEdges > 0.5) {
        vec2 q_luv = q_p / aurea.layer.xy;
        vec2 q_m = 1.0 - abs(1.0 - mod(q_luv, 2.0));
        q_m = clamp(q_m, 0.5 / aurea.layer.xy,
                    1.0 - 0.5 / aurea.layer.xy);
        vec2 q_mp = q_m * aurea.layer.xy;
        q_c = ccb_sample(q_mp, q_q);
        q_p = q_mp;
    } else {
        q_c = ccb_sample(q_p, q_q);
    }
    float q_shade = 1.0 + clamp(q_jac, -1.2, 1.2) * shadingAmount * 0.008;
    float q_hi = pow(clamp(abs(q_jac), 0.0, 1.5), 3.0)
               * highlightAmount * 0.01;
    q_c.rgb = q_c.rgb * max(q_shade, 0.0) + vec3(q_hi) * q_c.a;
    return ccb_final(q_c, q_uv, q_p, q_q);
}
vec4 aurea_main(vec2 uv) {
    int q_n = int(floor(antialiasing + 0.5)) + 1;
    vec2 q_q = ccb_lp(uv);
    if (q_n == 1) return fm_sample(q_q, uv);
    vec4 q_acc = vec4(0.0);
    float q_o = 1.0 / max(aurea.layer.z, 0.001);
    for (int q_j = 0; q_j < 3; ++q_j)
        for (int q_i = 0; q_i < 3; ++q_i) {
            if (q_i >= q_n || q_j >= q_n) continue;
            vec2 q_s = (vec2(float(q_i), float(q_j)) + 0.5) / float(q_n)
                     - 0.5;
            q_s = vec2(q_s.x * 0.894 - q_s.y * 0.447,
                       q_s.x * 0.447 + q_s.y * 0.894);
            q_acc += fm_sample(q_q + q_s * q_o, uv);
        }
    return q_acc / float(q_n * q_n);
}
""")],
    700))

# --------------------------------------------------------------- Griddler
# Original: Horizontal/Vertical Scale (negative mirrors), Tile Size,
# Rotation (promo 28; identity 0), Cut Tiles (on per Cycore manual).
# Promo scales 72 so the tile structure reads immediately.
PLUGINS.append(plug(
    "griddler", "CC Griddler", "CC Distort",
    "Cuts the layer into a grid of square tiles, each scaled and rotated "
    "around its own centre like a mosaic of turning cards.",
    [F("horizontalScale", "Horizontal Scale", 72, -1000, 1000),
     F("verticalScale", "Vertical Scale", 72, -1000, 1000),
     F("tileSize", "Tile Size", 10, 0.5, 100),
     A("rotation", "Rotation", 28),
     B("cutTiles", "Cut Tiles", True),
     F("tileAspect", "Tile Aspect (%)", 100, 10, 600),
     F("gridOffsetX", "Grid Offset X (px)", 0, -2000, 2000),
     F("gridOffsetY", "Grid Offset Y (px)", 0, -2000, 2000),
     A("gridAngle", "Grid Angle", 0),
     F("randomRotation", "Random Rotation (deg)", 0, 0, 360),
     F("randomScale", "Random Scale (%)", 0, 0, 200),
     F("randomOffset", "Random Offset (px)", 0, 0, 500),
     F("checkerAmount", "Checker Amount (%)", 0, -200, 200),
     F("rowOffset", "Brick Row Offset (%)", 0, -100, 100),
     F("tileGap", "Tile Gap (px)", 0, 0, 200),
     F("tileBorderWidth", "Tile Border (px)", 0, 0, 60),
     C("tileBorderColor", "Border Color", "#0A0C10"),
     F("tileShadow", "Tile Shadow (%)", 25, 0, 100),
     F("tileHighlight", "Tile Highlight (%)", 15, 0, 100),
     E("propertyMode", "Property",
       ["Red", "Green", "Blue", "Alpha", "Luminance", "Hue", "Lightness",
        "Saturation"], 4),
     F("propertyRotation", "Property Rotation (deg)", 0, -360, 360),
     F("propertyScale", "Property Scale (%)", 0, -200, 200),
     F("spinSpeed", "Spin Speed (Hz)", 0, -5, 5),
     F("scalePulse", "Scale Pulse (%)", 0, 0, 200),
     F("pulseSpeedExt", "Pulse Speed (Hz)", 0.5, 0, 10),
     ] + EXT(),
    [preset("Default"),
     preset("Mosaic Cards", tileSize=7, rotation=45, horizontalScale=58,
            verticalScale=58, tileGap=3, tileShadow=45),
     preset("Mirror Tiles", horizontalScale=-85, verticalScale=85,
            rotation=18),
     preset("Big Blocks", tileSize=26, rotation=32, horizontalScale=64,
            verticalScale=64, tileBorderWidth=3),
     preset("Fine Grid", tileSize=3.5, rotation=22, horizontalScale=80,
            verticalScale=80),
     preset("Random Shuffle", randomRotation=70, randomScale=45,
            randomOffset=14, rotation=10),
     preset("Checker Flip", checkerAmount=120, rotation=30,
            horizontalScale=75, verticalScale=75),
     preset("Brick Wall", rowOffset=50, tileAspect=190, tileSize=12,
            rotation=14, tileGap=4),
     preset("Luma Spin", propertyRotation=160, propertyMode=4,
            rotation=0, horizontalScale=78, verticalScale=78),
     preset("Hue Scale", propertyMode=5, propertyScale=130, rotation=20),
     preset("Spinning Grid", spinSpeed=0.25, rotation=0, tileSize=9),
     preset("Pulsing Tiles", scalePulse=45, pulseSpeedExt=0.8,
            rotation=24),
     preset("Uncut Flow", cutTiles=False, rotation=38,
            horizontalScale=55, verticalScale=110),
     preset("Glitch Grid", randomRotation=130, randomOffset=30,
            chromaticAberration=7, noiseWarp=12, tileSize=6)],
    [(1.0, CCB + r"""
float gd_property(vec4 q_premul) {
    vec4 q_c = fx_straight(q_premul);
    int q_m = int(floor(propertyMode + 0.5));
    if (q_m == 0) return q_c.r * q_c.a;
    if (q_m == 1) return q_c.g * q_c.a;
    if (q_m == 2) return q_c.b * q_c.a;
    if (q_m == 3) return q_c.a;
    if (q_m == 4) return fx_luma(q_c.rgb) * q_c.a;
    vec3 q_hsv = fx_rgb2hsv(clamp(q_c.rgb, vec3(0.0), vec3(1.0)));
    if (q_m == 5) return q_hsv.x * q_c.a;
    if (q_m == 6) return (max(max(q_c.r, q_c.g), q_c.b)
                        + min(min(q_c.r, q_c.g), q_c.b)) * 0.5 * q_c.a;
    return q_hsv.y * q_c.a;
}
vec4 aurea_main(vec2 uv) {
    vec2 q_q = ccb_lp(uv);
    vec2 q_ctr = aurea.layer.xy * 0.5;
    vec2 q_g = fx_rot(q_q - q_ctr, gridAngle) + q_ctr
             + vec2(gridOffsetX, gridOffsetY);
    float q_ts = max(tileSize * 0.01 * aurea.layer.x, 2.0);
    vec2 q_tile = vec2(q_ts, q_ts * tileAspect * 0.01);
    vec2 q_id = floor(q_g / q_tile);
    vec2 q_c = (q_id + 0.5) * q_tile;
    q_c.x += mod(q_id.y, 2.0) * rowOffset * 0.01 * q_tile.x;
    vec2 q_hash = fx_hash2(q_id + vec2(seed * 0.731, seed * 0.193));
    float q_prop = gd_property(fx_src(aurea_uv_from_layer(
        clamp((fx_rot(q_c - vec2(gridOffsetX, gridOffsetY) - q_ctr,
                      -gridAngle) + q_ctr) / aurea.layer.xy,
              vec2(0.0), vec2(1.0)))));
    float q_checker = mod(q_id.x + q_id.y, 2.0) * 2.0 - 1.0;
    float q_rot = rotation + aurea.time.x * spinSpeed * 6.2831853
        + (q_hash.x - 0.5) * 2.0 * randomRotation * 0.0174533
        + q_checker * checkerAmount * 0.01 * 0.7853982
        + (q_prop - 0.5) * propertyRotation * 0.0174533;
    float q_pulse = 1.0 + scalePulse * 0.01
        * sin(aurea.time.x * pulseSpeedExt * 6.2831853
              + (q_hash.y + seed * 0.01) * 6.2831853);
    vec2 q_sc = vec2(horizontalScale, verticalScale) * 0.01;
    q_sc *= q_pulse * (1.0 + (q_hash.y - 0.5) * randomScale * 0.01)
          * (1.0 + (q_prop - 0.5) * propertyScale * 0.01);
    q_sc = vec2(abs(q_sc.x) < 0.01 ? 0.01 * sign(q_sc.x + 1e-5) : q_sc.x,
                abs(q_sc.y) < 0.01 ? 0.01 * sign(q_sc.y + 1e-5) : q_sc.y);
    vec2 q_local = fx_rot(q_g - q_c, -q_rot) / q_sc;
    vec2 q_srcG = q_c + q_local
                + (q_hash - 0.5) * 2.0 * randomOffset;
    vec2 q_src = fx_rot(q_srcG - vec2(gridOffsetX, gridOffsetY) - q_ctr,
                        -gridAngle) + q_ctr;
    vec4 q_col = ccb_sample(q_src, q_q);
    float q_in = 1.0;
    if (cutTiles > 0.5) {
        vec2 q_dd = abs(q_local) - q_tile * 0.5;
        float q_sd = length(max(q_dd, vec2(0.0)))
                   + min(max(q_dd.x, q_dd.y), 0.0);
        q_in = ccb_aa(q_sd * min(abs(q_sc.x), abs(q_sc.y)));
        vec2 q_dc = abs(q_g - q_c) - q_tile * 0.5;
        q_in *= ccb_aa(max(q_dc.x, q_dc.y) + 0.5);
    }
    if (tileGap > 0.01) {
        vec2 q_dc = abs(q_g - q_c) - (q_tile * 0.5 - tileGap * 0.5);
        q_in *= ccb_aa(max(q_dc.x, q_dc.y));
    }
    q_col *= q_in;
    // bevel: highlight top-left inner edge, shadow bottom-right
    vec2 q_edgeD = q_tile * 0.5 - abs(q_g - q_c);
    float q_bev = exp(-min(q_edgeD.x, q_edgeD.y) / 6.0);
    float q_lit = clamp((q_c.x - q_g.x) / max(q_tile.x, 1.0)
                      + (q_c.y - q_g.y) / max(q_tile.y, 1.0), -1.0, 1.0);
    q_col.rgb *= 1.0 + q_bev * q_lit
               * (q_lit > 0.0 ? tileHighlight : tileShadow) * 0.01;
    if (tileBorderWidth > 0.01) {
        float q_bw = 1.0 - smoothstep(tileBorderWidth * 0.5,
                                      tileBorderWidth * 0.5 + 1.0,
                                      min(q_edgeD.x, q_edgeD.y));
        vec4 q_bc = vec4(tileBorderColor.rgb, 1.0) * q_in;
        q_col = mix(q_col, q_bc, q_bw * q_in);
    }
    return ccb_final(q_col, uv, q_src, q_q);
}
""")],
    500))

# ------------------------------------------------------------------- Lens
# Original: Center, Size (default 50), Convergence (promo 55; identity 0).
# The image outside the lens stays original (identity at Convergence 0);
# cut-out is an extension mode.
PLUGINS.append(plug(
    "lens", "CC Lens", "CC Distort",
    "A circular virtual lens that magnifies or pinches the image inside "
    "it, with a compressed rim like a glass ball.",
    [P("center", "Center", [0.5, 0.5]),
     F("size", "Size", 50, 0, 400),
     F("convergence", "Convergence", 55, -100, 100),
     E("outsideMode", "Outside Lens",
       ["Original", "Transparent", "Full Distort"], 0),
     E("lensShape", "Lens Shape",
       ["Circle", "Ellipse", "Rounded Square", "Squircle"], 0),
     F("lensAspect", "Lens Aspect (%)", 100, 10, 600),
     F("cornerRadius", "Corner Radius (%)", 35, 0, 100),
     F("magnification", "Magnification (%)", 100, 10, 600),
     F("fisheyeCurve", "Fisheye Curve (%)", 50, 0, 100),
     F("dispersion", "Dispersion (px)", 0, -60, 60),
     F("rimWidth", "Rim Width (px)", 3, 0, 80),
     C("rimColor", "Rim Color", "#DCE8F5"),
     F("rimOpacity", "Rim Opacity (%)", 45, 0, 100),
     C("glassTint", "Glass Tint", "#BFD9E8"),
     F("tintAmount", "Tint Amount (%)", 8, 0, 100),
     F("reflectionAmount", "Reflection (%)", 22, 0, 200),
     A("reflectionAngle", "Reflection Angle", -45),
     F("highlightAmount", "Highlight (%)", 35, 0, 300),
     F("highlightSize", "Highlight Size (%)", 35, 1, 100),
     F("innerVignette", "Inner Vignette (%)", 18, 0, 100),
     F("pulseAmountExt", "Size Pulse (%)", 0, 0, 100),
     F("pulseSpeedExt", "Pulse Speed (Hz)", 0.5, 0, 10),
     ] + EXT(),
    [preset("Default"),
     preset("Magnifying Glass", size=42, convergence=72, rimWidth=7,
            rimOpacity=80, highlightAmount=70),
     preset("Fisheye", size=150, convergence=-55, outsideMode=2,
            dispersion=5),
     preset("Pinch", size=65, convergence=-80, innerVignette=40),
     preset("Glass Orb", outsideMode=1, size=58, convergence=88,
            reflectionAmount=70, highlightAmount=110, tintAmount=22),
     preset("Liquid Glass Pill", lensShape=1, lensAspect=230, size=34,
            convergence=62, rimWidth=2, highlightAmount=55),
     preset("Rounded Window", lensShape=2, size=70, convergence=38,
            cornerRadius=30),
     preset("Squircle Lens", lensShape=3, size=62, convergence=58),
     preset("Tiny Bubble", size=18, convergence=80, center=[0.68, 0.34]),
     preset("Huge Soft Lens", size=190, convergence=30,
            sampleSoftness=2),
     preset("Chromatic Lens", dispersion=14, convergence=66, size=72),
     preset("Dark Crystal", glassTint="#2A3550", tintAmount=55,
            convergence=78, innerVignette=55),
     preset("Breathing Lens", pulseAmountExt=22, pulseSpeedExt=0.7,
            convergence=60),
     preset("Impact Warp", size=110, convergence=100, dispersion=9,
            chromaticAberration=6)],
    [(1.0, CCB + r"""
float ln_shapeDist(vec2 q_d, float q_R) {
    int q_m = int(floor(lensShape + 0.5));
    vec2 q_e = q_d / vec2(1.0, max(lensAspect * 0.01, 0.05));
    if (q_m == 0) return length(q_d) / q_R;
    if (q_m == 1) return length(q_e) / q_R;
    if (q_m == 3) {
        vec2 q_p = abs(q_e) / q_R;
        return pow(pow(q_p.x, 4.0) + pow(q_p.y, 4.0), 0.25);
    }
    float q_cr = clamp(cornerRadius * 0.01, 0.0, 1.0) * q_R;
    vec2 q_b = vec2(q_R) - q_cr;
    vec2 q_dd = abs(q_e) - q_b;
    float q_sd = length(max(q_dd, vec2(0.0)))
               + min(max(q_dd.x, q_dd.y), 0.0) - q_cr;
    return 1.0 + q_sd / q_R;
}
vec4 aurea_main(vec2 uv) {
    vec2 q_q = ccb_lp(uv);
    vec2 q_c = ccb_lp(center);
    float q_pulse = 1.0 + pulseAmountExt * 0.01
        * sin(aurea.time.x * pulseSpeedExt * 6.2831853 + seed * 0.41);
    float q_R = max(size * 0.01 * 0.5 * min(aurea.layer.x, aurea.layer.y)
                    * q_pulse, 1.0);
    vec2 q_d = q_q - q_c;
    float q_r = length(q_d);
    float q_x = ln_shapeDist(q_d, q_R);
    float q_cv = clamp(convergence * 0.01, -1.0, 1.0);
    float q_xc = min(q_x, 1.0);
    float q_xs;
    if (q_cv >= 0.0) {
        float q_k = 1.0 + 2.2 * q_cv;
        float q_ball = (exp(q_k * q_xc) - 1.0) / (exp(q_k) - 1.0);
        float q_poly = q_xc * (1.0 - q_cv * 0.55 * (1.0 - q_xc * q_xc));
        q_xs = mix(q_xc, mix(q_poly, q_ball, fisheyeCurve * 0.01), q_cv);
    } else {
        q_xs = pow(q_xc, 1.0 / (1.0 - 0.75 * q_cv));
        q_xs = mix(q_xc, q_xs, clamp(-q_cv * 1.4, 0.0, 1.0));
    }
    q_xs /= max(magnification * 0.01, 0.02);
    vec2 q_dir = q_r > 1e-4 ? q_d / q_r : vec2(0.0);
    vec2 q_srcIn = q_c + q_dir * q_xs * q_R
                 * (q_x > 1e-4 ? q_r / (q_x * q_R) : 1.0);
    float q_inside = ccb_aa((q_x - 1.0) * q_R);
    vec4 q_col;
    vec2 q_src = q_srcIn;
    if (outsideMode > 1.5) {
        float q_xo = q_x;
        float q_xso = q_cv >= 0.0
            ? q_xo * (1.0 - q_cv * 0.4 * exp(-q_xo))
            : pow(q_xo, 1.0 / (1.0 - 0.5 * q_cv));
        q_src = q_c + q_dir * q_xso * q_R
              * (q_x > 1e-4 ? q_r / (q_x * q_R) : 1.0);
        q_col = ccb_sample(q_src, q_q);
    } else {
        vec4 q_in = ccb_sample(q_srcIn, q_q);
        if (abs(dispersion) > 0.01) {
            vec2 q_off = q_dir * dispersion * q_xc;
            vec4 q_cr = ccb_sample(q_srcIn + q_off, q_q);
            vec4 q_cb = ccb_sample(q_srcIn - q_off, q_q);
            q_in = vec4(q_cr.r, q_in.g, q_cb.b, q_in.a);
        }
        // glass shading inside the lens
        float q_fres = pow(q_xc, 3.0);
        vec2 q_ld = fx_dir(reflectionAngle);
        float q_refl = pow(clamp(dot(normalize(q_d + vec2(0.001)), q_ld)
                                 * 0.5 + 0.5, 0.0, 1.0), 3.0)
                     * q_fres * reflectionAmount * 0.01;
        vec2 q_hp = q_c + q_ld * q_R * 0.45;
        float q_hi = exp(-pow(length(q_q - q_hp)
                              / max(q_R * highlightSize * 0.01, 1.0), 2.0))
                   * highlightAmount * 0.01;
        vec3 q_straight = fx_straight(q_in).rgb;
        q_straight = mix(q_straight, glassTint.rgb, tintAmount * 0.01);
        q_straight *= 1.0 - innerVignette * 0.01 * q_fres;
        q_in.rgb = q_straight * q_in.a
                 + vec3(q_refl + q_hi) * q_in.a;
        if (outsideMode > 0.5) {
            q_col = q_in * q_inside;
        } else {
            vec4 q_out = ccb_sample(q_q, q_q);
            q_col = mix(q_out, q_in, q_inside);
        }
        if (rimWidth > 0.01 && rimOpacity > 0.5) {
            float q_rim = exp(-pow(abs(q_x - 1.0) * q_R
                                   / max(rimWidth, 0.5), 2.0))
                        * rimOpacity * 0.01;
            vec3 q_rimCol = rimColor.rgb
                * (0.55 + 0.45 * dot(q_dir, fx_dir(reflectionAngle)));
            q_col.rgb += q_rimCol * q_rim * max(q_col.a, q_inside);
            q_col.a = max(q_col.a, q_rim * q_inside);
        }
    }
    return ccb_final(q_col, uv, q_src, q_q);
}
""")],
    400))

# -------------------------------------------------------------- Page Turn
# Original: Controls (Classic UI / corners), Fold Position [0.7,0.7],
# Fold Direction 315deg (= -45), Fold Radius 20 (promo 45), Light
# Direction -45, Render, Back Page layer, Back Opacity 75, Paper Color.
PLUGINS.append(plug(
    "page-turn", "CC Page Turn", "CC Distort",
    "Peels the layer back like a turning page, with a cylindrical curl, "
    "a shaded back side and a contact shadow on the flat page.",
    [E("controls", "Controls",
       ["Classic UI", "Top Left Corner", "Top Right Corner",
        "Bottom Left Corner", "Bottom Right Corner"], 0),
     P("foldPosition", "Fold Position", [0.7, 0.7]),
     A("foldDirection", "Fold Direction", -45),
     F("foldRadius", "Fold Radius", 45, 0, 1000),
     A("lightDirection", "Light Direction", -45),
     E("renderMode", "Render",
       ["Front & Back Page", "Back Page", "Front Page"], 0),
     LAYER("backPage", "Back Page"),
     F("backOpacity", "Back Opacity", 75, 0, 100),
     C("paperColor", "Paper Color", "#FFFFFF"),
     F("backBrightness", "Back Brightness (%)", 100, 0, 300),
     C("backTint", "Back Tint", "#FFFFFF"),
     B("backFlip", "Flip Back Image", False),
     F("backScale", "Back Scale (%)", 100, 10, 400),
     F("shadowAmount", "Shadow Amount (%)", 45, 0, 100),
     F("shadowSoftness", "Shadow Softness (px)", 30, 1, 500),
     F("shadowOffset", "Shadow Offset (px)", 0, -500, 500),
     F("specularAmount", "Specular (%)", 35, 0, 300),
     F("specularSharpness", "Specular Sharpness", 40, 1, 300),
     F("ambientAmount", "Ambient (%)", 35, 0, 100),
     F("creaseDarkening", "Crease Darkening (%)", 35, 0, 100),
     F("curlTightness", "Curl Tightness (%)", 100, 10, 400),
     F("foldWave", "Fold Wave (px)", 0, 0, 300),
     F("foldWaveFrequency", "Fold Wave Frequency", 3, 0, 30),
     F("paperThickness", "Paper Edge (px)", 1.5, 0, 40),
     C("edgeColor", "Paper Edge Color", "#E8E2D4"),
     F("autoTurnAmount", "Auto Turn (px)", 0, 0, 2000),
     F("autoTurnSpeed", "Auto Turn Speed (Hz)", 0.25, 0, 5),
     ] + EXT(),
    [preset("Default"),
     preset("Corner Peel", controls=4, foldPosition=[0.6, 0.55],
            foldRadius=55),
     preset("Top Left Reveal", controls=1, foldPosition=[0.38, 0.4],
            foldRadius=70),
     preset("Sharp Crease", foldRadius=8, creaseDarkening=65,
            shadowAmount=60),
     preset("Soft Roll", foldRadius=130, specularAmount=60,
            shadowSoftness=90),
     preset("Sticker Peel", controls=4, foldPosition=[0.66, 0.6],
            foldRadius=38, paperColor="#F5F5F5", backOpacity=100,
            paperThickness=3),
     preset("Dark Paper", paperColor="#23262E", backTint="#8A93A8",
            lightDirection=40),
     preset("Back Only", renderMode=1, foldRadius=80),
     preset("Front Only", renderMode=2, foldRadius=65),
     preset("Wavy Page", foldWave=26, foldWaveFrequency=4,
            foldRadius=60),
     preset("Auto Turn", autoTurnAmount=260, autoTurnSpeed=0.35,
            foldRadius=75),
     preset("Glossy Magazine", specularAmount=130,
            specularSharpness=90, backBrightness=115),
     preset("Matte Book", specularAmount=5, ambientAmount=55,
            shadowAmount=70, paperColor="#F3EDDF"),
     preset("Flipped Back", backFlip=True, backScale=85,
            foldPosition=[0.62, 0.62], foldRadius=58)],
    [(1.0, CCB + r"""
vec4 pt_tex(vec2 q_p, vec2 q_q) { return ccb_sample(q_p, q_q); }
vec4 pt_back(vec2 q_frontPx, vec2 q_backPx, vec4 q_front, vec2 q_n,
             vec2 q_F) {
    vec2 q_bp = q_backPx;
    if (backFlip > 0.5) q_bp -= 2.0 * dot(q_bp - q_F, q_n) * q_n;
    q_bp = q_F + (q_bp - q_F) / max(backScale * 0.01, 0.02);
    vec4 q_b;
    if (backPage_connected) {
        vec2 q_luv = q_bp / aurea.layer.xy;
        q_b = textureLod(backPage, aurea_uv_from_layer(
            edgeMode < 0.5 ? q_luv : ob_edge_uv(q_luv, edgeMode)), 0.0);
        if (edgeMode < 0.5) q_b *= ccb_cover(q_bp);
    } else {
        q_b = vec4(paperColor.rgb, 1.0);
    }
    vec4 q_bs = q_b.a > 1e-5 ? q_b / q_b.a : vec4(paperColor.rgb, 1.0);
    vec4 q_fs = q_front.a > 1e-5 ? q_front / q_front.a : vec4(0.0);
    vec3 q_c = mix(q_fs.rgb, q_bs.rgb * backTint.rgb
                   * backBrightness * 0.01,
                   clamp(backOpacity * 0.01, 0.0, 1.0));
    float q_a = max(q_front.a, q_b.a * clamp(backOpacity * 0.01, 0.0, 1.0));
    return vec4(q_c * q_a, q_a);
}
vec4 aurea_main(vec2 uv) {
    const float q_PI = 3.14159265;
    vec2 q_q = ccb_lp(uv);
    vec2 q_F = ccb_lp(foldPosition);
    // AE Fold Direction is the fold-line angle; the peel normal points
    // from the flat page toward the peeled corner.
    vec2 q_n = -fx_dir(foldDirection);
    float q_R = max(foldRadius * curlTightness * 0.01, 1.0);
    int q_ui = int(floor(controls + 0.5));
    if (q_ui > 0) {
        vec2 q_C = vec2(q_ui == 2 || q_ui == 4 ? aurea.layer.x : 0.0,
                        q_ui >= 3 ? aurea.layer.y : 0.0);
        vec2 q_dv = q_C - q_F;
        float q_dl = length(q_dv);
        q_n = q_dl > 1e-3 ? q_dv / q_dl : vec2(0.7071);
        q_F = q_F + q_n * (q_dl - q_PI * q_R) * 0.5;
    }
    q_F += q_n * sin(aurea.time.x * autoTurnSpeed * 6.2831853
                     + seed * 0.23) * autoTurnAmount;
    vec2 q_tan = vec2(-q_n.y, q_n.x);
    float q_wave = sin(dot(q_q - q_F, q_tan)
                       / max(min(aurea.layer.x, aurea.layer.y), 1.0)
                       * foldWaveFrequency * 6.2831853) * foldWave;
    float q_d = dot(q_q - q_F, q_n) + q_wave;
    vec3 q_L3 = normalize(vec3(fx_dir(lightDirection), 1.1));
    vec3 q_H = normalize(q_L3 + vec3(0.0, 0.0, 1.0));
    int q_mode = int(floor(renderMode + 0.5));
    float q_amb = ambientAmount * 0.01;
    float q_wFlat = ccb_aa(q_d);
    vec4 q_o = vec4(0.0);
    vec2 q_srcRep = q_q;
    if (q_wFlat > 0.0) {
        vec2 q_pA = q_q + q_n * (q_PI * q_R - 2.0 * q_d);
        vec4 q_A = pt_back(q_pA, q_q - q_n * q_PI * q_R,
                           pt_tex(q_pA, q_q), q_n, q_F);
        q_A.rgb *= q_amb + (1.0 - q_amb) * (0.72 + 0.28 * q_L3.z);
        vec2 q_l2 = normalize(q_L3.xy + vec2(1e-6));
        vec2 q_qs = q_q + q_l2 * ((2.0 * q_R + shadowOffset)
                    * length(q_L3.xy) / max(q_L3.z, 0.05));
        float q_ds = dot(q_qs - q_F, q_n);
        vec2 q_pS = q_qs + q_n * (q_PI * q_R - 2.0 * q_ds);
        float q_sh = pt_tex(q_pS, q_q).a * step(q_ds, 0.0);
        float q_soft = exp(q_d / max(shadowSoftness, 1.0));
        float q_ao = 1.0 - creaseDarkening * 0.01
                   * exp(q_d / (0.6 * q_R));
        vec4 q_D = pt_tex(q_q, q_q);
        q_D.rgb *= (1.0 - shadowAmount * 0.01 * q_sh
                    * (0.35 + 0.65 * q_soft)) * q_ao;
        if (q_mode == 1) q_D = vec4(0.0);
        if (q_mode == 2) q_A = vec4(0.0);
        q_o += (q_A + q_D * (1.0 - q_A.a)) * q_wFlat;
        q_srcRep = q_pA;
    }
    float q_wCurl = (1.0 - q_wFlat) * ccb_aa(q_d - q_R);
    if (q_wCurl > 0.0) {
        float q_as = asin(clamp(q_d / q_R, 0.0, 1.0));
        float q_phB = q_PI - q_as;
        float q_phC = q_as;
        vec2 q_pB = q_q + q_n * (q_R * q_phB - q_d);
        vec2 q_pC = q_q + q_n * (q_R * q_phC - q_d);
        vec3 q_nB = vec3(q_n * sin(q_phB), -cos(q_phB));
        vec3 q_nC = vec3(-q_n * sin(q_phC), cos(q_phC));
        float q_sB = q_amb + (1.0 - q_amb)
                   * max(dot(q_nB, q_L3), 0.0) / max(q_L3.z, 0.05)
                   + specularAmount * 0.01
                   * pow(max(dot(q_nB, q_H), 0.0), specularSharpness);
        float q_sC = q_amb + (1.0 - q_amb)
                   * max(dot(q_nC, q_L3), 0.0) / max(q_L3.z, 0.05)
                   + specularAmount * 0.005
                   * pow(max(dot(q_nC, q_H), 0.0), specularSharpness);
        vec4 q_B = pt_back(q_pB,
                           q_pB - 2.0 * q_n * dot(q_pB - q_F, q_n),
                           pt_tex(q_pB, q_q), q_n, q_F);
        vec4 q_C = pt_tex(q_pC, q_q);
        q_B.rgb *= q_sB;
        q_C.rgb *= q_sC;
        if (q_mode == 1) q_C = vec4(0.0);
        if (q_mode == 2) q_B = vec4(0.0);
        q_o += (q_B + q_C * (1.0 - q_B.a)) * q_wCurl;
        q_srcRep = q_pB;
    }
    if (paperThickness > 0.01) {
        float q_edge = exp(-pow(abs(q_d - q_R)
                                / max(paperThickness, 0.5), 2.0));
        q_o.rgb += edgeColor.rgb * q_edge * q_o.a * 0.6;
    }
    return ccb_final(q_o, uv, q_srcRep, q_q);
}
""")],
    900))

# -------------------------------------------------------------- Power Pin
# Original: Top Left/Right, Bottom Left/Right (promo trapezoid; identity
# corners), Perspective 100, Unstretch, Expansion (%) Top/Left/Right/
# Bottom. Note the original corner order is TL TR BL BR.
PLUGINS.append(plug(
    "power-pin", "CC Power Pin", "CC Distort",
    "Pins the four corners anywhere with true perspective, like "
    "stretching the layer on a rubber sheet for screen replacement.",
    [P("topLeft", "Top Left", [0.08, 0.12]),
     P("topRight", "Top Right", [0.92, 0.04]),
     P("bottomLeft", "Bottom Left", [0.04, 0.92]),
     P("bottomRight", "Bottom Right", [0.96, 0.84]),
     F("perspective", "Perspective", 100, 0, 100),
     B("unstretch", "Unstretch", False),
     F("expansionTop", "Expansion (%) Top", 0, -100, 400),
     F("expansionLeft", "Expansion (%) Left", 0, -100, 400),
     F("expansionRight", "Expansion (%) Right", 0, -100, 400),
     F("expansionBottom", "Expansion (%) Bottom", 0, -100, 400),
     F("insetAmount", "Inset (%)", 0, -100, 90),
     F("quadScale", "Quad Scale (%)", 100, 5, 600),
     A("quadRotation", "Quad Rotation", 0),
     F("quadOffsetX", "Quad Offset X (px)", 0, -2000, 2000),
     F("quadOffsetY", "Quad Offset Y (px)", 0, -2000, 2000),
     F("skewX", "Skew X (%)", 0, -200, 200),
     F("skewY", "Skew Y (%)", 0, -200, 200),
     F("gridAmount", "Grid Overlay (%)", 0, 0, 100),
     I("gridDivisions", "Grid Divisions", 4, 1, 40),
     C("gridColor", "Grid Color", "#35D0FF"),
     F("edgeLineWidth", "Edge Line (px)", 0, 0, 60),
     C("edgeLineColor", "Edge Line Color", "#FFD23F"),
     F("markerSize", "Corner Markers (px)", 0, 0, 120),
     C("markerColor", "Marker Color", "#FF4D6D"),
     F("shadingAmount", "Perspective Shading (%)", 20, 0, 200),
     A("lightDirection", "Light Direction", -45),
     F("animateAmount", "Wobble (px)", 0, 0, 500),
     F("animateSpeed", "Wobble Speed (Hz)", 0.5, 0, 10),
     ] + EXT(),
    [preset("Default"),
     preset("Screen Replace", topLeft=[0.16, 0.2], topRight=[0.86, 0.13],
            bottomLeft=[0.12, 0.84], bottomRight=[0.9, 0.76],
            gridAmount=35),
     preset("Billboard", topLeft=[0.22, 0.08], topRight=[0.95, 0.22],
            bottomLeft=[0.18, 0.72], bottomRight=[0.88, 0.95]),
     preset("Floor Plane", topLeft=[0.3, 0.32], topRight=[0.7, 0.32],
            bottomLeft=[0.02, 0.98], bottomRight=[0.98, 0.98],
            shadingAmount=55),
     preset("Ceiling", topLeft=[0.02, 0.02], topRight=[0.98, 0.02],
            bottomLeft=[0.32, 0.68], bottomRight=[0.68, 0.68]),
     preset("No Perspective", perspective=0, topLeft=[0.1, 0.18],
            topRight=[0.9, 0.05], bottomLeft=[0.05, 0.9],
            bottomRight=[0.95, 0.8]),
     preset("Half Perspective", perspective=50),
     preset("Unstretch Rectify", unstretch=True, topLeft=[0.18, 0.22],
            topRight=[0.84, 0.14], bottomLeft=[0.14, 0.86],
            bottomRight=[0.88, 0.78]),
     preset("Expanded Pins", expansionTop=25, expansionLeft=25,
            expansionRight=25, expansionBottom=25),
     preset("Cropped Pins", expansionTop=-18, expansionLeft=-18,
            expansionRight=-18, expansionBottom=-18, insetAmount=12),
     preset("Rotated Quad", quadRotation=18, quadScale=82),
     preset("Skewed Poster", skewX=35, skewY=-14, shadingAmount=40),
     preset("Tracking Grid", gridAmount=80, gridDivisions=8,
            edgeLineWidth=2.5, markerSize=16),
     preset("Wobbling Sign", animateAmount=26, animateSpeed=0.8,
            shadingAmount=45)],
    [(1.0, CCB + r"""
mat3 pp_hmat(vec2 q_p0, vec2 q_p1, vec2 q_p2, vec2 q_p3) {
    vec2 q_s = q_p0 - q_p1 + q_p2 - q_p3;
    vec2 q_d1 = q_p1 - q_p2;
    vec2 q_d2 = q_p3 - q_p2;
    float q_den = q_d1.x * q_d2.y - q_d2.x * q_d1.y;
    float q_g = abs(q_den) > 1e-9
        ? (q_s.x * q_d2.y - q_d2.x * q_s.y) / q_den : 0.0;
    float q_h = abs(q_den) > 1e-9
        ? (q_d1.x * q_s.y - q_s.x * q_d1.y) / q_den : 0.0;
    return mat3(q_p1.x - q_p0.x + q_g * q_p1.x,
                q_p1.y - q_p0.y + q_g * q_p1.y, q_g,
                q_p3.x - q_p0.x + q_h * q_p3.x,
                q_p3.y - q_p0.y + q_h * q_p3.y, q_h,
                q_p0.x, q_p0.y, 1.0);
}
vec2 pp_binv(vec2 q_q, vec2 q_p0, vec2 q_p1, vec2 q_p2, vec2 q_p3) {
    vec2 q_e = q_p1 - q_p0;
    vec2 q_f = q_p3 - q_p0;
    vec2 q_g = q_p0 - q_p1 + q_p2 - q_p3;
    vec2 q_h = q_q - q_p0;
    float q_k2 = q_g.x * q_f.y - q_g.y * q_f.x;
    float q_k1 = q_e.x * q_f.y - q_e.y * q_f.x
               + q_h.x * q_g.y - q_h.y * q_g.x;
    float q_k0 = q_h.x * q_e.y - q_h.y * q_e.x;
    float q_v;
    if (abs(q_k2) < 1e-6) q_v = abs(q_k1) > 1e-9 ? -q_k0 / q_k1 : 0.5;
    else {
        float q_w = sqrt(max(q_k1 * q_k1 - 4.0 * q_k0 * q_k2, 0.0));
        float q_v1 = (-q_k1 - q_w) / (2.0 * q_k2);
        float q_v2 = (-q_k1 + q_w) / (2.0 * q_k2);
        q_v = abs(q_v1 - 0.5) < abs(q_v2 - 0.5) ? q_v1 : q_v2;
    }
    vec2 q_den = q_e + q_g * q_v;
    float q_u = abs(q_den.x) > abs(q_den.y)
        ? (q_h.x - q_f.x * q_v) / q_den.x
        : (q_h.y - q_f.y * q_v) / q_den.y;
    return vec2(q_u, q_v);
}
vec4 aurea_main(vec2 uv) {
    vec2 q_q = ccb_lp(uv);
    vec2 q_p0 = ccb_lp(topLeft);
    vec2 q_p1 = ccb_lp(topRight);
    vec2 q_p2 = ccb_lp(bottomRight);
    vec2 q_p3 = ccb_lp(bottomLeft);
    vec2 q_ctr = (q_p0 + q_p1 + q_p2 + q_p3) * 0.25;
    float q_wob = sin(aurea.time.x * animateSpeed * 6.2831853
                      + seed * 0.29) * animateAmount;
    vec2 q_off = vec2(quadOffsetX + q_wob, quadOffsetY + q_wob * 0.6);
    // quad transform extensions around the centroid
    vec2 q_pts[4];
    q_pts[0] = q_p0; q_pts[1] = q_p1; q_pts[2] = q_p2; q_pts[3] = q_p3;
    for (int q_i = 0; q_i < 4; ++q_i) {
        vec2 q_r = q_pts[q_i] - q_ctr;
        q_r *= (1.0 - insetAmount * 0.01) * quadScale * 0.01;
        q_r = fx_rot(q_r, quadRotation);
        q_r += vec2(q_r.y * skewX * 0.01, q_r.x * skewY * 0.01);
        q_pts[q_i] = q_ctr + q_r + q_off;
    }
    q_p0 = q_pts[0]; q_p1 = q_pts[1]; q_p2 = q_pts[2]; q_p3 = q_pts[3];
    vec4 q_ex = vec4(expansionLeft, expansionTop,
                     expansionRight, expansionBottom) * 0.01;
    vec2 q_lo = -q_ex.xy;
    vec2 q_span = 1.0 + q_ex.xy + q_ex.zw;
    float q_pw = clamp(perspective * 0.01, 0.0, 1.0);
    vec2 q_luv;
    float q_ok = 1.0;
    vec2 q_st;
    if (unstretch > 0.5) {
        q_st = aurea_layer_uv(uv) * q_span + q_lo;
        vec3 q_hh = pp_hmat(q_p0, q_p1, q_p2, q_p3) * vec3(q_st, 1.0);
        vec2 q_bl = q_p0 + (q_p1 - q_p0) * q_st.x + (q_p3 - q_p0) * q_st.y
                  + (q_p0 - q_p1 + q_p2 - q_p3) * q_st.x * q_st.y;
        vec2 q_srcPx = mix(q_bl, q_hh.xy / max(q_hh.z, 1e-6), q_pw);
        q_luv = q_srcPx / aurea.layer.xy;
        q_ok = step(0.0, q_hh.z);
    } else {
        vec3 q_r = inverse(pp_hmat(q_p0, q_p1, q_p2, q_p3))
                 * vec3(q_q, 1.0);
        q_ok = q_r.z > 0.0 ? 1.0 : 0.0;
        vec2 q_h = q_r.xy / max(q_r.z, 1e-6);
        vec2 q_b = pp_binv(q_q, q_p0, q_p1, q_p2, q_p3);
        q_st = mix(q_b, q_h, q_pw);
        q_luv = (q_st - q_lo) / q_span;
    }
    vec2 q_srcPx = q_luv * aurea.layer.xy;
    vec4 q_c = ccb_sample(q_srcPx, q_q) * q_ok;
    // foreshortening shade: darker where the quad compresses
    float q_foreshorten = clamp(length(q_p1 - q_p0)
                                / max(length(q_p2 - q_p3), 1.0), 0.3, 2.5);
    vec2 q_ld = fx_dir(lightDirection);
    float q_shade = 1.0 + (mix(q_foreshorten, 1.0, q_st.y) - 1.0)
                  * shadingAmount * 0.01 * (0.5 - q_ld.y * 0.5);
    q_c.rgb *= max(q_shade, 0.0);
    float q_inQuad = step(0.0, q_st.x) * step(q_st.x, 1.0)
                   * step(0.0, q_st.y) * step(q_st.y, 1.0) * q_ok;
    if (gridAmount > 0.5 && q_inQuad > 0.5) {
        vec2 q_gv = abs(fract(q_st * float(gridDivisions)) - 0.5);
        float q_line = 1.0 - smoothstep(0.0, 0.06, min(q_gv.x, q_gv.y));
        q_c.rgb = mix(q_c.rgb, gridColor.rgb * q_c.a,
                      q_line * gridAmount * 0.01);
    }
    if (edgeLineWidth > 0.01) {
        vec2 q_ed = min(q_st, 1.0 - q_st)
                  * vec2(length(q_p1 - q_p0), length(q_p3 - q_p0));
        float q_line = exp(-pow(min(q_ed.x, q_ed.y)
                                / max(edgeLineWidth, 0.5), 2.0));
        q_c.rgb += edgeLineColor.rgb * q_line * q_ok;
        q_c.a = max(q_c.a, q_line * q_ok);
    }
    if (markerSize > 0.5) {
        float q_md = min(min(length(q_q - q_p0), length(q_q - q_p1)),
                         min(length(q_q - q_p2), length(q_q - q_p3)));
        float q_mk = ccb_aa(q_md - markerSize);
        q_c.rgb = mix(q_c.rgb, markerColor.rgb, q_mk);
        q_c.a = max(q_c.a, q_mk);
    }
    return ccb_final(q_c, uv, q_srcPx, q_q);
}
""")],
    1200))

# ----------------------------------------------------------- Ripple Pulse
# Original: Center, Pulse Level (animate; promo 60, identity 0, must be
# keyframed in AE - here it scales an analytic wave train and Auto Pulse
# can simulate the keyframed history), Time Span (sec) 1, Amplitude 100,
# Render Bump As Well.
PLUGINS.append(plug(
    "ripple-pulse", "CC Ripple Pulse", "CC Distort",
    "Ripples travel outward from a centre like a pebble dropped in a "
    "pool, refracting the image with a damped wave train.",
    [P("center", "Center", [0.5, 0.5]),
     F("pulseLevel", "Pulse Level (animate)", 60, -1000, 1000),
     F("timeSpan", "Time Span (sec)", 1, 0.01, 100),
     F("amplitude", "Amplitude", 100, -1000, 1000),
     B("renderBump", "Render Bump As Well", False),
     F("wavelength", "Wavelength (px)", 90, 4, 2000),
     F("waveSpeed", "Wave Speed (%)", 100, -400, 400),
     F("damping", "Damping (%)", 45, 0, 100),
     F("ringWidth", "Ring Train Width (%)", 100, 5, 600),
     F("centerRadius", "Center Radius (px)", 0, 0, 1000),
     E("directionMode", "Direction",
       ["Outward", "Inward", "Standing"], 0),
     E("waveShape", "Wave Shape",
       ["Sine", "Sharp Crest", "Soft Square", "Sawtooth"], 0),
     F("secondaryAmount", "Secondary Wave (%)", 0, 0, 200),
     F("secondaryWavelength", "Secondary Wavelength (px)", 37, 4, 1000),
     A("interferenceAngle", "Interference Angle", 35),
     F("ellipticity", "Ellipticity (%)", 100, 10, 600),
     A("ellipseAngle", "Ellipse Angle", 0),
     F("refractionAmount", "Refraction (%)", 100, 0, 400),
     F("highlightAmount", "Crest Highlight (%)", 30, 0, 300),
     F("causticAmount", "Caustics (%)", 0, 0, 300),
     F("bumpStrength", "Bump Strength (%)", 100, 0, 400),
     F("autoPulseAmount", "Auto Pulse (%)", 0, 0, 200),
     F("autoPulseSpeed", "Auto Pulse Speed (Hz)", 0.5, 0, 10),
     ] + EXT(),
    [preset("Default"),
     preset("Pebble Drop", pulseLevel=85, amplitude=130, wavelength=70,
            damping=60, autoPulseAmount=70, autoPulseSpeed=0.4),
     preset("Gentle Pool", pulseLevel=35, amplitude=60, wavelength=150,
            waveSpeed=55, highlightAmount=18),
     preset("Shockwave", pulseLevel=140, amplitude=220, wavelength=190,
            ringWidth=45, chromaticAberration=6),
     preset("Inward Pulse", directionMode=1, pulseLevel=-80,
            amplitude=140),
     preset("Standing Waves", directionMode=2, wavelength=80,
            secondaryAmount=60),
     preset("Sharp Crests", waveShape=1, amplitude=150, wavelength=85,
            highlightAmount=80),
     preset("Interference", secondaryAmount=85, interferenceAngle=60,
            wavelength=95, secondaryWavelength=61),
     preset("Elliptical Ripple", ellipticity=210, ellipseAngle=24,
            amplitude=120),
     preset("Caustic Water", causticAmount=110, highlightAmount=70,
            amplitude=90, wavelength=64),
     preset("Bump Map Out", renderBump=True, bumpStrength=160,
            amplitude=120),
     preset("Slow Motion", timeSpan=3.2, waveSpeed=35, amplitude=110),
     preset("Rain Rings", autoPulseAmount=120, autoPulseSpeed=1.6,
            wavelength=55, damping=75, noiseWarp=10),
     preset("Seismic", pulseLevel=220, amplitude=320, wavelength=260,
            waveShape=3, chromaticAberration=9)],
    [(1.0, CCB + r"""
float rp_wave(float q_ph) {
    int q_m = int(floor(waveShape + 0.5));
    float q_s = sin(q_ph);
    if (q_m == 1) return sign(q_s) * pow(abs(q_s), 0.45);
    if (q_m == 2) return tanh(q_s * 2.2);
    if (q_m == 3) return fract(q_ph / 6.2831853) * 2.0 - 1.0;
    return q_s;
}
float rp_height(float q_r, float q_t) {
    float q_lam = max(wavelength, 4.0);
    float q_dir = directionMode < 0.5 ? 1.0
                : (directionMode < 1.5 ? -1.0 : 0.0);
    float q_ph = 6.2831853 * (q_r / q_lam
                 - q_dir * q_t * waveSpeed * 0.01 / max(timeSpan, 0.01));
    float q_train = max(ringWidth * 0.01, 0.05);
    float q_env = exp(-q_r / (q_lam * 6.0 * q_train)
                      * (0.25 + damping * 0.01))
                * (1.0 - exp(-max(q_r - centerRadius, 0.0)
                             / (q_lam * 0.35)));
    float q_h = rp_wave(q_ph) * q_env;
    if (directionMode > 1.5)
        q_h *= cos(q_t * waveSpeed * 0.01 / max(timeSpan, 0.01)
                   * 6.2831853);
    return q_h;
}
vec4 aurea_main(vec2 uv) {
    vec2 q_q = ccb_lp(uv);
    vec2 q_c = ccb_lp(center);
    vec2 q_d = fx_rot(q_q - q_c, -ellipseAngle);
    q_d.y /= max(ellipticity * 0.01, 0.05);
    float q_r = length(q_d);
    float q_auto = 1.0 + autoPulseAmount * 0.01
        * sin(aurea.time.x * autoPulseSpeed * 6.2831853 + seed * 0.53);
    float q_level = pulseLevel * 0.01 * q_auto;
    float q_amp = amplitude * 0.01 * q_level;
    float q_e = 1.5;
    float q_h = rp_height(q_r, aurea.time.x);
    float q_dh = (rp_height(q_r + q_e, aurea.time.x)
                - rp_height(max(q_r - q_e, 0.0), aurea.time.x))
               / (q_r + q_e - max(q_r - q_e, 0.0));
    vec2 q_dirE = q_r > 1e-4 ? q_d / q_r : vec2(0.0);
    vec2 q_dir = fx_rot(vec2(q_dirE.x,
                             q_dirE.y / max(ellipticity * 0.01, 0.05)),
                        ellipseAngle);
    float q_disp = q_amp * q_dh * wavelength * 0.16
                 * refractionAmount * 0.01;
    vec2 q_src = q_q - q_dir * q_disp;
    if (secondaryAmount > 0.5) {
        vec2 q_sd = fx_dir(interferenceAngle);
        float q_sph = dot(q_q - q_c, q_sd)
                    / max(secondaryWavelength, 4.0) * 6.2831853
                    - aurea.time.x / max(timeSpan, 0.01) * 6.2831853;
        q_src -= q_sd * cos(q_sph) * secondaryAmount * 0.01
               * abs(q_amp) * 6.0
               * exp(-q_r / max(wavelength * 5.0, 1.0));
    }
    vec4 q_col = ccb_sample(q_src, q_q);
    float q_crest = clamp(q_h * q_level, -1.5, 1.5);
    q_col.rgb *= 1.0 + q_crest * highlightAmount * 0.006;
    if (causticAmount > 0.5) {
        float q_ca = pow(clamp(1.0 - abs(q_dh * wavelength * 0.14),
                               0.0, 1.0), 6.0);
        q_col.rgb += vec3(0.75, 0.9, 1.0) * q_ca
                   * causticAmount * 0.01 * q_col.a
                   * clamp(abs(q_level), 0.0, 1.5);
    }
    if (renderBump > 0.5) {
        float q_bump = clamp(0.5 + 0.5 * q_h * bumpStrength * 0.01
                             * clamp(q_level, -1.5, 1.5), 0.0, 1.0);
        float q_a = fx_src(uv).a;
        q_col = vec4(q_col.rgb, q_bump * q_a);
    }
    return ccb_final(q_col, uv, q_src, q_q);
}
""")],
    600))

# ------------------------------------------------------------------ Slant
# Original: Slant (promo 35; identity 0), Stretching, Height 100, Floor,
# Set Color, Color.
PLUGINS.append(plug(
    "slant", "CC Slant", "CC Distort",
    "Tilts the layer around a floor line with optional stretching and "
    "height scaling, the classic way to cast text shadows.",
    [F("slant", "Slant", 35, -1000, 1000),
     B("stretching", "Stretching", False),
     F("height", "Height", 100, -1000, 1000),
     P("floorPoint", "Floor", [0.5, 1.0]),
     B("setColor", "Set Color", False),
     C("matteColor", "Color", "#000000"),
     F("horizontalScale", "Horizontal Scale (%)", 100, 5, 600),
     F("verticalOffset", "Vertical Offset (px)", 0, -2000, 2000),
     A("floorTilt", "Floor Tilt", 0),
     F("perspectiveAmount", "Perspective (%)", 0, -200, 200),
     F("bendAmount", "Bend Amount (%)", 0, -200, 200),
     F("shadowBlur", "Shadow Blur (px)", 0, 0, 200),
     F("shadowOpacity", "Shadow Opacity (%)", 100, 0, 100),
     F("gradientAmount", "Height Gradient (%)", 0, -100, 100),
     F("fadeTop", "Fade Top (%)", 0, 0, 100),
     F("fadeBottom", "Fade Bottom (%)", 0, 0, 100),
     F("reflectionAmount", "Floor Reflection (%)", 0, 0, 100),
     F("reflectionFade", "Reflection Fade (px)", 160, 1, 2000),
     F("waveAmount", "Wave (px)", 0, 0, 300),
     F("waveSpeed", "Wave Speed (Hz)", 0.5, 0, 10),
     F("animateAmount", "Sway (deg)", 0, 0, 90),
     F("animateSpeed", "Sway Speed (Hz)", 0.5, 0, 10),
     ] + EXT(),
    [preset("Default"),
     preset("Cast Shadow", slant=62, height=38, setColor=True,
            shadowBlur=14, shadowOpacity=55, fadeTop=45),
     preset("Long Shadow", slant=88, height=22, setColor=True,
            matteColor="#14181F", shadowBlur=26, shadowOpacity=45,
            gradientAmount=60),
     preset("Lean Back", slant=-48, height=92),
     preset("Stretch Shear", slant=55, stretching=True, height=100),
     preset("Lying Flat", slant=96, height=100),
     preset("Flipped Over", slant=145, height=100),
     preset("Floor Reflection", slant=12, reflectionAmount=55,
            reflectionFade=220, floorPoint=[0.5, 0.82]),
     preset("Perspective Floor", slant=30, perspectiveAmount=70,
            height=64),
     preset("Bent Tower", slant=28, bendAmount=65),
     preset("Swaying Sign", animateAmount=9, animateSpeed=0.6,
            slant=18),
     preset("Wave Wall", waveAmount=34, waveSpeed=1.1, slant=22),
     preset("Color Matte", setColor=True, matteColor="#1D4ED8",
            slant=45, height=70, shadowOpacity=80),
     preset("Extreme Slant", slant=210, height=120,
            chromaticAberration=5)],
    [(1.0, CCB + r"""
vec2 sl_map(vec2 q_q, float q_fy, float q_s, float q_hs,
            out float q_ok, out float q_upSrc) {
    float q_up = q_fy - q_q.y;
    vec2 q_src;
    q_ok = 1.0;
    if (stretching > 0.5) {
        float q_h = abs(q_hs) < 1e-3 ? 1e-3 * sign(q_hs + 1e-9) : q_hs;
        float q_ys = q_up / q_h;
        q_src = vec2(q_q.x - q_s * q_up, q_fy - q_ys);
        q_upSrc = q_ys;
    } else {
        float q_th = q_s * 1.5707963;
        float q_k = cos(q_th) * q_hs;
        float q_kk = abs(q_k) < 1e-3 ? 1e-3 * sign(q_k + 1e-9) : q_k;
        float q_ys = q_up / q_kk;
        q_src = vec2(q_q.x - q_ys * q_hs * sin(q_th), q_fy - q_ys);
        q_ok = clamp((abs(q_k) - 0.002) * 400.0, 0.0, 1.0);
        q_upSrc = q_ys;
    }
    return q_src;
}
vec4 aurea_main(vec2 uv) {
    vec2 q_q0 = ccb_lp(uv);
    vec2 q_floor = ccb_lp(floorPoint);
    vec2 q_q = fx_rot(q_q0 - q_floor, -floorTilt) + q_floor;
    float q_fy = q_floor.y + verticalOffset;
    float q_sway = sin(aurea.time.x * animateSpeed * 6.2831853
                       + seed * 0.19) * animateAmount;
    float q_s = (slant + q_sway) * 0.01;
    float q_hs = height * 0.01;
    float q_ok;
    float q_upSrc;
    vec2 q_src = sl_map(q_q, q_fy, q_s, q_hs, q_ok, q_upSrc);
    float q_hNorm = clamp(q_upSrc / max(aurea.layer.y, 1.0), -1.0, 2.0);
    q_src.x -= bendAmount * 0.01 * q_hNorm * q_hNorm * aurea.layer.x * 0.3;
    q_src.x = q_floor.x + (q_src.x - q_floor.x)
            / max(horizontalScale * 0.01, 0.02)
            / (1.0 + perspectiveAmount * 0.01 * q_hNorm);
    q_src.x += sin(q_hNorm * 9.0
                   - aurea.time.x * waveSpeed * 6.2831853)
             * waveAmount * clamp(q_hNorm, 0.0, 1.0);
    vec4 q_c = ccb_sample(q_src, q_q0) * q_ok;
    if (setColor > 0.5) {
        q_c = vec4(matteColor.rgb * q_c.a, q_c.a)
            * (shadowOpacity * 0.01);
        if (shadowBlur > 0.5) {
            vec4 q_blur = fx_blur_src(
                aurea_uv_from_layer(q_src / aurea.layer.xy),
                shadowBlur, ob_taps(quality));
            q_c = vec4(matteColor.rgb * q_blur.a, q_blur.a)
                * (shadowOpacity * 0.01) * q_ok;
        }
    }
    q_c.rgb *= 1.0 + gradientAmount * 0.01 * (q_hNorm - 0.5);
    float q_fade = 1.0;
    if (fadeTop > 0.5)
        q_fade *= 1.0 - fadeTop * 0.01 * smoothstep(0.55, 1.0, q_hNorm);
    if (fadeBottom > 0.5)
        q_fade *= 1.0 - fadeBottom * 0.01
                * smoothstep(0.45, 0.0, q_hNorm);
    q_c *= clamp(q_fade, 0.0, 1.0);
    if (reflectionAmount > 0.5 && q_q.y > q_fy) {
        vec2 q_rq = vec2(q_q.x, 2.0 * q_fy - q_q.y);
        float q_rok;
        float q_rup;
        vec2 q_rsrc = sl_map(q_rq, q_fy, q_s, q_hs, q_rok, q_rup);
        vec4 q_ref = ccb_sample(q_rsrc, q_q0) * q_rok;
        if (setColor > 0.5) q_ref = vec4(matteColor.rgb * q_ref.a, q_ref.a);
        float q_rf = reflectionAmount * 0.01
                   * exp(-(q_q.y - q_fy) / max(reflectionFade, 1.0));
        q_c = q_c + q_ref * q_rf * (1.0 - q_c.a);
    }
    return ccb_final(q_c, uv, q_src, q_q0);
}
""")],
    900))

# ------------------------------------------------------------------ Smear
# Original: From [0.35,0.5], To [0.65,0.5], Reach 50, Radius 50.
PLUGINS.append(plug(
    "smear", "CC Smear", "CC Distort",
    "Drags pixels from one point toward another like wet paint, "
    "stretching the image smoothly without tearing.",
    [P("fromPoint", "From", [0.35, 0.5]),
     P("toPoint", "To", [0.65, 0.5]),
     F("reach", "Reach", 50, -100, 100),
     F("radius", "Radius", 50, 0, 4000),
     E("brushShape", "Brush Shape",
       ["Round", "Ellipse", "Directional"], 0),
     F("brushAspect", "Brush Aspect (%)", 100, 5, 800),
     A("brushAngle", "Brush Angle", 0),
     E("falloffCurve", "Falloff Curve",
       ["Gaussian", "Smoothstep", "Linear", "Inverse Square"], 0),
     F("hardness", "Hardness (%)", 50, 0, 100),
     I("strokeCount", "Stroke Count", 1, 1, 9),
     F("strokeSpacing", "Stroke Spacing (px)", 26, 0, 500),
     F("dragCurve", "Drag Curve (%)", 0, -200, 200),
     F("pressure", "Pressure (%)", 100, 0, 400),
     F("edgePinning", "Edge Pinning (%)", 0, 0, 100),
     F("streakAmount", "Streak Blur (%)", 0, 0, 100),
     F("streakLength", "Streak Length (px)", 40, 0, 600),
     F("turbulence", "Turbulence (px)", 0, 0, 300),
     F("turbulenceScale", "Turbulence Scale (%)", 100, 5, 800),
     F("flowPulse", "Flow Pulse (%)", 0, 0, 200),
     F("flowSpeed", "Flow Speed (Hz)", 0.5, 0, 10),
     I("solverSteps", "Solver Steps", 24, 4, 48),
     ] + EXT(),
    [preset("Default"),
     preset("Wet Paint Drag", reach=92, radius=120, streakAmount=55,
            streakLength=90),
     preset("Gentle Nudge", reach=22, radius=70, falloffCurve=1),
     preset("Reverse Smear", reach=-70, radius=90),
     preset("Wide Brush", radius=260, reach=65, brushShape=1,
            brushAspect=240),
     preset("Hard Edge", hardness=92, falloffCurve=2, reach=75,
            radius=85),
     preset("Triple Stroke", strokeCount=3, strokeSpacing=44, reach=70,
            radius=64),
     preset("Curved Drag", dragCurve=90, reach=80, radius=110),
     preset("Turbulent Smear", turbulence=55, turbulenceScale=170,
            reach=68, radius=130),
     preset("Pulsing Flow", flowPulse=75, flowSpeed=0.9, reach=60),
     preset("Vertical Smear", fromPoint=[0.5, 0.3], toPoint=[0.5, 0.72],
            reach=72, radius=95),
     preset("Diagonal Wipe", fromPoint=[0.24, 0.26],
            toPoint=[0.76, 0.74], reach=85, radius=150,
            streakAmount=40),
     preset("Pinned Edges", edgePinning=85, reach=95, radius=180),
     preset("Extreme Stretch", reach=100, radius=320, pressure=220,
            chromaticAberration=6)],
    [(1.0, CCB + r"""
float sm_weight(vec2 q_x, vec2 q_c, float q_R, vec2 q_dragDir) {
    vec2 q_d = q_x - q_c;
    if (brushShape > 0.5) {
        float q_ang = brushShape > 1.5
            ? atan(q_dragDir.x, -q_dragDir.y) : brushAngle;
        q_d = fx_rot(q_d, -q_ang);
        q_d.y /= max(brushAspect * 0.01, 0.02);
    }
    float q_r2 = dot(q_d, q_d) / max(q_R * q_R, 1.0);
    int q_m = int(floor(falloffCurve + 0.5));
    float q_hard = mix(0.35, 2.6, hardness * 0.01);
    if (q_m == 1) {
        float q_t = clamp(1.0 - sqrt(q_r2), 0.0, 1.0);
        return pow(q_t * q_t * (3.0 - 2.0 * q_t), q_hard);
    }
    if (q_m == 2) return pow(clamp(1.0 - sqrt(q_r2), 0.0, 1.0), q_hard);
    if (q_m == 3) return 1.0 / (1.0 + q_r2 * q_hard * 2.0);
    return exp(-q_r2 * q_hard);
}
vec2 sm_velocity(vec2 q_x, vec2 q_f, vec2 q_drag, float q_R, float q_t) {
    vec2 q_perp = vec2(-q_drag.y, q_drag.x);
    vec2 q_center = q_f + q_drag * q_t
                  + q_perp * dragCurve * 0.01 * sin(q_t * 3.14159265);
    vec2 q_dir = length(q_drag) > 1e-4 ? normalize(q_drag) : vec2(1.0, 0.0);
    vec2 q_v = q_drag * sm_weight(q_x, q_center, q_R, q_dir);
    if (turbulence > 0.5) {
        vec2 q_tp = q_x / max(min(aurea.layer.x, aurea.layer.y), 1.0)
                  * 4.0 * turbulenceScale * 0.01
                  + vec2(seed * 0.271, seed * 0.117);
        q_v += vec2(fx_fbm(q_tp, 4) - 0.5,
                    fx_fbm(q_tp + vec2(13.7, 5.9), 4) - 0.5)
             * 2.0 * turbulence * sm_weight(q_x, q_center, q_R * 1.6, q_dir);
    }
    return q_v;
}
vec4 aurea_main(vec2 uv) {
    vec2 q_p = ccb_lp(uv);
    vec2 q_f = ccb_lp(fromPoint);
    vec2 q_to = ccb_lp(toPoint);
    float q_pulse = 1.0 + flowPulse * 0.01
        * sin(aurea.time.x * flowSpeed * 6.2831853 + seed * 0.67);
    vec2 q_drag = (q_to - q_f) * reach * 0.01 * pressure * 0.01 * q_pulse;
    float q_R = max(radius, 1.0);
    vec2 q_perp = length(q_drag) > 1e-4
        ? normalize(vec2(-q_drag.y, q_drag.x)) : vec2(0.0, 1.0);
    vec2 q_x = q_p;
    int q_steps = int(clamp(float(solverSteps), 4.0, 48.0));
    float q_dt = 1.0 / float(q_steps);
    for (int q_i = 0; q_i < 48; ++q_i) {
        if (q_i >= q_steps) break;
        float q_t = 1.0 - float(q_i) * q_dt;
        vec2 q_v = vec2(0.0);
        for (int q_s = 0; q_s < 9; ++q_s) {
            if (q_s >= strokeCount) break;
            float q_off = (float(q_s) - float(strokeCount - 1) * 0.5)
                        * strokeSpacing;
            q_v += sm_velocity(q_x, q_f + q_perp * q_off, q_drag, q_R, q_t);
        }
        q_v /= float(strokeCount);
        vec2 q_xm = q_x - 0.5 * q_dt * q_v;
        vec2 q_v2 = vec2(0.0);
        for (int q_s = 0; q_s < 9; ++q_s) {
            if (q_s >= strokeCount) break;
            float q_off = (float(q_s) - float(strokeCount - 1) * 0.5)
                        * strokeSpacing;
            q_v2 += sm_velocity(q_xm, q_f + q_perp * q_off, q_drag, q_R,
                                q_t - 0.5 * q_dt);
        }
        q_x -= q_dt * q_v2 / float(strokeCount);
    }
    if (edgePinning > 0.5) {
        vec2 q_edgeD = min(q_p, aurea.layer.xy - q_p);
        float q_pin = smoothstep(0.0, max(min(aurea.layer.x,
                                              aurea.layer.y) * 0.25, 1.0),
                                 min(q_edgeD.x, q_edgeD.y));
        q_x = mix(q_p, q_x, mix(1.0, q_pin, edgePinning * 0.01));
    }
    vec4 q_c = ccb_sample(q_x, q_p);
    if (streakAmount > 0.5 && streakLength > 0.5) {
        vec2 q_dir = length(q_drag) > 1e-4 ? normalize(q_drag)
                                           : vec2(1.0, 0.0);
        vec4 q_acc = q_c;
        float q_wsum = 1.0;
        for (int q_i = 1; q_i <= 6; ++q_i) {
            float q_f2 = float(q_i) / 6.0;
            float q_w = (1.0 - q_f2) * streakAmount * 0.01;
            q_acc += ccb_sample(q_x - q_dir * streakLength * q_f2, q_p)
                   * q_w;
            q_wsum += q_w;
        }
        q_c = q_acc / q_wsum;
    }
    return ccb_final(q_c, uv, q_x, q_p);
}
""")],
    700))

# ------------------------------------------------------------ Split / 2
# Original Split: Point A [0.25,0.5], Point B [0.75,0.5], Split 50.
# Original Split 2: same points, Split 1 / Split 2 (one per side) 50/50.
def _split_ext():
    return [
        E("openingProfile", "Opening Profile",
          ["Ellipse", "Rectangle", "Lens", "Triangle"], 0),
        F("profilePower", "Profile Power", 1, 0.1, 5),
        F("pushFalloff", "Push Falloff (%)", 100, 5, 600),
        E("pushCurve", "Push Curve",
          ["Exponential", "Smoothstep", "Linear", "Inverse"], 0),
        F("centerOffset", "Opening Offset (px)", 0, -2000, 2000),
        F("innerStretch", "Inner Stretch (%)", 0, -90, 300),
        F("tearRoughness", "Tear Roughness (px)", 0, 0, 300),
        F("tearScale", "Tear Scale (%)", 100, 5, 800),
        C("gapColor", "Gap Color", "#05070A"),
        F("gapOpacity", "Gap Opacity (%)", 0, 0, 100),
        F("edgeHighlight", "Edge Highlight (%)", 30, 0, 200),
        F("edgeShadow", "Edge Shadow (%)", 35, 0, 200),
        F("edgeWidth", "Edge Width (px)", 10, 0.5, 200),
        F("bevelAmount", "Bevel (%)", 25, 0, 200),
        F("fadeEnds", "Fade Ends (%)", 0, 0, 100),
        F("animateAmount", "Breathing (px)", 0, 0, 1000),
        F("animateSpeed", "Breathing Speed (Hz)", 0.5, 0, 10),
    ]


def _split_shader(side_expr):
    return CCB + r"""
float sp_profile(float q_t) {
    float q_u = clamp(2.0 * q_t - 1.0, -1.0, 1.0);
    int q_m = int(floor(openingProfile + 0.5));
    float q_e;
    if (q_m == 1) q_e = smoothstep(1.0, 0.82, abs(q_u));
    else if (q_m == 2) q_e = 1.0 - abs(q_u);
    else if (q_m == 3) q_e = pow(max(1.0 - abs(q_u), 0.0), 0.55);
    else q_e = sqrt(max(1.0 - q_u * q_u, 0.0));
    return pow(clamp(q_e, 0.0, 1.0), profilePower);
}
vec4 aurea_main(vec2 uv) {
    vec2 q_q = ccb_lp(uv);
    vec2 q_A = ccb_lp(pointA);
    vec2 q_B = ccb_lp(pointB);
    float q_L = max(length(q_B - q_A), 1.0);
    vec2 q_a = (q_B - q_A) / q_L;
    vec2 q_n = vec2(-q_a.y, q_a.x);
    float q_t = dot(q_q - q_A, q_a) / q_L;
    float q_v = dot(q_q - q_A, q_n);
    float q_tear = (fx_fbm(vec2(q_t * 7.0 * tearScale * 0.01
                                + seed * 0.37, seed * 0.11), 4) - 0.5)
                 * 2.0 * tearRoughness;
    float q_breathe = sin(aurea.time.x * animateSpeed * 6.2831853
                          + seed * 0.43) * animateAmount;
    float q_side = SIDE_EXPR;
    float q_h = 0.5 * max(q_side + q_breathe, 0.0)
              * sp_profile(q_t) + q_tear * sp_profile(q_t);
    q_h = max(q_h, 0.0);
    float q_av = abs(q_v - centerOffset);
    float q_vv = q_v - centerOffset;
    float q_W = q_L * 0.5 * max(pushFalloff * 0.01, 0.02);
    float q_over = max(q_av - q_h, 0.0);
    int q_cm = int(floor(pushCurve + 0.5));
    float q_push;
    if (q_cm == 1) {
        float q_u2 = clamp(q_over / q_W, 0.0, 1.0);
        q_push = q_h * (1.0 - q_u2 * q_u2 * (3.0 - 2.0 * q_u2));
    } else if (q_cm == 2) {
        q_push = q_h * clamp(1.0 - q_over / q_W, 0.0, 1.0);
    } else if (q_cm == 3) {
        q_push = q_h / (1.0 + q_over / q_W);
    } else {
        q_push = q_h * exp(-q_over / q_W);
    }
    float q_vs = sign(q_vv) * max(q_av - q_push, 0.0);
    q_vs *= 1.0 + innerStretch * 0.01
          * exp(-q_over / max(edgeWidth * 3.0, 1.0));
    vec2 q_src = q_A + q_a * (q_t * q_L) + q_n * (q_vs + centerOffset);
    vec4 q_c = ccb_sample(q_src, q_q);
    float q_gap = ccb_aa(q_h - q_av);
    q_c *= q_gap;
    if (fadeEnds > 0.5) {
        float q_endFade = smoothstep(0.0, 0.22, q_t)
                        * smoothstep(1.0, 0.78, q_t);
        q_c *= mix(1.0, q_endFade, fadeEnds * 0.01);
    }
    // bevel lighting on the torn edges
    float q_edgeD = q_av - q_h;
    float q_bev = exp(-max(q_edgeD, 0.0) / max(edgeWidth, 0.5));
    float q_lit = q_vv >= 0.0 ? edgeHighlight : -edgeShadow;
    q_c.rgb *= 1.0 + q_bev * q_lit * 0.01 * bevelAmount * 0.04;
    if (gapOpacity > 0.5) {
        vec4 q_gapCol = vec4(gapColor.rgb, 1.0) * (gapOpacity * 0.01);
        float q_inGap = (1.0 - q_gap) * sp_profile(q_t);
        q_c = q_c + q_gapCol * q_inGap * (1.0 - q_c.a);
    }
    return ccb_final(q_c, uv, q_src, q_q);
}
""".replace("SIDE_EXPR", side_expr)


PLUGINS.append(plug(
    "split", "CC Split", "CC Distort",
    "Splits the layer open along the line between two points, pushing "
    "the pixels beside the opening aside like parting curtains.",
    [P("pointA", "Point A", [0.25, 0.5]),
     P("pointB", "Point B", [0.75, 0.5]),
     F("split", "Split", 50, 0, 1000),
     F("asymmetry", "Asymmetry (%)", 0, -100, 100),
     ] + _split_ext() + EXT(),
    [preset("Default"),
     preset("Curtain Open", split=190, openingProfile=1,
            pushFalloff=160),
     preset("Narrow Slit", split=16, edgeHighlight=70, bevelAmount=60),
     preset("Wide Chasm", split=340, gapOpacity=85,
            gapColor="#0B1020", edgeShadow=70),
     preset("Vertical Split", pointA=[0.5, 0.16], pointB=[0.5, 0.84],
            split=130),
     preset("Diagonal Tear", pointA=[0.18, 0.22], pointB=[0.82, 0.78],
            split=110, tearRoughness=22, tearScale=150),
     preset("Ragged Rip", split=95, tearRoughness=48, tearScale=230,
            edgeHighlight=55),
     preset("Lens Opening", openingProfile=2, split=170,
            innerStretch=60),
     preset("Triangle Wedge", openingProfile=3, split=210,
            profilePower=1.6),
     preset("Asymmetric Part", split=150, asymmetry=65),
     preset("Breathing Split", split=90, animateAmount=55,
            animateSpeed=0.7),
     preset("Glowing Gap", split=80, gapOpacity=90,
            gapColor="#123B6D", edgeHighlight=110, bevelAmount=80),
     preset("Soft Push", split=120, pushCurve=1, pushFalloff=260,
            sampleSoftness=2),
     preset("Hard Cut", split=140, pushCurve=2, pushFalloff=45,
            edgeWidth=3, chromaticAberration=4)],
    [(1.0, _split_shader(
        "split * (q_v >= 0.0 ? 1.0 + asymmetry * 0.01"
        " : 1.0 - asymmetry * 0.01)"))],
    800))

PLUGINS.append(plug(
    "split-2", "CC Split 2", "CC Distort",
    "Splits the layer along a line with an independent opening on each "
    "side, so one half can part further than the other.",
    [P("pointA", "Point A", [0.25, 0.5]),
     P("pointB", "Point B", [0.75, 0.5]),
     F("split1", "Split 1", 50, 0, 1000),
     F("split2", "Split 2", 50, 0, 1000),
     F("balance", "Balance (%)", 0, -100, 100),
     ] + _split_ext() + EXT(),
    [preset("Default"),
     preset("One Side Open", split1=230, split2=18, openingProfile=1),
     preset("Reverse Part", split1=24, split2=210, edgeShadow=65),
     preset("Both Wide", split1=260, split2=260, gapOpacity=80,
            gapColor="#0B1020"),
     preset("Vertical Uneven", pointA=[0.5, 0.16], pointB=[0.5, 0.84],
            split1=170, split2=55),
     preset("Diagonal Rip", pointA=[0.18, 0.24], pointB=[0.82, 0.76],
            split1=150, split2=70, tearRoughness=30),
     preset("Balanced Shift", split1=120, split2=120, balance=70),
     preset("Lens Duo", openingProfile=2, split1=190, split2=90,
            innerStretch=55),
     preset("Triangle Duo", openingProfile=3, split1=240, split2=40,
            profilePower=1.5),
     preset("Ragged Duo", split1=130, split2=85, tearRoughness=52,
            tearScale=210),
     preset("Breathing Duo", split1=100, split2=60, animateAmount=48,
            animateSpeed=0.8),
     preset("Glowing Duo", split1=95, split2=45, gapOpacity=90,
            gapColor="#3D1163", edgeHighlight=105),
     preset("Soft Duo", split1=140, split2=80, pushCurve=1,
            pushFalloff=240),
     preset("Hard Duo", split1=180, split2=30, pushCurve=2,
            pushFalloff=50, chromaticAberration=4)],
    [(1.0, _split_shader(
        "(q_v >= 0.0 ? split1 : split2)"
        " * (1.0 + balance * 0.01 * (q_v >= 0.0 ? 1.0 : -1.0))"))],
    800))
