// CC Image Wipe (original reimplementation).
vec4 gradSample(vec2 uv) {
    return gradientLayer_connected ? texture(gradientLayer, uv) : texture(aurea_source, uv);
}
vec3 rgb2hsv(vec3 c) {
    vec4 K = vec4(0.0, -1.0 / 3.0, 2.0 / 3.0, -1.0);
    vec4 p = mix(vec4(c.bg, K.wz), vec4(c.gb, K.xy), step(c.b, c.g));
    vec4 q = mix(vec4(p.xyw, c.r), vec4(c.r, p.yzx), step(p.x, c.r));
    float d = q.x - min(q.w, q.y);
    return vec3(abs(q.z + (q.w - q.y) / (6.0 * d + 1e-10)), d / (q.x + 1e-10), q.x);
}
float propOf(vec4 c) {
    int m = int(property + 0.5);
    vec4 s = aurea_unpremultiply(c);
    vec3 g = aurea_linear_to_srgb(clamp(s.rgb, 0.0, 1.0));
    if (m == 0) return dot(g, vec3(0.2126, 0.7152, 0.0722));
    if (m == 1) return g.r;
    if (m == 2) return g.g;
    if (m == 3) return g.b;
    if (m == 4) return c.a;
    vec3 h = rgb2hsv(g);
    return m == 5 ? h.x : h.y;
}
vec4 aurea_main(vec2 uv) {
    vec4 cur = texture(aurea_source, uv);
    float v = 0.0;
    if (blur > 0.5) {
        float w = 0.0;
        for (int j = -2; j <= 2; j++)
        for (int i = -2; i <= 2; i++) {
            float k = exp(-float(i * i + j * j) / 4.0);
            v += propOf(gradSample(uv + aurea_px_to_uv(vec2(i, j) * blur * 0.5))) * k;
            w += k;
        }
        v /= w;
    } else {
        v = propOf(gradSample(uv));
    }
    if (inverse > 0.5) v = 1.0 - v;
    float soft = softness / 100.0;
    if (autoSoftness > 0.5) soft *= 1.0 - abs(completion / 50.0 - 1.0) * 0.5;
    soft = max(soft, 1e-4);
    float c = completion / 100.0 * (1.0 + soft);
    float keep = clamp((v - (c - soft)) / soft, 0.0, 1.0);
    if (completion <= 0.0) keep = 1.0;
    if (completion >= 100.0) keep = 0.0;
    return cur * keep;
}
