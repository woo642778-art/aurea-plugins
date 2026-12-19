#!/usr/bin/env python3
"""Rebuild claude-src/vx_all (Video Copilot counterparts) in place.

Source of truth for the 7 plugins. Research: docs/research/claude_vx.md.
Original AE search names, original controls first in original order,
promo defaults, generic finishing last (neutral). 50-65 functional params
and exactly 14 non-empty presets per plugin. Own maths throughout; no
Video Copilot code, presets or assets. Element 3D / Pro Shaders are honest
shader approximations (no model import, no material asset library).
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
OUT = ROOT / "claude-src" / "vx_all"
SHARED = (ROOT / "tools" / "shared.glsl").read_text()

# ------------------------------------------------------------ param helpers
def F(pid, label, lo, hi, dflt, step=0.1):
    return {"id": pid, "type": "float", "label": label, "min": lo, "max": hi,
            "default": dflt, "step": step}
def I(pid, label, lo, hi, dflt):
    return {"id": pid, "type": "int", "label": label, "min": lo, "max": hi,
            "default": dflt, "step": 1}
def B(pid, label, dflt=False):
    return {"id": pid, "type": "bool", "label": label, "default": dflt}
def E(pid, label, options, dflt=0):
    return {"id": pid, "type": "enum", "label": label, "options": options,
            "default": dflt}
def COL(pid, label, dflt):
    return {"id": pid, "type": "color", "label": label, "default": dflt}
def PT(pid, label, x, y):
    return {"id": pid, "type": "point", "label": label, "default": [x, y]}
def ANG(pid, label, dflt=0):
    return {"id": pid, "type": "angle", "label": label, "default": dflt,
            "min": -3600, "max": 3600}
def LIMG(pid, label):
    return {"id": pid, "type": "layerImage", "label": label, "default": None}
def LAY(pid, label, accept):
    return {"id": pid, "type": "layer", "label": label, "accept": accept}

BLENDS = ["Normal", "Add", "Multiply", "Screen", "Overlay", "Soft Light",
          "Hard Light", "Darken", "Lighten", "Difference", "Exclusion",
          "Subtract"]

def finish_params():
    return [
        F("mixAmt", "Mix With Original (%)", 0, 100, 100, 1),
        E("blendMode", "Blend With Original", BLENDS, 0),
        F("brightness", "Brightness", -1, 1, 0, 0.01),
        F("contrast", "Contrast", -1, 1, 0, 0.01),
        F("saturation", "Saturation (%)", 0, 300, 100, 1),
        F("hueShift", "Hue Shift (deg)", -180, 180, 0, 1),
        F("gamma", "Gamma", 0.2, 3, 1, 0.01),
        F("glowAmt", "Glow (%)", 0, 200, 0, 1),
        F("glowRadius", "Glow Radius (px)", 0, 200, 40, 1),
        F("grainAmt", "Grain (%)", 0, 100, 0, 1),
        F("vignetteAmt", "Vignette (%)", 0, 100, 0, 1),
        F("opacity", "Opacity (%)", 0, 100, 100, 1),
    ]

# col/orig premultiplied; glowTex is the pass that carries the effect light
# (source for single-pass effects, the render pass for multi-pass ones).
FINISH_GLSL = r"""
vec4 vc_finish(vec4 col, vec2 uv, vec4 orig, sampler2D glowTex) {
    vec4 st = fx_straight(col);
    vec3 rgb = st.rgb;
    if (glowAmt > 0.01) {
        vec4 bl = fx_blur_tex(glowTex, uv, glowRadius, 12);
        rgb += fx_bright(bl, 0.3, 0.6).rgb * (glowAmt / 100.0) /
               max(st.a, 0.25);
    }
    rgb = rgb * pow(2.0, brightness * 2.0);
    rgb = (rgb - 0.18) * (1.0 + contrast) + 0.18;
    float lum = fx_luma(rgb);
    rgb = mix(vec3(lum), rgb, saturation / 100.0);
    if (abs(hueShift) > 0.01) {
        vec3 hsv = fx_rgb2hsv(max(rgb, vec3(0.0)));
        hsv.x = fract(hsv.x + hueShift / 360.0);
        rgb = fx_hsv2rgb(hsv);
    }
    rgb = pow(max(rgb, vec3(0.0)), vec3(1.0 / max(gamma, 0.05)));
    if (grainAmt > 0.01) {
        float g = fx_hash(floor(uv * aurea.region.zw) +
                          vec2(floor(aurea.time.x * 24.0) * 17.0));
        rgb += (g - 0.5) * (grainAmt / 100.0) * 0.3;
    }
    if (vignetteAmt > 0.01) {
        vec2 d = (uv - 0.5) * vec2(aurea.region.z /
                                    max(aurea.region.w, 1.0), 1.0);
        rgb *= 1.0 - (vignetteAmt / 100.0) *
               smoothstep(0.35, 1.15, length(d) * 1.35);
    }
    vec4 graded = aurea_premultiply(vec4(max(rgb, vec3(0.0)),
                                         clamp(st.a, 0.0, 1.0) *
                                         (opacity / 100.0)));
    vec4 comp = fx_composite(graded, orig, blendMode);
    return mix(orig, comp, clamp(mixAmt / 100.0, 0.0, 1.0));
}
float vc_softclip(float x) { return x / (1.0 + max(x - 1.0, 0.0)); }
vec3 vc_softclip3(vec3 c) {
    return vec3(vc_softclip(c.r), vc_softclip(c.g), vc_softclip(c.b));
}
"""

PLUGINS = []

def plugin(slug, name, summary, core_params, passes, presets, margin=256,
           kind="shader", uses=None, scene_depth=None):
    """passes: list of (filename, glsl_body, scale_or_None, inputs_dict).
    The last pass body must contain FINISH_GLSL + aurea_main."""
    PLUGINS.append(dict(slug=slug, name=name, summary=summary,
                        params=core_params + finish_params(),
                        passes=passes, presets=presets, margin=margin,
                        kind=kind, uses=uses, scene_depth=scene_depth))

def desc(name, summary):
    en = (f"{summary} Independent counterpart of the Video Copilot tool "
          f"\"{name}\" for AUREA, written from scratch. Not affiliated "
          f"with or endorsed by Video Copilot.")
    pt = (f"{summary} Equivalente independente da ferramenta \"{name}\" "
          f"da Video Copilot para o AUREA, escrito do zero. Sem vinculo "
          f"com a Video Copilot.")
    assert len(en) <= 512 and len(pt) <= 512, (name, len(en), len(pt))
    return {"en": en, "pt-BR": pt}

def build_presets(params, named):
    defaults = {}
    for p in params:
        if p["type"] in ("curve", "gradient", "layerImage", "layer"):
            continue
        defaults[p["id"]] = p["default"]
    out = [{"id": "default", "name": "Default", "set": dict(defaults)}]
    by_id = {p["id"]: p for p in params}
    for pname, overrides in named:
        s = dict(defaults)
        for k, v in overrides.items():
            assert k in by_id, (pname, k)
            p = by_id[k]
            if p["type"] in ("float", "int", "angle") and "min" in p:
                assert p["min"] - 1e-6 <= v <= p["max"] + 1e-6, (pname, k, v)
            if p["type"] == "enum":
                assert 0 <= v < len(p["options"]), (pname, k, v)
            s[k] = v
        assert s != defaults, pname
        pid = pname.lower().replace(" ", "-").replace("'", "") \
                   .replace("(", "").replace(")", "").replace(":", "")
        out.append({"id": pid, "name": pname, "set": s})
    assert len(out) == 14, len(out)
    return out

# ============================================================ VC COLOR VIBRANCE
# Original: free colorization plug-in. A chosen Color is driven by the
# layer's luminance for hot, intense colorization of particles/text/energy,
# plus alpha creation (unmultiply) for pre-matted clips and feather-fade
# fixes. Default = the promo look: hot orange colorize.
CV_PARAMS = [
    COL("tintColor", "Color", "#FF7A1A"),
    F("vibranceAmt", "Vibrance (%)", 0, 300, 100, 1),
    E("colorMode", "Mode", ["Colorize", "Vibrance Boost", "Tint Shadows",
                            "Duotone", "Selective Hue"], 0),
    E("channelSrc", "Channel", ["Luminance", "Red", "Green", "Blue",
                                "Alpha", "Max RGB"], 0),
    F("chanThresh", "Channel Threshold (%)", 0, 100, 0, 1),
    F("chanSoft", "Threshold Softness (%)", 0, 100, 30, 1),
    F("curveGamma", "Colorize Gamma", 0.2, 3, 1, 0.01),
    F("punchAmt", "Punch (%)", 0, 200, 100, 1),
    COL("highlightColor", "Highlight Color", "#FFF3D6"),
    COL("shadowColor", "Shadow Color", "#1A0500"),
    F("highlightAmt", "Highlight Amount (%)", 0, 200, 85, 1),
    F("shadowAmt", "Shadow Amount (%)", 0, 200, 70, 1),
    F("protectSat", "Protect Saturated (%)", 0, 100, 35, 1),
    F("skinProtect", "Skin Protection (%)", 0, 100, 40, 1),
    F("highlightProtect", "Highlight Protection (%)", 0, 100, 25, 1),
    F("shadowProtect", "Shadow Protection (%)", 0, 100, 15, 1),
    ANG("tintHue", "Color Hue Rotate", 0),
    ANG("targetHue", "Selective Target Hue", 20),
    F("hueRange", "Selective Hue Range (deg)", 5, 180, 60, 1),
    F("hueRangeSoft", "Selective Softness (%)", 0, 100, 50, 1),
    F("redSat", "Reds Saturation (%)", -100, 200, 0, 1),
    F("orangeSat", "Oranges Saturation (%)", -100, 200, 0, 1),
    F("yellowSat", "Yellows Saturation (%)", -100, 200, 0, 1),
    F("greenSat", "Greens Saturation (%)", -100, 200, 0, 1),
    F("cyanSat", "Cyans Saturation (%)", -100, 200, 0, 1),
    F("blueSat", "Blues Saturation (%)", -100, 200, 0, 1),
    F("magentaSat", "Magentas Saturation (%)", -100, 200, 0, 1),
    F("redHue", "Reds Hue Shift (deg)", -60, 60, 0, 1),
    F("orangeHue", "Oranges Hue Shift (deg)", -60, 60, 0, 1),
    F("yellowHue", "Yellows Hue Shift (deg)", -60, 60, 0, 1),
    F("greenHue", "Greens Hue Shift (deg)", -60, 60, 0, 1),
    F("cyanHue", "Cyans Hue Shift (deg)", -60, 60, 0, 1),
    F("blueHue", "Blues Hue Shift (deg)", -60, 60, 0, 1),
    F("magentaHue", "Magentas Hue Shift (deg)", -60, 60, 0, 1),
    F("temperature", "Temperature", -100, 100, 0, 1),
    F("tintBalance", "Tint (Green-Magenta)", -100, 100, 0, 1),
    F("blackPoint", "Black Point", -50, 50, 0, 1),
    F("whitePoint", "White Point", -50, 50, 0, 1),
    F("fadeAmt", "Fade (%)", 0, 100, 0, 1),
    B("createAlpha", "Create Alpha (Unmultiply)", False),
    E("unmultMode", "Unmultiply From", ["Black", "White", "Color"], 0),
    F("alphaGamma", "Alpha Gamma", 0.2, 3, 1, 0.01),
    F("alphaThresh", "Alpha Threshold (%)", 0, 100, 2, 1),
    B("premultFix", "Fix Premultiplied Edges", True),
    B("gamutSafe", "Gamut Safe (Soft Clip)", True),
    B("preserveLuma", "Preserve Luminance", True),
]
CV_GLSL = FINISH_GLSL + r"""
float cv_hue_dist(float a, float b) {
    float d = abs(fract(a - b + 0.5) - 0.5);
    return d;  // 0..0.5 turns
}
float cv_band(float hue, float center) {
    return clamp(1.0 - cv_hue_dist(hue, center) * 7.0, 0.0, 1.0);
}
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_src(uv);
    vec4 st = fx_straight(src);
    vec3 rgb = st.rgb;
    float alpha = st.a;
    if (premultFix > 0.5 && alpha > 0.001 && alpha < 0.999) {
        // Feathered masks fade colour toward the matte colour; restore the
        // straight colour the premultiplication diluted.
        rgb = mix(rgb, rgb / max(alpha, 0.2), 0.65);
    }
    float luma = fx_luma(rgb);
    float chan = luma;
    int cs = int(floor(channelSrc + 0.5));
    if (cs == 1) chan = rgb.r;
    else if (cs == 2) chan = rgb.g;
    else if (cs == 3) chan = rgb.b;
    else if (cs == 4) chan = alpha;
    else if (cs == 5) chan = max(rgb.r, max(rgb.g, rgb.b));
    float mask = smoothstep(chanThresh / 100.0,
                            chanThresh / 100.0 + max(chanSoft, 0.1) / 100.0,
                            chan);
    vec3 tint = fx_straight(tintColor).rgb;
    if (abs(tintHue) > 0.0001) {
        vec3 th = fx_rgb2hsv(max(tint, vec3(0.0)));
        th.x = fract(th.x + tintHue / 6.2831853);
        tint = fx_hsv2rgb(th);
    }
    vec3 hiCol = fx_straight(highlightColor).rgb;
    vec3 shCol = fx_straight(shadowColor).rgb;
    float amt = vibranceAmt / 100.0;
    vec3 hsv = fx_rgb2hsv(max(rgb, vec3(0.0)));
    float skin = cv_band(hsv.x, 0.075) *
                 smoothstep(0.08, 0.3, hsv.y) *
                 (1.0 - smoothstep(0.55, 0.85, hsv.y));
    float protect = (1.0 - (protectSat / 100.0) * hsv.y) *
                    (1.0 - (skinProtect / 100.0) * skin) *
                    (1.0 - (highlightProtect / 100.0) *
                           smoothstep(0.7, 1.0, luma)) *
                    (1.0 - (shadowProtect / 100.0) *
                           (1.0 - smoothstep(0.0, 0.25, luma)));
    int mode = int(floor(colorMode + 0.5));
    vec3 outc = rgb;
    float v = pow(clamp(chan, 0.0, 4.0), curveGamma);
    if (mode == 0) {
        // Colorize: shadow -> Color -> highlight ramp driven by channel,
        // scaled so midtones hit the chosen colour at full vibrance.
        vec3 ramp = mix(shCol * (shadowAmt / 100.0), tint,
                        smoothstep(0.0, 0.55, v));
        ramp = mix(ramp, hiCol * (highlightAmt / 100.0),
                   smoothstep(0.55, 1.0, v));
        vec3 hot = ramp * (0.35 + 1.3 * v) * amt;
        outc = mix(rgb, hot, mask * clamp(protect + 0.35, 0.0, 1.0));
    } else if (mode == 1) {
        // Vibrance boost: muted colours gain most, saturated/skin least.
        float gain = 1.0 + amt * 1.6 * (1.0 - hsv.y) * protect * mask;
        hsv.y = clamp(hsv.y * gain, 0.0, 1.0);
        vec3 boosted = fx_hsv2rgb(hsv);
        outc = mix(rgb, boosted, clamp(amt, 0.0, 1.0));
        outc = mix(outc, outc * (0.6 + 0.8 * tint),
                   clamp(amt - 1.0, 0.0, 1.0) * 0.5 * mask);
    } else if (mode == 2) {
        float shW = (1.0 - smoothstep(0.0, 0.6, v)) * (shadowAmt / 100.0);
        float hiW = smoothstep(0.45, 1.0, v) * (highlightAmt / 100.0);
        outc = rgb * mix(vec3(1.0), tint * 2.2, clamp(shW * amt, 0.0, 1.0)
                         * mask);
        outc = mix(outc, hiCol * max(luma, 0.05) * 1.6,
                   clamp(hiW * amt, 0.0, 1.0) * 0.55 * mask);
    } else if (mode == 3) {
        vec3 duo = mix(shCol * (shadowAmt / 100.0),
                       hiCol * (highlightAmt / 100.0),
                       smoothstep(0.05, 0.95, v));
        duo = mix(duo, tint * (0.4 + v), 0.45 *
                  (1.0 - abs(v - 0.5) * 2.0));
        outc = mix(rgb, duo * amt, mask);
    } else {
        float hd = cv_hue_dist(hsv.x, fract(targetHue / 6.2831853)) * 360.0;
        float sel = 1.0 - smoothstep(hueRange * (1.0 - hueRangeSoft / 200.0),
                                     hueRange, hd);
        hsv.y = clamp(hsv.y * (1.0 + amt * 1.8 * sel * protect), 0.0, 1.0);
        hsv.z *= 1.0 + 0.35 * amt * sel;
        outc = mix(rgb, fx_hsv2rgb(hsv), mask * clamp(sel + 0.15, 0.0, 1.0));
        outc = mix(outc, tint * max(luma, 0.08) * 1.8,
                   sel * clamp(amt - 1.2, 0.0, 1.0) * 0.6);
    }
    // Seven hue bands (sat + hue), weighted by hue proximity.
    vec3 bh = fx_rgb2hsv(max(outc, vec3(0.0)));
    float wR = cv_band(bh.x, 0.0);   float wO = cv_band(bh.x, 0.083);
    float wY = cv_band(bh.x, 0.167); float wG = cv_band(bh.x, 0.333);
    float wC = cv_band(bh.x, 0.5);   float wB = cv_band(bh.x, 0.667);
    float wM = cv_band(bh.x, 0.833);
    float satMul = 1.0 + (wR * redSat + wO * orangeSat + wY * yellowSat +
                           wG * greenSat + wC * cyanSat + wB * blueSat +
                           wM * magentaSat) / 100.0;
    float hueAdd = (wR * redHue + wO * orangeHue + wY * yellowHue +
                    wG * greenHue + wC * cyanHue + wB * blueHue +
                    wM * magentaHue) / 360.0;
    bh.y = clamp(bh.y * satMul, 0.0, 1.0);
    bh.x = fract(bh.x + hueAdd);
    outc = fx_hsv2rgb(bh);
    // Temperature / tint balance, levels, fade, punch.
    outc *= vec3(1.0 + temperature / 220.0, 1.0 - abs(tintBalance) / 400.0,
                 1.0 - temperature / 220.0);
    outc.g *= 1.0 - tintBalance / 250.0;
    outc = (outc - blackPoint / 200.0) /
           max(1.0 - (blackPoint + whitePoint) / 200.0, 0.05);
    outc = mix(outc, outc * 0.75 + vec3(0.16), fadeAmt / 100.0);
    float ol = fx_luma(outc);
    outc = (outc - 0.18) * (0.55 + 0.45 * punchAmt / 100.0) + 0.18;
    outc = mix(vec3(fx_luma(outc)), outc, 0.6 + 0.4 * punchAmt / 100.0);
    if (preserveLuma > 0.5 && mode == 1) {
        float nl = max(fx_luma(outc), 1e-4);
        outc *= mix(1.0, luma / nl, 0.55);
    }
    if (gamutSafe > 0.5) outc = vc_softclip3(max(outc, vec3(0.0)));
    outc = max(outc, vec3(0.0));
    if (createAlpha > 0.5) {
        int um = int(floor(unmultMode + 0.5));
        float a = 0.0;
        if (um == 0) a = max(rgb.r, max(rgb.g, rgb.b));
        else if (um == 1) a = 1.0 - min(rgb.r, min(rgb.g, rgb.b));
        else {
            vec3 tc = max(tint, vec3(0.02));
            a = max(rgb.r / tc.r, max(rgb.g / tc.g, rgb.b / tc.b));
        }
        a = pow(clamp(a, 0.0, 1.0), alphaGamma);
        a = smoothstep(alphaThresh / 100.0,
                       alphaThresh / 100.0 + 0.08, a);
        alpha = a;
        if (a > 0.001) outc = outc / max(a, 0.15);
    }
    vec4 col = aurea_premultiply(vec4(outc, clamp(alpha, 0.0, 1.0)));
    return vc_finish(col, uv, src, aurea_source);
}
"""
plugin("color-vibrance", "VC Color Vibrance",
       "Hot colorization driven by luminance with highlight/shadow colours, "
       "vibrance boost with skin and saturation protection, selective hue "
       "bands and unmultiply alpha creation for pre-matted clips.",
       CV_PARAMS, [("main.frag", CV_GLSL, None, None)],
       [("Hot Orange Energy", {"tintColor": "#FF6A00", "vibranceAmt": 150,
                               "punchAmt": 130}),
        ("Electric Blue", {"tintColor": "#1E7BFF", "highlightColor": "#DFF4FF",
                           "shadowColor": "#000A24", "vibranceAmt": 140}),
        ("Neon Magenta", {"tintColor": "#FF1E9E", "highlightColor": "#FFE0F4",
                          "shadowColor": "#1E0014", "vibranceAmt": 160,
                          "curveGamma": 0.8}),
        ("Natural Vibrance", {"colorMode": 1, "vibranceAmt": 85,
                              "skinProtect": 80, "protectSat": 70,
                              "punchAmt": 105}),
        ("Strong Vibrance", {"colorMode": 1, "vibranceAmt": 200,
                             "skinProtect": 55, "temperature": 12}),
        ("Teal And Orange", {"colorMode": 2, "tintColor": "#0E6E7E",
                             "highlightColor": "#FFB066", "shadowAmt": 110,
                             "highlightAmt": 95, "temperature": 8}),
        ("Gold Duotone", {"colorMode": 3, "shadowColor": "#140A00",
                          "highlightColor": "#FFD98A", "tintColor": "#C88A1E",
                          "vibranceAmt": 120}),
        ("Blue Shadows", {"colorMode": 2, "tintColor": "#1E3A8A",
                          "highlightColor": "#FFF1DE", "shadowAmt": 120,
                          "highlightAmt": 60}),
        ("Selective Reds", {"colorMode": 4, "targetHue": 0, "hueRange": 45,
                            "vibranceAmt": 160, "redSat": 60}),
        ("Selective Teals", {"colorMode": 4, "targetHue": 185,
                             "hueRange": 55, "vibranceAmt": 150,
                             "cyanSat": 55, "blueSat": 35}),
        ("Faded Film", {"colorMode": 1, "vibranceAmt": 45, "fadeAmt": 55,
                        "blackPoint": 18, "temperature": 18,
                        "greenSat": -25}),
        ("Unmultiply Black", {"createAlpha": True, "unmultMode": 0,
                              "colorMode": 1, "vibranceAmt": 60,
                              "alphaGamma": 0.85}),
        ("Fire Ramp", {"tintColor": "#FF3D00", "highlightColor": "#FFF6C8",
                       "shadowColor": "#200000", "vibranceAmt": 180,
                       "curveGamma": 0.7, "punchAmt": 140})],
       margin=0)

# ============================================================ HEAT DISTORTION
# Original: animated heat waves with advanced noise types, wind, heat
# direction/pattern and a distortion + heat-blur blend, usually masked to a
# jet exhaust / fire / hot surface. No "VC" prefix in the AE menu.
# Pass 1 (half res) builds the refraction field; pass 2 refracts the layer
# with chromatic dispersion and heat blur where the field is strongest.
HD_PARAMS = [
    F("heatAmount", "Amount (%)", 0, 200, 100, 1),
    F("distortionAmt", "Distortion Amount (px)", 0, 80, 16, 0.5),
    F("heatBlur", "Heat Blur (%)", 0, 100, 45, 1),
    E("noiseType", "Noise Type", ["Turbulent", "Billow", "Ridged",
                                  "Cellular", "Waves"], 0),
    F("noiseScale", "Noise Scale (px)", 10, 800, 150, 1),
    I("complexity", "Complexity", 1, 6, 4),
    F("noiseStretch", "Noise Stretch", 0.1, 4, 0.55, 0.01),
    F("swirlAmt", "Swirl (%)", 0, 200, 35, 1),
    F("evolution", "Evolution Speed", 0, 5, 1, 0.01),
    F("windSpeed", "Wind Speed (px/s)", -600, 600, 0, 1),
    ANG("windDir", "Wind Direction", 90),
    F("riseSpeed", "Heat Rise Speed (px/s)", -600, 600, 140, 1),
    ANG("riseDir", "Heat Direction", 0),
    F("phaseOffset", "Evolution Phase", 0, 100, 0, 0.1),
    B("loopEvolution", "Loop Evolution", False),
    F("loopDuration", "Loop Duration (s)", 0.5, 30, 4, 0.1),
    E("maskMode", "Heat Mask", ["Full Frame", "Radial Source", "Box Source",
                                "Luminance", "Mask Layer"], 1),
    PT("heatOrigin", "Heat Origin", 0.5, 0.82),
    F("heatWidth", "Source Width (px)", 20, 4000, 900, 1),
    F("heatHeight", "Source Height (px)", 20, 4000, 520, 1),
    F("heatFeather", "Source Feather (%)", 0, 100, 65, 1),
    F("falloffPow", "Falloff Power", 0.2, 4, 1.2, 0.01),
    F("riseStretch", "Rise Stretch (%)", 0, 300, 120, 1),
    F("lumaLow", "Luma Mask Low (%)", 0, 100, 45, 1),
    F("lumaHigh", "Luma Mask High (%)", 0, 100, 85, 1),
    LIMG("maskLayer", "Mask Layer"),
    B("maskInvert", "Invert Mask", False),
    F("edgeFade", "Edge Fade (px)", 0, 500, 60, 1),
    F("dispersion", "Chromatic Dispersion (%)", 0, 100, 18, 1),
    I("blurTaps", "Blur Quality (taps)", 1, 24, 12),
    F("verticalBias", "Vertical Bias (%)", -100, 200, 35, 1),
    F("horizontalBias", "Horizontal Bias (%)", -100, 200, 0, 1),
    F("shimmerAmt", "Shimmer (%)", 0, 100, 30, 1),
    F("shimmerSpeed", "Shimmer Speed", 0, 20, 6, 0.1),
    F("brightenAmt", "Heat Brighten (%)", -50, 100, 8, 1),
    F("detailAmt", "Fine Detail (%)", 0, 200, 60, 1),
    F("contrastField", "Field Contrast", 0.2, 3, 1, 0.01),
    I("seed", "Random Seed", 0, 9999, 7),
    E("viewMode", "View", ["Result", "Displacement", "Heat Mask",
                           "Noise Field"], 0),
]
HD_FIELD = r"""
float hd_noise(vec2 p, float t) {
    int nt = int(floor(noiseType + 0.5));
    int oct = int(clamp(complexity, 1.0, 6.0));
    if (nt == 1) {  // billow: folded fbm, puffy cells
        return abs(fx_fbm(p, oct) * 2.0 - 1.0);
    }
    if (nt == 2) {  // ridged: sharp crests like rising thermals
        return 1.0 - abs(fx_fbm(p, oct) * 2.0 - 1.0);
    }
    if (nt == 3) {  // cellular pockets
        vec2 id; float edge;
        float d = fx_voronoi(p * 1.6 + vec2(0.0, t * 0.35), id, edge);
        return clamp(1.0 - d * 1.4, 0.0, 1.0) * 0.7 +
               fx_fbm(p, 2) * 0.3;
    }
    if (nt == 4) {  // waves: directional sine warped by noise
        float w = sin((p.y * 6.2831 + fx_fbm(p, 3) * 5.0) - t * 4.0);
        return w * 0.5 + 0.5;
    }
    return fx_fbm(p, oct);
}
float hd_mask(vec2 uv, vec2 px) {
    int mm = int(floor(maskMode + 0.5));
    float m = 1.0;
    vec2 org = fx_px(heatOrigin);
    if (mm == 1 || mm == 2) {
        vec2 d = px - org;
        // Heat rises: stretch the source along the rise direction.
        vec2 rd = fx_dir(riseDir);
        float along = dot(d, rd);
        float across = dot(d, vec2(-rd.y, rd.x));
        float hgt = heatHeight * (1.0 + riseStretch / 100.0 *
                    step(0.0, along));
        vec2 q = vec2(across / max(heatWidth * 0.5, 1.0),
                      along / max(hgt * 0.5, 1.0));
        float dist = (mm == 1) ? length(q)
                               : max(abs(q.x), abs(q.y));
        float feather = max(heatFeather / 100.0, 0.02);
        m = 1.0 - smoothstep(1.0 - feather, 1.0, dist);
    } else if (mm == 3) {
        float l = fx_luma(fx_src(uv).rgb);
        m = smoothstep(lumaLow / 100.0, max(lumaHigh, lumaLow + 1.0) / 100.0,
                       l);
    } else if (mm == 4) {
        m = maskLayer_connected ?
            textureLod(maskLayer, aurea_layer_uv(uv), 0.0).a : 1.0;
    }
    if (maskInvert > 0.5) m = 1.0 - m;
    if (edgeFade > 0.5) {
        vec2 e = min(px, aurea.region.zw - px);
        m *= smoothstep(0.0, edgeFade, min(e.x, e.y));
    }
    return pow(clamp(m, 0.0, 1.0), falloffPow);
}
vec4 aurea_main(vec2 uv) {
    vec2 px = fx_px(uv);
    float t = aurea.time.x;
    float evol = t * evolution + phaseOffset;
    if (loopEvolution > 0.5) {
        float ph = fract(t / max(loopDuration, 0.1));
        evol = mix(evol, ph * 6.2831, 0.0) + ph * evolution * 2.0;
    }
    vec2 wind = fx_dir(windDir) * windSpeed * t;
    vec2 rise = fx_dir(riseDir) * riseSpeed * t;
    vec2 base = px - wind - rise;
    vec2 p = base / max(noiseScale, 1.0);
    p.y *= noiseStretch;
    p += vec2(float(seed) * 13.73, float(seed) * 7.91);
    float e = 0.035;
    float n0 = hd_noise(p, evol);
    float nx = hd_noise(p + vec2(e, 0.0), evol);
    float ny = hd_noise(p + vec2(0.0, e), evol);
    // Second, finer octave layer advected faster for boiling detail.
    vec2 p2 = p * 2.7 + vec2(31.7, 11.3) -
              fx_dir(riseDir) * t * evolution * 0.6;
    float d0 = hd_noise(p2, evol * 1.7);
    float dx = hd_noise(p2 + vec2(e, 0.0), evol * 1.7);
    float dy = hd_noise(p2 + vec2(0.0, e), evol * 1.7);
    vec2 grad = vec2(nx - n0, ny - n0) / e;
    vec2 grad2 = vec2(dx - d0, dy - d0) / e;
    grad += grad2 * (detailAmt / 100.0) * 0.45;
    grad = sign(grad) * pow(abs(grad), vec2(contrastField)) *
           pow(0.35, contrastField - 1.0);
    // Refraction bends along the density gradient; swirl adds the curl
    // component so plumes roll instead of just wobbling.
    vec2 curl = vec2(-grad.y, grad.x);
    vec2 disp = grad * 0.55 + curl * (swirlAmt / 100.0) * 0.45;
    disp.x *= 1.0 + horizontalBias / 100.0;
    disp.y *= 1.0 + verticalBias / 100.0;
    float mask = hd_mask(uv, px);
    float amt = (heatAmount / 100.0) * distortionAmt * mask;
    disp *= amt * 0.14;
    float heat = clamp(length(grad) * 0.16, 0.0, 1.0) * mask *
                 (heatBlur / 100.0);
    return vec4(disp, heat, mask);
}
"""
HD_MAIN = FINISH_GLSL + r"""
vec4 aurea_main(vec2 uv) {
    vec4 field = textureLod(hdf, uv, 0.0);
    vec4 src = fx_src(uv);
    int vm = int(floor(viewMode + 0.5));
    if (vm == 1) {
        vec3 d = vec3(0.5 + field.rg * 0.03, field.b);
        return vc_finish(aurea_premultiply(vec4(d, 1.0)), uv, src,
                         aurea_source);
    }
    if (vm == 2) {
        return vc_finish(aurea_premultiply(vec4(vec3(field.a), 1.0)), uv,
                         src, aurea_source);
    }
    if (vm == 3) {
        return vc_finish(aurea_premultiply(vec4(vec3(field.b), 1.0)), uv,
                         src, aurea_source);
    }
    vec2 dispUv = fx_uv(field.rg);
    float shim = 1.0 + (shimmerAmt / 100.0) * 0.25 *
        sin(aurea.time.x * shimmerSpeed * 6.2831 +
            fx_noise(fx_px(uv) / 90.0 + float(seed)) * 12.0) * field.a;
    vec2 duv = dispUv * shim;
    float dispAmt = dispersion / 100.0;
    vec4 col;
    float blurR = field.b * 26.0;
    if (blurR > 0.75) {
        // Heat blur: golden-angle disc, radius follows field strength so
        // only the hottest pockets soften (mirage optics).
        int taps = int(clamp(blurTaps, 1.0, 24.0));
        vec4 sum = vec4(0.0); float wsum = 0.0;
        for (int i = 0; i < 24; ++i) {
            if (i >= taps) break;
            float tt = (float(i) + 0.5) / float(taps);
            float ang = float(i) * 2.39996323;
            vec2 off = vec2(cos(ang), sin(ang)) * blurR * sqrt(tt);
            float w = exp(-2.0 * tt);
            sum += fx_src(uv + duv + fx_uv(off)) * w;
            wsum += w;
        }
        col = sum / max(wsum, 1e-5);
    } else {
        col = fx_src(uv + duv);
    }
    if (dispAmt > 0.01) {
        vec4 cr = fx_src(uv + duv * (1.0 + dispAmt * 0.6));
        vec4 cb = fx_src(uv + duv * (1.0 - dispAmt * 0.6));
        col = vec4(cr.r, col.g, cb.b, col.a);
    }
    col.rgb *= 1.0 + (brightenAmt / 100.0) * field.a *
               (0.5 + 0.5 * shim);
    return vc_finish(col, uv, src, aurea_source);
}
"""
plugin("heat-distortion", "Heat Distortion",
       "Animated heat waves: turbulent refraction field with noise types, "
       "wind and rise direction, masked to a source, luminance or layer, "
       "with heat blur and chromatic dispersion where the air is hottest.",
       HD_PARAMS,
       [("pass1.frag", HD_FIELD, 0.5, None),
        ("pass2.frag", HD_MAIN, None, {"hdf": "hdf"})],
       [("Jet Exhaust", {"maskMode": 1, "heatOrigin": [0.5, 0.5],
                         "distortionAmt": 26, "riseSpeed": 60,
                         "windSpeed": 220, "windDir": 90, "heatBlur": 60,
                         "noiseScale": 110}),
        ("Above A Fire", {"distortionAmt": 20, "riseSpeed": 220,
                          "noiseType": 1, "swirlAmt": 70, "heatBlur": 55,
                          "brightenAmt": 18}),
        ("Hot Road Mirage", {"maskMode": 2, "heatOrigin": [0.5, 0.95],
                             "heatWidth": 2400, "heatHeight": 420,
                             "distortionAmt": 11, "noiseStretch": 0.3,
                             "riseSpeed": 70, "heatBlur": 65}),
        ("Desert Haze", {"maskMode": 0, "distortionAmt": 8,
                         "noiseScale": 260, "evolution": 0.5,
                         "windSpeed": 40, "heatBlur": 50, "shimmerAmt": 45}),
        ("Energy Blast", {"noiseType": 2, "distortionAmt": 34,
                          "maskMode": 1, "heatOrigin": [0.5, 0.5],
                          "swirlAmt": 90, "dispersion": 45, "heatBlur": 35}),
        ("Subtle Air", {"distortionAmt": 5, "heatBlur": 25,
                        "noiseScale": 220, "shimmerAmt": 15,
                        "brightenAmt": 0}),
        ("Boiling Surface", {"noiseType": 3, "distortionAmt": 18,
                             "noiseScale": 90, "complexity": 3,
                             "detailAmt": 110, "heatBlur": 40}),
        ("Solar Surface", {"maskMode": 3, "noiseType": 1,
                           "distortionAmt": 22, "lumaLow": 35,
                           "lumaHigh": 75, "brightenAmt": 22,
                           "dispersion": 30}),
        ("Windy Heat", {"windSpeed": 380, "windDir": 80, "riseSpeed": 90,
                        "distortionAmt": 15, "noiseStretch": 0.4}),
        ("Slow Thick Plume", {"noiseScale": 320, "evolution": 0.35,
                              "distortionAmt": 24, "complexity": 5,
                              "heatBlur": 70, "swirlAmt": 55}),
        ("Looping Haze", {"loopEvolution": True, "loopDuration": 3,
                          "maskMode": 0, "distortionAmt": 12,
                          "noiseScale": 180}),
        ("Heat Waves Graphic", {"noiseType": 4, "distortionAmt": 14,
                                "noiseScale": 120, "heatBlur": 20,
                                "shimmerAmt": 60}),
        ("Extreme Distortion", {"distortionAmt": 55, "heatAmount": 160,
                                "maskMode": 0, "dispersion": 60,
                                "detailAmt": 130, "contrastField": 1.5})],
       margin=128)

# ============================================================ SABER
# Original: energy beams / neon / electric arcs from a preset style, a
# two-point saber core, layer masks, text or shapes; Start/End Offset trim,
# Start/End Size taper, glow colour/intensity/spread/bias, core size,
# distortion types, flicker, composite render settings. Default = the promo
# blue blade on black. Pass 1 renders the light, pass 2 composites.
SB_PARAMS = [
    E("presetStyle", "Preset Style", ["Energy Blade", "Neon", "Electric",
                                      "Fire", "Laser", "Plasma", "Ghost",
                                      "Rainbow"], 0),
    COL("glowColor", "Glow Color", "#1E7BFF"),
    F("glowIntensity", "Glow Intensity (%)", 0, 400, 110, 1),
    F("glowSpread", "Glow Spread (px)", 1, 400, 46, 1),
    F("glowBias", "Glow Bias (%)", 0, 100, 45, 1),
    F("falloffPow", "Glow Falloff Power", 0.3, 4, 1.35, 0.01),
    F("ambientGlow", "Ambient Glow (%)", 0, 200, 22, 1),
    F("coreSize", "Core Size (px)", 0, 120, 7, 0.1),
    F("coreSoftness", "Core Softness (%)", 0, 100, 30, 1),
    F("coreBrightness", "Core Brightness (%)", 0, 600, 260, 1),
    COL("coreColor", "Core Color", "#FFFFFF"),
    F("coreTint", "Core Tint (%)", 0, 100, 22, 1),
    E("coreType", "Core Type", ["Saber", "Path Points", "Shape",
                                "Layer Masks / Text"], 0),
    PT("startPoint", "Start Point", 0.16, 0.62),
    PT("endPoint", "End Point", 0.84, 0.38),
    PT("pathP3", "Path Point 3", 0.68, 0.24),
    PT("pathP4", "Path Point 4", 0.82, 0.68),
    PT("pathP5", "Path Point 5", 0.5, 0.82),
    PT("pathP6", "Path Point 6", 0.3, 0.7),
    I("pointCount", "Path Point Count", 2, 6, 4),
    B("closedPath", "Close Path", False),
    E("shapeType", "Shape", ["Ellipse", "Rectangle", "Polygon", "Star",
                             "Arc"], 0),
    PT("shapeCenter", "Shape Center", 0.5, 0.5),
    F("shapeWidth", "Shape Width (px)", 10, 4000, 760, 1),
    F("shapeHeight", "Shape Height (px)", 10, 4000, 760, 1),
    ANG("shapeRot", "Shape Rotation", 0),
    F("cornerRadius", "Corner Radius (px)", 0, 500, 60, 1),
    I("polySides", "Polygon Sides", 3, 12, 6),
    F("starInner", "Star Inner Radius (%)", 5, 95, 48, 1),
    LIMG("coreLayer", "Mask / Text Layer"),
    F("layerThreshold", "Layer Threshold (%)", 0, 100, 50, 1),
    F("startOffset", "Start Offset (%)", 0, 100, 0, 0.1),
    F("endOffset", "End Offset (%)", 0, 100, 100, 0.1),
    F("offsetShift", "Offset Shift (%)", -100, 100, 0, 0.1),
    F("startSize", "Start Size (%)", 0, 300, 100, 1),
    F("endSize", "End Size (%)", 0, 300, 100, 1),
    F("taperSoft", "Taper Softness (%)", 0, 100, 35, 1),
    E("distType", "Distortion Type", ["None", "Turbulent", "Electric",
                                      "Smoke", "Waves"], 1),
    F("distAmount", "Distortion Amount (px)", 0, 200, 7, 0.5),
    F("distScale", "Distortion Scale (px)", 10, 1000, 180, 1),
    F("distSpeed", "Distortion Speed", 0, 20, 2.2, 0.1),
    I("distDetail", "Distortion Detail", 1, 5, 3),
    I("strands", "Strands", 1, 4, 1),
    F("strandSpread", "Strand Spread (px)", 0, 120, 18, 1),
    F("flickerAmt", "Flicker Intensity (%)", 0, 100, 6, 1),
    F("flickerSpeed", "Flicker Speed", 0, 40, 9, 0.1),
    I("seed", "Random Seed", 0, 9999, 3),
    E("renderMode", "Render / Composite", ["Composite", "Transparent",
                                           "Saber Only", "Glow Only"], 0),
    F("layerOpacity", "Layer Opacity (%)", 0, 100, 100, 1),
    B("softClip", "Soft Clip Highlights", True),
]
SB_RENDER = r"""
vec3 sb_softclip3(vec3 c) {
    return c / (1.0 + max(c - 1.0, vec3(0.0)));
}
// Distance to segment a-b; tOut = position along the whole core 0..1.
float sb_seg(vec2 p, vec2 a, vec2 b, float t0, float t1, out float tOut) {
    vec2 pa = p - a; vec2 ba = b - a;
    float h = clamp(dot(pa, ba) / max(dot(ba, ba), 1e-5), 0.0, 1.0);
    tOut = mix(t0, t1, h);
    return length(pa - ba * h);
}
float sb_poly(vec2 p, vec2 c, float r, float sides, float rot) {
    vec2 q = fx_rot(p - c, -rot);
    float ang = atan(q.y, q.x);
    float seg = 6.2831853 / sides;
    float a = mod(ang, seg) - seg * 0.5;
    return length(q) * cos(a) - r * cos(seg * 0.5);
}
float sb_core_dist(vec2 p, out float tAlong) {
    int ct = int(floor(coreType + 0.5));
    tAlong = 0.5;
    if (ct == 0) {
        float tt;
        float d = sb_seg(p, fx_px(startPoint), fx_px(endPoint),
                         0.0, 1.0, tt);
        tAlong = tt;
        return d;
    }
    if (ct == 1) {
        vec2 pts[6];
        pts[0] = fx_px(startPoint); pts[1] = fx_px(endPoint);
        pts[2] = fx_px(pathP3);     pts[3] = fx_px(pathP4);
        pts[4] = fx_px(pathP5);     pts[5] = fx_px(pathP6);
        int n = int(clamp(pointCount, 2.0, 6.0));
        int segs = (closedPath > 0.5) ? n : n - 1;
        float best = 1e6; float bt = 0.0;
        for (int i = 0; i < 6; ++i) {
            if (i >= segs) break;
            int j = (i + 1) % n;
            float tt;
            float d = sb_seg(p, pts[i], pts[j], float(i) / float(segs),
                             float(i + 1) / float(segs), tt);
            if (d < best) { best = d; bt = tt; }
        }
        tAlong = bt;
        return best;
    }
    if (ct == 2) {
        vec2 c = fx_px(shapeCenter);
        vec2 q = fx_rot(p - c, -shapeRot);
        vec2 half_ = vec2(shapeWidth, shapeHeight) * 0.5;
        tAlong = fract(atan(q.y, q.x) / 6.2831853 + 0.5);
        int st = int(floor(shapeType + 0.5));
        if (st == 0) {  // ellipse (approx SDF)
            vec2 k = q / max(half_, vec2(1.0));
            float d = (length(k) - 1.0) * min(half_.x, half_.y);
            return abs(d);
        }
        if (st == 1) {  // rounded rectangle outline
            vec2 d = abs(q) - half_ + cornerRadius;
            float sd = length(max(d, vec2(0.0))) +
                       min(max(d.x, d.y), 0.0) - cornerRadius;
            return abs(sd);
        }
        if (st == 2) {
            return abs(sb_poly(p, c, half_.x, float(int(clamp(polySides,
                        3.0, 12.0))), shapeRot));
        }
        if (st == 3) {  // star: two polygons, take the nearer outline
            float sides = float(int(clamp(polySides, 3.0, 12.0)));
            float d1 = sb_poly(p, c, half_.x, sides, shapeRot);
            float d2 = sb_poly(p, c, half_.x * starInner / 100.0, sides,
                               shapeRot + 3.14159265 / sides);
            return abs(min(d1, d2));
        }
        // arc: ring segment
        float ring = abs(length(q) - half_.x);
        float a = atan(q.y, q.x);
        float span = 4.2;
        float da = abs(mod(a + 3.14159265, 6.2831853) - 3.14159265);
        float endCap = length(q - vec2(cos(span * 0.5), sin(span * 0.5)) *
                              half_.x);
        float endCap2 = length(q - vec2(cos(span * 0.5), -sin(span * 0.5)) *
                               half_.x);
        return (da < span * 0.5) ? ring : min(endCap, endCap2);
    }
    // Layer masks / text: distance estimated from the alpha gradient of a
    // blurred matte (edge distance ~ (threshold - a) / |grad a|).
    vec2 uv = fx_uv(p);
    float a0 = coreLayer_connected ?
        textureLod(coreLayer, aurea_layer_uv(uv), 0.0).a :
        textureLod(aurea_source, uv, 0.0).a;
    float e = 3.0;
    vec2 ex = fx_uv(vec2(e, 0.0)); vec2 ey = fx_uv(vec2(0.0, e));
    float ax = coreLayer_connected ?
        textureLod(coreLayer, aurea_layer_uv(uv + ex), 0.0).a :
        textureLod(aurea_source, uv + ex, 0.0).a;
    float ay = coreLayer_connected ?
        textureLod(coreLayer, aurea_layer_uv(uv + ey), 0.0).a :
        textureLod(aurea_source, uv + ey, 0.0).a;
    float grad = length(vec2(ax - a0, ay - a0)) / e;
    float thr = layerThreshold / 100.0;
    tAlong = clamp(aurea_layer_uv(uv).x, 0.0, 1.0);
    float dist = abs(a0 - thr) / max(grad, 0.0008);
    // Inside the matte the outline distance grows toward the medial axis;
    // cap it so filled text glows from its edges like the original.
    if (a0 > thr) dist = min(dist, glowSpread * 1.5);
    return clamp(dist, 0.0, 1200.0);
}
vec2 sb_warp(vec2 p, float styleMul) {
    int dt = int(floor(distType + 0.5));
    if (dt == 0 || distAmount < 0.01) return p;
    float t = aurea.time.x * distSpeed;
    vec2 q = p / max(distScale, 1.0) + vec2(float(seed) * 9.17);
    int oct = int(clamp(distDetail, 1.0, 5.0));
    vec2 w = vec2(0.0);
    if (dt == 1) {  // turbulent
        w = vec2(fx_fbm(q + vec2(0.0, t * 0.35), oct),
                 fx_fbm(q + vec2(47.3, -t * 0.3), oct)) - 0.5;
    } else if (dt == 2) {  // electric: ridged, fast, mostly lateral
        float r1 = 1.0 - abs(fx_fbm(q * 1.8 + vec2(t * 1.4, 0.0), oct)
                             * 2.0 - 1.0);
        float r2 = 1.0 - abs(fx_fbm(q * 1.8 + vec2(0.0, t * 1.7), oct)
                             * 2.0 - 1.0);
        w = vec2(r1 - 0.62, r2 - 0.62) * 1.7;
    } else if (dt == 3) {  // smoke: slow billow rising
        vec2 sq = q + vec2(0.0, -t * 0.22);
        float b = abs(fx_fbm(sq, oct) * 2.0 - 1.0);
        w = vec2(b - 0.5, fx_fbm(sq + 23.1, oct) - 0.5) * 1.3;
    } else {  // waves
        w = vec2(sin(q.y * 6.2831 + t * 3.0),
                 cos(q.x * 6.2831 - t * 2.6)) * 0.4;
    }
    return p + w * distAmount * styleMul * 2.0;
}
vec4 aurea_main(vec2 uv) {
    vec2 p = fx_px(uv);
    int style = int(floor(presetStyle + 0.5));
    float styleDist = 1.0; float styleFlick = 1.0; float styleGlow = 1.0;
    if (style == 1) { styleDist = 0.25; styleGlow = 0.8; }
    else if (style == 2) { styleDist = 2.4; styleFlick = 2.5; }
    else if (style == 3) { styleDist = 1.6; styleFlick = 1.6; }
    else if (style == 4) { styleDist = 0.05; styleGlow = 0.55; }
    else if (style == 5) { styleDist = 1.1; styleGlow = 1.35; }
    else if (style == 6) { styleDist = 0.6; styleGlow = 0.6; }
    else if (style == 7) { styleDist = 0.8; styleGlow = 1.1; }
    float flick = 1.0 - (flickerAmt / 100.0) * styleFlick *
        (0.5 + 0.5 * sin(aurea.time.x * flickerSpeed * 6.2831 +
         fx_noise(vec2(aurea.time.x * flickerSpeed * 2.0,
                       float(seed))) * 18.0));
    vec3 glowCol = fx_straight(glowColor).rgb;
    vec3 coreCol = mix(fx_straight(coreColor).rgb, glowCol,
                       coreTint / 100.0);
    int nStrand = int(clamp(strands, 1.0, 4.0));
    vec3 light = vec3(0.0);
    float alpha = 0.0;
    for (int s = 0; s < 4; ++s) {
        if (s >= nStrand) break;
        float sOff = (float(s) - float(nStrand - 1) * 0.5) * strandSpread;
        vec2 sp = p + vec2(sOff * 0.6, sOff);
        if (s > 0) sp += vec2(fx_hash(vec2(float(s), float(seed))) - 0.5,
                              fx_hash(vec2(float(seed), float(s))) - 0.5) *
                         strandSpread;
        vec2 wp = sb_warp(sp, styleDist * (s == 0 ? 1.0 : 1.5));
        float tAlong;
        float d = sb_core_dist(wp, tAlong);
        // Start/End Offset trim with soft ends, plus taper sizes.
        float tt = fract(tAlong + offsetShift / 100.0);
        float trim = smoothstep(startOffset / 100.0 - 0.012,
                                startOffset / 100.0 + 0.012, tt) *
                     (1.0 - smoothstep(endOffset / 100.0 - 0.012,
                                       endOffset / 100.0 + 0.012, tt));
        if (endOffset >= 99.9 && startOffset <= 0.1) trim = 1.0;
        float taper = mix(startSize, endSize,
                          smoothstep(0.0, 1.0, tt)) / 100.0;
        taper = mix(1.0, taper, 0.35 + 0.65 * taperSoft / 100.0);
        float cs = max(coreSize * taper, 0.05);
        float soft = mix(0.35, 1.6, coreSoftness / 100.0);
        // Multi-lobe falloff: hot core, tight glow, wide halo, ambient.
        float core = exp(-pow(d / (cs * soft), 2.0));
        float bias = glowBias / 100.0;
        float spread = max(glowSpread * (0.6 + 0.4 * taper), 1.0);
        float tight = exp(-pow(d / (spread * 0.32), falloffPow));
        float wide = exp(-pow(d / (spread * 1.15), falloffPow * 0.8));
        float amb = exp(-d / (spread * 4.5));
        float glowI = (glowIntensity / 100.0) * styleGlow;
        vec3 col = coreCol * core * (coreBrightness / 100.0);
        vec3 gcol = glowCol;
        if (style == 7) {  // rainbow along the core
            gcol = fx_hsv2rgb(vec3(fract(tt * 1.5 +
                aurea.time.x * 0.08), 0.85, 1.0));
            col = mix(col, gcol * core * (coreBrightness / 100.0), 0.55);
        } else if (style == 3) {  // fire: white-yellow core to deep red
            gcol = mix(vec3(1.0, 0.75, 0.25), vec3(0.85, 0.12, 0.0),
                       clamp(d / (spread * 1.4), 0.0, 1.0));
        } else if (style == 6) {  // ghost: desaturated, translucent
            gcol = mix(gcol, vec3(fx_luma(gcol)), 0.55);
        }
        col += gcol * glowI * (tight * (1.25 - bias) * 0.85 +
                               wide * (0.25 + bias) * 0.5);
        col += gcol * (ambientGlow / 100.0) * amb * 0.35;
        float a = clamp(core + tight * 0.75 + wide * 0.3, 0.0, 1.0);
        float wgt = (s == 0) ? 1.0 : 0.55;
        light += col * trim * flick * wgt;
        alpha = max(alpha, a * trim * wgt);
    }
    if (softClip > 0.5) light = sb_softclip3(light * 1.6) / 1.6 * 2.2;
    alpha = clamp(max(alpha, fx_luma(light) * 0.85), 0.0, 1.0);
    return vec4(light, alpha);
}
"""
SB_MAIN = FINISH_GLSL + r"""
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_src(uv);
    vec4 light = textureLod(sbr, uv, 0.0);
    int rm = int(floor(renderMode + 0.5));
    vec4 col;
    if (rm == 2) {
        col = aurea_premultiply(vec4(light.rgb / max(light.a, 0.05),
                                     light.a));
    } else if (rm == 3) {
        vec3 g = light.rgb * (1.0 - smoothstep(0.4, 1.4,
                                               fx_luma(light.rgb)));
        col = vec4(src.rgb + g, max(src.a, clamp(fx_luma(g), 0.0, 1.0)));
    } else if (rm == 1) {
        col = vec4(light.rgb, light.a);
    } else {
        col = vec4(src.rgb * (layerOpacity / 100.0) + light.rgb,
                   max(src.a * (layerOpacity / 100.0), light.a));
    }
    return vc_finish(col, uv, src, sbr);
}
"""
plugin("saber", "Saber",
       "Energy beams, neon and electric arcs from a saber core, path, shape "
       "or layer mask/text, with preset styles, Start/End Offset trim and "
       "taper, multi-lobe glow falloff, distortion types and flicker.",
       SB_PARAMS,
       [("pass1.frag", SB_RENDER, None, None),
        ("pass2.frag", SB_MAIN, None, {"sbr": "sbr"})],
       [("Red Blade Unstable", {"glowColor": "#FF1E1E", "presetStyle": 2,
                                "distAmount": 16, "flickerAmt": 22,
                                "glowIntensity": 130}),
        ("Green Blade", {"glowColor": "#2EFF5E", "coreSize": 6,
                         "glowSpread": 38, "distAmount": 3}),
        ("Neon Sign Pink", {"presetStyle": 1, "glowColor": "#FF2E9E",
                            "coreType": 2, "shapeType": 1, "coreSize": 5,
                            "glowIntensity": 95, "distAmount": 2}),
        ("Neon Ring Cyan", {"presetStyle": 1, "glowColor": "#19E3FF",
                            "coreType": 2, "shapeType": 0,
                            "shapeWidth": 620, "shapeHeight": 620,
                            "coreSize": 6}),
        ("Electric Arc", {"presetStyle": 2, "glowColor": "#9ED8FF",
                          "distType": 2, "distAmount": 34, "strands": 3,
                          "coreSize": 3.5, "flickerAmt": 35,
                          "flickerSpeed": 18}),
        ("Fire Line", {"presetStyle": 3, "glowColor": "#FF5A00",
                       "distType": 3, "distAmount": 26, "coreSize": 10,
                       "glowSpread": 70, "flickerAmt": 18}),
        ("Laser Beam", {"presetStyle": 4, "glowColor": "#FF2040",
                        "coreSize": 2.5, "glowSpread": 18,
                        "coreBrightness": 420, "distAmount": 0,
                        "distType": 0}),
        ("Plasma Portal", {"presetStyle": 5, "glowColor": "#8A2EFF",
                           "coreType": 2, "shapeType": 0,
                           "shapeWidth": 700, "shapeHeight": 700,
                           "distAmount": 20, "strands": 2,
                           "ambientGlow": 45}),
        ("Ghost Blade", {"presetStyle": 6, "glowColor": "#BFE8FF",
                         "glowIntensity": 60, "coreBrightness": 120,
                         "ambientGlow": 40, "flickerAmt": 12}),
        ("Rainbow Star", {"presetStyle": 7, "coreType": 2, "shapeType": 3,
                          "polySides": 5, "coreSize": 6,
                          "glowIntensity": 120}),
        ("Write On Trail", {"startOffset": 15, "endOffset": 72,
                            "glowColor": "#FFC21E", "coreSize": 5,
                            "startSize": 25, "endSize": 110}),
        ("Text Outline Glow", {"coreType": 3, "presetStyle": 1,
                               "glowColor": "#2E9EFF", "coreSize": 4,
                               "glowSpread": 34}),
        ("Thick Energy Sword", {"coreSize": 16, "glowSpread": 85,
                                "glowIntensity": 150, "coreBrightness": 340,
                                "startSize": 130, "endSize": 45,
                                "distAmount": 10})],
       margin=512)

# ============================================================ TWITCH
# Original: six random operators (Blur, Color, Light, Scale, Slide, Time),
# each with on/off, own Amount/Speed/seed, driven by master Enable (keyframe
# it for hits), Amount and Speed; Behaviour shapes the twitch envelope,
# Border controls slide edges, Freeze holds values, Twitch Only renders
# just the twitching frames. Time is approximated from the previous frame
# (AUREA has no random-access time), noted in the description.
TW_PARAMS = [
    F("enableAmt", "Enable (%)", 0, 100, 100, 1),
    F("amountAmt", "Amount (%)", 0, 200, 100, 1),
    F("speedAmt", "Speed (%)", 1, 400, 100, 1),
    E("behavior", "Behaviour", ["Sharp", "Ease In-Out", "Hold", "Decay"], 1),
    E("borderMode", "Border", ["Repeat", "Mirror", "Transparent",
                               "Black"], 1),
    F("chanceAmt", "Twitch Chance (%)", 0, 100, 62, 1),
    F("randomness", "Amount Randomness (%)", 0, 100, 55, 1),
    I("seed", "Random Seed", 0, 9999, 11),
    B("freezeTwitch", "Freeze Twitch", False),
    B("twitchOnly", "Twitch Only", False),
    PT("twCenter", "Centre", 0.5, 0.5),
    # Blur operator
    B("blurOn", "Blur Operator", True),
    F("blurAmt", "Blur Amount (%)", 0, 200, 70, 1),
    F("blurSpeed", "Blur Speed (%)", 1, 400, 100, 1),
    I("blurSeed", "Blur Seed", 0, 999, 1),
    E("blurType", "Blur Type", ["Zoom", "Directional", "Box"], 0),
    F("blurAspect", "Blur Aspect", 0.1, 4, 1, 0.01),
    F("blurThresh", "Blur Threshold (%)", 0, 100, 0, 1),
    # Color operator
    B("colorOn", "Color Operator", True),
    F("colorAmt", "Color Amount (%)", 0, 200, 80, 1),
    F("colorSpeed", "Color Speed (%)", 1, 400, 90, 1),
    I("colorSeed", "Color Seed", 0, 999, 2),
    E("colorMode", "Color Mode", ["Colorize", "Hue Jump", "Invert",
                                  "Channel Swap", "Random Color"], 4),
    COL("twitchColor", "Twitch Color", "#3CE7FF"),
    # Light operator
    B("lightOn", "Light Operator", True),
    F("lightAmt", "Light Amount (%)", 0, 200, 85, 1),
    F("lightSpeed", "Light Speed (%)", 1, 400, 110, 1),
    I("lightSeed", "Light Seed", 0, 999, 3),
    E("lightMode", "Light Mode", ["Brighter", "Darker", "Both"], 2),
    COL("lightColor", "Light Color", "#FFFFFF"),
    # Scale operator
    B("scaleOn", "Scale Operator", True),
    F("scaleAmt", "Scale Amount (%)", 0, 100, 16, 1),
    F("scaleSpeed", "Scale Speed (%)", 1, 400, 85, 1),
    I("scaleSeed", "Scale Seed", 0, 999, 4),
    E("scaleAnchor", "Scale Anchor", ["Centre", "Random", "Edges"], 1),
    F("scaleBlur", "Scale Motion Blur (%)", 0, 100, 50, 1),
    # Slide operator
    B("slideOn", "Slide Operator", True),
    F("slideAmt", "Slide Amount (px)", 0, 300, 42, 1),
    F("slideSpeed", "Slide Speed (%)", 1, 400, 95, 1),
    I("slideSeed", "Slide Seed", 0, 999, 5),
    E("slideTendency", "Slide Tendency", ["Any Direction", "Horizontal",
                                          "Vertical", "Diagonal"], 0),
    F("slideBlur", "Slide Motion Blur (%)", 0, 100, 55, 1),
    F("rgbSplit", "RGB Split (px)", 0, 120, 18, 1),
    # Time operator
    B("timeOn", "Time Operator", False),
    F("timeAmt", "Time Amount (%)", 0, 200, 100, 1),
    F("timeSpeed", "Time Speed (%)", 1, 400, 70, 1),
    I("timeSeed", "Time Seed", 0, 999, 6),
    E("timeMode", "Time Mode", ["Freeze", "Echo", "Stutter"], 1),
]
TW_GLSL = FINISH_GLSL + r"""
// One operator's twitch value at time t: events arrive on a seeded grid at
// rate events/sec, each event fires with probability = chance, carries a
// random signed magnitude, and is shaped by the Behaviour envelope over
// its duration. Returns signed value in about -1..1 (0 = no twitch).
float tw_event(float t, float rate, float opSeed, out float fired) {
    float dur = clamp(2.2 / max(rate, 0.2), 0.03, 0.45);
    float k = floor(t * rate + opSeed * 17.31);
    float phase = fract(t * rate + opSeed * 17.31) / max(rate * dur, 0.02);
    fired = 0.0;
    if (phase > 1.0) return 0.0;
    float hFire = fx_hash(vec2(k * 1.37 + opSeed * 91.7,
                               float(seed) * 3.1 + opSeed));
    float prob = clamp(chanceAmt / 100.0, 0.0, 1.0);
    if (hFire > prob) return 0.0;
    fired = 1.0;
    float hMag = fx_hash(vec2(k * 2.91 + opSeed * 47.3,
                              float(seed) + opSeed * 13.7));
    float hSign = fx_hash(vec2(k * 4.13 + opSeed * 29.9,
                               float(seed) * 7.7));
    float mag = mix(1.0, 0.25 + 0.75 * hMag, randomness / 100.0);
    float signv = hSign < 0.5 ? -1.0 : 1.0;
    int beh = int(floor(behavior + 0.5));
    float env;
    if (beh == 0) env = pow(1.0 - phase, 1.6);                    // sharp
    else if (beh == 1) env = sin(phase * 3.14159265);             // ease
    else if (beh == 2) env = smoothstep(0.0, 0.12, phase) *
                             (1.0 - smoothstep(0.8, 1.0, phase)); // hold
    else env = exp(-phase * 4.5) * (1.0 - phase * 0.4);          // decay
    env = pow(max(env, 0.0), 1.15);
    if (freezeTwitch > 0.5) env = 1.0;
    return signv * mag * env;
}
vec2 tw_border(vec2 uv, out float valid) {
    int bm = int(floor(borderMode + 0.5));
    valid = 1.0;
    if (bm == 0) return fract(uv);
    if (bm == 1) {
        vec2 m = mod(uv, 2.0);
        return mix(m, 2.0 - m, step(1.0, m));
    }
    valid = step(0.0, uv.x) * step(uv.x, 1.0) *
            step(0.0, uv.y) * step(uv.y, 1.0);
    return clamp(uv, vec2(0.0), vec2(1.0));
}
vec4 tw_sample(vec2 uv) {
    float valid;
    vec2 buv = tw_border(uv, valid);
    vec4 c = fx_src(buv);
    int bm = int(floor(borderMode + 0.5));
    if (bm == 2) c *= valid;
    if (bm == 3) c = mix(vec4(0.0, 0.0, 0.0, 1.0), c, valid);
    return c;
}
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_src(uv);
    float master = (enableAmt / 100.0) * (amountAmt / 100.0);
    if (master < 0.001) return vc_finish(src, uv, src, aurea_source);
    float t = aurea.time.x;
    float baseRate = 2.6 * (speedAmt / 100.0);
    float fBlur, fColor, fLight, fScale, fSlide, fTime;
    float vBlur = blurOn > 0.5 ? tw_event(t, baseRate * blurSpeed / 100.0,
                    blurSeed, fBlur) : 0.0;
    float vColor = colorOn > 0.5 ? tw_event(t, baseRate * colorSpeed / 100.0,
                    colorSeed, fColor) : 0.0;
    float vLight = lightOn > 0.5 ? tw_event(t, baseRate * lightSpeed / 100.0,
                    lightSeed, fLight) : 0.0;
    float vScale = scaleOn > 0.5 ? tw_event(t, baseRate * scaleSpeed / 100.0,
                    scaleSeed, fScale) : 0.0;
    float vSlide = slideOn > 0.5 ? tw_event(t, baseRate * slideSpeed / 100.0,
                    slideSeed, fSlide) : 0.0;
    float vTime = timeOn > 0.5 ? tw_event(t, baseRate * timeSpeed / 100.0,
                    timeSeed, fTime) : 0.0;
    float anyFire = max(max(fBlur, fColor),
                        max(max(fLight, fScale), max(fSlide, fTime)));
    // --- geometric operators first: scale + slide transform the sample uv
    vec2 px = fx_px(uv);
    vec2 centre = fx_px(twCenter);
    vec2 spx = px;
    float scaleJump = 0.0;
    if (abs(vScale) > 0.001) {
        int sa = int(floor(scaleAnchor + 0.5));
        vec2 anchor = centre;
        if (sa == 1) {
            float hk = floor(t * baseRate * scaleSpeed / 100.0);
            anchor = fx_px(vec2(fx_hash(vec2(hk, float(scaleSeed))),
                                fx_hash(vec2(float(scaleSeed), hk))));
        } else if (sa == 2) {
            anchor = vec2(px.x < centre.x ? 0.0 : aurea.region.z,
                          px.y < centre.y ? 0.0 : aurea.region.w);
        }
        scaleJump = vScale * (scaleAmt / 100.0) * master;
        spx = anchor + (px - anchor) / max(1.0 + scaleJump, 0.2);
    }
    vec2 slideVec = vec2(0.0);
    if (abs(vSlide) > 0.001) {
        float hk = floor(t * baseRate * slideSpeed / 100.0 +
                         slideSeed * 17.31);
        float ang = fx_hash(vec2(hk * 3.7, float(slideSeed))) * 6.2831;
        int tend = int(floor(slideTendency + 0.5));
        if (tend == 1) ang = fx_hash(vec2(hk, 1.0)) < 0.5 ? 0.0 : 3.1416;
        else if (tend == 2) ang = fx_hash(vec2(hk, 2.0)) < 0.5 ?
                                  1.5708 : 4.7124;
        else if (tend == 3) ang = floor(ang / 1.5708) * 1.5708 + 0.7854;
        slideVec = vec2(cos(ang), sin(ang)) * vSlide * slideAmt * master;
        spx -= slideVec;
    }
    vec2 suv = fx_uv(spx);
    // --- sampling with motion blur / blur operator / RGB split
    float blurMag = abs(vBlur) * (blurAmt / 100.0) * master;
    vec4 col;
    float motion = length(slideVec) * (slideBlur / 100.0) +
                   abs(scaleJump) * length(px - centre) *
                   (scaleBlur / 100.0);
    if (blurMag > 0.01 || motion > 1.5) {
        int bt = int(floor(blurType + 0.5));
        vec4 sum = vec4(0.0); float wsum = 0.0;
        for (int i = 0; i < 16; ++i) {
            float tt = (float(i) + 0.5) / 16.0 - 0.5;
            vec2 off = vec2(0.0);
            if (motion > 1.5) {
                off += slideVec * tt * (slideBlur / 100.0) * 1.6;
                off += (px - centre) * scaleJump * tt *
                       (scaleBlur / 100.0) * 1.6;
            }
            if (blurMag > 0.01) {
                float r = blurMag * 34.0;
                if (bt == 0) {  // zoom blur toward centre
                    off += (centre - px) * tt * blurMag * 0.22;
                } else if (bt == 1) {  // directional
                    off += vec2(r * blurAspect, r / max(blurAspect, 0.1)) *
                           tt * 1.4;
                } else {  // box/disc
                    float a = float(i) * 2.39996323;
                    off += vec2(cos(a) * blurAspect, sin(a)) * r *
                           sqrt(abs(tt) * 2.0);
                }
            }
            float w = 1.0 - abs(tt) * 0.7;
            sum += tw_sample(suv + fx_uv(off)) * w;
            wsum += w;
        }
        col = sum / max(wsum, 1e-5);
        if (blurThresh > 0.5) {
            float l = fx_luma(col.rgb);
            float keep = smoothstep(blurThresh / 100.0,
                                    blurThresh / 100.0 + 0.25, l);
            col = mix(tw_sample(suv), col, keep);
        }
    } else {
        col = tw_sample(suv);
    }
    float split = rgbSplit * abs(vSlide) * master +
                  rgbSplit * 0.35 * abs(vColor) * master;
    if (split > 0.5) {
        vec2 sdir = length(slideVec) > 0.1 ? normalize(slideVec)
                                           : vec2(1.0, 0.0);
        vec4 cr = tw_sample(suv + fx_uv(sdir * split));
        vec4 cb = tw_sample(suv - fx_uv(sdir * split));
        col = vec4(cr.r, col.g, cb.b, col.a);
    }
    // --- time operator from the previous frame
    if (abs(vTime) > 0.001) {
        vec4 hist = textureLod(aurea_history, uv, 0.0);
        int tm = int(floor(timeMode + 0.5));
        float k = clamp(abs(vTime) * (timeAmt / 100.0) * master, 0.0, 1.0);
        if (tm == 0) col = mix(col, hist, k);
        else if (tm == 1) col = mix(col, max(col, hist * 0.92), k * 0.8);
        else col = mix(col, hist, step(0.45, k) * 0.9);
    }
    // --- color + light operators
    if (abs(vColor) > 0.001) {
        float k = clamp(abs(vColor) * (colorAmt / 100.0) * master,
                        0.0, 1.0);
        vec4 st = fx_straight(col);
        int cm = int(floor(colorMode + 0.5));
        vec3 cc = st.rgb;
        if (cm == 0) {
            cc = fx_straight(twitchColor).rgb *
                 max(fx_luma(st.rgb), 0.04) * 1.7;
        } else if (cm == 1) {
            vec3 hsv = fx_rgb2hsv(max(st.rgb, vec3(0.0)));
            hsv.x = fract(hsv.x + vColor * 0.38);
            hsv.y = clamp(hsv.y * 1.5, 0.0, 1.0);
            cc = fx_hsv2rgb(hsv);
        } else if (cm == 2) {
            cc = vec3(1.0) - st.rgb;
        } else if (cm == 3) {
            cc = vColor > 0.0 ? st.rgb.gbr : st.rgb.brg;
        } else {
            float hk = floor(t * baseRate * colorSpeed / 100.0);
            vec3 rnd = fx_hsv2rgb(vec3(fx_hash(vec2(hk, float(colorSeed))),
                                       0.85, 1.0));
            cc = rnd * max(fx_luma(st.rgb), 0.05) * 1.8;
        }
        col = aurea_premultiply(vec4(mix(st.rgb, cc, k), st.a));
    }
    if (abs(vLight) > 0.001) {
        int lm = int(floor(lightMode + 0.5));
        float lv = vLight;
        if (lm == 0) lv = abs(vLight);
        else if (lm == 1) lv = -abs(vLight);
        float k = lv * (lightAmt / 100.0) * master;
        vec3 lc = fx_straight(lightColor).rgb;
        if (k > 0.0) col.rgb += lc * k * 0.85 * max(col.a, 0.35);
        else col.rgb *= max(1.0 + k * 0.9, 0.0);
    }
    if (twitchOnly > 0.5 && anyFire < 0.5) {
        col = vec4(0.0);
    }
    return vc_finish(col, uv, src, aurea_source);
}
"""
plugin("twitch", "Twitch",
       "Six seeded random operators (Blur, Color, Light, Scale, Slide with "
       "RGB split, Time) under master Enable/Amount/Speed, each with its "
       "own amount, speed and seed; Time is approximated from the previous "
       "frame (freeze/echo/stutter).",
       TW_PARAMS, [("main.frag", TW_GLSL, None, None)],
       [("Subtle Twitch", {"amountAmt": 45, "chanceAmt": 38,
                           "blurAmt": 40, "slideAmt": 16, "rgbSplit": 7,
                           "lightAmt": 45}),
        ("Heavy Glitch Hits", {"amountAmt": 175, "chanceAmt": 85,
                               "speedAmt": 150, "slideAmt": 95,
                               "rgbSplit": 55, "colorAmt": 140}),
        ("Light Flashes Only", {"blurOn": False, "colorOn": False,
                                "scaleOn": False, "slideOn": False,
                                "lightAmt": 160, "lightMode": 0,
                                "chanceAmt": 70}),
        ("Slide Jitter", {"blurOn": False, "colorOn": False,
                          "lightOn": False, "scaleOn": False,
                          "slideAmt": 80, "slideTendency": 1,
                          "rgbSplit": 40, "speedAmt": 160}),
        ("Color Chaos", {"colorAmt": 170, "colorMode": 4,
                         "chanceAmt": 80, "blurAmt": 30,
                         "slideAmt": 25}),
        ("Invert Hits", {"colorMode": 2, "colorAmt": 200,
                         "chanceAmt": 30, "behavior": 0,
                         "lightOn": False, "scaleOn": False}),
        ("Zoom Punches", {"scaleAmt": 34, "scaleAnchor": 0,
                          "blurType": 0, "blurAmt": 110,
                          "slideOn": False, "colorOn": False}),
        ("Time Stutter", {"timeOn": True, "timeMode": 2,
                          "timeAmt": 160, "chanceAmt": 75,
                          "blurOn": False, "slideAmt": 20}),
        ("Echo Trails", {"timeOn": True, "timeMode": 1, "timeAmt": 180,
                         "slideAmt": 55, "blurAmt": 50}),
        ("Slow Menacing", {"speedAmt": 42, "behavior": 3,
                           "amountAmt": 130, "chanceAmt": 55,
                           "lightMode": 1, "lightAmt": 120}),
        ("Machine Gun", {"speedAmt": 320, "chanceAmt": 90,
                         "amountAmt": 85, "behavior": 0,
                         "slideAmt": 30, "rgbSplit": 26}),
        ("Frozen Glitch", {"freezeTwitch": True, "amountAmt": 120,
                           "slideAmt": 60, "rgbSplit": 34,
                           "colorMode": 3}),
        ("Twitch Only Overlay", {"twitchOnly": True, "amountAmt": 150,
                                 "chanceAmt": 65, "colorAmt": 130,
                                 "lightAmt": 130})],
       margin=256, uses=["history"])

# ============================================================ OPTICAL FLARES
# Original: Position XY / Center Position, Brightness, Scale, Color,
# Rotation Offset, Flicker, obscuration by foreground layers, 2D / 3D /
# track-lights positioning, and a Flare Editor stacking elements (Glow,
# Glint/core, Streak, Rays, Halo/Hoop, Iris ghosts, Orbs, Lens Dirt...).
# Ghosts ride the optical axis through the centre. shader3d for light/null
# tracking through the scene camera.
OF_PARAMS = [
    E("positionMode", "Positioning Mode", ["2D Position",
                                           "Track Light / Null"], 0),
    PT("flarePos", "Position XY", 0.3, 0.3),
    PT("centerPos", "Center Position", 0.5, 0.5),
    LAY("lightLayer", "Light / Null Layer", ["light", "null"]),
    F("flareBrightness", "Brightness (%)", 0, 400, 100, 1),
    F("flareScale", "Scale (%)", 1, 400, 100, 1),
    COL("flareColor", "Color", "#FFFFFF"),
    ANG("rotationOffset", "Rotation Offset", 0),
    F("flickerAmt", "Flicker Amount (%)", 0, 100, 0, 1),
    F("flickerSpeed", "Flicker Speed", 0, 30, 8, 0.1),
    F("edgeFade", "Off-Screen Fade (px)", 0, 2000, 420, 1),
    LIMG("obscureLayer", "Obscuration Layer"),
    F("obscureAmt", "Obscuration (%)", 0, 100, 100, 1),
    F("glowBright", "Glow Brightness (%)", 0, 300, 95, 1),
    COL("glowColor", "Glow Color", "#FFD9A8"),
    F("glowSize", "Glow Size (px)", 10, 3000, 460, 1),
    F("coreBright", "Core Brightness (%)", 0, 400, 170, 1),
    COL("coreColor", "Core Color", "#FFFFFF"),
    F("coreSize", "Core Size (px)", 2, 600, 42, 1),
    B("streakOn", "Streak", True),
    F("streakBright", "Streak Brightness (%)", 0, 300, 75, 1),
    COL("streakColor", "Streak Color", "#7FB2FF"),
    F("streakLength", "Streak Length (px)", 10, 6000, 1700, 1),
    F("streakThick", "Streak Thickness (px)", 0.5, 120, 5, 0.1),
    ANG("streakAngle", "Streak Angle", 0),
    F("raysBright", "Rays Brightness (%)", 0, 300, 48, 1),
    COL("raysColor", "Rays Color", "#FFE2C2"),
    F("raysLength", "Rays Length (px)", 10, 3000, 560, 1),
    I("raysCount", "Rays Count", 2, 40, 12),
    F("raysSharp", "Rays Sharpness", 0.5, 12, 3.2, 0.1),
    F("haloBright", "Halo Brightness (%)", 0, 200, 16, 1),
    COL("haloColor", "Halo Color", "#BFD8FF"),
    F("haloRadius", "Halo Radius (px)", 10, 3000, 340, 1),
    F("haloWidth", "Halo Width (px)", 1, 400, 26, 1),
    B("ghostOn", "Iris Ghosts", True),
    F("ghostBright", "Ghost Brightness (%)", 0, 200, 34, 1),
    COL("ghostColor", "Ghost Color", "#8FB8FF"),
    I("ghostCount", "Ghost Count", 1, 16, 8),
    F("ghostSize", "Ghost Size (px)", 5, 800, 84, 1),
    F("ghostSpread", "Ghost Spread", 0.1, 4, 1.65, 0.01),
    I("ghostSides", "Ghost Aperture Sides", 3, 12, 6),
    F("ghostSoft", "Ghost Softness (%)", 0, 100, 32, 1),
    F("ghostChroma", "Ghost Chromatic (%)", 0, 100, 42, 1),
    F("orbBright", "Orb Brightness (%)", 0, 200, 20, 1),
    COL("orbColor", "Orb Color", "#C9A8FF"),
    F("orbSize", "Orb Size (px)", 10, 1500, 190, 1),
    F("orbPosition", "Orb Position", -3, 3, 1.85, 0.01),
    F("dirtAmt", "Lens Dirt (%)", 0, 100, 26, 1),
    F("dirtScale", "Dirt Scale (px)", 5, 500, 95, 1),
    E("renderMode", "Render", ["Composite", "Flare Only", "Screen"], 0),
    I("seed", "Random Seed", 0, 9999, 5),
    F("animSpeed", "Animation Speed", 0, 5, 1, 0.01),
]
OF_RENDER = r"""
float of_poly_dist(vec2 p, float r, float sides, float rot) {
    vec2 q = fx_rot(p, -rot);
    float seg = 6.2831853 / sides;
    float a = mod(atan(q.y, q.x), seg) - seg * 0.5;
    return length(q) * cos(a) - r * cos(seg * 0.5);
}
vec2 of_flare_px() {
    if (positionMode > 0.5 && aurea_layer_valid(lightLayer)) {
        vec3 lp = aurea_layer_position(lightLayer);
        vec3 cp = aurea_camera_position();
        vec3 fwd = normalize(aurea_camera_forward());
        vec3 up0 = vec3(0.0, -1.0, 0.0);
        vec3 right = normalize(cross(up0, fwd) + vec3(1e-5));
        vec3 up = cross(fwd, right);
        vec3 rel = lp - cp;
        float z = max(dot(rel, fwd), 1.0);
        float focal = aurea.region.w * 1.25;
        vec2 off = vec2(dot(rel, right), dot(rel, up)) / z * focal;
        return aurea.region.zw * 0.5 + off;
    }
    return fx_px(flarePos);
}
vec4 aurea_main(vec2 uv) {
    vec2 p = fx_px(uv);
    vec2 fp = of_flare_px();
    vec2 cp = fx_px(centerPos);
    float sc = flareScale / 100.0;
    float flick = 1.0 - (flickerAmt / 100.0) * 0.6 *
        (0.5 + 0.5 * sin(aurea.time.x * flickerSpeed * 6.2831 +
         fx_noise(vec2(aurea.time.x * flickerSpeed * 1.7,
                       float(seed))) * 16.0));
    float bright = (flareBrightness / 100.0) * flick;
    // Fade as the source leaves the frame; obscuration samples the
    // foreground matte around the source point.
    vec2 outside = max(-fp, fp - aurea.region.zw);
    float edge = 1.0 - smoothstep(0.0, max(edgeFade, 1.0),
                                  max(outside.x, outside.y));
    float obscure = 1.0;
    if (obscureLayer_connected) {
        vec2 fuv = aurea_layer_uv(fx_uv(fp));
        float a = 0.0;
        for (int i = 0; i < 9; ++i) {
            vec2 off = vec2(float(i % 3) - 1.0, float(i / 3) - 1.0) * 0.012;
            a += textureLod(obscureLayer, fuv + off, 0.0).a;
        }
        obscure = 1.0 - clamp(a / 9.0, 0.0, 1.0) * (obscureAmt / 100.0);
    }
    bright *= edge * obscure;
    vec2 d = p - fp;
    float dist = length(d);
    vec3 tint = fx_straight(flareColor).rgb;
    vec3 light = vec3(0.0);
    // Glow: two-lobe falloff (tight + veiling) so it reads as light in
    // glass, not a radial gradient disc.
    if (glowBright > 0.5) {
        float gs = max(glowSize * sc, 1.0);
        float g = exp(-pow(dist / (gs * 0.34), 1.7)) * 0.85 +
                  exp(-dist / (gs * 1.15)) * 0.4;
        light += fx_straight(glowColor).rgb * g *
                 (glowBright / 100.0) * 0.62;
    }
    // Hot core.
    {
        float cs = max(coreSize * sc, 0.5);
        float core = exp(-pow(dist / cs, 2.0)) +
                     0.35 * exp(-dist / (cs * 2.6));
        light += fx_straight(coreColor).rgb * core *
                 (coreBright / 100.0) * 0.8;
    }
    // Anamorphic streak: thin anisotropic gaussian, tapered ends, slight
    // breakup along its length.
    if (streakOn > 0.5) {
        vec2 sd = fx_rot(d, -(streakAngle + rotationOffset));
        float len = max(streakLength * sc, 1.0);
        float th = max(streakThick * sc, 0.3);
        float along = exp(-pow(sd.x / (len * 0.5), 2.4));
        float across = exp(-pow(sd.y / th, 2.0)) +
                       0.3 * exp(-pow(sd.y / (th * 3.2), 2.0));
        float breakup = 0.82 + 0.18 *
            fx_noise(vec2(sd.x / 140.0 + float(seed),
                          aurea.time.x * animSpeed * 0.7));
        light += fx_straight(streakColor).rgb * along * across *
                 breakup * (streakBright / 100.0) * 0.85;
    }
    // Starburst rays with per-ray random lengths.
    if (raysBright > 0.5) {
        float ang = atan(d.y, d.x) + rotationOffset;
        float n = float(int(clamp(raysCount, 2.0, 40.0)));
        float rayId = floor((ang / 6.2831853 + 0.5) * n);
        float rnd = 0.55 + 0.75 * fx_hash(vec2(rayId, float(seed)));
        float blade = pow(abs(cos(ang * n * 0.5)), raysSharp * 6.0);
        float rl = max(raysLength * sc * rnd, 1.0);
        float fall = exp(-dist / (rl * 0.42)) *
                     smoothstep(rl, rl * 0.25, dist);
        light += fx_straight(raysColor).rgb * blade * fall *
                 (raysBright / 100.0) * 0.75;
    }
    // Halo ring with chromatic fringe.
    if (haloBright > 0.5) {
        float hr = haloRadius * sc;
        float hw = max(haloWidth * sc, 0.5);
        float ring = exp(-pow((dist - hr) / hw, 2.0));
        vec3 hc = fx_straight(haloColor).rgb;
        float fringe = clamp((dist - hr) / hw, -1.0, 1.0);
        hc *= vec3(1.0 + fringe * 0.35, 1.0, 1.0 - fringe * 0.35);
        light += hc * ring * (haloBright / 100.0) * 0.7;
    }
    // Iris ghosts along the optical axis: centre + k*(centre - source),
    // polygonal aperture shape, bright rim, soft fill, chromatic rim,
    // per-ghost size/hue variation, weaker near the centre.
    if (ghostOn > 0.5) {
        vec2 axis = cp - fp;
        int n = int(clamp(ghostCount, 1.0, 16.0));
        float sides = float(int(clamp(ghostSides, 3.0, 12.0)));
        float soft = mix(2.0, 42.0, ghostSoft / 100.0);
        for (int i = 0; i < 16; ++i) {
            if (i >= n) break;
            float fi = float(i);
            float k = (fi + 0.5) / float(n) * ghostSpread * 1.35 - 0.18;
            vec2 gp = cp + axis * k;
            float hrnd = fx_hash(vec2(fi * 3.1, float(seed)));
            float gr = max(ghostSize * sc *
                           (0.45 + 1.15 * hrnd) *
                           (0.7 + 0.5 * abs(k)), 1.0);
            vec2 gd = p - gp;
            if (length(gd) > gr * 2.4) continue;
            float pd = of_poly_dist(gd, gr, sides,
                                    rotationOffset + hrnd * 0.8);
            float fill = smoothstep(soft, -soft, pd);
            float rim = exp(-pow(pd / max(soft * 0.55, 1.0), 2.0));
            vec3 gc = fx_straight(ghostColor).rgb;
            vec3 ghsv = fx_rgb2hsv(max(gc, vec3(0.0)));
            ghsv.x = fract(ghsv.x + (hrnd - 0.5) * 0.22);
            gc = fx_hsv2rgb(ghsv);
            float chroma = ghostChroma / 100.0;
            vec3 rimCol = gc * vec3(1.0 + chroma * 0.5, 1.0,
                                    1.0 + chroma * 0.9);
            float strength = (ghostBright / 100.0) *
                (0.35 + 0.65 * smoothstep(0.0, 0.55, abs(k))) /
                (1.0 + fi * 0.14);
            light += (gc * fill * 0.34 + rimCol * rim * 0.85) * strength;
        }
    }
    // Large soft orb on the axis.
    {
        vec2 op = cp + (cp - fp) * orbPosition;
        float od = length(p - op);
        float os = max(orbSize * sc, 1.0);
        float orb = exp(-pow(od / os, 2.0)) * 0.8 +
                    exp(-pow(abs(od - os * 0.82) / (os * 0.16), 2.0)) * 0.5;
        light += fx_straight(orbColor).rgb * orb *
                 (orbBright / 100.0) * 0.55;
    }
    // Lens dirt: cellular specks lit by the glow falloff.
    if (dirtAmt > 0.5) {
        vec2 dp = p / max(dirtScale, 1.0) + vec2(float(seed) * 5.3);
        vec2 id; float edgeD;
        float cd = fx_voronoi(dp, id, edgeD);
        float speck = smoothstep(0.42, 0.05, cd) *
                      step(0.45, fx_hash(id + float(seed)));
        float lit = exp(-dist / max(glowSize * sc * 0.9, 1.0));
        light += tint * speck * lit * (dirtAmt / 100.0) * 0.5;
    }
    light *= tint * bright;
    float alpha = clamp(fx_luma(light) * 1.15, 0.0, 1.0);
    return vec4(light, alpha);
}
"""
OF_MAIN = FINISH_GLSL + r"""
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_src(uv);
    vec4 light = textureLod(ofl, uv, 0.0);
    int rm = int(floor(renderMode + 0.5));
    vec4 col;
    if (rm == 1) col = vec4(light.rgb, light.a);
    else if (rm == 2) {
        vec3 scr = src.rgb + light.rgb - src.rgb * light.rgb;
        col = vec4(scr, max(src.a, light.a));
    } else {
        col = vec4(src.rgb + light.rgb, max(src.a, light.a));
    }
    return vc_finish(col, uv, src, ofl);
}
"""
plugin("optical-flares", "Optical Flares",
       "Lens flare from a 2D position or tracked light/null: glow, hot "
       "core, anamorphic streak, starburst rays, halo, polygonal iris "
       "ghosts on the optical axis, orb and lens dirt, with obscuration.",
       OF_PARAMS,
       [("pass1.frag", OF_RENDER, None, None),
        ("pass2.frag", OF_MAIN, None, {"ofl": "ofl"})],
       [("Anamorphic Blue", {"flarePos": [0.22, 0.42], "streakBright": 165,
                             "streakLength": 2600, "streakThick": 4,
                             "glowColor": "#9FC4FF", "raysBright": 14,
                             "ghostBright": 22}),
        ("Warm Sun", {"flarePos": [0.78, 0.2], "glowColor": "#FFC98A",
                      "glowSize": 720, "glowBright": 140,
                      "raysBright": 85, "raysLength": 820,
                      "streakBright": 26, "dirtAmt": 40}),
        ("Sci-Fi Ring", {"flarePos": [0.5, 0.42], "haloBright": 85,
                         "haloRadius": 430, "haloColor": "#7FE8FF",
                         "ghostBright": 55, "ghostSides": 8,
                         "streakColor": "#7FE8FF"}),
        ("Subtle Glint", {"flareBrightness": 55, "glowSize": 240,
                          "glowBright": 55, "coreSize": 22,
                          "streakBright": 40, "ghostBright": 12,
                          "raysBright": 22, "dirtAmt": 8}),
        ("Space Star", {"flarePos": [0.36, 0.34], "raysBright": 130,
                        "raysCount": 8, "raysLength": 980,
                        "raysSharp": 5, "glowColor": "#CFE4FF",
                        "streakBright": 18, "ghostBright": 18}),
        ("Vintage Lens", {"glowColor": "#FFB37A", "ghostBright": 62,
                          "ghostSize": 130, "ghostChroma": 75,
                          "haloBright": 34, "dirtAmt": 62,
                          "orbBright": 42, "flareColor": "#FFE8CF"}),
        ("Emerald Spark", {"glowColor": "#7AFFC9", "streakColor": "#3CFFA8",
                           "ghostColor": "#8AFFD9", "coreSize": 30,
                           "raysBright": 70, "flickerAmt": 18}),
        ("Red Alert", {"glowColor": "#FF5A4A", "streakColor": "#FF7A5A",
                       "ghostColor": "#FF9A8A", "flareBrightness": 130,
                       "flickerAmt": 32, "flickerSpeed": 3}),
        ("Clean Studio", {"dirtAmt": 0, "ghostBright": 16,
                          "haloBright": 8, "glowBright": 80,
                          "raysBright": 34, "streakBright": 45}),
        ("Dirty Night City", {"dirtAmt": 78, "dirtScale": 60,
                              "ghostBright": 48, "glowSize": 380,
                              "streakBright": 110,
                              "streakColor": "#FFD27A"}),
        ("Huge Backlight", {"flareBrightness": 190, "flareScale": 190,
                            "glowSize": 900, "orbBright": 55,
                            "haloBright": 40}),
        ("Flare Only Element", {"renderMode": 1, "flarePos": [0.5, 0.5],
                                "flareBrightness": 120}),
        ("Tracked Light", {"positionMode": 1, "flareBrightness": 115,
                           "streakBright": 95, "ghostBright": 40})],
       margin=1024, kind="shader3d", scene_depth="half")

# ============================================================ SHARED MATERIALS
# Procedural material library shared by Element 3D and Pro Shaders. The
# originals ship texture assets; here every material is own procedural
# maths (no assets), driven by two user colours.
MATERIALS = ["Polished Gold", "Chrome", "Brushed Steel", "Copper",
             "Car Paint", "Matte Plastic", "Rubber", "Glass", "Marble",
             "Wood", "Carbon Fiber", "Diamond Plate", "Neon", "Hologram",
             "Lava Rock", "Toon"]
MAT_GLSL = r"""
// Returns albedo; rough/metal/emissive via out params. p = object-space
// position in px, patScale in %. col1/col2 are the user colours.
vec3 vc_material(float matId, vec3 p, vec3 col1, vec3 col2, float patScale,
                 out float rough, out float metal, out vec3 emissive) {
    int m = int(floor(matId + 0.5));
    vec3 q = p * (patScale / 100.0) / 140.0;
    rough = 0.35; metal = 0.0; emissive = vec3(0.0);
    vec3 albedo = col1;
    if (m == 0) {          // polished gold
        albedo = mix(vec3(0.83, 0.55, 0.16), col1, 0.35);
        rough = 0.16; metal = 1.0;
    } else if (m == 1) {   // chrome
        albedo = mix(vec3(0.92), col1, 0.18);
        rough = 0.05; metal = 1.0;
    } else if (m == 2) {   // brushed steel: anisotropic streaks
        float streak = fx_noise(vec2(q.x * 2.0, q.y * 90.0));
        albedo = mix(vec3(0.55), col1, 0.3) * (0.82 + 0.36 * streak);
        rough = 0.32 + 0.25 * streak; metal = 1.0;
    } else if (m == 3) {   // copper
        albedo = mix(vec3(0.72, 0.35, 0.2), col1, 0.3);
        rough = 0.24; metal = 1.0;
    } else if (m == 4) {   // car paint: flake sparkle under clearcoat
        float flake = step(0.93, fx_hash(floor(q.xy * 160.0) +
                                          floor(q.z * 160.0)));
        albedo = col1 * (0.9 + 0.5 * flake);
        rough = 0.12; metal = 0.25;
    } else if (m == 5) {   // matte plastic
        albedo = col1; rough = 0.62; metal = 0.0;
    } else if (m == 6) {   // rubber
        albedo = mix(col1, vec3(0.03), 0.72);
        rough = 0.92; metal = 0.0;
    } else if (m == 7) {   // glass (fresnel handled by caller via metal<0)
        albedo = mix(vec3(0.9), col1, 0.4);
        rough = 0.06; metal = -1.0;
    } else if (m == 8) {   // marble: warped veins
        float vein = abs(sin((q.x * 2.2 + q.y * 0.7 +
                              fx_fbm(q.xy * 1.6, 4) * 7.0) * 3.1416));
        float v = pow(1.0 - vein, 6.0);
        albedo = mix(mix(vec3(0.92), col1, 0.25), col2, v * 0.85);
        rough = 0.22; metal = 0.05;
    } else if (m == 9) {   // wood: growth rings warped by noise
        float rings = sin((length(q.xy * vec2(1.0, 0.35)) * 9.0 +
                           fx_fbm(q.xy * 2.0, 3) * 4.0) * 3.1416);
        float g = rings * 0.5 + 0.5;
        albedo = mix(col2, col1, 0.35 + 0.65 * g);
        rough = 0.55; metal = 0.0;
    } else if (m == 10) {  // carbon fiber weave
        vec2 cell = floor(q.xy * 26.0);
        float weave = mod(cell.x + cell.y, 2.0);
        vec2 f = fract(q.xy * 26.0);
        float shade = weave < 0.5 ? sin(f.x * 3.1416) : sin(f.y * 3.1416);
        albedo = mix(vec3(0.02), mix(col1, vec3(0.16), 0.6),
                     0.25 + 0.75 * shade);
        rough = 0.28 + 0.3 * (1.0 - shade); metal = 0.35;
    } else if (m == 11) {  // diamond plate
        vec2 cell = floor(q.xy * 7.0);
        vec2 f = fract(q.xy * 7.0) - 0.5;
        float bar = smoothstep(0.34, 0.1, abs(f.x + f.y)) *
                    smoothstep(0.5, 0.18, length(f));
        albedo = mix(vec3(0.42), col1, 0.3) * (0.75 + 0.55 * bar);
        rough = 0.4 - 0.22 * bar; metal = 0.9;
    } else if (m == 12) {  // neon emissive
        albedo = col1 * 0.25; rough = 0.4;
        emissive = col1 * 2.6;
    } else if (m == 13) {  // hologram scanlines
        float scan = 0.55 + 0.45 * sin(q.y * 220.0 - aurea.time.x * 6.0);
        albedo = col1 * 0.3; rough = 0.3; metal = 0.1;
        emissive = col1 * scan * 1.5;
    } else if (m == 14) {  // lava rock: dark crust, glowing cracks
        float crust = fx_fbm(q.xy * 2.6 + q.z, 4);
        float crack = pow(1.0 - abs(crust * 2.0 - 1.0), 7.0);
        albedo = mix(vec3(0.05), col2, crust * 0.5);
        rough = 0.9;
        emissive = mix(vec3(0.9, 0.22, 0.0), col1, 0.35) * crack * 2.4;
    } else {               // toon: flat colour, caller quantises light
        albedo = col1; rough = 0.85; metal = -2.0;
    }
    return albedo;
}
vec3 vc_env(vec3 dir, float eType, float eRot, sampler2D envTex,
            bool envConnected) {
    if (envConnected) {
        vec3 d = fx_rot(dir.xy, -eRot).xyy;
        d = vec3(d.x, dir.y, d.y);
        vec2 euv = vec2(atan(d.z, d.x) / 6.2831853 + 0.5,
                        acos(clamp(d.y, -1.0, 1.0)) / 3.14159265);
        return textureLod(envTex, euv, 0.0).rgb;
    }
    int et = int(floor(eType + 0.5));
    float h = clamp(dir.y * 0.5 + 0.5, 0.0, 1.0);
    vec3 sky; vec3 ground; vec3 sunCol; vec3 sunDir;
    if (et == 0) {         // studio softboxes
        sky = vec3(0.75, 0.8, 0.88); ground = vec3(0.08, 0.08, 0.1);
        sunCol = vec3(2.6); sunDir = normalize(vec3(-0.5, 0.75, -0.45));
    } else if (et == 1) {  // sunset
        sky = vec3(0.32, 0.42, 0.72); ground = vec3(0.16, 0.07, 0.05);
        sunCol = vec3(3.2, 1.5, 0.65);
        sunDir = normalize(vec3(0.75, 0.16, -0.4));
    } else if (et == 2) {  // night city
        sky = vec3(0.03, 0.05, 0.11); ground = vec3(0.02);
        sunCol = vec3(0.7, 0.85, 1.3);
        sunDir = normalize(vec3(-0.3, 0.8, -0.5));
    } else {               // softbox strip
        sky = vec3(0.5); ground = vec3(0.05);
        sunCol = vec3(3.4); sunDir = normalize(vec3(0.0, 0.9, -0.44));
    }
    vec3 d = dir;
    d.xz = fx_rot(d.xz, -eRot);
    vec3 col = mix(ground, sky, pow(h, 1.4));
    float sun = pow(max(dot(d, sunDir), 0.0), 90.0);
    col += sunCol * sun;
    if (et == 2) {  // city light specks near horizon
        float speck = step(0.985, fx_hash(floor(vec2(
            atan(d.z, d.x) * 90.0, d.y * 160.0))));
        col += vec3(1.0, 0.75, 0.45) * speck *
               smoothstep(0.35, 0.02, abs(d.y));
    }
    if (et == 0 || et == 3) {  // softbox rectangles
        float box1 = smoothstep(0.55, 0.75, d.y) *
                     smoothstep(0.75, 0.35, abs(d.x + 0.35));
        col += vec3(1.5) * box1;
    }
    return col;
}
// GGX-ish specular + fresnel environment reflection for one surface point.
vec3 vc_shade(vec3 albedo, float rough, float metal, vec3 emissive,
              vec3 n, vec3 viewDir, vec3 keyDir, vec3 kCol, float kInt,
              float fInt, vec3 envRefl, float ao) {
    float ndv = clamp(dot(n, viewDir), 0.0, 1.0);
    vec3 f0 = mix(vec3(0.04), albedo, clamp(metal, 0.0, 1.0));
    vec3 fres = f0 + (1.0 - f0) * pow(1.0 - ndv, 5.0);
    vec3 hv = normalize(keyDir + viewDir);
    float ndh = clamp(dot(n, hv), 0.0, 1.0);
    float alpha = max(rough * rough, 0.004);
    float denom = ndh * ndh * (alpha * alpha - 1.0) + 1.0;
    float ggx = alpha * alpha / max(3.14159265 * denom * denom, 1e-6);
    float ndl = clamp(dot(n, keyDir), 0.0, 1.0);
    vec3 spec = ggx * fres * ndl * kCol * kInt * 0.28;
    vec3 diffuse = albedo * (1.0 - clamp(metal, 0.0, 1.0)) *
        (kCol * ndl * kInt + vec3(0.55, 0.65, 0.85) * fInt +
         vec3(0.16)) * ao;
    if (metal < -1.5) {  // toon: quantised diffuse bands
        float band = floor(ndl * 3.0 + 0.5) / 3.0;
        diffuse = albedo * (0.32 + 0.85 * band) * kCol *
                  (0.4 + kInt * 0.6) * ao;
        spec *= 0.15;
    }
    vec3 refl = envRefl * fres * (1.0 - rough * 0.72);
    if (metal < -0.5 && metal > -1.5) {  // glass: mostly reflection
        diffuse *= 0.12;
        refl *= 1.6;
    }
    return diffuse + spec + refl + emissive;
}
"""

# ============================================================ ELEMENT 3D
# Original: Scene Setup with imported OBJ/C4D models, extruded text/masks
# with bevels, material slots, 5 groups, particle replicator (grid/ring/
# sphere shapes, randomisation, animate-in), environment map, lights,
# shadows/AO, floor reflection, fog, render passes. AUREA cannot import
# models, so this is an honest approximation: raymarched extruded layer
# silhouette + procedural primitives, one replicator group, procedural
# materials. Stated in the description.
EL_PARAMS = [
    E("objType", "Object", ["Extruded Layer", "Sphere", "Box", "Torus",
                            "Cylinder", "Cone", "Capsule", "Octahedron",
                            "Star Prism", "Ring"], 0),
    LIMG("extrudeLayer", "Custom Text / Mask Layer"),
    F("extrudeDepth", "Extrusion Depth (px)", 2, 800, 90, 1),
    F("bevelSize", "Bevel Size (px)", 0, 120, 10, 0.5),
    E("bevelProfile", "Bevel Profile", ["Round", "Flat", "Step", "Cove"], 0),
    F("primSize", "Primitive Size (px)", 20, 2400, 340, 1),
    F("roundness", "Roundness (px)", 0, 300, 26, 1),
    F("thickness", "Thickness (px)", 4, 800, 95, 1),
    I("polySides", "Star Points", 3, 12, 5),
    F("starInner", "Star Inner Radius (%)", 5, 95, 52, 1),
    F("objScale", "Group Scale (%)", 1, 400, 100, 1),
    F("posX", "Position X (px)", -3000, 3000, 0, 1),
    F("posY", "Position Y (px)", -3000, 3000, 0, 1),
    F("posZ", "Position Z (px)", -3000, 3000, 0, 1),
    ANG("rotX", "Rotation X", -14),
    ANG("rotY", "Rotation Y", 26),
    ANG("rotZ", "Rotation Z", 0),
    F("spinY", "Spin Y (deg/s)", -360, 360, 0, 1),
    E("repShape", "Replicator Shape", ["None (Single)", "Grid", "Ring",
                                       "Sphere", "Line"], 0),
    I("repCount", "Particle Count", 1, 64, 12),
    F("repSize", "Replicator Size (px)", 40, 5000, 1050, 1),
    F("repRandom", "Random Position (%)", 0, 100, 0, 1),
    F("randRot", "Random Rotation (%)", 0, 100, 0, 1),
    F("randScale", "Random Scale (%)", 0, 100, 0, 1),
    I("randSeed", "Random Seed", 0, 9999, 4),
    F("waveAmp", "Wave Amplitude (px)", 0, 600, 0, 1),
    F("explodeAmt", "Explode (%)", 0, 300, 0, 1),
    F("buildIn", "Animate In (%)", 0, 100, 100, 1),
    F("buildSpread", "Animate Spread (%)", 0, 100, 55, 1),
    E("faceMaterial", "Face Material", MATERIALS, 0),
    COL("faceColor", "Face Color", "#D33A2C"),
    E("edgeMaterial", "Bevel / Edge Material", MATERIALS, 1),
    COL("edgeColor", "Edge Color", "#2A6BE0"),
    F("roughAdj", "Roughness (%)", 0, 300, 100, 1),
    F("bumpAmt", "Bump (%)", 0, 300, 80, 1),
    F("patternScale", "Pattern Scale (%)", 5, 600, 100, 1),
    F("emissionBoost", "Emission (%)", 0, 400, 100, 1),
    E("envType", "Environment", ["Studio", "Sunset", "Night City",
                                 "Softbox"], 0),
    LIMG("envLayer", "Environment Layer"),
    F("envBright", "Environment Brightness (%)", 0, 300, 105, 1),
    ANG("envRot", "Environment Rotation", 0),
    ANG("keyAz", "Key Light Azimuth", -40),
    ANG("keyEl", "Key Light Elevation", 42),
    COL("keyColor", "Key Light Color", "#FFF4E6"),
    F("keyInt", "Key Light Intensity (%)", 0, 300, 115, 1),
    B("shadowsOn", "Shadows", True),
    F("aoAmt", "Ambient Occlusion (%)", 0, 100, 55, 1),
    E("floorMode", "Floor", ["None", "Reflective", "Matte"], 0),
    F("floorY", "Floor Y (px)", -2000, 2000, 330, 1),
    COL("floorColor", "Floor Color", "#8C8C8C"),
    F("fogAmt", "Fog (%)", 0, 100, 0, 1),
    E("renderMode", "Render", ["Composite", "Object Only", "Normals",
                               "Depth"], 0),
    E("quality", "Quality", ["Draft", "Normal", "High"], 1),
]
EL_BLUR = r"""
vec4 aurea_main(vec2 uv) {
    // Blurred silhouette for the extrusion distance estimate.
    vec4 src = extrudeLayer_connected ?
        textureLod(extrudeLayer, aurea_layer_uv(uv), 0.0) : fx_src(uv);
    vec4 bl = fx_blur_src(uv, 14.0, 16);
    if (extrudeLayer_connected) {
        vec4 sum = vec4(0.0);
        for (int i = 0; i < 16; ++i) {
            float tt = (float(i) + 0.5) / 16.0;
            float a = float(i) * 2.39996323;
            vec2 off = fx_uv(vec2(cos(a), sin(a)) * 14.0 * sqrt(tt));
            sum += textureLod(extrudeLayer, aurea_layer_uv(uv + off), 0.0);
        }
        bl = sum / 16.0;
    }
    return vec4(src.rgb, bl.a);
}
"""
EL_RENDER = MAT_GLSL + r"""
mat3 el_rot() {
    float ax = rotX;
    float ay = rotY + spinY * aurea.time.x * 0.0174533;
    float az = rotZ;
    mat3 rx = mat3(1.0, 0.0, 0.0,
                   0.0, cos(ax), sin(ax),
                   0.0, -sin(ax), cos(ax));
    mat3 ry = mat3(cos(ay), 0.0, -sin(ay),
                   0.0, 1.0, 0.0,
                   sin(ay), 0.0, cos(ay));
    mat3 rz = mat3(cos(az), sin(az), 0.0,
                   -sin(az), cos(az), 0.0,
                   0.0, 0.0, 1.0);
    return rz * ry * rx;
}
vec3 el_center() {
    vec2 c = aurea_comp_px(vec2(0.5));
    return vec3(c.x + posX, c.y + posY, posZ);
}
float el_prim(vec3 p) {
    int ot = int(floor(objType + 0.5));
    float s = primSize * 0.5;
    if (ot == 1) return length(p) - s;
    if (ot == 2) {
        vec3 b = vec3(s, s * 0.72, s * 0.72) - roundness;
        vec3 d = abs(p) - b;
        return length(max(d, vec3(0.0))) + min(max(d.x, max(d.y, d.z)),
               0.0) - roundness;
    }
    if (ot == 3) {
        vec2 q = vec2(length(p.xz) - s, p.y);
        return length(q) - thickness * 0.5;
    }
    if (ot == 4) {
        vec2 d = vec2(length(p.xz) - s * 0.62, abs(p.y) - s);
        return length(max(d, vec2(0.0))) + min(max(d.x, d.y), 0.0);
    }
    if (ot == 5) {
        float h = s * 1.5;
        vec2 q = vec2(length(p.xz), p.y + h * 0.5);
        vec2 tip = vec2(0.0, h);
        vec2 e = tip - vec2(s * 0.75, 0.0);
        float t = clamp(dot(q - vec2(s * 0.75, 0.0), e) / dot(e, e),
                        0.0, 1.0);
        vec2 proj = vec2(s * 0.75, 0.0) + e * t;
        float d = length(q - proj);
        if (q.y < 0.0) d = max(d, -q.y);
        return (q.x < s * 0.75 * (1.0 - q.y / h) && q.y > 0.0 &&
                q.y < h) ? -d : d;
    }
    if (ot == 6) {
        vec3 q = p;
        q.y -= clamp(q.y, -s * 0.7, s * 0.7);
        return length(q) - s * 0.55;
    }
    if (ot == 7) {
        vec3 q = abs(p);
        return (q.x + q.y + q.z - s * 1.35) * 0.5773;
    }
    if (ot == 8) {  // star prism
        float sides = float(int(clamp(polySides, 3.0, 12.0)));
        float ang = atan(p.y, p.x);
        float seg = 6.2831853 / sides;
        float a = mod(ang, seg) - seg * 0.5;
        float rEdge = mix(s, s * starInner / 100.0,
                          abs(a) / (seg * 0.5));
        float d2 = length(p.xy) - rEdge;
        float dz = abs(p.z) - thickness * 0.5;
        vec2 w = vec2(d2, dz);
        return length(max(w, vec2(0.0))) + min(max(w.x, w.y), 0.0);
    }
    // ring: flat annulus
    float d2 = abs(length(p.xy) - s) - thickness * 0.32;
    float dz = abs(p.z) - thickness * 0.5;
    vec2 w = vec2(d2, dz);
    return length(max(w, vec2(0.0))) + min(max(w.x, w.y), 0.0);
}
float el_extrude(vec3 p, vec2 uvHint) {
    // Map object xy back to layer uv (object centred on the layer).
    vec2 luv = vec2(0.5) + p.xy / max(aurea.region.zw, vec2(1.0)) *
               (100.0 / max(objScale, 1.0));
    float a = textureLod(e3a, aurea_uv_from_layer(luv), 0.0).a;
    float d2 = (0.5 - a) * 90.0;
    float hd = extrudeDepth * 0.5;
    int bp = int(floor(bevelProfile + 0.5));
    float bev = bevelSize;
    float edgeT = clamp(-d2 / max(bev, 1.0), 0.0, 1.0);
    float prof;
    if (bp == 0) prof = sqrt(max(1.0 - pow(1.0 - edgeT, 2.0), 0.0));
    else if (bp == 1) prof = edgeT;
    else if (bp == 2) prof = floor(edgeT * 3.0 + 0.5) / 3.0;
    else prof = 1.0 - sqrt(max(1.0 - edgeT * edgeT, 0.0));
    float halfD = hd - bev * (1.0 - prof);
    vec2 w = vec2(d2 + bev * 0.55, abs(p.z) - halfD);
    return length(max(w, vec2(0.0))) + min(max(w.x, w.y), 0.0);
}
float el_single(vec3 p) {
    if (objType < 0.5) return el_extrude(p, vec2(0.0));
    return el_prim(p);
}
vec3 el_instance_offset(float i, float n, out float iScale) {
    int rs = int(floor(repShape + 0.5));
    iScale = 1.0;
    if (rs == 0 || n < 1.5) {
        float b = clamp(buildIn / 100.0, 0.0, 1.0);
        iScale = mix(0.001, 1.0, smoothstep(0.0, 0.35, b));
        return vec3(0.0);
    }
    vec3 off = vec3(0.0);
    float h1 = fx_hash(vec2(i * 3.17, float(randSeed)));
    float h2 = fx_hash(vec2(float(randSeed), i * 5.71));
    float h3 = fx_hash(vec2(i * 7.93, float(randSeed) * 2.0));
    if (rs == 1) {  // grid
        float cols = ceil(sqrt(n));
        float rows = ceil(n / cols);
        float cx = mod(i, cols);
        float cy = floor(i / cols);
        float cell = repSize / max(cols, 1.0);
        off = vec3((cx - (cols - 1.0) * 0.5) * cell,
                   (cy - (rows - 1.0) * 0.5) * cell, 0.0);
    } else if (rs == 2) {  // ring
        float ang = i / n * 6.2831853;
        off = vec3(cos(ang), sin(ang) * 0.62, sin(ang)) * repSize * 0.5;
    } else if (rs == 3) {  // sphere (fibonacci)
        float y = 1.0 - (i / max(n - 1.0, 1.0)) * 2.0;
        float r = sqrt(max(1.0 - y * y, 0.0));
        float th = i * 2.39996323;
        off = vec3(cos(th) * r, y, sin(th) * r) * repSize * 0.5;
    } else {  // line
        off = vec3((i / max(n - 1.0, 1.0) - 0.5) * repSize, 0.0, 0.0);
    }
    off += (vec3(h1, h2, h3) - 0.5) * repSize * 0.35 *
           (repRandom / 100.0);
    off.y += sin(aurea.time.x * 2.4 + i * 0.85) * waveAmp;
    vec3 dir = length(off) > 1.0 ? normalize(off)
                                 : vec3(h1 - 0.5, h2 - 0.5, h3 - 0.5);
    off += dir * (explodeAmt / 100.0) * repSize * 0.45;
    // Animate-in: instances scale up in seeded order.
    float order = mix(i / n, h1, buildSpread / 100.0);
    float b = clamp((buildIn / 100.0 - order * 0.72) / 0.28, 0.0, 1.0);
    iScale = mix(0.001, 1.0, b * b * (3.0 - 2.0 * b));
    iScale *= 1.0 + (h2 - 0.5) * (randScale / 100.0) * 1.4;
    return off;
}
float el_sdf(vec3 wp) {
    vec3 c = el_center();
    mat3 rot = el_rot();
    vec3 p = transpose(rot) * (wp - c) / max(objScale / 100.0, 0.01);
    int rs = int(floor(repShape + 0.5));
    if (rs == 0) return el_single(p) * (objScale / 100.0);
    float n = clamp(repCount, 1.0, 64.0);
    int count = int(n);
    float best = 1e7;
    for (int i = 0; i < 64; ++i) {
        if (i >= count) break;
        float iScale;
        vec3 off = el_instance_offset(float(i), n, iScale);
        vec3 lp = p - off;
        float bound = primSize * 1.35 * iScale + extrudeDepth;
        if (length(lp) - bound > best) continue;
        if (randRot > 0.5) {
            float ra = (fx_hash(vec2(float(i), float(randSeed))) - 0.5) *
                       (randRot / 100.0) * 6.2831 +
                       aurea.time.x * spinY * 0.0174533;
            lp.xz = fx_rot(lp.xz, ra);
            lp.xy = fx_rot(lp.xy, ra * 0.6);
        }
        float d = el_single(lp / max(iScale, 0.001)) * iScale;
        best = min(best, d);
    }
    return best * (objScale / 100.0);
}
vec3 el_normal(vec3 p) {
    float e = 1.6;
    vec2 k = vec2(1.0, -1.0);
    return normalize(k.xyy * el_sdf(p + k.xyy * e) +
                     k.yyx * el_sdf(p + k.yyx * e) +
                     k.yxy * el_sdf(p + k.yxy * e) +
                     k.xxx * el_sdf(p + k.xxx * e));
}
vec4 aurea_main(vec2 uv) {
    vec3 ro, rd;
    aurea_ray(uv, ro, rd);
    vec3 centre = el_center();
    float boundR = (repShape > 0.5 ? repSize * 0.85 : 0.0) +
                   primSize * 1.5 + extrudeDepth +
                   max(aurea.region.z, aurea.region.w) * 0.75;
    boundR *= max(objScale / 100.0, 0.05);
    vec3 oc = ro - centre;
    float bq = dot(oc, rd);
    float cq = dot(oc, oc) - boundR * boundR;
    float disc = bq * bq - cq;
    float t = 0.0;
    float tMax = 9000.0;
    bool mayHit = disc > 0.0;
    if (mayHit) {
        t = max(-bq - sqrt(disc), 0.0);
        tMax = -bq + sqrt(disc);
    }
    int q = int(floor(quality + 0.5));
    int steps = q == 0 ? 34 : (q == 1 ? 52 : 64);
    float hitT = -1.0;
    if (mayHit) {
        for (int i = 0; i < 64; ++i) {
            if (i >= steps || t > tMax) break;
            vec3 p = ro + rd * t;
            float d = el_sdf(p);
            if (d < max(0.6, t * 0.0006)) { hitT = t; break; }
            t += max(d * 0.82, 0.7);
        }
    }
    vec3 keyDir = normalize(vec3(sin(keyAz) * cos(keyEl), -sin(keyEl),
                                 -cos(keyAz) * cos(keyEl)));
    vec3 keyCol = fx_straight(keyColor).rgb;
    vec4 outc = vec4(0.0);
    float depth = 1.0;
    if (hitT > 0.0) {
        vec3 p = ro + rd * hitT;
        vec3 n = el_normal(p);
        depth = clamp(hitT / 6000.0, 0.0, 1.0);
        mat3 rot = el_rot();
        vec3 lp = transpose(rot) * (p - centre) /
                  max(objScale / 100.0, 0.01);
        vec3 ln = transpose(rot) * n;
        // Face vs bevel/edge material by local normal.
        float edgeW = objType < 0.5 ?
            smoothstep(0.92, 0.55, abs(ln.z)) :
            smoothstep(0.75, 0.35, abs(ln.z)) * 0.6;
        float rough, metal; vec3 emissive;
        vec3 albF = vc_material(faceMaterial, lp,
                                fx_straight(faceColor).rgb,
                                fx_straight(edgeColor).rgb,
                                patternScale, rough, metal, emissive);
        float roughE, metalE; vec3 emissiveE;
        vec3 albE = vc_material(edgeMaterial, lp,
                                fx_straight(edgeColor).rgb,
                                fx_straight(edgeColor).rgb,
                                patternScale, roughE, metalE, emissiveE);
        vec3 albedo = mix(albF, albE, edgeW);
        rough = mix(rough, roughE, edgeW) * (roughAdj / 100.0);
        metal = mix(metal, metalE, edgeW);
        emissive = mix(emissive, emissiveE, edgeW) *
                   (emissionBoost / 100.0);
        // Procedural bump perturbs the normal.
        if (bumpAmt > 0.5) {
            float bn = fx_fbm(lp.xy / 46.0 * (patternScale / 100.0), 3);
            n = normalize(n + (bn - 0.5) * (bumpAmt / 100.0) * 0.22 *
                          vec3(1.0, 1.0, 0.4));
        }
        float ao = 1.0;
        if (aoAmt > 0.5) {
            float occ = 0.0;
            for (int i = 1; i <= 4; ++i) {
                float h = float(i) * 14.0;
                occ += clamp(h - el_sdf(p + n * h), 0.0, h) / h;
            }
            ao = 1.0 - clamp(occ * 0.32, 0.0, 1.0) * (aoAmt / 100.0);
        }
        float shadow = 1.0;
        if (shadowsOn > 0.5) {
            float res = 1.0;
            float st = 8.0;
            for (int i = 0; i < 12; ++i) {
                float d = el_sdf(p + keyDir * st);
                res = min(res, 27.0 * d / st);
                st += clamp(d, 6.0, 90.0);
                if (st > 1400.0) break;
            }
            shadow = clamp(res, 0.12, 1.0);
        }
        vec3 reflDir = reflect(rd, n);
        vec3 env = vc_env(reflDir, envType, envRot, envLayer,
                          envLayer_connected) * (envBright / 100.0);
        vec3 col = vc_shade(albedo, clamp(rough, 0.02, 1.0), metal,
                            emissive, n, -rd, keyDir,
                            keyCol * shadow, keyInt / 100.0,
                            0.32, env, ao);
        if (fogAmt > 0.5) {
            float f = 1.0 - exp(-hitT / 3200.0 * (fogAmt / 100.0) * 2.2);
            col = mix(col, vec3(0.6, 0.65, 0.72), clamp(f, 0.0, 1.0));
        }
        outc = vec4(col, 1.0);
    }
    // Floor catcher with soft shadow from the object bounds.
    int fm = int(floor(floorMode + 0.5));
    if (fm > 0 && abs(rd.y) > 1e-5) {
        float fy = centre.y + floorY;
        float tf = (fy - ro.y) / rd.y;
        if (tf > 0.0 && (hitT < 0.0 || tf < hitT)) {
            vec3 fp = ro + rd * tf;
            vec3 fn = vec3(0.0, rd.y > 0.0 ? -1.0 : 1.0, 0.0);
            vec3 env = vc_env(reflect(rd, fn), envType, envRot, envLayer,
                              envLayer_connected) * (envBright / 100.0);
            vec3 fcol = fx_straight(floorColor).rgb * 0.35 +
                        env * (fm == 1 ? 0.5 : 0.12);
            if (shadowsOn > 0.5) {
                float res = 1.0;
                float st = 10.0;
                for (int i = 0; i < 10; ++i) {
                    float d = el_sdf(fp + keyDir * st + vec3(0.0, -2.0, 0.0));
                    res = min(res, 33.0 * d / st);
                    st += clamp(d, 8.0, 120.0);
                    if (st > 1600.0) break;
                }
                fcol *= mix(0.35, 1.0, clamp(res, 0.0, 1.0));
            }
            float fade = smoothstep(4200.0, 900.0, length(fp.xz - centre.xz));
            outc = vec4(fcol, fade * 0.96);
            depth = clamp(tf / 6000.0, 0.0, 1.0);
        }
    }
    int rm = int(floor(renderMode + 0.5));
    if (rm == 2 && hitT > 0.0) {
        vec3 n = el_normal(ro + rd * hitT);
        outc = vec4(n * 0.5 + 0.5, 1.0);
    } else if (rm == 3) {
        outc = vec4(vec3(1.0 - depth) * step(0.001, outc.a), outc.a);
    }
    return outc;
}
"""
EL_MAIN = FINISH_GLSL + r"""
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_src(uv);
    vec4 obj = textureLod(e3r, uv, 0.0);
    int rm = int(floor(renderMode + 0.5));
    vec4 col;
    if (rm == 1 || rm >= 2) {
        col = aurea_premultiply(vec4(obj.rgb, obj.a));
    } else {
        col = vec4(src.rgb * (1.0 - obj.a) + obj.rgb * obj.a,
                   max(src.a, obj.a));
    }
    return vc_finish(col, uv, src, e3r);
}
"""
plugin("element-3d", "Element 3D",
       "Approximation (no model import or assets): raymarched extruded "
       "text/mask layer with bevel profiles or procedural primitives, a "
       "replicator (grid/ring/sphere/line) with animate-in, procedural "
       "materials, environment lighting, shadows, AO and floor catcher.",
       EL_PARAMS,
       [("pass1.frag", EL_BLUR, 0.5, None),
        ("pass2.frag", EL_RENDER, None, {"e3a": "e3a"}),
        ("pass3.frag", EL_MAIN, None, {"e3r": "e3r"})],
       [("Gold Logo", {"faceMaterial": 0, "edgeMaterial": 0,
                       "extrudeDepth": 110, "bevelSize": 14,
                       "rotY": 18, "floorMode": 1, "floorY": 380}),
        ("Chrome Text", {"faceMaterial": 1, "edgeMaterial": 1,
                         "envType": 3, "rotY": -22, "roughAdj": 70}),
        ("Car Paint Chrome Bevel", {"faceMaterial": 4,
                                    "faceColor": "#B01020",
                                    "edgeMaterial": 1, "bevelSize": 16,
                                    "envType": 1}),
        ("Glass Shapes", {"objType": 1, "faceMaterial": 7,
                          "edgeMaterial": 7, "faceColor": "#BFE4FF",
                          "repShape": 2, "repCount": 9, "primSize": 190,
                          "spinY": 14}),
        ("Chrome Sphere Ring", {"objType": 1, "faceMaterial": 1,
                                "edgeMaterial": 1, "repShape": 2,
                                "repCount": 14, "primSize": 150,
                                "spinY": 22, "envType": 2}),
        ("Cube Wall Wave", {"objType": 2, "faceMaterial": 5,
                            "faceColor": "#3A6BD8", "edgeMaterial": 5,
                            "edgeColor": "#3A6BD8", "repShape": 1,
                            "repCount": 36, "primSize": 170,
                            "waveAmp": 60, "rotX": -8, "rotY": 12}),
        ("Brushed Gears", {"objType": 8, "polySides": 9,
                           "faceMaterial": 2, "edgeMaterial": 2,
                           "primSize": 520, "thickness": 80,
                           "spinY": 10}),
        ("Neon Torus Spiral", {"objType": 3, "faceMaterial": 12,
                               "faceColor": "#19E3FF", "edgeMaterial": 12,
                               "edgeColor": "#19E3FF", "repShape": 2,
                               "repCount": 7, "primSize": 300,
                               "thickness": 42, "emissionBoost": 160}),
        ("Hologram Icosahedron", {"objType": 7, "faceMaterial": 13,
                                  "faceColor": "#3CE7FF",
                                  "edgeMaterial": 13,
                                  "edgeColor": "#3CE7FF",
                                  "primSize": 560, "spinY": 26}),
        ("Marble On Floor", {"objType": 1, "faceMaterial": 8,
                             "edgeMaterial": 8, "primSize": 480,
                             "floorMode": 1, "floorY": 300,
                             "envType": 1}),
        ("Sphere Build In", {"objType": 1, "faceMaterial": 4,
                             "faceColor": "#E86A10", "edgeMaterial": 4,
                             "edgeColor": "#E86A10", "repShape": 3,
                             "repCount": 26, "primSize": 130,
                             "buildIn": 72, "spinY": 16}),
        ("Exploding Grid", {"objType": 2, "faceMaterial": 10,
                            "edgeMaterial": 10, "repShape": 1,
                            "repCount": 25, "primSize": 180,
                            "explodeAmt": 85, "randRot": 65,
                            "repRandom": 30}),
        ("Lava Rock", {"objType": 7, "faceMaterial": 14,
                       "edgeMaterial": 14, "primSize": 620,
                       "bumpAmt": 220, "envType": 2, "spinY": 8})],
       margin=512, kind="shader3d", scene_depth="half")

# ============================================================ PRO SHADERS
# Original: a library of 200+ seamless material textures for Element 3D
# (glass, metal, plastic, marble...). No asset library exists in AUREA, so
# this is an honest procedural approximation: the material set is generated
# in-shader and applied to the layer as a beveled, lit plate (the way the
# materials are previewed on extruded text), with environment reflection,
# AO and drop shadow. Stated in the description.
PS_PARAMS = [
    E("material", "Material", MATERIALS, 0),
    COL("color1", "Color", "#D33A2C"),
    COL("color2", "Color 2", "#242424"),
    E("edgeMaterial", "Bevel Material", MATERIALS, 1),
    COL("edgeColor", "Bevel Color", "#2A6BE0"),
    E("bevelStyle", "Bevel Style", ["Round", "Flat", "Step", "Cove",
                                    "Pillow"], 0),
    F("bevelWidth", "Bevel Width (px)", 1, 300, 42, 1),
    F("bevelHeight", "Bevel Height (%)", 0, 300, 110, 1),
    F("faceBulge", "Face Bulge (%)", 0, 200, 22, 1),
    F("edgeSmooth", "Edge Smooth (px)", 0, 60, 6, 0.5),
    F("patternScale", "Pattern Scale (%)", 5, 600, 100, 1),
    ANG("patternRot", "Pattern Rotation", 0),
    F("roughAdj", "Roughness (%)", 0, 300, 100, 1),
    F("metalAdj", "Metalness (%)", 0, 200, 100, 1),
    F("bumpAmt", "Bump (%)", 0, 300, 85, 1),
    F("emissionBoost", "Emission (%)", 0, 400, 100, 1),
    B("faceFromLayer", "Face Color From Layer", False),
    LIMG("texLayer", "Texture Layer"),
    F("texAmount", "Texture Amount (%)", 0, 100, 65, 1),
    E("envType", "Environment", ["Studio", "Sunset", "Night City",
                                 "Softbox"], 0),
    LIMG("envLayer", "Environment Layer"),
    F("envBright", "Environment Brightness (%)", 0, 300, 110, 1),
    ANG("envRot", "Environment Rotation", 0),
    ANG("keyAz", "Key Light Azimuth", -40),
    ANG("keyEl", "Key Light Elevation", 46),
    COL("keyColor", "Key Light Color", "#FFF4E6"),
    F("keyInt", "Key Light Intensity (%)", 0, 300, 115, 1),
    F("fillInt", "Fill Intensity (%)", 0, 200, 34, 1),
    F("aoAmt", "Ambient Occlusion (%)", 0, 100, 48, 1),
    F("aoRadius", "AO Radius (px)", 1, 200, 36, 1),
    F("shadowOpacity", "Drop Shadow (%)", 0, 100, 55, 1),
    F("shadowDist", "Shadow Distance (px)", 0, 300, 26, 1),
    ANG("shadowAngle", "Shadow Angle", 135),
    F("shadowSoft", "Shadow Softness (px)", 0, 200, 34, 1),
    COL("shadowColor", "Shadow Color", "#000000"),
    F("refractAmt", "Glass Refraction (%)", 0, 100, 45, 1),
    F("clearcoatAmt", "Clearcoat (%)", 0, 200, 35, 1),
    F("fresnelAmt", "Fresnel Reflection (%)", 0, 200, 100, 1),
    F("scratchAmt", "Scratches / Wear (%)", 0, 100, 0, 1),
    F("patinaAmt", "Patina / Oxidation (%)", 0, 100, 0, 1),
    E("renderMode", "Render", ["Composite", "Material Only", "Normals"], 0),
]
PS_BLUR = r"""
vec4 aurea_main(vec2 uv) {
    // Blurred colour+alpha: bevel height field, AO and shadow source.
    vec4 sum = vec4(0.0); float wsum = 0.0;
    float r = max(aoRadius, bevelWidth * 0.8);
    for (int i = 0; i < 20; ++i) {
        float tt = (float(i) + 0.5) / 20.0;
        float a = float(i) * 2.39996323;
        float w = exp(-2.0 * tt);
        sum += fx_src(uv + fx_uv(vec2(cos(a), sin(a)) * r * sqrt(tt))) * w;
        wsum += w;
    }
    return sum / max(wsum, 1e-5);
}
"""
PS_MAIN = MAT_GLSL + FINISH_GLSL + r"""
float ps_height(float a) {
    int bs = int(floor(bevelStyle + 0.5));
    float t = clamp(a, 0.0, 1.0);
    if (bs == 0) return sqrt(max(1.0 - pow(1.0 - t, 2.0), 0.0));
    if (bs == 1) return t;
    if (bs == 2) return floor(t * 4.0 + 0.5) / 4.0;
    if (bs == 3) return 1.0 - sqrt(max(1.0 - t * t, 0.0));
    return sin(t * 1.5708);
}
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_src(uv);
    vec4 blur = textureLod(psb, uv, 0.0);
    vec2 px = fx_px(uv);
    float e = max(edgeSmooth, 1.0);
    vec2 ex = fx_uv(vec2(e, 0.0)); vec2 ey = fx_uv(vec2(0.0, e));
    float aR = textureLod(psb, uv + ex, 0.0).a;
    float aL = textureLod(psb, uv - ex, 0.0).a;
    float aD = textureLod(psb, uv + ey, 0.0).a;
    float aU = textureLod(psb, uv - ey, 0.0).a;
    float hC = ps_height(clamp(blur.a * (46.0 / max(bevelWidth, 2.0)) *
                               2.2, 0.0, 1.0));
    vec2 grad = vec2(ps_height(clamp(aR * 2.2 * 46.0 /
                                     max(bevelWidth, 2.0), 0.0, 1.0)) -
                     ps_height(clamp(aL * 2.2 * 46.0 /
                                     max(bevelWidth, 2.0), 0.0, 1.0)),
                     ps_height(clamp(aD * 2.2 * 46.0 /
                                     max(bevelWidth, 2.0), 0.0, 1.0)) -
                     ps_height(clamp(aU * 2.2 * 46.0 /
                                     max(bevelWidth, 2.0), 0.0, 1.0)))
                / (2.0 * e);
    // Face bulge: gentle dome across the flat face.
    vec2 centred = (uv - 0.5) * aurea.region.zw;
    grad += centred / max(aurea.region.zw, vec2(1.0)) *
            (faceBulge / 100.0) * 0.012 * blur.a;
    vec3 n = normalize(vec3(-grad * bevelHeight * 9.0, 1.0));
    if (bumpAmt > 0.5) {
        vec2 bp = fx_rot(px, -patternRot) / 40.0 * (patternScale / 100.0);
        float bn = fx_fbm(bp, 3);
        n = normalize(n + vec3(bn - 0.5, fx_fbm(bp + 31.0, 3) - 0.5, 0.0) *
                      (bumpAmt / 100.0) * 0.35);
    }
    vec3 viewDir = vec3(0.0, 0.0, 1.0);
    vec3 keyDir = normalize(vec3(sin(keyAz) * cos(keyEl), -sin(keyEl),
                                 cos(keyAz) * cos(keyEl)));
    vec3 patP = vec3(fx_rot(px, -patternRot), hC * 60.0);
    float rough, metal; vec3 emissive;
    vec3 c1 = faceFromLayer > 0.5 ? fx_straight(src).rgb
                                  : fx_straight(color1).rgb;
    vec3 albedo = vc_material(material, patP, c1,
                              fx_straight(color2).rgb, patternScale,
                              rough, metal, emissive);
    float roughE, metalE; vec3 emissiveE;
    vec3 albE = vc_material(edgeMaterial, patP,
                            fx_straight(edgeColor).rgb,
                            fx_straight(color2).rgb, patternScale,
                            roughE, metalE, emissiveE);
    float edgeW = smoothstep(0.97, 0.72, blur.a) *
                  smoothstep(0.02, 0.2, src.a + blur.a * 0.5);
    albedo = mix(albedo, albE, edgeW);
    rough = mix(rough, roughE, edgeW) * (roughAdj / 100.0);
    metal = mix(metal, metalE, edgeW);
    if (metal >= 0.0) metal *= metalAdj / 100.0;
    emissive = mix(emissive, emissiveE, edgeW) * (emissionBoost / 100.0);
    if (texLayer_connected) {
        vec4 tx = textureLod(texLayer, aurea_layer_uv(uv), 0.0);
        albedo = mix(albedo, fx_straight(tx).rgb,
                     (texAmount / 100.0) * tx.a);
    }
    float ao = 1.0 - (aoAmt / 100.0) *
               clamp((1.0 - blur.a) * smoothstep(0.0, 0.35, src.a) * 1.6,
                     0.0, 0.85);
    if (scratchAmt > 0.5) {
        float scr = step(0.97, fx_hash(vec2(floor(px.x * 0.7 + px.y * 2.3),
                                            floor(px.y / 26.0))));
        albedo = mix(albedo, vec3(0.75), scr * (scratchAmt / 100.0) * 0.7);
        rough = mix(rough, 0.75, scr * (scratchAmt / 100.0));
    }
    if (patinaAmt > 0.5) {
        float pat = smoothstep(0.45, 0.8,
                               fx_fbm(px / 130.0 * (patternScale / 100.0), 4));
        albedo = mix(albedo, fx_straight(color2).rgb,
                     pat * (patinaAmt / 100.0) * 0.8);
        rough = mix(rough, 0.9, pat * (patinaAmt / 100.0));
    }
    vec3 env = vc_env(reflect(-viewDir, n), envType, envRot, envLayer,
                      envLayer_connected) * (envBright / 100.0) *
               (fresnelAmt / 100.0) * (0.65 + clearcoatAmt / 100.0 * 0.6);
    vec3 col = vc_shade(albedo, clamp(rough, 0.02, 1.0), metal, emissive,
                        n, viewDir, keyDir, fx_straight(keyColor).rgb,
                        keyInt / 100.0, fillInt / 100.0, env, ao);
    float alpha = clamp(src.a + blur.a * 0.35, 0.0, 1.0);
    if (metal < -0.5 && metal > -1.5) {  // glass: refract the backdrop
        vec2 ruv = uv + n.xy * (refractAmt / 100.0) * 0.045;
        vec3 behind = fx_straight(fx_src(ruv)).rgb;
        col = mix(behind * 0.85, col, 0.55);
        alpha = clamp(alpha * 0.92, 0.0, 1.0);
    }
    // Drop shadow from the blurred matte, offset along the shadow angle.
    vec2 shOff = fx_dir(shadowAngle) * shadowDist;
    float shA = textureLod(psb, uv - fx_uv(shOff), 0.0).a;
    float shBlur = textureLod(psb, uv - fx_uv(shOff) +
                     fx_uv(vec2(shadowSoft * 0.4, 0.0)), 0.0).a;
    float shadow = clamp(mix(shA, shBlur, 0.5), 0.0, 1.0) *
                   (shadowOpacity / 100.0) * (1.0 - alpha);
    vec3 shCol = fx_straight(shadowColor).rgb;
    int rm = int(floor(renderMode + 0.5));
    vec4 outc;
    if (rm == 2) {
        outc = aurea_premultiply(vec4(n * 0.5 + 0.5, alpha));
    } else if (rm == 1) {
        outc = vec4(col * alpha + shCol * shadow,
                    clamp(alpha + shadow, 0.0, 1.0));
    } else {
        vec3 base = fx_straight(src).rgb * (1.0 - alpha) +
                    shCol * shadow;
        outc = vec4(base + col * alpha,
                    clamp(max(src.a, alpha + shadow), 0.0, 1.0));
    }
    return vc_finish(outc, uv, src, psb);
}
"""
plugin("pro-shaders", "Pro Shaders",
       "Approximation (no texture asset library): 16 procedural materials "
       "(gold, chrome, glass, marble, wood, carbon, neon...) applied to "
       "the layer as a beveled, environment-lit plate with a separate "
       "bevel material, AO, drop shadow and glass refraction.",
       PS_PARAMS,
       [("pass1.frag", PS_BLUR, 0.5, None),
        ("pass2.frag", PS_MAIN, None, {"psb": "psb"})],
       [("Polished Gold Plate", {"material": 0, "edgeMaterial": 0,
                                 "bevelWidth": 54, "envType": 0}),
        ("Chrome Horizon", {"material": 1, "edgeMaterial": 1,
                            "envType": 1, "roughAdj": 65}),
        ("Brushed Steel", {"material": 2, "edgeMaterial": 2,
                           "patternScale": 150, "bumpAmt": 60}),
        ("Carbon Fiber Badge", {"material": 10, "edgeMaterial": 1,
                                "patternScale": 130, "bevelStyle": 4}),
        ("Glass Emboss", {"material": 7, "edgeMaterial": 7,
                          "color1": "#BFE4FF", "refractAmt": 70,
                          "bevelWidth": 60}),
        ("Red Car Paint", {"material": 4, "color1": "#B01020",
                           "edgeMaterial": 1, "envType": 1}),
        ("Neon Tube", {"material": 12, "color1": "#19E3FF",
                       "edgeMaterial": 12, "edgeColor": "#19E3FF",
                       "emissionBoost": 170, "bevelStyle": 4}),
        ("Carved Marble", {"material": 8, "edgeMaterial": 8,
                           "patternScale": 80, "bevelStyle": 3}),
        ("Carved Wood", {"material": 9, "color1": "#9A6228",
                         "color2": "#4A2C10", "edgeMaterial": 9,
                         "edgeColor": "#7A4C1E", "patternScale": 90}),
        ("Gold Foil Stamp", {"material": 0, "edgeMaterial": 0,
                             "bevelWidth": 22, "bevelHeight": 60,
                             "bumpAmt": 160, "shadowDist": 10}),
        ("Diamond Plate", {"material": 11, "edgeMaterial": 2,
                           "patternScale": 120}),
        ("Toon Badge", {"material": 15, "color1": "#FFC21E",
                        "edgeMaterial": 15, "edgeColor": "#E86A10",
                        "bevelStyle": 4, "shadowOpacity": 70}),
        ("Lava Rock Plate", {"material": 14, "edgeMaterial": 14,
                             "bumpAmt": 220, "envType": 2,
                             "emissionBoost": 140})],
       margin=256)

# ==================================================================== WRITE
def write_plugin(p):
    folder = OUT / p["slug"]
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.iterdir():
        if old.is_file():
            old.unlink()
    params = p["params"]
    assert 50 <= len(params) <= 65, (p["slug"], len(params))
    ids = [x["id"] for x in params]
    assert len(set(ids)) == len(ids), p["slug"]
    for x in params:
        assert len(x["id"]) <= 32 and "__" not in x["id"], x["id"]
        assert x["id"] not in ("distance", "smooth", "texture", "filter",
                               "sample", "input", "output", "time", "color")
        assert len(x["label"]) <= 48, x["label"]
    passes = []
    all_glsl = ""
    for i, (fname, glsl, scale, inputs) in enumerate(p["passes"]):
        (folder / fname).write_text(SHARED + "\n" + glsl.strip() + "\n")
        all_glsl += glsl
        entry = {"shader": fname}
        if i + 1 < len(p["passes"]):
            nxt_inputs = p["passes"][i + 1][3]
            entry["target"] = list(nxt_inputs.keys())[0]
        if scale:
            entry["scale"] = scale
        if inputs:
            entry["inputs"] = inputs
        passes.append(entry)
    for x in params:
        assert x["id"] in all_glsl, (p["slug"], "unused", x["id"])
    manifest = {
        "aureaPlugin": 3.1,
        "id": f"community.video-copilot.{p['slug']}",
        "version": "2.0.0",
        "author": "aurea-plugins (independent implementation)",
        "name": {"en": p["name"], "pt-BR": p["name"]},
        "description": desc(p["name"], p["summary"]),
        "category": "Video Copilot",
        "kind": p["kind"],
    }
    if p["uses"]:
        manifest["uses"] = p["uses"]
    if p["scene_depth"]:
        manifest["sceneDepth"] = p["scene_depth"]
    manifest["params"] = params
    manifest["presets"] = build_presets(params, p["presets"])
    manifest["passes"] = passes
    manifest["margin"] = p["margin"]
    assert len(p["name"]) <= 64
    (folder / "plugin.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
    print(p["slug"], p["name"], len(params), "params",
          len(manifest["presets"]), "presets", len(passes), "passes",
          p["kind"])

if __name__ == "__main__":
    for p in PLUGINS:
        write_plugin(p)
