"""Media & production effects: Motion Bro Transitions (the effect the Motion Bro panel keys), TheAnimeScripter and
Uwu2x (anime footage restoration and reconstruction chains).

Motion Bro Transitions: this layer (A) goes to the Incoming Layer (B, read at composition size, the same convention
as the other transition suites). Thirty transitions in one shader; directional and radial motion blur are
integrated along the motion of each frame (12 taps, jittered), so pushes, whips and zooms read like the
pre-rendered packs instead of hard slides.

TheAnimeScripter / Uwu2x: an effect cannot add frames or pixels, so interpolation and deduplication are not
possible; what is possible runs as a chain: JPEG block and ringing clean-up, edge-preserving denoise (guided
by luma), debanding, reconstruction from a virtual lower input resolution (edge-directed Lanczos with de-ringing,
optionally averaged over rotated kernels like test-time augmentation), shock-filter deblur, line darkening and
thinning for drawn lines, and contrast adaptive sharpening.
"""
from lib import F, I, A, PT, C, B, E, LI
from px_common import fx, G, PX
from lib import vis


# =================================================================================== Motion Bro Transitions
MB = PX + r"""
float mb_raw() {
    if (int(animMode + 0.5) == 0) return clamp((aurea.time.x - autoStart) / max(autoDur, 0.01), 0.0, 1.0);
    return clamp(progress * 0.01, 0.0, 1.0);
}
float mb_p() {
    float q_t = mb_raw();
    if (int(animMode + 0.5) == 0) { float q_e = smoothstep(0.0, 1.0, q_t); q_t = mix(q_t, q_e, autoEase * 0.01); }
    return reverseT > 0.5 ? 1.0 - q_t : q_t;
}
// speed of the transition at this moment (0 at the ends, 1 in the middle), for motion blur strength
float mb_speed(float q_p) { return sin(3.14159265 * clamp(q_p, 0.0, 1.0)); }
vec2 mb_L() { return aurea.layer.xy; }
// A and B by layer uv (0..1); outside the layer they are transparent
vec4 mb_a(vec2 q_u) {
    if (q_u.x < 0.0 || q_u.y < 0.0 || q_u.x > 1.0 || q_u.y > 1.0) return vec4(0.0);
    return texture(aurea_source, px_uv(q_u * mb_L()));
}
vec4 mb_b(vec2 q_u) {
    if (!incoming_connected) return vec4(0.0);
    if (q_u.x < 0.0 || q_u.y < 0.0 || q_u.x > 1.0 || q_u.y > 1.0) return vec4(0.0);
    return texture(incoming, aurea_layer_uv(px_uv(q_u * mb_L())));
}
vec4 mb_col() { return vec4(px_tolin(tColor.rgb), 1.0); }
vec2 mb_dir() { return vec2(cos(direction), sin(direction)); }
float mb_aspect() { return mb_L().x / max(mb_L().y, 1.0); }
// aspect-correct offset from the centre (in units of layer height)
vec2 mb_rel(vec2 q_u) { vec2 q_c = px_pt(center) / mb_L(); return (q_u - q_c) * vec2(mb_aspect(), 1.0); }
vec2 mb_unrel(vec2 q_r) { vec2 q_c = px_pt(center) / mb_L(); return q_c + q_r / vec2(mb_aspect(), 1.0); }
float mb_fw() { return max(feather / max(mb_L().y, 1.0), 1.5 / max(mb_L().y * aurea.layer.z, 1.0)); }
float mb_step(float q_d) { float q_w = mb_fw(); return 1.0 - smoothstep(-q_w, q_w, q_d); }   // 1 where d < 0
// directional blur of A or B sampled along a uv offset span
vec4 mb_dblur(vec2 q_u, vec2 q_span, int q_which) {
    vec4 q_acc = vec4(0.0);
    float q_j = q_jit();
    for (int q_i = 0; q_i < 12; ++q_i) {
        float q_t = (float(q_i) + q_j) / 12.0 - 0.5;
        vec2 q_s = q_u + q_span * q_t;
        q_acc += q_which == 0 ? mb_a(q_s) : mb_b(q_s);
    }
    return q_acc / 12.0;
}
// zoom (radial) blur about the centre: samples between scale 1 and 1 + k
vec4 mb_zblur(vec2 q_u, float q_k, int q_which) {
    vec4 q_acc = vec4(0.0);
    float q_j = q_jit();
    vec2 q_c = px_pt(center) / mb_L();
    for (int q_i = 0; q_i < 12; ++q_i) {
        float q_t = (float(q_i) + q_j) / 12.0;
        vec2 q_s = q_c + (q_u - q_c) / (1.0 + q_k * q_t);
        q_acc += q_which == 0 ? mb_a(q_s) : mb_b(q_s);
    }
    return q_acc / 12.0;
}
// rotational blur about the centre (angle span in radians)
vec4 mb_rblur(vec2 q_u, float q_ang, float q_span, float q_zoom, int q_which) {
    vec4 q_acc = vec4(0.0);
    float q_j = q_jit();
    vec2 q_r = mb_rel(q_u);
    for (int q_i = 0; q_i < 12; ++q_i) {
        float q_t = (float(q_i) + q_j) / 12.0 - 0.5;
        vec2 q_s = mb_unrel(px_rot(q_r, -(q_ang + q_span * q_t)) / max(q_zoom, 1e-3));
        q_acc += q_which == 0 ? mb_a(q_s) : mb_b(q_s);
    }
    return q_acc / 12.0;
}
vec4 mb_over(vec4 q_top, vec4 q_bot) { return q_top + q_bot * (1.0 - q_top.a); }
float mb_poly(vec2 q_r, float q_n, float q_rot) {          // regular polygon distance (unit = circumradius-ish)
    float q_a = atan(q_r.y, q_r.x) - q_rot;
    float q_s = 6.2831853 / q_n;
    return cos(floor(0.5 + q_a / q_s) * q_s - q_a) * length(q_r);
}
float mb_star(vec2 q_r, float q_n, float q_rot) {
    float q_a = atan(q_r.y, q_r.x) - q_rot;
    float q_s = 6.2831853 / q_n;
    float q_f = abs(fract(q_a / q_s) - 0.5) * 2.0;             // 0 at a point, 1 between points
    return length(q_r) * mix(0.5, 1.2, q_f * q_f);
}

vec4 aurea_main(vec2 uv) {
    float q_p = mb_p();
    int q_t = int(transition + 0.5);
    vec2 q_u = px_px(uv) / mb_L();
    vec2 q_d = mb_dir();
    float q_bl = blurAmount * 0.01;
    float q_sp = mb_speed(q_p);
    vec4 q_A, q_B;
    if (q_t == 0) return mix(mb_a(q_u), mb_b(q_u), q_p);                                      // Crossfade
    if (q_t == 1) {                                                                            // Dip To Color
        float q_h = clamp(hold * 0.01, 0.0, 0.9) * 0.5;
        if (q_p < 0.5 - q_h) return mix(mb_a(q_u), mb_col(), smoothstep(0.0, 0.5 - q_h, q_p));
        if (q_p > 0.5 + q_h) return mix(mb_col(), mb_b(q_u), smoothstep(0.5 + q_h, 1.0, q_p));
        return mb_col();
    }
    if (q_t == 2 || q_t == 9) {                                                                // Push, Whip Pan
        vec2 q_o = q_d * q_p * vec2(1.0, 1.0);
        float q_k = (q_t == 9 ? 1.2 : 0.12) * q_bl * q_sp;
        q_A = mb_dblur(q_u + q_o, q_d * q_k, 0);
        q_B = mb_dblur(q_u + q_o - q_d, q_d * q_k, 1);
        if (q_t == 9) {
            // the whip passes the frame boundary in a blur: crossfade near the middle hides the seam
            float q_m = smoothstep(0.35, 0.65, q_p);
            vec4 q_AB = q_A + q_B;
            return mix(q_AB, mix(q_A, q_B, q_m), 0.6);
        }
        return q_A + q_B;
    }
    if (q_t == 3) {                                                                            // Slide Over
        float q_s = mix(1.0, 0.92, q_p * intensity * 0.01);
        vec2 q_c = px_pt(center) / mb_L();
        q_A = mb_a(q_c + (q_u - q_c) / q_s) * mix(1.0, 0.55, q_p * intensity * 0.01);
        q_B = mb_dblur(q_u + q_d * (1.0 - q_p), q_d * 0.1 * q_bl * q_sp, 1);
        return mb_over(q_B, q_A);
    }
    if (q_t == 4) {                                                                            // Linear Wipe
        vec2 q_r = (q_u - 0.5) * vec2(mb_aspect(), 1.0);
        float q_ext = 0.5 * (abs(q_d.x) * mb_aspect() + abs(q_d.y)) + mb_fw() * 2.0;
        float q_x = dot(q_r, q_d) - mix(-q_ext, q_ext, q_p);
        float q_m = mb_step(q_x);
        vec4 q_c = mix(mb_a(q_u), mb_b(q_u), q_m);
        float q_e = exp(-abs(q_x) / max(edgeWidth / max(mb_L().y, 1.0), 1e-4)) * edgeGlow * 0.01;
        return q_c + mb_col() * q_e * (1.0 - abs(2.0 * q_p - 1.0) * 0.0);
    }
    if (q_t == 5) {                                                                            // Clock Wipe
        vec2 q_r = mb_rel(q_u);
        float q_a = fract((atan(q_r.x, -q_r.y) - direction) / 6.2831853 + 1.0);
        float q_fa = mb_fw() / max(length(q_r), 0.05) / 6.2831853;
        float q_m = 1.0 - smoothstep(q_p - q_fa, q_p + q_fa, q_a);
        if (q_p >= 0.999) q_m = 1.0;
        return mix(mb_a(q_u), mb_b(q_u), q_m);
    }
    if (q_t == 6 || q_t == 7 || q_t == 24) {                                                   // Circle / Polygon / Star Iris
        vec2 q_r = mb_rel(q_u);
        vec2 q_cu = px_pt(center) / mb_L();
        float q_far = length(max(abs(vec2(0.0, 0.0) - q_cu), abs(vec2(1.0, 1.0) - q_cu)) * vec2(mb_aspect(), 1.0));
        float q_dist = q_t == 6 ? length(q_r) : (q_t == 7 ? mb_poly(q_r, max(sides, 3.0), direction) : mb_star(q_r, max(sides, 3.0), direction));
        float q_rad = q_p * q_far * (q_t == 6 ? 1.02 : 1.7) + mb_fw() * 2.0 * step(0.999, q_p);
        float q_x = q_dist - q_rad;
        float q_m = mb_step(q_x);
        if (q_p <= 0.0001) q_m = 0.0;
        float q_e = exp(-abs(q_x) / max(edgeWidth / max(mb_L().y, 1.0), 1e-4)) * edgeGlow * 0.01 * step(0.0001, q_p) * step(q_p, 0.9999);
        return mix(mb_a(q_u), mb_b(q_u), q_m) + mb_col() * q_e;
    }
    if (q_t == 8) {                                                                            // Zoom Through
        float q_z = intensity * 0.01 * 3.0;
        vec2 q_c = px_pt(center) / mb_L();
        float q_sa = 1.0 + q_z * q_p * q_p;                       // A grows
        float q_sb = mix(1.0 / (1.0 + q_z), 1.0, q_p);             // B arrives from small... toward 1
        q_sb = 1.0 + (q_sb - 1.0) * 1.0;
        float q_k = q_bl * q_sp * 0.5;
        q_A = mb_zblur(q_c + (q_u - q_c) / q_sa, q_k, 0);
        q_B = mb_zblur(q_c + (q_u - q_c) / max(q_sb, 0.05), q_k, 1);
        float q_m = smoothstep(0.4, 0.6, q_p);
        vec4 q_o = mix(q_A, q_B, q_m);
        float q_fl = exp(-pow((q_p - 0.5) / 0.08, 2.0)) * flash * 0.01;
        return q_o + vec4(px_tolin(tColor.rgb), 1.0) * q_fl * q_o.a;
    }
    if (q_t == 10) {                                                                           // Spin Zoom
        float q_ang = (q_p < 0.5 ? q_p : q_p - 1.0) * 6.2831853 * intensity * 0.01;
        float q_z = 1.0 + 1.5 * q_sp * intensity * 0.01;
        float q_span = q_bl * q_sp * 1.2;
        q_A = mb_rblur(q_u, q_ang, q_span, q_z, 0);
        q_B = mb_rblur(q_u, q_ang, q_span, q_z, 1);
        return mix(q_A, q_B, smoothstep(0.42, 0.58, q_p));
    }
    if (q_t == 11) {                                                                           // Blinds
        float q_n = max(count, 1.0);
        vec2 q_r = (q_u - 0.5) * vec2(mb_aspect(), 1.0);
        float q_x = dot(q_r, q_d) * q_n / max(abs(q_d.x) * mb_aspect() + abs(q_d.y), 0.1);
        float q_f = fract(q_x);
        float q_m = mb_step(q_f - q_p * 1.02 + 0.01);
        if (q_p >= 0.999) q_m = 1.0;
        return mix(mb_a(q_u), mb_b(q_u), q_m);
    }
    if (q_t == 12 || q_t == 22) {                                                              // Checker, Tiles Scale
        float q_n = max(count, 1.0);
        vec2 q_g = q_u * vec2(q_n * mb_aspect(), q_n);
        vec2 q_ci = floor(q_g), q_f = fract(q_g) - 0.5;
        vec2 q_gn = vec2(q_n * mb_aspect(), q_n);
        float q_ord = dot(q_ci / max(q_gn, vec2(1.0)), vec2(0.5 + 0.5 * q_d.x, 0.5 + 0.5 * q_d.y)) * 0.7;
        q_ord += q_hash1(vec3(q_ci, seed)) * randomness * 0.01 * 0.3;
        float q_lt = clamp((q_p * 1.3 - q_ord) / 0.3, 0.0, 1.0);
        if (q_t == 12) {
            bool q_odd = mod(q_ci.x + q_ci.y, 2.0) > 0.5;
            float q_lt2 = clamp((q_p * 1.3 - q_ord - (q_odd ? 0.2 : 0.0)) / 0.3, 0.0, 1.0);
            return mix(mb_a(q_u), mb_b(q_u), smoothstep(0.0, 1.0, q_lt2));
        }
        float q_s = smoothstep(0.0, 1.0, q_lt);
        float q_box = max(abs(q_f.x), abs(q_f.y)) - 0.5 * q_s;
        float q_m = 1.0 - smoothstep(-0.02, 0.02, q_box);
        if (q_p >= 0.999) q_m = 1.0;
        return mix(mb_a(q_u), mb_b(q_u), q_m);
    }
    if (q_t == 13) {                                                                           // Pixelate
        float q_k = q_sp;
        float q_cell = max(1.0, mix(1.0, max(count, 2.0) * 4.0, q_k * q_k));
        vec2 q_px = vec2(q_cell) / mb_L();
        vec2 q_s = (floor(q_u / q_px) + 0.5) * q_px;
        if (q_cell < 1.5) q_s = q_u;
        return mix(mb_a(q_s), mb_b(q_s), smoothstep(0.45, 0.55, q_p));
    }
    if (q_t == 14 || q_t == 15) {                                                              // Glitch Slices, RGB Split
        float q_k = q_sp * intensity * 0.01;
        float q_fr = floor(aurea.time.x * 24.0);
        float q_sl = floor(q_u.y * max(count, 2.0) * 2.0);
        float q_h = q_hash1(vec3(q_sl, q_fr, seed));
        float q_off = q_t == 14 ? (q_h - 0.5) * 0.25 * q_k * step(0.45, q_h) : 0.0;
        float q_split = 0.03 * q_k * (q_t == 15 ? 2.0 : 1.0);
        float q_sw = q_p + (q_t == 14 ? (q_hash1(vec3(q_sl, q_fr + 7.0, seed)) - 0.5) * 0.3 * q_k : 0.0);
        bool q_useB = q_sw > 0.5;
        vec2 q_s = q_u + vec2(q_off, 0.0) + (q_t == 15 ? q_d * (q_p < 0.5 ? q_p : q_p - 1.0) * 0.4 * intensity * 0.01 : vec2(0.0));
        vec2 q_o = q_d * q_split;
        vec4 q_r = q_useB ? mb_b(q_s + q_o) : mb_a(q_s + q_o);
        vec4 q_g = q_useB ? mb_b(q_s) : mb_a(q_s);
        vec4 q_bb = q_useB ? mb_b(q_s - q_o) : mb_a(q_s - q_o);
        return vec4(q_r.r, q_g.g, q_bb.b, max(q_g.a, max(q_r.a, q_bb.a)));
    }
    if (q_t == 16) {                                                                           // Light Leak
        vec4 q_c = mix(mb_a(q_u), mb_b(q_u), smoothstep(0.3, 0.7, q_p));
        vec2 q_r = mb_rel(q_u);
        float q_g = 0.0;
        for (int q_i = 0; q_i < 3; ++q_i) {
            float q_fi = float(q_i);
            vec2 q_cp = vec2(mix(-1.2, 1.2, q_p + q_fi * 0.15) * q_d.x - q_d.y * (q_fi - 1.0) * 0.4,
                             mix(-0.8, 0.8, q_p + q_fi * 0.1) * q_d.y + q_d.x * (q_fi - 1.0) * 0.35);
            q_g += exp(-dot(q_r - q_cp, q_r - q_cp) / (0.18 + 0.1 * q_fi)) * (0.6 + 0.4 * q_noise01(vec3(q_r * 2.0, q_p * 3.0 + q_fi)));
        }
        vec3 q_lc = mix(px_tolin(tColor.rgb), px_tolin(vec3(1.0, 0.35, 0.1)), clamp(q_r.x * 0.5 + 0.5, 0.0, 1.0));
        vec3 q_add = q_lc * q_g * q_sp * intensity * 0.006;
        return vec4(q_c.rgb + q_add * max(q_c.a, 0.0), q_c.a);
    }
    if (q_t == 17) {                                                                           // Luma Fade
        vec4 q_a = mb_a(q_u);
        float q_l = px_l(px_tosrgb(q_a.rgb / max(q_a.a, 1e-4)));
        if (invertLuma > 0.5) q_l = 1.0 - q_l;
        float q_s = max(softness * 0.01, 0.01);
        float q_m = smoothstep(q_l - q_s, q_l + q_s, q_p * (1.0 + 2.0 * q_s) - q_s);
        return mix(q_a, mb_b(q_u), q_m);
    }
    if (q_t == 18 || q_t == 19) {                                                              // Ripple, Swirl
        vec2 q_r = mb_rel(q_u);
        float q_len = length(q_r);
        vec2 q_s;
        if (q_t == 18) {
            float q_w = sin(q_len * max(count, 1.0) * 6.0 - q_p * 30.0) * 0.03 * q_sp * intensity * 0.01;
            q_s = mb_unrel(q_r + (q_len > 1e-4 ? q_r / q_len : vec2(0.0)) * q_w);
        } else {
            float q_a = q_sp * intensity * 0.01 * 2.2 * exp(-q_len * 2.5);
            q_s = mb_unrel(px_rot(q_r, q_a));
        }
        return mix(mb_a(q_s), mb_b(q_s), smoothstep(0.3, 0.7, q_p));
    }
    if (q_t == 20) {                                                                           // Card Flip
        bool q_h = abs(q_d.x) >= abs(q_d.y);
        float q_ang = q_p * 3.14159265;
        bool q_second = q_ang > 1.5707963;
        float q_c = cos(q_second ? 3.14159265 - q_ang : q_ang);
        float q_sn = sin(q_ang);
        float q_x = (q_h ? q_u.x : q_u.y) - 0.5;
        float q_y = (q_h ? q_u.y : q_u.x) - 0.5;
        // perspective: the near edge grows, the far edge shrinks
        float q_persp = 0.35 * intensity * 0.01;
        float q_src = q_x / max(q_c, 1e-3);
        float q_k = 1.0 + q_persp * q_sn * q_src * (q_second ? -1.0 : 1.0) * sign(q_d.x + q_d.y + 1e-4);
        float q_ys = q_y / max(q_k, 0.2);
        vec2 q_s = q_h ? vec2(q_src + 0.5, q_ys + 0.5) : vec2(q_ys + 0.5, q_src + 0.5);
        vec4 q_o = q_second ? mb_b(q_s) : mb_a(q_s);
        float q_shade = mix(1.0, 0.55, q_sn * intensity * 0.01);
        return vec4(q_o.rgb * q_shade, q_o.a) * step(abs(q_src), 0.5);
    }
    if (q_t == 21) {                                                                           // Doors
        bool q_h = abs(q_d.x) >= abs(q_d.y);
        float q_x = q_h ? q_u.x : q_u.y;
        float q_e = smoothstep(0.0, 1.0, q_p) * 0.5;
        vec2 q_s = q_u;
        float q_inA = 0.0;
        if (q_x < 0.5) { float q_xs = q_x + q_e; if (q_xs < 0.5) { q_inA = 1.0; if (q_h) q_s.x = q_xs; else q_s.y = q_xs; } }
        else { float q_xs = q_x - q_e; if (q_xs >= 0.5) { q_inA = 1.0; if (q_h) q_s.x = q_xs; else q_s.y = q_xs; } }
        vec4 q_bb = mb_b(q_c_dummy(q_u));
        q_A = mb_a(q_s) * q_inA * mix(1.0, 0.8, q_p);
        return mb_over(q_A, q_bb);
    }
    if (q_t == 23) {                                                                           // Burn Dissolve
        float q_n = q_fbm01(vec3(q_u * vec2(mb_aspect(), 1.0) * max(count, 1.0) * 0.6, seed), 5);
        float q_s = max(softness * 0.005, 0.005);
        float q_th = q_p * (1.0 + 2.0 * q_s) - q_s;
        float q_m = smoothstep(q_n - q_s, q_n + q_s, q_th);
        float q_edge = exp(-pow((q_n - q_th) / max(edgeWidth * 0.002, 0.002), 2.0)) * step(0.0001, q_p) * step(q_p, 0.9999);
        vec3 q_hot = mix(px_tolin(tColor.rgb), vec3(1.0, 0.9, 0.6), q_edge * q_edge);
        vec4 q_c = mix(mb_a(q_u), mb_b(q_u), q_m);
        return vec4(q_c.rgb + q_hot * q_edge * edgeGlow * 0.03, max(q_c.a, q_edge * edgeGlow * 0.01));
    }
    if (q_t == 25) {                                                                           // Morph Displace
        vec2 q_tx = 2.0 / mb_L();
        float q_la = px_l(mb_a(q_u + vec2(q_tx.x, 0.0)).rgb) - px_l(mb_a(q_u - vec2(q_tx.x, 0.0)).rgb);
        float q_lb = px_l(mb_a(q_u + vec2(0.0, q_tx.y)).rgb) - px_l(mb_a(q_u - vec2(0.0, q_tx.y)).rgb);
        float q_ma = px_l(mb_b(q_u + vec2(q_tx.x, 0.0)).rgb) - px_l(mb_b(q_u - vec2(q_tx.x, 0.0)).rgb);
        float q_mb = px_l(mb_b(q_u + vec2(0.0, q_tx.y)).rgb) - px_l(mb_b(q_u - vec2(0.0, q_tx.y)).rgb);
        float q_k = intensity * 0.01 * 0.15;
        vec2 q_ga = vec2(q_la, q_lb), q_gb = vec2(q_ma, q_mb);
        q_A = mb_a(q_u + q_gb * q_k * q_p);
        q_B = mb_b(q_u - q_ga * q_k * (1.0 - q_p));
        return mix(q_A, q_B, smoothstep(0.2, 0.8, q_p));
    }
    if (q_t == 26) {                                                                           // Stretch
        vec2 q_c = px_pt(center) / mb_L();
        float q_ka = 1.0 + 4.0 * q_p * q_p * intensity * 0.01;
        float q_kb = 1.0 + 4.0 * (1.0 - q_p) * (1.0 - q_p) * intensity * 0.01;
        vec2 q_r = q_u - q_c;
        float q_al = dot(q_r, q_d);
        vec2 q_sa = q_c + q_r - q_d * q_al * (1.0 - 1.0 / q_ka) + q_d * q_p * 0.5;
        vec2 q_sb = q_c + q_r - q_d * q_al * (1.0 - 1.0 / q_kb) - q_d * (1.0 - q_p) * 0.5;
        q_A = mb_dblur(q_sa, q_d * q_bl * 0.3 * q_p, 0);
        q_B = mb_dblur(q_sb, q_d * q_bl * 0.3 * (1.0 - q_p), 1);
        return mix(q_A, q_B, smoothstep(0.4, 0.6, q_p));
    }
    if (q_t == 27) {                                                                           // Kaleido
        vec2 q_r = mb_rel(q_u);
        float q_n = max(sides, 3.0);
        float q_k = q_sp;
        float q_a = atan(q_r.y, q_r.x), q_l = length(q_r);
        float q_seg = 6.2831853 / q_n;
        float q_am = abs(mod(q_a + q_p * 2.0, q_seg) - q_seg * 0.5);
        vec2 q_kr = vec2(cos(q_am), sin(q_am)) * q_l;
        vec2 q_s = mb_unrel(mix(q_r, q_kr, q_k));
        return mix(mb_a(q_s), mb_b(q_s), smoothstep(0.4, 0.6, q_p));
    }
    if (q_t == 28) {                                                                           // Blur Dissolve
        float q_rad = q_sp * q_bl * 0.04;
        vec4 q_a = vec4(0.0), q_b = vec4(0.0);
        float q_j = q_jit() * 6.2831853;
        for (int q_i = 0; q_i < 16; ++q_i) {
            float q_fi = float(q_i);
            float q_ang = q_fi * 2.39996 + q_j;
            vec2 q_o = vec2(cos(q_ang), sin(q_ang)) * sqrt((q_fi + 0.5) / 16.0) * q_rad * vec2(1.0 / mb_aspect(), 1.0);
            q_a += mb_a(q_u + q_o); q_b += mb_b(q_u + q_o);
        }
        return mix(q_a, q_b, smoothstep(0.35, 0.65, q_p)) / 16.0;
    }
    // 29 Flash Cut
    float q_f = exp(-pow((q_p - 0.5) / max(0.12 * hold * 0.02 + 0.04, 0.02), 2.0)) * flash * 0.01;
    vec4 q_c = q_p < 0.5 ? mb_a(q_u) : mb_b(q_u);
    vec4 q_fc = mb_col();
    return mix(q_c, q_fc, clamp(q_f, 0.0, 1.0));
}
"""
MB = MB.replace("vec4 q_bb = mb_b(q_c_dummy(q_u));", "vec4 q_bb = mb_b(q_u);")

MB_NAMES = ["Crossfade", "Dip To Color", "Push", "Slide Over", "Linear Wipe", "Clock Wipe", "Circle Iris",
            "Polygon Iris", "Zoom Through", "Whip Pan", "Spin Zoom", "Blinds", "Checker", "Pixelate",
            "Glitch Slices", "RGB Split", "Light Leak", "Luma Fade", "Ripple", "Swirl", "Card Flip", "Doors",
            "Tiles Scale", "Burn Dissolve", "Star Iris", "Morph Displace", "Stretch", "Kaleido", "Blur Dissolve",
            "Flash Cut"]


def mb_transitions():
    g = G()
    g.final(MB, [])
    params = [
        E("transition", "Transition", MB_NAMES, 2),
        LI("incoming", "Incoming Layer"),
        E("animMode", "Timing", ["Auto", "Progress (keyframed)"], 1),
        vis(F("autoStart", "Start (s)", 0, 0, 3600), "animMode", 0),
        vis(F("autoDur", "Duration (s)", 0.6, 0.04, 60), "animMode", 0),
        vis(F("autoEase", "Ease (%)", 70, 0, 100), "animMode", 0),
        vis(F("progress", "Progress (%)", 0, 0, 100), "animMode", 1),
        B("reverseT", "Reverse"),
        A("direction", "Direction", 0), PT("center", "Center", (0.5, 0.5)),
        F("blurAmount", "Motion Blur (%)", 100, 0, 300),
        F("intensity", "Intensity (%)", 100, 0, 300),
        F("count", "Count (stripes, tiles, slices)", 8, 1, 64),
        F("sides", "Sides (iris, kaleido)", 6, 3, 16),
        F("feather", "Edge Feather (px)", 2, 0, 400),
        F("edgeWidth", "Edge Glow Width (px)", 30, 1, 400), F("edgeGlow", "Edge Glow (%)", 0, 0, 300),
        F("softness", "Softness (%)", 20, 0, 100), B("invertLuma", "Invert Luma (Luma Fade)"),
        F("flash", "Flash (%)", 60, 0, 200), F("hold", "Hold (%) (Dip, Flash)", 10, 0, 90),
        F("randomness", "Randomness (%)", 40, 0, 100), F("seed", "Seed", 1, 0, 1000),
        C("tColor", "Color", "#FFFFFF"),
    ]
    presets = [{"name": n, "set": {"transition": i, "progress": 50}} for i, n in enumerate(MB_NAMES)]
    return fx("motion-bro-transitions", "Motion Bro Transitions", "Motion Bro Transitions", "Transitions",
              "The transition engine of the Motion Bro panel: thirty transitions from this layer to an incoming"
              " layer (crossfade, dip, push, slide over, wipes, irises, zoom through, whip pan, spin zoom, blinds,"
              " checker, tiles, pixelate, glitch, RGB split, light leak, luma fade, ripple, swirl, card flip,"
              " doors, burn, morph, stretch, kaleido, blur dissolve, flash) with integrated motion blur."
              " Keyframe Progress, or let Auto time it.", params, g.passes, presets=presets)


# =================================================================================== restoration chain
RS = PX + r"""
float rs_l(vec3 q_c) { return dot(px_tosrgb(q_c), vec3(0.299, 0.587, 0.114)); }
vec2 rs_t() { return 1.0 / (aurea.region.zw * aurea.layer.z); }        // one layer px in uv
"""


def restore_passes(g, p, mode):
    """Shared chain; p(name) maps a role to the plugin's parameter expression."""
    # 1. deblock + denoise (guided bilateral, JPEG 8x8 grid aware)
    g.add(RS + rf"""
vec4 aurea_main(vec2 uv) {{
    vec4 q_c = texture(aurea_source, uv);
    float q_dn = {p('denoise')};
    float q_db = {p('deblock')};
    if (q_dn <= 0.0 && q_db <= 0.0) return q_c;
    vec2 q_t = rs_t();
    vec2 q_px = px_px(uv);
    // block boundary weight: pixels at the edge of an 8 x 8 grid cell get extra smoothing across the boundary
    vec2 q_bf = abs(fract((q_px - 0.5) / 8.0) - 0.5) * 8.0;          // 4 at the centre, ~0 at a boundary
    float q_bw = q_db * (1.0 - smoothstep(0.0, 1.5, min(q_bf.x, q_bf.y)));
    float q_sr = mix(0.02, 0.16, clamp(q_dn, 0.0, 1.0)) + q_bw * 0.1;   // range sigma (display luma)
    float q_ss = 1.0 + 1.5 * q_dn + q_bw;                                // spatial sigma (px)
    float q_l0 = rs_l(q_c.rgb / max(q_c.a, 1e-4));
    vec4 q_acc = vec4(0.0); float q_w = 0.0;
    for (int q_y = -3; q_y <= 3; ++q_y) for (int q_x = -3; q_x <= 3; ++q_x) {{
        vec2 q_o = vec2(float(q_x), float(q_y));
        vec4 q_s = texture(aurea_source, uv + q_o * q_t);
        float q_ls = rs_l(q_s.rgb / max(q_s.a, 1e-4));
        float q_dl = (q_ls - q_l0) / q_sr;
        float q_wt = exp(-dot(q_o, q_o) / (2.0 * q_ss * q_ss) - 0.5 * q_dl * q_dl);
        q_acc += q_s * q_wt; q_w += q_wt;
    }}
    vec4 q_o = q_acc / max(q_w, 1e-6);
    // chroma gets a wider pass than luma (anime chroma is usually the noisier, lower resolution channel)
    float q_mix = clamp(max(q_dn, q_bw), 0.0, 1.0);
    return mix(q_c, q_o, q_mix);
}}""", f"{mode}dn", 1.0)
    # 2. deband: average with jittered far samples when all of them are within a threshold
    g.add(RS + rf"""
vec4 aurea_main(vec2 uv) {{
    vec4 q_c = texture({mode}dn, uv);
    float q_th = {p('deband')};
    if (q_th <= 0.0) return q_c;
    vec2 q_t = rs_t();
    float q_r = {p('debandRadius')};
    float q_j = q_hash1(vec3(px_px(uv), 3.0)) * 6.2831853;
    vec4 q_acc = q_c; float q_n = 1.0; bool q_flat = true;
    vec3 q_s0 = px_tosrgb(q_c.rgb);
    for (int q_i = 0; q_i < 8; ++q_i) {{
        float q_a = q_j + float(q_i) * 0.7853982;
        float q_rr = q_r * (0.5 + 0.5 * q_hash1(vec3(px_px(uv), float(q_i))));
        vec4 q_s = texture({mode}dn, uv + vec2(cos(q_a), sin(q_a)) * q_rr * q_t);
        vec3 q_d = abs(px_tosrgb(q_s.rgb) - q_s0);
        if (max(q_d.r, max(q_d.g, q_d.b)) > q_th * 0.01) q_flat = false;
        q_acc += q_s; q_n += 1.0;
    }}
    vec4 q_o = q_flat ? q_acc / q_n : q_c;
    // tiny dither so the smoothed gradient does not band again at 8 bits
    vec3 q_dith = (q_hash3(vec3(px_px(uv), floor(aurea.time.y))) - 0.5) / 255.0 * (q_flat ? 1.0 : 0.0);
    return vec4(px_tolin(max(px_tosrgb(q_o.rgb) + q_dith, 0.0)), q_o.a);
}}""", f"{mode}db", 1.0, [f"{mode}dn"])
    # 3. reconstruction from a virtual lower input resolution (edge-directed Lanczos, optional rotated-kernel averaging)
    g.add(RS + rf"""
float rs_lz(float q_x) {{ q_x = abs(q_x); if (q_x >= 2.0) return 0.0; if (q_x < 1e-4) return 1.0; float q_p = 3.14159265 * q_x; return sin(q_p) * sin(q_p * 0.5) / (q_p * q_p * 0.5); }}
vec4 rs_tap(vec2 q_g, float q_s) {{ return texture({mode}db, px_uv((q_g + 0.5) / q_s)); }}
vec4 rs_rec(vec2 q_p, float q_s, float q_rot, float q_es) {{
    vec2 q_g = q_p * q_s - 0.5;
    vec2 q_i = floor(q_g), q_f = q_g - q_i;
    float q_a = rs_l(rs_tap(q_i, q_s).rgb), q_b = rs_l(rs_tap(q_i + vec2(1.0, 0.0), q_s).rgb);
    float q_c = rs_l(rs_tap(q_i + vec2(0.0, 1.0), q_s).rgb), q_d = rs_l(rs_tap(q_i + vec2(1.0, 1.0), q_s).rgb);
    vec2 q_gr = vec2((q_b - q_a) + (q_d - q_c), (q_c - q_a) + (q_d - q_b));
    float q_len = length(q_gr);
    vec2 q_dir = q_len > 1e-5 ? q_gr / q_len : vec2(1.0, 0.0);
    q_dir = px_rot(q_dir, q_rot);
    float q_an = clamp(q_len * 10.0 * q_es, 0.0, 1.0);
    vec2 q_sc = vec2(1.0 + q_an * 1.4, 1.0 - q_an * 0.5);
    vec4 q_acc = vec4(0.0); float q_w = 0.0;
    vec4 q_mn = vec4(1e9), q_mx = vec4(-1e9);
    for (int q_y = -1; q_y <= 2; ++q_y) for (int q_x = -1; q_x <= 2; ++q_x) {{
        vec2 q_o = vec2(float(q_x), float(q_y)) - q_f;
        vec2 q_r = vec2(dot(q_o, vec2(-q_dir.y, q_dir.x)) / q_sc.x, dot(q_o, q_dir) / q_sc.y);
        float q_wt = rs_lz(length(q_r));
        vec4 q_t = rs_tap(q_i + vec2(float(q_x), float(q_y)), q_s);
        q_acc += q_t * q_wt; q_w += q_wt;
        if (q_x >= 0 && q_x <= 1 && q_y >= 0 && q_y <= 1) {{ q_mn = min(q_mn, q_t); q_mx = max(q_mx, q_t); }}
    }}
    return clamp(q_acc / max(q_w, 1e-4), q_mn, q_mx);
}}
vec4 aurea_main(vec2 uv) {{
    float q_s = clamp({p('inputScale')}, 0.05, 1.0);
    if (q_s > 0.999) return texture({mode}db, uv);
    vec2 q_p = px_px(uv);
    float q_es = {p('edgeAdapt')};
    int q_q = int({p('quality')} + 0.5);
    if (q_q == 0) return rs_rec(q_p, q_s, 0.0, q_es);
    // averaging reconstructions whose edge estimate is nudged both ways cancels kernel-orientation artifacts
    vec4 q_o = rs_rec(q_p, q_s, 0.0, q_es) * 2.0 + rs_rec(q_p, q_s, 0.15, q_es) + rs_rec(q_p, q_s, -0.15, q_es);
    if (q_q >= 2) q_o += rs_rec(q_p, q_s, 0.3, q_es) + rs_rec(q_p, q_s, -0.3, q_es);
    return q_o / (q_q >= 2 ? 6.0 : 4.0);
}}""", f"{mode}rc", 1.0, [f"{mode}db"])
    # 4. shock filter deblur (two iterations): pixels move toward the nearer side of an edge
    for k, src in ((1, f"{mode}rc"), (2, f"{mode}s1")):
        g.add(RS + rf"""
vec4 aurea_main(vec2 uv) {{
    vec4 q_c = texture({src}, uv);
    float q_k = {p('deblur')};
    if (q_k <= 0.0) return q_c;
    vec2 q_t = rs_t();
    vec4 q_n = texture({src}, uv - vec2(0.0, q_t.y)), q_s = texture({src}, uv + vec2(0.0, q_t.y));
    vec4 q_w = texture({src}, uv - vec2(q_t.x, 0.0)), q_e = texture({src}, uv + vec2(q_t.x, 0.0));
    float q_lc = rs_l(q_c.rgb), q_ln = rs_l(q_n.rgb), q_ls = rs_l(q_s.rgb), q_lw = rs_l(q_w.rgb), q_le = rs_l(q_e.rgb);
    vec2 q_g = vec2(q_le - q_lw, q_ls - q_ln) * 0.5;
    float q_lap = q_ln + q_ls + q_lw + q_le - 4.0 * q_lc;
    float q_gm = length(q_g);
    if (q_gm < 0.004) return q_c;
    // sample one step against the sign of the laplacian along the gradient (classic shock filter)
    vec2 q_dir = q_g / q_gm * -sign(q_lap);
    // the blur width of reconstructed edges grows with the upscale factor, so the step does too
    float q_step = clamp(q_k * 0.9 / clamp({p('inputScale')}, 0.25, 1.0), 0.0, 4.0);
    vec4 q_m = texture({src}, uv + q_dir * q_step * q_t);
    vec4 q_o = mix(q_c, q_m, clamp(q_gm * 12.0, 0.0, 1.0));
    return clamp(q_o, min(min(q_n, q_s), min(min(q_w, q_e), q_c)), max(max(q_n, q_s), max(max(q_w, q_e), q_c)));
}}""", f"{mode}s{k}", 1.0, [src])
    # 5. line processing: darken drawn lines (black top-hat), thin them (lighten line borders along the gradient)
    g.add(RS + rf"""
vec4 aurea_main(vec2 uv) {{
    vec4 q_c = texture({mode}s2, uv);
    float q_dk = {p('lineDarken')}, q_th = {p('lineThin')};
    if (q_dk <= 0.0 && q_th <= 0.0) return q_c;
    vec2 q_t = rs_t() * max({p('lineWidth')}, 0.5);
    float q_lc = rs_l(q_c.rgb);
    float q_mx = q_lc, q_mn = q_lc;
    vec4 q_brt = q_c;
    for (int q_y = -1; q_y <= 1; ++q_y) for (int q_x = -1; q_x <= 1; ++q_x) {{
        vec4 q_s = texture({mode}s2, uv + vec2(float(q_x), float(q_y)) * q_t);
        float q_l = rs_l(q_s.rgb);
        if (q_l > q_mx) {{ q_mx = q_l; q_brt = q_s; }}
        q_mn = min(q_mn, q_l);
    }}
    // a line pixel is much darker than its brightest neighbour
    float q_line = smoothstep(0.06, 0.3, q_mx - q_lc);
    vec4 q_o = q_c;
    // thinning: border pixels of a line (neither the darkest nor bright) are pushed to the bright neighbour
    float q_border = q_line * smoothstep(0.02, 0.15, q_lc - q_mn);
    q_o = mix(q_o, q_brt, clamp(q_border * q_th, 0.0, 1.0));
    // darkening the line core
    float q_core = q_line * (1.0 - smoothstep(0.02, 0.15, q_lc - q_mn));
    q_o.rgb *= 1.0 - clamp(q_core * q_dk * 0.6, 0.0, 0.9);
    return q_o;
}}""", f"{mode}ln", 1.0, [f"{mode}s2"])
    # 6. contrast adaptive sharpening + output views
    g.final(RS + rf"""
vec4 aurea_main(vec2 uv) {{
    vec4 q_e = texture({mode}ln, uv);
    vec2 q_t = rs_t();
    vec3 q_b = texture({mode}ln, uv - vec2(0.0, q_t.y)).rgb, q_h = texture({mode}ln, uv + vec2(0.0, q_t.y)).rgb;
    vec3 q_d = texture({mode}ln, uv - vec2(q_t.x, 0.0)).rgb, q_f = texture({mode}ln, uv + vec2(q_t.x, 0.0)).rgb;
    vec3 q_E = q_e.rgb;
    vec3 q_mn = min(min(min(q_d, q_E), min(q_f, q_b)), q_h);
    vec3 q_mx = max(max(max(q_d, q_E), max(q_f, q_b)), q_h);
    vec3 q_amp = sqrt(clamp(min(q_mn, 1.0 - min(q_mx, 1.0)) / max(q_mx, 1e-4), 0.0, 1.0));
    float q_sh = {p('sharpen')};
    vec3 q_w = q_amp * (-1.0 / mix(8.0, 5.0, clamp(q_sh, 0.0, 1.0)));
    vec3 q_o = (q_E + (q_b + q_d + q_f + q_h) * q_w) / (1.0 + 4.0 * q_w);
    q_o = mix(q_E, q_o, clamp(q_sh, 0.0, 2.0));
    vec4 q_res = vec4(max(q_o, 0.0), q_e.a);
    int q_v = int({p('view')} + 0.5);
    vec4 q_src = texture(aurea_source, uv);
    if (q_v == 1) {{                                                  // split view
        float q_x = px_px(uv).x / aurea.layer.x;
        float q_sp = {p('split')};
        float q_line = 1.0 - smoothstep(0.0, 1.5 / (aurea.layer.x * aurea.layer.z), abs(q_x - q_sp));
        vec4 q_m = q_x < q_sp ? q_src : q_res;
        return mix(q_m, vec4(1.0), q_line * 0.8);
    }}
    if (q_v == 2) return vec4(abs(q_res.rgb - q_src.rgb) * 6.0, 1.0); // difference
    return mix(q_src, q_res, {p('mix')});
}}""", [f"{mode}ln"])
    return g.passes


def anime_scripter():
    g = G()
    P = {"denoise": "denoise * 0.01", "deblock": "deblock * 0.01", "deband": "deband", "debandRadius": "debandRadius",
         "inputScale": "100.0 / max(upscaleFactor, 1.0)", "edgeAdapt": "edgeAdapt * 0.01", "quality": "quality",
         "deblur": "deblur * 0.01", "lineDarken": "lineDarken * 0.01", "lineThin": "lineThin * 0.01",
         "lineWidth": "lineWidth", "sharpen": "sharpen * 0.01", "view": "view", "split": "splitPos * 0.01",
         "mix": "mixAmt * 0.01"}
    restore_passes(g, lambda k: f"({P[k]})", "tas")
    params = [
        F("upscaleFactor", "Upscale Factor (footage scaled up by)", 1, 1, 4),
        F("edgeAdapt", "Edge Adaptivity (%)", 100, 0, 300),
        E("quality", "Reconstruction Quality", ["Fast", "High (3 kernels)", "Highest (5 kernels)"], 1),
        F("denoise", "Denoise (%)", 30, 0, 100), F("deblock", "Deblock JPEG / Compression (%)", 30, 0, 100),
        F("deband", "Deband Threshold (%)", 1.2, 0, 6), F("debandRadius", "Deband Radius (px)", 12, 2, 48),
        F("deblur", "Deblur (shock filter) (%)", 50, 0, 150),
        F("lineDarken", "Line Darken (%)", 30, 0, 100), F("lineThin", "Line Thin (%)", 25, 0, 100),
        F("lineWidth", "Line Width (px)", 1, 0.5, 4),
        F("sharpen", "Sharpen (%)", 40, 0, 150),
        E("view", "View", ["Result", "Split (before / after)", "Difference"], 0),
        vis(F("splitPos", "Split Position (%)", 50, 0, 100), "view", 1),
        F("mixAmt", "Mix With Original (%)", 100, 0, 100),
    ]
    presets = [
        {"name": "Restore Anime (default)", "set": {}},
        {"name": "Upscale 2x Anime", "set": {"upscaleFactor": 2, "deblur": 70, "lineThin": 35, "sharpen": 50}},
        {"name": "Upscale 4x Anime", "set": {"upscaleFactor": 4, "quality": 2, "deblur": 90, "lineThin": 40, "sharpen": 60, "denoise": 40}},
        {"name": "Old DVD Clean", "set": {"denoise": 55, "deblock": 70, "deband": 2.5, "deblur": 60, "lineDarken": 45}},
        {"name": "Heavy Compression Fix", "set": {"denoise": 70, "deblock": 100, "deband": 3.5, "debandRadius": 20, "sharpen": 25}},
        {"name": "Line Art Boost", "set": {"lineDarken": 70, "lineThin": 55, "deblur": 80, "denoise": 15}},
        {"name": "Gentle Denoise Only", "set": {"denoise": 45, "deblock": 0, "deblur": 0, "lineDarken": 0, "lineThin": 0, "sharpen": 0}},
        {"name": "Deband Only", "set": {"denoise": 0, "deblock": 0, "deband": 3, "deblur": 0, "lineDarken": 0, "lineThin": 0, "sharpen": 0}},
        {"name": "Compare Split", "set": {"view": 1, "upscaleFactor": 2}},
    ]
    return fx("theanimescripter", "TheAnimeScripter", "TheAnimeScripter", "Restore",
              "Anime footage restoration chain: compression deblocking, guided denoise, debanding, edge-directed"
              " reconstruction for footage scaled up 1x to 4x (multi-kernel averaging), shock-filter deblur, line"
              " darkening and thinning for drawn lines, and contrast adaptive sharpening; split and difference views."
              " Frame interpolation and deduplication need new frames, which an effect cannot make.",
              params, g.passes, presets=presets)


def uwu2x():
    g = G()
    NOISE = "(noiseLevel < 0.5 ? 0.0 : (noiseLevel < 1.5 ? 0.25 : (noiseLevel < 2.5 ? 0.5 : (noiseLevel < 3.5 ? 0.75 : 1.0))))"
    SCALE = "(scaleMode < 0.5 ? 1.0 : (scaleMode < 1.5 ? 0.6667 : (scaleMode < 2.5 ? 0.5 : 0.25)))"
    ART = "(style < 0.5 ? 1.0 : 0.0)"
    P = {"denoise": f"{NOISE} * (1.0 - 0.3 * (1.0 - {ART}))", "deblock": f"{NOISE} * 1.2", "deband": f"(1.0 + 1.5 * {NOISE}) * {ART}",
         "debandRadius": "14.0", "inputScale": SCALE, "edgeAdapt": f"mix(0.6, 1.2, {ART})", "quality": "tta",
         "deblur": f"mix(0.15, 0.6, {ART}) * (1.0 - step(0.999, {SCALE}) * 0.5)", "lineDarken": f"0.15 * {ART}",
         "lineThin": f"0.2 * {ART}", "lineWidth": "1.0", "sharpen": "sharpen * 0.01", "view": "view",
         "split": "splitPos * 0.01", "mix": "1.0"}
    restore_passes(g, lambda k: f"({P[k]})", "uw")
    params = [
        E("style", "Style", ["Artwork", "Photo"], 0),
        E("noiseLevel", "Noise Reduction", ["None", "Low", "Medium", "High", "Highest"], 1),
        E("scaleMode", "Scale (footage scaled up by)", ["1x (denoise only)", "1.5x", "2x", "4x"], 2),
        E("tta", "Quality", ["Fast", "TTA (3 kernels)", "TTA Max (5 kernels)"], 1),
        F("sharpen", "Sharpen (%)", 25, 0, 150),
        E("view", "View", ["Result", "Split (before / after)", "Difference"], 0),
        vis(F("splitPos", "Split Position (%)", 50, 0, 100), "view", 1),
    ]
    presets = [
        {"name": "2x Artwork Low Noise", "set": {}},
        {"name": "2x Artwork High Noise", "set": {"noiseLevel": 3}},
        {"name": "4x Artwork", "set": {"scaleMode": 3, "tta": 2, "noiseLevel": 2}},
        {"name": "1.5x Artwork", "set": {"scaleMode": 1}},
        {"name": "Denoise Only Medium", "set": {"scaleMode": 0, "noiseLevel": 2}},
        {"name": "2x Photo", "set": {"style": 1, "noiseLevel": 1}},
        {"name": "Photo Denoise", "set": {"style": 1, "scaleMode": 0, "noiseLevel": 3}},
        {"name": "Compare Split", "set": {"view": 1}},
    ]
    return fx("uwu2x", "Uwu2x", "Uwu2x", "Restore",
              "Upscale and noise reduction in the waifu2x manner: style (artwork or photo), noise reduction levels"
              " None to Highest, scale 1x, 1.5x, 2x or 4x for footage scaled up in the comp, and test-time"
              " augmentation style multi-kernel averaging; split and difference views. Not a neural network:"
              " guided denoise, edge-directed reconstruction and deblurring.", params, g.passes, presets=presets)


EFFECTS = [mb_transitions(), anime_scripter(), uwu2x()]
