"""SX Blur+Sharpen / Distort: counterparts of Sapphire blur and warp effects."""
from lib import F, I, A, PT, C, B, E, LI
from cx_blur import (gauss_passes, GAUSS_FINAL, GAUSS_PARAMS, DIR_P1, DIR_P2, LENS_BLUR, SHARP_FINAL,
                     FISHEYE, POLAR)

ZBLUR_FINAL = r"""
vec4 aurea_main(vec2 uv) {
    float dep;
    if (depthMap_connected) dep = aurea_luma(texture(depthMap, uv).rgb);
    else dep = aurea_layer_uv(uv).y;
    if (invertDepth > 0.5) dep = 1.0 - dep;
    float m = clamp((abs(dep - focusDepth) - focusRange * 0.5) / max(transition, 0.001), 0.0, 1.0);
    if (showDepth > 0.5) return vec4(vec3(m), 1.0);
    vec4 src = cc_tex(uv);
    vec4 b1 = texture(av, uv);
    vec4 b2 = texture(bv, uv);
    return m < 0.5 ? mix(src, b1, m * 2.0) : mix(b1, b2, m * 2.0 - 1.0);
}
"""

SHAKE = r"""
vec2 sk_off(float q_t) {
    float t = q_t * frequency + randomSeed * 17.0;
    vec2 o = vec2(cc_noise(vec2(t, 1.3)) - 0.5, cc_noise(vec2(t, 7.9)) - 0.5);
    o += 0.5 * vec2(cc_noise(vec2(t * 2.3, 3.1)) - 0.5, cc_noise(vec2(t * 2.3, 9.4)) - 0.5);
    return o * 2.0 * vec2(amplitude * amplitudeX, amplitude * amplitudeY);
}
float sk_rot(float q_t) { return (cc_noise(vec2(q_t * frequency + randomSeed * 17.0, 5.5)) - 0.5) * 2.0 * rotateAmount; }
float sk_zoom(float q_t) { return 1.0 + (cc_noise(vec2(q_t * frequency + randomSeed * 17.0, 11.1)) - 0.5) * 2.0 * zoomAmount; }
vec4 aurea_main(vec2 uv) {
    vec2 P = cc_px(uv);
    vec2 Cc = cc_px(aurea_uv_from_layer(vec2(0.5)));
    float t0 = aurea.time.x;
    float sh = shutter / max(aurea.time.z, 1.0);
    vec4 acc = vec4(0.0);
    int n = shutter > 0.0 ? 16 : 1;
    for (int i = 0; i < 16; ++i) {
        if (i >= n) break;
        float t = t0 - sh * (float(i) / 15.0);
        vec2 q = (P - Cc - sk_off(t));
        q = cc_rot(q, -sk_rot(t)) / max(sk_zoom(t) * zoomCompensate, 0.05) + Cc;
        vec4 c = cc_tex(cc_uv(q));
        if (repeatEdges > 0.5) c = cc_tex(aurea_uv_from_layer(clamp(aurea_layer_uv(cc_uv(q)), vec2(0.0005), vec2(0.9995))));
        acc += c;
    }
    return acc / float(n);
}
"""

DISTORT_COMMON = r"""
float ds_h(vec2 q_uv) {
    if (distortSource_connected) return aurea_luma(texture(distortSource, q_uv).rgb);
    vec2 lp = aurea_layer_uv(q_uv) * aurea.layer.xy / max(noiseScale, 1.0);
    return cc_fbm(lp + vec2(aurea.time.x * noiseSpeed, 0.0));
}
vec2 ds_grad(vec2 q_uv) {
    vec2 o = cc_uv(vec2(max(smoothness, 0.5)));
    return vec2(ds_h(q_uv + vec2(o.x, 0.0)) - ds_h(q_uv - vec2(o.x, 0.0)),
                ds_h(q_uv + vec2(0.0, o.y)) - ds_h(q_uv - vec2(0.0, o.y))) / 2.0;
}
"""
DISTORT = DISTORT_COMMON + r"""
vec4 aurea_main(vec2 uv) {
    vec2 g = ds_grad(uv);
    vec2 off = cc_rot(g, shiftAngle) * amount * 10.0;
    vec4 c = cc_tex(uv + cc_uv(off));
    vec4 s = aurea_unpremultiply(c);
    float lit = clamp(dot(normalize(vec3(-g * 20.0, 1.0)), normalize(vec3(-0.5, -0.5, 1.0))) - 0.82, -1.0, 1.0);
    s.rgb = max(s.rgb + vec3(lit * highlights), 0.0);
    return vec4(s.rgb * s.a, s.a);
}
"""
DISTORT_RGB = DISTORT_COMMON + r"""
vec4 aurea_main(vec2 uv) {
    vec2 g = cc_rot(ds_grad(uv), shiftAngle) * amount * 10.0;
    vec4 r = cc_tex(uv + cc_uv(g * ampRed));
    vec4 gg = cc_tex(uv + cc_uv(g * ampGreen));
    vec4 b = cc_tex(uv + cc_uv(g * ampBlue));
    return vec4(r.r, gg.g, b.b, max(gg.a, max(r.a, b.a)));
}
"""

BUBBLE = r"""
vec4 aurea_main(vec2 uv) {
    vec2 lp = aurea_layer_uv(uv) * aurea.layer.xy / max(bubbleSize, 1.0);
    float t = aurea.time.x * speed;
    vec2 cell = floor(lp); vec2 f = fract(lp);
    vec2 best = vec2(0.0); float bd = 1e9;
    for (int y = -1; y <= 1; ++y) for (int x = -1; x <= 1; ++x) {
        vec2 g = vec2(float(x), float(y));
        vec2 h = cc_h22(cell + g + randomSeed);
        vec2 p = g + 0.5 + 0.4 * sin(6.2831853 * h + t);
        vec2 d = p - f;
        float dd = dot(d, d);
        if (dd < bd) { bd = dd; best = d; }
    }
    float r = sqrt(bd);
    float dome = smoothstep(0.75, 0.0, r);
    vec2 off = -best * dome * amount;
    vec4 c = cc_tex(uv + cc_uv(off * bubbleSize));
    vec4 s = aurea_unpremultiply(c);
    float spec = pow(clamp(1.0 - length(best + vec2(0.18, 0.18)) * 2.2, 0.0, 1.0), 6.0) * highlights;
    s.rgb += vec3(spec);
    return vec4(s.rgb * s.a, s.a);
}
"""

PUDDLE = r"""
vec4 aurea_main(vec2 uv) {
    vec2 P = cc_px(uv);
    vec2 off = vec2(0.0);
    float t = aurea.time.x * speed;
    for (int k = 0; k < 24; ++k) {
        float fk = float(k);
        if (fk >= dropCount) break;
        float period = 1.5 + cc_h11(fk * 3.3 + randomSeed) * 1.5;
        float local = t + cc_h11(fk * 9.1 + randomSeed) * period;
        float cyc = floor(local / period);
        float age = local - cyc * period;
        vec2 pos = cc_h22(vec2(fk, cyc) + randomSeed) * aurea.layer.xy + cc_px(aurea_uv_from_layer(vec2(0.0)));
        vec2 d = P - pos;
        float r = length(d);
        float front = age * waveSpeed;
        float env = exp(-age * damping) * smoothstep(front + wavelength, front, r) * smoothstep(0.0, wavelength * 0.5, r);
        float w = sin((r - front) * 6.2831853 / max(wavelength, 1.0)) * env;
        off += (r > 0.001 ? d / r : vec2(0.0)) * w;
    }
    off *= amplitude;
    vec4 c = cc_tex(cc_uv(P - off));
    vec4 s = aurea_unpremultiply(c);
    s.rgb += vec3(clamp(length(off) / max(amplitude, 0.001), 0.0, 1.0) * highlights * 0.25);
    return vec4(s.rgb * s.a, s.a);
}
"""

TWIST = r"""
vec4 aurea_main(vec2 uv) {
    vec2 P = cc_px(uv);
    vec2 Cc = cc_px(center);
    vec2 d = P - Cc;
    float r = length(d) / max(radius, 1.0);
    float f = r < 1.0 ? pow(1.0 - r, max(falloff, 0.1)) : 0.0;
    if (cc_i(twistMode) == 1) f = exp(-r * r * 2.0);
    vec2 q = Cc + cc_rot(d, -twistAmount * f);
    return cc_tex(cc_uv(q));
}
"""

WAVES = r"""
vec4 aurea_main(vec2 uv) {
    vec2 P = cc_px(uv);
    float t = aurea.time.x;
    vec2 d1 = cc_dir(angle1), d2 = cc_dir(angle2);
    vec2 n1 = vec2(-d1.y, d1.x), n2 = vec2(-d2.y, d2.x);
    float p1 = dot(P, n1) * 6.2831853 / max(wavelength1, 1.0) - t * speed1 * 6.2831853;
    float p2 = dot(P, n2) * 6.2831853 / max(wavelength2, 1.0) - t * speed2 * 6.2831853;
    vec2 off = d1 * sin(p1) * amplitude1 + d2 * sin(p2) * amplitude2;
    return cc_tex(cc_uv(P - off));
}
"""

EFFECTS = [
    dict(slug="blur", name="SX Blur", orig="S_Blur", cat="Blur+Sharpen", margin=600,
         desc="High-quality separable gaussian blur, two resolution levels blended by width.",
         params=[F("blurriness", "Width", 20, 0, 1000), E("dimensions", "Direction", ["Both", "Horizontal", "Vertical"]),
                 B("repeatEdges", "Repeat Edges", False), B("blurAlpha", "Blur Alpha", True)],
         passes=gauss_passes("max(blurriness * 0.5, 0.01)", "f", 1.0)
                + gauss_passes("max(blurriness * 0.5, 0.01)", "c", 0.25)
                + [{"body": GAUSS_FINAL, "inputs": {"fv": "fv", "cv": "cv"}, "libs": ["cx"]}]),
    dict(slug="blur-directional", name="SX Blur Directional", orig="S_BlurDirectional", cat="Blur+Sharpen", margin=500,
         desc="Blur along an angle in two passes, box or gaussian weighting.",
         params=[A("direction", "Angle", 90), F("blurLength", "Length", 40, 0, 2000),
                 E("weighting", "Weighting", ["Box", "Gaussian"], 1)],
         passes=[{"body": DIR_P1, "target": "d1", "scale": 1.0, "libs": ["cx"]},
                 {"body": DIR_P2, "inputs": {"d1": "d1"}, "libs": ["cx"]}]),
    dict(slug="rack-defocus", name="SX Rack Defocus", orig="S_RackDefocus", cat="Blur+Sharpen", margin=200,
         desc="Lens defocus with polygonal bokeh, highlight bloom, ring emphasis and anamorphic squeeze; animate Radius to rack.",
         params=[F("blurRadius", "Radius", 12, 0, 150),
                 E("irisShape", "Bokeh Shape", ["Disc", "Pentagon", "Hexagon", "Octagon"], 2),
                 A("irisRotation", "Bokeh Rotate", 0), F("highlightThreshold", "Bloom Threshold", 75, 0, 100),
                 F("highlightGain", "Bloom", 40, 0, 200), F("ringEmphasis", "Ring Emphasis", 30, 0, 100),
                 F("anamorphic", "Anamorphic", 0, -100, 100), LI("depthMap", "Depth Map (optional)"),
                 F("focusDistance", "Focus Depth", 50, 0, 100), F("focusRange", "Focus Range", 20, 1, 100),
                 B("invertDepth", "Invert Depth", False)],
         frag=LENS_BLUR, libs=["cx"]),
    dict(slug="z-blur", name="SX Z Blur", orig="S_ZBlur", cat="Blur+Sharpen", margin=300,
         desc="Depth-of-field from a depth layer (vertical gradient when none), graded two-level blur and depth view.",
         params=[LI("depthMap", "Depth Layer"), F("focusDepth", "Focus Depth", 0.5, 0, 1),
                 F("focusRange", "Focus Range", 0.1, 0, 1), F("transition", "Transition", 0.35, 0.001, 1),
                 F("maxBlur", "Max Blur", 24, 0, 300), B("invertDepth", "Invert Depth", False),
                 B("showDepth", "Show Blur Amount", False)],
         passes=[dict(p, body=p["body"].replace("repeatEdges > 0.5", "false")) for p in
                 gauss_passes("max(maxBlur * 0.17, 0.01)", "a", 0.5, dims=False)
                 + gauss_passes("max(maxBlur * 0.5, 0.01)", "b", 0.25, dims=False)]
                + [{"body": ZBLUR_FINAL, "inputs": {"av": "av", "bv": "bv"}, "libs": ["cx"]}]),
    dict(slug="sharpen", name="SX Sharpen", orig="S_Sharpen", cat="Blur+Sharpen", margin=20,
         desc="Unsharp-mask sharpening with radius, amount and threshold, on luma or RGB.",
         params=[F("amount", "Amount", 80, 0, 500), F("radius", "Width", 2, 0.1, 50), F("threshold", "Threshold", 0, 0, 255),
                 E("sharpenChannel", "Channel", ["Luminance", "RGB"])],
         passes=[dict(p, body=p["body"].replace("repeatEdges > 0.5", "true")) for p in
                 gauss_passes("max(radius, 0.01)", "s", 1.0, dims=False)]
                + [{"body": SHARP_FINAL, "inputs": {"sv": "sv"}, "libs": ["cx"]}]),
    dict(slug="shake", name="SX Shake", orig="S_Shake", cat="Distort", margin=100,
         desc="Procedural camera shake (position, rotation, zoom) with shutter-based motion blur along the shake path.",
         params=[F("amplitude", "Amplitude (px)", 15, 0, 1000), F("amplitudeX", "Amplitude X", 1, 0, 4),
                 F("amplitudeY", "Amplitude Y", 1, 0, 4), F("frequency", "Frequency", 6, 0.1, 60),
                 A("rotateAmount", "Rotate Amount", 1), F("zoomAmount", "Zoom Amount", 0.02, 0, 1),
                 F("zoomCompensate", "Zoom Compensate", 1.05, 0.5, 2), F("shutter", "Shutter (frames)", 0.5, 0, 4),
                 B("repeatEdges", "Repeat Edges", True), F("randomSeed", "Seed", 0, 0, 1000)],
         frag=SHAKE, libs=["cx"]),
    dict(slug="distort", name="SX Distort", orig="S_Distort", cat="Distort", margin=100,
         desc="Refraction by the gradient of a distort source layer (built-in fractal noise when none), with highlights.",
         params=[LI("distortSource", "Distort Source"), F("amount", "Amount", 4, -100, 100),
                 F("smoothness", "Smoothness (px)", 3, 0.5, 50), A("shiftAngle", "Shift Angle", 0),
                 F("highlights", "Highlights", 0.3, 0, 2), F("noiseScale", "Noise Scale", 80, 1, 1000),
                 F("noiseSpeed", "Noise Speed", 0.2, 0, 10)],
         frag=DISTORT, libs=["cx"]),
    dict(slug="distort-rgb", name="SX Distort RGB", orig="S_DistortRGB", cat="Distort", margin=100,
         desc="Refraction with separate strength per colour channel for prismatic edges.",
         params=[LI("distortSource", "Distort Source"), F("amount", "Amount", 4, -100, 100),
                 F("ampRed", "Red Scale", 1.3, -4, 4), F("ampGreen", "Green Scale", 1, -4, 4), F("ampBlue", "Blue Scale", 0.7, -4, 4),
                 F("smoothness", "Smoothness (px)", 3, 0.5, 50), A("shiftAngle", "Shift Angle", 0),
                 F("noiseScale", "Noise Scale", 80, 1, 1000), F("noiseSpeed", "Noise Speed", 0.2, 0, 10)],
         frag=DISTORT_RGB, libs=["cx"]),
    dict(slug="warp-bubble", name="SX Warp Bubble", orig="S_WarpBubble", cat="Distort", margin=60,
         desc="Animated bubbly lens warp from drifting cells, with specular glints.",
         params=[F("bubbleSize", "Bubble Size (px)", 60, 4, 1000), F("amount", "Amount", 0.4, -2, 2),
                 F("speed", "Speed", 1, 0, 10), F("highlights", "Highlights", 0.3, 0, 2), F("randomSeed", "Seed", 0, 0, 1000)],
         frag=BUBBLE, libs=["cx"]),
    dict(slug="warp-fish-eye", name="SX Warp Fish Eye", orig="S_WarpFishEye", cat="Distort",
         desc="Barrel or pincushion lens warp with zoom compensation.",
         params=[PT("center", "Center", (0.5, 0.5)), F("amount", "Amount", 50, -90, 300),
                 F("zoom", "Zoom", 100, 10, 400), E("edgeMode", "Outside", ["Transparent", "Fill Color"]),
                 C("fillColor", "Fill Color", "#000000")],
         frag=FISHEYE, libs=["cx"]),
    dict(slug="warp-polar", name="SX Warp Polar", orig="S_WarpPolar", cat="Distort",
         desc="Rectangular to polar and back, with blend, radius and rotation.",
         params=[E("conversion", "Mode", ["Rect to Polar", "Polar to Rect"]),
                 F("interpolation", "Blend", 100, 0, 100), PT("center", "Center", (0.5, 0.5)),
                 F("radius", "Radius", 100, 1, 400), A("rotation", "Rotate", 0)],
         frag=POLAR, libs=["cx"]),
    dict(slug="warp-puddle", name="SX Warp Puddle", orig="S_WarpPuddle", cat="Distort", margin=40,
         desc="Raindrops hitting a puddle: up to 24 expanding, damped ripple rings at random places and times.",
         params=[F("dropCount", "Drops", 10, 1, 24), F("amplitude", "Amplitude (px)", 6, 0, 100),
                 F("wavelength", "Wavelength (px)", 18, 2, 400), F("waveSpeed", "Wave Speed (px/s)", 120, 1, 2000),
                 F("damping", "Damping", 1.5, 0, 10), F("speed", "Speed", 1, 0, 10),
                 F("highlights", "Highlights", 0.5, 0, 4), F("randomSeed", "Seed", 0, 0, 1000)],
         frag=PUDDLE, libs=["cx"]),
    dict(slug="warp-twist", name="SX Warp Twist", orig="S_WarpTwist", cat="Distort",
         desc="Swirl around a center with radius, falloff power or smooth gaussian falloff.",
         params=[PT("center", "Center", (0.5, 0.5)), A("twistAmount", "Twist", 180, -3600, 3600),
                 F("radius", "Radius", 200, 1, 5000), F("falloff", "Falloff", 2, 0.1, 10),
                 E("twistMode", "Falloff Shape", ["Power", "Smooth"])],
         frag=TWIST, libs=["cx"]),
    dict(slug="warp-waves", name="SX Warp Waves", orig="S_WarpWaves", cat="Distort", margin=60,
         desc="Two crossing travelling sine waves, each with its own angle, amplitude, wavelength and speed.",
         params=[A("angle1", "Wave 1 Angle", 90), F("amplitude1", "Wave 1 Amplitude", 8, 0, 500),
                 F("wavelength1", "Wave 1 Wavelength", 90, 2, 4000), F("speed1", "Wave 1 Speed", 0.5, -10, 10),
                 A("angle2", "Wave 2 Angle", 0), F("amplitude2", "Wave 2 Amplitude", 5, 0, 500),
                 F("wavelength2", "Wave 2 Wavelength", 140, 2, 4000), F("speed2", "Wave 2 Speed", -0.3, -10, 10)],
         frag=WAVES, libs=["cx"]),
]
