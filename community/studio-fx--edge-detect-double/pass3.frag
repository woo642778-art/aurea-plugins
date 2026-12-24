// Double Edge Detect - ported to AUREA GLSL from SkSL.
// Source: AbsentMotion team (Studio FX). Licence: CC BY 4.0. Changes: automatic SkSL to GLSL port, AUREA inputs.
float sk_saturate(float x) { return clamp(x, 0.0, 1.0); }
vec2 sk_saturate(vec2 x) { return clamp(x, 0.0, 1.0); }
vec3 sk_saturate(vec3 x) { return clamp(x, 0.0, 1.0); }
vec4 sk_saturate(vec4 x) { return clamp(x, 0.0, 1.0); }
vec4 sk_layer(vec2 p) {
    vec4 c = textureLod(aurea_source, p / aurea.region.zw, 0.0);
    return vec4(c.rgb * c.a, c.a);
}

vec4 screen;
vec4 sk_preBlur(vec2 p) { return textureLod(t0_preBlur, p / aurea.region.zw, 0.0); }
vec2 size;
float edgeWidth;
float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }

vec3 fetchBlur(vec2 p, vec2 maxC) {
    vec4 s = vec4(sk_preBlur(clamp(p, vec2(0.5), maxC)));
    float a = clamp(s.a, 0.0, 1.0);
    return a > 1e-5 ? clamp(s.rgb / a, 0.0, 1.0) : vec3(0.0);
}

vec4 sk_main(vec2 coord) {
    vec2 maxC = max(size - vec2(0.5), vec2(0.5));
    float dp = max(edgeWidth * 0.5 * pxu(), 1.0);
    vec3 tl = fetchBlur(coord + vec2(-dp, -dp), maxC);
    vec3 tc = fetchBlur(coord + vec2(0.0, -dp), maxC);
    vec3 tr = fetchBlur(coord + vec2(dp, -dp), maxC);
    vec3 ml = fetchBlur(coord + vec2(-dp, 0.0), maxC);
    vec3 mr = fetchBlur(coord + vec2(dp, 0.0), maxC);
    vec3 bl = fetchBlur(coord + vec2(-dp, dp), maxC);
    vec3 bc = fetchBlur(coord + vec2(0.0, dp), maxC);
    vec3 br = fetchBlur(coord + vec2(dp, dp), maxC);
    vec3 gx = -tl - 2.0 * ml - bl + tr + 2.0 * mr + br;
    vec3 gy = -tl - 2.0 * tc - tr + bl + 2.0 * bc + br;
    float mag = sqrt(dot(gx, gx) + dot(gy, gy)) * 0.28;
    float ridge = clamp(1.0 - exp(-mag * 2.2), 0.0, 1.0);
    return vec4(ridge, ridge, ridge, 1.0);
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    edgeWidth = p_edgeWidth;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    return clamp(r, 0.0, 1.0);
}
