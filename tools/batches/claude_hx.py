#!/usr/bin/env python3
"""Rebuild claude-src/hx_all (Boris FX Silhouette nodes) in place.

Source of truth for the 18 plugins. Research: docs/research/claude_hx.md.
Plain original node names, original controls first, usable defaults,
generic finishing last (neutral). 50-65 functional params, 14 presets.
"""
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
OUT = ROOT / "claude-src" / "hx_all"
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
            "min": -360, "max": 360}
def CURVE(pid, label):
    return {"id": pid, "type": "curve", "label": label}
def LIMG(pid, label):
    return {"id": pid, "type": "layerImage", "label": label, "default": None}

BLENDS = ["Normal", "Add", "Multiply", "Screen", "Overlay", "Soft Light",
          "Hard Light", "Darken", "Lighten", "Difference", "Exclusion",
          "Subtract"]
VIEWS = ["Result", "Matte", "Edge Band", "Difference"]

def finish_params():
    return [
        F("finMix", "Finish: Mix With Original (%)", 0, 100, 100, 1),
        E("finBlend", "Finish: Blend With Original", BLENDS, 0),
        F("finBright", "Finish: Brightness", -1, 1, 0, 0.01),
        F("finContrast", "Finish: Contrast", -1, 1, 0, 0.01),
        F("finSat", "Finish: Saturation (%)", 0, 300, 100, 1),
        F("finHue", "Finish: Hue Shift (deg)", -180, 180, 0, 1),
        F("finGamma", "Finish: Gamma", 0.2, 3, 1, 0.01),
        F("finGlow", "Finish: Glow (%)", 0, 200, 0, 1),
        F("finGlowRad", "Finish: Glow Radius (px)", 0, 200, 40, 1),
        F("finGrain", "Finish: Grain (%)", 0, 100, 0, 1),
        F("finVig", "Finish: Vignette (%)", 0, 100, 0, 1),
        F("finOpacity", "Finish: Opacity (%)", 0, 100, 100, 1),
    ]

# Shared GLSL appended after tools/shared.glsl in every pass.
COMMON = r"""
// ---- Silhouette-node common helpers (own maths) ----
vec4 hx_finish(vec4 q_col, vec2 q_uv, vec4 q_orig) {
    vec3 q_rgb = q_col.rgb;
    if (finGlow > 0.01) {
        vec4 q_bl = fx_blur_src(q_uv, finGlowRad, 12);
        q_rgb += fx_bright(q_bl, 0.35, 0.5).rgb * (finGlow / 100.0);
        q_rgb += fx_bright(q_col, 0.6, 0.4).rgb * (finGlow / 200.0);
    }
    q_rgb = q_rgb * pow(2.0, finBright * 2.0);
    q_rgb = (q_rgb - 0.18) * (1.0 + finContrast) + 0.18;
    float q_lum = fx_luma(q_rgb);
    q_rgb = mix(vec3(q_lum), q_rgb, finSat / 100.0);
    if (abs(finHue) > 0.01) {
        vec3 q_hsv = fx_rgb2hsv(max(q_rgb, vec3(0.0)));
        q_hsv.x = fract(q_hsv.x + finHue / 360.0);
        q_rgb = fx_hsv2rgb(q_hsv);
    }
    q_rgb = pow(max(q_rgb, vec3(0.0)), vec3(1.0 / max(finGamma, 0.05)));
    if (finGrain > 0.01) {
        float q_g = fx_hash(floor(q_uv * aurea.region.zw) +
                          vec2(floor(aurea.time.x * 24.0) * 17.0));
        q_rgb += (q_g - 0.5) * (finGrain / 100.0) * 0.35 * q_col.a;
    }
    if (finVig > 0.01) {
        vec2 q_d = (q_uv - 0.5) * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
        q_rgb *= 1.0 - (finVig / 100.0) * smoothstep(0.35, 1.1, length(q_d) * 1.4);
    }
    vec4 q_graded = vec4(max(q_rgb, vec3(0.0)), q_col.a * (finOpacity / 100.0));
    vec4 q_comp = fx_composite(q_graded, q_orig, finBlend);
    return mix(q_orig, q_comp, clamp(finMix / 100.0, 0.0, 1.0));
}
float hx_clip(float q_a, float q_blk, float q_wht) {
    return clamp((q_a - q_blk) / max(q_wht - q_blk, 0.001), 0.0, 1.0);
}
float hx_alpha_at(vec2 q_uv, vec2 offPx) { return fx_src(q_uv + fx_uv(offPx)).a; }
// Matte edge q_band: 0 in solid interior/exterior, 1 on the alpha edge.
float hx_band(vec2 q_uv, float q_width) {
    float q_a0 = fx_src(q_uv).a;
    float q_mn = q_a0; float q_mx = q_a0;
    for (int i = 0; i < 8; i++) {
        float q_ang = float(i) * 0.78539816;
        float q_a = hx_alpha_at(q_uv, vec2(cos(q_ang), sin(q_ang)) * max(q_width, 0.5));
        q_mn = min(q_mn, q_a); q_mx = max(q_mx, q_a);
    }
    return clamp(q_mx - q_mn, 0.0, 1.0);
}
// Blurred alpha (16-tap disc), radius in px.
float hx_alpha_blur(vec2 q_uv, float q_radius) {
    if (q_radius < 0.5) return fx_src(q_uv).a;
    float q_s = 0.0; float q_w = 0.0;
    for (int i = 0; i < 16; i++) {
        float q_t = (float(i) + 0.5) / 16.0;
        float q_ang = float(i) * 2.39996323;
        float q_ww = exp(-2.0 * q_t);
        q_s += hx_alpha_at(q_uv, vec2(cos(q_ang), sin(q_ang)) * q_radius * sqrt(q_t)) * q_ww;
        q_w += q_ww;
    }
    return q_s / max(q_w, 1e-5);
}
// Signed q_matte resize: q_amt2>0 dilate (max filter), q_amt2<0 erode (min filter).
// q_shape: 0 round 1 square 2 diamond; q_aspect/rotation q_shape the footprint.
float hx_resize_alpha(vec2 q_uv, float q_amt, float q_shape, float q_aspect,
                      float q_rot, float q_soften) {
    float q_a0 = fx_src(q_uv).a;
    float q_r = abs(q_amt);
    if (q_r < 0.25) return q_a0;
    float q_best = q_amt > 0.0 ? 0.0 : 1.0;
    for (int i = 0; i < 36; i++) {
        float q_ring = float(i / 12 + 1) / 3.0;
        float q_ang = float(i % 12) * 0.52359878 + q_ring * 0.26;
        vec2 q_off = vec2(cos(q_ang), sin(q_ang)) * q_r * q_ring;
        q_off.x *= q_aspect;
        q_off = fx_rot(q_off, q_rot);
        float q_metric = q_shape < 0.5 ? length(q_off) / max(q_r, 0.001)
                     : q_shape < 1.5 ? max(abs(q_off.x), abs(q_off.y)) / max(q_r, 0.001)
                     : (abs(q_off.x) + abs(q_off.y)) / max(q_r, 0.001);
        float q_wgt = 1.0 - smoothstep(1.0 - max(q_soften, 0.01), 1.0, q_metric);
        float q_a = hx_alpha_at(q_uv, q_off);
        float q_cand = q_amt > 0.0 ? q_a * q_wgt : mix(1.0, q_a, q_wgt);
        q_best = q_amt > 0.0 ? max(q_best, q_cand) : min(q_best, q_cand);
    }
    return q_amt > 0.0 ? max(q_a0, q_best) : min(q_a0, q_best);
}
// Limit despill. q_screen: 0 green 1 blue 2 red. Returns corrected straight q_rgb;
// q_spill q_amount written to q_spillOut.
vec3 hx_despill(vec3 q_rgb, float q_screen, float q_amount, float q_balance,
                float q_limit, out float q_spillOut) {
    vec3 q_c = q_rgb;
    float q_dom = q_screen < 0.5 ? q_c.g : q_screen < 1.5 ? q_c.b : q_c.r;
    float q_o1 = q_screen < 0.5 ? q_c.r : q_screen < 1.5 ? q_c.r : q_c.g;
    float q_o2 = q_screen < 0.5 ? q_c.b : q_screen < 1.5 ? q_c.g : q_c.b;
    float q_lim = q_limit < 0.5 ? min(q_o1, q_o2)
              : q_limit < 1.5 ? (q_o1 + q_o2) * 0.5
              : mix(q_o1, q_o2, clamp(q_balance, 0.0, 1.0));
    float q_spill = max(q_dom - q_lim, 0.0);
    q_spillOut = q_spill;
    float q_nd = q_dom - q_spill * clamp(q_amount, 0.0, 1.0);
    if (q_screen < 0.5) q_c.g = q_nd; else if (q_screen < 1.5) q_c.b = q_nd; else q_c.r = q_nd;
    return max(q_c, vec3(0.0));
}
vec3 hx_sat(vec3 q_rgb, float q_amt2) {
    return mix(vec3(fx_luma(q_rgb)), q_rgb, q_amt2);
}
float hx_hue_dist(float q_h1, float q_h2) {
    float q_d = abs(fract(q_h1) - fract(q_h2));
    return min(q_d, 1.0 - q_d) * 360.0;
}
vec4 hx_view(vec4 q_result, float q_matte, float q_band, vec4 q_orig, float q_view) {
    if (q_view < 0.5) return q_result;
    if (q_view < 1.5) return vec4(vec3(q_matte), 1.0);
    if (q_view < 2.5) return vec4(q_band, q_band * 0.4, 0.0, 1.0) +
                           q_result * (1.0 - q_band * 0.7);
    return vec4(abs(q_result.rgb - q_orig.rgb) * 2.0, 1.0);
}
"""

PLUGINS = []

def plugin(slug, name, summary, core_params, passes, presets, margin=256):
    """passes: list of (filename, glsl_body, scale_or_None, inputs_dict)"""
    PLUGINS.append(dict(slug=slug, name=name, summary=summary,
                        params=core_params + finish_params(), passes=passes,
                        presets=presets, margin=margin))

def desc(name, summary):
    en = (f"{summary} Independent counterpart of the Boris FX Silhouette "
          f"node \"{name}\" for AUREA, written from scratch. Not affiliated "
          f"with or endorsed by Boris FX.")
    pt = (f"{summary} Equivalente independente do no \"{name}\" do Boris FX "
          f"Silhouette para o AUREA, escrito do zero. Sem vinculo com a "
          f"Boris FX.")
    assert len(en) <= 512 and len(pt) <= 512, (name, len(en), len(pt))
    return {"en": en, "pt-BR": pt}

def build_presets(params, named):
    defaults = {}
    for p in params:
        if p["type"] in ("curve", "gradient", "layerImage"):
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
        assert s != defaults and s, pname
        pid = pname.lower().replace(" ", "-").replace("'", "").replace("/", "-")
        out.append({"id": pid, "name": pname, "set": s})
    assert len(out) == 14, len(out)
    assert len({p["id"] for p in out}) == 14
    return out

def P(name, **kw):
    return (name, kw)

# ============================================================ COLOR CORRECT
ZONES = [("m", "Master"), ("s", "Shadows"), ("mi", "Midtones"), ("h", "Highlights")]
def zone_params():
    out = []
    for z, zn in ZONES:
        out += [
            F(z+"Sat", zn+" Saturation (%)", 0, 300, 100, 1),
            F(z+"Con", zn+" Contrast", -1, 1, 0, 0.01),
            F(z+"Gam", zn+" Gamma", 0.2, 3, 1, 0.01),
            F(z+"Gain", zn+" Gain", 0, 3, 1, 0.01),
            F(z+"Off", zn+" Offset", -0.5, 0.5, 0, 0.005),
            COL(z+"Tint", zn+" Tint", "#FFFFFF"),
            F(z+"TintAmt", zn+" Tint Amount (%)", 0, 100, 0, 1),
            F(z+"Hue", zn+" Hue Shift (deg)", -180, 180, 0, 1),
        ]
    return out

def zone_glsl():
    lines = []
    for z, zn in ZONES:
        w = {"m": "1.0", "s": "wS", "mi": "wM", "h": "wH"}[z]
        lines.append(f"""
    {{ vec3 zc = rgb;
       zc = (zc - pivot) * (1.0 + {z}Con) + pivot;
       zc = pow(max(zc, vec3(0.0)), vec3(1.0 / max({z}Gam, 0.05)));
       zc = zc * {z}Gain + {z}Off;
       zc = hx_sat(zc, {z}Sat / 100.0);
       if (abs({z}Hue) > 0.01) {{ vec3 hv = fx_rgb2hsv(max(zc, vec3(0.0)));
           hv.x = fract(hv.x + {z}Hue / 360.0); zc = fx_hsv2rgb(hv); }}
       zc = mix(zc, zc * {z}Tint.rgb * 2.0, {z}TintAmt / 100.0);
       rgb = mix(rgb, zc, {w}); }}""")
    return "\n".join(lines)

plugin(
    "color-correct", "Color Correct",
    "Four-way colour correction with Master, Shadows, Midtones and "
    "Highlights wheels (saturation, contrast, gamma, gain, offset, tint, "
    "hue), exposure and white balance.",
    [F("exposure", "Exposure (stops)", -4, 4, 0, 0.01),
     F("temperature", "Temperature", -100, 100, 0, 1),
     F("tintWB", "Tint (Green-Magenta)", -100, 100, 0, 1)]
    + zone_params()
    + [F("shadowRange", "Shadow Range (%)", 5, 90, 35, 1),
       F("highRange", "Highlight Range (%)", 10, 95, 65, 1),
       F("pivot", "Contrast Pivot", 0, 1, 0.18, 0.01),
       F("vibrance", "Vibrance (%)", -100, 200, 0, 1),
       F("blackPoint", "Black Point", -0.2, 0.5, 0, 0.005),
       F("whitePoint", "White Point", 0.5, 2, 1, 0.01),
       E("clipMode", "Clipping", ["Soft Clip", "Hard Clip", "No Clip"], 0),
       B("preserveLuma", "Preserve Luminance", False)],
    [("main.frag", r"""
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_src(uv);
    vec4 st = fx_straight(orig);
    vec3 rgb = st.rgb * pow(2.0, exposure);
    rgb *= vec3(1.0 + temperature / 250.0, 1.0 - abs(tintWB) / 400.0,
                1.0 - temperature / 250.0);
    rgb.g *= 1.0 + tintWB / 250.0;
    float lum = fx_luma(rgb);
    float sr = shadowRange / 100.0; float hr = highRange / 100.0;
    float wS = 1.0 - smoothstep(0.0, max(sr, 0.01), lum);
    float wH = smoothstep(min(hr, 0.99), 1.0, lum);
    float wM = clamp(1.0 - wS - wH, 0.0, 1.0);
""" + zone_glsl() + r"""
    float mx = max(rgb.r, max(rgb.g, rgb.b));
    float mn = min(rgb.r, min(rgb.g, rgb.b));
    float vib = vibrance / 100.0 * (1.0 - clamp(mx - mn, 0.0, 1.0));
    rgb = hx_sat(rgb, 1.0 + vib);
    rgb = (rgb - blackPoint) / max(whitePoint - blackPoint, 0.01);
    if (clipMode < 0.5) rgb = rgb / (1.0 + max(rgb - 0.85, vec3(0.0)) * 2.0);
    else if (clipMode < 1.5) rgb = clamp(rgb, 0.0, 1.0);
    if (preserveLuma > 0.5) {
        float l2 = max(fx_luma(rgb), 1e-5);
        rgb *= lum / l2;
    }
    vec4 outc = fx_out(vec4(max(rgb, vec3(0.0)), st.a));
    return hx_finish(outc, uv, orig);
}
""", None, None)],
    [P("Warm Portrait", temperature=28, sTint="#3A4A6B", sTintAmt=18,
       hTint="#FFD9A8", hTintAmt=22, mSat=112, vibrance=18),
     P("Cool Night", temperature=-42, exposure=-0.4, sTint="#1E3A6E",
       sTintAmt=35, hSat=70, mCon=0.18),
     P("Teal And Orange", sTint="#0E5A5E", sTintAmt=42, hTint="#FF9A3C",
       hTintAmt=38, mSat=118, vibrance=24),
     P("Faded Film", blackPoint=0.06, mCon=-0.22, mSat=72, sOff=0.04,
       hGain=0.92, vibrance=-15),
     P("High Contrast B/W", mSat=0, sSat=0, miSat=0, hSat=0, mCon=0.42,
       blackPoint=0.02, whitePoint=0.94),
     P("Golden Hour", temperature=55, tintWB=12, exposure=0.25,
       hTint="#FFB35C", hTintAmt=45, mSat=124),
     P("Bleach Bypass", mSat=38, mCon=0.35, miGam=0.82, hGain=1.12,
       vibrance=-30),
     P("Pastel", mSat=68, mCon=-0.18, blackPoint=0.05, sTint="#B8C8E8",
       sTintAmt=20, hTint="#FFE8D8", hTintAmt=24),
     P("Moody Shadows", sGain=0.72, sTint="#14243E", sTintAmt=30,
       shadowRange=48, mCon=0.2, exposure=-0.3),
     P("Clean Commercial", exposure=0.35, mSat=116, vibrance=28,
       whitePoint=0.96, hSat=108, miCon=0.1),
     P("Vintage Sepia", mSat=45, sTint="#5A3A1E", sTintAmt=38,
       hTint="#E8C898", hTintAmt=40, mGam=1.12),
     P("Neon Night", temperature=-25, mSat=165, vibrance=55, sTint="#2A0E5E",
       sTintAmt=35, hTint="#00E5FF", hTintAmt=20),
     P("Soft Skin", miSat=88, miTint="#FFD8C0", miTintAmt=16, mCon=-0.08,
       vibrance=12, hGain=0.96)],
    margin=0)

# ============================================================ CURVES
CURVE_CH = [("master", "Master (RGB)"), ("red", "Red"), ("green", "Green"),
            ("blue", "Blue"), ("luma", "Luminance"), ("alpha", "Alpha")]
def curve_params():
    out = [CURVE(c+"Curve", label) for c, label in CURVE_CH]
    for c, label in CURVE_CH:
        nm = label.split(" (")[0]
        out += [F(c+"Amt", nm+" Curve Amount (%)", 0, 200, 100, 1),
                F(c+"Lift", nm+" Lift", -0.5, 0.5, 0, 0.005),
                F(c+"Gamma", nm+" Gamma", 0.2, 3, 1, 0.01),
                F(c+"Gain", nm+" Gain", 0, 3, 1, 0.01),
                F(c+"Pivot", nm+" Pivot", 0, 1, 0.5, 0.01)]
    out += [B("preserveHue", "Master Preserves Hue", False),
            B("hdrCarry", "Carry HDR Above 1", True),
            F("softClip", "Soft Clip Knee (%)", 0, 100, 0, 1),
            F("clipBlack", "Clip Black", -0.2, 0.5, 0, 0.005),
            F("clipWhite", "Clip White", 0.5, 2, 1, 0.01),
            B("invertCurve", "Invert Curves", False),
            E("curveSpace", "Curve Space", ["Display (sRGB)", "Linear"], 0),
            F("shadowProtect", "Shadow Protection (%)", 0, 100, 0, 1)]
    return out

def curve_glsl():
    lines = []
    for c, _ in CURVE_CH[:5]:
        tgt = {"master": "rgb", "red": "rgb.r", "green": "rgb.g",
               "blue": "rgb.b"} .get(c)
        if c == "luma":
            lines.append(f"""
    {{ float l0 = fx_luma(rgb);
       float lv = hx_curve1(l0, lumaCurve, lumaAmt, lumaLift, lumaGamma,
                             lumaGain, lumaPivot);
       rgb *= lv / max(l0, 1e-5); }}""")
        elif c == "master":
            lines.append(f"""
    if (preserveHue > 0.5) {{
        float l0 = fx_luma(rgb);
        float lv = hx_curve1(l0, masterCurve, masterAmt, masterLift,
                              masterGamma, masterGain, masterPivot);
        rgb *= lv / max(l0, 1e-5);
    }} else {{
        rgb = vec3(hx_curve1(rgb.r, masterCurve, masterAmt, masterLift, masterGamma, masterGain, masterPivot),
                   hx_curve1(rgb.g, masterCurve, masterAmt, masterLift, masterGamma, masterGain, masterPivot),
                   hx_curve1(rgb.b, masterCurve, masterAmt, masterLift, masterGamma, masterGain, masterPivot));
    }}""")
        else:
            lines.append(f"""
    {tgt} = hx_curve1({tgt}, {c}Curve, {c}Amt, {c}Lift, {c}Gamma, {c}Gain, {c}Pivot);""")
    return "\n".join(lines)

# curve helper needs the curve fn passed: GLSL has no fn params, so emit a
# macro-free variant: hx_curve1 takes pre-evaluated curve value via wrapper.
plugin(
    "curves", "Curves",
    "Master, red, green, blue, luminance and alpha curves with per-channel "
    "amount, lift, gamma, gain and pivot, hue-preserving master and HDR "
    "carry-through.",
    curve_params(),
    [("main.frag", r"""
float hx_curve_shape(float v, float amt, float lift, float gam, float gain,
                     float pivot, float curved) {
    float x = clamp(v, 0.0, 1.0);
    float y = mix(x, curved, clamp(amt / 100.0, 0.0, 2.0));
    y = (y - pivot) * gain + pivot + lift;
    y = pow(max(y, 0.0), 1.0 / max(gam, 0.05));
    if (invertCurve > 0.5) y = 1.0 - y;
    float hdr = hdrCarry > 0.5 ? max(v - 1.0, 0.0) : 0.0;
    return y + hdr;
}
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_src(uv);
    vec4 st = fx_straight(orig);
    vec3 rgb = curveSpace < 0.5 ? fx_srgb(st.rgb) : st.rgb;
    vec3 before = rgb;
    float a0 = st.a;
#define HXCV(v, fn, amt, lift, gam, gain, piv) \
    hx_curve_shape(v, amt, lift, gam, gain, piv, fn(clamp(v, 0.0, 1.0)))
    if (preserveHue > 0.5) {
        float l0 = fx_luma(rgb);
        float lv = HXCV(l0, masterCurve, masterAmt, masterLift, masterGamma, masterGain, masterPivot);
        rgb *= lv / max(l0, 1e-5);
    } else {
        rgb = vec3(HXCV(rgb.r, masterCurve, masterAmt, masterLift, masterGamma, masterGain, masterPivot),
                   HXCV(rgb.g, masterCurve, masterAmt, masterLift, masterGamma, masterGain, masterPivot),
                   HXCV(rgb.b, masterCurve, masterAmt, masterLift, masterGamma, masterGain, masterPivot));
    }
    rgb.r = HXCV(rgb.r, redCurve, redAmt, redLift, redGamma, redGain, redPivot);
    rgb.g = HXCV(rgb.g, greenCurve, greenAmt, greenLift, greenGamma, greenGain, greenPivot);
    rgb.b = HXCV(rgb.b, blueCurve, blueAmt, blueLift, blueGamma, blueGain, bluePivot);
    { float l0 = fx_luma(rgb);
      float lv = HXCV(l0, lumaCurve, lumaAmt, lumaLift, lumaGamma, lumaGain, lumaPivot);
      rgb *= lv / max(l0, 1e-5); }
    float alpha = HXCV(a0, alphaCurve, alphaAmt, alphaLift, alphaGamma, alphaGain, alphaPivot);
    float prot = (shadowProtect / 100.0) *
                 (1.0 - smoothstep(0.0, 0.35, fx_luma(before)));
    rgb = mix(rgb, before, prot);
    rgb = (rgb - clipBlack) / max(clipWhite - clipBlack, 0.01);
    if (softClip > 0.01) {
        float knee = 1.0 - softClip / 200.0;
        rgb = mix(rgb, knee + (rgb - knee) / (1.0 + max(rgb - knee, vec3(0.0)) * 3.0),
                  step(vec3(knee), rgb));
    }
    if (curveSpace < 0.5) rgb = fx_lin(max(rgb, vec3(0.0)));
    vec4 outc = fx_out(vec4(max(rgb, vec3(0.0)), clamp(alpha, 0.0, 1.0)));
    return hx_finish(outc, uv, orig);
}
""", None, None)],
    [P("S Curve Contrast", masterGamma=0.86, masterGain=1.08, masterLift=-0.02),
     P("Faded Matte", masterLift=0.07, masterGain=0.9, clipBlack=0.04),
     P("Crushed Blacks", clipBlack=0.08, masterGamma=1.18, shadowProtect=10),
     P("Lifted Shadows", masterLift=0.05, masterGamma=1.25, lumaLift=0.03),
     P("Warm Highlights", redGain=1.12, blueGain=0.88, redLift=0.02),
     P("Cool Shadows", blueLift=0.05, redLift=-0.02, greenGamma=1.06),
     P("Cross Process", redGamma=0.8, greenGamma=1.15, blueGamma=0.85,
       masterGain=1.05),
     P("Bleach Curves", lumaGamma=0.82, masterGain=1.1, redAmt=60,
       greenAmt=60, blueAmt=60),
     P("Soft Portrait", masterGamma=1.08, softClip=55, shadowProtect=35,
       lumaLift=0.02),
     P("HDR Roll Off", softClip=80, clipWhite=1.4, masterGain=0.94),
     P("Alpha Choke", alphaGamma=1.6, alphaLift=-0.05, alphaGain=1.05),
     P("Alpha Feather", alphaGamma=0.6, alphaLift=0.04),
     P("Inverted Look", invertCurve=True, masterAmt=100)],
    margin=0)

# ============================================================ LEVELS
LV_CH = [("m", "Master"), ("r", "Red"), ("g", "Green"), ("b", "Blue"),
         ("a", "Alpha"), ("l", "Luminance")]
def level_params():
    out = []
    for c, nm in LV_CH:
        out += [F(c+"InBlack", nm+" Input Black", 0, 0.95, 0, 0.005),
                F(c+"InWhite", nm+" Input White", 0.05, 2, 1, 0.005),
                F(c+"Gamma", nm+" Gamma", 0.1, 5, 1, 0.01),
                F(c+"OutBlack", nm+" Output Black", 0, 1, 0, 0.005),
                F(c+"OutWhite", nm+" Output White", 0, 2, 1, 0.005)]
    out += [E("levelSpace", "Levels Space", ["Display (sRGB)", "Linear"], 0),
            E("clampMode", "Clipping", ["Soft Clip", "Hard Clip", "No Clip"], 0),
            F("pivot", "Gamma Pivot", 0, 1, 0.5, 0.01),
            F("contrast", "Contrast", -1, 1, 0, 0.01),
            B("hdrCarry", "Carry HDR Above 1", True),
            F("blackRestore", "Black Restore (%)", 0, 100, 0, 1),
            F("whiteRestore", "White Restore (%)", 0, 100, 0, 1),
            F("satRestore", "Saturation Restore (%)", 0, 200, 100, 1),
            B("preserveHue", "Preserve Hue", False),
            F("ditherAmt", "Dither (%)", 0, 100, 0, 1),
            F("seed", "Dither Seed", 0, 100, 7, 1),
            F("amount", "Amount (%)", 0, 100, 100, 1)]
    return out

plugin(
    "levels", "Levels",
    "Input/output levels and gamma for master, red, green, blue, alpha and "
    "luminance channels, with soft clipping, HDR carry and dither.",
    level_params(),
    [("main.frag", r"""
float hx_level1(float v, float ib, float iw, float gam, float ob, float ow) {
    float x = clamp((v - ib) / max(iw - ib, 0.001), 0.0, 1.0);
    x = pow(x, 1.0 / max(gam, 0.05));
    float hdr = hdrCarry > 0.5 ? max(v - iw, 0.0) : 0.0;
    return ob + x * (ow - ob) + hdr;
}
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_src(uv);
    vec4 st = fx_straight(orig);
    vec3 rgb = levelSpace < 0.5 ? fx_srgb(st.rgb) : st.rgb;
    vec3 before = rgb;
    float l0 = fx_luma(rgb);
    rgb = vec3(hx_level1(rgb.r, mInBlack, mInWhite, mGamma, mOutBlack, mOutWhite),
               hx_level1(rgb.g, mInBlack, mInWhite, mGamma, mOutBlack, mOutWhite),
               hx_level1(rgb.b, mInBlack, mInWhite, mGamma, mOutBlack, mOutWhite));
    rgb.r = hx_level1(rgb.r, rInBlack, rInWhite, rGamma, rOutBlack, rOutWhite);
    rgb.g = hx_level1(rgb.g, gInBlack, gInWhite, gGamma, gOutBlack, gOutWhite);
    rgb.b = hx_level1(rgb.b, bInBlack, bInWhite, bGamma, bOutBlack, bOutWhite);
    float l1 = fx_luma(rgb);
    float lt = hx_level1(l1, lInBlack, lInWhite, lGamma, lOutBlack, lOutWhite);
    rgb *= lt / max(l1, 1e-5);
    float alpha = hx_level1(st.a, aInBlack, aInWhite, aGamma, aOutBlack, aOutWhite);
    rgb = (rgb - pivot) * (1.0 + contrast) + pivot;
    rgb = hx_sat(rgb, satRestore / 100.0);
    float blkW = (1.0 - smoothstep(0.0, 0.25, l0)) * blackRestore / 100.0;
    float whtW = smoothstep(0.75, 1.0, l0) * whiteRestore / 100.0;
    rgb = mix(rgb, before, clamp(blkW + whtW, 0.0, 1.0));
    if (preserveHue > 0.5) {
        float l2 = max(fx_luma(rgb), 1e-5);
        vec3 dir = before / max(l0, 1e-5);
        rgb = mix(rgb, dir * l2, 0.85);
    }
    if (clampMode < 0.5) rgb = rgb / (1.0 + max(rgb - 0.85, vec3(0.0)) * 2.0);
    else if (clampMode < 1.5) rgb = clamp(rgb, 0.0, 1.0);
    if (ditherAmt > 0.01) {
        float d = fx_hash(floor(uv * aurea.region.zw) + seed * 13.7) - 0.5;
        rgb += d * (ditherAmt / 100.0) / 255.0 * 4.0;
    }
    if (levelSpace < 0.5) rgb = fx_lin(max(rgb, vec3(0.0)));
    vec3 mixed = mix(st.rgb, max(rgb, vec3(0.0)), amount / 100.0);
    float aMix = mix(st.a, clamp(alpha, 0.0, 1.0), amount / 100.0);
    return hx_finish(fx_out(vec4(mixed, aMix)), uv, orig);
}
""", None, None)],
    [P("Full Range Stretch", mInBlack=0.06, mInWhite=0.92),
     P("Crushed Film", mInBlack=0.1, mGamma=0.88, mOutWhite=0.96),
     P("Faded Print", mOutBlack=0.08, mOutWhite=0.92, mGamma=1.08),
     P("Bright Airy", mGamma=1.35, mInWhite=0.94, whiteRestore=30),
     P("Dark Moody", mGamma=0.72, mInBlack=0.04, blackRestore=15),
     P("Warm Balance", rGamma=1.12, bGamma=0.88, rOutWhite=1.04),
     P("Cool Balance", bGamma=1.14, rGamma=0.9, bOutBlack=0.02),
     P("Green Tint Fix", gGamma=0.9, gInBlack=0.03, satRestore=112),
     P("Alpha Tighten", aInBlack=0.12, aInWhite=0.88, aGamma=1.2),
     P("Alpha Soften", aGamma=0.55, aOutBlack=0.03),
     P("Luma Punch", lGamma=0.8, lInBlack=0.05, contrast=0.15),
     P("Broadcast Safe", mOutBlack=0.0625, mOutWhite=0.9375, clampMode=1),
     P("HDR Preserve", mInWhite=1.6, hdrCarry=True, clampMode=2,
       mGamma=1.1)],
    margin=0)

# ============================================================ HUE CORRECT
SECTORS = [("red", "Red", 0.0), ("ora", "Orange", 30.0), ("yel", "Yellow", 60.0),
           ("grn", "Green", 120.0), ("aqu", "Aqua", 180.0),
           ("blu", "Blue", 240.0), ("pur", "Purple", 270.0),
           ("mag", "Magenta", 315.0)]
def hue_params():
    out = [F("hueAll", "Hue Shift (deg)", -180, 180, 0, 1),
           F("satAll", "Saturation (%)", 0, 300, 100, 1),
           F("lightAll", "Lightness (%)", -100, 100, 0, 1),
           F("vibrance", "Vibrance (%)", -100, 200, 0, 1)]
    for s, nm, _ in SECTORS:
        out += [F(s+"Hue", nm+" Hue Shift (deg)", -90, 90, 0, 1),
                F(s+"Sat", nm+" Saturation (%)", 0, 300, 100, 1),
                F(s+"Light", nm+" Lightness (%)", -100, 100, 0, 1),
                F(s+"Sup", nm+" Suppression (%)", 0, 100, 0, 1)]
    out += [F("sectorWidth", "Sector Width (deg)", 10, 120, 45, 1),
            F("sectorFalloff", "Sector Falloff (%)", 0, 100, 60, 1),
            B("preserveLuma", "Preserve Luminance", True),
            F("grayProtect", "Gray Protection (%)", 0, 100, 70, 1),
            F("skinProtect", "Skin Protection (%)", 0, 100, 0, 1),
            F("amount", "Amount (%)", 0, 100, 100, 1)]
    return out

def hue_glsl():
    lines = []
    for s, nm, center in SECTORS:
        lines.append(f"""
    {{ float w = hx_sector(hsv.x * 360.0, {center:.1f});
       hueShift += {s}Hue * w;
       satMul *= mix(1.0, {s}Sat / 100.0, w);
       lightAdd += {s}Light / 100.0 * w;
       suppress = max(suppress, {s}Sup / 100.0 * w); }}""")
    return "\n".join(lines)

plugin(
    "hue-correct", "Hue Correct",
    "Per-hue correction across eight colour sectors (hue shift, saturation, "
    "lightness and spill suppression per sector), with gray and skin "
    "protection.",
    hue_params(),
    [("main.frag", r"""
float hx_sector(float hueDeg, float center) {
    float d = abs(mod(hueDeg - center + 540.0, 360.0) - 180.0);
    float halfW = sectorWidth * 0.5;
    float soft = halfW * (0.2 + sectorFalloff / 100.0);
    return 1.0 - smoothstep(halfW, halfW + soft, d);
}
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_src(uv);
    vec4 st = fx_straight(orig);
    vec3 rgb = st.rgb;
    float l0 = fx_luma(rgb);
    vec3 hsv = fx_rgb2hsv(max(rgb, vec3(0.0)));
    float hueShift = hueAll;
    float satMul = satAll / 100.0;
    float lightAdd = lightAll / 100.0;
    float suppress = 0.0;
""" + hue_glsl() + r"""
    float grayW = 1.0 - smoothstep(0.02, 0.25, hsv.y) * (grayProtect / 100.0);
    float skinD = abs(mod(hsv.x * 360.0 - 28.0 + 540.0, 360.0) - 180.0);
    float skinW = (1.0 - smoothstep(12.0, 38.0, skinD)) *
                  smoothstep(0.08, 0.3, hsv.y) * (skinProtect / 100.0);
    float protect = clamp(1.0 - skinW, 0.0, 1.0);
    hsv.x = fract(hsv.x + hueShift * protect / 360.0);
    float vib = 1.0 + vibrance / 100.0 * (1.0 - hsv.y);
    hsv.y = clamp(hsv.y * mix(1.0, satMul * vib, grayW * protect), 0.0, 1.0);
    hsv.z = max(hsv.z * (1.0 + lightAdd * protect), 0.0);
    vec3 outRgb = fx_hsv2rgb(hsv);
    if (suppress > 0.001) {
        float spill;
        float scr = rgb.g >= rgb.b && rgb.g >= rgb.r ? 0.0
                  : rgb.b >= rgb.r ? 1.0 : 2.0;
        outRgb = hx_despill(outRgb, scr, suppress, 0.5, 0.0, spill);
    }
    if (preserveLuma > 0.5) outRgb *= l0 / max(fx_luma(outRgb), 1e-5);
    vec3 mixed = mix(rgb, max(outRgb, vec3(0.0)), amount / 100.0);
    return hx_finish(fx_out(vec4(mixed, st.a)), uv, orig);
}
""", None, None)],
    [P("Green Despill", grnSup=85, grnSat=70, aquSup=40),
     P("Blue Despill", bluSup=85, aquSup=45, bluSat=75),
     P("Skin Friendly", skinProtect=85, oraSat=92, redSat=95, vibrance=15),
     P("Teal Shadows Look", aquHue=-18, bluHue=-24, grnHue=20, satAll=112),
     P("Autumn Shift", grnHue=-38, yelHue=-22, oraSat=135, redSat=120),
     P("Spring Greens", grnHue=16, grnSat=140, yelSat=118, vibrance=20),
     P("Sky Deepen", bluSat=145, bluLight=-14, aquSat=120),
     P("Sunset Push", oraSat=150, redSat=132, magHue=14, yelLight=8),
     P("Muted Editorial", satAll=72, vibrance=-18, sectorFalloff=85),
     P("Vivid Pop", satAll=138, vibrance=45, grayProtect=85),
     P("Purple Fringe Fix", purSup=70, magSup=55, purSat=60),
     P("Red Dress Isolate", redSat=155, grnSat=45, bluSat=45, yelSat=60),
     P("Mono With Reds", satAll=12, redSat=900 - 600, oraSat=140,
       grayProtect=40)],
    margin=0)

# ============================================================ DESPILL
plugin(
    "despill", "Despill",
    "Spill suppression for green/blue/red screens: limit, average, screen-"
    "subtraction, hue-rotate and desaturate methods, bias colour, edge-only "
    "mode and luminance restore.",
    [E("screen", "Screen Colour", ["Green", "Blue", "Red"], 0),
     COL("screenColor", "Screen Colour Sample", "#1BB43C"),
     E("method", "Method", ["Limit", "Average Limit", "Screen Subtract",
                            "Hue Rotate", "Desaturate"], 0),
     F("amount", "Amount (%)", 0, 200, 90, 1),
     E("limitMode", "Limit From", ["Minimum", "Average", "Balance"], 0),
     F("balance", "Limit Balance (%)", 0, 100, 50, 1),
     COL("biasColor", "Despill Bias Colour", "#C89878"),
     F("biasAmt", "Bias Amount (%)", 0, 100, 0, 1),
     F("restoreLuma", "Restore Luminance (%)", 0, 100, 60, 1),
     E("lumaMode", "Luminance From", ["Original", "Spill Map", "Max Channel"], 0),
     F("spillThresh", "Spill Threshold (%)", 0, 90, 0, 1),
     F("spillSoft", "Spill Softness (%)", 0, 100, 25, 1),
     F("hueTolerance", "Screen Hue Tolerance (deg)", 5, 180, 70, 1),
     F("satProtect", "Saturated Colour Protection (%)", 0, 100, 0, 1),
     F("hueProtect", "Protected Hue (deg)", 0, 360, 28, 1),
     F("hueProtectWidth", "Protected Hue Width (deg)", 5, 120, 35, 1),
     F("hueProtectAmt", "Hue Protection (%)", 0, 100, 0, 1),
     B("edgeOnly", "Edge Only", False),
     F("edgeWidth", "Edge Width (px)", 1, 60, 12, 1),
     F("alphaProtect", "Alpha Protection (%)", 0, 100, 0, 1),
     F("shadowAmt", "Shadows Amount (%)", 0, 200, 100, 1),
     F("midAmt", "Midtones Amount (%)", 0, 200, 100, 1),
     F("highAmt", "Highlights Amount (%)", 0, 200, 100, 1),
     F("capR", "Red Cap (%)", 0, 200, 100, 1),
     F("capG", "Green Cap (%)", 0, 200, 100, 1),
     F("capB", "Blue Cap (%)", 0, 200, 100, 1),
     COL("replaceColor", "Replace Colour", "#8A7A68"),
     F("replaceAmt", "Replace Amount (%)", 0, 100, 0, 1),
     F("satRestore", "Saturation Restore (%)", 0, 200, 100, 1),
     F("contrastRestore", "Contrast Restore (%)", 0, 200, 100, 1),
     F("spillGain", "Spill Map Gain", 0, 4, 1, 0.05),
     F("clipSpill", "Clip Spill (%)", 0, 100, 0, 1),
     F("gamma", "Working Gamma", 0.4, 2.5, 1, 0.01),
     E("view", "Output", ["Result", "Spill Map", "Difference", "Matte"], 0),
     F("detailProtect", "Detail Protection (%)", 0, 100, 0, 1),
     F("warmShift", "Warm Shift After (%)", -100, 100, 0, 1),
     F("coolShift", "Cool Shift After (%)", -100, 100, 0, 1),
     F("blackRestore", "Black Restore (%)", 0, 100, 0, 1),
     F("whiteRestore", "White Restore (%)", 0, 100, 0, 1),
     F("mixAmt", "Mix (%)", 0, 100, 100, 1)],
    [("main.frag", r"""
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_src(uv);
    vec4 st = fx_straight(orig);
    vec3 rgb = pow(max(st.rgb, vec3(0.0)), vec3(1.0 / max(gamma, 0.05)));
    vec3 before = rgb;
    float l0 = fx_luma(rgb);
    vec3 bias = biasColor.rgb;
    vec3 work = rgb / mix(vec3(1.0), bias / max(fx_luma(bias), 0.01),
                          biasAmt / 100.0);
    float spill;
    float amt = amount / 100.0;
    vec3 corr;
    if (method < 0.5) {
        corr = hx_despill(work, screen, amt, balance / 100.0, limitMode, spill);
    } else if (method < 1.5) {
        corr = hx_despill(work, screen, amt, 0.5, 1.0, spill);
    } else if (method < 2.5) {
        vec3 scr = screenColor.rgb;
        float t = dot(work, scr) / max(dot(scr, scr), 1e-5);
        spill = max(t, 0.0) * fx_luma(scr);
        corr = max(work - scr * t * amt, vec3(0.0));
    } else if (method < 3.5) {
        corr = hx_despill(work, screen, amt * 0.6, balance / 100.0, limitMode, spill);
        vec3 hsv = fx_rgb2hsv(max(corr, vec3(0.0)));
        float target = screen < 0.5 ? 0.08 : screen < 1.5 ? 0.55 : 0.75;
        float k = clamp(spill * 3.0, 0.0, 1.0) * amt;
        hsv.x = mix(hsv.x, target, k * 0.5);
        corr = fx_hsv2rgb(hsv);
    } else {
        corr = hx_despill(work, screen, amt, balance / 100.0, limitMode, spill);
        corr = hx_sat(corr, 1.0 - clamp(spill * 2.5, 0.0, 0.85) * amt);
    }
    corr *= mix(vec3(1.0), bias / max(fx_luma(bias), 0.01), biasAmt / 100.0);
    float spillN = clamp(spill * spillGain, 0.0, 1.0);
    float zoneW = mix(shadowAmt, midAmt, smoothstep(0.0, 0.5, l0));
    zoneW = mix(zoneW, highAmt, smoothstep(0.5, 1.0, l0)) / 100.0;
    float threshW = smoothstep(spillThresh / 100.0,
                               spillThresh / 100.0 + spillSoft / 100.0 + 0.001,
                               spillN);
    vec3 hsv0 = fx_rgb2hsv(max(before, vec3(0.0)));
    float scrHue = screen < 0.5 ? 120.0 : screen < 1.5 ? 240.0 : 0.0;
    float hueW = 1.0 - smoothstep(hueTolerance * 0.5, hueTolerance,
                                  hx_hue_dist(hsv0.x * 360.0, scrHue));
    float satW = 1.0 - smoothstep(0.55, 0.95, hsv0.y) * satProtect / 100.0;
    float protW = 1.0 - (1.0 - smoothstep(hueProtectWidth * 0.5,
                                          hueProtectWidth,
                                          hx_hue_dist(hsv0.x * 360.0, hueProtect)))
                        * hueProtectAmt / 100.0;
    float edgeW = edgeOnly > 0.5 ? hx_band(uv, edgeWidth) : 1.0;
    float alphaW = mix(1.0, st.a, alphaProtect / 100.0);
    float detail = abs(l0 - fx_luma(fx_straight(fx_blur_src(uv, 3.0, 8)).rgb));
    float detailW = 1.0 - clamp(detail * 6.0, 0.0, 1.0) * detailProtect / 100.0;
    float w = clamp(zoneW * threshW * mix(0.35, 1.0, hueW) * satW * protW *
                    edgeW * alphaW * detailW, 0.0, 1.0);
    vec3 outRgb = mix(before, corr, w);
    float lumaTarget = lumaMode < 0.5 ? l0
                     : lumaMode < 1.5 ? l0 - spillN * 0.3
                     : max(before.r, max(before.g, before.b)) * 0.85;
    outRgb *= mix(1.0, lumaTarget / max(fx_luma(outRgb), 1e-5),
                  restoreLuma / 100.0 * w);
    outRgb = mix(outRgb, replaceColor.rgb * max(l0, 0.02),
                 replaceAmt / 100.0 * spillN * w);
    outRgb = hx_sat(outRgb, mix(1.0, satRestore / 100.0, w));
    outRgb = (outRgb - 0.18) * mix(1.0, contrastRestore / 100.0, w) + 0.18;
    outRgb.r *= 1.0 + warmShift / 400.0 * w;
    outRgb.b *= 1.0 + coolShift / 400.0 * w;
    vec3 caps = vec3(capR, capG, capB) / 100.0;
    outRgb = min(outRgb, before * caps + spillN * 0.001);
    float clipW = smoothstep(1.0 - clipSpill / 100.0, 1.0, spillN);
    outRgb = mix(outRgb, vec3(fx_luma(outRgb)), clipW * step(0.01, clipSpill));
    float blkW = (1.0 - smoothstep(0.0, 0.2, l0)) * blackRestore / 100.0;
    float whtW = smoothstep(0.8, 1.0, l0) * whiteRestore / 100.0;
    outRgb = mix(outRgb, before, clamp(blkW + whtW, 0.0, 1.0));
    outRgb = pow(max(outRgb, vec3(0.0)), vec3(max(gamma, 0.05)));
    vec3 mixed = mix(st.rgb, outRgb, mixAmt / 100.0);
    vec4 result = fx_out(vec4(max(mixed, vec3(0.0)), st.a));
    vec4 viewed = hx_view(result, st.a, spillN, orig, view < 0.5 ? 0.0
                          : view < 1.5 ? 1.0 : view < 2.5 ? 3.0 : 1.0);
    if (view > 0.5 && view < 1.5) viewed = vec4(vec3(spillN), 1.0);
    return hx_finish(viewed, uv, orig);
}
""", None, None)],
    [P("Green Screen Standard", amount=100, restoreLuma=70),
     P("Blue Screen Standard", screen=1, screenColor="#1E3CC8", amount=100),
     P("Red Screen", screen=2, screenColor="#C81E1E", amount=95),
     P("Gentle Edge Only", amount=70, edgeOnly=True, edgeWidth=18,
       restoreLuma=45),
     P("Aggressive Cleanup", amount=165, method=2, restoreLuma=80,
       satRestore=118),
     P("Skin Bias", biasAmt=65, hueProtectAmt=70, amount=110),
     P("Hair Detail", detailProtect=75, amount=85, spillSoft=45),
     P("Replace With Neutral", replaceAmt=55, amount=120, restoreLuma=30),
     P("Warm Interior Match", warmShift=45, amount=105, satRestore=110),
     P("Cool Exterior Match", coolShift=45, amount=105, restoreLuma=65),
     P("Highlights Only", shadowAmt=25, midAmt=55, highAmt=150),
     P("Shadows Only", shadowAmt=150, midAmt=60, highAmt=30),
     P("Hue Rotate Soft", method=3, amount=80, restoreLuma=50)],
    margin=64)

# ============================================================ KEYER
plugin(
    "keyer", "Keyer",
    "General keyer (colour difference, luminance, hue/saturation, RGB range "
    "and HSV range) with screen gain, matte clip/gamma, edge shrink/blur, "
    "despill and core/garbage matte controls. Single-pass keying maths, not "
    "a proprietary keyer.",
    [E("keyType", "Key Type", ["Colour Difference", "Luminance",
                               "Hue / Saturation", "RGB Range", "HSV Range"], 0),
     COL("keyColor", "Key Colour", "#1BB43C"),
     F("tolerance", "Tolerance (%)", 0, 100, 22, 0.5),
     F("softness", "Softness (%)", 0, 100, 18, 0.5),
     F("screenGain", "Screen Gain", 0.2, 4, 1, 0.01),
     F("lumaLow", "Luma Low (%)", 0, 100, 8, 0.5),
     F("lumaHigh", "Luma High (%)", 0, 100, 92, 0.5),
     F("hueCenter", "Hue Centre (deg)", 0, 360, 120, 1),
     F("hueRange", "Hue Range (deg)", 2, 180, 38, 1),
     F("satMin", "Saturation Min (%)", 0, 100, 18, 1),
     F("satMax", "Saturation Max (%)", 0, 100, 100, 1),
     F("valMin", "Value Min (%)", 0, 100, 5, 1),
     F("valMax", "Value Max (%)", 0, 100, 100, 1),
     F("tolR", "Red Tolerance (%)", 0, 100, 30, 1),
     F("tolG", "Green Tolerance (%)", 0, 100, 30, 1),
     F("tolB", "Blue Tolerance (%)", 0, 100, 30, 1),
     F("chromaWeight", "Chroma Weight (%)", 0, 200, 100, 1),
     F("lumaWeight", "Luma Weight (%)", 0, 200, 45, 1),
     F("clipBlack", "Clip Black (%)", 0, 95, 4, 0.5),
     F("clipWhite", "Clip White (%)", 5, 100, 96, 0.5),
     F("matteGamma", "Matte Gamma", 0.2, 4, 1, 0.01),
     F("despillAmt", "Despill (%)", 0, 200, 80, 1),
     COL("despillBias", "Despill Bias Colour", "#C89878"),
     F("despillBiasAmt", "Despill Bias (%)", 0, 100, 0, 1),
     F("edgeShrink", "Edge Shrink (px)", -20, 20, 0, 0.5),
     F("edgeBlur", "Edge Blur (px)", 0, 30, 0, 0.5),
     F("coreThresh", "Core Matte Threshold (%)", 0, 100, 0, 1),
     F("coreShrink", "Core Shrink (px)", 0, 40, 6, 1),
     F("garbageThresh", "Garbage Matte (%)", 0, 100, 0, 1),
     F("noiseClean", "Noise Clean (%)", 0, 100, 0, 1),
     F("holeFill", "Hole Fill (%)", 0, 100, 0, 1),
     B("invert", "Invert Matte", False),
     B("premultOut", "Premultiply Output", True),
     F("alphaGamma", "Alpha Gamma", 0.2, 4, 1, 0.01),
     F("fgSatRestore", "Foreground Saturation (%)", 0, 200, 100, 1),
     F("fgGain", "Foreground Gain", 0, 3, 1, 0.01),
     F("edgeColorAmt", "Edge Colour Blend (%)", 0, 100, 0, 1),
     COL("edgeColor", "Edge Colour", "#8A7A68"),
     E("view", "Output", ["Keyed Image", "Matte", "Edge Band",
                          "Screen Difference"], 0),
     F("mixAmt", "Mix (%)", 0, 100, 100, 1)],
    [("main.frag", r"""
float hx_key_alpha(vec3 rgb) {
    vec3 key = keyColor.rgb;
    float tol = tolerance / 100.0;
    float soft = max(softness / 100.0, 0.001);
    float a = 1.0;
    if (keyType < 0.5) {
        vec3 d = (rgb - key) * screenGain;
        float chromaD = length(d - vec3(fx_luma(d))) * chromaWeight / 100.0;
        float lumaD = abs(fx_luma(d)) * lumaWeight / 100.0;
        float dist = sqrt(chromaD * chromaD + lumaD * lumaD);
        a = smoothstep(tol, tol + soft, dist);
    } else if (keyType < 1.5) {
        float l = fx_luma(rgb);
        float lo = lumaLow / 100.0; float hi = lumaHigh / 100.0;
        a = smoothstep(lo - soft, lo + soft, l) *
            (1.0 - smoothstep(hi - soft, hi + soft, l));
        if (lumaLow > lumaHigh) a = 1.0 - a;
    } else if (keyType < 2.5) {
        vec3 hsv = fx_rgb2hsv(max(rgb, vec3(0.0)));
        float hd = hx_hue_dist(hsv.x * 360.0, hueCenter);
        float hueM = 1.0 - smoothstep(hueRange * (1.0 - soft),
                                      hueRange * (1.0 + soft), hd);
        float satM = smoothstep(satMin / 100.0 - soft, satMin / 100.0 + soft, hsv.y) *
                     (1.0 - smoothstep(satMax / 100.0 - soft, satMax / 100.0 + soft, hsv.y));
        a = 1.0 - hueM * satM;
    } else if (keyType < 3.5) {
        vec3 d = abs(rgb - key) / max(vec3(tolR, tolG, tolB) / 100.0, vec3(0.01));
        float dist = max(d.r, max(d.g, d.b));
        a = smoothstep(1.0 - soft, 1.0 + soft, dist);
    } else {
        vec3 hsv = fx_rgb2hsv(max(rgb, vec3(0.0)));
        float hd = hx_hue_dist(hsv.x * 360.0, hueCenter);
        float hueM = 1.0 - smoothstep(hueRange * (1.0 - soft),
                                      hueRange * (1.0 + soft), hd);
        float satM = smoothstep(satMin / 100.0 - soft, satMin / 100.0 + soft, hsv.y) *
                     (1.0 - smoothstep(satMax / 100.0 - soft, satMax / 100.0 + soft, hsv.y));
        float valM = smoothstep(valMin / 100.0 - soft, valMin / 100.0 + soft, hsv.z) *
                     (1.0 - smoothstep(valMax / 100.0 - soft, valMax / 100.0 + soft, hsv.z));
        a = 1.0 - hueM * satM * valM;
    }
    return clamp(a, 0.0, 1.0);
}
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_src(uv);
    vec4 st = fx_straight(orig);
    vec3 rgb = st.rgb;
    float a = hx_key_alpha(rgb) * st.a;
    if (abs(edgeShrink) > 0.1 || edgeBlur > 0.1 || noiseClean > 0.1 ||
        holeFill > 0.1 || coreThresh > 0.1) {
        float mn = a; float mx = a; float sum = 0.0;
        float rad = max(max(abs(edgeShrink), edgeBlur), 2.0);
        for (int i = 0; i < 16; i++) {
            float ang = float(i) * 0.39269908;
            vec2 off = vec2(cos(ang), sin(ang)) * rad;
            vec4 s = fx_straight(fx_src(uv + fx_uv(off)));
            float na = hx_key_alpha(s.rgb) * s.a;
            mn = min(mn, na); mx = max(mx, na); sum += na;
        }
        float avg = sum / 16.0;
        if (edgeShrink > 0.1) a = mix(a, mn, clamp(edgeShrink / 20.0, 0.0, 1.0));
        if (edgeShrink < -0.1) a = mix(a, mx, clamp(-edgeShrink / 20.0, 0.0, 1.0));
        a = mix(a, avg, clamp(edgeBlur / 30.0, 0.0, 0.85));
        float medianish = clamp(avg * 1.6 - 0.3, 0.0, 1.0);
        a = mix(a, medianish, noiseClean / 100.0 * 0.7);
        a = mix(a, max(a, avg), holeFill / 100.0);
        if (coreThresh > 0.1) {
            float core = smoothstep(coreThresh / 100.0, 1.0, mn) *
                         clamp(coreShrink / 10.0, 0.0, 1.0);
            a = max(a, core);
        }
    }
    a = hx_clip(a, clipBlack / 100.0, clipWhite / 100.0);
    a = pow(a, 1.0 / max(matteGamma, 0.05));
    if (garbageThresh > 0.1)
        a *= smoothstep(0.0, garbageThresh / 100.0, a);
    if (invert > 0.5) a = 1.0 - a;
    a = pow(clamp(a, 0.0, 1.0), 1.0 / max(alphaGamma, 0.05));
    float spill;
    float scr = keyColor.g >= keyColor.b && keyColor.g >= keyColor.r ? 0.0
              : keyColor.b >= keyColor.r ? 1.0 : 2.0;
    vec3 bias = despillBias.rgb;
    vec3 work = rgb / mix(vec3(1.0), bias / max(fx_luma(bias), 0.01),
                          despillBiasAmt / 100.0);
    vec3 fg = hx_despill(work, scr, despillAmt / 100.0, 0.5, 1.0, spill);
    fg *= mix(vec3(1.0), bias / max(fx_luma(bias), 0.01),
              despillBiasAmt / 100.0);
    fg = hx_sat(fg, fgSatRestore / 100.0) * fgGain;
    float band = a * (1.0 - a) * 4.0;
    fg = mix(fg, edgeColor.rgb, edgeColorAmt / 100.0 * band);
    vec4 keyed = premultOut > 0.5 ? vec4(fg * a, a) : vec4(fg, a);
    vec4 result = mix(orig, keyed, mixAmt / 100.0);
    vec4 viewed = view < 0.5 ? result
                : view < 1.5 ? vec4(vec3(a), 1.0)
                : view < 2.5 ? vec4(band, band * 0.4, 0.0, 1.0) + result * (1.0 - band * 0.7)
                : vec4(abs(rgb - keyColor.rgb), 1.0);
    return hx_finish(viewed, uv, orig);
}
""", None, None)],
    [P("Green Screen", keyType=0, keyColor="#1BB43C", tolerance=24,
       despillAmt=90),
     P("Blue Screen", keyType=0, keyColor="#1E3CC8", hueCenter=240,
       tolerance=24, despillAmt=90),
     P("Uneven Screen", screenGain=1.6, tolerance=30, softness=28,
       clipBlack=8, noiseClean=35),
     P("Fine Hair", softness=32, edgeBlur=3, coreThresh=55, despillAmt=65),
     P("Hard Edge Product", softness=4, tolerance=16, edgeShrink=1.5,
       clipWhite=92),
     P("Luma Key Black", keyType=1, lumaLow=6, lumaHigh=100, softness=10),
     P("Luma Key White", keyType=1, lumaLow=0, lumaHigh=88, softness=10,
       invert=True),
     P("Sky Replacement", keyType=4, hueCenter=212, hueRange=34,
       satMin=22, valMin=35),
     P("Red Object Remove", keyType=2, hueCenter=0, hueRange=26,
       satMin=35, invert=False),
     P("RGB Range Tight", keyType=3, tolR=22, tolG=26, tolB=22,
       softness=8),
     P("Noisy Plate Clean", noiseClean=70, holeFill=45, clipBlack=10,
       edgeBlur=2),
     P("Soft Matte Beauty", softness=40, matteGamma=0.8, edgeBlur=5,
       despillAmt=55),
     P("Matte Check", view=1, clipBlack=6, clipWhite=94)],
    margin=64)

# ============================================================ POWER MATTE
def pm_params():
    out = []
    fg_cols = ["#C89878", "#5A4632", "#2E2E38", "#E8E0D0"]
    bg_cols = ["#3E7A3A", "#2A5A2E", "#6A9A5A", "#1E4020"]
    for i in range(4):
        out.append(COL(f"fg{i+1}", f"Foreground Sample {i+1}", fg_cols[i]))
    for i in range(4):
        out.append(COL(f"bg{i+1}", f"Background Sample {i+1}", bg_cols[i]))
    for i in range(4):
        out.append(F(f"fgAmt{i+1}", f"Foreground {i+1} Weight (%)",
                     0, 200, 100 if i == 0 else 60, 1))
    for i in range(4):
        out.append(F(f"bgAmt{i+1}", f"Background {i+1} Weight (%)",
                     0, 200, 100 if i == 0 else 60, 1))
    out += [PT("fgPoint", "Foreground Point", 0.5, 0.45),
            PT("bgPoint", "Background Point", 0.12, 0.12),
            F("spatialWeight", "Spatial Weight (%)", 0, 100, 0, 1),
            F("sharpness", "Sharpness", 0.2, 6, 1.6, 0.05),
            F("lumaWeight", "Luma Weight (%)", 0, 200, 60, 1),
            F("chromaWeight", "Chroma Weight (%)", 0, 200, 100, 1),
            F("fgClip", "Foreground Clip (%)", 0, 95, 4, 0.5),
            F("bgClip", "Background Clip (%)", 5, 100, 96, 0.5),
            F("refine", "Edge Refine (%)", 0, 100, 65, 1),
            F("edgeSnap", "Edge Snap (%)", 0, 100, 40, 1),
            F("choke", "Choke (px)", -20, 20, 0, 0.5),
            F("matteBlur", "Matte Blur (px)", 0, 30, 1.5, 0.5),
            F("matteGamma", "Matte Gamma", 0.2, 4, 1, 0.01),
            F("hairDetail", "Hair Detail (%)", 0, 100, 50, 1),
            F("transparency", "Transparency Keep (%)", 0, 100, 70, 1),
            F("localContrast", "Local Contrast (%)", 0, 200, 100, 1),
            F("despillAmt", "Despill (%)", 0, 200, 50, 1),
            F("cleanBlack", "Clean Black (%)", 0, 90, 0, 1),
            F("cleanWhite", "Clean White (%)", 10, 100, 100, 1),
            F("noiseClean", "Noise Clean (%)", 0, 100, 25, 1),
            F("holeFill", "Hole Fill (%)", 0, 100, 20, 1),
            B("invert", "Invert Matte", False),
            E("view", "Output", ["Cutout", "Matte", "Edge Band",
                                 "Trimap Guess"], 0),
            F("fgGain", "Foreground Gain", 0, 3, 1, 0.01),
            F("mixAmt", "Mix (%)", 0, 100, 100, 1)]
    return out

PM_PASS1 = r"""
float hx_pm_dist(vec3 rgb, vec3 sampleCol) {
    vec3 d = rgb - sampleCol;
    float chroma = length(d - vec3(fx_luma(d))) * chromaWeight / 100.0;
    float luma = abs(fx_luma(d)) * lumaWeight / 100.0;
    return sqrt(chroma * chroma + luma * luma);
}
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_src(uv);
    vec4 st = fx_straight(orig);
    vec3 rgb = st.rgb;
    float dFg = 1e5; float dBg = 1e5;
    dFg = min(dFg, hx_pm_dist(rgb, fg1.rgb) / max(fgAmt1 / 100.0, 0.01));
    dFg = min(dFg, hx_pm_dist(rgb, fg2.rgb) / max(fgAmt2 / 100.0, 0.01));
    dFg = min(dFg, hx_pm_dist(rgb, fg3.rgb) / max(fgAmt3 / 100.0, 0.01));
    dFg = min(dFg, hx_pm_dist(rgb, fg4.rgb) / max(fgAmt4 / 100.0, 0.01));
    dBg = min(dBg, hx_pm_dist(rgb, bg1.rgb) / max(bgAmt1 / 100.0, 0.01));
    dBg = min(dBg, hx_pm_dist(rgb, bg2.rgb) / max(bgAmt2 / 100.0, 0.01));
    dBg = min(dBg, hx_pm_dist(rgb, bg3.rgb) / max(bgAmt3 / 100.0, 0.01));
    dBg = min(dBg, hx_pm_dist(rgb, bg4.rgb) / max(bgAmt4 / 100.0, 0.01));
    float aspect = aurea.region.z / max(aurea.region.w, 1.0);
    float spFg = length((uv - fgPoint) * vec2(aspect, 1.0));
    float spBg = length((uv - bgPoint) * vec2(aspect, 1.0));
    dFg += spFg * spatialWeight / 100.0 * 0.6;
    dBg += spBg * spatialWeight / 100.0 * 0.6;
    float a = dBg / max(dFg + dBg, 1e-5);
    a = pow(clamp(a, 0.0, 1.0), sharpness);
    a = hx_clip(a, fgClip / 100.0, bgClip / 100.0);
    return vec4(rgb * st.a, a * st.a);
}
"""
PM_PASS2 = r"""
vec4 aurea_main(vec2 uv) {
    vec4 center = textureLod(fxa, uv, 0.0);
    vec3 guide = fx_straight(fx_src(uv)).rgb;
    float sum = center.a * 2.0; float wsum = 2.0;
    float mn = center.a; float mx = center.a;
    float rad = 2.0 + refine / 100.0 * 10.0;
    for (int i = 0; i < 24; i++) {
        float t = (float(i) + 0.5) / 24.0;
        float ang = float(i) * 2.39996323;
        vec2 off = vec2(cos(ang), sin(ang)) * rad * sqrt(t);
        vec2 suv = uv + fx_uv(off);
        float na = textureLod(fxa, suv, 0.0).a;
        vec3 ng = fx_straight(fx_src(suv)).rgb;
        float cd = length(ng - guide);
        float w = exp(-cd * cd * (4.0 + edgeSnap / 100.0 * 30.0)) *
                  exp(-2.0 * t);
        sum += na * w; wsum += w;
        mn = min(mn, na); mx = max(mx, na);
    }
    float refined = sum / max(wsum, 1e-5);
    float a = mix(center.a, refined, refine / 100.0);
    a = mix(a, clamp((a - 0.5) * (0.6 + localContrast / 100.0) + 0.5, 0.0, 1.0),
            hairDetail / 100.0 * 0.6);
    a = mix(a, max(a, mx * 0.85), holeFill / 100.0 * 0.5);
    a = mix(a, clamp((mn + mx) * 0.5, 0.0, 1.0), noiseClean / 100.0 * 0.35);
    return vec4(center.rgb, clamp(a, 0.0, 1.0));
}
"""
PM_PASS3 = r"""
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_src(uv);
    vec4 st = fx_straight(orig);
    float a = textureLod(fxb, uv, 0.0).a;
    if (abs(choke) > 0.1 || matteBlur > 0.1) {
        float mn = a; float mx = a; float sum = 0.0;
        float rad = max(max(abs(choke), matteBlur), 1.0);
        for (int i = 0; i < 16; i++) {
            float ang = float(i) * 0.39269908;
            float na = textureLod(fxb, uv + fx_uv(vec2(cos(ang), sin(ang)) * rad), 0.0).a;
            mn = min(mn, na); mx = max(mx, na); sum += na;
        }
        if (choke > 0.1) a = mix(a, mn, clamp(choke / 20.0, 0.0, 1.0));
        if (choke < -0.1) a = mix(a, mx, clamp(-choke / 20.0, 0.0, 1.0));
        a = mix(a, sum / 16.0, clamp(matteBlur / 30.0, 0.0, 0.8));
    }
    a = hx_clip(a, cleanBlack / 100.0, cleanWhite / 100.0);
    a = pow(clamp(a, 0.0, 1.0), 1.0 / max(matteGamma, 0.05));
    a = mix(step(0.5, a), a, transparency / 100.0);
    if (invert > 0.5) a = 1.0 - a;
    float spill;
    float scr = bg1.g >= bg1.b && bg1.g >= bg1.r ? 0.0
              : bg1.b >= bg1.r ? 1.0 : 2.0;
    vec3 fg = hx_despill(st.rgb, scr, despillAmt / 100.0, 0.5, 1.0, spill) * fgGain;
    vec4 cutout = vec4(fg * a, a);
    vec4 result = mix(orig, cutout, mixAmt / 100.0);
    float band = a * (1.0 - a) * 4.0;
    vec4 viewed = view < 0.5 ? result
                : view < 1.5 ? vec4(vec3(a), 1.0)
                : view < 2.5 ? vec4(band, band * 0.4, 0.0, 1.0) + result * (1.0 - band * 0.7)
                : vec4(a, band, 1.0 - a, 1.0);
    return hx_finish(viewed, uv, orig);
}
"""
plugin(
    "power-matte", "Power Matte",
    "Interactive-style matting from foreground/background colour samples "
    "with edge-aware refinement, hair detail and transparency keep. "
    "Approximation: no shape trimap or ML matting, samples are colours.",
    pm_params(),
    [("pass1.frag", PM_PASS1, 0.5, None),
     ("pass2.frag", PM_PASS2, 0.5, {"fxa": "fxa"}),
     ("pass3.frag", PM_PASS3, None, {"fxb": "fxb"})],
    [P("Green Screen Samples", sharpness=2.2, refine=75, despillAmt=80),
     P("Blue Screen Samples", bg1="#1E3CC8", bg2="#162E8A", bg3="#3A5AC8",
       bg4="#0E1E5E", despillAmt=80),
     P("Hair Detail Max", hairDetail=95, refine=85, edgeSnap=75,
       transparency=90, sharpness=1.2),
     P("Smoke And Glass", transparency=100, sharpness=0.7, fgClip=0,
       bgClip=100, matteGamma=0.8),
     P("Hard Product Cutout", sharpness=3.5, transparency=15, choke=1.5,
       cleanBlack=8, cleanWhite=92),
     P("Portrait Skin", fg1="#D8A888", fg2="#8A5A3A", fg3="#2E2018",
       spatialWeight=35, hairDetail=80),
     P("Sky Background", bg1="#5A8CD8", bg2="#3A6AB8", bg3="#9AC0E8",
       bg4="#2A4A8A", despillAmt=25),
     P("White Background", bg1="#F0F0F0", bg2="#D8D8D8", bg3="#FFFFFF",
       bg4="#B8B8B8", lumaWeight=120, despillAmt=10),
     P("Dark Background", bg1="#101014", bg2="#1E1E26", bg3="#050508",
       bg4="#2E2E38", lumaWeight=130),
     P("Noisy Plate", noiseClean=75, refine=80, holeFill=55,
       matteBlur=3),
     P("Soft Feather", matteBlur=8, choke=-2, transparency=85,
       sharpness=1.0),
     P("Tight Choke", choke=4, cleanBlack=12, edgeSnap=65),
     P("Matte Check", view=1, cleanBlack=5, cleanWhite=95)],
    margin=64)

# ============================================================ DEFOCUS
DF_PARAMS = [
    F("radius", "Defocus Radius (px)", 0, 250, 18, 0.5),
    E("shape", "Aperture Shape", ["Round", "Hexagon", "Pentagon", "Octagon",
                                  "Gaussian", "Catadioptric"], 0),
    ANG("rotation", "Aperture Rotation", 0),
    F("aspectR", "Aspect Ratio", 0.25, 4, 1, 0.01),
    F("boostThresh", "Highlight Threshold (%)", 0, 100, 72, 1),
    F("boostGain", "Highlight Boost", 0, 40, 4, 0.1),
    F("boostSat", "Highlight Saturation (%)", 0, 300, 110, 1),
    F("boostHue", "Highlight Hue Shift (deg)", -90, 90, 0, 1),
    F("highlightClip", "Highlight Clip", 0.5, 20, 8, 0.1),
    PT("center", "Focus Centre", 0.5, 0.5),
    F("vignetteBokeh", "Vignette Bokeh (%)", 0, 200, 0, 1),
    F("protectRadius", "Sharp Centre Radius (%)", 0, 100, 0, 1),
    F("protectSoft", "Sharp Centre Softness (%)", 0, 100, 40, 1),
    F("edgeSoft", "Kernel Edge Softness (%)", 0, 100, 18, 1),
    F("ringAmt", "Ring (Catadioptric) (%)", 0, 100, 55, 1),
    F("ringWidth", "Ring Width (%)", 5, 95, 45, 1),
    F("chromaAmt", "Chromatic Aberration (px)", 0, 30, 0, 0.5),
    ANG("chromaAngle", "Chroma Angle", 0),
    F("jitterAmt", "Kernel Jitter (%)", 0, 100, 0, 1),
    F("seed", "Jitter Seed", 0, 100, 3, 1),
    I("quality", "Quality (taps)", 12, 48, 40),
    B("gammaCorrect", "Gamma-Correct Blur", True),
    F("workingGamma", "Working Gamma", 0.4, 3, 2.2, 0.01),
    F("alphaBlur", "Alpha Blur (%)", 0, 100, 100, 1),
    F("radiusR", "Red Radius (%)", 10, 300, 100, 1),
    F("radiusG", "Green Radius (%)", 10, 300, 100, 1),
    F("radiusB", "Blue Radius (%)", 10, 300, 100, 1),
    F("blurMix", "Blur Mix (%)", 0, 100, 100, 1),
    F("sharpenAfter", "Sharpen After (%)", 0, 200, 0, 1),
    F("contrastAfter", "Contrast After (%)", 50, 200, 100, 1),
    F("satAfter", "Saturation After (%)", 0, 300, 100, 1),
    F("glowAfter", "Glow After (%)", 0, 200, 0, 1),
    F("noiseDither", "Dither (%)", 0, 100, 12, 1),
    E("view", "Output", ["Result", "Blur Only", "Highlights", "Difference"], 0),
    F("falloff", "Kernel Falloff", 0, 4, 0.35, 0.05),
    F("swirlAmt", "Swirl Bokeh (%)", -100, 100, 0, 1),
    PT("swirlCenter", "Swirl Centre", 0.5, 0.5),
    F("edgeExtend", "Edge Extend (px)", 0, 60, 0, 1),
    F("blackRestore", "Black Restore (%)", 0, 100, 0, 1),
    F("mixAmt", "Mix (%)", 0, 100, 100, 1),
]
DF_PASS1 = r"""
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_src(uv);
    vec4 st = fx_straight(orig);
    vec3 rgb = st.rgb;
    if (gammaCorrect > 0.5)
        rgb = pow(max(rgb, vec3(0.0)), vec3(workingGamma));
    float lum = fx_luma(rgb);
    float k = smoothstep(boostThresh / 100.0, 1.0, lum);
    vec3 boosted = rgb * (1.0 + k * boostGain);
    boosted = hx_sat(boosted, mix(1.0, boostSat / 100.0, k));
    if (abs(boostHue) > 0.01) {
        vec3 hsv = fx_rgb2hsv(max(boosted, vec3(0.0)));
        hsv.x = fract(hsv.x + boostHue * k / 360.0);
        boosted = fx_hsv2rgb(hsv);
    }
    boosted = min(boosted, vec3(highlightClip));
    return vec4(boosted * st.a, st.a);
}
"""
DF_PASS2 = r"""
float hx_aperture_w(vec2 off, float r) {
    float d = length(off) / max(r, 0.001);
    float w;
    if (shape < 0.5) {
        w = 1.0 - smoothstep(1.0 - edgeSoft / 100.0, 1.0, d);
    } else if (shape < 3.5) {
        float n = shape < 1.5 ? 6.0 : shape < 2.5 ? 5.0 : 8.0;
        float ang = atan(off.y, off.x);
        float sector = 6.2831853 / n;
        float local = mod(ang, sector) - sector * 0.5;
        float polyR = cos(sector * 0.5) / max(cos(local), 0.2);
        w = 1.0 - smoothstep(polyR * (1.0 - edgeSoft / 100.0), polyR, d);
    } else if (shape < 4.5) {
        w = exp(-3.0 * d * d);
    } else {
        float ringIn = 1.0 - ringWidth / 100.0;
        float ring = smoothstep(ringIn * 0.7, ringIn + 0.15, d) *
                     (1.0 - smoothstep(1.0 - edgeSoft / 100.0, 1.0, d));
        w = mix(1.0 - smoothstep(1.0 - edgeSoft / 100.0, 1.0, d), ring,
                ringAmt / 100.0);
    }
    return w * exp(-falloff * d * d);
}
vec4 aurea_main(vec2 uv) {
    vec4 centerC = textureLod(fxa, uv, 0.0);
    float aspect = aurea.region.z / max(aurea.region.w, 1.0);
    float distC = length((uv - center) * vec2(aspect, 1.0));
    float rScale = 1.0 + vignetteBokeh / 100.0 * smoothstep(0.1, 0.85, distC);
    float protect = protectRadius > 0.1
        ? smoothstep(protectRadius / 100.0 * 0.7,
                     protectRadius / 100.0 * (0.7 + protectSoft / 100.0),
                     distC) : 1.0;
    float r = radius * rScale * protect;
    if (r < 0.75) return centerC;
    vec2 swirlDir = uv - swirlCenter;
    float swirlAng = swirlAmt / 100.0 * 0.8 *
                     exp(-length(swirlDir * vec2(aspect, 1.0)) * 2.0);
    vec4 sum = vec4(0.0); float wsum = 0.0;
    int taps = int(clamp(float(quality), 12.0, 48.0));
    for (int i = 0; i < 48; i++) {
        if (i >= taps) break;
        float t = (float(i) + 0.5) / float(taps);
        float ang = float(i) * 2.39996323 + seed * 0.37;
        vec2 off = vec2(cos(ang), sin(ang)) * r * sqrt(t);
        float jit = (fx_hash(vec2(float(i), seed * 7.0)) - 0.5) *
                    jitterAmt / 100.0 * r * 0.35;
        off += vec2(jit, -jit * 0.7);
        vec2 shaped = fx_rot(off, rotation + swirlAng);
        shaped.x *= aspectR;
        float w = hx_aperture_w(fx_rot(off, rotation), r);
        if (w < 0.001) continue;
        vec4 s = textureLod(fxa, uv + fx_uv(shaped), 0.0);
        sum += s * w; wsum += w;
    }
    vec4 blurred = wsum > 0.001 ? sum / wsum : centerC;
    blurred.a = mix(centerC.a, blurred.a, alphaBlur / 100.0);
    return blurred;
}
"""
DF_PASS3 = r"""
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_src(uv);
    vec4 st = fx_straight(orig);
    vec2 coff = fx_uv(fx_dir(chromaAngle) * chromaAmt);
    vec4 bl;
    bl.r = textureLod(fxb, uv + coff * radiusR / 100.0, 0.0).r;
    bl.g = textureLod(fxb, uv + coff * (radiusG / 100.0 - 1.0), 0.0).g;
    bl.b = textureLod(fxb, uv - coff * radiusB / 100.0, 0.0).b;
    bl.a = textureLod(fxb, uv, 0.0).a;
    if (edgeExtend > 0.5) {
        vec4 ext = fx_blur_tex(fxb, uv, edgeExtend, 12);
        bl = mix(bl, ext, (1.0 - bl.a) * 0.8);
    }
    vec3 rgb = bl.rgb / max(bl.a, 1e-4);
    if (gammaCorrect > 0.5)
        rgb = pow(max(rgb, vec3(0.0)), vec3(1.0 / max(workingGamma, 0.05)));
    float lum0 = fx_luma(st.rgb);
    rgb = (rgb - 0.18) * contrastAfter / 100.0 + 0.18;
    rgb = hx_sat(rgb, satAfter / 100.0);
    if (sharpenAfter > 0.1) {
        vec3 sharpRef = fx_straight(fx_blur_src(uv, 2.0, 8)).rgb;
        rgb += (st.rgb - sharpRef) * sharpenAfter / 100.0 * 0.5;
    }
    if (glowAfter > 0.1)
        rgb += fx_bright(vec4(rgb * bl.a, bl.a), 0.5, 0.5).rgb *
               glowAfter / 100.0;
    float blkW = (1.0 - smoothstep(0.0, 0.2, lum0)) * blackRestore / 100.0;
    rgb = mix(rgb, st.rgb, blkW);
    if (noiseDither > 0.01) {
        float d = fx_hash(floor(uv * aurea.region.zw) + seed * 3.1) - 0.5;
        rgb += d * noiseDither / 100.0 / 255.0 * 6.0;
    }
    vec3 mixed = mix(st.rgb, max(rgb, vec3(0.0)), blurMix / 100.0);
    float aMix = mix(st.a, bl.a, blurMix / 100.0);
    vec4 result = mix(orig, fx_out(vec4(mixed, aMix)), mixAmt / 100.0);
    vec4 viewed = view < 0.5 ? result
                : view < 1.5 ? fx_out(vec4(max(rgb, vec3(0.0)), bl.a))
                : view < 2.5 ? vec4(fx_bright(orig, boostThresh / 100.0, 0.2).rgb, 1.0)
                : vec4(abs(result.rgb - orig.rgb) * 2.0, 1.0);
    return hx_finish(viewed, uv, orig);
}
"""
plugin("defocus", "Defocus",
       "Lens defocus with shaped aperture bokeh (round, hexagon, pentagon, "
       "octagon, Gaussian, catadioptric), highlight boost, anamorphic "
       "aspect, vignette bokeh and chromatic aberration.",
       DF_PARAMS,
       [("pass1.frag", DF_PASS1, 0.5, None),
        ("pass2.frag", DF_PASS2, 0.5, {"fxa": "fxa"}),
        ("pass3.frag", DF_PASS3, None, {"fxb": "fxb"})],
       [P("Soft Background", radius=10, boostGain=1.5, blurMix=90),
        P("Night Bokeh", radius=55, boostThresh=55, boostGain=14,
          boostSat=130),
        P("Hexagonal Iris", shape=1, radius=42, rotation=15, boostGain=9,
          edgeSoft=6),
        P("Anamorphic Oval", radius=38, aspectR=0.5, boostGain=7,
          chromaAmt=3),
        P("Catadioptric Mirror", shape=5, radius=48, ringAmt=90,
          ringWidth=38, boostGain=10),
        P("Gaussian Dream", shape=4, radius=30, boostGain=2, satAfter=112,
          glowAfter=25),
        P("Pentagon Vintage", shape=2, radius=40, rotation=8, boostGain=8,
          contrastAfter=92),
        P("Octagon Modern", shape=3, radius=36, boostGain=8, edgeSoft=10),
        P("Portrait Protect", radius=34, protectRadius=34, protectSoft=55,
          boostGain=5),
        P("Swirl Petzval", radius=30, swirlAmt=80, vignetteBokeh=90,
          boostGain=6),
        P("Creamy Highlights", radius=24, boostThresh=60, boostGain=6,
          falloff=1.2, satAfter=106),
        P("Extreme Blur", radius=120, quality=48, boostGain=16,
          noiseDither=25),
        P("Subtle Diffusion", radius=6, blurMix=55, glowAfter=18,
          boostGain=1)],
       margin=512)

# ============================================================ Z DEFOCUS
ZD_PARAMS = [
    LIMG("depthLayer", "Depth Layer"),
    E("depthChannel", "Depth Channel", ["Luminance", "Red", "Green", "Blue",
                                        "Alpha"], 0),
    E("fallback", "No Depth Layer: Use", ["Luminance", "Alpha",
                                          "Vertical Gradient",
                                          "Radial Gradient"], 0),
    B("invertDepth", "Invert Depth", False),
    F("focalPlane", "Focal Plane (%)", 0, 100, 55, 0.5),
    PT("focalPoint", "Focal Point", 0.5, 0.5),
    B("useFocalPoint", "Focus At Point Depth", False),
    F("dofRange", "Depth Of Field (%)", 0, 100, 18, 0.5),
    F("transition", "Focus Transition (%)", 1, 100, 35, 1),
    F("maxRadius", "Maximum Radius (px)", 0, 200, 42, 0.5),
    F("nearAmt", "Near Blur (%)", 0, 200, 100, 1),
    F("farAmt", "Far Blur (%)", 0, 200, 100, 1),
    F("nearBleed", "Near Bleed (%)", 0, 100, 55, 1),
    E("shape", "Aperture Shape", ["Round", "Hexagon", "Gaussian",
                                  "Catadioptric"], 0),
    ANG("rotation", "Aperture Rotation", 0),
    F("aspectR", "Aspect Ratio", 0.25, 4, 1, 0.01),
    F("boostThresh", "Highlight Threshold (%)", 0, 100, 70, 1),
    F("boostGain", "Highlight Boost", 0, 40, 5, 0.1),
    F("boostSat", "Highlight Saturation (%)", 0, 300, 115, 1),
    F("depthGamma", "Depth Gamma", 0.2, 4, 1, 0.01),
    F("depthNearClip", "Depth Near Clip (%)", 0, 95, 0, 1),
    F("depthFarClip", "Depth Far Clip (%)", 5, 100, 100, 1),
    F("depthBlur", "Depth Map Blur (px)", 0, 40, 2, 0.5),
    E("cocCurve", "CoC Curve", ["Linear", "Smooth", "Inverse Depth",
                                "Quadratic"], 1),
    F("edgeSoft", "Kernel Edge Softness (%)", 0, 100, 20, 1),
    F("ringAmt", "Ring (Catadioptric) (%)", 0, 100, 55, 1),
    F("chromaAmt", "Chromatic Aberration (px)", 0, 30, 0, 0.5),
    F("alphaBlur", "Alpha Blur (%)", 0, 100, 100, 1),
    I("quality", "Quality (taps)", 12, 48, 36),
    F("fgProtect", "Foreground Protect (%)", 0, 100, 35, 1),
    F("bgFill", "Background Fill (%)", 0, 100, 40, 1),
    F("sharpenFocus", "Sharpen In Focus (%)", 0, 200, 0, 1),
    F("satAfter", "Saturation After (%)", 0, 300, 100, 1),
    F("contrastAfter", "Contrast After (%)", 50, 200, 100, 1),
    F("noiseDither", "Dither (%)", 0, 100, 12, 1),
    F("seed", "Seed", 0, 100, 5, 1),
    E("view", "Output", ["Result", "Depth Map", "CoC Map", "Difference"], 0),
    F("gradientAngle", "Fallback Gradient Angle (deg)", -180, 180, 0, 1),
    F("depthScale", "Depth Scale (%)", 10, 400, 100, 1),
    F("mixAmt", "Mix (%)", 0, 100, 100, 1),
]
ZD_PASS1 = r"""
float hx_depth_raw(vec2 uv) {
    if (depthLayer_connected) {
        vec4 d = textureLod(depthLayer, uv, 0.0);
        vec3 ds = fx_straight(d).rgb;
        float v = depthChannel < 0.5 ? fx_luma(ds)
                : depthChannel < 1.5 ? ds.r
                : depthChannel < 2.5 ? ds.g
                : depthChannel < 3.5 ? ds.b : d.a;
        return v;
    }
    vec4 s = fx_src(uv);
    if (fallback < 0.5) return fx_luma(fx_straight(s).rgb);
    if (fallback < 1.5) return s.a;
    if (fallback < 2.5) {
        vec2 dir = vec2(sin(radians(gradientAngle)),
                        -cos(radians(gradientAngle)));
        return clamp(dot(uv - 0.5, dir) + 0.5, 0.0, 1.0);
    }
    float aspect = aurea.region.z / max(aurea.region.w, 1.0);
    return clamp(length((uv - focalPoint) * vec2(aspect, 1.0)) * 1.4, 0.0, 1.0);
}
float hx_depth(vec2 uv) {
    float v = hx_depth_raw(uv);
    if (depthBlur > 0.5) {
        float sum = v; float w = 1.0;
        for (int i = 0; i < 8; i++) {
            float ang = float(i) * 0.78539816;
            sum += hx_depth_raw(uv + fx_uv(vec2(cos(ang), sin(ang)) * depthBlur));
            w += 1.0;
        }
        v = sum / w;
    }
    v = hx_clip(v * depthScale / 100.0, depthNearClip / 100.0,
                depthFarClip / 100.0);
    v = pow(clamp(v, 0.0, 1.0), 1.0 / max(depthGamma, 0.05));
    if (invertDepth > 0.5) v = 1.0 - v;
    return v;
}
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_src(uv);
    vec4 st = fx_straight(orig);
    float depth = hx_depth(uv);
    float focus = useFocalPoint > 0.5 ? hx_depth(focalPoint)
                                       : focalPlane / 100.0;
    float dist = depth - focus;
    float halfDof = dofRange / 200.0;
    float excess = max(abs(dist) - halfDof, 0.0);
    float coc = excess / max(transition / 100.0, 0.01);
    if (cocCurve < 0.5) coc = clamp(coc, 0.0, 1.0);
    else if (cocCurve < 1.5) coc = smoothstep(0.0, 1.0, clamp(coc, 0.0, 1.0));
    else if (cocCurve < 2.5) {
        float inv = abs(1.0 / max(depth, 0.05) - 1.0 / max(focus, 0.05));
        coc = clamp(inv * 0.35 * (100.0 / max(transition, 1.0)), 0.0, 1.0);
        coc *= step(halfDof, abs(dist));
    } else coc = clamp(coc * coc, 0.0, 1.0);
    coc *= dist < 0.0 ? nearAmt / 100.0 : farAmt / 100.0;
    coc = clamp(coc, 0.0, 1.0);
    vec3 rgb = st.rgb;
    float lum = fx_luma(rgb);
    float k = smoothstep(boostThresh / 100.0, 1.0, lum) * coc;
    rgb = hx_sat(rgb * (1.0 + k * boostGain), mix(1.0, boostSat / 100.0, k));
    float signedCoc = coc * (dist < 0.0 ? -1.0 : 1.0);
    return vec4(rgb * st.a, signedCoc * 0.5 + 0.5);
}
"""
def zd_blur_pass(frac_expr):
    return r"""
float hx_ap_w(vec2 off, float r) {
    float d = length(off) / max(r, 0.001);
    if (shape < 0.5) return 1.0 - smoothstep(1.0 - edgeSoft / 100.0, 1.0, d);
    if (shape < 1.5) {
        float ang = atan(off.y, off.x);
        float local = mod(ang, 1.0471976) - 0.5235988;
        float polyR = 0.8660254 / max(cos(local), 0.2);
        return 1.0 - smoothstep(polyR * (1.0 - edgeSoft / 100.0), polyR, d);
    }
    if (shape < 2.5) return exp(-3.0 * d * d);
    float ring = smoothstep(0.35, 0.7, d) *
                 (1.0 - smoothstep(1.0 - edgeSoft / 100.0, 1.0, d));
    return mix(1.0 - smoothstep(1.0 - edgeSoft / 100.0, 1.0, d), ring,
               ringAmt / 100.0);
}
vec4 aurea_main(vec2 uv) {
    vec4 centerC = textureLod(fxa, uv, 0.0);
    float r = maxRadius * FRAC;
    if (r < 0.75) return centerC;
    vec4 sum = vec4(0.0); float wsum = 0.0;
    int taps = int(clamp(float(quality), 12.0, 48.0));
    for (int i = 0; i < 48; i++) {
        if (i >= taps) break;
        float t = (float(i) + 0.5) / float(taps);
        float ang = float(i) * 2.39996323 + seed * 0.31;
        vec2 off = vec2(cos(ang), sin(ang)) * r * sqrt(t);
        vec2 shaped = fx_rot(off, rotation);
        shaped.x *= aspectR;
        float w = hx_ap_w(fx_rot(off, rotation), r);
        if (w < 0.001) continue;
        vec4 s = textureLod(fxa, uv + fx_uv(shaped), 0.0);
        sum += vec4(s.rgb, abs(s.a * 2.0 - 1.0)) * w;
        wsum += w;
    }
    return wsum > 0.001 ? sum / wsum : centerC;
}
""".replace("FRAC", frac_expr)
ZD_PASS4 = r"""
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_src(uv);
    vec4 st = fx_straight(orig);
    vec4 cocTex = textureLod(fxa, uv, 0.0);
    float signedCoc = cocTex.a * 2.0 - 1.0;
    float coc = abs(signedCoc);
    float nearCoc = max(-signedCoc, 0.0);
    if (nearBleed > 0.1) {
        float mx = nearCoc;
        float rad = maxRadius * 0.6;
        for (int i = 0; i < 12; i++) {
            float ang = float(i) * 0.52359878;
            float na = textureLod(fxa, uv + fx_uv(vec2(cos(ang), sin(ang)) * rad), 0.0).a;
            mx = max(mx, max(-(na * 2.0 - 1.0), 0.0));
        }
        nearCoc = mix(nearCoc, mx, nearBleed / 100.0);
        coc = max(coc, nearCoc);
    }
    vec2 coff = fx_uv(vec2(chromaAmt, 0.0));
    vec4 smallB = textureLod(fxb, uv, 0.0);
    vec4 largeB;
    largeB.r = textureLod(fxc, uv + coff, 0.0).r;
    largeB.g = textureLod(fxc, uv, 0.0).g;
    largeB.b = textureLod(fxc, uv - coff, 0.0).b;
    largeB.a = textureLod(fxc, uv, 0.0).a;
    vec3 sharp = cocTex.rgb / max(st.a, 1e-4);
    vec3 mid = smallB.rgb / max(st.a, 1e-4);
    vec3 far = largeB.rgb / max(st.a, 1e-4);
    float fgW = fgProtect / 100.0 * (1.0 - coc);
    vec3 rgb = mix(sharp, mid, smoothstep(0.0, 0.55, coc));
    rgb = mix(rgb, far, smoothstep(0.45, 1.0, coc));
    rgb = mix(rgb, sharp, fgW * step(coc, 0.08));
    if (bgFill > 0.1 && signedCoc > 0.0)
        rgb = mix(rgb, far, bgFill / 100.0 * coc * 0.5);
    if (sharpenFocus > 0.1) {
        vec3 ref = fx_straight(fx_blur_src(uv, 2.0, 8)).rgb;
        rgb += (st.rgb - ref) * sharpenFocus / 100.0 * (1.0 - coc);
    }
    rgb = (rgb - 0.18) * contrastAfter / 100.0 + 0.18;
    rgb = hx_sat(rgb, satAfter / 100.0);
    if (noiseDither > 0.01) {
        float d = fx_hash(floor(uv * aurea.region.zw) + seed * 5.3) - 0.5;
        rgb += d * noiseDither / 100.0 / 255.0 * 6.0;
    }
    float aMix = mix(st.a, st.a * (1.0 - coc * 0.25), alphaBlur / 100.0);
    vec4 result = mix(orig, fx_out(vec4(max(rgb, vec3(0.0)), aMix)),
                      mixAmt / 100.0);
    vec4 viewed = view < 0.5 ? result
                : view < 1.5 ? vec4(vec3(cocTex.a), 1.0)
                : view < 2.5 ? vec4(coc, nearCoc, 1.0 - coc, 1.0)
                : vec4(abs(result.rgb - orig.rgb) * 2.0, 1.0);
    return hx_finish(viewed, uv, orig);
}
"""
plugin("z-defocus", "Z Defocus",
       "Depth-of-field defocus from a depth layer (circle of confusion, "
       "near/far blur, near bleed, shaped bokeh). Without a depth layer it "
       "falls back to luminance/alpha/gradient; occluded background cannot "
       "be truly reconstructed.",
       ZD_PARAMS,
       [("pass1.frag", ZD_PASS1, 0.5, None),
        ("pass2.frag", zd_blur_pass("0.35"), 0.5, {"fxa": "fxa"}),
        ("pass3.frag", zd_blur_pass("1.0"), 0.5, {"fxb": "fxb", "fxa": "fxa"}),
        ("pass4.frag", ZD_PASS4, None, {"fxc": "fxc", "fxa": "fxa",
                                        "fxb": "fxb"})],
       [P("Portrait Depth", focalPlane=55, dofRange=14, maxRadius=55,
          boostGain=7),
        P("Landscape Deep Focus", dofRange=55, maxRadius=22, transition=60),
        P("Macro Shallow", dofRange=5, maxRadius=85, transition=22,
          nearBleed=75),
        P("Night City Bokeh", maxRadius=70, boostThresh=50, boostGain=16,
          boostSat=135),
        P("Hexagon Aperture", shape=1, maxRadius=55, rotation=12,
          boostGain=10),
        P("Anamorphic Depth", aspectR=0.5, maxRadius=60, chromaAmt=3),
        P("Foreground Blur Only", farAmt=8, nearAmt=160, nearBleed=85),
        P("Background Blur Only", nearAmt=8, farAmt=160, bgFill=70),
        P("Tilt Shift Fake", fallback=2, gradientAngle=0, focalPlane=50,
          dofRange=22, maxRadius=48),
        P("Radial Focus", fallback=3, focalPlane=18, dofRange=16,
          maxRadius=52),
        P("Catadioptric Depth", shape=3, ringAmt=90, maxRadius=60,
          boostGain=12),
        P("Soft Gaussian DOF", shape=2, maxRadius=45, boostGain=2,
          transition=70),
        P("Depth Check", view=1, depthBlur=4)],
       margin=512)

# ============================================================ GLOW
GW_PARAMS = [
    E("glowSource", "Glow Source", ["Highlights", "Whole Image", "Alpha",
                                    "Saturation"], 0),
    F("threshold", "Threshold (%)", 0, 100, 55, 1),
    F("softness", "Threshold Softness (%)", 0, 100, 35, 1),
    F("radius", "Radius (px)", 0, 400, 60, 1),
    F("intensity", "Intensity (%)", 0, 400, 110, 1),
    F("tail", "Tail (Wide Glow) (%)", 0, 200, 55, 1),
    F("tailRadius", "Tail Radius (%)", 50, 600, 260, 5),
    F("aspectR", "Aspect Ratio", 0.2, 5, 1, 0.01),
    ANG("angle", "Glow Angle", 0),
    F("chroma", "Chromatic Spread (px)", 0, 60, 0, 0.5),
    COL("tint", "Tint", "#FFFFFF"),
    F("tintAmt", "Tint Amount (%)", 0, 100, 0, 1),
    F("glowSat", "Glow Saturation (%)", 0, 300, 115, 1),
    F("glowHue", "Glow Hue Shift (deg)", -180, 180, 0, 1),
    E("compMode", "Composite", ["Screen", "Add", "Soft Light", "Overlay",
                                "Lighten"], 0),
    F("knee", "Highlight Knee (%)", 0, 100, 30, 1),
    F("highlightClip", "Highlight Clip", 0.5, 20, 6, 0.1),
    F("gamma", "Glow Gamma", 0.3, 3, 1, 0.01),
    F("intR", "Red Intensity (%)", 0, 300, 100, 1),
    F("intG", "Green Intensity (%)", 0, 300, 100, 1),
    F("intB", "Blue Intensity (%)", 0, 300, 100, 1),
    F("innerRadius", "Inner Radius (%)", 5, 100, 35, 1),
    F("innerIntensity", "Inner Intensity (%)", 0, 300, 70, 1),
    F("flickerAmt", "Flicker (%)", 0, 100, 0, 1),
    F("flickerSpeed", "Flicker Speed (Hz)", 0, 30, 6, 0.5),
    F("seed", "Seed", 0, 100, 9, 1),
    F("noiseBreakup", "Noise Breakup (%)", 0, 100, 0, 1),
    F("noiseScale", "Noise Scale", 1, 80, 14, 1),
    F("edgeProtect", "Edge Protection (%)", 0, 100, 0, 1),
    F("alphaGlow", "Alpha Glow (%)", 0, 100, 35, 1),
    I("quality", "Quality (taps)", 8, 40, 24),
    E("falloff", "Falloff", ["Gaussian", "Linear", "Exponential",
                             "Inverse Square"], 0),
    PT("center", "Glow Centre", 0.5, 0.5),
    F("radialFalloff", "Radial Falloff (%)", 0, 100, 0, 1),
    F("darkGlow", "Glow Darks (%)", 0, 100, 0, 1),
    F("satProtect", "Saturated Colour Protect (%)", 0, 100, 0, 1),
    F("blackRestore", "Black Restore (%)", 0, 100, 0, 1),
    E("view", "Output", ["Result", "Glow Only", "Source Matte",
                         "Difference"], 0),
    F("mixAmt", "Mix (%)", 0, 100, 100, 1),
]
GW_PASS1 = r"""
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_src(uv);
    vec4 st = fx_straight(orig);
    vec3 rgb = st.rgb;
    float lum = fx_luma(rgb);
    vec3 hsv = fx_rgb2hsv(max(rgb, vec3(0.0)));
    float src = glowSource < 0.5 ? lum
              : glowSource < 1.5 ? 1.0
              : glowSource < 2.5 ? st.a : hsv.y;
    float th = threshold / 100.0;
    float k = smoothstep(th, th + max(softness / 100.0, 0.01), src);
    k = pow(k, 1.0 + knee / 100.0);
    float darkK = (1.0 - smoothstep(0.0, th + 0.1, lum)) * darkGlow / 100.0;
    k = clamp(k + darkK, 0.0, 1.0);
    k *= 1.0 - smoothstep(0.6, 1.0, hsv.y) * satProtect / 100.0;
    vec3 g = rgb * k;
    g = pow(max(g, vec3(0.0)), vec3(1.0 / max(gamma, 0.05)));
    g = min(g, vec3(highlightClip));
    g = hx_sat(g, glowSat / 100.0);
    if (abs(glowHue) > 0.01) {
        vec3 hv = fx_rgb2hsv(max(g, vec3(0.0)));
        hv.x = fract(hv.x + glowHue / 360.0);
        g = fx_hsv2rgb(hv);
    }
    g = mix(g, g * tint.rgb * 2.0, tintAmt / 100.0);
    g *= vec3(intR, intG, intB) / 100.0;
    return vec4(g * st.a, k * st.a);
}
"""
def gw_blur_pass(radius_expr):
    return r"""
vec4 aurea_main(vec2 uv) {
    float r = RADIUS_EXPR;
    if (r < 0.75) return textureLod(fxa, uv, 0.0);
    vec4 sum = vec4(0.0); float wsum = 0.0;
    int taps = int(clamp(float(quality), 8.0, 40.0));
    for (int i = 0; i < 40; i++) {
        if (i >= taps) break;
        float t = (float(i) + 0.5) / float(taps);
        float ang = float(i) * 2.39996323 + seed * 0.23;
        vec2 off = vec2(cos(ang), sin(ang)) * r * sqrt(t);
        off = fx_rot(off, angle);
        off.x *= aspectR;
        float w = falloff < 0.5 ? exp(-2.6 * t)
                : falloff < 1.5 ? 1.0 - sqrt(t)
                : falloff < 2.5 ? exp(-4.5 * t)
                : 1.0 / (1.0 + 9.0 * t);
        sum += textureLod(fxa, uv + fx_uv(off), 0.0) * w;
        wsum += w;
    }
    return sum / max(wsum, 1e-5);
}
""".replace("RADIUS_EXPR", radius_expr)
GW_PASS4 = r"""
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_src(uv);
    vec4 st = fx_straight(orig);
    vec2 coff = fx_uv(vec2(chroma, chroma * 0.6));
    vec4 inner;
    inner.r = textureLod(fxb, uv + coff, 0.0).r;
    inner.g = textureLod(fxb, uv, 0.0).g;
    inner.b = textureLod(fxb, uv - coff, 0.0).b;
    inner.a = textureLod(fxb, uv, 0.0).a;
    vec4 wide = textureLod(fxc, uv, 0.0);
    vec3 glow = inner.rgb * innerIntensity / 100.0 +
                wide.rgb * tail / 100.0;
    float flick = 1.0 + flickerAmt / 100.0 * 0.5 *
        (fx_hash(vec2(floor(aurea.time.x * flickerSpeed), seed)) - 0.5) * 2.0;
    glow *= intensity / 100.0 * flick;
    if (noiseBreakup > 0.1) {
        float n = fx_fbm(uv * noiseScale + seed, 3);
        glow *= mix(1.0, n * 1.8, noiseBreakup / 100.0);
    }
    float aspect = aurea.region.z / max(aurea.region.w, 1.0);
    float distC = length((uv - center) * vec2(aspect, 1.0));
    glow *= 1.0 - radialFalloff / 100.0 * smoothstep(0.15, 0.9, distC);
    if (edgeProtect > 0.1) glow *= 1.0 - hx_band(uv, 6.0) * edgeProtect / 100.0;
    vec3 base = st.rgb;
    vec3 comp;
    if (compMode < 0.5) comp = base + glow - base * glow;
    else if (compMode < 1.5) comp = base + glow;
    else if (compMode < 2.5) comp = fx_blend(base, clamp(glow, 0.0, 1.0), 5.0);
    else if (compMode < 3.5) comp = fx_blend(base, clamp(glow, 0.0, 1.0), 4.0);
    else comp = max(base, glow);
    float lum0 = fx_luma(base);
    comp = mix(comp, base, (1.0 - smoothstep(0.0, 0.18, lum0)) *
                           blackRestore / 100.0);
    float aOut = clamp(st.a + max(inner.a, wide.a) * alphaGlow / 100.0 *
                       intensity / 200.0, 0.0, 1.0);
    vec4 result = mix(orig, fx_out(vec4(max(comp, vec3(0.0)), aOut)),
                      mixAmt / 100.0);
    vec4 viewed = view < 0.5 ? result
                : view < 1.5 ? vec4(glow, 1.0)
                : view < 2.5 ? vec4(vec3(textureLod(fxa, uv, 0.0).a), 1.0)
                : vec4(abs(result.rgb - orig.rgb) * 2.0, 1.0);
    return hx_finish(viewed, uv, orig);
}
"""
plugin("glow", "Glow",
       "Highlight glow with threshold/knee extraction, inner and wide tail "
       "blur scales, tint, chromatic spread, flicker and noise breakup.",
       GW_PARAMS,
       [("pass1.frag", GW_PASS1, 0.5, None),
        ("pass2.frag", gw_blur_pass("radius * innerRadius / 100.0"), 0.25,
         {"fxa": "fxa"}),
        ("pass3.frag", gw_blur_pass("radius * tailRadius / 100.0"), 0.125,
         {"fxb": "fxb", "fxa": "fxa"}),
        ("pass4.frag", GW_PASS4, None, {"fxc": "fxc", "fxa": "fxa",
                                        "fxb": "fxb"})],
       [P("Soft Bloom", threshold=45, radius=70, intensity=85, tail=70),
        P("Neon Signs", threshold=35, radius=45, intensity=190, glowSat=160,
          compMode=1),
        P("Dreamy Diffusion", threshold=25, radius=110, intensity=65,
          softness=60, tail=110),
        P("Golden Glow", tint="#FFB35C", tintAmt=55, threshold=50,
          intensity=120),
        P("Cool Moonlight", tint="#7AA8FF", tintAmt=50, threshold=55,
          radius=80),
        P("Anamorphic Streak", aspectR=4.2, radius=55, intensity=140,
          chroma=6),
        P("Tight Sparkle", radius=22, innerRadius=55, innerIntensity=150,
          tail=20, threshold=65),
        P("Huge Halo", radius=160, tailRadius=420, tail=130, intensity=95),
        P("Flickering Practical", flickerAmt=55, flickerSpeed=9,
          intensity=150, tint="#FFC478", tintAmt=40),
        P("Smoky Glow", noiseBreakup=65, noiseScale=9, radius=90,
          intensity=100),
        P("Alpha Edge Glow", glowSource=2, threshold=20, radius=40,
          alphaGlow=80, intensity=130),
        P("Dark Mood Glow", darkGlow=55, threshold=70, radius=75,
          blackRestore=40),
        P("Glow Only Plate", view=1, intensity=160, radius=65)],
       margin=768)

# ============================================================ GRAIN
plugin(
    "grain", "Grain",
    "Procedural film grain with per-channel size and amount, shadow/"
    "midtone/highlight response, clumping, softness and animation. No "
    "bundled texture.",
    [F("intensity", "Intensity (%)", 0, 200, 55, 1),
     F("sizeAll", "Size (px)", 0.4, 12, 1.6, 0.1),
     F("redSize", "Red Size (%)", 10, 400, 100, 1),
     F("greenSize", "Green Size (%)", 10, 400, 100, 1),
     F("blueSize", "Blue Size (%)", 10, 400, 115, 1),
     F("redAmt", "Red Amount (%)", 0, 200, 100, 1),
     F("greenAmt", "Green Amount (%)", 0, 200, 100, 1),
     F("blueAmt", "Blue Amount (%)", 0, 200, 110, 1),
     F("colorAmt", "Colour Grain (%)", 0, 100, 45, 1),
     F("softness", "Softness (%)", 0, 100, 35, 1),
     F("shadowResp", "Shadow Response (%)", 0, 200, 85, 1),
     F("midResp", "Midtone Response (%)", 0, 200, 100, 1),
     F("highResp", "Highlight Response (%)", 0, 200, 55, 1),
     F("midBias", "Midtone Bias (%)", 5, 95, 45, 1),
     F("respWidth", "Response Width (%)", 5, 100, 55, 1),
     B("animated", "Animated", True),
     F("grainRate", "Animation Rate (fps)", 1, 60, 24, 1),
     F("seed", "Seed", 0, 100, 11, 1),
     E("shape", "Grain Shape", ["Round", "Square", "Clumped", "Streaky"], 0),
     F("clumpScale", "Clump Scale", 1, 60, 9, 1),
     F("clumpAmt", "Clump Amount (%)", 0, 100, 40, 1),
     F("contrast", "Grain Contrast (%)", 10, 300, 100, 1),
     F("gamma", "Grain Gamma", 0.3, 3, 1, 0.01),
     E("distribution", "Distribution", ["Gaussian-ish", "Uniform",
                                        "Sparse Specks"], 0),
     F("lumaOnly", "Luma Only (%)", 0, 100, 0, 1),
     F("satAfter", "Saturation After (%)", 0, 200, 100, 1),
     F("hueShift", "Grain Hue Shift (deg)", -180, 180, 0, 1),
     F("sharpen", "Grain Sharpen (%)", 0, 200, 0, 1),
     F("staticAmt", "Static Grain (%)", 0, 100, 0, 1),
     F("flickerAmt", "Exposure Flicker (%)", 0, 50, 0, 0.5),
     F("alphaGrain", "Alpha Grain (%)", 0, 100, 0, 1),
     F("edgeProtect", "Edge Protection (%)", 0, 100, 0, 1),
     F("plateMatch", "Plate Match (blur mix) (%)", 0, 100, 0, 1),
     F("blackLift", "Black Lift With Grain (%)", 0, 100, 0, 1),
     E("view", "Output", ["Result", "Grain Only", "Difference"], 0),
     F("aspectR", "Grain Aspect", 0.25, 4, 1, 0.01),
     ANG("angle", "Grain Angle", 0),
     F("sizeVariation", "Size Variation (%)", 0, 100, 25, 1),
     F("density", "Density (%)", 5, 100, 100, 1),
     F("mixAmt", "Mix (%)", 0, 100, 100, 1)],
    [("main.frag", r"""
float hx_grain_cell(vec2 p, float seedOff) {
    vec2 ip = floor(p); vec2 fp = fract(p);
    float h = fx_hash(ip + seedOff);
    if (shape < 0.5) {
        vec2 c = fx_hash2(ip + seedOff) * 0.7 + 0.15;
        float d = length(fp - c);
        return h * smoothstep(0.85, 0.15, d) + (h - 0.5) * 0.4;
    }
    if (shape < 1.5) return h;
    if (shape < 2.5) {
        float cl = fx_fbm(p / max(clumpScale, 1.0) * 6.0 + seedOff, 3);
        return mix(h, cl, clumpAmt / 100.0);
    }
    return fx_hash(vec2(ip.x, floor(p.y * 0.25)) + seedOff);
}
float hx_grain_chan(vec2 px, float sizePx, float seedOff, float frame) {
    vec2 p = fx_rot(px, angle) / max(sizePx, 0.2);
    p.x *= aspectR;
    float var = 1.0 + (fx_hash(floor(p / 7.0) + seed) - 0.5) *
                sizeVariation / 100.0;
    p /= max(var, 0.3);
    float g = hx_grain_cell(p + frame * 37.0, seedOff);
    if (softness > 1.0) {
        float g2 = hx_grain_cell(p * 0.5 + frame * 37.0, seedOff + 4.7);
        g = mix(g, g2, softness / 100.0 * 0.65);
    }
    if (distribution < 0.5) {
        float g3 = hx_grain_cell(p + 13.1 + frame * 37.0, seedOff + 9.2);
        g = (g + g3) * 0.5;
    } else if (distribution > 1.5) {
        g = smoothstep(0.72, 0.98, g) * 1.6 - 0.3;
    }
    float dens = step(1.0 - density / 100.0,
                      fx_hash(floor(p) + seedOff + 21.0));
    g = mix(0.5, g, dens);
    g = pow(clamp(g, 0.0, 1.0), 1.0 / max(gamma, 0.05));
    return (g - 0.5) * contrast / 100.0;
}
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_src(uv);
    vec4 st = fx_straight(orig);
    vec2 px = fx_px(uv);
    float frame = animated > 0.5 ? floor(aurea.time.x * grainRate) : 0.0;
    float frameMix = staticAmt / 100.0;
    vec3 grain;
    grain.r = hx_grain_chan(px, sizeAll * redSize / 100.0, seed, frame);
    grain.g = hx_grain_chan(px, sizeAll * greenSize / 100.0, seed + 31.0, frame);
    grain.b = hx_grain_chan(px, sizeAll * blueSize / 100.0, seed + 57.0, frame);
    if (frameMix > 0.01) {
        vec3 still;
        still.r = hx_grain_chan(px, sizeAll * redSize / 100.0, seed, 0.0);
        still.g = hx_grain_chan(px, sizeAll * greenSize / 100.0, seed + 31.0, 0.0);
        still.b = hx_grain_chan(px, sizeAll * blueSize / 100.0, seed + 57.0, 0.0);
        grain = mix(grain, still, frameMix);
    }
    grain *= vec3(redAmt, greenAmt, blueAmt) / 100.0;
    float mono = fx_luma(grain + 0.5) - 0.5;
    grain = mix(vec3(mono), grain, colorAmt / 100.0);
    grain = mix(grain, vec3(mono), lumaOnly / 100.0);
    if (abs(hueShift) > 0.01) {
        vec3 hv = fx_rgb2hsv(clamp(grain + 0.5, 0.0, 1.0));
        hv.x = fract(hv.x + hueShift / 360.0);
        grain = fx_hsv2rgb(hv) - 0.5;
    }
    float lum = fx_luma(st.rgb);
    float mid = midBias / 100.0; float wid = respWidth / 100.0;
    float resp = mix(shadowResp, midResp,
                     smoothstep(mid - wid, mid, lum));
    resp = mix(resp, highResp, smoothstep(mid, mid + wid, lum)) / 100.0;
    float edgeW = 1.0 - hx_band(uv, 4.0) * edgeProtect / 100.0;
    vec3 base = st.rgb;
    if (plateMatch > 0.1)
        base = mix(base, fx_straight(fx_blur_src(uv, 2.5, 8)).rgb,
                   plateMatch / 100.0 * 0.6);
    if (sharpen > 0.1) {
        vec3 ref = fx_straight(fx_blur_src(uv, 1.8, 8)).rgb;
        base += (st.rgb - ref) * sharpen / 100.0 * 0.6;
    }
    float flick = 1.0 + flickerAmt / 100.0 *
        (fx_hash(vec2(frame, seed)) - 0.5);
    vec3 rgb = base * flick + grain * intensity / 100.0 * 0.32 * resp *
               edgeW * st.a;
    rgb += blackLift / 100.0 * 0.08 * (1.0 - smoothstep(0.0, 0.3, lum));
    rgb = hx_sat(rgb, satAfter / 100.0);
    float aOut = clamp(st.a + mono * alphaGrain / 100.0 * 0.4, 0.0, 1.0);
    vec4 result = mix(orig, fx_out(vec4(max(rgb, vec3(0.0)), aOut)),
                      mixAmt / 100.0);
    vec4 viewed = view < 0.5 ? result
                : view < 1.5 ? vec4(grain + 0.5, 1.0)
                : vec4(abs(result.rgb - orig.rgb) * 3.0, 1.0);
    return hx_finish(viewed, uv, orig);
}
""", None, None)],
    [P("35mm Fine", intensity=42, sizeAll=1.2, colorAmt=30, softness=45),
     P("16mm Chunky", intensity=85, sizeAll=2.6, clumpAmt=55, shape=2,
       contrast=118),
     P("Super 8", intensity=120, sizeAll=3.4, shape=2, flickerAmt=14,
       satAfter=82),
     P("Digital Clean Match", intensity=26, sizeAll=1.0, colorAmt=65,
       shadowResp=120, highResp=35),
     P("High ISO Night", intensity=105, sizeAll=1.8, colorAmt=80,
       blueAmt=145, shadowResp=150),
     P("Mono Documentary", lumaOnly=100, intensity=75, sizeAll=2.0,
       contrast=125),
     P("Sparse Specks", distribution=2, intensity=90, density=55,
       sizeAll=1.4),
     P("Streaky Video Noise", shape=3, intensity=60, aspectR=2.6,
       colorAmt=70),
     P("Static Print Grain", animated=False, staticAmt=100, intensity=58,
       sizeAll=1.7),
     P("Shadow Grain Only", shadowResp=170, midResp=45, highResp=8,
       intensity=80),
     P("Highlight Grain Only", shadowResp=10, midResp=50, highResp=165,
       intensity=80),
     P("Soft Diffusion Grain", softness=85, sizeAll=2.2, intensity=48,
       plateMatch=35),
     P("Grain Only Plate", view=1, intensity=100, colorAmt=60)],
    margin=16)

# ============================================================ SHARPEN
SH_PARAMS = [
    F("amount", "Amount (%)", 0, 400, 85, 1),
    F("radius", "Radius (px)", 0.3, 30, 2.2, 0.1),
    F("threshold", "Threshold (%)", 0, 90, 6, 0.5),
    F("haloLimit", "Halo Limit (%)", 0, 100, 65, 1),
    B("lumaOnly", "Luma Only", True),
    F("fineAmt", "Fine Detail (%)", 0, 300, 70, 1),
    F("fineRadius", "Fine Radius (px)", 0.3, 8, 1.0, 0.1),
    F("medAmt", "Medium Detail (%)", 0, 300, 45, 1),
    F("medRadius", "Medium Radius (px)", 1, 30, 4.5, 0.5),
    F("coarseAmt", "Coarse Detail / Clarity (%)", 0, 300, 25, 1),
    F("coarseRadius", "Coarse Radius (px)", 4, 90, 16, 1),
    F("edgeMaskThresh", "Edge Mask Threshold (%)", 0, 90, 10, 1),
    F("edgeMaskSoft", "Edge Mask Softness (%)", 0, 100, 45, 1),
    F("chromaAmt", "Chroma Sharpen (%)", 0, 200, 25, 1),
    F("alphaAmt", "Alpha Sharpen (%)", 0, 200, 0, 1),
    F("gamma", "Working Gamma", 0.4, 3, 1, 0.01),
    F("contrast", "Contrast After (%)", 50, 200, 100, 1),
    F("textureAmt", "Texture (%)", 0, 200, 0, 1),
    F("dehalo", "Dehalo (%)", 0, 100, 30, 1),
    F("noiseProtect", "Noise Protection (%)", 0, 100, 35, 1),
    F("skinProtect", "Skin Protection (%)", 0, 100, 0, 1),
    F("shadowAmt", "Shadow Sharpen (%)", 0, 200, 80, 1),
    F("highAmt", "Highlight Sharpen (%)", 0, 200, 90, 1),
    E("method", "Method", ["Unsharp Mask", "High Pass Overlay",
                           "Detail Equalise"], 0),
    F("directionAmt", "Directional (%)", 0, 100, 0, 1),
    ANG("direction", "Direction", 0),
    F("aspectR", "Kernel Aspect", 0.25, 4, 1, 0.01),
    F("preBlur", "Pre-Blur Denoise (px)", 0, 8, 0, 0.25),
    F("satAfter", "Saturation After (%)", 0, 200, 100, 1),
    F("blackRestore", "Black Restore (%)", 0, 100, 0, 1),
    F("whiteRestore", "White Restore (%)", 0, 100, 0, 1),
    E("view", "Output", ["Result", "Detail Map", "Edge Mask",
                         "Difference"], 0),
    I("quality", "Quality (taps)", 8, 32, 16),
    F("ringingGuard", "Ringing Guard (%)", 0, 100, 40, 1),
    F("microContrast", "Micro Contrast (%)", 0, 200, 0, 1),
    F("amountScale", "Amount Scale By Edge (%)", 0, 100, 0, 1),
    F("seed", "Seed", 0, 100, 4, 1),
    F("ditherAmt", "Dither (%)", 0, 100, 8, 1),
    F("mixAmt", "Mix (%)", 0, 100, 100, 1),
]
SH_PASS1 = r"""
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_src(uv);
    if (preBlur > 0.1) return fx_blur_src(uv, preBlur, 12);
    return orig;
}
"""
SH_PASS2 = r"""
vec4 aurea_main(vec2 uv) {
    int taps = int(clamp(float(quality), 8.0, 32.0));
    vec4 fine = fx_blur_tex(fxa, uv, fineRadius, taps);
    return fine;
}
"""
SH_PASS3 = r"""
vec3 hx_detail(vec3 base, vec3 blur, float amt) {
    vec3 d = base - blur;
    float dl = fx_luma(d);
    float gate = smoothstep(threshold / 100.0 * 0.4,
                            threshold / 100.0 * 0.4 + 0.03, abs(dl));
    d *= gate;
    float lim = haloLimit / 100.0 * 0.45 + 0.02;
    d = clamp(d, vec3(-lim), vec3(lim));
    return d * amt / 100.0;
}
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_src(uv);
    vec4 st = fx_straight(orig);
    vec3 base = pow(max(st.rgb, vec3(0.0)), vec3(1.0 / max(gamma, 0.05)));
    int taps = int(clamp(float(quality), 8.0, 32.0));
    vec3 fineB = fx_straight(textureLod(fxb, uv, 0.0)).rgb;
    vec3 medB = fx_straight(fx_blur_tex(fxa, uv, medRadius, taps)).rgb;
    vec3 coarseB = fx_straight(fx_blur_tex(fxa, uv, coarseRadius, taps)).rgb;
    vec3 mainB = fx_straight(fx_blur_tex(fxa, uv, radius, taps)).rgb;
    if (directionAmt > 0.1) {
        vec2 doff = fx_uv(fx_dir(direction) * radius);
        vec3 dirB = fx_straight((fx_src(uv + doff) + fx_src(uv - doff)) * 0.5).rgb;
        mainB = mix(mainB, dirB, directionAmt / 100.0);
    }
    mainB = mix(mainB, vec3(fx_luma(mainB)), (aspectR - 1.0) * 0.05);
    float edge = clamp(abs(fx_luma(base) - fx_luma(medB)) * 5.0, 0.0, 1.0);
    float edgeMask = smoothstep(edgeMaskThresh / 100.0,
                                edgeMaskThresh / 100.0 +
                                edgeMaskSoft / 100.0 * 0.5 + 0.01, edge);
    float lum = fx_luma(base);
    float zoneW = mix(shadowAmt, highAmt, smoothstep(0.15, 0.85, lum)) / 100.0;
    vec3 hsv = fx_rgb2hsv(max(base, vec3(0.0)));
    float skinD = hx_hue_dist(hsv.x * 360.0, 28.0);
    float skinW = 1.0 - (1.0 - smoothstep(12.0, 38.0, skinD)) *
                  smoothstep(0.08, 0.3, hsv.y) * skinProtect / 100.0;
    float noiseW = 1.0 - (1.0 - edgeMask) * noiseProtect / 100.0 * 0.8;
    float scaleW = mix(1.0, edgeMask, amountScale / 100.0);
    float w = zoneW * skinW * noiseW * scaleW;
    vec3 detail = hx_detail(base, mainB, amount) +
                  hx_detail(base, fineB, fineAmt) +
                  hx_detail(fineB, medB, medAmt) +
                  hx_detail(medB, coarseB, coarseAmt);
    detail += (base - coarseB) * textureAmt / 100.0 * 0.5;
    detail += (base - fineB) * microContrast / 100.0 * 0.4;
    if (lumaOnly > 0.5) {
        float dl = fx_luma(detail);
        vec3 chromaD = detail - vec3(dl);
        detail = vec3(dl) + chromaD * chromaAmt / 100.0;
    } else {
        detail = mix(detail, vec3(fx_luma(detail)),
                     1.0 - chromaAmt / 100.0);
    }
    vec3 rgb;
    if (method < 0.5) rgb = base + detail * w;
    else if (method < 1.5) rgb = fx_blend(base, clamp(detail + 0.5, 0.0, 1.0), 4.0);
    else rgb = base + detail * w * (1.0 - edgeMask * 0.55);
    float ring = clamp(abs(fx_luma(detail)) * 3.0, 0.0, 1.0);
    rgb = mix(rgb, base + detail * w * 0.4, ring * ringingGuard / 100.0 * 0.5);
    float halo = smoothstep(0.75, 1.0, lum) * dehalo / 100.0;
    rgb = mix(rgb, min(rgb, base * 1.05), halo);
    rgb = (rgb - 0.18) * contrast / 100.0 + 0.18;
    rgb = hx_sat(rgb, satAfter / 100.0);
    rgb = pow(max(rgb, vec3(0.0)), vec3(max(gamma, 0.05)));
    float blkW = (1.0 - smoothstep(0.0, 0.2, lum)) * blackRestore / 100.0;
    float whtW = smoothstep(0.8, 1.0, lum) * whiteRestore / 100.0;
    rgb = mix(rgb, st.rgb, clamp(blkW + whtW, 0.0, 1.0));
    if (ditherAmt > 0.01) {
        float d = fx_hash(floor(uv * aurea.region.zw) + seed * 9.1) - 0.5;
        rgb += d * ditherAmt / 100.0 / 255.0 * 5.0;
    }
    float aOut = st.a;
    if (alphaAmt > 0.1) {
        float aBlur = hx_alpha_blur(uv, radius);
        aOut = clamp(st.a + (st.a - aBlur) * alphaAmt / 100.0, 0.0, 1.0);
    }
    vec4 result = mix(orig, fx_out(vec4(max(rgb, vec3(0.0)), aOut)),
                      mixAmt / 100.0);
    vec4 viewed = view < 0.5 ? result
                : view < 1.5 ? vec4(clamp(detail * 2.0 + 0.5, 0.0, 1.0), 1.0)
                : view < 2.5 ? vec4(vec3(edgeMask), 1.0)
                : vec4(abs(result.rgb - orig.rgb) * 3.0, 1.0);
    return hx_finish(viewed, uv, orig);
}
"""
plugin("sharpen", "Sharpen",
       "Multi-scale sharpening (fine/medium/coarse detail bands) with "
       "threshold, halo limit, edge mask, noise and skin protection.",
       SH_PARAMS,
       [("pass1.frag", SH_PASS1, 0.5, None),
        ("pass2.frag", SH_PASS2, 0.5, {"fxa": "fxa"}),
        ("pass3.frag", SH_PASS3, None, {"fxb": "fxb", "fxa": "fxa"})],
       [P("Output Sharpen", amount=110, radius=1.6, fineAmt=90, threshold=3),
        P("Capture Sharpen", amount=70, radius=2.8, preBlur=0.8,
          noiseProtect=55),
        P("Portrait Skin Safe", skinProtect=85, fineAmt=45, medAmt=60,
          threshold=9),
        P("Landscape Detail", fineAmt=120, medAmt=85, coarseAmt=45,
          textureAmt=55),
        P("Clarity Punch", coarseAmt=110, coarseRadius=28, amount=40,
          contrast=108),
        P("Texture Enhance", textureAmt=130, microContrast=80, fineAmt=60),
        P("Dehalo Recovery", dehalo=85, haloLimit=35, amount=95,
          ringingGuard=75),
        P("Soft Focus Rescue", amount=180, radius=3.6, medAmt=110,
          threshold=4),
        P("High Pass Overlay", method=1, amount=120, radius=3.0),
        P("Detail Equalise", method=2, fineAmt=100, medAmt=70,
          coarseAmt=40),
        P("Alpha Edge Crisp", alphaAmt=140, amount=60, fineAmt=80),
        P("Noisy Source Safe", preBlur=1.6, noiseProtect=85, threshold=14,
          amount=75),
        P("Detail Map Check", view=1, amount=120)],
       margin=128)

# ============================================================ EDGE / MATTE BLUR (shared builder)
def edge_blur_params(matte_only):
    return [
        F("radius", "Blur Radius (px)", 0, 120, 14 if not matte_only else 8, 0.5),
        F("bandWidth", "Edge Band Width (px)", 1, 120, 18, 1),
        F("bandSoft", "Band Softness (%)", 0, 100, 55, 1),
        E("side", "Side", ["Both Sides", "Inside Only", "Outside Only"], 0),
        F("amount", "Amount (%)", 0, 100, 100, 1),
        F("edgeThresh", "Edge Threshold (%)", 0, 90, 4, 1),
        F("alphaGamma", "Alpha Gamma", 0.2, 4, 1, 0.01),
        F("colorBlur", "Colour Blur (%)", 0, 100, 100 if not matte_only else 35, 1),
        F("alphaBlur", "Alpha Blur (%)", 0, 100, 85, 1),
        F("preserveDetail", "Preserve Detail (%)", 0, 100, 25, 1),
        F("detailThresh", "Detail Threshold (%)", 0, 90, 18, 1),
        ANG("angle", "Blur Angle", 0),
        F("anisotropy", "Anisotropy (%)", 0, 95, 0, 1),
        F("chromaAmt", "Chromatic Spread (px)", 0, 30, 0, 0.5),
        E("falloff", "Falloff", ["Gaussian", "Linear", "Smoothstep"], 0),
        F("innerFade", "Inner Fade (%)", 0, 100, 30, 1),
        F("outerFade", "Outer Fade (%)", 0, 100, 30, 1),
        COL("edgeTint", "Edge Tint", "#FFFFFF"),
        F("edgeTintAmt", "Edge Tint Amount (%)", 0, 100, 0, 1),
        F("clipBlack", "Matte Clip Black (%)", 0, 95, 0, 0.5),
        F("clipWhite", "Matte Clip White (%)", 5, 100, 100, 0.5),
        F("chanR", "Red Blur (%)", 0, 200, 100, 1),
        F("chanG", "Green Blur (%)", 0, 200, 100, 1),
        F("chanB", "Blue Blur (%)", 0, 200, 100, 1),
        F("chanA", "Alpha Channel Blur (%)", 0, 200, 100, 1),
        F("coreProtect", "Solid Core Protect (%)", 0, 100, 55, 1),
        F("coreThresh", "Core Threshold (%)", 50, 100, 92, 1),
        F("shrink", "Shrink / Grow (px)", -30, 30, 0, 0.5),
        F("featherInner", "Inner Feather (px)", 0, 60, 0, 0.5),
        F("featherOuter", "Outer Feather (px)", 0, 60, 0, 0.5),
        E("shape", "Kernel Shape", ["Round", "Square", "Diamond"], 0),
        I("quality", "Quality (taps)", 8, 40, 24),
        F("noiseAmt", "Edge Noise Breakup (%)", 0, 100, 0, 1),
        F("noiseScale", "Noise Scale", 1, 60, 10, 1),
        F("seed", "Seed", 0, 100, 6, 1),
        F("satEdge", "Edge Saturation (%)", 0, 200, 100, 1),
        F("contrastEdge", "Edge Contrast (%)", 50, 200, 100, 1),
        E("view", "Output", VIEWS, 0),
        F("mixAmt", "Mix (%)", 0, 100, 100, 1),
    ]

EB_PASS1 = r"""
vec4 aurea_main(vec2 uv) {
    int taps = int(clamp(float(quality), 8.0, 40.0));
    vec4 sum = vec4(0.0); float wsum = 0.0;
    for (int i = 0; i < 40; i++) {
        if (i >= taps) break;
        float t = (float(i) + 0.5) / float(taps);
        float ang = float(i) * 2.39996323 + seed * 0.19;
        vec2 off = vec2(cos(ang), sin(ang)) * radius * sqrt(t);
        off = fx_rot(off, angle);
        off.y *= 1.0 - anisotropy / 100.0 * 0.85;
        float metric = shape < 0.5 ? sqrt(t)
                     : shape < 1.5 ? max(abs(off.x), abs(off.y)) / max(radius, 0.001)
                     : (abs(off.x) + abs(off.y)) / max(radius, 0.001);
        float w = falloff < 0.5 ? exp(-2.4 * metric * metric)
                : falloff < 1.5 ? clamp(1.0 - metric, 0.0, 1.0)
                : 1.0 - smoothstep(0.0, 1.0, metric);
        sum += fx_src(uv + fx_uv(off)) * w;
        wsum += w;
    }
    return sum / max(wsum, 1e-5);
}
"""
EB_PASS2 = r"""
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_src(uv);
    vec4 st = fx_straight(orig);
    vec2 coff = fx_uv(vec2(chromaAmt, 0.0));
    vec4 bl;
    bl.r = textureLod(fxa, uv + coff, 0.0).r;
    bl.g = textureLod(fxa, uv, 0.0).g;
    bl.b = textureLod(fxa, uv - coff, 0.0).b;
    bl.a = textureLod(fxa, uv, 0.0).a;
    vec3 blRgb = bl.rgb / max(bl.a, 1e-4);
    float band = hx_band(uv, bandWidth);
    band = pow(band, 1.0 / max(alphaGamma, 0.05));
    band = smoothstep(edgeThresh / 100.0,
                      edgeThresh / 100.0 + bandSoft / 100.0 * 0.6 + 0.01, band);
    float aBlur = hx_alpha_blur(uv, bandWidth);
    float inside = smoothstep(0.5, 0.95, aBlur);
    float outside = 1.0 - smoothstep(0.05, 0.5, aBlur);
    float sideW = side < 0.5 ? 1.0 : side < 1.5 ? inside : outside;
    float fade = mix(1.0 - innerFade / 100.0 * inside, 1.0, 0.5) *
                 mix(1.0 - outerFade / 100.0 * outside, 1.0, 0.5);
    float core = smoothstep(coreThresh / 100.0, 1.0, st.a) *
                 smoothstep(coreThresh / 100.0, 1.0, aBlur);
    float w = band * sideW * fade * (1.0 - core * coreProtect / 100.0);
    if (noiseAmt > 0.1) {
        float n = fx_fbm(uv * noiseScale + seed, 3);
        w *= mix(1.0, n * 1.9, noiseAmt / 100.0);
    }
    float detail = clamp(abs(fx_luma(st.rgb) - fx_luma(blRgb)) * 4.0, 0.0, 1.0);
    float detailW = 1.0 - smoothstep(detailThresh / 100.0, 0.9, detail) *
                    preserveDetail / 100.0;
    w = clamp(w * detailW * amount / 100.0, 0.0, 1.0);
    vec3 chanW = vec3(chanR, chanG, chanB) / 100.0;
    vec3 rgb = mix(st.rgb, blRgb, clamp(w * colorBlur / 100.0 * chanW, 0.0, 1.0));
    rgb = mix(rgb, rgb * edgeTint.rgb * 2.0, edgeTintAmt / 100.0 * w);
    rgb = hx_sat(rgb, mix(1.0, satEdge / 100.0, w));
    rgb = (rgb - 0.18) * mix(1.0, contrastEdge / 100.0, w) + 0.18;
    float a = st.a;
    float aTarget = mix(st.a, bl.a, clamp(w * alphaBlur / 100.0 *
                                           chanA / 100.0, 0.0, 1.0));
    a = aTarget;
    if (abs(shrink) > 0.1)
        a = hx_resize_alpha(uv, -shrink, shape, 1.0, angle, 0.35);
    if (featherInner > 0.1)
        a = mix(a, hx_alpha_blur(uv, featherInner), inside * 0.7);
    if (featherOuter > 0.1)
        a = mix(a, hx_alpha_blur(uv, featherOuter), outside * 0.7);
    a = hx_clip(a, clipBlack / 100.0, clipWhite / 100.0);
    vec4 result = mix(orig, fx_out(vec4(max(rgb, vec3(0.0)), a)),
                      mixAmt / 100.0);
    vec4 viewed = hx_view(result, a, band, orig, view);
    return hx_finish(viewed, uv, orig);
}
"""
plugin("edge-blur", "Edge Blur",
       "Blurs only the matte edge band (inside, outside or both) to hide "
       "key/roto edges, with detail preservation, shrink/grow and feather.",
       edge_blur_params(False),
       [("pass1.frag", EB_PASS1, 0.5, None),
        ("pass2.frag", EB_PASS2, None, {"fxa": "fxa"})],
       [P("Key Edge Soften", radius=12, bandWidth=16, amount=90),
        P("Hair Edge Blend", radius=8, bandWidth=24, preserveDetail=65,
          alphaBlur=60),
        P("Hard Roto Fix", radius=18, bandWidth=12, side=1, shrink=1.5),
        P("Outer Glow Edge", side=2, radius=26, bandWidth=34,
          edgeTint="#FFE0B8", edgeTintAmt=35),
        P("Motion Blur Edge", radius=20, anisotropy=80, angle=25,
          bandWidth=28),
        P("Chroma Fringe Hide", chromaAmt=5, radius=10, chanR=140,
          chanB=140, satEdge=70),
        P("Feathered Cutout", featherInner=10, featherOuter=14, radius=10,
          alphaBlur=95),
        P("Shrink And Blur", shrink=3, radius=9, clipBlack=5),
        P("Grow And Blur", shrink=-3, radius=9, clipWhite=95),
        P("Noisy Edge Breakup", noiseAmt=60, noiseScale=8, radius=14),
        P("Square Kernel", shape=1, radius=16, bandWidth=20),
        P("Subtle Integration", radius=6, amount=55, preserveDetail=50),
        P("Edge Band Check", view=2, bandWidth=22)],
       margin=256)
plugin("matte-blur", "Matte Blur",
       "Blurs the matte itself (alpha) with edge-only or full-frame modes, "
       "core protection, shrink/grow, feather and clip.",
       edge_blur_params(True),
       [("pass1.frag", EB_PASS1, 0.5, None),
        ("pass2.frag", EB_PASS2, None, {"fxa": "fxa"})],
       [P("Soft Matte", radius=10, bandWidth=26, alphaBlur=100),
        P("Hair Feather", radius=6, bandWidth=34, preserveDetail=70,
          coreProtect=80),
        P("Hard Edge Rescue", radius=18, shrink=2, clipBlack=6),
        P("Full Frame Feather", bandWidth=120, radius=14, side=0,
          coreProtect=15),
        P("Inside Only Blur", side=1, radius=12, bandWidth=22),
        P("Outside Only Blur", side=2, radius=12, bandWidth=22),
        P("Motion Matte", anisotropy=85, radius=22, bandWidth=30),
        P("Choke Plus Blur", shrink=4, radius=8, clipBlack=9,
          clipWhite=94),
        P("Expand Plus Blur", shrink=-4, radius=8, clipWhite=96),
        P("Organic Edge", noiseAmt=55, noiseScale=7, radius=11),
        P("Diamond Kernel", shape=2, radius=15, bandWidth=24),
        P("Colour Keep Matte Blur", colorBlur=0, alphaBlur=100, radius=12),
        P("Matte Check", view=1, radius=10, bandWidth=28)],
       margin=256)

# ============================================================ ERODE / DILATE
plugin(
    "erode-dilate", "Erode / Dilate",
    "Shrinks or grows the matte by a signed pixel amount with shaped "
    "footprint, softening, colour extension into grown areas and edge "
    "feather.",
    [F("amount", "Amount (px, + dilate)", -60, 60, 4, 0.5),
     E("shape", "Footprint Shape", ["Round", "Square", "Diamond"], 0),
     ANG("rotation", "Footprint Rotation", 0),
     F("aspectR", "Aspect Ratio", 0.25, 4, 1, 0.01),
     F("soften", "Soften (%)", 0, 100, 30, 1),
     I("iterations", "Iterations", 1, 8, 1),
     F("alphaGamma", "Alpha Gamma", 0.2, 4, 1, 0.01),
     F("clipBlack", "Clip Black (%)", 0, 95, 0, 0.5),
     F("clipWhite", "Clip White (%)", 5, 100, 100, 0.5),
     F("colorExtend", "Colour Extend (%)", 0, 100, 75, 1),
     F("extendRadius", "Extend Radius (px)", 0, 90, 24, 1),
     COL("edgeTint", "Edge Tint", "#FFFFFF"),
     F("edgeTintAmt", "Edge Tint Amount (%)", 0, 100, 0, 1),
     F("preserveColor", "Preserve Original Colour (%)", 0, 100, 60, 1),
     F("threshold", "Matte Threshold (%)", 0, 95, 0, 1),
     F("featherInner", "Inner Feather (px)", 0, 60, 0, 0.5),
     F("featherOuter", "Outer Feather (px)", 0, 60, 0, 0.5),
     E("channel", "Matte Channel", ["Alpha", "Luminance", "Red", "Green",
                                    "Blue"], 0),
     B("invert", "Invert Matte", False),
     F("cornerRound", "Corner Rounding (%)", 0, 100, 50, 1),
     F("noiseAmt", "Edge Noise (%)", 0, 100, 0, 1),
     F("noiseScale", "Noise Scale", 1, 60, 9, 1),
     F("seed", "Seed", 0, 100, 8, 1),
     F("dirBiasAmt", "Directional Bias (%)", 0, 100, 0, 1),
     ANG("dirBiasAngle", "Bias Direction", 0),
     F("xAmt", "Horizontal Amount (%)", 0, 300, 100, 1),
     F("yAmt", "Vertical Amount (%)", 0, 300, 100, 1),
     F("edgeSat", "Edge Saturation (%)", 0, 200, 100, 1),
     F("edgeContrast", "Edge Contrast (%)", 50, 200, 100, 1),
     F("edgeBlur", "Edge Blur (px)", 0, 40, 0, 0.5),
     F("coreProtect", "Core Protect (%)", 0, 100, 0, 1),
     F("detailProtect", "Detail Protect (%)", 0, 100, 0, 1),
     E("view", "Output", VIEWS, 0),
     F("mixAmt", "Mix (%)", 0, 100, 100, 1),
     F("growColorGain", "Grown Colour Gain (%)", 0, 200, 100, 1),
     F("erodeColorFade", "Eroded Colour Fade (%)", 0, 100, 0, 1),
     B("premultOut", "Premultiply Output", True),
     F("alphaFloor", "Alpha Floor (%)", 0, 90, 0, 1),
     F("alphaCeil", "Alpha Ceiling (%)", 10, 100, 100, 1),
     F("bandGain", "Changed Band Gain (%)", 0, 200, 100, 1)],
    [("main.frag", r"""
float hx_matte_chan(vec4 premult) {
    vec4 st = fx_straight(premult);
    return channel < 0.5 ? premult.a
         : channel < 1.5 ? fx_luma(st.rgb) * premult.a
         : channel < 2.5 ? st.r * premult.a
         : channel < 3.5 ? st.g * premult.a : st.b * premult.a;
}
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_src(uv);
    vec4 st = fx_straight(orig);
    float a0 = hx_matte_chan(orig);
    float amt = amount * float(iterations);
    amt *= mix(xAmt, yAmt, 0.5) / 100.0;
    vec2 biasOff = fx_dir(dirBiasAngle) * dirBiasAmt / 100.0 * abs(amt);
    vec2 suv = uv + fx_uv(biasOff);
    float soft = soften / 100.0 * (0.4 + cornerRound / 100.0 * 0.6);
    float a;
    if (channel < 0.5) {
        a = hx_resize_alpha(suv, amt, shape, aspectR, rotation, soft);
    } else {
        float best = amt > 0.0 ? 0.0 : 1.0;
        float r = max(abs(amt), 0.5);
        for (int i = 0; i < 24; i++) {
            float ang = float(i) * 0.26179939;
            vec2 off = fx_rot(vec2(cos(ang), sin(ang)) * r, rotation);
            off.x *= aspectR;
            float na = hx_matte_chan(fx_src(suv + fx_uv(off)));
            best = amt > 0.0 ? max(best, na) : min(best, na);
        }
        a = amt > 0.0 ? max(a0, best) : min(a0, best);
        a = mix(a0, a, 1.0 - soft * 0.4);
    }
    if (noiseAmt > 0.1) {
        float n = fx_fbm(uv * noiseScale + seed, 3) - 0.5;
        a = clamp(a + n * noiseAmt / 100.0 * hx_band(uv, max(abs(amt), 2.0)),
                  0.0, 1.0);
    }
    if (edgeBlur > 0.1) a = mix(a, hx_alpha_blur(uv, edgeBlur), 0.65);
    if (featherInner > 0.1)
        a = mix(a, hx_alpha_blur(uv, featherInner),
                smoothstep(0.5, 0.95, a) * 0.7);
    if (featherOuter > 0.1)
        a = mix(a, hx_alpha_blur(uv, featherOuter),
                (1.0 - smoothstep(0.05, 0.5, a)) * 0.7);
    float detail = hx_band(uv, 3.0);
    a = mix(a, a0, detail * detailProtect / 100.0 * 0.6);
    a = mix(a, max(a, a0), smoothstep(0.9, 1.0, a0) * coreProtect / 100.0);
    a = hx_clip(a, clipBlack / 100.0, clipWhite / 100.0);
    if (threshold > 0.1)
        a = smoothstep(threshold / 100.0, threshold / 100.0 + 0.08, a);
    a = pow(clamp(a, 0.0, 1.0), 1.0 / max(alphaGamma, 0.05));
    if (invert > 0.5) a = 1.0 - a;
    a = clamp(a, alphaFloor / 100.0, alphaCeil / 100.0);
    float changed = clamp(abs(a - a0) * bandGain / 100.0, 0.0, 1.0);
    vec3 extRgb = fx_straight(fx_blur_src(uv, max(extendRadius, 1.0), 16)).rgb;
    vec3 rgb = mix(st.rgb, extRgb,
                   changed * colorExtend / 100.0 *
                   (1.0 - preserveColor / 100.0 * st.a));
    rgb *= mix(1.0, growColorGain / 100.0, changed * step(0.0, amt));
    rgb *= 1.0 - erodeColorFade / 100.0 * changed * step(amt, 0.0);
    rgb = mix(rgb, rgb * edgeTint.rgb * 2.0, edgeTintAmt / 100.0 * changed);
    rgb = hx_sat(rgb, mix(1.0, edgeSat / 100.0, changed));
    rgb = (rgb - 0.18) * mix(1.0, edgeContrast / 100.0, changed) + 0.18;
    vec4 outc = premultOut > 0.5 ? vec4(max(rgb, vec3(0.0)) * a, a)
                                 : vec4(max(rgb, vec3(0.0)), a);
    vec4 result = mix(orig, outc, mixAmt / 100.0);
    vec4 viewed = hx_view(result, a, changed, orig, view);
    return hx_finish(viewed, uv, orig);
}
""", None, None)],
    [P("Choke 2px", amount=-2, soften=25, clipBlack=3),
     P("Choke 5px Hard", amount=-5, soften=8, threshold=12),
     P("Grow 3px", amount=3, colorExtend=85, extendRadius=20),
     P("Grow 10px Edge Extend", amount=10, colorExtend=100,
       extendRadius=42, preserveColor=25),
     P("Square Dilate", shape=1, amount=6, rotation=0),
     P("Diamond Erode", shape=2, amount=-6, soften=40),
     P("Anamorphic Grow", amount=8, aspectR=2.2, colorExtend=90),
     P("Directional Grow", amount=7, dirBiasAmt=80, dirBiasAngle=90),
     P("Organic Edge", amount=5, noiseAmt=55, noiseScale=7, soften=55),
     P("Feathered Grow", amount=4, featherOuter=16, featherInner=8),
     P("Luma Matte Grow", channel=1, amount=6, threshold=18),
     P("Iterated Choke", amount=-2, iterations=4, soften=35),
     P("Matte Check", view=1, amount=5)],
    margin=256)

# ============================================================ MATTE EDGE
plugin(
    "matte-edge", "Matte Edge",
    "Treats the matte edge band: inner/outer width and gain, edge colour, "
    "glow, blur, shrink and directional light wrap on the edge.",
    [E("side", "Side", ["Both Sides", "Inside Only", "Outside Only"], 0),
     F("width", "Edge Width (px)", 0.5, 90, 10, 0.5),
     F("gain", "Edge Gain (%)", 0, 300, 100, 1),
     F("softness", "Edge Softness (%)", 0, 100, 50, 1),
     COL("edgeColor", "Edge Colour", "#FFE0B8"),
     F("colorAmt", "Edge Colour Amount (%)", 0, 100, 35, 1),
     F("innerWidth", "Inner Width (%)", 0, 300, 100, 1),
     F("outerWidth", "Outer Width (%)", 0, 300, 100, 1),
     F("innerGain", "Inner Gain (%)", 0, 300, 100, 1),
     F("outerGain", "Outer Gain (%)", 0, 300, 100, 1),
     E("falloff", "Falloff", ["Smooth", "Linear", "Sharp", "Inverse"], 0),
     F("alphaGamma", "Alpha Gamma", 0.2, 4, 1, 0.01),
     F("clipBlack", "Clip Black (%)", 0, 95, 0, 0.5),
     F("clipWhite", "Clip White (%)", 5, 100, 100, 0.5),
     F("blur", "Edge Blur (px)", 0, 50, 4, 0.5),
     F("shrink", "Shrink / Grow (px)", -30, 30, 0, 0.5),
     F("glowAmt", "Edge Glow (%)", 0, 300, 0, 1),
     F("hueShift", "Edge Hue Shift (deg)", -180, 180, 0, 1),
     F("satAmt", "Edge Saturation (%)", 0, 300, 110, 1),
     F("contrastAmt", "Edge Contrast (%)", 50, 200, 100, 1),
     F("brightAmt", "Edge Brightness (%)", -100, 200, 0, 1),
     ANG("lightAngle", "Light Direction", 315),
     F("lightAmt", "Directional Light (%)", 0, 100, 0, 1),
     F("noiseAmt", "Edge Noise (%)", 0, 100, 0, 1),
     F("noiseScale", "Noise Scale", 1, 60, 10, 1),
     F("seed", "Seed", 0, 100, 13, 1),
     F("despillAmt", "Edge Despill (%)", 0, 200, 0, 1),
     E("screen", "Screen Colour", ["Green", "Blue", "Red"], 0),
     F("detailKeep", "Detail Keep (%)", 0, 100, 45, 1),
     F("coreProtect", "Core Protect (%)", 0, 100, 60, 1),
     F("alphaEdge", "Alpha Edge Adjust (%)", -100, 100, 0, 1),
     F("rimAmt", "Rim Light (%)", 0, 200, 0, 1),
     COL("rimColor", "Rim Colour", "#B8D8FF"),
     F("shadowEdge", "Shadow Edge (%)", 0, 100, 0, 1),
     E("view", "Output", VIEWS, 0),
     F("mixAmt", "Mix (%)", 0, 100, 100, 1),
     F("edgeExtend", "Colour Extend (px)", 0, 60, 0, 1),
     F("gammaEdge", "Edge Gamma", 0.3, 3, 1, 0.01),
     F("threshold", "Edge Threshold (%)", 0, 90, 3, 1),
     F("bandContrast", "Band Contrast (%)", 50, 300, 100, 1)],
    [("main.frag", r"""
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_src(uv);
    vec4 st = fx_straight(orig);
    float aBlurW = hx_alpha_blur(uv, width);
    float bandIn = hx_band(uv, width * innerWidth / 100.0);
    float bandOut = hx_band(uv, width * outerWidth / 100.0);
    float inside = smoothstep(0.5, 0.95, aBlurW);
    float outside = 1.0 - smoothstep(0.05, 0.5, aBlurW);
    float band = side < 0.5 ? max(bandIn * innerGain, bandOut * outerGain) / 100.0
               : side < 1.5 ? bandIn * innerGain / 100.0 * inside
               : bandOut * outerGain / 100.0 * outside;
    band = pow(clamp(band, 0.0, 1.0), 1.0 / max(alphaGamma, 0.05));
    band = smoothstep(threshold / 100.0,
                      threshold / 100.0 + softness / 100.0 * 0.7 + 0.01, band);
    if (falloff > 0.5 && falloff < 1.5) band = clamp(band * 1.4 - 0.2, 0.0, 1.0);
    else if (falloff > 1.5 && falloff < 2.5) band = pow(band, 2.2);
    else if (falloff > 2.5) band = sqrt(band);
    band = clamp((band - 0.5) * bandContrast / 100.0 + 0.5, 0.0, 1.0);
    band *= gain / 100.0;
    if (noiseAmt > 0.1) {
        float n = fx_fbm(uv * noiseScale + seed, 3);
        band *= mix(1.0, n * 1.9, noiseAmt / 100.0);
    }
    vec2 grad = vec2(hx_alpha_at(uv, vec2(width * 0.4, 0.0)) -
                     hx_alpha_at(uv, vec2(-width * 0.4, 0.0)),
                     hx_alpha_at(uv, vec2(0.0, width * 0.4)) -
                     hx_alpha_at(uv, vec2(0.0, -width * 0.4)));
    vec2 lightDir = fx_dir(lightAngle);
    float lightW = clamp(dot(normalize(grad + vec2(1e-5)), -lightDir) * 0.5 + 0.5,
                         0.0, 1.0);
    float dirW = mix(1.0, lightW, lightAmt / 100.0);
    float w = clamp(band * dirW, 0.0, 1.0);
    vec3 blurRgb = fx_straight(fx_blur_src(uv, max(blur, 0.5), 16)).rgb;
    vec3 extRgb = edgeExtend > 0.5
        ? fx_straight(fx_blur_src(uv, edgeExtend, 16)).rgb : blurRgb;
    vec3 rgb = mix(st.rgb, blurRgb, w * (1.0 - detailKeep / 100.0));
    rgb = mix(rgb, extRgb, w * outside * step(0.5, edgeExtend) * 0.8);
    float spill;
    vec3 desp = hx_despill(rgb, screen, despillAmt / 100.0, 0.5, 1.0, spill);
    rgb = mix(rgb, desp, w);
    rgb = mix(rgb, edgeColor.rgb, colorAmt / 100.0 * w);
    rgb += rimColor.rgb * rimAmt / 100.0 * w * lightW * 0.6;
    rgb *= 1.0 - shadowEdge / 100.0 * w * (1.0 - lightW) * 0.7;
    rgb *= 1.0 + brightAmt / 100.0 * w;
    rgb = hx_sat(rgb, mix(1.0, satAmt / 100.0, w));
    if (abs(hueShift) > 0.01) {
        vec3 hsv = fx_rgb2hsv(max(rgb, vec3(0.0)));
        hsv.x = fract(hsv.x + hueShift * w / 360.0);
        rgb = fx_hsv2rgb(hsv);
    }
    rgb = (rgb - 0.18) * mix(1.0, contrastAmt / 100.0, w) + 0.18;
    rgb = pow(max(rgb, vec3(0.0)),
              vec3(mix(1.0, 1.0 / max(gammaEdge, 0.05), w)));
    rgb += edgeColor.rgb * glowAmt / 100.0 * w * 0.45;
    float a = st.a;
    if (abs(shrink) > 0.1)
        a = hx_resize_alpha(uv, -shrink, 0.0, 1.0, 0.0, 0.35);
    a = clamp(a + alphaEdge / 100.0 * w * 0.5, 0.0, 1.0);
    a = mix(a, max(a, st.a), smoothstep(0.92, 1.0, st.a) * coreProtect / 100.0);
    a = hx_clip(a, clipBlack / 100.0, clipWhite / 100.0);
    vec4 result = mix(orig, fx_out(vec4(max(rgb, vec3(0.0)), a)),
                      mixAmt / 100.0);
    vec4 viewed = hx_view(result, a, w, orig, view);
    return hx_finish(viewed, uv, orig);
}
""", None, None)],
    [P("Warm Edge Blend", colorAmt=45, edgeColor="#FFD9A8", width=12),
     P("Cool Rim Light", rimAmt=110, rimColor="#9AC8FF", lightAmt=75,
       lightAngle=315),
     P("Golden Rim", rimAmt=130, rimColor="#FFB35C", lightAmt=80,
       lightAngle=60, glowAmt=40),
     P("Edge Despill Green", despillAmt=130, screen=0, width=14,
       colorAmt=15),
     P("Edge Despill Blue", despillAmt=130, screen=1, width=14),
     P("Soft Integration", blur=10, width=20, softness=80, detailKeep=30),
     P("Dark Edge Shadow", shadowEdge=70, lightAmt=85, lightAngle=135,
       brightAmt=-15),
     P("Neon Edge", glowAmt=170, edgeColor="#00E5FF", colorAmt=65,
       width=8, satAmt=160),
     P("Inner Edge Only", side=1, innerWidth=160, innerGain=130),
     P("Outer Edge Only", side=2, outerWidth=180, outerGain=130,
       edgeExtend=24),
     P("Organic Edge", noiseAmt=60, noiseScale=8, width=16, blur=6),
     P("Crisp Edge Clean", shrink=2, blur=2, width=7, contrastAmt=125),
     P("Edge Band Check", view=2, width=16)],
    margin=256)

# ============================================================ MATTE OPS
plugin(
    "matte-ops", "Matte Ops",
    "Combines the layer matte with a second matte layer (add, subtract, "
    "multiply, screen, min, max, difference, over, xor) with per-matte "
    "clip, gamma, blur, shrink and transform. Without a second layer it "
    "uses the source alpha/luma.",
    [LIMG("matteLayer", "Matte Layer (B)"),
     E("channelB", "Matte B Channel", ["Alpha", "Luminance", "Red", "Green",
                                       "Blue"], 0),
     E("fallbackB", "No Layer B: Use", ["Alpha", "Luminance", "Inverted Alpha",
                                        "Gradient"], 0),
     E("op", "Operation", ["Add", "Subtract B", "Multiply", "Screen",
                           "Minimum", "Maximum", "Difference", "B Over A",
                           "A Over B", "XOR", "Average"], 0),
     B("invertA", "Invert Matte A", False),
     B("invertB", "Invert Matte B", False),
     F("opacityA", "Matte A Opacity (%)", 0, 200, 100, 1),
     F("opacityB", "Matte B Opacity (%)", 0, 200, 100, 1),
     F("gammaA", "Matte A Gamma", 0.2, 4, 1, 0.01),
     F("gammaB", "Matte B Gamma", 0.2, 4, 1, 0.01),
     F("clipBlackA", "A Clip Black (%)", 0, 95, 0, 0.5),
     F("clipWhiteA", "A Clip White (%)", 5, 100, 100, 0.5),
     F("clipBlackB", "B Clip Black (%)", 0, 95, 0, 0.5),
     F("clipWhiteB", "B Clip White (%)", 5, 100, 100, 0.5),
     F("blurB", "Matte B Blur (px)", 0, 60, 0, 0.5),
     F("shrinkB", "Matte B Shrink (px)", -40, 40, 0, 0.5),
     F("blurA", "Matte A Blur (px)", 0, 60, 0, 0.5),
     F("shrinkA", "Matte A Shrink (px)", -40, 40, 0, 0.5),
     PT("offsetB", "Matte B Offset", 0.5, 0.5),
     F("scaleB", "Matte B Scale (%)", 10, 400, 100, 1),
     ANG("rotationB", "Matte B Rotation", 0),
     F("feather", "Result Feather (px)", 0, 60, 0, 0.5),
     F("threshold", "Result Threshold (%)", 0, 95, 0, 1),
     F("resultGamma", "Result Gamma", 0.2, 4, 1, 0.01),
     F("resultGain", "Result Gain (%)", 0, 300, 100, 1),
     E("colorMode", "Colour Mode", ["Keep Foreground", "Matte As Colour",
                                    "Tint Matte", "Checker Preview"], 0),
     COL("tintColor", "Tint Colour", "#FFFFFF"),
     F("tintAmt", "Tint Amount (%)", 0, 100, 0, 1),
     F("edgeBlur", "Edge Blur (px)", 0, 50, 0, 0.5),
     F("edgeGain", "Edge Gain (%)", 0, 200, 100, 1),
     F("noiseClean", "Noise Clean (%)", 0, 100, 0, 1),
     F("holeFill", "Hole Fill (%)", 0, 100, 0, 1),
     E("view", "Output", ["Result", "Result Matte", "Matte A", "Matte B"], 0),
     F("mixAmt", "Mix (%)", 0, 100, 100, 1),
     F("softness", "Operation Softness (%)", 0, 100, 25, 1),
     F("bias", "Operation Bias (%)", -100, 100, 0, 1),
     B("premultOut", "Premultiply Output", True),
     F("alphaFloor", "Alpha Floor (%)", 0, 90, 0, 1),
     F("alphaCeil", "Alpha Ceiling (%)", 10, 100, 100, 1),
     F("checkerSize", "Checker Size (px)", 4, 128, 32, 1)],
    [("main.frag", r"""
float hx_chan_of(vec4 premult, float chan) {
    vec4 st = fx_straight(premult);
    return chan < 0.5 ? premult.a
         : chan < 1.5 ? fx_luma(st.rgb)
         : chan < 2.5 ? st.r : chan < 3.5 ? st.g : st.b;
}
vec2 hx_uv_b(vec2 uv) {
    vec2 p = (uv - 0.5) / max(scaleB / 100.0, 0.05);
    p = fx_rot(p, -rotationB);
    return p + offsetB;
}
float hx_matte_b(vec2 uv) {
    vec2 buv = hx_uv_b(uv);
    if (matteLayer_connected)
        return hx_chan_of(textureLod(matteLayer, buv, 0.0), channelB);
    vec4 s = fx_src(buv);
    if (fallbackB < 0.5) return s.a;
    if (fallbackB < 1.5) return fx_luma(fx_straight(s).rgb);
    if (fallbackB < 2.5) return 1.0 - s.a;
    return clamp(buv.y, 0.0, 1.0);
}
float hx_blur_b(vec2 uv, float radiusPx) {
    if (radiusPx < 0.5) return hx_matte_b(uv);
    float sum = 0.0; float w = 0.0;
    for (int i = 0; i < 16; i++) {
        float t = (float(i) + 0.5) / 16.0;
        float ang = float(i) * 0.78539816 * 2.0 + t * 2.4;
        float ww = exp(-2.0 * t);
        sum += hx_matte_b(uv + fx_uv(vec2(cos(ang), sin(ang)) *
                                     radiusPx * sqrt(t))) * ww;
        w += ww;
    }
    return sum / max(w, 1e-5);
}
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_src(uv);
    vec4 st = fx_straight(orig);
    float a = orig.a;
    if (blurA > 0.5) a = mix(a, hx_alpha_blur(uv, blurA), 0.8);
    if (abs(shrinkA) > 0.1)
        a = hx_resize_alpha(uv, -shrinkA, 0.0, 1.0, 0.0, 0.35);
    a = hx_clip(a, clipBlackA / 100.0, clipWhiteA / 100.0);
    a = pow(clamp(a, 0.0, 1.0), 1.0 / max(gammaA, 0.05)) * opacityA / 100.0;
    if (invertA > 0.5) a = 1.0 - a;
    float b = hx_blur_b(uv, blurB);
    if (abs(shrinkB) > 0.1) {
        float mn = b; float mx = b;
        for (int i = 0; i < 12; i++) {
            float ang = float(i) * 0.52359878;
            float nb = hx_matte_b(uv + fx_uv(vec2(cos(ang), sin(ang)) *
                                             abs(shrinkB)));
            mn = min(mn, nb); mx = max(mx, nb);
        }
        b = shrinkB > 0.0 ? mn : mx;
    }
    b = hx_clip(b, clipBlackB / 100.0, clipWhiteB / 100.0);
    b = pow(clamp(b, 0.0, 1.0), 1.0 / max(gammaB, 0.05)) * opacityB / 100.0;
    if (invertB > 0.5) b = 1.0 - b;
    float soft = softness / 100.0;
    float r;
    if (op < 0.5) r = a + b;
    else if (op < 1.5) r = a - b;
    else if (op < 2.5) r = a * b;
    else if (op < 3.5) r = a + b - a * b;
    else if (op < 4.5) r = mix(min(a, b), a * b, soft);
    else if (op < 5.5) r = mix(max(a, b), a + b - a * b, soft);
    else if (op < 6.5) r = abs(a - b);
    else if (op < 7.5) r = b + a * (1.0 - b);
    else if (op < 8.5) r = a + b * (1.0 - a);
    else if (op < 9.5) r = a + b - 2.0 * a * b;
    else r = (a + b) * 0.5;
    r += bias / 100.0 * 0.25;
    if (feather > 0.5) {
        float fb = hx_alpha_blur(uv, feather);
        r = mix(r, fb, 0.45);
    }
    if (edgeBlur > 0.5) r = mix(r, hx_alpha_blur(uv, edgeBlur), 0.6);
    if (noiseClean > 0.1) {
        float avg = hx_alpha_blur(uv, 3.0);
        r = mix(r, clamp(avg * 1.7 - 0.35, 0.0, 1.0), noiseClean / 100.0 * 0.6);
    }
    if (holeFill > 0.1) r = mix(r, max(r, hx_alpha_blur(uv, 6.0)),
                                holeFill / 100.0);
    if (threshold > 0.1)
        r = smoothstep(threshold / 100.0, threshold / 100.0 + 0.08, r);
    r = pow(clamp(r, 0.0, 1.0), 1.0 / max(resultGamma, 0.05)) *
        resultGain / 100.0;
    float band = r * (1.0 - r) * 4.0;
    r = clamp(r + (band - 0.5) * (edgeGain / 100.0 - 1.0) * 0.3, 0.0, 1.0);
    r = clamp(r, alphaFloor / 100.0, alphaCeil / 100.0);
    vec3 rgb = st.rgb;
    if (colorMode > 0.5 && colorMode < 1.5) rgb = vec3(r);
    else if (colorMode > 2.5) {
        vec2 cell = floor(fx_px(uv) / max(checkerSize, 1.0));
        float chk = mod(cell.x + cell.y, 2.0);
        rgb = mix(vec3(0.25 + chk * 0.5), st.rgb, r);
    }
    rgb = mix(rgb, rgb * tintColor.rgb * 2.0, tintAmt / 100.0);
    vec4 outc = premultOut > 0.5 ? vec4(max(rgb, vec3(0.0)) * r, r)
                                 : vec4(max(rgb, vec3(0.0)), r);
    vec4 result = mix(orig, outc, mixAmt / 100.0);
    vec4 viewed = view < 0.5 ? result
                : view < 1.5 ? vec4(vec3(r), 1.0)
                : view < 2.5 ? vec4(vec3(a), 1.0)
                : vec4(vec3(b), 1.0);
    return hx_finish(viewed, uv, orig);
}
""", None, None)],
    [P("Add Garbage Matte", op=0, opacityB=100, feather=4),
     P("Subtract Holdout", op=1, blurB=6, shrinkB=2),
     P("Intersect Mattes", op=2, gammaB=1.2),
     P("Screen Combine", op=3, softness=60),
     P("Minimum Core", op=4, shrinkB=3, clipBlackB=8),
     P("Maximum Union", op=5, feather=6),
     P("Difference Edge", op=6, edgeGain=150),
     P("B Over A", op=7, opacityA=85),
     P("XOR Cutout", op=9, threshold=20),
     P("Soft Average Blend", op=10, opacityB=70, blurB=10),
     P("Checker Preview", colorMode=3, checkerSize=24, op=2),
     P("Transformed B", scaleB=140, rotationB=12, offsetB=[0.55, 0.45],
       op=1),
     P("Result Matte Check", view=1, op=0, clipBlackA=5)],
    margin=256)

# ============================================================ LIGHT WRAP
LW_PARAMS = [
    LIMG("bgLayer", "Background Layer"),
    F("width", "Wrap Width (px)", 0.5, 120, 16, 0.5),
    F("intensity", "Intensity (%)", 0, 300, 85, 1),
    F("spread", "Spread (px)", 0, 200, 42, 1),
    F("saturation", "Wrap Saturation (%)", 0, 300, 105, 1),
    E("mode", "Mode", ["Screen Wrap", "Add Wrap", "Soft Light Wrap",
                       "Colour Only"], 0),
    B("compBg", "Composite Over Background", False),
    B("wrapOnly", "Wrap Only Output", False),
    F("edgeSoft", "Edge Softness (%)", 0, 100, 55, 1),
    F("innerAmt", "Inner Wrap (%)", 0, 200, 100, 1),
    F("outerAmt", "Outer Wrap (%)", 0, 200, 35, 1),
    F("blurRadius", "Background Blur (px)", 0, 160, 36, 1),
    F("threshold", "Background Threshold (%)", 0, 95, 8, 1),
    F("gamma", "Wrap Gamma", 0.3, 3, 1, 0.01),
    COL("tint", "Wrap Tint", "#FFFFFF"),
    F("tintAmt", "Tint Amount (%)", 0, 100, 0, 1),
    F("hueShift", "Wrap Hue Shift (deg)", -180, 180, 0, 1),
    F("contrast", "Wrap Contrast (%)", 50, 200, 100, 1),
    F("brightness", "Wrap Brightness (%)", -100, 200, 0, 1),
    E("falloff", "Falloff", ["Smooth", "Linear", "Sharp", "Inverse"], 0),
    ANG("lightAngle", "Light Direction", 315),
    F("lightAmt", "Directional Light (%)", 0, 100, 0, 1),
    F("alphaErode", "Alpha Erode Before Wrap (px)", -20, 20, 0, 0.5),
    F("matteGamma", "Matte Gamma", 0.2, 4, 1, 0.01),
    F("clipBlack", "Matte Clip Black (%)", 0, 95, 0, 0.5),
    F("clipWhite", "Matte Clip White (%)", 5, 100, 100, 0.5),
    F("wrapR", "Red Wrap (%)", 0, 200, 100, 1),
    F("wrapG", "Green Wrap (%)", 0, 200, 100, 1),
    F("wrapB", "Blue Wrap (%)", 0, 200, 100, 1),
    PT("bgOffset", "Background Offset", 0.5, 0.5),
    F("bgScale", "Background Scale (%)", 10, 400, 100, 1),
    F("despillAmt", "Despill Before Wrap (%)", 0, 200, 35, 1),
    E("screen", "Screen Colour", ["Green", "Blue", "Red"], 0),
    F("detailKeep", "Foreground Detail Keep (%)", 0, 100, 55, 1),
    F("noiseAmt", "Wrap Noise Breakup (%)", 0, 100, 0, 1),
    F("seed", "Seed", 0, 100, 15, 1),
    E("view", "Output", ["Result", "Wrap Only", "Edge Band", "Background"], 0),
    F("mixAmt", "Mix (%)", 0, 100, 100, 1),
    F("bgGain", "Background Gain (%)", 0, 300, 100, 1),
    F("fgGain", "Foreground Gain (%)", 0, 300, 100, 1),
]
LW_PASS1 = r"""
vec4 aurea_main(vec2 uv) {
    vec2 buv = (uv - 0.5) / max(bgScale / 100.0, 0.05) + bgOffset;
    vec4 bg;
    if (bgLayer_connected) bg = textureLod(bgLayer, buv, 0.0);
    else bg = fx_src(buv);
    vec4 blurred = fx_blur_tex(aurea_source, uv, max(spread, 1.0), 20);
    if (bgLayer_connected) {
        vec4 sum = vec4(0.0); float w = 0.0;
        for (int i = 0; i < 20; i++) {
            float t = (float(i) + 0.5) / 20.0;
            float ang = float(i) * 2.39996323;
            vec2 off = vec2(cos(ang), sin(ang)) * max(spread, 1.0) * sqrt(t);
            vec2 suv = (uv + fx_uv(off) - 0.5) / max(bgScale / 100.0, 0.05) + bgOffset;
            float ww = exp(-2.2 * t);
            sum += textureLod(bgLayer, suv, 0.0) * ww;
            w += ww;
        }
        blurred = sum / max(w, 1e-5);
    }
    vec4 wide = fx_blur_tex(aurea_source, uv, max(blurRadius, 1.0), 12);
    vec4 outBg = mix(blurred, wide, 0.35);
    if (!bgLayer_connected) {
        vec4 stBg = fx_straight(outBg);
        float outside = 1.0 - fx_src(uv).a;
        outBg = vec4(stBg.rgb * max(outside, 0.25), 1.0);
    }
    return vec4(outBg.rgb * bgGain / 100.0, 1.0);
}
"""
LW_PASS2 = r"""
vec4 aurea_main(vec2 uv) {
    vec4 orig = fx_src(uv);
    vec4 st = fx_straight(orig);
    vec3 bg = fx_straight(textureLod(fxa, uv, 0.0)).rgb;
    float a = st.a;
    if (abs(alphaErode) > 0.1)
        a = hx_resize_alpha(uv, -alphaErode, 0.0, 1.0, 0.0, 0.35);
    a = hx_clip(a, clipBlack / 100.0, clipWhite / 100.0);
    a = pow(clamp(a, 0.0, 1.0), 1.0 / max(matteGamma, 0.05));
    float band = hx_band(uv, width);
    band = smoothstep(0.02, 0.02 + edgeSoft / 100.0 * 0.8, band);
    if (falloff > 0.5 && falloff < 1.5) band = clamp(band * 1.4 - 0.2, 0.0, 1.0);
    else if (falloff > 1.5 && falloff < 2.5) band = pow(band, 2.2);
    else if (falloff > 2.5) band = sqrt(band);
    float aBlur = hx_alpha_blur(uv, width);
    float inside = smoothstep(0.5, 0.95, aBlur);
    float outside = 1.0 - smoothstep(0.05, 0.5, aBlur);
    float sideW = (inside * innerAmt + outside * outerAmt) / 100.0;
    vec2 grad = vec2(hx_alpha_at(uv, vec2(width * 0.4, 0.0)) -
                     hx_alpha_at(uv, vec2(-width * 0.4, 0.0)),
                     hx_alpha_at(uv, vec2(0.0, width * 0.4)) -
                     hx_alpha_at(uv, vec2(0.0, -width * 0.4)));
    float lightW = clamp(dot(normalize(grad + vec2(1e-5)),
                             -fx_dir(lightAngle)) * 0.5 + 0.5, 0.0, 1.0);
    float dirW = mix(1.0, lightW, lightAmt / 100.0);
    float bgLum = fx_luma(bg);
    float threshW = smoothstep(threshold / 100.0,
                               threshold / 100.0 + 0.25, bgLum);
    float w = clamp(band * sideW * dirW * threshW, 0.0, 1.0);
    if (noiseAmt > 0.1) {
        float n = fx_fbm(uv * 9.0 + seed, 3);
        w *= mix(1.0, n * 1.9, noiseAmt / 100.0);
    }
    vec3 wrap = pow(max(bg, vec3(0.0)), vec3(1.0 / max(gamma, 0.05)));
    wrap = hx_sat(wrap, saturation / 100.0);
    if (abs(hueShift) > 0.01) {
        vec3 hsv = fx_rgb2hsv(max(wrap, vec3(0.0)));
        hsv.x = fract(hsv.x + hueShift / 360.0);
        wrap = fx_hsv2rgb(hsv);
    }
    wrap = mix(wrap, wrap * tint.rgb * 2.0, tintAmt / 100.0);
    wrap = (wrap - 0.18) * contrast / 100.0 + 0.18;
    wrap *= 1.0 + brightness / 100.0;
    wrap *= vec3(wrapR, wrapG, wrapB) / 100.0;
    float spill;
    vec3 fg = hx_despill(st.rgb, screen, despillAmt / 100.0, 0.5, 1.0, spill);
    fg *= fgGain / 100.0;
    float detail = clamp(abs(fx_luma(fg) -
                             fx_luma(fx_straight(fx_blur_src(uv, 3.0, 8)).rgb)) * 5.0,
                         0.0, 1.0);
    float wEff = w * intensity / 100.0 *
                 (1.0 - detail * detailKeep / 100.0 * 0.7);
    vec3 rgb;
    if (mode < 0.5) rgb = fg + wrap * wEff - fg * wrap * wEff;
    else if (mode < 1.5) rgb = fg + wrap * wEff;
    else if (mode < 2.5) rgb = mix(fg, fx_blend(fg, clamp(wrap, 0.0, 1.0), 5.0),
                                    clamp(wEff, 0.0, 1.0));
    else rgb = mix(fg, wrap, clamp(wEff, 0.0, 1.0) * 0.85);
    vec4 fgOut = fx_out(vec4(max(rgb, vec3(0.0)), a));
    vec4 result = fgOut;
    if (compBg > 0.5) {
        vec4 bgPremult = vec4(bg, 1.0);
        result = fgOut + bgPremult * (1.0 - fgOut.a);
    }
    if (wrapOnly > 0.5) result = vec4(wrap * w, 1.0);
    vec4 mixed = mix(orig, result, mixAmt / 100.0);
    vec4 viewed = view < 0.5 ? mixed
                : view < 1.5 ? vec4(wrap * w, 1.0)
                : view < 2.5 ? vec4(w, w * 0.4, 0.0, 1.0) + mixed * (1.0 - w * 0.7)
                : vec4(bg, 1.0);
    return hx_finish(viewed, uv, orig);
}
"""
plugin("light-wrap", "Light Wrap",
       "Wraps blurred background light around the foreground edge to seat "
       "the composite, with inner/outer amounts, directional light and "
       "despill. Without a background layer it wraps the source's own "
       "blurred colours.",
       LW_PARAMS,
       [("pass1.frag", LW_PASS1, 0.25, None),
        ("pass2.frag", LW_PASS2, None, {"fxa": "fxa"})],
       [P("Standard Seat", width=18, intensity=95, spread=48),
        P("Bright Exterior", intensity=140, width=22, spread=70,
          saturation=120),
        P("Dark Interior", intensity=55, width=12, brightness=-18,
          threshold=20),
        P("Golden Backlight", tint="#FFB35C", tintAmt=50, lightAmt=75,
          lightAngle=45, intensity=130),
        P("Cool Window Light", tint="#9AC8FF", tintAmt=45, lightAmt=70,
          lightAngle=300),
        P("Soft Diffusion Wrap", width=34, edgeSoft=90, spread=90,
          intensity=75, mode=2),
        P("Hard Edge Wrap", width=7, edgeSoft=15, falloff=2, intensity=110),
        P("Composite Over BG", compBg=True, intensity=95, width=18),
        P("Hair Wrap", width=24, detailKeep=85, innerAmt=130,
          despillAmt=65),
        P("Neon Environment", saturation=175, intensity=150, spread=55,
          mode=1),
        P("Subtle Integration", intensity=42, width=11, outerAmt=18),
        P("Wrap Only Plate", wrapOnly=True, view=1, intensity=120),
        P("Edge Band Check", view=2, width=20)],
       margin=384)

# ============================================================ WRITER
import re
EXPECTED = ["color-correct", "curves", "defocus", "despill", "edge-blur",
            "erode-dilate", "glow", "grain", "hue-correct", "keyer",
            "levels", "light-wrap", "matte-blur", "matte-edge", "matte-ops",
            "power-matte", "sharpen", "z-defocus"]

def write_plugin(p):
    folder = OUT / p["slug"]
    if folder.exists():
        shutil.rmtree(folder)
    folder.mkdir(parents=True)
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
        (folder / fname).write_text(SHARED + "\n" + COMMON + "\n" +
                                    glsl.strip() + "\n")
        all_glsl += glsl + "\n"
        entry = {"shader": fname}
        if i + 1 < len(p["passes"]):
            entry["target"] = list(p["passes"][i + 1][3].keys())[0]
        if scale:
            entry["scale"] = scale
        if inputs:
            entry["inputs"] = inputs
        passes.append(entry)
    for x in params[:-12]:  # core params must be used by the plugin itself
        assert re.search(r"\b" + re.escape(x["id"]) + r"\b", all_glsl), \
            (p["slug"], "unused core", x["id"])
    for x in params[-12:]:  # finishing params used by hx_finish
        assert re.search(r"\b" + re.escape(x["id"]) + r"\b", COMMON), x["id"]
    assert "hx_finish(" in all_glsl, p["slug"]
    manifest = {
        "aureaPlugin": 3.1,
        "id": f"community.silhouette.{p['slug']}",
        "version": "2.0.0",
        "author": "aurea-plugins (independent implementation)",
        "name": {"en": p["name"], "pt-BR": p["name"]},
        "description": desc(p["name"], p["summary"]),
        "category": "Boris FX Silhouette",
        "kind": "shader",
        "params": params,
        "presets": build_presets(params, p["presets"]),
        "passes": passes,
        "margin": p["margin"],
    }
    assert len(manifest["category"]) <= 32 and len(p["name"]) <= 64
    (folder / "plugin.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
    print(p["slug"], "|", p["name"], "|", len(params), "params |",
          len(manifest["presets"]), "presets |", len(passes), "passes")

if __name__ == "__main__":
    assert sorted(p["slug"] for p in PLUGINS) == sorted(EXPECTED), \
        [p["slug"] for p in PLUGINS]
    for p in PLUGINS:
        write_plugin(p)
    print("total", len(PLUGINS), "plugins")
