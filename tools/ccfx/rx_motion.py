"""RX motion tools (independent counterparts of RE:Vision Effects ReelSmart Motion Blur, Twixtor, DE:Noise,
DE:Flicker and FieldsKit).

Shared optical flow (flow_graph): a 1/4 resolution luma pair (current frame A, reference frame B) is gaussian
smoothed, then motion is searched coarse to fine: 9x9 candidates at 1/8 resolution, 5x5 refinement at 1/4, 5x5
sub-pixel refinement at 1/2 on unblurred luma, each with a 3x3 patch cost and a small zero-motion prior, then an
edge-aware vector smoothing pass guided by the image. Vectors are stored in layer pixels.

Frame access in AUREA: an effect sees the current frame and, with history, its own previous OUTPUT. Motion blur and
temporal filters therefore compare against the previous output (exact for DE:Flicker, an approximation for motion
blur, whose reference is the previous blurred frame). Retiming needs a second frame, so the Twixtor counterpart
takes the neighbouring frame as a layer input (the same clip offset by one frame) and interpolates any position
between the two.
"""
from lib import F, I, A, PT, C, B, E, LI, GR, CV, vis, visall
from qlib import gauss_hv
from cx_film import bilateral
from gx_common import G, fx

K = "aurea.layer.x / 1920.0"


def flow_graph(g, p, b_read, a_read="texture(aurea_source, q_u)"):
    """Adds the flow passes. b_read: GLSL expression of reference frame colour at render uv q_u.
    Returns the target holding vectors (rg, layer px, A -> B) and confidence (b)."""
    lum = f"""
float {p}_la(vec2 q_u) {{ return dot(clamp({a_read}.rgb, 0.0, 4.0), vec3(0.2126, 0.7152, 0.0722)); }}
float {p}_lb(vec2 q_u) {{ return dot(clamp({b_read}.rgb, 0.0, 4.0), vec3(0.2126, 0.7152, 0.0722)); }}
float {p}_prep(float q_v) {{ return int(imagePrep + 0.5) == 1 ? sqrt(max(q_v, 0.0)) : q_v; }}
"""
    g.add(lum + f"""
vec4 aurea_main(vec2 uv) {{
    vec2 q_t = 0.25 / vec2(textureSize(aurea_source, 0));
    float q_a = 0.0; float q_b = 0.0;
    for (int q_i = 0; q_i < 4; ++q_i) {{
        vec2 q_o = (vec2(float(q_i - (q_i / 2) * 2), float(q_i / 2)) - 0.5) * aurea_px_to_uv(vec2(2.0));
        q_a += {p}_la(uv + q_o); q_b += {p}_lb(uv + q_o);
    }}
    return vec4({p}_prep(q_a * 0.25), {p}_prep(q_b * 0.25), 0.0, 1.0);
}}""", f"{p}l", 0.25)
    lb = gauss_hv(g, f"{p}g", f"{p}l", f"1.5 * {K} + 0.6", 0.25)
    g.add(lum + f"""
vec4 aurea_main(vec2 uv) {{ return vec4({p}_prep({p}_la(uv)), {p}_prep({p}_lb(uv)), 0.0, 1.0); }}""", f"{p}h", 0.5)
    cost = """
float FL_cost(sampler2D q_s, vec2 uv, vec2 q_v, float q_sp) {   // q_v, q_sp in layer px
    float q_c = 0.0;
    for (int q_i = 0; q_i < 9; ++q_i) {
        vec2 q_o = vec2(float(q_i - (q_i / 3) * 3) - 1.0, float(q_i / 3) - 1.0) * q_sp;
        float q_a = texture(q_s, uv + aurea_px_to_uv(q_o)).r;
        float q_b = texture(q_s, uv + aurea_px_to_uv(q_o + q_v)).g;
        q_c += abs(q_a - q_b);
    }
    return q_c / 9.0 + length(q_v) * 0.0004 * (1.0 + motionBias * 0.05) / max(aurea.layer.x / 1920.0, 1e-3);
}
""".replace("FL_", f"{p}_")
    g.add(cost + f"""
vec4 aurea_main(vec2 uv) {{
    float q_step = maxDisplace * {K} / 4.0; float q_sp = 6.0 * {K} + 1.0;
    vec2 q_best = vec2(0.0); float q_bc = {p}_cost({lb}, uv, vec2(0.0), q_sp);
    for (int q_j = -4; q_j <= 4; ++q_j) for (int q_i = -4; q_i <= 4; ++q_i) {{
        vec2 q_v = vec2(float(q_i), float(q_j)) * q_step;
        float q_c = {p}_cost({lb}, uv, q_v, q_sp);
        if (q_c < q_bc) {{ q_bc = q_c; q_best = q_v; }}
    }}
    return vec4(q_best, q_bc, 1.0);
}}""", f"{p}0", 0.125, [lb])
    g.add(cost + f"""
vec4 aurea_main(vec2 uv) {{
    vec2 q_v0 = q_up({p}0, uv).rg;
    float q_step = maxDisplace * {K} / 16.0; float q_sp = 3.0 * {K} + 1.0;
    vec2 q_best = q_v0; float q_bc = {p}_cost({lb}, uv, q_v0, q_sp);
    for (int q_j = -2; q_j <= 2; ++q_j) for (int q_i = -2; q_i <= 2; ++q_i) {{
        vec2 q_v = q_v0 + vec2(float(q_i), float(q_j)) * q_step;
        float q_c = {p}_cost({lb}, uv, q_v, q_sp);
        if (q_c < q_bc) {{ q_bc = q_c; q_best = q_v; }}
    }}
    return vec4(q_best, q_bc, 1.0);
}}""", f"{p}1", 0.25, [f"{p}0", lb])
    g.add(cost + f"""
vec4 aurea_main(vec2 uv) {{
    vec2 q_v0 = q_up({p}1, uv).rg;
    float q_step = max(maxDisplace * {K} / 64.0, 0.25) * (100.0 / max(vectorDetail, 10.0)); float q_sp = 1.5 * {K} + 0.75;
    vec2 q_best = q_v0; float q_bc = {p}_cost({p}h, uv, q_v0, q_sp);
    for (int q_j = -2; q_j <= 2; ++q_j) for (int q_i = -2; q_i <= 2; ++q_i) {{
        vec2 q_v = q_v0 + vec2(float(q_i), float(q_j)) * q_step;
        float q_c = {p}_cost({p}h, uv, q_v, q_sp);
        if (q_c < q_bc) {{ q_bc = q_c; q_best = q_v; }}
    }}
    return vec4(q_best, q_bc, 1.0);
}}""", f"{p}2", 0.5, [f"{p}1", f"{p}h"])
    g.add(f"""
vec4 aurea_main(vec2 uv) {{
    vec4 q_c0 = texture({p}2, uv); float q_l0 = texture({p}h, uv).r;
    float q_r = smoothing * {K} * 0.5 + 0.5;
    vec2 q_t = aurea_px_to_uv(vec2(q_r));
    vec3 q_acc = vec3(q_c0.rg, 1.0);
    for (int q_j = -3; q_j <= 3; ++q_j) for (int q_i = -3; q_i <= 3; ++q_i) {{
        if (q_i == 0 && q_j == 0) continue;
        vec2 q_u = uv + vec2(float(q_i), float(q_j)) * q_t;
        vec4 q_c = texture({p}2, q_u); float q_l = texture({p}h, q_u).r;
        float q_w = exp(-float(q_i * q_i + q_j * q_j) / 9.0) * exp(-abs(q_l - q_l0) * 40.0 * edgeAware * 0.01)
                  / (1.0 + q_c.b * 30.0);
        q_acc += vec3(q_c.rg * q_w, q_w);
    }}
    return vec4(q_acc.xy / q_acc.z, q_c0.b, 1.0);
}}""", f"{p}s", 0.5, [f"{p}2", f"{p}h"])
    return f"{p}s"


def flow_params(max_disp=64):
    return [F("maxDisplace", "Maximum Displacement", max_disp, 4, 512), F("vectorDetail", "Vector Detail", 100, 10, 200),
            F("smoothing", "Vector Smoothing", 8, 0, 64), F("edgeAware", "Edge-Aware Smoothing", 60, 0, 100),
            F("motionBias", "Zero Motion Bias", 0, 0, 100),
            E("imagePrep", "Image Prep", ["None", "Contrast Enhance"], 0)]


FLOWVIS = r"""
vec3 rx_flowcol(vec2 q_v, float q_s) {
    float q_a = atan(q_v.y, q_v.x) / 6.2831853 + 0.5; float q_m = clamp(length(q_v) / max(q_s, 1e-3), 0.0, 1.0);
    vec3 q_h = clamp(abs(fract(q_a + vec3(0.0, 0.6667, 0.3333)) * 6.0 - 3.0) - 1.0, 0.0, 1.0);
    return mix(vec3(1.0), q_h, q_m) * (0.4 + 0.6 * q_m);
}
"""


# ======================================================================== ReelSmart Motion Blur
RSMB = FLOWVIS + r"""
vec2 rs_vec(vec2 uv) {
    if (int(vecSource + 0.5) == 1 && vecLayer_connected) {
        vec4 q_v = texture(vecLayer, aurea_layer_uv(uv));
        return (q_v.rg - 0.5) * 2.0 * vecScale * aurea.layer.x / 1920.0 * (vecInvertY > 0.5 ? vec2(1.0, -1.0) : vec2(1.0));
    }
#ifdef AUREA_HISTORY
    return q_up(FLOW, uv).rg;
#else
    return vec2(0.0);
#endif
}
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    vec2 q_v = rs_vec(uv) * blurAmount;
    if (int(view + 0.5) == 1) return vec4(rx_flowcol(rs_vec(uv), maxDisplace * 0.25 * aurea.layer.x / 1920.0), 1.0);
    float q_len = length(q_v);
    if (q_len < 0.5) return q_s;
    int q_n = clamp(int(q_len * 0.5 * quality * 0.01) + 2, 2, 48);
    vec4 q_acc = q_s; float q_ws = 1.0;
    float q_fg = fgLayer_connected ? texture(fgLayer, aurea_layer_uv(uv)).a : -1.0;
    for (int q_i = 0; q_i < 48; ++q_i) {
        if (q_i >= q_n) break;
        float q_t = (float(q_i) + 0.5) / float(q_n) - 0.5;
        vec2 q_o = q_v * q_t;
        vec2 q_u = uv + aurea_px_to_uv(q_o);
        // keep a sample only if its own motion reaches this pixel (no smear of still background into movers)
        float q_ls = length(rs_vec(q_u) * blurAmount);
        float q_w = clamp((q_ls * 0.5 - abs(q_t) * q_len) / max(q_len * 0.1, 0.5) + 1.0, 0.0, 1.0);
        q_w = max(q_w, 1.0 - clamp(q_ls / max(q_len, 1e-3), 0.0, 1.0) * 0.0);
        if (q_fg >= 0.0) { float q_fs = texture(fgLayer, aurea_layer_uv(q_u)).a; q_w *= 1.0 - abs(q_fs - q_fg); }
        q_acc += texture(aurea_source, q_u) * q_w; q_ws += q_w;
    }
    return q_acc / q_ws;
}
"""


def rsmb():
    g = G()
    fl = flow_graph(g, "rf", "texture(aurea_history, q_u)")
    passes = g.final(RSMB.replace("FLOW", fl), [fl])
    # without history the flow passes would not compile: guard every reference frame read
    for ps in passes:
        ps["body"] = ps["body"].replace("texture(aurea_history, q_u)", "rx_hist(q_u)")
        ps["body"] = """
vec4 rx_hist(vec2 q_u) {
#ifdef AUREA_HISTORY
    return texture(aurea_history, q_u);
#else
    return texture(aurea_source, q_u);
#endif
}
""" + ps["body"]
    p = [F("blurAmount", "Blur Amount (shutter)", 0.5, 0, 4), F("quality", "Sample Quality", 100, 10, 200)]
    p += flow_params(64)
    p += [E("vecSource", "Motion Vectors", ["Estimate From Frames", "From Vector Layer"], 0),
          vis(LI("vecLayer", "Vector Layer (RG = XY)"), "vecSource", 1),
          vis(F("vecScale", "Vector Max Displacement", 64, 1, 2048), "vecSource", 1),
          vis(B("vecInvertY", "Invert Y", False), "vecSource", 1),
          LI("fgLayer", "Foreground Matte (separate motion)"),
          E("view", "View", ["Result", "Motion Vectors"], 0)]
    presets = [{"id": "film", "name": "Film Shutter (180)", "set": {"blurAmount": 0.5}},
               {"id": "long", "name": "Long Shutter (360)", "set": {"blurAmount": 1.0}},
               {"id": "fast", "name": "Fast Action", "set": {"blurAmount": 0.75, "maxDisplace": 160}},
               {"id": "cgi", "name": "CG Vectors", "set": {"vecSource": 1}}]
    return fx("motion-blur", "RX ReelSmart Motion Blur", "ReelSmart Motion Blur", "Time",
              "Adds natural motion blur from tracked motion: coarse-to-fine optical flow against the previous frame (or "
              "a vector layer), edge-aware vector smoothing, and a gather blur along each pixel's vector that only uses "
              "samples whose own motion reaches the pixel, with shutter amount, quality, foreground matte and a vector "
              "view. Needs sequential playback.", p, passes, uses=["history"], presets=presets)


# ======================================================================== Twixtor
TWX = FLOWVIS + r"""
vec4 tw_b(vec2 uv) { return texture(nextLayer, aurea_layer_uv(uv)); }
vec4 aurea_main(vec2 uv) {
    vec4 q_a = texture(aurea_source, uv);
    if (!nextLayer_connected) return q_a;
    float q_f = clamp(framePos, 0.0, 1.0);
    int q_m = int(interp + 0.5);
    vec2 q_v = q_up(FLOW, uv).rg;
    if (int(view + 0.5) == 1) return vec4(rx_flowcol(q_v, maxDisplace * 0.25 * aurea.layer.x / 1920.0), 1.0);
    if (q_m == 0) return q_f < 0.5 ? q_a : tw_b(uv);
    if (q_m == 1) return mix(q_a, tw_b(uv), q_f);
    int q_n = int(shutter * 16.0) > 0 && motionBlurOn > 0.5 ? 8 : 1;
    vec4 q_acc = vec4(0.0);
    for (int q_k = 0; q_k < 8; ++q_k) {
        if (q_k >= q_n) break;
        float q_ff = q_n > 1 ? clamp(q_f + (float(q_k) / 7.0 - 0.5) * shutter, 0.0, 1.0) : q_f;
        vec2 q_ua = uv - aurea_px_to_uv(q_v * q_ff); vec2 q_ub = uv + aurea_px_to_uv(q_v * (1.0 - q_ff));
        vec4 q_wa = texture(aurea_source, q_ua); vec4 q_wb = tw_b(q_ub);
        float q_w = q_ff;
        if (q_m == 3) {
            // occlusion handling: where the two warps disagree, trust the temporally nearer frame
            float q_e = dot(abs(q_wa.rgb - q_wb.rgb), vec3(0.333));
            float q_o = smoothstep(0.04, 0.2 + occlusion * 0.002, q_e);
            q_w = mix(q_ff, step(0.5, q_ff), q_o);
        }
        q_acc += mix(q_wa, q_wb, q_w);
    }
    return q_acc / float(q_n);
}
"""


def twixtor():
    g = G()
    fl = flow_graph(g, "tf", "texture(nextLayer, aurea_layer_uv(q_u))")
    passes = g.final(TWX.replace("FLOW", fl), [fl])
    p = [LI("nextLayer", "Next Frame Layer"),
         F("framePos", "Frame Position (0 = this, 1 = next)", 0.5, 0, 1),
         E("interp", "Frame Interpolation", ["Nearest", "Blend", "Motion Weighted Blend", "Motion Warp with Occlusion"], 3),
         F("occlusion", "Occlusion Sensitivity", 50, 0, 100),
         B("motionBlurOn", "Motion Blur", False), vis(F("shutter", "Shutter (fraction of a frame)", 0.5, 0, 1), "motionBlurOn", True)]
    p += flow_params(48)
    p += [E("view", "View", ["Result", "Motion Vectors"], 0)]
    presets = [{"id": "half", "name": "Midpoint Frame", "set": {"framePos": 0.5}},
               {"id": "smooth", "name": "Smooth Vectors", "set": {"smoothing": 20}},
               {"id": "sharp", "name": "Detailed Motion", "set": {"smoothing": 3, "vectorDetail": 160}},
               {"id": "blur", "name": "Retime With Motion Blur", "set": {"motionBlurOn": True, "shutter": 0.5}}]
    return fx("retime", "RX Twixtor", "Twixtor", "Time",
              "Optical-flow frame interpolation between this frame and a next-frame layer (the same clip offset by one "
              "frame): nearest, blend, motion-weighted blend or motion warp with occlusion handling, optional motion "
              "blur and a vector view. Animate Frame Position to create any in-between frame for slow motion.",
              p, passes, presets=presets)


# ======================================================================== DE:Noise
DN_FINAL = r"""
vec3 dn_ycc(vec3 q_c) { return vec3(dot(q_c, vec3(0.2126, 0.7152, 0.0722)), q_c.b - dot(q_c, vec3(0.2126, 0.7152, 0.0722)), q_c.r - dot(q_c, vec3(0.2126, 0.7152, 0.0722))); }
vec3 dn_rgb(vec3 q_y) { float q_r = q_y.z + q_y.x; float q_b = q_y.y + q_y.x; return vec3(q_r, (q_y.x - 0.2126 * q_r - 0.0722 * q_b) / 0.7152, q_b); }
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    vec4 q_f = texture(dn1, uv); vec4 q_c = texture(dn2, uv);
    vec3 q_ys = dn_ycc(q_s.rgb); vec3 q_yf = dn_ycc(q_f.rgb); vec3 q_yc = dn_ycc(q_c.rgb);
    float q_y = mix(q_ys.x, q_yf.x, lumaAmount * 0.01);
    vec2 q_ch = mix(q_ys.yz, q_yc.yz, chromaAmount * 0.01);
    float q_det = (q_ys.x - q_yf.x) * detailKeep * 0.01;
    q_y += q_det;
    q_y += (q_yf.x - q_yc.x) * sharpen * 0.01;
    vec3 q_o = dn_rgb(vec3(q_y, q_ch));
    vec4 q_out = vec4(q_o, q_s.a);
#ifdef AUREA_HISTORY
    if (temporal > 0.0) {
        vec4 q_h = texture(aurea_history, uv);
        float q_d = dot(abs(q_h.rgb - q_out.rgb), vec3(0.333));
        float q_w = (1.0 - smoothstep(motionThr * 0.002, motionThr * 0.002 + 0.06, q_d)) * temporal * 0.01 * 0.85;
        q_out = mix(q_out, q_h, q_w);
    }
#endif
    if (grainAdd > 0.0) {
        float q_n = q_hash3(vec3(gx_px(uv), floor(aurea.time.x * 30.0))).x - 0.5;
        q_out.rgb += q_n * grainAdd * 0.0006 * q_s.a;
    }
    if (int(view + 0.5) == 1) return vec4(vec3(0.5) + (q_s.rgb - q_out.rgb) * 4.0, 1.0);
    return q_out;
}
"""


def de_noise():
    g = G()
    g.add(bilateral("aurea_source", f"spatialRadius * {K} + 0.5", "lumaThr * 0.004 + 0.003"), "dn1", 1.0)
    g.add(bilateral("dn1", f"spatialRadius * 2.5 * {K} + 0.5", "chromaThr * 0.004 + 0.003"), "dn2", 0.5, ["dn1"])
    passes = g.final(DN_FINAL, ["dn1", "dn2"])
    p = [F("spatialRadius", "Spatial Radius", 3, 0, 30), F("lumaThr", "Luma Threshold", 15, 0, 100),
         F("lumaAmount", "Luma Reduction", 80, 0, 100), F("chromaThr", "Chroma Threshold", 25, 0, 100),
         F("chromaAmount", "Chroma Reduction", 100, 0, 100), F("detailKeep", "Detail Preservation", 20, 0, 100),
         F("sharpen", "Sharpen", 0, 0, 300),
         F("temporal", "Temporal Reduction", 50, 0, 100), F("motionThr", "Motion Threshold", 20, 0, 100),
         F("grainAdd", "Add Grain", 0, 0, 100), E("view", "View", ["Result", "Removed Noise"], 0)]
    presets = [{"id": "light", "name": "Light", "set": {"lumaAmount": 50, "temporal": 30}},
               {"id": "night", "name": "Low Light", "set": {"spatialRadius": 5, "lumaThr": 30, "chromaThr": 45, "temporal": 70}},
               {"id": "chroma", "name": "Chroma Only", "set": {"lumaAmount": 0, "chromaAmount": 100}},
               {"id": "fine", "name": "Fine Detail", "set": {"detailKeep": 45, "sharpen": 40}}]
    return fx("de-noise", "RX DE:Noise", "RE:Vision DE:Noise", "Noise & Grain",
              "Separate luma and chroma noise reduction (two bilateral scales in Y'CbCr), detail preservation, "
              "sharpening, motion-gated temporal recursion against the previous output, grain re-injection and a "
              "removed-noise view.", p, passes, uses=["history"], presets=presets)


# ======================================================================== DE:Flicker
DF_STATS = r"""
vec4 aurea_main(vec2 uv) {
    ivec2 q_t = ivec2(gl_FragCoord.xy);
    if (q_t.y > 0 || q_t.x > 1) return vec4(0.0);
    vec3 q_acc = vec3(0.0); float q_n = 0.0;
    for (int q_j = 0; q_j < 16; ++q_j) for (int q_i = 0; q_i < 16; ++q_i) {
        vec2 q_l = (vec2(float(q_i), float(q_j)) + 0.5) / 16.0;
        q_l = mix(vec2(0.5), q_l, analysisArea * 0.01);
        vec2 q_u = aurea_uv_from_layer(q_l);
#ifdef AUREA_HISTORY
        vec4 q_s = q_t.x == 0 ? texture(aurea_source, q_u) : texture(aurea_history, q_u);
#else
        vec4 q_s = texture(aurea_source, q_u);
#endif
        q_acc += q_s.rgb; q_n += 1.0;
    }
    return vec4(q_acc / q_n, 1.0);
}
"""
DF_FINAL = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
#ifdef AUREA_HISTORY
    vec3 q_cur; vec3 q_ref;
    if (int(mode + 0.5) == 0) { q_cur = texelFetch(dfs, ivec2(0, 0), 0).rgb; q_ref = texelFetch(dfs, ivec2(1, 0), 0).rgb; }
    else { q_cur = q_up(dfc, uv).rgb; q_ref = q_up(dfh, uv).rgb; }
    vec3 q_g;
    if (perChannel > 0.5) q_g = (q_ref + 1e-3) / (q_cur + 1e-3);
    else q_g = vec3((gx_l(q_ref) + 1e-3) / (gx_l(q_cur) + 1e-3));
    q_g = clamp(q_g, vec3(1.0 / (1.0 + maxCorr * 0.01)), vec3(1.0 + maxCorr * 0.01));
    q_g = pow(q_g, vec3(strength * 0.01 * (1.0 - adapt * 0.01)));
    bool q_first = aurea.time.x < 1.0 / 60.0;
    return q_first ? q_s : vec4(q_s.rgb * q_g, q_s.a);
#else
    return q_s;
#endif
}
"""


def de_flicker():
    g = G()
    g.add(DF_STATS, "dfs", 0.125)
    dfc = gauss_hv(g, "dfc", "aurea_source", f"regionSize * {K}", 0.125, active="int(mode + 0.5) == 1", src_scale=1.0)
    g.add("""
vec4 aurea_main(vec2 uv) {
#ifdef AUREA_HISTORY
    return texture(aurea_history, uv);
#else
    return texture(aurea_source, uv);
#endif
}""", "dfr", 0.25)
    dfh = gauss_hv(g, "dfh", "dfr", f"regionSize * {K}", 0.125, active="int(mode + 0.5) == 1", src_scale=0.25)
    passes = g.final(DF_FINAL.replace("q_up(dfc,", f"q_up({dfc},").replace("q_up(dfh,", f"q_up({dfh},"), ["dfs", dfc, dfh])
    p = [E("mode", "Mode", ["Global (whole frame)", "Local (regions)"], 0), F("strength", "Strength", 100, 0, 100),
         F("adapt", "Follow Real Changes", 10, 0, 100), F("maxCorr", "Maximum Correction", 50, 0, 400),
         B("perChannel", "Per-Channel (color flicker)", True),
         F("analysisArea", "Analysis Area", 90, 10, 100),
         vis(F("regionSize", "Region Size", 120, 4, 1000), "mode", 1)]
    presets = [{"id": "timelapse", "name": "Timelapse", "set": {"mode": 0, "strength": 100, "adapt": 5}},
               {"id": "lights", "name": "Mains Light Flicker", "set": {"mode": 1, "regionSize": 200, "adapt": 0}},
               {"id": "film", "name": "Old Film", "set": {"mode": 1, "regionSize": 80, "maxCorr": 100}}]
    return fx("de-flicker", "RX DE:Flicker", "RE:Vision DE:Flicker", "Time",
              "Removes brightness and colour flicker by matching each frame to the previous corrected frame, globally "
              "or per region, with strength, a rate for following real exposure changes, maximum correction and "
              "per-channel mode. Needs sequential playback.", p, passes, uses=["history"], presets=presets)


# ======================================================================== FieldsKit
FK = r"""
vec4 fk_row(vec2 q_l, float q_dy) { return texture(aurea_source, aurea_uv_from_layer(q_l + vec2(0.0, q_dy) / aurea.layer.xy)); }
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    vec2 q_l = aurea_layer_uv(uv);
    float q_row = floor(q_l.y * aurea.layer.y);
    int q_keep = (int(dominance + 0.5) + int(outField + 0.5)) - ((int(dominance + 0.5) + int(outField + 0.5)) / 2) * 2;
    bool q_own = int(q_row - floor(q_row / 2.0) * 2.0) == q_keep;
    if (int(mode + 0.5) == 1) {   // add interlacing: the other field comes from the previous frame
#ifdef AUREA_HISTORY
        return q_own ? q_s : texture(aurea_history, uv);
#else
        return q_s;
#endif
    }
    vec2 q_lc = vec2(q_l.x, (q_row + 0.5) / aurea.layer.y);
    if (q_own) return fieldShift > 0.5 ? mix(q_s, fk_row(q_lc, int(dominance + 0.5) == 0 ? 1.0 : -1.0), 0.5) : q_s;
    vec4 q_up_ = fk_row(q_lc, -1.0); vec4 q_dn = fk_row(q_lc, 1.0);
    int q_m = int(method + 0.5);
    vec4 q_r;
    if (q_m == 0) q_r = int(dominance + 0.5) == 0 ? q_up_ : q_dn;
    else if (q_m == 1) q_r = 0.5 * (q_up_ + q_dn);
    else {
        // edge-adaptive line averaging over 5 directions
        float q_bd = 1e9; q_r = 0.5 * (q_up_ + q_dn);
        for (int q_k = -2; q_k <= 2; ++q_k) {
            vec2 q_o = vec2(float(q_k), 0.0) / aurea.layer.xy;
            vec4 q_a = texture(aurea_source, aurea_uv_from_layer(q_lc + vec2(0.0, -1.0) / aurea.layer.xy + q_o));
            vec4 q_b = texture(aurea_source, aurea_uv_from_layer(q_lc + vec2(0.0, 1.0) / aurea.layer.xy - q_o));
            float q_d = dot(abs(q_a.rgb - q_b.rgb), vec3(1.0)) + float(q_k * q_k) * 0.01;
            if (q_d < q_bd) { q_bd = q_d; q_r = 0.5 * (q_a + q_b); }
        }
    }
    if (q_m == 3) {
#ifdef AUREA_HISTORY
        float q_mv = dot(abs(texture(aurea_history, uv).rgb - q_s.rgb), vec3(0.333));
        q_r = mix(q_s, q_r, smoothstep(motionThr * 0.002, motionThr * 0.002 + 0.05, q_mv));
#endif
    }
    return q_r;
}
"""


def fieldskit():
    p = [E("mode", "Mode", ["Deinterlace", "Add Interlacing"], 0),
         E("dominance", "Field Dominance", ["Upper Field First", "Lower Field First"], 0),
         E("outField", "Output Field", ["First Field", "Second Field"], 0),
         E("method", "Reconstruction", ["Line Double", "Line Interpolate", "Edge Adaptive", "Motion Adaptive"], 2),
         F("motionThr", "Motion Threshold", 15, 0, 100), B("fieldShift", "Compensate Field Offset", False)]
    return fx("fieldskit", "RX FieldsKit", "RE:Vision FieldsKit", "Time",
              "Deinterlacing with field dominance and output field: line doubling, interpolation, five-direction "
              "edge-adaptive interpolation or motion-adaptive weave (static areas keep both fields), field offset "
              "compensation, and an interlacing mode that weaves in the previous frame.",
              p, G().final(FK), uses=["history"])


EFFECTS = [rsmb(), twixtor(), de_noise(), de_flicker(), fieldskit()]
