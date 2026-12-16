"""GX particle systems (independent counterparts of Trapcode Particular and Trapcode Form).

Both effects share one renderer (9 passes):

  pre-pass "pp"   one texel column per particle, 6 data rows each (256 columns, up to 16384 particles; the usable
                  count is capped by the target height on very small previews):
                  row 0  projected centre (end of the shutter interval), hi/lo encoded in layer-width units
                  row 1  radius, opacity, rotation, random value
                  row 2  trail / string mid point and tail point
                  row 3  colour and culling radius
                  row 4  projected start of the shutter interval (motion blur), hi/lo encoded
                  row 5  perspective scale and depth weight for order-independent compositing
  "gb"            bounding box of each group of 64 particles (256 groups), including radius, trail and blur
  "tm0".."tm5"    at 1/8 resolution every tile stores which groups touch it, 11 bits per channel (exact in half
                  floats), 44 groups per pass; a group is tested by its box first, then particle by particle
  draw pass       loops only over the flagged groups: 8 particle types, sphere shading from a directional light,
                  analytic motion blur (capsule integration over the shutter), glow halo, tapered trails / strings,
                  4 transfer modes, depth-weighted order-independent blending for Normal mode, depth of field,
                  near / far fades.

The simulation is stateless and exact for any frame: particle slots are recycled on a fixed schedule that
follows the emission rate, so every particle's birth time, random seed and age are known in closed form, and
its motion (velocity, gravity, air resistance with wind, floor collisions with restitution and friction, spin,
fractal turbulence, spherical field) is integrated analytically. A moving emitter therefore carries its live
particles with it (the emitter position is the current value, not a recorded path); trails and motion blur are
the particle's own path sampled at other ages.
"""
from lib import F, I, A, PT, C, B, E, LI, GR, CV, vis, visall
from gx_common import GL, fx, T_BN

CAT = "Particles"
PTYPES = ["Sphere", "Glow Sphere", "Star", "Cloudlet", "Streaklet", "Sprite", "Sprite Colorize", "Square"]

PT_CORE = r"""
#define PT_COLS 256
#define PT_ROWS 7
#define PT_MAX 16384
int PT_C = PT_COLS;
int pt_row = -1;        // data row being written by the pre-pass (-1: everything)
float pt_T = 0.0;       // evaluation time of time-dependent fields (shifted for motion blur)
void pt_setc(ivec2 q_s) { PT_C = clamp(q_s.x, 1, PT_COLS); }
vec4 pt_enc(vec2 q_v) { vec2 q_h = floor(q_v * 128.0) / 128.0; return vec4(q_h, (q_v - q_h) * 128.0); }
vec2 pt_dec(vec4 q_t) { return q_t.xy + q_t.zw / 128.0; }
ivec2 pt_tx(int q_i, int q_f) { int q_r = q_i / PT_C; return ivec2(q_i - q_r * PT_C, q_r * PT_ROWS + q_f); }
float pt_k() { return aurea.layer.x / 1920.0; }
float pt_fps() { return aurea.time.z > 0.5 ? aurea.time.z : 30.0; }
vec2 pt_shutter() {   // shutter interval relative to the frame time, seconds
    float q_f = pt_fps();
    float q_a = mbPhase / 360.0 / q_f;
    return vec2(q_a, q_a + max(mbShutter, 0.0) / 360.0 / q_f);
}
bool pt_need(int q_r) { return pt_row < 0 || pt_row == q_r || pt_row == 6; }
vec3 pt_rnd3(int q_i, int q_s, float q_c) { return q_hash3(vec3(float(q_i), float(q_s), q_c * 7.0 + 3.0)); }
vec3 pt_sph(vec2 q_r) {
    float q_z = q_r.x * 2.0 - 1.0; float q_a = q_r.y * 6.2831853; float q_s = sqrt(max(1.0 - q_z * q_z, 0.0));
    return vec3(q_s * cos(q_a), q_s * sin(q_a), q_z);
}
mat3 pt_rot(vec3 q_r) {
    float q_cx = cos(q_r.x), q_sx = sin(q_r.x), q_cy = cos(q_r.y), q_sy = sin(q_r.y), q_cz = cos(q_r.z), q_sz = sin(q_r.z);
    mat3 q_x = mat3(1.0, 0.0, 0.0, 0.0, q_cx, q_sx, 0.0, -q_sx, q_cx);
    mat3 q_y = mat3(q_cy, 0.0, -q_sy, 0.0, 1.0, 0.0, q_sy, 0.0, q_cy);
    mat3 q_z = mat3(q_cz, q_sz, 0.0, -q_sz, q_cz, 0.0, 0.0, 0.0, 1.0);
    return q_z * q_y * q_x;
}
// random direction inside a cone of half angle q_h around q_ax
vec3 pt_cone(vec3 q_ax, float q_h, vec2 q_r) {
    float q_cz = 1.0 - q_r.x * (1.0 - cos(q_h)); float q_s = sqrt(max(1.0 - q_cz * q_cz, 0.0));
    float q_a = q_r.y * 6.2831853;
    vec3 q_t = abs(q_ax.y) < 0.9 ? vec3(0.0, 1.0, 0.0) : vec3(1.0, 0.0, 0.0);
    vec3 q_u = normalize(cross(q_ax, q_t)); vec3 q_v = cross(q_ax, q_u);
    return normalize(q_ax * q_cz + (q_u * cos(q_a) + q_v * sin(q_a)) * q_s);
}
vec3 pt_sphere_field(vec3 q_p) {
    if (sphOn < 0.5 || sphStrength <= 0.0) return q_p;
    float q_k = pt_k();
    vec3 q_c = vec3(aurea_layer_uv(sphPos) * aurea.layer.xy, sphZ * q_k);
    vec3 q_d = q_p - q_c; float q_l = length(q_d); float q_rad = max(sphRadius * q_k, 1e-3);
    if (q_l >= q_rad || q_l < 1e-4) return q_p;
    float q_fe = clamp(sphFeather * 0.01, 0.0, 1.0);
    float q_w = 1.0 - smoothstep(q_rad * (1.0 - q_fe) - 1e-3, q_rad, q_l);
    float q_nl = mix(q_l, q_rad, clamp(sphStrength * 0.01, 0.0, 1.0) * max(q_w, q_fe < 1e-3 ? 1.0 : 0.0));
    return q_c + q_d / q_l * q_nl;
}
struct PtP { vec3 p; vec3 pv; vec3 pm; vec3 pt; vec3 pb; float sz; float op; vec3 col; float rot; float rnd; };
"""

# declared after the effect hooks (needs pt_count)
PT_POST = r"""
int pt_ncap(ivec2 q_s) { return min(pt_count(), clamp(q_s.x, 1, PT_COLS) * (q_s.y / PT_ROWS)); }
"""

PT_PROJ = r"""
mat3 pt_R;
vec4 pt_proj(vec3 q_p) {   // screen px xy, perspective scale, visibility
    vec3 q_c = vec3(aurea.layer.xy * 0.5, 0.0); float q_k = pt_k();
    q_p = pt_R * (q_p - q_c) + q_c + vec3(worldOffX, worldOffY, worldOffZ) * q_k;
    float q_f = max(camZoom, 1.0) * q_k;
    float q_d = q_f + q_p.z;
    float q_nv = max(nearVanish * q_k, 1.0); float q_nf = max(nearFade * q_k, q_nv + 1.0);
    float q_ff = farFade * q_k; float q_fv = max(farVanish * q_k, q_ff + 1.0);
    if (q_d <= q_nv) return vec4(0.0);
    float q_o = smoothstep(q_nv, q_nf, q_d) * (1.0 - smoothstep(q_ff, q_fv, q_d));
    float q_s = q_f / q_d;
    return vec4(q_c.xy + (q_p.xy - q_c.xy) * q_s, q_s, q_o);
}
vec4 aurea_main(vec2 uv) {
    ivec2 q_t = ivec2(gl_FragCoord.xy);
    ivec2 q_ps = ivec2(aurea.resolution.xy);
    pt_setc(q_ps);
    if (q_t.x >= PT_C) return vec4(0.0);
    int q_row = q_t.y / PT_ROWS; int q_f = q_t.y - q_row * PT_ROWS;
    int q_i = q_row * PT_C + q_t.x;
    vec4 q_z = q_f == 6 ? vec4(9.0, 9.0, -9.0, -9.0) : vec4(0.0);   // row 6 of a hidden particle: empty box
    if (q_i >= pt_ncap(q_ps)) return q_z;
    pt_R = pt_rot(vec3(worldRotX, worldRotY, worldRotZ));
    pt_row = q_f; pt_T = aurea.time.x;
    PtP q;
    if (!pt_gen(q_i, q)) return q_z;
    vec4 q_a = pt_proj(q.p);
    float q_o = q.op * q_a.w;
    if (q_a.z <= 0.0 || q_o <= 1e-4 || q.sz <= 0.0) return q_z;
    float q_lx = aurea.layer.x;
    if (q_f == 0) return pt_enc(q_a.xy / q_lx);
    vec2 q_sb = q_a.xy;
    if (mbOn > 0.5 && (q_f == 4 || q_f == 6)) { vec4 q_b = pt_proj(q.pb); if (q_b.z > 0.0) q_sb = q_b.xy; }
    if (q_f == 4) return pt_enc(q_sb / q_lx);
    if (q_f == 5) {
        float q_w = clamp(pow(clamp(q_a.z, 0.01, 100.0), max(depthSharp, 0.0)), 1e-4, 6.0e4);
        return vec4(q_a.z, q_w, 0.0, 0.0);
    }
    vec2 q_mm = q_a.xy; vec2 q_ee = q_a.xy;
    if (q_f == 2 || (q_f == 6 && pt_trail_on())) {
        vec4 q_m = pt_proj(q.pm); vec4 q_e = pt_proj(q.pt);
        q_mm = q_m.z > 0.0 ? q_m.xy : q_a.xy; q_ee = q_e.z > 0.0 ? q_e.xy : q_mm;
    }
    if (q_f == 2) return vec4(q_mm / q_lx, q_ee / q_lx);
    float q_r = q.sz * 0.5 * pt_k() * q_a.z;
    int q_ty = int(ptype + 0.5);
    if (dofOn > 0.5 && q_ty != 1 && q_ty != 2) {
        float q_d = max(camZoom, 1.0) * pt_k() / q_a.z;
        float q_b = aperture * pt_k() * abs(q_d - focusDist * pt_k()) / q_d;
        float q_r2 = sqrt(q_r * q_r + q_b * q_b);
        q_o *= (q_r * q_r) / max(q_r2 * q_r2, 1e-6); q_r = q_r2;
    }
    if (q_r < 0.6) { q_o *= (q_r * q_r) / 0.36; q_r = 0.6; }
    if (q_f == 1) {
        float q_rot = q.rot;
        if (pt_orient()) {
            vec4 q_b = pt_proj(q.pv);
            vec2 q_v = q_a.xy - q_b.xy;
            if (q_b.z > 0.0 && dot(q_v, q_v) > 1e-6) q_rot += atan(q_v.y, q_v.x);
        }
        return vec4(q_r / q_lx, q_o, q_rot, q.rnd);
    }
    float q_cm = q_ty == 1 || q_ty == 2 ? 2.2 : 1.0;
    if (glowOn > 0.5) q_cm = max(q_cm, glowSize * 0.01);
    if (pt_trail_on()) q_cm = max(q_cm, pt_trail_w());
    if (!pt_disc_on()) q_cm = pt_trail_w();
    float q_rc = q_r * q_cm;
    if (q_f == 3) return vec4(q.col, q_rc / q_lx);
    // row 6: screen box of everything the particle can touch (centre, shutter start, trail), padded past the
    // half-float rounding of the stored values
    vec2 q_lo = min(min(q_a.xy, q_sb), min(q_mm, q_ee)) - q_rc;
    vec2 q_hi = max(max(q_a.xy, q_sb), max(q_mm, q_ee)) + q_rc;
    return vec4(clamp(q_lo / q_lx - 0.0012, -2.0, 3.0), clamp(q_hi / q_lx + 0.0012, -2.0, 3.0));
}
"""

PT_GB = r"""
vec4 aurea_main(vec2 uv) {
    ivec2 q_t = ivec2(gl_FragCoord.xy);
    if (q_t.x >= 32 || q_t.y >= 8) return vec4(9.0, 9.0, -9.0, -9.0);
    ivec2 q_ps = textureSize(pp, 0); pt_setc(q_ps);
    int q_g = q_t.y * 32 + q_t.x;
    int q_n = pt_ncap(q_ps);
    vec4 q_bx = vec4(9.0, 9.0, -9.0, -9.0);
    for (int q_j = 0; q_j < 64; ++q_j) {
        int q_i = q_g * 64 + q_j;
        if (q_i >= q_n) break;
        vec4 q_b = texelFetch(pp, pt_tx(q_i, 6), 0);
        q_bx = vec4(min(q_bx.xy, q_b.xy), max(q_bx.zw, q_b.zw));
    }
    return q_bx;
}
"""


def _tile(g0, ch, coarse):
    """Group masks for groups g0 .. g0 + 11 * ch - 1. A coarse pass texel covers 4 x 4 fine tiles (written in the
    top-left quarter of its target); a fine pass reads the coarse mask of its block first."""
    if coarse:
        area = """
    vec2 q_res = aurea.resolution.xy;
    vec2 q_t = floor(gl_FragCoord.xy);
    if (any(greaterThanEqual(q_t * 4.0, q_res))) return vec4(0.0);
    vec2 q_a = gx_px(q_t * 4.0 / q_res) / aurea.layer.x; vec2 q_b = gx_px(min((q_t + 1.0) * 4.0, q_res) / q_res) / aurea.layer.x;"""
        pre = ""
        gate = ""
    else:
        area = """
    vec2 q_res = aurea.resolution.xy;
    vec2 q_t = floor(gl_FragCoord.xy);
    vec2 q_a = gx_px(q_t / q_res) / aurea.layer.x; vec2 q_b = gx_px((q_t + 1.0) / q_res) / aurea.layer.x;"""
        pre = """
    vec4 q_cq = texelFetch(cmk, ivec2(q_t) / 4, 0);
    int q_cb[4] = int[4](int(q_cq.x + 0.5), int(q_cq.y + 0.5), int(q_cq.z + 0.5), int(q_cq.w + 0.5));"""
        gate = """
            if (((q_cb[q_c] >> q_bt) & 1) == 0) continue;"""
    return f"""
vec4 aurea_main(vec2 uv) {{{area}
    vec2 q_mn = min(q_a, q_b); vec2 q_mx = max(q_a, q_b);
    float q_pad = 2.0 / max(aurea.layer.z, 1e-3) / aurea.layer.x;
    q_mn -= q_pad; q_mx += q_pad;
    ivec2 q_ps = textureSize(pp, 0); pt_setc(q_ps);
    ivec2 q_gs = textureSize(gb, 0);
    int q_n = pt_ncap(q_ps); int q_ng = (q_n + 63) / 64;{pre}
    float q_o[4] = float[4](0.0, 0.0, 0.0, 0.0);
    for (int q_c = 0; q_c < {ch}; ++q_c) {{
        float q_v = 0.0;
        for (int q_bt = 0; q_bt < 11; ++q_bt) {{
            int q_g = {g0} + q_c * 11 + q_bt;
            if (q_g >= q_ng) break;{gate}
            ivec2 q_gt = ivec2(q_g - (q_g / 32) * 32, q_g / 32);
            if (q_gt.x < q_gs.x && q_gt.y < q_gs.y) {{
                vec4 q_bb = texelFetch(gb, q_gt, 0);
                if (any(greaterThan(q_bb.xy, q_mx)) || any(lessThan(q_bb.zw, q_mn))) continue;
            }}
            bool q_hit = false;
            for (int q_j = 0; q_j < 64; ++q_j) {{
                int q_i = q_g * 64 + q_j;
                if (q_i >= q_n || q_hit) break;
                vec4 q_bx = texelFetch(pp, pt_tx(q_i, 6), 0);
                if (all(lessThanEqual(q_bx.xy, q_mx)) && all(greaterThanEqual(q_bx.zw, q_mn))) q_hit = true;
            }}
            if (q_hit) q_v += exp2(float(q_bt));
        }}
        q_o[q_c] = q_v;
    }}
    return vec4(q_o[0], q_o[1], q_o[2], q_o[3]);
}}
"""


PT_DRAW = r"""
vec4 pt_shape(int q_ty, vec2 q_l, float q_r, float q_rnd, vec3 q_c, float q_aa) {
    float q_d = length(q_l) / q_r;
    if (q_ty == 0 || q_ty == 7) {
        float q_m = q_ty == 0 ? q_d : max(abs(q_l.x), abs(q_l.y)) / q_r;
        float q_fe = max(clamp(sphereFeather * 0.01, 0.0, 1.0), q_aa / q_r);
        float q_a = clamp((1.0 - q_m) / q_fe, 0.0, 1.0);
        return vec4(q_c, 1.0) * (q_a * q_a * (3.0 - 2.0 * q_a));
    }
    if (q_ty == 1) {
        float q_a = exp(-q_d * q_d * 7.0) + 0.3 * exp(-q_d * 2.6);
        return vec4(q_c, 1.0) * (min(q_a, 1.0) * (1.0 - smoothstep(1.6, 2.2, q_d)));
    }
    if (q_ty == 2) {
        float q_w = max(0.05 * q_r, q_aa * 0.7);
        vec2 q_e = abs(q_l) / q_r; vec2 q_dg = abs(vec2(q_l.x + q_l.y, q_l.x - q_l.y)) * 0.70710678 / q_r;
        float q_ry = exp(-abs(q_l.y) / q_w) * pow(max(1.0 - q_e.x * 0.45, 0.0), 2.0)
                   + exp(-abs(q_l.x) / q_w) * pow(max(1.0 - q_e.y * 0.45, 0.0), 2.0);
        float q_rd = (exp(-q_dg.y * q_r / q_w) * pow(max(1.0 - q_dg.x * 0.9, 0.0), 2.0)
                    + exp(-q_dg.x * q_r / q_w) * pow(max(1.0 - q_dg.y * 0.9, 0.0), 2.0)) * 0.4;
        float q_a = min(exp(-q_d * q_d * 10.0) + q_ry + q_rd, 1.0);
        return vec4(q_c, 1.0) * q_a;
    }
    if (q_ty == 3) {
        float q_a = pow(max(1.0 - q_d * q_d, 0.0), 2.0);
        q_a *= 0.75 + 0.25 * q_noise(vec3(q_l / q_r * 2.2, q_rnd * 40.0));
        return vec4(q_c, 1.0) * clamp(q_a, 0.0, 1.0);
    }
    if (q_ty == 4) {
        int q_n = clamp(int(streakCount + 0.5), 1, 8);
        float q_rs = max(q_r * streakSize * 0.02, q_aa * 0.6); float q_a = 0.0;
        for (int q_k = 0; q_k < 8; ++q_k) {
            if (q_k >= q_n) break;
            vec3 q_h = q_hash3(vec3(floor(q_rnd * 65536.0), float(q_k) + streakSeed * 13.0, 5.0));
            vec2 q_o = (q_h.xy * 2.0 - 1.0) * q_r * vec2(0.85, 0.35);
            float q_e = length(q_l - q_o) / q_rs;
            q_a = max(q_a, clamp((1.0 - q_e) * q_rs / max(q_aa, 1e-3), 0.0, 1.0) * (0.55 + 0.45 * q_h.z));
        }
        return vec4(q_c, 1.0) * q_a;
    }
    // sprites: the whole sprite layer mapped onto the particle square
    vec2 q_su = q_l / (2.0 * q_r) + 0.5;
    if (any(lessThan(q_su, vec2(0.0))) || any(greaterThan(q_su, vec2(1.0))) || !spriteLayer_connected) {
        if (spriteLayer_connected) return vec4(0.0);
        float q_a = clamp((1.0 - q_d) * q_r / max(q_aa, 1e-3), 0.0, 1.0);
        return vec4(q_c, 1.0) * q_a;
    }
    vec4 q_s = texture(spriteLayer, q_su);
    if (q_ty == 6) return vec4(q_c * gx_l(aurea_unpremultiply(q_s).rgb), 1.0) * q_s.a;
    return q_s;
}
void pt_blend(inout vec4 q_acc, vec4 q_c, int q_m) {
    if (q_m == 0) { q_acc += q_c * (1.0 - q_acc.a); return; }
    float q_a = q_acc.a + q_c.a * (1.0 - q_acc.a);
    if (q_m == 1) q_acc.rgb += q_c.rgb;
    else if (q_m == 2) q_acc.rgb = q_acc.rgb + q_c.rgb - q_acc.rgb * clamp(q_c.rgb, 0.0, 1.0);
    else q_acc.rgb = max(q_acc.rgb, q_c.rgb);
    q_acc.a = q_m == 3 ? max(q_acc.a, q_c.a) : q_a;
}
// weighted blended order-independent accumulation for Normal mode (nearer particles weigh more)
vec3 pt_oc = vec3(0.0); float pt_oa = 0.0; float pt_rv = 1.0;
void pt_put(inout vec4 q_acc, vec4 q_c, int q_m, float q_w, bool q_oit) {
    if (q_m == 0 && q_oit) {
        pt_oc += q_c.rgb * q_w; pt_oa += q_c.a * q_w; pt_rv *= 1.0 - clamp(q_c.a, 0.0, 1.0);
        return;
    }
    pt_blend(q_acc, q_c, q_m);
}
float pt_seg(vec2 q_p, vec2 q_a, vec2 q_b, out float q_h) {
    vec2 q_e = q_b - q_a; float q_l2 = dot(q_e, q_e);
    q_h = q_l2 > 1e-12 ? clamp(dot(q_p - q_a, q_e) / q_l2, 0.0, 1.0) : 0.0;
    return length(q_p - q_a - q_e * q_h);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    float q_lx = aurea.layer.x;
    vec2 q_px = pt_mirror(gx_px(uv));
    vec2 q_tuv = aurea_uv_from_layer(q_px / aurea.layer.xy);
    float q_aa = 1.0 / max(aurea.layer.z, 1e-3);
    ivec2 q_ps = textureSize(pp, 0); pt_setc(q_ps);
    ivec2 q_ts = textureSize(tm0, 0);
    ivec2 q_tc = clamp(ivec2(q_tuv * vec2(q_ts)), ivec2(0), q_ts - 1);
    int q_ms[24];
    vec4 q_m = texelFetch(tm0, q_tc, 0);
    q_ms[0] = int(q_m.x + 0.5); q_ms[1] = int(q_m.y + 0.5); q_ms[2] = int(q_m.z + 0.5); q_ms[3] = int(q_m.w + 0.5);
    q_m = texelFetch(tm1, q_tc, 0);
    q_ms[4] = int(q_m.x + 0.5); q_ms[5] = int(q_m.y + 0.5); q_ms[6] = int(q_m.z + 0.5); q_ms[7] = int(q_m.w + 0.5);
    q_m = texelFetch(tm2, q_tc, 0);
    q_ms[8] = int(q_m.x + 0.5); q_ms[9] = int(q_m.y + 0.5); q_ms[10] = int(q_m.z + 0.5); q_ms[11] = int(q_m.w + 0.5);
    q_m = texelFetch(tm3, q_tc, 0);
    q_ms[12] = int(q_m.x + 0.5); q_ms[13] = int(q_m.y + 0.5); q_ms[14] = int(q_m.z + 0.5); q_ms[15] = int(q_m.w + 0.5);
    q_m = texelFetch(tm4, q_tc, 0);
    q_ms[16] = int(q_m.x + 0.5); q_ms[17] = int(q_m.y + 0.5); q_ms[18] = int(q_m.z + 0.5); q_ms[19] = int(q_m.w + 0.5);
    q_m = texelFetch(tm5, q_tc, 0);
    q_ms[20] = int(q_m.x + 0.5); q_ms[21] = int(q_m.y + 0.5); q_ms[22] = int(q_m.z + 0.5); q_ms[23] = int(q_m.w + 0.5);
    int q_n = pt_ncap(q_ps); int q_ng = (q_n + 63) / 64;
    int q_ty = int(ptype + 0.5); int q_bm = int(transferMode + 0.5);
    int q_gm = int(glowMode + 0.5); q_gm = q_gm == 0 ? 0 : (q_gm == 1 ? 1 : 2);
    bool q_tr = pt_trail_on(); bool q_disc = pt_disc_on(); bool q_glow = glowOn > 0.5;
    bool q_mb = mbOn > 0.5; bool q_oit = int(depthSort + 0.5) == 0;
    float q_tw = pt_trail_w(); float q_top = pt_trail_op(); float q_tt = pt_trail_taper();
    float q_ext = q_ty == 1 || q_ty == 2 ? 2.2 : 1.0;
    // directional light for sphere shading (layer y points down)
    bool q_sh = shadeOn > 0.5 && (q_ty == 0 || q_ty == 3 || q_ty == 7);
    vec3 q_L = vec3(cos(lightEl) * cos(lightAz), -cos(lightEl) * sin(lightAz), sin(lightEl));
    float q_shn = max(shShine, 1.0);
    vec2 q_pl = q_px / q_lx;
    vec4 q_acc = vec4(0.0);
    for (int q_g = 0; q_g < 256; ++q_g) {
        if (q_g >= q_ng) break;
        int q_w = q_g / 11;
        if (((q_ms[q_w] >> (q_g - q_w * 11)) & 1) == 0) continue;
        for (int q_j = 0; q_j < 64; ++q_j) {
            int q_i = q_g * 64 + q_j;
            if (q_i >= q_n) break;
            vec4 q_bx = texelFetch(pp, pt_tx(q_i, 6), 0);
            if (any(lessThan(q_pl, q_bx.xy)) || any(greaterThan(q_pl, q_bx.zw))) continue;
            vec4 q_f1 = texelFetch(pp, pt_tx(q_i, 1), 0);
            if (q_f1.y <= 0.0) continue;
            vec4 q_f3 = texelFetch(pp, pt_tx(q_i, 3), 0);
            vec2 q_p = pt_dec(texelFetch(pp, pt_tx(q_i, 0), 0)) * q_lx;
            vec2 q_pb = q_mb ? pt_dec(texelFetch(pp, pt_tx(q_i, 4), 0)) * q_lx : q_p;
            float q_r = q_f1.x * q_lx;
            vec4 q_f2 = q_tr ? texelFetch(pp, pt_tx(q_i, 2), 0) * q_lx : vec4(0.0);
            float q_wt = q_oit ? texelFetch(pp, pt_tx(q_i, 5), 0).y : 1.0;
            vec3 q_c = q_f3.rgb; float q_o = q_f1.y;
            if (q_tr) {
                float q_h0; float q_h1;
                float q_d0 = pt_seg(q_px, q_p, q_f2.xy, q_h0);
                float q_d1 = pt_seg(q_px, q_f2.xy, q_f2.zw, q_h1);
                float q_h = q_d0 <= q_d1 ? q_h0 * 0.5 : 0.5 + q_h1 * 0.5;
                float q_d = min(q_d0, q_d1);
                float q_wr = max(q_r * q_tw * (1.0 - q_tt * q_h), q_aa * 0.5);
                float q_cv = clamp((q_wr - q_d) / max(q_aa, q_wr * 0.35) + 0.5, 0.0, 1.0);
                float q_fo = q_top * pt_trail_fade(q_h);
                if (q_cv > 0.0 && q_fo > 0.0)
                    pt_put(q_acc, vec4(pt_trail_col(q_c), 1.0) * (q_cv * q_fo * q_o), q_bm, q_wt, q_oit);
            }
            if (q_disc) {
                // motion blur: the disc swept over the shutter interval, sampled at the closest point of its path;
                // coverage is spread over the swept area (pi r^2 + 2 r L) so the energy stays constant
                vec2 q_cc = q_p; float q_ml = 0.0;
                if (q_mb) {
                    float q_hb; pt_seg(q_px, q_pb, q_p, q_hb);
                    q_cc = mix(q_pb, q_p, q_hb); q_ml = length(q_p - q_pb);
                }
                vec2 q_dl = q_px - q_cc;
                float q_dd = length(q_dl);
                if (q_glow) {
                    float q_gr = max(q_r * glowSize * 0.01, 1e-3);
                    float q_gd = q_dd / q_gr;
                    float q_gf = max(glowFeather * 0.01, 0.02);
                    float q_ga = 1.0 - smoothstep(1.0 - q_gf, 1.0, q_gd); q_ga *= q_ga;
                    q_ga *= 3.14159265 * q_gr / (3.14159265 * q_gr + 2.0 * q_ml);
                    if (q_ga > 0.0) pt_put(q_acc, vec4(q_c, 1.0) * (q_ga * glowOpacity * 0.01 * q_o), q_gm, q_wt, q_oit);
                }
                if (q_dd < q_r * q_ext + q_aa) {
                    float q_cs = cos(q_f1.z); float q_sn = sin(q_f1.z);
                    vec2 q_l = vec2(q_cs * q_dl.x + q_sn * q_dl.y, -q_sn * q_dl.x + q_cs * q_dl.y);
                    vec3 q_sc = q_c;
                    if (q_sh) {
                        vec2 q_n2 = q_dl / q_r; float q_d2 = min(dot(q_n2, q_n2), 1.0);
                        vec3 q_nn = q_ty == 7 ? vec3(0.0, 0.0, 1.0) : vec3(q_n2, sqrt(1.0 - q_d2));
                        if (q_ty == 3) q_nn = normalize(mix(vec3(0.0, 0.0, 1.0), q_nn, 0.6));
                        float q_df = max(dot(q_nn, q_L), 0.0);
                        float q_sp = pow(max(dot(reflect(-q_L, q_nn), vec3(0.0, 0.0, 1.0)), 0.0), q_shn);
                        q_sc = q_c * (shAmbient * 0.01 + shDiffuse * 0.01 * q_df) + shSpecColor.rgb * (shSpec * 0.01 * q_sp);
                    }
                    vec4 q_s = pt_shape(q_ty, q_l, q_r, q_f1.w, q_sc, q_aa);
                    float q_fm = 3.14159265 * q_r / (3.14159265 * q_r + 2.0 * q_ml);
                    pt_put(q_acc, q_s * (q_o * q_fm), q_bm, q_wt, q_oit);
                }
            }
            if (q_bm == 0 && (q_oit ? pt_rv < 0.002 : q_acc.a > 0.996)) break;
        }
        if (q_bm == 0 && (q_oit ? pt_rv < 0.002 : q_acc.a > 0.996)) break;
    }
    vec4 q_res = q_acc;
    if (q_oit && pt_oa > 0.0) {
        float q_cov = 1.0 - pt_rv;
        vec3 q_nc = pt_oc / max(pt_oa, 1e-6) * q_cov;
        q_res = vec4(q_nc + q_acc.rgb, 1.0 - (1.0 - q_cov) * (1.0 - clamp(q_acc.a, 0.0, 1.0)));
    }
    vec4 q_pt = q_res * opacity * 0.01;
    float q_pa = clamp(q_pt.a, 0.0, 1.0);
    int q_cp = int(composite + 0.5);
    if (q_cp == 1) return vec4(q_pt.rgb, q_pa);
    if (q_cp == 2) return q_src + q_pt * (1.0 - q_src.a);
    if (q_cp == 3) return vec4(q_src.rgb + q_pt.rgb, max(q_src.a, q_pa));
    return q_pt + q_src * (1.0 - q_pa);
}
"""


def draw_params(default_type=0, size=2.0, extra_types=True):
    return [E("ptype", "Particle Type", PTYPES, default_type),
            F("sphereFeather", "Sphere Feather", 50, 0, 100),
            LI("spriteLayer", "Sprite Layer"),
            vis(I("streakCount", "Number of Streaks", 7, 1, 8), "ptype", 4),
            vis(F("streakSize", "Streak Size", 15, 1, 100), "ptype", 4),
            vis(I("streakSeed", "Streaklet Random Seed", 1, 0, 9999), "ptype", 4),
            B("glowOn", "Glow", False),
            vis(F("glowSize", "Glow Size", 300, 100, 1000), "glowOn", True),
            vis(F("glowOpacity", "Glow Opacity", 25, 0, 100), "glowOn", True),
            vis(F("glowFeather", "Glow Feather", 100, 0, 100), "glowOn", True),
            vis(E("glowMode", "Glow Transfer Mode", ["Normal", "Add", "Screen"], 1), "glowOn", True),
            E("transferMode", "Particle Transfer Mode", ["Normal", "Add", "Screen", "Lighten"], 0),
            E("depthSort", "Normal Mode Ordering", ["Depth Weighted (nearer on top)", "Emission Order"], 0),
            F("depthSharp", "Depth Weight Sharpness", 6, 0, 16),
            # shading
            B("shadeOn", "Shading (Sphere, Cloudlet, Square)", False)] + visall(
        [A("lightAz", "Light Direction", 135, -360, 360), A("lightEl", "Light Elevation", 40, 0, 90),
         F("shAmbient", "Ambient", 25, 0, 200), F("shDiffuse", "Diffuse", 90, 0, 200),
         F("shSpec", "Specular", 45, 0, 300), F("shShine", "Shininess", 24, 1, 256),
         C("shSpecColor", "Specular Color", "#FFFFFF")], "shadeOn", True)


def cam_params():
    return [A("worldRotX", "World X Rotation", 0, -3600, 3600), A("worldRotY", "World Y Rotation", 0, -3600, 3600),
            A("worldRotZ", "World Z Rotation", 0, -3600, 3600),
            F("worldOffX", "World X Offset", 0, -20000, 20000), F("worldOffY", "World Y Offset", 0, -20000, 20000),
            F("worldOffZ", "World Z Offset", 0, -20000, 20000),
            F("camZoom", "Camera Zoom", 2666.7, 50, 20000),
            B("dofOn", "Depth of Field", False),
            vis(F("focusDist", "Focus Distance", 2666.7, 1, 50000), "dofOn", True),
            vis(F("aperture", "Aperture", 25, 0, 500), "dofOn", True),
            F("nearVanish", "Near Vanish", 10, 1, 10000), F("nearFade", "Near Start Fade", 200, 1, 10000),
            F("farFade", "Far Start Fade", 10000, 1, 100000), F("farVanish", "Far Vanish", 15000, 1, 100000)]


def mb_params():
    return [B("mbOn", "Motion Blur", False),
            vis(F("mbShutter", "Shutter Angle", 180, 0, 720), "mbOn", True),
            vis(F("mbPhase", "Shutter Phase", -90, -720, 720), "mbOn", True)]


def sph_params():
    return [B("sphOn", "Spherical Field", False)] + visall(
        [F("sphStrength", "Field Strength", 100, 0, 100), PT("sphPos", "Field Position", (0.5, 0.5)),
         F("sphZ", "Field Z", 0, -10000, 10000), F("sphRadius", "Field Radius", 200, 0, 10000),
         F("sphFeather", "Field Feather", 50, 0, 100)], "sphOn", True)


def render_params(default_comp=0):
    return mb_params() + [F("opacity", "Master Opacity", 100, 0, 100),
                          E("composite", "Composite", ["Over Original", "Particles Only", "Under Original",
                                                       "Add to Original"], default_comp)]


def pipeline(hooks):
    """hooks: effect GLSL with pt_count / pt_gen / trail hooks. Returns the pass list."""
    g = GL()
    base = PT_CORE + hooks + PT_POST
    g.add(base + PT_PROJ, "pp", 1.0)
    g.add(base + PT_GB, "gb", 0.25, ["pp"])
    for k in range(6):
        g.add(base + _tile(44 * k, 4, True), f"cm{k}", 0.125, ["pp", "gb"])
    for k in range(6):
        g.add(base + _tile(44 * k, 4, False).replace("cmk", f"cm{k}"), f"tm{k}", 0.125, ["pp", "gb", f"cm{k}"])
    return g.final(base + PT_DRAW, ["pp"] + [f"tm{k}" for k in range(6)])


# ======================================================================== Particular
PA_HOOKS = r"""
float pa_rate() { return max(partPerSec, 0.0); }
int pt_count() {
    if (int(emitterBehavior + 0.5) == 1) return clamp(int(pa_rate() + 0.5), 0, PT_MAX);
    return clamp(int(ceil(pa_rate() * max(life, 0.01))) + 1, 1, PT_MAX);
}
bool pt_trail_on() { return auxOn > 0.5; }
bool pt_disc_on() { return true; }
float pt_trail_w() { return auxSize * 0.01; }
float pt_trail_op() { return auxOpacity * 0.01; }
float pt_trail_taper() { return auxTaper * 0.01; }
float pt_trail_fade(float q_h) { return pow(max(1.0 - q_h, 0.0), max(auxFade, 0.01)); }
vec3 pt_trail_col(vec3 q_c) { return mix(auxColor.rgb, q_c, auxColorFromMain * 0.01); }
bool pt_orient() { return orientMotion > 0.5; }
vec2 pt_mirror(vec2 q_p) { return q_p; }
float pa_sol(float q_t) {
    int q_m = int(sizeOverLife + 0.5);
    if (q_m == 1) return q_t;
    if (q_m == 2) return 1.0 - q_t;
    if (q_m == 3) return sin(3.14159265 * clamp(q_t, 0.0, 1.0));
    if (q_m == 4) return max(sizeCurve(clamp(q_t, 0.0, 1.0)), 0.0);
    return 1.0;
}
float pa_ool(float q_t) {
    int q_m = int(opacityOverLife + 0.5);
    if (q_m == 1) return smoothstep(0.0, 0.25, q_t);
    if (q_m == 2) return 1.0 - smoothstep(0.35, 1.0, q_t);
    if (q_m == 3) return smoothstep(0.0, 0.15, q_t) * (1.0 - smoothstep(0.6, 1.0, q_t));
    if (q_m == 4) return clamp(opacityCurve(clamp(q_t, 0.0, 1.0)), 0.0, 1.0);
    return 1.0;
}
// gravity, wind and air resistance in closed form from a state (position, velocity); also returns the velocity.
// Without air resistance the wind is folded into the starting velocity by the caller.
vec3 pa_base(vec3 q_p0, vec3 q_v, float q_t, out vec3 q_vel) {
    float q_k = pt_k();
    vec3 q_w = vec3(windX, windY, windZ) * q_k; vec3 q_g = vec3(0.0, gravity * q_k, 0.0);
    float q_c = max(airRes, 0.0);
    if (q_c < 1e-3) { q_vel = q_v + q_g * q_t; return q_p0 + q_v * q_t + 0.5 * q_g * q_t * q_t; }
    float q_x = exp(-q_c * q_t);
    vec3 q_vt = q_w + q_g / q_c;
    q_vel = q_vt + (q_v - q_vt) * q_x;
    return q_p0 + q_vt * q_t + (q_v - q_vt) * (1.0 - q_x) / q_c;
}
float pa_dead = 0.0; float pa_stuck = 0.0;
// floor collisions: first contact found by marching then bisection, velocity reflected with restitution and
// friction, up to 8 bounces; after that the particle rests on the floor
vec3 pa_floor(vec3 q_p0, vec3 q_v, float q_t, float q_rb) {
    vec3 q_vel;
    int q_fm = int(floorMode + 0.5);
    float q_fy = floorY * pt_k();
    if (q_fm == 0 || q_p0.y > q_fy) return pa_base(q_p0, q_v, q_t, q_vel);
    vec3 q_sp = q_p0; vec3 q_sv = q_v; float q_rem = q_t;
    float q_fr = clamp(floorFriction * 0.01, 0.0, 1.0);
    for (int q_b = 0; q_b < 8; ++q_b) {
        float q_ta = 0.0; float q_th = -1.0;
        for (int q_s = 1; q_s <= 10; ++q_s) {
            float q_tb = q_rem * float(q_s) * 0.1;
            if (pa_base(q_sp, q_sv, q_tb, q_vel).y >= q_fy) { q_th = q_tb; break; }
            q_ta = q_tb;
        }
        if (q_th < 0.0) return pa_base(q_sp, q_sv, q_rem, q_vel);
        for (int q_s = 0; q_s < 10; ++q_s) {
            float q_tm = (q_ta + q_th) * 0.5;
            if (pa_base(q_sp, q_sv, q_tm, q_vel).y >= q_fy) q_th = q_tm; else q_ta = q_tm;
        }
        vec3 q_hp = pa_base(q_sp, q_sv, q_th, q_vel); q_hp.y = q_fy;
        if (q_fm == 3) { pa_dead = 1.0; return q_hp; }
        if (q_fm == 2) { pa_stuck = 1.0; return q_hp; }
        q_sv = vec3(q_vel.x * (1.0 - q_fr), -abs(q_vel.y) * q_rb, q_vel.z * (1.0 - q_fr));
        q_sp = q_hp - vec3(0.0, 1e-3, 0.0);
        q_rem -= q_th;
        if (q_rem <= 1e-5) return q_sp;
    }
    vec3 q_e = pa_base(q_sp, q_sv, q_rem, q_vel); q_e.y = min(q_e.y, q_fy);
    return q_e;
}
vec3 pa_turb(vec3 q_p, float q_tn) {
    float q_k = pt_k();
    vec3 q_np = q_p * turbScale * 0.0005 / max(q_k, 1e-3) + vec3(0.0, 0.0, turbEvoOffset * 0.01 + q_tn * turbEvoSpeed * 0.01);
    int q_o = clamp(int(turbComplexity + 0.5), 1, 6);
    return vec3(q_fbm(q_np, q_o, turbOctMult, turbOctScale), q_fbm(q_np + vec3(31.4, -17.2, 5.3), q_o, turbOctMult, turbOctScale),
                q_fbm(q_np + vec3(-9.1, 47.7, 12.9), q_o, turbOctMult, turbOctScale));
}
// analytic motion: emission velocity, gravity, air resistance towards the wind, floor, spin, turbulence, field
vec3 pa_pos(vec3 q_p0, vec3 q_v0, float q_age, float q_ph, float q_tb, float q_rb) {
    float q_k = pt_k(); float q_t = q_age * physicsTime;
    vec3 q_v = airRes < 1e-3 ? q_v0 + vec3(windX, windY, windZ) * q_k : q_v0;
    pa_stuck = 0.0;
    vec3 q_p = pa_floor(q_p0, q_v, q_t, q_rb);
    if (pa_stuck < 0.5) {
        if (spinAmp > 0.0) {
            float q_a = spinFreq * 6.2831853 * q_t + q_ph * 6.2831853;
            q_p += vec3(cos(q_a), sin(q_a), cos(q_a * 0.7 + 1.3) * 0.5) * spinAmp * q_k * min(q_t * 2.0, 1.0);
        }
        if (turbAffectPos != 0.0) {
            float q_fi = turbFadeIn > 0.0 ? clamp(q_t / turbFadeIn, 0.0, 1.0) : 1.0;
            q_p += pa_turb(q_p, q_tb + q_age) * turbAffectPos * q_k * q_t * q_fi;
        }
    }
    int q_fm = int(floorMode + 0.5);
    if ((q_fm == 1 || q_fm == 2) && q_p0.y <= floorY * q_k) q_p.y = min(q_p.y, floorY * q_k);
    return pt_sphere_field(q_p);
}
vec4 pa_lsamp(vec2 q_u) {
    return emitLayer_connected ? texture(emitLayer, q_u) : texture(aurea_source, aurea_uv_from_layer(q_u));
}
float pa_lval(vec4 q_s) {
    int q_m = int(layerSample + 0.5);
    return q_m == 0 ? q_s.a : gx_l(aurea_unpremultiply(q_s).rgb) * q_s.a;
}
bool pt_gen(int q_i, out PtP q) {
    q.p = vec3(0.0); q.pv = q.p; q.pm = q.p; q.pt = q.p; q.pb = q.p; q.sz = 0.0; q.op = 0.0; q.col = vec3(1.0); q.rot = 0.0; q.rnd = 0.0;
    int q_N = pt_count();
    float q_pre = preRun * 0.01 * max(life, 0.01);
    float q_t = aurea.time.x - emitStart + q_pre;
    float q_birth = 0.0; int q_cyc = 0;
    if (int(emitterBehavior + 0.5) == 1) {
        if (q_t < 0.0) return false;
    } else {
        float q_R = min(max(pa_rate(), 1e-3), float(q_N) / max(life, 0.01));
        q_cyc = int(floor((q_t * q_R - float(q_i)) / float(q_N)));
        q_birth = (float(q_cyc) * float(q_N) + float(q_i)) / q_R;
        if (q_birth < 0.0 || q_t < q_birth) return false;
        if (emitStop > 0.0 && q_birth - q_pre + emitStart > emitStop) return false;
    }
    int q_sd = int(seed + 0.5) * 7919 + q_cyc * 131 + 17;
    vec3 q_r0 = pt_rnd3(q_i, q_sd, 1.0); vec3 q_r1 = pt_rnd3(q_i, q_sd, 2.0);
    vec3 q_r2 = pt_rnd3(q_i, q_sd, 3.0); vec3 q_r3 = pt_rnd3(q_i, q_sd, 4.0);
    float q_life = max(life, 0.01) * (1.0 - lifeRandom * 0.01 * q_r0.x);
    float q_age = q_t - q_birth;
    if (q_age > q_life) return false;
    float q_k = pt_k();
    vec3 q_e = vec3(aurea_layer_uv(emitPos) * aurea.layer.xy, emitZ * q_k);
    vec3 q_sz = vec3(emitSizeX, emitSizeY, emitSizeZ) * q_k;
    mat3 q_er = pt_rot(vec3(emitRotX, emitRotY, emitRotZ));
    int q_et = int(emitterType + 0.5);
    vec3 q_off = vec3(0.0);
    vec4 q_ls = vec4(0.0); bool q_lc = false;
    if (q_et == 1) q_off = q_er * ((q_r1 - 0.5) * q_sz);
    else if (q_et == 2) q_off = q_er * (pt_sph(q_r1.xy) * pow(q_r1.z, 1.0 / 3.0) * q_sz * 0.5);
    else if (q_et == 3) {
        int q_gx = max(int(gridX + 0.5), 1); int q_gy = max(int(gridY + 0.5), 1); int q_gz = max(int(gridZ + 0.5), 1);
        int q_m = q_i - (q_i / (q_gx * q_gy * q_gz)) * (q_gx * q_gy * q_gz);
        int q_iz = q_m / (q_gx * q_gy); int q_iy = (q_m - q_iz * q_gx * q_gy) / q_gx; int q_ix = q_m - q_iz * q_gx * q_gy - q_iy * q_gx;
        vec3 q_f = vec3(q_gx > 1 ? float(q_ix) / float(q_gx - 1) : 0.5, q_gy > 1 ? float(q_iy) / float(q_gy - 1) : 0.5,
                        q_gz > 1 ? float(q_iz) / float(q_gz - 1) : 0.5);
        q_off = q_er * ((q_f - 0.5) * q_sz);
    } else if (q_et == 4 || q_et == 5) {
        vec2 q_u = vec2(-1.0);
        if (q_et == 4) {
            for (int q_k2 = 0; q_k2 < 12; ++q_k2) {
                vec2 q_c = pt_rnd3(q_i, q_sd + q_k2 * 977, 6.0).xy;
                vec4 q_s = pa_lsamp(q_c);
                if (pa_lval(q_s) > layerThreshold * 0.01) { q_u = q_c; q_ls = q_s; break; }
            }
        } else {
            int q_gx = max(int(gridX + 0.5), 1); int q_gy = max(int(gridY + 0.5), 1);
            int q_m = q_i - (q_i / (q_gx * q_gy)) * (q_gx * q_gy);
            int q_iy = q_m / q_gx; int q_ix = q_m - q_iy * q_gx;
            vec2 q_c = (vec2(float(q_ix), float(q_iy)) + 0.5) / vec2(float(q_gx), float(q_gy));
            vec4 q_s = pa_lsamp(q_c);
            if (pa_lval(q_s) > layerThreshold * 0.01) { q_u = q_c; q_ls = q_s; }
        }
        if (q_u.x < 0.0) return false;
        q_lc = true;
        q_e = vec3(q_u * aurea.layer.xy, emitZ * q_k);
    }
    vec3 q_p0 = q_e + q_off;
    vec3 q_fw = q_er * vec3(0.0, -1.0, 0.0);
    int q_dm = int(dirMode + 0.5);
    float q_spr = clamp(dirSpread * 0.01, 0.0, 1.0);
    vec3 q_u3 = pt_sph(q_r2.xy); vec3 q_dir;
    if (q_dm == 0) q_dir = q_u3;
    else if (q_dm == 1 || q_dm == 2) {
        q_dir = pt_cone(q_fw, q_spr * 3.14159265, q_r2.xy);
        if (q_dm == 2 && q_r2.z > 0.5) q_dir = -q_dir;
    } else if (q_dm == 3) {
        float q_a = q_r2.x * 6.2831853;
        vec3 q_d = q_er * vec3(cos(q_a), 0.0, sin(q_a));
        q_dir = normalize(q_d + q_fw * (q_r2.y * 2.0 - 1.0) * q_spr);
    } else {
        vec3 q_o = length(q_off) > 1e-3 ? normalize(q_off) : q_u3;
        q_dir = normalize(mix(q_o, q_u3, q_spr * 0.5));
    }
    float q_rr = mix(q_r3.x, (q_r3.x + q_r3.y + q_r3.z) / 3.0, clamp(velDistrib, 0.0, 1.0)) * 2.0 - 1.0;
    vec3 q_v0 = q_dir * velocity * q_k * max(1.0 + velRandom * 0.01 * q_rr, 0.0);
    float q_tb = aurea.time.x - q_age;
    float q_rb = bounce * 0.01 * max(1.0 - bounceRandom * 0.01 * q_r2.z, 0.0);
    pa_dead = 0.0;
    q.p = pa_pos(q_p0, q_v0, q_age, q_r1.x, q_tb, q_rb);
    if (pa_dead > 0.5) return false;
    q.pv = q.p; q.pm = q.p; q.pt = q.p; q.pb = q.p;
    if (pt_need(1) && pt_orient()) q.pv = pa_pos(q_p0, q_v0, max(q_age - 0.04, 0.0), q_r1.x, q_tb, q_rb);
    if (pt_need(2) && auxOn > 0.5) {
        q.pm = pa_pos(q_p0, q_v0, max(q_age - auxLife * 0.5, 0.0), q_r1.x, q_tb, q_rb);
        q.pt = pa_pos(q_p0, q_v0, max(q_age - auxLife, 0.0), q_r1.x, q_tb, q_rb);
    }
    if (mbOn > 0.5 && (pt_need(0) || pt_need(4))) {
        vec2 q_sh = pt_shutter();
        if (pt_need(0)) q.p = pa_pos(q_p0, q_v0, clamp(q_age + q_sh.y, 0.0, q_life), q_r1.x, q_tb, q_rb);
        if (pt_need(4)) q.pb = pa_pos(q_p0, q_v0, clamp(q_age + q_sh.x, 0.0, q_life), q_r1.x, q_tb, q_rb);
    }
    float q_lt = q_age / q_life;
    float q_s = size * max(1.0 - sizeRandom * 0.01 * q_r0.y, 0.0) * pa_sol(q_lt);
    if (turbAffectSize != 0.0) q_s *= max(1.0 + turbAffectSize * 0.01 * pa_turb(q.p, aurea.time.x).x * 2.0, 0.0);
    q.sz = q_s;
    q.op = opacity_p * 0.01 * max(1.0 - opacityRandom * 0.01 * q_r0.z, 0.0) * pa_ool(q_lt);
    if (flicker > 0.0) {
        float q_fl = q_hash3(vec3(float(q_i), floor(aurea.time.x * max(flickerRate, 0.1)), float(q_sd) * 0.013)).x;
        q.op *= 1.0 - flicker * 0.01 * q_fl;
    }
    int q_cm = int(setColor + 0.5);
    vec3 q_col = color.rgb;
    if (q_cm == 1) q_col = colorGrad(clamp(q_lt, 0.0, 1.0)).rgb;
    else if (q_cm == 2) q_col = colorGrad(q_r3.z).rgb;
    else if (q_cm == 3) q_col = colorGrad(clamp(q.p.x / aurea.layer.x, 0.0, 1.0)).rgb;
    else if (q_cm == 4) q_col = colorGrad(clamp(q.p.y / aurea.layer.y, 0.0, 1.0)).rgb;
    if (q_lc && int(layerRGB + 0.5) == 1) q_col = aurea_unpremultiply(q_ls).rgb;
    if (colorRandom > 0.0) q_col = gx_hrot(q_col, (q_r3.y - 0.5) * colorRandom * 0.01);
    q.col = q_col;
    q.rot = rotZ + (q_r1.y * 2.0 - 1.0) * randomRot * 0.01 * 3.14159265
          + radians(rotSpeed + rotSpeedRandom * (q_r1.z * 2.0 - 1.0)) * q_age;
    q.rnd = q_r3.x;
    return true;
}
"""


def particular():
    p = [E("emitterBehavior", "Emitter Behavior", ["Continuous", "Explode"], 0),
         F("partPerSec", "Particles/sec", 100, 0, 20000),
         E("emitterType", "Emitter Type", ["Point", "Box", "Sphere", "Grid", "Layer", "Layer Grid"], 0),
         PT("emitPos", "Position", (0.5, 0.5)), F("emitZ", "Position Z", 0, -20000, 20000),
         E("dirMode", "Direction", ["Uniform", "Directional", "Bi-Directional", "Disc", "Outwards"], 0),
         F("dirSpread", "Direction Spread", 20, 0, 100),
         A("emitRotX", "X Rotation", 0, -3600, 3600), A("emitRotY", "Y Rotation", 0, -3600, 3600),
         A("emitRotZ", "Z Rotation", 0, -3600, 3600),
         F("velocity", "Velocity", 100, 0, 10000), F("velRandom", "Velocity Random", 20, 0, 100),
         F("velDistrib", "Velocity Distribution", 0.5, 0, 1),
         F("emitSizeX", "Emitter Size X", 50, 0, 20000), F("emitSizeY", "Emitter Size Y", 50, 0, 20000),
         F("emitSizeZ", "Emitter Size Z", 50, 0, 20000),
         I("gridX", "Particles in X", 5, 1, 64), I("gridY", "Particles in Y", 5, 1, 64), I("gridZ", "Particles in Z", 1, 1, 64),
         LI("emitLayer", "Emitter Layer"),
         E("layerSample", "Layer Emit From", ["Alpha", "Luminance"], 0),
         F("layerThreshold", "Layer Threshold", 50, 0, 100),
         E("layerRGB", "Layer RGB Usage", ["None", "Particle Color"], 0),
         F("emitStart", "Emission Start", 0, -1000, 10000), F("emitStop", "Emission Stop (0 = never)", 0, 0, 10000),
         F("preRun", "Pre Run", 0, 0, 100), I("seed", "Random Seed", 100000, 0, 1000000),
         # particle
         F("life", "Life [sec]", 3, 0.01, 60), F("lifeRandom", "Life Random", 0, 0, 100)]
    p += draw_params(0, 2)
    p += [F("size", "Size", 2, 0, 4000), F("sizeRandom", "Size Random", 0, 0, 100),
          E("sizeOverLife", "Size over Life", ["Constant", "Grow", "Shrink", "Grow Then Shrink", "Custom Curve"], 0),
          vis(CV("sizeCurve", "Size over Life Curve"), "sizeOverLife", 4),
          F("opacity_p", "Opacity", 100, 0, 100), F("opacityRandom", "Opacity Random", 0, 0, 100),
          F("flicker", "Opacity Flicker", 0, 0, 100), F("flickerRate", "Flicker Rate (per sec)", 12, 0.1, 120),
          E("opacityOverLife", "Opacity over Life", ["Constant", "Fade In", "Fade Out", "Fade In and Out", "Custom Curve"], 0),
          vis(CV("opacityCurve", "Opacity over Life Curve"), "opacityOverLife", 4),
          E("setColor", "Set Color", ["At Birth", "Over Life", "Random from Gradient", "Over X", "Over Y"], 0),
          C("color", "Color", "#FFFFFF"), F("colorRandom", "Color Random", 0, 0, 100),
          GR("colorGrad", "Color over Life"),
          A("rotZ", "Rotation", 0, -3600, 3600), F("randomRot", "Random Rotation", 0, 0, 100),
          F("rotSpeed", "Rotation Speed (deg/sec)", 0, -3600, 3600),
          F("rotSpeedRandom", "Rotation Speed Random", 0, 0, 3600),
          B("orientMotion", "Orient to Motion", False),
          # physics
          F("gravity", "Gravity", 0, -10000, 10000), F("physicsTime", "Physics Time Factor", 1, 0, 10),
          F("airRes", "Air Resistance", 0, 0, 20),
          E("floorMode", "Floor", ["Off", "Bounce", "Stick", "Kill"], 0),
          F("floorY", "Floor Y (px at 1920 wide)", 980, -20000, 20000)] + visall(
        [F("bounce", "Bounce (restitution %)", 55, 0, 120), F("bounceRandom", "Bounce Random", 20, 0, 100),
         F("floorFriction", "Floor Friction", 15, 0, 100)], "floorMode", 1) + [
          F("windX", "Wind X", 0, -10000, 10000), F("windY", "Wind Y", 0, -10000, 10000), F("windZ", "Wind Z", 0, -10000, 10000),
          F("spinAmp", "Spin Amplitude", 0, 0, 2000), F("spinFreq", "Spin Frequency", 1, 0, 50),
          F("turbAffectSize", "Turbulence Affect Size", 0, -100, 100),
          F("turbAffectPos", "Turbulence Affect Position", 0, -5000, 5000),
          F("turbFadeIn", "Turbulence Fade-in Time [sec]", 0, 0, 30),
          F("turbScale", "Turbulence Scale", 10, 0.1, 500), I("turbComplexity", "Turbulence Complexity", 3, 1, 6),
          F("turbOctMult", "Octave Multiplier", 0.5, 0, 1), F("turbOctScale", "Octave Scale", 1.5, 1, 4),
          F("turbEvoSpeed", "Evolution Speed", 50, 0, 1000), F("turbEvoOffset", "Evolution Offset", 0, -10000, 10000)]
    p += sph_params()
    p += [B("auxOn", "Aux Trails", False)] + visall(
        [F("auxLife", "Trail Life [sec]", 0.5, 0.01, 10), F("auxSize", "Trail Width", 100, 1, 500),
         F("auxOpacity", "Trail Opacity", 60, 0, 100), F("auxTaper", "Trail Taper", 100, 0, 100),
         F("auxFade", "Trail Fade Shape", 1, 0.05, 8),
         F("auxColorFromMain", "Trail Color From Main", 100, 0, 100), C("auxColor", "Trail Color", "#FFFFFF")],
        "auxOn", True)
    p += cam_params() + render_params(0)
    presets = [
        {"id": "sparks", "name": "Fountain Sparks", "set": {"dirMode": 1, "dirSpread": 12, "velocity": 600, "gravity": 450,
                                                            "life": 2.5, "size": 4, "partPerSec": 600, "ptype": 1,
                                                            "color": "#FFB347", "auxOn": True, "auxLife": 0.12,
                                                            "auxSize": 60, "opacityOverLife": 2, "emitPos": [0.5, 0.85]}},
        {"id": "dust", "name": "Floating Dust", "set": {"emitterType": 1, "emitSizeX": 2400, "emitSizeY": 1400,
                                                        "emitSizeZ": 1500, "velocity": 8, "partPerSec": 400, "life": 8,
                                                        "size": 3, "sizeRandom": 70, "opacityOverLife": 3,
                                                        "turbAffectPos": 25, "ptype": 3, "dofOn": True, "aperture": 60}},
        {"id": "snow", "name": "Snowfall", "set": {"emitterType": 1, "emitPos": [0.5, -0.1], "emitSizeX": 2600,
                                                   "emitSizeY": 10, "emitSizeZ": 1500, "dirMode": 1, "emitRotZ": 180,
                                                   "dirSpread": 10, "velocity": 120, "partPerSec": 500, "life": 10,
                                                   "size": 5, "sizeRandom": 60, "turbAffectPos": 30, "ptype": 3}},
        {"id": "magic", "name": "Magic Trails", "set": {"velocity": 220, "turbAffectPos": 180, "turbScale": 8, "airRes": 1.2,
                                                        "life": 2.5, "size": 3, "partPerSec": 220, "ptype": 1,
                                                        "auxOn": True, "auxLife": 0.6, "setColor": 1, "glowOn": True,
                                                        "transferMode": 1, "opacityOverLife": 2}},
        {"id": "burst", "name": "Explosion Burst", "set": {"emitterBehavior": 1, "partPerSec": 1500, "velocity": 900,
                                                           "velRandom": 60, "airRes": 2.5, "gravity": 120, "life": 2,
                                                           "lifeRandom": 50, "ptype": 4, "size": 10, "orientMotion": True,
                                                           "color": "#FFD27A", "transferMode": 1,
                                                           "opacityOverLife": 2}},
        {"id": "bokeh", "name": "Bokeh Field", "set": {"emitterType": 1, "emitSizeX": 3000, "emitSizeY": 1800,
                                                       "emitSizeZ": 4000, "velocity": 4, "partPerSec": 60, "life": 12,
                                                       "size": 18, "sizeRandom": 60, "sphereFeather": 8, "dofOn": True,
                                                       "aperture": 120, "opacityOverLife": 3, "setColor": 2,
                                                       "transferMode": 2}},
        {"id": "smoke", "name": "Rising Smoke", "set": {"dirMode": 1, "dirSpread": 15, "velocity": 140, "airRes": 0.6,
                                                        "windY": -40, "life": 5, "size": 90, "sizeOverLife": 1,
                                                        "sizeRandom": 40, "opacity_p": 25, "opacityOverLife": 3,
                                                        "ptype": 3, "turbAffectPos": 60, "partPerSec": 90,
                                                        "color": "#B8B8B8", "rotSpeed": 30, "rotSpeedRandom": 40,
                                                        "emitPos": [0.5, 0.85]}},
        {"id": "stars", "name": "Star Field Fly-through", "set": {"emitterType": 1, "emitSizeX": 6000, "emitSizeY": 4000,
                                                                  "emitSizeZ": 100, "emitZ": 9000, "dirMode": 1,
                                                                  "emitRotX": 90, "dirSpread": 0, "velocity": 3000,
                                                                  "velRandom": 0, "partPerSec": 900, "life": 3.3,
                                                                  "size": 4, "ptype": 2, "auxOn": True, "auxLife": 0.08,
                                                                  "auxSize": 40}},
        {"id": "swarm", "name": "Swarm", "set": {"emitterType": 2, "emitSizeX": 300, "emitSizeY": 300, "emitSizeZ": 300,
                                                 "velocity": 30, "spinAmp": 160, "spinFreq": 0.6, "turbAffectPos": 90,
                                                 "life": 6, "partPerSec": 300, "size": 3, "ptype": 1}},
        {"id": "bounce", "name": "Bouncing Sparks", "set": {"dirMode": 1, "dirSpread": 25, "velocity": 700, "gravity": 900,
                                                            "life": 4, "size": 5, "partPerSec": 300, "ptype": 1,
                                                            "color": "#FFC46B", "floorMode": 1, "floorY": 900,
                                                            "bounce": 55, "floorFriction": 20, "mbOn": True,
                                                            "transferMode": 1, "emitPos": [0.3, 0.55],
                                                            "emitRotZ": 40}},
        {"id": "rain", "name": "Rain Streaks", "set": {"emitterType": 1, "emitPos": [0.5, -0.15], "emitSizeX": 2800,
                                                       "emitSizeY": 10, "emitSizeZ": 2000, "dirMode": 1, "emitRotZ": 180,
                                                       "dirSpread": 1, "velocity": 1800, "velRandom": 10,
                                                       "gravity": 600, "partPerSec": 3000, "life": 1.2, "size": 3,
                                                       "mbOn": True, "mbShutter": 270, "opacity_p": 85,
                                                       "color": "#CFE3FF", "floorMode": 3, "floorY": 1080}},
        {"id": "marbles", "name": "Shaded Marbles", "set": {"emitterType": 1, "emitSizeX": 1600, "emitSizeY": 200,
                                                            "emitSizeZ": 800, "emitPos": [0.5, 0.2], "velocity": 60,
                                                            "gravity": 700, "partPerSec": 40, "life": 8, "size": 40,
                                                            "sizeRandom": 50, "sphereFeather": 4, "shadeOn": True,
                                                            "setColor": 2, "floorMode": 1, "floorY": 950,
                                                            "bounce": 70}},
        {"id": "dissolve", "name": "Layer Dissolve", "set": {"emitterType": 4, "layerRGB": 1, "velocity": 40,
                                                             "windX": 160, "airRes": 0.8, "turbAffectPos": 120,
                                                             "partPerSec": 9000, "life": 1.6, "size": 6,
                                                             "opacityOverLife": 2, "composite": 1}},
    ]
    return fx("particular", "GX Particular", "Trapcode Particular", CAT,
              "Stateless 3D particle system with up to 16384 live particles: point, box, sphere, grid and layer emitters "
              "with five direction modes and spread, closed-form physics (gravity, air resistance towards wind, spin, "
              "fractal turbulence on size and position with fade-in, spherical field), life with size / opacity over "
              "life shapes or curves, colour at birth, over life, from a gradient or by position, eight particle types "
              "including sprites, glow, trails, world transform with perspective camera, depth of field and near / far "
              "fades.", p, pipeline(PA_HOOKS), presets=presets)


# ======================================================================== Form
FO_HOOKS = r"""
int fo_nx() { return max(int(partX + 0.5), 1); }
int fo_ny() { return max(int(partY + 0.5), 1); }
int fo_nz() { return max(int(partZ + 0.5), 1); }
int pt_count() { return clamp(fo_nx() * fo_ny() * fo_nz(), 1, PT_MAX); }
bool fo_strings() { int q_b = int(baseForm + 0.5); return q_b == 1 || q_b == 3; }
bool pt_trail_on() { return fo_strings(); }
bool pt_disc_on() { return !fo_strings() || stringDots > 0.5; }
float pt_trail_w() { return stringWidth * 0.01; }
float pt_trail_op() { return 1.0; }
float pt_trail_taper() { return 0.0; }
float pt_trail_fade(float q_h) { return 1.0; }
vec3 pt_trail_col(vec3 q_c) { return q_c; }
bool pt_orient() { return false; }
vec2 pt_mirror(vec2 q_p) {
    int q_m = int(kaleido + 0.5);
    vec2 q_c = aurea_layer_uv(kaleidoCenter) * aurea.layer.xy;
    if (q_m == 1 || q_m == 3) q_p.x = q_c.x - abs(q_p.x - q_c.x);
    if (q_m == 2 || q_m == 3) q_p.y = q_c.y - abs(q_p.y - q_c.y);
    return q_p;
}
float fo_n1(vec3 q_p) {
    int q_o = clamp(int(complexity + 0.5), 1, 8);
    float q_n = q_fbm(q_p, q_o, octMult, octScale);
    if (int(fractalSum + 0.5) == 1) q_n = abs(q_n) * 2.0 - 1.0;
    float q_u = pow(clamp(q_n * 0.5 + 0.5, 0.0, 1.0), max(fGamma, 0.01));
    return clamp(q_u * 2.0 - 1.0 + addSub * 0.01, minV, maxV);
}
vec3 fo_field(vec3 q_b) {   // fractal field in [-1, 1]^3 at base position q_b (layer px)
    float q_k = pt_k();
    float q_t = pt_T;
    vec3 q_p = q_b * fScale * 0.0004 / max(q_k, 1e-3) - vec3(flowX, flowY, flowZ) * 0.001 * q_t * 2.0;
    float q_ev = offsetEvo * 0.01 + flowEvo * 0.01 * q_t;
    if (flowLoop > 0.5) {
        float q_L = max(loopTime, 0.1); float q_ph = fract(q_t / q_L);
        float q_e0 = offsetEvo * 0.01 + flowEvo * 0.01 * q_ph * q_L; float q_e1 = q_e0 - flowEvo * 0.01 * q_L;
        vec3 q_a = vec3(fo_n1(q_p + vec3(0.0, 0.0, q_e0)), fo_n1(q_p + vec3(37.2, 0.0, q_e0)), fo_n1(q_p + vec3(0.0, 53.1, q_e0)));
        vec3 q_c = vec3(fo_n1(q_p + vec3(0.0, 0.0, q_e1)), fo_n1(q_p + vec3(37.2, 0.0, q_e1)), fo_n1(q_p + vec3(0.0, 53.1, q_e1)));
        return mix(q_a, q_c, smoothstep(0.0, 1.0, q_ph));
    }
    return vec3(fo_n1(q_p + vec3(0.0, 0.0, q_ev)), fo_n1(q_p + vec3(37.2, 0.0, q_ev)), fo_n1(q_p + vec3(0.0, 53.1, q_ev)));
}
vec2 fo_mapuv(vec3 q_f) {
    int q_m = int(mapOver + 0.5);
    return q_m == 1 ? q_f.xz : (q_m == 2 ? q_f.zy : q_f.xy);
}
// base position in [0,1]^3 form coordinates and in local px (centred, before rotation)
void fo_base(int q_i, out vec3 q_f, out vec3 q_l) {
    int q_nx = fo_nx(); int q_ny = fo_ny(); int q_nz = fo_nz();
    int q_iz = q_i / (q_nx * q_ny); int q_r = q_i - q_iz * q_nx * q_ny; int q_iy = q_r / q_nx; int q_ix = q_r - q_iy * q_nx;
    vec3 q_g = vec3(q_nx > 1 ? float(q_ix) / float(q_nx - 1) : 0.5, q_ny > 1 ? float(q_iy) / float(q_ny - 1) : 0.5,
                    q_nz > 1 ? float(q_iz) / float(q_nz - 1) : 0.5);
    vec3 q_sz = vec3(sizeX, sizeY, sizeZ) * pt_k();
    int q_b = int(baseForm + 0.5);
    if (q_b <= 1) { q_f = q_g; q_l = (q_g - 0.5) * q_sz; return; }
    if (q_b == 4) {   // Fibonacci sphere: even points over the whole count
        float q_n = float(pt_count());
        float q_z = 1.0 - (float(q_i) + 0.5) / q_n * 2.0; float q_s = sqrt(max(1.0 - q_z * q_z, 0.0));
        float q_a = float(q_i) * 2.39996323;
        vec3 q_u = vec3(q_s * cos(q_a), q_z, q_s * sin(q_a));
        q_f = q_u * 0.5 + 0.5; q_l = q_u * q_sz * 0.5; return;
    }
    // layered sphere: x = longitude, y = latitude, z = layer radius
    float q_lon = (float(q_ix) + (q_b == 3 ? 0.0 : 0.5 * float(q_iy - (q_iy / 2) * 2))) / float(q_nx) * 6.2831853;
    float q_lat = (q_ny > 1 ? float(q_iy) / float(q_ny - 1) : 0.5) * 3.14159265;
    float q_rad = q_nz > 1 ? mix(sphereInner * 0.01, 1.0, float(q_iz) / float(q_nz - 1)) : 1.0;
    vec3 q_u = vec3(sin(q_lat) * cos(q_lon), -cos(q_lat), sin(q_lat) * sin(q_lon)) * q_rad;
    q_f = q_u * 0.5 + 0.5; q_l = q_u * q_sz * 0.5;
}
vec3 fo_place(int q_i, out vec3 q_f, out float q_sm, out float q_om, out vec4 q_cm) {
    vec3 q_l; fo_base(q_i, q_f, q_l);
    float q_k = pt_k();
    q_sm = 1.0; q_om = 1.0; q_cm = vec4(0.0);
    vec2 q_mu = fo_mapuv(q_f);
    if (colorMap_connected && int(colorMapFn + 0.5) > 0) {
        vec4 q_s = texture(colorMap, q_mu); vec4 q_u = aurea_unpremultiply(q_s);
        int q_m = int(colorMapFn + 0.5);
        if (q_m == 1) q_cm = vec4(q_u.rgb, 1.0);
        else if (q_m == 2) { q_cm = vec4(q_u.rgb, 1.0); q_om *= q_s.a; }
        else if (q_m == 3) q_om *= q_s.a;
        else q_om *= gx_l(q_u.rgb) * q_s.a;
    }
    if (sizeMap_connected && sizeMapOn > 0.5) q_sm *= gx_l(aurea_unpremultiply(texture(sizeMap, q_mu)).rgb);
    if (dispMap_connected && int(dispMapFn + 0.5) > 0) {
        vec4 q_d = aurea_unpremultiply(texture(dispMap, q_mu));
        if (int(dispMapFn + 0.5) == 1) q_l.z += (gx_l(q_d.rgb) - 0.5) * 2.0 * dispMapStrength * q_k;
        else q_l += (q_d.rgb - 0.5) * 2.0 * dispMapStrength * q_k;
    }
    // disperse and twist
    if (twist != 0.0) {
        float q_a = twist * 6.2831853 * (q_f.x - 0.5);
        float q_c = cos(q_a); float q_s = sin(q_a);
        q_l.yz = vec2(q_c * q_l.y - q_s * q_l.z, q_s * q_l.y + q_c * q_l.z);
    }
    if (disperse > 0.0) q_l += (pt_rnd3(q_i, int(disperseSeed + 0.5), 9.0) - 0.5) * 2.0 * disperse * q_k;
    vec3 q_c0 = vec3(aurea_layer_uv(formCenter) * aurea.layer.xy, formZ * q_k);
    vec3 q_p = q_c0 + pt_rot(vec3(formRotX, formRotY, formRotZ)) * q_l;
    // fractal field
    if (displace != 0.0 || yDisplace != 0.0 || zDisplace != 0.0 || affectSize != 0.0 || affectOpacity != 0.0) {
        vec3 q_n = fo_field(q_p);
        int q_dm = int(displaceMode + 0.5);
        if (q_dm == 0) q_p.z += q_n.x * displace * q_k;
        else if (q_dm == 1) q_p += q_n * displace * q_k;
        else q_p += q_n * vec3(displace, yDisplace, zDisplace) * q_k;
        q_sm *= max(1.0 + q_n.y * affectSize * 0.01, 0.0);
        q_om *= clamp(1.0 + q_n.z * affectOpacity * 0.01, 0.0, 1.0);
    }
    return pt_sphere_field(q_p);
}
float fo_axis(int q_ax, vec3 q_f) {
    if (q_ax == 1) return q_f.x;
    if (q_ax == 2) return q_f.y;
    if (q_ax == 3) return q_f.z;
    return clamp(length(q_f - 0.5) * 2.0, 0.0, 1.0);
}
bool pt_gen(int q_i, out PtP q) {
    q.p = vec3(0.0); q.pv = q.p; q.pm = q.p; q.pt = q.p; q.pb = q.p; q.sz = 0.0; q.op = 0.0; q.col = vec3(1.0); q.rot = 0.0; q.rnd = 0.0;
    vec3 q_f; float q_sm; float q_om; vec4 q_cm;
    q.p = fo_place(q_i, q_f, q_sm, q_om, q_cm);
    q.pv = q.p; q.pm = q.p; q.pt = q.p; q.pb = q.p;
    if (mbOn > 0.5 && !fo_strings() && (pt_need(0) || pt_need(4))) {
        // motion blur follows the fractal flow over the shutter interval
        vec2 q_sh = pt_shutter(); vec3 q_f0; float q_s0; float q_o0; vec4 q_c0;
        if (pt_need(0)) { pt_T = aurea.time.x + q_sh.y; q.p = fo_place(q_i, q_f0, q_s0, q_o0, q_c0); }
        if (pt_need(4)) { pt_T = aurea.time.x + q_sh.x; q.pb = fo_place(q_i, q_f0, q_s0, q_o0, q_c0); }
        pt_T = aurea.time.x;
    }
    if (fo_strings() && pt_need(2)) {
        int q_nx = fo_nx(); int q_ix = q_i - (q_i / q_nx) * q_nx;
        int q_b = int(baseForm + 0.5);
        int q_j = q_ix + 1 < q_nx ? q_i + 1 : (q_b == 3 ? q_i - q_ix : -1);
        if (q_j >= 0) {
            vec3 q_f2; float q_a; float q_b2; vec4 q_c2;
            vec3 q_n = fo_place(q_j, q_f2, q_a, q_b2, q_c2);
            q.pm = mix(q.p, q_n, 0.5); q.pt = q_n;
        }
    }
    vec3 q_r = pt_rnd3(q_i, int(seed + 0.5), 1.0);
    q.sz = size * max(1.0 - sizeRandom * 0.01 * q_r.x, 0.0) * q_sm;
    int q_oa = int(opacityMapAxis + 0.5);
    float q_qo = q_oa > 0 ? clamp(opacityMap(fo_axis(q_oa, q_f)), 0.0, 1.0) : 1.0;
    q.op = opacity_p * 0.01 * max(1.0 - opacityRandom * 0.01 * q_r.y, 0.0) * q_om * q_qo;
    int q_ca = int(colorMapAxis + 0.5);
    vec3 q_col = color.rgb;
    if (q_ca > 0 && q_ca < 5) q_col = colorMapGrad(fo_axis(q_ca, q_f)).rgb;
    else if (q_ca == 5) q_col = colorMapGrad(q_r.z).rgb;
    if (q_cm.w > 0.0) q_col = q_cm.rgb;
    if (colorRandom > 0.0) q_col = gx_hrot(q_col, (q_r.z - 0.5) * colorRandom * 0.01);
    q.col = q_col;
    q.rot = rotZ + (q_r.x * 2.0 - 1.0) * randomRot * 0.01 * 3.14159265;
    q.rnd = q_r.z;
    return true;
}
"""


def form():
    p = [E("baseForm", "Base Form", ["Box - Grid", "Box - Strings", "Sphere - Layered", "Sphere - Strings",
                                     "Sphere - Even"], 0),
         F("sizeX", "Size X", 900, 0, 20000), F("sizeY", "Size Y", 900, 0, 20000), F("sizeZ", "Size Z", 400, 0, 20000),
         I("partX", "Particles in X", 48, 1, 4096), I("partY", "Particles in Y", 48, 1, 4096), I("partZ", "Particles in Z", 1, 1, 64),
         vis(F("sphereInner", "Sphere Inner Radius", 30, 0, 100), "baseForm", 2),
         PT("formCenter", "Center XY", (0.5, 0.5)), F("formZ", "Center Z", 0, -20000, 20000),
         A("formRotX", "X Rotation", 0, -3600, 3600), A("formRotY", "Y Rotation", 0, -3600, 3600),
         A("formRotZ", "Z Rotation", 0, -3600, 3600),
         F("stringWidth", "String Width", 60, 1, 400), B("stringDots", "Show Particles on Strings", False),
         # layer maps
         E("mapOver", "Map Over", ["XY", "XZ", "YZ"], 0),
         LI("colorMap", "Color and Alpha Map"),
         E("colorMapFn", "Color and Alpha Functionality", ["Off", "RGB to RGB", "RGBA to RGBA", "A to A", "Lightness to A"], 0),
         LI("dispMap", "Displacement Map"),
         E("dispMapFn", "Displacement Functionality", ["Off", "Lightness to Z", "RGB to XYZ"], 0),
         F("dispMapStrength", "Map Displacement Strength", 100, -5000, 5000),
         LI("sizeMap", "Size Map"), B("sizeMapOn", "Lightness Scales Size", False),
         # disperse & twist
         F("disperse", "Disperse", 0, 0, 5000), I("disperseSeed", "Disperse Seed", 1, 0, 9999),
         F("twist", "Twist", 0, -20, 20),
         # fractal field
         F("affectSize", "Fractal Affect Size", 0, -500, 500), F("affectOpacity", "Fractal Affect Opacity", 0, -500, 500),
         E("displaceMode", "Displacement Mode", ["Normal", "XYZ Linked", "XYZ Individual"], 0),
         F("displace", "Displace", 0, -5000, 5000),
         vis(F("yDisplace", "Y Displace", 0, -5000, 5000), "displaceMode", 2),
         vis(F("zDisplace", "Z Displace", 0, -5000, 5000), "displaceMode", 2),
         F("flowX", "Flow X", 0, -5000, 5000), F("flowY", "Flow Y", 0, -5000, 5000), F("flowZ", "Flow Z", 0, -5000, 5000),
         F("flowEvo", "Flow Evolution", 25, -1000, 1000), F("offsetEvo", "Offset Evolution", 0, -10000, 10000),
         B("flowLoop", "Flow Loop", False), vis(F("loopTime", "Loop Time [sec]", 5, 0.1, 120), "flowLoop", True),
         E("fractalSum", "Fractal Sum", ["Noise", "abs(Noise)"], 0),
         F("fGamma", "Gamma", 1, 0.1, 10), F("addSub", "Add/Subtract", 0, -100, 100),
         F("minV", "Min", -1, -1, 1), F("maxV", "Max", 1, -1, 1),
         F("fScale", "F Scale", 10, 0.1, 200), I("complexity", "Complexity", 3, 1, 8),
         F("octMult", "Octave Multiplier", 0.5, 0, 1), F("octScale", "Octave Scale", 1.5, 1, 4)]
    p += sph_params()
    p += [E("kaleido", "Kaleidospace Mirror", ["Off", "Horizontal", "Vertical", "Horizontal and Vertical"], 0),
          vis(PT("kaleidoCenter", "Kaleidospace Center", (0.5, 0.5)), "kaleido", 1)]
    p += draw_params(0, 4)
    p += [F("size", "Size", 4, 0, 4000), F("sizeRandom", "Size Random", 0, 0, 100),
          F("opacity_p", "Opacity", 100, 0, 100), F("opacityRandom", "Opacity Random", 0, 0, 100),
          C("color", "Color", "#FFFFFF"), F("colorRandom", "Color Random", 0, 0, 100),
          A("rotZ", "Rotation", 0, -3600, 3600), F("randomRot", "Random Rotation", 0, 0, 100),
          I("seed", "Random Seed", 1, 0, 1000000),
          E("opacityMapAxis", "Quick Map: Opacity Over", ["Off", "X", "Y", "Z", "Radial"], 0),
          CV("opacityMap", "Opacity Map"),
          E("colorMapAxis", "Quick Map: Color Over", ["Off", "X", "Y", "Z", "Radial", "Random"], 0),
          GR("colorMapGrad", "Color Map")]
    p += cam_params() + render_params(0)
    presets = [
        {"id": "terrain", "name": "Fractal Terrain", "set": {"formRotX": 70, "sizeX": 2400, "sizeY": 2400, "partX": 64,
                                                             "partY": 64, "displace": 260, "fScale": 6, "size": 5,
                                                             "colorMapAxis": 4, "formZ": 400}},
        {"id": "wave", "name": "String Waves", "set": {"baseForm": 1, "partX": 120, "partY": 30, "sizeY": 700,
                                                       "displace": 180, "displaceMode": 1, "flowX": 120, "formRotX": 55,
                                                       "stringWidth": 40, "transferMode": 1}},
        {"id": "planet", "name": "Particle Planet", "set": {"baseForm": 4, "partX": 64, "partY": 64, "sizeX": 800,
                                                            "sizeY": 800, "sizeZ": 800, "size": 4, "ptype": 1,
                                                            "transferMode": 1, "formRotY": 25,
                                                            "displace": 80, "displaceMode": 1}},
        {"id": "globe", "name": "Wire Globe", "set": {"baseForm": 3, "partX": 64, "partY": 24, "sizeX": 900,
                                                      "sizeY": 900, "sizeZ": 900, "stringWidth": 30, "formRotX": 20,
                                                      "formRotY": 30}},
        {"id": "cloud", "name": "Soft Cloud Volume", "set": {"partX": 24, "partY": 16, "partZ": 10, "sizeZ": 900,
                                                             "ptype": 3, "size": 70, "opacity_p": 25,
                                                             "displace": 200, "displaceMode": 1, "affectOpacity": 120,
                                                             "disperse": 40}},
        {"id": "dna", "name": "Twisted Ribbon", "set": {"baseForm": 1, "partX": 160, "partY": 6, "sizeY": 260,
                                                        "twist": 2, "stringWidth": 50, "formRotY": 30,
                                                        "colorMapAxis": 1}},
        {"id": "kaleid", "name": "Kaleido Grid", "set": {"kaleido": 3, "displace": 220, "displaceMode": 2,
                                                         "yDisplace": 220, "zDisplace": 0, "ptype": 2, "size": 9,
                                                         "transferMode": 1}},
        {"id": "shaded", "name": "Shaded Sphere Lattice", "set": {"partX": 14, "partY": 14, "partZ": 8, "sizeX": 760,
                                                                  "sizeY": 760, "sizeZ": 760, "size": 24,
                                                                  "sphereFeather": 4, "shadeOn": True, "color": "#8FC3FF",
                                                                  "formRotX": 25, "formRotY": 35, "colorRandom": 12,
                                                                  "displace": 60, "displaceMode": 1}},
        {"id": "flowblur", "name": "Flowing Motion Field", "set": {"partX": 96, "partY": 54, "sizeX": 1920, "sizeY": 1080,
                                                                   "displace": 320, "displaceMode": 1, "flowX": 900,
                                                                   "flowEvo": 120, "mbOn": True, "mbShutter": 360,
                                                                   "size": 4, "ptype": 1, "transferMode": 1}},
        {"id": "dots", "name": "Halftone Dot Field", "set": {"partX": 64, "partY": 36, "sizeX": 1920, "sizeY": 1080,
                                                             "size": 22, "sphereFeather": 5, "affectSize": 90,
                                                             "fScale": 4}},
    ]
    return fx("form", "GX Form", "Trapcode Form", CAT,
              "Particle grids and spheres (up to 16384 particles) shaped by a fractal field (normal, linked or individual "
              "XYZ displacement, size and opacity, flow, looping evolution, gamma, add / subtract, min / max), layer "
              "maps for colour / alpha, displacement and size, disperse, twist, spherical field, kaleidospace mirror, "
              "strings drawn between neighbours, quick maps along an axis, eight particle types with glow, perspective "
              "camera, depth of field and fades.", p, pipeline(FO_HOOKS), presets=presets)


EFFECTS = [particular(), form()]
