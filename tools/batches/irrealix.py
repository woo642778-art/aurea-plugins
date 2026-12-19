#!/usr/bin/env python3
"""Generator: Irrealix batch (10 effects) for AUREA.

Independent, from-scratch shader counterparts. Run from repo root:
    python3 tools/batches/irrealix.py
Writes plugins/<slug>/{plugin.json,passN.frag}; shared.glsl is prepended
to every pass.
"""
import json
import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SHARED = open(os.path.join(ROOT, "tools", "shared.glsl")).read().rstrip() + "\n\n"
BLEND = ["Normal", "Add", "Multiply", "Screen", "Overlay", "Soft Light",
         "Hard Light", "Darken", "Lighten", "Difference", "Exclusion", "Subtract"]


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


def Pt(i, label, d):
    return {"id": i, "type": "point", "label": label, "default": d}


def A(i, label, d=0):
    return {"id": i, "type": "angle", "label": label, "default": d, "min": -360, "max": 360}


def preset(name, **kw):
    return {"id": name.lower().replace(" ", "-").replace("'", ""),
            "name": name, "set": kw}


PLUGINS = []


def add(slug, name, category, summary, params, presets, shaders, margin):
    params = params + COMMON_PARAMS
    assert 40 <= len(params) <= 65, (slug, len(params))
    assert len({q["id"] for q in params}) == len(params), (slug, "duplicate param id")
    assert len(presets) >= 11, (slug, len(presets))
    assert len(shaders) == 1, (slug, "base shader only; glow+finish passes are appended")
    en = (f"{summary} Independent counterpart of the Irrealix tool \"{name}\" "
          f"for AUREA, written from scratch. Not affiliated with or endorsed by Irrealix.")
    pt = (f"{summary} Equivalente independente da ferramenta \"{name}\" da "
          f"Irrealix para o AUREA, escrito do zero. Sem vinculo com a Irrealix.")
    assert len(en) <= 512 and len(pt) <= 512, (slug, len(en), len(pt))
    # Pass 1: the effect itself. Pass 2 (0.25 scale): glow extraction.
    # Pass 3: glow composite + colour grade + grain + vignette + final blend.
    shaders = shaders + [GLOW_EXTRACT, FINISH_COMPOSITE]
    passes = [{"shader": "pass1.frag", "target": "fxa"},
              {"shader": "pass2.frag", "target": "fxb",
               "scale": 0.25, "inputs": {"fxa": "fxa"}},
              {"shader": "pass3.frag", "inputs": {"fxa": "fxa", "fxb": "fxb"}}]
    PLUGINS.append({
        "slug": slug, "shaders": shaders,
        "manifest": {
            "aureaPlugin": 3.1,
            "id": f"community.irrealix.{slug}",
            "version": "1.0.0",
            "author": "aurea-plugins (independent implementation)",
            "name": {"en": name, "pt-BR": name},
            "description": {"en": en, "pt-BR": pt},
            "category": category,
            "kind": "shader",
            "params": params,
            "presets": [preset("Default")] + presets,
            "passes": passes,
            "margin": margin,
        },
    })


# ---------------------------------------------------------------- common sections
# Every effect gets the same pro finishing sections, all wired into the
# glow (pass 2) and finish (pass 3) shaders below: glow, colour grade,
# grain, vignette and the final blend with the original layer.
COMMON_PARAMS = [
    # Glow / bloom
    F("glowAmount", "Glow Amount (%)", 32, 0, 300),
    F("glowRadius", "Glow Radius (px)", 30, 0, 240),
    F("glowThreshold", "Glow Threshold (%)", 52, 0, 100),
    F("glowSoftness", "Glow Threshold Softness (%)", 28, 0, 100),
    C("glowTint", "Glow Tint", "#FFD9A0"),
    F("glowSaturation", "Glow Saturation (%)", 105, 0, 300),
    E("glowBlendMode", "Glow Blend Mode", ["Add", "Screen", "Soft Light", "Lighten"], 0),
    I("glowQuality", "Glow Quality", 24, 4, 48),
    # Colour grade
    F("gradeBrightness", "Grade Brightness (%)", 100, 0, 300),
    F("gradeContrast", "Grade Contrast (%)", 100, 0, 300),
    F("gradeSaturation", "Grade Saturation (%)", 100, 0, 300),
    A("gradeHueShift", "Grade Hue Shift", 0),
    F("gradeGamma", "Grade Gamma", 1.0, 0.2, 3),
    F("gradeTemperature", "Grade Temperature", 0, -100, 100),
    F("gradeTint", "Grade Tint (G-M)", 0, -100, 100),
    F("gradeShadows", "Grade Shadows", 0, -100, 100),
    F("gradeHighlights", "Grade Highlights", 0, -100, 100),
    F("gradeVibrance", "Grade Vibrance", 0, -100, 100),
    # Grain / texture
    F("grainAmount", "Grain Amount (%)", 7, 0, 100),
    F("grainSize", "Grain Size (px)", 1.6, 0.5, 12),
    F("grainColorAmount", "Grain Colour (%)", 25, 0, 100),
    B("grainAnimated", "Animated Grain", True),
    F("grainSoftness", "Grain Softness (%)", 35, 0, 100),
    # Vignette
    F("vignetteAmount", "Vignette Amount (%)", 16, 0, 100),
    F("vignetteSize", "Vignette Size (%)", 62, 0, 100),
    F("vignetteSoftness", "Vignette Softness (%)", 58, 0, 100),
    C("vignetteColor", "Vignette Colour", "#000000"),
    # Final blend
    E("finalBlendMode", "Final Blend Mode", BLEND, 0),
    F("amount", "Amount (%)", 100, 0, 100),
    F("blendOriginal", "Blend With Original (%)", 0, 0, 100),
    F("finalOpacity", "Final Opacity (%)", 100, 0, 100),
]

# Pass 2 (0.25 scale): blurred, thresholded, tinted highlights.
GLOW_EXTRACT = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_blur = fx_blur_tex(fxa, uv, glowRadius, int(glowQuality + 0.5));
    vec4 q_bright = fx_bright(q_blur, glowThreshold * 0.01,
                              0.02 + glowSoftness * 0.006);
    vec3 q_g = q_bright.rgb;
    q_g = mix(vec3(fx_luma(q_g)), q_g, glowSaturation * 0.01);
    q_g *= fx_lin(glowTint.rgb) * 2.2 * (glowAmount * 0.01);
    return vec4(max(q_g, vec3(0.0)), clamp(fx_luma(q_g), 0.0, 1.0));
}
"""

# Pass 3: glow composite, colour grade, blend with original, grain, vignette.
FINISH_COMPOSITE = r"""
vec3 fin_grade(vec3 q_rgb) {
    q_rgb = pow(max(q_rgb, vec3(0.0)), vec3(1.0 / max(gradeGamma, 0.05)));
    q_rgb = (q_rgb - 0.18) * gradeContrast * 0.01 + 0.18;
    q_rgb *= gradeBrightness * 0.01;
    q_rgb *= vec3(1.0 + gradeTemperature * 0.0028, 1.0 - gradeTint * 0.0022,
                  1.0 - gradeTemperature * 0.0028);
    float q_l = fx_luma(q_rgb);
    float q_sh = (1.0 - clamp(q_l, 0.0, 1.0));
    q_rgb += gradeShadows * 0.0016 * q_sh * q_sh;
    q_rgb += gradeHighlights * 0.0016 * clamp(q_l, 0.0, 1.0) * clamp(q_l, 0.0, 1.0);
    vec3 q_hsv = fx_rgb2hsv(max(q_rgb, vec3(0.0)));
    q_hsv.x = fract(q_hsv.x + gradeHueShift / 6.2831853);
    q_hsv.y = clamp(q_hsv.y * gradeSaturation * 0.01
                    + gradeVibrance * 0.01 * (1.0 - q_hsv.y) * q_hsv.y, 0.0, 1.0);
    return fx_hsv2rgb(q_hsv);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_base = textureLod(fxa, uv, 0.0);
    vec4 q_glow = textureLod(fxb, uv, 0.0);
    vec4 q_st = fx_straight(q_base);
    int q_gm = int(floor(glowBlendMode + 0.5));
    vec3 q_rgb = q_st.rgb;
    if (q_gm == 1) q_rgb = q_rgb + q_glow.rgb - q_rgb * q_glow.rgb;
    else if (q_gm == 2) q_rgb = fx_blend(q_rgb, clamp(q_rgb + q_glow.rgb, 0.0, 1.5), 5.0);
    else if (q_gm == 3) q_rgb = max(q_rgb, q_glow.rgb);
    else q_rgb = q_rgb + q_glow.rgb;
    float q_a = clamp(q_base.a + q_glow.a * (1.0 - q_base.a), 0.0, 1.0);
    q_rgb = fin_grade(max(q_rgb, vec3(0.0)));
    vec4 q_effect = fx_out(vec4(q_rgb, q_a));
    vec4 q_src = fx_src(uv);
    vec4 q_comp = fx_composite(q_effect, q_src, finalBlendMode);
    float q_mix = clamp(amount * 0.01 * (1.0 - blendOriginal * 0.01), 0.0, 1.0);
    vec4 q_res = mix(q_src, q_comp, q_mix);
    // Grain (mono/colour, animated or frozen, soft or harsh).
    if (grainAmount > 0.01) {
        vec2 q_gp = floor(fx_px(uv) / max(grainSize, 0.25));
        float q_frame = grainAnimated > 0.5 ? floor(aurea.time.y) : 0.0;
        vec3 q_hash = vec3(fx_hash(q_gp + seed * 1.31 + q_frame * 17.17),
                           fx_hash(q_gp + 43.7 + seed + q_frame * 29.31),
                           fx_hash(q_gp + 91.3 + seed * 0.71 + q_frame * 41.77));
        vec3 q_soft = vec3(fx_noise(q_gp * 0.85 + q_frame * 3.1),
                           fx_noise(q_gp * 0.85 + 27.9 + q_frame * 3.1),
                           fx_noise(q_gp * 0.85 + 63.4 + q_frame * 3.1));
        vec3 q_grain = mix(q_hash, q_soft, grainSoftness * 0.01) - 0.5;
        q_grain = mix(vec3(q_grain.x), q_grain, grainColorAmount * 0.01);
        vec4 q_rst = fx_straight(q_res);
        q_rst.rgb = max(q_rst.rgb + q_grain * grainAmount * 0.0035, vec3(0.0));
        q_res = fx_out(q_rst);
    }
    // Vignette.
    if (vignetteAmount > 0.01) {
        vec2 q_luv = aurea_layer_uv(uv);
        float q_d = length((q_luv - 0.5) * vec2(1.0, 1.15)) * 1.7;
        float q_v = smoothstep(vignetteSize * 0.011,
                               vignetteSize * 0.011 + 0.15 + vignetteSoftness * 0.008,
                               q_d) * vignetteAmount * 0.01;
        vec4 q_rst = fx_straight(q_res);
        q_rst.rgb = mix(q_rst.rgb, fx_lin(vignetteColor.rgb), clamp(q_v, 0.0, 1.0));
        q_res = fx_out(q_rst);
    }
    return q_res * clamp(finalOpacity * 0.01, 0.0, 1.0);
}
"""

# ---------------------------------------------------------------- DustTransition
add(
    "dust-transition", "DustTransition", "Irrealix Transition",
    "Dissolves the layer into drifting dust particles along a direction, "
    "with turbulence, a glowing dissolve edge and per-particle fade.",
    [F("progress", "Transition Progress (%)", 45, 0, 100),
     A("direction", "Direction", 90),
     F("spread", "Dissolve Spread (%)", 55, 0, 100),
     F("particleSize", "Particle Size (px)", 7, 1, 60),
     F("particleDensity", "Particle Density (%)", 80, 0, 100),
     F("driftDistance", "Drift Distance (px)", 140, 0, 800),
     F("driftSpread", "Drift Spread (%)", 45, 0, 100),
     F("turbulence", "Turbulence (px)", 55, 0, 400),
     F("turbulenceScale", "Turbulence Scale (px)", 160, 10, 1000),
     F("noiseScale", "Dissolve Noise Scale (px)", 90, 5, 800),
     F("softness", "Edge Softness (%)", 18, 0, 100),
     F("edgeWidth", "Edge Width (%)", 10, 0, 60),
     C("edgeColor", "Edge Colour", "#FFB35C"),
     F("edgeIntensity", "Edge Intensity (%)", 70, 0, 300),
     F("particleStretch", "Particle Stretch (%)", 35, 0, 200),
     F("particleFade", "Particle Fade (%)", 70, 0, 100),
     B("colorizeParticles", "Colourise Particles"),
     C("particleColor", "Particle Colour", "#E8D9BE"),
     B("invert", "Invert Transition"),
     E("dissolveMode", "Dissolve Mode",
       ["Directional", "Noise", "Radial", "Luminance"], 0),
     F("gravity", "Particle Gravity (px)", 25, -400, 600),
     F("particleSpin", "Particle Spin (%)", 30, 0, 200),
     F("sizeVariation", "Size Variation (%)", 45, 0, 100),
     F("opacityVariation", "Opacity Variation (%)", 35, 0, 100),
     F("particleBlur", "Particle Blur (%)", 25, 0, 100),
     F("twinkleAmount", "Particle Twinkle (%)", 15, 0, 100),
     F("parallaxAmount", "Depth Parallax (%)", 40, 0, 100),
     I("seed", "Random Seed", 7, 0, 100000)],
    [preset("Gentle Ash", progress=35, particleSize=4, driftDistance=80,
            turbulence=30, edgeIntensity=35, glowAmount=15),
     preset("Sandstorm Out", progress=60, particleSize=9, driftDistance=320,
            turbulence=120, driftSpread=70, particleStretch=90),
     preset("Ember Edge", progress=50, edgeColor="#FF6A00", edgeIntensity=180,
            edgeWidth=16, colorizeParticles=True, particleColor="#FF9A3C",
            glowAmount=90, glowTint="#FF8A3C"),
     preset("Fine Powder", progress=45, particleSize=2.5, particleDensity=100,
            noiseScale=40, softness=30),
     preset("Chunky Debris", progress=40, particleSize=22, particleDensity=55,
            driftDistance=90, turbulence=25),
     preset("Reverse In", progress=55, invert=True, direction=-90),
     preset("Almost Gone", progress=88, particleFade=85, driftDistance=260),
     preset("Radial Burn Away", dissolveMode=2, progress=48, edgeColor="#FF7A2E",
            edgeIntensity=160, gravity=-60, glowAmount=85),
     preset("Luma Dissolve", dissolveMode=3, progress=45, particleSize=5,
            softness=35, edgeIntensity=90),
     preset("Falling Ash", gravity=230, direction=90, driftDistance=60,
            particleSize=4, colorizeParticles=True, particleColor="#CFC8BC",
            turbulence=35, gradeSaturation=55),
     preset("Spinning Embers", particleSpin=170, particleStretch=120,
            colorizeParticles=True, particleColor="#FFA03C", twinkleAmount=80,
            glowAmount=110, glowTint="#FF8A3C", grainAmount=14),
     preset("Deep Parallax Dust", parallaxAmount=100, sizeVariation=90,
            opacityVariation=75, particleBlur=55, driftDistance=240),
     preset("Frozen Mid-Dissolve", progress=50, particleBlur=10,
            edgeWidth=22, edgeIntensity=130, vignetteAmount=38)],
    [r"""
float dt_field(vec2 q_px, vec2 q_dir) {
    vec2 q_l = max(aurea.layer.xy, vec2(1.0));
    float q_proj = dot(q_px / q_l, q_dir) * 0.5 + 0.5;
    float q_n = fx_fbm(q_px / max(noiseScale, 1.0) + seed * 0.37, 4);
    int q_mode = int(floor(dissolveMode + 0.5));
    if (q_mode == 1) return q_n;
    if (q_mode == 2) return clamp(length(q_px - q_l * 0.5) / max(length(q_l) * 0.5, 1.0)
                                  * 0.75 + q_n * 0.45, 0.0, 1.2);
    if (q_mode == 3) return clamp(fx_luma(fx_straight(fx_src(fx_uv(q_px))).rgb)
                                  * 0.85 + q_n * 0.35, 0.0, 1.2);
    return mix(q_proj, q_n, spread * 0.01);
}
vec4 aurea_main(vec2 uv) {
    vec2 q_px = fx_px(uv);
    vec2 q_dir = fx_dir(direction);
    float q_p = progress * 0.01;
    if (invert > 0.5) q_p = 1.0 - q_p;
    float q_f = dt_field(q_px, q_dir);
    float q_soft = 0.02 + softness * 0.003;
    float q_keep = smoothstep(q_p - q_soft, q_p + q_soft, q_f);
    vec4 q_src = fx_src(uv);
    vec4 q_base = q_src * q_keep;
    float q_edge = (1.0 - abs(q_f - q_p) / max(edgeWidth * 0.01 + q_soft, 0.001));
    q_edge = clamp(q_edge, 0.0, 1.0) * q_src.a;
    q_base.rgb += fx_lin(edgeColor.rgb) * q_edge * edgeIntensity * 0.01 * q_keep;
    // Dust: gather particles from the 3x3 neighbouring emitter cells.
    float q_cell = max(particleSize * 2.2, 2.0);
    vec2 q_cid = floor(q_px / q_cell);
    vec4 q_dust = vec4(0.0);
    for (int q_y = -1; q_y <= 1; ++q_y) {
        for (int q_x = -1; q_x <= 1; ++q_x) {
            vec2 q_id = q_cid + vec2(float(q_x), float(q_y));
            vec2 q_h = fx_hash2(q_id + seed * 1.71);
            if (q_h.x * 100.0 > particleDensity) continue;
            vec2 q_home = (q_id + 0.15 + 0.7 * q_h) * q_cell;
            float q_cf = dt_field(q_home, q_dir);
            float q_age = clamp((q_p - q_cf) / 0.35, 0.0, 1.0);
            if (q_age <= 0.0) continue;
            vec2 q_turb = vec2(fx_noise(q_home / max(turbulenceScale, 1.0) + seed),
                               fx_noise(q_home / max(turbulenceScale, 1.0) + 31.7 + seed)) - 0.5;
            vec2 q_side = vec2(-q_dir.y, q_dir.x);
            float q_depth = 1.0 + (q_h.y - 0.5) * parallaxAmount * 0.012;
            vec2 q_pos = q_home + q_dir * driftDistance * q_age * (0.5 + q_h.y) * q_depth
                       + q_side * driftSpread * 0.01 * driftDistance * (q_h.x - 0.5) * q_age
                       + q_turb * turbulence * 2.0 * q_age
                       + vec2(0.0, gravity * q_age * q_age * (0.4 + q_h.y));
            vec2 q_d = fx_rot(q_px - q_pos,
                              particleSpin * 0.01 * q_age * (q_h.x - 0.5) * 6.2831);
            float q_along = dot(q_d, q_dir) / (1.0 + particleStretch * 0.01 * q_age);
            float q_r = length(vec2(q_along, dot(q_d, q_side)));
            float q_rad = particleSize * (0.35 + 0.65 * q_h.y) * (1.0 - 0.4 * q_age)
                        * (1.0 + (q_h.x - 0.5) * sizeVariation * 0.014) * q_depth;
            float q_disc = smoothstep(q_rad * (1.0 + particleBlur * 0.012),
                                      q_rad * 0.35 * (1.0 - particleBlur * 0.006), q_r);
            if (q_disc <= 0.001) continue;
            vec4 q_col = fx_src(fx_uv(q_home));
            if (colorizeParticles > 0.5)
                q_col = vec4(fx_lin(particleColor.rgb) * q_col.a, q_col.a);
            float q_fade = (1.0 - q_age * particleFade * 0.01) * q_disc
                * (1.0 - q_h.y * opacityVariation * 0.007)
                * (1.0 - twinkleAmount * 0.006
                   * (0.5 + 0.5 * sin(aurea.time.x * 6.0 + q_h.x * 40.0)));
            q_dust += q_col * q_fade * (1.0 - q_dust.a);
        }
    }
    vec4 q_res = q_dust + q_base * (1.0 - q_dust.a);
    return q_res;
}
"""],
    margin=288)

# ---------------------------------------------------------------- FreeGradient
_fg_pts = [Pt("point1", "Point 1", [0.18, 0.22]), Pt("point2", "Point 2", [0.82, 0.18]),
           Pt("point3", "Point 3", [0.78, 0.82]), Pt("point4", "Point 4", [0.20, 0.80]),
           Pt("point5", "Point 5", [0.50, 0.48]), Pt("point6", "Point 6", [0.50, 0.05])]
_fg_cols = [C("color1", "Colour 1", "#FF5E7A"), C("color2", "Colour 2", "#FFB35C"),
            C("color3", "Colour 3", "#3C6BFF"), C("color4", "Colour 4", "#7A3CFF"),
            C("color5", "Colour 5", "#FFE9F2"), C("color6", "Colour 6", "#2CE0C8")]
add(
    "free-gradient", "FreeGradient", "Irrealix Generate",
    "Freeform multi-point gradient generator: up to six draggable colour "
    "points blended by inverse distance, with warp, dither and layer blending.",
    [I("pointCount", "Point Count", 5, 2, 6),
     F("falloff", "Falloff Power", 2.2, 0.3, 8),
     F("softness", "Blend Softness (%)", 55, 0, 100),
     F("warpAmount", "Warp Amount (px)", 35, 0, 400),
     F("warpScale", "Warp Scale (px)", 320, 20, 2000),
     F("dither", "Dither / Grain (%)", 12, 0, 100),
     E("blendMode", "Blend Mode", BLEND, 0),
     F("mixLayer", "Mix With Layer (%)", 100, 0, 100),
     B("useLayerAlpha", "Use Layer Alpha", True),
     F("opacity", "Opacity (%)", 100, 0, 100),
     E("gradientMode", "Gradient Mode",
       ["Inverse Distance", "Gaussian", "Voronoi Cells", "Linear Falloff"], 0),
     E("colorSpaceMode", "Colour Blend Space", ["Linear", "HSV", "sRGB"], 0),
     F("animateAmount", "Point Animation (px)", 0, 0, 300),
     F("animateSpeed", "Point Animation Speed", 20, 0, 200),
     A("gradientRotation", "Gradient Rotation", 0),
     F("gradientScale", "Gradient Scale (%)", 100, 20, 400),
     Pt("centerOffset", "Gradient Centre", [0.5, 0.5]),
     I("posterizeBands", "Posterize Bands", 0, 0, 64),
     F("contourAmount", "Contour Lines (%)", 0, 0, 100),
     F("contourWidth", "Contour Width (%)", 18, 1, 100),
     I("seed", "Random Seed", 3, 0, 100000)]
    + _fg_pts + _fg_cols,
    [preset("Sunset Mesh", color1="#FF7A59", color2="#FFD166", color3="#7A3CFF",
            color4="#2B2D8F", color5="#FFE3C2", falloff=1.8),
     preset("Ocean Mesh", color1="#0B3D91", color2="#1B9AAA", color3="#06D6A0",
            color4="#073B4C", color5="#CAF0F8", warpAmount=70),
     preset("Candy Pop", gradeSaturation=160, falloff=3.2, softness=25, dither=5),
     preset("Soft Pastel", color1="#FBC2EB", color2="#A6C1EE", color3="#FDCBF1",
            color4="#E2F0CB", color5="#FFFFFF", softness=85, gradeSaturation=80),
     preset("Neon Night", color1="#0F0C29", color2="#FF00E5", color3="#00F5FF",
            color4="#1A0533", color5="#7B2FFF", gradeBrightness=115),
     preset("Overlay Tint", blendMode=4, mixLayer=65, opacity=80),
     preset("Two Point Wash", pointCount=2, falloff=1.4, warpAmount=0),
     preset("Voronoi Colour Cells", gradientMode=2, pointCount=6, warpAmount=55,
            contourAmount=45, gradeSaturation=125),
     preset("Gaussian Blobs", gradientMode=1, falloff=3.4, softness=70,
            color1="#FF6EC7", color2="#7873F5", color3="#42E2B8",
            color4="#F9ED69", color5="#FFFFFF"),
     preset("HSV Rainbow Mesh", colorSpaceMode=1, pointCount=6, falloff=1.6,
            gradeSaturation=135, animateAmount=45, animateSpeed=26),
     preset("Animated Aurora", animateAmount=120, animateSpeed=14,
            color1="#0B3D2E", color2="#1DB954", color3="#7BF1D3",
            color4="#123B8F", color5="#E8FFF2", warpAmount=90, blendMode=3),
     preset("Posterized Pop Art", posterizeBands=6, falloff=2.8,
            gradeSaturation=155, gradeContrast=118, grainAmount=16),
     preset("Topographic Contours", contourAmount=85, contourWidth=26,
            posterizeBands=12, color1="#1D3557", color2="#457B9D",
            color3="#A8DADC", color4="#F1FAEE", color5="#E63946")],
    [r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_px = fx_px(uv);
    vec2 q_warp = (vec2(fx_fbm(q_px / max(warpScale, 1.0) + seed * 0.61, 3),
                        fx_fbm(q_px / max(warpScale, 1.0) + 47.3 + seed * 0.61, 3)) - 0.5)
                  * warpAmount * 2.0;
    vec2 q_p = q_px + q_warp;
    vec2 q_pts[6];
    q_pts[0] = fx_px(point1); q_pts[1] = fx_px(point2); q_pts[2] = fx_px(point3);
    q_pts[3] = fx_px(point4); q_pts[4] = fx_px(point5); q_pts[5] = fx_px(point6);
    vec3 q_cols[6];
    q_cols[0] = color1.rgb; q_cols[1] = color2.rgb; q_cols[2] = color3.rgb;
    q_cols[3] = color4.rgb; q_cols[4] = color5.rgb; q_cols[5] = color6.rgb;
    vec2 q_ctr = fx_px(centerOffset);
    for (int q_i = 0; q_i < 6; ++q_i) {
        float q_ph = float(q_i) * 2.39996 + seed;
        q_pts[q_i] += vec2(cos(aurea.time.x * animateSpeed * 0.05 + q_ph),
                           sin(aurea.time.x * animateSpeed * 0.037 + q_ph * 1.7))
                      * animateAmount;
        q_pts[q_i] = q_ctr + fx_rot(q_pts[q_i] - q_ctr, gradientRotation)
                     * gradientScale * 0.01;
    }
    int q_csm = int(floor(colorSpaceMode + 0.5));
    if (q_csm == 1) { for (int q_i = 0; q_i < 6; ++q_i) q_cols[q_i] = fx_rgb2hsv(q_cols[q_i]); }
    if (q_csm == 2) { for (int q_i = 0; q_i < 6; ++q_i) q_cols[q_i] = fx_srgb(q_cols[q_i]); }
    float q_diag = max(length(aurea.layer.xy), 1.0);
    float q_pow = mix(falloff, 0.6, softness * 0.01);
    vec3 q_sum = vec3(0.0); float q_wsum = 0.0;
    int q_gm2 = int(floor(gradientMode + 0.5));
    float q_best = 1e9; vec3 q_nearest = q_cols[0];
    for (int q_i = 0; q_i < 6; ++q_i) {
        if (float(q_i) >= pointCount) break;
        float q_d = length(q_p - q_pts[q_i]) / q_diag + 0.015;
        float q_w = 1.0 / pow(q_d, q_pow);
        if (q_gm2 == 1) q_w = exp(-q_d * q_d * q_pow * 14.0);
        else if (q_gm2 == 3) q_w = max(0.0, 1.0 - q_d * q_pow * 0.85);
        if (q_d < q_best) { q_best = q_d; q_nearest = q_cols[q_i]; }
        q_sum += q_cols[q_i] * q_w; q_wsum += q_w;
    }
    vec3 q_grad = q_gm2 == 2 ? q_nearest : q_sum / max(q_wsum, 1e-5);
    if (q_csm == 1) q_grad = fx_hsv2rgb(vec3(fract(q_grad.x), clamp(q_grad.y, 0.0, 1.0), q_grad.z));
    if (q_csm == 2) q_grad = fx_lin(clamp(q_grad, 0.0, 1.0));
    float q_l = fx_luma(q_grad);
    q_grad = mix(vec3(q_l), q_grad, gradeSaturation * 0.01);
    q_grad = pow(max(q_grad, vec3(0.0)), vec3(1.0 / max(gradeGamma, 0.05))) * gradeBrightness * 0.01;
    if (posterizeBands > 1.5)
        q_grad = floor(clamp(q_grad, 0.0, 1.0) * posterizeBands + 0.5) / posterizeBands;
    if (contourAmount > 0.5) {
        float q_band = fract(fx_luma(q_grad) * 14.0);
        float q_line = smoothstep(contourWidth * 0.01, 0.0, min(q_band, 1.0 - q_band));
        q_grad *= 1.0 - q_line * contourAmount * 0.008;
    }
    q_grad += (fx_hash(q_px + fract(aurea.time.x) * 91.7) - 0.5) * dither * 0.004;
    vec4 q_src = fx_src(uv);
    vec4 q_st = fx_straight(q_src);
    float q_a = (useLayerAlpha > 0.5 ? q_st.a : fx_inlayer(uv)) * opacity * 0.01;
    vec3 q_blended = fx_blend(q_st.rgb, max(q_grad, vec3(0.0)), blendMode);
    vec3 q_rgb = mix(q_st.rgb, q_blended, mixLayer * 0.01);
    vec4 q_res = fx_out(vec4(q_rgb, max(q_a, q_st.a * (1.0 - mixLayer * 0.01))));
    return q_res;
}
"""],
    margin=160)

# ---------------------------------------------------------------- Gaussian Splatting
add(
    "gaussian-splatting", "Gaussian Splatting", "Irrealix Stylize",
    "Rebuilds the layer from soft elliptical gaussian splats sampled from "
    "the image, with luma-driven scale, rotation, stretch and colour jitter.",
    [F("splatSize", "Splat Size (px)", 26, 2, 200),
     F("density", "Splat Density (%)", 100, 10, 300),
     F("softness", "Splat Softness (%)", 65, 0, 100),
     A("rotation", "Splat Rotation", 0),
     F("stretch", "Splat Stretch (%)", 45, 0, 300),
     F("rotationJitter", "Rotation Jitter (%)", 55, 0, 100),
     F("sizeJitter", "Size Jitter (%)", 40, 0, 100),
     F("positionJitter", "Position Jitter (%)", 70, 0, 100),
     F("lumaScale", "Scale By Luma (%)", 45, -100, 100),
     F("detailBias", "Detail Bias (%)", 30, 0, 100),
     F("colorJitter", "Colour Jitter (%)", 18, 0, 100),
     F("opacity", "Splat Opacity (%)", 92, 0, 100),
     B("flowAlign", "Align To Image Flow", True),
     F("flowAmount", "Flow Align Amount (%)", 60, 0, 100),
     C("backgroundColor", "Background Colour", "#101018"),
     F("backgroundOpacity", "Background Opacity (%)", 0, 0, 100),
     B("respectAlpha", "Respect Layer Alpha", True),
     E("splatShape", "Splat Shape", ["Ellipse", "Circle", "Diamond", "Star"], 0),
     F("highlightBoost", "Highlight Boost (%)", 25, 0, 200),
     F("shadowDensity", "Shadow Density (%)", 30, 0, 200),
     F("edgePreserve", "Edge Preserve (%)", 35, 0, 100),
     F("sparkleAmount", "Sparkle Glints (%)", 12, 0, 100),
     F("colorBleed", "Colour Bleed (%)", 20, 0, 100),
     F("depthScale", "Perspective Depth Scale (%)", 20, -100, 100),
     F("rimAmount", "Splat Rim Light (%)", 18, 0, 100),
     I("seed", "Random Seed", 11, 0, 100000)],
    [preset("Painterly Soft", splatSize=38, softness=85, stretch=80, opacity=85),
     preset("Fine Pointillism", splatSize=10, density=180, softness=35,
            positionJitter=90, colorJitter=30),
     preset("Bold Strokes", splatSize=55, stretch=180, rotationJitter=25,
            flowAmount=90, gradeSaturation=125),
     preset("Bokeh Dots", splatSize=34, stretch=0, softness=95, lumaScale=80,
            backgroundOpacity=60),
     preset("Glitch Splats", rotationJitter=100, colorJitter=70, sizeJitter=85,
            gradeSaturation=150),
     preset("Half Original", blendOriginal=50, splatSize=30),
     preset("Dark Canvas", backgroundOpacity=100, backgroundColor="#05050A",
            opacity=80, lumaScale=70),
     preset("Star Glint Field", splatShape=3, sparkleAmount=85, highlightBoost=90,
            splatSize=30, glowAmount=95, backgroundOpacity=45),
     preset("Diamond Mosaic Splats", splatShape=2, splatSize=34, softness=30,
            edgePreserve=70, gradeContrast=115),
     preset("Circle Bokeh Portrait", splatShape=1, splatSize=42, softness=92,
            stretch=0, highlightBoost=65, blendOriginal=25),
     preset("Edge-Safe Painterly", edgePreserve=95, splatSize=30,
            detailBias=75, colorBleed=45),
     preset("Deep Perspective Floor", depthScale=95, splatSize=34,
            backgroundOpacity=70, vignetteAmount=42),
     preset("Rim-Lit Relief", rimAmount=90, shadowDensity=85,
            highlightBoost=45, gradeContrast=122, grainAmount=15)],
    [r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_px = fx_px(uv);
    float q_cell = max(splatSize * 100.0 / max(density, 1.0), 2.0);
    vec2 q_cid = floor(q_px / q_cell);
    vec4 q_acc = vec4(0.0); float q_wsum = 0.0;
    for (int q_y = -1; q_y <= 1; ++q_y) {
        for (int q_x = -1; q_x <= 1; ++q_x) {
            vec2 q_id = q_cid + vec2(float(q_x), float(q_y));
            vec2 q_h = fx_hash2(q_id + seed * 2.13);
            vec2 q_h2 = fx_hash2(q_id + 57.7 + seed * 2.13);
            vec2 q_c = (q_id + 0.5 + (q_h - 0.5) * positionJitter * 0.01) * q_cell;
            vec4 q_col = fx_src(fx_uv(q_c));
            if (q_col.a < 0.004) continue;
            vec4 q_st = fx_straight(q_col);
            float q_l = fx_luma(q_st.rgb);
            float q_r = splatSize * (0.45 + 0.55 * q_h2.x * (0.5 + sizeJitter * 0.01))
                      * (1.0 + lumaScale * 0.01 * (q_l - 0.35))
                      * (1.0 - detailBias * 0.004 * abs(q_l - 0.5));
            q_r = max(q_r, 1.0);
            float q_ang = rotation + (q_h2.y - 0.5) * 3.14159 * rotationJitter * 0.01;
            float q_e = q_cell * 0.5;
            float q_gx = fx_luma(fx_straight(fx_src(fx_uv(q_c + vec2(q_e, 0.0)))).rgb)
                       - fx_luma(fx_straight(fx_src(fx_uv(q_c - vec2(q_e, 0.0)))).rgb);
            float q_gy = fx_luma(fx_straight(fx_src(fx_uv(q_c + vec2(0.0, q_e)))).rgb)
                       - fx_luma(fx_straight(fx_src(fx_uv(q_c - vec2(0.0, q_e)))).rgb);
            q_r *= 1.0 - edgePreserve * 0.01
                 * clamp(length(vec2(q_gx, q_gy)) * 3.5, 0.0, 0.8);
            q_r *= 1.0 + depthScale * 0.01
                 * (q_c.y / max(aurea.layer.y, 1.0) - 0.5);
            q_r = max(q_r, 1.0);
            if (flowAlign > 0.5) {
                float q_flow = atan(q_gy, q_gx) + 1.5708;
                q_ang = mix(q_ang, q_flow, flowAmount * 0.01);
            }
            vec2 q_d = fx_rot(q_px - q_c, -q_ang);
            q_d.x /= (1.0 + stretch * 0.01);
            float q_den = max(q_r * q_r * (0.25 + softness * 0.02), 0.01);
            int q_shape = int(floor(splatShape + 0.5));
            float q_g = exp(-dot(q_d, q_d) / q_den);
            if (q_shape == 1) q_g = exp(-dot(q_px - q_c, q_px - q_c) / q_den);
            else if (q_shape == 2) {
                float q_md = abs(q_d.x) + abs(q_d.y);
                q_g = exp(-q_md * q_md / (q_den * 1.8));
            } else if (q_shape == 3) {
                float q_spike = 0.55 + 0.45 * abs(cos(atan(q_d.y, q_d.x) * 2.0));
                q_g = exp(-dot(q_d, q_d) * q_spike / q_den);
            }
            vec3 q_rgb = q_st.rgb;
            float q_hue = (q_h.x - 0.5) * colorJitter * 0.004;
            q_rgb = fx_hsv2rgb(fx_rgb2hsv(max(q_rgb, vec3(0.0))) + vec3(q_hue, 0.0, 0.0));
            q_rgb = mix(q_rgb,
                        fx_straight(fx_blur_src(fx_uv(q_c), splatSize * 0.8, 8)).rgb,
                        colorBleed * 0.01);
            q_rgb *= 1.0 + highlightBoost * 0.01 * smoothstep(0.45, 1.0, q_l);
            q_rgb *= 1.0 + rimAmount * 0.01 * q_g * (1.0 - q_g) * 4.0;
            float q_w = q_g * opacity * 0.01
                      * (1.0 + shadowDensity * 0.008 * (1.0 - clamp(q_l, 0.0, 1.0)))
                      * (1.0 + sparkleAmount * 0.02 * pow(q_h.x, 9.0)
                         * smoothstep(0.5, 1.0, q_l));
            q_acc += vec4(q_rgb * q_col.a, q_col.a) * q_w;
            q_wsum += q_w;
        }
    }
    vec4 q_src = fx_src(uv);
    vec4 q_splat = q_wsum > 0.001 ? q_acc / q_wsum : vec4(0.0);
    float q_cover = clamp(q_wsum * 1.6, 0.0, 1.0);
    vec4 q_bg = vec4(fx_lin(backgroundColor.rgb), 1.0) * backgroundOpacity * 0.01;
    q_bg = vec4(q_bg.rgb * q_bg.a, q_bg.a);
    vec4 q_res = vec4(q_splat.rgb * q_cover, q_splat.a * q_cover)
               + q_bg * (1.0 - q_cover);
    vec3 q_st2 = fx_straight(q_res).rgb;
    q_st2 = mix(vec3(fx_luma(q_st2)), q_st2, gradeSaturation * 0.01);
    q_res = fx_out(vec4(q_st2, q_res.a));
    if (respectAlpha > 0.5) q_res *= clamp(q_src.a * 2.5, 0.0, 1.0);
    return q_res;
}
"""],
    margin=224)

# ---------------------------------------------------------------- LoopFlow
add(
    "loop-flow", "LoopFlow", "Irrealix Distort",
    "Seamlessly looping flowing distortion: a circular noise-domain orbit "
    "makes the warp repeat exactly every loop duration, with flow smear.",
    [F("loopDuration", "Loop Duration (s)", 4, 0.2, 60),
     F("flowAmount", "Flow Amount (px)", 42, 0, 400),
     A("flowDirection", "Flow Direction", 90),
     F("flowSpeed", "Flow Speed (%)", 100, 0, 400),
     F("turbulence", "Turbulence (%)", 65, 0, 200),
     F("turbulenceScale", "Turbulence Scale (px)", 180, 10, 1500),
     I("octaves", "Turbulence Detail", 4, 1, 6),
     F("curl", "Curl / Swirl (%)", 55, 0, 200),
     F("smear", "Flow Smear (px)", 18, 0, 200),
     I("smearTaps", "Smear Quality", 6, 1, 16),
     F("chromatic", "Chromatic Split (px)", 3, 0, 60),
     F("phaseOffset", "Loop Phase Offset (%)", 0, 0, 100),
     B("pingPong", "Ping-Pong Loop"),
     F("edgeSoftness", "Edge Softness (%)", 20, 0, 100),
     E("edges", "Edges", ["Transparent", "Extend", "Wrap"], 1),
     E("maskMode", "Flow Mask", ["None", "Luminance", "Alpha", "Radial"], 0),
     F("maskThreshold", "Mask Threshold (%)", 45, 0, 100),
     F("maskSoftness", "Mask Softness (%)", 30, 0, 100),
     F("vortexAmount", "Vortex Amount (%)", 0, -200, 200),
     Pt("vortexCenter", "Vortex Centre", [0.5, 0.5]),
     F("detailAmount", "Fine Detail Flow (%)", 35, 0, 200),
     F("detailScale", "Fine Detail Scale (px)", 55, 8, 600),
     F("timeOffset", "Time Offset (s)", 0, -30, 30),
     F("zoomPulse", "Zoom Pulse (%)", 0, 0, 100),
     I("seed", "Random Seed", 5, 0, 100000)],
    [preset("Slow River", loopDuration=8, flowAmount=30, smear=30, turbulence=45),
     preset("Fast Current", loopDuration=2, flowAmount=70, flowSpeed=180, smear=45),
     preset("Dream Melt", loopDuration=6, flowAmount=85, turbulence=110,
            turbulenceScale=90, chromatic=8),
     preset("Subtle Breathing", flowAmount=12, turbulence=35, smear=6, chromatic=0),
     preset("Whirlpool Loop", curl=170, flowAmount=55, turbulenceScale=260),
     preset("Vertical Falls", flowDirection=180, flowAmount=60, smear=60),
     preset("Ping Pong Warp", pingPong=True, loopDuration=3, flowAmount=50),
     preset("Vortex Loop", vortexAmount=130, loopDuration=5, flowAmount=38,
            curl=90, chromatic=5),
     preset("Luma-Masked Flow", maskMode=1, maskThreshold=42, flowAmount=75,
            smear=38, gradeSaturation=118),
     preset("Radial Breathing Zoom", zoomPulse=65, maskMode=3,
            maskThreshold=30, loopDuration=4, flowAmount=26),
     preset("Fine Detail Currents", detailAmount=130, detailScale=34,
            turbulenceScale=300, flowAmount=34, smear=22),
     preset("Alpha Edge Melt", maskMode=2, maskThreshold=25, flowAmount=85,
            edgeSoftness=55, chromatic=7),
     preset("Offset Phase Twin", timeOffset=2.0, loopDuration=4,
            flowDirection=-90, flowAmount=48, pingPong=True)],
    [r"""
vec2 lf_wrap(vec2 q_uv) {
    int q_m = int(floor(edges + 0.5));
    if (q_m == 2) {
        vec2 q_l = aurea_layer_uv(q_uv);
        return aurea_uv_from_layer(fract(q_l));
    }
    if (q_m == 1) {
        vec2 q_l = clamp(aurea_layer_uv(q_uv), vec2(0.001), vec2(0.999));
        return aurea_uv_from_layer(q_l);
    }
    return q_uv;
}
vec2 lf_field(vec2 q_px, float q_phase) {
    float q_ang = q_phase * 6.2831853;
    vec2 q_orbit = vec2(cos(q_ang), sin(q_ang)) * (0.35 + flowSpeed * 0.006);
    vec2 q_dom = q_px / max(turbulenceScale, 1.0) + q_orbit + seed * 0.43;
    float q_e = 0.35;
    float q_nx = fx_fbm(q_dom + vec2(q_e, 0.0), int(octaves + 0.5))
               - fx_fbm(q_dom - vec2(q_e, 0.0), int(octaves + 0.5));
    float q_ny = fx_fbm(q_dom + vec2(0.0, q_e), int(octaves + 0.5))
               - fx_fbm(q_dom - vec2(0.0, q_e), int(octaves + 0.5));
    vec2 q_grad = vec2(q_nx, q_ny);
    vec2 q_curlv = vec2(-q_grad.y, q_grad.x);
    vec2 q_dir = fx_dir(flowDirection);
    float q_pulse = sin(q_ang);
    vec2 q_dom2 = q_px / max(detailScale, 1.0) - q_orbit * 1.7 + seed * 0.91;
    float q_dx = fx_noise(q_dom2 + vec2(q_e, 0.0)) - fx_noise(q_dom2 - vec2(q_e, 0.0));
    float q_dy = fx_noise(q_dom2 + vec2(0.0, q_e)) - fx_noise(q_dom2 - vec2(0.0, q_e));
    return (q_curlv * curl * 0.02 + q_grad * turbulence * 0.02
            + vec2(-q_dy, q_dx) * detailAmount * 0.012
            + q_dir * q_pulse * 0.55) * flowAmount;
}
vec4 aurea_main(vec2 uv) {
    vec2 q_px = fx_px(uv);
    float q_t = (aurea.time.x + timeOffset) / max(loopDuration, 0.05)
              + phaseOffset * 0.01;
    float q_phase = fract(q_t);
    if (pingPong > 0.5) q_phase = 1.0 - abs(1.0 - 2.0 * q_phase);
    vec2 q_off = lf_field(q_px, q_phase);
    vec2 q_vc = fx_px(vortexCenter);
    float q_vd = length(q_px - q_vc);
    float q_vang = vortexAmount * 0.01 * sin(q_phase * 6.2831853)
                 * exp(-q_vd / max(aurea.layer.x * 0.45, 1.0));
    vec2 q_sample_px = q_vc + fx_rot(q_px - q_vc, q_vang)
                     * (1.0 + zoomPulse * 0.0012 * sin(q_phase * 6.2831853));
    vec2 q_dir = fx_dir(flowDirection);
    vec4 q_acc = vec4(0.0); float q_wsum = 0.0;
    int q_taps = int(smearTaps + 0.5);
    for (int q_i = 0; q_i < 16; ++q_i) {
        if (q_i >= q_taps) break;
        float q_s = q_taps > 1 ? float(q_i) / float(q_taps - 1) - 0.5 : 0.0;
        vec2 q_suv = lf_wrap(fx_uv(q_sample_px + q_off + q_dir * q_s * smear));
        vec4 q_c = fx_src(q_suv);
        float q_w = 1.0 - abs(q_s) * edgeSoftness * 0.008;
        q_acc += q_c * q_w; q_wsum += q_w;
    }
    vec4 q_res = q_acc / max(q_wsum, 1e-5);
    if (chromatic > 0.05) {
        vec2 q_co = fx_uv(q_dir * chromatic);
        q_res.r = fx_src(lf_wrap(uv + fx_uv(q_off) + q_co)).r;
        q_res.b = fx_src(lf_wrap(uv + fx_uv(q_off) - q_co)).b;
    }
    vec4 q_src = fx_src(uv);
    int q_mm = int(floor(maskMode + 0.5));
    if (q_mm > 0) {
        float q_mv = q_mm == 1 ? fx_luma(fx_straight(q_src).rgb)
                   : q_mm == 2 ? q_src.a
                   : 1.0 - clamp(length(aurea_layer_uv(uv) - 0.5) * 1.8, 0.0, 1.0);
        float q_mask = smoothstep(maskThreshold * 0.01 - maskSoftness * 0.005,
                                  maskThreshold * 0.01 + maskSoftness * 0.005, q_mv);
        q_res = mix(q_src, q_res, q_mask);
    }
    return q_res;
}
"""],
    margin=256)

# ---------------------------------------------------------------- MosaicArt
add(
    "mosaic-art", "MosaicArt", "Irrealix Stylize",
    "Artistic mosaic of square, hex, diamond, round or voronoi tiles with "
    "grout, per-tile colour jitter, rotation sampling and bevel lighting.",
    [F("tileSize", "Tile Size (px)", 34, 4, 300),
     E("tileShape", "Tile Shape",
       ["Square", "Hex Offset", "Diamond", "Round", "Voronoi"], 0),
     F("groutWidth", "Grout Width (px)", 3, 0, 40),
     C("groutColor", "Grout Colour", "#1A1A22"),
     F("groutOpacity", "Grout Opacity (%)", 90, 0, 100),
     F("colorJitter", "Tile Colour Jitter (%)", 22, 0, 100),
     F("hueJitter", "Tile Hue Jitter (%)", 14, 0, 100),
     F("rotationJitter", "Tile Rotation Jitter (%)", 18, 0, 100),
     F("bevel", "Bevel Light (%)", 45, 0, 200),
     A("lightAngle", "Light Angle", -45),
     F("tileRoundness", "Tile Roundness (%)", 30, 0, 100),
     F("sampleSpread", "Tile Sample Spread (%)", 35, 0, 100),
     B("respectAlpha", "Respect Layer Alpha", True),
     F("missingTiles", "Missing Tiles (%)", 0, 0, 80),
     F("tileShadow", "Tile Drop Shadow (%)", 22, 0, 100),
     A("shadowAngle", "Shadow Angle", 135),
     F("groutTexture", "Grout Texture (%)", 30, 0, 100),
     F("specularAmount", "Tile Specular (%)", 25, 0, 200),
     E("paletteMode", "Colour Palette",
       ["Original", "Warm", "Cool", "Mono", "Duotone"], 0),
     C("paletteColor1", "Duotone Shadow Colour", "#1D3557"),
     C("paletteColor2", "Duotone Highlight Colour", "#F1FAEE"),
     F("shimmerAmount", "Shimmer Amount (%)", 0, 0, 100),
     F("shimmerSpeed", "Shimmer Speed", 30, 0, 200),
     I("seed", "Random Seed", 9, 0, 100000)],
    [preset("Byzantine Gold", tileSize=26, groutColor="#3A2A10", bevel=80,
            gradeSaturation=130, colorJitter=35),
     preset("Hex Bathroom", tileShape=1, tileSize=42, groutColor="#E8E4DA",
            groutWidth=4, gradeSaturation=85),
     preset("Diamond Deco", tileShape=2, tileSize=48, bevel=65, gradeContrast=120),
     preset("Pebble Round", tileShape=3, tileSize=38, tileRoundness=90,
            groutWidth=6, groutColor="#22242C"),
     preset("Shattered Voronoi", tileShape=4, tileSize=52, colorJitter=45,
            hueJitter=30, bevel=55),
     preset("Fine Mosaic", tileSize=14, groutWidth=1.5, sampleSpread=15),
     preset("Chunky Poster", tileSize=90, gradeSaturation=140, gradeContrast=125,
            sampleSpread=0),
     preset("Ancient Ruin Mosaic", missingTiles=26, groutTexture=85,
            tileShadow=55, paletteMode=1, tileSize=30, grainAmount=22),
     preset("Duotone Print Tiles", paletteMode=4, tileSize=36,
            paletteColor1="#14213D", paletteColor2="#FCA311", bevel=30),
     preset("Mono Stone Floor", paletteMode=3, tileShape=1, tileSize=46,
            groutColor="#0E0E12", specularAmount=70),
     preset("Shimmering Pool Tiles", shimmerAmount=65, shimmerSpeed=45,
            paletteMode=2, tileShape=3, specularAmount=110, glowAmount=55),
     preset("Deep Relief Tiles", tileShadow=90, bevel=130, specularAmount=85,
            tileSize=44, gradeContrast=120),
     preset("Cool Gallery Wall", paletteMode=2, tileSize=58, groutWidth=5,
            groutColor="#DDE6EE", missingTiles=6, vignetteAmount=30)],
    [r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_px = fx_px(uv);
    int q_shape = int(floor(tileShape + 0.5));
    vec2 q_p = q_px;
    if (q_shape == 2) q_p = fx_rot(q_px, 0.7853981);
    vec2 q_id; vec2 q_local; float q_edge;
    if (q_shape == 4) {
        vec2 q_vid; float q_vedge;
        fx_voronoi(q_px / max(tileSize, 1.0) + seed * 0.29, q_vid, q_vedge);
        q_id = q_vid;
        q_local = vec2(0.0);
        q_edge = q_vedge * tileSize;
    } else {
        vec2 q_pp = q_p;
        if (q_shape == 1) {
            float q_row = floor(q_pp.y / (tileSize * 0.866));
            q_pp.x += mod(q_row, 2.0) * tileSize * 0.5;
            q_pp.y = q_pp.y / 0.866;
        }
        q_id = floor(q_pp / max(tileSize, 1.0));
        q_local = (fract(q_pp / max(tileSize, 1.0)) - 0.5) * tileSize;
        if (q_shape == 3) {
            q_edge = tileSize * 0.5 - length(q_local);
        } else {
            float q_r = tileRoundness * 0.01 * tileSize * 0.5;
            vec2 q_d = abs(q_local) - (tileSize * 0.5 - q_r);
            q_edge = q_r - length(max(q_d, vec2(0.0))) - min(max(q_d.x, q_d.y), 0.0);
        }
    }
    vec2 q_h = fx_hash2(q_id + seed * 3.17);
    vec2 q_center = (q_id + 0.5) * tileSize;
    if (q_shape == 2) q_center = fx_rot(q_center, -0.7853981);
    if (q_shape == 1) q_center = vec2(q_center.x - mod(q_id.y, 2.0) * tileSize * 0.5,
                                       q_center.y * 0.866);
    if (q_shape == 4) q_center = (q_id + fx_hash2(q_id + seed * 0.29)) * tileSize;
    vec2 q_samp = q_center + fx_rot(q_px - q_center,
                      (q_h.y - 0.5) * rotationJitter * 0.02) * sampleSpread * 0.01;
    vec4 q_tile = fx_src(fx_uv(q_samp));
    vec4 q_st = fx_straight(q_tile);
    vec3 q_rgb = q_st.rgb * (1.0 + (q_h.x - 0.5) * colorJitter * 0.01);
    q_rgb = fx_hsv2rgb(fx_rgb2hsv(max(q_rgb, vec3(0.0)))
                       + vec3((q_h.y - 0.5) * hueJitter * 0.003, 0.0, 0.0));
    q_rgb = mix(vec3(fx_luma(q_rgb)), q_rgb, gradeSaturation * 0.01);
    q_rgb = (q_rgb - 0.18) * gradeContrast * 0.01 + 0.18;
    vec2 q_ld = fx_dir(lightAngle);
    float q_bev = clamp(dot(normalize(q_local + vec2(0.001)), q_ld), -1.0, 1.0)
                * smoothstep(tileSize * 0.5, groutWidth, q_edge);
    q_rgb *= 1.0 + q_bev * bevel * 0.004;
    q_rgb += pow(max(q_bev, 0.0), 3.0) * specularAmount * 0.004;
    vec2 q_sd = fx_dir(shadowAngle);
    float q_shadow = smoothstep(tileSize * 0.5, groutWidth, q_edge)
                   * clamp(dot(normalize(q_local + vec2(0.001)), q_sd), 0.0, 1.0);
    q_rgb *= 1.0 - q_shadow * tileShadow * 0.005;
    int q_pm = int(floor(paletteMode + 0.5));
    if (q_pm == 1) q_rgb *= vec3(1.12, 1.0, 0.82);
    else if (q_pm == 2) q_rgb *= vec3(0.82, 0.98, 1.14);
    else if (q_pm == 3) q_rgb = vec3(fx_luma(q_rgb));
    else if (q_pm == 4) q_rgb = mix(fx_lin(paletteColor1.rgb),
                                     fx_lin(paletteColor2.rgb),
                                     clamp(fx_luma(q_rgb) * 1.5, 0.0, 1.0));
    q_rgb *= 1.0 + shimmerAmount * 0.004
           * sin(aurea.time.x * shimmerSpeed * 0.06 + q_h.x * 6.2831);
    float q_grout = smoothstep(groutWidth * 0.5 + 1.0, groutWidth * 0.5 - 1.0, q_edge)
                  * groutOpacity * 0.01;
    float q_missing = step(q_h.x * 100.0, missingTiles);
    q_grout = max(q_grout, q_missing);
    vec3 q_grout_rgb = fx_lin(groutColor.rgb)
        * (0.75 + 0.5 * fx_noise(q_px * 0.35 + seed) * groutTexture * 0.01
           + (1.0 - groutTexture * 0.01) * 0.25);
    vec3 q_out = mix(max(q_rgb, vec3(0.0)), q_grout_rgb, q_grout);
    vec4 q_src = fx_src(uv);
    float q_a = respectAlpha > 0.5 ? max(q_st.a, q_src.a * q_grout) : fx_inlayer(uv);
    vec4 q_res = fx_out(vec4(q_out, q_a));
    return q_res;
}
"""],
    margin=160)

# ---------------------------------------------------------------- Nebulosity
add(
    "nebulosity", "Nebulosity", "Irrealix Generate",
    "Nebula and starfield generator blended with the layer: fbm gas clouds "
    "in a three-colour palette, twinkling stars, dust lanes and vignette.",
    [F("gasDensity", "Gas Density (%)", 70, 0, 200),
     F("gasScale", "Gas Scale (px)", 340, 30, 2000),
     I("gasDetail", "Gas Detail", 5, 1, 7),
     F("gasContrast", "Gas Contrast (%)", 115, 0, 300),
     C("colorDeep", "Deep Space Colour", "#070312"),
     C("colorGas1", "Gas Colour 1", "#5B2EE5"),
     C("colorGas2", "Gas Colour 2", "#E53C8A"),
     C("colorGas3", "Gas Colour 3", "#2EC8E5"),
     F("paletteBalance", "Palette Balance (%)", 50, 0, 100),
     F("starDensity", "Star Density (%)", 55, 0, 100),
     F("starSize", "Star Size (px)", 2.2, 0.5, 12),
     F("starBrightness", "Star Brightness (%)", 130, 0, 400),
     F("twinkle", "Star Twinkle (%)", 40, 0, 100),
     F("dustLanes", "Dust Lanes (%)", 45, 0, 100),
     F("driftSpeed", "Drift Speed", 6, 0, 100),
     A("driftDirection", "Drift Direction", 90),
     E("blendMode", "Blend Mode", BLEND, 3),
     F("mixLayer", "Mix With Layer (%)", 75, 0, 100),
     B("useLayerAlpha", "Use Layer Alpha"),
     C("starColor", "Star Colour", "#F2F6FF"),
     F("starSpikes", "Star Spikes (%)", 25, 0, 100),
     F("spikeLength", "Spike Length (px)", 14, 0, 80),
     F("gasWarp", "Gas Warp (%)", 45, 0, 200),
     F("gasSharpness", "Gas Sharpness (%)", 50, 0, 100),
     F("coreAmount", "Bright Core Amount (%)", 35, 0, 200),
     C("coreColor", "Bright Core Colour", "#FFE9C9"),
     Pt("corePoint", "Bright Core Position", [0.62, 0.38]),
     F("shootingStars", "Shooting Stars (%)", 0, 0, 100),
     F("shootingSpeed", "Shooting Star Speed", 30, 0, 200),
     I("seed", "Random Seed", 21, 0, 100000)],
    [preset("Orion Purple", gasDensity=90, colorGas1="#3B1D8F",
            colorGas2="#B83CE5", colorGas3="#3C8AE5", starDensity=70),
     preset("Ember Nebula", colorDeep="#120503", colorGas1="#8F2D0B",
            colorGas2="#E56A1D", colorGas3="#FFD166", gasContrast=130),
     preset("Teal Deep Field", colorGas1="#063B4C", colorGas2="#0E7C86",
            colorGas3="#7BF1D3", starDensity=85, dustLanes=60),
     preset("Sparse Stars Only", gasDensity=12, starDensity=90,
            starBrightness=180, mixLayer=40),
     preset("Dense Gas Cloud", gasDensity=160, gasScale=200, dustLanes=75,
            mixLayer=95),
     preset("Screen Over Photo", blendMode=3, mixLayer=55, vignetteAmount=20),
     preset("Candy Cosmos", colorGas1="#FF5E7A", colorGas2="#FFB35C",
            colorGas3="#5E7AFF", gasDensity=80),
     preset("Galactic Core", coreAmount=150, corePoint=[0.5, 0.5],
            gasDensity=95, dustLanes=65, starDensity=75, vignetteAmount=45),
     preset("Spiked Star Cluster", starSpikes=95, spikeLength=34,
            starDensity=65, starBrightness=190, gasDensity=35, glowAmount=80),
     preset("Meteor Shower", shootingStars=90, shootingSpeed=55,
            starDensity=80, gasDensity=45, blendMode=3, mixLayer=85),
     preset("Warped Filaments", gasWarp=160, gasSharpness=85, gasScale=240,
            gasContrast=140, dustLanes=70),
     preset("Soft Diffuse Glow", gasSharpness=12, gasWarp=20, gasDensity=60,
            glowAmount=95, glowRadius=70, starDensity=30),
     preset("Golden Star Nursery", colorGas1="#4A2405", colorGas2="#C96A12",
            colorGas3="#FFD166", coreColor="#FFF3D6", coreAmount=110,
            starColor="#FFE9C9", grainAmount=16)],
    [r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_px = fx_px(uv);
    vec2 q_drift = fx_dir(driftDirection) * aurea.time.x * driftSpeed;
    vec2 q_dom = (q_px + q_drift) / max(gasScale, 1.0) + seed * 0.53;
    float q_warp = fx_fbm(q_dom * 1.7 + 13.1, 3);
    float q_gas = fx_fbm(q_dom + q_warp * gasWarp * 0.02, int(gasDetail + 0.5));
    float q_gas2 = fx_fbm(q_dom * 2.3 - q_warp * 0.6 + 71.7, int(gasDetail + 0.5));
    float q_dust = fx_fbm(q_dom * 3.1 + 37.3, 4);
    float q_g = pow(clamp(q_gas * gasContrast * 0.01, 0.0, 1.5),
                    0.6 + gasSharpness * 0.02)
              * gasDensity * 0.01;
    q_g *= 1.0 - dustLanes * 0.01 * smoothstep(0.45, 0.85, q_dust);
    vec3 q_pal = mix(fx_lin(colorGas1.rgb), fx_lin(colorGas2.rgb),
                     clamp(q_gas2 * 1.6 - 0.3 + (paletteBalance - 50.0) * 0.008, 0.0, 1.0));
    q_pal = mix(q_pal, fx_lin(colorGas3.rgb),
                smoothstep(0.55, 0.95, q_gas) * 0.7);
    vec3 q_neb = fx_lin(colorDeep.rgb) + q_pal * q_g;
    // Stars: two hashed grids, round falloff, optional twinkle.
    float q_stars = 0.0;
    for (int q_l = 0; q_l < 2; ++q_l) {
        float q_cell = q_l == 0 ? 26.0 : 11.0;
        vec2 q_id = floor((q_px + q_drift * (0.3 + 0.4 * float(q_l))) / q_cell);
        vec2 q_h = fx_hash2(q_id + seed * 1.93 + float(q_l) * 91.0);
        if (q_h.x * 100.0 < starDensity) {
            vec2 q_c = (q_id + q_h) * q_cell - q_drift * (0.3 + 0.4 * float(q_l));
            float q_d = length(q_px - q_c);
            float q_tw = 1.0 - twinkle * 0.01 * 0.5
                       * (0.5 + 0.5 * sin(aurea.time.x * (2.0 + q_h.y * 5.0) + q_h.x * 40.0));
            vec2 q_sd2 = abs(q_px - q_c);
            float q_spike = (exp(-q_sd2.y * q_sd2.y / 1.2)
                             * exp(-q_sd2.x / max(spikeLength, 0.5))
                           + exp(-q_sd2.x * q_sd2.x / 1.2)
                             * exp(-q_sd2.y / max(spikeLength, 0.5)))
                          * starSpikes * 0.01;
            q_stars += (exp(-q_d * q_d / max(starSize * starSize, 0.05)) + q_spike)
                     * (0.35 + q_h.y) * q_tw * (q_l == 0 ? 1.0 : 0.55);
        }
    }
    q_neb += fx_lin(starColor.rgb) * 1.25 * q_stars * starBrightness * 0.01
           * (1.0 - clamp(q_g, 0.0, 0.8));
    vec2 q_core_d = (q_px - fx_px(corePoint)) / max(aurea.layer.xy, vec2(1.0));
    q_neb += fx_lin(coreColor.rgb) * coreAmount * 0.01
           * exp(-dot(q_core_d, q_core_d) * 7.0);
    if (shootingStars > 0.5) {
        float q_st2 = fract(aurea.time.x * shootingSpeed * 0.02 + seed * 0.37);
        vec2 q_luv2 = aurea_layer_uv(uv);
        float q_band = abs((q_luv2.x * 0.8 + q_luv2.y * 0.55) - q_st2 * 1.7 + 0.15);
        float q_head = smoothstep(0.35, 0.0, abs(q_luv2.x - (q_st2 * 1.3 - 0.15)));
        q_neb += vec3(0.9, 0.95, 1.0) * exp(-q_band * q_band * 2600.0)
               * q_head * sin(q_st2 * 3.14159) * shootingStars * 0.02;
    }
    vec2 q_luv = aurea_layer_uv(uv);
    float q_vig = 1.0 - vignetteAmount * 0.01
                * smoothstep(0.35, 1.05, length(q_luv - 0.5) * 1.6);
    q_neb *= q_vig;
    vec4 q_src = fx_src(uv);
    vec4 q_st = fx_straight(q_src);
    vec3 q_blended = fx_blend(q_st.rgb, max(q_neb, vec3(0.0)), blendMode);
    vec3 q_rgb = mix(q_st.rgb, q_blended, mixLayer * 0.01);
    float q_a = useLayerAlpha > 0.5 ? q_st.a : fx_inlayer(uv);
    vec4 q_res = fx_out(vec4(q_rgb, max(q_a, q_st.a * (1.0 - mixLayer * 0.01))));
    return q_res;
}
"""],
    margin=192)

# ---------------------------------------------------------------- Potok
add(
    "potok", "Potok", "Irrealix Distort",
    "Flowing stream warp: pixels are advected backwards along a curl-noise "
    "flow field and averaged into long liquid streaks.",
    [A("flowAngle", "Flow Angle", 90),
     F("flowStrength", "Flow Strength (px)", 90, 0, 600),
     F("curlAmount", "Curl Amount (%)", 65, 0, 200),
     F("curlScale", "Curl Scale (px)", 220, 20, 1500),
     F("streakLength", "Streak Length (px)", 120, 0, 800),
     I("streakTaps", "Streak Quality", 14, 1, 32),
     F("streakFade", "Streak Fade (%)", 55, 0, 100),
     F("speed", "Flow Speed", 22, -200, 200),
     F("turbulence", "Turbulence (%)", 40, 0, 200),
     F("viscosity", "Viscosity / Smoothing (%)", 35, 0, 100),
     F("chromatic", "Chromatic Split (px)", 2, 0, 40),
     E("edges", "Edges", ["Transparent", "Extend", "Wrap"], 1),
     F("edgeSoftness", "Edge Softness (%)", 25, 0, 100),
     F("foamAmount", "Foam Amount (%)", 18, 0, 100),
     F("foamThreshold", "Foam Threshold (%)", 55, 0, 100),
     C("foamColor", "Foam Colour", "#F4FBFF"),
     F("rippleAmount", "Ripple Amount (px)", 8, 0, 80),
     F("rippleScale", "Ripple Scale (px)", 70, 8, 600),
     F("depthDarkening", "Depth Darkening (%)", 20, 0, 100),
     F("specularAmount", "Water Specular (%)", 22, 0, 200),
     F("secondFlowAmount", "Second Flow Amount (%)", 0, 0, 200),
     A("secondFlowAngle", "Second Flow Angle", -45),
     F("timeOffset", "Time Offset (s)", 0, -30, 30),
     I("seed", "Random Seed", 4, 0, 100000)],
    [preset("Gentle Stream", flowStrength=45, streakLength=70, curlAmount=40),
     preset("Rapids", flowStrength=180, streakLength=260, turbulence=90,
            speed=60),
     preset("Ink In Water", curlAmount=150, curlScale=130, streakLength=180,
            viscosity=70, gradeSaturation=120),
     preset("Waterfall", flowAngle=180, flowStrength=140, streakLength=340,
            curlAmount=25),
     preset("Frozen Flow", speed=0, flowStrength=110, streakLength=150),
     preset("Silk Ribbons", viscosity=90, streakFade=25, chromatic=5,
            gradeSaturation=125),
     preset("Half Melt", blendOriginal=45, flowStrength=160, streakLength=220),
     preset("Foamy Rapids", foamAmount=80, foamThreshold=38, flowStrength=190,
            streakLength=280, turbulence=95, specularAmount=70),
     preset("Calm Reflective River", rippleAmount=16, rippleScale=120,
            specularAmount=85, viscosity=80, flowStrength=55, foamAmount=6),
     preset("Cross-Current Confluence", secondFlowAmount=110,
            secondFlowAngle=-80, curlAmount=95, streakLength=200),
     preset("Deep Dark Channel", depthDarkening=85, foamAmount=30,
            gradeContrast=122, vignetteAmount=42, flowStrength=120),
     preset("Glittering Surface", specularAmount=160, rippleAmount=22,
            rippleScale=42, glowAmount=75, chromatic=4),
     preset("Slow Lava Flow", speed=6, viscosity=95, foamColor="#FFD9A0",
            foamAmount=45, foamThreshold=62, gradeTemperature=55,
            gradeSaturation=130)],
    [r"""
vec2 pt_wrap(vec2 q_uv) {
    int q_m = int(floor(edges + 0.5));
    if (q_m == 2) return aurea_uv_from_layer(fract(aurea_layer_uv(q_uv)));
    if (q_m == 1) return aurea_uv_from_layer(
        clamp(aurea_layer_uv(q_uv), vec2(0.001), vec2(0.999)));
    return q_uv;
}
vec2 pt_flow(vec2 q_px) {
    vec2 q_dom = q_px / max(curlScale, 1.0) + seed * 0.67
               - fx_dir(flowAngle) * (aurea.time.x + timeOffset) * speed
                 / max(curlScale, 1.0);
    float q_e = 0.3;
    float q_nx = fx_fbm(q_dom + vec2(q_e, 0.0), 3) - fx_fbm(q_dom - vec2(q_e, 0.0), 3);
    float q_ny = fx_fbm(q_dom + vec2(0.0, q_e), 3) - fx_fbm(q_dom - vec2(0.0, q_e), 3);
    vec2 q_curlv = vec2(-q_ny, q_nx);
    vec2 q_turb = vec2(fx_noise(q_dom * 3.7 + 9.2), fx_noise(q_dom * 3.7 + 53.8)) - 0.5;
    return fx_dir(flowAngle) + q_curlv * curlAmount * 0.045
         + q_turb * turbulence * 0.02
         + fx_dir(secondFlowAngle) * secondFlowAmount * 0.01;
}
vec4 aurea_main(vec2 uv) {
    vec2 q_px = fx_px(uv);
    int q_taps = int(streakTaps + 0.5);
    vec2 q_pos = q_px + (vec2(fx_noise(q_px / max(rippleScale, 1.0)
                                        + aurea.time.x * 0.35 + seed),
                               fx_noise(q_px / max(rippleScale, 1.0)
                                        + 51.7 - aurea.time.x * 0.28)) - 0.5)
                         * rippleAmount * 2.0;
    vec4 q_acc = vec4(0.0); float q_wsum = 0.0;
    float q_step = streakLength / max(float(q_taps), 1.0);
    for (int q_i = 0; q_i < 32; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = float(q_i) / max(float(q_taps - 1), 1.0);
        vec2 q_f = pt_flow(q_pos);
        q_pos -= normalize(q_f + vec2(0.0001)) * q_step
               * (0.35 + flowStrength / max(streakLength, 1.0));
        vec2 q_suv = pt_wrap(fx_uv(mix(q_px, q_pos, 0.35 + viscosity * 0.006)));
        float q_w = mix(1.0, 1.0 - q_t, streakFade * 0.01)
                  * (1.0 - abs(q_t - 0.5) * edgeSoftness * 0.004);
        q_acc += fx_src(q_suv) * q_w; q_wsum += q_w;
    }
    vec4 q_res = q_acc / max(q_wsum, 1e-5);
    if (chromatic > 0.05) {
        vec2 q_co = fx_uv(fx_dir(flowAngle) * chromatic);
        q_res.r = fx_src(pt_wrap(uv + q_co)).r;
        q_res.b = fx_src(pt_wrap(uv - q_co)).b;
    }
    vec4 q_st = fx_straight(q_res);
    vec3 q_rgb = q_st.rgb;
    float q_foam_n = fx_fbm(q_px / max(rippleScale * 0.6, 1.0)
                            - fx_dir(flowAngle) * aurea.time.x * speed * 0.02
                            + seed * 0.83, 3);
    float q_foam = smoothstep(foamThreshold * 0.01,
                              foamThreshold * 0.01 + 0.22,
                              q_foam_n * 0.75 + fx_luma(q_rgb) * 0.45)
                 * foamAmount * 0.01 * q_st.a;
    q_rgb = mix(q_rgb, fx_lin(foamColor.rgb), clamp(q_foam, 0.0, 1.0));
    float q_spec = pow(clamp(fx_noise(q_px / max(rippleScale * 0.35, 1.0)
                                      + aurea.time.x * 0.8), 0.0, 1.0), 6.0);
    q_rgb += vec3(0.9, 0.96, 1.0) * q_spec * specularAmount * 0.01 * q_st.a;
    q_rgb *= 1.0 - depthDarkening * 0.006
           * (1.0 - clamp(fx_luma(q_rgb), 0.0, 1.0));
    q_res = fx_out(vec4(q_rgb, q_st.a));
    vec4 q_src = fx_src(uv);
    return q_res;
}
"""],
    margin=320)

# ---------------------------------------------------------------- RekaGrid
add(
    "reka-grid", "RekaGrid", "Irrealix Stylize",
    "River-like grid lines flowing over the image: a warped line grid with "
    "nodes, dash flow, line colour from the layer and a soft glow.",
    [F("gridSpacing", "Grid Spacing (px)", 64, 8, 500),
     F("lineWidth", "Line Width (px)", 3, 0.5, 40),
     C("lineColor", "Line Colour", "#7FE7FF"),
     F("lineOpacity", "Line Opacity (%)", 85, 0, 100),
     B("colorFromLayer", "Line Colour From Layer"),
     F("flowDistortion", "Flow Distortion (px)", 38, 0, 300),
     F("flowScale", "Flow Scale (px)", 260, 20, 1500),
     F("flowSpeed", "Flow Speed", 18, -200, 200),
     A("flowDirection", "Flow Direction", 90),
     F("dashLength", "Dash Length (px)", 0, 0, 300),
     F("dashGap", "Dash Gap (%)", 40, 0, 90),
     F("nodeSize", "Node Size (px)", 5, 0, 60),
     C("nodeColor", "Node Colour", "#FFFFFF"),
     F("nodeOpacity", "Node Opacity (%)", 70, 0, 100),
     E("gridStyle", "Grid Style", ["Square", "Diagonal", "Hex Offset", "Radial"], 0),
     F("rotation", "Grid Rotation (deg)", 0, -180, 180),
     Pt("center", "Grid Centre", [0.5, 0.5]),
     E("blendMode", "Blend Mode", BLEND, 3),
     F("backgroundDim", "Background Dim (%)", 18, 0, 100),
     F("secondaryGrid", "Secondary Grid Ratio", 0, 0, 8),
     F("secondaryOpacity", "Secondary Grid Opacity (%)", 35, 0, 100),
     F("linePulse", "Line Pulse (%)", 18, 0, 100),
     F("pulseSpeed", "Pulse Speed", 30, 0, 200),
     F("lineTaper", "Line Distance Taper (%)", 15, 0, 100),
     F("cellFill", "Cell Fill Amount (%)", 0, 0, 100),
     C("cellFillColor", "Cell Fill Colour", "#0B2A3F"),
     F("particleAmount", "Flow Particles (%)", 25, 0, 100),
     F("particleSize", "Flow Particle Size (px)", 3.5, 0.5, 24),
     F("nodePulse", "Node Pulse (%)", 20, 0, 100),
     I("seed", "Random Seed", 6, 0, 100000)],
    [preset("Neon River Grid", lineColor="#00F5FF", glowAmount=110,
            backgroundDim=45, flowDistortion=55),
     preset("Blueprint", lineColor="#BFE3FF", gridSpacing=40, lineWidth=1.5,
            backgroundDim=65, blendMode=0, nodeOpacity=0),
     preset("Golden Streams", lineColor="#FFC95C", nodeColor="#FFF3D6",
            flowSpeed=35, dashLength=70, glowTint="#FFC95C"),
     preset("Hex Flow", gridStyle=2, gridSpacing=72, flowDistortion=30),
     preset("Radial Rivers", gridStyle=3, gridSpacing=56, flowDistortion=45),
     preset("Subtle Overlay", lineOpacity=35, glowAmount=15, backgroundDim=0,
            lineWidth=2),
     preset("Layer Coloured Lines", colorFromLayer=True, lineWidth=5,
            backgroundDim=55),
     preset("Double Grid Circuit", secondaryGrid=4, secondaryOpacity=55,
            lineColor="#2EE6A8", nodeColor="#D8FFF2", backgroundDim=58,
            glowAmount=85),
     preset("Pulsing Energy Rivers", linePulse=90, pulseSpeed=55,
            particleAmount=85, particleSize=5, flowSpeed=42, glowAmount=105),
     preset("Filled Cell Map", cellFill=72, cellFillColor="#123B5F",
            lineOpacity=95, backgroundDim=25, gridSpacing=78),
     preset("Centre-Faded Grid", lineTaper=92, gridStyle=3, nodePulse=80,
            lineColor="#FFD166", glowTint="#FFD166"),
     preset("Particle Stream Only", particleAmount=100, particleSize=6,
            lineOpacity=18, nodeOpacity=25, flowSpeed=60, backgroundDim=40),
     preset("Fine Engineering Grid", secondaryGrid=5, secondaryOpacity=30,
            gridSpacing=90, lineWidth=1.6, blendMode=0, backgroundDim=70,
            lineColor="#CFE8FF", glowAmount=12)],
    [r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_px = fx_px(uv);
    vec2 q_c = fx_px(center);
    vec2 q_t = aurea.time.x * flowSpeed * fx_dir(flowDirection);
    vec2 q_dom = (q_px - q_t) / max(flowScale, 1.0) + seed * 0.41;
    vec2 q_warp = (vec2(fx_fbm(q_dom, 3), fx_fbm(q_dom + 61.3, 3)) - 0.5)
                * flowDistortion * 2.0;
    vec2 q_p = fx_rot(q_px - q_c + q_warp, rotation * 0.0174533);
    int q_style = int(floor(gridStyle + 0.5));
    vec2 q_g;
    if (q_style == 1) q_g = fx_rot(q_p, 0.7853981);
    else if (q_style == 3) q_g = vec2(atan(q_p.y, q_p.x) * gridSpacing * 1.6,
                                      length(q_p));
    else q_g = q_p;
    if (q_style == 2) {
        float q_row = floor(q_g.y / (gridSpacing * 0.866));
        q_g.x += mod(q_row, 2.0) * gridSpacing * 0.5;
    }
    vec2 q_cell = abs(fract(q_g / max(gridSpacing, 1.0)) - 0.5) * gridSpacing;
    float q_line_d = min(q_cell.x, q_cell.y);
    float q_dline = gridSpacing * 0.5 - max(q_cell.x, q_cell.y);
    float q_line = smoothstep(lineWidth * 0.5 + 1.0, max(lineWidth * 0.5 - 0.5, 0.0), q_dline);
    if (dashLength > 1.0) {
        float q_along = q_cell.x < q_cell.y ? q_g.y : q_g.x;
        float q_dash = fract((q_along - aurea.time.x * flowSpeed * 2.0) / dashLength);
        q_line *= step(q_dash, 1.0 - dashGap * 0.01);
    }
    vec2 q_nf = fract(q_g / max(gridSpacing, 1.0));
    vec2 q_node_d = min(q_nf, 1.0 - q_nf) * gridSpacing;
    float q_node = smoothstep(nodeSize + 1.0, max(nodeSize - 1.0, 0.0),
                              length(q_node_d)) * nodeOpacity * 0.01
                 * (1.0 + nodePulse * 0.006
                    * sin(aurea.time.x * pulseSpeed * 0.08
                          + length(q_g) * 0.02));
    float q_line2 = 0.0;
    if (secondaryGrid > 0.5) {
        float q_sp2 = max(gridSpacing / secondaryGrid, 2.0);
        vec2 q_cell2 = abs(fract(q_g / q_sp2) - 0.5) * q_sp2;
        float q_d2 = q_sp2 * 0.5 - max(q_cell2.x, q_cell2.y);
        q_line2 = smoothstep(lineWidth * 0.32 + 0.8, 0.0, q_d2)
                * secondaryOpacity * 0.01;
    }
    float q_pulse = 1.0 + linePulse * 0.006
                  * sin(aurea.time.x * pulseSpeed * 0.07 - length(q_p) * 0.018);
    float q_taper = mix(1.0, exp(-length(q_p)
                        / max(aurea.layer.x * 0.55, 1.0)), lineTaper * 0.01);
    q_line *= q_pulse * q_taper;
    q_line2 *= q_taper;
    // Particles travelling along the horizontal grid lines.
    float q_part = 0.0;
    if (particleAmount > 0.5) {
        vec2 q_gid = floor(q_g / max(gridSpacing, 1.0));
        vec2 q_ph = fx_hash2(q_gid + seed * 1.57);
        float q_travel = fract(q_ph.x + aurea.time.x * flowSpeed * 0.004
                               * (0.5 + q_ph.y));
        vec2 q_pp = vec2(q_travel * gridSpacing, 0.0);
        vec2 q_local2 = vec2(fract(q_g.x / max(gridSpacing, 1.0)) * gridSpacing,
                             min(q_nf.y, 1.0 - q_nf.y) * gridSpacing);
        q_part = exp(-dot(q_local2 - q_pp, q_local2 - q_pp)
                     / max(particleSize * particleSize, 0.1))
               * particleAmount * 0.01 * step(q_ph.y, 0.75);
    }
    vec4 q_src = fx_src(uv);
    vec4 q_st = fx_straight(q_src);
    vec3 q_bg = q_st.rgb * (1.0 - backgroundDim * 0.01);
    q_bg = mix(q_bg, fx_lin(cellFillColor.rgb),
               cellFill * 0.01 * (1.0 - clamp(q_line, 0.0, 1.0)));
    vec3 q_lc = colorFromLayer > 0.5
        ? fx_straight(fx_src(fx_uv(q_px + q_warp))).rgb * 1.6
        : fx_lin(lineColor.rgb);
    vec3 q_lines = q_lc * (q_line * lineOpacity * 0.01 + q_line2 + q_part)
                 + fx_lin(nodeColor.rgb) * q_node;
    vec3 q_rgb = fx_blend(q_bg, q_bg + q_lines, blendMode);
    if (int(floor(blendMode + 0.5)) == 0) q_rgb = mix(q_bg, q_lc, q_line * lineOpacity * 0.01)
                                              + fx_lin(nodeColor.rgb) * q_node;
    float q_a = max(q_st.a, clamp(q_line + q_line2 + q_part + q_node, 0.0, 1.0)
                    * fx_inlayer(uv));
    vec4 q_res = fx_out(vec4(q_rgb, q_a));
    return q_res;
}
"""],
    margin=224)

# ---------------------------------------------------------------- Stretch
add(
    "stretch", "Stretch", "Irrealix Distort",
    "Directional pixel stretch and smear with luma thresholding, falloff "
    "shaping, repeat or mirror edges and optional two-sided stretching.",
    [A("angle", "Stretch Angle", 90),
     F("stretchLength", "Stretch Length (px)", 160, 0, 1200),
     F("falloff", "Falloff (%)", 55, 0, 100),
     F("falloffCurve", "Falloff Curve", 1.6, 0.2, 5),
     F("threshold", "Luma Threshold (%)", 35, 0, 100),
     F("thresholdSoftness", "Threshold Softness (%)", 25, 0, 100),
     B("invertThreshold", "Invert Threshold"),
     I("taps", "Stretch Quality", 20, 1, 48),
     E("edgeMode", "Edge Mode", ["Clamp", "Mirror", "Repeat", "Transparent"], 1),
     B("twoSided", "Two-Sided Stretch"),
     F("centerBias", "Centre Bias (%)", 50, 0, 100),
     F("smearBlur", "Smear Blur (px)", 6, 0, 60),
     F("chromatic", "Chromatic Split (px)", 3, 0, 60),
     F("noiseBreakup", "Noise Breakup (%)", 18, 0, 100),
     F("noiseScale", "Noise Scale (px)", 60, 5, 600),
     F("speed", "Animated Length Speed", 0, -200, 200),
     E("thresholdMode", "Threshold Source",
       ["Luminance", "Saturation", "Alpha", "Red Channel"], 0),
     F("startOffset", "Start Offset (px)", 0, -600, 600),
     F("lengthVariation", "Length Variation (%)", 30, 0, 100),
     F("colorizeAmount", "Streak Colourise (%)", 0, 0, 100),
     C("colorizeColor", "Streak Colour", "#FFB35C"),
     F("fadeEnds", "Fade Streak Ends (%)", 35, 0, 100),
     F("spreadAngle", "Direction Spread (deg)", 0, 0, 90),
     F("channelDelay", "Channel Length Delay (%)", 25, 0, 100),
     Pt("maskCenter", "Mask Centre", [0.5, 0.5]),
     F("maskRadius", "Mask Radius (%)", 100, 5, 150),
     F("maskSoftness", "Mask Softness (%)", 40, 0, 100),
     I("seed", "Random Seed", 8, 0, 100000)],
    [preset("Long Smear", stretchLength=420, falloff=35, taps=32),
     preset("Light Streaks", threshold=65, stretchLength=520, chromatic=8,
            gradeSaturation=130),
     preset("Dark Trails", invertThreshold=True, threshold=30, stretchLength=300),
     preset("Vertical Drip", angle=180, stretchLength=380, noiseBreakup=35),
     preset("Mirror Kaleido Stretch", edgeMode=1, twoSided=True, stretchLength=260),
     preset("Repeat Tiles", edgeMode=2, stretchLength=600, falloff=15),
     preset("Subtle Motion Blur", stretchLength=55, threshold=0, falloff=70,
            smearBlur=10),
     preset("Saturation Streaks", thresholdMode=1, threshold=38,
            stretchLength=460, chromatic=9, gradeSaturation=140),
     preset("Golden Hour Trails", colorizeAmount=72, colorizeColor="#FF9A3C",
            threshold=55, stretchLength=520, glowAmount=90,
            glowTint="#FF9A3C"),
     preset("Alpha Silhouette Smear", thresholdMode=2, threshold=30,
            stretchLength=380, edgeMode=3, fadeEnds=65),
     preset("Fan Spread Burst", spreadAngle=42, twoSided=True,
            stretchLength=340, lengthVariation=75, noiseBreakup=45),
     preset("Spotlight Mask Stretch", maskRadius=42, maskSoftness=55,
            stretchLength=420, threshold=45, vignetteAmount=40),
     preset("Offset Ghost Trail", startOffset=180, stretchLength=300,
            channelDelay=85, chromatic=12, blendOriginal=30)],
    [r"""
vec2 st_wrap(vec2 q_uv) {
    int q_m = int(floor(edgeMode + 0.5));
    vec2 q_l = aurea_layer_uv(q_uv);
    if (q_m == 0) q_l = clamp(q_l, vec2(0.001), vec2(0.999));
    else if (q_m == 1) q_l = 1.0 - abs(1.0 - mod(q_l, 2.0));
    else if (q_m == 2) q_l = fract(q_l);
    else return q_uv;
    return aurea_uv_from_layer(q_l);
}
vec4 aurea_main(vec2 uv) {
    vec2 q_px = fx_px(uv);
    vec2 q_dir = fx_dir(angle);
    vec2 q_side0 = vec2(-q_dir.y, q_dir.x);
    float q_var = fx_noise(vec2(dot(q_px, q_side0) / max(noiseScale, 1.0), seed));
    q_dir = fx_rot(q_dir, (q_var - 0.5) * spreadAngle * 0.0174533);
    float q_len = stretchLength * (1.0 + (q_var - 0.5) * lengthVariation * 0.016)
                * (1.0 + 0.25 * sin(aurea.time.x * speed * 0.05))
                * (0.7 + 0.6 * fx_noise(q_px / max(noiseScale, 1.0) + seed)
                       * noiseBreakup * 0.01 + (1.0 - noiseBreakup * 0.01) * 0.3);
    int q_taps = int(taps + 0.5);
    vec4 q_acc = vec4(0.0); float q_wsum = 0.0;
    for (int q_i = 0; q_i < 48; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = float(q_i) / max(float(q_taps - 1), 1.0);
        float q_s = twoSided > 0.5 ? (q_t - centerBias * 0.01) * 2.0
                                   : q_t - centerBias * 0.01 * 0.0;
        vec2 q_pos = q_px - q_dir * (q_s * q_len + startOffset);
        vec2 q_side = vec2(-q_dir.y, q_dir.x);
        vec4 q_c = fx_src(st_wrap(fx_uv(q_pos)));
        if (smearBlur > 0.5) {
            q_c = (q_c + fx_src(st_wrap(fx_uv(q_pos + q_side * smearBlur)))
                       + fx_src(st_wrap(fx_uv(q_pos - q_side * smearBlur)))) / 3.0;
        }
        vec4 q_cst = fx_straight(q_c);
        int q_tm = int(floor(thresholdMode + 0.5));
        float q_l = q_tm == 1 ? fx_rgb2hsv(max(q_cst.rgb, vec3(0.0))).y
                  : q_tm == 2 ? q_cst.a
                  : q_tm == 3 ? clamp(q_cst.r, 0.0, 1.0)
                  : fx_luma(q_cst.rgb);
        float q_thr = smoothstep(threshold * 0.01 - thresholdSoftness * 0.005,
                                 threshold * 0.01 + thresholdSoftness * 0.005, q_l);
        if (invertThreshold > 0.5) q_thr = 1.0 - q_thr;
        if (threshold < 0.5 && invertThreshold < 0.5) q_thr = 1.0;
        float q_w = pow(1.0 - abs(q_t - (twoSided > 0.5 ? centerBias * 0.01 : 0.0)),
                        falloffCurve) ;
        q_w = mix(1.0, q_w, falloff * 0.01) * mix(0.15, 1.0, q_thr);
        q_w *= mix(1.0, smoothstep(0.0, 0.35, q_t) * smoothstep(1.0, 0.65, q_t),
                   fadeEnds * 0.01);
        q_acc += q_c * q_w; q_wsum += q_w;
    }
    vec4 q_res = q_acc / max(q_wsum, 1e-5);
    if (chromatic > 0.05) {
        vec2 q_co = fx_uv(q_dir * chromatic);
        q_res.r = fx_src(st_wrap(uv + q_co * (1.0 + channelDelay * 0.02))).r;
        q_res.b = fx_src(st_wrap(uv - q_co * (1.0 + channelDelay * 0.01))).b;
    }
    vec4 q_st = fx_straight(q_res);
    vec3 q_rgb = mix(q_st.rgb, fx_lin(colorizeColor.rgb)
                     * (0.25 + fx_luma(q_st.rgb)), colorizeAmount * 0.01);
    q_res = fx_out(vec4(q_rgb, q_st.a));
    vec4 q_src = fx_src(uv);
    if (maskRadius < 149.0) {
        float q_md = length(aurea_layer_uv(uv) - aurea_layer_uv(fx_uv(fx_px(maskCenter))))
                   / max(maskRadius * 0.01, 0.01);
        float q_mask = smoothstep(1.0, 1.0 - maskSoftness * 0.012, q_md);
        q_res = mix(q_src, q_res, q_mask);
    }
    return q_res;
}
"""],
    margin=512)

# ---------------------------------------------------------------- Volna
add(
    "volna", "Volna", "Irrealix Distort",
    "Wave distortion with sine, triangle, square, radial and ripple waves, "
    "a secondary wave, distance damping and chromatic fringing.",
    [E("waveType", "Wave Type",
       ["Sine", "Triangle", "Square (Soft)", "Radial", "Ripple", "Sawtooth"], 0),
     F("amplitude", "Amplitude (px)", 26, 0, 300),
     F("wavelength", "Wavelength (px)", 150, 8, 1200),
     F("speed", "Wave Speed", 45, -400, 400),
     A("direction", "Wave Direction", 90),
     F("phase", "Phase (%)", 0, 0, 100),
     Pt("center", "Wave Centre", [0.5, 0.5]),
     F("secondaryAmount", "Secondary Wave (%)", 40, 0, 200),
     F("secondaryScale", "Secondary Wavelength (%)", 45, 5, 300),
     A("secondaryDirection", "Secondary Direction", 0),
     F("damping", "Distance Damping (%)", 25, 0, 100),
     F("dampingRadius", "Damping Radius (px)", 420, 20, 3000),
     F("sharpness", "Wave Sharpness (%)", 30, 0, 100),
     F("noiseWarp", "Noise Warp (px)", 10, 0, 200),
     F("noiseScale", "Noise Scale (px)", 200, 20, 1200),
     F("chromatic", "Chromatic Split (px)", 2, 0, 40),
     E("edges", "Edges", ["Transparent", "Extend", "Wrap"], 1),
     F("tertiaryAmount", "Tertiary Wave (%)", 22, 0, 200),
     F("tertiaryScale", "Tertiary Wavelength (%)", 28, 5, 300),
     F("causticsAmount", "Caustics Amount (%)", 14, 0, 100),
     F("crestAmount", "Wave Crest Highlight (%)", 16, 0, 100),
     C("crestColor", "Crest Colour", "#DFF6FF"),
     F("balanceXY", "Horizontal / Vertical Balance", 50, 0, 100),
     F("timeOffset", "Time Offset (s)", 0, -30, 30),
     F("rotationDrift", "Direction Drift (deg/s)", 0, -90, 90),
     E("maskMode", "Wave Mask", ["None", "Luminance", "Alpha", "Radial"], 0),
     F("maskThreshold", "Mask Threshold (%)", 45, 0, 100),
     I("seed", "Random Seed", 2, 0, 100000)],
    [preset("Ocean Swell", amplitude=34, wavelength=260, speed=30,
            secondaryAmount=55),
     preset("Heat Haze", amplitude=7, wavelength=70, speed=90, noiseWarp=22),
     preset("Pond Ripple", waveType=4, amplitude=18, wavelength=90,
            damping=65, dampingRadius=500),
     preset("Glitch Square Wave", waveType=2, amplitude=42, wavelength=110,
            sharpness=85, chromatic=7),
     preset("Sawtooth Slice", waveType=5, amplitude=55, wavelength=180,
            sharpness=60),
     preset("Radial Pulse", waveType=3, amplitude=40, wavelength=200,
            speed=70, damping=40),
     preset("Gentle Wobble", amplitude=9, wavelength=320, speed=22,
            secondaryAmount=25, chromatic=0),
     preset("Sunlit Caustic Water", causticsAmount=85, crestAmount=55,
            amplitude=16, wavelength=110, speed=55, glowAmount=60),
     preset("Foam Crest Surf", crestAmount=95, crestColor="#FFFFFF",
            waveType=1, amplitude=38, wavelength=230, sharpness=55),
     preset("Triple Wave Interference", tertiaryAmount=110, tertiaryScale=36,
            secondaryAmount=85, amplitude=30, wavelength=170),
     preset("Rotating Ripple Field", waveType=4, rotationDrift=14,
            amplitude=22, wavelength=95, damping=55, causticsAmount=45),
     preset("Luma-Masked Heat Wave", maskMode=1, maskThreshold=48,
            amplitude=13, wavelength=80, speed=110, noiseWarp=30),
     preset("Vertical Waterfall Wave", balanceXY=12, direction=180,
            amplitude=44, wavelength=140, crestAmount=40, chromatic=5)],
    [r"""
float vl_wave(float q_x, int q_type) {
    float q_s = sin(q_x);
    if (q_type == 1) return asin(clamp(q_s, -1.0, 1.0)) * 0.63662;
    if (q_type == 2) return tanh(q_s * (1.5 + sharpness * 0.12));
    if (q_type == 5) return fract(q_x / 6.2831853) * 2.0 - 1.0;
    return q_s;
}
vec2 vl_wrap(vec2 q_uv) {
    int q_m = int(floor(edges + 0.5));
    if (q_m == 2) return aurea_uv_from_layer(fract(aurea_layer_uv(q_uv)));
    if (q_m == 1) return aurea_uv_from_layer(
        clamp(aurea_layer_uv(q_uv), vec2(0.001), vec2(0.999)));
    return q_uv;
}
vec4 aurea_main(vec2 uv) {
    vec2 q_px = fx_px(uv);
    vec2 q_c = fx_px(center);
    vec2 q_dir = fx_dir(direction + aurea.time.x * rotationDrift * 0.0174533);
    vec2 q_perp = vec2(-q_dir.y, q_dir.x);
    int q_type = int(floor(waveType + 0.5));
    float q_t = (aurea.time.x + timeOffset) * speed / max(wavelength, 1.0)
              * 6.2831853 + phase * 0.0628319;
    float q_dist = length(q_px - q_c);
    float q_damp = 1.0 - damping * 0.01
                 * smoothstep(0.0, max(dampingRadius, 1.0), q_dist);
    vec2 q_off;
    if (q_type == 3 || q_type == 4) {
        vec2 q_rad = q_dist > 0.5 ? (q_px - q_c) / q_dist : vec2(1.0, 0.0);
        float q_w = vl_wave(q_dist / max(wavelength, 1.0) * 6.2831853 - q_t,
                            q_type == 4 ? 0 : 1);
        float q_env = q_type == 4
            ? exp(-q_dist / max(dampingRadius, 1.0)) : 1.0;
        q_off = q_rad * q_w * amplitude * q_env;
    } else {
        float q_along = dot(q_px - q_c, q_dir);
        float q_w = vl_wave(q_along / max(wavelength, 1.0) * 6.2831853 - q_t, q_type);
        q_w = sign(q_w) * pow(abs(q_w), 1.0 - sharpness * 0.006);
        q_off = q_perp * q_w * amplitude;
        vec2 q_dir2 = fx_dir(secondaryDirection);
        float q_w2 = sin(dot(q_px - q_c, q_dir2)
                         / max(wavelength * secondaryScale * 0.01, 1.0) * 6.2831853
                         - q_t * 1.37);
        q_off += vec2(-q_dir2.y, q_dir2.x) * q_w2 * amplitude
               * secondaryAmount * 0.01;
        float q_w3 = sin(dot(q_px - q_c, q_perp)
                         / max(wavelength * tertiaryScale * 0.01, 1.0) * 6.2831853
                         + q_t * 2.13);
        q_off += q_dir * q_w3 * amplitude * tertiaryAmount * 0.01;
    }
    q_off = vec2(q_off.x * balanceXY * 0.02,
                 q_off.y * (100.0 - balanceXY) * 0.02);
    q_off *= q_damp;
    q_off += (vec2(fx_noise(q_px / max(noiseScale, 1.0) + seed),
                   fx_noise(q_px / max(noiseScale, 1.0) + 43.9 + seed)) - 0.5)
             * noiseWarp * 2.0;
    vec4 q_res = fx_src(vl_wrap(fx_uv(q_px + q_off)));
    if (chromatic > 0.05) {
        vec2 q_co = fx_uv(q_perp * chromatic);
        q_res.r = fx_src(vl_wrap(fx_uv(q_px + q_off) + q_co)).r;
        q_res.b = fx_src(vl_wrap(fx_uv(q_px + q_off) - q_co)).b;
    }
    vec4 q_src = fx_src(uv);
    vec4 q_rst = fx_straight(q_res);
    float q_crest = smoothstep(amplitude * 0.45, max(amplitude, 1.0),
                               length(q_off)) * crestAmount * 0.01;
    q_rst.rgb = mix(q_rst.rgb, fx_lin(crestColor.rgb),
                    clamp(q_crest, 0.0, 1.0) * q_rst.a);
    float q_caustic = pow(clamp(fx_fbm(q_px / max(wavelength * 0.32, 1.0)
                                       + vec2(aurea.time.x * speed * 0.004,
                                              -aurea.time.x * speed * 0.003)
                                       + seed, 3), 0.0, 1.0), 3.0);
    q_rst.rgb += vec3(0.85, 0.95, 1.0) * q_caustic * causticsAmount * 0.008
               * q_rst.a;
    q_res = fx_out(q_rst);
    int q_mm = int(floor(maskMode + 0.5));
    if (q_mm > 0) {
        float q_mv = q_mm == 1 ? fx_luma(fx_straight(q_src).rgb)
                   : q_mm == 2 ? q_src.a
                   : 1.0 - clamp(length(aurea_layer_uv(uv) - 0.5) * 1.8, 0.0, 1.0);
        float q_mask = smoothstep(maskThreshold * 0.01 - 0.12,
                                  maskThreshold * 0.01 + 0.12, q_mv);
        q_res = mix(q_src, q_res, q_mask);
    }
    return q_res;
}
"""],
    margin=256)


def main():
    for p in PLUGINS:
        folder = os.path.join(ROOT, "plugins", p["slug"])
        os.makedirs(folder, exist_ok=True)
        # App rejects empty preset sets: list all defaults explicitly.
        for _pr in p["manifest"].get("presets", []):
            if not _pr.get("set"):
                _pr["set"] = {_p["id"]: _p["default"] for _p in p["manifest"]["params"]
                              if _p["type"] not in ("curve", "gradient", "layerImage", "layer")
                              and "default" in _p}
        with open(os.path.join(folder, "plugin.json"), "w") as fh:
            json.dump(p["manifest"], fh, indent=2, ensure_ascii=False)
            fh.write("\n")
        for n, shader in enumerate(p["shaders"], 1):
            with open(os.path.join(folder, f"pass{n}.frag"), "w") as fh:
                fh.write(SHARED + shader.strip() + "\n")
        print(p["slug"], len(p["manifest"]["params"]), "params,",
              len(p["manifest"]["presets"]), "presets,",
              len(p["shaders"]), "pass(es)")


if __name__ == "__main__":
    main()
