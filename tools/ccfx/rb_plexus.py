"""Rowbyte Plexus and Aura counterparts.

Plexus (2.5D): up to three point planes at different depths. Every plane holds one jittered point per lattice cell
(existence by density and by an emitter mask: frame, circle, ring, layer alpha, layer luminance or another layer),
points drift with animated noise, and the camera orbit shifts each plane by its depth (parallax), so the network
reads as 3D. Points connect to their lattice neighbours (reach 1: 4 links per point, reach 2: 12) when closer than
the maximum distance, with distance falloff; triangles whose three edges are all connected become facets. Points,
lines and facets are drawn analytically per pixel with depth of field (width and softness grow away from the focal
plane, opacity keeps the energy), glow halos, and colour from a solid, the layer under the points (lines blend the
two end colours), or a gradient by depth or by link length.

Aura: procedural geometry in 3D space: families of curves (rings, sphere latitudes, sphere meridians, helix spiral,
torus knot, Lissajous loops, starburst rays, cube wireframe, wave grid) sampled into segments, turbulently displaced,
rotated and spun, projected through a perspective camera and drawn as soft lines with depth-of-field widening,
depth fade, glow and a gradient along the curves or across them.
"""
from lib import F, I, A, PT, C, B, E, LI, GR, vis
from px_common import G, PX, fx

# ======================================================================== Plexus
PLX = PX + r"""
struct PlxPt { vec2 p; float on; vec3 col; };
float px_plane_z(int q_k) { return float(q_k) - float(int(planes + 0.5) - 1) * 0.5; }   // -1..1 around 0
float plx_scale(float q_z) { return 1.0 / (1.0 + q_z * depthSpread * 0.01 * 0.6); }
vec2 plx_shift(float q_z) {           // camera orbit parallax in layer px
    return vec2(tan(orbitY * 0.01745329), -tan(orbitX * 0.01745329)) * q_z * depthSpread * 0.01 * aurea.layer.x * 0.25;
}
float plx_mask(vec2 q_p) {
    int q_m = int(emitter + 0.5);
    vec2 q_c = px_pt(center);
    float q_r = radius * px_k();
    if (q_m == 0) return 1.0;
    if (q_m == 1) return 1.0 - smoothstep(q_r * 0.92, q_r, length(q_p - q_c));
    if (q_m == 2) return 1.0 - smoothstep(ringWidth * px_k() * 0.4, ringWidth * px_k() * 0.5, abs(length(q_p - q_c) - q_r));
    vec4 q_s;
    if (q_m == 5) { if (!emitLayer_connected) return 0.0; q_s = texture(emitLayer, aurea_layer_uv(px_uv(q_p))); }
    else q_s = texture(aurea_source, px_uv(q_p));
    float q_v = q_m == 3 ? q_s.a : px_l(px_tosrgb(aurea_unpremultiply(q_s).rgb)) * q_s.a;
    if (invertEmitter > 0.5) q_v = 1.0 - q_v;
    return smoothstep(emitThreshold * 0.01, emitThreshold * 0.01 + 0.08, q_v);
}
PlxPt plx_point(vec2 q_c, int q_k, float q_s, vec2 q_sh) {
    PlxPt q_o;
    vec3 q_h = q_hash3(vec3(q_c, float(q_k) * 13.0 + seed));
    float q_t = aurea.time.x * moveSpeed;
    vec2 q_m = vec2(q_noise(vec3(q_c * 0.37, q_t + float(q_k) * 3.0)), q_noise(vec3(q_c * 0.37 + 11.0, q_t + float(q_k) * 3.0 + 5.0)));
    vec2 q_lp = (q_c + 0.5 + (q_h.xy - 0.5) * jitter * 0.01) * q_s + q_m * moveAmount * px_k();
    // lattice lives in a centred frame so depth scaling zooms around the centre
    vec2 q_ctr = aurea.layer.xy * 0.5;
    q_o.p = px_rot(q_lp, rotation) + q_ctr + q_sh;
    float q_on = step(q_h.z, density * 0.01) * plx_mask(q_o.p);
    q_o.on = q_on;
    vec4 q_sc = texture(aurea_source, px_uv(clamp(q_o.p, vec2(0.5), aurea.layer.xy - 0.5)));
    q_o.col = aurea_unpremultiply(q_sc).rgb;
    return q_o;
}
float plx_seg(vec2 q_p, vec2 q_a, vec2 q_b, out float q_t) {
    vec2 q_ab = q_b - q_a;
    q_t = clamp(dot(q_p - q_a, q_ab) / max(dot(q_ab, q_ab), 1e-6), 0.0, 1.0);
    return length(q_p - q_a - q_ab * q_t);
}
float plx_tri(vec2 q_p, vec2 q_a, vec2 q_b, vec2 q_c) {   // 1 inside
    vec2 q_e0 = q_b - q_a, q_e1 = q_c - q_b, q_e2 = q_a - q_c;
    float q_s0 = q_e0.x * (q_p.y - q_a.y) - q_e0.y * (q_p.x - q_a.x);
    float q_s1 = q_e1.x * (q_p.y - q_b.y) - q_e1.y * (q_p.x - q_b.x);
    float q_s2 = q_e2.x * (q_p.y - q_c.y) - q_e2.y * (q_p.x - q_c.x);
    return ((q_s0 >= 0.0 && q_s1 >= 0.0 && q_s2 >= 0.0) || (q_s0 <= 0.0 && q_s1 <= 0.0 && q_s2 <= 0.0)) ? 1.0 : 0.0;
}
vec3 plx_colour(vec3 q_a, vec3 q_b, float q_t, float q_z, float q_len) {
    int q_m = int(colorMode + 0.5);
    if (q_m == 0) return px_tolin(lineColor.rgb);
    if (q_m == 1) return mix(q_a, q_b, q_t);
    if (q_m == 2) return px_tolin(depthGradient(clamp(q_z * 0.5 + 0.5, 0.0, 1.0)).rgb);
    return px_tolin(depthGradient(clamp(q_len, 0.0, 1.0)).rgb);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_p = px_px(uv);
    vec3 q_acc = vec3(0.0);
    float q_aa = 0.0;
    int q_np = int(planes + 0.5);
    int q_R = int(reach + 0.5);
    for (int q_k = 0; q_k < 3; ++q_k) {
        if (q_k >= q_np) break;
        float q_z = q_np > 1 ? px_plane_z(q_k) / max(float(q_np - 1) * 0.5, 1.0) : 0.0;
        float q_sc = plx_scale(q_z);
        float q_s = max(spacing * px_k() * q_sc, 4.0);
        vec2 q_sh = plx_shift(q_z);
        vec2 q_ctr = aurea.layer.xy * 0.5;
        vec2 q_lp = px_rot(q_p - q_ctr - q_sh, -rotation);
        vec2 q_cell = floor(q_lp / q_s);
        // depth of field: blur radius grows away from the focal plane
        float q_blur = abs(q_z - focus * 0.01) * aperture * px_k();
        float q_lw = max(lineWidth * px_k() * q_sc, 0.3) * 0.5 + q_blur;
        float q_lop = lineOpacity * 0.01 * clamp((lineWidth * px_k() * q_sc * 0.5 + 0.7) / (q_lw + 0.7), 0.05, 1.0);
        float q_pr = max(pointSize * px_k() * q_sc, 0.3) + q_blur;
        float q_pop = pointOpacity * 0.01 * clamp(pow((pointSize * px_k() * q_sc + 0.7) / (q_pr + 0.7), 2.0), 0.02, 1.0);
        float q_md = maxDistance * px_k() * q_sc;
        float q_fade = 1.0 - depthFade * 0.01 * (q_z * 0.5 + 0.5);
        // every point the window can touch, evaluated once: cells -4..4 around the pixel's cell
        vec3 q_P[81]; vec3 q_C[81];
        int q_W = q_R * 2;
        for (int q_j = -4; q_j <= 4; ++q_j) for (int q_i = -4; q_i <= 4; ++q_i) {
            int q_ix = (q_i + 4) + (q_j + 4) * 9;
            if (abs(q_i) > q_W || q_j < -q_R || q_j > q_W) { q_P[q_ix] = vec3(0.0); q_C[q_ix] = vec3(0.0); continue; }
            PlxPt q_pt = plx_point(q_cell + vec2(float(q_i), float(q_j)), q_k, q_s, q_sh);
            q_P[q_ix] = vec3(q_pt.p, q_pt.on); q_C[q_ix] = q_pt.col;
        }
        int q_cm0 = int(colorMode + 0.5);
        for (int q_j = -2; q_j <= 2; ++q_j) for (int q_i = -2; q_i <= 2; ++q_i) {
            if (abs(q_i) > q_R || abs(q_j) > q_R) continue;
            int q_ia = (q_i + 4) + (q_j + 4) * 9;
            vec3 q_A = q_P[q_ia];
            if (q_A.z < 0.5) continue;
            vec3 q_acol = q_C[q_ia];
            vec2 q_c = q_cell + vec2(float(q_i), float(q_j));
            // point
            float q_dp = length(q_p - q_A.xy);
            vec3 q_pc = q_cm0 == 1 ? q_acol : px_tolin(pointColor.rgb);
            if (q_cm0 >= 2) q_pc = plx_colour(q_acol, q_acol, 0.0, q_z, 0.0);
            float q_cov = (1.0 - smoothstep(q_pr - 0.8 - q_blur * 0.8, q_pr + 0.4, q_dp)) * q_pop;
            q_cov += exp(-q_dp / max(glowRadius * px_k() * q_sc, 0.5)) * glow * 0.01 * pointOpacity * 0.01;
            q_acc += q_pc * q_cov * q_fade; q_aa = max(q_aa, min(q_cov, 1.0) * q_fade);
            // links: half-neighbourhood so every pair is visited once
            for (int q_l = 0; q_l < 12; ++q_l) {
                ivec2 q_o;
                if (q_l == 0) q_o = ivec2(1, 0); else if (q_l == 1) q_o = ivec2(0, 1);
                else if (q_l == 2) q_o = ivec2(1, 1); else if (q_l == 3) q_o = ivec2(-1, 1);
                else if (q_l == 4) q_o = ivec2(2, 0); else if (q_l == 5) q_o = ivec2(0, 2);
                else if (q_l == 6) q_o = ivec2(2, 1); else if (q_l == 7) q_o = ivec2(1, 2);
                else if (q_l == 8) q_o = ivec2(-1, 2); else if (q_l == 9) q_o = ivec2(-2, 1);
                else if (q_l == 10) q_o = ivec2(2, 2); else q_o = ivec2(-2, 2);
                if (q_R < 2 && q_l >= 4) break;
                int q_ib = (q_i + q_o.x + 4) + (q_j + q_o.y + 4) * 9;
                vec3 q_B = q_P[q_ib];
                if (q_B.z < 0.5) continue;
                float q_len = length(q_B.xy - q_A.xy);
                if (q_len > q_md) continue;
                float q_t;
                float q_d = plx_seg(q_p, q_A.xy, q_B.xy, q_t);
                if (q_d > q_lw + 2.0 + glowRadius * px_k() * 3.0 * step(0.001, glow)) continue;
                float q_fall = pow(1.0 - q_len / q_md, max(falloff, 0.05));
                float q_lc = (1.0 - smoothstep(q_lw - 0.7 - q_blur * 0.8, q_lw + 0.5, q_d)) * q_lop * q_fall;
                q_lc += exp(-q_d / max(glowRadius * px_k() * q_sc, 0.5)) * glow * 0.005 * q_fall * lineOpacity * 0.01;
                vec3 q_col = plx_colour(q_acol, q_C[q_ib], q_t, q_z, q_len / q_md);
                q_acc += q_col * q_lc * q_fade; q_aa = max(q_aa, min(q_lc, 1.0) * q_fade);
            }
            // facets: the two lattice triangles of this cell
            if (facetOpacity > 0.0) {
                int q_ib = q_ia + 1, q_id = q_ia + 9, q_ie = q_ia + 10;
                for (int q_tt = 0; q_tt < 2; ++q_tt) {
                    vec3 q_X = q_tt == 0 ? q_A : q_P[q_ib];
                    vec3 q_Y = q_tt == 0 ? q_P[q_ib] : q_P[q_ie];
                    vec3 q_Wp = q_P[q_id];
                    if (q_X.z * q_Y.z * q_Wp.z < 0.5) continue;
                    float q_m = max(max(length(q_X.xy - q_Y.xy), length(q_Y.xy - q_Wp.xy)), length(q_Wp.xy - q_X.xy));
                    if (q_m > q_md) continue;
                    if (plx_tri(q_p, q_X.xy, q_Y.xy, q_Wp.xy) < 0.5) continue;
                    float q_h = q_hash1(vec3(q_c, float(q_tt) + float(q_k) * 5.0 + seed));
                    if (q_h > facetDensity * 0.01) continue;
                    vec3 q_avg = (q_acol + q_C[q_ib] + q_C[q_id]) / 3.0;
                    vec3 q_fc = plx_colour(q_avg, q_avg, 0.0, q_z, q_m / q_md);
                    float q_fo = facetOpacity * 0.01 * pow(1.0 - q_m / q_md, max(falloff * 0.5, 0.05)) * (0.6 + 0.4 * q_h);
                    q_acc += q_fc * q_fo * q_fade; q_aa = max(q_aa, q_fo * q_fade);
                }
            }
        }
    }
    q_acc *= intensity * 0.01;
    q_aa = clamp(q_aa, 0.0, 1.0);
    vec4 q_net = vec4(q_acc, q_aa);
    int q_cm = int(composite + 0.5);
    vec4 q_out;
    if (q_cm == 0) q_out = vec4(q_src.rgb + q_acc, max(q_src.a, q_aa));             // add over layer
    else if (q_cm == 1) q_out = vec4(q_acc, 1.0) + vec4(px_tolin(bgColor.rgb), 0.0) * (1.0 - q_aa);
    else q_out = q_net;                                                            // network alone
    return mix(q_src, q_out, mixAmount * 0.01);
}
"""


def plexus():
    g = G()
    g.final(PLX)
    params = [
        E("emitter", "Points From", ["Whole Frame", "Circle", "Ring", "Layer Alpha", "Layer Luminance", "Other Layer"], 0),
        LI("emitLayer", "Emitter Layer"),
        F("emitThreshold", "Emitter Threshold (%)", 40, 0, 100),
        B("invertEmitter", "Invert Emitter", False),
        PT("center", "Centre", (0.5, 0.5)),
        F("radius", "Radius (px)", 380, 1, 4000), F("ringWidth", "Ring Width (px)", 160, 1, 2000),
        F("spacing", "Point Spacing (px)", 70, 8, 600),
        F("density", "Point Density (%)", 85, 0, 100),
        F("jitter", "Jitter (%)", 85, 0, 100),
        I("planes", "Depth Planes", 3, 1, 3),
        F("depthSpread", "Depth Spread (%)", 60, 0, 200),
        A("rotation", "Rotation", 0),
        F("orbitX", "Camera Orbit X (deg)", 0, -90, 90), F("orbitY", "Camera Orbit Y (deg)", 0, -90, 90),
        F("moveAmount", "Drift (px)", 20, 0, 400), F("moveSpeed", "Drift Speed", 0.3, 0, 10),
        I("reach", "Connection Reach (cells)", 2, 1, 2),
        F("maxDistance", "Maximum Distance (px)", 150, 1, 2000),
        F("falloff", "Line Falloff", 1.2, 0.05, 8),
        F("lineWidth", "Line Width (px)", 1.2, 0.1, 30), F("lineOpacity", "Line Opacity (%)", 80, 0, 100),
        F("pointSize", "Point Radius (px)", 2.5, 0, 60), F("pointOpacity", "Point Opacity (%)", 100, 0, 100),
        F("facetOpacity", "Facet Opacity (%)", 0, 0, 100), F("facetDensity", "Facet Density (%)", 40, 0, 100),
        F("glow", "Glow (%)", 25, 0, 400), F("glowRadius", "Glow Radius (px)", 4, 0.5, 100),
        E("colorMode", "Colour", ["Solid", "From Layer", "Gradient By Depth", "Gradient By Length"], 0),
        C("lineColor", "Line Colour", "#8FD3FF"), C("pointColor", "Point Colour", "#FFFFFF"),
        GR("depthGradient", "Gradient"),
        F("focus", "Focal Plane (%)", 0, -100, 100), F("aperture", "Depth Of Field (px)", 3, 0, 60),
        F("depthFade", "Depth Fade (%)", 30, 0, 100),
        F("intensity", "Intensity (%)", 100, 0, 1000),
        E("composite", "Composite", ["Add Over Layer", "On Background", "Network Only"], 1),
        C("bgColor", "Background", "#05070D"),
        I("seed", "Random Seed", 1, 0, 9999),
        F("mixAmount", "Mix (%)", 100, 0, 100),
    ]
    presets = [
        {"name": "Network", "set": {}},
        {"name": "Dense Web", "set": {"spacing": 40, "maxDistance": 90, "lineWidth": 0.8, "pointSize": 1.5}},
        {"name": "Facets", "set": {"facetOpacity": 35, "facetDensity": 60, "lineOpacity": 50, "colorMode": 2}},
        {"name": "Logo Network", "set": {"emitter": 4, "emitThreshold": 50, "spacing": 30, "maxDistance": 60,
                                           "planes": 1, "composite": 1}},
        {"name": "Plexus Sphere Ring", "set": {"emitter": 2, "radius": 350, "ringWidth": 220, "spacing": 36,
                                                 "maxDistance": 80}},
        {"name": "Coloured From Footage", "set": {"colorMode": 1, "composite": 1, "spacing": 32, "maxDistance": 70,
                                                    "lineWidth": 1.5, "pointSize": 2}},
        {"name": "Deep Space Bokeh", "set": {"aperture": 12, "focus": -100, "depthSpread": 150, "glow": 60}},
        {"name": "Orbiting Camera", "set": {"orbitY": 30, "orbitX": 12, "depthSpread": 120}},
        {"name": "Over Footage", "set": {"composite": 0, "lineOpacity": 60, "glow": 40}},
        {"name": "Long Connections", "set": {"spacing": 110, "maxDistance": 320, "falloff": 2.5, "pointSize": 4}},
        {"name": "Golden Lines", "set": {"lineColor": "#FFC46B", "pointColor": "#FFF1C9", "glow": 70, "falloff": 2}},
    ]
    return fx("plexus", "Plexus", "Plexus", "Generate",
              "Point-and-line networks in 2.5D: up to three depth planes of jittered points (from the frame, a circle,"
              " a ring, layer alpha / luminance or another layer), noise drift, camera orbit parallax, links to lattice"
              " neighbours within a maximum distance with falloff, facets, points with glow, depth of field and depth"
              " fade, solid / layer / gradient colours and add, background or network-only composites.",
              params, g.passes, presets=presets)


# ======================================================================== Aura
AUR = PX + r"""
vec3 au_rot(vec3 q_p, vec3 q_a) {
    float q_c = cos(q_a.x), q_s = sin(q_a.x);
    q_p = vec3(q_p.x, q_c * q_p.y - q_s * q_p.z, q_s * q_p.y + q_c * q_p.z);
    q_c = cos(q_a.y); q_s = sin(q_a.y);
    q_p = vec3(q_c * q_p.x + q_s * q_p.z, q_p.y, -q_s * q_p.x + q_c * q_p.z);
    q_c = cos(q_a.z); q_s = sin(q_a.z);
    return vec3(q_c * q_p.x - q_s * q_p.y, q_s * q_p.x + q_c * q_p.y, q_p.z);
}
// point on curve q_i (0..1 across curves) at parameter q_u (0..1 along), unit-ish space
vec3 au_curve(float q_i, float q_u, int q_n) {
    int q_s = int(shape + 0.5);
    float q_tau = 6.28318531;
    float q_tw = twist * 0.01745329;
    float q_h = heightP * 0.01;
    if (q_s == 0) {                                  // stacked rings
        float q_y = (q_i - 0.5) * 2.0 * q_h;
        float q_a = q_u * q_tau + q_i * q_tw;
        return vec3(cos(q_a), q_y, sin(q_a));
    }
    if (q_s == 1) {                                  // sphere latitudes
        float q_ph = (q_i * 0.9 + 0.05) * 3.14159265;
        float q_a = q_u * q_tau + q_i * q_tw;
        return vec3(sin(q_ph) * cos(q_a), cos(q_ph), sin(q_ph) * sin(q_a));
    }
    if (q_s == 2) {                                  // sphere meridians
        float q_a = q_i * 3.14159265 + q_u * q_tw;
        float q_ph = q_u * q_tau;
        return vec3(sin(q_ph) * cos(q_a), cos(q_ph), sin(q_ph) * sin(q_a));
    }
    if (q_s == 3) {                                  // helix spirals
        float q_a = q_u * q_tau * turns + q_i * q_tau;
        return vec3(cos(q_a), (q_u - 0.5) * 2.0 * q_h, sin(q_a));
    }
    if (q_s == 4) {                                  // torus knots (p, q) offset per curve
        float q_t = q_u * q_tau;
        float q_pp = knotP, q_qq = knotQ;
        float q_r = 0.65 + 0.3 * cos(q_qq * q_t + q_i * q_tau / max(float(q_n), 1.0) * 0.5);
        return vec3(q_r * cos(q_pp * q_t), 0.3 * sin(q_qq * q_t + q_i * q_tw), q_r * sin(q_pp * q_t));
    }
    if (q_s == 5) {                                  // lissajous loops
        float q_t = q_u * q_tau;
        float q_ph = q_i * q_tau * 0.5 + q_tw * q_i;
        return vec3(sin(knotP * q_t + q_ph), sin(knotQ * q_t) * q_h, sin((knotP + knotQ) * 0.5 * q_t + q_ph * 0.5));
    }
    if (q_s == 6) {                                  // starburst rays from the centre
        vec3 q_d = normalize(q_hash3(vec3(q_i * 97.0, 1.0, seed)) - 0.5);
        return q_d * mix(innerRadius * 0.01, 1.0, q_u);
    }
    if (q_s == 7) {                                  // cube wireframe: 12 edges
        float q_e = floor(q_i * 12.0 - 1e-4);
        vec3 q_a, q_b;
        int q_ax = int(q_e / 4.0);
        float q_k = mod(q_e, 4.0);
        vec2 q_o = vec2(mod(q_k, 2.0) * 2.0 - 1.0, floor(q_k / 2.0) * 2.0 - 1.0);
        if (q_ax == 0) { q_a = vec3(-1.0, q_o); q_b = vec3(1.0, q_o); }
        else if (q_ax == 1) { q_a = vec3(q_o.x, -1.0, q_o.y); q_b = vec3(q_o.x, 1.0, q_o.y); }
        else { q_a = vec3(q_o, -1.0); q_b = vec3(q_o, 1.0); }
        return mix(q_a, q_b, q_u) * 0.6;
    }
    // wave grid: lines along x, displaced by a travelling wave
    float q_z = (q_i - 0.5) * 2.0;
    float q_x = (q_u - 0.5) * 2.0;
    float q_t = aurea.time.x * waveSpeed;
    return vec3(q_x, sin(q_x * 3.0 * turns + q_t) * cos(q_z * 2.0 + q_t * 0.7) * q_h * 0.3, q_z);
}
vec3 au_world(float q_i, float q_u, int q_n) {
    vec3 q_p = au_curve(q_i, q_u, q_n) * vec3(scaleX, scaleY, scaleZ) * 0.01;
    if (turbulence > 0.0) {
        float q_t = aurea.time.x * turbSpeed;
        vec3 q_s = q_p * turbScale;
        q_p += vec3(q_noise(vec3(q_s.xy, q_s.z + q_t)), q_noise(vec3(q_s.yz + 4.1, q_s.x + q_t)),
                    q_noise(vec3(q_s.zx + 9.3, q_s.y + q_t))) * turbulence * 0.01;
    }
    vec3 q_a = vec3(rotX, rotY, rotZ) + vec3(spinX, spinY, spinZ) * 0.01745329 * aurea.time.x;
    return au_rot(q_p, q_a);
}
vec3 au_project(vec3 q_w) {        // -> layer px and depth (camera distance)
    float q_d = camDistance * 0.01 + 1e-3;
    float q_z = q_d - q_w.z;
    float q_f = 1.0 / tan(max(fov, 5.0) * 0.5 * 0.01745329);
    vec2 q_s = q_w.xy * q_f / max(q_z, 0.05);
    vec2 q_px = px_pt(center) + vec2(q_s.x, -q_s.y) * aurea.layer.y * 0.5 * size * 0.01;
    return vec3(q_px, q_z);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_p = px_px(uv);
    int q_n = int(count + 0.5);
    int q_m = int(segments + 0.5);
    if (int(shape + 0.5) == 7) q_n = 12;
    vec3 q_acc = vec3(0.0);
    float q_cov = 0.0;
    float q_fd = camDistance * 0.01 * focusDistance * 0.01;
    for (int q_c = 0; q_c < 64; ++q_c) {
        if (q_c >= q_n) break;
        float q_i = q_n > 1 ? (float(q_c) + (int(shape + 0.5) == 7 ? 0.5 : 0.0)) / float(q_n - (int(shape + 0.5) == 7 ? 0 : 1)) : 0.5;
        if (int(shape + 0.5) == 7) q_i = (float(q_c) + 0.5) / 12.0;
        vec3 q_a = au_project(au_world(q_i, 0.0, q_n));
        // nearest point of this curve to the pixel (one shading per curve: no bright joints)
        float q_bd = 1e9, q_bz = 1.0, q_bu = 0.0;
        for (int q_s = 1; q_s <= 160; ++q_s) {
            if (q_s > q_m) break;
            float q_u = float(q_s) / float(q_m);
            vec3 q_b = au_project(au_world(q_i, q_u, q_n));
            vec2 q_ab = q_b.xy - q_a.xy;
            float q_t = clamp(dot(q_p - q_a.xy, q_ab) / max(dot(q_ab, q_ab), 1e-6), 0.0, 1.0);
            float q_d = length(q_p - q_a.xy - q_ab * q_t);
            float q_z = mix(q_a.z, q_b.z, q_t);
            // compare in units of the local line width so a near thick part wins over a far thin one
            float q_wl = lineWidth * px_k() / max(q_z, 0.1) * 0.5 + abs(q_z - q_fd) * aperture * px_k();
            if (q_z > 0.05 && q_d / max(q_wl, 0.3) < q_bd / max(lineWidth * px_k() / max(q_bz, 0.1) * 0.5 + abs(q_bz - q_fd) * aperture * px_k(), 0.3)) {
                q_bd = q_d; q_bz = q_z; q_bu = mix(float(q_s - 1), float(q_s), q_t) / float(q_m);
            }
            q_a = q_b;
        }
        if (q_bd > 1e8) continue;
        float q_bl = abs(q_bz - q_fd) * aperture * px_k();
        float q_w0 = lineWidth * px_k() / max(q_bz, 0.1) * 0.5;
        float q_w = q_w0 + q_bl;
        float q_op = clamp((q_w0 + 0.7) / (q_w + 0.7), 0.03, 1.0);
        float q_l = (1.0 - smoothstep(q_w - 0.7 - q_bl * 0.8, q_w + 0.5, q_bd)) * q_op;
        q_l += exp(-q_bd / max(glowRadius * px_k(), 0.3)) * glow * 0.01 * q_op;
        float q_df = exp(-max(q_bz - camDistance * 0.01, 0.0) * depthFade * 0.01);
        float q_gt = int(colorAlong + 0.5) == 0 ? q_bu : q_i;
        vec3 q_col = int(colorMode + 0.5) == 0 ? mix(px_tolin(colorA.rgb), px_tolin(colorB.rgb), clamp(q_gt, 0.0, 1.0))
                                               : px_tolin(auraGradient(clamp(q_gt, 0.0, 1.0)).rgb);
        q_acc += q_col * q_l * q_df * lineOpacity * 0.01;
        q_cov = max(q_cov, min(q_l, 1.0) * q_df * lineOpacity * 0.01);
    }
    q_acc *= intensity * 0.01;
    int q_cm = int(composite + 0.5);
    vec4 q_out;
    if (q_cm == 0) q_out = vec4(q_src.rgb + q_acc, max(q_src.a, clamp(q_cov, 0.0, 1.0)));
    else if (q_cm == 1) q_out = vec4(q_acc + px_tolin(bgColor.rgb) * (1.0 - clamp(q_cov, 0.0, 1.0)), 1.0);
    else q_out = vec4(q_acc, clamp(q_cov, 0.0, 1.0));
    return mix(q_src, q_out, mixAmount * 0.01);
}
"""


def aura():
    g = G()
    g.final(AUR)
    params = [
        E("shape", "Geometry", ["Rings", "Sphere Latitudes", "Sphere Meridians", "Helix", "Torus Knot", "Lissajous",
                                "Starburst", "Cube", "Wave Grid"], 0),
        I("count", "Curves", 16, 1, 64),
        I("segments", "Segments Per Curve", 64, 4, 160),
        F("heightP", "Height (%)", 60, 0, 400),
        F("twist", "Twist (deg)", 0, -720, 720),
        F("turns", "Turns", 2, 0.1, 20),
        F("knotP", "Knot / Lissajous P", 2, 1, 12), F("knotQ", "Knot / Lissajous Q", 3, 1, 12),
        F("innerRadius", "Inner Radius (%)", 15, 0, 100),
        F("scaleX", "Scale X (%)", 100, 0, 400), F("scaleY", "Scale Y (%)", 100, 0, 400), F("scaleZ", "Scale Z (%)", 100, 0, 400),
        A("rotX", "Rotation X", 20), A("rotY", "Rotation Y", 0), A("rotZ", "Rotation Z", 0),
        F("spinX", "Spin X (deg/s)", 0, -360, 360), F("spinY", "Spin Y (deg/s)", 20, -360, 360),
        F("spinZ", "Spin Z (deg/s)", 0, -360, 360),
        F("turbulence", "Turbulence (%)", 0, 0, 200), F("turbScale", "Turbulence Scale", 2, 0.1, 20),
        F("turbSpeed", "Turbulence Speed", 0.3, 0, 10),
        F("waveSpeed", "Wave Speed", 1, 0, 20),
        PT("center", "Position", (0.5, 0.5)),
        F("size", "Size (%)", 70, 1, 400),
        F("camDistance", "Camera Distance (%)", 300, 120, 2000), F("fov", "Field Of View (deg)", 40, 5, 150),
        F("lineWidth", "Line Width (px)", 3, 0.2, 60), F("lineOpacity", "Line Opacity (%)", 90, 0, 100),
        F("glow", "Glow (%)", 30, 0, 400), F("glowRadius", "Glow Radius (px)", 3, 0.3, 100),
        F("focusDistance", "Focus Distance (%)", 100, 10, 300), F("aperture", "Depth Of Field (px)", 6, 0, 100),
        F("depthFade", "Depth Fade (%)", 40, 0, 400),
        E("colorMode", "Colour", ["Two Colours", "Gradient"], 0),
        C("colorA", "Colour A", "#5FE3FF"), C("colorB", "Colour B", "#B45CFF"),
        GR("auraGradient", "Colour Gradient"),
        E("colorAlong", "Gradient", ["Along Curves", "Across Curves"], 1),
        F("intensity", "Intensity (%)", 100, 0, 1000),
        E("composite", "Composite", ["Add Over Layer", "On Background", "Geometry Only"], 1),
        C("bgColor", "Background", "#04050A"),
        I("seed", "Random Seed", 1, 0, 9999),
        F("mixAmount", "Mix (%)", 100, 0, 100),
    ]
    presets = [
        {"name": "Ring Stack", "set": {}},
        {"name": "Wire Globe", "set": {"shape": 1, "count": 14, "rotX": 25}},
        {"name": "Meridian Sphere", "set": {"shape": 2, "count": 18, "spinY": 30}},
        {"name": "Double Helix", "set": {"shape": 3, "count": 2, "turns": 3, "heightP": 120, "lineWidth": 5}},
        {"name": "Torus Knot", "set": {"shape": 4, "count": 3, "knotP": 2, "knotQ": 5, "segments": 160}},
        {"name": "Lissajous Bloom", "set": {"shape": 5, "count": 8, "knotP": 3, "knotQ": 4, "segments": 160,
                                              "colorAlong": 0}},
        {"name": "Starburst", "set": {"shape": 6, "count": 64, "segments": 6, "lineWidth": 2, "glow": 80}},
        {"name": "Spinning Cube", "set": {"shape": 7, "spinX": 25, "spinY": 40, "lineWidth": 5, "glow": 60}},
        {"name": "Wave Grid", "set": {"shape": 8, "count": 24, "segments": 64, "rotX": 60, "heightP": 150,
                                        "turns": 1.5, "scaleX": 180, "scaleZ": 180}},
        {"name": "Twisted Rings", "set": {"twist": 180, "count": 24, "heightP": 90}},
        {"name": "Turbulent Rings", "set": {"turbulence": 25, "turbScale": 3}},
        {"name": "Bokeh Depth", "set": {"aperture": 25, "focusDistance": 80, "shape": 1, "count": 20}},
    ]
    return fx("aura", "Aura", "Aura", "Generate",
              "Procedural 3D geometry: rings, sphere latitudes and meridians, helices, torus knots, Lissajous loops,"
              " starbursts, a cube wireframe and a wave grid, with curve count, segments, height, twist, turns, scale,"
              " rotation and spin, turbulent displacement, a perspective camera, soft lines with depth-of-field"
              " widening, glow and depth fade, and a gradient along or across the curves.",
              params, g.passes, presets=presets)


EFFECTS = [plexus(), aura()]
