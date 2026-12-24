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

vec4 sk_image(vec2 p) { return sk_layer(p); }
vec4 screen;
vec4 sk_firstEdge(vec2 p) { return textureLod(t0_firstEdge, p / aurea.region.zw, 0.0); }
vec2 size;
float edgeWidth;
float brightness;
float threshold;
vec4 edgeColor;
vec4 bgColor;
float mixAmount;
float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }

float fetchRidge(vec2 p, vec2 maxC) {
    return float(sk_firstEdge(clamp(p, vec2(0.5), maxC)).r);
}

vec4 sk_main(vec2 coord) {
    vec4 orig = vec4(sk_image(coord));
    float origA = clamp(orig.a, 0.0, 1.0);
    if (origA < 1e-5) {
        return vec4(0.0);
    }
    vec2 maxC = max(size - vec2(0.5), vec2(0.5));
    float dp = max(edgeWidth * 0.45 * pxu(), 1.0);
    float tl = fetchRidge(coord + vec2(-dp, -dp), maxC);
    float tc = fetchRidge(coord + vec2(0.0, -dp), maxC);
    float tr = fetchRidge(coord + vec2(dp, -dp), maxC);
    float ml = fetchRidge(coord + vec2(-dp, 0.0), maxC);
    float mr = fetchRidge(coord + vec2(dp, 0.0), maxC);
    float bl = fetchRidge(coord + vec2(-dp, dp), maxC);
    float bc = fetchRidge(coord + vec2(0.0, dp), maxC);
    float br = fetchRidge(coord + vec2(dp, dp), maxC);
    float gx = -tl - 2.0 * ml - bl + tr + 2.0 * mr + br;
    float gy = -tl - 2.0 * tc - tr + bl + 2.0 * bc + br;
    float mag2 = length(vec2(gx, gy)) * 0.25;
    float d = clamp(max(mag2 - threshold, 0.0) * brightness, 0.0, 1.0);
    vec3 outRgb = mix(vec3(bgColor.rgb), vec3(edgeColor.rgb), d);
    vec4 res = vec4(clamp(outRgb, 0.0, 1.0) * origA, origA);
    return vec4(mix(orig, res, clamp(mixAmount, 0.0, 1.0)));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    edgeWidth = p_edgeWidth;
    brightness = p_brightness;
    threshold = p_threshold;
    edgeColor = p_edgeColor;
    bgColor = p_bgColor;
    mixAmount = p_mixAmount;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
