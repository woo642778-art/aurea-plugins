// Split Uneven - ported to AUREA GLSL from SkSL.
// Source: AbsentMotion team (Classic FX). Licence: CC BY 4.0. Changes: automatic SkSL to GLSL port, AUREA inputs.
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
vec2 pointA;
vec2 pointB;
float split1;
float split2;
vec4 sk_main(vec2 coord) {
    vec2 a = pointA * size;
    vec2 v = pointB * size - a;
    float L = max(length(v), 1.0);
    vec2 u = v / L;
    vec2 n = vec2(-u.y, u.x);
    vec2 h = coord - a;
    float t = dot(h, u) / L;
    float d = dot(h, n);
    if (t <= 0.0 || t >= 1.0) return sk_image(coord);
    float side = d >= 0.0 ? split1 : split2;
    float bow = sin(3.1415926 * t);
    float w = side / 100.0 * L * 0.25 * bow;
    float ad = abs(d);
    if (ad < w) return vec4(0.0);
    float other = (d >= 0.0 ? split2 : split1) / 100.0 * L * 0.25 * bow;
    float K = 2.0 * max(w, other) + w + 1.0;
    float src = ad;
    if (ad < K) src = (ad - w) * K / (K - w);
    vec2 p = a + u * t * L + n * sign(d) * src;
    return sk_image(clamp(p, vec2(0.5), size - 0.5)) * clamp(ad - w, 0.0, 1.0);
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    pointA = p_pointA;
    pointB = p_pointB;
    split1 = p_split1;
    split2 = p_split2;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
