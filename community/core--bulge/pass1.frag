// Pinch/Bulge - ported to AUREA GLSL from SkSL.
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
vec4 screen;
float time;
vec2 center;
float amount;
float radius;
float reach;
float curve;
float sk_pow(float x, float y) { return x <= 0.0 ? 0.0 : x == 1.0 ? 1.0 : min(pow(x, y), 1e18); }
vec2 sk_pow(vec2 x, vec2 y) { return vec2(sk_pow(x.x, y.x), sk_pow(x.y, y.y)); }
vec3 sk_pow(vec3 x, vec3 y) { return vec3(sk_pow(x.xy, y.xy), sk_pow(x.z, y.z)); }
vec4 sk_pow(vec4 x, vec4 y) { return vec4(sk_pow(x.xy, y.xy), sk_pow(x.zw, y.zw)); }










vec4 sk_main(vec2 coord) {
    vec2 c = center * size;
    vec2 d = coord - c;
    float r = max(radius * (reach > 0.5 ? min(screen.z, screen.w) : min(size.x, size.y)), 0.0001);
    float a = curve > 0.5 ? clamp(amount, -4.0, 1.0) : clamp(amount, -1.0, 1.0);
    float len = length(d);
    if (curve > 0.5) {
        if (len >= r) return sk_image(coord);
        float u = len / r;
        if (a < 0.0) return sk_image(c + d / max(len, 0.0001) * (r * (u * u + (1.0 - u) * sk_pow(max(u, 0.0001), 1.0 + 0.75 * a))));
        float q = u * u;
        return sk_image(c + d * (1.0 - 0.75 * a * (1.0 - q * q * (3.0 - 2.0 * q))));
    }
    if (a < 0.0 && len < r) {
        float u = len / r;
        return sk_image(c + d / max(len, 0.0001) * (r * sk_pow(u, 1.0 + 0.77 * a * (1.0 - u))));
    }
    float t = clamp(1.0 - len / r, 0.0, 1.0);
    float k = max(1.0 - a * t * t, 0.0);
    k *= k;
    return sk_image(c + d * k * k);
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    time = aurea.time.x;
    center = p_center;
    amount = p_amount;
    radius = p_radius;
    reach = p_reach;
    curve = p_curve;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
