"""PX shape-following tools (independent counterparts of Plugin Everything AutoFill and DiscoText).

Both are built on a geodesic distance engine: distances measured inside a domain (the layer's shape, or a band around
its outline), so they bend around holes and follow letter strokes instead of cutting across empty space.

Engine.  Each propagation pass marches 16 rays (directions rotated every pass) from every texel; along a ray the cost
         of the straight segment is integrated (the cost per px is 1 / speed, so a speed map makes the front run
         faster in bright areas) and the ray stops when it leaves the domain. The texel keeps the smallest
         "distance at the reached texel + segment cost". Repeating the pass converges to the geodesic distance (a
         ray-based Bellman-Ford). AutoFill runs it coarse-to-fine: 12 passes at 1/8 resolution in an eroded domain
         (never leaks through thin gaps) give a long-range upper bound, 8 passes at 1/4 resolution refine it in the
         full domain. Distances are stored split in two channels (hi * 64 + lo) so they stay exact in half floats.

AutoFill  growth points (up to four, each with a capture radius), optional island jumping (disconnected parts start
         from their point nearest to a growth point, at a distance penalty), fill from the edges inward, a speed map
         layer, Fit timing (the fill always completes at 100 %, using the global min/max distance from a two-pass
         reduction) or constant-speed Distance timing, soft organic front (animated noise), reveal / solid / age
         gradient / distance gradient / per-point colours, trail mode, contour lines that follow the shape (iso lines
         of the geodesic distance, optionally flowing), front glow and ghost original.

DiscoText the outline of the layer (text, logos) becomes a stroke that can be trimmed like a path. A two-pass exact
         separable distance transform gives the signed distance to the outline (stroke width, alignment and anti-
         aliasing at full resolution). In a band around the outline the propagation carries, besides the distance, a
         label (the top-most texel of each closed outline, so every letter contour and every hole is its own path)
         and a side flag (which way from that start point), which unrolls each closed outline into an arc-length
         parameter 0 .. 1. Seven label-filtered jump passes find each loop's length. On top: start / end / offset
         trim, per-path stagger with order modes, butt / square / round caps, dashes, taper, gradient along the path,
         fill reveal, a trailing fade (motion-blur look) and up to three clones with their own transform and delay.

All maths, defaults and presets are written independently.
"""
from lib import F, I, A, PT, C, B, E, LI, vis
from px_common import G, PX, fx

INF = "3.0e4"

# --------------------------------------------------------------------------------------------- AutoFill
AF_COMMON = PX + r"""
const float AF_INF = 1.2e5;
float af_dom(vec2 uv) {                         // domain value 0..1 at render uv
    int q_s = int(domainSource + 0.5);
    vec4 q_c = q_s == 2 && shapeLayer_connected ? texture(shapeLayer, aurea_layer_uv(uv)) : texture(aurea_source, uv);
    float q_v = q_s == 1 ? px_l(aurea_unpremultiply(q_c).rgb) * q_c.a : q_c.a;
    return q_v;
}
float af_cost(vec2 uv) {                        // cost per px = 1 / speed
    if (!speedLayer_connected || speedAmount <= 0.0) return 1.0;
    vec4 q_m = texture(speedLayer, aurea_layer_uv(uv));
    float q_l = px_l(aurea_unpremultiply(q_m).rgb) * q_m.a;
    float q_sp = mix(1.0, 0.08 + 2.4 * q_l, speedAmount * 0.01);
    return 1.0 / max(q_sp, 0.05);
}
vec2 af_pt(int q_k) {
    return px_pt(q_k == 0 ? point1 : (q_k == 1 ? point2 : (q_k == 2 ? point3 : point4)));
}
// state: x, y = distance (hi * 64 + lo); z, w = island re-timing offset (hi * 64 + lo) and growth point:
// w = 1 + lo + 64 * point (w = 0 outside the domain). All parts stay exact in half floats.
const float AF_K = 16.0;   // internal jump slope: island pixels are seeded at AF_K * distance, then re-timed
vec4 af_pack(float q_d, float q_pid, float q_off) {
    float q_hi = floor(q_d / 64.0);
    float q_oh = floor(q_off / 64.0);
    return vec4(q_hi, q_d - q_hi * 64.0, q_oh, 1.0 + (q_off - q_oh * 64.0) + 64.0 * q_pid);
}
float af_d(vec4 q_s) { return q_s.x * 64.0 + q_s.y; }
float af_pid(vec4 q_s) { return floor((q_s.w - 1.0) / 64.0); }
float af_off(vec4 q_s) { return q_s.z * 64.0 + (q_s.w - 1.0) - 64.0 * af_pid(q_s); }
bool af_in(vec4 q_s) { return q_s.w >= 0.5; }
"""


def af_init(block, erode, coarse_in=None):
    """Init pass: domain from a block x block px area (erode = min, else mean), seeds, cost.
    coarse_in: name of the coarse state to merge (fine init)."""
    merge = ""
    if coarse_in:
        merge = f"""
    // merge the coarse (eroded-domain) result: a valid upper bound for the fine domain
    ivec2 q_cc = ivec2(floor(gl_FragCoord.xy * 0.5));
    vec4 q_cs = texelFetch({coarse_in}, clamp(q_cc, ivec2(0), textureSize({coarse_in}, 0) - 1), 0);
    if (af_in(q_cs)) {{
        float q_cd = af_d(q_cs) + 2.0 / aurea.layer.z;
        if (q_cd < q_d) {{ q_d = q_cd; q_pid = af_pid(q_cs); q_off = af_off(q_cs); }}
    }}"""
    red = "q_v = min(q_v, q_a);" if erode else "q_v += q_a;"
    fin = "" if erode else f"q_v /= {float(block * block):.1f};"
    return AF_COMMON + f"""
float af_blockdom(vec2 q_uv) {{
    vec2 q_px = px_px(q_uv);
    float q_tp = 1.0 / aurea.layer.z;
    float q_v = {"1.0" if erode else "0.0"};
    for (int q_j = 0; q_j < {block}; ++q_j) for (int q_i = 0; q_i < {block}; ++q_i) {{
        vec2 q_o = ((vec2(float(q_i), float(q_j)) + 0.5) / {float(block):.1f} - 0.5) * q_tp;
        float q_a = af_dom(px_uv(q_px + q_o));
        {red}
    }}
    {fin}
    return q_v;
}}
vec4 aurea_main(vec2 uv) {{
    vec2 q_tx = aurea.resolution.zw;
    float q_thr = domainThreshold;
    float q_dv = af_blockdom(uv);
    if (q_dv < q_thr) return vec4(0.0, 0.0, 0.0, 0.0);
    vec2 q_p = px_px(uv);
    float q_tp = 1.0 / aurea.layer.z;        // px per texel
    float q_d = AF_INF, q_pid = 0.0, q_off = 0.0;
    int q_sm = int(seedMode + 0.5);
    int q_np = int(pointCount + 0.5);
    if (q_sm != 1) {{
        for (int q_k = 0; q_k < 4; ++q_k) {{
            if (q_k >= q_np) break;
            float q_e = length(q_p - af_pt(q_k));
            if (q_e < pointRadius * px_k() + q_tp && q_e < q_d) {{ q_d = q_e; q_pid = float(q_k); q_off = 0.0; }}
            if (islands > 0.5) {{
                // seeded steeply so the geodesic wins inside each island; the offset re-times the jump to
                // islandPenalty x the straight distance to the island's entry point
                float q_j = q_e * AF_K;
                if (q_j < q_d) {{ q_d = q_j; q_pid = float(q_k); q_off = q_e * (AF_K - min(islandPenalty, AF_K - 1.0)); }}
            }}
        }}
    }}
    if (q_sm >= 1) {{
        bool q_edge = af_blockdom(uv + vec2(q_tx.x, 0.0)) < q_thr || af_blockdom(uv - vec2(q_tx.x, 0.0)) < q_thr
                   || af_blockdom(uv + vec2(0.0, q_tx.y)) < q_thr || af_blockdom(uv - vec2(0.0, q_tx.y)) < q_thr;
        if (q_edge) {{ float q_e0 = {"q_tp * 0.5" if erode else "q_tp * 0.25"}; if (q_e0 < q_d) {{ q_d = q_e0; q_pid = 0.0; q_off = 0.0; }} }}
    }}{merge}
    return af_pack(q_d, q_pid, q_off);
}}"""


def af_prop(prev, k):
    return AF_COMMON + f"""
float af_cst(ivec2 q_t, vec2 q_sz) {{
    if (!speedLayer_connected || speedAmount <= 0.0) return 1.0;
    return texture(afK, (vec2(q_t) + 0.5) / q_sz).r;
}}
vec4 aurea_main(vec2 uv) {{
    ivec2 q_c = ivec2(gl_FragCoord.xy);
    ivec2 q_sz = textureSize({prev}, 0);
    vec2 q_szf = vec2(q_sz);
    vec4 q_me = texelFetch({prev}, q_c, 0);
    if (!af_in(q_me)) return q_me;
    float q_best = af_d(q_me), q_pid = af_pid(q_me), q_off = af_off(q_me);
    float q_cme = af_cst(q_c, q_szf);
    float q_tp = 1.0 / aurea.layer.z;
    float q_rot = fract(float({k}) * 0.618034) * 0.392699;
    const float q_stp = 1.5;
    for (int q_j = 0; q_j < 16; ++q_j) {{
        float q_a = float(q_j) * 0.392699 + q_rot;
        vec2 q_dir = vec2(cos(q_a), sin(q_a));
        float q_acc = 0.0;
        float q_cprev = q_cme;
        for (int q_s = 1; q_s <= 16; ++q_s) {{
            vec2 q_q = vec2(q_c) + 0.5 + q_dir * (float(q_s) * q_stp);
            ivec2 q_qi = ivec2(floor(q_q));
            if (q_qi.x < 0 || q_qi.y < 0 || q_qi.x >= q_sz.x || q_qi.y >= q_sz.y) break;
            vec4 q_st = texelFetch({prev}, q_qi, 0);
            if (!af_in(q_st)) break;
            float q_cs = af_cst(q_qi, q_szf);
            q_acc += q_stp * q_tp * 0.5 * (q_cprev + q_cs);
            q_cprev = q_cs;
            float q_dq = af_d(q_st) + q_acc;
            if (q_dq < q_best) {{ q_best = q_dq; q_pid = af_pid(q_st); q_off = af_off(q_st); }}
        }}
    }}
    return af_pack(q_best, q_pid, q_off);
}}"""


AF_COST = AF_COMMON + r"""
vec4 aurea_main(vec2 uv) { return vec4(af_cost(uv), 0.0, 0.0, 1.0); }
"""


AF_RED1 = AF_COMMON + r"""
// block reduction: texel (i, j) holds min / max of the finite distances of the 8 x 8 block (i*8, j*8) of the state
vec4 aurea_main(vec2 uv) {
    ivec2 q_c = ivec2(gl_FragCoord.xy);
    ivec2 q_sz = textureSize(afF, 0);
    float q_mn = AF_INF, q_mx = 0.0;
    for (int q_j = 0; q_j < 8; ++q_j) for (int q_i = 0; q_i < 8; ++q_i) {
        ivec2 q_q = q_c * 8 + ivec2(q_i, q_j);
        if (q_q.x >= q_sz.x || q_q.y >= q_sz.y) continue;
        vec4 q_s = texelFetch(afF, q_q, 0);
        if (!af_in(q_s)) continue;
        float q_d = af_d(q_s);
        if (q_d >= AF_INF * 0.5) continue;
        q_d -= af_off(q_s);
        q_mn = min(q_mn, q_d); q_mx = max(q_mx, q_d);
    }
    return vec4(floor(q_mn / 64.0), q_mn - floor(q_mn / 64.0) * 64.0, floor(q_mx / 64.0), q_mx - floor(q_mx / 64.0) * 64.0);
}
"""

AF_RED2 = AF_COMMON + r"""
// global reduction: every texel loops over the meaningful block texels of the first reduction
vec4 aurea_main(vec2 uv) {
    ivec2 q_fs = textureSize(afF, 0);
    ivec2 q_n = (q_fs + 7) / 8;
    float q_mn = AF_INF, q_mx = 0.0;
    for (int q_j = 0; q_j < 64; ++q_j) {
        if (q_j >= q_n.y) break;
        for (int q_i = 0; q_i < 128; ++q_i) {
            if (q_i >= q_n.x) break;
            vec4 q_s = texelFetch(afR1, ivec2(q_i, q_j), 0);
            q_mn = min(q_mn, q_s.x * 64.0 + q_s.y); q_mx = max(q_mx, q_s.z * 64.0 + q_s.w);
        }
    }
    return vec4(floor(q_mn / 64.0), q_mn - floor(q_mn / 64.0) * 64.0, floor(q_mx / 64.0), q_mx - floor(q_mx / 64.0) * 64.0);
}
"""

AF_FINAL = AF_COMMON + r"""
float af_dist(vec2 uv, out float q_pid) {   // bilinear over valid texels of the fine state
    vec2 q_ts = vec2(textureSize(afF, 0));
    vec2 q_p = uv * q_ts - 0.5; vec2 q_i = floor(q_p); vec2 q_f = q_p - q_i;
    float q_acc = 0.0, q_w = 0.0; float q_bw = -1.0; q_pid = 0.0;
    for (int q_k = 0; q_k < 4; ++q_k) {
        ivec2 q_o = ivec2(q_k & 1, q_k >> 1);
        ivec2 q_t = clamp(ivec2(q_i) + q_o, ivec2(0), ivec2(q_ts) - 1);
        vec4 q_s = texelFetch(afF, q_t, 0);
        float q_d = af_d(q_s);
        if (!af_in(q_s) || q_d >= AF_INF * 0.5) continue;
        q_d -= af_off(q_s);
        float q_wk = (q_o.x == 1 ? q_f.x : 1.0 - q_f.x) * (q_o.y == 1 ? q_f.y : 1.0 - q_f.y) + 1e-4;
        q_acc += q_d * q_wk; q_w += q_wk;
        if (q_wk > q_bw) { q_bw = q_wk; q_pid = af_pid(q_s); }
    }
    return q_w > 0.0 ? q_acc / q_w : AF_INF;
}
vec3 af_pal(float q_t) {
    q_t = clamp(q_t, 0.0, 1.0);
    return q_t < 0.5 ? mix(colorA.rgb, colorB.rgb, q_t * 2.0) : mix(colorB.rgb, colorC.rgb, q_t * 2.0 - 1.0);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    float q_cov = smoothstep(domainThreshold - 0.25, domainThreshold + 0.25, af_dom(uv));
    if (domainThreshold <= 0.01) q_cov = af_dom(uv) > 0.0 ? 1.0 : 0.0;
    float q_pid;
    float q_d = af_dist(uv, q_pid);
    vec4 q_r = texelFetch(afR2, ivec2(0), 0);
    float q_dmin = q_r.x * 64.0 + q_r.y, q_dmax = q_r.z * 64.0 + q_r.w;
    if (q_dmin >= AF_INF * 0.5) { q_dmin = 0.0; q_dmax = 1.0; }
    float q_rng = max(q_dmax - q_dmin, 1.0);
    vec2 q_p = px_px(uv);
    float q_k = px_k();
    float q_soft = max(edgeSoft * q_k, 0.75);
    float q_n = 0.0;
    if (edgeNoise > 0.0) {
        vec3 q_np = vec3(q_p / max(noiseScale * q_k, 1.0), aurea.time.x * noiseEvolve * 0.5);
        q_n = q_fbm(q_np, 4, 0.5, 2.0) * edgeNoise * q_k;
    }
    float q_rel = q_d - q_dmin;
    if (reverse > 0.5) q_rel = q_rng - q_rel;
    float q_front = timing < 0.5 ? progress * 0.01 * (q_rng + 2.0 * q_soft + abs(edgeNoise) * q_k) - q_soft
                                 : growDist * q_k;
    float q_e = q_front - q_rel + q_n;          // > 0: filled, = age in px
    bool q_reach = q_d < AF_INF * 0.5;
    float q_fill = q_reach ? smoothstep(-q_soft, q_soft, q_e) : 0.0;
    if (trailOn > 0.5) q_fill *= 1.0 - smoothstep(trailLength * q_k - q_soft, trailLength * q_k + q_soft, q_e);
    q_fill *= q_cov;
    // colour of the fill
    int q_fm = int(fillMode + 0.5);
    vec3 q_col; float q_ca = 1.0;
    if (q_fm == 0) { q_col = q_src.a > 0.0 ? q_src.rgb / q_src.a : vec3(0.0); q_ca = q_src.a; }
    else if (q_fm == 1) q_col = colorA.rgb;
    else if (q_fm == 2) q_col = af_pal(q_e / max(ageLength * q_k, 1.0));
    else if (q_fm == 3) q_col = af_pal(q_rel / q_rng);
    else {
        int q_pi = int(q_pid + 0.5);
        q_col = q_pi == 0 ? colorA.rgb : (q_pi == 1 ? colorB.rgb : (q_pi == 2 ? colorC.rgb : colorD.rgb));
    }
    // contour lines following the shape (iso lines of the geodesic distance)
    if (contourOn > 0.5 && q_reach) {
        float q_dd = q_rel + aurea.time.x * contourFlow * q_k;
        float q_sp = max(contourSpacing * q_k, 2.0);
        float q_f = abs(fract(q_dd / q_sp) - 0.5) * q_sp;
        float q_aa = max(fwidth(q_dd) * 0.75, 0.5);
        float q_line = 1.0 - smoothstep(contourWidth * q_k * 0.5 - q_aa, contourWidth * q_k * 0.5 + q_aa, q_f);
        if (contourOnly > 0.5) { q_fill *= q_line; q_col = mix(q_col, contourColor.rgb, contourTint * 0.01); }
        else q_col = mix(q_col, contourColor.rgb, q_line * contourColor.a);
    }
    vec4 q_fillc = vec4(q_col * q_ca, q_ca) * q_fill;
    // front glow
    vec3 q_glow = vec3(0.0);
    if (frontGlow > 0.0 && q_reach) {
        float q_g = exp(-abs(q_e) / max(frontWidth * q_k, 0.5)) * q_cov * step(-q_soft * 2.0, q_e);
        if (trailOn > 0.5) q_g *= q_fill > 0.0 || q_e < 0.0 ? 1.0 : 0.0;
        q_glow = frontColor.rgb * q_g * frontGlow * 0.01;
    }
    vec4 q_ghost = q_src * ghost * 0.01;
    int q_cm = int(composite + 0.5);
    vec4 q_o;
    if (q_cm == 0) q_o = q_fillc + q_ghost * (1.0 - q_fillc.a);                     // fill over ghost original
    else if (q_cm == 1) q_o = q_fillc + q_src * (1.0 - q_fillc.a);                  // fill over full original
    else q_o = q_fillc;                                                             // fill only
    q_o.rgb += q_glow;
    q_o.a = clamp(max(q_o.a, px_l(q_glow)), 0.0, 1.0);
    return q_o;
}
"""


def autofill():
    g = G()
    g.add(AF_COST, "afK", 0.25)
    g.add(af_init(8, True), "afC0", 0.125)
    prev = "afC0"
    for k in range(12):
        name = f"afC{k + 1}"
        g.add(af_prop(prev, k), name, 0.125, [prev, "afK"])
        prev = name
    g.add(af_init(4, False, coarse_in=prev), "afF0", 0.25, [prev])
    prev = "afF0"
    for k in range(8):
        name = "afF" if k == 7 else f"afF{k + 1}"
        g.add(af_prop(prev, k + 5), name, 0.25, [prev, "afK"])
        prev = name
    g.add(AF_RED1, "afR1", 0.125, ["afF"])
    g.add(AF_RED2, "afR2", 0.125, ["afR1", "afF"])
    g.final(AF_FINAL, ["afF", "afR2"])
    params = [
        E("seedMode", "Growth From", ["Growth Points", "Edges (inward)", "Points and Edges"], 0),
        I("pointCount", "Growth Points", 1, 1, 4),
        PT("point1", "Growth Point 1", (0.1, 0.25)),
        PT("point2", "Growth Point 2", (0.5, 0.75)),
        PT("point3", "Growth Point 3", (0.8, 0.3)),
        PT("point4", "Growth Point 4", (0.3, 0.6)),
        F("pointRadius", "Point Capture Radius", 24, 1, 400),
        B("islands", "Fill Disconnected Islands", True),
        F("islandPenalty", "Island Jump Cost", 1.5, 0, 15),
        E("timing", "Timing", ["Fit (Progress %)", "Constant Speed (Distance px)"], 0),
        F("progress", "Progress", 50, 0, 100),
        F("growDist", "Distance", 400, 0, 20000),
        B("reverse", "Reverse", False),
        F("edgeSoft", "Front Softness", 2, 0, 200),
        F("edgeNoise", "Front Noise", 18, 0, 400),
        F("noiseScale", "Noise Scale", 40, 2, 1000),
        F("noiseEvolve", "Noise Evolution", 1, 0, 20),
        LI("speedLayer", "Speed Map Layer"),
        F("speedAmount", "Speed Map Amount", 100, 0, 100),
        E("fillMode", "Fill", ["Reveal Layer", "Solid Color", "Age Gradient", "Distance Gradient",
                               "Color per Growth Point"], 0),
        C("colorA", "Color A", "#FFD24A"),
        C("colorB", "Color B", "#FF4F7A"),
        C("colorC", "Color C", "#4A6BFF"),
        C("colorD", "Color D", "#35E0A0"),
        F("ageLength", "Age Gradient Length", 300, 1, 5000),
        B("trailOn", "Trail Mode", False),
        F("trailLength", "Trail Length", 120, 1, 5000),
        B("contourOn", "Contour Lines", False),
        F("contourSpacing", "Contour Spacing", 14, 2, 400),
        F("contourWidth", "Contour Width", 3, 0.5, 100),
        C("contourColor", "Contour Color", "#FFFFFF"),
        B("contourOnly", "Contour Lines Only", False),
        F("contourTint", "Contour Tint", 0, 0, 100),
        F("contourFlow", "Contour Flow", 0, -400, 400),
        F("frontGlow", "Front Glow", 0, 0, 1000),
        F("frontWidth", "Front Glow Width", 10, 0.5, 500),
        C("frontColor", "Front Glow Color", "#FFF2C2"),
        E("domainSource", "Shape From", ["Layer Alpha", "Layer Luminance", "Shape Layer"], 0),
        LI("shapeLayer", "Shape Layer"),
        F("domainThreshold", "Shape Threshold", 0.5, 0, 1),
        E("composite", "Composite", ["Fill over Ghost", "Fill over Original", "Fill Only"], 0),
        F("ghost", "Ghost Original", 0, 0, 100),
    ]
    gates = {"point2": None, "islandPenalty": ("islands", True), "progress": ("timing", 0),
             "growDist": ("timing", 1), "trailLength": ("trailOn", True), "contourSpacing": ("contourOn", True),
             "contourWidth": ("contourOn", True), "contourColor": ("contourOn", True),
             "contourOnly": ("contourOn", True), "contourTint": ("contourOn", True),
             "contourFlow": ("contourOn", True), "shapeLayer": ("domainSource", 2)}
    params = [vis(q, *gates[q["id"]]) if gates.get(q["id"]) else q for q in params]
    presets = [
        {"name": "Liquid Reveal", "set": {"edgeNoise": 30, "noiseScale": 60, "edgeSoft": 3}},
        {"name": "Ink Spread", "set": {"fillMode": 1, "colorA": "#111111", "edgeNoise": 60, "noiseScale": 25,
                                       "ghost": 15}},
        {"name": "Heat Map Age", "set": {"fillMode": 2, "ageLength": 600, "colorA": "#FFFFFF", "colorB": "#FF8A00",
                                         "colorC": "#6A00FF", "frontGlow": 120}},
        {"name": "Contour Draw", "set": {"seedMode": 1, "contourOn": True, "contourOnly": True, "fillMode": 1,
                                         "colorA": "#FFFFFF", "edgeNoise": 0}},
        {"name": "Edges Inward", "set": {"seedMode": 1, "fillMode": 3, "edgeNoise": 8}},
        {"name": "Four Points", "set": {"pointCount": 4, "fillMode": 4, "edgeNoise": 10}},
        {"name": "Energy Trail", "set": {"trailOn": True, "trailLength": 80, "fillMode": 1, "colorA": "#7FE9FF",
                                         "frontGlow": 300, "frontColor": "#B6F4FF", "ghost": 20}},
    ]
    return fx("autofill", "PX AutoFill", "AutoFill", "Generate",
              "Shape-following fill animation: a geodesic distance engine (ray propagation, coarse-to-fine) grows the"
              " fill inside the layer's shape from up to four growth points or from the edges, jumps to islands,"
              " follows a speed map; Fit or constant-speed timing, organic animated front, reveal / solid / age /"
              " distance / per-point colours, trail mode, shape-following contour lines, front glow.",
              params, g.passes, presets=presets)


# --------------------------------------------------------------------------------------------- DiscoText
DT_COMMON = PX + r"""
const float DT_INF = 3.0e4;
float dt_alpha(vec2 uv) {
    vec4 q_c = textLayer_connected ? texture(textLayer, aurea_layer_uv(uv)) : texture(aurea_source, uv);
    return q_c.a;
}
"""

# exact separable distance transform of the outline (edge texels) at 1/2 resolution, radius 40 texels (80 px)
DT_EDT_H = DT_COMMON + r"""
// for each texel: nearest edge texel along the row (signed offset), and the inside flag
bool dt_in(ivec2 q_q) { return dt_alpha((vec2(q_q) + 0.5) * aurea.resolution.zw) >= 0.5; }
bool dt_edge(ivec2 q_q) {
    bool q_a = dt_in(q_q);
    return q_a != dt_in(q_q + ivec2(1, 0)) || q_a != dt_in(q_q + ivec2(0, 1));
}
vec4 aurea_main(vec2 uv) {
    ivec2 q_c = ivec2(gl_FragCoord.xy);
    float q_best = 1e4;
    for (int q_i = 0; q_i <= 40; ++q_i) {
        if (float(q_i) >= q_best) break;
        if (dt_edge(q_c + ivec2(q_i, 0))) q_best = min(q_best, float(q_i) + 0.5);
        if (dt_edge(q_c - ivec2(q_i + 1, 0))) q_best = min(q_best, float(q_i) + 0.5);
    }
    return vec4(q_best, dt_in(q_c) ? 1.0 : 0.0, 0.0, 0.0);
}
"""

DT_EDT_V = DT_COMMON + r"""
vec4 aurea_main(vec2 uv) {
    ivec2 q_c = ivec2(gl_FragCoord.xy);
    ivec2 q_sz = textureSize(dtH, 0);
    vec4 q_me = texelFetch(dtH, q_c, 0);
    float q_best = q_me.x * q_me.x;
    for (int q_j = 1; q_j <= 40; ++q_j) {
        float q_dy = float(q_j) - 0.5;
        if (q_dy * q_dy >= q_best) break;
        ivec2 q_a = q_c + ivec2(0, q_j), q_b = q_c - ivec2(0, q_j);
        if (q_a.y < q_sz.y) { float q_g = texelFetch(dtH, q_a, 0).x; q_best = min(q_best, q_dy * q_dy + q_g * q_g); }
        if (q_b.y >= 0) { float q_g = texelFetch(dtH, q_b, 0).x; q_best = min(q_best, q_dy * q_dy + q_g * q_g); }
    }
    float q_d = sqrt(q_best) / aurea.layer.z;        // layer px
    return vec4(q_me.y > 0.5 ? -q_d : q_d, q_me.y, 0.0, 0.0);
}
"""

DT_SD = r"""
float dt_sd(vec2 uv) {          // signed distance to the outline in layer px (negative inside), alpha-refined
    float q_d = texture(dtV, uv).x;
    float q_a = dt_alpha(uv);
    // near the edge the anti-aliased alpha places the outline with sub-pixel accuracy
    float q_e = (0.5 - q_a) * 1.0;
    return mix(q_e, q_d, smoothstep(1.0, 2.5, abs(q_d)));
}
"""


def dt_state_init():
    return DT_COMMON + DT_SD + r"""
// thin ring along the outline at this pass's resolution: geodesics inside it follow the outline, never cut across
vec4 aurea_main(vec2 uv) {
    float q_sd = dt_sd(uv) * aurea.layer.z;          // texels of this pass
    if (abs(q_sd) > 1.3) return vec4(-1.0, -1.0, 0.0, 0.0);
    vec2 q_c = floor(gl_FragCoord.xy);
    return vec4(q_c, 1.0, 0.0);     // own label (seed = itself), side + with distance 0, loop length 0
}
"""


DT_STATE = r"""
// state: xy = label (start texel of the loop), z = side * (1 + arc distance in texels), w = loop length estimate
float dt_dd(vec4 q_s) { return abs(q_s.z) - 1.0; }
float dt_side(vec4 q_s) { return q_s.z >= 0.0 ? 1.0 : -1.0; }
bool dt_better(vec2 q_a, vec2 q_b) { return q_a.y < q_b.y || (q_a.y == q_b.y && q_a.x < q_b.x); }
"""


def dt_prop(prev, k):
    return DT_COMMON + DT_STATE + f"""
vec4 aurea_main(vec2 uv) {{
    ivec2 q_c = ivec2(gl_FragCoord.xy);
    ivec2 q_sz = textureSize({prev}, 0);
    vec4 q_me = texelFetch({prev}, q_c, 0);
    if (q_me.x < 0.0) return q_me;
    vec2 q_lab = q_me.xy; float q_best = dt_dd(q_me); float q_side = dt_side(q_me);
    vec2 q_cp = vec2(q_c);
    float q_rot = fract(float({k}) * 0.618034) * 0.392699;
    // pass 1: label, geodesic distance along the ring and the side (which way round from the start)
    for (int q_j = 0; q_j < 16; ++q_j) {{
        float q_a = float(q_j) * 0.392699 + q_rot;
        vec2 q_dir = vec2(cos(q_a), sin(q_a));
        for (int q_s = 1; q_s <= 18; ++q_s) {{
            float q_len = float(q_s);
            ivec2 q_qi = ivec2(floor(q_cp + 0.5 + q_dir * q_len));
            if (q_qi.x < 0 || q_qi.y < 0 || q_qi.x >= q_sz.x || q_qi.y >= q_sz.y) break;
            vec4 q_st = texelFetch({prev}, q_qi, 0);
            if (q_st.x < 0.0) break;
            vec2 q_l = q_st.xy;
            float q_dq = dt_dd(q_st) + q_len;
            float q_sd = dt_side(q_st);
            if (dt_dd(q_st) < 2.5) {{
                // the ray leaves the start point: the side is which way round it went, read against the outline
                // tangent at the arrival texel (oriented by the outward normal, consistent all round the loop)
                vec2 q_su = (q_cp + 0.5) / vec2(q_sz);
                vec2 q_e = 1.5 / vec2(textureSize(dtV, 0));
                vec2 q_n = vec2(texture(dtV, q_su + vec2(q_e.x, 0.0)).x - texture(dtV, q_su - vec2(q_e.x, 0.0)).x,
                                texture(dtV, q_su + vec2(0.0, q_e.y)).x - texture(dtV, q_su - vec2(0.0, q_e.y)).x);
                vec2 q_t = vec2(-q_n.y, q_n.x);
                q_sd = dot(q_cp - q_l, q_t) >= 0.0 ? 1.0 : -1.0;
            }}
            if (dt_better(q_l, q_lab) || (q_l == q_lab && q_dq < q_best)) {{
                q_lab = q_l; q_best = q_dq; q_side = q_sd;
            }}
        }}
    }}
    if (q_lab == q_cp) {{ q_best = 0.0; q_side = 1.0; }}
    // pass 2: loop length = max over the loop of (distance here + hop + distance there) where the two sides meet
    float q_L = q_me.xy == q_lab ? q_me.w : 0.0;
    for (int q_j = 0; q_j < 16; ++q_j) {{
        float q_a = float(q_j) * 0.392699 + q_rot;
        vec2 q_dir = vec2(cos(q_a), sin(q_a));
        for (int q_s = 1; q_s <= 18; ++q_s) {{
            float q_len = float(q_s);
            ivec2 q_qi = ivec2(floor(q_cp + 0.5 + q_dir * q_len));
            if (q_qi.x < 0 || q_qi.y < 0 || q_qi.x >= q_sz.x || q_qi.y >= q_sz.y) break;
            vec4 q_st = texelFetch({prev}, q_qi, 0);
            if (q_st.x < 0.0) break;
            if (q_st.xy != q_lab) continue;
            q_L = max(q_L, q_st.w);
            if (q_s <= 3 && dt_side(q_st) != q_side) q_L = max(q_L, q_best + q_len + dt_dd(q_st));
        }}
    }}
    q_L = max(q_L, 2.0 * q_best);
    return vec4(q_lab, q_side * (1.0 + q_best), q_L);
}}"""


DT_FINAL = DT_COMMON + DT_SD + DT_STATE + r"""
// path parameter at render uv: x = arc length px, y = loop length px, z = order key 0..1, w = valid
vec4 dt_param(vec2 uv) {
    // project the point onto the outline along the distance field gradient, then read the ring there
    vec2 q_e = 1.0 / vec2(textureSize(dtV, 0));
    float q_sd0 = texture(dtV, uv).x;
    vec2 q_g = vec2(texture(dtV, uv + vec2(q_e.x, 0.0)).x - texture(dtV, uv - vec2(q_e.x, 0.0)).x,
                    texture(dtV, uv + vec2(0.0, q_e.y)).x - texture(dtV, uv - vec2(0.0, q_e.y)).x);
    vec2 q_gn = length(q_g) > 1e-6 ? normalize(q_g) : vec2(0.0);
    vec2 q_po = px_px(uv) - q_gn * q_sd0;                       // layer px on the outline
    vec2 q_ts = vec2(textureSize(dtS, 0));
    vec2 q_pt = px_uv(q_po) * q_ts - 0.5;                       // ring texel coords (continuous)
    ivec2 q_t0 = ivec2(floor(q_pt + 0.5));
    vec4 q_s = vec4(-1.0);
    float q_bd = 1e9;
    for (int q_k = 0; q_k < 25; ++q_k) {
        ivec2 q_o = ivec2(q_k % 5 - 2, q_k / 5 - 2);
        ivec2 q_q = clamp(q_t0 + q_o, ivec2(0), ivec2(q_ts) - 1);
        vec4 q_s2 = texelFetch(dtS, q_q, 0);
        if (q_s2.x < 0.0) continue;
        float q_dd2 = dot(vec2(q_q) - q_pt, vec2(q_q) - q_pt);
        if (q_dd2 < q_bd) { q_bd = q_dd2; q_s = q_s2; }
    }
    if (q_s.x < 0.0) return vec4(0.0);
    float q_tp = 1.0 / aurea.layer.z;
    float q_d = dt_dd(q_s) * q_tp;
    float q_L = max(q_s.w * q_tp, 2.0);
    float q_s1 = q_s.z >= 0.0 ? q_d : q_L - q_d;
    // order key of the path (its start texel)
    vec2 q_lab = q_s.xy / q_ts;
    int q_om = int(order + 0.5);
    float q_key;
    if (q_om == 0) q_key = q_lab.x;
    else if (q_om == 1) q_key = 1.0 - q_lab.x;
    else if (q_om == 2) q_key = q_lab.y;
    else if (q_om == 3) q_key = q_hash3(vec3(q_s.xy, 5.0 + orderSeed)).x;
    else q_key = clamp(length(q_lab - 0.5) * 1.4142, 0.0, 1.0);
    return vec4(q_s1, q_L, q_key, 1.0);
}
// coverage of a trimmed / dashed stroke at a point, for one clone
float dt_stroke(vec2 uv, float q_prog, float q_off, out float q_u, out float q_fillv) {
    q_u = 0.0; q_fillv = 0.0;
    float q_sd = dt_sd(uv);
    float q_k = px_k();
    float q_w = strokeWidth * q_k;
    int q_al = int(align + 0.5);
    float q_ctr = q_al == 0 ? 0.0 : (q_al == 1 ? -q_w * 0.5 : q_w * 0.5);   // stroke centre offset
    float q_lat = q_sd - q_ctr;                                           // lateral offset from the stroke centre
    vec4 q_pr = dt_param(uv);
    if (q_pr.w <= 0.0) return 0.0;
    float q_L = q_pr.y;
    // stagger: each path runs in its own window of the global progress
    float q_st = clamp(stagger * 0.01, 0.0, 0.98);
    float q_lp = clamp((q_prog - q_pr.z * q_st) / (1.0 - q_st), 0.0, 1.0);
    float q_s0 = trimStart * 0.01, q_e0 = trimEnd * 0.01;
    // animate: the visible window grows from start to end with the local progress
    float q_a = q_s0, q_b = mix(q_s0, q_e0, q_lp);
    if (animMode > 0.5) { q_a = mix(q_s0, q_e0, max(q_lp - trailLen * 0.01, 0.0) / max(1.0 - trailLen * 0.01, 1e-3)) ; }
    float q_shift = (offset / 6.2831853) + q_off;
    float q_uu = fract(q_pr.x / q_L - q_shift + 1.0);
    q_u = q_uu;
    float q_span = q_b - q_a;
    if (q_span <= 0.0) return 0.0;
    // distance along the path outside the window (px), for caps and trailing fade
    float q_rel = fract(q_uu - q_a + 1.0);
    float q_out = 0.0;
    if (q_span < 1.0 && q_rel > q_span) {
        float q_after = (q_rel - q_span) * q_L, q_before = (1.0 - q_rel) * q_L;
        q_out = min(q_after, q_before);
    }
    // taper along the window
    float q_t01 = q_span < 1.0 ? clamp(q_rel / q_span, 0.0, 1.0) : q_uu;
    float q_wt = q_w * mix(1.0, smoothstep(0.0, 0.5, min(q_t01, 1.0 - q_t01)) * 0.85 + 0.15, taper * 0.01);
    float q_hw = q_wt * 0.5;
    float q_aa = clamp(fwidth(q_sd) * 0.8, 0.6, 2.0);
    float q_cov;
    int q_cap = int(caps + 0.5);
    if (q_out > 0.0) {
        if (q_cap == 0) return 0.0;
        if (q_cap == 1) { if (q_out > q_hw) return 0.0; q_cov = 1.0 - smoothstep(q_hw - q_aa, q_hw + q_aa, abs(q_lat)); }
        else { float q_r = length(vec2(q_out, q_lat)); q_cov = 1.0 - smoothstep(q_hw - q_aa, q_hw + q_aa, q_r); }
    } else {
        q_cov = 1.0 - smoothstep(q_hw - q_aa, q_hw + q_aa, abs(q_lat));
    }
    // dashes along the arc length
    if (dashOn > 0.5) {
        float q_per = max((dashLen + gapLen) * q_k, 1.0);
        float q_ph = mod(q_pr.x - dashOffset * q_k - q_shift * q_L, q_per);
        float q_dl = dashLen * q_k;
        float q_dout = q_ph < q_dl ? 0.0 : min(q_ph - q_dl, q_per - q_ph);
        if (q_dout > 0.0) {
            if (q_cap == 2) { float q_r = length(vec2(q_dout, q_lat)); q_cov = min(q_cov, 1.0 - smoothstep(q_hw - q_aa, q_hw + q_aa, q_r)); }
            else if (q_cap == 1) q_cov *= step(q_dout, q_hw);
            else q_cov *= 1.0 - smoothstep(0.0, 0.8, q_dout);
        }
    }
    // trailing fade (motion-blur look) at the tail end of the window
    if (fadeLen > 0.0 && q_span < 1.0) q_cov *= smoothstep(0.0, max(fadeLen * 0.01 * q_span, 1e-4), q_rel);
    q_fillv = q_lp;
    return q_cov;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    float q_prog = progress * 0.01;
    vec4 q_acc = vec4(0.0);
    float q_fillp = 0.0;
    int q_nc = int(clones + 0.5);
    vec2 q_p0 = px_px(uv);
    vec2 q_c = aurea.layer.xy * 0.5;
    for (int q_i = 0; q_i <= 3; ++q_i) {
        if (q_i > q_nc) break;
        float q_fi = float(q_i);
        // clone transform (inverse-mapped), delay and opacity
        vec2 q_p = q_p0;
        float q_op = 1.0;
        float q_pg = q_prog;
        if (q_i > 0) {
            q_p = q_c + px_rot(q_p0 - q_c - vec2(cloneOffX, cloneOffY) * px_k() * q_fi, -cloneRot * q_fi)
                  / pow(max(cloneScale * 0.01, 0.05), q_fi);
            q_op = pow(cloneOpacity * 0.01, q_fi);
            q_pg = q_prog - cloneDelay * 0.01 * q_fi;
        }
        vec2 q_uv = px_uv(q_p);
        float q_u, q_fv;
        float q_cov = dt_stroke(q_uv, q_pg, q_fi * cloneTrim * 0.01, q_u, q_fv);
        if (q_i == 0) q_fillp = q_fv;
        vec3 q_col = mix(strokeColor.rgb, strokeColor2.rgb, gradOn > 0.5 ? q_u : 0.0);
        if (q_i > 0) q_col = mix(q_col, cloneColor.rgb, cloneTint * 0.01);
        float q_a = q_cov * q_op * strokeColor.a;
        q_acc = vec4(q_col * q_a, q_a) + q_acc * (1.0 - q_a);
    }
    // fill: the layer itself, revealed after the stroke (fill delay) or at a fixed opacity
    if (view > 0.5) {
        vec4 q_pr = dt_param(uv);
        if (q_pr.w <= 0.0 || abs(dt_sd(uv)) > max(strokeWidth * 0.5 + 3.0, 6.0) * px_k()) return vec4(0.0);
        if (view < 1.5) return vec4(px_hue(q_pr.x / q_pr.y * 0.8) * 0.9 + 0.1, 1.0);
        if (view > 2.5) {
            vec2 q_ts = vec2(textureSize(dtS, 0));
            vec4 q_s = texelFetch(dtS, ivec2(clamp(floor(uv * q_ts), vec2(0.0), q_ts - 1.0)), 0);
            if (q_s.x < 0.0) return vec4(0.0);
            if (view < 3.5) return vec4((q_s.z >= 0.0 ? vec3(1.0, 0.3, 0.2) : vec3(0.2, 0.4, 1.0)) * (0.25 + fract(dt_dd(q_s) / 64.0)), 1.0);
            return vec4(vec3(q_pr.y / 2000.0), 1.0);
        }
        return vec4(q_hash3(vec3(floor(q_pr.z * 977.0), 3.0, 1.0)) * 0.8 + 0.2, 1.0);
    }
    vec4 q_text = textLayer_connected ? texture(textLayer, aurea_layer_uv(uv)) : q_src;
    float q_fillA = fillOpacity * 0.01;
    if (fillReveal > 0.5) q_fillA *= smoothstep(fillDelay * 0.01, 1.0, q_fillp);
    vec4 q_fill = q_text * q_fillA;
    vec4 q_o = q_acc + q_fill * (1.0 - q_acc.a);
    if (textLayer_connected) q_o = q_o + q_src * (1.0 - q_o.a);
    return q_o;
}
"""


def discotext():
    g = G()
    g.add(DT_EDT_H, "dtH", 0.5)
    g.add(DT_EDT_V, "dtV", 0.5, ["dtH"])
    g.add(dt_state_init(), "dtS0", 0.25, ["dtV"])
    prev = "dtS0"
    n = 27
    for k in range(n):
        name = "dtS" if k == n - 1 else f"dtS{k + 1}"
        g.add(dt_prop(prev, k), name, 0.25, [prev, "dtV"])
        prev = name
    g.final(DT_FINAL, ["dtV", "dtS"])
    params = [
        F("progress", "Progress", 100, 0, 100),
        F("trimStart", "Start", 0, 0, 100),
        F("trimEnd", "End", 100, 0, 100),
        A("offset", "Offset", 0, -3600, 3600),
        E("animMode", "Animate", ["Draw On (grow)", "Travel (start follows)"], 0),
        F("trailLen", "Travel Length", 30, 0, 100),
        F("stagger", "Stagger", 40, 0, 98),
        E("order", "Order", ["Left to Right", "Right to Left", "Top to Bottom", "Random", "Center Out"], 0),
        F("orderSeed", "Random Seed", 1, 0, 1000),
        F("strokeWidth", "Stroke Width", 4, 0.5, 60),
        E("align", "Stroke Alignment", ["Center", "Inside", "Outside"], 0),
        E("caps", "Caps", ["Butt", "Square", "Round"], 2),
        F("taper", "Taper", 0, 0, 100),
        F("fadeLen", "Trailing Fade", 0, 0, 100),
        C("strokeColor", "Stroke Color", "#FFFFFF"),
        B("gradOn", "Gradient Along Path", False),
        C("strokeColor2", "Gradient End Color", "#3DC8FF"),
        B("dashOn", "Dashes", False),
        F("dashLen", "Dash", 12, 0.5, 400),
        F("gapLen", "Gap", 8, 0.5, 400),
        F("dashOffset", "Dash Offset", 0, -10000, 10000),
        F("fillOpacity", "Fill Opacity", 0, 0, 100),
        B("fillReveal", "Reveal Fill After Stroke", True),
        F("fillDelay", "Fill Delay", 70, 0, 99),
        I("clones", "Clones", 0, 0, 3),
        F("cloneOffX", "Clone Offset X", 0, -1000, 1000),
        F("cloneOffY", "Clone Offset Y", 12, -1000, 1000),
        F("cloneScale", "Clone Scale", 100, 10, 400),
        A("cloneRot", "Clone Rotation", 0),
        F("cloneOpacity", "Clone Opacity", 60, 0, 100),
        F("cloneDelay", "Clone Delay", 8, -50, 50),
        F("cloneTrim", "Clone Trim Offset", 0, -100, 100),
        C("cloneColor", "Clone Color", "#FF4FA0"),
        F("cloneTint", "Clone Tint", 100, 0, 100),
        LI("textLayer", "Text Layer (optional)"),
        E("view", "View", ["Result", "Path Parameter", "Paths", "Path Side", "Path Length"], 0),
    ]
    gates = {"trailLen": ("animMode", 1), "orderSeed": ("order", 3), "strokeColor2": ("gradOn", True),
             "dashLen": ("dashOn", True), "gapLen": ("dashOn", True), "dashOffset": ("dashOn", True),
             "fillDelay": ("fillReveal", True)}
    params = [vis(q, *gates[q["id"]]) if q["id"] in gates else q for q in params]
    presets = [
        {"name": "Draw On", "set": {"progress": 60, "stagger": 50}},
        {"name": "Neon Travel", "set": {"animMode": 1, "trailLen": 25, "progress": 55, "strokeColor": "#4FF3FF",
                                        "strokeWidth": 5, "fadeLen": 60, "stagger": 20}},
        {"name": "Dashed Outline", "set": {"dashOn": True, "dashLen": 10, "gapLen": 7, "caps": 2, "strokeWidth": 4}},
        {"name": "Stroke then Fill", "set": {"progress": 85, "fillOpacity": 100, "fillReveal": True,
                                             "fillDelay": 60}},
        {"name": "Gradient Draw", "set": {"progress": 70, "gradOn": True, "strokeColor": "#FFD24A",
                                          "strokeColor2": "#FF3D7F", "strokeWidth": 6, "taper": 60}},
        {"name": "Echo Clones", "set": {"clones": 3, "progress": 70, "cloneOffY": 14, "cloneDelay": 6,
                                        "cloneOpacity": 55}},
    ]
    return fx("discotext", "PX DiscoText", "DiscoText", "Text",
              "Trim paths on any text or logo layer: the outline is unrolled into per-letter, per-contour paths by a"
              " geodesic label / side propagation; start, end, offset, stagger with order modes, butt / square / round"
              " caps, dashes, taper, gradient along the path, travel mode with trailing fade, fill reveal and up to"
              " three transformed, delayed clones.",
              params, g.passes, presets=presets)


EFFECTS = [autofill(), discotext()]
