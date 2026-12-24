// Film Roll Transition - ported to AUREA GLSL from SkSL.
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
vec2 size;
float time;
float completion;
float direction;
float motionBlur;
float frameBarWidth;
float rollSpeed;
float gateGlint;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }










vec4 sampleFilm(vec2 tapUv, float axisU, float barW, float glint, float flicker) {
    if (axisU >= 0.0 && axisU <= 1.0) {
        vec2 p = clamp(tapUv * size, vec2(0.5), size - 0.5);
        vec4 c = sk_image(p);
        float edgeShade = sk_smoothstep(1.0, 0.96, axisU);
        vec3 rgb = vec3(c.rgb) * (flicker * (0.78 + 0.22 * edgeShade));
        float a = float(c.a);
        float gateLine = exp(-((1.0 - axisU) / 0.012) * ((1.0 - axisU) / 0.012)) * glint * 0.55;
        rgb = clamp(rgb + vec3(1.0, 0.96, 0.88) * gateLine * a, 0.0, 1.0);
        float outA = clamp(max(a, max(rgb.r, max(rgb.g, rgb.b))), 0.0, 1.0);
        return vec4(vec3(min(rgb, vec3(outA))), float(outA));
    }
    if (barW > 1e-4 && axisU > 1.0 && axisU <= 1.0 + barW) {
        float localB = (axisU - 1.0) / max(barW, 1e-4);
        float border1 = exp(-(localB / 0.14) * (localB / 0.14));
        float border2 = exp(-((1.0 - localB) / 0.14) * ((1.0 - localB) / 0.14));
        float glintVal = (border1 * 0.95 + border2 * 0.55) * glint * 0.65;
        vec3 barRgb = vec3(0.03, 0.025, 0.02) + vec3(0.95, 0.92, 0.85) * glintVal;
        barRgb = clamp(barRgb, 0.0, 1.0);
        return vec4(vec3(barRgb), float(1.0));
    }
    return vec4(0.0);
}

vec4 sk_main(vec2 coord) {
    if (completion <= 0.001) {
        return sk_image(coord);
    }
    if (completion >= 0.999) {
        return vec4(0.0);
    }
    float t = clamp(completion, 0.0, 1.0);
    float peak = sin(t * 3.14159265);
    vec2 uv = coord / max(size, vec2(1.0));
    float barW = frameBarWidth * 0.12;
    float sCurve = t * t * (3.0 - 2.0 * t);
    float baseProg = mix(t, sCurve, 0.55);
    float slip = 0.04 * sin(t * 6.2831853 * rollSpeed) * peak * peak;
    float prog = clamp(baseProg + slip, 0.0, 1.0);
    float shift = prog * (1.0 + barW);
    vec2 dirVec = vec2(0.0, -1.0);
    if (direction > 0.5 && direction < 1.5) {
        dirVec = vec2(0.0, 1.0);
    } else if (direction >= 1.5 && direction < 2.5) {
        dirVec = vec2(-1.0, 0.0);
    } else if (direction >= 2.5) {
        dirVec = vec2(1.0, 0.0);
    }
    vec2 srcUv = uv - dirVec * shift;
    float blurSpan = motionBlur * 0.15 * peak * (0.55 + 0.45 * rollSpeed);
    float flicker = 1.0 - 0.06 * peak + 0.05 * peak * sin(time * 36.0 + t * 24.0);
    vec4 accum = vec4(0.0);
    float wSum = 0.0;
    for (int i = -6; i <= 6; i++) {
        float fi = float(i) / 6.0;
        float w = exp(-1.2 * fi * fi);
        vec2 tapUv = srcUv + dirVec * (fi * blurSpan);
        float axisU = tapUv.y;
        if (direction > 0.5 && direction < 1.5) {
            axisU = 1.0 - tapUv.y;
        } else if (direction >= 1.5 && direction < 2.5) {
            axisU = tapUv.x;
        } else if (direction >= 2.5) {
            axisU = 1.0 - tapUv.x;
        }
        accum += vec4(sampleFilm(tapUv, axisU, barW, gateGlint * peak, flicker)) * w;
        wSum += w;
    }
    vec4 res = accum / max(wSum, 1e-5);
    float outA = clamp(res.a, 0.0, 1.0);
    vec3 outPremul = min(clamp(res.rgb, 0.0, 1.0), vec3(outA));
    return vec4(vec3(outPremul), float(outA));
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    completion = p_completion;
    direction = p_direction;
    motionBlur = p_motionBlur;
    frameBarWidth = p_frameBarWidth;
    rollSpeed = p_rollSpeed;
    gateGlint = p_gateGlint;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
