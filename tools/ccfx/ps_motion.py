"""Pixel Sorter Studio temporal tools: Motion Mosh, Motion Extractor and PixelGalactic counterparts.

Frame access in AUREA: an effect sees the current frame, its own previous OUTPUT (history) and other layers. A layer
input that holds the same clip one frame (or N frames) later in the comp therefore gives the previous source frame.

Motion Mosh: datamosh as a codec does it. Optical flow (coarse-to-fine block search shared with the RX suite) gives,
for every pixel, where it was in the reference frame; vectors are quantised to macroblocks. A P-frame is decoded
on top of the previous OUTPUT instead of the real previous frame (the dropped I-frame): out = warp(history, v) +
residual, where the residual is the real change (current - warp(previous source, v)) when the previous-frame layer
is connected. Skip blocks keep stale content, vectors can be amplified (bloom), jittered and split per channel,
blocks can fail, and I-frames can be inserted by checkbox, interval or start time.

Motion Extractor: the classic invert-and-blend trick (current frame over an inverted, time-offset copy at 50%) plus
difference, signed difference, motion colour, motion matte and optical-flow direction views, with gain, threshold,
denoise, luma/colour, background and tint options.

PixelGalactic: block-based feedback trails. The previous output is pixelated into a block buffer, every block drifts
by a global vector plus per-block random and noise-field drift, channels can drift separately, the trail can swirl,
zoom, shift hue and decay by a trail length in frames, and the current frame is keyed into it by luminance.
"""
from lib import F, I, A, PT, C, B, E, LI, vis
from px_common import G, PX, fx
from rx_motion import flow_graph, flow_params, FLOWVIS

HIST = r"""
vec4 ps_hist(vec2 q_u) {
#ifdef AUREA_HISTORY
    return texture(aurea_history, q_u);
#else
    return texture(aurea_source, q_u);
#endif
}
"""


def _prelude(passes, pre):
    for ps in passes:
        ps["body"] = pre + ps["body"]
    return passes


def _gate(passes, prefix, cond):
    """Early-out for the flow passes (targets starting with prefix) when the result does not need them."""
    for ps in passes:
        if (ps.get("target") or "").startswith(prefix):
            ps["body"] = ps["body"].replace("vec4 aurea_main(vec2 uv) {",
                                            "vec4 aurea_main(vec2 uv) {\n    if (!(" + cond + ")) return vec4(0.0);", 1)
    return passes


# ======================================================================== Motion Mosh
MM_REF = HIST + r"""
vec4 mm_prev(vec2 q_u) { return prevFrame_connected ? texture(prevFrame, aurea_layer_uv(q_u)) : ps_hist(q_u); }
"""

MM_FINAL = PX + FLOWVIS + r"""
vec2 mm_vec(vec2 uv) {                                   // block vector in layer px (current -> reference)
    vec2 q_p = px_px(uv);
    float q_bs = max(blockSize * px_k(), 1.0);
    vec2 q_b = floor(q_p / q_bs);
    vec2 q_c = blockSize > 0.5 ? (q_b + 0.5) * q_bs : q_p;
    vec2 q_v = q_up(FLOW, px_uv(q_c)).rg;
    float q_m = length(q_v);
    if (q_m < motionThreshold * px_k()) q_v = vec2(0.0);                  // skip block
    float q_fr = floor(aurea.time.y + 1e-3);
    vec2 q_j = q_hash3(vec3(q_b, q_fr + seed * 7.0)).xy - 0.5;
    q_v = px_rot(q_v, vectorRotate) * vectorGain * 0.01 + q_j * vectorJitter * px_k();
    q_v += px_rot(vec2(1.0, 0.0), driftAngle) * drift * px_k();
    return q_v;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_p = px_px(uv);
    float q_fr = floor(aurea.time.y + 1e-3);
    bool q_iframe = insertIFrame > 0.5 || aurea.time.x < moshStart
                 || (refreshInterval > 0.5 && mod(q_fr, max(floor(refreshInterval + 0.5), 1.0)) < 0.5);
#ifndef AUREA_HISTORY
    q_iframe = true;
#endif
    int q_view = int(viewMode + 0.5);
    vec2 q_v = mm_vec(uv);
    if (q_view == 1) return vec4(rx_flowcol(q_v, maxDisplace * 0.25 * px_k()), 1.0);
    if (q_view == 2) {
        float q_bs = max(blockSize * px_k(), 1.0);
        vec2 q_f = fract(q_p / q_bs);
        float q_edge = step(min(min(q_f.x, q_f.y), min(1.0 - q_f.x, 1.0 - q_f.y)) * q_bs, 1.0);
        vec3 q_c = length(q_v) > 0.01 ? rx_flowcol(q_v, maxDisplace * 0.25 * px_k()) : vec3(0.15);
        return vec4(mix(q_c, vec3(1.0), q_edge * 0.6), 1.0);
    }
    if (q_iframe) return q_src;
    float q_mask = 1.0;
    if (moshMask_connected) {
        vec4 q_mk = texture(moshMask, aurea_layer_uv(uv));
        q_mask = int(maskChannel + 0.5) == 0 ? q_mk.a : px_l(q_mk.rgb);
        if (invertMask > 0.5) q_mask = 1.0 - q_mask;
    }
    // block failure: a block keeps its stale content (no vector), or copies a random neighbour's
    float q_bs = max(blockSize * px_k(), 1.0);
    vec2 q_b = floor(q_p / q_bs);
    float q_h = q_hash1(vec3(q_b, q_fr * 1.37 + seed));
    if (q_h < blockFailure * 0.01) q_v = (q_hash3(vec3(q_b, q_fr + 3.0)).xy - 0.5) * q_bs * 4.0 * step(0.5, q_hash1(vec3(q_b.yx, q_fr)));
    // decode the P-frame on top of the previous output (chroma can travel separately)
    float q_cd = chromaDrift * 0.01;
    vec2 q_ur = px_uv(q_p + q_v * (1.0 + q_cd)), q_ug = px_uv(q_p + q_v), q_ub = px_uv(q_p + q_v * (1.0 - q_cd));
    vec4 q_w = ps_hist(q_ug);
    q_w.r = ps_hist(q_ur).r; q_w.b = ps_hist(q_ub).b;
    vec4 q_res = vec4(0.0);
    if (prevFrame_connected) {
        vec4 q_pr = texture(prevFrame, aurea_layer_uv(q_ug));
        q_res = q_src - q_pr;                                           // what really changed along the motion
        // intra blocks: where the block changed too much for motion compensation the codec would send an intra
        // block; deleting it (as datamosh does) leaves the block without its update
        vec2 q_bc = (q_b + 0.5) * q_bs;
        float q_be = 0.0;
        for (int q_k = 0; q_k < 5; ++q_k) {
            vec2 q_o = q_k == 0 ? vec2(0.0) : px_rot(vec2(0.3 * q_bs, 0.0), float(q_k) * 1.5708 + 0.785);
            vec2 q_bu = px_uv(q_bc + q_o);
            vec2 q_bv = mm_vec(q_bu);
            q_be += length(px_tosrgb(aurea_unpremultiply(texture(aurea_source, q_bu)).rgb)
                         - px_tosrgb(aurea_unpremultiply(texture(prevFrame, aurea_layer_uv(px_uv(q_bc + q_o + q_bv)))).rgb));
        }
        q_be /= 5.0;
        if (intraDrop > 0.0 && q_be > intraDrop * 0.01) q_res = vec4(0.0);
    } else {
        q_res = (q_src - q_w) * 0.15;                                   // no reference: a weak correction only
    }
    float q_rg = residual * 0.01;
    if (int(residualMode + 0.5) == 1) q_res.rgb = vec3(px_l(q_res.rgb));  // luma-only residual: colours smear
    vec4 q_out = q_w + q_res * q_rg;
    // healing: blend a little of the real frame back each frame
    q_out = mix(q_out, q_src, heal * 0.01);
    q_out = clamp(q_out, vec4(0.0), vec4(64.0));
    q_out.a = clamp(q_out.a, 0.0, 1.0);
    q_out.rgb = min(q_out.rgb, vec3(q_out.a * 64.0));
    float q_amt = moshAmount * 0.01 * q_mask;
    return mix(q_src, q_out, q_amt);
}
"""


def motion_mosh():
    g = G()
    fl = flow_graph(g, "mm", "mm_prev(q_u)")
    g.final(MM_FINAL.replace("FLOW", fl), [fl])
    passes = _prelude(g.passes, MM_REF)
    params = [
        F("moshAmount", "Mosh Amount (%)", 100, 0, 100),
        F("moshStart", "Mosh Start (s)", 0, 0, 3600),
        B("insertIFrame", "Insert I-Frame (keyframe to reset)", False),
        I("refreshInterval", "I-Frame Every N Frames (0 = never)", 0, 0, 600),
        F("blockSize", "Macroblock Size (px)", 16, 0, 256),
        F("motionThreshold", "Skip Threshold (px)", 0.6, 0, 50),
        F("vectorGain", "Vector Gain (%)", 100, -400, 1000),
        A("vectorRotate", "Vector Rotation", 0),
        F("vectorJitter", "Vector Jitter (px)", 0, 0, 200),
        F("drift", "Constant Drift (px)", 0, 0, 200),
        A("driftAngle", "Drift Direction", 90),
        F("residual", "Residual (%)", 100, 0, 200),
        F("intraDrop", "Drop Intra Blocks Above (%)", 8, 0, 100),
        E("residualMode", "Residual", ["Full Colour", "Luma Only (colour bleed)"], 0),
        F("chromaDrift", "Chroma Drift (%)", 0, 0, 200),
        F("blockFailure", "Block Failure (%)", 0, 0, 100),
        F("heal", "Heal (%)", 0, 0, 100),
        LI("prevFrame", "Previous Frame Layer (same clip, 1 frame later)"),
        LI("moshMask", "Mosh Mask"),
        E("maskChannel", "Mask Channel", ["Alpha", "Luminance"], 0),
        B("invertMask", "Invert Mask", False),
        I("seed", "Random Seed", 1, 0, 9999),
    ] + flow_params(96) + [
        E("viewMode", "View", ["Result", "Motion Vectors", "Macroblocks"], 0),
    ]
    presets = [
        {"name": "Classic Datamosh", "set": {}},
        {"name": "Bloom", "set": {"vectorGain": 220, "residual": 25}},
        {"name": "Melting Colour", "set": {"residualMode": 1, "residual": 60}},
        {"name": "Big Blocks", "set": {"blockSize": 48, "blockFailure": 8}},
        {"name": "Fine Smear", "set": {"blockSize": 4, "residual": 40}},
        {"name": "Pure Smear", "set": {"residual": 0}},
        {"name": "Chroma Split", "set": {"chromaDrift": 60, "residual": 50}},
        {"name": "Waterfall", "set": {"drift": 6, "driftAngle": 90, "residual": 30}},
        {"name": "Broken Stream", "set": {"blockFailure": 25, "vectorJitter": 4, "blockSize": 24}},
        {"name": "Reverse Vectors", "set": {"vectorGain": -100}},
        {"name": "Slow Heal", "set": {"heal": 6, "vectorGain": 150}},
        {"name": "Refresh Every Second", "set": {"refreshInterval": 30}},
    ]
    return fx("motion-mosh", "Motion Mosh", "Motion Mosh", "Stylize",
              "Real-time datamosh: optical flow quantised to macroblocks decodes each frame as a P-frame on top of"
              " the previous output (the lost I-frame), with the true residual from a previous-frame layer, skip"
              " blocks, bloom (vector gain), rotation, jitter, drift, chroma drift, luma-only residual, block"
              " failure, healing, I-frames by checkbox / interval / start time, a mosh mask and vector / macroblock"
              " views. Needs sequential playback.", params, passes, uses=["history"], presets=presets)


# ======================================================================== Motion Extractor
ME_REF = HIST + r"""
vec4 me_ref(vec2 q_u) { return refLayer_connected ? texture(refLayer, aurea_layer_uv(q_u)) : ps_hist(q_u); }
"""

ME_FINAL = PX + FLOWVIS + r"""
vec3 me_disp(vec4 q_c) {                       // display-space straight colour
    vec3 q_s = px_tosrgb(aurea_unpremultiply(q_c).rgb);
    return lumaOnly > 0.5 ? vec3(px_l(q_s)) : q_s;
}
vec3 me_diff(vec2 uv) {                        // signed display-space difference, optionally denoised
    float q_r = denoise * px_k();
    if (q_r < 0.5) return me_disp(texture(aurea_source, uv)) - me_disp(me_ref(uv));
    vec3 q_acc = vec3(0.0); float q_w = 0.0;
    for (int q_j = -2; q_j <= 2; ++q_j) for (int q_i = -2; q_i <= 2; ++q_i) {
        vec2 q_o = vec2(float(q_i), float(q_j)) * q_r * 0.5;
        float q_k = exp(-dot(vec2(q_i, q_j), vec2(q_i, q_j)) / 4.5);
        vec2 q_u = px_uv(px_px(uv) + q_o);
        q_acc += (me_disp(texture(aurea_source, q_u)) - me_disp(me_ref(q_u))) * q_k; q_w += q_k;
    }
    return q_acc / q_w;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    int q_m = int(mode + 0.5);
    vec3 q_d = me_diff(uv) * gain * 0.01;
    float q_mag = length(q_d) * (lumaOnly > 0.5 ? 0.57735 : 1.0);
    float q_mot = smoothstep(threshold * 0.01, threshold * 0.01 + max(softness * 0.01, 1e-3), q_mag);
    if (invertMotion > 0.5) q_mot = 1.0 - q_mot;
    vec4 q_out;
    if (q_m == 0) {                            // invert blend: current over an inverted offset copy
        vec3 q_a = me_disp(q_src), q_b = me_disp(me_ref(uv));
        float q_op = refOpacity * 0.01;
        vec3 q_c = mix(q_a, 1.0 - q_b, q_op);
        q_c = (q_c - 0.5) * gain * 0.01 + 0.5;
        q_out = vec4(px_tolin(clamp(q_c, 0.0, 1.0)), 1.0);
    } else if (q_m == 1) {                     // difference
        q_out = vec4(px_tolin(clamp(abs(q_d), 0.0, 1.0)), 1.0);
    } else if (q_m == 2) {                     // signed difference around grey
        q_out = vec4(px_tolin(clamp(q_d * 0.5 + 0.5, 0.0, 1.0)), 1.0);
    } else if (q_m == 3 || q_m == 4) {         // motion colour / motion matte
        vec3 q_bg;
        int q_bm = int(background + 0.5);
        if (q_bm == 0) q_bg = bgColor.rgb;
        else if (q_bm == 1) q_bg = vec3(0.0);
        else if (q_bm == 2) q_bg = aurea_unpremultiply(q_src).rgb * dimAmount * 0.01;
        else q_bg = vec3(px_l(aurea_unpremultiply(q_src).rgb)) * dimAmount * 0.01;
        vec3 q_fg = aurea_unpremultiply(q_src).rgb;
        q_fg = mix(q_fg, q_fg * tintColor.rgb * 2.0, tintAmount * 0.01);
        if (q_m == 4) {
            q_out = vec4(q_fg, 1.0) * q_mot * q_src.a;
        } else {
            float q_ba = q_bm == 4 ? 0.0 : 1.0;                    // transparent background
            q_out = vec4(mix(q_bg * q_ba, q_fg, q_mot), max(q_mot, q_ba));
        }
    } else if (q_m == 5) {                     // motion amount as greyscale matte
        q_out = vec4(vec3(q_mot), 1.0);
    } else {                                   // optical flow direction
        vec2 q_v = q_up(FLOW, uv).rg;
        float q_s = maxDisplace * 0.25 * px_k();
        vec3 q_c = rx_flowcol(q_v, q_s);
        q_out = vec4(mix(vec3(0.5), q_c, clamp(length(q_v) / max(q_s * 0.2, 1e-3), 0.0, 1.0)) * gain * 0.01, 1.0);
    }
    if (edgeBoost > 0.0) {                     // spatial gradient of the motion picture: outlines of movers
        float q_e = 1.5 * px_k();
        float q_g = length(me_diff(px_uv(px_px(uv) + vec2(q_e, 0.0))) - me_diff(px_uv(px_px(uv) - vec2(q_e, 0.0))))
                  + length(me_diff(px_uv(px_px(uv) + vec2(0.0, q_e))) - me_diff(px_uv(px_px(uv) - vec2(0.0, q_e))));
        q_out.rgb += vec3(q_g * edgeBoost * 0.01 * gain * 0.01) * edgeColor.rgb * q_out.a;
    }
    if (keepAlpha > 0.5) q_out *= q_src.a;
    return mix(q_src, q_out, mixAmount * 0.01);
}
"""


def motion_extractor():
    g = G()
    fl = flow_graph(g, "me", "me_ref(q_u)")
    g.final(ME_FINAL.replace("FLOW", fl), [fl])
    passes = _prelude(g.passes, ME_REF)
    _gate(passes, "me", "int(mode + 0.5) == 6")
    params = [
        E("mode", "Mode", ["Invert Blend (50%)", "Difference", "Signed Difference", "Motion Colour", "Motion Matte",
                           "Motion Amount", "Flow Direction"], 0),
        LI("refLayer", "Offset Layer (same clip, N frames later)"),
        F("refOpacity", "Offset Copy Opacity (%)", 50, 0, 100),
        F("gain", "Gain (%)", 100, 0, 2000),
        F("threshold", "Threshold (%)", 4, 0, 100),
        F("softness", "Softness (%)", 6, 0, 100),
        F("denoise", "Denoise (px)", 0, 0, 40),
        B("lumaOnly", "Luminance Only", False),
        B("invertMotion", "Invert (keep static)", False),
        E("background", "Background", ["Colour", "Black", "Dimmed Source", "Dimmed Greyscale", "Transparent"], 1),
        C("bgColor", "Background Colour", "#7F7F7F"),
        F("dimAmount", "Dim (%)", 20, 0, 100),
        C("tintColor", "Motion Tint", "#FFFFFF"), F("tintAmount", "Tint Amount (%)", 0, 0, 100),
        F("edgeBoost", "Edge Emphasis (%)", 0, 0, 1000), C("edgeColor", "Edge Colour", "#FFFFFF"),
        B("keepAlpha", "Keep Layer Alpha", False),
        F("mixAmount", "Mix (%)", 100, 0, 100),
    ] + flow_params(64)
    presets = [
        {"name": "Classic Invert Blend", "set": {}},
        {"name": "Boosted Grey", "set": {"gain": 400}},
        {"name": "Difference Glow", "set": {"mode": 1, "gain": 300}},
        {"name": "Signed Relief", "set": {"mode": 2, "gain": 250}},
        {"name": "Movers In Colour", "set": {"mode": 3, "background": 3, "dimAmount": 25}},
        {"name": "Movers On Black", "set": {"mode": 3}},
        {"name": "Motion Matte", "set": {"mode": 4}},
        {"name": "Motion Mask (grey)", "set": {"mode": 5, "denoise": 4}},
        {"name": "Flow Colours", "set": {"mode": 6}},
        {"name": "Neon Outlines", "set": {"mode": 1, "gain": 200, "edgeBoost": 300, "edgeColor": "#35F2FF"}},
        {"name": "Static Only", "set": {"mode": 3, "invertMotion": True, "background": 1}},
    ]
    return fx("motion-extractor", "Motion Extractor", "Motion Extractor", "Time",
              "Extracts motion: the current frame over an inverted, time-offset copy at 50% (static areas cancel to"
              " grey), difference, signed difference, motion colour on a chosen background, motion matte, motion amount"
              " and optical-flow direction modes, with gain, threshold, softness, denoise, luma-only, tint, edge"
              " emphasis and invert. The offset copy is a layer input (the same clip a few frames later).",
              params, passes, uses=["history"], presets=presets)


# ======================================================================== PixelGalactic
PG_FINAL = PX + HIST + r"""
vec2 pg_drift(vec2 q_b, float q_fr, float q_ch) {       // per-block drift in layer px per frame
    vec2 q_d = px_rot(vec2(1.0, 0.0), driftAngle) * driftSpeed;
    q_d += vec2(driftX, driftY);
    vec2 q_r = q_hash3(vec3(q_b, seed + floor(q_fr / max(changeEvery, 1.0)) * (changeEvery > 0.5 ? 1.0 : 0.0))).xy - 0.5;
    q_d += q_r * 2.0 * driftRandom;
    float q_t = aurea.time.x * noiseSpeed;
    vec2 q_ns = q_b * max(blockSize, 1.0) / max(noiseScale, 1.0);
    q_d += vec2(q_noise(vec3(q_ns, q_t)), q_noise(vec3(q_ns + 11.3, q_t + 5.1))) * noiseDrift;
    q_d *= 1.0 + q_ch * channelSpread * 0.01;
    return q_d * px_k();
}
vec2 pg_galaxy(vec2 q_p, float q_ch) {                  // swirl and zoom of the whole trail around the centre
    vec2 q_c = px_pt(center);
    vec2 q_o = q_p - q_c;
    float q_sw = swirl * (1.0 + q_ch * channelSpread * 0.005);
    q_o = px_rot(q_o, -q_sw * 0.01745329 / (1.0 + length(q_o) / max(500.0 * px_k(), 1.0)));
    q_o /= 1.0 + zoom * 0.001;
    return q_c + q_o;
}
vec4 pg_trail(vec2 q_p, float q_ch) {
    float q_bs = max(blockSize * px_k(), 1.0);
    vec2 q_b = floor(q_p / q_bs);
    float q_fr = floor(aurea.time.y + 1e-3);
    vec2 q_d = pg_drift(q_b, q_fr, q_ch);
    vec2 q_s = pg_galaxy(q_p - q_d, q_ch);
    if (pixelateTrail > 0.5) q_s = (floor(q_s / q_bs) + 0.5) * q_bs;          // block buffer
    if (q_s.x < 0.0 || q_s.y < 0.0 || q_s.x > aurea.layer.x || q_s.y > aurea.layer.y) {
        if (edgeMode < 0.5) return vec4(0.0);
        q_s = edgeMode < 1.5 ? mod(q_s, aurea.layer.xy) : clamp(q_s, vec2(0.5), aurea.layer.xy - 0.5);
    }
    return ps_hist(px_uv(q_s));
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_p = px_px(uv);
#ifndef AUREA_HISTORY
    return q_src;
#endif
    if (aurea.time.x < startTime || resetTrail > 0.5) return q_src;
    vec4 q_tg = pg_trail(q_p, 0.0);
    vec4 q_t = q_tg;
    if (channelSpread != 0.0) { q_t.r = pg_trail(q_p, -1.0).r; q_t.b = pg_trail(q_p, 1.0).b; }
    // decay: Trail Frames is the e-folding length of the trail
    float q_dec = trailFrames <= 0.0 ? 0.0 : exp(-1.0 / max(trailFrames, 0.01));
    q_t *= q_dec;
    // hue walk of the trail
    if (hueShift != 0.0 && q_t.a > 1e-4) {
        vec3 q_c = q_t.rgb / q_t.a;
        float q_a = hueShift * 0.01745329;
        vec3 q_k = vec3(0.57735);
        q_c = q_c * cos(q_a) + cross(q_k, q_c) * sin(q_a) + q_k * dot(q_k, q_c) * (1.0 - cos(q_a));
        q_t.rgb = max(q_c, 0.0) * q_t.a;
    }
    // random block dropout
    float q_bs = max(blockSize * px_k(), 1.0);
    if (q_hash1(vec3(floor(q_p / q_bs), floor(aurea.time.y) + seed * 3.1)) < dropout * 0.01) q_t = vec4(0.0);
    // emission: the current frame enters where it is bright enough
    float q_l = px_l(px_tosrgb(aurea_unpremultiply(q_src).rgb)) * q_src.a;
    float q_k = smoothstep(emitThreshold * 0.01, emitThreshold * 0.01 + max(emitSoftness * 0.01, 1e-3), q_l);
    if (invertKey > 0.5) q_k = 1.0 - q_k * step(1e-4, q_src.a);
    vec4 q_e = q_src * q_k * emitAmount * 0.01;
    int q_bm = int(blendMode + 0.5);
    vec4 q_acc;
    if (q_bm == 0) q_acc = max(q_t, q_e);                                    // lighten
    else if (q_bm == 1) q_acc = q_t + q_e;                                   // add
    else if (q_bm == 2) q_acc = q_t + q_e - q_t * q_e;                       // screen
    else q_acc = q_e + q_t * (1.0 - q_e.a);                                  // over
    q_acc = clamp(q_acc, vec4(0.0), vec4(32.0));
    q_acc.a = clamp(q_acc.a, 0.0, 1.0);
    // the visible frame: trail under or over the untouched source
    vec4 q_out;
    int q_cm = int(composite + 0.5);
    if (q_cm == 0) q_out = q_acc;                                            // trail only (the buffer)
    else if (q_cm == 1) q_out = q_src + q_acc * (1.0 - q_src.a);             // source over trail
    else q_out = q_src + q_t - q_src * q_t;                                  // trail screened over source
    return mix(q_src, q_out, mixAmount * 0.01);
}
"""


def pixel_galactic():
    g = G()
    g.final(PG_FINAL)
    params = [
        F("trailFrames", "Trail Frames", 24, 0, 600),
        F("blockSize", "Buffer Block Size (px)", 6, 1, 200),
        B("pixelateTrail", "Pixelate Trail", True),
        F("driftX", "Block Drift X (px/frame)", 0, -200, 200),
        F("driftY", "Block Drift Y (px/frame)", -2, -200, 200),
        F("driftSpeed", "Directional Drift (px/frame)", 0, 0, 200),
        A("driftAngle", "Drift Direction", 0),
        F("driftRandom", "Random Drift (px/frame)", 1.5, 0, 100),
        I("changeEvery", "Re-roll Random Every N Frames (0 = fixed)", 0, 0, 600),
        F("noiseDrift", "Turbulent Drift (px/frame)", 0, 0, 100),
        F("noiseScale", "Turbulence Scale (px)", 300, 5, 4000),
        F("noiseSpeed", "Turbulence Speed", 0.5, 0, 10),
        F("channelSpread", "Channel Separation (%)", 0, -300, 300),
        F("swirl", "Galaxy Swirl (deg/frame)", 0, -45, 45),
        F("zoom", "Zoom (per mille/frame)", 0, -100, 100),
        PT("center", "Centre", (0.5, 0.5)),
        F("hueShift", "Hue Shift (deg/frame)", 0, -180, 180),
        F("dropout", "Block Dropout (%)", 0, 0, 100),
        F("emitThreshold", "Emit Threshold (%)", 0, 0, 100),
        F("emitSoftness", "Emit Softness (%)", 10, 0, 100),
        B("invertKey", "Invert Emit Key", False),
        F("emitAmount", "Emit Amount (%)", 100, 0, 400),
        E("blendMode", "Trail Blend", ["Lighten", "Add", "Screen", "Over"], 0),
        E("composite", "Output", ["Trail Buffer", "Source Over Trail", "Trail Over Source"], 0),
        E("edgeMode", "Edges", ["Transparent", "Wrap", "Repeat"], 0),
        F("startTime", "Start Time (s)", 0, 0, 3600),
        B("resetTrail", "Reset Trail (keyframe)", False),
        I("seed", "Random Seed", 1, 0, 9999),
        F("mixAmount", "Mix (%)", 100, 0, 100),
    ]
    presets = [
        {"name": "Pixel Rise", "set": {}},
        {"name": "Nebula Dust", "set": {"blockSize": 3, "driftY": 0, "driftRandom": 2.5, "noiseDrift": 3,
                                          "trailFrames": 60, "blendMode": 2, "hueShift": 2}},
        {"name": "Block Memory", "set": {"blockSize": 24, "driftY": 0, "driftRandom": 4, "changeEvery": 12,
                                           "trailFrames": 90, "blendMode": 3, "emitThreshold": 55}},
        {"name": "Drifting Particles", "set": {"blockSize": 4, "emitThreshold": 60, "driftRandom": 3,
                                                 "noiseDrift": 2, "composite": 2}},
        {"name": "Ghost Signal", "set": {"blockSize": 2, "driftX": 3, "driftY": 0, "driftRandom": 0.5,
                                           "channelSpread": 80, "trailFrames": 12}},
        {"name": "Ash Fall", "set": {"blockSize": 5, "driftY": 3, "driftRandom": 1, "noiseDrift": 1.5,
                                       "trailFrames": 40, "emitThreshold": 40, "dropout": 3}},
        {"name": "Galaxy Swirl", "set": {"swirl": 2, "zoom": 6, "driftY": 0, "driftRandom": 0.5, "blockSize": 3,
                                           "trailFrames": 80, "blendMode": 2, "hueShift": 3}},
        {"name": "Warp Tunnel", "set": {"zoom": -25, "driftY": 0, "driftRandom": 0, "blockSize": 2,
                                          "trailFrames": 30, "blendMode": 1, "emitThreshold": 50}},
        {"name": "Rainbow Comet", "set": {"driftX": -6, "driftY": 0, "hueShift": 8, "trailFrames": 50,
                                            "emitThreshold": 50, "blendMode": 2}},
        {"name": "Digital Melt", "set": {"blockSize": 8, "driftY": 4, "driftRandom": 3, "changeEvery": 1,
                                           "trailFrames": 200, "blendMode": 3, "emitThreshold": 45}},
        {"name": "RGB Galaxy", "set": {"swirl": 1.2, "channelSpread": 150, "blockSize": 3, "trailFrames": 60,
                                         "driftY": 0, "blendMode": 2}},
    ]
    return fx("pixel-galactic", "Pixel Galactic", "Pixel Galactic", "Time",
              "Block-buffer feedback trails: the previous output is pixelated into blocks that drift by a global"
              " vector plus per-block random and turbulent drift (re-rolled every N frames), with per-channel"
              " separation, galaxy swirl and zoom, hue walk, block dropout and a trail length in frames; the"
              " current frame is keyed in by luminance with lighten / add / screen / over. Needs sequential playback.",
              params, g.passes, uses=["history"], presets=presets)


EFFECTS = [motion_mosh(), motion_extractor(), pixel_galactic()]
