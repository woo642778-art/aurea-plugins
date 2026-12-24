// Pixel Tiles - ported to AUREA GLSL from SkSL.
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
float pattern;
float tone;
float tile;
float detail;
float levels;
float brightness;
float contrast;
vec4 foreground;
vec4 background;
float original;
float transparent;
vec2 offset;
float chaos;
float chaosAmount;
float seed;
float chaosSpeed;
float randomPattern;
float flip;
float scramble;
float alpha;
float hash13(vec3 p) {
    p = fract(p * 0.1031);
    p += dot(p, p.zyx + 31.32);
    return fract((p.x + p.y) * p.z);
}
float glyph(float n) {
    if (n < 0.5) return 11415.0;
    if (n < 1.5) return 29330.0;
    if (n < 2.5) return 18727.0;
    if (n < 3.5) return 23213.0;
    if (n < 4.5) return 23497.0;
    if (n < 5.5) return 29671.0;
    if (n < 6.5) return 23533.0;
    if (n < 7.5) return 31183.0;
    if (n < 8.5) return 31599.0;
    return 31727.0;
}
vec4 average(vec2 o, float s) {
    return (sk_image(o + s * vec2(0.25, 0.25)) + sk_image(o + s * vec2(0.75, 0.25)) + sk_image(o + s * vec2(0.25, 0.75)) + sk_image(o + s * vec2(0.75, 0.75))) * 0.25;
}
float ink(float kind, float v, vec2 u, vec2 cell, float d) {
    vec2 q = (floor(u * d) + 0.5) / d;
    if (kind < 0.5) return v > fract(0.5 + floor(u.x * d) * 0.7548776662 + floor(u.y * d) * 0.56984029) ? 1.0 : 0.0;
    if (kind < 1.5) {
        float x = floor(u.x * 5.0) - 1.0, y = floor(u.y * 7.0) - 1.0;
        if (v < 0.04 || x < 0.0 || x > 2.0 || y < 0.0 || y > 4.0) return 0.0;
        float bit = 14.0 - (y * 3.0 + x);
        return mod(floor(glyph(floor((v - 0.04) / 0.96 * 9.999)) / exp2(bit)), 2.0);
    }
    if (kind < 2.5) return abs(q.y - 0.5) * 2.0 < v ? 1.0 : 0.0;
    if (kind < 3.5) return length(q - 0.5) < 0.7072 * sqrt(v) ? 1.0 : 0.0;
    if (kind < 4.5) return abs(q.x - 0.5) * 2.0 < v ? 1.0 : 0.0;
    if (kind < 5.5) return hash13(vec3(floor(u * d) + cell * 17.0, seed)) < v ? 1.0 : 0.0;
    if (kind < 6.5) return fract(length(q - 0.5) * 2.0) < v ? 1.0 : 0.0;
    if (kind < 7.5) return v;
    if (kind < 8.5) return abs(q.x - q.y) < v ? 1.0 : 0.0;
    return abs(q.x + q.y - 1.0) < v ? 1.0 : 0.0;
}
vec4 sk_main(vec2 coord) {
    float s = max(tile, 1.0);
    float d = clamp(floor(detail + 0.5), 1.0, 64.0);
    vec2 p = (coord - offset) / s;
    vec2 cell = floor(p);
    vec2 u = p - cell;
    float kind = pattern;
    float flipped = 0.0;
    vec2 from = cell;
    if (chaos > 0.5) {
        float phase = chaosSpeed > 0.0 ? floor(time * chaosSpeed) : 0.0;
        vec3 key = vec3(cell, seed * 7.13 + phase * 3.17);
        if (hash13(key) < chaosAmount) {
            if (randomPattern > 0.5) kind = floor(hash13(key + 11.0) * 9.999);
            if (flip > 0.5) flipped = 1.0;
            if (scramble > 0.5) from = cell + floor((vec2(hash13(key + 23.0), hash13(key + 37.0)) - 0.5) * 9.0);
        }
    }
    vec4 c = average(from * s + offset, s);
    if (c.a <= 0.0) return mix(sk_image(coord), vec4(0.0), float(clamp(alpha, 0.0, 1.0)));
    vec3 rgb = vec3(c.rgb) / float(c.a);
    float v = tone < 0.5 ? dot(rgb, vec3(0.299, 0.587, 0.114)) : tone < 1.5 ? (rgb.r + rgb.g + rgb.b) / 3.0 : tone < 2.5 ? rgb.r : tone < 3.5 ? rgb.g : rgb.b;
    v = clamp((v - 0.5) * contrast + 0.5 + brightness, 0.0, 1.0);
    float n = max(floor(levels + 0.5), 2.0) - 1.0;
    v = floor(v * n + 0.5) / n;
    float k = ink(kind, v, u, cell, d);
    if (flipped > 0.5) k = 1.0 - k;
    vec4 fg = original > 0.5 ? vec4(vec3(rgb), 1.0) : vec4(foreground.rgb * foreground.a, foreground.a);
    vec4 bg = transparent > 0.5 ? vec4(0.0) : vec4(background.rgb * background.a, background.a);
    vec4 tiles = mix(bg, fg, float(k)) * c.a;
    return mix(sk_image(coord), tiles, float(clamp(alpha, 0.0, 1.0)));
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    pattern = p_pattern;
    tone = p_tone;
    tile = p_tile;
    detail = p_detail;
    levels = p_levels;
    brightness = p_brightness;
    contrast = p_contrast;
    foreground = p_foreground;
    background = p_background;
    original = p_original;
    transparent = p_transparent;
    offset = vec2(p_offsetX, p_offsetY);
    chaos = p_chaos;
    chaosAmount = p_chaosAmount;
    seed = p_seed;
    chaosSpeed = p_chaosSpeed;
    randomPattern = p_randomPattern;
    flip = p_flip;
    scramble = p_scramble;
    alpha = p_alpha;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
