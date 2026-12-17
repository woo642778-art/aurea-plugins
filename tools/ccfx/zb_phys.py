"""Zaebects Physarum counterpart: slime mould growth as a GPU agent simulation (AUREA format 3.2 compute).

Model: the Jones (2010) multi-agent Physarum model on a 640 x 360 lattice. Every lattice cell holds at most one
agent (heading + sub-cell position) and a chemoattractant trail value, all in one vec4 buffer (3.7 MB, under the
4 MiB state limit). One simulation step is three compute passes:

  1. sense / turn / propose: each agent samples the trail with three forward sensors (sensor angle, sensor distance),
     turns by the rotation angle toward the strongest reading (random left/right when the front is weakest), adds
     heading jitter and proposes a new continuous position (speed up to 2 cells per step).
  2. move: a cell that is empty accepts the highest-priority claimant among its 5 x 5 neighbours (a deterministic
     per-step hash), so no two agents ever occupy one cell and no atomics are needed; an agent whose target is taken
     stays and picks a random new heading, as in Jones' model.
  3. trail: 3 x 3 diffusion, decay, deposit under every agent, plus attractor / repeller points.

The drawing passes rebuild a smooth field from the lattice with a cubic B-spline, then colour it (gradient,
3-colour ramp, layer colours, mono), add relief shading, glow, and composite (over, add, screen, multiply, matte,
displace the layer by the network).
Compute passes are written without loops (the format asks for that), so the 5 x 5 and 3 x 3 neighbourhoods are
unrolled by the generator below.
"""
from lib import F, I, A, C, B, E, PT, GR, vis
from px_common import G, PX, fx, dir_gauss

NX, NY = 640, 360
N = NX * NY

COMMON = f"""
const int PH_NX = {NX};
const int PH_NY = {NY};
const float PH_NXF = {float(NX)};
const float PH_NYF = {float(NY)};
uint ph_pcg(uint q_v) {{
    uint q_s = q_v * 747796405u + 2891336453u;
    uint q_w = ((q_s >> ((q_s >> 28u) + 4u)) ^ q_s) * 277803737u;
    return (q_w >> 22u) ^ q_w;
}}
float ph_rand(uint q_a, uint q_b) {{
    return float(ph_pcg(q_a ^ ph_pcg(q_b + uint(seed) * 7919u)) >> 8u) / 16777216.0;
}}
bool ph_wrap() {{ return edgeMode < 0.5; }}
// lattice coordinates -> index, with wrap or clamp at the frame edge
uint ph_idx(int q_x, int q_y) {{
    if (ph_wrap()) {{
        q_x = q_x - PH_NX * int(floor(float(q_x) / PH_NXF));
        q_y = q_y - PH_NY * int(floor(float(q_y) / PH_NYF));
    }} else {{
        q_x = clamp(q_x, 0, PH_NX - 1);
        q_y = clamp(q_y, 0, PH_NY - 1);
    }}
    return uint(q_y * PH_NX + q_x);
}}
ivec2 ph_xy(uint q_i) {{ return ivec2(int(q_i) % PH_NX, int(q_i) / PH_NX); }}
vec2 ph_dir(float q_a) {{ return vec2(cos(q_a), sin(q_a)); }}
"""

# --- pass 1: sense, turn, propose ---------------------------------------------------------------------------
SENSE = COMMON + r"""
float ph_sense(vec2 q_p, float q_a) {
    vec2 q_s = q_p + ph_dir(q_a) * sensorDistance;
    if (!ph_wrap() && (q_s.x < 0.0 || q_s.y < 0.0 || q_s.x >= PH_NXF || q_s.y >= PH_NYF)) return -1e9;
    // bilinear read of the trail at the sensor (nearest-cell sensing biases agents toward the lattice axes)
    vec2 q_g = q_s - 0.5;
    ivec2 q_i = ivec2(floor(q_g)); vec2 q_f = q_g - floor(q_g);
    float q_00 = aurea_load_phA(ph_idx(q_i.x, q_i.y)).x, q_10 = aurea_load_phA(ph_idx(q_i.x + 1, q_i.y)).x;
    float q_01 = aurea_load_phA(ph_idx(q_i.x, q_i.y + 1)).x, q_11 = aurea_load_phA(ph_idx(q_i.x + 1, q_i.y + 1)).x;
    return mix(mix(q_00, q_10, q_f.x), mix(q_01, q_11, q_f.x), q_f.y);
}
// two sub-cell positions (old, new) at 6 bits per coordinate, exact in one float
float ph_pack(vec2 q_o, vec2 q_n) {
    vec4 q_q = floor(clamp(vec4(q_o, q_n), 0.0, 0.9999) * 64.0);
    return q_q.x + q_q.y * 64.0 + q_q.z * 4096.0 + q_q.w * 262144.0;
}
void aurea_compute(uint index) {
    vec4 q_a = aurea_load_phA(index);
    // after this pass a cell reads (trail, target cell or -1, new heading, packed old / new sub-cell position)
    if (AUREA_SIM_RESET || q_a.y < 0.0) { aurea_store_phA(index, vec4(q_a.x, -1.0, 0.0, 0.0)); return; }
    uint q_step = uint(AUREA_SIM_STEP);
    ivec2 q_c = ph_xy(index);
    vec2 q_p = vec2(q_c) + q_a.zw;
    float q_h = q_a.y;
    float q_sa = radians(sensorAngle), q_ra = radians(rotationAngle);
    float q_f = ph_sense(q_p, q_h);
    float q_l = ph_sense(q_p, q_h + q_sa);
    float q_r = ph_sense(q_p, q_h - q_sa);
    float q_u = ph_rand(index, q_step * 3u + 1u);
    if (q_f > q_l && q_f > q_r) { }
    else if (q_f < q_l && q_f < q_r) q_h += (q_u < 0.5 ? q_ra : -q_ra);
    else if (q_l > q_r) q_h += q_ra;
    else if (q_r > q_l) q_h -= q_ra;
    q_h += (ph_rand(index, q_step * 3u + 2u) - 0.5) * radians(jitter);
    // probability to move this step (lets the speed go below one step per frame without stalling the sensors)
    float q_go = step(ph_rand(index, q_step * 3u + 3u), moveChance * 0.01);
    vec2 q_n = q_p + ph_dir(q_h) * speed * q_go;
    if (ph_wrap()) {
        q_n = q_n - vec2(PH_NXF, PH_NYF) * floor(q_n / vec2(PH_NXF, PH_NYF));
    } else {
        if (q_n.x < 0.0 || q_n.x >= PH_NXF) { q_h = 3.14159265 - q_h; q_n.x = clamp(q_n.x, 0.0, PH_NXF - 0.001); }
        if (q_n.y < 0.0 || q_n.y >= PH_NYF) { q_h = -q_h; q_n.y = clamp(q_n.y, 0.0, PH_NYF - 0.001); }
    }
    q_h = q_h - 6.28318531 * floor(q_h / 6.28318531);
    ivec2 q_t = ivec2(floor(q_n));
    uint q_ti = ph_idx(q_t.x, q_t.y);
    aurea_store_phA(index, vec4(q_a.x, float(q_ti), q_h, ph_pack(q_a.zw, fract(q_n))));
}
"""


def _winner_code():
    """Unrolled search of the highest-priority claimant of cell q_t among its 5 x 5 neighbourhood."""
    lines = []
    for dy in range(-2, 3):
        for dx in range(-2, 3):
            if dx == 0 and dy == 0:
                continue
            lines.append(
                f"    q_n = ph_idx(q_tc.x - ({dx}), q_tc.y - ({dy})); "
                f"if (q_n != q_t && aurea_load_phA(q_n).y == q_tf) {{ q_pr = ph_rand(q_n, q_s); "
                f"if (q_pr > q_best) {{ q_best = q_pr; q_win = q_n; }} }}")
    return "\n".join(lines)


SPAWN = r"""
// spawn mask in normalised frame coordinates (0..1, y down)
float ph_spawn(vec2 q_u) {
    int q_m = int(spawnShape + 0.5);
    vec2 q_c = spawnCenter;
    vec2 q_d = (q_u - q_c) * vec2(PH_NXF / PH_NYF, 1.0);
    float q_r = spawnSize * 0.01 * 0.5;
    float q_l = length(q_d);
    if (q_m == 0) return 1.0;                                                     // whole frame
    if (q_m == 1) return step(q_l, q_r);                                          // disc
    if (q_m == 2) return step(abs(q_l - q_r), max(spawnThickness * 0.005, 0.002)); // ring
    if (q_m == 3) return step(q_l, 0.015);                                        // single point
    if (q_m == 4) return step(abs(q_d.x), q_r * PH_NXF / PH_NYF) * step(abs(q_d.y), q_r); // rectangle
    if (q_m == 5) return step(abs(q_d.y), max(spawnThickness * 0.005, 0.002));    // horizontal line
    if (q_m == 6) return step(abs(q_d.x), max(spawnThickness * 0.005, 0.002));    // vertical line
    // 7: scattered colonies
    vec2 q_g = q_u * vec2(PH_NXF / PH_NYF, 1.0) * max(colonies, 1.0);
    vec2 q_cell = floor(q_g);
    float q_k = ph_rand(uint(q_cell.x + 101.0 * q_cell.y + 17.0), 911u);
    vec2 q_o = vec2(ph_rand(uint(q_cell.x * 13.0 + q_cell.y * 7.0 + 5.0), 912u),
                    ph_rand(uint(q_cell.x * 29.0 + q_cell.y * 3.0 + 9.0), 913u)) * 0.6 + 0.2;
    return step(q_k, 0.6) * step(length(q_g - q_cell - q_o), 0.12);
}
float ph_spawn_heading(uint q_i, vec2 q_u) {
    int q_m = int(startHeading + 0.5);
    vec2 q_d = (q_u - spawnCenter) * vec2(PH_NXF / PH_NYF, 1.0);
    float q_out = atan(q_d.y, q_d.x);
    if (q_m == 1) return q_out;                         // outward
    if (q_m == 2) return q_out + 3.14159265;            // inward
    if (q_m == 3) return headingAngle;                  // one direction (angle params arrive in radians)
    return ph_rand(q_i, 77u) * 6.28318531;              // random
}
"""

MOVE = COMMON + SPAWN + r"""
vec4 ph_unpack(float q_p) {            // old sub-cell xy, new sub-cell xy (cell-centred 6-bit values)
    float q_v = q_p;
    float q_a = mod(q_v, 64.0); q_v = floor(q_v / 64.0);
    float q_b = mod(q_v, 64.0); q_v = floor(q_v / 64.0);
    float q_c = mod(q_v, 64.0); q_v = floor(q_v / 64.0);
    return (vec4(q_a, q_b, q_c, q_v) + 0.5) / 64.0;
}
uint ph_winner(uint q_t) {
    ivec2 q_tc = ph_xy(q_t);
    float q_tf = float(q_t);
    uint q_s = uint(AUREA_SIM_STEP) * 5u + 4u;
    float q_best = -1.0; uint q_win = 0xFFFFFFFFu; uint q_n; float q_pr;
    if (aurea_load_phA(q_t).y == q_tf) { q_best = ph_rand(q_t, q_s); q_win = q_t; }
""" + _winner_code() + r"""
    return q_win;
}
void aurea_compute(uint index) {
    vec4 q_a = aurea_load_phA(index);
    if (AUREA_SIM_RESET) {
        ivec2 q_c = ph_xy(index);
        vec2 q_u = (vec2(q_c) + 0.5) / vec2(PH_NXF, PH_NYF);
        bool q_on = ph_rand(index, 55u) < density * 0.01 * ph_spawn(q_u);
        aurea_store_phA(index, vec4(0.0, q_on ? ph_spawn_heading(index, q_u) : -1.0,
                                    ph_rand(index, 56u), ph_rand(index, 57u)));
        return;
    }
    uint q_s = uint(AUREA_SIM_STEP);
    if (q_a.y >= 0.0) {
        uint q_t = uint(q_a.y + 0.5);
        vec4 q_f = ph_unpack(q_a.w);
        if (q_t == index) { aurea_store_phA(index, vec4(q_a.x, q_a.z, q_f.zw)); return; }
        bool q_ok = aurea_load_phA(q_t).y < 0.0 && ph_winner(q_t) == index;
        if (q_ok) aurea_store_phA(index, vec4(q_a.x, -1.0, 0.0, 0.0));
        else aurea_store_phA(index, vec4(q_a.x, ph_rand(index, q_s * 5u + 1u) * 6.28318531, q_f.xy));
        return;
    }
    uint q_w = ph_winner(index);
    if (q_w != 0xFFFFFFFFu && q_w != index) {
        vec4 q_bw = aurea_load_phA(q_w);
        aurea_store_phA(index, vec4(q_a.x, q_bw.z, ph_unpack(q_bw.w).zw));
    } else {
        aurea_store_phA(index, vec4(q_a.x, -1.0, 0.0, 0.0));
    }
}
"""


def _diffuse_code():
    lines = []
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            lines.append(f"    q_sum += aurea_load_phA(ph_idx(q_c.x + ({dx}), q_c.y + ({dy}))).x;")
    return "\n".join(lines)


ATTR = 3


def _attract_code():
    out = []
    for k in range(1, ATTR + 1):
        out.append(f"""    if (attr{k}On > 0.5) {{
        vec2 q_d = (q_u - attr{k}Pos) * vec2(PH_NXF / PH_NYF, 1.0);
        float q_rr = max(attr{k}Radius * 0.01 * 0.5, 0.002);
        q_v += attr{k}Strength * 0.1 * exp(-dot(q_d, q_d) / (q_rr * q_rr));
    }}""")
    return "\n".join(out)


TRAIL = COMMON + r"""
void aurea_compute(uint index) {
    vec4 q_a = aurea_load_phA(index);
    ivec2 q_c = ph_xy(index);
    vec2 q_u = (vec2(q_c) + 0.5) / vec2(PH_NXF, PH_NYF);
    float q_sum = 0.0;
""" + _diffuse_code() + r"""
    float q_v = mix(q_a.x, q_sum / 9.0, diffusion * 0.01);
    q_v *= 1.0 - decay * 0.01;
    if (q_a.y >= 0.0) q_v += deposit;
""" + _attract_code() + r"""
    aurea_store_phA(index, vec4(clamp(q_v, -1000.0, 1000.0), q_a.yzw));
}
"""

# --- drawing ---------------------------------------------------------------------------------------------------
DRAW_COMMON = PX + f"""
const float PH_NXF = {float(NX)};
const float PH_NYF = {float(NY)};
const int PH_NX = {NX};
""" + r"""
vec2 ph_lat(vec2 uv) {            // render uv -> lattice coordinates (cell centres at +0.5)
    vec2 q_l = aurea_layer_uv(uv);
    return q_l * vec2(PH_NXF, PH_NYF);
}
vec2 ph_cell(int q_x, int q_y) {   // trail, agent presence
#if AUREA_COMPUTE_VALID
    bool q_w = edgeMode < 0.5;
    if (q_w) { q_x = (q_x % PH_NX + PH_NX) % PH_NX; q_y = (q_y % int(PH_NYF) + int(PH_NYF)) % int(PH_NYF); }
    else { q_x = clamp(q_x, 0, PH_NX - 1); q_y = clamp(q_y, 0, int(PH_NYF) - 1); }
    vec4 q_a = aurea_load_phA(uint(q_y * PH_NX + q_x));
    return vec2(q_a.x, q_a.y >= 0.0 ? 1.0 : 0.0);
#else
    return vec2(0.0);
#endif
}
vec4 ph_bw(float q_t) {             // cubic B-spline weights
    float q_t2 = q_t * q_t, q_t3 = q_t2 * q_t;
    return vec4(1.0 - 3.0 * q_t + 3.0 * q_t2 - q_t3, 4.0 - 6.0 * q_t2 + 3.0 * q_t3,
                1.0 + 3.0 * q_t + 3.0 * q_t2 - 3.0 * q_t3, q_t3) / 6.0;
}
"""

FIELD = DRAW_COMMON + r"""
vec4 aurea_main(vec2 uv) {
#if AUREA_COMPUTE_VALID
    vec2 q_g = ph_lat(uv) - 0.5;
    vec2 q_i = floor(q_g), q_f = q_g - q_i;
    vec4 q_wx = ph_bw(q_f.x), q_wy = ph_bw(q_f.y);
    vec2 q_acc = vec2(0.0);
    for (int q_y = 0; q_y < 4; ++q_y) {
        float q_ry = q_y == 0 ? q_wy.x : q_y == 1 ? q_wy.y : q_y == 2 ? q_wy.z : q_wy.w;
        for (int q_x = 0; q_x < 4; ++q_x) {
            float q_rx = q_x == 0 ? q_wx.x : q_x == 1 ? q_wx.y : q_x == 2 ? q_wx.z : q_wx.w;
            q_acc += ph_cell(int(q_i.x) + q_x - 1, int(q_i.y) + q_y - 1) * (q_rx * q_ry);
        }
    }
    // display intensity: exposure curve on the trail, plus agent density
    float q_v = 1.0 - exp(-max(q_acc.x, 0.0) * exposure * 0.002);
    float q_lo = blackPoint * 0.01, q_hi = max(whitePoint * 0.01, q_lo + 0.001);
    q_v = clamp((q_v - q_lo) / (q_hi - q_lo), 0.0, 1.0);
    q_v = pow(q_v, 1.0 / max(gammaV, 0.05));
    if (invert > 0.5) q_v = 1.0 - q_v;
    float q_ag = q_acc.y * agentsVisible * 0.01;
    return vec4(q_v, q_ag, max(q_acc.x, 0.0), 1.0);
#else
    return vec4(0.0);
#endif
}
"""

FINAL = DRAW_COMMON + r"""
vec3 ph_ramp(float q_t) {
    int q_m = int(colorMode + 0.5);
    if (q_m == 0) return colorGradient(q_t).rgb;
    if (q_m == 1) {
        float q_mid = clamp(rampMid * 0.01, 0.02, 0.98);
        return q_t < q_mid ? mix(rampLow.rgb, rampMidCol.rgb, q_t / q_mid)
                           : mix(rampMidCol.rgb, rampHigh.rgb, (q_t - q_mid) / (1.0 - q_mid));
    }
    return monoColor.rgb;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
#if AUREA_COMPUTE_VALID
    vec4 q_f = texture(phf, uv);
    float q_v = q_f.r;
    vec2 q_tx = 1.0 / vec2(textureSize(phf, 0));
    // relief from the field gradient
    float q_dx = texture(phf, uv + vec2(q_tx.x, 0.0)).r - texture(phf, uv - vec2(q_tx.x, 0.0)).r;
    float q_dy = texture(phf, uv + vec2(0.0, q_tx.y)).r - texture(phf, uv - vec2(0.0, q_tx.y)).r;
    vec3 q_nrm = normalize(vec3(-q_dx * relief, -q_dy * relief, 1.0));
    vec3 q_ld = normalize(vec3(px_rot(vec2(1.0, 0.0), lightAngle), 0.9));
    float q_sh = mix(1.0, clamp(0.35 + 0.85 * dot(q_nrm, q_ld), 0.0, 1.6), shading * 0.01);
    float q_spec = pow(max(dot(reflect(-q_ld, q_nrm), vec3(0.0, 0.0, 1.0)), 0.0), 24.0) * specular * 0.01 * q_v;
    int q_cm = int(colorMode + 0.5);
    vec3 q_col;
    if (q_cm == 3) q_col = aurea_unpremultiply(q_src).rgb;            // layer colours
    else q_col = ph_ramp(q_v);
    vec3 q_net = q_col * q_v * q_sh * brightness * 0.01 + q_spec;
    // glow
    vec3 q_gl = vec3(0.0);
    if (glowAmount > 0.0) {
        float q_g = texture(phgb, uv).r;
        q_gl = (q_cm == 3 ? q_col : ph_ramp(clamp(q_g * 1.5, 0.0, 1.0))) * q_g * glowAmount * 0.02;
        if (glowTint > 0.5) q_gl = glowColor.rgb * q_g * glowAmount * 0.02;
    }
    // particles
    vec3 q_pt = particleColor.rgb * q_f.g;
    vec3 q_add = q_net + q_gl + q_pt;
    float q_cov = clamp(max(max(q_v, q_f.g), max(max(q_gl.r, q_gl.g), q_gl.b)), 0.0, 1.0);
    int q_bm = int(composite + 0.5);
    vec4 q_out;
    if (q_bm == 0) {                       // network on background colour
        vec3 q_bg = bgColor.rgb;
        q_out = vec4(q_bg * (1.0 - q_v) + q_add, 1.0);
        if (bgTransparent > 0.5) q_out = vec4(q_add, clamp(q_cov, 0.0, 1.0));
    } else if (q_bm == 1) {                // over the layer
        q_out = vec4(q_src.rgb * (1.0 - q_v * q_src.a) + q_add, max(q_src.a, q_cov));
    } else if (q_bm == 2) {                // add
        q_out = vec4(q_src.rgb + q_add, max(q_src.a, q_cov));
    } else if (q_bm == 3) {                // screen
        vec3 q_a2 = clamp(q_add, 0.0, 1.0);
        q_out = vec4(q_src.rgb + q_a2 - q_src.rgb * q_a2, max(q_src.a, q_cov));
    } else if (q_bm == 4) {                // multiply (network darkens / tints the layer)
        q_out = vec4(q_src.rgb * mix(vec3(1.0), q_col * q_sh, q_v), q_src.a);
    } else if (q_bm == 5) {                // matte: the layer shows only along the network
        q_out = q_src * clamp(q_v * q_sh, 0.0, 1.0);
    } else {                               // displace the layer along the network gradient
        vec2 q_off = vec2(q_dx, q_dy) * displaceAmount * aurea.resolution.zw * 40.0 * px_k();
        vec4 q_ds = texture(aurea_source, uv - q_off);
        q_out = vec4(q_ds.rgb + q_add * displaceOverlay * 0.01, q_ds.a);
    }
    return mix(q_src, q_out, mixAmount * 0.01);
#else
    return q_src;
#endif
}
"""


def physarum():
    g = G()
    g.add(FIELD, "phf", 0.5)
    dir_gauss(g, "phg", "phf", "glowRadius * px_k()", "vec2(1.0, 0.0)", "vec2(0.0, 1.0)", 0.25,
              active="glowAmount > 0.0", prelude=PX)
    g.final(FINAL, ["phf", "phgb"])
    params = [
        # simulation
        F("density", "Particle Count (% of cells)", 10, 0.5, 60, animatable=False),
        E("spawnShape", "Spawn Shape", ["Whole Frame", "Disc", "Ring", "Point", "Rectangle", "Horizontal Line",
                                        "Vertical Line", "Colonies"], 0),
        PT("spawnCenter", "Spawn Centre", (0.5, 0.5)),
        F("spawnSize", "Spawn Size (% of height)", 35, 1, 300),
        F("spawnThickness", "Line / Ring Thickness", 4, 0.5, 40),
        F("colonies", "Colony Grid", 5, 1, 20),
        E("startHeading", "Start Direction", ["Random", "Outward", "Inward", "One Direction"], 0),
        A("headingAngle", "Direction Angle", 0),
        F("sensorAngle", "Sensor Angle", 22.5, 1, 180),
        F("sensorDistance", "Sensor Distance (cells)", 12, 1, 40),
        F("rotationAngle", "Rotation Angle", 45, 1, 180),
        F("speed", "Step Size (cells)", 1, 0.1, 2),
        F("moveChance", "Move Chance (%)", 100, 0, 100),
        F("jitter", "Random Turn", 0, 0, 180),
        F("deposit", "Deposit", 5, 0, 50),
        F("decay", "Decay (%)", 4, 0, 100),
        F("diffusion", "Diffusion (%)", 40, 0, 100),
        E("edgeMode", "Edges", ["Wrap", "Bounce"], 0),
        I("seed", "Random Seed", 1, 0, 9999),
    ]
    for k in range(1, ATTR + 1):
        params += [B(f"attr{k}On", f"Attractor {k}", False),
                   PT(f"attr{k}Pos", f"Attractor {k} Position", (0.25 + 0.25 * (k - 1), 0.5)),
                   F(f"attr{k}Strength", f"Attractor {k} Strength (- repels)", 5, -50, 50),
                   F(f"attr{k}Radius", f"Attractor {k} Radius (% of height)", 10, 0.5, 100)]
    params += [
        # look
        F("exposure", "Exposure", 8, 1, 2000),
        F("blackPoint", "Black Point (%)", 0, 0, 100), F("whitePoint", "White Point (%)", 100, 0, 100),
        F("gammaV", "Gamma", 1, 0.1, 4),
        B("invert", "Invert", False),
        E("colorMode", "Colour", ["Gradient", "Three Colours", "Single Colour", "Layer Colours"], 1),
        vis(GR("colorGradient", "Colour Gradient"), "colorMode", 0),
        vis(C("rampLow", "Low"), "colorMode", 1), vis(C("rampMidCol", "Middle", "#F2A33A"), "colorMode", 1),
        vis(C("rampHigh", "High", "#FFF6D6"), "colorMode", 1),
        vis(F("rampMid", "Middle Position (%)", 45, 2, 98), "colorMode", 1),
        vis(C("monoColor", "Colour", "#F5E663"), "colorMode", 2),
        F("brightness", "Brightness (%)", 100, 0, 400),
        F("shading", "Relief Shading (%)", 0, 0, 100), F("relief", "Relief Height", 6, 0, 40),
        A("lightAngle", "Light Direction", -45), F("specular", "Specular (%)", 0, 0, 200),
        F("glowAmount", "Glow (%)", 25, 0, 300), F("glowRadius", "Glow Radius (px)", 18, 1, 200),
        B("glowTint", "Tint Glow", False), C("glowColor", "Glow Colour", "#FFB347"),
        F("agentsVisible", "Show Particles (%)", 0, 0, 100), C("particleColor", "Particle Colour", "#FFFFFF"),
        E("composite", "Composite", ["On Background", "Over Layer", "Add", "Screen", "Multiply", "Layer Matte",
                                     "Displace Layer"], 0),
        vis(C("bgColor", "Background", "#05070A"), "composite", 0),
        vis(B("bgTransparent", "Transparent Background", False), "composite", 0),
        vis(F("displaceAmount", "Displacement", 20, -200, 200), "composite", 6),
        vis(F("displaceOverlay", "Network Over Displacement (%)", 0, 0, 100), "composite", 6),
        F("mixAmount", "Mix (%)", 100, 0, 100),
    ]
    for p in params:
        if p["id"] == "rampLow":
            p["default"] = "#1B0F3A"
    presets = [
        {"name": "Golden Network", "set": {}},
        {"name": "Fine Veins", "set": {"sensorDistance": 8, "density": 14, "decay": 6, "diffusion": 30,
                                         "colorMode": 2, "monoColor": "#E8F4FF", "glowAmount": 15}},
        {"name": "Large Cells", "set": {"sensorDistance": 22, "density": 6, "exposure": 10}},
        {"name": "Expanding Ring", "set": {"spawnShape": 2, "spawnSize": 50, "startHeading": 2, "density": 50,
                                             "edgeMode": 1}},
        {"name": "Colonies", "set": {"spawnShape": 7, "colonies": 4, "density": 45, "edgeMode": 1}},
        {"name": "Cellular Islands", "set": {"sensorAngle": 90, "rotationAngle": 20, "sensorDistance": 6,
                                               "density": 25, "exposure": 5}},
        {"name": "Labyrinth", "set": {"sensorAngle": 45, "rotationAngle": 90, "sensorDistance": 14, "decay": 2,
                                        "density": 10}},
        {"name": "Bioluminescent", "set": {"rampLow": "#001A2E", "rampMidCol": "#00C2A8", "rampHigh": "#DFFFF7",
                                             "glowAmount": 90, "glowRadius": 30}},
        {"name": "Relief Mould", "set": {"shading": 80, "relief": 14, "specular": 60, "rampLow": "#3A2A05",
                                           "rampMidCol": "#C99A1C", "rampHigh": "#FFF2B0", "glowAmount": 0}},
        {"name": "Layer Reveal", "set": {"composite": 5, "density": 14, "exposure": 14, "glowAmount": 0}},
        {"name": "Over Footage", "set": {"composite": 3, "spawnShape": 7, "colonies": 4, "density": 45,
                                           "edgeMode": 1, "brightness": 220, "glowAmount": 60}},
        {"name": "Melting Footage", "set": {"composite": 6, "displaceAmount": 60, "glowAmount": 0}},
        {"name": "Food Sources", "set": {"spawnShape": 1, "spawnSize": 25, "density": 40, "edgeMode": 1,
                                           "attr1On": True, "attr2On": True, "attr3On": True,
                                           "attr1Pos": [0.2, 0.3], "attr2Pos": [0.8, 0.35], "attr3Pos": [0.55, 0.8],
                                           "attr1Strength": 8, "attr2Strength": 8, "attr3Strength": 8}},
        {"name": "Swarm Particles", "set": {"agentsVisible": 100, "exposure": 4, "jitter": 30, "glowAmount": 10}},
    ]
    return fx("zb-physarum", "Physarum", "Physarum", "Generate",
              "Slime mould growth: a Jones-model multi-agent Physarum simulation on the GPU (format 3.2 compute,"
              " 640 x 360 lattice, one agent per cell, conflict-free moves). Agents sense the trail with three forward"
              " sensors, turn toward the strongest reading, move and deposit; the trail diffuses and decays, and"
              " attractor / repeller points act as food. Spawn shapes, start direction, edge wrap or bounce. The"
              " network is rebuilt with a cubic B-spline and coloured by gradient, ramp or the layer's colours, with"
              " relief shading, glow, visible particles and seven composite modes including layer matte and"
              " displacement.",
              params, g.passes, presets=presets, format=3.2,
              buffers=[{"name": "phA", "type": "vec4", "count": N}],
              compute={"passes": [
                  {"body": SENSE, "workgroupSize": 128, "elements": N, "reads": ["phA"], "writes": ["phA"]},
                  {"body": MOVE, "workgroupSize": 128, "elements": N, "reads": ["phA"], "writes": ["phA"]},
                  {"body": TRAIL, "workgroupSize": 128, "elements": N, "reads": ["phA"], "writes": ["phA"]}],
                  "stepsPerFrame": 2, "checkpointInterval": 30, "resetOnParameterChange": False})


EFFECTS = [physarum()]
