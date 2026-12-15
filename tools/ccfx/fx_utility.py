"""CC Utility (v3: AE parameter parity): Overbrights, Simple Wire Removal.

Overbrights finds values above 1.0 in the linear HDR working space by RGB channel, lightness or luminance, shown
solid (the overbright channels in red, green and blue against black) or clipped (marked in the Clip Color over
the image). Simple Wire Removal clears the band between Point A and Point B (Fade: the layers below show
through), fills it from the previous frame (Frame Offset) or from beside the wire (Displace, Displace
Horizontal, with the Mirror Blend between the displaced and the mirrored copy); Slope sets how abrupt the band
edge is.
"""
from lib import F, I, PT, C, E, vis
from cc_common import G, fx

OVER = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    vec4 q_u = aurea_unpremultiply(q_s);
    int q_ch = cc_i(channels);
    int q_k = q_ch % 3;
    vec3 q_over = vec3(greaterThan(q_u.rgb, vec3(1.0)));
    float q_v = q_k == 0 ? max(max(q_u.r, q_u.g), q_u.b)
              : (q_k == 1 ? 0.5 * (max(max(q_u.r, q_u.g), q_u.b) + min(min(q_u.r, q_u.g), q_u.b)) : cc_lum(q_u.rgb));
    bool q_hit = q_v > 1.0;
    if (q_ch < 3) {
        // Solid: only the overbright values, coloured by the RGB channels that are over, against black
        vec3 q_c = q_hit ? q_over : vec3(0.0);
        return vec4(q_c, 1.0);
    }
    // Clip: the image with the overbright pixels marked in the Clip Color
    return q_hit ? vec4(clipColor.rgb * max(q_s.a, 1e-3), max(q_s.a, 1e-3)) : q_s;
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
    // band mask: half width h, rounded ends; a low Slope gives a gradual edge, a high Slope an abrupt one
    float q_sc = clamp(q_sa, 0.0, q_L);
    float q_dist = length(vec2(q_sa - q_sc, q_d));
    float q_fe = max((1.0 - clamp(slope * 0.01, 0.0, 1.0)) * q_h, 0.5 / aurea.layer.z);
    float q_m = 1.0 - smoothstep(q_h - q_fe, q_h + q_fe, q_dist);
    if (q_m <= 0.0) return q_s;
    int q_st = cc_i(removalStyle);
    // Fade clears the path: the layers below show through
    if (q_st == 0) return q_s * (1.0 - q_m);
    float q_off = q_h + q_fe + 1.0;
    float q_sg = q_d >= 0.0 ? 1.0 : -1.0;
    // Displace: interpolated from both sides of the band (each side averaged along the wire)
    vec4 q_e1 = wr_edge(q_p - q_n * (q_d + q_off), q_t);
    vec4 q_e2 = wr_edge(q_p + q_n * (q_off - q_d), q_t);
    vec4 q_fill = mix(q_e1, q_e2, clamp((q_d + q_off) / (2.0 * q_off), 0.0, 1.0));
    if (q_st == 3) {
        // Displace Horizontal: the same, sampled along the layer's horizontal only
        float q_dx = q_off / max(abs(q_n.x), 0.1);
        float q_xd = q_d / max(abs(q_n.x), 0.1) * sign(q_n.x + 1e-6);
        vec4 q_l = wr_edge(q_p - vec2(q_xd + q_dx, 0.0), q_t);
        vec4 q_r = wr_edge(q_p + vec2(q_dx - q_xd, 0.0), q_t);
        q_fill = mix(q_l, q_r, clamp((q_xd + q_dx) / (2.0 * q_dx), 0.0, 1.0));
    }
    if (q_st >= 2) {
        // Mirror Blend: the mirrored texture from beside the wire keeps grain and detail in the fill
        vec2 q_mp = q_st == 3 ? q_p + vec2(sign(q_n.x + 1e-6) * q_sg * 2.0 * (q_off - abs(q_d)) / max(abs(q_n.x), 0.1), 0.0)
                              : q_p + q_n * q_sg * 2.0 * (q_off - abs(q_d));
        q_fill = mix(q_fill, texture(aurea_source, cc_pu(q_mp)), clamp(mirrorBlend * 0.01, 0.0, 1.0));
    } else {
        // Frame Offset: the previous frame (falls back to Displace where it holds nothing yet)
        vec4 q_hst = texture(aurea_history, uv);
        q_fill = q_hst.a > 0.0 ? q_hst : q_fill;
    }
    return mix(q_s, q_fill, q_m);
}
"""

EFFECTS = [
    fx("overbrights", "CC Overbrights", "Utility",
       "Finds overbright values (above 1.0 in the linear HDR working space) by RGB channel, lightness or luminance. "
       "Solid options show only the overbright values against black, coloured by the RGB channels that are over; "
       "Clip options mark them in the Clip Color over the image.",
       [E("channels", "Channels", ["RGB Solid", "Lightness Solid", "Luminance Solid", "RGB Clip", "Lightness Clip",
                                   "Luminance Clip"], 3),
        C("clipColor", "Clip Color", "#FF00FF")],
       G().final(OVER),
       presets=[{"id": "solid", "name": "RGB Solid", "set": {"channels": 0}},
                {"id": "luma-clip", "name": "Luminance Clip", "set": {"channels": 5, "clipColor": "#00FFFF"}}],
       notes="Clip Color is used by the Clip options only."),
    fx("simple-wire-removal", "CC Simple Wire Removal", "Utility",
       "Removes a wire between Point A and Point B: Fade clears the path so the layers below show through, Frame "
       "Offset fills it from the previous frame, Displace interpolates it from both sides (each side averaged "
       "along the wire) and Displace Horizontal samples along the horizontal only; Mirror Blend mixes in the "
       "mirrored texture from beside the wire. Slope sets how abrupt the band edge is.",
       [PT("pointA", "Point A", (0.45, 0.1)), PT("pointB", "Point B", (0.55, 0.9)),
        E("removalStyle", "Removal Style", ["Fade", "Frame Offset", "Displace", "Displace Horizontal"], 2),
        F("thickness", "Thickness", 4, 0, 200), F("slope", "Slope", 50, 0, 100),
        F("mirrorBlend", "Mirror Blend", 25, 0, 100),
        vis(I("frameOffset", "Frame Offset", -1, -10, 10), "removalStyle", 1)],
       G().final(WIRE), uses=["history"],
       presets=[{"id": "thin", "name": "Thin Wire", "set": {"thickness": 3, "slope": 70}},
                {"id": "rig", "name": "Rig Removal", "set": {"thickness": 24, "slope": 30, "mirrorBlend": 40}}],
       notes="Frame Offset fills the band from the previous rendered frame of this layer (AUREA keeps only that "
             "frame, so every Frame Offset value uses it; it works best when the wire moves). Mirror Blend is used "
             "by the two Displace styles only."),
]
