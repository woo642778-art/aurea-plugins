"""CX Transitions / Wipes (v3): Continuum transitions with the original control sets.

Every transition goes from this layer (A) to an optional Layer to Reveal (B, read at composition size). Without
it B is transparent, so each one also works as a transition-out. Shared controls: Animation (Auto from a start
time and duration in layer seconds, or Manual Percent Done), ease in / out, reverse.

Rendering: wipe edges are signed distances in layer px with a feather that never drops below one output pixel;
wipes share three stacked borders with a master group, an edge pattern (noise, turbulence, ripple, sawtooth) and
an influence map. Blur dissolve uses the exact-sigma gaussian stack on both layers; cross zoom and swish pan use
the multi-pass radial / directional chains; burnt film is a domain-warped burn front with blackbody embers.
"""
from lib import F, I, A, PT, C, B, E, LI
from qlib import Graph, gauss_stack, radial_chain, dir_chain
from cx_common import LIBS, cc_group, cc_expr


def vis(p, c, e):
    p = dict(p)
    p["visible_if"] = {"param": c, "equals": e}
    return p


def visall(ps, c, e):
    return [vis(p, c, e) for p in ps]


def G():
    return Graph(libs=LIBS)


TR = r"""
float tr_ease(float q_t, float q_ei, float q_eo) {
    q_t = clamp(q_t, 0.0, 1.0);
    // cubic bezier-like ease: ease-in flattens the start, ease-out flattens the end
    float q_a = mix(q_t, q_t * q_t, q_ei);
    float q_b = mix(q_t, 1.0 - (1.0 - q_t) * (1.0 - q_t), q_eo);
    return mix(q_a, q_b, q_t);
}
float tr_raw() {
    if (int(animMode + 0.5) == 0) return clamp((aurea.time.x - autoStart) / max(autoDur, 0.01), 0.0, 1.0);
    return clamp(completion / 100.0, 0.0, 1.0);
}
float tr_p() {
    float q_p = tr_ease(tr_raw(), easeIn * 0.01, easeOut * 0.01);
    return reverseT > 0.5 ? 1.0 - q_p : q_p;
}
vec4 tr_a(vec2 q_uv) { return texture(aurea_source, q_uv); }
vec4 tr_b(vec2 q_uv) { return destination_connected ? texture(destination, aurea_layer_uv(q_uv)) : vec4(0.0); }
vec2 tr_px(vec2 uv) { return aurea_layer_uv(uv) * aurea.layer.xy; }
float tr_fp() { return 1.0 / max(aurea.layer.z, 1e-4); }
float tr_mask(float q_d, float q_f) { float q_w = max(q_f, tr_fp()); return 1.0 - smoothstep(-0.5 * q_w, 0.5 * q_w, q_d); }
float tr_band(float q_d, float q_bw, float q_soft) {
    if (q_bw <= 0.0) return 0.0;
    float q_a = max(tr_fp(), q_soft); float q_h = 0.5 * q_bw; float q_x = abs(q_d);
    return clamp((min(q_x + 0.5 * q_a, q_h) - max(q_x - 0.5 * q_a, -q_h)) / q_a, 0.0, 1.0);
}
"""

# Wipe extras: edge pattern, influence map and three stacked borders (prefix tw_).
WIPE = r"""
vec2 fl_rot2t(vec2 q_p, float q_a) { float q_c = cos(q_a); float q_s = sin(q_a); return vec2(q_c * q_p.x - q_s * q_p.y, q_s * q_p.x + q_c * q_p.y); }
float tw_pattern(vec2 q_px) {
    int q_t = int(patType + 0.5);
    if (q_t == 0) return 0.0;
    float q_s = max(patScale, 2.0);
    vec2 q_q = fl_rot2t(q_px, patRot) / q_s;
    float q_tm = aurea.time.x * patMotion * 0.2 + patVar * 13.0;
    int q_oct = int(clamp(patDetail, 1.0, 8.0) + 0.5);
    if (q_t == 1) return q_fbm(vec3(q_q, q_tm), q_oct, 0.5, 2.0);
    if (q_t == 2) return abs(q_fbm(vec3(q_q, q_tm), q_oct, 0.5, 2.0)) * 2.0 - 0.5;
    if (q_t == 3) return sin(q_q.y * 6.2831853 + q_tm * 6.2831853);
    return fract(q_q.y + q_tm) * 2.0 - 1.0;
}
float tw_dist(float q_dd, vec2 q_px) {
    q_dd += tw_pattern(q_px) * patAmt;
    if (infMap_connected) q_dd += (dot(texture(infMap, q_px / aurea.layer.xy).rgb, vec3(0.2126, 0.7152, 0.0722)) - 0.5) * infInt;
    return q_dd;
}
vec4 tw_border1(vec4 q_c, float q_dd, float q_on, float q_t, float q_op, vec4 q_col, float q_soft, float q_bal, float q_off, inout float q_acc) {
    if (q_on < 0.5 || bordersOn < 0.5) return q_c;
    float q_w = q_t * bMasterT * 0.01;
    float q_ctr = q_acc + q_w * 0.5 + (q_bal * 0.01 - 0.5) * q_w + q_off + bMasterOff;
    q_acc += q_w;
    float q_k = tr_band(q_dd - q_ctr, q_w, q_soft) * q_op * 0.01 * bMasterOp * 0.01;
    return mix(q_c, vec4(q_col.rgb, 1.0) * q_col.a, clamp(q_k, 0.0, 1.0));
}
vec4 tw_borders(vec4 q_c, float q_dd) {
    float q_acc = -0.5 * b1T * bMasterT * 0.01 * step(0.5, b1On);
    q_c = tw_border1(q_c, q_dd, b1On, b1T, b1Op, b1Col, b1Soft, b1Bal, b1Off, q_acc);
    q_c = tw_border1(q_c, q_dd, b2On, b2T, b2Op, b2Col, b2Soft, b2Bal, b2Off, q_acc);
    q_c = tw_border1(q_c, q_dd, b3On, b3T, b3Op, b3Col, b3Soft, b3Bal, b3Off, q_acc);
    return q_c;
}
vec4 tw_out(float q_m, vec2 uv, float q_dd) {
    int q_o = int(wipeOutput + 0.5);
    if (q_o == 1) return vec4(vec3(q_m), 1.0);
    vec4 q_bg;
    int q_bm = int(bgMode + 0.5);
    if (q_bm == 1) q_bg = vec4(bgColor.rgb, 1.0);
    else if (q_bm == 2) q_bg = vec4(0.0);
    else q_bg = tr_b(uv);
    vec4 q_c = mix(tr_a(uv), q_bg, q_m);
    return tw_borders(q_c, q_dd);
}
"""


def anim_params(reverse_label="Reverse"):
    return [E("animMode", "Animation", ["Auto", "Manual"], 1), LI("destination", "Layer to Reveal"),
            vis(F("autoStart", "Auto Start (s)", 0, 0, 3600), "animMode", 0),
            vis(F("autoDur", "Auto Duration (s)", 1, 0.05, 600), "animMode", 0),
            vis(F("completion", "Percent Done", 0, 0, 100), "animMode", 1),
            B("reverseT", reverse_label, False), F("easeIn", "Ease In", 0, 0, 100), F("easeOut", "Ease Out", 0, 0, 100)]


def wipe_params():
    ps = [E("bgMode", "Background", ["Layer", "Color", "Transparent"], 0),
          vis(C("bgColor", "Background Color", "#000000"), "bgMode", 1),
          E("wipeOutput", "Output", ["Normal", "Matte"], 0), B("bordersOn", "Borders On", False)]
    ps += visall([F("bMasterT", "Master Thickness", 100, 0, 1000), F("bMasterOp", "Master Opacity", 100, 0, 100),
                  F("bMasterOff", "Master Offset", 0, -500, 500)], "bordersOn", True)
    cols = {1: "#FFFFFF", 2: "#FF8A2A", 3: "#2A7BFF"}
    for k in (1, 2, 3):
        ps += [vis(B(f"b{k}On", f"Border {k} On", k == 1), "bordersOn", True)]
        ps += visall([F(f"b{k}T", f"Border {k} Thickness", 8 if k == 1 else 4, 0, 1000),
                      F(f"b{k}Op", f"Border {k} Opacity", 100, 0, 100), C(f"b{k}Col", f"Border {k} Color", cols[k]),
                      F(f"b{k}Soft", f"Border {k} Softness", 1, 0, 200), F(f"b{k}Bal", f"Border {k} Balance", 50, 0, 100),
                      F(f"b{k}Off", f"Border {k} Offset", 0, -500, 500)], f"b{k}On", True)
    ps += [E("patType", "Pattern", ["None", "Noise", "Turbulence", "Ripple", "Sawtooth"], 0)]
    ps += [F("patAmt", "Pattern Amount", 30, 0, 1000), F("patDetail", "Pattern Detail", 4, 1, 8),
           F("patScale", "Pattern Scale", 120, 2, 4000), A("patRot", "Pattern Rotation", 0),
           F("patVar", "Pattern Variation", 0, 0, 100), F("patMotion", "Pattern Motion", 0, -20, 20),
           LI("infMap", "Influence Map"), F("infInt", "Influence Intensity", 0, -2000, 2000)]
    return ps


def fx(slug, name, orig, desc, params, passes, margin=0, presets=None):
    d = dict(slug=slug, name=name, orig=orig, cat="Transitions", desc=desc, params=params, passes=passes)
    if margin:
        d["margin"] = margin
    if presets:
        d["presets"] = presets
    return d


def single(body, wipe=False):
    return G().final(TR + (WIPE if wipe else "") + body)


# ================================================================ Flash
FLASH = r"""
vec4 aurea_main(vec2 uv) {
    float q_p = tr_p();
    int q_tm = int(transMode + 0.5);
    float q_w = max(flashDuration * 0.01, 0.02);
    float q_pk = q_tm == 2 ? 0.0 : (q_tm == 3 ? 1.0 : 0.5);
    float q_f = exp(-pow((q_p - q_pk) / (0.28 * q_w), 2.0));
    float q_h = 0.5 * crossWidth * 0.01 * q_w + 1e-3;
    float q_sw = q_tm == 2 ? 0.0 : (q_tm == 3 ? 1.0 : smoothstep(0.5 - q_h, 0.5 + q_h, q_p));
    if (q_tm == 1) q_sw = 1.0 - q_sw;
    vec4 q_c = mix(tr_a(uv), tr_b(uv), q_sw);
    vec4 q_u = aurea_unpremultiply(q_c);
    vec3 q_rgb = q_u.rgb * exp2(q_f * exposureBoost);
    float q_k = clamp(q_f * flashIntensity * 0.01, 0.0, 1.0);
    vec3 q_fc = flashColor.rgb * max(flashIntensity * 0.01, 1.0);
    vec2 q_px = tr_px(uv);
    vec2 q_ctr = aurea_layer_uv(flashCenter) * aurea.layer.xy;
    vec2 q_v = q_px - q_ctr; float q_r = length(q_v) / max(aurea.layer.y, 1.0); float q_an = atan(q_v.y, q_v.x);
    vec3 q_add = vec3(0.0);
    if (raysOn > 0.5) {
        float q_n = max(rayCount, 2.0);
        float q_rr = q_noise(vec3(q_an * q_n / 6.2831853 * 2.0, rayAngle + 3.0, 1.0)) * 0.5 + 0.5;
        float q_ray = pow(max(cos(q_an * q_n * 0.5 - rayAngle * q_n * 0.5), 0.0), 40.0) * 0.6 + pow(q_rr, 6.0);
        float q_len = rayLength * 0.01 * (int(rayType + 0.5) == 1 ? (0.3 + q_f) : 1.0);
        q_add += flashColor.rgb * q_ray * exp(-q_r / max(q_len, 0.01)) * rayInt * 0.02 * q_f;
    }
    if (chromaOn > 0.5) {
        float q_t = fract(q_an / 6.2831853 * chromaSpread + q_r * 2.0);
        vec3 q_sp = 0.5 + 0.5 * cos(6.2831853 * (q_t + vec3(0.0, 0.33, 0.67)));
        q_add += q_sp * chromaAmt * 0.01 * q_f * exp(-q_r * 1.5);
    }
    if (spotsOn > 0.5) {
        vec2 q_ax = aurea.layer.xy * 0.5 - q_ctr;
        for (int q_i = 0; q_i < 8; ++q_i) {
            if (float(q_i) >= spotCount) break;
            float q_t = (float(q_i) + 1.0) / (spotCount + 1.0) * 2.0;
            vec2 q_sc = q_ctr + q_ax * q_t;
            float q_sr = spotSize * (0.4 + 0.6 * q_hash1(vec3(float(q_i), 4.0, 2.0)));
            float q_d = length(q_px - q_sc) / max(q_sr, 1.0);
            vec3 q_tint = 0.6 + 0.4 * cos(6.2831853 * (q_hash1(vec3(float(q_i), 9.0, 1.0)) + vec3(0.0, 0.33, 0.67)));
            q_add += q_tint * (1.0 - smoothstep(0.85, 1.0, q_d)) * 0.25 * spotInt * 0.01 * q_f;
        }
    }
    q_rgb = mix(q_rgb, q_fc, q_k * q_k) + q_add;
    float q_al = fillFrame > 0.5 ? max(q_u.a, max(q_k, clamp(dot(q_add, vec3(0.333)), 0.0, 1.0))) : q_u.a;
    if (q_u.a < 1e-4) q_rgb = q_fc * q_k + q_add;
    return vec4(q_rgb * q_al, q_al);
}
"""


def flash():
    ps = anim_params() + [E("transMode", "Transition Mode", ["Start -> End", "End -> Start", "Start", "End"], 0),
                          PT("flashCenter", "Flash Center", (0.5, 0.5)), B("raysOn", "Rays On", True)]
    ps += visall([E("rayType", "Ray Type", ["Straight", "Spreading"], 1), F("rayCount", "Ray Count", 12, 2, 64),
                  F("rayLength", "Ray Length", 60, 1, 400), F("rayInt", "Ray Intensity", 60, 0, 400),
                  A("rayAngle", "Ray Angle", 0)], "raysOn", True)
    ps += [B("chromaOn", "Chroma Fan On", False)]
    ps += visall([F("chromaAmt", "Chroma Amount", 40, 0, 200), F("chromaSpread", "Chroma Spread", 3, 0.5, 12)],
                 "chromaOn", True)
    ps += [B("spotsOn", "Lens Spots On", False)]
    ps += visall([F("spotCount", "Spot Count", 5, 1, 8), F("spotSize", "Spot Size", 40, 2, 600),
                  F("spotInt", "Spot Intensity", 60, 0, 300)], "spotsOn", True)
    ps += [C("flashColor", "Flash Color", "#FFFFFF"), F("flashIntensity", "Flash Intensity", 100, 0, 400),
           F("exposureBoost", "Exposure Boost (stops)", 3.0, 0, 10), F("flashDuration", "Flash Duration", 50, 2, 100),
           F("crossWidth", "Crossfade Width", 30, 0, 100), B("fillFrame", "Fill Transparent Areas", True)]
    presets = [{"id": "camera", "name": "Camera Flash", "set": {"raysOn": False}},
               {"id": "warm-burst", "name": "Warm Burst", "set": {"flashColor": "#FFC27A", "rayCount": 24}},
               {"id": "spectral", "name": "Spectral Flash", "set": {"chromaOn": True, "spotsOn": True}}]
    return fx("flash", "CX Flash", "BCC Flash",
              "Photographic flash: A is over-exposed in stops into a coloured flash and B settles out of it, "
              "start / end modes, a bell envelope with duration and hidden crossfade, straight or spreading rays from "
              "a flash centre, a chroma fan, lens spots along the flare axis, and fill of transparent areas.",
              ps, single(FLASH), presets=presets)


# ================================================================ Glitch
GLITCH = r"""
vec4 gt_edge(vec2 q_uv, bool q_b) {
    int q_e = int(edgeHandling + 0.5);
    vec2 q_l = aurea_layer_uv(q_uv);
    if (q_e == 1) q_l = fract(q_l);
    else if (q_e == 2) q_l = 1.0 - abs(1.0 - mod(q_l, 2.0));
    else if (q_e == 3) q_l = clamp(q_l, 0.0, 1.0);
    vec2 q_u = aurea_uv_from_layer(q_l);
    vec4 q_c = q_b ? tr_b(q_u) : tr_a(q_u);
    if (q_e == 0) q_c *= q_inl(q_u);
    return q_c;
}
vec4 gt_get(vec2 q_uv, float q_sw, float q_ca) {
    vec2 q_o = aurea_px_to_uv(vec2(q_ca, 0.0));
    vec4 q_a0 = gt_edge(q_uv + q_o, false); vec4 q_a1 = gt_edge(q_uv, false); vec4 q_a2 = gt_edge(q_uv - q_o, false);
    vec4 q_b0 = gt_edge(q_uv + q_o, true); vec4 q_b1 = gt_edge(q_uv, true); vec4 q_b2 = gt_edge(q_uv - q_o, true);
    vec4 q_a = vec4(q_a0.r, q_a1.g, q_a2.b, max(q_a1.a, max(q_a0.a, q_a2.a)));
    vec4 q_b = vec4(q_b0.r, q_b1.g, q_b2.b, max(q_b1.a, max(q_b0.a, q_b2.a)));
    return mix(q_a, q_b, q_sw);
}
// glitch events: intervals and durations with randomness, in seconds of layer time
float gt_event(float q_t) {
    float q_iv = max(glitchInterval, 0.02);
    float q_k = floor(q_t / q_iv);
    float q_st = (q_k + (q_hash1(vec3(q_k, intervalSeed, 1.0)) - 0.5) * intervalRand * 0.01) * q_iv;
    float q_du = max(glitchDuration * (1.0 + (q_hash1(vec3(q_k, durationSeed, 2.0)) - 0.5) * durationRand * 0.02), 0.01);
    if (startAtZero > 0.5 && q_k < 0.5) q_st = 0.0;
    return step(q_st, q_t) * step(q_t, q_st + q_du);
}
vec4 aurea_main(vec2 uv) {
    float q_p = tr_p();
    float q_t = aurea.time.x;
    float q_pk = clamp(peakPos * 0.01, 0.05, 0.95);
    float q_env = q_p < q_pk ? q_p / q_pk : (1.0 - q_p) / (1.0 - q_pk);
    q_env = pow(clamp(q_env, 0.0, 1.0), 0.7);
    float q_ir = 1.0 + (q_hash1(vec3(floor(q_t * 12.0), intensitySeed + globalSeed, 3.0)) - 0.5) * intensityRand * 0.02;
    float q_k = glitchIntensity * 0.01 * q_ir * q_env;
    if (int(triggerMode + 0.5) == 1) q_k *= step(intensityThr * 0.01, q_k);
    q_k *= mix(1.0, gt_event(q_t), clamp(1.0 - q_env * 1.5, 0.0, 1.0) * step(0.001, glitchInterval));
    vec2 q_px = tr_px(uv);
    float q_fr = floor(q_t * 24.0);
    float q_sd = globalSeed * 31.0;
    float q_bs = max(blockSize, 2.0);
    vec3 q_h1 = q_hash3(vec3(floor(q_px / (vec2(max(runLength, 1.0), 1.0) * q_bs)), q_fr + q_sd));
    vec3 q_h2 = q_hash3(vec3(floor(q_px / q_bs), q_fr + q_sd + 7.0));
    float q_bd = blockDamageOn > 0.5 ? max(blockIntensity * 0.01 * q_k, minIntensity * 0.01) : 0.0;
    float q_on1 = step(1.0 - 0.35 * q_bd, q_h1.x);
    float q_on2 = step(1.0 - 0.25 * q_bd, q_h2.x);
    vec2 q_off = vec2((q_h1.y - 0.5) * displacement * q_on1 + (q_h2.y - 0.5) * displacement * 0.3 * q_on2,
                      (q_h2.z - 0.5) * displacement * 0.08 * q_on2) * min(q_k, 2.0);
    vec3 q_hr = q_hash3(vec3(floor(q_px.y / max(q_bs * 0.5, 1.0)), q_fr, q_sd + 3.0));
    q_off.x += step(1.0 - 0.15 * q_k, q_hr.x) * (q_hr.y - 0.5) * displacement * 1.5 * min(q_k, 2.0);
    float q_sw = step(0.5 + (q_h2.z - 0.5) * 0.6 * min(q_k * 2.0, 1.0), q_p);
    vec4 q_c = gt_get(uv - aurea_px_to_uv(q_off), q_sw, rgbSplit * q_k * (0.4 + q_on1 + q_on2));
    vec4 q_u = aurea_unpremultiply(q_c);
    vec3 q_s = q_tosrgb(min(q_u.rgb, vec3(1.0)));
    // damaged blocks: saturation boost, bit crush, pattern and blend
    float q_dm = q_on2 * clamp(q_bd * 2.0, 0.0, 1.0);
    float q_l = dot(q_s, vec3(0.2126, 0.7152, 0.0722));
    vec3 q_ds = clamp(vec3(q_l) + (q_s - q_l) * (1.0 + blockSat * 0.02), 0.0, 1.0);
    float q_lv = mix(256.0, 5.0, q_dm);
    q_ds = floor(q_ds * q_lv + 0.5) / q_lv;
    if (patternAmt > 0.0) {
        float q_pc = max(patternComplexity, 1.0);
        float q_pt = step(0.5, fract((q_px.x + q_px.y * q_h2.y) / max(q_bs / q_pc, 1.0)));
        q_ds = mix(q_ds, mix(q_ds, vec3(q_pt) * q_ds.bgr, patternOpacity * 0.01), step(1.0 - patternAmt * 0.01, q_h2.y) * q_dm);
    }
    int q_bm = int(blockBlend + 0.5);
    vec3 q_bl = q_bm == 1 ? 1.0 - q_ds : (q_bm == 2 ? abs(q_ds - q_s) : (q_bm == 3 ? q_ds.gbr : q_ds));
    q_s = mix(q_s, q_bl, q_dm);
    float q_sl = 0.5 + 0.5 * cos(6.2831853 * q_px.y / 3.0);
    q_s *= 1.0 - scanlines * 0.0035 * clamp(q_k, 0.0, 1.0) * (1.0 - q_sl) * smoothstep(1.2, 2.6, 3.0 * aurea.layer.z);
    vec3 q_hn = q_hash3(vec3(floor(q_px.y * aurea.layer.z), q_fr * 3.0 + 1.0, q_sd));
    if (q_hn.x > 1.0 - 0.02 * q_k) q_s = vec3(q_hash3(vec3(floor(q_px * aurea.layer.z), q_fr + q_sd)).x);
    return vec4(q_tolin(clamp(q_s, 0.0, 1.0)) * q_u.a, q_u.a);
}
"""


def glitch_transition():
    ps = anim_params() + [E("triggerMode", "Trigger Mode", ["Automatic", "Intensity Threshold"], 0),
                          vis(F("intensityThr", "Intensity Trigger Threshold", 30, 0, 100), "triggerMode", 1),
                          I("globalSeed", "Global Seed", 0, 0, 9999), F("glitchIntensity", "Glitch Intensity", 70, 0, 300),
                          F("intensityRand", "Intensity Randomness", 30, 0, 100), I("intensitySeed", "Intensity Seed", 1, 0, 9999),
                          F("glitchInterval", "Glitch Interval", 0.3, 0, 10), F("intervalRand", "Interval Randomness", 40, 0, 100),
                          I("intervalSeed", "Interval Seed", 2, 0, 9999), B("startAtZero", "Start at 0", True),
                          F("glitchDuration", "Glitch Duration", 0.12, 0.01, 5),
                          F("durationRand", "Duration Randomness", 40, 0, 100), I("durationSeed", "Duration Seed", 3, 0, 9999),
                          E("edgeHandling", "Edge Handling", ["Zero", "Tile", "Reflect", "Clamp"], 3),
                          F("peakPos", "Peak Position", 50, 5, 95), F("displacement", "Displacement", 120, 0, 2000),
                          F("rgbSplit", "RGB Split", 10, 0, 300), F("scanlines", "Scanlines", 40, 0, 100),
                          B("blockDamageOn", "Enable Block Damage", True)]
    ps += visall([F("blockIntensity", "Block Damage Intensity", 60, 0, 300), F("minIntensity", "Minimum Intensity", 0, 0, 100),
                  F("runLength", "Block Run Length", 4, 1, 32), F("blockSize", "Block Size", 24, 2, 400),
                  F("blockSat", "Block Saturation", 40, -100, 200),
                  E("blockBlend", "Block Blend Mode", ["Normal", "Invert", "Difference", "Channel Swap"], 1),
                  F("patternAmt", "Pattern Amount", 20, 0, 100), F("patternComplexity", "Pattern Complexity", 4, 1, 32),
                  F("patternOpacity", "Pattern Opacity", 60, 0, 100)], "blockDamageOn", True)
    presets = [{"id": "digital", "name": "Digital Break", "set": {}},
               {"id": "heavy", "name": "Heavy Corruption", "set": {"glitchIntensity": 200, "blockSize": 48}},
               {"id": "subtle", "name": "Subtle Jitter", "set": {"glitchIntensity": 40, "blockDamageOn": False}}]
    return fx("glitch-transition", "CX Glitch Transition", "BCC Glitch Transition",
              "Digital glitch transition: intensity with randomness and an adjustable peak, automatic or threshold "
              "triggering, glitch events with interval / duration randomness and seeds, edge handling, displaced "
              "macroblocks in runs, row tearing, per-block switch from A to B, RGB split, block damage (saturation, "
              "bit crush, patterns, four blend modes), scanlines and noise rows.",
              ps, single(GLITCH), margin=64, presets=presets)


# ================================================================ Burnt Film
BURN = r"""
vec3 bf_heat(float q_h) {
    vec3 q_c = mix(vec3(0.5, 0.04, 0.0), vec3(1.0, 0.35, 0.03), smoothstep(0.0, 0.5, q_h));
    q_c = mix(q_c, vec3(1.0, 0.85, 0.55), smoothstep(0.55, 1.0, q_h));
    return q_c * (0.3 + 3.5 * q_h * q_h);
}
vec4 aurea_main(vec2 uv) {
    float q_p = tr_p();
    vec2 q_px = tr_px(uv);
    vec2 q_o = aurea_layer_uv(burnOrigin) * aurea.layer.xy;
    float q_sc = max(burnScale, 1.0);
    vec3 q_q = vec3(q_px / q_sc, randomSeed * 7.0 + 0.5 + aurea.time.x * burnEvolve * 0.1);
    vec2 q_w = vec2(q_fbm(q_q + vec3(5.2, 1.3, 0.0), 4, 0.5, 2.0), q_fbm(q_q + vec3(1.7, 9.2, 0.0), 4, 0.5, 2.0));
    float q_n = q_fbm(q_q + vec3(q_w * 1.6, 0.0), int(clamp(burnDetail, 1.0, 8.0) + 0.5), 0.5, 2.0) * 0.5 + 0.5;
    float q_dist = length(q_px - q_o) / length(aurea.layer.xy);
    int q_bm = int(burnMap + 0.5);
    float q_base = q_dist * 1.2;
    float q_g0w = 1.2 / length(aurea.layer.xy);
    if (q_bm == 1 && burnLayer_connected) { q_base = 1.0 - texture(burnLayer, aurea_layer_uv(uv)).a; q_g0w = 0.6 / q_sc; }
    else if (q_bm == 2 && burnLayer_connected) { q_base = dot(texture(burnLayer, aurea_layer_uv(uv)).rgb, vec3(0.2126, 0.7152, 0.0722)); q_g0w = 0.6 / q_sc; }
    float q_ow = originWeight * 0.01;
    float q_f = mix(q_n, q_base, q_ow);
    float q_th = mix(-0.12, 1.25, q_p);
    float q_g0 = (1.0 - q_ow) * 0.9 / q_sc + q_ow * q_g0w;
    float q_e = (q_f - q_th) / max(q_g0, 1e-7);
    float q_ea = (q_f - q_th) / max(fwidth(q_f), 1e-7) * tr_fp();
    float q_ew = max(edgeWidth, 0.2);
    float q_mb = tr_mask(q_ea, 1.0);
    vec4 q_a = tr_a(uv);
    vec4 q_u = aurea_unpremultiply(q_a);
    float q_sc2 = exp(-max(q_e, 0.0) / (q_ew * scorchWidth * 0.14));
    vec3 q_rgb = q_u.rgb * mix(vec3(1.0), scorchColor.rgb, q_sc2 * 0.8 * scorchAmt * 0.01);
    float q_ch = 1.0 - smoothstep(q_ew * 1.0, q_ew * 4.0, q_e);
    q_rgb = mix(q_rgb, charColor.rgb * 0.6, q_ch * 0.92);
    float q_hot = exp(-max(q_e, 0.0) / q_ew) * (1.0 - q_mb);
    float q_sp = smoothstep(0.72, 0.9, q_noise01(vec3(q_px / max(q_ew * 1.5, 1.0), aurea.time.x * 3.0))) * q_ch * sparks * 0.01;
    vec3 q_tc = burnColor.rgb / max(max(burnColor.r, max(burnColor.g, burnColor.b)), 1e-3);
    vec3 q_em = bf_heat(clamp(q_hot, 0.0, 1.0)) * q_tc * glowIntensity * 0.01 * (q_hot + q_sp * 0.6);
    vec4 q_ac = vec4(q_rgb * q_u.a, q_u.a);
    vec4 q_c = mix(q_ac, tr_b(uv), q_mb);
    q_c.rgb += q_em * max(q_u.a, 0.0) * (1.0 - q_mb * 0.7);
    return q_c;
}
"""


def burnt_film():
    ps = anim_params() + [E("burnMap", "Burn Map", ["None", "Alpha Layer", "Luma Gradient"], 0),
                          LI("burnLayer", "Burn Map Layer"), PT("burnOrigin", "Burn Origin", (0.5, 0.5)),
                          F("originWeight", "Origin Weight", 50, 0, 100), F("burnScale", "Burn Scale", 260, 5, 4000),
                          F("burnDetail", "Burn Detail", 6, 1, 8), F("burnEvolve", "Burn Evolution", 0, 0, 10),
                          F("edgeWidth", "Edge Width", 8, 0.2, 200), C("burnColor", "Burn Color", "#FF8A2A"),
                          F("glowIntensity", "Glow Intensity", 100, 0, 600), F("sparks", "Sparks", 100, 0, 200),
                          C("charColor", "Char Color", "#2E1D10"), C("scorchColor", "Scorch Color", "#8C5226"),
                          F("scorchAmt", "Scorch Amount", 100, 0, 100), F("scorchWidth", "Scorch Width", 100, 1, 400),
                          I("randomSeed", "Random Seed", 0, 0, 9999)]
    presets = [{"id": "projector", "name": "Projector Burn", "set": {"originWeight": 70}},
               {"id": "embers", "name": "Wild Embers", "set": {"glowIntensity": 250, "sparks": 200, "edgeWidth": 14}},
               {"id": "fine", "name": "Fine Edge", "set": {"burnScale": 120, "edgeWidth": 4}}]
    return fx("burnt-film", "CX Burnt Film", "BCC Burnt Film",
              "Film burn-through: a domain-warped fractal burn front, optionally steered by an origin, an alpha "
              "layer or a luma gradient, measured in layer px, with blackbody embers, sparks in a charred band and a "
              "browned scorch zone ahead, detail, evolution and seed, revealing B through anti-aliased holes.",
              ps, single(BURN), margin=16, presets=presets)


# ================================================================ Blur Dissolve
def blur_dissolve():
    g = G()
    P = "tr_p()"
    dur = "max(dissolveDur * 0.01, 0.01)"
    sa = f"(blurAmt * smoothstep(0.0, 0.5 + 0.5 * {dur}, {P}))"
    sb = f"(blurAmt * (1.0 - smoothstep(0.5 - 0.5 * {dur}, 1.0, {P})))"
    asp = "0.5 * log(max(blurX, 1.0) / max(blurY, 1.0))"
    ga, ia = gauss_stack(g, "ba", sa, "aurea_source", clamp_expr="int(edgeMode + 0.5) != 0", aspect=asp, prelude=TR)
    g.add(TR + """
vec4 aurea_main(vec2 uv) {
    int q_e = int(edgeMode + 0.5);
    vec2 q_l = aurea_layer_uv(uv);
    if (q_e == 1) q_l = clamp(q_l, 0.0, 1.0); else if (q_e == 2) q_l = 1.0 - abs(1.0 - mod(q_l, 2.0));
    return tr_b(aurea_uv_from_layer(q_l));
}""", "bdst", 1.0)
    gb, ib = gauss_stack(g, "bb", sb, "bdst", aspect=asp, prelude=TR)
    final = ga + gb.replace(TR, "", 1) + f"""
vec4 aurea_main(vec2 uv) {{
    float q_p = tr_p();
    float q_h = 0.5 * {dur} + 1e-3;
    float q_mid = tr_ease(clamp((q_p - (0.5 - q_h)) / (2.0 * q_h), 0.0, 1.0), easeMid * 0.01, easeMid * 0.01);
    vec4 q_c = mix(ba_blur(uv), bb_blur(uv), q_mid);
    // colour correction peaks mid-way
    float q_bell = sin(3.14159265 * q_p);
    vec4 q_u = aurea_unpremultiply(q_c);
    vec3 q_cc = {cc_expr("q_u.rgb")};
    q_u.rgb = mix(q_u.rgb, q_cc, q_bell);
    return vec4(q_u.rgb * q_u.a, q_u.a);
}}
"""
    ps = anim_params() + [E("blurQuality", "Blur Quality", ["Box", "Pyramid", "Pyramid Smoother", "Gaussian"], 3),
                          F("blurAmt", "Blur", 40, 0, 800), F("blurX", "Blur X", 100, 1, 400), F("blurY", "Blur Y", 100, 1, 400),
                          E("edgeMode", "Edge Mode", ["Transparent", "Repeat", "Reflect"], 1)] + cc_group("cc") + \
        [F("easeMid", "Ease Mid", 0, 0, 100), F("dissolveDur", "Dissolve Duration", 60, 1, 100)]
    presets = [{"id": "dreamy", "name": "Dreamy", "set": {"blurAmt": 80, "ccBri": 15}},
               {"id": "quick", "name": "Quick Cut Blur", "set": {"dissolveDur": 15}},
               {"id": "horizontal", "name": "Horizontal Smear", "set": {"blurX": 300, "blurY": 20}}]
    return fx("blur-dissolve", "CX Blur Dissolve", "BCC Blur Dissolve",
              "A blurs out while B comes into focus, each with the exact-sigma gaussian stack (any radius, X / Y "
              "aspect), crossfaded over an adjustable dissolve duration with ease in / mid / out, edge modes so "
              "full-frame layers keep their borders, and a colour correction group that peaks mid-way.",
              ps, g.final(final, ia + ib), margin=128, presets=presets)


# ================================================================ Film Dissolve
FILM_DISSOLVE = r"""
vec4 aurea_main(vec2 uv) {
    float q_p = tr_p();
    vec4 q_a = max(tr_a(uv), vec4(0.0)); vec4 q_b = max(tr_b(uv), vec4(0.0));
    float q_k = 1.0 + filmResponse * 0.015;
    vec3 q_c = pow(mix(pow(q_a.rgb, vec3(q_k)), pow(q_b.rgb, vec3(q_k)), q_p), vec3(1.0 / q_k));
    float q_al = mix(q_a.a, q_b.a, q_p);
    float q_bell = sin(q_p * 3.14159265);
    q_c *= exp2(midBrightness * q_bell);
    float q_l = dot(q_c, vec3(0.2126, 0.7152, 0.0722));
    q_c = mix(q_c, vec3(q_l), midDesat * 0.01 * q_bell);
    vec3 q_tc = midTint.rgb / max(dot(midTint.rgb, vec3(0.2126, 0.7152, 0.0722)), 0.05);
    q_c = mix(q_c, q_c * q_tc, midTintAmt * 0.01 * q_bell);
    if (grainAmt > 0.0) {
        float q_g = q_noise(vec3(gl_FragCoord.xy / max(grainSize, 0.5), floor(aurea.time.y) * 1.7));
        q_c *= 1.0 + q_g * grainAmt * 0.004 * q_bell;
    }
    q_c *= 1.0 + (q_hash1(vec3(floor(aurea.time.y), 5.0, 2.0)) - 0.5) * flicker * 0.004 * q_bell;
    return vec4(max(q_c, 0.0), q_al);
}
"""


def film_dissolve():
    ps = anim_params() + [F("filmResponse", "Film Response", 60, 0, 100), F("midBrightness", "Mid Brightness", 0, -2, 2),
                          F("midDesat", "Mid Desaturation", 0, 0, 100), C("midTint", "Mid Tint Color", "#FFD8A8"),
                          F("midTintAmt", "Mid Tint Amount", 0, 0, 100), F("grainAmt", "Grain", 0, 0, 100),
                          F("grainSize", "Grain Size", 1.2, 0.5, 8), F("flicker", "Flicker", 0, 0, 100)]
    presets = [{"id": "optical", "name": "Optical Printer", "set": {"grainAmt": 30, "flicker": 20}},
               {"id": "bright", "name": "Bright Mid", "set": {"midBrightness": 0.6}},
               {"id": "sepia", "name": "Sepia Pass", "set": {"midTintAmt": 60, "midDesat": 50}}]
    return fx("film-dissolve", "CX Film Dissolve", "BCC Film Dissolve",
              "Optical-printer dissolve: the two exposures are mixed in a power domain (film response) so the "
              "highlights of B print through first and A's shadows hold, with mid-point brightness, desaturation, "
              "tint, grain and flicker that peak half-way.",
              ps, single(FILM_DISSOLVE), presets=presets)


# ================================================================ Cross Zoom
def cross_zoom():
    g = G()
    P = "tr_p()"
    ov = "clamp(zoomOverlap * 0.01, 0.0, 0.9)"
    pa = f"clamp({P} / (0.5 + 0.5 * {ov}), 0.0, 1.0)"
    pb = f"clamp(({P} - 0.5 + 0.5 * {ov}) / (0.5 + 0.5 * {ov}), 0.0, 1.0)"
    za = f"exp2(masterZoom * 0.01 * outZoom * 0.01 * 4.0 * q_ease5({pa}))"
    zb = f"exp2(masterZoom * 0.01 * inZoom * 0.01 * 4.0 * (1.0 - q_ease5({pb})))"
    cb = "(lockCenters > 0.5 ? outCenter : inCenter)"
    g.add(TR + f"""
vec4 aurea_main(vec2 uv) {{
    vec2 q_c = aurea_layer_uv(outCenter); vec2 q_lp = aurea_layer_uv(uv);
    vec2 q_z = vec2({za}) * vec2(exp(outAspect * 0.01), exp(-outAspect * 0.01));
    return tr_a(aurea_uv_from_layer(q_c + (q_lp - q_c) / q_z));
}}""", "cza", 1.0)
    g.add(TR + f"""
vec4 aurea_main(vec2 uv) {{
    vec2 q_c = aurea_layer_uv({cb}); vec2 q_lp = aurea_layer_uv(uv);
    vec2 q_z = vec2({zb}) * vec2(exp(inAspect * 0.01), exp(-inAspect * 0.01));
    return tr_b(aurea_uv_from_layer(q_c + (q_lp - q_c) / q_z));
}}""", "czb", 1.0)
    # blur follows the zoom speed (shutter angle) unless adaptive is off
    sp = "(adaptiveMB > 0.5 ? 1.0 : 0.6)"
    ba = f"(motionBlur > 0.5 ? clamp(shutterAngle / 360.0 * masterZoom * 0.01 * outZoom * 0.01 * 0.9 * 4.0 * {sp} * (30.0 * {pa} * {pa} * (1.0 - {pa}) * (1.0 - {pa}) / 1.875), 0.0, 0.95) : 0.0)"
    bb = f"(motionBlur > 0.5 ? clamp(shutterAngle / 360.0 * masterZoom * 0.01 * inZoom * 0.01 * 0.9 * 4.0 * {sp} * (30.0 * {pb} * {pb} * (1.0 - {pb}) * (1.0 - {pb}) / 1.875), 0.0, 0.95) : 0.0)"
    ra = radial_chain(g, "rza", "cza", "outCenter", ba, "zoom", scale=1.0, active=f"{ba} > 0.002", centered=True, prelude=TR)
    rb = radial_chain(g, "rzb", "czb", cb, bb, "zoom", scale=1.0, active=f"{bb} > 0.002", centered=True, prelude=TR)
    final = TR + f"""
vec4 aurea_main(vec2 uv) {{
    float q_p = tr_p();
    float q_h = max(dissolveDur * 0.005, 0.005);
    vec4 q_c = mix(texture({ra}, uv), texture({rb}, uv), smoothstep(0.5 - q_h, 0.5 + q_h, q_p));
    float q_f = flashAmount * 0.01 * exp(-pow((q_p - 0.5) / 0.07, 2.0));
    q_c.rgb *= exp2(q_f * 2.0);
    return q_c;
}}
"""
    ps = anim_params() + [F("masterZoom", "Master Zoom", 100, 0, 400), F("outZoom", "Outgoing Zoom", 50, 0, 400),
                          F("inZoom", "Incoming Zoom", 50, 0, 400), F("outAspect", "Outgoing Aspect", 0, -100, 100),
                          F("inAspect", "Incoming Aspect", 0, -100, 100), F("zoomOverlap", "Zoom Overlap", 0, 0, 90),
                          B("lockCenters", "Lock Centers to Outgoing", True), PT("outCenter", "Outgoing Zoom Center", (0.5, 0.5)),
                          vis(PT("inCenter", "Incoming Zoom Center", (0.5, 0.5)), "lockCenters", False),
                          B("motionBlur", "Motion Blur", True), F("shutterAngle", "Shutter Angle", 180, 0, 720),
                          B("adaptiveMB", "Adaptive Motion Blur", True), F("dissolveDur", "Dissolve Duration", 8, 0, 100),
                          F("flashAmount", "Flash", 40, 0, 300)]
    presets = [{"id": "punch", "name": "Punch In", "set": {"masterZoom": 150, "flashAmount": 80}},
               {"id": "soft", "name": "Soft Zoom", "set": {"dissolveDur": 40, "flashAmount": 0}},
               {"id": "stretch", "name": "Stretch Zoom", "set": {"outAspect": 40, "inAspect": -40}}]
    return fx("cross-zoom", "CX Cross Zoom", "BCC Cross Zoom",
              "Zooms into A (eased exponential zoom) and back out onto B: master, outgoing and incoming zoom, "
              "aspects, overlap, separate or locked centres, radial motion blur that follows the zoom speed with a "
              "shutter angle (3-pass chain, 4096 effective samples), dissolve duration and a flash at the cut.",
              ps, g.final(final, [ra, rb]), presets=presets)


# ================================================================ Swish Pan
def swish_pan():
    g = G()
    d = "vec2(sin(panDir), -cos(panDir))"
    ext = "(abs(sin(panDir)) * aurea.layer.x + abs(cos(panDir)) * aurea.layer.y)"
    g.add(TR + f"""
vec4 aurea_main(vec2 uv) {{
    float q_p = tr_p();
    float q_e = invertWipe > 0.5 ? -1.0 : 1.0;
    vec2 q_d = {d} * q_e;
    float q_tot = {ext} * (1.0 + separation * 0.01);
    vec2 q_oa = q_d * q_p * q_tot;
    vec2 q_ob = q_oa - q_d * q_tot;
    vec2 q_r = vec2(0.0, rollSpeed * 0.01 * sin(3.14159265 * q_p) * aurea.layer.y * 0.2);
    vec4 q_c = tr_a(uv - aurea_px_to_uv(q_oa + q_r)) + tr_b(uv - aurea_px_to_uv(q_ob + q_r));
    if (useBg > 0.5) q_c += vec4(bgColor.rgb, 1.0) * (1.0 - q_c.a);
    return q_c;
}}""", "sw", 1.0)
    ln = f"(blurAmt * 0.01 * 0.35 * {ext} * (1.0 + separation * 0.01) * 30.0 * tr_p() * tr_p() * (1.0 - tr_p()) * (1.0 - tr_p()))"
    out = dir_chain(g, "swb", "sw", d, ln, scale=1.0, centered=True, prelude=TR)
    pb = dir_chain(g, "swp", out, "vec2(cos(panDir), sin(panDir))", f"{ln} * perpBlur * 0.01", scale=1.0, centered=True, prelude=TR, passes=2)
    final = TR + f"""
vec4 aurea_main(vec2 uv) {{
    vec4 q_c = texture({pb}, uv);
    float q_bell = sin(3.14159265 * tr_p());
    vec4 q_u = aurea_unpremultiply(q_c);
    q_u.rgb = mix(q_u.rgb, {cc_expr("q_u.rgb")}, q_bell);
    return vec4(q_u.rgb * q_u.a, q_u.a);
}}
"""
    ps = anim_params() + [B("invertWipe", "Invert Wipe", False), A("panDir", "Pan Direction", 90),
                          F("rollSpeed", "Roll Speed", 0, -100, 100), F("separation", "Separation", 0, 0, 100),
                          B("useBg", "Use Colored Background", False),
                          vis(C("bgColor", "Background Color", "#000000"), "useBg", True),
                          E("blurQuality", "Blur Quality", ["Box", "Pyramid", "Pyramid Smoother", "Gaussian"], 3),
                          F("blurAmt", "Blur", 80, 0, 300), F("perpBlur", "Perpendicular Blur", 0, 0, 100)] + cc_group("cc")
    for p in ps:
        if p["id"] == "easeIn":
            p["default"] = 100
        if p["id"] == "easeOut":
            p["default"] = 100
    presets = [{"id": "whip", "name": "Whip Pan", "set": {}},
               {"id": "vertical", "name": "Vertical Whip", "set": {"panDir": 0}},
               {"id": "gap", "name": "Gap Pan", "set": {"separation": 30, "useBg": True}}]
    return fx("swish-pan", "CX Swish Pan", "BCC Swish Pan",
              "Whip pan: A slides out and B slides in along any direction (eased, invertible) with separation, "
              "optional coloured background and roll, a motion blur whose length follows the speed (4-pass "
              "directional chain, 4096 effective samples) plus perpendicular blur, and a mid-way colour correction.",
              ps, g.final(final, [pb]), presets=presets)


# ================================================================ Wipes
LINEAR_WIPE = r"""
vec4 aurea_main(vec2 uv) {
    float q_p = invertWipe > 0.5 ? 1.0 - tr_p() : tr_p();
    vec2 q_px = tr_px(uv);
    float q_ang = wipeAngle + aurea.time.x * rotRate * 0.0174533;
    vec2 q_d = vec2(sin(q_ang), -cos(q_ang));
    vec2 q_l = aurea.layer.xy;
    float q_s0 = min(min(0.0, dot(vec2(q_l.x, 0.0), q_d)), min(dot(vec2(0.0, q_l.y), q_d), dot(q_l, q_d)));
    float q_s1 = max(max(0.0, dot(vec2(q_l.x, 0.0), q_d)), max(dot(vec2(0.0, q_l.y), q_d), dot(q_l, q_d)));
    float q_pad = 0.5 * max(softness, tr_fp()) + patAmt + abs(infInt) * 0.5 + 1.0;
    float q_e = mix(q_s0 - q_pad, q_s1 + q_pad, q_p);
    float q_dd = tw_dist(dot(q_px, q_d) - q_e, q_px);
    float q_m = tr_mask(q_dd, softness);
    if (invertWipe > 0.5) q_m = 1.0 - q_m;
    return tw_out(q_m, uv, invertWipe > 0.5 ? -q_dd : q_dd);
}
"""
RADIAL_WIPE = r"""
vec4 aurea_main(vec2 uv) {
    float q_p = invertWipe > 0.5 ? 1.0 - tr_p() : tr_p();
    vec2 q_px = tr_px(uv);
    vec2 q_c0 = aurea_layer_uv(center) * aurea.layer.xy;
    vec2 q_v = q_px - q_c0;
    float q_rot = rotation + aurea.time.x * rotRate * 0.0174533;
    vec2 q_sd = vec2(cos(q_rot), sin(q_rot));
    q_v += q_sd * dot(q_v, q_sd) * (exp(-stretch * 0.01) - 1.0);
    float q_dd;
    if (int(wipeShape + 0.5) == 0) {
        float q_need = 0.0;
        for (int q_i = 0; q_i < 4; ++q_i) {
            vec2 q_k = vec2(float(q_i - 2 * (q_i / 2)), float(q_i / 2)) * aurea.layer.xy - q_c0;
            q_need = max(q_need, length(q_k + q_sd * dot(q_k, q_sd) * (exp(-stretch * 0.01) - 1.0)));
        }
        float q_pad = 0.5 * max(softness, tr_fp()) + patAmt + 1.0;
        float q_r = mix(startRadius, q_need + q_pad, q_p);
        q_dd = length(q_v) - q_r;
    } else {
        float q_th = atan(q_v.x, -q_v.y);
        float q_ph = q_p * 6.2831853;
        float q_rel = mod(q_th - q_rot + 3.14159265, 6.2831853) - 3.14159265;
        float q_dl = abs(q_rel) - 0.5 * q_ph;
        q_dd = length(q_v) * sin(clamp(q_dl, -1.5707963, 1.5707963));
        if (q_p >= 0.9999) q_dd = -1e4;
    }
    if (q_p <= 0.0001) q_dd = 1e4;
    float q_sc = scaleOthers > 0.5 ? max(startRadius, 1.0) / 100.0 : 1.0;
    q_dd = tw_dist(q_dd / q_sc, q_px) * q_sc;
    float q_m = tr_mask(q_dd, softness);
    if (invertWipe > 0.5) q_m = 1.0 - q_m;
    return tw_out(q_m, uv, invertWipe > 0.5 ? -q_dd : q_dd);
}
"""
RECT_WIPE = r"""
float rw_sd(vec2 q_q, vec2 q_h, float q_rr) {
    vec2 q_d = abs(q_q) - q_h + q_rr;
    return length(max(q_d, 0.0)) + min(max(q_d.x, q_d.y), 0.0) - q_rr;
}
vec4 aurea_main(vec2 uv) {
    float q_p = invertWipe > 0.5 ? 1.0 - tr_p() : tr_p();
    vec2 q_c0 = aurea_layer_uv(center) * aurea.layer.xy;
    vec2 q_px = tr_px(uv);
    vec2 q_v = q_px - q_c0;
    float q_rot = rotation + aurea.time.x * rotRate * 0.0174533;
    float q_cs = cos(q_rot); float q_sn = sin(q_rot);
    vec2 q_q = vec2(q_cs * q_v.x + q_sn * q_v.y, -q_sn * q_v.x + q_cs * q_v.y);
    float q_as = scaleAspect > 0.5 ? aurea.layer.x / aurea.layer.y : 1.0;
    vec2 q_asp = vec2(max(rwAspect * 0.01 * q_as, 0.01), 1.0);
    int q_ds = int(distortion + 0.5);
    float q_rn = length(q_q) / max(length(aurea.layer.xy) * 0.5, 1.0);
    if (q_ds == 1) q_q *= 1.0 + 0.4 * q_rn;
    else if (q_ds == 2) q_q *= 1.0 / (1.0 + 0.4 * q_rn);
    else if (q_ds == 3) q_q = fl_rot2t(q_q, q_rn * 1.2 * (1.0 - q_p));
    float q_need = 0.0;
    for (int q_i = 0; q_i < 4; ++q_i) {
        vec2 q_k = vec2(float(q_i - 2 * (q_i / 2)), float(q_i / 2)) * aurea.layer.xy - q_c0;
        vec2 q_kr = vec2(q_cs * q_k.x + q_sn * q_k.y, -q_sn * q_k.x + q_cs * q_k.y);
        q_need = max(q_need, max(abs(q_kr.x) / q_asp.x, abs(q_kr.y)));
    }
    float q_pad = 0.5 * max(softness, tr_fp()) + patAmt + 1.0;
    float q_t = mix(startWidth * 0.5, q_need * (1.0 + roundness * 0.0042) * (q_ds == 1 ? 1.4 : 1.0) + q_pad, q_p);
    float q_rr = roundness * 0.01 * q_t * min(q_asp.x, 1.0);
    float q_dd = rw_sd(q_q, q_t * q_asp, q_rr);
    if (gradOn > 0.5) q_dd += dot(q_v, vec2(cos(gradAngle), sin(gradAngle))) * gradAmt * 0.01;
    q_dd = tw_dist(q_dd, q_px);
    float q_m = tr_mask(q_dd, softness);
    if (invertWipe > 0.5) q_m = 1.0 - q_m;
    if (tr_p() <= 0.0001) q_m = invertWipe > 0.5 ? 1.0 : 0.0;
    return tw_out(q_m, uv, invertWipe > 0.5 ? -q_dd : q_dd);
}
"""


def linear_wipe():
    ps = anim_params() + [B("invertWipe", "Invert Wipe", False), A("wipeAngle", "Wipe Direction", 90),
                          F("rotRate", "Rotation Rate", 0, -720, 720), F("softness", "Softness", 20, 0, 4000)] + wipe_params()
    presets = [{"id": "soft", "name": "Soft Edge", "set": {"softness": 200}},
               {"id": "bordered", "name": "Bordered", "set": {"bordersOn": True, "b2On": True}},
               {"id": "ragged", "name": "Ragged Edge", "set": {"patType": 2, "patAmt": 60, "softness": 4}}]
    return fx("linear-wipe", "CX Linear Wipe", "BCC Linear Wipe",
              "Straight wipe at any direction (with a rotation rate): a signed distance in layer px that travels "
              "exactly across the layer, softness down to one pixel, three stacked borders with thickness, opacity, "
              "colour, softness, balance and offset under master controls, edge patterns, an influence map, "
              "background layer / colour / transparent and a matte output.",
              ps, single(LINEAR_WIPE, True), presets=presets)


def radial_wipe():
    ps = anim_params() + [B("invertWipe", "Invert Wipe", False), E("wipeShape", "Wipe Shape", ["Circle", "Clock"], 0),
                          PT("center", "Center", (0.5, 0.5)), F("startRadius", "Radius", 0, 0, 4000),
                          B("scaleOthers", "Scale Others to Radius", False), F("softness", "Softness", 10, 0, 2000),
                          F("stretch", "Stretch", 0, -200, 200), A("rotation", "Rotation", 0),
                          F("rotRate", "Rotation Rate", 0, -720, 720)] + wipe_params()
    presets = [{"id": "iris", "name": "Iris Open", "set": {}},
               {"id": "close", "name": "Iris Close", "set": {"invertWipe": True}},
               {"id": "clock", "name": "Clock", "set": {"wipeShape": 1}},
               {"id": "ring", "name": "Glowing Ring", "set": {"bordersOn": True, "b1Col": "#FFB347", "b1T": 14, "b1Soft": 8}}]
    return fx("radial-wipe", "CX Radial Wipe", "BCC Radial Wipe",
              "Circular iris (or clock) wipe from a centre: start radius, stretch at a rotation, rotation rate, "
              "softness, invert, scale-others-to-radius, the shared three-border group, edge patterns, influence "
              "map, background modes and a matte output; the circle grows to reach the farthest corner exactly.",
              ps, single(RADIAL_WIPE, True), presets=presets)


def rectangular_wipe():
    ps = anim_params() + [B("invertWipe", "Invert Wipe", False), PT("center", "Center", (0.5, 0.5)),
                          F("startWidth", "Width", 0, 0, 4000), F("softness", "Softness", 10, 0, 2000),
                          F("rwAspect", "Aspect", 100, 5, 2000), B("scaleAspect", "Scale Aspect to Image", True),
                          A("rotation", "Rotation", 0), F("rotRate", "Rate", 0, -720, 720),
                          F("roundness", "Roundness", 0, 0, 100),
                          E("distortion", "Distortion", ["None", "Pinch", "Bulge", "Twist"], 0),
                          B("gradOn", "Gradient On", False)]
    ps += visall([F("gradAmt", "Gradient Amount", 30, -100, 100), A("gradAngle", "Gradient Angle", 0)], "gradOn", True)
    ps += wipe_params()
    presets = [{"id": "box", "name": "Box Open", "set": {}},
               {"id": "rounded", "name": "Rounded", "set": {"roundness": 40}},
               {"id": "twist", "name": "Twist In", "set": {"distortion": 3}},
               {"id": "close", "name": "Box Close", "set": {"invertWipe": True}}]
    return fx("rectangular-wipe", "CX Rectangular Wipe", "BCC Rectangular Wipe",
              "Box wipe from a centre: rounded-box signed distance in px with start width, aspect (optionally scaled "
              "to the image), roundness, rotation and rate, pinch / bulge / twist distortion, a gradient that slants "
              "the progression, softness, invert, three stacked borders, patterns, influence map, background modes "
              "and a matte output; sized to reach the farthest corner exactly.",
              ps, single(RECT_WIPE, True), presets=presets)


# ================================================================ Pixel Dissolve
PIXEL_DISSOLVE = r"""
vec4 aurea_main(vec2 uv) {
    float q_p = tr_p();
    vec2 q_px = tr_px(uv);
    vec2 q_bs = vec2(max(blockSize * exp(blockAspect * 0.01), 1.0), max(blockSize * exp(-blockAspect * 0.01), 1.0));
    vec2 q_cell = floor(q_px / q_bs);
    vec3 q_h = q_hash3(vec3(q_cell, randomSeed * 13.0 + 1.0));
    vec2 q_cc = (q_cell + 0.5) * q_bs / aurea.layer.xy;
    int q_m = int(pattern + 0.5);
    float q_rs = randomSpread * 0.01;
    float q_v = q_h.x;
    if (q_m == 1) q_v = q_cc.x;
    else if (q_m == 2) q_v = 1.0 - q_cc.x;
    else if (q_m == 3) q_v = q_cc.y;
    else if (q_m == 4) q_v = clamp(length((q_cc - 0.5) * vec2(aurea.layer.x / aurea.layer.y, 1.0)) / 1.02, 0.0, 1.0);
    else if (q_m == 5) q_v = (q_cc.x + q_cc.y) * 0.5;
    else if (q_m == 6) q_v = dot(q_tosrgb(min(aurea_unpremultiply(texture(aurea_source, aurea_uv_from_layer(q_cc))).rgb, vec3(1.0))), vec3(0.2126, 0.7152, 0.0722));
    if (q_m != 0) q_v = clamp(q_v * (1.0 - q_rs) + q_h.x * q_rs, 0.0, 1.0);
    float q_s = softness * 0.005;
    float q_m2 = smoothstep(q_v - q_s - 1e-4, q_v + q_s + 1e-4, q_p * (1.0 + 2.0 * q_s) - q_s);
    vec4 q_c = mix(tr_a(uv), tr_b(uv), q_m2);
    // blocks flash a colour while they switch
    float q_fl = 1.0 - abs(q_m2 * 2.0 - 1.0);
    q_c = mix(q_c, vec4(flashColor.rgb, 1.0), flashAmt * 0.01 * q_fl * step(0.001, q_fl));
    if (blockBorder > 0.0) {
        vec2 q_f = abs(fract(q_px / q_bs) - 0.5) * q_bs;
        float q_e = max(q_f.x / q_bs.x, q_f.y / q_bs.y) * 2.0;
        q_c.rgb *= 1.0 - blockBorder * 0.01 * q_fl * smoothstep(0.85, 1.0, q_e);
    }
    return q_c;
}
"""


def pixel_dissolve():
    ps = anim_params() + [F("blockSize", "Block Size", 12, 1, 800), F("blockAspect", "Block Aspect", 0, -200, 200),
                          E("pattern", "Pattern", ["Random", "Left to Right", "Right to Left", "Top to Bottom", "Radial",
                                                   "Diagonal", "Luma"], 0),
                          F("randomSpread", "Random Spread", 15, 0, 100), F("softness", "Softness", 5, 0, 100),
                          C("flashColor", "Flash Color", "#FFFFFF"), F("flashAmt", "Flash Amount", 0, 0, 100),
                          F("blockBorder", "Block Border", 0, 0, 100), I("randomSeed", "Random Seed", 0, 0, 9999)]
    presets = [{"id": "digital", "name": "Digital Dissolve", "set": {"blockSize": 6}},
               {"id": "mosaic-sweep", "name": "Mosaic Sweep", "set": {"pattern": 1, "blockSize": 40, "softness": 20}},
               {"id": "luma", "name": "Luma Blocks", "set": {"pattern": 6, "blockSize": 16, "flashAmt": 40}}]
    return fx("pixel-dissolve", "CX Pixel Dissolve", "BCC Pixel Dissolve",
              "Blocks switch from A to B in random, directional, radial, diagonal or luma order with a random spread, "
              "block size and aspect, hard or soft per-block fades, a colour flash and edge darkening while each "
              "block switches, and a seed.",
              ps, single(PIXEL_DISSOLVE), presets=presets)


EFFECTS = [flash(), glitch_transition(), burnt_film(), blur_dissolve(), film_dissolve(), cross_zoom(), swish_pan(),
           linear_wipe(), radial_wipe(), rectangular_wipe(), pixel_dissolve()]
