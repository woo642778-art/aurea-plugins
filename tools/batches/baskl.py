#!/usr/bin/env python3
"""Generator: BASKl Suite batch (7 effects), quality rebuild v1.1.0.

Research-first rebuild (see docs/research/baskl.md). Independent, from-scratch
AUREA counterparts of Baskl AI tools; honest shader approximations, no AI
model (stated in every description). Usability: each effect's original main
controls come FIRST in the original order with documented defaults, so the
default look is promo-like with zero tweaking; a trimmed finishing section
(grade / grain / vignette / blend) comes LAST. V3 pass (blace_baskl_v3_common.py): complete original control sets
first, then visible_if extension sections, 90-160 functional params
total and 14 one-tap presets per effect. Emits plugins/<slug>/{plugin.json,passN.frag}
with tools/shared.glsl prepended to every pass. Run from anywhere:
    python3 tools/batches/baskl.py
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


def Layer(pid, label):
    return {"id": pid, "type": "layerImage", "label": label}


def Curve(pid, label):
    return {"id": pid, "type": "curve", "label": label}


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


def finish_params(grain=4, vignette=10):
    """Trimmed finishing section, always LAST. Near-neutral defaults."""
    return [
        F("brightness", "Finishing: Brightness (%)", 0, -60, 60),
        F("contrast", "Finishing: Contrast (%)", 0, -60, 100),
        F("saturation", "Finishing: Saturation (%)", 100, 0, 200),
        F("hueShift", "Finishing: Hue Shift (deg)", 0, -180, 180),
        F("temperature", "Finishing: Temperature (%)", 0, -60, 60),
        F("grainAmount", "Finishing: Grain (%)", grain, 0, 60),
        F("grainSize", "Finishing: Grain Size (px)", 1.4, 0.5, 5),
        B("grainAnimated", "Finishing: Animate Grain", True),
        F("grainSpeed", "Finishing: Grain Speed (x)", 1.0, 0, 3),
        F("vignetteAmount", "Finishing: Vignette (%)", vignette, 0, 80),
        F("vignetteSize", "Finishing: Vignette Size (%)", 75, 20, 150),
        I("seed", "Finishing: Random Seed", 7, 0, 999),
        E("blendMode", "Finishing: Blend Mode", BLEND, 0),
        F("amount", "Finishing: Amount (%)", 100, 0, 100),
        F("blendOriginal", "Finishing: Blend Original (%)", 0, 0, 100),
    ]


# ---- shared GLSL for this batch (own maths) ------------------------------
COMMON = r"""
vec3 bk_grade(vec3 rgb) {
    rgb *= vec3(1.0 + temperature * 0.0022, 1.0,
                1.0 - temperature * 0.0022);
    float lum = fx_luma(rgb);
    rgb = mix(vec3(lum), rgb, saturation * 0.01);
    if (abs(hueShift) > 0.01) {
        vec3 hsv = fx_rgb2hsv(fx_srgb(max(rgb, vec3(0.0))));
        hsv.x = fract(hsv.x + hueShift / 360.0);
        rgb = fx_lin(fx_hsv2rgb(hsv));
    }
    rgb = (rgb - 0.18) * (1.0 + contrast * 0.01) + 0.18 +
          brightness * 0.004;
    return max(rgb, vec3(0.0));
}
vec3 bk_texture(vec2 uv, vec3 rgb) {
    float lum = clamp(fx_luma(rgb), 0.0, 1.0);
    float frame = grainAnimated > 0.5 ?
        floor(aurea.time.y * grainSpeed) : 0.0;
    vec2 cell = floor(fx_px(uv) / max(grainSize, 0.25)) +
                float(seed) * 0.37 + frame * 19.19;
    float g = fx_hash(cell) - 0.5;
    rgb += vec3(g) * grainAmount * 0.0035 *
           (1.0 - abs(lum - 0.4) * 0.8);
    float aspect = aurea.region.z / max(aurea.region.w, 1.0);
    vec2 rp = (uv - vec2(0.5)) * vec2(aspect, 1.0);
    float vIn = vignetteSize * 0.008;
    float vig = smoothstep(max(vIn, 0.01), vignetteSize * 0.016,
                           length(rp));
    rgb *= 1.0 - vig * vignetteAmount * 0.01;
    rgb += vec3((fx_hash(fx_px(uv) + float(seed)) - 0.5) * 0.004);
    return rgb;
}
vec4 bk_finish(vec4 orig, vec3 rgb, float alpha) {
    vec3 blended = fx_blend(orig.rgb, rgb, blendMode);
    vec3 mixed = mix(orig.rgb, blended, amount * 0.01);
    mixed = mix(mixed, orig.rgb, blendOriginal * 0.01);
    float outA = mix(orig.a, alpha, amount * 0.01);
    outA = mix(outA, orig.a, blendOriginal * 0.01);
    return fx_out(vec4(mixed, outA));
}
float bk_aspect() {
    return aurea.region.z / max(aurea.region.w, 1.0);
}
// Multi-cue pseudo-depth: 1 = near, 0 = far. Large form from the blurred
// luma, subject detail energy, chroma pop, centre/vertical priors, alpha.
float bk_depth(vec2 uv, vec4 orig, vec4 blurred, vec4 wide,
               float srcMode, float invert, float nearP, float farP,
               float dContrast, float dGamma) {
    float lum = clamp(fx_luma(orig.rgb), 0.0, 1.0);
    float blum = clamp(fx_luma(blurred.rgb), 0.0, 1.0);
    float wlum = clamp(fx_luma(wide.rgb), 0.0, 1.0);
    float detail = clamp(abs(lum - blum) * 5.0, 0.0, 1.0);
    float surround = clamp(abs(blum - wlum) * 3.5, 0.0, 1.0);
    float chroma = clamp(length(orig.rgb - vec3(lum)) * 2.2, 0.0, 1.0);
    vec2 rp = (uv - vec2(0.5)) * vec2(bk_aspect(), 1.0);
    float radial = 1.0 - clamp(length(rp) * 1.25, 0.0, 1.0);
    float vertical = clamp(uv.y, 0.0, 1.0);
    int src = int(floor(srcMode + 0.5));
    float depth = clamp(blum * 0.34 + detail * 0.30 + surround * 0.14 +
                        radial * 0.22 + vertical * 0.12 +
                        chroma * 0.08, 0.0, 1.0);
    if (src == 1) depth = lum;
    else if (src == 2) depth = clamp(blum * 0.55 + detail * 0.6, 0.0, 1.0);
    else if (src == 3) depth = radial;
    else if (src == 4) depth = vertical;
    else if (src == 5) depth = chroma;
    else if (src == 6) depth = orig.a;
    depth = mix(depth, orig.a, (1.0 - orig.a) * 0.0 + step(0.999, orig.a) * 0.0);
    float lo = farP * 0.01; float hi = nearP * 0.01;
    depth = clamp((depth - lo) / max(hi - lo, 0.01), 0.0, 1.0);
    depth = pow(depth, max(dGamma, 0.05));
    depth = clamp((depth - 0.5) * (1.0 + dContrast * 0.01) + 0.5,
                  0.0, 1.0);
    if (invert > 0.5) depth = 1.0 - depth;
    return depth;
}
// Centre-surround saliency / attention estimate, 0..1.
float bk_saliency(vec2 uv, vec4 orig, vec4 blurred, vec4 wide) {
    float lum = clamp(fx_luma(orig.rgb), 0.0, 1.0);
    float blum = clamp(fx_luma(blurred.rgb), 0.0, 1.0);
    float wlum = clamp(fx_luma(wide.rgb), 0.0, 1.0);
    float chroma = clamp(length(orig.rgb - vec3(lum)) * 2.0, 0.0, 1.0);
    float bchroma = clamp(length(blurred.rgb - vec3(blum)) * 2.0, 0.0, 1.0);
    vec2 rp = (uv - vec2(0.5)) * vec2(bk_aspect(), 1.0);
    float centre = exp(-dot(rp, rp) * 2.6);
    float sal = abs(lum - blum) * 2.6 + abs(blum - wlum) * 1.8 +
                abs(chroma - bchroma) * 0.9 + chroma * 0.25;
    sal = sal * (0.55 + 0.75 * centre) + centre * 0.18;
    return clamp(sal, 0.0, 1.0) * orig.a;
}
// Own colormap approximations. 0 Jet 1 Hot 2 Viridis 3 Plasma 4 Inferno
// 5 Magma 6 Turbo.
vec3 bk_colormap(float t, float cmapMode) {
    t = clamp(t, 0.0, 1.0);
    int m = int(floor(cmapMode + 0.5));
    vec3 c0; vec3 c1; vec3 c2; vec3 c3;
    if (m == 1) {
        c0 = vec3(0.0); c1 = vec3(0.75, 0.05, 0.0);
        c2 = vec3(1.0, 0.55, 0.05); c3 = vec3(1.0, 1.0, 0.85);
    } else if (m == 2) {
        c0 = vec3(0.27, 0.0, 0.33); c1 = vec3(0.13, 0.45, 0.55);
        c2 = vec3(0.37, 0.75, 0.35); c3 = vec3(0.99, 0.91, 0.14);
    } else if (m == 3) {
        c0 = vec3(0.05, 0.03, 0.53); c1 = vec3(0.62, 0.1, 0.62);
        c2 = vec3(0.94, 0.44, 0.25); c3 = vec3(0.94, 0.98, 0.13);
    } else if (m == 4) {
        c0 = vec3(0.0, 0.0, 0.02); c1 = vec3(0.45, 0.08, 0.35);
        c2 = vec3(0.85, 0.35, 0.08); c3 = vec3(0.99, 0.99, 0.75);
    } else if (m == 5) {
        c0 = vec3(0.0, 0.0, 0.02); c1 = vec3(0.35, 0.1, 0.45);
        c2 = vec3(0.8, 0.3, 0.35); c3 = vec3(0.99, 0.95, 0.8);
    } else if (m == 6) {
        c0 = vec3(0.19, 0.07, 0.23); c1 = vec3(0.1, 0.55, 0.85);
        c2 = vec3(0.45, 0.9, 0.3); c3 = vec3(0.75, 0.1, 0.05);
    } else {
        c0 = vec3(0.0, 0.0, 0.55); c1 = vec3(0.0, 0.65, 0.95);
        c2 = vec3(0.95, 0.9, 0.1); c3 = vec3(0.75, 0.05, 0.0);
    }
    vec3 col = mix(c0, c1, smoothstep(0.0, 0.38, t));
    col = mix(col, c2, smoothstep(0.34, 0.72, t));
    col = mix(col, c3, smoothstep(0.68, 1.0, t));
    return fx_lin(col);
}
// Edge-preserving disc blur of the source (bilateral-ish), radius in px.
vec4 bk_bilateral_src(vec2 uv, float radiusPx, int taps, float range) {
    vec4 centre = fx_src(uv);
    if (radiusPx < 0.5) return centre;
    vec4 sum = centre; float wsum = 1.0;
    for (int i = 0; i < 64; ++i) {
        if (i >= taps) break;
        float t = (float(i) + 0.5) / float(taps);
        float a = float(i) * 2.39996323;
        float r = radiusPx * sqrt(t);
        vec4 s = fx_src(uv + fx_uv(vec2(cos(a), sin(a)) * r));
        float dc = length(s.rgb - centre.rgb);
        float w = exp(-2.0 * t) * exp(-dc * dc * range);
        sum += s * w; wsum += w;
    }
    return sum / max(wsum, 1e-5);
}
float bk_seg_dist(vec2 p, vec2 a, vec2 b) {
    vec2 pa = p - a; vec2 ba = b - a;
    float h = clamp(dot(pa, ba) / max(dot(ba, ba), 1e-6), 0.0, 1.0);
    return length(pa - ba * h);
}
"""

DEPTH_SRC = ["Mixed (Recommended)", "Luma", "Detail", "Radial", "Horizon",
             "Chroma", "Alpha"]

PLUGINS = []


def plugin(slug, name, category, summary, params, preset_list, passes,
           margin):
    """passes: list of (shader_body, scale_or_None, inputs_tuple).
    Non-last passes write targets fxa, fxb, ... in order."""
    PLUGINS.append(dict(slug=slug, name=name, category=category,
                        summary=summary, params=params,
                        presets=preset_list, passes=passes, margin=margin))


def light_params(n, enabled, pos, z, color, intensity):
    return [
        B(f"light{n}Enabled", f"Light {n}: Enabled", enabled),
        Pt(f"light{n}Position", f"Light {n}: Position (X, Y)", pos),
        F(f"light{n}Z", f"Light {n}: Position Z (%)", z, -50, 200),
        C(f"light{n}Color", f"Light {n}: Color", color),
        F(f"light{n}Intensity", f"Light {n}: Intensity (%)", intensity,
          0, 500),
        F(f"light{n}Gamma", f"Light {n}: Gamma", 2.2, 0, 10),
    ]


# ==========================================================================
# 1. AI Relight — original controls first: Output / Model / Quality /
#    Depth Cut / Light 1-3 (Enabled, Position XYZ, Color, Intensity, Gamma)
# ==========================================================================
plugin(
    slug="ai-relight", name="AI Relight", category="BASKl Lighting",
    summary=("Adds up to three virtual 3D lights to the layer from "
             "estimated surface normals and pseudo-depth, with depth "
             "cut and a light-only output for compositing."),
    params=[
        E("outputMode", "Output Mode",
          ["Result", "Light Only", "Normals", "Depth", "Split Compare"], 0),
        E("modelType", "Model Type",
          ["Original", "Normalized w Padding", "Normalized w/o Padding",
           "Normalized w Resize"], 0),
        E("quality", "Quality",
          ["Fastest", "Faster", "Fast", "Balanced", "Detailed", "Precise",
           "Sharp", "Accurate", "Custom"], 2),
        F("customResolution", "Custom Resolution (px)", 512, 256, 2048),
        B("useCompLights", "Use Comp Lights (approx.)", False),
        B("temporalEnable", "Temporal Consistency", False),
        F("temporalFrames", "Frames to Average", 5, 2, 10),
        B("depthCutEnabled", "Depth Cut: Enabled", False),
        F("depthNear", "Depth Cut: Near", 1, -100, 100),
        F("depthFar", "Depth Cut: Far", 20, -100, 100),
        F("depthSmooth", "Depth Cut: Smooth", 5, 0, 100),
    ] + light_params(1, True, [0.30, 0.24], 65, "#FFFFFF", 100)
      + light_params(2, False, [0.76, 0.58], 45, "#B9D2FF", 80)
      + light_params(3, False, [0.50, 0.86], 35, "#FFB066", 90)
      + [
        F("normalStrength", "Surface Relief (%)", 135, 0, 300),
        F("normalDetail", "Surface Detail (px)", 7, 2, 32),
        E("depthSource", "Depth Source", DEPTH_SRC, 0),
        B("invertDepth", "Invert Depth", False),
        F("wrapAmount", "Light Wrap (%)", 35, 0, 90),
        F("falloffDistance", "Light Falloff Distance (%)", 85, 20, 250),
        F("specularAmount", "Specular (%)", 35, 0, 200),
        F("roughness", "Surface Roughness (%)", 42, 5, 100),
        F("shadowAmount", "Self-Shadow (%)", 55, 0, 150),
        F("shadowSoftness", "Shadow Softness (%)", 45, 0, 100),
        F("ambientAmount", "Ambient Bounce (%)", 16, 0, 100),
        C("ambientColor", "Ambient Colour", "#8FA3BC"),
        F("bounceAmount", "Ground Bounce (%)", 12, 0, 100),
        C("bounceColor", "Ground Bounce Colour", "#6B5844"),
        F("rimAmount", "Rim Light (%)", 28, 0, 200),
        F("splitPosition", "Split Position (%)", 50, 5, 95),
    ] + finish_params(grain=3, vignette=10),
    preset_list=presets(
        ("Default", {}),
        ("Warm Key Light", {"light1Color": "#FFD9A8",
                            "light1Intensity": 135,
                            "ambientAmount": 10, "rimAmount": 45}),
        ("Three-Point Studio", {"light2Enabled": True,
                                "light3Enabled": True,
                                "light1Position": [0.24, 0.2],
                                "light2Intensity": 55,
                                "light3Intensity": 70,
                                "shadowAmount": 35,
                                "specularAmount": 45}),
        ("Moonlight", {"light1Color": "#A9C6FF", "light1Intensity": 90,
                       "light1Position": [0.72, 0.16],
                       "ambientColor": "#33415C", "ambientAmount": 30,
                       "saturation": 82, "brightness": -6}),
        ("Golden Hour", {"light1Color": "#FFB066",
                         "light1Position": [0.14, 0.34],
                         "light1Intensity": 170, "light1Gamma": 1.6,
                         "rimAmount": 80, "temperature": 16}),
        ("Neon Club", {"light1Color": "#FF3DCB", "light1Intensity": 150,
                       "light2Enabled": True, "light2Color": "#22D3EE",
                       "light2Intensity": 130, "ambientAmount": 6,
                       "saturation": 125}),
        ("Candle Glow", {"light1Color": "#FF9A3C",
                         "light1Position": [0.5, 0.64], "light1Z": 28,
                         "light1Intensity": 160, "falloffDistance": 45,
                         "ambientAmount": 6}),
        ("Overcast Soft", {"light1Intensity": 55, "light1Gamma": 0.8,
                           "wrapAmount": 70, "shadowAmount": 15,
                           "ambientAmount": 45, "contrast": -8}),
        ("Noir Side Light", {"light1Position": [0.05, 0.45],
                             "light1Intensity": 185, "light1Gamma": 3.4,
                             "ambientAmount": 4, "shadowAmount": 110,
                             "saturation": 30, "contrast": 30}),
        ("Underwater", {"light1Color": "#7FE7D2",
                        "ambientColor": "#0E4D5C", "ambientAmount": 42,
                        "bounceColor": "#1D6E7E", "temperature": -24}),
        ("Sunset Backlight", {"light1Position": [0.5, 0.1],
                              "light1Color": "#FFC38A",
                              "light1Intensity": 150, "rimAmount": 140,
                              "ambientAmount": 12}),
        ("Product Gloss", {"specularAmount": 130, "roughness": 16,
                           "normalStrength": 170, "light1Intensity": 120,
                           "contrast": 12}),
        ("Light Only Neon", {"outputMode": 1, "light1Color": "#FF3DCB",
                             "light1Intensity": 220,
                             "light2Enabled": True,
                             "light2Color": "#22D3EE",
                             "light2Intensity": 180}),
        ("Foreground Only", {"depthCutEnabled": True, "depthNear": 0,
                             "depthFar": 38, "depthSmooth": 22,
                             "light1Intensity": 150}),
    ),
    passes=[
        (COMMON + r"""
int rl_taps() {
    int q = int(floor(quality + 0.5));
    if (q <= 1) return 16;
    if (q <= 3) return 28;
    if (q <= 5) return 40;
    return 52;
}
vec4 aurea_main(vec2 uv) {
    float detailScale = quality > 7.5 ?
        clamp(customResolution / 768.0, 0.5, 2.0) : 1.0;
    return fx_blur_src(uv, normalDetail * 2.2 * detailScale, rl_taps());
}
""", 0.5, ()),
        (COMMON + r"""
vec4 aurea_main(vec2 uv) {
    return fx_blur_src(uv, 46.0, 28);
}
""", 0.25, ()),
        (COMMON + r"""
float rl_height(vec2 uv) {
    vec2 suv = uv;
    int mt = int(floor(modelType + 0.5));
    if (mt == 1) {
        float a = bk_aspect();
        suv = vec2(0.5) + (uv - vec2(0.5)) *
              vec2(min(a, 1.0), min(1.0 / max(a, 0.01), 1.0));
    }
    vec4 src = fx_straight(fx_src(suv));
    vec4 blur = fx_straight(textureLod(fxa, suv, 0.0));
    float form = fx_luma(blur.rgb);
    float detail = fx_luma(src.rgb) - form;
    float h = form * 0.85 + detail * 0.9 + src.a * 0.35;
    if (mt == 3) h = floor(h * 24.0 + 0.5) / 24.0;
    if (temporalEnable > 0.5) {
        float steady = clamp((temporalFrames - 2.0) / 8.0, 0.0, 1.0);
        h = mix(h, form * 0.85 + src.a * 0.35, steady * 0.7);
    }
    return h;
}
vec3 rl_normal(vec2 uv) {
    float e = max(normalDetail, 1.0);
    float tl = rl_height(uv + fx_uv(vec2(-e, -e)));
    float tc = rl_height(uv + fx_uv(vec2(0.0, -e)));
    float tr = rl_height(uv + fx_uv(vec2(e, -e)));
    float ml = rl_height(uv + fx_uv(vec2(-e, 0.0)));
    float mr = rl_height(uv + fx_uv(vec2(e, 0.0)));
    float bl = rl_height(uv + fx_uv(vec2(-e, e)));
    float bc = rl_height(uv + fx_uv(vec2(0.0, e)));
    float br = rl_height(uv + fx_uv(vec2(e, e)));
    float gx = (tr + 2.0 * mr + br) - (tl + 2.0 * ml + bl);
    float gy = (bl + 2.0 * bc + br) - (tl + 2.0 * tc + tr);
    float aspectFix = modelType > 1.5 && modelType < 2.5 ?
        1.0 : bk_aspect();
    vec2 grad = vec2(gx, gy * aspectFix) * normalStrength * 0.011;
    return normalize(vec3(-grad.x, -grad.y, 1.0));
}
float rl_shadow(vec2 uv, vec2 lightPos, float heightHere) {
    vec2 delta = lightPos - uv;
    float dist = length(delta * vec2(bk_aspect(), 1.0));
    if (dist < 0.02) return 1.0;
    int steps = quality < 1.5 ? 6 : (quality < 4.5 ? 10 : 14);
    float occ = 0.0;
    for (int i = 1; i <= 14; ++i) {
        if (i > steps) break;
        float t = float(i) / float(steps + 1);
        vec2 p = uv + delta * t;
        float h = fx_luma(fx_straight(textureLod(fxa, p, 0.0)).rgb) *
                  0.85;
        float rayH = heightHere + t * dist * 0.55;
        float soft = mix(0.008, 0.09, shadowSoftness * 0.01);
        occ = max(occ, smoothstep(soft, -soft, rayH - h) *
                  (1.0 - t * 0.55));
    }
    return clamp(1.0 - occ * shadowAmount * 0.01, 0.0, 1.0);
}
vec3 rl_light(vec2 uv, vec2 pos, float zPct, vec3 col, float inten,
              float gamma, vec3 nrm, float heightHere, float depthMask,
              out float specOut) {
    vec2 delta = (pos - uv) * vec2(bk_aspect(), 1.0);
    float z = max(zPct * 0.01, 0.03);
    vec3 ldir = normalize(vec3(delta.x, delta.y, z));
    float dist = length(vec3(delta.x, delta.y, z));
    float range = max(falloffDistance * 0.01, 0.1);
    float atten = 1.0 / (1.0 + pow(dist / range, 2.0) * 2.2);
    float wrap = wrapAmount * 0.01;
    float ndl = dot(nrm, ldir);
    float diff = pow(clamp((ndl + wrap) / (1.0 + wrap), 0.0, 1.0),
                     max(gamma, 0.02));
    float shadow = rl_shadow(uv, pos, heightHere);
    vec3 halfVec = normalize(ldir + vec3(0.0, 0.0, 1.0));
    float ndh = clamp(dot(nrm, halfVec), 0.0, 1.0);
    float rough = clamp(roughness * 0.01, 0.05, 1.0);
    float a2 = rough * rough * rough * rough;
    float denom = ndh * ndh * (a2 - 1.0) + 1.0;
    float ggx = a2 / max(3.14159265 * denom * denom, 1e-5);
    float fres = 0.04 + 0.96 * pow(1.0 - ndh, 5.0);
    specOut = ggx * fres * atten * shadow * depthMask *
              inten * 0.01;
    return col * diff * atten * shadow * depthMask * inten * 0.01;
}
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    vec4 blurred = fx_straight(textureLod(fxa, uv, 0.0));
    vec4 wide = fx_straight(textureLod(fxb, uv, 0.0));
    float depth = bk_depth(uv, orig, blurred, wide, depthSource,
                           invertDepth, 95.0, 5.0, 18.0, 1.0);
    vec3 nrm = rl_normal(uv);
    float heightHere = rl_height(uv);
    float depthMask = 1.0;
    if (depthCutEnabled > 0.5) {
        float hiD = clamp(1.0 - depthNear * 0.01, 0.0, 1.0);
        float loD = clamp(1.0 - depthFar * 0.01, 0.0, 1.0);
        float sm = max(depthSmooth * 0.01, 0.005);
        depthMask = smoothstep(loD - sm, loD + sm, depth) *
                    (1.0 - smoothstep(hiD - sm, hiD + sm, depth));
        if (loD > hiD) depthMask = 1.0 - depthMask;
    }
    vec3 lightSum = vec3(0.0);
    float specSum = 0.0; float sp = 0.0;
    if (light1Enabled > 0.5) {
        lightSum += rl_light(uv, light1Position, light1Z,
                             light1Color.rgb, light1Intensity,
                             light1Gamma, nrm, heightHere, depthMask, sp);
        specSum += sp;
    }
    if (light2Enabled > 0.5 || useCompLights > 0.5) {
        float k = light2Enabled > 0.5 ? 1.0 : 0.55;
        lightSum += rl_light(uv, light2Position, light2Z,
                             light2Color.rgb, light2Intensity * k,
                             light2Gamma, nrm, heightHere, depthMask, sp);
        specSum += sp;
    }
    if (light3Enabled > 0.5 || useCompLights > 0.5) {
        float k = light3Enabled > 0.5 ? 1.0 : 0.55;
        lightSum += rl_light(uv, light3Position, light3Z,
                             light3Color.rgb, light3Intensity * k,
                             light3Gamma, nrm, heightHere, depthMask, sp);
        specSum += sp;
    }
    vec3 hemi = mix(bounceColor.rgb * bounceAmount * 0.01,
                    ambientColor.rgb * ambientAmount * 0.01,
                    nrm.y * 0.5 + 0.5);
    float ao = clamp(1.0 - (fx_luma(wide.rgb) - fx_luma(blurred.rgb)) *
                     1.4, 0.55, 1.15);
    vec3 added = orig.rgb * (lightSum + hemi) * ao +
                 vec3(specSum) * specularAmount * 0.012;
    float rim = pow(1.0 - clamp(nrm.z, 0.0, 1.0), 2.4);
    added += orig.rgb * rim * rimAmount * 0.01 *
             (lightSum + vec3(0.25));
    vec3 rgb = orig.rgb + added;
    int view = int(floor(outputMode + 0.5));
    float alpha = orig.a;
    if (view == 1) { rgb = added * 1.6; alpha = 1.0; }
    else if (view == 2) { rgb = nrm * 0.5 + 0.5; alpha = 1.0; }
    else if (view == 3) { rgb = vec3(depth); alpha = 1.0; }
    else if (view == 4 && uv.x > splitPosition * 0.01) rgb = orig.rgb;
    rgb = bk_grade(rgb);
    rgb = bk_texture(uv, rgb);
    return bk_finish(orig, rgb, alpha);
}
""", None, ("fxa", "fxb")),
    ],
    margin=160,
)


# ==========================================================================
# 2. AI Color Match Pro — original controls first: Color Style Image,
#    Intensity (0-200, diminishing above 100). Save LUT cannot exist in a
#    shader; the match itself is live statistics instead of a baked LUT.
# ==========================================================================
plugin(
    slug="ai-color-match-pro", name="AI Color Match Pro",
    category="BASKl Color",
    summary=("Matches this layer to a reference layer's exposure, "
             "contrast, white balance, zones and palette using live "
             "colour statistics; built-in style targets when no "
             "reference is connected."),
    params=[
        Layer("reference", "Color Style Image"),
        F("intensity", "Intensity (%)", 100, 0, 200),
        E("matchMode", "Match Mode",
          ["Full Match", "Mean + Spread", "Histogram (CDF)", "Zones",
           "Palette"], 0),
        E("styleTarget", "Style Target (No Reference)",
          ["Teal & Orange", "Faded Film", "Warm Sunset", "Cool Nordic",
           "Punchy Commercial", "Soft Pastel", "Mono Silver"], 0),
        F("exposureAmount", "Exposure Match (%)", 85, 0, 150),
        F("contrastAmount", "Contrast Match (%)", 80, 0, 150),
        F("whiteBalanceAmount", "White Balance Match (%)", 85, 0, 150),
        F("saturationAmount", "Saturation Match (%)", 75, 0, 150),
        F("colorAmount", "Colour Match (%)", 90, 0, 150),
        F("lumaAmount", "Luma Match (%)", 85, 0, 150),
        F("shadowZoneAmount", "Shadow Zone (%)", 75, 0, 150),
        F("midtoneZoneAmount", "Midtone Zone (%)", 85, 0, 150),
        F("highlightZoneAmount", "Highlight Zone (%)", 75, 0, 150),
        F("zoneSoftness", "Zone Softness (%)", 55, 10, 100),
        F("paletteAmount", "Palette Transfer (%)", 40, 0, 100),
        F("paletteSoftness", "Palette Softness (%)", 50, 0, 100),
        B("skinProtect", "Protect Skin Tones", True),
        F("skinAmount", "Skin Protection (%)", 60, 0, 100),
        F("skinHueCenter", "Skin Hue Centre (deg)", 28, 0, 80),
        F("skinHueWidth", "Skin Hue Width (deg)", 36, 10, 90),
        F("highlightProtect", "Highlight Protection (%)", 30, 0, 100),
        F("shadowProtect", "Shadow Protection (%)", 25, 0, 100),
        F("blackPointMatch", "Black Point Match (%)", 55, 0, 100),
        F("whitePointMatch", "White Point Match (%)", 55, 0, 100),
        F("detailProtect", "Detail Protection (%)", 55, 0, 100),
        F("gamutProtect", "Gamut Soft-Clip (%)", 60, 0, 100),
        F("referenceExposure", "Reference Exposure (%)", 0, -60, 60),
        F("referenceSaturation", "Reference Saturation (%)", 100, 0, 180),
        F("sampleArea", "Sample Area (%)", 92, 40, 100),
        F("sampleCenterBias", "Sample Centre Bias (%)", 25, 0, 80),
        E("quality", "Sample Quality",
          ["Low", "Medium", "High", "Ultra"], 2),
        F("temporalSmooth", "Temporal Smooth (%)", 0, 0, 90),
        E("viewMode", "View",
          ["Result", "Reference", "Split Compare", "Palette Bars",
           "Difference"], 0),
        F("splitPosition", "Split Position (%)", 50, 5, 95),
        F("referenceOpacity", "Reference Opacity (%)", 100, 0, 100),
        Curve("matchCurve", "Match Curve"),
        F("curveAmount", "Curve Amount (%)", 0, 0, 100),
    ] + finish_params(grain=3, vignette=8),
    preset_list=presets(
        ("Default", {}),
        ("Full Match 150", {"intensity": 150, "colorAmount": 110,
                            "contrastAmount": 100}),
        ("Gentle Nudge", {"intensity": 45, "paletteAmount": 15,
                          "skinAmount": 85}),
        ("Histogram Clone", {"matchMode": 2, "intensity": 120,
                             "lumaAmount": 110}),
        ("Palette Transfer", {"matchMode": 4, "paletteAmount": 85,
                              "intensity": 110}),
        ("Zones Only", {"matchMode": 3, "paletteAmount": 0,
                        "shadowZoneAmount": 100,
                        "highlightZoneAmount": 100}),
        ("Skin Safe Portrait", {"skinAmount": 95, "skinHueWidth": 50,
                                "saturationAmount": 45,
                                "intensity": 80}),
        ("Faded Film Target", {"styleTarget": 1, "intensity": 115,
                               "contrastAmount": 60}),
        ("Warm Sunset Target", {"styleTarget": 2, "intensity": 120,
                                "temperature": 10}),
        ("Cool Nordic Target", {"styleTarget": 3, "intensity": 110,
                                "saturationAmount": 60}),
        ("Punchy Commercial", {"styleTarget": 4, "intensity": 125,
                               "saturationAmount": 115,
                               "contrastAmount": 110}),
        ("Soft Pastel Target", {"styleTarget": 5, "intensity": 105,
                                "highlightProtect": 55}),
        ("Mono Silver Target", {"styleTarget": 6, "intensity": 130,
                                "contrastAmount": 120}),
        ("Split Check", {"viewMode": 2, "intensity": 120}),
    ),
    passes=[
        (COMMON + r"""
vec4 aurea_main(vec2 uv) {
    return fx_blur_src(uv, 10.0, 24);
}
""", 0.25, ()),
        (COMMON + r"""
vec4 aurea_main(vec2 uv) {
    if (reference_connected) {
        vec4 sum = vec4(0.0); float wsum = 0.0;
        for (int i = 0; i < 24; ++i) {
            float t = (float(i) + 0.5) / 24.0;
            float a = float(i) * 2.39996323;
            float r = 10.0 * sqrt(t);
            float w = exp(-2.2 * t);
            sum += textureLod(reference,
                              uv + fx_uv(vec2(cos(a), sin(a)) * r),
                              0.0) * w;
            wsum += w;
        }
        return sum / max(wsum, 1e-5);
    }
    return fx_blur_src(uv, 10.0, 24);
}
""", 0.25, ()),
        (COMMON + r"""
vec3 cm_to_opp(vec3 rgb) {
    float y = fx_luma(rgb);
    return vec3(y, (rgb.b - y) * 0.72, (rgb.r - y) * 0.72);
}
vec3 cm_from_opp(vec3 o) {
    float r = o.x + o.z / 0.72;
    float b = o.x + o.y / 0.72;
    float g = (o.x - 0.2126 * r - 0.0722 * b) / 0.7152;
    return vec3(r, g, b);
}
void cm_style_target(out vec3 mean, out vec3 std, out vec3 sh,
                     out vec3 mid, out vec3 hi) {
    int s = int(floor(styleTarget + 0.5));
    if (s == 1) {
        mean = vec3(0.30, 0.28, 0.25); std = vec3(0.20, 0.19, 0.18);
        sh = vec3(0.10, 0.11, 0.12); mid = vec3(0.32, 0.30, 0.27);
        hi = vec3(0.72, 0.68, 0.60);
    } else if (s == 2) {
        mean = vec3(0.38, 0.26, 0.16); std = vec3(0.26, 0.20, 0.15);
        sh = vec3(0.12, 0.07, 0.08); mid = vec3(0.42, 0.27, 0.16);
        hi = vec3(0.95, 0.66, 0.38);
    } else if (s == 3) {
        mean = vec3(0.24, 0.30, 0.36); std = vec3(0.18, 0.20, 0.22);
        sh = vec3(0.05, 0.09, 0.13); mid = vec3(0.24, 0.32, 0.40);
        hi = vec3(0.72, 0.82, 0.92);
    } else if (s == 4) {
        mean = vec3(0.32, 0.30, 0.28); std = vec3(0.30, 0.28, 0.27);
        sh = vec3(0.03, 0.04, 0.06); mid = vec3(0.34, 0.31, 0.27);
        hi = vec3(0.92, 0.88, 0.80);
    } else if (s == 5) {
        mean = vec3(0.42, 0.38, 0.40); std = vec3(0.17, 0.16, 0.17);
        sh = vec3(0.20, 0.19, 0.24); mid = vec3(0.46, 0.40, 0.44);
        hi = vec3(0.88, 0.84, 0.86);
    } else if (s == 6) {
        mean = vec3(0.30); std = vec3(0.26);
        sh = vec3(0.04); mid = vec3(0.32); hi = vec3(0.85);
    } else {
        mean = vec3(0.28, 0.30, 0.30); std = vec3(0.24, 0.22, 0.23);
        sh = vec3(0.04, 0.10, 0.13); mid = vec3(0.30, 0.31, 0.28);
        hi = vec3(0.92, 0.72, 0.48);
    }
    mean = fx_lin(mean); std = std * 0.55;
    sh = fx_lin(sh); mid = fx_lin(mid); hi = fx_lin(hi);
}
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    vec4 blurredSrc = fx_straight(textureLod(fxa, uv, 0.0));
    int grid = quality < 0.5 ? 3 : (quality < 1.5 ? 4 : 5);
    vec3 srcMean = vec3(0.0); vec3 srcSq = vec3(0.0);
    vec3 refMean = vec3(0.0); vec3 refSq = vec3(0.0);
    vec3 srcSh = vec3(0.0); vec3 refSh = vec3(0.0);
    vec3 srcMid = vec3(0.0); vec3 refMid = vec3(0.0);
    vec3 srcHi = vec3(0.0); vec3 refHi = vec3(0.0);
    float wSh = 0.0; float wMid = 0.0; float wHi = 0.0; float wSum = 0.0;
    float srcHist[8]; float refHist[8];
    vec3 srcPal[6]; vec3 refPal[6]; float palW[6];
    for (int i = 0; i < 8; ++i) { srcHist[i] = 0.0; refHist[i] = 0.0; }
    for (int i = 0; i < 6; ++i) {
        srcPal[i] = vec3(0.0); refPal[i] = vec3(0.0); palW[i] = 0.0;
    }
    float area = sampleArea * 0.01;
    for (int gy = 0; gy < 5; ++gy) {
        if (gy >= grid) break;
        for (int gx = 0; gx < 5; ++gx) {
            if (gx >= grid) break;
            vec2 g = (vec2(float(gx), float(gy)) + 0.5) / float(grid);
            vec2 guv = vec2(0.5) + (g - 0.5) * area;
            float w = 1.0 - sampleCenterBias * 0.01 *
                      clamp(length(g - 0.5) * 1.6, 0.0, 1.0);
            vec4 s = fx_straight(textureLod(fxa, guv, 0.0));
            vec4 r = fx_straight(textureLod(fxb, guv, 0.0));
            r.rgb *= 1.0 + referenceExposure * 0.01;
            float rl0 = fx_luma(r.rgb);
            r.rgb = mix(vec3(rl0), r.rgb, referenceSaturation * 0.01);
            vec3 so = cm_to_opp(s.rgb); vec3 ro = cm_to_opp(r.rgb);
            srcMean += so * w; srcSq += so * so * w;
            refMean += ro * w; refSq += ro * ro * w;
            float sl = clamp(fx_luma(s.rgb), 0.0, 1.0);
            float rl = clamp(fx_luma(r.rgb), 0.0, 1.0);
            int sb = int(clamp(floor(pow(sl, 0.4545) * 8.0), 0.0, 7.0));
            int rb = int(clamp(floor(pow(rl, 0.4545) * 8.0), 0.0, 7.0));
            srcHist[sb] += w; refHist[rb] += w;
            float soft = max(zoneSoftness * 0.01, 0.05);
            float zSh = (1.0 - smoothstep(0.10, 0.10 + soft * 0.5, sl)) * w;
            float zHi = smoothstep(0.55 - soft * 0.3, 0.85, sl) * w;
            float zMid = max(w - zSh - zHi, 0.0);
            srcSh += s.rgb * zSh; refSh += r.rgb * zSh; wSh += zSh;
            srcMid += s.rgb * zMid; refMid += r.rgb * zMid; wMid += zMid;
            srcHi += s.rgb * zHi; refHi += r.rgb * zHi; wHi += zHi;
            vec3 hsv = fx_rgb2hsv(fx_srgb(max(s.rgb, vec3(0.0))));
            float hb = hsv.x * 6.0;
            int h0 = int(floor(hb)) % 6;
            int h1 = (h0 + 1) % 6;
            float hf = fract(hb);
            float pw = w * smoothstep(0.08, 0.45, hsv.y);
            srcPal[h0] += s.rgb * pw * (1.0 - hf);
            refPal[h0] += r.rgb * pw * (1.0 - hf);
            srcPal[h1] += s.rgb * pw * hf;
            refPal[h1] += r.rgb * pw * hf;
            palW[h0] += pw * (1.0 - hf); palW[h1] += pw * hf;
            wSum += w;
        }
    }
    srcMean /= wSum; refMean /= wSum;
    vec3 srcStd = sqrt(max(srcSq / wSum - srcMean * srcMean,
                           vec3(0.0006)));
    vec3 refStd = sqrt(max(refSq / wSum - refMean * refMean,
                           vec3(0.0006)));
    srcSh /= max(wSh, 0.001); refSh /= max(wSh, 0.001);
    srcMid /= max(wMid, 0.001); refMid /= max(wMid, 0.001);
    srcHi /= max(wHi, 0.001); refHi /= max(wHi, 0.001);
    if (!reference_connected) {
        vec3 m; vec3 sd; vec3 sh; vec3 mid; vec3 hi;
        cm_style_target(m, sd, sh, mid, hi);
        refMean = cm_to_opp(m); refStd = vec3(sd.x, sd.y, sd.z);
        refSh = sh; refMid = mid; refHi = hi;
        for (int i = 0; i < 6; ++i) {
            refPal[i] = mix(sh, hi, float(i) / 5.0) * max(palW[i], 0.001);
        }
        for (int i = 0; i < 8; ++i) {
            float c = (float(i) + 0.5) / 8.0;
            refHist[i] = exp(-pow((c - pow(m.x, 0.4545)) * 2.4, 2.0));
        }
    }
    float ts = 1.0 - temporalSmooth * 0.006;
    int mode = int(floor(matchMode + 0.5));
    float lum0 = clamp(fx_luma(orig.rgb), 0.0, 1.0);
    vec3 rgb = orig.rgb;
    if (mode == 0 || mode == 1) {
        vec3 opp = cm_to_opp(rgb);
        vec3 spread = clamp(refStd / srcStd, vec3(0.4), vec3(2.4));
        spread.x = mix(1.0, spread.x, contrastAmount * 0.01 * ts);
        spread.yz = mix(vec2(1.0), spread.yz,
                        saturationAmount * 0.01 * ts);
        vec3 meanMix = vec3(
            mix(srcMean.x, refMean.x, exposureAmount * 0.01),
            mix(srcMean.y, refMean.y, whiteBalanceAmount * 0.01),
            mix(srcMean.z, refMean.z, whiteBalanceAmount * 0.01));
        vec3 matched = (opp - srcMean) * spread + meanMix;
        vec3 matchedRgb = cm_from_opp(matched);
        rgb = mix(rgb, matchedRgb, colorAmount * 0.01);
        float lNow = max(fx_luma(rgb), 0.001);
        float lWant = mix(lNow, lNow * clamp(refMean.x /
                          max(srcMean.x, 0.01), 0.45, 2.2),
                          lumaAmount * 0.006);
        rgb *= lWant / lNow;
    }
    if (mode == 0 || mode == 2) {
        float disp = pow(lum0, 0.4545);
        float cdfS = 0.0; float totS = 0.0; float totR = 0.0;
        for (int i = 0; i < 8; ++i) { totS += srcHist[i]; totR += refHist[i]; }
        for (int i = 0; i < 8; ++i) {
            float lo = float(i) / 8.0; float hi = float(i + 1) / 8.0;
            cdfS += srcHist[i] * clamp((disp - lo) / max(hi - lo, 0.001),
                                       0.0, 1.0);
        }
        float q = cdfS / max(totS, 0.001);
        float acc = 0.0; float mapped = disp;
        for (int i = 0; i < 8; ++i) {
            float binW = refHist[i] / max(totR, 0.001);
            if (q >= acc && q <= acc + binW && binW > 0.0001) {
                mapped = (float(i) + (q - acc) / binW) / 8.0;
            }
            acc += binW;
        }
        float newLum = pow(clamp(mapped, 0.0, 1.0), 2.2);
        float k = (mode == 2 ? 0.85 : 0.38) * lumaAmount * 0.01 * ts;
        rgb *= mix(1.0, newLum / max(lum0, 0.01), clamp(k, 0.0, 1.0));
    }
    if (mode == 0 || mode == 3) {
        float soft = max(zoneSoftness * 0.01, 0.05);
        float zSh = 1.0 - smoothstep(0.10, 0.10 + soft * 0.5, lum0);
        float zHi = smoothstep(0.55 - soft * 0.3, 0.85, lum0);
        float zMid = clamp(1.0 - zSh - zHi, 0.0, 1.0);
        vec3 shift = (refSh - srcSh) * zSh * shadowZoneAmount +
                     (refMid - srcMid) * zMid * midtoneZoneAmount +
                     (refHi - srcHi) * zHi * highlightZoneAmount;
        rgb += shift * 0.0075 * ts;
    }
    if (mode == 0 || mode == 4) {
        vec3 hsv = fx_rgb2hsv(fx_srgb(max(orig.rgb, vec3(0.0))));
        float hb = hsv.x * 6.0;
        int h0 = int(floor(hb)) % 6;
        int h1 = (h0 + 1) % 6;
        float hf = fract(hb);
        vec3 palSrc = mix(srcPal[h0] / max(palW[h0], 0.001),
                          srcPal[h1] / max(palW[h1], 0.001), hf);
        vec3 palRef = mix(refPal[h0] / max(palW[h0], 0.001),
                          refPal[h1] / max(palW[h1], 0.001), hf);
        float pw = paletteAmount * 0.01 *
                   mix(1.0, 0.5, paletteSoftness * 0.01) *
                   smoothstep(0.05, 0.4, hsv.y) * ts;
        rgb += (palRef - palSrc) * pw * (mode == 4 ? 1.4 : 0.8);
    }
    rgb = mix(rgb, rgb + (refSh - srcSh),
              blackPointMatch * 0.005 * (1.0 - lum0));
    rgb = mix(rgb, rgb + (refHi - srcHi),
              whitePointMatch * 0.005 * lum0);
    if (skinProtect > 0.5) {
        vec3 hsv = fx_rgb2hsv(fx_srgb(max(orig.rgb, vec3(0.0))));
        float dh = abs(hsv.x * 360.0 - skinHueCenter);
        dh = min(dh, 360.0 - dh);
        float skinW = (1.0 - smoothstep(skinHueWidth * 0.5,
                                        skinHueWidth, dh)) *
                      smoothstep(0.08, 0.3, hsv.y) *
                      smoothstep(0.10, 0.35, hsv.z);
        rgb = mix(rgb, orig.rgb, skinW * skinAmount * 0.01);
    }
    rgb = mix(rgb, orig.rgb,
              highlightProtect * 0.01 * smoothstep(0.7, 1.0, lum0));
    rgb = mix(rgb, orig.rgb,
              shadowProtect * 0.01 * (1.0 - smoothstep(0.0, 0.22, lum0)));
    rgb += (orig.rgb - blurredSrc.rgb) * detailProtect * 0.006;
    float curveLum = matchCurve(clamp(fx_luma(rgb), 0.0, 1.0));
    rgb = mix(rgb, rgb * curveLum / max(fx_luma(rgb), 0.01),
              curveAmount * 0.01);
    float eff = intensity <= 100.0 ? intensity * 0.01 :
                1.0 + (intensity - 100.0) * 0.005;
    rgb = orig.rgb + (rgb - orig.rgb) * eff;
    float over = max(max(rgb.r, rgb.g), rgb.b) - 1.0;
    if (over > 0.0) {
        rgb = mix(rgb, rgb / (1.0 + over), gamutProtect * 0.01);
    }
    rgb = max(rgb, vec3(0.0));
    int view = int(floor(viewMode + 0.5));
    float alpha = orig.a;
    if (view == 1 || (view == 2 && uv.x > splitPosition * 0.01)) {
        vec4 ref = reference_connected ?
            fx_straight(textureLod(reference, uv, 0.0)) : orig;
        rgb = mix(orig.rgb, ref.rgb, referenceOpacity * 0.01);
        alpha = mix(orig.a, ref.a, referenceOpacity * 0.01);
    } else if (view == 3) {
        float band = clamp(floor(uv.x * 6.0) / 5.0, 0.0, 1.0);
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
    rgb = bk_grade(rgb);
    rgb = bk_texture(uv, rgb);
    return bk_finish(orig, rgb, alpha);
}
""", None, ("fxa", "fxb")),
    ],
    margin=0,
)


# ==========================================================================
# 3. AI Depth of Field — original controls first, in original order.
# ==========================================================================
plugin(
    slug="ai-depth-of-field", name="AI Depth of Field",
    category="BASKl Blur",
    summary=("Depth-aware bokeh blur from estimated pseudo-depth: "
             "auto focus on the subject, near/far radius, shaped "
             "highlight bokeh and focus clarity."),
    params=[
        B("differentRadius", "Different Radius Near/Far", False),
        F("radius", "Radius", 30, 0, 100),
        F("radiusFar", "Radius Far", 30, 0, 100),
        F("aspectRatio", "Aspect Ratio", 1.0, 0, 2),
        F("highlightGlow", "Highlight Glow (%)", 10, 0, 100),
        F("qualityPct", "Quality (%)", 100, 10, 100),
        B("autoFocus", "Auto Focus on Subject", True),
        B("showFocusMask", "Show Focus Mask", False),
        B("focusByPoint", "Focus By Point", False),
        Pt("focusPoint", "Focus Point", [0.5, 0.5]),
        F("focusDistance", "Focus Distance", 50, 0, 100),
        F("focusRegionSize", "Focus Region Size", 5, 0.1, 50),
        F("depthQuality", "Depth Quality", 3, 1, 5),
        B("focusClarityEnable", "Enable Focus Clarity", True),
        F("focusClarityAmount", "Focus Clarity Amount", 500, 100, 1000),
        E("bokehShape", "Bokeh Shape",
          ["Round", "Hexagon", "Square", "Triangle", "Anamorphic Oval"], 0),
        F("bokehRotation", "Bokeh Rotation (deg)", 0, -90, 90),
        F("bokehEdge", "Bokeh Edge Brightness (%)", 35, 0, 100),
        F("highlightThreshold", "Highlight Threshold (%)", 55, 0, 95),
        C("bokehTint", "Bokeh Tint", "#FFE9C9"),
        F("bokehTintAmount", "Bokeh Tint Amount (%)", 12, 0, 80),
        F("chromaticAmount", "Chromatic Fringe (%)", 18, 0, 100),
        F("edgeBleed", "Edge Bleed (%)", 30, 0, 100),
        E("depthSource", "Depth Source", DEPTH_SRC, 0),
        B("invertDepth", "Invert Depth", False),
        F("nearPoint", "Depth Near Point (%)", 95, 50, 100),
        F("farPoint", "Depth Far Point (%)", 5, 0, 50),
        F("depthContrast", "Depth Contrast (%)", 20, -50, 120),
        F("depthGamma", "Depth Gamma", 1.0, 0.4, 2.2),
        F("depthSmooth", "Depth Edge Smooth (px)", 9, 2, 32),
        B("showDepth", "Show Depth Map", False),
        B("animateFocus", "Animate Focus Pull", False),
        F("focusPullSpeed", "Focus Pull Speed (cycles/s)", 0.08, 0, 1),
        F("focusPullRange", "Focus Pull Range (%)", 30, 0, 90),
        F("glowAmount", "Glow (%)", 14, 0, 100),
        F("splitPosition", "Split Position (%)", 50, 5, 95),
        B("splitCompare", "Split Compare", False),
        Curve("depthCurve", "Depth Curve"),
        F("curveAmount", "Curve Amount (%)", 0, 0, 100),
    ] + finish_params(grain=4, vignette=12),
    preset_list=presets(
        ("Default", {}),
        ("Portrait Cream", {"radius": 42, "highlightGlow": 22,
                            "bokehEdge": 22, "focusRegionSize": 7}),
        ("Anamorphic Cinema", {"aspectRatio": 0.55, "bokehShape": 4,
                               "radius": 48, "highlightGlow": 34,
                               "chromaticAmount": 35}),
        ("Miniature World", {"radius": 62, "focusRegionSize": 2,
                             "saturation": 122, "contrast": 14}),
        ("Macro Melt", {"radius": 78, "focusRegionSize": 1.2,
                        "highlightGlow": 30, "bokehEdge": 55}),
        ("Night Bokeh", {"radius": 55, "highlightGlow": 75,
                         "highlightThreshold": 38, "bokehShape": 1,
                         "brightness": -6}),
        ("Foreground Frame", {"differentRadius": True, "radius": 70,
                              "radiusFar": 18}),
        ("Background Only", {"differentRadius": True, "radius": 6,
                             "radiusFar": 58}),
        ("Focus Pull Loop", {"animateFocus": True,
                             "focusPullSpeed": 0.12,
                             "focusPullRange": 55, "radius": 45}),
        ("Deep Focus Clean", {"radius": 8, "focusRegionSize": 22,
                              "highlightGlow": 4}),
        ("Dreamy Soft", {"radius": 38, "glowAmount": 48,
                         "highlightGlow": 40, "contrast": -10,
                         "saturation": 108}),
        ("Square Aperture", {"bokehShape": 2, "radius": 52,
                             "bokehRotation": 18,
                             "highlightGlow": 45}),
        ("Focus Mask Check", {"showFocusMask": True, "radius": 45}),
        ("Depth Map Check", {"showDepth": True}),
    ),
    passes=[
        (COMMON + r"""
vec4 aurea_main(vec2 uv) {
    float qScale = mix(0.6, 1.7, (depthQuality - 1.0) / 4.0);
    return fx_blur_src(uv, depthSmooth * qScale, 32);
}
""", 0.5, ()),
        (COMMON + r"""
vec4 aurea_main(vec2 uv) {
    return fx_blur_src(uv, 44.0, 28);
}
""", 0.25, ()),
        (COMMON + r"""
float dof_depth(vec2 uv, vec4 orig) {
    vec4 blurred = fx_straight(textureLod(fxa, uv, 0.0));
    vec4 wide = fx_straight(textureLod(fxb, uv, 0.0));
    float d = bk_depth(uv, orig, blurred, wide, depthSource,
                       invertDepth, nearPoint, farPoint,
                       depthContrast, depthGamma);
    d = mix(d, depthCurve(clamp(d, 0.0, 1.0)), curveAmount * 0.01);
    return d;
}
float dof_focus_depth(vec2 uv) {
    float fd = 1.0 - focusDistance * 0.01;
    if (focusByPoint > 0.5 && autoFocus < 0.5) {
        vec4 o = fx_straight(fx_src(focusPoint));
        fd = dof_depth(focusPoint, o);
    } else if (autoFocus > 0.5) {
        float wsum = 0.0; float dsum = 0.0;
        for (int gy = -1; gy <= 1; ++gy) {
            for (int gx = -1; gx <= 1; ++gx) {
                vec2 p = vec2(0.5) + vec2(float(gx), float(gy)) * 0.13;
                vec4 o = fx_straight(fx_src(p));
                vec4 b = fx_straight(textureLod(fxa, p, 0.0));
                vec4 w = fx_straight(textureLod(fxb, p, 0.0));
                float sal = bk_saliency(p, o, b, w) + 0.08;
                dsum += dof_depth(p, o) * sal;
                wsum += sal;
            }
        }
        fd = dsum / max(wsum, 1e-5);
    }
    if (animateFocus > 0.5) {
        float t = aurea.time.x * focusPullSpeed * 6.2831853;
        fd = clamp(fd + sin(t) * focusPullRange * 0.005, 0.0, 1.0);
    }
    return fd;
}
float dof_coc(float depth, float focusDepth) {
    float region = mix(0.015, 0.42,
                       clamp(focusRegionSize / 50.0, 0.0, 1.0));
    float delta = depth - focusDepth;
    float mag = clamp((abs(delta) - region * 0.5) /
                      max(0.55 - region * 0.5, 0.08), 0.0, 1.0);
    mag = pow(mag, 0.8);
    return delta >= 0.0 ? mag : -mag;
}
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    vec4 wide = fx_straight(textureLod(fxb, uv, 0.0));
    float focusDepth = dof_focus_depth(uv);
    float depth = dof_depth(uv, orig);
    float coc = dof_coc(depth, focusDepth);
    float scale = max(aurea.region.w, 360.0) / 1080.0;
    float nearPx = radius * 1.15 * scale;
    float farPx = (differentRadius > 0.5 ? radiusFar : radius) *
                  1.15 * scale;
    float myRadius = coc >= 0.0 ? coc * nearPx : -coc * farPx;
    int taps = int(clamp(12.0 + qualityPct * 0.44, 12.0, 56.0));
    float gatherR = max(nearPx, farPx);
    vec3 sum = orig.rgb; float wsum = 1.0;
    float rot = bokehRotation * 0.0174533;
    int shape = int(floor(bokehShape + 0.5));
    for (int i = 0; i < 56; ++i) {
        if (i >= taps) break;
        float t = (float(i) + 0.5) / float(taps);
        float a = float(i) * 2.39996323 + rot;
        vec2 dir = vec2(cos(a), sin(a));
        float rr = gatherR * sqrt(t);
        vec2 offPx = dir * rr;
        offPx.y *= max(aspectRatio, 0.05);
        if (shape == 4) offPx.x *= 0.62;
        vec2 suv = uv + fx_uv(offPx);
        vec4 s = fx_straight(fx_src(suv));
        float sDepth = dof_depth(suv, s);
        float sCoc = dof_coc(sDepth, focusDepth);
        float sRadius = sCoc >= 0.0 ? sCoc * nearPx : -sCoc * farPx;
        float distPx = length(offPx);
        float cover = smoothstep(sRadius + 2.0, max(sRadius - 2.0, 0.0),
                                 distPx);
        float shapeW = 1.0;
        if (shape == 1) shapeW = 0.82 + 0.18 * cos(a * 6.0);
        else if (shape == 2) shapeW = 0.80 + 0.20 * cos(a * 4.0);
        else if (shape == 3) shapeW = 0.78 + 0.22 * cos(a * 3.0);
        float rim = mix(1.0, 0.55 + 1.1 * t, bokehEdge * 0.01);
        float depthGate = mix(1.0,
            exp(-abs(sDepth - depth) * 5.0), 1.0 - edgeBleed * 0.01);
        float w = cover * shapeW * rim * depthGate;
        w *= smoothstep(0.0, 6.0, max(myRadius, sRadius) + 1.0);
        float sl = fx_luma(s.rgb);
        float boost = 1.0 + highlightGlow * 0.06 *
            smoothstep(highlightThreshold * 0.01, 1.0,
                       clamp(sl, 0.0, 1.0)) * abs(sCoc);
        vec3 scol = s.rgb * boost;
        scol = mix(scol, scol * bokehTint.rgb * 1.6,
                   bokehTintAmount * 0.01 * abs(sCoc));
        sum += scol * w * s.a;
        wsum += w * s.a;
    }
    vec3 rgb = sum / max(wsum, 1e-5);
    float blurMix = smoothstep(0.5, 7.0, myRadius);
    rgb = mix(orig.rgb, rgb, blurMix);
    if (focusClarityEnable > 0.5) {
        float clarity = exp(-abs(coc) * focusClarityAmount * 0.012);
        rgb = mix(rgb, orig.rgb, clamp(clarity, 0.0, 1.0) * 0.92);
    }
    if (chromaticAmount > 0.5 && myRadius > 1.0) {
        vec2 cdir = uv - vec2(0.5);
        float cl = max(length(cdir), 0.001);
        vec2 coff = fx_uv(cdir / cl * myRadius * chromaticAmount *
                          0.004);
        rgb.r = mix(rgb.r, fx_straight(fx_src(uv + coff)).r,
                    blurMix * 0.6);
        rgb.b = mix(rgb.b, fx_straight(fx_src(uv - coff)).b,
                    blurMix * 0.6);
    }
    rgb += wide.rgb * glowAmount * 0.0035 *
           smoothstep(0.35, 0.9, fx_luma(wide.rgb));
    float alpha = orig.a;
    if (showFocusMask > 0.5) {
        rgb = vec3(1.0 - clamp(abs(coc), 0.0, 1.0));
        alpha = 1.0;
    } else if (showDepth > 0.5) {
        rgb = vec3(depth);
        alpha = 1.0;
    } else if (splitCompare > 0.5 && uv.x > splitPosition * 0.01) {
        rgb = orig.rgb;
    }
    rgb = bk_grade(rgb);
    rgb = bk_texture(uv, rgb);
    return bk_finish(orig, rgb, alpha);
}
""", None, ("fxa", "fxb")),
    ],
    margin=320,
)


# ==========================================================================
# 4. Diffusae — generative redraw. Original controls first: Model, Prompt,
#    Negative Prompt, Strength, Quality, Seed, ControlNet, Guidance...
#    Text prompts become Prompt Style selectors (no text in a shader).
# ==========================================================================
PROMPT_STYLES = ["Cinematic Photo", "Anime", "Oil Painting", "Cyberpunk",
                 "Watercolour", "Fantasy Matte", "Comic Ink",
                 "Golden Illustration", "Dark Gothic", "Pastel Dream"]

plugin(
    slug="diffusae", name="Diffusae", category="BASKl Glow",
    summary=("Redraws the layer in a chosen prompt style while keeping "
             "the composition: painterly abstraction, palette "
             "quantisation and seeded detail synthesis, conditioned "
             "by model mode (depth, edge, layout)."),
    params=[
        E("model", "Model",
          ["Fast SD 2.1 (Turbo)", "Fast SD 1.5 (LCM)", "SD 1.5", "SD 2.1",
           "SD 2 (Depth)", "Instruct Pix2Pix", "Illusion Diffusion",
           "ControlNet (Scribble)", "ControlNet (Canny)",
           "Temporal Consistency", "Fast SDXL"], 0),
        E("promptStyle", "Prompt Style", PROMPT_STYLES, 0),
        F("promptStrength", "Prompt Strength", 100, 0, 200),
        E("promptStyle2", "Prompt Style 2", PROMPT_STYLES, 2),
        F("promptStrength2", "Prompt 2 Strength", 0, 0, 200),
        F("negativeStrength", "Negative Prompt Strength (%)", 35, 0, 100),
        F("strength", "Strength (%)", 70, 0, 100),
        E("qualitySteps", "Quality",
          ["Normal", "High", "Very High", "Custom"], 0),
        F("customSteps", "Custom Steps", 20, 1, 49),
        F("generationSeed", "Seed (-1 = Random)", 42, -1, 999),
        F("controlNetStrength", "ControlNet Strength (%)", 150, 0, 200),
        F("guidanceStart", "Guidance Start (%)", 0, 0, 100),
        F("guidanceEnd", "Guidance End (%)", 100, 0, 100),
        F("guidanceScale", "Guidance Scale", 7.5, 0, 50),
        F("imageGuidance", "Image Guidance Scale", 1.35, 0, 10),
        E("scheduler", "Scheduler",
          ["Auto", "Euler", "DDIM", "Heun", "LCM", "DPM Multistep"], 0),
        E("internalRenderSize", "Internal Render Size",
          ["Auto", "512", "768", "1024", "1536", "Same as Layer"], 0),
        E("resizeMethod", "Resize Method",
          ["Auto", "Fastest", "Balanced", "Highest Resolution"], 0),
        F("abstractionAmount", "Abstraction (%)", 62, 0, 100),
        F("brushSize", "Brush Size (px)", 9, 2, 32),
        F("paletteBands", "Palette Bands", 9, 3, 24),
        F("paletteAmount", "Palette Flatten (%)", 45, 0, 100),
        F("detailSynthesis", "Detail Synthesis (%)", 42, 0, 100),
        F("edgeLines", "Edge Lines (%)", 26, 0, 100),
        C("edgeColor", "Edge Line Colour", "#1A1410"),
        F("styleSaturation", "Style Saturation (%)", 112, 0, 200),
        F("styleHueShift", "Style Hue Shift (deg)", 0, -90, 90),
        F("depthShading", "Depth Shading (%)", 30, 0, 100),
        F("illusionScale", "Illusion Pattern Scale", 14, 4, 48),
        F("scribbleAmount", "Scribble Texture (%)", 30, 0, 100),
        F("temporalAmount", "Temporal Steadiness (%)", 70, 0, 100),
        B("animateDetail", "Animate Detail", False),
        F("glowAmount", "Glow (%)", 16, 0, 100),
        B("splitCompare", "Split Compare", False),
        F("splitPosition", "Split Position (%)", 50, 5, 95),
    ] + finish_params(grain=4, vignette=10),
    preset_list=presets(
        ("Default", {}),
        ("Anime Redraw", {"promptStyle": 1, "strength": 82,
                          "abstractionAmount": 78, "edgeLines": 55,
                          "paletteBands": 7, "styleSaturation": 125}),
        ("Oil Painting", {"promptStyle": 2, "strength": 85,
                          "brushSize": 14, "detailSynthesis": 60,
                          "paletteAmount": 55}),
        ("Cyberpunk City", {"promptStyle": 3, "strength": 80,
                            "glowAmount": 55, "styleSaturation": 140,
                            "temperature": -14}),
        ("Watercolour Wash", {"promptStyle": 4, "strength": 78,
                              "abstractionAmount": 72,
                              "edgeLines": 18, "contrast": -10,
                              "brightness": 6}),
        ("Fantasy Matte", {"promptStyle": 5, "model": 4,
                           "strength": 84, "depthShading": 65,
                           "glowAmount": 35}),
        ("Comic Ink", {"promptStyle": 6, "model": 8, "strength": 86,
                       "edgeLines": 80, "paletteBands": 6,
                       "contrast": 18}),
        ("Scribble to Image", {"model": 7, "strength": 88,
                               "scribbleAmount": 75, "edgeLines": 45}),
        ("Illusion Layout", {"model": 6, "strength": 90,
                             "illusionScale": 20,
                             "controlNetStrength": 180}),
        ("Instruct: Winter", {"model": 5, "promptStyle": 9,
                              "imageGuidance": 2.2, "strength": 65,
                              "temperature": -30, "brightness": 8}),
        ("Golden Illustration", {"promptStyle": 7, "strength": 82,
                                 "temperature": 22, "glowAmount": 40}),
        ("Dark Gothic", {"promptStyle": 8, "strength": 84,
                         "brightness": -12, "contrast": 26,
                         "saturation": 70}),
        ("Subtle Enhance", {"strength": 32, "abstractionAmount": 30,
                            "detailSynthesis": 55,
                            "negativeStrength": 70}),
        ("Wild Dream", {"strength": 96, "guidanceScale": 16,
                        "promptStyle": 3, "promptStyle2": 5,
                        "promptStrength2": 90,
                        "detailSynthesis": 85, "animateDetail": True}),
    ),
    passes=[
        (COMMON + r"""
vec4 aurea_main(vec2 uv) {
    return bk_bilateral_src(uv, brushSize * 1.15, 28, 14.0);
}
""", 0.5, ()),
        (COMMON + r"""
vec4 aurea_main(vec2 uv) {
    return fx_blur_src(uv, 40.0, 28);
}
""", 0.25, ()),
        (COMMON + r"""
void df_style(float style, out float hue, out float sat,
              out vec3 shadowTint, out vec3 highTint, out float flatAmt) {
    int s = int(floor(style + 0.5));
    hue = 0.0; sat = 1.08; flatAmt = 0.4;
    shadowTint = vec3(0.05, 0.09, 0.12);
    highTint = vec3(0.95, 0.80, 0.60);
    if (s == 1) {
        sat = 1.28; flatAmt = 0.85;
        shadowTint = vec3(0.10, 0.12, 0.30);
        highTint = vec3(1.0, 0.92, 0.85);
    } else if (s == 2) {
        hue = 6.0; sat = 1.18; flatAmt = 0.65;
        shadowTint = vec3(0.10, 0.07, 0.05);
        highTint = vec3(0.98, 0.85, 0.62);
    } else if (s == 3) {
        hue = -18.0; sat = 1.45; flatAmt = 0.55;
        shadowTint = vec3(0.02, 0.05, 0.18);
        highTint = vec3(1.0, 0.35, 0.85);
    } else if (s == 4) {
        sat = 0.92; flatAmt = 0.7;
        shadowTint = vec3(0.30, 0.36, 0.48);
        highTint = vec3(0.98, 0.96, 0.90);
    } else if (s == 5) {
        hue = 10.0; sat = 1.22; flatAmt = 0.6;
        shadowTint = vec3(0.06, 0.10, 0.16);
        highTint = vec3(1.0, 0.78, 0.45);
    } else if (s == 6) {
        sat = 1.3; flatAmt = 0.9;
        shadowTint = vec3(0.03, 0.03, 0.06);
        highTint = vec3(1.0, 0.95, 0.80);
    } else if (s == 7) {
        hue = 14.0; sat = 1.25; flatAmt = 0.62;
        shadowTint = vec3(0.16, 0.08, 0.10);
        highTint = vec3(1.0, 0.72, 0.32);
    } else if (s == 8) {
        sat = 0.62; flatAmt = 0.58;
        shadowTint = vec3(0.02, 0.03, 0.05);
        highTint = vec3(0.75, 0.78, 0.85);
    } else if (s == 9) {
        sat = 0.85; flatAmt = 0.66;
        shadowTint = vec3(0.38, 0.34, 0.48);
        highTint = vec3(1.0, 0.88, 0.92);
    }
    shadowTint = fx_lin(shadowTint);
    highTint = fx_lin(highTint);
}
vec3 df_kuwahara(vec2 uv, vec3 centre) {
    float r = max(brushSize, 1.0);
    vec3 sum = vec3(0.0); float wsum = 0.0;
    for (int i = 0; i < 8; ++i) {
        float a = float(i) * 0.78539816;
        vec2 dir = vec2(cos(a), sin(a));
        vec3 s1 = fx_straight(textureLod(fxa,
                    uv + fx_uv(dir * r * 0.55), 0.0)).rgb;
        vec3 s2 = fx_straight(textureLod(fxa,
                    uv + fx_uv(dir * r), 0.0)).rgb;
        vec3 sector = (s1 + s2) * 0.5;
        float variance = length(s2 - s1) + length(sector - centre) * 0.6;
        float w = 1.0 / (1.0 + pow(variance * 9.0, 2.0));
        sum += sector * w; wsum += w;
    }
    return sum / max(wsum, 1e-5);
}
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    vec4 blurred = fx_straight(textureLod(fxa, uv, 0.0));
    vec4 wide = fx_straight(textureLod(fxb, uv, 0.0));
    int mdl = int(floor(model + 0.5));
    float steps = qualitySteps < 0.5 ? 14.0 :
        (qualitySteps < 1.5 ? 22.0 :
        (qualitySteps < 2.5 ? 32.0 : customSteps));
    float stepK = clamp(steps / 22.0, 0.5, 1.6);
    vec2 auv = uv;
    float block = internalRenderSize < 0.5 ? 0.0 :
        (internalRenderSize < 1.5 ? 512.0 :
        (internalRenderSize < 2.5 ? 768.0 :
        (internalRenderSize < 3.5 ? 1024.0 :
        (internalRenderSize < 4.5 ? 1536.0 : 0.0))));
    if (block > 1.0) {
        vec2 cells = vec2(block * bk_aspect(), block);
        if (resizeMethod > 2.5) cells = vec2(block, block / bk_aspect());
        else if (resizeMethod > 0.5 && resizeMethod < 1.5)
            cells = vec2(block, block);
        auv = (floor(uv * cells) + 0.5) / cells;
    }
    vec3 base = df_kuwahara(auv, blurred.rgb);
    float abstractK = abstractionAmount * 0.01 * stepK;
    if (mdl == 5) abstractK *= clamp(1.6 - imageGuidance * 0.45,
                                     0.25, 1.2);
    if (mdl == 0 || mdl == 1) abstractK *= 0.88;
    if (mdl == 10) abstractK *= 1.08;
    vec3 rgb = mix(blurred.rgb, base, clamp(abstractK, 0.0, 1.0));
    float lum = clamp(fx_luma(rgb), 0.0, 1.0);
    float bands = max(paletteBands, 2.0);
    float disp = pow(lum, 0.4545);
    float q = (floor(disp * bands) + 0.5) / bands;
    float qSmooth = mix(disp, q, paletteAmount * 0.01);
    rgb *= pow(qSmooth, 2.2) / max(lum, 0.01);
    float hue1; float sat1; vec3 sh1; vec3 hi1; float flat1;
    float hue2; float sat2; vec3 sh2; vec3 hi2; float flat2;
    df_style(promptStyle, hue1, sat1, sh1, hi1, flat1);
    df_style(promptStyle2, hue2, sat2, sh2, hi2, flat2);
    float w2 = promptStrength2 / max(promptStrength + promptStrength2,
                                     1.0);
    float styleHue = mix(hue1, hue2, w2) + styleHueShift;
    float styleSat = mix(sat1, sat2, w2) * styleSaturation * 0.01;
    vec3 shadowTint = mix(sh1, sh2, w2);
    vec3 highTint = mix(hi1, hi2, w2);
    float flatK = mix(flat1, flat2, w2);
    float guideK = clamp(guidanceScale / 7.5, 0.15, 2.4);
    float lum2 = clamp(fx_luma(rgb), 0.0, 1.0);
    vec3 tinted = mix(shadowTint, highTint, pow(lum2, 0.6)) *
                  (0.25 + lum2 * 1.15);
    rgb = mix(rgb, tinted, flatK * 0.34 * guideK *
              clamp(promptStrength * 0.01, 0.0, 1.6));
    vec3 hsv = fx_rgb2hsv(fx_srgb(max(rgb, vec3(0.0))));
    hsv.x = fract(hsv.x + styleHue / 360.0);
    hsv.y = clamp(hsv.y * styleSat, 0.0, 1.0);
    rgb = fx_lin(fx_hsv2rgb(hsv));
    float seedVal = generationSeed < -0.5 ?
        floor(aurea.time.y) : generationSeed;
    float timeK = animateDetail > 0.5 ?
        aurea.time.x * (1.0 - temporalAmount * 0.008) : 0.0;
    vec2 np = fx_px(uv) * 0.045 + seedVal * 0.731 + timeK * 1.7;
    float sched = scheduler;
    float detailNoise;
    if (sched > 0.5 && sched < 1.5) {
        detailNoise = fx_fbm(np * 1.6, 4);
    } else if (sched > 1.5 && sched < 2.5) {
        detailNoise = fx_noise(np * 3.0);
    } else if (sched > 2.5 && sched < 3.5) {
        detailNoise = fx_fbm(np * 0.8, 3);
    } else if (sched > 3.5 && sched < 4.5) {
        detailNoise = fx_hash(floor(np * 6.0));
    } else if (sched > 4.5) {
        detailNoise = fx_fbm(np * 2.4, 5);
    } else {
        detailNoise = fx_fbm(np, 4);
    }
    float edge = clamp(abs(fx_luma(orig.rgb) - fx_luma(blurred.rgb)) *
                       6.0, 0.0, 1.0);
    float guideWindow = smoothstep(guidanceStart * 0.01,
                                   guidanceStart * 0.01 + 0.25, lum2) *
                        (1.0 - smoothstep(guidanceEnd * 0.01 - 0.25,
                                          guidanceEnd * 0.01, lum2) *
                         step(guidanceEnd, 99.0));
    float negK = guidanceScale > 1.0 ?
        1.0 - negativeStrength * 0.004 : 1.0;
    rgb *= 1.0 + (detailNoise - 0.5) * detailSynthesis * 0.01 *
           stepK * guideWindow * negK * (0.35 + edge * 1.1);
    float depth = bk_depth(uv, orig, blurred, wide, 0.0, 0.0,
                           95.0, 5.0, 18.0, 1.0);
    float depthK = depthShading * 0.01 * (mdl == 4 ? 1.8 : 0.7);
    rgb *= 0.82 + depth * 0.36 * depthK + (1.0 - depthK) * 0.18;
    if (mdl == 6) {
        float pat = sin((uv.x * bk_aspect() + uv.y) *
                        illusionScale * 6.2831) * 0.5 + 0.5;
        float layoutVal = clamp(fx_luma(wide.rgb) * 1.6, 0.0, 1.0);
        float ill = mix(pat, layoutVal, clamp(controlNetStrength *
                                           0.005, 0.0, 1.0));
        rgb = mix(rgb, rgb * (0.55 + ill * 0.9), 0.55);
    }
    if (mdl == 7) {
        float hatch = sin((fx_px(uv).x + fx_px(uv).y) * 0.55 +
                          detailNoise * 6.0) * 0.5 + 0.5;
        rgb *= 1.0 - (1.0 - hatch) * scribbleAmount * 0.006 *
               (1.0 - lum2);
    }
    float lineK = edgeLines * 0.01 * (mdl == 8 ? 1.9 : 1.0) *
                  clamp(controlNetStrength * 0.008, 0.3, 1.6);
    rgb = mix(rgb, edgeColor.rgb, clamp(edge * lineK, 0.0, 0.92));
    rgb += wide.rgb * glowAmount * 0.004 *
           smoothstep(0.35, 0.9, fx_luma(wide.rgb));
    float strengthK = strength * 0.01;
    if (mdl == 5) strengthK *= clamp(1.5 - imageGuidance * 0.35,
                                     0.4, 1.2);
    if (mdl == 9) strengthK *= 0.92;
    rgb = mix(orig.rgb, rgb, clamp(strengthK, 0.0, 1.0));
    if (splitCompare > 0.5 && uv.x > splitPosition * 0.01)
        rgb = orig.rgb;
    rgb = bk_grade(rgb);
    rgb = bk_texture(uv, rgb);
    return bk_finish(orig, rgb, orig.a);
}
""", None, ("fxa", "fxb")),
    ],
    margin=160,
)


# ==========================================================================
# 5. Quick Matte — AI subject cutout. Original controls first: Output,
#    Refine Edges, Resolution, Despill, Threshold, Feather, Invert.
# ==========================================================================
plugin(
    slug="quick-matte", name="Quick Matte", category="BASKl Keying",
    summary=("Cuts out the main subject with an estimated subject "
             "matte (background model, centre prior and saliency), "
             "edge refinement, despill, threshold and feather."),
    params=[
        E("outputMode", "Output",
          ["Cutout", "Matte", "On Background", "Split Compare"], 0),
        E("refineEdges", "Refine Edges",
          ["None", "Full Image", "Patches"], 0),
        E("analysisResolution", "Resolution",
          ["256", "512", "768", "1024"], 1),
        B("preview256", "256 at Non-Full Res", False),
        F("despillStrength", "Despill Strength", 0.0, 0, 1),
        F("threshold", "Threshold", 0.5, 0, 1),
        F("feather", "Feather", 0, 0, 50),
        B("invertMatte", "Invert Matte", False),
        F("subjectBias", "Subject Bias (%)", 52, 0, 100),
        F("centerPrior", "Centre Subject Prior (%)", 55, 0, 100),
        F("bgTolerance", "Background Tolerance (%)", 42, 0, 100),
        F("colorSensitivity", "Colour Sensitivity (%)", 65, 0, 100),
        F("edgeContrast", "Edge Contrast (%)", 55, 0, 100),
        F("detailRecovery", "Detail Recovery (%)", 50, 0, 100),
        F("hairDetail", "Hair Detail (%)", 45, 0, 100),
        F("guidedRadius", "Refine Radius (px)", 6, 1, 24),
        F("choke", "Choke (px)", 0, -8, 8),
        F("blackClip", "Black Clip (%)", 8, 0, 60),
        F("whiteClip", "White Clip (%)", 92, 40, 100),
        F("matteGamma", "Matte Gamma", 1.0, 0.4, 2.5),
        F("matteSmooth", "Matte Smooth (%)", 35, 0, 100),
        E("spillMode", "Spill Colour", ["Auto", "Green", "Blue"], 0),
        C("spillColor", "Spill Replacement Colour", "#8A7A68"),
        F("spillReplace", "Spill Replace (%)", 35, 0, 100),
        F("lightWrap", "Light Wrap (%)", 22, 0, 100),
        C("wrapColor", "Light Wrap Colour", "#DCE8F5"),
        F("shadowAmount", "Contact Shadow (%)", 0, 0, 100),
        F("shadowOffsetX", "Shadow Offset X (px)", 10, -60, 60),
        F("shadowOffsetY", "Shadow Offset Y (px)", 14, -60, 60),
        F("shadowBlur", "Shadow Blur (px)", 18, 0, 80),
        C("shadowColor", "Shadow Colour", "#101418"),
        C("bgColor", "Background Colour", "#2E7D96"),
        F("bgGradient", "Background Gradient (%)", 45, 0, 100),
        F("fgSaturation", "Foreground Saturation (%)", 100, 0, 180),
        F("fgBrightness", "Foreground Brightness (%)", 0, -40, 40),
        F("splitPosition", "Split Position (%)", 50, 5, 95),
    ] + finish_params(grain=0, vignette=0),
    preset_list=presets(
        ("Default", {}),
        ("Portrait Cutout", {"refineEdges": 2, "hairDetail": 75,
                             "despillStrength": 0.35,
                             "feather": 2, "centerPrior": 70}),
        ("Product on White", {"outputMode": 2, "bgColor": "#F2F2F0",
                              "bgGradient": 12, "shadowAmount": 28,
                              "centerPrior": 65, "threshold": 0.46}),
        ("Product on Colour", {"outputMode": 2, "bgColor": "#E85D3D",
                               "bgGradient": 55, "shadowAmount": 35,
                               "lightWrap": 35}),
        ("Green Screen Clean", {"despillStrength": 0.9,
                                "bgTolerance": 62,
                                "colorSensitivity": 85,
                                "refineEdges": 1, "feather": 1.5}),
        ("Blue Screen Clean", {"despillStrength": 0.85, "spillMode": 2,
                               "bgTolerance": 60,
                               "colorSensitivity": 85,
                               "refineEdges": 1}),
        ("Tight Hair Edge", {"refineEdges": 2, "hairDetail": 90,
                             "detailRecovery": 80, "choke": -1,
                             "edgeContrast": 70}),
        ("Hard Edge Graphic", {"threshold": 0.62, "edgeContrast": 90,
                               "matteSmooth": 8, "feather": 0}),
        ("Soft Dreamy Edge", {"feather": 14, "matteSmooth": 80,
                              "lightWrap": 55, "threshold": 0.44}),
        ("Keep Background", {"invertMatte": True, "threshold": 0.48}),
        ("Matte Check", {"outputMode": 1, "refineEdges": 1}),
        ("Contact Shadow Comp", {"outputMode": 2,
                                 "bgColor": "#3A4652",
                                 "shadowAmount": 55,
                                 "shadowBlur": 26,
                                 "lightWrap": 30}),
        ("Busy Background", {"subjectBias": 68, "centerPrior": 80,
                             "colorSensitivity": 45,
                             "detailRecovery": 65}),
        ("Split Check", {"outputMode": 3, "refineEdges": 1,
                         "despillStrength": 0.4}),
    ),
    passes=[
        (COMMON + r"""
vec4 aurea_main(vec2 uv) {
    float resScale = analysisResolution < 0.5 ? 1.8 :
        (analysisResolution < 1.5 ? 1.25 : (analysisResolution < 2.5 ? 0.9 : 0.65));
    if (preview256 > 0.5) resScale = 1.8;
    return bk_bilateral_src(uv, guidedRadius * resScale, 28, 16.0);
}
""", 0.5, ()),
        (COMMON + r"""
vec4 aurea_main(vec2 uv) {
    return fx_blur_src(uv, 42.0, 28);
}
""", 0.25, ()),
        (COMMON + r"""
vec3 qm_bg_model() {
    vec3 sum = vec3(0.0);
    for (int i = 0; i < 12; ++i) {
        float t = float(i) / 12.0;
        vec2 p;
        if (i < 3) p = vec2(0.06 + t * 2.6, 0.04);
        else if (i < 6) p = vec2(0.06 + (t - 0.25) * 2.6, 0.96);
        else if (i < 9) p = vec2(0.04, 0.15 + (t - 0.5) * 2.4);
        else p = vec2(0.96, 0.15 + (t - 0.75) * 2.4);
        sum += fx_straight(textureLod(fxa, clamp(p, 0.0, 1.0),
                                      0.0)).rgb;
    }
    return sum / 12.0;
}
float qm_matte(vec2 uv, vec4 orig, vec3 bg) {
    vec4 blurred = fx_straight(textureLod(fxa, uv, 0.0));
    vec4 wide = fx_straight(textureLod(fxb, uv, 0.0));
    float lum = fx_luma(orig.rgb);
    float bgLum = fx_luma(bg);
    vec2 chroma = vec2(orig.b - lum, orig.r - lum);
    vec2 bgChroma = vec2(bg.b - bgLum, bg.r - bgLum);
    float chromaDist = length(chroma - bgChroma);
    float lumaDist = abs(lum - bgLum);
    float dist = chromaDist * (0.7 + colorSensitivity * 0.012) +
                 lumaDist * 0.55;
    float tol = mix(0.03, 0.30, bgTolerance * 0.01);
    float colourScore = smoothstep(tol * 0.35, tol * 1.9, dist);
    vec2 rp = (uv - vec2(0.5)) * vec2(bk_aspect(), 1.0);
    float centre = exp(-dot(rp, rp) *
                       mix(0.4, 3.4, centerPrior * 0.01));
    float sal = bk_saliency(uv, orig, blurred, wide);
    float detail = clamp(abs(lum - fx_luma(blurred.rgb)) * 5.0,
                         0.0, 1.0);
    float score = colourScore * 0.62 + sal * 0.34 +
                  centre * centerPrior * 0.0035 +
                  detail * detailRecovery * 0.0018 +
                  (subjectBias - 50.0) * 0.004;
    float k = mix(3.0, 11.0, edgeContrast * 0.01);
    float matte = 1.0 / (1.0 + exp(-(score - 0.52) * k));
    matte = mix(matte, clamp(matte * 1.25 - 0.08, 0.0, 1.0),
                hairDetail * 0.004 * detail);
    return clamp(matte, 0.0, 1.0) * orig.a;
}
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    vec3 bg = qm_bg_model();
    float matte = qm_matte(uv, orig, bg);
    int refine = int(floor(refineEdges + 0.5));
    float sampleR = max(guidedRadius, feather) + abs(choke);
    if (refine > 0 || feather > 0.5 || abs(choke) > 0.5 ||
        matteSmooth > 1.0) {
        float sum = matte; float wsum = 1.0;
        float mn = matte; float mx = matte;
        for (int i = 0; i < 8; ++i) {
            float a = float(i) * 0.78539816;
            vec2 dir = vec2(cos(a), sin(a));
            vec2 suv = uv + fx_uv(dir * max(sampleR, 1.0));
            vec4 s = fx_straight(fx_src(suv));
            float sm = qm_matte(suv, s, bg);
            float dc = length(s.rgb - orig.rgb);
            float w = exp(-dc * dc * mix(4.0, 40.0,
                                         float(refine) * 0.5));
            if (refine == 2) w *= 0.35 + 0.65 *
                (1.0 - abs(matte - 0.5) * 2.0);
            sum += sm * w; wsum += w;
            mn = min(mn, sm); mx = max(mx, sm);
        }
        float guided = sum / max(wsum, 1e-5);
        float smoothK = matteSmooth * 0.01 *
                        (refine > 0 ? 1.0 : 0.45);
        matte = mix(matte, guided, clamp(smoothK, 0.0, 1.0));
        if (feather > 0.5)
            matte = mix(matte, guided,
                        clamp(feather / 50.0, 0.0, 0.85));
        if (choke > 0.5) matte = mix(matte, mn, clamp(choke / 8.0,
                                                      0.0, 0.9));
        else if (choke < -0.5) matte = mix(matte, mx,
                                           clamp(-choke / 8.0,
                                                 0.0, 0.9));
    }
    matte = clamp((matte - blackClip * 0.01) /
                  max(whiteClip * 0.01 - blackClip * 0.01, 0.05),
                  0.0, 1.0);
    matte = pow(matte, max(matteGamma, 0.05));
    matte = clamp(matte + (threshold - 0.5) * 1.6 *
                  matte * (1.0 - matte) * 4.0 * 0.25 +
                  (threshold - 0.5) * 0.35, 0.0, 1.0);
    if (invertMatte > 0.5) matte = 1.0 - matte;
    vec3 fg = orig.rgb;
    float fgLum = fx_luma(fg);
    fg = mix(vec3(fgLum), fg, fgSaturation * 0.01);
    fg *= 1.0 + fgBrightness * 0.01;
    int spill = int(floor(spillMode + 0.5));
    bool greenSpill = spill == 1 || (spill == 0 && bg.g >= bg.b);
    if (despillStrength > 0.001) {
        if (greenSpill) {
            float limit = (fg.r + fg.b) * 0.5;
            float excess = max(fg.g - limit, 0.0);
            fg.g -= excess * despillStrength;
            fg = mix(fg, spillColor.rgb * (0.35 + fgLum),
                     excess * spillReplace * 0.01 * despillStrength *
                     2.0);
        } else {
            float limit = (fg.r + fg.g) * 0.5;
            float excess = max(fg.b - limit, 0.0);
            fg.b -= excess * despillStrength;
            fg = mix(fg, spillColor.rgb * (0.35 + fgLum),
                     excess * spillReplace * 0.01 * despillStrength *
                     2.0);
        }
    }
    float edgeBand = matte * (1.0 - matte) * 4.0;
    fg = mix(fg, wrapColor.rgb, edgeBand * lightWrap * 0.006);
    int view = int(floor(outputMode + 0.5));
    vec3 rgb = fg;
    float alpha = matte;
    if (view == 1) {
        rgb = vec3(matte);
        alpha = 1.0;
    } else if (view == 2 || view == 3) {
        vec3 bgCol = bgColor.rgb *
            (1.0 - bgGradient * 0.01 * (uv.y - 0.5));
        vec2 shUv = uv - fx_uv(vec2(shadowOffsetX, shadowOffsetY));
        vec4 shOrig = fx_straight(fx_src(shUv));
        float shMatte = qm_matte(shUv, shOrig, bg);
        float shBlurK = clamp(shadowBlur / 80.0, 0.0, 1.0);
        shMatte = mix(shMatte, 0.45, shBlurK * 0.55);
        bgCol = mix(bgCol, shadowColor.rgb,
                    shMatte * shadowAmount * 0.01 * (1.0 - matte));
        rgb = mix(bgCol, fg, matte);
        alpha = 1.0;
        if (view == 3 && uv.x > splitPosition * 0.01) {
            rgb = orig.rgb;
        }
    }
    rgb = bk_grade(rgb);
    rgb = bk_texture(uv, rgb);
    return bk_finish(orig, rgb, alpha);
}
""", None, ("fxa", "fxb")),
    ],
    margin=96,
)


# ==========================================================================
# 6. Concept Buddy — realtime concept render. Workflow controls first:
#    mode (packshot / sketch / VJ / matte painting), prompt style,
#    creativity, structure, seed; then concept-art presentation.
# ==========================================================================
plugin(
    slug="concept-buddy", name="Concept Buddy", category="BASKl Stylize",
    summary=("Realtime concept render of the layer: packshot, sketch, "
             "VJ loop and matte-painting workflows with painterly "
             "abstraction, ink lines, paper and colour script."),
    params=[
        E("workflowMode", "Workflow",
          ["Matte Painting", "Packshot", "Sketch Render", "VJ Loop",
           "Environment Concept", "Character Concept"], 0),
        E("promptStyle", "Prompt Style", PROMPT_STYLES, 5),
        F("promptStrength", "Prompt Strength", 100, 0, 200),
        F("creativity", "Creativity / Strength (%)", 72, 0, 100),
        F("structurePreserve", "Structure Preserve (%)", 68, 0, 100),
        F("generationSeed", "Seed (-1 = Random)", 42, -1, 999),
        E("modelSize", "Model Size", ["Fast (Realtime)", "Balanced",
                                      "Detailed"], 0),
        B("realtimeAnimate", "Realtime Animation", False),
        F("animationSpeed", "Animation Speed (x)", 1.0, 0, 3),
        F("loopAmount", "VJ Loop Motion (%)", 45, 0, 100),
        F("painterlyAmount", "Painterly Abstraction (%)", 68, 0, 100),
        F("brushSize", "Brush Size (px)", 10, 2, 36),
        F("brushStretch", "Brush Stretch (%)", 45, 0, 100),
        F("detailAmount", "Detail (%)", 48, 0, 100),
        F("paletteBands", "Palette Bands", 10, 3, 24),
        F("paletteAmount", "Palette Flatten (%)", 42, 0, 100),
        F("triToneAmount", "Colour Script Tri-Tone (%)", 38, 0, 100),
        C("shadowColor", "Shadow Colour", "#1E2A3A"),
        C("midtoneColor", "Midtone Colour", "#8A6A4A"),
        C("highlightColor", "Highlight Colour", "#FFE3B0"),
        F("inkAmount", "Ink Lines (%)", 34, 0, 100),
        C("inkColor", "Ink Colour", "#14100C"),
        F("edgeWidth", "Ink Width (px)", 5, 1, 20),
        F("hatchAmount", "Hatching (%)", 22, 0, 100),
        F("hatchSpacing", "Hatch Spacing (px)", 7, 3, 24),
        F("paperAmount", "Paper Texture (%)", 30, 0, 100),
        C("paperColor", "Paper Colour", "#F3EAD8"),
        F("washAmount", "Wash / Atmosphere (%)", 30, 0, 100),
        C("atmosphereColor", "Atmosphere Colour", "#AFC4DC"),
        F("backdropAmount", "Studio Backdrop (%)", 0, 0, 100),
        C("backdropColor", "Backdrop Colour", "#D8DEE6"),
        F("floorShadow", "Floor Shadow (%)", 35, 0, 100),
        F("glowAmount", "Glow (%)", 18, 0, 100),
        B("splitCompare", "Split Compare", False),
        F("splitPosition", "Split Position (%)", 50, 5, 95),
    ] + finish_params(grain=5, vignette=12),
    preset_list=presets(
        ("Default", {}),
        ("Packshot Studio", {"workflowMode": 1, "backdropAmount": 90,
                             "floorShadow": 55, "creativity": 45,
                             "painterlyAmount": 35,
                             "structurePreserve": 85}),
        ("Sketch to Render", {"workflowMode": 2, "creativity": 82,
                              "inkAmount": 60, "paperAmount": 55,
                              "paletteAmount": 55}),
        ("VJ Loop Neon", {"workflowMode": 3, "promptStyle": 3,
                          "realtimeAnimate": True, "loopAmount": 80,
                          "animationSpeed": 1.4, "glowAmount": 60,
                          "saturation": 135}),
        ("Epic Matte Painting", {"workflowMode": 4,
                                 "promptStyle": 5, "creativity": 85,
                                 "washAmount": 55, "brushSize": 15,
                                 "glowAmount": 35}),
        ("Character Concept", {"workflowMode": 5, "promptStyle": 1,
                               "inkAmount": 55, "paletteBands": 8,
                               "structurePreserve": 78}),
        ("Ink and Wash", {"promptStyle": 6, "inkAmount": 85,
                          "hatchAmount": 65, "paperAmount": 70,
                          "saturation": 45}),
        ("Oil Paint Thick", {"promptStyle": 2, "brushSize": 17,
                             "painterlyAmount": 88,
                             "detailAmount": 70,
                             "paletteAmount": 60}),
        ("Watercolour Storybook", {"promptStyle": 4,
                                   "paperAmount": 65,
                                   "washAmount": 50, "contrast": -12,
                                   "brightness": 7}),
        ("Golden Concept", {"promptStyle": 7, "temperature": 20,
                            "glowAmount": 45, "triToneAmount": 60}),
        ("Cold Blue Concept", {"shadowColor": "#0E1E33",
                               "highlightColor": "#CFE8FF",
                               "temperature": -22, "washAmount": 48}),
        ("Dark Fantasy", {"promptStyle": 8, "brightness": -10,
                          "contrast": 24, "inkAmount": 60,
                          "vignetteAmount": 35}),
        ("Graphic Novel", {"promptStyle": 6, "paletteBands": 6,
                           "paletteAmount": 75, "inkAmount": 80,
                           "contrast": 20}),
        ("Split Check", {"splitCompare": True, "creativity": 85}),
    ),
    passes=[
        (COMMON + r"""
vec4 aurea_main(vec2 uv) {
    float sizeK = modelSize < 0.5 ? 0.8 :
        (modelSize < 1.5 ? 1.0 : 1.35);
    return bk_bilateral_src(uv, brushSize * 1.2 * sizeK, 28, 13.0);
}
""", 0.5, ()),
        (COMMON + r"""
vec4 aurea_main(vec2 uv) {
    return fx_blur_src(uv, 42.0, 28);
}
""", 0.25, ()),
        (COMMON + r"""
vec3 cb_kuwahara(vec2 uv, vec3 centre, float orient) {
    float r = max(brushSize, 1.0);
    vec3 sum = vec3(0.0); float wsum = 0.0;
    float stretch = 1.0 + brushStretch * 0.02;
    for (int i = 0; i < 8; ++i) {
        float a = float(i) * 0.78539816;
        vec2 dir = vec2(cos(a), sin(a));
        vec2 along = vec2(cos(orient), sin(orient));
        float align = abs(dot(dir, along));
        float rr = r * mix(1.0, stretch, align) *
                   mix(1.0, 0.55, (1.0 - align) *
                       brushStretch * 0.01);
        vec3 s1 = fx_straight(textureLod(fxa,
                    uv + fx_uv(dir * rr * 0.55), 0.0)).rgb;
        vec3 s2 = fx_straight(textureLod(fxa,
                    uv + fx_uv(dir * rr), 0.0)).rgb;
        vec3 sector = (s1 + s2) * 0.5;
        float variance = length(s2 - s1) +
                         length(sector - centre) * 0.6;
        float w = 1.0 / (1.0 + pow(variance * 8.5, 2.0));
        sum += sector * w; wsum += w;
    }
    return sum / max(wsum, 1e-5);
}
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    vec4 blurred = fx_straight(textureLod(fxa, uv, 0.0));
    vec4 wide = fx_straight(textureLod(fxb, uv, 0.0));
    int wf = int(floor(workflowMode + 0.5));
    float seedVal = generationSeed < -0.5 ?
        floor(aurea.time.y) : generationSeed;
    float animT = (realtimeAnimate > 0.5 || wf == 3) ?
        aurea.time.x * animationSpeed : 0.0;
    vec2 wuv = uv;
    if (wf == 3) {
        float sway = sin(animT * 1.7 + uv.y * 5.0) *
                     loopAmount * 0.00045;
        wuv.x += sway;
        wuv.y += cos(animT * 1.3 + uv.x * 4.0) *
                 loopAmount * 0.0003;
    }
    float e = max(edgeWidth, 1.0);
    float hl = fx_luma(fx_straight(textureLod(fxa,
               wuv + fx_uv(vec2(-e, 0.0)), 0.0)).rgb);
    float hr = fx_luma(fx_straight(textureLod(fxa,
               wuv + fx_uv(vec2(e, 0.0)), 0.0)).rgb);
    float hu = fx_luma(fx_straight(textureLod(fxa,
               wuv + fx_uv(vec2(0.0, -e)), 0.0)).rgb);
    float hd = fx_luma(fx_straight(textureLod(fxa,
               wuv + fx_uv(vec2(0.0, e)), 0.0)).rgb);
    vec2 grad = vec2(hr - hl, hd - hu);
    float edge = clamp(length(grad) * 4.5, 0.0, 1.0);
    float orient = atan(grad.y, grad.x) + 1.5707963;
    vec3 painted = cb_kuwahara(wuv, blurred.rgb, orient);
    float paintK = painterlyAmount * 0.01 *
                   mix(1.15, 0.55, structurePreserve * 0.01);
    if (wf == 1) paintK *= 0.55;
    vec3 rgb = mix(blurred.rgb, painted, clamp(paintK, 0.0, 1.0));
    float lum = clamp(fx_luma(rgb), 0.0, 1.0);
    float bands = max(paletteBands, 2.0);
    float disp = pow(lum, 0.4545);
    float q = (floor(disp * bands) + 0.5) / bands;
    rgb *= pow(mix(disp, q, paletteAmount * 0.01), 2.2) /
           max(lum, 0.01);
    float lum2 = clamp(fx_luma(rgb), 0.0, 1.0);
    vec3 tri = mix(shadowColor.rgb, midtoneColor.rgb,
                   smoothstep(0.05, 0.55, lum2));
    tri = mix(tri, highlightColor.rgb, smoothstep(0.5, 0.95, lum2));
    rgb = mix(rgb, tri * (0.3 + lum2 * 1.25),
              triToneAmount * 0.006 *
              clamp(promptStrength * 0.01, 0.0, 1.8));
    int ps = int(floor(promptStyle + 0.5));
    vec3 hsv = fx_rgb2hsv(fx_srgb(max(rgb, vec3(0.0))));
    if (ps == 1) hsv.y = clamp(hsv.y * 1.25, 0.0, 1.0);
    else if (ps == 3) {
        hsv.x = fract(hsv.x + 0.06 + sin(animT * 0.7) * 0.03 *
                      loopAmount * 0.01);
        hsv.y = clamp(hsv.y * 1.4, 0.0, 1.0);
    } else if (ps == 4) hsv.y = clamp(hsv.y * 0.9, 0.0, 1.0);
    else if (ps == 6) hsv.y = clamp(hsv.y * 1.3, 0.0, 1.0);
    else if (ps == 8) hsv.y = clamp(hsv.y * 0.6, 0.0, 1.0);
    else if (ps == 9) hsv.y = clamp(hsv.y * 0.85, 0.0, 1.0);
    rgb = fx_lin(fx_hsv2rgb(hsv));
    vec2 np = fx_px(uv) * 0.05 + seedVal * 0.613 + animT * 0.9;
    float detailNoise = fx_fbm(np, 4);
    rgb *= 1.0 + (detailNoise - 0.5) * detailAmount * 0.008 *
           (0.4 + edge);
    float depth = bk_depth(uv, orig, blurred, wide, 0.0, 0.0,
                           95.0, 5.0, 18.0, 1.0);
    rgb = mix(rgb, atmosphereColor.rgb,
              clamp((1.0 - depth) * washAmount * 0.008, 0.0, 0.8));
    float hatchLine = sin((fx_px(uv).x + fx_px(uv).y) *
                          6.2831 / max(hatchSpacing, 1.0)) * 0.5 + 0.5;
    float hatchK = hatchAmount * 0.01 * (1.0 - lum2) *
                   (wf == 2 ? 1.5 : 0.8);
    rgb *= 1.0 - smoothstep(0.72, 0.95, hatchLine) * hatchK * 0.55;
    float inkK = inkAmount * 0.01 * (wf == 2 || wf == 5 ? 1.45 : 1.0);
    rgb = mix(rgb, inkColor.rgb, clamp(edge * inkK, 0.0, 0.92));
    float paperNoise = fx_noise(fx_px(uv) * 0.35 + seedVal);
    vec3 paper = paperColor.rgb * (0.92 + paperNoise * 0.14);
    float paperK = paperAmount * 0.01 * (wf == 2 ? 1.5 : 0.75);
    rgb = mix(rgb, paper * (0.35 + lum2 * 1.1),
              clamp(paperK * (0.35 + (1.0 - lum2) * 0.65), 0.0, 0.85));
    if (wf == 2) {
        rgb = mix(paper, rgb, clamp(0.25 + lum2 * 0.95, 0.0, 1.0));
    }
    rgb += wide.rgb * glowAmount * 0.004 *
           smoothstep(0.35, 0.9, fx_luma(wide.rgb));
    float alpha = orig.a;
    float backdropK = backdropAmount * 0.01 * (wf == 1 ? 1.0 : 0.55);
    if (backdropK > 0.01) {
        vec3 backdrop = backdropColor.rgb *
            (1.12 - uv.y * 0.45);
        float floorLine = smoothstep(0.78, 0.80, uv.y);
        float shadowBlob = exp(-pow((uv.x - 0.5) * 2.6, 2.0)) *
            smoothstep(0.72, 0.86, uv.y) *
            (1.0 - smoothstep(0.9, 1.0, uv.y));
        backdrop *= 1.0 - shadowBlob * floorShadow * 0.006 -
                    floorLine * 0.08;
        float subject = clamp(orig.a * 0.7 +
            bk_saliency(uv, orig, blurred, wide) * 0.75, 0.0, 1.0);
        rgb = mix(mix(rgb, backdrop, backdropK), rgb,
                  subject * backdropK + (1.0 - backdropK));
        alpha = mix(alpha, 1.0, backdropK);
    }
    rgb = mix(orig.rgb, rgb, clamp(creativity * 0.01, 0.0, 1.0));
    if (splitCompare > 0.5 && uv.x > splitPosition * 0.01)
        rgb = orig.rgb;
    rgb = bk_grade(rgb);
    rgb = bk_texture(uv, rgb);
    return bk_finish(orig, rgb, alpha);
}
""", None, ("fxa", "fxb")),
    ],
    margin=160,
)


# ==========================================================================
# 7. Vision — detection / saliency HUD. Original controls first: Mode,
#    Detection, Display, Saliency Map. Pseudo-labels (no real words in a
#    shader) stand in for object names.
# ==========================================================================
plugin(
    slug="vision", name="Vision", category="BASKl Color",
    summary=("See the layer as a vision model would: detection boxes "
             "with labels and confidence, network lines, pose "
             "skeleton, face rings and saliency heatmaps over an "
             "estimated attention field."),
    params=[
        E("visionMode", "Mode",
          ["Any Object Detection", "Classic Object Detection",
           "Pose Estimation", "Saliency Map", "Face Detection",
           "Scene Captioning"], 0),
        E("modelSize", "Model Size", ["Fastest", "Medium", "Precise"], 0),
        F("confidenceThreshold", "Confidence Threshold (%)", 50, 0, 95),
        F("imageSize", "Image Size (px)", 640, 160, 1600),
        F("overlapTolerance", "Overlap Tolerance", 0.6, 0, 1),
        F("maxDetections", "Max Detections", 300, 1, 300),
        B("enableTracking", "Enable Tracking", False),
        E("renderMode", "Render",
          ["On Image", "On Black", "On Transparent"], 0),
        E("colorPalette", "Color Palette",
          ["Random", "Poppy", "Military", "Pastel", "Turbo",
           "Red Alert", "Neon", "Sunset", "Retro"], 0),
        F("pixelate", "Pixelate (px)", 0, 0, 64),
        B("showBoxes", "Show Boxes", True),
        F("boxCornerRadius", "Box Corner Radius (px)", 5, 0, 40),
        F("fillOpacity", "Fill Opacity (%)", 12, 0, 100),
        F("lineWidth", "Line Width (px)", 2, 0, 12),
        B("showLabels", "Show Labels", True),
        B("showConfidence", "Show Confidence", False),
        B("showPercentage", "Show as Percentage", True),
        F("fontSize", "Font Size (px)", 24, 8, 72),
        F("textBgOpacity", "Text Background Opacity (%)", 90, 0, 100),
        B("networkLines", "Network Lines", False),
        F("networkConnections", "Network Connections", 3, 1, 5),
        E("networkType", "Network Type", ["Straight", "Curved"], 0),
        E("saliencyModel", "Saliency Model",
          ["SimDINOv2 (Soft)", "Vanilla Gradients", "Guided Backprop"], 0),
        E("saliencyOutput", "Saliency Output",
          ["Heatmap Overlay", "Heatmap Only", "Grayscale Saliency",
           "Masked Original"], 0),
        E("colormap", "Colormap",
          ["Jet", "Hot", "Viridis", "Plasma", "Inferno", "Magma",
           "Turbo"], 0),
        F("overlayOpacity", "Overlay Opacity", 0.5, 0, 1),
        F("saliencyThreshold", "Saliency Threshold", 0.0, 0, 0.9),
        F("blurRadius", "Saliency Blur Radius (px)", 0, 0, 50),
        F("gridResolution", "Grid Resolution", 64, 0, 128),
        F("tileCount", "Tile Count", 1, 1, 8),
        F("attentionHead", "Attention Head (-1 = Avg)", -1, -1, 11),
        F("targetClass", "Target Class (-1 = Auto)", -1, -1, 99),
        E("boxStyle", "Box Style",
          ["Full Box", "Corner Brackets", "Dashed Box"], 0),
        F("scanlineAmount", "Scanlines (%)", 12, 0, 80),
        F("hudGlow", "HUD Glow (%)", 22, 0, 100),
        B("animateHud", "Animate HUD", True),
        F("hudSpeed", "HUD Animation Speed (x)", 1.0, 0, 3),
        F("captionAmount", "Caption Bar (%)", 80, 0, 100),
    ] + finish_params(grain=4, vignette=10),
    preset_list=presets(
        ("Default", {}),
        ("Faces Network", {"visionMode": 4, "networkLines": True,
                           "networkType": 1, "showConfidence": True,
                           "boxCornerRadius": 14,
                           "confidenceThreshold": 42}),
        ("Anonymizer", {"visionMode": 4, "pixelate": 26, "showBoxes": False,
                        "showLabels": False,
                        "confidenceThreshold": 38}),
        ("Anonymizer FUI", {"visionMode": 4, "pixelate": 20,
                            "networkLines": True,
                            "colorPalette": 6, "hudGlow": 55,
                            "scanlineAmount": 30}),
        ("Terminator Heat", {"visionMode": 3, "colormap": 1,
                             "overlayOpacity": 0.72, "blurRadius": 18,
                             "gridResolution": 0,
                             "scanlineAmount": 22}),
        ("Edges Attention", {"visionMode": 3, "saliencyModel": 2,
                             "gridResolution": 96,
                             "overlayOpacity": 0.6,
                             "saliencyThreshold": 0.12}),
        ("Floating Boxes", {"renderMode": 2, "pixelate": 14,
                            "fillOpacity": 34, "showLabels": True,
                            "confidenceThreshold": 44}),
        ("Surveillance CCTV", {"colorPalette": 2,
                               "scanlineAmount": 45, "saturation": 45,
                               "contrast": 16, "grainAmount": 22,
                               "showConfidence": True}),
        ("Red Alert", {"colorPalette": 5, "networkLines": True,
                       "hudGlow": 65, "confidenceThreshold": 40,
                       "scanlineAmount": 28}),
        ("Pose Skeleton", {"visionMode": 2, "networkLines": True,
                           "colorPalette": 6,
                           "confidenceThreshold": 40,
                           "lineWidth": 3}),
        ("Scene Caption", {"visionMode": 5, "captionAmount": 95,
                           "fontSize": 30, "showConfidence": True}),
        ("Neon Tracker", {"colorPalette": 6, "enableTracking": True,
                          "networkLines": True, "hudGlow": 70,
                          "boxStyle": 1}),
        ("Matte Overlay", {"renderMode": 1, "fillOpacity": 55,
                           "showLabels": False,
                           "confidenceThreshold": 46}),
        ("Saliency Matte", {"visionMode": 3, "saliencyOutput": 3,
                            "overlayOpacity": 0.85,
                            "saliencyThreshold": 0.18,
                            "blurRadius": 10}),
    ),
    passes=[
        (COMMON + r"""
vec4 aurea_main(vec2 uv) {
    return fx_blur_src(uv, 9.0, 28);
}
""", 0.5, ()),
        (COMMON + r"""
vec4 aurea_main(vec2 uv) {
    return fx_blur_src(uv, 44.0, 28);
}
""", 0.25, ()),
        (COMMON + r"""
float vs_saliency(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    vec4 blurred = fx_straight(textureLod(fxa, uv, 0.0));
    vec4 wide = fx_straight(textureLod(fxb, uv, 0.0));
    float sal = bk_saliency(uv, orig, blurred, wide);
    int sm = int(floor(saliencyModel + 0.5));
    if (sm == 1) {
        sal = clamp(abs(fx_luma(orig.rgb) - fx_luma(wide.rgb)) *
                    2.8, 0.0, 1.0);
    } else if (sm == 2) {
        sal = clamp(abs(fx_luma(orig.rgb) - fx_luma(blurred.rgb)) *
                    5.5, 0.0, 1.0);
    }
    if (blurRadius > 0.5) {
        vec4 soft = fx_straight(fx_blur_tex(fxb, uv, blurRadius, 16));
        float softSal = clamp(abs(fx_luma(soft.rgb) -
                                  fx_luma(wide.rgb)) * 3.0 +
                              0.25, 0.0, 1.0);
        sal = mix(sal, softSal, clamp(blurRadius / 50.0, 0.0, 0.8));
    }
    float tile = max(tileCount, 1.0);
    vec2 tileId = floor(uv * tile);
    sal *= 0.9 + 0.2 * fx_hash(tileId + float(seed) * 0.01);
    if (attentionHead > -0.5) {
        sal *= 0.75 + 0.5 * fx_hash(vec2(attentionHead, 3.7));
    }
    if (targetClass > -0.5) {
        sal *= 0.8 + 0.4 * fx_hash(vec2(targetClass, 9.1));
    }
    return clamp(sal, 0.0, 1.0);
}
vec3 vs_palette_color(float cellHash) {
    int p = int(floor(colorPalette + 0.5));
    float h = fract(cellHash * 7.31);
    vec3 col;
    if (p == 1) col = fx_hsv2rgb(vec3(0.02 + h * 0.12, 0.85, 1.0));
    else if (p == 2) col = fx_hsv2rgb(vec3(0.22 + h * 0.14, 0.65, 0.85));
    else if (p == 3) col = fx_hsv2rgb(vec3(h, 0.35, 1.0));
    else if (p == 4) col = fx_srgb(bk_colormap(h, 6.0));
    else if (p == 5) col = fx_hsv2rgb(vec3(0.0 + h * 0.04, 0.9, 1.0));
    else if (p == 6) col = fx_hsv2rgb(vec3(0.45 + h * 0.5, 0.95, 1.0));
    else if (p == 7) col = fx_hsv2rgb(vec3(0.02 + h * 0.16, 0.8, 1.0));
    else if (p == 8) col = fx_hsv2rgb(vec3(h, 0.55, 0.9));
    else col = fx_hsv2rgb(vec3(h, 0.78, 1.0));
    return fx_lin(col);
}
float vs_cell_conf(vec2 cellCentre, vec2 cellId) {
    float sal = vs_saliency(cellCentre);
    vec4 c = fx_straight(fx_src(cellCentre));
    vec4 b = fx_straight(textureLod(fxa, cellCentre, 0.0));
    float contrastK = clamp(length(c.rgb - b.rgb) * 2.6, 0.0, 1.0);
    float jitter = enableTracking > 0.5 ? 0.02 : 0.09;
    float conf = sal * 0.72 + contrastK * 0.38 +
                 (fx_hash(cellId * 1.37 + float(seed) * 0.01) - 0.5) *
                 jitter;
    if (visionMode > 0.5 && visionMode < 1.5) conf *= 0.92;
    return clamp(conf, 0.0, 1.0);
}
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    vec4 wide = fx_straight(textureLod(fxb, uv, 0.0));
    int md = int(floor(visionMode + 0.5));
    float hudT = animateHud > 0.5 ? aurea.time.x * hudSpeed : 0.0;
    vec3 rgb = orig.rgb;
    float alpha = orig.a;
    float sal = vs_saliency(uv);
    if (md == 3) {
        float g = sal;
        if (gridResolution > 0.5) {
            vec2 cells = vec2(gridResolution * bk_aspect(),
                              gridResolution);
            vec2 guv = (floor(uv * cells) + 0.5) / cells;
            g = vs_saliency(guv);
        }
        g = clamp((g - saliencyThreshold) /
                  max(1.0 - saliencyThreshold, 0.05), 0.0, 1.0);
        vec3 heat = bk_colormap(g, colormap);
        int so = int(floor(saliencyOutput + 0.5));
        if (so == 0) rgb = mix(orig.rgb, heat, overlayOpacity);
        else if (so == 1) rgb = heat;
        else if (so == 2) rgb = vec3(g);
        else rgb = orig.rgb * smoothstep(0.08, 0.55, g);
        if (so == 1 || so == 2) alpha = 1.0;
    } else {
        float cols = clamp(imageSize / 95.0, 4.0, 14.0);
        if (modelSize > 1.5) cols *= 1.3;
        else if (modelSize < 0.5) cols *= 0.85;
        if (md == 4) cols *= 0.8;
        float rows = max(cols / bk_aspect(), 3.0);
        vec2 grid = vec2(cols, rows);
        vec2 cellId = floor(uv * grid);
        vec2 cellUv = fract(uv * grid);
        vec2 cellCentre = (cellId + 0.5) / grid;
        float conf = vs_cell_conf(cellCentre, cellId);
        float confR = vs_cell_conf(cellCentre + vec2(1.0 / grid.x, 0.0),
                                   cellId + vec2(1.0, 0.0));
        float confD = vs_cell_conf(cellCentre + vec2(0.0, 1.0 / grid.y),
                                   cellId + vec2(0.0, 1.0));
        float thresh = confidenceThreshold * 0.01;
        float rank = fx_hash(cellId * 2.91 + 4.7);
        float activeK = step(thresh, conf) *
            step(rank, clamp(maxDetections / 60.0, 0.05, 1.0));
        if (conf < max(confR, confD) &&
            overlapTolerance < 0.45) activeK = 0.0;
        vec3 boxCol = vs_palette_color(
            fx_hash(cellId + float(seed) * 0.01));
        vec2 cellPx = aurea.region.zw / grid;
        vec2 localPx = (cellUv - 0.5) * cellPx;
        vec2 halfPx = cellPx * 0.5 - vec2(7.0);
        float corner = min(boxCornerRadius,
                           min(halfPx.x, halfPx.y));
        vec2 q = abs(localPx) - (halfPx - vec2(corner));
        float boxSdf = length(max(q, vec2(0.0))) +
                       min(max(q.x, q.y), 0.0) - corner;
        float lw = max(lineWidth, 0.5);
        float border = (1.0 - smoothstep(lw * 0.5, lw * 0.5 + 1.5,
                                         abs(boxSdf))) * activeK;
        int bs = int(floor(boxStyle + 0.5));
        if (bs == 1) {
            vec2 cornerDist = abs(cellUv - 0.5);
            float cornerMask = smoothstep(0.30, 0.42,
                                          max(cornerDist.x,
                                              cornerDist.y));
            border *= cornerMask;
        } else if (bs == 2) {
            float dash = step(0.45, fract((uv.x + uv.y) *
                                          aurea.region.z * 0.035));
            border *= dash;
        }
        float inside = step(boxSdf, 0.0) * activeK;
        if (pixelate > 0.5 && inside > 0.5) {
            vec2 cells = aurea.region.zw / max(pixelate, 1.0);
            vec2 puv = (floor(uv * cells) + 0.5) / cells;
            rgb = fx_straight(fx_src(puv)).rgb;
        }
        int rm = int(floor(renderMode + 0.5));
        if (rm == 1) { rgb = vec3(0.0); alpha = 1.0; }
        else if (rm == 2) { rgb = vec3(0.0); alpha = 0.0; }
        if (md == 2) {
            vec2 nodePx = localPx;
            float node = (1.0 - smoothstep(3.0, 5.0,
                                           length(nodePx))) * activeK;
            float skel = 0.0;
            if (networkLines > 0.5 || true) {
                vec2 pPx = fx_px(uv);
                vec2 cPx = fx_px(cellCentre);
                if (confR > thresh && networkConnections >= 1.0)
                    skel = max(skel, 1.0 - smoothstep(
                        lw * 0.5, lw * 0.5 + 1.5,
                        bk_seg_dist(pPx, cPx,
                                    cPx + vec2(cellPx.x, 0.0))));
                if (confD > thresh && networkConnections >= 2.0)
                    skel = max(skel, 1.0 - smoothstep(
                        lw * 0.5, lw * 0.5 + 1.5,
                        bk_seg_dist(pPx, cPx,
                                    cPx + vec2(0.0, cellPx.y))));
            }
            rgb = mix(rgb, boxCol, clamp(skel * activeK, 0.0, 1.0) *
                      0.85);
            rgb = mix(rgb, vec3(1.0), node);
            alpha = max(alpha, max(node, skel * activeK));
        } else if (md == 4) {
            vec2 oval = localPx / max(halfPx, vec2(1.0));
            float ring = (1.0 - smoothstep(0.05, 0.11,
                          abs(length(oval) - 0.82))) * activeK;
            rgb = mix(rgb, boxCol, ring);
            rgb = mix(rgb, boxCol, inside * fillOpacity * 0.01);
            alpha = max(alpha, max(ring, inside * fillOpacity * 0.01));
        } else {
            if (showBoxes > 0.5) {
                rgb = mix(rgb, boxCol, inside * fillOpacity * 0.01);
                rgb = mix(rgb, boxCol, border);
                alpha = max(alpha, max(border,
                                       inside * fillOpacity * 0.01));
            }
            if (networkLines > 0.5) {
                vec2 pPx = fx_px(uv);
                vec2 cPx = fx_px(cellCentre);
                float net = 0.0;
                vec2 targets[4];
                targets[0] = cPx + vec2(cellPx.x, 0.0);
                targets[1] = cPx + vec2(0.0, cellPx.y);
                targets[2] = cPx + vec2(cellPx.x, cellPx.y);
                targets[3] = cPx + vec2(-cellPx.x, cellPx.y);
                float nConf[4];
                nConf[0] = confR; nConf[1] = confD;
                nConf[2] = confD; nConf[3] = confR;
                for (int i = 0; i < 4; ++i) {
                    if (float(i) >= networkConnections) break;
                    if (nConf[i] < thresh || activeK < 0.5) continue;
                    float d;
                    if (networkType > 0.5) {
                        vec2 mid = (cPx + targets[i]) * 0.5 +
                            vec2(0.0, -cellPx.y * 0.22);
                        d = min(bk_seg_dist(pPx, cPx, mid),
                                bk_seg_dist(pPx, mid, targets[i]));
                    } else {
                        d = bk_seg_dist(pPx, cPx, targets[i]);
                    }
                    net = max(net, 1.0 - smoothstep(
                        lw * 0.5, lw * 0.5 + 1.5, d));
                }
                rgb = mix(rgb, boxCol, net * 0.8);
                alpha = max(alpha, net * 0.8);
            }
            if (showLabels > 0.5 && activeK > 0.5) {
                float labelH = fontSize * 1.15;
                vec2 labelOrigin = vec2(-halfPx.x, -halfPx.y);
                vec2 lp = localPx - labelOrigin;
                float labelW = halfPx.x * 2.0 *
                               (0.45 + 0.4 * fx_hash(cellId + 8.3));
                float inLabel = step(0.0, lp.x) * step(lp.x, labelW) *
                                step(0.0, lp.y) * step(lp.y, labelH);
                rgb = mix(rgb, boxCol,
                          inLabel * textBgOpacity * 0.01);
                float tickRow = step(labelH * 0.32, lp.y) *
                                step(lp.y, labelH * 0.68);
                float tick = step(0.35, fract(lp.x /
                                   max(fontSize * 0.42, 2.0) +
                                   fx_hash(cellId + floor(lp.x /
                                   max(fontSize * 0.42, 2.0))) * 0.4));
                float textMask = inLabel * tickRow * tick *
                                 step(lp.x, labelW * 0.92);
                rgb = mix(rgb, vec3(0.02), textMask * 0.9);
                alpha = max(alpha, inLabel * textBgOpacity * 0.01);
                if (showConfidence > 0.5) {
                    float barY = labelH + 3.0;
                    float inBar = step(0.0, lp.x) *
                        step(lp.x, halfPx.x * 2.0 * conf) *
                        step(barY, lp.y) * step(lp.y, barY + 4.0);
                    float pctTicks = showPercentage > 0.5 ?
                        step(0.4, fract(lp.x / 7.0)) : 1.0;
                    rgb = mix(rgb, boxCol, inBar * pctTicks);
                    alpha = max(alpha, inBar);
                }
            }
        }
        if (md == 5) {
            float capH = fontSize * 2.1 * captionAmount * 0.01;
            float inCap = step(aurea.region.w - capH - 18.0,
                               fx_px(uv).y) *
                          step(fx_px(uv).y, aurea.region.w - 18.0) *
                          step(18.0, fx_px(uv).x) *
                          step(fx_px(uv).x, aurea.region.z * 0.78);
            rgb = mix(rgb, vec3(0.0), inCap * textBgOpacity * 0.01);
            float line = floor((fx_px(uv).y -
                                (aurea.region.w - capH - 18.0)) /
                               max(fontSize * 0.95, 4.0));
            float tick = step(0.32, fract(fx_px(uv).x /
                               max(fontSize * 0.45, 2.0) +
                               fx_hash(vec2(line, 5.0)) * 0.5));
            float rowMask = step(0.25, fract((fx_px(uv).y -
                (aurea.region.w - capH - 18.0)) /
                max(fontSize * 0.95, 4.0))) *
                step(fract((fx_px(uv).y -
                (aurea.region.w - capH - 18.0)) /
                max(fontSize * 0.95, 4.0)), 0.72);
            rgb = mix(rgb, vec3(0.92), inCap * tick * rowMask);
            alpha = max(alpha, inCap);
        }
    }
    float scan = sin(fx_px(uv).y * 3.14159) * 0.5 + 0.5;
    rgb *= 1.0 - scan * scanlineAmount * 0.004;
    rgb += wide.rgb * hudGlow * 0.003 *
           smoothstep(0.3, 0.9, fx_luma(wide.rgb));
    float pulse = 0.92 + 0.08 * sin(hudT * 2.4);
    rgb *= pulse;
    rgb = bk_grade(rgb);
    rgb = bk_texture(uv, rgb);
    return bk_finish(orig, rgb, alpha);
}
""", None, ("fxa", "fxb")),
    ],
    margin=80,
)


# ---- emitter -------------------------------------------------------------
def check_presets(p):
    by_id = {q["id"]: q for q in p["params"]}
    assert len(by_id) == len(p["params"]), (p["slug"], "duplicate param id")
    assert 90 <= len(p["params"]) <= 160, (p["slug"], len(p["params"]))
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
    apply_v3(PLUGINS)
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
            "version": "3.0.0",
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
