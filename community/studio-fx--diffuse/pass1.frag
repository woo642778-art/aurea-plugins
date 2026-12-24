// Stipple Diffuse - ported to AUREA GLSL from SkSL.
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
float radius;
float aspectX;
float aspectY;
float distribution;
float wrapMode;
float animate;
float seed;
float mixAmount;
float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }

vec2 hash22(vec2 p) {
    vec3 p3 = fract(vec3(p.xyx) * vec3(0.1031, 0.1030, 0.0973));
    p3 += dot(p3, p3.yzx + 33.33);
    return fract((p3.xx + p3.yz) * p3.zy);
}

vec2 wrapCoord(vec2 p, vec2 s, float mode) {
    vec2 safeS = max(s, vec2(1.0));
    vec2 maxP = max(safeS - 0.5, vec2(0.5));
    if (mode < 0.5) {
        vec2 u = p / safeS;
        vec2 m = 1.0 - abs(mod(u, 2.0) - 1.0);
        return clamp(m * safeS, vec2(0.5), maxP);
    }
    if (mode < 1.5) {
        return clamp(p, vec2(0.5), maxP);
    }
    vec2 t = fract(p / safeS);
    return clamp(t * safeS, vec2(0.5), maxP);
}

vec3 toRgb(vec4 c) {
    float a = float(c.a);
    return a > 1e-5 ? vec3(c.rgb) / a : vec3(0.0);
}

vec4 wholePicture(vec2 coord) {
    vec2 maxP = max(size - 0.5, vec2(0.5));
    vec4 orig = sk_image(clamp(coord, vec2(0.5), maxP));
    float origA = float(orig.a);
    vec3 origRgb = toRgb(orig);

    float frameStep = animate > 0.5 ? floor(time * 24.0) : 0.0;
    float s = mod(seed * 37.13 + frameStep * 19.73, 4096.0);
    vec2 cell = floor(coord / max(pxu(), 0.5));
    vec2 h = hash22(mod(cell + vec2(s * 1.37, s * 2.91), 4096.0));

    vec2 offset = vec2(0.0);
    if (distribution < 0.5) {
        float ang = h.x * 6.2831853;
        float r = sqrt(max(h.y, 0.0));
        offset = vec2(cos(ang), sin(ang)) * r;
    } else if (distribution < 1.5) {
        float ang = h.x * 6.2831853;
        float r = min(sqrt(-2.0 * log(max(h.y, 1e-4))) * 0.45, 1.65);
        offset = vec2(cos(ang), sin(ang)) * r;
    } else {
        offset = h * 2.0 - 1.0;
    }

    vec2 disp = offset * vec2(aspectX, aspectY) * radius * pxu();
    vec2 sp = wrapCoord(coord + disp, size, wrapMode);
    vec4 samp = sk_image(sp);
    float sampA = float(samp.a);
    vec3 sampRgb = toRgb(samp);

    float outA = mix(origA, sampA, mixAmount);
    vec3 outPremul = mix(origRgb * origA, sampRgb * sampA, mixAmount);
    vec3 resRgb = outA > 1e-5 ? clamp(outPremul / outA, 0.0, 1.0) : vec3(0.0);
    return vec4(vec3(resRgb * clamp(outA, 0.0, 1.0)), float(clamp(outA, 0.0, 1.0)));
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
    radius = p_radius;
    aspectX = p_aspectX;
    aspectY = p_aspectY;
    distribution = p_distribution;
    wrapMode = p_wrapMode;
    animate = p_animate;
    seed = p_seed;
    mixAmount = p_mixAmount;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
