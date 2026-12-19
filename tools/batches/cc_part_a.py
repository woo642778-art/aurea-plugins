#!/usr/bin/env python3
"""CC rebuild part A: Ball Action, Bubbles, Drizzle, Glue Gun, Hair,
Mr. Mercury, Particle Systems II, Particle World, Pixel Polly, Rainfall,
Scatterize, Snowfall. Original controls first (names/order/ranges/defaults
cross-checked vs existing manifests + web docs; promo default only where the
original default is identity/invisible, noted per effect), then functional
extensions; common finish appended by plug(). Research:
docs/research/cc_part_a.md. Own maths throughout; particles are analytic
per-pixel gathers with bounded loops (no simulation state)."""
from claude_cycore_common import plug, preset, F, I, B, E, C, P, A  # noqa: F401


def AA(i, label, d=0, rng=3600):
    return {"id": i, "type": "angle", "label": label, "default": d,
            "min": -rng, "max": rng}


def LAYER(i, label):
    return {"id": i, "type": "layerImage", "label": label}


SEED = lambda: I("seed", "Random Seed", 1, 0, 9999)  # noqa: E731
QUALITY = lambda: E("quality", "Quality",  # noqa: E731
                    ["Fast (16 taps)", "Medium (32 taps)",
                     "High (48 taps)", "Ultra (64 taps)"], 1)
VIEW = lambda opts: E("viewMode", "View", opts, 0)  # noqa: E731


def LIGHT(amb, dif, spec, rough, metal, height):
    """Original CC Light + Shading groups (AE Lights layer has no AUREA
    equivalent; Using=AE Lights falls back to a point light at Light
    Position, noted in research)."""
    return [
        E("lightUsing", "Using", ["Effect Light", "AE Lights"], 0),
        F("lightIntensity", "Light Intensity", 100, 0, 400),
        C("lightColor", "Light Color", "#FFFFFF"),
        E("lightType", "Light Type", ["Distant Light", "Point Light"], 0),
        F("lightHeight", "Light Height", height, -100, 100),
        P("lightPosition", "Light Position", [0.25, 0.25]),
        A("lightDirection", "Light Direction", -45),
        F("ambient", "Ambient", amb, -200, 200),
        F("diffuse", "Diffuse", dif, 0, 200),
        F("specular", "Specular", spec, 0, 200),
        F("roughness", "Roughness", rough, 0.001, 0.5),
        F("metal", "Metal", metal, 0, 100),
    ]


# ---- shared GLSL (own code) -------------------------------------------------
COMMON_GLSL = r"""
vec2 ob_seg(vec2 q_p, vec2 q_a, vec2 q_b) {
    vec2 q_pa = q_p - q_a; vec2 q_ba = q_b - q_a;
    float q_t = clamp(dot(q_pa, q_ba) / max(dot(q_ba, q_ba), 1e-5), 0.0, 1.0);
    return vec2(length(q_pa - q_ba * q_t), q_t);
}
float ob_property(vec4 q_premul, float q_mode) {
    vec4 q_c = fx_straight(q_premul);
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 0) return q_c.r;
    if (q_m == 1) return q_c.g;
    if (q_m == 2) return q_c.b;
    if (q_m == 3) return q_c.a;
    if (q_m == 4) return fx_luma(q_c.rgb);
    vec3 q_hsv = fx_rgb2hsv(clamp(q_c.rgb, vec3(0.0), vec3(1.0)));
    if (q_m == 5) return q_hsv.x;
    if (q_m == 6) return (max(max(q_c.r, q_c.g), q_c.b)
                        + min(min(q_c.r, q_c.g), q_c.b)) * 0.5;
    return q_hsv.y;
}
vec3 ob_light_dir(vec2 q_uv, float q_using, float q_type, vec2 q_pos,
                  float q_height, float q_dir) {
    if (q_type > 0.5 || q_using > 0.5) {
        float q_asp = aurea.region.z / max(aurea.region.w, 1.0);
        vec2 q_d = (q_pos - q_uv) * vec2(q_asp, 1.0);
        return normalize(vec3(q_d * 1.7, max(q_height, 3.0) * 0.014));
    }
    vec2 q_d = fx_dir(q_dir);
    float q_h = clamp(q_height * 0.01, -0.95, 1.0);
    return normalize(vec3(q_d * sqrt(max(1.0 - q_h * q_h, 0.02)), q_h));
}
vec3 ob_shade(vec3 q_base, vec3 q_n, vec2 q_uv, float q_using, float q_type,
              vec2 q_pos, float q_height, float q_dir, float q_inten,
              vec3 q_lcol, float q_amb, float q_dif, float q_spec,
              float q_rough, float q_metal) {
    vec3 q_l = ob_light_dir(q_uv, q_using, q_type, q_pos, q_height, q_dir);
    float q_ndl = max(dot(q_n, q_l), 0.0);
    vec3 q_h = normalize(q_l + vec3(0.0, 0.0, 1.0));
    float q_exp = clamp(1.5 / (q_rough + 0.012), 3.0, 260.0);
    float q_sp = pow(max(dot(q_n, q_h), 0.0), q_exp) * (q_spec * 0.01);
    vec3 q_tint = mix(q_lcol, q_lcol * q_base * 2.2, q_metal * 0.01);
    vec3 q_rgb = q_base * (q_amb * 0.01
                 + q_dif * 0.01 * q_ndl * q_lcol * (q_inten * 0.01));
    q_rgb += q_tint * q_sp * (q_inten * 0.01);
    return max(q_rgb, vec3(0.0));
}
float ob_opacity_map(float q_mode, float q_life) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 0) return 1.0;
    if (q_m == 1) return pow(clamp(1.0 - q_life, 0.0, 1.0), 3.0);
    if (q_m == 2) return clamp(1.0 - q_life, 0.0, 1.0);
    if (q_m == 3) return clamp(q_life * 2.5, 0.0, 1.0);
    if (q_m == 4) return sin(clamp(q_life, 0.0, 1.0) * 3.14159265);
    return 0.55 + 0.45 * sin(q_life * 25.1327);
}
// 2D CC Animation menu velocity (own interpretation):
// 0 Explosive 1 Fractal Explosive 2 Twirl 3 Twirly 4 Vortex 5 Fire
// 6 Direction 7 Direction Normalized 8 Bi-Directional
// 9 Bi-Directional Normalized 10 Jet 11 Jet Sideways
vec2 ob_anim_vel(float q_mode, vec2 q_r, float q_dir, float q_extra,
                 float q_age) {
    int q_m = int(floor(q_mode + 0.5));
    float q_ang = q_r.x * 6.2831853;
    vec2 q_rad = vec2(cos(q_ang), sin(q_ang));
    vec2 q_d = fx_dir(q_dir);
    vec2 q_side = vec2(-q_d.y, q_d.x);
    float q_sp = 0.35 + q_r.y;
    if (q_m == 0) return q_rad * q_sp;
    if (q_m == 1) return q_rad * q_sp * (0.4 + 1.6 * q_r.y * q_r.y)
                         + vec2(fx_noise(q_r * 7.0 + q_age * 0.7) - 0.5,
                                fx_noise(q_r * 7.0 + 31.0 - q_age * 0.6) - 0.5)
                           * q_extra;
    if (q_m == 2) return q_rad * q_sp * 0.55
                         + vec2(-q_rad.y, q_rad.x) * (0.5 + q_extra * 0.4);
    if (q_m == 3) return q_rad * q_sp * 0.3
                         + vec2(-q_rad.y, q_rad.x) * (0.9 + q_extra * 0.5)
                         + vec2(0.0, -0.35);
    if (q_m == 4) return vec2(-q_rad.y, q_rad.x) * (0.8 + q_extra * 0.4)
                         + q_rad * 0.12;
    if (q_m == 5) return vec2((q_r.x - 0.5) * 0.55 * q_extra, -0.75 - q_r.y * 0.7);
    if (q_m == 6) return q_d * q_sp + q_side * (q_r.x - 0.5) * q_extra;
    if (q_m == 7) return normalize(q_d + q_side * (q_r.x - 0.5) * q_extra)
                         * (0.55 + q_r.y * 0.25);
    if (q_m == 8) return q_d * q_sp * sign(q_r.x - 0.5)
                         + q_side * (q_r.y - 0.5) * q_extra * 0.6;
    if (q_m == 9) return normalize(q_d * sign(q_r.x - 0.5)
                         + q_side * (q_r.y - 0.5) * q_extra) * 0.75;
    if (q_m == 10) return q_d * (0.8 + q_r.y * 0.6)
                          + q_side * (q_r.x - 0.5) * 0.22 * q_extra;
    return q_side * (0.7 + q_r.y * 0.7) * sign(q_r.x - 0.5)
           + q_d * (q_r.y - 0.5) * 0.3 * q_extra;
}
// Particle sprite shapes. q_p: local px / radius. Returns (alpha, shade).
vec2 ob_particle_shape(float q_type, vec2 q_p, vec2 q_vel_dir, float q_spin) {
    int q_m = int(floor(q_type + 0.5));
    float q_r = length(q_p);
    vec2 q_q = fx_rot(q_p, q_spin);
    if (q_m == 0) {  // Line: streak along velocity
        vec2 q_a = q_vel_dir * -1.0; vec2 q_b = q_vel_dir * 1.0;
        float q_d = ob_seg(q_p, q_a, q_b).x;
        return vec2(smoothstep(0.34, 0.05, q_d), 1.0 - q_d);
    }
    if (q_m == 1) {  // Star
        float q_ang = atan(q_q.y, q_q.x);
        float q_star = 0.42 + 0.58 * pow(abs(cos(q_ang * 2.5)), 1.6);
        return vec2(smoothstep(q_star, q_star - 0.14, q_r),
                    1.15 - q_r * 0.7);
    }
    if (q_m == 2 || q_m == 4) {  // Shaded / Shaded & Faded Sphere
        float q_a = smoothstep(1.0, 0.94, q_r);
        if (q_m == 4) q_a *= smoothstep(1.0, 0.15, q_r);
        vec3 q_n = vec3(q_p, sqrt(max(1.0 - q_r * q_r, 0.0)));
        float q_sh = 0.3 + 0.95 * max(dot(q_n, normalize(vec3(-0.45, -0.55, 0.7))), 0.0)
                   + pow(max(dot(q_n, normalize(vec3(-0.25, -0.3, 0.92))), 0.0), 42.0) * 1.3;
        return vec2(q_a, q_sh);
    }
    if (q_m == 3) return vec2(smoothstep(1.0, 0.05, q_r), 1.0);  // Faded Sphere
    if (q_m == 5) {  // Bubble
        float q_rim = smoothstep(0.55, 0.97, q_r) * smoothstep(1.02, 0.94, q_r);
        float q_hi = smoothstep(0.42, 0.0, length(q_p - vec2(-0.36, -0.4)));
        return vec2(clamp(q_rim * 0.95 + q_hi * 0.8 + 0.08 * smoothstep(1.0, 0.6, q_r), 0.0, 1.0),
                    0.65 + q_rim + q_hi * 1.6);
    }
    if (q_m == 6) {  // Motion Polygon: elongated diamond along velocity
        vec2 q_l = vec2(dot(q_p, q_vel_dir), dot(q_p, vec2(-q_vel_dir.y, q_vel_dir.x)));
        float q_d = abs(q_l.x) * 0.62 + abs(q_l.y) * 1.7;
        return vec2(smoothstep(1.0, 0.86, q_d), 0.75 + 0.5 * (1.0 - q_d));
    }
    if (q_m == 7 || q_m == 11) {  // TriPolygon (11 textured: shade = uv marker)
        float q_d = max(q_q.y * 0.92, abs(q_q.x) * 0.87 - q_q.y * 0.45);
        float q_a = smoothstep(0.62, 0.52, q_d);
        return vec2(q_a, q_m == 11 ? 1.0 : 0.62 + 0.55 * clamp(0.5 - q_q.x, 0.0, 1.0));
    }
    if (q_m == 8 || q_m == 12) {  // QuadPolygon
        float q_d = max(abs(q_q.x), abs(q_q.y));
        return vec2(smoothstep(0.78, 0.68, q_d),
                    q_m == 12 ? 1.0 : 0.6 + 0.6 * clamp(0.5 - q_q.x * 0.7 - q_q.y * 0.3, 0.0, 1.0));
    }
    if (q_m == 9 || q_m == 10) {  // Cube / TetraHedron: faceted hexagon/triangle
        float q_ang = atan(q_q.y, q_q.x);
        float q_n = q_m == 9 ? 6.0 : 3.0;
        float q_poly = cos(3.14159265 / q_n)
                     / max(cos(mod(q_ang, 6.2831853 / q_n) - 3.14159265 / q_n), 0.25);
        float q_a = smoothstep(0.92, 0.82, q_r / max(q_poly, 0.2));
        float q_facet = 0.5 + 0.5 * cos(floor((q_ang + 3.14159265)
                        / (6.2831853 / q_n)) * 2.4);
        return vec2(q_a, 0.45 + q_facet * 0.85);
    }
    // Lens family 13..17: alpha/shade only; caller refracts where needed.
    float q_a = smoothstep(1.0, 0.9, q_r);
    if (q_m == 15) q_a *= smoothstep(1.0, 0.1, q_r);
    float q_sh = q_m == 14 ? 0.45 + q_r * 0.8
               : q_m == 16 ? 0.35 + 0.5 * smoothstep(1.0, 0.0, q_r)
               : 0.8 + 0.9 * smoothstep(0.6, 1.0, q_r)
                     + 1.2 * smoothstep(0.4, 0.0, length(q_p - vec2(-0.35, -0.4)));
    return vec2(q_a, q_sh);
}
"""

PLUGINS = []

# ============================ CC Ball Action ==============================
# Original defaults (Scatter 0, Rotation/Twist 0) already show the ball
# grid, so they are kept. AE 24.2 added Coloring/Shading/Displace; those
# are included as the first extensions. Twist Property full menu kept.
BALL_GLSL = COMMON_GLSL + r"""
float ob_twist_value(vec2 q_home_px, vec2 q_center_px) {
    int q_m = int(floor(twistProperty + 0.5));
    vec2 q_rel = (q_home_px - q_center_px)
               / max(aurea.region.zw * 0.5, vec2(1.0));
    if (q_m == 0) return q_rel.x;
    if (q_m == 1) return q_rel.y;
    if (q_m == 2) return q_rel.x - 0.0;           // Center-X (approx: x ramp)
    if (q_m == 3) return q_rel.y;                 // Center-Y
    if (q_m == 4) return length(q_rel) - 0.5;     // Radius
    if (q_m == 5) return fx_hash(floor(q_home_px / max(gridSpacing, 1.0))
                                 + seed) * 2.0 - 1.0;
    vec4 q_c = fx_src(fx_uv(q_home_px));
    if (q_m == 6) return fx_straight(q_c).r * 2.0 - 1.0;
    if (q_m == 7) return fx_straight(q_c).g * 2.0 - 1.0;
    if (q_m == 8) return fx_straight(q_c).b * 2.0 - 1.0;
    if (q_m == 9) return fx_luma(fx_straight(q_c).rgb) * 2.0 - 1.0;
    if (q_m == 10) return (abs(q_rel.x) + abs(q_rel.y)) - 0.7;   // Diamond
    if (q_m == 11) return max(abs(q_rel.x), abs(q_rel.y)) - 0.5; // Rectangle
    return clamp(-q_rel.y, -1.0, 1.0);            // Fast Top
}
float ob_displace_value(vec4 q_c, vec2 q_rel) {
    int q_m = int(floor(displaceProperty + 0.5));
    vec4 q_s = fx_straight(q_c);
    if (q_m == 0) return q_s.r;
    if (q_m == 1) return q_s.g;
    if (q_m == 2) return q_s.b;
    if (q_m == 3) return fx_luma(q_s.rgb);
    if (q_m == 4) return fx_rgb2hsv(clamp(q_s.rgb, vec3(0.0), vec3(1.0))).y;
    if (q_m == 5) return (q_s.r + q_s.g + q_s.b) / 3.0;
    if (q_m == 6) return clamp(1.0 - length(q_rel), 0.0, 1.0);
    if (q_m == 7) return clamp(1.0 - abs(q_rel.x) - abs(q_rel.y), 0.0, 1.0);
    return clamp(1.0 - length(q_rel) * length(q_rel), 0.0, 1.0);  // Spherize
}
vec4 aurea_main(vec2 uv) {
    vec2 q_px = fx_px(uv);
    vec2 q_center = fx_px(vec2(0.5));
    float q_spacing = max(gridSpacing, 1.5);
    float q_time = aurea.time.x * animSpeed * 0.01;
    // Inverse twist/rotation of the lookup point (approx. forward effect).
    vec2 q_lookup = q_px;
    float q_tw = twistAngle * ob_twist_value(q_px, q_center);
    q_lookup = q_center + fx_rot(q_lookup - q_center, -q_tw);
    int q_axis = int(floor(rotationAxis + 0.5));
    float q_rot = rotation;
    vec2 q_rel_l = q_lookup - q_center;
    if (q_axis == 0 || q_axis == 3 || q_axis == 4 || q_axis == 6
        || q_axis == 7 || q_axis == 8)
        q_rel_l.y /= max(abs(cos(q_rot)), 0.12) * sign(cos(q_rot) + 1e-4);
    if (q_axis == 1 || q_axis == 3 || q_axis == 5 || q_axis == 6
        || q_axis == 8)
        q_rel_l.x /= max(abs(cos(q_rot)), 0.12) * sign(cos(q_rot) + 1e-4);
    if (q_axis == 2 || q_axis == 4 || q_axis == 5 || q_axis == 6)
        q_rel_l = fx_rot(q_rel_l, -q_rot);
    if (q_axis == 7 || q_axis == 8)
        q_rel_l = fx_rot(q_rel_l, -q_rot * 15.0);
    q_lookup = q_center + q_rel_l;

    vec2 q_cell = floor(q_lookup / q_spacing);
    vec4 q_best = vec4(0.0);
    float q_best_z = -1e9;
    float q_inst = instabilityState + q_time * scatterMotion;
    for (int q_n = 0; q_n < 49; ++q_n) {
        {
            vec2 q_id;
            if (q_n < 25) {
                q_id = q_cell + vec2(float(q_n % 5 - 2),
                                     float(q_n / 5 - 2));
            } else {
                float q_k = float(q_n - 25);
                float q_ang = q_k * 2.39996323;
                float q_rad_c = scatter * scatterSpread * 0.01
                              * (0.2 + 0.9 * fract(q_k * 0.618));
                vec2 q_cand = q_px - vec2(cos(q_ang), sin(q_ang)) * q_rad_c;
                q_id = floor(q_cand / q_spacing);
            }
            vec2 q_home = (q_id + 0.5) * q_spacing;
            vec2 q_r = fx_hash2(q_id + seed * 0.37);
            vec2 q_r2 = fx_hash2(q_id * 1.71 + seed * 0.91 + 7.0);
            // Forward transform of this ball (twist then scatter).
            vec2 q_pos = q_home;
            float q_tw2 = twistAngle * ob_twist_value(q_home, q_center);
            q_pos = q_center + fx_rot(q_pos - q_center, q_tw2);
            float q_scat = scatter * (0.25 + 0.75 * q_r2.x);
            vec2 q_off = vec2(cos(q_r.x * 6.2831853 + q_inst),
                              sin(q_r.x * 6.2831853 + q_inst))
                       * q_scat * scatterSpread * 0.01;
            q_off += vec2(sin(q_time * 1.7 + q_r.y * 6.2831853),
                          cos(q_time * 1.3 + q_r.x * 6.2831853))
                   * wobbleAmount;
            q_pos += q_off;
            // Rotation-axis foreshortening of the ball position.
            vec2 q_rel = q_pos - q_center;
            float q_z = 0.0;
            if (q_axis == 0 || q_axis == 3 || q_axis == 4 || q_axis == 6
                || q_axis == 7 || q_axis == 8) {
                q_z += sin(q_rot) * q_rel.y;
                q_rel.y *= cos(q_rot);
            }
            if (q_axis == 1 || q_axis == 3 || q_axis == 5 || q_axis == 6
                || q_axis == 8) {
                q_z += sin(q_rot) * q_rel.x;
                q_rel.x *= cos(q_rot);
            }
            if (q_axis == 2 || q_axis == 4 || q_axis == 5 || q_axis == 6)
                q_rel = fx_rot(q_rel, q_rot);
            if (q_axis == 7 || q_axis == 8)
                q_rel = fx_rot(q_rel, q_rot * 15.0);
            q_pos = q_center + q_rel;

            vec4 q_src_c = fx_src(fx_uv(q_home));
            vec2 q_rel_n = (q_home - q_center)
                         / max(aurea.region.zw * 0.5, vec2(1.0));
            q_z += displace * ob_displace_value(q_src_c, q_rel_n);
            float q_persp = clamp(1.0 + q_z * 0.0016 * depthScale, 0.15, 4.0);
            float q_rad = q_spacing * 0.5 * (ballSize * 0.01) * q_persp
                        * mix(1.0, 0.45 + q_r2.y * 1.1, sizeVariation * 0.01);
            if (q_rad < 0.2) continue;
            vec2 q_local = (q_px - q_pos) / q_rad;
            float q_d2 = dot(q_local, q_local);
            if (q_d2 > 1.44) continue;
            float q_cover = smoothstep(1.0, 1.0 - max(edgeSoftness, 0.001) / q_rad,
                                       sqrt(q_d2));
            if (q_cover <= 0.001) continue;
            // Colouring: Crisp / Medium / Smooth cell average.
            vec4 q_col = q_src_c;
            int q_cm = int(floor(coloring + 0.5));
            if (q_cm == 0) {
                q_col = fx_src(fx_uv(q_home + q_local * q_spacing * 0.4));
            } else if (q_cm == 2) {
                q_col = fx_blur_src(fx_uv(q_home), q_spacing * 0.55,
                                    ob_taps(quality) / 2);
            }
            vec4 q_s = fx_straight(q_col);
            float q_alpha = q_s.a * q_cover * (ballOpacity * 0.01);
            if (q_alpha <= 0.001) continue;
            vec3 q_n = vec3(q_local, sqrt(max(1.0 - q_d2, 0.0)));
            vec2 q_ld = fx_dir(lightAngle);
            vec3 q_l = normalize(vec3(q_ld * 0.62, 0.78));
            float q_sh_amt = shading / -75.0;
            float q_diff = 0.32 + 0.85 * max(dot(q_n, q_l), 0.0);
            float q_spec = pow(max(dot(q_n, normalize(q_l + vec3(0.0, 0.0, 1.0))), 0.0),
                               mix(90.0, 6.0, glossiness * 0.01))
                         * (highlight * 0.01);
            float q_rim = pow(1.0 - q_n.z, 3.0) * (rimLight * 0.01);
            vec3 q_rgb = q_s.rgb * mix(1.0, q_diff, clamp(q_sh_amt, -2.0, 2.0));
            if (q_sh_amt < 0.0) q_rgb = q_s.rgb * (2.0 - q_diff * abs(q_sh_amt));
            q_rgb += (vec3(q_spec) + rimColor.rgb * q_rim) * abs(q_sh_amt);
            q_rgb = ob_sat(q_rgb, colorSaturation * 0.01);
            q_rgb *= mix(1.0, clamp(q_persp, 0.3, 1.6), depthFade * 0.01);
            float q_depth_key = q_z + q_alpha * 8.0;
            if (q_depth_key > q_best_z) {
                q_best_z = q_depth_key;
                q_best = vec4(max(q_rgb, vec3(0.0)), clamp(q_alpha, 0.0, 1.0));
            }
        }
    }
    vec4 q_orig = fx_src(uv);
    vec4 q_bg = fx_straight(q_orig);
    q_bg.a *= backgroundOpacity * 0.01;
    vec4 q_out = fx_out(q_bg);
    q_out = vec4(q_best.rgb * q_best.a + q_out.rgb * (1.0 - q_best.a),
                 q_best.a + q_out.a * (1.0 - q_best.a));
    if (viewMode > 0.5) {
        float q_v = viewMode > 1.5 ? clamp(q_best_z * 0.004 + 0.5, 0.0, 1.0)
                                   : q_best.a;
        return fx_out(vec4(vec3(q_v), 1.0));
    }
    return q_out;
}
"""
PLUGINS.append(plug(
    "ball-action", "CC Ball Action", "CC Simulation",
    "Rebuilds the layer as a grid of shaded balls that can scatter, twist by a layer property and tumble in 3D.",
    [F("scatter", "Scatter", 0, 0, 2000),
     E("rotationAxis", "Rotation Axis",
       ["X Axis", "Y Axis", "Z Axis", "XY Axis", "XZ Axis", "YZ Axis",
        "XYZ Axis", "X15Z Axis", "XY15Z Axis"], 0),
     AA("rotation", "Rotation"),
     E("twistProperty", "Twist Property",
       ["X Axis", "Y Axis", "Center-X", "Center-Y", "Radius", "Random",
        "Red", "Green", "Blue", "Brightness", "Diamond", "Rectangle",
        "Fast Top"], 0),
     AA("twistAngle", "Twist Angle"),
     F("gridSpacing", "Grid Spacing", 10, 1, 400),
     F("ballSize", "Ball Size", 100, 0, 400),
     AA("instabilityState", "Instability State"),
     # AE 24.2 additions + extensions
     E("coloring", "Coloring", ["Crisp", "Medium", "Smooth"], 1),
     F("shading", "Shading", -75, -300, 300),
     F("displace", "Displace", 0, -1000, 1000),
     E("displaceProperty", "Displace Property",
       ["Red", "Green", "Blue", "Brightness", "Saturation", "RGB",
        "Radius", "Diamond", "Spherize"], 3),
     F("scatterMotion", "Scatter Motion (deg/sec)", 0, -720, 720),
     F("scatterSpread", "Scatter Spread (%)", 100, 0, 300),
     F("sizeVariation", "Ball Size Variation (%)", 0, 0, 100),
     F("ballOpacity", "Ball Opacity (%)", 100, 0, 100),
     F("backgroundOpacity", "Background Opacity (%)", 0, 0, 100),
     A("lightAngle", "Light Angle", -45),
     F("highlight", "Highlight (%)", 55, 0, 300),
     F("glossiness", "Glossiness (%)", 35, 0, 100),
     F("rimLight", "Rim Light (%)", 18, 0, 200),
     C("rimColor", "Rim Color", "#BFD8FF"),
     F("depthScale", "Depth Scale (%)", 100, 0, 400),
     F("depthFade", "Depth Fade (%)", 35, 0, 100),
     F("edgeSoftness", "Edge Softness (px)", 1, 0, 20),
     F("colorSaturation", "Ball Saturation (%)", 100, 0, 300),
     F("wobbleAmount", "Idle Wobble (px)", 0, 0, 60),
     F("animSpeed", "Animation Speed (%)", 100, -400, 400),
     QUALITY(), VIEW(["Result", "Ball Alpha", "Depth"]), SEED()],
    [preset("Default"),
     preset("Tight Mosaic", gridSpacing=6, ballSize=92, coloring=0),
     preset("Loose Pearls", gridSpacing=26, ballSize=78, highlight=110,
            glossiness=12, rimLight=45),
     preset("Scatter Burst", scatter=260, scatterMotion=25, ballSize=85),
     preset("Galaxy Whirl", scatter=120, twistProperty=4, twistAngle=140,
            gridSpacing=14, ballSize=70, backgroundOpacity=12),
     preset("Brightness Twist", twistProperty=9, twistAngle=180,
            gridSpacing=12, ballSize=95),
     preset("Diamond Twist", twistProperty=10, twistAngle=120,
            gridSpacing=16, coloring=2),
     preset("Tumble X", rotationAxis=0, rotation=55, scatter=40,
            gridSpacing=13),
     preset("Displace Relief", displace=420, displaceProperty=3,
            gridSpacing=11, ballSize=88, depthFade=70),
     preset("CRT Dots", gridSpacing=4, ballSize=55, shading=-30,
            highlight=8, colorSaturation=140),
     preset("Flat Confetti", shading=0, highlight=0, rimLight=0,
            gridSpacing=18, ballSize=105, sizeVariation=45),
     preset("Chrome Beads", shading=-160, highlight=190, glossiness=8,
            rimLight=80, gridSpacing=20, ballSize=96),
     preset("Exploding Logo", scatter=520, scatterSpread=160,
            instabilityState=70, ballSize=80, gridSpacing=15),
     preset("Gentle Drift", scatter=55, wobbleAmount=7, scatterMotion=8,
            gridSpacing=17, ballSize=82, backgroundOpacity=25)],
    [(1.0, BALL_GLSL)], 320))

# ============================== CC Bubbles ================================
# Reflection Type menu kept from existing build (Inverse/World); Shading
# default None kept (bubbles still read via the reflected layer).
BUBBLES_GLSL = COMMON_GLSL + r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_px = fx_px(uv);
    float q_time = aurea.time.x * animSpeed * 0.01;
    float q_amount = clamp(bubbleAmount / 400.0, 0.0, 1.0);
    float q_cell = mix(190.0, 42.0, q_amount) / max(densityScale * 0.01, 0.05);
    vec2 q_grid = floor(q_px / q_cell);
    vec4 q_orig = fx_src(uv);
    vec4 q_acc = vec4(0.0);  // premultiplied bubble layer
    float q_best_rim = 0.0;
    for (int q_j = -2; q_j <= 2; ++q_j) {
        for (int q_i = -2; q_i <= 2; ++q_i) {
            vec2 q_id = q_grid + vec2(float(q_i), float(q_j));
            vec2 q_r = fx_hash2(q_id + seed * 0.53);
            vec2 q_r2 = fx_hash2(q_id * 1.37 + seed * 0.29 + 3.0);
            if (q_r2.x > 0.25 + q_amount * 0.75) continue;
            float q_rad = q_cell * 0.42 * bubbleSize
                        * mix(1.0, 0.4 + q_r2.y * 1.25, sizeVariation * 0.01)
                        * radiusScale * 0.01;
            if (q_rad < 1.5) continue;
            float q_rise = bubbleSpeed * 90.0 * (0.55 + q_r.y)
                         * (1.0 + buoyancy * 0.01);
            float q_span = aurea.region.w + q_rad * 4.0;
            float q_y = mod((q_id.y + q_r.y) * q_cell - q_time * q_rise,
                            q_span) - q_rad * 2.0;
            float q_x = (q_id.x + 0.15 + q_r.x * 0.7) * q_cell
                      + sin(q_time * wobbleFrequency * 2.2 + q_r.y * 6.2831853)
                      * wobbleAmplitude * (0.4 + q_r2.x);
            q_x += windDrift * q_time * 12.0;
            q_x = mod(q_x, aurea.region.z + q_cell * 2.0) - q_cell;
            vec2 q_center = vec2(q_x, q_y);
            vec2 q_local = (q_px - q_center) / q_rad;
            // Wobble: elliptical squash oscillating per bubble.
            float q_wob = sin(q_time * wobbleFrequency * 3.1
                              + q_r.x * 6.2831853) * wobbleShape * 0.01;
            q_local *= vec2(1.0 + q_wob, 1.0 - q_wob);
            float q_d = length(q_local);
            if (q_d > 1.25) continue;
            float q_cover = smoothstep(1.0, 1.0 - max(edgeSoftness, 0.001) / q_rad, q_d);
            if (q_cover <= 0.001) continue;
            // Reflected layer: Inverse flips the sample through the centre,
            // World mirrors it like a chrome ball.
            vec2 q_refl_uv;
            if (reflectionType < 0.5) {
                q_refl_uv = fx_uv(q_center - q_local * q_rad * reflectionScale * 0.01);
            } else {
                vec3 q_n = vec3(q_local, sqrt(max(1.0 - q_d * q_d, 0.0)));
                vec3 q_refl = reflect(vec3(0.0, 0.0, -1.0), q_n);
                q_refl_uv = uv + fx_uv(q_refl.xy * q_rad * 2.4 * reflectionScale * 0.01);
            }
            vec4 q_refl_c = fx_straight(fx_src(q_refl_uv));
            vec3 q_rgb = q_refl_c.rgb;
            float q_src_a = fx_straight(fx_src(fx_uv(q_center))).a;
            float q_alpha = q_cover * (bubbleOpacity * 0.01)
                          * mix(1.0, q_src_a, sourceAlpha * 0.01);
            // Shading Type
            int q_sh = int(floor(shadingType + 0.5));
            float q_shade = 1.0;
            if (q_sh == 1) q_shade = 1.0 + (1.0 - q_d) * 0.55;
            else if (q_sh == 2) q_shade = 1.0 - (1.0 - q_d) * 0.55;
            else if (q_sh == 3) q_alpha *= smoothstep(1.0, 0.1, q_d);
            else if (q_sh == 4) q_alpha *= smoothstep(0.05, 0.95, q_d);
            q_rgb *= q_shade;
            // Soap-film iridescence + rim + specular glint.
            float q_film = pow(1.0 - sqrt(max(1.0 - q_d * q_d, 0.0)), 1.6);
            vec3 q_irid = 0.5 + 0.5 * cos(6.2831853
                        * (q_film * iridescenceFreq + vec3(0.0, 0.33, 0.67))
                        + q_r.x * 6.2831853);
            q_rgb += q_irid * q_film * (iridescence * 0.01);
            float q_rim = smoothstep(0.72, 0.99, q_d) * smoothstep(1.02, 0.96, q_d);
            q_rgb += rimColor.rgb * q_rim * (rimLight * 0.01);
            vec2 q_hi_pos = fx_rot(vec2(-0.38, -0.42), highlightAngle);
            float q_hi = smoothstep(0.34, 0.0, length(q_local - q_hi_pos));
            q_rgb += vec3(q_hi * q_hi * (highlight * 0.01));
            q_rgb = mix(q_rgb, tintColor.rgb * (0.35 + q_shade * 0.65),
                        tintAmount * 0.01);
            q_rgb = ob_sat(q_rgb, colorSaturation * 0.01);
            q_best_rim = max(q_best_rim, q_rim * q_cover);
            float q_a = clamp(q_alpha * (0.35 + 0.65 * max(q_refl_c.a, 0.25)), 0.0, 1.0);
            q_acc = vec4(q_rgb * q_a + q_acc.rgb * (1.0 - q_a),
                         q_a + q_acc.a * (1.0 - q_a));
        }
    }
    vec4 q_bg = fx_straight(q_orig);
    q_bg.a *= backgroundOpacity * 0.01;
    vec4 q_out = fx_out(q_bg);
    q_out = vec4(q_acc.rgb + q_out.rgb * (1.0 - q_acc.a),
                 q_acc.a + q_out.a * (1.0 - q_acc.a));
    if (viewMode > 0.5) {
        float q_v = viewMode > 1.5 ? q_best_rim : q_acc.a;
        return fx_out(vec4(vec3(q_v), 1.0));
    }
    return q_out;
}
"""
PLUGINS.append(plug(
    "bubbles", "CC Bubbles", "CC Simulation",
    "Fills the layer with rising soap bubbles that reflect and refract the layer inside each sphere.",
    [F("bubbleAmount", "Bubble Amount", 100, 0, 10000),
     F("bubbleSpeed", "Bubble Speed", 0.5, -10, 10),
     F("wobbleAmplitude", "Wobble Amplitude", 5, 0, 500),
     F("wobbleFrequency", "Wobble Frequency", 1, 0, 50),
     F("bubbleSize", "Bubble Size", 1, 0, 20),
     E("reflectionType", "Reflection Type",
       ["Inverse Reflection", "World Reflection"], 0),
     E("shadingType", "Shading Type",
       ["None", "Lighten", "Darken", "Fade Inwards", "Fade Outwards"], 0),
     F("densityScale", "Density Scale (%)", 100, 10, 400),
     F("sizeVariation", "Size Variation (%)", 55, 0, 100),
     F("radiusScale", "Radius Scale (%)", 100, 10, 300),
     F("bubbleOpacity", "Bubble Opacity (%)", 92, 0, 100),
     F("backgroundOpacity", "Background Opacity (%)", 100, 0, 100),
     F("sourceAlpha", "Source Alpha Mask (%)", 0, 0, 100),
     F("reflectionScale", "Reflection Scale (%)", 100, 0, 400),
     F("iridescence", "Iridescence (%)", 38, 0, 200),
     F("iridescenceFreq", "Iridescence Frequency", 1.6, 0, 8),
     F("rimLight", "Rim Light (%)", 55, 0, 300),
     C("rimColor", "Rim Color", "#D8ECFF"),
     F("highlight", "Highlight (%)", 85, 0, 300),
     A("highlightAngle", "Highlight Angle", 0),
     F("wobbleShape", "Wobble Shape (%)", 14, 0, 80),
     F("buoyancy", "Buoyancy (%)", 0, -90, 300),
     F("windDrift", "Wind Drift", 0, -10, 10),
     F("tintAmount", "Tint Amount (%)", 0, 0, 100),
     C("tintColor", "Tint Color", "#9FD4FF"),
     F("colorSaturation", "Bubble Saturation (%)", 100, 0, 300),
     F("edgeSoftness", "Edge Softness (px)", 1.2, 0, 20),
     F("animSpeed", "Animation Speed (%)", 100, -400, 400),
     VIEW(["Result", "Bubble Alpha", "Rim"]), SEED()],
    [preset("Default"),
     preset("Soap Party", bubbleAmount=420, bubbleSize=0.8,
            iridescence=95, shadingType=1),
     preset("Champagne", bubbleAmount=900, bubbleSize=0.32, bubbleSpeed=1.6,
            backgroundOpacity=70, highlight=130),
     preset("Underwater", bubbleAmount=260, bubbleSpeed=0.35,
            tintAmount=35, tintColor="#1E6FA8", backgroundOpacity=85,
            wobbleAmplitude=14),
     preset("Chrome Balls", reflectionType=1, bubbleAmount=120,
            bubbleSize=1.5, iridescence=0, rimLight=20, highlight=160),
     preset("Smoke Puffs", shadingType=3, bubbleAmount=180, bubbleSize=1.8,
            bubbleSpeed=0.25, tintAmount=70, tintColor="#8A8A92",
            iridescence=0, highlight=10),
     preset("Dark Orbs", shadingType=2, reflectionType=1, bubbleAmount=90,
            bubbleSize=1.7, backgroundOpacity=40),
     preset("Falling Drops", bubbleSpeed=-0.9, bubbleAmount=300,
            bubbleSize=0.55, wobbleShape=30),
     preset("Giant Bubble", bubbleAmount=12, bubbleSize=3.2,
            iridescence=80, rimLight=90),
     preset("Foam Bath", bubbleAmount=1400, bubbleSize=0.42,
            bubbleSpeed=0.12, shadingType=4, backgroundOpacity=30),
     preset("Neon Rim", rimColor="#FF4FD8", rimLight=190, bubbleAmount=200,
            backgroundOpacity=25, tintAmount=25, tintColor="#30104A"),
     preset("Slow Drift", bubbleSpeed=0.08, wobbleAmplitude=26,
            wobbleFrequency=0.4, windDrift=1.5, bubbleAmount=160),
     preset("Logo Bubbles", sourceAlpha=100, bubbleAmount=650,
            bubbleSize=0.5, backgroundOpacity=0),
     preset("Pearl Spheres", shadingType=1, iridescence=22,
            tintAmount=45, tintColor="#F2E8DC", bubbleSize=1.2,
            bubbleAmount=140, highlight=60)],
    [(1.0, BUBBLES_GLSL)], 160))

# ============================== CC Drizzle ================================
# Defaults corrected to documented panel values (Longevity 1, Displacement
# 5, Ripple Height 30, Light Height 25, Ambient/Diffuse 0, Specular 20,
# Roughness 0.05). Promo: Displacement 14 so ripples read on a still.
DRIZZLE_GLSL = COMMON_GLSL + r"""
// Expanding ring-wave height field from hash-placed drips; returns
// (height, splash) and accumulates the analytic gradient in q_grad.
float ob_ripple_field(vec2 q_px, out vec2 q_grad, out float q_splash) {
    float q_time = aurea.time.x * animSpeed * 0.01;
    float q_cell = mix(340.0, 64.0, clamp(dripRate / 60.0, 0.0, 1.0))
                 / max(densityScale * 0.01, 0.05);
    vec2 q_grid = floor(q_px / q_cell);
    float q_h = 0.0; q_grad = vec2(0.0); q_splash = 0.0;
    float q_life = max(longevity, 0.05);
    for (int q_j = -2; q_j <= 2; ++q_j) {
        for (int q_i = -2; q_i <= 2; ++q_i) {
            vec2 q_id = q_grid + vec2(float(q_i), float(q_j));
            for (int q_k = 0; q_k < 2; ++q_k) {
                vec2 q_r = fx_hash2(q_id * 1.31 + float(q_k) * 17.7
                                    + seed * 0.61);
                vec2 q_r2 = fx_hash2(q_id * 2.17 + float(q_k) * 9.3
                                     + seed * 0.23 + 5.0);
                if (q_k == 1 && q_r2.x > clamp(dripRate / 30.0, 0.0, 1.0))
                    continue;
                vec2 q_center = (q_id + 0.12 + q_r * 0.76) * q_cell;
                float q_age = fract(q_time / q_life + q_r2.y) * q_life;
                float q_t01 = q_age / q_life;
                float q_speed = spreading * 1.15 * (0.7 + q_r.x * 0.6);
                float q_radius = q_age * q_speed + 2.0;
                vec2 q_d = q_px - q_center;
                float q_dist = length(q_d);
                float q_wave_len = max(rippleWavelength, 2.0);
                float q_env = exp(-abs(q_dist - q_radius)
                                  / max(q_wave_len * ringWidth, 1.0))
                            * (1.0 - q_t01) * (1.0 - q_t01)
                            * smoothstep(0.0, 0.06, q_t01);
                float q_phase = (q_dist - q_radius) / q_wave_len
                              * 6.2831853 - rippling * q_t01;
                float q_wave = sin(q_phase) * q_env;
                q_h += q_wave;
                vec2 q_dir = q_d / max(q_dist, 0.001);
                q_grad += q_dir * cos(q_phase) * q_env
                        * (6.2831853 / q_wave_len);
                // Splash crown at impact.
                float q_crown = exp(-q_dist * q_dist
                                    / max(splashSize * splashSize, 1.0))
                              * exp(-q_age * 9.0) * splashAmount;
                q_splash += q_crown;
                q_h += q_crown * 0.6;
                q_grad += -q_dir * q_crown * 0.08;
            }
        }
    }
    return q_h;
}
vec4 aurea_main(vec2 uv) {
    vec2 q_px = fx_px(uv);
    vec2 q_grad; float q_splash;
    float q_h = ob_ripple_field(q_px, q_grad, q_splash);
    // Ambient micro-waves so the surface never looks frozen.
    float q_time = aurea.time.x * animSpeed * 0.01;
    vec2 q_micro_p = q_px * 0.045 + vec2(q_time * 0.35, q_time * 0.22);
    float q_micro = fx_noise(q_micro_p) - 0.5;
    q_grad += vec2(fx_noise(q_micro_p + vec2(0.35, 0.0)) - fx_noise(q_micro_p - vec2(0.35, 0.0)),
                   fx_noise(q_micro_p + vec2(0.0, 0.35)) - fx_noise(q_micro_p - vec2(0.0, 0.35)))
            * microWaves * 0.02;
    vec2 q_offset = q_grad * displacement * 1.6
                  + vec2(q_h, q_micro) * refraction * 0.35;
    vec2 q_suv = uv + fx_uv(q_offset);
    vec4 q_src_c = fx_src(q_suv);
    vec4 q_s = fx_straight(q_src_c);
    vec3 q_n = normalize(vec3(-q_grad * rippleHeight * 0.055
                              - vec2(q_h) * surfaceTension * 0.02, 1.0));
    vec3 q_rgb = ob_shade(q_s.rgb, q_n, uv, lightUsing, lightType,
                          lightPosition, lightHeight, lightDirection,
                          lightIntensity, lightColor.rgb, ambient, diffuse,
                          specular, roughness, metal);
    // Keep the layer readable: shading is additive over the refracted base.
    q_rgb = mix(q_s.rgb, q_rgb, shadingMix * 0.01);
    q_rgb += lightColor.rgb * clamp(q_splash, 0.0, 1.5) * 0.35
           * (specular * 0.01 + 0.3);
    q_rgb = mix(q_rgb, waterTint.rgb * (0.4 + fx_luma(q_rgb)),
                waterTintAmount * 0.01);
    float q_alpha = q_s.a;
    q_alpha = max(q_alpha, clamp(abs(q_h) * foamAmount * 0.01, 0.0, 1.0)
                          * foamOpacity * 0.01);
    q_rgb += foamColor.rgb * clamp(abs(q_h) - 0.55, 0.0, 1.0)
           * foamAmount * 0.012;
    // Falling rain streaks above the surface (extension).
    if (rainStreaks > 0.5) {
        vec2 q_rp = vec2(q_px.x + q_px.y * rainSlant * 0.01,
                         q_px.y + q_time * rainSpeed);
        vec2 q_rcell = vec2(26.0, 150.0) / max(rainDensity * 0.01, 0.05);
        vec2 q_rid = floor(q_rp / q_rcell);
        float q_streak = 0.0;
        for (int q_j = -1; q_j <= 1; ++q_j) {
            vec2 q_id = q_rid + vec2(0.0, float(q_j));
            vec2 q_r = fx_hash2(q_id + seed * 0.77);
            vec2 q_c = (q_id + vec2(q_r.x, 0.5)) * q_rcell;
            float q_len = q_rcell.y * (0.35 + q_r.y * 0.5);
            vec2 q_seg = ob_seg(q_rp, q_c - vec2(0.0, q_len * 0.5),
                                q_c + vec2(0.0, q_len * 0.5));
            q_streak = max(q_streak, smoothstep(1.6, 0.3, q_seg.x)
                           * sin(q_seg.y * 3.14159265));
        }
        q_rgb += rainColor.rgb * q_streak * (rainStreaks * 0.01) * 0.5;
        q_alpha = max(q_alpha, q_streak * rainStreaks * 0.004);
    }
    if (viewMode > 0.5) {
        float q_v = viewMode > 1.5 ? clamp(q_h * 0.5 + 0.5, 0.0, 1.0)
                                   : clamp(length(q_grad) * 2.0, 0.0, 1.0);
        return fx_out(vec4(vec3(q_v), 1.0));
    }
    return fx_out(vec4(max(q_rgb, vec3(0.0)), clamp(q_alpha, 0.0, 1.0)));
}
"""
PLUGINS.append(plug(
    "drizzle", "CC Drizzle", "CC Simulation",
    "Rain drips strike the layer as expanding ripples that refract and glisten across its surface.",
    [F("dripRate", "Drip Rate", 10, 0, 200),
     F("longevity", "Longevity (sec)", 1, 0.02, 30),
     AA("rippling", "Rippling", 360),
     F("displacement", "Displacement", 14, 0, 100),
     F("rippleHeight", "Ripple Height", 30, 0, 200),
     F("spreading", "Spreading", 100, 0, 1000),
     ] + LIGHT(0, 0, 20, 0.05, 100, 25) + [
     F("densityScale", "Density Scale (%)", 100, 10, 400),
     F("rippleWavelength", "Ripple Wavelength (px)", 26, 4, 160),
     F("ringWidth", "Ring Width", 1.6, 0.2, 6),
     F("splashAmount", "Splash Amount (%)", 55, 0, 300),
     F("splashSize", "Splash Size (px)", 7, 1, 60),
     F("refraction", "Refraction (%)", 45, 0, 300),
     F("surfaceTension", "Surface Tension (%)", 40, 0, 200),
     F("microWaves", "Micro Waves (%)", 22, 0, 200),
     F("shadingMix", "Shading Mix (%)", 72, 0, 100),
     F("waterTintAmount", "Water Tint (%)", 0, 0, 100),
     C("waterTint", "Water Tint Color", "#2E5F7A"),
     F("foamAmount", "Foam Amount (%)", 0, 0, 200),
     F("foamOpacity", "Foam Opacity (%)", 70, 0, 100),
     C("foamColor", "Foam Color", "#EAF6FF"),
     F("rainStreaks", "Rain Streaks (%)", 0, 0, 200),
     F("rainDensity", "Rain Density (%)", 100, 10, 400),
     F("rainSpeed", "Rain Speed (px/sec)", 900, 0, 4000),
     F("rainSlant", "Rain Slant (%)", 12, -100, 100),
     C("rainColor", "Rain Color", "#CFE4F2"),
     F("animSpeed", "Animation Speed (%)", 100, -400, 400),
     VIEW(["Result", "Ripple Gradient", "Height Field"]), SEED()],
    [preset("Default"),
     preset("Puddle", dripRate=16, displacement=22, rippleHeight=55,
            waterTintAmount=30, microWaves=8),
     preset("Heavy Rain", dripRate=90, rainStreaks=120, rainDensity=220,
            displacement=26, splashAmount=130, spreading=150),
     preset("Gentle Shower", dripRate=4, longevity=2.2, displacement=8,
            rippleHeight=18, spreading=70),
     preset("Mercury Surface", metal=100, specular=140, roughness=0.02,
            displacement=30, shadingMix=100, dripRate=22),
     preset("Oil Slick", waterTintAmount=55, waterTint="#3A2E5F",
            displacement=18, specular=90, microWaves=45),
     preset("Foamy Shore", foamAmount=130, foamOpacity=85, dripRate=55,
            splashAmount=90, spreading=190),
     preset("Slow Motion", animSpeed=22, longevity=3.5, dripRate=26,
            splashAmount=170, splashSize=13),
     preset("Glass Distort", displacement=48, refraction=130,
            rippleHeight=12, specular=30, shadingMix=35),
     preset("Night Rain", rainStreaks=90, lightIntensity=55,
            lightColor="#9FC4FF", waterTintAmount=35,
            waterTint="#14283E", dripRate=40),
     preset("Golden Hour", lightColor="#FFC98A", lightDirection=-115,
            specular=120, dripRate=14, displacement=18),
     preset("Frozen Ripples", animSpeed=0, dripRate=30, displacement=20,
            rippleHeight=70),
     preset("Acid Pool", waterTintAmount=65, waterTint="#57B32E",
            foamAmount=70, foamColor="#D8FFB0", dripRate=34,
            splashAmount=110),
     preset("Minimal Rings", dripRate=6, ringWidth=0.7,
            rippleWavelength=44, displacement=10, shadingMix=45,
            microWaves=0)],
    [(1.0, DRIZZLE_GLSL)], 96))

# ============================== CC Glue Gun ===============================
# Original concept (Cycore manual): a brush paints blobby, reflective
# "glue/toothpaste" along the animated Brush Position; Paint Style Plain =
# static toothpaste stroke, Wobbly = liquid moving stroke. AUREA has no
# keyframe trail state, so the stroke is reconstructed analytically along
# a path from Stroke Start (extension) to Brush Position, revealed over
# Time Span; Path Style extensions give writing-like strokes.
GLUE_GLSL = COMMON_GLSL + r"""
vec2 ob_brush_path(float q_t) {
    int q_m = int(floor(pathStyle + 0.5));
    vec2 q_a = fx_px(strokeStart);
    vec2 q_b = fx_px(brushPosition);
    vec2 q_p = mix(q_a, q_b, q_t);
    vec2 q_dir = q_b - q_a;
    float q_len = max(length(q_dir), 1.0);
    vec2 q_side = vec2(-q_dir.y, q_dir.x) / q_len;
    if (q_m == 1)  // Arc
        q_p += q_side * sin(q_t * 3.14159265) * arcHeight;
    else if (q_m == 2)  // Sine writing
        q_p += q_side * sin(q_t * sineWaves * 6.2831853) * arcHeight
             * sin(q_t * 3.14159265);
    else if (q_m == 3) {  // Circle around centre
        vec2 q_c = fx_px(vec2(0.5));
        float q_ang = q_t * 6.2831853 * sineWaves + pathPhase;
        q_p = q_c + vec2(cos(q_ang), sin(q_ang))
            * vec2(aurea.region.z, aurea.region.w) * 0.3
            * (arcHeight / 120.0 + 0.35);
        q_p = mix(q_a, q_p, smoothstep(0.0, 0.12, q_t));
    } else if (q_m == 4) {  // Lissajous scribble
        vec2 q_c = fx_px(vec2(0.5));
        q_p = q_c + vec2(sin(q_t * sineWaves * 6.2831853 + pathPhase),
                         sin(q_t * sineWaves * 4.0 * 3.14159265))
            * vec2(aurea.region.z, aurea.region.w) * 0.32
            * (arcHeight / 120.0 + 0.35);
        q_p = mix(q_a, q_p, smoothstep(0.0, 0.1, q_t));
    }
    return q_p;
}
vec4 aurea_main(vec2 uv) {
    vec2 q_px = fx_px(uv);
    float q_time = aurea.time.x * animSpeed * 0.01;
    float q_progress = timeSpan > 0.01
        ? clamp(q_time / timeSpan, 0.0, 1.0) : 1.0;
    q_progress = mix(q_progress, 1.0, strokeComplete * 0.01);
    int q_blobs = int(clamp(density * 0.9, 6.0, 64.0));
    float q_field = 0.0;
    vec2 q_grad = vec2(0.0);
    vec2 q_weighted = vec2(0.0);
    float q_wsum = 0.0;
    float q_age_fade = 1.0;
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_blobs) break;
        float q_t = float(q_i) / float(max(q_blobs - 1, 1));
        if (q_t > q_progress) break;
        vec2 q_c = ob_brush_path(q_t);
        vec2 q_r = fx_hash2(vec2(float(q_i), seed));
        // Paint Style: Wobbly blobs orbit their path point.
        if (paintStyle > 0.5) {
            float q_wt = q_time * wobbleSpeed * 0.045 + q_r.x * 6.2831853;
            q_c += vec2(sin(q_wt), cos(q_wt * 1.23 + q_r.y * 6.2831853))
                 * vec2(wobbleWidth, wobbleHeight) * 0.32;
        }
        q_c += (q_r - 0.5) * blobScatter;
        float q_taper = mix(1.0, sin(clamp(q_t / max(q_progress, 0.001),
                                           0.0, 1.0) * 3.14159265),
                            taperEnds * 0.01);
        float q_rad = strokeWidth * 0.5 * (0.55 + q_taper * 0.65)
                    * mix(1.0, 0.6 + q_r.y * 0.8, blobVariation * 0.01);
        // Head blob swells where the brush currently sits.
        q_rad *= 1.0 + headSwell * 0.01
               * exp(-abs(q_t - q_progress) * 14.0);
        vec2 q_d = q_px - q_c;
        float q_d2 = dot(q_d, q_d);
        float q_fall = exp(-q_d2 / max(q_rad * q_rad, 1.0));
        float q_w = q_fall * (strength * 0.016);
        q_field += q_w;
        q_grad += q_d * (q_w * -2.0 / max(q_rad * q_rad, 1.0));
        q_weighted += q_c * q_w;
        q_wsum += q_w;
    }
    float q_thresh = 0.62;
    float q_mask = smoothstep(q_thresh - edgeSoftness * 0.02,
                              q_thresh + edgeSoftness * 0.02, q_field);
    vec4 q_orig = fx_src(uv);
    if (q_mask <= 0.001) {
        vec4 q_bg = fx_straight(q_orig);
        q_bg.a *= backgroundOpacity * 0.01;
        return fx_out(q_bg);
    }
    vec2 q_center = q_wsum > 0.001 ? q_weighted / q_wsum : q_px;
    vec3 q_n = normalize(vec3(-q_grad * normalStrength, 1.0));
    // Reflection mirrors the source layer across the glue surface.
    vec2 q_refl_uv = uv + fx_uv(q_n.xy * strokeWidth * 1.4)
                   + fx_uv((q_center - q_px) * 0.35);
    vec4 q_refl_c = fx_straight(fx_src(q_refl_uv));
    vec3 q_paint = mix(paintColor.rgb, q_refl_c.rgb, reflection * 0.01);
    q_paint = mix(q_paint, fx_straight(q_orig).rgb, sourceTint * 0.01);
    vec3 q_rgb = ob_shade(q_paint, q_n, uv, lightUsing, lightType,
                          lightPosition, lightHeight, lightDirection,
                          lightIntensity, lightColor.rgb, ambient, diffuse,
                          specular, roughness, metal);
    q_rgb += vec3(pow(max(dot(q_n, normalize(vec3(-0.35, -0.45, 0.82))), 0.0),
                      mix(120.0, 8.0, glossiness * 0.01)))
           * (glossHighlight * 0.01);
    float q_alpha = q_mask * (paintOpacity * 0.01);
    vec4 q_bg = fx_straight(q_orig);
    q_bg.a *= backgroundOpacity * 0.01;
    vec4 q_out = fx_out(q_bg);
    q_out = vec4(q_rgb * q_alpha + q_out.rgb * (1.0 - q_alpha),
                 q_alpha + q_out.a * (1.0 - q_alpha));
    if (viewMode > 0.5) {
        float q_v = viewMode > 1.5 ? clamp(q_field, 0.0, 1.0) : q_mask;
        return fx_out(vec4(vec3(q_v), 1.0));
    }
    return q_out;
}
"""
PLUGINS.append(plug(
    "glue-gun", "CC Glue Gun", "CC Generate",
    "Paints a glossy blobby glue stroke along the brush path, mirroring the layer in its wet surface.",
    [P("brushPosition", "Brush Position", [0.78, 0.58]),
     F("strokeWidth", "Stroke Width", 30, 1, 400),
     F("density", "Density", 60, 0, 100),
     F("timeSpan", "Time Span (sec)", 0, 0, 60),
     F("reflection", "Reflection", 60, 0, 100),
     F("strength", "Strength", 60, 0, 200),
     E("paintStyle", "Paint Style", ["Plain", "Wobbly"], 0),
     F("wobbleWidth", "Wobble Width", 30, 0, 200),
     F("wobbleHeight", "Wobble Height", 30, 0, 200),
     F("wobbleSpeed", "Wobble Speed", 50, 0, 400),
     ] + LIGHT(80, 40, 100, 0.06, 0, 45) + [
     P("strokeStart", "Stroke Start", [0.18, 0.42]),
     E("pathStyle", "Path Style",
       ["Straight", "Arc", "Sine Writing", "Circle", "Lissajous"], 2),
     F("arcHeight", "Path Height (px)", 90, -600, 600),
     F("sineWaves", "Path Waves", 2.5, 0, 12),
     F("pathPhase", "Path Phase (rad)", 0, -6.3, 6.3),
     F("strokeComplete", "Stroke Complete (%)", 100, 0, 100),
     C("paintColor", "Paint Color", "#F4F1EA"),
     F("paintOpacity", "Paint Opacity (%)", 100, 0, 100),
     F("sourceTint", "Source Tint (%)", 0, 0, 100),
     F("backgroundOpacity", "Background Opacity (%)", 100, 0, 100),
     F("taperEnds", "Taper Ends (%)", 35, 0, 100),
     F("headSwell", "Brush Head Swell (%)", 25, 0, 200),
     F("blobScatter", "Blob Scatter (px)", 0, 0, 80),
     F("blobVariation", "Blob Size Variation (%)", 30, 0, 100),
     F("normalStrength", "Surface Relief (%)", 100, 0, 300),
     F("glossHighlight", "Gloss Highlight (%)", 45, 0, 300),
     F("glossiness", "Glossiness (%)", 30, 0, 100),
     F("edgeSoftness", "Edge Softness (%)", 18, 0, 100),
     F("animSpeed", "Animation Speed (%)", 100, -400, 400),
     VIEW(["Result", "Stroke Mask", "Blob Field"]), SEED()],
    [preset("Default"),
     preset("Toothpaste", paintStyle=0, pathStyle=1, strokeWidth=44,
            density=85, reflection=18, paintColor="#FFFFFF",
            taperEnds=55),
     preset("Liquid Wobble", paintStyle=1, wobbleWidth=70,
            wobbleHeight=55, wobbleSpeed=90, reflection=85,
            pathStyle=2),
     preset("Chrome Writing", reflection=100, metal=100, strokeWidth=26,
            pathStyle=2, sineWaves=3.5, specular=160),
     preset("Honey Drip", paintColor="#D98A1F", reflection=35,
            paintStyle=1, wobbleSpeed=22, strokeWidth=38,
            glossHighlight=90),
     preset("Neon Gel", paintColor="#22E6C8", reflection=25,
            backgroundOpacity=25, pathStyle=4, strokeWidth=22,
            glossHighlight=120),
     preset("Circle Seal", pathStyle=3, sineWaves=1, arcHeight=170,
            strokeWidth=34, reflection=70),
     preset("Thin Icing", strokeWidth=13, density=95, pathStyle=2,
            sineWaves=4, taperEnds=70, paintColor="#FFF6EC"),
     preset("Fat Slug", strokeWidth=95, density=45, blobVariation=60,
            paintStyle=1, wobbleWidth=40, wobbleHeight=25),
     preset("Writing Reveal", timeSpan=3, strokeComplete=0,
            pathStyle=2, headSwell=70),
     preset("Mirror Ribbon", reflection=95, strokeWidth=58,
            pathStyle=1, arcHeight=180, normalStrength=160),
     preset("Red Wax", paintColor="#9E1420", reflection=30,
            specular=70, roughness=0.22, pathStyle=1),
     preset("Splatter Trail", blobScatter=42, density=80,
            strokeWidth=24, blobVariation=85, pathStyle=0),
     preset("Ghost Glue", paintOpacity=45, reflection=80,
            backgroundOpacity=100, strokeWidth=40, pathStyle=4)],
    [(1.0, GLUE_GLSL)], 200))

# ================================ CC Hair =================================
# Defaults corrected: Weight 0.2, Density 100, Color #594026, Brightness
# 100, Color Inheritance 0 (promo 55 so hair follows the layer on a still).
# No Map Property in the original Hairfall Map group; map value = luminance
# of Map Layer (or source). Strands grow from roots whose alpha/map passes.
HAIR_GLSL = COMMON_GLSL + r"""
float ob_hair_map(vec2 q_uv) {
    vec4 q_c = mapLayer_connected ? textureLod(mapLayer, q_uv, 0.0)
                                  : fx_src(q_uv);
    if (mapSoftness > 0.5) {
        vec2 q_e = fx_uv(vec2(mapSoftness * 0.35));
        vec4 q_b = fx_src(q_uv + vec2(q_e.x, 0.0))
                 + fx_src(q_uv - vec2(q_e.x, 0.0))
                 + fx_src(q_uv + vec2(0.0, q_e.y))
                 + fx_src(q_uv - vec2(0.0, q_e.y));
        if (mapLayer_connected)
            q_b = textureLod(mapLayer, q_uv + vec2(q_e.x, 0.0), 0.0)
                + textureLod(mapLayer, q_uv - vec2(q_e.x, 0.0), 0.0)
                + textureLod(mapLayer, q_uv + vec2(0.0, q_e.y), 0.0)
                + textureLod(mapLayer, q_uv - vec2(0.0, q_e.y), 0.0);
        q_c = mix(q_c, q_b * 0.25, clamp(mapSoftness * 0.02, 0.0, 0.85));
    }
    vec4 q_s = fx_straight(q_c);
    float q_v = mix(fx_luma(q_s.rgb), q_s.a, 0.55);
    if (mapStrength > 0.5 || mapStrength < -0.5)
        q_v = clamp(q_v * (1.0 + mapStrength * 0.02)
                    + addNoise * 0.01 * (fx_noise(q_uv * 90.0 + seed) - 0.5),
                    0.0, 1.0);
    return q_v;
}
vec4 aurea_main(vec2 uv) {
    vec2 q_px = fx_px(uv);
    float q_time = aurea.time.x * animSpeed * 0.01;
    float q_len = max(hairLength, 1.0);
    float q_cell = clamp(q_len / 3.2, 5.0, 42.0)
                 / max(densityScale * 0.01, 0.05);
    vec2 q_grid = floor(q_px / q_cell);
    vec2 q_grav = fx_dir(gravityDirection);
    vec2 q_wind = vec2(sin(q_time * windSpeed + q_px.y * 0.012),
                       cos(q_time * windSpeed * 0.83 + q_px.x * 0.01))
                * windAmount;
    vec4 q_acc = vec4(0.0);
    float q_best_cover = 0.0;
    for (int q_j = -3; q_j <= 3; ++q_j) {
        for (int q_i = -3; q_i <= 3; ++q_i) {
            vec2 q_id = q_grid + vec2(float(q_i), float(q_j));
            vec2 q_r = fx_hash2(q_id + seed * 0.43);
            vec2 q_r2 = fx_hash2(q_id * 1.53 + seed * 0.71 + 9.0);
            if (q_r2.x > clamp(density / 130.0, 0.0, 1.0)) continue;
            vec2 q_root = (q_id + 0.1 + q_r * 0.8) * q_cell;
            vec2 q_root_uv = fx_uv(q_root);
            vec4 q_root_src = fx_src(q_root_uv);
            float q_root_a = q_root_src.a;
            float q_map = ob_hair_map(q_root_uv);
            float q_grow = smoothstep(0.04, 0.3, q_root_a)
                         * mix(1.0, q_map, clamp(abs(mapStrength) * 0.02
                                                 + (mapLayer_connected ? 0.85 : 0.0),
                                                 0.0, 1.0));
            if (q_grow <= 0.01) continue;
            float q_strand_len = q_len * mix(0.55 + q_r2.y * 0.8, 1.0,
                                             constantMass > 0.5 ? 0.75 : 0.0)
                               * (0.35 + 0.65 * q_grow);
            // Initial direction: outward-ish noise + growth direction,
            // then gravity droop bends the strand (Weight).
            float q_ang = (q_r.x - 0.5) * 2.4 * curlAmount * 0.01
                        + growthDirection;
            vec2 q_dir0 = fx_dir(q_ang);
            vec2 q_p0 = q_root;
            float q_thick = thickness * (0.7 + q_r2.y * 0.7)
                          * (1.0 + clumping * 0.01 * q_r.x);
            for (int q_s = 0; q_s < 6; ++q_s) {
                float q_t0 = float(q_s) / 6.0;
                float q_t1 = float(q_s + 1) / 6.0;
                vec2 q_a = q_root + q_dir0 * (q_strand_len * q_t0)
                    + q_grav * weight * q_strand_len * q_t0 * q_t0 * 0.85
                    + q_wind * q_t0 * q_t0 * q_strand_len * 0.03
                    + vec2(sin(q_t0 * curlFrequency + q_r.y * 6.2831853),
                           cos(q_t0 * curlFrequency * 0.9 + q_r.x * 6.2831853))
                      * curlAmount * 0.06 * q_t0;
                vec2 q_b = q_root + q_dir0 * (q_strand_len * q_t1)
                    + q_grav * weight * q_strand_len * q_t1 * q_t1 * 0.85
                    + q_wind * q_t1 * q_t1 * q_strand_len * 0.03
                    + vec2(sin(q_t1 * curlFrequency + q_r.y * 6.2831853),
                           cos(q_t1 * curlFrequency * 0.9 + q_r.x * 6.2831853))
                      * curlAmount * 0.06 * q_t1;
                vec2 q_seg = ob_seg(q_px, q_a, q_b);
                float q_t = mix(q_t0, q_t1, q_seg.y);
                float q_w = q_thick * (1.0 - q_t * taper * 0.01);
                float q_cover = smoothstep(q_w, q_w * 0.25, q_seg.x);
                if (q_cover <= 0.001) continue;
                vec3 q_root_col = fx_straight(q_root_src).rgb;
                vec3 q_col = mix(hairColor.rgb * (hairBrightness * 0.01),
                                 q_root_col, colorInheritance * 0.01);
                q_col = mix(q_col, tipColor.rgb, q_t * tipTint * 0.01);
                // Anisotropic-ish shading: bright when strand faces light.
                vec2 q_tan = normalize(q_b - q_a + vec2(1e-4));
                vec2 q_ld = fx_dir(lightDirection);
                float q_facing = abs(dot(vec2(-q_tan.y, q_tan.x), q_ld));
                float q_shade = ambient * 0.01
                    + diffuse * 0.01 * q_facing
                    + specular * 0.01 * pow(q_facing, mix(40.0, 4.0,
                                            roughness * 0.01));
                q_shade *= lightIntensity * 0.01;
                q_shade *= mix(0.55, 1.12, q_t);  // darker at roots
                q_col *= max(q_shade, 0.0);
                q_col = ob_sat(q_col, colorSaturation * 0.01);
                float q_a2 = q_cover * (opacity * 0.01) * q_grow
                           * (1.0 - q_t * tipFade * 0.01);
                q_best_cover = max(q_best_cover, q_cover);
                q_acc = vec4(q_col * q_a2 + q_acc.rgb * (1.0 - q_a2),
                             q_a2 + q_acc.a * (1.0 - q_a2));
            }
        }
    }
    vec4 q_orig = fx_src(uv);
    vec4 q_bg = fx_straight(q_orig);
    q_bg.a *= backgroundOpacity * 0.01;
    vec4 q_out = fx_out(q_bg);
    q_out = vec4(q_acc.rgb + q_out.rgb * (1.0 - q_acc.a),
                 q_acc.a + q_out.a * (1.0 - q_acc.a));
    if (viewMode > 0.5) {
        float q_v = viewMode > 1.5 ? ob_hair_map(uv) : q_best_cover;
        return fx_out(vec4(vec3(q_v), 1.0));
    }
    return q_out;
}
"""
PLUGINS.append(plug(
    "hair", "CC Hair", "CC Simulation",
    "Grows thousands of lit hair strands from the layer, drooping and curling under weight and wind.",
    [F("hairLength", "Length", 30, 0, 2000),
     F("thickness", "Thickness", 1, 0.05, 20),
     F("weight", "Weight", 0.2, -10, 10),
     B("constantMass", "Constant Mass", False),
     F("density", "Density", 100, 0, 10000),
     F("mapStrength", "Map Strength", 0, -100, 100),
     LAYER("mapLayer", "Map Layer"),
     F("mapSoftness", "Map Softness", 0, 0, 1000),
     F("addNoise", "Add Noise", 0, 0, 100),
     C("hairColor", "Color", "#594026"),
     F("hairBrightness", "Brightness", 100, 0, 4000),
     F("opacity", "Opacity", 100, 0, 100),
     F("colorInheritance", "Color Inheritance", 55, 0, 100),
     F("lightIntensity", "Light Intensity", 100, 0, 4000),
     A("lightDirection", "Light Direction", -45),
     F("ambient", "Ambient", 40, 0, 200),
     F("diffuse", "Diffuse", 60, 0, 200),
     F("specular", "Specular", 30, 0, 200),
     F("roughness", "Roughness", 20, 0, 100),
     F("densityScale", "Density Scale (%)", 100, 10, 400),
     A("growthDirection", "Growth Direction", 0),
     A("gravityDirection", "Gravity Direction", 180),
     F("curlAmount", "Curl Amount (%)", 35, 0, 200),
     F("curlFrequency", "Curl Frequency", 5, 0, 30),
     F("taper", "Tip Taper (%)", 72, 0, 100),
     F("tipFade", "Tip Fade (%)", 25, 0, 100),
     F("tipTint", "Tip Tint (%)", 0, 0, 100),
     C("tipColor", "Tip Color", "#C89B6A"),
     F("clumping", "Clumping (%)", 20, 0, 100),
     F("windAmount", "Wind Amount (px)", 0, 0, 200),
     F("windSpeed", "Wind Speed (Hz)", 0.7, 0, 10),
     F("backgroundOpacity", "Background Opacity (%)", 100, 0, 100),
     F("colorSaturation", "Hair Saturation (%)", 100, 0, 300),
     F("animSpeed", "Animation Speed (%)", 100, -400, 400),
     VIEW(["Result", "Strand Cover", "Hairfall Map"]), SEED()],
    [preset("Default"),
     preset("Short Fur", hairLength=14, density=220, thickness=1.4,
            weight=0.5, colorInheritance=85),
     preset("Long Mane", hairLength=150, density=90, weight=1.1,
            curlAmount=55, thickness=1.2),
     preset("Wet Hair", hairLength=85, clumping=85, specular=95,
            roughness=6, weight=1.6, hairColor="#2A1A10",
            colorInheritance=15),
     preset("Grass", hairLength=46, hairColor="#3E7A26",
            colorInheritance=10, tipTint=60, tipColor="#9ACD4E",
            growthDirection=0, weight=0.25, curlAmount=18),
     preset("Static Shock", hairLength=70, weight=-0.7, curlAmount=90,
            density=130, growthDirection=0),
     preset("Windblown", hairLength=95, windAmount=85, windSpeed=1.4,
            weight=0.7, density=110),
     preset("Blonde Tips", hairLength=80, hairColor="#6B4A2A",
            colorInheritance=0, tipTint=85, tipColor="#E8C98F",
            specular=55),
     preset("Neon Mohawk", hairLength=65, hairColor="#FF2E88",
            colorInheritance=0, tipTint=70, tipColor="#22E6FF",
            backgroundOpacity=35, specular=80),
     preset("Beard", hairLength=42, density=180, weight=1.3,
            hairColor="#3A3A3E", colorInheritance=5, curlAmount=65,
            curlFrequency=9),
     preset("Underwater Kelp", hairLength=170, weight=-0.35,
            windAmount=55, windSpeed=0.35, hairColor="#1E5F46",
            colorInheritance=20, curlAmount=70),
     preset("Balding Map", mapStrength=85, addNoise=65, hairLength=55,
            density=160),
     preset("Golden Fleece", hairLength=60, density=200, thickness=1.8,
            hairColor="#B8862E", colorInheritance=0, specular=110,
            roughness=10, curlAmount=80, curlFrequency=11),
     preset("Invisible Roots", backgroundOpacity=0, hairLength=75,
            density=150, colorInheritance=90)],
    [(1.0, HAIR_GLSL)], 320))

# ============================ CC Mr. Mercury ==============================
# Metaball blobs emitted from the Producer reveal/refract the layer.
# Blob Birth/Death Size kept on the existing build's px-like scale.
MERCURY_GLSL = COMMON_GLSL + r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_px = fx_px(uv);
    float q_time = aurea.time.x * animSpeed * 0.01;
    vec2 q_prod = fx_px(producer);
    float q_life = max(longevity, 0.02);
    float q_active = clamp(birthRate * q_life * 14.0, 1.0, 64.0);
    float q_field = 0.0;
    vec2 q_grad = vec2(0.0);
    vec2 q_weighted = vec2(0.0);
    float q_wsum = 0.0;
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (float(q_i) >= q_active) break;
        vec2 q_r = fx_hash2(vec2(float(q_i) * 1.618, seed * 0.37));
        vec2 q_r2 = fx_hash2(vec2(float(q_i) * 2.39 + 11.0, seed * 0.73));
        float q_age = fract(q_time / q_life + q_r2.x) * q_life;
        float q_t01 = q_age / q_life;
        vec2 q_birth = q_prod + vec2((q_r.x - 0.5) * 2.0 * radiusX,
                                     (q_r.y - 0.5) * 2.0 * radiusY);
        vec2 q_vel = ob_anim_vel(animation, q_r2, direction, extra, q_age)
                   * velocity * 165.0;
        float q_drag = exp(-resistance * 0.55 * q_age);
        vec2 q_pos = q_birth + q_vel * q_age * q_drag
                   + vec2(windX, gravity * 130.0) * q_age * q_age * 0.5;
        // Twirl/Vortex keep orbiting the producer.
        int q_m = int(floor(animation + 0.5));
        if (q_m == 2 || q_m == 3 || q_m == 4) {
            float q_ang = q_age * (0.8 + extra * 0.5)
                        * (q_m == 4 ? 1.6 : 1.0);
            q_pos = q_prod + fx_rot(q_pos - q_prod, q_ang);
        }
        float q_size = mix(blobBirthSize, blobDeathSize, q_t01)
                     * (0.6 + q_r.y * 0.8) * blobScale * 0.01
                     * (1.0 + sin(q_age * 7.0 + q_r.x * 6.2831853)
                            * jiggle * 0.01);
        q_size = max(q_size, 0.5);
        vec2 q_d = q_px - q_pos;
        float q_d2 = dot(q_d, q_d);
        float q_reach = q_size * (2.2 + blobInfluence * 0.02);
        if (q_d2 > q_reach * q_reach) continue;
        float q_f = pow(q_size * q_size / max(q_d2, 1.0), viscosity);
        q_f *= smoothstep(0.0, 0.05, q_t01) * (1.0 - smoothstep(0.92, 1.0, q_t01));
        q_field += q_f;
        q_grad += q_d * (q_f * -2.0 * viscosity / max(q_d2, 1.0));
        q_weighted += q_pos * q_f;
        q_wsum += q_f;
    }
    // Influence Map shaping of the field threshold.
    int q_im = int(floor(influenceMap + 0.5));
    float q_thresh = 1.0;
    float q_soft = max(edgeSoftness * 0.01, 0.01);
    float q_mask;
    if (q_im == 1)       // Blob in: layer appears inside growing blobs
        q_mask = smoothstep(q_thresh, q_thresh + q_soft, q_field);
    else if (q_im == 2)  // Blob in & out: band around the surface
        q_mask = smoothstep(q_thresh - q_soft * 2.0, q_thresh, q_field)
               * (1.0 - smoothstep(q_thresh + q_soft, q_thresh + q_soft * 3.0, q_field));
    else if (q_im == 3)  // Blob out sharp
        q_mask = smoothstep(q_thresh - 0.02, q_thresh + 0.02, q_field);
    else if (q_im == 4)  // Constant Blobs: soft constant coverage
        q_mask = clamp(q_field * 0.55, 0.0, 1.0);
    else                 // Blob out
        q_mask = smoothstep(q_thresh - q_soft, q_thresh + q_soft, q_field);
    q_mask *= blobOpacity * 0.01;
    vec2 q_center = q_wsum > 0.001 ? q_weighted / q_wsum : q_px;
    vec3 q_n = normalize(vec3(-q_grad * normalStrength * 6.0, 1.0));
    vec2 q_refr_uv = uv + fx_uv(q_n.xy * refraction * 0.55
                                 + (q_center - q_px) * pullToCenter * 0.01);
    vec4 q_src_c = fx_straight(fx_src(q_refr_uv));
    vec3 q_base = mix(q_src_c.rgb, blobColor.rgb, blobTint * 0.01);
    vec3 q_rgb = ob_shade(q_base, q_n, uv, lightUsing, lightType,
                          lightPosition, lightHeight, lightDirection,
                          lightIntensity, lightColor.rgb, ambient, diffuse,
                          specular, roughness, metal);
    q_rgb += lightColor.rgb
           * pow(max(dot(q_n, normalize(vec3(-0.35, -0.45, 0.82))), 0.0),
                 mix(160.0, 10.0, glossiness * 0.01))
           * (glossHighlight * 0.01);
    q_rgb = ob_sat(q_rgb, colorSaturation * 0.01);
    float q_alpha = q_mask * max(q_src_c.a, blobTint * 0.01);
    vec4 q_orig = fx_src(uv);
    vec4 q_bg = fx_straight(q_orig);
    q_bg.a *= backgroundOpacity * 0.01;
    vec4 q_out = fx_out(q_bg);
    q_out = vec4(q_rgb * q_alpha + q_out.rgb * (1.0 - q_alpha),
                 q_alpha + q_out.a * (1.0 - q_alpha));
    if (viewMode > 0.5) {
        float q_v = viewMode > 1.5 ? clamp(q_field * 0.4, 0.0, 1.0) : q_mask;
        return fx_out(vec4(vec3(q_v), 1.0));
    }
    return q_out;
}
"""
PLUGINS.append(plug(
    "mr-mercury", "CC Mr. Mercury", "CC Simulation",
    "Liquid metaball blobs ooze from the producer, merging and splitting while refracting the layer like mercury.",
    [F("radiusX", "Radius X", 40, 0, 2000),
     F("radiusY", "Radius Y", 40, 0, 2000),
     P("producer", "Producer", [0.5, 0.35]),
     A("direction", "Direction", 0),
     F("velocity", "Velocity", 1, -20, 20),
     F("birthRate", "Birth Rate", 1.5, 0, 50),
     F("longevity", "Longevity (sec)", 2, 0.02, 30),
     F("resistance", "Resistance", 0, 0, 100),
     F("gravity", "Gravity", 0.5, -10, 10),
     F("extra", "Extra", 1, 0, 10),
     E("animation", "Animation",
       ["Explosive", "Fractal Explosive", "Twirl", "Twirly", "Vortex",
        "Fire", "Direction", "Direction Normalized", "Bi-Directional",
        "Bi-Directional Normalized", "Jet", "Jet Sideways"], 6),
     F("blobInfluence", "Blob Influence", 100, 0, 400),
     E("influenceMap", "Influence Map",
       ["Blob out", "Blob in", "Blob in & out", "Blob out sharp",
        "Constant Blobs"], 0),
     F("blobBirthSize", "Blob Birth Size", 14, 0, 400),
     F("blobDeathSize", "Blob Death Size", 6, 0, 400),
     ] + LIGHT(40, 70, 80, 0.05, 100, 50) + [
     F("blobScale", "Blob Scale (%)", 100, 10, 400),
     F("blobOpacity", "Blob Opacity (%)", 100, 0, 100),
     F("backgroundOpacity", "Background Opacity (%)", 0, 0, 100),
     F("viscosity", "Viscosity", 1, 0.2, 3),
     F("refraction", "Refraction (%)", 55, 0, 300),
     F("pullToCenter", "Pull To Blob Center (%)", 18, 0, 100),
     F("normalStrength", "Surface Relief (%)", 100, 0, 300),
     F("edgeSoftness", "Edge Softness (%)", 22, 0, 100),
     F("jiggle", "Blob Jiggle (%)", 12, 0, 100),
     F("windX", "Wind X (px/sec)", 0, -600, 600),
     F("blobTint", "Blob Tint (%)", 0, 0, 100),
     C("blobColor", "Blob Color", "#B8C4CC"),
     F("glossHighlight", "Gloss Highlight (%)", 55, 0, 300),
     F("glossiness", "Glossiness (%)", 25, 0, 100),
     F("colorSaturation", "Blob Saturation (%)", 100, 0, 300),
     F("animSpeed", "Animation Speed (%)", 100, -400, 400),
     VIEW(["Result", "Blob Mask", "Blob Field"]), SEED()],
    [preset("Default"),
     preset("Mercury Drip", animation=6, direction=180, velocity=0.7,
            gravity=1.4, blobBirthSize=20, blobDeathSize=9,
            radiusX=26, radiusY=10),
     preset("Fountain", animation=10, direction=0, velocity=2.2,
            gravity=1.8, birthRate=3.2, producer=[0.5, 0.82]),
     preset("Lava Lamp", animation=5, velocity=0.45, gravity=-0.25,
            blobBirthSize=30, blobDeathSize=24, blobTint=55,
            blobColor="#E04A12", metal=10, viscosity=0.7),
     preset("Oil Spill", animation=0, velocity=0.35, gravity=0.05,
            blobBirthSize=36, blobDeathSize=30, blobTint=70,
            blobColor="#14161C", metal=60, backgroundOpacity=60),
     preset("Vortex Pool", animation=4, velocity=1.3, extra=2.2,
            radiusX=90, radiusY=60, blobBirthSize=18),
     preset("Blob Transition", influenceMap=1, radiusX=220, radiusY=160,
            velocity=0.25, birthRate=4, blobBirthSize=26,
            blobDeathSize=34, backgroundOpacity=0),
     preset("Sharp Chrome", influenceMap=3, specular=170,
            roughness=0.015, glossHighlight=130, blobBirthSize=17),
     preset("Slime", blobTint=65, blobColor="#5FBF2E", metal=0,
            viscosity=1.5, jiggle=45, animation=6, direction=180,
            gravity=0.9),
     preset("Blood Cells", blobTint=60, blobColor="#8E1220", metal=5,
            animation=8, direction=90, velocity=0.8,
            blobBirthSize=13, blobDeathSize=13),
     preset("Exploding Paint", animation=1, velocity=2.6, extra=2.5,
            birthRate=3.5, blobBirthSize=16, blobDeathSize=5,
            backgroundOpacity=30),
     preset("Slow Ooze", animSpeed=30, velocity=0.4, gravity=0.35,
            viscosity=1.8, blobBirthSize=24, blobDeathSize=18),
     preset("Jet Stream", animation=11, direction=90, velocity=2.4,
            gravity=0.2, birthRate=3, producer=[0.5, 0.5]),
     preset("Constant Soup", influenceMap=4, birthRate=4.5,
            radiusX=160, radiusY=120, velocity=0.5, blobOpacity=85,
            backgroundOpacity=45)],
    [(1.0, MERCURY_GLSL)], 320))

# ======================== CC Particle Systems II ==========================
# 2D producer system. Birth/Death Size on existing build's px-like scale.
# Composite With Original is an extension (original replaces the layer).
PSII_GLSL = COMMON_GLSL + r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_px = fx_px(uv);
    float q_time = aurea.time.x * animSpeed * 0.01;
    vec2 q_prod = fx_px(producerPosition);
    float q_life = max(longevity, 0.02);
    float q_active = clamp(birthRate * q_life * 16.0, 1.0, 64.0);
    vec4 q_acc = vec4(0.0);
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (float(q_i) >= q_active) break;
        vec2 q_r = fx_hash2(vec2(float(q_i) * 1.618, seed * 0.41));
        vec2 q_r2 = fx_hash2(vec2(float(q_i) * 2.39 + 7.0, seed * 0.67));
        float q_age = fract(q_time / q_life + q_r2.x) * q_life;
        float q_t01 = q_age / q_life;
        vec2 q_birth = q_prod + vec2((q_r.x - 0.5) * 2.0 * radiusX,
                                     (q_r.y - 0.5) * 2.0 * radiusY);
        vec2 q_vel = ob_anim_vel(animation, q_r2, direction, extra, q_age)
                   * velocity * 175.0;
        q_vel += vec2(inheritVelocity * 0.01 * 60.0, 0.0);
        float q_drag = exp(-resistance * 0.5 * q_age);
        vec2 q_pos = q_birth + q_vel * q_age * q_drag
                   + vec2(windX, gravity * 145.0) * q_age * q_age * 0.5;
        int q_m = int(floor(animation + 0.5));
        if (q_m == 2 || q_m == 3 || q_m == 4) {
            float q_ang = q_age * (0.9 + extra * 0.55)
                        * (q_m == 4 ? 1.7 : 1.0);
            q_pos = q_prod + fx_rot(q_pos - q_prod, q_ang);
        }
        // Turbulence wander (extension).
        q_pos += vec2(fx_noise(q_r * 9.0 + q_age * turbulenceSpeed),
                      fx_noise(q_r * 9.0 + 27.0 - q_age * turbulenceSpeed))
               * turbulence * q_t01;
        float q_size = mix(birthSize, deathSize, pow(q_t01, sizeCurve))
                     * mix(1.0, 0.35 + q_r.y * 1.3, sizeVariation * 0.01)
                     * particleScale * 0.01;
        if (q_size < 0.4) continue;
        vec2 q_local = (q_px - q_pos) / q_size;
        if (dot(q_local, q_local) > 2.6) continue;
        vec2 q_vdir = length(q_vel) > 1.0 ? normalize(q_vel)
                                          : vec2(0.0, -1.0);
        float q_spin = q_r.x * 6.2831853
                     + q_age * rotationSpeed * (q_r.y - 0.5) * 2.0;
        if (alignToDirection > 0.5)
            q_spin = atan(q_vdir.y, q_vdir.x);
        vec2 q_shape = ob_particle_shape(particleType, q_local, q_vdir,
                                         q_spin);
        if (q_shape.x <= 0.001) continue;
        float q_op = ob_opacity_map(opacityMap, q_t01)
                   * (maxOpacity * 0.01);
        if (sourceAlphaInheritance > 0.5)
            q_op *= fx_src(fx_uv(q_birth)).a;
        // Color Map: 0 Birth to Death 1 Origin to Death
        // 2 Birth to Origin 3 Origin Constant
        vec3 q_origin = fx_straight(fx_src(fx_uv(q_birth))).rgb;
        int q_cm = int(floor(colorMap + 0.5));
        vec3 q_col;
        if (q_cm == 1) q_col = mix(q_origin, deathColor.rgb, q_t01);
        else if (q_cm == 2) q_col = mix(birthColor.rgb, q_origin, q_t01);
        else if (q_cm == 3) q_col = q_origin;
        else q_col = mix(birthColor.rgb, deathColor.rgb, q_t01);
        q_col *= q_shape.y;
        q_col = ob_sat(q_col, colorSaturation * 0.01);
        // Lens types refract the layer instead of painting colour.
        int q_tm = int(floor(transferMode + 0.5));
        float q_a = clamp(q_shape.x * q_op, 0.0, 1.0);
        if (particleType > 12.5) {
            vec2 q_refr = uv + fx_uv(q_local * q_size * refraction * 0.01);
            q_col = mix(q_col, fx_straight(fx_src(q_refr)).rgb,
                        refractionMix * 0.01);
        }
        if (q_tm == 1) {        // Screen
            q_acc.rgb = 1.0 - (1.0 - q_acc.rgb)
                      * (1.0 - q_col * q_a);
            q_acc.a = max(q_acc.a, q_a);
        } else if (q_tm == 2) { // Add
            q_acc.rgb += q_col * q_a;
            q_acc.a = max(q_acc.a, q_a);
        } else if (q_tm == 3) { // Black Matte: knock out alpha
            q_acc.a = clamp(q_acc.a - q_a, 0.0, 1.0);
            q_acc.rgb *= (1.0 - q_a);
        } else {                // Composite
            q_acc = vec4(q_col * q_a + q_acc.rgb * (1.0 - q_a),
                         q_a + q_acc.a * (1.0 - q_a));
        }
    }
    vec4 q_orig = fx_src(uv);
    vec4 q_bg = fx_straight(q_orig);
    q_bg.a *= compositeWithOriginal > 0.5 ? backgroundOpacity * 0.01 : 0.0;
    vec4 q_out = fx_out(q_bg);
    q_out = vec4(q_acc.rgb + q_out.rgb * (1.0 - q_acc.a),
                 clamp(q_acc.a + q_out.a * (1.0 - q_acc.a), 0.0, 1.0));
    if (viewMode > 0.5) {
        return fx_out(vec4(vec3(q_acc.a), 1.0));
    }
    return q_out;
}
"""
PLUGINS.append(plug(
    "particle-systems-ii", "CC Particle Systems II", "CC Simulation",
    "A 2D particle producer spraying shaped, coloured particles under gravity, resistance and twirl physics.",
    [F("birthRate", "Birth Rate", 2, 0, 100),
     F("longevity", "Longevity (sec)", 1.5, 0.02, 30),
     P("producerPosition", "Position", [0.5, 0.5]),
     F("radiusX", "Radius X", 10, 0, 2000),
     F("radiusY", "Radius Y", 10, 0, 2000),
     E("animation", "Animation",
       ["Explosive", "Fractal Explosive", "Twirl", "Twirly", "Vortex",
        "Fire", "Direction", "Direction Normalized", "Jet Sideways"], 0),
     F("velocity", "Velocity", 1, -20, 20),
     F("inheritVelocity", "Inherit Velocity %", 0, -100, 100),
     F("gravity", "Gravity", 0.5, -10, 10),
     F("resistance", "Resistance", 0, 0, 100),
     A("direction", "Direction", 0),
     F("extra", "Extra", 1, 0, 10),
     E("particleType", "Particle Type",
       ["Line", "Star", "Shaded Sphere", "Faded Sphere",
        "Shaded & Faded Sphere", "Bubble", "Motion Polygon", "TriPolygon",
        "QuadPolygon", "Cube", "TetraHedron", "Textured TriPolygon",
        "Textured QuadPolygon", "Lens Convex", "Lens Concave", "Lens Fade",
        "Lens Darken Fade", "Lens Bubble"], 3),
     F("birthSize", "Birth Size", 10, 0, 400),
     F("deathSize", "Death Size", 3, 0, 400),
     F("sizeVariation", "Size Variation", 30, 0, 100),
     E("opacityMap", "Opacity Map",
       ["Constant", "Fade Out Sharp", "Fade Out", "Fade In",
        "Fade In and Out", "Oscillate"], 2),
     F("maxOpacity", "Max Opacity", 75, 0, 100),
     B("sourceAlphaInheritance", "Source Alpha Inheritance", False),
     E("colorMap", "Color Map",
       ["Birth to Death", "Origin to Death", "Birth to Origin",
        "Origin Constant"], 0),
     C("birthColor", "Birth Color", "#FFE14D"),
     C("deathColor", "Death Color", "#B3200A"),
     E("transferMode", "Transfer Mode",
       ["Composite", "Screen", "Add", "Black Matte"], 0),
     B("compositeWithOriginal", "Composite With Original", True),
     F("backgroundOpacity", "Background Opacity (%)", 100, 0, 100),
     F("particleScale", "Particle Scale (%)", 100, 5, 500),
     F("sizeCurve", "Size Curve", 1, 0.1, 4),
     F("rotationSpeed", "Rotation Speed", 1.5, -20, 20),
     B("alignToDirection", "Align To Direction", False),
     F("turbulence", "Turbulence (px)", 0, 0, 300),
     F("turbulenceSpeed", "Turbulence Speed", 1, 0, 10),
     F("windX", "Wind X (px/sec)", 0, -800, 800),
     F("refraction", "Lens Refraction (%)", 60, 0, 300),
     F("refractionMix", "Lens Refraction Mix (%)", 80, 0, 100),
     F("colorSaturation", "Particle Saturation (%)", 100, 0, 300),
     F("animSpeed", "Animation Speed (%)", 100, -400, 400),
     VIEW(["Result", "Particle Alpha"]), SEED()],
    [preset("Default"),
     preset("Fireworks", animation=0, velocity=2.4, gravity=0.9,
            birthRate=3.5, longevity=2.2, particleType=1,
            transferMode=2, backgroundOpacity=30),
     preset("Fire", animation=5, velocity=1.1, gravity=-0.4,
            particleType=3, birthSize=16, deathSize=30,
            producerPosition=[0.5, 0.85], radiusX=70, radiusY=8,
            transferMode=2, turbulence=26),
     preset("Smoke", animation=6, direction=0, velocity=0.55,
            gravity=-0.18, particleType=3, birthSize=14, deathSize=64,
            maxOpacity=20, birthColor="#9A9AA2", deathColor="#55555E",
            producerPosition=[0.5, 0.8], turbulence=40),
     preset("Fountain", animation=6, direction=0, velocity=2.6,
            gravity=2.2, particleType=2, birthSize=7, deathSize=5,
            birthColor="#BFE6FF", deathColor="#2E7FC2",
            producerPosition=[0.5, 0.9]),
     preset("Magic Dust", animation=3, velocity=0.8, gravity=0.05,
            particleType=1, birthSize=6, deathSize=2, transferMode=2,
            birthColor="#FFF3B0", deathColor="#FF9E2E", opacityMap=5),
     preset("Glass Shards", particleType=7, animation=0, velocity=1.8,
            gravity=1.2, birthSize=15, deathSize=13, rotationSpeed=6,
            birthColor="#DFF2FF", deathColor="#7FB6D9"),
     preset("Bubbles Up", particleType=5, animation=6, velocity=0.7,
            gravity=-0.3, birthSize=9, deathSize=17, radiusX=120,
            producerPosition=[0.5, 0.9], turbulence=18),
     preset("Snow Cannon", animation=8, direction=90, velocity=1.4,
            gravity=0.35, particleType=3, birthColor="#FFFFFF",
            deathColor="#DCE9F5", birthSize=6, deathSize=6,
            producerPosition=[0.15, 0.3]),
     preset("Vortex Portal", animation=4, velocity=1.2, extra=2.4,
            particleType=6, transferMode=1, birthColor="#B07FFF",
            deathColor="#22E6FF", alignToDirection=True),
     preset("Ember Rain", animation=6, direction=180, velocity=0.6,
            gravity=0.8, radiusX=260, radiusY=10,
            producerPosition=[0.5, 0.05], particleType=3,
            birthSize=5, deathSize=2, transferMode=2),
     preset("Confetti", particleType=8, animation=0, velocity=1.6,
            gravity=0.7, resistance=1.2, birthSize=11, deathSize=11,
            rotationSpeed=8, colorMap=3, turbulence=30),
     preset("Lens Swarm", particleType=17, animation=2, velocity=0.9,
            birthSize=20, deathSize=26, maxOpacity=90),
     preset("Black Matte Holes", transferMode=3, particleType=3,
            birthSize=22, deathSize=40, maxOpacity=100, velocity=0.7)],
    [(1.0, PSII_GLSL)], 320))

# ========================== CC Particle World =============================
# 3D producer with own Effect Camera (Distance/Rotation/FOV), floor grid
# and bounce. Options-dialog extras (opacity/color custom maps, depth cue
# curves) are approximated by the extension controls that fit the budget.
PW_GLSL = COMMON_GLSL + r"""
vec3 ob_rot3(vec3 q_p, vec3 q_ang) {
    float q_cx = cos(q_ang.x); float q_sx = sin(q_ang.x);
    float q_cy = cos(q_ang.y); float q_sy = sin(q_ang.y);
    float q_cz = cos(q_ang.z); float q_sz = sin(q_ang.z);
    q_p = vec3(q_p.x, q_cx * q_p.y - q_sx * q_p.z,
               q_sx * q_p.y + q_cx * q_p.z);
    q_p = vec3(q_cy * q_p.x + q_sy * q_p.z, q_p.y,
               -q_sy * q_p.x + q_cy * q_p.z);
    q_p = vec3(q_cz * q_p.x - q_sz * q_p.y,
               q_sz * q_p.x + q_cz * q_p.y, q_p.z);
    return q_p;
}
vec4 aurea_main(vec2 uv) {
    vec2 q_px = fx_px(uv);
    vec2 q_ndc = (uv - 0.5) * vec2(aurea.region.z / max(aurea.region.w, 1.0),
                                   1.0) * 2.0;
    float q_time = aurea.time.x * animSpeed * 0.01;
    float q_life = max(longevity, 0.02);
    float q_active = clamp(birthRate * q_life * 48.0, 1.0, 64.0);
    float q_focal = 1.0 / max(tan(cameraFov * 0.00872665), 0.05);
    vec3 q_cam_ang = vec3(cameraRotationX, cameraRotationY, cameraRotationZ);
    vec3 q_prod = vec3(producerX, producerY, producerZ);
    vec2 q_da = fx_dir(directionAngle);
    vec3 q_dir_axis = normalize(vec3(q_da.x, q_da.y, 0.35));
    vec3 q_grav = vec3(0.0, gravity, 0.0);
    vec4 q_acc = vec4(0.0);
    float q_best_depth = 1e9;
    // Floor grid (Grid & Guides) drawn in perspective.
    if (grid > 0.5) {
        vec3 q_ray = normalize(vec3(q_ndc / q_focal, 1.0));
        vec3 q_ray_w = ob_rot3(q_ray, -q_cam_ang);
        if (abs(q_ray_w.y) > 0.02) {
            float q_t = (floorLevel - 0.0) / q_ray_w.y;
            if (q_t > 0.0 && q_t < 30.0) {
                vec3 q_hit = q_ray_w * q_t + vec3(0.0, 0.0, -cameraDistance);
                vec2 q_g = abs(fract(q_hit.xz * 2.0) - 0.5);
                float q_line = smoothstep(0.46, 0.5, max(q_g.x, q_g.y));
                float q_fade = exp(-q_t * 0.22);
                q_acc.rgb += vec3(0.16, 0.32, 0.48) * q_line * q_fade * 0.55;
                q_acc.a = max(q_acc.a, q_line * q_fade * 0.7);
            }
        }
    }
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (float(q_i) >= q_active) break;
        vec2 q_r = fx_hash2(vec2(float(q_i) * 1.618, seed * 0.47));
        vec2 q_r2 = fx_hash2(vec2(float(q_i) * 2.39 + 13.0, seed * 0.83));
        vec2 q_r3 = fx_hash2(vec2(float(q_i) * 3.71 + 29.0, seed * 0.19));
        float q_age = fract(q_time / q_life + q_r2.x) * q_life;
        float q_t01 = q_age / q_life;
        vec3 q_birth = q_prod + vec3((q_r.x - 0.5) * 2.0 * radiusX,
                                     (q_r.y - 0.5) * 2.0 * radiusY,
                                     (q_r3.x - 0.5) * 2.0 * radiusZ);
        // Animation menu (3D): 0 Explosive 1 Direction Axis 2 Cone Axis
        // 3 Viscouse 4 Twirl 5 Twirly 6 Vortex 7 Fire 8 Jet Sideways
        // 9 Fractal Omni 10 Fractal Uni
        int q_m = int(floor(animation + 0.5));
        float q_th = q_r2.y * 6.2831853;
        float q_ph = acos(clamp(q_r3.y * 2.0 - 1.0, -1.0, 1.0));
        vec3 q_sphere = vec3(sin(q_ph) * cos(q_th), cos(q_ph),
                             sin(q_ph) * sin(q_th));
        vec3 q_vel;
        if (q_m == 0) q_vel = q_sphere * (0.4 + q_r.y);
        else if (q_m == 1) q_vel = q_dir_axis * (0.6 + q_r.y * 0.7)
            + q_sphere * extra * 0.14;
        else if (q_m == 2) q_vel = normalize(q_dir_axis
            + q_sphere * extra * 0.75) * (0.6 + q_r.y * 0.6);
        else if (q_m == 3) q_vel = q_sphere * 0.22
            + vec3(0.0, -0.25, 0.0) * extra;
        else if (q_m == 4 || q_m == 5 || q_m == 6) {
            vec3 q_tan = normalize(cross(q_dir_axis, q_sphere)
                                   + vec3(0.001));
            q_vel = q_tan * (0.55 + extra * 0.35)
                  + q_dir_axis * (q_m == 6 ? 0.05 : -0.3)
                  + q_sphere * 0.18;
        }
        else if (q_m == 7) q_vel = vec3((q_r.x - 0.5) * 0.5 * extra,
                                        -0.8 - q_r.y * 0.6,
                                        (q_r3.x - 0.5) * 0.5 * extra);
        else if (q_m == 8) q_vel = normalize(cross(q_dir_axis,
            vec3(0.0, 0.0, 1.0)) + vec3(0.001)) * (0.7 + q_r.y * 0.6)
            * sign(q_r.x - 0.5);
        else if (q_m == 9) q_vel = q_sphere * (0.3 + 1.5 * q_r.y * q_r.y)
            + vec3(fx_noise(q_r * 8.0 + q_age) - 0.5,
                   fx_noise(q_r * 8.0 + 19.0 - q_age) - 0.5,
                   fx_noise(q_r * 8.0 + 41.0 + q_age * 0.7) - 0.5) * extra;
        else q_vel = q_dir_axis * (0.4 + 1.3 * q_r.y * q_r.y)
            + q_sphere * extra * 0.3;
        q_vel *= velocity;
        q_vel.x += inheritVelocity * 0.01 * 0.4;
        float q_drag = exp(-resistance * 0.45 * q_age);
        vec3 q_pos = q_birth + q_vel * q_age * q_drag
                   + q_grav * q_age * q_age * 0.5;
        if (q_m == 4 || q_m == 5 || q_m == 6) {
            float q_ang = q_age * (0.8 + extra * 0.5)
                        + extraAngle * 0.02;
            vec2 q_xz = fx_rot(q_pos.xz - q_prod.xz, q_ang);
            q_pos.xz = q_prod.xz + q_xz;
        }
        // Floor interaction.
        int q_floor = int(floor(floorIs + 0.5));
        if (q_floor > 0 && q_pos.y > floorLevel) {
            if (q_floor == 1) {        // Ice: slide
                q_pos.y = floorLevel;
            } else if (q_floor == 2) { // Glue: stick
                q_pos.y = floorLevel;
                q_pos.xz = q_birth.xz + q_vel.xz * q_age * 0.35;
            } else {                   // Bounce (analytic reflection)
                float q_over = q_pos.y - floorLevel;
                q_pos.y = floorLevel - abs(q_over)
                        * (bounceAmount * 0.01)
                        * (1.0 - 0.1 * q_r.x);
                q_pos.x += q_over * 0.08 * (q_r.y - 0.5);
            }
        }
        // Camera transform + perspective projection.
        vec3 q_cam = ob_rot3(q_pos, q_cam_ang)
                   + vec3(0.0, 0.0, cameraDistance);
        if (q_cam.z < 0.08) continue;
        vec2 q_screen = q_cam.xy / q_cam.z * q_focal;
        vec2 q_local_ndc = q_ndc - q_screen;
        float q_size_w = mix(birthSize, deathSize, q_t01)
                       * mix(1.0, 0.35 + q_r3.y * 1.3, sizeVariation * 0.01)
                       * particleScale * 0.01;
        float q_size_ndc = max(q_size_w * q_focal / q_cam.z, 0.0005);
        vec2 q_local = q_local_ndc / q_size_ndc;
        if (dot(q_local, q_local) > 2.6) continue;
        // Map Particle World types onto the shared sprite shapes.
        float q_shape_type = particleType;
        if (particleType > 18.5) q_shape_type = 12.0;  // textured square/disc
        vec2 q_vdir = length(q_vel.xy) > 0.01 ? normalize(q_vel.xy)
                                              : vec2(0.0, -1.0);
        float q_spin = 6.2831853 * q_r.x
                     + q_age * rotationSpeed * (q_r.y - 0.5);
        if (alignToDirection > 0.5) q_spin = atan(q_vdir.y, q_vdir.x);
        vec2 q_shape = ob_particle_shape(q_shape_type, q_local, q_vdir,
                                         q_spin);
        if (q_shape.x <= 0.001) continue;
        float q_op = (maxOpacity * 0.01)
                   * ob_opacity_map(opacityMap > 0.5 ? opacityMap - 1.0 : 2.0,
                                    q_t01);
        // Depth cue: fade / fog.
        float q_depth_f = clamp((q_cam.z - cameraDistance)
                                * 0.5 + 0.5,
                                0.0, 1.0);
        int q_dc = int(floor(depthCue + 0.5));
        if (q_dc == 1) q_op *= 1.0 - q_depth_f * 0.8;
        vec3 q_col = mix(birthColor.rgb, deathColor.rgb, q_t01);
        int q_cm = int(floor(colorMap + 0.5));
        if (q_cm >= 2) {
            vec3 q_origin = fx_straight(fx_src(uv)).rgb;
            if (q_cm == 2) q_col = mix(q_origin, deathColor.rgb, q_t01);
            else if (q_cm == 3) q_col = mix(birthColor.rgb, q_origin, q_t01);
            else if (q_cm == 4) q_col = q_origin;
        }
        // Textured types sample the Texture Layer (or source).
        int q_pt = int(floor(particleType + 0.5));
        if (q_pt == 10 || q_pt == 11 || q_pt >= 19) {
            vec2 q_tuv = clamp(q_local * 0.5 + 0.5, 0.0, 1.0);
            vec4 q_tex = textureLayer_connected
                ? textureLod(textureLayer, q_tuv, 0.0)
                : fx_src(q_tuv);
            vec4 q_tex_s = fx_straight(q_tex);
            q_col = q_tex_s.rgb;
            q_op *= max(q_tex_s.a, 0.15);
            if (q_pt == 20) q_op *= smoothstep(1.0, 0.1, length(q_local));
            if (q_pt == 21) q_op *= smoothstep(1.0, 0.05, length(q_local));
        }
        q_col *= q_shape.y;
        if (q_dc == 2) q_col = mix(q_col, fogColor.rgb, q_depth_f * 0.75);
        float q_a = clamp(q_shape.x * q_op, 0.0, 1.0);
        int q_tm = int(floor(transferMode + 0.5));
        if (q_tm == 1) {
            q_acc.rgb = 1.0 - (1.0 - q_acc.rgb) * (1.0 - q_col * q_a);
            q_acc.a = max(q_acc.a, q_a);
        } else if (q_tm == 2) {
            q_acc.rgb += q_col * q_a;
            q_acc.a = max(q_acc.a, q_a);
        } else if (q_tm == 3) {
            q_acc.a = clamp(q_acc.a - q_a, 0.0, 1.0);
            q_acc.rgb *= (1.0 - q_a);
        } else if (q_cam.z < q_best_depth || q_acc.a < 0.98) {
            q_acc = vec4(q_col * q_a + q_acc.rgb * (1.0 - q_a),
                         q_a + q_acc.a * (1.0 - q_a));
            q_best_depth = min(q_best_depth, q_cam.z);
        }
    }
    vec4 q_orig = fx_src(uv);
    vec4 q_bg = fx_straight(q_orig);
    q_bg.a *= compositeWithOriginal > 0.5 ? backgroundOpacity * 0.01 : 0.0;
    vec4 q_out = fx_out(q_bg);
    q_out = vec4(q_acc.rgb + q_out.rgb * (1.0 - q_acc.a),
                 clamp(q_acc.a + q_out.a * (1.0 - q_acc.a), 0.0, 1.0));
    return q_out;
}
"""
PLUGINS.append(plug(
    "particle-world", "CC Particle World", "CC Simulation",
    "A 3D particle world with its own camera, floor grid and bounce, spraying shaped particles through space.",
    [E("grid", "Grid", ["Off", "On"], 0),
     F("floorLevel", "Floor", 0.5, -10, 10),
     F("birthRate", "Birth Rate", 0.5, 0, 100),
     F("longevity", "Longevity (sec)", 1, 0.02, 30),
     F("producerX", "Position X", 0, -10, 10),
     F("producerY", "Position Y", 0, -10, 10),
     F("producerZ", "Position Z", 0, -10, 10),
     F("radiusX", "Radius X", 0.025, 0, 10),
     F("radiusY", "Radius Y", 0.025, 0, 10),
     F("radiusZ", "Radius Z", 0.025, 0, 10),
     E("animation", "Animation",
       ["Explosive", "Direction Axis", "Cone Axis", "Viscouse", "Twirl",
        "Twirly", "Vortex", "Fire", "Jet Sideways", "Fractal Omni",
        "Fractal Uni"], 0),
     F("velocity", "Velocity", 1, -10, 10),
     F("inheritVelocity", "Inherit Velocity %", 0, -100, 100),
     F("gravity", "Gravity", 0.5, -10, 10),
     F("resistance", "Resistance", 0, 0, 20),
     F("extra", "Extra", 0.5, 0, 10),
     AA("extraAngle", "Extra Angle", 360),
     A("directionAngle", "Direction Angle", 0),
     E("particleType", "Particle Type",
       ["Line", "Star", "Shaded Sphere", "Faded Sphere",
        "Darkened & Faded Sphere", "Bubble", "Motion Polygon",
        "Motion Square", "TriPolygon", "QuadPolygon",
        "Textured TriPolygon", "Textured QuadPolygon", "Tetrahedron",
        "Cube", "Lens Convex", "Lens Concave", "Lens Fade",
        "Lens Darken Fade", "Lens Bubble", "Textured Square",
        "Textured Disc", "Textured Faded Disc"], 0),
     LAYER("textureLayer", "Texture Layer"),
     B("alignToDirection", "Align to direction", False),
     F("rotationSpeed", "Rotation Speed", 2, -100, 100),
     F("birthSize", "Birth Size", 0.025, 0, 2),
     F("deathSize", "Death Size", 0.025, 0, 2),
     F("sizeVariation", "Size Variation", 50, 0, 100),
     F("maxOpacity", "Max Opacity", 75, 0, 100),
     E("colorMap", "Color Map",
       ["Custom", "Birth to Death", "Origin to Death", "Birth to Origin",
        "Origin Constant"], 1),
     C("birthColor", "Birth Color", "#FFD24D"),
     C("deathColor", "Death Color", "#B31A00"),
     E("transferMode", "Transfer Mode",
       ["Composite", "Screen", "Add", "Black Matte"], 0),
     F("cameraDistance", "Distance", 2, 0.05, 50),
     A("cameraRotationX", "Rotation X", 0),
     A("cameraRotationY", "Rotation Y", 0),
     A("cameraRotationZ", "Rotation Z", 0),
     F("cameraFov", "FOV", 50, 1, 170),
     E("opacityMap", "Opacity Map",
       ["Custom", "Constant", "Fade Out Sharp", "Fade Out", "Fade In",
        "Fade In and Out", "Oscillate"], 3),
     E("depthCue", "Depth Cue", ["Disabled", "Fade", "Fog"], 0),
     C("fogColor", "Fog Color", "#808A99"),
     E("floorIs", "Floor is", ["Ignored", "Ice", "Glue", "Bounce"], 0),
     F("bounceAmount", "Bounce Amount", 50, 0, 100),
     B("compositeWithOriginal", "Composite with Original (2D)", True),
     F("backgroundOpacity", "Background Opacity (%)", 100, 0, 100),
     F("particleScale", "Particle Scale (%)", 260, 5, 800),
     F("animSpeed", "Animation Speed (%)", 100, -400, 400),
     SEED()],
    [preset("Default"),
     preset("Fountain", animation=1, velocity=1.6, gravity=1.1,
            particleType=2, birthRate=1.6, longevity=2.2,
            birthSize=0.035, deathSize=0.028, birthColor="#BFE6FF",
            deathColor="#2E7FC2", producerY=0.45),
     preset("Snow Globe", animation=0, velocity=0.25, gravity=0.12,
            particleType=3, birthRate=2.2, longevity=5,
            radiusX=0.7, radiusY=0.5, radiusZ=0.7,
            birthColor="#FFFFFF", deathColor="#DCE9F5",
            birthSize=0.02, deathSize=0.02),
     preset("Vortex", animation=6, velocity=1.1, extra=1.8,
            particleType=6, transferMode=1, birthRate=1.8,
            longevity=2.6, birthColor="#B07FFF", deathColor="#22E6FF"),
     preset("Floor Bounce", grid=1, floorIs=3, animation=1,
            velocity=1.3, gravity=1.4, particleType=2,
            birthRate=1.4, longevity=3, cameraRotationX=18),
     preset("Smoke Column", animation=1, velocity=0.5, gravity=-0.06,
            particleType=3, birthSize=0.06, deathSize=0.34,
            maxOpacity=16, birthColor="#9A9AA2", deathColor="#55555E",
            producerY=0.5, longevity=3.5),
     preset("Fire Jet", animation=2, velocity=1.7, gravity=-0.25,
            particleType=3, transferMode=2, birthSize=0.07,
            deathSize=0.16, producerY=0.45, birthRate=2.4),
     preset("Starfield Warp", animation=1, directionAngle=90,
            velocity=1.8, gravity=0, particleType=0, radiusX=0.9,
            radiusY=0.6, birthRate=2.6, longevity=1.6,
            backgroundOpacity=25, alignToDirection=True),
     preset("Confetti Cube", particleType=9, animation=0, velocity=1.2,
            gravity=0.7, birthSize=0.05, deathSize=0.05,
            rotationSpeed=7, colorMap=4, birthRate=1.5, longevity=2.4),
     preset("Foggy Embers", depthCue=2, fogColor="#2A3442",
            particleType=3, transferMode=2, animation=7, velocity=0.8,
            gravity=-0.3, birthRate=2),
     preset("Ice Floor Slide", grid=1, floorIs=1, animation=2,
            velocity=1.4, gravity=1.2, particleType=2,
            cameraRotationX=22, cameraRotationY=-18),
     preset("Textured Discs", particleType=20, animation=4,
            velocity=0.9, birthSize=0.09, deathSize=0.09,
            rotationSpeed=4, birthRate=1.2, longevity=2.8),
     preset("Viscouse Blob Rain", animation=3, velocity=0.7,
            gravity=0.55, particleType=5, birthSize=0.05,
            deathSize=0.07, radiusX=0.65, producerY=-0.45,
            birthColor="#9FD4FF", deathColor="#2E6FA8"),
     preset("Orbit Camera", cameraRotationY=38, cameraRotationX=14,
            cameraDistance=2.8, animation=5, particleType=1,
            transferMode=2, birthRate=1.7, longevity=2.6)],
    [(1.0, PW_GLSL)], 320))

# ============================ CC Pixel Polly ==============================
# Layer shatters into polygon/square pieces blown from Force Center.
# Defaults corrected: Force 100, randomness 10, Grid Spacing 10, Object
# Polygon. Promo: Spinning 90 so pieces tumble visibly (original 0).
POLLY_GLSL = COMMON_GLSL + r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_px = fx_px(uv);
    float q_time = max(aurea.time.x * animSpeed * 0.01 - startTime, 0.0);
    float q_t = q_time * explosionSpeed;
    vec2 q_center = fx_px(forceCenter);
    float q_spacing = max(gridSpacing, 2.0);
    // Search radius grows with how far pieces can have flown.
    float q_reach = clamp(1.0 + q_t * 2.2, 1.0, 3.0);
    vec2 q_grid = floor(q_px / q_spacing);
    vec4 q_best = vec4(0.0);
    float q_best_z = -1e9;
    for (int q_n = 0; q_n < 49; ++q_n) {
        {
            vec2 q_id;
            if (q_n < 25) {
                vec2 q_off = vec2(float(q_n % 5 - 2), float(q_n / 5 - 2));
                if (max(abs(q_off.x), abs(q_off.y)) > q_reach) continue;
                q_id = q_grid + q_off;
            } else {
                float q_k = float(q_n - 25);
                float q_ang = q_k * 2.39996323;
                float q_travel = abs(force) * 2.6 * q_t
                               * (0.15 + 1.1 * fract(q_k * 0.618));
                vec2 q_cand = q_px - vec2(cos(q_ang), sin(q_ang)) * q_travel
                            - vec2(windX, gravity * 165.0) * q_t * q_t * 0.5;
                q_id = floor(q_cand / q_spacing);
            }
            vec2 q_home = (q_id + 0.5) * q_spacing;
            vec2 q_r = fx_hash2(q_id + seed * 0.31);
            vec2 q_r2 = fx_hash2(q_id * 1.83 + seed * 0.57 + 4.0);
            vec4 q_home_src = fx_src(fx_uv(q_home));
            if (q_home_src.a < 0.02) continue;
            vec2 q_from = q_home - q_center;
            float q_dist_c = length(q_from);
            vec2 q_dir = q_dist_c > 1.0 ? q_from / q_dist_c
                                        : vec2(cos(q_r.x * 6.2831853),
                                               sin(q_r.x * 6.2831853));
            float q_fall = exp(-q_dist_c / max(forceRadius, 10.0));
            float q_speed = force * 2.6 * mix(1.0, q_fall, forceFalloff * 0.01)
                          * (1.0 + (q_r2.x - 0.5) * 2.0
                                 * speedRandomness * 0.01);
            float q_ang_off = (q_r.x - 0.5) * directionRandomness * 0.045;
            vec2 q_vel = fx_rot(q_dir, q_ang_off) * q_speed;
            float q_drag = exp(-airResistance * 0.01 * q_t);
            vec2 q_pos = q_home + q_vel * q_t * q_drag
                       + vec2(windX, gravity * 165.0) * q_t * q_t * 0.5;
            float q_spin = spinning * q_t * (0.4 + q_r2.y * 1.2)
                         * sign(q_r.x - 0.5 + 0.001);
            float q_z = (q_r2.y - 0.5) * depthScatter
                      + q_speed * q_t * 0.12;
            float q_scale = clamp(1.0 + q_z * 0.0012, 0.3, 2.2)
                          * mix(1.0, 0.5 + q_r.y, sizeVariation * 0.01);
            vec2 q_local = fx_rot(q_px - q_pos, -q_spin)
                         / max(q_spacing * 0.5 * q_scale, 0.5);
            if (max(abs(q_local.x), abs(q_local.y)) > 1.6) continue;
            // Object shape: Polygon = jittered voronoi-ish cell,
            // Square = axis cell; textured variants sample the layer.
            int q_obj = int(floor(objectType + 0.5));
            float q_cover;
            if (q_obj == 0 || q_obj == 1) {
                float q_poly = max(abs(q_local.x) * (0.75 + q_r.x * 0.45)
                                   + abs(q_local.y) * 0.35,
                                   abs(q_local.y) * (0.75 + q_r.y * 0.45)
                                   + abs(q_local.x) * 0.35);
                q_cover = smoothstep(1.0, 1.0 - edgeSoftness * 0.05, q_poly);
            } else {
                float q_sq = max(abs(q_local.x), abs(q_local.y));
                q_cover = smoothstep(1.0, 1.0 - edgeSoftness * 0.05, q_sq);
            }
            if (q_cover <= 0.001) continue;
            vec3 q_rgb;
            float q_alpha;
            if (q_obj == 1 || q_obj == 3) {
                vec2 q_sample = q_home + fx_rot(q_px - q_pos, -q_spin)
                              / max(q_scale, 0.05);
                vec4 q_s = fx_straight(fx_src(fx_uv(q_sample)));
                q_rgb = q_s.rgb;
                q_alpha = q_s.a * q_cover;
            } else {
                q_rgb = fx_straight(q_home_src).rgb;
                q_alpha = q_home_src.a * q_cover;
            }
            // Fake 3D flip shading from spin + depth.
            float q_flip = abs(cos(q_spin * flipAmount * 0.01));
            q_rgb *= mix(1.0, 0.35 + 0.85 * q_flip, flipShading * 0.01);
            q_rgb *= mix(1.0, clamp(1.0 + q_z * 0.001, 0.4, 1.5),
                         depthFade * 0.01);
            q_rgb = ob_sat(q_rgb, colorSaturation * 0.01);
            q_alpha *= pieceOpacity * 0.01
                     * (1.0 - smoothstep(fadeStart, fadeStart + 2.0, q_t)
                            * fadeAmount * 0.01);
            float q_key = enableDepthSort > 0.5 ? q_z : -float(q_n);
            if (q_key > q_best_z) {
                q_best_z = q_key;
                q_best = vec4(max(q_rgb, vec3(0.0)),
                              clamp(q_alpha, 0.0, 1.0));
            }
        }
    }
    vec4 q_orig = fx_src(uv);
    vec4 q_bg = fx_straight(q_orig);
    q_bg.a *= backgroundOpacity * 0.01
            * (1.0 - clamp(q_t * 2.0, 0.0, 1.0) * hideOriginal * 0.01);
    vec4 q_out = fx_out(q_bg);
    q_out = vec4(q_best.rgb * q_best.a + q_out.rgb * (1.0 - q_best.a),
                 q_best.a + q_out.a * (1.0 - q_best.a));
    if (viewMode > 0.5) {
        float q_v = viewMode > 1.5 ? clamp(q_best_z * 0.004 + 0.5, 0.0, 1.0)
                                   : q_best.a;
        return fx_out(vec4(vec3(q_v), 1.0));
    }
    return q_out;
}
"""
PLUGINS.append(plug(
    "pixel-polly", "CC Pixel Polly", "CC Simulation",
    "Shatters the layer into tumbling polygon pieces blown outward from the force centre under gravity.",
    [F("force", "Force", 100, -1000, 1000),
     F("gravity", "Gravity", 1, -20, 20),
     AA("spinning", "Spinning", 90, 360),
     P("forceCenter", "Force Center", [0.5, 0.5]),
     F("directionRandomness", "Direction Randomness", 10, 0, 100),
     F("speedRandomness", "Speed Randomness", 10, 0, 100),
     F("gridSpacing", "Grid Spacing", 10, 1, 500),
     E("objectType", "Object",
       ["Polygon", "Textured Polygon", "Square", "Textured Square"], 0),
     B("enableDepthSort", "Enable Depth Sort (Best Quality Only)", True),
     F("startTime", "Start Time (sec)", 0, -1000, 1000),
     F("explosionSpeed", "Explosion Speed", 0.55, 0, 4),
     F("forceRadius", "Force Radius (px)", 420, 10, 4000),
     F("forceFalloff", "Force Falloff (%)", 35, 0, 100),
     F("airResistance", "Air Resistance (%)", 18, 0, 200),
     F("windX", "Wind X (px/sec)", 0, -800, 800),
     F("sizeVariation", "Piece Size Variation (%)", 0, 0, 100),
     F("pieceOpacity", "Piece Opacity (%)", 100, 0, 100),
     F("backgroundOpacity", "Background Opacity (%)", 0, 0, 100),
     F("hideOriginal", "Hide Original (%)", 100, 0, 100),
     F("depthScatter", "Depth Scatter (px)", 90, 0, 800),
     F("depthFade", "Depth Fade (%)", 40, 0, 100),
     F("flipAmount", "Flip Amount (%)", 100, 0, 300),
     F("flipShading", "Flip Shading (%)", 65, 0, 100),
     F("edgeSoftness", "Edge Softness (%)", 12, 0, 100),
     F("fadeStart", "Fade Start (sec)", 6, 0, 60),
     F("fadeAmount", "Fade Amount (%)", 0, 0, 100),
     F("colorSaturation", "Piece Saturation (%)", 100, 0, 300),
     F("animSpeed", "Animation Speed (%)", 100, -400, 400),
     VIEW(["Result", "Piece Alpha", "Depth"]), SEED()],
    [preset("Default"),
     preset("Implode", force=-160, gravity=0.2, spinning=140,
            explosionSpeed=0.7),
     preset("Crumble", force=28, gravity=2.4, gridSpacing=16,
            directionRandomness=45, explosionSpeed=0.4),
     preset("Textured Blast", objectType=1, force=190, gridSpacing=22,
            spinning=220, depthScatter=180),
     preset("Square Rain", objectType=3, force=40, gravity=2.8,
            gridSpacing=18, forceCenter=[0.5, 0.1]),
     preset("Slow Shatter", explosionSpeed=0.16, force=130,
            spinning=60, gridSpacing=14, objectType=1),
     preset("Center Shockwave", force=260, forceFalloff=80,
            forceRadius=260, gravity=0.3, gridSpacing=12),
     preset("Zero Gravity", gravity=0, force=90, spinning=180,
            airResistance=2, depthScatter=220),
     preset("Upward Burst", forceCenter=[0.5, 0.95], force=170,
            gravity=1.6, gridSpacing=13),
     preset("Fine Dust", gridSpacing=5, force=150, sizeVariation=60,
            spinning=300, fadeAmount=80, fadeStart=1.2),
     preset("Chunky Blocks", gridSpacing=42, objectType=2, force=80,
            gravity=1.4, flipShading=90),
     preset("Wind Scatter", windX=260, force=70, gravity=0.8,
            directionRandomness=60, gridSpacing=15),
     preset("Frozen Moment", explosionSpeed=0.05, force=200,
            spinning=120, backgroundOpacity=20, hideOriginal=40),
     preset("Reverse Assemble", animSpeed=-70, startTime=-2.2,
            force=150, objectType=1, gridSpacing=16)],
    [(1.0, POLLY_GLSL)], 420))

# ============================== CC Rainfall ===============================
# Defaults corrected: Size 1 (promo 1.6), Color #CCCCCC, Spread 0
# (promo 15 for depth), Transfer Lighten kept from existing build.
RAIN_GLSL = COMMON_GLSL + r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_px = fx_px(uv);
    float q_time = aurea.time.x * animSpeed * 0.01;
    vec4 q_orig = fx_src(uv);
    vec4 q_bg = fx_straight(q_orig);
    float q_influence = influence * 0.01;
    float q_best = 0.0;
    vec3 q_best_col = vec3(0.0);
    float q_splash = 0.0;
    for (int q_layer = 0; q_layer < 3; ++q_layer) {
        float q_depth = 0.35 + float(q_layer) * 0.45;  // near..far scale
        float q_density = clamp(drops / 9000.0, 0.0, 1.0);
        vec2 q_cell = vec2(mix(120.0, 26.0, q_density),
                           mix(340.0, 150.0, q_density))
                    * q_depth / max(densityScale * 0.01, 0.05);
        float q_fall = speed * 0.24 * (1.6 - q_depth * 0.55)
                     * (sceneDepth / 5000.0);
        float q_wind = wind * 0.22
                     * (1.0 + (float(q_layer) - 1.0) * variationWind * 0.01);
        vec2 q_p = q_px + vec2(-q_time * q_wind, -q_time * q_fall)
                 + fx_px(offset - vec2(0.5)) * spread * 0.4;
        q_p.x += q_p.y * (q_wind / max(q_fall, 1.0)) * 0.35;
        vec2 q_grid = floor(q_p / q_cell);
        for (int q_j = -1; q_j <= 1; ++q_j) {
            for (int q_i = -1; q_i <= 1; ++q_i) {
                vec2 q_id = q_grid + vec2(float(q_i), float(q_j))
                          + float(q_layer) * 37.0;
                vec2 q_r = fx_hash2(q_id + seed * 0.39);
                vec2 q_r2 = fx_hash2(q_id * 1.61 + seed * 0.71 + 6.0);
                if (q_r2.x > 0.15 + q_density * 0.85) continue;
                vec2 q_c = (q_grid + vec2(float(q_i), float(q_j))
                          + vec2(0.15 + q_r.x * 0.7, 0.5)) * q_cell;
                float q_len = streakLength * q_depth
                            * (0.6 + q_r.y * 0.8)
                            * (1.0 + spreadHeight * 0.01);
                float q_wid = max(size * q_depth * 1.5
                                  * (1.0 + spreadWidth * 0.01), 0.4);
                vec2 q_dir = normalize(vec2(q_wind * 0.35, q_fall)
                                       + vec2(0.0, 1.0));
                vec2 q_seg = ob_seg(q_p, q_c - q_dir * q_len * 0.5,
                                    q_c + q_dir * q_len * 0.5);
                float q_streak = smoothstep(q_wid, q_wid * 0.2, q_seg.x)
                               * pow(sin(q_seg.y * 3.14159265), 0.7);
                float q_depth_fade = mix(1.0, 0.35, q_depth - 0.35)
                                   * (1.0 - spread * 0.004 * float(q_layer));
                float q_a = q_streak * (opacity * 0.01) * q_depth_fade
                          * mix(1.0, 0.35 + fx_luma(q_bg.rgb), q_influence);
                if (q_a <= q_best) continue;
                q_best = q_a;
                if (appearance < 0.5) {
                    // Refracting: bend the layer through the drop streak.
                    vec2 q_refr = uv + fx_uv(q_dir * refraction * 0.4
                                             + vec2(q_seg.x - q_wid, 0.0)
                                               * refraction * 0.08);
                    q_best_col = fx_straight(fx_src(q_refr)).rgb
                               + dropColor.rgb * highlight * 0.006;
                } else {
                    q_best_col = dropColor.rgb
                               * (0.75 + q_streak * highlight * 0.01);
                }
            }
        }
    }
    // Ground splashes near Ground Level.
    if (splashAmount > 0.5) {
        float q_ground_y = aurea.region.w * (1.0 - groundLevel * 0.01);
        float q_band = exp(-abs(q_px.y - q_ground_y) / max(splashBand, 1.0));
        vec2 q_sp = vec2(q_px.x / 34.0, q_time * 2.6);
        vec2 q_sid = floor(q_sp);
        for (int q_i = -1; q_i <= 1; ++q_i) {
            vec2 q_id = q_sid + vec2(float(q_i), 0.0);
            vec2 q_r = fx_hash2(q_id + seed * 0.53);
            float q_age = fract(q_sp.y + q_r.y);
            float q_ring_r = q_age * splashSize;
            float q_d = abs(q_px.x - (q_id.x + q_r.x) * 34.0);
            q_splash = max(q_splash,
                smoothstep(2.2, 0.4, abs(q_d - q_ring_r))
                * (1.0 - q_age) * q_band);
        }
        q_splash *= splashAmount * 0.01;
    }
    vec3 q_rgb = q_bg.rgb;
    float q_alpha = q_bg.a;
    if (compositeWithOriginal < 0.5) { q_rgb = vec3(0.0); q_alpha = 0.0; }
    float q_embed = embedDepth * 0.01;
    float q_rain_a = clamp(q_best * mix(1.0, 1.0 - q_bg.a * 0.55, q_embed),
                           0.0, 1.0);
    if (transferMode > 0.5) {  // Lighten
        q_rgb = max(q_rgb, q_best_col * clamp(q_rain_a * 2.2, 0.0, 1.0));
    } else {
        q_rgb = mix(q_rgb, q_best_col, q_rain_a);
    }
    q_rgb += dropColor.rgb * q_splash * 0.6;
    q_alpha = max(q_alpha, max(q_rain_a, q_splash * 0.7));
    // Wet sheen / mist extensions.
    q_rgb *= 1.0 + wetSheen * 0.004 * fx_luma(q_rgb);
    q_rgb = mix(q_rgb, mistColor.rgb, mistAmount * 0.01
                * (0.35 + 0.65 * uv.y));
    if (viewMode > 0.5) return fx_out(vec4(vec3(clamp(q_best * 2.0, 0.0, 1.0)), 1.0));
    return fx_out(vec4(max(q_rgb, vec3(0.0)), clamp(q_alpha, 0.0, 1.0)));
}
"""
PLUGINS.append(plug(
    "rainfall", "CC Rainfall", "CC Simulation",
    "Layered rain streaks fall through scene depth, refracting the layer with wind slant and ground splashes.",
    [F("drops", "Drops", 5000, 0, 100000),
     F("size", "Size", 1.6, 0.1, 50),
     F("sceneDepth", "Scene Depth", 5000, 100, 20000),
     F("speed", "Speed", 4000, 0, 20000),
     F("wind", "Wind", 0, -10000, 10000),
     F("variationWind", "Variation % (Wind)", 0, 0, 100),
     F("spread", "Spread", 15, 0, 1000),
     C("dropColor", "Color", "#CCCCCC"),
     F("opacity", "Opacity", 25, 0, 100),
     F("influence", "Influence %", 50, 0, 100),
     F("spreadWidth", "Spread Width", 0, 0, 100),
     F("spreadHeight", "Spread Height", 0, 0, 100),
     E("transferMode", "Transfer Mode", ["Composite", "Lighten"], 1),
     B("compositeWithOriginal", "Composite With Original", True),
     E("appearance", "Appearance", ["Refracting", "Soft Solid"], 0),
     P("offset", "Offset", [0.5, 0.5]),
     F("groundLevel", "Ground Level %", 0, 0, 100),
     F("embedDepth", "Embed Depth %", 100, 0, 100),
     F("densityScale", "Density Scale (%)", 100, 10, 400),
     F("streakLength", "Streak Length (px)", 64, 4, 400),
     F("refraction", "Refraction (%)", 55, 0, 300),
     F("highlight", "Drop Highlight (%)", 60, 0, 300),
     F("splashAmount", "Ground Splash (%)", 45, 0, 200),
     F("splashSize", "Splash Size (px)", 16, 2, 80),
     F("splashBand", "Splash Band (px)", 26, 2, 200),
     F("wetSheen", "Wet Sheen (%)", 0, 0, 200),
     F("mistAmount", "Mist (%)", 0, 0, 100),
     C("mistColor", "Mist Color", "#8FA3B5"),
     F("animSpeed", "Animation Speed (%)", 100, -400, 400),
     VIEW(["Result", "Rain Alpha"]), SEED()],
    [preset("Default"),
     preset("Storm", drops=16000, wind=-1400, variationWind=55,
            opacity=42, speed=5600, splashAmount=110, mistAmount=22),
     preset("Light Drizzle", drops=1400, size=1.1, opacity=16,
            speed=2600, streakLength=38),
     preset("Monsoon", drops=26000, opacity=55, wind=900,
            streakLength=95, splashAmount=150, wetSheen=70,
            mistAmount=35),
     preset("Night Rain", dropColor="#9FC4FF", opacity=38,
            highlight=130, influence=80, appearance=1),
     preset("Backlit Shower", influence=95, highlight=180,
            opacity=34, appearance=0, refraction=110),
     preset("Soft Solid Rain", appearance=1, drops=8000, size=2.2,
            opacity=30, transferMode=0),
     preset("Slow Motion Drops", animSpeed=18, size=3.2, opacity=55,
            streakLength=30, refraction=140, drops=2600),
     preset("Sideways Gale", wind=3200, variationWind=70, drops=12000,
            speed=4800, opacity=40),
     preset("Rain Only", compositeWithOriginal=False, drops=9000,
            opacity=70, appearance=1),
     preset("Puddle Splashes", groundLevel=6, splashAmount=170,
            splashSize=26, splashBand=44, drops=7000),
     preset("Deep Scene", sceneDepth=14000, spread=60, drops=11000,
            size=1.3, opacity=30),
     preset("Golden Rain", dropColor="#FFC98A", highlight=150,
            opacity=36, influence=70, appearance=1),
     preset("Frozen Rain", animSpeed=0, drops=8000, opacity=45,
            streakLength=80)],
    [(1.0, RAIN_GLSL)], 96))

# ============================ CC Scatterize ===============================
# Original label is "Scatter" (existing build said Amount); default 0 is
# identity, promo default 65. Transfer menu kept from existing build.
SCATTER_GLSL = COMMON_GLSL + r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_px = fx_px(uv);
    float q_time = aurea.time.x * animSpeed * 0.01;
    vec2 q_center = fx_px(scatterCenter);
    float q_spacing = max(pieceSize, 2.0);
    vec2 q_grid = floor(q_px / q_spacing);
    vec4 q_acc = vec4(0.0);
    float q_best_z = -1e9;
    float q_amt = scatter * scatterScale * 0.01;
    for (int q_n = 0; q_n < 49; ++q_n) {
        {
            vec2 q_id;
            if (q_n < 25) {
                q_id = q_grid + vec2(float(q_n % 5 - 2),
                                     float(q_n / 5 - 2));
            } else {
                float q_k = float(q_n - 25);
                float q_ang = q_k * 2.39996323;
                float q_rad_c = q_amt * (0.15 + 1.15 * fract(q_k * 0.618));
                vec2 q_cand = q_px - vec2(cos(q_ang), sin(q_ang)) * q_rad_c
                            - vec2(0.0, q_rad_c * gravityPull * 0.01);
                q_id = floor(q_cand / q_spacing);
            }
            vec2 q_home = (q_id + 0.5) * q_spacing;
            vec2 q_r = fx_hash2(q_id + seed * 0.37);
            vec2 q_r2 = fx_hash2(q_id * 1.97 + seed * 0.61 + 8.0);
            vec4 q_home_src = fx_src(fx_uv(q_home));
            if (q_home_src.a < 0.02) continue;
            // Scatter direction: random, optionally radial from centre.
            vec2 q_rand_dir = vec2(cos(q_r.x * 6.2831853),
                                   sin(q_r.x * 6.2831853));
            vec2 q_radial = q_home - q_center;
            q_radial = length(q_radial) > 1.0 ? normalize(q_radial)
                                               : q_rand_dir;
            vec2 q_dir = normalize(mix(q_rand_dir, q_radial,
                                       radialScatter * 0.01)
                                   + fx_dir(biasDirection)
                                     * biasAmount * 0.01
                                   + vec2(0.001));
            float q_dist = q_amt * (0.2 + q_r.y * 1.1)
                         * mix(1.0, 0.3 + fx_luma(fx_straight(q_home_src).rgb),
                               brightnessScatter * 0.01);
            vec2 q_pos = q_home + q_dir * q_dist
                       + vec2(0.0, q_dist * gravityPull * 0.01)
                       + vec2(sin(q_time * driftSpeed + q_r2.x * 6.2831853),
                              cos(q_time * driftSpeed * 0.85
                                  + q_r2.y * 6.2831853)) * driftAmount;
            // Right Twist spins pieces scattered rightward, Left Twist
            // the rest (own interpretation of the original pair).
            float q_twist = q_dir.x >= 0.0 ? rightTwist : leftTwist;
            float q_spin = q_twist * (0.4 + q_r2.x)
                         + q_time * spinSpeed * (q_r2.y - 0.5);
            float q_scale = mix(1.0, 0.45 + q_r2.y * 1.15,
                                sizeVariation * 0.01)
                          * (1.0 - clamp(q_dist / 900.0, 0.0, 0.6)
                                 * shrinkWithScatter * 0.01);
            vec2 q_local = fx_rot(q_px - q_pos, -q_spin)
                         / max(q_spacing * 0.5 * q_scale, 0.5);
            if (max(abs(q_local.x), abs(q_local.y)) > 1.7) continue;
            float q_shape_d;
            int q_sh = int(floor(pieceShape + 0.5));
            if (q_sh == 1) q_shape_d = length(q_local);
            else if (q_sh == 2) q_shape_d = abs(q_local.x) + abs(q_local.y);
            else q_shape_d = max(abs(q_local.x), abs(q_local.y));
            float q_cover = smoothstep(1.0, 1.0 - edgeSoftness * 0.06,
                                       q_shape_d);
            if (q_cover <= 0.001) continue;
            vec3 q_rgb;
            float q_alpha;
            if (texturedPieces > 0.5) {
                vec2 q_sample = q_home + fx_rot(q_px - q_pos, -q_spin)
                              / max(q_scale, 0.05);
                vec4 q_s = fx_straight(fx_src(fx_uv(q_sample)));
                q_rgb = q_s.rgb; q_alpha = q_s.a * q_cover;
            } else {
                q_rgb = fx_straight(q_home_src).rgb;
                q_alpha = q_home_src.a * q_cover;
            }
            q_rgb *= 0.55 + 0.65 * abs(cos(q_spin * flipShading * 0.01));
            q_rgb = ob_sat(q_rgb, colorSaturation * 0.01);
            q_rgb = mix(q_rgb, tintColor.rgb, tintAmount * 0.01);
            q_alpha *= pieceOpacity * 0.01
                     * (1.0 - clamp(q_dist / 1200.0, 0.0, 1.0)
                            * fadeWithScatter * 0.01);
            int q_tm = int(floor(transferMode + 0.5));
            if (q_tm == 1) {        // Screen
                q_acc.rgb = 1.0 - (1.0 - q_acc.rgb) * (1.0 - q_rgb * q_alpha);
                q_acc.a = max(q_acc.a, q_alpha);
            } else if (q_tm == 2) { // Add
                q_acc.rgb += q_rgb * q_alpha;
                q_acc.a = max(q_acc.a, q_alpha);
            } else if (q_tm == 3) { // Alpha Add
                q_acc.rgb += q_rgb * q_alpha;
                q_acc.a = clamp(q_acc.a + q_alpha, 0.0, 1.0);
            } else {                // Composite, nearest piece wins
                float q_key = q_r2.y + q_alpha;
                if (q_key > q_best_z) {
                    q_best_z = q_key;
                    q_acc = vec4(q_rgb * q_alpha
                                 + q_acc.rgb * (1.0 - q_alpha),
                                 q_alpha + q_acc.a * (1.0 - q_alpha));
                }
            }
        }
    }
    vec4 q_orig = fx_src(uv);
    vec4 q_bg = fx_straight(q_orig);
    q_bg.a *= backgroundOpacity * 0.01;
    vec4 q_out = fx_out(q_bg);
    q_out = vec4(q_acc.rgb + q_out.rgb * (1.0 - q_acc.a),
                 clamp(q_acc.a + q_out.a * (1.0 - q_acc.a), 0.0, 1.0));
    if (viewMode > 0.5) return fx_out(vec4(vec3(q_acc.a), 1.0));
    return q_out;
}
"""
PLUGINS.append(plug(
    "scatterize", "CC Scatterize", "CC Simulation",
    "Breaks the layer into pieces scattered and twisted apart, the classic scatter-dissolve transition look.",
    [F("scatter", "Scatter", 65, 0, 1000),
     AA("rightTwist", "Right Twist", 0, 360),
     AA("leftTwist", "Left Twist", 0, 360),
     E("transferMode", "Transfer Mode",
       ["Composite", "Screen", "Add", "Alpha Add"], 0),
     F("pieceSize", "Piece Size (px)", 9, 2, 120),
     E("pieceShape", "Piece Shape", ["Square", "Round", "Diamond"], 0),
     B("texturedPieces", "Textured Pieces", True),
     F("scatterScale", "Scatter Scale (%)", 100, 0, 400),
     P("scatterCenter", "Scatter Center", [0.5, 0.5]),
     F("radialScatter", "Radial Scatter (%)", 0, 0, 100),
     F("brightnessScatter", "Brightness Scatter (%)", 0, 0, 100),
     F("sizeVariation", "Piece Size Variation (%)", 25, 0, 100),
     F("pieceOpacity", "Piece Opacity (%)", 100, 0, 100),
     F("backgroundOpacity", "Background Opacity (%)", 0, 0, 100),
     F("shrinkWithScatter", "Shrink With Scatter (%)", 25, 0, 100),
     F("fadeWithScatter", "Fade With Scatter (%)", 20, 0, 100),
     F("flipShading", "Flip Shading (%)", 55, 0, 100),
     F("edgeSoftness", "Edge Softness (%)", 10, 0, 100),
     F("driftAmount", "Idle Drift (px)", 0, 0, 80),
     F("driftSpeed", "Drift Speed (Hz)", 0.6, 0, 10),
     F("spinSpeed", "Spin Speed (rad/sec)", 0, -12, 12),
     F("colorSaturation", "Piece Saturation (%)", 100, 0, 300),
     A("biasDirection", "Bias Direction", 90),
     F("biasAmount", "Bias Amount (%)", 0, 0, 200),
     F("gravityPull", "Gravity Pull (%)", 0, -100, 100),
     F("tintAmount", "Tint Amount (%)", 0, 0, 100),
     C("tintColor", "Tint Color", "#FFD24D"),
     F("animSpeed", "Animation Speed (%)", 100, -400, 400),
     VIEW(["Result", "Piece Alpha"]), SEED()],
    [preset("Default"),
     preset("Dissolve Out", scatter=240, rightTwist=160, leftTwist=-160,
            fadeWithScatter=75, shrinkWithScatter=60),
     preset("Gentle Breakup", scatter=32, pieceSize=14,
            rightTwist=35, leftTwist=-35),
     preset("Radial Explosion", scatter=320, radialScatter=100,
            pieceSize=11, rightTwist=220, leftTwist=220),
     preset("Pixel Dust", pieceSize=4, scatter=190, pieceShape=1,
            sizeVariation=70, fadeWithScatter=55),
     preset("Chunky Shards", pieceSize=30, scatter=120, pieceShape=2,
            rightTwist=90, leftTwist=-90, flipShading=90),
     preset("Additive Sparks", transferMode=2, scatter=210,
            pieceSize=6, backgroundOpacity=35, colorSaturation=150),
     preset("Screen Ghosts", transferMode=1, scatter=150,
            pieceOpacity=65, backgroundOpacity=55),
     preset("Brightness Burst", brightnessScatter=100, scatter=280,
            pieceSize=10, radialScatter=45),
     preset("Twist Vortex", rightTwist=320, leftTwist=320, scatter=95,
            spinSpeed=1.6, radialScatter=70),
     preset("Floating Debris", scatter=85, driftAmount=16,
            driftSpeed=0.5, spinSpeed=0.7, pieceSize=13),
     preset("Alpha Buildup", transferMode=3, scatter=130,
            pieceOpacity=55, pieceSize=12),
     preset("Flat Mosaic", scatter=6, pieceSize=18, texturedPieces=False,
            flipShading=0, sizeVariation=0),
     preset("Storm Scatter", scatter=420, scatterScale=160,
            rightTwist=260, leftTwist=-260, fadeWithScatter=85,
            pieceSize=8)],
    [(1.0, SCATTER_GLSL)], 420))

# ============================== CC Snowfall ===============================
# Defaults corrected: Speed 100 (promo 160), Wind 25, Variation Wind 50,
# Spread 0 (promo 15), Wiggle Amount 2 / Frequency 1, Transfer Composite.
SNOW_GLSL = COMMON_GLSL + r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_px = fx_px(uv);
    float q_time = aurea.time.x * animSpeed * 0.01;
    vec4 q_orig = fx_src(uv);
    vec4 q_bg = fx_straight(q_orig);
    float q_best = 0.0;
    vec3 q_best_col = vec3(0.0);
    for (int q_layer = 0; q_layer < 3; ++q_layer) {
        float q_depth = 0.4 + float(q_layer) * 0.5;
        float q_density = clamp(flakes / 16000.0, 0.0, 1.0);
        float q_cell = mix(210.0, 52.0, q_density) * q_depth
                     / max(densityScale * 0.01, 0.05);
        float q_fall = speed * 0.55 * (1.7 - q_depth * 0.6)
                     * (sceneDepth / 5000.0);
        float q_wind = wind * 0.5
                     * (1.0 + (float(q_layer) - 1.0) * variationWind * 0.01);
        vec2 q_p = q_px + vec2(-q_time * q_wind, -q_time * q_fall)
                 + fx_px(offset - vec2(0.5)) * spread * 0.4;
        vec2 q_grid = floor(q_p / q_cell);
        for (int q_j = -1; q_j <= 1; ++q_j) {
            for (int q_i = -1; q_i <= 1; ++q_i) {
                vec2 q_id = q_grid + vec2(float(q_i), float(q_j))
                          + float(q_layer) * 53.0;
                vec2 q_r = fx_hash2(q_id + seed * 0.43);
                vec2 q_r2 = fx_hash2(q_id * 1.47 + seed * 0.79 + 3.0);
                if (q_r2.x > 0.12 + q_density * 0.88) continue;
                float q_var_s = 1.0 + (q_r.y - 0.5) * variationSize * 0.02;
                float q_rad = max(size * q_depth * 1.9 * q_var_s
                                  * (1.0 + spreadWidth * 0.01), 0.5);
                float q_speed_var = 1.0 + (q_r2.y - 0.5)
                                  * variationSpeed * 0.012;
                vec2 q_c = (q_grid + vec2(float(q_i), float(q_j))
                          + 0.15 + q_r * 0.7) * q_cell;
                q_c.y += q_time * q_fall * (q_speed_var - 1.0) * 0.35;
                // Wiggle: sinusoidal sway, optionally stochastic.
                float q_wig_amt = wiggleAmount * 7.0
                    * (1.0 + (q_r.x - 0.5) * variationAmount * 0.02);
                float q_wig_freq = wiggleFrequency
                    * (1.0 + (q_r2.y - 0.5) * variationFrequency * 0.02);
                float q_phase = q_time * q_wig_freq * 6.2831853
                              + q_r.y * 6.2831853;
                if (stochasticWiggle > 0.5)
                    q_phase += fx_noise(vec2(q_id.x, q_time * 0.7)) * 3.0;
                q_c.x += sin(q_phase) * q_wig_amt;
                q_c.y += cos(q_phase * 0.83) * q_wig_amt * 0.35
                       * (1.0 + spreadHeight * 0.01);
                vec2 q_local = (q_p - q_c) / q_rad;
                // Flake Flatness: tumbling ellipse squash.
                float q_flat = mix(1.0, 0.25 + 0.75
                                   * abs(sin(q_phase * 0.7 + q_r.x * 6.28)),
                                   flakeFlatness * 0.01);
                q_local.y /= max(q_flat, 0.08);
                float q_d = length(q_local);
                if (q_d > 1.8) continue;
                float q_shape;
                int q_fs = int(floor(flakeShape + 0.5));
                if (q_fs == 1) {  // Crystal: 6-arm star
                    float q_ang = atan(q_local.y, q_local.x)
                                + q_time * spinSpeed * (q_r.x - 0.5);
                    float q_arm = pow(abs(cos(q_ang * 3.0)), 6.0);
                    q_shape = smoothstep(1.0, 0.25, q_d)
                            * (0.35 + 0.85 * q_arm)
                            + smoothstep(0.3, 0.0, q_d);
                } else if (q_fs == 2) {  // Sharp disc
                    q_shape = smoothstep(1.0, 0.82, q_d);
                } else {  // Soft puff
                    q_shape = smoothstep(1.0, 0.05, q_d);
                    q_shape *= q_shape;
                }
                float q_depth_fade = mix(1.0, 0.4, q_depth - 0.4)
                                   * (1.0 - spread * 0.004 * float(q_layer));
                float q_a = clamp(q_shape, 0.0, 1.0) * (opacity * 0.01)
                          * q_depth_fade
                          * mix(1.0, 0.35 + fx_luma(q_bg.rgb),
                                influence * 0.01);
                if (q_a <= q_best) continue;
                q_best = q_a;
                float q_shade = 0.82 + 0.35 * smoothstep(1.0, 0.0, q_d)
                              + sparkle * 0.01
                              * pow(max(sin(q_phase * 2.3), 0.0), 8.0);
                q_best_col = flakeColor.rgb * q_shade;
            }
        }
    }
    vec3 q_rgb = q_bg.rgb;
    float q_alpha = q_bg.a;
    if (compositeWithOriginal < 0.5) { q_rgb = vec3(0.0); q_alpha = 0.0; }
    float q_snow_a = clamp(q_best * mix(1.0, 1.0 - q_bg.a * 0.5,
                                        embedDepth * 0.01), 0.0, 1.0);
    if (transferMode > 0.5) {
        q_rgb = max(q_rgb, q_best_col * clamp(q_snow_a * 1.8, 0.0, 1.0));
    } else {
        q_rgb = mix(q_rgb, q_best_col, q_snow_a);
    }
    q_alpha = max(q_alpha, q_snow_a);
    // Ground accumulation band.
    if (accumulation > 0.5) {
        float q_ground_y = aurea.region.w * (1.0 - groundLevel * 0.01);
        float q_band = smoothstep(q_ground_y - accumulationDepth,
                                  q_ground_y + accumulationDepth, q_px.y);
        float q_noise_edge = fx_noise(vec2(q_px.x * 0.02, seed)) * 18.0;
        q_band *= smoothstep(q_ground_y - accumulationDepth - q_noise_edge,
                             q_ground_y + accumulationDepth, q_px.y);
        q_rgb = mix(q_rgb, flakeColor.rgb * 0.96,
                    q_band * accumulation * 0.01);
        q_alpha = max(q_alpha, q_band * accumulation * 0.01);
    }
    q_rgb = mix(q_rgb, mistColor.rgb, mistAmount * 0.01
                * (0.3 + 0.7 * uv.y));
    if (viewMode > 0.5) return fx_out(vec4(vec3(clamp(q_best, 0.0, 1.0)), 1.0));
    return fx_out(vec4(max(q_rgb, vec3(0.0)), clamp(q_alpha, 0.0, 1.0)));
}
"""
PLUGINS.append(plug(
    "snowfall", "CC Snowfall", "CC Simulation",
    "Layered snowflakes drift and tumble through scene depth with wiggle, wind and ground accumulation.",
    [F("flakes", "Flakes", 10000, 0, 200000),
     F("size", "Size", 3, 0.1, 50),
     F("variationSize", "Variation % (Size)", 50, 0, 100),
     F("sceneDepth", "Scene Depth", 5000, 100, 20000),
     F("speed", "Speed", 160, 0, 5000),
     F("variationSpeed", "Variation % (Speed)", 50, 0, 100),
     F("wind", "Wind", 25, -5000, 5000),
     F("variationWind", "Variation % (Wind)", 50, 0, 100),
     F("spread", "Spread", 15, 0, 1000),
     F("wiggleAmount", "Amount", 2, 0, 100),
     F("variationAmount", "Variation % (Amount)", 50, 0, 100),
     F("wiggleFrequency", "Frequency", 1, 0, 20),
     F("variationFrequency", "Variation % (Frequency)", 50, 0, 100),
     B("stochasticWiggle", "Stochastic Wiggle", True),
     F("flakeFlatness", "Flake Flatness %", 50, 0, 100),
     C("flakeColor", "Color", "#FFFFFF"),
     F("opacity", "Opacity", 100, 0, 100),
     F("influence", "Influence %", 0, 0, 100),
     F("spreadWidth", "Spread Width", 5, 0, 100),
     F("spreadHeight", "Spread Height", 5, 0, 100),
     E("transferMode", "Transfer Mode", ["Composite", "Lighten"], 0),
     B("compositeWithOriginal", "Composite With Original", True),
     P("offset", "Offset", [0.5, 0.5]),
     F("groundLevel", "Ground Level %", 0, 0, 100),
     F("embedDepth", "Embed Depth %", 100, 0, 100),
     F("densityScale", "Density Scale (%)", 100, 10, 400),
     E("flakeShape", "Flake Shape", ["Soft Puff", "Crystal", "Sharp Disc"], 0),
     F("spinSpeed", "Crystal Spin Speed", 0.6, -10, 10),
     F("sparkle", "Sparkle (%)", 25, 0, 200),
     F("accumulation", "Ground Accumulation (%)", 0, 0, 100),
     F("accumulationDepth", "Accumulation Depth (px)", 36, 2, 300),
     F("mistAmount", "Mist (%)", 0, 0, 100),
     C("mistColor", "Mist Color", "#C7D3E0"),
     F("animSpeed", "Animation Speed (%)", 100, -400, 400),
     VIEW(["Result", "Snow Alpha"]), SEED()],
    [preset("Default"),
     preset("Blizzard", flakes=42000, wind=-650, variationWind=80,
            speed=420, opacity=95, mistAmount=30, size=3.6),
     preset("Gentle Snow", flakes=5200, speed=85, wind=12,
            wiggleAmount=3.2, size=3.4),
     preset("Crystal Flakes", flakeShape=1, flakes=7000, size=5.5,
            sparkle=90, spinSpeed=1.4, speed=110),
     preset("Heavy Wet Snow", flakes=24000, size=5, speed=300,
            flakeFlatness=75, accumulation=65, groundLevel=4),
     preset("Snow Globe", flakes=15000, size=2.4, speed=70,
            wiggleAmount=1.2, compositeWithOriginal=True),
     preset("Night Snow", flakeColor="#BFD4EE", influence=65,
            opacity=90, sparkle=60, mistAmount=18,
            mistColor="#26344A"),
     preset("Golden Snow", flakeColor="#FFE3B0", sparkle=110,
            influence=55, flakes=9000),
     preset("Slow Motion", animSpeed=20, size=6, flakes=6000,
            flakeShape=1, sparkle=70),
     preset("Sideways Drift", wind=520, variationWind=65, flakes=18000,
            speed=240, wiggleAmount=1.4),
     preset("Deep Forest Snow", sceneDepth=15000, spread=70,
            flakes=20000, size=2.6, opacity=85),
     preset("Snow Only", compositeWithOriginal=False, flakes=12000,
            opacity=100, accumulation=40),
     preset("Sharp Discs", flakeShape=2, flakes=9000, size=3.8,
            flakeFlatness=20, speed=190),
     preset("Frozen Flakes", animSpeed=0, flakes=14000, opacity=95,
            sparkle=40)],
    [(1.0, SNOW_GLSL)], 96))
