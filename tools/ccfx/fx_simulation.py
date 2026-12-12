"""CC Simulation (v2).

Particles (Particle Systems II, Particle World, Mr. Mercury) are analytic: particle i is born at i / rate and its
position is the closed-form solution of its launch, gravity and air resistance (plus swirl or turbulence), so
every frame is exact and scrubbing is free. A culling pass at 1/8 resolution marks, per 8 x 8 tile, which blocks of
64 particles can touch it (a bit mask), and the full-resolution pass evaluates only those, with anti-aliased
shapes; Particle World is projected through its own camera and composited order-independently.

Field effects (Bubbles, Drizzle, Hair, Rainfall, Snowfall, Star Burst) are gathered from jittered grids: each
pixel visits only the cells whose objects can reach it, depth layers give parallax, and shapes are exact signed
distances with pixel-width anti-aliasing. Pixel Polly and Ball Action invert their motion exactly per class
of piece and test the neighbouring pieces, so the shattered pieces stay crisp and seamless at rest.
"""
from lib import F, A, PT, C, B, E, LI, PROPERTY_OPTIONS
from cc_common import G, fx

# ====================================================================== particle engine
PT_LIB = r"""
const int PT_BLOCK = 64;
const int PT_NB = 32;
float pt_scale() { return aurea.layer.x / 1920.0; }
float pt_rate() { return max(PT_RATE, 0.0) * 60.0; }
float pt_life() { return max(PT_LIFE, 0.02); }
int pt_count() { return int(min(ceil(pt_rate() * pt_life()) + 1.0, float(PT_BLOCK * PT_NB))); }
float pt_i0() { return floor((aurea.time.x - pt_life()) * pt_rate()); }
vec3 pt_sph(vec2 q_u) {
    float q_z = q_u.x * 2.0 - 1.0; float q_ph = 6.2831853 * q_u.y; float q_r = sqrt(max(1.0 - q_z * q_z, 0.0));
    return vec3(q_r * cos(q_ph), q_r * sin(q_ph), q_z);
}
// Closed-form state of particle i. Returns false when it is not alive.
bool pt_state(float q_i, out vec3 q_pos, out vec3 q_vel, out float q_a01, out vec3 q_p0, out vec4 q_h) {
    float q_rate = pt_rate(); float q_life = pt_life();
    float q_age = aurea.time.x - q_i / max(q_rate, 1e-4);
    q_pos = vec3(0.0); q_vel = vec3(0.0); q_a01 = 0.0; q_p0 = vec3(0.0); q_h = vec4(0.0);
    if (q_rate <= 0.0 || q_i < 0.0 || q_age < 0.0 || q_age > q_life) return false;
    q_a01 = q_age / q_life;
    vec3 q_h1 = q_hash3(vec3(q_i, 11.0, 3.0)); vec3 q_h2 = q_hash3(vec3(q_i, 29.0, 7.0));
    vec3 q_h3 = q_hash3(vec3(q_i, 47.0, 13.0));
    q_h = vec4(q_h1.x, q_h2.y, q_h3.z, q_h3.x);
    float q_s = pt_scale();
    vec3 q_P = PT_PROD;
    vec3 q_R = PT_PRAD * q_s;
#if PT_3D
    q_p0 = q_P + pt_sph(q_h1.xy) * pow(q_h1.z, 1.0 / 3.0) * q_R;
    vec3 q_rnd = pt_sph(q_h2.xz);
#else
    float q_ba = 6.2831853 * q_h1.y;
    q_p0 = q_P + vec3(cos(q_ba), sin(q_ba), 0.0) * sqrt(q_h1.x) * q_R;
    float q_ra = 6.2831853 * q_h2.x;
    vec3 q_rnd = vec3(cos(q_ra), sin(q_ra), 0.0);
#endif
    float q_ex = clamp(PT_EXTRA, 0.0, 1.0);
    float q_sp = PT_VEL * 600.0 * q_s * (1.0 + (q_h2.y - 0.5) * q_ex);
    vec3 q_d0 = vec3(sin(PT_DIR), -cos(PT_DIR), 0.0);
    int q_an = PT_ANIM;
    vec3 q_g = vec3(0.0, PT_GRAV * 900.0 * q_s, 0.0);
    vec3 q_v0;
    if (q_an == 0) q_v0 = q_rnd * q_sp * (0.35 + 0.65 * q_h3.z);
    else if (q_an == 1) q_v0 = normalize(q_d0 + q_rnd * 0.12 * (0.25 + q_ex)) * q_sp;
    else if (q_an == 2) q_v0 = normalize(q_d0 + q_rnd * 0.6 * (0.25 + q_ex)) * q_sp;
    else if (q_an == 3 || q_an == 4) {
        vec3 q_o = q_p0 - q_P + q_rnd * 0.5 * q_s;
        vec3 q_tg = normalize(vec3(-q_o.y, q_o.x, 0.0) + vec3(1e-4, 0.0, 0.0));
        q_v0 = (q_tg * 0.25 + normalize(q_o + vec3(1e-4)) * 0.9 + q_rnd * 0.2 * q_ex) * q_sp;
    }
    else if (q_an == 5) q_v0 = normalize(vec3(q_h2.z < 0.5 ? -1.0 : 1.0, -0.2, 0.0) + q_rnd * 0.15 * (0.25 + q_ex)) * q_sp;
    else { q_v0 = normalize(vec3(0.0, -1.0, 0.0) + q_rnd * 0.45 * (0.25 + q_ex)) * q_sp * 0.55; q_g = -q_g * 0.35; }
    float q_k = PT_RES * 0.06;
    float q_e = exp(-q_k * q_age);
    float q_f = q_k > 1e-4 ? (1.0 - q_e) / q_k : q_age;
    float q_gg = q_k > 1e-4 ? (q_age - q_f) / q_k : 0.5 * q_age * q_age;
    q_pos = q_p0 + q_v0 * q_f + q_g * q_gg;
    q_vel = q_v0 * q_e + q_g * q_f;
    if (q_an == 3 || q_an == 4) {
        float q_rot = q_an == 3 ? 2.4 * q_age : 5.0 * log(1.0 + 1.5 * q_age) / 1.5;
        float q_w = q_an == 3 ? 2.4 : 5.0 / (1.0 + 1.5 * q_age);
        float q_cs = cos(q_rot); float q_sn = sin(q_rot);
        vec2 q_o = q_pos.xy - q_P.xy;
        q_pos.xy = q_P.xy + vec2(q_cs * q_o.x - q_sn * q_o.y, q_sn * q_o.x + q_cs * q_o.y);
        vec2 q_v = vec2(q_cs * q_vel.x - q_sn * q_vel.y, q_sn * q_vel.x + q_cs * q_vel.y);
        q_vel.xy = q_v + q_w * vec2(-(q_pos.y - q_P.y), q_pos.x - q_P.x);
    }
    if (q_an == 6) {
        vec3 q_np = vec3(q_pos.xy * 0.004 / q_s, q_age * 1.3 + q_h1.z * 10.0);
        q_pos.xy += vec2(q_noise(q_np), q_noise(q_np + 17.3)) * 45.0 * q_s * q_age;
    }
    return true;
}
float pt_size(float q_a01, vec4 q_h) {
    float q_sz = mix(PT_BSIZE, PT_DSIZE, q_a01) * (1.0 + (q_h.y - 0.5) * PT_SVAR);
    return max(q_sz, 0.0) * PT_RSCALE * pt_scale();
}
"""

# 2D shapes: premultiplied colour of one particle at q_p (layer px)
PT_SHAPES = r"""
vec4 pt_shape(vec2 q_p, vec2 q_c, vec2 q_v, float q_r, vec3 q_col, float q_al, int q_ty, float q_spin) {
    float q_pw = 1.0 / aurea.layer.z;
    vec2 q_d = q_p - q_c;
    float q_cov = 0.0; vec3 q_c3 = q_col;
    if (q_ty == 0) {
        vec2 q_tail = -q_v * (1.0 / 30.0);
        float q_l2 = dot(q_tail, q_tail);
        float q_t = q_l2 > 1e-6 ? clamp(dot(q_d, q_tail) / q_l2, 0.0, 1.0) : 0.0;
        float q_dist = length(q_d - q_tail * q_t);
        float q_wt = q_r * 0.3; float q_w = max(q_wt, 0.5 * q_pw);
        q_cov = clamp((q_w - q_dist) / q_pw + 0.5, 0.0, 1.0) * (q_wt / q_w) * (1.0 - 0.75 * q_t);
    } else if (q_ty == 1) {
        float q_rr = max(q_r, 0.5 * q_pw);
        float q_x = length(q_d) / q_rr;
        q_cov = clamp((q_rr - length(q_d)) / q_pw + 0.5, 0.0, 1.0) * min(q_r / q_rr, 1.0);
        vec2 q_xy = q_d / q_rr;
        vec3 q_n = vec3(q_xy, sqrt(max(1.0 - dot(q_xy, q_xy), 0.0)));
        vec3 q_l = normalize(vec3(-0.6, -0.8, 1.2));
        float q_sh = 0.22 + 0.78 * max(dot(q_n, q_l), 0.0);
        float q_spc = pow(max(dot(reflect(-q_l, q_n), vec3(0.0, 0.0, 1.0)), 0.0), 28.0) * 0.8;
        q_c3 = q_col * q_sh + vec3(q_spc);
    } else if (q_ty == 2) {
        float q_rr = max(q_r, 0.7 * q_pw);
        float q_x2 = dot(q_d, q_d) / (q_rr * q_rr);
        q_cov = q_x2 < 1.0 ? (1.0 - q_x2) * (1.0 - q_x2) * min(q_r / q_rr, 1.0) : 0.0;
    } else if (q_ty == 3) {
        float q_cs = cos(q_spin); float q_sn = sin(q_spin);
        vec2 q_q = abs(vec2(q_cs * q_d.x + q_sn * q_d.y, -q_sn * q_d.x + q_cs * q_d.y)) / max(q_r, q_pw);
        float q_core = exp(-length(q_q) * 5.0);
        float q_ray = exp(-q_q.y * 14.0) * max(1.0 - q_q.x, 0.0) + exp(-q_q.x * 14.0) * max(1.0 - q_q.y, 0.0);
        q_cov = clamp(q_core * 1.5 + q_ray, 0.0, 1.0);
        q_c3 = q_col + vec3(q_core * 1.5);
    } else if (q_ty == 4) {
        float q_rr = max(q_r, q_pw);
        float q_x = length(q_d) / q_rr;
        float q_edge = clamp((q_rr - length(q_d)) / q_pw + 0.5, 0.0, 1.0);
        float q_rim = smoothstep(0.62, 0.97, q_x);
        vec2 q_hl = q_d / q_rr - vec2(-0.35, -0.38);
        float q_spot = exp(-dot(q_hl, q_hl) / 0.018);
        q_cov = q_edge * clamp(0.12 + 0.75 * q_rim + q_spot, 0.0, 1.0);
        q_c3 = q_col * (0.6 + 0.6 * q_rim) + vec3(q_spot * 1.2);
    } else {
        float q_cs = cos(q_spin); float q_sn = sin(q_spin);
        vec2 q_q = abs(vec2(q_cs * q_d.x + q_sn * q_d.y, -q_sn * q_d.x + q_cs * q_d.y));
        float q_h = max(q_r * 0.8, 0.5 * q_pw);
        q_cov = clamp((q_h - max(q_q.x, q_q.y)) / q_pw + 0.5, 0.0, 1.0) * min(q_r * 0.8 / q_h, 1.0);
    }
    float q_a = clamp(q_cov * q_al, 0.0, 1.0);
    return vec4(q_c3 * q_a, q_a);
}
float pt_bound(float q_r, vec3 q_v, int q_ty) { return (q_ty == 0 ? q_r * 0.3 + length(q_v.xy) / 30.0 : q_r) + 2.0; }
"""

PT_BITS = r"""
bool pt_block_on(vec4 q_bits, int q_b) {
    float q_ch = q_bits[q_b / 8];
    return mod(floor(q_ch / exp2(float(q_b % 8)) + 1e-3), 2.0) > 0.5;
}
"""


def _cull(project_glsl, bound_glsl):
    """Cull pass body: per 8x8 tile, the bit mask of the 64-particle blocks that can touch it."""
    return PT_LIB + PT_SHAPES + project_glsl + rf"""
vec4 aurea_main(vec2 uv) {{
    vec2 q_c = cc_lp(uv);
    float q_hw = 0.75 / aurea.layer.z;
    int q_n = pt_count(); float q_i0 = pt_i0();
    vec4 q_bits = vec4(0.0);
    for (int q_b = 0; q_b < PT_NB; ++q_b) {{
        if (q_b * PT_BLOCK >= q_n) break;
        bool q_hit = false;
        for (int q_k = 0; q_k < PT_BLOCK; ++q_k) {{
            int q_j = q_b * PT_BLOCK + q_k;
            if (q_j >= q_n) break;
            vec3 q_pos, q_vel, q_p0; float q_a01; vec4 q_h;
            if (!pt_state(q_i0 + float(q_j), q_pos, q_vel, q_a01, q_p0, q_h)) continue;
            vec2 q_sp; float q_sc; float q_z;
            if (!pt_project(q_pos, q_sp, q_sc, q_z)) continue;
            float q_bd = {bound_glsl};
            vec2 q_dd = abs(q_sp - q_c) - vec2(q_hw);
            if (max(q_dd.x, q_dd.y) < q_bd) {{ q_hit = true; break; }}
        }}
        if (q_hit) q_bits[q_b / 8] += exp2(float(q_b % 8));
    }}
    return q_bits;
}}"""


PROJ_2D = r"""
bool pt_project(vec3 q_pos, out vec2 q_sp, out float q_sc, out float q_z) { q_sp = q_pos.xy; q_sc = 1.0; q_z = 0.0; return true; }
"""

PROJ_3D = r"""
mat3 pw_cam() { return cc_rz(cameraRotationZ) * cc_ry(cameraRotationY) * cc_rx(cameraRotationX); }
float pw_f() { return aurea.layer.y * 0.5 / tan(clamp(cameraFov, 0.05, 3.0) * 0.5); }
bool pt_project(vec3 q_pos, out vec2 q_sp, out float q_sc, out float q_z) {
    vec3 q_P = PT_PROD;
    vec3 q_q = transpose(pw_cam()) * (q_pos - q_P);
    float q_f = pw_f();
    float q_D = max(cameraDistance, 1.0) / 800.0 * q_f;
    q_z = q_q.z + q_D;
    q_sp = vec2(0.0); q_sc = 0.0;
    if (q_z < q_f * 0.02) return false;
    q_sc = q_f / q_z;
    q_sp = q_P.xy + q_q.xy * q_sc;
    return true;
}
"""


def _pt_defines(kind):
    if kind == "ps2":
        d = dict(PT_RATE="birthRate", PT_LIFE="longevity", PT_PROD="vec3(cc_lp(producerPosition), 0.0)",
                 PT_PRAD="vec3(producerRadiusX, producerRadiusY, 0.0)", PT_EXTRA="(extraRandom * 0.01)",
                 PT_VEL="velocity", PT_DIR="direction", PT_ANIM="cc_i(animation)", PT_GRAV="gravity",
                 PT_RES="resistance", PT_BSIZE="birthSize", PT_DSIZE="deathSize", PT_SVAR="(sizeVariation * 0.01)",
                 PT_3D="0", PT_RSCALE="0.8")
    elif kind == "world":
        d = dict(PT_RATE="birthRate", PT_LIFE="longevity", PT_PROD="vec3(cc_lp(producerPosition), producerZ)",
                 PT_PRAD="vec3(producerRadiusX, producerRadiusY, producerRadiusZ)", PT_EXTRA="(extraRandom * 0.01)",
                 PT_VEL="velocity", PT_DIR="direction", PT_ANIM="cc_i(animation)", PT_GRAV="gravity",
                 PT_RES="resistance", PT_BSIZE="birthSize", PT_DSIZE="deathSize", PT_SVAR="(sizeVariation * 0.01)",
                 PT_3D="1", PT_RSCALE="0.8")
    else:
        d = dict(PT_RATE="birthRate", PT_LIFE="longevity", PT_PROD="vec3(cc_lp(producer), 0.0)",
                 PT_PRAD="vec3(radiusX, radiusY, 0.0)", PT_EXTRA="0.35",
                 PT_VEL="velocity", PT_DIR="direction", PT_ANIM="(cc_i(animation) == 3 ? 5 : cc_i(animation))",
                 PT_GRAV="gravity", PT_RES="resistance", PT_BSIZE="blobBirthSize", PT_DSIZE="blobDeathSize",
                 PT_SVAR="0.3", PT_3D="0", PT_RSCALE="1.3")
    return "\n".join(f"#define {k} {v}" for k, v in d.items()) + "\n"


PT_COLOR = r"""
vec3 pt_color(float q_a01, vec3 q_p0) {
    if (cc_i(colorMap) == 1) {
        vec4 q_o = aurea_unpremultiply(texture(aurea_source, cc_pu(q_p0.xy)));
        return q_o.rgb;
    }
    return mix(birthColor.rgb, deathColor.rgb, q_a01);
}
float pt_fade(float q_a01) { return smoothstep(0.0, 0.04, q_a01) * (1.0 - smoothstep(0.7, 1.0, q_a01)); }
vec4 pt_transfer(vec4 q_src, vec4 q_pt) {
    int q_m = cc_i(transferMode);
    if (q_m == 0) return q_pt + q_src * (1.0 - q_pt.a);
    if (q_m == 1) return vec4(q_src.rgb + q_pt.rgb - q_src.rgb * min(q_pt.rgb, vec3(1.0)), q_src.a + q_pt.a * (1.0 - q_src.a));
    if (q_m == 2) return vec4(q_src.rgb + q_pt.rgb, q_src.a + q_pt.a * (1.0 - q_src.a));
    return q_pt;
}
"""


def particle_systems():
    pre = _pt_defines("ps2")
    g = G()
    g.add(pre + _cull(PROJ_2D, "pt_bound(pt_size(q_a01, q_h), q_vel, cc_i(particleType))"), "ptc", 0.125, None)
    body = pre + PT_LIB + PT_SHAPES + PT_BITS + PROJ_2D + PT_COLOR + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_p = cc_lp(uv);
    vec4 q_bits = texelFetch(ptc, ivec2(uv * vec2(textureSize(ptc, 0))), 0);
    int q_n = pt_count(); float q_i0 = pt_i0();
    int q_ty = cc_i(particleType);
    vec4 q_acc = vec4(0.0);
    for (int q_b = 0; q_b < PT_NB; ++q_b) {
        if (q_b * PT_BLOCK >= q_n) break;
        if (!pt_block_on(q_bits, q_b)) continue;
        for (int q_k = 0; q_k < PT_BLOCK; ++q_k) {
            int q_j = q_b * PT_BLOCK + q_k;
            if (q_j >= q_n) break;
            vec3 q_pos, q_vel, q_p0; float q_a01; vec4 q_h;
            if (!pt_state(q_i0 + float(q_j), q_pos, q_vel, q_a01, q_p0, q_h)) continue;
            float q_r = pt_size(q_a01, q_h);
            if (length(q_p - q_pos.xy) > pt_bound(q_r, q_vel, q_ty)) continue;
            float q_al = maxOpacity * 0.01 * pt_fade(q_a01);
            float q_spin = (q_h.z - 0.5) * 6.0 * q_a01 * pt_life() + q_h.w * 6.2831853;
            vec4 q_c = pt_shape(q_p, q_pos.xy, q_vel.xy, q_r, pt_color(q_a01, q_p0), q_al, q_ty, q_spin);
            q_acc = q_c + q_acc * (1.0 - q_c.a);
        }
    }
    return pt_transfer(q_src, q_acc);
}
"""
    return g.final(body, ["ptc"])


def particle_world():
    pre = _pt_defines("world")
    g = G()
    g.add(pre + _cull(PROJ_3D, "pt_bound(pt_size(q_a01, q_h) * q_sc, q_vel * q_sc, cc_i(particleType))"), "ptc", 0.125, None)
    body = pre + PT_LIB + PT_SHAPES + PT_BITS + PROJ_3D + PT_COLOR + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_p = cc_lp(uv);
    vec4 q_bits = texelFetch(ptc, ivec2(uv * vec2(textureSize(ptc, 0))), 0);
    int q_n = pt_count(); float q_i0 = pt_i0();
    int q_ty = cc_i(particleType);
    float q_D = max(cameraDistance, 1.0) / 800.0 * pw_f();
    // weighted blended order-independent transparency
    vec4 q_acc = vec4(0.0); float q_rev = 1.0;
    for (int q_b = 0; q_b < PT_NB; ++q_b) {
        if (q_b * PT_BLOCK >= q_n) break;
        if (!pt_block_on(q_bits, q_b)) continue;
        for (int q_k = 0; q_k < PT_BLOCK; ++q_k) {
            int q_j = q_b * PT_BLOCK + q_k;
            if (q_j >= q_n) break;
            vec3 q_pos, q_vel, q_p0; float q_a01; vec4 q_h;
            if (!pt_state(q_i0 + float(q_j), q_pos, q_vel, q_a01, q_p0, q_h)) continue;
            vec2 q_sp; float q_sc; float q_z;
            if (!pt_project(q_pos, q_sp, q_sc, q_z)) continue;
            float q_r = pt_size(q_a01, q_h) * q_sc;
            vec3 q_vs = transpose(pw_cam()) * q_vel * q_sc;
            if (length(q_p - q_sp) > pt_bound(q_r, q_vs, q_ty)) continue;
            float q_al = maxOpacity * 0.01 * pt_fade(q_a01);
            float q_spin = (q_h.z - 0.5) * 6.0 * q_a01 * pt_life() + q_h.w * 6.2831853;
            vec4 q_c = pt_shape(q_p, q_sp, q_vs.xy, q_r, pt_color(q_a01, q_p0), q_al, q_ty, q_spin);
            float q_zn = clamp(q_z / (q_D * 3.0), 0.0, 1.0);
            float q_w = q_c.a * max(0.01, 3000.0 * pow(1.0 - q_zn, 3.0));
            q_acc += vec4(q_c.rgb, q_c.a) * q_w;
            q_rev *= 1.0 - q_c.a;
        }
    }
    float q_a = 1.0 - q_rev;
    vec4 q_pt = q_acc.a > 1e-6 ? vec4(q_acc.rgb / q_acc.a * q_a, q_a) : vec4(0.0);
    return pt_transfer(q_src, q_pt);
}
"""
    return g.final(body, ["ptc"])


def mr_mercury():
    pre = _pt_defines("mercury")
    g = G()
    g.add(pre + _cull(PROJ_2D, "pt_size(q_a01, q_h) * 2.6 + 2.0"), "ptc", 0.125, None)
    body = pre + PT_LIB + PT_SHAPES + PT_BITS + PROJ_2D + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_p = cc_lp(uv);
    vec4 q_bits = texelFetch(ptc, ivec2(uv * vec2(textureSize(ptc, 0))), 0);
    int q_n = pt_count(); float q_i0 = pt_i0();
    float q_inf = blobInfluence * 0.01;
    vec3 q_F = vec3(0.0); vec4 q_cacc = vec4(0.0); float q_rmax = 1.0;
    for (int q_b = 0; q_b < PT_NB; ++q_b) {
        if (q_b * PT_BLOCK >= q_n) break;
        if (!pt_block_on(q_bits, q_b)) continue;
        for (int q_k = 0; q_k < PT_BLOCK; ++q_k) {
            int q_j = q_b * PT_BLOCK + q_k;
            if (q_j >= q_n) break;
            vec3 q_pos, q_vel, q_p0; float q_a01; vec4 q_h;
            if (!pt_state(q_i0 + float(q_j), q_pos, q_vel, q_a01, q_p0, q_h)) continue;
            float q_r = max(pt_size(q_a01, q_h), 0.5);
            vec2 q_d = q_p - q_pos.xy;
            float q_d2 = dot(q_d, q_d);
            if (q_d2 > 6.76 * q_r * q_r) continue;
            float q_e = q_inf * exp(-q_d2 / (q_r * q_r)) * smoothstep(0.0, 0.06, q_a01) * (1.0 - smoothstep(0.85, 1.0, q_a01));
            q_F += vec3(q_e, -2.0 * q_e * q_d / (q_r * q_r));
            vec4 q_o = aurea_unpremultiply(texture(aurea_source, cc_pu(q_p0.xy)));
            q_cacc += vec4(q_o.rgb, 1.0) * q_e;
            q_rmax = max(q_rmax, q_r);
        }
    }
    const float q_T = 0.5;
    float q_cov = clamp((q_F.x - q_T) / max(fwidth(q_F.x), 1e-6) + 0.5, 0.0, 1.0);
    if (q_cov <= 0.0) return cc_i(transferMode) == 0 ? vec4(0.0) : q_src;
    vec3 q_base = q_cacc.a > 1e-6 ? q_cacc.rgb / q_cacc.a : vec3(0.5);
    float q_x = max(q_F.x - q_T, 0.0);
    float q_G = 1.0 - exp(-3.0 * q_x);
    float q_H = q_rmax * 0.9;
    vec2 q_gh = q_H * 0.5 / sqrt(max(q_G, 0.012)) * 3.0 * exp(-3.0 * q_x) * q_F.yz;
    vec3 q_nrm = normalize(vec3(-q_gh, 1.0));
    float q_el = clamp(lightHeight, -100.0, 100.0) * 0.015707963;
    vec3 q_l = normalize(vec3(sin(lightDirection) * cos(q_el), -cos(lightDirection) * cos(q_el), sin(q_el)));
    vec3 q_v = vec3(0.0, 0.0, 1.0);
    vec3 q_rr = reflect(-q_v, q_nrm);
    vec3 q_env = aurea_unpremultiply(texture(aurea_source, uv + aurea_px_to_uv(q_rr.xy * q_H * 3.0))).rgb;
    float q_fr = 0.25 + 0.75 * pow(1.0 - max(q_nrm.z, 0.0), 3.0);
    float q_dif = max(dot(q_nrm, q_l), 0.0);
    float q_spc = pow(max(dot(normalize(q_l + q_v), q_nrm), 0.0), 60.0);
    vec3 q_col = q_base * (ambient * 0.01 + diffuse * 0.01 * q_dif) + mix(q_base, q_env, 0.5) * q_fr * 0.6
               + vec3(q_spc) * specular * 0.02;
    vec4 q_blob = vec4(q_col, 1.0) * q_cov;
    return cc_i(transferMode) == 0 ? q_blob : q_blob + q_src * (1.0 - q_blob.a);
}
"""
    return g.final(body, ["ptc"])


PT_TYPES = ["Line", "Shaded Sphere", "Faded Sphere", "Star", "Bubble", "Square"]
PT_ANIMS = ["Explosive", "Direction", "Cone", "Twirl", "Vortex", "Jet Sideways", "Fire"]


def ps_params(world=False):
    p = [F("birthRate", "Birth Rate", 2, 0, 30), F("longevity", "Longevity (sec)", 1.5, 0.02, 20),
         PT("producerPosition", "Position")]
    if world:
        p.append(F("producerZ", "Position Z", 0, -5000, 5000))
    p += [F("producerRadiusX", "Radius X", 10, 0, 2000), F("producerRadiusY", "Radius Y", 10, 0, 2000)]
    if world:
        p.append(F("producerRadiusZ", "Radius Z", 10, 0, 2000))
    p += [E("animation", "Animation", PT_ANIMS), F("velocity", "Velocity", 0.6, 0, 20), F("gravity", "Gravity", 0.5, -10, 10),
          F("resistance", "Resistance", 0, 0, 100), A("direction", "Direction", 0), F("extraRandom", "Extra", 50, 0, 100),
          E("particleType", "Particle Type", PT_TYPES, 2), F("birthSize", "Birth Size", 10, 0, 400),
          F("deathSize", "Death Size", 3, 0, 400), F("sizeVariation", "Size Variation", 30, 0, 100),
          F("maxOpacity", "Max Opacity", 90, 0, 100), E("colorMap", "Color Map", ["Birth to Death", "Origin"]),
          C("birthColor", "Birth Color", "#FFE14D"), C("deathColor", "Death Color", "#B3200A"),
          E("transferMode", "Transfer Mode", ["Composite", "Screen", "Add", "Particles Only"])]
    if world:
        p += [A("cameraRotationX", "Camera Rotation X", 0), A("cameraRotationY", "Camera Rotation Y", 0),
              A("cameraRotationZ", "Camera Rotation Z", 0), A("cameraFov", "Camera FOV", 50),
              F("cameraDistance", "Camera Distance", 800, 10, 10000)]
    return p


# ====================================================================== field effects
BUBBLES = r"""
vec4 bb_one(vec2 q_p, vec2 q_cell, float q_cs, float q_layer, float q_rise, out float q_zr) {
    vec3 q_h = q_hash3(vec3(q_cell, 71.0 + q_layer * 13.0));
    vec3 q_h2 = q_hash3(vec3(q_cell, 191.0 + q_layer * 7.0));
    q_zr = 0.0;
    if (q_h.z > clamp(bubbleAmount * 0.01, 0.0, 1.0) * 0.85) return vec4(0.0);
    float q_s = aurea.layer.x / 1920.0;
    float q_r = bubbleSize * q_s * mix(0.45, 1.0, q_h2.x) * (q_layer > 0.5 ? 0.6 : 1.0);
    float q_t = aurea.time.x;
    float q_wob = wobbleAmplitude * q_s * sin(6.2831853 * (wobbleFrequency * q_t + q_h2.y));
    vec2 q_c = (q_cell + 0.5 + (q_h.xy - 0.5) * 0.5) * q_cs + vec2(q_wob, 0.0);
    // the cell grid scrolls up, so the bubble's screen position is its cell position minus the rise
    q_c.y -= q_rise;
    vec2 q_d = q_p - q_c;
    float q_dl = length(q_d);
    if (q_dl > q_r + 2.0) return vec4(0.0);
    float q_pw = 1.0 / aurea.layer.z;
    float q_x = q_dl / q_r;
    float q_edge = clamp((q_r - q_dl) / q_pw + 0.5, 0.0, 1.0);
    vec2 q_xy = q_d / q_r;
    vec3 q_n = vec3(q_xy, sqrt(max(1.0 - dot(q_xy, q_xy), 0.0)));
    vec4 q_under = texture(aurea_source, cc_pu(q_c));
    if (q_under.a <= 0.001) return vec4(0.0);
    vec3 q_base = aurea_unpremultiply(q_under).rgb;
    vec3 q_col; float q_a;
    vec3 q_l = normalize(vec3(-0.5, -0.8, 1.0));
    float q_spot = pow(max(dot(reflect(-q_l, q_n), vec3(0.0, 0.0, 1.0)), 0.0), 60.0) * 1.6;
    if (cc_i(reflectionType) == 0) {
        // liquid: the layer seen through the bubble (inverted, magnified), bright rim
        vec3 q_ref = aurea_unpremultiply(texture(aurea_source, cc_pu(q_c - q_d * 0.6))).rgb;
        float q_rim = pow(q_x, 6.0);
        q_col = mix(q_ref, q_base, 0.35) * (0.75 + 0.5 * q_rim) + vec3(q_spot);
        q_a = clamp(0.35 + 0.65 * q_rim + q_spot, 0.0, 1.0);
    } else {
        // metal: mirror of the layer around the bubble, strong Fresnel
        vec3 q_rr = reflect(vec3(0.0, 0.0, -1.0), q_n);
        vec3 q_env = aurea_unpremultiply(texture(aurea_source, cc_pu(q_c + q_rr.xy * q_r * 2.5))).rgb;
        q_col = q_env * (0.55 + 0.45 * q_base) * (0.5 + 0.5 * q_n.z) + vec3(q_spot);
        q_a = 1.0;
    }
    int q_sh = cc_i(shadingType);
    if (q_sh == 1) q_col *= 1.0 + 0.8 * q_x * q_x;
    else if (q_sh == 2) q_col *= 1.0 - 0.6 * q_x * q_x;
    else if (q_sh == 3) q_a *= q_x;
    else if (q_sh == 4) q_a *= 1.0 - q_x * 0.9;
    q_a *= q_edge * q_under.a;
    q_zr = q_r;
    return vec4(q_col * q_a, q_a);
}
vec4 aurea_main(vec2 uv) {
    vec2 q_p = cc_lp(uv);
    float q_s = aurea.layer.x / 1920.0;
    vec4 q_acc = vec4(0.0);
    for (int q_l = 1; q_l >= 0; --q_l) {
        float q_lay = float(q_l);
        float q_cs = max(bubbleSize * q_s * (q_l == 1 ? 1.6 : 2.6), 2.0);
        float q_rise = bubbleSpeed * 400.0 * q_s * aurea.time.x * (q_l == 1 ? 0.6 : 1.0);
        vec2 q_g = vec2(q_p.x, q_p.y + q_rise) / q_cs;
        vec2 q_base = floor(q_g);
        for (int q_j = -2; q_j <= 2; ++q_j) {
            for (int q_i = -1; q_i <= 1; ++q_i) {
                vec2 q_cell = q_base + vec2(q_i, q_j);
                float q_zr;
                vec4 q_c = bb_one(q_p, q_cell, q_cs, q_lay, q_rise, q_zr);
                q_acc = q_c + q_acc * (1.0 - q_c.a);
            }
        }
    }
    return q_acc;
}
"""

DRIZZLE = r"""
// ripples from drops: drop k of cell c falls at t_k; its wave train expands at constant speed
vec3 dz_height(vec2 q_p) {
    float q_s = aurea.layer.x / 1920.0;
    float q_cs = 160.0 * q_s;
    float q_life = max(longevity, 0.05);
    float q_vr = spreading * 2.2 * q_s;
    float q_rmax = q_vr * q_life + 60.0 * q_s;
    float q_lam = 22.0 * q_s;
    float q_rate = max(dripRate, 0.0) * 0.05;
    vec3 q_h = vec3(0.0);
    if (q_rate <= 0.0) return q_h;
    float q_t = aurea.time.x;
    int q_rc = int(min(ceil(q_rmax / q_cs), 3.0));
    vec2 q_base = floor(q_p / q_cs);
    for (int q_j = -3; q_j <= 3; ++q_j) {
        if (abs(q_j) > q_rc) continue;
        for (int q_i = -3; q_i <= 3; ++q_i) {
            if (abs(q_i) > q_rc) continue;
            vec2 q_cell = q_base + vec2(q_i, q_j);
            float q_k1 = floor(q_t * q_rate);
            for (int q_m = 0; q_m < 8; ++q_m) {
                float q_k = q_k1 - float(q_m);
                vec3 q_r = q_hash3(vec3(q_cell * 3.0 + 1.0, q_k));
                float q_tk = (q_k + q_r.z) / q_rate;
                float q_age = q_t - q_tk;
                if (q_age < 0.0 || q_age > q_life || q_k < 0.0) continue;
                vec2 q_c = (q_cell + q_r.xy) * q_cs;
                vec2 q_d = q_p - q_c; float q_dist = length(q_d);
                float q_R = q_vr * q_age;
                float q_x = (q_dist - q_R) / q_lam;
                float q_n = max(rippling, 0.5);
                if (q_x > 1.5 || q_x < -q_n * 1.2 - 1.0) continue;
                float q_env = exp(-q_x * q_x / (q_n * 0.6 * q_n * 0.6 + 0.3)) * (1.0 - q_age / q_life) / (1.0 + q_R / (60.0 * q_s));
                float q_w = sin(6.2831853 * q_x);
                float q_dw = 6.2831853 / q_lam * cos(6.2831853 * q_x);
                float q_amp = rippleHeight * 0.05 * q_s;
                vec2 q_dir = q_dist > 1e-3 ? q_d / q_dist : vec2(0.0);
                q_h += vec3(q_w * q_env, q_dir * q_dw * q_env) * q_amp;
            }
        }
    }
    return q_h;
}
vec4 aurea_main(vec2 uv) {
    vec3 q_h = dz_height(cc_lp(uv));
    vec2 q_off = -q_h.yz * displacement * 0.6;
    vec4 q_c = q_warp(aurea_source, uv + aurea_px_to_uv(q_off));
    vec3 q_n = normalize(vec3(-q_h.yz * 3.0, 1.0));
    vec3 q_l = normalize(vec3(sin(lightDirection), -cos(lightDirection), 0.9));
    float q_spc = pow(max(dot(normalize(q_l + vec3(0.0, 0.0, 1.0)), q_n), 0.0), 80.0) * lightIntensity * 0.03;
    float q_dif = (dot(q_n, q_l) - q_l.z) * lightIntensity * 0.01;
    q_c.rgb = q_c.rgb * (1.0 + q_dif) + vec3(q_spc) * q_c.a;
    return q_c;
}
"""

HAIR = r"""
float hr_seg(vec2 q_p, vec2 q_a, vec2 q_b, out float q_t) {
    vec2 q_ab = q_b - q_a; float q_l2 = max(dot(q_ab, q_ab), 1e-6);
    q_t = clamp(dot(q_p - q_a, q_ab) / q_l2, 0.0, 1.0);
    return length(q_p - q_a - q_ab * q_t);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_p = cc_lp(uv);
    float q_s = aurea.layer.x / 1920.0;
    float q_L = max(hairLength, 1.0) * q_s;
    float q_sp = mix(14.0, 2.6, clamp(density * 0.01, 0.0, 1.0)) * q_s;
    int q_win = int(min(ceil(q_L / q_sp) + 1.0, 9.0));
    float q_pw = 1.0 / aurea.layer.z;
    vec3 q_l = normalize(vec3(sin(lightDirection), -cos(lightDirection), 0.6));
    vec2 q_base = floor(q_p / q_sp);
    vec4 q_acc = vec4(0.0);
    for (int q_j = 9; q_j >= -9; --q_j) {
        if (abs(q_j) > q_win) continue;
        for (int q_i = -9; q_i <= 9; ++q_i) {
            if (abs(q_i) > q_win) continue;
            vec2 q_cell = q_base + vec2(q_i, q_j);
            vec3 q_h = q_hash3(vec3(q_cell, 5.0)); vec3 q_h2 = q_hash3(vec3(q_cell, 23.0));
            vec2 q_root = (q_cell + q_h.xy) * q_sp;
            if (length(q_p - q_root) > q_L * 1.05 + 3.0) continue;
            vec4 q_rc = texture(aurea_source, cc_pu(q_root));
            if (q_rc.a < 0.02) continue;
            float q_len = q_L * (constantMass > 0.5 ? 1.0 : mix(0.6, 1.0, q_h.z));
            float q_an = (q_h2.x - 0.5) * 1.1;
            vec2 q_dir = vec2(sin(q_an), -cos(q_an));
            float q_w = clamp(weight, 0.0, 2.0);
            vec2 q_p1 = q_root + q_dir * q_len * 0.55;
            vec2 q_d2 = normalize(q_dir * max(1.0 - q_w, -0.6) + vec2(q_h2.y - 0.5, 1.0) * q_w * 0.9 + vec2(1e-4));
            vec2 q_p2 = q_p1 + q_d2 * q_len * 0.55;
            // quadratic bezier as 6 segments
            float q_best = 1e9; float q_bt = 0.0; vec2 q_tan = q_dir;
            vec2 q_prev = q_root;
            for (int q_k = 1; q_k <= 6; ++q_k) {
                float q_u = float(q_k) / 6.0;
                vec2 q_cur = mix(mix(q_root, q_p1, q_u), mix(q_p1, q_p2, q_u), q_u);
                float q_t;
                float q_d = hr_seg(q_p, q_prev, q_cur, q_t);
                if (q_d < q_best) { q_best = q_d; q_bt = (float(q_k - 1) + q_t) / 6.0; q_tan = normalize(q_cur - q_prev + vec2(1e-5)); }
                q_prev = q_cur;
            }
            float q_wid = max(thickness, 0.05) * q_s * mix(0.6, 0.15, q_bt);
            float q_wd = max(q_wid, 0.5 * q_pw);
            float q_cov = clamp((q_wd - q_best) / q_pw + 0.5, 0.0, 1.0) * (q_wid / q_wd);
            if (q_cov <= 0.0) continue;
            vec3 q_rcol = aurea_unpremultiply(q_rc).rgb;
            vec3 q_col = mix(hairColor.rgb, q_rcol, clamp(colorInheritance * 0.01, 0.0, 1.0)) * brightness * 0.01;
            // Kajiya-Kay style: diffuse from the tangent, specular along the strand
            vec3 q_T = normalize(vec3(q_tan, 0.0));
            float q_tl = dot(q_T, q_l);
            float q_kd = sqrt(max(1.0 - q_tl * q_tl, 0.0));
            float q_ks = pow(q_kd, 30.0) * 0.5;
            float q_shd = clamp(shading * 0.01, 0.0, 1.0);
            q_col = q_col * mix(1.0, 0.35 + 0.65 * q_kd, q_shd) * mix(1.0, 0.7 + 0.3 * q_bt, q_shd) + vec3(q_ks * q_shd);
            float q_a = q_cov * opacity * 0.01;
            q_acc = vec4(q_col * q_a, q_a) + q_acc * (1.0 - q_a);
        }
    }
    return q_acc + q_src * (1.0 - q_acc.a);
}
"""

RAIN = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_p = cc_lp(uv);
    float q_s = aurea.layer.x / 1920.0;
    float q_pw = 1.0 / aurea.layer.z;
    const int q_K = 10;
    float q_f = 1000.0 * q_s;
    vec4 q_acc = vec4(0.0); vec2 q_refr = vec2(0.0); float q_rw = 0.0;
    float q_area = aurea.layer.x * aurea.layer.y;
    for (int q_k = q_K - 1; q_k >= 0; --q_k) {
        float q_z = (float(q_k) + 0.5) / float(q_K) * max(sceneDepth, 1.0) * q_s;
        float q_ps = q_f / (q_f + q_z);
        float q_n = max(drops, 0.0) / float(q_K);
        float q_cs = sqrt(q_area / max(q_n, 1.0)) * mix(1.0, 0.6, q_ps) * max(spread, 0.1);
        vec2 q_vel = vec2(wind * 0.6, speed) * q_s * q_ps;
        vec2 q_len = q_vel * 0.035;
        vec2 q_q = q_p - q_vel * aurea.time.x;
        vec2 q_base = floor(q_q / q_cs);
        float q_w = max(size, 0.1) * 0.5 * q_s * q_ps;
        float q_wd = max(q_w, 0.5 * q_pw);
        int q_ry = int(min(ceil(length(q_len) / q_cs) + 1.0, 4.0));
        for (int q_j = -4; q_j <= 1; ++q_j) {
            if (q_j < -q_ry) continue;
            for (int q_i = -1; q_i <= 1; ++q_i) {
                vec2 q_cell = q_base + vec2(q_i, q_j);
                vec3 q_h = q_hash3(vec3(q_cell, 31.0 + float(q_k) * 17.0));
                vec2 q_c = (q_cell + q_h.xy) * q_cs;
                vec2 q_vj = q_len * vec2(1.0 + (q_h.z - 0.5) * variationWind * 0.04, 1.0);
                vec2 q_a = q_c; vec2 q_b = q_c - q_vj;
                vec2 q_ab = q_b - q_a; float q_t = clamp(dot(q_q - q_a, q_ab) / max(dot(q_ab, q_ab), 1e-6), 0.0, 1.0);
                float q_d = length(q_q - q_a - q_ab * q_t);
                float q_cov = clamp((q_wd - q_d) / q_pw + 0.5, 0.0, 1.0) * (q_w / q_wd) * (1.0 - q_t * 0.6);
                if (q_cov <= 0.0) continue;
                float q_al = q_cov * opacity * 0.01 * mix(0.45, 1.0, q_ps);
                q_acc = vec4(color.rgb * q_al, q_al) + q_acc * (1.0 - q_al);
                q_refr += normalize(vec2(-q_ab.y, q_ab.x) + 1e-5) * (q_d / q_wd - 0.5) * q_w * 4.0 * q_cov;
                q_rw = max(q_rw, q_cov);
            }
        }
    }
    vec4 q_bg = q_src;
    if (influence > 0.0 && q_rw > 0.0) {
        vec4 q_r = texture(aurea_source, uv + aurea_px_to_uv(q_refr * influence * 0.02));
        q_bg = mix(q_src, q_r, q_rw);
    }
    if (compositeWithOriginal < 0.5) q_bg = vec4(0.0);
    if (cc_i(transferMode) == 0) return vec4(max(q_bg.rgb, q_acc.rgb), max(q_bg.a, q_acc.a));
    return q_acc + q_bg * (1.0 - q_acc.a);
}
"""

SNOW = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_p = cc_lp(uv);
    float q_s = aurea.layer.x / 1920.0;
    float q_pw = 1.0 / aurea.layer.z;
    const int q_K = 12;
    float q_f = 1000.0 * q_s;
    float q_area = aurea.layer.x * aurea.layer.y;
    vec4 q_acc = vec4(0.0);
    float q_t = aurea.time.x;
    for (int q_k = q_K - 1; q_k >= 0; --q_k) {
        float q_z = (float(q_k) + 0.5) / float(q_K) * max(sceneDepth, 1.0) * q_s;
        float q_ps = q_f / (q_f + q_z);
        float q_n = max(flakes, 0.0) / float(q_K);
        float q_cs = sqrt(q_area / max(q_n, 1.0)) * mix(1.0, 0.55, q_ps) * max(spread, 0.1);
        float q_sv = 1.0 + (q_hash3(vec3(float(q_k), 7.0, 3.0)).x - 0.5) * variationSpeed * 0.02;
        vec2 q_vel = vec2(wind, speed * q_sv) * q_s * q_ps;
        vec2 q_q = q_p - q_vel * q_t;
        vec2 q_base = floor(q_q / q_cs);
        // depth of field: the nearest and farthest layers are soft
        float q_dof = 1.0 + 3.0 * pow(abs(float(q_k) / float(q_K - 1) - 0.35) / 0.65, 2.0);
        for (int q_j = -1; q_j <= 1; ++q_j) {
            for (int q_i = -1; q_i <= 1; ++q_i) {
                vec2 q_cell = q_base + vec2(q_i, q_j);
                vec3 q_h = q_hash3(vec3(q_cell, 57.0 + float(q_k) * 11.0));
                vec3 q_h2 = q_hash3(vec3(q_cell, 101.0 + float(q_k) * 5.0));
                vec2 q_c = (q_cell + q_h.xy) * q_cs;
                q_c.x += wiggleAmount * 6.0 * q_s * q_ps * sin(6.2831853 * (wiggleFrequency * q_t + q_h2.y));
                float q_r = max(size, 0.1) * q_s * q_ps * (1.0 + (q_h.z - 0.5) * variationSize * 0.02);
                float q_soft = max(q_pw, q_r * 0.35 * q_dof);
                float q_d = length(q_q - q_c);
                float q_cov = q_r > 0.0 ? clamp((q_r - q_d) / q_soft + 0.5, 0.0, 1.0) : 0.0;
                q_cov *= min(q_r * q_r / (q_soft * q_soft * 0.25 + 1e-6), 1.0) * 0.5 + 0.5 * min(q_r / q_soft, 1.0);
                if (q_cov <= 0.0) continue;
                vec3 q_col = color.rgb;
                if (backgroundIllumination > 0.0) {
                    vec3 q_bgc = aurea_unpremultiply(texture(aurea_source, uv)).rgb;
                    q_col = mix(q_col, q_col * (0.3 + 1.4 * cc_lum(q_bgc)), clamp(backgroundIllumination * 0.01, 0.0, 1.0));
                }
                float q_al = clamp(q_cov * opacity * 0.01 * mix(0.5, 1.0, q_ps), 0.0, 1.0);
                q_acc = vec4(q_col * q_al, q_al) + q_acc * (1.0 - q_al);
            }
        }
    }
    vec4 q_bg = compositeWithOriginal > 0.5 ? q_src : vec4(0.0);
    if (cc_i(transferMode) == 0) return vec4(max(q_bg.rgb, q_acc.rgb), max(q_bg.a, q_acc.a));
    return q_acc + q_bg * (1.0 - q_acc.a);
}
"""

STARBURST = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_p = cc_lp(uv);
    vec2 q_C = aurea.layer.xy * 0.5;
    float q_s = aurea.layer.x / 1920.0;
    float q_gs = max(gridSpacing, 2.0) * q_s;
    float q_pw = 1.0 / aurea.layer.z;
    const int q_K = 8;
    vec4 q_acc = vec4(0.0);
    // depth classes from far to near; each class flies toward the viewer with its own phase
    float q_ph[8]; int q_ord[8];
    for (int q_k = 0; q_k < q_K; ++q_k) q_ph[q_k] = fract(speed * 0.25 * aurea.time.x + phase / 6.2831853 + float(q_k) / float(q_K));
    for (int q_a = 0; q_a < q_K; ++q_a) q_ord[q_a] = q_a;
    for (int q_a = 0; q_a < q_K; ++q_a) for (int q_b = q_a + 1; q_b < q_K; ++q_b)
        if (q_ph[q_ord[q_b]] < q_ph[q_ord[q_a]]) { int q_tmp = q_ord[q_a]; q_ord[q_a] = q_ord[q_b]; q_ord[q_b] = q_tmp; }
    for (int q_o = 0; q_o < q_K; ++q_o) {
        int q_k = q_ord[q_o];
        float q_z = q_ph[q_k];
        float q_sc = 1.0 / max(1.0 - 0.92 * q_z, 0.08);
        float q_fade = smoothstep(0.0, 0.15, q_z) * (1.0 - smoothstep(0.85, 1.0, q_z));
        vec2 q_g = q_C + (q_p - q_C) / q_sc;
        vec2 q_base = floor(q_g / q_gs);
        for (int q_j = -1; q_j <= 1; ++q_j) {
            for (int q_i = -1; q_i <= 1; ++q_i) {
                vec2 q_cell = q_base + vec2(q_i, q_j);
                vec3 q_h = q_hash3(vec3(q_cell, 13.0));
                if (int(floor(q_h.z * float(q_K))) != q_k) continue;
                vec2 q_c0 = (q_cell + 0.5 + (q_h.xy - 0.5) * clamp(scatter * 0.01, 0.0, 1.0)) * q_gs;
                vec4 q_cc = texture(aurea_source, cc_pu(q_c0));
                if (q_cc.a < 0.01) continue;
                vec2 q_c = q_C + (q_c0 - q_C) * q_sc;
                float q_r = 0.5 * q_gs * size * 0.01 * q_sc;
                float q_rr = max(q_r, 0.5 * q_pw);
                float q_d = length(q_p - q_c);
                float q_cov = clamp((q_rr - q_d) / q_pw + 0.5, 0.0, 1.0) * min(q_r / q_rr, 1.0);
                if (q_cov <= 0.0) continue;
                vec2 q_xy = (q_p - q_c) / q_rr;
                float q_sh = 0.55 + 0.45 * sqrt(max(1.0 - dot(q_xy, q_xy), 0.0));
                float q_al = q_cov * q_fade;
                vec3 q_col = aurea_unpremultiply(q_cc).rgb * q_sh;
                q_acc = vec4(q_col * q_al, q_al) * q_cc.a + q_acc * (1.0 - q_al * q_cc.a);
            }
        }
    }
    return mix(q_acc, q_src, clamp(blendWithOriginal * 0.01, 0.0, 1.0));
}
"""

SCATTER = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_p = cc_lp(uv);
    float q_x = clamp(q_p.x / aurea.layer.x, 0.0, 1.0);
    float q_tw = mix(leftTwist, rightTwist, q_x);
    float q_pw = 1.0 / aurea.layer.z;
    // 4 jittered sub-samples per output pixel, each scattered from its own layer pixel (stable at any scale)
    vec4 q_acc = vec4(0.0);
    for (int q_k = 0; q_k < 4; ++q_k) {
        vec2 q_o = (vec2(float(q_k & 1), float(q_k >> 1)) - 0.5) * 0.5 * q_pw;
        vec2 q_lp = floor(q_p + q_o);
        vec3 q_h = q_hash3(vec3(q_lp, 9.0));
        float q_an = 6.2831853 * q_h.x + q_tw;
        float q_r = scatter * sqrt(q_h.y);
        vec2 q_off = vec2(cos(q_an), sin(q_an)) * q_r;
        float q_cs = cos(q_tw); float q_sn = sin(q_tw);
        q_off = vec2(q_cs * q_off.x - q_sn * q_off.y, q_sn * q_off.x + q_cs * q_off.y);
        q_acc += texture(aurea_source, cc_pu(q_p + q_o + q_off));
    }
    vec4 q_sc = q_acc * 0.25;
    int q_m = cc_i(transferMode);
    if (q_m == 0) return q_sc;
    if (q_m == 1) return vec4(q_src.rgb + q_sc.rgb - q_src.rgb * min(q_sc.rgb, vec3(1.0)), max(q_src.a, q_sc.a));
    if (q_m == 2) return vec4(q_src.rgb + q_sc.rgb, max(q_src.a, q_sc.a));
    return mix(q_src, q_sc, 0.5);
}
"""

POLLY = r"""
// piece p of cell c (p = 0, 1 triangles; p = 0 for squares) is in speed class h % 8
float pp_t() { return max(aurea.time.x - startTime, 0.0); }
mat2 pp_M(int q_k, float q_t) {
    vec3 q_h = q_hash3(vec3(float(q_k), 3.0, 77.0));
    float q_sr = 1.0 + (q_h.x - 0.5) * speedRandomness * 0.02;
    float q_dr = (q_h.y - 0.5) * directionRandomness * 0.01 * 1.5707963;
    float q_a = force * 0.02 * q_t * q_sr;
    return mat2(1.0) + q_a * mat2(cos(q_dr), sin(q_dr), -sin(q_dr), cos(q_dr));
}
vec4 aurea_main(vec2 uv) {
    vec2 q_p = cc_lp(uv);
    float q_s = aurea.layer.x / 1920.0;
    float q_gs = max(gridSpacing, 2.0) * q_s;
    float q_t = pp_t();
    vec2 q_F = cc_lp(forceCenter);
    vec2 q_G = vec2(0.0, gravity * 500.0 * q_s * q_t * q_t);
    float q_pw = 1.0 / aurea.layer.z;
    int q_ot = cc_i(objectType);
    bool q_tri = q_ot <= 1; bool q_tex = q_ot == 1 || q_ot == 3;
    vec4 q_acc = vec4(0.0);
    for (int q_k = 0; q_k < 8; ++q_k) {
        mat2 q_M = pp_M(q_k, q_t);
        vec2 q_g0 = q_F + inverse(q_M) * (q_p - q_G - q_F);
        vec2 q_base = floor(q_g0 / q_gs);
        for (int q_j = -1; q_j <= 1; ++q_j) {
            for (int q_i = -1; q_i <= 1; ++q_i) {
                vec2 q_cell = q_base + vec2(q_i, q_j);
                for (int q_pc = 0; q_pc < 2; ++q_pc) {
                    if (!q_tri && q_pc == 1) break;
                    vec3 q_h = q_hash3(vec3(q_cell, 41.0 + float(q_pc)));
                    if (int(floor(q_h.z * 8.0)) != q_k) continue;
                    float q_flip = q_hash3(vec3(q_cell, 5.0)).x;
                    vec2 q_o = q_cell * q_gs;
                    // piece centroid (triangle or square) at rest and now
                    vec2 q_ca;
                    if (q_tri) {
                        vec2 q_v1 = q_flip < 0.5 ? (q_pc == 0 ? vec2(1.0, 0.0) : vec2(0.0, 1.0)) : (q_pc == 0 ? vec2(0.0, 0.0) : vec2(1.0, 1.0));
                        q_ca = q_o + q_gs * (q_flip < 0.5 ? (vec2(0.0, 0.0) + vec2(1.0, 1.0) + q_v1) / 3.0 : (vec2(1.0, 0.0) + vec2(0.0, 1.0) + q_v1) / 3.0);
                    } else q_ca = q_o + q_gs * 0.5;
                    vec2 q_cn = q_F + q_M * (q_ca - q_F) + q_G;
                    float q_spin = (q_h.x - 0.5) * 2.0 * spinning * q_t * (0.5 + q_h.y);
                    float q_cs = cos(-q_spin); float q_sn = sin(-q_spin);
                    vec2 q_d = q_p - q_cn;
                    vec2 q_l = q_ca + vec2(q_cs * q_d.x - q_sn * q_d.y, q_sn * q_d.x + q_cs * q_d.y) - q_o;
                    vec2 q_u = q_l / q_gs;
                    // signed distance to the piece in px (negative inside)
                    float q_sd;
                    vec2 q_b = abs(q_u - 0.5) - 0.5;
                    float q_box = max(q_b.x, q_b.y);
                    if (q_tri) {
                        float q_diag = q_flip < 0.5 ? (q_u.y - q_u.x) * 0.70710678 : (q_u.x + q_u.y - 1.0) * 0.70710678;
                        q_sd = max(q_box, q_pc == 0 ? q_diag : -q_diag);
                    } else q_sd = q_box;
                    float q_cov = clamp(0.5 - q_sd * q_gs / q_pw, 0.0, 1.0);
                    if (q_cov <= 0.0) continue;
                    vec4 q_c = q_tex ? texture(aurea_source, cc_pu(q_o + q_l)) : texture(aurea_source, cc_pu(q_ca));
                    q_acc += q_c * q_cov;
                }
            }
        }
    }
    return q_acc / max(q_acc.a, 1.0);
}
"""

BALLS = r"""
mat3 ba_rot(float q_a) {
    int q_ax = cc_i(rotationAxis);
    return q_ax == 0 ? cc_rx(q_a) : (q_ax == 1 ? cc_ry(q_a) : cc_rz(q_a));
}
vec4 aurea_main(vec2 uv) {
    vec2 q_p = cc_lp(uv);
    float q_s = aurea.layer.x / 1920.0;
    float q_gs = max(gridSpacing, 2.0) * q_s;
    float q_r = 0.5 * q_gs * ballSize * 0.01;
    vec2 q_C = aurea.layer.xy * 0.5;
    mat3 q_R = ba_rot(rotation); mat3 q_Ri = transpose(q_R);
    float q_pw = 1.0 / aurea.layer.z;
    // depth relief from the twist property (twist angle 90 = 6 grid cells) and scatter, both bounded
    float q_zr = 6.0 * q_gs * sin(clamp(twistAngle, -1.5707963, 1.5707963));
    float q_sct = scatter * 0.01 * q_gs * 2.0;
    float q_ins = instabilityState * q_s;
    // the pixel's view ray in grid space: o + s d
    vec3 q_o = q_Ri * vec3(q_p - q_C, 0.0);
    vec3 q_d = q_Ri * vec3(0.0, 0.0, 1.0);
    float q_zlo = min(q_zr, 0.0) - q_sct; float q_zhi = max(q_zr, 0.0) + q_sct;
    vec2 q_a, q_b;
    if (abs(q_d.z) > 1e-3) {
        q_a = (q_o + q_d * ((q_zlo - q_o.z) / q_d.z)).xy; q_b = (q_o + q_d * ((q_zhi - q_o.z) / q_d.z)).xy;
    } else { q_a = q_o.xy; q_b = q_o.xy; }
    float q_len = length(q_b - q_a) / q_gs;
    int q_steps = int(min(ceil(q_len) + 1.0, 40.0));
    // two nearest hits (front to back)
    vec4 q_h0 = vec4(0.0); float q_z0 = -1e9; vec4 q_h1 = vec4(0.0); float q_z1 = -1e9; vec2 q_id0 = vec2(1e9);
    for (int q_st = 0; q_st < 40; ++q_st) {
        if (q_st >= q_steps) break;
        vec2 q_g = mix(q_a, q_b, q_steps > 1 ? float(q_st) / float(q_steps - 1) : 0.0);
        vec2 q_base = floor((q_g + q_C) / q_gs - 0.5);
        for (int q_j = 0; q_j <= 1; ++q_j) for (int q_i = 0; q_i <= 1; ++q_i) {
            vec2 q_cell = q_base + vec2(q_i, q_j);
            vec2 q_gp = (q_cell + 0.5) * q_gs;
            vec4 q_c = texture(aurea_source, cc_pu(q_gp));
            if (q_c.a < 0.01) continue;
            vec3 q_hh = q_hash3(vec3(q_cell, 61.0));
            vec4 q_u = aurea_unpremultiply(q_c);
            float q_prop = cc_prop(q_u, twistProperty);
            vec3 q_wig = (q_hash3(vec3(q_cell, floor(aurea.time.x * 12.0))) - 0.5) * q_ins;
            vec3 q_P = vec3(q_gp - q_C, q_prop * q_zr) + (q_hh - 0.5) * q_sct + q_wig;
            vec3 q_W = q_R * q_P;
            vec2 q_sp = q_W.xy + q_C;
            float q_dd = length(q_p - q_sp);
            float q_cov = clamp((q_r - q_dd) / q_pw + 0.5, 0.0, 1.0);
            if (q_cov <= 0.0) continue;
            vec2 q_xy = (q_p - q_sp) / max(q_r, 1e-3);
            vec3 q_n = vec3(q_xy, sqrt(max(1.0 - dot(q_xy, q_xy), 0.0)));
            vec3 q_l = normalize(vec3(-0.5, -0.7, 1.0));
            float q_sh = 0.25 + 0.75 * max(dot(q_n, q_l), 0.0);
            float q_sp2 = pow(max(dot(reflect(-q_l, q_n), vec3(0.0, 0.0, 1.0)), 0.0), 30.0) * 0.5;
            vec4 q_col = vec4((q_u.rgb * q_sh + q_sp2) * q_u.a, q_u.a) * q_cov;
            float q_zz = q_W.z;
            if (q_cell == q_id0) continue;
            if (q_zz > q_z0) { q_h1 = q_h0; q_z1 = q_z0; q_h0 = q_col; q_z0 = q_zz; q_id0 = q_cell; }
            else if (q_zz > q_z1) { q_h1 = q_col; q_z1 = q_zz; }
        }
    }
    return q_h0 + q_h1 * (1.0 - q_h0.a);
}
"""


EFFECTS = [
    fx("ball-action", "CC Ball Action", "Simulation",
       "Turns the layer into a grid of shaded balls coloured by the image, rotated in 3D about the chosen axis. "
       "The Twist property lifts each ball out of the plane (Twist Angle sets how far), so the grid twists into "
       "relief as it turns; Scatter offsets the balls in 3D and Instability makes them jitter. Each pixel walks "
       "its view ray through the grid and keeps the two nearest balls, so balls occlude correctly with "
       "anti-aliased edges.",
       [F("scatter", "Scatter", 0, 0, 400), E("rotationAxis", "Rotation Axis", ["X Axis", "Y Axis", "Z Axis"]),
        A("rotation", "Rotation", 0), E("twistProperty", "Twist Property", PROPERTY_OPTIONS, 4),
        A("twistAngle", "Twist Angle", 0), F("gridSpacing", "Grid Spacing", 10, 2, 200),
        F("ballSize", "Ball Size", 100, 0, 400), F("instabilityState", "Instability State", 0, 0, 100)],
       G().final(BALLS), margin=200),
    fx("bubbles", "CC Bubbles", "Simulation",
       "Replaces the layer with bubbles that rise and wobble, coloured by the layer beneath them: Liquid (the layer "
       "seen through each bubble, inverted, with a bright rim) or Metal (a mirror of the layer around it), with a "
       "specular highlight and the selected shading. Two depth layers of jittered cells; anti-aliased edges.",
       [F("bubbleAmount", "Bubble Amount", 100, 0, 100), F("bubbleSpeed", "Bubble Speed", 0.5, -5, 5),
        F("wobbleAmplitude", "Wobble Amplitude", 6, 0, 100), F("wobbleFrequency", "Wobble Frequency", 1, 0, 10),
        F("bubbleSize", "Bubble Size", 12, 1, 200), E("reflectionType", "Reflection Type", ["Liquid", "Metal"]),
        E("shadingType", "Shading Type", ["None", "Lighten", "Darken", "Fade Inwards", "Fade Outwards"], 1)],
       G().final(BUBBLES)),
    fx("drizzle", "CC Drizzle", "Simulation",
       "Raindrops falling on a water surface: each drop starts a damped train of Rippling rings expanding at the "
       "Spreading speed for its Longevity. The analytic height field refracts the layer (Displacement) and is lit "
       "with a specular highlight from the light direction.",
       [F("dripRate", "Drip Rate", 10, 0, 200), F("longevity", "Longevity (sec)", 1.5, 0.05, 20),
        F("rippling", "Rippling", 2, 0.5, 10), F("displacement", "Displacement", 40, 0, 400),
        F("rippleHeight", "Ripple Height", 60, 0, 400), F("spreading", "Spreading", 100, 0, 400),
        A("lightDirection", "Light Direction", -45), F("lightIntensity", "Light Intensity", 60, 0, 400)],
       G().final(DRIZZLE)),
    fx("hair", "CC Hair", "Simulation",
       "Grows hair from the layer: strands rooted on a jittered grid (Density), Hair Length long, drooping under "
       "their Weight, tapering, coloured by the root pixel mixed with the hair colour and shaded with a "
       "strand-tangent (Kajiya-Kay) model. Each strand is an anti-aliased curve.",
       [F("hairLength", "Length", 30, 1, 300), F("thickness", "Thickness", 1, 0.05, 20), F("weight", "Weight", 0.4, 0, 2),
        B("constantMass", "Constant Mass", False), F("density", "Density", 80, 0, 100), C("hairColor", "Hair Color", "#FFFFFF"),
        F("colorInheritance", "Color Inheritance", 90, 0, 100), F("brightness", "Brightness", 100, 0, 400),
        F("opacity", "Opacity", 100, 0, 100), A("lightDirection", "Light Direction", -45), F("shading", "Shading", 50, 0, 100)],
       G().final(HAIR), margin=120),
    fx("mr-mercury", "CC Mr. Mercury", "Simulation",
       "Liquid-metal blobs that stream out of the producer area of the layer and take its colours: an analytic "
       "particle stream merged into a metaball field with exact gradients, reflecting the layer with Fresnel "
       "weighting and lit with the ambient, diffuse and specular controls. Culled per tile, anti-aliased surface.",
       [F("radiusX", "Radius X", 40, 0, 2000), F("radiusY", "Radius Y", 40, 0, 2000), PT("producer", "Producer", (0.5, 0.35)),
        A("direction", "Direction", 0), F("velocity", "Velocity", 1, 0, 20), F("birthRate", "Birth Rate", 1.5, 0, 30),
        F("longevity", "Longevity (sec)", 2, 0.02, 20), F("gravity", "Gravity", 0.5, -10, 10),
        F("resistance", "Resistance", 0, 0, 100), E("animation", "Animation", ["Explosive", "Direction", "Cone", "Jet"]),
        F("blobInfluence", "Influence Map", 100, 0, 400), F("blobBirthSize", "Blob Birth Size", 14, 0, 400),
        F("blobDeathSize", "Blob Death Size", 6, 0, 400), A("lightDirection", "Light Direction", -45),
        F("lightHeight", "Light Height", 50, -100, 100), F("ambient", "Ambient", 40, 0, 200),
        F("diffuse", "Diffuse", 80, 0, 200), F("specular", "Specular", 80, 0, 200),
        E("transferMode", "Transfer Mode", ["Blobs Only", "Composite"])],
       mr_mercury()),
    fx("particle-systems-ii", "CC Particle Systems II", "Simulation",
       "2D particle system: up to 2048 live particles, each an exact closed-form trajectory (launch, gravity, air "
       "resistance, swirl or fire turbulence), sized and coloured from birth to death (or by the layer at the "
       "birth point), drawn as anti-aliased lines, shaded or faded spheres, stars, bubbles or squares. A 1/8 "
       "culling pass keeps it fast.",
       ps_params(), particle_systems()),
    fx("particle-world", "CC Particle World", "Simulation",
       "3D particle system seen through its own camera (rotation, field of view, distance): exact closed-form "
       "trajectories in 3D, perspective sizes, anti-aliased shapes and weighted order-independent transparency, "
       "so overlapping particles blend correctly without sorting.",
       ps_params(world=True), particle_world()),
    fx("pixel-polly", "CC Pixel Polly", "Simulation",
       "Shatters the layer into triangles or squares (flat or textured) that burst from the force centre, spin and "
       "fall under gravity from Start Time. Pieces move in eight speed / direction classes whose motion is "
       "inverted exactly, so every piece is found by every pixel it covers; edges are anti-aliased and the "
       "pieces fit seamlessly at rest.",
       [F("force", "Force", 60, -400, 400), F("gravity", "Gravity", 1, -10, 10), A("spinning", "Spinning", 90),
        PT("forceCenter", "Force Center"), F("directionRandomness", "Direction Randomness", 20, 0, 100),
        F("speedRandomness", "Speed Randomness", 20, 0, 100), F("gridSpacing", "Grid Spacing", 20, 2, 400),
        E("objectType", "Object", ["Polygon", "Textured Polygon", "Square", "Textured Square"], 1),
        F("startTime", "Start Time (sec)", 0, 0, 3600)],
       G().final(POLLY)),
    fx("rainfall", "CC Rainfall", "Simulation",
       "Rain in depth: ten parallax layers of motion-blurred streaks from near to far (Scene Depth), falling at "
       "Speed with Wind and per-drop variation, anti-aliased even when thinner than a pixel, refracting the layer "
       "behind them (Influence). Lighten or composite over the original.",
       [F("drops", "Drops", 5000, 0, 50000), F("size", "Size", 2, 0.1, 40), F("sceneDepth", "Scene Depth", 5000, 1, 50000),
        F("speed", "Speed", 2500, 0, 20000), F("wind", "Wind", 400, -5000, 5000), F("variationWind", "Variation % (Wind)", 20, 0, 100),
        F("spread", "Spread", 1, 0.1, 10), C("color", "Color", "#E6EEF5"), F("opacity", "Opacity", 50, 0, 100),
        F("influence", "Influence %", 50, 0, 400), F("spreadWidth", "Spread Width", 50, 0, 100),
        E("transferMode", "Transfer Mode", ["Lighten", "Composite"]), B("compositeWithOriginal", "Composite With Original", True)],
       G().final(RAIN)),
    fx("scatterize", "CC Scatterize", "Simulation",
       "Scatters the pixels randomly by up to Scatter px, the scatter turning from Left Twist to Right Twist across "
       "the layer. Each output pixel averages four sub-samples, each scattered from its own layer pixel, so the "
       "grain is stable at any preview scale.",
       [F("scatter", "Scatter", 20, 0, 1000), A("rightTwist", "Right Twist", 0), A("leftTwist", "Left Twist", 0),
        E("transferMode", "Transfer Mode", ["Composite", "Screen", "Add", "Blend"])],
       G().final(SCATTER), margin=200),
    fx("snowfall", "CC Snowfall", "Simulation",
       "Snow in depth: twelve parallax layers of flakes with size and speed variation, wind and wiggle; the nearest "
       "and farthest layers are defocused. Background Illumination lets the flakes pick up the light of the "
       "layer behind them. Lighten or composite over the original.",
       [F("flakes", "Flakes", 6000, 0, 50000), F("size", "Size", 2, 0.1, 40), F("variationSize", "Variation % (Size)", 50, 0, 100),
        F("sceneDepth", "Scene Depth", 5000, 1, 50000), F("speed", "Speed", 120, 0, 5000),
        F("variationSpeed", "Variation % (Speed)", 50, 0, 100), F("wind", "Wind", 20, -2000, 2000),
        F("spread", "Spread", 1, 0.1, 10), F("wiggleAmount", "Wiggle Amount", 1, 0, 20),
        F("wiggleFrequency", "Wiggle Frequency", 0.5, 0, 10), C("color", "Color", "#FFFFFF"),
        F("opacity", "Opacity", 100, 0, 100), F("backgroundIllumination", "Background Illumination", 0, 0, 100),
        E("transferMode", "Transfer Mode", ["Lighten", "Composite"], 1), B("compositeWithOriginal", "Composite With Original", True)],
       G().final(SNOW)),
    fx("star-burst", "CC Star Burst", "Simulation",
       "Maps the layer onto a field of glowing dots flying towards the viewer from the centre: eight depth classes "
       "with exact perspective (each class is one scale, so every dot is found by every pixel it covers), shaded "
       "dots coloured by the layer, fading in and out with depth.",
       [F("scatter", "Scatter", 60, 0, 100), F("speed", "Speed", 1, -20, 20), A("phase", "Phase", 0),
        F("gridSpacing", "Grid Spacing", 20, 2, 200), F("size", "Size", 100, 0, 400),
        F("blendWithOriginal", "Blend w. Original", 0, 0, 100)],
       G().final(STARBURST)),
]
