// Spin Streaks - ported to AUREA GLSL from SkSL.
// Source: AbsentMotion contributors. Licence: Apache-2.0. Changes: automatic SkSL to GLSL port, AUREA inputs.
float sk_saturate(float x) { return clamp(x, 0.0, 1.0); }
vec2 sk_saturate(vec2 x) { return clamp(x, 0.0, 1.0); }
vec3 sk_saturate(vec3 x) { return clamp(x, 0.0, 1.0); }
vec4 sk_saturate(vec4 x) { return clamp(x, 0.0, 1.0); }
vec4 sk_layer(vec2 p) {
    vec4 c = textureLod(aurea_source, p / aurea.region.zw, 0.0);
    return vec4(c.rgb * c.a, c.a);
}

vec4 sk_image(vec2 p) { return sk_layer(p); }
vec2 size;
float time;
vec2 center;
float sweep;
float alpha;
float bias;
float r;
float g;
float b;
float a;
float pick(float m, float lo, float hi, float avg, float src) {
    return m < 0.5 ? lo : m < 1.5 ? hi : m < 2.5 ? avg : src;
}
vec4 sk_main(vec2 coord) {
    vec4 src = sk_image(coord);
    vec2 c = center * size;
    float span = radians(sweep);
    if (span <= 0.0) return src;
    vec2 d = coord - c;
    vec4 s = vec4(src);
    vec4 hi = s;
    vec4 sum = s;
    vec4 lo = s;
    float m = min(floor(length(d) * span), 256.0);
    float cnt = 1.0;
    if (m >= 2.0) {
        for (int i = 1; i < 256; i++) {
            if (float(i) >= m) break;
            float t = span * 0.5 * mix(bias - 1.0, bias + 1.0, float(i) / m);
            float cs = cos(t);
            float sn = sin(t);
            vec4 v = vec4(sk_image(c + vec2(cs * d.x - sn * d.y, sn * d.x + cs * d.y)));
            hi = max(hi, v);
            sum += v;
            lo = min(lo, v);
            cnt += 1.0;
        }
    }
    vec4 avg = sum / cnt;
    vec4 acc = vec4(pick(r, lo.r, hi.r, avg.r, s.r), pick(g, lo.g, hi.g, avg.g, s.g), pick(b, lo.b, hi.b, avg.b, s.b), pick(a, lo.a, hi.a, avg.a, s.a));
    return vec4(mix(s, acc, clamp(alpha, 0.0, 1.0)));
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    center = p_center;
    sweep = degrees(p_sweep);
    alpha = p_alpha;
    bias = p_bias;
    r = p_r;
    g = p_g;
    b = p_b;
    a = p_a;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
