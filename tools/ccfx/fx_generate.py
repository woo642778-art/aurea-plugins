"""CC Generate (v2): Glue Gun, Light Burst 2.5, Light Rays, Light Sweep, Threads.

Light Burst and Light Rays accumulate along exact radial lines in three passes of 16 jittered taps
(4096 samples per pixel, geometric spacing so the streaks have no gaps at any length). Light Sweep lights
the alpha edges from the gradient of a gaussian of the alpha, so the edge highlight has a constant,
resolution-independent thickness. Glue Gun is an analytic metaball height field with exact gradients that
refracts and reflects the layer. Threads is a procedural weave with cylindrical thread profiles, weave
shadowing and fibre texture, coloured by a gaussian of the layer.
"""
from lib import F, A, PT, C, B, E
from qlib import gauss_hv
from cc_common import G, fx
from fx_blur import radial_chain2


# ---------------------------------------------------------------- Light Burst 2.5
def light_burst():
    g = G()
    g.add(r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_c = texture(aurea_source, uv);
    float q_l = cc_lum(q_c.rgb / max(q_c.a, 1e-5));
    return q_c * (0.3 + 1.7 * smoothstep(0.2, 1.0, q_l) + max(q_l - 1.0, 0.0));
}""", "lbe", 0.5, None)
    b = "cc_i(burst)"
    ray = radial_chain2(g, "lbr", "rayLength > 0.0 && intensity > 0.0",
                        "(-log(max(1.0 - rayLength * 0.0095, 0.02)))", f"({b} == 2 ? 0.5 : 0.0)",
                        f"({b} == 1 ? 3.0 : 0.0)", "false", scale=0.5, src="lbe")
    body = rf"""
vec4 aurea_main(vec2 uv) {{
    vec4 q_s = texture(aurea_source, uv);
    vec4 q_r = q_up({ray}, uv) * intensity * 0.016;
    if (setColor > 0.5) q_r.rgb = color.rgb * cc_lum(q_r.rgb);
    if (haloAlpha < 0.5) q_r *= q_s.a;
    vec3 q_rgb = q_s.rgb + max(q_r.rgb - q_s.rgb, 0.0);
    float q_a = q_s.a;
    if (haloAlpha > 0.5) q_a = max(q_s.a, clamp(max(q_r.a, max(q_r.r, max(q_r.g, q_r.b))), 0.0, 1.0));
    return vec4(q_rgb, q_a);
}}"""
    return fx("light-burst", "CC Light Burst 2.5", "Generate",
              "Bursts the bright parts of the image into light rays streaming out of a centre. Straight keeps the "
              "rays at full strength, Fade lets them die out, Center spreads them both ways. 4096 radial samples "
              "per pixel on exact geometric spacing (no stepping), highlights weighted so light dominates; Halo "
              "Alpha lets the rays reach beyond the layer's alpha, Set Color tints them.",
              [PT("center", "Center"), F("intensity", "Intensity", 100, 0, 1000), F("rayLength", "Ray Length", 50, 0, 100),
               E("burst", "Burst", ["Straight", "Fade", "Center"], 1), B("haloAlpha", "Halo Alpha", False),
               B("setColor", "Set Color", False), C("color", "Color", "#FFFFFF")],
              g.final(body, [ray]))


# ---------------------------------------------------------------- Light Rays
def light_rays():
    g = G()
    g.add(r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_p = cc_lp(uv); vec2 q_c = cc_lp(center);
    float q_R = max(radius * 0.005 * min(aurea.layer.x, aurea.layer.y), 1.0);
    vec2 q_d = q_p - q_c;
    float q_r = cc_i(shape) == 0 ? length(q_d) : max(abs(q_d.x), abs(q_d.y));
    float q_sf = max(warpSoftness * 0.01 * q_R, 1.0 / aurea.layer.z);
    float q_spot = 1.0 - smoothstep(q_R - q_sf, q_R + q_sf, q_r);
    vec4 q_s = texture(aurea_source, uv);
    vec3 q_col = colorFromSource > 0.5 ? q_s.rgb : vec3(cc_lum(q_s.rgb)) * color.rgb;
    return vec4(q_col, q_s.a) * q_spot;
}""", "lre", 0.5, None)
    ray = radial_chain2(g, "lrr", "intensity > 0.0", "(-log(max(1.0 - clamp(intensity * 0.0065, 0.0, 0.97), 0.03)))",
                        "0.0", "1.2", "false", scale=0.5, src="lre")
    body = rf"""
vec4 aurea_main(vec2 uv) {{
    vec4 q_s = texture(aurea_source, uv);
    vec4 q_r = q_up({ray}, uv) * (1.0 + intensity * 0.03);
    float q_ra = clamp(max(q_r.r, max(q_r.g, q_r.b)), 0.0, 1.0);
    int q_m = cc_i(transferMode);
    vec4 q_o;
    if (q_m == 1) q_o = vec4(q_r.rgb, q_ra);
    else if (q_m == 2) q_o = vec4(q_s.rgb + q_r.rgb - q_s.rgb * min(q_r.rgb, vec3(1.0)), q_s.a + q_ra * (1.0 - q_s.a));
    else q_o = vec4(q_s.rgb + q_r.rgb, q_s.a + q_ra * (1.0 - q_s.a));
    if (allowBrightening < 0.5) q_o.rgb = min(q_o.rgb, vec3(q_o.a));
    return q_o;
}}"""
    return fx("light-rays", "CC Light Rays", "Generate",
              "A light source (round or square, Radius in % of the layer) shining through the image: the source "
              "picks up the colour of the image (or a set colour from its luminance) and casts rays outwards "
              "that fade with distance. 4096 radial samples per pixel; Add, Screen or rays only; with Allow "
              "Brightening off nothing exceeds white.",
              [F("intensity", "Intensity", 100, 0, 1000), PT("center", "Center"), F("radius", "Radius", 40, 0, 400),
               F("warpSoftness", "Warp Softness", 50, 0, 100), E("shape", "Shape", ["Round", "Square"]),
               B("colorFromSource", "Color from Source", True), B("allowBrightening", "Allow Brightening", True),
               C("color", "Color", "#FFFFFF"), E("transferMode", "Transfer Mode", ["Add", "None", "Screen"])],
              g.final(body, [ray]))


# ---------------------------------------------------------------- Light Sweep
def light_sweep():
    g = G()
    ev = gauss_hv(g, "lse", "aurea_source", "edgeThickness * 1.5 + 0.6", 1.0)
    body = rf"""
vec4 aurea_main(vec2 uv) {{
    vec4 q_s = texture(aurea_source, uv);
    vec2 q_p = cc_lp(uv); vec2 q_c = cc_lp(center);
    vec2 q_nrm = vec2(cos(direction), sin(direction));
    float q_d = abs(dot(q_p - q_c, q_nrm));
    float q_w = max(width, 0.5);
    int q_sh = cc_i(shape);
    float q_b;
    if (q_sh == 0) q_b = max(1.0 - q_d / q_w, 0.0);
    else if (q_sh == 1) q_b = 0.5 + 0.5 * cos(3.14159265 * min(q_d / q_w, 1.0));
    else q_b = cc_aa((q_d - q_w * 0.5) * aurea.layer.z);
    // edge: |grad alpha| of a gaussian of the alpha, normalised so a hard edge peaks at 1
    vec2 q_t = q_texel({ev});
    float q_sig = edgeThickness * 1.5 + 0.6;
    float q_gx = texture({ev}, uv + vec2(q_t.x, 0.0)).a - texture({ev}, uv - vec2(q_t.x, 0.0)).a;
    float q_gy = texture({ev}, uv + vec2(0.0, q_t.y)).a - texture({ev}, uv - vec2(0.0, q_t.y)).a;
    float q_g = length(vec2(q_gx, q_gy)) * 0.5 * aurea.layer.z;
    float q_e = clamp(q_g * q_sig * 2.5066, 0.0, 1.0) * q_s.a;
    vec3 q_light = lightColor.rgb * q_b * (sweepIntensity * 0.01 * q_s.a + edgeIntensity * 0.015 * q_e);
    int q_m = cc_i(lightReception);
    if (q_m == 0) return vec4(q_s.rgb + q_light, q_s.a);
    if (q_m == 1) {{
        float q_la = clamp(q_b * sweepIntensity * 0.01, 0.0, 1.0);
        vec3 q_l2 = lightColor.rgb * q_b * (sweepIntensity * 0.01 + edgeIntensity * 0.015 * q_e);
        return vec4(q_s.rgb * (1.0 - q_la) + q_l2, q_s.a + q_la * (1.0 - q_s.a));
    }}
    return vec4(q_light, clamp(max(q_light.r, max(q_light.g, q_light.b)), 0.0, 1.0) * q_s.a);
}}"""
    return fx("light-sweep", "CC Light Sweep", "Generate",
              "Sweeps a band of light across the layer (Linear, Smooth or Sharp profile) and lights the layer's "
              "alpha edges inside the band. The edge highlight comes from the gradient of a gaussian of the alpha "
              "(Edge Thickness), normalised so it has the same strength at any resolution. Add, Composite (the "
              "band also shows over transparent areas) or Cutout (only the light).",
              [PT("center", "Center"), A("direction", "Direction", -35), E("shape", "Shape", ["Linear", "Smooth", "Sharp"], 1),
               F("width", "Width", 50, 0, 1000), F("sweepIntensity", "Sweep Intensity", 50, 0, 400),
               F("edgeIntensity", "Edge Intensity", 100, 0, 400), F("edgeThickness", "Edge Thickness", 1, 0, 20),
               C("lightColor", "Light Color", "#FFFFFF"), E("lightReception", "Light Reception", ["Add", "Composite", "Cutout"])],
              g.final(body, [ev]))


# ---------------------------------------------------------------- Glue Gun
GLUE = r"""
// metaball field of blobs placed along the stroke from Start to the Brush
vec3 gg_field(vec2 q_p, out float q_cnt) {
    vec2 q_a = cc_lp(startPoint); vec2 q_b = cc_lp(brushPosition);
    float q_w = max(strokeWidth, 1.0);
    float q_len = length(q_b - q_a) * clamp(timeSpan * 0.01, 0.0, 1.0);
    vec2 q_dir = length(q_b - q_a) > 1e-3 ? normalize(q_b - q_a) : vec2(1.0, 0.0);
    float q_sp = q_w * mix(0.95, 0.22, clamp(density * 0.01, 0.0, 1.0));
    int q_n = int(min(floor(q_len / q_sp) + 1.0, 160.0));
    vec3 q_f = vec3(0.0);
    for (int q_i = 0; q_i < 160; ++q_i) {
        if (q_i >= q_n) break;
        float q_fi = float(q_i);
        vec3 q_h = q_hash3(vec3(q_fi, 17.0, 3.0));
        vec2 q_ci = q_a + q_dir * (q_fi * q_sp + (q_h.x - 0.5) * q_sp * 0.6)
                  + vec2(-q_dir.y, q_dir.x) * (q_h.y - 0.5) * q_w * 0.25;
        float q_ri = q_w * 0.5 * mix(0.75, 1.15, q_h.z);
        vec2 q_dv = q_p - q_ci;
        float q_e = exp(-dot(q_dv, q_dv) / (q_ri * q_ri));
        q_f += vec3(q_e, -2.0 * q_e * q_dv / (q_ri * q_ri));
    }
    q_cnt = float(q_n);
    return q_f;
}
vec4 aurea_main(vec2 uv) {
    vec2 q_p = cc_lp(uv);
    float q_cnt;
    vec3 q_f = gg_field(q_p, q_cnt);
    const float q_T = 0.45;
    float q_w = max(strokeWidth, 1.0);
    vec4 q_bg = texture(aurea_source, uv);
    float q_cov = cc_aa(-(q_f.x - q_T) / max(fwidth(q_f.x), 1e-6));
    if (q_cov <= 0.0) {
        // soft contact shadow around the bead
        float q_sh = smoothstep(0.0, q_T, q_f.x) * 0.25;
        return q_bg * (1.0 - q_sh);
    }
    const float q_FC = 1.5;
    float q_x = max(q_f.x - q_T, 0.0) / (q_FC - q_T);
    float q_G = 1.0 - exp(-2.5 * q_x);
    float q_H = q_w * 0.5;
    float q_h = q_H * sqrt(q_G);
    vec2 q_gh = q_H * 0.5 / sqrt(max(q_G, 0.012)) * 2.5 * exp(-2.5 * q_x) * q_f.yz / (q_FC - q_T);
    vec3 q_n = normalize(vec3(-q_gh, 1.0));
    vec3 q_v = vec3(0.0, 0.0, 1.0);
    // refraction: the view ray bends at the surface (n = 1.5) and crosses the bead down to the layer
    vec3 q_t = refract(-q_v, q_n, 1.0 / 1.5);
    vec2 q_off = q_t.xy / max(-q_t.z, 0.2) * q_h * strength / 30.0;
    vec4 q_ref = q_warp(aurea_source, uv + aurea_px_to_uv(q_off));
    // reflection of the layer in the mirrored direction, Fresnel weighted
    vec3 q_rr = reflect(-q_v, q_n);
    vec4 q_env = texture(aurea_source, uv + aurea_px_to_uv(q_rr.xy * q_w * 1.5));
    float q_cos = max(q_n.z, 0.0);
    float q_fr = 0.04 + 0.96 * pow(1.0 - q_cos, 5.0);
    vec3 q_l = normalize(vec3(-0.5, -0.7, 0.9));
    vec3 q_hv = normalize(q_l + q_v);
    float q_nh = max(dot(q_n, q_hv), 0.0);
    float q_spec = pow(q_nh, 120.0) * 4.0 + pow(q_nh, 18.0) * 0.35;
    vec3 q_l2 = normalize(vec3(0.6, 0.6, 0.5));
    float q_rim = pow(max(dot(q_n, normalize(q_l2 + q_v)), 0.0), 30.0) * 0.6;
    // body: transmitted light, slightly absorbed with thickness and darkened where the surface is steep
    vec3 q_body = q_ref.rgb * exp(-q_h / q_H * 0.18) * mix(0.45, 1.0, q_cos * q_cos);
    float q_rf = clamp(q_fr * (0.4 + reflection * 0.012), 0.0, 1.0);
    vec3 q_rgb = mix(q_body, q_env.rgb, q_rf) + vec3(q_spec + q_rim) * reflection * 0.012;
    float q_a = max(q_ref.a, clamp(0.55 + q_rf + q_spec, 0.0, 1.0));
    vec4 q_glue = vec4(q_rgb, q_a);
    return mix(q_bg, q_glue, q_cov);
}
"""


# ---------------------------------------------------------------- Threads
def threads():
    g = G()
    bl = gauss_hv(g, "thb", "aurea_source", "min(threadWidth, threadHeight) * 0.3 + 0.5", 0.5)
    body = rf"""
vec4 aurea_main(vec2 uv) {{
    vec2 q_p0 = cc_lp(uv);
    float q_cs = cos(direction); float q_sn = sin(direction);
    vec2 q_p = vec2(q_cs * q_p0.x + q_sn * q_p0.y, -q_sn * q_p0.x + q_cs * q_p0.y);
    float q_W = max(threadWidth, 2.0); float q_Hh = max(threadHeight, 2.0);
    vec2 q_cell = floor(q_p / vec2(q_W, q_Hh));
    vec2 q_f = q_p / vec2(q_W, q_Hh) - q_cell;
    float q_cov = clamp(coverage * 0.01, 0.05, 1.0);
    // across-thread coordinates (-1..1) for the warp (vertical) and weft (horizontal) threads
    float q_uw = (q_f.x - 0.5) * 2.0 / q_cov;
    float q_uf = (q_f.y - 0.5) * 2.0 / q_cov;
    float q_z = aurea.layer.z;
    float q_inW = cc_aa((abs(q_f.x - 0.5) * q_W - q_cov * 0.5 * q_W) * q_z);
    float q_inF = cc_aa((abs(q_f.y - 0.5) * q_Hh - q_cov * 0.5 * q_Hh) * q_z);
    float q_ov = max(floor(overlaps + 0.5), 1.0);
    float q_warpTop = mod(floor((q_cell.x + q_cell.y) / q_ov), 2.0);
    vec4 q_col = q_up({bl}, uv);
    vec3 q_c = q_col.a > 1e-5 ? q_col.rgb / q_col.a : vec3(0.0);
    q_c = mix(q_c, tint.rgb * max(cc_lum(q_c), 0.05) * 1.6, clamp(tintAmount * 0.01, 0.0, 1.0));
    float q_shd = clamp(shadowing * 0.01, 0.0, 1.0);
    float q_tx = clamp(texture_amt * 0.01, 0.0, 1.0);
    // warp thread
    float q_profW = sqrt(max(1.0 - q_uw * q_uw, 0.0));
    float q_arcW = q_warpTop > 0.5 ? 0.75 + 0.25 * sin(3.14159265 * q_f.y) : 0.55 + 0.25 * (1.0 - sin(3.14159265 * q_f.y));
    float q_fibW = 1.0 - q_tx * 0.5 * q_noise01(vec3(q_p.x * 1.7, q_p.y * 0.12, 1.0));
    float q_shW = 0.35 + 0.65 * q_profW;
    // weft thread
    float q_profF = sqrt(max(1.0 - q_uf * q_uf, 0.0));
    float q_arcF = q_warpTop < 0.5 ? 0.75 + 0.25 * sin(3.14159265 * q_f.x) : 0.55 + 0.25 * (1.0 - sin(3.14159265 * q_f.x));
    float q_fibF = 1.0 - q_tx * 0.5 * q_noise01(vec3(q_p.x * 0.12, q_p.y * 1.7, 2.0));
    float q_shF = 0.35 + 0.65 * q_profF;
    // shadow of the top thread on the one below, from its edge distance
    float q_dW = (q_cov * 0.5 - abs(q_f.x - 0.5)) * q_W;
    float q_dF = (q_cov * 0.5 - abs(q_f.y - 0.5)) * q_Hh;
    vec3 q_colW = q_c * q_shW * mix(1.0, q_arcW, q_shd) * q_fibW;
    vec3 q_colF = q_c * q_shF * mix(1.0, q_arcF, q_shd) * q_fibF;
    vec4 q_top, q_bot;
    if (q_warpTop > 0.5) {{
        q_top = vec4(q_colW, 1.0) * q_inW;
        q_bot = vec4(q_colF * (1.0 - q_shd * 0.6 * smoothstep(-0.35 * q_W, 0.0, -abs(q_dW) + 0.0) * (1.0 - q_inW)), 1.0) * q_inF;
    }} else {{
        q_top = vec4(q_colF, 1.0) * q_inF;
        q_bot = vec4(q_colW * (1.0 - q_shd * 0.6 * smoothstep(-0.35 * q_Hh, 0.0, -abs(q_dF)) * (1.0 - q_inF)), 1.0) * q_inW;
    }}
    vec4 q_o = q_top + q_bot * (1.0 - q_top.a);
    float q_a = q_col.a;
    return vec4(q_o.rgb * q_a, q_o.a * q_a);
}}"""
    return fx("threads", "CC Threads", "Generate",
              "Weaves the image into threads: warp and weft with cylindrical profiles, a weave of Overlaps threads, "
              "arcs over and under each crossing, shadowing of the lower thread and fibre texture, coloured by a "
              "gaussian of the layer and optionally tinted. Coverage below 100 leaves anti-aliased gaps.",
              [F("threadWidth", "Width", 16, 2, 200), F("threadHeight", "Height", 16, 2, 200),
               F("overlaps", "Overlaps", 1, 1, 8), A("direction", "Direction", 0), C("tint", "Tint", "#FFFFFF"),
               F("tintAmount", "Tint Amount", 0, 0, 100), F("coverage", "Coverage", 90, 5, 100),
               F("shadowing", "Shadowing", 50, 0, 100), F("texture_amt", "Texture", 30, 0, 100)],
              g.final(body, [bl]))


EFFECTS = [
    fx("glue-gun", "CC Glue Gun", "Generate",
       "Lays a bead of glue from the Start point to the Brush position (Time Span = how much of the stroke is "
       "drawn, Density = blob spacing). An analytic metaball height field with exact gradients refracts the layer "
       "(Strength), reflects it with Fresnel weighting (Reflection) and catches a sharp specular highlight; the bead "
       "edge is anti-aliased and casts a soft contact shadow.",
       [PT("brushPosition", "Brush Position", (0.75, 0.55)), PT("startPoint", "Start Point", (0.2, 0.45)),
        F("strokeWidth", "Stroke Width", 30, 1, 400), F("density", "Density", 60, 0, 100),
        F("timeSpan", "Time Span (%)", 100, 0, 100), F("reflection", "Reflection", 60, 0, 100),
        F("strength", "Strength", 30, 0, 200)],
       G().final(GLUE)),
    light_burst(),
    light_rays(),
    light_sweep(),
    threads(),
]
