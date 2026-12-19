#!/usr/bin/env python3
"""Generator: Blace Plugins + FilmConvert batches (7 effects), quality pass.

Independent, from-scratch AUREA counterparts. Every effect carries 40-65
functional parameters and 12+ presets (user quality bar, 2026-12-19):
core controls plus pro sections (colour correction, glow/bloom, grain,
edge handling, animation, blend mode + mix, seed, quality, view modes).
Emits plugins/<slug>/{plugin.json,passN.frag} with tools/shared.glsl
prepended to every pass. Run from anywhere:
    python3 tools/batches/blace_filmconvert.py
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SHARED = (ROOT / "tools" / "shared.glsl").read_text(encoding="utf-8")

BLEND = ["Normal", "Add", "Multiply", "Screen", "Overlay", "Soft Light",
         "Hard Light", "Darken", "Lighten", "Difference", "Exclusion",
         "Subtract"]
QUALITY = ["Low", "Medium", "High", "Ultra"]


# ---- param helpers -------------------------------------------------------
def F(pid, label, default, lo, hi):
    return {"id": pid, "type": "float", "label": label,
            "default": default, "min": lo, "max": hi}


def I(pid, label, default, lo, hi):
    return {"id": pid, "type": "int", "label": label,
            "default": default, "min": lo, "max": hi}


def B(pid, label, default=False):
    return {"id": pid, "type": "bool", "label": label, "default": default}


def E(pid, label, options, default=0):
    return {"id": pid, "type": "enum", "label": label,
            "options": options, "default": default}


def C(pid, label, default):
    return {"id": pid, "type": "color", "label": label, "default": default}


def Pt(pid, label, default):
    return {"id": pid, "type": "point", "label": label, "default": default}


def A(pid, label, default=0):
    return {"id": pid, "type": "angle", "label": label,
            "default": default, "min": -360, "max": 360}


def Layer(pid, label):
    return {"id": pid, "type": "layerImage", "label": label}


def Curve(pid, label):
    return {"id": pid, "type": "curve", "label": label}


def Gradient(pid, label):
    return {"id": pid, "type": "gradient", "label": label}


def presets(*items):
    out = []
    for name, s in items:
        pid = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
        out.append({"id": pid, "name": name, "set": s})
    return out


def desc(summary, vendor, name):
    en = (f"{summary} Independent counterpart of the {vendor} tool "
          f"\"{name}\" for AUREA, written from scratch (own maths, presets "
          f"and look; no original code, presets or assets). Not affiliated "
          f"with or endorsed by {vendor}.")
    pt = (f"{summary} Equivalente independente da ferramenta \"{name}\" da "
          f"{vendor} para o AUREA, escrito do zero (matematica, presets e "
          f"visual proprios). Sem vinculo com a {vendor}.")
    assert len(en) <= 512, (name, len(en))
    assert len(pt) <= 512, (name, len(pt))
    return {"en": en, "pt-BR": pt}


# Colour-correction + output section shared by several effects. The matching
# GLSL lives in GRADE_GLSL below (prefix-free names are per-plugin via the
# `pfx` argument so helpers never collide with fx_ shared helpers).
def grade_params(brightness=0, contrast=0, saturation=100):
    return [
        F("brightness", "Brightness (%)", brightness, -100, 100),
        F("contrast", "Contrast (%)", contrast, -100, 200),
        F("saturation", "Saturation (%)", saturation, 0, 300),
        F("hueShift", "Hue Shift (deg)", 0, -180, 180),
        F("gamma", "Gamma", 1.0, 0.2, 3.0),
        F("temperature", "Temperature (%)", 0, -100, 100),
        F("tintShift", "Tint (%)", 0, -100, 100),
    ]


def output_params():
    return [
        E("blendMode", "Blend Mode", BLEND, 0),
        F("amount", "Amount (%)", 100, 0, 100),
        F("blendOriginal", "Blend With Original (%)", 0, 0, 100),
    ]


def grade_glsl(pfx):
    return f"""
vec3 {pfx}_grade(vec3 rgb) {{
    rgb *= vec3(1.0 + temperature * 0.0022, 1.0 + tintShift * 0.0013,
                1.0 - temperature * 0.0022);
    float lum = fx_luma(rgb);
    rgb = mix(vec3(lum), rgb, saturation * 0.01);
    if (abs(hueShift) > 0.01) {{
        vec3 hsv = fx_rgb2hsv(fx_srgb(max(rgb, vec3(0.0))));
        hsv.x = fract(hsv.x + hueShift / 360.0);
        rgb = fx_lin(fx_hsv2rgb(hsv));
    }}
    rgb = (rgb - 0.18) * (1.0 + contrast * 0.01) + 0.18 +
          brightness * 0.004;
    rgb = pow(max(rgb, vec3(0.0)), vec3(1.0 / max(gamma, 0.05)));
    return rgb;
}}
vec4 {pfx}_finish(vec4 orig, vec3 rgb, float alpha) {{
    vec3 blended = fx_blend(orig.rgb, rgb, blendMode);
    vec3 mixed = mix(orig.rgb, blended, amount * 0.01);
    mixed = mix(mixed, orig.rgb, blendOriginal * 0.01);
    float outA = mix(orig.a, alpha, amount * 0.01);
    outA = mix(outA, orig.a, blendOriginal * 0.01);
    return fx_out(vec4(mixed, outA));
}}
int {pfx}_taps(float q) {{
    int qi = int(floor(q + 0.5));
    if (qi == 0) return 12;
    if (qi == 1) return 24;
    if (qi == 3) return 56;
    return 40;
}}
"""


PLUGINS = []


def plugin(slug, name, vendor, vendor_slug, category, summary, params,
           preset_list, passes, margin):
    """passes: list of (shader_body, scale_or_None, inputs_tuple).
    Non-last passes write targets fxa, fxb, ... in order."""
    PLUGINS.append(dict(slug=slug, name=name, vendor=vendor,
                        vendor_slug=vendor_slug, category=category,
                        summary=summary, params=params,
                        presets=preset_list, passes=passes, margin=margin))

# ==========================================================================
# 1. Depth Scanner (Blace Plugins)
# ==========================================================================
plugin(
    slug="depth-scanner", name="Depth Scanner", vendor="Blace Plugins",
    vendor_slug="blace-plugins", category="Blace Stylize",
    summary=("Estimates pseudo-depth from luma, detail, chroma, alpha, "
             "radial and horizon cues, then shows depth or false colour, "
             "adds layered fog, or depth-of-field blur with bokeh boost "
             "and edge overlay."),
    params=[
        E("viewMode", "View", ["Depth Map", "False Colour", "Fog",
                               "Depth of Field", "Depth + Edges",
                               "Split Compare"], 3),
        E("depthSource", "Depth Source",
          ["Luma", "Blur Difference", "Radial", "Horizon", "Mixed",
           "Chroma", "Alpha"], 4),
        B("invertDepth", "Invert Depth", False),
        F("nearPoint", "Near Point (%)", 95, 0, 100),
        F("farPoint", "Far Point (%)", 5, 0, 100),
        F("depthContrast", "Depth Contrast (%)", 20, -100, 200),
        F("depthGamma", "Depth Gamma", 1.0, 0.2, 3.0),
        Curve("depthCurve", "Depth Curve"),
        F("curveAmount", "Curve Amount (%)", 0, 0, 100),
        F("depthSmooth", "Depth Smooth (%)", 35, 0, 100),
        F("lumaWeight", "Luma Weight (%)", 60, 0, 200),
        F("detailWeight", "Detail Weight (%)", 60, 0, 200),
        F("verticalWeight", "Vertical Weight (%)", 45, 0, 200),
        F("radialWeight", "Radial Weight (%)", 30, 0, 200),
        F("chromaWeight", "Chroma Weight (%)", 25, 0, 200),
        F("alphaWeight", "Alpha Weight (%)", 20, 0, 200),
        Pt("radialCenter", "Radial Centre", [0.5, 0.5]),
        F("radialFalloff", "Radial Falloff (%)", 85, 5, 200),
        F("radialShape", "Radial Shape", 1.0, 0.3, 3.0),
        F("horizonHeight", "Horizon Height (%)", 35, 0, 100),
        F("horizonSoftness", "Horizon Softness (%)", 50, 0, 100),
        F("focusDistance", "Focus Distance (%)", 65, 0, 100),
        F("focusRange", "Focus Range (%)", 25, 1, 100),
        F("focusFalloff", "Focus Falloff", 1.4, 0.3, 4.0),
        F("blurAmount", "Blur Amount (px)", 28, 0, 120),
        E("blurQuality", "Blur Quality", QUALITY, 2),
        F("foregroundBlur", "Foreground Blur (%)", 80, 0, 200),
        F("backgroundBlur", "Background Blur (%)", 100, 0, 200),
        F("bokehBoost", "Bokeh Highlight Boost (%)", 35, 0, 200),
        F("edgeEnhance", "Edge Enhance (%)", 25, 0, 200),
        F("edgeThreshold", "Edge Threshold (%)", 12, 0, 90),
        C("edgeColor", "Edge Colour", "#FFFFFF"),
        E("palette", "False Colour Palette",
          ["Thermal", "Spectrum", "Ocean", "Magma", "Meadow", "Custom"], 0),
        Gradient("customGradient", "Custom Palette"),
        F("paletteShift", "Palette Shift (%)", 0, -100, 100),
        I("paletteBanding", "Palette Bands", 0, 0, 32),
        F("fogAmount", "Fog Amount (%)", 70, 0, 100),
        C("fogColor", "Fog Colour (Near)", "#B8C7D9"),
        C("fogFarColor", "Fog Colour (Far)", "#E8EEF4"),
        F("fogStart", "Fog Start (%)", 35, 0, 100),
        F("fogEnd", "Fog End (%)", 95, 0, 100),
        F("fogHeight", "Fog Height Falloff (%)", 30, 0, 100),
        F("glowAmount", "Glow Amount (%)", 18, 0, 200),
        F("ditherAmount", "Dither (%)", 4, 0, 50),
        F("splitPosition", "Split Position (%)", 50, 0, 100),
        I("seed", "Random Seed", 7, 0, 100000),
    ] + grade_params() + output_params(),
    preset_list=presets(
        ("Default", {}),
        ("Depth Map Clean", {"viewMode": 0, "depthContrast": 35,
                             "edgeEnhance": 0, "curveAmount": 0}),
        ("Thermal Scan", {"viewMode": 1, "palette": 0, "depthContrast": 45,
                          "edgeEnhance": 60, "paletteBanding": 0}),
        ("Banded Spectrum", {"viewMode": 1, "palette": 1,
                             "paletteBanding": 12, "depthGamma": 0.8}),
        ("Ocean Depth", {"viewMode": 1, "palette": 2, "depthSource": 0,
                         "depthGamma": 1.3, "saturation": 115}),
        ("Magma Relief", {"viewMode": 4, "palette": 3, "edgeEnhance": 90,
                          "edgeColor": "#FFE9C9", "detailWeight": 110}),
        ("Morning Fog", {"viewMode": 2, "fogAmount": 80,
                         "fogColor": "#D9E2EC", "fogFarColor": "#F4F7FA",
                         "fogStart": 25, "glowAmount": 30}),
        ("Night Fog", {"viewMode": 2, "fogAmount": 85,
                       "fogColor": "#1C2733", "fogFarColor": "#0D141C",
                       "depthSource": 3, "brightness": -6}),
        ("Golden Valley Fog", {"viewMode": 2, "fogAmount": 72,
                               "fogColor": "#E8C9A0",
                               "fogFarColor": "#F7E3C2", "fogHeight": 65,
                               "temperature": 22}),
        ("Portrait DOF", {"viewMode": 3, "focusDistance": 70,
                          "focusRange": 18, "blurAmount": 42,
                          "bokehBoost": 60, "foregroundBlur": 55}),
        ("Miniature Tilt", {"viewMode": 3, "depthSource": 3,
                            "focusDistance": 55, "focusRange": 12,
                            "blurAmount": 55, "depthContrast": 40,
                            "saturation": 130}),
        ("Foreground Melt", {"viewMode": 3, "focusDistance": 38,
                             "focusRange": 16, "foregroundBlur": 170,
                             "backgroundBlur": 35, "blurAmount": 48}),
        ("Split Check", {"viewMode": 5, "splitPosition": 50,
                         "edgeEnhance": 45}),
        ("Chroma Depth Art", {"viewMode": 1, "depthSource": 5,
                              "palette": 4, "chromaWeight": 160,
                              "paletteShift": 18, "saturation": 125}),
    ),
    passes=[
        (grade_glsl("ds") + """
vec4 aurea_main(vec2 uv) {
    return fx_blur_src(uv, blurAmount, ds_taps(blurQuality));
}
""", 0.25, ()),
        (grade_glsl("ds") + """
float ds_depth(vec2 uv, vec4 orig, vec4 blurred) {
    float lum = clamp(fx_luma(orig.rgb), 0.0, 1.0);
    float blum = clamp(fx_luma(blurred.rgb), 0.0, 1.0);
    float aspect = aurea.region.z / max(aurea.region.w, 1.0);
    vec2 rp = (uv - radialCenter) * vec2(aspect, 1.0);
    float dRadial = 1.0 - pow(clamp(length(rp) /
        max(radialFalloff * 0.01, 0.05), 0.0, 1.0),
        max(radialShape, 0.05));
    float horizon = horizonHeight * 0.01;
    float dVert = clamp((uv.y - horizon) / max(1.0 - horizon, 0.05),
                        0.0, 1.0);
    dVert = mix(step(horizon, uv.y), dVert,
                clamp(horizonSoftness * 0.01, 0.0, 1.0));
    float detail = clamp(abs(lum - blum) * 6.0, 0.0, 1.0);
    float chroma = clamp(length(orig.rgb - vec3(lum)) * 2.4, 0.0, 1.0);
    int src = int(floor(depthSource + 0.5));
    float depth = lum;
    if (src == 1) depth = clamp(blum * 0.65 + detail * 0.6, 0.0, 1.0);
    else if (src == 2) depth = dRadial;
    else if (src == 3) depth = dVert;
    else if (src == 5) depth = chroma;
    else if (src == 6) depth = orig.a;
    else if (src == 4) {
        float wSum = lumaWeight + verticalWeight + detailWeight +
                     radialWeight + chromaWeight + alphaWeight + 1.0;
        depth = (lum * lumaWeight + dVert * verticalWeight +
                 detail * detailWeight + dRadial * radialWeight +
                 chroma * chromaWeight + orig.a * alphaWeight) / wSum;
    }
    depth = mix(depth, blum, depthSmooth * 0.005);
    float lo = farPoint * 0.01; float hi = nearPoint * 0.01;
    depth = clamp((depth - lo) / max(hi - lo, 0.01), 0.0, 1.0);
    depth = pow(depth, max(depthGamma, 0.05));
    depth = mix(depth, clamp(depthCurve(depth), 0.0, 1.0),
                curveAmount * 0.01);
    depth = clamp((depth - 0.5) * (1.0 + depthContrast * 0.01) + 0.5,
                  0.0, 1.0);
    if (invertDepth > 0.5) depth = 1.0 - depth;
    return depth;
}
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    vec4 blurred = fx_straight(textureLod(fxa, uv, 0.0));
    float depth = ds_depth(uv, orig, blurred);
    float lum = clamp(fx_luma(orig.rgb), 0.0, 1.0);
    float blum = clamp(fx_luma(blurred.rgb), 0.0, 1.0);
    float detail = clamp(abs(lum - blum) * 6.0, 0.0, 1.0);
    float edge = smoothstep(edgeThreshold * 0.01,
                            edgeThreshold * 0.01 + 0.25, detail);
    return vec4(depth, edge, detail, orig.a);
}
""", 0.5, ("fxa",)),
        (grade_glsl("ds") + """
vec3 ds_palette(float d) {
    float t = fract(d + paletteShift * 0.01);
    if (paletteBanding > 0.5) {
        float bands = floor(paletteBanding + 0.5);
        t = floor(t * bands) / max(bands - 1.0, 1.0);
    }
    int p = int(floor(palette + 0.5));
    if (p == 5) return customGradient(clamp(t, 0.0, 1.0)).rgb;
    vec3 c0; vec3 c1; vec3 c2; vec3 c3;
    if (p == 1) { c0 = vec3(0.10,0.05,0.45); c1 = vec3(0.05,0.55,0.85);
                  c2 = vec3(0.20,0.85,0.35); c3 = vec3(0.98,0.85,0.15); }
    else if (p == 2) { c0 = vec3(0.01,0.05,0.20); c1 = vec3(0.02,0.30,0.55);
                  c2 = vec3(0.10,0.65,0.75); c3 = vec3(0.85,0.97,0.95); }
    else if (p == 3) { c0 = vec3(0.02,0.01,0.08); c1 = vec3(0.45,0.08,0.35);
                  c2 = vec3(0.90,0.35,0.15); c3 = vec3(0.99,0.90,0.65); }
    else if (p == 4) { c0 = vec3(0.05,0.12,0.05); c1 = vec3(0.15,0.45,0.20);
                  c2 = vec3(0.55,0.80,0.30); c3 = vec3(0.98,0.95,0.70); }
    else { c0 = vec3(0.0,0.0,0.05); c1 = vec3(0.55,0.05,0.45);
           c2 = vec3(0.95,0.45,0.05); c3 = vec3(1.0,0.98,0.85); }
    vec3 col = mix(c0, c1, smoothstep(0.0, 0.4, t));
    col = mix(col, c2, smoothstep(0.35, 0.75, t));
    col = mix(col, c3, smoothstep(0.7, 1.0, t));
    return fx_lin(col);
}
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    vec4 blurred = fx_straight(textureLod(fxa, uv, 0.0));
    vec4 field = textureLod(fxb, uv, 0.0);
    float depth = clamp(field.r, 0.0, 1.0);
    float edge = field.g * edgeEnhance * 0.01;
    int view = int(floor(viewMode + 0.5));
    vec3 rgb = orig.rgb;
    float alpha = orig.a;
    if (view == 0) {
        rgb = vec3(depth);
    } else if (view == 1) {
        rgb = ds_palette(depth);
    } else if (view == 2) {
        float fogF = smoothstep(fogStart * 0.01, max(fogEnd * 0.01, 0.01),
                                1.0 - depth);
        fogF *= 1.0 - fogHeight * 0.01 * smoothstep(0.4, 1.0, uv.y);
        vec3 fogCol = mix(fogColor.rgb, fogFarColor.rgb,
                          clamp(1.0 - depth, 0.0, 1.0));
        rgb = mix(orig.rgb, fogCol, clamp(fogF * fogAmount * 0.01,
                                          0.0, 1.0));
        rgb += blurred.rgb * glowAmount * 0.002 * fogF;
    } else if (view == 4) {
        rgb = ds_palette(depth) * 0.85;
    } else {
        float dd = depth - focusDistance * 0.01;
        float coc = clamp(abs(dd) / max(focusRange * 0.01, 0.01), 0.0, 1.0);
        coc = pow(coc * coc * (3.0 - 2.0 * coc), max(focusFalloff, 0.05));
        coc *= (dd > 0.0 ? foregroundBlur : backgroundBlur) * 0.01;
        coc = clamp(coc, 0.0, 1.0);
        rgb = mix(orig.rgb, blurred.rgb, coc);
        alpha = mix(orig.a, blurred.a, coc);
        vec3 bokeh = fx_bright(blurred, 0.55, 0.35).rgb;
        rgb += bokeh * bokehBoost * 0.006 * coc;
        rgb += blurred.rgb * glowAmount * 0.0012 * coc;
        if (view == 5 && uv.x < splitPosition * 0.01)
            rgb = vec3(depth);
    }
    rgb = mix(rgb, edgeColor.rgb, clamp(edge, 0.0, 0.9));
    float dith = (fx_hash(fx_px(uv) + float(seed)) - 0.5) *
                 ditherAmount * 0.002;
    rgb = ds_grade(rgb + vec3(dith));
    return ds_finish(orig, rgb, alpha);
}
""", None, ("fxa", "fxb")),
    ],
    margin=160,
)

# ==========================================================================
# 2. I Ate Mushrooms (Blace Plugins)
# ==========================================================================
plugin(
    slug="i-ate-mushrooms", name="I Ate Mushrooms", vendor="Blace Plugins",
    vendor_slug="blace-plugins", category="Blace Stylize",
    summary=("Psychedelic trip look: cycling hue and palette remap, "
             "kaleidoscope folding, breathing and swirl warp, melting "
             "drips, echo trails, RGB split, glow, grain and a pulsing "
             "vignette, animated over time."),
    params=[
        F("timeSpeed", "Time Speed (%)", 100, 0, 400),
        F("timeOffset", "Time Offset (s)", 0, -60, 60),
        F("hueCycleSpeed", "Hue Cycle Speed (%)", 25, -200, 200),
        F("hueCycleAmount", "Hue Cycle Amount (%)", 70, 0, 100),
        Gradient("paletteGradient", "Palette Gradient"),
        F("paletteAmount", "Palette Remap (%)", 0, 0, 100),
        I("kaleidoSegments", "Kaleidoscope Segments", 6, 0, 24),
        F("kaleidoAmount", "Kaleidoscope Amount (%)", 55, 0, 100),
        A("kaleidoRotation", "Kaleidoscope Rotation", 0),
        F("kaleidoSpin", "Kaleidoscope Spin (%)", 12, -200, 200),
        F("kaleidoZoom", "Kaleidoscope Zoom (%)", 100, 25, 300),
        B("kaleidoMirror", "Kaleidoscope Mirror", True),
        F("breathingAmount", "Breathing Amount (%)", 35, 0, 100),
        F("breathingSpeed", "Breathing Speed (%)", 60, 0, 300),
        F("breathingPhase", "Breathing Phase (%)", 0, 0, 100),
        F("zoomPulse", "Zoom Pulse (%)", 18, 0, 100),
        F("rotationWobble", "Rotation Wobble (deg)", 3, 0, 45),
        F("warpAmount", "Warp Amount (px)", 26, 0, 120),
        F("warpScale", "Warp Scale (%)", 35, 1, 200),
        F("warpSpeed", "Warp Speed (%)", 50, 0, 300),
        I("warpOctaves", "Warp Detail (octaves)", 3, 1, 6),
        F("swirlAmount", "Swirl Amount (deg)", 18, -180, 180),
        F("meltAmount", "Melt Amount (px)", 0, 0, 160),
        F("meltSpeed", "Melt Speed (%)", 40, 0, 300),
        I("echoCount", "Echo Trails", 5, 0, 8),
        F("echoAmount", "Echo Amount (%)", 55, 0, 100),
        F("echoZoom", "Echo Zoom (%)", 6, -50, 50),
        A("echoRotation", "Echo Rotation", 4),
        F("echoHueShift", "Echo Hue Shift (deg)", 18, -180, 180),
        F("trailsFade", "Trails Fade (%)", 65, 0, 100),
        F("rgbSplit", "RGB Split (px)", 6, 0, 60),
        A("rgbAngle", "RGB Split Angle", 0),
        F("rgbPulse", "RGB Pulse (%)", 35, 0, 100),
        Pt("center", "Centre", [0.5, 0.5]),
        I("posterizeLevels", "Posterize Levels", 0, 0, 32),
        F("posterizeAmount", "Posterize Amount (%)", 60, 0, 100),
        F("invertPulse", "Invert Pulse (%)", 0, 0, 100),
        F("invertSpeed", "Invert Pulse Speed (%)", 50, 0, 300),
        F("glowAmount", "Glow Amount (%)", 45, 0, 250),
        F("glowThreshold", "Glow Threshold (%)", 42, 0, 100),
        F("glowRadius", "Glow Radius (px)", 46, 0, 140),
        E("glowQuality", "Glow Quality", QUALITY, 1),
        F("grainAmount", "Grain Amount (%)", 14, 0, 100),
        F("grainSize", "Grain Size (px)", 1.6, 0.5, 8),
        F("vignetteAmount", "Vignette Amount (%)", 35, 0, 100),
        F("vignetteSize", "Vignette Size (%)", 80, 10, 180),
        F("vignettePulse", "Vignette Pulse (%)", 50, 0, 100),
        C("vignetteColor", "Vignette Colour", "#12041F"),
        I("seed", "Random Seed", 3, 0, 100000),
    ] + grade_params(brightness=5, contrast=15, saturation=145)
      + output_params(),
    preset_list=presets(
        ("Default", {}),
        ("Gentle Trip", {"kaleidoAmount": 25, "warpAmount": 12,
                         "saturation": 125, "echoCount": 3,
                         "breathingAmount": 20, "glowAmount": 25}),
        ("Full Kaleidoscope", {"kaleidoSegments": 12, "kaleidoAmount": 100,
                               "warpAmount": 10, "echoAmount": 30,
                               "kaleidoSpin": 30}),
        ("Melting Walls", {"kaleidoAmount": 0, "warpAmount": 70,
                           "warpScale": 18, "warpSpeed": 35,
                           "breathingAmount": 55, "meltAmount": 70,
                           "meltSpeed": 55}),
        ("Echo Chamber", {"echoCount": 8, "echoAmount": 85,
                          "echoZoom": 10, "echoRotation": 9,
                          "echoHueShift": 45, "kaleidoAmount": 20}),
        ("Acid Rainbow", {"hueCycleSpeed": 90, "saturation": 210,
                          "contrast": 30, "rgbSplit": 14,
                          "paletteAmount": 35, "glowAmount": 70}),
        ("Slow Breathing", {"timeSpeed": 45, "breathingAmount": 70,
                            "breathingSpeed": 35, "hueCycleSpeed": 10,
                            "vignettePulse": 80, "zoomPulse": 30}),
        ("Fractal Bloom", {"kaleidoSegments": 8, "kaleidoAmount": 85,
                           "echoCount": 6, "echoZoom": -8,
                           "saturation": 175, "swirlAmount": 55}),
        ("Poster Trip", {"posterizeLevels": 6, "posterizeAmount": 90,
                         "saturation": 190, "kaleidoAmount": 35,
                         "grainAmount": 30}),
        ("Invert Strobe", {"invertPulse": 65, "invertSpeed": 110,
                           "rgbSplit": 18, "rgbPulse": 80,
                           "contrast": 35}),
        ("Deep Swirl", {"swirlAmount": 120, "kaleidoAmount": 15,
                        "warpAmount": 45, "echoCount": 7,
                        "echoRotation": -12}),
        ("Palette Dream", {"paletteAmount": 75, "hueCycleAmount": 30,
                           "saturation": 130, "glowAmount": 80,
                           "vignetteColor": "#1F0530"}),
        ("Microdose", {"amount": 55, "kaleidoAmount": 12,
                       "warpAmount": 8, "saturation": 118,
                       "breathingAmount": 18, "echoCount": 2}),
        ("Overdose", {"kaleidoSegments": 16, "kaleidoAmount": 100,
                      "warpAmount": 85, "meltAmount": 90,
                      "hueCycleSpeed": 140, "saturation": 240,
                      "invertPulse": 35, "glowAmount": 110}),
    ),
    passes=[
        (grade_glsl("im") + """
vec3 im_hue(vec3 rgb, float deg) {
    vec3 hsv = fx_rgb2hsv(fx_srgb(max(rgb, vec3(0.0))));
    hsv.x = fract(hsv.x + deg / 360.0);
    return fx_lin(fx_hsv2rgb(hsv));
}
vec4 aurea_main(vec2 uv) {
    float t = aurea.time.x * timeSpeed * 0.01 + timeOffset +
              float(seed) * 0.37;
    float aspect = aurea.region.z / max(aurea.region.w, 1.0);
    vec2 p = (uv - center) * vec2(aspect, 1.0);
    float rad = length(p);
    float breathe = 1.0 + breathingAmount * 0.0016 *
        sin(t * breathingSpeed * 0.045 + rad * 4.0 +
            breathingPhase * 0.0628);
    breathe *= 1.0 + zoomPulse * 0.0009 *
        sin(t * breathingSpeed * 0.03 + 1.7);
    vec2 q = p * breathe;
    q = fx_rot(q, rotationWobble * 0.01745 *
               sin(t * breathingSpeed * 0.025));
    q = fx_rot(q, swirlAmount * 0.01745 * exp(-rad * 2.2) *
               (0.6 + 0.4 * sin(t * 0.35)));
    float segs = floor(kaleidoSegments + 0.5);
    if (segs >= 2.0 && kaleidoAmount > 0.5) {
        float seg = 6.2831853 / segs;
        float ang = atan(q.y, q.x) + kaleidoRotation +
                    t * kaleidoSpin * 0.004;
        ang = mod(ang, seg);
        if (kaleidoMirror > 0.5) ang = abs(ang - seg * 0.5);
        vec2 kq = vec2(cos(ang), sin(ang)) * length(q) *
                  (100.0 / max(kaleidoZoom, 1.0));
        q = mix(q, kq, kaleidoAmount * 0.01);
    }
    vec2 warpUv = q * warpScale * 0.06;
    int oct = int(floor(warpOctaves + 0.5));
    float w1 = fx_fbm(warpUv + vec2(t * warpSpeed * 0.012, 0.0), oct);
    float w2 = fx_fbm(warpUv + vec2(5.2, 1.3 - t * warpSpeed * 0.01), oct);
    vec2 warpOff = (vec2(w1, w2) - 0.5) * fx_uv(vec2(warpAmount));
    float melt = fx_noise(vec2(uv.x * 26.0 + float(seed),
                               t * meltSpeed * 0.02));
    warpOff.y += melt * melt * fx_uv(vec2(meltAmount)).y;
    vec2 baseUv = center + q / vec2(aspect, 1.0) + warpOff;
    float splitPulse = 1.0 + rgbPulse * 0.01 *
        sin(t * breathingSpeed * 0.05);
    vec2 splitOff = fx_dir(rgbAngle) * fx_uv(vec2(rgbSplit * splitPulse));
    vec4 colR = fx_straight(fx_src(baseUv + splitOff));
    vec4 colB = fx_straight(fx_src(baseUv - splitOff));
    vec4 acc = fx_straight(fx_src(baseUv));
    acc.rgb = vec3(colR.r, acc.g, colB.b);
    float wSum = 1.0;
    float weight = echoAmount * 0.01;
    vec2 eUv = baseUv;
    for (int i = 0; i < 8; ++i) {
        if (float(i) >= floor(echoCount + 0.5)) break;
        vec2 ep = fx_rot(eUv - center, echoRotation) *
                  (1.0 - echoZoom * 0.01);
        eUv = center + ep;
        vec4 echo = fx_straight(fx_src(eUv));
        echo.rgb = im_hue(echo.rgb, echoHueShift * float(i + 1));
        acc += echo * weight;
        wSum += weight;
        weight *= trailsFade * 0.01;
    }
    acc /= max(wSum, 0.001);
    float cycle = t * hueCycleSpeed * 0.32 * hueCycleAmount * 0.01;
    vec3 rgb = im_hue(acc.rgb, cycle);
    if (paletteAmount > 0.5) {
        float lum = clamp(fx_luma(rgb), 0.0, 1.0);
        vec3 pal = paletteGradient(lum).rgb;
        rgb = mix(rgb, pal * (0.35 + lum), paletteAmount * 0.01);
    }
    if (posterizeLevels > 0.5) {
        float lv = floor(posterizeLevels + 0.5);
        vec3 post = floor(clamp(fx_srgb(rgb), 0.0, 1.0) * lv) /
                    max(lv - 1.0, 1.0);
        rgb = mix(rgb, fx_lin(post), posterizeAmount * 0.01);
    }
    float inv = invertPulse * 0.01 *
        (0.5 + 0.5 * sin(t * invertSpeed * 0.06));
    rgb = mix(rgb, vec3(1.0) - clamp(rgb, 0.0, 1.0), inv);
    return vec4(max(rgb, vec3(0.0)), acc.a);
}
""", None, ()),
        (grade_glsl("im") + """
vec4 aurea_main(vec2 uv) {
    vec4 blurred = fx_blur_tex(fxa, uv, glowRadius, im_taps(glowQuality));
    vec4 bright = fx_bright(fx_straight(blurred),
                            glowThreshold * 0.01, 0.3);
    return vec4(max(bright.rgb, vec3(0.0)), bright.a);
}
""", 0.25, ("fxa",)),
        (grade_glsl("im") + """
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    vec4 trip = textureLod(fxa, uv, 0.0);
    vec4 glow = textureLod(fxb, uv, 0.0);
    float t = aurea.time.x * timeSpeed * 0.01 + timeOffset;
    vec3 rgb = trip.rgb + glow.rgb * glowAmount * 0.008;
    vec2 cell = floor(fx_px(uv) / max(grainSize, 0.25)) +
                vec2(floor(aurea.time.y) * 13.0, float(seed));
    rgb += vec3(fx_hash(cell) - 0.5) * grainAmount * 0.0028;
    float aspect = aurea.region.z / max(aurea.region.w, 1.0);
    float rad = length((uv - center) * vec2(aspect, 1.0));
    float pulse = 0.7 + 0.3 * sin(t * breathingSpeed * 0.045) *
                  vignettePulse * 0.01;
    float vig = smoothstep(vignetteSize * 0.006, vignetteSize * 0.014,
                           rad) * vignetteAmount * 0.01 * pulse;
    rgb = mix(rgb, vignetteColor.rgb, clamp(vig, 0.0, 0.95));
    rgb = im_grade(rgb);
    return im_finish(orig, rgb, trip.a);
}
""", None, ("fxa", "fxb")),
    ],
    margin=220,
)

# ==========================================================================
# 3. Mask Prompter (Blace Plugins) -- honest shader approximation, no AI
# ==========================================================================
def _prompt_params():
    out = []
    spots = [(0.5, 0.45), (0.38, 0.6), (0.62, 0.55),
             (0.12, 0.15), (0.88, 0.85), (0.5, 0.12)]
    modes = [1, 1, 0, 2, 0, 0]
    for i, (xy, md) in enumerate(zip(spots, modes), start=1):
        out.append(Pt(f"prompt{i}", f"Prompt {i} Point", list(xy)))
        out.append(E(f"prompt{i}Mode", f"Prompt {i} Mode",
                     ["Off", "Include", "Exclude"], md))
    return out


plugin(
    slug="mask-prompter", name="Mask Prompter", vendor="Blace Plugins",
    vendor_slug="blace-plugins", category="Blace Keying",
    summary=("Point-prompt matte approximation: six include/exclude "
             "prompts sample colour, hue, luma and texture and build a "
             "soft matte with spatial falloff, edge refine, feather, "
             "decontamination and background treatment. Shader "
             "approximation only - no AI model runs in AUREA."),
    params=[
        E("viewMode", "View", ["Result", "Matte", "Overlay", "Alpha",
                               "Split Compare"], 0),
    ] + _prompt_params() + [
        F("sampleRadius", "Sample Radius (px)", 6, 0, 40),
        F("tolerance", "Tolerance (%)", 32, 0, 100),
        F("softness", "Softness (%)", 35, 0, 100),
        F("falloffCurve", "Falloff Curve", 1.2, 0.3, 4.0),
        F("colorWeight", "Colour Weight (%)", 100, 0, 300),
        F("lumaWeight", "Luma Weight (%)", 60, 0, 300),
        F("chromaWeight", "Chroma Weight (%)", 70, 0, 300),
        F("hueWeight", "Hue Weight (%)", 45, 0, 300),
        F("satWeight", "Saturation Weight (%)", 40, 0, 300),
        F("textureWeight", "Texture Weight (%)", 35, 0, 300),
        F("spatialFalloff", "Spatial Falloff (%)", 25, 0, 100),
        F("spatialRadius", "Spatial Radius (%)", 65, 5, 200),
        F("includeStrength", "Include Strength (%)", 100, 0, 200),
        F("excludeStrength", "Exclude Strength (%)", 100, 0, 200),
        F("matteContrast", "Matte Contrast (%)", 20, -100, 300),
        F("matteGamma", "Matte Gamma", 1.0, 0.2, 3.0),
        F("matteBlackClip", "Matte Black Clip (%)", 4, 0, 60),
        F("matteWhiteClip", "Matte White Clip (%)", 96, 40, 100),
        B("invertMatte", "Invert Matte", False),
        F("edgeRefine", "Edge Refine (px)", 0, -50, 50),
        F("edgeBlur", "Edge Blur (px)", 3, 0, 40),
        F("featherAmount", "Feather Amount (%)", 45, 0, 100),
        F("featherRadius", "Feather Radius (px)", 9, 0, 60),
        F("decontaminate", "Decontaminate Edge (%)", 35, 0, 100),
        F("spillSuppression", "Spill Suppression (%)", 25, 0, 100),
        F("backgroundOpacity", "Background Opacity (%)", 0, 0, 100),
        F("backgroundDim", "Background Dim (%)", 70, 0, 100),
        F("backgroundBlur", "Background Blur (px)", 0, 0, 60),
        F("backgroundSaturation", "Background Saturation (%)", 55, 0, 200),
        C("backgroundTint", "Background Tint", "#24304A"),
        F("backgroundTintAmount", "Background Tint Amount (%)", 0, 0, 100),
        C("overlayColor", "Overlay Colour", "#22CC66"),
        F("overlayOpacity", "Overlay Opacity (%)", 55, 0, 100),
        B("overlayEdgeOnly", "Overlay Edge Only", False),
        F("edgeGlowAmount", "Edge Glow (%)", 0, 0, 200),
        C("edgeGlowColor", "Edge Glow Colour", "#7FE7FF"),
        F("edgeGlowWidth", "Edge Glow Width (px)", 6, 0, 40),
        B("showPrompts", "Show Prompt Points", True),
        F("promptDotSize", "Prompt Dot Size (px)", 7, 1, 40),
        F("splitPosition", "Split Position (%)", 50, 0, 100),
        F("ditherAmount", "Matte Dither (%)", 3, 0, 50),
    ] + grade_params() + output_params(),
    preset_list=presets(
        ("Default", {}),
        ("Tight Subject", {"tolerance": 18, "softness": 18,
                           "matteContrast": 60, "edgeRefine": -4,
                           "featherAmount": 25}),
        ("Loose Selection", {"tolerance": 52, "softness": 60,
                             "edgeBlur": 8, "featherRadius": 18}),
        ("Colour Only", {"lumaWeight": 0, "textureWeight": 0,
                         "colorWeight": 160, "chromaWeight": 120,
                         "hueWeight": 90}),
        ("Luma Key", {"colorWeight": 10, "chromaWeight": 0,
                      "hueWeight": 0, "lumaWeight": 220,
                      "tolerance": 25}),
        ("Texture Match", {"textureWeight": 170, "colorWeight": 55,
                           "tolerance": 38, "sampleRadius": 12}),
        ("Local Prompt", {"spatialFalloff": 85, "spatialRadius": 38,
                          "tolerance": 45}),
        ("Strong Exclude", {"excludeStrength": 180,
                            "includeStrength": 90, "softness": 25}),
        ("Matte Check", {"viewMode": 1, "matteContrast": 40,
                         "showPrompts": False, "matteBlackClip": 10,
                         "matteWhiteClip": 90, "featherAmount": 20}),
        ("Overlay Check", {"viewMode": 2, "overlayOpacity": 70}),
        ("Edge Outline", {"viewMode": 2, "overlayEdgeOnly": True,
                          "overlayOpacity": 95, "edgeGlowAmount": 80}),
        ("Dim Background", {"backgroundOpacity": 100, "backgroundDim": 85,
                            "edgeBlur": 5, "backgroundSaturation": 35}),
        ("Blurred Background", {"backgroundOpacity": 100,
                                "backgroundBlur": 34,
                                "backgroundDim": 25,
                                "backgroundTintAmount": 30}),
        ("Alpha Preview", {"viewMode": 3, "featherAmount": 60}),
    ),
    passes=[
        (grade_glsl("mp") + """
vec3 mp_cols[6];
float mp_detail[6];
vec3 mp_sample(vec2 pt) {
    vec2 o = fx_uv(vec2(sampleRadius));
    vec3 s = fx_straight(fx_src(pt)).rgb;
    s += fx_straight(fx_src(pt + vec2(o.x, 0.0))).rgb;
    s += fx_straight(fx_src(pt - vec2(o.x, 0.0))).rgb;
    s += fx_straight(fx_src(pt + vec2(0.0, o.y))).rgb;
    s += fx_straight(fx_src(pt - vec2(0.0, o.y))).rgb;
    return s * 0.2;
}
float mp_detail_at(vec2 pt) {
    vec2 o = fx_uv(vec2(3.0));
    float c = fx_luma(fx_straight(fx_src(pt)).rgb);
    float n = fx_luma(fx_straight(fx_src(pt + vec2(o.x, 0.0))).rgb) +
              fx_luma(fx_straight(fx_src(pt - vec2(o.x, 0.0))).rgb) +
              fx_luma(fx_straight(fx_src(pt + vec2(0.0, o.y))).rgb) +
              fx_luma(fx_straight(fx_src(pt - vec2(0.0, o.y))).rgb);
    return abs(c - n * 0.25);
}
float mp_score(vec3 rgb, float detail, vec3 promptCol, float promptDetail,
               vec2 promptPt, vec2 uv) {
    vec3 d = rgb - promptCol;
    float lumD = fx_luma(rgb) - fx_luma(promptCol);
    vec3 chrD = (rgb - vec3(fx_luma(rgb))) -
                (promptCol - vec3(fx_luma(promptCol)));
    vec3 hsvA = fx_rgb2hsv(fx_srgb(rgb));
    vec3 hsvB = fx_rgb2hsv(fx_srgb(promptCol));
    float hueD = abs(hsvA.x - hsvB.x);
    hueD = min(hueD, 1.0 - hueD) * min(hsvA.y, hsvB.y) * 2.0;
    float satD = hsvA.y - hsvB.y;
    float texD = detail - promptDetail;
    float dist = sqrt(dot(d, d) * colorWeight * 0.01 +
                      lumD * lumD * lumaWeight * 0.03 +
                      dot(chrD, chrD) * chromaWeight * 0.02 +
                      hueD * hueD * hueWeight * 0.05 +
                      satD * satD * satWeight * 0.03 +
                      texD * texD * textureWeight * 0.6);
    float tol = tolerance * 0.008;
    float soft = max(softness * 0.006, 0.001);
    float score = 1.0 - smoothstep(tol, tol + soft, dist);
    score = pow(clamp(score, 0.0, 1.0), max(falloffCurve, 0.05));
    float aspect = aurea.region.z / max(aurea.region.w, 1.0);
    float sd = length((uv - promptPt) * vec2(aspect, 1.0));
    float spatial = exp(-sd * sd /
                        max(spatialRadius * 0.01, 0.05) /
                        max(spatialRadius * 0.01, 0.05));
    score *= mix(1.0, spatial, spatialFalloff * 0.01);
    return score;
}
vec4 aurea_main(vec2 uv) {
    vec2 pts[6];
    pts[0] = prompt1; pts[1] = prompt2; pts[2] = prompt3;
    pts[3] = prompt4; pts[4] = prompt5; pts[5] = prompt6;
    float modes[6];
    modes[0] = prompt1Mode; modes[1] = prompt2Mode; modes[2] = prompt3Mode;
    modes[3] = prompt4Mode; modes[4] = prompt5Mode; modes[5] = prompt6Mode;
    for (int i = 0; i < 6; ++i) {
        if (modes[i] > 0.5) {
            mp_cols[i] = mp_sample(pts[i]);
            mp_detail[i] = mp_detail_at(pts[i]);
        } else {
            mp_cols[i] = vec3(0.0);
            mp_detail[i] = 0.0;
        }
    }
    vec4 orig = fx_straight(fx_src(uv));
    float detail = mp_detail_at(uv);
    float inc = 0.0; float exc = 0.0;
    for (int i = 0; i < 6; ++i) {
        int md = int(floor(modes[i] + 0.5));
        if (md == 1) inc = max(inc, mp_score(orig.rgb, detail,
                                             mp_cols[i], mp_detail[i],
                                             pts[i], uv));
        else if (md == 2) exc = max(exc, mp_score(orig.rgb, detail,
                                                  mp_cols[i], mp_detail[i],
                                                  pts[i], uv));
    }
    inc = clamp(inc * includeStrength * 0.01, 0.0, 1.0);
    exc = clamp(exc * excludeStrength * 0.01, 0.0, 1.0);
    float matte = inc * (1.0 - exc);
    matte = pow(clamp(matte, 0.0, 1.0), max(matteGamma, 0.05));
    matte = clamp((matte - 0.5) * (1.0 + matteContrast * 0.01) + 0.5,
                  0.0, 1.0);
    float lo = matteBlackClip * 0.01;
    float hi = max(matteWhiteClip * 0.01, lo + 0.01);
    matte = clamp((matte - lo) / (hi - lo), 0.0, 1.0);
    if (invertMatte > 0.5) matte = 1.0 - matte;
    matte += (fx_hash(fx_px(uv) + 4.0) - 0.5) *
             ditherAmount * 0.002;
    return vec4(orig.rgb, clamp(matte, 0.0, 1.0) * orig.a);
}
""", None, ()),
        (grade_glsl("mp") + """
float mp_matte_at(vec2 uv) {
    return textureLod(fxa, uv, 0.0).a;
}
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    float matte = mp_matte_at(uv);
    float reach = max(featherRadius, max(edgeBlur, abs(edgeRefine)));
    float sum = matte; float hi = matte; float lo = matte;
    for (int i = 0; i < 8; ++i) {
        float ang = float(i) * AUREA_PI * 0.25;
        vec2 off = fx_uv(vec2(cos(ang), sin(ang)) * max(reach, 0.5));
        float n = mp_matte_at(uv + off);
        sum += n; hi = max(hi, n); lo = min(lo, n);
    }
    float avg = sum / 9.0;
    matte = mix(matte, avg, clamp(featherAmount * 0.008 +
                                  edgeBlur * 0.012, 0.0, 0.9));
    if (edgeRefine > 0.0)
        matte = mix(matte, hi, clamp(edgeRefine * 0.02, 0.0, 1.0));
    else if (edgeRefine < 0.0)
        matte = mix(matte, lo, clamp(-edgeRefine * 0.02, 0.0, 1.0));
    matte = clamp(matte, 0.0, 1.0);
    float edgeBand = clamp((hi - lo) * 1.6, 0.0, 1.0) *
                     (0.35 + 0.65 * matte * (1.0 - matte) * 4.0);
    vec3 fg = orig.rgb;
    float fgLum = fx_luma(fg);
    fg = mix(fg, vec3(fgLum),
             edgeBand * decontaminate * 0.006);
    float spillCap = max(fg.r, max(fg.g, fg.b));
    fg = mix(fg, vec3(min(fg.r, spillCap), min(fg.g, spillCap),
                       min(fg.b, spillCap)),
             edgeBand * spillSuppression * 0.004);
    vec3 bg = orig.rgb;
    if (backgroundBlur > 0.5) {
        vec4 blurred = fx_blur_src(uv, backgroundBlur, 24);
        bg = fx_straight(blurred).rgb;
    }
    bg = mix(vec3(fx_luma(bg)), bg, backgroundSaturation * 0.01);
    bg = mix(bg, backgroundTint.rgb, backgroundTintAmount * 0.01);
    bg *= 1.0 - backgroundDim * 0.01;
    int view = int(floor(viewMode + 0.5));
    vec3 rgb; float alpha;
    if (view == 1) {
        rgb = vec3(matte); alpha = 1.0;
    } else if (view == 2) {
        float ov = overlayEdgeOnly > 0.5 ? edgeBand : matte;
        rgb = mix(orig.rgb, overlayColor.rgb,
                  clamp(ov, 0.0, 1.0) * overlayOpacity * 0.01);
        alpha = orig.a;
    } else if (view == 3) {
        vec2 cell = floor(fx_px(uv) / 18.0);
        float chk = mod(cell.x + cell.y, 2.0);
        vec3 checker = mix(vec3(0.16), vec3(0.42), chk);
        rgb = mix(fx_lin(checker), fg, matte);
        alpha = 1.0;
    } else {
        rgb = mix(bg, fg, matte);
        alpha = mix(orig.a * backgroundOpacity * 0.01, orig.a, matte);
        if (view == 4 && uv.x < splitPosition * 0.01) {
            rgb = vec3(matte); alpha = 1.0;
        }
    }
    if (edgeGlowAmount > 0.5 && view != 1) {
        vec2 go = fx_uv(vec2(max(edgeGlowWidth, 0.5)));
        float glowMatte = (mp_matte_at(uv + vec2(go.x, 0.0)) +
                           mp_matte_at(uv - vec2(go.x, 0.0)) +
                           mp_matte_at(uv + vec2(0.0, go.y)) +
                           mp_matte_at(uv - vec2(0.0, go.y))) * 0.25;
        float rim = clamp(glowMatte - matte, 0.0, 1.0) + edgeBand * 0.5;
        rgb += edgeGlowColor.rgb * rim * edgeGlowAmount * 0.008;
        alpha = max(alpha, clamp(rim * edgeGlowAmount * 0.01, 0.0, 1.0));
    }
    if (showPrompts > 0.5 && view != 1) {
        vec2 px = fx_px(uv);
        vec2 pts[6];
        pts[0] = prompt1; pts[1] = prompt2; pts[2] = prompt3;
        pts[3] = prompt4; pts[4] = prompt5; pts[5] = prompt6;
        float modes[6];
        modes[0] = prompt1Mode; modes[1] = prompt2Mode;
        modes[2] = prompt3Mode; modes[3] = prompt4Mode;
        modes[4] = prompt5Mode; modes[5] = prompt6Mode;
        for (int i = 0; i < 6; ++i) {
            int md = int(floor(modes[i] + 0.5));
            if (md == 0) continue;
            float dd = length(px - fx_px(pts[i]));
            if (dd < promptDotSize) {
                vec3 dotCol = md == 1 ? fx_lin(vec3(0.1, 0.9, 0.3))
                                      : fx_lin(vec3(0.95, 0.15, 0.1));
                float ring = smoothstep(promptDotSize,
                                        promptDotSize - 2.0, dd);
                float hole = smoothstep(promptDotSize * 0.45,
                                        promptDotSize * 0.3, dd);
                rgb = mix(rgb, dotCol, ring);
                rgb = mix(rgb, vec3(1.0), hole * 0.85);
                alpha = max(alpha, ring);
            }
        }
    }
    rgb = mp_grade(rgb);
    return mp_finish(orig, rgb, alpha);
}
""", None, ("fxa",)),
    ],
    margin=96,
)

# ==========================================================================
# 4. Nitrate (FilmConvert)
# ==========================================================================
plugin(
    slug="nitrate", name="Nitrate", vendor="FilmConvert",
    vendor_slug="filmconvert", category="FilmConvert Color",
    summary=("Film emulation with eight own stock looks, exposure, tone "
             "curve, split toning, colour grain with shadow/highlight "
             "weighting, halation, bloom, diffusion, vignette, gate "
             "weave, dust, scratches, flicker and fringe."),
    params=[
        E("filmStock", "Film Stock",
          ["Daylight 250 (own look)", "Tungsten 500 (own look)",
           "Vintage 100 (own look)", "Mono 400 (own look)",
           "Faded 70s (own look)", "Vivid Slide (own look)",
           "Bleach Bypass (own look)", "Sepia Archive (own look)"], 0),
        F("stockAmount", "Stock Amount (%)", 100, 0, 100),
        F("exposure", "Exposure (EV)", 0, -3, 3),
        F("blackPoint", "Black Point (%)", 0, -50, 50),
        F("whitePoint", "White Point (%)", 100, 50, 150),
        F("shadowLift", "Shadow Lift (%)", 8, 0, 100),
        C("shadowTint", "Shadow Tint", "#2A3B52"),
        F("shadowTintAmount", "Shadow Tint Amount (%)", 18, 0, 100),
        F("highlightRolloff", "Highlight Rolloff (%)", 45, 0, 100),
        C("highlightTint", "Highlight Tint", "#FFE3C2"),
        F("highlightTintAmount", "Highlight Tint Amount (%)", 14, 0, 100),
        F("splitToneBalance", "Split Tone Balance (%)", 50, 0, 100),
        F("fadeAmount", "Fade (%)", 6, 0, 100),
        Curve("toneCurve", "Tone Curve"),
        F("curveAmount", "Curve Amount (%)", 0, 0, 100),
        F("grainAmount", "Grain Amount (%)", 32, 0, 100),
        F("grainSize", "Grain Size (px)", 1.6, 0.5, 8),
        F("grainChroma", "Colour Grain (%)", 35, 0, 100),
        B("grainAnimated", "Animated Grain", True),
        F("grainSpeed", "Grain Speed (%)", 100, 0, 300),
        F("grainShadowWeight", "Grain in Shadows (%)", 80, 0, 200),
        F("grainHighlightWeight", "Grain in Highlights (%)", 45, 0, 200),
        F("grainSoftness", "Grain Softness (%)", 30, 0, 100),
        F("halationAmount", "Halation Amount (%)", 35, 0, 200),
        F("halationRadius", "Halation Radius (px)", 34, 0, 100),
        F("halationThreshold", "Halation Threshold (%)", 55, 0, 100),
        F("halationSoftness", "Halation Softness (%)", 55, 0, 100),
        C("halationTint", "Halation Tint", "#FF5A26"),
        E("halationQuality", "Halation Quality", QUALITY, 1),
        F("bloomAmount", "Bloom Amount (%)", 22, 0, 200),
        F("bloomRadius", "Bloom Radius (px)", 52, 0, 140),
        F("bloomThreshold", "Bloom Threshold (%)", 60, 0, 100),
        F("diffusionAmount", "Diffusion (%)", 12, 0, 100),
        F("sharpenAmount", "Sharpen (%)", 10, 0, 200),
        F("fringeAmount", "Colour Fringe (px)", 1.2, 0, 20),
        F("vignetteAmount", "Vignette Amount (%)", 28, 0, 100),
        F("vignetteSize", "Vignette Size (%)", 75, 10, 150),
        F("vignetteSoftness", "Vignette Softness (%)", 60, 0, 100),
        Pt("vignetteCenter", "Vignette Centre", [0.5, 0.5]),
        F("gateWeave", "Gate Weave (px)", 1.2, 0, 12),
        F("weaveSpeed", "Weave Speed (%)", 60, 0, 300),
        F("weaveRotation", "Weave Rotation (deg)", 0.4, 0, 5),
        F("dustAmount", "Dust (%)", 12, 0, 100),
        F("dustSize", "Dust Size (%)", 50, 5, 200),
        F("dustDarkness", "Dust Darkness (%)", 80, 0, 100),
        F("scratchAmount", "Scratches (%)", 8, 0, 100),
        F("scratchBrightness", "Scratch Brightness (%)", 55, 0, 200),
        F("flickerAmount", "Flicker (%)", 6, 0, 100),
        F("flickerSpeed", "Flicker Speed (%)", 100, 0, 300),
        I("seed", "Random Seed", 11, 0, 100000),
    ] + grade_params(contrast=18, saturation=105) + output_params(),
    preset_list=presets(
        ("Default", {}),
        ("Clean Daylight", {"grainAmount": 14, "dustAmount": 0,
                            "scratchAmount": 0, "gateWeave": 0.4,
                            "flickerAmount": 0, "saturation": 102,
                            "contrast": 12}),
        ("Tungsten Night", {"filmStock": 1, "exposure": 0.3,
                            "grainAmount": 45, "halationAmount": 55,
                            "bloomAmount": 40, "saturation": 100}),
        ("Vintage Reel", {"filmStock": 2, "fadeAmount": 22,
                          "dustAmount": 45, "scratchAmount": 35,
                          "gateWeave": 3.5, "flickerAmount": 18,
                          "saturation": 92}),
        ("Mono Newsreel", {"filmStock": 3, "contrast": 35,
                           "grainAmount": 55, "grainChroma": 0,
                           "scratchAmount": 25, "saturation": 100}),
        ("Faded Seventies", {"filmStock": 4, "fadeAmount": 30,
                             "saturation": 80, "temperature": 18,
                             "shadowTintAmount": 30}),
        ("Vivid Slide", {"filmStock": 5, "saturation": 135,
                         "contrast": 28, "grainAmount": 10,
                         "sharpenAmount": 35}),
        ("Bleach Bypass", {"filmStock": 6, "contrast": 42,
                           "saturation": 62, "grainAmount": 38,
                           "shadowLift": 2}),
        ("Sepia Archive", {"filmStock": 7, "fadeAmount": 26,
                           "dustAmount": 55, "scratchAmount": 42,
                           "gateWeave": 4.5, "vignetteAmount": 55}),
        ("Heavy Halation", {"halationAmount": 110, "halationRadius": 60,
                            "halationThreshold": 40, "exposure": 0.2,
                            "bloomAmount": 45}),
        ("Dream Diffusion", {"diffusionAmount": 55, "bloomAmount": 70,
                             "bloomRadius": 85, "contrast": 2,
                             "grainAmount": 18}),
        ("Split Tone Teal", {"shadowTint": "#173F4A",
                             "shadowTintAmount": 55,
                             "highlightTint": "#FFD9A8",
                             "highlightTintAmount": 45,
                             "splitToneBalance": 42}),
        ("Crushed Noir", {"filmStock": 3, "blackPoint": 14,
                          "contrast": 55, "shadowLift": 0,
                          "vignetteAmount": 60, "grainAmount": 48}),
        ("Soft Portrait Film", {"diffusionAmount": 32,
                                "highlightRolloff": 70,
                                "saturation": 96, "contrast": 6,
                                "grainAmount": 20, "sharpenAmount": 0}),
    ),
    passes=[
        (grade_glsl("nt") + """
vec4 aurea_main(vec2 uv) {
    vec4 blurred = fx_straight(fx_blur_src(uv, halationRadius,
                                           nt_taps(halationQuality)));
    vec4 bright = fx_bright(blurred, halationThreshold * 0.01,
                            0.05 + halationSoftness * 0.006);
    return vec4(max(blurred.rgb, vec3(0.0)), fx_luma(bright.rgb));
}
""", 0.25, ()),
        (grade_glsl("nt") + """
vec4 aurea_main(vec2 uv) {
    vec4 blurred = fx_straight(fx_blur_src(uv, bloomRadius, 28));
    vec4 bright = fx_bright(blurred, bloomThreshold * 0.01, 0.3);
    return vec4(max(blurred.rgb, vec3(0.0)), fx_luma(bright.rgb));
}
""", 0.25, ()),
        (grade_glsl("nt") + """
vec4 aurea_main(vec2 uv) {
    float frame = floor(aurea.time.y);
    float weaveStep = floor(aurea.time.x * weaveSpeed * 0.24);
    vec2 weave = (fx_hash2(vec2(weaveStep, float(seed))) - 0.5) *
                 fx_uv(vec2(gateWeave * 2.0));
    float wobble = (fx_hash(vec2(weaveStep, float(seed) + 3.0)) - 0.5) *
                   weaveRotation * 0.01745;
    vec2 wuv = vec2(0.5) + fx_rot(uv - vec2(0.5), wobble) + weave;
    vec4 orig = fx_straight(fx_src(uv));
    vec4 src = fx_straight(fx_src(wuv));
    float aspect = aurea.region.z / max(aurea.region.w, 1.0);
    vec2 radial = (uv - vec2(0.5)) * vec2(aspect, 1.0);
    vec2 fringeOff = radial * fx_uv(vec2(fringeAmount));
    vec3 fringe = vec3(
        fx_straight(fx_src(wuv + fringeOff)).r, src.g,
        fx_straight(fx_src(wuv - fringeOff)).b);
    vec3 rgb = mix(src.rgb, fringe, clamp(length(radial) * 1.6, 0.0, 1.0));
    rgb *= exp2(exposure);
    int stock = int(floor(filmStock + 0.5));
    float satMul = saturation * 0.01;
    float conAdd = contrast * 0.01;
    float tempAdd = temperature * 0.01;
    float fadeAdd = fadeAmount * 0.01;
    float mono = 0.0;
    vec3 stockTint = vec3(1.0);
    if (stock == 1) { tempAdd -= 0.35; satMul *= 0.92; conAdd += 0.06;
                      stockTint = vec3(0.94, 1.0, 1.10); }
    else if (stock == 2) { tempAdd += 0.22; satMul *= 0.78;
                      fadeAdd += 0.10; stockTint = vec3(1.08, 1.0, 0.88); }
    else if (stock == 3) { mono = 1.0; conAdd += 0.12;
                      stockTint = vec3(1.02, 1.0, 0.97); }
    else if (stock == 4) { tempAdd += 0.15; satMul *= 0.72;
                      fadeAdd += 0.20; conAdd -= 0.10;
                      stockTint = vec3(1.10, 0.98, 0.82); }
    else if (stock == 5) { satMul *= 1.30; conAdd += 0.14; }
    else if (stock == 6) { satMul *= 0.55; conAdd += 0.30;
                      stockTint = vec3(0.98, 1.0, 1.02); }
    else if (stock == 7) { mono = 0.85; tempAdd += 0.30;
                      fadeAdd += 0.14; stockTint = vec3(1.16, 0.98, 0.72); }
    float stockF = stockAmount * 0.01;
    rgb *= mix(vec3(1.0), stockTint, stockF);
    rgb *= vec3(1.0 + tempAdd * 0.25 * stockF + temperature * 0.0012,
                1.0 + tintShift * 0.0012,
                1.0 - tempAdd * 0.25 * stockF - temperature * 0.0012);
    float lum = fx_luma(rgb);
    rgb = mix(vec3(lum), rgb, mix(saturation * 0.01, satMul, stockF));
    rgb = mix(rgb, vec3(fx_luma(rgb)), mono * stockF);
    rgb = (rgb - 0.18) * (1.0 + mix(contrast * 0.01, conAdd, stockF)) +
          0.18 + brightness * 0.004;
    float bp = blackPoint * 0.01;
    float wp = max(whitePoint * 0.01, bp + 0.05);
    rgb = clamp((rgb - bp) / (wp - bp), 0.0, 4.0);
    lum = clamp(fx_luma(rgb), 0.0, 1.0);
    rgb += vec3(shadowLift * 0.002) * pow(1.0 - lum, 2.0);
    float balance = splitToneBalance * 0.01;
    float shW = pow(clamp(1.0 - lum - balance * 0.3, 0.0, 1.0), 2.0);
    float hiW = pow(clamp(lum - balance * 0.4, 0.0, 1.0), 2.0);
    rgb = mix(rgb, shadowTint.rgb * (0.25 + lum),
              shW * shadowTintAmount * 0.01);
    rgb = mix(rgb, highlightTint.rgb * (0.4 + lum * 0.8),
              hiW * highlightTintAmount * 0.01);
    float roll = highlightRolloff * 0.01;
    rgb = mix(rgb, rgb / (rgb + vec3(0.45)) * 1.45,
              roll * smoothstep(0.35, 1.2, lum));
    if (curveAmount > 0.5) {
        vec3 curved = vec3(toneCurve(clamp(rgb.r, 0.0, 1.0)),
                           toneCurve(clamp(rgb.g, 0.0, 1.0)),
                           toneCurve(clamp(rgb.b, 0.0, 1.0)));
        rgb = mix(rgb, curved, curveAmount * 0.01);
    }
    rgb = pow(max(rgb, vec3(0.0)), vec3(1.0 / max(gamma, 0.05)));
    if (abs(hueShift) > 0.01) {
        vec3 hsv = fx_rgb2hsv(fx_srgb(max(rgb, vec3(0.0))));
        hsv.x = fract(hsv.x + hueShift / 360.0);
        rgb = fx_lin(fx_hsv2rgb(hsv));
    }
    float fade = mix(fadeAmount * 0.01, fadeAdd, stockF);
    rgb = rgb * (1.0 - fade * 0.55) +
          fade * 0.16 * vec3(1.05, 0.98, 0.88);
    vec4 halo = textureLod(fxa, wuv, 0.0);
    vec4 bloom = textureLod(fxb, wuv, 0.0);
    rgb += halationTint.rgb * halo.a * halationAmount * 0.012;
    rgb += bloom.rgb * bloom.a * bloomAmount * 0.010;
    rgb = mix(rgb, bloom.rgb * (0.6 + lum * 0.7),
              diffusionAmount * 0.006);
    rgb += (src.rgb - bloom.rgb) * sharpenAmount * 0.008;
    float gFrame = grainAnimated > 0.5 ?
        floor(frame * grainSpeed * 0.01) : 0.0;
    vec2 gCell = floor(fx_px(uv) / max(grainSize, 0.25)) +
                 vec2(gFrame * 17.0, float(seed));
    float gMono = fx_hash(gCell) - 0.5;
    float gSoft = fx_noise(fx_px(uv) / max(grainSize * 2.2, 0.5) +
                           gFrame * 7.0) - 0.5;
    gMono = mix(gMono, gSoft * 1.4, grainSoftness * 0.01);
    vec3 gCol = vec3(fx_hash(gCell + 1.7), fx_hash(gCell + 4.3),
                     fx_hash(gCell + 8.9)) - 0.5;
    vec3 grain = mix(vec3(gMono), gCol, grainChroma * 0.01);
    float gWeight = mix(grainShadowWeight, grainHighlightWeight,
                        clamp(lum, 0.0, 1.0)) * 0.01;
    gWeight *= 1.0 - abs(lum - 0.42) * 0.55;
    rgb += grain * grainAmount * 0.0035 * clamp(gWeight, 0.05, 2.0);
    if (dustAmount > 0.5) {
        float cellPx = 110.0 * 50.0 / max(dustSize, 1.0);
        vec2 cell = floor(fx_px(uv) / cellPx);
        vec2 cellUv = fract(fx_px(uv) / cellPx);
        vec2 spot = fx_hash2(cell + vec2(floor(frame / 6.0), float(seed)));
        float h = fx_hash(cell + 31.0 + floor(frame / 6.0));
        float speck = smoothstep(0.05, 0.0, length(cellUv - spot)) *
                      step(1.0 - dustAmount * 0.008, h);
        rgb = mix(rgb, vec3(0.02), speck * dustDarkness * 0.01);
    }
    if (scratchAmount > 0.5) {
        float col = floor(fx_px(uv).x / 2.0);
        float h = fx_hash(vec2(col, floor(frame / 18.0) + float(seed)));
        float line = step(1.0 - scratchAmount * 0.0016, h) *
                     (0.5 + 0.5 * fx_noise(vec2(uv.y * 40.0, col)));
        rgb += vec3(line * 0.16 * scratchBrightness * 0.01);
    }
    float flickStep = floor(aurea.time.x * flickerSpeed * 0.24);
    rgb *= 1.0 + (fx_hash(vec2(flickStep, float(seed) + 5.0)) - 0.5) *
           flickerAmount * 0.004;
    float vd = length((uv - vignetteCenter) * vec2(aspect, 1.0));
    float vIn = vignetteSize * 0.006;
    float vOut = vIn + vignetteSoftness * 0.008 + 0.05;
    float vig = smoothstep(vIn, vOut, vd);
    rgb *= 1.0 - vig * vignetteAmount * 0.01;
    return nt_finish(orig, rgb, src.a);
}
""", None, ("fxa", "fxb")),
    ],
    margin=160,
)

# ==========================================================================
# 5. Cinematch (FilmConvert)
# ==========================================================================
plugin(
    slug="cinematch", name="Cinematch", vendor="FilmConvert",
    vendor_slug="filmconvert", category="FilmConvert Color",
    summary=("Matches this layer's colours to one or two reference layers "
             "by comparing per-channel mean, spread, black/white points "
             "and chroma sampled on a grid in the shader, with white "
             "balance, zone saturation, lift/gamma/gain and skin-tone "
             "protection."),
    params=[
        Layer("reference", "Reference Layer"),
        Layer("reference2", "Reference Layer 2"),
        F("referenceBlend", "Reference Blend (%)", 0, 0, 100),
        E("matchMode", "Match Mode",
          ["Mean + Spread", "Mean Only", "Spread Only",
           "White Balance Only", "Black/White Points"], 0),
        E("viewMode", "View", ["Result", "Reference", "Split",
                               "Reference 2", "Stats"], 0),
        F("strength", "Match Strength (%)", 85, 0, 100),
        F("matchColor", "Colour Match (%)", 100, 0, 100),
        F("matchLuma", "Luma Match (%)", 100, 0, 100),
        F("contrastMatch", "Contrast Match (%)", 80, 0, 100),
        F("saturationMatch", "Saturation Match (%)", 70, 0, 100),
        F("whiteBalance", "White Balance (%)", 60, 0, 100),
        F("exposureMatch", "Exposure Match (%)", 70, 0, 100),
        F("blackMatch", "Black Point Match (%)", 50, 0, 100),
        F("whiteMatch", "White Point Match (%)", 50, 0, 100),
        F("midtoneMatch", "Midtone Match (%)", 45, 0, 100),
        E("sampleQuality", "Sample Grid", ["3 x 3", "4 x 4", "5 x 5"], 2),
        F("sampleInset", "Sample Inset (%)", 8, 0, 40),
        F("sampleCenterWeight", "Centre Sample Weight (%)", 35, 0, 100),
        F("sampleAlphaThreshold", "Sample Alpha Threshold (%)", 12, 0, 90),
        F("redTrim", "Red Trim (%)", 100, 0, 200),
        F("greenTrim", "Green Trim (%)", 100, 0, 200),
        F("blueTrim", "Blue Trim (%)", 100, 0, 200),
        C("liftColor", "Lift Colour", "#101820"),
        F("liftAmount", "Lift Amount (%)", 0, 0, 100),
        C("gammaColor", "Gamma Colour", "#808080"),
        F("gammaAmount", "Gamma Colour Amount (%)", 0, 0, 100),
        C("gainColor", "Gain Colour", "#FFFFFF"),
        F("gainAmount", "Gain Amount (%)", 0, 0, 100),
        F("shadowSaturation", "Shadow Saturation (%)", 100, 0, 250),
        F("midtoneSaturation", "Midtone Saturation (%)", 100, 0, 250),
        F("highlightSaturation", "Highlight Saturation (%)", 100, 0, 250),
        F("skinProtect", "Skin Tone Protect (%)", 55, 0, 100),
        F("skinHueCenter", "Skin Hue Centre (deg)", 24, 0, 90),
        F("skinHueWidth", "Skin Hue Width (deg)", 32, 4, 90),
        F("highlightProtect", "Highlight Protect (%)", 30, 0, 100),
        F("shadowProtect", "Shadow Protect (%)", 30, 0, 100),
        F("gamutSoftClip", "Gamut Soft Clip (%)", 35, 0, 100),
        F("clampAmount", "Output Clamp", 1.6, 0.5, 4.0),
        F("splitPosition", "Split Position (%)", 50, 0, 100),
        F("splitLineWidth", "Split Line Width (px)", 2, 0, 20),
        C("splitLineColor", "Split Line Colour", "#FFFFFF"),
        F("referenceOpacity", "Reference Opacity (%)", 100, 0, 100),
        F("ditherAmount", "Dither (%)", 3, 0, 50),
        I("seed", "Random Seed", 6, 0, 100000),
    ] + grade_params() + output_params(),
    preset_list=presets(
        ("Default", {}),
        ("Full Match", {"strength": 100, "contrastMatch": 100,
                        "saturationMatch": 100, "whiteBalance": 100,
                        "exposureMatch": 100, "blackMatch": 85,
                        "whiteMatch": 85}),
        ("Gentle Nudge", {"strength": 45, "contrastMatch": 40,
                          "saturationMatch": 40, "exposureMatch": 35}),
        ("White Balance Only", {"matchMode": 3, "whiteBalance": 100}),
        ("Luma Only", {"matchColor": 0, "matchLuma": 100,
                       "saturationMatch": 0, "whiteBalance": 0}),
        ("Colour Only", {"matchLuma": 0, "matchColor": 100,
                         "exposureMatch": 0}),
        ("Black White Points", {"matchMode": 4, "blackMatch": 100,
                                "whiteMatch": 100, "midtoneMatch": 70}),
        ("Protect Skin", {"skinProtect": 92, "strength": 90,
                          "skinHueWidth": 42}),
        ("Two References", {"referenceBlend": 50, "strength": 92}),
        ("Warm Trim", {"redTrim": 112, "blueTrim": 88,
                       "temperature": 14, "gainAmount": 25,
                       "gainColor": "#FFE8CC"}),
        ("Cool Shadows", {"liftColor": "#12283C", "liftAmount": 55,
                          "shadowSaturation": 80,
                          "highlightSaturation": 108}),
        ("Split Compare", {"viewMode": 2, "splitPosition": 50,
                           "splitLineWidth": 3, "strength": 95,
                           "saturationMatch": 85}),
        ("Stats Check", {"viewMode": 4, "strength": 92,
                         "sampleQuality": 2, "contrastMatch": 90}),
        ("Broadcast Safe", {"gamutSoftClip": 85, "clampAmount": 1.0,
                            "highlightProtect": 60, "strength": 88}),
    ),
    passes=[
        (grade_glsl("cm") + """
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    if (!reference_connected && !reference2_connected)
        return fx_out(orig);
    float inset = sampleInset * 0.01;
    int grid = int(floor(sampleQuality + 0.5)) + 3;
    vec3 sMean = vec3(0.0); vec3 sSq = vec3(0.0);
    vec3 rMean = vec3(0.0); vec3 rSq = vec3(0.0);
    vec3 sMin = vec3(10.0); vec3 sMax = vec3(0.0);
    vec3 rMin = vec3(10.0); vec3 rMax = vec3(0.0);
    float sChroma = 0.0; float rChroma = 0.0;
    float sW = 0.0; float rW = 0.0;
    float refBlendF = reference2_connected ?
        (reference_connected ? referenceBlend * 0.01 : 1.0) : 0.0;
    for (int j = 0; j < 5; ++j) {
        if (j >= grid) break;
        for (int i = 0; i < 5; ++i) {
            if (i >= grid) break;
            vec2 guv = vec2(inset) +
                (vec2(float(i), float(j)) + 0.5) / float(grid) *
                (1.0 - 2.0 * inset);
            float centreW = 1.0 - sampleCenterWeight * 0.01 *
                clamp(length(guv - vec2(0.5)) * 1.8, 0.0, 1.0);
            vec4 s = fx_straight(fx_src(guv));
            vec4 r = reference_connected ?
                fx_straight(textureLod(reference, guv, 0.0)) : vec4(0.0);
            if (reference2_connected) {
                vec4 r2 = fx_straight(textureLod(reference2, guv, 0.0));
                r = mix(r, r2, refBlendF);
            }
            float sw = centreW * smoothstep(sampleAlphaThreshold * 0.01,
                sampleAlphaThreshold * 0.01 + 0.2, s.a);
            float rw = centreW * smoothstep(sampleAlphaThreshold * 0.01,
                sampleAlphaThreshold * 0.01 + 0.2, r.a);
            sMean += s.rgb * sw; sSq += s.rgb * s.rgb * sw; sW += sw;
            rMean += r.rgb * rw; rSq += r.rgb * r.rgb * rw; rW += rw;
            if (sw > 0.01) { sMin = min(sMin, s.rgb);
                             sMax = max(sMax, s.rgb); }
            if (rw > 0.01) { rMin = min(rMin, r.rgb);
                             rMax = max(rMax, r.rgb); }
            sChroma += length(s.rgb - vec3(fx_luma(s.rgb))) * sw;
            rChroma += length(r.rgb - vec3(fx_luma(r.rgb))) * rw;
        }
    }
    sMean /= max(sW, 0.001); rMean /= max(rW, 0.001);
    vec3 sStd = sqrt(max(sSq / max(sW, 0.001) - sMean * sMean,
                         vec3(0.0004)));
    vec3 rStd = sqrt(max(rSq / max(rW, 0.001) - rMean * rMean,
                         vec3(0.0004)));
    int mode = int(floor(matchMode + 0.5));
    float meanF = (mode == 2) ? 0.0 : 1.0;
    float stdF = (mode == 1 || mode == 3) ? 0.0 : 1.0;
    vec3 ratio = clamp(rStd / max(sStd, vec3(0.02)), vec3(0.3), vec3(3.0));
    ratio = mix(vec3(1.0), ratio, stdF * contrastMatch * 0.01);
    vec3 matched = (orig.rgb - sMean) * ratio + mix(sMean, rMean, meanF);
    if (mode == 4 || blackMatch > 0.5 || whiteMatch > 0.5) {
        vec3 sRange = max(sMax - sMin, vec3(0.05));
        vec3 rRange = max(rMax - rMin, vec3(0.05));
        vec3 bw = (orig.rgb - sMin) / sRange * rRange + rMin;
        float bwF = mode == 4 ? 1.0 :
            max(blackMatch, whiteMatch) * 0.01;
        matched = mix(matched, bw, bwF * 0.65);
        matched = mix(matched, matched +
            (rMin - sMin) * blackMatch * 0.004, 0.5);
        matched = mix(matched, matched +
            (rMax - sMax) * whiteMatch * 0.004, 0.5);
    }
    float sLumMean = max(fx_luma(sMean), 0.01);
    float rLumMean = max(fx_luma(rMean), 0.01);
    float expGain = clamp(rLumMean / sLumMean, 0.35, 2.8);
    matched *= mix(1.0, expGain, exposureMatch * 0.01 * 0.55);
    float midGamma = clamp(log(max(rLumMean, 0.02)) /
                           log(max(sLumMean, 0.02)), 0.55, 1.8);
    matched = pow(max(matched, vec3(0.0)),
                  vec3(mix(1.0, midGamma, midtoneMatch * 0.01)));
    float mLum = fx_luma(matched);
    float oLum = fx_luma(orig.rgb);
    matched = mix(vec3(oLum) + (matched - vec3(mLum)), matched,
                  matchColor * 0.01);
    float newLum = fx_luma(matched);
    matched += vec3(mix(oLum, newLum, matchLuma * 0.01) - newLum);
    if (mode == 3 || whiteBalance > 0.5) {
        vec3 gains = clamp(rMean / max(sMean, vec3(0.02)),
                           vec3(0.4), vec3(2.5));
        gains /= max(fx_luma(gains), 0.001);
        float wbF = (mode == 3) ? 1.0 : whiteBalance * 0.01;
        matched *= mix(vec3(1.0), gains, wbF * 0.7);
    }
    float satRatio = clamp((rChroma / max(rW, 0.001)) /
                           max(sChroma / max(sW, 0.001), 0.005), 0.3, 3.0);
    float satF = mix(1.0, satRatio, saturationMatch * 0.01);
    matched = mix(vec3(fx_luma(matched)), matched, satF);
    matched *= vec3(redTrim, greenTrim, blueTrim) * 0.01;
    float lumNow = clamp(fx_luma(matched), 0.0, 1.0);
    float zoneSat = shadowSaturation * pow(1.0 - lumNow, 2.0) +
        midtoneSaturation * (1.0 - abs(lumNow - 0.5) * 2.0) +
        highlightSaturation * lumNow * lumNow;
    matched = mix(vec3(fx_luma(matched)), matched,
                  clamp(zoneSat * 0.01, 0.0, 2.5));
    matched += liftColor.rgb * liftAmount * 0.01 *
               pow(1.0 - lumNow, 2.0);
    vec3 gammaVec = mix(vec3(1.0),
        clamp(gammaColor.rgb * 2.0, vec3(0.25), vec3(3.0)),
        gammaAmount * 0.01);
    matched = pow(max(matched, vec3(0.0)), 1.0 / gammaVec);
    matched *= mix(vec3(1.0), gainColor.rgb * 1.6, gainAmount * 0.01);
    float str = strength * 0.01;
    vec3 hsv = fx_rgb2hsv(fx_srgb(orig.rgb));
    float hueDeg = hsv.x * 360.0;
    float hueD = abs(hueDeg - skinHueCenter);
    hueD = min(hueD, 360.0 - hueD);
    float skin = (1.0 - smoothstep(skinHueWidth * 0.5,
                                   skinHueWidth, hueD)) *
                 smoothstep(0.08, 0.25, hsv.y) *
                 (1.0 - smoothstep(0.75, 0.95, hsv.y)) *
                 smoothstep(0.08, 0.25, hsv.z);
    str *= 1.0 - skin * skinProtect * 0.01;
    str *= 1.0 - highlightProtect * 0.01 * smoothstep(0.75, 1.1, oLum);
    str *= 1.0 - shadowProtect * 0.01 * (1.0 - smoothstep(0.0, 0.18, oLum));
    vec3 rgb = mix(orig.rgb, matched, clamp(str, 0.0, 1.0));
    float soft = gamutSoftClip * 0.01;
    rgb = mix(rgb, rgb / (rgb + vec3(0.55)) * 1.55 *
              clampAmount, soft * smoothstep(0.5, 1.2, fx_luma(rgb)));
    rgb = clamp(rgb, vec3(0.0), vec3(clampAmount));
    rgb = cm_grade(rgb);
    rgb += vec3((fx_hash(fx_px(uv) + float(seed)) - 0.5) *
                ditherAmount * 0.002);
    int view = int(floor(viewMode + 0.5));
    float alpha = orig.a;
    if (view == 1 || view == 3) {
        vec4 ref = (view == 3 && reference2_connected) ?
            fx_straight(textureLod(reference2, uv, 0.0)) :
            fx_straight(textureLod(reference, uv, 0.0));
        rgb = mix(orig.rgb, ref.rgb, referenceOpacity * 0.01);
        alpha = mix(orig.a, ref.a, referenceOpacity * 0.01);
    } else if (view == 2) {
        float splitX = splitPosition * 0.01;
        if (uv.x > splitX) {
            vec4 ref = fx_straight(textureLod(reference, uv, 0.0));
            rgb = mix(rgb, ref.rgb, referenceOpacity * 0.01);
        }
        float lineD = abs(fx_px(uv).x - splitX * aurea.region.z);
        if (lineD < splitLineWidth)
            rgb = splitLineColor.rgb;
    } else if (view == 4) {
        rgb = orig.rgb * 0.35;
        float barY = uv.y;
        vec3 means[2];
        means[0] = sMean; means[1] = rMean;
        for (int row = 0; row < 2; ++row) {
            float y0 = 0.78 + float(row) * 0.09;
            if (barY > y0 && barY < y0 + 0.06) {
                vec3 mv = means[row];
                float chan = uv.x < 0.34 ? mv.r :
                             (uv.x < 0.67 ? mv.g : mv.b);
                float localX = fract(uv.x * 3.0);
                vec3 barCol = uv.x < 0.34 ? vec3(0.9, 0.25, 0.2) :
                    (uv.x < 0.67 ? vec3(0.25, 0.85, 0.3)
                                 : vec3(0.3, 0.45, 0.95));
                if (localX < clamp(chan, 0.0, 1.0))
                    rgb = fx_lin(barCol) * (row == 0 ? 0.75 : 1.1);
            }
        }
        alpha = 1.0;
    }
    return cm_finish(orig, rgb, alpha);
}
""", None, ()),
    ],
    margin=0,
)

# ==========================================================================
# 6. Hazy (FilmConvert)
# ==========================================================================
plugin(
    slug="hazy", name="Hazy", vendor="FilmConvert",
    vendor_slug="filmconvert", category="FilmConvert Color",
    summary=("Atmospheric haze and fog glow: layered distance falloff "
             "from luma, radial and horizon cues, two-scale highlight "
             "bloom, sun glow with light rays, drifting haze texture, "
             "contrast and saturation loss."),
    params=[
        F("hazeDensity", "Haze Density (%)", 45, 0, 100),
        C("hazeColor", "Haze Colour (Near)", "#C9D6E4"),
        C("hazeFarColor", "Haze Colour (Far)", "#E6EEF6"),
        Gradient("hazeGradient", "Haze Gradient"),
        F("hazeGradientAmount", "Gradient Amount (%)", 0, 0, 100),
        E("falloffMode", "Falloff Mode",
          ["Luma", "Radial", "Horizon", "Mixed"], 3),
        F("falloffPower", "Falloff Power", 1.2, 0.2, 4.0),
        F("fogNear", "Fog Near (%)", 20, 0, 100),
        F("fogFar", "Fog Far (%)", 95, 0, 100),
        F("lumaWeight", "Luma Weight (%)", 40, 0, 200),
        F("radialWeight", "Radial Weight (%)", 30, 0, 200),
        F("horizonWeight", "Horizon Weight (%)", 30, 0, 200),
        F("glowAmount", "Glow Amount (%)", 55, 0, 200),
        F("glowThreshold", "Glow Threshold (%)", 45, 0, 100),
        F("glowRadius", "Glow Radius (px)", 55, 0, 140),
        F("glowSoftness", "Glow Softness (%)", 60, 0, 100),
        E("glowQuality", "Glow Quality", QUALITY, 1),
        F("wideGlowAmount", "Wide Glow Amount (%)", 35, 0, 200),
        F("wideGlowRadius", "Wide Glow Radius (px)", 120, 0, 240),
        F("contrastLoss", "Contrast Loss (%)", 30, 0, 100),
        F("saturationLoss", "Saturation Loss (%)", 35, 0, 100),
        F("brightnessLift", "Brightness Lift (%)", 12, -50, 100),
        F("blackLift", "Black Lift (%)", 10, 0, 100),
        A("lightDirection", "Light Direction", -35),
        F("lightStrength", "Light Strength (%)", 45, 0, 100),
        Pt("sunPoint", "Sun Point", [0.72, 0.24]),
        F("sunAmount", "Sun Glow (%)", 35, 0, 200),
        F("sunSize", "Sun Size (%)", 42, 2, 150),
        C("sunColor", "Sun Colour", "#FFE9C4"),
        F("raysAmount", "Light Rays (%)", 22, 0, 200),
        F("raysDecay", "Rays Decay (%)", 82, 10, 100),
        E("raysQuality", "Rays Quality", QUALITY, 1),
        Pt("center", "Centre", [0.5, 0.42]),
        F("radialSize", "Radial Size (%)", 80, 5, 200),
        F("horizonHeight", "Horizon Height (%)", 40, 0, 100),
        F("noiseAmount", "Haze Texture (%)", 30, 0, 100),
        F("noiseScale", "Texture Scale (%)", 30, 1, 200),
        F("noiseSpeed", "Texture Drift (%)", 25, 0, 200),
        I("noiseOctaves", "Texture Detail (octaves)", 3, 1, 6),
        F("noiseContrast", "Texture Contrast (%)", 50, 0, 200),
        F("vignetteAmount", "Vignette Amount (%)", 12, 0, 100),
        F("vignetteSize", "Vignette Size (%)", 85, 10, 180),
        F("grainAmount", "Grain Amount (%)", 8, 0, 100),
        F("grainSize", "Grain Size (px)", 1.5, 0.5, 8),
        I("seed", "Random Seed", 5, 0, 100000),
    ] + grade_params() + output_params(),
    preset_list=presets(
        ("Default", {}),
        ("Morning Mist", {"hazeDensity": 60, "hazeColor": "#E3EBF2",
                          "hazeFarColor": "#F2F6FA", "falloffMode": 2,
                          "glowAmount": 40, "sunAmount": 55}),
        ("Golden Haze", {"hazeColor": "#F2D8A8",
                         "hazeFarColor": "#FAEBC8", "hazeDensity": 50,
                         "glowAmount": 85, "lightStrength": 70,
                         "brightnessLift": 18, "sunAmount": 90,
                         "temperature": 16}),
        ("City Smog", {"hazeColor": "#B9B4A6", "hazeFarColor": "#CFC9BA",
                       "hazeDensity": 70, "saturationLoss": 60,
                       "contrastLoss": 45, "sunAmount": 12}),
        ("Dream Glow", {"hazeDensity": 30, "glowAmount": 120,
                        "glowRadius": 90, "glowThreshold": 30,
                        "wideGlowAmount": 80, "contrastLoss": 20}),
        ("Blue Hour Fog", {"hazeColor": "#5E7694",
                           "hazeFarColor": "#7E97B4", "hazeDensity": 65,
                           "brightnessLift": -8, "glowAmount": 35,
                           "temperature": -18}),
        ("Light Leak Haze", {"lightDirection": -70, "lightStrength": 95,
                             "hazeColor": "#F5E3C2", "glowAmount": 90,
                             "sunPoint": [0.12, 0.18], "sunAmount": 120}),
        ("Thick Fog", {"hazeDensity": 92, "fogNear": 5, "fogFar": 70,
                       "noiseAmount": 50, "noiseContrast": 90}),
        ("God Rays Forest", {"raysAmount": 95, "raysDecay": 88,
                             "sunAmount": 80, "hazeDensity": 38,
                             "glowThreshold": 55, "contrastLoss": 12}),
        ("Sunset Atmosphere", {"hazeColor": "#E8A37C",
                               "hazeFarColor": "#F6C79B",
                               "sunColor": "#FFB37A", "sunAmount": 110,
                               "sunPoint": [0.5, 0.62],
                               "temperature": 24, "saturation": 112}),
        ("Gradient Dusk", {"hazeGradientAmount": 75, "hazeDensity": 58,
                           "brightnessLift": -4, "vignetteAmount": 30}),
        ("Studio Diffusion", {"hazeDensity": 18, "glowAmount": 95,
                              "glowRadius": 70, "wideGlowAmount": 55,
                              "contrastLoss": 16, "noiseAmount": 8}),
        ("Mountain Layers", {"falloffMode": 2, "horizonHeight": 30,
                             "hazeDensity": 66, "horizonWeight": 160,
                             "noiseAmount": 42, "raysAmount": 40}),
        ("Night Mist", {"hazeColor": "#33465E", "hazeFarColor": "#4A6076",
                        "hazeDensity": 62, "brightnessLift": -14,
                        "sunColor": "#BFD4FF", "sunAmount": 45,
                        "grainAmount": 22}),
    ),
    passes=[
        (grade_glsl("hz") + """
vec4 aurea_main(vec2 uv) {
    vec4 blurred = fx_straight(fx_blur_src(uv, glowRadius,
                                           hz_taps(glowQuality)));
    vec4 bright = fx_bright(blurred, glowThreshold * 0.01,
                            0.1 + glowSoftness * 0.006);
    return vec4(max(bright.rgb, vec3(0.0)), bright.a);
}
""", 0.25, ()),
        (grade_glsl("hz") + """
vec4 aurea_main(vec2 uv) {
    vec4 blurred = fx_straight(fx_blur_src(uv, wideGlowRadius, 32));
    vec4 bright = fx_bright(blurred, glowThreshold * 0.008, 0.4);
    return vec4(max(bright.rgb, vec3(0.0)), bright.a);
}
""", 0.125, ()),
        (grade_glsl("hz") + """
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    float lum = clamp(fx_luma(orig.rgb), 0.0, 1.0);
    float aspect = aurea.region.z / max(aurea.region.w, 1.0);
    vec2 rp = (uv - center) * vec2(aspect, 1.0);
    float dRadial = clamp(length(rp) / max(radialSize * 0.01, 0.05),
                          0.0, 1.0);
    float horizon = horizonHeight * 0.01;
    float dHorizon = clamp((horizon - uv.y) / max(horizon, 0.05) * 0.5 +
                           0.25, 0.0, 1.0);
    float dLuma = 1.0 - lum;
    int mode = int(floor(falloffMode + 0.5));
    float dist = dLuma;
    if (mode == 1) dist = dRadial;
    else if (mode == 2) dist = dHorizon;
    else if (mode == 3) {
        float wSum = lumaWeight + radialWeight + horizonWeight + 1.0;
        dist = (dLuma * lumaWeight + dRadial * radialWeight +
                dHorizon * horizonWeight) / wSum;
    }
    float fogF = smoothstep(fogNear * 0.01, max(fogFar * 0.01, 0.01), dist);
    fogF = pow(fogF, max(falloffPower, 0.05));
    float t = aurea.time.x * noiseSpeed * 0.01;
    int oct = int(floor(noiseOctaves + 0.5));
    float tex = fx_fbm(uv * noiseScale * 0.12 +
                       vec2(t * 0.6, float(seed)), oct);
    tex = clamp((tex - 0.5) * (0.5 + noiseContrast * 0.01) + 0.5,
                0.0, 1.0);
    fogF *= 1.0 + (tex - 0.5) * noiseAmount * 0.012;
    fogF = clamp(fogF * hazeDensity * 0.01, 0.0, 1.0);
    vec3 rgb = orig.rgb;
    rgb = mix(vec3(lum), rgb, 1.0 - saturationLoss * 0.01 * fogF * 1.6);
    rgb = mix(rgb, vec3(0.35), contrastLoss * 0.01 * fogF * 0.7);
    rgb += vec3(brightnessLift * 0.004) * (0.35 + fogF);
    rgb += vec3(blackLift * 0.002) * pow(1.0 - lum, 2.0);
    vec3 fogCol = mix(hazeColor.rgb, hazeFarColor.rgb,
                      clamp(dist, 0.0, 1.0));
    if (hazeGradientAmount > 0.5) {
        vec3 grad = hazeGradient(clamp(fogF, 0.0, 1.0)).rgb;
        fogCol = mix(fogCol, grad, hazeGradientAmount * 0.01);
    }
    rgb = mix(rgb, fogCol, fogF);
    vec4 glow = textureLod(fxa, uv, 0.0);
    vec4 wide = textureLod(fxb, uv, 0.0);
    vec2 toPx = (uv - center) * vec2(aspect, 1.0);
    float lightGrad = 0.5 + 0.5 * dot(normalize(toPx + vec2(0.0001)),
                                       fx_dir(lightDirection));
    float glowF = glowAmount * 0.01 *
                  mix(1.0, lightGrad * 1.6, lightStrength * 0.01);
    rgb += glow.rgb * glowF * 0.55;
    rgb += wide.rgb * wideGlowAmount * 0.0035;
    rgb += fogCol * fogF * lightGrad * lightStrength * 0.0016;
    vec2 sunVec = (uv - sunPoint) * vec2(aspect, 1.0);
    float sunDist = length(sunVec);
    float sunGlow = exp(-sunDist * sunDist /
                        max(sunSize * 0.004, 0.001));
    rgb += sunColor.rgb * sunGlow * sunAmount * 0.006 *
           (0.35 + 0.65 * fogF + 0.3);
    if (raysAmount > 0.5) {
        int steps = hz_taps(raysQuality) / 2;
        vec2 stepUv = (sunPoint - uv) / float(steps);
        vec3 raySum = vec3(0.0);
        float decay = 1.0;
        vec2 rayUv = uv;
        for (int i = 0; i < 28; ++i) {
            if (i >= steps) break;
            rayUv += stepUv;
            raySum += textureLod(fxa, rayUv, 0.0).rgb * decay;
            decay *= raysDecay * 0.01;
        }
        rgb += raySum / float(steps) * raysAmount * 0.012 *
               sunColor.rgb;
    }
    float vd = length(rp);
    float vig = smoothstep(vignetteSize * 0.007, vignetteSize * 0.016, vd);
    rgb *= 1.0 - vig * vignetteAmount * 0.01;
    vec2 cell = floor(fx_px(uv) / max(grainSize, 0.25)) +
                vec2(floor(aurea.time.y) * 11.0, float(seed));
    rgb += vec3(fx_hash(cell) - 0.5) * grainAmount * 0.0024;
    rgb = hz_grade(rgb);
    return hz_finish(orig, rgb, orig.a);
}
""", None, ("fxa", "fxb")),
    ],
    margin=220,
)

# ==========================================================================
# 7. Halation (FilmConvert)
# ==========================================================================
plugin(
    slug="halation", name="Halation", vendor="FilmConvert",
    vendor_slug="filmconvert", category="FilmConvert Color",
    summary=("Film halation: bright highlights bleed a soft red-orange "
             "halo into surrounding shadows at two radii, with "
             "anamorphic stretch, per-channel weights, threshold modes, "
             "highlight rolloff, core protection, grain and vignette."),
    params=[
        F("intensity", "Intensity (%)", 80, 0, 300),
        F("threshold", "Threshold (%)", 50, 0, 100),
        F("softness", "Threshold Softness (%)", 55, 0, 100),
        E("thresholdMode", "Threshold Mode",
          ["Luma", "Max Channel", "Red Channel", "Saturation"], 0),
        F("radius", "Radius (px)", 42, 0, 140),
        F("wideRadius", "Wide Radius (px)", 110, 0, 260),
        F("wideAmount", "Wide Halo Amount (%)", 45, 0, 200),
        F("innerAmount", "Inner Halo Amount (%)", 100, 0, 200),
        E("haloQuality", "Halo Quality", QUALITY, 1),
        C("tintColor", "Tint Colour", "#FF4A1F"),
        C("secondaryTint", "Secondary Tint", "#FF9A3C"),
        F("tintMix", "Tint Mix (%)", 45, 0, 100),
        F("tintSaturation", "Tint Saturation (%)", 110, 0, 250),
        F("tintHueShift", "Tint Hue Shift (deg)", 0, -180, 180),
        F("falloff", "Falloff", 1.3, 0.2, 4.0),
        F("highlightRolloff", "Highlight Rolloff (%)", 40, 0, 100),
        F("coreProtection", "Core Protection (%)", 55, 0, 100),
        F("shadowBleed", "Shadow Bleed (%)", 60, 0, 100),
        F("midtoneBleed", "Midtone Bleed (%)", 45, 0, 100),
        F("redWeight", "Red Weight (%)", 100, 0, 200),
        F("greenWeight", "Green Weight (%)", 55, 0, 200),
        F("blueWeight", "Blue Weight (%)", 18, 0, 200),
        F("anamorphicAmount", "Anamorphic Stretch (%)", 0, 0, 200),
        A("anamorphicAngle", "Anamorphic Angle", 90),
        F("chromaticFringe", "Chromatic Fringe (px)", 1.5, 0, 24),
        F("highlightDesat", "Highlight Desaturation (%)", 25, 0, 100),
        C("filmBaseTint", "Film Base Tint", "#3A1408"),
        F("filmBaseAmount", "Film Base Amount (%)", 12, 0, 100),
        F("diffusionAmount", "Diffusion (%)", 10, 0, 100),
        F("sharpenAmount", "Sharpen (%)", 8, 0, 200),
        F("grainAmount", "Grain Amount (%)", 14, 0, 100),
        F("grainSize", "Grain Size (px)", 1.5, 0.5, 8),
        F("grainChroma", "Colour Grain (%)", 30, 0, 100),
        F("vignetteAmount", "Vignette Amount (%)", 16, 0, 100),
        F("vignetteSize", "Vignette Size (%)", 82, 10, 180),
        E("haloBlend", "Halo Blend", ["Add", "Screen", "Soft Light",
                                      "Overlay"], 0),
        F("baseExposure", "Base Exposure (EV)", 0, -2, 2),
        F("thresholdGamma", "Threshold Gamma", 1.0, 0.3, 3.0),
        F("wideTintShift", "Wide Halo Hue Shift (deg)", -12, -180, 180),
        F("haloOpacity", "Halo Opacity (%)", 100, 0, 100),
        F("ditherAmount", "Dither (%)", 5, 0, 50),
        I("seed", "Random Seed", 9, 0, 100000),
    ] + grade_params() + output_params(),
    preset_list=presets(
        ("Default", {}),
        ("Subtle Glow", {"intensity": 40, "radius": 26, "threshold": 62,
                         "wideAmount": 25, "grainAmount": 8}),
        ("Strong Halation", {"intensity": 150, "radius": 70,
                             "threshold": 38, "wideAmount": 85,
                             "wideRadius": 160}),
        ("Red Neon", {"tintColor": "#FF1E3C", "secondaryTint": "#FF5A7A",
                      "intensity": 120, "tintSaturation": 150,
                      "thresholdMode": 2}),
        ("Amber Streetlight", {"tintColor": "#FF7A1A",
                               "secondaryTint": "#FFC46B",
                               "radius": 58, "shadowBleed": 85,
                               "wideAmount": 70}),
        ("Wide Soft Bleed", {"radius": 80, "wideRadius": 220,
                             "softness": 85, "intensity": 90,
                             "falloff": 0.8, "wideAmount": 110}),
        ("Tight Hot Core", {"radius": 18, "threshold": 68,
                            "coreProtection": 25, "intensity": 110,
                            "innerAmount": 140, "wideAmount": 15}),
        ("Screen Blend", {"haloBlend": 1, "intensity": 130,
                          "highlightRolloff": 65}),
        ("Anamorphic Streak", {"anamorphicAmount": 130,
                               "anamorphicAngle": 90, "intensity": 105,
                               "tintColor": "#FF6A2A", "radius": 36}),
        ("Cyan Sci-Fi", {"tintColor": "#18C8FF",
                         "secondaryTint": "#7AE7FF",
                         "tintSaturation": 135, "intensity": 115,
                         "filmBaseTint": "#06222E"}),
        ("Vintage Base", {"filmBaseAmount": 42, "grainAmount": 38,
                          "vignetteAmount": 42, "diffusionAmount": 28,
                          "tintColor": "#E83A12"}),
        ("Highlight Only", {"threshold": 74, "softness": 30,
                            "shadowBleed": 90, "midtoneBleed": 15,
                            "coreProtection": 80}),
        ("Saturation Trigger", {"thresholdMode": 3, "threshold": 34,
                                "intensity": 125, "tintSaturation": 160}),
        ("Dream Halation", {"diffusionAmount": 52, "intensity": 95,
                            "wideAmount": 95, "highlightDesat": 55,
                            "contrast": -12, "grainAmount": 20}),
    ),
    passes=[
        (grade_glsl("ha") + """
float ha_trigger(vec3 rgb) {
    int mode = int(floor(thresholdMode + 0.5));
    if (mode == 1) return max(rgb.r, max(rgb.g, rgb.b));
    if (mode == 2) return rgb.r;
    if (mode == 3) {
        vec3 hsv = fx_rgb2hsv(fx_srgb(rgb));
        return hsv.y * hsv.z;
    }
    return fx_luma(rgb);
}
vec4 aurea_main(vec2 uv) {
    vec4 blurred = fx_straight(fx_blur_src(uv, radius,
                                           ha_taps(haloQuality)));
    float trig = ha_trigger(blurred.rgb);
    float k = smoothstep(threshold * 0.01,
                         threshold * 0.01 + 0.05 + softness * 0.007,
                         trig);
    k = pow(clamp(k, 0.0, 1.0), max(thresholdGamma, 0.05));
    return vec4(max(blurred.rgb, vec3(0.0)), k);
}
""", 0.25, ()),
        (grade_glsl("ha") + """
float ha_trigger(vec3 rgb) {
    int mode = int(floor(thresholdMode + 0.5));
    if (mode == 1) return max(rgb.r, max(rgb.g, rgb.b));
    if (mode == 2) return rgb.r;
    if (mode == 3) {
        vec3 hsv = fx_rgb2hsv(fx_srgb(rgb));
        return hsv.y * hsv.z;
    }
    return fx_luma(rgb);
}
vec4 aurea_main(vec2 uv) {
    vec2 dir = fx_dir(anamorphicAngle);
    vec4 acc = vec4(0.0);
    float wSum = 0.0;
    for (int i = -2; i <= 2; ++i) {
        float fi = float(i);
        vec2 off = dir * fx_uv(vec2(fi * wideRadius * 0.22 *
                                    anamorphicAmount * 0.01));
        vec4 blurred = fx_straight(fx_blur_src(uv + off, wideRadius, 20));
        float w = 1.0 - abs(fi) * 0.16;
        acc += blurred * w;
        wSum += w;
    }
    vec4 blurred = acc / max(wSum, 0.001);
    float trig = ha_trigger(blurred.rgb);
    float k = smoothstep(threshold * 0.008,
                         threshold * 0.008 + 0.12 + softness * 0.007,
                         trig);
    k = pow(clamp(k, 0.0, 1.0), max(thresholdGamma, 0.05));
    return vec4(max(blurred.rgb, vec3(0.0)), k);
}
""", 0.125, ()),
        (grade_glsl("ha") + """
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    float aspect = aurea.region.z / max(aurea.region.w, 1.0);
    vec2 radial = (uv - vec2(0.5)) * vec2(aspect, 1.0);
    vec2 fringeOff = radial * fx_uv(vec2(chromaticFringe));
    vec3 base = vec3(fx_straight(fx_src(uv + fringeOff)).r, orig.g,
                     fx_straight(fx_src(uv - fringeOff)).b);
    base = mix(orig.rgb, base, clamp(length(radial) * 1.7, 0.0, 1.0));
    base *= exp2(baseExposure);
    vec4 tight = textureLod(fxa, uv, 0.0);
    vec4 wide = textureLod(fxb, uv, 0.0);
    float lum = fx_luma(base);
    float tightLum = pow(clamp(fx_luma(tight.rgb) * tight.a, 0.0, 1.5),
                         max(falloff, 0.05));
    float wideLum = pow(clamp(fx_luma(wide.rgb) * wide.a, 0.0, 1.5),
                        max(falloff, 0.05));
    float haloLum = tightLum * innerAmount * 0.01 +
                    wideLum * wideAmount * 0.01;
    vec3 tint = mix(tintColor.rgb, secondaryTint.rgb,
                    clamp(haloLum, 0.0, 1.0) * tintMix * 0.01);
    vec3 hsv = fx_rgb2hsv(fx_srgb(tint));
    hsv.x = fract(hsv.x + tintHueShift / 360.0);
    hsv.y = clamp(hsv.y * tintSaturation * 0.01, 0.0, 1.0);
    tint = fx_lin(fx_hsv2rgb(hsv));
    vec3 weights = vec3(redWeight, greenWeight, blueWeight) * 0.01;
    float core = 1.0 - coreProtection * 0.01 *
                 smoothstep(threshold * 0.01, 1.0, lum);
    float shadowW = pow(clamp(1.0 - lum, 0.0, 1.0), 1.5);
    float midW = 1.0 - abs(clamp(lum, 0.0, 1.0) - 0.5) * 2.0;
    float bleed = 0.3 + shadowBleed * 0.01 * shadowW +
                  midtoneBleed * 0.01 * midW;
    vec3 wideHsv = fx_rgb2hsv(fx_srgb(tint));
    wideHsv.x = fract(wideHsv.x + wideTintShift / 360.0);
    vec3 wideTint = fx_lin(fx_hsv2rgb(wideHsv));
    float tightPart = tightLum * innerAmount * 0.01;
    float widePart = wideLum * wideAmount * 0.01;
    vec3 haloCol = (tint * tightPart + wideTint * widePart) /
                   max(tightPart + widePart, 0.0001) *
                   weights * haloLum * intensity * 0.011 *
                   core * bleed * haloOpacity * 0.01;
    float roll = highlightRolloff * 0.01;
    vec3 rgb = mix(base, base / (base + vec3(0.5)) * 1.5,
                   roll * smoothstep(0.4, 1.2, lum));
    float hiDesat = highlightDesat * 0.01 *
                    smoothstep(0.55, 1.05, lum);
    rgb = mix(rgb, vec3(fx_luma(rgb)), hiDesat);
    rgb = mix(rgb, wide.rgb * (0.55 + lum * 0.75),
              diffusionAmount * 0.006);
    rgb += (base - wide.rgb) * sharpenAmount * 0.008;
    rgb = mix(rgb, filmBaseTint.rgb,
              filmBaseAmount * 0.01 * pow(clamp(1.0 - lum, 0.0, 1.0),
                                          2.0));
    int mode = int(floor(haloBlend + 0.5));
    if (mode == 1) rgb = rgb + haloCol - rgb * clamp(haloCol, 0.0, 1.0);
    else if (mode == 2) rgb = fx_blend(rgb, clamp(rgb + haloCol, 0.0, 1.0),
                                       5.0);
    else if (mode == 3) rgb = fx_blend(rgb, clamp(rgb + haloCol, 0.0, 1.0),
                                       4.0);
    else rgb = rgb + haloCol;
    vec2 cell = floor(fx_px(uv) / max(grainSize, 0.25)) +
                vec2(floor(aurea.time.y) * 13.0, float(seed));
    vec3 gCol = vec3(fx_hash(cell + 1.7), fx_hash(cell + 4.3),
                     fx_hash(cell + 8.9)) - 0.5;
    vec3 grain = mix(vec3(fx_hash(cell) - 0.5), gCol,
                     grainChroma * 0.01);
    rgb += grain * grainAmount * 0.003 *
           (1.0 - abs(clamp(lum, 0.0, 1.0) - 0.4) * 0.8);
    float vd = length(radial);
    float vig = smoothstep(vignetteSize * 0.007, vignetteSize * 0.016, vd);
    rgb *= 1.0 - vig * vignetteAmount * 0.01;
    rgb += vec3((fx_hash(fx_px(uv) + float(seed)) - 0.5) *
                ditherAmount * 0.002);
    rgb = ha_grade(rgb);
    return ha_finish(orig, rgb, orig.a);
}
""", None, ("fxa", "fxb")),
    ],
    margin=260,
)


# ---- emitter -------------------------------------------------------------
def check_presets(p):
    by_id = {q["id"]: q for q in p["params"]}
    assert len(by_id) == len(p["params"]), (p["slug"], "duplicate param id")
    assert 40 <= len(p["params"]) <= 65, (p["slug"], len(p["params"]))
    assert len(p["presets"]) >= 12, (p["slug"], len(p["presets"]))
    assert len(p["category"]) <= 32, p["category"]
    for q in p["params"]:
        assert len(q["label"]) <= 48, (p["slug"], q["label"])
    for preset in p["presets"]:
        for key, val in preset["set"].items():
            assert key in by_id, (p["slug"], preset["name"], key)
            q = by_id[key]
            if q["type"] in ("float", "int", "angle"):
                assert q["min"] <= val <= q["max"], (p["slug"], key, val)
            elif q["type"] == "enum":
                assert 0 <= val < len(q["options"]), (p["slug"], key, val)
            elif q["type"] == "color":
                assert re.fullmatch(r"#[0-9A-Fa-f]{6}", val), (key, val)
            elif q["type"] == "point":
                assert isinstance(val, list) and len(val) == 2, (key, val)
            elif q["type"] == "bool":
                assert isinstance(val, bool), (key, val)


def main():
    targets = ["fxa", "fxb", "fxc", "fxd"]
    for p in PLUGINS:
        check_presets(p)
        folder = ROOT / "plugins" / p["slug"]
        folder.mkdir(parents=True, exist_ok=True)
        passes = []
        for idx, (body, scale, inputs) in enumerate(p["passes"]):
            fname = f"pass{idx + 1}.frag"
            header = (f"// {p['name']} - {fname}\n"
                      f"// Generated by tools/batches/blace_filmconvert.py; "
                      f"edit that generator, not this file.\n")
            (folder / fname).write_text(
                header + SHARED + "\n" + body.strip() + "\n",
                encoding="utf-8")
            entry = {"shader": fname}
            if inputs:
                entry["inputs"] = {name: name for name in inputs}
            if idx < len(p["passes"]) - 1:
                entry["target"] = targets[idx]
                if scale:
                    entry["scale"] = scale
            passes.append(entry)
        manifest = {
            "aureaPlugin": 3.1,
            "id": f"community.{p['vendor_slug']}.{p['slug']}",
            "version": "1.0.0",
            "author": "aurea-plugins (independent implementation)",
            "name": {"en": p["name"], "pt-BR": p["name"]},
            "description": desc(p["summary"], p["vendor"], p["name"]),
            "category": p["category"],
            "kind": "shader",
            "params": p["params"],
            "presets": p["presets"],
            "passes": passes,
            "margin": p["margin"],
        }
        # App rejects empty preset sets: list all defaults explicitly.
        for _pr in manifest.get("presets", []):
            if not _pr.get("set"):
                _pr["set"] = {_p["id"]: _p["default"] for _p in manifest["params"]
                              if _p["type"] not in ("curve", "gradient", "layerImage", "layer")
                              and "default" in _p}
        (folder / "plugin.json").write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8")
        print(f"{p['slug']}: {len(p['params'])} params, "
              f"{len(p['presets'])} presets, {len(passes)} pass(es)")


if __name__ == "__main__":
    main()
