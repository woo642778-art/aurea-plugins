// Band Pass Filter - ported to AUREA GLSL from SkSL.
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
vec4 sk_innerBlur(vec2 p) { return textureLod(t0_innerBlur, p / aurea.region.zw, 0.0); }
vec4 sk_outerBlur(vec2 p) { return textureLod(t0_outerBlur, p / aurea.region.zw, 0.0); }
float gain;
float offset;
float monochrome;
float mixAmount;
vec4 sk_main(vec2 coord) {
    vec4 orig = vec4(sk_image(coord));
    float origA = clamp(orig.a, 0.0, 1.0);
    if (origA < 1e-5) {
        return vec4(0.0);
    }
    vec4 inS = vec4(sk_innerBlur(coord));
    vec4 outS = vec4(sk_outerBlur(coord));
    float inA = clamp(inS.a, 0.0, 1.0);
    float outA = clamp(outS.a, 0.0, 1.0);
    vec3 inRgb = inA > 1e-5 ? clamp(inS.rgb / inA, 0.0, 1.0) : vec3(0.0);
    vec3 outRgb = outA > 1e-5 ? clamp(outS.rgb / outA, 0.0, 1.0) : vec3(0.0);
    vec3 diff = (inRgb - outRgb) * gain;
    if (monochrome > 0.5) {
        float mono = dot(diff, vec3(0.2126, 0.7152, 0.0722));
        diff = vec3(mono);
    }
    vec3 bp = clamp(diff + vec3(offset), 0.0, 1.0);
    vec4 res = vec4(bp * origA, origA);
    return vec4(mix(orig, res, clamp(mixAmount, 0.0, 1.0)));
}

vec4 aurea_main(vec2 uv) {
    gain = p_gain;
    offset = p_offset;
    monochrome = p_monochrome;
    mixAmount = p_mixAmount;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
