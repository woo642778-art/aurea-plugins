"""ElementSupply Co (Cinema Spice) counterparts: Glitchify and Polytrace, written independently.

Glitchify   a full digital glitch / degeneration stack driven by one master amount, a speed and an oscillation
            (how often glitch bursts fire): transform jumps, block shift with per-block channel offsets, line tears,
            RGB split, channel scale, pixel sort (threshold intervals, own approximation of a stable sort by
            interval min/max), tracking waves, data blocks, bit crush, channel swap, invert flashes, scan lines and
            noise. Setting the speeds to 0 freezes a glitch state.
Polytrace   algorithmic low-poly triangulation: a jittered vertex lattice (noise driven drift) split into
            triangles with a Delaunay-like shortest diagonal, adaptive subdivision where the image has detail,
            up to 8 custom points that pull the nearest vertex, average / centroid / vertex gradient / solid fills,
            facet shading, wireframe and vertex dots.
"""
from lib import F, A, PT, C, B, E, I, LI, vis, visall
from px_common import G, PX, fx, dir_gauss

# ----------------------------------------------------------------------------------------------- Glitchify
GL_COMMON = r"""
float gf_h(float q_a, float q_b) { return q_hash1(vec3(q_a, q_b, seed + 3.17)); }
// burst gate: 1 while a glitch burst is firing. Oscillation = fraction of time slots that fire.
float gf_slot() { return floor(aurea.time.x * max(speed, 0.0) + timeOffset * speed); }
float gf_gate(float q_ch) {
    if (alwaysOn > 0.5) return 1.0;
    float q_s = gf_slot();
    return step(1.0 - oscillation * 0.01, gf_h(q_s, 11.0 + q_ch));
}
float gf_amt() { return glitchAmount * 0.01; }
vec2 gf_luma_band() { return vec2(sortLow, sortHigh) * 0.01; }
"""


def glitchify():
    g = G()
    # pass 1: pixel sort (threshold intervals along a direction)
    g.add(PX + GL_COMMON + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_c = texture(aurea_source, uv);
    if (sortAmount <= 0.0 || gf_amt() <= 0.0) return q_c;
    vec2 q_p = px_px(uv);
    float q_k = px_k();
    vec2 q_d = px_rot(vec2(1.0, 0.0), sortAngle);
    vec2 q_band = gf_luma_band();
    float q_l0 = px_l(px_tosrgb(aurea_unpremultiply(q_c).rgb));
    bool q_in = q_l0 >= q_band.x && q_l0 <= q_band.y;
    if (invertMask > 0.5) q_in = !q_in;
    if (!q_in) return q_c;
    float q_max = max(sortLength * q_k * gf_amt(), 2.0);
    // rows are cut into runs of jittered length with a per-row offset, so neighbouring rows end at
    // different places: this is what gives sorted footage its streaky, uneven edges
    vec2 q_n = vec2(-q_d.y, q_d.x);
    float q_s0 = dot(q_p, q_d), q_row = floor(dot(q_p, q_n));
    float q_L = q_max * mix(0.35, 1.0, gf_h(q_row, 41.0));
    float q_off = gf_h(q_row, 42.0) * q_L;
    float q_c0 = floor((q_s0 + q_off) / q_L) * q_L - q_off;
    float q_ra = q_s0 - q_c0, q_rb = q_c0 + q_L - q_s0;
    float q_st = q_L / 64.0;
    // walk back and forward to the interval ends, tracking brightest and darkest colours
    float q_a = 0.0, q_b = 0.0;
    vec4 q_hi = q_c, q_lo = q_c; float q_lh = q_l0, q_ll = q_l0;
    for (int q_i = 1; q_i <= 64; ++q_i) {
        vec4 q_s = texture(aurea_source, px_uv(q_p - q_d * q_st * float(q_i)));
        float q_l = px_l(px_tosrgb(aurea_unpremultiply(q_s).rgb));
        bool q_ok = q_l >= q_band.x && q_l <= q_band.y; if (invertMask > 0.5) q_ok = !q_ok;
        if (!q_ok || q_s.a < 0.01 || q_st * float(q_i) > q_ra) break;
        q_a = q_st * float(q_i);
        if (q_l > q_lh) { q_lh = q_l; q_hi = q_s; } if (q_l < q_ll) { q_ll = q_l; q_lo = q_s; }
    }
    for (int q_i = 1; q_i <= 64; ++q_i) {
        vec4 q_s = texture(aurea_source, px_uv(q_p + q_d * q_st * float(q_i)));
        float q_l = px_l(px_tosrgb(aurea_unpremultiply(q_s).rgb));
        bool q_ok = q_l >= q_band.x && q_l <= q_band.y; if (invertMask > 0.5) q_ok = !q_ok;
        if (!q_ok || q_s.a < 0.01 || q_st * float(q_i) > q_rb) break;
        q_b = q_st * float(q_i);
        if (q_l > q_lh) { q_lh = q_l; q_hi = q_s; } if (q_l < q_ll) { q_ll = q_l; q_lo = q_s; }
    }
    float q_len = q_a + q_b;
    if (q_len < 1.0) return q_c;
    float q_t = q_a / q_len;
    if (sortOrder > 0.5) q_t = 1.0 - q_t;
    // the sorted run: a ramp from the darkest to the brightest colour of the interval
    vec4 q_srt = mix(q_lo, q_hi, smoothstep(0.0, 1.0, q_t));
    float q_on = sortAmount * 0.01 * mix(1.0, gf_gate(5.0), sortOnBursts);
    return mix(q_c, q_srt, q_on);
}""", "gfs", 1.0)
    g.final(PX + GL_COMMON + r"""
vec4 gf_tex(vec2 q_p) {           // layer px -> colour from the sorted image, with edge handling
    vec2 q_L = aurea.layer.xy;
    int q_e = int(edges + 0.5);
    if (q_e == 1) q_p = clamp(q_p, vec2(0.5), q_L - 0.5);
    else if (q_e == 2) q_p = mod(q_p, q_L);
    return texture(gfs, px_uv(q_p));
}
vec4 aurea_main(vec2 uv) {
    vec2 q_p = px_px(uv);
    vec2 q_L = aurea.layer.xy;
    float q_k = px_k();
    float q_A = gf_amt();
    float q_slot = gf_slot();
    float q_gate = gf_gate(0.0);
    float q_tf = floor(aurea.time.x * max(blockSpeed, 0.0) + timeOffset * blockSpeed);   // block re-randomise rate
    vec2 q_q = q_p;
    // 1. transform glitch: whole-frame position / scale jumps during bursts
    if (transformAmount > 0.0) {
        float q_tg = gf_gate(1.0) * q_A * transformAmount * 0.01;
        vec2 q_j = (vec2(gf_h(q_slot, 1.0), gf_h(q_slot, 2.0)) - 0.5) * vec2(transformX, transformY) * q_k;
        float q_sc = 1.0 + (gf_h(q_slot, 3.0) - 0.5) * transformScale * 0.02;
        q_q = (q_q - q_L * 0.5 - q_j * q_tg) / mix(1.0, q_sc, q_tg) + q_L * 0.5;
    }
    // 2. tracking waves: rolling horizontal wobble bands
    if (waveAmount > 0.0) {
        float q_y = q_q.y / q_L.y;
        float q_band = smoothstep(0.0, 0.08, sin((q_y - aurea.time.x * waveSpeed * 0.1) * 6.2831853 * waveBands) - 0.7);
        q_q.x += sin(q_q.y * 0.08 / q_k + aurea.time.x * 30.0) * waveAmount * q_k * q_band * q_A * mix(1.0, q_gate, wavesOnBursts);
    }
    // 3. line tears (thin horizontal slices shifted)
    if (tearAmount > 0.0) {
        float q_rows = max(tearRows, 1.0);
        float q_r = floor(q_q.y / q_L.y * q_rows);
        float q_h = gf_h(q_r, q_tf + 40.0);
        float q_on = step(1.0 - tearDensity * 0.01, q_h) * gf_gate(2.0);
        q_q.x += (gf_h(q_r, q_tf + 41.0) - 0.5) * 2.0 * tearAmount * q_k * q_on * q_A;
    }
    // 4. block shift: random rectangles displaced, each with its own channel offset
    vec2 q_boff = vec2(0.0); float q_inblock = 0.0; vec2 q_bid = vec2(0.0);
    if (blockAmount > 0.0) {
        for (int q_l = 0; q_l < 3; ++q_l) {
            float q_fl = float(q_l);
            vec2 q_bs = vec2(blockWidth, blockHeight) * q_k * (1.0 + q_fl * 0.9) * (0.6 + gf_h(q_fl, q_tf + 7.0));
            vec2 q_cell = floor((q_q + vec2(gf_h(q_fl, q_tf), gf_h(q_fl, q_tf + 1.0)) * q_bs) / q_bs);
            float q_h = gf_h(q_cell.x + q_cell.y * 131.0 + q_fl * 977.0, q_tf + 20.0);
            if (q_h > 1.0 - blockDensity * 0.01 * (1.0 - q_fl * 0.25)) {
                vec2 q_o = (vec2(gf_h(q_h * 37.0, q_tf), gf_h(q_h * 53.0, q_tf)) - 0.5) * 2.0;
                q_boff = vec2(q_o.x * blockShiftX, q_o.y * blockShiftY) * q_k;
                q_inblock = 1.0; q_bid = q_cell + q_fl * 1000.0;
            }
        }
        q_inblock *= gf_gate(3.0) * step(0.001, q_A);
        q_q += q_boff * q_inblock * q_A * blockAmount * 0.01;
    }
    // 5. RGB split + channel scale (+ random jitter, extra inside blocks)
    vec2 q_dir = px_rot(vec2(1.0, 0.0), rgbAngle);
    float q_jit = (gf_h(q_slot, 9.0) - 0.5) * 2.0 * rgbJitter * 0.01;
    float q_sp = rgbSplit * q_k * q_A * (1.0 + q_jit) * mix(1.0, q_gate, rgbOnBursts) + q_inblock * blockRgb * q_k * q_A;
    vec2 q_c = q_L * 0.5;
    float q_cs = channelScale * 0.01 * q_A * mix(1.0, q_gate, rgbOnBursts);
    vec2 q_pr = (q_q - q_c) * (1.0 - q_cs) + q_c + q_dir * q_sp;
    vec2 q_pb = (q_q - q_c) * (1.0 + q_cs) + q_c - q_dir * q_sp;
    vec4 q_g = gf_tex(q_q);
    vec4 q_r = gf_tex(q_pr), q_b = gf_tex(q_pb);
    vec4 q_o = vec4(q_r.r, q_g.g, q_b.b, max(q_g.a, max(q_r.a, q_b.a) * rgbAlpha));
    // 6. per-block colour corruption: channel swap, invert, posterize, data colour
    if (q_inblock > 0.0) {
        float q_h = gf_h(q_bid.x + q_bid.y * 17.0, q_tf + 60.0);
        if (q_h < swapChance * 0.01) q_o.rgb = q_o.gbr;
        else if (q_h < (swapChance + invertChance) * 0.01) q_o.rgb = q_o.a - q_o.rgb;
        if (dataBlocks > 0.0 && gf_h(q_bid.x * 3.0 + q_bid.y, q_tf + 61.0) < dataBlocks * 0.01) {
            vec3 q_dc = px_hue(gf_h(q_bid.y, q_tf + 62.0)) * (0.3 + 0.7 * gf_h(q_bid.x, q_tf + 63.0));
            vec2 q_px = floor(q_p / (4.0 * q_k));
            q_dc *= step(0.5, q_hash1(vec3(q_px, q_tf)));
            q_o.rgb = mix(q_o.rgb, q_dc * q_o.a, 0.85);
        }
    }
    // 7. bit crush / posterize during bursts
    if (bitCrush > 0.0) {
        float q_lv = mix(256.0, 3.0, bitCrush * 0.01 * q_A * mix(1.0, q_gate, crushOnBursts));
        vec3 q_u = px_tosrgb(q_o.rgb / max(q_o.a, 1e-4));
        q_u = floor(q_u * q_lv + 0.5) / q_lv;
        q_o.rgb = px_tolin(q_u) * q_o.a;
    }
    // 8. invert flash (whole frame) and opacity flicker
    if (invertFlash > 0.0 && gf_gate(4.0) > 0.5 && gf_h(q_slot, 70.0) < invertFlash * 0.01 * q_A) q_o.rgb = q_o.a - q_o.rgb;
    if (flicker > 0.0) q_o *= 1.0 - flicker * 0.01 * q_A * gf_gate(6.0) * gf_h(floor(aurea.time.x * 30.0), 80.0);
    // 9. scan lines, interlace and digital noise
    if (scanlines > 0.0) {
        float q_s = 0.5 + 0.5 * cos(q_p.y / max(scanSize * q_k, 1.0) * 3.14159265);
        q_o.rgb *= 1.0 - scanlines * 0.01 * q_A * (1.0 - q_s);
    }
    if (noiseAmount > 0.0) {
        float q_n = q_hash1(vec3(floor(q_p / max(noiseSize * q_k, 1.0)), floor(aurea.time.x * 60.0) + seed));
        q_o.rgb += (q_n - 0.5) * noiseAmount * 0.01 * q_A * q_o.a * 0.6;
    }
    q_o.rgb = max(q_o.rgb, 0.0);
    vec4 q_src = texture(aurea_source, uv);
    if (showGate > 0.5) return vec4(vec3(q_gate), 1.0);
    return mix(q_src, q_o, mixAmount * 0.01);
}""", ["gfs"])
    p = [F("glitchAmount", "Glitchify Amount (%)", 60, 0, 200),
         F("speed", "Speed (glitches / s)", 8, 0, 60), F("oscillation", "Oscillation (% of time glitching)", 45, 0, 100),
         B("alwaysOn", "Always Glitching", False), F("timeOffset", "Time Offset (s)", 0, -1000, 1000),
         F("blockSpeed", "Block Refresh Rate", 12, 0, 60), I("seed", "Random Seed", 0, 0, 100000),
         # transform
         F("transformAmount", "Transform Glitch (%)", 30, 0, 200), F("transformX", "Transform Jump X (px)", 60, 0, 2000),
         F("transformY", "Transform Jump Y (px)", 20, 0, 2000), F("transformScale", "Transform Scale Jump (%)", 3, 0, 100),
         # blocks
         F("blockAmount", "Block Shift (%)", 100, 0, 200), F("blockDensity", "Block Density (%)", 18, 0, 100),
         F("blockWidth", "Block Width (px)", 180, 2, 4000), F("blockHeight", "Block Height (px)", 40, 2, 4000),
         F("blockShiftX", "Block Shift X (px)", 120, 0, 4000), F("blockShiftY", "Block Shift Y (px)", 8, 0, 4000),
         F("blockRgb", "Block RGB Split (px)", 14, 0, 400),
         F("swapChance", "Channel Swap Blocks (%)", 15, 0, 100), F("invertChance", "Invert Blocks (%)", 8, 0, 100),
         F("dataBlocks", "Data Blocks (%)", 10, 0, 100),
         # tears
         F("tearAmount", "Line Tears (px)", 40, 0, 2000), F("tearRows", "Tear Rows", 120, 1, 2000),
         F("tearDensity", "Tear Density (%)", 10, 0, 100),
         # RGB
         F("rgbSplit", "RGB Split (px)", 8, 0, 400), A("rgbAngle", "RGB Split Angle", 0),
         F("rgbJitter", "RGB Jitter (%)", 60, 0, 200), F("channelScale", "Channel Scale (%)", 1.5, -20, 20),
         F("rgbOnBursts", "RGB Only On Bursts (0-1)", 0.5, 0, 1), F("rgbAlpha", "RGB Fringe Alpha (0-1)", 1, 0, 1),
         # pixel sort
         F("sortAmount", "Pixel Sort (%)", 0, 0, 100), A("sortAngle", "Sort Direction", 90),
         F("sortLength", "Sort Length (px)", 300, 2, 4000), F("sortLow", "Sort Threshold Low (%)", 25, 0, 100),
         F("sortHigh", "Sort Threshold High (%)", 100, 0, 100), B("sortOrder", "Reverse Sort", False),
         B("invertMask", "Invert Sort Mask", False), F("sortOnBursts", "Sort Only On Bursts (0-1)", 0, 0, 1),
         # waves
         F("waveAmount", "Tracking Waves (px)", 0, 0, 400), F("waveBands", "Wave Bands", 3, 0.2, 40),
         F("waveSpeed", "Wave Roll Speed", 2, -100, 100), F("wavesOnBursts", "Waves Only On Bursts (0-1)", 0, 0, 1),
         # colour
         F("bitCrush", "Bit Crush (%)", 20, 0, 100), F("crushOnBursts", "Crush Only On Bursts (0-1)", 1, 0, 1),
         F("invertFlash", "Invert Flashes (%)", 10, 0, 100), F("flicker", "Opacity Flicker (%)", 0, 0, 100),
         F("scanlines", "Scan Lines (%)", 15, 0, 100), F("scanSize", "Scan Line Size (px)", 2, 0.5, 40),
         F("noiseAmount", "Digital Noise (%)", 10, 0, 200), F("noiseSize", "Noise Size (px)", 1, 0.5, 40),
         E("edges", "Edges", ["Transparent", "Extend", "Wrap"], 2),
         F("mixAmount", "Mix (%)", 100, 0, 100), B("showGate", "Show Burst Timing", False)]
    pr = [{"name": "Default Glitch", "set": {}},
          {"name": "Subtle Digital", "set": {"glitchAmount": 25, "oscillation": 20, "transformAmount": 0, "dataBlocks": 0}},
          {"name": "Heavy Corruption", "set": {"glitchAmount": 140, "oscillation": 80, "blockDensity": 40,
                                               "dataBlocks": 35, "bitCrush": 60}},
          {"name": "RGB Jitter Only", "set": {"blockAmount": 0, "tearAmount": 0, "transformAmount": 0, "rgbSplit": 20,
                                              "rgbOnBursts": 0, "bitCrush": 0, "invertFlash": 0, "scanlines": 0}},
          {"name": "Block Shift", "set": {"blockDensity": 35, "rgbSplit": 0, "transformAmount": 0, "scanlines": 0}},
          {"name": "Pixel Sort Streaks", "set": {"sortAmount": 100, "blockAmount": 30, "sortLength": 600}},
          {"name": "Horizontal Sort Melt", "set": {"sortAmount": 100, "sortAngle": 0, "sortLow": 30,
                                                   "sortLength": 900, "blockAmount": 0, "tearAmount": 0,
                                                   "rgbAmount": 0}},
          {"name": "Tracking Error", "set": {"waveAmount": 30, "tearAmount": 120, "tearDensity": 25, "blockAmount": 20}},
          {"name": "Transition Burst", "set": {"alwaysOn": True, "glitchAmount": 120, "speed": 20}},
          {"name": "Frozen State", "set": {"speed": 0, "blockSpeed": 0, "alwaysOn": True}},
          {"name": "Broken Signal", "set": {"flicker": 40, "noiseAmount": 60, "scanlines": 50, "invertFlash": 25}},
          {"name": "Data Transfer", "set": {"dataBlocks": 70, "blockDensity": 30, "blockHeight": 12, "blockWidth": 400}}]
    return fx("esc-glitchify", "Glitchify", "Glitchify", "Stylize",
              "Full digital glitch and degeneration: one master Glitchify Amount, speed and oscillation drive bursts"
              " of transform jumps, block shift (three block scales with per-block RGB split, channel swap, invert and"
              " data colour), line tears, RGB split with jitter and channel scale, threshold pixel sort, tracking"
              " waves, bit crush, invert flashes, opacity flicker, scan lines and digital noise. Speed 0 freezes the"
              " current glitch.", p, g.passes, presets=pr, margin=80)


# ----------------------------------------------------------------------------------------------- Polytrace
PT_COMMON = r"""
float pt_cell() { return max(cellSize, 2.0) * px_k(); }
// lattice vertex (i, j) in layer px: jitter + animated noise drift, custom points snap the nearest vertex
vec2 pt_vert(vec2 q_ij) {
    float q_c = pt_cell();
    vec2 q_v = q_ij * q_c;
    vec3 q_h = q_hash3(vec3(q_ij, seed + 5.0));
    q_v += (q_h.xy - 0.5) * 2.0 * q_c * 0.42 * randomness * 0.01;
    if (drift > 0.0) {
        float q_t = aurea.time.x * driftSpeed * 0.1 + evolution / 6.2831853;
        q_v += vec2(q_noise(vec3(q_ij * 0.37, q_t)), q_noise(vec3(q_ij * 0.37 + 19.0, q_t))) * q_c * 0.4 * drift * 0.01;
    }
    int q_n = int(customCount + 0.5);
    for (int q_i = 0; q_i < 8; ++q_i) {
        if (q_i >= q_n) break;
        vec2 q_pp = px_pt(q_i == 0 ? cp1 : q_i == 1 ? cp2 : q_i == 2 ? cp3 : q_i == 3 ? cp4 : q_i == 4 ? cp5 : q_i == 5 ? cp6 : q_i == 6 ? cp7 : cp8);
        if (all(equal(floor(q_pp / q_c + 0.5), q_ij))) q_v = q_pp;
    }
    return q_v;
}
float pt_cross(vec2 q_a, vec2 q_b) { return q_a.x * q_b.y - q_a.y * q_b.x; }
bool pt_in(vec2 q_p, vec2 q_a, vec2 q_b, vec2 q_c, out vec3 q_w) {
    float q_d = pt_cross(q_b - q_a, q_c - q_a);
    if (abs(q_d) < 1e-6) return false;
    float q_u = pt_cross(q_b - q_p, q_c - q_p) / q_d, q_v = pt_cross(q_c - q_p, q_a - q_p) / q_d;
    q_w = vec3(q_u, q_v, 1.0 - q_u - q_v);
    return min(q_w.x, min(q_w.y, q_w.z)) >= -1e-4;
}
// split a quad (a b / d c) along its shorter diagonal (Delaunay-like) or by the chosen rule
bool pt_quad(vec2 q_p, vec2 q_a, vec2 q_b, vec2 q_c, vec2 q_d, float q_r, out vec2 q_t0, out vec2 q_t1, out vec2 q_t2, out vec3 q_w) {
    int q_m = int(diagonal + 0.5);
    bool q_ac = q_m == 0 ? (distance(q_a, q_c) < distance(q_b, q_d)) : (q_m == 1 ? true : q_r > 0.5);
    if (q_ac) {
        if (pt_in(q_p, q_a, q_b, q_c, q_w)) { q_t0 = q_a; q_t1 = q_b; q_t2 = q_c; return true; }
        if (pt_in(q_p, q_a, q_c, q_d, q_w)) { q_t0 = q_a; q_t1 = q_c; q_t2 = q_d; return true; }
    } else {
        if (pt_in(q_p, q_a, q_b, q_d, q_w)) { q_t0 = q_a; q_t1 = q_b; q_t2 = q_d; return true; }
        if (pt_in(q_p, q_b, q_c, q_d, q_w)) { q_t0 = q_b; q_t1 = q_c; q_t2 = q_d; return true; }
    }
    return false;
}
"""


def polytrace():
    g = G()
    bl = dir_gauss(g, "ptb", "aurea_source", "cellSize * px_k() * 0.22 * colorSoft * 0.01",
                   "vec2(1.0, 0.0)", "vec2(0.0, 1.0)", 0.5, prelude=PX)
    g.final(PX + PT_COMMON + r"""
vec4 pt_col(vec2 q_p) { return q_up(ptbb, px_uv(q_p)); }
float pt_detail(vec2 q_a, vec2 q_c) {          // local contrast over a quad
    vec2 q_m = (q_a + q_c) * 0.5, q_h = (q_c - q_a) * 0.35;
    vec3 q_s0 = texture(aurea_source, px_uv(q_m)).rgb;
    float q_l0 = px_l(q_s0), q_v = 0.0;
    for (int q_i = 0; q_i < 4; ++q_i) {
        vec2 q_o = vec2(q_i < 2 ? -1.0 : 1.0, (q_i == 0 || q_i == 2) ? -1.0 : 1.0) * q_h;
        float q_l = px_l(texture(aurea_source, px_uv(q_m + q_o)).rgb);
        q_v += abs(q_l - q_l0);
    }
    return q_v * 0.25;
}
vec4 aurea_main(vec2 uv) {
    vec2 q_p = px_px(uv);
    float q_c = pt_cell();
    vec2 q_ij = floor(q_p / q_c);
    vec2 q_t0 = vec2(0.0), q_t1 = vec2(0.0), q_t2 = vec2(0.0); vec3 q_w = vec3(1.0, 0.0, 0.0);
    bool q_found = false;
    for (int q_y = -1; q_y <= 1 && !q_found; ++q_y) for (int q_x = -1; q_x <= 1 && !q_found; ++q_x) {
        vec2 q_k = q_ij + vec2(float(q_x), float(q_y));
        vec2 q_a = pt_vert(q_k), q_b = pt_vert(q_k + vec2(1.0, 0.0)), q_cc = pt_vert(q_k + vec2(1.0, 1.0)), q_d = pt_vert(q_k + vec2(0.0, 1.0));
        float q_r = q_hash1(vec3(q_k, seed + 9.0));
        // adaptive subdivision: split the quad into four (shared edge midpoints keep it watertight)
        if (adaptive > 0.0 && pt_detail(q_a, q_cc) > (1.0 - adaptive * 0.01) * 0.25) {
            vec2 q_ab = (q_a + q_b) * 0.5, q_bc = (q_b + q_cc) * 0.5, q_cd = (q_cc + q_d) * 0.5, q_da = (q_d + q_a) * 0.5;
            vec2 q_m = (q_a + q_b + q_cc + q_d) * 0.25 + (q_hash3(vec3(q_k, seed + 13.0)).xy - 0.5) * q_c * 0.25 * randomness * 0.01;
            if (pt_quad(q_p, q_a, q_ab, q_m, q_da, q_r, q_t0, q_t1, q_t2, q_w)) q_found = true;
            else if (pt_quad(q_p, q_ab, q_b, q_bc, q_m, fract(q_r * 7.0), q_t0, q_t1, q_t2, q_w)) q_found = true;
            else if (pt_quad(q_p, q_m, q_bc, q_cc, q_cd, fract(q_r * 13.0), q_t0, q_t1, q_t2, q_w)) q_found = true;
            else if (pt_quad(q_p, q_da, q_m, q_cd, q_d, fract(q_r * 19.0), q_t0, q_t1, q_t2, q_w)) q_found = true;
        } else if (pt_quad(q_p, q_a, q_b, q_cc, q_d, q_r, q_t0, q_t1, q_t2, q_w)) q_found = true;
    }
    vec4 q_src = texture(aurea_source, uv);
    if (!q_found) return q_src;
    vec2 q_ce = (q_t0 + q_t1 + q_t2) / 3.0;
    // fill colour
    int q_fm = int(fillMode + 0.5);
    vec4 q_f;
    vec4 q_c0 = pt_col(q_t0), q_c1 = pt_col(q_t1), q_c2 = pt_col(q_t2), q_cm = pt_col(q_ce);
    if (q_fm == 0) {                       // average over 7 points inside the triangle
        q_f = q_cm * 0.28 + (pt_col(mix(q_ce, q_t0, 0.6)) + pt_col(mix(q_ce, q_t1, 0.6)) + pt_col(mix(q_ce, q_t2, 0.6))) * 0.16
            + (pt_col((q_t0 + q_t1) * 0.5 * 0.7 + q_ce * 0.3) + pt_col((q_t1 + q_t2) * 0.5 * 0.7 + q_ce * 0.3) + pt_col((q_t2 + q_t0) * 0.5 * 0.7 + q_ce * 0.3)) * 0.08;
    } else if (q_fm == 1) q_f = q_cm;
    else if (q_fm == 2) q_f = q_c0 * q_w.x + q_c1 * q_w.y + q_c2 * q_w.z;
    else if (q_fm == 3) q_f = vec4(fillColor.rgb, 1.0) * max(q_cm.a, 1.0 - respectAlpha);
    else q_f = q_src;
    // colour adjustments
    vec3 q_u = q_f.a > 0.0 ? q_f.rgb / q_f.a : vec3(0.0);
    float q_l = px_l(q_u);
    q_u = max(mix(vec3(q_l), q_u, saturation * 0.01), 0.0);
    q_u = max((q_u - 0.18) * contrast * 0.01 + 0.18, 0.0) * brightness * 0.01;
    // facet shading: a normal from the vertex luminance heights
    if (shading > 0.0) {
        vec3 q_a3 = vec3(q_t0 / q_c, px_l(q_c0.rgb) * relief), q_b3 = vec3(q_t1 / q_c, px_l(q_c1.rgb) * relief), q_c3 = vec3(q_t2 / q_c, px_l(q_c2.rgb) * relief);
        vec3 q_n = normalize(cross(q_b3 - q_a3, q_c3 - q_a3)); if (q_n.z < 0.0) q_n = -q_n;
        vec3 q_L = normalize(vec3(cos(lightAngle), sin(lightAngle), 1.2));
        float q_sh = 0.55 + 0.45 * dot(q_n, q_L) / max(dot(vec3(0.0, 0.0, 1.0), q_L), 1e-3) * 0.9;
        q_u *= mix(1.0, q_sh, shading * 0.01);
        q_u *= mix(1.0, 0.85 + 0.3 * q_hash1(vec3(q_ce, seed)), facetVariation * 0.01);
    }
    float q_al = respectAlpha > 0.5 ? q_f.a : 1.0;
    vec4 q_o = vec4(q_u * q_al, q_al);
    // wireframe and vertex dots
    float q_px = 1.0 / max(aurea.layer.z, 1e-3);
    if (wireOpacity > 0.0) {
        float q_e = 1e9;
        vec2 q_pts[3]; q_pts[0] = q_t0; q_pts[1] = q_t1; q_pts[2] = q_t2;
        for (int q_i = 0; q_i < 3; ++q_i) {
            vec2 q_a = q_pts[q_i], q_b = q_pts[(q_i + 1) % 3];
            vec2 q_ab = q_b - q_a; float q_h = clamp(dot(q_p - q_a, q_ab) / max(dot(q_ab, q_ab), 1e-6), 0.0, 1.0);
            q_e = min(q_e, length(q_p - q_a - q_ab * q_h));
        }
        float q_wd = wireWidth * px_k() * 0.5;
        float q_m = (1.0 - smoothstep(q_wd - q_px, q_wd + q_px, q_e)) * wireOpacity * 0.01;
        vec3 q_wc = wireFromFill > 0.5 ? q_u * 1.6 + 0.05 : wireColor.rgb;
        q_o = mix(q_o, vec4(q_wc, 1.0) * max(q_al, wireOverAlpha), q_m);
    }
    if (dotOpacity > 0.0) {
        float q_dv = min(distance(q_p, q_t0), min(distance(q_p, q_t1), distance(q_p, q_t2)));
        float q_r = dotSize * px_k() * 0.5;
        float q_m = (1.0 - smoothstep(q_r - q_px, q_r + q_px, q_dv)) * dotOpacity * 0.01;
        q_o = mix(q_o, vec4(dotColor.rgb, 1.0), q_m);
    }
    if (blendMode > 0.5) q_o = vec4(q_o.rgb + q_src.rgb * (1.0 - q_o.a), q_o.a + q_src.a * (1.0 - q_o.a));
    return mix(q_src, q_o, mixAmount * 0.01);
}""", [bl])
    p = [F("cellSize", "Polygon Size (px)", 70, 2, 2000), F("randomness", "Randomness (%)", 85, 0, 100),
         F("adaptive", "Detail Subdivision (%)", 55, 0, 100),
         E("diagonal", "Triangulation", ["Shortest Diagonal (Delaunay-like)", "Uniform", "Random"], 0),
         F("drift", "Noise Drift (%)", 0, 0, 100), F("driftSpeed", "Drift Speed", 5, -100, 100),
         A("evolution", "Evolution", 0, -36000, 36000), I("seed", "Random Seed", 0, 0, 100000),
         E("fillMode", "Fill", ["Average Colour", "Centroid Colour", "Vertex Gradient", "Solid Colour", "Original"], 0),
         vis(C("fillColor", "Fill Colour", "#2B2F3A"), "fillMode", 3),
         F("colorSoft", "Colour Smoothing (%)", 100, 0, 400),
         F("saturation", "Saturation (%)", 110, 0, 400), F("contrast", "Contrast (%)", 105, 0, 400),
         F("brightness", "Brightness (%)", 100, 0, 400),
         F("shading", "Facet Shading (%)", 35, 0, 100), F("relief", "Facet Relief", 2.0, 0, 20),
         A("lightAngle", "Light Direction", -135), F("facetVariation", "Facet Variation (%)", 20, 0, 100),
         F("wireOpacity", "Wireframe (%)", 0, 0, 100), F("wireWidth", "Wire Width (px)", 1.5, 0.2, 40),
         C("wireColor", "Wire Colour", "#FFFFFF"), B("wireFromFill", "Wire Uses Fill Colour", False),
         F("wireOverAlpha", "Wire Over Transparent (0-1)", 1, 0, 1),
         F("dotOpacity", "Vertex Dots (%)", 0, 0, 100), F("dotSize", "Dot Size (px)", 5, 0.5, 100),
         C("dotColor", "Dot Colour", "#FFFFFF"),
         B("respectAlpha", "Respect Layer Alpha", True), B("blendMode", "Composite Over Original", False),
         I("customCount", "Custom Points", 0, 0, 8)]
    p += [PT(f"cp{i}", f"Custom Point {i}", (0.15 + 0.1 * (i - 1), 0.3 + 0.05 * (i % 3))) for i in range(1, 9)]
    p += [F("mixAmount", "Mix (%)", 100, 0, 100)]
    pr = [{"name": "Low Poly", "set": {}},
          {"name": "Large Shards", "set": {"cellSize": 180, "adaptive": 30, "shading": 55}},
          {"name": "Fine Mesh", "set": {"cellSize": 28, "adaptive": 70}},
          {"name": "Wireframe Overlay", "set": {"wireOpacity": 80, "fillMode": 4, "dotOpacity": 70}},
          {"name": "Neon Mesh", "set": {"fillMode": 3, "fillColor": "#05060A", "wireOpacity": 100,
                                        "wireColor": "#33E1FF", "dotOpacity": 100, "dotColor": "#FF3DCB"}},
          {"name": "Crystal Facets", "set": {"shading": 90, "relief": 6, "facetVariation": 45, "saturation": 130}},
          {"name": "Smooth Gradient Polys", "set": {"fillMode": 2, "shading": 0}},
          {"name": "Breathing Mesh", "set": {"drift": 70, "driftSpeed": 8}},
          {"name": "Uniform Grid", "set": {"randomness": 20, "diagonal": 1, "adaptive": 0}},
          {"name": "Glowing Edges On Art", "set": {"wireOpacity": 60, "wireFromFill": True, "wireWidth": 2.5}}]
    return fx("esc-polytrace", "Polytrace", "Polytrace", "Stylize",
              "Algorithmic low-poly triangulation: jittered vertex lattice with randomness, noise drift and"
              " evolution, Delaunay-like shortest-diagonal split, detail-adaptive subdivision, up to eight custom"
              " points that pull the nearest vertex, average / centroid / vertex-gradient / solid / original fill,"
              " saturation, contrast and brightness, facet shading with relief and variation, wireframe and vertex"
              " dots, alpha respect and composite over the original.", p, g.passes, presets=pr)


EFFECTS = [glitchify(), polytrace()]
