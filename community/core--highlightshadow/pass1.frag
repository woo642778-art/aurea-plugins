// Highlights and Shadows - ported to AUREA GLSL from SkSL.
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
float highlights;
float shadows;
float style;
float sk_pow(float x, float y) { return x <= 0.0 ? 0.0 : x == 1.0 ? 1.0 : min(pow(x, y), 1e18); }
vec2 sk_pow(vec2 x, vec2 y) { return vec2(sk_pow(x.x, y.x), sk_pow(x.y, y.y)); }
vec3 sk_pow(vec3 x, vec3 y) { return vec3(sk_pow(x.xy, y.xy), sk_pow(x.z, y.z)); }
vec4 sk_pow(vec4 x, vec4 y) { return vec4(sk_pow(x.xy, y.xy), sk_pow(x.zw, y.zw)); }






vec4 sk_main(vec2 coord)
{
    vec4 c = sk_image(coord);
    if (c.a <= 0.001) return vec4(0.0);
    vec3 col = c.rgb / c.a;
    float l = sk_saturate(dot(col, vec3(0.2126, 0.7152, 0.0722)));
    float hi = 1.89 * sk_pow(l, 3.5) * (1.0 - l);
    float lo = 1.89 * sk_pow(1.0 - l, 3.5) * l;
    vec3 outc = clamp(col + (highlights - 1.0) * hi + (shadows - 1.0) * lo, 0.0, 1.0);
    if (style > 0.5) {
        float y = clamp(dot(vec3(col), vec3(0.2126, 0.7152, 0.0722)), 0.0, 1.0);
        float p = 1.0 / max(2.0 - min(highlights, 1.0), 0.001);
        float om = max(1.0 - y, 0.0);
        float dh = clamp((1.0 - (sk_pow(om, p) - 0.78 * sk_pow(om, 2.0 * p))) - y, -1.0, 0.0);
        float s = clamp(shadows, 0.0, 2.0);
        float ds = (s - 1.0) * 1.85 * sk_pow(clamp(1.0 - y / 0.76, 0.0, 1.0), 2.6) * y;
        float o = y + dh + ds;
        vec3 kept = y > 0.0001 ? clamp(vec3(col) * max(o, 0.0) / y, 0.0, 1.0) : vec3(0.0);
        float w = clamp(max(highlights - 1.0, 0.0) * 1.2 * sk_pow(clamp((dot(kept, vec3(0.2126, 0.7152, 0.0722)) - 0.3) / 0.55, 0.0, 1.0), 2.5), 0.0, 1.0);
        outc = vec3(kept + (1.0 - kept) * w);
    }
    return vec4(outc * c.a, c.a);
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    highlights = p_highlights;
    shadows = p_shadows;
    style = p_style;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
