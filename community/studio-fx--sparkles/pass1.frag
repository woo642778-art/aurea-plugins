// Highlight Sparkles - ported to AUREA GLSL from SkSL.
// Source: AbsentMotion team (Studio FX). Licence: CC BY 4.0. Changes: automatic SkSL to GLSL port, AUREA inputs.
float sk_saturate(float x) { return clamp(x, 0.0, 1.0); }
vec2 sk_saturate(vec2 x) { return clamp(x, 0.0, 1.0); }
vec3 sk_saturate(vec3 x) { return clamp(x, 0.0, 1.0); }
vec4 sk_saturate(vec4 x) { return clamp(x, 0.0, 1.0); }
vec4 sk_layer(vec2 p) {
    vec4 c = textureLod(aurea_source, p / aurea.region.zw, 0.0);
    return vec4(c.rgb * c.a, c.a);
}

vec4 sk_image(vec2 p) { return sk_layer(p); }
vec4 screen;
vec2 size;
float threshold;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }




float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }
vec3 hiSample(vec2 p, vec2 lo, vec2 hi, float thresh) {
    vec4 s = sk_image(clamp(p, lo, hi));
    float a = float(s.a);
    vec3 col = a > 1e-4 ? vec3(s.rgb) / a : vec3(0.0);
    float lum = dot(col, vec3(0.2126, 0.7152, 0.0722));
    float peakCh = max(col.r, max(col.g, col.b));
    float val = mix(lum, peakCh, 0.25);
    float top = min(thresh + 0.28, 1.0);
    float w = sk_smoothstep(thresh, max(top, thresh + 0.02), val) * a;
    return col * w;
}
vec4 sk_main(vec2 coord) {
    vec2 lo = vec2(0.5);
    vec2 hi = max(size - vec2(0.5), vec2(0.5));
    float d = max(1.0, 8.0 * pxu());
    vec3 c0 = hiSample(coord, lo, hi, threshold);
    vec3 c1 = hiSample(coord + vec2(d, 0.0), lo, hi, threshold);
    vec3 c2 = hiSample(coord - vec2(d, 0.0), lo, hi, threshold);
    vec3 c3 = hiSample(coord + vec2(0.0, d), lo, hi, threshold);
    vec3 c4 = hiSample(coord - vec2(0.0, d), lo, hi, threshold);
    vec3 c5 = hiSample(coord + vec2(d, d), lo, hi, threshold);
    vec3 c6 = hiSample(coord + vec2(-d, d), lo, hi, threshold);
    vec3 c7 = hiSample(coord + vec2(d, -d), lo, hi, threshold);
    vec3 c8 = hiSample(coord + vec2(-d, -d), lo, hi, threshold);
    vec3 mx = max(c0, max(max(c1, c2), max(c3, c4)) * 0.92);
    mx = max(mx, max(max(c5, c6), max(c7, c8)) * 0.84);
    vec3 avg = (c0 * 2.0 + c1 + c2 + c3 + c4 + (c5 + c6 + c7 + c8) * 0.5) * 0.125;
    vec3 outC = mix(avg, mx, 0.75);
    return vec4(vec3(outC), float(1.0));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    threshold = p_threshold;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    return clamp(r, 0.0, 1.0);
}
