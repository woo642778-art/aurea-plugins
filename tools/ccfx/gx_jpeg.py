"""Block-transform (JPEG / MPEG style) compression artifacts as four separable passes.

jpeg_graph(g, p, src, ...) converts src to YCbCr, runs an exact 8x8 DCT per block (luma on cells of `block` px,
chroma on cells twice that size for 4:2:0), quantises with the standard ITU T.81 Annex K tables scaled by an
IJG-style quality (1..100), optionally corrupts whole blocks in the coefficient domain, and inverts the transform.
All passes run at scale 1 on the pass pixel grid, so blocks are pixel exact. Returns the output target name
(premultiplied linear RGBA).
"""

# ITU-T T.81 Annex K example quantisation tables (luminance, chrominance), row-major by (v, u).
JQL = [16, 11, 10, 16, 24, 40, 51, 61, 12, 12, 14, 19, 26, 58, 60, 55, 14, 13, 16, 24, 40, 57, 69, 56,
       14, 17, 22, 29, 51, 87, 80, 62, 18, 22, 37, 56, 68, 109, 103, 77, 24, 35, 55, 64, 81, 104, 113, 92,
       49, 64, 78, 87, 103, 121, 120, 101, 72, 92, 95, 98, 112, 100, 103, 99]
JQC = [17, 18, 24, 47, 99, 99, 99, 99, 18, 21, 26, 66, 99, 99, 99, 99, 24, 26, 56, 99, 99, 99, 99, 99,
       47, 66, 99, 99, 99, 99, 99, 99] + [99] * 32


def _arr(a):
    return "float[64](" + ", ".join(f"{v:.1f}" for v in a) + ")"


def _ins(s):
    return None if s == "aurea_source" else [s]


def jpeg_graph(g, p, src, active="true", block="1.0", quality="50.0", corrupt="0.0", seed="0.0", prelude="",
               csub="2.0"):
    com = prelude + f"""
float {p}_cs() {{ return max(floor(({block}) + 0.5), 1.0); }}
float {p}_cc() {{ return {p}_cs() * max(floor(({csub}) + 0.5), 1.0); }}
float {p}_al(float q_k) {{ return q_k < 0.5 ? 0.35355339 : 0.5; }}
float {p}_co(float q_x, float q_k) {{ return cos((2.0 * q_x + 1.0) * q_k * 0.19634954); }}
vec2 {p}_px(vec2 uv) {{ return floor(uv * aurea.resolution.xy); }}
vec2 {p}_uv(vec2 q_c) {{ return q_c * aurea.resolution.zw; }}
"""
    # colour conversion
    g.add(com + f"""
vec4 aurea_main(vec2 uv) {{
    if (!({active})) return vec4(0.0);
    vec4 q_s = texture({src}, uv);
    vec3 q_c = q_tosrgb(clamp(aurea_unpremultiply(q_s).rgb, 0.0, 1.0));
    float q_y = dot(q_c, vec3(0.299, 0.587, 0.114));
    return vec4(q_y - 0.5, (q_c.b - q_y) * 0.564, (q_c.r - q_y) * 0.713, q_s.a);
}}""", f"{p}y", 1.0, _ins(src))
    # forward DCT, rows
    g.add(com + f"""
vec4 aurea_main(vec2 uv) {{
    if (!({active})) return vec4(0.0);
    vec2 q_px = {p}_px(uv); float q_cs = {p}_cs(); float q_cc = {p}_cc();
    vec4 q_o = vec4(0.0, 0.0, 0.0, texture({p}y, uv).a);
    vec2 q_l = floor(q_px / q_cs); float q_u = mod(q_l.x, 8.0); float q_b = q_l.x - q_u; float q_yc = (q_l.y + 0.5) * q_cs;
    vec2 q_m = floor(q_px / q_cc); float q_uc = mod(q_m.x, 8.0); float q_bc = q_m.x - q_uc; float q_ycc = (q_m.y + 0.5) * q_cc;
    for (int q_i = 0; q_i < 8; ++q_i) {{
        float q_x = float(q_i);
        q_o.r += texture({p}y, {p}_uv(vec2((q_b + q_x + 0.5) * q_cs, q_yc))).r * {p}_co(q_x, q_u);
        q_o.gb += texture({p}y, {p}_uv(vec2((q_bc + q_x + 0.5) * q_cc, q_ycc))).gb * {p}_co(q_x, q_uc);
    }}
    q_o.r *= {p}_al(q_u); q_o.gb *= {p}_al(q_uc);
    return q_o;
}}""", f"{p}d1", 1.0, [f"{p}y"])
    # forward DCT, columns + quantisation + block corruption
    g.add(com + f"""
const float {p}_QL[64] = {_arr(JQL)};
const float {p}_QC[64] = {_arr(JQC)};
float {p}_qs() {{ float q_q = clamp({quality}, 1.0, 100.0); return q_q < 50.0 ? 5000.0 / q_q : 200.0 - 2.0 * q_q; }}
vec4 aurea_main(vec2 uv) {{
    if (!({active})) return vec4(0.0);
    vec2 q_px = {p}_px(uv); float q_cs = {p}_cs(); float q_cc = {p}_cc();
    vec4 q_o = vec4(0.0, 0.0, 0.0, texture({p}d1, uv).a);
    vec2 q_l = floor(q_px / q_cs); float q_u = mod(q_l.x, 8.0); float q_v = mod(q_l.y, 8.0);
    float q_b = q_l.y - q_v; float q_xc = (q_l.x + 0.5) * q_cs;
    vec2 q_m = floor(q_px / q_cc); float q_uc = mod(q_m.x, 8.0); float q_vc = mod(q_m.y, 8.0);
    float q_bc = q_m.y - q_vc; float q_xcc = (q_m.x + 0.5) * q_cc;
    for (int q_i = 0; q_i < 8; ++q_i) {{
        float q_y = float(q_i);
        q_o.r += texture({p}d1, {p}_uv(vec2(q_xc, (q_b + q_y + 0.5) * q_cs))).r * {p}_co(q_y, q_v);
        q_o.gb += texture({p}d1, {p}_uv(vec2(q_xcc, (q_bc + q_y + 0.5) * q_cc))).gb * {p}_co(q_y, q_vc);
    }}
    q_o.r *= {p}_al(q_v); q_o.gb *= {p}_al(q_vc);
    float q_s = {p}_qs();
    float q_ql = max(floor(({p}_QL[int(q_v * 8.0 + q_u + 0.5)] * q_s + 50.0) / 100.0), 1.0) / 255.0;
    float q_qc = max(floor(({p}_QC[int(q_vc * 8.0 + q_uc + 0.5)] * q_s + 50.0) / 100.0), 1.0) / 255.0;
    float q_cr = {corrupt};
    if (q_cr > 0.0) {{
        vec3 q_hb = q_hash3(vec3(floor(q_l / 8.0), {seed}));
        if (q_hb.x < q_cr) {{
            vec3 q_hk = q_hash3(vec3(floor(q_l / 8.0) * 1.37 + vec2(q_u, q_v) * 0.113, ({seed}) + 5.0));
            float q_f = (q_u + q_v) < 0.5 ? 1.0 : 0.35 / (1.0 + 0.15 * (q_u + q_v));
            q_o.r += (q_hk.x - 0.5) * 1.6 * q_f * (0.5 + q_hb.y);
            q_o.gb += (q_hk.yz - 0.5) * 1.2 * q_f * (0.3 + q_hb.z);
        }}
    }}
    q_o.r = floor(q_o.r / q_ql + 0.5) * q_ql;
    q_o.gb = floor(q_o.gb / q_qc + 0.5) * q_qc;
    return q_o;
}}""", f"{p}d2", 1.0, [f"{p}d1"])
    # inverse DCT, columns
    g.add(com + f"""
vec4 aurea_main(vec2 uv) {{
    if (!({active})) return vec4(0.0);
    vec2 q_px = {p}_px(uv); float q_cs = {p}_cs(); float q_cc = {p}_cc();
    vec4 q_o = vec4(0.0, 0.0, 0.0, texture({p}d2, uv).a);
    vec2 q_l = floor(q_px / q_cs); float q_y = mod(q_l.y, 8.0); float q_b = q_l.y - q_y; float q_xc = (q_l.x + 0.5) * q_cs;
    vec2 q_m = floor(q_px / q_cc); float q_yc = mod(q_m.y, 8.0); float q_bc = q_m.y - q_yc; float q_xcc = (q_m.x + 0.5) * q_cc;
    for (int q_i = 0; q_i < 8; ++q_i) {{
        float q_v = float(q_i);
        q_o.r += {p}_al(q_v) * texture({p}d2, {p}_uv(vec2(q_xc, (q_b + q_v + 0.5) * q_cs))).r * {p}_co(q_y, q_v);
        q_o.gb += {p}_al(q_v) * texture({p}d2, {p}_uv(vec2(q_xcc, (q_bc + q_v + 0.5) * q_cc))).gb * {p}_co(q_yc, q_v);
    }}
    return q_o;
}}""", f"{p}i1", 1.0, [f"{p}d2"])
    # inverse DCT, rows + back to RGB
    g.add(com + f"""
vec4 aurea_main(vec2 uv) {{
    if (!({active})) return vec4(0.0);
    vec2 q_px = {p}_px(uv); float q_cs = {p}_cs(); float q_cc = {p}_cc();
    vec3 q_o = vec3(0.0);
    vec2 q_l = floor(q_px / q_cs); float q_x = mod(q_l.x, 8.0); float q_b = q_l.x - q_x; float q_yr = (q_l.y + 0.5) * q_cs;
    vec2 q_m = floor(q_px / q_cc); float q_xc = mod(q_m.x, 8.0); float q_bc = q_m.x - q_xc; float q_yrc = (q_m.y + 0.5) * q_cc;
    for (int q_i = 0; q_i < 8; ++q_i) {{
        float q_u = float(q_i);
        q_o.r += {p}_al(q_u) * texture({p}i1, {p}_uv(vec2((q_b + q_u + 0.5) * q_cs, q_yr))).r * {p}_co(q_x, q_u);
        q_o.gb += {p}_al(q_u) * texture({p}i1, {p}_uv(vec2((q_bc + q_u + 0.5) * q_cc, q_yrc))).gb * {p}_co(q_xc, q_u);
    }}
    float q_Y = q_o.r + 0.5;
    vec3 q_c = vec3(q_Y + 1.402 * q_o.b, q_Y - 0.344136 * q_o.g - 0.714136 * q_o.b, q_Y + 1.772 * q_o.g);
    float q_a = texture({p}y, uv).a;
    return vec4(q_tolin(clamp(q_c, 0.0, 1.0)) * q_a, q_a);
}}""", f"{p}i2", 1.0, [f"{p}i1", f"{p}y"])
    return f"{p}i2"
