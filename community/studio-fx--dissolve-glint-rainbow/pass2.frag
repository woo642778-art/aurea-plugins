// Rainbow Glint Dissolve - ported to AUREA GLSL from SkSL.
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
vec4 sk_brights(vec2 p) { return textureLod(t0_brights, p / aurea.region.zw, 0.0); }
vec2 size;
float completion;
float rayCount;
float rayLength;
float angle;
float spectrumCycles;
float colorPhase;
float sk_pow(float x, float y) { return x <= 0.0 ? 0.0 : x == 1.0 ? 1.0 : min(pow(x, y), 1e18); }
vec2 sk_pow(vec2 x, vec2 y) { return vec2(sk_pow(x.x, y.x), sk_pow(x.y, y.y)); }
vec3 sk_pow(vec3 x, vec3 y) { return vec3(sk_pow(x.xy, y.xy), sk_pow(x.z, y.z)); }
vec4 sk_pow(vec4 x, vec4 y) { return vec4(sk_pow(x.xy, y.xy), sk_pow(x.zw, y.zw)); }









float pxu() { return max(min(screen.z, screen.w), 1.0) * 4.0 / 1080.0; }

vec3 rainbowColor(float phase) {
    vec3 c = 0.5 + 0.5 * cos(6.2831853 * phase + vec3(0.0, 2.0943951, 4.1887902));
    return clamp((c - 0.1) * 1.22, 0.0, 1.0);
}

vec4 sk_main(vec2 coord) {
    if (completion <= 0.001 || completion >= 0.999) {
        return vec4(0.0, 0.0, 0.0, 1.0);
    }
    float t = clamp(completion, 0.0, 1.0);
    float peak = sin(t * 3.14159265);
    int count = rayCount < 0.5 ? 4 : (rayCount < 1.5 ? 6 : 8);
    float stepAng = 6.2831853 / float(count);
    float baseAng = radians(angle);
    float lenPx = rayLength * peak * pxu() * 0.25;
    float centerE = float(sk_brights(clamp(coord, vec2(0.5), size - 0.5)).r);
    vec3 accum = vec3(centerE) * 0.75;
    float wSum = 0.75;
    for (int r = 0; r < 8; r++) {
        if (r >= count) {
            break;
        }
        float ang = baseAng + float(r) * stepAng;
        vec2 dir = vec2(cos(ang), sin(ang));
        for (int s = 1; s <= 7; s++) {
            float frac = float(s) / 7.0;
            vec2 p = clamp(coord + dir * (frac * lenPx), vec2(0.5), size - 0.5);
            float e = float(sk_brights(p).r);
            float w = sk_pow(max(1.0 - frac * 0.88, 1e-5), 1.6);
            vec3 spec = rainbowColor(frac * spectrumCycles + colorPhase);
            accum += spec * (e * w * 1.45);
            wSum += w;
        }
    }
    vec3 res = accum / max(wSum * 0.22, 1e-5);
    res = res / (vec3(1.0) + res * 0.4);
    return vec4(vec3(clamp(res, 0.0, 1.0)), float(1.0));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    completion = p_completion;
    rayCount = p_rayCount;
    rayLength = p_rayLength;
    angle = degrees(p_angle);
    spectrumCycles = p_spectrumCycles;
    colorPhase = p_colorPhase;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    return clamp(r, 0.0, 1.0);
}
