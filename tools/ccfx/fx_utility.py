from lib import F, I, A, PT, C, B, E, LI

OVERBRIGHTS = r"""
vec4 aurea_main(vec2 uv) {
    vec4 base = cc_tex(uv);
    vec4 s = aurea_unpremultiply(base);
    int ch = cc_i(channel);
    float v;
    float lo;
    if (ch == 0) { v = max(max(s.r, s.g), s.b); lo = min(min(s.r, s.g), s.b); }
    else if (ch == 1) { v = aurea_luma(s.rgb); lo = v; }
    else if (ch == 2) { v = s.r; lo = v; }
    else if (ch == 3) { v = s.g; lo = v; }
    else if (ch == 4) { v = s.b; lo = v; }
    else { v = base.a; lo = v; }
    if (v > 1.0 + 1e-4) return vec4(clipColor.rgb * max(base.a, 1.0), 1.0);
    if (lo < -1e-4) return vec4((vec3(1.0) - clipColor.rgb), 1.0);
    if (dimOthers > 0.5) return vec4(base.rgb * 0.35, base.a);
    return base;
}
"""

WIRE_REMOVAL = r"""
vec4 aurea_main(vec2 uv) {
    vec2 P = cc_px(uv);
    vec2 A0 = cc_px(pointA);
    vec2 B0 = cc_px(pointB);
    vec2 ax = B0 - A0;
    float L = max(length(ax), 1.0);
    vec2 a = ax / L;
    vec2 n = vec2(-a.y, a.x);
    float t = dot(P - A0, a);
    float s = dot(P - A0, n);
    float th = max(thickness, 0.5);
    float soft = th * slope / 100.0 + 0.5;
    float mask = smoothstep(th + soft, th, abs(s)) * smoothstep(-soft, 0.0, t) * smoothstep(L + soft, L, t);
    vec4 base = cc_tex(uv);
    if (mask <= 0.0) return base;
    vec2 base0 = P - n * s;
    float gap = th + 2.0;
    vec4 left = cc_tex(cc_uv(base0 - n * gap));
    vec4 right = cc_tex(cc_uv(base0 + n * gap));
    int st = cc_i(removalStyle);
    vec4 rep;
    if (st == 0) rep = mix(left, right, clamp((s / gap) * 0.5 + 0.5, 0.0, 1.0));
    else if (st == 1) rep = texture(aurea_history, uv);
    else if (st == 2) rep = cc_tex(cc_uv(P + n * (s < 0.0 ? -2.0 * gap : 2.0 * gap)));
    else rep = cc_tex(cc_uv(P + vec2((s < 0.0 ? -2.0 : 2.0) * gap, 0.0)));
    vec4 mir = cc_tex(cc_uv(P - 2.0 * n * s + n * sign(s) * gap * 2.0));
    rep = mix(rep, mir, mirrorBlend / 100.0);
    return mix(base, rep, mask);
}
"""

EFFECTS = [
    dict(slug="overbrights", name="CC Overbrights", cat="Utility",
         desc="Shows pixels outside the 0-1 range (HDR overbrights) in a clip colour.",
         params=[E("channel", "Channel", ["RGB", "Luminance", "Red", "Green", "Blue", "Alpha"]),
                 C("clipColor", "Clip Color", "#FF00FF"), B("dimOthers", "Dim In-Range Pixels", False)],
         frag=OVERBRIGHTS),
    dict(slug="simple-wire-removal", name="CC Simple Wire Removal", cat="Keying", uses=["history"],
         desc="Removes a thin wire between two points by filling from the pixels beside it.",
         notes="Frame Offset style uses the previous frame from AUREA frame history.",
         params=[PT("pointA", "Point A", (0.45, 0.1)), PT("pointB", "Point B", (0.55, 0.9)),
                 E("removalStyle", "Removal Style", ["Fade", "Frame Offset", "Displace", "Displace Horizontal"]),
                 F("thickness", "Thickness", 4, 0.5, 100), F("slope", "Slope", 50, 0, 100),
                 F("mirrorBlend", "Mirror Blend", 0, 0, 100)],
         frag=WIRE_REMOVAL),
]
