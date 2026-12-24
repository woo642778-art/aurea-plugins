// Neurons Texture - ported to AUREA GLSL from SkSL.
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
float scale;
float webWidth;
float pulseSpeed;
vec4 color1;
vec4 color2;
float blend;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
float sk_pow(float x, float y) { return x <= 0.0 ? 0.0 : x == 1.0 ? 1.0 : min(pow(x, y), 1e18); }
vec2 sk_pow(vec2 x, vec2 y) { return vec2(sk_pow(x.x, y.x), sk_pow(x.y, y.y)); }
vec3 sk_pow(vec3 x, vec3 y) { return vec3(sk_pow(x.xy, y.xy), sk_pow(x.z, y.z)); }
vec4 sk_pow(vec4 x, vec4 y) { return vec4(sk_pow(x.xy, y.xy), sk_pow(x.zw, y.zw)); }










float hash21(vec2 p) {
    vec3 p3 = fract((vec3(p.xyx) + vec3(29.3, 61.7, 29.3)) * 0.1031);
    p3 += dot(p3, p3.yzx + 33.33);
    return fract((p3.x + p3.y) * p3.z);
}

vec2 hash22(vec2 p) {
    vec3 p3 = fract((vec3(p.xyx) + vec3(17.31, 41.17, 17.31)) * vec3(0.1031, 0.1030, 0.0973));
    p3 += dot(p3, p3.yzx + 33.33);
    return fract((p3.xx + p3.yz) * p3.zy);
}

vec2 grad2(vec2 i) {
    float a = hash21(i) * 6.2831853;
    return vec2(cos(a), sin(a));
}

float gnoise(vec2 p) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    vec2 u = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
    float n00 = dot(grad2(i), f);
    float n10 = dot(grad2(i + vec2(1.0, 0.0)), f - vec2(1.0, 0.0));
    float n01 = dot(grad2(i + vec2(0.0, 1.0)), f - vec2(0.0, 1.0));
    float n11 = dot(grad2(i + vec2(1.0, 1.0)), f - vec2(1.0, 1.0));
    return mix(mix(n00, n10, u.x), mix(n01, n11, u.x), u.y);
}

vec2 neuronPos(vec2 cell, float t) {
    vec2 h = hash22(cell);
    return 0.5 + 0.36 * sin(t * 0.32 + 6.2831853 * h + vec2(0.0, 1.7));
}

vec3 evalNeuralLayer(vec2 p, float t, float wScale) {
    vec2 warp = vec2(
        gnoise(p * 1.25 + vec2(t * 0.08, -t * 0.06)),
        gnoise(p * 1.25 + vec2(6.3, 2.7) + vec2(-t * 0.07, t * 0.09))
    );
    vec2 wp = p + warp * 0.32;
    vec2 n = floor(wp);
    vec2 f = fract(wp);

    float md = 8.0;
    vec2 mr = vec2(0.0);
    vec2 mg = vec2(0.0);
    for (int y = -1; y <= 1; y++) {
        for (int x = -1; x <= 1; x++) {
            vec2 g = vec2(float(x), float(y));
            vec2 o = neuronPos(n + g, t);
            vec2 r = g + o - f;
            float d = dot(r, r);
            if (d < md) {
                md = d;
                mr = r;
                mg = g;
            }
        }
    }

    float dEdge = 8.0;
    for (int y = -1; y <= 1; y++) {
        for (int x = -1; x <= 1; x++) {
            vec2 g = mg + vec2(float(x), float(y));
            vec2 o = neuronPos(n + g, t);
            vec2 r = g + o - f;
            vec2 diff = r - mr;
            float dl = dot(diff, diff);
            if (dl > 1e-5) {
                float ed = dot(0.5 * (mr + r), diff / sqrt(dl));
                dEdge = min(dEdge, ed);
            }
        }
    }

    float d1 = sqrt(max(md, 0.0));
    vec2 cid = n + mg;
    vec2 ch = hash22(cid + vec2(11.3, 4.9));

    float w = 0.042 * max(wScale, 0.1);
    float axonCore = 1.0 - sk_smoothstep(w * 0.25, w * 1.45, dEdge);
    float axonGlow = exp(-dEdge / max(w * 2.8, 0.02)) * 0.58;

    float ang = (dot(mr, mr) > 1e-10) ? atan(mr.y, mr.x) : 0.0;
    float branches = 2.0 + floor(ch.x * 3.0);
    float curve = ang * branches + ch.y * 6.2831853 + d1 * 3.8 * (ch.x > 0.5 ? 1.0 : -1.0);
    float branchDist = abs(sin(curve)) * max(d1, 0.08);
    float dendrite = exp(-branchDist / max(w * 1.15, 0.015)) * sk_smoothstep(0.62, 0.06, d1) * 0.85;

    float somaRadius = 0.08 + 0.045 * ch.y;
    float somaCore = exp(-d1 * d1 / max(somaRadius * somaRadius * 0.45, 1e-4));
    float somaHalo = exp(-d1 / max(somaRadius * 2.4, 0.02)) * 0.55;

    float firePhase = ch.x * 6.2831853;
    float radialPulse = sk_pow(max(0.5 + 0.5 * sin(d1 * 10.5 - t * 3.2 + firePhase), 1e-5), 4.0);
    float globalWave = sk_pow(max(0.5 + 0.5 * sin(dot(wp, vec2(1.4, -1.1)) + warp.x * 3.2 - t * 2.4), 1e-5), 3.0);
    float somaFire = 0.55 + 0.65 * sk_pow(max(0.5 + 0.5 * sin(-t * 3.2 + firePhase), 1e-5), 2.5);

    float web = clamp(axonCore + axonGlow + dendrite, 0.0, 1.5);
    float pulse = clamp((axonCore * 0.9 + axonGlow * 0.55) * globalWave + dendrite * radialPulse + somaCore * somaFire, 0.0, 1.8);
    float soma = somaCore * 1.2 + somaHalo;
    return vec3(web, soma, pulse);
}

vec4 sk_main(vec2 coord) {
    vec4 src = sk_image(coord);
    float m = max(min(size.x, size.y), 1.0);
    vec2 uv = (coord - 0.5 * size) / m;
    vec2 p = uv * max(scale, 0.5);
    float t = time * pulseSpeed;

    vec3 front = evalNeuralLayer(p, t, webWidth);
    mat2 rot = mat2(0.8, -0.6, 0.6, 0.8);
    vec3 back = evalNeuralLayer(rot * p * 1.65 + vec2(7.1, 3.4), t * 0.85 + 1.7, webWidth * 0.72);

    vec3 c1 = vec3(color1.rgb);
    vec3 c2 = vec3(color2.rgb);
    vec3 cMid = mix(c2, c1, 0.42);
    vec3 cHot = min(c1 * 1.35 + vec3(0.45), vec3(1.0));

    vec3 texCol = c2;
    texCol += cMid * clamp(back.x * 0.38 + back.y * 0.28 + back.z * 0.25, 0.0, 1.0);
    texCol = mix(texCol, c1, clamp(front.x * 0.68 + front.y * 0.42, 0.0, 1.0));
    texCol += cHot * clamp(front.z * 0.72 + front.y * 0.35, 0.0, 1.2);
    texCol = clamp(texCol, 0.0, 1.0);

    float a = float(src.a);
    vec3 srcRgb = a > 1e-5 ? vec3(src.rgb) / a : vec3(0.0);
    vec3 outRgb = mix(srcRgb, texCol, blend);
    return vec4(vec3(outRgb * a), float(a));
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    scale = p_scale;
    webWidth = p_webWidth;
    pulseSpeed = p_pulseSpeed;
    color1 = p_color1;
    color2 = p_color2;
    blend = p_blend;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
