"""Pixel Sorter Studio Glasswork and HydroChrome counterparts.

Glasswork: patterned glass in front of the footage. Eleven glass patterns (fluted, reeded, wavy, grid tiles, hex
cells, bubbles, shards, frosted, ripple, prism stripes, diamond) are height fields with per-element ids; the surface
gradient bends the view (refraction in px, per-channel dispersion), a pre-blurred copy gives frosted glass, and the
normal drives specular, fresnel sheen, groove shadows, tint and per-element variation. The glass can refract the
layer itself or another layer.

HydroChrome: liquid chrome. A height field from the footage's blurred luminance (chromify) and / or a domain-warped
flowing noise (abstract flows) is turned into normals; the reflected view looks up an environment (studio, sky
horizon, iridescent thin film, the footage itself, or another layer), with fresnel, sun specular, contrast, tint
and edge darkening.
"""
from lib import F, I, A, PT, C, B, E, LI, vis
from px_common import G, PX, fx, dir_gauss

GCOMMON = PX + r"""
vec2 gw_rot(vec2 q_p, float q_a) { return px_rot(q_p, q_a); }
float gw_h1(vec2 q_c) { return q_hash1(vec3(q_c, seed + 2.3)); }
vec2 gw_h2(vec2 q_c) { return vec2(q_hash1(vec3(q_c, seed + 5.1)), q_hash1(vec3(q_c.yx, seed + 8.7))); }
float gw_prof(float q_t) {                  // element profile 0..1 across, shaped by Profile
    float q_x = clamp(q_t, 0.0, 1.0) * 2.0 - 1.0;
    int q_m = int(profile + 0.5);
    if (q_m == 0) return sqrt(max(1.0 - q_x * q_x, 0.0));                 // round (cylinder)
    if (q_m == 1) return 1.0 - abs(q_x);                                     // V
    if (q_m == 2) return 0.5 + 0.5 * cos(q_x * 3.14159265);                 // soft
    return clamp((1.0 - abs(q_x)) * 4.0, 0.0, 1.0);                          // flat with bevelled edges
}
// glass height at layer px: x = height (0..1), y = distance to element edge (0..1, 0 at the groove), z = element id
vec3 gw_pattern(vec2 q_p) {
    float q_s = max(cellSize * px_k(), 2.0);
    vec2 q_c = q_p - px_pt(center);
    if (warpAmount > 0.0) {
        vec2 q_wp = q_c / max(warpScale * px_k(), 1.0);
        q_c += vec2(q_noise(vec3(q_wp, 1.3 + aurea.time.x * warpSpeed)), q_noise(vec3(q_wp + 7.1, 4.2 + aurea.time.x * warpSpeed))) * warpAmount * px_k();
    }
    q_c = gw_rot(q_c, -patternAngle);
    q_c.x += aurea.time.x * scrollSpeed * px_k();
    int q_m = int(pattern + 0.5);
    float q_gap = clamp(grooveWidth * 0.01, 0.0, 0.9);
    if (q_m <= 2 || q_m == 9) {                                   // ribs: fluted, reeded, wavy, prism
        float q_x = q_c.x / q_s;
        if (q_m == 2) q_x += 0.35 * sin(q_c.y / q_s * 0.9);
        float q_i = floor(q_x), q_f = fract(q_x);
        float q_t = (q_f - q_gap * 0.5) / max(1.0 - q_gap, 0.01);
        float q_h = q_m == 9 ? clamp(q_t, 0.0, 1.0) : (q_m == 1 ? 1.0 - abs(clamp(q_t, 0.0, 1.0) * 2.0 - 1.0) : gw_prof(q_t));
        float q_e = min(q_t, 1.0 - q_t) * 2.0;
        return vec3(q_h, clamp(q_e, 0.0, 1.0), q_i);
    }
    if (q_m == 3 || q_m == 10) {                                  // grid tiles, diamond
        vec2 q_g = q_m == 10 ? gw_rot(q_c, 0.78539816) / (q_s * 0.7071) : q_c / q_s;
        vec2 q_i = floor(q_g), q_f = fract(q_g);
        vec2 q_t = (q_f - q_gap * 0.5) / max(1.0 - q_gap, 0.01);
        float q_h = q_m == 10 ? min(1.0 - abs(clamp(q_t.x, 0.0, 1.0) * 2.0 - 1.0), 1.0 - abs(clamp(q_t.y, 0.0, 1.0) * 2.0 - 1.0))
                              : gw_prof(q_t.x) * gw_prof(q_t.y);
        float q_e = min(min(q_t.x, 1.0 - q_t.x), min(q_t.y, 1.0 - q_t.y)) * 2.0;
        return vec3(q_h, clamp(q_e, 0.0, 1.0), q_i.x + q_i.y * 101.0);
    }
    if (q_m == 4) {                                                // hex cells
        vec2 q_g = q_c / q_s;
        vec2 q_r = vec2(1.0, 1.7320508);
        vec2 q_a = mod(q_g, q_r) - q_r * 0.5, q_b = mod(q_g - q_r * 0.5, q_r) - q_r * 0.5;
        vec2 q_l = dot(q_a, q_a) < dot(q_b, q_b) ? q_a : q_b;
        vec2 q_id = q_g - q_l;
        vec2 q_ab = abs(q_l);
        float q_hd = max(dot(q_ab, normalize(vec2(1.0, 1.7320508))), q_ab.x) * 2.0;   // 0 centre .. 1 edge
        float q_t = clamp(q_hd / max(1.0 - q_gap, 0.01), 0.0, 1.0);
        return vec3(gw_prof(0.5 + 0.5 * q_t), 1.0 - q_t, floor(q_id.x * 7.0) + floor(q_id.y * 13.0) * 31.0);
    }
    if (q_m == 5 || q_m == 6) {                                    // bubbles, shards (voronoi)
        vec2 q_g = q_c / q_s;
        vec2 q_i = floor(q_g);
        float q_d1 = 1e9, q_d2 = 1e9; vec2 q_best = vec2(0.0), q_bo = vec2(0.0);
        for (int q_y = -1; q_y <= 1; ++q_y) for (int q_x = -1; q_x <= 1; ++q_x) {
            vec2 q_n = q_i + vec2(q_x, q_y);
            vec2 q_o = q_n + 0.5 + (gw_h2(q_n) - 0.5) * randomness * 0.01;
            float q_d = length(q_g - q_o);
            if (q_d < q_d1) { q_d2 = q_d1; q_d1 = q_d; q_best = q_n; q_bo = q_o; } else if (q_d < q_d2) q_d2 = q_d;
        }
        float q_e = clamp((q_d2 - q_d1) * 1.2, 0.0, 1.0);
        if (q_m == 5) {
            float q_r = 0.5 + 0.35 * (gw_h1(q_best) - 0.5) * randomness * 0.01;
            float q_t = q_d1 / max(q_r * (1.0 - q_gap), 0.05);
            return vec3(sqrt(max(1.0 - q_t * q_t, 0.0)), clamp(1.0 - q_t, 0.0, 1.0), q_best.x + q_best.y * 101.0);
        }
        vec2 q_tilt = (gw_h2(q_best + 3.0) - 0.5) * 2.0;           // each shard is a tilted flat facet
        float q_h = 0.5 + dot(q_tilt, q_g - q_bo) * 0.5;
        return vec3(q_h, clamp(q_e / max(q_gap * 2.0, 0.02), 0.0, 1.0), q_best.x + q_best.y * 101.0);
    }
    if (q_m == 7) {                                                // frosted (fine noise relief)
        vec2 q_g = q_c / (q_s * 0.25);
        float q_h = q_fbm(vec3(q_g, 3.3), 4, 0.55, 2.1);
        return vec3(q_h, 1.0, 0.0);
    }
    // ripple: concentric rings
    float q_r = length(q_c) / q_s;
    float q_i = floor(q_r), q_f = fract(q_r);
    float q_t = (q_f - q_gap * 0.5) / max(1.0 - q_gap, 0.01);
    return vec3(gw_prof(q_t), clamp(min(q_t, 1.0 - q_t) * 2.0, 0.0, 1.0), q_i);
}
"""

GW_FINAL = GCOMMON + r"""
vec4 gw_bg(vec2 q_p, float q_blur) {
    vec4 q_a, q_b;
    q_p = clamp(q_p, vec2(0.5), aurea.layer.xy - 0.5);          // edge pixels repeat instead of going transparent
    if (bgLayer_connected) {
        q_a = texture(bgLayer, aurea_layer_uv(px_uv(q_p)));
        return q_a;
    }
    q_a = texture(aurea_source, px_uv(q_p));
    q_b = texture(gwbb, px_uv(q_p));
    return mix(q_a, q_b, q_blur);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_p = px_px(uv);
    float q_e = 1.0;
    vec3 q_h0 = gw_pattern(q_p);
    float q_hx = gw_pattern(q_p + vec2(q_e, 0.0)).x, q_hy = gw_pattern(q_p + vec2(0.0, q_e)).x;
    vec2 q_gr = vec2(q_hx - q_h0.x, q_hy - q_h0.x) / q_e;                 // per layer px
    // shards: flat facets have no curvature; use the facet tilt directly, ignore jumps across borders
    float q_s = max(cellSize * px_k(), 2.0);
    q_gr *= q_s;                                                            // per element width
    q_gr = clamp(q_gr, vec2(-8.0), vec2(8.0));
    float q_var = (q_hash1(vec3(q_h0.z, 1.0, seed)) - 0.5) * elementVariation * 0.01;
    vec2 q_off = -q_gr * refraction * px_k() * (1.0 + q_var);
    float q_disp = dispersion * 0.01;
    float q_fr = clamp(frost * 0.01 + q_var * 0.5 * step(0.001, frost), 0.0, 1.0);
    vec4 q_cr = gw_bg(q_p + q_off * (1.0 + q_disp), q_fr);
    vec4 q_cg = gw_bg(q_p + q_off, q_fr);
    vec4 q_cb = gw_bg(q_p + q_off * (1.0 - q_disp), q_fr);
    vec4 q_c = vec4(q_cr.r, q_cg.g, q_cb.b, q_cg.a);
    // tint and per-element brightness variation
    q_c.rgb = mix(q_c.rgb, q_c.rgb * tintColor.rgb, tintAmount * 0.01) * (1.0 + q_var * 0.6);
    // lighting
    vec3 q_n = normalize(vec3(-q_gr * bump * 0.25, 1.0));
    vec3 q_l = normalize(vec3(px_rot(vec2(1.0, 0.0), lightAngle), lightHeight));
    vec3 q_rf = reflect(-q_l, q_n);
    float q_spec = pow(max(q_rf.z, 0.0), max(shininess, 1.0)) * specular * 0.01;
    float q_fres = pow(1.0 - clamp(q_n.z, 0.0, 1.0), 2.0) * fresnel * 0.01;
    float q_groove = (1.0 - smoothstep(0.0, 0.25, q_h0.y)) * grooveShadow * 0.01;
    float q_shade = 1.0 + dot(q_n.xy, q_l.xy) * shading * 0.01;
    q_c.rgb = q_c.rgb * q_shade * (1.0 - q_groove) + (vec3(q_spec) + q_fres * sheenColor.rgb) * q_c.a;
    q_c.rgb = max(q_c.rgb, 0.0);
    vec4 q_out = q_c;
    if (keepAlpha > 0.5) q_out *= q_src.a / max(q_c.a, 1e-4);
    if (viewMode > 0.5) q_out = vec4(vec3(q_h0.x), 1.0);
    return mix(q_src, q_out, mixAmount * 0.01);
}
"""


def glasswork():
    g = G()
    dir_gauss(g, "gwb", "aurea_source", "frostRadius * px_k()", "vec2(1.0, 0.0)", "vec2(0.0, 1.0)", 0.5,
              active="frost > 0.0", prelude=PX)
    g.final(GW_FINAL, ["gwbb"])
    params = [
        E("pattern", "Glass Pattern", ["Fluted", "Reeded", "Wavy", "Grid Tiles", "Hex Cells", "Bubbles", "Shards",
                                       "Frosted", "Ripple", "Prism Stripes", "Diamond"], 0),
        F("cellSize", "Size (px)", 60, 2, 1000),
        A("patternAngle", "Angle", 0),
        PT("center", "Centre", (0.5, 0.5)),
        E("profile", "Profile", ["Round", "V", "Soft", "Flat Bevel"], 0),
        F("grooveWidth", "Groove Width (%)", 4, 0, 90),
        F("randomness", "Randomness (%)", 70, 0, 100),
        F("refraction", "Refraction (px)", 40, -400, 400),
        F("dispersion", "Dispersion (%)", 12, 0, 100),
        F("frost", "Frost (%)", 0, 0, 100),
        F("frostRadius", "Frost Radius (px)", 12, 0, 200),
        F("elementVariation", "Element Variation (%)", 0, 0, 100),
        C("tintColor", "Tint", "#D8F0FF"), F("tintAmount", "Tint Amount (%)", 0, 0, 100),
        F("bump", "Light Bump", 1, 0, 10),
        A("lightAngle", "Light Direction", -135), F("lightHeight", "Light Height", 1.2, 0.05, 5),
        F("specular", "Specular (%)", 35, 0, 400), F("shininess", "Shininess", 40, 1, 400),
        F("fresnel", "Fresnel Sheen (%)", 20, 0, 200), C("sheenColor", "Sheen Colour", "#FFFFFF"),
        F("shading", "Shading (%)", 25, 0, 200),
        F("grooveShadow", "Groove Shadow (%)", 35, 0, 100),
        F("warpAmount", "Warp (px)", 0, 0, 400), F("warpScale", "Warp Scale (px)", 300, 5, 4000),
        F("warpSpeed", "Warp Speed", 0, 0, 10),
        F("scrollSpeed", "Scroll Speed (px/s)", 0, -2000, 2000),
        LI("bgLayer", "Refract Layer (instead of this layer)"),
        I("seed", "Random Seed", 1, 0, 9999),
        B("keepAlpha", "Keep Layer Alpha", False),
        E("viewMode", "View", ["Result", "Glass Height"], 0),
        F("mixAmount", "Mix (%)", 100, 0, 100),
    ]
    presets = [
        {"name": "Fluted Glass", "set": {}},
        {"name": "Thin Reeds", "set": {"pattern": 1, "cellSize": 22, "refraction": 18}},
        {"name": "Wavy Ribs", "set": {"pattern": 2, "cellSize": 50}},
        {"name": "Glass Blocks", "set": {"pattern": 3, "cellSize": 140, "profile": 2, "refraction": 70,
                                           "grooveWidth": 6, "frost": 25}},
        {"name": "Hex Lenses", "set": {"pattern": 4, "cellSize": 70, "refraction": 60}},
        {"name": "Bubble Wrap", "set": {"pattern": 5, "cellSize": 80, "refraction": 50, "specular": 90}},
        {"name": "Shattered", "set": {"pattern": 6, "cellSize": 160, "refraction": 60, "grooveWidth": 2,
                                        "elementVariation": 40, "dispersion": 25}},
        {"name": "Frosted Pane", "set": {"pattern": 7, "cellSize": 80, "refraction": 12, "frost": 80,
                                           "frostRadius": 18, "specular": 5}},
        {"name": "Ripple Lens", "set": {"pattern": 8, "cellSize": 45, "refraction": 30}},
        {"name": "Prism Stripes", "set": {"pattern": 9, "cellSize": 90, "refraction": 60, "dispersion": 60}},
        {"name": "Diamond Cut", "set": {"pattern": 10, "cellSize": 90, "refraction": 50, "specular": 120}},
        {"name": "Diagonal Flutes", "set": {"patternAngle": 30, "cellSize": 40}},
        {"name": "Moving Shower Glass", "set": {"pattern": 2, "warpAmount": 40, "warpSpeed": 0.6, "frost": 35}},
    ]
    return fx("glasswork", "Glasswork", "Glasswork", "Distort",
              "Patterned glass over the footage: fluted, reeded, wavy, grid tiles, hex cells, bubbles, shards,"
              " frosted, ripple, prism stripes and diamond height fields with round / V / soft / bevel profiles and"
              " grooves; refraction with RGB dispersion, frost from a pre-blurred copy, per-element variation, tint,"
              " specular, fresnel sheen, shading and groove shadows, warp and scroll animation, optional refraction of"
              " another layer.",
              params, g.passes, presets=presets)


HC_FINAL = PX + r"""
float hc_flow(vec2 q_p) {                    // flowing domain-warped noise height (abstract liquid)
    float q_t = aurea.time.x * flowSpeed;
    vec2 q_s = q_p / max(flowScale * px_k(), 1.0);
    vec2 q_w = vec2(q_fbm(vec3(q_s, q_t * 0.3), 4, 0.5, 2.0), q_fbm(vec3(q_s + 5.2, q_t * 0.3 + 1.7), 4, 0.5, 2.0));
    vec2 q_w2 = vec2(q_fbm(vec3(q_s + q_w * turbulence * 0.04 + 1.7, q_t * 0.2), 4, 0.5, 2.0),
                     q_fbm(vec3(q_s + q_w * turbulence * 0.04 + 9.2, q_t * 0.2 + 3.1), 4, 0.5, 2.0));
    return q_fbm(vec3(q_s + q_w2 * turbulence * 0.04, q_t * 0.15 + 7.0), 5, 0.5, 2.0);
}
float hc_height(vec2 q_p) {
    float q_h = 0.0;
    int q_m = int(mode + 0.5);
    if (q_m != 1) {
        vec4 q_c = texture(hcbb, px_uv(q_p));
        float q_l = dot(px_tosrgb(aurea_unpremultiply(q_c).rgb), vec3(0.2126, 0.7152, 0.0722)) * q_c.a;
        vec4 q_d = texture(aurea_source, px_uv(q_p));
        float q_ld = dot(px_tosrgb(aurea_unpremultiply(q_d).rgb), vec3(0.2126, 0.7152, 0.0722)) * q_d.a;
        q_h += mix(q_l, q_ld, detail * 0.01) * (invertHeight > 0.5 ? -1.0 : 1.0);
    }
    if (q_m != 0) q_h += hc_flow(q_p) * flowHeight * 0.01;
    return q_h;
}
vec3 hc_env(vec3 q_r, vec2 q_p, float q_hh) {
    int q_e = int(environment + 0.5);
    float q_y = q_r.y - horizonHeight * 0.01;        // the straight-on reflection lands below the horizon
    if (q_e == 0) {                          // studio: sky, sharp horizon line, dark floor, two softboxes
        float q_t = q_y;
        vec3 q_sky = mix(envHorizon.rgb, envTop.rgb, smoothstep(0.0, 0.9, q_t));
        vec3 q_gnd = mix(envHorizon.rgb * 0.6, envBottom.rgb, smoothstep(0.0, -0.7, q_t));
        vec3 q_c = q_t > 0.0 ? q_sky : q_gnd;
        q_c += envHorizon.rgb * exp(-abs(q_t) * 60.0) * 0.8;
        float q_b1 = smoothstep(0.12, 0.0, abs(q_r.x - 0.45)) * smoothstep(0.25, 0.6, q_y);
        float q_b2 = smoothstep(0.08, 0.0, abs(q_r.x + 0.55)) * smoothstep(0.05, 0.4, q_y);
        return q_c + vec3(q_b1 * 1.6 + q_b2 * 0.9);
    }
    if (q_e == 1) {                          // sky gradient chrome
        return q_y > 0.0 ? mix(envHorizon.rgb, envTop.rgb, pow(q_y, 0.6)) : mix(envHorizon.rgb * 0.5, envBottom.rgb, pow(-q_y, 0.5));
    }
    if (q_e == 2) {                          // iridescent thin film: hue from the path length through the film
        float q_c = clamp(q_r.z, 0.0, 1.0);
        float q_d = filmThickness * 0.01 * (1.0 / max(q_c, 0.15)) + q_hh * filmVariation * 0.01;
        vec3 q_ph = vec3(0.0, 0.33, 0.67) + q_d * 3.0;
        return 0.5 + 0.5 * cos(6.28318531 * q_ph) * vec3(1.0) * 0.9 + vec3(0.1) * q_y;
    }
    if (q_e == 3 || (q_e == 4 && !envLayer_connected)) {   // the footage itself, seen in the reflection
        vec2 q_o = q_r.xy * envDistortion * px_k();
        return aurea_unpremultiply(texture(aurea_source, px_uv(clamp(q_p + q_o, vec2(0.0), aurea.layer.xy)))).rgb;
    }
    vec2 q_ll = vec2(atan(q_r.x, q_r.z) / 6.28318531 + 0.5, 0.5 - asin(clamp(q_r.y, -1.0, 1.0)) / 3.14159265);
    return texture(envLayer, aurea_layer_uv(px_uv(q_ll * aurea.layer.xy))).rgb;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_p = px_px(uv);
    float q_e = max(normalStep * px_k(), 0.5);
    float q_h = hc_height(q_p);
    float q_hx = hc_height(q_p + vec2(q_e, 0.0)) - hc_height(q_p - vec2(q_e, 0.0));
    float q_hy = hc_height(q_p + vec2(0.0, q_e)) - hc_height(q_p - vec2(0.0, q_e));
    vec3 q_n = normalize(vec3(-vec2(q_hx, q_hy) * depth * 0.5, 1.0));
    vec3 q_v = vec3(0.0, 0.0, 1.0);
    vec3 q_r = reflect(-q_v, q_n);
    q_r.y = -q_r.y;                                                   // layer y points down; sky is up
    q_r = normalize(vec3(gw_rotv(q_r.xy, envRotation), q_r.z));
    vec3 q_env = hc_env(q_r, q_p, q_h);
    float q_fres = mix(0.6, 1.0, pow(1.0 - q_n.z, 1.5)) ;
    q_fres = mix(1.0, q_fres, fresnel * 0.01);
    vec3 q_l = normalize(vec3(px_rot(vec2(1.0, 0.0), lightAngle), lightHeight));
    float q_sp = pow(max(dot(reflect(-q_l, q_n), q_v), 0.0), max(shininess, 1.0)) * specular * 0.01;
    vec3 q_c = q_env * q_fres * chromeTint.rgb + q_sp;
    q_c = (q_c - 0.5) * contrast * 0.01 + 0.5;
    float q_edge = 1.0 - pow(clamp(q_n.z, 0.0, 1.0), 4.0);
    q_c *= 1.0 - q_edge * edgeDark * 0.01;
    q_c = max(q_c, 0.0);
    // keep footage colour
    vec3 q_fc = aurea_unpremultiply(q_src).rgb;
    q_c = mix(q_c, q_c * q_fc * 2.0, colorFromFootage * 0.01);
    float q_a = int(mode + 0.5) == 1 && abstractFill > 0.5 ? 1.0 : q_src.a;
    vec4 q_out = vec4(q_c * q_a, q_a);
    if (viewMode > 0.5) q_out = vec4(q_n * 0.5 + 0.5, 1.0);
    return mix(q_src, q_out, mixAmount * 0.01);
}
""".replace("gw_rotv", "px_rot")


def hydrochrome():
    g = G()
    dir_gauss(g, "hcb", "aurea_source", "smoothness * px_k()", "vec2(1.0, 0.0)", "vec2(0.0, 1.0)", 0.5, prelude=PX)
    g.final(HC_FINAL, ["hcbb"])
    params = [
        E("mode", "Mode", ["Chromify Footage", "Abstract Flow", "Footage + Flow"], 0),
        F("smoothness", "Liquid Smoothness (px)", 14, 0, 300),
        F("detail", "Detail (%)", 15, 0, 100),
        F("depth", "Depth", 18, 0, 200),
        F("normalStep", "Normal Scale (px)", 2, 0.5, 30),
        B("invertHeight", "Invert Height", False),
        F("flowHeight", "Flow Height (%)", 60, 0, 400),
        F("flowScale", "Flow Scale (px)", 420, 10, 4000),
        F("turbulence", "Turbulence", 40, 0, 200),
        F("flowSpeed", "Flow Speed", 0.25, 0, 5),
        E("environment", "Environment", ["Studio", "Sky Chrome", "Iridescent", "Footage", "Layer"], 0),
        LI("envLayer", "Environment Layer"),
        C("envTop", "Sky", "#DDE8F5"), C("envHorizon", "Horizon", "#FFFFFF"), C("envBottom", "Ground", "#16110D"),
        A("envRotation", "Environment Rotation", 0),
        F("envDistortion", "Reflection Distortion (px)", 120, 0, 2000),
        F("filmThickness", "Film Thickness (%)", 45, 0, 300),
        F("filmVariation", "Film Variation (%)", 120, 0, 1000),
        F("horizonHeight", "Horizon Height (%)", 30, -100, 100),
        C("chromeTint", "Chrome Tint", "#FFFFFF"),
        F("fresnel", "Fresnel (%)", 60, 0, 100),
        A("lightAngle", "Light Direction", -135), F("lightHeight", "Light Height", 1.0, 0.05, 5),
        F("specular", "Specular (%)", 60, 0, 500), F("shininess", "Shininess", 60, 1, 500),
        F("contrast", "Contrast (%)", 115, 0, 300),
        F("edgeDark", "Edge Darkening (%)", 25, 0, 100),
        F("colorFromFootage", "Footage Colour (%)", 0, 0, 100),
        B("abstractFill", "Fill Frame (abstract)", True),
        E("viewMode", "View", ["Result", "Normals"], 0),
        F("mixAmount", "Mix (%)", 100, 0, 100),
    ]
    presets = [
        {"name": "Liquid Chrome", "set": {}},
        {"name": "Abstract Mercury", "set": {"mode": 1, "flowHeight": 100, "depth": 30}},
        {"name": "Molten Gold", "set": {"chromeTint": "#FFC86B", "envBottom": "#2A1400", "mode": 2, "flowHeight": 35}},
        {"name": "Iridescent Oil", "set": {"environment": 2, "mode": 2, "flowHeight": 40, "filmThickness": 80}},
        {"name": "Sky Chrome Type", "set": {"environment": 1, "smoothness": 8, "depth": 30, "envTop": "#3B7BD9",
                                              "envHorizon": "#F6E6C8", "envBottom": "#2A1D10"}},
        {"name": "Footage Reflection", "set": {"environment": 3, "depth": 25, "envDistortion": 220}},
        {"name": "Soft Liquid", "set": {"smoothness": 40, "detail": 0, "depth": 10, "specular": 30}},
        {"name": "Chrome Waves", "set": {"mode": 1, "flowScale": 900, "turbulence": 90, "depth": 40,
                                           "flowSpeed": 0.5}},
        {"name": "Tinted Chrome", "set": {"colorFromFootage": 70}},
        {"name": "Dark Chrome", "set": {"envTop": "#5A6270", "envHorizon": "#C9D2DF", "envBottom": "#050505",
                                          "contrast": 150}},
    ]
    return fx("hydrochrome", "HydroChrome", "HydroChrome", "Stylize",
              "Liquid chrome: a height field from the footage's smoothed luminance (chromify) and / or domain-warped"
              " flowing noise (abstract flows) becomes normals; the reflected view looks up a studio, sky, iridescent"
              " thin-film, footage or layer environment, with fresnel, sun specular, contrast, tint, edge darkening"
              " and footage colour.",
              params, g.passes, presets=presets)


EFFECTS = [glasswork(), hydrochrome()]
