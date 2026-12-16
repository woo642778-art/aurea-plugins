"""Shared GLSL and graph builders for the PX suite (independent counterparts of Plugin Everything tools).

dir_gauss()   separable gaussian along two arbitrary (rotated, scaled) axes, so a glow or blur can be anisotropic at
              any angle; each axis is one pass.
geo_passes()  geodesic distance inside a mask by ray propagation: every pass marches 16 directions from each texel
              and keeps the smallest (distance at the reached texel + straight segment length) while the segment
              stays inside the domain, so distances bend around holes and follow letter shapes. Optionally the pass
              also carries a label (connected component id) and a side flag, which DiscoText uses to parameterise
              outlines along their length.
seg_passes()  text segmentation into lines, words and characters from the alpha of a rendered text layer, written
              to small lookup textures (see px_text.py).
"""
from qlib import Graph

PX_LIBS = ("q",)


def G():
    return Graph(libs=PX_LIBS)


def fx(slug, name, orig, cat, desc, params, passes, **kw):
    d = dict(slug=slug, name=name, orig=orig, cat=cat, desc=desc, params=params, passes=passes)
    d.update({k: v for k, v in kw.items() if v})
    for pr in d.get("presets", []):
        pr.setdefault("id", "".join(c if c.isalnum() else "-" for c in pr["name"].lower()).strip("-"))
    return d


PX = r"""
// ---- PX shared ----
const vec3 PX_Y = vec3(0.2126, 0.7152, 0.0722);
float px_l(vec3 q_c) { return dot(q_c, PX_Y); }
vec2 px_px(vec2 uv) { return aurea_layer_uv(uv) * aurea.layer.xy; }          // render uv -> layer px
vec2 px_uv(vec2 q_p) { return aurea_uv_from_layer(q_p / aurea.layer.xy); }    // layer px -> render uv
vec2 px_pt(vec2 q_pt) { return aurea_layer_uv(q_pt) * aurea.layer.xy; }      // point param -> layer px
float px_k() { return aurea.layer.x / 1920.0; }
vec3 px_hue(float q_h) { return clamp(abs(fract(q_h + vec3(0.0, 2.0, 1.0) / 3.0) * 6.0 - 3.0) - 1.0, 0.0, 1.0); }
vec3 px_tosrgb(vec3 q_c) { return aurea_linear_to_srgb(max(q_c, 0.0)); }
vec3 px_tolin(vec3 q_c) { return aurea_srgb_to_linear(max(q_c, 0.0)); }
float px_ovl(float q_b, float q_s) { return q_b < 0.5 ? 2.0 * q_b * q_s : 1.0 - 2.0 * (1.0 - q_b) * (1.0 - q_s); }
vec3 px_overlay(vec3 q_b, vec3 q_s) {  // AE overlay in display space
    vec3 q_x = px_tosrgb(q_b), q_y = px_tosrgb(q_s);
    return px_tolin(vec3(px_ovl(q_x.r, q_y.r), px_ovl(q_x.g, q_y.g), px_ovl(q_x.b, q_y.b)));
}
// 2D rotation
vec2 px_rot(vec2 q_p, float q_a) { float q_c = cos(q_a), q_s = sin(q_a); return vec2(q_c * q_p.x - q_s * q_p.y, q_s * q_p.x + q_c * q_p.y); }
// Triangular-pdf dither in display space (removes 8-bit banding of soft gradients).
vec3 px_dither(vec3 q_c, vec2 q_fc, float q_amt) {
    if (q_amt <= 0.0) return q_c;
    vec3 q_n = q_hash3(vec3(q_fc, floor(aurea.time.y))) + q_hash3(vec3(q_fc + 17.0, floor(aurea.time.y) + 3.0)) - 1.0;
    vec3 q_s = px_tosrgb(q_c) + q_n * q_amt / 255.0;
    return px_tolin(max(q_s, 0.0));
}
"""


def dir_gauss(g, p, src, sigma_expr, dir1, dir2, scale, active="true", prelude=""):
    """Gaussian of sigma_expr layer px along dir1 (first pass) then dir2 (second pass); dirs are GLSL vec2 in layer
    px per unit (their length scales the sigma, 0 skips the axis). Returns the second target."""
    for k, d in enumerate((dir1, dir2)):
        name = f"{p}{'ab'[k]}"
        inp = src if k == 0 else f"{p}a"
        body = prelude + f"""
vec4 aurea_main(vec2 uv) {{
    if (!({active})) return vec4(0.0);
    vec2 q_d = {d};
    float q_len = length(q_d);
    float q_sig = max({sigma_expr}, 0.0) * q_len * aurea.layer.z;   // texels of this pass
    if (q_sig < 0.08 || q_len < 1e-5) return texture({inp}, uv);
    vec2 q_step = (q_d / q_len) * aurea.resolution.zw;
    return q_gauss1({inp}, uv, q_step, q_sig);
}}"""
        ins = [] if inp == "aurea_source" else [inp]
        g.add(body, name, scale, ins)
    return f"{p}b"
