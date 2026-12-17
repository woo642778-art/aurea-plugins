"""Pixel Sorter Studio Pixel Sorter (3 and 2) counterparts: an exact GPU bucket sort along any direction.

The frame is resampled once onto a scan grid aligned with the sort direction (1:1 for 0 degrees). On every scan row:
  - a pixel is sortable when its threshold key lies inside the threshold band (optionally noise-modulated, masked
    by a layer); a run (interval) starts at every sortable pixel whose left neighbour is not sortable, and at
    chunk breaks (Max Length with per-row jitter), so runs end at different places on neighbouring rows;
  - the sort key (luminance, brightness, hue, saturation, lightness, R, G, B) is put into one of 15 buckets;
  - 4 init passes write one-hot bucket flags (and the run-start flag), 6 radix-4 prefix passes per texture turn
    them into running counts along the row (window 4096 px), so any count inside any run is two texel reads;
  - the final pass finds its run by binary search on the run-start count, counts every bucket in the run, picks
    the bucket that holds its rank (ascending, descending or mirrored) and binary-searches the position of that
    element in the run. The result is a real stable bucket sort: every run becomes a monotonic gradient made of
    its own pixels.
"""
from lib import F, I, A, C, B, E, LI, vis
from px_common import G, PX, fx

NB = 15            # buckets (4 textures x 4 channels, the last channel carries run starts)

KEYS = ["Luminance", "Brightness", "Hue", "Saturation", "Lightness", "Red", "Green", "Blue"]

SCOMMON = PX + r"""
vec2 ps_dir() { vec2 q_d = vec2(cos(sortAngle), sin(sortAngle)); return q_d; }
vec2 ps_nrm() { vec2 q_d = ps_dir(); return vec2(-q_d.y, q_d.x); }
vec2 ps_box() {                     // extent of the layer along / across the scan
    vec2 q_d = abs(ps_dir());
    return vec2(q_d.x * aurea.layer.x + q_d.y * aurea.layer.y, q_d.y * aurea.layer.x + q_d.x * aurea.layer.y);
}
vec2 ps_gridsz() { return floor(1.0 / aurea.resolution.zw + 0.5); }
// scan texel (i, j) -> layer px
vec2 ps_px(vec2 q_ij) {
    vec2 q_sr = ((q_ij + 0.5) / ps_gridsz() - 0.5) * ps_box();
    return aurea.layer.xy * 0.5 + ps_dir() * q_sr.x + ps_nrm() * q_sr.y;
}
// layer px -> scan texel coordinates (continuous)
vec2 ps_ij(vec2 q_p) {
    vec2 q_o = q_p - aurea.layer.xy * 0.5;
    vec2 q_sr = vec2(dot(q_o, ps_dir()), dot(q_o, ps_nrm()));
    return (q_sr / ps_box() + 0.5) * ps_gridsz() - 0.5;
}
bool ps_inside(vec2 q_p) { return q_p.x >= 0.0 && q_p.y >= 0.0 && q_p.x < aurea.layer.x && q_p.y < aurea.layer.y; }
vec4 ps_src(vec2 q_p) { return texture(aurea_source, px_uv(q_p)); }
float ps_key(vec3 q_c, int q_m) {   // q_c display-referred
    float q_mx = max(max(q_c.r, q_c.g), q_c.b), q_mn = min(min(q_c.r, q_c.g), q_c.b);
    if (q_m == 0) return dot(q_c, vec3(0.2126, 0.7152, 0.0722));
    if (q_m == 1) return q_mx;
    if (q_m == 2) {
        float q_d = q_mx - q_mn; if (q_d < 1e-5) return 0.0;
        float q_h = q_mx == q_c.r ? mod((q_c.g - q_c.b) / q_d, 6.0) : q_mx == q_c.g ? (q_c.b - q_c.r) / q_d + 2.0
                  : (q_c.r - q_c.g) / q_d + 4.0;
        return fract(q_h / 6.0 + hueOffset / 6.28318531);
    }
    if (q_m == 3) return q_mx > 0.0 ? (q_mx - q_mn) / q_mx : 0.0;
    if (q_m == 4) return 0.5 * (q_mx + q_mn);
    if (q_m == 5) return q_c.r;
    if (q_m == 6) return q_c.g;
    return q_c.b;
}
float ps_h(float q_a, float q_b) { return q_hash1(vec3(q_a, q_b, seed + 0.71)); }
vec3 ps_disp(vec4 q_c) { return clamp(px_tosrgb(aurea_unpremultiply(q_c).rgb), 0.0, 1.0); }
// is scan texel (i, j) sortable?
bool ps_in(vec2 q_ij) {
    vec2 q_p = ps_px(q_ij);
    if (!ps_inside(q_p)) return false;
    vec4 q_c = ps_src(q_p);
    if (q_c.a < 0.02) return false;
    float q_k = ps_key(ps_disp(q_c), int(thresholdBy + 0.5));
    float q_nz = 0.0;
    if (thresholdNoise > 0.0) {
        vec2 q_np = q_p / max(noiseScale * px_k(), 1.0);
        q_nz = (q_noise(vec3(q_np, noiseEvolution + aurea.time.x * noiseSpeed)) - 0.5) * thresholdNoise * 0.01;
    }
    float q_lo = thresholdLow * 0.01 + q_nz, q_hi = thresholdHigh * 0.01 + q_nz;
    bool q_ok = q_k >= q_lo && q_k <= q_hi;
    if (invertThreshold > 0.5) q_ok = !q_ok;
    if (maskLayer_connected) {
        vec4 q_m = texture(maskLayer, aurea_layer_uv(px_uv(q_p)));
        float q_mv = maskChannel > 0.5 ? dot(q_m.rgb, vec3(0.2126, 0.7152, 0.0722)) : q_m.a;
        bool q_mi = q_mv > 0.5;
        if (invertMask > 0.5) q_mi = !q_mi;
        q_ok = q_ok && q_mi;
    }
    return q_ok;
}
float ps_chunk(vec2 q_ij) {          // chunk index along the row (Max Length with per-row jitter)
    float q_L = max(maxLength * px_k() * ps_gridsz().x / ps_box().x, 2.0);
    float q_row = q_ij.y;
    float q_len = q_L * mix(1.0, ps_h(q_row, 3.0), lengthRandom * 0.01);
    q_len = max(q_len, 2.0);
    float q_off = ps_h(q_row, 4.0) * q_len;
    return floor((q_ij.x + q_off) / q_len);
}
int ps_bucket(vec2 q_ij) {
    vec2 q_p = ps_px(q_ij);
    vec4 q_c = ps_src(q_p);
    float q_k = ps_key(ps_disp(q_c), int(sortBy + 0.5));
    if (sortNoise > 0.0) q_k += (ps_h(q_ij.x + q_ij.y * 4099.0, 9.0) - 0.5) * sortNoise * 0.01;
    return int(clamp(floor(clamp(q_k, 0.0, 0.9999) * float(NB_)), 0.0, float(NB_ - 1)));
}
""".replace("NB_", str(NB))


def init_body(gi):
    lines = []
    for c in range(4):
        b = gi * 4 + c
        if b < NB:
            lines.append(f"    q_o[{c}] = (q_in && q_b == {b}) ? 1.0 : 0.0;")
    if gi == 3:
        lines.append("""    // run start: sortable, and the previous texel is not sortable or lies in another chunk
    bool q_start = q_in && (q_ij.x < 0.5 || !ps_in(q_ij - vec2(1.0, 0.0)) || ps_chunk(q_ij) != ps_chunk(q_ij - vec2(1.0, 0.0)));
    q_o[3] = q_start ? 1.0 : 0.0;""")
    return SCOMMON + """
vec4 aurea_main(vec2 uv) {
    vec2 q_ij = floor(uv * ps_gridsz());
    bool q_in = ps_in(q_ij);
    int q_b = q_in ? ps_bucket(q_ij) : -1;
    vec4 q_o = vec4(0.0);
""" + "\n".join(lines) + """
    return q_o;
}"""


def prefix_body(level, src):
    st = 4 ** level
    return f"""
vec4 aurea_main(vec2 uv) {{
    ivec2 q_sz = textureSize({src}, 0);
    ivec2 q_i = clamp(ivec2(floor(uv * vec2(q_sz))), ivec2(0), q_sz - 1);
    vec4 q_s = texelFetch({src}, q_i, 0);
    for (int q_m = 1; q_m < 4; ++q_m) {{
        int q_x = q_i.x - q_m * {st};
        if (q_x >= 0) q_s += texelFetch({src}, ivec2(q_x, q_i.y), 0);
    }}
    return q_s;
}}"""


def final_body(t, particles):
    return SCOMMON + f"""
vec4 ps_t(int q_g, int q_x, int q_y) {{
    if (q_x < 0) return vec4(0.0);
    ivec2 q_c = ivec2(q_x, q_y);
    if (q_g == 0) return texelFetch({t[0]}, q_c, 0);
    if (q_g == 1) return texelFetch({t[1]}, q_c, 0);
    if (q_g == 2) return texelFetch({t[2]}, q_c, 0);
    return texelFetch({t[3]}, q_c, 0);
}}
float ps_cnt(int q_b, int q_x, int q_y) {{   // running count of bucket q_b (15 = run starts) up to q_x
    vec4 q_v = ps_t(q_b / 4, q_x, q_y);
    int q_c = q_b - (q_b / 4) * 4;
    return floor((q_c == 0 ? q_v.x : q_c == 1 ? q_v.y : q_c == 2 ? q_v.z : q_v.w) + 0.5);
}}
""" + r"""
vec4 ps_sorted(vec2 q_ijf, out float q_inrun, out float q_rel) {
    q_inrun = 0.0; q_rel = 0.0;
    vec2 q_gs = ps_gridsz();
    int q_W = int(q_gs.x);
    ivec2 q_ij = ivec2(clamp(floor(q_ijf + 0.5), vec2(0.0), q_gs - 1.0));
    int q_x = q_ij.x, q_y = q_ij.y;
    if (!ps_in(vec2(q_ij))) return ps_src(ps_px(vec2(q_ij)));
    float q_id = ps_cnt(15, q_x, q_y);
    // run start: lowest index with count >= id
    int q_lo = 0, q_hi = q_x;
    for (int q_k = 0; q_k < 13; ++q_k) { if (q_lo >= q_hi) break; int q_m = (q_lo + q_hi) / 2;
        if (ps_cnt(15, q_m, q_y) >= q_id) q_hi = q_m; else q_lo = q_m + 1; }
    int q_a = q_lo;
    // run end (last index before the next run start)
    q_lo = q_x; q_hi = q_W - 1;
    for (int q_k = 0; q_k < 13; ++q_k) { if (q_lo >= q_hi) break; int q_m = (q_lo + q_hi + 1) / 2;
        if (ps_cnt(15, q_m, q_y) <= q_id) q_lo = q_m; else q_hi = q_m - 1; }
    int q_e = q_lo;
    // bucket counts inside the run
    float q_c[15]; float q_n = 0.0;
    vec4 q_ea = ps_t(0, q_e, q_y) - ps_t(0, q_a - 1, q_y);
    vec4 q_eb = ps_t(1, q_e, q_y) - ps_t(1, q_a - 1, q_y);
    vec4 q_ec = ps_t(2, q_e, q_y) - ps_t(2, q_a - 1, q_y);
    vec4 q_ed = ps_t(3, q_e, q_y) - ps_t(3, q_a - 1, q_y);
    q_c[0] = q_ea.x; q_c[1] = q_ea.y; q_c[2] = q_ea.z; q_c[3] = q_ea.w;
    q_c[4] = q_eb.x; q_c[5] = q_eb.y; q_c[6] = q_eb.z; q_c[7] = q_eb.w;
    q_c[8] = q_ec.x; q_c[9] = q_ec.y; q_c[10] = q_ec.z; q_c[11] = q_ec.w;
    q_c[12] = q_ed.x; q_c[13] = q_ed.y; q_c[14] = q_ed.z;
    for (int q_b = 0; q_b < 15; ++q_b) { q_c[q_b] = floor(q_c[q_b] + 0.5); q_n += q_c[q_b]; }
    float q_k = float(q_x - q_a);
    if (q_n < 1.0 || q_k >= q_n) return ps_src(ps_px(vec2(q_ij)));
    // is this run sorted at all (Sort Amount)
    if (ps_h(float(q_a) + float(q_y) * 7919.0, 31.0) >= sortAmount * 0.01) return ps_src(ps_px(vec2(q_ij)));
    q_inrun = 1.0; q_rel = q_k / max(q_n - 1.0, 1.0);
    int q_mode = int(sortMode + 0.5);
    if (q_mode == 1) return ps_src(ps_px(vec2(float(sortOrder > 0.5 ? q_e : q_a), float(q_y))));   // stretch
    float q_r = q_k;
    if (mirrorSort > 0.5) {                       // ascending then descending: loopable, symmetric streaks
        float q_h = 2.0 * q_k;
        q_r = q_h < q_n ? q_h : 2.0 * (q_n - 1.0 - q_k) + 1.0;
        q_r = clamp(q_r, 0.0, q_n - 1.0);
    }
    if (sortOrder > 0.5) q_r = q_n - 1.0 - q_r;
    // bucket that holds rank q_r
    int q_bk = 14; float q_cum = 0.0;
    for (int q_b = 0; q_b < 15; ++q_b) {
        if (q_r < q_cum + q_c[q_b]) { q_bk = q_b; break; }
        q_cum += q_c[q_b];
    }
    float q_j = q_r - q_cum + 1.0;                // 1-based rank inside the bucket
    float q_base = ps_cnt(q_bk, q_a - 1, q_y);
    q_lo = q_a; q_hi = q_e;
    for (int q_k2 = 0; q_k2 < 13; ++q_k2) { if (q_lo >= q_hi) break; int q_m = (q_lo + q_hi) / 2;
        if (ps_cnt(q_bk, q_m, q_y) - q_base >= q_j) q_hi = q_m; else q_lo = q_m + 1; }
    return ps_src(ps_px(vec2(float(q_lo), float(q_y))));
}
""" + (r"""
vec3 ps_particles(vec2 q_p) {
    if (particles <= 0.0) return vec3(0.0);
    vec3 q_acc = vec3(0.0);
    vec2 q_d = ps_dir(), q_n = ps_nrm();
    vec2 q_o = q_p - aurea.layer.xy * 0.5;
    vec2 q_sr = vec2(dot(q_o, q_d), dot(q_o, q_n));
    float q_cell = max(particleSpacing * px_k(), 2.0);
    for (int q_l = 0; q_l < 3; ++q_l) {
        float q_fl = float(q_l);
        float q_sp = particleSpeed * px_k() * (0.6 + 0.4 * q_fl);
        vec2 q_g = vec2(q_sr.x + aurea.time.x * q_sp * (particleDirection > 0.5 ? -1.0 : 1.0), q_sr.y) / q_cell;
        vec2 q_ci = floor(q_g);
        for (int q_dy = -1; q_dy <= 1; ++q_dy) {
            vec2 q_c = q_ci + vec2(0.0, float(q_dy));
            float q_h1 = ps_h(q_c.x + q_fl * 131.0, q_c.y + 17.0);
            if (q_h1 > particles * 0.01) continue;
            vec2 q_ctr = q_c + vec2(ps_h(q_c.x, q_c.y + 3.0 + q_fl), ps_h(q_c.x + 9.0, q_c.y + q_fl)) ;
            vec2 q_dl = (q_g - q_ctr) * q_cell;
            float q_len = particleLength * px_k() * (0.5 + ps_h(q_c.x, q_c.y + 5.0));
            float q_wd = max(particleSize * px_k(), 0.5);
            float q_along = clamp(q_dl.x / max(q_len, 0.5), 0.0, 1.0);
            float q_dist = length(vec2(q_dl.x - clamp(q_dl.x, 0.0, q_len), q_dl.y));
            float q_v = (1.0 - smoothstep(q_wd * 0.5, q_wd * 0.5 + 1.0, q_dist)) * (1.0 - q_along);
            if (q_v <= 0.0) continue;
            vec2 q_pp = aurea.layer.xy * 0.5 + q_d * ((q_ctr.x * q_cell) - aurea.time.x * q_sp * (particleDirection > 0.5 ? -1.0 : 1.0)) + q_n * (q_ctr.y * q_cell);
            vec4 q_cs = ps_src(clamp(q_pp, vec2(0.0), aurea.layer.xy - 1.0));
            float q_on = ps_in(floor(ps_ij(clamp(q_pp, vec2(0.0), aurea.layer.xy - 1.0)) + 0.5)) ? 1.0 : 0.25;
            q_acc += aurea_unpremultiply(q_cs).rgb * q_v * q_on * particleBrightness * 0.01;
        }
    }
    return q_acc;
}
""" if particles else "") + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_p = px_px(uv);
    float q_inrun, q_rel;
    vec4 q_s = ps_sorted(ps_ij(q_p), q_inrun, q_rel);
    int q_view = int(viewMode + 0.5);
    if (q_view == 1) {                        // show the sortable mask and the runs
        vec2 q_ijm = floor(ps_ij(q_p) + 0.5);
        float q_m = ps_in(q_ijm) ? 1.0 : 0.0;
        vec3 q_rc = mix(vec3(0.15), px_hue(ps_h(ps_chunk(q_ijm), q_ijm.y)) * 0.8 + 0.2, q_m);
        return vec4(q_rc, 1.0);
    }
    vec4 q_out = q_s;
    if (q_src.a > 0.0 && q_inrun > 0.0) q_out.a = max(q_out.a, 0.0);
""" + ("""    q_out.rgb += ps_particles(q_p) * q_out.a;
""" if particles else "") + r"""
    return mix(q_src, q_out, mixAmount * 0.01);
}
"""


def sorter(version):
    g = G()
    texs = []
    for gi in range(4):
        g.add(init_body(gi), f"si{gi}", 1.0)
        src = f"si{gi}"
        for lv in range(6):
            name = f"s{gi}p{lv}"
            g.add(prefix_body(lv, src), name, 1.0, [src])
            src = name
        texs.append(src)
    v3 = version == 3
    g.final(final_body(texs, v3), texs)
    params = [
        E("sortBy", "Sort By", KEYS, 0),
        A("sortAngle", "Direction", 90 if v3 else 0, -360, 360),
        B("sortOrder", "Reverse", False),
        E("sortMode", "Mode", ["Sort", "Stretch"], 0),
        F("sortAmount", "Sort Amount (%)", 100, 0, 100),
        E("thresholdBy", "Threshold By", KEYS, 0),
        F("thresholdLow", "Threshold Low (%)", 25 if v3 else 30, 0, 100),
        F("thresholdHigh", "Threshold High (%)", 100, 0, 100),
        B("invertThreshold", "Invert Threshold", False),
        F("maxLength", "Max Length (px)", 400, 2, 4000),
        F("lengthRandom", "Length Randomness (%)", 50, 0, 100),
        A("hueOffset", "Hue Offset", 0),
        LI("maskLayer", "Constraint Mask Layer"),
        E("maskChannel", "Mask Channel", ["Alpha", "Luminance"], 0),
        B("invertMask", "Invert Mask", False),
        I("seed", "Random Seed", 1, 0, 9999),
        E("viewMode", "View", ["Result", "Sort Mask"], 0),
        F("mixAmount", "Mix (%)", 100, 0, 100),
    ]
    if v3:
        params[10:10] = [
            B("mirrorSort", "Mirror Sorting", False),
            F("thresholdNoise", "Noise Amount (%)", 0, 0, 100),
            F("noiseScale", "Noise Scale (px)", 120, 2, 2000),
            F("noiseSpeed", "Noise Speed", 0, 0, 20),
            F("noiseEvolution", "Noise Evolution", 0, -100, 100),
            F("sortNoise", "Sort Noise (%)", 0, 0, 100),
        ]
        params += [
            F("particles", "Particles (%)", 0, 0, 100),
            F("particleSpacing", "Particle Spacing (px)", 18, 2, 200),
            F("particleLength", "Particle Length (px)", 40, 1, 600),
            F("particleSize", "Particle Size (px)", 2, 0.5, 20),
            F("particleSpeed", "Particle Speed (px/s)", 120, 0, 4000),
            B("particleDirection", "Particles Backwards", False),
            F("particleBrightness", "Particle Brightness (%)", 120, 0, 500),
        ]
    else:
        # Pixel Sorter 2: no noise / mirror / particles; constants keep the shared GLSL valid
        pass
    if v3:
        presets = [
            {"name": "Vertical Drip", "set": {}},
            {"name": "Horizontal Highlights", "set": {"sortAngle": 0, "thresholdLow": 30, "maxLength": 600}},
            {"name": "Shadow Sort", "set": {"thresholdLow": 0, "thresholdHigh": 35, "sortOrder": True}},
            {"name": "Hue Rainbow", "set": {"sortBy": 2, "thresholdLow": 15, "sortAngle": 0, "maxLength": 900}},
            {"name": "Mirror Loop", "set": {"mirrorSort": True, "maxLength": 300, "sortAngle": 0}},
            {"name": "Noisy Edges", "set": {"thresholdNoise": 40, "noiseScale": 80, "noiseSpeed": 2}},
            {"name": "Diagonal Melt", "set": {"sortAngle": 45, "maxLength": 700, "thresholdLow": 30}},
            {"name": "Long Streaks", "set": {"maxLength": 2000, "lengthRandom": 80, "thresholdLow": 40}},
            {"name": "Short Shards", "set": {"maxLength": 60, "lengthRandom": 90, "thresholdLow": 20}},
            {"name": "Pixel Stretch", "set": {"sortMode": 1, "thresholdLow": 45, "maxLength": 500}},
            {"name": "Floating Particles", "set": {"particles": 35, "thresholdLow": 45}},
            {"name": "Partial Sort", "set": {"sortAmount": 45, "maxLength": 300}},
            {"name": "Show Mask", "set": {"viewMode": 1}},
        ]
        name, desc = ("Pixel Sorter 3",
                      "Exact GPU pixel sort along any direction: threshold band on a chosen key (with animated noise"
                      " on the threshold for detail), constraint mask layer, runs cut by Max Length with per-row"
                      " jitter, a real 15-bucket stable sort per run by luminance, brightness, hue, saturation,"
                      " lightness or a channel; ascending, descending or mirrored (loopable), stretch mode, partial"
                      " sort amount, sort noise, floating particles drifting off the sorted streaks, mask view.")
    else:
        presets = [
            {"name": "Classic Sort", "set": {}},
            {"name": "Vertical", "set": {"sortAngle": 90}},
            {"name": "Darks", "set": {"thresholdLow": 0, "thresholdHigh": 40}},
            {"name": "By Hue", "set": {"sortBy": 2, "thresholdLow": 10}},
            {"name": "Stretch", "set": {"sortMode": 1}},
            {"name": "Reverse Long", "set": {"sortOrder": True, "maxLength": 1500}},
        ]
        name, desc = ("Pixel Sorter 2",
                      "The earlier Pixel Sorter control set on the same exact GPU sort engine: direction,"
                      " sort key, threshold band, reverse, stretch mode, max length, constraint mask layer.")
    if not v3:   # controls Pixel Sorter 2 does not have: fixed values for the shared GLSL
        defs = "".join(f"#define {k} {v}\n" for k, v in (("mirrorSort", "0.0"), ("thresholdNoise", "0.0"),
                       ("noiseScale", "100.0"), ("noiseSpeed", "0.0"), ("noiseEvolution", "0.0"), ("sortNoise", "0.0")))
        for ps in g.passes:
            ps["body"] = defs + ps["body"]
    return fx("pixel-sorter-3" if v3 else "pixel-sorter-2", name, name, "Stylize", desc, params, g.passes,
              presets=presets)


EFFECTS = [sorter(3), sorter(2)]
