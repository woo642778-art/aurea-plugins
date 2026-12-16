"""Shared GLSL and graph builders for the VX suite (independent counterparts of Video Copilot tools).

jfa()  exact-ish Euclidean distance field of a mask by jump flooding: one seed pass marks the inside texels that
       touch the outside, then 11 passes with steps 1024 .. 1 and a final 1-step pass propagate the nearest seed.
       The consumer reads vx_{p}_sd(uv): signed distance in layer px (negative inside), with the sign taken from
       the mask, so text and logos can be outlined, filled, beveled or extruded at any size.
"""
from qlib import Graph  # noqa: F401

VX = r"""
// ---- VX shared ----
const vec3 VX_Y = vec3(0.2126, 0.7152, 0.0722);
float vx_l(vec3 q_c) { return dot(q_c, VX_Y); }
vec2 vx_px(vec2 uv) { return aurea_layer_uv(uv) * aurea.layer.xy; }
float vx_k() { return aurea.layer.x / 1920.0; }
// OKLab (Ottosson), linear sRGB in
vec3 vx_oklab(vec3 q_c) {
    vec3 q_l = mat3(0.4122214708, 0.2119034982, 0.0883024619, 0.5363325363, 0.6806995451, 0.2817188376,
                    0.0514459929, 0.1073969566, 0.6299787005) * q_c;
    q_l = sign(q_l) * pow(abs(q_l), vec3(1.0 / 3.0));
    return mat3(0.2104542553, 1.9779984951, 0.0259040371, 0.7936177850, -2.4285922050, 0.7827717662,
                -0.0040720468, 0.4505937099, -0.8086757660) * q_l;
}
vec3 vx_linrgb(vec3 q_o) {
    vec3 q_l = mat3(1.0, 1.0, 1.0, 0.3963377774, -0.1055613458, -0.0894841775,
                    0.2158037573, -0.0638541728, -1.2914855480) * q_o;
    q_l = q_l * q_l * q_l;
    return mat3(4.0767416621, -1.2684380046, -0.0041960863, -3.3077115913, 2.6097574011, -0.7034186147,
                0.2309699292, -0.3413193965, 1.7076147010) * q_l;
}
float vx_h(float q_a, float q_b) { return q_hash3(vec3(q_a, q_b, 91.0)).x; }
"""



def jfa(g, p, mask_expr, active_expr="true", scale=1.0, prelude="", thresh="0.5"):
    """Adds the jump-flooding passes. mask_expr: GLSL float of uv (render uv of the pass). Returns (glsl, inputs):
    glsl defines float vx_{p}_sd(vec2 uv) for the consumer (which must list inputs)."""
    seed = prelude + f"""
float {p}_m(vec2 uv) {{ return {mask_expr}; }}
vec4 aurea_main(vec2 uv) {{
    if (!({active_expr})) return vec4(-1.0, -1.0, 0.0, 0.0);
    vec2 q_tx = 1.0 / aurea.resolution.xy;
    bool q_in = {p}_m(uv) >= {thresh};
    bool q_e = false;
    if (q_in) {{
        q_e = {p}_m(uv + vec2(q_tx.x, 0.0)) < {thresh} || {p}_m(uv - vec2(q_tx.x, 0.0)) < {thresh}
           || {p}_m(uv + vec2(0.0, q_tx.y)) < {thresh} || {p}_m(uv - vec2(0.0, q_tx.y)) < {thresh};
    }}
    vec2 q_c = floor(gl_FragCoord.xy);
    return vec4(q_e ? q_c : vec2(-1.0), 0.0, q_in ? 1.0 : 0.0);
}}
"""
    g.add(seed, f"{p}0", scale)
    prev = f"{p}0"
    steps = [1024, 512, 256, 128, 64, 32, 16, 8, 4, 2, 1, 1]
    for k, st in enumerate(steps):
        body = prelude + f"""
vec4 aurea_main(vec2 uv) {{
    if (!({active_expr})) return vec4(-1.0, -1.0, 0.0, 0.0);
    ivec2 q_c = ivec2(gl_FragCoord.xy); ivec2 q_sz = textureSize({prev}, 0);
    vec4 q_me = texelFetch({prev}, q_c, 0);
    vec2 q_best = q_me.xy; vec2 q_cp = vec2(q_c);
    float q_bd = q_best.x < 0.0 ? 1e12 : dot(q_cp - q_best, q_cp - q_best);
    for (int q_j = -1; q_j <= 1; ++q_j) {{
        for (int q_i = -1; q_i <= 1; ++q_i) {{
            if (q_i == 0 && q_j == 0) continue;
            ivec2 q_q = q_c + ivec2(q_i, q_j) * {st};
            if (any(lessThan(q_q, ivec2(0))) || any(greaterThanEqual(q_q, q_sz))) continue;
            vec2 q_s = texelFetch({prev}, q_q, 0).xy;
            if (q_s.x < 0.0) continue;
            float q_d = dot(q_cp - q_s, q_cp - q_s);
            if (q_d < q_bd) {{ q_bd = q_d; q_best = q_s; }}
        }}
    }}
    return vec4(q_best, 0.0, q_me.w);
}}
"""
        name = f"{p}{k + 1}"
        g.add(body, name, scale, [prev])
        prev = name
    glsl = f"""
// signed distance to the mask edge in layer px (negative inside); 1e5 when the mask is empty
float vx_{p}_sd(vec2 uv) {{
    ivec2 q_sz = textureSize({prev}, 0);
    vec2 q_f = uv * vec2(q_sz) - 0.5;
    ivec2 q_c = clamp(ivec2(floor(q_f + 0.5)), ivec2(0), q_sz - 1);
    vec4 q_t = texelFetch({prev}, q_c, 0);
    if (q_t.x < 0.0) return q_t.w > 0.5 ? -1e5 : 1e5;
    float q_d = length(q_f - q_t.xy);
    float q_s = q_t.w > 0.5 ? -(q_d + 0.5) : q_d - 0.5;
    return q_s / ({scale} * max(aurea.layer.z, 1e-4));
}}
"""
    return glsl, [prev]
