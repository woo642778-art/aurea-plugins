// Star Glint - ported to AUREA GLSL from SkSL.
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
vec4 sk_bright(vec2 p) { return textureLod(t0_bright, p / aurea.region.zw, 0.0); }
vec2 size;
float rayLength;
float rayCount;
float rotation;
float rainbow;
float sk_pow(float x, float y) { return x <= 0.0 ? 0.0 : x == 1.0 ? 1.0 : min(pow(x, y), 1e18); }
vec2 sk_pow(vec2 x, vec2 y) { return vec2(sk_pow(x.x, y.x), sk_pow(x.y, y.y)); }
vec3 sk_pow(vec3 x, vec3 y) { return vec3(sk_pow(x.xy, y.xy), sk_pow(x.z, y.z)); }
vec4 sk_pow(vec4 x, vec4 y) { return vec4(sk_pow(x.xy, y.xy), sk_pow(x.zw, y.zw)); }







float pxu() { return max(min(screen.z, screen.w), 1.0) * 4.0 / 1080.0; }
vec4 sk_main(vec2 coord) {
    vec2 lo = vec2(0.5);
    vec2 hi = max(size - vec2(0.5), vec2(0.5));
    float n = rayCount < 0.5 ? 2.0 : (rayCount < 1.5 ? 4.0 : (rayCount < 2.5 ? 6.0 : 8.0));
    float stepsF = 48.0 / n;
    float maxDist = max(rayLength * pxu() / 4.0, 1.0);
    float baseAng = radians(rotation);
    float specAmt = clamp(rainbow, 0.0, 1.0);
    vec3 sum = vec3(0.0);
    float wSum = 0.0;
    for (int i = 0; i < 48; i++) {
        float fi = float(i);
        float rIdx = floor(fi / stepsF);
        float sIdx = fi - rIdx * stepsF;
        float ang = baseAng + rIdx * 6.2831853 / n;
        vec2 dir = vec2(cos(ang), sin(ang));
        float u = (sIdx + 0.5) / stepsF;
        float dist = sk_pow(max(u, 1e-5), 1.25) * maxDist;
        vec2 sp = clamp(coord + dir * dist, lo, hi);
        vec3 c = vec3(sk_bright(sp).rgb);
        float decay = exp(-2.7 * u) * (1.0 - u);
        vec3 spec = 0.5 + 0.5 * cos(6.2831853 * (u * 1.15 + rIdx / n + vec3(0.0, 0.3333, 0.6667)));
        vec3 tint = mix(vec3(1.0), spec * 1.35, specAmt);
        sum += c * tint * decay;
        wSum += decay;
    }
    float norm = max(wSum / n, 0.25);
    vec3 res = sum / norm;
    return vec4(vec3(res), float(1.0));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    rayLength = p_rayLength;
    rayCount = p_rayCount;
    rotation = degrees(p_rotation);
    rainbow = p_rainbow;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    return clamp(r, 0.0, 1.0);
}
