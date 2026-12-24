// Shake Dissolve - ported to AUREA GLSL from SkSL.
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
float completion;
float amplitude;
float frequency;
float tilt;
float zoom;
float rgbSplit;
float seed;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }











float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }

float ign(vec2 p) {
    return fract(52.9829189 * fract(dot(p, vec2(0.06711056, 0.00583715))));
}

vec2 mirrorCoord(vec2 p) {
    vec2 span = max(size - 1.0, vec2(1.0));
    vec2 q = abs(p - 0.5);
    q = mod(q, 2.0 * span);
    q = span - abs(q - span);
    return clamp(q + 0.5, vec2(0.5), max(size - 0.5, vec2(0.5)));
}

vec4 sampleSplit(vec2 p, vec2 rgbOff) {
    vec4 cR = sk_image(mirrorCoord(p + rgbOff));
    vec4 cG = sk_image(mirrorCoord(p));
    vec4 cB = sk_image(mirrorCoord(p - rgbOff));
    float a = max(float(cG.a), max(float(cR.a), float(cB.a)));
    return vec4(float(cR.r), float(cG.g), float(cB.b), a);
}

vec4 wholePicture(vec2 coord) {
    float t = clamp(completion, 0.0, 1.0);
    if (t <= 0.0001) {
        return sk_image(coord);
    }
    if (t >= 0.9999) {
        return vec4(0.0);
    }
    float peak = sin(3.1415926 * t);
    float phase = time * max(frequency, 0.1) * 6.2831853 + t * (max(frequency, 0.1) * 2.3 + 5.7) + seed * 1.6180339;
    float sx = sin(phase + 0.7) * 0.62 + sin(phase * 2.13 + 1.9) * 0.38;
    float sy = cos(phase * 1.17 + 0.4) * 0.62 + sin(phase * 2.57 + 2.6) * 0.38;
    float vx = cos(phase + 0.7) * 0.62 + cos(phase * 2.13 + 1.9) * 0.81;
    float vy = -sin(phase * 1.17 + 0.4) * 0.73 + cos(phase * 2.57 + 2.6) * 0.98;
    float rotWave = sin(phase * 0.83 + 1.1) * 0.65 + cos(phase * 1.91 + 0.5) * 0.35;
    float rotRad = radians(tilt) * rotWave * peak;
    float cs = cos(rotRad);
    float sn = sin(rotRad);
    float scale = 1.0 + clamp(zoom, 0.0, 1.0) * 0.65 * peak;
    vec2 c = size * 0.5;
    vec2 rel = (coord - c) / max(scale, 0.2);
    vec2 rotRel = vec2(rel.x * cs - rel.y * sn, rel.x * sn + rel.y * cs);
    vec2 shakeOff = vec2(sx, sy) * max(amplitude, 0.0) * peak * pxu();
    vec2 basePos = c + rotRel + shakeOff;
    vec2 velVec = vec2(vx, vy);
    float velLen = length(velVec);
    vec2 velDir = velLen > 1e-4 ? velVec / velLen : vec2(1.0, 0.0);
    float minDim = max(min(size.x, size.y), 1.0);
    vec2 radialDir = (coord - c) / max(minDim * 0.5, 1.0);
    vec2 rgbOff = (velDir * 0.72 + radialDir * 0.32) * max(rgbSplit, 0.0) * peak * pxu();
    vec2 blurStep = velDir * (max(amplitude, 0.0) * 0.38 * peak * pxu());
    float fadeOut = 1.0 - sk_smoothstep(0.16, 0.98, t);
    float jitter = ign(coord) - 0.5;
    vec4 acc = vec4(0.0);
    for (int i = 0; i < 5; i++) {
        float k = ((float(i) + 0.5 + jitter) / 5.0 - 0.5) * 2.0;
        acc += sampleSplit(basePos + blurStep * k, rgbOff);
    }
    return vec4((acc / 5.0) * fadeOut);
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
    completion = p_completion;
    amplitude = p_amplitude;
    frequency = p_frequency;
    tilt = p_tilt;
    zoom = p_zoom;
    rgbSplit = p_rgbSplit;
    seed = p_seed;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
