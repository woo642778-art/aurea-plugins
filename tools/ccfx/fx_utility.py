"""CC Utility (v2): Overbrights, Simple Wire Removal.

Overbrights flags out-of-range values (above 1.0 or below 0.0 in the linear HDR working space) per channel,
luminance or alpha. Simple Wire Removal fills a band along the wire from both of its edges (each edge read as
a short average along the wire so film grain does not streak), blends the band edges by the Slope and can mix
in the mirrored texture from beside the wire; Frame Offset uses the previous result instead.
"""
from lib import F, PT, C, B, E
from cc_common import G, fx

OVER = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    vec4 q_u = aurea_unpremultiply(q_s);
    int q_ch = cc_i(channel);
    bool q_hi; bool q_lo;
    if (q_ch == 0) { q_hi = any(greaterThan(q_u.rgb, vec3(1.0))); q_lo = any(lessThan(q_u.rgb, vec3(0.0))); }
    else if (q_ch == 1) { float q_l = cc_lum(q_u.rgb); q_hi = q_l > 1.0; q_lo = q_l < 0.0; }
    else if (q_ch == 2) { q_hi = q_u.r > 1.0; q_lo = q_u.r < 0.0; }
    else if (q_ch == 3) { q_hi = q_u.g > 1.0; q_lo = q_u.g < 0.0; }
    else if (q_ch == 4) { q_hi = q_u.b > 1.0; q_lo = q_u.b < 0.0; }
    else { q_hi = q_s.a > 1.0; q_lo = q_s.a < 0.0; }
    if (q_hi) return vec4(clipColor.rgb, 1.0);
    if (q_lo) return vec4(vec3(1.0) - clipColor.rgb, 1.0);
    return dimOthers > 0.5 ? vec4(q_s.rgb * 0.25, q_s.a) : q_s;
}
"""

WIRE = r"""
vec4 wr_edge(vec2 q_p, vec2 q_t) {
    // short average along the wire (5 taps over 4 px) so grain does not streak across the fill
    vec4 q_acc = vec4(0.0);
    for (int q_i = -2; q_i <= 2; ++q_i) q_acc += texture(aurea_source, cc_pu(q_p + q_t * float(q_i)));
    return q_acc / 5.0;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    vec2 q_p = cc_lp(uv);
    vec2 q_A = cc_lp(pointA); vec2 q_B = cc_lp(pointB);
    vec2 q_ab = q_B - q_A; float q_L = max(length(q_ab), 1e-3);
    vec2 q_t = q_ab / q_L; vec2 q_n = vec2(-q_t.y, q_t.x);
    float q_sa = dot(q_p - q_A, q_t); float q_d = dot(q_p - q_A, q_n);
    float q_h = max(thickness, 0.5) * 0.5;
    // band mask: half width h, edge blend by Slope, rounded ends
    float q_sc = clamp(q_sa, 0.0, q_L);
    float q_dist = length(vec2(q_sa - q_sc, q_d));
    float q_fe = max(slope * 0.01 * q_h, 0.5 / aurea.layer.z);
    float q_m = 1.0 - smoothstep(q_h - q_fe, q_h + q_fe, q_dist);
    if (q_m <= 0.0) return q_s;
    int q_st = cc_i(removalStyle);
    vec4 q_fill;
    float q_off = q_h + q_fe + 1.0;
    if (q_st == 1) {
        q_fill = texture(aurea_history, uv);
    } else if (q_st == 2) {
        q_fill = texture(aurea_source, cc_pu(q_p + q_n * (q_d >= 0.0 ? 1.0 : -1.0) * q_off * 2.0));
    } else if (q_st == 3) {
        float q_dx = q_off * 2.0 / max(abs(q_n.x), 0.1);
        q_fill = texture(aurea_source, cc_pu(q_p + vec2(q_d * q_n.x >= 0.0 ? q_dx : -q_dx, 0.0)));
    } else {
        vec4 q_e1 = wr_edge(q_p - q_n * (q_d + q_off), q_t);
        vec4 q_e2 = wr_edge(q_p + q_n * (q_off - q_d), q_t);
        float q_w = clamp((q_d + q_off) / (2.0 * q_off), 0.0, 1.0);
        q_fill = mix(q_e1, q_e2, q_w);
    }
    if (mirrorBlend > 0.0 && q_st != 1) {
        // mirrored texture from beside the wire keeps grain and detail in the fill
        float q_sg = q_d >= 0.0 ? 1.0 : -1.0;
        vec2 q_mp = q_p + q_n * q_sg * 2.0 * (q_off - abs(q_d));
        q_fill = mix(q_fill, texture(aurea_source, cc_pu(q_mp)), clamp(mirrorBlend * 0.01, 0.0, 1.0));
    }
    return mix(q_s, q_fill, q_m);
}
"""

EFFECTS = [
    fx("overbrights", "CC Overbrights", "Utility",
       "Shows where the image goes out of range in the linear HDR working space: values above 1.0 in the Clip "
       "Color, values below 0.0 in its complement, per RGB, luminance, one channel or alpha; Dim Others darkens "
       "the rest.",
       [E("channel", "Channel", ["RGB", "Luminance", "Red", "Green", "Blue", "Alpha"]),
        C("clipColor", "Clip Color", "#FF00FF"), B("dimOthers", "Dim Others", False)],
       G().final(OVER)),
    fx("simple-wire-removal", "CC Simple Wire Removal", "Utility",
       "Removes a wire between two points: Fade fills the band from both of its edges (each edge averaged along "
       "the wire), Displace / Displace Horizontal copy the pixels from beside it, Frame Offset uses the previous "
       "result. Slope blends the band edges; Mirror Blend adds the mirrored texture from beside the wire.",
       [PT("pointA", "Point A", (0.45, 0.1)), PT("pointB", "Point B", (0.55, 0.9)),
        E("removalStyle", "Removal Style", ["Fade", "Frame Offset", "Displace", "Displace Horizontal"]),
        F("thickness", "Thickness", 4, 0, 200), F("slope", "Slope", 50, 0, 100), F("mirrorBlend", "Mirror Blend", 0, 0, 100)],
       G().final(WIRE), uses=["history"],
       notes="Frame Offset fills the band from the previous rendered frame of this layer (a static background "
             "behind the wire works best)."),
]
