#!/usr/bin/env python3
"""Rebuild claude-src/rx_all (14 RE:Vision Effects counterparts) in place.

Source of truth. Research: docs/research/claude_rx.md.
Original controls first, usable defaults, generic finishing last (neutral).
Own maths throughout; optical-flow tools are documented approximations.
"""
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
OUT = ROOT / "claude-src" / "rx_all"
SHARED = (ROOT / "tools" / "shared.glsl").read_text()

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
            "min": -360, "max": 360}
def LIMG(pid, label):
    return {"id": pid, "type": "layerImage", "label": label, "default": None}

BLENDS = ["Normal", "Add", "Multiply", "Screen", "Overlay", "Soft Light",
          "Hard Light", "Darken", "Lighten", "Difference", "Exclusion",
          "Subtract"]
EDGE = ["Transparent", "Clamp", "Mirror", "Wrap"]
CHAN = ["Alpha", "Red", "Green", "Blue", "Luma"]

def tail_params():
    """Region / channel / view / finishing: always last, neutral defaults."""
    return [
        B("regionEnable", "Region Window Enable", False),
        PT("regionCenter", "Region Center", 0.5, 0.5),
        F("regionSize", "Region Size (%)", 1, 200, 100, 1),
        F("regionSoft", "Region Softness (px)", 0, 400, 40, 1),
        B("regionInvert", "Region Invert", False),
        F("chanR", "Channel Red (%)", 0, 200, 100, 1),
        F("chanG", "Channel Green (%)", 0, 200, 100, 1),
        F("chanB", "Channel Blue (%)", 0, 200, 100, 1),
        F("chanA", "Channel Alpha (%)", 0, 200, 100, 1),
        E("viewMode", "View", ["Result", "Original", "Difference",
                                "Alpha", "Luma"], 0),
        F("viewGain", "View Difference Gain", 0.1, 20, 4, 0.1),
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

PRELUDE = r"""
// ---- rx common helpers (own maths) ----
vec2 rx_edge_uv(vec2 q_uv, float q_mode) {
    if (q_mode > 0.5 && q_mode < 1.5) return clamp(q_uv, vec2(0.001), vec2(0.999));
    if (q_mode > 1.5 && q_mode < 2.5) {
        vec2 q_m = mod(q_uv, 2.0);
        return mix(q_m, 2.0 - q_m, step(1.0, q_m));
    }
    if (q_mode > 2.5) return fract(q_uv);
    return q_uv;
}
vec4 rx_src_e(vec2 q_uv, float q_mode) {
    return textureLod(aurea_source, rx_edge_uv(q_uv, q_mode), 0.0);
}
float rx_chan_of(vec4 q_c, float q_ch) {
    vec4 q_s = fx_straight(q_c);
    if (q_ch < 0.5) return q_c.a;
    if (q_ch < 1.5) return q_s.r;
    if (q_ch < 2.5) return q_s.g;
    if (q_ch < 3.5) return q_s.b;
    return fx_luma(q_s.rgb);
}
vec3 rx_yuv(vec3 q_c) {
    float q_y = fx_luma(q_c);
    return vec3(q_y, (q_c.b - q_y) * 0.5389, (q_c.r - q_y) * 0.6350);
}
vec3 rx_unyuv(vec3 q_c) {
    float q_r = q_c.x + q_c.z / 0.6350;
    float q_b = q_c.x + q_c.y / 0.5389;
    float q_g = (q_c.x - 0.2126 * q_r - 0.0722 * q_b) / 0.7152;
    return vec3(q_r, q_g, q_b);
}
float rx_region_mask(vec2 q_uv) {
    if (regionEnable < 0.5) return 1.0;
    float q_asp = aurea.region.z / max(aurea.region.w, 1.0);
    vec2 q_half = vec2(regionSize / 200.0 * q_asp, regionSize / 200.0);
    vec2 q_d = abs(q_uv - regionCenter) - q_half;
    float q_soft = max(regionSoft, 0.5) / max(aurea.region.w, 1.0);
    float q_m = 1.0 - smoothstep(-q_soft, q_soft, max(q_d.x, q_d.y));
    return regionInvert > 0.5 ? 1.0 - q_m : q_m;
}
vec4 rx_finish(vec4 q_col, vec2 q_uv, vec4 q_orig) {
    vec3 q_rgb = q_col.rgb;
    if (glowAmt > 0.01) {
        vec4 q_bl = fx_blur_src(q_uv, glowRadius, 12);
        q_rgb += fx_bright(q_bl, 0.35, 0.5).rgb * (glowAmt / 100.0);
        q_rgb += fx_bright(q_col, 0.6, 0.4).rgb * (glowAmt / 200.0);
    }
    q_rgb = q_rgb * pow(2.0, brightness * 2.0);
    q_rgb = (q_rgb - 0.18) * (1.0 + contrast) + 0.18;
    float q_lum = fx_luma(q_rgb);
    q_rgb = mix(vec3(q_lum), q_rgb, saturation / 100.0);
    if (abs(hueShift) > 0.01) {
        vec3 q_hsv = fx_rgb2hsv(max(q_rgb, vec3(0.0)));
        q_hsv.x = fract(q_hsv.x + hueShift / 360.0);
        q_rgb = fx_hsv2rgb(q_hsv);
    }
    q_rgb = pow(max(q_rgb, vec3(0.0)), vec3(1.0 / max(gamma, 0.05)));
    if (grainAmt > 0.01) {
        float q_g = fx_hash(floor(q_uv * aurea.region.zw) +
                            vec2(floor(aurea.time.x * 24.0) * 17.0));
        q_rgb += (q_g - 0.5) * (grainAmt / 100.0) * 0.35 * q_col.a;
    }
    if (vignetteAmt > 0.01) {
        vec2 q_d = (q_uv - 0.5) *
            vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
        q_rgb *= 1.0 - (vignetteAmt / 100.0) *
            smoothstep(0.35, 1.1, length(q_d) * 1.4);
    }
    vec4 q_graded = vec4(max(q_rgb, vec3(0.0)), q_col.a * (opacity / 100.0));
    vec4 q_comp = fx_composite(q_graded, q_orig, blendMode);
    return mix(q_orig, q_comp, clamp(mixAmt / 100.0, 0.0, 1.0));
}
vec4 rx_tail(vec4 q_col, vec2 q_uv, vec4 q_orig, vec4 q_diff) {
    vec4 q_c = q_col;
    q_c.rgb *= vec3(chanR, chanG, chanB) / 100.0;
    float q_af = chanA / 100.0;
    q_c = vec4(q_c.rgb * q_af, clamp(q_c.a * q_af, 0.0, 1.0));
    q_c = mix(q_orig, q_c, rx_region_mask(q_uv));
    if (viewMode > 0.5 && viewMode < 1.5) return q_orig;
    if (viewMode > 1.5 && viewMode < 2.5)
        return vec4(abs(q_diff.rgb) * viewGain, 1.0);
    if (viewMode > 2.5 && viewMode < 3.5)
        return vec4(vec3(q_c.a), 1.0);
    if (viewMode > 3.5) return vec4(vec3(fx_luma(q_c.rgb)), 1.0);
    return rx_finish(q_c, q_uv, q_orig);
}
"""

PLUGINS = []

def add(slug, name, summary, core, passes, presets, margin=128, uses=None):
    PLUGINS.append(dict(slug=slug, name=name, summary=summary,
                        params=core + tail_params(), passes=passes,
                        presets=presets, margin=margin, uses=uses))

def P(body, target=None, scale=None, inputs=None):
    return dict(body=body, target=target, scale=scale, inputs=inputs or {})

def desc(name, summary):
    en = (f"{summary} Independent counterpart of the RE:Vision Effects "
          f"tool \"{name}\" for AUREA, written from scratch. Not affiliated "
          f"with or endorsed by RE:Vision Effects.")
    pt = (f"{summary} Equivalente independente da ferramenta \"{name}\" da "
          f"RE:Vision Effects para o AUREA, escrito do zero. Sem vinculo "
          f"com a RE:Vision Effects.")
    assert len(en) <= 512 and len(pt) <= 512, (name, len(en), len(pt))
    return {"en": en, "pt-BR": pt}

def build_presets(params, named):
    defaults = {p["id"]: p["default"] for p in params
                if p["type"] not in ("curve", "gradient", "layerImage")}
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
        pid = pname.lower().replace(" ", "-").replace("'", "")
        pid = pid.replace("/", "-").replace(":", "")
        out.append({"id": pid, "name": pname, "set": s})
    assert len(out) == 14, len(out)
    return out

# ============================================================ DE:Flicker
add("de-flicker", "DE:Flicker",
    "Smooths exposure flicker in high-speed and timelapse footage by "
    "matching local and global levels toward the previous frame and a "
    "reference exposure, with rolling-band modelling. Needs history; "
    "single previous frame only, no multi-frame analysis pass.",
    [E("mode", "Mode", ["High Speed", "Timelapse", "Auto Levels",
                        "Rolling Bands"], 0),
     F("strength", "Strength (%)", 0, 200, 100, 1),
     F("timeWindow", "Time Window (frames)", 0.5, 30, 5, 0.5),
     F("sensitivity", "Sensitivity (%)", 0, 100, 70, 1),
     F("maxCorrection", "Max Correction (stops)", 0, 4, 1.5, 0.05),
     B("perChannel", "Per Channel Correction", True),
     F("lumaAmt", "Luma Correction (%)", 0, 200, 100, 1),
     F("chromaAmt", "Chroma Correction (%)", 0, 200, 80, 1),
     F("localRadius", "Local Area Radius (px)", 4, 400, 90, 1),
     F("localAmt", "Local Area Amount (%)", 0, 200, 70, 1),
     F("globalRadius", "Global Area Radius (px)", 40, 1200, 500, 5),
     F("globalAmt", "Global Amount (%)", 0, 200, 60, 1),
     F("refExposure", "Reference Exposure (EV)", -3, 3, 0, 0.05),
     COL("refColor", "Reference Color", "#808080"),
     F("refMix", "Reference Color Mix (%)", 0, 100, 0, 1),
     F("motionProtect", "Motion Protection (%)", 0, 100, 60, 1),
     F("motionThreshold", "Motion Threshold (%)", 0, 100, 12, 1),
     F("noisePreserve", "Preserve Noise (%)", 0, 100, 50, 1),
     F("noiseSmooth", "Smooth Noise (px)", 0, 20, 0, 0.5),
     F("bandHeight", "Rolling Band Height (px)", 2, 600, 120, 1),
     F("bandSpacing", "Rolling Band Spacing (px)", 4, 1200, 260, 1),
     F("bandSpeed", "Rolling Band Speed (px/s)", -2000, 2000, 120, 5),
     F("bandFeather", "Rolling Band Feather (%)", 0, 100, 60, 1),
     F("bandStrength", "Rolling Band Strength (%)", 0, 200, 0, 1),
     F("bandPhase", "Rolling Band Phase", 0, 1, 0, 0.01),
     F("levelSmooth", "Level Smoothing (%)", 0, 100, 50, 1),
     F("blackPoint", "Auto Levels Black", 0, 0.5, 0.02, 0.005),
     F("whitePoint", "Auto Levels White", 0.5, 2, 0.95, 0.01),
     F("gammaCorr", "Auto Levels Gamma", 0.4, 2.5, 1, 0.01),
     B("alphaProtect", "Protect Alpha", True),
     E("edgeMode", "Edge Handling", EDGE, 1),
     I("qualityTaps", "Quality Taps", 4, 32, 16)],
    [P(r"""
vec4 aurea_main(vec2 uv) {
    // local means: current rgb, previous-frame luma in alpha
    vec4 cur = fx_blur_src(uv, localRadius, int(clamp(qualityTaps, 4.0, 32.0)));
    vec3 cs = fx_straight(cur).rgb;
    float hsum = 0.0; float wsum = 0.0;
    int taps = int(clamp(qualityTaps, 4.0, 32.0));
    for (int i = 0; i < 32; ++i) {
        if (i >= taps) break;
        float t = (float(i) + 0.5) / float(taps);
        float a = float(i) * 2.39996323;
        vec2 off = fx_uv(vec2(cos(a), sin(a)) * localRadius * sqrt(t));
        vec4 h = textureLod(aurea_history, rx_edge_uv(uv + off, edgeMode), 0.0);
        float w = exp(-2.2 * t);
        hsum += fx_luma(fx_straight(h).rgb) * w;
        wsum += w;
    }
    return vec4(cs, hsum / max(wsum, 1e-5));
}
""", target="fxa", scale=0.25),
     P(r"""
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_src(uv);
    vec4 hist = textureLod(aurea_history, uv, 0.0);
    vec4 local = textureLod(fxa, uv, 0.0);
    vec4 glob = fx_blur_tex(fxa, uv, globalRadius * 0.25, 16);
    vec3 os = fx_straight(orig).rgb;
    vec3 hs = fx_straight(hist).rgb;
    float modeBoost = mode < 0.5 ? 1.0 : (mode < 1.5 ? 1.35 :
                      (mode < 2.5 ? 0.7 : 1.0));
    float tw = clamp(2.0 / max(timeWindow, 0.5), 0.08, 1.0);
    float sens = sensitivity / 100.0;
    // target local level: previous frame, pulled to reference
    vec3 targetLocal = local.rgb * (local.a / max(fx_luma(local.rgb), 1e-4));
    targetLocal = mix(targetLocal, refColor.rgb * pow(2.0, refExposure),
                      refMix / 100.0);
    vec3 targetGlob = glob.rgb * (glob.a / max(fx_luma(glob.rgb), 1e-4));
    targetGlob = mix(targetGlob, refColor.rgb * pow(2.0, refExposure),
                     refMix / 100.0);
    float maxG = pow(2.0, maxCorrection);
    vec3 gainL = clamp(targetLocal / max(local.rgb, vec3(1e-4)),
                       vec3(1.0 / maxG), vec3(maxG));
    vec3 gainG = clamp(targetGlob / max(glob.rgb, vec3(1e-4)),
                       vec3(1.0 / maxG), vec3(maxG));
    if (perChannel < 0.5) {
        gainL = vec3(fx_luma(gainL)); gainG = vec3(fx_luma(gainG));
    }
    float amtL = clamp(localAmt / 100.0 * tw * modeBoost, 0.0, 1.5);
    float amtG = clamp(globalAmt / 100.0 * tw, 0.0, 1.5);
    vec3 gain = mix(vec3(1.0), gainL, amtL * sens);
    gain *= mix(vec3(1.0), gainG, amtG * sens);
    // split luma/chroma correction strength
    float gLuma = fx_luma(gain);
    gain = mix(vec3(gLuma), gain, chromaAmt / 100.0);
    gain = mix(vec3(1.0), gain, lumaAmt / 100.0);
    gain = mix(vec3(1.0), gain, clamp(strength / 100.0, 0.0, 2.0) *
               (0.35 + 0.65 * levelSmooth / 100.0));
    // motion protection: do not fight real movement
    float mdiff = length(os - hs);
    float mprotect = 1.0 - (motionProtect / 100.0) *
        smoothstep(motionThreshold / 100.0, motionThreshold / 100.0 + 0.35,
                   mdiff);
    gain = mix(vec3(1.0), gain, mprotect);
    vec3 rgb = os * gain;
    if (mode > 1.5 && mode < 2.5) {           // Auto Levels
        vec3 lv = clamp((rgb - blackPoint) /
                        max(whitePoint - blackPoint, 0.01), 0.0, 4.0);
        rgb = mix(rgb, pow(lv, vec3(1.0 / max(gammaCorr, 0.05))),
                  clamp(strength / 100.0, 0.0, 1.0));
    }
    // rolling bands: model dark bands, divide them out
    float bandAmt = bandStrength / 100.0 *
        (mode > 2.5 ? 1.0 : 0.35);
    if (bandAmt > 0.001) {
        float y = uv.y * aurea.region.w -
                  aurea.time.x * bandSpeed + bandPhase * bandSpacing;
        float ph = fract(y / max(bandSpacing, 4.0));
        float hw = clamp(bandHeight / max(bandSpacing, 4.0), 0.02, 0.95);
        float feather = max(bandFeather / 100.0 * hw, 0.01);
        float band = smoothstep(0.0, feather, ph) *
                     (1.0 - smoothstep(hw - feather, hw, ph));
        rgb /= max(1.0 - band * clamp(bandAmt, 0.0, 0.85) * 0.5, 0.15);
    }
    // noise: preserve or smooth the high-frequency residue
    vec3 detail = os - local.rgb;
    if (noiseSmooth > 0.05) {
        vec4 sm = fx_blur_src(uv, noiseSmooth, 12);
        rgb = mix(rgb, fx_straight(sm).rgb * gain,
                  clamp(noiseSmooth / 20.0, 0.0, 0.8));
    }
    rgb += detail * (noisePreserve / 100.0 - 0.5) * 0.6;
    float alpha = alphaProtect > 0.5 ? orig.a :
                  mix(orig.a, hist.a, 0.5);
    vec4 col = fx_out(vec4(max(rgb, vec3(0.0)), alpha));
    return rx_tail(col, uv, orig, col - orig);
}
""", inputs={"fxa": "fxa"})],
    [("High Speed 240fps", {"mode": 0, "strength": 130, "timeWindow": 3,
                            "sensitivity": 85, "localAmt": 90}),
     ("Timelapse Gentle", {"mode": 1, "strength": 80, "timeWindow": 12,
                           "globalAmt": 90, "localAmt": 40}),
     ("Timelapse Strong", {"mode": 1, "strength": 160, "timeWindow": 8,
                           "maxCorrection": 2.5, "motionProtect": 35}),
     ("LED Strobing", {"mode": 0, "strength": 150, "sensitivity": 95,
                       "chromaAmt": 130, "timeWindow": 2}),
     ("Rolling Bands 50Hz", {"mode": 3, "bandStrength": 120,
                             "bandSpacing": 180, "bandHeight": 70,
                             "bandSpeed": 90}),
     ("Rolling Bands Slow", {"mode": 3, "bandStrength": 90,
                             "bandSpacing": 420, "bandHeight": 200,
                             "bandSpeed": 35, "bandFeather": 85}),
     ("Auto Levels Fix", {"mode": 2, "blackPoint": 0.05, "whitePoint": 0.85,
                          "gammaCorr": 1.15, "strength": 90}),
     ("Reference Exposure", {"refMix": 70, "refExposure": 0.3,
                             "globalAmt": 100, "strength": 110}),
     ("Sky Timelapse", {"mode": 1, "localRadius": 220, "localAmt": 95,
                        "noisePreserve": 75, "timeWindow": 15}),
     ("Green Screen Alpha", {"alphaProtect": True, "strength": 120,
                             "chromaAmt": 60, "motionProtect": 80}),
     ("Noisy Night", {"noiseSmooth": 3, "noisePreserve": 15,
                      "strength": 120, "sensitivity": 60}),
     ("Subtle Broadcast", {"strength": 45, "timeWindow": 10,
                           "levelSmooth": 85, "maxCorrection": 0.6}),
     ("Aggressive Rescue", {"strength": 190, "maxCorrection": 3.5,
                            "sensitivity": 100, "motionProtect": 20,
                            "localAmt": 140, "globalAmt": 120})],
    margin=64, uses=["history"])

# ============================================================ DE:Noise
add("de-noise", "DE:Noise",
    "Feature-sensitive spatial plus temporal noise reduction with separate "
    "luma/chroma control, blotch removal and post sharpening. Temporal "
    "stage uses the previous output frame (history), not true optical-"
    "flow tracking, so fast motion is gated rather than followed.",
    [E("channelMode", "Process Channels",
       ["Luma + Chroma", "RGB", "Luma Only", "Chroma Only"], 0),
     F("spatialRadius", "Spatial Radius (px)", 0, 30, 3, 0.25),
     F("lumaThr", "Luma Threshold (%)", 0, 100, 16, 1),
     F("lumaAmt", "Luma Reduction (%)", 0, 100, 80, 1),
     F("chromaThr", "Chroma Threshold (%)", 0, 100, 26, 1),
     F("chromaAmt", "Chroma Reduction (%)", 0, 100, 100, 1),
     F("detailKeep", "Detail Preservation (%)", 0, 100, 25, 1),
     F("detailRadius", "Detail Radius (px)", 0.5, 20, 2, 0.25),
     F("blotchRadius", "Blotch Radius (px)", 0, 80, 18, 1),
     F("blotchAmt", "Blotch Reduction (%)", 0, 100, 35, 1),
     E("temporalMode", "Temporal Method",
       ["Recursive", "Blend", "Median Blend", "Off"], 0),
     F("temporalAmt", "Temporal Reduction (%)", 0, 100, 55, 1),
     F("temporalBlur", "Temporal History Blur (px)", 0, 20, 1, 0.25),
     F("motionThr", "Motion Threshold (%)", 0, 100, 14, 1),
     F("motionSoft", "Motion Softness (%)", 0, 100, 30, 1),
     F("flashProtect", "Flash Frame Protection (%)", 0, 100, 60, 1),
     F("preContrast", "Pre Contrast (%)", -100, 200, 0, 1),
     F("preGamma", "Pre Gamma", 0.4, 2.5, 1, 0.01),
     F("postContrast", "Post Contrast (%)", -100, 200, 0, 1),
     F("postSharpen", "Post Sharpen (%)", 0, 300, 25, 1),
     F("sharpenRadius", "Sharpen Radius (px)", 0.5, 20, 2, 0.25),
     F("sharpenThr", "Sharpen Threshold (%)", 0, 100, 4, 1),
     F("grainReAdd", "Re-Add Grain (%)", 0, 100, 0, 1),
     F("grainSize", "Grain Size (px)", 0.5, 8, 1.5, 0.25),
     F("grainColor", "Grain Color (%)", 0, 100, 25, 1),
     B("alphaDenoise", "Denoise Alpha", False),
     F("seed", "Grain Seed", 0, 1000, 7, 1),
     E("edgeMode", "Edge Handling", EDGE, 1),
     I("qualityTaps", "Quality Taps", 8, 32, 24)],
    [P(r"""
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_src(uv);
    vec3 os = fx_straight(orig).rgb;
    vec3 pre = pow(max(os, vec3(0.0)), vec3(1.0 / max(preGamma, 0.05)));
    pre = (pre - 0.18) * (1.0 + preContrast / 100.0) + 0.18;
    vec3 cy = rx_yuv(pre);
    vec3 sum = vec3(0.0); vec3 wsum = vec3(0.0);
    int taps = int(clamp(qualityTaps, 8.0, 32.0));
    float lThr = max(lumaThr / 100.0, 0.004);
    float cThr = max(chromaThr / 100.0, 0.004);
    for (int i = 0; i < 32; ++i) {
        if (i >= taps) break;
        float t = (float(i) + 0.5) / float(taps);
        float a = float(i) * 2.39996323;
        vec2 off = fx_uv(vec2(cos(a), sin(a)) * spatialRadius * sqrt(t));
        vec4 s = rx_src_e(uv + off, edgeMode);
        vec3 ss = fx_straight(s).rgb;
        ss = pow(max(ss, vec3(0.0)), vec3(1.0 / max(preGamma, 0.05)));
        ss = (ss - 0.18) * (1.0 + preContrast / 100.0) + 0.18;
        vec3 sy = rx_yuv(ss);
        float ws = exp(-2.0 * t);
        float wl = ws * exp(-pow((sy.x - cy.x) / lThr, 2.0));
        float wc = ws * exp(-dot(sy.yz - cy.yz, sy.yz - cy.yz) /
                            (cThr * cThr));
        if (channelMode > 0.5 && channelMode < 1.5) { wl = wc = ws *
            exp(-dot(ss - pre, ss - pre) / (lThr * lThr * 2.0)); }
        sum += vec3(sy.x * wl, sy.yz * wc);
        wsum += vec3(wl, wc, wc);
    }
    vec3 den = sum / max(wsum, vec3(1e-5));
    vec3 mixed = cy;
    float lAmt = channelMode > 2.5 ? 0.0 : lumaAmt / 100.0;
    float cAmt = (channelMode > 1.5 && channelMode < 2.5) ? 0.0 :
                 chromaAmt / 100.0;
    mixed.x = mix(cy.x, den.x, lAmt);
    mixed.yz = mix(cy.yz, den.yz, cAmt);
    vec3 rgb = rx_unyuv(mixed);
    // blotch scale: wide bilateral on luma only
    if (blotchAmt > 0.5 && blotchRadius > 0.5) {
        float bs = 0.0; float bw = 0.0;
        for (int i = 0; i < 16; ++i) {
            float t = (float(i) + 0.5) / 16.0;
            float a = float(i) * 2.39996323 + 1.3;
            vec2 off = fx_uv(vec2(cos(a), sin(a)) * blotchRadius * sqrt(t));
            vec4 s = rx_src_e(uv + off, edgeMode);
            float sy = fx_luma(fx_straight(s).rgb);
            float w = exp(-2.0 * t) *
                exp(-pow((sy - cy.x) / max(lThr * 2.5, 0.01), 2.0));
            bs += sy * w; bw += w;
        }
        float bl = bs / max(bw, 1e-5);
        rgb *= mix(1.0, bl / max(fx_luma(rgb), 1e-4),
                   blotchAmt / 100.0 * lAmt);
    }
    // undo pre-processing
    rgb = (rgb - 0.18) / (1.0 + preContrast / 100.0) + 0.18;
    rgb = pow(max(rgb, vec3(0.0)), vec3(max(preGamma, 0.05)));
    float alpha = orig.a;
    if (alphaDenoise > 0.5) {
        vec4 bl = fx_blur_src(uv, spatialRadius, 12);
        alpha = mix(orig.a, bl.a, 0.7);
    }
    return fx_out(vec4(max(rgb, vec3(0.0)), alpha));
}
""", target="fxa"),
     P(r"""
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_src(uv);
    vec4 spatial = textureLod(fxa, uv, 0.0);
    vec3 os = fx_straight(orig).rgb;
    vec3 rgb = fx_straight(spatial).rgb;
    // detail preservation: add back gated high frequencies
    vec4 detBlur = fx_blur_tex(fxa, uv, detailRadius, 12);
    vec3 detail = rgb - fx_straight(detBlur).rgb;
    float detGate = smoothstep(0.01, 0.12, length(detail));
    rgb += detail * (detailKeep / 100.0) * detGate;
    // temporal recursion against previous output
    if (temporalMode < 2.5 && temporalAmt > 0.5) {
        vec4 hist = temporalBlur > 0.1 ?
            fx_blur_tex(aurea_history, uv, temporalBlur, 12) :
            textureLod(aurea_history, uv, 0.0);
        vec3 hs = fx_straight(hist).rgb;
        float diff = length(rgb - hs);
        float gate = 1.0 - smoothstep(motionThr / 100.0,
            motionThr / 100.0 + max(motionSoft / 100.0, 0.01), diff);
        float flash = smoothstep(0.45, 0.9, diff) *
                      (flashProtect / 100.0);
        float w = (temporalAmt / 100.0) * gate * (1.0 - flash);
        if (temporalMode > 0.5 && temporalMode < 1.5) w *= 0.6;
        if (temporalMode > 1.5) {  // median-ish: reject outliers
            vec3 med = (rgb + hs + os) / 3.0;
            rgb = mix(rgb, med, w);
        } else {
            rgb = mix(rgb, hs, w * 0.85);
        }
    }
    // post sharpen (thresholded unsharp)
    if (postSharpen > 0.5) {
        vec4 bl = fx_blur_tex(fxa, uv, sharpenRadius, 12);
        vec3 hp = rgb - fx_straight(bl).rgb;
        float g = smoothstep(sharpenThr / 100.0,
                             sharpenThr / 100.0 + 0.05, length(hp));
        rgb += hp * (postSharpen / 100.0) * g;
    }
    rgb = (rgb - 0.18) * (1.0 + postContrast / 100.0) + 0.18;
    if (grainReAdd > 0.5) {
        vec2 gp = floor(uv * aurea.region.zw / max(grainSize, 0.5)) +
                  vec2(seed * 13.7 + floor(aurea.time.x * 24.0) * 7.0);
        float g0 = fx_hash(gp) - 0.5;
        vec3 gc = vec3(fx_hash(gp + 3.1), fx_hash(gp + 7.7),
                       fx_hash(gp + 11.3)) - 0.5;
        rgb += mix(vec3(g0), gc, grainColor / 100.0) *
               (grainReAdd / 100.0) * 0.25;
    }
    vec4 col = fx_out(vec4(max(rgb, vec3(0.0)), spatial.a));
    return rx_tail(col, uv, orig, orig - col);
}
""", inputs={"fxa": "fxa"})],
    [("Light Cleanup", {"lumaAmt": 45, "temporalAmt": 35, "postSharpen": 35}),
     ("Low Light Heavy", {"spatialRadius": 6, "lumaThr": 30, "chromaThr": 45,
                          "temporalAmt": 75, "detailKeep": 10}),
     ("Chroma Only", {"channelMode": 3, "chromaAmt": 100, "temporalAmt": 40}),
     ("Luma Only Fine", {"channelMode": 2, "spatialRadius": 2,
                         "detailKeep": 45, "postSharpen": 60}),
     ("Film Grain Reduce", {"lumaAmt": 65, "temporalAmt": 65,
                            "grainReAdd": 18, "grainSize": 2}),
     ("CG Render Noise", {"spatialRadius": 4, "lumaThr": 22,
                          "blotchAmt": 60, "blotchRadius": 28,
                          "temporalMode": 3}),
     ("Dust And Blotches", {"blotchAmt": 85, "blotchRadius": 40,
                            "temporalAmt": 70, "motionThr": 8}),
     ("Flash Frames", {"flashProtect": 95, "temporalAmt": 80,
                       "motionThr": 20}),
     ("Skin Friendly", {"lumaAmt": 55, "detailKeep": 55, "chromaAmt": 70,
                        "postSharpen": 10}),
     ("Aggressive Webcam", {"spatialRadius": 8, "lumaThr": 40,
                            "temporalAmt": 85, "postSharpen": 80}),
     ("Pre Contrast Rescue", {"preContrast": 60, "preGamma": 1.3,
                              "postContrast": -25, "lumaAmt": 85}),
     ("Temporal Only", {"spatialRadius": 0.5, "lumaAmt": 15,
                        "temporalAmt": 90, "motionSoft": 15}),
     ("Broadcast Safe", {"lumaAmt": 60, "chromaAmt": 85, "temporalAmt": 50,
                         "grainReAdd": 8, "postSharpen": 20})],
    margin=32, uses=["history"])

# ============================================================ FieldsKit
add("fieldskit", "FieldsKit",
    "Deinterlaces, reinterlaces and converts field order with motion-"
    "adaptive, edge-directed field reconstruction. Uses the previous "
    "frame (history) for motion detection; no multi-field lookahead.",
    [E("mode", "Mode", ["Deinterlace", "Reinterlace", "Field Shift",
                        "Field Blend", "Field Order Convert"], 0),
     E("dominance", "Field Dominance", ["Upper First", "Lower First"], 0),
     E("outputField", "Output Field", ["Both", "Upper", "Lower"], 0),
     E("method", "Method", ["Motion Adaptive", "Bob", "Weave",
                            "Edge Directed", "Blend"], 0),
     B("autoDominance", "Auto Detect Dominance", False),
     F("motionThr", "Motion Threshold (%)", 0, 100, 10, 1),
     F("motionSoft", "Motion Softness (%)", 0, 100, 25, 1),
     F("fieldShift", "Field Shift (px)", -8, 8, 0, 0.25),
     F("verticalDetail", "Vertical Detail (%)", 0, 200, 100, 1),
     F("combReduce", "Comb Reduction (%)", 0, 100, 70, 1),
     F("aliasReduce", "Alias Reduction (%)", 0, 100, 40, 1),
     F("edgeDirAmt", "Edge Direction Amount (%)", 0, 100, 80, 1),
     F("temporalAmt", "Temporal Amount (%)", 0, 100, 50, 1),
     F("flickerReduce", "Field Flicker Reduction (%)", 0, 100, 40, 1),
     I("linePairOffset", "Line Pair Offset", -4, 4, 0),
     F("chromaFieldAmt", "Chroma Field Amount (%)", 0, 200, 100, 1),
     F("lumaFieldAmt", "Luma Field Amount (%)", 0, 200, 100, 1),
     F("sharpenAmt", "Sharpen (%)", 0, 200, 20, 1),
     F("sharpenRadius", "Sharpen Radius (px)", 0.5, 10, 1.5, 0.25),
     F("noiseReduce", "Noise Reduction (%)", 0, 100, 15, 1),
     F("ghostReduce", "Ghost Reduction (%)", 0, 100, 50, 1),
     F("phaseOffset", "Field Phase Offset (px)", -2, 2, 0, 0.1),
     F("scanlineDarken", "Scanline Darken (%)", 0, 100, 35, 1),
     COL("fieldGapColor", "Field Gap Color", "#000000"),
     B("useHistory", "Use Previous Frame", True),
     E("edgeMode", "Edge Handling", EDGE, 1),
     I("qualityTaps", "Quality Taps", 4, 24, 12)],
    [P(r"""
vec4 fk_sample(vec2 uv, float dyPx) {
    return rx_src_e(uv + fx_uv(vec2(0.0, dyPx)), edgeMode);
}
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_src(uv);
    vec2 px = fx_px(uv);
    float row = floor(px.y) + float(linePairOffset);
    float parity = mod(row, 2.0);
    float dom = dominance;
    if (autoDominance > 0.5) {
        // comb energy: vertical gradient mismatch of the two parities
        vec4 up = fk_sample(uv, -1.0); vec4 dn = fk_sample(uv, 1.0);
        float comb = length(fx_straight(up).rgb - fx_straight(dn).rgb);
        dom = comb > 0.25 ? 1.0 - dominance : dominance;
    }
    float keepField = outputField < 0.5 ? parity :
                      (outputField < 1.5 ? 0.0 : 1.0);
    float isKept = 1.0 - abs(parity - keepField);
    if (outputField > 0.5) isKept = parity == keepField ? 1.0 : 0.0;
    vec4 up1 = fk_sample(uv, -1.0 + phaseOffset);
    vec4 dn1 = fk_sample(uv, 1.0 + phaseOffset);
    vec4 up2 = fk_sample(uv, -2.0);
    vec4 dn2 = fk_sample(uv, 2.0);
    // edge-directed interpolation: pick diagonal with least difference
    vec4 dl = rx_src_e(uv + fx_uv(vec2(-1.0, -1.0)), edgeMode);
    vec4 dr = rx_src_e(uv + fx_uv(vec2(1.0, 1.0)), edgeMode);
    vec4 dl2 = rx_src_e(uv + fx_uv(vec2(1.0, -1.0)), edgeMode);
    vec4 dr2 = rx_src_e(uv + fx_uv(vec2(-1.0, 1.0)), edgeMode);
    float costA = length(fx_straight(dl).rgb - fx_straight(dr).rgb);
    float costB = length(fx_straight(dl2).rgb - fx_straight(dr2).rgb);
    vec4 edgeInterp = costA < costB ? (dl + dr) * 0.5 : (dl2 + dr2) * 0.5;
    vec4 bob = (up1 + dn1) * 0.5;
    vec4 interp = mix(bob, edgeInterp, edgeDirAmt / 100.0);
    // vertical detail from same-field lines
    vec3 detail = fx_straight(orig).rgb -
                  fx_straight((up2 + dn2) * 0.5).rgb;
    // motion from history
    float motion = 0.0;
    vec4 hist = orig;
    if (useHistory > 0.5) {
        hist = textureLod(aurea_history, uv, 0.0);
        motion = smoothstep(motionThr / 100.0,
            motionThr / 100.0 + max(motionSoft / 100.0, 0.01),
            length(fx_straight(orig).rgb - fx_straight(hist).rgb));
    }
    vec4 recon;
    if (method < 0.5) {                    // motion adaptive
        vec4 weave = orig;
        vec4 moving = mix(interp, hist, temporalAmt / 100.0 * 0.5);
        recon = isKept > 0.5 ? orig : mix(weave, moving, motion);
        recon = mix(recon, interp, combReduce / 100.0 * motion *
                    (1.0 - isKept));
    } else if (method < 1.5) {             // bob
        recon = isKept > 0.5 ? orig : interp;
    } else if (method < 2.5) {             // weave
        recon = orig;
    } else if (method < 3.5) {             // edge directed
        recon = isKept > 0.5 ? orig : edgeInterp;
    } else {                               // blend fields
        recon = (orig + bob) * 0.5;
    }
    vec3 rgb = fx_straight(recon).rgb;
    rgb += detail * (verticalDetail / 100.0 - 1.0) * 0.5;
    // luma/chroma field amounts
    vec3 oy = rx_yuv(fx_straight(orig).rgb);
    vec3 ry = rx_yuv(rgb);
    ry.x = mix(oy.x, ry.x, lumaFieldAmt / 100.0);
    ry.yz = mix(oy.yz, ry.yz, chromaFieldAmt / 100.0);
    rgb = rx_unyuv(ry);
    if (aliasReduce > 0.5) {
        vec4 bl = fx_blur_src(uv, 1.5, int(clamp(qualityTaps, 4.0, 24.0)));
        rgb = mix(rgb, fx_straight(bl).rgb,
                  aliasReduce / 100.0 * 0.35 * (1.0 - isKept));
    }
    if (noiseReduce > 0.5) {
        vec4 bl = fx_blur_src(uv, 2.5, 12);
        rgb = mix(rgb, fx_straight(bl).rgb, noiseReduce / 100.0 * 0.4);
    }
    if (flickerReduce > 0.5 && useHistory > 0.5) {
        rgb = mix(rgb, fx_straight(hist).rgb,
                  flickerReduce / 100.0 * 0.3 * (1.0 - motion));
    }
    if (ghostReduce > 0.5) {
        rgb = mix(rgb, fx_straight(interp).rgb,
                  ghostReduce / 100.0 * motion * 0.4 * (1.0 - isKept));
    }
    if (sharpenAmt > 0.5) {
        vec4 bl = fx_blur_src(uv, sharpenRadius, 12);
        rgb += (rgb - fx_straight(bl).rgb) * (sharpenAmt / 100.0) * 0.6;
    }
    float alpha = recon.a;
    if (mode > 0.5 && mode < 1.5) {        // reinterlace
        float gap = 1.0 - isKept;
        rgb = mix(rgb, fieldGapColor.rgb,
                  gap * scanlineDarken / 100.0);
        alpha = mix(alpha, alpha * (1.0 - scanlineDarken / 100.0), gap);
    } else if (mode > 1.5 && mode < 2.5) { // field shift
        vec4 shifted = fk_sample(uv, (parity < 0.5 ? fieldShift :
                                      -fieldShift) + dom * 0.0);
        rgb = mix(rgb, fx_straight(shifted).rgb, 0.85);
        alpha = mix(alpha, shifted.a, 0.85);
    } else if (mode > 2.5 && mode < 3.5) { // field blend
        rgb = mix(rgb, fx_straight(bob).rgb, 0.5);
    } else if (mode > 3.5) {               // order convert: swap lines
        vec4 swapped = fk_sample(uv, parity < 0.5 ? 1.0 : -1.0);
        rgb = mix(rgb, fx_straight(swapped).rgb,
                  dom < 0.5 ? 0.9 : 0.1);
        alpha = mix(alpha, swapped.a, 0.9);
    }
    vec4 col = fx_out(vec4(max(rgb, vec3(0.0)), alpha));
    return rx_tail(col, uv, orig, col - orig);
}
""")],
    [("Deinterlace Upper", {"dominance": 0, "method": 0, "motionThr": 14, "combReduce": 85}),
     ("Deinterlace Lower", {"dominance": 1, "method": 0, "motionThr": 8}),
     ("Sports Fast Motion", {"method": 3, "edgeDirAmt": 100,
                             "combReduce": 95, "temporalAmt": 25}),
     ("Static Weave", {"method": 2, "verticalDetail": 130,
                       "sharpenAmt": 35}),
     ("Bob Simple", {"method": 1, "aliasReduce": 60, "flickerReduce": 60}),
     ("Reinterlace Look", {"mode": 1, "scanlineDarken": 55,
                           "fieldGapColor": "#0a0a12"}),
     ("Field Shift Fix", {"mode": 2, "fieldShift": 1.0, "phaseOffset": 0.5}),
     ("Order Convert", {"mode": 4, "dominance": 1, "method": 0}),
     ("Archive VHS", {"noiseReduce": 45, "aliasReduce": 65,
                      "chromaFieldAmt": 70, "ghostReduce": 75}),
     ("Chroma Clean", {"chromaFieldAmt": 55, "lumaFieldAmt": 110,
                       "method": 0}),
     ("Detail Preserve", {"verticalDetail": 160, "sharpenAmt": 45,
                          "aliasReduce": 15, "combReduce": 85}),
     ("Auto Dominance", {"autoDominance": True, "method": 0,
                         "motionThr": 12}),
     ("Upper Field Only", {"outputField": 1, "method": 1,
                           "scanlineDarken": 20, "mode": 1})],
    margin=16, uses=["history"])

# Shared Lucas-Kanade flow estimator (RSMB / Twixtor). Uses param ids:
# imagePrep, prepContrast, prepGamma, motionSensitivity, maxDisplace,
# vectorDetail, edgeMode. Returns vec3(flowPx, confidence).
FLOW_GLSL = r"""
float rx_prep_luma(vec4 q_c) {
    vec3 q_s = fx_straight(q_c).rgb;
    float q_l = fx_luma(q_s);
    if (imagePrep > 0.5 && imagePrep < 1.5)       // Contrast/Edge Enhance
        q_l = clamp((q_l - 0.18) * (1.0 + prepContrast / 100.0) + 0.18,
                    0.0, 2.0);
    if (imagePrep > 1.5)                          // Smoothed / Gamma
        q_l = pow(max(q_l, 0.0), 1.0 / max(prepGamma, 0.05));
    return q_l;
}
vec3 rx_lk_flow(vec2 q_uv, sampler2D q_other, float q_sign) {
    float q_step = clamp(vectorDetail, 1.0, 24.0);
    float q_sxx = 0.0; float q_sxy = 0.0; float q_syy = 0.0;
    float q_sxt = 0.0; float q_syt = 0.0;
    for (int q_j = -1; q_j <= 1; ++q_j) {
        for (int q_i = -1; q_i <= 1; ++q_i) {
            vec2 q_c = q_uv + fx_uv(vec2(float(q_i), float(q_j)) * q_step);
            vec2 q_e = rx_edge_uv(q_c, edgeMode);
            float q_l0 = rx_prep_luma(textureLod(aurea_source, q_e, 0.0));
            float q_lo = rx_prep_luma(textureLod(q_other, q_e, 0.0));
            float q_lx1 = rx_prep_luma(textureLod(aurea_source,
                rx_edge_uv(q_c + fx_uv(vec2(1.0, 0.0)), edgeMode), 0.0));
            float q_lx0 = rx_prep_luma(textureLod(aurea_source,
                rx_edge_uv(q_c - fx_uv(vec2(1.0, 0.0)), edgeMode), 0.0));
            float q_ly1 = rx_prep_luma(textureLod(aurea_source,
                rx_edge_uv(q_c + fx_uv(vec2(0.0, 1.0)), edgeMode), 0.0));
            float q_ly0 = rx_prep_luma(textureLod(aurea_source,
                rx_edge_uv(q_c - fx_uv(vec2(0.0, 1.0)), edgeMode), 0.0));
            float q_gx = (q_lx1 - q_lx0) * 0.5;
            float q_gy = (q_ly1 - q_ly0) * 0.5;
            float q_gt = (q_l0 - q_lo) * q_sign;
            float q_w = (q_i == 0 && q_j == 0) ? 2.0 : 1.0;
            q_sxx += q_w * q_gx * q_gx; q_sxy += q_w * q_gx * q_gy;
            q_syy += q_w * q_gy * q_gy;
            q_sxt += q_w * q_gx * q_gt; q_syt += q_w * q_gy * q_gt;
        }
    }
    float q_reg = 0.002 + 0.02 * (1.0 - clamp(motionSensitivity, 0.0, 200.0)
                                   / 200.0);
    float q_a = q_sxx + q_reg; float q_d = q_syy + q_reg;
    float q_det = q_a * q_d - q_sxy * q_sxy;
    vec2 q_flow = vec2(0.0);
    if (abs(q_det) > 1e-7) {
        q_flow = vec2((-q_sxt * q_d + q_syt * q_sxy) / q_det,
                      (-q_syt * q_a + q_sxt * q_sxy) / q_det);
    }
    float q_max = maxDisplace * clamp(motionSensitivity / 70.0, 0.05, 3.0);
    float q_len = length(q_flow);
    if (q_len > q_max) q_flow *= q_max / q_len;
    float q_conf = clamp((q_sxx + q_syy) * 60.0, 0.0, 1.0) *
                   clamp(1.0 - q_len / max(q_max * 1.5, 1.0), 0.0, 1.0);
    return vec3(q_flow, q_conf);
}
vec2 rx_decode_flow(vec4 q_c) {
    return (q_c.rg - 0.5) * 2.0 * maxDisplace;
}
vec4 rx_encode_flow(vec3 q_f) {
    return vec4(q_f.xy / (2.0 * max(maxDisplace, 1.0)) + 0.5,
                q_f.z, fx_luma(fx_straight(fx_src(vec2(0.5))).rgb));
}
"""

FLOW_SMOOTH = r"""
vec4 aurea_main(vec2 uv) {
    vec4 center = textureLod(fxa, uv, 0.0);
    vec2 flow = rx_decode_flow(center);
    if (smoothing > 0.1) {
        vec2 sum = flow * 2.0; float wsum = 2.0;
        float cl = center.a;
        for (int i = 0; i < 16; ++i) {
            float t = (float(i) + 0.5) / 16.0;
            float a = float(i) * 2.39996323;
            vec2 off = fx_uv(vec2(cos(a), sin(a)) * smoothing * sqrt(t));
            vec4 s = textureLod(fxa, rx_edge_uv(uv + off, edgeMode), 0.0);
            float w = exp(-2.0 * t) *
                mix(1.0, exp(-pow((s.a - cl) * 6.0, 2.0)),
                    edgeAware / 100.0);
            sum += rx_decode_flow(s) * w;
            wsum += w;
        }
        flow = sum / max(wsum, 1e-5);
    }
    float conf = center.b;
    return vec4(flow / (2.0 * max(maxDisplace, 1.0)) + 0.5, conf, center.a);
}
"""

# ============================================================ RSMB
add("motion-blur", "ReelSmart Motion Blur",
    "Adds directional motion blur from estimated per-pixel motion between "
    "the previous and current frame, or from a supplied vector layer, "
    "with separate foreground/background amounts. Flow is a local "
    "Lucas-Kanade approximation, not the original tracker; needs history.",
    [F("blurAmt", "BG_Main: Blur Amt", 0, 3, 0.5, 0.01),
     F("motionSensitivity", "BG_Main: Motion Sensitivity", 0, 200, 70, 1),
     F("fgBlurAmt", "FG: Blur Amt", 0, 3, 0.5, 0.01),
     F("fgSensitivity", "FG: Motion Sensitivity", 0, 200, 70, 1),
     LIMG("fgLayer", "FG Matte Layer"),
     F("fgFeather", "FG Matte Feather (px)", 0, 100, 4, 0.5),
     B("fgInvert", "FG Matte Invert", False),
     F("shutterAngle", "Shutter Angle (deg)", 0, 720, 180, 5),
     F("shutterPhase", "Shutter Phase (%)", -100, 100, 0, 1),
     I("samples", "Blur Samples", 2, 32, 16),
     F("maxDisplace", "Max Displacement (px)", 4, 400, 90, 1),
     F("vectorDetail", "Vector Detail (px)", 1, 24, 4, 0.5),
     F("smoothing", "Vector Smoothing (px)", 0, 80, 10, 0.5),
     F("edgeAware", "Edge Aware Vectors (%)", 0, 100, 70, 1),
     E("imagePrep", "Image Prep", ["None", "Contrast/Edge Enhance",
                                   "Smoothed"], 0),
     F("prepContrast", "Prep Contrast (%)", -100, 300, 60, 1),
     F("prepGamma", "Prep Gamma", 0.4, 2.5, 1.2, 0.01),
     E("vecSource", "Motion Vector Source",
       ["Estimated", "Vector Layer", "Estimated + Vector"], 0),
     LIMG("vecLayer", "Motion Vector Layer"),
     F("vecScaleX", "Vec Scale X", -4, 4, 1, 0.05),
     F("vecScaleY", "Vec Scale Y", -4, 4, 1, 0.05),
     B("vecInvertY", "Vec Invert Y", False),
     F("vecOffset", "Vec Offset", -1, 1, 0, 0.01),
     F("blurGamma", "Blur Gamma", 0.4, 2.5, 1, 0.01),
     F("highlightBoost", "Highlight Boost (%)", 0, 300, 0, 1),
     B("alphaBlur", "Blur Alpha", True),
     F("occlusionProtect", "Occlusion Protection (%)", 0, 100, 50, 1),
     F("staticProtect", "Static Area Protection (%)", 0, 100, 40, 1),
     F("flowDeadzone", "Motion Deadzone (px)", 0, 20, 0.4, 0.1),
     F("vectorViewScale", "Vector View Scale", 0.1, 10, 1, 0.1),
     E("edgeMode", "Edge Handling", EDGE, 1),
     I("qualityTaps", "Quality Taps", 4, 32, 16)],
    [P(FLOW_GLSL + r"""
vec4 aurea_main(vec2 uv) {
    vec3 f = rx_lk_flow(uv, aurea_history, 1.0);
    vec4 enc = rx_encode_flow(f);
    enc.a = rx_prep_luma(fx_src(uv));
    return enc;
}
""", target="fxa", scale=0.5),
     P(FLOW_GLSL + FLOW_SMOOTH, target="fxb", scale=0.5,
       inputs={"fxa": "fxa"}),
     P(FLOW_GLSL + r"""
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_src(uv);
    vec4 flowC = textureLod(fxb, uv, 0.0);
    vec2 flow = rx_decode_flow(flowC);
    float conf = flowC.b;
    // foreground matte
    float fg = 0.0;
    if (fgLayer_connected) {
        vec4 m = fgFeather > 0.5 ?
            fx_blur_tex(fgLayer, uv, fgFeather, 12) :
            textureLod(fgLayer, uv, 0.0);
        fg = clamp(fx_straight(m).r * m.a + m.a * 0.0, 0.0, 1.0);
        fg = clamp(m.a, 0.0, 1.0);
        if (fgInvert > 0.5) fg = 1.0 - fg;
    }
    float amt = mix(blurAmt, fgBlurAmt, fg);
    float sensScale = mix(1.0, fgSensitivity / max(motionSensitivity, 1.0),
                          fg);
    // supplied vectors
    if (vecSource > 0.5 && vecLayer_connected) {
        vec4 v = textureLod(vecLayer, uv, 0.0);
        vec2 vf = (v.rg - 0.5 - vecOffset) * 2.0 * maxDisplace *
                  vec2(vecScaleX, vecScaleY * (vecInvertY > 0.5 ? -1.0 : 1.0));
        flow = vecSource > 1.5 ? mix(flow, vf, 0.5) : vf;
        conf = max(conf, 0.8);
    }
    flow *= sensScale;
    float flen = length(flow);
    float dead = smoothstep(flowDeadzone, flowDeadzone + 2.0, flen);
    float protect = mix(1.0, dead, staticProtect / 100.0) *
                    mix(1.0, conf, occlusionProtect / 100.0);
    vec2 blurVec = flow * amt * (shutterAngle / 180.0) * protect;
    int taps = int(clamp(float(samples), 2.0, 32.0));
    taps = min(taps, int(clamp(qualityTaps, 4.0, 32.0)) + 16);
    vec4 sum = vec4(0.0); float wsum = 0.0;
    float phase = shutterPhase / 100.0;
    for (int i = 0; i < 32; ++i) {
        if (i >= taps) break;
        float t = (float(i) + 0.5) / float(taps) - 0.5 + phase * 0.5;
        vec2 off = fx_uv(blurVec * t);
        vec4 s = rx_src_e(uv + off, edgeMode);
        vec3 ss = fx_straight(s).rgb;
        float w = 1.0 + (highlightBoost / 100.0) *
                  pow(fx_luma(ss), 2.0) * 3.0;
        vec3 g = pow(max(ss, vec3(0.0)), vec3(1.0 / max(blurGamma, 0.05)));
        sum += vec4(g * s.a, s.a) * w;
        wsum += w;
    }
    vec4 blurred = sum / max(wsum, 1e-5);
    vec3 rgb = pow(max(fx_straight(blurred).rgb, vec3(0.0)),
                   vec3(max(blurGamma, 0.05)));
    float alpha = alphaBlur > 0.5 ? blurred.a : orig.a;
    vec4 col = fx_out(vec4(rgb, alpha));
    vec4 diff = vec4(abs(flow) / max(maxDisplace, 1.0) *
                     vectorViewScale, conf, 1.0);
    return rx_tail(col, uv, orig, diff);
}
""", inputs={"fxb": "fxb"})],
    [("Cinematic 180", {"blurAmt": 0.5, "shutterAngle": 180, "samples": 20}),
     ("Subtle Graphics", {"blurAmt": 0.35, "motionSensitivity": 85,
                          "staticProtect": 70}),
     ("Heavy Smear", {"blurAmt": 1.4, "shutterAngle": 360, "samples": 32,
                      "maxDisplace": 160}),
     ("Fast Sports", {"blurAmt": 0.7, "motionSensitivity": 110,
                      "vectorDetail": 2, "smoothing": 5}),
     ("Anime Clean", {"imagePrep": 2, "blurAmt": 0.45, "edgeAware": 95,
                      "staticProtect": 80}),
     ("Dark Footage Prep", {"imagePrep": 1, "prepContrast": 140,
                            "motionSensitivity": 90}),
     ("Vector Pass", {"vecSource": 1, "blurAmt": 0.6, "vecScaleX": 1,
                      "vecScaleY": -1}),
     ("FG Subject Only", {"blurAmt": 0.15, "fgBlurAmt": 0.9,
                          "fgFeather": 8}),
     ("Background Streak", {"blurAmt": 1.1, "fgBlurAmt": 0.2,
                            "shutterPhase": 40}),
     ("Highlight Trails", {"highlightBoost": 160, "blurAmt": 0.8,
                           "blurGamma": 1.4}),
     ("Low Sensitivity", {"motionSensitivity": 35, "blurAmt": 0.6,
                          "flowDeadzone": 1.5}),
     ("High Detail Vectors", {"vectorDetail": 1.5, "smoothing": 3,
                              "edgeAware": 90, "samples": 24}),
     ("Dreamy Slow Shutter", {"shutterAngle": 540, "blurAmt": 0.9,
                              "smoothing": 24, "occlusionProtect": 25})],
    margin=256, uses=["history"])

# ============================================================ PV Feather
def pv_jfa(step):
    return r"""
vec4 aurea_main(vec2 uv) {
    vec4 best = textureLod(fxa, uv, 0.0);
    float dIn = best.r < -1.0 ? 1e9 :
        length((best.rg - uv) * aurea.region.zw);
    float dOut = best.b < -1.0 ? 1e9 :
        length((best.ba - uv) * aurea.region.zw);
    for (int j = -1; j <= 1; ++j) {
        for (int i = -1; i <= 1; ++i) {
            if (i == 0 && j == 0) continue;
            vec2 suv = uv + vec2(float(i), float(j)) * STEP;
            vec4 s = textureLod(fxa, rx_edge_uv(suv, edgeMode), 0.0);
            if (s.r > -1.0) {
                float d = length((s.rg - uv) * aurea.region.zw);
                if (d < dIn) { dIn = d; best.rg = s.rg; }
            }
            if (s.b > -1.0) {
                float d = length((s.ba - uv) * aurea.region.zw);
                if (d < dOut) { dOut = d; best.ba = s.ba; }
            }
        }
    }
    return best;
}
""".replace("STEP", repr(step))

PV_FINAL = r"""
float pv_dist(vec2 seed, vec2 uv) {
    vec2 d = (seed - uv) * aurea.region.zw *
             vec2(widthScaleX, widthScaleY);
    float p = clamp(2.0 - cornerRound / 100.0 * 1.2, 0.8, 2.0);
    return pow(pow(abs(d.x), p) + pow(abs(d.y), p), 1.0 / p);
}
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_src(uv);
    vec4 seeds = textureLod(fxa, uv, 0.0);
    float dIn = seeds.r < -1.0 ? distanceClamp : pv_dist(seeds.rg, uv);
    float dOut = seeds.b < -1.0 ? distanceClamp : pv_dist(seeds.ba, uv);
    float signedD = clamp(dOut - dIn, -distanceClamp, distanceClamp);
    signedD += expandPx - choke + featherBias;
    float wIn = width; float wOut = width;
    if (featherType < 0.5) { wIn = innerWidth; wOut = outerWidth; }
    if (featherType > 1.5 && featherType < 2.5) wOut = 0.0;
    if (featherType > 2.5) wIn = 0.0;
    float total = max(wIn + wOut + soften, 0.001);
    float t = clamp((signedD + wOut) / total, 0.0, 1.0);
    float alpha;
    if (featherCurve < 0.5) alpha = t * t * (3.0 - 2.0 * t);
    else if (featherCurve < 1.5) alpha = t;
    else if (featherCurve < 2.5)
        alpha = exp(-pow((1.0 - t) * 2.2, 2.0));
    else alpha = t * t * t * (t * (t * 6.0 - 15.0) + 10.0);
    alpha = pow(clamp(alpha, 0.0, 1.0), max(falloff, 0.05));
    alpha = clamp((alpha - alphaBlack) /
                  max(alphaWhite - alphaBlack, 0.01), 0.0, 1.0);
    alpha = pow(alpha, 1.0 / max(alphaGamma, 0.05));
    float edgeBand = 1.0 - abs(alpha * 2.0 - 1.0);
    alpha = mix(alpha, orig.a, detailPreserve / 100.0 * edgeBand);
    if (keepInside > 0.5)
        alpha = max(alpha, orig.a * step(wIn, signedD));
    // colour: bleed nearest inside colour outward, optional edge tint
    vec3 rgb = fx_straight(orig).rgb;
    if (colorBleed > 0.5 && seeds.r > -1.0) {
        vec4 nearC = rx_src_e(seeds.rg, edgeMode);
        float bleedAmt = clamp(colorBleed / max(dIn + colorBleed, 1.0),
                               0.0, 1.0) * step(0.001, dIn);
        int taps = int(clamp(qualityTaps, 4.0, 24.0));
        vec3 acc = fx_straight(nearC).rgb; float aw = 1.0;
        for (int i = 0; i < 24; ++i) {
            if (i >= taps) break;
            float a = float(i) * 2.39996323;
            vec2 off = fx_uv(vec2(cos(a), sin(a)) * colorBleed * 0.25);
            vec4 s = rx_src_e(seeds.rg + off, edgeMode);
            acc += fx_straight(s).rgb * s.a; aw += s.a;
        }
        rgb = mix(rgb, acc / max(aw, 1e-5), bleedAmt);
    }
    rgb = mix(rgb, edgeColor.rgb,
              edgeColorAmt / 100.0 * edgeBand);
    float outA = clamp(alpha, 0.0, 1.0);
    vec3 outRgb = premult > 0.5 ? rgb :
        rgb * (outA / max(orig.a, 0.001)) * 0.0 + rgb;
    vec4 col = premult > 0.5 ? fx_out(vec4(rgb, outA)) :
               vec4(outRgb * outA, outA);
    return rx_tail(col, uv, orig, vec4(vec3(abs(outA - orig.a)), 1.0));
}
"""

add("pv-feather", "PV Feather",
    "Variable-width feathering from a signed distance field of the alpha "
    "or supplied inner/outer masks, with choke, falloff curves and colour "
    "bleed. Per-vertex mask control is approximated by inner/outer mask "
    "layers and anisotropic widths; no host spline access.",
    [E("featherType", "Feather Type",
       ["Variable (Inner/Outer)", "Uniform", "Inner Only", "Outer Only"], 0),
     F("width", "Feather Width (px)", 0, 400, 24, 0.5),
     F("innerWidth", "Inner Width (px)", 0, 400, 12, 0.5),
     F("outerWidth", "Outer Width (px)", 0, 400, 24, 0.5),
     F("widthScaleX", "Width Scale X", 0.1, 4, 1, 0.05),
     F("widthScaleY", "Width Scale Y", 0.1, 4, 1, 0.05),
     F("choke", "Choke (px)", -100, 100, 0, 0.5),
     F("expandPx", "Expand (px)", -100, 200, 0, 0.5),
     F("soften", "Soften (px)", 0, 100, 2, 0.5),
     F("falloff", "Falloff Exponent", 0.1, 4, 1, 0.05),
     E("featherCurve", "Feather Curve",
       ["Smooth", "Linear", "Gaussian", "S-Curve"], 0),
     F("featherBias", "Feather Bias (px)", -100, 100, 0, 0.5),
     B("keepInside", "Keep Inside Solid", True),
     LIMG("innerMask", "Inner Mask Layer"),
     LIMG("outerMask", "Outer Mask Layer"),
     E("maskChannel", "Mask Channel", CHAN, 0),
     B("invertMask", "Invert Mask", False),
     F("maskBlur", "Mask Blur (px)", 0, 60, 0, 0.5),
     F("seedThreshold", "Mask Threshold (%)", 0, 100, 50, 1),
     F("edgeColorAmt", "Edge Color Amount (%)", 0, 100, 0, 1),
     COL("edgeColor", "Edge Color", "#ffffff"),
     F("colorBleed", "Color Bleed (px)", 0, 200, 30, 1),
     F("alphaGamma", "Alpha Gamma", 0.2, 3, 1, 0.01),
     F("alphaBlack", "Alpha Black Point", 0, 0.9, 0, 0.01),
     F("alphaWhite", "Alpha White Point", 0.1, 1, 1, 0.01),
     F("cornerRound", "Corner Rounding (%)", 0, 100, 0, 1),
     F("detailPreserve", "Detail Preservation (%)", 0, 100, 20, 1),
     F("distanceClamp", "Distance Clamp (px)", 10, 2000, 600, 10),
     B("premult", "Premultiply Output", True),
     E("edgeMode", "Edge Handling", EDGE, 0),
     I("qualityTaps", "Quality Taps", 4, 24, 12)],
    [P(r"""
vec4 aurea_main(vec2 uv) {
    vec4 orig = maskBlur > 0.5 ? fx_blur_src(uv, maskBlur, 12) : fx_src(uv);
    float thr = seedThreshold / 100.0;
    float inside = rx_chan_of(orig, maskChannel) > thr ? 1.0 : 0.0;
    if (innerMask_connected) {
        vec4 m = textureLod(innerMask, uv, 0.0);
        inside = rx_chan_of(m, maskChannel) > thr ? 1.0 : 0.0;
    }
    float outside = 1.0 - inside;
    if (outerMask_connected) {
        vec4 m = textureLod(outerMask, uv, 0.0);
        outside = rx_chan_of(m, maskChannel) <= thr ? 1.0 : 0.0;
        if (!innerMask_connected) inside = 1.0 - outside;
    }
    if (invertMask > 0.5) { float t = inside; inside = outside; outside = t; }
    vec2 seedIn = inside > 0.5 ? uv : vec2(-10.0);
    vec2 seedOut = outside > 0.5 ? uv : vec2(-10.0);
    return vec4(seedIn, seedOut);
}
""", target="fxa"),
     P(pv_jfa(0.0625), target="fxb", inputs={"fxa": "fxa"}),
     P(pv_jfa(0.015625).replace("fxa", "fxb"), target="fxc",
       inputs={"fxb": "fxb"}),
     P(pv_jfa(0.00390625).replace("fxa", "fxc"), target="fxd",
       inputs={"fxc": "fxc"}),
     P(pv_jfa(0.0009765625).replace("fxa", "fxd"), target="fxe",
       inputs={"fxd": "fxd"}),
     P(PV_FINAL.replace("fxa", "fxe"), inputs={"fxe": "fxe"})],
    [("Soft Portrait Edge", {"width": 36, "innerWidth": 18,
                             "outerWidth": 42, "colorBleed": 50}),
     ("Tight Product Cutout", {"featherType": 1, "width": 4, "choke": 1,
                               "detailPreserve": 45}),
     ("Inner Glow Matte", {"featherType": 2, "innerWidth": 60,
                           "edgeColorAmt": 35, "edgeColor": "#ffd9a0"}),
     ("Outer Halo", {"featherType": 3, "outerWidth": 80,
                     "featherCurve": 2, "falloff": 1.6}),
     ("Hard Graphic", {"featherType": 1, "width": 1.5, "soften": 0,
                       "featherCurve": 1}),
     ("Dreamy Vignette Matte", {"width": 140, "innerWidth": 60,
                                "outerWidth": 180, "falloff": 0.6}),
     ("Choked Key", {"choke": 6, "width": 10, "alphaBlack": 0.08,
                     "colorBleed": 60}),
     ("Expanded Key", {"expandPx": 8, "width": 16, "alphaWhite": 0.92}),
     ("Anisotropic Stretch", {"widthScaleX": 0.4, "widthScaleY": 2.2,
                              "width": 40}),
     ("Rounded Corners", {"cornerRound": 85, "width": 30, "expandPx": 4}),
     ("S-Curve Film", {"featherCurve": 3, "width": 28, "alphaGamma": 1.3}),
     ("Mask Layer Variable", {"maskBlur": 6, "innerWidth": 8,
                              "outerWidth": 70, "seedThreshold": 40}),
     ("Edge Tint Rim", {"edgeColorAmt": 70, "edgeColor": "#7fd4ff",
                        "width": 22, "falloff": 1.8})],
    margin=256)

# ============================================================ RE:Fill
def fill_diffuse(step):
    return r"""
vec4 aurea_main(vec2 uv) {
    vec4 center = textureLod(fxa, uv, 0.0);
    if (center.a < 0.001) return center;
    vec3 sum = vec3(0.0); float wsum = 0.0;
    for (int j = -1; j <= 1; ++j) {
        for (int i = -1; i <= 1; ++i) {
            if (i == 0 && j == 0) continue;
            vec2 off = fx_uv(vec2(float(i), float(j)) * STEP);
            vec4 s = textureLod(fxa, rx_edge_uv(uv + off, edgeMode), 0.0);
            float w = (1.0 - s.a) / (1.0 + abs(float(i)) + abs(float(j)));
            sum += s.rgb * w; wsum += w;
        }
    }
    float cover = clamp(wsum * diffusionStrength / 100.0, 0.0, 1.0);
    vec3 filled = wsum > 0.001 ? sum / wsum : center.rgb;
    vec3 rgb = mix(center.rgb, filled, cover);
    float hole = center.a * (1.0 - cover * 0.85);
    return vec4(rgb, hole);
}
""".replace("STEP", repr(float(step)))

add("re-fill", "RE:Fill",
    "Fills holes and bad regions from a matte using multi-scale diffusion, "
    "mirror or clone sources, texture and grain matching, plus alpha "
    "operators. Large holes get smooth plausible fill, not content-aware "
    "synthesis; temporal fill uses the previous frame (history).",
    [E("holeSource", "Hole Source",
       ["Alpha", "Mask Layer", "Key Color", "Luma"], 0),
     F("threshold", "Hole Threshold (%)", 0, 100, 50, 1),
     LIMG("maskLayer", "Hole Mask Layer"),
     E("maskChannel", "Mask Channel", CHAN, 0),
     B("invertMask", "Invert Mask", False),
     COL("keyColor", "Key Color", "#00ff00"),
     F("keyTolerance", "Key Tolerance (%)", 0, 100, 25, 1),
     F("keySoftness", "Key Softness (%)", 0, 100, 20, 1),
     E("fillMethod", "Fill Method",
       ["Diffusion", "Nearest Edge", "Mirror", "Clone Offset",
        "Texture Transfer"], 0),
     F("diffusionStrength", "Diffusion Strength (%)", 0, 300, 120, 1),
     F("smoothness", "Fill Smoothness (px)", 0, 80, 8, 0.5),
     PT("cloneOffset", "Clone Offset", 0.15, 0.0),
     E("mirrorAxis", "Mirror Axis", ["Vertical", "Horizontal", "Both"], 0),
     F("textureAmt", "Texture Amount (%)", 0, 200, 45, 1),
     F("textureScale", "Texture Scale", 0.1, 8, 1, 0.05),
     F("detailAmt", "Detail Amount (%)", 0, 200, 60, 1),
     F("grainFill", "Fill Grain (%)", 0, 100, 12, 1),
     F("grainSize", "Fill Grain Size (px)", 0.5, 8, 1.5, 0.25),
     F("edgeBlend", "Edge Blend (px)", 0, 80, 6, 0.5),
     F("choke", "Mask Choke (px)", -40, 40, 0, 0.5),
     F("grow", "Mask Grow (px)", -40, 80, 0, 0.5),
     E("alphaOp", "Alpha Operator",
       ["Fill Alpha", "Keep Alpha", "Feather Alpha", "Shrink Alpha",
        "Grow Alpha"], 0),
     F("fillOpacity", "Fill Opacity (%)", 0, 100, 100, 1),
     F("colorMatch", "Color Match (%)", 0, 200, 70, 1),
     F("brightnessMatch", "Brightness Match (EV)", -2, 2, 0, 0.05),
     F("temporalFill", "Temporal Fill (%)", 0, 100, 0, 1),
     PT("historyOffset", "History Offset", 0.0, 0.0),
     F("seed", "Grain Seed", 0, 1000, 3, 1),
     E("edgeMode", "Edge Handling", EDGE, 1),
     I("qualityTaps", "Quality Taps", 4, 32, 16)],
    [P(r"""
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_src(uv);
    vec3 os = fx_straight(orig).rgb;
    float hole;
    if (holeSource < 0.5) {
        hole = orig.a < threshold / 100.0 ? 1.0 : 0.0;
    } else if (holeSource < 1.5 && maskLayer_connected) {
        vec4 m = textureLod(maskLayer, uv, 0.0);
        hole = rx_chan_of(m, maskChannel) > threshold / 100.0 ? 1.0 : 0.0;
    } else if (holeSource < 2.5) {
        float d = length(os - keyColor.rgb);
        hole = 1.0 - smoothstep(keyTolerance / 100.0,
            keyTolerance / 100.0 + max(keySoftness / 100.0, 0.01), d);
    } else {
        hole = fx_luma(os) < threshold / 100.0 ? 1.0 : 0.0;
    }
    if (invertMask > 0.5) hole = 1.0 - hole;
    // choke/grow by sampling the hole test at offsets is costly; use
    // alpha neighbourhood as a proxy for mask morphology
    if (abs(choke) > 0.1 || abs(grow) > 0.1) {
        vec4 bl = fx_blur_src(uv, abs(choke) + abs(grow), 12);
        float morph = smoothstep(0.3, 0.7, bl.a);
        hole = mix(hole, grow > choke ? max(hole, 1.0 - morph) :
                   min(hole, 1.0 - morph), 0.7);
    }
    return vec4(os, clamp(hole, 0.0, 1.0));
}
""", target="fxa"),
     P(fill_diffuse(48), target="fxb", inputs={"fxa": "fxa"}),
     P(fill_diffuse(16).replace("fxa", "fxb"), target="fxc",
       inputs={"fxb": "fxb"}),
     P(fill_diffuse(6).replace("fxa", "fxc"), target="fxd",
       inputs={"fxc": "fxc"}),
     P(fill_diffuse(2).replace("fxa", "fxd"), target="fxe",
       inputs={"fxd": "fxd"}),
     P(r"""
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_src(uv);
    vec3 os = fx_straight(orig).rgb;
    vec4 filled = textureLod(fxe, uv, 0.0);
    float holeEdge = edgeBlend > 0.5 ?
        fx_blur_tex(fxe, uv, edgeBlend, 16).a : filled.a;
    float hole = clamp(max(filled.a, holeEdge * 0.9), 0.0, 1.0);
    vec3 fillRgb = filled.rgb;
    if (smoothness > 0.5) {
        vec4 sm = fx_blur_tex(fxe, uv,
            smoothness, int(clamp(qualityTaps, 4.0, 32.0)));
        fillRgb = mix(fillRgb, sm.rgb, 0.65);
    }
    // alternate sources
    vec2 mirrorUv = uv;
    if (mirrorAxis < 0.5) mirrorUv.x = 1.0 - uv.x;
    else if (mirrorAxis < 1.5) mirrorUv.y = 1.0 - uv.y;
    else mirrorUv = 1.0 - uv;
    vec3 mirrorRgb = fx_straight(rx_src_e(mirrorUv, edgeMode)).rgb;
    vec3 cloneRgb = fx_straight(rx_src_e(uv + cloneOffset, edgeMode)).rgb;
    if (fillMethod > 0.5 && fillMethod < 1.5) {
        vec4 nearS = fx_blur_tex(fxe, uv, 24.0, 16);
        fillRgb = mix(fillRgb, nearS.rgb, 0.7);
    } else if (fillMethod > 1.5 && fillMethod < 2.5) {
        fillRgb = mix(fillRgb, mirrorRgb, 0.9);
    } else if (fillMethod > 2.5 && fillMethod < 3.5) {
        fillRgb = mix(fillRgb, cloneRgb, 0.9);
    }
    // texture / detail transfer from clone source high frequencies
    vec2 texUv = uv * textureScale + cloneOffset;
    vec4 texBlur = fx_blur_src(texUv, 6.0, 12);
    vec3 texDetail = fx_straight(rx_src_e(texUv, edgeMode)).rgb -
                     fx_straight(texBlur).rgb;
    float texW = textureAmt / 100.0 *
        (fillMethod > 3.5 ? 1.4 : 0.6);
    fillRgb += texDetail * texW * (detailAmt / 100.0);
    // colour match toward surrounding average
    vec4 surround = fx_blur_tex(fxe, uv, 60.0, 16);
    vec3 matchGain = clamp(surround.rgb / max(fillRgb, vec3(0.02)),
                           vec3(0.5), vec3(2.0));
    fillRgb *= mix(vec3(1.0), matchGain, colorMatch / 100.0 * 0.4);
    fillRgb *= pow(2.0, brightnessMatch);
    if (temporalFill > 0.5) {
        vec4 hist = textureLod(aurea_history, uv + historyOffset, 0.0);
        fillRgb = mix(fillRgb, fx_straight(hist).rgb,
                      temporalFill / 100.0 * hist.a);
    }
    if (grainFill > 0.5) {
        vec2 gp = floor(uv * aurea.region.zw / max(grainSize, 0.5)) +
                  vec2(seed * 9.1);
        fillRgb += (fx_hash(gp) - 0.5) * (grainFill / 100.0) * 0.22;
    }
    float w = hole * fillOpacity / 100.0;
    vec3 rgb = mix(os, fillRgb, w);
    float alpha = orig.a;
    if (alphaOp < 0.5) alpha = mix(orig.a, 1.0, w);
    else if (alphaOp > 1.5 && alphaOp < 2.5)
        alpha = mix(orig.a, 1.0, clamp(w * 0.8, 0.0, 1.0));
    else if (alphaOp > 2.5 && alphaOp < 3.5)
        alpha = orig.a * (1.0 - hole * 0.5);
    else if (alphaOp > 3.5) alpha = max(orig.a, hole);
    vec4 col = fx_out(vec4(max(rgb, vec3(0.0)), clamp(alpha, 0.0, 1.0)));
    return rx_tail(col, uv, orig, vec4(vec3(hole), 1.0));
}
""", inputs={"fxe": "fxe"})],
    [("Small Dust Holes", {"threshold": 60, "smoothness": 4,
                           "textureAmt": 30, "grainFill": 8}),
     ("Wire Removal Matte", {"holeSource": 1, "edgeBlend": 3,
                             "diffusionStrength": 160, "detailAmt": 80}),
     ("Green Screen Patch", {"holeSource": 2, "keyTolerance": 35,
                             "colorMatch": 110}),
     ("Mirror Fill", {"fillMethod": 2, "mirrorAxis": 0, "textureAmt": 20}),
     ("Clone Stamp Area", {"fillMethod": 3, "cloneOffset": [0.22, 0.05],
                           "detailAmt": 90}),
     ("Texture Transfer", {"fillMethod": 4, "textureAmt": 130,
                           "textureScale": 1.6, "grainFill": 16}),
     ("Temporal Repair", {"temporalFill": 85, "smoothness": 5,
                          "fillOpacity": 95}),
     ("Alpha Cleanup", {"alphaOp": 3, "choke": 4, "edgeBlend": 8}),
     ("Grow Alpha Fill", {"alphaOp": 4, "grow": 10, "smoothness": 14}),
     ("Large Smooth Hole", {"smoothness": 36, "diffusionStrength": 240,
                            "textureAmt": 15, "colorMatch": 120}),
     ("Film Scratch", {"holeSource": 3, "threshold": 18, "edgeBlend": 2,
                       "grainFill": 20, "detailAmt": 40}),
     ("Bright Sky Patch", {"brightnessMatch": 0.25, "colorMatch": 130,
                           "smoothness": 20}),
     ("Subtle Blend", {"fillOpacity": 65, "edgeBlend": 16,
                       "textureAmt": 55})],
    margin=128, uses=["history"])

# ============================================================ RE:Flex
FLEX_PTS = []
for _i, (_sx, _sy, _dx, _dy) in enumerate([
        (0.30, 0.35, 0.36, 0.32), (0.70, 0.35, 0.64, 0.32),
        (0.50, 0.55, 0.50, 0.62), (0.30, 0.75, 0.34, 0.78),
        (0.70, 0.75, 0.66, 0.78), (0.50, 0.25, 0.50, 0.20)], 1):
    FLEX_PTS.append(PT(f"s{_i}", f"From Point {_i}", _sx, _sy))
    FLEX_PTS.append(PT(f"d{_i}", f"To Point {_i}", _dx, _dy))

add("re-flex", "RE:Flex",
    "Warp and morph between hand-placed correspondence points with RBF "
    "interpolation and an optional destination layer dissolve. Spline "
    "guidance and automatic registration are approximated by up to six "
    "point pairs plus centroid auto-align.",
    [F("morph", "Morph (%)", 0, 100, 50, 1),
     E("mode", "Mode", ["Warp", "Morph", "Morph + Warp"], 1),
     LIMG("destLayer", "Destination Layer"),
     I("pointCount", "Point Pairs", 2, 6, 6)] + FLEX_PTS +
    [E("kernel", "Interpolation Kernel",
       ["Gaussian RBF", "Thin Plate", "Inverse Distance", "Linear"], 0),
     F("radius", "Influence Radius (px)", 10, 1200, 320, 5),
     F("smoothK", "Smoothness", 0, 2, 0.6, 0.05),
     F("anchor", "Anchor Strength (%)", 0, 200, 35, 1),
     F("dissolveSharp", "Dissolve Sharpness", 0.2, 4, 1, 0.05),
     B("showPoints", "Show Points", False),
     F("pointSize", "Point Size (px)", 2, 60, 12, 1),
     COL("pointColor", "Point Color", "#ffcc00"),
     F("autoAlign", "Auto Align (%)", 0, 100, 30, 1),
     F("warpAmtX", "Warp Amount X (%)", -200, 200, 100, 1),
     F("warpAmtY", "Warp Amount Y (%)", -200, 200, 100, 1),
     F("rotationAmt", "Rotation Amount (%)", -200, 200, 100, 1),
     F("scaleAmt", "Scale Amount (%)", -200, 200, 100, 1),
     F("edgeStretch", "Edge Stretch (%)", 0, 200, 40, 1),
     E("bgFill", "Background Fill",
       ["Transparent", "Edge Extend", "Mirror", "Destination"], 1),
     F("destMix", "Destination Mix (%)", 0, 200, 100, 1),
     B("alphaMorph", "Morph Alpha", True),
     F("detailPreserve", "Detail Preservation (%)", 0, 100, 25, 1),
     E("edgeMode", "Edge Handling", EDGE, 1),
     I("qualityTaps", "Quality Taps", 1, 16, 4)],
    [P(r"""
vec2 flex_src_pt(int i) {
    if (i == 0) return s1; if (i == 1) return s2; if (i == 2) return s3;
    if (i == 3) return s4; if (i == 4) return s5; return s6;
}
vec2 flex_dst_pt(int i) {
    if (i == 0) return d1; if (i == 1) return d2; if (i == 2) return d3;
    if (i == 3) return d4; if (i == 4) return d5; return d6;
}
float flex_weight(float distPx) {
    float r = max(radius, 1.0);
    if (kernel < 0.5)
        return exp(-pow(distPx / r, 2.0) * (1.5 - smoothK));
    if (kernel < 1.5) {
        float t = distPx / r + 0.05;
        return max(1.2 - t * t * log(t + 1.0), 0.0);
    }
    if (kernel < 2.5)
        return 1.0 / (1.0 + pow(distPx / r, 2.0 + smoothK * 2.0));
    return clamp(1.0 - distPx / r, 0.0, 1.0);
}
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_src(uv);
    float m = morph / 100.0;
    int count = int(clamp(pointCount, 2.0, 6.0));
    vec2 px = fx_px(uv);
    vec2 disp = vec2(0.0); float wsum = anchor / 100.0;
    vec2 centS = vec2(0.0); vec2 centD = vec2(0.0);
    for (int i = 0; i < 6; ++i) {
        if (i >= count) break;
        vec2 sp = fx_px(flex_src_pt(i));
        vec2 dp = fx_px(flex_dst_pt(i));
        centS += sp; centD += dp;
        vec2 mid = mix(sp, dp, m);
        float w = flex_weight(length(px - mid));
        disp += w * (dp - sp);
        wsum += w;
    }
    disp /= max(wsum, 1e-4);
    vec2 centShift = (centD - centS) / float(count);
    disp += centShift * (autoAlign / 100.0) * 0.35;
    // rotation / scale about centroid from point spread change
    float ang = atan(centShift.y, centShift.x + 1e-4) * 0.02 *
                (rotationAmt / 100.0);
    vec2 rel = px - centS / float(count);
    vec2 rotDisp = fx_rot(rel, ang * m) - rel;
    disp += rotDisp + rel * (scaleAmt / 100.0 - 1.0) * 0.03 * m;
    disp *= vec2(warpAmtX, warpAmtY) / 100.0;
    float edgeFade = mix(1.0, 0.35, edgeStretch / 100.0 *
        smoothstep(0.35, 0.75, length(uv - 0.5)));
    disp *= edgeFade;
    float warpT = mode < 0.5 ? 1.0 : m;
    vec2 srcUv = uv - fx_uv(disp * warpT);
    vec2 dstUv = uv + fx_uv(disp * (1.0 - warpT));
    float sampleMode = bgFill > 0.5 && bgFill < 1.5 ? 1.0 :
                       (bgFill > 1.5 && bgFill < 2.5 ? 2.0 : edgeMode);
    int taps = int(clamp(qualityTaps, 1.0, 16.0));
    vec4 srcC = vec4(0.0);
    for (int i = 0; i < 16; ++i) {
        if (i >= taps) break;
        float a = float(i) * 2.39996323;
        vec2 jit = taps > 1 ? fx_uv(vec2(cos(a), sin(a)) * 0.7) : vec2(0.0);
        srcC += rx_src_e(srcUv + jit, sampleMode);
    }
    srcC /= float(taps);
    vec4 dstC = srcC;
    if (destLayer_connected) {
        dstC = textureLod(destLayer, rx_edge_uv(dstUv, sampleMode), 0.0);
    } else if (bgFill > 2.5) {
        dstC = rx_src_e(dstUv, sampleMode);
    }
    float dissolve = mode < 0.5 ? 0.0 :
        clamp(pow(m, dissolveSharp) * destMix / 100.0, 0.0, 1.0);
    if (mode > 1.5) dissolve *= 0.85;
    vec4 col = mix(srcC, dstC, dissolve);
    if (alphaMorph < 0.5) col.a = srcC.a;
    if (detailPreserve > 0.5) {
        vec4 bl = fx_blur_src(srcUv, 3.0, 12);
        vec3 hp = fx_straight(srcC).rgb - fx_straight(bl).rgb;
        col.rgb += hp * col.a * (detailPreserve / 100.0) * 0.7;
    }
    if (showPoints > 0.5) {
        for (int i = 0; i < 6; ++i) {
            if (i >= count) break;
            vec2 mid = mix(flex_src_pt(i), flex_dst_pt(i), m);
            float d = length((uv - mid) * aurea.region.zw);
            float ring = smoothstep(pointSize, pointSize * 0.7, d) -
                         smoothstep(pointSize * 0.55, pointSize * 0.35, d);
            col = mix(col, vec4(pointColor.rgb, 1.0), clamp(ring, 0.0, 1.0));
            float dS = length((uv - flex_src_pt(i)) * aurea.region.zw);
            col = mix(col, vec4(1.0, 0.15, 0.15, 1.0),
                      smoothstep(5.0, 3.0, dS) * 0.9);
            float dD = length((uv - flex_dst_pt(i)) * aurea.region.zw);
            col = mix(col, vec4(1.0, 0.9, 0.1, 1.0),
                      smoothstep(5.0, 3.0, dD) * 0.9);
        }
    }
    return rx_tail(col, uv, orig, col - orig);
}
""")],
    [("Face Morph Mid", {"morph": 50, "radius": 260, "showPoints": False}),
     ("Warp Only Smile", {"mode": 0, "morph": 35, "radius": 200,
                          "anchor": 60}),
     ("Full Morph End", {"morph": 92, "dissolveSharp": 1.6,
                         "destMix": 110}),
     ("Thin Plate Smooth", {"kernel": 1, "smoothK": 1.1, "radius": 520}),
     ("Local Inverse Dist", {"kernel": 2, "radius": 150, "anchor": 80}),
     ("Linear Mesh Feel", {"kernel": 3, "radius": 420, "smoothK": 0.2}),
     ("Show Guide Points", {"showPoints": True, "pointSize": 16,
                            "morph": 40}),
     ("Exaggerated Warp", {"mode": 2, "warpAmtX": 160, "warpAmtY": 140,
                           "morph": 65}),
     ("Subtle Beauty Warp", {"mode": 0, "morph": 18, "radius": 380,
                             "detailPreserve": 55}),
     ("Auto Align Morph", {"autoAlign": 90, "morph": 55, "anchor": 15}),
     ("Mirror Background", {"bgFill": 2, "morph": 70, "edgeStretch": 80}),
     ("Two Point Stretch", {"pointCount": 2, "radius": 700,
                            "warpAmtX": 130}),
     ("Dissolve Heavy", {"morph": 60, "dissolveSharp": 0.5,
                         "destMix": 150, "alphaMorph": False})],
    margin=256)

# ============================================================ RE:Lens
PROJ = ["Rectilinear", "Fisheye Equidistant", "Fisheye Equisolid",
        "LatLong 360", "LatLong 180", "Super Fisheye", "Little Planet",
        "Mirror Ball"]
add("re-lens", "RE:Lens",
    "Converts between rectilinear, fisheye, super-fisheye, LatLong 360/"
    "180, little-planet and mirror-ball projections with pan/tilt/roll, "
    "undistortion, flatten and chromatic-fringe controls. Stabilization "
    "is a manual counter-rotation amount, not camera tracking.",
    [E("inProj", "Input Projection", PROJ, 1),
     F("inFov", "Input FOV (deg)", 20, 360, 180, 1),
     E("outProj", "Output Projection", PROJ, 0),
     F("outFov", "Output FOV (deg)", 20, 360, 120, 1),
     ANG("pan", "Pan", 0), ANG("tilt", "Tilt", 0), ANG("roll", "Roll", 0),
     PT("inShift", "Input Shift", 0.5, 0.5),
     PT("outShift", "Output Shift", 0.5, 0.5),
     F("inScale", "Input Scale (%)", 10, 400, 100, 1),
     F("outScale", "Output Scale (%)", 10, 400, 100, 1),
     F("undistort1", "Undistort 1", -2, 2, 0, 0.01),
     F("undistort2", "Undistort 2", -2, 2, 0, 0.01),
     F("flattenX", "Flatten X (%)", -100, 200, 0, 1),
     F("flattenY", "Flatten Y (%)", -100, 200, 0, 1),
     F("barrel", "Barrel Correction", -1, 1, 0, 0.01),
     F("pincushion", "Pincushion Correction", -1, 1, 0, 0.01),
     F("perspX", "Perspective X", -1, 1, 0, 0.01),
     F("perspY", "Perspective Y", -1, 1, 0, 0.01),
     F("cornerStretch", "Corner Stretch Reduce (%)", 0, 100, 20, 1),
     F("chromaAberr", "Chromatic Aberration (px)", -40, 40, 0, 0.5),
     F("vignetteCorrect", "Vignette Correction (%)", -100, 200, 0, 1),
     PT("centerPoint", "Lens Center", 0.5, 0.5),
     F("aspectCorrect", "Aspect Correction", 0.25, 4, 1, 0.01),
     F("horizonLevel", "Horizon Level (deg)", -45, 45, 0, 0.5),
     F("stabilizeAmt", "Stabilize Amount (%)", 0, 100, 0, 1),
     F("sharpenAmt", "Adaptive Sharpen (%)", 0, 200, 25, 1),
     F("softenAmt", "Adaptive Soften (px)", 0, 20, 0, 0.25),
     F("fovCurve", "FOV Curve", 0.3, 3, 1, 0.01),
     F("planetScale", "Little Planet Scale (%)", 10, 400, 100, 1),
     F("mirrorRadius", "Mirror Ball Radius (%)", 10, 200, 90, 1),
     E("edgeMode", "Edge Handling", EDGE, 0),
     I("qualityTaps", "Quality Taps", 1, 16, 4)],
    [P(r"""
vec3 lens_ray_from_out(vec2 p, float proj, float fovDeg) {
    float fov = radians(clamp(fovDeg, 5.0, 360.0));
    float r = length(p);
    if (proj < 0.5) {                       // rectilinear
        float f = 1.0 / tan(fov * 0.5);
        return normalize(vec3(p.x, -p.y, f));
    }
    if (proj < 1.5 || proj > 4.5 && proj < 5.5) {  // equidistant/super
        float theta = r * fov * 0.5;
        vec2 dir = r > 1e-5 ? p / r : vec2(0.0);
        return vec3(dir.x * sin(theta), -dir.y * sin(theta), cos(theta));
    }
    if (proj < 2.5) {                       // equisolid
        float s = clamp(r * sin(fov * 0.25), 0.0, 1.0);
        float theta = 2.0 * asin(s);
        vec2 dir = r > 1e-5 ? p / r : vec2(0.0);
        return vec3(dir.x * sin(theta), -dir.y * sin(theta), cos(theta));
    }
    if (proj < 4.5) {                       // latlong
        float span = proj < 3.5 ? 6.2831853 : 3.14159265;
        float lon = p.x * span * 0.5;
        float lat = -p.y * 3.14159265 * 0.5;
        return vec3(sin(lon) * cos(lat), sin(lat), cos(lon) * cos(lat));
    }
    if (proj < 6.5) {                       // little planet (stereo)
        vec2 q = p * (planetScale / 100.0);
        float r2 = dot(q, q);
        return normalize(vec3(2.0 * q.x, r2 - 1.0, -2.0 * q.y));
    }
    // mirror ball
    vec2 q = p / max(mirrorRadius / 100.0, 0.05);
    float r2 = clamp(dot(q, q), 0.0, 1.0);
    vec3 n = vec3(q.x, -q.y, sqrt(max(1.0 - r2, 0.0)));
    return normalize(reflect(vec3(0.0, 0.0, -1.0), n));
}
vec2 lens_project_in(vec3 ray, float proj, float fovDeg) {
    float fov = radians(clamp(fovDeg, 5.0, 360.0));
    float theta = acos(clamp(ray.z, -1.0, 1.0));
    vec2 dir = length(ray.xy) > 1e-5 ? normalize(ray.xy) : vec2(0.0);
    dir.y = -dir.y;
    if (proj < 0.5) {
        float f = 1.0 / tan(fov * 0.5);
        return vec2(ray.x, -ray.y) / max(ray.z, 0.02) / f;
    }
    if (proj < 1.5 || proj > 4.5 && proj < 5.5)
        return dir * (theta / (fov * 0.5));
    if (proj < 2.5)
        return dir * (sin(theta * 0.5) / max(sin(fov * 0.25), 0.01));
    if (proj < 4.5) {
        float span = proj < 3.5 ? 6.2831853 : 3.14159265;
        float lon = atan(ray.x, ray.z);
        float lat = asin(clamp(ray.y, -1.0, 1.0));
        return vec2(lon / (span * 0.5), -lat / (3.14159265 * 0.5));
    }
    if (proj < 6.5) {
        float d = max(1.0 - ray.y, 0.02);
        return vec2(ray.x, -ray.z) / d * (100.0 / max(planetScale, 1.0));
    }
    vec3 n = normalize(ray + vec3(0.0, 0.0, 1.0));
    return vec2(n.x, -n.y) * (mirrorRadius / 100.0);
}
vec3 lens_rotate(vec3 v, float yaw, float pitch, float rollA) {
    float cy = cos(yaw); float sy = sin(yaw);
    v = vec3(cy * v.x + sy * v.z, v.y, -sy * v.x + cy * v.z);
    float cp = cos(pitch); float sp = sin(pitch);
    v = vec3(v.x, cp * v.y - sp * v.z, sp * v.y + cp * v.z);
    float cr = cos(rollA); float sr = sin(rollA);
    v = vec3(cr * v.x - sr * v.y, sr * v.x + cr * v.y, v.z);
    return v;
}
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_src(uv);
    float asp = aurea.region.z / max(aurea.region.w, 1.0);
    vec2 p = (uv - outShift) * 2.0;
    p.x *= asp * aspectCorrect;
    p /= max(outScale / 100.0, 0.01);
    p = pow(abs(p), vec2(fovCurve)) * sign(p) *
        pow(1.0, 1.0 - fovCurve);
    vec3 ray = lens_ray_from_out(p, outProj, outFov);
    float stab = stabilizeAmt / 100.0;
    float wob = sin(aurea.time.x * 2.1) * 0.01 * stab;
    ray = lens_rotate(ray, pan + wob, tilt + wob * 0.7,
                      roll + radians(horizonLevel));
    vec2 q = lens_project_in(ray, inProj, inFov);
    // undistortion polynomial + barrel/pincushion + flatten
    float r2 = dot(q, q);
    float poly = 1.0 + undistort1 * r2 + undistort2 * r2 * r2 +
                 barrel * r2 - pincushion * r2 * r2;
    q *= poly;
    q.x *= 1.0 + flattenX / 100.0 * r2 * 0.5;
    q.y *= 1.0 + flattenY / 100.0 * r2 * 0.5;
    q += vec2(perspX, perspY) * r2 * 0.4;
    float corner = smoothstep(0.6, 1.6, length(q));
    q *= 1.0 - corner * cornerStretch / 100.0 * 0.18;
    q.x /= max(asp * aspectCorrect, 0.01);
    q *= max(inScale / 100.0, 0.01);
    vec2 srcUv = centerPoint + (inShift - 0.5) + q * 0.5;
    int taps = int(clamp(qualityTaps, 1.0, 16.0));
    vec4 col = vec4(0.0);
    vec2 caOff = fx_uv(normalize(uv - centerPoint + vec2(1e-4)) *
                       chromaAberr);
    for (int i = 0; i < 16; ++i) {
        if (i >= taps) break;
        float a = float(i) * 2.39996323;
        vec2 jit = taps > 1 ? fx_uv(vec2(cos(a), sin(a)) * 0.8) : vec2(0.0);
        vec4 s = rx_src_e(srcUv + jit, edgeMode);
        if (abs(chromaAberr) > 0.05) {
            s.r = rx_src_e(srcUv + jit + caOff, edgeMode).r;
            s.b = rx_src_e(srcUv + jit - caOff, edgeMode).b;
        }
        col += s;
    }
    col /= float(taps);
    if (softenAmt > 0.05) {
        vec4 bl = fx_blur_src(srcUv, softenAmt, 12);
        col = mix(col, bl, 0.5);
    }
    if (sharpenAmt > 0.5) {
        vec4 bl = fx_blur_src(srcUv, 2.5, 12);
        col.rgb += (col.rgb - bl.rgb) * (sharpenAmt / 100.0) * 0.5;
    }
    float vig = 1.0 + vignetteCorrect / 100.0 *
                smoothstep(0.2, 1.2, length(q));
    col.rgb *= vig;
    return rx_tail(col, uv, orig, col - orig);
}
""")],
    [("Defish Action Cam", {"inProj": 1, "inFov": 170, "outProj": 0,
                            "outFov": 110, "sharpenAmt": 40}),
     ("LatLong To 2D", {"inProj": 3, "inFov": 360, "outProj": 0,
                        "outFov": 90, "pan": 30}),
     ("2D To LatLong", {"inProj": 0, "inFov": 100, "outProj": 3,
                        "outFov": 360}),
     ("Little Planet", {"inProj": 3, "inFov": 360, "outProj": 6,
                        "planetScale": 130, "tilt": -20}),
     ("SuperFisheye To 360", {"inProj": 5, "inFov": 260, "outProj": 3,
                              "outFov": 360, "flattenY": 25}),
     ("Dome Fisheye Out", {"inProj": 3, "inFov": 360, "outProj": 1,
                           "outFov": 180}),
     ("Equisolid Correct", {"inProj": 2, "inFov": 185, "outProj": 0,
                            "outFov": 125, "undistort1": 0.12}),
     ("Barrel Fix Zoom", {"inProj": 0, "inFov": 80, "outProj": 0,
                          "outFov": 80, "barrel": -0.18, "chromaAberr": 2}),
     ("Mirror Ball View", {"inProj": 7, "inFov": 300, "outProj": 0,
                           "outFov": 100, "mirrorRadius": 85}),
     ("VR Pan Tilt Move", {"inProj": 3, "inFov": 360, "outProj": 0,
                           "outFov": 100, "pan": -45, "tilt": 15,
                           "roll": 5}),
     ("Wide Rectilinear", {"inProj": 1, "inFov": 190, "outProj": 0,
                           "outFov": 150, "cornerStretch": 55}),
     ("180 VR To Flat", {"inProj": 4, "inFov": 180, "outProj": 0,
                         "outFov": 105}),
     ("Horizon Level Fix", {"inProj": 1, "inFov": 175, "outProj": 0,
                            "outFov": 115, "horizonLevel": -6,
                            "vignetteCorrect": 35})],
    margin=64)

# ============================================================ RE:Map
add("re-map", "RE:Map",
    "Professional UV remapping, inverse UV and displacement from a map "
    "layer's channels, with tiling, wrapping, procedural fallback maps "
    "and map-derived shading. Without a map layer a procedural map is "
    "generated so the effect is usable immediately.",
    [E("mapMode", "Map Mode",
       ["UV Map", "Displacement", "Inverse UV", "UV + Displacement"], 0),
     LIMG("mapLayer", "UV Map Layer"),
     LIMG("sourceLayer", "Source Image Layer"),
     E("uChannel", "U Channel", ["Red", "Green", "Blue", "Alpha"], 0),
     E("vChannel", "V Channel", ["Red", "Green", "Blue", "Alpha"], 1),
     B("flipU", "Flip U", False), B("flipV", "Flip V", True),
     F("tileU", "Tile U", 0.05, 32, 1, 0.05),
     F("tileV", "Tile V", 0.05, 32, 1, 0.05),
     F("offsetU", "Offset U", -4, 4, 0, 0.01),
     F("offsetV", "Offset V", -4, 4, 0, 0.01),
     ANG("rotation", "UV Rotation", 0),
     E("wrapMode", "Wrap Mode", EDGE, 3),
     F("uvScale", "UV Scale (%)", 1, 800, 100, 1),
     F("uvBias", "UV Bias", -1, 1, 0, 0.01),
     F("dispAmt", "Displacement Amount (px)", -400, 400, 40, 1),
     E("dispChannel", "Displacement Channel", CHAN, 4),
     F("dispCenter", "Displacement Center", 0, 1, 0.5, 0.01),
     LIMG("shadingLayer", "Shading Layer"),
     F("shadingAmt", "Shading Amount (%)", 0, 200, 0, 1),
     E("shadingChannel", "Shading Channel", CHAN, 4),
     E("alphaMode", "Alpha Mode",
       ["From Source", "From Map", "Multiply", "Opaque"], 0),
     F("normalAmt", "Normal Shading (%)", 0, 200, 0, 1),
     ANG("lightAngle", "Light Angle", -45),
     F("lightElev", "Light Elevation (deg)", 0, 90, 45, 1),
     F("mapBlur", "Map Blur (px)", 0, 60, 0, 0.5),
     F("bilinearSoft", "Sampling Softness (px)", 0, 20, 0, 0.25),
     PT("centerPoint", "Map Center", 0.5, 0.5),
     F("perspAmt", "Perspective Amount (%)", -100, 100, 0, 1),
     E("procMap", "Procedural Map (no layer)",
       ["Gradient", "Radial", "Noise Flow", "Waves", "Checker Warp"], 2),
     F("procScale", "Procedural Scale", 0.1, 20, 3, 0.1),
     F("procAmt", "Procedural Amount (%)", 0, 200, 60, 1),
     E("edgeMode", "Edge Handling", EDGE, 1),
     I("qualityTaps", "Quality Taps", 1, 16, 4)],
    [P(r"""
float map_chan(vec4 c, float ch) {
    vec4 s = fx_straight(c);
    if (ch < 0.5) return s.r;
    if (ch < 1.5) return s.g;
    if (ch < 2.5) return s.b;
    return c.a;
}
vec2 map_uv_at(vec2 uv) {
    vec2 m;
    if (mapLayer_connected) {
        vec2 mapUv = rx_edge_uv(uv, edgeMode);
        vec4 mc = mapBlur > 0.5 ? fx_blur_tex(mapLayer, mapUv, mapBlur, 12) :
                  textureLod(mapLayer, mapUv, 0.0);
        m = vec2(map_chan(mc, uChannel), map_chan(mc, vChannel));
    } else {
        vec2 p = (uv - centerPoint) * procScale;
        float amt = procAmt / 100.0;
        if (procMap < 0.5) m = uv;
        else if (procMap < 1.5) {
            float r = length(p);
            m = centerPoint + (uv - centerPoint) *
                (1.0 + amt * 0.4 * sin(r * 6.2831));
        } else if (procMap < 2.5) {
            m = uv + vec2(fx_noise(p * 2.0 + 3.7) - 0.5,
                          fx_noise(p * 2.0 + 9.1) - 0.5) * 0.25 * amt;
        } else if (procMap < 3.5) {
            m = uv + vec2(sin(p.y * 6.2831), cos(p.x * 6.2831)) *
                0.03 * amt;
        } else {
            vec2 cell = floor(uv * procScale * 4.0);
            m = uv + (fx_hash2(cell) - 0.5) * 0.08 * amt;
        }
    }
    if (flipU > 0.5) m.x = 1.0 - m.x;
    if (flipV > 0.5) m.y = 1.0 - m.y;
    m = centerPoint + fx_rot(m - centerPoint, rotation);
    m = (m - centerPoint) * (uvScale / 100.0) + centerPoint + uvBias;
    m = m * vec2(tileU, tileV) + vec2(offsetU, offsetV);
    float persp = 1.0 + perspAmt / 100.0 * (uv.y - 0.5);
    m.x = centerPoint.x + (m.x - centerPoint.x) * persp;
    return m;
}
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_src(uv);
    vec2 mUv = map_uv_at(uv);
    vec2 srcUv = uv;
    if (mapMode < 0.5) srcUv = mUv;
    else if (mapMode > 1.5 && mapMode < 2.5)
        srcUv = uv + (uv - mUv);                    // inverse UV
    else if (mapMode > 2.5) srcUv = mUv;
    if (mapMode > 0.5 && mapMode < 1.5 || mapMode > 2.5) {
        float d = 0.0;
        if (mapLayer_connected) {
            vec4 mc = textureLod(mapLayer, uv, 0.0);
            d = rx_chan_of(mc, dispChannel);
        } else {
            d = fx_noise((uv - centerPoint) * procScale * 2.0);
        }
        vec2 grad = vec2(d - dispCenter);
        vec2 e = fx_uv(vec2(2.0, 0.0));
        float dx = fx_noise((uv + e - centerPoint) * procScale * 2.0);
        float dy = fx_noise((uv + e.yx - centerPoint) * procScale * 2.0);
        grad = vec2(dx - d, dy - d) * 4.0 + (d - dispCenter);
        srcUv += fx_uv(grad * dispAmt);
    }
    int taps = int(clamp(qualityTaps, 1.0, 16.0));
    vec4 col = vec4(0.0);
    for (int i = 0; i < 16; ++i) {
        if (i >= taps) break;
        float a = float(i) * 2.39996323;
        vec2 jit = fx_uv(vec2(cos(a), sin(a)) *
                         max(bilinearSoft, taps > 1 ? 0.7 : 0.0));
        vec2 sUv = rx_edge_uv(srcUv + jit, wrapMode);
        col += sourceLayer_connected ?
            textureLod(sourceLayer, sUv, 0.0) :
            textureLod(aurea_source, sUv, 0.0);
    }
    col /= float(taps);
    if (shadingAmt > 0.5) {
        float sh;
        if (shadingLayer_connected) {
            sh = rx_chan_of(textureLod(shadingLayer, uv, 0.0),
                            shadingChannel);
        } else if (mapLayer_connected) {
            sh = rx_chan_of(textureLod(mapLayer, uv, 0.0),
                            shadingChannel);
        } else {
            sh = fx_luma(fx_straight(col).rgb);
        }
        col.rgb *= mix(1.0, sh * 2.0, shadingAmt / 100.0 * 0.6);
    }
    if (normalAmt > 0.5) {
        vec2 e = fx_uv(vec2(3.0, 0.0));
        float hx = map_uv_at(uv + e).x - map_uv_at(uv - e).x;
        float hy = map_uv_at(uv + e.yx).y - map_uv_at(uv - e.yx).y;
        vec3 n = normalize(vec3(-hx * 8.0, -hy * 8.0, 1.0));
        vec2 ld = fx_dir(lightAngle);
        vec3 l = normalize(vec3(ld.x, ld.y,
                                tan(radians(clamp(lightElev, 1.0, 89.0)))));
        float diff = clamp(dot(n, l), 0.0, 1.5);
        col.rgb *= mix(1.0, diff, normalAmt / 100.0 * 0.7);
    }
    float alpha = col.a;
    if (alphaMode > 0.5 && alphaMode < 1.5 && mapLayer_connected)
        alpha = textureLod(mapLayer, uv, 0.0).a;
    else if (alphaMode > 1.5 && alphaMode < 2.5 && mapLayer_connected)
        alpha = col.a * textureLod(mapLayer, uv, 0.0).a;
    else if (alphaMode > 2.5) alpha = 1.0;
    col = vec4(col.rgb * (alpha / max(col.a, 1e-4)), alpha);
    vec4 diff = vec4(abs(srcUv - uv) * 4.0, 0.0, 1.0);
    return rx_tail(col, uv, orig, diff);
}
""")],
    [("UV Pass Rerender", {"mapMode": 0, "flipV": True, "wrapMode": 0}),
     ("Displacement Glass", {"mapMode": 1, "dispAmt": 70, "procMap": 2,
                             "procScale": 4}),
     ("Inverse UV Undo", {"mapMode": 2, "uvScale": 100}),
     ("Tiled Texture Wrap", {"tileU": 3, "tileV": 3, "wrapMode": 3,
                             "procMap": 0}),
     ("Noise Flow Warp", {"procMap": 2, "procAmt": 120, "procScale": 5,
                          "mapMode": 0}),
     ("Radial Ripple Map", {"procMap": 1, "procAmt": 90, "procScale": 2}),
     ("Wave Distortion", {"procMap": 3, "procAmt": 80, "procScale": 6}),
     ("Checker Shatter", {"procMap": 4, "procAmt": 110, "procScale": 3}),
     ("Shaded Relief", {"normalAmt": 90, "shadingAmt": 60,
                        "lightAngle": -60, "mapMode": 3, "dispAmt": 30}),
     ("Rotated UV", {"rotation": 35, "uvScale": 80, "wrapMode": 2}),
     ("Perspective Floor", {"perspAmt": 70, "tileV": 4, "procMap": 0,
                            "wrapMode": 3}),
     ("Soft Map Blur", {"mapBlur": 18, "bilinearSoft": 4, "mapMode": 0}),
     ("Alpha From Map", {"alphaMode": 1, "mapMode": 0, "flipU": True})],
    margin=256)

# ============================================================ RE:Match
add("re-match", "RE:Match",
    "Matches colour and texture of this shot to a reference layer or "
    "target colours using global and local mean/contrast statistics, "
    "with highlight, shadow and skin protection. Statistics are frame-"
    "local approximations; temporal smoothing uses history.",
    [LIMG("refLayer", "Reference Layer"),
     F("amount", "Match Amount (%)", 0, 200, 100, 1),
     E("matchMode", "Match Method",
       ["Mean", "Mean + Contrast", "Color Transfer", "Texture Match",
        "Black/White Points"], 1),
     F("lumaAmt", "Luma Match (%)", 0, 200, 100, 1),
     F("chromaAmt", "Chroma Match (%)", 0, 200, 90, 1),
     F("redAmt", "Red Match (%)", 0, 200, 100, 1),
     F("greenAmt", "Green Match (%)", 0, 200, 100, 1),
     F("blueAmt", "Blue Match (%)", 0, 200, 100, 1),
     F("blackMatch", "Black Point Match (%)", 0, 200, 60, 1),
     F("whiteMatch", "White Point Match (%)", 0, 200, 60, 1),
     F("gammaMatch", "Gamma Match (%)", 0, 200, 50, 1),
     F("saturationMatch", "Saturation Match (%)", 0, 200, 70, 1),
     F("hueMatch", "Hue Match (%)", 0, 200, 40, 1),
     F("localAmt", "Local Match (%)", 0, 200, 35, 1),
     F("localSize", "Local Area Size (px)", 10, 800, 180, 5),
     PT("cropCenter", "Crop Window Center", 0.5, 0.5),
     F("cropSize", "Crop Window Size (%)", 5, 200, 100, 1),
     F("cropSoft", "Crop Window Softness (px)", 0, 300, 60, 1),
     F("statsRadius", "Statistics Radius (px)", 40, 1200, 600, 10),
     F("highlightProtect", "Highlight Protection (%)", 0, 100, 40, 1),
     F("shadowProtect", "Shadow Protection (%)", 0, 100, 30, 1),
     F("skinProtect", "Skin Tone Protection (%)", 0, 100, 35, 1),
     F("textureAmt", "Texture Transfer (%)", 0, 200, 0, 1),
     F("textureRadius", "Texture Radius (px)", 1, 60, 6, 0.5),
     F("grainMatch", "Grain Match (%)", 0, 100, 0, 1),
     F("contrastCurve", "Contrast Curve", 0.4, 2.5, 1, 0.01),
     COL("targetColor", "Target Mean Color", "#6b6f66"),
     COL("targetBlack", "Target Black Color", "#0a0a0a"),
     COL("targetWhite", "Target White Color", "#f2f2f2"),
     F("refMix", "Reference vs Target (%)", 0, 100, 100, 1),
     F("temporalSmooth", "Temporal Smoothing (%)", 0, 100, 30, 1),
     E("edgeMode", "Edge Handling", EDGE, 1),
     I("qualityTaps", "Quality Taps", 8, 32, 24)],
    [P(r"""
vec4 aurea_main(vec2 uv) {
    // source statistics: mean rgb, mean squared luma in alpha
    vec3 sum = vec3(0.0); float sq = 0.0; float wsum = 0.0;
    int taps = int(clamp(qualityTaps, 8.0, 32.0));
    for (int i = 0; i < 32; ++i) {
        if (i >= taps) break;
        float t = (float(i) + 0.5) / float(taps);
        float a = float(i) * 2.39996323;
        vec2 suv = cropCenter + fx_uv(vec2(cos(a), sin(a)) *
                   statsRadius * sqrt(t) * cropSize / 100.0);
        vec4 s = rx_src_e(suv, edgeMode);
        vec3 ss = fx_straight(s).rgb;
        float w = exp(-1.6 * t);
        sum += ss * w; sq += pow(fx_luma(ss), 2.0) * w; wsum += w;
    }
    return vec4(sum / wsum, sq / wsum);
}
""", target="fxa", scale=0.25),
     P(r"""
vec4 aurea_main(vec2 uv) {
    vec3 sum = vec3(0.0); float sq = 0.0; float wsum = 0.0;
    int taps = int(clamp(qualityTaps, 8.0, 32.0));
    for (int i = 0; i < 32; ++i) {
        if (i >= taps) break;
        float t = (float(i) + 0.5) / float(taps);
        float a = float(i) * 2.39996323 + 0.7;
        vec2 suv = cropCenter + fx_uv(vec2(cos(a), sin(a)) *
                   statsRadius * sqrt(t) * cropSize / 100.0);
        vec3 ss;
        if (refLayer_connected) {
            vec4 s = textureLod(refLayer, rx_edge_uv(suv, edgeMode), 0.0);
            ss = fx_straight(s).rgb;
        } else {
            ss = targetColor.rgb;
        }
        float w = exp(-1.6 * t);
        sum += ss * w; sq += pow(fx_luma(ss), 2.0) * w; wsum += w;
    }
    vec3 mean = sum / wsum;
    mean = mix(targetColor.rgb, mean, refMix / 100.0);
    return vec4(mean, sq / wsum);
}
""", target="fxb", scale=0.25),
     P(r"""
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_src(uv);
    vec3 os = fx_straight(orig).rgb;
    vec4 srcStat = textureLod(fxa, uv, 0.0);
    vec4 refStat = textureLod(fxb, uv, 0.0);
    vec4 localSrc = fx_blur_tex(fxa, uv, localSize * 0.25, 16);
    vec4 localRef = fx_blur_tex(fxb, uv, localSize * 0.25, 16);
    vec3 srcMean = mix(srcStat.rgb, localSrc.rgb, localAmt / 200.0);
    vec3 refMean = mix(refStat.rgb, localRef.rgb, localAmt / 200.0);
    float srcStd = sqrt(max(srcStat.a -
        pow(fx_luma(srcStat.rgb), 2.0), 0.0004));
    float refStd = sqrt(max(refStat.a -
        pow(fx_luma(refStat.rgb), 2.0), 0.0004));
    float amt = amount / 100.0;
    vec3 rgb = os;
    if (matchMode < 0.5) {                        // mean shift
        rgb = os + (refMean - srcMean) * amt;
    } else if (matchMode < 2.5) {                 // mean+contrast/transfer
        float stdGain = clamp(refStd / srcStd, 0.4, 2.5);
        vec3 gain = clamp(refMean / max(srcMean, vec3(0.02)),
                          vec3(0.35), vec3(2.8));
        vec3 transferred = (os - srcMean) * stdGain + refMean;
        vec3 gained = os * gain;
        rgb = mix(transferred, gained, matchMode < 1.5 ? 0.35 : 0.75);
        rgb = mix(os, rgb, amt);
    } else if (matchMode < 3.5) {                 // texture match
        rgb = os + (refMean - srcMean) * amt * 0.7;
    } else {                                      // black/white points
        vec3 lo = mix(targetBlack.rgb, refMean * 0.25, refMix / 100.0);
        vec3 hi = mix(targetWhite.rgb,
                      refMean + (vec3(1.0) - refMean) * 0.8,
                      refMix / 100.0);
        vec3 norm = clamp((os - srcMean * 0.35) /
                          max(vec3(1.0) - srcMean * 0.7, vec3(0.1)),
                          0.0, 1.5);
        rgb = mix(os, lo + norm * (hi - lo), amt);
    }
    // per-channel and luma/chroma amounts
    vec3 chanAmt = vec3(redAmt, greenAmt, blueAmt) / 100.0;
    rgb = mix(os, rgb, clamp(chanAmt, vec3(0.0), vec3(1.5)));
    vec3 oy = rx_yuv(os); vec3 ry = rx_yuv(rgb);
    ry.x = mix(oy.x, ry.x, clamp(lumaAmt / 100.0, 0.0, 1.5));
    ry.yz = mix(oy.yz, ry.yz, clamp(chromaAmt / 100.0, 0.0, 1.5));
    rgb = rx_unyuv(ry);
    // black/white/gamma/saturation/hue trims toward reference character
    float refLuma = fx_luma(refMean); float srcLuma = fx_luma(srcMean);
    rgb += (targetBlack.rgb - vec3(0.02)) * blackMatch / 100.0 *
           (1.0 - smoothstep(0.0, 0.35, fx_luma(rgb))) * 0.4;
    rgb += (targetWhite.rgb - vec3(0.95)) * whiteMatch / 100.0 *
           smoothstep(0.6, 1.0, fx_luma(rgb)) * 0.4;
    float gAmt = gammaMatch / 100.0 *
        clamp(refLuma / max(srcLuma, 0.02), 0.6, 1.6);
    rgb = pow(max(rgb, vec3(0.0)), vec3(1.0 / max(gAmt, 0.2)));
    rgb = pow(max(rgb, vec3(0.0)), vec3(contrastCurve)) *
          pow(max(refLuma, 0.05), 1.0 - contrastCurve);
    vec3 hsv = fx_rgb2hsv(max(rgb, vec3(0.0)));
    vec3 refHsv = fx_rgb2hsv(max(refMean, vec3(0.0)));
    vec3 srcHsv = fx_rgb2hsv(max(srcMean, vec3(0.0)));
    hsv.y *= clamp(1.0 + (refHsv.y - srcHsv.y) *
                   saturationMatch / 100.0, 0.0, 2.5);
    float hueDiff = refHsv.x - srcHsv.x;
    hueDiff -= floor(hueDiff + 0.5);
    hsv.x = fract(hsv.x + hueDiff * hueMatch / 100.0 * 0.5);
    rgb = fx_hsv2rgb(hsv);
    // texture / grain transfer from reference high frequencies
    if ((textureAmt > 0.5 || matchMode > 2.5 && matchMode < 3.5) &&
        refLayer_connected) {
        vec4 refBlur = fx_blur_tex(refLayer, uv, textureRadius, 12);
        vec3 refHp = fx_straight(textureLod(refLayer, uv, 0.0)).rgb -
                     fx_straight(refBlur).rgb;
        float tw = max(textureAmt / 100.0,
                       matchMode > 2.5 && matchMode < 3.5 ? 0.7 : 0.0);
        rgb += refHp * tw * 0.8;
    }
    if (grainMatch > 0.5) {
        float g = fx_hash(floor(uv * aurea.region.zw) +
                          vec2(floor(aurea.time.x * 24.0) * 5.0));
        rgb += (g - 0.5) * grainMatch / 100.0 * 0.12;
    }
    // protections
    float lum = fx_luma(os);
    float protect = 1.0;
    protect *= 1.0 - highlightProtect / 100.0 *
               smoothstep(0.75, 1.0, lum) * 0.8;
    protect *= 1.0 - shadowProtect / 100.0 *
               (1.0 - smoothstep(0.0, 0.18, lum)) * 0.8;
    vec3 osHsv = fx_rgb2hsv(max(os, vec3(0.0)));
    float skin = smoothstep(0.12, 0.03, abs(osHsv.x - 0.07)) *
                 smoothstep(0.15, 0.4, osHsv.y);
    protect *= 1.0 - skinProtect / 100.0 * skin * 0.75;
    rgb = mix(os, rgb, clamp(protect, 0.0, 1.0));
    // crop window limits where the match applies
    float asp = aurea.region.z / max(aurea.region.w, 1.0);
    vec2 cd = abs(uv - cropCenter) -
              vec2(cropSize / 200.0 * asp, cropSize / 200.0);
    float cropMask = 1.0 - smoothstep(-cropSoft / aurea.region.w,
                                      cropSoft / aurea.region.w,
                                      max(cd.x, cd.y));
    rgb = mix(os, rgb, cropSize >= 199.0 ? 1.0 : cropMask);
    if (temporalSmooth > 0.5) {
        vec4 hist = textureLod(aurea_history, uv, 0.0);
        float md = length(os - fx_straight(hist).rgb);
        float gate = 1.0 - smoothstep(0.08, 0.4, md);
        rgb = mix(rgb, fx_straight(hist).rgb,
                  temporalSmooth / 100.0 * 0.45 * gate);
    }
    vec4 col = fx_out(vec4(max(rgb, vec3(0.0)), orig.a));
    return rx_tail(col, uv, orig, col - orig);
}
""", inputs={"fxa": "fxa", "fxb": "fxb"})],
    [("Multicam Match", {"amount": 100, "matchMode": 1, "localAmt": 25}),
     ("Stereo Pair", {"amount": 90, "localAmt": 60, "localSize": 120,
                      "temporalSmooth": 50}),
     ("Warm Target Grade", {"targetColor": "#7a6a55", "refMix": 0,
                            "hueMatch": 70, "saturationMatch": 90}),
     ("Cool Target Grade", {"targetColor": "#55626e", "refMix": 0,
                            "chromaAmt": 110}),
     ("Texture Transfer Pro", {"matchMode": 3, "textureAmt": 110,
                               "textureRadius": 8, "grainMatch": 30}),
     ("Black White Points", {"matchMode": 4, "blackMatch": 90,
                             "whiteMatch": 90}),
     ("Skin Safe Match", {"skinProtect": 85, "chromaAmt": 65,
                          "amount": 85}),
     ("Highlight Safe", {"highlightProtect": 85, "shadowProtect": 60,
                         "amount": 110}),
     ("Local Window Match", {"cropSize": 55, "cropSoft": 90,
                             "localAmt": 80, "localSize": 90}),
     ("Film To Video", {"matchMode": 2, "contrastCurve": 1.25,
                        "grainMatch": 45, "textureAmt": 60}),
     ("Subtle Conform", {"amount": 45, "lumaAmt": 70, "chromaAmt": 50}),
     ("Strong Rescue", {"amount": 170, "gammaMatch": 90,
                        "saturationMatch": 120, "localAmt": 55}),
     ("Luma Only Match", {"chromaAmt": 0, "hueMatch": 0,
                          "saturationMatch": 0, "lumaAmt": 120})],
    margin=32, uses=["history"])

# ============================================================ Twixtor
add("retime", "Twixtor",
    "Retimes by warping and blending toward the next-frame layer (or "
    "extrapolating from the previous frame) at a chosen frame position "
    "and speed, with motion-weighted blending and optional motion blur. "
    "Flow is a local approximation; true slow motion needs the next "
    "frame supplied as a layer plus history.",
    [E("displayMode", "Display", ["Twixtored Output", "Source",
                                  "Motion Vectors"], 0),
     LIMG("nextLayer", "Next Frame Layer"),
     LIMG("altMotionLayer", "Alt Motion Source Layer"),
     F("inputFps", "Input: Frame Rate (fps)", 1, 480, 24, 0.01),
     F("outputFps", "Output: Frame Rate (fps)", 1, 480, 24, 0.01),
     E("timeRemapMode", "Time Remap Mode",
       ["Speed", "Frame Position", "Frame Blend"], 0),
     F("speedPct", "Speed (%)", 1, 1000, 50, 1),
     F("framePos", "Frame Position", 0, 1, 0.5, 0.01),
     E("frameInterp", "Frame Interp",
       ["Motion Weighted Blend", "Blend", "Nearest", "Warp Only"], 0),
     E("motionVectors", "Motion Vectors",
       ["Best", "Good", "No Motion Vectors"], 0),
     F("motionSensitivity", "Motion Sensitivity", 0, 200, 70, 1),
     E("imagePrep", "Image Prep", ["None", "Contrast/Edge Enhance",
                                   "Smoothed"], 0),
     F("prepContrast", "Prep Contrast (%)", -100, 300, 60, 1),
     F("prepGamma", "Prep Gamma", 0.4, 2.5, 1.2, 0.01),
     F("errorThreshold", "Error Threshold", 0, 100, 20, 1),
     E("warping", "Warping", ["Inverse", "Forward Approx"], 0),
     F("occlusionAmt", "Occlusion Handling (%)", 0, 100, 60, 1),
     B("motionBlurOn", "Motion Blur On", False),
     F("shutterAngle", "Shutter Angle (deg)", 0, 720, 180, 5),
     F("shutterPhase", "Shutter Phase (%)", -100, 100, 0, 1),
     F("maxDisplace", "Max Displacement (px)", 4, 400, 90, 1),
     F("vectorDetail", "Vector Detail (px)", 1, 24, 4, 0.5),
     F("smoothing", "Vector Smoothing (px)", 0, 80, 10, 0.5),
     F("edgeAware", "Edge Aware Vectors (%)", 0, 100, 70, 1),
     LIMG("fgLayer", "FG Matte Layer"),
     F("fgAmt", "FG Separation Amount (%)", 0, 200, 100, 1),
     LIMG("vecLayer", "Motion Vector Layer"),
     F("vecScaleX", "Vec Scale X", -4, 4, 1, 0.05),
     F("vecScaleY", "Vec Scale Y", -4, 4, 1, 0.05),
     PT("trackPoint1", "Track Point 1", 0.35, 0.5),
     PT("trackPoint2", "Track Point 2", 0.65, 0.5),
     F("trackAmt", "Track Guidance (%)", 0, 200, 0, 1),
     E("cutMode", "Cut Handling",
       ["Normal", "No MV Nearest", "No MV Blend"], 0),
     B("alphaInterp", "Interpolate Alpha", True),
     F("detailPreserve", "Detail Preservation (%)", 0, 100, 30, 1),
     F("blendCurve", "Blend Curve", 0.3, 3, 1, 0.01),
     E("edgeMode", "Edge Handling", EDGE, 1),
     I("qualityTaps", "Quality Taps", 4, 32, 16)],
    [P(FLOW_GLSL + r"""
vec4 aurea_main(vec2 uv) {
    vec3 f;
    if (nextLayer_connected) {
        // flow current -> next: LK with next as "other", sign flips
        f = rx_lk_flow(uv, nextLayer, -1.0);
    } else if (altMotionLayer_connected) {
        f = rx_lk_flow(uv, altMotionLayer, 1.0);
    } else {
        f = rx_lk_flow(uv, aurea_history, 1.0);
    }
    if (motionVectors > 1.5) f = vec3(0.0, 0.0, 0.0);
    if (motionVectors > 0.5 && motionVectors < 1.5) f.xy *= 0.8;
    vec4 enc = rx_encode_flow(f);
    enc.a = rx_prep_luma(fx_src(uv));
    return enc;
}
""", target="fxa", scale=0.5),
     P(FLOW_GLSL + FLOW_SMOOTH, target="fxb", scale=0.5,
       inputs={"fxa": "fxa"}),
     P(FLOW_GLSL + r"""
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_src(uv);
    if (displayMode > 0.5 && displayMode < 1.5) return orig;
    vec4 flowC = textureLod(fxb, uv, 0.0);
    vec2 flow = rx_decode_flow(flowC);
    float conf = flowC.b;
    if (vecLayer_connected) {
        vec4 v = textureLod(vecLayer, uv, 0.0);
        vec2 vf = (v.rg - 0.5) * 2.0 * maxDisplace *
                  vec2(vecScaleX, vecScaleY);
        flow = mix(flow, vf, 0.85);
        conf = max(conf, 0.8);
    }
    // track guidance: pull flow toward zero near guide points scaled
    if (trackAmt > 0.5) {
        float d1 = length((uv - trackPoint1) * aurea.region.zw);
        float d2 = length((uv - trackPoint2) * aurea.region.zw);
        float g = exp(-pow(min(d1, d2) / 160.0, 2.0));
        flow *= 1.0 - g * clamp(trackAmt / 100.0, 0.0, 1.0) * 0.6;
    }
    if (fgLayer_connected) {
        float fg = textureLod(fgLayer, uv, 0.0).a;
        flow *= mix(1.0, fgAmt / 100.0, fg);
    }
    float fpsRatio = clamp(outputFps / max(inputFps, 1.0), 0.1, 10.0);
    float t;
    if (timeRemapMode < 0.5)
        t = clamp(framePos * (speedPct / 50.0) * fpsRatio, 0.0, 1.0);
    else if (timeRemapMode < 1.5) t = framePos;
    else t = clamp(framePos * fpsRatio, 0.0, 1.0);
    float errGate = clamp(1.0 - errorThreshold / 140.0, 0.15, 1.0);
    vec2 warpDir = warping < 0.5 ? flow : flow * 0.85;
    vec2 curUv = uv - fx_uv(warpDir * t * errGate);
    vec2 nxtUv = uv + fx_uv(warpDir * (1.0 - t) * errGate);
    vec4 curC = rx_src_e(curUv, edgeMode);
    vec4 nxtC;
    if (nextLayer_connected) {
        nxtC = textureLod(nextLayer, rx_edge_uv(nxtUv, edgeMode), 0.0);
    } else {
        nxtC = rx_src_e(uv + fx_uv(warpDir * t), edgeMode);
    }
    float blendW = pow(clamp(t, 0.0, 1.0), blendCurve);
    vec4 col;
    if (cutMode > 0.5 && cutMode < 1.5) {
        col = t < 0.5 ? orig :
              (nextLayer_connected ?
               textureLod(nextLayer, uv, 0.0) : orig);
    } else if (cutMode > 1.5) {
        vec4 n0 = nextLayer_connected ?
            textureLod(nextLayer, uv, 0.0) : orig;
        col = mix(orig, n0, blendW);
    } else if (frameInterp > 1.5 && frameInterp < 2.5) {
        col = t < 0.5 ? curC : nxtC;
    } else if (frameInterp > 2.5) {
        col = curC;
    } else if (frameInterp > 0.5) {
        col = mix(curC, nxtC, blendW);
    } else {
        float occ = occlusionAmt / 100.0;
        float wCur = (1.0 - blendW) * mix(1.0, conf + 0.25, occ);
        float wNxt = blendW * mix(1.0, conf + 0.25, occ);
        col = (curC * wCur + nxtC * wNxt) / max(wCur + wNxt, 1e-4);
    }
    if (motionBlurOn > 0.5) {
        vec2 bv = flow * (shutterAngle / 360.0) *
                  clamp(speedPct / 100.0, 0.1, 2.0);
        vec4 sum = col; float wsum = 1.0;
        int taps = int(clamp(qualityTaps, 4.0, 24.0));
        for (int i = 0; i < 24; ++i) {
            if (i >= taps) break;
            float tt = (float(i) + 0.5) / float(taps) - 0.5 +
                       shutterPhase / 200.0;
            sum += rx_src_e(curUv + fx_uv(bv * tt), edgeMode);
            wsum += 1.0;
        }
        col = sum / wsum;
    }
    if (alphaInterp < 0.5) col.a = orig.a;
    if (detailPreserve > 0.5) {
        vec4 bl = fx_blur_src(curUv, 3.0, 12);
        vec3 hp = fx_straight(curC).rgb - fx_straight(bl).rgb;
        col.rgb += hp * col.a * detailPreserve / 100.0 * 0.6;
    }
    vec4 diff = displayMode > 1.5 ?
        vec4(abs(flow) / max(maxDisplace, 1.0), conf, 1.0) :
        col - orig;
    if (displayMode > 1.5) return vec4(diff.rgb, 1.0);
    return rx_tail(col, uv, orig, diff);
}
""", inputs={"fxb": "fxb"})],
    [("Half Speed 50", {"speedPct": 50, "framePos": 0.5, "motionSensitivity": 80, "detailPreserve": 45}),
     ("Quarter Speed 25", {"speedPct": 25, "framePos": 0.25,
                           "motionSensitivity": 85}),
     ("Extreme Slow 10", {"speedPct": 10, "framePos": 0.1,
                          "imagePrep": 2, "errorThreshold": 10}),
     ("Anime Motion Weighted", {"frameInterp": 0, "imagePrep": 2,
                                "speedPct": 33, "framePos": 0.33}),
     ("Frame Blend Safe", {"frameInterp": 1, "motionVectors": 2,
                           "framePos": 0.5}),
     ("Nearest Crisp", {"frameInterp": 2, "detailPreserve": 60,
                        "framePos": 0.4}),
     ("Speed Up 200", {"speedPct": 200, "framePos": 0.8,
                       "motionBlurOn": True, "shutterAngle": 270}),
     ("With Motion Blur", {"motionBlurOn": True, "shutterAngle": 180,
                           "speedPct": 40, "framePos": 0.4}),
     ("Remove Blur Feel", {"motionBlurOn": False, "detailPreserve": 70,
                           "frameInterp": 3, "framePos": 0.5}),
     ("FG Separation", {"fgAmt": 140, "occlusionAmt": 90,
                        "edgeAware": 95}),
     ("Track Guided", {"trackAmt": 120, "speedPct": 30, "framePos": 0.3}),
     ("Cut Safe Blend", {"cutMode": 2, "framePos": 0.5}),
     ("FPS Convert 24-30", {"timeRemapMode": 2, "inputFps": 24,
                            "outputFps": 30, "framePos": 0.4})],
    margin=256, uses=["history"])

# ============================================================ Shade/Shape
add("shade-shape", "Shade/Shape",
    "Turns flat artwork into shaded 3D-looking relief: height is derived "
    "from alpha or luminance, bevelled, then lit with diffuse, specular, "
    "fresnel, environment reflection, refraction offset and shadows.",
    [E("heightSource", "Height Source", CHAN, 0),
     F("bevelWidth", "Bevel Width (px)", 0, 300, 36, 1),
     F("heightAmt", "Height Amount", 0, 4, 1, 0.05),
     E("profile", "Bevel Profile",
       ["Round", "Linear", "Smooth", "Ridge", "Groove"], 0),
     F("profileCurve", "Profile Curve", 0.2, 3, 1, 0.05),
     B("heightInvert", "Invert Height", False),
     F("heightBlur", "Height Blur (px)", 0, 80, 6, 0.5),
     F("detailHeight", "Detail Height (%)", 0, 200, 35, 1),
     F("detailScale", "Detail Scale (px)", 1, 60, 8, 0.5),
     F("bumpAmt", "Bump Amount (%)", 0, 200, 30, 1),
     ANG("lightAngle", "Light Angle", -45),
     F("lightElev", "Light Elevation (deg)", 2, 90, 50, 1),
     COL("lightColor", "Light Color", "#ffffff"),
     F("lightIntensity", "Light Intensity (%)", 0, 400, 110, 1),
     F("ambient", "Ambient (%)", 0, 200, 28, 1),
     COL("ambientColor", "Ambient Color", "#8899bb"),
     F("diffuseAmt", "Diffuse (%)", 0, 300, 100, 1),
     F("specularAmt", "Specular (%)", 0, 400, 70, 1),
     F("shininess", "Shininess", 1, 256, 42, 1),
     F("fresnelAmt", "Fresnel (%)", 0, 200, 25, 1),
     F("fresnelPower", "Fresnel Power", 0.5, 8, 3, 0.1),
     E("surface", "Surface", ["Original Art", "Color", "Metal",
                              "Glass", "Matte"], 0),
     COL("surfColor", "Surface Color", "#c8ccd4"),
     LIMG("envLayer", "Environment Layer"),
     F("reflectionAmt", "Reflection (%)", 0, 200, 20, 1),
     F("envBlur", "Environment Blur (px)", 0, 120, 24, 1),
     F("refractionAmt", "Refraction (px)", -100, 100, 0, 1),
     F("shadowAmt", "Drop Shadow (%)", 0, 100, 35, 1),
     PT("shadowOffset", "Shadow Offset", 0.03, 0.04),
     F("shadowBlur", "Shadow Blur (px)", 0, 120, 18, 1),
     COL("shadowColor", "Shadow Color", "#000000"),
     F("innerShadowAmt", "Inner Shadow (%)", 0, 100, 20, 1),
     F("edgeHighlightAmt", "Edge Highlight (%)", 0, 200, 30, 1),
     F("secondLightAmt", "Second Light (%)", 0, 200, 0, 1),
     ANG("secondLightAngle", "Second Light Angle", 120),
     COL("secondLightColor", "Second Light Color", "#88aaff"),
     E("edgeMode", "Edge Handling", EDGE, 0),
     I("qualityTaps", "Quality Taps", 4, 32, 16)],
    [P(r"""
float ss_height(vec2 uv) {
    vec4 c = heightBlur > 0.5 ?
        fx_blur_src(uv, heightBlur, int(clamp(qualityTaps, 4.0, 32.0))) :
        fx_src(uv);
    float h = rx_chan_of(c, heightSource);
    vec4 det = fx_blur_src(uv, detailScale, 12);
    float detail = rx_chan_of(fx_src(uv), heightSource) -
                   rx_chan_of(det, heightSource);
    h += detail * detailHeight / 100.0;
    if (heightInvert > 0.5) h = 1.0 - h;
    return clamp(h, 0.0, 1.5);
}
vec4 aurea_main(vec2 uv) {
    // bevel: height shaped by distance-ish blur falloff
    float hC = ss_height(uv);
    vec4 wide = fx_blur_src(uv, max(bevelWidth, 1.0), 24);
    float hWide = rx_chan_of(wide, heightSource);
    if (heightInvert > 0.5) hWide = 1.0 - hWide;
    float edge = clamp(hC - hWide + 0.5, 0.0, 1.0);
    float shaped;
    if (profile < 0.5) shaped = sin(edge * 1.5707963);
    else if (profile < 1.5) shaped = edge;
    else if (profile < 2.5) shaped = edge * edge * (3.0 - 2.0 * edge);
    else if (profile < 3.5) shaped = 1.0 - abs(edge * 2.0 - 1.0);
    else shaped = abs(edge * 2.0 - 1.0);
    shaped = pow(clamp(shaped, 0.0, 1.0), profileCurve);
    float height = mix(hC, shaped, clamp(bevelWidth / 60.0, 0.15, 1.0)) *
                   heightAmt;
    float e = max(bevelWidth * 0.06, 1.5);
    vec2 ex = fx_uv(vec2(e, 0.0)); vec2 ey = fx_uv(vec2(0.0, e));
    float hx = ss_height(uv + ex) - ss_height(uv - ex);
    float hy = ss_height(uv + ey) - ss_height(uv - ey);
    float bump = bumpAmt / 100.0;
    vec3 n = normalize(vec3(-hx * (2.0 + bump * 4.0) * heightAmt,
                            -hy * (2.0 + bump * 4.0) * heightAmt, 1.0));
    vec4 orig = fx_src(uv);
    return vec4(n * 0.5 + 0.5, orig.a);
}
""", target="fxa"),
     P(r"""
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_src(uv);
    vec4 nC = textureLod(fxa, uv, 0.0);
    vec3 n = normalize(nC.rgb * 2.0 - 1.0);
    vec2 refrUv = uv + fx_uv(n.xy * refractionAmt);
    vec3 art = fx_straight(rx_src_e(refrUv, edgeMode)).rgb;
    vec3 base = art;
    if (surface > 0.5 && surface < 1.5) base = surfColor.rgb;
    else if (surface > 1.5 && surface < 2.5)
        base = mix(surfColor.rgb, art, 0.25);
    else if (surface > 2.5 && surface < 3.5)
        base = mix(art, surfColor.rgb, 0.35);
    else if (surface > 3.5) base = mix(surfColor.rgb, art, 0.55);
    vec2 ld = fx_dir(lightAngle);
    vec3 l = normalize(vec3(ld.x, ld.y,
        tan(radians(clamp(lightElev, 2.0, 89.0)))));
    vec3 viewDir = vec3(0.0, 0.0, 1.0);
    float diff = clamp(dot(n, l), 0.0, 1.0);
    vec3 halfV = normalize(l + viewDir);
    float spec = pow(clamp(dot(n, halfV), 0.0, 1.0), shininess);
    float fres = pow(1.0 - clamp(dot(n, viewDir), 0.0, 1.0),
                     fresnelPower);
    vec3 rgb = base * (ambientColor.rgb * ambient / 100.0 +
        lightColor.rgb * diff * diffuseAmt / 100.0 *
        lightIntensity / 100.0);
    float specAmt = specularAmt / 100.0 *
        (surface > 1.5 && surface < 3.5 ? 1.8 : 1.0);
    rgb += lightColor.rgb * spec * specAmt * lightIntensity / 100.0;
    rgb += lightColor.rgb * fres * fresnelAmt / 100.0 * 0.6;
    if (secondLightAmt > 0.5) {
        vec2 ld2 = fx_dir(secondLightAngle);
        vec3 l2 = normalize(vec3(ld2.x, ld2.y, 0.8));
        float d2 = clamp(dot(n, l2), 0.0, 1.0);
        rgb += base * secondLightColor.rgb * d2 *
               secondLightAmt / 100.0;
        rgb += secondLightColor.rgb *
               pow(clamp(dot(n, normalize(l2 + viewDir)), 0.0, 1.0),
                   shininess) * secondLightAmt / 200.0;
    }
    if (reflectionAmt > 0.5) {
        vec3 env;
        if (envLayer_connected) {
            vec2 envUv = uv + n.xy * 0.18;
            vec4 e = envBlur > 0.5 ?
                fx_blur_tex(envLayer, envUv, envBlur, 16) :
                textureLod(envLayer, envUv, 0.0);
            env = fx_straight(e).rgb;
        } else {
            float g = clamp(0.5 + n.y * 0.8 + n.x * 0.3, 0.0, 1.0);
            env = mix(vec3(0.08, 0.09, 0.12), vec3(0.9, 0.95, 1.0),
                      pow(g, 2.0));
        }
        rgb = mix(rgb, env * (0.35 + base),
                  reflectionAmt / 100.0 * (0.25 + fres));
    }
    float edgeHi = smoothstep(0.25, 0.75, length(n.xy)) * diff;
    rgb += lightColor.rgb * edgeHi * edgeHighlightAmt / 100.0 * 0.5;
    float inner = (1.0 - diff) * smoothstep(0.15, 0.7, length(n.xy));
    rgb *= 1.0 - inner * innerShadowAmt / 100.0 * 0.7;
    return fx_out(vec4(max(rgb, vec3(0.0)), nC.a));
}
""", target="fxb", inputs={"fxa": "fxa"}),
     P(r"""
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_src(uv);
    vec4 shaded = textureLod(fxb, uv, 0.0);
    vec4 col = shaded;
    if (shadowAmt > 0.5) {
        vec2 shUv = uv - shadowOffset;
        vec4 sh = shadowBlur > 0.5 ?
            fx_blur_tex(fxb, shUv, shadowBlur,
                        int(clamp(qualityTaps, 4.0, 32.0))) :
            textureLod(fxb, shUv, 0.0);
        float shA = sh.a * shadowAmt / 100.0 * (1.0 - shaded.a);
        vec4 shadow = vec4(shadowColor.rgb * shA, shA);
        col = fx_composite(shaded, shadow, 0.0);
    }
    return rx_tail(col, uv, orig, col - orig);
}
""", inputs={"fxb": "fxb"})],
    [("Chrome Logo", {"surface": 2, "surfColor": "#dfe6ee",
                      "reflectionAmt": 85, "specularAmt": 160,
                      "bevelWidth": 28, "shininess": 90}),
     ("Gold Relief", {"surface": 2, "surfColor": "#d8a848",
                      "lightColor": "#ffe9c0", "reflectionAmt": 60,
                      "bevelWidth": 44}),
     ("Glass Panel", {"surface": 3, "refractionAmt": 26,
                      "fresnelAmt": 90, "specularAmt": 130,
                      "ambient": 45}),
     ("Matte Clay", {"surface": 4, "specularAmt": 8, "ambient": 55,
                     "bevelWidth": 60, "profile": 2}),
     ("Paper Emboss", {"heightAmt": 0.45, "bevelWidth": 18,
                       "specularAmt": 15, "shadowAmt": 18,
                       "lightElev": 35}),
     ("Deep Carved", {"heightInvert": True, "bevelWidth": 70,
                      "innerShadowAmt": 65, "heightAmt": 1.8}),
     ("Ridge Bevel", {"profile": 3, "bevelWidth": 40,
                      "edgeHighlightAmt": 80}),
     ("Groove Engrave", {"profile": 4, "heightAmt": 1.4,
                         "innerShadowAmt": 55}),
     ("Studio Two Light", {"secondLightAmt": 80, "lightAngle": -60,
                           "secondLightAngle": 110,
                           "secondLightColor": "#ffb37a"}),
     ("Soft Product Shadow", {"shadowAmt": 55, "shadowBlur": 42,
                              "shadowOffset": [0.05, 0.07],
                              "bevelWidth": 30}),
     ("Luma Height Photo", {"heightSource": 4, "detailHeight": 80,
                            "bumpAmt": 70, "bevelWidth": 22}),
     ("Neon Rim Relief", {"edgeHighlightAmt": 150,
                          "lightColor": "#66ccff", "ambient": 15,
                          "fresnelAmt": 80}),
     ("Flat Icon Lift", {"bevelWidth": 14, "heightAmt": 0.7,
                         "shadowAmt": 40, "specularAmt": 35,
                         "profile": 1})],
    margin=192)

# ============================================================ SmoothKit
add("smoothkit", "SmoothKit",
    "Feature-sensitive blur and sharpen set: edge-preserving, compound, "
    "directional and depth (Z) blur, median-style cleanup, dejaggie, "
    "block-artifact reduction and temporal smoothing via history.",
    [E("mode", "Filter Mode",
       ["Edge Preserve", "Compound Blur", "Directional", "Z-Blur",
        "Median Cleanup", "Sharpen", "Dejaggie", "Temporal"], 0),
     F("amount", "Blur Amount (px)", 0, 120, 14, 0.5),
     ANG("angle", "Direction Angle", 0),
     PT("center", "Blur Center", 0.5, 0.5),
     F("gaussian", "Gaussian Falloff (%)", 0, 200, 100, 1),
     LIMG("mapLayer", "Compound Map Layer"),
     E("mapChannel", "Map Channel", CHAN, 4),
     B("mapInvert", "Invert Map", False),
     F("mapMin", "Map Minimum (%)", 0, 100, 0, 1),
     F("mapMax", "Map Maximum (%)", 0, 200, 100, 1),
     F("edgeThr", "Edge Threshold (%)", 0, 100, 18, 1),
     F("edgeSoft", "Edge Softness (%)", 0, 100, 35, 1),
     E("channelMode", "Process Channels",
       ["RGB", "Luma", "Chroma", "Luma + Chroma"], 3),
     F("lumaAmt", "Luma Amount (%)", 0, 200, 100, 1),
     F("chromaAmt", "Chroma Amount (%)", 0, 200, 100, 1),
     F("sharpenAmt", "Sharpen Amount (%)", 0, 300, 0, 1),
     F("sharpenRadius", "Sharpen Radius (px)", 0.5, 30, 3, 0.25),
     F("ringReduce", "Ringing Reduction (%)", 0, 100, 60, 1),
     F("medianAmt", "Median Amount (%)", 0, 100, 50, 1),
     F("dejaggieAmt", "Dejaggie Amount (%)", 0, 100, 60, 1),
     F("temporalAmt", "Temporal Amount (%)", 0, 100, 45, 1),
     F("blockReduce", "Block Artifact Reduction (%)", 0, 100, 30, 1),
     F("detailKeep", "Detail Preservation (%)", 0, 100, 30, 1),
     I("iterations", "Iterations", 1, 4, 2),
     LIMG("dirMapLayer", "Direction Map Layer"),
     F("focusDepth", "Z Focus Depth (%)", 0, 100, 50, 1),
     F("focusRange", "Z Focus Range (%)", 1, 100, 25, 1),
     E("depthChannel", "Depth Channel", CHAN, 4),
     F("blurCurve", "Blur Curve", 0.3, 3, 1, 0.01),
     F("anisotropy", "Anisotropy (%)", 0, 100, 60, 1),
     E("edgeMode", "Edge Handling", EDGE, 1),
     I("qualityTaps", "Quality Taps", 8, 32, 24)],
    [P(r"""
float sk_map_amt(vec2 uv) {
    float m = 1.0;
    if (mapLayer_connected) {
        m = rx_chan_of(textureLod(mapLayer, uv, 0.0), mapChannel);
        if (mapInvert > 0.5) m = 1.0 - m;
        m = mix(mapMin / 100.0, mapMax / 100.0, clamp(m, 0.0, 1.0));
    }
    if (mode > 2.5 && mode < 3.5) {          // Z-blur from depth
        float depth = mapLayer_connected ?
            rx_chan_of(textureLod(mapLayer, uv, 0.0), depthChannel) :
            fx_luma(fx_straight(fx_src(uv)).rgb);
        float coc = abs(depth * 100.0 - focusDepth) /
                    max(focusRange, 1.0);
        m *= clamp(coc, 0.0, 2.0);
    }
    return m;
}
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_src(uv);
    vec3 os = fx_straight(orig).rgb;
    float amt = amount * sk_map_amt(uv);
    amt = pow(max(amt, 0.0), blurCurve) *
          pow(max(amount, 1.0), 1.0 - blurCurve);
    vec2 dir = fx_dir(angle);
    if (dirMapLayer_connected) {
        vec4 dm = textureLod(dirMapLayer, uv, 0.0);
        dir = normalize(fx_straight(dm).rg * 2.0 - 1.0 + vec2(1e-4));
    }
    float radial = clamp(length((uv - center) *
        vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0)) * 2.0,
        0.0, 1.5);
    vec3 sum = vec3(0.0); float wsum = 0.0; float asum = 0.0;
    int taps = int(clamp(qualityTaps, 8.0, 32.0));
    float eThr = max(edgeThr / 100.0, 0.004);
    for (int i = 0; i < 32; ++i) {
        if (i >= taps) break;
        float t = (float(i) + 0.5) / float(taps);
        vec2 offPx;
        if (mode > 1.5 && mode < 2.5) {      // directional
            float s = (t * 2.0 - 1.0) * amt;
            vec2 perp = vec2(-dir.y, dir.x);
            offPx = dir * s + perp * s * (1.0 - anisotropy / 100.0) *
                    sin(float(i) * 2.39996323);
        } else {
            float a = float(i) * 2.39996323;
            offPx = vec2(cos(a), sin(a)) * amt * sqrt(t);
            if (mode > 0.5 && mode < 1.5)    // compound: radial weight
                offPx *= 0.5 + radial * 0.5;
        }
        vec4 s = rx_src_e(uv + fx_uv(offPx), edgeMode);
        vec3 ss = fx_straight(s).rgb;
        float w = exp(-(gaussian / 100.0) * 2.2 * t);
        if (mode < 0.5 || mode > 5.5 && mode < 6.5) {
            float d = length(ss - os);
            w *= mix(1.0, exp(-pow(d / eThr, 2.0)),
                     clamp(edgeSoft / 100.0 + 0.4, 0.0, 1.0));
        }
        sum += ss * w; asum += s.a * w; wsum += w;
    }
    vec3 blurred = sum / max(wsum, 1e-5);
    float alpha = asum / max(wsum, 1e-5);
    if (mode > 3.5 && mode < 4.5) {          // median-ish cleanup
        vec3 med = (os + blurred) * 0.5;
        float d = length(os - blurred);
        blurred = mix(blurred, med, medianAmt / 100.0);
        blurred = mix(os, blurred,
                      smoothstep(0.02, 0.2, d) * medianAmt / 100.0 +
                      0.25);
    }
    // channel selection
    vec3 oy = rx_yuv(os); vec3 by = rx_yuv(blurred);
    vec3 outY = oy;
    if (channelMode < 0.5) outY = by;
    else if (channelMode < 1.5)
        outY.x = mix(oy.x, by.x, lumaAmt / 100.0);
    else if (channelMode < 2.5)
        outY.yz = mix(oy.yz, by.yz, chromaAmt / 100.0);
    else {
        outY.x = mix(oy.x, by.x, lumaAmt / 100.0);
        outY.yz = mix(oy.yz, by.yz, chromaAmt / 100.0);
    }
    vec3 rgb = rx_unyuv(outY);
    return fx_out(vec4(max(rgb, vec3(0.0)), alpha));
}
""", target="fxa"),
     P(r"""
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_src(uv);
    vec3 os = fx_straight(orig).rgb;
    vec4 first = textureLod(fxa, uv, 0.0);
    vec3 rgb = fx_straight(first).rgb;
    float alpha = first.a;
    // extra iterations as a second, smaller blur
    if (iterations > 1.5) {
        float r = amount * 0.45 * float(int(iterations) - 1);
        vec4 bl = fx_blur_tex(fxa, uv, r,
                              int(clamp(qualityTaps, 8.0, 32.0)));
        rgb = mix(rgb, fx_straight(bl).rgb, 0.55);
        alpha = mix(alpha, bl.a, 0.55);
    }
    if (blockReduce > 0.5) {
        vec2 cell = floor(uv * aurea.region.zw / 8.0);
        vec2 cellUv = (cell * 8.0 + 4.0) / aurea.region.zw;
        vec4 cellAvg = fx_blur_tex(fxa, cellUv, 6.0, 12);
        float blockEdge = smoothstep(0.35, 0.5,
            abs(fract(uv.x * aurea.region.z / 8.0) - 0.5));
        rgb = mix(rgb, fx_straight(cellAvg).rgb,
                  blockReduce / 100.0 * blockEdge * 0.5);
    }
    if (mode > 6.5) {                        // temporal
        vec4 hist = textureLod(aurea_history, uv, 0.0);
        float md = length(os - fx_straight(hist).rgb);
        float gate = 1.0 - smoothstep(edgeThr / 100.0,
            edgeThr / 100.0 + max(edgeSoft / 100.0, 0.01), md);
        rgb = mix(rgb, fx_straight(hist).rgb,
                  temporalAmt / 100.0 * gate * 0.8);
    }
    if (mode > 5.5 && mode < 6.5) {          // dejaggie
        vec4 bl = fx_blur_tex(fxa, uv, 2.0, 12);
        float edge = smoothstep(0.03, 0.25,
                                length(os - fx_straight(bl).rgb));
        rgb = mix(rgb, fx_straight(bl).rgb,
                  dejaggieAmt / 100.0 * edge * 0.8);
    }
    float sharp = sharpenAmt;
    if (mode > 4.5 && mode < 5.5) sharp = max(sharp, 90.0);
    if (sharp > 0.5) {
        vec4 bl = fx_blur_tex(fxa, uv, sharpenRadius, 16);
        vec3 hp = rgb - fx_straight(bl).rgb;
        float ring = 1.0 - ringReduce / 100.0 *
            smoothstep(0.15, 0.6, length(hp));
        rgb += hp * (sharp / 100.0) * ring;
    }
    if (detailKeep > 0.5) {
        vec4 bl = fx_blur_src(uv, 2.5, 12);
        vec3 hp = os - fx_straight(bl).rgb;
        rgb += hp * detailKeep / 100.0 * 0.6;
    }
    vec4 col = fx_out(vec4(max(rgb, vec3(0.0)), alpha));
    return rx_tail(col, uv, orig, col - orig);
}
""", inputs={"fxa": "fxa"})],
    [("Edge Preserve Skin", {"mode": 0, "amount": 18, "edgeThr": 12,
                             "detailKeep": 45}),
     ("Compound Map Blur", {"mode": 1, "amount": 30, "mapMax": 140,
                            "iterations": 3}),
     ("Directional Streak", {"mode": 2, "amount": 46, "angle": 90,
                             "anisotropy": 92}),
     ("Z Depth Blur", {"mode": 3, "amount": 34, "focusDepth": 45,
                       "focusRange": 18}),
     ("Median Cleanup", {"mode": 4, "amount": 8, "medianAmt": 80}),
     ("Ring-Free Sharpen", {"mode": 5, "sharpenAmt": 130,
                            "ringReduce": 85, "amount": 4}),
     ("Dejaggie Lines", {"mode": 6, "dejaggieAmt": 85, "amount": 5}),
     ("Temporal Smooth", {"mode": 7, "temporalAmt": 70, "amount": 8}),
     ("Chroma Soften", {"channelMode": 2, "amount": 22, "chromaAmt": 130,
                        "lumaAmt": 0}),
     ("Block Artifact Fix", {"blockReduce": 80, "amount": 10,
                             "mode": 0, "edgeThr": 22}),
     ("Dreamy Glow Blur", {"amount": 52, "gaussian": 55,
                           "iterations": 4, "detailKeep": 5}),
     ("Tight Portrait", {"mode": 0, "amount": 12, "edgeThr": 9,
                         "sharpenAmt": 45, "detailKeep": 55}),
     ("Radial Compound", {"mode": 1, "amount": 40, "center": [0.5, 0.45],
                          "blurCurve": 1.5})],
    margin=192, uses=["history"])

# ============================================================ Video Gogh
add("video-gogh", "Video Gogh",
    "Painterly rendering with oriented brush strokes following image "
    "structure, oily/watercolor/chalk styles, canvas texture and emboss "
    "lighting. Stroke tracking across time is approximated by temporal "
    "coherence against the previous output (history).",
    [E("brushStyle", "Brush Style",
       ["Oily", "Watercolor", "Chalk", "Custom Layer"], 0),
     LIMG("brushLayer", "Custom Brush Layer"),
     F("brushSize", "Brush Size (px)", 2, 120, 18, 0.5),
     F("strokeLength", "Stroke Length (px)", 2, 300, 54, 1),
     F("strokeAmt", "Stroke Amount (%)", 0, 200, 100, 1),
     F("detailAmt", "Detail Amount (%)", 0, 200, 55, 1),
     F("colorVar", "Color Variation (%)", 0, 100, 30, 1),
     F("hueVar", "Hue Variation (deg)", 0, 90, 8, 1),
     F("saturationBoost", "Saturation Boost (%)", 0, 300, 125, 1),
     F("bristleAmt", "Bristle Amount (%)", 0, 100, 45, 1),
     F("bristleScale", "Bristle Scale (px)", 0.5, 30, 4, 0.25),
     F("canvasAmt", "Canvas Amount (%)", 0, 100, 30, 1),
     F("canvasScale", "Canvas Scale (px)", 0.5, 30, 3, 0.25),
     F("embossAmt", "Emboss Amount (%)", 0, 200, 45, 1),
     ANG("lightAngle", "Light Angle", -45),
     F("edgeClip", "Clip To Edges (%)", 0, 100, 65, 1),
     F("edgeDarken", "Edge Darken (%)", 0, 100, 25, 1),
     F("paintOver", "Paint Over Original (%)", 0, 100, 25, 1),
     F("boilAmt", "Boil Amount (%)", 0, 100, 12, 1),
     F("boilSpeed", "Boil Speed", 0, 4, 1, 0.05),
     F("seed", "Seed", 0, 1000, 11, 1),
     E("orientationMode", "Stroke Orientation",
       ["Image Structure", "Default Angle", "Direction Map", "Motion"], 0),
     ANG("defaultAngle", "Default Angle", 35),
     LIMG("dirMapLayer", "Direction Map Layer"),
     F("growthAmt", "Stroke Growth (%)", 0, 200, 60, 1),
     F("deathAmt", "Stroke Death (%)", 0, 200, 40, 1),
     F("widthVar", "Width Variation (%)", 0, 100, 35, 1),
     F("lengthVar", "Length Variation (%)", 0, 100, 40, 1),
     B("alphaPaint", "Paint Alpha", False),
     F("paletteAmt", "Palette Amount (%)", 0, 100, 35, 1),
     I("paletteLevels", "Palette Levels", 2, 32, 9),
     F("temporalCoherence", "Temporal Coherence (%)", 0, 100, 55, 1),
     E("edgeMode", "Edge Handling", EDGE, 1),
     I("qualityTaps", "Quality Taps", 8, 32, 24)],
    [P(r"""
vec4 aurea_main(vec2 uv) {
    // structure tensor orientation at half resolution
    vec2 e = fx_uv(vec2(2.0, 0.0)); vec2 f = fx_uv(vec2(0.0, 2.0));
    float lC = fx_luma(fx_straight(fx_src(uv)).rgb);
    float gx = fx_luma(fx_straight(rx_src_e(uv + e, edgeMode)).rgb) -
               fx_luma(fx_straight(rx_src_e(uv - e, edgeMode)).rgb);
    float gy = fx_luma(fx_straight(rx_src_e(uv + f, edgeMode)).rgb) -
               fx_luma(fx_straight(rx_src_e(uv - f, edgeMode)).rgb);
    float ang = 0.5 * atan(2.0 * gx * gy, gx * gx - gy * gy) +
                1.5707963;
    vec2 dir = vec2(cos(ang), sin(ang));
    float coherence = clamp(length(vec2(gx, gy)) * 4.0, 0.0, 1.0);
    return vec4(dir * 0.5 + 0.5, coherence, lC);
}
""", target="fxa", scale=0.5),
     P(r"""
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_src(uv);
    vec3 os = fx_straight(orig).rgb;
    vec4 orient = textureLod(fxa, uv, 0.0);
    vec2 dir = normalize(orient.rg * 2.0 - 1.0 + vec2(1e-4));
    if (orientationMode > 0.5 && orientationMode < 1.5) {
        dir = fx_dir(defaultAngle);
    } else if (orientationMode > 1.5 && orientationMode < 2.5 &&
               dirMapLayer_connected) {
        vec4 dm = textureLod(dirMapLayer, uv, 0.0);
        dir = normalize(fx_straight(dm).rg * 2.0 - 1.0 + vec2(1e-4));
    } else if (orientationMode > 2.5) {
        vec4 hist = textureLod(aurea_history, uv, 0.0);
        float md = length(os - fx_straight(hist).rgb);
        dir = normalize(mix(dir, fx_dir(defaultAngle),
                            clamp(md * 2.0, 0.0, 0.7)));
    }
    float coherence = orient.b;
    float boilT = floor(aurea.time.x * 8.0 * boilSpeed);
    vec2 cell = floor(fx_px(uv) / max(brushSize, 1.0));
    float cellHash = fx_hash(cell + vec2(seed * 3.1 + boilT * 0.37 *
                                         boilAmt / 100.0));
    float widthScale = 1.0 + (cellHash - 0.5) * widthVar / 50.0;
    float lenScale = 1.0 + (fx_hash(cell + 7.7) - 0.5) * lengthVar / 50.0;
    float density = clamp(0.5 + coherence * growthAmt / 100.0 -
                          (1.0 - coherence) * deathAmt / 200.0,
                          0.15, 1.6);
    // anisotropic Kuwahara-ish sampling along the stroke direction
    vec2 perp = vec2(-dir.y, dir.x);
    vec3 sum = vec3(0.0); float wsum = 0.0; float asum = 0.0;
    int taps = int(clamp(qualityTaps, 8.0, 32.0));
    float edgeLuma = orient.a;
    for (int i = 0; i < 32; ++i) {
        if (i >= taps) break;
        float t = (float(i) + 0.5) / float(taps);
        float a = float(i) * 2.39996323;
        vec2 offPx = dir * cos(a) * strokeLength * 0.5 * lenScale *
                         sqrt(t) * density +
                     perp * sin(a) * brushSize * 0.5 * widthScale *
                         sqrt(t);
        vec4 s = rx_src_e(uv + fx_uv(offPx), edgeMode);
        vec3 ss = fx_straight(s).rgb;
        float w = exp(-2.0 * t);
        float dl = abs(fx_luma(ss) - edgeLuma);
        w *= mix(1.0, exp(-pow(dl * 5.0, 2.0)), edgeClip / 100.0);
        sum += ss * w; asum += s.a * w; wsum += w;
    }
    vec3 rgb = sum / max(wsum, 1e-5);
    float alpha = asum / max(wsum, 1e-5);
    rgb = mix(os, rgb, clamp(strokeAmt / 100.0, 0.0, 1.0));
    // detail re-injection
    vec4 detBlur = fx_blur_src(uv, brushSize * 0.4, 12);
    vec3 detail = os - fx_straight(detBlur).rgb;
    rgb += detail * detailAmt / 100.0 * 0.7;
    // palette posterize + colour variation per stroke cell
    if (paletteAmt > 0.5) {
        float levels = max(float(paletteLevels), 2.0);
        vec3 post = floor(rgb * levels + 0.5) / levels;
        rgb = mix(rgb, post, paletteAmt / 100.0 * 0.8);
    }
    vec3 hsv = fx_rgb2hsv(max(rgb, vec3(0.0)));
    hsv.x = fract(hsv.x + (cellHash - 0.5) * hueVar / 360.0);
    hsv.y = clamp(hsv.y * saturationBoost / 100.0 *
                  (1.0 + (cellHash - 0.5) * colorVar / 100.0), 0.0, 1.0);
    hsv.z *= 1.0 + (fx_hash(cell + 3.3) - 0.5) * colorVar / 160.0;
    rgb = fx_hsv2rgb(hsv);
    // brush style character
    if (brushStyle > 0.5 && brushStyle < 1.5) {        // watercolor
        rgb = mix(rgb, vec3(1.0), 0.12);
        rgb *= 0.92 + 0.16 * fx_noise(fx_px(uv) / max(brushSize, 1.0));
    } else if (brushStyle > 1.5 && brushStyle < 2.5) { // chalk
        float grain = fx_hash(floor(fx_px(uv) / 2.0) + vec2(seed));
        rgb = mix(rgb, vec3(fx_luma(rgb)), 0.25);
        rgb *= 0.82 + grain * 0.36;
    } else if (brushStyle > 2.5 && brushLayer_connected) {
        vec2 buv = fract(uv * aurea.region.zw / max(brushSize * 2.0, 1.0));
        vec4 brush = textureLod(brushLayer, buv, 0.0);
        rgb = mix(rgb, fx_straight(brush).rgb * (0.4 + rgb),
                  brush.a * 0.6);
        alpha = mix(alpha, brush.a, 0.3);
    }
    // bristles + canvas + emboss lighting
    vec2 px = fx_px(uv);
    float along = dot(px, perp) / max(bristleScale, 0.5);
    float bristle = sin(along * 6.2831 + cellHash * 9.0) * 0.5 + 0.5;
    rgb *= 1.0 + (bristle - 0.5) * bristleAmt / 100.0 * 0.35;
    vec2 weave = sin(px / max(canvasScale, 0.5) * 3.14159);
    float canvas = weave.x * weave.y;
    rgb *= 1.0 + canvas * canvasAmt / 100.0 * 0.22;
    vec2 ld = fx_dir(lightAngle);
    float emboss = dot(dir, ld) * coherence +
                   canvas * 0.4 + (bristle - 0.5) * 0.5;
    rgb *= 1.0 + emboss * embossAmt / 100.0 * 0.28;
    rgb *= 1.0 - coherence * edgeDarken / 100.0 * 0.55;
    rgb = mix(rgb, os, paintOver / 100.0 * 0.45);
    if (temporalCoherence > 0.5) {
        vec4 hist = textureLod(aurea_history, uv, 0.0);
        float md = length(os - fx_straight(hist).rgb);
        float gate = 1.0 - smoothstep(0.06, 0.35, md);
        rgb = mix(rgb, fx_straight(hist).rgb,
                  temporalCoherence / 100.0 * gate * 0.55);
    }
    float outA = alphaPaint > 0.5 ? alpha : orig.a;
    vec4 col = fx_out(vec4(max(rgb, vec3(0.0)), outA));
    return rx_tail(col, uv, orig, col - orig);
}
""", inputs={"fxa": "fxa"})],
    [("Oily Portrait", {"brushStyle": 0, "brushSize": 14,
                        "strokeLength": 64, "saturationBoost": 135}),
     ("Watercolor Wash", {"brushStyle": 1, "brushSize": 30,
                          "strokeLength": 90, "edgeClip": 35,
                          "canvasAmt": 55}),
     ("Chalk Sketch", {"brushStyle": 2, "brushSize": 10,
                       "saturationBoost": 70, "canvasAmt": 65,
                       "embossAmt": 25}),
     ("Bold Impasto", {"brushSize": 26, "embossAmt": 110,
                       "bristleAmt": 80, "strokeLength": 80}),
     ("Fine Detail Paint", {"brushSize": 7, "strokeLength": 30,
                            "detailAmt": 85, "paletteAmt": 20}),
     ("Loose Abstract", {"brushSize": 42, "strokeLength": 150,
                         "edgeClip": 20, "colorVar": 60,
                         "paletteLevels": 6}),
     ("Poster Palette", {"paletteAmt": 85, "paletteLevels": 5,
                         "saturationBoost": 150, "brushSize": 16}),
     ("Default Angle Strokes", {"orientationMode": 1, "defaultAngle": 55,
                                "brushSize": 15}),
     ("Boiling Animation", {"boilAmt": 70, "boilSpeed": 1.6,
                            "temporalCoherence": 20}),
     ("Stable Video Paint", {"temporalCoherence": 90, "boilAmt": 0,
                             "brushSize": 16}),
     ("Dark Edge Illustration", {"edgeDarken": 70, "edgeClip": 90,
                                 "detailAmt": 70}),
     ("Canvas Heavy", {"canvasAmt": 90, "canvasScale": 4.5,
                       "embossAmt": 70, "paintOver": 10}),
     ("Custom Brush Ready", {"brushStyle": 3, "brushSize": 22,
                             "widthVar": 60, "lengthVar": 65})],
    margin=128, uses=["history"])

# ============================================================ writer
def main():
    assert len(PLUGINS) == 14, len(PLUGINS)
    for p in PLUGINS:
        assert 50 <= len(p["params"]) <= 65, (p["slug"], len(p["params"]))
        ids = [q["id"] for q in p["params"]]
        assert len(set(ids)) == len(ids), p["slug"]
        folder = OUT / p["slug"]
        folder.mkdir(parents=True, exist_ok=True)
        for old in folder.iterdir():
            if old.is_file():
                old.unlink()
        passes = []
        for i, ps in enumerate(p["passes"], 1):
            fname = f"pass{i}.frag"
            body = SHARED + "\n" + PRELUDE + "\n" + ps["body"].strip() + "\n"
            (folder / fname).write_text(body)
            entry = {"shader": fname}
            if ps["target"]:
                entry["target"] = ps["target"]
            if ps["scale"]:
                entry["scale"] = ps["scale"]
            if ps["inputs"]:
                entry["inputs"] = ps["inputs"]
            passes.append(entry)
        manifest = {
            "aureaPlugin": 3.1,
            "id": f"community.revisionfx.{p['slug']}",
            "version": "2.0.0",
            "author": "aurea-plugins (independent implementation)",
            "name": {"en": p["name"], "pt-BR": p["name"]},
            "description": desc(p["name"], p["summary"]),
            "category": "RE:Vision Effects",
            "kind": "shader",
            "params": p["params"],
            "presets": build_presets(p["params"], p["presets"]),
            "passes": passes,
            "margin": p["margin"],
        }
        if p["uses"]:
            manifest["uses"] = p["uses"]
        (folder / "plugin.json").write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
        print(p["slug"], p["name"], "params", len(p["params"]),
              "presets", len(manifest["presets"]),
              "passes", len(passes), "uses", p["uses"])

if __name__ == "__main__":
    main()
