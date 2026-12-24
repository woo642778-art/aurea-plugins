// Edge Rays Dissolve - ported to AUREA GLSL from SkSL.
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
float completion;
float edgeThreshold;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }





float pxu() { return max(min(screen.z, screen.w), 1.0) * 2.0 / 1080.0; }

float sampleLum(vec2 p) {
    vec4 c = sk_image(clamp(p, vec2(0.5), size - 0.5));
    return dot(vec3(c.rgb), vec3(0.299, 0.587, 0.114)) + float(c.a) * 0.15;
}

vec4 sk_main(vec2 coord) {
    if (completion <= 0.001 || completion >= 0.999) {
        return vec4(0.0, 0.0, 0.0, 1.0);
    }
    float stepPx = max(pxu() * 0.5, 0.75);
    float tl = sampleLum(coord + vec2(-stepPx, -stepPx));
    float tc = sampleLum(coord + vec2(0.0, -stepPx));
    float tr = sampleLum(coord + vec2(stepPx, -stepPx));
    float ml = sampleLum(coord + vec2(-stepPx, 0.0));
    float mr = sampleLum(coord + vec2(stepPx, 0.0));
    float bl = sampleLum(coord + vec2(-stepPx, stepPx));
    float bc = sampleLum(coord + vec2(0.0, stepPx));
    float br = sampleLum(coord + vec2(stepPx, stepPx));
    float gx = -tl - 2.0 * ml - bl + tr + 2.0 * mr + br;
    float gy = -tl - 2.0 * tc - tr + bl + 2.0 * bc + br;
    float mag = sqrt(gx * gx + gy * gy) * 0.5;
    float e = sk_smoothstep(edgeThreshold, min(edgeThreshold + 0.25, 1.0), mag);
    vec4 centerPx = sk_image(clamp(coord, vec2(0.5), size - 0.5));
    vec3 tint = mix(vec3(1.0), clamp(vec3(centerPx.rgb) / max(float(centerPx.a), 0.05), 0.0, 1.0), 0.35);
    return vec4(vec3(clamp(tint * e, 0.0, 1.0)), float(1.0));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    completion = p_completion;
    edgeThreshold = p_edgeThreshold;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    return clamp(r, 0.0, 1.0);
}
