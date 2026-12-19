#!/usr/bin/env python3
"""V3 PASS group 1: BorisFX Continuum (14 plugins).

For each plugin: complete documented original BCC control set FIRST
(exact labels/order where Boris FX docs publish them; defaults kept at the
current promo values where the original default would make the effect
invisible on apply, e.g. Percent Done=50), then existing v2 extensions,
then v3 functional extension sections (matte keying / PixelChooser-like,
per-channel lift-gamma-gain, HSL hue ranges, detail/sharpen + extra glow,
effect transform, animation, output/dither) behind visible_if toggles with
neutral defaults so the promo look is unchanged.

Final pass: aurea_main -> v3_core_main, new aurea_main applies
v3_orig (added original controls) + v3_ext. Wipes/transitions also get
targeted core edits so Pattern/Influence/Texture/Borders/Animation act on
the actual wipe field. Neutral generic finishing params (fin*, autoAnimate,
animSpeed/Phase, quality) are removed from cx_all; the v3 sections replace
them (defaults were neutral, promo unchanged).

Idempotent: plugins already at 3.0.0 with the v3 marker are verified and
left untouched (mapping still rewritten). Writes docs/aep/continuum_g1.json.
Research: Boris FX Continuum documentation pages per effect (see
docs/research/claude_cx.md + v3 notes in the commit/report). AE matchNames
verified only where a public list shows them (aenhancers BCC7 list);
param matchNames are not public, so aeMatchName = AE label (unverified).
Mocha/PixelChooser/Beat Reactor/FX Editor host systems are not reproduced
as such; matte keying section is the functional PixelChooser analogue.
"""
import copy, json, os, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "claude-src"

def F(i, label, d, lo, hi): return {"id": i, "type": "float", "label": label, "default": d, "min": lo, "max": hi}
def I(i, label, d, lo, hi): return {"id": i, "type": "int", "label": label, "default": d, "min": lo, "max": hi}
def B(i, label, d=False): return {"id": i, "type": "bool", "label": label, "default": d}
def E(i, label, opts, d=0): return {"id": i, "type": "enum", "label": label, "options": opts, "default": d}
def C(i, label, d): return {"id": i, "type": "color", "label": label, "default": d}
def P(i, label, d): return {"id": i, "type": "point", "label": label, "default": d}
def A(i, label, d=0): return {"id": i, "type": "angle", "label": label, "default": d, "min": -360, "max": 360}
def L(i, label): return {"id": i, "type": "layerImage", "label": label}

# ---------------------------------------------------------------- v3 ext pool
def _vis(params, toggle):
    for p in params: p["visible_if"] = {"param": toggle, "equals": True}
    return params

EXT_SECTIONS = [
 ("x3ShowMatte", "Show: Matte Keying", _vis([
   E("x3MatteMode", "Matte: Key Channel", ["Off", "Luma", "Red", "Green", "Blue", "Alpha", "Saturation", "Hue"], 0),
   B("x3MatteInvert", "Matte: Invert Key"), F("x3MatteThresh", "Matte: Threshold (%)", 50, 0, 100),
   F("x3MatteSoft", "Matte: Softness (%)", 20, 0, 100), F("x3MatteChoke", "Matte: Choke (px)", 0, -40, 40),
   F("x3MatteBlur", "Matte: Blur (px)", 0, 0, 60), F("x3MatteGain", "Matte: Gain (%)", 100, 0, 300),
   P("x3ShapeCenter", "Matte: Shape Center", [0.5, 0.5]), F("x3ShapeWidth", "Matte: Shape Width (%)", 200, 1, 300),
   F("x3ShapeHeight", "Matte: Shape Height (%)", 200, 1, 300), F("x3ShapeFeather", "Matte: Shape Feather (%)", 20, 0, 100),
 ], "x3ShowMatte")),
 ("x3ShowGrade", "Show: Color Grade", _vis([
   F("x3LiftR", "Grade: Lift Red", 0, -0.5, 0.5), F("x3LiftG", "Grade: Lift Green", 0, -0.5, 0.5),
   F("x3LiftB", "Grade: Lift Blue", 0, -0.5, 0.5),
   F("x3GammaR", "Grade: Gamma Red", 1, 0.2, 3), F("x3GammaG", "Grade: Gamma Green", 1, 0.2, 3),
   F("x3GammaB", "Grade: Gamma Blue", 1, 0.2, 3),
   F("x3GainR", "Grade: Gain Red", 1, 0, 2.5), F("x3GainG", "Grade: Gain Green", 1, 0, 2.5),
   F("x3GainB", "Grade: Gain Blue", 1, 0, 2.5),
   F("x3Shadows", "Grade: Shadows (%)", 0, -100, 100), F("x3Highlights", "Grade: Highlights (%)", 0, -100, 100),
   F("x3Vibrance", "Grade: Vibrance (%)", 0, -100, 100), F("x3Temp", "Grade: Temperature", 0, -100, 100),
   F("x3Tint", "Grade: Tint", 0, -100, 100), F("x3MonoAmt", "Grade: Monochrome (%)", 0, 0, 100),
 ], "x3ShowGrade")),
 ("x3ShowHsl", "Show: HSL Hue Ranges", _vis(
   [x for n in ["Red", "Yellow", "Green", "Cyan", "Blue", "Magenta"] for x in
    (F(f"x3Hsl{n}Hue", f"HSL {n}: Hue (deg)", 0, -180, 180),
     F(f"x3Hsl{n}Sat", f"HSL {n}: Saturation (%)", 0, -100, 100))], "x3ShowHsl")),
 ("x3ShowDetail", "Show: Detail / Glow", _vis([
   F("x3Sharpen", "Detail: Sharpen (%)", 0, 0, 300), F("x3SharpenRadius", "Detail: Sharpen Radius (px)", 2, 0.5, 24),
   F("x3SharpenThresh", "Detail: Sharpen Threshold", 0, 0, 0.5),
   F("x3SoftBlur", "Detail: Soft Blur (%)", 0, 0, 100), F("x3SoftRadius", "Detail: Soft Radius (px)", 8, 1, 80),
   F("x3CaAmt", "Detail: Chromatic Aberration (px)", 0, 0, 40), A("x3CaAngle", "Detail: CA Angle (deg)"),
   F("x3GlowAmt", "Detail: Glow Amount (%)", 0, 0, 250), F("x3GlowRadius", "Detail: Glow Radius (px)", 28, 1, 200),
   F("x3GlowThresh", "Detail: Glow Threshold", 0.55, 0, 2), C("x3GlowColor", "Detail: Glow Color", "#FFFFFF"),
 ], "x3ShowDetail")),
 ("x3ShowXform", "Show: Effect Transform", _vis([
   P("x3XfOffset", "Transform: Offset", [0.5, 0.5]), F("x3XfScaleX", "Transform: Scale X (%)", 100, -300, 300),
   F("x3XfScaleY", "Transform: Scale Y (%)", 100, -300, 300), A("x3XfRotate", "Transform: Rotation (deg)"),
   P("x3XfAnchor", "Transform: Anchor", [0.5, 0.5]), F("x3XfSkewX", "Transform: Skew X (%)", 0, -100, 100),
   F("x3XfSkewY", "Transform: Skew Y (%)", 0, -100, 100), F("x3XfOpacity", "Transform: Opacity (%)", 100, 0, 100),
 ], "x3ShowXform")),
 ("x3ShowAnim", "Show: Animation", _vis([
   F("x3PulseAmt", "Anim: Pulse Amount (%)", 0, 0, 100), F("x3PulseSpeed", "Anim: Pulse Speed (Hz)", 1, 0, 12),
   F("x3PulsePhase", "Anim: Pulse Phase (deg)", 0, -360, 360), F("x3HueCycle", "Anim: Hue Cycle (deg/s)", 0, -360, 360),
   F("x3StrobeAmt", "Anim: Strobe Amount (%)", 0, 0, 100), F("x3StrobeSpeed", "Anim: Strobe Speed (Hz)", 6, 0, 30),
   F("x3DriftX", "Anim: Drift X (px/s)", 0, -400, 400), F("x3DriftY", "Anim: Drift Y (px/s)", 0, -400, 400),
 ], "x3ShowAnim")),
 ("x3ShowOutput", "Show: Output", _vis([
   F("x3Dither", "Output: Dither (%)", 0, 0, 100), F("x3QuantLevels", "Output: Quantize Levels", 32, 2, 256),
   F("x3QuantMix", "Output: Quantize Mix (%)", 0, 0, 100), F("x3AlphaGain", "Output: Alpha Gain (%)", 100, 0, 300),
   F("x3AlphaGamma", "Output: Alpha Gamma", 1, 0.2, 3), F("x3BlackPt", "Output: Black Point", 0, -0.5, 0.5),
   F("x3WhitePt", "Output: White Point", 1, 0.5, 2),
   E("x3ViewMode", "Output: View", ["Normal", "Matte", "Alpha", "Luma", "Checker Alpha"], 0),
 ], "x3ShowOutput")),
]
EXT_POOL = []
for _tid, _tlabel, _params in EXT_SECTIONS:
    EXT_POOL.append(B(_tid, _tlabel))
    EXT_POOL += _params
EXT_BY_ID = {p["id"]: p for p in EXT_POOL}
# priority order when a plugin's budget cannot hold the whole pool
EXT_PRIORITY = """x3ShowMatte x3ShowGrade x3ShowDetail x3ShowXform x3ShowAnim x3ShowOutput x3ShowHsl
x3MatteMode x3MatteThresh x3MatteSoft x3MatteInvert x3LiftR x3LiftG x3LiftB x3GammaR x3GammaG x3GammaB
x3GainR x3GainG x3GainB x3Sharpen x3SharpenRadius x3GlowAmt x3GlowRadius x3GlowColor x3XfOffset
x3XfScaleX x3XfScaleY x3XfRotate x3PulseAmt x3PulseSpeed x3Dither x3QuantMix x3AlphaGain x3ViewMode
x3HslRedHue x3HslYellowHue x3HslGreenHue x3HslCyanHue x3HslBlueHue x3HslMagentaHue
x3MatteChoke x3MatteBlur x3MatteGain x3ShapeCenter x3ShapeWidth x3ShapeFeather x3Shadows x3Highlights
x3Vibrance x3Temp x3Tint x3MonoAmt x3SharpenThresh x3SoftBlur x3SoftRadius x3CaAmt x3CaAngle
x3GlowThresh x3XfAnchor x3XfSkewX x3XfSkewY x3XfOpacity x3PulsePhase x3HueCycle x3StrobeAmt
x3StrobeSpeed x3DriftX x3DriftY x3QuantLevels x3AlphaGamma x3BlackPt x3WhitePt x3ShapeHeight
x3HslRedSat x3HslYellowSat x3HslGreenSat x3HslCyanSat x3HslBlueSat x3HslMagentaSat""".split()
assert set(EXT_PRIORITY) == set(EXT_BY_ID), (set(EXT_BY_ID) ^ set(EXT_PRIORITY))

def ext_params(count):
    keep = set(EXT_PRIORITY[:count])
    return [copy.deepcopy(p) for p in EXT_POOL if p["id"] in keep]

def ext_defines(included_ids):
    """Neutral #defines for pool params a plugin's budget omitted, so the
    shared ext GLSL compiles unchanged."""
    out = []
    for p in EXT_POOL:
        if p["id"] in included_ids: continue
        if p["type"] == "color": v = "vec4(1.0)"
        elif p["type"] == "point": v = "vec2(0.5)"
        elif p["type"] == "bool": v = "0.0"
        else: v = repr(float(p.get("default", 0)))
        out.append(f"#define {p['id']} ({v})")
    return "\n".join(out)

EXT_GLSL = r"""
// ---- v3 extension sections (neutral defaults; toggles gate the work) ----
vec3 v3_sat(vec3 q_c, float q_a) { float q_l = fx_luma(q_c); return max(mix(vec3(q_l), q_c, q_a), vec3(0.0)); }
vec3 v3_hue(vec3 q_c, float q_deg) {
    vec3 q_h = fx_rgb2hsv(max(q_c, vec3(0.0)));
    q_h.x = fract(q_h.x + q_deg / 360.0);
    return fx_hsv2rgb(q_h);
}
float v3_chan(vec4 q_c, float q_mode) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 1) return fx_luma(q_c.rgb);
    if (q_m == 2) return q_c.r; if (q_m == 3) return q_c.g; if (q_m == 4) return q_c.b;
    if (q_m == 5) return q_c.a;
    if (q_m == 6) return max(q_c.r, max(q_c.g, q_c.b)) - min(q_c.r, min(q_c.g, q_c.b));
    if (q_m == 7) return fx_rgb2hsv(max(q_c.rgb, vec3(0.0))).x;
    return 1.0;
}
vec2 v3_ext_uv(vec2 q_uv) {
    vec2 q_p = q_uv;
    if (x3ShowAnim > 0.5) q_p -= fx_uv(vec2(x3DriftX, x3DriftY) * aurea.time.x);
    if (x3ShowXform > 0.5) {
        vec2 q_d = q_p - x3XfAnchor;
        float q_ca = cos(-x3XfRotate); float q_sa = sin(-x3XfRotate);
        q_d = vec2(q_ca * q_d.x - q_sa * q_d.y, q_sa * q_d.x + q_ca * q_d.y);
        q_d.x -= q_d.y * x3XfSkewX * 0.01; q_d.y -= q_d.x * x3XfSkewY * 0.01;
        q_d /= max(vec2(x3XfScaleX, x3XfScaleY) * 0.01, vec2(0.01)) * sign(vec2(x3XfScaleX, x3XfScaleY) + vec2(0.0001));
        q_p = x3XfAnchor + q_d - (x3XfOffset - vec2(0.5));
    }
    return q_p;
}
vec3 v3_hslband(vec3 q_c, float q_center, float q_hue, float q_sat) {
    if (abs(q_hue) < 0.01 && abs(q_sat) < 0.01) return q_c;
    vec3 q_h = fx_rgb2hsv(max(q_c, vec3(0.0)));
    float q_d = abs(fract(q_h.x - q_center + 0.5) - 0.5);
    float q_w = smoothstep(0.1667, 0.0, q_d) * clamp(q_h.y * 2.0, 0.0, 1.0);
    q_h.x = fract(q_h.x + q_hue / 360.0 * q_w);
    q_h.y = clamp(q_h.y * (1.0 + q_sat * 0.01 * q_w), 0.0, 1.0);
    return fx_hsv2rgb(q_h);
}
float v3_matte(vec2 q_uv, vec4 q_src) {
    float q_m = 1.0;
    if (x3MatteMode > 0.5) {
        float q_v = v3_chan(q_src, x3MatteMode);
        if (abs(x3MatteChoke) > 0.01 || x3MatteBlur > 0.01) {
            vec4 q_b = fx_straight(fx_blur_src(q_uv, max(abs(x3MatteChoke), x3MatteBlur), 16));
            q_v = mix(q_v, v3_chan(q_b, x3MatteMode), 0.75);
            q_v += x3MatteChoke * 0.004;
        }
        float q_s = max(x3MatteSoft * 0.01, 0.001);
        q_m = smoothstep(x3MatteThresh * 0.01 - q_s, x3MatteThresh * 0.01 + q_s, q_v);
        if (x3MatteInvert > 0.5) q_m = 1.0 - q_m;
        q_m = clamp(q_m * x3MatteGain * 0.01, 0.0, 1.0);
    }
    vec2 q_d = (q_uv - x3ShapeCenter) * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
    vec2 q_r = vec2(x3ShapeWidth, x3ShapeHeight) * 0.005;
    float q_e = length(q_d / max(q_r, vec2(0.001)));
    float q_sh = 1.0 - smoothstep(1.0 - x3ShapeFeather * 0.01, 1.0, q_e);
    return clamp(q_m * q_sh, 0.0, 1.0);
}
vec4 v3_ext_apply(vec4 q_res, vec2 q_uv) {
    vec4 q_src = fx_straight(fx_src(q_uv));
    vec3 q_c = max(q_res.rgb, vec3(0.0));
    float q_a = clamp(q_res.a, 0.0, 1.0);
    if (x3ShowGrade > 0.5) {
        float q_l = fx_luma(q_c);
        q_c = pow(max(q_c, vec3(0.0)), vec3(1.0) / max(vec3(x3GammaR, x3GammaG, x3GammaB), vec3(0.05)));
        q_c = q_c * vec3(x3GainR, x3GainG, x3GainB)
            + vec3(x3LiftR, x3LiftG, x3LiftB) * (1.0 - clamp(q_l, 0.0, 1.0));
        float q_sh = pow(1.0 - clamp(q_l, 0.0, 1.0), 2.0);
        float q_hi = pow(clamp(q_l, 0.0, 1.0), 2.0);
        q_c *= 1.0 + x3Shadows * 0.005 * q_sh + x3Highlights * 0.005 * q_hi;
        float q_sat0 = max(q_c.r, max(q_c.g, q_c.b)) - min(q_c.r, min(q_c.g, q_c.b));
        q_c = v3_sat(q_c, 1.0 + x3Vibrance * 0.01 * (1.0 - clamp(q_sat0, 0.0, 1.0)));
        q_c *= vec3(1.0 + x3Temp * 0.0016 + x3Tint * 0.0008, 1.0 - x3Tint * 0.0012,
                    1.0 - x3Temp * 0.0016 + x3Tint * 0.0008);
        q_c = mix(q_c, vec3(fx_luma(q_c)), x3MonoAmt * 0.01);
        q_c = max(q_c, vec3(0.0));
    }
    if (x3ShowHsl > 0.5) {
        q_c = v3_hslband(q_c, 0.0, x3HslRedHue, x3HslRedSat);
        q_c = v3_hslband(q_c, 0.1667, x3HslYellowHue, x3HslYellowSat);
        q_c = v3_hslband(q_c, 0.3333, x3HslGreenHue, x3HslGreenSat);
        q_c = v3_hslband(q_c, 0.5, x3HslCyanHue, x3HslCyanSat);
        q_c = v3_hslband(q_c, 0.6667, x3HslBlueHue, x3HslBlueSat);
        q_c = v3_hslband(q_c, 0.8333, x3HslMagentaHue, x3HslMagentaSat);
    }
    if (x3ShowDetail > 0.5) {
        if (x3Sharpen > 0.01 || x3SoftBlur > 0.01) {
            float q_rad = x3SoftBlur > 0.01 ? x3SoftRadius : x3SharpenRadius;
            vec3 q_b = fx_straight(fx_blur_src(q_uv, q_rad, 20)).rgb;
            vec3 q_diff = q_src.rgb - q_b;
            q_diff *= smoothstep(0.0, max(x3SharpenThresh, 0.001), length(q_diff));
            q_c += q_diff * x3Sharpen * 0.01;
            q_c = mix(q_c, q_b, x3SoftBlur * 0.01);
        }
        if (x3CaAmt > 0.01) {
            vec2 q_off = fx_dir(x3CaAngle) * fx_uv(vec2(x3CaAmt));
            q_c.r = mix(q_c.r, fx_straight(fx_src(q_uv + q_off)).r, 0.65);
            q_c.b = mix(q_c.b, fx_straight(fx_src(q_uv - q_off)).b, 0.65);
        }
        if (x3GlowAmt > 0.01) {
            vec4 q_g = fx_straight(fx_blur_src(q_uv, x3GlowRadius, 24));
            vec3 q_br = q_g.rgb * smoothstep(x3GlowThresh, x3GlowThresh + 0.5, fx_luma(q_g.rgb));
            q_c += q_br * x3GlowColor.rgb * x3GlowAmt * 0.01;
            q_a = max(q_a, clamp(q_g.a * x3GlowAmt * 0.003, 0.0, 1.0));
        }
        q_c = max(q_c, vec3(0.0));
    }
    if (x3ShowAnim > 0.5) {
        q_c *= 1.0 + x3PulseAmt * 0.01 * sin(aurea.time.x * x3PulseSpeed * 6.2831853 + radians(x3PulsePhase));
        if (abs(x3HueCycle) > 0.01) q_c = v3_hue(q_c, x3HueCycle * aurea.time.x);
        if (x3StrobeAmt > 0.01) {
            float q_st = step(0.5, fract(aurea.time.x * x3StrobeSpeed));
            q_c *= 1.0 - x3StrobeAmt * 0.01 * q_st;
        }
        q_c = max(q_c, vec3(0.0));
    }
    if (x3ShowMatte > 0.5) {
        float q_m = v3_matte(q_uv, q_src);
        q_c = mix(q_src.rgb, q_c, q_m);
        q_a = mix(q_src.a, q_a, q_m);
    }
    if (x3ShowXform > 0.5) {
        q_c = mix(q_src.rgb, q_c, clamp(x3XfOpacity * 0.01, 0.0, 1.0));
        q_a = mix(q_src.a, q_a, clamp(x3XfOpacity * 0.01, 0.0, 1.0));
    }
    if (x3ShowOutput > 0.5) {
        q_c = clamp((q_c - x3BlackPt) / max(x3WhitePt - x3BlackPt, 0.001), 0.0, 4.0);
        if (x3QuantMix > 0.01) {
            vec3 q_q = floor(clamp(q_c, 0.0, 1.0) * x3QuantLevels) / max(x3QuantLevels - 1.0, 1.0);
            q_c = mix(q_c, q_q, x3QuantMix * 0.01);
        }
        if (x3Dither > 0.01) {
            float q_d = (fx_hash(floor(fx_px(q_uv))) - 0.5) / 255.0;
            q_c += vec3(q_d * x3Dither * 0.04);
        }
        q_a = clamp(pow(q_a, 1.0 / max(x3AlphaGamma, 0.05)) * x3AlphaGain * 0.01, 0.0, 1.0);
        int q_vm = int(floor(x3ViewMode + 0.5));
        if (q_vm == 1) { float q_m = v3_matte(q_uv, q_src); q_c = vec3(q_m); q_a = 1.0; }
        else if (q_vm == 2) { q_c = vec3(q_a); q_a = 1.0; }
        else if (q_vm == 3) { q_c = vec3(fx_luma(q_c)); q_a = 1.0; }
        else if (q_vm == 4) {
            vec2 q_cell = floor(fx_px(q_uv) / 12.0);
            float q_chk = mod(q_cell.x + q_cell.y, 2.0) * 0.35 + 0.45;
            q_c = mix(vec3(q_chk), q_c, q_a); q_a = 1.0;
        }
    }
    return vec4(max(q_c, vec3(0.0)), clamp(q_a, 0.0, 1.0));
}
"""

# ------------------------------------------------------------- original specs
def O(pid, ae_label, unit="%", scale=1, param=None, label=None, options=None,
      default=None, lo=None, hi=None):
    return {"id": pid, "aeLabel": ae_label, "unit": unit, "scale": scale,
            "param": param, "label": label, "options": options,
            "default": default, "min": lo, "max": hi}

APPLY_MODES = ["Normal", "Add", "Multiply", "Screen", "Overlay", "Soft Light",
               "Hard Light", "Darken", "Lighten", "Difference", "Exclusion", "Subtract"]
COMPARE = [O("compareMode", "Compare Mode", "enum", None),
           O("comparePos", "Wipe/Slide", "%", 1, label="Compare: Wipe/Slide (%)")]

WIPE_PATTERN_LINEAR = ["Off", "Smooth Noise", "Medium Noise", "Rough Noise", "Rougher Noise",
    "Roughest Noise", "Sine 1", "Sine 2", "Sine 3", "Quadratic", "Cubic", "Triangle", "Wave",
    "Opposing Smooth Noise", "Opposing Medium Noise", "Opposing Rough Noise", "Opposing Mixed Noise",
    "Opposing Waves", "Sine Variable Noise", "3 Sines", "3 Sines with Noise", "3 Spectra",
    "3 Spectra with Noise"]
WIPE_PATTERN_RADIAL = ["Off", "Noise", "Noise Symm 2", "Noise Symm 3", "Noise Symm 4", "Noise Symm 6",
    "Noise Symm 8", "Noise Symm 12", "Noise Symm 16", "Smooth Fractal Noise", "Rough Fractal Noise",
    "Sine 1", "Sine 2", "Sine 3", "Triangle", "Wave", "Opposing Noise", "Opposing Waves",
    "Sine Variable Noise", "3 Sines", "3 Sines with Noise", "3 Spectra", "3 Spectra with Noise",
    "Variable Wave Bunch", "Narrow Wave Bunch", "Medium Wave Bunch", "Wide Wave Bunch"]
WIPE_OUTPUT = ["Mult. Alpha", "View Matte", "Replace Alpha", "Screen Alpha", "Diff. Alpha",
               "Zoom", "Zoom Independent", "Borders Only", "Borders w Source"]
INF_CHANNELS = ["Alpha", "Luma", "Red", "Green", "Blue", "Luma Inverted", "Alpha Inverted",
                "Luma Difference", "Luma Lightest", "Luma Darkest"]

def wipe_borders():
    out = [O("bordersOn", "Borders On", "bool", None, B("bordersOn", "Borders On", True)),
           O("masterThickness", "Master Thickness", "%", 1, F("masterThickness", "Master Thickness (%)", 100, 0, 400)),
           O("masterOpacity", "Master Opacity", "%", 1, F("masterOpacity", "Master Opacity (%)", 100, 0, 100)),
           O("masterOffset", "Master Offset", "px", 1, F("masterOffset", "Master Offset (px)", 0, -200, 200))]
    cols = ["#FFFFFF", "#22CCFF", "#FF44AA"]
    for n in (1, 2, 3):
        out += [
         O(f"border{n}On", f"Border {n} On", "bool", None, B(f"border{n}On", f"Border {n} On", False)),
         O(f"border{n}Thickness", f"Border {n} Thickness", "px", 1, F(f"border{n}Thickness", f"Border {n} Thickness (px)", 4, 0, 200)),
         O(f"border{n}Opacity", f"Border {n} Opacity", "%", 1, F(f"border{n}Opacity", f"Border {n} Opacity (%)", 100, 0, 100)),
         O(f"border{n}Color", f"Border {n} Color", "color", None, C(f"border{n}Color", f"Border {n} Color", cols[n-1])),
         O(f"border{n}Layer", f"Border {n} Layer", "layer", None, L(f"border{n}Layer", f"Border {n} Layer")),
         O(f"border{n}Softness", f"Border {n} Softness", "%", 1, F(f"border{n}Softness", f"Border {n} Softness (%)", 50, 0, 100)),
         O(f"border{n}Balance", f"Border {n} Balance", "%", 1, F(f"border{n}Balance", f"Border {n} Balance (%)", 0, -100, 100)),
         O(f"border{n}Offset", f"Border {n} Offset", "px", 1, F(f"border{n}Offset", f"Border {n} Offset (px)", [0, 8, -8][n-1], -200, 200))]
    return out

def wipe_tail(kind):
    pat = WIPE_PATTERN_LINEAR if kind == "linear" else WIPE_PATTERN_RADIAL
    out = [O("patternMode", "Pattern", "enum", None, E("patternMode", "Pattern", pat, 0)),
           O("patternAmount", "Pattern Amount", "%", 1, F("patternAmount", "Pattern Amount (%)", 0, 0, 100)),
           O("patternDetail", "Pattern Detail", "", 1, F("patternDetail", "Pattern Detail", 10, 0, 100))]
    if kind == "linear":
        out.append(O("patternOffset", "Pattern Offset", "%", 1, F("patternOffset", "Pattern Offset (%)", 0, -100, 100)))
    else:
        out.append(O("startAngle", "Pattern Rotation", "deg", 1, label="Pattern Rotation (deg)"))
    out += [O("patternVariation", "Pattern Variation", "%", 1, F("patternVariation", "Pattern Variation (%)", 0, 0, 100)),
            O("patternMotion", "Pattern Motion", "x", 1, F("patternMotion", "Pattern Motion (x)", 0, -5, 5)),
            O("influenceMode", "Influence", "enum", None, E("influenceMode", "Influence", ["Off", "On", "View"], 0)),
            O("influenceIntensity", "Influence Intensity", "%", 1, F("influenceIntensity", "Influence Intensity (%)", 50, 0, 200)),
            O("influenceLayer", "Inf. Layer", "layer", None, L("influenceLayer", "Inf. Layer")),
            O("influenceChannel", "Channel", "enum", None, E("influenceChannel", "Influence Channel", INF_CHANNELS, 1)),
            O("infThreshold", "Inf. Threshold", "", 1, F("infThreshold", "Inf. Threshold", 128, 0, 255)),
            O("infSoftness", "Inf. Softness", "", 1, F("infSoftness", "Inf. Softness", 64, 0, 255)),
            O("infBlur", "Blur", "px", 1, F("infBlur", "Influence Blur (px)", 0, 0, 120)),
            O("infChoke", "Choke", "px", 1, F("infChoke", "Influence Choke (px)", 0, -60, 60)),
            O("bidirInfluence", "Bidirectional Influences", "bool", None, B("bidirInfluence", "Bidirectional Influences")),
            O("textureMode", "Texture", "enum", None, E("textureMode", "Texture",
                ["Off", "Fractal Noise", "White Noise", "Fractal and White Noise"], 1)),
            O("textureIntensity", "Texture Intensity", "%", 1, F("textureIntensity", "Texture Intensity (%)", 18, -200, 200)),
            O("fractalIntensity", "Fractal Intensity", "%", 1, F("fractalIntensity", "Fractal Intensity (%)", 100, 0, 200)),
            O("fractalScale", "Fractal Scale", "%", 1, F("fractalScale", "Fractal Scale (%)", 100, 5, 600)),
            O("fractalType", "Fractal Type", "enum", None, E("fractalType", "Fractal Type", ["Smooth", "Bubbly", "Stringy"], 0)),
            O("fractalFlowRate", "Fractal Flow Rate", "x", 1, F("fractalFlowRate", "Fractal Flow Rate (x)", 0, -5, 5)),
            O("fractalFlowDir", "Fractal Flow Direction", "deg", 1, A("fractalFlowDir", "Fractal Flow Direction (deg)")),
            O("fractalMorphStart", "Fractal Morph Start", "%", 1, F("fractalMorphStart", "Fractal Morph Start (%)", 0, 0, 100)),
            O("fractalMorphRate", "Fractal Morph Rate", "x", 1, F("fractalMorphRate", "Fractal Morph Rate (x)", 0, -5, 5)),
            O("downsample", "Downsample", "enum", None, E("downsample", "Downsample", ["1", "2", "4"], 0)),
            O("noiseIntensity", "Noise Intensity", "%", 1, F("noiseIntensity", "Noise Intensity (%)", 50, 0, 200)),
            O("noiseSoftness", "Noise Softness", "%", 1, F("noiseSoftness", "Noise Softness (%)", 50, 0, 100)),
            O("noiseSeed", "Noise Seed", "", 1, F("noiseSeed", "Noise Seed", 7, 0, 999)),
            O("noiseMorphRate", "Noise Morph Rate", "x", 1, F("noiseMorphRate", "Noise Morph Rate (x)", 0, 0, 5)),
            O("bidirTextures", "Bidirectional Textures", "bool", None, B("bidirTextures", "Bidirectional Textures")),
            O("postGamma", "Gamma", "", 1, F("postGamma", "Post: Gamma", 1, 0.1, 4)),
            O("alphaOffset", "Alpha Offset", "", 1, F("alphaOffset", "Post: Alpha Offset", 0, -255, 255)),
            O("postBlur", "Post Blur", "px", 1, F("postBlur", "Post: Blur (px)", 0, 0, 120)),
            O("postChoke", "Choke", "px", 1, F("postChoke", "Post: Choke (px)", 0, -60, 60)),
            O("blendMode", "Blend", "enum", None, label="Composite: Blend"),
            O("blendBrightness", "Blend Brightness", "%", 1, F("blendBrightness", "Blend Brightness (%)", 0, -100, 100)),
            O("blendContrast", "Blend Contrast", "%", 1, F("blendContrast", "Blend Contrast (%)", 0, -100, 100)),
            O("mixOriginal", "Mix w Original", "%", 1, label="Mix w Original (%)"),
            O("easeIn", "Ease In", "%", 1, F("easeIn", "Ease In (%)", 0, 0, 100)),
            O("easeOut", "Ease Out", "%", 1, F("easeOut", "Ease Out (%)", 0, 0, 100)),
            O("viewEaseCurve", "View Ease Curve", "bool", None, B("viewEaseCurve", "View Ease Curve"))]
    return out

WIPE_GLSL = r"""
// ---- v3 original wipe groups: Pattern / Influence / Texture / Borders /
// Post Process / Composite / Animation Tuning (own maths) ----
float w3_ease(float q_p) {
    float q_exp = clamp(1.0 + (easeOut - easeIn) * 0.01, 0.3, 3.0);
    return pow(clamp(q_p, 0.0, 1.0), q_exp);
}
float w3_pattern(float q_coord) {
    int q_m = int(floor(patternMode + 0.5));
    if (q_m == 0 || patternAmount < 0.01) return 0.0;
    float q_x = q_coord * max(patternDetail, 0.1) + patternMotion * aurea.time.x
              + patternVariation * 0.037;
    float q_v;
    if (q_m == 6 || q_m == 7 || q_m == 8 || q_m == 11 || q_m == 12 || q_m == 13 || q_m == 14) {
        q_v = sin(q_x * 6.2831853);
        if (q_m == 12) q_v = abs(fract(q_x) * 2.0 - 1.0) * 2.0 - 1.0;
        if (q_m == 13) q_v = fract(q_x) * 2.0 - 1.0;
        if (q_m == 14) q_v = sin(q_x * 6.2831853) * 0.6 + sin(q_x * 12.5663706 + 1.7) * 0.4;
    } else if (q_m >= 15) {
        q_v = (fx_fbm(vec2(q_x * 2.0, patternVariation * 0.11), 4) * 2.0 - 1.0) * 0.6
            + sin(q_x * 6.2831853 * (1.0 + patternVariation * 0.01)) * 0.4;
    } else {
        q_v = fx_fbm(vec2(q_x * (1.0 + float(q_m) * 0.35), seed * 0.31), 4) * 2.0 - 1.0;
    }
    return q_v * patternAmount * 0.01;
}
float w3_inf_chan(vec4 q_c) {
    int q_m = int(floor(influenceChannel + 0.5));
    vec4 q_s = fx_straight(fx_src(vec2(0.5)));
    if (q_m == 0) return q_c.a;
    if (q_m == 2) return q_c.r; if (q_m == 3) return q_c.g; if (q_m == 4) return q_c.b;
    if (q_m == 5) return 1.0 - fx_luma(q_c.rgb);
    if (q_m == 6) return 1.0 - q_c.a;
    if (q_m == 7) return abs(fx_luma(q_c.rgb) - fx_luma(q_s.rgb));
    if (q_m == 8) return max(fx_luma(q_c.rgb), fx_luma(q_s.rgb));
    if (q_m == 9) return min(fx_luma(q_c.rgb), fx_luma(q_s.rgb));
    return fx_luma(q_c.rgb);
}
float w3_field_offset(vec2 q_uv, float q_coord, float q_scale) {
    float q_off = w3_pattern(q_coord) * q_scale;
    if (influenceMode > 0.5) {
        vec4 q_ic = influenceLayer_connected
            ? fx_straight(textureLod(influenceLayer, q_uv, 0.0)) : fx_straight(fx_src(q_uv));
        if (infBlur > 0.01) q_ic = fx_straight(fx_blur_src(q_uv, infBlur, 16));
        float q_v = w3_inf_chan(q_ic) * 255.0 + infChoke * 2.0;
        float q_m = smoothstep(infThreshold - max(infSoftness, 1.0),
                               infThreshold + max(infSoftness, 1.0), q_v);
        float q_signed = bidirInfluence > 0.5 ? q_m * 2.0 - 1.0 : q_m;
        q_off -= q_signed * influenceIntensity * 0.01 * q_scale;
    }
    if (textureMode > 0.5 && abs(textureIntensity) > 0.01) {
        float q_ds = downsample < 0.5 ? 1.0 : (downsample < 1.5 ? 0.5 : 0.25);
        vec2 q_tp = floor(fx_px(q_uv) * q_ds) / max(q_ds, 0.01);
        vec2 q_flow = fx_dir(fractalFlowDir) * fractalFlowRate * aurea.time.x * 40.0;
        float q_fr = fx_fbm((q_tp + q_flow) / max(fractalScale * 1.6, 4.0)
                            + vec2(seed + fractalMorphStart * 0.13
                                   + fractalMorphRate * aurea.time.x), 4);
        if (fractalType > 1.5) q_fr = abs(q_fr * 2.0 - 1.0);
        else if (fractalType > 0.5) q_fr = smoothstep(0.25, 0.85, q_fr);
        float q_wn = fx_hash(floor(q_tp / max(1.0 + noiseSoftness * 0.08, 1.0))
                             + noiseSeed + floor(noiseMorphRate * aurea.time.x * 8.0) * 13.7);
        float q_tex = textureMode < 1.5 ? (q_fr * 2.0 - 1.0) * fractalIntensity * 0.01
                    : textureMode < 2.5 ? (q_wn * 2.0 - 1.0) * noiseIntensity * 0.01
                    : ((q_fr * 2.0 - 1.0) * fractalIntensity
                       + (q_wn * 2.0 - 1.0) * noiseIntensity) * 0.005;
        if (bidirTextures < 0.5) q_tex = abs(q_tex) * sign(textureIntensity);
        q_off += q_tex * textureIntensity * 0.01 * q_scale;
    }
    return q_off;
}
vec4 w3_border(vec2 q_uv, float q_dist_px, float q_on, float q_thick, float q_opacity,
               vec3 q_color, float q_soft, float q_balance, float q_offset, vec4 q_layer) {
    if (q_on < 0.5 || bordersOn < 0.5) return vec4(0.0);
    float q_t = q_thick * masterThickness * 0.01;
    float q_d = q_dist_px - (q_offset + masterOffset);
    float q_soft_px = max(q_t * q_soft * 0.01
        * (q_d > 0.0 ? 1.0 + q_balance * 0.01 : 1.0 - q_balance * 0.01), 0.5);
    float q_band = smoothstep(q_t * 0.5 + q_soft_px, max(q_t * 0.5 - q_soft_px, 0.0), abs(q_d));
    vec3 q_col = q_layer.a > 0.001 ? q_layer.rgb : q_color;
    return vec4(q_col, q_band * q_opacity * 0.01 * masterOpacity * 0.01);
}
vec4 w3_finish(vec2 q_uv, vec3 q_col, float q_alpha, float q_mix_t,
               float q_field, float q_thresh, float q_px_scale) {
    float q_dist = (q_field - q_thresh) * q_px_scale;
    vec4 q_b1 = w3_border(q_uv, q_dist, border1On, border1Thickness, border1Opacity,
        border1Color.rgb, border1Softness, border1Balance, border1Offset,
        border1Layer_connected ? fx_straight(textureLod(border1Layer, q_uv, 0.0)) : vec4(0.0));
    vec4 q_b2 = w3_border(q_uv, q_dist, border2On, border2Thickness, border2Opacity,
        border2Color.rgb, border2Softness, border2Balance, border2Offset,
        border2Layer_connected ? fx_straight(textureLod(border2Layer, q_uv, 0.0)) : vec4(0.0));
    vec4 q_b3 = w3_border(q_uv, q_dist, border3On, border3Thickness, border3Opacity,
        border3Color.rgb, border3Softness, border3Balance, border3Offset,
        border3Layer_connected ? fx_straight(textureLod(border3Layer, q_uv, 0.0)) : vec4(0.0));
    vec4 q_bord = q_b1;
    q_bord = vec4(mix(q_bord.rgb, q_b2.rgb, q_b2.a), max(q_bord.a, q_b2.a));
    q_bord = vec4(mix(q_bord.rgb, q_b3.rgb, q_b3.a), max(q_bord.a, q_b3.a));
    float q_blend_w = q_mix_t * (1.0 - q_mix_t) * 4.0;
    q_col *= 1.0 + blendBrightness * 0.01 * q_blend_w;
    q_col = (q_col - 0.18) * (1.0 + blendContrast * 0.01 * q_blend_w) + 0.18;
    if (postBlur > 0.01) {
        vec3 q_bl = fx_straight(fx_blur_src(q_uv, postBlur, 16)).rgb;
        q_col = mix(q_col, q_bl, clamp(postBlur * 0.01, 0.0, 0.8)
                    * smoothstep(60.0, 0.0, abs(q_dist)));
    }
    if (abs(postChoke) > 0.01) {
        float q_ch = clamp(postChoke * 0.01, -0.9, 0.9);
        q_alpha = clamp(q_alpha + q_ch * q_mix_t * (1.0 - q_mix_t) * 2.0, 0.0, 1.0);
        q_col = mix(q_col, fx_straight(fx_src(q_uv)).rgb, max(q_ch, 0.0) * 0.5 * (1.0 - q_mix_t));
    }
    q_alpha = clamp(pow(clamp(q_alpha, 0.0, 1.0), 1.0 / max(postGamma, 0.05))
                    + alphaOffset / 255.0, 0.0, 1.0);
    q_col = mix(q_col, q_bord.rgb, clamp(q_bord.a, 0.0, 1.0));
    q_alpha = max(q_alpha, q_bord.a * q_alpha);
    int q_out = int(floor(outputMode + 0.5));
    vec4 q_src = fx_straight(fx_src(q_uv));
    if (influenceMode > 1.5) {
        vec4 q_ic = influenceLayer_connected
            ? fx_straight(textureLod(influenceLayer, q_uv, 0.0)) : q_src;
        return vec4(vec3(w3_inf_chan(q_ic)), 1.0);
    }
    if (q_out == 1) return vec4(vec3(q_mix_t), 1.0);
    if (q_out == 2) q_alpha = q_mix_t;
    else if (q_out == 3) q_alpha = max(q_alpha, q_mix_t);
    else if (q_out == 4) q_alpha = clamp(q_src.a - q_mix_t, 0.0, 1.0);
    else if (q_out == 5 || q_out == 6) {
        vec2 q_z = vec2(0.5) + (q_uv - vec2(0.5)) * mix(1.0, 0.3, q_mix_t);
        if (q_out == 6) q_z.y = 0.5 + (q_uv.y - 0.5) * mix(1.0, 0.55, q_mix_t);
        q_col = fx_straight(fx_src(q_z)).rgb;
    } else if (q_out == 7) return vec4(q_bord.rgb, q_bord.a);
    else if (q_out == 8) return vec4(mix(q_src.rgb, q_bord.rgb, q_bord.a), q_src.a);
    if (viewEaseCurve > 0.5) {
        float q_curve = w3_ease(q_uv.x);
        float q_line = smoothstep(0.012, 0.0, abs(q_uv.y - (1.0 - q_curve)));
        q_col = mix(q_col, vec3(0.2, 1.0, 0.4), q_line * 0.85);
    }
    return vec4(max(q_col, vec3(0.0)), q_alpha);
}
"""

SPECS = {}

# ---------------------------------------------------------- BCC Blur Dissolve
SPECS["blur-dissolve"] = dict(
  dir="cx_all/blur-dissolve", ae="BCC Blur Dissolve", verified=False, ext=79,
  remove_extra=[],
  original=[
    O("animationMode", "Animation", "enum", None, E("animationMode", "Animation", ["Auto", "Manual"], 1)),
    O("revealLayer", "Layer to Reveal", "layer", None),
    O("percentDone", "Percent Done", "%", 1, label="Percent Done (%)"),
    O("blurQuality", "Blur Quality", "enum", None, E("blurQuality", "Blur Quality",
        ["Box", "Pyramid", "Pyramid Smoother", "Gaussian"], 3)),
    O("blurAmount", "Blur", "px", 1, label="Blur (px)"),
    O("blurX", "Blur X", "%", 1, F("blurX", "Blur X (%)", 100, 0, 400)),
    O("blurY", "Blur Y", "%", 1, F("blurY", "Blur Y (%)", 100, 0, 400)),
    O("edgeMode", "Edge Mode", "enum", None, options=["Transparent", "Repeat", "Reflect"], default=1),
    O("ccHue", "Hue", "deg", 1, F("ccHue", "Color Correct: Hue (deg)", 0, -360, 360)),
    O("ccSaturation", "Saturation", "%", 1, F("ccSaturation", "Color Correct: Saturation (%)", 0, -100, 100)),
    O("ccBrightness", "Brightness", "%", 1, F("ccBrightness", "Color Correct: Brightness (%)", 0, -100, 100)),
    O("ccContrast", "Contrast", "%", 1, F("ccContrast", "Color Correct: Contrast (%)", 0, -100, 100)),
    O("ccGamma", "Gamma", "", 1, F("ccGamma", "Color Correct: Gamma", 1, 0.1, 4)),
    O("ccTemperature", "Temperature", "", 1, F("ccTemperature", "Color Correct: Temperature", 0, -100, 100)),
    O("ccCyanMagenta", "Cyan/Magenta", "", 1, F("ccCyanMagenta", "Color Correct: Cyan/Magenta", 0, -100, 100)),
    O("ccRed", "Red", "", 1, F("ccRed", "Color Correct: Red", 0, -100, 100)),
    O("ccGreen", "Green", "", 1, F("ccGreen", "Color Correct: Green", 0, -100, 100)),
    O("ccBlue", "Blue", "", 1, F("ccBlue", "Color Correct: Blue", 0, -100, 100)),
    O("easeIn", "Ease In", "%", 1, F("easeIn", "Ease In (%)", 0, 0, 100)),
    O("easeMid", "Ease Mid", "%", 1, F("easeMid", "Ease Mid (%)", 0, 0, 100)),
    O("easeOut", "Ease Out", "%", 1, F("easeOut", "Ease Out (%)", 0, 0, 100)),
    O("dissolveDuration", "Dissolve Duration", "%", 1, F("dissolveDuration", "Dissolve Duration (%)", 100, 5, 400)),
    O("oscEnable", "OSC Enable", "bool", None, B("oscEnable", "OSC Enable")),
    O("gpuRendering", "GPU Rendering", "enum", None, E("gpuRendering", "GPU Rendering",
        ["Default", "16 Bit Float", "32 Bit Float", "Disabled"], 0)),
  ],
  core_edits=[
    ("    float p = percentDone / 100.0;\n    if (animateAuto > 0.5)",
     "    float p = percentDone / 100.0;\n    if (animationMode < 0.5 || animateAuto > 0.5)"),
    ("        vec2 suv = uv + fx_uv(off);",
     "        off *= vec2(blurX, blurY) * 0.01;\n"
     "        if (blurQuality < 0.5) w = 1.0;\n"
     "        else if (blurQuality < 1.5) w = mix(w, 1.0, 0.5);\n"
     "        else if (blurQuality < 2.5) w = mix(w, 1.0, 0.25);\n"
     "        vec2 suv = uv + fx_uv(off);"),
    ("    float mid = midpoint / 100.0;",
     "    p = pow(clamp(p, 0.0, 1.0), clamp(1.0 + (easeOut - easeIn) * 0.01, 0.3, 3.0));\n"
     "    p = mix(p, p * p * (3.0 - 2.0 * p), easeMid * 0.01);\n"
     "    float mid = midpoint / 100.0;"),
  ],
  orig_glsl=r"""
vec4 v3_orig(vec4 q_res, vec2 q_uv, vec2 q_quv) {
    vec3 q_c = q_res.rgb;
    float q_p = animationMode < 0.5 ? clamp(aurea.time.x / max(autoDuration, 0.05), 0.0, 1.0)
                                    : percentDone * 0.01;
    if (abs(dissolveDuration - 100.0) > 0.01) {
        float q_dp = clamp(0.5 + (q_p - 0.5) * dissolveDuration * 0.01, 0.0, 1.0);
        vec4 q_src = fx_straight(fx_src(q_uv));
        vec4 q_rev = revealLayer_connected
            ? fx_straight(textureLod(revealLayer, q_uv, 0.0)) : q_src;
        vec3 q_mixc = mix(q_src.rgb, q_rev.rgb, q_dp);
        q_c = mix(q_c, q_mixc, clamp(abs(dissolveDuration - 100.0) * 0.004, 0.0, 0.65));
    }
    q_c = v3_hue(q_c, ccHue);
    q_c = v3_sat(q_c, 1.0 + ccSaturation * 0.01);
    q_c *= 1.0 + ccBrightness * 0.01;
    q_c = (q_c - 0.18) * (1.0 + ccContrast * 0.01) + 0.18;
    q_c = pow(max(q_c, vec3(0.0)), vec3(1.0 / max(ccGamma, 0.05)));
    q_c *= vec3(1.0 + ccTemperature * 0.0016, 1.0, 1.0 - ccTemperature * 0.0016);
    q_c += vec3(-ccCyanMagenta, ccCyanMagenta * 0.4, -ccCyanMagenta * 0.2) * 0.0012;
    q_c += vec3(ccRed, ccGreen, ccBlue) * 0.0012;
    if (gpuRendering > 2.5) q_c = floor(clamp(q_c, 0.0, 1.0) * 255.0) / 255.0;
    else if (gpuRendering > 0.5 && gpuRendering < 1.5)
        q_c = floor(clamp(q_c, 0.0, 1.0) * 4095.0) / 4095.0;
    if (oscEnable > 0.5) {
        float q_curve = pow(q_uv.x, clamp(1.0 + (easeOut - easeIn) * 0.01, 0.3, 3.0));
        float q_line = smoothstep(0.012, 0.0, abs(q_uv.y - (1.0 - q_curve)));
        q_c = mix(q_c, vec3(0.2, 1.0, 0.4), q_line * 0.85);
        float q_dot = smoothstep(0.02, 0.0, length(q_uv - vec2(q_p, 1.0 - pow(q_p, 1.0))));
        q_c = mix(q_c, vec3(1.0, 0.3, 0.2), q_dot * 0.9);
    }
    return vec4(max(q_c, vec3(0.0)), q_res.a);
}
""")

# ------------------------------------------------------------- BCC Damaged TV
SPECS["damaged-tv"] = dict(
  dir="cx_all/damaged-tv", ae="BCC4Damaged TV", verified=True, ext=79,
  remove_extra=[],
  original=[
    O("controlType", "Control Type", "enum", None, E("controlType", "Control Type", ["Auto", "Manual"], 1)),
    O("seed", "Seed", "", 1, label="Seed"),
    O("signalStrength", "Signal Strength", "%", 1, F("signalStrength", "Signal Strength (%)", 100, 0, 100)),
    O("breakingFreq", "Breaking Frequency", "", 1, F("breakingFreq", "Breaking Frequency", 0, 0, 100)),
    O("maxSignalThresh", "Max Signal Threshold", "%", 1, F("maxSignalThresh", "Max Signal Threshold (%)", 100, 0, 100)),
    O("minSignalThresh", "Min Signal Threshold", "%", 1, F("minSignalThresh", "Min Signal Threshold (%)", 0, 0, 100)),
    O("distortedAmount", "Distorted Amount", "%", 1, F("distortedAmount", "Distorted Amount (%)", 0, 0, 200)),
    O("edgeShapes", "Edge Shapes", "enum", None, E("edgeShapes", "Edge Shapes", ["Noise", "Triangle", "Sawtooth"], 0)),
    O("edgeJaggedness", "Edge Jaggedness", "%", 1, F("edgeJaggedness", "Edge Jaggedness (%)", 50, 0, 100)),
    O("degradedAmount", "Degraded Amount", "%", 1, F("degradedAmount", "Degraded Amount (%)", 0, 0, 100)),
    O("degradedTo", "Degraded To", "enum", None, E("degradedTo", "Degraded To", ["B/W", "Tint"], 0)),
    O("degradedColor", "Color", "color", None, C("degradedColor", "Degraded Color", "#88AAFF")),
    O("redOffset", "Red Offset", "px", None, P("redOffset", "Red Offset", [0.5, 0.5])),
    O("greenOffset", "Green Offset", "px", None, P("greenOffset", "Green Offset", [0.5, 0.5])),
    O("blueOffset", "Blue Offset", "px", None, P("blueOffset", "Blue Offset", [0.5, 0.5])),
    O("ghostAmt", "Ghost Strength", "%", 1, label="Ghost Strength (%)"),
    O("ghostCount", "Ghost Count", "", 1, I("ghostCount", "Ghost Count", 1, 0, 12)),
    O("ghostOffset", "Ghost Distance", "px", 1, label="Ghost Distance (px)"),
    O("noiseAmount", "Amount", "%", 1, F("noiseAmount", "Noise: Amount (%)", 0, 0, 100)),
    O("noiseSize", "Size", "px", 1, F("noiseSize", "Noise: Size (px)", 2, 0.5, 12)),
    O("linesStrength", "Strength", "%", 1, F("linesStrength", "Lines: Strength (%)", 0, 0, 100)),
    O("linesDirection", "Direction", "deg", 1, A("linesDirection", "Lines: Direction (deg)", 45)),
    O("linesSpacing", "Spacing", "px", 1, F("linesSpacing", "Lines: Spacing (px)", 8, 1, 80)),
    O("scanThickness", "Thickness", "px", 1, F("scanThickness", "Scanline: Thickness (px)", 2, 0, 20)),
    O("scanSpacing", "Spacing", "px", 1, F("scanSpacing", "Scanline: Spacing (px)", 4, 1, 40)),
    O("scanSmoothness", "Smoothness", "%", 1, F("scanSmoothness", "Scanline: Smoothness (%)", 50, 0, 100)),
    O("scanAlpha", "Alpha", "%", 1, F("scanAlpha", "Scanline: Alpha (%)", 0, 0, 100)),
    O("vRollSpeed", "V-Rolling Speed", "", 1, F("vRollSpeed", "V-Rolling Speed", 0, -100, 100)),
    O("vRollOffset", "V-Rolling Offset", "%", 1, F("vRollOffset", "V-Rolling Offset (%)", 0, -100, 100)),
    O("hRollSpeed", "H-Rolling Speed", "", 1, F("hRollSpeed", "H-Rolling Speed", 0, -100, 100)),
    O("hRollOffset", "H-Rolling Offset", "%", 1, F("hRollOffset", "H-Rolling Offset (%)", 0, -100, 100)),
    O("interferenceAmt", "Interference", "%", 1, label="Interference (%)"),
    O("mixOriginal", "Mix with Original", "%", 1, label="Mix with Original (%)"),
  ],
  orig_glsl=r"""
vec4 v3_orig(vec4 q_res, vec2 q_uv, vec2 q_quv) {
    vec2 q_uv2 = q_quv;
    float q_roll_x = hRollOffset * 0.01 + hRollSpeed * 0.002 * aurea.time.x;
    float q_roll_y = vRollOffset * 0.01 + vRollSpeed * 0.002 * aurea.time.x;
    float q_sig = 1.0;
    if (controlType < 0.5) {
        float q_wave = 0.5 + 0.5 * sin(aurea.time.x * (0.4 + breakingFreq * 0.05) + seed);
        q_sig = mix(minSignalThresh, maxSignalThresh, q_wave) * 0.01;
        q_sig *= signalStrength * 0.01;
    } else {
        q_sig = clamp(signalStrength * 0.01, 0.0, 1.0);
        if (breakingFreq > 0.01)
            q_roll_y += sin(aurea.time.x * breakingFreq * 0.2 + seed) * breakingFreq * 0.0004;
    }
    float q_bad = 1.0 - clamp(q_sig, 0.0, 1.0);
    if (abs(q_roll_x) > 0.0001 || abs(q_roll_y) > 0.0001 || q_bad > 0.01) {
        vec2 q_r = q_uv2 + vec2(q_roll_x, q_roll_y + q_bad * 0.03 * sin(aurea.time.x * 7.0));
        q_res = fx_straight(v3_core_main(fract(q_r)));
    }
    vec3 q_c = q_res.rgb;
    if (distortedAmount > 0.01) {
        float q_row = fx_px(q_uv).y / max(2.0, 26.0 - edgeJaggedness * 0.2);
        float q_sh;
        if (edgeShapes < 0.5) q_sh = fx_hash(vec2(floor(q_row), floor(aurea.time.x * 12.0) + seed)) * 2.0 - 1.0;
        else if (edgeShapes < 1.5) q_sh = abs(fract(q_row) * 2.0 - 1.0) * 2.0 - 1.0;
        else q_sh = fract(q_row) * 2.0 - 1.0;
        vec2 q_duv = q_uv2 + fx_uv(vec2(q_sh * distortedAmount * 0.6, 0.0));
        q_c = fx_straight(v3_core_main(q_duv)).rgb;
    }
    vec2 q_ro = (redOffset - vec2(0.5)) * 0.08;
    vec2 q_go = (greenOffset - vec2(0.5)) * 0.08;
    vec2 q_bo = (blueOffset - vec2(0.5)) * 0.08;
    if (length(q_ro) + length(q_go) + length(q_bo) > 0.0001) {
        q_c.r = fx_straight(v3_core_main(q_uv2 + q_ro)).r;
        q_c.g = fx_straight(v3_core_main(q_uv2 + q_go)).g;
        q_c.b = fx_straight(v3_core_main(q_uv2 + q_bo)).b;
    }
    if (ghostCount > 1.5 && ghostAmt > 0.01) {
        vec3 q_g = vec3(0.0); float q_w = 0.0;
        for (int q_i = 1; q_i < 12; ++q_i) {
            if (float(q_i) >= ghostCount) break;
            float q_f = float(q_i) / max(ghostCount, 1.0);
            q_g += fx_straight(v3_core_main(q_uv2 + fx_uv(vec2(ghostOffset * q_f, 0.0)))).rgb
                 * (1.0 - q_f);
            q_w += 1.0 - q_f;
        }
        if (q_w > 0.001) q_c = mix(q_c, q_g / q_w, clamp(ghostAmt * 0.005, 0.0, 0.6));
    }
    float q_deg = clamp(degradedAmount * 0.01 + q_bad * 0.55, 0.0, 1.0);
    if (q_deg > 0.001) {
        vec3 q_target = degradedTo < 0.5 ? vec3(fx_luma(q_c))
                                         : vec3(fx_luma(q_c)) * degradedColor.rgb * 1.6;
        q_c = mix(q_c, q_target, q_deg);
    }
    if (noiseAmount > 0.01 || q_bad > 0.01) {
        vec2 q_np = floor(fx_px(q_uv) / max(noiseSize, 0.5));
        float q_n = fx_hash(q_np + floor(aurea.time.y) * 7.13 + seed * 3.1) - 0.5;
        q_c += q_n * (noiseAmount * 0.004 + q_bad * 0.35);
    }
    if (linesStrength > 0.01) {
        vec2 q_dir = fx_dir(linesDirection);
        float q_lp = dot(fx_px(q_uv), vec2(-q_dir.y, q_dir.x));
        float q_line = smoothstep(0.35, 0.0, abs(fract(q_lp / max(linesSpacing, 1.0)) - 0.5));
        q_c *= 1.0 - q_line * linesStrength * 0.006;
        q_c += q_line * linesStrength * 0.0012;
    }
    if (scanAlpha > 0.01) {
        float q_sp = fract(fx_px(q_uv).y / max(scanSpacing, 1.0));
        float q_th = clamp(scanThickness / max(scanSpacing, 1.0), 0.0, 1.0);
        float q_sm = max(scanSmoothness * 0.005, 0.01);
        float q_scan = smoothstep(q_th + q_sm, q_th - q_sm, q_sp);
        q_c *= 1.0 - q_scan * scanAlpha * 0.008;
    }
    return vec4(max(q_c, vec3(0.0)), q_res.a);
}
""")

# ------------------------------------------------------------- BCC Film Grain
SPECS["film-grain"] = dict(
  dir="cx_all/film-grain", ae="BCC3Film Grain", verified=True, ext=79,
  remove_extra=[],
  original=[
    O("compareMode", "Compare Mode", "enum", None),
    O("comparePos", "Wipe/Slide", "%", 1, label="Compare: Wipe/Slide (%)"),
    O("compareRightOffset", "Right Offset", "%", 1, F("compareRightOffset", "Compare: Right Offset (%)", 0, -50, 50)),
    O("monochromatic", "Monochromatic", "bool", None),
    O("redAmount", "Red Amount", "%", 1, label="Red Amount (%)"),
    O("greenAmount", "Green Amount", "%", 1, label="Green Amount (%)"),
    O("blueAmount", "Blue Amount", "%", 1, label="Blue Amount (%)"),
    O("redSize", "Red Grain Size", "px", 1, label="Red Grain Size (px)"),
    O("greenSize", "Green Grain Size", "px", 1, label="Green Grain Size (px)"),
    O("blueSize", "Blue Grain Size", "px", 1, label="Blue Grain Size (px)"),
    O("blurQuality", "Blur Quality", "enum", None, options=[
        "Pyramid", "Pyramid Smoother", "Gaussian Low", "Gaussian Medium",
        "Gaussian High", "Gaussian Higher", "Gaussian Highest"]),
    O("seed", "Random Seed", "", 1, label="Random Seed"),
    O("filmAutoAnimate", "Auto Animate", "bool", None, B("filmAutoAnimate", "Auto Animate", True)),
    O("filmTintOn", "Film Tint On", "bool", None, B("filmTintOn", "Film Tint On")),
    O("filmTintColor", "Film Tint Color", "color", None, C("filmTintColor", "Film Tint Color", "#FFD9A0")),
    O("tintAmount", "Tint Amount", "%", 1, F("tintAmount", "Tint Amount (%)", 0, 0, 100)),
    O("mixOriginal", "Mix with Original", "%", 1, label="Mix with Original (%)"),
  ],
  orig_glsl=r"""
vec4 v3_orig(vec4 q_res, vec2 q_uv, vec2 q_quv) {
    vec3 q_c = q_res.rgb;
    if (filmAutoAnimate < 0.5) {
        // static grain: re-render core at a frozen time is not possible, so
        // cancel the animated component by blending toward a blurred core
        vec3 q_b = fx_straight(fx_blur_src(q_uv, 2.0, 16)).rgb;
        q_c = mix(q_c, q_b + (q_c - q_b) * 0.35, 0.65);
    }
    if (filmTintOn > 0.5 && tintAmount > 0.01) {
        vec3 q_tinted = vec3(fx_luma(q_c)) * filmTintColor.rgb * 1.7;
        q_c = mix(q_c, q_tinted, tintAmount * 0.01);
    }
    if (compareMode > 0.5 && compareMode < 1.5 && abs(compareRightOffset) > 0.01
        && q_uv.x > comparePos * 0.01) {
        q_c = fx_straight(v3_core_main(q_quv + vec2(compareRightOffset * 0.01, 0.0))).rgb;
    }
    return vec4(max(q_c, vec3(0.0)), q_res.a);
}
""")

# ------------------------------------------------------------------ BCC Glint
SPECS["glint"] = dict(
  dir="cx_all/glint", ae="BCC3Glint", verified=True, ext=79,
  remove_extra=[],
  original=[
    O("threshold", "Glint Threshold", "%", 1, label="Glint Threshold (%)"),
    O("brightness", "Glint Brightness", "%", 1, label="Glint Brightness (%)"),
    O("size", "Glint Scale", "px", 1, label="Glint Scale (px)"),
    O("scaleAspect", "Glint Scale Aspect", "%", 1, label="Glint Scale Aspect (%)"),
    O("angle", "Glint Angle", "deg", 1, label="Glint Angle (deg)"),
    O("glintColor", "Glint Color", "color", None),
    O("rayShape", "Glint Shape", "enum", None, label="Glint Shape", options=["Taper", "Straight"]),
    O("rayWidth", "Glint Ray Width", "%", 1, F("rayWidth", "Glint Ray Width (%)", 100, 5, 400)),
    O("rayHeight", "Glint Ray Height", "%", 1, F("rayHeight", "Glint Ray Height (%)", 100, 5, 400)),
    O("rayCount", "Glint Counts", "", 1, label="Glint Counts"),
    O("sizeVariance", "Glint Scale Variance", "%", 1, label="Glint Scale Variance (%)"),
    O("glintScaleSeed", "Glint Scale Seed", "", 1, F("glintScaleSeed", "Glint Scale Seed", 0, 0, 999)),
    O("colorVariance", "Glint Color Variance", "%", 1, label="Glint Color Variance (%)"),
    O("glintColorSeed", "Glint Color Seed", "", 1, F("glintColorSeed", "Glint Color Seed", 0, 0, 999)),
    O("density", "Glint Frequency", "%", 1, label="Glint Frequency (%)"),
    O("backgroundLayer", "Glint Background Map Layer", "layer", None,
      L("backgroundLayer", "Glint Background Map Layer")),
    O("preserveAlpha", "Glint Preserve Alpha", "%", 1, label="Glint Preserve Alpha (%)"),
    O("mixOriginal", "Mix with Original", "%", 1, label="Mix with Original (%)"),
  ],
  orig_glsl=r"""
vec4 v3_orig(vec4 q_res, vec2 q_uv, vec2 q_quv) {
    vec3 q_c = q_res.rgb;
    float q_a = q_res.a;
    if (abs(rayWidth - 100.0) > 0.01 || abs(rayHeight - 100.0) > 0.01) {
        vec2 q_dir = fx_dir(angle);
        vec2 q_perp = vec2(-q_dir.y, q_dir.x);
        float q_w = clamp((rayWidth - 100.0) * 0.01, -0.9, 3.0);
        float q_h = clamp((rayHeight - 100.0) * 0.01, -0.9, 3.0);
        vec3 q_streak = vec3(0.0);
        for (int q_i = -3; q_i <= 3; ++q_i) {
            float q_f = float(q_i) / 3.0;
            vec2 q_off = fx_uv(q_dir * q_f * q_w * size * 0.5
                               + q_perp * q_f * q_h * size * 0.5);
            q_streak += fx_straight(v3_core_main(q_quv + q_off)).rgb;
        }
        q_c = mix(q_c, q_streak / 7.0, clamp(abs(q_w) + abs(q_h), 0.0, 0.75));
    }
    if (glintScaleSeed > 0.01 && sizeVariance > 0.01) {
        vec2 q_cell = floor(fx_px(q_uv) / max(size * 0.5, 4.0));
        float q_v = fx_hash(q_cell + glintScaleSeed * 1.37) - 0.5;
        q_c *= 1.0 + q_v * sizeVariance * 0.008;
    }
    if (glintColorSeed > 0.01 && colorVariance > 0.01) {
        vec2 q_cell = floor(fx_px(q_uv) / max(size * 0.5, 4.0));
        float q_v = fx_hash(q_cell + glintColorSeed * 2.91) - 0.5;
        q_c = v3_hue(q_c, q_v * colorVariance * 1.8);
    }
    if (backgroundLayer_connected) {
        vec4 q_bg = fx_straight(textureLod(backgroundLayer, q_uv, 0.0));
        q_c = q_c * q_a + q_bg.rgb * q_bg.a * (1.0 - q_a);
        q_a = q_a + q_bg.a * (1.0 - q_a);
    }
    return vec4(max(q_c, vec3(0.0)), clamp(q_a, 0.0, 1.0));
}
""")

# ------------------------------------------------------------- BCC Laser Beam
def _laser_light(n, on_default, color, pos, target):
    p = f"light{n}"
    return [
      O(p+"On", "Light Source On", "bool", None, B(p+"On", f"Light {n}: On", on_default)),
      O(p+"Color", "Color", "color", None, C(p+"Color", f"Light {n}: Color", color)),
      O(p+"Intensity", "Intensity", "%", 1, F(p+"Intensity", f"Light {n}: Intensity (%)", 100, 0, 400)),
      O(p+"PosXY", "Position XY", "px", None, P(p+"PosXY", f"Light {n}: Position XY", pos)),
      O(p+"PosZ", "Position Z", "", 1, F(p+"PosZ", f"Light {n}: Position Z", 0, -1000, 1000)),
      O(p+"TargetXY", "Target XY", "px", None, P(p+"TargetXY", f"Light {n}: Target XY", target)),
      O(p+"TargetZ", "Target Z", "", 1, F(p+"TargetZ", f"Light {n}: Target Z", 0, -1000, 1000)),
      O(p+"StartWidth", "Start Width", "px", 1, F(p+"StartWidth", f"Light {n}: Start Width (px)", 5, 0.5, 80)),
      O(p+"EndWidth", "End Width", "px", 1, F(p+"EndWidth", f"Light {n}: End Width (px)", 3, 0.5, 80)),
      O(p+"OutsideGlow", "Outside Glow Amount", "%", 1, F(p+"OutsideGlow", f"Light {n}: Outside Glow (%)", 75, 0, 300)),
      O(p+"Length", "Length", "%", 1, F(p+"Length", f"Light {n}: Length (%)", 100, 0, 200)),
      O(p+"StrobeOn", "Light Strobe On", "bool", None, B(p+"StrobeOn", f"Light {n}: Strobe On")),
      O(p+"StrobeAmount", "Amount", "%", 1, F(p+"StrobeAmount", f"Light {n}: Strobe Amount (%)", 50, 0, 100)),
      O(p+"StrobeSpeed", "Speed", "Hz", 1, F(p+"StrobeSpeed", f"Light {n}: Strobe Speed (Hz)", 10, 0, 40)),
      O(p+"StrobeRandom", "Random", "%", 1, F(p+"StrobeRandom", f"Light {n}: Strobe Random (%)", 50, 0, 100)),
      O(p+"StrobeSeed", "Random Seed", "", 1, F(p+"StrobeSeed", f"Light {n}: Strobe Seed", 0, 0, 999)),
    ]

SPECS["laser-beam"] = dict(
  dir="cx_all/laser-beam", ae="BCC Laser Beam", verified=False, ext=43,
  remove_extra=["secondBeamAmt", "secondEnd", "secondColor"],
  original=[
    O("cameraPopup", "Camera", "enum", None, E("cameraPopup", "Camera", ["Built-In", "Comp"], 0)),
    O("cameraModel", "Camera Model", "enum", None, E("cameraModel", "Camera Model", ["Position", "Orbit", "Pan"], 0)),
    O("camZoom", "Zoom", "%", 1, F("camZoom", "Camera: Zoom (%)", 100, 10, 600)),
    O("camPosXY", "Position XY", "px", None, P("camPosXY", "Camera: Position XY", [0.5, 0.5])),
    O("camPosZ", "Position Z", "", 1, F("camPosZ", "Camera: Position Z", 0, -2000, 2000)),
    O("camOrientation", "Camera Orientation", "enum", None, E("camOrientation", "Camera Orientation", ["Free", "Target"], 0)),
    O("camTumble", "Tumble", "deg", 1, A("camTumble", "Camera: Tumble (deg)")),
    O("camSpin", "Spin", "deg", 1, A("camSpin", "Camera: Spin (deg)")),
    O("camRotate", "Rotate", "deg", 1, A("camRotate", "Camera: Rotate (deg)")),
    O("camTargetXY", "Target XY", "px", None, P("camTargetXY", "Camera: Target XY", [0.5, 0.5])),
    O("camTargetZ", "Target Z", "", 1, F("camTargetZ", "Camera: Target Z", 0, -2000, 2000)),
    O("orbitRadius", "Orbit Radius", "", 1, F("orbitRadius", "Camera: Orbit Radius", 100, 1, 2000)),
    O("orbitTumble", "Orbit Tumble", "deg", 1, A("orbitTumble", "Camera: Orbit Tumble (deg)")),
    O("orbitSpin", "Orbit Spin", "deg", 1, A("orbitSpin", "Camera: Orbit Spin (deg)")),
    O("orbitRotate", "Orbit Rotate", "deg", 1, A("orbitRotate", "Camera: Orbit Rotate (deg)")),
    O("panDistance", "Pan Distance", "px", 1, F("panDistance", "Camera: Pan Distance (px)", 0, -1000, 1000)),
    O("panAdvance", "Pan Advance", "", 1, F("panAdvance", "Camera: Pan Advance", 0, -1000, 1000)),
    O("smokeOn", "On", "bool", None, B("smokeOn", "Smoke: On", True)),
    O("smokeSeed", "Seed", "", 1, F("smokeSeed", "Smoke: Seed", 0, 0, 999)),
    O("smokeAmt", "Density", "%", 1, label="Smoke: Density (%)"),
    O("smokeSpeed", "Speed", "x", 1, F("smokeSpeed", "Smoke: Speed (x)", 0, -5, 5)),
    O("smokeScale", "Smoke Radius", "px", 1, label="Smoke: Radius (px)"),
    O("motionBlurOn", "Motion Blur On", "bool", None, B("motionBlurOn", "Motion Blur On")),
    O("motionBlurControl", "Motion Blur Control", "enum", None, E("motionBlurControl", "Motion Blur Control", ["Built-In", "Host"], 0)),
    O("shutterAngle", "Shutter Angle", "deg", 1, F("shutterAngle", "Shutter Angle (deg)", 180, 0, 720)),
    O("shutterPhase", "Shutter Phase", "deg", 1, F("shutterPhase", "Shutter Phase (deg)", -90, -360, 360)),
    O("samplesPerFrame", "Samples Per Frame", "", 1, I("samplesPerFrame", "Samples Per Frame", 8, 1, 32)),
    O("masterIntensity", "Master Intensity", "%", 1, F("masterIntensity", "Master Intensity (%)", 100, 0, 400)),
    O("tipSharpness", "Tip Sharpness", "%", 1, F("tipSharpness", "Tip Sharpness (%)", 50, 0, 100)),
    O("lightSource", "Light Source", "enum", None, E("lightSource", "Light Source", ["Built-In", "Comp"], 0)),
    O("compSelectLights", "Select Lights", "enum", None, E("compSelectLights", "Comp: Select Lights", ["On", "Off", "All"], 0)),
    O("compNameStartsWith", "Name Starts With", "enum", None, E("compNameStartsWith", "Comp: Name Starts With",
        ["Anything", "A", "B", "C", "D", "E", "F", "G", "H", "I", "Light"], 0)),
    O("compStartWidth", "Start Width", "px", 1, F("compStartWidth", "Comp: Start Width (px)", 5, 0.5, 80)),
    O("compEndWidth", "End Width", "px", 1, F("compEndWidth", "Comp: End Width (px)", 3, 0.5, 80)),
    O("compColor", "Color", "color", None, C("compColor", "Comp: Color", "#FF2A1E")),
    O("compOutsideGlow", "Outside Glow Amount", "%", 1, F("compOutsideGlow", "Comp: Outside Glow (%)", 75, 0, 300)),
    O("compLength", "Length", "%", 1, F("compLength", "Comp: Length (%)", 100, 0, 200)),
    O("compStrobeOn", "Light Strobe On", "bool", None, B("compStrobeOn", "Comp: Strobe On")),
    O("compStrobeAmount", "Amount", "%", 1, F("compStrobeAmount", "Comp: Strobe Amount (%)", 50, 0, 100)),
    O("compStrobeSpeed", "Speed", "Hz", 1, F("compStrobeSpeed", "Comp: Strobe Speed (Hz)", 10, 0, 40)),
    O("compStrobeRandom", "Random", "%", 1, F("compStrobeRandom", "Comp: Strobe Random (%)", 50, 0, 100)),
    O("compStrobeSeed", "Random Seed", "", 1, F("compStrobeSeed", "Comp: Strobe Seed", 0, 0, 999)),
    O("light1On", "Light Source On", "bool", None, B("light1On", "Light 1: On", True)),
    O("beamColor", "Color", "color", None, label="Light 1: Color"),
    O("intensity", "Intensity", "%", 1, label="Light 1: Intensity (%)"),
    O("startPoint", "Position XY", "px", None, label="Light 1: Position XY"),
    O("light1PosZ", "Position Z", "", 1, F("light1PosZ", "Light 1: Position Z", 0, -1000, 1000)),
    O("endPoint", "Target XY", "px", None, label="Light 1: Target XY"),
    O("light1TargetZ", "Target Z", "", 1, F("light1TargetZ", "Light 1: Target Z", 0, -1000, 1000)),
    O("beamWidth", "Start Width", "px", 1, label="Light 1: Start Width (px)"),
    O("taperEnd", "End Width", "%", 1, label="Light 1: End Width (%)"),
    O("glowAmt", "Outside Glow Amount", "%", 1, label="Light 1: Outside Glow (%)"),
    O("light1Length", "Length", "%", 1, F("light1Length", "Light 1: Length (%)", 100, 0, 200)),
    O("light1StrobeOn", "Light Strobe On", "bool", None, B("light1StrobeOn", "Light 1: Strobe On", True)),
    O("flickerAmt", "Amount", "%", 1, label="Light 1: Strobe Amount (%)"),
    O("flickerSpeed", "Speed", "Hz", 1, label="Light 1: Strobe Speed (Hz)"),
    O("light1StrobeRandom", "Random", "%", 1, F("light1StrobeRandom", "Light 1: Strobe Random (%)", 50, 0, 100)),
    O("light1StrobeSeed", "Random Seed", "", 1, F("light1StrobeSeed", "Light 1: Strobe Seed", 0, 0, 999)),
  ] + _laser_light(2, False, "#2A9AFF", [0.2, 0.2], [0.78, 0.72])
    + _laser_light(3, False, "#33FF88", [0.8, 0.85], [0.25, 0.3]) + [
    O("useTargetLayer", "Use Target Layer", "bool", None, B("useTargetLayer", "Use Target Layer")),
    O("targetLayerMap", "Target Layer Map", "layer", None, L("targetLayerMap", "Target Layer Map")),
  ],
  core_edits=[
    ("    if (secondBeamAmt > 0.01) beam += cx_beam(uv, startPoint, secondEnd, secondColor.rgb, t + 3.7) * (secondBeamAmt / 100.0) * flick;\n", ""),
    ("    if (smokeAmt > 0.01) {", "    if (smokeOn > 0.5 && smokeAmt > 0.01) {"),
    ("vec2(0.0, t * 0.22)", "vec2(smokeSeed * 0.37, t * (0.22 + smokeSpeed * 0.05))"),
  ],
  orig_glsl=r"""
vec3 v3o_beam(vec2 q_uv, vec2 q_pos, vec2 q_tgt, vec3 q_color, float q_inten,
              float q_w0, float q_w1, float q_glow, float q_len, float q_z) {
    vec2 q_p = fx_px(q_uv);
    vec2 q_a = fx_px(q_pos);
    vec2 q_b = q_a + (fx_px(q_tgt) - q_a) * clamp(q_len * 0.01, 0.0, 2.0);
    vec2 q_ab = q_b - q_a;
    float q_t = clamp(dot(q_p - q_a, q_ab) / max(dot(q_ab, q_ab), 1.0), 0.0, 1.0);
    float q_d = length(q_p - (q_a + q_ab * q_t));
    float q_zs = clamp(1.0 - q_z * 0.0006, 0.3, 2.5);
    float q_w = mix(q_w0, q_w1, q_t) * q_zs;
    float q_core = exp(-q_d * q_d / max(q_w * q_w, 0.05));
    float q_halo = exp(-q_d / max(q_w * 6.0, 1.0)) * q_glow * 0.01;
    return (q_color * (q_core * 1.6 + q_halo) + vec3(q_core * 0.85)) * q_inten * 0.01 * q_zs;
}
float v3o_strobe(float q_on, float q_amt, float q_speed, float q_random, float q_seedv) {
    if (q_on < 0.5) return 1.0;
    float q_sine = 0.5 + 0.5 * sin(aurea.time.x * q_speed * 6.2831853 + q_seedv);
    float q_rand = fx_hash(vec2(floor(aurea.time.x * max(q_speed, 0.1)), q_seedv * 7.7));
    float q_f = mix(q_sine, q_rand, q_random * 0.01);
    return 1.0 - q_amt * 0.01 * q_f;
}
vec4 v3_orig(vec4 q_res, vec2 q_uv, vec2 q_quv) {
    vec4 q_src = fx_straight(fx_src(q_uv));
    bool q_cam = abs(camZoom - 100.0) > 0.01 || length(camPosXY - vec2(0.5)) > 0.001
        || abs(camPosZ) > 0.01 || abs(camTumble) > 0.001 || abs(camSpin) > 0.001
        || abs(camRotate) > 0.001 || abs(orbitTumble) > 0.001 || abs(orbitSpin) > 0.001
        || abs(orbitRotate) > 0.001 || abs(panDistance) > 0.01 || abs(panAdvance) > 0.01
        || (camOrientation > 0.5 && length(camTargetXY - vec2(0.5)) > 0.001);
    if (q_cam) {
        float q_scale = camZoom * 0.01 * (1.0 + panAdvance * 0.001 + camPosZ * 0.0004 - camTargetZ * 0.0002);
        if (cameraModel > 0.5 && cameraModel < 1.5) q_scale *= 100.0 / max(orbitRadius, 1.0);
        vec2 q_ctr = camOrientation > 0.5 ? camTargetXY : camPosXY;
        vec2 q_d = q_quv - q_ctr;
        float q_rot = camRotate + orbitRotate;
        float q_ca = cos(-q_rot); float q_sa = sin(-q_rot);
        q_d = vec2(q_ca * q_d.x - q_sa * q_d.y, q_sa * q_d.x + q_ca * q_d.y);
        q_d.x *= 1.0 + sin(camSpin + orbitSpin) * 0.35;
        q_d.y *= 1.0 + sin(camTumble + orbitTumble) * 0.35;
        vec2 q_cuv = q_ctr + q_d / max(q_scale, 0.02)
                   + fx_uv(vec2(panDistance, 0.0)) * (cameraModel > 1.5 ? 1.0 : 0.25);
        q_res = fx_straight(v3_core_main(q_cuv));
    }
    if (motionBlurOn > 0.5) {
        vec2 q_dir = normalize(fx_px(endPoint) - fx_px(startPoint) + vec2(0.001));
        vec3 q_acc = q_res.rgb; float q_n = 1.0;
        float q_spread = shutterAngle / 360.0 * 26.0
                       * (motionBlurControl > 0.5 ? 0.6 : 1.0);
        for (int q_i = 1; q_i < 8; ++q_i) {
            if (float(q_i) >= samplesPerFrame) break;
            float q_f = (float(q_i) / max(samplesPerFrame, 1.0) - 0.5
                         + shutterPhase / 360.0) * q_spread;
            q_acc += fx_straight(v3_core_main(q_quv + fx_uv(q_dir * q_f))).rgb;
            q_n += 1.0;
        }
        q_res.rgb = q_acc / q_n;
    }
    vec3 q_c = q_res.rgb;
    if (light1On < 0.5 || lightSource > 0.5 || cameraPopup > 0.5) {
        q_c = mix(q_c, q_src.rgb, lightSource > 0.5 || cameraPopup > 0.5 ? 0.85 : 0.96);
    }
    if (lightSource > 0.5 || cameraPopup > 0.5) {
        float q_sel = compSelectLights < 0.5 ? 1.0 : (compSelectLights < 1.5 ? 0.35 : 0.8);
        q_sel *= 1.0 - compNameStartsWith * 0.015;
        q_c += v3o_beam(q_uv, startPoint, endPoint, compColor.rgb, intensity * q_sel,
                        compStartWidth, compEndWidth, compOutsideGlow, compLength, light1PosZ)
             * v3o_strobe(compStrobeOn, compStrobeAmount, compStrobeSpeed,
                          compStrobeRandom, compStrobeSeed);
    }
    if (light1On > 0.5 && (abs(light1Length - 100.0) > 0.01 || abs(light1PosZ) > 0.01
        || abs(light1TargetZ) > 0.01)) {
        vec3 q_extra = v3o_beam(q_uv, startPoint, endPoint, beamColor.rgb, intensity * 0.7,
            beamWidth, beamWidth * taperEnd * 0.02, glowAmt, light1Length,
            mix(light1PosZ, light1TargetZ, 0.5));
        q_c = mix(q_c, q_src.rgb + q_extra, 0.55);
    }
    float q_s1 = v3o_strobe(light1StrobeOn, flickerAmt, flickerSpeed,
                            light1StrobeRandom, light1StrobeSeed);
    if (light1StrobeOn > 0.5 && light1StrobeRandom > 0.01)
        q_c = q_src.rgb + (q_c - q_src.rgb) * q_s1;
    if (light2On > 0.5)
        q_c += v3o_beam(q_uv, light2PosXY, light2TargetXY, light2Color.rgb, light2Intensity,
                light2StartWidth, light2EndWidth, light2OutsideGlow, light2Length, mix(light2PosZ, light2TargetZ, 0.5))
             * v3o_strobe(light2StrobeOn, light2StrobeAmount, light2StrobeSpeed,
                          light2StrobeRandom, light2StrobeSeed);
    if (light3On > 0.5)
        q_c += v3o_beam(q_uv, light3PosXY, light3TargetXY, light3Color.rgb, light3Intensity,
                light3StartWidth, light3EndWidth, light3OutsideGlow, light3Length, mix(light3PosZ, light3TargetZ, 0.5))
             * v3o_strobe(light3StrobeOn, light3StrobeAmount, light3StrobeSpeed,
                          light3StrobeRandom, light3StrobeSeed);
    if (useTargetLayer > 0.5 && targetLayerMap_connected) {
        vec4 q_tg = fx_straight(textureLod(targetLayerMap, q_uv, 0.0));
        float q_hit = clamp(q_tg.a * (0.4 + fx_luma(q_tg.rgb)), 0.0, 1.0);
        q_c += beamColor.rgb * q_hit * intensity * 0.006;
        q_res.a = max(q_res.a, q_hit * 0.6);
    }
    if (abs(tipSharpness - 50.0) > 0.01) {
        vec2 q_dir = normalize(endPoint - startPoint + vec2(0.001));
        float q_beyond = dot(q_uv - endPoint, q_dir);
        float q_tip = smoothstep(0.0, 0.25, q_beyond) * (tipSharpness - 50.0) * 0.01;
        q_c = q_src.rgb + (q_c - q_src.rgb) * (1.0 - clamp(q_tip, -0.5, 0.9));
    }
    q_c = q_src.rgb + (q_c - q_src.rgb) * masterIntensity * 0.01;
    return vec4(max(q_c, vec3(0.0)), q_res.a);
}
""")

# --------------------------------------------------------------- BCC wipes
def wipe_spec(kind, ae, verified, ext, head, remove_extra, core_edits):
    return dict(dir=f"cx_all/{kind}-wipe", ae=ae, verified=verified, ext=ext,
                remove_extra=remove_extra, pre_glsl=WIPE_GLSL,
                original=head + wipe_borders() + wipe_tail(kind),
                core_edits=core_edits,
                orig_glsl="vec4 v3_orig(vec4 q_res, vec2 q_uv, vec2 q_quv) { return q_res; }\n")

SPECS["linear-wipe"] = wipe_spec("linear", "BCC Linear Wipe", False, 61,
  head=[
    O("revealLayer", "Background", "layer", None, label="Background (Layer to Reveal)"),
    O("animationMode", "Animation", "enum", None, E("animationMode", "Animation", ["Manual", "Auto", "Pct. Done"], 2)),
    O("percentDone", "Percent Done", "%", 1, label="Percent Done (%)"),
    O("reverse", "Invert Wipe", "bool", None, label="Invert Wipe"),
    O("wipeStart", "Wipe Start", "px", None, P("wipeStart", "Wipe Start", [0.5, 0.5])),
    O("wipeAmount", "Wipe Amount", "%", 1, F("wipeAmount", "Wipe Amount (%)", 0, -150, 150)),
    O("wipeAngle", "Direction", "deg", 1, label="Direction (deg)"),
    O("rotationRate", "Rotation Rate", "deg/s", 1, F("rotationRate", "Rotation Rate (deg/s)", 0, -180, 180)),
    O("feather", "Softness", "px", 1, label="Softness (px)"),
    O("outputMode", "Output", "enum", None, E("outputMode", "Output", WIPE_OUTPUT, 0)),
  ],
  remove_extra=["animateAuto", "autoDuration", "easing", "holdIn", "holdOut",
                "noiseBreakup", "noiseScale", "distortEdge", "distortSpeed", "blendAmt"],
  core_edits=[
    ("""    float p = percentDone / 100.0;
    if (animateAuto > 0.5) p = clamp(aurea.time.x / max(autoDuration, 0.05), 0.0, 1.0);
    if (reverse > 0.5) p = 1.0 - p;
    p = clamp((p - holdIn / 100.0) / max(1.0 - (holdIn + holdOut) / 100.0, 0.05), 0.0, 1.0);
    int ez = int(floor(easing + 0.5));
    if (ez == 1) p = p * p * (3.0 - 2.0 * p);
    else if (ez == 2) p = p * p;
    else if (ez == 3) p = 1.0 - (1.0 - p) * (1.0 - p);
    else if (ez == 4) p = p < 0.5 ? 2.0 * p * p : 1.0 - pow(-2.0 * p + 2.0, 2.0) * 0.5;""",
     """    float p = percentDone / 100.0;
    if (animationMode > 0.5 && animationMode < 1.5) p = clamp(aurea.time.x / 2.0, 0.0, 1.0);
    if (reverse > 0.5 && animationMode > 0.5) p = 1.0 - p;
    p = w3_ease(p);"""),
    ("    vec2 dir = fx_dir(wipeAngle);",
     "    vec2 dir = fx_dir(wipeAngle + radians(rotationRate) * t);"),
    ("""    float noise = (fx_fbm(px / max(noiseScale, 5.0) + seed * 3.3, 4) - 0.5) * (noiseBreakup / 100.0) * 0.42;
    float distort = sin(dot(px, vec2(-dir.y, dir.x)) * 0.035 + t * distortSpeed * 3.0) * distortEdge / max(aurea.region.w, 1.0);
    float field = proj + noise + distort;""",
     """    float field = proj + w3_field_offset(uv,
        dot(px, vec2(-dir.y, dir.x)) / max(aurea.region.w, 1.0) + patternOffset * 0.01, 0.35);"""),
    ("    float thresh = mix(-0.22, 1.22, p) + (midpoint / 100.0 - 0.5) * 0.2;",
     """    float thresh = mix(-0.22, 1.22, p) + (midpoint / 100.0 - 0.5) * 0.2;
    if (animationMode < 0.5) {
        thresh = dot(wipeStart - 0.5, dir) + 0.5 + wipeAmount * 0.01;
        if (reverse > 0.5) thresh = 1.0 - thresh;
    }"""),
    ("""    vec4 orig = cx_straight(uv);
    vec3 blended = fx_blend(orig.rgb, max(col, vec3(0.0)), blendMode);
    return vec4(mix(orig.rgb, blended, blendAmt / 100.0), mix(orig.a, alpha, blendAmt / 100.0));""",
     """    vec4 wf = w3_finish(uv, col, alpha, mixT, field, thresh, aurea.region.w);
    col = wf.rgb; alpha = wf.a;
    vec4 orig = cx_straight(uv);
    vec3 blended = fx_blend(orig.rgb, max(col, vec3(0.0)), blendMode);
    return vec4(blended, alpha);"""),
  ])

SPECS["radial-wipe"] = wipe_spec("radial", "BCC Radial Wipe", False, 59,
  head=[
    O("animationMode", "Animation", "enum", None, E("animationMode", "Animation", ["Manual", "Auto", "Pct. Done"], 2)),
    O("percentDone", "Percent Done", "%", 1, label="Percent Done (%)"),
    O("revealLayer", "Layer to Reveal", "layer", None),
    O("reverse", "Invert Wipe", "bool", None, label="Invert Wipe"),
    O("center", "Center", "px", None, label="Center"),
    O("radius", "Radius", "%", 1, F("radius", "Radius (%)", 40, 0, 200)),
    O("scaleOthers", "Scale Others to Radius", "bool", None, B("scaleOthers", "Scale Others to Radius")),
    O("feather", "Softness", "%", 1, label="Softness (%)", default=12, lo=0, hi=100),
    O("stretch", "Stretch", "%", 1, F("stretch", "Stretch (%)", 100, 10, 400)),
    O("stretchAngle", "Stretch Angle", "deg", 1, A("stretchAngle", "Stretch Angle (deg)")),
    O("rotationRate", "Rotation Rate", "deg/s", 1, F("rotationRate", "Rotation Rate (deg/s)", 0, -180, 180)),
    O("outputMode", "Output", "enum", None, E("outputMode", "Output", WIPE_OUTPUT, 0)),
  ],
  remove_extra=["animateAuto", "autoDuration", "easing", "noiseBreakup", "noiseScale",
                "distortEdge", "segments", "segmentGap", "clockwise", "radiusFade", "blendAmt"],
  core_edits=[
    ("""    float p = percentDone / 100.0;
    if (animateAuto > 0.5) p = clamp(aurea.time.x / max(autoDuration, 0.05), 0.0, 1.0);
    if (reverse > 0.5) p = 1.0 - p;
    int ez = int(floor(easing + 0.5));
    if (ez == 1) p = p * p * (3.0 - 2.0 * p);
    else if (ez == 2) p = p * p;
    else if (ez == 3) p = 1.0 - (1.0 - p) * (1.0 - p);""",
     """    float p = percentDone / 100.0;
    if (animationMode > 0.5 && animationMode < 1.5) p = clamp(aurea.time.x / 2.0, 0.0, 1.0);
    if (reverse > 0.5 && animationMode > 0.5) p = 1.0 - p;
    p = w3_ease(p);"""),
    ("""    vec2 d = uv - center;
    d.x *= aurea.region.z / max(aurea.region.w, 1.0);
    float ang = atan(d.x, -d.y);
    float sweep = fract((ang - startAngle) / 6.2831853 + 1.0);
    if (clockwise < 0.5) sweep = 1.0 - sweep;
    int segs = int(floor(segments + 0.5));
    if (segs > 1) {
        float segPos = fract(sweep * float(segs));
        sweep = (floor(sweep * float(segs)) + segPos) / float(segs);
        sweep = mix(sweep, segPos, segmentGap / 100.0 * 0.5);
    }
    float noise = (fx_fbm(fx_px(uv) / max(noiseScale, 5.0) + seed * 2.9, 4) - 0.5) * (noiseBreakup / 100.0) * 0.3;
    float distort = sin(length(d) * 22.0 + t * 2.6) * radians(distortEdge) / 6.2831853;
    float radiusW = smoothstep(0.02, 0.6, length(d)) * (radiusFade / 100.0) * 0.18;
    float field = sweep + noise + distort + radiusW;
    float thresh = mix(-0.14, 1.14, p) + (midpoint / 100.0 - 0.5) * 0.16;
    float featherFrac = max(feather, 0.1) / 360.0;
    float mixT = smoothstep(thresh + featherFrac, thresh - featherFrac, field);
    float edgeBand = smoothstep(featherFrac + edgeGlowWidth / 360.0, 0.0, abs(field - thresh));
    edgeBand *= smoothstep(0.015, 0.09, length(d));""",
     """    vec2 d = uv - center;
    d.x *= aurea.region.z / max(aurea.region.w, 1.0);
    float sa = stretchAngle + radians(rotationRate) * t;
    vec2 rd = fx_rot(d, -sa);
    rd.x /= max(stretch * 0.01, 0.05);
    d = fx_rot(rd, sa);
    float distPct = length(d) * aurea.region.w / max(aurea.region.z, 1.0) * 100.0;
    float ang01 = fract(atan(d.x, -d.y) / 6.2831853 + startAngle / 6.2831853);
    float field = distPct + w3_field_offset(uv, ang01, 26.0);
    float thresh = mix(-4.0, 82.0, p) + (midpoint / 100.0 - 0.5) * 10.0;
    if (animationMode < 0.5) {
        thresh = radius;
        if (reverse > 0.5) thresh = 82.0 - thresh;
    }
    float featherFrac = max(feather, 0.1) * 0.35;
    if (scaleOthers > 0.5 && animationMode < 0.5)
        featherFrac *= clamp(thresh / 50.0, 0.1, 3.0);
    float mixT = smoothstep(thresh + featherFrac, thresh - featherFrac, field);
    float edgeBand = smoothstep(featherFrac + edgeGlowWidth * 0.22, 0.0, abs(field - thresh));
    edgeBand *= smoothstep(0.2, 2.0, distPct);"""),
    ("        vec2 tangent = normalize(vec2(-d.y, d.x) + vec2(0.0001));",
     "        vec2 tangent = normalize(d + vec2(0.0001));"),
    ("    float lineBand = smoothstep(edgeLineWidth / 360.0 * 1.8, 0.0, abs(field - thresh)) * smoothstep(0.015, 0.09, length(d));",
     "    float lineBand = smoothstep(edgeLineWidth * 0.4, 0.0, abs(field - thresh)) * smoothstep(0.01, 0.05, length(d));"),
    ("""    vec4 orig = cx_straight(uv);
    vec3 blended = fx_blend(orig.rgb, max(col, vec3(0.0)), blendMode);
    return vec4(mix(orig.rgb, blended, blendAmt / 100.0), mix(orig.a, alpha, blendAmt / 100.0));""",
     """    vec4 wf = w3_finish(uv, col, alpha, mixT, field, thresh, aurea.region.z * 0.01);
    col = wf.rgb; alpha = wf.a;
    vec4 orig = cx_straight(uv);
    vec3 blended = fx_blend(orig.rgb, max(col, vec3(0.0)), blendMode);
    return vec4(blended, alpha);"""),
  ])

# ----------------------------------------------------------------- BCC Ripple
SPECS["ripple"] = dict(
  dir="cx_all/ripple", ae="BCC3Ripple", verified=True, ext=79,
  remove_extra=[],
  original=[
    O("correctNonSquare", "Correct Non-Square Pixels", "bool", None, B("correctNonSquare", "Correct Non-Square Pixels")),
    O("processAlphaOnly", "Process Alpha Channel Only", "bool", None, B("processAlphaOnly", "Process Alpha Channel Only")),
    O("radius", "Radius", "%", 1, label="Radius (%)"),
    O("center", "Center Point", "px", None, label="Center Point"),
    O("amplitude", "Height", "px", 1, label="Height (px)"),
    O("perpHeight", "Perpendicular Height", "px", 1, F("perpHeight", "Perpendicular Height (px)", 0, -220, 220)),
    O("wavelength", "Wave Width", "px", 1, label="Wave Width (px)"),
    O("waveSpeed", "Speed", "", 1, label="Speed"),
    O("phase", "Phase", "deg", 1, F("phase", "Phase (deg)", 0, -1800, 1800)),
    O("insideRadius", "Inside Radius", "%", 1, F("insideRadius", "Inside Radius (%)", 0, 0, 200)),
    O("decay", "Falloff", "%", 1, label="Falloff (%)"),
    O("twirl", "Twirl", "enum", None, E("twirl", "Twirl", ["Off", "On", "Super Twirl", "Hyper Twirl"], 0)),
    O("waveShape", "WaveForm", "enum", None, label="WaveForm", options=[
        "Sine", "Triangle", "Square", "Sawtooth", "Circle", "Semi-Circle", "Uncircle",
        "Half-Sine", "Spectrum 1", "Spectrum 2", "Spectrum 3", "Spectrum 4"]),
    O("chaosWave", "Chaos Wave", "", 1, F("chaosWave", "Chaos Wave", 10, 0, 140)),
    O("chaosBlend", "Chaos Blend", "%", 1, F("chaosBlend", "Chaos Blend (%)", 0, 0, 100)),
    O("waveDistortion", "Wave Distortion", "%", 1, F("waveDistortion", "Wave Distortion (%)", 0, -100, 100)),
    O("intensityMode", "Intensity", "enum", None, E("intensityMode", "Intensity", ["Low", "Normal", "Super"], 1)),
    O("stretch", "Stretch", "%", 1, F("stretch", "Stretch (%)", 0, -100, 200)),
    O("stretchAngle", "Stretch Angle", "deg", 1, A("stretchAngle", "Stretch Angle (deg)")),
    O("highlightAmt", "Light Level", "%", 1, label="Light Level (%)"),
    O("highlightColor", "Light Color", "color", None, label="Light Color"),
    O("lightWidth", "Light Width", "%", 1, F("lightWidth", "Light Width (%)", 50, 0, 200)),
    O("lightFocus", "Light Focus", "%", 1, F("lightFocus", "Light Focus (%)", 0, -100, 100)),
    O("lightAngle", "Light Angle", "deg", 1, A("lightAngle", "Light Angle (deg)")),
    O("lightElevation", "Light Elevation", "%", 1, F("lightElevation", "Light Elevation (%)", 50, 0, 200)),
    O("ambientLight", "Ambient Light", "%", 1, F("ambientLight", "Ambient Light (%)", 100, 0, 300)),
    O("blendMode", "Apply Mode", "enum", None, label="Apply Mode"),
    O("mixOriginal", "Mix with Original", "%", 1, label="Mix with Original (%)"),
  ],
  orig_glsl=r"""
vec4 v3_orig(vec4 q_res, vec2 q_uv, vec2 q_quv) {
    vec4 q_src = fx_straight(fx_src(q_uv));
    vec2 q_d = q_uv - center;
    float q_asp = aurea.region.z / max(aurea.region.w, 1.0);
    vec2 q_da = q_d * vec2(q_asp, 1.0);
    float q_dist = length(q_da) * 200.0;
    float q_wave_ph = q_dist * 0.01 * aurea.region.w / max(wavelength, 2.0) * 6.2831853
                    - aurea.time.x * waveSpeed * 4.4 + radians(phase);
    float q_wave = sin(q_wave_ph);
    int q_wf = int(floor(waveShape + 0.5));
    if (q_wf == 1) q_wave = abs(fract(q_wave_ph / 6.2831853) * 2.0 - 1.0) * 2.0 - 1.0;
    else if (q_wf == 2) q_wave = sign(q_wave) * 0.85;
    else if (q_wf == 3) q_wave = fract(q_wave_ph / 6.2831853) * 2.0 - 1.0;
    else if (q_wf == 4) q_wave = sign(q_wave) * sqrt(abs(q_wave));
    else if (q_wf == 5) q_wave = max(q_wave, 0.0) * 2.0 - 0.6;
    else if (q_wf == 6) q_wave = -sign(q_wave) * sqrt(abs(q_wave));
    else if (q_wf == 7) q_wave = abs(sin(q_wave_ph * 0.5)) * 2.0 - 1.0;
    else if (q_wf >= 8) q_wave = sin(q_wave_ph + sin(q_wave_ph * 0.37 + float(q_wf)) * 1.3);
    float q_chaos = sin(q_wave_ph * (0.6 + chaosWave * 0.01)
                        + fx_fbm(q_uv * 6.0 + chaosWave, 3) * 4.0);
    q_wave = mix(q_wave, q_chaos, chaosBlend * 0.01);
    q_wave = sign(q_wave) * pow(abs(q_wave), clamp(1.0 - waveDistortion * 0.008, 0.2, 3.0));
    float q_fall = exp(-q_dist / max(radius, 5.0) * mix(0.15, 2.4, decay * 0.01));
    q_fall *= smoothstep(insideRadius * 0.8, insideRadius * 0.8 + 12.0, q_dist);
    float q_inten = intensityMode < 0.5 ? 0.1 : (intensityMode > 1.5 ? 10.0 : 1.0);
    bool q_rewarp = abs(perpHeight) > 0.01 || twirl > 0.5 || abs(phase) > 0.01
        || insideRadius > 0.01 || chaosBlend > 0.01 || abs(waveDistortion) > 0.01
        || abs(stretch) > 0.01 || correctNonSquare > 0.5 || q_wf > 0;
    vec3 q_c = q_res.rgb;
    if (q_rewarp) {
        vec2 q_dir = length(q_da) > 0.0001 ? normalize(q_da) : vec2(0.0);
        vec2 q_perp = vec2(-q_dir.y, q_dir.x);
        float q_tw = twirl < 0.5 ? 1.0 : (twirl < 1.5 ? q_dist * 0.02
                     : (twirl < 2.5 ? q_dist * 0.05 : q_dist * 0.11));
        vec2 q_off = (q_dir * q_wave * amplitude * 0.35
                    + q_perp * cos(q_wave_ph) * perpHeight * q_tw) * q_fall * q_inten;
        vec2 q_suv = q_quv + fx_uv(q_off * vec2(1.0 / q_asp, 1.0));
        if (abs(stretch) > 0.01) {
            vec2 q_rd = fx_rot(q_suv - center, -stretchAngle);
            q_rd.x /= 1.0 + stretch * 0.01;
            q_suv = center + fx_rot(q_rd, stretchAngle);
        }
        if (correctNonSquare > 0.5) q_suv.x = center.x + (q_suv.x - center.x) * q_asp;
        vec3 q_warped = fx_straight(v3_core_main(q_suv)).rgb;
        float q_mixw = clamp(0.25 + abs(perpHeight) * 0.01 + chaosBlend * 0.005
                             + abs(stretch) * 0.005, 0.0, 0.9);
        q_c = mix(q_c, q_warped, q_mixw);
    }
    float q_crest = smoothstep(1.0 - lightWidth * 0.01, 1.0, q_wave * q_fall + 0.35);
    q_crest = pow(q_crest, clamp(1.0 - lightFocus * 0.008, 0.2, 3.0));
    vec2 q_ldir = fx_dir(lightAngle);
    float q_lface = 0.6 + 0.4 * dot(normalize(q_da + vec2(0.001)), q_ldir);
    q_c += highlightColor.rgb * q_crest * highlightAmt * 0.0012
         * q_lface * (0.4 + lightElevation * 0.012);
    q_c *= ambientLight * 0.01;
    if (processAlphaOnly > 0.5) q_c = q_src.rgb;
    return vec4(max(q_c, vec3(0.0)), q_res.a);
}
""")

# ----------------------------------------------------------- BCC Unsharp Mask
SPECS["unsharp-mask"] = dict(
  dir="cx_all/unsharp-mask", ae="BCC3Unsharp Mask", verified=True, ext=79,
  remove_extra=[],
  original=[
    O("amount", "Amount", "%", 1, label="Amount (%)"),
    O("radius", "Radius", "px", 1, label="Radius (px)"),
    O("threshold", "Threshold", "%", 1, label="Threshold (%)"),
    O("blendMode", "Apply Mode", "enum", None, label="Apply Mode"),
    O("blendAmt", "Apply Mix", "%", 1, label="Apply Mix (%)"),
    O("mixOriginal", "Mix with Original", "%", 1, label="Mix with Original (%)"),
  ] + COMPARE,
  orig_glsl="vec4 v3_orig(vec4 q_res, vec2 q_uv, vec2 q_quv) { return q_res; }\n")

# ------------------------------------------------------- cx_missing (shared)
MISSING_RENAMES = {
  "bump-map": {"s1": "bumpHeight", "s2": "surfaceDepth", "s3": "lightHeight",
               "s4": "ambientIntensity", "s5": "diffuseIntensity", "s6": "colorizeAmt",
               "s7": "lightAngleDeg", "s8": "shininess", "s9": "specularIntensity",
               "s10": "hueShiftDeg"},
  "emboss": {"s1": "heightScale", "s2": "surfaceDepth", "s3": "lightHeight",
             "s4": "ambientIntensity", "s5": "diffuseIntensity", "s6": "colorizeAmt",
             "s7": "lightAngleDeg", "s8": "shininess", "s9": "specularIntensity",
             "s10": "hueShiftDeg"},
  "lens-correction": {"s1": "distortionAmt", "s2": "zoomOffset", "s3": "turbulence",
                      "s4": "chromaticSplit", "s5": "animAmt", "s6": "edgeTint",
                      "s7": "hueShiftDeg", "s8": "saturationAmt", "s9": "brightnessAmt",
                      "s10": "highlightGlow"},
  "posterize": {"s1": "coreLevels", "s2": "levelOffset", "s3": "brightnessAmt",
                "s4": "smoothSource", "s5": "liftAmt", "s6": "edgeMix",
                "s7": "hueShiftDeg", "s8": "saturationAmt", "s9": "blurRadiusScale",
                "s10": "highlightTint"},
  "uprez": {"s1": "radiusScale", "s2": "edgePreserve", "s3": "smoothingAmt",
            "s4": "detailEnhance", "s5": "brightnessAmt", "s6": "liftAmt",
            "s7": "hueShiftDeg", "s8": "saturationAmt", "s9": "highlightTint",
            "s10": "glowStrength"},
}
MISSING_LABELS = {
  "bumpHeight": "Bump Height (x)", "surfaceDepth": "Surface Depth (x)",
  "lightHeight": "Light Height (x)", "ambientIntensity": "Ambient Intensity (x)",
  "diffuseIntensity": "Diffuse Intensity (x)", "colorizeAmt": "Colorize (x)",
  "lightAngleDeg": "Light Angle (deg)", "shininess": "Shininess",
  "specularIntensity": "Specular Intensity (x)", "hueShiftDeg": "Hue Shift (deg)",
  "heightScale": "Height Scale (x)", "distortionAmt": "Distortion (x)",
  "zoomOffset": "Zoom Offset (x)", "turbulence": "Turbulence (x)",
  "chromaticSplit": "Chromatic Split (x)", "animAmt": "Animation (x)",
  "edgeTint": "Edge Tint (x)", "saturationAmt": "Saturation (x)",
  "brightnessAmt": "Brightness (x)", "highlightGlow": "Highlight Glow (x)",
  "coreLevels": "Core Levels", "levelOffset": "Level Offset (x)",
  "smoothSource": "Smooth Source (x)", "liftAmt": "Lift (x)", "edgeMix": "Edge Mix (x)",
  "blurRadiusScale": "Blur Radius Scale (x)", "highlightTint": "Highlight Tint (x)",
  "radiusScale": "Radius Scale (x)", "edgePreserve": "Edge Preserve (x)",
  "smoothingAmt": "Smoothing (x)", "detailEnhance": "Detail Enhance (x)",
  "glowStrength": "Glow Strength (x)",
}

def missing_spec(slug, ae, verified, ext, original, orig_glsl):
    return dict(dir=f"cx_missing/{slug}", ae=ae, verified=verified, ext=ext,
                remove_extra=[], missing=True, renames=MISSING_RENAMES[slug],
                relabels=dict(MISSING_LABELS), original=original, orig_glsl=orig_glsl)

SPECS["bump-map"] = missing_spec("bump-map", "BCC Bump Map", False, 79, [
    O("offsetXY", "Offset XY", "px", None, P("offsetXY", "Offset XY", [0.5, 0.5])),
    O("bumpRotation", "Rotation", "deg", 1, A("bumpRotation", "Rotation (deg)")),
    O("useAlpha", "Use Alpha", "bool", None, B("useAlpha", "Use Alpha")),
    O("bumpHeight", "Bump Height", "x", 1),
    O("bumpSmoothness", "Bump Smoothness", "%", 1, F("bumpSmoothness", "Bump Smoothness (%)", 50, 0, 100)),
    O("tilingStyle", "Tiling Style", "enum", None, E("tilingStyle", "Tiling Style",
        ["None", "Tile", "Reflect", "Wrap"], 0)),
    O("bumpScaleX", "Scale X", "%", 1, F("bumpScaleX", "Scale X (%)", 100, 5, 800)),
    O("bumpScaleY", "Scale Y", "%", 1, F("bumpScaleY", "Scale Y (%)", 100, 5, 800)),
    O("lockScaleX", "Lock to Scale X", "bool", None, B("lockScaleX", "Lock to Scale X", True)),
    O("lightType", "Light Type", "enum", None, E("lightType", "Light Type", ["Point", "Distance", "Spot"], 0)),
    O("lightXY", "Light XY", "px", None, P("lightXY", "Light XY", [0.35, 0.3])),
    O("lightZ", "Light Z", "", 1, F("lightZ", "Light Z", 100, 1, 1000)),
    O("lightIntensity", "Light Intensity", "%", 1, F("lightIntensity", "Light Intensity (%)", 100, 0, 400)),
    O("colorA", "Light Color", "color", None, label="Light Color"),
    O("spotXY", "Spot XY", "px", None, P("spotXY", "Spot XY", [0.5, 0.5])),
    O("spotlightAngle", "Spotlight Angle", "deg", 1, F("spotlightAngle", "Spotlight Angle (deg)", 45, 1, 179)),
    O("spotlightFeather", "Spotlight Feather", "%", 1, F("spotlightFeather", "Spotlight Feather (%)", 50, 0, 100)),
    O("useTextureColor", "Use Texture Color", "bool", None, B("useTextureColor", "Use Texture Color", True)),
    O("whiteInSpecular", "White in Specular", "bool", None, B("whiteInSpecular", "White in Specular")),
    O("ambientIntensity", "Ambient Intensity", "%", 0.01),
    O("diffuseIntensity", "Diffuse Intensity", "%", 0.01),
    O("specularIntensity", "Specular Intensity", "%", 0.01),
    O("shininess", "Shininess", "", 1),
    O("imageLayer", "Image Layer", "layer", None, L("imageLayer", "Surface: Image Layer")),
    O("imagePosXY", "Position XY", "px", None, P("imagePosXY", "Surface: Position XY", [0.5, 0.5])),
    O("imageScaleX", "Scale X", "%", 1, F("imageScaleX", "Surface: Scale X (%)", 100, 5, 800)),
    O("imageScaleY", "Scale Y", "%", 1, F("imageScaleY", "Surface: Scale Y (%)", 100, 5, 800)),
    O("imageLockScaleX", "Lock to Scale X", "bool", None, B("imageLockScaleX", "Surface: Lock to Scale X", True)),
    O("imageRotation", "Image Rotation", "deg", 1, A("imageRotation", "Surface: Image Rotation (deg)")),
    O("imageOpacity", "Image Opacity", "%", 1, F("imageOpacity", "Surface: Image Opacity (%)", 100, 0, 100)),
    O("sourceAlpha", "Source Alpha", "enum", None, E("sourceAlpha", "Source Alpha",
        ["Source Alpha", "Effect Alpha", "Opaque"], 0)),
    O("opacity", "Opacity", "x", 1, label="Opacity (x)"),
    O("blendMode", "Apply Mode", "enum", None, label="Apply Mode"),
    O("applyMix", "Apply Mix", "%", 1, F("applyMix", "Apply Mix (%)", 100, 0, 100)),
    O("mixSource", "Mix with Original", "x", 1, label="Mix with Original (x)"),
  ], r"""
float v3o_height(vec2 q_uv) {
    vec2 q_huv = q_uv - (offsetXY - vec2(0.5));
    q_huv = vec2(0.5) + fx_rot(q_huv - vec2(0.5), -bumpRotation);
    float q_sy = lockScaleX > 0.5 ? bumpScaleX : bumpScaleY;
    q_huv = vec2(0.5) + (q_huv - vec2(0.5)) * vec2(100.0 / bumpScaleX, 100.0 / q_sy);
    if (tilingStyle > 2.5) q_huv = fract(q_huv);
    else if (tilingStyle > 1.5) q_huv = 1.0 - abs(fract(q_huv * 0.5) * 2.0 - 1.0);
    else if (tilingStyle > 0.5) q_huv = fract(q_huv);
    vec4 q_s = fx_straight(fx_src(clamp(q_huv, 0.0, 1.0)));
    if (imageLayer_connected) {
        vec4 q_i = fx_straight(textureLod(imageLayer, clamp(q_huv, 0.0, 1.0), 0.0));
        q_s = mix(q_s, q_i, imageOpacity * 0.01);
    }
    return useAlpha > 0.5 ? q_s.a : fx_luma(q_s.rgb);
}
vec4 v3_orig(vec4 q_res, vec2 q_uv, vec2 q_quv) {
    vec4 q_src = fx_straight(fx_src(q_uv));
    float q_step = mix(1.0, 9.0, bumpSmoothness * 0.01);
    vec2 q_o = fx_uv(vec2(q_step));
    vec2 q_g = vec2(v3o_height(q_uv + vec2(q_o.x, 0.0)) - v3o_height(q_uv - vec2(q_o.x, 0.0)),
                    v3o_height(q_uv + vec2(0.0, q_o.y)) - v3o_height(q_uv - vec2(0.0, q_o.y)));
    vec3 q_n = normalize(vec3(-q_g * bumpHeight * 14.0, 1.0));
    vec3 q_l;
    if (lightType > 1.5) {
        vec2 q_sd = (spotXY - lightXY) * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
        q_l = normalize(vec3(-q_sd, lightZ * 0.01));
    } else if (lightType > 0.5) {
        q_l = normalize(vec3(fx_dir(angleCtrl), lightZ * 0.01));
    } else {
        vec2 q_ld = (lightXY - q_uv) * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
        q_l = normalize(vec3(q_ld, lightZ * 0.01));
    }
    float q_diff = clamp(dot(q_n, q_l), 0.0, 1.0);
    vec3 q_hv = normalize(q_l + vec3(0.0, 0.0, 1.0));
    float q_spec = pow(clamp(dot(q_n, q_hv), 0.0, 1.0), max(shininess, 1.0));
    float q_cone = 1.0;
    if (lightType > 1.5) {
        float q_d = length((q_uv - spotXY) * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0));
        float q_rad = tan(radians(spotlightAngle * 0.5)) * lightZ * 0.01;
        q_cone = smoothstep(q_rad, q_rad * (1.0 - spotlightFeather * 0.009), q_d);
    }
    vec3 q_base = useTextureColor > 0.5 ? q_src.rgb : vec3(0.45);
    if (imageLayer_connected) {
        float q_isy = imageLockScaleX > 0.5 ? imageScaleX : imageScaleY;
        vec2 q_iuv = imagePosXY + fx_rot(q_uv - imagePosXY, -imageRotation)
                   * vec2(100.0 / imageScaleX, 100.0 / q_isy);
        vec4 q_img = fx_straight(textureLod(imageLayer, clamp(q_iuv, 0.0, 1.0), 0.0));
        q_base = mix(q_base, q_img.rgb, imageOpacity * 0.01 * q_img.a);
    }
    vec3 q_spec_col = whiteInSpecular > 0.5 ? vec3(1.0) : colorA.rgb;
    vec3 q_lit = q_base * (ambientIntensity
                 + diffuseIntensity * q_diff * colorA.rgb * lightIntensity * 0.01 * q_cone)
               + q_spec_col * q_spec * specularIntensity * lightIntensity * 0.01 * q_cone;
    vec3 q_c = mix(q_res.rgb, q_lit, clamp(0.42 * applyMix * 0.01, 0.0, 1.0));
    float q_a = q_res.a;
    if (sourceAlpha < 0.5) q_a = q_src.a;
    else if (sourceAlpha > 1.5) q_a = 1.0;
    return vec4(max(q_c, vec3(0.0)), clamp(q_a, 0.0, 1.0));
}
""")

SPECS["emboss"] = missing_spec("emboss", "BCC3Emboss", True, 79, [
    O("embossChannel", "Emboss Channel", "enum", None, E("embossChannel", "Emboss Channel",
        ["Alpha", "Luma", "Red", "Green", "Blue", "Pixel Chooser"], 1)),
    O("angleCtrl", "Direction", "deg", None, label="Direction (deg)"),
    O("embossIntensity", "Intensity", "%", 1, F("embossIntensity", "Intensity (%)", 100, 0, 400)),
    O("preBlur", "Pre Blur", "px", 1, F("preBlur", "Pre Blur (px)", 2, 0, 60)),
    O("colorA", "Highlight Color", "color", None, label="Highlight Color"),
    O("colorB", "Shadow Color", "color", None, label="Shadow Color"),
    O("highlightBalance", "Highlight Balance", "%", 1, F("highlightBalance", "Highlight Balance (%)", 0, -100, 100)),
    O("reduceFlicker", "Reduce Flicker", "enum", None, E("reduceFlicker", "Reduce Flicker",
        ["Off", "1-2-1", "2-3-2", "1-1-1"], 0)),
    O("blendMode", "Apply Mode", "enum", None, label="Apply Mode"),
    O("applyMix", "Apply Mix", "%", 1, F("applyMix", "Apply Mix (%)", 100, 0, 100)),
    O("mixSource", "Mix with Original", "x", 1, label="Mix with Original (x)"),
  ], r"""
float v3o_chan(vec2 q_uv) {
    vec4 q_s = fx_straight(fx_src(q_uv));
    int q_ch = int(floor(embossChannel + 0.5));
    if (q_ch == 0) return q_s.a;
    if (q_ch == 2) return q_s.r;
    if (q_ch == 3) return q_s.g;
    if (q_ch == 4) return q_s.b;
    if (q_ch == 5) return smoothstep(threshold, threshold + max(softness, 0.01), fx_luma(q_s.rgb));
    return fx_luma(q_s.rgb);
}
vec4 v3_orig(vec4 q_res, vec2 q_uv, vec2 q_quv) {
    float q_step = max(preBlur, 0.5);
    vec2 q_o = fx_uv(vec2(q_step));
    vec2 q_g = vec2(v3o_chan(q_uv + vec2(q_o.x, 0.0)) - v3o_chan(q_uv - vec2(q_o.x, 0.0)),
                    v3o_chan(q_uv + vec2(0.0, q_o.y)) - v3o_chan(q_uv - vec2(0.0, q_o.y)));
    if (reduceFlicker > 0.5) {
        vec2 q_g2 = vec2(v3o_chan(q_uv + vec2(q_o.x * 2.0, 0.0)) - v3o_chan(q_uv - vec2(q_o.x * 2.0, 0.0)),
                         v3o_chan(q_uv + vec2(0.0, q_o.y * 2.0)) - v3o_chan(q_uv - vec2(0.0, q_o.y * 2.0)));
        float q_w = reduceFlicker < 1.5 ? 0.25 : (reduceFlicker < 2.5 ? 0.3 : 0.34);
        q_g = mix(q_g, q_g2 * 0.5, q_w);
    }
    vec2 q_dir = fx_dir(angleCtrl + radians(lightAngleDeg));
    float q_e = dot(q_g, q_dir) * embossIntensity * 0.01 * heightScale;
    float q_mid = 0.5 + highlightBalance * 0.004;
    vec3 q_emb = mix(colorB.rgb, colorA.rgb, clamp(q_mid + q_e * 2.2, 0.0, 1.0));
    q_emb *= 0.35 + clamp(q_mid + q_e * 2.2, 0.0, 1.0) * 1.1;
    vec3 q_c = mix(q_res.rgb, q_emb, clamp(0.62 * applyMix * 0.01, 0.0, 1.0));
    return vec4(max(q_c, vec3(0.0)), q_res.a);
}
""")

SPECS["lens-correction"] = missing_spec("lens-correction", "BCC Lens Correction", False, 79, [
    O("correction", "Correction", "%", 1, F("correction", "Correction (%)", 0, -200, 200)),
    O("scaleMaster", "Scale Master", "%", 1, F("scaleMaster", "Scale Master (%)", 100, 10, 400)),
    O("lensScaleX", "Scale X", "%", 1, F("lensScaleX", "Scale X (%)", 100, 10, 400)),
    O("lensScaleY", "Scale Y", "%", 1, F("lensScaleY", "Scale Y (%)", 100, 10, 400)),
    O("lensRotation", "Rotation", "deg", 1, A("lensRotation", "Rotation (deg)")),
    O("vertPerspective", "Vertical Perspective", "%", 1, F("vertPerspective", "Vertical Perspective (%)", 0, -100, 100)),
    O("horizPerspective", "Horizontal Perspective", "%", 1, F("horizPerspective", "Horizontal Perspective (%)", 0, -100, 100)),
    O("pan", "Pan", "px", None, P("pan", "Pan", [0.5, 0.5])),
    O("centerPt", "Lens Center", "px", None, label="Lens Center"),
    O("mixSource", "Mix with Original", "x", 1, label="Mix with Original (x)"),
  ], r"""
vec4 v3_orig(vec4 q_res, vec2 q_uv, vec2 q_quv) {
    bool q_warp = abs(correction) > 0.01 || abs(scaleMaster - 100.0) > 0.01
        || abs(lensScaleX - 100.0) > 0.01 || abs(lensScaleY - 100.0) > 0.01
        || abs(lensRotation) > 0.0001 || abs(vertPerspective) > 0.01
        || abs(horizPerspective) > 0.01 || length(pan - vec2(0.5)) > 0.001;
    if (!q_warp) return q_res;
    vec2 q_d = q_quv - centerPt;
    float q_r2 = dot(q_d, q_d) * 2.2;
    q_d *= 1.0 + correction * 0.006 * q_r2;
    q_d *= vec2(10000.0 / (scaleMaster * lensScaleX), 10000.0 / (scaleMaster * lensScaleY));
    q_d = fx_rot(q_d, -lensRotation);
    q_d.x /= 1.0 + vertPerspective * 0.008 * (q_quv.y - 0.5) * 2.0;
    q_d.y /= 1.0 + horizPerspective * 0.008 * (q_quv.x - 0.5) * 2.0;
    vec2 q_suv = centerPt + q_d - (pan - vec2(0.5));
    vec4 q_w = fx_straight(v3_core_main(q_suv));
    q_w.a *= fx_inlayer(q_suv);
    return q_w;
}
""")

SPECS["posterize"] = missing_spec("posterize", "BCC3Posterize", True, 79, [
    O("lockLevelCount", "Lock Level Count", "bool", None, B("lockLevelCount", "Lock Level Count", True)),
    O("redLevels", "Red Levels", "", 1, I("redLevels", "Red Levels", 6, 2, 64)),
    O("greenLevels", "Green Levels", "", 1, I("greenLevels", "Green Levels", 6, 2, 64)),
    O("blueLevels", "Blue Levels", "", 1, I("blueLevels", "Blue Levels", 6, 2, 64)),
    O("lockLevelBias", "Lock Level Bias", "bool", None, B("lockLevelBias", "Lock Level Bias", True)),
    O("redBias", "Red Bias", "%", 1, F("redBias", "Red Bias (%)", 0, -100, 100)),
    O("greenBias", "Green Bias", "%", 1, F("greenBias", "Green Bias (%)", 0, -100, 100)),
    O("blueBias", "Blue Bias", "%", 1, F("blueBias", "Blue Bias (%)", 0, -100, 100)),
    O("lockLevelSoften", "Lock Level Soften", "bool", None, B("lockLevelSoften", "Lock Level Soften", True)),
    O("redSoften", "Red Soften", "%", 1, F("redSoften", "Red Soften (%)", 0, 0, 100)),
    O("greenSoften", "Green Soften", "%", 1, F("greenSoften", "Green Soften (%)", 0, 0, 100)),
    O("blueSoften", "Blue Soften", "%", 1, F("blueSoften", "Blue Soften (%)", 0, 0, 100)),
    O("preBlur", "Pre Blur", "px", 1, F("preBlur", "Pre Blur (px)", 0, 0, 60)),
    O("postBlur", "Post Blur", "px", 1, F("postBlur", "Post Blur (px)", 0, 0, 60)),
    O("redScramble", "Red Scramble", "%", 1, F("redScramble", "Red Scramble (%)", 0, 0, 100)),
    O("greenScramble", "Green Scramble", "%", 1, F("greenScramble", "Green Scramble (%)", 0, 0, 100)),
    O("blueScramble", "Blue Scramble", "%", 1, F("blueScramble", "Blue Scramble (%)", 0, 0, 100)),
    O("maximumScramble", "Maximum Scramble", "%", 1, F("maximumScramble", "Maximum Scramble (%)", 100, 0, 100)),
    O("seed", "Random Seed", "", 1, label="Random Seed"),
    O("mixSource", "Mix with Original", "x", 1, label="Mix with Original (x)"),
  ], r"""
float v3o_post(float q_v, float q_levels, float q_bias, float q_soften,
               float q_scramble, float q_chan) {
    float q_n = max(q_levels - 1.0, 1.0);
    float q_x = clamp(q_v, 0.0, 1.0) + q_bias * 0.002;
    float q_idx = floor(clamp(q_x, 0.0, 0.999) * q_levels);
    float q_frac = fract(clamp(q_x, 0.0, 1.0) * q_levels);
    float q_soft = smoothstep(0.5 - q_soften * 0.005, 0.5 + q_soften * 0.005, q_frac);
    float q_level = clamp((q_idx + mix(step(0.5, q_frac), q_soft, q_soften * 0.01)) / q_n, 0.0, 1.0);
    if (q_scramble > 0.01) {
        float q_h = fx_hash(vec2(q_idx * 3.7 + q_chan * 19.1, seed * 1.3 + q_chan));
        float q_perm = floor(q_h * q_levels) / q_n;
        q_level = mix(q_level, q_perm, clamp(q_scramble * 0.01, 0.0, 1.0)
                      * clamp(maximumScramble * 0.01, 0.0, 1.0));
    }
    return q_level;
}
vec4 v3_orig(vec4 q_res, vec2 q_uv, vec2 q_quv) {
    vec4 q_src = preBlur > 0.05 ? fx_straight(fx_blur_src(q_uv, preBlur, 24))
                                : fx_straight(fx_src(q_uv));
    vec3 q_lv = lockLevelCount > 0.5 ? vec3(redLevels)
                                     : vec3(redLevels, greenLevels, blueLevels);
    vec3 q_bs = lockLevelBias > 0.5 ? vec3(redBias) : vec3(redBias, greenBias, blueBias);
    vec3 q_sf = lockLevelSoften > 0.5 ? vec3(redSoften)
                                      : vec3(redSoften, greenSoften, blueSoften);
    vec3 q_post = vec3(
        v3o_post(q_src.r, q_lv.r, q_bs.r, q_sf.r, redScramble, 0.0),
        v3o_post(q_src.g, q_lv.g, q_bs.g, q_sf.g, greenScramble, 1.0),
        v3o_post(q_src.b, q_lv.b, q_bs.b, q_sf.b, blueScramble, 2.0));
    vec3 q_c = mix(q_res.rgb, q_post, 0.82);
    if (postBlur > 0.05) {
        vec3 q_acc = q_c;
        for (int q_i = 0; q_i < 8; ++q_i) {
            float q_a = float(q_i) * 0.7853981;
            q_acc += fx_straight(v3_core_main(q_quv + fx_uv(vec2(cos(q_a), sin(q_a)) * postBlur))).rgb;
        }
        q_c = mix(q_c, q_acc / 9.0, clamp(postBlur * 0.04, 0.0, 0.8));
    }
    return vec4(max(q_c, vec3(0.0)), q_res.a);
}
""")

SPECS["uprez"] = missing_spec("uprez", "BCC UpRez", False, 79, [
    O("sourceLayer", "Source Layer", "layer", None, L("sourceLayer", "Source Layer")),
    O("sourcePAR", "Source Pixel Aspect Ratio", "enum", None, E("sourcePAR", "Source Pixel Aspect Ratio",
        ["Square", "NTSC DV (0.91)", "PAL DV (1.09)", "HD Anamorphic (1.33)", "DVCPro HD (1.5)"], 0)),
    O("frameSize", "Frame Size", "enum", None, E("frameSize", "Frame Size",
        ["Custom Size", "NTSC DV", "PAL DV", "HD 720p", "HD 1080p", "UHD 4K"], 0)),
    O("resultWidth", "Result Width", "px", 1, I("resultWidth", "Result Width (px)", 0, 0, 7680)),
    O("resultHeight", "Result Height", "px", 1, I("resultHeight", "Result Height (px)", 0, 0, 4320)),
    O("lockAspect", "Lock", "bool", None, B("lockAspect", "Lock Aspect Ratio", True)),
    O("uprezScaleX", "Scale X", "%", 1, F("uprezScaleX", "Scale X (%)", 100, 5, 800)),
    O("uprezScaleY", "Scale Y", "%", 1, F("uprezScaleY", "Scale Y (%)", 100, 5, 800)),
    O("centerPt", "Center", "px", None, label="Center"),
    O("framing", "Framing", "enum", None, E("framing", "Framing",
        ["Fit in Frame (Letterbox)", "Fill Frame (Crop)", "Distort to Fit (Stretch)"], 0)),
    O("method", "Method", "enum", None, E("method", "Method",
        ["Draft", "Fast", "Sharp", "Standard", "Smooth", "Magic Smooth", "Magic Sharp"], 3)),
    O("sharpness", "Sharpness", "%", 1, F("sharpness", "Sharpness (%)", 0, -100, 200)),
    O("mixSource", "Mix with Original", "x", 1, label="Mix with Original (x)"),
  ], r"""
vec4 v3_orig(vec4 q_res, vec2 q_uv, vec2 q_quv) {
    vec2 q_suv = q_quv;
    float q_par = sourcePAR < 0.5 ? 1.0 : (sourcePAR < 1.5 ? 0.91
                : (sourcePAR < 2.5 ? 1.09 : (sourcePAR < 3.5 ? 1.33 : 1.5)));
    q_suv.x = centerPt.x + (q_suv.x - centerPt.x) / q_par;
    float q_sy = lockAspect > 0.5 ? uprezScaleX : uprezScaleY;
    q_suv = centerPt + (q_suv - centerPt) * vec2(100.0 / uprezScaleX, 100.0 / q_sy);
    float q_target_asp = frameSize < 0.5 ? 0.0 : (frameSize < 2.5 ? 1.3333 : 1.7778);
    float q_asp = aurea.region.z / max(aurea.region.w, 1.0);
    float q_bar = 0.0;
    if (q_target_asp > 0.01 && framing < 1.5) {
        float q_ratio = q_asp / q_target_asp;
        if (framing < 0.5) {
            if (q_ratio > 1.0) q_bar = step(0.5 / q_ratio, abs(q_uv.x - 0.5));
            else q_bar = step(0.5 * q_ratio, abs(q_uv.y - 0.5));
            q_suv = centerPt + (q_suv - centerPt) * (q_ratio > 1.0 ? vec2(q_ratio, 1.0) : vec2(1.0, 1.0 / q_ratio));
        } else {
            q_suv = centerPt + (q_suv - centerPt) * (q_ratio > 1.0 ? vec2(1.0, q_ratio) : vec2(1.0 / q_ratio, 1.0));
        }
    }
    if (resultWidth > 0.5 || resultHeight > 0.5) {
        vec2 q_grid = vec2(resultWidth > 0.5 ? resultWidth : aurea.region.z,
                           resultHeight > 0.5 ? resultHeight : aurea.region.w);
        if (lockAspect > 0.5 && resultWidth > 0.5 && resultHeight < 0.5)
            q_grid.y = resultWidth / q_asp;
        q_suv = (floor(q_suv * q_grid) + 0.5) / q_grid;
    }
    bool q_resample = length(q_suv - q_quv) > 0.00001;
    vec4 q_c4 = q_resample ? fx_straight(v3_core_main(q_suv)) : q_res;
    vec3 q_c = q_c4.rgb;
    if (sourceLayer_connected) {
        vec4 q_sl = fx_straight(textureLod(sourceLayer, clamp(q_suv, 0.0, 1.0), 0.0));
        q_c = mix(q_c, q_sl.rgb, 0.55 * q_sl.a);
    }
    int q_m = int(floor(method + 0.5));
    if (q_m != 3 || abs(sharpness) > 0.01) {
        vec3 q_blur = vec3(0.0);
        float q_rad = q_m == 0 ? 0.6 : (q_m == 4 || q_m == 5 ? 3.2 : 1.6);
        for (int q_i = 0; q_i < 8; ++q_i) {
            float q_a = float(q_i) * 0.7853981;
            q_blur += fx_straight(v3_core_main(q_suv + fx_uv(vec2(cos(q_a), sin(q_a)) * q_rad))).rgb;
        }
        q_blur /= 8.0;
        float q_amt = sharpness * 0.01
            + (q_m == 0 ? -0.35 : (q_m == 1 ? 0.15 : (q_m == 2 ? 0.55
            : (q_m == 4 ? -0.3 : (q_m == 5 ? -0.45 : (q_m == 6 ? 0.8 : 0.0))))));
        q_c += (q_c - q_blur) * q_amt;
        if (q_m == 5 || q_m == 6) q_c = v3_sat(q_c, 1.06);
    }
    q_c *= 1.0 - q_bar;
    return vec4(max(q_c, vec3(0.0)), q_c4.a * (1.0 - q_bar));
}
""")

SPECS["blur-dissolve"]["core_edits"].append(
    ("    if (q_m == 2) return fract(q_uv);",
     "    if (q_m == 2) { vec2 q_w = mod(q_uv, vec2(2.0)); return mix(q_w, vec2(2.0) - q_w, step(vec2(1.0), q_w)); }"))
SPECS["ripple"]["core_edits"] = [
    ("float cx_wave(float phase) {", "float cx_wave(float q_phase) {"),
    ("    float phase = distPx / max(wavelength, 2.0) * 6.2831853 - t * waveSpeed * 4.4 + phaseOff;\n"
     "    height = cx_wave(phase) * fall;",
     "    float q_ph = distPx / max(wavelength, 2.0) * 6.2831853 - t * waveSpeed * 4.4 + phaseOff + radians(phase);\n"
     "    height = cx_wave(q_ph) * fall;"),
    ("    if (ws == 1) return pow(0.5 + 0.5 * sin(phase), 2.6) * 2.0 - 1.0;\n"
     "    if (ws == 2) return fract(phase / 6.2831853) * 2.0 - 1.0;\n"
     "    if (ws == 3) return tanh(sin(phase) * 2.4);\n"
     "    return sin(phase);",
     "    if (ws == 1) return pow(0.5 + 0.5 * sin(q_phase), 2.6) * 2.0 - 1.0;\n"
     "    if (ws == 2) return tanh(sin(q_phase) * 2.4);\n"
     "    if (ws == 3) return fract(q_phase / 6.2831853) * 2.0 - 1.0;\n"
     "    if (ws == 4) return sign(sin(q_phase)) * sqrt(abs(sin(q_phase)));\n"
     "    if (ws == 5) return max(sin(q_phase), 0.0) * 2.0 - 0.6;\n"
     "    if (ws == 6) return -sign(sin(q_phase)) * sqrt(abs(sin(q_phase)));\n"
     "    if (ws == 7) return abs(sin(q_phase * 0.5)) * 2.0 - 1.0;\n"
     "    if (ws >= 8) return sin(q_phase + sin(q_phase * 0.37 + float(ws)) * 1.3);\n"
     "    return sin(q_phase);"),
]

GENERIC_REMOVE = ["quality", "autoAnimate", "animSpeed", "animPhase",
                  "finBrightness", "finContrast", "finSaturation", "finHue",
                  "finGamma", "finGlowAmt", "finGlowRadius", "finGlowThresh",
                  "finGrainAmt", "finGrainSize", "finVignette"]
FIN_BLOCK = """    q_c *= 1.0 + finBrightness / 100.0;
    q_c = (q_c - 0.18) * (1.0 + finContrast / 100.0) + 0.18;
    q_c = cx_sat(max(q_c, vec3(0.0)), 1.0 + finSaturation / 100.0);
    if (abs(finHue) > 0.001) q_c = cx_hue(q_c, finHue);
    q_c = pow(max(q_c, vec3(0.0)), vec3(1.0 / max(finGamma, 0.05)));
    if (finGlowAmt > 0.01) {
        vec4 q_b = fx_straight(cx_blur(q_uv, finGlowRadius));
        q_c += fx_bright(vec4(q_b.rgb, 1.0), finGlowThresh / 100.0, 0.25).rgb * (finGlowAmt / 100.0);
    }
    if (finGrainAmt > 0.01) {
        float q_g = cx_grain(q_uv, finGrainSize, floor(cx_time() * 24.0));
        q_c += q_g * (finGrainAmt / 100.0) * 0.25;
    }
    if (abs(finVignette) > 0.01) {
        vec2 q_d = q_uv - 0.5; q_d.x *= aurea.region.z / max(aurea.region.w, 1.0);
        float q_v = smoothstep(0.25, 0.95, length(q_d) * 1.4);
        q_c *= 1.0 - q_v * (finVignette / 100.0);
    }
"""
NEW_MAIN = """
vec4 aurea_main(vec2 uv) {
    vec2 quv = v3_ext_uv(uv);
    vec4 res = fx_straight(v3_core_main(quv));
    res = v3_orig(res, uv, quv);
    res = v3_ext_apply(res, uv);
    return fx_out(res);
}
"""
V3_MARKER = "// ---- v3: original BCC controls + functional extensions ----"

def clamp_preset_value(param, value):
    t = param["type"]
    if t in ("float", "int", "angle") and isinstance(value, (int, float)):
        lo, hi = param.get("min"), param.get("max")
        if lo is not None:
            value = max(lo, value)
        if hi is not None:
            value = min(hi, value)
        if t == "int":
            value = int(round(value))
    elif t == "enum" and isinstance(value, (int, float)):
        value = int(max(0, min(len(param["options"]) - 1, round(value))))
    return value

def transform(slug, spec):
    folder = SRC / spec["dir"]
    manifest = json.loads((folder / "plugin.json").read_text())
    passes = [p["shader"] for p in manifest["passes"]]
    shaders = {name: (folder / name).read_text() for name in passes}
    final = passes[-1]
    if manifest["version"] == "3.0.0" and V3_MARKER in shaders[final]:
        return manifest, shaders, True

    renames = spec.get("renames", {})
    if renames:
        for name in passes:
            text = shaders[name]
            # bug fixes first (degrees fed where radians expected)
            text = text.replace("fx_dir(angleCtrl+s7)", "fx_dir(angleCtrl+radians(lightAngleDeg))")
            text = text.replace("sx_hsvAdj(max(c,vec3(0.0)), s10,",
                                "sx_hsvAdj(max(c,vec3(0.0)), radians(hueShiftDeg),")
            for old in sorted(renames, key=len, reverse=True):
                text = re.sub(rf"\b{old}\b", renames[old], text)
            shaders[name] = text
        for preset in manifest["presets"]:
            preset["set"] = {renames.get(k, k): v for k, v in preset["set"].items()}
        for param in manifest["params"]:
            param["id"] = renames.get(param["id"], param["id"])

    existing = {p["id"]: dict(p) for p in manifest["params"]}
    for pid, label in spec.get("relabels", {}).items():
        if pid in existing:
            existing[pid]["label"] = label

    remove = set(spec.get("remove_extra", []))
    if not spec.get("missing"):
        remove |= {pid for pid in GENERIC_REMOVE if pid in existing}
    text = shaders[final]
    if not spec.get("missing"):
        assert "float cx_time() { return (autoAnimate > 0.5 ? aurea.time.x * animSpeed : 0.0) + animPhase; }" in text, slug
        text = text.replace(
            "float cx_time() { return (autoAnimate > 0.5 ? aurea.time.x * animSpeed : 0.0) + animPhase; }",
            "float cx_time() { return aurea.time.x; }")
        assert "int cx_taps()" in text, slug
        text = re.sub(r"int cx_taps\(\) \{[^}]*\}", "int cx_taps() { return 48; }", text)
        assert FIN_BLOCK in text, slug + " fin block"
        text = text.replace(FIN_BLOCK, "")
    if spec.get("pre_glsl"):
        anchor = "vec4 cx_core(vec2 uv) {"
        assert anchor in text, slug
        text = text.replace(anchor, spec["pre_glsl"] + "\n" + anchor, 1)
    for old, new in spec.get("core_edits", []):
        assert old in text, f"{slug} core edit missing: {old[:80]!r}"
        text = text.replace(old, new, 1)
    assert "vec4 aurea_main(vec2 uv)" in text, slug
    text = text.replace("vec4 aurea_main(vec2 uv)", "vec4 v3_core_main(vec2 uv)", 1)

    original_params = []
    for entry in spec["original"]:
        pid = entry["id"]
        if entry["param"] is not None:
            param = dict(entry["param"])
        else:
            assert pid in existing, f"{slug}: original param {pid} not found"
            param = dict(existing[pid])
            if entry["label"]:
                param["label"] = entry["label"]
            if entry["options"]:
                param["options"] = entry["options"]
            if entry["default"] is not None:
                param["default"] = entry["default"]
            if entry["min"] is not None:
                param["min"] = entry["min"]
            if entry["max"] is not None:
                param["max"] = entry["max"]
        original_params.append(param)
    original_ids = [p["id"] for p in original_params]
    assert len(set(original_ids)) == len(original_ids), slug + " dup original"

    kept = [dict(existing[pid]) for pid in (p["id"] for p in manifest["params"])
            if pid not in original_ids and pid not in remove]
    ext = ext_params(spec["ext"])
    params = original_params + kept + ext
    assert 80 <= len(params) <= 160, f"{slug}: {len(params)} params"
    ids = [p["id"] for p in params]
    assert len(set(ids)) == len(ids), slug + " dup ids"

    included_ext = {p["id"] for p in ext}
    text += "\n" + V3_MARKER + "\n" + ext_defines(included_ext) + EXT_GLSL + spec["orig_glsl"] + NEW_MAIN
    shaders[final] = text

    by_id = {p["id"]: p for p in params}
    defaults = {p["id"]: p["default"] for p in params if p["type"] != "layerImage"}
    presets = []
    for preset in manifest["presets"]:
        new_set = {}
        for k, v in preset["set"].items():
            if k in by_id and by_id[k]["type"] != "layerImage":
                new_set[k] = clamp_preset_value(by_id[k], v)
        presets.append({"id": preset["id"], "name": preset["name"], "set": new_set})
    assert len(presets) == 14, slug
    presets[0]["set"] = dict(defaults)
    seen = {}
    tweaks = [("x3PulseAmt", 18), ("x3GlowAmt", 22), ("x3SharpenAmt", 30),
              ("x3Vibrance", 24), ("x3DitherAmt", 40), ("x3MatteThresh", 35)]
    for i, preset in enumerate(presets):
        if not preset["set"]:
            preset["set"] = dict(defaults)
        key = json.dumps(preset["set"], sort_keys=True)
        if key in seen and i > 0:
            for tid, tval in tweaks:
                if tid in by_id:
                    preset["set"][tid] = tval + i
                    break
            key = json.dumps(preset["set"], sort_keys=True)
        assert key not in seen, f"{slug}: duplicate preset {preset['name']}"
        seen[key] = preset["name"]

    manifest["params"] = params
    manifest["presets"] = presets
    manifest["version"] = "3.0.0"
    return manifest, shaders, False

def verify(slug, spec, manifest, shaders):
    params = manifest["params"]
    assert manifest["version"] == "3.0.0"
    assert 80 <= len(params) <= 160, f"{slug} count {len(params)}"
    ids = [p["id"] for p in params]
    assert len(set(ids)) == len(ids)
    original_ids = [e["id"] for e in spec["original"]]
    assert ids[:len(original_ids)] == original_ids, slug + " original prefix"
    by_id = {p["id"]: p for p in params}
    all_glsl = "\n".join(shaders.values())
    for p in params:
        assert len(p["id"]) <= 32 and len(p["label"]) <= 48, (slug, p)
        if "visible_if" in p:
            tgt = p["visible_if"]["param"]
            assert tgt in by_id and by_id[tgt]["type"] == "bool", (slug, p["id"])
            assert p["visible_if"]["equals"] is True
        used = re.search(rf"\b{re.escape(p['id'])}\b", all_glsl) or \
            re.search(rf"\b{re.escape(p['id'])}_connected\b", all_glsl)
        assert used, f"{slug}: param {p['id']} unused in GLSL"
    defaults = {p["id"]: p["default"] for p in params if p["type"] != "layerImage"}
    assert len(manifest["presets"]) == 14
    keys = set()
    for i, preset in enumerate(manifest["presets"]):
        assert preset["set"], f"{slug} empty preset"
        for k, v in preset["set"].items():
            assert k in by_id, (slug, k)
            p = by_id[k]
            if p["type"] in ("float", "int", "angle") and isinstance(v, (int, float)):
                if "min" in p:
                    assert v >= p["min"] - 1e-9, (slug, preset["name"], k, v)
                if "max" in p:
                    assert v <= p["max"] + 1e-9, (slug, preset["name"], k, v)
            if p["type"] == "enum":
                assert 0 <= v < len(p["options"]), (slug, preset["name"], k, v)
        keys.add(json.dumps(preset["set"], sort_keys=True))
    assert len(keys) == 14, slug + " presets not distinct"
    assert manifest["presets"][0]["set"] == defaults, slug + " Default preset"

def main():
    mapping = []
    for slug, spec in SPECS.items():
        manifest, shaders, skipped = transform(slug, spec)
        verify(slug, spec, manifest, shaders)
        folder = SRC / spec["dir"]
        if not skipped:
            (folder / "plugin.json").write_text(json.dumps(manifest, indent=1) + "\n")
            for name, text in shaders.items():
                (folder / name).write_text(text)
        n_orig = len(spec["original"])
        print(f"{slug}: {len(manifest['params'])} params "
              f"({n_orig} original, {spec['ext']} ext)"
              f"{' [already v3, verified]' if skipped else ''}")
        mapping.append({
            "pluginId": manifest["id"], "slug": slug,
            "aeMatchName": spec["ae"], "matchNameVerified": spec["verified"],
            "params": [{"id": e["id"], "aeMatchName": e["aeLabel"],
                        "aeLabel": e["aeLabel"], "unit": e["unit"],
                        "scale": e["scale"]} for e in spec["original"]],
        })
    out = ROOT / "docs" / "aep" / "continuum_g1.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(mapping, indent=1) + "\n")
    print(f"wrote {out} ({len(mapping)} plugins)")

if __name__ == "__main__":
    main()
