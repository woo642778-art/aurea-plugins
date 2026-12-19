#!/usr/bin/env python3
"""Generator: BASKl Suite batch (7 effects), Batch 2a.

Independent, from-scratch AUREA counterparts. The originals are AI tools;
these are honest shader approximations with no AI model (stated in every
description). Quality bar (user-mandated): 50-65 functional parameters and
14 presets per effect, multi-pass where needed, pro sections (colour grade,
glow, grain, vignette, blend mode + mix, seed, animation, quality).
Emits plugins/<slug>/{plugin.json,passN.frag} with tools/shared.glsl
prepended to every pass. Run from anywhere:
    python3 tools/batches/baskl.py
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


def desc(summary, name):
    en = (f"{summary} Shader approximation with no AI model. Independent "
          f"counterpart of the BASKl tool \"{name}\" for AUREA, written "
          f"from scratch (own maths, presets and look). Not affiliated "
          f"with or endorsed by BASKl.")
    pt = (f"{summary} Aproximacao em shader, sem modelo de IA. "
          f"Equivalente independente da ferramenta \"{name}\" da BASKl "
          f"para o AUREA, escrito do zero. Sem vinculo com a BASKl.")
    assert len(en) <= 512, (name, len(en))
    assert len(pt) <= 512, (name, len(pt))
    return {"en": en, "pt-BR": pt}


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


def texture_params(grain=6, vignette=12):
    return [
        F("grainAmount", "Grain Amount (%)", grain, 0, 100),
        F("grainSize", "Grain Size (px)", 1.4, 0.5, 6),
        F("grainChroma", "Grain Colour (%)", 25, 0, 100),
        B("grainAnimated", "Animate Grain", True),
        F("grainSpeed", "Grain Speed (x)", 1.0, 0, 4),
        F("vignetteAmount", "Vignette Amount (%)", vignette, 0, 100),
        F("vignetteSize", "Vignette Size (%)", 72, 10, 160),
        F("vignetteSoftness", "Vignette Softness (%)", 55, 1, 100),
        Pt("vignetteCenter", "Vignette Centre", [0.5, 0.5]),
        F("ditherAmount", "Dither (%)", 3, 0, 50),
        I("seed", "Random Seed", 7, 0, 100000),
    ]


def output_params():
    return [
        E("blendMode", "Blend Mode", BLEND, 0),
        F("amount", "Amount (%)", 100, 0, 100),
        F("blendOriginal", "Blend With Original (%)", 0, 0, 100),
    ]


def common_glsl(pfx):
    """Grade + grain/vignette + finish + taps, using the standard param
    names from grade_params()/texture_params()/output_params()."""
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
vec3 {pfx}_texture(vec2 uv, vec3 rgb) {{
    float lum = clamp(fx_luma(rgb), 0.0, 1.0);
    float frame = grainAnimated > 0.5 ?
        floor(aurea.time.y * grainSpeed) : 0.0;
    vec2 cell = floor(fx_px(uv) / max(grainSize, 0.25)) +
                float(seed) * 0.37 + frame * 19.19;
    vec3 gCol = vec3(fx_hash(cell), fx_hash(cell + 4.7),
                     fx_hash(cell + 8.9)) - 0.5;
    vec3 grain = mix(vec3(fx_hash(cell + 2.3) - 0.5), gCol,
                     grainChroma * 0.01);
    rgb += grain * grainAmount * 0.003 *
           (1.0 - abs(lum - 0.4) * 0.8);
    float aspect = aurea.region.z / max(aurea.region.w, 1.0);
    vec2 rp = (uv - vignetteCenter) * vec2(aspect, 1.0);
    float vd = length(rp);
    float vIn = vignetteSize * 0.01 * (1.0 - vignetteSoftness * 0.008);
    float vig = smoothstep(max(vIn, 0.01), vignetteSize * 0.016, vd);
    rgb *= 1.0 - vig * vignetteAmount * 0.01;
    rgb += vec3((fx_hash(fx_px(uv) + float(seed)) - 0.5) *
                ditherAmount * 0.002);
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
float {pfx}_depth(vec2 uv, vec4 orig, vec4 blurred, float srcMode,
                  float invert, float nearP, float farP,
                  float dContrast, float dGamma) {{
    float lum = clamp(fx_luma(orig.rgb), 0.0, 1.0);
    float blum = clamp(fx_luma(blurred.rgb), 0.0, 1.0);
    float detail = clamp(abs(lum - blum) * 6.0, 0.0, 1.0);
    float chroma = clamp(length(orig.rgb - vec3(lum)) * 2.4, 0.0, 1.0);
    float aspect = aurea.region.z / max(aurea.region.w, 1.0);
    vec2 rp = (uv - vec2(0.5)) * vec2(aspect, 1.0);
    float radial = 1.0 - clamp(length(rp) * 1.15, 0.0, 1.0);
    int src = int(floor(srcMode + 0.5));
    float depth = lum;
    if (src == 1) depth = clamp(blum * 0.7 + detail * 0.55, 0.0, 1.0);
    else if (src == 2) depth = radial;
    else if (src == 3) depth = clamp(uv.y, 0.0, 1.0);
    else if (src == 4) depth = chroma;
    else if (src == 5) depth = orig.a;
    else if (src == 6) depth = clamp(lum * 0.45 + uv.y * 0.3 +
                                     radial * 0.25 + detail * 0.2,
                                     0.0, 1.0);
    float lo = farP * 0.01; float hi = nearP * 0.01;
    depth = clamp((depth - lo) / max(hi - lo, 0.01), 0.0, 1.0);
    depth = pow(depth, max(dGamma, 0.05));
    depth = clamp((depth - 0.5) * (1.0 + dContrast * 0.01) + 0.5,
                  0.0, 1.0);
    if (invert > 0.5) depth = 1.0 - depth;
    return depth;
}}
"""


PLUGINS = []


def plugin(slug, name, category, summary, params, preset_list, passes,
           margin):
    """passes: list of (shader_body, scale_or_None, inputs_tuple).
    Non-last passes write targets fxa, fxb, ... in order."""
    PLUGINS.append(dict(slug=slug, name=name, category=category,
                        summary=summary, params=params,
                        presets=preset_list, passes=passes, margin=margin))


# ==========================================================================
# 1. AI Relight
# ==========================================================================
plugin(
    slug="ai-relight", name="AI Relight", category="BASKl Lighting",
    summary=("Relights the layer from estimated surface normals and "
             "pseudo-depth: key and fill lights, ambient, specular, "
             "soft shadows, rim light, atmosphere and glow."),
    params=[
        E("viewMode", "View", ["Relit", "Normals", "Depth", "Lighting Only",
                               "Split Compare"], 0),
        Pt("lightPosition", "Key Light Position", [0.28, 0.22]),
        F("lightHeight", "Key Light Height (%)", 65, 2, 200),
        C("lightColor", "Key Light Colour", "#FFE3C2"),
        F("lightIntensity", "Key Intensity (%)", 115, 0, 400),
        F("lightRadius", "Key Radius (%)", 85, 5, 300),
        F("lightFalloff", "Key Falloff", 1.4, 0.2, 5),
        B("animateLight", "Animate Light Orbit", False),
        F("orbitSpeed", "Orbit Speed (cycles/s)", 0.08, 0, 2),
        F("orbitRadius", "Orbit Radius (%)", 22, 0, 100),
        F("orbitPhase", "Orbit Phase (%)", 0, 0, 100),
        Pt("fillPosition", "Fill Light Position", [0.78, 0.65]),
        C("fillColor", "Fill Colour", "#B9D2FF"),
        F("fillIntensity", "Fill Intensity (%)", 38, 0, 300),
        F("fillRadius", "Fill Radius (%)", 110, 5, 300),
        F("ambientAmount", "Ambient (%)", 42, 0, 200),
        C("ambientColor", "Ambient Colour", "#8FA3BC"),
        F("normalStrength", "Normal Strength (%)", 120, 0, 400),
        F("normalDetail", "Normal Detail (px)", 6, 1, 40),
        E("normalSource", "Normal Source",
          ["Luma", "Blur Difference", "Alpha", "Mixed"], 3),
        E("depthSource", "Depth Source",
          ["Luma", "Blur Difference", "Radial", "Horizon", "Chroma",
           "Alpha", "Mixed"], 6),
        B("invertDepth", "Invert Depth", False),
        F("nearPoint", "Near Point (%)", 95, 0, 100),
        F("farPoint", "Far Point (%)", 5, 0, 100),
        F("depthContrast", "Depth Contrast (%)", 18, -100, 200),
        F("depthGamma", "Depth Gamma", 1.0, 0.2, 3.0),
        F("specularAmount", "Specular (%)", 42, 0, 300),
        F("specularSharpness", "Specular Sharpness", 36, 2, 180),
        C("specularColor", "Specular Colour", "#FFFFFF"),
        F("shadowAmount", "Shadow Amount (%)", 55, 0, 200),
        F("shadowSoftness", "Shadow Softness (px)", 18, 0, 90),
        F("shadowOffset", "Shadow Offset (px)", 14, -80, 80),
        C("shadowColor", "Shadow Colour", "#141A24"),
        F("rimAmount", "Rim Light (%)", 36, 0, 300),
        C("rimColor", "Rim Colour", "#CFE8FF"),
        F("rimWidth", "Rim Width (%)", 32, 1, 100),
        F("wrapAmount", "Light Wrap (%)", 28, 0, 100),
        F("atmosphereAmount", "Atmosphere (%)", 16, 0, 100),
        C("atmosphereColor", "Atmosphere Colour", "#AFC4DC"),
        F("glowAmount", "Glow Amount (%)", 22, 0, 200),
        F("glowRadius", "Glow Radius (px)", 36, 0, 160),
        F("glowThreshold", "Glow Threshold (%)", 55, 0, 100),
        E("quality", "Quality", QUALITY, 2),
        F("splitPosition", "Split Position (%)", 50, 0, 100),
    ] + grade_params() + texture_params(grain=5, vignette=14)
      + output_params(),
    preset_list=presets(
        ("Default", {}),
        ("Golden Hour Key", {"lightPosition": [0.16, 0.3],
                             "lightColor": "#FFB066",
                             "lightIntensity": 165, "ambientAmount": 30,
                             "rimAmount": 70, "temperature": 18}),
        ("Moonlight", {"lightColor": "#A9C6FF", "lightIntensity": 85,
                       "ambientColor": "#33415C", "ambientAmount": 34,
                       "fillIntensity": 12, "brightness": -8,
                       "saturation": 82}),
        ("Studio Softbox", {"lightPosition": [0.5, 0.18],
                            "lightRadius": 160, "lightFalloff": 0.8,
                            "shadowAmount": 28, "specularAmount": 25,
                            "ambientAmount": 58}),
        ("Hard Sun", {"lightHeight": 130, "lightIntensity": 190,
                      "shadowAmount": 95, "shadowSoftness": 4,
                      "wrapAmount": 8, "contrast": 22}),
        ("Neon Rim", {"rimAmount": 150, "rimColor": "#FF3DCB",
                      "fillColor": "#22D3EE", "fillIntensity": 80,
                      "ambientAmount": 22, "saturation": 128}),
        ("Candlelight", {"lightPosition": [0.5, 0.62],
                         "lightColor": "#FF9A3C", "lightRadius": 48,
                         "lightFalloff": 2.4, "ambientAmount": 18,
                         "animateLight": True, "orbitSpeed": 0.35,
                         "orbitRadius": 4}),
        ("Overcast", {"lightIntensity": 45, "ambientAmount": 92,
                      "shadowAmount": 15, "specularAmount": 8,
                      "saturation": 88, "contrast": -8}),
        ("Noir Side Light", {"lightPosition": [0.06, 0.45],
                             "lightRadius": 55, "ambientAmount": 14,
                             "shadowAmount": 120, "saturation": 25,
                             "contrast": 38}),
        ("Underwater", {"lightColor": "#7FE7D2", "ambientColor": "#0E4D5C",
                        "atmosphereAmount": 55,
                        "atmosphereColor": "#2E7D96",
                        "temperature": -30, "glowAmount": 45}),
        ("Sunset Backlight", {"lightPosition": [0.5, 0.12],
                              "rimAmount": 130, "rimColor": "#FFC38A",
                              "fillIntensity": 20, "glowAmount": 70,
                              "glowThreshold": 40}),
        ("Product Gloss", {"specularAmount": 140,
                           "specularSharpness": 110,
                           "normalStrength": 160, "ambientAmount": 50,
                           "contrast": 14, "saturation": 112}),
        ("Normals Check", {"viewMode": 1, "normalStrength": 180}),
        ("Depth Check", {"viewMode": 2, "depthContrast": 45}),
    ),
    passes=[
        (common_glsl("rl") + """
vec4 aurea_main(vec2 uv) {
    return fx_blur_src(uv, normalDetail, rl_taps(quality));
}
""", 0.5, ()),
        (common_glsl("rl") + """
vec4 aurea_main(vec2 uv) {
    return fx_bright(fx_src(uv), glowThreshold * 0.01, 0.35);
}
""", 0.25, ()),
        (common_glsl("rl") + """
vec3 rl_normal(vec2 uv, vec4 orig, vec4 blurred) {
    float e = max(normalDetail, 1.0);
    vec4 l = fx_straight(fx_src(uv + fx_uv(vec2(-e, 0.0))));
    vec4 r = fx_straight(fx_src(uv + fx_uv(vec2(e, 0.0))));
    vec4 u = fx_straight(fx_src(uv + fx_uv(vec2(0.0, -e))));
    vec4 d = fx_straight(fx_src(uv + fx_uv(vec2(0.0, e))));
    int src = int(floor(normalSource + 0.5));
    float hl = fx_luma(l.rgb); float hr = fx_luma(r.rgb);
    float hu = fx_luma(u.rgb); float hd = fx_luma(d.rgb);
    if (src == 2) { hl = l.a; hr = r.a; hu = u.a; hd = d.a; }
    else if (src == 1) {
        float bl = fx_luma(blurred.rgb);
        hl = abs(hl - bl); hr = abs(hr - bl);
        hu = abs(hu - bl); hd = abs(hd - bl);
    } else if (src == 3) {
        hl = hl * 0.7 + l.a * 0.3; hr = hr * 0.7 + r.a * 0.3;
        hu = hu * 0.7 + u.a * 0.3; hd = hd * 0.7 + d.a * 0.3;
    }
    vec2 grad = vec2(hr - hl, hd - hu) * normalStrength * 0.02;
    return normalize(vec3(-grad.x, -grad.y, 1.0));
}
vec3 rl_light(vec2 uv, vec2 pos, float height, vec3 nrm, float radius,
              float falloff, float depth) {
    float aspect = aurea.region.z / max(aurea.region.w, 1.0);
    vec2 delta = (pos - uv) * vec2(aspect, 1.0);
    float dist = length(delta);
    vec3 ldir = normalize(vec3(delta.x, delta.y,
                               max(height * 0.01, 0.02)));
    float wrap = wrapAmount * 0.01;
    float diff = clamp((dot(nrm, ldir) + wrap) / (1.0 + wrap),
                       0.0, 1.0);
    float atten = pow(clamp(1.0 - dist / max(radius * 0.01, 0.05),
                            0.0, 1.0), max(falloff, 0.05));
    atten *= 0.55 + 0.45 * depth;
    vec3 halfVec = normalize(ldir + vec3(0.0, 0.0, 1.0));
    float spec = pow(clamp(dot(nrm, halfVec), 0.0, 1.0),
                     specularSharpness);
    return vec3(diff * atten, spec * atten, atten);
}
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    vec4 blurred = fx_straight(textureLod(fxa, uv, 0.0));
    vec4 glowTex = fx_blur_tex(fxb, uv, glowRadius, 24);
    float depth = rl_depth(uv, orig, blurred, depthSource, invertDepth,
                           nearPoint, farPoint, depthContrast,
                           depthGamma);
    vec3 nrm = rl_normal(uv, orig, blurred);
    vec2 keyPos = lightPosition;
    if (animateLight > 0.5) {
        float t = aurea.time.x * orbitSpeed * 6.2831853 +
                  orbitPhase * 0.0628319;
        keyPos += vec2(cos(t), sin(t)) * orbitRadius * 0.01;
    }
    vec3 key = rl_light(uv, keyPos, lightHeight, nrm, lightRadius,
                        lightFalloff, depth);
    vec3 fill = rl_light(uv, fillPosition, 45.0, nrm, fillRadius,
                         1.1, depth);
    vec3 lighting = ambientColor.rgb * ambientAmount * 0.01 +
        lightColor.rgb * key.x * lightIntensity * 0.01 +
        fillColor.rgb * fill.x * fillIntensity * 0.01;
    vec3 rgb = orig.rgb * lighting * 1.6;
    rgb += specularColor.rgb * key.y * specularAmount * 0.01 +
           fillColor.rgb * fill.y * specularAmount * 0.004;
    float shadow = clamp(1.0 - key.x, 0.0, 1.0);
    vec2 shOff = fx_uv(normalize(keyPos - uv + vec2(0.001)) *
                       shadowOffset);
    float shBlur = fx_blur_tex(fxa, uv + shOff, shadowSoftness, 16).a;
    shadow *= clamp(1.0 - shBlur * 0.35, 0.0, 1.0);
    rgb = mix(rgb, shadowColor.rgb * (0.35 + orig.rgb),
              clamp(shadow * shadowAmount * 0.006, 0.0, 0.9));
    float rim = pow(1.0 - clamp(nrm.z, 0.0, 1.0),
                    max(4.0 - rimWidth * 0.03, 0.4));
    rgb += rimColor.rgb * rim * rimAmount * 0.008 *
           (0.35 + 0.65 * key.z);
    rgb = mix(rgb, atmosphereColor.rgb,
              clamp((1.0 - depth) * atmosphereAmount * 0.01, 0.0, 0.85));
    rgb += glowTex.rgb * glowAmount * 0.01;
    int view = int(floor(viewMode + 0.5));
    if (view == 1) rgb = nrm * 0.5 + 0.5;
    else if (view == 2) rgb = vec3(depth);
    else if (view == 3) rgb = lighting;
    else if (view == 4 && uv.x > splitPosition * 0.01) rgb = orig.rgb;
    rgb = rl_grade(rgb);
    rgb = rl_texture(uv, rgb);
    return rl_finish(orig, rgb, orig.a);
}
""", None, ("fxa", "fxb")),
    ],
    margin=220,
)


# ==========================================================================
# 2. AI Color Match Pro
# ==========================================================================
plugin(
    slug="ai-color-match-pro", name="AI Color Match Pro",
    category="BASKl Color",
    summary=("Matches this layer to a reference layer with per-channel "
             "mean and spread transfer, shadow/midtone/highlight zones, "
             "skin-tone protection, palette transfer and split views."),
    params=[
        Layer("reference", "Reference Layer"),
        E("viewMode", "View", ["Result", "Reference", "Split Compare",
                               "Palette Bars", "Difference"], 0),
        F("strength", "Match Strength (%)", 88, 0, 100),
        E("matchMode", "Match Mode",
          ["Mean + Spread", "Mean Only", "Zones", "Palette",
           "Zones + Palette"], 4),
        F("colorAmount", "Colour Match (%)", 92, 0, 150),
        F("lumaAmount", "Luma Match (%)", 80, 0, 150),
        F("contrastAmount", "Contrast Match (%)", 72, 0, 150),
        F("saturationAmount", "Saturation Match (%)", 68, 0, 150),
        F("whiteBalanceAmount", "White Balance (%)", 76, 0, 150),
        F("shadowZoneAmount", "Shadow Zone (%)", 70, 0, 150),
        F("midtoneZoneAmount", "Midtone Zone (%)", 85, 0, 150),
        F("highlightZoneAmount", "Highlight Zone (%)", 70, 0, 150),
        F("zoneSoftness", "Zone Softness (%)", 55, 1, 100),
        F("paletteAmount", "Palette Transfer (%)", 45, 0, 100),
        F("paletteBands", "Palette Bands", 7, 2, 16),
        F("paletteSoftness", "Palette Softness (%)", 50, 1, 100),
        B("skinProtect", "Protect Skin Tones", True),
        F("skinAmount", "Skin Protection (%)", 65, 0, 100),
        F("skinHueCenter", "Skin Hue Centre (deg)", 28, 0, 90),
        F("skinHueWidth", "Skin Hue Width (deg)", 34, 4, 120),
        F("highlightProtect", "Highlight Protection (%)", 35, 0, 100),
        F("shadowProtect", "Shadow Protection (%)", 30, 0, 100),
        F("blackPointMatch", "Black Point Match (%)", 55, 0, 100),
        F("whitePointMatch", "White Point Match (%)", 55, 0, 100),
        F("referenceExposure", "Reference Exposure (%)", 0, -100, 100),
        F("referenceSaturation", "Reference Saturation (%)", 100, 0, 200),
        F("sampleArea", "Sample Area (%)", 92, 20, 100),
        F("sampleCenterBias", "Sample Centre Bias (%)", 25, 0, 100),
        E("quality", "Sample Quality", QUALITY, 2),
        F("temporalSmooth", "Temporal Smooth (%)", 0, 0, 100),
        F("splitPosition", "Split Position (%)", 50, 0, 100),
        F("referenceOpacity", "Reference Opacity (%)", 100, 0, 100),
        Curve("matchCurve", "Match Curve"),
        F("curveAmount", "Curve Amount (%)", 0, 0, 100),
        F("glowAmount", "Glow Amount (%)", 0, 0, 150),
        F("glowThreshold", "Glow Threshold (%)", 62, 0, 100),
    ] + grade_params() + texture_params(grain=4, vignette=8)
      + output_params(),
    preset_list=presets(
        ("Default", {}),
        ("Full Match", {"strength": 100, "colorAmount": 110,
                        "contrastAmount": 95, "saturationAmount": 90}),
        ("Gentle Nudge", {"strength": 42, "paletteAmount": 15,
                          "skinAmount": 85}),
        ("Palette Only", {"matchMode": 3, "paletteAmount": 90,
                          "paletteBands": 9, "strength": 95}),
        ("Zones Only", {"matchMode": 2, "shadowZoneAmount": 95,
                        "highlightZoneAmount": 95, "paletteAmount": 0}),
        ("Skin Safe Portrait", {"skinAmount": 95, "skinHueWidth": 48,
                                "saturationAmount": 45,
                                "strength": 78}),
        ("Contrast Clone", {"contrastAmount": 140, "colorAmount": 40,
                            "blackPointMatch": 90,
                            "whitePointMatch": 90}),
        ("Warm Reference Push", {"referenceExposure": 12,
                                 "whiteBalanceAmount": 120,
                                 "temperature": 14}),
        ("Cool Reference Push", {"whiteBalanceAmount": 120,
                                 "temperature": -16, "tintShift": -6}),
        ("Faded Match", {"blackPointMatch": 15, "contrastAmount": 35,
                         "saturationAmount": 55, "brightness": 4}),
        ("Punchy Match", {"saturationAmount": 130, "contrastAmount": 115,
                          "paletteAmount": 65, "strength": 96}),
        ("Split Check", {"viewMode": 2, "splitPosition": 50}),
        ("Palette Bars Check", {"viewMode": 3, "paletteBands": 8}),
        ("Difference Check", {"viewMode": 4, "strength": 100}),
    ),
    passes=[
        (common_glsl("cm") + """
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    if (!reference_connected) {
        vec3 rgb = cm_grade(orig.rgb);
        rgb = cm_texture(uv, rgb);
        return cm_finish(orig, rgb, orig.a);
    }
    int grid = quality < 0.5 ? 3 : (quality < 1.5 ? 4 :
               (quality < 2.5 ? 5 : 6));
    vec3 srcMean = vec3(0.0); vec3 srcSq = vec3(0.0);
    vec3 refMean = vec3(0.0); vec3 refSq = vec3(0.0);
    vec3 srcSh = vec3(0.0); vec3 refSh = vec3(0.0);
    vec3 srcMid = vec3(0.0); vec3 refMid = vec3(0.0);
    vec3 srcHi = vec3(0.0); vec3 refHi = vec3(0.0);
    float wSh = 0.0; float wMid = 0.0; float wHi = 0.0;
    float wSum = 0.0;
    float area = sampleArea * 0.01;
    for (int gy = 0; gy < 6; ++gy) {
        if (gy >= grid) break;
        for (int gx = 0; gx < 6; ++gx) {
            if (gx >= grid) break;
            vec2 g = (vec2(float(gx), float(gy)) + 0.5) / float(grid);
            vec2 guv = vec2(0.5) + (g - 0.5) * area;
            float w = 1.0 - sampleCenterBias * 0.01 *
                      clamp(length(g - 0.5) * 1.6, 0.0, 1.0);
            vec4 s = fx_straight(fx_src(guv));
            vec4 r = fx_straight(textureLod(reference, guv, 0.0));
            r.rgb *= 1.0 + referenceExposure * 0.01;
            float rl = fx_luma(r.rgb);
            r.rgb = mix(vec3(rl), r.rgb, referenceSaturation * 0.01);
            srcMean += s.rgb * w; srcSq += s.rgb * s.rgb * w;
            refMean += r.rgb * w; refSq += r.rgb * r.rgb * w;
            float sl = clamp(fx_luma(s.rgb), 0.0, 1.0);
            float soft = max(zoneSoftness * 0.01, 0.02);
            float zSh = (1.0 - smoothstep(0.12, 0.12 + soft, sl)) * w;
            float zHi = smoothstep(0.68 - soft, 0.88, sl) * w;
            float zMid = max(1.0 - zSh / max(w, 0.001) -
                             zHi / max(w, 0.001), 0.0) * w;
            srcSh += s.rgb * zSh; refSh += r.rgb * zSh; wSh += zSh;
            srcMid += s.rgb * zMid; refMid += r.rgb * zMid;
            wMid += zMid;
            srcHi += s.rgb * zHi; refHi += r.rgb * zHi; wHi += zHi;
            wSum += w;
        }
    }
    srcMean /= wSum; refMean /= wSum;
    vec3 srcStd = sqrt(max(srcSq / wSum - srcMean * srcMean,
                           vec3(0.0004)));
    vec3 refStd = sqrt(max(refSq / wSum - refMean * refMean,
                           vec3(0.0004)));
    srcSh /= max(wSh, 0.001); refSh /= max(wSh, 0.001);
    srcMid /= max(wMid, 0.001); refMid /= max(wMid, 0.001);
    srcHi /= max(wHi, 0.001); refHi /= max(wHi, 0.001);
    float ts = 1.0 - temporalSmooth * 0.005;
    vec3 rgb = orig.rgb;
    int mode = int(floor(matchMode + 0.5));
    float lum0 = clamp(fx_luma(rgb), 0.0, 1.0);
    if (mode == 0 || mode == 1 || mode == 4) {
        vec3 spread = mode == 1 ? vec3(1.0) :
            clamp(refStd / srcStd, vec3(0.35), vec3(2.8));
        spread = mix(vec3(1.0), spread, contrastAmount * 0.01 * ts);
        vec3 matched = (rgb - srcMean) * spread + refMean;
        vec3 wb = clamp(refMean / max(srcMean, vec3(0.01)),
                        vec3(0.4), vec3(2.5));
        matched = mix(matched, rgb * wb, whiteBalanceAmount * 0.004);
        rgb = mix(rgb, matched, colorAmount * 0.01);
    }
    if (mode == 2 || mode == 4) {
        float soft = max(zoneSoftness * 0.01, 0.02);
        float zSh = 1.0 - smoothstep(0.12, 0.12 + soft, lum0);
        float zHi = smoothstep(0.68 - soft, 0.88, lum0);
        float zMid = clamp(1.0 - zSh - zHi, 0.0, 1.0);
        vec3 zoneShift = (refSh - srcSh) * zSh * shadowZoneAmount +
            (refMid - srcMid) * zMid * midtoneZoneAmount +
            (refHi - srcHi) * zHi * highlightZoneAmount;
        rgb += zoneShift * 0.01 * ts;
    }
    if (mode == 3 || mode == 4) {
        float bands = max(paletteBands, 2.0);
        float band = clamp(floor(lum0 * bands) / max(bands - 1.0, 1.0),
                           0.0, 1.0);
        vec3 palSrc = mix(srcSh, srcMid, smoothstep(0.0, 0.55, band));
        palSrc = mix(palSrc, srcHi, smoothstep(0.5, 1.0, band));
        vec3 palRef = mix(refSh, refMid, smoothstep(0.0, 0.55, band));
        palRef = mix(palRef, refHi, smoothstep(0.5, 1.0, band));
        float palW = paletteAmount * 0.01 *
            mix(1.0, 0.55, paletteSoftness * 0.01);
        rgb += (palRef - palSrc) * palW * ts;
    }
    float srcLum = fx_luma(srcMean); float refLum = fx_luma(refMean);
    rgb *= mix(1.0, clamp(refLum / max(srcLum, 0.01), 0.4, 2.5),
               lumaAmount * 0.006);
    float lum1 = clamp(fx_luma(rgb), 0.0, 1.0);
    float srcSat = length(srcMean - vec3(srcLum));
    float refSat = length(refMean - vec3(refLum));
    rgb = mix(vec3(lum1), rgb,
              mix(1.0, clamp(refSat / max(srcSat, 0.01), 0.3, 3.0),
                  saturationAmount * 0.008));
    rgb = mix(rgb, rgb + (refSh - srcSh),
              blackPointMatch * 0.004 * (1.0 - lum0));
    rgb = mix(rgb, rgb + (refHi - srcHi),
              whitePointMatch * 0.004 * lum0);
    if (skinProtect > 0.5) {
        vec3 hsv = fx_rgb2hsv(fx_srgb(max(orig.rgb, vec3(0.0))));
        float hueDeg = hsv.x * 360.0;
        float dh = abs(hueDeg - skinHueCenter);
        dh = min(dh, 360.0 - dh);
        float skinW = (1.0 - smoothstep(skinHueWidth * 0.5,
                                        skinHueWidth, dh)) *
                      smoothstep(0.08, 0.3, hsv.y) *
                      smoothstep(0.12, 0.4, hsv.z);
        rgb = mix(rgb, orig.rgb, skinW * skinAmount * 0.01);
    }
    rgb = mix(rgb, orig.rgb,
              highlightProtect * 0.01 * smoothstep(0.75, 1.0, lum0));
    rgb = mix(rgb, orig.rgb,
              shadowProtect * 0.01 * (1.0 - smoothstep(0.0, 0.25, lum0)));
    rgb = mix(rgb, vec3(matchCurve(clamp(fx_luma(rgb), 0.0, 1.0))) *
              rgb / max(fx_luma(rgb), 0.01), curveAmount * 0.01);
    rgb = mix(orig.rgb, rgb, strength * 0.01);
    if (glowAmount > 0.05) {
        float gl = smoothstep(glowThreshold * 0.01, 1.0,
                              clamp(fx_luma(rgb), 0.0, 1.0));
        rgb += rgb * gl * glowAmount * 0.004;
    }
    int view = int(floor(viewMode + 0.5));
    float alpha = orig.a;
    if (view == 1 || (view == 2 && uv.x > splitPosition * 0.01)) {
        vec4 ref = fx_straight(textureLod(reference, uv, 0.0));
        rgb = mix(orig.rgb, ref.rgb, referenceOpacity * 0.01);
        alpha = mix(orig.a, ref.a, referenceOpacity * 0.01);
    } else if (view == 3) {
        float bands = max(paletteBands, 2.0);
        float band = clamp(floor(uv.x * bands) / max(bands - 1.0, 1.0),
                           0.0, 1.0);
        vec3 palRef = mix(refSh, refMid, smoothstep(0.0, 0.55, band));
        palRef = mix(palRef, refHi, smoothstep(0.5, 1.0, band));
        vec3 palSrc = mix(srcSh, srcMid, smoothstep(0.0, 0.55, band));
        palSrc = mix(palSrc, srcHi, smoothstep(0.5, 1.0, band));
        rgb = uv.y < 0.5 ? palSrc : palRef;
        alpha = 1.0;
    } else if (view == 4) {
        rgb = abs(rgb - orig.rgb) * 3.0;
        alpha = 1.0;
    }
    rgb = cm_grade(rgb);
    rgb = cm_texture(uv, rgb);
    return cm_finish(orig, rgb, alpha);
}
""", None, ()),
    ],
    margin=0,
)


# ==========================================================================
# 3. AI Depth of Field
# ==========================================================================
plugin(
    slug="ai-depth-of-field", name="AI Depth of Field",
    category="BASKl Blur",
    summary=("Pseudo-depth depth of field with focus tracking point, "
             "shaped bokeh, highlight boost, foreground/background "
             "balance, depth view and cinematic finishing."),
    params=[
        E("viewMode", "View", ["Result", "Depth Map", "Focus Mask",
                               "Split Compare"], 0),
        E("depthSource", "Depth Source",
          ["Luma", "Blur Difference", "Radial", "Horizon", "Chroma",
           "Alpha", "Mixed"], 6),
        B("invertDepth", "Invert Depth", False),
        F("nearPoint", "Near Point (%)", 95, 0, 100),
        F("farPoint", "Far Point (%)", 5, 0, 100),
        F("depthContrast", "Depth Contrast (%)", 22, -100, 200),
        F("depthGamma", "Depth Gamma", 1.0, 0.2, 3.0),
        Curve("depthCurve", "Depth Curve"),
        F("curveAmount", "Curve Amount (%)", 0, 0, 100),
        Pt("focusPoint", "Focus Point", [0.5, 0.45]),
        B("focusFromPoint", "Focus From Point Depth", True),
        F("focusDistance", "Focus Distance (%)", 62, 0, 100),
        F("focusRange", "Focus Range (%)", 22, 1, 100),
        F("focusFalloff", "Focus Falloff", 1.5, 0.3, 4.0),
        F("blurAmount", "Blur Amount (px)", 34, 0, 160),
        F("foregroundBlur", "Foreground Blur (%)", 85, 0, 220),
        F("backgroundBlur", "Background Blur (%)", 110, 0, 220),
        E("bokehShape", "Bokeh Shape",
          ["Disc", "Hexagon", "Octagon", "Square", "Triangle",
           "Anamorphic"], 1),
        F("bokehRotation", "Bokeh Rotation (deg)", 0, -180, 180),
        F("bokehEdge", "Bokeh Edge Brightness (%)", 35, 0, 200),
        F("highlightBoost", "Highlight Boost (%)", 55, 0, 300),
        F("highlightThreshold", "Highlight Threshold (%)", 58, 0, 100),
        C("bokehTint", "Bokeh Tint", "#FFFFFF"),
        F("bokehTintAmount", "Bokeh Tint Amount (%)", 18, 0, 100),
        F("chromaticAmount", "Chromatic Fringe (px)", 2.5, 0, 30),
        F("edgeBleed", "Edge Bleed (%)", 30, 0, 100),
        F("depthSmooth", "Depth Smooth (%)", 40, 0, 100),
        B("animateFocus", "Animate Focus Pull", False),
        F("focusPullSpeed", "Focus Pull Speed (cycles/s)", 0.12, 0, 2),
        F("focusPullRange", "Focus Pull Range (%)", 26, 0, 90),
        F("focusPullPhase", "Focus Pull Phase (%)", 0, 0, 100),
        F("glowAmount", "Glow Amount (%)", 16, 0, 200),
        E("quality", "Quality", QUALITY, 2),
        F("splitPosition", "Split Position (%)", 50, 0, 100),
        Gradient("depthPalette", "Depth Palette"),
        F("paletteAmount", "Palette Amount (%)", 0, 0, 100),
    ] + grade_params() + texture_params(grain=6, vignette=16)
      + output_params(),
    preset_list=presets(
        ("Default", {}),
        ("Portrait Cream", {"blurAmount": 48, "backgroundBlur": 140,
                            "foregroundBlur": 55, "bokehShape": 1,
                            "highlightBoost": 85, "focusRange": 16}),
        ("Anamorphic Cinema", {"bokehShape": 5, "blurAmount": 40,
                               "chromaticAmount": 6, "contrast": 16,
                               "saturation": 108}),
        ("Miniature World", {"depthSource": 3, "focusRange": 10,
                             "blurAmount": 62, "saturation": 138,
                             "contrast": 20}),
        ("Macro Melt", {"blurAmount": 85, "focusRange": 8,
                        "foregroundBlur": 180, "bokehEdge": 70,
                        "highlightBoost": 120}),
        ("Night Bokeh", {"highlightBoost": 190,
                         "highlightThreshold": 38, "bokehTint": "#FFD9A0",
                         "bokehTintAmount": 45, "brightness": -6,
                         "blurAmount": 52}),
        ("Square Aperture", {"bokehShape": 3, "bokehRotation": 12,
                             "blurAmount": 44, "bokehEdge": 60}),
        ("Triangle Sparkle", {"bokehShape": 4, "highlightBoost": 150,
                              "bokehEdge": 85, "glowAmount": 40}),
        ("Focus Pull Loop", {"animateFocus": True,
                             "focusPullSpeed": 0.16,
                             "focusPullRange": 38, "blurAmount": 46}),
        ("Foreground Frame", {"focusDistance": 40,
                              "foregroundBlur": 190,
                              "backgroundBlur": 35, "blurAmount": 50}),
        ("Deep Focus Clean", {"blurAmount": 10, "focusRange": 55,
                              "highlightBoost": 10, "grainAmount": 2}),
        ("Dreamy Soft", {"blurAmount": 58, "glowAmount": 55,
                         "contrast": -12, "brightness": 5,
                         "bokehTintAmount": 30}),
        ("Depth Check", {"viewMode": 1, "depthContrast": 45}),
        ("Focus Mask Check", {"viewMode": 2}),
    ),
    passes=[
        (common_glsl("df") + """
vec4 df_bokeh(vec2 uv, float radius) {
    int taps = df_taps(quality);
    vec4 sum = vec4(0.0); float wSum = 0.0;
    int shape = int(floor(bokehShape + 0.5));
    float rot = radians(bokehRotation);
    for (int i = 0; i < 64; ++i) {
        if (i >= taps) break;
        float t = (float(i) + 0.5) / float(taps);
        float ang = float(i) * 2.39996323;
        vec2 dir = vec2(cos(ang), sin(ang));
        float r = radius * sqrt(t);
        if (shape == 1) r *= 0.86 + 0.14 * cos(6.0 * (ang + rot));
        else if (shape == 2) r *= 0.92 + 0.08 * cos(8.0 * (ang + rot));
        else if (shape == 3) r *= 0.78 + 0.22 *
            abs(cos(2.0 * (ang + rot)));
        else if (shape == 4) r *= 0.72 + 0.28 *
            cos(3.0 * (ang + rot));
        vec2 off = dir * r;
        if (shape == 5) off = vec2(off.x * 0.45, off.y * 1.5);
        vec4 s = fx_src(uv + fx_uv(off));
        float lum = clamp(fx_luma(s.rgb), 0.0, 1.0);
        float boost = 1.0 + smoothstep(highlightThreshold * 0.01, 1.0,
                                       lum) * highlightBoost * 0.02;
        float edgeW = 1.0 + bokehEdge * 0.01 * smoothstep(0.55, 1.0, t);
        float w = boost * edgeW;
        sum += s * w; wSum += w;
    }
    return sum / max(wSum, 1e-5);
}
vec4 aurea_main(vec2 uv) {
    return df_bokeh(uv, blurAmount);
}
""", 0.5, ()),
        (common_glsl("df") + """
vec4 aurea_main(vec2 uv) {
    return fx_blur_src(uv, blurAmount * 1.9, df_taps(quality));
}
""", 0.25, ()),
        (common_glsl("df") + """
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    vec4 bokeh = fx_straight(textureLod(fxa, uv, 0.0));
    vec4 wide = fx_straight(textureLod(fxb, uv, 0.0));
    float depth = df_depth(uv, orig, wide, depthSource, invertDepth,
                           nearPoint, farPoint, depthContrast,
                           depthGamma);
    depth = mix(depth, clamp(fx_luma(wide.rgb), 0.0, 1.0),
                depthSmooth * 0.004);
    depth = mix(depth, clamp(depthCurve(depth), 0.0, 1.0),
                curveAmount * 0.01);
    float focus = focusDistance * 0.01;
    if (focusFromPoint > 0.5) {
        vec4 fpOrig = fx_straight(fx_src(focusPoint));
        vec4 fpWide = fx_straight(textureLod(fxb, focusPoint, 0.0));
        focus = df_depth(focusPoint, fpOrig, fpWide, depthSource,
                         invertDepth, nearPoint, farPoint,
                         depthContrast, depthGamma);
    }
    if (animateFocus > 0.5) {
        float t = aurea.time.x * focusPullSpeed * 6.2831853 +
                  focusPullPhase * 0.0628319;
        focus = clamp(focus + sin(t) * focusPullRange * 0.005,
                      0.0, 1.0);
    }
    float range = max(focusRange * 0.01, 0.01);
    float cocRaw = clamp(abs(depth - focus) / range, 0.0, 1.6);
    float coc = pow(clamp(cocRaw, 0.0, 1.0), focusFalloff);
    float side = depth > focus ? foregroundBlur : backgroundBlur;
    coc = clamp(coc * side * 0.01, 0.0, 1.0);
    vec3 blurredRgb = mix(bokeh.rgb, wide.rgb,
                          clamp(cocRaw - 0.55, 0.0, 1.0));
    blurredRgb = mix(blurredRgb, bokehTint.rgb * fx_luma(blurredRgb),
                     bokehTintAmount * 0.01 * coc);
    if (chromaticAmount > 0.05) {
        vec2 dir = uv - vec2(0.5);
        vec2 off = fx_uv(dir * chromaticAmount * coc * 4.0);
        blurredRgb.r = fx_straight(textureLod(fxa, uv + off, 0.0)).r;
        blurredRgb.b = fx_straight(textureLod(fxa, uv - off, 0.0)).b;
    }
    float alpha = mix(orig.a, bokeh.a,
                      clamp(coc * (0.4 + edgeBleed * 0.006), 0.0, 1.0));
    vec3 rgb = mix(orig.rgb, blurredRgb, coc);
    rgb += wide.rgb * glowAmount * 0.004 * coc;
    int view = int(floor(viewMode + 0.5));
    if (view == 1) {
        rgb = mix(vec3(depth), depthPalette(depth).rgb,
                  paletteAmount * 0.01);
        alpha = 1.0;
    } else if (view == 2) {
        rgb = mix(vec3(0.08), vec3(0.2, 1.0, 0.45), 1.0 - coc);
        alpha = 1.0;
    } else if (view == 3 && uv.x > splitPosition * 0.01) {
        rgb = orig.rgb; alpha = orig.a;
    }
    rgb = df_grade(rgb);
    rgb = df_texture(uv, rgb);
    return df_finish(orig, rgb, alpha);
}
""", None, ("fxa", "fxb")),
    ],
    margin=320,
)


# ==========================================================================
# 4. Diffusae
# ==========================================================================
plugin(
    slug="diffusae", name="Diffusae", category="BASKl Glow",
    summary=("Dreamy optical diffusion: soft-focus bloom, halation, "
             "highlight rolloff, colour bleed, breathing animation, "
             "grain and vignette for a glowing film look."),
    params=[
        E("diffusionMode", "Diffusion Mode",
          ["Soft Focus", "Bloom", "Halation", "Mist", "Dream",
           "Pro Mist + Halation"], 5),
        F("diffusionAmount", "Diffusion Amount (%)", 72, 0, 200),
        F("diffusionRadius", "Diffusion Radius (px)", 42, 0, 220),
        F("diffusionThreshold", "Diffusion Threshold (%)", 38, 0, 100),
        F("diffusionSoftness", "Threshold Softness (%)", 55, 1, 100),
        C("diffusionTint", "Diffusion Tint", "#FFF1E0"),
        F("diffusionTintAmount", "Tint Amount (%)", 32, 0, 100),
        F("halationAmount", "Halation Amount (%)", 48, 0, 200),
        F("halationRadius", "Halation Radius (px)", 58, 0, 240),
        F("halationThreshold", "Halation Threshold (%)", 52, 0, 100),
        C("halationTint", "Halation Tint", "#FF7A33"),
        F("halationSaturation", "Halation Saturation (%)", 110, 0, 250),
        F("softFocusAmount", "Soft Focus (%)", 34, 0, 100),
        F("detailRestore", "Detail Restore (%)", 28, 0, 100),
        F("highlightRolloff", "Highlight Rolloff (%)", 42, 0, 100),
        F("shadowLift", "Shadow Lift (%)", 10, 0, 100),
        F("colorBleed", "Colour Bleed (%)", 36, 0, 150),
        F("bleedRadius", "Bleed Radius (px)", 26, 0, 160),
        F("chromaticAmount", "Chromatic Fringe (px)", 1.8, 0, 24),
        F("mistAmount", "Mist Amount (%)", 18, 0, 100),
        C("mistColor", "Mist Colour", "#DCE8F2"),
        F("mistHeight", "Mist Height (%)", 45, 0, 100),
        B("animateBreathing", "Animate Breathing", False),
        F("breathingSpeed", "Breathing Speed (cycles/s)", 0.14, 0, 2),
        F("breathingAmount", "Breathing Amount (%)", 18, 0, 80),
        F("breathingPhase", "Breathing Phase (%)", 0, 0, 100),
        F("flickerAmount", "Glow Flicker (%)", 0, 0, 60),
        F("flickerSpeed", "Flicker Speed (x)", 1.0, 0, 6),
        E("glowBlend", "Glow Blend",
          ["Screen", "Add", "Soft Light", "Overlay", "Lighten"], 0),
        F("coreProtection", "Core Protection (%)", 30, 0, 100),
        F("skinGlowProtect", "Skin Glow Protection (%)", 35, 0, 100),
        E("quality", "Quality", QUALITY, 2),
        Curve("diffusionCurve", "Diffusion Curve"),
        F("curveAmount", "Curve Amount (%)", 0, 0, 100),
        F("splitPosition", "Split Position (%)", 50, 0, 100),
        B("splitCompare", "Split Compare", False),
    ] + grade_params() + texture_params(grain=9, vignette=18)
      + output_params(),
    preset_list=presets(
        ("Default", {}),
        ("Pro Mist 1/4", {"diffusionMode": 0, "diffusionAmount": 42,
                          "softFocusAmount": 22, "detailRestore": 45,
                          "halationAmount": 12}),
        ("Pro Mist 1", {"diffusionMode": 0, "diffusionAmount": 95,
                        "softFocusAmount": 55, "detailRestore": 15,
                        "highlightRolloff": 60}),
        ("Dream Sequence", {"diffusionMode": 4, "diffusionAmount": 130,
                            "diffusionRadius": 85, "mistAmount": 42,
                            "animateBreathing": True,
                            "brightness": 6, "contrast": -14}),
        ("Golden Halation", {"diffusionMode": 2, "halationAmount": 110,
                             "halationTint": "#FF8A2A",
                             "diffusionTint": "#FFE0B8",
                             "temperature": 16}),
        ("Red Film Halation", {"diffusionMode": 2, "halationAmount": 95,
                               "halationTint": "#E8321E",
                               "halationSaturation": 150,
                               "contrast": 14}),
        ("Morning Mist", {"diffusionMode": 3, "mistAmount": 58,
                          "mistColor": "#EAF2F8", "diffusionAmount": 55,
                          "brightness": 7, "saturation": 86}),
        ("Neon Bloom", {"diffusionMode": 1, "diffusionAmount": 120,
                        "diffusionThreshold": 25, "glowBlend": 1,
                        "saturation": 132, "contrast": 18}),
        ("Bridal Glow", {"diffusionAmount": 68, "skinGlowProtect": 70,
                         "diffusionTint": "#FFF4EA", "brightness": 5,
                         "contrast": -10, "softFocusAmount": 38}),
        ("Vintage Soft", {"diffusionAmount": 80, "shadowLift": 28,
                          "grainAmount": 26, "vignetteAmount": 34,
                          "saturation": 82, "temperature": 10}),
        ("Underwater Glow", {"diffusionTint": "#BDEFF2",
                             "mistColor": "#9FD4DE", "mistAmount": 48,
                             "temperature": -26, "diffusionAmount": 85}),
        ("Candle Glow", {"diffusionTint": "#FFC38A",
                         "halationAmount": 80, "flickerAmount": 22,
                         "animateBreathing": True,
                         "breathingSpeed": 0.5, "brightness": -4}),
        ("Clean Diffusion", {"diffusionAmount": 38,
                             "detailRestore": 70, "grainAmount": 3,
                             "halationAmount": 18, "coreProtection": 60}),
        ("Split Check", {"splitCompare": True, "splitPosition": 50}),
    ),
    passes=[
        (common_glsl("du") + """
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_src(uv);
    vec4 bright = fx_bright(src, diffusionThreshold * 0.01,
                            diffusionSoftness * 0.01);
    vec4 blurred = fx_blur_src(uv, diffusionRadius, du_taps(quality));
    return mix(blurred, bright, 0.55);
}
""", 0.25, ()),
        (common_glsl("du") + """
vec4 aurea_main(vec2 uv) {
    vec4 bright = fx_bright(fx_src(uv), halationThreshold * 0.01, 0.3);
    return bright;
}
""", 0.25, ()),
        (common_glsl("du") + """
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    vec4 diffTex = fx_straight(textureLod(fxa, uv, 0.0));
    vec4 haloRaw = fx_blur_tex(fxb, uv, halationRadius, 28);
    vec4 haloTex = fx_straight(haloRaw);
    float breathe = 1.0;
    if (animateBreathing > 0.5) {
        float t = aurea.time.x * breathingSpeed * 6.2831853 +
                  breathingPhase * 0.0628319;
        breathe = 1.0 + sin(t) * breathingAmount * 0.01;
    }
    float flicker = 1.0 + flickerAmount * 0.01 *
        (fx_hash(vec2(floor(aurea.time.y * flickerSpeed),
                      float(seed))) - 0.5);
    int mode = int(floor(diffusionMode + 0.5));
    float modeDiff = mode == 2 ? 0.35 : (mode == 3 ? 0.6 :
                     (mode == 4 ? 1.25 : 1.0));
    float modeHalo = mode == 0 ? 0.3 : (mode == 1 ? 0.55 :
                     (mode == 3 ? 0.4 : 1.0));
    float lum = clamp(fx_luma(orig.rgb), 0.0, 1.0);
    float curveW = mix(1.0, clamp(diffusionCurve(lum), 0.0, 1.0) * 1.6,
                       curveAmount * 0.01);
    vec3 diffRgb = mix(diffTex.rgb,
                       diffusionTint.rgb * fx_luma(diffTex.rgb),
                       diffusionTintAmount * 0.01);
    float diffW = clamp(diffusionAmount * 0.01 * modeDiff * breathe *
                        flicker * curveW, 0.0, 1.6);
    int gb = int(floor(glowBlend + 0.5));
    float gbMode = gb == 1 ? 1.0 : (gb == 2 ? 5.0 :
                   (gb == 3 ? 4.0 : (gb == 4 ? 8.0 : 3.0)));
    vec3 rgb = mix(orig.rgb,
                   fx_blend(orig.rgb, diffRgb * 1.35, gbMode),
                   clamp(diffW * 0.55, 0.0, 1.0));
    rgb = mix(rgb, diffRgb, softFocusAmount * 0.006 * modeDiff);
    vec3 detail = orig.rgb - diffTex.rgb;
    rgb += detail * detailRestore * 0.01;
    vec3 haloRgb = mix(vec3(fx_luma(haloTex.rgb)), haloTex.rgb,
                       halationSaturation * 0.01);
    haloRgb = mix(haloRgb, halationTint.rgb * fx_luma(haloTex.rgb),
                  0.55);
    float skinW = 0.0;
    if (skinGlowProtect > 0.5) {
        vec3 hsv = fx_rgb2hsv(fx_srgb(max(orig.rgb, vec3(0.0))));
        float dh = abs(hsv.x * 360.0 - 28.0);
        dh = min(dh, 360.0 - dh);
        skinW = (1.0 - smoothstep(17.0, 40.0, dh)) *
                smoothstep(0.08, 0.3, hsv.y);
    }
    rgb += haloRgb * halationAmount * 0.008 * modeHalo * breathe *
           (1.0 - skinW * skinGlowProtect * 0.008);
    vec4 bleedTex = fx_blur_tex(fxa, uv, bleedRadius, 20);
    rgb = mix(rgb, fx_straight(bleedTex).rgb,
              clamp(colorBleed * 0.004 * lum, 0.0, 0.8));
    if (chromaticAmount > 0.05) {
        vec2 dir = uv - vec2(0.5);
        vec2 off = fx_uv(dir * chromaticAmount * 3.0);
        rgb.r = mix(rgb.r,
                    fx_straight(textureLod(fxa, uv + off, 0.0)).r, 0.5);
        rgb.b = mix(rgb.b,
                    fx_straight(textureLod(fxa, uv - off, 0.0)).b, 0.5);
    }
    float mistW = mistAmount * 0.01 *
        (mode == 3 ? 1.3 : 0.7) *
        smoothstep(1.0, mistHeight * 0.01, uv.y) *
        (1.0 - lum * 0.55);
    rgb = mix(rgb, mistColor.rgb, clamp(mistW, 0.0, 0.85));
    rgb = mix(rgb, orig.rgb,
              coreProtection * 0.01 * smoothstep(0.72, 1.0, lum));
    float roll = highlightRolloff * 0.01;
    rgb = rgb / (1.0 + max(rgb - vec3(0.72), vec3(0.0)) * roll * 1.6);
    rgb += vec3(shadowLift * 0.0012) * (1.0 - lum);
    if (splitCompare > 0.5 && uv.x > splitPosition * 0.01) {
        rgb = orig.rgb;
    }
    rgb = du_grade(rgb);
    rgb = du_texture(uv, rgb);
    return du_finish(orig, rgb, orig.a);
}
""", None, ("fxa", "fxb")),
    ],
    margin=280,
)


# ==========================================================================
# 5. Quick Matte
# ==========================================================================
plugin(
    slug="quick-matte", name="Quick Matte", category="BASKl Keying",
    summary=("Fast chroma, luma and colour-distance matte with spill "
             "suppression, edge choke and blur, light wrap, despill "
             "colour correction and matte/result/split views."),
    params=[
        E("keyMode", "Key Mode",
          ["Chroma Colour", "Green Screen", "Blue Screen", "Luma",
           "Alpha", "Hue Range"], 1),
        C("keyColor", "Key Colour", "#00B140"),
        F("tolerance", "Tolerance (%)", 34, 0, 100),
        F("softness", "Softness (%)", 22, 0, 100),
        F("edgeContrast", "Edge Contrast (%)", 115, 20, 300),
        F("blackClip", "Black Clip (%)", 5, 0, 60),
        F("whiteClip", "White Clip (%)", 94, 40, 100),
        B("invertMatte", "Invert Matte", False),
        F("hueCenter", "Hue Centre (deg)", 120, 0, 360),
        F("hueWidth", "Hue Width (deg)", 70, 4, 240),
        F("minSaturation", "Minimum Saturation (%)", 18, 0, 100),
        F("minBrightness", "Minimum Brightness (%)", 8, 0, 100),
        F("spillAmount", "Spill Suppression (%)", 78, 0, 150),
        F("spillDesaturate", "Spill Desaturate (%)", 32, 0, 100),
        F("spillHueShift", "Spill Hue Shift (deg)", 0, -90, 90),
        C("spillReplaceColor", "Spill Replace Colour", "#3A4A3A"),
        F("spillReplaceAmount", "Spill Replace (%)", 0, 0, 100),
        F("chokeAmount", "Matte Choke (px)", 1.2, -24, 24),
        F("matteBlur", "Matte Blur (px)", 1.6, 0, 32),
        F("edgeGrow", "Edge Grow (px)", 0, -16, 16),
        F("edgeFeather", "Edge Feather (%)", 30, 0, 100),
        E("viewMode", "View",
          ["Result", "Matte", "Result on Colour", "Spill Map",
           "Split Compare"], 0),
        C("bgColor", "Background Colour", "#20242E"),
        F("bgGradient", "Background Gradient (%)", 22, 0, 100),
        F("fgSaturation", "Foreground Saturation (%)", 102, 0, 220),
        F("fgBrightness", "Foreground Brightness (%)", 100, 0, 220),
        F("fgContrast", "Foreground Contrast (%)", 4, -60, 120),
        F("edgeWrap", "Edge Light Wrap (%)", 24, 0, 150),
        C("edgeColor", "Edge Wrap Colour", "#DCE9F5"),
        F("edgeWrapWidth", "Wrap Width (px)", 9, 1, 60),
        F("shadowAmount", "Contact Shadow (%)", 0, 0, 100),
        F("shadowOffsetX", "Shadow Offset X (px)", 10, -90, 90),
        F("shadowOffsetY", "Shadow Offset Y (px)", 16, -90, 90),
        F("shadowBlur", "Shadow Blur (px)", 14, 0, 80),
        C("shadowColor", "Shadow Colour", "#0A0C10"),
        E("quality", "Quality", QUALITY, 2),
        F("splitPosition", "Split Position (%)", 50, 0, 100),
        F("matteGamma", "Matte Gamma", 1.0, 0.3, 3.0),
        B("premultiplyOutput", "Premultiply Output", False),
    ] + grade_params() + texture_params(grain=3, vignette=6)
      + output_params(),
    preset_list=presets(
        ("Default", {}),
        ("Green Screen Studio", {"keyMode": 1, "keyColor": "#00B140",
                                 "tolerance": 38, "spillAmount": 92,
                                 "edgeWrap": 32}),
        ("Blue Screen Studio", {"keyMode": 2, "keyColor": "#0047BB",
                                "hueCenter": 218, "tolerance": 38,
                                "spillAmount": 92}),
        ("Tight Hair Edge", {"tolerance": 26, "softness": 34,
                             "chokeAmount": 0.4, "matteBlur": 2.6,
                             "whiteClip": 88, "edgeFeather": 55}),
        ("Hard Edge Product", {"tolerance": 44, "softness": 8,
                               "edgeContrast": 165, "chokeAmount": 2.4,
                               "matteBlur": 0.6, "blackClip": 12}),
        ("Luma Key Dark", {"keyMode": 3, "keyColor": "#000000",
                           "tolerance": 28, "softness": 30,
                           "invertMatte": False}),
        ("Luma Key Bright", {"keyMode": 3, "keyColor": "#FFFFFF",
                             "tolerance": 30, "softness": 28}),
        ("Hue Range Key", {"keyMode": 5, "hueCenter": 120,
                           "hueWidth": 86, "minSaturation": 24}),
        ("Matte Check", {"viewMode": 1, "edgeContrast": 130}),
        ("Spill Check", {"viewMode": 3, "spillAmount": 60}),
        ("On Dark Background", {"viewMode": 2, "bgColor": "#10131A",
                                "bgGradient": 35, "edgeWrap": 40,
                                "shadowAmount": 45}),
        ("On Bright Background", {"viewMode": 2, "bgColor": "#E8EDF2",
                                  "edgeColor": "#FFFFFF",
                                  "edgeWrap": 55, "fgBrightness": 104}),
        ("Contact Shadow Comp", {"viewMode": 2, "shadowAmount": 70,
                                 "shadowBlur": 22,
                                 "shadowOffsetY": 24}),
        ("Split Check", {"viewMode": 4, "splitPosition": 50}),
    ),
    passes=[
        (common_glsl("qm") + """
vec2 qm_chroma(vec3 srgb) {
    return vec2(dot(srgb, vec3(-0.1687, -0.3313, 0.5)),
                dot(srgb, vec3(0.5, -0.4187, -0.0813)));
}
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_straight(fx_src(uv));
    vec3 srgb = fx_srgb(src.rgb);
    vec3 keySrgb = fx_srgb(keyColor.rgb);
    int mode = int(floor(keyMode + 0.5));
    float dist = 0.0;
    if (mode == 1) {
        dist = clamp(0.5 - (srgb.g - max(srgb.r, srgb.b)) * 1.7,
                     0.0, 1.0);
    } else if (mode == 2) {
        dist = clamp(0.5 - (srgb.b - max(srgb.r, srgb.g)) * 1.7,
                     0.0, 1.0);
    } else if (mode == 3) {
        dist = abs(fx_luma(src.rgb) - fx_luma(keyColor.rgb));
    } else if (mode == 4) {
        dist = src.a;
    } else if (mode == 5) {
        vec3 hsv = fx_rgb2hsv(srgb);
        float dh = abs(hsv.x * 360.0 - hueCenter);
        dh = min(dh, 360.0 - dh);
        float hueW = 1.0 - smoothstep(hueWidth * 0.5, hueWidth, dh);
        float satW = smoothstep(minSaturation * 0.01,
                                minSaturation * 0.01 + 0.25, hsv.y);
        float valW = smoothstep(minBrightness * 0.01,
                                minBrightness * 0.01 + 0.25, hsv.z);
        dist = clamp(1.0 - hueW * satW * valW, 0.0, 1.0);
    } else {
        vec3 hsv = fx_rgb2hsv(srgb);
        float satGate = smoothstep(minSaturation * 0.005,
                                   minSaturation * 0.01 + 0.2, hsv.y);
        dist = clamp(length(qm_chroma(srgb) - qm_chroma(keySrgb)) *
                     1.9 + (1.0 - satGate) * 0.35, 0.0, 1.0);
    }
    float tol = tolerance * 0.01;
    float soft = max(softness * 0.01, 0.001);
    float matte = smoothstep(tol - soft, tol + soft, dist);
    matte = pow(clamp(matte, 0.0, 1.0), edgeContrast * 0.01);
    matte = pow(matte, max(matteGamma, 0.05));
    float lo = blackClip * 0.01;
    float hi = max(whiteClip * 0.01, lo + 0.01);
    matte = clamp((matte - lo) / (hi - lo), 0.0, 1.0);
    if (invertMatte > 0.5) matte = 1.0 - matte;
    matte *= src.a;
    matte = clamp(matte + (fx_hash(fx_px(uv) + float(seed)) - 0.5) *
                  0.004, 0.0, 1.0);
    vec3 rgb = src.rgb;
    float spillW = spillAmount * 0.01 * (1.0 - matte * 0.5);
    float spillMap = 0.0;
    bool greenKey = mode == 1 || mode == 5 ||
        (mode == 0 && keySrgb.g > keySrgb.b && keySrgb.g > keySrgb.r);
    bool blueKey = mode == 2 ||
        (mode == 0 && keySrgb.b > keySrgb.r && !greenKey);
    if (greenKey) {
        float cap = max(rgb.r, rgb.b);
        spillMap = clamp(rgb.g - cap, 0.0, 1.0);
        rgb.g = mix(rgb.g, min(rgb.g, cap * 1.04), clamp(spillW, 0.0, 1.0));
    } else if (blueKey) {
        float cap = max(rgb.r, rgb.g);
        spillMap = clamp(rgb.b - cap, 0.0, 1.0);
        rgb.b = mix(rgb.b, min(rgb.b, cap * 1.04), clamp(spillW, 0.0, 1.0));
    } else if (mode == 0) {
        float cap = max(rgb.g, rgb.b);
        spillMap = clamp(rgb.r - cap, 0.0, 1.0);
        rgb.r = mix(rgb.r, min(rgb.r, cap * 1.04), clamp(spillW, 0.0, 1.0));
    }
    if (abs(spillHueShift) > 0.01) {
        vec3 hsv = fx_rgb2hsv(fx_srgb(max(rgb, vec3(0.0))));
        hsv.x = fract(hsv.x + spillHueShift / 360.0 *
                      clamp(spillMap * 3.0, 0.0, 1.0));
        rgb = fx_lin(fx_hsv2rgb(hsv));
    }
    rgb = mix(rgb, spillReplaceColor.rgb,
              clamp(spillMap * spillReplaceAmount * 0.03, 0.0, 0.9));
    float lum = fx_luma(rgb);
    rgb = mix(rgb, vec3(lum),
              clamp(spillDesaturate * 0.01 * (1.0 - matte), 0.0, 1.0));
    rgb = mix(vec3(fx_luma(rgb)), rgb, fgSaturation * 0.01);
    rgb = (rgb - 0.18) * (1.0 + fgContrast * 0.01) + 0.18;
    rgb *= fgBrightness * 0.01;
    return vec4(max(rgb, vec3(0.0)), matte);
}
""", None, ()),
        (common_glsl("qm") + """
float qm_matte_at(vec2 uv, vec2 offPx) {
    return textureLod(fxa, uv + fx_uv(offPx), 0.0).a;
}
vec4 aurea_main(vec2 uv) {
    vec4 keyed = textureLod(fxa, uv, 0.0);
    vec4 orig = fx_straight(fx_src(uv));
    float matte = keyed.a;
    float morph = chokeAmount + edgeGrow;
    if (abs(morph) > 0.05) {
        float acc = morph > 0.0 ? 1.0 : 0.0;
        int dirs = quality < 0.5 ? 4 : 8;
        for (int i = 0; i < 8; ++i) {
            if (i >= dirs) break;
            float ang = float(i) * AUREA_PI * 2.0 / float(dirs);
            float a = qm_matte_at(uv, vec2(cos(ang), sin(ang)) *
                                  abs(morph));
            acc = morph > 0.0 ? min(acc, a) : max(acc, a);
        }
        matte = mix(matte, acc, clamp(abs(morph) / 3.0, 0.0, 1.0));
    }
    if (matteBlur > 0.05) {
        float blurred = fx_blur_tex(fxa, uv, matteBlur,
                                    qm_taps(quality)).a;
        matte = mix(matte, blurred,
                    0.45 + edgeFeather * 0.005);
    }
    matte = clamp(matte, 0.0, 1.0);
    vec3 rgb = keyed.rgb;
    float edgeBand = matte * (1.0 - matte) * 4.0;
    float wrapBlur = fx_blur_tex(fxa, uv, edgeWrapWidth, 16).a;
    float wrapW = clamp(edgeBand * 0.7 + (1.0 - wrapBlur) * matte,
                        0.0, 1.0);
    rgb = mix(rgb, edgeColor.rgb,
              clamp(wrapW * edgeWrap * 0.01, 0.0, 1.0));
    int view = int(floor(viewMode + 0.5));
    float alpha = matte;
    if (view == 1) {
        rgb = vec3(matte); alpha = 1.0;
    } else if (view == 2) {
        vec3 bg = bgColor.rgb *
            (1.0 + bgGradient * 0.01 * (0.5 - uv.y));
        if (shadowAmount > 0.05) {
            vec2 shUv = uv - fx_uv(vec2(shadowOffsetX, shadowOffsetY));
            float sh = fx_blur_tex(fxa, shUv, shadowBlur, 20).a;
            bg = mix(bg, shadowColor.rgb,
                     clamp(sh * shadowAmount * 0.01 *
                           (1.0 - matte), 0.0, 0.95));
        }
        rgb = mix(bg, rgb, matte); alpha = 1.0;
    } else if (view == 3) {
        vec3 keySrgb = fx_srgb(keyColor.rgb);
        float spill = clamp(length(fx_srgb(orig.rgb) - keySrgb) *
                            -1.0 + 0.85, 0.0, 1.0);
        rgb = mix(orig.rgb * 0.35, vec3(1.0, 0.25, 0.1),
                  spill * (1.0 - matte));
        alpha = 1.0;
    } else if (view == 4 && uv.x > splitPosition * 0.01) {
        rgb = orig.rgb; alpha = orig.a;
    }
    if (premultiplyOutput > 0.5 && view == 0) rgb *= matte;
    rgb = qm_grade(rgb);
    rgb = qm_texture(uv, rgb);
    return qm_finish(orig, rgb, alpha);
}
""", None, ("fxa",)),
    ],
    margin=96,
)


# ==========================================================================
# 6. Concept Buddy
# ==========================================================================
plugin(
    slug="concept-buddy", name="Concept Buddy", category="BASKl Stylize",
    summary=("Concept-art grade: palette remap through a gradient, "
             "painterly smoothing, edge line work, paper texture, "
             "brush strokes, atmosphere and vignette."),
    params=[
        E("styleMode", "Style Mode",
          ["Concept Paint", "Palette Remap", "Ink + Wash", "Poster",
           "Matte Painting", "Sketch Colour"], 0),
        Gradient("paletteGradient", "Palette Gradient"),
        F("paletteAmount", "Palette Amount (%)", 62, 0, 100),
        F("paletteBands", "Palette Bands", 9, 2, 24),
        F("bandSoftness", "Band Softness (%)", 42, 1, 100),
        F("paletteShift", "Palette Shift (%)", 0, -100, 100),
        C("shadowColor", "Shadow Colour", "#1E2A3A"),
        C("midtoneColor", "Midtone Colour", "#7A8CA3"),
        C("highlightColor", "Highlight Colour", "#F2E3C2"),
        F("triToneAmount", "Tri-Tone Amount (%)", 34, 0, 100),
        F("painterlyAmount", "Painterly Amount (%)", 58, 0, 100),
        F("brushSize", "Brush Size (px)", 14, 2, 80),
        F("brushDetail", "Brush Detail (%)", 46, 0, 100),
        A("brushAngle", "Brush Angle", -18),
        F("brushStretch", "Brush Stretch (%)", 165, 50, 400),
        F("edgeAmount", "Edge Line Amount (%)", 42, 0, 150),
        C("edgeColor", "Edge Line Colour", "#14181F"),
        F("edgeWidth", "Edge Width (px)", 2.2, 0.5, 14),
        F("edgeThreshold", "Edge Threshold (%)", 16, 0, 90),
        F("hatchAmount", "Hatching Amount (%)", 14, 0, 100),
        F("hatchSpacing", "Hatch Spacing (px)", 9, 3, 40),
        A("hatchAngle", "Hatch Angle", 38),
        F("paperAmount", "Paper Texture (%)", 30, 0, 100),
        F("paperScale", "Paper Scale (px)", 3.2, 0.8, 16),
        C("paperColor", "Paper Colour", "#EFE6D4"),
        F("washAmount", "Wash Bleed (%)", 26, 0, 100),
        F("washRadius", "Wash Radius (px)", 30, 0, 140),
        F("atmosphereAmount", "Atmosphere (%)", 20, 0, 100),
        C("atmosphereColor", "Atmosphere Colour", "#B9C9D8"),
        F("glowAmount", "Glow Amount (%)", 18, 0, 180),
        F("glowThreshold", "Glow Threshold (%)", 58, 0, 100),
        B("animateBrush", "Animate Brush Shimmer", False),
        F("shimmerSpeed", "Shimmer Speed (x)", 0.6, 0, 4),
        F("shimmerAmount", "Shimmer Amount (%)", 16, 0, 80),
        E("quality", "Quality", QUALITY, 2),
        F("splitPosition", "Split Position (%)", 50, 0, 100),
        B("splitCompare", "Split Compare", False),
    ] + grade_params(saturation=108) + texture_params(grain=10, vignette=20)
      + output_params(),
    preset_list=presets(
        ("Default", {}),
        ("Matte Painting Epic", {"styleMode": 4, "paletteAmount": 48,
                                 "atmosphereAmount": 42,
                                 "painterlyAmount": 66,
                                 "edgeAmount": 22, "contrast": 18}),
        ("Ink and Wash", {"styleMode": 2, "edgeAmount": 95,
                          "hatchAmount": 55, "paletteAmount": 30,
                          "saturation": 55, "paperAmount": 52}),
        ("Poster Pop", {"styleMode": 3, "paletteBands": 5,
                        "bandSoftness": 12, "edgeAmount": 70,
                        "saturation": 142, "contrast": 26}),
        ("Sketch Colour", {"styleMode": 5, "edgeAmount": 85,
                           "hatchAmount": 42, "paperAmount": 64,
                           "painterlyAmount": 35, "saturation": 78}),
        ("Golden Concept", {"highlightColor": "#FFD9A0",
                            "shadowColor": "#2A1E33",
                            "triToneAmount": 58, "temperature": 18,
                            "glowAmount": 42}),
        ("Cold Blue Concept", {"shadowColor": "#0E1E33",
                               "midtoneColor": "#4A6B8A",
                               "highlightColor": "#D8ECF5",
                               "temperature": -22, "atmosphereAmount": 38}),
        ("Oil Paint Thick", {"brushSize": 26, "brushStretch": 230,
                             "painterlyAmount": 88, "brushDetail": 25,
                             "edgeAmount": 18}),
        ("Watercolour Wash", {"washAmount": 68, "washRadius": 55,
                              "paperAmount": 58, "edgeAmount": 30,
                              "saturation": 92, "brightness": 6}),
        ("Graphic Novel", {"edgeAmount": 110, "edgeWidth": 3.4,
                           "paletteBands": 6, "hatchAmount": 48,
                           "contrast": 30, "saturation": 125}),
        ("Soft Storybook", {"painterlyAmount": 72, "edgeAmount": 24,
                            "paperAmount": 44, "brightness": 7,
                            "contrast": -12, "saturation": 96}),
        ("Dark Fantasy", {"shadowColor": "#0B0F16",
                          "midtoneColor": "#3D4A42",
                          "highlightColor": "#C9B98A",
                          "vignetteAmount": 46, "contrast": 28,
                          "saturation": 84}),
        ("Shimmering Paint", {"animateBrush": True,
                              "shimmerAmount": 34, "glowAmount": 36,
                              "painterlyAmount": 64}),
        ("Split Check", {"splitCompare": True, "splitPosition": 50}),
    ),
    passes=[
        (common_glsl("cb") + """
vec4 aurea_main(vec2 uv) {
    vec2 dir = fx_dir(brushAngle);
    vec2 perp = vec2(-dir.y, dir.x);
    vec4 sum = vec4(0.0); float wSum = 0.0;
    int taps = cb_taps(quality);
    for (int i = 0; i < 64; ++i) {
        if (i >= taps) break;
        float t = (float(i) + 0.5) / float(taps);
        float ang = float(i) * 2.39996323;
        vec2 disc = vec2(cos(ang), sin(ang)) * sqrt(t);
        vec2 off = (dir * disc.x * brushStretch * 0.01 +
                    perp * disc.y) * brushSize;
        float w = exp(-2.0 * t);
        sum += fx_src(uv + fx_uv(off)) * w; wSum += w;
    }
    vec4 wide = fx_blur_src(uv, washRadius, 20);
    return mix(sum / max(wSum, 1e-5), wide, washAmount * 0.005);
}
""", 0.5, ()),
        (common_glsl("cb") + """
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    vec4 paint = fx_straight(textureLod(fxa, uv, 0.0));
    int mode = int(floor(styleMode + 0.5));
    float modePaint = mode == 1 ? 0.45 : (mode == 5 ? 0.65 : 1.0);
    vec3 rgb = mix(orig.rgb, paint.rgb,
                   clamp(painterlyAmount * 0.01 * modePaint, 0.0, 1.0));
    vec3 detail = orig.rgb - paint.rgb;
    rgb += detail * brushDetail * 0.008;
    float lum = clamp(fx_luma(rgb), 0.0, 1.0);
    float bands = max(paletteBands, 2.0);
    float banded = floor(lum * bands) / max(bands - 1.0, 1.0);
    float bandLum = mix(banded, lum, bandSoftness * 0.01);
    bandLum = clamp(bandLum + paletteShift * 0.01, 0.0, 1.0);
    vec3 pal = paletteGradient(bandLum).rgb;
    float palW = paletteAmount * 0.01 * (mode == 1 ? 1.25 : 0.8);
    rgb = mix(rgb, pal * (0.35 + lum * 1.1), clamp(palW, 0.0, 1.0));
    vec3 tri = mix(shadowColor.rgb, midtoneColor.rgb,
                   smoothstep(0.05, 0.55, bandLum));
    tri = mix(tri, highlightColor.rgb,
              smoothstep(0.5, 0.98, bandLum));
    rgb = mix(rgb, tri * (0.4 + lum), triToneAmount * 0.01);
    float e = max(edgeWidth, 0.5);
    float lumL = fx_luma(fx_straight(fx_src(
        uv + fx_uv(vec2(-e, 0.0)))).rgb);
    float lumR = fx_luma(fx_straight(fx_src(
        uv + fx_uv(vec2(e, 0.0)))).rgb);
    float lumU = fx_luma(fx_straight(fx_src(
        uv + fx_uv(vec2(0.0, -e)))).rgb);
    float lumD = fx_luma(fx_straight(fx_src(
        uv + fx_uv(vec2(0.0, e)))).rgb);
    float edge = clamp(length(vec2(lumR - lumL, lumD - lumU)) * 3.2,
                       0.0, 1.0);
    edge = smoothstep(edgeThreshold * 0.01,
                      edgeThreshold * 0.01 + 0.3, edge);
    float modeEdge = mode == 2 || mode == 5 ? 1.35 : 1.0;
    rgb = mix(rgb, edgeColor.rgb,
              clamp(edge * edgeAmount * 0.01 * modeEdge, 0.0, 1.0));
    vec2 hp = fx_rot(fx_px(uv), hatchAngle);
    float hatchLine = smoothstep(0.72, 0.95,
        sin(hp.x / max(hatchSpacing, 1.0) * 6.2831853) * 0.5 + 0.5);
    float hatchW = hatchLine * (1.0 - lum) * hatchAmount * 0.01;
    rgb = mix(rgb, edgeColor.rgb, clamp(hatchW, 0.0, 0.9));
    float paperN = fx_fbm(fx_px(uv) / max(paperScale, 0.4) +
                          float(seed) * 0.13, 4);
    float paperW = paperAmount * 0.01 *
        (0.35 + 0.65 * (1.0 - lum));
    rgb = mix(rgb, paperColor.rgb * (0.82 + paperN * 0.36),
              clamp(paperW * (0.4 + paperN * 0.8), 0.0, 0.9));
    rgb *= 0.92 + paperN * 0.16 * paperAmount * 0.01;
    float depthCue = clamp(uv.y * 0.6 + lum * 0.4, 0.0, 1.0);
    rgb = mix(rgb, atmosphereColor.rgb,
              clamp((1.0 - depthCue) * atmosphereAmount * 0.008 *
                    (mode == 4 ? 1.5 : 1.0), 0.0, 0.8));
    float glowW = smoothstep(glowThreshold * 0.01, 1.0, lum);
    rgb += paint.rgb * glowW * glowAmount * 0.006;
    if (animateBrush > 0.5) {
        float sh = fx_noise(fx_px(uv) / max(brushSize, 1.0) +
                            aurea.time.x * shimmerSpeed * 3.0);
        rgb *= 1.0 + (sh - 0.5) * shimmerAmount * 0.01;
    }
    if (splitCompare > 0.5 && uv.x > splitPosition * 0.01) {
        rgb = orig.rgb;
    }
    rgb = cb_grade(rgb);
    rgb = cb_texture(uv, rgb);
    return cb_finish(orig, rgb, orig.a);
}
""", None, ("fxa",)),
    ],
    margin=160,
)


# ==========================================================================
# 7. Vision
# ==========================================================================
plugin(
    slug="vision", name="Vision", category="BASKl Color",
    summary=("Cinematic look suite: film looks with split toning, "
             "halation, diffusion, grain, vignette, chromatic fringe, "
             "letterbox bars and animated finishing controls."),
    params=[
        E("lookMode", "Look",
          ["Blockbuster", "Teal Orange", "Bleach Bypass", "Vintage 70s",
           "Neo Noir", "Pastel Dream", "Horror Green", "Golden Epic",
           "Mono Silver", "Custom"], 0),
        F("lookAmount", "Look Amount (%)", 82, 0, 150),
        F("exposure", "Exposure (stops)", 0.12, -3, 3),
        F("blackPoint", "Black Point (%)", 4, 0, 60),
        F("whitePoint", "White Point (%)", 96, 40, 100),
        F("shadowLift", "Shadow Lift (%)", 8, 0, 100),
        C("shadowTint", "Shadow Tint", "#16324A"),
        F("shadowTintAmount", "Shadow Tint Amount (%)", 34, 0, 100),
        C("highlightTint", "Highlight Tint", "#FFD9A8"),
        F("highlightTintAmount", "Highlight Tint Amount (%)", 30, 0, 100),
        F("splitBalance", "Split Tone Balance (%)", 50, 0, 100),
        F("highlightRolloff", "Highlight Rolloff (%)", 46, 0, 100),
        Curve("toneCurve", "Tone Curve"),
        F("curveAmount", "Curve Amount (%)", 0, 0, 100),
        F("halationAmount", "Halation Amount (%)", 42, 0, 200),
        F("halationRadius", "Halation Radius (px)", 52, 0, 220),
        F("halationThreshold", "Halation Threshold (%)", 54, 0, 100),
        C("halationTint", "Halation Tint", "#FF7A33"),
        F("diffusionAmount", "Diffusion Amount (%)", 30, 0, 150),
        F("diffusionRadius", "Diffusion Radius (px)", 34, 0, 180),
        F("sharpenAmount", "Sharpen Amount (%)", 18, 0, 150),
        F("chromaticAmount", "Chromatic Fringe (px)", 2.2, 0, 28),
        F("fringeFalloff", "Fringe Falloff (%)", 65, 0, 100),
        F("letterboxAmount", "Letterbox Bars (%)", 0, 0, 45),
        F("letterboxSoftness", "Letterbox Softness (%)", 4, 0, 60),
        C("letterboxColor", "Letterbox Colour", "#000000"),
        F("gateWeave", "Gate Weave (px)", 0.6, 0, 12),
        F("weaveSpeed", "Weave Speed (x)", 1.0, 0, 4),
        F("flickerAmount", "Flicker Amount (%)", 1.5, 0, 40),
        F("flickerSpeed", "Flicker Speed (x)", 1.0, 0, 6),
        F("dustAmount", "Dust Amount (%)", 4, 0, 100),
        F("scratchAmount", "Scratch Amount (%)", 0, 0, 100),
        E("quality", "Quality", QUALITY, 2),
        F("splitPosition", "Split Position (%)", 50, 0, 100),
        B("splitCompare", "Split Compare", False),
    ] + grade_params(contrast=10, saturation=106)
      + texture_params(grain=11, vignette=24) + output_params(),
    preset_list=presets(
        ("Default", {}),
        ("Blockbuster Bars", {"letterboxAmount": 11, "contrast": 20,
                              "halationAmount": 55, "grainAmount": 14}),
        ("Teal Orange Punch", {"lookMode": 1, "lookAmount": 110,
                               "saturation": 122, "contrast": 24}),
        ("Bleach Bypass Grit", {"lookMode": 2, "grainAmount": 30,
                                "contrast": 34, "saturation": 58}),
        ("Vintage 70s", {"lookMode": 3, "shadowLift": 26,
                         "grainAmount": 34, "vignetteAmount": 42,
                         "gateWeave": 2.2, "dustAmount": 26,
                         "scratchAmount": 18}),
        ("Neo Noir", {"lookMode": 4, "contrast": 42,
                      "saturation": 62, "vignetteAmount": 52,
                      "brightness": -6}),
        ("Pastel Dream", {"lookMode": 5, "diffusionAmount": 72,
                          "brightness": 7, "contrast": -16,
                          "saturation": 88}),
        ("Horror Green", {"lookMode": 6, "vignetteAmount": 58,
                          "flickerAmount": 9, "contrast": 30,
                          "brightness": -8}),
        ("Golden Epic", {"lookMode": 7, "halationAmount": 78,
                         "temperature": 20, "letterboxAmount": 9}),
        ("Mono Silver", {"lookMode": 8, "grainAmount": 28,
                         "contrast": 36, "vignetteAmount": 44}),
        ("Clean Digital Cinema", {"grainAmount": 3, "halationAmount": 18,
                                  "diffusionAmount": 12,
                                  "sharpenAmount": 34, "contrast": 12}),
        ("Anamorphic Night", {"chromaticAmount": 7,
                              "halationTint": "#4A7DFF",
                              "halationAmount": 66, "brightness": -5,
                              "letterboxAmount": 12}),
        ("Faded Memory", {"shadowLift": 34, "contrast": -22,
                          "saturation": 72, "diffusionAmount": 58,
                          "brightness": 6}),
        ("Split Check", {"splitCompare": True, "splitPosition": 50}),
    ),
    passes=[
        (common_glsl("vi") + """
vec4 aurea_main(vec2 uv) {
    return fx_bright(fx_src(uv), halationThreshold * 0.01, 0.3);
}
""", 0.25, ()),
        (common_glsl("vi") + """
vec4 aurea_main(vec2 uv) {
    return fx_blur_src(uv, diffusionRadius, vi_taps(quality));
}
""", 0.5, ()),
        (common_glsl("vi") + """
vec3 vi_look(vec3 rgb, float lum) {
    int look = int(floor(lookMode + 0.5));
    vec3 sh = vec3(0.0); vec3 hi = vec3(0.0);
    float sat = 1.0; float con = 0.0;
    if (look == 0) { sh = vec3(-0.02, 0.01, 0.05);
                     hi = vec3(0.06, 0.03, -0.03); sat = 1.12; con = 14.0; }
    else if (look == 1) { sh = vec3(-0.05, 0.05, 0.06);
                     hi = vec3(0.09, 0.03, -0.06); sat = 1.2; con = 18.0; }
    else if (look == 2) { sh = vec3(0.01, 0.01, 0.02);
                     hi = vec3(0.03, 0.03, 0.03); sat = 0.45; con = 30.0; }
    else if (look == 3) { sh = vec3(0.05, 0.02, -0.03);
                     hi = vec3(0.07, 0.04, -0.02); sat = 0.82; con = -6.0; }
    else if (look == 4) { sh = vec3(-0.03, 0.0, 0.06);
                     hi = vec3(0.0, 0.02, 0.05); sat = 0.62; con = 34.0; }
    else if (look == 5) { sh = vec3(0.04, 0.02, 0.06);
                     hi = vec3(0.06, 0.03, 0.04); sat = 0.88; con = -14.0; }
    else if (look == 6) { sh = vec3(-0.02, 0.06, -0.01);
                     hi = vec3(-0.02, 0.04, -0.03); sat = 0.78; con = 26.0; }
    else if (look == 7) { sh = vec3(0.02, 0.0, -0.04);
                     hi = vec3(0.1, 0.05, -0.04); sat = 1.16; con = 16.0; }
    else if (look == 8) { sat = 0.0; con = 28.0; }
    float w = lookAmount * 0.01;
    rgb = mix(vec3(lum), rgb, mix(1.0, sat, clamp(w, 0.0, 1.0)));
    rgb = (rgb - 0.18) * (1.0 + con * 0.01 * w) + 0.18;
    rgb += sh * (1.0 - lum) * w + hi * lum * w;
    return rgb;
}
vec4 aurea_main(vec2 uv0) {
    vec2 uv = uv0;
    if (gateWeave > 0.01) {
        float frame = floor(aurea.time.y * weaveSpeed);
        vec2 wob = fx_hash2(vec2(frame, float(seed))) - 0.5;
        uv += fx_uv(wob * gateWeave * 2.0);
    }
    vec4 orig = fx_straight(fx_src(uv));
    vec4 haloTex = fx_straight(fx_blur_tex(fxa, uv, halationRadius, 28));
    vec4 diffTex = fx_straight(textureLod(fxb, uv, 0.0));
    vec3 rgb = orig.rgb * exp2(exposure);
    float lum = clamp(fx_luma(rgb), 0.0, 1.0);
    rgb = vi_look(rgb, lum);
    float lo = blackPoint * 0.01; float hi = whitePoint * 0.01;
    rgb = clamp((rgb - lo) / max(hi - lo, 0.05), 0.0, 4.0);
    lum = clamp(fx_luma(rgb), 0.0, 1.0);
    float bal = splitBalance * 0.01;
    float shW = (1.0 - smoothstep(0.0, bal + 0.25, lum)) *
                shadowTintAmount * 0.01;
    float hiW = smoothstep(bal - 0.25, 1.0, lum) *
                highlightTintAmount * 0.01;
    rgb = mix(rgb, shadowTint.rgb * (0.25 + lum), clamp(shW, 0.0, 0.9));
    rgb = mix(rgb, highlightTint.rgb * (0.35 + lum),
              clamp(hiW, 0.0, 0.9));
    rgb += vec3(shadowLift * 0.0012) * (1.0 - lum);
    rgb = mix(rgb, vec3(toneCurve(lum)) * rgb / max(lum, 0.01),
              curveAmount * 0.01);
    float roll = highlightRolloff * 0.01;
    rgb = rgb / (1.0 + max(rgb - vec3(0.72), vec3(0.0)) * roll * 1.7);
    vec3 haloRgb = mix(haloTex.rgb,
                       halationTint.rgb * fx_luma(haloTex.rgb), 0.6);
    rgb += haloRgb * halationAmount * 0.008;
    rgb = mix(rgb, diffTex.rgb,
              clamp(diffusionAmount * 0.005 *
                    (0.35 + 0.65 * lum), 0.0, 0.85));
    rgb += (orig.rgb - diffTex.rgb) * sharpenAmount * 0.01;
    if (chromaticAmount > 0.05) {
        vec2 dir = uv - vec2(0.5);
        float fall = pow(clamp(length(dir) * 1.6, 0.0, 1.0),
                         max(2.0 - fringeFalloff * 0.015, 0.3));
        vec2 off = fx_uv(dir * chromaticAmount * fall * 4.0);
        rgb.r = mix(rgb.r,
                    fx_straight(fx_src(uv + off)).r, 0.65);
        rgb.b = mix(rgb.b,
                    fx_straight(fx_src(uv - off)).b, 0.65);
    }
    float flicker = 1.0 + flickerAmount * 0.01 *
        (fx_hash(vec2(floor(aurea.time.y * flickerSpeed),
                      float(seed) + 3.0)) - 0.5) * 2.0;
    rgb *= flicker;
    if (dustAmount > 0.05) {
        vec2 cell = floor(fx_px(uv0) / 3.0);
        float dust = step(1.0 - dustAmount * 0.0006,
                          fx_hash(cell + floor(aurea.time.y) * 7.0 +
                                  float(seed)));
        rgb *= 1.0 - dust * 0.55;
    }
    if (scratchAmount > 0.05) {
        float col = floor(fx_px(uv0).x / 2.0);
        float scratch = step(1.0 - scratchAmount * 0.0008,
                             fx_hash(vec2(col, float(seed) + 9.0)));
        rgb += vec3(scratch * 0.16);
    }
    rgb = vi_grade(rgb);
    rgb = vi_texture(uv0, rgb);
    if (letterboxAmount > 0.05) {
        float bar = letterboxAmount * 0.01;
        float soft = max(letterboxSoftness * 0.01, 0.001);
        float inFrame = smoothstep(bar - soft, bar + soft, uv0.y) *
            (1.0 - smoothstep(1.0 - bar - soft, 1.0 - bar + soft,
                              uv0.y));
        rgb = mix(letterboxColor.rgb, rgb, inFrame);
    }
    if (splitCompare > 0.5 && uv0.x > splitPosition * 0.01) {
        rgb = fx_straight(fx_src(uv0)).rgb;
    }
    vec4 origOut = fx_straight(fx_src(uv0));
    return vi_finish(origOut, rgb, origOut.a);
}
""", None, ("fxa", "fxb")),
    ],
    margin=260,
)


# ---- emitter -------------------------------------------------------------
def check_presets(p):
    by_id = {q["id"]: q for q in p["params"]}
    assert len(by_id) == len(p["params"]), (p["slug"], "duplicate param id")
    assert 50 <= len(p["params"]) <= 65, (p["slug"], len(p["params"]))
    assert len(p["presets"]) >= 14, (p["slug"], len(p["presets"]))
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
    targets = ["fxa", "fxb", "fxc", "fxd"]
    for p in PLUGINS:
        check_presets(p)
        folder = ROOT / "plugins" / p["slug"]
        folder.mkdir(parents=True, exist_ok=True)
        passes = []
        for idx, (body, scale, inputs) in enumerate(p["passes"]):
            fname = f"pass{idx + 1}.frag"
            header = (f"// {p['name']} - {fname}\n"
                      f"// Generated by tools/batches/baskl.py; "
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
            "id": f"community.baskl.{p['slug']}",
            "version": "1.0.0",
            "author": "aurea-plugins (independent implementation)",
            "name": {"en": p["name"], "pt-BR": p["name"]},
            "description": desc(p["summary"], p["name"]),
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
