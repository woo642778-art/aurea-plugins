"""Satori Block Swap and Pixelocybe counterparts.

Block Swap: the frame is cut into blocks (optionally some blocks split in four) and blocks trade places. Swap Pairs
is a true exchange: blocks are grouped in aligned 2^n x 2^n groups (n from Spread) and each group draws one XOR key,
so block A shows B exactly when B shows A. Random Source lets each block copy any block within the spread, and
Shift Rows / Shift Columns slide whole lines of blocks. A luminance (or saturation, alpha, map layer) window filters
which blocks may move, the draw changes N times per second with a hold, and a slide Progress animates the blocks from
their place to the swapped place, which makes a transition. Swapped blocks can take their pixels from the same frame,
the previous output (frozen blocks) or another layer (a time-shifted copy or the next shot). Per-block flips, channel
shifts, brightness jitter, inversion and borders finish the glitch.

Pixelocybe: a mosaic and displacement hybrid driven by luminance (of the layer or of a second layer). A mapping curve
(linear, smooth, exponential, logarithmic, steps, sine, triangle or a custom curve, with an evolution offset) turns
intensity into block size: the grid is refined level by level from the largest block, and a block stops splitting
when its intensity asks for a block at least that large, so the mosaic adapts like a quadtree. Each block is filled
with its mean colour, a displaced and zoomed piece of the image, or a mirrored tile, and intensity can also rotate the
hue for the psychedelic look.
"""
from lib import F, I, A, PT, C, B, E, LI, CV, vis
from px_common import G, PX, fx, dir_gauss

# ======================================================================== Block Swap
BS = PX + r"""
float bs_val(vec4 q_c, int q_m) {
    vec3 q_s = px_tosrgb(q_c.a > 1e-5 ? q_c.rgb / q_c.a : vec3(0.0));
    if (q_m == 1) { float q_mx = max(q_s.r, max(q_s.g, q_s.b)), q_mn = min(q_s.r, min(q_s.g, q_s.b)); return q_mx > 1e-4 ? (q_mx - q_mn) / q_mx : 0.0; }
    if (q_m == 2) return q_c.a;
    return dot(q_s, vec3(0.2126, 0.7152, 0.0722));
}
vec4 bs_read(vec2 q_q, int q_src) {
    vec2 q_L = aurea.layer.xy;
    if (wrapEdges > 0.5) q_q = mod(q_q, q_L); else q_q = clamp(q_q, vec2(0.5), q_L - 0.5);
    vec2 q_u = px_uv(q_q);
    if (q_src == 1) {
#ifdef AUREA_HISTORY
        return texture(aurea_history, q_u);
#else
        return texture(aurea_source, q_u);
#endif
    }
    if (q_src == 2 && otherLayer_connected) return texture(otherLayer, aurea_layer_uv(q_u));
    return texture(aurea_source, q_u);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_p = px_px(uv);
    vec2 q_bs = max(vec2(blockWidth, blockHeight) * px_k(), vec2(2.0));
    // draw epoch: N draws per second, each held for Hold draws
    float q_ep = floor(aurea.time.x * max(changesPerSecond, 0.0) / max(hold, 1.0));
    if (changesPerSecond <= 0.0) q_ep = 0.0;
    float q_sd = randomSeed * 13.1 + q_ep * 7.7;
    bool q_on = q_hash1(vec3(q_ep, randomSeed, 91.0)) < activeProbability * 0.01;
    // grid (optional one-level split)
    vec2 q_b = floor(q_p / q_bs);
    vec2 q_size = q_bs;
    if (q_hash1(vec3(q_b, q_sd + 5.0)) < subdivide * 0.01) { q_size = q_bs * 0.5; q_b = floor(q_p / q_size); }
    vec2 q_org = q_b * q_size;
    vec2 q_loc = q_p - q_org;
    // block filter (mean of 4x4 samples of the destination block)
    int q_fm = int(filterSource + 0.5);
    float q_v = 0.0;
    for (int q_i = 0; q_i < 16; ++q_i) {
        vec2 q_o = (vec2(float(q_i % 4), float(q_i / 4)) + 0.5) / 4.0 * q_size;
        vec2 q_u = px_uv(clamp(q_org + q_o, vec2(0.5), aurea.layer.xy - 0.5));
        q_v += q_fm == 3 ? (mapLayer_connected ? bs_val(texture(mapLayer, aurea_layer_uv(q_u)), 0) : bs_val(texture(aurea_source, q_u), 0))
                         : bs_val(texture(aurea_source, q_u), q_fm);
    }
    q_v /= 16.0;
    bool q_pass = q_v >= filterLow * 0.01 && q_v <= filterHigh * 0.01;
    if (invertFilter > 0.5) q_pass = !q_pass;
    // source block
    int q_mode = int(swapMode + 0.5);
    float q_spr = max(spread, 1.0);
    vec2 q_sb = q_b;
    bool q_sw = false;
    if (q_mode == 0) {                       // swap pairs: XOR key per aligned group (an involution)
        int q_n = int(clamp(ceil(log2(q_spr + 1.0)), 1.0, 8.0));
        int q_g = 1 << q_n;
        ivec2 q_ib = ivec2(q_b);
        ivec2 q_grp = ivec2(floor(q_b / float(q_g)));
        ivec2 q_lc = q_ib - q_grp * q_g;
        vec3 q_h = q_hash3(vec3(vec2(q_grp), q_sd + 11.0));
        ivec2 q_key = ivec2(floor(q_h.xy * float(q_g))) ;
        if (swapAxis > 0.5 && swapAxis < 1.5) q_key.y = 0;
        if (swapAxis > 1.5) q_key.x = 0;
        ivec2 q_pl = ivec2(q_lc.x ^ q_key.x, q_lc.y ^ q_key.y);
        ivec2 q_pb = q_grp * q_g + q_pl;
        vec2 q_lo = vec2(min(q_ib, q_pb)), q_hi2 = vec2(max(q_ib, q_pb));
        float q_dec = q_hash1(vec3(q_lo + q_hi2 * 1.37, q_sd + 3.0));
        q_sw = (q_key.x != 0 || q_key.y != 0) && q_dec < amount * 0.01;
        q_sb = vec2(q_pb);
    } else if (q_mode == 1) {                // random source within the spread
        vec3 q_h = q_hash3(vec3(q_b, q_sd + 17.0));
        q_sw = q_h.z < amount * 0.01;
        vec2 q_d = floor((q_h.xy - 0.5) * 2.0 * q_spr + 0.5);
        if (swapAxis > 0.5 && swapAxis < 1.5) q_d.y = 0.0;
        if (swapAxis > 1.5) q_d.x = 0.0;
        q_sb = q_b + q_d;
    } else if (q_mode == 2) {                // shift rows
        vec3 q_h = q_hash3(vec3(0.0, q_b.y, q_sd + 23.0));
        q_sw = q_h.z < amount * 0.01;
        q_sb = q_b + vec2(floor((q_h.x - 0.5) * 2.0 * q_spr + 0.5), 0.0);
    } else {                                 // shift columns
        vec3 q_h = q_hash3(vec3(q_b.x, 0.0, q_sd + 29.0));
        q_sw = q_h.z < amount * 0.01;
        q_sb = q_b + vec2(0.0, floor((q_h.x - 0.5) * 2.0 * q_spr + 0.5));
    }
    if (!q_on || !q_pass) q_sw = false;
    if (!q_sw) {
        if (showGrid > 0.5) {
            vec2 q_e = min(q_loc, q_size - q_loc);
            if (min(q_e.x, q_e.y) < 1.0) return mix(q_src, vec4(1.0, 0.2, 0.2, 1.0), 0.6);
        }
        return q_src;
    }
    vec3 q_hb = q_hash3(vec3(q_b, q_sd + 41.0));
    vec2 q_l2 = q_loc;
    if (q_hb.x < flipProbability * 0.01) q_l2.x = q_size.x - q_l2.x;
    if (q_hb.y < flipProbability * 0.01 * 0.5) q_l2.y = q_size.y - q_l2.y;
    vec2 q_target = q_sb * q_size + q_l2;
    // slide progress: content travels from its own block to the swapped one
    float q_pr = clamp(progress * 0.01, 0.0, 1.0);
    vec2 q_q = mix(q_p, q_target, q_pr);
    int q_ts = int(swapSource + 0.5);
    vec4 q_c = bs_read(q_q, q_ts);
    // channel shift per block
    if (channelShift > 0.0) {
        float q_cs = (q_hb.z - 0.5) * 2.0 * channelShift * px_k();
        vec4 q_r = bs_read(q_q + vec2(q_cs, 0.0), q_ts), q_bl = bs_read(q_q - vec2(q_cs, 0.0), q_ts);
        q_c = vec4(q_r.r, q_c.g, q_bl.b, max(q_c.a, max(q_r.a, q_bl.a)));
    }
    vec3 q_h2 = q_hash3(vec3(q_b, q_sd + 53.0));
    q_c.rgb *= 1.0 + brightnessJitter * 0.01 * (q_h2.x - 0.5) * 2.0;
    if (q_h2.y < invertProbability * 0.01) q_c.rgb = q_c.a - q_c.rgb;
    q_c.rgb = max(q_c.rgb, 0.0);
    if (borderWidth > 0.0) {
        vec2 q_e = min(q_loc, q_size - q_loc);
        float q_bw = borderWidth * px_k();
        float q_m = 1.0 - smoothstep(q_bw - 0.5, q_bw + 0.5, min(q_e.x, q_e.y));
        q_c = mix(q_c, vec4(px_tolin(borderColor.rgb), 1.0), q_m * borderOpacity * 0.01);
    }
    q_c = mix(q_src, q_c, blockOpacity * 0.01);
    return mix(q_src, q_c, mixAmount * 0.01);
}
"""


def block_swap():
    g = G(); g.final(BS)
    params = [
        F("blockWidth", "Block Width (px)", 80, 2, 2000), F("blockHeight", "Block Height (px)", 80, 2, 2000),
        F("subdivide", "Split Blocks In Four (%)", 0, 0, 100),
        E("swapMode", "Swap Mode", ["Swap Pairs", "Random Source", "Shift Rows", "Shift Columns"], 0),
        E("swapAxis", "Swap Along", ["Both Axes", "Horizontal Only", "Vertical Only"], 0),
        F("spread", "Spread (blocks)", 4, 1, 128),
        F("amount", "Amount (%)", 40, 0, 100),
        F("changesPerSecond", "Changes Per Second (0 = still)", 8, 0, 60),
        F("hold", "Hold (draws)", 1, 1, 60),
        F("activeProbability", "Glitch Probability Per Draw (%)", 100, 0, 100),
        E("filterSource", "Filter By", ["Luminance", "Saturation", "Alpha", "Map Layer Luminance"], 0),
        LI("mapLayer", "Map Layer"),
        F("filterLow", "Filter Low (%)", 0, 0, 100), F("filterHigh", "Filter High (%)", 100, 0, 100),
        B("invertFilter", "Invert Filter"),
        E("swapSource", "Swapped Pixels From", ["This Frame", "Previous Output (freeze)", "Other Layer"], 0),
        LI("otherLayer", "Other Layer (time-shifted copy or next shot)"),
        F("progress", "Swap Progress (%)", 100, 0, 100),
        F("flipProbability", "Flip Blocks (%)", 0, 0, 100),
        F("channelShift", "Channel Shift (px)", 0, 0, 200),
        F("brightnessJitter", "Brightness Jitter (%)", 0, 0, 100),
        F("invertProbability", "Invert Blocks (%)", 0, 0, 100),
        F("borderWidth", "Border Width (px)", 0, 0, 40), C("borderColor", "Border Colour", "#000000"),
        F("borderOpacity", "Border Opacity (%)", 100, 0, 100),
        F("blockOpacity", "Block Opacity (%)", 100, 0, 100),
        B("wrapEdges", "Wrap At Edges", True),
        B("showGrid", "Show Grid On Still Blocks"),
        F("randomSeed", "Random Seed", 1, 0, 10000),
        F("mixAmount", "Mix (%)", 100, 0, 100),
    ]
    presets = [
        {"name": "Block Shuffle", "set": {}},
        {"name": "Tiny Noise Blocks", "set": {"blockWidth": 12, "blockHeight": 12, "amount": 25, "spread": 8, "changesPerSecond": 24}},
        {"name": "Wide Strips", "set": {"blockWidth": 400, "blockHeight": 24, "swapMode": 2, "spread": 3, "amount": 50}},
        {"name": "Vertical Bars", "set": {"blockWidth": 30, "blockHeight": 2000, "swapMode": 0, "swapAxis": 1, "spread": 6, "amount": 60}},
        {"name": "Mixed Size Glitch", "set": {"subdivide": 50, "blockWidth": 120, "blockHeight": 90, "channelShift": 12, "amount": 35}},
        {"name": "Highlights Only", "set": {"filterLow": 60, "amount": 70, "blockWidth": 40, "blockHeight": 40}},
        {"name": "Frozen Blocks", "set": {"swapSource": 1, "changesPerSecond": 4, "amount": 30}},
        {"name": "Block Transition", "set": {"swapSource": 2, "swapMode": 1, "spread": 1, "changesPerSecond": 0, "amount": 50}},
        {"name": "Sliding Puzzle", "set": {"progress": 50, "changesPerSecond": 0, "amount": 60, "borderWidth": 3}},
        {"name": "Corrupted Tiles", "set": {"flipProbability": 40, "invertProbability": 10, "brightnessJitter": 40, "blockWidth": 48, "blockHeight": 48}},
        {"name": "Bursts", "set": {"activeProbability": 50, "changesPerSecond": 12, "amount": 60}},
    ]
    return fx("block-swap", "Block Swap", "Block Swap", "Stylize",
              "Shuffles blocks of the image: true pair swaps, random sources, shifted rows or columns, optional split"
              " blocks, spread and amount, draws per second with hold and burst probability, a block filter by"
              " luminance, saturation, alpha or a map layer, pixels from this frame, the previous output or another"
              " layer, slide progress for transitions, and per-block flips, channel shift, jitter, inversion and"
              " borders.",
              params, g.passes, presets=presets, uses=["history"])


# ======================================================================== Pixelocybe
PC = PX + r"""
float pc_int(vec2 q_q) {                      // intensity at a layer point (smoothed)
    vec2 q_u = px_uv(clamp(q_q, vec2(0.5), aurea.layer.xy - 0.5));
    vec4 q_c = intensityLayer_connected && intensitySource > 0.5 ? texture(intensityLayer, aurea_layer_uv(q_u)) : texture(pcbb, q_u);
    vec3 q_s = px_tosrgb(q_c.a > 1e-5 ? q_c.rgb / q_c.a : vec3(0.0));
    float q_v = dot(q_s, vec3(0.2126, 0.7152, 0.0722));
    if (intensityChannel > 0.5 && intensityChannel < 1.5) q_v = q_c.a;
    if (intensityChannel > 1.5) { float q_mx = max(q_s.r, max(q_s.g, q_s.b)), q_mn = min(q_s.r, min(q_s.g, q_s.b)); q_v = q_mx > 1e-4 ? (q_mx - q_mn) / q_mx : 0.0; }
    return invertIntensity > 0.5 ? 1.0 - q_v : q_v;
}
float pc_curve(float q_v) {
    float q_t = clamp((q_v - inputBlack * 0.01) / max((inputWhite - inputBlack) * 0.01, 1e-3), 0.0, 1.0);
    q_t = q_t + evolution * 0.01 + aurea.time.x * evolutionSpeed * 0.01;
    int q_c = int(curveType + 0.5);
    float q_f = fract(q_t), q_cl = clamp(q_t, 0.0, 1.0);
    float q_fr = max(curveFrequency, 0.1);
    if (q_c == 0) return q_cl;
    if (q_c == 1) return q_cl * q_cl * (3.0 - 2.0 * q_cl);
    if (q_c == 2) return (exp2(q_cl * curvePower) - 1.0) / (exp2(curvePower) - 1.0);
    if (q_c == 3) return log2(1.0 + q_cl * (exp2(curvePower) - 1.0)) / curvePower;
    if (q_c == 4) return floor(q_cl * max(curveSteps, 1.0) + 0.5) / max(curveSteps, 1.0);
    if (q_c == 5) return 0.5 - 0.5 * cos(q_t * q_fr * 6.2831853);
    if (q_c == 6) return 1.0 - abs(fract(q_t * q_fr) * 2.0 - 1.0);
    return clamp(customCurve(q_cl), 0.0, 1.0);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_p = px_px(uv);
    float q_mx = max(maxBlock * px_k(), 2.0), q_mn = max(minBlock * px_k(), 1.0);
    // refine from the largest block: stop when the block's intensity asks for a block at least this large
    float q_s = q_mx; vec2 q_cell = vec2(0.0), q_ctr = q_p; float q_v = 0.0, q_m = 0.0;
    float q_brick = brickOffset * 0.01;
    for (int q_i = 0; q_i < 10; ++q_i) {
        vec2 q_pp = q_p; q_pp.x += floor(q_p.y / q_s) * q_s * q_brick;
        q_cell = floor(q_pp / q_s);
        q_ctr = (q_cell + 0.5) * q_s; q_ctr.x -= floor(q_p.y / q_s) * q_s * q_brick;
        q_v = pc_int(q_ctr);
        q_m = pc_curve(q_v);
        float q_want = mix(q_mx, q_mn, q_m);
        if (q_want >= q_s * 0.999 || q_s * 0.5 < q_mn) break;
        q_s *= 0.5;
    }
    vec2 q_loc = q_p - q_ctr;                 // -s/2..s/2
    int q_fill = int(fillMode + 0.5);
    vec2 q_dir = vec2(cos(displaceAngle), sin(displaceAngle));
    vec2 q_disp = q_dir * (q_m - displaceCenter * 0.01) * displacement * px_k();
    vec4 q_c;
    if (q_fill == 0) {                        // block mean colour (3x3 taps of the smoothed source)
        q_c = vec4(0.0);
        for (int q_k = 0; q_k < 9; ++q_k) {
            vec2 q_o = (vec2(float(q_k % 3), float(q_k / 3)) - 1.0) * q_s * 0.3;
            q_c += texture(pcbb, px_uv(clamp(q_ctr + q_o + q_disp, vec2(0.5), aurea.layer.xy - 0.5)));
        }
        q_c /= 9.0;
    } else {
        float q_z = 1.0 + (zoom * 0.01 - 1.0) * mix(1.0, q_m, zoomByIntensity * 0.01);
        vec2 q_l = q_loc;
        if (q_fill == 2) q_l = abs(q_l) * sign(mod(q_cell, 2.0) - 0.5 + 1e-3);
        vec2 q_q = q_ctr + q_l / max(q_z, 0.05) + q_disp;
        q_c = texture(aurea_source, px_uv(clamp(q_q, vec2(0.5), aurea.layer.xy - 0.5)));
    }
    // psychedelic hue rotation by intensity
    if (hueShift != 0.0 || hueSpeed != 0.0) {
        vec3 q_d = px_tosrgb(q_c.a > 1e-5 ? q_c.rgb / q_c.a : vec3(0.0));
        float q_a = (q_m * hueShift + aurea.time.x * hueSpeed) / 360.0 * 6.2831853;
        vec3 q_k = vec3(0.57735);
        q_d = q_d * cos(q_a) + cross(q_k, q_d) * sin(q_a) + q_k * dot(q_k, q_d) * (1.0 - cos(q_a));
        q_c.rgb = px_tolin(clamp(q_d, 0.0, 1.0)) * q_c.a;
    }
    // gap and rounded corners
    float q_gap = gap * px_k() * 0.5;
    vec2 q_h = vec2(q_s * 0.5) - q_gap;
    float q_r = min(cornerRadius * 0.01 * q_h.x, q_h.x);
    vec2 q_q2 = abs(q_loc) - (q_h - q_r);
    float q_sd = length(max(q_q2, 0.0)) + min(max(q_q2.x, q_q2.y), 0.0) - q_r;
    float q_in = 1.0 - smoothstep(-0.5, 0.5, q_sd);
    if (gap > 0.0 || cornerRadius > 0.0) {
        vec4 q_bg = gapFill > 0.5 ? vec4(px_tolin(gapColor.rgb), 1.0) * q_src.a : vec4(0.0);
        q_c = mix(q_bg, q_c, q_in);
    }
    if (showBlocks > 0.5) q_c = vec4(vec3(q_m), 1.0);
    return mix(q_src, q_c, mixAmount * 0.01);
}
"""


def pixelocybe():
    g = G()
    dir_gauss(g, "pcb", "aurea_source", "smoothing * px_k()", "vec2(1.0, 0.0)", "vec2(0.0, 1.0)", 0.5, prelude=PX)
    g.final(PC, ["pcbb"])
    params = [
        F("maxBlock", "Largest Block (px)", 128, 2, 2000), F("minBlock", "Smallest Block (px)", 8, 1, 1000),
        E("intensitySource", "Intensity From", ["This Layer", "Intensity Layer"], 0),
        LI("intensityLayer", "Intensity Layer"),
        E("intensityChannel", "Intensity Channel", ["Luminance", "Alpha", "Saturation"], 0),
        B("invertIntensity", "Invert Intensity"),
        F("smoothing", "Intensity Smoothing (px)", 6, 0, 100),
        F("inputBlack", "Input Black (%)", 0, 0, 100), F("inputWhite", "Input White (%)", 100, 0, 100),
        E("curveType", "Mosaic Curve", ["Linear", "Smooth", "Exponential", "Logarithmic", "Steps", "Sine Waves",
                                        "Triangle Waves", "Custom Curve"], 0),
        F("curvePower", "Curve Power", 4, 0.1, 20), F("curveSteps", "Curve Steps", 4, 1, 32),
        F("curveFrequency", "Wave Frequency", 2, 0.1, 50),
        vis(CV("customCurve", "Custom Curve"), "curveType", 7),
        F("evolution", "Evolution (%)", 0, -1000, 1000), F("evolutionSpeed", "Evolution Speed (%/s)", 0, -500, 500),
        E("fillMode", "Block Fill", ["Mean Colour", "Displaced Image", "Mirrored Tiles"], 0),
        F("displacement", "Displacement (px)", 0, -2000, 2000), A("displaceAngle", "Displacement Direction", 0),
        F("displaceCenter", "Displacement Centre (%)", 50, 0, 100),
        F("zoom", "Block Zoom (%)", 100, 5, 1000), F("zoomByIntensity", "Zoom By Intensity (%)", 0, 0, 100),
        F("brickOffset", "Brick Offset (%)", 0, 0, 100),
        F("hueShift", "Hue Shift By Intensity (deg)", 0, -1440, 1440), F("hueSpeed", "Hue Cycle Speed (deg/s)", 0, -1440, 1440),
        F("gap", "Gap (px)", 0, 0, 100), F("cornerRadius", "Corner Roundness (%)", 0, 0, 100),
        B("gapFill", "Fill Gaps With Colour"), C("gapColor", "Gap Colour", "#000000"),
        B("showBlocks", "Show Block Map"),
        F("mixAmount", "Mix (%)", 100, 0, 100),
    ]
    presets = [
        {"name": "Adaptive Mosaic", "set": {}},
        {"name": "Bright Detail", "set": {"invertIntensity": True}},
        {"name": "Stepped Blocks", "set": {"curveType": 4, "curveSteps": 4, "maxBlock": 160}},
        {"name": "Displaced Tiles", "set": {"fillMode": 1, "displacement": 160, "minBlock": 16}},
        {"name": "Zoomed Cells", "set": {"fillMode": 1, "zoom": 300, "zoomByIntensity": 100, "minBlock": 24, "maxBlock": 192}},
        {"name": "Mirror Kaleido", "set": {"fillMode": 2, "minBlock": 32, "maxBlock": 256}},
        {"name": "Psychedelic", "set": {"fillMode": 1, "curveType": 5, "curveFrequency": 3, "hueShift": 540, "hueSpeed": 90, "displacement": 80}},
        {"name": "Wave Blocks", "set": {"curveType": 6, "curveFrequency": 2, "evolutionSpeed": 25}},
        {"name": "Rounded Tiles", "set": {"gap": 4, "cornerRadius": 60, "gapFill": True, "minBlock": 12}},
        {"name": "Brick Mosaic", "set": {"brickOffset": 50, "curveType": 1}},
        {"name": "Fine To Coarse", "set": {"curveType": 2, "curvePower": 6, "minBlock": 4, "maxBlock": 256}},
        {"name": "Block Map View", "set": {"showBlocks": True}},
    ]
    return fx("pixelocybe", "Pixelocybe", "Pixelocybe", "Stylize",
              "Mosaic and displacement hybrid: luminance (of the layer or a second layer) mapped through a curve sets"
              " the block size, refined like a quadtree from the largest block; blocks are filled with their mean"
              " colour, a displaced and zoomed piece of the image or mirrored tiles, with evolution, brick offset,"
              " psychedelic hue rotation, gaps and rounded corners.",
              params, g.passes, presets=presets)


EFFECTS = [block_swap(), pixelocybe()]
