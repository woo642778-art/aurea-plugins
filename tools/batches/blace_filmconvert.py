#!/usr/bin/env python3
"""Generator: Blace Plugins + FilmConvert batches (7 effects), v1.1.0 rebuild.

Research-first rewrite (docs/research/blace_filmconvert.md): core algorithms
modelled on the originals' documented controls/order/default look, own maths,
no original code/presets/LUTs/assets. Usability: original controls first in
original order, promo-like defaults, sensible ranges, generic finishing last.
V3 pass (blace_baskl_v3_common.py): complete original control sets
first, then visible_if extension sections, 90-160 functional params
total and 14 one-tap presets per effect. Emits
plugins/<slug>/{plugin.json,passN.frag} with tools/shared.glsl prepended.
    python3 tools/batches/blace_filmconvert.py
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from blace_baskl_v3_common import apply_v3  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
SHARED = (ROOT / "tools" / "shared.glsl").read_text(encoding="utf-8")

BLEND = ["Normal", "Add", "Multiply", "Screen", "Overlay", "Soft Light",
         "Hard Light", "Darken", "Lighten", "Difference", "Exclusion",
         "Subtract"]
QUALITY = ["Performance", "Balanced", "Quality", "Ultra"]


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
            "default": default, "min": -180, "max": 180}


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


def grade_params():
    """Generic finishing grade, always LAST before output."""
    return [
        F("brightness", "Brightness (%)", 0, -50, 50),
        F("contrast", "Contrast (%)", 0, -50, 100),
        F("saturation", "Saturation (%)", 100, 0, 200),
        F("hueShift", "Hue Shift (deg)", 0, -180, 180),
        F("gamma", "Gamma", 1.0, 0.5, 2.0),
        F("temperature", "Temperature (%)", 0, -50, 50),
        F("tintShift", "Tint (%)", 0, -50, 50),
    ]


def output_params():
    return [
        E("blendMode", "Blend Mode", BLEND, 0),
        F("amount", "Amount (%)", 100, 0, 100),
        F("blendOriginal", "Blend With Original (%)", 0, 0, 100),
    ]


# ---- shared GLSL snippets (bf_ prefix; shared.glsl fx_ helpers exist) ----
FINISH = """
vec4 bf_finish(vec4 orig, vec3 rgb, float alpha) {
    vec3 blended = fx_blend(orig.rgb, rgb, blendMode);
    vec3 mixed = mix(orig.rgb, blended, amount * 0.01);
    mixed = mix(mixed, orig.rgb, blendOriginal * 0.01);
    float outA = mix(orig.a, alpha, amount * 0.01);
    outA = mix(outA, orig.a, blendOriginal * 0.01);
    return fx_out(vec4(mixed, outA));
}
int bf_taps(float q) {
    int qi = int(floor(q + 0.5));
    if (qi == 0) return 12;
    if (qi == 1) return 24;
    if (qi == 3) return 56;
    return 40;
}
vec3 bf_sat(vec3 rgb, float amt) {
    return mix(vec3(fx_luma(rgb)), rgb, amt);
}
vec3 bf_wb(vec3 rgb, float tempAmt, float tintAmt) {
    return rgb * vec3(1.0 + tempAmt * 0.004, 1.0 + tintAmt * 0.0025,
                      1.0 - tempAmt * 0.004);
}
float bf_hash21(vec2 p) { return fx_hash(p); }
vec3 bf_grain(vec2 px, float seedVal, float frame) {
    vec2 g = px + vec2(seedVal * 17.31, seedVal * 9.17) +
             vec2(frame * 61.7, frame * 37.3);
    return vec3(fx_hash(g), fx_hash(g + vec2(19.19, 7.73)),
                fx_hash(g + vec2(3.41, 27.97))) - 0.5;
}
"""

GRADE = """
vec3 bf_grade(vec3 rgb) {
    rgb = bf_wb(rgb, temperature, tintShift);
    rgb = bf_sat(rgb, saturation * 0.01);
    if (abs(hueShift) > 0.01) {
        vec3 hsv = fx_rgb2hsv(fx_srgb(max(rgb, vec3(0.0))));
        hsv.x = fract(hsv.x + hueShift / 360.0);
        rgb = fx_lin(fx_hsv2rgb(hsv));
    }
    rgb = (rgb - 0.18) * (1.0 + contrast * 0.01) + 0.18 +
          brightness * 0.004;
    rgb = pow(max(rgb, vec3(0.0)), vec3(1.0 / max(gamma, 0.05)));
    return rgb;
}
"""

PLUGINS = []


def plugin(slug, name, vendor, vendor_slug, category, summary, params,
           preset_list, passes, margin):
    PLUGINS.append(dict(slug=slug, name=name, vendor=vendor,
                        vendor_slug=vendor_slug, category=category,
                        summary=summary, params=params,
                        presets=preset_list, passes=passes, margin=margin))

# ==========================================================================
# 1. Depth Scanner (Blace Plugins)
# Original order: Model, Base Resolution, Temporal stabilize, Edges
# Enhancement, Subpixel smoothing, Mapping Mode (+guide points), Mode,
# Colormap, Minimum/Maximum/Soft Border. Default: grayscale Depth Map.
# Cue fusion + colour-guided joint-bilateral depth smoothing (own maths).
# Pass1 (0.25): blurred source for detail/aerial cues.
# Pass2 (0.5):  cue fusion + edge-aware smoothing + mapping -> depth field.
# Pass3:        Depth Map / Colormap / Slicing / overlay / fog / DOF.
# ==========================================================================
plugin(
    slug="depth-scanner", name="Depth Scanner", vendor="Blace Plugins",
    vendor_slug="blace-plugins", category="Blace Stylize",
    summary=("Estimates a depth map from monocular cues (horizon, texture, "
             "aerial perspective, defocus) with edge-aware smoothing, "
             "Raw/Normalize/Guided mapping, colormaps and depth slicing. "
             "Shader approximation only - no AI model runs in AUREA."),
    params=[
        E("model", "Model", ["Balanced", "Indoor", "Landscape",
                             "Portrait", "Metric"], 0),
        E("baseResolution", "Base Resolution",
          ["Small (384px)", "Medium (512px)", "Large (768px)",
           "Full"], 1),
        B("temporalStabilize", "Temporal Stabilize", False),
        F("edgesEnhancement", "Edges Enhancement (%)", 50, 0, 100),
        F("subpixelSmoothing", "Subpixel Smoothing (%)", 35, 0, 100),
        E("mappingMode", "Mapping Mode", ["Raw", "Normalize", "Guided"], 1),
        Pt("nearGuidePoint", "Near Guide Point", [0.5, 0.75]),
        Pt("farGuidePoint", "Far Guide Point", [0.5, 0.25]),
        F("nearDepth", "Near Depth (%)", 100, 0, 100),
        F("farDepth", "Far Depth (%)", 0, 0, 100),
        F("depthMultiplier", "Depth Multiplier (x)", 1.0, 0.25, 3.0),
        B("invertDepth", "Invert Depth", False),
        E("mode", "Mode", ["Depth Map", "Slicing", "Depth + Image",
                           "Aerial Fog", "Depth of Field"], 0),
        E("colormap", "Colormap",
          ["None", "Turbo", "Viridis", "Magma", "Inferno", "Plasma",
           "Jet", "Ocean", "Hot", "Bone", "Rainbow", "Cividis",
           "Twilight", "Custom"], 0),
        F("sliceMinimum", "Minimum (%)", 55, 0, 100),
        F("sliceMaximum", "Maximum (%)", 100, 0, 100),
        F("softBorder", "Soft Border (%)", 8, 0, 50),
        E("sliceBackground", "Slicing Background",
          ["Transparent", "Dimmed", "Blurred", "Gray"], 0),
        # cue tuning (the approximation's exposed priors)
        F("horizonHeight", "Horizon Height (%)", 38, 0, 90),
        F("horizonWeight", "Horizon Cue (%)", 65, 0, 100),
        F("textureWeight", "Texture Cue (%)", 55, 0, 100),
        F("aerialWeight", "Aerial Cue (%)", 40, 0, 100),
        F("defocusWeight", "Defocus Cue (%)", 30, 0, 100),
        F("lumaWeight", "Luma Cue (%)", 25, 0, 100),
        F("chromaWeight", "Chroma Cue (%)", 20, 0, 100),
        F("centreWeight", "Centre Cue (%)", 30, 0, 100),
        Pt("centrePoint", "Centre Point", [0.5, 0.55]),
        F("depthContrast", "Depth Contrast (%)", 28, -50, 100),
        F("depthGamma", "Depth Gamma", 1.0, 0.5, 2.0),
        Curve("depthCurve", "Depth Curve"),
        F("curveAmount", "Curve Amount (%)", 0, 0, 100),
        Gradient("customGradient", "Custom Colormap"),
        F("paletteBanding", "Colormap Bands (count)", 0, 0, 24),
        # fog / DOF application modes
        F("fogAmount", "Fog Amount (%)", 65, 0, 100),
        C("fogColor", "Fog Colour", "#C7D3E0"),
        F("focusDistance", "Focus Distance (%)", 70, 0, 100),
        F("focusRange", "Focus Range (%)", 22, 2, 80),
        F("blurAmount", "Blur Amount (px)", 26, 0, 80),
        F("bokehBoost", "Bokeh Boost (%)", 30, 0, 100),
        F("edgeOverlay", "Edge Overlay (%)", 0, 0, 100),
        C("edgeColor", "Edge Colour", "#FFFFFF"),
        F("ditherAmount", "Dither (%)", 3, 0, 25),
        I("seed", "Random Seed", 7, 0, 999),
    ] + grade_params() + output_params(),
    preset_list=presets(
        ("Default", {}),
        ("Depth Map Clean", {"mappingMode": 1, "edgesEnhancement": 68,
         "subpixelSmoothing": 55, "depthContrast": 42, "horizonWeight": 45,
         "textureWeight": 70, "aerialWeight": 55, "centreWeight": 45,
         "ditherAmount": 6}),
        ("Turbo Colormap", {"colormap": 1, "depthContrast": 45,
         "depthGamma": 0.85, "edgesEnhancement": 65, "textureWeight": 75,
         "horizonWeight": 80, "paletteBanding": 0, "saturation": 115,
         "contrast": 12}),
        ("Viridis Relief", {"colormap": 2, "edgesEnhancement": 78,
         "textureWeight": 85, "subpixelSmoothing": 20, "depthContrast": 50,
         "lumaWeight": 45, "chromaWeight": 40, "edgeOverlay": 25, "gamma":
         1.1}),
        ("Magma Scan", {"colormap": 3, "edgeOverlay": 55, "depthGamma":
         0.75, "depthContrast": 55, "horizonWeight": 85, "aerialWeight": 70,
         "centreWeight": 12, "paletteBanding": 18, "contrast": 18}),
        ("Jet Thermal", {"colormap": 6, "lumaWeight": 75, "aerialWeight":
         12, "horizonWeight": 25, "textureWeight": 35, "depthContrast": 48,
         "chromaWeight": 45, "saturation": 120, "brightness": 5}),
        ("Slice Foreground", {"mode": 1, "sliceMinimum": 62, "sliceMaximum":
         100, "softBorder": 5, "sliceBackground": 0, "edgesEnhancement": 70,
         "centreWeight": 60, "depthContrast": 40, "subpixelSmoothing": 45}),
        ("Slice Midground", {"mode": 1, "sliceMinimum": 32, "sliceMaximum":
         70, "softBorder": 12, "sliceBackground": 1, "horizonWeight": 80,
         "aerialWeight": 60, "depthContrast": 38, "textureWeight": 70}),
        ("Slice Background", {"mode": 1, "sliceMinimum": 0, "sliceMaximum":
         40, "sliceBackground": 2, "softBorder": 14, "model": 2,
         "horizonWeight": 90, "aerialWeight": 80, "blurAmount": 45}),
        ("Guided Portrait", {"model": 3, "mappingMode": 2, "centreWeight":
         85, "horizonWeight": 12, "defocusWeight": 60, "edgesEnhancement":
         72, "subpixelSmoothing": 50, "depthContrast": 35, "textureWeight":
         35}),
        ("Landscape Depth", {"model": 2, "horizonWeight": 95,
         "aerialWeight": 85, "centreWeight": 8, "horizonHeight": 30,
         "depthGamma": 0.8, "depthContrast": 45, "textureWeight": 75,
         "colormap": 7}),
        ("Morning Fog", {"mode": 3, "fogAmount": 85, "fogColor": "#DCE6EF",
         "model": 2, "horizonWeight": 90, "aerialWeight": 85,
         "depthContrast": 20, "saturation": 82, "brightness": 8}),
        ("Portrait DOF", {"mode": 4, "model": 3, "focusDistance": 74,
         "focusRange": 16, "blurAmount": 48, "bokehBoost": 70,
         "centreWeight": 80, "horizonWeight": 15, "edgesEnhancement": 70}),
        ("Miniature Tilt", {"mode": 4, "model": 2, "focusDistance": 50,
         "focusRange": 10, "blurAmount": 60, "saturation": 140,
         "horizonWeight": 90, "depthContrast": 42, "bokehBoost": 55}),
    ),    passes=[
        (FINISH + """
vec4 aurea_main(vec2 uv) {
    float r = blurAmount * (0.6 + baseResolution * 0.25);
    return fx_blur_src(uv, max(r, 6.0), 32);
}
""", 0.25, ()),
        (FINISH + """
float ds_cue(vec2 uv, vec4 sharp, vec4 blurred) {
    float lum = clamp(fx_luma(sharp.rgb), 0.0, 1.0);
    float blum = clamp(fx_luma(blurred.rgb), 0.0, 1.0);
    float detail = clamp(abs(lum - blum) * 7.0, 0.0, 1.0);
    float satS = clamp(length(sharp.rgb - vec3(lum)) * 2.6, 0.0, 1.0);
    float satB = clamp(length(blurred.rgb - vec3(blum)) * 2.6, 0.0, 1.0);
    float blueVeil = clamp((blurred.b - blurred.r) * 2.2 + 0.5, 0.0, 1.0);
    float horizon = horizonHeight * 0.01;
    float ground = clamp((uv.y - horizon) / max(1.0 - horizon, 0.08),
                         0.0, 1.0);
    float sky = clamp((horizon - uv.y) / max(horizon, 0.08), 0.0, 1.0);
    float heightCue = mix(ground, 0.04 + 0.10 * (1.0 - sky),
                          step(uv.y, horizon));
    float aspect = aurea.region.z / max(aurea.region.w, 1.0);
    vec2 rp = (uv - centrePoint) * vec2(aspect, 1.0);
    float centreCue = 1.0 - clamp(length(rp) * 1.35, 0.0, 1.0);
    centreCue *= centreCue;
    float aerialCue = clamp(1.0 - satB * 0.85 - detail * 0.55 +
                            (blueVeil - 0.5) * 0.45, 0.0, 1.0);
    float wH = horizonWeight; float wT = textureWeight;
    float wA = aerialWeight; float wD = defocusWeight;
    float wL = lumaWeight; float wC = chromaWeight;
    float wCe = centreWeight;
    int m = int(floor(model + 0.5));
    if (m == 1) { wH *= 0.35; wCe *= 1.5; wT *= 1.3; }
    else if (m == 2) { wH *= 1.7; wA *= 1.6; wCe *= 0.4; }
    else if (m == 3) { wCe *= 2.0; wH *= 0.3; wD *= 1.5; }
    else if (m == 4) { wH *= 1.3; wT *= 1.2; wL *= 0.4; }
    float wSum = wH + wT + wA + wD + wL + wC + wCe + 1.0;
    float depth = (heightCue * wH + detail * wT + (1.0 - aerialCue) * wA +
             clamp(1.0 - detail * 1.6, 0.0, 1.0) * wD * 0.35 +
             detail * wD * 0.65 + lum * wL + satS * wC +
             centreCue * wCe) / wSum;
    depth = mix(depth, blum * 0.55 + heightCue * 0.45,
                clamp(baseResolution * 0.06, 0.0, 0.2));
    return clamp(depth * sharp.a + heightCue * (1.0 - sharp.a),
                 0.0, 1.0);
}
vec4 aurea_main(vec2 uv) {
    vec4 sharp = fx_straight(fx_src(uv));
    vec4 blurred = fx_straight(textureLod(fxa, uv, 0.0));
    float raw = ds_cue(uv, sharp, blurred);
    // Colour-guided joint bilateral smoothing: depth edges snap to
    // image edges instead of bleeding across objects.
    float radius = (2.0 + subpixelSmoothing * 0.10) *
                   (1.25 - baseResolution * 0.18);
    float sigmaC = 0.10 + edgesEnhancement * 0.0016;
    float sum = raw * 2.0; float wsum = 2.0;
    vec3 guide0 = fx_srgb(sharp.rgb);
    for (int i = 0; i < 20; ++i) {
        float t = (float(i) + 0.5) / 20.0;
        float ang = float(i) * 2.39996323;
        vec2 off = vec2(cos(ang), sin(ang)) * radius * sqrt(t);
        vec2 suv = uv + fx_uv(off);
        vec4 sSharp = fx_straight(fx_src(suv));
        vec4 sBlur = fx_straight(textureLod(fxa, suv, 0.0));
        float sDepth = ds_cue(suv, sSharp, sBlur);
        float dc = length(fx_srgb(sSharp.rgb) - guide0);
        float w = exp(-2.4 * t) * exp(-dc * dc /
                                      max(sigmaC * sigmaC, 1e-4));
        sum += sDepth * w; wsum += w;
    }
    float depth = sum / max(wsum, 1e-5);
    depth = mix(raw, depth, 0.35 + subpixelSmoothing * 0.006);
    // Edges Enhancement: guided unsharp along image structure.
    float detail = clamp(abs(fx_luma(sharp.rgb) -
                             fx_luma(blurred.rgb)) * 7.0, 0.0, 1.0);
    depth += (raw - depth) * edgesEnhancement * 0.012 *
             (0.4 + detail);
    depth = clamp(depth, 0.0, 1.0);
    int mapMode = int(floor(mappingMode + 0.5));
    if (mapMode == 1) {
        float lo = 1.0; float hi = 0.0;
        for (int gy = 0; gy < 5; ++gy) {
            for (int gx = 0; gx < 5; ++gx) {
                vec2 guv = (vec2(float(gx), float(gy)) + 0.5) / 5.0;
                vec4 gS = fx_straight(fx_src(guv));
                vec4 gB = fx_straight(textureLod(fxa, guv, 0.0));
                float gd = ds_cue(guv, gS, gB);
                lo = min(lo, gd); hi = max(hi, gd);
            }
        }
        float span = max(hi - lo, 0.05);
        depth = clamp((depth - lo - span * 0.10) / (span * 0.80),
                      0.0, 1.0);
    } else if (mapMode == 2) {
        vec4 nS = fx_straight(fx_src(nearGuidePoint));
        vec4 nB = fx_straight(textureLod(fxa, nearGuidePoint, 0.0));
        vec4 fS = fx_straight(fx_src(farGuidePoint));
        vec4 fB = fx_straight(textureLod(fxa, farGuidePoint, 0.0));
        float nd = ds_cue(nearGuidePoint, nS, nB);
        float fd = ds_cue(farGuidePoint, fS, fB);
        float t = (depth - fd) / max(nd - fd, 0.03);
        if (nd < fd) t = (depth - fd) / min(nd - fd, -0.03);
        depth = clamp(mix(farDepth * 0.01, nearDepth * 0.01, t),
                      0.0, 1.0);
    } else {
        depth = clamp(depth * depthMultiplier, 0.0, 1.0);
    }
    if (temporalStabilize > 0.5)
        depth = floor(depth * 48.0 + 0.5) / 48.0;
    depth = pow(clamp(depth, 0.0, 1.0), max(depthGamma, 0.05));
    depth = mix(depth, clamp(depthCurve(depth), 0.0, 1.0),
                curveAmount * 0.01);
    depth = clamp((depth - 0.5) * (1.0 + depthContrast * 0.01) + 0.5,
                  0.0, 1.0);
    if (invertDepth > 0.5) depth = 1.0 - depth;
    float edge = clamp(abs(raw - depth) * 4.0 + detail * 0.35, 0.0, 1.0);
    return vec4(depth, edge, detail, sharp.a);
}
""", 0.5, ("fxa",)),
        (FINISH + GRADE + """
vec3 ds_map(float t) {
    if (paletteBanding > 0.5) {
        float bands = floor(paletteBanding + 0.5);
        t = floor(clamp(t, 0.0, 1.0) * bands) / max(bands - 1.0, 1.0);
    }
    int p = int(floor(colormap + 0.5));
    if (p == 13) return customGradient(clamp(t, 0.0, 1.0)).rgb;
    vec3 c0; vec3 c1; vec3 c2; vec3 c3;
    if (p == 1) { c0=vec3(0.19,0.07,0.23); c1=vec3(0.13,0.55,0.85);
                  c2=vec3(0.35,0.85,0.30); c3=vec3(0.85,0.15,0.10); }
    else if (p == 2) { c0=vec3(0.27,0.00,0.33); c1=vec3(0.13,0.45,0.55);
                  c2=vec3(0.20,0.75,0.35); c3=vec3(0.99,0.91,0.14); }
    else if (p == 3) { c0=vec3(0.00,0.00,0.02); c1=vec3(0.35,0.07,0.42);
                  c2=vec3(0.85,0.30,0.25); c3=vec3(0.99,0.95,0.75); }
    else if (p == 4) { c0=vec3(0.00,0.00,0.02); c1=vec3(0.42,0.05,0.45);
                  c2=vec3(0.92,0.42,0.08); c3=vec3(0.99,0.98,0.80); }
    else if (p == 5) { c0=vec3(0.05,0.03,0.53); c1=vec3(0.55,0.05,0.65);
                  c2=vec3(0.95,0.45,0.15); c3=vec3(0.94,0.97,0.13); }
    else if (p == 6) { c0=vec3(0.00,0.00,0.55); c1=vec3(0.00,0.75,0.95);
                  c2=vec3(0.95,0.90,0.10); c3=vec3(0.65,0.00,0.00); }
    else if (p == 7) { c0=vec3(0.01,0.05,0.22); c1=vec3(0.02,0.35,0.60);
                  c2=vec3(0.10,0.70,0.75); c3=vec3(0.88,0.98,0.95); }
    else if (p == 8) { c0=vec3(0.05,0.00,0.00); c1=vec3(0.75,0.08,0.00);
                  c2=vec3(0.98,0.65,0.05); c3=vec3(1.00,1.00,0.95); }
    else if (p == 9) { c0=vec3(0.05,0.05,0.08); c1=vec3(0.32,0.36,0.42);
                  c2=vec3(0.68,0.72,0.75); c3=vec3(0.98,0.98,0.96); }
    else if (p == 10) { c0=vec3(0.55,0.00,0.85); c1=vec3(0.05,0.45,0.95);
                  c2=vec3(0.15,0.85,0.35); c3=vec3(0.98,0.25,0.10); }
    else if (p == 11) { c0=vec3(0.00,0.13,0.30); c1=vec3(0.35,0.35,0.45);
                  c2=vec3(0.65,0.62,0.45); c3=vec3(0.99,0.92,0.30); }
    else if (p == 12) { c0=vec3(0.10,0.08,0.25); c1=vec3(0.55,0.30,0.45);
                  c2=vec3(0.90,0.75,0.65); c3=vec3(0.15,0.10,0.30); }
    else { c0=vec3(0.0); c1=vec3(0.33); c2=vec3(0.66); c3=vec3(1.0); }
    vec3 col = mix(c0, c1, smoothstep(0.0, 0.38, t));
    col = mix(col, c2, smoothstep(0.33, 0.72, t));
    col = mix(col, c3, smoothstep(0.68, 1.0, t));
    return fx_lin(col);
}
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    vec4 blurred = fx_straight(textureLod(fxa, uv, 0.0));
    vec4 field = textureLod(fxb, uv, 0.0);
    float depth = clamp(field.r, 0.0, 1.0);
    int md = int(floor(mode + 0.5));
    vec3 rgb; float alpha = orig.a;
    if (md == 1) {
        float lo = sliceMinimum * 0.01; float hi = sliceMaximum * 0.01;
        float soft = max(softBorder * 0.01, 0.001);
        float keep = smoothstep(lo - soft, lo + soft, depth) *
                     (1.0 - smoothstep(hi - soft, hi + soft, depth));
        int bg = int(floor(sliceBackground + 0.5));
        if (bg == 0) { rgb = orig.rgb; alpha = orig.a * keep; }
        else if (bg == 1) {
            rgb = mix(orig.rgb * 0.22, orig.rgb, keep);
        } else if (bg == 2) {
            rgb = mix(blurred.rgb * 0.75, orig.rgb, keep);
            alpha = mix(blurred.a, orig.a, keep);
        } else {
            rgb = mix(vec3(0.18), orig.rgb, keep);
        }
    } else if (md == 2) {
        rgb = mix(orig.rgb, ds_map(depth), 0.55);
    } else if (md == 3) {
        float fogF = pow(1.0 - depth, 1.6) * fogAmount * 0.01;
        rgb = mix(orig.rgb, fogColor.rgb, clamp(fogF, 0.0, 0.95));
        rgb += blurred.rgb * 0.05 * fogF;
    } else if (md == 4) {
        float dd = depth - focusDistance * 0.01;
        float coc = clamp(abs(dd) / max(focusRange * 0.01, 0.01),
                          0.0, 1.0);
        coc = coc * coc * (3.0 - 2.0 * coc);
        rgb = mix(orig.rgb, blurred.rgb, coc);
        alpha = mix(orig.a, blurred.a, coc);
        rgb += fx_bright(blurred, 0.5, 0.4).rgb *
               bokehBoost * 0.005 * coc;
    } else {
        rgb = ds_map(depth);
    }
    rgb = mix(rgb, edgeColor.rgb,
              clamp(field.g * edgeOverlay * 0.01, 0.0, 0.9));
    float dith = (fx_hash(fx_px(uv) + float(seed)) - 0.5) *
                 ditherAmount * 0.002;
    return bf_finish(orig, bf_grade(rgb + vec3(dith)), alpha);
}
""", None, ("fxa", "fxb")),
    ],
    margin=96,
)

# ==========================================================================
# 2. I Ate Mushrooms (Blace Plugins)
# Original order: Mode, Ingredients (class + influence), Noise (loopable
# 360deg offset + seed), Resolution, Variety, Content/Noise Multiplicator
# + Addition, Scaling, Interpolation, Superresolution, Automatic keying.
# Procedural latent-field generator: ingredient fields blend in field space
# (morphing, not crossfade), colourised after. Honest AI approximation.
# ==========================================================================
INGREDIENTS = ["Animal", "Bird", "Landscape", "Food", "Object",
               "Abstract", "Underwater", "Botanical"]
plugin(
    slug="i-ate-mushrooms", name="I Ate Mushrooms", vendor="Blace Plugins",
    vendor_slug="blace-plugins", category="Blace Stylize",
    summary=("Generates bizarre, hypnotic, loopable morphing imagery from "
             "mixed ingredient classes and loopable noise, with Variety, "
             "Content/Noise sliders, resolution and interpolation modes. "
             "Shader approximation only - no AI model runs in AUREA."),
    params=[
        E("mode", "Mode", ["Generated", "Neural Transition",
                           "Frame Interpolation", "Text-to-Image"], 0),
        E("class1", "Ingredients > Class 1", INGREDIENTS, 0),
        F("influence1", "Class 1 Influence (%)", 85, 0, 100),
        E("class2", "Ingredients > Class 2", INGREDIENTS, 5),
        F("influence2", "Class 2 Influence (%)", 55, 0, 100),
        E("class3", "Ingredients > Class 3", INGREDIENTS, 2),
        F("influence3", "Class 3 Influence (%)", 25, 0, 100),
        E("class4", "Ingredients > Class 4", INGREDIENTS, 7),
        F("influence4", "Class 4 Influence (%)", 0, 0, 100),
        E("noiseType", "Noise", ["Generated", "Custom Layer"], 0),
        Layer("customNoise", "Custom Noise Layer"),
        A("noiseOffset", "Noise Offset (deg, loops)", 0),
        F("animationSpeed", "Animation Speed (loops/s)", 0.25, 0, 2.0),
        I("seed", "Seed", 11, 0, 999),
        F("noiseStrength", "Noise Strength (%)", 70, 0, 100),
        E("genResolution", "Resolution", ["Low", "Medium", "High", "Full"], 2),
        F("variety", "Variety (%)", 70, 0, 100),
        F("contentMultiplicator", "Content Multiplicator (x)", 1.0, 0.2, 2.5),
        F("contentAddition", "Content Addition", 0.0, -1.0, 1.0),
        F("noiseMultiplicator", "Noise Multiplicator (x)", 1.0, 0.2, 2.5),
        F("noiseAddition", "Noise Addition", 0.0, -1.0, 1.0),
        F("scaling", "Scaling (%)", 100, 40, 220),
        Pt("offsetPoint", "Offset", [0.5, 0.5]),
        E("interpolation", "Interpolation",
          ["Nearest", "Bilinear", "Bicubic"], 1),
        B("superresolution", "Use Superresolution", True),
        F("detailAmount", "Detail Amount (%)", 45, 0, 100),
        B("automaticKeying", "Automatic Keying", False),
        F("keyThreshold", "Key Threshold (%)", 35, 0, 90),
        F("keySoftness", "Key Softness (%)", 25, 1, 80),
        F("sourceAmount", "Source Footage (%)", 8, 0, 100),
        F("sourceWarp", "Source Warp (%)", 65, 0, 100),
        Gradient("paletteGradient", "Palette"),
        F("paletteAmount", "Palette Amount (%)", 45, 0, 100),
        F("colourCycle", "Colour Cycle (deg)", 0, -180, 180),
        F("bands", "Colour Bands (count)", 0, 0, 16),
        F("warpAmount", "Latent Warp (%)", 75, 0, 100),
        F("warpScale", "Latent Warp Scale (x)", 2.2, 0.5, 6.0),
        F("glowAmount", "Glow (%)", 32, 0, 100),
        F("glowThreshold", "Glow Threshold (%)", 55, 0, 95),
        F("grainAmount", "Grain (%)", 12, 0, 60),
        F("grainSize", "Grain Size (px)", 1.6, 0.5, 5.0),
        F("vignetteAmount", "Vignette (%)", 18, 0, 80),
    ] + grade_params() + output_params(),
    preset_list=presets(
        ("Default", {}),
        ("Animal Dream", {"class1": 0, "influence1": 95, "class2": 7,
         "influence2": 40, "class3": 5, "influence3": 45, "variety": 50,
         "warpAmount": 60, "colourCycle": 25, "glowAmount": 40}),
        ("Bird Fusion", {"class1": 1, "influence1": 92, "class2": 6,
         "influence2": 60, "class3": 7, "influence3": 40, "colourCycle": 55,
         "animationSpeed": 0.4, "paletteAmount": 60, "saturation": 125}),
        ("Landscape Trip", {"class1": 2, "influence1": 95, "class2": 5,
         "influence2": 35, "class3": 7, "influence3": 50, "animationSpeed":
         0.1, "scaling": 75, "warpScale": 1.4, "vignetteAmount": 35}),
        ("Food Hallucination", {"class1": 3, "influence1": 92, "class2": 0,
         "influence2": 65, "class3": 5, "influence3": 45, "variety": 90,
         "contentMultiplicator": 1.5, "glowAmount": 50, "saturation": 135}),
        ("Abstract Corners", {"class1": 5, "influence1": 98, "class2": 4,
         "influence2": 70, "class3": 1, "influence3": 40,
         "contentMultiplicator": 1.8, "noiseMultiplicator": 1.7, "bands": 8,
         "warpAmount": 95}),
        ("Underwater Botanical", {"class1": 6, "influence1": 90, "class2":
         7, "influence2": 75, "class3": 2, "influence3": 35, "colourCycle":
         -60, "animationSpeed": 0.15, "glowAmount": 55, "paletteAmount":
         65}),
        ("Neural Transition", {"mode": 1, "sourceAmount": 70, "sourceWarp":
         85, "paletteAmount": 70, "variety": 55, "noiseStrength": 50,
         "warpAmount": 60, "glowAmount": 45, "saturation": 120}),
        ("Frame Melt", {"mode": 2, "sourceAmount": 88, "sourceWarp": 98,
         "animationSpeed": 0.65, "variety": 85, "noiseStrength": 85,
         "warpAmount": 95, "bands": 6, "glowAmount": 50}),
        ("Text Prompt Look", {"mode": 3, "class1": 0, "influence1": 100,
         "influence2": 8, "influence3": 0, "automaticKeying": True,
         "keyThreshold": 28, "variety": 45, "sourceAmount": 0,
         "detailAmount": 70}),
        ("Blocky Low Res", {"genResolution": 0, "interpolation": 0,
         "superresolution": False, "scaling": 150, "variety": 85,
         "noiseStrength": 85, "bands": 10, "grainAmount": 30, "contrast":
         20}),
        ("Smooth Superres", {"genResolution": 3, "interpolation": 2,
         "detailAmount": 88, "glowAmount": 50, "variety": 45,
         "noiseStrength": 45, "warpAmount": 50, "paletteAmount": 60,
         "saturation": 118}),
        ("Microdose", {"variety": 22, "noiseStrength": 22, "sourceAmount":
         55, "sourceWarp": 30, "glowAmount": 12, "animationSpeed": 0.08,
         "warpAmount": 35, "paletteAmount": 25, "grainAmount": 5}),
        ("Overdose", {"variety": 100, "noiseStrength": 100,
         "contentMultiplicator": 2.2, "noiseMultiplicator": 2.2, "bands":
         12, "animationSpeed": 0.9, "glowAmount": 65, "warpAmount": 100,
         "saturation": 145}),
    ),    passes=[
        (FINISH + """
float mu_field(vec2 p, float cls, vec2 phase) {
    int c = int(floor(cls + 0.5));
    vec2 q = p + phase;
    if (c == 0) {  // Animal: cellular spots in fur-like fbm
        vec2 id; float edge;
        float v = fx_voronoi(q * 2.6, id, edge);
        float spot = smoothstep(0.85, 0.15, v);
        return clamp(spot * 0.75 + fx_fbm(q * 3.0, 4) * 0.55, 0.0, 1.0);
    }
    if (c == 1) {  // Bird: ridged feather barbs
        float w = fx_fbm(q * 2.0, 4);
        float barb = abs(sin((q.x * 3.0 + q.y * 7.0 + w * 9.0) * 3.14159));
        return clamp(pow(1.0 - barb, 1.6) * 0.8 + w * 0.45, 0.0, 1.0);
    }
    if (c == 2) {  // Landscape: warped strata
        float w = fx_fbm(q * 1.8, 5);
        float strata = 0.5 + 0.5 * sin((q.y * 4.5 + w * 7.0) * 3.14159);
        return clamp(strata * 0.55 + w * 0.65, 0.0, 1.0);
    }
    if (c == 3) {  // Food: soft blobs
        vec2 id; float edge;
        float v = fx_voronoi(q * 1.9, id, edge);
        return clamp(smoothstep(0.95, 0.05, v) * 0.85 +
                     fx_fbm(q * 2.4, 3) * 0.35, 0.0, 1.0);
    }
    if (c == 4) {  // Object: faceted cells
        vec2 id; float edge;
        float v = fx_voronoi(q * 2.2, id, edge);
        float facet = fx_hash(id * 1.7);
        return clamp(facet * 0.75 + smoothstep(0.02, 0.22, edge) * 0.4,
                     0.0, 1.0);
    }
    if (c == 6) {  // Underwater: caustic interference
        float a = sin(q.x * 9.0 + fx_fbm(q * 2.6, 3) * 12.0);
        float b = sin(q.y * 8.0 - fx_fbm(q * 2.2 + 4.7, 3) * 12.0);
        return clamp(pow(abs(a * b), 1.8) * 1.15, 0.0, 1.0);
    }
    if (c == 7) {  // Botanical: branching ridges
        float w = fx_fbm(q * 2.8, 5);
        float branch = pow(1.0 - abs(w * 2.0 - 1.0), 3.0);
        float leaf = fx_fbm(q * 5.0, 3);
        return clamp(branch * 0.85 + leaf * 0.4, 0.0, 1.0);
    }
    // Abstract: ridged multifractal
    float w = fx_fbm(q * 2.4, 5);
    float ridge = pow(1.0 - abs(w * 2.0 - 1.0), 2.2);
    return clamp(ridge * 0.8 + fx_fbm(q * 6.0, 3) * 0.45, 0.0, 1.0);
}
vec3 mu_palette(float cls) {
    int c = int(floor(cls + 0.5));
    if (c == 0) return vec3(0.85, 0.45, 0.18);
    if (c == 1) return vec3(0.15, 0.55, 0.90);
    if (c == 2) return vec3(0.25, 0.60, 0.35);
    if (c == 3) return vec3(0.95, 0.55, 0.20);
    if (c == 4) return vec3(0.55, 0.50, 0.85);
    if (c == 6) return vec3(0.10, 0.65, 0.75);
    if (c == 7) return vec3(0.30, 0.75, 0.30);
    return vec3(0.80, 0.25, 0.75);
}
vec4 aurea_main(vec2 uv) {
    float aspect = aurea.region.z / max(aurea.region.w, 1.0);
    vec2 p = (uv - offsetPoint) * vec2(aspect, 1.0) *
             (3.2 * 100.0 / max(scaling, 10.0)) + 0.5;
    float cells = 220.0;
    int res = int(floor(genResolution + 0.5));
    if (res == 0) cells = 56.0;
    else if (res == 1) cells = 110.0;
    else if (res == 2) cells = 180.0;
    vec2 gp = p * cells;
    int interp = int(floor(interpolation + 0.5));
    if (interp == 0) p = (floor(gp) + 0.5) / cells;
    else if (interp == 2) {
        vec2 f = fract(gp);
        vec2 s = f * f * (3.0 - 2.0 * f);
        s = s * s * (3.0 - 2.0 * s);
        p = (floor(gp) + s) / cells;
    } else {
        vec2 f = fract(gp);
        p = (floor(gp) + f * f * (3.0 - 2.0 * f)) / cells;
    }
    float ang = noiseOffset + aurea.time.x * animationSpeed *
                6.2831853;
    vec2 phase = vec2(cos(ang), sin(ang)) *
                 (0.35 + noiseStrength * 0.022) * noiseMultiplicator +
                 vec2(noiseAddition * 1.7, -noiseAddition * 1.3) +
                 vec2(float(seed) * 0.137, float(seed) * 0.071);
    if (noiseType > 0.5 && customNoise_connected) {
        vec4 cn = fx_straight(textureLod(customNoise, uv, 0.0));
        phase += (cn.rg - 0.5) * 2.4 * noiseMultiplicator;
    }
    vec2 warp = vec2(fx_fbm(p * warpScale + phase, 4),
                     fx_fbm(p * warpScale - phase + 7.3, 4)) - 0.5;
    vec2 wp = p + warp * warpAmount * 0.028 * noiseMultiplicator;
    float w1 = influence1; float w2 = influence2;
    float w3 = influence3; float w4 = influence4;
    if (mode > 2.5) { w1 *= 2.2; w2 *= 0.35; w3 *= 0.35; w4 *= 0.35; }
    float wSum = w1 + w2 + w3 + w4 + 0.001;
    float field = (mu_field(wp, class1, phase) * w1 +
                   mu_field(wp * 1.13 + 2.1, class2, phase * 0.8) * w2 +
                   mu_field(wp * 0.87 - 1.4, class3, -phase) * w3 +
                   mu_field(wp * 1.31 + 4.2, class4, phase * 1.2) * w4)
                  / wSum;
    vec3 tint = (mu_palette(class1) * w1 + mu_palette(class2) * w2 +
                 mu_palette(class3) * w3 + mu_palette(class4) * w4) / wSum;
    field = clamp((field - 0.5) * contentMultiplicator + 0.5 +
                  contentAddition * 0.45, 0.0, 1.0);
    float truncAmt = 0.55 + variety * 0.016;
    field = clamp(0.5 + tanh((field - 0.5) * 2.0 * truncAmt) * 0.62,
                  0.0, 1.0);
    float detail = fx_fbm(p * 14.0 + phase * 2.0, 3);
    if (superresolution > 0.5)
        field = clamp(field + (detail - 0.5) * detailAmount * 0.006,
                      0.0, 1.0);
    float banded = field;
    if (bands > 0.5) {
        float nb = floor(bands + 0.5);
        banded = mix(field, floor(field * nb) / max(nb - 1.0, 1.0),
                     0.72);
    }
    vec3 hsv = vec3(fract(0.72 - banded * 0.85 + colourCycle / 360.0),
                    clamp(0.68 + banded * 0.32, 0.0, 1.0),
                    clamp(0.20 + banded * 0.95, 0.0, 1.0));
    vec3 gen = fx_lin(fx_hsv2rgb(hsv));
    gen = mix(gen, gen * tint * 1.9, 0.58);
    gen = mix(gen, paletteGradient(clamp(banded, 0.0, 1.0)).rgb,
              paletteAmount * 0.01);
    float alpha = 1.0;
    if (automaticKeying > 0.5) {
        float soft = max(keySoftness * 0.01, 0.01);
        alpha = smoothstep(keyThreshold * 0.01,
                           keyThreshold * 0.01 + soft, field);
    }
    return vec4(gen, alpha);
}
""", None, ()),
        (FINISH + GRADE + """
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    vec4 gen = textureLod(fxa, uv, 0.0);
    vec3 rgb = gen.rgb;
    float alpha = gen.a;
    int md = int(floor(mode + 0.5));
    vec2 flow = vec2(fx_fbm(uv * 3.0 + aurea.time.x * animationSpeed, 3),
                     fx_fbm(uv * 3.0 - aurea.time.x * animationSpeed +
                            5.1, 3)) - 0.5;
    vec2 warpedUv = uv + flow * sourceWarp * 0.0016;
    vec4 warped = fx_straight(fx_src(warpedUv));
    if (md == 1) {
        vec3 transferred = mix(warped.rgb,
                               warped.rgb * (rgb + 0.35) * 1.6,
                               paletteAmount * 0.01 + 0.25);
        rgb = mix(rgb, transferred, sourceAmount * 0.01);
        alpha = max(alpha, warped.a * sourceAmount * 0.01);
    } else if (md == 2) {
        vec4 other = fx_straight(fx_src(uv - flow * sourceWarp *
                                        0.0022));
        vec3 interp = mix(warped.rgb, other.rgb, 0.5);
        rgb = mix(rgb, interp, sourceAmount * 0.01);
        alpha = max(alpha, orig.a);
    } else {
        rgb = mix(rgb, warped.rgb, sourceAmount * 0.01 * orig.a);
        alpha = max(alpha, orig.a * sourceAmount * 0.01);
    }
    vec4 glowBlur = fx_blur_tex(fxa, uv, 18.0, 20);
    rgb += fx_bright(glowBlur, glowThreshold * 0.01, 0.3).rgb *
           glowAmount * 0.012;
    float frame = floor(aurea.time.y);
    vec3 gr = bf_grain(fx_px(uv) / max(grainSize, 0.25), float(seed),
                       frame);
    rgb += gr * grainAmount * 0.0016;
    float vig = 1.0 - vignetteAmount * 0.01 *
                smoothstep(0.35, 0.95, length(uv - 0.5) * 1.4);
    rgb *= vig;
    if (automaticKeying < 0.5 && md != 3) alpha = max(alpha, orig.a);
    return bf_finish(orig, bf_grade(rgb), clamp(alpha, 0.0, 1.0));
}
""", None, ("fxa",)),
    ],
    margin=64,
)

# ==========================================================================
# 3. Mask Prompter (Blace Plugins)
# Original order: Points, Boxes, Text Prompts, Negative Points, Matte
# Refinement, Filter Width, High Resolution, Output, Overlay Hints.
# (Output first here for one-tap usability; it is the promo choice.)
# FG/BG Gaussian models in opponent space + guided-filter matte refinement.
# ==========================================================================
CONCEPTS = ["Off", "Centre Subject", "Skin Tones", "Sky", "Vegetation",
            "Warm Object", "Bright Object", "Dark Object"]
plugin(
    slug="mask-prompter", name="Mask Prompter", vendor="Blace Plugins",
    vendor_slug="blace-plugins", category="Blace Keying",
    summary=("Point, box and concept prompts build a soft matte with "
             "negative points, HQ guided refinement and Overlay / Matte / "
             "On Transparent output. Shader approximation only - no AI "
             "model runs in AUREA."),
    params=[
        E("output", "Output", ["Overlay", "Matte", "On Transparent"], 2),
        F("overlayStrength", "Overlay Strength (%)", 70, 0, 100),
        B("overlayHints", "Overlay Hints", True),
        Pt("point1", "Point 1", [0.5, 0.5]),
        E("point1Mode", "Point 1 Active", ["Off", "Include"], 1),
        Pt("point2", "Point 2", [0.38, 0.42]),
        E("point2Mode", "Point 2 Active", ["Off", "Include"], 0),
        Pt("point3", "Point 3", [0.62, 0.42]),
        E("point3Mode", "Point 3 Active", ["Off", "Include"], 0),
        Pt("point4", "Point 4", [0.5, 0.68]),
        E("point4Mode", "Point 4 Active", ["Off", "Include"], 0),
        Pt("negative1", "Negative Point 1", [0.08, 0.08]),
        B("negative1Active", "Negative 1 Active", True),
        Pt("negative2", "Negative Point 2", [0.92, 0.92]),
        B("negative2Active", "Negative 2 Active", False),
        Pt("box1A", "Box 1 Top-Left", [0.3, 0.2]),
        Pt("box1B", "Box 1 Bottom-Right", [0.7, 0.85]),
        B("box1Active", "Box 1 Active", False),
        Pt("box2A", "Box 2 Top-Left", [0.1, 0.1]),
        Pt("box2B", "Box 2 Bottom-Right", [0.45, 0.6]),
        B("box2Active", "Box 2 Active", False),
        E("textPrompt1", "Text Prompt 1 (approx.)", CONCEPTS, 1),
        F("textStrength1", "Text 1 Strength (%)", 60, 0, 100),
        E("textPrompt2", "Text Prompt 2 (approx.)", CONCEPTS, 0),
        F("textStrength2", "Text 2 Strength (%)", 40, 0, 100),
        E("textPrompt3", "Text Prompt 3 (approx.)", CONCEPTS, 0),
        F("textStrength3", "Text 3 Strength (%)", 40, 0, 100),
        F("detectionThreshold", "Detection Threshold (%)", 15, 0, 90),
        F("scaleRectangles", "Scale Rectangles (%)", 100, 50, 200),
        B("multiple", "Multiple Objects", True),
        E("matteRefinement", "Matte Refinement",
          ["Legacy", "HQ", "HQ 2026"], 1),
        F("filterWidth", "Filter Width (px)", 6, 1, 24),
        B("highResolution", "High Resolution", False),
        F("tolerance", "Tolerance (%)", 52, 5, 95),
        F("softness", "Softness (%)", 20, 1, 90),
        F("spatialFalloff", "Spatial Falloff (%)", 45, 0, 100),
        F("textureWeight", "Texture Weight (%)", 30, 0, 100),
        F("matteContrast", "Matte Contrast (%)", 30, -50, 100),
        F("matteGamma", "Matte Gamma", 1.0, 0.5, 2.0),
        F("blackClip", "Matte Black Clip (%)", 6, 0, 60),
        F("whiteClip", "Matte White Clip (%)", 94, 40, 100),
        B("invertMatte", "Invert Matte", False),
        F("feather", "Feather (px)", 1.5, 0, 12),
        F("decontaminate", "Decontaminate (%)", 60, 0, 100),
        F("spillSuppression", "Spill Suppression (%)", 35, 0, 100),
        F("backgroundDim", "Background Dim (%)", 70, 0, 100),
        F("backgroundDesat", "Background Desaturate (%)", 40, 0, 100),
        C("backgroundTint", "Background Tint", "#202830"),
        F("backgroundTintAmount", "Background Tint (%)", 0, 0, 100),
        F("edgeGlow", "Edge Glow (%)", 0, 0, 100),
        C("edgeGlowColor", "Edge Glow Colour", "#FFFFFF"),
        F("promptDotSize", "Prompt Hint Size (px)", 14, 4, 40),
        F("splitPosition", "Split Compare (%)", 100, 0, 100),
        F("ditherAmount", "Dither (%)", 2, 0, 20),
    ] + grade_params() + output_params(),
    preset_list=presets(
        ("Default", {}),
        ("Overlay Check", {"output": 0, "overlayStrength": 85,
         "backgroundDim": 80, "backgroundDesat": 60, "matteContrast": 42,
         "tolerance": 62, "softness": 28, "edgeGlow": 30, "promptDotSize":
         20}),
        ("Matte Check", {"output": 1, "overlayHints": False,
         "matteContrast": 48, "blackClip": 10, "whiteClip": 90, "tolerance":
         62, "softness": 12, "feather": 0.5, "ditherAmount": 0}),
        ("Tight Subject", {"tolerance": 30, "softness": 10,
         "spatialFalloff": 72, "matteContrast": 52, "detectionThreshold":
         32, "blackClip": 12, "whiteClip": 88, "feather": 0.8,
         "decontaminate": 80}),
        ("Loose Selection", {"tolerance": 80, "softness": 55,
         "spatialFalloff": 15, "matteContrast": 12, "detectionThreshold": 5,
         "blackClip": 2, "whiteClip": 98, "feather": 4, "textStrength1":
         80}),
        ("Box Prompt", {"box1Active": True, "textPrompt1": 0,
         "textStrength1": 0, "spatialFalloff": 25, "tolerance": 65,
         "scaleRectangles": 115, "matteContrast": 42, "softness": 26,
         "backgroundDim": 82}),
        ("Skin Tones", {"textPrompt1": 2, "textStrength1": 90, "point1Mode":
         0, "tolerance": 45, "spatialFalloff": 20, "matteContrast": 40,
         "softness": 28, "decontaminate": 75, "spillSuppression": 55}),
        ("Sky Key", {"textPrompt1": 3, "textStrength1": 95, "point1": [0.5,
         0.15], "spatialFalloff": 15, "tolerance": 60, "matteContrast": 45,
         "softness": 24, "backgroundDim": 85, "invertMatte": False}),
        ("Vegetation", {"textPrompt1": 4, "textStrength1": 92, "point1Mode":
         0, "tolerance": 58, "matteContrast": 42, "textureWeight": 55,
         "softness": 26, "decontaminate": 70, "spillSuppression": 60}),
        ("Strong Exclude", {"negative2Active": True, "tolerance": 36,
         "matteContrast": 55, "detectionThreshold": 30, "spatialFalloff":
         65, "blackClip": 12, "softness": 14, "decontaminate": 80,
         "feather": 1}),
        ("Hair HQ", {"matteRefinement": 2, "filterWidth": 14,
         "highResolution": True, "feather": 3, "decontaminate": 88,
         "spillSuppression": 65, "tolerance": 68, "softness": 34,
         "textureWeight": 55}),
        ("Dim Background", {"output": 0, "overlayStrength": 0,
         "backgroundDim": 90, "backgroundDesat": 80, "backgroundTintAmount":
         35, "matteContrast": 45, "tolerance": 64, "softness": 26,
         "edgeGlow": 18}),
        ("Edge Outline", {"edgeGlow": 95, "output": 0, "overlayStrength":
         12, "backgroundDim": 88, "backgroundDesat": 70, "matteContrast":
         50, "tolerance": 60, "softness": 16, "edgeGlowColor": "#33FF99"}),
        ("Split Compare", {"splitPosition": 50, "output": 0,
         "overlayStrength": 80, "backgroundDim": 82, "matteContrast": 44,
         "tolerance": 63, "softness": 24, "promptDotSize": 22, "edgeGlow":
         25}),
    ),    passes=[
        (FINISH + """
vec3 mp_opp(vec3 rgb) {
    vec3 s = fx_srgb(rgb);
    return vec3(dot(s, vec3(0.299, 0.587, 0.114)), s.r - s.g,
                s.b - 0.5 * (s.r + s.g));
}
vec3 mp_sample(vec2 uv) {
    vec3 sum = vec3(0.0);
    sum += mp_opp(fx_straight(fx_src(uv)).rgb);
    sum += mp_opp(fx_straight(fx_src(uv + fx_uv(vec2(6.0, 0.0)))).rgb);
    sum += mp_opp(fx_straight(fx_src(uv - fx_uv(vec2(6.0, 0.0)))).rgb);
    sum += mp_opp(fx_straight(fx_src(uv + fx_uv(vec2(0.0, 6.0)))).rgb);
    sum += mp_opp(fx_straight(fx_src(uv - fx_uv(vec2(0.0, 6.0)))).rgb);
    return sum / 5.0;
}
float mp_concept(float concept, vec2 uv, vec3 rgb, vec3 opp) {
    int c = int(floor(concept + 0.5));
    if (c == 0) return 0.0;
    vec3 hsv = fx_rgb2hsv(fx_srgb(rgb));
    float aspect = aurea.region.z / max(aurea.region.w, 1.0);
    if (c == 1) {
        vec2 rp = (uv - vec2(0.5, 0.52)) * vec2(aspect, 1.0);
        return clamp(1.0 - length(rp) * 1.7, 0.0, 1.0) * 2.0 - 0.7;
    }
    if (c == 2) {  // skin: warm hue, moderate sat/value
        float hueD = min(abs(hsv.x - 0.07), 1.0 - abs(hsv.x - 0.07));
        return (smoothstep(0.09, 0.02, hueD) *
                smoothstep(0.08, 0.25, hsv.y) *
                smoothstep(0.12, 0.35, hsv.z)) * 2.2 - 0.7;
    }
    if (c == 3) {  // sky: blue, upper frame
        return (smoothstep(0.02, 0.16, -opp.z) *
                smoothstep(0.85, 0.25, uv.y) +
                smoothstep(0.55, 0.9, opp.x) * 0.4) * 2.0 - 0.7;
    }
    if (c == 4)  // vegetation: green dominant
        return smoothstep(0.0, 0.18, -opp.y) * 2.2 - 0.7;
    if (c == 5)  // warm object
        return smoothstep(0.0, 0.22, opp.y - opp.z) * 2.2 - 0.7;
    if (c == 6) return smoothstep(0.45, 0.85, opp.x) * 2.2 - 0.7;
    return smoothstep(0.45, 0.08, opp.x) * 2.2 - 0.7;
}
float mp_box(vec2 uv, vec2 a, vec2 b, float isActive) {
    if (isActive < 0.5) return 0.0;
    vec2 lo = min(a, b); vec2 hi = max(a, b);
    vec2 centre = (lo + hi) * 0.5;
    vec2 halfSize = (hi - lo) * 0.5 * scaleRectangles * 0.01;
    vec2 d = abs(uv - centre) - halfSize;
    float outside = length(max(d, vec2(0.0)));
    float inside = min(max(d.x, d.y), 0.0);
    return clamp(-(outside + inside) * 6.0, -1.2, 1.2);
}
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    vec3 opp = mp_opp(orig.rgb);
    vec3 fg = vec3(0.0); float fgW = 0.0;
    float nearest = 10.0;
    if (point1Mode > 0.5) { fg += mp_sample(point1); fgW += 1.0;
        nearest = min(nearest, length(uv - point1)); }
    if (point2Mode > 0.5) { fg += mp_sample(point2); fgW += 1.0;
        nearest = min(nearest, length(uv - point2)); }
    if (point3Mode > 0.5) { fg += mp_sample(point3); fgW += 1.0;
        nearest = min(nearest, length(uv - point3)); }
    if (point4Mode > 0.5) { fg += mp_sample(point4); fgW += 1.0;
        nearest = min(nearest, length(uv - point4)); }
    if (box1Active > 0.5) {
        fg += mp_sample((box1A + box1B) * 0.5); fgW += 0.8;
    }
    if (box2Active > 0.5) {
        fg += mp_sample((box2A + box2B) * 0.5); fgW += 0.8;
    }
    vec3 bg = mp_sample(vec2(0.04, 0.04)) + mp_sample(vec2(0.96, 0.04)) +
              mp_sample(vec2(0.04, 0.96)) + mp_sample(vec2(0.96, 0.96));
    float bgW = 4.0;
    if (negative1Active > 0.5) { bg += mp_sample(negative1) * 2.0;
        bgW += 2.0; }
    if (negative2Active > 0.5) { bg += mp_sample(negative2) * 2.0;
        bgW += 2.0; }
    bg /= bgW;
    float score = 0.0;
    if (fgW > 0.01) {
        fg /= fgW;
        vec3 wgt = vec3(1.4, 2.6, 2.6);
        float dFg = length((opp - fg) * wgt);
        float dBg = length((opp - bg) * wgt);
        float tol = 0.10 + tolerance * 0.006;
        score += (dBg - dFg) / tol;
        vec4 blurC = fx_blur_src(uv, 5.0, 12);
        float detail = abs(opp.x - mp_opp(fx_straight(blurC).rgb).x);
        score -= detail * textureWeight * 0.06;
    }
    float spatial = exp(-nearest * nearest /
                        max(0.02 + (1.0 - spatialFalloff * 0.01) * 0.35,
                            0.01));
    if (fgW > 0.01) score += (spatial - 0.45) * spatialFalloff * 0.065;
    if (multiple < 0.5) score += (spatial - 0.5) * 1.2;
    score += mp_box(uv, box1A, box1B, box1Active);
    score += mp_box(uv, box2A, box2B, box2Active);
    score += mp_concept(textPrompt1, uv, orig.rgb, opp) *
             textStrength1 * 0.032;
    score += mp_concept(textPrompt2, uv, orig.rgb, opp) *
             textStrength2 * 0.032;
    score += mp_concept(textPrompt3, uv, orig.rgb, opp) *
             textStrength3 * 0.032;
    score -= (detectionThreshold - 25.0) * 0.032;
    float k = 3.4 - softness * 0.022;
    float matte = 1.0 / (1.0 + exp(-score * max(k, 0.4)));
    float conf = clamp(abs(matte - 0.5) * 2.0, 0.0, 1.0);
    return vec4(matte, conf, spatial, orig.a);
}
""", None, ()),
        (FINISH + GRADE + """
float mp_hint(vec2 uv, vec2 pt, float isActive) {
    if (isActive < 0.5) return 0.0;
    vec2 d = abs(fx_px(uv - pt));
    float s = promptDotSize;
    float ring = step(abs(max(d.x, d.y) - s), 1.6);
    float dotMark = step(length(d), 3.0);
    return max(ring, dotMark);
}
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    vec4 field = textureLod(fxa, uv, 0.0);
    float matte = field.r;
    int refine = int(floor(matteRefinement + 0.5));
    int taps = refine == 0 ? 12 : (refine == 1 ? 24 : 36);
    if (highResolution > 0.5) taps = min(taps + 12, 48);
    float radius = filterWidth * (refine == 0 ? 0.6 : 1.0);
    float guide0 = fx_luma(orig.rgb);
    float sumM = matte * 2.0; float sumG = guide0 * 2.0;
    float sumGG = guide0 * guide0 * 2.0;
    float sumGM = guide0 * matte * 2.0; float wsum = 2.0;
    float featherSum = matte; float featherW = 1.0;
    for (int i = 0; i < 48; ++i) {
        if (i >= taps) break;
        float t = (float(i) + 0.5) / float(taps);
        float ang = float(i) * 2.39996323;
        vec2 off = vec2(cos(ang), sin(ang)) * radius * sqrt(t);
        vec2 suv = uv + fx_uv(off);
        vec4 sOrig = fx_straight(fx_src(suv));
        float sMatte = textureLod(fxa, suv, 0.0).r;
        float dc = length(fx_srgb(sOrig.rgb) - fx_srgb(orig.rgb));
        float w = exp(-2.2 * t) * exp(-dc * dc / 0.012);
        float g = fx_luma(sOrig.rgb);
        sumM += sMatte * w; sumG += g * w;
        sumGG += g * g * w; sumGM += g * sMatte * w; wsum += w;
        if (i < 12) {
            vec2 foff = vec2(cos(ang), sin(ang)) *
                        max(feather * 2.0, 0.5) * sqrt(t * 2.0);
            featherSum += textureLod(fxa, uv + fx_uv(foff), 0.0).r;
            featherW += 1.0;
        }
    }
    float meanM = sumM / wsum; float meanG = sumG / wsum;
    float varG = max(sumGG / wsum - meanG * meanG, 0.0);
    float covGM = sumGM / wsum - meanG * meanM;
    float eps = refine == 2 ? 0.0006 : (refine == 1 ? 0.002 : 0.01);
    float slope = covGM / (varG + eps);
    float guided = clamp(meanM + slope * (guide0 - meanG), 0.0, 1.0);
    float bilateral = clamp(meanM, 0.0, 1.0);
    matte = mix(bilateral, guided, refine == 0 ? 0.25 : 0.8);
    matte = mix(matte, featherSum / featherW,
                clamp(feather * 0.06, 0.0, 0.65));
    matte = clamp((matte - blackClip * 0.01) /
                  max(whiteClip * 0.01 - blackClip * 0.01, 0.05),
                  0.0, 1.0);
    matte = pow(matte, max(matteGamma, 0.05));
    matte = clamp((matte - 0.5) * (1.0 + matteContrast * 0.01) + 0.5,
                  0.0, 1.0);
    if (invertMatte > 0.5) matte = 1.0 - matte;
    vec3 bgCol = (fx_straight(fx_src(vec2(0.04, 0.04))).rgb +
                  fx_straight(fx_src(vec2(0.96, 0.96))).rgb) * 0.5;
    vec3 fgCol = orig.rgb;
    if (decontaminate > 0.5 && matte > 0.02) {
        vec3 unmixed = (orig.rgb - bgCol * (1.0 - matte)) /
                       max(matte, 0.08);
        fgCol = mix(orig.rgb, clamp(unmixed, 0.0, 1.5),
                    decontaminate * 0.01 * smoothstep(0.9, 0.25, matte));
    }
    float spill = spillSuppression * 0.01;
    fgCol = mix(fgCol, vec3(fx_luma(fgCol)),
                spill * 0.35 * smoothstep(0.9, 0.3, matte));
    int outMode = int(floor(output + 0.5));
    vec3 rgb; float alpha;
    if (outMode == 1) {
        rgb = vec3(matte); alpha = 1.0;
    } else if (outMode == 2) {
        rgb = fgCol; alpha = orig.a * matte;
    } else {
        vec3 bgTreated = bf_sat(orig.rgb,
                                1.0 - backgroundDesat * 0.01) *
                         (1.0 - backgroundDim * 0.008);
        bgTreated = mix(bgTreated, backgroundTint.rgb,
                        backgroundTintAmount * 0.01);
        rgb = mix(bgTreated, fgCol, matte);
        rgb = mix(rgb, vec3(1.0), matte * overlayStrength * 0.006);
        alpha = orig.a;
    }
    float edgeBand = smoothstep(0.08, 0.5, matte) *
                     smoothstep(0.92, 0.5, matte);
    rgb += edgeGlowColor.rgb * edgeBand * edgeGlow * 0.01;
    if (overlayHints > 0.5 && outMode != 1) {
        float hint = 0.0;
        hint = max(hint, mp_hint(uv, point1, point1Mode));
        hint = max(hint, mp_hint(uv, point2, point2Mode));
        hint = max(hint, mp_hint(uv, point3, point3Mode));
        hint = max(hint, mp_hint(uv, point4, point4Mode));
        rgb = mix(rgb, vec3(0.1, 0.95, 0.35), hint * 0.9);
        float neg = max(mp_hint(uv, negative1, negative1Active),
                        mp_hint(uv, negative2, negative2Active));
        rgb = mix(rgb, vec3(0.98, 0.2, 0.15), neg * 0.9);
        if (outMode == 2) alpha = max(alpha, max(hint, neg));
    }
    if (uv.x > splitPosition * 0.01) { rgb = orig.rgb; alpha = orig.a; }
    float dith = (fx_hash(fx_px(uv)) - 0.5) * ditherAmount * 0.002;
    return bf_finish(orig, bf_grade(rgb + vec3(dith)), alpha);
}
""", None, ("fxa",)),
    ],
    margin=48,
)

# ==========================================================================
# 4. Nitrate (FilmConvert)
# Original order: Camera, Primary Exposure/Temp/Tint/Saturation, Film Stock,
# Film Color / Cineon to Print / Film Luma / Film Chroma, Film Size, Grain
# (response curve + Strength/Size/Saturation, Image Softness), Halation,
# Film Response, Color Wheels, Levels. Print-density style pipeline:
# log-exposure -> per-stock characteristic curve -> print curve; grain in
# density domain; halation added to exposure before the curve.
# ==========================================================================
STOCKS = ["KD 5207 Vis3", "KD 5213 Vis3", "FJ 8543 VD", "FJ 8553 ET",
          "FJ H400 Pro", "FJ H160s Pro", "FJ SuperX 400", "KD P400 Ptra",
          "Plrd 600", "FJ Neo", "IL D400", "IL D3200", "IL FN P4",
          "KD TMx 100", "KD TrX 400", "FJ Ast 100", "FJ Prov 100",
          "FJ Velvia 100", "None (Grain Only)"]
plugin(
    slug="nitrate", name="Nitrate", vendor="FilmConvert",
    vendor_slug="filmconvert", category="FilmConvert Color",
    summary=("Film emulation with 19 stock looks, primary exposure and "
             "white balance, Film Color and Cineon-to-Print blending, "
             "gauge-sized density grain with a response curve, halation, "
             "film response curve, colour wheels and levels."),
    params=[
        E("sourceProfile", "Source Profile",
          ["Default (Rec.709)", "Log", "Linear"], 0),
        F("exposure", "Exposure (stops)", 0, -2.5, 2.5),
        F("temp", "Temp (%)", 0, -60, 60),
        F("tint", "Tint (%)", 0, -60, 60),
        F("primarySaturation", "Saturation (%)", 112, 0, 180),
        E("filmStock", "Film Stock", STOCKS, 0),
        F("filmColor", "Film Color (%)", 100, 0, 100),
        F("cineonToPrint", "Cineon to Print Film (%)", 100, 0, 100),
        F("filmLuma", "Film Luma (%)", 100, 0, 100),
        F("filmChroma", "Film Chroma (%)", 100, 0, 100),
        E("filmSize", "Film Size",
          ["Super 8mm", "16mm", "35mm", "65mm"], 2),
        F("grainStrength", "Grain Strength (%)", 50, 0, 100),
        F("grainSize", "Grain Size (%)", 100, 40, 220),
        F("grainSaturation", "Grain Saturation (%)", 65, 0, 100),
        F("imageSoftness", "Image Softness (%)", 24, 0, 80),
        F("grainBlacks", "Grain Curve: Blacks (%)", 35, 0, 150),
        F("grainShadows", "Grain Curve: Shadows (%)", 75, 0, 150),
        F("grainMidtones", "Grain Curve: Midtones (%)", 100, 0, 150),
        F("grainHighlights", "Grain Curve: Highlights (%)", 65, 0, 150),
        F("grainWhites", "Grain Curve: Whites (%)", 30, 0, 150),
        B("grainAnimated", "Animated Grain", True),
        B("halationEnable", "Halation Enable", True),
        B("viewHalation", "View Halation Alone", False),
        F("halSensitivity", "Halation Sensitivity (%)", 58, 0, 100),
        F("halStrength", "Halation Strength (%)", 55, 0, 100),
        F("halHue", "Halation Hue (deg)", 0, -60, 60),
        F("halSoften", "Halation Soften (%)", 55, 0, 100),
        Curve("filmResponse", "Film Response Curve"),
        F("curveAmount", "Response Curve Amount (%)", 0, 0, 100),
        F("toe", "Toe (%)", 55, 0, 100),
        F("shoulder", "Shoulder (%)", 55, 0, 100),
        F("printContrast", "Print Contrast (%)", 60, 0, 100),
        F("crossover", "Dye Crossover (%)", 60, 0, 100),
        F("skinProtect", "Skin Protect (%)", 35, 0, 100),
        C("shadowWheel", "Shadows Wheel", "#24304A"),
        F("shadowWheelAmount", "Shadows Wheel (%)", 0, 0, 80),
        F("shadowBrightness", "Shadows Brightness (%)", 0, -40, 40),
        C("midtoneWheel", "Midtones Wheel", "#4A3A28"),
        F("midtoneWheelAmount", "Midtones Wheel (%)", 0, 0, 80),
        F("midtoneBrightness", "Midtones Brightness (%)", 0, -40, 40),
        C("highlightWheel", "Highlights Wheel", "#F2D8B0"),
        F("highlightWheelAmount", "Highlights Wheel (%)", 0, 0, 80),
        F("highlightBrightness", "Highlights Brightness (%)", 0, -40, 40),
        F("levelsBlack", "Levels: Blacks (%)", 0, 0, 40),
        F("levelsWhite", "Levels: Whites (%)", 100, 60, 100),
        F("levelsMid", "Levels: Mid Point (gamma)", 1.0, 0.5, 1.8),
        F("fade", "Fade (%)", 0, 0, 70),
        F("vignette", "Vignette (%)", 14, 0, 60),
        I("seed", "Random Seed", 3, 0, 999),
    ] + output_params(),
    preset_list=presets(
        ("Default", {}),
        ("KD 5207 Daylight", {"filmStock": 0, "exposure": 0.15, "temp": -6,
         "primarySaturation": 104, "grainStrength": 40, "grainSize": 88,
         "imageSoftness": 18, "halStrength": 42, "printContrast": 54,
         "crossover": 48, "vignette": 10}),
        ("KD 5213 Tungsten", {"filmStock": 1, "exposure": -0.1, "temp": 22,
         "tint": -8, "primarySaturation": 100, "grainStrength": 46,
         "halStrength": 68, "halSensitivity": 66, "printContrast": 56,
         "crossover": 52, "skinProtect": 48}),
        ("FJ Vivid Punch", {"filmStock": 2, "exposure": 0.1, "temp": -10,
         "primarySaturation": 130, "printContrast": 74, "grainStrength": 42,
         "imageSoftness": 14, "halStrength": 48, "crossover": 72,
         "levelsBlack": 3}),
        ("FJ Eterna Soft", {"filmStock": 3, "exposure": 0.2, "temp": 10,
         "primarySaturation": 92, "printContrast": 40, "imageSoftness": 42,
         "grainStrength": 36, "halStrength": 40, "fade": 10, "skinProtect":
         58}),
        ("Portra Portrait", {"filmStock": 7, "exposure": 0.35, "temp": 12,
         "primarySaturation": 102, "skinProtect": 80, "imageSoftness": 38,
         "grainStrength": 38, "printContrast": 46, "halStrength": 44,
         "fade": 6}),
        ("Pro 400H Wedding", {"filmStock": 4, "exposure": 0.55, "temp": 6,
         "primarySaturation": 94, "fade": 18, "grainStrength": 34,
         "printContrast": 38, "imageSoftness": 40, "skinProtect": 72,
         "vignette": 8}),
        ("Velvia Landscape", {"filmStock": 17, "exposure": -0.15, "temp":
         -8, "primarySaturation": 138, "printContrast": 78, "grainStrength":
         26, "grainSize": 80, "imageSoftness": 10, "crossover": 78,
         "levelsBlack": 4}),
        ("Astia Skin Slide", {"filmStock": 15, "exposure": 0.2, "temp": 8,
         "primarySaturation": 104, "skinProtect": 85, "printContrast": 48,
         "grainStrength": 30, "imageSoftness": 32, "halStrength": 46,
         "fade": 4}),
        ("Polaroid 600", {"filmStock": 8, "exposure": 0.3, "temp": 16,
         "primarySaturation": 88, "fade": 30, "vignette": 38,
         "grainStrength": 60, "grainSize": 140, "filmSize": 1,
         "imageSoftness": 48, "printContrast": 52}),
        ("Tri-X Street", {"filmStock": 14, "exposure": -0.2,
         "primarySaturation": 0, "grainStrength": 78, "grainSize": 130,
         "printContrast": 76, "filmSize": 1, "imageSoftness": 16,
         "halStrength": 62, "levelsBlack": 5, "vignette": 24}),
        ("Delta 3200 Night", {"filmStock": 11, "exposure": -0.45,
         "primarySaturation": 0, "grainStrength": 95, "grainSize": 160,
         "halStrength": 82, "halSensitivity": 72, "printContrast": 68,
         "imageSoftness": 30, "vignette": 30}),
        ("Super 8 Home Movie", {"filmStock": 6, "filmSize": 0, "exposure":
         0.25, "temp": 18, "primarySaturation": 96, "grainStrength": 88,
         "grainSize": 170, "imageSoftness": 60, "fade": 22, "halStrength":
         75, "vignette": 34}),
        ("Clean 65mm", {"filmStock": 0, "filmSize": 3, "exposure": 0.05,
         "primarySaturation": 106, "grainStrength": 18, "grainSize": 70,
         "imageSoftness": 6, "halStrength": 26, "printContrast": 52,
         "crossover": 40, "vignette": 6}),
    ),    passes=[
        (FINISH + """
vec4 aurea_main(vec2 uv) {
    float gauge = filmSize < 0.5 ? 2.2 : (filmSize < 1.5 ? 1.5 :
                  (filmSize < 2.5 ? 1.0 : 0.6));
    return fx_blur_src(uv, max(imageSoftness * 0.22 * gauge, 2.0), 28);
}
""", 0.25, ()),
        (FINISH + """
vec3 ni_extract(vec3 lin) {
    float thresh = mix(0.85, 0.10, halSensitivity * 0.01);
    float energy = max(max(lin.r * 1.15, lin.g * 0.75),
                       lin.b * 0.4);
    float over = max(energy - thresh, 0.0);
    float knee = over / (over + 0.22);
    return vec3(knee * (0.55 + lin.r), knee * lin.g * 0.55,
                knee * lin.b * 0.18);
}
vec4 aurea_main(vec2 uv) {
    float radius = 6.0 + halSoften * 0.55;
    vec3 sum = vec3(0.0); float wsum = 0.0;
    for (int i = 0; i < 36; ++i) {
        float t = (float(i) + 0.5) / 36.0;
        float ang = float(i) * 2.39996323;
        vec2 off = vec2(cos(ang), sin(ang)) * radius * sqrt(t);
        vec4 s = fx_straight(fx_src(uv + fx_uv(off)));
        float w = exp(-2.6 * t);
        sum += ni_extract(s.rgb) * w; wsum += w;
    }
    return vec4(sum / max(wsum, 1e-5), 1.0);
}
""", 0.25, ()),
        (FINISH + """
// Stock table (own parameterisation): contrast, saturation, warmth,
// grain / toe, shoulder, fade, mono. Values evoke each stock's
// documented character; they are not measured profiles.
void ni_stock(out vec4 a, out vec4 b) {
    int s = int(floor(filmStock + 0.5));
    a = vec4(1.09, 1.15, 0.15, 0.98); b = vec4(0.55, 0.60, 0.00, 0.0);
    if (s == 1) { a = vec4(1.02, 0.98, -0.35, 0.85);
                  b = vec4(0.55, 0.60, 0.00, 0.0); }
    else if (s == 2) { a = vec4(1.16, 1.22, -0.10, 0.70);
                  b = vec4(0.45, 0.45, 0.00, 0.0); }
    else if (s == 3) { a = vec4(0.90, 0.92, 0.22, 0.75);
                  b = vec4(0.65, 0.70, 0.04, 0.0); }
    else if (s == 4) { a = vec4(0.88, 0.94, 0.05, 0.85);
                  b = vec4(0.70, 0.75, 0.06, 0.0); }
    else if (s == 5) { a = vec4(0.90, 0.96, 0.02, 0.65);
                  b = vec4(0.68, 0.72, 0.03, 0.0); }
    else if (s == 6) { a = vec4(1.04, 1.10, 0.08, 1.00);
                  b = vec4(0.50, 0.50, 0.05, 0.0); }
    else if (s == 7) { a = vec4(0.92, 1.05, 0.24, 0.80);
                  b = vec4(0.66, 0.72, 0.02, 0.0); }
    else if (s == 8) { a = vec4(1.12, 0.78, 0.18, 1.05);
                  b = vec4(0.42, 0.40, 0.16, 0.0); }
    else if (s == 9) { a = vec4(1.06, 0.00, 0.00, 0.90);
                  b = vec4(0.48, 0.50, 0.00, 1.0); }
    else if (s == 10) { a = vec4(0.98, 0.00, 0.00, 0.85);
                  b = vec4(0.58, 0.62, 0.00, 1.0); }
    else if (s == 11) { a = vec4(1.02, 0.00, 0.00, 1.45);
                  b = vec4(0.52, 0.55, 0.03, 1.0); }
    else if (s == 12) { a = vec4(0.94, 0.00, 0.00, 0.45);
                  b = vec4(0.62, 0.66, 0.00, 1.0); }
    else if (s == 13) { a = vec4(1.00, 0.00, 0.00, 0.55);
                  b = vec4(0.60, 0.64, 0.00, 1.0); }
    else if (s == 14) { a = vec4(1.14, 0.00, 0.00, 1.10);
                  b = vec4(0.44, 0.46, 0.00, 1.0); }
    else if (s == 15) { a = vec4(1.02, 1.04, 0.06, 0.50);
                  b = vec4(0.55, 0.58, 0.00, 0.0); }
    else if (s == 16) { a = vec4(1.08, 1.12, -0.04, 0.50);
                  b = vec4(0.50, 0.52, 0.00, 0.0); }
    else if (s == 17) { a = vec4(1.18, 1.38, 0.04, 0.45);
                  b = vec4(0.42, 0.42, 0.00, 0.0); }
    else if (s == 18) { a = vec4(1.00, 1.00, 0.00, 0.80);
                  b = vec4(0.55, 0.60, 0.00, 0.0); }
}
float ni_char(float stops, float contrast, float toeAmt,
              float shoulderAmt) {
    float slope = stops >= 0.0 ? contrast * (1.25 - shoulderAmt * 0.7)
                               : contrast * (1.25 - toeAmt * 0.7);
    return 0.5 + 0.5 * tanh(stops * slope * 0.62);
}
float ni_grainResponse(float y) {
    float r = mix(grainBlacks, grainShadows,
                  smoothstep(0.0, 0.28, y));
    r = mix(r, grainMidtones, smoothstep(0.28, 0.52, y));
    r = mix(r, grainHighlights, smoothstep(0.52, 0.78, y));
    r = mix(r, grainWhites, smoothstep(0.78, 1.0, y));
    return r * 0.01;
}
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    vec4 soft = fx_straight(textureLod(fxa, uv, 0.0));
    vec3 halo = textureLod(fxb, uv, 0.0).rgb;
    vec3 lin = orig.rgb;
    if (sourceProfile > 0.5 && sourceProfile < 1.5) {
        vec3 lg = fx_srgb(lin);
        lin = fx_lin(pow(clamp((lg - 0.08) / 0.78, 0.0, 1.0),
                         vec3(1.6)));
    }
    lin *= exp2(exposure);
    lin = bf_wb(lin, temp, tint);
    lin = bf_sat(lin, primarySaturation * 0.01);
    float gauge = filmSize < 0.5 ? 2.3 : (filmSize < 1.5 ? 1.55 :
                  (filmSize < 2.5 ? 1.0 : 0.62));
    lin = mix(lin, soft.rgb * exp2(exposure),
              clamp(imageSoftness * 0.008 * gauge, 0.0, 0.75));
    vec3 haloCol = halo * vec3(1.0, 0.34 + halHue * 0.006,
                               0.05 + max(halHue, 0.0) * 0.002);
    if (halationEnable > 0.5)
        lin += haloCol * halStrength * 0.016;
    if (viewHalation > 0.5) {
        return bf_finish(orig, haloCol * halStrength * 0.03, orig.a);
    }
    vec4 sa; vec4 sb; ni_stock(sa, sb);
    vec3 stops = log2(max(lin, vec3(0.0004)) / 0.18);
    float crossAmt = crossover * 0.0016;
    vec3 crossed = stops + crossAmt * vec3(
        stops.g - stops.b, stops.b - stops.r, stops.r - stops.g);
    stops = mix(stops, crossed, 1.0 - sb.w);
    stops += vec3(sa.z, sa.z * 0.25, -sa.z) * 0.55;
    float frame = grainAnimated > 0.5 ? floor(aurea.time.y) : 0.0;
    float cell = max(grainSize * 0.01 * gauge * 1.5, 0.4);
    vec3 gr = bf_grain(fx_px(uv) / cell, float(seed), frame);
    float grMono = (gr.r + gr.g + gr.b) / 3.0;
    vec3 grainVec = mix(vec3(grMono), gr * vec3(0.85, 1.0, 1.25),
                        grainSaturation * 0.01);
    vec3 yPre = vec3(ni_char(stops.r, sa.x, sb.x, sb.y),
                     ni_char(stops.g, sa.x, sb.x, sb.y),
                     ni_char(stops.b, sa.x, sb.x, sb.y));
    float resp = ni_grainResponse(fx_luma(fx_lin(yPre)));
    stops += grainVec * grainStrength * 0.0052 * sa.w * gauge *
             (0.25 + resp);
    float toeAmt = clamp(sb.x + (toe - 50.0) * 0.006, 0.05, 1.0);
    float shAmt = clamp(sb.y + (shoulder - 50.0) * 0.006, 0.05, 1.0);
    vec3 y = vec3(ni_char(stops.r, sa.x, toeAmt, shAmt),
                  ni_char(stops.g, sa.x, toeAmt, shAmt),
                  ni_char(stops.b, sa.x, toeAmt, shAmt));
    float printK = 0.75 + printContrast * 0.009;
    vec3 printed = 0.5 + 0.5 * tanh((y - 0.5) * 2.0 * printK);
    vec3 cineon = clamp(0.52 + stops * 0.085, 0.0, 1.0);
    y = mix(cineon, printed, cineonToPrint * 0.01);
    vec3 yCurve = vec3(filmResponse(clamp(y.r, 0.0, 1.0)),
                       filmResponse(clamp(y.g, 0.0, 1.0)),
                       filmResponse(clamp(y.b, 0.0, 1.0)));
    y = mix(y, clamp(yCurve, 0.0, 1.0), curveAmount * 0.01);
    float yLuma = dot(y, vec3(0.299, 0.587, 0.114));
    vec3 hsv0 = fx_rgb2hsv(fx_srgb(orig.rgb));
    float skin = smoothstep(0.10, 0.03,
                 min(abs(hsv0.x - 0.07), 1.0 - abs(hsv0.x - 0.07))) *
                 smoothstep(0.10, 0.30, hsv0.y);
    float stockSat = mix(sa.y, 1.0, skin * skinProtect * 0.006);
    y = mix(vec3(yLuma), y, stockSat * filmChroma * 0.01);
    if (sb.w > 0.5) y = vec3(dot(y, vec3(0.30, 0.52, 0.18)));
    vec3 baseDisp = fx_srgb(bf_sat(orig.rgb * exp2(exposure),
                                   primarySaturation * 0.01));
    float baseLuma = dot(baseDisp, vec3(0.299, 0.587, 0.114));
    vec3 lumaMixed = y + (baseLuma - yLuma) *
                     (1.0 - filmLuma * 0.01);
    y = mix(baseDisp, lumaMixed, filmColor * 0.01);
    float fadeAmt = clamp(sb.z + fade * 0.01, 0.0, 0.85);
    y = mix(y, y * (1.0 - fadeAmt * 0.55) + fadeAmt * 0.16,
            fadeAmt);
    float lumY = dot(y, vec3(0.299, 0.587, 0.114));
    float wShadow = pow(1.0 - clamp(lumY, 0.0, 1.0), 2.0);
    float wHigh = pow(clamp(lumY, 0.0, 1.0), 2.0);
    float wMid = clamp(1.0 - wShadow - wHigh, 0.0, 1.0);
    y += (fx_srgb(shadowWheel.rgb) - 0.25) * shadowWheelAmount *
         0.004 * wShadow + shadowBrightness * 0.002 * wShadow;
    y += (fx_srgb(midtoneWheel.rgb) - 0.25) * midtoneWheelAmount *
         0.004 * wMid + midtoneBrightness * 0.002 * wMid;
    y += (fx_srgb(highlightWheel.rgb) - 0.75) * highlightWheelAmount *
         0.004 * wHigh + highlightBrightness * 0.002 * wHigh;
    y = clamp((y - levelsBlack * 0.01) /
              max(levelsWhite * 0.01 - levelsBlack * 0.01, 0.05),
              0.0, 1.0);
    y = pow(y, vec3(1.0 / max(levelsMid, 0.05)));
    vec3 rgb = fx_lin(clamp(y, 0.0, 1.0));
    float vig = 1.0 - vignette * 0.01 *
                smoothstep(0.35, 0.95, length(uv - 0.5) * 1.4);
    return bf_finish(orig, rgb * vig, orig.a);
}
""", None, ("fxa", "fxb")),
    ],
    margin=128,
)

# ==========================================================================
# 5. Cinematch (FilmConvert)
# Original order: Source, Target, Data Range, Exposure, White Balance
# (Temperature/Tint), Apply REC.709 Transform, False Color guides, HSL
# Match Refinement, RGB Curves, Color Wheels, Saturation. Reference-layer
# statistics (Reinhard opponent-space + Gaussian-CDF quantile matching)
# stand in for sensor profiling when a reference is connected.
# ==========================================================================
PROFILES = ["Rec.709", "ARRI LogC", "Sony S-Log3", "Canon Log",
            "Panasonic V-Log", "Blackmagic Film", "GoPro Protune",
            "DJI D-Log"]
plugin(
    slug="cinematch", name="Cinematch", vendor="FilmConvert",
    vendor_slug="filmconvert", category="FilmConvert Color",
    summary=("Matches footage to a target camera profile or reference "
             "layer: source/target profiles, exposure and white balance, "
             "Rec.709 transform, false-colour guides and HSL refinement. "
             "Approximation - no sensor profiles are used."),
    params=[
        E("sourceProfile", "Source Camera", PROFILES, 0),
        E("targetProfile", "Target Camera", PROFILES, 0),
        E("dataRange", "Data Range", ["Auto", "Limited", "Full"], 0),
        F("exposure", "Exposure (stops)", 0, -2.5, 2.5),
        F("temperature", "Temperature (%)", 8, -60, 60),
        F("tint", "Tint (%)", 0, -60, 60),
        B("applyRec709", "Apply REC.709 Transform", True),
        E("falseColor", "False Color Guide",
          ["Off", "Exposure - Middle Grey", "Exposure - Skin Tones",
           "Temperature", "Tint"], 0),
        Layer("reference", "Reference Layer (A-Cam)"),
        F("matchStrength", "Match Strength (%)", 85, 0, 100),
        E("matchMode", "Match Mode",
          ["Hybrid", "Reinhard Statistics", "Histogram CDF",
           "White Balance Only", "Luma Only"], 0),
        F("exposureMatch", "Exposure Match (%)", 90, 0, 100),
        F("whiteBalanceMatch", "White Balance Match (%)", 80, 0, 100),
        F("contrastMatch", "Contrast Match (%)", 70, 0, 100),
        F("colourMatch", "Colour Match (%)", 85, 0, 100),
        F("lumaMatch", "Luma Match (%)", 75, 0, 100),
        F("blackMatch", "Black Point Match (%)", 60, 0, 100),
        F("whiteMatch", "White Point Match (%)", 60, 0, 100),
        F("sampleInset", "Sample Inset (%)", 8, 0, 40),
        F("centreWeight", "Centre Sample Weight (%)", 35, 0, 100),
        C("hslSource", "HSL Source Colour", "#C0392B"),
        C("hslTarget", "HSL Target Colour", "#E67E22"),
        F("hslAmount", "HSL Match Amount (%)", 0, 0, 100),
        F("hslHue", "Hue vs Hue (deg)", 0, -60, 60),
        F("hslSaturation", "Hue vs Saturation (%)", 0, -80, 80),
        F("hslLightness", "Hue vs Lightness (%)", 0, -60, 60),
        F("hslRange", "HSL Range (deg)", 45, 10, 120),
        Curve("rgbCurve", "RGB Curve"),
        F("curveAmount", "RGB Curve Amount (%)", 0, 0, 100),
        C("shadowWheel", "Shadows Wheel", "#24304A"),
        F("shadowWheelAmount", "Shadows Wheel (%)", 0, 0, 80),
        C("midtoneWheel", "Midtones Wheel", "#4A3A28"),
        F("midtoneWheelAmount", "Midtones Wheel (%)", 0, 0, 80),
        C("highlightWheel", "Highlights Wheel", "#F2D8B0"),
        F("highlightWheelAmount", "Highlights Wheel (%)", 0, 0, 80),
        F("saturation", "Saturation (%)", 110, 0, 180),
        F("redTrim", "Red Trim (%)", 0, -30, 30),
        F("greenTrim", "Green Trim (%)", 0, -30, 30),
        F("blueTrim", "Blue Trim (%)", 0, -30, 30),
        F("skinProtect", "Skin Protect (%)", 40, 0, 100),
        F("highlightProtect", "Highlight Protect (%)", 45, 0, 100),
        F("shadowProtect", "Shadow Protect (%)", 45, 0, 100),
        F("gamutSoftClip", "Gamut Soft Clip (%)", 50, 0, 100),
        B("viewReference", "View Reference", False),
        F("splitPosition", "Split Compare (%)", 100, 0, 100),
        F("ditherAmount", "Dither (%)", 2, 0, 20),
        I("seed", "Random Seed", 5, 0, 999),
    ] + output_params(),
    preset_list=presets(
        ("Default", {}),
        ("Match to Reference", {"matchStrength": 98, "matchMode": 0,
         "exposureMatch": 100, "whiteBalanceMatch": 95, "contrastMatch": 90,
         "colourMatch": 95, "lumaMatch": 92, "blackMatch": 85, "whiteMatch":
         85, "saturation": 104}),
        ("Gentle Match", {"matchStrength": 42, "contrastMatch": 38,
         "colourMatch": 42, "exposureMatch": 50, "whiteBalanceMatch": 45,
         "lumaMatch": 45, "saturation": 100, "temperature": 2,
         "skinProtect": 65}),
        ("White Balance Only", {"matchMode": 3, "matchStrength": 95,
         "whiteBalanceMatch": 100, "colourMatch": 95, "exposureMatch": 30,
         "contrastMatch": 25, "lumaMatch": 25, "temperature": 0,
         "saturation": 102}),
        ("Luma Only", {"matchMode": 4, "matchStrength": 95, "lumaMatch":
         100, "exposureMatch": 100, "contrastMatch": 92, "colourMatch": 20,
         "whiteBalanceMatch": 20, "saturation": 98, "blackMatch": 85,
         "whiteMatch": 85}),
        ("Histogram Match", {"matchMode": 2, "matchStrength": 95,
         "blackMatch": 95, "whiteMatch": 95, "contrastMatch": 92,
         "lumaMatch": 95, "colourMatch": 90, "exposureMatch": 95,
         "sampleInset": 4, "centreWeight": 55}),
        ("Sony to ARRI", {"sourceProfile": 2, "targetProfile": 1,
         "applyRec709": False, "matchStrength": 92, "temperature": 14,
         "saturation": 104, "contrastMatch": 82, "colourMatch": 92,
         "skinProtect": 60, "gamutSoftClip": 65}),
        ("Canon to Sony", {"sourceProfile": 3, "targetProfile": 2,
         "applyRec709": False, "matchStrength": 92, "temperature": -4,
         "tint": 6, "saturation": 116, "colourMatch": 92, "contrastMatch":
         80, "redTrim": -6, "blueTrim": 8}),
        ("GoPro to Rec709", {"sourceProfile": 6, "targetProfile": 0,
         "saturation": 86, "matchStrength": 70, "temperature": 2,
         "contrastMatch": 55, "colourMatch": 60, "highlightProtect": 75,
         "gamutSoftClip": 75, "skinProtect": 55}),
        ("Log to Rec709", {"sourceProfile": 4, "targetProfile": 0,
         "applyRec709": True, "exposure": 0.35, "saturation": 122,
         "matchStrength": 90, "contrastMatch": 88, "colourMatch": 92,
         "temperature": 10, "blackMatch": 80}),
        ("False Colour Exposure", {"falseColor": 1, "exposure": 0.3,
         "matchStrength": 95, "saturation": 100, "contrastMatch": 85,
         "lumaMatch": 90, "temperature": 4, "centreWeight": 60,
         "sampleInset": 14}),
        ("False Colour Skin", {"falseColor": 2, "exposure": 0.2,
         "temperature": 16, "tint": -6, "matchStrength": 95, "skinProtect":
         85, "saturation": 104, "colourMatch": 92, "hslAmount": 45}),
        ("HSL Red to Orange", {"hslAmount": 88, "hslRange": 38, "hslHue":
         10, "hslSaturation": 18, "hslLightness": 6, "matchStrength": 92,
         "saturation": 118, "temperature": 14, "colourMatch": 92}),
        ("Split Compare", {"splitPosition": 50, "matchStrength": 98,
         "contrastMatch": 90, "colourMatch": 95, "exposureMatch": 100,
         "saturation": 118, "temperature": 16, "blackMatch": 85,
         "whiteMatch": 85}),
    ),    passes=[
        (FINISH + """
vec3 cm_opp(vec3 rgb) {
    vec3 s = fx_srgb(rgb);
    return vec3(dot(s, vec3(0.299, 0.587, 0.114)), s.r - s.g,
                s.b - 0.5 * (s.r + s.g));
}
vec3 cm_fromOpp(vec3 o) {
    float r = o.x + o.y * 0.587 + o.z * -0.114;
    float g = o.x - o.y * 0.413 + o.z * -0.114;
    float b = o.x + o.z * 0.886;
    return fx_lin(clamp(vec3(r, g, b), 0.0, 1.0));
}
float cm_cdf(float x, float mean, float sd) {
    float z = (x - mean) / max(sd, 0.02);
    return 0.5 * (1.0 + tanh(z * 0.79788456 *
                             (1.0 + 0.044715 * z * z)));
}
float cm_invCdf(float p, float mean, float sd) {
    float q = clamp(p, 0.001, 0.999);
    float z = log(q / (1.0 - q)) * 0.62665707;
    return mean + z * sd;
}
vec3 cm_profile(vec3 lin, float profile, float decode) {
    int p = int(floor(profile + 0.5));
    if (p == 0) return lin;
    float lift = 0.10; float gain = 0.78; float gam = 1.55;
    vec3 warm = vec3(1.0);
    if (p == 1) { lift = 0.09; gain = 0.80; gam = 1.65;
                  warm = vec3(1.03, 1.0, 0.97); }
    else if (p == 2) { lift = 0.12; gain = 0.74; gam = 1.45;
                  warm = vec3(0.98, 1.0, 1.04); }
    else if (p == 3) { lift = 0.10; gain = 0.76; gam = 1.50;
                  warm = vec3(1.05, 1.0, 0.95); }
    else if (p == 4) { lift = 0.11; gain = 0.75; gam = 1.48;
                  warm = vec3(1.0, 1.02, 0.99); }
    else if (p == 5) { lift = 0.08; gain = 0.82; gam = 1.70;
                  warm = vec3(1.02, 1.0, 0.98); }
    else if (p == 6) { lift = 0.05; gain = 0.88; gam = 1.25;
                  warm = vec3(0.99, 1.0, 1.02); }
    else { lift = 0.11; gain = 0.75; gam = 1.50;
           warm = vec3(1.01, 1.0, 0.99); }
    if (decode > 0.5) {
        vec3 s = fx_srgb(lin);
        vec3 d = pow(clamp((s - lift) / gain, 0.0, 1.0), vec3(gam));
        return fx_lin(d) * warm;
    }
    vec3 s = pow(fx_srgb(lin / warm), vec3(1.0 / gam));
    return fx_lin(clamp(s * gain + lift, 0.0, 1.0));
}
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    vec3 lin = orig.rgb;
    if (dataRange > 0.5 && dataRange < 1.5)
        lin = clamp((lin - 0.0625) / 0.859, 0.0, 1.0);
    lin = cm_profile(lin, sourceProfile, 1.0);
    lin *= exp2(exposure);
    lin = bf_wb(lin, temperature, tint);
    if (reference_connected && matchStrength > 0.5) {
        vec3 srcMean = vec3(0.0); vec3 srcSq = vec3(0.0);
        vec3 refMean = vec3(0.0); vec3 refSq = vec3(0.0);
        float wTotal = 0.0;
        float inset = sampleInset * 0.01;
        for (int gy = 0; gy < 5; ++gy) {
            for (int gx = 0; gx < 5; ++gx) {
                vec2 guv = inset + (vec2(float(gx), float(gy)) + 0.5) /
                           5.0 * (1.0 - 2.0 * inset);
                float cw = 1.0 + centreWeight * 0.04 *
                           (1.0 - length(guv - 0.5) * 1.4);
                vec3 so = cm_opp(cm_profile(
                    fx_straight(fx_src(guv)).rgb, sourceProfile, 1.0));
                vec3 ro = cm_opp(fx_straight(
                    textureLod(reference, guv, 0.0)).rgb);
                srcMean += so * cw; srcSq += so * so * cw;
                refMean += ro * cw; refSq += ro * ro * cw;
                wTotal += cw;
            }
        }
        srcMean /= wTotal; refMean /= wTotal;
        vec3 srcSd = sqrt(max(srcSq / wTotal - srcMean * srcMean,
                              vec3(0.0004)));
        vec3 refSd = sqrt(max(refSq / wTotal - refMean * refMean,
                              vec3(0.0004)));
        vec3 opp = cm_opp(lin);
        vec3 reinhard = (opp - srcMean) * (refSd / srcSd) + refMean;
        vec3 cdfMapped = vec3(
            cm_invCdf(cm_cdf(opp.x, srcMean.x, srcSd.x),
                      refMean.x, refSd.x),
            cm_invCdf(cm_cdf(opp.y, srcMean.y, srcSd.y),
                      refMean.y, refSd.y),
            cm_invCdf(cm_cdf(opp.z, srcMean.z, srcSd.z),
                      refMean.z, refSd.z));
        int mm = int(floor(matchMode + 0.5));
        vec3 matched = mix(reinhard, cdfMapped, 0.45);
        if (mm == 1) matched = reinhard;
        else if (mm == 2) matched = cdfMapped;
        else if (mm == 3) {
            matched = opp + vec3(0.0, refMean.y - srcMean.y,
                                 refMean.z - srcMean.z);
        } else if (mm == 4) {
            matched = vec3(matched.x, opp.y, opp.z);
        }
        vec3 zone = vec3(lumaMatch, colourMatch, colourMatch) * 0.01;
        zone.x *= (exposureMatch * 0.01) *
                  (0.4 + contrastMatch * 0.006);
        zone.yz *= whiteBalanceMatch * 0.01;
        float lumNow = clamp(opp.x, 0.0, 1.0);
        float protect = 1.0 -
            shadowProtect * 0.006 * pow(1.0 - lumNow, 3.0) -
            highlightProtect * 0.006 * pow(lumNow, 3.0);
        vec3 hsv0 = fx_rgb2hsv(fx_srgb(orig.rgb));
        float skin = smoothstep(0.10, 0.03,
                     min(abs(hsv0.x - 0.07),
                         1.0 - abs(hsv0.x - 0.07))) *
                     smoothstep(0.10, 0.30, hsv0.y);
        protect *= 1.0 - skin * skinProtect * 0.005;
        vec3 blended = mix(opp, matched,
                           clamp(zone * matchStrength * 0.01 *
                                 protect, 0.0, 1.0));
        float blackPt = refMean.x - refSd.x * 2.2;
        float whitePt = refMean.x + refSd.x * 2.2;
        blended.x = mix(blended.x,
                        clamp((blended.x - blackPt) /
                              max(whitePt - blackPt, 0.05), 0.0, 1.0) *
                        (whitePt - blackPt) + blackPt,
                        (blackMatch + whiteMatch) * 0.0025);
        lin = cm_fromOpp(blended);
    }
    else if (matchStrength > 0.5) {
        // No reference connected: match toward a built-in warm,
        // contrasty target look so the default is never identity.
        vec3 oppB = cm_opp(lin);
        vec3 tgtB = oppB;
        tgtB.x = clamp((oppB.x - 0.46) * 1.24 + 0.49, 0.0, 1.0);
        tgtB.y = oppB.y * 1.20 + 0.042;
        tgtB.z = oppB.z * 1.14 - 0.038;
        int mmB = int(floor(matchMode + 0.5));
        if (mmB == 3) tgtB.x = oppB.x;
        else if (mmB == 4) { tgtB.y = oppB.y; tgtB.z = oppB.z; }
        vec3 zoneB = clamp(vec3(lumaMatch, colourMatch, colourMatch) *
                           0.01 * matchStrength * 0.01, 0.0, 1.0);
        lin = cm_fromOpp(mix(oppB, tgtB, zoneB));
    }
    if (applyRec709 < 0.5 && targetProfile > 0.5)
        lin = cm_profile(lin, targetProfile, 0.0);
    lin *= vec3(1.0 + redTrim * 0.01, 1.0 + greenTrim * 0.01,
                1.0 + blueTrim * 0.01);
    lin = bf_sat(lin, saturation * 0.01);
    vec3 disp = fx_srgb(lin);
    vec3 hsv = fx_rgb2hsv(disp);
    if (hslAmount > 0.5) {
        vec3 srcHsv = fx_rgb2hsv(fx_srgb(hslSource.rgb));
        vec3 tgtHsv = fx_rgb2hsv(fx_srgb(hslTarget.rgb));
        float hueD = abs(hsv.x - srcHsv.x);
        hueD = min(hueD, 1.0 - hueD) * 360.0;
        float w = smoothstep(hslRange, hslRange * 0.25, hueD) *
                  hslAmount * 0.01 * smoothstep(0.05, 0.25, hsv.y);
        float hueDelta = tgtHsv.x - srcHsv.x;
        if (hueDelta > 0.5) hueDelta -= 1.0;
        if (hueDelta < -0.5) hueDelta += 1.0;
        hsv.x = fract(hsv.x + (hueDelta + hslHue / 360.0) * w);
        hsv.y = clamp(hsv.y * (1.0 + (tgtHsv.y - srcHsv.y) * w) *
                      (1.0 + hslSaturation * 0.01 * w), 0.0, 1.0);
        hsv.z = clamp(hsv.z * (1.0 + (tgtHsv.z - srcHsv.z) * w) *
                      (1.0 + hslLightness * 0.01 * w), 0.0, 1.0);
        disp = fx_hsv2rgb(hsv);
    }
    vec3 curved = vec3(rgbCurve(clamp(disp.r, 0.0, 1.0)),
                       rgbCurve(clamp(disp.g, 0.0, 1.0)),
                       rgbCurve(clamp(disp.b, 0.0, 1.0)));
    disp = mix(disp, clamp(curved, 0.0, 1.0), curveAmount * 0.01);
    float lumY = dot(disp, vec3(0.299, 0.587, 0.114));
    float wShadow = pow(1.0 - clamp(lumY, 0.0, 1.0), 2.0);
    float wHigh = pow(clamp(lumY, 0.0, 1.0), 2.0);
    float wMid = clamp(1.0 - wShadow - wHigh, 0.0, 1.0);
    disp += (fx_srgb(shadowWheel.rgb) - 0.25) * shadowWheelAmount *
            0.004 * wShadow;
    disp += (fx_srgb(midtoneWheel.rgb) - 0.25) * midtoneWheelAmount *
            0.004 * wMid;
    disp += (fx_srgb(highlightWheel.rgb) - 0.75) *
            highlightWheelAmount * 0.004 * wHigh;
    float clipAmt = gamutSoftClip * 0.01;
    disp = mix(disp, disp / (1.0 + max(disp - 0.85, 0.0) * 2.0),
               clipAmt);
    vec3 rgb = fx_lin(clamp(disp, 0.0, 1.0));
    int fc = int(floor(falseColor + 0.5));
    if (fc > 0) {
        float lum = clamp(dot(disp, vec3(0.299, 0.587, 0.114)),
                          0.0, 1.0);
        vec3 grey = vec3(lum);
        if (fc == 1) {
            float band = smoothstep(0.10, 0.03, abs(lum - 0.46));
            rgb = fx_lin(mix(grey, vec3(0.1, 0.9, 0.25), band));
        } else if (fc == 2) {
            vec3 hsvF = fx_rgb2hsv(disp);
            float skinBand = smoothstep(0.12, 0.04,
                             min(abs(hsvF.x - 0.07),
                                 1.0 - abs(hsvF.x - 0.07))) *
                             smoothstep(0.18, 0.05, abs(lum - 0.62));
            rgb = fx_lin(mix(grey, vec3(0.98, 0.55, 0.15), skinBand));
        } else if (fc == 3) {
            float warm = clamp((disp.r - disp.b) * 2.4, -1.0, 1.0);
            vec3 tinted = warm > 0.0 ?
                mix(grey, vec3(0.98, 0.55, 0.15), warm) :
                mix(grey, vec3(0.15, 0.45, 0.98), -warm);
            float neutral = smoothstep(0.08, 0.02, abs(warm));
            rgb = fx_lin(mix(tinted, grey, neutral));
        } else {
            float tintAmt = clamp((disp.g -
                            0.5 * (disp.r + disp.b)) * 2.4,
                            -1.0, 1.0);
            vec3 tinted = tintAmt > 0.0 ?
                mix(grey, vec3(0.15, 0.9, 0.3), tintAmt) :
                mix(grey, vec3(0.9, 0.2, 0.85), -tintAmt);
            float neutral = smoothstep(0.08, 0.02, abs(tintAmt));
            rgb = fx_lin(mix(tinted, grey, neutral));
        }
    }
    if (viewReference > 0.5 && reference_connected)
        rgb = fx_straight(textureLod(reference, uv, 0.0)).rgb;
    if (uv.x > splitPosition * 0.01) rgb = orig.rgb;
    float dith = (fx_hash(fx_px(uv) + float(seed)) - 0.5) *
                 ditherAmount * 0.002;
    return bf_finish(orig, rgb + vec3(dith), orig.a);
}
""", None, ()),
    ],
    margin=0,
)

# ==========================================================================
# 6. Hazy (FilmConvert)
# Original order: Input Gamma, Filter Style, Filter Strength (Eighth..One),
# Intensity, Spread, Customize Response nodes, White Balance, Saturation
# (+Color Averaging, Qualify), Exposure (+R/G/B, Tone Mapping, Qualify),
# Diffusion Map. Three-component scatter PSF; black-particle styles retain
# blacks, white-particle styles lift them (own maths).
# ==========================================================================
HAZY_STYLES = ["Black Pro Mist", "Bloom", "Diffusion", "Glimmer", "Haze",
               "Edge Glow", "Pearlescent", "Pro Mist", "Soft", "Smoke",
               "Smooth"]
plugin(
    slug="hazy", name="Hazy", vendor="FilmConvert",
    vendor_slug="filmconvert", category="FilmConvert Color",
    summary=("Mist-filter diffusion in post: 11 filter styles from Black "
             "Pro Mist to Smoke, Eighth-to-One strengths, Intensity and "
             "Spread, three response nodes, mist white balance, saturation "
             "and exposure controls, and a Diffusion Map view."),
    params=[
        E("filterStyle", "Filter Style", HAZY_STYLES, 0),
        E("filterStrength", "Filter Strength",
          ["Eighth", "Quarter", "Half", "One", "Two"], 2),
        F("intensity", "Intensity (%)", 90, 0, 150),
        F("spread", "Spread (%)", 48, 0, 100),
        E("inputGamma", "Input Gamma",
          ["Rec.709", "Log", "Linear", "HDR (PQ/HLG)"], 0),
        F("node1Size", "Response Node 1 Size (%)", 100, 20, 250),
        F("node1Intensity", "Response Node 1 Intensity (%)", 100, 0, 200),
        F("node2Size", "Response Node 2 Size (%)", 100, 20, 250),
        F("node2Intensity", "Response Node 2 Intensity (%)", 100, 0, 200),
        F("node3Size", "Response Node 3 Size (%)", 100, 20, 250),
        F("node3Intensity", "Response Node 3 Intensity (%)", 100, 0, 200),
        F("mistTemperature", "White Balance: Temperature (%)", 0, -60, 60),
        F("mistTint", "White Balance: Tint (%)", 0, -60, 60),
        B("saturationEnable", "Saturation Enable", True),
        F("mistSaturation", "Saturation (%)", 100, 0, 200),
        F("colorAveraging", "Color Averaging (%)", 35, 0, 100),
        F("saturationQualify", "Saturation Qualify (%)", 45, 0, 100),
        B("exposureEnable", "Exposure Enable", False),
        F("mistExposure", "Exposure (stops)", 0, -3.0, 3.0),
        F("redExposure", "Red Exposure (stops)", 0, -2.0, 2.0),
        F("greenExposure", "Green Exposure (stops)", 0, -2.0, 2.0),
        F("blueExposure", "Blue Exposure (stops)", 0, -2.0, 2.0),
        B("toneMappingEnable", "Tone Mapping Enable", True),
        F("toneMapping", "Tone Mapping (%)", 60, 0, 100),
        F("exposureQualify", "Exposure Qualify (%)", 45, 0, 100),
        F("threshold", "Highlight Threshold (%)", 26, 0, 90),
        F("thresholdSoftness", "Threshold Softness (%)", 45, 5, 95),
        F("blackProtect", "Black Protect (%)", 40, 0, 100),
        F("detailRetain", "Detail Retain (%)", 45, 0, 100),
        F("coreRetention", "Core Retention (%)", 50, 0, 100),
        F("falloffPower", "Falloff Power (x)", 1.4, 0.5, 3.0),
        F("radiusScale", "Radius Scale (%)", 100, 30, 250),
        F("redScatter", "Red Scatter (%)", 100, 0, 180),
        F("greenScatter", "Green Scatter (%)", 100, 0, 180),
        F("blueScatter", "Blue Scatter (%)", 100, 0, 180),
        C("mistTintColour", "Mist Tint Colour", "#FFFFFF"),
        F("mistTintAmount", "Mist Tint Amount (%)", 0, 0, 80),
        F("contrastLoss", "Contrast Loss (%)", 24, 0, 70),
        F("blackLift", "Black Lift (%)", 14, 0, 60),
        F("sparkleAmount", "Sparkle (%)", 25, 0, 100),
        F("skinSoftness", "Skin Softness (%)", 35, 0, 100),
        B("diffusionMap", "Diffusion Map", False),
        E("quality", "Quality", QUALITY, 1),
        F("grainAmount", "Grain (%)", 0, 0, 50),
        F("grainSize", "Grain Size (px)", 1.6, 0.5, 5.0),
        F("vignette", "Vignette (%)", 0, 0, 60),
        I("seed", "Random Seed", 9, 0, 999),
    ] + output_params(),
    preset_list=presets(
        ("Default", {}),
        ("Black Pro Mist Eighth", {"filterStyle": 0, "filterStrength": 0,
         "intensity": 62, "spread": 32, "threshold": 34, "blackProtect": 72,
         "contrastLoss": 12, "blackLift": 6, "detailRetain": 72,
         "coreRetention": 72}),
        ("Black Pro Mist Half", {"filterStyle": 0, "filterStrength": 2,
         "intensity": 108, "spread": 58, "threshold": 20, "blackProtect":
         30, "contrastLoss": 32, "blackLift": 18, "detailRetain": 36,
         "mistSaturation": 92}),
        ("Night Neon Bloom", {"filterStyle": 1, "filterStrength": 3,
         "intensity": 125, "spread": 68, "mistSaturation": 150, "threshold":
         16, "blackProtect": 22, "contrastLoss": 30, "sparkleAmount": 55,
         "colorAveraging": 55}),
        ("Glimmer Beauty", {"filterStyle": 3, "filterStrength": 1,
         "intensity": 88, "spread": 36, "sparkleAmount": 85, "skinSoftness":
         82, "threshold": 30, "blackProtect": 58, "detailRetain": 40,
         "mistTemperature": 12}),
        ("Pearlescent Glow", {"filterStyle": 6, "filterStrength": 2,
         "mistTemperature": 26, "intensity": 102, "spread": 60, "threshold":
         20, "blackLift": 24, "contrastLoss": 34, "mistSaturation": 90,
         "skinSoftness": 60}),
        ("White Pro Mist Dream", {"filterStyle": 7, "filterStrength": 3,
         "intensity": 118, "spread": 78, "blackProtect": 8, "blackLift": 34,
         "contrastLoss": 42, "threshold": 18, "detailRetain": 30,
         "mistSaturation": 88}),
        ("Smoke Atmosphere", {"filterStyle": 9, "filterStrength": 3,
         "intensity": 112, "spread": 85, "mistSaturation": 38,
         "contrastLoss": 52, "blackLift": 30, "threshold": 14,
         "colorAveraging": 75, "detailRetain": 28}),
        ("Smooth Skin", {"filterStyle": 10, "filterStrength": 2,
         "skinSoftness": 95, "intensity": 92, "spread": 42, "detailRetain":
         24, "threshold": 32, "blackProtect": 55, "contrastLoss": 28,
         "mistTemperature": 10}),
        ("Edge Glow Titles", {"filterStyle": 5, "filterStrength": 2,
         "intensity": 122, "spread": 30, "threshold": 48,
         "thresholdSoftness": 25, "blackProtect": 78, "contrastLoss": 10,
         "detailRetain": 80, "sparkleAmount": 60}),
        ("Soft Diffusion", {"filterStyle": 8, "filterStrength": 2,
         "intensity": 104, "spread": 74, "threshold": 20, "blackLift": 26,
         "contrastLoss": 38, "detailRetain": 32, "mistSaturation": 86,
         "colorAveraging": 60}),
        ("Haze Wash", {"filterStyle": 4, "filterStrength": 4, "intensity":
         128, "spread": 95, "blackLift": 44, "contrastLoss": 55,
         "threshold": 12, "blackProtect": 5, "mistSaturation": 70,
         "detailRetain": 20}),
        ("Warm Golden Mist", {"filterStyle": 0, "filterStrength": 3,
         "intensity": 110, "spread": 62, "mistTemperature": 48,
         "mistTintAmount": 42, "mistTintColour": "#FFD9A0", "threshold": 20,
         "blackLift": 22, "contrastLoss": 34}),
        ("Diffusion Map Check", {"diffusionMap": True, "intensity": 135,
         "filterStrength": 3, "spread": 70, "threshold": 16, "contrastLoss":
         40, "blackLift": 26, "detailRetain": 26, "mistSaturation": 130}),
    ),    passes=[
        (FINISH + """
vec3 hz_extract(vec3 lin) {
    float lum = fx_luma(lin);
    float t = threshold * 0.01;
    float soft = max(thresholdSoftness * 0.01, 0.02);
    float w = smoothstep(t, t + soft, lum);
    w = pow(w, max(falloffPower, 0.1));
    vec3 hi = max(lin - vec3(t * 0.38), vec3(0.0));
    return hi * (0.48 + 0.52 * w);
}
vec4 aurea_main(vec2 uv) {
    float strengthScale = filterStrength < 0.5 ? 0.35 :
        (filterStrength < 1.5 ? 0.6 : (filterStrength < 2.5 ? 1.0 :
        (filterStrength < 3.5 ? 1.6 : 2.3)));
    float radius = (5.0 + spread * 0.16) * strengthScale *
                   radiusScale * 0.01 * node1Size * 0.01;
    int taps = bf_taps(quality);
    vec3 sum = vec3(0.0); float wsum = 0.0;
    for (int i = 0; i < 56; ++i) {
        if (i >= taps) break;
        float t = (float(i) + 0.5) / float(taps);
        float ang = float(i) * 2.39996323;
        vec2 off = vec2(cos(ang), sin(ang)) * radius * sqrt(t);
        vec4 s = fx_straight(fx_src(uv + fx_uv(off)));
        float w = exp(-2.8 * t);
        sum += hz_extract(s.rgb) * w; wsum += w;
    }
    vec4 centre = fx_straight(fx_src(uv));
    return vec4(sum / max(wsum, 1e-5), centre.a);
}
""", 0.5, ()),
        (FINISH + """
vec4 aurea_main(vec2 uv) {
    float strengthScale = filterStrength < 0.5 ? 0.35 :
        (filterStrength < 1.5 ? 0.6 : (filterStrength < 2.5 ? 1.0 :
        (filterStrength < 3.5 ? 1.6 : 2.3)));
    float radius = (26.0 + spread * 0.85) * strengthScale *
                   radiusScale * 0.01 * node3Size * 0.01;
    return fx_blur_tex(fxa, uv, radius, bf_taps(quality));
}
""", 0.25, ("fxa",)),
        (FINISH + """
void hz_style(out vec3 weights, out vec3 character) {
    // weights: tight/mid/wide. character: shadowLift, saturation, warmth
    int s = int(floor(filterStyle + 0.5));
    weights = vec3(0.62, 0.30, 0.08); character = vec3(0.08, 1.0, 0.0);
    if (s == 1) { weights = vec3(0.42, 0.40, 0.30);
                  character = vec3(0.18, 1.12, 0.0); }
    else if (s == 2) { weights = vec3(0.35, 0.45, 0.35);
                  character = vec3(0.35, 0.92, 0.0); }
    else if (s == 3) { weights = vec3(0.72, 0.22, 0.04);
                  character = vec3(0.05, 1.0, 0.03); }
    else if (s == 4) { weights = vec3(0.15, 0.40, 0.70);
                  character = vec3(0.55, 0.88, 0.0); }
    else if (s == 5) { weights = vec3(0.85, 0.18, 0.03);
                  character = vec3(0.04, 1.05, 0.0); }
    else if (s == 6) { weights = vec3(0.45, 0.42, 0.25);
                  character = vec3(0.28, 0.95, 0.22); }
    else if (s == 7) { weights = vec3(0.48, 0.40, 0.30);
                  character = vec3(0.48, 0.94, 0.05); }
    else if (s == 8) { weights = vec3(0.30, 0.48, 0.40);
                  character = vec3(0.38, 0.90, 0.0); }
    else if (s == 9) { weights = vec3(0.20, 0.42, 0.58);
                  character = vec3(0.42, 0.55, -0.05); }
    else if (s == 10) { weights = vec3(0.55, 0.38, 0.15);
                  character = vec3(0.16, 0.98, 0.06); }
}
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    vec3 tight = textureLod(fxa, uv, 0.0).rgb;
    vec3 wide = textureLod(fxb, uv, 0.0).rgb;
    vec3 mid = mix(tight, wide, 0.55);
    vec3 weights; vec3 character; hz_style(weights, character);
    weights *= vec3(node1Intensity, node2Intensity, node3Intensity) *
               0.01;
    float strengthScale = filterStrength < 0.5 ? 0.45 :
        (filterStrength < 1.5 ? 0.7 : (filterStrength < 2.5 ? 1.0 :
        (filterStrength < 3.5 ? 1.45 : 1.9)));
    float scatterAmt = clamp(intensity * 0.01 * strengthScale *
                             (0.55 + spread * 0.008), 0.0, 1.6);
    vec3 scattered = (tight * weights.x + mid * weights.y *
                      node2Size * 0.01 + wide * weights.z) /
                     max(weights.x + weights.y + weights.z, 0.01);
    scattered *= vec3(redScatter, greenScatter, blueScatter) * 0.01;
    scattered = bf_wb(scattered, mistTemperature, mistTint);
    scattered = bf_wb(scattered, character.z * 60.0, 0.0);
    if (saturationEnable > 0.5) {
        vec3 avgCol = mix(scattered, wide, colorAveraging * 0.01);
        float q = smoothstep(1.0 - saturationQualify * 0.01, 1.0,
                             clamp(fx_luma(orig.rgb), 0.0, 1.0) +
                             saturationQualify * 0.005);
        scattered = mix(scattered,
                        bf_sat(avgCol, mistSaturation * 0.01 *
                               character.y), 0.35 + 0.65 * q);
    }
    if (exposureEnable > 0.5) {
        float q = smoothstep(1.0 - exposureQualify * 0.01, 1.0,
                             clamp(fx_luma(orig.rgb), 0.0, 1.0) +
                             exposureQualify * 0.005);
        vec3 expGain = exp2(vec3(mistExposure + redExposure,
                                 mistExposure + greenExposure,
                                 mistExposure + blueExposure));
        scattered *= mix(vec3(1.0), expGain, q);
    }
    scattered = mix(scattered, scattered * mistTintColour.rgb * 1.6,
                    mistTintAmount * 0.01);
    vec3 lin = orig.rgb;
    if (inputGamma > 0.5 && inputGamma < 1.5)
        lin = fx_lin(pow(clamp(fx_srgb(lin), 0.0, 1.0), vec3(1.5)));
    else if (inputGamma > 2.5)
        lin = lin * 0.85 + vec3(0.02);
    float lum = clamp(fx_luma(lin), 0.0, 1.0);
    float shadowLift = character.x * (1.0 - blackProtect * 0.008);
    float veil = shadowLift * scatterAmt * (1.0 - lum) *
                 (0.4 + fx_luma(wide) * 1.6);
    float directKeep = 1.0 - scatterAmt * 0.22 *
                       (1.0 - detailRetain * 0.007);
    vec3 rgb = lin * directKeep + scattered * scatterAmt * 1.08 +
               vec3(veil) * (0.5 + blackLift * 0.02);
    vec3 hsv = fx_rgb2hsv(fx_srgb(orig.rgb));
    float skin = smoothstep(0.10, 0.03,
                 min(abs(hsv.x - 0.07), 1.0 - abs(hsv.x - 0.07))) *
                 smoothstep(0.10, 0.30, hsv.y);
    float styleSkin = filterStyle > 9.5 ? 1.0 :
                      (filterStyle > 2.5 && filterStyle < 3.5 ? 0.7 :
                       0.25);
    rgb = mix(rgb, mix(rgb, tight + lin * 0.55, 0.5),
              skin * skinSoftness * 0.006 * styleSkin);
    float detail = abs(lum - clamp(fx_luma(tight), 0.0, 1.0));
    float sparkle = pow(clamp(detail * 3.2, 0.0, 1.0), 3.0) *
                    sparkleAmount * 0.01 *
                    (filterStyle > 2.5 && filterStyle < 3.5 ? 1.6 :
                     0.35);
    rgb += vec3(sparkle * 0.35);
    rgb = mix(rgb, lin, coreRetention * 0.004 *
              smoothstep(0.75, 1.0, lum));
    float contrastK = 1.0 - contrastLoss * 0.005 * scatterAmt;
    rgb = (rgb - 0.18) * contrastK + 0.18 +
          blackLift * 0.0008 * scatterAmt;
    if (toneMappingEnable > 0.5) {
        vec3 rolled = rgb / (1.0 + max(rgb - 0.72, vec3(0.0)) * 1.8);
        rgb = mix(rgb, rolled, toneMapping * 0.01);
    }
    if (diffusionMap > 0.5) {
        vec3 diff = abs(rgb - orig.rgb) * 3.2;
        return bf_finish(orig, diff, orig.a);
    }
    vec3 gr = bf_grain(fx_px(uv) / max(grainSize, 0.25), float(seed),
                       floor(aurea.time.y));
    rgb += gr * grainAmount * 0.0016;
    float vig = 1.0 - vignette * 0.01 *
                smoothstep(0.35, 0.95, length(uv - 0.5) * 1.4);
    return bf_finish(orig, rgb * vig, orig.a);
}
""", None, ("fxa", "fxb")),
    ],
    margin=220,
)

# ==========================================================================
# 7. Halation (FilmConvert)
# Original order: Input Gamma, View Halation Alone, Sensitivity, Strength,
# Hue, Soften, Highlights, Green Channel, Brightness, Saturation, Spread,
# Boost, Quality. Physics: red-weighted exposure above a linear threshold
# scatters off the film base back into the deepest (red) layer; two-scale
# exponential scatter, core subtraction so white cores stay white.
# ==========================================================================
plugin(
    slug="halation", name="Halation", vendor="FilmConvert",
    vendor_slug="filmconvert", category="FilmConvert Color",
    summary=("Film halation: bright highlights bleed a soft red-orange "
             "halo into surrounding shadows, with Sensitivity, Strength, "
             "Hue, Soften, Highlights, Green Channel, Brightness, "
             "Saturation, Spread, Boost and a Halation Map view."),
    params=[
        F("sensitivity", "Sensitivity (%)", 60, 0, 100),
        F("strength", "Strength (%)", 75, 0, 150),
        F("hue", "Hue (deg)", 0, -90, 90),
        F("soften", "Soften (%)", 65, 0, 100),
        F("highlights", "Highlights (%)", 60, 0, 100),
        F("greenChannel", "Green Channel (%)", 45, 0, 100),
        F("brightness", "Brightness (%)", 65, 0, 100),
        F("saturation", "Saturation (%)", 100, 0, 150),
        F("spread", "Spread (%)", 52, 0, 100),
        F("boost", "Boost (%)", 18, 0, 100),
        E("quality", "Quality Control", QUALITY, 1),
        E("inputGamma", "Input Gamma",
          ["Rec.709", "Log", "Linear", "HDR (PQ/HLG)"], 0),
        B("viewHalationAlone", "View Halation Alone", False),
        F("antiHalation", "Anti-Halation Backing (%)", 18, 0, 95),
        F("thresholdSoftness", "Threshold Softness (%)", 40, 5, 95),
        F("energyGamma", "Energy Gamma (x)", 1.3, 0.6, 2.4),
        F("radiusScale", "Radius Scale (%)", 100, 30, 250),
        F("wideAmount", "Wide Halo (%)", 70, 0, 100),
        F("innerAmount", "Inner Halo (%)", 85, 0, 100),
        F("coreProtection", "Core Protection (%)", 65, 0, 100),
        F("falloff", "Falloff Power (x)", 1.5, 0.6, 3.0),
        F("redWeight", "Red Return (%)", 100, 0, 160),
        F("blueWeight", "Blue Return (%)", 8, 0, 80),
        F("shadowBleed", "Shadow Bleed (%)", 85, 0, 100),
        F("midtoneBleed", "Midtone Bleed (%)", 45, 0, 100),
        F("thresholdOffset", "Threshold Offset (stops)", 0, -1.5, 1.5),
        F("highlightRolloff", "Highlight Rolloff (%)", 45, 0, 100),
        F("highlightDesat", "Highlight Desaturate (%)", 25, 0, 90),
        C("filmBaseTint", "Film Base Tint", "#7A2A18"),
        F("filmBaseAmount", "Film Base Tint (%)", 12, 0, 70),
        F("diffusionAmount", "Diffusion (%)", 10, 0, 70),
        F("sharpenAmount", "Sharpen (%)", 0, 0, 80),
        F("baseExposure", "Base Exposure (stops)", 0, -1.5, 1.5),
        F("baseSaturation", "Base Saturation (%)", 100, 0, 160),
        F("baseContrast", "Base Contrast (%)", 0, -40, 60),
        F("temperature", "Temperature (%)", 0, -50, 50),
        F("tintShift", "Tint (%)", 0, -50, 50),
        F("chromaticFringe", "Chromatic Fringe (%)", 0, 0, 70),
        F("anamorphicAmount", "Anamorphic Stretch (%)", 0, 0, 90),
        A("anamorphicAngle", "Anamorphic Angle (deg)", 0),
        F("haloOpacity", "Halo Opacity (%)", 100, 0, 100),
        F("grainAmount", "Grain (%)", 0, 0, 50),
        F("grainSize", "Grain Size (px)", 1.6, 0.5, 5.0),
        F("grainChroma", "Grain Chroma (%)", 40, 0, 100),
        F("vignette", "Vignette (%)", 0, 0, 60),
        F("ditherAmount", "Dither (%)", 2, 0, 20),
        I("seed", "Random Seed", 4, 0, 999),
    ] + output_params(),
    preset_list=presets(
        ("Default", {}),
        ("Subtle Film", {"sensitivity": 38, "strength": 42, "antiHalation":
         68, "spread": 34, "soften": 48, "boost": 0, "brightness": 48,
         "saturation": 78, "wideAmount": 42, "shadowBleed": 55}),
        ("CineStill Night", {"sensitivity": 78, "strength": 122,
         "antiHalation": 0, "spread": 72, "greenChannel": 52, "boost": 42,
         "brightness": 78, "saturation": 112, "wideAmount": 88,
         "shadowBleed": 98}),
        ("Red Neon", {"sensitivity": 72, "strength": 118, "greenChannel": 8,
         "saturation": 140, "hue": -14, "spread": 64, "boost": 38,
         "brightness": 55, "redWeight": 140, "blueWeight": 0}),
        ("Amber Streetlight", {"sensitivity": 68, "strength": 102,
         "greenChannel": 72, "hue": 16, "spread": 66, "boost": 30,
         "brightness": 82, "saturation": 92, "filmBaseAmount": 30,
         "shadowBleed": 95}),
        ("Wide Soft Bleed", {"spread": 96, "soften": 95, "wideAmount": 96,
         "strength": 88, "sensitivity": 70, "innerAmount": 45, "boost": 34,
         "brightness": 76, "radiusScale": 165, "shadowBleed": 98}),
        ("Tight Hot Core", {"spread": 14, "soften": 24, "innerAmount": 100,
         "strength": 105, "coreProtection": 28, "sensitivity": 66,
         "wideAmount": 25, "boost": 44, "radiusScale": 62, "brightness":
         72}),
        ("Bloom Only", {"saturation": 0, "strength": 96, "brightness": 100,
         "sensitivity": 70, "spread": 74, "soften": 82, "greenChannel": 80,
         "boost": 36, "wideAmount": 90, "diffusionAmount": 34}),
        ("Highlights Only", {"sensitivity": 24, "strength": 112, "boost":
         58, "thresholdOffset": 0.7, "spread": 58, "brightness": 78,
         "saturation": 108, "coreProtection": 82, "shadowBleed": 60,
         "highlights": 88}),
        ("Midtone Halation", {"sensitivity": 94, "strength": 72,
         "shadowBleed": 100, "midtoneBleed": 88, "thresholdOffset": -0.8,
         "spread": 68, "brightness": 74, "saturation": 96, "antiHalation":
         6, "boost": 26}),
        ("Cyan Sci-Fi", {"hue": 82, "blueWeight": 68, "greenChannel": 86,
         "strength": 100, "sensitivity": 72, "spread": 70, "saturation":
         125, "boost": 40, "brightness": 76, "redWeight": 55}),
        ("Vintage Base", {"filmBaseAmount": 52, "strength": 88,
         "baseSaturation": 82, "grainAmount": 26, "sensitivity": 68,
         "spread": 64, "saturation": 88, "baseContrast": 14, "temperature":
         18, "vignette": 26}),
        ("Anamorphic Streak", {"anamorphicAmount": 82, "strength": 98,
         "spread": 78, "sensitivity": 70, "soften": 72, "boost": 42,
         "brightness": 80, "saturation": 110, "wideAmount": 90,
         "chromaticFringe": 30}),
        ("Halation Map Check", {"viewHalationAlone": True, "strength": 130,
         "sensitivity": 76, "spread": 72, "boost": 48, "brightness": 88,
         "saturation": 118, "wideAmount": 92, "shadowBleed": 98}),
    ),    passes=[
        (FINISH + """
vec3 ha_extract(vec3 lin) {
    float thresh = mix(0.78, 0.03, sensitivity * 0.01) * exp2(thresholdOffset);
    float energy = max(lin.r * 1.18, max(lin.g * 0.78, lin.b * 0.42));
    float soft = max(thresholdSoftness * 0.01, 0.02);
    float over = smoothstep(thresh, thresh + soft, energy);
    float amt = pow(over, max(energyGamma, 0.1)) *
                clamp(energy - thresh * 0.55, 0.0, 1.6);
    return vec3(amt * (0.45 + lin.r * 0.75),
                amt * lin.g * 0.8, amt * lin.b * 0.5);
}
vec4 aurea_main(vec2 uv) {
    float radius = (3.0 + soften * 0.30) * radiusScale * 0.01;
    int taps = bf_taps(quality);
    vec2 stretch = vec2(1.0 + anamorphicAmount * 0.035, 1.0);
    vec3 sum = vec3(0.0); float wsum = 0.0;
    for (int i = 0; i < 56; ++i) {
        if (i >= taps) break;
        float t = (float(i) + 0.5) / float(taps);
        float ang = float(i) * 2.39996323;
        vec2 off = fx_rot(vec2(cos(ang), sin(ang)) * stretch,
                          anamorphicAngle) * radius * sqrt(t);
        vec4 s = fx_straight(fx_src(uv + fx_uv(off)));
        float w = exp(-2.4 * t);
        sum += ha_extract(s.rgb) * w; wsum += w;
    }
    return vec4(sum / max(wsum, 1e-5), 1.0);
}
""", 0.25, ()),
        (FINISH + """
vec4 aurea_main(vec2 uv) {
    float radius = (14.0 + spread * 1.15) * radiusScale * 0.01;
    vec4 wide = fx_blur_tex(fxa, uv, radius, bf_taps(quality));
    vec4 tight = textureLod(fxa, uv, 0.0);
    return vec4(mix(tight.rgb, wide.rgb, 0.82), 1.0);
}
""", 0.25, ("fxa",)),
        (FINISH + """
vec3 ha_extractCore(vec3 lin) {
    float thresh = mix(0.78, 0.03, sensitivity * 0.01) * exp2(thresholdOffset);
    float energy = max(lin.r * 1.18, max(lin.g * 0.78, lin.b * 0.42));
    float soft = max(thresholdSoftness * 0.01, 0.02);
    return vec3(smoothstep(thresh, thresh + soft, energy));
}
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    vec3 tight = textureLod(fxa, uv, 0.0).rgb;
    vec3 wide = textureLod(fxb, uv, 0.0).rgb;
    vec3 lin = orig.rgb * exp2(baseExposure);
    if (inputGamma > 0.5 && inputGamma < 1.5)
        lin = fx_lin(pow(clamp(fx_srgb(lin), 0.0, 1.0), vec3(1.5)));
    else if (inputGamma > 2.5)
        lin = lin * 0.85 + vec3(0.02);
    lin = bf_wb(lin, temperature, tintShift);
    lin = bf_sat(lin, baseSaturation * 0.01);
    lin = (lin - 0.18) * (1.0 + baseContrast * 0.01) + 0.18;
    vec3 haloEnergy = tight * innerAmount * 0.01 +
                      wide * wideAmount * 0.01;
    float core = ha_extractCore(orig.rgb).r;
    haloEnergy *= 1.0 - core * coreProtection * 0.009;
    float lum = clamp(fx_luma(orig.rgb), 0.0, 1.0);
    float midBand = 1.0 - abs(lum - 0.45) * 2.2;
    float surround = mix(shadowBleed * 0.01 * (1.0 - lum) + 0.25 +
                         midtoneBleed * 0.004 * max(midBand, 0.0),
                         1.0, highlights * 0.01 * lum + 0.18);
    haloEnergy *= clamp(surround, 0.0, 1.25);
    haloEnergy = pow(max(haloEnergy, vec3(0.0)),
                     vec3(max(falloff, 0.1) * 0.72));
    float backing = 1.0 - antiHalation * 0.009;
    vec3 channelReturn = vec3(redWeight * 0.01,
                              greenChannel * 0.011,
                              blueWeight * 0.01);
    vec3 halo = haloEnergy * channelReturn * backing *
                strength * 0.021;
    halo *= 1.0 + boost * 0.012 * clamp(fx_luma(halo) * 6.0, 0.0, 1.5);
    vec3 haloHsv = fx_rgb2hsv(fx_srgb(max(halo, vec3(0.0))));
    haloHsv.x = fract(haloHsv.x + hue / 360.0);
    haloHsv.y = clamp(haloHsv.y * saturation * 0.01, 0.0, 1.0);
    halo = fx_lin(fx_hsv2rgb(haloHsv)) *
           max(fx_luma(halo), 0.0001) /
           max(fx_luma(fx_lin(fx_hsv2rgb(haloHsv))), 0.0001);
    halo = mix(halo, halo * filmBaseTint.rgb * 2.4,
               filmBaseAmount * 0.01);
    float haloLuma = fx_luma(halo);
    vec3 chromaOnly = max(halo - vec3(haloLuma), vec3(0.0)) +
                      vec3(haloLuma * 0.22);
    halo = mix(chromaOnly, halo, brightness * 0.01);
    if (viewHalationAlone > 0.5)
        return bf_finish(orig, halo * 2.6, orig.a);
    vec3 rgb = lin + halo * haloOpacity * 0.01;
    rgb += wide * diffusionAmount * 0.0022;
    if (chromaticFringe > 0.5) {
        vec2 foff = fx_uv(vec2(chromaticFringe * 0.06, 0.0));
        rgb.r += fx_straight(fx_src(uv + foff)).r *
                 chromaticFringe * 0.0012;
        rgb.b += fx_straight(fx_src(uv - foff)).b *
                 chromaticFringe * 0.0012;
    }
    if (sharpenAmount > 0.5) {
        vec3 blurApprox = mix(lin, wide + lin * 0.6, 0.45);
        rgb += (lin - blurApprox) * sharpenAmount * 0.008;
    }
    float hiDesat = highlightDesat * 0.01 *
                    smoothstep(0.62, 0.98, lum);
    rgb = bf_sat(rgb, 1.0 - hiDesat * 0.7);
    vec3 rolled = rgb / (1.0 + max(rgb - 0.78, vec3(0.0)) * 1.6);
    rgb = mix(rgb, rolled, highlightRolloff * 0.01);
    vec3 gr = bf_grain(fx_px(uv) / max(grainSize, 0.25), float(seed),
                       floor(aurea.time.y));
    float grMono = (gr.r + gr.g + gr.b) / 3.0;
    rgb += mix(vec3(grMono), gr, grainChroma * 0.01) *
           grainAmount * 0.0016;
    float vig = 1.0 - vignette * 0.01 *
                smoothstep(0.35, 0.95, length(uv - 0.5) * 1.4);
    float dith = (fx_hash(fx_px(uv) + float(seed)) - 0.5) *
                 ditherAmount * 0.002;
    return bf_finish(orig, rgb * vig + vec3(dith), orig.a);
}
""", None, ("fxa", "fxb")),
    ],
    margin=260,
)

# ---- emitter -------------------------------------------------------------
def check_presets(p):
    by_id = {q["id"]: q for q in p["params"]}
    assert len(by_id) == len(p["params"]), (p["slug"], "duplicate param id")
    assert 90 <= len(p["params"]) <= 160, (p["slug"], len(p["params"]))
    assert len(p["presets"]) == 14, (p["slug"], len(p["presets"]))
    assert len(p["category"]) <= 32, p["category"]
    for q in p["params"]:
        assert len(q["label"]) <= 48, (p["slug"], q["label"])
        assert len(q["id"]) <= 32, (p["slug"], q["id"])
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
    apply_v3(PLUGINS)
    targets = ["fxa", "fxb", "fxc", "fxd"]
    for p in PLUGINS:
        check_presets(p)
        folder = ROOT / "plugins" / p["slug"]
        folder.mkdir(parents=True, exist_ok=True)
        for stale in folder.glob("pass*.frag"):
            stale.unlink()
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
            "version": "3.0.0",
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
                _pr["set"] = {_p["id"]: _p["default"]
                              for _p in manifest["params"]
                              if _p["type"] not in ("curve", "gradient",
                                                    "layerImage", "layer")
                              and "default" in _p}
        (folder / "plugin.json").write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8")
        print(f"{p['slug']}: {len(p['params'])} params, "
              f"{len(p['presets'])} presets, {len(passes)} pass(es)")


if __name__ == "__main__":
    main()
