#!/usr/bin/env python3
"""Generator: Vimager Bundle (8 effects) — quality rebuild + v3 pass.

V3: complete documented original control sets first (SpeedX Frame
Number, ScaleUp Fast/Bicubic/Nearest modes, ColorX per-custom-colour
HSL+density, DeepClear Blend, FacePro AI Mask approx. option), then
48 functional extension params/effect (Detail / Colour Ext / Matte /
Output) behind visible_if section toggles, neutral defaults so promo
looks are unchanged. Totals 100-122 params. Writes
plugins/<slug>/ plus docs/aep/mine_vimager.json (AE matchNames are
not publicly documented for Vimager; recorded as null).

Independent, from-scratch AUREA counterparts of the Vimager tools SpeedX,
ScaleUp, StyleX, ContrastUp, ClearPlus, ColorX, DeepClear and FacePro.
Research: docs/research/vimager_part.md. Original/main controls first in
original order, defaults give the promo look immediately, generic
finishing sections last and only where they serve the effect. Where the
original is AI (frame interpolation, upscaling, style transfer, face
masking, deblur/denoise) these are honest shader approximations and say
so in their descriptions. 4 passes/effect: half-res core base,
quarter-res large scale, quarter-res glow source, full-res finish.
Emits plugins/<slug>/{plugin.json,passN.frag} with tools/shared.glsl
prepended to every pass. Run: python3 tools/batches/vimager.py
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


def _vis(d, sec):
    if sec:
        d["visible_if"] = {"param": sec, "equals": True}
    return d


def F(pid, label, default, lo, hi, sec=None):
    return _vis({"id": pid, "type": "float", "label": label,
                 "default": default, "min": lo, "max": hi}, sec)


def I(pid, label, default, lo, hi):
    return {"id": pid, "type": "int", "label": label,
            "default": default, "min": lo, "max": hi}


def B(pid, label, default=False, sec=None):
    return _vis({"id": pid, "type": "bool", "label": label,
                 "default": default}, sec)


def E(pid, label, options, default=0, sec=None):
    return _vis({"id": pid, "type": "enum", "label": label,
                 "options": options, "default": default}, sec)


def C(pid, label, default, sec=None):
    return _vis({"id": pid, "type": "color", "label": label,
                 "default": default}, sec)


def Pt(pid, label, default, sec=None):
    return _vis({"id": pid, "type": "point", "label": label,
                 "default": default}, sec)


def A(pid, label, default=0, sec=None):
    return _vis({"id": pid, "type": "angle", "label": label,
                 "default": default, "min": -360, "max": 360}, sec)


def Gradient(pid, label):
    return {"id": pid, "type": "gradient", "label": label}


def Layer(pid, label):
    return {"id": pid, "type": "layerImage", "label": label}


def presets(*items):
    out = []
    for name, s in items:
        pid = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
        out.append({"id": pid, "name": name, "set": s})
    return out


def desc(summary, name):
    en = (f"{summary} Independent shader approximation of the Vimager tool "
          f"\"{name}\" for AUREA, written from scratch (own maths and "
          f"presets; no AI model, original code or assets). Not affiliated "
          f"with or endorsed by Vimager.")
    pt = (f"{summary} Aproximacao em shader, independente, da ferramenta "
          f"\"{name}\" da Vimager para o AUREA, escrita do zero (sem modelo "
          f"de IA nem codigo original). Sem vinculo com a Vimager.")
    assert len(en) <= 512, (name, len(en))
    assert len(pt) <= 512, (name, len(pt))
    return {"en": en, "pt-BR": pt}


# ---- finishing sections (LAST, tailored per effect) ----------------------
def finishing(groups):
    """groups: subset of {'glow','grain','vignette'}; grade+output always.
    Defaults are clean (0) so the core look is what you see first."""
    p = [
        F("brightness", "Brightness (%)", 0, -100, 100),
        F("contrast", "Contrast (%)", 0, -100, 200),
        F("saturation", "Saturation (%)", 100, 0, 300),
        F("hueShift", "Hue Shift (deg)", 0, -180, 180),
        F("gamma", "Gamma", 1.0, 0.2, 3.0),
        F("temperature", "Temperature (%)", 0, -100, 100),
    ]
    if "glow" in groups:
        p += [F("glowAmount", "Glow Amount (%)", 0, 0, 200),
              F("glowThreshold", "Glow Threshold (%)", 65, 0, 100),
              F("glowRadius", "Glow Radius (px)", 36, 0, 160),
              C("glowTint", "Glow Tint", "#FFFFFF")]
    if "grain" in groups:
        p += [F("grainAmount", "Grain Amount (%)", 0, 0, 100),
              F("grainSize", "Grain Size (px)", 1.4, 0.5, 8)]
    if "vignette" in groups:
        p += [F("vignetteAmount", "Vignette Amount (%)", 0, 0, 100),
              F("vignetteSize", "Vignette Size (%)", 72, 10, 150)]
    p += [
        F("ditherAmount", "Dither (%)", 4, 0, 50),
        E("quality", "Quality", QUALITY, 2),
        I("seed", "Random Seed", 0, 0, 999),
        E("blendMode", "Blend Mode", BLEND, 0),
        F("amount", "Amount (%)", 100, 0, 100),
        F("blendOriginal", "Blend With Original (%)", 0, 0, 100),
    ]
    return p


# ---- shared GLSL helpers (every pass; own maths) --------------------------
HELPERS = r"""
int vm_taps() {
    int qi = int(floor(quality + 0.5));
    if (qi == 0) return 16;
    if (qi == 1) return 28;
    if (qi == 3) return 56;
    return 40;
}
float vm_soft(float x, float knee) {
    return x / (1.0 + abs(x) / max(knee, 0.001));
}
vec3 vm_core(vec3 d, float thr) {
    float m = length(d);
    float keep = smoothstep(thr, thr * 3.0 + 0.02, m);
    return d * keep;
}
float vm_ign(vec2 px) {
    return fract(52.9829189 * fract(dot(px, vec2(0.06711056, 0.00583715))));
}
vec2 vm_sobel(vec2 uv, float radiusPx) {
    vec2 ox = fx_uv(vec2(radiusPx, 0.0));
    vec2 oy = fx_uv(vec2(0.0, radiusPx));
    float tl = fx_luma(fx_src(uv - ox - oy).rgb);
    float tc = fx_luma(fx_src(uv - oy).rgb);
    float tr = fx_luma(fx_src(uv + ox - oy).rgb);
    float ml = fx_luma(fx_src(uv - ox).rgb);
    float mr = fx_luma(fx_src(uv + ox).rgb);
    float bl = fx_luma(fx_src(uv - ox + oy).rgb);
    float bc = fx_luma(fx_src(uv + oy).rgb);
    float br = fx_luma(fx_src(uv + ox + oy).rgb);
    return vec2((tr + 2.0 * mr + br) - (tl + 2.0 * ml + bl),
                (bl + 2.0 * bc + br) - (tl + 2.0 * tc + tr)) * 0.25;
}
float vm_edge(vec2 uv, float radiusPx) {
    return clamp(length(vm_sobel(uv, radiusPx)) * 2.2, 0.0, 1.0);
}
// Edge-aware bilateral base of the source (premultiplied in/out).
vec4 vm_bilateral_src(vec2 uv, float radiusPx, float sigmaPct, int taps) {
    vec4 centre = fx_straight(fx_src(uv));
    float sigma = max(sigmaPct * 0.01, 0.015);
    vec4 acc = vec4(0.0);
    float wSum = 0.0;
    for (int i = 0; i < 56; ++i) {
        if (i >= taps) break;
        float t = (float(i) + 0.5) / float(taps);
        float ang = float(i) * 2.39996323;
        float rad = radiusPx * sqrt(t);
        vec4 s = fx_src(uv + fx_uv(vec2(cos(ang), sin(ang)) * rad));
        vec3 d = fx_straight(s).rgb - centre.rgb;
        float w = exp(-2.0 * t) *
                  exp(-dot(d, d) / (2.0 * sigma * sigma));
        acc += s * w;
        wSum += w;
    }
    return acc / max(wSum, 0.001);
}
// Skin mask: ellipse in chroma space (tone-robust), broad luma gate.
float vm_skin(vec3 rgb, float sensitivity) {
    vec3 s = fx_srgb(max(rgb, vec3(0.0)));
    float lum = dot(s, vec3(0.299, 0.587, 0.114));
    vec2 chroma = vec2((s.b - lum) * 0.564, (s.r - lum) * 0.713);
    vec2 centre = vec2(-0.055, 0.085);
    vec2 radii = vec2(0.075, 0.085) * (0.55 + sensitivity * 0.009);
    vec2 q = (chroma - centre) / radii;
    float m = exp(-dot(q, q) * 1.6);
    m *= smoothstep(0.04, 0.18, lum) * (1.0 - smoothstep(0.92, 1.05, lum));
    return clamp(m, 0.0, 1.0);
}
float vm_sky(vec3 rgb) {
    vec3 hsv = fx_rgb2hsv(fx_srgb(max(rgb, vec3(0.0))));
    return smoothstep(0.15, 0.04, abs(hsv.x - 0.58)) *
           smoothstep(0.08, 0.32, hsv.y) *
           smoothstep(0.25, 0.6, hsv.z);
}
vec3 vm_rgb2hsl(vec3 c) {
    float mx = max(max(c.r, c.g), c.b);
    float mn = min(min(c.r, c.g), c.b);
    float l = (mx + mn) * 0.5;
    float d = mx - mn;
    if (d < 0.0001) return vec3(0.0, 0.0, l);
    float s = d / max(1.0 - abs(2.0 * l - 1.0), 0.001);
    float h = 0.0;
    if (mx == c.r) h = mod((c.g - c.b) / d, 6.0);
    else if (mx == c.g) h = (c.b - c.r) / d + 2.0;
    else h = (c.r - c.g) / d + 4.0;
    return vec3(h / 6.0, clamp(s, 0.0, 1.0), l);
}
vec3 vm_hsl2rgb(vec3 hsl) {
    float c = (1.0 - abs(2.0 * hsl.z - 1.0)) * hsl.y;
    float x = c * (1.0 - abs(mod(hsl.x * 6.0, 2.0) - 1.0));
    float m = hsl.z - c * 0.5;
    vec3 rgb = vec3(0.0);
    float h6 = hsl.x * 6.0;
    if (h6 < 1.0) rgb = vec3(c, x, 0.0);
    else if (h6 < 2.0) rgb = vec3(x, c, 0.0);
    else if (h6 < 3.0) rgb = vec3(0.0, c, x);
    else if (h6 < 4.0) rgb = vec3(0.0, x, c);
    else if (h6 < 5.0) rgb = vec3(x, 0.0, c);
    else rgb = vec3(c, 0.0, x);
    return rgb + m;
}
// HSL + density adjustment, weighted. Saturation is subtractive: raising
// it darkens slightly instead of brightening (filmic density behaviour).
vec3 vm_hsld(vec3 rgb, float hueDeg, float satPct, float lightPct,
             float densityPct, float w) {
    if (w < 0.001) return rgb;
    vec3 hsl = vm_rgb2hsl(fx_srgb(max(rgb, vec3(0.0))));
    hsl.x = fract(hsl.x + hueDeg / 360.0 * w);
    float satScale = 1.0 + satPct * 0.01 * w;
    hsl.y = clamp(hsl.y * satScale, 0.0, 1.0);
    hsl.z = clamp(hsl.z * (1.0 - max(satPct, 0.0) * 0.0012 * w) +
                  lightPct * 0.01 * w * hsl.z * (1.0 - hsl.z) * 2.2,
                  0.0, 1.0);
    vec3 outRgb = fx_lin(vm_hsl2rgb(hsl));
    float dens = exp(densityPct * 0.008 * w);
    outRgb = pow(max(outRgb, vec3(0.0)), vec3(dens));
    return mix(rgb, outRgb, clamp(w, 0.0, 1.0));
}
vec3 vm_grade(vec3 rgb) {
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
    rgb = pow(max(rgb, vec3(0.0)), vec3(1.0 / max(gamma, 0.05)));
    return rgb;
}
vec4 vm_finish(vec4 orig, vec3 rgb, float alpha) {
    vec3 blended = fx_blend(orig.rgb, rgb, blendMode);
    vec3 mixed = mix(orig.rgb, blended, amount * 0.01);
    mixed = mix(mixed, orig.rgb, blendOriginal * 0.01);
    float outA = mix(orig.a, alpha, amount * 0.01);
    outA = mix(outA, orig.a, blendOriginal * 0.01);
    return fx_out(vec4(mixed, outA));
}
"""


def make_post(groups):
    body = [r"""
vec3 vm_post(vec3 rgb, vec2 uv, vec4 glowTex) {
"""]
    if "glow" in groups:
        body.append(r"""
    rgb += glowTex.rgb * glowTint.rgb * (glowAmount * 0.01);
""")
    if "grain" in groups:
        body.append(r"""
    float lumG = clamp(fx_luma(rgb), 0.0, 1.0);
    vec2 cell = floor(fx_px(uv) / max(grainSize, 0.25)) +
                vec2(floor(aurea.time.y) * 13.0, float(seed));
    rgb += vec3(fx_hash(cell) - 0.5) * grainAmount * 0.0035 *
           (1.0 - abs(lumG - 0.4) * 0.8);
""")
    if "vignette" in groups:
        body.append(r"""
    vec2 radial = aurea_layer_uv(uv) - vec2(0.5);
    radial.x *= max(aurea.region.z / max(aurea.region.w, 1.0), 0.2);
    float vIn = vignetteSize * 0.007;
    float vig = smoothstep(vIn, vIn + 0.45, length(radial)) *
                vignetteAmount * 0.01;
    rgb = mix(rgb, vec3(0.0), clamp(vig, 0.0, 1.0));
""")
    body.append(r"""
    float dith = vm_ign(fx_px(uv) + float(seed)) - 0.5;
    rgb += vec3(dith * ditherAmount * 0.002);
    return rgb;
}
""")
    return "".join(body)


def bilateral_pass(radius_param, sigma_param):
    return (r"""
vec4 aurea_main(vec2 uv) {
    return vm_bilateral_src(uv, """ + radius_param + ", " +
            sigma_param + r""", vm_taps());
}
""", 0.5, ())


def large_pass(radius_param):
    return (r"""
vec4 aurea_main(vec2 uv) {
    return fx_blur_tex(fxa, uv, """ + radius_param + r""", 28);
}
""", 0.25, ("fxa",))


GLOW_PASS = (r"""
vec4 aurea_main(vec2 uv) {
    vec4 blurred = fx_blur_src(uv, glowRadius, 24);
    return fx_bright(blurred, glowThreshold * 0.01, 0.25);
}
""", 0.25, ())
# Effects without a glow section still need the pass slot filled; use a
# plain large blur of the source (detail reference) and never composite it.
REF_PASS = (r"""
vec4 aurea_main(vec2 uv) {
    return fx_blur_src(uv, 24.0, 24);
}
""", 0.25, ())



# ---- v3 extension sections (neutral defaults, visible_if toggles) -------
def ext_params():
    D, Cc, M, O = ("showExtDetail", "showExtColor", "showExtMatte",
                   "showExtOutput")
    return [
        B(D, "Show Detail Section"),
        F("extSharpen", "Detail: Sharpen (%)", 0, 0, 300, D),
        F("extSharpenRadius", "Detail: Sharpen Radius (px)", 2, 0.5, 20, D),
        F("extSharpenThresh", "Detail: Sharpen Threshold (%)", 4, 0, 100, D),
        F("extClarity", "Detail: Clarity (%)", 0, -100, 100, D),
        F("extClarityRadius", "Detail: Clarity Radius (px)", 24, 2, 200, D),
        F("extEdgeGlow", "Detail: Edge Glow (%)", 0, 0, 300, D),
        C("extEdgeColor", "Detail: Edge Glow Colour", "#FFFFFF", D),
        F("extEdgeThresh", "Detail: Edge Threshold (%)", 12, 0, 100, D),
        F("extTexture", "Detail: Texture Enhance (%)", 0, 0, 200, D),
        F("extTextureScale", "Detail: Texture Scale (px)", 3, 0.5, 24, D),
        B(Cc, "Show Colour Ext Section"),
        F("extVibrance", "Colour Ext: Vibrance (%)", 0, -100, 150, Cc),
        F("extBlackPoint", "Colour Ext: Black Point (%)", 0, -50, 50, Cc),
        F("extWhitePoint", "Colour Ext: White Point (%)", 100, 50, 150, Cc),
        C("extShadowTint", "Colour Ext: Shadow Tint", "#1A2A4A", Cc),
        F("extShadowTintAmt", "Colour Ext: Shadow Tint (%)", 0, 0, 100, Cc),
        C("extHighlightTint", "Colour Ext: Highlight Tint", "#FFE8C8", Cc),
        F("extHighlightTintAmt", "Colour Ext: Highlight Tint (%)", 0, 0, 100, Cc),
        F("extSplitBalance", "Colour Ext: Split Balance (%)", 0, -100, 100, Cc),
        E("extChannelMix", "Colour Ext: Channel Mix",
          ["Normal", "Swap R-B", "Swap R-G", "Swap G-B", "Mono Red",
           "Mono Green", "Mono Blue"], 0, Cc),
        F("extFade", "Colour Ext: Fade (%)", 0, 0, 100, Cc),
        F("extDensity", "Colour Ext: Density (%)", 0, -100, 100, Cc),
        F("extFilmToe", "Colour Ext: Film Toe (%)", 0, 0, 100, Cc),
        F("extFilmShoulder", "Colour Ext: Film Shoulder (%)", 0, 0, 100, Cc),
        B(M, "Show Matte Section"),
        F("extAlphaGain", "Matte: Alpha Gain (%)", 100, 0, 400, M),
        F("extAlphaGamma", "Matte: Alpha Gamma", 1.0, 0.2, 3.0, M),
        F("extAlphaChoke", "Matte: Choke (px)", 0, -20, 20, M),
        F("extAlphaFeather", "Matte: Feather (px)", 0, 0, 40, M),
        E("extMaskSource", "Matte: Mask Source",
          ["None", "Source Alpha", "Source Luma", "Inverse Luma",
           "Effect Alpha"], 0, M),
        F("extMaskAmount", "Matte: Mask Amount (%)", 100, 0, 100, M),
        F("extMaskSoftness", "Matte: Mask Softness (%)", 10, 0, 100, M),
        B("extMaskInvert", "Matte: Invert Mask", False, M),
        C("extBgColor", "Matte: Background Colour", "#000000", M),
        F("extBgAmount", "Matte: Background Amount (%)", 0, 0, 100, M),
        B(O, "Show Output Section"),
        F("extScale", "Output: Scale (%)", 100, 10, 400, O),
        Pt("extOffset", "Output: Offset", [0.5, 0.5], O),
        A("extRotation", "Output: Rotation", 0, O),
        E("extFlip", "Output: Flip",
          ["None", "Flip Horizontal", "Flip Vertical", "Flip Both"], 0, O),
        F("extCaAmount", "Output: Chromatic Aberration (px)", 0, 0, 40, O),
        A("extCaAngle", "Output: CA Angle", 0, O),
        F("extPosterizeLevels", "Output: Posterize Levels", 256, 2, 256, O),
        F("extPosterizeMix", "Output: Posterize Mix (%)", 0, 0, 100, O),
        F("extDither", "Output: Dither (%)", 0, 0, 100, O),
        F("extScanlines", "Output: Scanlines (%)", 0, 0, 100, O),
        F("extScanScale", "Output: Scanline Scale (px)", 3, 1, 24, O),
        F("extPixelate", "Output: Pixelate (px)", 1, 1, 64, O),
    ]


EXT_GLSL = r"""
// ---- v3 extension layer (Detail / Colour Ext / Matte / Output) ----
vec4 aurea_main(vec2 uv) {
    vec2 q_p = uv - vec2(0.5);
    if (showExtOutput > 0.5) {
        q_p = fx_rot(q_p, -extRotation) /
              max(extScale * 0.01, 0.01);
        int q_flip = int(floor(extFlip + 0.5));
        if (q_flip == 1) q_p.x = -q_p.x;
        else if (q_flip == 2) q_p.y = -q_p.y;
        else if (q_flip == 3) q_p = -q_p;
        q_p += extOffset - vec2(0.5);
    }
    vec2 q_suv = q_p + vec2(0.5);
    if (showExtOutput > 0.5 && extPixelate > 1.01) {
        vec2 q_px = fx_px(q_suv);
        q_suv = fx_uv((floor(q_px / extPixelate) + 0.5) * extPixelate);
    }
    vec4 q_c = fx_straight(vm_base_main(q_suv));
    if (showExtOutput > 0.5 && extCaAmount > 0.01) {
        vec2 q_ca = fx_dir(extCaAngle) * extCaAmount;
        vec4 q_r = fx_straight(vm_base_main(q_suv + fx_uv(q_ca)));
        vec4 q_b = fx_straight(vm_base_main(q_suv - fx_uv(q_ca)));
        q_c = vec4(q_r.r, q_c.g, q_b.b, q_c.a);
    }
    vec4 q_src = fx_straight(fx_src(q_suv));
    if (showExtDetail > 0.5) {
        float q_r = max(extSharpenRadius, 0.5);
        vec3 q_blur = (fx_straight(fx_src(q_suv + fx_uv(vec2(q_r, 0.0)))).rgb +
                       fx_straight(fx_src(q_suv - fx_uv(vec2(q_r, 0.0)))).rgb +
                       fx_straight(fx_src(q_suv + fx_uv(vec2(0.0, q_r)))).rgb +
                       fx_straight(fx_src(q_suv - fx_uv(vec2(0.0, q_r)))).rgb) * 0.25;
        vec3 q_hp = q_src.rgb - q_blur;
        float q_gate = smoothstep(extSharpenThresh * 0.002,
                                  extSharpenThresh * 0.002 + 0.05,
                                  length(q_hp));
        q_c.rgb += q_hp * extSharpen * 0.01 * q_gate * q_c.a;
        float q_cr = max(extClarityRadius, 1.0);
        vec3 q_cblur = (fx_straight(fx_src(q_suv + fx_uv(vec2(q_cr, 0.0)))).rgb +
                        fx_straight(fx_src(q_suv - fx_uv(vec2(q_cr, 0.0)))).rgb +
                        fx_straight(fx_src(q_suv + fx_uv(vec2(0.0, q_cr)))).rgb +
                        fx_straight(fx_src(q_suv - fx_uv(vec2(0.0, q_cr)))).rgb) * 0.25;
        float q_mid = clamp(1.0 - abs(clamp(fx_luma(q_c.rgb), 0.0, 1.0) -
                                      0.5) * 1.6, 0.0, 1.0);
        q_c.rgb += (q_src.rgb - q_cblur) * extClarity * 0.01 * q_mid *
                   q_c.a;
        float q_edge = clamp(length(vm_sobel(q_suv, 2.0)) * 2.2, 0.0, 1.0);
        float q_eg = smoothstep(extEdgeThresh * 0.01,
                                extEdgeThresh * 0.01 + 0.35, q_edge);
        q_c.rgb += extEdgeColor.rgb * q_eg * extEdgeGlow * 0.01;
        float q_tex = fx_fbm(fx_px(q_suv) / max(extTextureScale, 0.5) +
                             float(seed) * 0.61, 3) - 0.5;
        q_c.rgb += q_hp * q_tex * extTexture * 0.02 * q_c.a;
    }
    if (showExtColor > 0.5) {
        float q_lum = fx_luma(q_c.rgb);
        float q_sat = clamp(length(q_c.rgb - vec3(q_lum)) * 2.4, 0.0, 1.0);
        q_c.rgb = vec3(q_lum) + (q_c.rgb - vec3(q_lum)) *
                  (1.0 + extVibrance * 0.01 * (1.0 - q_sat));
        float q_lo = extBlackPoint * 0.01;
        float q_hi = max(extWhitePoint * 0.01, q_lo + 0.05);
        q_c.rgb = clamp((q_c.rgb - q_lo) / (q_hi - q_lo), 0.0, 4.0);
        float q_bal = extSplitBalance * 0.005;
        float q_sh = clamp(1.0 - q_lum * 2.0 + q_bal, 0.0, 1.0);
        float q_hl = clamp(q_lum * 2.0 - 1.0 + q_bal, 0.0, 1.0);
        q_c.rgb = mix(q_c.rgb, extShadowTint.rgb * (0.25 + q_lum * 1.4),
                      q_sh * extShadowTintAmt * 0.01);
        q_c.rgb = mix(q_c.rgb, extHighlightTint.rgb * (0.25 + q_lum * 1.1),
                      q_hl * extHighlightTintAmt * 0.01);
        int q_mix = int(floor(extChannelMix + 0.5));
        if (q_mix == 1) q_c.rgb = q_c.bgr;
        else if (q_mix == 2) q_c.rgb = q_c.grb;
        else if (q_mix == 3) q_c.rgb = q_c.rbg;
        else if (q_mix == 4) q_c.rgb = vec3(q_c.r);
        else if (q_mix == 5) q_c.rgb = vec3(q_c.g);
        else if (q_mix == 6) q_c.rgb = vec3(q_c.b);
        q_c.rgb = mix(q_c.rgb, vec3(0.18) + q_c.rgb * 0.72,
                      extFade * 0.01);
        q_c.rgb = pow(max(q_c.rgb, vec3(0.0)),
                      vec3(exp(extDensity * 0.008)));
        float q_toe = extFilmToe * 0.01;
        q_c.rgb = mix(q_c.rgb, q_c.rgb * q_c.rgb * (3.0 - 2.0 * q_c.rgb),
                      q_toe * (1.0 - smoothstep(0.0, 0.5, q_lum)));
        float q_sho = extFilmShoulder * 0.01;
        q_c.rgb = mix(q_c.rgb, q_c.rgb / (q_c.rgb + vec3(0.45)) * 1.45,
                      q_sho * smoothstep(0.5, 1.0, q_lum));
    }
    if (showExtMatte > 0.5) {
        float q_a = pow(clamp(q_c.a, 0.0, 1.0),
                        1.0 / max(extAlphaGamma, 0.05)) *
                    extAlphaGain * 0.01;
        float q_rad = abs(extAlphaChoke) + extAlphaFeather;
        if (q_rad > 0.01) {
            vec2 q_o = fx_uv(vec2(q_rad, q_rad));
            float q_nb = (fx_src(q_suv + q_o).a + fx_src(q_suv - q_o).a +
                          fx_src(q_suv + vec2(q_o.x, -q_o.y)).a +
                          fx_src(q_suv + vec2(-q_o.x, q_o.y)).a) * 0.25;
            float q_target = extAlphaChoke > 0.0
                ? min(q_a, q_nb * extAlphaGain * 0.01)
                : max(q_a, q_nb * extAlphaGain * 0.01);
            q_a = mix(q_a, q_target,
                      clamp(0.35 + extAlphaFeather * 0.02, 0.0, 1.0));
        }
        int q_ms = int(floor(extMaskSource + 0.5));
        if (q_ms != 0) {
            float q_m = q_ms == 1 ? q_src.a
                : q_ms == 2 ? clamp(fx_luma(q_src.rgb), 0.0, 1.0)
                : q_ms == 3 ? 1.0 - clamp(fx_luma(q_src.rgb), 0.0, 1.0)
                : q_c.a;
            float q_soft = max(extMaskSoftness * 0.01, 0.001);
            q_m = smoothstep(0.5 - q_soft, 0.5 + q_soft, q_m);
            if (extMaskInvert > 0.5) q_m = 1.0 - q_m;
            q_a *= mix(1.0, q_m, extMaskAmount * 0.01);
        }
        q_c.a = clamp(q_a, 0.0, 1.0);
        q_c.rgb = mix(q_c.rgb, extBgColor.rgb,
                      extBgAmount * 0.01 * (1.0 - q_c.a));
        q_c.a = mix(q_c.a, 1.0, extBgAmount * 0.01);
    }
    if (showExtOutput > 0.5) {
        if (extPosterizeMix > 0.01) {
            float q_lv = max(extPosterizeLevels - 1.0, 1.0);
            vec3 q_post = floor(fx_srgb(max(q_c.rgb, vec3(0.0))) * q_lv +
                                0.5) / q_lv;
            q_c.rgb = mix(q_c.rgb, fx_lin(q_post), extPosterizeMix * 0.01);
        }
        q_c.rgb += vec3((vm_ign(fx_px(uv) + float(seed) * 7.3) - 0.5) *
                        extDither * 0.002);
        float q_scan = 0.5 + 0.5 * sin(fx_px(uv).y * 6.2831853 /
                                       max(extScanScale, 1.0));
        q_c.rgb *= 1.0 - q_scan * extScanlines * 0.008;
    }
    return fx_out(q_c);
}
"""


PLUGINS = []


def plugin(slug, name, category, summary, core_params, preset_list,
           final_body, margin, groups=(), p1=None, p2=None, uses=None):
    params = core_params + finishing(set(groups)) + ext_params()
    assert final_body.count("vec4 aurea_main(vec2 uv)") == 1, slug
    final_body = (final_body.replace("vec4 aurea_main(vec2 uv)",
                                     "vec4 vm_base_main(vec2 uv)")
                  + EXT_GLSL)
    # Showcase the extension sections in a few existing presets.
    enrich = {2: {"showExtDetail": True, "extSharpen": 55,
                  "extClarity": 35},
              6: {"showExtColor": True, "extVibrance": 30,
                  "extFilmShoulder": 35},
              10: {"showExtOutput": True, "extDither": 18,
                   "extPosterizeLevels": 64, "extPosterizeMix": 25}}
    preset_list = [dict(pr, set={**pr["set"], **enrich.get(i, {})})
                   for i, pr in enumerate(preset_list)]
    glow = GLOW_PASS if "glow" in groups else REF_PASS
    passes = [p1, p2, glow,
              (final_body, None, ("fxa", "fxb", "fxc"))]
    PLUGINS.append(dict(slug=slug, name=name, category=category,
                        summary=summary, params=params,
                        presets=preset_list, passes=passes, margin=margin,
                        groups=set(groups), uses=uses))


# ==========================================================================
# 1. SpeedX — retiming: Speed Ratio / Frame Number, Smooth/Sharp/Nearest/
#    Blend interpolation, Motion Blur 0-400% (original control order).
#    P1: half-res block-match motion estimation vs previous frame.
# ==========================================================================
SPEEDX_P1 = (r"""
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    // patch offsets (px) for a robust block-match cost
    vec2 patchOff[2];
    patchOff[0] = vec2(0.0, 0.0);
    patchOff[1] = vec2(3.0, -3.0);
    vec3 origPatch[2];
    for (int k = 0; k < 2; ++k)
        origPatch[k] = fx_straight(fx_src(uv + fx_uv(patchOff[k]))).rgb;
    vec2 best = vec2(0.0);
    float bestCost = 1e5;
    // coarse search: 8 directions x 2 rings
    for (int i = 0; i < 16; ++i) {
        int dirIdx = i - (i / 8) * 8;
        int ring = i / 8;
        float ang = float(dirIdx) * AUREA_PI * 0.25;
        float rad = searchRadius * (ring == 0 ? 0.35 : 1.0);
        vec2 cand = vec2(cos(ang), sin(ang)) * rad;
        float cost = 0.0;
        for (int k = 0; k < 2; ++k) {
            vec3 hs = fx_straight(textureLod(
                aurea_history, uv + fx_uv(patchOff[k] - cand), 0.0)).rgb;
            cost += length(hs - origPatch[k]);
        }
        cost += rad / max(searchRadius, 1.0) * 0.03 *
                (1.0 - searchSensitivity * 0.01);
        if (cost < bestCost) { bestCost = cost; best = cand; }
    }
    // refine around the coarse winner at quarter radius
    for (int i = 0; i < 8; ++i) {
        float ang = float(i) * AUREA_PI * 0.25;
        vec2 cand = best + vec2(cos(ang), sin(ang)) * searchRadius * 0.22;
        float cost = 0.0;
        for (int k = 0; k < 2; ++k) {
            vec3 hs = fx_straight(textureLod(
                aurea_history, uv + fx_uv(patchOff[k] - cand), 0.0)).rgb;
            cost += length(hs - origPatch[k]);
        }
        if (cost < bestCost) { bestCost = cost; best = cand; }
    }
    float stillCost = 0.0;
    for (int k = 0; k < 2; ++k) {
        vec3 hs = fx_straight(textureLod(
            aurea_history, uv + fx_uv(patchOff[k]), 0.0)).rgb;
        stillCost += length(hs - origPatch[k]);
    }
    if (stillCost <= bestCost + motionThreshold * 0.004) {
        best = vec2(0.0);
        bestCost = stillCost;
    }
    float confidence = 1.0 / (1.0 + bestCost * 2.4);
    vec2 encoded = clamp(best / max(searchRadius, 1.0), -1.0, 1.0) *
                   0.5 + 0.5;
    return fx_out(vec4(encoded, confidence, 0.9));
}
""", 0.5, ())

plugin(
    slug="speedx", name="SpeedX", category="Vimager Motion",
    summary=("Slow-motion and speed-ramp look: motion-compensated frame "
             "interpolation (Smooth, Sharp, Nearest, Blend) with Speed "
             "Ratio / Frame Number retiming and motion blur up to 400%."),
    core_params=[
        E("retimeMode", "Retime Mode", ["Speed Ratio", "Frame Number"], 0),
        F("speedRatio", "Speed Ratio (x)", 0.5, 0.1, 4.0),
        F("frameNumber", "Frame Number", 0, 0, 100000),
        E("interpMode", "Interpolation Mode",
          ["Smooth", "Sharp", "Nearest", "Blend"], 1),
        F("motionBlur", "Motion Blur (%)", 100, 0, 400),
        F("targetFps", "Target Frame Rate (fps)", 60, 12, 240),
        F("sourceFps", "Source Frame Rate (fps)", 24, 8, 120),
        F("interpPhase", "Interpolation Phase (%)", 50, 0, 100),
        B("autoPhase", "Auto Phase From Ratio", False),
        F("searchRadius", "Motion Search Radius (px)", 32, 4, 96),
        F("searchSensitivity", "Search Sensitivity (%)", 55, 0, 100),
        F("motionThreshold", "Motion Threshold (%)", 4, 0, 60),
        F("occlusionProtect", "Occlusion Protect (%)", 65, 0, 100),
        F("motionSmooth", "Motion Smoothing (%)", 45, 0, 100),
        F("edgeProtect", "Edge Protect (%)", 40, 0, 100),
        F("staticProtect", "Static Protect (%)", 70, 0, 100),
        E("directionMode", "Direction Override",
          ["Auto (History)", "Manual Angle", "Radial Zoom",
           "Horizontal", "Vertical"], 0),
        A("manualAngle", "Manual Angle", 90),
        Pt("zoomCenter", "Zoom Centre", [0.5, 0.5]),
        F("zoomAmount", "Zoom Amount (px)", 60, 0, 300),
        I("motionSamples", "Motion Blur Samples", 16, 4, 24),
        F("ghostAmount", "Ghost Amount (%)", 0, 0, 100),
        F("frameBlend", "Extra Frame Blend (%)", 0, 0, 100),
        F("freezeAmount", "Freeze / Hold (%)", 0, 0, 100),
        F("detailRestore", "Detail Restore (%)", 35, 0, 150),
        F("detailRadius", "Detail Radius (px)", 14, 2, 60),
        F("chromaMotion", "Chroma Motion (%)", 90, 0, 100),
        F("highlightStreak", "Highlight Streak (%)", 0, 0, 150),
        C("streakTint", "Streak Tint", "#DCEBFF"),
        F("trailFade", "Trail Fade (%)", 35, 0, 100),
        F("sampleJitter", "Sample Jitter (%)", 15, 0, 100),
        F("vectorScale", "Vector Scale (%)", 100, 25, 200),
        B("reverseMotion", "Reverse Motion", False),
        E("viewMode", "View", ["Result", "Motion Vectors",
                               "Frame Difference"], 0),
        C("viewTint", "Vector View Tint", "#33E1FF"),
    ],
    preset_list=presets(
        ("Default", {}),
        ("Slow Motion 4x", {"speedRatio": 0.25, "interpMode": 1,
                            "motionBlur": 60, "searchRadius": 48,
                            "occlusionProtect": 80}),
        ("Smooth Slow-Mo", {"speedRatio": 0.5, "interpMode": 0,
                            "motionBlur": 120, "motionSmooth": 70,
                            "detailRestore": 15}),
        ("24 to 120 fps", {"retimeMode": 1, "frameNumber": 27,
                           "targetFps": 120,
                           "sourceFps": 24, "autoPhase": True,
                           "motionBlur": 80}),
        ("Speed Ramp Blur", {"speedRatio": 2.0, "motionBlur": 300,
                             "motionSamples": 24,
                             "highlightStreak": 60, "glowAmount": 25}),
        ("Cinema Trails", {"motionBlur": 180, "ghostAmount": 30,
                           "saturation": 108, "grainAmount": 10}),
        ("Long Exposure", {"motionBlur": 400, "motionSamples": 24,
                           "ghostAmount": 55, "glowAmount": 40,
                           "highlightStreak": 90}),
        ("Sports Crisp", {"motionBlur": 35, "staticProtect": 90,
                          "edgeProtect": 75, "detailRestore": 70,
                          "contrast": 15}),
        ("Nearest Stutter", {"interpMode": 2, "speedRatio": 0.35,
                             "motionBlur": 0}),
        ("Blend Dream", {"interpMode": 3, "frameBlend": 55,
                         "ghostAmount": 45, "glowAmount": 55,
                         "saturation": 118}),
        ("Zoom Burst", {"directionMode": 2, "zoomAmount": 170,
                        "motionBlur": 220, "motionSamples": 24,
                        "highlightStreak": 80}),
        ("Horizontal Pan", {"directionMode": 3, "searchRadius": 56,
                            "motionBlur": 240, "motionSamples": 24}),
        ("Night Traffic", {"motionBlur": 320, "highlightStreak": 130,
                           "streakTint": "#FFC37A", "glowAmount": 70,
                           "contrast": 22, "temperature": 15}),
        ("Vector Debug", {"viewMode": 1, "searchRadius": 48}),
    ),
    p1=SPEEDX_P1,
    p2=(r"""
vec4 aurea_main(vec2 uv) {
    return fx_blur_src(uv, detailRadius, 28);
}
""", 0.25, ("fxa",)),
    final_body=r"""
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    vec4 motionTex = fx_straight(textureLod(fxa, uv, 0.0));
    vec4 blur = fx_straight(textureLod(fxb, uv, 0.0));
    vec4 glowTex = textureLod(fxc, uv, 0.0);
    vec4 hist = fx_straight(textureLod(aurea_history, uv, 0.0));
    vec2 motion = (motionTex.rg - 0.5) * 2.0 * searchRadius;
    float confidence = motionTex.b;
    int dirMode = int(floor(directionMode + 0.5));
    if (dirMode == 1) motion = fx_dir(manualAngle) * searchRadius;
    else if (dirMode == 2) {
        vec2 delta = fx_px(uv) - fx_px(zoomCenter);
        motion = delta / max(length(delta), 1.0) * zoomAmount *
                 clamp(length(delta) / max(aurea.region.z, 1.0), 0.0, 1.2);
    } else if (dirMode == 3) motion = vec2(searchRadius, 0.0);
    else if (dirMode == 4) motion = vec2(0.0, searchRadius);
    if (reverseMotion > 0.5) motion = -motion;
    float detailGate = clamp(length(orig.rgb - blur.rgb) * 3.0, 0.0, 1.0);
    motion *= mix(1.0, 0.4 + 0.6 * detailGate, motionSmooth * 0.01) *
              vectorScale * 0.01;
    float ratio = int(floor(retimeMode + 0.5)) == 1
        ? sourceFps / max(targetFps, 1.0) : speedRatio;
    float phase = interpPhase * 0.01;
    if (int(floor(retimeMode + 0.5)) == 1 && frameNumber > 0.5)
        phase = fract(frameNumber * sourceFps / max(targetFps, 1.0));
    if (autoPhase > 0.5)
        phase = fract(aurea.time.y * abs(1.0 - ratio) + 0.5);
    int mode = int(floor(interpMode + 0.5));
    vec3 rgb = orig.rgb;
    float alpha = orig.a;
    if (mode == 2) {
        vec4 pick = phase < 0.5 ? hist : orig;
        rgb = pick.rgb; alpha = pick.a;
    } else if (mode == 3) {
        rgb = mix(hist.rgb, orig.rgb, phase);
        alpha = mix(hist.a, orig.a, phase);
    } else {
        // Motion-compensated intermediate frame + shutter accumulation.
        float span = motionBlur * 0.01;
        int samples = int(clamp(float(motionSamples), 4.0, 24.0));
        vec4 acc = vec4(0.0);
        float wSum = 0.0;
        float histW = mix(1.0 - phase, (1.0 - phase) * confidence,
                          occlusionProtect * 0.01);
        for (int i = 0; i < 24; ++i) {
            if (i >= samples) break;
            float t = samples > 1 ? float(i) / float(samples - 1) : 0.5;
            float along = (t - 0.5) * span +
                          (fx_hash(vec2(float(i), float(seed))) - 0.5) *
                          sampleJitter * 0.0012;
            vec2 offCur = motion * ((1.0 - phase) + along);
            vec2 offPrev = motion * (-phase + along);
            vec4 cur = fx_src(uv + fx_uv(offCur));
            vec4 prev = textureLod(aurea_history,
                                   uv + fx_uv(offPrev), 0.0);
            float w = pow(1.0 - abs(t - 0.5) * 1.15, trailFade * 0.02) + 0.12;
            acc += (cur * (1.0 - histW) + prev * histW) * w;
            wSum += w;
        }
        vec4 warped = fx_straight(acc / max(wSum, 0.001));
        rgb = warped.rgb;
        alpha = warped.a;
        if (mode == 0) rgb = mix(rgb, blur.rgb, 0.22);
        else rgb += vm_core(orig.rgb - blur.rgb, 0.012) *
                    detailRestore * 0.01;
    }
    float frameDiff = length(orig.rgb - hist.rgb);
    float still = (1.0 - smoothstep(0.01, 0.09, frameDiff)) *
                  (1.0 - clamp(length(motion) /
                               max(searchRadius, 1.0), 0.0, 1.0));
    float protect = clamp(still * staticProtect * 0.01 +
                          vm_edge(uv, 2.0) * edgeProtect * 0.004,
                          0.0, 0.92);
    if (dirMode == 0) {
        rgb = mix(rgb, orig.rgb, protect);
        alpha = mix(alpha, orig.a, protect);
    }
    float lumR = fx_luma(rgb);
    rgb = vec3(lumR) + mix(orig.rgb - vec3(fx_luma(orig.rgb)),
                           rgb - vec3(lumR), chromaMotion * 0.01);
    if (ghostAmount > 0.01) {
        vec4 ghost = fx_straight(textureLod(
            aurea_history, uv - fx_uv(motion * 0.6), 0.0));
        rgb = mix(rgb, ghost.rgb, ghostAmount * 0.008);
        alpha = mix(alpha, ghost.a, ghostAmount * 0.008);
    }
    rgb = mix(rgb, hist.rgb, frameBlend * 0.005 + freezeAmount * 0.01);
    alpha = mix(alpha, hist.a, freezeAmount * 0.01);
    float hi = smoothstep(0.45, 1.1, fx_luma(rgb));
    rgb += streakTint.rgb * hi * highlightStreak * 0.005 *
           clamp(length(motion) / 40.0, 0.0, 1.5);
    int view = int(floor(viewMode + 0.5));
    if (view == 1) {
        float mag = clamp(length(motion) / max(searchRadius, 1.0),
                          0.0, 1.5);
        vec3 dirCol = fx_hsv2rgb(vec3(
            fract(atan(motion.y, motion.x) / 6.2831853 + 0.5), 0.85,
            clamp(mag, 0.0, 1.0)));
        rgb = mix(dirCol, viewTint.rgb, 0.25) * (0.2 + mag) *
              (0.4 + confidence * 0.6);
        alpha = 1.0;
    } else if (view == 2) {
        rgb = abs(orig.rgb - hist.rgb) * 2.2;
        alpha = 1.0;
    }
    rgb = vm_grade(rgb);
    rgb = vm_post(rgb, uv, glowTex);
    return vm_finish(orig, rgb, alpha);
}
""",
    margin=384, groups=("glow", "grain"), uses=["history"],
)


# ==========================================================================
# 2. ScaleUp — Sharp / Cartoon modes, up to 10x (original controls first).
#    P1 bilateral base, P2 large scale, final reconstruction kernels +
#    multi-band detail with coring.
# ==========================================================================
plugin(
    slug="scaleup", name="ScaleUp", category="Vimager Enhance",
    summary=("Upscale look up to 10x in Sharp or Cartoon mode: "
             "reconstruction filtering, guided detail reconstruction, "
             "noise and block reduction with clean edges."),
    core_params=[
        E("scaleMode", "Mode", ["Sharp", "Cartoon", "Fast", "Bicubic",
                               "Nearest"], 0),
        F("scaleFactor", "Scale Factor (x)", 2.0, 1.0, 10.0),
        E("reconstructMode", "Reconstruction",
          ["Bicubic", "Lanczos", "Bilinear", "Nearest", "Smooth"], 0),
        F("detailAmount", "Detail Amount (%)", 60, 0, 200),
        F("detailRadius", "Detail Radius (px)", 6, 1, 40),
        F("detailThreshold", "Detail Threshold (%)", 8, 0, 60),
        F("microDetail", "Micro Detail (%)", 40, 0, 200),
        F("microRadius", "Micro Radius (px)", 1.6, 0.5, 8),
        F("textureEnhance", "Texture Enhance (%)", 40, 0, 200),
        F("clarityAmount", "Clarity (%)", 30, 0, 150),
        F("clarityRadius", "Clarity Radius (px)", 28, 4, 120),
        F("edgeSharpen", "Edge Sharpen (%)", 50, 0, 200),
        F("edgeThreshold", "Edge Threshold (%)", 12, 0, 80),
        F("haloSuppress", "Halo Suppress (%)", 60, 0, 100),
        F("denoiseAmount", "Denoise Amount (%)", 40, 0, 100),
        F("denoiseThreshold", "Denoise Threshold (%)", 18, 0, 80),
        F("rangeSigma", "Range Sigma (%)", 24, 4, 80),
        F("flatSmooth", "Flat Area Smooth (%)", 45, 0, 100),
        F("chromaDetail", "Chroma Detail (%)", 50, 0, 150),
        F("chromaDenoise", "Chroma Denoise (%)", 45, 0, 100),
        F("deblockAmount", "Deblock Amount (%)", 35, 0, 100),
        F("blockSize", "Block Size (px)", 8, 4, 32),
        F("aliasReduce", "Alias Reduce (%)", 35, 0, 100),
        F("ringingSuppress", "Ringing Suppress (%)", 50, 0, 100),
        F("cartoonFlatten", "Cartoon Flatten (%)", 60, 0, 100),
        F("cartoonEdge", "Cartoon Edge Darken (%)", 35, 0, 100),
        F("highlightRecover", "Highlight Recover (%)", 20, 0, 100),
        F("shadowRecover", "Shadow Recover (%)", 20, 0, 100),
        F("textureScale", "Texture Scale (px)", 3.0, 0.5, 14),
        F("localContrast", "Local Contrast (%)", 30, 0, 120),
        F("sharpenRadius", "Sharpen Radius (px)", 2.0, 0.5, 10),
        F("detailSoftness", "Detail Softness (%)", 35, 0, 100),
        F("grainRestore", "Grain Restore (%)", 12, 0, 80),
        F("chromaSharpen", "Chroma Sharpen (%)", 30, 0, 120),
        F("highlightDetail", "Highlight Detail (%)", 35, 0, 120),
        F("shadowDetail", "Shadow Detail (%)", 35, 0, 120),
        F("structureAmount", "Structure Enhance (%)", 30, 0, 120),
        F("pixelGridAmount", "Pixel Grid Show (%)", 0, 0, 100),
        C("gridColor", "Pixel Grid Colour", "#101418"),
        F("splitPosition", "Split Position (%)", 50, 0, 100),
        E("viewMode", "View", ["Result", "Detail Map", "Edge Map",
                               "Split Compare"], 0),
    ],
    preset_list=presets(
        ("Default", {}),
        ("2x Clean", {"scaleFactor": 2, "detailAmount": 50,
                      "denoiseAmount": 50, "edgeSharpen": 45}),
        ("4x Restore", {"scaleFactor": 4, "reconstructMode": 1,
                        "detailAmount": 85, "textureEnhance": 70,
                        "denoiseAmount": 55, "aliasReduce": 60}),
        ("10x Archive", {"scaleFactor": 10, "detailAmount": 110,
                         "microDetail": 80, "textureEnhance": 95,
                         "flatSmooth": 65, "contrast": 12}),
        ("Cartoon Clean", {"scaleMode": 1, "scaleFactor": 3,
                           "cartoonFlatten": 80, "cartoonEdge": 50,
                           "deblockAmount": 70, "saturation": 112}),
        ("Anime Lines", {"scaleMode": 1, "cartoonFlatten": 65,
                         "cartoonEdge": 85, "edgeSharpen": 70,
                         "detailAmount": 35}),
        ("Crisp Edges", {"edgeSharpen": 120, "haloSuppress": 80,
                         "detailAmount": 75, "clarityAmount": 50}),
        ("Soft Portrait", {"detailAmount": 28, "microDetail": 12,
                           "flatSmooth": 70, "denoiseAmount": 60,
                           "edgeSharpen": 22, "saturation": 105}),
        ("Texture Pop", {"textureEnhance": 130, "microDetail": 85,
                         "clarityAmount": 65, "detailAmount": 80}),
        ("Pixel Art", {"reconstructMode": 3, "scaleFactor": 4,
                       "pixelGridAmount": 55, "detailAmount": 8,
                       "denoiseAmount": 0, "saturation": 116}),
        ("Smooth Video", {"reconstructMode": 4, "aliasReduce": 75,
                          "ringingSuppress": 80, "denoiseAmount": 50,
                          "detailAmount": 42}),
        ("Low Light", {"denoiseAmount": 80, "flatSmooth": 75,
                       "shadowRecover": 55, "detailAmount": 38,
                       "chromaDenoise": 80}),
        ("Print Sharp", {"detailAmount": 95, "edgeSharpen": 90,
                         "microDetail": 70, "haloSuppress": 85,
                         "contrast": 16}),
        ("Split Compare", {"viewMode": 3, "scaleFactor": 4,
                           "detailAmount": 90}),
    ),
    p1=bilateral_pass("detailRadius", "rangeSigma"),
    p2=large_pass("clarityRadius"),
    final_body=r"""
float su_kernel(float x, int mode) {
    float ax = abs(x);
    if (mode == 3) return ax < 0.5 ? 1.0 : 0.0;
    if (mode == 2) return max(1.0 - ax, 0.0);
    if (mode == 1) {
        if (ax >= 2.0) return 0.0;
        if (ax < 0.001) return 1.0;
        float px_ = AUREA_PI * x;
        return sin(px_) / px_ * sin(px_ * 0.5) / (px_ * 0.5);
    }
    // Catmull-Rom bicubic
    if (ax < 1.0) return 1.5 * ax * ax * ax - 2.5 * ax * ax + 1.0;
    if (ax < 2.0)
        return -0.5 * ax * ax * ax + 2.5 * ax * ax - 4.0 * ax + 2.0;
    return 0.0;
}
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    vec4 base = fx_straight(textureLod(fxa, uv, 0.0));
    vec4 large = fx_straight(textureLod(fxb, uv, 0.0));
    vec4 glowTex = textureLod(fxc, uv, 0.0);
    vec2 px = fx_px(uv);
    int recon = int(floor(reconstructMode + 0.5));
    int mode = int(floor(scaleMode + 0.5));
    if (mode == 3) recon = 0;
    else if (mode == 4) recon = 3;
    // --- reconstruction from the simulated low-resolution grid ----------
    vec3 rgb = orig.rgb;
    if (scaleFactor > 1.05 && recon != 4) {
        vec2 grid = px / scaleFactor - 0.5;
        vec2 cellId = floor(grid);
        vec2 frac_ = grid - cellId;
        vec4 acc = vec4(0.0);
        float wSum = 0.0;
        for (int j = -1; j <= 2; ++j) {
            for (int i = -1; i <= 2; ++i) {
                vec2 cell = cellId + vec2(float(i), float(j));
                vec2 centrePx = (cell + 0.5) * scaleFactor;
                float w = su_kernel(frac_.x - float(i), recon) *
                          su_kernel(frac_.y - float(j), recon);
                acc += fx_src(fx_uv(centrePx)) * w;
                wSum += w;
            }
        }
        rgb = fx_straight(acc / max(wSum, 0.001)).rgb;
    } else if (recon == 4) {
        rgb = mix(orig.rgb, base.rgb, 0.55);
    }
    if (mode == 2) rgb = mix(rgb, base.rgb, 0.18);  // Fast mode
    // --- guided base + multi-band detail with coring ----------------------
    vec3 midBand = orig.rgb - base.rgb;
    float localVar = dot(midBand, midBand);
    float guidedA = localVar / (localVar + 0.0016);
    vec3 guided = base.rgb + guidedA * midBand;
    float flatMask = 1.0 - smoothstep(denoiseThreshold * 0.003,
                                      denoiseThreshold * 0.003 + 0.07,
                                      length(midBand));
    rgb = mix(rgb, guided, clamp(denoiseAmount * 0.008 * flatMask +
                                 flatSmooth * 0.005 * flatMask,
                                 0.0, 0.9));
    float thr = detailThreshold * 0.0022 *
                (0.5 + detailSoftness * 0.01);
    float edge = vm_edge(uv, sharpenRadius);
    float edgeMask = smoothstep(edgeThreshold * 0.01,
                                edgeThreshold * 0.01 + 0.35, edge);
    float halo = 1.0 - edgeMask * haloSuppress * 0.006;
    rgb += vm_core(midBand, thr) * detailAmount * 0.01 * halo;
    vec2 mo = fx_uv(vec2(microRadius, microRadius));
    vec3 microAvg = (fx_straight(fx_src(uv + mo)).rgb +
                     fx_straight(fx_src(uv - mo)).rgb +
                     fx_straight(fx_src(uv + vec2(mo.x, -mo.y))).rgb +
                     fx_straight(fx_src(uv + vec2(-mo.x, mo.y))).rgb) *
                    0.25;
    vec3 micro = orig.rgb - microAvg;
    rgb += vm_core(micro, thr * 0.7) * microDetail * 0.01 * halo;
    rgb += vm_core(midBand, thr * 1.6) * textureEnhance * 0.007 *
           clamp(length(midBand) * 5.0, 0.0, 1.0);
    rgb += vm_core(base.rgb - large.rgb, thr * 2.0) *
           clarityAmount * 0.01;
    rgb += vm_core(base.rgb - large.rgb, thr * 2.6) *
           localContrast * 0.008;
    vec2 to = fx_uv(vec2(textureScale, textureScale));
    vec3 texAvg = (fx_straight(fx_src(uv + to)).rgb +
                   fx_straight(fx_src(uv - to)).rgb) * 0.5;
    rgb += vm_core(orig.rgb - texAvg, thr) * structureAmount * 0.007;
    float zoneDetail = mix(shadowDetail, highlightDetail,
                           smoothstep(0.15, 0.8, fx_luma(orig.rgb)));
    rgb += vm_core(micro, thr * 0.6) * zoneDetail * 0.005;
    float lumCh = fx_luma(midBand);
    rgb += (midBand - vec3(lumCh)) * chromaSharpen * 0.006;
    rgb += vec3((vm_ign(px + float(seed) * 3.1) - 0.5) *
                grainRestore * 0.0022 * flatMask);
    rgb += vm_core(midBand, thr) * edgeSharpen * 0.011 * edgeMask;
    float lumD = fx_luma(midBand);
    rgb += (midBand - vec3(lumD)) * (chromaDetail - 50.0) * 0.008;
    // --- chroma denoise / deblock / alias / ringing -----------------------
    float lumC = fx_luma(rgb);
    vec3 blurChroma = large.rgb - vec3(fx_luma(large.rgb));
    rgb = vec3(lumC) + mix(rgb - vec3(lumC), blurChroma,
                           chromaDenoise * 0.006 * flatMask);
    vec2 blockF = fract(px / max(blockSize, 1.0));
    vec2 blockDist = min(blockF, 1.0 - blockF) * blockSize;
    float boundary = 1.0 - smoothstep(0.0, 2.2,
                                      min(blockDist.x, blockDist.y));
    rgb = mix(rgb, base.rgb, boundary * deblockAmount * 0.007 *
              (1.0 - edgeMask * 0.7));
    rgb = mix(rgb, base.rgb, aliasReduce * 0.004 * edgeMask);
    float ring = clamp(length(rgb - orig.rgb) * 2.0, 0.0, 1.0);
    rgb = mix(rgb, orig.rgb, ringingSuppress * 0.005 * ring * edgeMask);
    // --- cartoon mode -------------------------------------------------------
    if (mode == 1) {
        vec3 flatCol = base.rgb;
        vec3 srgbF = fx_srgb(max(flatCol, vec3(0.0)));
        flatCol = fx_lin(floor(srgbF * 11.0 + 0.5) / 11.0);
        rgb = mix(rgb, flatCol, cartoonFlatten * 0.01);
        rgb *= 1.0 - edgeMask * cartoonEdge * 0.007;
    }
    float lum = fx_luma(rgb);
    float hiMask = smoothstep(0.55, 1.05, lum);
    rgb = mix(rgb, rgb / (rgb + vec3(0.55)) * 1.45,
              highlightRecover * 0.01 * hiMask);
    float shMask = 1.0 - smoothstep(0.0, 0.35, lum);
    rgb += vec3(shadowRecover * 0.0016) * shMask *
           (0.4 + fx_luma(large.rgb));
    vec2 gridF = fract(px / max(scaleFactor, 1.0));
    float gridLine = step(gridF.x, 0.06) + step(gridF.y, 0.06);
    rgb = mix(rgb, gridColor.rgb,
              clamp(gridLine, 0.0, 1.0) * pixelGridAmount * 0.01);
    int view = int(floor(viewMode + 0.5));
    if (view == 1) rgb = vec3(0.5) + midBand * 2.4;
    else if (view == 2) rgb = vec3(edgeMask);
    else if (view == 3) {
        float lx = aurea_layer_uv(uv).x;
        rgb = lx < splitPosition * 0.01 ? orig.rgb : rgb;
        rgb = mix(rgb, vec3(1.0),
                  1.0 - smoothstep(0.0, 0.004,
                                   abs(lx - splitPosition * 0.01)));
    }
    rgb = vm_grade(rgb);
    rgb = vm_post(rgb, uv, glowTex);
    return vm_finish(orig, rgb, orig.a);
}
""",
    margin=128, groups=(),
)


# ==========================================================================
# 3. StyleX — Cartoon / Style Transfer modes, Style Scale, Chroma Blend,
#    Luma Blend (original controls first). P1 anisotropic Kuwahara.
# ==========================================================================
STYLEX_P1 = (r"""
vec4 aurea_main(vec2 uv) {
    vec2 grad = vm_sobel(uv, 2.0);
    float gLen = length(grad);
    vec2 normal = gLen > 0.001 ? grad / gLen : vec2(1.0, 0.0);
    vec2 tangent = vec2(-normal.y, normal.x);
    float radius = smoothRadius * (0.45 + styleScale * 0.011);
    float elong = 1.0 + clamp(gLen * 3.0, 0.0, 1.0) * 0.9;
    vec4 bestMean = fx_src(uv);
    float bestVar = 1e5;
    // 4 quadrants in the edge-aligned frame, 12 taps each
    for (int q = 0; q < 4; ++q) {
        float qa = float(q) * AUREA_PI * 0.5 + AUREA_PI * 0.25;
        vec2 qDir = vec2(cos(qa), sin(qa));
        vec4 sum = vec4(0.0);
        float sumL = 0.0;
        float sumL2 = 0.0;
        float wSum = 0.0;
        for (int i = 0; i < 12; ++i) {
            float t = (float(i) + 0.5) / 12.0;
            float ang = qa + (fx_hash(vec2(float(i), float(q))) - 0.5) *
                        1.35;
            float rad = radius * sqrt(t);
            vec2 local = vec2(cos(ang), sin(ang)) * rad;
            vec2 off = tangent * local.x * elong + normal * local.y;
            vec4 s = fx_src(uv + fx_uv(off));
            float w = exp(-1.6 * t);
            sum += s * w;
            float l = fx_luma(s.rgb);
            sumL += l * w;
            sumL2 += l * l * w;
            wSum += w;
        }
        float meanL = sumL / max(wSum, 0.001);
        float var = max(sumL2 / max(wSum, 0.001) - meanL * meanL, 0.0);
        if (var < bestVar) {
            bestVar = var;
            bestMean = sum / max(wSum, 0.001);
        }
    }
    return bestMean;
}
""", 0.5, ())

plugin(
    slug="stylex", name="StyleX", category="Vimager Stylize",
    summary=("Cartoon, drawing, painting and halftone stylization, or "
             "style transfer from a reference layer, with style scale, "
             "chroma blend and luma blend controls."),
    core_params=[
        E("styleMode", "Mode", ["Cartoon", "Style Transfer"], 0),
        Layer("styleRef", "Style Reference Layer"),
        F("styleScale", "Style Scale (%)", 50, 0, 100),
        F("chromaBlend", "Chroma Blend (%)", 55, 0, 100),
        F("lumaBlend", "Luma Blend (%)", 45, 0, 100),
        F("styleStrength", "Style Strength (%)", 90, 0, 100),
        E("stylePreset", "Style", ["Cartoon", "Anime", "Comic", "Drawing",
                                   "Painting", "Oil Painting",
                                   "Watercolour", "Halftone", "Pencil",
                                   "Neon Poster", "Vintage Print"], 0),
        F("smoothAmount", "Smoothing Amount (%)", 75, 0, 100),
        F("smoothRadius", "Smoothing Radius (px)", 9, 2, 40),
        F("rangeSigma", "Range Sigma (%)", 26, 4, 80),
        I("posterizeLevels", "Posterize Levels", 12, 3, 32),
        F("posterizeAmount", "Posterize Amount (%)", 50, 0, 100),
        E("paletteMode", "Palette Mode",
          ["Original Colours", "Palette Colours", "Gradient Map",
           "Duotone"], 0),
        F("paletteAmount", "Palette Amount (%)", 70, 0, 100),
        C("paletteColor1", "Palette Colour 1 (Shadow)", "#1B2436"),
        C("paletteColor2", "Palette Colour 2", "#7A4A63"),
        C("paletteColor3", "Palette Colour 3", "#E08E5A"),
        C("paletteColor4", "Palette Colour 4 (Highlight)", "#F6E3C2"),
        Gradient("paletteGradient", "Palette Gradient"),
        F("edgeAmount", "Edge Amount (%)", 55, 0, 150),
        F("edgeThreshold", "Edge Threshold (%)", 14, 0, 80),
        F("edgeWidth", "Edge Width (px)", 2.0, 0.5, 10),
        C("edgeColor", "Edge Colour", "#14100E"),
        E("edgeStyle", "Edge Style",
          ["Ink", "Pencil Hatch", "Glow Line", "Halftone Dots"], 0),
        F("brushScale", "Brush Scale (px)", 14, 3, 64),
        A("brushDirection", "Brush Direction", 35),
        F("brushAmount", "Brush Smear (%)", 30, 0, 100),
        F("paperAmount", "Paper Texture (%)", 18, 0, 100),
        F("paperScale", "Paper Scale (px)", 3.0, 0.5, 20),
        F("canvasAmount", "Canvas Texture (%)", 10, 0, 100),
        F("washAmount", "Wash Amount (%)", 25, 0, 100),
        F("washRadius", "Wash Radius (px)", 30, 4, 110),
        F("detailKeep", "Detail Keep (%)", 30, 0, 100),
        F("colorPop", "Colour Pop (%)", 25, 0, 150),
        F("halftoneScale", "Halftone Scale (px)", 7, 3, 28),
        A("halftoneAngle", "Halftone Angle", 20),
        F("splitPosition", "Split Position (%)", 50, 0, 100),
        E("viewMode", "View", ["Result", "Edges Only", "Palette Map",
                               "Split Compare"], 0),
    ],
    preset_list=presets(
        ("Default", {}),
        ("Anime Cel", {"stylePreset": 1, "posterizeLevels": 7,
                       "posterizeAmount": 85, "edgeAmount": 105,
                       "edgeThreshold": 10, "smoothAmount": 90,
                       "colorPop": 65, "saturation": 120}),
        ("Comic Ink", {"stylePreset": 2, "posterizeLevels": 6,
                       "posterizeAmount": 80, "edgeAmount": 130,
                       "edgeStyle": 3, "paletteMode": 1,
                       "paletteAmount": 50, "contrast": 20}),
        ("Pencil Drawing", {"stylePreset": 3, "edgeStyle": 1,
                            "edgeAmount": 115, "saturation": 10,
                            "paperAmount": 65, "posterizeAmount": 25,
                            "contrast": 24}),
        ("Oil Painting", {"stylePreset": 5, "brushAmount": 75,
                          "brushScale": 22, "canvasAmount": 55,
                          "styleScale": 70, "posterizeAmount": 35,
                          "paperAmount": 8}),
        ("Watercolour", {"stylePreset": 6, "washAmount": 75,
                         "washRadius": 48, "paperAmount": 60,
                         "edgeAmount": 22, "posterizeAmount": 30,
                         "saturation": 92, "brightness": 6}),
        ("Halftone Print", {"stylePreset": 7, "edgeStyle": 3,
                            "halftoneScale": 9, "posterizeLevels": 6,
                            "posterizeAmount": 70, "paperAmount": 40}),
        ("Neon Poster", {"stylePreset": 9, "paletteMode": 2,
                         "paletteAmount": 90, "edgeStyle": 2,
                         "edgeColor": "#33E1FF", "edgeAmount": 120,
                         "glowAmount": 80, "saturation": 135}),
        ("Vintage Print", {"stylePreset": 10, "paletteMode": 3,
                           "paletteAmount": 60, "grainAmount": 35,
                           "paperAmount": 50, "vignetteAmount": 40,
                           "temperature": 20}),
        ("Coarse Painting", {"stylePreset": 4, "styleScale": 90,
                             "smoothRadius": 16, "brushAmount": 60,
                             "detailKeep": 12}),
        ("Fine Cartoon", {"styleScale": 18, "smoothRadius": 5,
                          "posterizeAmount": 35, "edgeAmount": 45,
                          "detailKeep": 55}),
        ("Duotone Art", {"paletteMode": 3, "paletteAmount": 100,
                         "paletteColor1": "#101E3C",
                         "paletteColor4": "#FFD9A0",
                         "posterizeAmount": 40}),
        ("Reference Transfer", {"styleMode": 1, "chromaBlend": 25,
                                "lumaBlend": 75, "styleStrength": 95}),
        ("Subtle Stylize", {"styleStrength": 45, "smoothAmount": 45,
                            "posterizeAmount": 22, "edgeAmount": 26,
                            "detailKeep": 65}),
    ),
    p1=STYLEX_P1,
    p2=large_pass("washRadius"),
    final_body=r"""
vec3 sx_palette(float t) {
    vec3 c = paletteColor1.rgb;
    c = mix(c, paletteColor2.rgb, smoothstep(0.0, 0.38, t));
    c = mix(c, paletteColor3.rgb, smoothstep(0.38, 0.72, t));
    c = mix(c, paletteColor4.rgb, smoothstep(0.72, 1.0, t));
    return c;
}
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    vec4 kuwahara = fx_straight(textureLod(fxa, uv, 0.0));
    vec4 wash = fx_straight(textureLod(fxb, uv, 0.0));
    vec4 glowTex = textureLod(fxc, uv, 0.0);
    vec2 px = fx_px(uv);
    int style = int(floor(stylePreset + 0.5));
    float fSmooth = 1.0; float fPoster = 1.0; float fEdge = 1.0;
    float fPaper = 1.0; float fWash = 1.0; float fBrush = 1.0;
    float fSat = 1.0;
    if (style == 1) { fPoster = 1.7; fEdge = 1.6; fSmooth = 1.2; }
    else if (style == 2) { fPoster = 1.6; fEdge = 1.9; fSat = 1.2; }
    else if (style == 3) { fEdge = 1.7; fPaper = 2.0; fSat = 0.15; }
    else if (style == 4) { fBrush = 1.5; fSmooth = 1.15; }
    else if (style == 5) { fBrush = 2.0; fSmooth = 1.25; }
    else if (style == 6) { fWash = 2.0; fPaper = 2.0; fEdge = 0.45; }
    else if (style == 7) { fPoster = 1.5; fEdge = 0.6; }
    else if (style == 8) { fEdge = 1.8; fPaper = 2.2; fSat = 0.1; }
    else if (style == 9) { fPoster = 1.5; fEdge = 1.5; fSat = 1.45; }
    else if (style == 10) { fPaper = 1.8; fSat = 0.82; }
    // brush smear sample position
    vec2 brushDir = fx_dir(brushDirection);
    float brushNoise = fx_fbm(px / max(brushScale, 1.0) +
                              float(seed) * 0.37, 3) - 0.5;
    vec2 suv = uv + fx_uv(brushDir * brushNoise * brushAmount * 0.2 *
                          fBrush);
    vec4 centre = fx_straight(fx_src(suv));
    // bilateral refinement of the Kuwahara base
    vec4 acc = vec4(0.0);
    float wSum = 0.0;
    float sigma = max(rangeSigma * 0.01, 0.02);
    for (int i = 0; i < 28; ++i) {
        float t = (float(i) + 0.5) / 28.0;
        float ang = float(i) * 2.39996323;
        float rad = smoothRadius * 0.7 * sqrt(t);
        vec4 s = textureLod(fxa, suv + fx_uv(vec2(cos(ang), sin(ang)) *
                                             rad), 0.0);
        vec3 d = fx_straight(s).rgb - kuwahara.rgb;
        float w = exp(-2.0 * t) *
                  exp(-dot(d, d) / (2.0 * sigma * sigma));
        acc += s * w;
        wSum += w;
    }
    vec3 smoothed = fx_straight(acc / max(wSum, 0.001)).rgb;
    vec3 rgb = mix(centre.rgb, smoothed,
                   clamp(smoothAmount * 0.01 * fSmooth, 0.0, 1.0));
    rgb = mix(rgb, wash.rgb, clamp(washAmount * 0.01 * fWash, 0.0, 0.92));
    rgb += vm_core(orig.rgb - wash.rgb, 0.015) * detailKeep * 0.01;
    // posterize + palette
    float lum = clamp(fx_luma(rgb), 0.0, 1.0);
    vec3 srgb = fx_srgb(max(rgb, vec3(0.0)));
    float levels = max(float(posterizeLevels), 2.0);
    vec3 poster = floor(srgb * (levels - 1.0) + 0.5) / (levels - 1.0);
    rgb = mix(rgb, fx_lin(poster),
              clamp(posterizeAmount * 0.01 * fPoster, 0.0, 1.0));
    int palMode = int(floor(paletteMode + 0.5));
    if (style == 9 && palMode == 0) palMode = 2;
    if (style == 10 && palMode == 0) palMode = 3;
    vec3 palCol = rgb;
    if (palMode == 1) palCol = sx_palette(lum) * (0.35 + lum * 1.15);
    else if (palMode == 2) palCol = paletteGradient(lum).rgb *
                                    (0.3 + lum * 1.2);
    else if (palMode == 3) palCol = mix(paletteColor1.rgb,
                                        paletteColor4.rgb,
                                        smoothstep(0.05, 0.95, lum));
    if (palMode != 0)
        rgb = mix(rgb, palCol, clamp(paletteAmount * 0.01, 0.0, 1.0));
    float lum2 = fx_luma(rgb);
    rgb = mix(vec3(lum2), rgb, fSat * (1.0 + colorPop * 0.01));
    // chroma / luma blend with the original (documented controls)
    float lumO = fx_luma(orig.rgb);
    vec3 chromaStylized = rgb - vec3(fx_luma(rgb));
    vec3 chromaOrig = orig.rgb - vec3(lumO);
    float lumMix = mix(fx_luma(rgb), lumO, lumaBlend * 0.004);
    rgb = vec3(lumMix) + mix(chromaStylized, chromaOrig,
                             chromaBlend * 0.01);
    // style transfer from reference layer
    if (int(floor(styleMode + 0.5)) == 1 && styleRef_connected) {
        vec4 ref = fx_straight(textureLod(styleRef, uv, 0.0));
        vec2 ro = fx_uv(vec2(3.0, 3.0));
        vec3 refAvg = (fx_straight(textureLod(styleRef, uv + ro, 0.0)).rgb +
                       fx_straight(textureLod(styleRef, uv - ro, 0.0)).rgb) *
                      0.5;
        vec3 refChroma = refAvg - vec3(fx_luma(refAvg));
        vec3 refTexture = ref.rgb - refAvg;
        vec3 transferred = vec3(fx_luma(rgb)) +
            mix(refChroma, chromaOrig, chromaBlend * 0.01) +
            refTexture * (0.4 + styleScale * 0.008);
        transferred = mix(transferred,
                          vec3(fx_luma(refAvg)) +
                          (transferred - vec3(fx_luma(transferred))),
                          lumaBlend * 0.006);
        rgb = mix(rgb, transferred, 0.85);
    }
    // edges
    float edge = vm_edge(suv, edgeWidth);
    float edgeMask = smoothstep(edgeThreshold * 0.01,
                                edgeThreshold * 0.01 + 0.3, edge);
    int eStyle = int(floor(edgeStyle + 0.5));
    if (style == 3 || style == 8) eStyle = 1;
    if (style == 7 && eStyle == 0) eStyle = 3;
    if (style == 9 && eStyle == 0) eStyle = 2;
    float edgeW = clamp(edgeMask * edgeAmount * 0.01 * fEdge, 0.0, 1.0);
    if (eStyle == 1) {
        float hatch1 = 0.5 + 0.5 * sin((px.x + px.y) * 0.55 +
                                       fx_noise(px / 9.0) * 4.0);
        float hatch2 = 0.5 + 0.5 * sin((px.x - px.y) * 0.55);
        float tone = clamp(1.0 - lum, 0.0, 1.0);
        float hatch = mix(hatch1, hatch1 * hatch2,
                          smoothstep(0.45, 0.8, tone));
        rgb = mix(rgb, edgeColor.rgb,
                  clamp(edgeW * (0.3 + hatch * 0.7) +
                        tone * tone * 0.35 * fEdge, 0.0, 1.0));
    } else if (eStyle == 2) {
        rgb += edgeColor.rgb * edgeW * 1.4;
    } else if (eStyle == 3) {
        vec2 rot = fx_rot(px, halftoneAngle);
        vec3 dots = vec3(0.0);
        for (int ch = 0; ch < 3; ++ch) {
            vec2 cell = fract((rot + vec2(float(ch) * 2.3,
                                          float(ch) * 1.7)) /
                              max(halftoneScale, 1.0)) - 0.5;
            float chanLum = ch == 0 ? rgb.r : (ch == 1 ? rgb.g : rgb.b);
            float radius = sqrt(clamp(1.0 - chanLum, 0.0, 1.0)) * 0.62;
            dots[ch] = smoothstep(radius, radius - 0.18, length(cell));
        }
        vec3 halftone = vec3(1.0) - dots * vec3(0.85, 0.8, 0.75);
        rgb = mix(rgb, halftone * (0.35 + lum), 0.55 + edgeW * 0.3);
    } else {
        rgb = mix(rgb, edgeColor.rgb, edgeW);
    }
    float paper = fx_fbm(px / max(paperScale, 0.25) + float(seed), 4);
    rgb *= 1.0 + (paper - 0.5) * paperAmount * 0.006 * fPaper;
    float canvas = sin(px.x * 1.9) * sin(px.y * 1.9);
    rgb *= 1.0 + canvas * canvasAmount * 0.0022;
    rgb = mix(orig.rgb, rgb, styleStrength * 0.01);
    int view = int(floor(viewMode + 0.5));
    if (view == 1) {
        rgb = mix(vec3(0.96), edgeColor.rgb, edgeW);
        rgb *= 1.0 + (paper - 0.5) * paperAmount * 0.004;
    } else if (view == 2) {
        rgb = palMode == 0 ? sx_palette(lum) : palCol;
    } else if (view == 3) {
        float lx = aurea_layer_uv(uv).x;
        rgb = lx < splitPosition * 0.01 ? orig.rgb : rgb;
    }
    rgb = vm_grade(rgb);
    rgb = vm_post(rgb, uv, glowTex);
    return vm_finish(orig, rgb, orig.a);
}
""",
    margin=160, groups=("glow", "grain", "vignette"),
)


# ==========================================================================
# 4. ContrastUp — Contrast, Shadows, Midtones, Highlights, Histogram
#    (original order). P1 local mean+variance, CLAHE-style tiles.
# ==========================================================================
CONTRAST_P1 = (r"""
vec4 aurea_main(vec2 uv) {
    vec4 acc = vec4(0.0);
    float sumL = 0.0;
    float sumL2 = 0.0;
    float wSum = 0.0;
    int taps = vm_taps();
    for (int i = 0; i < 56; ++i) {
        if (i >= taps) break;
        float t = (float(i) + 0.5) / float(taps);
        float ang = float(i) * 2.39996323;
        float rad = localRadius * sqrt(t);
        vec4 s = fx_src(uv + fx_uv(vec2(cos(ang), sin(ang)) * rad));
        float w = exp(-2.2 * t);
        acc += s * w;
        float l = fx_luma(fx_straight(s).rgb);
        sumL += l * w;
        sumL2 += l * l * w;
        wSum += w;
    }
    vec3 mean = fx_straight(acc / max(wSum, 0.001)).rgb;
    float meanL = sumL / max(wSum, 0.001);
    float var = max(sumL2 / max(wSum, 0.001) - meanL * meanL, 0.0);
    // pack variance in alpha (clamped away from 0 for premultiply safety)
    return fx_out(vec4(mean, clamp(0.04 + sqrt(var) * 1.6, 0.04, 1.0)));
}
""", 0.5, ())

plugin(
    slug="contrastup", name="ContrastUp", category="Vimager Enhance",
    summary=("Global and local contrast with separate shadows, "
             "midtones and highlights, histogram shaping and "
             "tile-based local contrast that keeps a natural look."),
    core_params=[
        F("contrastAmount", "Contrast (%)", 45, -100, 150),
        F("shadowsAmount", "Shadows (%)", 25, -100, 150),
        F("midtonesAmount", "Midtones (%)", 30, -100, 150),
        F("highlightsAmount", "Highlights (%)", 25, -100, 150),
        F("histogramAmount", "Histogram (%)", 35, 0, 100),
        E("contrastMode", "Mode", ["Global + Local", "Global", "Local"], 0),
        F("localAmount", "Local Contrast (%)", 50, 0, 150),
        F("localRadius", "Local Radius (px)", 42, 6, 140),
        F("tileSize", "Tile Size (px)", 180, 48, 640),
        F("tileContrast", "Tile Contrast (%)", 45, 0, 150),
        F("clipLimit", "Clip Limit (%)", 40, 0, 100),
        F("clarityAmount", "Clarity (%)", 40, 0, 150),
        F("blackPoint", "Black Point (%)", 3, 0, 35),
        F("whitePoint", "White Point (%)", 98, 65, 100),
        F("tonePivot", "Tone Pivot (%)", 46, 15, 85),
        F("sCurveAmount", "S-Curve Amount (%)", 35, 0, 100),
        F("dynamicRange", "Dynamic Range Compress (%)", 20, 0, 100),
        F("detailContrast", "Detail Contrast (%)", 35, 0, 150),
        F("textureContrast", "Texture Contrast (%)", 30, 0, 150),
        F("colorContrast", "Colour Contrast (%)", 25, 0, 150),
        F("skinProtect", "Skin Protect (%)", 55, 0, 100),
        F("skyProtect", "Sky Protect (%)", 45, 0, 100),
        F("haloSuppress", "Halo Suppress (%)", 55, 0, 100),
        F("percentileLow", "Percentile Low (%)", 2, 0, 25),
        F("percentileHigh", "Percentile High (%)", 98, 75, 100),
        F("zoneWidth", "Zone Width (%)", 55, 20, 100),
        F("shadowLift", "Shadow Lift (%)", 12, 0, 80),
        F("highlightCompress", "Highlight Compress (%)", 25, 0, 100),
        F("shadowWidth", "Shadow Zone Width (%)", 55, 20, 100),
        F("midtoneWidth", "Midtone Zone Width (%)", 55, 20, 100),
        F("highlightWidth", "Highlight Zone Width (%)", 55, 20, 100),
        F("vibrance", "Vibrance (%)", 20, -60, 120),
        F("fadeAmount", "Fade (%)", 0, 0, 80),
        F("protectHighlights", "Protect Highlights (%)", 40, 0, 100),
        F("protectShadows", "Protect Shadows (%)", 35, 0, 100),
        F("localSoftness", "Local Softness (%)", 35, 0, 100),
        F("histogramBalance", "Histogram Balance (%)", 50, 0, 100),
        F("microRadius", "Micro Radius (px)", 2.0, 0.5, 8),
        F("splitPosition", "Split Position (%)", 50, 0, 100),
        E("viewMode", "View", ["Result", "Local Contrast Map",
                               "Zone Map", "Split Compare"], 0),
    ],
    preset_list=presets(
        ("Default", {}),
        ("Punchy", {"contrastAmount": 80, "localAmount": 75,
                    "clarityAmount": 70, "sCurveAmount": 60,
                    "saturation": 114, "colorContrast": 50}),
        ("Flat Log Rescue", {"contrastAmount": 95, "blackPoint": 9,
                             "whitePoint": 91, "sCurveAmount": 70,
                             "histogramAmount": 65, "saturation": 122}),
        ("Portrait Gentle", {"contrastAmount": 28, "localAmount": 32,
                             "clarityAmount": 20, "skinProtect": 90,
                             "shadowsAmount": 40, "saturation": 105}),
        ("Landscape", {"localAmount": 80, "tileContrast": 70,
                       "skyProtect": 75, "highlightsAmount": 45,
                       "saturation": 116}),
        ("HDR Tone", {"dynamicRange": 65, "highlightCompress": 65,
                      "shadowsAmount": 70, "localAmount": 80,
                      "tileContrast": 65, "clarityAmount": 70}),
        ("Moody Dark", {"contrastAmount": 75, "shadowsAmount": -35,
                        "blackPoint": 11, "saturation": 82,
                        "brightness": -7}),
        ("Bright Airy", {"shadowsAmount": 75, "highlightCompress": 50,
                         "contrastAmount": 22, "brightness": 9,
                         "saturation": 103}),
        ("Texture Grit", {"textureContrast": 100, "detailContrast": 85,
                          "clarityAmount": 85, "localRadius": 24,
                          "contrast": 20}),
        ("Tile EQ Strong", {"tileContrast": 105, "tileSize": 120,
                            "clipLimit": 25, "histogramAmount": 60,
                            "localAmount": 60}),
        ("Soft Contrast", {"contrastAmount": 20, "sCurveAmount": 18,
                           "localAmount": 26, "dynamicRange": 42,
                           "highlightCompress": 55}),
        ("Global Only", {"contrastMode": 1, "contrastAmount": 65,
                         "shadowsAmount": 45, "highlightsAmount": 45}),
        ("Local Only", {"contrastMode": 2, "localAmount": 90,
                        "clarityAmount": 65, "tileContrast": 60}),
        ("Split Compare", {"viewMode": 3, "contrastAmount": 80,
                           "localAmount": 80}),
    ),
    p1=CONTRAST_P1,
    p2=large_pass("tileSize"),
    final_body=r"""
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    vec4 localTex = textureLod(fxa, uv, 0.0);
    vec3 localMean = fx_straight(localTex).rgb;
    float localStd = max((localTex.a - 0.04) / 1.6, 0.004);
    vec4 glowTex = textureLod(fxc, uv, 0.0);
    vec2 px = fx_px(uv);
    int mode = int(floor(contrastMode + 0.5));
    float globalW = mode == 2 ? 0.0 : 1.0;
    float localW = mode == 1 ? 0.0 : 1.0;
    vec3 rgb = orig.rgb;
    float lum = fx_luma(rgb);
    float protect = clamp(vm_skin(rgb, 55.0) * skinProtect * 0.01 +
                          vm_sky(rgb) * skyProtect * 0.008, 0.0, 0.9);
    // --- CLAHE-style tile contrast (bilinear tile-centre interpolation) --
    vec2 tilePos = px / max(tileSize, 8.0) - 0.5;
    vec2 tileId = floor(tilePos);
    vec2 tileFrac = tilePos - tileId;
    float tileMean = 0.0;
    for (int j = 0; j < 2; ++j) {
        for (int i = 0; i < 2; ++i) {
            vec2 centre = (tileId + vec2(float(i), float(j)) + 0.5) *
                          tileSize;
            float w = (i == 0 ? 1.0 - tileFrac.x : tileFrac.x) *
                      (j == 0 ? 1.0 - tileFrac.y : tileFrac.y);
            tileMean += fx_luma(fx_straight(
                textureLod(fxb, fx_uv(centre), 0.0)).rgb) * w;
        }
    }
    float meanL = fx_luma(localMean);
    float dev = lum - meanL;
    float clip = 0.05 + clipLimit * 0.0035;
    float gain = 1.0 + tileContrast * 0.009 * localW;
    float eqDev = vm_soft(dev * gain, clip + localStd * 1.4);
    float eqLum = mix(lum, tileMean + (lum - tileMean) * 0.55 + eqDev,
                      tileContrast * 0.005 * localW *
                      (1.0 - protect * 0.55));
    float histEq = smoothstep(percentileLow * 0.01,
                              percentileHigh * 0.01, lum);
    eqLum = mix(eqLum, histEq * (0.22 + lum * 0.98),
                histogramAmount * 0.008 * globalW *
                (0.4 + histogramBalance * 0.012));
    rgb *= clamp(eqLum / max(lum, 0.001), 0.3, 3.2);
    // --- local / clarity / detail bands ------------------------------------
    float edge = vm_edge(uv, 2.5);
    float haloGate = 1.0 - edge * haloSuppress * 0.006;
    vec3 detail = orig.rgb - localMean;
    rgb += vm_core(detail, 0.008) * localAmount * 0.009 * localW *
           haloGate * (1.0 - protect * 0.6);
    float midMask = clamp(1.0 - abs(clamp(fx_luma(rgb), 0.0, 1.0) -
                                    0.5) * 1.7, 0.0, 1.0);
    rgb += vm_core(detail, 0.012) * clarityAmount * 0.008 * midMask *
           localW;
    vec2 mo = fx_uv(vec2(microRadius, microRadius));
    vec3 microAvg = (fx_straight(fx_src(uv + mo)).rgb +
                     fx_straight(fx_src(uv - mo)).rgb +
                     fx_straight(fx_src(uv + vec2(mo.x, -mo.y))).rgb +
                     fx_straight(fx_src(uv + vec2(-mo.x, mo.y))).rgb) *
                    0.25;
    vec3 micro = orig.rgb - microAvg;
    rgb += vm_core(micro, 0.006 * (0.5 + localSoftness * 0.01)) *
           detailContrast * 0.009;
    rgb += vm_core(micro, 0.014) * textureContrast * 0.008 *
           clamp(length(micro) * 5.0, 0.0, 1.0);
    float lumC = fx_luma(rgb);
    rgb = vec3(lumC) + (rgb - vec3(lumC)) *
          (1.0 + colorContrast * 0.007 * (1.0 - protect * 0.5));
    // --- zone contrast: shadows / midtones / highlights ---------------------
    float lumS = clamp(fx_luma(fx_srgb(max(rgb, vec3(0.0)))), 0.0, 1.0);
    float zw = zoneWidth * 0.01;
    float wSh = exp(-pow((lumS - 0.16) /
                         (0.30 * zw * shadowWidth * 0.018 + 0.08), 2.0));
    float wMid = exp(-pow((lumS - 0.50) /
                          (0.34 * zw * midtoneWidth * 0.018 + 0.08), 2.0));
    float wHi = exp(-pow((lumS - 0.84) /
                         (0.30 * zw * highlightWidth * 0.018 + 0.08), 2.0));
    float zoneProtect = clamp(wHi * protectHighlights * 0.005 +
                              wSh * protectShadows * 0.005, 0.0, 0.8);
    float zoneGain = 1.0 + (shadowsAmount * wSh + midtonesAmount * wMid +
                            highlightsAmount * wHi) * 0.0045 * globalW *
                     (1.0 - protect * 0.45) * (1.0 - zoneProtect);
    float pivot = tonePivot * 0.01;
    rgb = (rgb - pivot) * zoneGain *
          (1.0 + contrastAmount * 0.006 * globalW *
           (1.0 - protect * 0.4)) + pivot;
    // --- global tone shaping --------------------------------------------------
    vec3 srgb = fx_srgb(max(rgb, vec3(0.0)));
    vec3 sCurve = srgb * srgb * (3.0 - 2.0 * srgb);
    rgb = mix(rgb, fx_lin(sCurve), sCurveAmount * 0.01 * globalW);
    float lo = blackPoint * 0.01;
    float hi = max(whitePoint * 0.01, lo + 0.05);
    rgb = clamp((rgb - lo) / (hi - lo), 0.0, 4.0) * mix(1.0, hi, 0.35);
    float lum2 = fx_luma(rgb);
    rgb += vec3(shadowLift * 0.002) *
           pow(clamp(1.0 - lum2, 0.0, 1.0), 2.0);
    float hiMask = smoothstep(0.5, 1.1, lum2);
    rgb = mix(rgb, rgb / (rgb + vec3(0.6)) * 1.5,
              highlightCompress * 0.01 * hiMask);
    rgb = mix(rgb, rgb / (rgb + vec3(0.45)) * 1.35,
              dynamicRange * 0.008);
    float lumV = fx_luma(rgb);
    rgb = vec3(lumV) + (rgb - vec3(lumV)) *
          (1.0 + vibrance * 0.006 *
           (1.0 - clamp(length(rgb - vec3(lumV)) * 2.4, 0.0, 1.0)));
    rgb = mix(rgb, rgb * 0.82 + vec3(0.055), fadeAmount * 0.01);
    int view = int(floor(viewMode + 0.5));
    if (view == 1) rgb = vec3(0.5) + detail * 2.2;
    else if (view == 2)
        rgb = vec3(wSh, wMid, wHi) * (0.25 + lumS);
    else if (view == 3) {
        float lx = aurea_layer_uv(uv).x;
        rgb = lx < splitPosition * 0.01 ? orig.rgb : rgb;
    }
    rgb = vm_grade(rgb);
    rgb = vm_post(rgb, uv, glowTex);
    return vm_finish(orig, rgb, orig.a);
}
""",
    margin=180, groups=(),
)


# ==========================================================================
# 5. ClearPlus — Dehaze (advanced mode), Shadows/Highlights, Histogram,
#    White Balance, Details (original order). P1 dark-channel min-filter.
# ==========================================================================
CLEAR_P1 = (r"""
vec4 aurea_main(vec2 uv) {
    vec4 acc = vec4(0.0);
    float dark = 1e5;
    float wSum = 0.0;
    int taps = vm_taps();
    for (int i = 0; i < 56; ++i) {
        if (i >= taps) break;
        float t = (float(i) + 0.5) / float(taps);
        float ang = float(i) * 2.39996323;
        float rad = darkRadius * sqrt(t);
        vec4 s = fx_src(uv + fx_uv(vec2(cos(ang), sin(ang)) * rad));
        vec3 ss = fx_straight(s).rgb;
        dark = min(dark, min(min(ss.r, ss.g), ss.b));
        float w = exp(-1.8 * t);
        acc += s * w;
        wSum += w;
    }
    vec3 mean = fx_straight(acc / max(wSum, 0.001)).rgb;
    // pack dark channel in alpha (clamped for premultiply safety)
    return fx_out(vec4(mean, clamp(dark, 0.03, 1.0)));
}
""", 0.5, ())

plugin(
    slug="clearplus", name="ClearPlus", category="Vimager Enhance",
    summary=("Enhance hazy, underwater and low-light footage: dehaze "
             "with an advanced halo-reduced mode, shadows and "
             "highlights recovery, histogram, white balance, details."),
    core_params=[
        F("dehazeAmount", "Dehaze (%)", 55, 0, 100),
        E("dehazeMode", "Dehaze Mode", ["Advanced", "Standard"], 0),
        F("shadowsAmount", "Shadows (%)", 35, -50, 120),
        F("highlightsAmount", "Highlights (%)", 25, -80, 80),
        F("histogramAmount", "Histogram (%)", 35, 0, 100),
        F("whiteBalanceTemp", "White Balance Temp (%)", 0, -100, 100),
        F("whiteBalanceTint", "White Balance Tint (%)", 0, -100, 100),
        F("detailsAmount", "Details (%)", 45, 0, 150),
        F("underwaterAmount", "Underwater Correction (%)", 0, 0, 100),
        F("lowLightAmount", "Low Light Enhance (%)", 0, 0, 100),
        F("skyEnhance", "Sky Enhance (%)", 35, 0, 100),
        F("skyProtect", "Sky Protect (%)", 60, 0, 100),
        C("airlightColor", "Airlight Colour", "#DCE6EE"),
        F("airlightAmount", "Airlight Amount (%)", 75, 0, 100),
        F("transmissionFloor", "Transmission Floor (%)", 16, 4, 60),
        F("darkRadius", "Dark Channel Radius (px)", 16, 4, 64),
        F("haloSuppress", "Halo Suppress (%)", 60, 0, 100),
        F("contrastAmount", "Contrast (%)", 30, -50, 120),
        F("saturationRestore", "Saturation Restore (%)", 35, 0, 120),
        F("colorCastRemove", "Colour Cast Remove (%)", 30, 0, 100),
        F("localContrast", "Local Contrast (%)", 35, 0, 120),
        F("clarityAmount", "Clarity (%)", 30, 0, 120),
        F("denoiseAmount", "Denoise Amount (%)", 30, 0, 100),
        F("chromaDenoise", "Chroma Denoise (%)", 40, 0, 100),
        F("bandingReduce", "Banding Reduce (%)", 35, 0, 100),
        F("blackPoint", "Black Point (%)", 3, 0, 30),
        F("whitePoint", "White Point (%)", 98, 70, 100),
        F("depthFade", "Distance Fade Correct (%)", 25, 0, 100),
        F("detailsRadius", "Details Radius (px)", 3.0, 0.5, 14),
        F("underwaterRed", "Underwater Red Boost (%)", 60, 0, 150),
        F("skySaturation", "Sky Saturation (%)", 35, 0, 120),
        F("horizonPosition", "Horizon Position (%)", 42, 0, 100),
        F("temporalSmooth", "Flicker Reduce (%)", 40, 0, 100),
        F("noiseThreshold", "Noise Threshold (%)", 18, 0, 70),
        F("saturationProtect", "Saturation Protect (%)", 45, 0, 100),
        F("shadowRadius", "Shadow Recovery Radius (px)", 30, 6, 120),
        F("splitPosition", "Split Position (%)", 50, 0, 100),
        E("viewMode", "View", ["Result", "Transmission Map",
                               "Dark Channel", "Split Compare"], 0),
    ],
    preset_list=presets(
        ("Default", {}),
        ("Hazy Landscape", {"dehazeAmount": 75, "skyProtect": 75,
                            "saturationRestore": 55,
                            "clarityAmount": 50, "saturation": 112}),
        ("Foggy Morning", {"dehazeAmount": 65, "airlightAmount": 90,
                           "contrastAmount": 45, "shadowsAmount": 20,
                           "temperature": 8}),
        ("Underwater", {"dehazeAmount": 60, "underwaterAmount": 85,
                        "whiteBalanceTemp": 45, "colorCastRemove": 70,
                        "saturationRestore": 65, "saturation": 118}),
        ("Deep Blue Water", {"underwaterAmount": 100,
                             "whiteBalanceTemp": 65,
                             "whiteBalanceTint": -25,
                             "dehazeAmount": 70, "detailsAmount": 60}),
        ("Low Light Street", {"lowLightAmount": 80, "shadowsAmount": 75,
                              "denoiseAmount": 65, "chromaDenoise": 70,
                              "contrastAmount": 40, "grainAmount": 12}),
        ("Night Rescue", {"lowLightAmount": 100, "shadowsAmount": 95,
                          "histogramAmount": 60, "denoiseAmount": 75,
                          "blackPoint": 6}),
        ("Sky Enhance", {"skyEnhance": 85, "dehazeAmount": 45,
                         "skyProtect": 85, "saturation": 115,
                         "highlightsAmount": -20}),
        ("Drone Aerial", {"dehazeAmount": 70, "depthFade": 70,
                          "detailsAmount": 70, "localContrast": 55,
                          "clarityAmount": 55}),
        ("Backlit Flat", {"shadowsAmount": 80, "highlightsAmount": -45,
                          "histogramAmount": 55, "dehazeAmount": 35,
                          "contrastAmount": 45}),
        ("Gentle Clear", {"dehazeAmount": 32, "contrastAmount": 18,
                          "detailsAmount": 30, "histogramAmount": 22}),
        ("Strong Dehaze", {"dehazeAmount": 95, "transmissionFloor": 10,
                           "haloSuppress": 80, "contrastAmount": 55,
                           "saturationRestore": 70}),
        ("Standard Mode", {"dehazeMode": 1, "dehazeAmount": 60}),
        ("Transmission Debug", {"viewMode": 1, "dehazeAmount": 80}),
    ),
    p1=CLEAR_P1,
    p2=large_pass("darkRadius"),
    final_body=r"""
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    vec4 darkTex = textureLod(fxa, uv, 0.0);
    vec3 localMean = fx_straight(darkTex).rgb;
    float dark = darkTex.a;
    vec4 largeTex = textureLod(fxb, uv, 0.0);
    vec3 largeMean = fx_straight(largeTex).rgb;
    float darkSmooth = largeTex.a;
    vec4 glowTex = textureLod(fxc, uv, 0.0);
    vec3 rgb = orig.rgb;
    float lum = fx_luma(rgb);
    float skyMask = vm_sky(rgb);
    // --- dark-channel transmission -----------------------------------------
    vec3 air = airlightColor.rgb * (0.35 + airlightAmount * 0.0085);
    float airLum = max(fx_luma(air), 0.05);
    float omega = dehazeAmount * 0.01;
    float darkUse = mix(dark, darkSmooth, 0.55);
    float transmission = 1.0 - omega * clamp(darkUse / airLum, 0.0, 1.2);
    // distance fade: haze usually thickens toward the horizon (top)
    float horizon = clamp((horizonPosition * 0.01 -
                           aurea_layer_uv(uv).y) * 2.2 + 0.5, 0.0, 1.0);
    transmission -= depthFade * 0.0012 * horizon * omega;
    if (int(floor(dehazeMode + 0.5)) == 0) {
        // Advanced: guided refinement — transmission follows image edges
        float guided = (lum - fx_luma(localMean)) *
                       (0.35 + haloSuppress * 0.006);
        transmission += guided * omega;
    }
    transmission *= 1.0 - skyMask * skyProtect * 0.006 * omega;
    transmission = clamp(transmission, transmissionFloor * 0.01, 1.0);
    vec3 dehazed = (rgb - air) / transmission + air;
    rgb = mix(rgb, dehazed, clamp(omega * 1.15, 0.0, 1.0));
    // --- underwater: red attenuates fastest, compensate by depth proxy ----
    if (underwaterAmount > 0.01) {
        float depthProxy = clamp(1.0 - transmission, 0.0, 1.0) *
                           underwaterAmount * 0.01;
        rgb.r *= 1.0 + depthProxy * underwaterRed * 0.025;
        rgb.g *= 1.0 + depthProxy * 0.35;
        rgb.b *= 1.0 - depthProxy * 0.18;
    }
    // white balance + colour cast removal (grey-world on large mean)
    rgb *= vec3(1.0 + whiteBalanceTemp * 0.0028,
                1.0 + whiteBalanceTint * 0.0016,
                1.0 - whiteBalanceTemp * 0.0028);
    float meanLum = max(fx_luma(largeMean), 0.01);
    vec3 castGain = clamp(vec3(meanLum) / max(largeMean, vec3(0.01)),
                          vec3(0.55), vec3(1.8));
    rgb *= mix(vec3(1.0), castGain, colorCastRemove * 0.006);
    // --- shadows / highlights / low light ------------------------------------
    float lum2 = fx_luma(rgb);
    float shW = pow(clamp(1.0 - lum2, 0.0, 1.0), 1.8);
    float hiW = smoothstep(0.5, 1.05, lum2);
    rgb += vec3(shadowsAmount * 0.0022) * shW *
           (0.35 + fx_luma(localMean));
    rgb *= 1.0 + highlightsAmount * 0.004 * hiW;
    if (lowLightAmount > 0.01) {
        float lift = lowLightAmount * 0.01;
        rgb = mix(rgb, pow(max(rgb, vec3(0.0)), vec3(1.0 - lift * 0.42)),
                  lift * shW + lift * 0.25);
    }
    // histogram + contrast + local contrast
    float histEq = smoothstep(0.02, 0.98, clamp(fx_luma(rgb), 0.0, 1.0));
    rgb *= clamp(mix(1.0, histEq / max(fx_luma(rgb), 0.001),
                     histogramAmount * 0.005), 0.4, 2.6);
    float pivot = 0.42;
    rgb = (rgb - pivot) * (1.0 + contrastAmount * 0.007) + pivot;
    vec3 detail = orig.rgb - localMean;
    float edge = vm_edge(uv, 2.5);
    rgb += vm_core(detail, 0.01) * localContrast * 0.008 *
           (1.0 - edge * haloSuppress * 0.005);
    rgb += vm_core(detail, 0.016) * clarityAmount * 0.007 *
           clamp(1.0 - abs(clamp(lum2, 0.0, 1.0) - 0.5) * 1.6, 0.0, 1.0);
    vec2 do_ = fx_uv(vec2(detailsRadius, detailsRadius));
    vec3 detailAvg = (fx_straight(fx_src(uv + do_)).rgb +
                      fx_straight(fx_src(uv - do_)).rgb) * 0.5;
    rgb += vm_core(orig.rgb - detailAvg, 0.006) * detailsAmount * 0.009;
    rgb += vec3(shadowsAmount * 0.0009) * shW *
           clamp(shadowRadius / 30.0, 0.3, 2.0) *
           fx_luma(largeMean);
    // saturation restore + sky
    float lum3 = fx_luma(rgb);
    float satProtectW = 1.0 - clamp(length(rgb - vec3(lum3)) * 2.2,
                                    0.0, 1.0) *
                        saturationProtect * 0.007;
    rgb = vec3(lum3) + (rgb - vec3(lum3)) *
          (1.0 + saturationRestore * 0.007 * satProtectW +
           skyMask * (skyEnhance * 0.006 + skySaturation * 0.005));
    // denoise (shadows / low light) + chroma + deband
    float noiseGate = smoothstep(noiseThreshold * 0.003,
                                 noiseThreshold * 0.003 + 0.06,
                                 length(detail));
    float noiseW = clamp(denoiseAmount * 0.008 * (1.0 - noiseGate * 0.6) *
                         (0.3 + shW + lowLightAmount * 0.006), 0.0, 0.85);
    rgb = mix(rgb, localMean + detail * 0.35,
              noiseW * (1.0 - edge * 0.75));
    float lum4 = fx_luma(rgb);
    vec3 blurChroma = largeMean - vec3(fx_luma(largeMean));
    rgb = vec3(lum4) + mix(rgb - vec3(lum4), blurChroma,
                           chromaDenoise * 0.005 * (0.4 + shW * 0.6));
    float lowGrad = 1.0 - smoothstep(0.008, 0.08, length(detail));
    rgb = mix(rgb, largeMean, bandingReduce * 0.005 * lowGrad *
              (1.0 - edge));
    rgb += vec3((vm_ign(fx_px(uv) + float(seed)) - 0.5) *
                bandingReduce * 0.0016 * lowGrad);
    float lo = blackPoint * 0.01;
    float hi = max(whitePoint * 0.01, lo + 0.05);
    rgb = clamp((rgb - lo) / (hi - lo), 0.0, 4.0) * mix(1.0, hi, 0.35);
    vec4 hist = fx_straight(textureLod(aurea_history, uv, 0.0));
    float frameDiff = length(orig.rgb - hist.rgb);
    float staticMask = 1.0 - smoothstep(0.015, 0.16, frameDiff);
    rgb = mix(rgb, hist.rgb, temporalSmooth * 0.0035 * staticMask);
    int view = int(floor(viewMode + 0.5));
    if (view == 1) rgb = vec3(transmission);
    else if (view == 2) rgb = vec3(darkUse);
    else if (view == 3) {
        float lx = aurea_layer_uv(uv).x;
        rgb = lx < splitPosition * 0.01 ? orig.rgb : rgb;
    }
    rgb = vm_grade(rgb);
    rgb = vm_post(rgb, uv, glowTex);
    return vm_finish(orig, rgb, orig.a);
}
""",
    margin=160, groups=("grain",), uses=["history"],
)


# ==========================================================================
# 6. ColorX — five modes, HSL + density per colour (original order).
#    P1 blurred guide for spatially feathered masks.
# ==========================================================================
def _hsld(prefix, label):
    return [
        F(prefix + "Hue", label + " Hue (deg)", 0, -90, 90),
        F(prefix + "Sat", label + " Saturation (%)", 0, -100, 150),
        F(prefix + "Light", label + " Lightness (%)", 0, -100, 100),
        F(prefix + "Density", label + " Density (%)", 0, -100, 100),
    ]


plugin(
    slug="colorx", name="ColorX", category="Vimager Color",
    summary=("Selective colour grading: hue, saturation, lightness and "
             "density together on specific colours, in Hue, Hue Custom, "
             "Saturation, Lightness and Advanced modes."),
    core_params=[
        E("colorMode", "Mode", ["Hue", "Hue Custom", "Saturation",
                                "Lightness", "Advanced"], 0),
        *_hsld("reds", "Reds"),
        *_hsld("greens", "Greens"),
        *_hsld("blues", "Blues"),
        *_hsld("cyans", "Cyans"),
        *_hsld("magentas", "Magentas"),
        *_hsld("yellows", "Yellows"),
        F("hueRangeWidth", "Hue Range Width (%)", 55, 15, 100),
        F("maskFeather", "Mask Feather (%)", 55, 0, 100),
        C("customColor1", "Custom Colour 1", "#C2402E"),
        C("customColor2", "Custom Colour 2", "#2E7AC2"),
        C("customColor3", "Custom Colour 3", "#3FA34D"),
        F("customRange1", "Custom Range 1 (%)", 40, 5, 100),
        F("customRange2", "Custom Range 2 (%)", 40, 5, 100),
        F("customRange3", "Custom Range 3 (%)", 40, 5, 100),
        *_hsld("custom1", "Custom 1"),
        *_hsld("custom2", "Custom 2"),
        *_hsld("custom3", "Custom 3"),
        F("rangeHue", "Range Hue (deg)", 0, -90, 90),
        F("rangeSat", "Range Saturation (%)", 0, -100, 150),
        F("rangeLight", "Range Lightness (%)", 0, -100, 100),
        F("rangeDensity", "Range Density (%)", 0, -100, 100),
        F("satLow", "Saturation Range Low (%)", 15, 0, 90),
        F("satHigh", "Saturation Range High (%)", 65, 10, 100),
        F("lightLow", "Lightness Range Low (%)", 20, 0, 90),
        F("lightHigh", "Lightness Range High (%)", 75, 10, 100),
        C("advColor", "Advanced Colour", "#C27A2E"),
        F("advHueRange", "Advanced Hue Range (%)", 45, 5, 100),
        F("advSatLow", "Advanced Sat Low (%)", 10, 0, 90),
        F("advSatHigh", "Advanced Sat High (%)", 95, 10, 100),
        F("advLumLow", "Advanced Lum Low (%)", 8, 0, 90),
        F("advLumHigh", "Advanced Lum High (%)", 92, 10, 100),
        B("advInvert", "Advanced Invert Mask", False),
        F("maskRadius", "Mask Smooth Radius (px)", 10, 1, 60),
        E("viewMode", "View", ["Result", "Mask", "Hue Map"], 0),
    ],
    preset_list=presets(
        ("Default", {}),
        ("Teal Orange", {"bluesSat": 55, "bluesHue": -10,
                         "cyansSat": 45, "redsSat": 40,
                         "yellowsHue": -12, "contrast": 14}),
        ("Golden Hour", {"yellowsSat": 55, "redsLight": 12,
                         "redsSat": 45, "temperature": 22,
                         "brightness": 4}),
        ("Forest Greens", {"greensSat": 65, "greensHue": 8,
                           "yellowsHue": -14, "bluesSat": -25,
                           "contrast": 10}),
        ("Ocean Blues", {"bluesSat": 70, "bluesHue": 6,
                         "cyansSat": 55, "redsSat": -30,
                         "temperature": -14}),
        ("Skin Friendly", {"redsSat": 18, "yellowsSat": 12,
                           "redsLight": 8, "maskFeather": 75,
                           "saturation": 104}),
        ("Muted Film", {"redsSat": -32, "greensSat": -36,
                        "bluesSat": -28, "yellowsDensity": 18,
                        "contrast": -6, "saturation": 92}),
        ("Vivid Pop", {"redsSat": 55, "greensSat": 55, "bluesSat": 60,
                       "magentasSat": 55, "yellowsSat": 50,
                       "saturation": 108, "contrast": 12}),
        ("Pastel", {"redsSat": -38, "bluesSat": -34, "magentasSat": -30,
                    "redsLight": 22, "bluesLight": 20,
                    "brightness": 8, "contrast": -14}),
        ("Autumn", {"redsSat": 55, "yellowsHue": -20, "greensHue": -30,
                    "greensSat": 25, "temperature": 16}),
        ("Neon Night", {"magentasSat": 85, "bluesSat": 80,
                        "cyansSat": 75, "contrast": 22,
                        "brightness": -4}),
        ("Custom Brand Colour", {"colorMode": 1, "custom1Sat": 55,
                                 "custom1Density": 20, "rangeSat": 60,
                                 "rangeDensity": 25,
                                 "customRange1": 30}),
        ("Lift Shadows Colour", {"colorMode": 3, "lightLow": 0,
                                 "lightHigh": 45, "rangeLight": 45,
                                 "rangeSat": 30}),
        ("Mask Debug", {"viewMode": 1, "colorMode": 4,
                        "advHueRange": 55}),
    ),
    p1=(r"""
vec4 aurea_main(vec2 uv) {
    return fx_blur_src(uv, maskRadius, vm_taps());
}
""", 0.5, ()),
    p2=large_pass("maskRadius"),
    final_body=r"""
float cx_hue_weight(float hue, float centre, float widthPct,
                    float featherPct, float sat) {
    float d = abs(fract(hue - centre + 0.5) - 0.5);
    float width = widthPct * 0.0011;
    float feather = 0.015 + featherPct * 0.0011;
    float w = 1.0 - smoothstep(width, width + feather, d);
    return w * smoothstep(0.03, 0.2, sat);
}
float cx_band(float v, float loPct, float hiPct, float featherPct) {
    float feather = 0.03 + featherPct * 0.002;
    return smoothstep(loPct * 0.01 - feather, loPct * 0.01 + feather, v) *
           (1.0 - smoothstep(hiPct * 0.01 - feather,
                             hiPct * 0.01 + feather, v));
}
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    vec4 guide = fx_straight(textureLod(fxa, uv, 0.0));
    vec4 large = fx_straight(textureLod(fxb, uv, 0.0));
    vec4 glowTex = textureLod(fxc, uv, 0.0);
    // masks from the blurred guide (spatial feather), applied to orig
    vec3 guideHsl = vm_rgb2hsl(fx_srgb(max(
        mix(orig.rgb, guide.rgb, 0.35 + maskFeather * 0.006),
        vec3(0.0))));
    float hue = guideHsl.x;
    float sat = guideHsl.y;
    float light = guideHsl.z;
    vec3 rgb = orig.rgb;
    float maskShow = 0.0;
    int mode = int(floor(colorMode + 0.5));
    if (mode == 0) {
        float w;
        w = cx_hue_weight(hue, 0.0, hueRangeWidth, maskFeather, sat);
        rgb = vm_hsld(rgb, redsHue, redsSat, redsLight, redsDensity, w);
        maskShow = max(maskShow, w);
        w = cx_hue_weight(hue, 0.333, hueRangeWidth, maskFeather, sat);
        rgb = vm_hsld(rgb, greensHue, greensSat, greensLight,
                      greensDensity, w);
        maskShow = max(maskShow, w);
        w = cx_hue_weight(hue, 0.667, hueRangeWidth, maskFeather, sat);
        rgb = vm_hsld(rgb, bluesHue, bluesSat, bluesLight,
                      bluesDensity, w);
        maskShow = max(maskShow, w);
        w = cx_hue_weight(hue, 0.5, hueRangeWidth, maskFeather, sat);
        rgb = vm_hsld(rgb, cyansHue, cyansSat, cyansLight,
                      cyansDensity, w);
        maskShow = max(maskShow, w);
        w = cx_hue_weight(hue, 0.833, hueRangeWidth, maskFeather, sat);
        rgb = vm_hsld(rgb, magentasHue, magentasSat, magentasLight,
                      magentasDensity, w);
        maskShow = max(maskShow, w);
        w = cx_hue_weight(hue, 0.167, hueRangeWidth, maskFeather, sat);
        rgb = vm_hsld(rgb, yellowsHue, yellowsSat, yellowsLight,
                      yellowsDensity, w);
        maskShow = max(maskShow, w);
    } else if (mode == 1) {
        float w = 0.0;
        vec3 c1 = vm_rgb2hsl(fx_srgb(customColor1.rgb));
        vec3 c2 = vm_rgb2hsl(fx_srgb(customColor2.rgb));
        vec3 c3 = vm_rgb2hsl(fx_srgb(customColor3.rgb));
        float w1 = cx_hue_weight(hue, c1.x, customRange1,
                                 maskFeather, sat);
        float w2 = cx_hue_weight(hue, c2.x, customRange2,
                                 maskFeather, sat);
        float w3 = cx_hue_weight(hue, c3.x, customRange3,
                                 maskFeather, sat);
        rgb = vm_hsld(rgb, custom1Hue, custom1Sat, custom1Light,
                      custom1Density, w1);
        rgb = vm_hsld(rgb, custom2Hue, custom2Sat, custom2Light,
                      custom2Density, w2);
        rgb = vm_hsld(rgb, custom3Hue, custom3Sat, custom3Light,
                      custom3Density, w3);
        w = max(w1, max(w2, w3));
        rgb = vm_hsld(rgb, rangeHue, rangeSat, rangeLight,
                      rangeDensity, w);
        maskShow = w;
    } else if (mode == 2) {
        float w = cx_band(sat, satLow, satHigh, maskFeather);
        rgb = vm_hsld(rgb, rangeHue, rangeSat, rangeLight,
                      rangeDensity, w);
        maskShow = w;
    } else if (mode == 3) {
        float w = cx_band(light, lightLow, lightHigh, maskFeather);
        rgb = vm_hsld(rgb, rangeHue, rangeSat, rangeLight,
                      rangeDensity, w);
        maskShow = w;
    } else {
        vec3 ac = vm_rgb2hsl(fx_srgb(advColor.rgb));
        float w = cx_hue_weight(hue, ac.x, advHueRange,
                                maskFeather, sat) *
                  cx_band(sat, advSatLow, advSatHigh, maskFeather) *
                  cx_band(light, advLumLow, advLumHigh, maskFeather);
        if (advInvert > 0.5) w = 1.0 - w;
        rgb = vm_hsld(rgb, rangeHue, rangeSat, rangeLight,
                      rangeDensity, w);
        maskShow = w;
    }
    // gentle chroma cleanup from the large-scale guide
    float lumC = fx_luma(rgb);
    vec3 largeChroma = large.rgb - vec3(fx_luma(large.rgb));
    rgb = vec3(lumC) + mix(rgb - vec3(lumC), largeChroma,
                           maskFeather * 0.0012);
    int view = int(floor(viewMode + 0.5));
    if (view == 1) rgb = mix(orig.rgb * 0.3, vec3(1.0, 0.45, 0.3),
                             maskShow);
    else if (view == 2)
        rgb = fx_lin(vm_hsl2rgb(vec3(hue, 0.85, 0.3 + sat * 0.4)));
    rgb = vm_grade(rgb);
    rgb = vm_post(rgb, uv, glowTex);
    return vm_finish(orig, rgb, orig.a);
}
""",
    margin=96, groups=(),
)


# ==========================================================================
# 7. DeepClear — Deblur Mode/strength, Denoise, Contrast, Histogram,
#    Blend (original order). Guided denoise + regularized detail bands.
# ==========================================================================
plugin(
    slug="deepclear", name="DeepClear", category="Vimager Enhance",
    summary=("Make footage clear: deblurring (defocus, defocus sharp "
             "or motion), noise reduction that keeps detail, and "
             "contrast with histogram enhancement."),
    core_params=[
        E("deblurMode", "Deblur Mode",
          ["Defocus Deblur", "Defocus Deblur Sharp", "Motion Deblur"], 0),
        F("deblurAmount", "Deblur (%)", 55, 0, 150),
        F("denoiseAmount", "Denoise (%)", 50, 0, 100),
        F("contrastAmount", "Contrast (%)", 35, -50, 120),
        F("histogramAmount", "Histogram (%)", 35, 0, 100),
        F("blendAmount", "Blend (%)", 100, 0, 100),
        A("motionAngle", "Motion Angle", 90),
        F("motionLength", "Motion Length (px)", 12, 2, 64),
        F("defocusRadius", "Defocus Radius (px)", 6, 1, 32),
        F("rangeSigma", "Range Sigma (%)", 22, 4, 80),
        F("lumaDenoise", "Luma Denoise (%)", 65, 0, 100),
        F("chromaDenoise", "Chroma Denoise (%)", 75, 0, 100),
        F("chromaRadius", "Chroma Smooth Radius (px)", 20, 4, 80),
        F("temporalDenoise", "Temporal Denoise (%)", 45, 0, 100),
        F("motionThreshold", "Motion Threshold (%)", 12, 0, 60),
        F("detailAmount", "Detail Amount (%)", 50, 0, 150),
        F("detailThreshold", "Detail Threshold (%)", 8, 0, 50),
        F("edgePreserve", "Edge Preserve (%)", 75, 0, 100),
        F("texturePreserve", "Texture Preserve (%)", 55, 0, 100),
        F("flatSmooth", "Flat Area Smooth (%)", 50, 0, 100),
        F("shadowDenoise", "Shadow Denoise (%)", 75, 0, 100),
        F("highlightDenoise", "Highlight Denoise (%)", 35, 0, 100),
        F("sharpenAmount", "Sharpen Amount (%)", 35, 0, 150),
        F("clarityAmount", "Clarity (%)", 30, 0, 120),
        F("deblockAmount", "Deblock Amount (%)", 30, 0, 100),
        F("debandAmount", "Deband Amount (%)", 35, 0, 100),
        F("ringingSuppress", "Ringing Suppress (%)", 50, 0, 100),
        F("blackPoint", "Black Point (%)", 3, 0, 30),
        F("whitePoint", "White Point (%)", 98, 70, 100),
        F("skinProtect", "Skin Protect (%)", 50, 0, 100),
        F("deblurThreshold", "Deblur Threshold (%)", 10, 0, 60),
        F("grainKeep", "Keep Original Grain (%)", 18, 0, 80),
        F("chromaSharpen", "Chroma Sharpen (%)", 30, 0, 120),
        F("lumaSharpen", "Luma Sharpen (%)", 40, 0, 120),
        F("textureScale", "Texture Scale (px)", 3.0, 0.5, 14),
        F("noiseThreshold", "Noise Threshold (%)", 16, 0, 70),
        F("flickerReduce", "Flicker Reduce (%)", 35, 0, 100),
        F("splitPosition", "Split Position (%)", 50, 0, 100),
        E("viewMode", "View", ["Result", "Noise Map", "Detail Map",
                               "Split Compare"], 0),
    ],
    preset_list=presets(
        ("Default", {}),
        ("Defocus Fix", {"deblurMode": 0, "deblurAmount": 85,
                         "detailAmount": 70, "denoiseAmount": 40}),
        ("Defocus Sharp", {"deblurMode": 1, "deblurAmount": 80,
                           "sharpenAmount": 65, "texturePreserve": 75,
                           "contrast": 12}),
        ("Motion Deblur", {"deblurMode": 2, "deblurAmount": 85,
                           "motionLength": 18, "ringingSuppress": 70}),
        ("High ISO Rescue", {"denoiseAmount": 90, "shadowDenoise": 95,
                             "chromaDenoise": 95, "temporalDenoise": 65,
                             "deblurAmount": 40, "detailAmount": 60}),
        ("Low Light Clear", {"denoiseAmount": 80, "contrastAmount": 55,
                             "histogramAmount": 55,
                             "shadowDenoise": 90, "grainAmount": 10}),
        ("Portrait Clear", {"deblurAmount": 45, "denoiseAmount": 55,
                            "skinProtect": 85, "detailAmount": 40,
                            "saturation": 105}),
        ("Landscape Clear", {"deblurMode": 1, "deblurAmount": 70,
                             "clarityAmount": 60, "histogramAmount": 50,
                             "saturation": 112}),
        ("Streaming Cleanup", {"deblockAmount": 75, "debandAmount": 70,
                               "denoiseAmount": 65,
                               "temporalDenoise": 70}),
        ("Animation Clean", {"flatSmooth": 85, "debandAmount": 80,
                             "edgePreserve": 95, "denoiseAmount": 70,
                             "sharpenAmount": 50}),
        ("Documentary Grain", {"denoiseAmount": 35,
                               "texturePreserve": 85, "grainAmount": 18,
                               "clarityAmount": 50}),
        ("Gentle Polish", {"deblurAmount": 35, "denoiseAmount": 35,
                           "contrastAmount": 22, "detailAmount": 40}),
        ("Maximum Clear", {"deblurMode": 1, "deblurAmount": 120,
                           "denoiseAmount": 75, "contrastAmount": 65,
                           "histogramAmount": 65, "detailAmount": 85}),
        ("Noise Debug", {"viewMode": 1, "denoiseAmount": 90}),
    ),
    p1=bilateral_pass("defocusRadius", "rangeSigma"),
    p2=large_pass("chromaRadius"),
    final_body=r"""
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    vec4 base = fx_straight(textureLod(fxa, uv, 0.0));
    vec4 large = fx_straight(textureLod(fxb, uv, 0.0));
    vec4 glowTex = textureLod(fxc, uv, 0.0);
    vec4 hist = fx_straight(textureLod(aurea_history, uv, 0.0));
    float lum = fx_luma(orig.rgb);
    float edge = vm_edge(uv, 2.0);
    int mode = int(floor(deblurMode + 0.5));
    // --- guided denoise base -------------------------------------------------
    vec3 midBand = orig.rgb - base.rgb;
    float localVar = dot(midBand, midBand);
    float guidedA = localVar / (localVar + 0.0012);
    vec3 guided = base.rgb + guidedA * midBand;
    float shadowW = pow(clamp(1.0 - lum, 0.0, 1.0), 1.6);
    float hiW = smoothstep(0.55, 1.0, lum);
    float zone = mix(1.0, shadowDenoise / 65.0, shadowW) *
                 mix(1.0, highlightDenoise / 65.0, hiW);
    float skinMask = vm_skin(orig.rgb, 55.0);
    float denoiseW = clamp(denoiseAmount * 0.01 * zone *
                           (1.0 - edge * edgePreserve * 0.007) *
                           (1.0 - skinMask * skinProtect * 0.003),
                           0.0, 0.95);
    vec3 rgb = mix(orig.rgb, guided, denoiseW);
    // luma / chroma split
    float lumD = fx_luma(rgb);
    vec3 chroma = rgb - vec3(lumD);
    vec3 blurChroma = large.rgb - vec3(fx_luma(large.rgb));
    chroma = mix(chroma, blurChroma, chromaDenoise * 0.008);
    rgb = vec3(mix(lum, lumD, lumaDenoise * 0.01)) + chroma;
    // temporal denoise on static areas
    float frameDiff = length(orig.rgb - hist.rgb);
    float staticMask = 1.0 - smoothstep(motionThreshold * 0.004,
                                        motionThreshold * 0.004 + 0.13,
                                        frameDiff);
    rgb = mix(rgb, hist.rgb,
              clamp((temporalDenoise * 0.007 + flickerReduce * 0.002) *
              staticMask, 0.0, 0.85));
    // flat smoothing / deblock / deband (secondary cleanup)
    vec2 px = fx_px(uv);
    float flatMask = (1.0 - edge) *
                     (1.0 - clamp(length(midBand) * 4.0, 0.0, 1.0));
    rgb = mix(rgb, large.rgb, flatSmooth * 0.005 * flatMask);
    vec2 blockF = fract(px / 8.0);
    vec2 blockDist = min(blockF, 1.0 - blockF) * 8.0;
    float boundary = 1.0 - smoothstep(0.0, 2.0,
                                      min(blockDist.x, blockDist.y));
    rgb = mix(rgb, base.rgb, boundary * deblockAmount * 0.006 *
              (1.0 - edge * 0.7));
    float lowGrad = 1.0 - smoothstep(0.008, 0.08, length(midBand));
    rgb = mix(rgb, large.rgb, debandAmount * 0.005 * lowGrad *
              (1.0 - edge));
    rgb += vec3((vm_ign(px + float(seed)) - 0.5) *
                debandAmount * 0.0016 * lowGrad);
    // --- deblur: regularized multi-band amplification -------------------------
    float thr = (detailThreshold + deblurThreshold * 0.6) * 0.0016;
    float noiseEst = 0.0006 + denoiseAmount * 0.000012;
    float bandGain = localVar / (localVar + noiseEst);
    float deblurGain = deblurAmount * 0.01 * bandGain;
    if (mode == 0) {
        rgb += vm_core(midBand, thr) * deblurGain * 0.85;
        rgb += vm_core(base.rgb - large.rgb, thr * 2.0) *
               deblurGain * 0.45;
    } else if (mode == 1) {
        rgb += vm_core(midBand, thr * 0.7) * deblurGain * 1.25;
        rgb += vm_core(base.rgb - large.rgb, thr * 1.6) *
               deblurGain * 0.6;
    } else {
        // directional deconvolution approx along the motion angle
        vec2 dir = fx_dir(motionAngle);
        vec3 ahead = fx_straight(fx_src(
            uv + fx_uv(dir * motionLength * 0.5))).rgb;
        vec3 behind = fx_straight(fx_src(
            uv - fx_uv(dir * motionLength * 0.5))).rgb;
        vec3 dirHigh = orig.rgb - (ahead + behind) * 0.5;
        rgb += vm_core(dirHigh, thr) * deblurGain * 1.1;
        rgb += vm_core(midBand, thr) * deblurGain * 0.35;
    }
    vec2 mo = fx_uv(vec2(1.6, 1.6));
    vec3 microAvg = (fx_straight(fx_src(uv + mo)).rgb +
                     fx_straight(fx_src(uv - mo)).rgb +
                     fx_straight(fx_src(uv + vec2(mo.x, -mo.y))).rgb +
                     fx_straight(fx_src(uv + vec2(-mo.x, mo.y))).rgb) *
                    0.25;
    vec3 micro = orig.rgb - microAvg;
    rgb += vm_core(midBand, thr) * detailAmount * 0.008 *
           mix(1.0, clamp(length(micro) * 5.0, 0.0, 1.0),
               texturePreserve * 0.01);
    rgb += vm_core(micro, thr * 0.6) * sharpenAmount * 0.009 *
           (0.4 + edge * 0.6);
    float microLum = fx_luma(micro);
    rgb += vec3(microLum) * lumaSharpen * 0.006;
    rgb += (micro - vec3(microLum)) * chromaSharpen * 0.006;
    vec2 to = fx_uv(vec2(textureScale, textureScale));
    vec3 texAvg = (fx_straight(fx_src(uv + to)).rgb +
                   fx_straight(fx_src(uv - to)).rgb) * 0.5;
    rgb += vm_core(orig.rgb - texAvg, thr) * texturePreserve * 0.004;
    rgb += micro * grainKeep * 0.005 *
           smoothstep(noiseThreshold * 0.003,
                      noiseThreshold * 0.003 + 0.05, length(micro));
    rgb += vm_core(base.rgb - large.rgb, thr * 2.0) *
           clarityAmount * 0.008 *
           clamp(1.0 - abs(clamp(lum, 0.0, 1.0) - 0.5) * 1.5, 0.0, 1.0);
    float ring = clamp(length(rgb - orig.rgb) * 2.0, 0.0, 1.0);
    rgb = mix(rgb, orig.rgb, ringingSuppress * 0.004 * ring * edge);
    // --- contrast + histogram --------------------------------------------------
    float histEq = smoothstep(0.02, 0.98, clamp(fx_luma(rgb), 0.0, 1.0));
    rgb *= clamp(mix(1.0, histEq / max(fx_luma(rgb), 0.001),
                     histogramAmount * 0.005), 0.4, 2.6);
    float pivot = 0.42;
    rgb = (rgb - pivot) * (1.0 + contrastAmount * 0.007 *
                           (1.0 - skinMask * skinProtect * 0.004)) +
          pivot;
    float lo = blackPoint * 0.01;
    float hi = max(whitePoint * 0.01, lo + 0.05);
    rgb = clamp((rgb - lo) / (hi - lo), 0.0, 4.0) * mix(1.0, hi, 0.35);
    rgb = mix(orig.rgb, rgb, blendAmount * 0.01);
    int view = int(floor(viewMode + 0.5));
    if (view == 1) rgb = vec3(clamp(length(orig.rgb - guided) * 3.2,
                                    0.0, 1.0));
    else if (view == 2) rgb = vec3(0.5) + midBand * 2.4;
    else if (view == 3) {
        float lx = aurea_layer_uv(uv).x;
        rgb = lx < splitPosition * 0.01 ? orig.rgb : rgb;
    }
    rgb = vm_grade(rgb);
    rgb = vm_post(rgb, uv, glowTex);
    return vm_finish(orig, rgb, orig.a);
}
""",
    margin=140, groups=("grain",), uses=["history"],
)


# ==========================================================================
# 8. FacePro — Mask mode, Blemish Removal, Smoothing, Details, Whitening,
#    Shine Removal, skin colour correction (original order/workflow).
#    Frequency separation: low tone / mid blemish / high pore texture.
# ==========================================================================
plugin(
    slug="facepro", name="FacePro", category="Vimager Portrait",
    summary=("Portrait retouching through a skin mask: blemish removal, "
             "natural skin smoothing with detail kept, whitening, shine "
             "removal and skin colour correction."),
    core_params=[
        E("maskMode", "Mask Mode", ["AI Mask (Approx)", "Skin Color",
                                    "External Mask", "None"], 0),
        Layer("externalMask", "External Mask Layer"),
        F("blemishRemoval", "Blemish Removal (%)", 50, 0, 100),
        F("smoothing", "Skin Smoothing (%)", 50, 0, 100),
        F("detailsAmount", "Details (%)", 55, 0, 150),
        F("whitening", "Whitening (%)", 25, 0, 100),
        F("shineRemoval", "Shine Removal (%)", 40, 0, 100),
        F("skinHue", "Skin Hue (deg)", 0, -45, 45),
        F("skinSaturation", "Skin Saturation (%)", 0, -80, 100),
        F("skinLightness", "Skin Lightness (%)", 0, -60, 60),
        F("skinDensity", "Skin Density (%)", 0, -80, 80),
        F("skinContrast", "Skin Contrast (%)", 0, -60, 100),
        F("skinSensitivity", "Skin Sensitivity (%)", 55, 0, 100),
        F("maskFeather", "Mask Feather (%)", 55, 0, 100),
        F("maskThreshold", "Mask Threshold (%)", 35, 0, 90),
        F("skinRadius", "Smoothing Radius (px)", 14, 3, 64),
        F("toneRadius", "Tone Radius (px)", 42, 8, 140),
        F("toneEven", "Skin Tone Even (%)", 40, 0, 100),
        F("rednessReduce", "Redness Reduce (%)", 30, 0, 100),
        F("poreDetail", "Pore Detail (%)", 45, 0, 150),
        F("freckleKeep", "Freckle Keep (%)", 55, 0, 100),
        F("wrinkleSoften", "Wrinkle Soften (%)", 30, 0, 100),
        F("shineThreshold", "Shine Threshold (%)", 55, 20, 95),
        F("whiteningWarmth", "Whitening Warmth (%)", 20, -100, 100),
        F("teethWhiten", "Teeth Whiten (%)", 30, 0, 100),
        F("eyeDetail", "Eye Detail (%)", 35, 0, 150),
        F("lipAmount", "Lip Colour Amount (%)", 0, 0, 100),
        C("lipColor", "Lip Colour", "#C24A5E"),
        F("blemishThreshold", "Blemish Threshold (%)", 30, 0, 90),
        F("detailRadius", "Detail Radius (px)", 1.6, 0.5, 8),
        F("maskExpand", "Mask Expand (%)", 20, -50, 80),
        F("whiteningSaturation", "Whitening Saturation (%)", 0, -60, 60),
        F("shineSoftness", "Shine Softness (%)", 50, 0, 100),
        F("splitPosition", "Split Position (%)", 50, 0, 100),
        E("viewMode", "View", ["Result", "Skin Mask", "Detail Map",
                               "Split Compare"], 0),
    ],
    preset_list=presets(
        ("Default", {}),
        ("Natural Beauty", {"blemishRemoval": 45, "smoothing": 42,
                            "detailsAmount": 70, "whitening": 20,
                            "saturation": 104}),
        ("Studio Portrait", {"blemishRemoval": 65, "smoothing": 62,
                             "shineRemoval": 65, "whitening": 35,
                             "contrast": 12, "vignetteAmount": 30}),
        ("Glamour", {"blemishRemoval": 85, "smoothing": 82,
                     "detailsAmount": 30, "whitening": 55,
                     "lipAmount": 55, "glowAmount": 40,
                     "saturation": 114}),
        ("Fresh Daylight", {"whitening": 40, "whiteningWarmth": 35,
                            "smoothing": 45, "brightness": 5,
                            "temperature": 8}),
        ("Warm Sunset", {"whiteningWarmth": 65, "skinSaturation": 18,
                         "temperature": 22, "glowAmount": 35}),
        ("Cool Editorial", {"whiteningWarmth": -40, "skinSaturation": -18,
                            "contrast": 20, "saturation": 88,
                            "temperature": -14}),
        ("Freckle Keep", {"freckleKeep": 95, "smoothing": 35,
                          "blemishRemoval": 25, "poreDetail": 75,
                          "detailsAmount": 80}),
        ("Mature Skin", {"blemishRemoval": 70, "smoothing": 58,
                         "wrinkleSoften": 70, "toneEven": 65,
                         "shineRemoval": 70, "poreDetail": 25}),
        ("Redness Calm", {"rednessReduce": 85, "toneEven": 70,
                          "skinSaturation": -15, "smoothing": 50}),
        ("Teeth Smile", {"teethWhiten": 85, "lipAmount": 45,
                         "whitening": 35, "eyeDetail": 60}),
        ("Soft Dream", {"smoothing": 72, "glowAmount": 65,
                        "brightness": 8, "contrast": -10,
                        "detailsAmount": 35}),
        ("External Mask", {"maskMode": 2, "blemishRemoval": 65,
                           "smoothing": 60, "maskFeather": 70}),
        ("Mask Debug", {"viewMode": 1, "skinSensitivity": 70}),
    ),
    p1=bilateral_pass("skinRadius", "24.0"),
    p2=large_pass("toneRadius"),
    final_body=r"""
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_straight(fx_src(uv));
    vec4 mid = fx_straight(textureLod(fxa, uv, 0.0));
    vec4 low = fx_straight(textureLod(fxb, uv, 0.0));
    vec4 glowTex = textureLod(fxc, uv, 0.0);
    float lum = fx_luma(orig.rgb);
    float edge = vm_edge(uv, 2.0);
    // --- mask ------------------------------------------------------------------
    int mm = int(floor(maskMode + 0.5));
    float mask = 1.0;
    if (mm <= 1) {
        float maskOrig = vm_skin(orig.rgb, skinSensitivity);
        float maskBlur = vm_skin(mid.rgb, skinSensitivity);
        mask = mix(maskOrig, maskBlur, maskFeather * 0.01);
        mask = smoothstep(maskThreshold * 0.01 - maskExpand * 0.003,
                          maskThreshold * 0.01 + 0.35 -
                          maskExpand * 0.003, mask);
        // AI Mask approx: extra edge-aware refinement (no learned model)
        if (mm == 0) mask *= 1.0 - edge * 0.45;
    } else if (mm == 2 && externalMask_connected) {
        vec4 em = textureLod(externalMask, uv, 0.0);
        mask = clamp(fx_luma(fx_straight(em).rgb) * em.a +
                     em.a * 0.0, 0.0, 1.0);
        mask = smoothstep(maskThreshold * 0.01,
                          maskThreshold * 0.01 + 0.35, mask);
    }
    // --- frequency separation ----------------------------------------------------
    vec3 highBand = orig.rgb - mid.rgb;
    vec3 midBand = mid.rgb - low.rgb;
    float midMag = length(midBand);
    // blemish: mid-band deviation that is not a structural edge
    float blemishW = smoothstep(0.006 + blemishThreshold * 0.0006,
                                0.05 + blemishThreshold * 0.0012,
                                midMag) * (1.0 - edge);
    float midKeep = 1.0 - clamp(smoothing * 0.007 +
                                blemishRemoval * 0.009 * blemishW +
                                wrinkleSoften * 0.004 *
                                smoothstep(0.05, 0.16, midMag),
                                0.0, 0.96);
    vec3 skin = low.rgb + midBand * midKeep;
    float highKeep = detailsAmount * 0.01 *
                     (0.55 + freckleKeep * 0.006 *
                      clamp(length(highBand) * 5.0, 0.0, 1.0));
    skin += highBand * highKeep;
    vec2 mo = fx_uv(vec2(detailRadius, detailRadius));
    vec3 microAvg = (fx_straight(fx_src(uv + mo)).rgb +
                     fx_straight(fx_src(uv - mo)).rgb +
                     fx_straight(fx_src(uv + vec2(mo.x, -mo.y))).rgb +
                     fx_straight(fx_src(uv + vec2(-mo.x, mo.y))).rgb) *
                    0.25;
    skin += vm_core(orig.rgb - microAvg, 0.005) * poreDetail * 0.007;
    // tone evening + redness on the low band
    vec3 evenTone = low.rgb * (0.55 + lum * 0.75);
    skin = mix(skin, evenTone + midBand * midKeep + highBand * highKeep,
               toneEven * 0.006);
    float redness = clamp((skin.r - skin.g) * 2.2, 0.0, 1.0);
    skin.g += redness * rednessReduce * 0.0018;
    skin.r -= redness * rednessReduce * 0.0012;
    // whitening + shine removal
    float shineW = smoothstep(shineThreshold * 0.01,
                              shineThreshold * 0.01 + 0.35, lum);
    skin = mix(skin, skin / (skin + vec3(0.55)) * 1.38,
               shineRemoval * 0.01 * shineW *
               (0.5 + shineSoftness * 0.01));
    skin *= 1.0 + whitening * 0.0035;
    skin *= vec3(1.0 + whiteningWarmth * 0.0012, 1.0,
                 1.0 - whiteningWarmth * 0.0012);
    float skinLum = fx_luma(skin);
    skin = mix(skin, vec3(skinLum) + (skin - vec3(skinLum)) *
               (0.82 + whiteningSaturation * 0.006),
               whitening * 0.004);
    // skin colour correction (HSL + density + contrast)
    skin = vm_hsld(skin, skinHue, skinSaturation, skinLightness,
                   skinDensity, 1.0);
    float sp = 0.4;
    skin = (skin - sp) * (1.0 + skinContrast * 0.008) + sp;
    vec3 rgb = mix(orig.rgb, skin, mask);
    // --- teeth / eyes / lips (bright + saturated regions, outside mask) ----------
    vec3 hsv = fx_rgb2hsv(fx_srgb(max(orig.rgb, vec3(0.0))));
    float teethMask = smoothstep(0.5, 0.85, hsv.z) *
                      smoothstep(0.2, 0.05, abs(hsv.x - 0.13)) *
                      smoothstep(0.04, 0.22, hsv.y) *
                      (1.0 - smoothstep(0.42, 0.65, hsv.y)) *
                      (1.0 - mask);
    vec3 teethCol = mix(rgb, vec3(fx_luma(rgb)) * 1.12 + vec3(0.03),
                        0.75);
    rgb = mix(rgb, teethCol, teethWhiten * 0.009 * teethMask);
    float brightMask = smoothstep(0.55, 0.9, hsv.z) *
                       (1.0 - smoothstep(0.12, 0.4, hsv.y)) *
                       (1.0 - mask);
    rgb += vm_core(orig.rgb - microAvg, 0.006) * eyeDetail * 0.01 *
           brightMask;
    float lipMask = smoothstep(0.09, 0.02,
                               min(abs(hsv.x - 0.98), abs(hsv.x - 0.02))) *
                    smoothstep(0.28, 0.55, hsv.y) *
                    smoothstep(0.15, 0.4, hsv.z);
    rgb = mix(rgb, lipColor.rgb * (0.35 + lum * 1.15),
              lipAmount * 0.009 * lipMask);
    int view = int(floor(viewMode + 0.5));
    if (view == 1) rgb = mix(orig.rgb * 0.35, vec3(1.0, 0.5, 0.35), mask);
    else if (view == 2) rgb = vec3(0.5) + highBand * 2.4;
    else if (view == 3) {
        float lx = aurea_layer_uv(uv).x;
        rgb = lx < splitPosition * 0.01 ? orig.rgb : rgb;
    }
    rgb = vm_grade(rgb);
    rgb = vm_post(rgb, uv, glowTex);
    return vm_finish(orig, rgb, orig.a);
}
""",
    margin=160, groups=("glow", "vignette"),
)


# ---- emitter -------------------------------------------------------------
def check_plugin(p):
    by_id = {q["id"]: q for q in p["params"]}
    assert len(by_id) == len(p["params"]), (p["slug"], "duplicate param id")
    assert 90 <= len(p["params"]) <= 160, (p["slug"], len(p["params"]))
    assert len(p["presets"]) == 14, (p["slug"], len(p["presets"]))
    assert len(p["category"]) <= 32, p["category"]
    bodies = HELPERS + make_post(p["groups"]) + "\n".join(
        body for body, _s, _i in p["passes"])
    for q in p["params"]:
        if "visible_if" in q:
            assert q["visible_if"]["param"] in by_id, (p["slug"], q["id"])
            assert q["visible_if"]["equals"] is True
        assert len(q["label"]) <= 48, (p["slug"], q["label"])
        assert len(q["id"]) <= 32, (p["slug"], q["id"])
        assert re.search(rf"\b{re.escape(q['id'])}\b", bodies), \
            (p["slug"], "unused param", q["id"])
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



# Documented original controls (research/vimager_other_a.md); everything
# else is an extension. AE matchNames for Vimager effects are not
# publicly documented (searched 2026-12-19), so they stay null rather
# than guessed; a sample AEP is needed to verify.
ORIGINAL_IDS = {
    "speedx": {"retimeMode", "speedRatio", "frameNumber", "interpMode",
               "motionBlur"},
    "scaleup": {"scaleMode", "scaleFactor"},
    "stylex": {"styleMode", "styleRef", "styleScale", "chromaBlend",
               "lumaBlend"},
    "contrastup": {"contrastAmount", "shadowsAmount", "midtonesAmount",
                   "highlightsAmount", "histogramAmount"},
    "clearplus": {"dehazeAmount", "dehazeMode", "shadowsAmount",
                  "highlightsAmount", "histogramAmount",
                  "whiteBalanceTemp", "whiteBalanceTint",
                  "detailsAmount"},
    "colorx": ({"colorMode", "customColor1", "customColor2",
                "customColor3", "customRange1", "customRange2",
                "customRange3", "rangeHue", "rangeSat", "rangeLight",
                "rangeDensity", "satLow", "satHigh", "lightLow",
                "lightHigh", "advColor", "advHueRange", "advSatLow",
                "advSatHigh", "advLumLow", "advLumHigh", "advInvert"} |
               {f"{c}{s}" for c in ("reds", "greens", "blues", "cyans",
                                     "magentas", "yellows", "custom1",
                                     "custom2", "custom3")
                for s in ("Hue", "Sat", "Light", "Density")}),
    "deepclear": {"deblurMode", "deblurAmount", "denoiseAmount",
                  "contrastAmount", "histogramAmount", "blendAmount"},
    "facepro": {"maskMode", "externalMask", "blemishRemoval",
                "smoothing", "detailsAmount", "whitening",
                "shineRemoval", "skinHue", "skinSaturation",
                "skinLightness", "skinDensity", "skinContrast"},
}


def write_aep():
    entries = []
    for p in PLUGINS:
        originals = ORIGINAL_IDS[p["slug"]]
        params = []
        for q in p["params"]:
            is_orig = q["id"] in originals
            unit = None
            m = re.search(r"\(([^)]*)\)\s*$", q["label"])
            if m:
                unit = m.group(1)
            params.append({
                "id": q["id"],
                "aeMatchName": None,
                "aeLabel": (re.sub(r"\s*\([^)]*\)\s*$", "", q["label"])
                            if is_orig else None),
                "unit": unit if is_orig else None,
                "scale": 1,
                "extension": not is_orig,
            })
        entries.append({
            "pluginId": f"community.vimager.{p['slug']}",
            "slug": p["slug"],
            "aeMatchName": None,
            "aeName": p["name"],
            "matchNameConfidence": (
                "not publicly documented; searched 2026-12-19 and no "
                "public AE matchName found for Vimager effects, so "
                "none is guessed - needs sample AEP verification"),
            "params": params,
        })
    out = ROOT / "docs" / "aep" / "mine_vimager.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(entries, indent=1, ensure_ascii=False) +
                   "\n", encoding="utf-8")
    print(f"aep: {out} ({len(entries)} effects)")


def main():
    targets = ["fxa", "fxb", "fxc", "fxd"]
    for p in PLUGINS:
        check_plugin(p)
        folder = ROOT / "plugins" / p["slug"]
        folder.mkdir(parents=True, exist_ok=True)
        passes = []
        for idx, (body, scale, inputs) in enumerate(p["passes"]):
            fname = f"pass{idx + 1}.frag"
            header = (f"// {p['name']} - {fname}\n"
                      f"// Generated by tools/batches/vimager.py; "
                      f"edit that generator, not this file.\n")
            full = HELPERS + make_post(p["groups"]) + "\n" + body.strip()
            (folder / fname).write_text(
                header + SHARED + "\n" + full + "\n", encoding="utf-8")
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
            "id": f"community.vimager.{p['slug']}",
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
        if p["uses"]:
            manifest["uses"] = p["uses"]
        # App rejects empty preset sets: list all defaults explicitly.
        for _pr in manifest.get("presets", []):
            if not _pr.get("set"):
                _pr["set"] = {
                    _p["id"]: _p["default"] for _p in manifest["params"]
                    if _p["type"] not in ("curve", "gradient",
                                          "layerImage", "layer")
                    and "default" in _p}
        (folder / "plugin.json").write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8")
        print(f"{p['slug']}: {len(p['params'])} params, "
              f"{len(p['presets'])} presets, {len(passes)} pass(es)")
    write_aep()


if __name__ == "__main__":
    main()
