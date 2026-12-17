"""LX 2D generate / distort tools (independent counterparts of ProductionCrate LaForge plugins).

Rain                rain on a window: a fogged (blurred) view, sliding drops with trails that wipe the fog and
                    refract an inverted, magnified view through each drop, static beads, plus falling rain streaks
                    in three depth layers.
Glass               one step glass from the layer's alpha: a bevel height from a blurred alpha, normals, refraction of a
                    background layer or a frosted copy, three IOR dispersion, Fresnel rim, specular, tint and inner
                    shadow.
Distortion          iterative displacement: the offset field (a layer's luma gradient or RG vectors, or 3D noise) is
                    followed for up to 32 steps, so the warp flows instead of jumping, with per-channel amounts
                    (aberration) and evolution.
Long Shadow /       a min-plus distance cascade (three passes of 16 taps, 4096 base steps) gives the distance to the
Long Gradient       nearest opaque pixel along the cast direction; the shadow or the gradient is then shaped by it.
Camera Shake        procedural multi-octave shake of position, rotation and zoom with real motion blur (up to 32
                    sub-frame samples), edge handling and auto zoom.
FidelityFX Upscale  edge directed reconstruction (anisotropic Lanczos-2 along the local edge) for footage scaled up
                    from a lower resolution, followed by contrast adaptive sharpening that limits halos.

All maths, defaults and presets are written independently.
"""
from lib import F, A, PT, C, B, E, I, LI, vis, visall
from px_common import G, PX, fx, dir_gauss

COMMON = r"""
float lx_rand(float q_a, float q_b) { return q_hash1(vec3(q_a, q_b, 7.31)); }
vec4 lx_src(vec2 q_p) { return texture(aurea_source, px_uv(q_p)); }
"""


# --------------------------------------------------------------------------- Rain
def rain():
    g = G()
    t = dir_gauss(g, "rnb", "aurea_source", "fogBlur", "vec2(1.0, 0.0)", "vec2(0.0, 1.0)", 0.5, prelude=PX)
    g.final(PX + COMMON + r"""
// Drops live in staggered cells of width W and height 4W. Each drop slides down its cell in stick-slip steps
// along a wobbling path, leaving a cleared trail with small beads, then fades. All distances in layer px.
float rn_path(float q_y, vec3 q_n) { return 0.5 + (q_n.x - 0.5) * 0.4 + sin(q_y * 9.0 + q_n.y * 6.2832) * 0.05; }
// returns xy = position inside the lens (unit radius), z = lens mask, w = trail; q_R = lens radius in px
vec4 rn_layer(vec2 q_p, float q_t, float q_seed, float q_W, out float q_R) {
    float q_H = q_W * 4.0;
    float q_cs = lx_rand(floor(q_p.x / q_W), q_seed);
    vec2 q_g = vec2(q_p.x / q_W, q_p.y / q_H + q_cs * 3.0);
    vec2 q_id = floor(q_g); vec2 q_f = fract(q_g);
    vec3 q_n = q_hash3(vec3(q_id, q_seed));
    float q_r = q_W * (0.11 + 0.09 * q_n.z);
    float q_life = fract(q_t * (0.22 + 0.3 * q_n.y) + q_n.z * 3.7);
    float q_ss = clamp(q_life + 0.05 * sin(q_life * 37.0 + q_n.x * 6.2832), 0.0, 1.0);      // stick-slip
    float q_y = mix(0.1, 0.88, q_ss);
    float q_fade = smoothstep(0.0, 0.04, q_life) * smoothstep(1.0, 0.9, q_life) * step(0.22, q_n.y);
    vec2 q_lp = vec2(q_f.x * q_W, q_f.y * q_H);
    vec2 q_c = vec2(rn_path(q_y, q_n) * q_W, q_y * q_H);
    vec2 q_v = (q_lp - q_c) / q_r;
    if (q_v.y < 0.0) q_v.y *= 0.72;                         // a little taller on top: the drop drags its tail
    float q_drop = smoothstep(1.0, 0.82, length(q_v)) * q_fade;
    // trail from the start point down to the drop
    float q_in = smoothstep(0.1 * q_H, 0.1 * q_H + q_r, q_lp.y) * smoothstep(q_c.y + q_r * 0.2, q_c.y - q_r * 0.6, q_lp.y);
    float q_tx = abs(q_lp.x - rn_path(q_f.y, q_n) * q_W) / (q_r * 0.42);
    float q_trail = smoothstep(1.0, 0.55, q_tx) * q_in * q_fade * smoothstep(0.0, 0.3, q_life * 4.0);
    // beads left behind in the trail
    float q_bs = q_r * 1.7;
    float q_bi = floor(q_lp.y / q_bs);
    float q_by = (q_bi + 0.5) * q_bs;
    float q_bh = lx_rand(q_bi, q_seed + q_id.x * 13.0 + q_id.y * 71.0);
    float q_br = q_r * (0.2 + 0.25 * q_bh);
    vec2 q_bv = (q_lp - vec2(rn_path(q_by / q_H, q_n) * q_W, q_by)) / q_br;
    float q_bead = smoothstep(1.0, 0.8, length(q_bv)) * q_in * q_fade * step(0.45, q_bh);
    q_R = q_drop >= q_bead ? q_r : q_br;
    return vec4(q_drop >= q_bead ? q_v : q_bv, max(q_drop, q_bead), q_trail);
}
// static beads on the glass: grow slowly, then vanish
vec4 rn_static(vec2 q_p, float q_t, float q_seed, float q_W, out float q_R) {
    vec2 q_g = q_p / q_W;
    vec2 q_id = floor(q_g);
    vec3 q_n = q_hash3(vec3(q_id, q_seed + 11.0));
    vec2 q_c = (q_id + 0.5 + (q_n.xy - 0.5) * 0.5) * q_W;
    float q_life = fract(q_t * 0.15 + q_n.z * 7.0);
    q_R = q_W * 0.24 * (0.4 + 0.6 * q_n.x) * smoothstep(0.0, 0.8, q_life);
    vec2 q_v = (q_p - q_c) / max(q_R, 1e-3);
    float q_m = smoothstep(1.0, 0.75, length(q_v)) * step(q_life, 0.96) * step(0.5, q_n.z) * step(0.5, q_R);
    return vec4(q_v, q_m, 0.0);
}
vec4 aurea_main(vec2 uv) {
    vec2 q_p = px_px(uv);
    float q_k = px_k();
    float q_t = aurea.time.x * speed * 0.01 + float(seed) * 3.7;
    vec2 q_c0 = aurea.layer.xy * 0.5;
    vec2 q_u = px_rot(q_p - q_c0, -angle) + q_c0;             // drop space (slides along +y = down)
    float q_W = 110.0 * dropSize * 0.01 * q_k;
    vec4 q_best = vec4(0.0); float q_R = 0.0; float q_wipe = 0.0;
    if (dropAmount > 0.0) {
        float q_r1, q_r2;
        vec4 q_l1 = rn_layer(q_u, q_t, float(seed) + 1.0, q_W, q_r1);
        vec4 q_l2 = rn_layer(q_u + vec2(q_W * 0.37, 0.0), q_t * 1.1, float(seed) + 2.0, q_W * 0.7, q_r2);
        float q_on1 = smoothstep(0.0, 0.5, dropAmount * 0.01), q_on2 = smoothstep(0.4, 1.0, dropAmount * 0.01);
        q_l1.zw *= q_on1; q_l2.zw *= q_on2;
        if (q_l1.z >= q_l2.z) { q_best = q_l1; q_R = q_r1; } else { q_best = q_l2; q_R = q_r2; }
        q_wipe = max(q_l1.w, q_l2.w);
    }
    if (staticAmount > 0.0) {
        float q_rs;
        vec4 q_s = rn_static(q_u, q_t, float(seed), q_W * 0.33, q_rs);
        q_s.z *= smoothstep(0.0, 1.0, staticAmount * 0.01);
        if (q_s.z > q_best.z) { q_best = q_s; q_R = q_rs; }
    }
    float q_mask = q_best.z;
    vec2 q_v = q_best.xy;
    float q_d2 = dot(q_v, q_v);
    // lens: a drop shows a wider, inverted view of the scene behind it, stronger towards its rim
    vec2 q_vs = px_rot(q_v, angle);
    vec2 q_rp = q_p - q_vs * q_R * (1.0 + refraction * 2.5 * (1.0 + 0.6 * q_d2)) * step(0.001, q_mask);
    vec4 q_sharp = lx_src(q_rp);
    vec4 q_bg = lx_src(q_p);
    vec4 q_fog = q_up(rnbb, uv);
    float q_fogA = fogAmount * 0.01 * (1.0 - q_wipe * trailClear * 0.01);
    vec4 q_c = mix(q_bg, q_fog, q_fogA);
    q_c = mix(q_c, q_sharp, q_mask);
    // drop shading: dark rim, small highlight towards the light (top left), soft bright caustic below
    float q_d = sqrt(q_d2);
    q_c.rgb *= 1.0 - q_mask * rimDark * 0.01 * smoothstep(0.55, 1.0, q_d) * 0.7;
    float q_hl = smoothstep(0.32, 0.05, length(q_v - vec2(-0.32, -0.42))) * q_mask;
    float q_ca = smoothstep(0.5, 0.0, length(q_v - vec2(0.1, 0.62))) * q_mask * 0.25;
    q_c.rgb += vec3(q_hl + q_ca) * highlight * 0.01 * max(q_c.a, 0.6);
    q_c.a = max(q_c.a, q_mask * q_hl);
    if (showMask > 0.5) return vec4(vec3(q_mask), 1.0) + vec4(0.0, q_wipe * 0.5, 0.0, 0.0);
    // falling rain streaks (three depths)
    if (streaks > 0.0) {
        float q_acc = 0.0;
        for (int q_l = 0; q_l < 3; ++q_l) {
            float q_z = 1.0 + float(q_l) * 0.9;
            vec2 q_s = px_rot(q_p / q_k, windAngle) / q_z;
            q_s.y -= aurea.time.x * streakSpeed * 10.0 / q_z;
            vec2 q_cs = vec2(14.0, 140.0);
            vec2 q_id = floor(q_s / q_cs);
            vec3 q_n = q_hash3(vec3(q_id, float(q_l) + seed * 5.0));
            vec2 q_f = q_s - (q_id + vec2(q_n.x, q_n.y)) * q_cs;
            float q_line = smoothstep(1.0 / q_z, 0.0, abs(q_f.x)) * smoothstep(0.0, 25.0, q_f.y) * smoothstep(60.0 + 40.0 * q_n.z, 30.0, q_f.y);
            q_acc += q_line * step(0.35, q_n.z) * (1.2 - float(q_l) * 0.3);
        }
        q_c.rgb += streakColor.rgb * q_acc * streaks * 0.01 * 0.5 * max(q_c.a, streakOverAlpha);
        q_c.a = max(q_c.a, clamp(q_acc * streaks * 0.01 * 0.5 * streakOverAlpha, 0.0, 1.0));
    }
    q_c.rgb = mix(q_c.rgb, q_c.rgb * tint.rgb, tintAmount * 0.01);
    return q_c;
}""", [t])
    p = [F("dropAmount", "Sliding Drops (%)", 70, 0, 100), F("dropSize", "Drop Size (%)", 100, 20, 400),
         F("staticAmount", "Static Beads (%)", 60, 0, 100), F("speed", "Speed (%)", 100, 0, 1000),
         A("angle", "Slide Angle", 0, -90, 90),
         F("refraction", "Refraction", 1.0, 0, 6), F("fogAmount", "Window Fog (%)", 80, 0, 100),
         F("fogBlur", "Fog Blur (px)", 14, 0, 200), F("trailClear", "Trails Wipe Fog (%)", 85, 0, 100),
         F("highlight", "Drop Highlights (%)", 60, 0, 400), F("rimDark", "Drop Edge Darkening (%)", 50, 0, 100),
         F("streaks", "Falling Rain (%)", 0, 0, 400), F("streakSpeed", "Rain Speed", 120, 0, 1000),
         A("windAngle", "Wind Angle", 8, -60, 60), C("streakColor", "Rain Colour", "#D8E4F0"),
         F("streakOverAlpha", "Rain Over Transparent (0-1)", 0, 0, 1),
         C("tint", "Tint", "#D6E4F2"), F("tintAmount", "Tint (%)", 20, 0, 100),
         I("seed", "Random Seed", 0, 0, 100000), B("showMask", "Show Drop Mask", False)]
    pr = [{"name": "Rainy Window", "set": {}},
          {"name": "Light Drizzle", "set": {"dropAmount": 35, "staticAmount": 80, "fogAmount": 50, "dropSize": 70}},
          {"name": "Heavy Downpour", "set": {"dropAmount": 100, "speed": 180, "streaks": 120, "dropSize": 130}},
          {"name": "Fogged Glass", "set": {"fogAmount": 100, "fogBlur": 30, "dropAmount": 50}},
          {"name": "Clear Glass Drops", "set": {"fogAmount": 0, "refraction": 1.6}},
          {"name": "Windswept", "set": {"angle": -35, "speed": 200, "streaks": 60, "windAngle": 25}},
          {"name": "Falling Rain Only", "set": {"dropAmount": 0, "staticAmount": 0, "fogAmount": 0, "streaks": 160}},
          {"name": "Big Slow Drops", "set": {"dropSize": 220, "speed": 45, "staticAmount": 30}}]
    return fx("crates-rain", "LX Crates Rain", "Crates Rain", "Simulation",
              "Rain on a window: sliding drops (two layers) that fall, stick and leave bead trails wiping the fog,"
              " growing and vanishing static beads, inverted refraction through drops, blurred window fog, drop"
              " highlights and dark edges, falling rain streaks in three depths with wind, tint and a mask view.",
              p, g.passes, presets=pr)


# --------------------------------------------------------------------------- Glass
def glass():
    g = G()
    g.add(PX + r"""
vec4 aurea_main(vec2 uv) { float q_a = q_downk(aurea_source, uv).a; return vec4(q_a, q_a, q_a, 1.0); }""", "gsa", 0.5)
    t = dir_gauss(g, "gsh", "gsa", "bevel * 0.5", "vec2(1.0, 0.0)", "vec2(0.0, 1.0)", 0.5, prelude=PX)
    t2 = dir_gauss(g, "gsf", "aurea_source", "frost", "vec2(1.0, 0.0)", "vec2(0.0, 1.0)", 0.5, prelude=PX)
    g.final(PX + COMMON + r"""
// height: 0 at the alpha edge (blurred alpha 0.5), 1 one bevel width inside (blurred alpha ~1)
float gs_h(vec2 uv) {
    float q_b = clamp((q_up(gshb, uv).r - 0.5) * 2.0, 0.0, 1.0);
    int q_pr = int(profile + 0.5);
    if (q_pr == 0) return sqrt(1.0 - (1.0 - q_b) * (1.0 - q_b));        // rounded
    if (q_pr == 1) return q_b;                                             // chisel
    return smoothstep(0.0, 1.0, q_b);                                      // soft
}
vec3 gs_bg(vec2 q_p) {
    if (bgLayer_connected) { vec4 q_b = texture(bgLayer, aurea_layer_uv(px_uv(q_p))); return q_b.rgb; }
    vec4 q_f = q_up(gsfb, px_uv(q_p));             // frosted copy of the layer, unpremultiplied
    return q_f.rgb / max(q_f.a, 1e-3);
}
vec4 aurea_main(vec2 uv) {
    vec2 q_p = px_px(uv);
    float q_k = px_k();
    vec4 q_src = texture(aurea_source, uv);
    float q_a = q_src.a;
    vec2 q_t = aurea.resolution.zw * 1.5;
    float q_hx = gs_h(uv + vec2(q_t.x, 0.0)) - gs_h(uv - vec2(q_t.x, 0.0));
    float q_hy = gs_h(uv + vec2(0.0, q_t.y)) - gs_h(uv - vec2(0.0, q_t.y));
    float q_h = gs_h(uv);
    // slope per texel times the bevel width in texels: a full ramp is about 45 degrees at depth 100
    vec2 q_gr = vec2(q_hx, q_hy) / 3.0 * max(bevel, 1.0) * aurea.layer.z;
    vec3 q_n = normalize(vec3(-q_gr * bevelDepth * 0.01, 1.0));
    // refraction through a slab: offset grows with slope and thickness; three IORs for dispersion
    vec3 q_ior = vec3(ior - dispersion * 0.002, ior, ior + dispersion * 0.002);
    vec3 q_col;
    for (int q_c = 0; q_c < 3; ++q_c) {
        vec3 q_r = refract(vec3(0.0, 0.0, -1.0), q_n, 1.0 / q_ior[q_c]);
        vec2 q_o = q_r.xy / max(-q_r.z, 0.2) * thickness * q_k * (0.3 + q_h);
        q_col[q_c] = gs_bg(q_p + q_o)[q_c];
    }
    // own content seen through the glass (body colour), tint and absorption
    vec3 q_own = aurea_unpremultiply(q_src).rgb;
    // coloured glass: what is seen through it takes the tint's hue and keeps its own brightness
    q_col = mix(q_col, tint.rgb * (px_l(q_col) * 1.1 + 0.06), tintAmount * 0.01);
    q_col = mix(q_col, q_own, layerColor * 0.01);
    // lighting
    vec3 q_L = normalize(vec3(cos(lightAngle) * cos(lightHeight), sin(lightAngle) * cos(lightHeight), sin(lightHeight)));
    vec3 q_H = normalize(q_L + vec3(0.0, 0.0, 1.0));
    float q_spec = pow(max(dot(q_n, q_H), 0.0), mix(8.0, 400.0, gloss * 0.01)) * specular * 0.01 * 2.0;
    float q_fres = pow(1.0 - max(q_n.z, 0.0), 3.0) * fresnel * 0.01;
    float q_shade = mix(1.0, 0.6 + 0.4 * dot(q_n, q_L), shading * 0.01);
    float q_inner = (1.0 - q_h) * innerShadow * 0.01 * 0.6;
    vec3 q_o = q_col * q_shade * (1.0 - q_inner) + vec3(q_spec + q_fres) * lightColor.rgb;
    float q_oa = q_a * opacity * 0.01;
    return vec4(q_o * q_oa, q_oa);
}""", [t, t2])
    p = [LI("bgLayer", "Background Layer (seen through)"), F("frost", "Frost Blur (px)", 6, 0, 200),
         F("bevel", "Bevel Width (px)", 24, 1, 400),
         E("profile", "Bevel Profile", ["Rounded", "Chisel", "Soft"], 0), F("bevelDepth", "Bevel Depth", 100, 0, 1000),
         F("thickness", "Thickness (px)", 40, 0, 1000), F("ior", "Index Of Refraction", 1.45, 1.0, 3.0),
         F("dispersion", "Dispersion", 20, 0, 200),
         C("tint", "Glass Tint", "#E8F6FF"), F("tintAmount", "Tint (%)", 30, 0, 100),
         F("layerColor", "Layer Colour Show-through (%)", 10, 0, 100),
         A("lightAngle", "Light Direction", -45), A("lightHeight", "Light Height", 40, 0, 90),
         C("lightColor", "Light Colour", "#FFFFFF"),
         F("specular", "Specular (%)", 80, 0, 1000), F("gloss", "Glossiness (%)", 70, 0, 100),
         F("fresnel", "Rim Reflection (%)", 60, 0, 500), F("shading", "Shading (%)", 40, 0, 100),
         F("innerShadow", "Inner Shadow (%)", 30, 0, 100), F("opacity", "Opacity (%)", 100, 0, 100)]
    pr = [{"name": "Clear Glass", "set": {}},
          {"name": "Frosted Glass", "set": {"frost": 30, "tintAmount": 15, "specular": 40}},
          {"name": "Thick Crystal", "set": {"thickness": 140, "dispersion": 80, "bevel": 50}},
          {"name": "Liquid Gel", "set": {"bevel": 80, "bevelDepth": 220, "gloss": 90, "specular": 160}},
          {"name": "Blue Tinted", "set": {"tint": "#6FB6FF", "tintAmount": 92}},
          {"name": "Emerald", "set": {"tint": "#3FE08A", "tintAmount": 92, "dispersion": 40}},
          {"name": "Flat Pane", "set": {"bevel": 6, "thickness": 10, "fresnel": 20}},
          {"name": "Rainbow Prism", "set": {"dispersion": 200, "thickness": 120}}]
    return fx("crates-glass", "LX Crates Glass", "Crates Glass", "Stylize",
              "One step glass from the layer shape: a bevel built from the blurred alpha, normals, refraction of a"
              " background layer or a frosted copy through a slab with thickness and IOR, three-IOR dispersion,"
              " tint and layer colour, specular, Fresnel rim, shading, inner shadow and opacity.",
              p, g.passes, presets=pr, margin=60)


# --------------------------------------------------------------------------- Distortion
def distortion():
    g = G()
    g.final(PX + COMMON + r"""
vec2 ds_field(vec2 q_p, float q_t) {     // displacement direction field (unit-ish), layer px in
    int q_m = int(mapMode + 0.5);
    float q_k = px_k();
    if (q_m <= 1 && mapLayer_connected) {
        vec2 q_u = aurea_layer_uv(px_uv(q_p));
        vec4 q_c = texture(mapLayer, q_u);
        if (q_m == 1) return (aurea_unpremultiply(q_c).rg - 0.5) * 2.0;
        vec2 q_e = vec2(2.0 * q_k) / aurea.layer.xy;
        float q_l = px_l(texture(mapLayer, q_u - vec2(q_e.x, 0.0)).rgb), q_r = px_l(texture(mapLayer, q_u + vec2(q_e.x, 0.0)).rgb);
        float q_d = px_l(texture(mapLayer, q_u - vec2(0.0, q_e.y)).rgb), q_up2 = px_l(texture(mapLayer, q_u + vec2(0.0, q_e.y)).rgb);
        return vec2(q_r - q_l, q_up2 - q_d) * 6.0;
    }
    // procedural: curl of 3D noise (divergence free, so it swirls instead of pinching)
    float q_s = max(scale * q_k, 1.0);
    vec3 q_q = vec3(q_p / q_s, q_t);
    float q_e = 0.05;
    float q_n1 = q_fbm(q_q + vec3(0.0, q_e, 0.0), int(detail + 0.5), 0.5, 2.0) - q_fbm(q_q - vec3(0.0, q_e, 0.0), int(detail + 0.5), 0.5, 2.0);
    float q_n2 = q_fbm(q_q + vec3(q_e, 0.0, 0.0), int(detail + 0.5), 0.5, 2.0) - q_fbm(q_q - vec3(q_e, 0.0, 0.0), int(detail + 0.5), 0.5, 2.0);
    vec2 q_curl = vec2(q_n1, -q_n2) / (2.0 * q_e);
    vec2 q_grad = vec2(q_n2, q_n1) / (2.0 * q_e);
    return mix(q_grad, q_curl, swirl * 0.01) * 0.5;
}
vec2 ds_follow(vec2 q_p, float q_amt, float q_t) {
    int q_n = int(clamp(iterations, 1.0, 32.0));
    float q_step = q_amt * px_k() / float(q_n);
    vec2 q_d = px_rot(vec2(1.0, 0.0), direction);
    for (int q_i = 0; q_i < 32; ++q_i) {
        if (q_i >= q_n) break;
        vec2 q_f = ds_field(q_p, q_t);
        if (lockDirection > 0.5) q_f = q_d * length(q_f);
        q_p -= q_f * q_step;
    }
    return q_p;
}
vec4 ds_fetch(vec2 q_p) {
    int q_e = int(edges + 0.5);
    vec2 q_L = aurea.layer.xy;
    if (q_e == 1) q_p = clamp(q_p, vec2(0.5), q_L - 0.5);
    else if (q_e == 2) { vec2 q_m = mod(q_p, 2.0 * q_L); q_p = mix(q_m, 2.0 * q_L - q_m, step(q_L, q_m)); }
    return lx_src(q_p);
}
vec4 aurea_main(vec2 uv) {
    vec2 q_p = px_px(uv);
    float q_t = evolution / 6.2831853 + aurea.time.x * evoSpeed * 0.01;
    float q_m = 1.0;
    if (maskLayer_connected) q_m = texture(maskLayer, aurea_layer_uv(uv)).a;
    float q_amt = amount * q_m;
    vec4 q_c;
    if (aberration > 0.0) {
        vec4 q_r = ds_fetch(ds_follow(q_p, q_amt * (1.0 + aberration * 0.01), q_t));
        vec4 q_g = ds_fetch(ds_follow(q_p, q_amt, q_t));
        vec4 q_b = ds_fetch(ds_follow(q_p, q_amt * (1.0 - aberration * 0.01), q_t));
        q_c = vec4(q_r.r, q_g.g, q_b.b, max(q_g.a, max(q_r.a, q_b.a)));
    } else q_c = ds_fetch(ds_follow(q_p, q_amt, q_t));
    if (showField > 0.5) { vec2 q_f = ds_field(q_p, q_t); return vec4(q_f * 0.5 + 0.5, 0.5, 1.0); }
    return mix(texture(aurea_source, uv), q_c, mixAmount * 0.01);
}""")
    p = [F("amount", "Amount (px)", 60, -2000, 2000), I("iterations", "Iterations", 12, 1, 32),
         E("mapMode", "Displacement Source", ["Map Layer Luma Slope", "Map Layer RG Vectors", "Procedural Noise"], 2),
         LI("mapLayer", "Displacement Map Layer"),
         F("scale", "Noise Scale (px)", 260, 4, 5000), I("detail", "Noise Detail", 3, 1, 6),
         F("swirl", "Swirl (%)", 70, 0, 100), A("evolution", "Evolution", 0, -36000, 36000),
         F("evoSpeed", "Evolution Speed", 15, -1000, 1000),
         B("lockDirection", "Lock Direction", False), vis(A("direction", "Direction", 0), "lockDirection", True),
         F("aberration", "Aberration (%)", 15, 0, 100), LI("maskLayer", "Amount Mask Layer (alpha)"),
         E("edges", "Edges", ["Transparent", "Extend", "Mirror"], 1),
         F("mixAmount", "Mix (%)", 100, 0, 100), B("showField", "Show Field", False)]
    pr = [{"name": "Liquid Flow", "set": {}},
          {"name": "Heat Shimmer", "set": {"amount": 12, "scale": 60, "evoSpeed": 120, "aberration": 0,
                                           "iterations": 4}},
          {"name": "Smoky Swirl", "set": {"amount": 180, "swirl": 100, "iterations": 24, "scale": 400}},
          {"name": "Glass Ripple", "set": {"amount": 40, "swirl": 0, "scale": 120, "detail": 2}},
          {"name": "Chromatic Warp", "set": {"amount": 90, "aberration": 60}},
          {"name": "Streak Smear", "set": {"lockDirection": True, "amount": 220, "iterations": 32}},
          {"name": "Turbulent Detail", "set": {"detail": 6, "scale": 140, "amount": 50}},
          {"name": "Inverse Flow", "set": {"amount": -120}}]
    return fx("crates-distortion", "LX Crates Distortion", "Crates Distortion", "Distort",
              "Iterative displacement: follows a displacement field for up to 32 steps so the warp flows; field from a"
              " map layer's luma slope or RG vectors, or from 3D noise mixing gradient and curl (swirl), scale,"
              " detail, evolution, locked direction, per-channel aberration, an amount mask layer and a field view.",
              p, g.passes, presets=pr, margin=100)


# --------------------------------------------------------------------------- Long Shadow / Long Gradient
LS_PASS = PX + r"""
// min-plus cascade along the cast direction: d(p) = min_i (i*s + d_prev(p - dir*i*s))
vec4 aurea_main(vec2 uv) {
    vec2 q_dir = px_rot(vec2(1.0, 0.0), castAngle);
    float q_L = max(castLength, 1.0) * px_k();
    float q_s = q_L * STEPF / 16.0;
    vec2 q_p = px_px(uv);
    float q_best = 1e9; float q_ca = 0.0;
    for (int q_i = 0; q_i < 17; ++q_i) {
        float q_t = float(q_i) * q_s;
        vec2 q_su = px_uv(q_p - q_dir * q_t);
        if (q_su.x < 0.0 || q_su.y < 0.0 || q_su.x > 1.0 || q_su.y > 1.0) continue;
        vec4 q_v = FETCH(q_p - q_dir * q_t);
        float q_d = q_v.r + q_t;
        if (q_d < q_best) { q_best = q_d; q_ca = q_v.g; }
    }
    return vec4(q_best, q_ca, 0.0, 1.0);
}"""
LS_SEED = PX + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_c = q_downk(aurea_source, uv);
    float q_a = q_c.a;
    vec3 q_u = q_a > 0.0 ? aurea_unpremultiply(q_c).rgb : vec3(0.0);
    // distance 0 where opaque; colour channel keeps the casting pixel's luminance for "colour from layer"
    return vec4(q_a > alphaThreshold * 0.01 ? 0.0 : 1e9, px_l(q_u), 0.0, 1.0);
}"""


def _ls_graph(final_body):
    g = G()
    g.add(LS_SEED, "lsd", 0.5)
    prev = "lsd"
    for k, st in enumerate([1.0 / 256.0, 1.0 / 16.0, 1.0]):
        body = LS_PASS.replace("STEPF", f"{st:.7f}").replace("FETCH(q_p - q_dir * q_t)", f"texture({prev}, px_uv(q_p - q_dir * q_t))")
        prev = g.add(body, f"ls{k + 1}", 0.5, [prev])
    g.final(final_body, [prev])
    return g.passes


LS_COMMON = r"""
// distance along the cast direction to the casting shape (layer px); > length means no shadow
float ls_dist(vec2 uv) {
    return q_up(ls3, uv).r;      // bicubic-weighted read smooths the half resolution distance
}
"""


def long_shadow():
    body = PX + LS_COMMON + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    float q_L = max(castLength, 1.0) * px_k();
    float q_d = ls_dist(uv);
    float q_t = clamp(q_d / q_L, 0.0, 1.0);
    float q_in = 1.0 - smoothstep(1.0 - edgeFade * 0.01, 1.0, q_t);
    if (q_d > q_L * 1.01) q_in = 0.0;
    float q_fade = mix(1.0, pow(1.0 - q_t, max(falloffCurve, 0.05)), fade * 0.01);
    float q_sh = q_in * q_fade * shadowOpacity * 0.01;
    vec3 q_col = mix(shadowColor.rgb, shadowEnd.rgb, q_t * gradientShadow);
    float q_ss = q_sh * (1.0 - q_src.a);
    int q_m = int(composite + 0.5);
    if (q_m == 1) return vec4(q_col * q_sh, q_sh);                         // shadow only
    vec3 q_rgb = q_src.rgb + q_col * q_ss;
    return vec4(q_rgb, q_src.a + q_ss);
}"""
    p = [A("castAngle", "Direction", 45), F("castLength", "Length (px)", 600, 1, 8000),
         C("shadowColor", "Shadow Colour", "#1C1430"), F("shadowOpacity", "Opacity (%)", 75, 0, 100),
         F("fade", "Fade Along Length (%)", 100, 0, 100), F("falloffCurve", "Fade Curve", 1.0, 0.05, 6),
         F("edgeFade", "End Softness (%)", 20, 0, 100),
         B("gradientShadow", "Two Colour Shadow", False), vis(C("shadowEnd", "Shadow End Colour", "#5A3FA0"),
                                                               "gradientShadow", True),
         F("alphaThreshold", "Alpha Threshold (%)", 30, 0, 99),
         E("composite", "Composite", ["Behind Layer", "Shadow Only"], 0)]
    pr = [{"name": "Flat Long Shadow", "set": {}},
          {"name": "Hard Shadow (no fade)", "set": {"fade": 0, "shadowOpacity": 45, "edgeFade": 0}},
          {"name": "Short Soft Shadow", "set": {"castLength": 140, "falloffCurve": 2.0}},
          {"name": "Infinite Shadow", "set": {"castLength": 5000, "fade": 60, "falloffCurve": 0.5}},
          {"name": "Bottom Left", "set": {"castAngle": 135}},
          {"name": "Gradient Shadow", "set": {"gradientShadow": True, "shadowColor": "#0D3B66",
                                              "shadowEnd": "#F95738"}},
          {"name": "Shadow Only", "set": {"composite": 1}}]
    return fx("crates-long-shadow", "LX Crates Long Shadow", "Crates Long Shadow", "Perspective",
              "Long flat-design shadows for text and shapes: an exact distance to the casting shape along the"
              " direction (min-plus cascade, 4096 steps), length up to 8000 px, opacity, fade along the length with a"
              " curve, soft end, single or two colour shadow, alpha threshold and shadow only output.",
              p, _ls_graph(body), presets=pr, margin=1200)


def long_gradient():
    body = PX + LS_COMMON + r"""
vec3 lg_ramp(float q_t) {
    q_t = clamp(q_t, 0.0, 1.0);
    if (threeColors < 0.5) return mix(colorA.rgb, colorB.rgb, q_t);
    return q_t < 0.5 ? mix(colorA.rgb, colorMid.rgb, q_t * 2.0) : mix(colorMid.rgb, colorB.rgb, q_t * 2.0 - 1.0);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    float q_L = max(castLength, 1.0) * px_k();
    vec2 q_dir = px_rot(vec2(1.0, 0.0), castAngle);
    float q_d = ls_dist(uv);
    float q_t = clamp(q_d / q_L, 0.0, 1.0);
    float q_in = q_d <= q_L * 1.01 ? 1.0 - smoothstep(1.0 - edgeFade * 0.01, 1.0, q_t) : 0.0;
    int q_m = int(gradMode + 0.5);
    float q_gt = q_t;
    if (q_m == 1) {        // global linear gradient along the direction across the frame
        vec2 q_p = px_px(uv);
        q_gt = dot(q_p - aurea.layer.xy * 0.5, q_dir) / (length(aurea.layer.xy) * 0.5) * 0.5 + 0.5;
    }
    q_gt = pow(clamp(q_gt, 0.0, 1.0), exp2(-bias * 0.02));
    vec3 q_col = lg_ramp(q_gt);
    float q_ga = q_in * gradOpacity * 0.01 * mix(1.0, 1.0 - q_t, fade * 0.01);
    // the layer itself can take the gradient too (fill)
    vec3 q_lay = q_src.rgb;
    if (fillLayer > 0.5) {
        vec2 q_p = px_px(uv);
        float q_lt = dot(q_p - aurea.layer.xy * 0.5, q_dir) / (length(aurea.layer.xy) * 0.5) * 0.5 + 0.5;
        q_lay = mix(q_src.rgb, lg_ramp(1.0 - q_lt) * q_src.a, fillAmount * 0.01);
    }
    float q_ex = q_ga * (1.0 - q_src.a);
    if (composite > 0.5) return vec4(q_col * q_ga, q_ga);
    return vec4(q_lay + q_col * q_ex, q_src.a + q_ex);
}"""
    p = [A("castAngle", "Direction", 45), F("castLength", "Length (px)", 500, 1, 8000),
         C("colorA", "Start Colour", "#FF5E62"), C("colorB", "End Colour", "#FFD166"),
         B("threeColors", "Three Colours", False), vis(C("colorMid", "Middle Colour", "#FF9966"), "threeColors", True),
         E("gradMode", "Gradient Runs", ["Along The Extrusion", "Across The Frame"], 0),
         F("bias", "Gradient Bias", 0, -100, 100), F("gradOpacity", "Opacity (%)", 100, 0, 100),
         F("fade", "Fade Out (%)", 0, 0, 100), F("edgeFade", "End Softness (%)", 5, 0, 100),
         B("fillLayer", "Also Fill Layer", False), vis(F("fillAmount", "Layer Fill (%)", 100, 0, 100), "fillLayer", True),
         F("alphaThreshold", "Alpha Threshold (%)", 30, 0, 99),
         B("composite", "Gradient Only", False)]
    pr = [{"name": "Sunset Extrusion", "set": {}},
          {"name": "Deep 3D Block", "set": {"colorA": "#2B2D42", "colorB": "#8D99AE", "castLength": 900}},
          {"name": "Neon Trail", "set": {"colorA": "#00F5D4", "colorB": "#9B5DE5", "fade": 70}},
          {"name": "Three Colour Ramp", "set": {"threeColors": True, "colorA": "#06D6A0", "colorMid": "#118AB2",
                                                "colorB": "#073B4C"}},
          {"name": "Frame Gradient", "set": {"gradMode": 1, "castLength": 2000}},
          {"name": "Filled Retro Title", "set": {"fillLayer": True, "colorA": "#FFBE0B", "colorB": "#FB5607"}},
          {"name": "Short Fade", "set": {"castLength": 160, "fade": 100}}]
    return fx("crates-long-gradient", "LX Crates Long Gradient", "Crates Long Gradient", "Perspective",
              "Gradient extrusions: the shape is extended along a direction with an exact distance cascade and"
              " filled by a two or three colour gradient along the extrusion or across the frame, bias, opacity, fade,"
              " soft end, optional gradient fill of the layer itself and gradient only output.",
              p, _ls_graph(body), presets=pr, margin=1200)


# --------------------------------------------------------------------------- Camera Shake
def camera_shake():
    g = G()
    g.final(PX + COMMON + r"""
float cs_n(float q_t, float q_ch) {        // multi-octave smooth 1D noise in [-1, 1]
    float q_s = 0.0, q_a = 1.0, q_w = 0.0, q_f = 1.0;
    int q_o = int(octaves + 0.5);
    for (int q_i = 0; q_i < 6; ++q_i) {
        if (q_i >= q_o) break;
        q_s += q_noise(vec3(q_t * q_f, q_ch * 17.3 + float(q_i) * 5.1, seed)) * q_a;
        q_w += q_a; q_a *= roughness * 0.01; q_f *= 2.03;
    }
    return q_s / max(q_w, 1e-4) * 1.6;
}
// transform at time q_t: returns source layer px for output px q_p
vec2 cs_xf(vec2 q_p, float q_t) {
    float q_k = px_k();
    float q_ft = q_t * frequency;
    float q_amp = 1.0;
    if (rampIn > 0.0) q_amp *= smoothstep(0.0, rampIn, q_t);
    vec2 q_off = vec2(cs_n(q_ft, 1.0), cs_n(q_ft, 2.0)) * vec2(ampX, ampY) * q_k * amount * 0.01 * q_amp;
    float q_rot = cs_n(q_ft * 0.8, 3.0) * radians(rotation) * amount * 0.01 * q_amp;
    float q_z = 1.0 + cs_n(q_ft * 0.6, 4.0) * zoom * 0.01 * amount * 0.01 * q_amp;
    q_z *= 1.0 + autoZoom * 0.01;
    vec2 q_c = aurea.layer.xy * 0.5;
    vec2 q_q = q_p - q_c - q_off;
    q_q = px_rot(q_q, -q_rot) / q_z;
    return q_q + q_c;
}
vec4 cs_fetch(vec2 q_p) {
    int q_e = int(edges + 0.5);
    vec2 q_L = aurea.layer.xy;
    if (q_e == 1) q_p = clamp(q_p, vec2(0.5), q_L - 0.5);
    else if (q_e == 2) { vec2 q_m = mod(q_p, 2.0 * q_L); q_p = mix(q_m, 2.0 * q_L - q_m, step(q_L, q_m)); }
    else if (q_e == 3) q_p = mod(q_p, q_L);
    return lx_src(q_p);
}
vec4 aurea_main(vec2 uv) {
    vec2 q_p = px_px(uv);
    float q_t = aurea.time.x + timeOffset;
    int q_n = int(clamp(blurSamples, 1.0, 32.0));
    if (motionBlur < 0.5) q_n = 1;
    float q_sh = shutter / 360.0 / max(fps, 1.0);
    vec4 q_acc = vec4(0.0);
    float q_j = q_ign(gl_FragCoord.xy);
    for (int q_i = 0; q_i < 32; ++q_i) {
        if (q_i >= q_n) break;
        float q_s = q_n == 1 ? 0.0 : ((float(q_i) + q_j) / float(q_n) - 0.5) * q_sh;
        q_acc += cs_fetch(cs_xf(q_p, q_t + q_s));
    }
    return q_acc / float(q_n);
}""")
    p = [F("amount", "Amount (%)", 100, 0, 1000), F("frequency", "Frequency (Hz)", 2.5, 0, 60),
         F("ampX", "Horizontal (px)", 18, 0, 2000), F("ampY", "Vertical (px)", 14, 0, 2000),
         F("rotation", "Rotation (deg)", 0.8, 0, 90), F("zoom", "Zoom (%)", 1.5, 0, 100),
         I("octaves", "Octaves", 3, 1, 6), F("roughness", "Roughness (%)", 45, 0, 100),
         B("motionBlur", "Motion Blur", True), I("blurSamples", "Blur Samples", 16, 1, 32),
         F("shutter", "Shutter Angle", 180, 0, 720), F("fps", "Frame Rate", 30, 1, 120),
         E("edges", "Edges", ["Transparent", "Extend", "Mirror", "Repeat"], 2),
         F("autoZoom", "Scale Up To Hide Edges (%)", 4, 0, 100),
         F("rampIn", "Ramp In (s)", 0, 0, 30), F("timeOffset", "Time Offset (s)", 0, -10000, 10000),
         I("seed", "Random Seed", 0, 0, 100000)]
    pr = [{"name": "Handheld", "set": {}},
          {"name": "Subtle Breathing", "set": {"amount": 40, "frequency": 0.8, "octaves": 2, "rotation": 0.3}},
          {"name": "Earthquake", "set": {"amount": 350, "frequency": 9, "roughness": 70, "autoZoom": 15}},
          {"name": "Explosion Impact", "set": {"amount": 500, "frequency": 14, "rampIn": 0, "rotation": 3,
                                               "zoom": 6, "autoZoom": 20}},
          {"name": "Car Ride", "set": {"ampX": 6, "ampY": 20, "frequency": 4, "roughness": 60}},
          {"name": "Drunk Camera", "set": {"frequency": 0.6, "rotation": 4, "zoom": 4, "amount": 160}},
          {"name": "Vertical Bounce", "set": {"ampX": 2, "ampY": 30, "frequency": 3.5}},
          {"name": "No Blur Jitter", "set": {"motionBlur": False, "frequency": 12, "octaves": 1}}]
    return fx("crates-camera-shake", "LX Crates Camera Shake", "Crates Camera Shake", "Distort",
              "Procedural camera shake: multi-octave noise drives horizontal, vertical, rotation and zoom with"
              " amount, frequency, octaves and roughness, real motion blur over the shutter (up to 32 sub-frame"
              " samples), transparent / extend / mirror / repeat edges, auto zoom, ramp in and seed.",
              p, g.passes, presets=pr)


# --------------------------------------------------------------------------- FidelityFX Upscale
def upscale():
    g = G()
    g.add(PX + COMMON + r"""
// edge directed reconstruction from a virtual low resolution grid (input scale %)
float up_l(vec3 q_c) { return dot(q_c, vec3(0.299, 0.587, 0.114)); }
vec4 up_tap(vec2 q_g) { return lx_src((q_g + 0.5) / max(inputScale * 0.01, 0.05)); }   // q_g in low-res texels
float up_lanczos2(float q_x) {
    q_x = abs(q_x);
    if (q_x >= 2.0) return 0.0;
    if (q_x < 1e-4) return 1.0;
    float q_px = 3.14159265 * q_x;
    return sin(q_px) * sin(q_px * 0.5) / (q_px * q_px * 0.5);
}
vec4 aurea_main(vec2 uv) {
    vec2 q_p = px_px(uv);
    float q_s = max(inputScale * 0.01, 0.05);
    if (q_s > 0.999) return texture(aurea_source, uv);
    vec2 q_g = q_p * q_s - 0.5;
    vec2 q_i = floor(q_g), q_f = q_g - q_i;
    // local gradient from the 4 centre texels decides the edge direction and anisotropy
    float q_a = up_l(up_tap(q_i).rgb), q_b = up_l(up_tap(q_i + vec2(1.0, 0.0)).rgb);
    float q_c = up_l(up_tap(q_i + vec2(0.0, 1.0)).rgb), q_d = up_l(up_tap(q_i + vec2(1.0, 1.0)).rgb);
    vec2 q_gr = vec2((q_b - q_a) + (q_d - q_c), (q_c - q_a) + (q_d - q_b));
    float q_len = length(q_gr);
    vec2 q_dir = q_len > 1e-5 ? q_gr / q_len : vec2(1.0, 0.0);
    float q_an = clamp(q_len * 8.0 * edgeStrength * 0.01, 0.0, 1.0);
    // stretch the kernel along the edge (perpendicular to the gradient), compress across it
    vec2 q_sc = vec2(1.0 + q_an * 1.2, 1.0 - q_an * 0.45);
    vec3 q_acc = vec3(0.0); float q_w = 0.0, q_aacc = 0.0;
    vec3 q_mn = vec3(1e9), q_mx = vec3(-1e9);
    for (int q_y = -1; q_y <= 2; ++q_y) for (int q_x = -1; q_x <= 2; ++q_x) {
        vec2 q_o = vec2(float(q_x), float(q_y)) - q_f;
        vec2 q_r = vec2(dot(q_o, vec2(-q_dir.y, q_dir.x)) / q_sc.x, dot(q_o, q_dir) / q_sc.y);
        float q_wt = up_lanczos2(length(q_r) * 1.0);
        vec4 q_t = up_tap(q_i + vec2(float(q_x), float(q_y)));
        q_acc += q_t.rgb * q_wt; q_aacc += q_t.a * q_wt; q_w += q_wt;
        if (abs(q_x) <= 1 && abs(q_y) <= 1 && q_x >= 0 && q_y >= 0) { q_mn = min(q_mn, q_t.rgb); q_mx = max(q_mx, q_t.rgb); }
    }
    vec3 q_o = q_acc / max(q_w, 1e-4);
    q_o = clamp(q_o, q_mn, q_mx);                      // de-ringing: stay inside the nearest 2 x 2
    return vec4(q_o, clamp(q_aacc / max(q_w, 1e-4), 0.0, 1.0));
}""", "upr", 1.0)
    g.final(PX + r"""
// contrast adaptive sharpening: the sharpening weight shrinks where local contrast is already high
vec4 aurea_main(vec2 uv) {
    vec2 q_t = aurea.resolution.zw * max(sharpRadius, 0.5);
    vec4 q_e = texture(upr, uv);
    vec3 q_b = texture(upr, uv - vec2(0.0, q_t.y)).rgb, q_h = texture(upr, uv + vec2(0.0, q_t.y)).rgb;
    vec3 q_d = texture(upr, uv - vec2(q_t.x, 0.0)).rgb, q_f = texture(upr, uv + vec2(q_t.x, 0.0)).rgb;
    vec3 q_a = texture(upr, uv - q_t).rgb, q_c = texture(upr, uv + vec2(q_t.x, -q_t.y)).rgb;
    vec3 q_g = texture(upr, uv + vec2(-q_t.x, q_t.y)).rgb, q_i = texture(upr, uv + q_t).rgb;
    vec3 q_E = q_e.rgb;
    vec3 q_mn = min(min(min(q_d, q_E), min(q_f, q_b)), q_h);
    vec3 q_mx = max(max(max(q_d, q_E), max(q_f, q_b)), q_h);
    q_mn += min(min(q_mn, min(q_a, q_c)), min(q_g, q_i));
    q_mx += max(max(q_mx, max(q_a, q_c)), max(q_g, q_i));
    vec3 q_amp = clamp(min(q_mn, 2.0 - q_mx) / max(q_mx, 1e-4), 0.0, 1.0);
    q_amp = sqrt(q_amp);
    float q_peak = -1.0 / mix(8.0, 5.0, clamp(sharpness * 0.01, 0.0, 1.0));
    vec3 q_w = q_amp * q_peak;
    vec3 q_o = (q_E + (q_b + q_d + q_f + q_h) * q_w) / (1.0 + 4.0 * q_w);
    q_o = mix(q_E, q_o, clamp(sharpness * 0.01, 0.0, 2.0));
    if (limitHalos > 0.5) q_o = clamp(q_o, min(q_mn * 0.5, q_E), max(q_mx * 0.5, q_E));
    if (showDiff > 0.5) return vec4(abs(q_o - q_E) * 8.0, 1.0);
    return vec4(max(q_o, 0.0), q_e.a);
}""", ["upr"])
    p = [F("inputScale", "Input Scale (%) (100 = sharpen only)", 100, 10, 100),
         F("edgeStrength", "Edge Adaptivity (%)", 100, 0, 300),
         F("sharpness", "Sharpness (%)", 60, 0, 200), F("sharpRadius", "Sharpen Radius (px)", 1, 0.5, 4),
         B("limitHalos", "Limit Halos", True), B("showDiff", "Show Sharpened Detail", False)]
    pr = [{"name": "Sharpen Only", "set": {}},
          {"name": "Strong Sharpen", "set": {"sharpness": 140}},
          {"name": "Upscale From 50%", "set": {"inputScale": 50, "sharpness": 80}},
          {"name": "Upscale From 67%", "set": {"inputScale": 67, "sharpness": 70}},
          {"name": "Upscale From 25%", "set": {"inputScale": 25, "sharpness": 100, "edgeStrength": 160}},
          {"name": "Soft Detail Boost", "set": {"sharpness": 35, "sharpRadius": 2}}]
    return fx("crates-fidelityfx-upscale", "LX Crates FidelityFX Upscale", "Crates FidelityFX Upscale",
              "Blur & Sharpen",
              "Smarter sharpening and upscaling: edge directed reconstruction for footage scaled up from a lower"
              " input scale (anisotropic Lanczos-2 stretched along the local edge, de-ringing clamp), then contrast"
              " adaptive sharpening that sharpens flat detail more than strong edges, radius, halo limit and a"
              " detail view. Independent implementation of the idea, not AMD code.",
              p, g.passes, presets=pr)


EFFECTS = [rain(), glass(), distortion(), long_shadow(), long_gradient(), camera_shake(), upscale()]
