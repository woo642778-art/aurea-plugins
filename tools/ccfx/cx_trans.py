"""CX Transitions / Wipes (v2): counterparts of the Continuum transitions.

Every transition goes from this layer (A) to an optional Destination layer (B, read at composition size).
Without a destination B is transparent, so each one also works as a transition-out.

What changed from v1: wipe edges are signed distances in layer px with a feather that never drops below one
output pixel (no stair-steps at any size), blur dissolve uses the exact-sigma gaussian stack on both layers,
cross zoom and swish pan use the multi-pass radial / directional blur chains (thousands of effective samples
instead of a few dozen), burnt film is a domain-warped burn front with blackbody embers, char and scorch.
"""
from lib import F, A, PT, C, B, E, LI
from qlib import Graph, gauss_stack, radial_chain, dir_chain

P = "clamp(completion / 100.0, 0.0, 1.0)"

TR = r"""
float tr_p() { return clamp(completion / 100.0, 0.0, 1.0); }
vec4 tr_a(vec2 q_uv) { return texture(aurea_source, q_uv); }
vec4 tr_b(vec2 q_uv) { return destination_connected ? texture(destination, aurea_layer_uv(q_uv)) : vec4(0.0); }
vec2 tr_px(vec2 uv) { return aurea_layer_uv(uv) * aurea.layer.xy; }
float tr_fp() { return 1.0 / max(aurea.layer.z, 1e-4); }
// Amount of B for a signed distance in layer px (negative = B side), feather never under one pixel.
float tr_mask(float q_d, float q_f) { float q_w = max(q_f, tr_fp()); return 1.0 - smoothstep(-0.5 * q_w, 0.5 * q_w, q_d); }
// Anti-aliased band of width q_bw px centred on the edge.
float tr_band(float q_d, float q_bw) {
    if (q_bw <= 0.0) return 0.0;
    float q_a = tr_fp(); float q_h = 0.5 * q_bw; float q_x = abs(q_d);
    return clamp((min(q_x + 0.5 * q_a, q_h) - max(q_x - 0.5 * q_a, -q_h)) / q_a, 0.0, 1.0);
}
"""
BORDER = r"""
vec4 tr_border(vec4 q_c, float q_k) { return mix(q_c, vec4(borderColor.rgb, 1.0) * borderColor.a, clamp(q_k, 0.0, 1.0)); }
"""


def common(extra, border=False):
    p = [F("completion", "Transition Completion", 0, 0, 100), LI("destination", "Destination Layer")] + extra
    if border:
        p += [F("borderWidth", "Border Width (px)", 0, 0, 400), C("borderColor", "Border Color", "#FFFFFF")]
    return p


def fx(slug, name, orig, desc, params, passes, margin=0):
    d = dict(slug=slug, name=name, orig=orig, cat="Transitions", desc=desc, params=params, passes=passes)
    if margin:
        d["margin"] = margin
    return d


def single(body, border=False):
    return Graph().final(TR + (BORDER if border else "") + body)


# ---------------------------------------------------------------- Flash
FLASH = r"""
vec4 aurea_main(vec2 uv) {
    float q_p = tr_p();
    float q_w = max(flashDuration, 0.02);
    float q_f = exp(-pow((q_p - 0.5) / (0.28 * q_w), 2.0));
    float q_h = 0.5 * crossWidth * q_w + 1e-3;
    vec4 q_c = mix(tr_a(uv), tr_b(uv), smoothstep(0.5 - q_h, 0.5 + q_h, q_p));
    vec4 q_u = aurea_unpremultiply(q_c);
    // over-exposure in stops, then the flash colour takes over at the peak
    vec3 q_rgb = q_u.rgb * exp2(q_f * exposureBoost);
    float q_k = clamp(q_f * flashIntensity, 0.0, 1.0);
    vec3 q_fc = flashColor.rgb * max(flashIntensity, 1.0);
    q_rgb = mix(q_rgb, q_fc, q_k * q_k);
    float q_al = fillFrame > 0.5 ? max(q_u.a, q_k) : q_u.a;
    if (q_u.a < 1e-4) q_rgb = q_fc;
    return vec4(q_rgb * q_al, q_al);
}
"""


def flash():
    return fx("flash", "CX Flash", "BCC Flash",
              "Photographic flash: A is over-exposed in stops into a coloured flash and B settles out of it, with a "
              "bell-shaped flash envelope and a crossfade hidden at the peak; can fill transparent areas.",
              common([C("flashColor", "Flash Color", "#FFFFFF"), F("flashIntensity", "Flash Intensity", 1.0, 0, 4),
                      F("exposureBoost", "Exposure Boost (stops)", 3.0, 0, 10),
                      F("flashDuration", "Flash Duration", 0.5, 0.02, 1),
                      F("crossWidth", "Crossfade Width", 0.3, 0, 1), B("fillFrame", "Fill Transparent Areas", True)]),
              single(FLASH))


# ---------------------------------------------------------------- Glitch
GLITCH = r"""
vec4 gt_get(vec2 q_uv, float q_sw, float q_ca) {
    vec2 q_o = aurea_px_to_uv(vec2(q_ca, 0.0));
    vec4 q_a0 = tr_a(q_uv + q_o); vec4 q_a1 = tr_a(q_uv); vec4 q_a2 = tr_a(q_uv - q_o);
    vec4 q_b0 = tr_b(q_uv + q_o); vec4 q_b1 = tr_b(q_uv); vec4 q_b2 = tr_b(q_uv - q_o);
    vec4 q_a = vec4(q_a0.r, q_a1.g, q_a2.b, max(q_a1.a, max(q_a0.a, q_a2.a)));
    vec4 q_b = vec4(q_b0.r, q_b1.g, q_b2.b, max(q_b1.a, max(q_b0.a, q_b2.a)));
    return mix(q_a, q_b, q_sw);
}
vec4 aurea_main(vec2 uv) {
    float q_p = tr_p();
    float q_k = pow(max(sin(q_p * 3.14159265), 0.0), 0.7) * intensity;
    vec2 q_px = tr_px(uv);
    float q_t = floor(aurea.time.x * max(glitchRate, 0.1));
    float q_sd = floor(randomSeed) * 31.0;
    float q_bs = max(blockSize, 2.0);
    vec3 q_h1 = q_hash3(vec3(floor(q_px / (vec2(4.0, 1.0) * q_bs)), q_t + q_sd));
    vec3 q_h2 = q_hash3(vec3(floor(q_px / q_bs), q_t + q_sd + 7.0));
    float q_on1 = step(1.0 - 0.35 * q_k, q_h1.x);
    float q_on2 = step(1.0 - 0.25 * q_k, q_h2.x);
    vec2 q_off = vec2((q_h1.y - 0.5) * displacement * q_on1 + (q_h2.y - 0.5) * displacement * 0.3 * q_on2,
                      (q_h2.z - 0.5) * displacement * 0.08 * q_on2) * min(q_k, 2.0);
    // whole rows tear sideways
    vec3 q_hr = q_hash3(vec3(floor(q_px.y / max(q_bs * 0.5, 1.0)), q_t, q_sd + 3.0));
    q_off.x += step(1.0 - 0.15 * q_k, q_hr.x) * (q_hr.y - 0.5) * displacement * 1.5 * min(q_k, 2.0);
    // each block switches from A to B at its own moment
    float q_sw = step(0.5 + (q_h2.z - 0.5) * 0.6, q_p);
    vec4 q_c = gt_get(uv - aurea_px_to_uv(q_off), q_sw, rgbSplit * q_k * (0.4 + q_on1 + q_on2));
    vec4 q_u = aurea_unpremultiply(q_c);
    vec3 q_s = q_tosrgb(min(q_u.rgb, vec3(1.0)));
    // bit-crushed and inverted blocks
    float q_lv = mix(256.0, 5.0, q_on2 * clamp(q_k, 0.0, 1.0));
    q_s = floor(q_s * q_lv + 0.5) / q_lv;
    if (q_h1.z > 1.0 - 0.04 * q_k) q_s = 1.0 - q_s;
    // scanlines and noise rows
    float q_sl = 0.5 + 0.5 * cos(6.2831853 * q_px.y / 3.0);
    q_s *= 1.0 - scanlines * 0.35 * clamp(q_k, 0.0, 1.0) * (1.0 - q_sl) * smoothstep(1.2, 2.6, 3.0 * aurea.layer.z);
    vec3 q_hn = q_hash3(vec3(floor(q_px.y * aurea.layer.z), q_t * 3.0 + 1.0, q_sd));
    if (q_hn.x > 1.0 - 0.02 * q_k) q_s = vec3(q_hash3(vec3(floor(q_px * aurea.layer.z), q_t + q_sd)).x);
    return vec4(q_tolin(clamp(q_s, 0.0, 1.0)) * q_u.a, q_u.a);
}
"""


def glitch_transition():
    return fx("glitch-transition", "CX Glitch Transition", "BCC Glitch Transition",
              "Digital glitch transition: displaced macroblocks at two sizes, row tearing, per-block switch from A "
              "to B, RGB split, bit-crushed and inverted blocks, scanlines and noise rows, peaking mid-way.",
              common([F("intensity", "Intensity", 1.0, 0, 3), F("blockSize", "Block Size (px)", 24, 2, 400),
                      F("displacement", "Displacement (px)", 120, 0, 2000), F("rgbSplit", "RGB Split (px)", 10, 0, 300),
                      F("scanlines", "Scanlines", 0.4, 0, 1), F("glitchRate", "Glitch Rate (per s)", 12, 0.1, 60),
                      F("randomSeed", "Random Seed", 0, 0, 1000)]),
              single(GLITCH), margin=64)


# ---------------------------------------------------------------- Burnt Film
BURN = r"""
vec3 bf_heat(float q_h) {
    // blackbody-like ramp: dark red -> orange -> yellow-white
    vec3 q_c = mix(vec3(0.5, 0.04, 0.0), vec3(1.0, 0.35, 0.03), smoothstep(0.0, 0.5, q_h));
    q_c = mix(q_c, vec3(1.0, 0.85, 0.55), smoothstep(0.55, 1.0, q_h));
    return q_c * (0.3 + 3.5 * q_h * q_h);
}
vec4 aurea_main(vec2 uv) {
    float q_p = tr_p();
    vec2 q_px = tr_px(uv);
    vec2 q_o = aurea_layer_uv(burnOrigin) * aurea.layer.xy;
    float q_sc = max(burnScale, 1.0);
    vec3 q_q = vec3(q_px / q_sc, floor(randomSeed) * 7.0 + 0.5);
    vec2 q_w = vec2(q_fbm(q_q + vec3(5.2, 1.3, 0.0), 4, 0.5, 2.0), q_fbm(q_q + vec3(1.7, 9.2, 0.0), 4, 0.5, 2.0));
    float q_n = q_fbm(q_q + vec3(q_w * 1.6, 0.0), 6, 0.5, 2.0) * 0.5 + 0.5;
    float q_dist = length(q_px - q_o) / length(aurea.layer.xy);
    float q_f = mix(q_n, q_dist * 1.2, originWeight);
    float q_th = mix(-0.12, 1.25, q_p);
    // distance to the burn front in layer px: a smooth estimate from the typical gradient drives the ember,
    // char and scorch bands (no per-quad noise); the exact per-pixel one only anti-aliases the hole edge
    float q_g0 = (1.0 - originWeight) * 0.9 / q_sc + originWeight * 1.2 / length(aurea.layer.xy);
    float q_e = (q_f - q_th) / max(q_g0, 1e-7);
    float q_ea = (q_f - q_th) / max(fwidth(q_f), 1e-7) * tr_fp();
    float q_ew = max(edgeWidth, 0.2);
    float q_mb = tr_mask(q_ea, 1.0);
    vec4 q_a = tr_a(uv);
    vec4 q_u = aurea_unpremultiply(q_a);
    // scorch ahead of the front, then a charred band
    float q_sc2 = exp(-max(q_e, 0.0) / (q_ew * 14.0));
    vec3 q_rgb = q_u.rgb * mix(vec3(1.0), vec3(0.55, 0.32, 0.15), q_sc2 * 0.8);
    float q_ch = 1.0 - smoothstep(q_ew * 1.0, q_ew * 4.0, q_e);
    q_rgb = mix(q_rgb, charColor.rgb * 0.6, q_ch * 0.92);
    // glowing ember edge, with sparks in the char
    float q_hot = exp(-max(q_e, 0.0) / q_ew) * (1.0 - q_mb);
    float q_sp = smoothstep(0.72, 0.9, q_noise01(vec3(q_px / max(q_ew * 1.5, 1.0), aurea.time.x * 3.0))) * q_ch;
    vec3 q_tc = burnColor.rgb / max(max(burnColor.r, max(burnColor.g, burnColor.b)), 1e-3);
    vec3 q_em = bf_heat(clamp(q_hot, 0.0, 1.0)) * q_tc * glowIntensity * (q_hot + q_sp * 0.6);
    vec4 q_ac = vec4(q_rgb * q_u.a, q_u.a);
    vec4 q_c = mix(q_ac, tr_b(uv), q_mb);
    q_c.rgb += q_em * max(q_u.a, 0.0) * (1.0 - q_mb * 0.7);
    return q_c;
}
"""


def burnt_film():
    return fx("burnt-film", "CX Burnt Film", "BCC Burnt Film",
              "Film burn-through: a domain-warped fractal burn front (optionally weighted from an origin) "
              "measured in layer px, with blackbody embers on the edge, sparks in a charred band, and browned "
              "scorch ahead of it, revealing B through clean anti-aliased holes.",
              common([PT("burnOrigin", "Burn Origin", (0.5, 0.5)), F("originWeight", "Origin Weight", 0.5, 0, 1),
                      F("burnScale", "Burn Scale (px)", 260, 5, 4000), F("edgeWidth", "Edge Width (px)", 8, 0.2, 200),
                      C("burnColor", "Burn Color", "#FF8A2A"), C("charColor", "Char Color", "#2E1D10"),
                      F("glowIntensity", "Glow Intensity", 1.0, 0, 6), F("randomSeed", "Random Seed", 0, 0, 1000)]),
              single(BURN), margin=16)


# ---------------------------------------------------------------- Blur Dissolve
def blur_dissolve():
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
    return mix(ba_blur(uv), bb_blur(uv), smoothstep(0.5 - q_h, 0.5 + q_h, q_p));
}
"""
    return fx("blur-dissolve", "CX Blur Dissolve", "BCC Blur Dissolve",
              "A blurs out while B comes into focus, each with the exact-sigma gaussian stack (any radius, no "
              "steps), crossfaded mid-way; edges can repeat so full-frame layers do not darken at the border.",
              common([F("maxBlur", "Max Blur (px)", 40, 0, 800), F("dissolveWidth", "Dissolve Width", 0.6, 0, 1),
                      B("repeatEdges", "Repeat Edges", True)]),
              g.final(final, ia + ib), margin=128)


# ---------------------------------------------------------------- Film Dissolve
FILM_DISSOLVE = r"""
vec4 aurea_main(vec2 uv) {
    float q_p = tr_p();
    vec4 q_a = max(tr_a(uv), vec4(0.0)); vec4 q_b = max(tr_b(uv), vec4(0.0));
    // exposures add on the negative: mix in a power domain where bright areas of B print through first
    float q_k = 1.0 + filmResponse * 1.5;
    vec3 q_c = pow(mix(pow(q_a.rgb, vec3(q_k)), pow(q_b.rgb, vec3(q_k)), q_p), vec3(1.0 / q_k));
    float q_al = mix(q_a.a, q_b.a, q_p);
    q_c *= exp2(midBrightness * sin(q_p * 3.14159265));
    return vec4(q_c, q_al);
}
"""


def film_dissolve():
    return fx("film-dissolve", "CX Film Dissolve", "BCC Film Dissolve",
              "Optical-printer dissolve: the two exposures are mixed in a power domain (film response) so the "
              "highlights of B print through first and A's shadows hold, with an optional mid-point exposure bump.",
              common([F("filmResponse", "Film Response", 0.6, 0, 1),
                      F("midBrightness", "Mid Brightness (stops)", 0.0, -2, 2)]),
              single(FILM_DISSOLVE))


# ---------------------------------------------------------------- Cross Zoom
def cross_zoom():
    g = Graph()
    za = f"exp2(zoomAmount * q_ease5(clamp({P} * 2.0, 0.0, 1.0)))"
    zb = f"exp2(zoomAmount * (1.0 - q_ease5(clamp({P} * 2.0 - 1.0, 0.0, 1.0))))"
    g.add(TR + f"""
vec4 aurea_main(vec2 uv) {{
    vec2 q_c = aurea_layer_uv(center); vec2 q_lp = aurea_layer_uv(uv);
    return tr_a(aurea_uv_from_layer(q_c + (q_lp - q_c) / {za}));
}}""", "cza", 1.0)
    g.add(TR + f"""
vec4 aurea_main(vec2 uv) {{
    vec2 q_c = aurea_layer_uv(center); vec2 q_lp = aurea_layer_uv(uv);
    return tr_b(aurea_uv_from_layer(q_c + (q_lp - q_c) / {zb}));
}}""", "czb", 1.0)
    ba = f"(blurStrength * 0.6 * smoothstep(0.0, 0.5, {P}) * step({P}, 0.52))"
    bb = f"(blurStrength * 0.6 * (1.0 - smoothstep(0.5, 1.0, {P})) * step(0.48, {P}))"
    ra = radial_chain(g, "rza", "cza", "center", ba, "zoom", scale=1.0, active=f"{ba} > 0.002", centered=True)
    rb = radial_chain(g, "rzb", "czb", "center", bb, "zoom", scale=1.0, active=f"{bb} > 0.002", centered=True)
    final = TR + f"""
vec4 aurea_main(vec2 uv) {{
    float q_p = tr_p();
    vec4 q_c = mix(texture({ra}, uv), texture({rb}, uv), smoothstep(0.48, 0.52, q_p));
    float q_f = flashAmount * exp(-pow((q_p - 0.5) / 0.07, 2.0));
    q_c.rgb *= exp2(q_f * 2.0);
    return q_c;
}}
"""
    return fx("cross-zoom", "CX Cross Zoom", "BCC Cross Zoom",
              "Zooms into A (exponential zoom, eased) with a growing radial zoom blur, cuts on a flash and lands "
              "on B as it zooms back out; the blur is the 3-pass radial chain (4096 effective samples, no rings).",
              common([PT("center", "Center", (0.5, 0.5)), F("zoomAmount", "Zoom (stops)", 2.0, 0, 8),
                      F("blurStrength", "Blur Strength", 0.8, 0, 1.6), F("flashAmount", "Flash", 0.4, 0, 3)]),
              g.final(final, [ra, rb]))


# ---------------------------------------------------------------- Swish Pan
def swish_pan():
    g = Graph()
    d = "vec2(sin(swishDirection), -cos(swishDirection))"
    ext = "(abs(sin(swishDirection)) * aurea.layer.x + abs(cos(swishDirection)) * aurea.layer.y)"
    g.add(TR + f"""
vec4 aurea_main(vec2 uv) {{
    float q_p = tr_p();
    float q_e = mix(q_p, q_ease5(q_p), easing);
    vec2 q_d = {d};
    float q_tot = {ext} * (1.0 + gap);
    vec2 q_oa = q_d * q_e * q_tot;
    vec2 q_ob = q_oa - q_d * q_tot;
    return tr_a(uv - aurea_px_to_uv(q_oa)) + tr_b(uv - aurea_px_to_uv(q_ob));
}}""", "sw", 1.0)
    ln = (f"(blurAmount * 0.35 * {ext} * (1.0 + gap) * mix(1.0, 30.0 * {P} * {P} * (1.0 - {P}) * (1.0 - {P}), easing))")
    out = dir_chain(g, "swb", "sw", d, ln, scale=1.0, centered=True)
    return fx("swish-pan", "CX Swish Pan", "BCC Swish Pan",
              "Whip pan: A slides out and B slides in along any direction (eased), with a motion blur whose length "
              "follows the speed, from the 4-pass directional chain (4096 effective samples, smooth at any length).",
              common([A("swishDirection", "Direction", 90), F("blurAmount", "Blur Amount", 0.8, 0, 3),
                      F("easing", "Easing", 1.0, 0, 1), F("gap", "Gap", 0.0, 0, 1)]),
              g.final(f"vec4 aurea_main(vec2 uv) {{ return texture({out}, uv); }}", [out]))


# ---------------------------------------------------------------- Wipes
LINEAR_WIPE = r"""
vec4 aurea_main(vec2 uv) {
    float q_p = tr_p();
    vec2 q_px = tr_px(uv);
    vec2 q_d = vec2(sin(wipeAngle), -cos(wipeAngle));
    vec2 q_l = aurea.layer.xy;
    float q_s0 = min(min(dot(vec2(0.0), q_d), dot(vec2(q_l.x, 0.0), q_d)), min(dot(vec2(0.0, q_l.y), q_d), dot(q_l, q_d)));
    float q_s1 = max(max(dot(vec2(0.0), q_d), dot(vec2(q_l.x, 0.0), q_d)), max(dot(vec2(0.0, q_l.y), q_d), dot(q_l, q_d)));
    float q_pad = 0.5 * max(feather, tr_fp()) + 0.5 * borderWidth + 1.0;
    float q_e = mix(q_s0 - q_pad, q_s1 + q_pad, q_p);
    float q_dd = dot(q_px, q_d) - q_e;
    vec4 q_c = mix(tr_a(uv), tr_b(uv), tr_mask(q_dd, feather));
    return tr_border(q_c, tr_band(q_dd, borderWidth));
}
"""
RADIAL_WIPE = r"""
vec4 aurea_main(vec2 uv) {
    float q_p = tr_p();
    vec2 q_v = tr_px(uv) - aurea_layer_uv(center) * aurea.layer.xy;
    float q_r = length(q_v);
    float q_th = atan(q_v.x, -q_v.y);
    float q_ph = q_p * 6.2831853;
    int q_m = int(wipeDirection + 0.5);
    float q_ctr = startAngle + (q_m == 0 ? 0.5 * q_ph : (q_m == 1 ? -0.5 * q_ph : 0.0));
    float q_rel = mod(q_th - q_ctr + 3.14159265, 6.2831853) - 3.14159265;
    float q_dl = abs(q_rel) - 0.5 * q_ph;
    float q_dd = q_r * sin(clamp(q_dl, -1.5707963, 1.5707963));
    if (q_p >= 0.9999) q_dd = -1e4;
    if (q_p <= 0.0001) q_dd = 1e4;
    vec4 q_c = mix(tr_a(uv), tr_b(uv), tr_mask(q_dd, feather));
    return tr_border(q_c, tr_band(q_dd, borderWidth) * step(0.0001, q_p) * step(q_p, 0.9999));
}
"""
RECT_WIPE = r"""
float rw_sd(vec2 q_q, vec2 q_h, float q_rr) {
    vec2 q_d = abs(q_q) - q_h + q_rr;
    return length(max(q_d, 0.0)) + min(max(q_d.x, q_d.y), 0.0) - q_rr;
}
vec4 aurea_main(vec2 uv) {
    float q_p = invertWipe > 0.5 ? 1.0 - tr_p() : tr_p();
    vec2 q_v = tr_px(uv) - aurea_layer_uv(center) * aurea.layer.xy;
    float q_cs = cos(rotation); float q_sn = sin(rotation);
    vec2 q_q = vec2(q_cs * q_v.x + q_sn * q_v.y, -q_sn * q_v.x + q_cs * q_v.y);
    vec2 q_asp = vec2(max(aspect, 0.01), 1.0);
    // size that covers the farthest layer corner (rounded corners need a little more)
    vec2 q_c0 = aurea_layer_uv(center) * aurea.layer.xy;
    float q_need = 0.0;
    for (int q_i = 0; q_i < 4; ++q_i) {
        vec2 q_k = vec2(float(q_i - 2 * (q_i / 2)), float(q_i / 2)) * aurea.layer.xy - q_c0;
        vec2 q_kr = vec2(q_cs * q_k.x + q_sn * q_k.y, -q_sn * q_k.x + q_cs * q_k.y);
        q_need = max(q_need, max(abs(q_kr.x) / q_asp.x, abs(q_kr.y)));
    }
    float q_pad = 0.5 * max(feather, tr_fp()) + 0.5 * borderWidth + 1.0;
    float q_t = q_p * (q_need * (1.0 + roundness * 0.42) + q_pad);
    float q_rr = roundness * q_t * min(q_asp.x, 1.0);
    float q_dd = rw_sd(q_q, q_t * q_asp, q_rr);
    float q_m = tr_mask(q_dd, feather);
    if (invertWipe > 0.5) q_m = 1.0 - q_m;
    if (tr_p() <= 0.0001) q_m = 0.0;
    vec4 q_c = mix(tr_a(uv), tr_b(uv), q_m);
    return tr_border(q_c, tr_band(q_dd, borderWidth) * step(0.0001, tr_p()) * step(tr_p(), 0.9999));
}
"""


def linear_wipe():
    return fx("linear-wipe", "CX Linear Wipe", "BCC Linear Wipe",
              "Straight wipe at any angle: a signed distance in layer px that travels exactly across the layer, "
              "feather down to one pixel (always anti-aliased) and an anti-aliased coloured border.",
              common([A("wipeAngle", "Wipe Angle", 90), F("feather", "Feather (px)", 20, 0, 4000)], border=True),
              single(LINEAR_WIPE, True))


def radial_wipe():
    return fx("radial-wipe", "CX Radial Wipe", "BCC Radial Wipe",
              "Clock wipe around a center (clockwise, counter-clockwise or both ways from the start angle), with "
              "the edge distance measured perpendicular to the sweep line in px, feather and border.",
              common([PT("center", "Center", (0.5, 0.5)), A("startAngle", "Start Angle", 0),
                      E("wipeDirection", "Direction", ["Clockwise", "Counter-clockwise", "Both"]),
                      F("feather", "Feather (px)", 10, 0, 2000)], border=True),
              single(RADIAL_WIPE, True))


def rectangular_wipe():
    return fx("rectangular-wipe", "CX Rectangular Wipe", "BCC Rectangular Wipe",
              "Box iris from a center: rounded-box signed distance in px with aspect, roundness and rotation, sized "
              "to reach the farthest corner exactly, feather, border and invert (closing iris).",
              common([PT("center", "Center", (0.5, 0.5)), F("aspect", "Aspect", 1.778, 0.05, 20),
                      F("roundness", "Roundness", 0.0, 0, 1), A("rotation", "Rotation", 0),
                      F("feather", "Feather (px)", 10, 0, 2000), B("invertWipe", "Invert (close in)", False)],
                     border=True),
              single(RECT_WIPE, True))


# ---------------------------------------------------------------- Pixel Dissolve
PIXEL_DISSOLVE = r"""
vec4 aurea_main(vec2 uv) {
    float q_p = tr_p();
    vec2 q_px = tr_px(uv);
    float q_bs = max(blockSize, 1.0);
    vec2 q_cell = floor(q_px / q_bs);
    vec3 q_h = q_hash3(vec3(q_cell, floor(randomSeed) * 13.0 + 1.0));
    vec2 q_cc = (q_cell + 0.5) * q_bs / aurea.layer.xy;
    int q_m = int(pattern + 0.5);
    float q_v = q_h.x;
    if (q_m == 1) q_v = clamp(q_cc.x * 0.85 + q_h.x * 0.15, 0.0, 1.0);
    else if (q_m == 2) q_v = clamp(length((q_cc - 0.5) * vec2(aurea.layer.x / aurea.layer.y, 1.0)) / 1.02 * 0.85 + q_h.x * 0.15, 0.0, 1.0);
    else if (q_m == 3) q_v = clamp((q_cc.x + q_cc.y) * 0.5 * 0.85 + q_h.x * 0.15, 0.0, 1.0);
    float q_s = softness * 0.5;
    float q_m2 = smoothstep(q_v - q_s - 1e-4, q_v + q_s + 1e-4, q_p * (1.0 + 2.0 * q_s) - q_s);
    return mix(tr_a(uv), tr_b(uv), q_m2);
}
"""


def pixel_dissolve():
    return fx("pixel-dissolve", "CX Pixel Dissolve", "BCC Pixel Dissolve",
              "Blocks switch from A to B in random, left-to-right, radial or diagonal order (with a random spread), "
              "hard or softly fading per block; block size in layer px.",
              common([F("blockSize", "Block Size (px)", 12, 1, 800),
                      E("pattern", "Pattern", ["Random", "Left to Right", "Radial", "Diagonal"]),
                      F("softness", "Softness", 0.05, 0, 1), F("randomSeed", "Random Seed", 0, 0, 1000)]),
              single(PIXEL_DISSOLVE))


EFFECTS = [flash(), glitch_transition(), burnt_film(), blur_dissolve(), film_dissolve(), cross_zoom(), swish_pan(),
           linear_wipe(), radial_wipe(), rectangular_wipe(), pixel_dissolve()]
