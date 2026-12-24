// Warp Dissolve - ported to AUREA GLSL from SkSL.
// Source: AbsentMotion team (Classic FX). Licence: CC BY 4.0. Changes: automatic SkSL to GLSL port, AUREA inputs.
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
float completion;
float reactor;
float smoothness;
float warpAmount;
float warpDirection;
float blendSpan;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }









float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }
vec4 tap(vec2 p) { return sk_image(clamp(p, vec2(0.5), size - 0.5)); }
vec4 sm(vec2 p) {
    float r = (0.5 + smoothness * 0.6) * pxu();
    return (tap(p) * 2.0 + tap(p + vec2(r, 0.0)) + tap(p - vec2(r, 0.0)) + tap(p + vec2(0.0, r)) + tap(p - vec2(0.0, r))) / 6.0;
}
float lum(vec4 s) { return s.a > 0.0 ? dot(s.rgb / s.a, vec3(0.2126, 0.7152, 0.0722)) : 0.0; }
float sl(vec2 p) { return lum(sm(p)); }
vec4 sk_main(vec2 coord) {
    float e = (1.5 + smoothness * 0.25) * pxu();
    float l0 = sl(coord);
    vec2 g = vec2(sl(coord + vec2(e, 0.0)) - sl(coord - vec2(e, 0.0)), sl(coord + vec2(0.0, e)) - sl(coord - vec2(0.0, e)));
    float m = 0.0;
    if (reactor > 2.5) m = clamp(length(g) * 6.0, 0.0, 1.0);
    else if (reactor > 1.5) m = clamp(abs(l0 - 0.5) * 2.0, 0.0, 1.0);
    else if (reactor > 0.5) m = clamp(abs(lum(sk_image(coord)) - l0) * 5.0, 0.0, 1.0);
    else m = l0;
    float k = clamp(completion, 0.0, 1.0);
    float span = max(blendSpan, 0.01);
    float T = k * (1.0 + span) - span;
    float vis = sk_smoothstep(T, T + span, m);
    if (vis <= 0.0) return vec4(0.0);
    float gl = length(g);
    vec2 dir = gl > 1e-5 ? g / gl : vec2(0.0);
    if (warpDirection > 1.5) dir = vec2(-dir.y, dir.x);
    else if (warpDirection > 0.5) dir *= (l0 > 0.5 ? 1.0 : -1.0);
    float amt = warpAmount * pxu() * (k + 1.5 * (1.0 - vis)) * clamp(gl * 15.0, 0.35, 1.0);
    vec4 col = sk_image(clamp(coord - dir * amt, vec2(0.5), size - 0.5));
    return col * vis;
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    completion = p_completion;
    reactor = p_reactor;
    smoothness = p_smoothness;
    warpAmount = p_warpAmount;
    warpDirection = p_warpDirection;
    blendSpan = p_blendSpan;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
