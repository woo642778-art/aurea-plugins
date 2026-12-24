// Chromatic Zoom Blur - ported to AUREA GLSL from SkSL.
// Source: AbsentMotion contributors. Licence: Apache-2.0. Changes: automatic SkSL to GLSL port, AUREA inputs.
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
float amount;
vec2 center;
float sampling;
float style;
vec4 screen;
vec2 band(vec2 c, vec2 d, float lo, float hi, float slope, int ch) {
    float sum = 0.0;
    float alpha = 0.0;
    float total = 0.0;
    for (int i = 0; i < 24; ++i) {
        float u = (float(i) + 0.5) / 24.0;
        float w = max(1.0 + slope * (u - 0.5), 0.0);
        vec4 v = sk_image(clamp(c + d * (1.0 + lo + (hi - lo) * u), screen.xy + 0.5, screen.xy + screen.zw - 0.5));
        sum += (ch == 0 ? float(v.r) : ch == 1 ? float(v.g) : float(v.b)) * w;
        alpha += float(v.a) * w;
        total += w;
    }
    return vec2(sum, alpha) / total;
}

vec4 sk_main(vec2 coord) {
    if (style > 0.5) {
        vec2 c = center * size;
        vec2 d = coord - c;
        float s = clamp(amount, 0.0, 1.9);
        vec2 r = band(c, d, 0.10 * s, 0.42 * s, -1.0, 0);
        vec2 g = band(c, d, -0.12 * s, 0.22 * s, 0.0, 1);
        vec2 b = band(c, d, -0.46 * s, 0.0, 1.5, 2);
        float a = max(r.y, max(g.y, b.y));
        float k = min(s / 0.1, 1.0);
        return vec4(vec3(min(vec3(r.x * (1.0 - 0.09 * k), g.x, b.x * (1.0 + 0.087 * k)), vec3(a))), float(a));
    }

    if (sampling > 0.5) {
        vec2 c = center * size;
        vec2 d = coord - c;
        float s = clamp(amount, 0.0, 1.9) * 4.54;
        vec3 shift = vec3(0.38, 0.11, -0.215);
        vec3 zoom = exp(s * shift);
        vec3 sum = vec3(0);
        float coverage = 0.0;
        for (int i = 0; i < 32; ++i) {
            float t = float(i) / 31.0 - 0.5365;
            vec3 factor = zoom * (1.0 + s * (vec3(t) + shift));
            vec4 r = sk_image(c + d * factor.r);
            vec4 g = sk_image(c + d * factor.g);
            vec4 b = sk_image(c + d * factor.b);
            sum += vec3(r.r, g.g, b.b);
            coverage += (float(r.a) + float(g.a) + float(b.a)) / 3.0;
        }
        float a = coverage / 32.0;
        return vec4(vec3(min(sum / 32.0, vec3(a))), float(a));
    }

    vec2 c = center * size;
    vec2 d = coord - c;
    float s = clamp(amount, 0.0, 1.9);
    vec4 sum = vec4(0);
    vec4 weight = vec4(0);
    for (int i = 0; i < 48; ++i) {
        float t = float(i) / 47.0;
        vec4 w = vec4(t, 1.0 - abs(2.0 * t - 1.0), 1.0 - t, 1.0);
        sum += vec4(sk_image(c + d * (1.0 + s * (t - 0.5)))) * w;
        weight += w;
    }
    vec4 result = sum / weight;
    return vec4(vec3(min(result.rgb, vec3(result.a))), float(result.a));
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    amount = p_amount;
    center = p_center;
    sampling = p_sampling;
    style = p_style;
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
