"""PX Shadow Studio 3 and PX Extrude (independent counterparts of two Plugin Everything tools).

PX Shadow Studio 3
  Five shadow models from the layer's alpha, all with a directional light (angle, elevation) or a point light
  (position, height): Drop (offset, spread, size), Long (the silhouette swept away from the light, contact-hardening
  softness that grows with distance), Cast (the layer stands on a ground line and its shadow falls on the floor:
  length, lean, perspective taper, softness and fade growing with height; the ground can be found automatically at
  the bottom of the layer's content), Raytraced (the alpha, blurred into a rounded height field, is ray marched
  toward the light with penumbra estimation, so shapes shadow the floor and themselves) and Inner. Soft shadows are
  stochastic disc / cone samples with per-pixel rotation followed by a denoising blur. Colour: solid, from the layer
  (the colour of the casting pixel) or a near-to-far gradient.

PX Extrude
  A real 3D extrusion of the layer in the scene camera (shader3d): signed distance field of the alpha from two-sided
  jump flooding, sphere traced as a slab with separate front and back bevels (flat, chamfer, round, cove, step).
  The front face shows the layer itself (lit or unlit), the sides can stretch the layer's edge colours along the
  depth, use a solid colour or a front-to-back gradient; key light (angles or a linked 3D light), fill and ambient,
  specular with roughness, fresnel rim, studio reflection, soft self shadows and ambient occlusion.
"""
from lib import F, I, A, PT, C, B, E, LI, LY, vis
from px_common import G, PX, fx, dir_gauss

LIGHT = r"""
// light: 2D direction from a pixel toward the light (layer px), and the slope of the light ray (height per px)
vec2 ss_ldir(vec2 q_p, out float q_slope, out float q_dist) {
    if (lightType > 0.5) {
        vec2 q_l = px_pt(lightPos);
        vec2 q_d = q_l - q_p;
        q_dist = length(q_d);
        q_slope = lightHeight * px_k() / max(q_dist, 1.0);
        return q_dist > 1e-3 ? q_d / q_dist : vec2(0.0, -1.0);
    }
    float q_a = lightAngle;                          // angle params arrive in radians
    q_slope = tan(radians(clamp(lightElevation, 1.0, 89.0)));
    q_dist = 1e6;
    return -vec2(cos(q_a), sin(q_a));          // the angle is the direction the shadow falls
}
"""

SS_COMMON = PX + LIGHT + r"""
float ss_a(vec2 q_p) {          // layer alpha at layer px
    vec2 q_uv = px_uv(q_p);
    if (q_uv.x < 0.0 || q_uv.y < 0.0 || q_uv.x > 1.0 || q_uv.y > 1.0) return 0.0;
    return texture(aurea_source, q_uv).a;
}
vec4 ss_c(vec2 q_p) {
    vec2 q_uv = px_uv(q_p);
    if (q_uv.x < 0.0 || q_uv.y < 0.0 || q_uv.x > 1.0 || q_uv.y > 1.0) return vec4(0.0);
    return texture(aurea_source, q_uv);
}
"""

# ground line: lowest row holding content (texel (0, y) of ssR = row coverage at 1/8; ssG texel (0, 0) = ground y px)
SS_ROW = SS_COMMON + r"""
vec4 aurea_main(vec2 uv) {
    ivec2 q_c = ivec2(gl_FragCoord.xy);
    if (q_c.x != 0) return vec4(0.0);
    vec2 q_sz = vec2(textureSize(aurea_source, 0));
    float q_any = 0.0;
    float q_y = (float(q_c.y) + 0.5) * aurea.resolution.w;
    for (int q_i = 0; q_i < 512; ++q_i) {
        float q_x = (float(q_i) + 0.5) / 512.0;
        for (int q_j = 0; q_j < 4; ++q_j) {
            float q_yy = q_y + (float(q_j) - 1.5) * 0.25 * aurea.resolution.w;
            if (texture(aurea_source, vec2(q_x, q_yy)).a > 0.5) { q_any = 1.0; break; }
        }
        if (q_any > 0.0) break;
    }
    return vec4(q_any, 0.0, 0.0, 0.0);
}
"""

SS_GROUND = SS_COMMON + r"""
vec4 aurea_main(vec2 uv) {
    ivec2 q_c = ivec2(gl_FragCoord.xy);
    if (q_c.x != 0 || q_c.y != 0) return vec4(0.0);
    int q_H = textureSize(ssR, 0).y;
    bool q_dn = px_px(vec2(0.5, 0.75)).y > px_px(vec2(0.5, 0.25)).y;
    float q_lo = -1.0, q_hi = -1.0;
    for (int q_r = 0; q_r < 1024; ++q_r) {
        if (q_r >= q_H) break;
        if (texelFetch(ssR, ivec2(0, q_r), 0).x > 0.5) { if (q_lo < 0.0) q_lo = float(q_r); q_hi = float(q_r); }
    }
    if (q_lo < 0.0) return vec4(px_px(vec2(0.5, 0.5)).y, 0.0, 0.0, 0.0);
    float q_row = q_dn ? q_hi + 1.0 : q_lo;
    float q_gy = px_px(vec2(0.5, q_row / float(q_H))).y;
    return vec4(q_gy, 1.0, 0.0, 0.0);
}
"""

SS_MAIN = SS_COMMON + r"""
const float SS_GA = 2.39996323;
float ss_h(vec2 q_p) {          // smooth height field (blurred alpha) in px
    vec2 q_uv = px_uv(q_p);
    if (q_uv.x < 0.0 || q_uv.y < 0.0 || q_uv.x > 1.0 || q_uv.y > 1.0) return 0.0;
    float q_a = texture(ssbb, q_uv).a;
    return smoothstep(0.0, 1.0, q_a) * heightAmount * px_k();
}
// output: rgb = casting colour * shadow, a = shadow alpha (premultiplied)
vec4 aurea_main(vec2 uv) {
    vec2 q_p = px_px(uv);
    float q_k = px_k();
    int q_md = int(mode + 0.5);
    int q_ns = int(clamp(samples, 4.0, 64.0) + 0.5);
    float q_rot = q_jit0() * 6.2831853;
    float q_slope, q_ld;
    vec2 q_l = ss_ldir(q_p, q_slope, q_ld);
    vec4 q_acc = vec4(0.0);
    float q_dist01 = 0.0;
    if (q_md == 0 || q_md == 4) {
        // drop / inner: the silhouette offset away from the light, disc-averaged
        float q_d = shadowDistance * q_k;
        vec2 q_c = q_p + q_l * q_d;
        float q_sz = max(shadowSize * 0.01, 0.05);
        vec2 q_an = px_pt(vec2(0.5));
        float q_r = softness * q_k;
        for (int q_i = 0; q_i < 64; ++q_i) {
            if (q_i >= q_ns) break;
            float q_fr = sqrt((float(q_i) + 0.5) / float(q_ns));
            float q_a = float(q_i) * SS_GA + q_rot;
            vec2 q_q = q_an + (q_c + vec2(cos(q_a), sin(q_a)) * q_fr * q_r - q_an) / q_sz;
            q_acc += ss_c(q_q);
        }
        q_acc /= float(q_ns);
        float q_sp = clamp(spread * 0.01, 0.0, 0.99);
        float q_al = clamp(q_acc.a / (1.0 - q_sp), 0.0, 1.0);
        vec3 q_col = q_acc.a > 1e-4 ? q_acc.rgb / q_acc.a : vec3(0.0);
        if (q_md == 4) q_al = ss_a(q_p) * (1.0 - q_al);
        q_acc = vec4(q_col * q_al, q_al);
        q_dist01 = 0.0;
    } else if (q_md == 1) {
        // long shadow: march toward the light; the first hit is the caster; softness grows with the distance
        float q_L = shadowLength * q_k;
        float q_hit = -1.0; vec4 q_hc = vec4(0.0);
        float q_cov = 0.0;
        int q_rays = max(q_ns / 8, 1);
        for (int q_r = 0; q_r < 8; ++q_r) {
            if (q_r >= q_rays) break;
            float q_jr = fract(q_jit0() + float(q_r) * 0.618034);
            float q_ang = (q_jr - 0.5) * radians(softGrow) ;
            vec2 q_dir = vec2(q_l.x * cos(q_ang) - q_l.y * sin(q_ang), q_l.x * sin(q_ang) + q_l.y * cos(q_ang));
            for (int q_s = 0; q_s < 64; ++q_s) {
                float q_t = (float(q_s) + fract(q_jr * 7.31)) / 64.0 * q_L;
                if (q_t > q_ld) break;
                vec4 q_c = ss_c(q_p + q_dir * q_t);
                if (q_c.a > 0.5) {
                    q_cov += 1.0;
                    if (q_hit < 0.0 || q_t < q_hit) { q_hit = q_t; q_hc = q_c; }
                    break;
                }
            }
        }
        q_cov /= float(q_rays);
        if (q_hit >= 0.0) {
            q_dist01 = q_hit / max(q_L, 1.0);
            float q_al = q_cov * (1.0 - fade * 0.01 * q_dist01);
            vec3 q_col = q_hc.rgb / max(q_hc.a, 1e-4);
            q_acc = vec4(q_col * q_al, q_al);
        }
    } else if (q_md == 2) {
        // cast: the layer stands on the ground line; ground point p sees the object point at height H
        vec4 q_g = texelFetch(ssG, ivec2(0), 0);
        float q_gy = (autoGround > 0.5 ? q_g.x : px_pt(groundPoint).y) + groundOffset * q_k;
        float q_az = castAngle;
        vec2 q_D = castLength * 0.01 * vec2(cos(q_az), sin(q_az) * (1.0 - perspective * 0.007));   // floor flattening
        if (abs(q_D.y) < 0.02) q_D.y = q_D.y < 0.0 ? -0.02 : 0.02;
        float q_H = (q_p.y - q_gy) / q_D.y;
        if (q_H > 0.0) {
            float q_ax = px_pt(vec2(0.5)).x;
            float q_tp = 1.0 + taper * 0.01 * q_H / max(aurea.layer.y * 0.5, 1.0);
            float q_x = q_ax + (q_p.x - q_H * q_D.x - q_ax) * q_tp;
            vec2 q_o = vec2(q_x, q_gy - q_H);
            float q_r = (softness + softGrow * 0.01 * q_H) * q_k;
            for (int q_i = 0; q_i < 64; ++q_i) {
                if (q_i >= q_ns) break;
                float q_fr = sqrt((float(q_i) + 0.5) / float(q_ns));
                float q_a = float(q_i) * SS_GA + q_rot;
                q_acc += ss_c(q_o + vec2(cos(q_a), sin(q_a)) * q_fr * q_r);
            }
            q_acc /= float(q_ns);
            q_dist01 = clamp(q_H / max(aurea.layer.y * 0.5, 1.0), 0.0, 1.0);
            float q_al = q_acc.a * (1.0 - fade * 0.01 * q_dist01);
            vec3 q_col = q_acc.a > 1e-4 ? q_acc.rgb / q_acc.a : vec3(0.0);
            q_acc = vec4(q_col * q_al, q_al);
        }
        // contact shadow along the ground right under the object
        if (contact > 0.0) {
            float q_cy = abs(q_p.y - q_gy);
            float q_cr = contactSize * q_k;
            if (q_cy < q_cr * 2.0) {
                float q_s = 0.0;
                for (int q_i = 0; q_i < 8; ++q_i) {
                    float q_ox = (float(q_i) - 3.5) / 3.5 * q_cr;
                    q_s += ss_a(vec2(q_p.x + q_ox, q_gy - 2.0 * q_k));
                }
                float q_c = q_s / 8.0 * exp(-q_cy * q_cy / max(q_cr * q_cr * 0.5, 1e-3)) * contact * 0.01;
                q_acc = vec4(q_acc.rgb, max(q_acc.a, q_c));
            }
        }
    } else {
        // raytraced height field: march from the surface toward the light with penumbra estimation
        float q_h0 = ss_h(q_p);
        float q_res = 1.0;
        float q_kk = 2.0 + 60.0 / max(softness, 0.5);
        float q_tmax = min(shadowLength * q_k, q_ld);
        float q_t = (0.5 + q_jit0()) * 2.0 * q_k;
        vec4 q_hc = vec4(0.0);
        for (int q_s = 0; q_s < 72; ++q_s) {
            if (q_t > q_tmax) break;
            vec2 q_q = q_p + q_l * q_t;
            float q_ray = q_h0 + q_t * q_slope;
            float q_hh = ss_h(q_q);
            float q_cl = q_ray - q_hh;
            if (q_cl < 0.0) { q_res = 0.0; q_hc = ss_c(q_q); break; }
            float q_pen = q_kk * q_cl / q_t;
            if (q_pen < q_res) { q_res = q_pen; q_hc = ss_c(q_q); }
            q_t += max(q_cl * 0.5, 1.5 * q_k);
        }
        float q_al = 1.0 - clamp(q_res, 0.0, 1.0);
        if (selfShadow < 0.5) q_al *= 1.0 - ss_a(q_p);
        q_dist01 = clamp(q_t / max(q_tmax, 1.0), 0.0, 1.0);
        q_al *= 1.0 - fade * 0.01 * q_dist01;
        vec3 q_col = q_hc.a > 1e-4 ? q_hc.rgb / q_hc.a : vec3(0.0);
        q_acc = vec4(q_col * q_al, q_al);
    }
    // colour: solid, from the layer, or gradient near -> far; stored premultiplied with the distance in .rgb mix
    int q_cm = int(colorMode + 0.5);
    vec3 q_rgb = q_acc.a > 1e-5 ? q_acc.rgb / q_acc.a : vec3(0.0);
    if (q_cm == 0) q_rgb = shadowColor.rgb;
    else if (q_cm == 1) q_rgb = mix(shadowColor.rgb, q_rgb * shadowColor.rgb * 2.0, layerColorAmount * 0.01);
    else q_rgb = mix(shadowColor.rgb, shadowColor2.rgb, clamp(q_dist01 * 1.0, 0.0, 1.0));
    return vec4(q_rgb * q_acc.a, q_acc.a);
}
"""

SS_FINAL = PX + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec4 q_sh = texture(ssqb, uv);
    float q_op = shadowOpacity * 0.01 * shadowColor.a;
    q_sh *= q_op;
    int q_cmp = int(composite + 0.5);
    if (q_cmp == 1) return q_sh;
    if (q_cmp == 2) {        // shadow over the layer (inner / self shadows), multiplied into its colour
        vec3 q_m = mix(vec3(1.0), q_sh.a > 1e-5 ? q_sh.rgb / q_sh.a : vec3(0.0), q_sh.a);
        return vec4(q_src.rgb * q_m, q_src.a);
    }
    if (q_cmp == 3) return q_sh * (1.0 - q_src.a);
    int q_md = int(mode + 0.5);
    if (q_md == 4 || (q_md == 3 && selfShadow > 0.5)) {
        vec3 q_m = mix(vec3(1.0), q_sh.a > 1e-5 ? q_sh.rgb / q_sh.a : vec3(0.0), q_sh.a);
        vec4 q_o = vec4(q_src.rgb * q_m, q_src.a);
        return q_md == 4 ? q_o : q_o + q_sh * (1.0 - q_src.a);
    }
    return q_src + q_sh * (1.0 - q_src.a);
}
"""


def shadow_studio():
    g = G()
    hb = dir_gauss(g, "ssb", "aurea_source", "heightSmooth", "vec2(1.0, 0.0)", "vec2(0.0, 1.0)", 0.5,
                   prelude=PX)
    assert hb == "ssbb"
    g.add(SS_ROW, "ssR", 0.125)
    g.add(SS_GROUND, "ssG", 0.125, ["ssR"])
    g.add(SS_MAIN, "ssS", 0.5, ["ssbb", "ssG"])
    q = dir_gauss(g, "ssq", "ssS", "denoise", "vec2(1.0, 0.0)", "vec2(0.0, 1.0)", 0.5, prelude=PX)
    g.final(SS_FINAL, [q])
    params = [
        E("mode", "Shadow Type", ["Drop", "Long", "Cast (Floor)", "Raytraced", "Inner"], 1),
        E("lightType", "Light", ["Directional", "Point"], 0),
        A("lightAngle", "Shadow Direction", 45),
        F("lightElevation", "Light Elevation", 35, 1, 89),
        PT("lightPos", "Light Position", (0.2, 0.1)),
        F("lightHeight", "Light Height", 600, 1, 20000),
        F("shadowDistance", "Distance", 20, 0, 2000),
        F("shadowSize", "Size", 100, 5, 400),
        F("spread", "Spread", 0, 0, 99),
        F("shadowLength", "Length", 400, 0, 6000),
        B("autoGround", "Auto Ground (bottom of content)", True),
        PT("groundPoint", "Ground Line", (0.5, 0.75)),
        F("groundOffset", "Ground Offset", 0, -2000, 2000),
        F("castLength", "Cast Length %", 80, 0, 400),
        A("castAngle", "Cast Direction", -60),
        F("perspective", "Floor Perspective", 45, 1, 100),
        F("taper", "Perspective Taper", 20, -90, 300),
        F("contact", "Contact Shadow", 60, 0, 100),
        F("contactSize", "Contact Size", 14, 1, 200),
        F("heightAmount", "Height", 60, 0, 1000),
        F("heightSmooth", "Height Roundness", 6, 0, 100),
        B("selfShadow", "Shadow On The Layer", True),
        F("softness", "Softness", 6, 0, 400),
        F("softGrow", "Softness Growth", 10, 0, 100),
        F("fade", "Fade With Distance", 60, 0, 100),
        I("samples", "Samples", 24, 4, 64),
        F("denoise", "Smoothing", 1.0, 0, 20),
        E("colorMode", "Shadow Colour", ["Solid", "From Layer", "Gradient Near to Far"], 0),
        C("shadowColor", "Colour", "#000000"),
        C("shadowColor2", "Far Colour", "#1E2A5A"),
        F("layerColorAmount", "Layer Colour Amount", 70, 0, 100),
        F("shadowOpacity", "Opacity", 70, 0, 100),
        E("composite", "Composite", ["Behind Layer", "Shadow Only", "Multiply Over Layer", "Shadow Cut Out"], 0),
    ]
    gates = {"lightPos": ("lightType", 1), "lightHeight": ("lightType", 1), "lightElevation": ("lightType", 0),
             "groundPoint": ("autoGround", False), "shadowColor2": ("colorMode", 2),
             "layerColorAmount": ("colorMode", 1), "heightAmount": ("mode", 3), "heightSmooth": ("mode", 3),
             "selfShadow": ("mode", 3), "castLength": ("mode", 2), "castAngle": ("mode", 2),
             "perspective": ("mode", 2), "taper": ("mode", 2), "contact": ("mode", 2), "contactSize": ("mode", 2),
             "autoGround": ("mode", 2), "groundOffset": ("mode", 2), "shadowLength": None, "spread": None}
    params = [vis(q, *gates[q["id"]]) if gates.get(q["id"]) else q for q in params]
    presets = [
        {"name": "Soft Drop", "set": {"mode": 0, "shadowDistance": 24, "softness": 28, "shadowOpacity": 55}},
        {"name": "Flat Long Shadow", "set": {"mode": 1, "shadowLength": 900, "softGrow": 0, "fade": 0,
                                             "shadowColor": "#2B1630", "shadowOpacity": 60}},
        {"name": "Fading Long Shadow", "set": {"mode": 1, "shadowLength": 600, "softGrow": 14, "fade": 90}},
        {"name": "Sunset Floor Cast", "set": {"mode": 2, "castLength": 210, "castAngle": -32, "perspective": 30,
                                              "softness": 2, "softGrow": 7, "fade": 45, "contact": 70}},
        {"name": "Back Light Cast", "set": {"mode": 2, "castLength": 120, "castAngle": 100, "perspective": 25,
                                            "taper": 40, "softGrow": 6, "fade": 40, "contact": 60}},
        {"name": "Raytraced Relief", "set": {"mode": 3, "heightAmount": 80, "heightSmooth": 10, "lightElevation": 25,
                                             "softness": 10, "shadowLength": 700}},
        {"name": "Point Light Rays", "set": {"mode": 1, "lightType": 1, "lightPos": [0.5, 0.05], "shadowLength": 1400,
                                             "fade": 80, "softGrow": 6}},
        {"name": "Coloured Glass Shadow", "set": {"mode": 0, "colorMode": 1, "shadowDistance": 40, "softness": 18,
                                                  "shadowOpacity": 80}},
        {"name": "Inner Shadow", "set": {"mode": 4, "shadowDistance": 10, "softness": 10, "shadowOpacity": 75}},
    ]
    return fx("shadow-studio", "PX Shadow Studio 3", "Shadow Studio 3", "Perspective",
              "Shadows from the layer's alpha with a directional or point light: drop (distance, size, spread), long"
              " (swept away from the light, softness growing with distance), cast on a floor (automatic ground line,"
              " length, lean, perspective taper, height-dependent softness and fade, contact shadow), raytraced"
              " height field (rounded relief, penumbra soft shadows on the floor and the layer) and inner shadow;"
              " solid, layer or near-to-far gradient colour; stochastic sampling with denoising.",
              params, g.passes, presets=presets, margin=600)


# ------------------------------------------------------------------------------------------------------ Extrude
def extrude():
    from vx_3d import jfa2
    g = G()
    pre = PX
    jglsl, jin = jfa2(g, "xj", "texture(aurea_source, uv).a", "true", 1.0, pre)
    body = PX + jglsl + r"""
// ---- extrusion slab with separate front / back bevels; object local px, x right, y down, z away from camera
float ex_bev(float q_d2, float q_z, float q_hz, float q_b, int q_pr) {
    float q_az = abs(q_z);
    vec2 q_w0 = vec2(q_d2, q_az - q_hz);
    float q_box = min(max(q_w0.x, q_w0.y), 0.0) + length(max(q_w0, 0.0));
    q_b = clamp(q_b, 0.0, q_hz * 0.98);
    if (q_b < 0.01 || q_pr == 0) return q_box;
    vec2 q_w = vec2(q_d2 + q_b, q_az - q_hz + q_b);
    float q_rd = min(max(q_w.x, q_w.y), 0.0) + length(max(q_w, 0.0)) - q_b;
    if (q_pr == 1) return max(q_box, (q_d2 + q_az - q_hz + q_b) * 0.70710678);
    if (q_pr == 2) return q_rd;
    if (q_pr == 3) return max(q_box, q_b - length(q_w0));
    return min(max(q_d2 + q_b, q_az - q_hz), max(q_d2, q_az - q_hz + q_b * 0.5));
}
float ex_d2(vec2 q_xy) {
    vec2 q_lu = q_xy / aurea.layer.xy + 0.5;
    return vx_xj_sd(aurea_uv_from_layer(q_lu)) - expand;
}
float ex_zc() { int q_d = int(direction + 0.5); return q_d == 0 ? depth * 0.5 : (q_d == 1 ? 0.0 : -depth * 0.5); }
float ex_map(vec3 q_p) {
    float q_d2 = ex_d2(q_p.xy);
    float q_z = q_p.z - ex_zc();
    float q_hz = max(depth * 0.5, 0.5);
    bool q_front = q_z < 0.0;
    return ex_bev(q_d2, q_z, q_hz, q_front ? bevelFront : bevelBack, int((q_front ? profileFront : profileBack) + 0.5));
}
vec3 ex_norm(vec3 q_p, float q_e) {
    vec3 q_n = vec3(0.0);
    for (int q_k = 0; q_k < 4; ++q_k) {
        vec3 q_s = 2.0 * vec3(float(((q_k + 3) >> 1) & 1), float((q_k >> 1) & 1), float(q_k & 1)) - 1.0;
        q_n += q_s * ex_map(q_p + q_s * q_e);
    }
    return normalize(q_n);
}
vec4 ex_layer(vec2 q_xy) {            // the layer at object local px
    vec2 q_lu = q_xy / aurea.layer.xy + 0.5;
    vec2 q_uv = aurea_uv_from_layer(q_lu);
    if (q_uv.x < 0.0 || q_uv.y < 0.0 || q_uv.x > 1.0 || q_uv.y > 1.0) return vec4(0.0);
    return texture(aurea_source, q_uv);
}
vec3 ex_unpm(vec4 q_c) { return q_c.a > 1e-4 ? q_c.rgb / q_c.a : vec3(0.0); }
mat3 ex_rot(vec3 q_a) {
    float q_cx = cos(q_a.x), q_sx = sin(q_a.x), q_cy = cos(q_a.y), q_sy = sin(q_a.y), q_cz = cos(q_a.z), q_sz = sin(q_a.z);
    mat3 q_x = mat3(1.0, 0.0, 0.0, 0.0, q_cx, q_sx, 0.0, -q_sx, q_cx);
    mat3 q_y = mat3(q_cy, 0.0, -q_sy, 0.0, 1.0, 0.0, q_sy, 0.0, q_cy);
    mat3 q_z = mat3(q_cz, q_sz, 0.0, -q_sz, q_cz, 0.0, 0.0, 0.0, 1.0);
    return q_z * q_y * q_x;
}
vec3 ex_studio(vec3 q_d) {           // simple studio environment for reflections (world dir, y down)
    float q_up = -q_d.y;
    vec3 q_c = mix(envGround.rgb, envSky.rgb, smoothstep(-0.2, 0.6, q_up));
    float q_soft = pow(max(dot(q_d, normalize(vec3(-0.5, -0.6, -0.6))), 0.0), 24.0) * 4.0;
    float q_strip = smoothstep(0.92, 0.99, abs(q_d.x)) * smoothstep(-0.3, 0.3, q_up) * 1.5;
    return q_c + vec3(q_soft + q_strip) * envSky.rgb;
}
vec4 aurea_main(vec2 uv) {
    vec3 q_ro, q_rd;
    aurea_ray(uv, q_ro, q_rd);
    // object frame: the layer's centre in the comp, offsets, rotation (+ spin), scale
    vec3 q_c = vec3(aurea_comp_px(aurea_uv_from_layer(vec2(0.5))), 0.0) + vec3(offsetX, offsetY, offsetZ);
    vec3 q_ang = vec3(rotX, rotY, rotZ) + radians(vec3(spinX, spinY, spinZ)) * aurea.time.x;
    mat3 q_R = ex_rot(q_ang);
    mat3 q_Ri = transpose(q_R);
    float q_s = max(objScale * 0.01, 1e-3);
    vec3 q_lo = q_Ri * (q_ro - q_c) / q_s, q_ld = q_Ri * q_rd;
    // slab bounds
    vec3 q_b = vec3(aurea.layer.xy * 0.5 + max(expand, 0.0) + 2.0, depth * 0.5 + 2.0);
    vec3 q_bc = vec3(0.0, 0.0, ex_zc());
    vec3 q_iv = 1.0 / (abs(q_ld) + 1e-9) * sign(q_ld + 1e-12);
    vec3 q_ta = (q_bc - q_b - q_lo) * q_iv, q_tb = (q_bc + q_b - q_lo) * q_iv;
    vec3 q_mn = min(q_ta, q_tb), q_mx = max(q_ta, q_tb);
    float q_t0 = max(max(max(q_mn.x, q_mn.y), q_mn.z), 0.0), q_t1 = min(min(q_mx.x, q_mx.y), q_mx.z);
    if (q_t1 <= q_t0) return vec4(0.0);
    int q_q = int(quality + 0.5);
    int q_steps = q_q == 0 ? 80 : (q_q == 1 ? 150 : 260);
    float q_px = 1.0 / max(aurea.lens.w * max(aurea.layer.z, 1e-3), 1e-3);
    float q_t = q_t0, q_dmin = 1e9, q_tmin = q_t0;
    bool q_hit = false;
    for (int q_i = 0; q_i < 260; ++q_i) {
        if (q_i >= q_steps || q_t > q_t1) break;
        float q_d = ex_map(q_lo + q_ld * q_t);
        float q_eps = max(q_t * q_px * 0.5, 0.05);
        if (q_d / max(q_t * q_px, 1e-4) < q_dmin / max(q_tmin * q_px, 1e-4)) { q_dmin = q_d; q_tmin = q_t; }
        if (q_d < q_eps) { q_hit = true; break; }
        q_t += q_d * 0.7;
    }
    float q_cov = q_hit ? 1.0 : clamp(1.0 - q_dmin / max(q_tmin * q_px * 1.2, 1e-4), 0.0, 1.0);
    if (!q_hit) { if (q_cov <= 0.0) return vec4(0.0); q_t = q_tmin; }
    vec3 q_p = q_lo + q_ld * q_t;
    vec3 q_nl = ex_norm(q_p, max(q_t * q_px * 0.75, 0.25));
    vec3 q_n = q_R * q_nl;
    vec3 q_v = -q_rd;
    float q_z = q_p.z - ex_zc();
    float q_hz = max(depth * 0.5, 0.5);
    float q_d2 = ex_d2(q_p.xy);
    // which part: front face, back face, bevel or side (by the local normal)
    float q_fz = -q_nl.z;
    int q_part = q_fz > 0.97 ? 0 : (q_fz < -0.97 ? 1 : (abs(q_nl.z) > 0.08 ? 2 : 3));
    vec2 q_g2 = normalize(vec2(ex_d2(q_p.xy + vec2(1.0, 0.0)) - ex_d2(q_p.xy - vec2(1.0, 0.0)),
                               ex_d2(q_p.xy + vec2(0.0, 1.0)) - ex_d2(q_p.xy - vec2(0.0, 1.0))) + 1e-6);
    // edge colour: the layer just inside the outline next to this point
    vec3 q_edge = ex_unpm(ex_layer(q_p.xy - q_g2 * (q_d2 + edgeInset)));
    vec3 q_alb;
    bool q_unlit = false;
    float q_dz = clamp((q_z + q_hz) / (2.0 * q_hz), 0.0, 1.0);       // 0 front .. 1 back
    if (q_part == 0) {
        vec4 q_l = ex_layer(q_p.xy);
        q_alb = int(faceMode + 0.5) == 0 ? ex_unpm(q_l) : faceColor.rgb;
        if (q_l.a < 0.02 && int(faceMode + 0.5) == 0) q_alb = q_edge;
        q_unlit = lightFace < 0.5;
    } else if (q_part == 1) {
        q_alb = int(backMode + 0.5) == 0 ? ex_unpm(ex_layer(q_p.xy)) : backColor.rgb;
    } else if (q_part == 2) {
        int q_bm = int(bevelMode + 0.5);
        q_alb = q_bm == 0 ? q_edge : (q_bm == 1 ? bevelColor.rgb : ex_unpm(ex_layer(q_p.xy)));
    } else {
        int q_sm = int(sideMode + 0.5);
        if (q_sm == 0) q_alb = q_edge * sideDarken * 0.01;
        else if (q_sm == 1) q_alb = sideColor.rgb;
        else q_alb = mix(sideColor.rgb, sideColor2.rgb, q_dz);
        if (sideStripes > 0.0) q_alb *= 1.0 - 0.25 * step(0.5, fract(q_dz * sideStripes));
    }
    // lighting
    vec3 q_L;
    if (aurea_layer_valid(lightLayer)) q_L = normalize(aurea_layer_position(lightLayer) - (q_c + q_R * q_p * q_s));
    else { float q_az = keyAzimuth, q_el = keyElevation;
           q_L = normalize(vec3(sin(q_az) * cos(q_el), -sin(q_el), -cos(q_az) * cos(q_el))); }
    float q_ndl = max(dot(q_n, q_L), 0.0);
    // soft self shadow: march toward the light in object space
    float q_sh = 1.0;
    if (shadows > 0.5 && q_ndl > 0.0) {
        vec3 q_sl = q_Ri * q_L;
        float q_st = 1.0, q_res = 1.0;
        vec3 q_sp = q_p + q_nl * 1.0;
        for (int q_i = 0; q_i < 48; ++q_i) {
            float q_d = ex_map(q_sp + q_sl * q_st);
            if (q_d < 0.05) { q_res = 0.0; break; }
            q_res = min(q_res, (2.0 + 40.0 / max(shadowSoft, 0.5)) * q_d / q_st);
            q_st += clamp(q_d, 0.5, 40.0);
            if (q_st > 3000.0) break;
        }
        q_sh = clamp(q_res, 0.0, 1.0);
    }
    float q_ao = 1.0;
    if (aoAmount > 0.0) {
        float q_o = 0.0, q_w = 1.0;
        for (int q_i = 0; q_i < 5; ++q_i) {
            float q_h = aoRadius * (0.1 + 0.9 * float(q_i) / 4.0);
            q_o += max(q_h - ex_map(q_p + q_nl * q_h), 0.0) * q_w; q_w *= 0.7;
        }
        q_ao = clamp(1.0 - aoAmount * 0.01 * q_o / max(aoRadius, 1.0) * 1.2, 0.0, 1.0);
    }
    vec3 q_h = normalize(q_L + q_v);
    float q_rg = clamp(roughness * 0.01, 0.02, 1.0);
    float q_sp = pow(max(dot(q_n, q_h), 0.0), 2.0 / (q_rg * q_rg * q_rg * q_rg) + 1.0) * (1.0 - q_rg) * 2.0;
    float q_fr = pow(1.0 - max(dot(q_n, q_v), 0.0), 5.0);
    vec3 q_key = keyColor.rgb * keyIntensity * 0.01;
    vec3 q_fill = fillColor.rgb * fillIntensity * 0.01 * (0.5 + 0.5 * max(dot(q_n, normalize(vec3(0.6, 0.2, -0.7))), 0.0));
    vec3 q_amb = ambientColor.rgb * ambientIntensity * 0.01 * q_ao;
    vec3 q_refl = ex_studio(reflect(-q_v, q_n)) * reflection * 0.01 * mix(0.04, 1.0, q_fr);
    vec3 q_col = q_alb * (q_key * q_ndl * q_sh + q_fill + q_amb) + q_key * q_sp * specular * 0.01 * q_sh + q_refl
               + rimColor.rgb * q_fr * rim * 0.01;
    if (q_unlit) q_col = mix(q_alb, q_col, 0.0) + q_refl * 0.25 + q_key * q_sp * specular * 0.01 * q_sh * 0.5;
    q_col *= exp2(exposure);
    return vec4(q_col * q_cov, q_cov);
}
"""
    g.add(body, "exR", 1.0, jin)
    final = PX + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_o = texture(exR, uv);
    vec4 q_s = texture(aurea_source, uv);
    int q_m = int(outMode + 0.5);
    if (q_m == 0) return q_o;
    if (q_m == 1) return q_o + q_s * (1.0 - q_o.a);
    return vec4(q_o.a);
}
"""
    g.final(final, ["exR"])
    profiles = ["Flat", "Chamfer", "Round", "Cove", "Step"]
    params = [
        F("depth", "Extrusion Depth", 60, 0, 4000),
        E("direction", "Extrude Direction", ["Back", "Centered", "Front"], 0),
        F("expand", "Outline Expand", 0, -40, 40),
        E("profileFront", "Front Bevel", profiles, 2),
        F("bevelFront", "Front Bevel Size", 4, 0, 200),
        E("profileBack", "Back Bevel", profiles, 0),
        F("bevelBack", "Back Bevel Size", 0, 0, 200),
        F("offsetX", "Offset X", 0, -20000, 20000),
        F("offsetY", "Offset Y", 0, -20000, 20000),
        F("offsetZ", "Offset Z", 0, -20000, 20000),
        A("rotX", "Rotation X", -18, -3600, 3600),
        A("rotY", "Rotation Y", 28, -3600, 3600),
        A("rotZ", "Rotation Z", 0, -3600, 3600),
        F("spinX", "Spin X (deg/s)", 0, -3600, 3600),
        F("spinY", "Spin Y (deg/s)", 0, -3600, 3600),
        F("spinZ", "Spin Z (deg/s)", 0, -3600, 3600),
        F("objScale", "Scale", 100, 1, 1000),
        E("faceMode", "Front Face", ["Layer", "Solid Colour"], 0),
        C("faceColor", "Front Colour", "#FFFFFF"),
        B("lightFace", "Light The Front Face", True),
        E("sideMode", "Sides", ["Layer Edge Colour", "Solid Colour", "Gradient Front to Back"], 0),
        F("sideDarken", "Side Brightness", 70, 0, 200),
        C("sideColor", "Side Colour", "#3A3F4A"),
        C("sideColor2", "Side Back Colour", "#0E1014"),
        F("sideStripes", "Side Bands", 0, 0, 50),
        F("edgeInset", "Edge Colour Inset", 2, 0, 50),
        E("bevelMode", "Bevel", ["Layer Edge Colour", "Solid Colour", "Layer"], 0),
        C("bevelColor", "Bevel Colour", "#E8C46A"),
        E("backMode", "Back Face", ["Layer", "Solid Colour"], 1),
        C("backColor", "Back Colour", "#202020"),
        A("keyAzimuth", "Key Light Azimuth", -35, -180, 180),
        A("keyElevation", "Key Light Elevation", 40, -90, 90),
        LY("lightLayer", "Key Light Layer", ("light", "null")),
        C("keyColor", "Key Colour", "#FFFFFF"),
        F("keyIntensity", "Key Intensity", 100, 0, 1000),
        C("fillColor", "Fill Colour", "#9DB8FF"),
        F("fillIntensity", "Fill Intensity", 25, 0, 500),
        C("ambientColor", "Ambient Colour", "#FFFFFF"),
        F("ambientIntensity", "Ambient", 30, 0, 500),
        F("specular", "Specular", 60, 0, 500),
        F("roughness", "Roughness", 35, 0, 100),
        F("reflection", "Reflection", 20, 0, 200),
        C("envSky", "Studio Light Colour", "#FFFFFF"),
        C("envGround", "Studio Floor Colour", "#202024"),
        F("rim", "Rim Light", 20, 0, 400),
        C("rimColor", "Rim Colour", "#FFFFFF"),
        B("shadows", "Self Shadows", True),
        F("shadowSoft", "Shadow Softness", 25, 0, 100),
        F("aoAmount", "Ambient Occlusion", 50, 0, 200),
        F("aoRadius", "Occlusion Radius", 12, 1, 400),
        F("exposure", "Exposure", 0, -6, 6),
        E("quality", "Quality", ["Draft", "Normal", "High"], 1),
        E("outMode", "Output", ["Extrusion", "Extrusion Over Layer", "Matte"], 0),
    ]
    gates = {"faceColor": ("faceMode", 1), "sideColor": ("sideMode", 1), "sideDarken": ("sideMode", 0),
             "bevelColor": ("bevelMode", 1), "backColor": ("backMode", 1), "shadowSoft": ("shadows", True)}
    params = [vis(q, *gates[q["id"]]) if q["id"] in gates else q for q in params]
    presets = [
        {"name": "Classic Edge Stretch", "set": {"depth": 60, "sideMode": 0, "profileFront": 0, "bevelFront": 0}},
        {"name": "Gold Bevel", "set": {"depth": 50, "bevelMode": 1, "bevelColor": "#E5B04A", "bevelFront": 6,
                                       "profileFront": 2, "sideMode": 1, "sideColor": "#7A5418", "specular": 160,
                                       "roughness": 22, "reflection": 70}},
        {"name": "Deep Gradient Sides", "set": {"depth": 300, "sideMode": 2, "sideColor": "#FF6A3D",
                                                "sideColor2": "#2A0E3D", "rotX": -25, "rotY": 35}},
        {"name": "Chamfered Plastic", "set": {"depth": 40, "profileFront": 1, "bevelFront": 8, "profileBack": 1,
                                              "bevelBack": 8, "sideMode": 1, "sideColor": "#2B6BFF", "bevelMode": 1,
                                              "bevelColor": "#5C8DFF", "roughness": 45}},
        {"name": "Retro Bands", "set": {"depth": 220, "sideMode": 2, "sideColor": "#FFD23F", "sideColor2": "#EE4266",
                                        "sideStripes": 8, "lightFace": False, "rotX": -10, "rotY": 40}},
        {"name": "Turntable", "set": {"depth": 80, "spinY": 45, "rotX": -12, "rotY": 0}},
    ]
    return fx("extrude", "PX Extrude", "Extrude", "Perspective",
              "Real 3D extrusion of the layer in the comp camera: jump-flooding distance field, sphere-traced slab"
              " with separate front / back bevels (flat, chamfer, round, cove, step), extrude back / centred / front,"
              " offset, rotation, spin, scale; front face shows the layer (lit or unlit), sides stretch the layer's"
              " edge colours or use solid / gradient colours with bands, bevel and back materials; key light (angles"
              " or a linked light), fill, ambient, specular, roughness, studio reflection, rim, soft self shadows,"
              " ambient occlusion; extrusion, over layer or matte output.",
              params, g.passes, presets=presets, kind="shader3d", margin=600)


EFFECTS = [shadow_studio(), extrude()]
