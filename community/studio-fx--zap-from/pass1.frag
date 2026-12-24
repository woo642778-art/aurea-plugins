// Edge Lightning - ported to AUREA GLSL from SkSL.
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




float pxu() { return max(min(screen.z, screen.w), 1.0) * 4.0 / 1080.0; }
vec2 sampLA(vec2 p, vec2 lo, vec2 hi) {
    vec4 c = sk_image(clamp(p, lo, hi));
    float l = dot(vec3(c.rgb), vec3(0.2126, 0.7152, 0.0722));
    return vec2(l, float(c.a));
}
vec4 sk_main(vec2 coord) {
    vec2 lo = vec2(0.5);
    vec2 hi = max(size - vec2(0.5), vec2(0.5));
    float d = max(1.0, 1.5 * pxu() / 4.0);
    vec2 tl = sampLA(coord + vec2(-d, -d), lo, hi);
    vec2 tc = sampLA(coord + vec2(0.0, -d), lo, hi);
    vec2 tr = sampLA(coord + vec2(d, -d), lo, hi);
    vec2 ml = sampLA(coord + vec2(-d, 0.0), lo, hi);
    vec2 mr = sampLA(coord + vec2(d, 0.0), lo, hi);
    vec2 bl = sampLA(coord + vec2(-d, d), lo, hi);
    vec2 bc = sampLA(coord + vec2(0.0, d), lo, hi);
    vec2 br = sampLA(coord + vec2(d, d), lo, hi);
    vec2 gx = -tl - 2.0 * ml - bl + tr + 2.0 * mr + br;
    vec2 gy = -tl - 2.0 * tc - tr + bl + 2.0 * bc + br;
    vec2 gL = vec2(gx.x, gy.x);
    vec2 gA = vec2(gx.y, gy.y);
    float magL = length(gL) * 0.45;
    float magA = length(gA) * 0.85;
    vec2 grad = magA >= magL ? gA : gL;
    float mag = max(magL, magA);
    float gLen = length(grad);
    vec2 nrm = gLen > 1e-4 ? (-grad / gLen) : vec2(0.0, -1.0);
    float hiEdge = min(threshold + 0.25, 1.0);
    float e = sk_smoothstep(threshold, max(hiEdge, threshold + 0.01), mag);
    return vec4(float(e), float(nrm.x * 0.5 + 0.5), float(nrm.y * 0.5 + 0.5), float(1.0));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    threshold = p_threshold;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    return clamp(r, 0.0, 1.0);
}
