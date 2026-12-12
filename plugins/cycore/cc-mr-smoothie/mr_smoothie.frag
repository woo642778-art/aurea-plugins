// CC Mr. Smoothie (original reimplementation).
vec3 rgb2hsl(vec3 c) {
    float mx = max(c.r, max(c.g, c.b)), mn = min(c.r, min(c.g, c.b));
    float l = (mx + mn) * 0.5, d = mx - mn, h = 0.0, s = 0.0;
    if (d > 1e-5) {
        s = l > 0.5 ? d / (2.0 - mx - mn) : d / (mx + mn);
        if (mx == c.r) h = (c.g - c.b) / d + (c.g < c.b ? 6.0 : 0.0);
        else if (mx == c.g) h = (c.b - c.r) / d + 2.0;
        else h = (c.r - c.g) / d + 4.0;
        h /= 6.0;
    }
    return vec3(h, s, l);
}
float propOf(vec4 c) {
    vec4 s = aurea_unpremultiply(c);
    vec3 g = aurea_linear_to_srgb(clamp(s.rgb, 0.0, 1.0));
    int m = int(property + 0.5);
    if (m == 0) return dot(g, vec3(0.2126, 0.7152, 0.0722));
    if (m == 1) return g.r;
    if (m == 2) return g.g;
    if (m == 3) return g.b;
    if (m == 4) return c.a;
    vec3 h = rgb2hsl(g);
    return m == 5 ? h.x : (m == 6 ? h.z : h.y);
}
vec4 flowAt(vec2 uv) { return flowLayer_connected ? texture(flowLayer, uv) : texture(aurea_source, uv); }
vec4 aurea_main(vec2 uv) {
    vec4 cur = texture(aurea_source, uv);
    float v = 0.0, w = 0.0;
    for (int j = -2; j <= 2; j++)
    for (int i = -2; i <= 2; i++) {
        float k = exp(-float(i * i + j * j) / 4.0);
        v += propOf(flowAt(uv + aurea_px_to_uv(vec2(i, j) * smoothness * 0.5))) * k;
        w += k;
    }
    v /= w;
    float loops = floor(colorLoop + 0.5) + 1.0;
    float t = fract(v * loops + phase / (2.0 * AUREA_PI));
    t = 1.0 - abs(2.0 * t - 1.0);                       // ping-pong so the loop is seamless
    vec4 col = aurea_unpremultiply(texture(aurea_source, mix(sampleA, sampleB, t)));
    vec4 orig = aurea_unpremultiply(cur);
    vec3 rgb = mix(col.rgb, orig.rgb, blend / 100.0);
    return vec4(rgb * cur.a, cur.a);
}
