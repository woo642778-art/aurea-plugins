// Raindrop Warp - ported to AUREA GLSL from SkSL.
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
float time;
float dropCount;
float amplitude;
float frequency;
float speed;
float specular;
float seed;
float wrap;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }











float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }

float hash1(float p) {
    p = fract(p * 0.1031);
    p *= p + 33.33;
    p *= p + p;
    return fract(p);
}

vec2 hash2(vec2 p) {
    vec3 p3 = fract(vec3(p.xyx) * vec3(0.1031, 0.1030, 0.0973));
    p3 += dot(p3, p3.yzx + 33.33);
    return fract((p3.xx + p3.yz) * p3.zy);
}

vec4 sampleWrapped(vec2 p) {
    vec2 s = max(size, vec2(1.0));
    if (wrap < 0.5) {
        if (p.x < -0.5 || p.x > s.x + 0.5 || p.y < -0.5 || p.y > s.y + 0.5) {
            return vec4(0.0);
        }
        vec2 mask = sk_smoothstep(-0.5, 0.5, p) * sk_smoothstep(-0.5, 0.5, s - p);
        return sk_image(clamp(p, vec2(0.5), s - 0.5)) * float(mask.x * mask.y);
    } else if (wrap < 1.5) {
        return sk_image(clamp(p, vec2(0.5), s - 0.5));
    } else if (wrap < 2.5) {
        vec2 q = fract(p / s) * s;
        return sk_image(clamp(q, vec2(0.5), s - 0.5));
    } else {
        vec2 m = mod(p / s, 2.0);
        vec2 r = 1.0 - abs(m - 1.0);
        return sk_image(clamp(r * s, vec2(0.5), s - 0.5));
    }
}

vec4 wholePicture(vec2 coord) {
    float small = max(min(size.x, size.y), 1.0);
    vec2 totalDisp = vec2(0.0);
    float k = frequency * 2.4;
    for (int i = 0; i < 16; i++) {
        float fi = float(i);
        if (fi >= dropCount) break;
        float period = 1.5 + 0.8 * hash1(fi * 3.17 + seed * 1.93);
        float phaseOff = fract(fi * 0.6180339 + 0.17 + hash1(seed * 4.13 + fi * 1.37) * 0.25);
        float tNorm = time * max(speed, 0.0) / period + phaseOff;
        float cycle = floor(tNorm);
        float age = fract(tNorm);
        vec2 centerUV = 0.12 + 0.76 * hash2(vec2(fi * 5.71 + seed * 11.3, cycle * 17.9 + seed * 2.7));
        vec2 d = (coord - centerUV * size) / small;
        float r = length(d);
        float waveR = age * 0.52;
        float dr = r - waveR;
        float env = exp(-dr * dr * 45.0) * sk_smoothstep(0.0, 0.08, age) * (1.0 - sk_smoothstep(0.55, 1.0, age)) * (1.0 / (1.0 + r * 3.0));
        float centerFade = sk_smoothstep(0.0, 0.025, r);
        float slope = cos(dr * k) * env * centerFade;
        vec2 dir = r > 1e-4 ? d / r : vec2(0.0);
        totalDisp += dir * slope;
    }
    vec2 p = coord - totalDisp * (amplitude * pxu());
    vec4 col = sampleWrapped(p);
    vec2 lightDir = normalize(vec2(-0.65, -0.75));
    float ndl = dot(totalDisp, lightDir);
    float spec = max(ndl, 0.0);
    float glint = (spec * spec * 0.85 + min(ndl, 0.0) * 0.12) * clamp(specular, 0.0, 1.0);
    col.rgb = clamp(col.rgb + vec3(glint) * col.a, vec3(0.0), vec3(col.a));
    return col;
}
vec4 sk_main(vec2 coord) {
    vec2 edge = clamp(min(coord, size - coord) + 0.5, 0.0, 1.0);
    if (edge.x * edge.y <= 0.0) return vec4(0.0);
    return vec4(wholePicture(coord)) * float(edge.x * edge.y);
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    time = aurea.time.x;
    dropCount = p_dropCount;
    amplitude = p_amplitude;
    frequency = p_frequency;
    speed = p_speed;
    specular = p_specular;
    seed = p_seed;
    wrap = p_wrap;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
