"""CC Simulation (v3): full CycoreFX control sets.

One analytic particle engine drives Particle Systems II, Particle World and Mr. Mercury. Particle i is born at
i / rate; its state is the closed-form solution of its launch (17 animation systems: Explosive, Fractal
Explosive, Twirl, Twirly, Vortex, Fire, Direction, Direction Normalized, Bi-Directional (Normalized), Jet, Jet
Sideways, Direction Axis, Cone Axis, Viscouse, Fractal Omni, Fractal Uni), gravity along any axis, linear air
resistance, swirl about an axis and fire oscillation. Particle World adds an exact floor (Ice, Glue and Bounce with
geometric bounce trains solved in closed form), Delay Particle Release, render-to-floor options, depth cue, its
own orbit camera or the linked AE camera, and scene-depth occlusion. Every frame is exact, so scrubbing is free. A
1/8-resolution pass marks per 8 x 8 tile which blocks of 64 particles can touch it; the full pass shades only those.
Particle shapes (22 types) are anti-aliased signed distances, ray-cast polyhedra or textured polygons in 3D.

Field effects (Bubbles, Drizzle, Hair, Rainfall, Snowfall, Star Burst) gather from jittered grids; Rainfall and
Snowfall are perspective volumes with ground, embed depth and parallax offset. Pixel Polly and Ball Action invert
their motion exactly per class of piece; Ball Action ray-casts its balls through the scene camera.
"""
from lib import F, A, PT, C, B, E, LI, LY, CV, GR, PROPERTY_OPTIONS, vis, static
from cc_common import G, fx, light_params, light_eval, bump_graph, BUMP_READ

# ====================================================================== particle engine
# Each user defines (as GLSL expressions): PT_RATE particles/s, PT_LIFE s, PT_PROD producer (layer px; z away from
# the viewer), PT_PRAD producer radii px, PT_EXTRA, PT_EXA extra angle, PT_VEL px/s, PT_GRAV px/s^2, PT_RES, PT_DIR,
# PT_ANIM unified animation code, PT_TW twirl rate rad/s, PT_TWK twirl deceleration, PT_3D 0/1, PT_DELAY 0..1,
# PT_GAX gravity axis, PT_DAX direction axis, PT_SEED, PT_OSC fire amplitude px per Extra.
# Optional: PT_ALPHA_INHERIT, PT_FLOOR (+ PT_FLOOR_Y, PT_BOUNCE, PT_BRAND, PT_BSPREAD), PT_POST.
PT_LIB = r"""
const int PT_BLOCK = 64;
const int PT_NB = 32;
float pt_life() { return max(PT_LIFE, 0.02); }
float pt_rate() { return max(PT_RATE, 0.0); }
int pt_count() { return int(min(ceil(pt_rate() * pt_life()) + 1.0, float(PT_BLOCK * PT_NB))); }
// the newest pt_count() particles (when more are alive than can be drawn, the oldest are dropped)
float pt_i0() { return floor(aurea.time.x * pt_rate()) - float(pt_count()) + 1.0; }
vec3 pt_sph(vec2 q_u) {
    float q_z = q_u.x * 2.0 - 1.0; float q_ph = 6.2831853 * q_u.y; float q_r = sqrt(max(1.0 - q_z * q_z, 0.0));
    return vec3(q_r * cos(q_ph), q_r * sin(q_ph), q_z);
}
vec3 pt_perp(vec3 q_a) {
    vec3 q_t = abs(q_a.z) < 0.9 ? vec3(0.0, 0.0, 1.0) : vec3(1.0, 0.0, 0.0);
    return normalize(cross(q_a, q_t));
}
vec3 pt_rotax(vec3 q_v, vec3 q_k, float q_t) {
    float q_c = cos(q_t); float q_s = sin(q_t);
    return q_v * q_c + cross(q_k, q_v) * q_s + q_k * dot(q_k, q_v) * (1.0 - q_c);
}
mat3 pt_rmat(vec3 q_k, float q_a) {
    q_k = normalize(q_k); float q_c = cos(q_a); float q_s = sin(q_a); float q_t = 1.0 - q_c;
    return mat3(q_t * q_k.x * q_k.x + q_c, q_t * q_k.x * q_k.y + q_s * q_k.z, q_t * q_k.x * q_k.z - q_s * q_k.y,
                q_t * q_k.x * q_k.y - q_s * q_k.z, q_t * q_k.y * q_k.y + q_c, q_t * q_k.y * q_k.z + q_s * q_k.x,
                q_t * q_k.x * q_k.z + q_s * q_k.y, q_t * q_k.y * q_k.z - q_s * q_k.x, q_t * q_k.z * q_k.z + q_c);
}
float pt_kdrag() { return max(PT_RES, 0.0) * 0.06; }
// integrals of linear drag: position factor of v0, of gravity, and the velocity decay
void pt_drag(float q_t, out float q_f, out float q_gg, out float q_e) {
    float q_k = pt_kdrag(); q_e = exp(-q_k * q_t);
    q_f = q_k > 1e-4 ? (1.0 - q_e) / q_k : q_t;
    q_gg = q_k > 1e-4 ? (q_t - q_f) / q_k : 0.5 * q_t * q_t;
}
// Closed-form state of particle i (layer px). Returns false when it is not alive (or not emitted).
bool pt_state(float q_i, out vec3 q_pos, out vec3 q_vel, out float q_a01, out vec3 q_p0, out vec4 q_h) {
    float q_rate = pt_rate(); float q_life = pt_life();
    float q_age = aurea.time.x - q_i / max(q_rate, 1e-4);
    q_pos = vec3(0.0); q_vel = vec3(0.0); q_a01 = 0.0; q_p0 = vec3(0.0); q_h = vec4(0.0);
    if (q_rate <= 0.0 || q_i < 0.0 || q_age < 0.0 || q_age > q_life) return false;
    q_a01 = q_age / q_life;
    float q_sd = PT_SEED * 7.31;
    vec3 q_h1 = q_hash3(vec3(q_i, 11.0 + q_sd, 3.0)); vec3 q_h2 = q_hash3(vec3(q_i, 29.0 + q_sd, 7.0));
    vec3 q_h3 = q_hash3(vec3(q_i, 47.0 + q_sd, 13.0));
    q_h = vec4(q_h1.x, q_h2.y, q_h3.z, q_h3.x);
    vec3 q_P = PT_PROD; vec3 q_R = PT_PRAD;
#if PT_3D
    q_p0 = q_P + pt_sph(q_h1.xy) * pow(q_h1.z, 1.0 / 3.0) * q_R;
    vec3 q_rnd = pt_sph(q_h2.xz);
    vec3 q_up = -PT_GAX; vec3 q_d0 = PT_DAX; vec3 q_tax = q_up;
#else
    float q_ba = 6.2831853 * q_h1.y;
    q_p0 = q_P + vec3(cos(q_ba), sin(q_ba), 0.0) * sqrt(q_h1.x) * q_R;
    float q_ra = 6.2831853 * q_h2.x;
    vec3 q_rnd = vec3(cos(q_ra), sin(q_ra), 0.0);
    vec3 q_up = vec3(0.0, -1.0, 0.0); vec3 q_d0 = vec3(sin(PT_DIR), -cos(PT_DIR), 0.0); vec3 q_tax = vec3(0.0, 0.0, 1.0);
#endif
#ifdef PT_ALPHA_INHERIT
    if (PT_ALPHA_INHERIT && texture(aurea_source, cc_pu(q_p0.xy)).a <= q_h3.y * 0.98 + 0.01) return false;
#endif
    float q_t = max(q_age - PT_DELAY * q_life, 0.0);
    float q_ex = max(PT_EXTRA, 0.0);
    float q_sp = PT_VEL;
    vec3 q_g = PT_GAX * PT_GRAV;
    int q_an = PT_ANIM;
    float q_rs = 0.35 + 0.65 * q_h3.z;
    vec3 q_v0 = q_rnd * q_sp * q_rs;
    float q_w0 = 0.0; float q_wk = 0.0; bool q_log = false;
    if (q_an == 1) {
        // fractal model chosen by Direction (whole degrees: not interpolated)
        float q_m = floor(PT_DIR * 57.2957795 + 0.5);
        float q_fr = q_noise(q_rnd * 2.2 + vec3(q_m * 1.37, q_m * 0.71, q_m * 0.29));
        q_v0 = q_rnd * q_sp * clamp(0.55 + 1.2 * q_fr, 0.05, 2.0);
    } else if (q_an == 14) {
        q_v0 = q_rnd * q_sp * q_rs / (1.0 + 2.0 * q_ex);
    } else if (q_an == 15 || q_an == 16) {
        // fractal omni / uni: frequency = Extra, model = Extra Angle (interpolated)
        vec3 q_dir = q_an == 16 ? normalize(q_up * 1.3 + q_rnd * 0.55) : q_rnd;
        vec3 q_np = q_dir * (0.6 + q_ex * 2.0) + vec3(PT_EXA * 0.61, PT_EXA * 0.37, PT_EXA * 0.23);
        vec3 q_dv = vec3(q_noise(q_np + 11.0), q_noise(q_np + 23.0), q_noise(q_np + 37.0));
#if !PT_3D
        q_dv.z = 0.0;
#endif
        q_v0 = normalize(q_dir + q_dv * 0.4 + vec3(1e-5)) * q_sp * clamp(0.6 + 1.3 * q_noise(q_np), 0.05, 2.2);
    } else if (q_an == 2 || q_an == 3) {
        q_w0 = PT_TW * (q_an == 3 ? (q_h2.z - 0.5) * 3.0 : 1.0);
        q_wk = PT_TWK;
    } else if (q_an == 4) {
        vec3 q_o = q_p0 - q_P; vec3 q_rad = q_o - q_tax * dot(q_o, q_tax);
        vec3 q_rr = q_rnd - q_up * dot(q_rnd, q_up);
        q_rad = dot(q_rad, q_rad) > 1e-4 ? normalize(q_rad) : (dot(q_rr, q_rr) > 1e-6 ? normalize(q_rr) : pt_perp(q_up));
        q_v0 = q_up * q_sp * (0.6 + 0.4 * q_h3.z) + q_rad * q_sp * 0.12;
        q_g = q_rad * abs(PT_GRAV) * 0.8;
        q_w0 = PT_TW * 2.0; q_wk = PT_TWK + 1.0; q_log = true;
    } else if (q_an == 5) {
        q_v0 = (q_up * 0.55 + q_rnd * 0.25) * q_sp * q_rs;
        q_g = -q_g;
    } else if (q_an >= 6 && q_an <= 10) {
        float q_sg = ((q_an == 8 || q_an == 9) && q_h2.z < 0.5) ? -1.0 : 1.0;
        bool q_nm = q_an == 7 || q_an == 9;
        float q_cone = q_an == 10 ? 0.08 : 0.3;
        q_v0 = normalize(q_d0 * q_sg + q_rnd * q_cone * q_ex + vec3(1e-5)) * q_sp * (q_nm ? 1.0 : q_rs);
    } else if (q_an == 11) {
#if PT_3D
        vec3 q_sw = pt_rotax(pt_perp(q_d0), q_d0, 6.2831853 * q_h3.y);
#else
        vec3 q_sw = vec3(-q_d0.y, q_d0.x, 0.0) * (q_h2.z < 0.5 ? -1.0 : 1.0);
#endif
        q_v0 = normalize(q_sw + q_rnd * 0.2 * q_ex + vec3(1e-5)) * q_sp * q_rs;
    } else if (q_an == 12) {
        vec3 q_dir = pt_rotax(q_d0, pt_perp(q_d0), PT_EXA);
        q_v0 = normalize(q_dir + q_rnd * 0.3 * q_ex + vec3(1e-5)) * q_sp * q_rs;
    } else if (q_an == 13) {
        vec3 q_bx = pt_perp(q_d0); vec3 q_by = cross(q_d0, q_bx);
        float q_ph = 6.2831853 * q_h3.y;
        vec3 q_dir = q_d0 * cos(PT_EXA) + (q_bx * cos(q_ph) + q_by * sin(q_ph)) * sin(PT_EXA);
        q_v0 = normalize(q_dir + q_rnd * 0.3 * q_ex + vec3(1e-5)) * q_sp * q_rs;
    }
    float q_f, q_gg, q_e; pt_drag(q_t, q_f, q_gg, q_e);
    q_pos = q_p0 + q_v0 * q_f + q_g * q_gg;
    q_vel = q_v0 * q_e + q_g * q_f;
    if (q_w0 != 0.0) {
        float q_th; float q_w;
        if (q_log) { q_th = q_w0 * log(1.0 + q_wk * q_t) / max(q_wk, 1e-4); q_w = q_w0 / (1.0 + q_wk * q_t); }
        else if (q_wk > 1e-4) { float q_e2 = exp(-q_wk * q_t); q_th = q_w0 * (1.0 - q_e2) / q_wk; q_w = q_w0 * q_e2; }
        else { q_th = q_w0 * q_t; q_w = q_w0; }
        q_pos = q_P + pt_rotax(q_pos - q_P, q_tax, q_th);
        q_vel = pt_rotax(q_vel, q_tax, q_th) + q_w * cross(q_tax, q_pos - q_P);
    }
    if (q_an == 5) {
#if PT_3D
        vec3 q_side = pt_rotax(pt_perp(q_up), q_up, 6.2831853 * q_h1.x);
#else
        vec3 q_side = vec3(1.0, 0.0, 0.0);
#endif
        float q_fq = 2.0 + 2.0 * q_h2.y; float q_ph = 6.2831853 * q_h3.x;
        float q_amp = q_ex * PT_OSC * sqrt(q_t);
        q_pos += q_side * q_amp * sin(6.2831853 * q_fq * q_t + q_ph);
        q_vel += q_side * q_amp * 6.2831853 * q_fq * cos(6.2831853 * q_fq * q_t + q_ph);
    }
#ifdef PT_FLOOR
    int q_fm = PT_FLOOR;
    float q_Fy = PT_FLOOR_Y;
    bool q_fok = q_fm != 0 && q_w0 == 0.0 && q_an != 5 && q_an != 14 && q_p0.y < q_Fy;
    if (q_fm == 3 && pt_kdrag() > 1e-4) q_fok = false;
    if (q_fok) {
        float q_th = -1.0;
        float q_y0 = q_p0.y - q_Fy;
        if (pt_kdrag() <= 1e-4) {
            float q_qa = 0.5 * q_g.y; float q_qb = q_v0.y;
            if (abs(q_qa) < 1e-6) { if (q_qb > 0.0) q_th = -q_y0 / q_qb; }
            else {
                float q_disc = q_qb * q_qb - 4.0 * q_qa * q_y0;
                if (q_disc >= 0.0) {
                    float q_sq = sqrt(q_disc);
                    float q_r1 = (-q_qb - q_sq) / (2.0 * q_qa); float q_r2 = (-q_qb + q_sq) / (2.0 * q_qa);
                    float q_lo = min(q_r1, q_r2); float q_hi = max(q_r1, q_r2);
                    q_th = q_lo > 0.0 ? q_lo : (q_hi > 0.0 ? q_hi : -1.0);
                }
            }
        } else {
            float q_prev = 0.0;
            for (int q_s = 1; q_s <= 16; ++q_s) {
                float q_tt = q_t * float(q_s) / 16.0;
                float q_f2, q_g2, q_e2; pt_drag(q_tt, q_f2, q_g2, q_e2);
                if (q_p0.y + q_v0.y * q_f2 + q_g.y * q_g2 >= q_Fy) {
                    float q_lo = q_prev; float q_hi = q_tt;
                    for (int q_b2 = 0; q_b2 < 10; ++q_b2) {
                        float q_md = 0.5 * (q_lo + q_hi); pt_drag(q_md, q_f2, q_g2, q_e2);
                        if (q_p0.y + q_v0.y * q_f2 + q_g.y * q_g2 >= q_Fy) q_hi = q_md; else q_lo = q_md;
                    }
                    q_th = q_hi; break;
                }
                q_prev = q_tt;
            }
        }
        if (q_th >= 0.0 && q_th <= q_t) {
            float q_fh, q_gh, q_eh; pt_drag(q_th, q_fh, q_gh, q_eh);
            vec3 q_ph = q_p0 + q_v0 * q_fh + q_g * q_gh; q_ph.y = q_Fy;
            vec3 q_vh = q_v0 * q_eh + q_g * q_fh;
            float q_tau = q_t - q_th;
            if (q_fm == 2) { q_pos = q_ph; q_vel = vec3(0.0); }
            else if (q_fm == 1) { q_pos.y = q_Fy; q_vel.y = 0.0; }
            else {
                // bounce train: restitution per bounce, flight times form a geometric series
                float q_rst = clamp(PT_BOUNCE * (1.0 - PT_BRAND * q_h2.x), 0.0, 0.98);
                vec2 q_sj = (q_hash3(vec3(q_i, 61.0, 5.0)).xy - 0.5) * 2.0 * PT_BSPREAD * max(q_vh.y, 0.0);
                vec3 q_v1 = vec3(q_vh.x + q_sj.x, 0.0, q_vh.z + q_sj.y);
                float q_u0 = max(q_vh.y, 0.0) * q_rst;
                float q_gy = q_g.y; float q_y; float q_vy;
                if (q_gy <= 1e-4) { q_y = q_Fy - q_u0 * q_tau + 0.5 * q_gy * q_tau * q_tau; q_vy = -q_u0 + q_gy * q_tau; }
                else {
                    float q_d0b = 2.0 * q_u0 / q_gy;
                    float q_tinf = q_d0b / max(1.0 - q_rst, 1e-3);
                    if (q_u0 <= 1e-3 || q_tau >= q_tinf) { q_y = q_Fy; q_vy = 0.0; }
                    else {
                        float q_nb = q_rst > 1e-3 ? floor(log(max(1.0 - q_tau * (1.0 - q_rst) / q_d0b, 1e-6)) / log(q_rst)) : 0.0;
                        float q_en = pow(q_rst, q_nb);
                        float q_tn = q_tau - q_d0b * (1.0 - q_en) / (1.0 - q_rst);
                        float q_un = q_u0 * q_en;
                        q_y = min(q_Fy - q_un * q_tn + 0.5 * q_gy * q_tn * q_tn, q_Fy); q_vy = -q_un + q_gy * q_tn;
                    }
                }
                q_pos = vec3(q_ph.x + q_v1.x * q_tau + 0.5 * q_g.x * q_tau * q_tau, q_y,
                             q_ph.z + q_v1.z * q_tau + 0.5 * q_g.z * q_tau * q_tau);
                q_vel = vec3(q_v1.x + q_g.x * q_tau, q_vy, q_v1.z + q_g.z * q_tau);
            }
        }
    }
#endif
#ifdef PT_POST
    if (!pt_post(q_pos, q_vel)) return false;
#endif
    return true;
}
float pt_size(float q_a01, vec4 q_h) {
    float q_sz = mix(PT_BSIZE, PT_DSIZE, q_a01) * (1.0 + (q_h.y - 0.5) * 2.0 * PT_SVAR);
    return max(q_sz, 0.0) * PT_RSCALE;
}
float pt_opmap(float q_t) {
    int q_m = PT_OPMAP;
#ifdef PT_OPCURVE
    if (q_m < 0) return clamp(PT_OPCURVE(q_t), 0.0, 1.0);
#endif
    if (q_m == 1) return 1.0 - smoothstep(0.8, 1.0, q_t);
    if (q_m == 2) return 1.0 - q_t;
    if (q_m == 3) return q_t;
    if (q_m == 4) return sin(3.14159265 * q_t);
    if (q_m == 5) return 0.5 + 0.5 * cos(6.2831853 * 4.0 * q_t);
    return 1.0;
}
#ifndef PT_NO_COLOR
vec4 pt_color(float q_a01, vec3 q_p0) {
    int q_m = PT_CMAP;
#ifdef PT_CUSTOM
    if (q_m < 0) return vec4(PT_CUSTOM(q_a01).rgb, 1.0);
#endif
    vec4 q_o = vec4(1.0);
    if (q_m >= 1) q_o = aurea_unpremultiply(texture(aurea_source, cc_pu(q_p0.xy)));
    vec4 q_b = vec4(birthColor.rgb, 1.0); vec4 q_dc = vec4(deathColor.rgb, 1.0);
    if (q_m == 1) return mix(q_o, q_dc, q_a01);
    if (q_m == 2) return mix(q_b, q_o, q_a01);
    if (q_m == 3) return q_o;
    return mix(q_b, q_dc, q_a01);
}
#endif
// transfer between overlapping particles (premultiplied, new particle on top)
vec4 pt_mix(vec4 q_acc, vec4 q_c, int q_m) {
    if (q_m == 1) return vec4(q_acc.rgb + q_c.rgb - q_acc.rgb * min(q_c.rgb, vec3(1.0)), q_acc.a + q_c.a - q_acc.a * q_c.a);
    if (q_m == 2) return vec4(q_acc.rgb + q_c.rgb, q_acc.a + q_c.a - q_acc.a * q_c.a);
    return q_c + q_acc * (1.0 - q_c.a);
}
"""

# One projected particle as the shapes see it
PT_STRUCT = r"""
struct PtP { vec2 c; vec2 v; float r; vec3 col; float al; mat3 R; vec2 p0; vec4 h; float z; float dist; };
"""

# Unified particle types:
# 0 Line 1 Star 2 Shaded Sphere 3 Faded Sphere 4 Shaded & Faded Sphere 5 Bubble 6 Motion Polygon 7 Motion Square
# 8 TriPolygon 9 QuadPolygon 10 Cube 11 Tetrahedron 12 Textured TriPolygon 13 Textured QuadPolygon 14 Lens Convex
# 15 Lens Concave 16 Lens Fade 17 Lens Darken Fade 18 Lens Bubble 19 Textured Square 20 Textured Disc
# 21 Textured Faded Disc
PT_SHAPES = r"""
float pt_cr(vec2 q_a, vec2 q_b) { return q_a.x * q_b.y - q_a.y * q_b.x; }
float pt_polysd(vec2 q_d, vec2 q_v[4], int q_n) {
    float q_or = pt_cr(q_v[1] - q_v[0], q_v[2] - q_v[0]) >= 0.0 ? 1.0 : -1.0;
    float q_sd = -1e9;
    for (int q_k = 0; q_k < 4; ++q_k) {
        if (q_k >= q_n) break;
        vec2 q_a = q_v[q_k]; vec2 q_b = q_v[(q_k + 1) % q_n];
        vec2 q_e = q_b - q_a; float q_l = length(q_e);
        if (q_l < 1e-5) continue;
        q_sd = max(q_sd, -q_or * pt_cr(q_e / q_l, q_d - q_a));
    }
    return q_sd;
}
// orthographic ray through a convex polyhedron in the particle frame (cube: 6 planes, tetrahedron: 4)
bool pt_hull(vec2 q_d, mat3 q_R, bool q_cube, float q_r, out vec3 q_nw) {
    mat3 q_Rt = transpose(q_R);
    vec3 q_o = q_Rt * vec3(q_d, 4.0 * q_r); vec3 q_dir = q_Rt * vec3(0.0, 0.0, -1.0);
    float q_t0 = -1e9; float q_t1 = 1e9; vec3 q_ne = vec3(0.0, 0.0, 1.0);
    for (int q_k = 0; q_k < 6; ++q_k) {
        if (!q_cube && q_k >= 4) break;
        vec3 q_n; float q_hh;
        if (q_cube) { q_n = vec3(0.0); q_n[q_k / 2] = (q_k % 2 == 0) ? 1.0 : -1.0; q_hh = 0.6 * q_r; }
        else {
            q_n = normalize(vec3((q_k == 0 || q_k == 1) ? 1.0 : -1.0, (q_k == 0 || q_k == 2) ? 1.0 : -1.0,
                                 (q_k == 0 || q_k == 3) ? 1.0 : -1.0));
            q_hh = 0.42 * q_r;
        }
        float q_dn = dot(q_n, q_dir); float q_num = q_hh - dot(q_n, q_o);
        if (abs(q_dn) < 1e-6) { if (q_num < 0.0) return false; continue; }
        float q_t = q_num / q_dn;
        if (q_dn < 0.0) { if (q_t > q_t0) { q_t0 = q_t; q_ne = q_n; } }
        else q_t1 = min(q_t1, q_t);
    }
    q_nw = q_R * q_ne;
    return q_t0 <= q_t1;
}
vec4 pt_shape(vec2 q_p, PtP q_q, int q_ty, vec3 q_l) {
    float q_pw = 1.0 / aurea.layer.z;
    vec2 q_d = q_p - q_q.c; float q_r = q_q.r;
    float q_cov = 0.0; vec3 q_c3 = q_q.col;
    float q_spin = atan(q_q.R[0].y, q_q.R[0].x);
    if (q_ty == 0) {
        vec2 q_tail = -q_q.v * (1.0 / 30.0);
        float q_l2 = dot(q_tail, q_tail);
        float q_t = q_l2 > 1e-6 ? clamp(dot(q_d, q_tail) / q_l2, 0.0, 1.0) : 0.0;
        float q_dist = length(q_d - q_tail * q_t);
        float q_wt = q_r * 0.3; float q_w = max(q_wt, 0.5 * q_pw);
        q_cov = clamp((q_w - q_dist) / q_pw + 0.5, 0.0, 1.0) * (q_wt / q_w) * (1.0 - 0.75 * q_t);
    } else if (q_ty == 1) {
        float q_cs = cos(q_spin); float q_sn = sin(q_spin);
        vec2 q_s = abs(vec2(q_cs * q_d.x + q_sn * q_d.y, -q_sn * q_d.x + q_cs * q_d.y)) / max(q_r, q_pw);
        float q_core = exp(-length(q_s) * 5.0);
        float q_ray = exp(-q_s.y * 14.0) * max(1.0 - q_s.x, 0.0) + exp(-q_s.x * 14.0) * max(1.0 - q_s.y, 0.0);
        q_cov = clamp(q_core * 1.5 + q_ray, 0.0, 1.0) * min(q_r / q_pw, 1.0);
        q_c3 = q_q.col + vec3(q_core * 1.5);
    } else if (q_ty >= 2 && q_ty <= 5) {
        float q_rr = max(q_r, 0.6 * q_pw);
        float q_x = length(q_d) / q_rr;
        float q_edge = clamp((q_rr - length(q_d)) / q_pw + 0.5, 0.0, 1.0) * min(q_r / q_rr, 1.0);
        vec2 q_xy = q_d / q_rr;
        vec3 q_n = vec3(q_xy, sqrt(max(1.0 - dot(q_xy, q_xy), 0.0)));
        float q_nl = max(dot(q_n, q_l), 0.0);
        float q_spc = pow(max(dot(reflect(-q_l, q_n), vec3(0.0, 0.0, 1.0)), 0.0), 28.0) * 0.8;
        float q_x2 = min(q_x * q_x, 1.0);
        // v4: studio reflections on the solid spheres, a hot core and a soft halo on the faded ones, a thin
        // film on the bubbles
        vec3 q_rv = reflect(vec3(0.0, 0.0, -1.0), q_n);
        float q_fr = pr_fres(q_n.z, 0.04);
        if (q_ty == 2) { q_cov = q_edge; q_c3 = q_q.col * (0.18 + 0.82 * q_nl) + vec3(q_spc) + pr_envr(q_rv, 0.2) * q_fr * 0.6; }
        else if (q_ty == 3) {
            float q_core = (1.0 - q_x2) * (1.0 - q_x2);
            float q_halo = exp(-max(q_x - 0.6, 0.0) * 5.0) * 0.16 * clamp(1.45 - q_x, 0.0, 1.0) / 0.45;
            q_cov = clamp(q_edge * q_core + q_halo * min(q_r / q_pw, 1.0), 0.0, 1.0);
            q_c3 = q_q.col * (1.0 + 1.4 * q_core * q_core);
        }
        else if (q_ty == 4) { q_cov = q_edge * (1.0 - q_x2); q_c3 = (q_q.col * (0.18 + 0.82 * q_nl) + pr_envr(q_rv, 0.35) * q_fr * 0.4) * (1.0 - 0.6 * q_x2); }
        else {
            float q_rim = smoothstep(0.62, 0.97, q_x);
            vec2 q_hl = q_xy - vec2(-0.35, -0.38);
            float q_spot = exp(-dot(q_hl, q_hl) / 0.018);
            vec3 q_film = pr_thinfilm(q_n.z, mix(300.0, 700.0, 0.5 + 0.5 * q_xy.y));
            q_cov = q_edge * clamp(0.1 + 0.75 * q_rim + q_spot + q_fr, 0.0, 1.0);
            q_c3 = q_q.col * (0.55 + 0.5 * q_rim) * mix(vec3(1.0), q_film * 2.0, 0.6) + vec3(q_spot * 1.4) + pr_envr(q_rv, 0.05) * q_fr;
        }
    } else if (q_ty == 6 || q_ty == 7) {
        float q_vl = length(q_q.v);
        vec2 q_u = q_vl > 1e-3 ? q_q.v / q_vl : vec2(0.0, -1.0); vec2 q_pp = vec2(-q_u.y, q_u.x);
        float q_L = q_r + q_vl / 30.0;
        vec2 q_v[4];
        if (q_ty == 6) { q_v[0] = q_u * q_L; q_v[1] = -q_u * q_L * 0.45 + q_pp * q_r * 0.8; q_v[2] = -q_u * q_L * 0.45 - q_pp * q_r * 0.8; q_v[3] = q_v[2]; }
        else { q_v[0] = q_u * q_L * 0.75; q_v[1] = q_pp * q_r * 0.7; q_v[2] = -q_u * q_L * 0.75; q_v[3] = -q_pp * q_r * 0.7; }
        float q_sd = pt_polysd(q_d, q_v, q_ty == 6 ? 3 : 4);
        q_cov = clamp(0.5 - q_sd / q_pw, 0.0, 1.0);
    } else if (q_ty == 8 || q_ty == 9 || q_ty == 12 || q_ty == 13) {
        bool q_tri = q_ty == 8 || q_ty == 12;
        vec3 q_l3[4];
        if (q_tri) { q_l3[0] = vec3(0.0, -1.0, 0.0); q_l3[1] = vec3(-0.866, 0.5, 0.0); q_l3[2] = vec3(0.866, 0.5, 0.0); q_l3[3] = q_l3[2]; }
        else { q_l3[0] = vec3(-0.75, -0.75, 0.0); q_l3[1] = vec3(0.75, -0.75, 0.0); q_l3[2] = vec3(0.75, 0.75, 0.0); q_l3[3] = vec3(-0.75, 0.75, 0.0); }
        vec2 q_v[4];
        for (int q_k = 0; q_k < 4; ++q_k) q_v[q_k] = (q_q.R * q_l3[q_k]).xy * q_r;
        float q_sd = pt_polysd(q_d, q_v, q_tri ? 3 : 4);
        q_cov = clamp(0.5 - q_sd / q_pw, 0.0, 1.0);
        vec3 q_n = q_q.R * vec3(0.0, 0.0, 1.0);
        float q_sh = 0.3 + 0.7 * abs(dot(q_n, q_l));
        if (q_ty >= 12 && q_cov > 0.0) {
            mat2 q_M = mat2(q_q.R[0].xy, q_q.R[1].xy) * q_r;
            if (abs(determinant(q_M)) > 1e-4 * q_r * q_r) {
                vec4 q_tx = pt_tex(inverse(q_M) * q_d, q_q);
                vec4 q_tu = aurea_unpremultiply(q_tx);
                q_c3 = q_tu.rgb * q_q.col; q_cov *= q_tu.a;
            } else q_cov = 0.0;
        }
        q_c3 *= q_sh;
    } else if (q_ty == 10 || q_ty == 11) {
        // 4 rotated-grid sub-samples for anti-aliased silhouettes
        vec3 q_sum = vec3(0.0); float q_hit = 0.0;
        for (int q_k = 0; q_k < 4; ++q_k) {
            vec2 q_o = vec2(q_k == 0 ? 0.125 : (q_k == 1 ? 0.375 : (q_k == 2 ? -0.125 : -0.375)),
                            q_k == 0 ? 0.375 : (q_k == 1 ? -0.125 : (q_k == 2 ? -0.375 : 0.125))) * q_pw;
            vec3 q_nw;
            if (pt_hull(q_d + q_o, q_q.R, q_ty == 10, q_r, q_nw)) {
                q_sum += q_q.col * (0.25 + 0.75 * max(dot(q_nw, q_l), 0.0)); q_hit += 1.0;
            }
        }
        q_cov = q_hit * 0.25; q_c3 = q_hit > 0.0 ? q_sum / q_hit : q_q.col;
    } else if (q_ty >= 14 && q_ty <= 18) {
        float q_rr = max(q_r, q_pw);
        float q_x = length(q_d) / q_rr; float q_x2 = min(q_x * q_x, 1.0);
        float q_edge = clamp((q_rr - length(q_d)) / q_pw + 0.5, 0.0, 1.0) * min(q_r / q_rr, 1.0);
        bool q_vex = q_ty == 14 || q_ty == 18;
        vec2 q_sp = q_q.c + q_d * (q_vex ? mix(0.35, 1.0, q_x2) : mix(2.2, 1.0, q_x2));
        vec4 q_bg = aurea_unpremultiply(texture(aurea_source, cc_pu(q_sp)));
        q_c3 = q_bg.rgb; q_cov = q_edge * q_bg.a;
        if (q_ty == 16) q_cov *= 1.0 - q_x2;
        else if (q_ty == 17) { q_cov *= 1.0 - q_x2; q_c3 *= 1.0 - 0.7 * q_x2; }
        else if (q_ty == 18) q_cov *= q_x2;
    } else {
        float q_an = q_ty == 19 ? 0.0 : q_spin;
#ifdef PT_ALIGN
        if (q_ty != 19 && PT_ALIGN && dot(q_q.v, q_q.v) > 1e-4) q_an += atan(q_q.v.y, q_q.v.x) + 1.5707963;
#endif
        float q_cs = cos(q_an); float q_sn = sin(q_an);
        vec2 q_u = vec2(q_cs * q_d.x + q_sn * q_d.y, -q_sn * q_d.x + q_cs * q_d.y) / max(q_r, 1e-3);
        float q_sd = q_ty == 19 ? max(abs(q_u.x), abs(q_u.y)) - 1.0 : length(q_u) - 1.0;
        q_cov = clamp(0.5 - q_sd * q_r / q_pw, 0.0, 1.0);
        if (q_ty == 21) q_cov *= clamp(1.0 - dot(q_u, q_u), 0.0, 1.0);
        if (q_cov > 0.0) {
            vec4 q_tu = aurea_unpremultiply(pt_tex(q_u, q_q));
            q_c3 = q_tu.rgb * q_q.col; q_cov *= q_tu.a;
        }
    }
#ifdef PT_MATTE
    if (PT_MATTE) q_c3 = vec3(0.0);
#endif
    float q_a = clamp(q_cov * q_q.al, 0.0, 1.0);
    return vec4(q_c3 * q_a, q_a);
}
float pt_bound(float q_r, vec2 q_v, int q_ty) {
    return (q_ty == 0 ? q_r * 0.3 + length(q_v) / 30.0 : ((q_ty == 6 || q_ty == 7) ? q_r + length(q_v) / 30.0 : q_r * 1.45)) + 2.0;
}
bool pt_block_on(vec4 q_bits, int q_b) {
    float q_ch = q_bits[q_b / 8];
    return mod(floor(q_ch / exp2(float(q_b % 8)) + 1e-3), 2.0) > 0.5;
}
"""


def _defs(d):
    return "\n".join(f"#define {k} {v}" for k, v in d.items()) + "\n"


def _table(fn, values):
    arr = ", ".join(str(v) for v in values)
    return (f"int {fn}(float q_sel) {{ int q_t[{len(values)}] = int[{len(values)}]({arr}); "
            f"return q_t[clamp(int(q_sel + 0.5), 0, {len(values) - 1})]; }}\n")


def _cull_body(type_expr):
    """1/8 pass: per 8 x 8 tile, the bit mask of the 64-particle blocks that can touch it (pt_get(i, q, false))."""
    return rf"""
vec4 aurea_main(vec2 uv) {{
    vec2 q_c = cc_lp(uv);
    float q_hw = 0.75 / aurea.layer.z;
    int q_n = pt_count(); float q_i0 = pt_i0();
    int q_ty = {type_expr};
    vec4 q_bits = vec4(0.0);
    for (int q_b = 0; q_b < PT_NB; ++q_b) {{
        if (q_b * PT_BLOCK >= q_n) break;
        bool q_hit = false;
        for (int q_k = 0; q_k < PT_BLOCK; ++q_k) {{
            int q_j = q_b * PT_BLOCK + q_k;
            if (q_j >= q_n) break;
            PtP q_q;
            if (!pt_get(q_i0 + float(q_j), q_q, false)) continue;
            vec2 q_dd = abs(q_q.c - q_c) - vec2(q_hw);
            if (max(q_dd.x, q_dd.y) < pt_bound(q_q.r, q_q.v, q_ty)) {{ q_hit = true; break; }}
        }}
        if (q_hit) q_bits[q_b / 8] += exp2(float(q_b % 8));
    }}
    return q_bits;
}}"""


# ---------------------------------------------------------------- Particle Systems II
PS2_ANIMS = ["Explosive", "Fractal Explosive", "Twirl", "Twirly", "Vortex", "Fire", "Direction",
             "Direction Normalized", "Jet Sideways"]
PS2_ANIM_CODES = [0, 1, 2, 3, 4, 5, 6, 7, 11]
PS2_TYPES = ["Line", "Star", "Shaded Sphere", "Faded Sphere", "Shaded & Faded Sphere", "Bubble", "Motion Polygon",
             "TriPolygon", "QuadPolygon", "Cube", "TetraHedron", "Textured TriPolygon", "Textured QuadPolygon",
             "Lens Convex", "Lens Concave", "Lens Fade", "Lens Darken Fade", "Lens Bubble"]
PS2_TYPE_CODES = [0, 1, 2, 3, 4, 5, 6, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18]
OPACITY_MAPS = ["Constant", "Fade Out Sharp", "Fade Out", "Fade In", "Fade In and Out", "Oscillate"]
COLOR_MAPS = ["Birth to Death", "Origin to Death", "Birth to Origin", "Origin Constant"]
PT_TRANSFER = ["Composite", "Screen", "Add", "Black Matte"]

PS2_DEFS = dict(PT_RATE="(birthRate * 60.0)", PT_LIFE="longevity", PT_PROD="vec3(cc_lp(producerPosition), 0.0)",
                PT_PRAD="(vec3(radiusX, radiusY, 0.0) * aurea.layer.x / 1920.0)", PT_EXTRA="extra", PT_EXA="0.0",
                PT_VEL="(velocity * 0.3125 * aurea.layer.x)", PT_GRAV="(gravity * 0.46875 * aurea.layer.x)",
                PT_RES="resistance", PT_DIR="direction", PT_ANIM="pt_anim(animation)", PT_TW="(1.5 + direction)",
                PT_TWK="(resistance * 0.06)", PT_3D="0", PT_DELAY="0.0", PT_GAX="vec3(0.0, 1.0, 0.0)",
                PT_DAX="vec3(0.0, -1.0, 0.0)", PT_SEED="0.0", PT_OSC="(0.02 * aurea.layer.x)",
                PT_ALPHA_INHERIT="(sourceAlphaInheritance > 0.5 && cc_i(colorMap) != 3)",
                PT_BSIZE="birthSize", PT_DSIZE="deathSize", PT_SVAR="(sizeVariation * 0.01)",
                PT_RSCALE="(aurea.layer.x / 1920.0)", PT_CMAP="cc_i(colorMap)", PT_OPMAP="cc_i(opacityMap)",
                PT_MATTE="(cc_i(transferMode) == 3)")

PS2_GET = r"""
vec4 pt_tex(vec2 q_u, PtP q_q) { return texture(aurea_source, cc_pu(q_q.p0 + q_u * q_q.r)); }
bool pt_get(float q_i, out PtP q_q, bool q_full) {
    vec3 q_pos, q_vel, q_p0; float q_a01; vec4 q_h;
    q_q.c = vec2(0.0); q_q.v = vec2(0.0); q_q.r = 0.0; q_q.col = vec3(0.0); q_q.al = 0.0; q_q.R = mat3(1.0);
    q_q.p0 = vec2(0.0); q_q.h = vec4(0.0); q_q.z = 0.0; q_q.dist = 0.0;
    if (!pt_state(q_i, q_pos, q_vel, q_a01, q_p0, q_h)) return false;
    q_q.c = q_pos.xy; q_q.v = q_vel.xy; q_q.r = pt_size(q_a01, q_h); q_q.p0 = q_p0.xy; q_q.h = q_h;
    if (!q_full) return true;
    vec4 q_cl = pt_color(q_a01, q_p0);
    q_q.col = q_cl.rgb; q_q.al = maxOpacity * 0.01 * pt_opmap(q_a01) * q_cl.a;
    float q_age = q_a01 * pt_life();
    q_q.R = pt_rmat(pt_sph(q_h.zw), q_h.x * 6.2831853 + (q_h.y - 0.5) * 6.0 * q_age);
    return true;
}
"""

PS2_FINAL = r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_p = cc_lp(uv);
    vec4 q_bits = texelFetch(ptc, ivec2(uv * vec2(textureSize(ptc, 0))), 0);
    int q_n = pt_count(); float q_i0 = pt_i0();
    int q_ty = pt_type(particleType); int q_tm = cc_i(transferMode);
    vec3 q_l = normalize(vec3(-0.6, -0.8, 1.2));
    vec4 q_acc = vec4(0.0);
    for (int q_b = 0; q_b < PT_NB; ++q_b) {
        if (q_b * PT_BLOCK >= q_n) break;
        if (!pt_block_on(q_bits, q_b)) continue;
        for (int q_k = 0; q_k < PT_BLOCK; ++q_k) {
            int q_j = q_b * PT_BLOCK + q_k;
            if (q_j >= q_n) break;
            PtP q_q;
            if (!pt_get(q_i0 + float(q_j), q_q, false)) continue;
            if (length(q_p - q_q.c) > pt_bound(q_q.r, q_q.v, q_ty)) continue;
            pt_get(q_i0 + float(q_j), q_q, true);
            q_acc = pt_mix(q_acc, pt_shape(q_p, q_q, q_ty, q_l), q_tm);
        }
    }
    return q_acc;
}
"""


def particle_systems():
    pre = _defs(PS2_DEFS) + _table("pt_anim", PS2_ANIM_CODES) + _table("pt_type", PS2_TYPE_CODES)
    lib = pre + PT_LIB + PT_STRUCT + PS2_GET + PT_SHAPES
    g = G()
    g.add(lib + _cull_body("pt_type(particleType)"), "ptc", 0.125, None)
    return g.final(lib + PS2_FINAL, ["ptc"])


def ps2_params():
    return [F("birthRate", "Birth Rate", 2, 0, 50), static(F("longevity", "Longevity (sec)", 1.5, 0.02, 30)),
            PT("producerPosition", "Position"), F("radiusX", "Radius X", 10, 0, 2000),
            F("radiusY", "Radius Y", 10, 0, 2000),
            E("animation", "Animation", PS2_ANIMS), F("velocity", "Velocity", 1, -20, 20),
            F("inheritVelocity", "Inherit Velocity %", 0, -100, 100), F("gravity", "Gravity", 0.5, -10, 10),
            F("resistance", "Resistance", 0, 0, 100), A("direction", "Direction", 0), F("extra", "Extra", 1, 0, 10),
            E("particleType", "Particle Type", PS2_TYPES, 3), F("birthSize", "Birth Size", 10, 0, 400),
            F("deathSize", "Death Size", 3, 0, 400), F("sizeVariation", "Size Variation", 30, 0, 100),
            E("opacityMap", "Opacity Map", OPACITY_MAPS, 2), F("maxOpacity", "Max Opacity", 75, 0, 100),
            B("sourceAlphaInheritance", "Source Alpha Inheritance", False),
            E("colorMap", "Color Map", COLOR_MAPS), C("birthColor", "Birth Color", "#FFE14D"),
            C("deathColor", "Death Color", "#B3200A"), E("transferMode", "Transfer Mode", PT_TRANSFER)]


# ---------------------------------------------------------------- Particle World
PW_ANIMS = ["Explosive", "Direction Axis", "Cone Axis", "Viscouse", "Twirl", "Twirly", "Vortex", "Fire",
            "Jet Sideways", "Fractal Omni", "Fractal Uni"]
PW_ANIM_CODES = [0, 12, 13, 14, 2, 3, 4, 5, 11, 15, 16]
PW_TYPES = ["Line", "Star", "Shaded Sphere", "Faded Sphere", "Darkened & Faded Sphere", "Bubble", "Motion Polygon",
            "Motion Square", "TriPolygon", "QuadPolygon", "Textured TriPolygon", "Textured QuadPolygon",
            "Tetrahedron", "Cube", "Lens Convex", "Lens Concave", "Lens Fade", "Lens Darken Fade", "Lens Bubble",
            "Textured Square", "Textured Disc", "Textured Faded Disc"]
PW_TYPE_CODES = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 12, 13, 11, 10, 14, 15, 16, 17, 18, 19, 20, 21]

PW_DEFS = dict(PT_RATE="(birthRate * 60.0)", PT_LIFE="longevity",
               PT_PROD="(pw_C() + vec3(producerX, producerY, producerZ) * pw_W())",
               PT_PRAD="(vec3(radiusX, radiusY, radiusZ) * pw_W())", PT_EXTRA="extra", PT_EXA="extraAngle",
               PT_VEL="(velocity * 0.5 * pw_W())", PT_GRAV="(gravity * 0.6 * pw_W())", PT_RES="resistance",
               PT_DIR="0.0", PT_ANIM="pt_anim(animation)", PT_TW="(1.5 + extraAngle)",
               PT_TWK="(max(extra, 0.0) * 0.5)", PT_3D="1", PT_DELAY="(delayParticleRelease * 0.01)",
               PT_GAX="pw_gax()", PT_DAX="pw_dax()", PT_SEED="0.0", PT_OSC="(0.02 * pw_W())",
               PT_FLOOR="cc_i(floorIs)", PT_FLOOR_Y="pw_floor()", PT_BOUNCE="(bounceAmount * 0.01)",
               PT_BRAND="(bounceRandom * 0.01)", PT_BSPREAD="(bounceSpread * 0.01)", PT_POST="1",
               PT_BSIZE="birthSize", PT_DSIZE="deathSize", PT_SVAR="(sizeVariation * 0.01)",
               PT_RSCALE="(0.5 * pw_W())", PT_CMAP="(cc_i(colorMap) - 1)", PT_CUSTOM="customColorMap",
               PT_OPMAP="(cc_i(opacityMap) - 1)", PT_OPCURVE="customOpacityMap", PT_MATTE="(cc_i(transferMode) == 3)",
               PT_ALIGN="(alignToDirection > 0.5)")

PW_PRE = r"""
vec3 pw_C() { return vec3(aurea.layer.xy * 0.5, 0.0); }
float pw_W() { return aurea.layer.x; }
vec3 pw_nrm(vec3 q_v, vec3 q_d) { return dot(q_v, q_v) > 1e-8 ? normalize(q_v) : q_d; }
vec3 pw_gax() { return pw_nrm(vec3(gravityX, gravityY, gravityZ), vec3(0.0, 1.0, 0.0)); }
vec3 pw_dax() { return pw_nrm(vec3(directionX, directionY, directionZ), vec3(0.0, -1.0, 0.0)); }
vec3 pw_light() { return pw_nrm(vec3(lightX, lightY, lightZ), vec3(0.0, -1.0, 0.0)); }
float pw_floor() { return aurea.layer.y * 0.5 + floorLevel * pw_W(); }
// Render Particles / Render Animation options
bool pt_post(inout vec3 q_pos, inout vec3 q_vel) {
    float q_Fy = pw_floor();
    int q_rp = cc_i(renderParticles);
    if (q_rp == 1 && q_pos.y > q_Fy + 0.5) return false;
    if (q_rp == 2 && q_pos.y < q_Fy - 0.5) return false;
    int q_ra = cc_i(renderAnimation);
    if (q_ra == 1) { q_pos.y = 2.0 * q_Fy - q_pos.y; q_vel.y = -q_vel.y; }
    else if (q_ra == 2) {
        vec3 q_L = -pw_light();
        if (q_L.y < 1e-3) return false;
        q_pos += q_L * ((q_Fy - q_pos.y) / q_L.y);
        q_vel -= q_L * (q_vel.y / q_L.y);
    }
    return true;
}
// own camera: orbit about the environment centre (Rotation X turns left / right, Y up / down, Z banks)
mat3 pw_cam() { return cc_ry(cameraRotationX) * cc_rx(-cameraRotationY) * cc_rz(cameraRotationZ); }
float pw_f() { return pw_W() * 0.5 / tan(clamp(cameraFov, 0.02, 3.0) * 0.5); }
// the camera keeps the centre plane at a constant size when FOV changes (a dolly zoom, as in Particle World)
float pw_D() { return max(cameraDistance, 0.05) * 0.5 * pw_f(); }
bool pw_scene_on() {
#ifdef AUREA_SCENE3D
    return aurea_layer_valid(aeCamera);
#else
    return false;
#endif
}
// world (layer px, z away) -> layer px on screen, perspective scale, depth (px) and camera distance (px)
bool pw_project(vec3 q_pos, out vec2 q_sp, out float q_sc, out float q_z, out float q_dist) {
    q_sp = vec2(0.0); q_sc = 0.0; q_z = 0.0; q_dist = 0.0;
#ifdef AUREA_SCENE3D
    if (pw_scene_on()) {
        // AE world: x, y comp px of the layer plane, z away from the default camera (a 2D-placed layer)
        vec2 q_c0 = aurea_comp_px(vec2(0.0));
        mat2 q_J = mat2(aurea_comp_px(vec2(1.0, 0.0)) - q_c0, aurea_comp_px(vec2(0.0, 1.0)) - q_c0);
        mat2 q_Jl = q_J * mat2(1.0 / aurea.region.z, 0.0, 0.0, 1.0 / aurea.region.w);
        float q_s = sqrt(abs(determinant(q_Jl)));
        vec3 q_w = vec3(q_c0 + q_J * aurea_uv_from_layer(q_pos.xy / aurea.layer.xy), q_pos.z * q_s);
        vec3 q_cp = aurea_world_to_comp(q_w);
        if (q_cp.z < 1.0) return false;
        q_sp = cc_lp(inverse(q_J) * (q_cp.xy - q_c0));
        q_sc = aurea.lens.w / q_cp.z;
        q_z = q_cp.z / max(q_s, 1e-4);
        q_dist = length(q_w - aurea_camera_position());
        return true;
    }
#endif
    vec3 q_q = transpose(pw_cam()) * (q_pos - pw_C());
    q_z = q_q.z + pw_D();
    if (q_z < pw_f() * 0.01) return false;
    q_sc = pw_f() / q_z;
    q_sp = pw_C().xy + q_q.xy * q_sc;
    q_dist = q_z;
    return true;
}
vec4 pt_tex(vec2 q_u, PtP q_q) {
    float q_sd = clamp(1.0 - scatter / 150.0, 0.1, 1.0);
    vec2 q_ctr = 0.5 + (q_q.h.zw - 0.5) * (1.0 - q_sd);
    if (textureLayer_connected) {
        vec2 q_ts = vec2(textureSize(textureLayer, 0));
        return texture(textureLayer, q_ctr + q_u * 0.5 * q_sd * vec2(min(q_ts.x, q_ts.y)) / q_ts);
    }
    vec2 q_a = vec2(min(aurea.layer.x, aurea.layer.y)) / aurea.layer.xy;
    return texture(aurea_source, cc_pu((q_ctr + q_u * 0.5 * q_sd * q_a) * aurea.layer.xy));
}
bool pt_get(float q_i, out PtP q_q, bool q_full) {
    vec3 q_pos, q_vel, q_p0; float q_a01; vec4 q_h;
    q_q.c = vec2(0.0); q_q.v = vec2(0.0); q_q.r = 0.0; q_q.col = vec3(0.0); q_q.al = 0.0; q_q.R = mat3(1.0);
    q_q.p0 = vec2(0.0); q_q.h = vec4(0.0); q_q.z = 0.0; q_q.dist = 0.0;
    if (!pt_state(q_i, q_pos, q_vel, q_a01, q_p0, q_h)) return false;
    vec2 q_sp; float q_sc; float q_z; float q_ds;
    if (!pw_project(q_pos, q_sp, q_sc, q_z, q_ds)) return false;
    vec2 q_s2; float q_sc2; float q_z2; float q_d2;
    vec2 q_vs = pw_project(q_pos + q_vel * 0.02, q_s2, q_sc2, q_z2, q_d2) ? (q_s2 - q_sp) / 0.02 : vec2(0.0);
    q_q.c = q_sp; q_q.v = q_vs; q_q.r = pt_size(q_a01, q_h) * q_sc; q_q.p0 = q_p0.xy; q_q.h = q_h;
    q_q.z = q_z; q_q.dist = q_ds;
    if (!q_full) return true;
    vec4 q_cl = pt_color(q_a01, q_p0);
    vec3 q_col = q_cl.rgb;
    float q_al = maxOpacity * 0.01 * pt_opmap(q_a01) * q_cl.a;
    // approximated volume shade: darker deeper along the light's travel through the cloud
    float q_ext = max(max(max(radiusX, radiusY), radiusZ) * pw_W(), abs(velocity) * 0.5 * pw_W() * pt_life() * 0.5) + 1.0;
    float q_dl = dot(q_pos - PT_PROD, -pw_light()) / q_ext;
    q_col *= mix(1.0, 0.3 + 0.7 * clamp(0.5 - 0.5 * q_dl, 0.0, 1.0), clamp(volumeShade * 0.01, 0.0, 1.0));
    int q_dc = cc_i(depthCue);
    if (q_dc > 0) {
        float q_cue = 1.0 - exp(-max(q_z, 0.0) / pw_W() * max(depthCueDistance, 0.0) * 0.25);
        if (q_dc == 1) q_al *= 1.0 - q_cue; else q_col = mix(q_col, fogColor.rgb, q_cue);
    }
    q_q.col = q_col; q_q.al = q_al;
    float q_age = q_a01 * pt_life();
    vec3 q_ax = vec3(rotationAxisX, rotationAxisY, rotationAxisZ);
    q_ax = dot(q_ax, q_ax) > 1e-6 ? q_ax : pt_sph(q_h.zw);
    float q_rot = initialRotation * 0.01 * q_h.x * 6.2831853 + rotationSpeed * (q_h.y < 0.5 ? -1.0 : 1.0) * (0.5 + q_h.z) * q_age;
    q_q.R = pt_rmat(q_ax, q_rot);
    if (!pw_scene_on()) q_q.R = transpose(pw_cam()) * q_q.R;
    return true;
}
"""

PW_FINAL = r"""
float pw_line(float q_d) { return clamp(1.0 - abs(q_d) * aurea.layer.z, 0.0, 1.0); }
// guides: floor grid, horizon and the producer position (own camera only)
vec4 pw_grid(vec2 q_p) {
    if (cc_i(grid) == 0 || pw_scene_on()) return vec4(0.0);
    mat3 q_R = pw_cam(); float q_f = pw_f(); vec2 q_C = pw_C().xy;
    vec3 q_rd = q_R * normalize(vec3(q_p - q_C, q_f));
    vec3 q_ro = pw_C() - q_R * vec3(0.0, 0.0, pw_D());
    float q_a = 0.0;
    float q_hz = (q_p.x - q_C.x) * q_R[0].y + (q_p.y - q_C.y) * q_R[1].y + q_f * q_R[2].y;
    q_a = max(q_a, 0.5 * pw_line(q_hz / max(length(vec2(q_R[0].y, q_R[1].y)), 1e-4)));
    float q_Fy = pw_floor();
    if (abs(q_rd.y) > 1e-4) {
        float q_t = (q_Fy - q_ro.y) / q_rd.y;
        if (q_t > 0.0) {
            vec3 q_hp = q_ro + q_rd * q_t;
            vec2 q_g = (q_hp.xz - pw_C().xz) / pw_W() * 10.0;
            vec2 q_fw = fwidth(q_g);
            vec2 q_gl = abs(fract(q_g + 0.5) - 0.5) / max(q_fw, vec2(1e-4));
            float q_in = step(abs(q_g.x), 10.0) * step(abs(q_g.y), 10.0);
            q_a = max(q_a, 0.45 * q_in * (1.0 - clamp(min(q_gl.x, q_gl.y), 0.0, 1.0)));
        }
    }
    vec2 q_sp; float q_sc; float q_z; float q_ds;
    if (pw_project(PT_PROD, q_sp, q_sc, q_z, q_ds)) {
        vec2 q_d = abs(q_p - q_sp);
        float q_x = min(q_d.x, q_d.y) < 0.75 / aurea.layer.z && max(q_d.x, q_d.y) < 12.0 * aurea.layer.x / 1920.0 ? 1.0 : 0.0;
        q_a = max(q_a, q_x);
    }
    return vec4(vec3(0.75, 0.85, 1.0) * q_a, q_a);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_p = cc_lp(uv);
    vec4 q_bits = texelFetch(ptc, ivec2(uv * vec2(textureSize(ptc, 0))), 0);
    int q_n = pt_count(); float q_i0 = pt_i0();
    int q_ty = pt_type(particleType); int q_tm = cc_i(transferMode);
    vec3 q_lw = pw_light();
    vec3 q_l = pw_scene_on() ? vec3(q_lw.xy, -q_lw.z) : transpose(pw_cam()) * q_lw;
    if (!pw_scene_on()) q_l.z = -q_l.z;
    q_l = normalize(q_l);
    bool q_occ = false; float q_sd = 1e30;
#ifdef AUREA_DEPTH_VALID
    if (occludeWithSceneDepth > 0.5 && pw_scene_on() && AUREA_DEPTH_VALID) { q_occ = true; q_sd = aurea_depth(uv); }
#endif
    vec4 q_acc = vec4(0.0); float q_rev = 1.0; vec4 q_sum = vec4(0.0);
    for (int q_b = 0; q_b < PT_NB; ++q_b) {
        if (q_b * PT_BLOCK >= q_n) break;
        if (!pt_block_on(q_bits, q_b)) continue;
        for (int q_k = 0; q_k < PT_BLOCK; ++q_k) {
            int q_j = q_b * PT_BLOCK + q_k;
            if (q_j >= q_n) break;
            PtP q_q;
            if (!pt_get(q_i0 + float(q_j), q_q, false)) continue;
            if (length(q_p - q_q.c) > pt_bound(q_q.r, q_q.v, q_ty)) continue;
            if (q_occ && q_q.dist > q_sd) continue;
            pt_get(q_i0 + float(q_j), q_q, true);
            vec4 q_c = pt_shape(q_p, q_q, q_ty, q_l);
            if (q_tm == 0 || q_tm == 3) {
                // weighted blended order-independent transparency (nearer weighs more)
                float q_zn = clamp(q_q.z / (pw_W() * 6.0), 0.0, 1.0);
                float q_w = q_c.a * max(0.01, 3000.0 * pow(1.0 - q_zn, 3.0));
                q_acc += q_c * q_w; q_rev *= 1.0 - q_c.a;
            } else q_sum = pt_mix(q_sum, q_c, q_tm);
        }
    }
    vec4 q_pt;
    if (q_tm == 0 || q_tm == 3) { float q_a = 1.0 - q_rev; q_pt = q_acc.a > 1e-6 ? vec4(q_acc.rgb / q_acc.a * q_a, q_a) : vec4(0.0); }
    else q_pt = q_sum;
    vec4 q_g = pw_grid(q_p);
    q_pt = q_g + q_pt * (1.0 - q_g.a);
    return compositeWithOriginal > 0.5 ? q_pt + q_src * (1.0 - q_pt.a) : q_pt;
}
"""


def particle_world():
    pre = _defs(PW_DEFS) + _table("pt_anim", PW_ANIM_CODES) + _table("pt_type", PW_TYPE_CODES)
    lib = pre + PT_STRUCT + PW_PRE.split("vec4 pt_tex")[0] + PT_LIB + \
        "vec4 pt_tex" + PW_PRE.split("vec4 pt_tex")[1] + PT_SHAPES
    g = G()
    g.add(lib + _cull_body("pt_type(particleType)"), "ptc", 0.125, None)
    return g.final(lib + PW_FINAL, ["ptc"])


def pw_params():
    o = lambda p: static(p)  # noqa: E731  Options-dialog settings are static in Particle World
    return [E("grid", "Grid", ["Off", "On"]), F("floorLevel", "Floor", 0.5, -10, 10),
            F("birthRate", "Birth Rate", 0.5, 0, 50), static(F("longevity", "Longevity (sec)", 1, 0.02, 30)),
            F("producerX", "Position X", 0, -10, 10), F("producerY", "Position Y", 0, -10, 10),
            F("producerZ", "Position Z", 0, -10, 10), F("radiusX", "Radius X", 0.025, 0, 10),
            F("radiusY", "Radius Y", 0.025, 0, 10), F("radiusZ", "Radius Z", 0.025, 0, 10),
            E("animation", "Animation", PW_ANIMS), F("velocity", "Velocity", 1, -20, 20),
            F("inheritVelocity", "Inherit Velocity %", 0, -100, 100), F("gravity", "Gravity", 0.5, -10, 10),
            F("resistance", "Resistance", 0, 0, 100), F("extra", "Extra", 0.5, 0, 10),
            A("extraAngle", "Extra Angle", 0, -3600, 3600),
            E("particleType", "Particle Type", PW_TYPES, 0), LI("textureLayer", "Texture Layer"),
            F("scatter", "Scatter", 0, 0, 100), E("textureTime", "Texture Time", ["Birth", "Current", "From Start"], 1),
            B("alignToDirection", "Align to direction", False), F("rotationSpeed", "Rotation Speed", 2, -100, 100),
            F("initialRotation", "Initial Rotation", 100, 0, 100), F("birthSize", "Birth Size", 0.025, 0, 2),
            F("deathSize", "Death Size", 0.025, 0, 2), F("sizeVariation", "Size Variation", 50, 0, 100),
            F("maxOpacity", "Max Opacity", 75, 0, 100),
            E("colorMap", "Color Map", ["Custom"] + COLOR_MAPS, 1),
            vis(GR("customColorMap", "Custom Color Map"), "colorMap", 0),
            C("birthColor", "Birth Color", "#FFD24D"), C("deathColor", "Death Color", "#B31A00"),
            F("volumeShade", "Volume Shade (approx.)", 0, 0, 100),
            E("transferMode", "Transfer Mode", PT_TRANSFER),
            LY("aeCamera", "AE Camera", accept=("camera",)),
            F("cameraDistance", "Distance", 2, 0.05, 50), A("cameraRotationX", "Rotation X", 0),
            A("cameraRotationY", "Rotation Y", 0), A("cameraRotationZ", "Rotation Z", 0),
            A("cameraFov", "FOV", 50, 1, 170),
            o(E("opacityMap", "Opacity Map", ["Custom"] + OPACITY_MAPS, 3)),
            vis(CV("customOpacityMap", "Custom Opacity Map"), "opacityMap", 0),
            o(E("renderParticles", "Render Particles", ["Full Render", "Above Floor", "On/Under Floor"])),
            o(E("renderAnimation", "Render Animation", ["Standard", "Reflected on Floor", "Projected on Floor"])),
            o(E("depthCue", "Depth Cue", ["Disabled", "Fade", "Fog"])),
            vis(o(C("fogColor", "Fog Color", "#808A99")), "depthCue", 2),
            o(F("depthCueDistance", "Depth Cue Distance", 1, 0, 20)),
            o(E("floorIs", "Floor is", ["Ignored", "Ice", "Glue", "Bounce"])),
            vis(o(F("bounceAmount", "Bounce Amount", 50, 0, 100)), "floorIs", 3),
            vis(o(F("bounceRandom", "Bounce Random", 20, 0, 100)), "floorIs", 3),
            vis(o(F("bounceSpread", "Bounce Spread", 20, 0, 100)), "floorIs", 3),
            o(F("delayParticleRelease", "Delay Particle Release", 0, 0, 100)),
            o(B("compositeWithOriginal", "Composite with Original (2D)", False)),
            o(F("gravityX", "Gravity Direction X", 0, -1, 1)), o(F("gravityY", "Gravity Direction Y", 1, -1, 1)),
            o(F("gravityZ", "Gravity Direction Z", 0, -1, 1)),
            o(F("directionX", "Direction Axis X", 0, -1, 1)), o(F("directionY", "Direction Axis Y", -1, -1, 1)),
            o(F("directionZ", "Direction Axis Z", 0, -1, 1)),
            o(F("lightX", "Light Direction X", -0.5, -1, 1)), o(F("lightY", "Light Direction Y", -1, -1, 1)),
            o(F("lightZ", "Light Direction Z", -0.6, -1, 1)),
            o(F("rotationAxisX", "Rotation Axis X", 1, -1, 1)), o(F("rotationAxisY", "Rotation Axis Y", 1, -1, 1)),
            o(F("rotationAxisZ", "Rotation Axis Z", 1, -1, 1)),
            o(B("occludeWithSceneDepth", "Occlude with Scene Depth", False))]


# ---------------------------------------------------------------- Mr. Mercury
MM_ANIMS = ["Explosive", "Fractal Explosive", "Twirl", "Twirly", "Vortex", "Fire", "Direction",
            "Direction Normalized", "Bi-Directional", "Bi-Directional Normalized", "Jet", "Jet Sideways"]
MM_DEFS = dict(PT_RATE="(birthRate * 60.0)", PT_LIFE="longevity", PT_PROD="vec3(cc_lp(producer), 0.0)",
               PT_PRAD="(vec3(radiusX, radiusY, 0.0) * aurea.layer.x / 1920.0)", PT_EXTRA="extra", PT_EXA="0.0",
               PT_VEL="(velocity * 0.3125 * aurea.layer.x)", PT_GRAV="(gravity * 0.46875 * aurea.layer.x)",
               PT_RES="resistance", PT_DIR="direction", PT_ANIM="cc_i(animation)", PT_TW="(1.5 + direction)",
               PT_TWK="(resistance * 0.06)", PT_3D="0", PT_DELAY="0.0", PT_GAX="vec3(0.0, 1.0, 0.0)",
               PT_DAX="vec3(0.0, -1.0, 0.0)", PT_SEED="0.0", PT_OSC="(0.02 * aurea.layer.x)",
               PT_BSIZE="blobBirthSize", PT_DSIZE="blobDeathSize", PT_SVAR="0.3",
               PT_RSCALE="(1.3 * aurea.layer.x / 1920.0)", PT_CMAP="3", PT_OPMAP="0", PT_NO_COLOR="1")

MM_GET = r"""
bool pt_get(float q_i, out PtP q_q, bool q_full) {
    vec3 q_pos, q_vel, q_p0; float q_a01; vec4 q_h;
    q_q.c = vec2(0.0); q_q.v = vec2(0.0); q_q.r = 0.0; q_q.col = vec3(0.0); q_q.al = 0.0; q_q.R = mat3(1.0);
    q_q.p0 = vec2(0.0); q_q.h = vec4(0.0); q_q.z = 0.0; q_q.dist = 0.0;
    if (!pt_state(q_i, q_pos, q_vel, q_a01, q_p0, q_h)) return false;
    q_q.c = q_pos.xy; q_q.r = max(pt_size(q_a01, q_h), 0.5) * 2.6; q_q.p0 = q_p0.xy; q_q.h = vec4(q_a01, q_h.yzw);
    return true;
}
float mm_imap(float q_t) {
    int q_m = cc_i(influenceMap);
    if (q_m == 0) return 1.0 - q_t;
    if (q_m == 1) return q_t;
    if (q_m == 2) return sin(3.14159265 * q_t);
    if (q_m == 3) return 1.0 - smoothstep(0.7, 1.0, q_t);
    return 1.0;
}
"""

MM_FINAL = r"""
vec4 aurea_main(vec2 uv) {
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
            PtP q_q;
            if (!pt_get(q_i0 + float(q_j), q_q, false)) continue;
            float q_r = q_q.r / 2.6;
            vec2 q_d = q_p - q_q.c;
            float q_d2 = dot(q_d, q_d);
            if (q_d2 > 6.76 * q_r * q_r) continue;
            float q_a01 = q_q.h.x;
            float q_e = q_inf * mm_imap(q_a01) * exp(-q_d2 / (q_r * q_r)) * smoothstep(0.0, 0.04, q_a01) * (1.0 - smoothstep(0.92, 1.0, q_a01));
            q_F += vec3(q_e, -2.0 * q_e * q_d / (q_r * q_r));
            vec4 q_o = aurea_unpremultiply(texture(aurea_source, cc_pu(q_q.p0)));
            q_cacc += vec4(q_o.rgb, 1.0) * q_e;
            q_rmax = max(q_rmax, q_r);
        }
    }
    const float q_T = 0.5;
    float q_cov = clamp((q_F.x - q_T) / max(fwidth(q_F.x), 1e-6) + 0.5, 0.0, 1.0);
    if (q_cov <= 0.0) return vec4(0.0);
    vec3 q_base = q_cacc.a > 1e-6 ? q_cacc.rgb / q_cacc.a : vec3(0.5);
    float q_x = max(q_F.x - q_T, 0.0);
    float q_G = 1.0 - exp(-3.0 * q_x);
    float q_H = q_rmax * 0.9;
    vec2 q_gh = q_H * 0.5 / sqrt(max(q_G, 0.012)) * 3.0 * exp(-3.0 * q_x) * q_F.yz;
    vec3 q_nrm = normalize(vec3(-q_gh, 1.0));
    // liquid metal (v4): the CycoreFX light model for the diffuse part, a sharp studio environment plus the layer
    // around the blob for the reflection, coloured by the layer for Metal and white at grazing angles
    vec3 q_rr = reflect(vec3(0.0, 0.0, -1.0), q_nrm);
    vec3 q_lay = aurea_unpremultiply(texture(aurea_source, uv + aurea_px_to_uv(q_rr.xy * q_H * 3.0))).rgb;
    float q_rough = clamp(roughness * 0.01, 0.0, 1.0);
    vec3 q_env = mix(pr_envr(q_rr, q_rough * 0.6), q_lay * 1.3, 0.3);
    float q_mt = clamp(metal * 0.01, 0.0, 1.0);
    vec3 q_f0 = mix(vec3(0.04), mix(vec3(0.82), q_base, 0.55), q_mt);
    vec3 q_fr = pr_fres3(max(q_nrm.z, 0.0), q_f0);
    vec3 q_dif = cc_light(q_base, q_nrm, q_p) * (1.0 - 0.93 * q_mt);
    vec3 q_k = normalize(vec3(-0.55, -0.62, 0.56));
    float q_gl = pow(max(dot(q_rr, q_k), 0.0), mix(400.0, 20.0, q_rough)) * mix(6.0, 0.6, q_rough);
    vec3 q_col = q_dif + q_env * q_fr * specular * 0.0125 + vec3(q_gl) * specular * 0.01;
    return vec4(q_col, 1.0) * q_cov;
}
"""


def mr_mercury():
    pre = _defs(MM_DEFS)
    lib = pre + PT_LIB + PT_STRUCT + MM_GET + "float pt_bound(float q_r, vec2 q_v, int q_ty) { return q_r + 2.0; }\n" + \
        "bool pt_block_on(vec4 q_bits, int q_b) { float q_ch = q_bits[q_b / 8]; " \
        "return mod(floor(q_ch / exp2(float(q_b % 8)) + 1e-3), 2.0) > 0.5; }\n"
    g = G()
    g.add(lib + _cull_body("0"), "ptc", 0.125, None)
    return g.final(lib + light_eval() + MM_FINAL, ["ptc"])


# ====================================================================== field effects
BUBBLES = r"""
// v4: soap / glass bubbles with refraction, Fresnel reflection of a studio environment plus the layer around the
// bubble, thin-film interference whose thickness drains downward and swirls, two-lobe highlights and a contact
// shadow-free analytic edge. Radius and spacing follow Bubble Size; Bubble Amount is the fill probability.
float bb_r0() { return max(bubbleSize, 0.05) * 30.0 * aurea.layer.x / 1920.0; }
vec4 bb_one(vec2 q_p, vec2 q_cell, float q_cs, float q_layer, float q_rise) {
    vec3 q_h = q_hash3(vec3(q_cell, 71.0 + q_layer * 13.0));
    vec3 q_h2 = q_hash3(vec3(q_cell, 191.0 + q_layer * 7.0));
    if (q_h.z > clamp(bubbleAmount * 0.01, 0.0, 1.0) * 0.8) return vec4(0.0);
    float q_s = aurea.layer.x / 1920.0;
    float q_r = bb_r0() * mix(0.35, 1.0, q_h2.x * q_h2.x) * (q_layer > 0.5 ? 0.55 : 1.0);
    float q_t = aurea.time.x;
    float q_ph = 6.2831853 * (wobbleFrequency * q_t * mix(0.7, 1.3, q_h.x) + q_h2.y);
    vec2 q_wob = vec2(sin(q_ph), 0.35 * sin(q_ph * 1.7 + 1.3)) * wobbleAmplitude * q_s;
    vec2 q_c = (q_cell + 0.5 + (q_h.xy - 0.5) * 0.55) * q_cs + q_wob;
    q_c.y -= q_rise;
    vec2 q_d = q_p - q_c;
    // gentle shape wobble (squash along the motion, two-lobe ripple)
    float q_an = atan(q_d.y, q_d.x);
    float q_rr = q_r * (1.0 + 0.035 * clamp(wobbleAmplitude / 20.0, 0.0, 2.0) * sin(2.0 * q_an + q_ph * 2.0));
    float q_dl = length(q_d);
    if (q_dl > q_rr + 2.0) return vec4(0.0);
    float q_pw = 1.0 / aurea.layer.z;
    float q_edge = clamp((q_rr - q_dl) / q_pw + 0.5, 0.0, 1.0);
    vec2 q_xy = q_d / q_rr;
    float q_x2 = min(dot(q_xy, q_xy), 1.0);
    vec3 q_n = vec3(q_xy, sqrt(max(1.0 - q_x2, 0.0)));
    float q_nv = q_n.z;
    vec4 q_under = texture(aurea_source, cc_pu(q_c));
    if (q_under.a <= 0.001) return vec4(0.0);
    vec3 q_base = aurea_unpremultiply(q_under).rgb;
    // film thickness: thick at the bottom (drainage), thin at the top, with a slow swirl
    float q_sw = pr_snoise(vec3(q_xy * 1.6 + q_h.xy * 7.0, q_t * 0.35 + q_h.z * 9.0));
    float q_nm = mix(260.0, 820.0, clamp(0.5 + 0.45 * q_xy.y + 0.22 * q_sw, 0.0, 1.0));
    vec3 q_film = pr_thinfilm(q_nv, q_nm);
    float q_F = pr_fres(q_nv, 0.04);
    vec3 q_rv = reflect(vec3(0.0, 0.0, -1.0), q_n);
    vec3 q_env = pr_envr(q_rv, 0.04);
    vec3 q_col;
    float q_a;
    if (cc_i(reflectionType) == 0) {
        // Inverse Reflection: a small, inverted view of the layer through the bubble (thick-lens refraction)
        vec3 q_ref = aurea_unpremultiply(texture(aurea_source, cc_pu(q_c - q_d * 0.75))).rgb;
        q_col = mix(q_ref, q_base, 0.25) * (1.0 - q_F) + q_env * q_F * mix(vec3(1.0), q_film * 2.0, 0.7);
        q_a = 1.0;
    } else {
        // World Reflection: the layer around the bubble mirrored on its surface, mixed with the studio light
        vec3 q_wr = aurea_unpremultiply(texture(aurea_source, cc_pu(q_c + q_rv.xy * q_rr * 2.2))).rgb;
        vec3 q_refl = mix(q_wr, q_env, 0.45);
        q_col = q_refl * mix(vec3(1.0), q_film * 2.0, 0.75) * (0.35 + 0.65 * q_F) + q_base * 0.12 * q_nv;
        q_a = 1.0;
    }
    // highlights from the key softbox and a small bounce from below
    vec3 q_k = normalize(vec3(-0.55, -0.62, 0.56));
    float q_sp = pow(max(dot(q_rv, q_k), 0.0), 220.0) * 9.0 + pow(max(dot(q_rv, normalize(vec3(0.45, 0.7, 0.55))), 0.0), 60.0) * 1.2;
    q_col += vec3(q_sp);
    float q_x = sqrt(q_x2);
    int q_sh = cc_i(shadingType);
    if (q_sh == 1) q_col = mix(q_col, vec3(1.0), q_x2 * q_x2 * 0.8);
    else if (q_sh == 2) q_col = mix(q_col, vec3(0.0), q_x2 * q_x2 * 0.85);
    else if (q_sh == 3) {
        // Fade Inwards: a clear soap bubble, only the rim, the film and the highlights carry opacity
        float q_lum = dot(q_col, vec3(0.2126, 0.7152, 0.0722));
        q_a = clamp(0.06 + q_F * 1.6 + pow(q_x, 6.0) * 0.6 + q_sp, 0.0, 1.0);
        q_col = q_env * q_F * q_film * 2.4 + vec3(q_sp) + mix(q_col, vec3(q_lum), 0.3) * 0.15;
        q_col /= max(q_a, 1e-3);
    } else if (q_sh == 4) q_a = 1.0 - q_x;
    q_a *= q_edge * q_under.a;
    return vec4(q_col * q_a, q_a);
}
vec4 aurea_main(vec2 uv) {
    vec2 q_p = cc_lp(uv);
    float q_s = aurea.layer.x / 1920.0;
    vec4 q_acc = vec4(0.0);
    for (int q_l = 1; q_l >= 0; --q_l) {
        float q_lay = float(q_l);
        float q_cs = max(bb_r0() * (q_l == 1 ? 1.7 : 3.0), 2.0);
        float q_rise = bubbleSpeed * 400.0 * q_s * aurea.time.x * (q_l == 1 ? 0.6 : 1.0);
        vec2 q_g = vec2(q_p.x, q_p.y + q_rise) / q_cs;
        vec2 q_base = floor(q_g);
        for (int q_j = -2; q_j <= 2; ++q_j) {
            for (int q_i = -1; q_i <= 1; ++q_i) {
                vec4 q_c = bb_one(q_p, q_base + vec2(q_i, q_j), q_cs, q_lay, q_rise);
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
    float q_nr = 1.0 + 2.0 * abs(rippling) / 6.2831853;     // rings per drop (one revolution = 3 rings)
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
                if (q_x > 1.5 || q_x < -q_nr * 1.2 - 1.0) continue;
                float q_env = exp(-q_x * q_x / (q_nr * 0.6 * q_nr * 0.6 + 0.3)) * (1.0 - q_age / q_life) / (1.0 + q_R / (60.0 * q_s));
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
    vec2 q_p = cc_lp(uv);
    vec3 q_h = dz_height(q_p);
    vec2 q_off = -q_h.yz * displacement * 0.6;
    vec4 q_c = q_warp(aurea_source, uv + aurea_px_to_uv(q_off));
    vec4 q_u = aurea_unpremultiply(q_c);
    vec3 q_n = normalize(vec3(-q_h.yz * 3.0, 1.0));
    vec3 q_lc; float q_li; vec3 q_l = cc_lightvec(q_p, q_lc, q_li);
    // shading relative to the flat surface, so still water keeps the layer's own colours
    float q_nl0 = max(q_l.z, 0.2);
    vec3 q_spec = cc_brdf(vec3(1.0), q_n, q_l, vec3(0.0, 0.0, 1.0), q_lc, q_li, 0.0, 0.0, specular * 0.01,
                          max(roughness * 0.01, 0.03), metal * 0.01)
                - cc_brdf(vec3(1.0), vec3(0.0, 0.0, 1.0), q_l, vec3(0.0, 0.0, 1.0), q_lc, q_li, 0.0, 0.0, specular * 0.01,
                          max(roughness * 0.01, 0.03), metal * 0.01);
    vec3 q_rgb = q_u.rgb * (ambient * 0.01 + diffuse * 0.01 * max(dot(q_n, q_l), 0.0) / q_nl0 * mix(vec3(1.0), q_lc * q_li, 0.5))
               + max(q_spec, vec3(0.0)) * 4.0;
    return vec4(max(q_rgb, vec3(0.0)) * q_c.a, q_c.a);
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
    vec3 q_l = cc_lvec(0.0, lightDirection, lightHeight, vec2(0.0), vec2(0.0));
    vec3 q_v = vec3(0.0, 0.0, 1.0);
    // the hair's weight: by default heavier when longer and thicker (Constant Mass keeps it fixed)
    float q_w = clamp(weight, 0.0, 4.0) * (constantMass > 0.5 ? 1.0 : sqrt(max(hairLength, 1.0) / 30.0 * max(thickness, 0.05)));
    float q_exp = mix(220.0, 4.0, clamp(roughness * 0.01, 0.0, 1.0));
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
            // hairfall map: the height map's slope tilts the hair (flat = straight out toward the viewer)
            vec2 q_g = cc_bump(hmap, cc_pu(q_root)).yz;
            q_g += vec2(q_noise(vec3(q_root * 0.05 / q_s, 1.3)), q_noise(vec3(q_root * 0.05 / q_s, 7.9))) * addNoise * 0.0004;
            vec2 q_tilt = -q_g * mapStrength + (q_h2.xy - 0.5) * 0.35;
            vec3 q_d0 = normalize(vec3(q_tilt, 1.0));
            float q_len = q_L * mix(0.7, 1.0, q_h.z);
            vec3 q_r3 = vec3(q_root, 0.0);
            vec3 q_p1 = q_r3 + q_d0 * q_len * 0.55;
            vec3 q_d2 = normalize(q_d0 * max(1.0 - q_w, 0.0) + vec3((q_h2.z - 0.5) * 0.3, 1.0, 0.0) * q_w + vec3(1e-4));
            vec3 q_p2 = q_p1 + q_d2 * q_len * 0.55;
            float q_best = 1e9; float q_bt = 0.0; vec3 q_tan = q_d0;
            vec3 q_prev = q_r3;
            for (int q_k = 1; q_k <= 6; ++q_k) {
                float q_u = float(q_k) / 6.0;
                vec3 q_cur = mix(mix(q_r3, q_p1, q_u), mix(q_p1, q_p2, q_u), q_u);
                float q_t;
                float q_d = hr_seg(q_p, q_prev.xy, q_cur.xy, q_t);
                if (q_d < q_best) { q_best = q_d; q_bt = (float(q_k - 1) + q_t) / 6.0; q_tan = normalize(q_cur - q_prev + vec3(1e-5)); }
                q_prev = q_cur;
            }
            float q_wid = max(thickness, 0.05) * q_s * mix(0.6, 0.15, q_bt);
            float q_wd = max(q_wid, 0.5 * q_pw);
            float q_cov = clamp((q_wd - q_best) / q_pw + 0.5, 0.0, 1.0) * (q_wid / q_wd);
            if (q_cov <= 0.0) continue;
            vec3 q_rcol = aurea_unpremultiply(q_rc).rgb;
            vec3 q_col = mix(hairColor.rgb, q_rcol, clamp(colorInheritance * 0.01, 0.0, 1.0));
            // Kajiya-Kay strand shading
            float q_tl = dot(q_tan, q_l);
            float q_kd = sqrt(max(1.0 - q_tl * q_tl, 0.0));
            vec3 q_hv = normalize(q_l + q_v);
            float q_th = dot(q_tan, q_hv);
            float q_ks = pow(sqrt(max(1.0 - q_th * q_th, 0.0)), q_exp);
            // v4: second, broader lobe shifted toward the root and tinted by the hair (light that crossed the
            // strand), plus root occlusion so the coat gains depth
            float q_th2 = dot(normalize(q_tan + vec3(0.0, 0.0, 0.25)), q_hv);
            float q_ks2 = pow(sqrt(max(1.0 - q_th2 * q_th2, 0.0)), q_exp * 0.25);
            float q_ao = mix(0.38, 1.0, smoothstep(0.0, 0.85, q_bt));
            q_col = q_col * (ambient * 0.01 + diffuse * 0.01 * q_kd) * q_ao + vec3(q_ks * specular * 0.01)
                  + q_col * q_ks2 * specular * 0.006 * q_ao;
            float q_a = q_cov * opacity * 0.01;
            q_acc = vec4(q_col * q_a, q_a) + q_acc * (1.0 - q_a);
        }
    }
    return q_acc + q_src * (1.0 - q_acc.a);
}
"""

VOLUME_COMMON = r"""
// perspective volume shared by Rainfall and Snowfall: a camera looking at the horizon (layer centre), depth
// slices from near to Scene Depth holding drops in proportion to their frustum area (uniform world density)
float vo_f() { return aurea.layer.x * 0.8; }
float vo_zn() { return vo_f() * 0.25; }
float vo_zf() { return max(sceneDepth * aurea.layer.x / 1920.0, vo_zn() * 1.5); }
float vo_z(int q_k, int q_K) { return mix(vo_zn(), vo_zf(), (float(q_k) + 0.5) / float(q_K)); }
float vo_ground(float q_z) {
    float q_gl = clamp(groundLevel * 0.01, 0.0, 1.0);
    float q_Hg = (1.0 - q_gl) * aurea.layer.y * 0.5 * vo_zf() / vo_f();
    return aurea.layer.y * 0.5 + q_Hg * vo_f() / q_z;
}
vec4 vo_finish(vec4 q_src, vec4 q_front, vec4 q_back) {
    if (compositeWithOriginal < 0.5) return q_front + q_back * (1.0 - q_front.a);
    if (cc_i(transferMode) == 1) {
        vec4 q_dr = q_front + q_back * (1.0 - q_src.a) * (1.0 - q_front.a);
        return vec4(max(q_src.rgb, q_dr.rgb), max(q_src.a, q_dr.a));
    }
    vec4 q_mid = q_src + q_back * (1.0 - q_src.a);
    return q_front + q_mid * (1.0 - q_front.a);
}
"""

RAIN = VOLUME_COMMON + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_p = cc_lp(uv);
    float q_s = aurea.layer.x / 1920.0;
    float q_pw = 1.0 / aurea.layer.z;
    const int q_K = 12;
    float q_f = vo_f();
    float q_ze = mix(vo_zn(), vo_zf(), clamp(embedDepth * 0.01, 0.0, 1.0));
    vec2 q_off = cc_lp(offset) - aurea.layer.xy * 0.5;
    float q_sum = 0.0;
    for (int q_k = 0; q_k < q_K; ++q_k) { float q_z = vo_z(q_k, q_K); q_sum += q_z * q_z; }
    float q_area = aurea.layer.x * aurea.layer.y;
    vec4 q_front = vec4(0.0); vec4 q_back = vec4(0.0);
    for (int q_k = q_K - 1; q_k >= 0; --q_k) {
        float q_z = vo_z(q_k, q_K);
        float q_ps = q_f / q_z;
        float q_n = max(drops, 0.0) * q_z * q_z / q_sum;
        if (q_n < 0.5) continue;
        float q_cs = sqrt(q_area / q_n);
        vec3 q_hk = q_hash3(vec3(float(q_k), 3.0 + randomSeed, 91.0));
        float q_wv = wind * (1.0 + (q_hk.x - 0.5) * 2.0 * variationWind * 0.01);
        float q_sa = (q_hk.y - 0.5) * 2.0 * spread * 0.017453;
        vec2 q_vel = vec2(q_wv, speed) * q_s * q_ps;
        q_vel = vec2(cos(q_sa) * q_vel.x - sin(q_sa) * q_vel.y, sin(q_sa) * q_vel.x + cos(q_sa) * q_vel.y);
        vec2 q_len = q_vel * 0.033;  // v4: a 1/30 s exposure, as rain reads on film
        vec2 q_q = q_p - q_off * q_ps - q_vel * aurea.time.x;
        vec2 q_base = floor(q_q / q_cs);
        // far drops keep a visible minimum width (thin drops fade by coverage, not by vanishing)
        float q_w = max(size, 0.1) * 0.5 * q_s * max(q_ps, 0.6);
        float q_wd = max(q_w, 0.5 * q_pw);
        int q_ry = int(min(ceil(length(q_len) / q_cs) + 1.0, 5.0));
        float q_gy = vo_ground(q_z);
        float q_gcov = clamp((q_gy - q_p.y) / q_pw + 0.5, 0.0, 1.0);
        if (q_gcov <= 0.0) continue;
        vec4 q_acc = vec4(0.0);
        for (int q_j = -5; q_j <= 1; ++q_j) {
            if (q_j < -q_ry) continue;
            for (int q_i = -1; q_i <= 1; ++q_i) {
                vec2 q_cell = q_base + vec2(q_i, q_j);
                vec3 q_h = q_hash3(vec3(q_cell, 31.0 + float(q_k) * 17.0 + randomSeed * 3.1));
                vec2 q_c = (q_cell + q_h.xy) * q_cs;
                vec2 q_a = q_c; vec2 q_b = q_c - q_len * (0.8 + 0.4 * q_h.z);
                vec2 q_ab = q_b - q_a; float q_t = clamp(dot(q_q - q_a, q_ab) / max(dot(q_ab, q_ab), 1e-6), 0.0, 1.0);
                vec2 q_dv = q_q - q_a - q_ab * q_t;
                float q_d = length(q_dv);
                float q_cov = clamp((q_wd - q_d) / q_pw + 0.5, 0.0, 1.0) * (q_w / q_wd) * (1.0 - q_t * 0.6);
                if (q_cov <= 0.0) continue;
                float q_x = clamp(q_d / q_wd, 0.0, 1.0);
                float q_prof = cc_i(appearance) == 0 ? 0.3 + 0.7 * q_x * q_x : 1.0 - q_x * q_x;
                vec3 q_col = color.rgb;
                if (influence > 0.0) {
                    vec2 q_nn = normalize(vec2(-q_ab.y, q_ab.x) + 1e-5);
                    float q_side = dot(q_dv, q_nn) / q_wd;
                    vec2 q_spx = q_p + (q_nn * q_side * spreadWidth + vec2(0.0, (q_t - 0.5) * 2.0) * spreadHeight) * q_s * 4.0;
                    vec3 q_bg = aurea_unpremultiply(texture(aurea_source, cc_pu(q_spx))).rgb;
                    q_col = mix(q_col, q_bg * 1.4 + 0.1, clamp(influence * 0.01, 0.0, 1.0));
                }
                // v4: the drop refracts the bright sky into a thin core, brighter near the head of the streak
                q_col = mix(q_col, vec3(1.0), 0.35 * (1.0 - q_x) * (1.0 - q_t * 0.7));
                float q_al = q_cov * q_prof * opacity * 0.01 * mix(0.6, 1.0, clamp(q_ps, 0.0, 1.0)) * 1.35;
                q_acc = vec4(q_col * q_al, q_al) + q_acc * (1.0 - q_al);
            }
        }
        q_acc *= q_gcov;
        if (q_z < q_ze) q_front = q_acc + q_front * (1.0 - q_acc.a); else q_back = q_acc + q_back * (1.0 - q_acc.a);
    }
    return vo_finish(q_src, q_front, q_back);
}
"""

SNOW = VOLUME_COMMON + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_p = cc_lp(uv);
    float q_s = aurea.layer.x / 1920.0;
    float q_pw = 1.0 / aurea.layer.z;
    const int q_K = 12;
    float q_f = vo_f();
    float q_ze = mix(vo_zn(), vo_zf(), clamp(embedDepth * 0.01, 0.0, 1.0));
    vec2 q_off = cc_lp(offset) - aurea.layer.xy * 0.5;
    float q_t = aurea.time.x;
    float q_sum = 0.0;
    for (int q_k = 0; q_k < q_K; ++q_k) { float q_z = vo_z(q_k, q_K); q_sum += q_z * q_z; }
    float q_area = aurea.layer.x * aurea.layer.y;
    vec4 q_front = vec4(0.0); vec4 q_back = vec4(0.0);
    for (int q_k = q_K - 1; q_k >= 0; --q_k) {
        float q_z = vo_z(q_k, q_K);
        float q_ps = q_f / q_z;
        float q_n = max(flakes, 0.0) * q_z * q_z / q_sum;
        if (q_n < 0.5) continue;
        float q_cs = sqrt(q_area / q_n);
        vec3 q_hk = q_hash3(vec3(float(q_k), 7.0 + randomSeed, 3.0));
        float q_sv = 1.0 + (q_hk.x - 0.5) * 2.0 * variationSpeed * 0.01;
        float q_wv = wind * (1.0 + (q_hk.y - 0.5) * 2.0 * variationWind * 0.01);
        float q_sa = (q_hk.z - 0.5) * 2.0 * spread * 0.017453;
        vec2 q_vel = vec2(q_wv, speed * q_sv) * q_s * q_ps;
        q_vel = vec2(cos(q_sa) * q_vel.x - sin(q_sa) * q_vel.y, sin(q_sa) * q_vel.x + cos(q_sa) * q_vel.y);
        vec2 q_q = q_p - q_off * q_ps - q_vel * q_t;
        vec2 q_base = floor(q_q / q_cs);
        float q_dof = 1.0 + 3.0 * pow(abs(float(q_k) / float(q_K - 1) - 0.35) / 0.65, 2.0);
        float q_gy = vo_ground(q_z);
        float q_gcov = clamp((q_gy - q_p.y) / q_pw + 0.5, 0.0, 1.0);
        if (q_gcov <= 0.0) continue;
        float q_wa = wiggleAmount * 6.0 * q_s * q_ps;
        int q_rx = int(min(ceil(q_wa * 1.5 / q_cs), 2.0));
        vec4 q_acc = vec4(0.0);
        for (int q_j = -1; q_j <= 1; ++q_j) {
            for (int q_i = -2; q_i <= 2; ++q_i) {
                if (abs(q_i) > max(q_rx, 1)) continue;
                vec2 q_cell = q_base + vec2(q_i, q_j);
                vec3 q_h = q_hash3(vec3(q_cell, 57.0 + float(q_k) * 11.0 + randomSeed * 3.1));
                vec3 q_h2 = q_hash3(vec3(q_cell, 101.0 + float(q_k) * 5.0 + randomSeed * 1.7));
                vec2 q_c = (q_cell + q_h.xy) * q_cs;
                float q_amp = q_wa * (1.0 + (q_h2.x - 0.5) * 2.0 * variationAmount * 0.01);
                float q_fq = wiggleFrequency * (1.0 + (q_h2.z - 0.5) * 2.0 * variationFrequency * 0.01);
                float q_ph = q_fq * q_t + q_h2.y;
                q_c.x += q_amp * (stochasticWiggle > 0.5 ? q_noise(vec3(q_ph * 1.7, q_h.z * 37.0, 3.0)) * 1.4 : sin(6.2831853 * q_ph));
                float q_r = max(size, 0.1) * q_s * q_ps * (1.0 + (q_h.z - 0.5) * 2.0 * variationSize * 0.01);
                // flat flakes tumble: an ellipse whose minor axis follows the flake's tilt
                float q_tum = 6.2831853 * (q_h2.y + q_t * (0.2 + 0.4 * q_h.x));
                float q_asp = mix(1.0, max(abs(cos(q_tum)), 0.08), clamp(flakeFlatness * 0.01, 0.0, 1.0));
                float q_ro = 6.2831853 * q_h.x;
                vec2 q_dd = q_q - q_c;
                vec2 q_e = vec2(cos(q_ro) * q_dd.x + sin(q_ro) * q_dd.y, (-sin(q_ro) * q_dd.x + cos(q_ro) * q_dd.y) / q_asp);
                float q_d = length(q_e);
                float q_soft = max(q_pw, q_r * 0.35 * q_dof);
                float q_cov = q_r > 0.0 ? clamp((q_r - q_d) / q_soft + 0.5, 0.0, 1.0) : 0.0;
                q_cov *= min(q_r / q_soft, 1.0) * q_asp;
                if (q_cov <= 0.0) continue;
                vec3 q_col = color.rgb;
                if (influence > 0.0) {
                    vec2 q_sw = vec2(spreadWidth, spreadHeight) * q_s * 2.0;
                    vec2 q_cp = q_p - q_dd;
                    vec3 q_bi = 0.25 * (aurea_unpremultiply(texture(aurea_source, cc_pu(q_cp + vec2(q_sw.x, 0.0)))).rgb
                                      + aurea_unpremultiply(texture(aurea_source, cc_pu(q_cp - vec2(q_sw.x, 0.0)))).rgb
                                      + aurea_unpremultiply(texture(aurea_source, cc_pu(q_cp + vec2(0.0, q_sw.y)))).rgb
                                      + aurea_unpremultiply(texture(aurea_source, cc_pu(q_cp - vec2(0.0, q_sw.y)))).rgb);
                    q_col = mix(q_col, q_col * (0.25 + 1.5 * q_bi), clamp(influence * 0.01, 0.0, 1.0));
                }
                float q_al = clamp(q_cov * opacity * 0.01 * mix(0.5, 1.0, clamp(q_ps, 0.0, 1.0)), 0.0, 1.0);
                q_acc = vec4(q_col * q_al, q_al) + q_acc * (1.0 - q_al);
            }
        }
        q_acc *= q_gcov;
        if (q_z < q_ze) q_front = q_acc + q_front * (1.0 - q_acc.a); else q_back = q_acc + q_back * (1.0 - q_acc.a);
    }
    return vo_finish(q_src, q_front, q_back);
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
                // v4: shaded spheres, stretched along their flight (speed x perspective growth) for motion blur
                vec2 q_u = q_c - q_C; float q_ul = length(q_u); q_u = q_ul > 1e-3 ? q_u / q_ul : vec2(1.0, 0.0);
                float q_k = 1.0 + clamp(abs(speed) * 0.9 * q_z * q_z * q_ul / max(aurea.layer.x * 0.5, 1.0), 0.0, 3.0);
                vec2 q_dd = q_p - q_c;
                vec2 q_lo = vec2(dot(q_dd, q_u) / q_k, dot(q_dd, vec2(-q_u.y, q_u.x)));
                float q_d = length(q_lo);
                float q_cov = clamp((q_rr - q_d) / q_pw + 0.5, 0.0, 1.0) * min(q_r / q_rr, 1.0);
                if (q_cov <= 0.0) continue;
                vec2 q_xy = q_lo / q_rr;
                vec3 q_n;
                q_n.xy = q_xy.x * q_u + q_xy.y * vec2(-q_u.y, q_u.x);
                q_n.z = sqrt(max(1.0 - dot(q_xy, q_xy), 0.0));
                vec3 q_bc = aurea_unpremultiply(q_cc).rgb;
                vec3 q_col = pr_studio(q_bc, q_n, 0.35, 0.0, 0.6);
                // nearer dots brighten slightly, far ones sink into the depth haze
                q_col *= mix(0.55, 1.15, q_z);
                float q_al = q_cov * q_fade;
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
        float q_an = 6.2831853 * q_h.x;
        float q_r = amount * aurea.layer.x / 1920.0 * sqrt(q_h.y);
        vec2 q_off = vec2(cos(q_an), sin(q_an)) * q_r;
        float q_cs = cos(q_tw); float q_sn = sin(q_tw);
        q_off = vec2(q_cs * q_off.x - q_sn * q_off.y, q_sn * q_off.x + q_cs * q_off.y);
        q_acc += texture(aurea_source, cc_pu(q_p + q_o + q_off));
    }
    vec4 q_sc = q_acc * 0.25;
    int q_m = cc_i(transferMode);
    if (q_m == 0) return q_sc;
    if (q_m == 1) return vec4(q_src.rgb + q_sc.rgb - q_src.rgb * min(q_sc.rgb, vec3(1.0)), q_src.a + q_sc.a - q_src.a * q_sc.a);
    if (q_m == 2) return vec4(q_src.rgb + q_sc.rgb, q_src.a + q_sc.a - q_src.a * q_sc.a);
    return vec4(q_src.rgb + q_sc.rgb, min(q_src.a + q_sc.a, 1.0));
}
"""

POLLY = r"""
float pp_t() { return max(aurea.time.x - startTime, 0.0); }
float pp_sr(int q_k) { return 1.0 + (q_hash3(vec3(float(q_k), 3.0, 77.0)).x - 0.5) * speedRandomness * 0.02; }
mat2 pp_M(int q_k, float q_t) {
    vec3 q_h = q_hash3(vec3(float(q_k), 3.0, 77.0));
    float q_dr = (q_h.y - 0.5) * directionRandomness * 0.01 * 1.5707963;
    float q_a = force * 0.02 * q_t * pp_sr(q_k);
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
    bool q_sort = enableDepthSort > 0.5;
    vec4 q_acc = vec4(0.0);
    vec4 q_h0 = vec4(0.0); float q_z0 = -1e9; vec4 q_h1 = vec4(0.0); float q_z1 = -1e9;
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
                    float q_sd;
                    vec2 q_b = abs(q_u - 0.5) - 0.5;
                    float q_box = max(q_b.x, q_b.y);
                    if (q_tri) {
                        float q_diag = q_flip < 0.5 ? (q_u.y - q_u.x) * 0.70710678 : (q_u.x + q_u.y - 1.0) * 0.70710678;
                        q_sd = max(q_box, q_pc == 0 ? q_diag : -q_diag);
                    } else q_sd = q_box;
                    float q_cov = clamp(0.5 - q_sd * q_gs / q_pw, 0.0, 1.0);
                    if (q_cov <= 0.0) continue;
                    vec4 q_c = (q_tex ? texture(aurea_source, cc_pu(q_o + q_l)) : texture(aurea_source, cc_pu(q_ca))) * q_cov;
                    if (q_sort) {
                        // faster pieces fly nearer the viewer: keep the two nearest, front to back
                        float q_z = pp_sr(q_k) * q_t + q_h.y * 0.01;
                        if (q_z > q_z0) { q_h1 = q_h0; q_z1 = q_z0; q_h0 = q_c; q_z0 = q_z; }
                        else if (q_z > q_z1) { q_h1 = q_c; q_z1 = q_z; }
                    } else q_acc += q_c;
                }
            }
        }
    }
    return q_sort ? q_h0 + q_h1 * (1.0 - q_h0.a) : q_acc / max(q_acc.a, 1.0);
}
"""

BALLS = r"""
mat3 ba_rmat(float q_th) {
    int q_a = cc_i(rotationAxis);
    vec3 q_t[9] = vec3[9](vec3(1.0, 0.0, 0.0), vec3(0.0, 1.0, 0.0), vec3(0.0, 0.0, 1.0), vec3(1.0, 1.0, 0.0),
                          vec3(1.0, 0.0, 1.0), vec3(0.0, 1.0, 1.0), vec3(1.0, 1.0, 1.0), vec3(1.0, 0.0, 0.0),
                          vec3(1.0, 1.0, 0.0));
    mat3 q_R = pt_rmat(q_t[clamp(q_a, 0, 8)], q_th);
    // X15Z / XY15Z: 15 turns about Z for every turn about the base axis
    if (q_a >= 7) q_R = pt_rmat(vec3(0.0, 0.0, 1.0), 15.0 * q_th) * q_R;
    return q_R;
}
mat3 ba_cls(float q_tw) {
    if (cc_i(twistProperty) == 12)
        return ba_rmat(rotation) * pt_rmat(vec3(0.0, 1.0, 0.0), 3.0 * q_tw) * pt_rmat(vec3(1.0, 0.0, 0.0), q_tw);
    return ba_rmat(rotation + q_tw);
}
float ba_prop(vec2 q_gp, vec4 q_u, float q_hh) {
    vec2 q_n = clamp(q_gp / aurea.layer.xy, 0.0, 1.0);
    vec2 q_c = (q_n - 0.5) * 2.0;
    vec3 q_s = clamp(cc_enc(q_u.rgb), 0.0, 1.0);
    int q_m = cc_i(twistProperty);
    if (q_m == 0) return q_n.x;
    if (q_m == 1) return q_n.y;
    if (q_m == 2) return abs(q_c.x);
    if (q_m == 3) return abs(q_c.y);
    if (q_m == 5) return q_hh;
    if (q_m == 6) return 1.0 - q_s.r;
    if (q_m == 7) return 1.0 - q_s.g;
    if (q_m == 8) return 1.0 - q_s.b;
    if (q_m == 9) return 1.0 - dot(q_s, vec3(0.2126, 0.7152, 0.0722));
    if (q_m == 10) return 1.0 - clamp((abs(q_c.x) + abs(q_c.y)) * 0.5, 0.0, 1.0);
    if (q_m == 11) return 1.0 - max(abs(q_c.x), abs(q_c.y));
    return 1.0 - clamp(length(q_c) * 0.70710678, 0.0, 1.0);
}
void ba_ray(vec2 q_p, out vec3 q_ro, out vec3 q_rd) {
#ifdef AUREA_SCENE3D
    vec3 q_wo, q_wd;
    aurea_ray(aurea_uv_from_layer(q_p / aurea.layer.xy), q_wo, q_wd);
    vec2 q_c0 = aurea_comp_px(vec2(0.0));
    mat2 q_J = mat2(aurea_comp_px(vec2(1.0, 0.0)) - q_c0, aurea_comp_px(vec2(0.0, 1.0)) - q_c0);
    mat2 q_Ji = mat2(aurea.region.z, 0.0, 0.0, aurea.region.w) * inverse(q_J);
    float q_sz = sqrt(abs(determinant(q_Ji)));
    q_ro = vec3(q_Ji * (q_wo.xy - q_c0) + cc_lp(vec2(0.0)), -q_wo.z * q_sz);
    q_rd = normalize(vec3(q_Ji * q_wd.xy, -q_wd.z * q_sz));
#else
    float q_D = 1.3889 * aurea.layer.x;
    q_ro = vec3(aurea.layer.xy * 0.5, q_D);
    q_rd = normalize(vec3(q_p, 0.0) - q_ro);
#endif
}
vec4 aurea_main(vec2 uv) {
    vec2 q_p = cc_lp(uv);
    float q_s = aurea.layer.x / 1920.0;
    float q_gs = max(gridSpacing, 2.0) * q_s;
    float q_r = 0.5 * q_gs * ballSize * 0.01;
    vec3 q_C3 = vec3(aurea.layer.xy * 0.5, 0.0);
    float q_pw = 1.0 / aurea.layer.z;
    float q_sct = scatter * q_s;
    vec3 q_ro, q_rd; ba_ray(q_p, q_ro, q_rd);
    float q_tpl = abs(q_rd.z) > 1e-4 ? max(-q_ro.z / q_rd.z, 1.0) : 1.0;
    vec3 q_l = normalize(vec3(-0.5, -0.7, 1.0));
    int q_K = twistAngle != 0.0 ? 8 : 1;
    int q_nb = q_sct > 0.3 * q_gs ? 1 : 0;
    int q_cap = q_nb == 1 ? 12 : 20;
    vec4 q_h0 = vec4(0.0); float q_t0 = 1e30; vec4 q_h1 = vec4(0.0); float q_t1 = 1e30;
    vec2 q_id0 = vec2(1e9); vec2 q_id1 = vec2(1e9);
    for (int q_k = 0; q_k < 8; ++q_k) {
        if (q_k >= q_K) break;
        float q_tw = q_K == 1 ? 0.0 : twistAngle * (float(q_k) + 0.5) / float(q_K);
        mat3 q_R = ba_cls(q_tw); mat3 q_Rt = transpose(q_R);
        vec3 q_o = q_Rt * (q_ro - q_C3); vec3 q_d = q_Rt * q_rd;
        float q_zr = q_sct + q_r;
        vec2 q_a, q_b;
        if (abs(q_d.z) > 1e-4) {
            float q_ta = (-q_zr - q_o.z) / q_d.z; float q_tb = (q_zr - q_o.z) / q_d.z;
            q_a = (q_o + q_d * q_ta).xy; q_b = (q_o + q_d * q_tb).xy;
        } else { if (abs(q_o.z) > q_zr) continue; q_a = q_o.xy; q_b = q_o.xy; }
        float q_len = length(q_b - q_a) / q_gs;
        int q_steps = int(min(ceil(q_len) + 1.0, float(q_cap)));
        for (int q_st = 0; q_st < 20; ++q_st) {
            if (q_st >= q_steps) break;
            vec2 q_g = mix(q_a, q_b, q_steps > 1 ? float(q_st) / float(q_steps - 1) : 0.0);
            vec2 q_base = floor((q_g + q_C3.xy) / q_gs - 0.5);
            for (int q_j = -1; q_j <= 2; ++q_j) for (int q_i = -1; q_i <= 2; ++q_i) {
                if (q_nb == 0 && (q_i < 0 || q_j < 0 || q_i > 1 || q_j > 1)) continue;
                vec2 q_cell = q_base + vec2(q_i, q_j);
                if (q_cell == q_id0 || q_cell == q_id1) continue;
                vec2 q_gp = (q_cell + 0.5) * q_gs;
                vec4 q_c = texture(aurea_source, cc_pu(q_gp));
                if (q_c.a < 0.99) continue;
                vec3 q_hh = q_hash3(vec3(q_cell, 61.0));
                vec4 q_u = aurea_unpremultiply(q_c);
                if (q_K > 1 && min(int(ba_prop(q_gp, q_u, q_hh.x) * float(q_K)), q_K - 1) != q_k) continue;
                vec3 q_off = (q_hash3(vec3(q_cell, 17.0)) - 0.5) * 2.0 * q_sct;
                q_off = pt_rotax(q_off, normalize(q_hh - 0.5 + vec3(1e-4)), instabilityState);
                vec3 q_W = q_C3 + q_R * (vec3(q_gp - q_C3.xy, 0.0) + q_off);
                vec3 q_oc = q_ro - q_W; float q_bb = dot(q_oc, q_rd);
                float q_d2 = dot(q_oc, q_oc) - q_bb * q_bb;
                float q_tc = -q_bb;
                if (q_tc <= 0.0) continue;
                float q_fw = q_pw * q_tc / q_tpl;
                float q_cov = clamp((q_r - sqrt(max(q_d2, 0.0))) / q_fw + 0.5, 0.0, 1.0);
                if (q_cov <= 0.0) continue;
                float q_th = q_tc - sqrt(max(q_r * q_r - q_d2, 0.0));
                vec3 q_n = normalize(q_ro + q_rd * q_th - q_W);
                float q_sh = 0.25 + 0.75 * max(dot(q_n, q_l), 0.0);
                float q_sp = pow(max(dot(reflect(-q_l, q_n), -q_rd), 0.0), 30.0) * 0.5;
                vec4 q_col = vec4(q_u.rgb * q_sh + q_sp, 1.0) * q_cov;
                if (q_th < q_t0) { q_h1 = q_h0; q_t1 = q_t0; q_id1 = q_id0; q_h0 = q_col; q_t0 = q_th; q_id0 = q_cell; }
                else if (q_th < q_t1) { q_h1 = q_col; q_t1 = q_th; q_id1 = q_cell; }
            }
        }
    }
    return q_h0 + q_h1 * (1.0 - q_h0.a);
}
"""

BALL_LIB = r"""
vec3 pt_rotax(vec3 q_v, vec3 q_k, float q_t) {
    float q_c = cos(q_t); float q_s = sin(q_t);
    return q_v * q_c + cross(q_k, q_v) * q_s + q_k * dot(q_k, q_v) * (1.0 - q_c);
}
mat3 pt_rmat(vec3 q_k, float q_a) {
    q_k = normalize(q_k); float q_c = cos(q_a); float q_s = sin(q_a); float q_t = 1.0 - q_c;
    return mat3(q_t * q_k.x * q_k.x + q_c, q_t * q_k.x * q_k.y + q_s * q_k.z, q_t * q_k.x * q_k.z - q_s * q_k.y,
                q_t * q_k.x * q_k.y - q_s * q_k.z, q_t * q_k.y * q_k.y + q_c, q_t * q_k.y * q_k.z + q_s * q_k.x,
                q_t * q_k.x * q_k.z + q_s * q_k.y, q_t * q_k.y * q_k.z - q_s * q_k.x, q_t * q_k.z * q_k.z + q_c);
}
"""


def hair():
    g, tgt = bump_graph("mapLayer", "mapProperty", soft_expr="mapSoftness * 0.6 + 0.7")
    return g.final(BUMP_READ + HAIR.replace("hmap", tgt), [tgt])


SOURCE_NOTE = ("AUREA cannot read the producer's motion between frames, so Inherit Velocity % has no effect and "
               "Jet emits along Direction. Birth Rate and the launch controls apply to all live particles at their "
               "current values (closed-form particles have no stored history).")

EFFECTS = [
    fx("ball-action", "CC Ball Action", "Simulation",
       "Turns the opaque pixels of the layer into a grid of shaded balls, rotated in 3D about the chosen axis "
       "(X, Y, Z, XY, XZ, YZ, XYZ, X15Z, XY15Z) and twisted by the Twist Property (X / Y Axis, Center-X / Y, "
       "Radius, Random, Red, Green, Blue, Brightness, Diamond, Rectangle, Fast Top) times Twist Angle; Scatter "
       "throws the balls in 3D and Instability State turns each scattered ball about its grid position. Seen "
       "through the scene camera: each pixel casts its ray through the grid for each of eight twist classes and "
       "keeps the two nearest exact ray-sphere hits, anti-aliased.",
       [F("scatter", "Scatter", 0, 0, 2000), E("rotationAxis", "Rotation Axis",
        ["X Axis", "Y Axis", "Z Axis", "XY Axis", "XZ Axis", "YZ Axis", "XYZ Axis", "X15Z Axis", "XY15Z Axis"]),
        A("rotation", "Rotation", 0, -3600, 3600),
        E("twistProperty", "Twist Property", ["X Axis", "Y Axis", "Center-X", "Center-Y", "Radius", "Random", "Red",
                                              "Green", "Blue", "Brightness", "Diamond", "Rectangle", "Fast Top"]),
        A("twistAngle", "Twist Angle", 0, -3600, 3600), F("gridSpacing", "Grid Spacing", 10, 2, 400),
        F("ballSize", "Ball Size", 100, 0, 400), A("instabilityState", "Instability State", 0, -3600, 3600)],
       G().final(BALL_LIB + BALLS), margin=200, kind="shader3d",
       presets=[{"id": "galaxy", "name": "Galaxy Whirl", "set": {"rotationAxis": 7, "rotation": 20,
                                                                "twistProperty": 4, "twistAngle": 90}},
                {"id": "explode", "name": "Scatter Burst", "set": {"scatter": 300, "instabilityState": 180,
                                                                  "rotationAxis": 1, "rotation": 35}}]),
    fx("bubbles", "CC Bubbles", "Simulation",
       "Replaces the layer with bubbles that rise and wobble, coloured by the layer beneath them: Inverse "
       "Reflection (a self-contained, inverted view of the layer, like refraction) or World Reflection (the layer "
       "around the bubble mirrored on its surface), with a specular highlight. Shading: None (opaque), Lighten / "
       "Darken (to white / black at the rim), Fade Inwards (soap-bubble centres), Fade Outwards.",
       [F("bubbleAmount", "Bubble Amount", 100, 0, 100), F("bubbleSpeed", "Bubble Speed", 0.5, -5, 5),
        F("wobbleAmplitude", "Wobble Amplitude", 6, 0, 200), F("wobbleFrequency", "Wobble Frequency", 1, 0, 20),
        F("bubbleSize", "Bubble Size", 1, 0.05, 20),
        E("reflectionType", "Reflection Type", ["Inverse Reflection", "World Reflection"]),
        E("shadingType", "Shading Type", ["None", "Lighten", "Darken", "Fade Inwards", "Fade Outwards"], 1)],
       G().final(BUBBLES),
       presets=[{"id": "soap", "name": "Soap Bubbles", "set": {"shadingType": 3, "reflectionType": 1, "bubbleSize": 2}},
                {"id": "smoke", "name": "Smoke", "set": {"shadingType": 4, "bubbleAmount": 100, "bubbleSize": 3,
                                                         "wobbleAmplitude": 20}}]),
    fx("drizzle", "CC Drizzle", "Simulation",
       "Raindrops falling on a water surface: each drop starts a damped train of rings (Rippling: one revolution = "
       "three rings) expanding at the Spreading speed for its Longevity. The analytic height field refracts the "
       "layer (Displacement) and is lit by the Effect Light or the linked AE light, with the CycoreFX shading "
       "controls (relative to still water, so the layer keeps its colours where there are no ripples).",
       [F("dripRate", "Drip Rate", 10, 0, 200), static(F("longevity", "Longevity (sec)", 1.5, 0.05, 20)),
        A("rippling", "Rippling", 360, -3600, 3600), F("displacement", "Displacement", 40, 0, 400),
        F("rippleHeight", "Ripple Height", 60, 0, 400), F("spreading", "Spreading", 100, 0, 400)]
       + light_params(height=35, rough=8, metal=100, ambient=40, diffuse=60, specular=60),
       G().final(light_eval() + DRIZZLE), kind="shader3d",
       presets=[{"id": "puddle", "name": "Puddle", "set": {"dripRate": 40, "rippleHeight": 30, "spreading": 70}},
                {"id": "heavy-rain", "name": "Heavy Rain", "set": {"dripRate": 160, "longevity": 0.8,
                                                                   "displacement": 60}}]),
    fx("hair", "CC Hair", "Simulation",
       "Grows hair from the opaque parts of the layer: strands rooted on a jittered grid (Density), Length long, "
       "tapering, drooping under their Weight (heavier when longer and thicker unless Constant Mass). The "
       "Hairfall Map (a height map of the Map Layer's property, softened by Map Softness, with Add Noise after "
       "the softening) tilts each hair by its slope (Map Strength); flat areas send hair straight toward the "
       "viewer. Colour from the root pixel mixed with Color, Kajiya-Kay strand shading from the light, always "
       "with ambient light.",
       [F("hairLength", "Length", 30, 1, 500), F("thickness", "Thickness", 1, 0.05, 20),
        F("weight", "Weight", 0.4, 0, 4), B("constantMass", "Constant Mass", False),
        F("density", "Density", 80, 0, 100),
        F("mapStrength", "Map Strength", 0, -500, 500), LI("mapLayer", "Map Layer"),
        E("mapProperty", "Map Property", PROPERTY_OPTIONS, 4), F("mapSoftness", "Map Softness", 10, 0, 200),
        F("addNoise", "Add Noise", 0, 0, 100),
        C("hairColor", "Color", "#FFFFFF"), F("colorInheritance", "Color Inheritance", 90, 0, 100),
        F("opacity", "Opacity", 100, 0, 100),
        F("lightHeight", "Light Height", 45, -100, 100), A("lightDirection", "Light Direction", -45),
        F("ambient", "Ambient", 100, 0, 200), F("diffuse", "Diffuse", 50, 0, 200),
        F("specular", "Specular", 40, 0, 200), F("roughness", "Roughness", 20, 0, 100)],
       hair(), margin=160,
       presets=[{"id": "fur", "name": "Short Fur", "set": {"hairLength": 12, "thickness": 0.6, "density": 100,
                                                          "weight": 0.2}},
                {"id": "wet", "name": "Wet Hair", "set": {"weight": 1.6, "specular": 120, "roughness": 8}}]),
    fx("mr-mercury", "CC Mr. Mercury", "Simulation",
       "Liquid-metal blobs streaming out of the producer area and taking the layer's colours: the analytic "
       "particle stream (all twelve animation systems) merged into a metaball field with exact gradients; the "
       "Influence Map shapes each blob's influence over its life. Lit by the Effect Light or the linked AE light "
       "with the CycoreFX shading controls, plus the layer reflected with Fresnel weighting scaled by Metal.",
       [F("radiusX", "Radius X", 40, 0, 2000), F("radiusY", "Radius Y", 40, 0, 2000), PT("producer", "Producer", (0.5, 0.35)),
        A("direction", "Direction", 0), F("velocity", "Velocity", 1, -20, 20), F("birthRate", "Birth Rate", 1.5, 0, 50),
        static(F("longevity", "Longevity (sec)", 2, 0.02, 30)), F("resistance", "Resistance", 0, 0, 100),
        F("gravity", "Gravity", 0.5, -10, 10), F("extra", "Extra", 1, 0, 10),
        E("animation", "Animation", MM_ANIMS, 6),
        F("blobInfluence", "Blob Influence", 100, 0, 400),
        E("influenceMap", "Influence Map", ["Blob out", "Blob in", "Blob in & out", "Blob out sharp", "Constant Blobs"]),
        F("blobBirthSize", "Blob Birth Size", 14, 0, 400), F("blobDeathSize", "Blob Death Size", 6, 0, 400)]
       + light_params(height=50, rough=10, metal=100, ambient=40, diffuse=70, specular=80),
       mr_mercury(), kind="shader3d", notes=SOURCE_NOTE,
       presets=[{"id": "drip", "name": "Mercury Drip", "set": {"animation": 6, "direction": 180, "velocity": 0.3,
                                                              "gravity": 1.5, "radiusX": 120, "radiusY": 10}},
                {"id": "fountain", "name": "Fountain", "set": {"animation": 6, "velocity": 2.5, "gravity": 2,
                                                              "extra": 2}}]),
    fx("particle-systems-ii", "CC Particle Systems II", "Simulation",
       "2D particle system: up to 2048 live particles, each an exact closed-form trajectory for nine animation "
       "systems (launch, gravity, air resistance, twirl, vortex, fire oscillation, fractal models), eighteen "
       "particle types (anti-aliased lines, stars, spheres, bubbles, motion polygons, 3D-rotating polygons, ray-"
       "cast cubes and tetrahedra, polygons textured from the layer, refracting lenses), opacity maps, Source "
       "Alpha Inheritance, four colour maps and Composite / Screen / Add / Black Matte between particles. A 1/8 "
       "culling pass keeps it fast.",
       ps2_params(), particle_systems(), notes=SOURCE_NOTE,
       presets=[{"id": "fireworks", "name": "Fireworks", "set": {"animation": 0, "velocity": 2.5, "gravity": 1,
                                                                "particleType": 1, "opacityMap": 1, "birthRate": 6}},
                {"id": "fire", "name": "Fire", "set": {"animation": 5, "gravity": 0.8, "particleType": 3,
                                                      "birthColor": "#FFD45A", "deathColor": "#A11000", "extra": 2,
                                                      "transferMode": 2}},
                {"id": "shatter", "name": "Glass Shards", "set": {"particleType": 11, "animation": 0,
                                                                  "colorMap": 3, "birthSize": 40, "deathSize": 40}}]),
    fx("particle-world", "CC Particle World", "Simulation",
       "3D particle system with Particle World's controls and Options settings: eleven animation systems along "
       "settable gravity and direction axes, twenty-two particle types (including textured squares and discs "
       "from the Texture Layer with Scatter, aligned to their motion), custom colour and opacity maps, volume "
       "shade, depth cue (fade or fog), a floor (Ice, Glue or Bounce trains solved exactly), render above / under "
       "the floor, reflected or projected on it, and Delay Particle Release. Seen through its own orbit camera "
       "(Distance, Rotation, FOV with dolly-zoom) or the linked AE camera, optionally occluded by the scene depth. "
       "Weighted order-independent transparency; Grid shows the floor, horizon and producer.",
       pw_params(), particle_world(), kind="shader3d", depth="half", notes=SOURCE_NOTE + " Texture Time uses the "
       "current frame of the Texture Layer (AUREA gives a layer's current frame only).",
       presets=[{"id": "fountain", "name": "Fountain", "set": {"animation": 2, "extraAngle": 20, "velocity": 2,
                                                              "gravity": 1.2, "floorIs": 3, "particleType": 3}},
                {"id": "snow-globe", "name": "Snow Globe", "set": {"animation": 0, "velocity": 0.2, "gravity": 0.05,
                                                                  "radiusX": 0.5, "radiusY": 0.3, "radiusZ": 0.5,
                                                                  "particleType": 3, "birthColor": "#FFFFFF",
                                                                  "deathColor": "#DDE8FF", "longevity": 4}},
                {"id": "vortex", "name": "Vortex", "set": {"animation": 6, "extraAngle": 180, "velocity": 0.6,
                                                          "particleType": 2, "cameraRotationY": 20}}]),
    fx("pixel-polly", "CC Pixel Polly", "Simulation",
       "Shatters the layer into triangles or squares (flat or textured) that burst from the force centre, spin and "
       "fall under gravity. Pieces move in eight speed / direction classes whose motion is inverted exactly, so "
       "every piece is found by every pixel it covers; edges are anti-aliased and the pieces fit seamlessly at "
       "rest. Enable Depth Sort draws faster pieces in front. Start Time (an AUREA addition) sets when the "
       "shattering begins.",
       [F("force", "Force", 60, -400, 400), F("gravity", "Gravity", 1, -10, 10), A("spinning", "Spinning", 90),
        PT("forceCenter", "Force Center"), F("directionRandomness", "Direction Randomness", 20, 0, 100),
        F("speedRandomness", "Speed Randomness", 20, 0, 100), F("gridSpacing", "Grid Spacing", 20, 2, 400),
        E("objectType", "Object", ["Polygon", "Textured Polygon", "Square", "Textured Square"], 1),
        B("enableDepthSort", "Enable Depth Sort (Best Quality Only)", True),
        F("startTime", "Start Time (sec)", 0, 0, 3600)],
       G().final(POLLY),
       presets=[{"id": "implode", "name": "Implode", "set": {"force": -80, "gravity": 0, "spinning": 180}},
                {"id": "crumble", "name": "Crumble", "set": {"force": 10, "gravity": 2.5, "objectType": 3,
                                                            "gridSpacing": 40}}]),
    fx("rainfall", "CC Rainfall", "Simulation",
       "Rain as a perspective volume: twelve depth slices from the camera to Scene Depth with uniform world "
       "density, drops falling at Speed with Wind, per-slice Variation and Spread, anti-aliased streaks even "
       "when thinner than a pixel. Background Reflection refracts the layer inside the drops (Influence, Spread "
       "Width / Height); Appearance chooses Refracting (clear centres) or Soft Solid. Extras: Offset pans the "
       "volume with parallax, Ground Level raises a ground where drops end, Embed Depth places the layer inside "
       "the rain, Random Seed.",
       [F("drops", "Drops", 5000, 0, 100000), F("size", "Size", 2, 0.1, 40), F("sceneDepth", "Scene Depth", 5000, 100, 50000),
        F("speed", "Speed", 4000, 0, 20000), F("wind", "Wind", 0, -5000, 5000),
        F("variationWind", "Variation % (Wind)", 0, 0, 100), F("spread", "Spread", 15, 0, 90),
        C("color", "Color", "#AFAFAF"), F("opacity", "Opacity", 25, 0, 100),
        F("influence", "Influence %", 50, 0, 100), F("spreadWidth", "Spread Width", 0, 0, 100),
        F("spreadHeight", "Spread Height", 0, 0, 100),
        E("transferMode", "Transfer Mode", ["Composite", "Lighten"], 1),
        B("compositeWithOriginal", "Composite With Original", True),
        E("appearance", "Appearance", ["Refracting", "Soft Solid"]), PT("offset", "Offset"),
        F("groundLevel", "Ground Level %", 0, 0, 100),
        vis(F("embedDepth", "Embed Depth %", 100, 0, 100), "compositeWithOriginal", True),
        static(F("randomSeed", "Random Seed", 0, 0, 10000))],
       G().final(RAIN),
       presets=[{"id": "storm", "name": "Storm", "set": {"drops": 20000, "wind": 1500, "variationWind": 40,
                                                        "opacity": 40}},
                {"id": "drizzle", "name": "Light Drizzle", "set": {"drops": 2000, "size": 1.2, "speed": 2500}}]),
    fx("scatterize", "CC Scatterize", "Simulation",
       "Scatters the pixels randomly by up to Amount px (negative values scatter the other way), the scatter "
       "turning from Left Twist to Right Twist across the layer. Each output pixel averages four sub-samples, "
       "each scattered from its own layer pixel, so the grain is stable at any preview scale. Composite, Screen, "
       "Add or Alpha Add with the original.",
       [F("amount", "Amount", 20, -2000, 2000), A("rightTwist", "Right Twist", 0), A("leftTwist", "Left Twist", 0),
        E("transferMode", "Transfer Mode", ["Composite", "Screen", "Add", "Alpha Add"])],
       G().final(SCATTER), margin=200),
    fx("snowfall", "CC Snowfall", "Simulation",
       "Snow as a perspective volume: twelve depth slices with uniform world density, size / speed / wind "
       "variation and Spread; Wiggle (amount and frequency with variation, regular or Stochastic) and tumbling "
       "flat flakes (Flake Flatness); the nearest and farthest slices are defocused. Background Illumination "
       "lights the flakes with the layer around them (Influence, Spread Width / Height). Extras: Offset with "
       "parallax, Ground Level, Embed Depth, Random Seed.",
       [F("flakes", "Flakes", 10000, 0, 100000), F("size", "Size", 3, 0.1, 40), F("variationSize", "Variation % (Size)", 50, 0, 100),
        F("sceneDepth", "Scene Depth", 5000, 100, 50000), F("speed", "Speed", 250, 0, 5000),
        F("variationSpeed", "Variation % (Speed)", 50, 0, 100), F("wind", "Wind", 0, -2000, 2000),
        F("variationWind", "Variation % (Wind)", 0, 0, 100), F("spread", "Spread", 15, 0, 90),
        F("wiggleAmount", "Amount", 1, 0, 20), F("variationAmount", "Variation % (Amount)", 50, 0, 100),
        F("wiggleFrequency", "Frequency", 0.5, 0, 10), F("variationFrequency", "Variation % (Frequency)", 50, 0, 100),
        B("stochasticWiggle", "Stochastic Wiggle", True), F("flakeFlatness", "Flake Flatness %", 50, 0, 100),
        C("color", "Color", "#FFFFFF"), F("opacity", "Opacity", 100, 0, 100),
        F("influence", "Influence %", 0, 0, 100), F("spreadWidth", "Spread Width", 5, 0, 100),
        F("spreadHeight", "Spread Height", 5, 0, 100),
        E("transferMode", "Transfer Mode", ["Composite", "Lighten"], 1),
        B("compositeWithOriginal", "Composite With Original", True), PT("offset", "Offset"),
        F("groundLevel", "Ground Level %", 0, 0, 100),
        vis(F("embedDepth", "Embed Depth %", 100, 0, 100), "compositeWithOriginal", True),
        static(F("randomSeed", "Random Seed", 0, 0, 10000))],
       G().final(SNOW),
       presets=[{"id": "blizzard", "name": "Blizzard", "set": {"flakes": 40000, "wind": 600, "speed": 500,
                                                              "variationWind": 50}},
                {"id": "gentle", "name": "Gentle Snow", "set": {"flakes": 4000, "speed": 120, "wiggleAmount": 2}}]),
    fx("star-burst", "CC Star Burst", "Simulation",
       "Maps the layer onto a field of glowing dots flying towards the viewer from the centre: eight depth classes "
       "with exact perspective (each class is one scale, so every dot is found by every pixel it covers), shaded "
       "dots coloured by the layer, fading in and out with depth.",
       [F("scatter", "Scatter", 60, 0, 100), F("speed", "Speed", 1, -20, 20), A("phase", "Phase", 0, -3600, 3600),
        F("gridSpacing", "Grid Spacing", 20, 2, 400), F("size", "Size", 100, 0, 400),
        F("blendWithOriginal", "Blend w. Original", 0, 0, 100)],
       G().final(STARBURST),
       presets=[{"id": "warp", "name": "Warp Speed", "set": {"speed": 4, "gridSpacing": 8, "size": 60}}]),
]
