"""Text effects: TextEvo 2, TextFlex and Text Animator Suite (per character / word / line animators), Karton
(dynamic text box that grows with a typewriter reveal, with cursor), Type (highlight, underline, strikethrough and
outline decorations per word or line with wipes, plus a blinking cursor) and Textlab Pro Color (per character,
word or line colouring).

AUREA scripts can not reach the text engine's animators or glyph layout, so all of these read the rendered text
from its alpha with the PX segmentation engine (px_text.seg_passes: lines, words and characters, with their
rectangles and indices) and draw on the GPU. The three animators share the Text Delay renderer (per character
pivot, tile binned drawing, blur, true motion blur from the unit's own motion) with their own timing pass:

  timing    Auto (layer time: in start and duration, out start and duration, no keyframes) or Manual (In / Out
            progress, keyframeable); a sequence over the whole duration with unit overlap, or per unit duration
            and delay (TextFlex)
  order     forward, backward, centre out, edges in (centre inward), random with seed
  easing    linear, ease out, ease in out, back, elastic, bounce, step (typewriter) and a damped spring overshoot
            with amount and bounces
  out       the same from-state (inverted, as TextEvo's Alt click) or mirrored (exits the other way)

Text Animator Suite adds per unit random ranges, continuous wave and wiggle, and a range selector.
"""
from lib import F, I, A, PT, C, B, E, LI, vis
from px_common import G, PX, fx
from px_text import (SEG, SG_LOOK, EASE, EASES, TD_XF, TD_G, TD_COMMON, TD_FINAL, td_bin, seg_passes, seg_params,
                     TD_N)

EFFECTS = []

# Text Delay's common block without its keyframe history (which reads Text Delay's own parameters)
TA_BASE = SEG + EASE + f"""
const float TD_N = {float(TD_N)};
const int TD_BW = 256;
""" + r"""
ivec2 td_lut(int q_i, int q_rows, int q_k) { return ivec2(q_i % TD_BW, (q_i / TD_BW) * q_rows + q_k); }
"""


def _swap(src, prelude):
    assert src.startswith(TD_COMMON)
    return TA_BASE + prelude + src[len(TD_COMMON):]


TA_T = SG_LOOK + TD_XF + r"""
float ta_key(float q_n, float q_N) {
    float q_t = q_N > 1.0 ? q_n / (q_N - 1.0) : 0.0;
    int q_o = int(order + 0.5);
    if (q_o == 1) q_t = 1.0 - q_t;
    else if (q_o == 2) q_t = abs(q_t - 0.5) * 2.0;
    else if (q_o == 3) q_t = 1.0 - abs(q_t - 0.5) * 2.0;
    else if (q_o == 4) q_t = q_hash3(vec3(q_n, 5.0, orderSeed)).x;
    return q_t;
}
// eases 0..5 as Text Delay, 6 step (typewriter), 7 damped spring overshoot
float ta_ease(float q_t, int q_m) {
    if (q_m == 6) return q_t >= 1e-4 ? 1.0 : 0.0;
    if (q_m == 7) {
        q_t = clamp(q_t, 0.0, 1.0);
        float q_b = max(bounces, 0.25), q_d = 2.0 + 10.0 * (1.0 - clamp(overshoot * 0.01, 0.0, 1.0));
        float q_s = 1.0 - exp(-q_d * q_t) * cos(6.2831853 * q_b * q_t) * (1.0 - q_t * q_t * q_t);
        return mix(q_s, 1.0, smoothstep(0.85, 1.0, q_t));
    }
    return px_ease(q_t, q_m);
}
// in / out weights toward the from-states at layer time q_tt (manual mode: progress offset q_dp)
vec2 ta_weights(float q_key, float q_N, float q_tt, float q_dp) {
    float q_pin, q_pout = 0.0;
    float q_d = clamp(unitDuration * 0.01, 0.01, 1.0);
    if (int(timing + 0.5) == 0) {
        float q_fps = max(aurea.time.z, 1.0);
        float q_st, q_len, q_so;
        if (int(staggerBy + 0.5) == 0) { q_st = q_key * inDuration * (1.0 - q_d); q_len = max(inDuration * q_d, 1e-4); q_so = q_key * outDuration * (1.0 - q_d); }
        else { q_st = q_key * max(q_N - 1.0, 0.0) * unitDelay / q_fps; q_len = max(unitLength, 1e-4); q_so = q_st; }
        q_pin = (q_tt - inStart - q_st) / q_len;
        float q_olen = int(staggerBy + 0.5) == 0 ? max(outDuration * q_d, 1e-4) : q_len;
        if (outOn > 0.5) q_pout = (q_tt - outStart - q_so) / q_olen;
    } else {
        q_pin = (inProgress * 0.01 - q_dp - q_key * (1.0 - q_d)) / q_d;
        if (outOn > 0.5) q_pout = (outProgress * 0.01 - q_dp - q_key * (1.0 - q_d)) / q_d;
    }
    float q_ein = ta_ease(q_pin, int(easeIn + 0.5));
    float q_eout = outOn > 0.5 ? ta_ease(q_pout, int(easeOut + 0.5)) : 0.0;
    if (q_pout <= 0.0) q_eout = 0.0;
    return vec2(1.0 - q_ein, q_eout);
}
// per unit transform at layer time q_tt
void ta_state(float q_n, float q_N, float q_key, float q_tt, float q_dp, out vec4 q_a, out vec4 q_b, out vec4 q_c) {
    vec2 q_w = ta_weights(q_key, q_N, q_tt, q_dp);
    vec4 q_ra = vec4(0.0, 0.0, 100.0, 0.0), q_rb = vec4(100.0, 0.0, 0.0, 0.0), q_rc = vec4(100.0, 100.0, 0.0, 0.0);
    vec3 q_h = q_hash3(vec3(q_n, 17.0, orderSeed + 3.0)) * 2.0 - 1.0;
    vec3 q_h2 = q_hash3(vec3(q_n, 29.0, orderSeed + 7.0)) * 2.0 - 1.0;
    vec4 q_fa = vec4(positionX + q_h.x * randPositionX, positionY + q_h.y * randPositionY, scale * (1.0 + q_h.z * randScale * 0.01), rotation + q_h2.x * randRotation);
    vec4 q_fb = vec4(opacity, skew, blur + abs(q_h2.y) * randBlur, tracking);
    vec4 q_fc = vec4(scaleX, scaleY, colorAmount, hueShift + q_h2.z * randHue);
    float q_m = outMirror > 0.5 ? -1.0 : 1.0;
    vec4 q_oa = vec4(q_fa.xy * q_m, q_fa.z, q_fa.w * q_m);
    q_a = q_ra + (q_fa - q_ra) * q_w.x + (q_oa - q_ra) * q_w.y;
    q_b = q_rb + (q_fb - q_rb) * q_w.x + (q_fb - q_rb) * q_w.y;
    q_c = q_rc + (q_fc - q_rc) * q_w.x + (q_fc - q_rc) * q_w.y;
    // continuous motion: a wave travelling through the units and a per unit wiggle
    if (waveAmount > 0.0) {
        // spread: 50 % = one full wave across the text
        float q_s = sin(6.2831853 * (waveFrequency * q_tt - q_key * waveSpread * 0.02));
        float q_k = waveAmount * 0.01;
        q_a.y += q_s * waveY * q_k; q_a.w += q_s * waveRotation * q_k; q_a.z += q_s * waveScale * q_k; q_b.x = clamp(q_b.x - (0.5 - 0.5 * q_s) * waveOpacity * q_k, 0.0, 100.0);
    }
    if (wiggleAmount > 0.0) {
        float q_k = wiggleAmount * 0.01, q_f = wiggleFrequency * q_tt;
        q_a.x += q_noise(vec3(q_f, q_n * 7.13, 1.0 + orderSeed)) * wiggleX * q_k;
        q_a.y += q_noise(vec3(q_f, q_n * 7.13, 9.0 + orderSeed)) * wiggleY * q_k;
        q_a.w += q_noise(vec3(q_f, q_n * 7.13, 17.0 + orderSeed)) * wiggleRotation * q_k;
    }
}
vec4 aurea_main(vec2 uv) {
    ivec2 q_cc = ivec2(gl_FragCoord.xy);
    int q_k = q_cc.y % 4;
    int q_i = (q_cc.y / 4) * TD_BW + q_cc.x;
    if (q_cc.x >= TD_BW) return vec4(0.0);
    vec4 q_tot = texelFetch(sgO, ivec2(1, 0), 0);
    if (float(q_i) >= q_tot.y) return vec4(0.0);
    vec4 q_g = texelFetch(tdG, td_lut(q_i, 2, 0), 0);
    vec4 q_in = texelFetch(tdG, td_lut(q_i, 2, 1), 0);
    if (q_g.x < 0.0) return vec4(0.0);
    int q_um = int(animateBy + 0.5);
    float q_n = q_um == 0 ? float(q_i) : (q_um == 1 ? q_in.y : q_in.x);
    float q_N = q_um == 0 ? q_tot.y : (q_um == 1 ? q_tot.z : q_tot.x);
    float q_key = ta_key(q_n, q_N);
    float q_rn = q_N > 1.0 ? q_n / (q_N - 1.0) : 0.0;
    bool q_act = q_rn >= rangeStart * 0.01 - 1e-4 && q_rn <= rangeEnd * 0.01 + 1e-4;
    float q_tt = aurea.time.x, q_dt = 1.0 / max(aurea.time.z, 1.0);
    vec4 q_a, q_b, q_c, q_a1, q_b1, q_c1;
    ta_state(q_n, q_N, q_key, q_tt, 0.0, q_a, q_b, q_c);
    ta_state(q_n, q_N, q_key, q_tt - q_dt, 0.02, q_a1, q_b1, q_c1);
    if (!q_act) {
        q_a = vec4(0.0, 0.0, 100.0, 0.0); q_b = vec4(100.0, 0.0, 0.0, 0.0); q_c = vec4(100.0, 100.0, 0.0, 0.0);
        q_a1 = q_a; q_b1 = q_b; q_c1 = q_c;
    }
    float q_tr = (q_in.z - 0.5 * (q_in.w - 1.0)) * q_b.w, q_tr1 = (q_in.z - 0.5 * (q_in.w - 1.0)) * q_b1.w;
    vec4 q_rc = sg_rect(q_g.x, q_g.y, q_g.z, q_g.w);
    int q_an = int(anchor + 0.5);
    vec2 q_ctr = vec2(0.5 * (q_rc.x + q_rc.z), q_an == 0 ? 0.5 * (q_rc.y + q_rc.w) : (q_an == 1 ? q_rc.w : q_rc.y));
    if (q_k == 0) return vec4(q_a.xy + vec2(q_tr, 0.0), q_a.zw);
    if (q_k == 1) return q_b;
    if (q_k == 2) return q_c;
    TdX q_x0 = td_make(vec4(q_a.xy + vec2(q_tr, 0.0), q_a.zw), q_b, q_c, q_ctr);
    TdX q_x1 = td_make(vec4(q_a1.xy + vec2(q_tr1, 0.0), q_a1.zw), q_b1, q_c1, q_ctr);
    vec2 q_v = td_fwd(q_x0, q_rc.xy) - td_fwd(q_x1, q_rc.xy);
    vec2 q_v2 = td_fwd(q_x0, q_rc.zw) - td_fwd(q_x1, q_rc.zw);
    if (dot(q_v2, q_v2) > dot(q_v, q_v)) q_v = q_v2;
    return vec4(q_ctr, q_v);
}
"""

TA_EASES = EASES + ["Step (Typewriter)", "Overshoot (Spring)"]
ORDERS = ["Forward", "Backward", "Center Outward", "Center Inward (edges in)", "Random"]

# every parameter the shared passes read, with the value used when a tool does not expose it
TA_DEFAULTS = dict(
    animateBy=0, order=0, orderSeed=1, timing=0, staggerBy=0, inStart=0, inDuration=1.5, unitDuration=30,
    unitDelay=2, unitLength=0.5, inProgress=100, outOn=0, outStart=4, outDuration=1.0, outProgress=0, easeIn=1,
    easeOut=1, overshoot=50, bounces=1.5, positionX=0, positionY=0, scale=100, scaleX=100, scaleY=100, rotation=0,
    skew=0, opacity=0, blur=0, tracking=0, colorAmount=0, hueShift=0, outMirror=0, randPositionX=0,
    randPositionY=0, randScale=0, randRotation=0, randBlur=0, randHue=0, waveAmount=0, waveFrequency=1,
    waveSpread=50, waveY=0, waveRotation=0, waveScale=0, waveOpacity=0, wiggleAmount=0, wiggleFrequency=2,
    wiggleX=0, wiggleY=0, wiggleRotation=0, rangeStart=0, rangeEnd=100, anchor=0, motionBlur=0, shutter=100,
    mbSamples=8, stackOrder=0)


def _glsl_val(v):
    if isinstance(v, str):
        return v
    return f"{float(v):.6f}"


def ta_effect(slug, name, orig, desc, params, presets, macros=None):
    have = {p["id"] for p in params}
    pre = ["// values this tool does not expose"]
    for k, v in TA_DEFAULTS.items():
        if k not in have:
            pre.append(f"#define {k} {_glsl_val((macros or {}).get(k, v))}")
    for k, v in (macros or {}).items():
        if k not in have and k not in TA_DEFAULTS:
            pre.append(f"#define {k} {v}")
    if "tintColor" not in have:
        pre.append("#define tintColor vec4(1.0, 0.25, 0.4, 1.0)")
    prelude = "\n".join(pre) + "\n"
    g = G()
    seg_passes(g)
    g.add(_swap(TD_G, prelude), "tdG", 0.25, ["sgL", "sgK", "sgO"])
    g.add(TA_BASE + prelude + TA_T, "tdT", 0.25, ["sgL", "sgO", "tdG"])
    g.add(_swap(td_bin(0), prelude), "tdB1", 0.125, ["sgL", "sgO", "tdG", "tdT"])
    g.add(_swap(td_bin(4), prelude), "tdB2", 0.125, ["sgL", "sgO", "tdG", "tdT"])
    g.final(_swap(TD_FINAL, prelude), ["sgL", "sgO", "tdG", "tdT", "tdB1", "tdB2"])
    return fx(slug, name, orig, "Text", desc, params + seg_params(), g.passes, presets=presets, margin=400)


def _timing_params(per_unit=False, sequence=True):
    ps = [E("timing", "Timing", ["Auto (layer time)", "Manual (progress)"], 0)]
    if sequence and per_unit:
        ps.append(E("staggerBy", "Stagger", ["Whole Duration + Overlap", "Per Unit Duration + Delay"], 1))
    ps += [vis(F("inStart", "In Start (s, layer time)", 0, -3600, 3600), "timing", 0)]
    if sequence:
        ps += [vis(F("inDuration", "In Duration (s)", 1.5, 0.01, 600), "timing", 0),
               F("unitDuration", "Unit Overlap / Duration (%)", 30, 1, 100)]
    if per_unit:
        ps += [vis(F("unitLength", "Unit Duration (s)", 0.5, 0.01, 60), "timing", 0),
               vis(F("unitDelay", "Delay Per Unit (frames)", 2, 0, 120), "timing", 0)]
    ps += [vis(F("inProgress", "In Progress (%)", 100, 0, 100), "timing", 1),
           B("outOn", "Animate Out", False),
           vis(F("outStart", "Out Start (s, layer time)", 4, -3600, 3600), "timing", 0)]
    if sequence:
        ps.append(vis(F("outDuration", "Out Duration (s)", 1.0, 0.01, 600), "timing", 0))
    ps += [vis(F("outProgress", "Out Progress (%)", 0, 0, 100), "timing", 1)]
    return ps


def _from_params(full=True):
    ps = [F("positionX", "Position X", 0, -4000, 4000), F("positionY", "Position Y", 0, -4000, 4000),
          F("scale", "Scale", 100, 0, 2000)]
    if full:
        ps += [F("scaleX", "Scale Width", 100, -1000, 1000), F("scaleY", "Scale Height", 100, -1000, 1000)]
    ps += [A("rotation", "Rotation", 0, -3600, 3600)]
    if full:
        ps += [A("skew", "Skew", 0, -80, 80)]
    ps += [F("opacity", "Opacity", 0, 0, 100), F("blur", "Blur", 0, 0, 200)]
    if full:
        ps += [F("tracking", "Tracking", 0, -500, 500), F("colorAmount", "Tint Amount", 0, 0, 100),
               C("tintColor", "Tint Color", "#FF3B6B"), A("hueShift", "Hue Shift", 0, -360, 360)]
    return ps


def _render_params():
    return [E("anchor", "Unit Anchor", ["Center", "Bottom", "Top"], 0),
            B("motionBlur", "Motion Blur", True),
            vis(F("shutter", "Shutter (%)", 100, 0, 400), "motionBlur", True),
            vis(F("mbSamples", "Motion Blur Samples", 8, 2, 16), "motionBlur", True),
            B("stackOrder", "Later Units Behind", False)]


# --------------------------------------------------------------------------------------------------- TextEvo 2
TE_PRESETS = [
    ("Fade Up", dict(positionY=60, opacity=0, easeIn=1)),
    ("Drop Down", dict(positionY=-140, opacity=0, easeIn=5, unitDuration=40)),
    ("Pop In", dict(scale=0, opacity=0, easeIn=3)),
    ("Typewriter", dict(opacity=0, easeIn=6, unitDuration=5, inDuration=2.0)),
    ("Blur In", dict(blur=30, opacity=0, scale=130, easeIn=1, unitDuration=45)),
    ("Slide From Left", dict(positionX=-220, opacity=0, easeIn=1, motionBlur=True)),
    ("Rotate In", dict(rotation=-90, opacity=0, anchor=1, easeIn=3)),
    ("Flip Up", dict(scaleY=-100, opacity=0, anchor=1, easeIn=1)),
    ("Zoom Out Of Screen", dict(scale=600, opacity=0, blur=12, easeIn=1, unitDuration=50)),
    ("Skew Slide", dict(positionX=160, skew=-40, opacity=0, easeIn=1)),
    ("Tracking In", dict(tracking=80, opacity=0, easeIn=2, unitDuration=100)),
    ("Spin Random", dict(rotation=360, scale=20, opacity=0, order=4, easeIn=1, unitDuration=45)),
    ("Center Burst", dict(scale=0, positionY=-40, opacity=0, order=2, easeIn=3)),
    ("Word By Word", dict(animateBy=1, positionY=40, opacity=0, easeIn=1, unitDuration=50)),
    ("Line Reveal", dict(animateBy=2, positionY=80, opacity=0, easeIn=1, unitDuration=60, blur=6)),
    ("Elastic Rise", dict(positionY=120, opacity=0, easeIn=4, unitDuration=50)),
    ("Color Wave", dict(colorAmount=100, positionY=-30, opacity=100, easeIn=2, unitDuration=40)),
    ("In And Out (inverted)", dict(positionY=60, opacity=0, outOn=True, easeIn=1, easeOut=2)),
    ("Out Mirrored", dict(positionX=-160, opacity=0, outOn=True, outMirror=True, easeIn=1, easeOut=2)),
    ("Spring Scale", dict(scale=0, easeIn=7, overshoot=70, bounces=2, unitDuration=50)),
]


def textevo2():
    params = [E("animateBy", "Animate By", ["Characters", "Words", "Lines"], 0),
              E("order", "Order", ORDERS, 0), vis(F("orderSeed", "Random Seed", 1, 0, 10000), "order", 4)]
    params += _timing_params(per_unit=False)
    params += [E("easeIn", "In Easing", TA_EASES, 1), E("easeOut", "Out Easing", TA_EASES, 1),
               F("overshoot", "Overshoot (%)", 50, 0, 100), F("bounces", "Bounces", 1.5, 0.25, 8),
               B("outMirror", "Out Mirrored", False)]
    params += _from_params(full=True) + _render_params()
    presets = [{"name": n, "set": v} for n, v in TE_PRESETS]
    return ta_effect("textevo-2", "TextEvo 2", "TextEvo 2",
                     "Per character, word or line text animation without keyframes: from-state (position, scale,"
                     " width / height, rotation, skew, opacity, blur, tracking, tint, hue) animated in by layer time"
                     " or by keyframeable progress, out with the same state inverted or mirrored, orders forward,"
                     " backward, centre out, edges in, random, eight eases including typewriter step and spring"
                     " overshoot, unit anchor, motion blur. 20 presets.",
                     params, presets)


EFFECTS.append(textevo2())

# --------------------------------------------------------------------------------------------------- TextFlex
TF_PRESETS = [
    ("Overshoot Up", dict(style=0, positionY=80, opacity=0)),
    ("Overshoot Scale", dict(style=0, scale=0)),
    ("Overshoot Rotate", dict(style=0, rotation=-60, opacity=0, anchor=1)),
    ("Ease Fade Up", dict(style=1, positionY=50, opacity=0)),
    ("Ease Slide Left", dict(style=1, positionX=150, opacity=0)),
    ("Ease Blur", dict(style=1, blur=25, opacity=0, scale=120)),
    ("Center Outward Pop", dict(style=0, scale=0, order=2)),
    ("Center Inward Drop", dict(style=0, positionY=-100, opacity=0, order=3)),
    ("Random Scatter", dict(style=1, positionY=-60, rotation=45, opacity=0, order=4)),
    ("Words Overshoot", dict(style=0, animateBy=1, positionY=60, opacity=0, unitDelay=5)),
    ("Lines Ease", dict(style=1, animateBy=2, positionY=70, opacity=0, unitDelay=8, unitLength=0.7)),
    ("Bouncy Letters", dict(style=0, positionY=-120, overshoot=90, bounces=3, unitLength=0.8)),
]


def textflex():
    params = [E("animateBy", "Animate By", ["Characters", "Words", "Lines"], 0),
              E("style", "Style", ["Overshoot", "Ease"], 0),
              E("order", "Direction", ORDERS, 0), vis(F("orderSeed", "Random Seed", 1, 0, 10000), "order", 4)]
    params += _timing_params(per_unit=True, sequence=False)
    params += [vis(F("overshoot", "Overshoot (%)", 55, 0, 100), "style", 0),
               vis(F("bounces", "Bounces", 1.5, 0.25, 8), "style", 0),
               B("outMirror", "Out Mirrored", False)]
    params += _from_params(full=False) + _render_params()
    presets = [{"name": n, "set": v} for n, v in TF_PRESETS]
    macros = {"staggerBy": "1.0", "easeIn": "(style < 0.5 ? 7.0 : 2.0)", "easeOut": "(style < 0.5 ? 3.0 : 2.0)",
              "inDuration": "1.0", "outDuration": "1.0", "unitDuration": "30.0"}
    return ta_effect("textflex", "TextFlex", "TextFlex",
                     "Character, word or line animation by duration and delay per unit: Overshoot (damped spring"
                     " with amount and bounces) or Ease style, directions forward, backward, centre outward, centre"
                     " inward and random, position, scale, rotation, opacity and blur from-states, automatic in and"
                     " out by layer time or keyframeable progress, motion blur. 12 presets.",
                     params, presets, macros)


EFFECTS.append(textflex())

# --------------------------------------------------------------------------------------------- Text Animator Suite
TS_PRESETS = [
    ("Random Scatter In", dict(randPositionX=300, randPositionY=200, randRotation=180, randScale=80, opacity=0, order=4)),
    ("Wave Loop", dict(opacity=100, waveAmount=100, waveY=30, waveFrequency=1, waveSpread=60)),
    ("Jelly Wave", dict(opacity=100, waveAmount=100, waveScale=25, waveRotation=8, waveFrequency=1.5)),
    ("Wiggle Letters", dict(opacity=100, wiggleAmount=100, wiggleX=6, wiggleY=6, wiggleRotation=8)),
    ("Glitch In", dict(randPositionX=80, randHue=180, opacity=0, easeIn=6, unitDuration=8, order=4, colorAmount=0)),
    ("Swirl In", dict(rotation=720, scale=0, randPositionX=100, randPositionY=100, opacity=0, easeIn=1)),
    ("Rain Down", dict(positionY=-500, randPositionY=200, opacity=0, easeIn=5, order=4)),
    ("Breathing", dict(opacity=100, waveAmount=100, waveScale=12, waveOpacity=40, waveFrequency=0.5, waveSpread=0)),
    ("Typewriter Tint", dict(opacity=0, easeIn=6, unitDuration=4, colorAmount=100)),
    ("Range Highlight", dict(opacity=100, colorAmount=100, rangeStart=40, rangeEnd=70, positionY=-20)),
    ("Blur Random", dict(randBlur=40, opacity=0, order=4, easeIn=1, unitDuration=50)),
    ("Neon Flicker", dict(opacity=0, easeIn=6, order=4, unitDuration=3, inDuration=1.2, randHue=40)),
]


def text_animator_suite():
    params = [E("animateBy", "Animate By", ["Characters", "Words", "Lines"], 0),
              E("order", "Order", ORDERS, 0), F("orderSeed", "Random Seed", 1, 0, 10000)]
    params += _timing_params(per_unit=True)
    params += [E("easeIn", "In Easing", TA_EASES, 1), E("easeOut", "Out Easing", TA_EASES, 1),
               F("overshoot", "Overshoot (%)", 50, 0, 100), F("bounces", "Bounces", 1.5, 0.25, 8),
               B("outMirror", "Out Mirrored", False)]
    params += _from_params(full=True)
    params += [F("randPositionX", "Random Position X", 0, 0, 4000), F("randPositionY", "Random Position Y", 0, 0, 4000),
               F("randScale", "Random Scale (%)", 0, 0, 100), A("randRotation", "Random Rotation", 0, 0, 3600),
               F("randBlur", "Random Blur", 0, 0, 200), A("randHue", "Random Hue", 0, 0, 360),
               F("waveAmount", "Wave Amount (%)", 0, 0, 400), F("waveFrequency", "Wave Frequency (Hz)", 1, 0, 30),
               F("waveSpread", "Wave Spread (%)", 50, 0, 400), F("waveY", "Wave Position Y", 0, -1000, 1000),
               A("waveRotation", "Wave Rotation", 0, -360, 360), F("waveScale", "Wave Scale", 0, -500, 500),
               F("waveOpacity", "Wave Opacity", 0, 0, 100),
               F("wiggleAmount", "Wiggle Amount (%)", 0, 0, 400), F("wiggleFrequency", "Wiggle Frequency (Hz)", 2, 0, 30),
               F("wiggleX", "Wiggle X", 0, 0, 1000), F("wiggleY", "Wiggle Y", 0, 0, 1000), A("wiggleRotation", "Wiggle Rotation", 0, 0, 360),
               F("rangeStart", "Range Start (%)", 0, 0, 100), F("rangeEnd", "Range End (%)", 100, 0, 100)]
    params += _render_params()
    presets = [{"name": n, "set": v} for n, v in TS_PRESETS]
    return ta_effect("text-animator-suite", "Text Animator Suite", "Text Animator Suite",
                     "Full text animator: everything of the in / out animators (characters, words or lines, orders,"
                     " eight eases, automatic or manual timing, sequence or per unit stagger, inverted or mirrored"
                     " out) plus per unit random ranges (position, scale, rotation, blur, hue), a continuous wave"
                     " travelling through the units (position, rotation, scale, opacity), per unit wiggle and a"
                     " range selector. The panel of the same name generates random animations.",
                     params, presets)


EFFECTS.append(text_animator_suite())

# ======================================================================================================= Karton
# per line table (x = line index, up to 64): row 0 = union of the revealed characters (layer px x0 y0 x1 y1),
# row 1 = (revealed characters in the line, characters in the line, first character index, any revealed);
# row 2 = full rectangle of the line (layer px)
KB_REVEAL = r"""
float kb_count() {
    vec4 q_tot = texelFetch(sgO, ivec2(1, 0), 0);
    float q_N = q_tot.y;
    if (int(revealMode + 0.5) == 0) return q_N;
    if (int(revealMode + 0.5) == 1) return q_N * clamp(reveal * 0.01, 0.0, 1.0);
    return clamp((aurea.time.x - typeStart) * typeSpeed, 0.0, q_N);
}
"""

KB_L = TA_BASE + SG_LOOK + KB_REVEAL + r"""
vec4 aurea_main(vec2 uv) {
    ivec2 q_c = ivec2(gl_FragCoord.xy);
    if (q_c.x >= 64 || q_c.y > 2) return vec4(0.0);
    vec4 q_tot = texelFetch(sgO, ivec2(1, 0), 0);
    int q_N = int(q_tot.y);
    float q_R = kb_count();
    vec4 q_u = vec4(1e9, 1e9, -1e9, -1e9), q_full = vec4(1e9, 1e9, -1e9, -1e9);
    float q_rev = 0.0, q_cnt = 0.0, q_first = -1.0;
    for (int q_i = 0; q_i < 1024; ++q_i) {
        if (q_i >= q_N) break;
        vec4 q_in = texelFetch(tdG, td_lut(q_i, 2, 1), 0);
        if (int(q_in.x + 0.5) != q_c.x) continue;
        vec4 q_g = texelFetch(tdG, td_lut(q_i, 2, 0), 0);
        if (q_g.x < 0.0) continue;
        vec4 q_r = sg_rect(q_g.x, q_g.y, q_g.z, q_g.w);
        if (q_first < 0.0) q_first = float(q_i);
        q_cnt += 1.0;
        q_full = vec4(min(q_full.xy, q_r.xy), max(q_full.zw, q_r.zw));
        float q_f = clamp(q_R - float(q_i), 0.0, 1.0);
        if (q_f > 0.0) {
            vec4 q_p = q_r;
            if (growSmooth > 0.5) q_p.z = mix(q_r.x, q_r.z, q_f);
            else if (q_f < 1.0) continue;
            q_u = vec4(min(q_u.xy, q_p.xy), max(q_u.zw, q_p.zw));
            q_rev += q_f;
        }
    }
    if (q_c.y == 0) return q_u;
    if (q_c.y == 1) return vec4(q_rev, q_cnt, q_first, q_rev > 0.0 ? 1.0 : 0.0);
    return q_full;
}
"""

KB_FINAL = TA_BASE + SG_LOOK + KB_REVEAL + r"""
float kb_round(vec2 q_p, vec2 q_h, float q_r) { q_r = min(q_r, min(q_h.x, q_h.y)); vec2 q_d = abs(q_p) - q_h + q_r; return length(max(q_d, 0.0)) + min(max(q_d.x, q_d.y), 0.0) - q_r; }
// global character index of the pixel's column, -1 outside characters
float kb_char(vec2 uv) {
    ivec2 q_t = sg_tex(uv);
    vec4 q_b = texelFetch(sgL, ivec2(0, q_t.y), 0);
    if (q_b.x < 0.0) return -1.0;
    float q_lo = min(q_b.x, q_b.y), q_hi = max(q_b.x, q_b.y);
    if (float(q_t.y) < q_lo || float(q_t.y) > q_hi) return -1.0;
    vec4 q_k = texelFetch(sgK, ivec2(q_t.x, int(q_b.x)), 0);
    // antialiased columns between glyphs belong to the character on their left
    for (int q_d = 1; q_d < 6 && q_k.x < 0.0; ++q_d) q_k = texelFetch(sgK, ivec2(max(q_t.x - q_d, 0), int(q_b.x)), 0);
    if (q_k.x < 0.0) return -1.0;
    return texelFetch(sgO, ivec2(0, int(q_b.x)), 0).y + q_k.z;
}
vec4 kb_box(vec4 q_r, float q_aa, out float q_sh) {
    q_sh = 0.0;
    vec2 q_lo = q_r.xy - vec2(padX, padY), q_hi = q_r.zw + vec2(padX, padY);
    if (q_hi.x - q_lo.x < minWidth) q_hi.x = q_lo.x + minWidth;
    return vec4(q_lo, q_hi);
}
vec4 aurea_main(vec2 uv) {
    vec2 q_p = px_px(uv);
    vec4 q_src = texture(aurea_source, uv);
    vec4 q_tot = texelFetch(sgO, ivec2(1, 0), 0);
    float q_N = q_tot.y, q_R = kb_count();
    float q_aa = 0.75 / aurea.layer.z;
    // text: hide characters not typed yet (soft = fade in over one character)
    float q_ci = kb_char(uv);
    float q_vis = 1.0;
    if (q_ci >= 0.0 && int(revealMode + 0.5) != 0) q_vis = softType > 0.5 ? clamp(q_R - q_ci, 0.0, 1.0) : step(q_ci + 1.0, q_R + 1e-4);
    vec4 q_txt = q_src * q_vis;
    if (q_ci < 0.0 && int(revealMode + 0.5) != 0 && q_src.a > 0.0) q_txt = q_src * step(q_N - 0.5, q_R);
    // boxes: one per line or one around everything typed so far
    float q_lines = q_tot.x;
    float q_d = 1e9, q_dsh = 1e9;
    vec2 q_so = shadowDistance * vec2(cos(shadowAngle), sin(shadowAngle));
    vec4 q_all = vec4(1e9, 1e9, -1e9, -1e9);
    for (int q_l = 0; q_l < 64; ++q_l) {
        if (float(q_l) >= q_lines) break;
        vec4 q_u = texelFetch(kbL, ivec2(q_l, 0), 0), q_s = texelFetch(kbL, ivec2(q_l, 1), 0), q_f = texelFetch(kbL, ivec2(q_l, 2), 0);
        if (q_s.y < 0.5 || (q_s.w < 0.5 && int(revealMode + 0.5) != 0)) continue;
        vec4 q_r = int(revealMode + 0.5) == 0 ? q_f : vec4(q_u.x, q_f.y, q_u.z, q_f.w);
        if (int(boxMode + 0.5) == 0) {
            float q_sh;
            vec4 q_b = kb_box(q_r, q_aa, q_sh);
            vec2 q_c = 0.5 * (q_b.xy + q_b.zw), q_h = 0.5 * (q_b.zw - q_b.xy);
            q_d = min(q_d, kb_round(q_p - q_c, q_h, roundness));
            q_dsh = min(q_dsh, kb_round(q_p - q_so - q_c, q_h, roundness));
        } else q_all = vec4(min(q_all.xy, q_r.xy), max(q_all.zw, q_r.zw));
    }
    if (int(boxMode + 0.5) == 1 && q_all.x < 1e8) {
        float q_sh;
        vec4 q_b = kb_box(q_all, q_aa, q_sh);
        vec2 q_c = 0.5 * (q_b.xy + q_b.zw), q_h = 0.5 * (q_b.zw - q_b.xy);
        q_d = kb_round(q_p - q_c, q_h, roundness);
        q_dsh = kb_round(q_p - q_so - q_c, q_h, roundness);
    }
    // grow the box in with the first character (scale from its left edge)
    vec4 q_out = vec4(0.0);
    float q_fa = (1.0 - smoothstep(-q_aa, q_aa, q_d)) * fillOpacity * 0.01 * boxColor.a;
    vec3 q_fc = boxColor.rgb;
    if (gradientOn > 0.5) {
        vec4 q_bb = texelFetch(sgO, ivec2(2, 0), 0);
        vec4 q_rr = sg_rect(q_bb.x, q_bb.y, q_bb.z, q_bb.w);
        float q_t = clamp((dot(q_p, vec2(cos(gradientAngle), sin(gradientAngle))) - dot(q_rr.xy, vec2(cos(gradientAngle), sin(gradientAngle)))) /
                          max(abs((q_rr.z - q_rr.x) * cos(gradientAngle)) + abs((q_rr.w - q_rr.y) * sin(gradientAngle)), 1.0), 0.0, 1.0);
        q_fc = mix(boxColor.rgb, boxColor2.rgb, q_t);
    }
    float q_ba = outlineOn > 0.5 ? (1.0 - smoothstep(outlineWidth * 0.5 - q_aa, outlineWidth * 0.5 + q_aa, abs(q_d + outlineWidth * 0.5))) * outlineColor.a : 0.0;
    float q_sa = shadowOn > 0.5 ? (1.0 - smoothstep(-max(shadowSoftness, q_aa), max(shadowSoftness, q_aa), q_dsh)) * shadowOpacity * 0.01 : 0.0;
    q_out = vec4(shadowColor.rgb * q_sa, q_sa);
    q_out = vec4(q_fc * q_fa, q_fa) + q_out * (1.0 - q_fa);
    q_out = vec4(outlineColor.rgb * q_ba, q_ba) + q_out * (1.0 - q_ba);
    // cursor after the last typed character
    if (cursorOn > 0.5 && q_N > 0.0) {
        float q_blink = cursorBlink > 0.0 ? step(0.5, fract(aurea.time.x * cursorBlink)) : 1.0;
        if (q_R < q_N - 1e-3 && cursorBlink > 0.0) q_blink = 1.0;          // solid while typing
        int q_last = int(clamp(ceil(q_R) - 1.0, -1.0, q_N - 1.0));
        vec4 q_cr;
        if (q_last < 0) { vec4 q_g = texelFetch(tdG, td_lut(0, 2, 0), 0); q_cr = sg_rect(q_g.x, q_g.y, q_g.z, q_g.w); q_cr.z = q_cr.x; }
        else { vec4 q_g = texelFetch(tdG, td_lut(q_last, 2, 0), 0); q_cr = sg_rect(q_g.x, q_g.y, q_g.z, q_g.w);
               vec4 q_li = texelFetch(tdG, td_lut(q_last, 2, 1), 0);
               vec4 q_lr = texelFetch(kbL, ivec2(int(q_li.x), 2), 0); q_cr.y = q_lr.y; q_cr.w = q_lr.w;
               float q_f = clamp(q_R - float(q_last), 0.0, 1.0); q_cr.z = mix(q_cr.x, q_cr.z, softType > 0.5 || growSmooth > 0.5 ? q_f : 1.0); }
        float q_lh = q_cr.w - q_cr.y;
        vec2 q_c0 = vec2(q_cr.z + cursorGap, q_cr.y), q_sz;
        int q_cs = int(cursorStyle + 0.5);
        if (q_cs == 0) q_sz = vec2(max(cursorWidth, 1.0), q_lh);
        else if (q_cs == 1) { q_sz = vec2(q_lh * 0.55, max(cursorWidth, 1.0)); q_c0.y = q_cr.w + cursorWidth; }
        else q_sz = vec2(q_lh * 0.55, q_lh);
        float q_cd = kb_round(q_p - (q_c0 + 0.5 * q_sz), 0.5 * q_sz, 0.0);
        float q_ca = (1.0 - smoothstep(-q_aa, q_aa, q_cd)) * q_blink * cursorColor.a;
        q_txt = vec4(cursorColor.rgb * q_ca, q_ca) + q_txt * (1.0 - q_ca);
    }
    if (textOn < 0.5) q_txt = vec4(0.0);
    return q_txt + q_out * (1.0 - q_txt.a);
}
"""


def karton():
    g = G()
    seg_passes(g)
    g.add(_swap(TD_G, ""), "tdG", 0.25, ["sgL", "sgK", "sgO"])
    g.add(KB_L, "kbL", 0.125, ["sgL", "sgO", "tdG"])
    g.final(KB_FINAL, ["sgL", "sgK", "sgO", "tdG", "kbL"])
    params = [
        E("boxMode", "Box", ["Per Line", "One Box"], 1),
        F("padX", "Padding X", 28, -200, 1000), F("padY", "Padding Y", 16, -200, 1000),
        F("minWidth", "Minimum Width", 0, 0, 4000), F("roundness", "Roundness", 12, 0, 1000),
        C("boxColor", "Box Color", "#FFFFFF"), F("fillOpacity", "Box Opacity (%)", 100, 0, 100),
        B("gradientOn", "Gradient"), vis(C("boxColor2", "Box Color 2", "#7AD7FF"), "gradientOn", True),
        vis(A("gradientAngle", "Gradient Angle", 0), "gradientOn", True),
        B("outlineOn", "Outline"), vis(C("outlineColor", "Outline Color", "#111111"), "outlineOn", True),
        vis(F("outlineWidth", "Outline Width", 4, 0, 200), "outlineOn", True),
        B("shadowOn", "Shadow"), vis(C("shadowColor", "Shadow Color", "#000000"), "shadowOn", True),
        vis(F("shadowOpacity", "Shadow Opacity (%)", 45, 0, 100), "shadowOn", True),
        vis(F("shadowDistance", "Shadow Distance", 10, 0, 500), "shadowOn", True),
        vis(A("shadowAngle", "Shadow Direction", 90), "shadowOn", True),
        vis(F("shadowSoftness", "Shadow Softness", 14, 0, 300), "shadowOn", True),
        B("textOn", "Show Text", True),
        E("revealMode", "Typewriter", ["Off (full text)", "By Progress", "By Speed (layer time)"], 0),
        vis(F("reveal", "Typed (%)", 100, 0, 100), "revealMode", 1),
        vis(F("typeStart", "Start (s, layer time)", 0, -3600, 3600), "revealMode", 2),
        vis(F("typeSpeed", "Characters Per Second", 18, 0.1, 500), "revealMode", 2),
        B("softType", "Soft Typing (fade each character)", False),
        B("growSmooth", "Box Grows Smoothly", True),
        B("cursorOn", "Cursor", False),
        vis(E("cursorStyle", "Cursor Style", ["Bar", "Underscore", "Block"], 0), "cursorOn", True),
        vis(C("cursorColor", "Cursor Color", "#111111"), "cursorOn", True),
        vis(F("cursorWidth", "Cursor Width", 4, 1, 100), "cursorOn", True),
        vis(F("cursorGap", "Cursor Gap", 4, -50, 200), "cursorOn", True),
        vis(F("cursorBlink", "Cursor Blinks Per Second", 1.6, 0, 20), "cursorOn", True),
    ] + seg_params()
    presets = [
        {"name": "Clean White Box", "set": {"boxMode": 1, "boxColor": "#FFFFFF", "roundness": 6}},
        {"name": "Pill", "set": {"boxMode": 1, "roundness": 1000, "padX": 40, "padY": 18}},
        {"name": "Per Line Highlight", "set": {"boxMode": 0, "boxColor": "#FFE14D", "padX": 12, "padY": 6, "roundness": 4}},
        {"name": "Outline Card", "set": {"boxMode": 1, "fillOpacity": 0, "outlineOn": True, "outlineColor": "#FFFFFF", "outlineWidth": 4}},
        {"name": "Shadow Card", "set": {"boxMode": 1, "shadowOn": True, "roundness": 18}},
        {"name": "Gradient Label", "set": {"boxMode": 1, "gradientOn": True, "boxColor": "#FF5F6D", "boxColor2": "#FFC371", "roundness": 10}},
        {"name": "Terminal Typewriter", "set": {"boxMode": 1, "boxColor": "#101418", "revealMode": 2, "typeSpeed": 16, "cursorOn": True,
                                                "cursorStyle": 2, "cursorColor": "#3DFF7A", "roundness": 4}},
        {"name": "Chat Bubble Typing", "set": {"boxMode": 1, "boxColor": "#2F80ED", "revealMode": 2, "typeSpeed": 24, "roundness": 30,
                                               "growSmooth": True}},
        {"name": "Subtitle Lines", "set": {"boxMode": 0, "boxColor": "#000000", "fillOpacity": 70, "padX": 14, "padY": 6, "roundness": 2}},
        {"name": "Typewriter Bar Cursor", "set": {"boxMode": 1, "revealMode": 1, "reveal": 60, "cursorOn": True, "cursorStyle": 0}},
    ]
    return fx("karton", "Karton", "Karton", "Text",
              "Dynamic text box for any text layer: one box around everything or one per line, padding, minimum"
              " width, roundness, fill or gradient, outline and soft shadow, fitted to the rendered text so it"
              " follows every edit. Typewriter by progress or by characters per second, hard or soft typing, the"
              " box growing with the typed text, and a bar, underscore or block cursor that blinks once typing"
              " stops. 10 presets.", params, g.passes, presets=presets, margin=300)


EFFECTS.append(karton())

# ========================================================================================================= Type
TY_FINAL = TA_BASE + SG_LOOK + r"""
float ty_round(vec2 q_p, vec2 q_h, float q_r) { q_r = min(q_r, min(q_h.x, q_h.y)); vec2 q_d = abs(q_p) - q_h + q_r; return length(max(q_d, 0.0)) + min(max(q_d.x, q_d.y), 0.0) - q_r; }
// decoration of one unit rectangle (layer px) with wipe progress q_w; returns rgba premultiplied
vec4 ty_deco(vec2 q_p, vec4 q_r, float q_w, float q_aa, float q_seed) {
    if (q_w <= 0.0) return vec4(0.0);
    int q_k = int(style + 0.5);
    float q_lh = q_r.w - q_r.y;
    vec2 q_lo, q_hi;
    float q_th = thickness * 0.01 * q_lh;
    if (q_k == 0) { q_lo = vec2(q_r.x - padX, q_r.y - padY + q_lh * (1.0 - highlightHeight * 0.01)); q_hi = vec2(q_r.z + padX, q_r.w + padY); }
    else if (q_k == 1) { q_lo = vec2(q_r.x - padX, q_r.w + offset); q_hi = vec2(q_r.z + padX, q_r.w + offset + q_th); }
    else if (q_k == 2) { float q_m = mix(q_r.w, q_r.y, 0.45) + offset; q_lo = vec2(q_r.x - padX, q_m - 0.5 * q_th); q_hi = vec2(q_r.z + padX, q_m + 0.5 * q_th); }
    else { q_lo = q_r.xy - vec2(padX, padY); q_hi = q_r.zw + vec2(padX, padY); }
    // wipe along x (or from the centre)
    int q_wd = int(wipeFrom + 0.5);
    if (q_wd == 0) q_hi.x = mix(q_lo.x, q_hi.x, q_w);
    else if (q_wd == 1) q_lo.x = mix(q_hi.x, q_lo.x, q_w);
    else { float q_c = 0.5 * (q_lo.x + q_hi.x), q_h = 0.5 * (q_hi.x - q_lo.x) * q_w; q_lo.x = q_c - q_h; q_hi.x = q_c + q_h; }
    vec2 q_c = 0.5 * (q_lo + q_hi), q_h = max(0.5 * (q_hi - q_lo), vec2(0.0));
    vec2 q_q = q_p - q_c;
    q_q.x -= q_q.y * tan(clamp(slant, -1.2, 1.2));
    float q_d = ty_round(q_q, q_h, roundness);
    if (marker > 0.0) q_d += (q_noise(vec3(q_p * 0.06 / max(px_k(), 0.1), q_seed)) * 0.6 + q_noise(vec3(q_p.x * 0.01 / max(px_k(), 0.1), q_seed, 3.0))) * marker * 0.01 * q_lh * 0.12;
    float q_a;
    if (q_k == 3) q_a = 1.0 - smoothstep(q_th * 0.5 - q_aa, q_th * 0.5 + q_aa, abs(q_d + q_th * 0.5));
    else q_a = 1.0 - smoothstep(-q_aa, q_aa, q_d);
    q_a *= decoColor.a * decoOpacity * 0.01;
    return vec4(decoColor.rgb * q_a, q_a);
}
float ty_progress(float q_key) {
    float q_d = clamp(unitDuration * 0.01, 0.01, 1.0), q_p;
    if (int(timing + 0.5) == 0) q_p = (aurea.time.x - start) / max(duration, 1e-3);
    else q_p = progress * 0.01;
    float q_l = clamp((q_p - q_key * (1.0 - q_d)) / q_d, 0.0, 1.0);
    return px_ease(q_l, int(easing + 0.5));
}
vec4 aurea_main(vec2 uv) {
    vec2 q_p = px_px(uv);
    vec4 q_src = texture(aurea_source, uv);
    vec4 q_tot = texelFetch(sgO, ivec2(1, 0), 0);
    float q_aa = 0.75 / aurea.layer.z;
    vec4 q_dec = vec4(0.0);
    int q_N = int(q_tot.y);
    int q_by = int(unitBy + 0.5);
    float q_U = q_by == 0 ? q_tot.z : q_tot.x;
    // walk the units: words (from the character table) or lines; up to 512 units
    vec4 q_ur = vec4(1e9, 1e9, -1e9, -1e9);
    float q_un = -1.0;
    for (int q_i = 0; q_i <= 1024; ++q_i) {
        bool q_end = q_i >= q_N;
        vec4 q_in = q_end ? vec4(-1.0) : texelFetch(tdG, td_lut(q_i, 2, 1), 0);
        float q_u = q_end ? -2.0 : (q_by == 0 ? q_in.y : q_in.x);
        if (q_u != q_un) {
            if (q_un >= 0.0) {
                bool q_sel = q_un >= floor(fromUnit) && (toUnit < 0.0 || q_un <= toUnit);
                if (q_sel) {
                    float q_key = q_U > 1.0 ? q_un / (q_U - 1.0) : 0.0;
                    if (int(order + 0.5) == 1) q_key = 1.0 - q_key;
                    vec4 q_d = ty_deco(q_p, q_ur, ty_progress(q_key), q_aa, q_un);
                    q_dec = q_d + q_dec * (1.0 - q_d.a);
                }
            }
            if (q_end) break;
            q_un = q_u; q_ur = vec4(1e9, 1e9, -1e9, -1e9);
        }
        vec4 q_g = texelFetch(tdG, td_lut(q_i, 2, 0), 0);
        if (q_g.x < 0.0) continue;
        vec4 q_r = sg_rect(q_g.x, q_g.y, q_g.z, q_g.w);
        // lines use the full line height so ascenders and descenders do not change the band
        q_ur = vec4(min(q_ur.xy, q_r.xy), max(q_ur.zw, q_r.zw));
    }
    vec4 q_txt = q_src;
    if (textColorOn > 0.5 && q_dec.a > 0.0) q_txt = vec4(textColor.rgb * q_src.a, q_src.a) * clamp(q_dec.a * 4.0, 0.0, 1.0) + q_src * (1.0 - clamp(q_dec.a * 4.0, 0.0, 1.0));
    // cursor at the end of the text
    if (cursorOn > 0.5 && q_N > 0) {
        float q_bl = cursorBlink > 0.0 ? step(0.5, fract(aurea.time.x * cursorBlink + 0.25)) : 1.0;
        vec4 q_g = texelFetch(tdG, td_lut(q_N - 1, 2, 0), 0);
        vec4 q_r = sg_rect(q_g.x, q_g.y, q_g.z, q_g.w);
        float q_lh = q_r.w - q_r.y;              // character rectangles span their line's rows
        vec2 q_c0 = vec2(q_r.z + cursorGap + 0.5 * cursorWidth, q_r.w - 0.5 * q_lh);
        float q_cd = ty_round(q_p - q_c0, vec2(0.5 * cursorWidth, 0.5 * q_lh), 0.0);
        float q_ca = (1.0 - smoothstep(-q_aa, q_aa, q_cd)) * q_bl * cursorColor.a;
        q_txt = vec4(cursorColor.rgb * q_ca, q_ca) + q_txt * (1.0 - q_ca);
    }
    if (decoOver > 0.5) return q_dec + q_txt * (1.0 - q_dec.a);
    return q_txt + q_dec * (1.0 - q_txt.a);
}
"""


def type_effect():
    g = G()
    seg_passes(g)
    g.add(_swap(TD_G, ""), "tdG", 0.25, ["sgL", "sgK", "sgO"])
    g.final(TY_FINAL, ["sgL", "sgK", "sgO", "tdG"])
    params = [
        E("style", "Decoration", ["Highlight", "Underline", "Strikethrough", "Outline Box"], 0),
        E("unitBy", "Per", ["Word", "Line"], 0),
        F("fromUnit", "First Unit", 0, 0, 999), F("toUnit", "Last Unit (-1 = all)", -1, -1, 999),
        C("decoColor", "Color", "#FFE14D"), F("decoOpacity", "Opacity (%)", 100, 0, 100),
        F("thickness", "Thickness (% of line)", 10, 1, 100), F("highlightHeight", "Highlight Height (%)", 100, 5, 100),
        F("padX", "Padding X", 8, -100, 500), F("padY", "Padding Y", 4, -100, 500), F("offset", "Offset Y", 4, -500, 500),
        F("roundness", "Roundness", 4, 0, 500), A("slant", "Slant", 0, -60, 60), F("marker", "Marker Roughness (%)", 0, 0, 100),
        B("decoOver", "Draw Over Text", False), B("textColorOn", "Recolor Text Under Decoration", False),
        vis(C("textColor", "Text Color", "#111111"), "textColorOn", True),
        E("timing", "Timing", ["Auto (layer time)", "Manual (progress)"], 0),
        vis(F("start", "Start (s, layer time)", 0, -3600, 3600), "timing", 0),
        vis(F("duration", "Duration (s)", 1.2, 0.01, 600), "timing", 0),
        vis(F("progress", "Progress (%)", 100, 0, 100), "timing", 1),
        F("unitDuration", "Unit Overlap (%)", 40, 1, 100), E("easing", "Easing", EASES, 2),
        E("wipeFrom", "Wipe From", ["Left", "Right", "Center"], 0), E("order", "Order", ["Forward", "Backward"], 0),
        B("cursorOn", "Cursor", False), vis(C("cursorColor", "Cursor Color", "#FFFFFF"), "cursorOn", True),
        vis(F("cursorWidth", "Cursor Width", 5, 1, 100), "cursorOn", True),
        vis(F("cursorGap", "Cursor Gap", 6, -50, 200), "cursorOn", True),
        vis(F("cursorBlink", "Cursor Blinks Per Second", 1.5, 0, 20), "cursorOn", True),
    ] + seg_params()
    presets = [
        {"name": "Marker Highlight", "set": {"style": 0, "marker": 60, "slant": -6, "highlightHeight": 60, "decoColor": "#FFE14D"}},
        {"name": "Underline Sweep", "set": {"style": 1, "thickness": 8, "decoColor": "#FFFFFF"}},
        {"name": "Strike Out", "set": {"style": 2, "thickness": 7, "decoColor": "#FF3B3B", "decoOver": True}},
        {"name": "Word Boxes", "set": {"style": 3, "thickness": 12, "decoColor": "#FFFFFF", "roundness": 8}},
        {"name": "Line Highlight Reverse Text", "set": {"style": 0, "unitBy": 1, "decoColor": "#111111", "textColorOn": True, "textColor": "#FFFFFF"}},
        {"name": "Keyword Only (unit 2)", "set": {"style": 0, "fromUnit": 2, "toUnit": 2, "marker": 40}},
        {"name": "Blinking Cursor", "set": {"decoOpacity": 0, "cursorOn": True}},
        {"name": "Centre Underline", "set": {"style": 1, "wipeFrom": 2, "unitBy": 1, "thickness": 6}},
    ]
    return fx("type-decorations", "Type Decorations", "Type", "Text",
              "Text decorations drawn from the rendered text: highlight (height, marker roughness, slant),"
              " underline, strikethrough or outline box per word or per line, only on a chosen range of units,"
              " wiping in from the left, right or centre with stagger and easing by layer time or progress, text"
              " recolouring under the decoration, behind or over the text, and a blinking cursor at the end of the"
              " text. The Type panel adds counters, typewriter and decode text. 8 presets.",
              params, g.passes, presets=presets, margin=200)


EFFECTS.append(type_effect())

# ============================================================================================ Textlab Pro Color
TC_FINAL = TA_BASE + SG_LOOK + r"""
vec3 tc_pal(int q_i) {
    int q_n = int(paletteSize + 0.5);
    q_i = q_i % max(q_n, 1);
    if (q_i == 0) return color1.rgb; if (q_i == 1) return color2.rgb; if (q_i == 2) return color3.rgb;
    if (q_i == 3) return color4.rgb; return color5.rgb;
}
vec3 tc_hsv(vec3 q_c) { vec3 q_p = abs(fract(q_c.xxx + vec3(1.0, 2.0 / 3.0, 1.0 / 3.0)) * 6.0 - 3.0); return q_c.z * mix(vec3(1.0), clamp(q_p - 1.0, 0.0, 1.0), q_c.y); }
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    if (q_src.a <= 0.0) return q_src;
    ivec2 q_t = sg_tex(uv);
    vec4 q_b = texelFetch(sgL, ivec2(0, q_t.y), 0);
    if (q_b.x < 0.0) return q_src;
    float q_lo = min(q_b.x, q_b.y), q_hi = max(q_b.x, q_b.y);
    if (float(q_t.y) < q_lo || float(q_t.y) > q_hi) return q_src;
    vec4 q_k = texelFetch(sgK, ivec2(q_t.x, int(q_b.x)), 0);
    if (q_k.x < 0.0) {
        // between columns of one glyph (antialiasing): take the nearest character to the left
        for (int q_d = 1; q_d < 6; ++q_d) { q_k = texelFetch(sgK, ivec2(q_t.x - q_d, int(q_b.x)), 0); if (q_k.x >= 0.0) break; }
        if (q_k.x < 0.0) return q_src;
    }
    vec4 q_o = texelFetch(sgO, ivec2(0, int(q_b.x)), 0), q_tot = texelFetch(sgO, ivec2(1, 0), 0);
    int q_by = int(unitBy + 0.5);
    float q_i = q_by == 0 ? q_o.y + q_k.z : (q_by == 1 ? q_o.z + q_k.w : q_o.x);
    float q_N = q_by == 0 ? q_tot.y : (q_by == 1 ? q_tot.z : q_tot.x);
    float q_s = q_i + floor(cycleOffset + aurea.time.x * cycleSpeed);
    int q_m = int(mode + 0.5);
    vec3 q_c;
    if (q_m == 0) q_c = tc_pal(int(mod(q_s, 1000.0)));                                         // palette cycle
    else if (q_m == 1) { float q_u = q_N > 1.0 ? fract((q_i / (q_N - 1.0)) * gradientRepeat + aurea.time.x * cycleSpeed * 0.1) : 0.0;
                         q_u = gradientRepeat > 1.0 ? 1.0 - abs(q_u * 2.0 - 1.0) : (q_N > 1.0 ? q_i / (q_N - 1.0) : 0.0);
                         q_c = mix(color1.rgb, color2.rgb, smoothstep(0.0, 1.0, q_u)); }
    else if (q_m == 2) q_c = int(mod(q_s, 2.0)) == 0 ? color1.rgb : color2.rgb;               // alternating
    else if (q_m == 3) q_c = tc_pal(int(q_hash3(vec3(q_s, 3.0, seed)).x * 997.0));            // random from palette
    else q_c = px_tolin(tc_hsv(vec3(fract(q_s * hueStep / 360.0 + hueStart / 360.0), saturation * 0.01, 1.0)));  // rainbow
    vec3 q_rgb = mix(q_src.rgb / q_src.a, q_c, amount * 0.01);
    return vec4(q_rgb * q_src.a, q_src.a);
}
"""


def textlab_color():
    g = G()
    seg_passes(g)
    g.final(TC_FINAL, ["sgL", "sgK", "sgO"])
    params = [
        E("mode", "Mode", ["Colorful (palette)", "Gradient", "Alternating", "Random From Palette", "Rainbow"], 0),
        E("unitBy", "Per", ["Character", "Word", "Line"], 0),
        F("amount", "Amount (%)", 100, 0, 100),
        C("color1", "Color 1", "#FF5F6D"), C("color2", "Color 2", "#FFC371"), C("color3", "Color 3", "#47E5BC"),
        C("color4", "Color 4", "#4D9DE0"), C("color5", "Color 5", "#B07BFF"),
        I("paletteSize", "Palette Colors", 5, 1, 5),
        F("gradientRepeat", "Gradient Repeats", 1, 1, 20),
        A("hueStart", "Rainbow Start Hue", 0, 0, 360), A("hueStep", "Rainbow Hue Step", 30, -360, 360),
        F("saturation", "Rainbow Saturation (%)", 80, 0, 100),
        F("cycleOffset", "Offset", 0, -1000, 1000), F("cycleSpeed", "Cycle Speed (units per s)", 0, -100, 100),
        F("seed", "Random Seed", 1, 0, 10000),
    ] + seg_params()
    presets = [
        {"name": "Colorful", "set": {"mode": 0}},
        {"name": "Sunset Gradient", "set": {"mode": 1, "color1": "#FF5F6D", "color2": "#FFC371"}},
        {"name": "Alternating Black White", "set": {"mode": 2, "color1": "#111111", "color2": "#FFFFFF"}},
        {"name": "Rainbow Cycle", "set": {"mode": 4, "cycleSpeed": 6}},
        {"name": "Random Words", "set": {"mode": 3, "unitBy": 1}},
        {"name": "Line Stripes", "set": {"mode": 2, "unitBy": 2}},
    ]
    return fx("textlab-pro-color", "Textlab Pro Color", "Textlab Pro", "Text",
              "Per character, word or line colour for any text layer: palette of up to five colours, gradient"
              " (repeating ping-pong), alternating, random from the palette or rainbow, amount, offset and"
              " cycling over time. Units are found from the rendered text. Companion of the Textlab Pro panel.",
              params, g.passes, presets=presets)


EFFECTS.append(textlab_color())
