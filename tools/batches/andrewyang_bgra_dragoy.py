#!/usr/bin/env python3
"""Generator: AndrewYang (YY_*), BGRA Entertainment, Dragoy batches.

Independent from-scratch AUREA counterparts, quality pass: 40-65 functional
params and 12+ presets per effect, multi-pass glow where it fits, plus a
shared pro finish section (colour correction, grain, vignette, blend/mix)
on every effect. Run from anywhere:
    python3 tools/batches/andrewyang_bgra_dragoy.py
Writes plugins/<slug>/{plugin.json,passN.frag} with tools/shared.glsl
prepended to every pass.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SHARED = (ROOT / "tools" / "shared.glsl").read_text()

BLEND = ["Normal", "Add", "Multiply", "Screen", "Overlay", "Soft Light",
         "Hard Light", "Darken", "Lighten", "Difference", "Exclusion", "Subtract"]


def F(pid, label, default, lo, hi):
    return {"id": pid, "type": "float", "label": label, "default": default, "min": lo, "max": hi}


def I(pid, label, default, lo, hi):
    return {"id": pid, "type": "int", "label": label, "default": default, "min": lo, "max": hi}


def B(pid, label, default=False):
    return {"id": pid, "type": "bool", "label": label, "default": default}


def E(pid, label, options, default=0):
    return {"id": pid, "type": "enum", "label": label, "options": options, "default": default}


def C(pid, label, default):
    return {"id": pid, "type": "color", "label": label, "default": default}


def P(pid, label, default):
    return {"id": pid, "type": "point", "label": label, "default": default}


def A(pid, label, default=0):
    return {"id": pid, "type": "angle", "label": label, "default": default, "min": -360, "max": 360}


def G(pid, label):
    return {"id": pid, "type": "gradient", "label": label}


def CURVE(pid, label):
    return {"id": pid, "type": "curve", "label": label}


def preset(pid, name, values=None):
    return {"id": pid, "name": name, "set": values or {}}


def finish_params():
    """Shared pro finish section appended to every effect (19 params)."""
    return [
        F("ccHue", "Finish Hue Shift (deg)", 0, -180, 180),
        F("ccSaturation", "Finish Saturation (%)", 100, 0, 250),
        F("ccBrightness", "Finish Brightness (%)", 100, 0, 250),
        F("ccContrast", "Finish Contrast (%)", 100, 0, 250),
        F("ccGamma", "Finish Gamma", 1, 0.2, 3),
        F("ccTemperature", "Finish Temperature", 0, -100, 100),
        F("ccTint", "Finish Tint (G/M)", 0, -100, 100),
        F("ccLift", "Finish Lift (%)", 0, -50, 50),
        F("ccGain", "Finish Gain (%)", 100, 0, 250),
        F("grainAmount", "Grain Amount (%)", 0, 0, 100),
        F("grainSize", "Grain Size (px)", 1.5, 0.5, 8),
        B("grainAnimated", "Animated Grain", True),
        F("vignetteAmount", "Vignette Amount (%)", 0, 0, 100),
        F("vignetteRadius", "Vignette Radius (%)", 72, 10, 150),
        F("vignetteSoftness", "Vignette Softness (%)", 45, 1, 100),
        C("vignetteColor", "Vignette Color", "#000000"),
        E("blendMode", "Blend Mode", BLEND),
        F("amount", "Amount / Mix With Original (%)", 100, 0, 100),
        I("seed", "Random Seed", 0, 0, 100000),
    ]


def glow_params(default_amount=0, default_radius=36):
    return [
        F("glowAmount", "Glow Amount (%)", default_amount, 0, 300),
        F("glowRadius", "Glow Radius (px)", default_radius, 0, 220),
        F("glowThreshold", "Glow Threshold (%)", 22, 0, 95),
        F("glowSoftness", "Glow Softness (%)", 45, 1, 100),
        C("glowColor", "Glow Tint Color", "#FFFFFF"),
        F("glowTint", "Glow Tint Amount (%)", 0, 0, 100),
    ]


# GLSL for the finish section; uses finish_params() + seed. Final pass only.
FINISH_GLSL = r"""
vec3 yy_finish(vec3 rgb, vec2 uv) {
    if (abs(ccHue) > 0.01) {
        vec3 hsv = fx_rgb2hsv(fx_srgb(rgb));
        hsv.x = fract(hsv.x + ccHue / 360.0);
        rgb = fx_lin(fx_hsv2rgb(hsv));
    }
    rgb *= vec3(1.0 + ccTemperature * 0.003, 1.0 - ccTint * 0.002,
                1.0 - ccTemperature * 0.003);
    rgb.r *= 1.0 + ccTint * 0.001;
    rgb.b *= 1.0 + ccTint * 0.001;
    rgb = rgb * (ccGain * 0.01) + (ccLift * 0.01) * (1.0 - clamp(rgb, 0.0, 1.0));
    rgb = pow(max(rgb, vec3(0.0)), vec3(ccGamma));
    float lum = fx_luma(rgb);
    rgb = mix(vec3(lum), rgb, ccSaturation * 0.01);
    rgb = ((rgb - 0.5) * (ccContrast * 0.01) + 0.5) * (ccBrightness * 0.01);
    if (vignetteAmount > 0.01) {
        vec2 luv = aurea_layer_uv(uv);
        float d = length((luv - 0.5) * vec2(1.0, aurea.region.w / max(aurea.region.z, 1.0)));
        float vig = smoothstep(vignetteRadius * 0.01,
                               vignetteRadius * 0.01 + vignetteSoftness * 0.01, d);
        rgb = mix(rgb, vignetteColor.rgb, vig * vignetteAmount * 0.01);
    }
    if (grainAmount > 0.01) {
        vec2 gp = floor(fx_px(uv) / max(grainSize, 0.5));
        float gt = grainAnimated > 0.5 ? floor(aurea.time.x * 24.0) : 0.0;
        float gn = fx_hash(gp + vec2(float(seed) * 0.37, gt * 13.73)) - 0.5;
        float gn2 = fx_hash(gp * 1.71 + vec2(gt * 7.31, float(seed) * 0.53)) - 0.5;
        rgb += vec3(gn, gn2, gn * 0.6 + gn2 * 0.4) * grainAmount * 0.0035;
    }
    return max(rgb, vec3(0.0));
}
"""

# Pass 2 (scaled): thresholded glow source, blurred.
GLOW_PASS = r"""
vec4 aurea_main(vec2 uv) {
    vec4 blurred = fx_blur_tex(fxa, uv, glowRadius, 32);
    return fx_bright(blurred, glowThreshold * 0.01, glowSoftness * 0.01);
}
"""

# Final pass for glow plugins: fxa = effect, fxb = glow. Finish + blend + mix.
GLOW_FINAL = FINISH_GLSL + r"""
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_straight(fx_src(uv));
    vec4 top = fx_straight(textureLod(fxa, uv, 0.0));
    vec4 glow = textureLod(fxb, uv, 0.0);
    vec3 glowRgb = mix(glow.rgb, glowColor.rgb * fx_luma(glow.rgb) * 1.6,
                       glowTint * 0.01);
    top.rgb += glowRgb * (glowAmount * 0.01);
    top.a = clamp(max(top.a, fx_luma(glow.rgb) * glowAmount * 0.006), 0.0, 1.0);
    top.rgb = yy_finish(top.rgb, uv);
    vec4 comp = fx_composite(top, src, blendMode);
    return fx_out(mix(src, comp, clamp(amount * 0.01, 0.0, 1.0)));
}
"""


def plugin(slug, vendor, vendor_slug, name, category, summary, params, presets,
           passes, margin):
    desc_en = (f"{summary} Independent counterpart of the {vendor} tool \"{name}\" "
               f"for AUREA, written from scratch. Not affiliated with or endorsed by {vendor}.")
    desc_pt = (f"{summary} Equivalente independente da ferramenta \"{name}\" da {vendor} "
               f"para o AUREA, escrito do zero. Sem vinculo com a {vendor}.")
    assert len(desc_en) <= 512 and len(desc_pt) <= 512, (slug, len(desc_en), len(desc_pt))
    assert len(category) <= 32, category
    assert 40 <= len(params) <= 65, (slug, len(params))
    assert len(presets) >= 12, (slug, len(presets))
    by_id = {}
    for p in params:
        assert p["id"] not in by_id, (slug, p["id"])
        assert len(p["label"]) <= 48, (slug, p["label"])
        by_id[p["id"]] = p
    for pr in presets:
        for pid, val in pr["set"].items():
            assert pid in by_id, (slug, pr["id"], pid)
            p = by_id[pid]
            if p["type"] in ("float", "int", "angle"):
                assert p["min"] <= val <= p["max"], (slug, pr["id"], pid, val)
            elif p["type"] == "enum":
                assert isinstance(val, int) and 0 <= val < len(p["options"]), (slug, pr["id"], pid)
            elif p["type"] == "bool":
                assert isinstance(val, bool), (slug, pr["id"], pid)
    manifest_passes = []
    shaders = {}
    for i, (body, scale) in enumerate(passes, start=1):
        fname = f"pass{i}.frag"
        shaders[fname] = body
        if len(passes) == 1:
            manifest_passes.append({"shader": fname})
        elif i == 1:
            manifest_passes.append({"shader": fname, "target": "fxa"})
        elif i < len(passes):
            entry = {"shader": fname, "target": "fxb", "scale": scale or 0.25,
                     "inputs": {"fxa": "fxa"}}
            manifest_passes.append(entry)
        else:
            manifest_passes.append({"shader": fname,
                                    "inputs": {"fxa": "fxa", "fxb": "fxb"}})
    manifest = {
        "aureaPlugin": 3.1,
        "id": f"community.{vendor_slug}.{slug}",
        "version": "1.0.0",
        "author": "aurea-plugins (independent implementation)",
        "name": {"en": name, "pt-BR": name},
        "description": {"en": desc_en, "pt-BR": desc_pt},
        "category": category,
        "kind": "shader",
        "params": params,
        "presets": presets,
        "passes": manifest_passes,
        "margin": margin,
    }
    return slug, manifest, shaders


PLUGINS = []

# ---------------------------------------------------------------- YY_Ramp
PLUGINS.append(plugin(
    "yy-ramp", "AndrewYang", "andrewyang", "YY_Ramp", "AndrewYang Generate",
    "Gradient ramp generator: linear, radial, conical, diamond and square ramps "
    "from dual custom gradients with repeat, banding, warp, dither, animation, "
    "glow and a full colour finish over the layer.",
    [
        G("rampGradient", "Gradient"),
        G("secondGradient", "Second Gradient"),
        F("gradientMix", "Second Gradient Mix (%)", 0, 0, 100),
        P("startPoint", "Start Point", [0.2, 0.5]),
        P("endPoint", "End Point", [0.8, 0.5]),
        E("rampShape", "Ramp Shape",
          ["Linear", "Radial", "Conical", "Diamond", "Square"]),
        E("repeatMode", "Repeat Mode", ["Clamp", "Repeat", "Mirror"]),
        F("repeatCount", "Repeat Count", 1, 1, 24),
        F("rampOffset", "Offset (%)", 0, -100, 100),
        F("midpoint", "Midpoint (%)", 50, 1, 99),
        F("rampGamma", "Ramp Gamma", 1, 0.2, 3),
        B("invertRamp", "Invert Ramp"),
        A("rampRotation", "Ramp Rotation", 0),
        F("aspectX", "Aspect X (%)", 100, 20, 400),
        F("aspectY", "Aspect Y (%)", 100, 20, 400),
        F("innerRadius", "Inner Radius (%)", 0, 0, 90),
        F("outerFade", "Outer Fade (%)", 0, 0, 100),
        I("bandSteps", "Band Steps (0 = Smooth)", 0, 0, 64),
        F("bandSoftness", "Band Softness (%)", 25, 0, 100),
        F("ditherAmount", "Dither Amount (%)", 35, 0, 100),
        E("ditherMode", "Dither Type", ["Hash", "Ordered", "Blue Noise", "None"]),
        F("noiseAmount", "Noise Amount (%)", 0, 0, 100),
        F("noiseScale", "Noise Scale (px)", 64, 4, 512),
        I("noiseDetail", "Noise Detail (Octaves)", 3, 1, 6),
        F("warpAmount", "Warp Amount (px)", 0, 0, 300),
        F("warpScale", "Warp Scale (px)", 160, 16, 900),
        F("warpSpeed", "Warp Speed", 0.15, 0, 3),
        F("animateSpeed", "Animate Speed (cycles/s)", 0, -2, 2),
        F("animatePhase", "Animate Phase (%)", 0, 0, 100),
        B("pingPong", "Ping-Pong Animation"),
        F("hueCycleSpeed", "Hue Cycle (deg/s)", 0, -180, 180),
        F("rampOpacity", "Ramp Opacity (%)", 100, 0, 100),
        B("alphaFromGradient", "Alpha From Gradient", True),
        B("respectLayerAlpha", "Respect Layer Alpha"),
        F("edgeFeather", "Edge Feather (px)", 0, 0, 300),
    ] + glow_params(0, 48) + finish_params(),
    [
        preset("default", "Default"),
        preset("sunset-radial", "Sunset Radial",
               {"rampShape": 1, "startPoint": [0.5, 0.65], "endPoint": [0.5, 0.05],
                "midpoint": 35, "ccSaturation": 125, "ccTemperature": 28,
                "vignetteAmount": 32}),
        preset("neon-bands", "Neon Bands",
               {"repeatMode": 1, "repeatCount": 6, "blendMode": 3,
                "ccSaturation": 145, "glowAmount": 70, "glowRadius": 60,
                "bandSteps": 12}),
        preset("conical-sweep", "Conical Sweep",
               {"rampShape": 2, "startPoint": [0.5, 0.5], "endPoint": [0.5, 0.1],
                "animateSpeed": 0.1, "repeatMode": 1, "repeatCount": 2}),
        preset("diamond-glow", "Diamond Glow",
               {"rampShape": 3, "startPoint": [0.5, 0.5], "endPoint": [0.9, 0.5],
                "blendMode": 3, "amount": 85, "glowAmount": 90, "outerFade": 35}),
        preset("subtle-overlay", "Subtle Overlay",
               {"blendMode": 4, "rampOpacity": 55, "ditherAmount": 60,
                "ccContrast": 92}),
        preset("mono-dither", "Mono Dither",
               {"ccSaturation": 0, "ditherAmount": 95, "ditherMode": 1,
                "noiseAmount": 25, "ccContrast": 122, "grainAmount": 18}),
        preset("mirror-waves", "Mirror Waves",
               {"repeatMode": 2, "repeatCount": 4, "noiseAmount": 15,
                "animateSpeed": 0.05, "warpAmount": 42, "warpSpeed": 0.3}),
        preset("square-portal", "Square Portal",
               {"rampShape": 4, "startPoint": [0.5, 0.5], "endPoint": [0.85, 0.5],
                "innerRadius": 28, "repeatMode": 2, "repeatCount": 3,
                "glowAmount": 55, "rampRotation": 18}),
        preset("dual-gradient", "Dual Gradient Blend",
               {"gradientMix": 55, "rampShape": 1, "startPoint": [0.3, 0.4],
                "endPoint": [0.75, 0.65], "noiseAmount": 22, "noiseScale": 220,
                "blendMode": 5}),
        preset("poster-bands", "Poster Bands",
               {"bandSteps": 6, "bandSoftness": 4, "ccSaturation": 130,
                "ccContrast": 118, "ditherAmount": 12}),
        preset("warped-aurora", "Warped Aurora",
               {"warpAmount": 130, "warpScale": 260, "warpSpeed": 0.22,
                "noiseAmount": 34, "noiseDetail": 5, "blendMode": 3,
                "hueCycleSpeed": 14, "glowAmount": 65, "amount": 88}),
        preset("film-grade-ramp", "Film Grade Ramp",
               {"blendMode": 4, "rampOpacity": 62, "ccTemperature": 18,
                "ccLift": 7, "ccGamma": 1.08, "grainAmount": 26,
                "vignetteAmount": 42, "vignetteSoftness": 60}),
        preset("pingpong-pulse", "Ping-Pong Pulse",
               {"rampShape": 1, "startPoint": [0.5, 0.5], "endPoint": [0.95, 0.5],
                "animateSpeed": 0.22, "pingPong": True, "innerRadius": 12,
                "glowAmount": 48, "outerFade": 22}),
    ],
    [(r"""
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_straight(fx_src(uv));
    vec2 p = fx_px(uv);
    vec2 s = fx_px(startPoint);
    vec2 e = fx_px(endPoint);
    vec2 axis = e - s;
    float axisLen = max(length(axis), 1.0);
    vec2 rel = p - s;
    if (warpAmount > 0.05) {
        float wt = aurea.time.x * warpSpeed;
        vec2 wq = p / max(warpScale, 1.0) + float(seed) * 0.19;
        rel += vec2(fx_fbm(wq + vec2(wt, 0.0), 4) - 0.5,
                    fx_fbm(wq + vec2(31.7, wt), 4) - 0.5) * warpAmount * 2.0;
    }
    rel = fx_rot(rel, -rampRotation);
    rel = vec2(rel.x / max(aspectX * 0.01, 0.05), rel.y / max(aspectY * 0.01, 0.05));
    vec2 axisR = fx_rot(axis, -rampRotation);
    axisR = vec2(axisR.x / max(aspectX * 0.01, 0.05),
                 axisR.y / max(aspectY * 0.01, 0.05));
    float axisLenR = max(length(axisR), 1.0);
    float t = 0.0;
    int shape = int(floor(rampShape + 0.5));
    if (shape == 1) {
        t = length(rel) / axisLenR;
    } else if (shape == 2) {
        float a0 = atan(axisR.y, axisR.x);
        float a1 = atan(rel.y, rel.x);
        t = fract((a1 - a0) / (2.0 * AUREA_PI));
    } else if (shape == 3) {
        vec2 u = axisR / axisLenR;
        vec2 v = vec2(-u.y, u.x);
        t = (abs(dot(rel, u)) + abs(dot(rel, v))) / axisLenR;
    } else if (shape == 4) {
        vec2 u = axisR / axisLenR;
        vec2 v = vec2(-u.y, u.x);
        t = max(abs(dot(rel, u)), abs(dot(rel, v))) / axisLenR;
    } else {
        t = dot(rel, axisR) / (axisLenR * axisLenR);
    }
    float tShape = t;
    float inner = innerRadius * 0.01;
    if (shape != 0 && shape != 2 && inner > 0.001) {
        t = clamp((t - inner) / max(1.0 - inner, 0.05), 0.0, 1.0);
    }
    float anim = animatePhase * 0.01 + aurea.time.x * animateSpeed;
    if (pingPong > 0.5 && abs(animateSpeed) > 0.0001) {
        anim = animatePhase * 0.01
             + (1.0 - abs(1.0 - 2.0 * fract(aurea.time.x * abs(animateSpeed))))
             * sign(animateSpeed);
    }
    t = t * repeatCount + rampOffset * 0.01 + anim;
    int rep = int(floor(repeatMode + 0.5));
    if (rep == 1) t = fract(t);
    else if (rep == 2) t = 1.0 - abs(1.0 - 2.0 * fract(t));
    else t = clamp(t, 0.0, 1.0);
    float mid = clamp(midpoint * 0.01, 0.01, 0.99);
    t = pow(clamp(t, 0.0, 1.0), log(mid) / log(0.5));
    t = pow(clamp(t, 0.0, 1.0), rampGamma);
    if (invertRamp > 0.5) t = 1.0 - t;
    if (bandSteps > 0.5) {
        float steps = max(bandSteps, 1.0);
        float qt = floor(t * steps) / steps;
        float fracPart = fract(t * steps);
        float softBand = clamp(bandSoftness * 0.01, 0.0, 1.0);
        float blended = qt + smoothstep(1.0 - softBand, 1.0, fracPart) / steps;
        t = clamp(blended, 0.0, 1.0);
    }
    float nz = fx_fbm(p / max(noiseScale, 1.0) + float(seed) * 0.37,
                      int(clamp(noiseDetail, 1.0, 6.0))) - 0.5;
    t += nz * noiseAmount * 0.01;
    int dmode = int(floor(ditherMode + 0.5));
    float dith = 0.0;
    if (dmode == 0) dith = fx_hash(p + float(seed)) - 0.5;
    else if (dmode == 1) {
        vec2 cell = mod(floor(p), 4.0);
        dith = (cell.x * 0.25 + cell.y * cell.y * 0.0625) - 0.5;
    } else if (dmode == 2) {
        dith = fx_hash(fx_rot(p, 0.785) * 1.37 + float(seed) * 1.71) - 0.5;
    }
    t += dith * ditherAmount * 0.004;
    vec4 grad = rampGradient(clamp(t, 0.0, 1.0));
    if (gradientMix > 0.05) {
        grad = mix(grad, secondGradient(clamp(t, 0.0, 1.0)), gradientMix * 0.01);
    }
    vec3 rgb = grad.rgb;
    if (abs(hueCycleSpeed) > 0.01) {
        vec3 hsv = fx_rgb2hsv(fx_srgb(rgb));
        hsv.x = fract(hsv.x + aurea.time.x * hueCycleSpeed / 360.0);
        rgb = fx_lin(fx_hsv2rgb(hsv));
    }
    float ga = (alphaFromGradient > 0.5 ? grad.a : 1.0) * rampOpacity * 0.01;
    if (outerFade > 0.05) {
        ga *= 1.0 - smoothstep(1.0 - outerFade * 0.01, 1.0, clamp(tShape, 0.0, 1.0))
              * 0.92;
    }
    if (respectLayerAlpha > 0.5) ga *= src.a;
    else ga *= fx_inlayer(uv);
    if (edgeFeather > 0.05) {
        vec2 luv = aurea_layer_uv(uv);
        float edgeDist = min(min(luv.x, 1.0 - luv.x) * aurea.region.z,
                             min(luv.y, 1.0 - luv.y) * aurea.region.w);
        ga *= clamp(edgeDist / edgeFeather, 0.0, 1.0);
    }
    return fx_out(vec4(max(rgb, vec3(0.0)), clamp(ga, 0.0, 1.0)));
}
""", None),
     (GLOW_PASS, 0.25),
     (GLOW_FINAL, None)],
    96,
))

# ---------------------------------------------------------------- YY_HexTex
PLUGINS.append(plugin(
    "yy-hextex", "AndrewYang", "andrewyang", "YY_HexTex", "AndrewYang Stylize",
    "Hexagonal texture and mosaic: image, palette, gradient or noise hex cells "
    "with borders, bevel light, centre dots, gap shadow, pulse and wave "
    "animation, glow and a full colour finish.",
    [
        F("cellSize", "Hex Size (px)", 36, 4, 220),
        F("cellAspect", "Hex Aspect (%)", 100, 40, 250),
        F("borderWidth", "Border Width (px)", 2, 0, 40),
        C("borderColor", "Border Color", "#101018"),
        F("borderOpacity", "Border Opacity (%)", 85, 0, 100),
        F("borderSoftness", "Border Softness (px)", 1.5, 0, 20),
        E("fillMode", "Fill Mode",
          ["Image", "Palette", "Flat", "Image Tint", "Gradient", "Noise"]),
        C("colorA", "Palette Color A", "#1B2A6B"),
        C("colorB", "Palette Color B", "#2EC4B6"),
        C("colorC", "Palette Color C", "#FFD166"),
        C("colorD", "Palette Color D", "#EF476F"),
        F("paletteMix", "Palette Random Mix (%)", 35, 0, 100),
        F("jitterAmount", "Cell Jitter (%)", 25, 0, 100),
        A("gridRotation", "Grid Rotation", 0),
        F("gridOffsetX", "Grid Offset X (px)", 0, -300, 300),
        F("gridOffsetY", "Grid Offset Y (px)", 0, -300, 300),
        F("shadeAmount", "Inner Shading (%)", 35, 0, 100),
        A("lightAngle", "Light Angle", -45),
        F("lightElevation", "Light Elevation (%)", 60, 5, 100),
        F("bevelAmount", "Bevel Highlight (%)", 30, 0, 200),
        F("variation", "Cell Variation (%)", 20, 0, 100),
        F("hueVariation", "Hue Variation (deg)", 8, 0, 180),
        F("satVariation", "Saturation Variation (%)", 15, 0, 100),
        F("dotAmount", "Centre Dot Amount (%)", 0, 0, 100),
        F("dotSize", "Centre Dot Size (%)", 22, 2, 80),
        C("dotColor", "Centre Dot Color", "#FFFFFF"),
        F("gapShadowAmount", "Gap Shadow (%)", 25, 0, 100),
        F("gapShadowOffset", "Gap Shadow Offset (px)", 3, 0, 30),
        F("driftSpeedX", "Drift Speed X (px/s)", 0, -120, 120),
        F("driftSpeedY", "Drift Speed Y (px/s)", 0, -120, 120),
        F("pulseAmount", "Pulse Amount (%)", 0, 0, 100),
        F("pulseSpeed", "Pulse Speed (Hz)", 0.6, 0, 4),
        F("waveAmount", "Wave Amount (%)", 0, 0, 100),
        F("waveSpeed", "Wave Speed", 1.2, 0, 6),
        F("sampleBlur", "Cell Sample Blur (px)", 6, 0, 60),
        B("respectAlpha", "Respect Layer Alpha", True),
        F("alphaThreshold", "Alpha Threshold (%)", 4, 0, 90),
    ] + glow_params(0, 36) + finish_params(),
    [
        preset("default", "Default"),
        preset("honeycomb", "Honeycomb",
               {"cellSize": 28, "borderWidth": 3, "borderColor": "#3A2405",
                "fillMode": 3, "colorA": "#FFB703", "ccSaturation": 132,
                "bevelAmount": 65, "dotAmount": 35, "dotColor": "#7A4A00"}),
        preset("palette-mosaic", "Palette Mosaic",
               {"fillMode": 1, "cellSize": 44, "jitterAmount": 60,
                "variation": 45, "hueVariation": 26, "paletteMix": 70}),
        preset("fine-screen", "Fine Screen",
               {"cellSize": 12, "borderWidth": 1, "borderOpacity": 50,
                "shadeAmount": 15, "sampleBlur": 2, "grainAmount": 10}),
        preset("big-tiles", "Big Tiles",
               {"cellSize": 96, "borderWidth": 6, "shadeAmount": 55,
                "gridRotation": 30, "bevelAmount": 80, "gapShadowAmount": 55,
                "gapShadowOffset": 8}),
        preset("neon-grid", "Neon Grid",
               {"borderColor": "#00F5FF", "borderWidth": 2.5, "fillMode": 2,
                "colorA": "#0B0B2A", "blendMode": 3, "glowAmount": 110,
                "glowColor": "#00F5FF", "glowTint": 65, "dotAmount": 55,
                "dotColor": "#FF3DCB"}),
        preset("soft-cells", "Soft Cells",
               {"borderWidth": 0, "borderSoftness": 8, "shadeAmount": 20,
                "amount": 85, "sampleBlur": 16, "ccContrast": 94}),
        preset("drifting-hex", "Drifting Hex",
               {"driftSpeedX": 18, "driftSpeedY": -7, "jitterAmount": 40,
                "pulseAmount": 35, "pulseSpeed": 0.8}),
        preset("gradient-hive", "Gradient Hive",
               {"fillMode": 4, "cellSize": 40, "borderOpacity": 45,
                "waveAmount": 42, "waveSpeed": 1.6, "ccSaturation": 125}),
        preset("noise-cells", "Noise Cells",
               {"fillMode": 5, "cellSize": 30, "variation": 55,
                "hueVariation": 45, "borderWidth": 1.5, "grainAmount": 14}),
        preset("stretched-hex", "Stretched Hex",
               {"cellAspect": 165, "cellSize": 42, "gridRotation": -14,
                "shadeAmount": 48, "lightAngle": 35}),
        preset("dark-tech", "Dark Tech Panel",
               {"fillMode": 2, "colorA": "#141A24", "borderColor": "#2E3B4E",
                "bevelAmount": 95, "lightElevation": 32, "dotAmount": 70,
                "dotSize": 12, "dotColor": "#57E6FF", "glowAmount": 42,
                "vignetteAmount": 38}),
        preset("warm-mosaic-print", "Warm Mosaic Print",
               {"fillMode": 1, "colorA": "#5C2E0E", "colorB": "#C96F2B",
                "colorC": "#E9C46A", "colorD": "#9D0208", "cellSize": 52,
                "ccTemperature": 24, "grainAmount": 22, "borderWidth": 4}),
        preset("pulse-wave-live", "Pulse Wave Live",
               {"pulseAmount": 65, "pulseSpeed": 1.4, "waveAmount": 55,
                "waveSpeed": 2.4, "glowAmount": 58, "ccSaturation": 128}),
    ],
    [(r"""
// Pointy-top hex tiling in cell units: cell id, local offset, edge distance.
float yy_hex(vec2 p, out vec2 cellId, out vec2 local) {
    vec2 r = vec2(1.0, 1.7320508);
    vec2 h = r * 0.5;
    vec2 a = mod(p, r) - h;
    vec2 b = mod(p - h, r) - h;
    vec2 gv = dot(a, a) < dot(b, b) ? a : b;
    cellId = p - gv;
    local = gv;
    return max(dot(abs(gv), vec2(0.8660254, 0.5)), abs(gv.y));
}
vec4 yy_sample_avg(vec2 centreP, float blurPx) {
    vec4 acc = fx_straight(fx_src(fx_uv(centreP))) * 2.0;
    acc += fx_straight(fx_src(fx_uv(centreP + vec2(blurPx, 0.0))));
    acc += fx_straight(fx_src(fx_uv(centreP - vec2(blurPx, 0.0))));
    acc += fx_straight(fx_src(fx_uv(centreP + vec2(0.0, blurPx))));
    acc += fx_straight(fx_src(fx_uv(centreP - vec2(0.0, blurPx))));
    return acc / 6.0;
}
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_straight(fx_src(uv));
    vec2 p = fx_px(uv);
    vec2 drift = vec2(aurea.time.x * driftSpeedX, aurea.time.x * driftSpeedY);
    vec2 rp = fx_rot(p - vec2(gridOffsetX, gridOffsetY) - drift, -gridRotation);
    rp.y /= max(cellAspect * 0.01, 0.2);
    vec2 cellId; vec2 local;
    float edgeD = yy_hex(rp / max(cellSize, 1.0), cellId, local);
    float rnd = fx_hash(cellId * 1.7 + float(seed) * 0.61);
    float rnd2 = fx_hash(cellId * 3.1 + float(seed) * 0.83);
    vec2 centerRp = cellId * cellSize;
    centerRp.y *= max(cellAspect * 0.01, 0.2);
    vec2 jit = (fx_hash2(cellId + float(seed)) - 0.5) * jitterAmount * 0.01 * cellSize;
    vec2 centerP = fx_rot(centerRp + jit, gridRotation)
                 + vec2(gridOffsetX, gridOffsetY) + drift;
    vec4 cellSrc = yy_sample_avg(centerP, sampleBlur);
    vec3 rgb = cellSrc.rgb;
    int fill = int(floor(fillMode + 0.5));
    if (fill == 1 || fill == 4 || fill == 5) {
        float t = clamp(fx_luma(cellSrc.rgb) * 1.5, 0.0, 1.0);
        if (fill == 4) {
            vec2 cuv = fx_uv(centerP);
            t = clamp(cuv.x * 0.62 + cuv.y * 0.38, 0.0, 1.0);
        } else if (fill == 5) {
            t = fx_fbm(cellId * 0.35 + float(seed) * 0.17, 3);
        }
        t = clamp(mix(t, rnd, paletteMix * 0.01), 0.0, 1.0);
        float x = t * 3.0;
        if (x < 1.0) rgb = mix(colorA.rgb, colorB.rgb, x);
        else if (x < 2.0) rgb = mix(colorB.rgb, colorC.rgb, x - 1.0);
        else rgb = mix(colorC.rgb, colorD.rgb, x - 2.0);
    } else if (fill == 2) {
        rgb = colorA.rgb * (0.72 + 0.56 * rnd);
    } else if (fill == 3) {
        rgb = cellSrc.rgb * mix(vec3(1.0), colorA.rgb * 2.0, 0.45);
    }
    rgb *= 1.0 + (rnd - 0.5) * variation * 0.01;
    if (hueVariation > 0.05 || satVariation > 0.05) {
        vec3 hsv = fx_rgb2hsv(fx_srgb(rgb));
        hsv.x = fract(hsv.x + (rnd2 - 0.5) * hueVariation / 180.0);
        hsv.y = clamp(hsv.y * (1.0 + (rnd - 0.5) * satVariation * 0.01), 0.0, 1.0);
        rgb = fx_lin(fx_hsv2rgb(hsv));
    }
    vec2 lightDir = fx_dir(lightAngle);
    float elev = clamp(lightElevation * 0.01, 0.05, 1.0);
    float shade = dot(normalize(local + vec2(1e-4)), lightDir) * (1.0 - elev * 0.55);
    rgb *= 1.0 + shade * shadeAmount * 0.004;
    float bevelBand = smoothstep(0.30, 0.48, edgeD);
    rgb += vec3(1.0) * bevelBand * max(shade, 0.0) * bevelAmount * 0.0035;
    rgb *= 1.0 - bevelBand * max(-shade, 0.0) * bevelAmount * 0.0022;
    float pulse = sin(aurea.time.x * pulseSpeed * 6.2831 + rnd * 6.2831);
    rgb *= 1.0 + pulse * pulseAmount * 0.0035;
    float wave = sin((centerP.x + centerP.y) / max(cellSize, 1.0)
                     + aurea.time.x * waveSpeed * 2.2);
    rgb *= 1.0 + wave * waveAmount * 0.003;
    if (dotAmount > 0.05) {
        float dotR = dotSize * 0.005;
        float dotMask = 1.0 - smoothstep(dotR - 0.02, dotR + 0.02, length(local));
        rgb = mix(rgb, dotColor.rgb, dotMask * dotAmount * 0.01);
    }
    float borderT = 0.5 - borderWidth / max(cellSize, 1.0);
    float soft = max(borderSoftness / max(cellSize, 1.0), 0.001);
    float borderMask = smoothstep(borderT - soft, borderT + soft, edgeD)
                     * borderOpacity * 0.01;
    if (gapShadowAmount > 0.05) {
        float shadowBand = smoothstep(borderT - gapShadowOffset / max(cellSize, 1.0),
                                      borderT, edgeD)
                         * clamp(0.5 - shade, 0.0, 1.0);
        rgb *= 1.0 - shadowBand * gapShadowAmount * 0.006;
    }
    rgb = mix(rgb, borderColor.rgb, clamp(borderMask, 0.0, 1.0));
    float alpha = fx_inlayer(uv);
    if (respectAlpha > 0.5) {
        float thr = alphaThreshold * 0.01;
        alpha = smoothstep(thr, thr + 0.12, cellSrc.a);
    }
    return fx_out(vec4(max(rgb, vec3(0.0)), clamp(alpha, 0.0, 1.0)));
}
""", None),
     (GLOW_PASS, 0.25),
     (GLOW_FINAL, None)],
    160,
))

# ---------------------------------------------------------------- YY_MagicKey
PLUGINS.append(plugin(
    "yy-magickey", "AndrewYang", "andrewyang", "YY_MagicKey", "AndrewYang Keying",
    "Chroma and luma keyer with sampled key colour, tolerance, core and shadow "
    "matte controls, spill suppression modes, garbage matte, choke, detail "
    "recovery, edge wrap and glow, plus a colour finish.",
    [
        C("keyColor", "Key Color", "#00B140"),
        P("keyPoint", "Key Sample Point", [0.12, 0.12]),
        B("useKeyPoint", "Sample Key From Point"),
        F("keySampleRadius", "Key Sample Radius (px)", 8, 0, 80),
        E("keyMode", "Key Mode", ["Chroma", "Luma", "Green Screen", "Blue Screen", "Alpha"]),
        F("tolerance", "Tolerance (%)", 32, 0, 100),
        F("softness", "Softness (%)", 18, 0, 100),
        F("edgeContrast", "Edge Contrast (%)", 100, 10, 300),
        F("alphaGamma", "Alpha Gamma", 1, 0.3, 3),
        F("spillAmount", "Spill Suppression (%)", 70, 0, 100),
        F("spillRange", "Spill Range (%)", 55, 0, 100),
        F("spillDesaturate", "Spill Desaturate (%)", 35, 0, 100),
        E("despillMode", "Despill Mode", ["Channel Cap", "Desaturate", "Hue Shift"]),
        F("chokeAmount", "Matte Choke (px)", 1, -20, 20),
        F("matteBlur", "Matte Blur (px)", 1.5, 0, 30),
        F("detailRecovery", "Detail Recovery (%)", 25, 0, 200),
        F("matteSmooth", "Matte Pre-Smooth (px)", 2, 0, 24),
        F("blackClip", "Black Clip (%)", 4, 0, 60),
        F("whiteClip", "White Clip (%)", 96, 40, 100),
        F("coreThreshold", "Core Matte Threshold (%)", 78, 30, 100),
        F("shadowAmount", "Shadow Retention (%)", 0, 0, 100),
        F("shadowThreshold", "Shadow Threshold (%)", 32, 0, 90),
        P("garbageCenter", "Garbage Matte Centre", [0.5, 0.5]),
        F("garbageSizeX", "Garbage Width (%)", 170, 10, 250),
        F("garbageSizeY", "Garbage Height (%)", 170, 10, 250),
        F("garbageSoftness", "Garbage Softness (%)", 18, 0, 90),
        B("garbageInvert", "Invert Garbage Matte"),
        B("invertMatte", "Invert Matte"),
        E("viewMode", "View", ["Result", "Matte", "Result on Color"]),
        C("bgColor", "Background Color", "#202028"),
        F("edgeWrapAmount", "Edge Light Wrap (%)", 0, 0, 100),
        C("edgeWrapColor", "Edge Wrap Color", "#FFFFFF"),
        F("edgeWrapWidth", "Edge Wrap Width (px)", 6, 1, 60),
        F("edgeGlowAmount", "Edge Glow (%)", 0, 0, 200),
        C("edgeGlowColor", "Edge Glow Color", "#BFEFFF"),
        F("edgeGlowRadius", "Edge Glow Radius (px)", 18, 0, 120),
    ] + finish_params(),
    [
        preset("default", "Default"),
        preset("green-screen", "Green Screen",
               {"keyMode": 2, "keyColor": "#00B140", "tolerance": 38,
                "spillAmount": 85, "coreThreshold": 70, "detailRecovery": 45}),
        preset("blue-screen", "Blue Screen",
               {"keyMode": 3, "keyColor": "#0047BB", "tolerance": 38,
                "spillAmount": 85, "despillMode": 2}),
        preset("sampled-key", "Sampled Key Point",
               {"useKeyPoint": True, "keySampleRadius": 14, "tolerance": 30,
                "matteSmooth": 4}),
        preset("luma-key", "Luma Key",
               {"keyMode": 1, "keyColor": "#000000", "tolerance": 25,
                "softness": 30, "spillAmount": 0}),
        preset("tight-edge", "Tight Edge",
               {"chokeAmount": 3, "matteBlur": 0.5, "edgeContrast": 165,
                "blackClip": 10, "detailRecovery": 70}),
        preset("soft-hair", "Soft Hair",
               {"softness": 38, "matteBlur": 3, "chokeAmount": -1,
                "whiteClip": 88, "detailRecovery": 90, "alphaGamma": 0.8}),
        preset("matte-view", "Matte View", {"viewMode": 1}),
        preset("studio-comp", "Studio Comp",
               {"viewMode": 2, "edgeWrapAmount": 38, "edgeWrapWidth": 10,
                "bgColor": "#2A3444", "vignetteAmount": 26}),
        preset("shadow-keeper", "Shadow Keeper",
               {"shadowAmount": 65, "shadowThreshold": 42, "tolerance": 36,
                "viewMode": 2, "bgColor": "#3A3F47"}),
        preset("garbage-cleanup", "Garbage Cleanup",
               {"garbageSizeX": 92, "garbageSizeY": 96, "garbageSoftness": 24,
                "tolerance": 34}),
        preset("neon-edge", "Neon Edge",
               {"edgeGlowAmount": 95, "edgeGlowColor": "#00E5FF",
                "edgeGlowRadius": 26, "viewMode": 2, "bgColor": "#05070F",
                "chokeAmount": 1.5}),
        preset("warm-wrap", "Warm Light Wrap",
               {"edgeWrapAmount": 62, "edgeWrapColor": "#FFD9A0",
                "edgeWrapWidth": 16, "ccTemperature": 16, "viewMode": 2,
                "bgColor": "#241A12"}),
        preset("film-key-grade", "Film Key Grade",
               {"tolerance": 34, "spillDesaturate": 48, "ccContrast": 108,
                "ccSaturation": 94, "grainAmount": 16, "ccLift": 4,
                "viewMode": 2, "bgColor": "#1C1E24"}),
    ],
    [(r"""
vec2 yy_chroma(vec3 srgb) {
    return vec2(dot(srgb, vec3(-0.1687, -0.3313, 0.5)),
                dot(srgb, vec3(0.5, -0.4187, -0.0813)));
}
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_straight(fx_src(uv));
    vec4 keySrc = src;
    if (matteSmooth > 0.05) {
        keySrc = fx_straight(fx_blur_src(uv, matteSmooth, 16));
    }
    vec3 keyRgb = keyColor.rgb;
    if (useKeyPoint > 0.5) {
        vec2 kp = fx_px(keyPoint);
        vec4 acc = fx_straight(fx_src(keyPoint)) * 2.0;
        acc += fx_straight(fx_src(fx_uv(kp + vec2(keySampleRadius, 0.0))));
        acc += fx_straight(fx_src(fx_uv(kp - vec2(keySampleRadius, 0.0))));
        acc += fx_straight(fx_src(fx_uv(kp + vec2(0.0, keySampleRadius))));
        acc += fx_straight(fx_src(fx_uv(kp - vec2(0.0, keySampleRadius))));
        keyRgb = (acc / 6.0).rgb;
    }
    vec3 srgb = fx_srgb(keySrc.rgb);
    vec3 keySrgb = fx_srgb(keyRgb);
    int mode = int(floor(keyMode + 0.5));
    float dist = 0.0;
    if (mode == 1) {
        dist = abs(fx_luma(keySrc.rgb) - fx_luma(keyRgb));
    } else if (mode == 2) {
        dist = clamp(0.5 - (srgb.g - max(srgb.r, srgb.b)) * 1.6, 0.0, 1.0);
    } else if (mode == 3) {
        dist = clamp(0.5 - (srgb.b - max(srgb.r, srgb.g)) * 1.6, 0.0, 1.0);
    } else if (mode == 4) {
        dist = keySrc.a;
    } else {
        dist = length(yy_chroma(srgb) - yy_chroma(keySrgb)) * 1.8;
    }
    float tol = tolerance * 0.01;
    float soft = max(softness * 0.01, 0.001);
    float matte = smoothstep(tol - soft, tol + soft, dist);
    matte = pow(clamp(matte, 0.0, 1.0), edgeContrast * 0.01);
    float core = smoothstep(coreThreshold * 0.01,
                            min(coreThreshold * 0.01 + 0.12, 1.0), dist);
    matte = max(matte, core);
    float lo = blackClip * 0.01;
    float hi = max(whiteClip * 0.01, lo + 0.01);
    matte = clamp((matte - lo) / (hi - lo), 0.0, 1.0);
    matte = pow(matte, alphaGamma);
    if (shadowAmount > 0.05 && mode != 4) {
        float lum = fx_luma(src.rgb);
        float thr = max(shadowThreshold * 0.01, 0.01);
        float shadow = clamp((thr - lum) / thr, 0.0, 1.0) * (1.0 - matte);
        matte = max(matte, shadow * shadowAmount * 0.01);
    }
    vec2 luv = aurea_layer_uv(uv);
    vec2 gRel = (luv - garbageCenter)
              / max(vec2(garbageSizeX, garbageSizeY) * 0.005, vec2(0.02));
    float gDist = length(gRel);
    float gSoft = max(garbageSoftness * 0.01, 0.001);
    float garbage = 1.0 - smoothstep(1.0 - gSoft, 1.0, gDist);
    if (garbageInvert > 0.5) garbage = 1.0 - garbage;
    matte *= garbage;
    if (invertMatte > 0.5) matte = 1.0 - matte;
    matte *= src.a;
    matte = clamp(matte + (fx_hash(fx_px(uv) + float(seed)) - 0.5) * 0.004, 0.0, 1.0);
    vec3 rgb = src.rgb;
    float spillW = spillAmount * 0.01
                 * clamp((1.0 - matte) * (0.4 + spillRange * 0.012), 0.0, 1.0);
    int dmode = int(floor(despillMode + 0.5));
    if (dmode == 1) {
        rgb = mix(rgb, vec3(fx_luma(rgb)), clamp(spillW * 0.8, 0.0, 1.0));
    } else if (dmode == 2) {
        vec3 hsv = fx_rgb2hsv(fx_srgb(rgb));
        hsv.x = fract(hsv.x + spillW * 0.08);
        hsv.y *= 1.0 - spillW * 0.45;
        rgb = fx_lin(fx_hsv2rgb(hsv));
    } else if (mode == 2 || (mode == 0 && keySrgb.g > keySrgb.b && keySrgb.g > keySrgb.r)) {
        float cap = max(rgb.r, rgb.b);
        rgb.g = mix(rgb.g, min(rgb.g, cap * 1.05), spillW);
    } else if (mode == 3 || (mode == 0 && keySrgb.b > keySrgb.r)) {
        float cap = max(rgb.r, rgb.g);
        rgb.b = mix(rgb.b, min(rgb.b, cap * 1.05), spillW);
    } else if (mode == 0) {
        float cap = max(rgb.g, rgb.b);
        rgb.r = mix(rgb.r, min(rgb.r, cap * 1.05), spillW);
    }
    float lum2 = fx_luma(rgb);
    float desat = spillDesaturate * 0.01 * (1.0 - matte);
    rgb = mix(rgb, vec3(lum2), clamp(desat, 0.0, 1.0));
    return fx_out(vec4(max(rgb, vec3(0.0)), clamp(matte, 0.0, 1.0)));
}
""", None),
     (r"""
vec4 aurea_main(vec2 uv) {
    vec4 keyed = fx_straight(textureLod(fxa, uv, 0.0));
    float matte = keyed.a;
    float choke = chokeAmount;
    if (abs(choke) > 0.05) {
        float acc = choke > 0.0 ? 1.0 : 0.0;
        for (int i = 0; i < 8; ++i) {
            float ang = float(i) * AUREA_PI * 0.25;
            vec2 off = fx_uv(vec2(cos(ang), sin(ang)) * abs(choke));
            float a = textureLod(fxa, uv + off, 0.0).a;
            acc = choke > 0.0 ? min(acc, a) : max(acc, a);
        }
        matte = mix(matte, acc, clamp(abs(choke) / 3.0, 0.0, 1.0));
    }
    if (matteBlur > 0.05) {
        float blurred = fx_blur_tex(fxa, uv, matteBlur, 24).a;
        matte = mix(matte, blurred, 0.75);
    }
    if (detailRecovery > 0.05) {
        float srcA = fx_src(uv).a;
        float blurA = fx_blur_tex(fxa, uv, 6.0, 16).a;
        matte = clamp(matte + (srcA - blurA) * detailRecovery * 0.01
                      * matte * (1.0 - matte) * 4.0, 0.0, 1.0);
    }
    return fx_out(vec4(keyed.rgb, clamp(matte, 0.0, 1.0)));
}
""", 1.0),
     (FINISH_GLSL + r"""
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_straight(fx_src(uv));
    vec4 keyed = fx_straight(textureLod(fxb, uv, 0.0));
    float matte = keyed.a;
    vec3 rgb = keyed.rgb;
    if (edgeWrapAmount > 0.05 || edgeGlowAmount > 0.05) {
        float blurA = fx_blur_tex(fxb, uv, max(edgeWrapWidth, 1.0), 24).a;
        float band = clamp(blurA * (1.0 - blurA) * 4.0, 0.0, 1.0);
        rgb = mix(rgb, edgeWrapColor.rgb,
                  clamp(band * edgeWrapAmount * 0.01, 0.0, 1.0));
        if (edgeGlowAmount > 0.05) {
            float glowA = fx_blur_tex(fxb, uv, max(edgeGlowRadius, 1.0), 24).a;
            float halo = clamp(glowA - matte, 0.0, 1.0);
            rgb += edgeGlowColor.rgb * halo * edgeGlowAmount * 0.01;
            matte = clamp(max(matte, halo * edgeGlowAmount * 0.004), 0.0, 1.0);
        }
    }
    int view = int(floor(viewMode + 0.5));
    vec4 top;
    if (view == 1) {
        top = vec4(vec3(matte), 1.0);
    } else if (view == 2) {
        top = vec4(yy_finish(mix(bgColor.rgb, rgb, matte), uv), 1.0);
    } else {
        top = vec4(yy_finish(rgb, uv), matte);
    }
    vec4 comp = blendMode < 0.5 ? top : fx_composite(top, src, blendMode);
    return fx_out(mix(src, comp, clamp(amount * 0.01, 0.0, 1.0)));
}
""", None)],
    160,
))

# ---------------------------------------------------------------- YY_ShockRing
PLUGINS.append(plugin(
    "yy-shockring", "AndrewYang", "andrewyang", "YY_ShockRing", "AndrewYang Distort",
    "Expanding shockwave ring with shaped wavefronts, refraction, radial blur, "
    "chromatic split, sparks, trails, centre flash, repeats, glow and finish.",
    [
        P("centerPoint", "Center", [0.5, 0.5]),
        F("progress", "Progress (%)", 45, 0, 100),
        F("ringRadius", "Ring Radius (px)", 520, 10, 2600),
        F("ringWidth", "Ring Width (px)", 46, 2, 420),
        F("innerSoftness", "Inner Softness (%)", 55, 5, 200),
        F("outerSoftness", "Outer Softness (%)", 55, 5, 200),
        F("refraction", "Refraction (px)", 34, -220, 220),
        F("chromaticSplit", "Chromatic Split (px)", 7, 0, 70),
        C("ringColor", "Ring Color", "#7FD4FF"),
        F("ringIntensity", "Ring Intensity (%)", 75, 0, 320),
        F("falloff", "Falloff", 1.6, 0.3, 5),
        I("repeatCount", "Repeat Rings", 1, 1, 6),
        F("ringSpacing", "Ring Spacing (px)", 90, 10, 700),
        F("repeatDecay", "Repeat Decay (%)", 18, 0, 80),
        B("animateRing", "Animate Progress", True),
        F("animateSpeed", "Animation Speed (cycles/s)", 0.35, 0, 3),
        F("animatePhase", "Animation Phase (%)", 0, 0, 100),
        E("loopMode", "Loop Mode", ["Loop", "Ping-Pong", "Once"]),
        E("directionMode", "Direction", ["Expand", "Contract"]),
        E("ringShape", "Ring Shape", ["Circle", "Square", "Diamond", "Hexagon"]),
        F("ringAspect", "Ring Aspect (%)", 100, 30, 300),
        A("ringRotation", "Ring Rotation", 0),
        E("distortMode", "Distortion Mode", ["Push Out", "Pull In", "Bulge", "Twist"]),
        F("noiseWarp", "Noise Warp (px)", 10, 0, 160),
        F("noiseScale", "Noise Scale (px)", 140, 10, 900),
        F("noiseSpeed", "Noise Speed", 0.4, 0, 3),
        F("innerDarken", "Inner Darken (%)", 18, 0, 100),
        F("highlightSharpness", "Highlight Sharpness", 2.2, 0.5, 8),
        F("radialBlurAmount", "Radial Blur (%)", 25, 0, 100),
        F("flashAmount", "Centre Flash (%)", 30, 0, 250),
        C("flashColor", "Flash Color", "#FFFFFF"),
        F("sparkAmount", "Spark Amount (%)", 0, 0, 200),
        F("sparkSize", "Spark Size (px)", 7, 1, 40),
        C("sparkColor", "Spark Color", "#FFE9A8"),
        F("trailAmount", "Trail Amount (%)", 0, 0, 200),
        F("trailLength", "Trail Length (px)", 90, 5, 500),
        F("fadeIn", "Fade In (%)", 12, 0, 80),
        B("fadeWithProgress", "Fade With Progress", True),
        F("hueByAngle", "Hue Shift By Angle (%)", 0, 0, 100),
    ] + glow_params(65, 42) + finish_params(),
    [
        preset("default", "Default"),
        preset("sonic-boom", "Sonic Boom",
               {"refraction": 74, "ringWidth": 72, "ringIntensity": 115,
                "animateSpeed": 0.6, "radialBlurAmount": 55, "flashAmount": 80}),
        preset("energy-pulse", "Energy Pulse",
               {"repeatCount": 4, "ringSpacing": 110, "ringColor": "#B388FF",
                "glowAmount": 115, "trailAmount": 60, "trailLength": 130}),
        preset("heat-wave", "Heat Wave",
               {"ringIntensity": 8, "glowAmount": 0, "noiseWarp": 52,
                "noiseSpeed": 1.1, "refraction": 28, "chromaticSplit": 2,
                "flashAmount": 0}),
        preset("implosion", "Implosion",
               {"directionMode": 1, "distortMode": 1, "ringColor": "#FF8A65",
                "innerDarken": 48, "loopMode": 1}),
        preset("frozen-ring", "Frozen Ring",
               {"animateRing": False, "progress": 62, "highlightSharpness": 4.5,
                "ringWidth": 22, "sparkAmount": 70}),
        preset("subtle-ripple", "Subtle Ripple",
               {"refraction": 12, "ringIntensity": 25, "glowAmount": 20,
                "amount": 82, "flashAmount": 6, "radialBlurAmount": 12}),
        preset("solar-flare-ring", "Solar Flare Ring",
               {"ringColor": "#FFD54F", "glowAmount": 165, "glowRadius": 95,
                "glowColor": "#FFB703", "glowTint": 55, "chromaticSplit": 15,
                "flashAmount": 120, "flashColor": "#FFF3B0"}),
        preset("square-shock", "Square Shockwave",
               {"ringShape": 1, "ringRotation": 18, "refraction": 48,
                "ringColor": "#57E6FF", "repeatCount": 3, "ringSpacing": 76}),
        preset("hex-pulse", "Hex Pulse",
               {"ringShape": 3, "ringAspect": 118, "hueByAngle": 70,
                "glowAmount": 95, "sparkAmount": 55, "sparkColor": "#B8F7FF"}),
        preset("spark-burst", "Spark Burst",
               {"sparkAmount": 160, "sparkSize": 5, "ringIntensity": 55,
                "trailAmount": 85, "animateSpeed": 0.5, "flashAmount": 90}),
        preset("twist-vortex", "Twist Vortex",
               {"distortMode": 3, "refraction": 66, "ringWidth": 90,
                "noiseWarp": 34, "loopMode": 1, "animateSpeed": 0.28}),
        preset("once-impact", "Once Impact",
               {"loopMode": 2, "animateSpeed": 0.45, "progress": 4,
                "flashAmount": 150, "fadeIn": 4, "radialBlurAmount": 68}),
        preset("cinematic-shock", "Cinematic Shock",
               {"ccContrast": 112, "ccSaturation": 92, "ccTemperature": -12,
                "grainAmount": 15, "vignetteAmount": 34, "glowAmount": 78,
                "chromaticSplit": 10}),
    ],
    [(r"""
float yy_ring_dist(vec2 rel, int shape) {
    if (shape == 1) return max(abs(rel.x), abs(rel.y));
    if (shape == 2) return (abs(rel.x) + abs(rel.y)) * 0.7071;
    if (shape == 3) {
        return max(dot(abs(rel), vec2(0.8660254, 0.5)), abs(rel.y));
    }
    return length(rel);
}
vec4 aurea_main(vec2 uv) {
    vec2 p = fx_px(uv);
    vec2 c = fx_px(centerPoint);
    vec2 rel0 = p - c;
    vec2 rel = fx_rot(rel0, -ringRotation);
    rel.y /= max(ringAspect * 0.01, 0.2);
    int shape = int(floor(ringShape + 0.5));
    float distC = yy_ring_dist(rel, shape);
    vec2 dir = length(rel0) > 0.001 ? rel0 / length(rel0) : vec2(1.0, 0.0);
    float prog = progress * 0.01;
    if (animateRing > 0.5) {
        float ph = animatePhase * 0.01 + aurea.time.x * animateSpeed;
        int lm = int(floor(loopMode + 0.5));
        if (lm == 1) prog = 1.0 - abs(1.0 - 2.0 * fract(ph));
        else if (lm == 2) prog = clamp(prog + ph, 0.0, 1.0);
        else prog = fract(prog + ph);
    }
    if (directionMode > 0.5) prog = 1.0 - prog;
    float warp = (fx_fbm(p / max(noiseScale, 1.0) + float(seed) * 0.29
                         + aurea.time.x * noiseSpeed * 0.23, 3) - 0.5) * noiseWarp;
    float disp = 0.0;
    float ringGlow = 0.0;
    float trailGlow = 0.0;
    int rings = int(clamp(floor(repeatCount + 0.5), 1.0, 6.0));
    int mode = int(floor(distortMode + 0.5));
    for (int i = 0; i < 6; ++i) {
        if (i >= rings) break;
        float r = ringRadius * (0.06 + 0.94 * prog) - float(i) * ringSpacing;
        if (r < 1.0) continue;
        float dd = distC + warp - r;
        float soft = (dd < 0.0 ? innerSoftness : outerSoftness) * 0.01;
        float d = dd / max(ringWidth * soft, 1.0);
        float band = exp(-pow(abs(d), falloff) * 2.2);
        float fade = fadeWithProgress > 0.5 ? (1.0 - prog * 0.75) : 1.0;
        fade *= pow(1.0 - repeatDecay * 0.01, float(i));
        fade *= smoothstep(0.0, max(fadeIn * 0.01, 0.001), prog);
        float shapeDisp = band * sign(dd + 0.0001);
        if (mode == 1) shapeDisp = -shapeDisp;
        else if (mode == 2 || mode == 3) shapeDisp = band;
        disp += shapeDisp * refraction * fade;
        ringGlow += pow(band, highlightSharpness) * fade;
        if (trailAmount > 0.05 && i == 0) {
            for (int k = 1; k <= 3; ++k) {
                float td = (distC + warp - (r - trailLength * float(k) * 0.4))
                         / max(ringWidth, 1.0);
                trailGlow += exp(-abs(td) * 2.6) * fade
                           * trailAmount * 0.01 / float(k);
            }
        }
    }
    vec2 sampleP = p - dir * disp;
    if (mode == 3) {
        sampleP = c + fx_rot(rel0, disp * 0.004);
    }
    float split = chromaticSplit * clamp(abs(disp) / 40.0 + ringGlow, 0.0, 1.5);
    vec4 warped = vec4(0.0);
    float wsum = 0.0;
    for (int k = 0; k < 6; ++k) {
        float fk = float(k) / 5.0 - 0.5;
        float w = 1.0 - abs(fk) * 1.2;
        vec2 sp = sampleP + dir * fk * radialBlurAmount * 0.55;
        vec4 colR = fx_src(fx_uv(sp + dir * split));
        vec4 colG = fx_src(fx_uv(sp));
        vec4 colB = fx_src(fx_uv(sp - dir * split));
        warped += vec4(colR.r, colG.g, colB.b, colG.a) * w;
        wsum += w;
    }
    warped /= max(wsum, 0.001);
    vec4 straight = fx_straight(warped);
    float inner = smoothstep(ringRadius * prog, ringRadius * prog * 0.55, distC);
    straight.rgb *= 1.0 - inner * innerDarken * 0.01 * prog;
    vec3 ringRgb = ringColor.rgb;
    if (hueByAngle > 0.05) {
        vec3 hsv = fx_rgb2hsv(fx_srgb(ringRgb));
        hsv.x = fract(hsv.x + atan(rel0.y, rel0.x) / 6.2831 * hueByAngle * 0.01);
        ringRgb = fx_lin(fx_hsv2rgb(hsv));
    }
    straight.rgb += ringRgb * (ringGlow + trailGlow * 0.55) * ringIntensity * 0.01;
    if (flashAmount > 0.05) {
        float flash = exp(-distC / max(ringRadius * max(prog, 0.04) * 0.55, 1.0))
                    * (1.0 - prog) * flashAmount * 0.01;
        straight.rgb += flashColor.rgb * flash;
        straight.a = max(straight.a, clamp(flash * 0.6, 0.0, 1.0));
    }
    if (sparkAmount > 0.05) {
        float ang = atan(rel0.y, rel0.x);
        float cell = floor(ang / 6.2831 * 220.0);
        float srnd = fx_hash(vec2(cell, float(seed) * 0.41));
        float sparkBand = exp(-abs(distC + warp - ringRadius * (0.06 + 0.94 * prog))
                              / max(sparkSize, 1.0));
        float spark = step(0.72, srnd) * sparkBand
                    * (0.5 + 0.5 * sin(aurea.time.x * 17.0 + srnd * 40.0));
        straight.rgb += sparkColor.rgb * spark * sparkAmount * 0.01;
        straight.a = max(straight.a, clamp(spark * sparkAmount * 0.005, 0.0, 1.0));
    }
    straight.a = max(straight.a,
                     clamp((ringGlow + trailGlow) * ringIntensity * 0.006, 0.0, 1.0));
    return fx_out(straight);
}
""", None),
     (GLOW_PASS, 0.25),
     (GLOW_FINAL, None)],
    420,
))

# ---------------------------------------------------------------- YY_Voronoi
PLUGINS.append(plugin(
    "yy-voronoi", "AndrewYang", "andrewyang", "YY_Voronoi", "AndrewYang Stylize",
    "Voronoi cell mosaic with jitter and drift, bevelled edges, centre dots, "
    "crackle detail layer, image, palette, gradient or noise fill, posterize, "
    "glow and a full colour finish.",
    [
        F("cellSize", "Cell Size (px)", 54, 6, 320),
        F("cellAspect", "Cell Aspect (%)", 100, 40, 250),
        F("jitterAmount", "Jitter (%)", 85, 0, 100),
        F("edgeWidth", "Edge Width (px)", 2.5, 0, 40),
        C("edgeColor", "Edge Color", "#0E0E14"),
        F("edgeOpacity", "Edge Opacity (%)", 90, 0, 100),
        F("edgeSoftness", "Edge Softness (px)", 1.5, 0, 20),
        F("edgeHighlight", "Edge Highlight (%)", 25, 0, 200),
        E("fillMode", "Fill Mode",
          ["Image", "Flat Palette", "Gradient", "Image Tint", "Palette", "Noise"]),
        C("colorA", "Color A", "#243B8F"),
        C("colorB", "Color B", "#37E0C8"),
        C("colorC", "Color C", "#FFD166"),
        C("colorD", "Color D", "#EF476F"),
        F("paletteMix", "Palette Random Mix (%)", 35, 0, 100),
        F("cellShade", "Per-Cell Shading (%)", 40, 0, 100),
        F("shadeVariation", "Shade Variation (%)", 30, 0, 100),
        F("hueVariation", "Hue Variation (deg)", 10, 0, 180),
        F("satVariation", "Saturation Variation (%)", 18, 0, 100),
        A("lightAngle", "Light Angle", -45),
        F("bevelAmount", "Bevel Amount (%)", 35, 0, 200),
        F("dotAmount", "Centre Dot Amount (%)", 0, 0, 100),
        F("dotSize", "Centre Dot Size (px)", 5, 1, 40),
        C("dotColor", "Centre Dot Color", "#FFFFFF"),
        F("distanceShade", "Distance Shading (%)", 30, 0, 100),
        F("crackleAmount", "Crackle Detail (%)", 0, 0, 100),
        F("crackleScale", "Crackle Scale (%)", 260, 120, 600),
        F("driftSpeed", "Drift Speed", 0.12, 0, 2),
        F("driftAmount", "Drift Amount (%)", 35, 0, 100),
        A("gridRotation", "Grid Rotation", 0),
        F("gridOffsetX", "Grid Offset X (px)", 0, -300, 300),
        F("gridOffsetY", "Grid Offset Y (px)", 0, -300, 300),
        F("sampleBlur", "Cell Sample Blur (px)", 8, 0, 70),
        I("posterizeSteps", "Posterize Steps (0 = Off)", 0, 0, 32),
        B("respectAlpha", "Respect Layer Alpha", True),
        F("alphaThreshold", "Alpha Threshold (%)", 4, 0, 90),
    ] + glow_params(0, 36) + finish_params(),
    [
        preset("default", "Default"),
        preset("stained-glass", "Stained Glass",
               {"cellSize": 72, "edgeWidth": 5, "ccSaturation": 142,
                "cellShade": 62, "bevelAmount": 70, "edgeHighlight": 55}),
        preset("cracked-earth", "Cracked Earth",
               {"fillMode": 1, "colorA": "#5D4037", "colorB": "#D7A86E",
                "edgeWidth": 4, "jitterAmount": 100, "crackleAmount": 65,
                "crackleScale": 340, "ccTemperature": 20}),
        preset("gradient-cells", "Gradient Cells",
               {"fillMode": 2, "cellSize": 44, "edgeOpacity": 55,
                "shadeVariation": 50, "hueVariation": 30}),
        preset("fine-crystal", "Fine Crystal",
               {"cellSize": 20, "edgeWidth": 1, "glowAmount": 55,
                "ccSaturation": 126, "dotAmount": 45, "dotSize": 3}),
        preset("neon-web", "Neon Web",
               {"edgeColor": "#00E5FF", "glowAmount": 135, "glowColor": "#00E5FF",
                "glowTint": 70, "edgeWidth": 2, "fillMode": 3,
                "colorA": "#101040", "edgeHighlight": 90}),
        preset("living-cells", "Living Cells",
               {"driftSpeed": 0.45, "driftAmount": 85, "cellSize": 64,
                "cellShade": 55}),
        preset("bold-mosaic", "Bold Mosaic",
               {"cellSize": 122, "edgeWidth": 8, "ccContrast": 118,
                "jitterAmount": 55, "posterizeSteps": 6}),
        preset("palette-shards", "Palette Shards",
               {"fillMode": 4, "cellSize": 58, "paletteMix": 72,
                "hueVariation": 42, "edgeWidth": 3.5}),
        preset("noise-terrain", "Noise Terrain",
               {"fillMode": 5, "cellSize": 46, "crackleAmount": 42,
                "distanceShade": 58, "ccSaturation": 88}),
        preset("stretched-cells", "Stretched Cells",
               {"cellAspect": 175, "cellSize": 62, "gridRotation": -20,
                "driftAmount": 22, "bevelAmount": 60}),
        preset("dark-crystal", "Dark Crystal",
               {"fillMode": 3, "colorA": "#1A1033", "edgeColor": "#7B61FF",
                "glowAmount": 72, "vignetteAmount": 44, "ccContrast": 116,
                "dotAmount": 60, "dotColor": "#CDB4FF"}),
        preset("warm-glass-print", "Warm Glass Print",
               {"fillMode": 4, "colorA": "#7F1D1D", "colorB": "#D97706",
                "colorC": "#FDE68A", "colorD": "#065F46", "cellSize": 66,
                "grainAmount": 20, "ccTemperature": 22, "edgeWidth": 4.5}),
        preset("poster-cells", "Poster Cells",
               {"posterizeSteps": 4, "cellSize": 84, "edgeWidth": 6,
                "ccSaturation": 138, "shadeVariation": 48}),
    ],
    [(r"""
// Voronoi with jitter/drift control; returns F1 and edge gap, id + centre out.
vec2 yy_voronoi(vec2 p, float jitter, float driftAmt, float seedOff,
                out vec2 cellId, out vec2 centre) {
    vec2 ip = floor(p);
    vec2 fp = fract(p);
    float f1 = 8.0; float f2 = 8.0;
    vec2 bestId = vec2(0.0); vec2 bestCentre = vec2(0.0);
    for (int y = -1; y <= 1; ++y) {
        for (int x = -1; x <= 1; ++x) {
            vec2 g = vec2(float(x), float(y));
            vec2 id = ip + g;
            vec2 o = fx_hash2(id + seedOff);
            vec2 drift = vec2(sin(aurea.time.x * driftSpeed + o.x * 6.2831),
                              cos(aurea.time.x * driftSpeed * 0.83 + o.y * 6.2831))
                       * driftAmt * 0.22;
            vec2 pt = g + 0.5 + (o - 0.5) * jitter + drift;
            vec2 r = pt - fp;
            float d = dot(r, r);
            if (d < f1) { f2 = f1; f1 = d; bestId = id; bestCentre = ip + pt; }
            else if (d < f2) { f2 = d; }
        }
    }
    cellId = bestId;
    centre = bestCentre;
    return vec2(sqrt(f1), sqrt(f2) - sqrt(f1));
}
vec4 yy_sample_avg2(vec2 centreP, float blurPx) {
    vec4 acc = fx_straight(fx_src(fx_uv(centreP))) * 2.0;
    acc += fx_straight(fx_src(fx_uv(centreP + vec2(blurPx, 0.0))));
    acc += fx_straight(fx_src(fx_uv(centreP - vec2(blurPx, 0.0))));
    acc += fx_straight(fx_src(fx_uv(centreP + vec2(0.0, blurPx))));
    acc += fx_straight(fx_src(fx_uv(centreP - vec2(0.0, blurPx))));
    return acc / 6.0;
}
vec4 aurea_main(vec2 uv) {
    vec2 p = fx_px(uv);
    vec2 rp = fx_rot(p - vec2(gridOffsetX, gridOffsetY), -gridRotation);
    rp.y /= max(cellAspect * 0.01, 0.2);
    vec2 cellId; vec2 centre;
    vec2 vor = yy_voronoi(rp / max(cellSize, 1.0), jitterAmount * 0.01,
                          driftAmount * 0.01, float(seed) * 0.73, cellId, centre);
    float rnd = fx_hash(cellId * 2.3 + float(seed));
    float rnd2 = fx_hash(cellId * 4.7 + float(seed) * 0.57);
    vec2 centreRp = centre * cellSize;
    centreRp.y *= max(cellAspect * 0.01, 0.2);
    vec2 centreP = fx_rot(centreRp, gridRotation) + vec2(gridOffsetX, gridOffsetY);
    vec4 cellSrc = yy_sample_avg2(centreP, sampleBlur);
    vec3 rgb = cellSrc.rgb;
    int fill = int(floor(fillMode + 0.5));
    if (fill == 1 || fill == 2 || fill == 4 || fill == 5) {
        float t = rnd;
        if (fill == 2) {
            vec2 cuv = fx_uv(centreP);
            t = clamp(cuv.x * 0.62 + cuv.y * 0.38 + (rnd - 0.5) * 0.25, 0.0, 1.0);
        } else if (fill == 4) {
            t = clamp(fx_luma(cellSrc.rgb) * 1.5, 0.0, 1.0);
            t = mix(t, rnd, paletteMix * 0.01);
        } else if (fill == 5) {
            t = fx_fbm(cellId * 0.3 + float(seed) * 0.21, 3);
            t = mix(t, rnd, paletteMix * 0.01);
        }
        float x = clamp(t, 0.0, 1.0) * 3.0;
        if (fill == 1) rgb = mix(colorA.rgb, colorB.rgb, clamp(t, 0.0, 1.0));
        else if (x < 1.0) rgb = mix(colorA.rgb, colorB.rgb, x);
        else if (x < 2.0) rgb = mix(colorB.rgb, colorC.rgb, x - 1.0);
        else rgb = mix(colorC.rgb, colorD.rgb, x - 2.0);
    } else if (fill == 3) {
        rgb = cellSrc.rgb * mix(vec3(1.0), colorA.rgb * 2.0, 0.4);
    }
    if (posterizeSteps > 0.5) {
        float steps = max(posterizeSteps, 1.0);
        rgb = floor(clamp(rgb, 0.0, 1.0) * steps + 0.5) / steps;
    }
    float radial = clamp(1.0 - vor.x * 1.15, 0.0, 1.0);
    rgb *= 1.0 + (radial - 0.5) * cellShade * 0.01;
    rgb *= 1.0 + (clamp(1.0 - vor.x, 0.0, 1.0) - 0.5) * distanceShade * 0.008;
    rgb *= 1.0 + (rnd - 0.5) * shadeVariation * 0.01;
    if (hueVariation > 0.05 || satVariation > 0.05) {
        vec3 hsv = fx_rgb2hsv(fx_srgb(rgb));
        hsv.x = fract(hsv.x + (rnd2 - 0.5) * hueVariation / 180.0);
        hsv.y = clamp(hsv.y * (1.0 + (rnd - 0.5) * satVariation * 0.01), 0.0, 1.0);
        rgb = fx_lin(fx_hsv2rgb(hsv));
    }
    vec2 toCentre = normalize(centreRp - rp + vec2(1e-4));
    float bevelLight = dot(toCentre, fx_dir(lightAngle));
    float edgePx = vor.y * cellSize;
    float bevelBand = exp(-edgePx / max(cellSize * 0.22, 1.0));
    rgb *= 1.0 + bevelBand * bevelLight * bevelAmount * 0.004;
    if (crackleAmount > 0.05) {
        vec2 crackId; vec2 crackCentre;
        vec2 crack = yy_voronoi(rp / max(cellSize, 1.0) * crackleScale * 0.01,
                                0.92, 0.0, float(seed) * 1.37, crackId, crackCentre);
        float crackPx = crack.y * cellSize / max(crackleScale * 0.01, 0.2);
        float crackMask = 1.0 - smoothstep(0.0, 2.2, crackPx);
        rgb *= 1.0 - crackMask * crackleAmount * 0.007;
    }
    if (dotAmount > 0.05) {
        float dotDist = length(p - centreP);
        float dotMask = 1.0 - smoothstep(dotSize - 1.0, dotSize + 1.0, dotDist);
        rgb = mix(rgb, dotColor.rgb, dotMask * dotAmount * 0.01);
    }
    float soft = max(edgeSoftness, 0.05);
    float edgeMask = (1.0 - smoothstep(edgeWidth - soft, edgeWidth + soft, edgePx))
                   * edgeOpacity * 0.01;
    rgb = mix(rgb, edgeColor.rgb, clamp(edgeMask, 0.0, 1.0));
    float hiBand = exp(-edgePx / max(edgeWidth * 2.6, 1.0));
    rgb += edgeColor.rgb * hiBand * edgeHighlight * 0.004
         * clamp(0.5 + bevelLight, 0.0, 1.0);
    float alpha = fx_inlayer(uv);
    if (respectAlpha > 0.5) {
        float thr = alphaThreshold * 0.01;
        alpha = smoothstep(thr, thr + 0.12, cellSrc.a);
    }
    return fx_out(vec4(max(rgb, vec3(0.0)), clamp(alpha, 0.0, 1.0)));
}
""", None),
     (GLOW_PASS, 0.25),
     (GLOW_FINAL, None)],
    160,
))

# ---------------------------------------------------------------- L3tt3rM4pp3r2
PLUGINS.append(plugin(
    "l3tt3r-m4pp3r2", "BGRA Entertainment", "bgra-entertainment", "L3tt3rM4pp3r2",
    "BGRA Stylize",
    "Image remapped into a procedural letter and glyph mosaic with outline, "
    "drop shadow, flicker, reveal, wave, chromatic fringe, scanlines, glow "
    "and a full colour finish.",
    [
        F("cellSizeX", "Cell Width (px)", 18, 5, 90),
        F("cellSizeY", "Cell Height (px)", 22, 5, 110),
        F("glyphScale", "Glyph Scale (%)", 88, 30, 150),
        F("glyphWeight", "Glyph Weight (%)", 100, 40, 220),
        F("densityContrast", "Density Contrast (%)", 115, 20, 320),
        F("gammaValue", "Density Gamma", 1, 0.3, 3),
        F("minDensity", "Min Density (%)", 0, 0, 80),
        F("maxDensity", "Max Density (%)", 100, 20, 100),
        E("colorMode", "Color Mode",
          ["Original", "Mono", "Duo Tone", "Invert Mono", "Gradient"]),
        C("glyphColor", "Glyph Color", "#33FF66"),
        C("duoColor", "Duo Highlight Color", "#FFF3B0"),
        C("bgColor", "Background Color", "#050807"),
        F("bgOpacity", "Background Opacity (%)", 100, 0, 100),
        F("bgImageMix", "Background Image Mix (%)", 0, 0, 100),
        E("charsetMode", "Glyph Set",
          ["Letters", "Blocks", "Bars", "Dots", "Crosses", "Rings"]),
        F("jitterAmount", "Cell Jitter (%)", 12, 0, 100),
        F("rotationJitter", "Rotation Jitter (deg)", 0, 0, 60),
        F("edgeSharpness", "Edge Sharpness", 1.6, 0.3, 6),
        F("scanlineAmount", "Scanlines (%)", 18, 0, 100),
        F("scanlinePeriod", "Scanline Period (px)", 3, 1, 16),
        F("flickerAmount", "Flicker Amount (%)", 0, 0, 100),
        F("flickerSpeed", "Flicker Speed (Hz)", 8, 0.5, 30),
        F("revealProgress", "Reveal Progress (%)", 100, 0, 100),
        E("revealMode", "Reveal By",
          ["Left to Right", "Top to Bottom", "Radial", "Random", "Density"]),
        F("waveAmount", "Wave Amount (px)", 0, 0, 40),
        F("waveSpeed", "Wave Speed", 1.4, 0, 6),
        F("chromaticOffset", "Chromatic Fringe (%)", 0, 0, 100),
        F("outlineAmount", "Outline Amount (%)", 0, 0, 100),
        C("outlineColor", "Outline Color", "#000000"),
        F("shadowAmount", "Drop Shadow (%)", 0, 0, 100),
        F("shadowOffsetX", "Shadow Offset X (px)", 3, -30, 30),
        F("shadowOffsetY", "Shadow Offset Y (px)", 3, -30, 30),
        C("shadowColor", "Shadow Color", "#000000"),
        F("hueByDensity", "Hue Shift By Density (deg)", 0, 0, 360),
        F("sampleBlur", "Cell Sample Blur (px)", 4, 0, 50),
        B("invertDensity", "Invert Density"),
        B("respectAlpha", "Respect Layer Alpha", True),
        F("alphaThreshold", "Alpha Threshold (%)", 4, 0, 90),
    ] + glow_params(22, 26) + finish_params(),
    [
        preset("default", "Default"),
        preset("terminal", "Terminal",
               {"colorMode": 1, "glyphColor": "#33FF66", "bgColor": "#020604",
                "scanlineAmount": 38, "scanlinePeriod": 3, "glowAmount": 62,
                "glowColor": "#33FF66", "glowTint": 60, "flickerAmount": 22}),
        preset("newsprint", "Newsprint",
               {"colorMode": 3, "glyphColor": "#111111", "bgColor": "#F2EDE3",
                "scanlineAmount": 0, "cellSizeX": 13, "cellSizeY": 16,
                "glowAmount": 0, "grainAmount": 16}),
        preset("block-matrix", "Block Matrix",
               {"charsetMode": 1, "cellSizeX": 22, "cellSizeY": 22,
                "glyphScale": 96, "densityContrast": 92, "glyphWeight": 130}),
        preset("dot-matrix", "Dot Matrix",
               {"charsetMode": 3, "cellSizeX": 15, "cellSizeY": 15,
                "colorMode": 2, "glyphColor": "#2244AA", "duoColor": "#FFCC33"}),
        preset("duo-poster", "Duo Poster",
               {"colorMode": 2, "glyphColor": "#7B2CBF", "duoColor": "#FFD60A",
                "bgColor": "#10002B", "densityContrast": 152,
                "outlineAmount": 55, "outlineColor": "#000000"}),
        preset("fine-print", "Fine Print",
               {"cellSizeX": 9, "cellSizeY": 11, "jitterAmount": 0,
                "scanlineAmount": 0, "glowAmount": 0, "sampleBlur": 2}),
        preset("bold-type", "Bold Type",
               {"cellSizeX": 34, "cellSizeY": 42, "glyphScale": 108,
                "glyphWeight": 150, "minDensity": 12, "densityContrast": 138,
                "shadowAmount": 65, "shadowOffsetX": 5, "shadowOffsetY": 6}),
        preset("gradient-type", "Gradient Type",
               {"colorMode": 4, "glyphColor": "#00C2FF", "duoColor": "#FF3DCB",
                "hueByDensity": 70, "glowAmount": 48}),
        preset("ring-glyphs", "Ring Glyphs",
               {"charsetMode": 5, "cellSizeX": 24, "cellSizeY": 24,
                "colorMode": 2, "glyphColor": "#0B3954", "duoColor": "#BFD7EA",
                "bgColor": "#07131C"}),
        preset("type-reveal", "Type Reveal",
               {"revealProgress": 55, "revealMode": 3, "flickerAmount": 30,
                "glowAmount": 55, "colorMode": 1, "glyphColor": "#FFE45E",
                "bgColor": "#0A0A05"}),
        preset("wave-type", "Wave Type",
               {"waveAmount": 9, "waveSpeed": 2.2, "rotationJitter": 16,
                "chromaticOffset": 45, "ccSaturation": 124}),
        preset("photo-type", "Photo Type",
               {"bgImageMix": 42, "bgOpacity": 70, "cellSizeX": 14,
                "cellSizeY": 17, "amount": 92, "ccContrast": 108}),
        preset("amber-crt", "Amber CRT",
               {"colorMode": 1, "glyphColor": "#FFB000", "bgColor": "#120800",
                "scanlineAmount": 48, "scanlinePeriod": 4, "glowAmount": 78,
                "glowColor": "#FFB000", "glowTint": 70, "vignetteAmount": 46,
                "flickerAmount": 16, "flickerSpeed": 12}),
    ],
    [(r"""
// 3x5 glyph masks for a density ramp (space . : - = + * # % @), bit = col+row*3.
float bg_glyph_bits(float level, float idx) {
    float mask = 0.0;
    int lv = int(clamp(floor(level + 0.5), 0.0, 9.0));
    if (lv == 1) mask = 4096.0;
    else if (lv == 2) mask = 4160.0;
    else if (lv == 3) mask = 448.0;
    else if (lv == 4) mask = 3640.0;
    else if (lv == 5) mask = 1488.0;
    else if (lv == 6) mask = 10753.0;
    else if (lv == 7) mask = 23537.0;
    else if (lv == 8) mask = 24445.0;
    else if (lv == 9) mask = 31727.0;
    return mod(floor(mask / exp2(idx)), 2.0);
}
float bg_glyph_mask(vec2 local, float density, int charset, float scaleMul) {
    vec2 gl = local / max(glyphScale * 0.01 * scaleMul, 0.05) + 0.5;
    float weight = glyphWeight * 0.01;
    if (charset == 1) {
        vec2 q = abs(local) * 2.0 / max(scaleMul, 0.2);
        float box = 1.0 - smoothstep(0.85, 0.95, max(q.x, q.y));
        return box * step(0.08, density) * clamp(density * 1.35 * weight, 0.0, 1.0);
    }
    if (charset == 2) {
        float bars = step(fract(gl.y * 5.0), density * weight);
        return bars * step(abs(local.x), 0.42 * scaleMul)
             * step(abs(local.y), 0.46 * scaleMul);
    }
    if (charset == 3) {
        float rad = density * 0.46 * weight * scaleMul;
        return 1.0 - smoothstep(rad - 0.05, rad + 0.05, length(local));
    }
    if (charset == 4) {
        float arm = density * 0.48 * scaleMul;
        float thick = (0.05 + density * 0.09) * weight;
        float cross = max(step(abs(local.x), thick) * step(abs(local.y), arm),
                          step(abs(local.y), thick) * step(abs(local.x), arm));
        return cross * step(0.05, density);
    }
    if (charset == 5) {
        float rad = (0.10 + density * 0.34) * scaleMul;
        float ringW = 0.045 * weight + density * 0.03;
        return (1.0 - smoothstep(ringW, ringW + 0.04, abs(length(local) - rad)))
             * step(0.06, density);
    }
    if (gl.x < 0.0 || gl.x >= 1.0 || gl.y < 0.0 || gl.y >= 1.0) return 0.0;
    float col = floor(gl.x * 3.0);
    float row = floor(gl.y * 5.0);
    float sub = bg_glyph_bits(density * 9.0, col + row * 3.0);
    vec2 subLocal = vec2(fract(gl.x * 3.0), fract(gl.y * 5.0)) - 0.5;
    float dotR = 0.32 * weight;
    float dotShape = 1.0 - smoothstep(dotR, dotR + 0.18 / edgeSharpness,
                                      max(abs(subLocal.x), abs(subLocal.y)));
    return sub * dotShape;
}
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_straight(fx_src(uv));
    vec2 p = fx_px(uv);
    vec2 cellSize = vec2(max(cellSizeX, 1.0), max(cellSizeY, 1.0));
    vec2 cellId = floor(p / cellSize);
    vec2 cellCentre = (cellId + 0.5) * cellSize;
    vec4 cellSrc = fx_straight(fx_src(fx_uv(cellCentre))) * 2.0;
    cellSrc += fx_straight(fx_src(fx_uv(cellCentre + vec2(sampleBlur, 0.0))));
    cellSrc += fx_straight(fx_src(fx_uv(cellCentre - vec2(sampleBlur, 0.0))));
    cellSrc += fx_straight(fx_src(fx_uv(cellCentre + vec2(0.0, sampleBlur))));
    cellSrc += fx_straight(fx_src(fx_uv(cellCentre - vec2(0.0, sampleBlur))));
    cellSrc /= 6.0;
    float lum = pow(clamp(fx_luma(cellSrc.rgb), 0.0, 1.0), gammaValue);
    float density = clamp((lum - 0.5) * (densityContrast * 0.01) + 0.5, 0.0, 1.0);
    if (invertDensity > 0.5) density = 1.0 - density;
    density = mix(minDensity * 0.01, maxDensity * 0.01, density);
    float cellRnd = fx_hash(cellId + float(seed) * 0.41);
    vec2 jit = (fx_hash2(cellId + float(seed) * 0.41) - 0.5)
             * jitterAmount * 0.01 * cellSize * 0.5;
    vec2 localPx = p - cellCentre - jit;
    localPx.x += sin(p.y / max(cellSize.y * 2.2, 1.0)
                     + aurea.time.x * waveSpeed * 2.4) * waveAmount;
    vec2 local = localPx / cellSize;
    if (rotationJitter > 0.05) {
        local = fx_rot(local, (cellRnd - 0.5) * rotationJitter * 0.0174533);
    }
    int charset = int(floor(charsetMode + 0.5));
    float glyph = bg_glyph_mask(local, density, charset, 1.0);
    float outline = bg_glyph_mask(local, density, charset, 1.22);
    vec2 shadowLocal = (localPx - vec2(shadowOffsetX, shadowOffsetY)) / cellSize;
    float shadow = bg_glyph_mask(shadowLocal, density, charset, 1.0);
    float revealKey = fx_uv(cellCentre).x;
    int rmode = int(floor(revealMode + 0.5));
    if (rmode == 1) revealKey = fx_uv(cellCentre).y;
    else if (rmode == 2) revealKey = length(fx_uv(cellCentre) - 0.5) * 1.42;
    else if (rmode == 3) revealKey = cellRnd;
    else if (rmode == 4) revealKey = 1.0 - density;
    float reveal = 1.0 - smoothstep(revealProgress * 0.01 - 0.03,
                                    revealProgress * 0.01 + 0.01, revealKey);
    if (revealProgress >= 99.5) reveal = 1.0;
    glyph *= reveal;
    outline *= reveal;
    shadow *= reveal;
    vec3 glyphRgb = cellSrc.rgb;
    int cmode = int(floor(colorMode + 0.5));
    if (cmode == 1 || cmode == 3) glyphRgb = glyphColor.rgb;
    else if (cmode == 2) glyphRgb = mix(glyphColor.rgb, duoColor.rgb, density);
    else if (cmode == 4) {
        glyphRgb = mix(glyphColor.rgb, duoColor.rgb,
                       clamp(fx_uv(cellCentre).y * 0.7 + density * 0.3, 0.0, 1.0));
    }
    if (hueByDensity > 0.05) {
        vec3 hsv = fx_rgb2hsv(fx_srgb(glyphRgb));
        hsv.x = fract(hsv.x + density * hueByDensity / 360.0);
        glyphRgb = fx_lin(fx_hsv2rgb(hsv));
    }
    if (flickerAmount > 0.05) {
        float ft = floor(aurea.time.x * flickerSpeed);
        float fl = fx_hash(cellId + vec2(ft * 3.17, float(seed) * 0.29));
        glyphRgb *= 1.0 - step(0.86, fl) * flickerAmount * 0.01;
    }
    vec3 bg = mix(bgColor.rgb, src.rgb, bgImageMix * 0.01);
    vec3 rgb = bg;
    rgb = mix(rgb, shadowColor.rgb, clamp(shadow * shadowAmount * 0.01, 0.0, 1.0));
    rgb = mix(rgb, outlineColor.rgb,
              clamp(outline * outlineAmount * 0.01, 0.0, 1.0));
    rgb = mix(rgb, glyphRgb, clamp(glyph, 0.0, 1.0));
    if (chromaticOffset > 0.05) {
        float fringe = clamp(outline - glyph, 0.0, 1.0) * chromaticOffset * 0.01;
        rgb.r += fringe * 0.35;
        rgb.b += fringe * 0.35;
        rgb.g -= fringe * 0.12;
    }
    float scan = 0.5 + 0.5 * sin(p.y * 6.2831 / max(scanlinePeriod, 1.0));
    rgb *= 1.0 - scan * scanlineAmount * 0.004;
    float alpha = fx_inlayer(uv);
    if (respectAlpha > 0.5) {
        float thr = alphaThreshold * 0.01;
        alpha = smoothstep(thr, thr + 0.12, cellSrc.a);
    }
    alpha *= mix(bgOpacity * 0.01, 1.0, clamp(max(glyph, shadow), 0.0, 1.0));
    return fx_out(vec4(max(rgb, vec3(0.0)), clamp(alpha, 0.0, 1.0)));
}
""", None),
     (GLOW_PASS, 0.25),
     (GLOW_FINAL, None)],
    96,
))

# ---------------------------------------------------------------- Retro Dither
PLUGINS.append(plugin(
    "retro-dither", "BGRA Entertainment", "bgra-entertainment", "Retro Dither",
    "BGRA Stylize",
    "Retro ordered, halftone, line and crosshatch dithering with custom and "
    "classic palettes, per-channel threshold bias, CRT curvature, scanlines, "
    "chromatic aberration, phosphor echo, glow and finish.",
    [
        E("paletteMode", "Palette",
          ["Custom Duo", "Custom Quad", "Game Boy", "CGA", "Monochrome",
           "Sepia", "Sunset", "Ocean"]),
        C("colorA", "Palette Color A (Dark)", "#0F0F1A"),
        C("colorB", "Palette Color B", "#3A6EA5"),
        C("colorC", "Palette Color C", "#C0D6DF"),
        C("colorD", "Palette Color D (Light)", "#F4F1DE"),
        F("paletteMix", "Palette / Original Mix (%)", 0, 0, 100),
        E("patternMode", "Dither Pattern",
          ["Bayer 2x2", "Bayer 4x4", "Bayer 8x8", "Bayer 16x16", "Halftone",
           "Checker", "Noise", "Lines", "Crosshatch"]),
        F("ditherScaleX", "Dither Scale X (px)", 3, 1, 28),
        F("ditherScaleY", "Dither Scale Y (px)", 3, 1, 28),
        F("ditherAmount", "Dither Amount (%)", 90, 0, 220),
        F("threshold", "Threshold (%)", 50, 0, 100),
        I("levels", "Levels", 4, 2, 24),
        E("channelMode", "Channel Mode", ["Luminance", "RGB"]),
        F("preContrast", "Pre Contrast (%)", 110, 20, 280),
        F("preBrightness", "Pre Brightness (%)", 100, 0, 220),
        F("gammaValue", "Pre Gamma", 1, 0.3, 3),
        F("preSaturation", "Pre Saturation (%)", 100, 0, 220),
        B("invertDither", "Invert"),
        A("halftoneAngle", "Halftone Angle", 15),
        F("dotSharpness", "Dot Sharpness", 1.8, 0.3, 6),
        E("dotShape", "Dot Shape", ["Round", "Square", "Diamond"]),
        A("patternRotation", "Pattern Rotation", 0),
        F("patternOffsetX", "Pattern Offset X (px)", 0, -100, 100),
        F("patternOffsetY", "Pattern Offset Y (px)", 0, -100, 100),
        F("biasR", "Threshold Bias Red (%)", 0, -50, 50),
        F("biasG", "Threshold Bias Green (%)", 0, -50, 50),
        F("biasB", "Threshold Bias Blue (%)", 0, -50, 50),
        F("errorAmount", "Error Diffusion Feel (%)", 0, 0, 100),
        F("blurAmount", "Pre Blur (px)", 0, 0, 24),
        F("edgeEnhance", "Edge Enhance (%)", 0, 0, 200),
        F("scanlineAmount", "Scanlines (%)", 0, 0, 100),
        F("scanlinePeriod", "Scanline Period (px)", 3, 1, 16),
        F("crtCurvature", "CRT Curvature (%)", 0, 0, 100),
        F("chromaticAberration", "Chromatic Aberration (px)", 0, 0, 30),
        F("interlaceAmount", "Interlace (%)", 0, 0, 100),
        F("flickerAmount", "Flicker (%)", 0, 0, 100),
        F("phosphorAmount", "Phosphor Echo (%)", 0, 0, 100),
        B("respectAlpha", "Respect Layer Alpha", True),
        F("alphaThreshold", "Alpha Threshold (%)", 4, 0, 90),
    ] + glow_params(0, 30) + finish_params(),
    [
        preset("default", "Default"),
        preset("game-boy", "Game Boy",
               {"paletteMode": 2, "patternMode": 1, "ditherScaleX": 4,
                "ditherScaleY": 4, "levels": 4, "ccSaturation": 96}),
        preset("cga", "CGA",
               {"paletteMode": 3, "patternMode": 1, "ditherScaleX": 3,
                "ditherScaleY": 3, "preContrast": 126, "biasR": 6, "biasB": -6}),
        preset("newsprint", "Newsprint Halftone",
               {"paletteMode": 4, "patternMode": 4, "ditherScaleX": 7,
                "ditherScaleY": 7, "levels": 2, "halftoneAngle": 22,
                "grainAmount": 14}),
        preset("one-bit", "1-Bit",
               {"paletteMode": 4, "patternMode": 2, "levels": 2,
                "ditherScaleX": 2, "ditherScaleY": 2, "preContrast": 142}),
        preset("sepia-print", "Sepia Print",
               {"paletteMode": 5, "patternMode": 4, "ditherScaleX": 6,
                "ditherScaleY": 6, "levels": 5, "dotShape": 2,
                "ccTemperature": 18}),
        preset("neon-duo", "Neon Duo",
               {"paletteMode": 0, "colorA": "#12002F", "colorB": "#00F5D4",
                "patternMode": 2, "ditherScaleX": 3, "ditherScaleY": 3,
                "glowAmount": 58, "glowColor": "#00F5D4", "glowTint": 62}),
        preset("rgb-crush", "RGB Crush",
               {"channelMode": 1, "levels": 3, "patternMode": 1,
                "preSaturation": 138, "paletteMix": 85, "biasR": 8,
                "biasG": -4, "biasB": 10}),
        preset("sunset-poster", "Sunset Poster",
               {"paletteMode": 6, "patternMode": 3, "levels": 6,
                "ditherScaleX": 4, "ditherScaleY": 4, "ccSaturation": 122,
                "vignetteAmount": 30}),
        preset("ocean-print", "Ocean Print",
               {"paletteMode": 7, "patternMode": 4, "halftoneAngle": -18,
                "dotShape": 1, "ditherScaleX": 8, "ditherScaleY": 8,
                "levels": 5}),
        preset("crosshatch-ink", "Crosshatch Ink",
               {"patternMode": 8, "paletteMode": 4, "levels": 3,
                "ditherScaleX": 6, "ditherScaleY": 6, "preContrast": 128,
                "grainAmount": 18}),
        preset("line-screen", "Line Screen",
               {"patternMode": 7, "paletteMode": 1, "ditherScaleY": 5,
                "patternRotation": 24, "levels": 5}),
        preset("crt-terminal", "CRT Terminal",
               {"paletteMode": 0, "colorA": "#021207", "colorB": "#39FF6A",
                "patternMode": 1, "scanlineAmount": 46, "crtCurvature": 42,
                "chromaticAberration": 5, "interlaceAmount": 35,
                "flickerAmount": 18, "phosphorAmount": 42,
                "glowAmount": 66, "glowColor": "#39FF6A", "glowTint": 65,
                "vignetteAmount": 48}),
        preset("error-diffusion", "Error Diffusion Feel",
               {"patternMode": 6, "errorAmount": 78, "levels": 5,
                "paletteMode": 1, "blurAmount": 3, "edgeEnhance": 45}),
    ],
    [(r"""
float bg_bayer2(vec2 a) {
    a = floor(a);
    return fract(a.x * 0.5 + a.y * a.y * 0.75);
}
float bg_bayer4(vec2 a) { return bg_bayer2(a * 0.5) * 0.25 + bg_bayer2(a); }
float bg_bayer8(vec2 a) { return bg_bayer4(a * 0.5) * 0.25 + bg_bayer2(a); }
float bg_bayer16(vec2 a) { return bg_bayer8(a * 0.5) * 0.25 + bg_bayer2(a); }
vec3 bg_palette(float t, int mode) {
    vec3 c0 = colorA.rgb; vec3 c1 = colorB.rgb;
    vec3 c2 = colorC.rgb; vec3 c3 = colorD.rgb;
    if (mode == 2) {
        c0 = fx_lin(vec3(0.06, 0.22, 0.06)); c1 = fx_lin(vec3(0.19, 0.38, 0.19));
        c2 = fx_lin(vec3(0.55, 0.67, 0.12)); c3 = fx_lin(vec3(0.61, 0.74, 0.06));
    } else if (mode == 3) {
        c0 = vec3(0.0); c1 = fx_lin(vec3(0.0, 0.67, 0.67));
        c2 = fx_lin(vec3(0.67, 0.0, 0.67)); c3 = fx_lin(vec3(0.67, 0.67, 0.67));
    } else if (mode == 4) {
        c0 = vec3(0.0); c1 = vec3(0.18); c2 = vec3(0.5); c3 = vec3(1.0);
    } else if (mode == 5) {
        c0 = fx_lin(vec3(0.16, 0.09, 0.04)); c1 = fx_lin(vec3(0.42, 0.27, 0.13));
        c2 = fx_lin(vec3(0.72, 0.55, 0.35)); c3 = fx_lin(vec3(0.95, 0.88, 0.72));
    } else if (mode == 6) {
        c0 = fx_lin(vec3(0.13, 0.05, 0.25)); c1 = fx_lin(vec3(0.72, 0.16, 0.35));
        c2 = fx_lin(vec3(0.98, 0.45, 0.16)); c3 = fx_lin(vec3(1.0, 0.85, 0.42));
    } else if (mode == 7) {
        c0 = fx_lin(vec3(0.02, 0.10, 0.22)); c1 = fx_lin(vec3(0.05, 0.36, 0.55));
        c2 = fx_lin(vec3(0.16, 0.68, 0.72)); c3 = fx_lin(vec3(0.85, 0.97, 0.94));
    }
    if (mode == 0) return mix(c0, c1, clamp(t, 0.0, 1.0));
    float x = clamp(t, 0.0, 1.0) * 3.0;
    if (x < 1.0) return mix(c0, c1, x);
    if (x < 2.0) return mix(c1, c2, x - 1.0);
    return mix(c2, c3, x - 2.0);
}
vec4 aurea_main(vec2 uv) {
    vec2 suv = uv;
    vec2 luv = aurea_layer_uv(uv);
    if (crtCurvature > 0.05) {
        vec2 cc = luv - 0.5;
        float r2 = dot(cc, cc);
        vec2 warped = 0.5 + cc * (1.0 + crtCurvature * 0.01 * r2 * 0.85);
        suv = aurea_uv_from_layer(warped);
    }
    vec2 p = fx_px(suv);
    vec4 src = fx_straight(fx_src(suv));
    if (chromaticAberration > 0.05) {
        vec2 dir = normalize(luv - 0.5 + vec2(1e-4));
        float ca = chromaticAberration * length(luv - 0.5) * 2.0;
        src.r = fx_straight(fx_src(suv + fx_uv(dir * ca))).r;
        src.b = fx_straight(fx_src(suv - fx_uv(dir * ca))).b;
    }
    vec3 rgb = src.rgb;
    if (blurAmount > 0.05 || edgeEnhance > 0.05) {
        vec4 blurred = fx_straight(fx_blur_src(suv, max(blurAmount, 2.0), 16));
        if (blurAmount > 0.05) rgb = mix(rgb, blurred.rgb, 0.72);
        rgb += (src.rgb - blurred.rgb) * edgeEnhance * 0.01;
    }
    if (phosphorAmount > 0.05) {
        vec4 echo = fx_straight(fx_src(suv + fx_uv(vec2(-7.0, 2.0))));
        rgb = mix(rgb, echo.rgb * vec3(0.55, 1.05, 0.62),
                  phosphorAmount * 0.004);
    }
    float lum0 = fx_luma(rgb);
    rgb = mix(vec3(lum0), rgb, preSaturation * 0.01);
    rgb = ((rgb - 0.5) * (preContrast * 0.01) + 0.5) * (preBrightness * 0.01);
    rgb = pow(max(rgb, vec3(0.0)), vec3(gammaValue));
    vec2 rp = fx_rot(p - vec2(patternOffsetX, patternOffsetY), -patternRotation);
    vec2 cell = floor(rp / vec2(max(ditherScaleX, 1.0), max(ditherScaleY, 1.0)));
    int pattern = int(floor(patternMode + 0.5));
    float thresh = 0.5;
    if (pattern == 0) thresh = bg_bayer2(cell);
    else if (pattern == 1) thresh = bg_bayer4(cell);
    else if (pattern == 2) thresh = bg_bayer8(cell);
    else if (pattern == 3) thresh = bg_bayer16(cell);
    else if (pattern == 5) thresh = mod(cell.x + cell.y, 2.0) * 0.75 + 0.125;
    else if (pattern == 6) thresh = fx_hash(cell + float(seed) * 0.53);
    else if (pattern == 7) thresh = fract(rp.y / max(ditherScaleY, 1.0));
    float lv = max(float(levels) - 1.0, 1.0);
    float bias = (threshold - 50.0) * 0.01;
    float dith = (thresh - 0.5) * (ditherAmount * 0.01) / lv;
    if (errorAmount > 0.05) {
        float neighbour = fx_luma(fx_straight(
            fx_src(suv + fx_uv(vec2(ditherScaleX, 0.0)))).rgb);
        dith += (fx_luma(rgb) - neighbour) * errorAmount * 0.006;
    }
    vec3 outRgb;
    int pmode = int(floor(paletteMode + 0.5));
    if (pattern == 4) {
        vec2 hp = fx_rot(p, -halftoneAngle)
                / vec2(max(ditherScaleX * 2.2, 1.0), max(ditherScaleY * 2.2, 1.0));
        vec2 local = fract(hp) - 0.5;
        float lum = clamp(fx_luma(rgb) + dith * 0.35 - bias, 0.0, 1.0);
        if (invertDither > 0.5) lum = 1.0 - lum;
        float rad = sqrt(clamp(lum, 0.0, 1.0)) * 0.62;
        int dshape = int(floor(dotShape + 0.5));
        float dd = length(local);
        if (dshape == 1) dd = max(abs(local.x), abs(local.y)) * 1.18;
        else if (dshape == 2) dd = (abs(local.x) + abs(local.y)) * 0.85;
        float dotMask = 1.0 - smoothstep(rad - 0.06 / dotSharpness,
                                         rad + 0.06 / dotSharpness, dd);
        float q = floor(clamp(dotMask, 0.0, 1.0) * lv + 0.5) / lv;
        outRgb = bg_palette(q, pmode);
        if (channelMode > 0.5) outRgb = mix(colorA.rgb, rgb, q);
    } else if (pattern == 8) {
        float lum = clamp(fx_luma(rgb) - bias, 0.0, 1.0);
        if (invertDither > 0.5) lum = 1.0 - lum;
        vec2 hp = rp / vec2(max(ditherScaleX, 1.0), max(ditherScaleY, 1.0));
        float line1 = step(fract(hp.x + hp.y), lum);
        float line2 = step(fract(hp.x - hp.y), clamp(lum * 1.5 - 0.45, 0.0, 1.0));
        float ink = clamp(line1 * 0.72 + line2 * 0.55, 0.0, 1.0);
        float q = floor(ink * lv + 0.5) / lv;
        outRgb = bg_palette(q, pmode);
    } else if (channelMode > 0.5) {
        vec3 biasV = vec3(biasR, biasG, biasB) * 0.01;
        vec3 qv = clamp(rgb + dith - bias - biasV, 0.0, 1.0);
        outRgb = floor(qv * lv + 0.5) / lv;
        if (invertDither > 0.5) outRgb = 1.0 - outRgb;
        outRgb = mix(bg_palette(fx_luma(outRgb), pmode), outRgb,
                     clamp(0.35 + paletteMix * 0.01, 0.0, 1.0));
    } else {
        float lum = clamp(fx_luma(rgb) + dith - bias, 0.0, 1.0);
        float q = floor(lum * lv + 0.5) / lv;
        if (invertDither > 0.5) q = 1.0 - q;
        outRgb = bg_palette(q, pmode);
        vec3 quantised = floor(clamp(rgb, 0.0, 1.0) * lv + 0.5) / lv;
        outRgb = mix(outRgb, quantised, paletteMix * 0.01);
    }
    float scan = 0.5 + 0.5 * sin(p.y * 6.2831 / max(scanlinePeriod, 1.0));
    outRgb *= 1.0 - scan * scanlineAmount * 0.0045;
    if (interlaceAmount > 0.05) {
        float row = mod(floor(p.y / max(scanlinePeriod, 1.0)), 2.0);
        outRgb *= 1.0 - row * interlaceAmount * 0.004;
    }
    if (flickerAmount > 0.05) {
        float fl = fx_hash(vec2(floor(aurea.time.x * 24.0), float(seed)));
        outRgb *= 1.0 + (fl - 0.5) * flickerAmount * 0.004;
    }
    float alpha = fx_inlayer(suv);
    if (respectAlpha > 0.5) {
        float thr = alphaThreshold * 0.01;
        alpha = smoothstep(thr, thr + 0.12, src.a);
    }
    if (crtCurvature > 0.05) {
        vec2 cc = aurea_layer_uv(suv) - 0.5;
        alpha *= 1.0 - smoothstep(0.48, 0.52, max(abs(cc.x), abs(cc.y)));
    }
    return fx_out(vec4(max(outRgb, vec3(0.0)), clamp(alpha, 0.0, 1.0)));
}
""", None),
     (GLOW_PASS, 0.25),
     (GLOW_FINAL, None)],
    64,
))

# ---------------------------------------------------------------- Bevelizer
PLUGINS.append(plugin(
    "bevelizer", "Dragoy", "dragoy", "Bevelizer", "Dragoy Stylize",
    "Bevel and emboss from alpha and luminance height with profile curve, "
    "inner bevel, texture and brushed-metal height detail, chrome reflection, "
    "fresnel, drop shadow, glow and a full colour finish.",
    [
        F("bevelSize", "Bevel Size (px)", 14, 1, 90),
        F("bevelDepth", "Bevel Depth (%)", 120, 0, 420),
        A("lightAngle", "Light Angle", -45),
        F("lightElevation", "Light Elevation (%)", 55, 2, 100),
        C("highlightColor", "Highlight Color", "#FFFFFF"),
        F("highlightAmount", "Highlight Intensity (%)", 85, 0, 320),
        C("shadowColor", "Shadow Color", "#000000"),
        F("shadowAmount", "Shadow Intensity (%)", 80, 0, 320),
        F("smoothness", "Smoothness (px)", 6, 0, 44),
        E("profileMode", "Edge Profile", ["Round", "Linear", "Sharp", "Step"]),
        CURVE("profileCurve", "Profile Curve"),
        E("heightSource", "Height Source",
          ["Alpha", "Luminance", "Alpha + Luminance", "Red Channel"]),
        F("heightContrast", "Height Contrast (%)", 110, 20, 320),
        F("heightGamma", "Height Gamma", 1, 0.3, 3),
        B("invertHeight", "Invert Height"),
        E("bevelMode", "Bevel Mode", ["Outer", "Inner", "Emboss"]),
        F("ambientAmount", "Ambient (%)", 45, 0, 160),
        F("specularAmount", "Specular (%)", 35, 0, 240),
        F("specularSharpness", "Specular Sharpness", 24, 2, 160),
        C("specularColor", "Specular Color", "#FFFFFF"),
        F("baseMix", "Keep Original (%)", 72, 0, 100),
        F("innerBevelAmount", "Inner Bevel (%)", 0, 0, 200),
        F("normalStrengthX", "Normal Strength X (%)", 100, 0, 300),
        F("normalStrengthY", "Normal Strength Y (%)", 100, 0, 300),
        E("heightQuality", "Height Quality", ["Draft", "Good", "Best"]),
        F("textureAmount", "Texture Height (%)", 0, 0, 100),
        F("textureScale", "Texture Scale (px)", 28, 3, 200),
        F("brushedAmount", "Brushed Metal (%)", 0, 0, 100),
        A("brushedAngle", "Brushed Angle", 0),
        F("chromeAmount", "Chrome Reflection (%)", 0, 0, 200),
        C("chromeColorA", "Chrome Sky Color", "#BFE3FF"),
        C("chromeColorB", "Chrome Ground Color", "#2A2A33"),
        F("fresnelAmount", "Fresnel Rim (%)", 0, 0, 200),
        C("fresnelColor", "Fresnel Color", "#9FE8FF"),
        F("dropShadowAmount", "Drop Shadow (%)", 0, 0, 100),
        F("dropShadowOffsetX", "Drop Shadow X (px)", 8, -80, 80),
        F("dropShadowOffsetY", "Drop Shadow Y (px)", 10, -80, 80),
        F("dropShadowBlur", "Drop Shadow Blur (px)", 12, 0, 80),
        C("dropShadowColor", "Drop Shadow Color", "#000000"),
    ] + glow_params(0, 40) + finish_params(),
    [
        preset("default", "Default"),
        preset("classic-emboss", "Classic Emboss",
               {"bevelMode": 2, "baseMix": 25, "heightSource": 1,
                "smoothness": 3, "heightQuality": 2}),
        preset("chrome-edge", "Chrome Edge",
               {"specularAmount": 130, "specularSharpness": 72,
                "highlightAmount": 145, "profileMode": 2, "ccSaturation": 62,
                "chromeAmount": 95}),
        preset("soft-pillow", "Soft Pillow",
               {"bevelSize": 32, "smoothness": 19, "bevelDepth": 70,
                "highlightAmount": 55, "shadowAmount": 45,
                "innerBevelAmount": 40}),
        preset("hard-chisel", "Hard Chisel",
               {"profileMode": 2, "smoothness": 1, "bevelDepth": 195,
                "bevelSize": 10, "heightQuality": 2}),
        preset("gold-bevel", "Gold Bevel",
               {"highlightColor": "#FFE9A8", "shadowColor": "#4A2C00",
                "specularAmount": 85, "specularColor": "#FFD700",
                "ccSaturation": 126, "chromeAmount": 45,
                "chromeColorA": "#FFF2C4", "chromeColorB": "#5C3A00"}),
        preset("inner-shadow", "Inner Shadow",
               {"bevelMode": 1, "highlightAmount": 35, "shadowAmount": 125,
                "lightAngle": 135, "innerBevelAmount": 70}),
        preset("neon-rim", "Neon Rim",
               {"highlightColor": "#00E5FF", "shadowColor": "#FF00A8",
                "highlightAmount": 155, "shadowAmount": 112, "baseMix": 45,
                "fresnelAmount": 95, "fresnelColor": "#00E5FF",
                "glowAmount": 72}),
        preset("brushed-steel", "Brushed Steel",
               {"brushedAmount": 72, "brushedAngle": 18, "ccSaturation": 28,
                "specularAmount": 95, "textureAmount": 22,
                "textureScale": 9, "chromeAmount": 55}),
        preset("stone-carve", "Stone Carve",
               {"textureAmount": 68, "textureScale": 36, "bevelDepth": 165,
                "ambientAmount": 34, "ccSaturation": 55, "grainAmount": 18,
                "dropShadowAmount": 45}),
        preset("glass-bevel", "Glass Bevel",
               {"baseMix": 88, "highlightAmount": 120, "fresnelAmount": 130,
                "fresnelColor": "#D8F6FF", "specularSharpness": 96,
                "smoothness": 10, "glowAmount": 38}),
        preset("deep-emboss-shadow", "Deep Emboss + Shadow",
               {"bevelSize": 24, "bevelDepth": 210, "dropShadowAmount": 72,
                "dropShadowOffsetX": 14, "dropShadowOffsetY": 18,
                "dropShadowBlur": 20, "innerBevelAmount": 55}),
        preset("stepped-terrace", "Stepped Terrace",
               {"profileMode": 3, "heightSource": 1, "bevelSize": 20,
                "smoothness": 2, "ccSaturation": 118}),
        preset("warm-copper", "Warm Copper",
               {"highlightColor": "#FFC9A3", "shadowColor": "#3D1402",
                "chromeAmount": 62, "chromeColorA": "#FFE0C2",
                "chromeColorB": "#4A1E05", "ccTemperature": 26,
                "brushedAmount": 38}),
    ],
    [(r"""
float dg_height(vec4 straight) {
    int mode = int(floor(heightSource + 0.5));
    float h = straight.a;
    if (mode == 1) h = fx_luma(straight.rgb) * straight.a;
    else if (mode == 2) h = straight.a * (0.35 + 0.65 * fx_luma(straight.rgb));
    else if (mode == 3) h = straight.r * straight.a;
    h = clamp((h - 0.5) * (heightContrast * 0.01) + 0.5, 0.0, 1.0);
    h = pow(h, heightGamma);
    if (invertHeight > 0.5) h = 1.0 - h;
    return h;
}
float dg_height_at(vec2 uv, vec2 offPx) {
    // Bounded probe: 1/2/4 taps by quality (9 probes max => <=36 taps).
    int taps = heightQuality > 1.5 ? 4 : (heightQuality > 0.5 ? 2 : 1);
    vec4 acc = vec4(0.0);
    for (int k = 0; k < 4; ++k) {
        if (k >= taps) break;
        float ang = float(k) * 2.39996323;
        vec2 jitter = smoothness > 0.05 && taps > 1
            ? vec2(cos(ang), sin(ang)) * smoothness * 0.55 : vec2(0.0);
        acc += fx_straight(fx_src(uv + fx_uv(offPx + jitter)));
    }
    return dg_height(acc / float(taps));
}
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_straight(fx_src(uv));
    vec2 p = fx_px(uv);
    float bs = max(bevelSize, 1.0);
    float hC = dg_height_at(uv, vec2(0.0));
    float hL = dg_height_at(uv, vec2(-bs, 0.0));
    float hR = dg_height_at(uv, vec2(bs, 0.0));
    float hU = dg_height_at(uv, vec2(0.0, -bs));
    float hD = dg_height_at(uv, vec2(0.0, bs));
    vec2 grad = vec2(hR - hL, hD - hU);
    if (innerBevelAmount > 0.05) {
        float ib = max(bs * 0.32, 1.0);
        vec2 innerGrad = vec2(dg_height_at(uv, vec2(ib, 0.0))
                            - dg_height_at(uv, vec2(-ib, 0.0)),
                              dg_height_at(uv, vec2(0.0, ib))
                            - dg_height_at(uv, vec2(0.0, -ib)));
        grad -= innerGrad * innerBevelAmount * 0.006;
    }
    if (textureAmount > 0.05) {
        vec2 tq = p / max(textureScale, 1.0) + float(seed) * 0.23;
        float texC = fx_fbm(tq, 4);
        vec2 texGrad = vec2(fx_fbm(tq + vec2(0.35, 0.0), 4) - texC,
                            fx_fbm(tq + vec2(0.0, 0.35), 4) - texC);
        grad += texGrad * textureAmount * 0.012 * src.a;
    }
    grad += (fx_hash2(fx_px(uv) + float(seed)) - 0.5) * 0.004;
    int profile = int(floor(profileMode + 0.5));
    if (profile == 0) grad *= 1.0 - clamp(abs(hC - 0.5) * 1.4, 0.0, 0.85);
    else if (profile == 2) grad = sign(grad) * pow(abs(grad), vec2(0.55));
    else if (profile == 3) grad = floor(grad * 4.0 + 0.5) * 0.25;
    float gradMag = length(grad);
    if (gradMag > 0.0001) {
        grad *= clamp(profileCurve(clamp(gradMag, 0.0, 1.0))
                      / max(gradMag, 0.001), 0.0, 3.0) * 0.62
              + 0.38;
    }
    int bmode = int(floor(bevelMode + 0.5));
    if (bmode == 1) grad = -grad;
    grad *= vec2(normalStrengthX, normalStrengthY) * 0.01;
    float depth = bevelDepth * 0.01;
    vec3 normal = normalize(vec3(-grad.x * depth * 2.4, -grad.y * depth * 2.4, 1.0));
    float elev = clamp(lightElevation * 0.01, 0.02, 1.0);
    vec2 lightXY = fx_dir(lightAngle) * sqrt(max(1.0 - elev * elev, 0.0));
    vec3 lightDir = normalize(vec3(lightXY.x, lightXY.y, elev));
    float diffuse = dot(normal, lightDir);
    float hi = clamp(diffuse, 0.0, 1.0);
    float sh = clamp(-diffuse, 0.0, 1.0);
    vec3 halfVec = normalize(lightDir + vec3(0.0, 0.0, 1.0));
    float spec = pow(clamp(dot(normal, halfVec), 0.0, 1.0), specularSharpness);
    float edgeBand = clamp(length(grad) * 2.2, 0.0, 1.0);
    vec3 rgb = src.rgb * (ambientAmount * 0.01 + (1.0 - ambientAmount * 0.01)
                          * clamp(diffuse * 0.5 + 0.5, 0.0, 1.4));
    rgb = mix(rgb, src.rgb, baseMix * 0.01);
    rgb += highlightColor.rgb * hi * edgeBand * highlightAmount * 0.008;
    rgb = mix(rgb, shadowColor.rgb, clamp(sh * edgeBand * shadowAmount * 0.008,
                                           0.0, 0.92));
    rgb += specularColor.rgb * spec * edgeBand * specularAmount * 0.01;
    if (brushedAmount > 0.05) {
        vec2 bq = fx_rot(p, -brushedAngle);
        float brush = fx_noise(vec2(bq.x * 0.012, bq.y * 0.85)
                               + float(seed) * 0.31) - 0.5;
        rgb *= 1.0 + brush * brushedAmount * 0.006;
        rgb += specularColor.rgb * max(brush, 0.0) * brushedAmount * 0.002
             * edgeBand;
    }
    if (chromeAmount > 0.05) {
        vec3 env = mix(chromeColorB.rgb, chromeColorA.rgb,
                       clamp(normal.y * 0.5 + 0.5, 0.0, 1.0));
        env *= 0.65 + 0.7 * pow(clamp(dot(normal, halfVec), 0.0, 1.0), 3.0);
        rgb = mix(rgb, env, clamp(edgeBand * chromeAmount * 0.006, 0.0, 0.92));
    }
    if (fresnelAmount > 0.05) {
        float fres = pow(clamp(1.0 - normal.z, 0.0, 1.0), 2.2);
        rgb += fresnelColor.rgb * fres * fresnelAmount * 0.008;
    }
    float alpha = max(src.a, edgeBand * 0.35 * step(0.001, hC));
    if (dropShadowAmount > 0.05) {
        vec2 shadowUv = uv - fx_uv(vec2(dropShadowOffsetX, dropShadowOffsetY));
        float shadowA = fx_blur_src(shadowUv, max(dropShadowBlur, 0.5), 24).a;
        float shadowMask = clamp(shadowA * dropShadowAmount * 0.01
                                 * (1.0 - alpha), 0.0, 1.0);
        rgb = mix(dropShadowColor.rgb, rgb, clamp(alpha + (1.0 - shadowMask), 0.0, 1.0));
        alpha = max(alpha, shadowMask);
    }
    return fx_out(vec4(max(rgb, vec3(0.0)), clamp(alpha, 0.0, 1.0)));
}
""", None),
     (GLOW_PASS, 0.25),
     (GLOW_FINAL, None)],
    260,
))

# ---------------------------------------------------------------- Tracery
PLUGINS.append(plugin(
    "tracery", "Dragoy", "dragoy", "Tracery", "Dragoy Stylize",
    "Glowing traced contour lines from multi-scale image edges and luminance "
    "bands, with dash, pulse, sparkle, secondary trace, region fill, reveal "
    "animation, chromatic offset, glow and a full colour finish.",
    [
        F("edgeThreshold", "Edge Threshold (%)", 16, 0, 90),
        F("edgeSoftness", "Edge Softness (%)", 22, 1, 100),
        F("lineWidth", "Line Width (px)", 2.2, 0.5, 26),
        C("lineColor", "Line Color", "#7FE7FF"),
        F("lineIntensity", "Line Intensity (%)", 120, 0, 340),
        E("traceMode", "Trace Mode",
          ["Luminance Edges", "Color Edges", "Contour Bands", "Alpha Edges"]),
        F("contourCount", "Contour Bands", 10, 2, 48),
        F("contourSoftness", "Contour Softness (%)", 35, 1, 100),
        F("traceProgress", "Trace Progress (%)", 100, 0, 100),
        F("animateSpeed", "Reveal Speed (cycles/s)", 0, 0, 2),
        F("animatePhase", "Reveal Phase (%)", 0, 0, 100),
        E("revealMode", "Reveal By", ["Luminance", "Left to Right", "Radial", "Noise"]),
        F("revealSoftness", "Reveal Softness (%)", 8, 0, 60),
        F("backgroundMix", "Background Mix (%)", 28, 0, 100),
        C("bgColor", "Background Color", "#05070D"),
        F("bgSaturation", "Background Saturation (%)", 45, 0, 160),
        F("bgBlur", "Background Blur (px)", 0, 0, 60),
        F("chromaticOffset", "Chromatic Offset (px)", 1.5, 0, 26),
        F("hueShift", "Hue Shift by Luma (deg)", 0, 0, 360),
        F("noiseBreakup", "Noise Breakup (%)", 12, 0, 100),
        F("breakupScale", "Breakup Scale (px)", 26, 4, 220),
        F("lineSharpness", "Line Sharpness", 1.8, 0.4, 6),
        B("invertEdges", "Invert Edges"),
        F("edgeBlur", "Edge Pre-Blur (px)", 1.5, 0, 24),
        F("detailAmount", "Detail Trace (%)", 35, 0, 100),
        F("detailScale", "Detail Scale (%)", 220, 110, 500),
        F("lineTaper", "Line Taper by Luma (%)", 0, 0, 100),
        F("dashAmount", "Dash Amount (%)", 0, 0, 100),
        F("dashLength", "Dash Length (px)", 42, 4, 240),
        F("dashSpeed", "Dash Speed", 0.6, 0, 4),
        F("pulseAmount", "Pulse Amount (%)", 0, 0, 100),
        F("pulseSpeed", "Pulse Speed (Hz)", 0.8, 0, 4),
        F("sparkleAmount", "Sparkle Amount (%)", 0, 0, 200),
        F("sparkleSize", "Sparkle Size (px)", 9, 2, 48),
        F("secondaryAmount", "Secondary Trace (%)", 0, 0, 200),
        C("secondaryColor", "Secondary Color", "#FF3DCB"),
        F("secondaryOffset", "Secondary Offset (px)", 7, 0, 60),
        F("fillAmount", "Region Fill (%)", 0, 0, 100),
        C("fillColor", "Region Fill Color", "#10233F"),
        F("alphaFromLines", "Alpha From Lines (%)", 100, 0, 100),
    ] + glow_params(75, 34) + finish_params(),
    [
        preset("default", "Default"),
        preset("neon-trace", "Neon Trace",
               {"lineColor": "#00F5FF", "glowAmount": 135, "backgroundMix": 12,
                "lineIntensity": 165, "detailAmount": 55}),
        preset("blueprint", "Blueprint",
               {"lineColor": "#DCEEFF", "bgColor": "#123A7A", "backgroundMix": 0,
                "glowAmount": 15, "traceMode": 2, "contourCount": 14,
                "contourSoftness": 22}),
        preset("gold-contour", "Gold Contour",
               {"lineColor": "#FFC94D", "traceMode": 2, "contourCount": 17,
                "glowAmount": 58, "bgColor": "#120B02", "fillAmount": 28,
                "fillColor": "#2A1A05"}),
        preset("reveal-sweep", "Reveal Sweep",
               {"traceProgress": 45, "animateSpeed": 0.18, "revealMode": 1,
                "revealSoftness": 16, "glowAmount": 98}),
        preset("minimal-lines", "Minimal Lines",
               {"lineWidth": 1.2, "edgeThreshold": 30, "glowAmount": 0,
                "backgroundMix": 72, "lineColor": "#FFFFFF",
                "detailAmount": 12}),
        preset("chromatic-trace", "Chromatic Trace",
               {"chromaticOffset": 6.5, "hueShift": 120, "lineIntensity": 145,
                "secondaryAmount": 65, "secondaryOffset": 10}),
        preset("dark-glow", "Dark Glow",
               {"backgroundMix": 5, "bgSaturation": 15, "glowRadius": 72,
                "glowAmount": 165, "noiseBreakup": 30, "bgBlur": 18}),
        preset("dashed-circuit", "Dashed Circuit",
               {"dashAmount": 78, "dashLength": 34, "dashSpeed": 1.2,
                "lineColor": "#57FF9A", "bgColor": "#031207",
                "backgroundMix": 8, "glowAmount": 88, "sparkleAmount": 55}),
        preset("pulse-web", "Pulse Web",
               {"pulseAmount": 68, "pulseSpeed": 1.3, "detailAmount": 72,
                "detailScale": 300, "glowAmount": 105, "hueShift": 80}),
        preset("sparkle-trace", "Sparkle Trace",
               {"sparkleAmount": 150, "sparkleSize": 7, "lineIntensity": 105,
                "glowAmount": 120, "backgroundMix": 16}),
        preset("dual-trace", "Dual Trace",
               {"secondaryAmount": 110, "secondaryColor": "#FF3DCB",
                "secondaryOffset": 12, "lineColor": "#00E5FF",
                "backgroundMix": 10, "glowAmount": 95}),
        preset("filled-regions", "Filled Regions",
               {"fillAmount": 62, "fillColor": "#14335E", "traceMode": 2,
                "contourCount": 9, "backgroundMix": 22, "lineWidth": 3}),
        preset("film-trace", "Film Trace",
               {"backgroundMix": 38, "bgBlur": 24, "bgSaturation": 30,
                "ccContrast": 110, "grainAmount": 20, "vignetteAmount": 38,
                "lineTaper": 55, "glowAmount": 72}),
    ],
    [(r"""
float dg_prop(vec4 straight) {
    int mode = int(floor(traceMode + 0.5));
    if (mode == 3) return straight.a;
    return fx_luma(straight.rgb) * straight.a;
}
vec4 dg_sample(vec2 uv, bool blurred) {
    if (blurred && edgeBlur > 0.05) return fx_straight(fx_blur_src(uv, edgeBlur, 8));
    return fx_straight(fx_src(uv));
}
float dg_edge(vec2 uv, float w, bool blurred) {
    vec4 cL = dg_sample(uv + fx_uv(vec2(-w, 0.0)), blurred);
    vec4 cR = dg_sample(uv + fx_uv(vec2(w, 0.0)), blurred);
    vec4 cU = dg_sample(uv + fx_uv(vec2(0.0, -w)), blurred);
    vec4 cD = dg_sample(uv + fx_uv(vec2(0.0, w)), blurred);
    int mode = int(floor(traceMode + 0.5));
    float edge = 0.0;
    if (mode == 1) {
        edge = (length(cR.rgb - cL.rgb) + length(cD.rgb - cU.rgb)) * 0.55;
    } else if (mode == 2) {
        vec4 centre = dg_sample(uv, blurred);
        float bands = fract(dg_prop(centre) * contourCount);
        float bandDist = min(bands, 1.0 - bands);
        float width = 0.03 + contourSoftness * 0.0016;
        edge = (1.0 - smoothstep(0.0, width / lineSharpness + 0.015, bandDist))
             * step(0.01, centre.a);
        return clamp(edge, 0.0, 1.0);
    } else {
        edge = abs(dg_prop(cR) - dg_prop(cL)) + abs(dg_prop(cD) - dg_prop(cU));
    }
    float thr = edgeThreshold * 0.01;
    float soft = max(edgeSoftness * 0.01, 0.01);
    edge = smoothstep(thr, thr + soft, edge);
    return pow(clamp(edge, 0.0, 1.0), lineSharpness);
}
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_straight(fx_src(uv));
    vec2 p = fx_px(uv);
    float w = max(lineWidth, 0.5);
    float edge = dg_edge(uv, w, true);
    if (detailAmount > 0.05) {
        float detail = dg_edge(uv, w * detailScale * 0.01, false);
        edge = clamp(max(edge, detail * detailAmount * 0.01), 0.0, 1.0);
    }
    float secondary = 0.0;
    if (secondaryAmount > 0.05) {
        secondary = dg_edge(uv + fx_uv(vec2(secondaryOffset,
                                            secondaryOffset * 0.62)), w, false);
    }
    if (invertEdges > 0.5) edge = (1.0 - edge) * src.a;
    float prog = traceProgress * 0.01;
    if (animateSpeed > 0.001) {
        prog = fract(prog + animatePhase * 0.01 + aurea.time.x * animateSpeed);
    }
    int reveal = int(floor(revealMode + 0.5));
    float revealKey = fx_luma(src.rgb);
    if (reveal == 1) revealKey = aurea_layer_uv(uv).x;
    else if (reveal == 2) revealKey = length(aurea_layer_uv(uv) - 0.5) * 1.42;
    else if (reveal == 3) revealKey = fx_fbm(p / 90.0 + float(seed) * 0.31, 3);
    float rSoft = max(revealSoftness * 0.01, 0.005);
    float revealMask = 1.0 - smoothstep(prog - rSoft, prog + rSoft * 0.4, revealKey);
    if (traceProgress >= 99.5 && animateSpeed < 0.001) revealMask = 1.0;
    float breakup = fx_noise(p / max(breakupScale, 1.0) + float(seed) * 0.77);
    edge *= revealMask
          * clamp(1.0 - noiseBreakup * 0.01 * (breakup - 0.35), 0.0, 1.2);
    secondary *= revealMask;
    if (dashAmount > 0.05) {
        float dashPhase = fract((p.x + p.y) / max(dashLength, 1.0)
                                - aurea.time.x * dashSpeed);
        float dashMask = step(dashPhase, 0.58);
        edge *= mix(1.0, dashMask, dashAmount * 0.01);
    }
    float taper = mix(1.0, clamp(fx_luma(src.rgb) * 1.5, 0.0, 1.0),
                      lineTaper * 0.01);
    float pulse = 1.0 + sin(aurea.time.x * pulseSpeed * 6.2831
                            + fx_luma(src.rgb) * 6.2831) * pulseAmount * 0.006;
    vec3 lineRgb = lineColor.rgb;
    if (hueShift > 0.05) {
        vec3 hsv = fx_rgb2hsv(fx_srgb(lineRgb));
        hsv.x = fract(hsv.x + fx_luma(src.rgb) * hueShift / 360.0);
        lineRgb = fx_lin(fx_hsv2rgb(hsv));
    }
    float edgeR = edge;
    float edgeB = edge;
    if (chromaticOffset > 0.05) {
        vec4 sR = fx_straight(fx_src(uv + fx_uv(vec2(chromaticOffset, 0.0))));
        vec4 sB = fx_straight(fx_src(uv - fx_uv(vec2(chromaticOffset, 0.0))));
        edgeR = edge * (0.55 + 0.9 * sR.r);
        edgeB = edge * (0.55 + 0.9 * sB.b);
    }
    vec3 bgSrc = src.rgb;
    if (bgBlur > 0.05) {
        bgSrc = fx_straight(fx_blur_src(uv, bgBlur, 24)).rgb;
    }
    vec3 bg = mix(bgColor.rgb, bgSrc, backgroundMix * 0.01);
    float bgLum = fx_luma(bg);
    bg = mix(vec3(bgLum), bg, bgSaturation * 0.01);
    vec3 rgb = bg;
    if (fillAmount > 0.05) {
        float fillMask = clamp(fx_luma(src.rgb) * 1.3, 0.0, 1.0)
                       * (1.0 - clamp(edge, 0.0, 1.0)) * src.a;
        rgb = mix(rgb, fillColor.rgb, fillMask * fillAmount * 0.01);
    }
    float intensity = lineIntensity * 0.01 * taper * pulse;
    rgb.r += lineRgb.r * edgeR * intensity;
    rgb.g += lineRgb.g * edge * intensity;
    rgb.b += lineRgb.b * edgeB * intensity;
    rgb += secondaryColor.rgb * secondary * secondaryAmount * 0.008 * taper;
    if (sparkleAmount > 0.05) {
        vec2 cell = floor(p / max(sparkleSize, 1.0));
        float srnd = fx_hash(cell + float(seed) * 0.67);
        float spark = step(0.93, srnd) * clamp(edge * 2.2, 0.0, 1.0)
                    * (0.5 + 0.5 * sin(aurea.time.x * 13.0 + srnd * 50.0));
        rgb += vec3(1.0) * spark * sparkleAmount * 0.01;
    }
    float alpha = max(src.a * max(backgroundMix * 0.01, step(0.001, bgColor.a)),
                      clamp(edge, 0.0, 1.0) * alphaFromLines * 0.01);
    alpha = max(alpha, fx_inlayer(uv) * (1.0 - backgroundMix * 0.01));
    alpha = max(alpha, clamp(secondary, 0.0, 1.0) * secondaryAmount * 0.004);
    return fx_out(vec4(max(rgb, vec3(0.0)), clamp(alpha, 0.0, 1.0)));
}
""", None),
     (GLOW_PASS, 0.25),
     (GLOW_FINAL, None)],
    300,
))


def main():
    for slug, manifest, shaders in PLUGINS:
        folder = ROOT / "plugins" / slug
        folder.mkdir(parents=True, exist_ok=True)
        # App rejects empty preset sets: list all defaults explicitly.
        for _pr in manifest.get("presets", []):
            if not _pr.get("set"):
                _pr["set"] = {_p["id"]: _p["default"] for _p in manifest["params"]
                              if _p["type"] not in ("curve", "gradient", "layerImage", "layer")
                              and "default" in _p}
        (folder / "plugin.json").write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
        for fname, body in shaders.items():
            header = (f"// {manifest['name']['en']} - {fname}\n"
                      f"// Generated by tools/batches/andrewyang_bgra_dragoy.py\n")
            (folder / fname).write_text(header + SHARED + "\n" + body.strip() + "\n")
        print(f"{slug}: {len(manifest['params'])} params, "
              f"{len(manifest['presets'])} presets, {len(shaders)} pass(es)")


if __name__ == "__main__":
    main()
