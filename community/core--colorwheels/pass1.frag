// Color Tune - ported to AUREA GLSL from SkSL.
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
float liftHue;
float liftAmount;
float liftLevel;
float gammaHue;
float gammaAmount;
float gammaLevel;
float gainHue;
float gainAmount;
float gainLevel;
float offsetHue;
float offsetAmount;
float offsetLevel;
float style;
float sk_pow(float x, float y) { return x <= 0.0 ? 0.0 : x == 1.0 ? 1.0 : min(pow(x, y), 1e18); }
vec2 sk_pow(vec2 x, vec2 y) { return vec2(sk_pow(x.x, y.x), sk_pow(x.y, y.y)); }
vec3 sk_pow(vec3 x, vec3 y) { return vec3(sk_pow(x.xy, y.xy), sk_pow(x.z, y.z)); }
vec4 sk_pow(vec4 x, vec4 y) { return vec4(sk_pow(x.xy, y.xy), sk_pow(x.zw, y.zw)); }
















float luma(vec3 c) { return dot(c, vec3(0.2126, 0.7152, 0.0722)); }
vec3 chroma(float hue) {
    vec3 k = clamp(abs(fract(hue / 360.0 + vec3(1.0, 2.0 / 3.0, 1.0 / 3.0)) * 6.0 - 3.0) - 1.0, 0.0, 1.0);
    return k - luma(k);
}
vec3 chroma6(float hue) {
    vec3 k = clamp(abs(fract(hue / 360.0 + vec3(1.0, 2.0 / 3.0, 1.0 / 3.0)) * 6.0 - 3.0) - 1.0, 0.0, 1.0);
    return k - dot(k, vec3(0.299, 0.587, 0.114));
}
vec3 wheel(vec3 o, float hue, float amount, float level, float weight) {
    return o + (level + 0.5 * amount * chroma6(hue)) * weight;
}
vec4 sk_main(vec2 coord) {
    vec4 c = sk_image(coord);
    if (c.a <= 0.0) return c;
    vec3 base = vec3(c.rgb) / float(c.a);
    if (style > 0.5) {
        vec3 o = base;
        float y = clamp(dot(o, vec3(0.299, 0.587, 0.114)), 0.0, 1.0);
        o = wheel(o, gainHue, gainAmount, gainLevel, y * y);
        y = clamp(dot(o, vec3(0.299, 0.587, 0.114)), 0.0, 1.0);
        o = wheel(o, gammaHue, gammaAmount, gammaLevel, style > 1.5 ? 3.64 * (y - 0.5) * (y - 0.5) : 4.0 * y * (1.0 - y));
        y = clamp(dot(o, vec3(0.299, 0.587, 0.114)), 0.0, 1.0);
        o = wheel(o, liftHue, liftAmount, liftLevel, (1.0 - y) * (1.0 - y));
        o = wheel(o, offsetHue, offsetAmount, offsetLevel, 1.0);
        return vec4(vec3(clamp(o, 0.0, 1.0)) * c.a, c.a);
    }
    vec3 lift = 0.5 * chroma(liftHue) * liftAmount + liftLevel;
    vec3 gain = 1.0 + chroma(gainHue) * gainAmount + gainLevel;
    vec3 gamma = max(1.0 + chroma(gammaHue) * gammaAmount + gammaLevel, vec3(0.01));
    vec3 rgb = sk_pow(max(gain * (base + lift * (1.0 - base)), 0.0), 1.0 / gamma);
    rgb += 0.5 * chroma(offsetHue) * offsetAmount + offsetLevel;
    return vec4(vec3(clamp(rgb, 0.0, 1.0)) * c.a, c.a);
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    liftHue = degrees(p_liftHue);
    liftAmount = p_liftAmount;
    liftLevel = p_liftLevel;
    gammaHue = degrees(p_gammaHue);
    gammaAmount = p_gammaAmount;
    gammaLevel = p_gammaLevel;
    gainHue = degrees(p_gainHue);
    gainAmount = p_gainAmount;
    gainLevel = p_gainLevel;
    offsetHue = degrees(p_offsetHue);
    offsetAmount = p_offsetAmount;
    offsetLevel = p_offsetLevel;
    style = p_style;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
