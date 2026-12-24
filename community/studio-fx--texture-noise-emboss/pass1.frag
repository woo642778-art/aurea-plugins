// Embossed Noise - ported to AUREA GLSL from SkSL.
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
float roughness;
float embossHeight;
float lightAngle;
float elevation;
float speed;
vec4 color;
float blendMode;
float blend;
float sk_pow(float x, float y) { return x <= 0.0 ? 0.0 : x == 1.0 ? 1.0 : min(pow(x, y), 1e18); }
vec2 sk_pow(vec2 x, vec2 y) { return vec2(sk_pow(x.x, y.x), sk_pow(x.y, y.y)); }
vec3 sk_pow(vec3 x, vec3 y) { return vec3(sk_pow(x.xy, y.xy), sk_pow(x.z, y.z)); }
vec4 sk_pow(vec4 x, vec4 y) { return vec4(sk_pow(x.xy, y.xy), sk_pow(x.zw, y.zw)); }













float hash21(vec2 p) {
    vec3 p3 = fract((vec3(p.xyx) + vec3(19.73, 43.17, 19.73)) * 0.1031);
    p3 += dot(p3, p3.yzx + 33.33);
    return fract((p3.x + p3.y) * p3.z);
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

float heightField(vec2 p, float t, float rough) {
    float gain = 0.25 + 0.52 * rough;
    float sum = 0.0;
    float amp = 0.55;
    float norm = 0.0;
    mat2 rot = mat2(0.8, -0.6, 0.6, 0.8);
    vec2 q = p;
    for (int i = 0; i < 5; i++) {
        float fi = float(i);
        vec2 drift = vec2(t * (0.14 + 0.04 * fi), -t * (0.11 - 0.03 * fi));
        sum += amp * gnoise(q + drift);
        norm += amp;
        q = rot * q * 2.04 + vec2(4.7, 2.3);
        amp *= gain;
    }
    return sum / max(norm, 1e-5);
}

float overlayCh(float b, float s) {
    return b < 0.5 ? (2.0 * b * s) : (1.0 - 2.0 * (1.0 - b) * (1.0 - s));
}

vec4 sk_main(vec2 coord) {
    vec4 src = sk_image(coord);
    float m = max(min(size.x, size.y), 1.0);
    vec2 uv = (coord - 0.5 * size) / m;
    vec2 p = uv * max(scale, 0.5);
    float t = time * speed;

    float eps = 0.012;
    float h = heightField(p, t, roughness);
    float hx = (heightField(p + vec2(eps, 0.0), t, roughness) - heightField(p - vec2(eps, 0.0), t, roughness)) / (2.0 * eps);
    float hy = (heightField(p + vec2(0.0, eps), t, roughness) - heightField(p - vec2(0.0, eps), t, roughness)) / (2.0 * eps);

    float relief = embossHeight * 1.45;
    vec3 nVec = vec3(-hx * relief, -hy * relief, 1.0);
    vec3 N = nVec / max(length(nVec), 1e-5);

    float az = radians(lightAngle);
    float el = radians(clamp(elevation, 5.0, 85.0));
    vec3 L = normalize(vec3(cos(az) * cos(el), sin(az) * cos(el), max(sin(el), 0.08)));
    vec3 H = normalize(L + vec3(0.0, 0.0, 1.0));
    vec3 fillL = normalize(vec3(-L.x, -L.y, 0.55));

    float diff = max(dot(N, L), 0.0);
    float fill = max(dot(N, fillL), 0.0) * 0.2;
    float spec = sk_pow(max(dot(N, H), 1e-5), 24.0) * 0.58;
    float ao = 0.62 + 0.38 * clamp(h * 0.85 + 0.5, 0.0, 1.0);

    vec3 baseCol = vec3(color.rgb);
    vec3 texCol = baseCol * (0.16 + 0.98 * diff + fill) * ao + mix(baseCol, vec3(1.0), 0.72) * spec;
    texCol = clamp(texCol, 0.0, 1.0);

    float a = float(src.a);
    vec3 srcRgb = a > 1e-5 ? vec3(src.rgb) / a : vec3(0.0);
    vec3 blended = texCol;
    if (blendMode > 0.5 && blendMode < 1.5) {
        blended = vec3(
            overlayCh(srcRgb.r, texCol.r),
            overlayCh(srcRgb.g, texCol.g),
            overlayCh(srcRgb.b, texCol.b)
        );
    } else if (blendMode >= 1.5 && blendMode < 2.5) {
        blended = vec3(
            overlayCh(texCol.r, srcRgb.r),
            overlayCh(texCol.g, srcRgb.g),
            overlayCh(texCol.b, srcRgb.b)
        );
    } else if (blendMode >= 2.5) {
        blended = srcRgb * texCol;
    }
    vec3 outRgb = mix(srcRgb, clamp(blended, 0.0, 1.0), blend);
    return vec4(vec3(outRgb * a), float(a));
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    scale = p_scale;
    roughness = p_roughness;
    embossHeight = p_embossHeight;
    lightAngle = degrees(p_lightAngle);
    elevation = p_elevation;
    speed = p_speed;
    color = p_color;
    blendMode = p_blendMode;
    blend = p_blend;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
