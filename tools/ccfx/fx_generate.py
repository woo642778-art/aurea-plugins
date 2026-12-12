from lib import F, I, A, PT, C, B, E, LI

GLUE_GUN = r"""
float gg_height(vec2 q_p, vec2 q_a, vec2 q_b, float q_r, float q_n) {
    float h = 0.0;
    for (int i = 0; i < 64; ++i) {
        if (float(i) >= q_n) break;
        float t = q_n > 1.0 ? float(i) / (q_n - 1.0) : 0.0;
        vec2 j = (cc_h22(vec2(float(i), 7.3)) - 0.5) * q_r * 0.6;
        vec2 c = mix(q_a, q_b, t) + j;
        float rr = q_r * (0.75 + 0.5 * cc_h11(float(i) * 3.17));
        float d2 = dot(q_p - c, q_p - c);
        float k = max(1.0 - d2 / (rr * rr), 0.0);
        h = max(h, sqrt(k) * rr);
    }
    return h;
}
vec4 aurea_main(vec2 uv) {
    vec2 P = cc_px(uv);
    vec2 A0 = cc_px(startPoint);
    vec2 B1 = mix(A0, cc_px(brushPosition), clamp(timeSpan / 100.0, 0.0, 1.0));
    float r = max(strokeWidth * 0.5, 1.0);
    float len = length(B1 - A0);
    float n = clamp(len / max(r * (1.2 - density / 100.0), 1.0), 1.0, 64.0);
    float h = gg_height(P, A0, B1, r, n);
    vec4 base = cc_tex(uv);
    if (h <= 0.0) return base;
    float e = 1.0;
    float hx = gg_height(P + vec2(e, 0.0), A0, B1, r, n) - gg_height(P - vec2(e, 0.0), A0, B1, r, n);
    float hy = gg_height(P + vec2(0.0, e), A0, B1, r, n) - gg_height(P - vec2(0.0, e), A0, B1, r, n);
    vec3 N = normalize(vec3(-hx * 0.5, -hy * 0.5, 1.0));
    vec4 refr = cc_tex(uv - cc_uv(N.xy * strength * 0.6));
    vec4 s = aurea_unpremultiply(refr);
    vec3 L = normalize(vec3(-0.5, -0.6, 0.65));
    float spec = pow(max(dot(N, normalize(L + vec3(0.0, 0.0, 1.0))), 0.0), 80.0);
    float fres = pow(1.0 - N.z, 2.0);
    vec3 env = mix(vec3(0.05), vec3(1.0), clamp(N.y * -0.5 + 0.5, 0.0, 1.0));
    vec3 rgb = s.rgb * (0.85 + 0.15 * dot(N, L)) + env * fres * reflection / 100.0 + vec3(spec) * 1.5;
    float a = max(s.a, smoothstep(0.0, 2.0, h) * 0.85);
    return vec4(rgb * a, a);
}
"""

LIGHT_BURST = r"""
vec4 aurea_main(vec2 uv) {
    vec2 P = cc_px(uv);
    vec2 Cp = cc_px(center);
    vec2 d = P - Cp;
    int bt = cc_i(burst);
    float len = rayLength / 100.0;
    vec4 sum = vec4(0.0);
    float wsum = 0.0;
    for (int i = 0; i < 48; ++i) {
        float t = float(i) / 47.0;
        float k = bt == 2 ? 1.0 - len * (t - 0.5) : 1.0 - len * t;
        float w = bt == 1 ? (1.0 - t) : 1.0;
        vec4 c = cc_tex(cc_uv(Cp + d * k));
        float l = aurea_luma(c.rgb);
        sum += c * w * (0.3 + l);
        wsum += w;
    }
    vec4 rays = sum / wsum * (intensity / 100.0);
    if (setColor > 0.5) rays.rgb = color.rgb * aurea_luma(rays.rgb) * 2.0;
    vec4 base = cc_tex(uv);
    rays.a *= haloAlpha > 0.5 ? 1.0 : 0.0;
    vec3 rgb = base.rgb + rays.rgb;
    float a = clamp(max(base.a, rays.a), 0.0, 1.0);
    return vec4(rgb, a);
}
"""

LIGHT_RAYS = r"""
vec4 aurea_main(vec2 uv) {
    vec2 P = cc_px(uv);
    vec2 Cp = cc_px(center);
    vec2 d = P - Cp;
    float dist = length(d);
    vec4 base = cc_tex(uv);
    vec3 acc = vec3(0.0);
    float accA = 0.0;
    float soft = warpSoftness / 100.0;
    for (int i = 0; i < 48; ++i) {
        float t = float(i) / 47.0;
        float k = mix(1.0, 0.0, t * (0.6 + 0.4 * soft));
        vec4 c = cc_tex(cc_uv(Cp + d * k));
        vec4 sc = aurea_unpremultiply(c);
        float w = (1.0 - t);
        acc += (colorFromSource > 0.5 ? sc.rgb : color.rgb) * c.a * w;
        accA += c.a * w;
    }
    acc /= 24.0;
    accA /= 24.0;
    float R = max(radius, 1.0);
    vec2 sd = d;
    if (cc_i(shape) == 1) sd = vec2(max(abs(d.x), abs(d.y)));
    float core = exp(-dot(sd, sd) / (R * R));
    float fall = 1.0 / (1.0 + dist / (R * 4.0));
    vec3 light = (acc * fall + (colorFromSource > 0.5 ? vec3(1.0) : color.rgb) * core) * (intensity / 100.0);
    if (allowBrightening < 0.5) light = min(light, vec3(1.0));
    float la = clamp(accA * fall + core, 0.0, 1.0) * clamp(intensity / 100.0, 0.0, 1.0);
    int tm = cc_i(transferMode);
    if (tm == 1) return vec4(light * la, la);
    if (tm == 2) return vec4(base.rgb + light - base.rgb * clamp(light, 0.0, 1.0), max(base.a, la));
    return vec4(base.rgb + light * la, max(base.a, la));
}
"""

LIGHT_SWEEP = r"""
vec4 aurea_main(vec2 uv) {
    vec2 P = cc_px(uv);
    vec2 Cp = cc_px(center);
    vec2 n = cc_dir(direction + 1.5707963);
    float d = abs(dot(P - Cp, n));
    float w = max(width, 1.0);
    int sh = cc_i(shape);
    float band;
    if (sh == 0) band = clamp(1.0 - d / w, 0.0, 1.0);
    else if (sh == 1) band = smoothstep(w, 0.0, d);
    else band = pow(clamp(1.0 - d / w, 0.0, 1.0), 4.0);
    vec4 base = cc_tex(uv);
    vec2 o = cc_uv(vec2(max(edgeThickness, 0.5)));
    float ga = abs(cc_tex(uv + vec2(o.x, 0.0)).a - cc_tex(uv - vec2(o.x, 0.0)).a)
             + abs(cc_tex(uv + vec2(0.0, o.y)).a - cc_tex(uv - vec2(0.0, o.y)).a);
    float edge = clamp(ga, 0.0, 1.0) * edgeIntensity / 100.0;
    vec3 light = lightColor.rgb * band * (sweepIntensity / 100.0 + edge);
    int rec = cc_i(lightReception);
    if (rec == 1) return cc_over(vec4(light * band, band), base);
    if (rec == 2) { float a = band * base.a; return vec4(light * base.a, a); }
    return vec4(base.rgb + light * base.a, base.a);
}
"""

THREADS = r"""
vec4 aurea_main(vec2 uv) {
    vec2 P = cc_rot(cc_px(uv), -direction);
    vec2 sz = max(vec2(threadWidth, threadHeight), vec2(2.0));
    vec2 cell = floor(P / sz);
    vec2 f = fract(P / sz);
    float cov = clamp(coverage / 100.0, 0.05, 1.0);
    float inH = step(abs(f.y - 0.5), cov * 0.5);
    float inV = step(abs(f.x - 0.5), cov * 0.5);
    float over = mod(cell.x + cell.y + floor(overlaps), 2.0);
    bool horiz = (inH > 0.5 && inV > 0.5) ? over > 0.5 : inH > 0.5;
    if (inH < 0.5 && inV < 0.5) return vec4(0.0);
    vec2 sampleP = horiz ? vec2(P.x, (cell.y + 0.5) * sz.y) : vec2((cell.x + 0.5) * sz.x, P.y);
    vec4 c = cc_tex(cc_uv(cc_rot(sampleP, direction)));
    vec4 s = aurea_unpremultiply(c);
    float across = horiz ? (f.y - 0.5) / (cov * 0.5) : (f.x - 0.5) / (cov * 0.5);
    float along = horiz ? f.x : f.y;
    float shade = 1.0 - shadowing / 100.0 * (across * across * 0.6 + 0.4 * (1.0 - sin(along * AUREA_PI)));
    float fib = 1.0 + (texture_amt / 100.0) * 0.25 * (cc_noise(vec2(horiz ? P.x * 0.8 : P.y * 0.8, across * 6.0)) - 0.5);
    vec3 rgb = s.rgb * shade * fib;
    rgb = mix(rgb, rgb * tint.rgb, tintAmount / 100.0);
    return vec4(rgb * s.a, s.a);
}
"""

EFFECTS = [
    dict(slug="glue-gun", name="CC Glue Gun", cat="Generate", margin=60,
         desc="Lays a stroke of glossy, refractive glue blobs from a start point toward the brush position.",
         notes="AE builds the stroke from the brush path over time; here the stroke runs from Start to Brush Position and Time Span (0-100%) animates how far it has been drawn.",
         params=[PT("brushPosition", "Brush Position", (0.85, 0.5)), PT("startPoint", "Start", (0.15, 0.5)),
                 F("strokeWidth", "Stroke Width", 30, 2, 200), F("density", "Density", 60, 0, 100),
                 F("timeSpan", "Time Span (%)", 100, 0, 100), F("reflection", "Reflection", 60, 0, 100),
                 F("strength", "Strength", 30, 0, 200)],
         frag=GLUE_GUN),
    dict(slug="light-burst", name="CC Light Burst 2.5", cat="Generate", margin=120,
         desc="Bright light rays streaking out of the image from a center point.",
         params=[PT("center", "Center"), F("intensity", "Intensity", 100, 0, 400),
                 F("rayLength", "Ray Length", 50, 0, 100), E("burst", "Burst", ["Straight", "Fade", "Center"], 1),
                 B("haloAlpha", "Halo Alpha", False), B("setColor", "Set Color", False),
                 C("color", "Color", "#FFFFFF")],
         frag=LIGHT_BURST),
    dict(slug="light-rays", name="CC Light Rays", cat="Generate", margin=120,
         desc="Volumetric light rays cast from a light source through the layer.",
         params=[F("intensity", "Intensity", 100, 0, 600), PT("center", "Center", (0.5, 0.3)),
                 F("radius", "Radius", 40, 1, 500), F("warpSoftness", "Warp Softness", 50, 0, 100),
                 E("shape", "Shape", ["Round", "Square"]), B("colorFromSource", "Color from Source", True),
                 B("allowBrightening", "Allow Brightening", True), C("color", "Color", "#FFFFFF"),
                 E("transferMode", "Transfer Mode", ["Add", "None", "Screen"])],
         frag=LIGHT_RAYS),
    dict(slug="light-sweep", name="CC Light Sweep", cat="Generate",
         desc="A band of light that sweeps across the layer, with edge highlights.",
         params=[PT("center", "Center"), A("direction", "Direction", -35),
                 E("shape", "Shape", ["Linear", "Smooth", "Sharp"], 1), F("width", "Width", 50, 1, 500),
                 F("sweepIntensity", "Sweep Intensity", 50, 0, 200), F("edgeIntensity", "Edge Intensity", 100, 0, 200),
                 F("edgeThickness", "Edge Thickness", 1, 0, 20), C("lightColor", "Light Color", "#FFFFFF"),
                 E("lightReception", "Light Reception", ["Add", "Composite", "Cutout"])],
         frag=LIGHT_SWEEP),
    dict(slug="threads", name="CC Threads", cat="Generate",
         desc="Weaves the image into interlaced threads with shading.",
         params=[F("threadWidth", "Width", 16, 2, 200), F("threadHeight", "Height", 16, 2, 200),
                 F("overlaps", "Overlaps", 1, 0, 10), A("direction", "Direction", 0),
                 C("tint", "Tint", "#FFFFFF"), F("tintAmount", "Tint Amount", 0, 0, 100),
                 F("coverage", "Coverage", 90, 5, 100), F("shadowing", "Shadowing", 50, 0, 100),
                 F("texture_amt", "Texture", 30, 0, 100)],
         frag=THREADS),
]
