"""SX Render / Transitions (v2): counterparts of the Sapphire render generators and dissolves / wipes.

Generators: domain-warped fractal clouds with self-shadowing, OKLab gradients, a grid whose lines are exact
box-filtered pulse trains (clean at any size, under perspective tilt too), physically based caustics (light
density = 1 / det of the refraction Jacobian, per-channel dispersion), domain-warped plasma and anti-aliased
spots. All of them are blue-noise dithered and combine with the source (replace, over, add, screen, multiply).
Transitions go from this layer (A) to an optional Destination layer (B); edges are signed distances in layer
px with a feather that never drops below one pixel, glows come from the multi-scale bloom stack, blurs from
the exact gaussian stack and pixelation averages each block over its area.
"""
from lib import F, A, PT, C, B, E
from qlib import Graph, gauss_stack, bloom_stack, blur_pyramid
from cx_film import T_BN
from cx_trans import TR, BORDER, common, P
from cx_trans import fx as tfx

RC = r"""
float rc_dither() {
    vec2 q_bo = floor(q_hash3(vec3(aurea.time.y, 5.0, 9.0)).xy * 128.0);
    return (textureLod(bnTex, (gl_FragCoord.xy + q_bo) / 128.0, 0.0).r - 0.5) / 255.0;
}
// sRGB-space colour (0..1) with dither -> linear
vec3 rc_lin(vec3 q_s) { return q_tolin(clamp(q_s + rc_dither(), 0.0, 1.0)); }
// q_g: premultiplied generator output
vec4 rc_out(vec4 q_g, vec2 uv) {
    vec4 q_b = texture(aurea_source, uv);
    int q_m = int(combine + 0.5);
    vec4 q_r;
    if (q_m == 0) q_r = q_g;
    else if (q_m == 1) q_r = q_g + q_b * (1.0 - clamp(q_g.a, 0.0, 1.0));
    else if (q_m == 2) q_r = vec4(q_b.rgb + q_g.rgb * q_b.a, q_b.a);
    else if (q_m == 3) q_r = vec4(q_b.rgb + q_g.rgb * q_b.a - q_b.rgb * clamp(q_g.rgb, 0.0, 1.0), q_b.a);
    else { vec4 q_gs = aurea_unpremultiply(q_g); q_r = vec4(q_b.rgb * mix(vec3(1.0), q_gs.rgb, q_g.a), q_b.a); }
    return mix(q_b, q_r, mixAmount);
}
float rc_cbrt(float q_x) { return sign(q_x) * pow(abs(q_x), 1.0 / 3.0); }
vec3 rc_lab(vec3 q_c) {
    float q_l = rc_cbrt(dot(q_c, vec3(0.4122214708, 0.5363325363, 0.0514459929)));
    float q_m = rc_cbrt(dot(q_c, vec3(0.2119034982, 0.6806995451, 0.1073969566)));
    float q_s = rc_cbrt(dot(q_c, vec3(0.0883024619, 0.2817188376, 0.6299787005)));
    return vec3(0.2104542553 * q_l + 0.7936177850 * q_m - 0.0040720468 * q_s,
                1.9779984951 * q_l - 2.4285922050 * q_m + 0.4505937099 * q_s,
                0.0259040371 * q_l + 0.7827717662 * q_m - 0.8086757660 * q_s);
}
vec3 rc_rgb(vec3 q_b) {
    float q_l = q_b.x + 0.3963377774 * q_b.y + 0.2158037573 * q_b.z;
    float q_m = q_b.x - 0.1055613458 * q_b.y - 0.0638541728 * q_b.z;
    float q_s = q_b.x - 0.0894841775 * q_b.y - 1.2914855480 * q_b.z;
    q_l = q_l * q_l * q_l; q_m = q_m * q_m * q_m; q_s = q_s * q_s * q_s;
    return max(vec3(4.0767416621 * q_l - 3.3077115913 * q_m + 0.2309699292 * q_s,
                    -1.2684380046 * q_l + 2.6097574011 * q_m - 0.3413193965 * q_s,
                    -0.0041960863 * q_l - 0.7034186147 * q_m + 1.7076147010 * q_s), 0.0);
}
"""


def comb(default=0):
    return [E("combine", "Combine", ["Replace", "Over", "Add", "Screen", "Multiply"], default), F("mixAmount", "Mix", 1, 0, 1)]


def gen(slug, name, orig, desc, params, body, margin=0):
    d = dict(slug=slug, name=name, orig=orig, cat="Render", desc=desc, params=params,
             passes=Graph().final(RC + body), textures=dict(T_BN))
    if margin:
        d["margin"] = margin
    return d


# ---------------------------------------------------------------- Clouds
CLOUDS = r"""
float cl_n(vec2 q_q, float q_t) {
    int q_o = int(clamp(octaves, 1.0, 10.0));
    vec2 q_w = vec2(q_fbm(vec3(q_q * 0.35, q_t * 0.5 + 1.3), 2, 0.5, 2.0), q_fbm(vec3(q_q * 0.35 + 5.2, q_t * 0.5 + 7.1), 2, 0.5, 2.0));
    return q_fbm(vec3(q_q + warp * q_w, q_t), q_o, roughness, 2.0);
}
vec4 aurea_main(vec2 uv) {
    vec2 q_p = aurea_layer_uv(uv) * aurea.layer.xy;
    float q_f = max(frequency, 1.0);
    vec2 q_q = (q_p - vec2(cos(driftAngle), sin(driftAngle)) * aurea.time.x * driftSpeed * q_f) / q_f + floor(randomSeed) * 1.618;
    float q_t = aurea.time.x * evolve * 0.15 + floor(randomSeed) * 0.37;
    float q_n = cl_n(q_q, q_t);
    float q_v = clamp(0.5 + 0.7 * q_n * contrast + brightness, 0.0, 1.0);
    // self-shadowing: density toward the light makes the near side bright, the far side dark
    vec2 q_ld = vec2(cos(lightAngle), -sin(lightAngle));
    float q_nl = cl_n(q_q + q_ld * 0.06, q_t);
    float q_sh = clamp(0.5 + (q_n - q_nl) * 6.0, 0.0, 1.0);
    vec3 q_c0 = q_tosrgb(color0.rgb); vec3 q_c1 = q_tosrgb(color1.rgb);
    vec3 q_c = mix(q_c0, q_c1, q_v);
    q_c *= 1.0 + shading * (q_sh - 0.5) * 1.2 * q_v;
    float q_a = mix(color0.a, color1.a, q_v);
    return rc_out(vec4(rc_lin(q_c) * q_a, q_a), uv);
}
"""


def clouds():
    return gen("clouds", "SX Clouds", "S_Clouds",
               "Fractal clouds: domain-warped multi-octave gradient noise (rotated octaves, no grid artefacts) with "
               "contrast, brightness and roughness, two colours mixed in display space, self-shadowing toward a "
               "light angle for volume, drift and evolution over time, blue-noise dithered.",
               [F("frequency", "Frequency (px)", 340, 4, 4000), F("octaves", "Octaves", 7, 1, 10),
                F("roughness", "Roughness", 0.5, 0.1, 0.9), F("warp", "Warp", 0.45, 0, 4),
                F("contrast", "Contrast", 1.3, 0, 10), F("brightness", "Brightness", 0, -1, 1),
                C("color0", "Color 1", "#1A2A4A"), C("color1", "Color 2", "#F2F6FF"),
                F("shading", "Shading", 0.6, 0, 2), A("lightAngle", "Light Angle", 60),
                A("driftAngle", "Drift Angle", 0), F("driftSpeed", "Drift Speed", 0.05, 0, 20),
                F("evolve", "Evolve", 0.5, 0, 10), F("randomSeed", "Seed", 0, 0, 1000)] + comb(),
               CLOUDS)


# ---------------------------------------------------------------- Gradient
GRADIENT = r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_p = aurea_layer_uv(uv) * aurea.layer.xy;
    vec2 q_s = aurea_layer_uv(startPoint) * aurea.layer.xy; vec2 q_e = aurea_layer_uv(endPoint) * aurea.layer.xy;
    vec2 q_d = q_e - q_s; vec2 q_v = q_p - q_s;
    int q_sh = int(shape + 0.5);
    float q_t;
    if (q_sh == 0) q_t = dot(q_v, q_d) / max(dot(q_d, q_d), 1e-4);
    else if (q_sh == 1) q_t = length(q_v) / max(length(q_d), 1e-4);
    else if (q_sh == 2) q_t = fract((atan(q_v.y, q_v.x) - atan(q_d.y, q_d.x)) / 6.2831853);
    else if (q_sh == 3) { vec2 q_a = abs(q_v); vec2 q_r = max(abs(q_d), vec2(1.0)); q_t = max(q_a.x / q_r.x, q_a.y / q_r.y); }
    else { vec2 q_a = abs(q_v); vec2 q_r = max(abs(q_d), vec2(1.0)); q_t = q_a.x / q_r.x + q_a.y / q_r.y; }
    int q_rm = int(repeatMode + 0.5);
    if (q_rm == 1) q_t = fract(q_t * repeats);
    else if (q_rm == 2) q_t = 1.0 - abs(2.0 * fract(q_t * repeats * 0.5) - 1.0);
    q_t = pow(clamp(q_t, 0.0, 1.0), exp(-bias));
    vec3 q_l0 = rc_lab(color0.rgb); vec3 q_lm = rc_lab(colorMid.rgb); vec3 q_l1 = rc_lab(color1.rgb);
    float q_mp = clamp(midPoint, 0.01, 0.99);
    float q_u = q_t < q_mp ? q_t / q_mp : (q_t - q_mp) / (1.0 - q_mp);
    q_u = mix(q_u, q_u * q_u * (3.0 - 2.0 * q_u), smoothness);
    vec3 q_lab = q_t < q_mp ? mix(q_l0, q_lm, q_u) : mix(q_lm, q_l1, q_u);
    float q_a = q_t < q_mp ? mix(color0.a, colorMid.a, q_u) : mix(colorMid.a, color1.a, q_u);
    vec3 q_c = q_tosrgb(rc_rgb(q_lab));
    return rc_out(vec4(rc_lin(q_c) * q_a, q_a), uv);
}
"""


def gradient():
    return gen("gradient", "SX Gradient", "S_Gradient",
               "Three-colour gradient (linear, radial, angular, box or diamond) interpolated in OKLab, so ramps "
               "stay vivid and even with no muddy midpoints; midpoint, bias, smooth easing, repeat or mirror, "
               "blue-noise dither against banding.",
               [E("shape", "Shape", ["Linear", "Radial", "Angular", "Box", "Diamond"]), PT("startPoint", "Start", (0.2, 0.5)),
                PT("endPoint", "End", (0.8, 0.5)), C("color0", "Color 1", "#10203A"), C("colorMid", "Color Mid", "#C04870"),
                C("color1", "Color 2", "#FFD58A"), F("midPoint", "Mid Point", 0.5, 0.01, 0.99), F("bias", "Bias", 0, -3, 3),
                F("smoothness", "Smooth Ends", 0, 0, 1),
                E("repeatMode", "Repeat", ["None", "Repeat", "Mirror"]), F("repeats", "Repeats", 2, 1, 50)] + comb(),
               GRADIENT)


# ---------------------------------------------------------------- Grid
GRID = r"""
// Exact box filter of a pulse train (pulses of width q_w every q_s, centred on multiples of q_s) over q_fp.
float gr_cov(float q_x, float q_s, float q_w, float q_fp) {
    q_w = min(q_w, q_s);
    float q_a = q_x + 0.5 * q_w - 0.5 * q_fp; float q_b = q_a + q_fp;
    float q_ia = floor(q_a / q_s) * q_w + min(q_a - floor(q_a / q_s) * q_s, q_w);
    float q_ib = floor(q_b / q_s) * q_w + min(q_b - floor(q_b / q_s) * q_s, q_w);
    return clamp((q_ib - q_ia) / max(q_fp, 1e-6), 0.0, 1.0);
}
vec4 aurea_main(vec2 uv) {
    vec2 q_p = aurea_layer_uv(uv) * aurea.layer.xy - aurea_layer_uv(center) * aurea.layer.xy;
    float q_cs = cos(rotate); float q_sn = sin(rotate);
    vec2 q_q = vec2(q_cs * q_p.x + q_sn * q_p.y, -q_sn * q_p.x + q_cs * q_p.y);
    float q_den = 1.0 + tilt * q_q.y / (0.5 * aurea.layer.y);
    float q_vis = step(0.02, q_den);
    vec2 q_g = q_q / max(q_den, 0.02);
    vec2 q_cell = vec2(cellWidth, cellWidth / max(cellAspect, 0.05));
    vec2 q_fw = max(fwidth(q_g), vec2(1e-4));
    float q_lw = lineWidth;
    float q_cv = showVertical * gr_cov(q_g.x, q_cell.x, q_lw + lineSoft, q_fw.x + lineSoft);
    float q_ch = showHorizontal * gr_cov(q_g.y, q_cell.y, q_lw + lineSoft, q_fw.y + lineSoft);
    float q_line = (1.0 - (1.0 - q_cv) * (1.0 - q_ch)) * q_vis;
    // glow from the screen-space distance to the nearest line
    vec2 q_dd = abs(q_g - q_cell * floor(q_g / q_cell + 0.5)) / q_fw;
    float q_gl = (showVertical * exp(-q_dd.x / max(glowWidth, 0.1)) + showHorizontal * exp(-q_dd.y / max(glowWidth, 0.1)))
                 * glowAmount * q_vis * clamp(2.0 / max(max(q_fw.x / q_cell.x, q_fw.y / q_cell.y) * 20.0, 1.0), 0.0, 1.0);
    vec3 q_lc = lineColor.rgb;
    vec4 q_bg = vec4(bgColor.rgb, 1.0) * bgOpacity;
    vec4 q_o = vec4(q_lc, 1.0) * q_line + q_bg * (1.0 - q_line);
    q_o.rgb += q_lc * q_gl;
    q_o.a = clamp(q_o.a + q_gl * 0.5, 0.0, 1.0);
    return rc_out(q_o, uv);
}
"""


def grid():
    return gen("grid", "SX Grid", "S_Grid",
               "Grid lines as exact box-filtered pulse trains: crisp at one pixel, never aliasing or flickering "
               "when thin, distant or moving (lines fade to their true average under perspective). Cell width and "
               "aspect, rotation, centre, perspective tilt, softness, glow and background.",
               [F("cellWidth", "Cell Width (px)", 80, 2, 2000), F("cellAspect", "Cell Aspect", 1, 0.05, 20),
                PT("center", "Center", (0.5, 0.5)), A("rotate", "Rotate", 0), F("tilt", "Perspective Tilt", 0, -4, 4),
                F("lineWidth", "Line Width (px)", 2, 0, 100), F("lineSoft", "Line Softness (px)", 0.5, 0, 50),
                F("glowWidth", "Glow Width (px)", 8, 0.1, 200), F("glowAmount", "Glow", 0.35, 0, 4),
                C("lineColor", "Line Color", "#7FE0FF"), C("bgColor", "Background", "#05080F"),
                F("bgOpacity", "Background Opacity", 0, 0, 1),
                F("showVertical", "Vertical Lines", 1, 0, 1), F("showHorizontal", "Horizontal Lines", 1, 0, 1)] + comb(1),
               GRID)


# ---------------------------------------------------------------- Caustics
CAUSTICS = r"""
float ca_h(vec2 q_q, float q_t) {
    float q_h = 0.0; float q_a = 1.0; vec2 q_p = q_q;
    for (int q_i = 0; q_i < 3; ++q_i) {
        q_h += q_a * q_noise(vec3(q_p, q_t * (1.0 + 0.37 * float(q_i))));
        q_p = mat2(0.8, -0.6, 0.6, 0.8) * q_p * 2.07 + vec2(3.1, 1.7);
        q_a *= 0.42;
    }
    return q_h;
}
vec4 aurea_main(vec2 uv) {
    vec2 q_q = aurea_layer_uv(uv) * aurea.layer.xy / max(scale, 1.0) + floor(randomSeed) * 1.618;
    float q_t = aurea.time.x * speed * 0.6;
    float q_e = 0.07;
    float q_h00 = ca_h(q_q, q_t);
    float q_hx1 = ca_h(q_q + vec2(q_e, 0.0), q_t); float q_hx0 = ca_h(q_q - vec2(q_e, 0.0), q_t);
    float q_hy1 = ca_h(q_q + vec2(0.0, q_e), q_t); float q_hy0 = ca_h(q_q - vec2(0.0, q_e), q_t);
    float q_h11 = ca_h(q_q + vec2(q_e, q_e), q_t); float q_h10 = ca_h(q_q + vec2(q_e, -q_e), q_t);
    float q_h01 = ca_h(q_q + vec2(-q_e, q_e), q_t); float q_hmm = ca_h(q_q - vec2(q_e, q_e), q_t);
    float q_xx = (q_hx1 - 2.0 * q_h00 + q_hx0) / (q_e * q_e);
    float q_yy = (q_hy1 - 2.0 * q_h00 + q_hy0) / (q_e * q_e);
    float q_xy = (q_h11 - q_h10 - q_h01 + q_hmm) / (4.0 * q_e * q_e);
    float q_eps = 0.12 / max(sharpness, 0.05);
    vec3 q_i;
    for (int q_c = 0; q_c < 3; ++q_c) {
        float q_k = depth * 0.06 * (1.0 + dispersion * 0.08 * (float(q_c) - 1.0));
        float q_det = (1.0 + q_k * q_xx) * (1.0 + q_k * q_yy) - q_k * q_k * q_xy * q_xy;
        q_i[q_c] = 1.0 / sqrt(q_det * q_det + q_eps * q_eps);
    }
    q_i = max(q_i * q_eps * 1.0 - q_eps * 0.6, 0.0);
    vec3 q_light = q_i * lightColor.rgb * brightness;
    vec3 q_col = waterColor.rgb + q_light;
    return rc_out(vec4(q_col, 1.0), uv);
}
"""


def caustics():
    return gen("caustics", "SX Caustics", "S_Caustics",
               "Underwater caustics computed physically: an animated multi-octave water surface refracts parallel "
               "light, and the light density on the floor is 1 / det of the refraction Jacobian (from the surface "
               "Hessian), giving true caustic networks with bright cusps; depth controls focusing, dispersion "
               "splits the colours, sharpness the line width.",
               [F("scale", "Scale (px)", 220, 4, 4000), F("speed", "Speed", 0.5, 0, 10), F("depth", "Depth / Focus", 1.0, 0, 4),
                F("sharpness", "Sharpness", 1.6, 0.05, 4), F("dispersion", "Dispersion", 0.6, 0, 4),
                F("brightness", "Brightness", 1, 0, 10), C("waterColor", "Water Color", "#06365A"),
                C("lightColor", "Light Color", "#BFF6FF"), F("randomSeed", "Seed", 0, 0, 1000)] + comb(),
               CAUSTICS)


# ---------------------------------------------------------------- Texture Plasma
PLASMA = r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_q = aurea_layer_uv(uv) * aurea.layer.xy / max(scale, 1.0);
    float q_t = aurea.time.x * speed * 0.5 + floor(randomSeed) * 2.3;
    vec2 q_w = q_q + complexity * 0.7 * vec2(q_fbm(vec3(q_q * 0.3, q_t * 0.2), 4, 0.5, 2.0),
                                            q_fbm(vec3(q_q * 0.3 + 9.1, q_t * 0.2 + 3.3), 4, 0.5, 2.0));
    float q_v = sin(q_w.x + q_t) + sin(q_w.y * 0.83 - q_t * 1.3) + sin((q_w.x + q_w.y) * 0.61 + q_t * 0.7)
              + sin(length(q_w - 4.0 * vec2(sin(q_t * 0.31), cos(q_t * 0.43))) * 0.9 - q_t);
    q_v = q_v * 0.125 + 0.5 + colorShift;
    vec3 q_c;
    if (colorMode < 0.5) q_c = 0.5 + 0.5 * cos(6.2831853 * (q_v + vec3(0.0, 0.33, 0.67)));
    else q_c = mix(q_tosrgb(color0.rgb), q_tosrgb(color1.rgb), 0.5 + 0.5 * sin(6.2831853 * q_v));
    float q_l = dot(q_c, vec3(0.2126, 0.7152, 0.0722));
    q_c = clamp(mix(vec3(q_l), q_c, saturation), 0.0, 1.0);
    return rc_out(vec4(rc_lin(q_c), 1.0), uv);
}
"""


def texture_plasma():
    return gen("texture-plasma", "SX Texture Plasma", "S_TexturePlasma",
               "Plasma: interfering travelling sine fields over a domain-warped plane (complexity), mapped through a "
               "smooth cosine rainbow or a two-colour cycle with colour shift and saturation; continuous in space "
               "and time, dithered.",
               [F("scale", "Scale (px)", 90, 2, 2000), F("speed", "Speed", 1, 0, 20), F("complexity", "Complexity", 1, 0, 6),
                E("colorMode", "Colors", ["Rainbow", "Two Colors"]), C("color0", "Color 1", "#2A0A5E"), C("color1", "Color 2", "#FF9A3C"),
                F("colorShift", "Color Shift", 0, 0, 1), F("saturation", "Saturation", 1, 0, 2),
                F("randomSeed", "Seed", 0, 0, 1000)] + comb(),
               PLASMA)


# ---------------------------------------------------------------- Texture Spots
SPOTS = r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_p = aurea_layer_uv(uv) * aurea.layer.xy;
    float q_s = max(spotSpacing, 2.0);
    vec2 q_q = q_p / q_s;
    vec2 q_i = floor(q_q);
    float q_t = aurea.time.x * speed;
    float q_sd = floor(randomSeed);
    float q_fp = fwidth(q_q.x) * 0.5 + fwidth(q_q.y) * 0.5;
    vec4 q_o = vec4(bgColor.rgb, 1.0) * bgOpacity;
    for (int q_y = -2; q_y <= 2; ++q_y) {
        for (int q_x = -2; q_x <= 2; ++q_x) {
            vec2 q_g = q_i + vec2(float(q_x), float(q_y));
            vec3 q_h = q_hash3(vec3(q_g, q_sd + 3.0));
            vec3 q_h2 = q_hash3(vec3(q_g + 71.0, q_sd + 5.0));
            vec2 q_c = q_g + 0.5 + randomness * (q_h.xy - 0.5) + 0.25 * randomness * vec2(sin(q_t * (0.5 + q_h2.x) + 6.28 * q_h2.y), cos(q_t * (0.5 + q_h2.y) + 6.28 * q_h2.x));
            float q_r = spotSize * (1.0 - sizeVariance * q_h.z);
            float q_d = length(q_q - q_c) - q_r;
            float q_w = max(edgeSoft * q_r, q_fp);
            float q_cov = 1.0 - smoothstep(-0.5 * q_w, 0.5 * q_w, q_d);
            if (q_cov <= 0.0) continue;
            vec3 q_sc = q_tosrgb(spotColor.rgb);
            vec3 q_rc = 0.5 + 0.5 * cos(6.2831853 * (q_h2.z + vec3(0.0, 0.33, 0.67)));
            vec3 q_col = q_tolin(mix(q_sc, q_rc * max(max(q_sc.r, q_sc.g), q_sc.b), randomColor));
            float q_a = q_cov * spotColor.a;
            q_o = vec4(q_col, 1.0) * q_a + q_o * (1.0 - q_a);
        }
    }
    return rc_out(q_o, uv);
}
"""


def texture_spots():
    return gen("texture-spots", "SX Texture Spots", "S_TextureSpots",
               "Random spots on a jittered grid: size and size variance, randomness, drifting motion, edge softness "
               "with a one-pixel minimum (always anti-aliased), a spot colour blended toward random hues, "
               "overlapping spots composited in a stable order, optional background.",
               [F("spotSpacing", "Spacing (px)", 48, 2, 1000), F("spotSize", "Spot Size", 0.32, 0.02, 1.2),
                F("sizeVariance", "Size Variance", 0.5, 0, 1), F("randomness", "Randomness", 0.8, 0, 1),
                F("edgeSoft", "Edge Softness", 0.15, 0, 1), C("spotColor", "Spot Color", "#FFFFFF"),
                F("randomColor", "Random Color", 0.6, 0, 1), C("bgColor", "Background", "#101018"),
                F("bgOpacity", "Background Opacity", 1, 0, 1),
                F("speed", "Drift Speed", 0.5, 0, 10), F("randomSeed", "Seed", 0, 0, 1000)] + comb(),
               SPOTS)


# ================================================================ Transitions
def single(body, border=False):
    return Graph().final(TR + (BORDER if border else "") + body)


# ---------------------------------------------------------------- Dissolve Glow
DG_EXTRACT = TR + r"""
vec4 aurea_main(vec2 uv) {
    float q_p = tr_p();
    float q_x = smoothstep(0.5 - 0.5 * dissolveWidth, 0.5 + 0.5 * dissolveWidth + 1e-4, q_p);
    vec2 q_o = aurea_px_to_uv(vec2(0.5));
    vec4 q_c = vec4(0.0);
    for (int q_i = 0; q_i < 4; ++q_i) {
        vec2 q_d = vec2(float(q_i & 1) * 2.0 - 1.0, float(q_i >> 1) * 2.0 - 1.0) * q_o;
        q_c += mix(tr_a(uv + q_d), tr_b(uv + q_d), q_x);
    }
    q_c *= 0.25;
    float q_l = aurea_luma(q_c.rgb / max(q_c.a, 1e-4));
    float q_w = smoothstep(threshold - 0.3, threshold + 0.3, q_l);
    return q_c * q_w;
}
"""


def dissolve_glow():
    g = Graph()
    glsl, ins = bloom_stack(g, "dg", DG_EXTRACT)
    final = TR + glsl + r"""
vec4 aurea_main(vec2 uv) {
    float q_p = tr_p();
    float q_x = smoothstep(0.5 - 0.5 * dissolveWidth, 0.5 + 0.5 * dissolveWidth + 1e-4, q_p);
    vec4 q_c = mix(tr_a(uv), tr_b(uv), q_x);
    float q_env = pow(sin(3.14159265 * q_p), 1.5);
    vec4 q_g = dg_bloom(uv, glowWidth, 0.6) * glowBrightness * q_env * 3.0;
    vec3 q_gc = q_g.rgb * glowColor.rgb;
    q_c.rgb = q_c.rgb * (1.0 + exposure * q_env) + q_gc;
    q_c.a = clamp(max(q_c.a, aurea_luma(q_gc)), 0.0, 1.0);
    return q_c;
}
"""
    return tfx("dissolve-glow", "SX Dissolve Glow", "S_DissolveGlow",
               "Dissolve through light: the bright parts of the crossfading images bloom (multi-scale glow with a "
               "long tail) and flare to a peak mid-way while the exposure lifts, then settle on B; glow threshold, "
               "width, brightness and tint.",
               common([F("threshold", "Glow Threshold", 0.5, 0, 1.5), F("glowWidth", "Glow Width (px)", 60, 1, 600),
                       F("glowBrightness", "Glow Brightness", 1.2, 0, 10), C("glowColor", "Glow Color", "#FFF0D8"),
                       F("exposure", "Exposure Lift", 0.6, 0, 4), F("dissolveWidth", "Dissolve Width", 0.6, 0, 1)]),
               g.final(final, ins), margin=200)


# ---------------------------------------------------------------- Dissolve Blur
def dissolve_blur():
    g = Graph()
    sa = f"(maxBlur * smoothstep(0.0, 0.5 + 0.5 * dissolveWidth, {P}))"
    sb = f"(maxBlur * (1.0 - smoothstep(0.5 - 0.5 * dissolveWidth, 1.0, {P})))"
    ga, ia = gauss_stack(g, "ba", sa, "aurea_source", clamp_expr="repeatEdges > 0.5")
    g.add(TR + """
vec4 aurea_main(vec2 uv) { return tr_b(repeatEdges > 0.5 ? q_clampl(uv) : uv); }""", "bdst", 1.0)
    gb, ib = gauss_stack(g, "bb", sb, "bdst")
    final = TR + ga + gb + r"""
vec4 aurea_main(vec2 uv) {
    float q_p = tr_p();
    float q_h = 0.5 * dissolveWidth + 1e-3;
    vec4 q_c = mix(ba_blur(uv), bb_blur(uv), smoothstep(0.5 - q_h, 0.5 + q_h, q_p));
    q_c.rgb *= exp2(brightness * sin(3.14159265 * q_p));
    return q_c;
}
"""
    return tfx("dissolve-blur", "SX Dissolve Blur", "S_DissolveBlur",
               "A blurs away while B comes into focus, each through the exact-sigma gaussian stack (any radius, no "
               "steps), crossfaded over the dissolve width, with an optional brightness bump mid-way; edges can "
               "repeat so full-frame layers do not darken at the border.",
               common([F("maxBlur", "Max Blur (px)", 40, 0, 800), F("dissolveWidth", "Dissolve Width", 0.6, 0, 1),
                       F("brightness", "Mid Brightness (stops)", 0, -2, 2), B("repeatEdges", "Repeat Edges", True)]),
               g.final(final, ia + ib), margin=128)


# ---------------------------------------------------------------- Dissolve Distort
DISSOLVE_DISTORT = r"""
vec4 aurea_main(vec2 uv) {
    float q_p = tr_p();
    vec2 q_px = tr_px(uv);
    float q_ns = max(noiseScale, 2.0);
    float q_sd = floor(randomSeed) * 3.1;
    float q_tt = aurea.time.x * 0.2 + q_sd;
    vec2 q_q = q_px / q_ns;
    vec2 q_f = vec2(q_fbm(vec3(q_q, q_tt), 5, 0.5, 2.0), q_fbm(vec3(q_q + 7.3, q_tt + 2.1), 5, 0.5, 2.0));
    float q_env = sin(3.14159265 * q_p);
    vec2 q_d = q_f * amount * q_env;
    vec4 q_a = q_warp(aurea_source, uv - aurea_px_to_uv(q_d));
    vec4 q_b = q_warp(destination, aurea_layer_uv(uv + aurea_px_to_uv(q_d)));
    if (!destination_connected) q_b = vec4(0.0);
    float q_n = q_fbm01(vec3(q_q * 1.7, q_sd + 9.0), 4);
    float q_s = clamp(spread, 0.0, 0.95);
    float q_x = smoothstep(q_n * q_s, q_n * q_s + (1.0 - q_s), q_p);
    return mix(q_a, q_b, q_x);
}
"""


def dissolve_distort():
    return tfx("dissolve-distort", "SX Dissolve Distort", "S_DissolveDistort",
               "A melts into B: a smooth fractal displacement field swells to the middle of the transition and "
               "relaxes, A and B displaced in opposite directions and resampled with sharp/anisotropic filtering, "
               "while a noise-driven spread lets regions cross over at different times.",
               common([F("amount", "Distort Amount (px)", 60, 0, 800), F("noiseScale", "Noise Scale (px)", 160, 2, 2000),
                       F("spread", "Spread", 0.5, 0, 0.95), F("randomSeed", "Seed", 0, 0, 1000)]),
               single(DISSOLVE_DISTORT), margin=120)


# ---------------------------------------------------------------- Dissolve Speckle
SPECKLE = r"""
vec4 aurea_main(vec2 uv) {
    float q_p = tr_p();
    vec2 q_px = tr_px(uv);
    float q_ss = max(speckleSize, 0.5);
    float q_sd = floor(randomSeed) * 5.7;
    float q_n = 0.62 * q_noise01(vec3(q_px / q_ss, q_sd)) + 0.38 * q_fbm01(vec3(q_px / (q_ss * 9.0), q_sd + 3.0), 4);
    q_n = clamp((q_n - 0.5) * 1.6 + 0.5, 0.0, 1.0);
    float q_ew = edgeWidth;
    float q_thr = q_p * (1.0 + 2.0 * q_ew + 0.02) - q_ew - 0.01;
    float q_fn = max(fwidth(q_n), 1e-5);
    float q_m = clamp((q_thr - q_n) / q_fn + 0.5, 0.0, 1.0);
    vec4 q_c = mix(tr_a(uv), tr_b(uv), q_m);
    float q_e = clamp((q_thr + q_ew - q_n) / q_fn + 0.5, 0.0, 1.0) * (1.0 - q_m);
    float q_hot = q_e * (1.0 - smoothstep(0.0, q_ew + 1e-4, q_n - q_thr));
    vec3 q_ec = edgeColor.rgb * edgeBrightness * (0.4 + 1.6 * q_hot);
    q_c = mix(q_c, vec4(q_ec, 1.0), q_e);
    return q_c;
}
"""


def dissolve_speckle():
    return tfx("dissolve-speckle", "SX Dissolve Speckle", "S_DissolveSpeckle",
               "Speckled burn-through: fine noise at the speckle size clustered by a coarse fractal decides when "
               "each spot crosses to B, with a glowing, anti-aliased edge (hot at the front, cooler behind) of "
               "adjustable width, colour and brightness.",
               common([F("speckleSize", "Speckle Size (px)", 9, 0.5, 200), F("edgeWidth", "Edge Width", 0.04, 0, 0.5),
                       C("edgeColor", "Edge Color", "#FFB040"), F("edgeBrightness", "Edge Brightness", 1.5, 0, 10),
                       F("randomSeed", "Seed", 0, 0, 1000)]),
               single(SPECKLE))


# ---------------------------------------------------------------- Wipe Blobs
BLOBS = r"""
float wb_smin(float q_a, float q_b, float q_k) { float q_h = clamp(0.5 + 0.5 * (q_b - q_a) / q_k, 0.0, 1.0); return mix(q_b, q_a, q_h) - q_k * q_h * (1.0 - q_h); }
vec4 aurea_main(vec2 uv) {
    float q_p = tr_p();
    vec2 q_px = tr_px(uv);
    float q_bs = max(blobSize, 4.0);
    vec2 q_q = q_px / q_bs;
    vec2 q_i = floor(q_q);
    float q_sd = floor(randomSeed);
    float q_t = aurea.time.x * speed;
    float q_d = 1e4;
    for (int q_y = -2; q_y <= 2; ++q_y) {
        for (int q_x = -2; q_x <= 2; ++q_x) {
            vec2 q_g = q_i + vec2(float(q_x), float(q_y));
            vec3 q_h = q_hash3(vec3(q_g, q_sd + 13.0));
            vec2 q_c = q_g + 0.15 + 0.7 * q_h.xy;
            float q_b = q_h.z * 0.6;
            float q_r = clamp((q_p - q_b) / (1.0 - q_b), 0.0, 1.0);
            q_r = q_r * q_r * (3.0 - 2.0 * q_r) * 1.75;
            float q_e = length(q_q - q_c) - q_r;
            q_d = wb_smin(q_d, q_e, 0.35);
        }
    }
    q_d += 0.12 * q_fbm(vec3(q_q * 2.3, q_t + q_sd), 4, 0.5, 2.0);
    float q_dpx = q_d * q_bs;
    float q_m = tr_mask(q_dpx, softness * q_bs);
    if (q_p <= 0.0001) q_m = 0.0;
    if (q_p >= 0.9999) q_m = 1.0;
    vec4 q_c4 = mix(tr_a(uv), tr_b(uv), q_m);
    float q_eb = tr_band(q_dpx - 0.5 * edgeWidth * q_bs, edgeWidth * q_bs) * step(0.0001, q_p) * step(q_p, 0.9999);
    q_c4 = mix(q_c4, vec4(edgeColor.rgb * edgeBrightness, 1.0), q_eb);
    return q_c4;
}
"""


def wipe_blobs():
    return tfx("wipe-blobs", "SX Wipe Blobs", "S_WipeBlobs",
               "Organic blobs of B appear at random places and times and grow until they merge (smooth-union signed "
               "distance in px, wobbling with animated noise), with feathered, anti-aliased edges and an optional "
               "coloured rim.",
               common([F("blobSize", "Blob Size (px)", 160, 4, 4000), F("softness", "Softness", 0.02, 0, 1),
                       F("edgeWidth", "Edge Width", 0.03, 0, 0.5), C("edgeColor", "Edge Color", "#80D0FF"),
                       F("edgeBrightness", "Edge Brightness", 1, 0, 10), F("speed", "Wobble Speed", 0.5, 0, 10),
                       F("randomSeed", "Seed", 0, 0, 1000)]),
               single(BLOBS))


# ---------------------------------------------------------------- Wipe Bands
BANDS = r"""
float wbd_ext(vec2 q_d, out float q_lo) {
    vec2 q_l = aurea.layer.xy;
    q_lo = min(min(0.0, q_l.x * q_d.x), min(q_l.y * q_d.y, dot(q_l, q_d)));
    return max(max(0.0, q_l.x * q_d.x), max(q_l.y * q_d.y, dot(q_l, q_d)));
}
// Signed distance (px, < 0 = B) for band index q_k.
float wbd_sd(float q_k, float q_t, float q_t0, float q_t1, float q_nb) {
    int q_o = int(order + 0.5);
    float q_s = clamp(stagger, 0.0, 0.95);
    float q_dl = q_o == 0 ? q_hash3(vec3(q_k, floor(randomSeed), 17.0)).x : clamp(q_k / max(q_nb - 1.0, 1.0), 0.0, 1.0);
    float q_l = clamp((tr_p() - q_dl * q_s) / (1.0 - q_s), 0.0, 1.0);
    float q_pad = 0.5 * max(feather, tr_fp()) + 0.5 * borderWidth + 1.0;
    float q_e = mix(q_t0 - q_pad, q_t1 + q_pad, q_l);
    bool q_flip = q_o == 2 && mod(q_k, 2.0) > 0.5;
    return q_flip ? (q_t1 + q_t0 - q_t) - q_e : q_t - q_e;
}
vec4 aurea_main(vec2 uv) {
    vec2 q_px = tr_px(uv);
    vec2 q_n = vec2(sin(wipeAngle), -cos(wipeAngle));
    vec2 q_tv = vec2(-q_n.y, q_n.x);
    float q_n0; float q_n1 = wbd_ext(q_n, q_n0);
    float q_t0; float q_t1 = wbd_ext(q_tv, q_t0);
    float q_bw = max(bandWidth, 1.0);
    float q_u = (dot(q_px, q_n) - q_n0) / q_bw;
    float q_nb = ceil((q_n1 - q_n0) / q_bw);
    float q_k = floor(q_u);
    float q_t = dot(q_px, q_tv);
    float q_sd = wbd_sd(q_k, q_t, q_t0, q_t1, q_nb);
    float q_m = tr_mask(q_sd, feather);
    // anti-alias the band boundary against the neighbouring band
    float q_f = q_u - q_k;
    float q_db = (q_f < 0.5 ? q_f : 1.0 - q_f) * q_bw;
    float q_kn = q_f < 0.5 ? q_k - 1.0 : q_k + 1.0;
    float q_mn = tr_mask(wbd_sd(q_kn, q_t, q_t0, q_t1, q_nb), feather);
    float q_w = clamp(0.5 + q_db / tr_fp(), 0.0, 1.0);
    q_m = mix(q_mn, q_m, q_w);
    if (tr_p() <= 0.0001) q_m = 0.0;
    if (tr_p() >= 0.9999) q_m = 1.0;
    vec4 q_c = mix(tr_a(uv), tr_b(uv), q_m);
    return tr_border(q_c, tr_band(q_sd, borderWidth) * step(0.0001, tr_p()) * step(tr_p(), 0.9999));
}
"""


def wipe_bands():
    return tfx("wipe-bands", "SX Wipe Bands", "S_WipeBands",
               "Parallel bands at any angle, each wiping B across its length with a delay from random, sequential "
               "or alternating (direction flips per band) order and stagger; edges are feathered signed distances, "
               "band boundaries are anti-aliased against their neighbours, optional border.",
               common([A("wipeAngle", "Angle", 90), F("bandWidth", "Band Width (px)", 60, 2, 2000),
                       E("order", "Order", ["Random", "Sequential", "Alternating"]), F("stagger", "Stagger", 0.5, 0, 0.95),
                       F("feather", "Feather (px)", 6, 0, 1000), F("randomSeed", "Seed", 0, 0, 1000)], border=True),
               single(BANDS, True))


# ---------------------------------------------------------------- Wipe Checker
CHECKER = r"""
vec4 aurea_main(vec2 uv) {
    float q_p = tr_p();
    vec2 q_px = tr_px(uv);
    float q_cs = max(cellSize, 2.0);
    vec2 q_ci = floor(q_px / q_cs);
    vec2 q_f = q_px - (q_ci + 0.5) * q_cs;
    int q_o = int(order + 0.5);
    float q_dl;
    if (q_o == 0) q_dl = mod(q_ci.x + q_ci.y, 2.0);
    else if (q_o == 1) q_dl = q_hash3(vec3(q_ci, floor(randomSeed) + 3.0)).x;
    else { vec2 q_cc = ((q_ci + 0.5) * q_cs - aurea.layer.xy * 0.5) / (0.5 * aurea.layer.xy); q_dl = clamp(length(q_cc) / 1.4142, 0.0, 1.0); }
    float q_s = clamp(stagger, 0.0, 0.95);
    if (q_o == 0) q_s = max(q_s, 0.5);
    float q_l = clamp((q_p - q_dl * q_s) / (1.0 - q_s), 0.0, 1.0);
    int q_st = int(cellStyle + 0.5);
    float q_m;
    float q_h = 0.5 * q_cs + tr_fp();
    if (q_st == 0) { float q_e = mix(-q_h, q_h, q_l); q_m = tr_mask(q_f.x - q_e, 0.0); if (q_l <= 0.0) q_m = 0.0; }
    else if (q_st == 1) { vec2 q_d = abs(q_f) - q_l * q_h; float q_sd = length(max(q_d, 0.0)) + min(max(q_d.x, q_d.y), 0.0); q_m = q_l > 0.0 ? tr_mask(q_sd, 0.0) : 0.0; }
    else q_m = q_l * q_l * (3.0 - 2.0 * q_l);
    if (q_p >= 0.9999) q_m = 1.0;
    return mix(tr_a(uv), tr_b(uv), q_m);
}
"""


def wipe_checker():
    return tfx("wipe-checker", "SX Wipe Checker", "S_WipeChecker",
               "Checkerboard transition: cells switch to B in checker, random or radial order with stagger, each "
               "sliding, growing from its centre or fading, with anti-aliased cell edges.",
               common([F("cellSize", "Cell Size (px)", 80, 2, 2000), E("order", "Order", ["Checker", "Random", "Radial"]),
                       E("cellStyle", "Cell Style", ["Slide", "Grow", "Fade"], 1), F("stagger", "Stagger", 0.6, 0, 0.95),
                       F("randomSeed", "Seed", 0, 0, 1000)]),
               single(CHECKER))


# ---------------------------------------------------------------- Wipe Pixelate
WP_MIX = TR + r"""
vec4 aurea_main(vec2 uv) {
    float q_h = 0.5 * mixWidth + 1e-3;
    return mix(tr_a(uv), tr_b(uv), smoothstep(0.5 - q_h, 0.5 + q_h, tr_p()));
}
"""


def wipe_pixelate():
    g = Graph()
    g.add(WP_MIX, "pm", 1.0)
    glsl, ins = blur_pyramid(g, "pp", "pm", 1.0, levels=7)
    final = TR + glsl + r"""
vec4 aurea_main(vec2 uv) {
    float q_p = tr_p();
    float q_k = pow(1.0 - abs(2.0 * q_p - 1.0), max(curve, 0.05));
    float q_bs = max(maxBlock * q_k, 1.0);
    if (q_bs * aurea.layer.z < 1.01) return texture(pm, uv);
    vec2 q_px = tr_px(uv);
    vec2 q_c = (floor(q_px / q_bs) + 0.5) * q_bs;
    return pp_var(aurea_uv_from_layer(q_c / aurea.layer.xy), q_bs * 0.3);
}
"""
    return tfx("wipe-pixelate", "SX Wipe Pixelate", "S_WipePixelate",
               "A pixelates into ever larger blocks, crossfades to B at the coarsest point and resolves back: every "
               "block takes the area-averaged colour of its footprint (gaussian pyramid, since a uniform crossfade "
               "commutes with averaging only one pyramid is needed), block growth curve and mix width.",
               common([F("maxBlock", "Max Block (px)", 48, 2, 400), F("curve", "Curve", 1, 0.2, 5),
                       F("mixWidth", "Mix Width", 0.2, 0, 1)]),
               g.final(final, ins + ["pm"]))


# ---------------------------------------------------------------- Wipe Stripes
STRIPES = r"""
vec4 aurea_main(vec2 uv) {
    float q_p = tr_p();
    vec2 q_px = tr_px(uv);
    vec2 q_n = vec2(cos(stripeAngle), sin(stripeAngle));
    float q_sw = max(stripeWidth, 2.0);
    float q_u = dot(q_px, q_n) / q_sw;
    float q_k = floor(q_u);
    float q_f = (q_u - q_k - 0.5) * q_sw;
    float q_s = clamp(randomDelay, 0.0, 0.95);
    float q_dl = q_hash3(vec3(q_k, floor(randomSeed), 23.0)).x;
    float q_l = clamp((q_p - q_dl * q_s) / (1.0 - q_s), 0.0, 1.0);
    q_l = q_l * q_l * (3.0 - 2.0 * q_l);
    float q_h = 0.5 * q_sw + tr_fp() + softness;
    float q_sd = stripeMode < 0.5 ? abs(q_f) - q_l * q_h : q_f + 0.5 * q_sw - q_l * (q_sw + 2.0 * (tr_fp() + softness));
    float q_m = q_l > 0.0 ? tr_mask(q_sd, softness) : 0.0;
    if (q_p >= 0.9999) q_m = 1.0;
    return mix(tr_a(uv), tr_b(uv), q_m);
}
"""


def wipe_stripes():
    return tfx("wipe-stripes", "SX Wipe Stripes", "S_WipeStripes",
               "Stripes at any angle open from their centre lines or sweep across, each with a random delay and an "
               "eased opening; signed-distance edges with softness and a one-pixel minimum.",
               common([A("stripeAngle", "Angle", 0), F("stripeWidth", "Stripe Width (px)", 60, 2, 2000),
                       E("stripeMode", "Mode", ["Open From Center", "Sweep"]), F("randomDelay", "Random Delay", 0.4, 0, 0.95),
                       F("softness", "Softness (px)", 1, 0, 200), F("randomSeed", "Seed", 0, 0, 1000)]),
               single(STRIPES))


# ---------------------------------------------------------------- Wipe Circle
CIRCLE = r"""
vec4 aurea_main(vec2 uv) {
    float q_p0 = tr_p();
    float q_p = invertWipe > 0.5 ? 1.0 - q_p0 : q_p0;
    vec2 q_c = aurea_layer_uv(center) * aurea.layer.xy;
    vec2 q_v = tr_px(uv) - q_c;
    vec2 q_asp = vec2(max(aspect, 0.05), 1.0);
    float q_need = 0.0;
    for (int q_i = 0; q_i < 4; ++q_i) {
        vec2 q_k = vec2(float(q_i - 2 * (q_i / 2)), float(q_i / 2)) * aurea.layer.xy - q_c;
        q_need = max(q_need, length(q_k / q_asp));
    }
    float q_pad = 0.5 * max(feather, tr_fp()) + 0.5 * borderWidth + 1.0;
    float q_r = q_p * (q_need + q_pad);
    float q_sd = (length(q_v / q_asp) - q_r) * min(q_asp.x, 1.0);
    float q_m = tr_mask(q_sd, feather);
    if (invertWipe > 0.5) q_m = 1.0 - q_m;
    if (q_p0 <= 0.0001) q_m = 0.0;
    if (q_p0 >= 0.9999) q_m = 1.0;
    vec4 q_c4 = mix(tr_a(uv), tr_b(uv), q_m);
    return tr_border(q_c4, tr_band(q_sd, borderWidth) * step(0.0001, q_p0) * step(q_p0, 0.9999));
}
"""


def wipe_circle():
    return tfx("wipe-circle", "SX Wipe Circle", "S_WipeCircle",
               "Circular or elliptical iris from any centre, sized to reach the farthest corner exactly, feather "
               "down to one pixel, anti-aliased border and invert (closing iris).",
               common([PT("center", "Center", (0.5, 0.5)), F("aspect", "Aspect", 1, 0.05, 20),
                       F("feather", "Feather (px)", 10, 0, 1000), B("invertWipe", "Invert (close in)", False)], border=True),
               single(CIRCLE, True))


EFFECTS = [clouds(), gradient(), grid(), caustics(), texture_plasma(), texture_spots(),
           dissolve_glow(), dissolve_blur(), dissolve_distort(), dissolve_speckle(),
           wipe_blobs(), wipe_bands(), wipe_checker(), wipe_pixelate(), wipe_stripes(), wipe_circle()]
