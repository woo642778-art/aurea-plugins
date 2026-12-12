"""Shared pieces of the CC suite (v2 rebuild).

CCQ is a GLSL helper library (registered as LIBS["ccq"]) used next to qlib's GLSL_Q:

  cc_warpj      warp sampling with a known Jacobian (analytic footprint): sharp Catmull-Rom where the
                mapping magnifies, anisotropic taps where it minifies; used where the mapping is
                discontinuous (tiles, mirrors) and screen-space derivatives would be wrong at the seams
  cc_cover      anti-aliased coverage of a warped layer edge, measured in output pixels
  cc_blendS     AE blend modes evaluated on sRGB-encoded values (how AE blends in a non-linear project)
  cc_compS      W3C compositing of a premultiplied top layer with a blend mode
  cc_lvec, cc_brdf   AE-style light controls and an energy-normalised GGX + Schlick lighting model
  cc_dith       triangular dither in sRGB space so gradients never band in 8-bit exports
  OKLab         perceptual colour interpolation

bump_graph() builds the height-field pipeline shared by Blobbylize, Glass and Plastic: the chosen property of
the bump layer at full resolution, an exact gaussian of the Softness, and a shading pass that reads the
gradient with 1-texel central differences (continuous, no facets) and lights it with cc_brdf.
"""
import lib
from lib import F, A, PT, C, E, LI, PROPERTY_OPTIONS
from qlib import Graph, gauss_hv

CCQ = r"""
// ---- CCQ: CC suite helpers (v2) ----
vec2 cc_lp(vec2 q_uv) { return aurea_layer_uv(q_uv) * aurea.layer.xy; }
vec2 cc_pu(vec2 q_p) { return aurea_uv_from_layer(q_p / aurea.layer.xy); }
// Warp sampling with a known footprint: q_dx/q_dy = change of the source uv per output pixel.
vec4 cc_warpj(sampler2D q_s, vec2 q_uv, vec2 q_dx, vec2 q_dy) {
    vec2 q_ts = vec2(textureSize(q_s, 0));
    float q_lx = length(q_dx * q_ts); float q_ly = length(q_dy * q_ts);
    vec2 q_maj = q_lx > q_ly ? q_dx : q_dy; vec2 q_min = q_lx > q_ly ? q_dy : q_dx;
    float q_len = max(q_lx, q_ly); float q_wid = min(q_lx, q_ly);
    if (q_len <= 1.25) return q_bicubic(q_s, q_uv);
    int q_n = int(min(ceil(q_len), 24.0));
    int q_m = q_wid > 2.0 ? 3 : 1;
    vec4 q_acc = vec4(0.0);
    for (int q_j = 0; q_j < 3; ++q_j) {
        if (q_j >= q_m) break;
        vec2 q_o = q_m == 1 ? vec2(0.0) : q_min * ((float(q_j) + 0.5) / 3.0 - 0.5);
        for (int q_i = 0; q_i < 24; ++q_i) {
            if (q_i >= q_n) break;
            q_acc += texture(q_s, q_uv + q_o + q_maj * ((float(q_i) + 0.5) / float(q_n) - 0.5));
        }
    }
    return q_acc / float(q_n * q_m);
}
// Coverage (0..1) of the layer rectangle at a warped layer uv, anti-aliased over one output pixel.
// Call in uniform control flow (uses derivatives).
float cc_cover(vec2 q_luv) {
    vec2 q_p = q_luv * aurea.layer.xy;
    vec2 q_fw = max(fwidth(q_p), vec2(1e-4));
    vec2 q_d = min(q_p, aurea.layer.xy - q_p) / q_fw;
    return clamp(q_d.x + 0.5, 0.0, 1.0) * clamp(q_d.y + 0.5, 0.0, 1.0);
}
// Same with an explicit footprint (layer px per output px).
float cc_coverj(vec2 q_luv, vec2 q_fw) {
    vec2 q_p = q_luv * aurea.layer.xy;
    vec2 q_d = min(q_p, aurea.layer.xy - q_p) / max(q_fw, vec2(1e-4));
    return clamp(q_d.x + 0.5, 0.0, 1.0) * clamp(q_d.y + 0.5, 0.0, 1.0);
}
// Anti-aliased inside test of a signed distance given in output pixels (negative = inside).
float cc_aa(float q_dpx) { return clamp(0.5 - q_dpx, 0.0, 1.0); }
// Signed distance (any unit) to output-pixel units using its own screen derivative.
float cc_aad(float q_d) { return cc_aa(q_d / max(fwidth(q_d), 1e-6)); }
vec3 cc_enc(vec3 q_c) { return aurea_linear_to_srgb(max(q_c, vec3(0.0))); }
vec3 cc_dec(vec3 q_c) { return aurea_srgb_to_linear(max(q_c, vec3(0.0))); }
float cc_lum(vec3 q_c) { return dot(q_c, vec3(0.2126, 0.7152, 0.0722)); }
// Blend modes on sRGB-encoded straight colours (b = backdrop, s = source).
// 0 Normal 1 Add 2 Multiply 3 Screen 4 Overlay 5 Soft Light 6 Hard Light 7 Darken 8 Lighten
// 9 Difference 10 Exclusion 11 Subtract
vec3 cc_blendS(vec3 q_b, vec3 q_s, int q_m) {
    if (q_m == 0) return q_s;
    if (q_m == 1) return q_b + q_s;
    if (q_m == 2) return q_b * q_s;
    if (q_m == 3) return q_b + q_s - q_b * q_s;
    if (q_m == 4) return mix(2.0 * q_b * q_s, 1.0 - 2.0 * (1.0 - q_b) * (1.0 - q_s), step(0.5, q_b));
    if (q_m == 5) {
        vec3 q_d = mix(((16.0 * q_b - 12.0) * q_b + 4.0) * q_b, sqrt(max(q_b, 0.0)), step(0.25, q_b));
        return mix(q_b - (1.0 - 2.0 * q_s) * q_b * (1.0 - q_b), q_b + (2.0 * q_s - 1.0) * (q_d - q_b), step(0.5, q_s));
    }
    if (q_m == 6) return mix(2.0 * q_b * q_s, 1.0 - 2.0 * (1.0 - q_b) * (1.0 - q_s), step(0.5, q_s));
    if (q_m == 7) return min(q_b, q_s);
    if (q_m == 8) return max(q_b, q_s);
    if (q_m == 9) return abs(q_b - q_s);
    if (q_m == 10) return q_b + q_s - 2.0 * q_b * q_s;
    return max(q_b - q_s, 0.0);
}
// W3C compositing: premultiplied top over premultiplied bottom with blend mode q_m (linear in/out).
vec4 cc_compS(vec4 q_top, vec4 q_bot, int q_m) {
    vec4 q_t = aurea_unpremultiply(q_top); vec4 q_b = aurea_unpremultiply(q_bot);
    vec3 q_bl = cc_dec(cc_blendS(cc_enc(q_b.rgb), cc_enc(q_t.rgb), q_m));
    vec3 q_mx = mix(q_t.rgb, q_bl, q_b.a);
    return vec4(q_mx * q_t.a + q_b.rgb * q_b.a * (1.0 - q_t.a), q_t.a + q_b.a * (1.0 - q_t.a));
}
// Triangular dither of 1/255 in sRGB space (premultiplied colour in, out).
vec4 cc_dith(vec4 q_c) {
    if (q_c.a <= 0.0) return q_c;
    float q_n = q_ign(gl_FragCoord.xy) + q_ign(gl_FragCoord.xy + vec2(47.0, 13.0)) - 1.0;
    vec3 q_s = cc_enc(q_c.rgb / q_c.a) + q_n / 255.0;
    return vec4(cc_dec(q_s) * q_c.a, q_c.a);
}
vec3 cc_oklab(vec3 q_c) {
    q_c = max(q_c, vec3(0.0));
    vec3 q_l = vec3(0.4122214708 * q_c.r + 0.5363325363 * q_c.g + 0.0514459929 * q_c.b,
                    0.2119034982 * q_c.r + 0.6806995451 * q_c.g + 0.1073969566 * q_c.b,
                    0.0883024619 * q_c.r + 0.2817188376 * q_c.g + 0.6299787005 * q_c.b);
    q_l = pow(q_l, vec3(1.0 / 3.0));
    return vec3(0.2104542553 * q_l.x + 0.7936177850 * q_l.y - 0.0040720468 * q_l.z,
                1.9779984951 * q_l.x - 2.4285922050 * q_l.y + 0.4505937099 * q_l.z,
                0.0259040371 * q_l.x + 0.7827717662 * q_l.y - 0.8086757660 * q_l.z);
}
vec3 cc_oklabinv(vec3 q_c) {
    vec3 q_l = vec3(q_c.x + 0.3963377774 * q_c.y + 0.2158037573 * q_c.z,
                    q_c.x - 0.1055613458 * q_c.y - 0.0638541728 * q_c.z,
                    q_c.x - 0.0894841775 * q_c.y - 1.2914855480 * q_c.z);
    q_l = q_l * q_l * q_l;
    return max(vec3(4.0767416621 * q_l.x - 3.3077115913 * q_l.y + 0.2309699292 * q_l.z,
                   -1.2684380046 * q_l.x + 2.6097574011 * q_l.y - 0.3413193965 * q_l.z,
                   -0.0041960863 * q_l.x - 0.7034186147 * q_l.y + 1.7076147010 * q_l.z), vec3(0.0));
}
vec3 cc_okmix(vec3 q_a, vec3 q_b, float q_t) { return cc_oklabinv(mix(cc_oklab(q_a), cc_oklab(q_b), q_t)); }
// AE light controls: type 0 distant (direction 0 = up, clockwise; height -100..100 = elevation), 1 point.
vec3 cc_lvec(float q_type, float q_dir, float q_height, vec2 q_lpos, vec2 q_p) {
    if (cc_i(q_type) == 1) return normalize(vec3(q_lpos - q_p, max(abs(q_height), 1.0) * 6.0 * sign(q_height + 1e-4)));
    float q_el = clamp(q_height, -100.0, 100.0) / 100.0 * 1.5707963;
    return normalize(vec3(sin(q_dir) * cos(q_el), -cos(q_dir) * cos(q_el), sin(q_el)));
}
// Energy-normalised GGX specular + Lambert diffuse with Schlick Fresnel. q_rough 0..1, q_metal 0..1.
vec3 cc_brdf(vec3 q_base, vec3 q_n, vec3 q_l, vec3 q_v, vec3 q_lc, float q_li,
             float q_amb, float q_dif, float q_spec, float q_rough, float q_metal) {
    vec3 q_h = normalize(q_l + q_v);
    float q_nl = max(dot(q_n, q_l), 0.0); float q_nv = max(dot(q_n, q_v), 1e-3);
    float q_nh = max(dot(q_n, q_h), 0.0); float q_vh = max(dot(q_v, q_h), 0.0);
    float q_a = max(q_rough * q_rough, 0.002); float q_a2 = q_a * q_a;
    float q_dd = q_nh * q_nh * (q_a2 - 1.0) + 1.0;
    float q_D = q_a2 / (3.14159265 * q_dd * q_dd);
    float q_k = q_a * 0.5;
    float q_G = (q_nl / (q_nl * (1.0 - q_k) + q_k)) * (q_nv / (q_nv * (1.0 - q_k) + q_k));
    vec3 q_f0 = mix(vec3(0.04), clamp(q_base, 0.0, 1.0), q_metal);
    vec3 q_F = q_f0 + (1.0 - q_f0) * pow(1.0 - q_vh, 5.0);
    vec3 q_sp = q_D * q_G * q_F / max(4.0 * q_nl * q_nv, 1e-3) * q_nl;
    vec3 q_kd = (1.0 - q_F) * (1.0 - q_metal * 0.85);
    return q_base * q_amb + (q_kd * q_base * q_dif * q_nl + q_sp * q_spec * 0.25) * q_lc * q_li;
}
mat3 cc_rx(float q_a) { float q_c = cos(q_a); float q_s = sin(q_a); return mat3(1, 0, 0, 0, q_c, q_s, 0, -q_s, q_c); }
mat3 cc_ry(float q_a) { float q_c = cos(q_a); float q_s = sin(q_a); return mat3(q_c, 0, -q_s, 0, 1, 0, q_s, 0, q_c); }
mat3 cc_rz(float q_a) { float q_c = cos(q_a); float q_s = sin(q_a); return mat3(q_c, q_s, 0, -q_s, q_c, 0, 0, 0, 1); }
"""
lib.LIBS["ccq"] = CCQ
LIBS = ("q", "ccq")


def G():
    return Graph(libs=LIBS)


def fx(slug, name, cat, desc, params, passes, margin=0, **kw):
    d = dict(slug=slug, name=name, cat=cat, desc=desc, params=params, passes=passes)
    if margin:
        d["margin"] = margin
    d.update(kw)
    return d


def light_params(height=35, rough=8, metal=100):
    return [F("lightIntensity", "Light Intensity", 100, 0, 200), C("lightColor", "Light Color", "#FFFFFF"),
            E("lightType", "Light Type", ["Distant Light", "Point Light"], 0),
            F("lightHeight", "Light Height", height, -100, 100), PT("lightPosition", "Light Position", (0.25, 0.25)),
            A("lightDirection", "Light Direction", -45),
            F("ambient", "Ambient", 40, 0, 200), F("diffuse", "Diffuse", 60, 0, 200),
            F("specular", "Specular", 60, 0, 200), F("roughness", "Roughness", rough, 0, 100),
            F("metal", "Metal", metal, 0, 100)]


LIGHT_EVAL = r"""
vec3 cc_light(vec3 q_base, vec3 q_n, vec2 q_ppx) {
    vec3 q_l = cc_lvec(lightType, lightDirection, lightHeight, cc_lp(lightPosition), q_ppx);
    return cc_brdf(q_base, q_n, q_l, vec3(0.0, 0.0, 1.0), lightColor.rgb, lightIntensity * 0.01,
                   ambient * 0.01, diffuse * 0.01, specular * 0.01, max(roughness * 0.01, 0.03), metal * 0.01);
}
"""


def bump_graph(map_id, prop_id="property", soft_expr="softness * 0.6 + 0.7", src_expr=None):
    """Height pipeline: returns (graph, height_target). The height pass stores the property (0..1) in r and the
    map alpha in g; the gaussian of soft_expr px follows."""
    g = G()
    rd = src_expr or f"({map_id}_connected ? texture({map_id}, uv) : texture(aurea_source, uv))"
    g.add(f"""
vec4 aurea_main(vec2 uv) {{
    vec4 q_c = aurea_unpremultiply({rd});
    return vec4(cc_prop(q_c, {prop_id}), q_c.a, 0.0, 1.0);
}}""", "bh", 1.0)
    tgt = gauss_hv(g, "bb", "bh", soft_expr, 1.0)
    return g, tgt


BUMP_READ = r"""
// Height and gradient (per layer px) of the blurred property map.
vec3 cc_bump(sampler2D q_h, vec2 uv) {
    vec2 q_t = q_texel(q_h);
    float q_c = texture(q_h, uv).r;
    float q_gx = texture(q_h, uv + vec2(q_t.x, 0.0)).r - texture(q_h, uv - vec2(q_t.x, 0.0)).r;
    float q_gy = texture(q_h, uv + vec2(0.0, q_t.y)).r - texture(q_h, uv - vec2(0.0, q_t.y)).r;
    return vec3(q_c, vec2(q_gx, q_gy) * 0.5 * aurea.layer.z);
}
"""
