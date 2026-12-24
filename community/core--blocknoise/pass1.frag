// Block Noise - ported to AUREA GLSL from SkSL.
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
vec2 layer;
float time;
float blockSize;
vec2 stretch;
float strength;
float mono;
float freeze;
float extremes;
vec2 offset;
float overshoot;
float seed;
float blending;
float hash13(vec3 p) {
    p = fract(p * 0.1031);
    p += dot(p, p.zyx + 31.32);
    return fract((p.x + p.y) * p.z);
}
vec4 sk_main(vec2 coord) {
    vec4 src = sk_image(coord);
    if (src.a <= 0.0) return src;
    vec2 dims = max(abs(stretch), vec2(0.01)) * max(blockSize, 1.0) * layer / 150.0;
    vec2 n = floor((floor((coord - size * 0.5 - offset) / dims) + 0.5) * max(blockSize, 1.0));
    float frame = freeze > 0.5 ? 0.0 : floor(time * 24.0);
    vec3 k = vec3(n, frame + seed * 101.0);
    vec3 v = vec3(hash13(k), hash13(k + 19.7), hash13(k + 41.3));
    if (mono > 0.5) v = v.xxx;
    if (extremes > 0.5) v = step(0.5, v);
    vec3 base = vec3(src.rgb) / float(src.a);
    float amount = clamp(strength, 0.0, 1.0);
    vec3 rgb = blending < 0.5 ? base + (v - 0.5) * overshoot * amount : base * mix(vec3(1.0), v * overshoot, amount);
    rgb = clamp(rgb, 0.0, 1.0);
    return vec4(vec3(rgb) * src.a, src.a);
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    layer = aurea.layer.xy;
    time = aurea.time.x;
    blockSize = p_blockSize;
    stretch = vec2(p_stretchX, p_stretchY);
    strength = p_strength;
    mono = p_mono;
    freeze = p_freeze;
    extremes = p_extremes;
    offset = vec2(p_offsetX, p_offsetY);
    overshoot = p_overshoot;
    seed = p_seed;
    blending = p_blending;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
