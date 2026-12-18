"""Simulation style generators: Splash (procedural liquid particles: emitters from a point, a line, a moving pen or
the layer's own edges and area; closed form motion with drag, gravity, turbulence and a floor; liquid metaballs,
droplets, bubbles or glow, with shading and refraction), Liquids (a container from the layer alpha, a rectangle or
an ellipse filled with liquid: level, waves, sloshing, meniscus, foam, bubbles, caustics, refraction and a pour
stream), Flowers Bloom (growing plants: stems, leaves and seven kinds of flowers that open, with wind) and
keyboardFX (a generated keyboard in QWERTY, AZERTY or DVORAK with typing animation, backlight and five key styles).

Maths, defaults, presets and look are written independently.
"""
from lib import F, I, A, PT, C, B, E, LI, vis
from px_common import G, PX, fx
from px_text import EASE, EASES
from c6_gen import C6, COMP_OPTS
import c6_font

EFFECTS = []


PACK = r"""
vec2 c6_pk(float q_v) { float q_h = floor(q_v / 64.0); return vec2(q_h, q_v - q_h * 64.0); }
float c6_upk(vec2 q_p) { return q_p.x * 64.0 + q_p.y; }
"""

# =========================================================================================================== Splash
SP_COMMON = C6 + PACK + r"""
int sp_n() { return int(particles + 0.5); }
ivec2 sp_tx(int q_k, int q_w) { return ivec2(q_k % q_w, q_k / q_w); }
"""

SP_TABLE = SP_COMMON + r"""
// emission point on the source: a random interior point, then a random ray to the alpha edge
bool sp_srcpt(vec3 q_h, bool q_edge, out vec2 q_p, out vec2 q_n) {
    vec2 q_L = aurea.layer.xy;
    for (int q_t = 0; q_t < 24; ++q_t) {
        vec3 q_r = q_hash3(vec3(q_h.xy * 977.0, float(q_t) + q_h.z * 31.0));
        vec2 q_c = q_r.xy * q_L;
        if (texture(aurea_source, px_uv(q_c)).a < 0.5) continue;
        if (!q_edge) { q_p = q_c; q_n = vec2(0.0, -1.0); return true; }
        float q_a = q_r.z * 6.2831853;
        vec2 q_d = vec2(cos(q_a), sin(q_a));
        float q_st = max(q_L.x, q_L.y) / 48.0;
        float q_lo = 0.0, q_hi = -1.0;
        for (int q_s = 1; q_s <= 48; ++q_s) {
            if (texture(aurea_source, px_uv(q_c + q_d * q_st * float(q_s))).a < 0.5) { q_hi = q_st * float(q_s); q_lo = q_hi - q_st; break; }
        }
        if (q_hi < 0.0) continue;
        for (int q_b = 0; q_b < 6; ++q_b) {
            float q_m = 0.5 * (q_lo + q_hi);
            if (texture(aurea_source, px_uv(q_c + q_d * q_m)).a < 0.5) q_hi = q_m; else q_lo = q_m;
        }
        q_p = q_c + q_d * q_lo;
        float q_e = 3.0;
        vec2 q_g = vec2(texture(aurea_source, px_uv(q_p + vec2(q_e, 0.0))).a - texture(aurea_source, px_uv(q_p - vec2(q_e, 0.0))).a,
                        texture(aurea_source, px_uv(q_p + vec2(0.0, q_e))).a - texture(aurea_source, px_uv(q_p - vec2(0.0, q_e))).a);
        q_n = length(q_g) > 1e-4 ? -normalize(q_g) : q_d;
        return true;
    }
    return false;
}
vec4 aurea_main(vec2 uv) {
    ivec2 q_c = ivec2(gl_FragCoord.xy);
    int q_w = int(aurea.resolution.x + 0.5);
    int q_k = q_c.y * q_w + q_c.x;
    int q_i = q_k / 2;
    if (q_i >= sp_n()) return vec4(0.0);
    bool q_b = (q_k & 1) == 1;
    float q_fi = float(q_i);
    vec3 q_h = q_hash3(vec3(q_fi, seed, 1.0)), q_h2 = q_hash3(vec3(q_fi, seed, 2.0)), q_h3 = q_hash3(vec3(q_fi, seed, 3.0));
    float q_k1 = max(px_k(), 1e-3);
    float q_dur = max(emitDuration, 0.0);
    float q_tb = emitStart + (burst > 0.5 ? q_h.x * min(q_dur, 0.08) : (q_fi + q_h.x) / float(sp_n()) * q_dur);
    float q_age = aurea.time.x - q_tb;
    float q_life = max(lifespan * (1.0 + (q_h.y * 2.0 - 1.0) * lifeRandom * 0.01), 0.02);
    if (q_age < 0.0 || q_age > q_life) return vec4(0.0);
    // emitter
    int q_em = int(emitter + 0.5);
    vec2 q_p0 = px_pt(emitPoint), q_n = vec2(0.0, -1.0);
    if (q_em == 1) q_p0 = mix(px_pt(emitPoint), px_pt(emitPoint2), q_h2.x);
    else if (q_em == 2) q_p0 = mix(px_pt(emitPoint), px_pt(emitPoint2), clamp((q_tb - emitStart) / max(q_dur, 1e-3), 0.0, 1.0));
    else if (q_em >= 3) { if (!sp_srcpt(q_h3, q_em == 3, q_p0, q_n)) return vec4(0.0); }
    float q_er = emitRadius * q_k1 * sqrt(q_h2.y);
    q_p0 += q_er * vec2(cos(q_h2.z * 6.2831853), sin(q_h2.z * 6.2831853));
    // launch velocity
    float q_dir = direction + (q_h3.x - 0.5) * spread;
    vec2 q_d = vec2(cos(q_dir), sin(q_dir));
    if (q_em == 3 || q_em == 4) q_d = normalize(mix(q_d, q_n, edgeNormal * 0.01) + 1e-5);
    vec2 q_v0 = q_d * speed * q_k1 * (1.0 + (q_h3.y * 2.0 - 1.0) * speedRandom * 0.01);
    vec2 q_g = vec2(cos(gravityDir), sin(gravityDir)) * gravity * q_k1;
    float q_kd = max(resistance, 0.0);
    vec2 q_pos, q_vel;
    if (q_kd < 1e-3) { q_pos = q_p0 + q_v0 * q_age + 0.5 * q_g * q_age * q_age; q_vel = q_v0 + q_g * q_age; }
    else {
        float q_e = exp(-q_kd * q_age), q_E = (1.0 - q_e) / q_kd;
        q_pos = q_p0 + q_v0 * q_E + q_g * (q_age - q_E) / q_kd;
        q_vel = q_v0 * q_e + q_g * (1.0 - q_e) / q_kd;
    }
    if (turbulence > 0.0) {
        vec3 q_np = vec3(q_p0 / max(turbScale * q_k1, 1.0), q_age * turbSpeed + seed);
        q_pos += vec2(q_noise(q_np), q_noise(q_np + vec3(17.3, 5.1, 0.0))) * turbulence * q_k1 * q_age;
    }
    if (floorOn > 0.5) {
        float q_fy = px_pt(vec2(0.5, floorY)).y;
        if (q_pos.y > q_fy) { q_pos.y = q_fy - (q_pos.y - q_fy) * bounce * 0.01 * exp(-(q_pos.y - q_fy) / max(80.0 * q_k1, 1.0)); q_vel.y *= -bounce * 0.01; }
    }
    float q_lf = q_age / q_life;
    float q_r = size * q_k1 * (1.0 + (q_h.z * 2.0 - 1.0) * sizeRandom * 0.01) * mix(1.0, sizeEnd * 0.01, q_lf);
    q_r *= smoothstep(0.0, 0.06, q_age) * (1.0 - smoothstep(1.0 - fadeOut * 0.01, 1.0, q_lf) * (fadeShrink > 0.5 ? 1.0 : 0.0));
    if (q_r <= 0.05) return vec4(0.0);
    if (!q_b) return vec4(c6_pk(q_pos.x), c6_pk(q_pos.y));
    return vec4(q_r, q_lf, q_vel / max(q_k1, 1e-3) / 1000.0);
}
"""

SP_FIELD = SP_COMMON + r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_p = px_px(uv);
    ivec2 q_ts = textureSize(spP, 0);
    int q_w = q_ts.x;
    int q_n = min(sp_n(), q_ts.x * q_ts.y / 2);
    int q_mode = int(renderMode + 0.5);
    float q_k1 = max(px_k(), 1e-3);
    float q_f = q_mode == 0 ? 0.0 : -1e3, q_wl = 0.0, q_ws = 0.0, q_wt = 0.0;
    for (int q_i = 0; q_i < 1200; ++q_i) {
        if (q_i >= q_n) break;
        vec4 q_b = texelFetch(spP, sp_tx(q_i * 2 + 1, q_w), 0);
        if (q_b.x <= 0.0) continue;
        vec4 q_a = texelFetch(spP, sp_tx(q_i * 2, q_w), 0);
        vec2 q_c = vec2(c6_upk(q_a.xy), c6_upk(q_a.zw));
        float q_r = q_b.x;
        vec2 q_v = q_b.zw * 1000.0 * q_k1;
        float q_sp = length(q_v);
        vec2 q_dl = q_p - q_c;
        float q_st = 1.0 + q_sp / (1000.0 * q_k1) * stretch * 0.01;
        float q_reach = q_r * (q_mode == 0 ? blobSize * 0.01 * 2.0 : 1.0) * q_st + 3.0;
        if (dot(q_dl, q_dl) > q_reach * q_reach * 4.0) continue;
        // stretch along velocity: shrink the coordinate along the motion direction
        if (q_sp > 1e-3) { vec2 q_u = q_v / q_sp; float q_al = dot(q_dl, q_u); q_dl = q_dl - q_u * q_al + q_u * (q_al / q_st); }
        float q_d = length(q_dl);
        float q_wgt;
        if (q_mode == 0) {                                    // liquid: smooth polynomial kernel
            float q_R = q_r * blobSize * 0.01 * 2.0;
            float q_x = clamp(1.0 - q_d * q_d / (q_R * q_R), 0.0, 1.0);
            q_wgt = q_x * q_x * q_x;
            q_f += q_wgt;
        } else if (q_mode == 1) {                             // droplets: max of normalised signed distance
            q_wgt = clamp(1.0 - q_d / q_r, 0.0, 1.0);
            q_f = max(q_f, (q_r - q_d) / max(q_r, 1.0));
        } else if (q_mode == 2) {                             // bubbles: rings
            float q_th = max(q_r * bubbleThickness * 0.01, 0.8);
            q_wgt = clamp(1.0 - abs(q_d - q_r) / (q_th * 2.0), 0.0, 1.0);
            q_f = max(q_f, (q_th - abs(q_d - q_r)) / max(q_r, 1.0));
        } else {                                              // glow: gaussian sum
            q_wgt = exp(-q_d * q_d / max(q_r * q_r, 1.0));
            q_f = max(q_f, 0.0) + q_wgt;
        }
        q_wl += q_wgt * q_b.y; q_ws += q_wgt * q_sp; q_wt += q_wgt;
    }
    float q_iw = q_wt > 1e-5 ? 1.0 / q_wt : 0.0;
    return vec4(q_f, q_wl * q_iw, q_ws * q_iw / max(speed * q_k1, 1.0), 1.0);
}
"""

SP_FINAL = SP_COMMON + r"""
vec3 sp_color(float q_life, float q_spd) {
    int q_m = int(colorMode + 0.5);
    if (q_m == 0) return color1.rgb;
    if (q_m == 1) return mix(color1.rgb, color2.rgb, clamp(q_life, 0.0, 1.0));
    return mix(color2.rgb, color1.rgb, clamp(q_spd, 0.0, 1.0));
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_ts = vec2(textureSize(spF, 0));
    vec2 q_fuv = aurea_layer_uv(uv);
    vec4 q_s = texture(spF, q_fuv);
    vec2 q_o = 1.0 / q_ts;
    float q_fx = texture(spF, q_fuv + vec2(q_o.x, 0.0)).x - texture(spF, q_fuv - vec2(q_o.x, 0.0)).x;
    float q_fy = texture(spF, q_fuv + vec2(0.0, q_o.y)).x - texture(spF, q_fuv - vec2(0.0, q_o.y)).x;
    vec2 q_px = aurea.layer.xy / q_ts;                                   // layer px per field texel
    vec2 q_grad = vec2(q_fx, q_fy) / (2.0 * q_px);                       // field units per px
    int q_mode = int(renderMode + 0.5);
    vec3 q_col = sp_color(q_s.y, q_s.z);
    vec4 q_out;
    if (q_mode == 3) {
        float q_g = (1.0 - exp(-max(q_s.x, 0.0) * glowIntensity * 0.01)) * opacity * 0.01;
        vec4 q_add = vec4(q_col * q_g, 0.0);
        if (int(composite + 0.5) == 0) return vec4(q_col * q_g, q_g);
        return vec4(q_src.rgb + q_add.rgb, max(q_src.a, q_g));
    }
    float q_thr = q_mode == 0 ? threshold * 0.01 : 0.0;
    float q_v = q_s.x - q_thr;
    float q_gl = max(length(q_grad), 1e-5);
    float q_cov = clamp(q_v / q_gl / max(edgeSoftness, 0.6) + 0.5, 0.0, 1.0);
    // height from the field: a bulging surface; normal from its gradient
    float q_hgt = q_mode == 0 ? clamp(q_v / max(1.0 - q_thr, 0.05), 0.0, 1.0) : clamp(q_v * 4.0, 0.0, 1.0);
    vec3 q_nrm = normalize(vec3(-q_grad * (q_mode == 0 ? 30.0 : 12.0) * aurea.layer.x / 1920.0 * depth * 0.01 / max(sqrt(q_hgt) + 0.15, 0.15), 1.0));
    vec3 q_L = normalize(vec3(cos(lightAngle), sin(lightAngle), 0.9));
    float q_dif = max(dot(q_nrm, q_L), 0.0);
    vec3 q_hv = normalize(q_L + vec3(0.0, 0.0, 1.0));
    float q_spc = pow(max(dot(q_nrm, q_hv), 0.0), mix(8.0, 120.0, glossiness * 0.01)) * highlight * 0.01;
    float q_rim = pow(1.0 - q_nrm.z, 2.0) * rim * 0.01;
    // refraction of the layer behind the liquid
    vec4 q_bg = texture(aurea_source, px_uv(px_px(uv) + q_nrm.xy * refraction * px_k()));
    vec3 q_bgc = q_bg.a > 0.0 ? q_bg.rgb / q_bg.a : q_col;
    vec3 q_body = mix(q_col, q_col * q_bgc, transparency * 0.01);
    vec3 q_c = q_body * mix(1.0, 0.55 + 0.6 * q_dif, shading * 0.01) + q_spc + q_rim * mix(q_col, vec3(1.0), 0.5);
    float q_a = q_cov * opacity * 0.01;
    q_out = vec4(q_c * q_a, q_a);
    return c6_comp(q_out, q_src, int(composite + 0.5));
}
"""


def splash():
    g = G()
    g.add(SP_TABLE, "spP", 0.125)
    g.add(SP_FIELD, "spF", 0.4, ["spP"])
    g.final(SP_FINAL, ["spF"])
    params = [
        E("emitter", "Emitter", ["Point", "Line", "Moving Point (write on)", "Layer Edges", "Layer Area"], 0),
        PT("emitPoint", "Emitter Position", (0.5, 0.75)), PT("emitPoint2", "Emitter End / Line End", (0.8, 0.75)),
        F("emitRadius", "Emitter Radius", 10, 0, 2000),
        I("particles", "Particles", 260, 1, 1200), F("emitStart", "Emit Start (s)", 0, -10, 600),
        F("emitDuration", "Emit Duration (s)", 0.8, 0, 600), B("burst", "Burst (all at once)", False),
        A("direction", "Direction", -90), A("spread", "Spread", 70, 0, 360),
        F("speed", "Velocity (px/s)", 900, 0, 20000), F("speedRandom", "Velocity Random (%)", 45, 0, 100),
        F("edgeNormal", "Follow Edge Normal (%)", 80, 0, 100),
        F("lifespan", "Life (s)", 1.6, 0.02, 60), F("lifeRandom", "Life Random (%)", 35, 0, 100),
        F("size", "Size (px)", 18, 0.5, 400), F("sizeRandom", "Size Random (%)", 50, 0, 100),
        F("sizeEnd", "Size At Death (%)", 40, 0, 300),
        F("fadeOut", "Shrink Out (% of life)", 25, 0, 100), B("fadeShrink", "Shrink At End", True),
        F("gravity", "Gravity (px/s²)", 2200, -20000, 20000), A("gravityDir", "Gravity Direction", 90),
        F("resistance", "Air Resistance", 0.6, 0, 20),
        F("turbulence", "Turbulence", 0, 0, 2000), F("turbScale", "Turbulence Scale", 300, 5, 5000), F("turbSpeed", "Turbulence Evolution", 0.6, 0, 20),
        B("floorOn", "Floor"), vis(F("floorY", "Floor Height", 0.92, -1, 2), "floorOn", True), vis(F("bounce", "Bounce (%)", 20, 0, 100), "floorOn", True),
        F("seed", "Random Seed", 1, 0, 10000),
        E("renderMode", "Render", ["Liquid (blobs)", "Droplets", "Bubbles", "Glow"], 0),
        vis(F("blobSize", "Blob Merge (%)", 100, 20, 400), "renderMode", 0), vis(F("threshold", "Surface Threshold (%)", 45, 1, 99), "renderMode", 0),
        vis(F("bubbleThickness", "Bubble Thickness (%)", 14, 1, 80), "renderMode", 2),
        vis(F("glowIntensity", "Glow Intensity (%)", 120, 1, 1000), "renderMode", 3),
        F("stretch", "Stretch With Speed (%)", 60, 0, 1000),
        E("colorMode", "Color", ["Solid", "Over Life", "By Speed"], 0),
        C("color1", "Color", "#2F9BFF"), C("color2", "Color 2 (end / slow)", "#0B2C6B"),
        F("opacity", "Opacity (%)", 100, 0, 100),
        F("shading", "Shading (%)", 70, 0, 100), F("depth", "Depth (%)", 100, 0, 400),
        F("highlight", "Highlight (%)", 80, 0, 300), F("glossiness", "Glossiness (%)", 70, 0, 100), A("lightAngle", "Light Angle", -135),
        F("rim", "Rim Light (%)", 40, 0, 200), F("refraction", "Refraction", 20, 0, 400), F("transparency", "Transparency (%)", 20, 0, 100),
        F("edgeSoftness", "Edge Softness", 1, 0.6, 20),
        E("composite", "Composite", COMP_OPTS, 1),
    ]
    presets = [
        {"name": "Flicky Liquid", "set": {"particles": 260, "speed": 1100, "spread": 60, "renderMode": 0, "color1": "#2F9BFF"}},
        {"name": "Thin & Short", "set": {"particles": 180, "size": 8, "lifespan": 0.7, "speed": 1500, "stretch": 300, "spread": 40}},
        {"name": "Bubbles", "set": {"renderMode": 2, "gravity": -300, "speed": 120, "spread": 120, "resistance": 1.5, "turbulence": 60,
                                    "lifespan": 3, "size": 26, "sizeEnd": 130, "color1": "#BFE9FF", "highlight": 140, "emitDuration": 3}},
        {"name": "Write On", "set": {"emitter": 2, "emitDuration": 1.5, "speed": 160, "gravity": 400, "spread": 360, "lifespan": 2.5,
                                     "particles": 500, "size": 14, "sizeEnd": 90, "color1": "#FF3D6E"}},
        {"name": "Fire", "set": {"renderMode": 3, "gravity": -900, "speed": 200, "spread": 50, "turbulence": 200, "colorMode": 1,
                                 "color1": "#FFD24A", "color2": "#FF2A00", "lifespan": 1.0, "sizeEnd": 10, "emitDuration": 3, "particles": 500}},
        {"name": "Smoke", "set": {"renderMode": 3, "gravity": -250, "speed": 120, "spread": 40, "turbulence": 140, "turbScale": 500,
                                  "size": 40, "sizeEnd": 260, "lifespan": 3.0, "colorMode": 1, "color1": "#BBBBBB", "color2": "#333333",
                                  "glowIntensity": 60, "emitDuration": 4}},
        {"name": "Milk Splash", "set": {"color1": "#F7F4EC", "transparency": 0, "highlight": 60, "speed": 1300, "particles": 400}},
        {"name": "Paint Burst", "set": {"burst": True, "spread": 360, "speed": 1400, "resistance": 2.5, "gravity": 600, "color1": "#FF5A1F"}},
        {"name": "Logo Melt", "set": {"emitter": 4, "speed": 60, "gravity": 1200, "spread": 30, "direction": 90, "particles": 600,
                                      "emitDuration": 2, "color1": "#E00034", "floorOn": True}},
        {"name": "Edge Splash", "set": {"emitter": 3, "speed": 700, "edgeNormal": 100, "particles": 500, "burst": True}},
    ]
    return fx("splash", "Splash", "Splash", "Simulation",
              "Procedural liquid particles: point, line, moving pen (write on) or the layer's edges and area as"
              " emitter; emit start, duration or burst; direction, spread, velocity and edge normal; life, size and"
              " their randomness with size over life; gravity with direction, air resistance, turbulence and a"
              " floor with bounce (closed form motion: exact at every frame, scrubbable); rendered as merging"
              " liquid blobs, droplets, bubbles or glow, stretched by speed, coloured solid, over life or by"
              " speed, with shading, highlight, rim and refraction of the layer. 10 presets.",
              params, g.passes, presets=presets)


EFFECTS.append(splash())

# ========================================================================================================== Liquids
LQ_COMMON = C6 + r"""
// container value (0..1) at layer px
float lq_cont(vec2 q_p) {
    int q_c = int(container + 0.5);
    if (q_c == 0) return texture(aurea_source, px_uv(q_p)).a;
    if (q_c == 3) return 1.0;
    vec2 q_cc = px_pt(boxCenter), q_hs = vec2(boxWidth, boxHeight) * 0.5 * px_k();
    vec2 q_d = q_p - q_cc;
    if (q_c == 1) {
        float q_r = min(boxRound * px_k(), min(q_hs.x, q_hs.y));
        vec2 q_q = abs(q_d) - q_hs + q_r;
        float q_sd = length(max(q_q, 0.0)) + min(max(q_q.x, q_q.y), 0.0) - q_r;
        return clamp(0.5 - q_sd, 0.0, 1.0);
    }
    float q_e = length(q_d / max(q_hs, vec2(1.0)));
    return clamp((1.0 - q_e) * min(q_hs.x, q_hs.y) + 0.5, 0.0, 1.0);
}
"""

LQ_B1 = LQ_COMMON + r"""
// per texel block: min x, min y, max x, max y of the container (layer px), sampled 3 x 3
vec4 aurea_main(vec2 uv) {
    vec2 q_base = px_px(uv);
    vec2 q_step = aurea.layer.xy * aurea.resolution.zw;
    vec4 q_r = vec4(1e5, 1e5, -1e5, -1e5);
    for (int q_j = 0; q_j < 3; ++q_j) for (int q_i = 0; q_i < 3; ++q_i) {
        vec2 q_p = q_base + (vec2(float(q_i), float(q_j)) - 1.0) * q_step / 3.0;
        if (lq_cont(q_p) >= 0.5) q_r = vec4(min(q_r.xy, q_p), max(q_r.zw, q_p));
    }
    return q_r;
}
"""

LQ_B1B = r"""
// texels on a 16 grid reduce their 16 x 16 tile of the block table
vec4 aurea_main(vec2 uv) {
    ivec2 q_c = ivec2(gl_FragCoord.xy);
    if ((q_c.x & 15) != 0 || (q_c.y & 15) != 0) return vec4(1e5, 1e5, -1e5, -1e5);
    ivec2 q_s = textureSize(lqB1, 0);
    vec4 q_r = vec4(1e5, 1e5, -1e5, -1e5);
    for (int q_j = 0; q_j < 16; ++q_j) for (int q_i = 0; q_i < 16; ++q_i) {
        ivec2 q_t = q_c + ivec2(q_i, q_j);
        if (q_t.x >= q_s.x || q_t.y >= q_s.y) continue;
        vec4 q_b = texelFetch(lqB1, q_t, 0);
        q_r = vec4(min(q_r.xy, q_b.xy), max(q_r.zw, q_b.zw));
    }
    return q_r;
}
"""

LQ_B2 = r"""
vec4 aurea_main(vec2 uv) {
    if (ivec2(gl_FragCoord.xy) != ivec2(0)) return vec4(0.0);
    ivec2 q_s = textureSize(lqB1b, 0);
    vec4 q_r = vec4(1e5, 1e5, -1e5, -1e5);
    for (int q_j = 0; q_j < 4096; q_j += 16) {
        if (q_j >= q_s.y) break;
        for (int q_i = 0; q_i < 4096; q_i += 16) {
            if (q_i >= q_s.x) break;
            vec4 q_b = texelFetch(lqB1b, ivec2(q_i, q_j), 0);
            q_r = vec4(min(q_r.xy, q_b.xy), max(q_r.zw, q_b.zw));
        }
    }
    if (q_r.x > q_r.z) q_r = vec4(0.0, 0.0, aurea.layer.xy);
    return q_r;
}
"""

LQ_FINAL = LQ_COMMON + r"""
float lq_level() {
    float q_l = level * 0.01;
    if (autoFill > 0.5) q_l = q_l * px_ease(clamp((aurea.time.x - fillStart) / max(fillDuration, 0.01), 0.0, 1.0), int(fillEase + 0.5));
    return q_l;
}
// surface height offset (px, positive = up) at layer x
float lq_wave(float q_x, float q_t, float q_w) {
    float q_k = 6.2831853 / max(waveLength * px_k(), 1.0);
    float q_h = waveHeight * px_k();
    float q_s = 0.0;
    q_s += sin(q_x * q_k - q_t * waveSpeed * 6.2831853) * 0.55;
    q_s += sin(q_x * q_k * 2.13 + q_t * waveSpeed * 4.7 + 1.7) * 0.28 * (0.5 + choppiness * 0.01);
    q_s += sin(q_x * q_k * 4.57 - q_t * waveSpeed * 9.1 + 4.1) * 0.17 * choppiness * 0.01;
    q_s += q_noise(vec3(q_x * q_k * 0.7, q_t * waveSpeed * 0.8, seed)) * 0.3;
    // sloshing: a damped standing tilt that starts at slosh start
    float q_ts = q_t - sloshStart;
    float q_sl = q_ts > 0.0 ? sin(q_ts * sloshFrequency * 6.2831853) * exp(-q_ts * sloshDamping) : 0.0;
    float q_tilt = tan(tiltAngle) + q_sl * sloshAmount * 0.01;
    return q_s * q_h - (q_x - q_w) * q_tilt;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec4 q_bb = texelFetch(lqB2, ivec2(0), 0);
    vec2 q_p = px_px(uv);
    float q_k = px_k();
    float q_t = aurea.time.x;
    float q_in = lq_cont(q_p);
    float q_cx = 0.5 * (q_bb.x + q_bb.z);
    float q_y0 = mix(q_bb.w, q_bb.y, lq_level());            // flat surface y (px, y down)
    float q_sy = q_y0 - lq_wave(q_p.x, q_t, q_cx);
    // meniscus: the surface creeps up the walls within a few px of the container edge
    if (meniscus > 0.0 && abs(q_p.y - q_sy) < meniscus * q_k * 3.0) {
        float q_wd = 1e3;
        for (int q_s = 1; q_s <= 16; ++q_s) {
            float q_o = float(q_s) * meniscus * q_k * 0.25;
            if (lq_cont(vec2(q_p.x - q_o, q_sy + 2.0)) < 0.5 || lq_cont(vec2(q_p.x + q_o, q_sy + 2.0)) < 0.5) { q_wd = q_o; break; }
        }
        q_sy -= meniscus * q_k * exp(-q_wd / max(meniscus * q_k * 0.6, 1.0));
    }
    float q_depth = q_p.y - q_sy;                              // px below the surface
    float q_aa = 1.0;
    float q_liq = clamp(q_depth / q_aa + 0.5, 0.0, 1.0) * q_in;
    // pour stream from above into the liquid
    float q_stream = 0.0;
    if (pourOn > 0.5 && lq_level() < level * 0.01 - 1e-3 || pourOn > 0.5 && autoFill < 0.5) {
        float q_sx = px_pt(vec2(pourX, 0.0)).x;
        float q_top = px_pt(vec2(0.0, pourTop)).y;
        float q_w = pourWidth * q_k * (1.0 + 0.25 * q_noise(vec3(q_p.y * 0.02 / q_k, q_t * 6.0, seed)));
        float q_wob = pourWobble * q_k * q_noise(vec3(q_p.y * 0.006 / q_k - q_t * 3.0, 0.0, seed + 7.0));
        if (q_p.y > q_top && q_p.y < q_sy + 4.0) q_stream = clamp(q_w * 0.5 - abs(q_p.x - q_sx - q_wob) + 0.5, 0.0, 1.0);
        // impact ring of foam
        float q_ir = abs(q_p.y - q_sy) < 10.0 * q_k ? exp(-abs(q_p.x - q_sx) / max(q_w * 1.6, 1.0)) : 0.0;
        q_liq = max(q_liq, q_ir * q_in * clamp(1.0 - abs(q_p.y - q_sy) / (10.0 * q_k), 0.0, 1.0));
    }
    float q_a = max(q_liq, q_stream);
    if (q_a <= 0.0) return int(composite + 0.5) == 1 ? vec4(0.0) : q_src;
    // body colour by depth
    float q_dd = clamp(q_depth / max(q_bb.w - q_bb.y, 1.0), 0.0, 1.0);
    vec3 q_body = mix(topColor.rgb, bottomColor.rgb, pow(q_dd, 0.8));
    // refraction and caustics
    vec2 q_off = vec2(q_noise(vec3(q_p * 0.01 / q_k, q_t * 0.6)), q_noise(vec3(q_p * 0.01 / q_k + 9.0, q_t * 0.6))) * refraction * q_k;
    vec4 q_bg = texture(aurea_source, px_uv(q_p + q_off));
    vec3 q_bgc = q_bg.a > 0.0 ? q_bg.rgb / q_bg.a : vec3(0.0);
    vec3 q_c = mix(q_body, q_body * (0.35 + q_bgc), transparency * 0.01 * q_bg.a);
    if (caustics > 0.0) {
        vec2 q_cp = q_p * 0.012 / q_k;
        float q_n1 = abs(q_noise(vec3(q_cp, q_t * 0.5))), q_n2 = abs(q_noise(vec3(q_cp * 1.7 + 3.1, q_t * 0.7)));
        float q_cs = pow(1.0 - min(q_n1, q_n2), 14.0);
        q_c += q_cs * caustics * 0.01 * (1.0 - q_dd) * mix(topColor.rgb, vec3(1.0), 0.6);
    }
    // bubbles rising in columns
    if (bubbles > 0.0) {
        float q_cw = 40.0 * q_k * bubbleSize * 0.01 * 3.0;
        float q_col = floor(q_p.x / q_cw);
        for (int q_j = -1; q_j <= 1; ++q_j) {
            float q_cc = q_col + float(q_j);
            vec3 q_h = q_hash3(vec3(q_cc, seed, 4.0));
            if (q_h.x > bubbles * 0.01) continue;
            float q_sp = bubbleSpeed * q_k * (0.6 + 0.8 * q_h.y);
            float q_r = bubbleSize * q_k * (0.4 + 0.6 * q_h.z);
            float q_span = max(q_bb.w - q_sy, 1.0) + q_r * 2.0;
            for (int q_b = 0; q_b < 3; ++q_b) {
                float q_ph = fract(q_t * q_sp / q_span + q_h.z * 7.0 + float(q_b) / 3.0);
                float q_by = q_bb.w - q_ph * q_span + q_r;
                float q_bx = (q_cc + 0.5) * q_cw + sin(q_t * 3.0 + q_h.y * 20.0 + float(q_b)) * q_cw * 0.2;
                float q_d = length(q_p - vec2(q_bx, q_by));
                float q_ring = clamp(1.0 - abs(q_d - q_r) / max(q_r * 0.18, 0.8), 0.0, 1.0) * 0.6 + clamp(1.0 - length(q_p - vec2(q_bx - q_r * 0.35, q_by - q_r * 0.35)) / max(q_r * 0.25, 0.7), 0.0, 1.0);
                if (q_by > q_sy) q_c = mix(q_c, bubbleColor.rgb, clamp(q_ring, 0.0, 1.0) * 0.8);
            }
        }
    }
    // foam and surface highlight line
    float q_fw = foamThickness * q_k * (0.7 + 0.6 * q_noise01(vec3(q_p.x * 0.03 / q_k, q_t, seed)));
    float q_foam = clamp(1.0 - q_depth / max(q_fw, 0.5), 0.0, 1.0) * step(-1.0, q_depth);
    q_c = mix(q_c, foamColor.rgb, q_foam * foamColor.a);
    // glass highlight streak for shaped containers
    if (int(container + 0.5) == 1 || int(container + 0.5) == 2) {
        vec2 q_cc = px_pt(boxCenter);
        float q_xr = (q_p.x - q_cc.x) / max(boxWidth * 0.5 * q_k, 1.0);
        q_c += exp(-pow((q_xr + 0.62) / 0.07, 2.0)) * glassHighlight * 0.01 + exp(-pow((q_xr - 0.75) / 0.03, 2.0)) * glassHighlight * 0.004;
    }
    if (q_stream > 0.0) q_c = mix(q_c, mix(topColor.rgb, vec3(1.0), 0.15), q_stream * (1.0 - q_liq));
    float q_op = liquidOpacity * 0.01 * q_a;
    vec4 q_lq = vec4(q_c * q_op, q_op);
    if (int(composite + 0.5) == 1) return q_lq;
    return q_lq + q_src * (1.0 - q_lq.a);
}
"""


def liquids():
    g = G()
    g.add(LQ_B1, "lqB1", 0.125)
    g.add(LQ_B1B, "lqB1b", 0.125, ["lqB1"])
    g.add(LQ_B2, "lqB2", 0.125, ["lqB1b"])
    g.final(LQ_FINAL, ["lqB2"])
    params = [
        E("container", "Container", ["Layer Alpha", "Rectangle", "Ellipse", "Whole Layer"], 0),
        vis(PT("boxCenter", "Container Center", (0.5, 0.55)), "container", (1, 2)),
        vis(F("boxWidth", "Container Width", 600, 2, 8000), "container", (1, 2)), vis(F("boxHeight", "Container Height", 700, 2, 8000), "container", (1, 2)),
        vis(F("boxRound", "Corner Roundness", 40, 0, 2000), "container", 1),
        F("level", "Fill Level (%)", 60, 0, 110),
        B("autoFill", "Animate Fill"), vis(F("fillStart", "Fill Start (s)", 0, -10, 600), "autoFill", True),
        vis(F("fillDuration", "Fill Duration (s)", 2.5, 0.01, 600), "autoFill", True), vis(E("fillEase", "Fill Easing", EASES, 2), "autoFill", True),
        F("waveHeight", "Wave Height", 14, 0, 1000), F("waveLength", "Wave Length", 420, 4, 10000), F("waveSpeed", "Wave Speed", 0.35, -20, 20),
        F("choppiness", "Choppiness (%)", 40, 0, 100),
        A("tiltAngle", "Surface Tilt", 0, -60, 60),
        F("sloshAmount", "Slosh (%)", 0, 0, 200), F("sloshStart", "Slosh Start (s)", 0, -10, 600),
        F("sloshFrequency", "Slosh Frequency (Hz)", 1.2, 0.05, 20), F("sloshDamping", "Slosh Damping", 1.2, 0, 20),
        F("meniscus", "Meniscus", 6, 0, 100),
        C("topColor", "Surface Color", "#3EC6FF"), C("bottomColor", "Deep Color", "#0A3F8C"), F("liquidOpacity", "Liquid Opacity (%)", 92, 0, 100),
        F("transparency", "Show Layer Through (%)", 30, 0, 100), F("refraction", "Refraction", 12, 0, 400),
        F("caustics", "Caustics (%)", 25, 0, 300),
        C("foamColor", "Foam Color", "#EAF8FF"), F("foamThickness", "Foam Thickness", 8, 0, 300),
        F("bubbles", "Bubbles (%)", 40, 0, 100), F("bubbleSize", "Bubble Size", 7, 1, 200), F("bubbleSpeed", "Bubble Speed (px/s)", 180, 0, 5000),
        C("bubbleColor", "Bubble Color", "#FFFFFF"),
        F("glassHighlight", "Glass Highlight (%)", 30, 0, 200),
        B("pourOn", "Pour Stream", False), vis(F("pourX", "Stream Position", 0.5, -1, 2), "pourOn", True),
        vis(F("pourTop", "Stream Top", 0.0, -1, 2), "pourOn", True), vis(F("pourWidth", "Stream Width", 26, 1, 1000), "pourOn", True),
        vis(F("pourWobble", "Stream Wobble", 6, 0, 400), "pourOn", True),
        F("seed", "Random Seed", 1, 0, 10000),
        E("composite", "Composite", ["Liquid Over Layer", "Liquid Only"], 0),
    ]
    presets = [
        {"name": "Water", "set": {}},
        {"name": "Fill Up Logo", "set": {"autoFill": True, "level": 100, "fillDuration": 3, "sloshAmount": 30, "sloshStart": 3}},
        {"name": "Glass Of Juice", "set": {"container": 1, "topColor": "#FFB627", "bottomColor": "#E85D04", "bubbles": 60, "glassHighlight": 60}},
        {"name": "Cola", "set": {"container": 1, "topColor": "#5C2A0E", "bottomColor": "#1C0A03", "foamColor": "#E9D8C4", "foamThickness": 30, "bubbles": 90, "bubbleSize": 4}},
        {"name": "Potion Flask", "set": {"container": 2, "topColor": "#B5FF3A", "bottomColor": "#1F7A00", "caustics": 90, "bubbles": 70, "waveHeight": 8}},
        {"name": "Slosh", "set": {"sloshAmount": 90, "sloshFrequency": 0.9, "sloshDamping": 0.8, "waveHeight": 22}},
        {"name": "Milk", "set": {"topColor": "#FFFFFF", "bottomColor": "#E8E2D6", "transparency": 0, "caustics": 0, "bubbles": 0, "foamThickness": 2}},
        {"name": "Lava", "set": {"topColor": "#FFB300", "bottomColor": "#B20000", "transparency": 0, "waveSpeed": 0.1, "choppiness": 90, "bubbles": 30, "bubbleColor": "#FFE29A", "caustics": 120}},
        {"name": "Pour In", "set": {"pourOn": True, "autoFill": True, "level": 90, "fillDuration": 3}},
    ]
    return fx("liquids", "Liquids", "Liquids", "Simulation",
              "Fills the layer's alpha (text, logo, shape), a rectangle, an ellipse or the whole layer with liquid:"
              " fill level or animated fill, waves with height, length, speed and choppiness, surface tilt,"
              " damped sloshing, meniscus at the walls, surface and deep colours, refraction and see-through,"
              " caustics, foam, rising bubbles, glass highlight and a pour stream with impact foam. 9 presets.",
              params, g.passes, presets=presets)


EFFECTS.append(liquids())
