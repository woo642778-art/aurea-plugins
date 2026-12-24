// Zoom Streaks - ported to AUREA GLSL from SkSL.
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
float zoom;
float alpha;
float bias;
float r;
float g;
float b;
float a;
float alight;
vec4 screen;
float pick(float m, float lo, float hi, float avg, float src) {
    return m < 0.5 ? lo : m < 1.5 ? hi : m < 2.5 ? avg : src;
}
vec4 sk_main(vec2 coord) {
    vec4 src = sk_image(coord);
    vec2 c = center * size;
    float reach = 1.751548 * zoom * (alight > 0.5 ? 0.25 : 1.0);
    if (reach <= 0.0) return src;
    vec4 hi = vec4(0.0);
    vec4 sum = vec4(0.0);
    vec4 lo = vec4(1.0);
    vec4 avg = vec4(0.0);
    if (alight > 1.5) {
        vec2 d = coord - c;
        float len = length(d);
        vec2 dir = len > 0.0 ? d / len : vec2(0.0);
        float reachPx = 0.5 * length(screen.zw) * zoom * (alight < 2.5 ? length(d / size) : 1.0);
        vec4 s0 = vec4(src);
        hi = s0;
        sum = s0;
        lo = s0;
        float m = max(min(floor(reachPx), 100.0) - 1.0, 0.0);
        float cnt = 1.0;
        for (int i = 0; i < 100; i++) {
            if (float(i) >= m) break;
            float t = 0.5 * mix(bias - 1.0, bias + 1.0, float(i) / m);
            vec4 v = vec4(sk_image(coord + dir * reachPx * t));
            hi = max(hi, v);
            sum += v;
            lo = min(lo, v);
            cnt += 1.0;
        }
        avg = sum / cnt;
    } else {
        for (int i = 0; i < 48; i++) {
            float s = exp(reach * mix(bias - 1.0, bias + 1.0, float(i) / 47.0));
            vec4 v = vec4(sk_image(c + (coord - c) * s));
            hi = max(hi, v);
            sum += v;
            lo = min(lo, v);
        }
        avg = sum / 48.0;
    }
    vec4 s = vec4(src);
    vec4 acc = vec4(pick(r, lo.r, hi.r, avg.r, s.r), pick(g, lo.g, hi.g, avg.g, s.g), pick(b, lo.b, hi.b, avg.b, s.b), pick(a, lo.a, hi.a, avg.a, s.a));
    return vec4(mix(s, acc, clamp(alpha, 0.0, 1.0)));
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    center = p_center;
    zoom = p_zoom;
    alpha = p_alpha;
    bias = p_bias;
    r = p_r;
    g = p_g;
    b = p_b;
    a = p_a;
    alight = p_alight;
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
