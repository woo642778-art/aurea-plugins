// CMYK Halftone Dots - ported to AUREA GLSL from SkSL.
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
float amount;
float strength;
float black;
float angle;
float phase;
float style;
float alight;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
float sk_pow(float x, float y) { return x <= 0.0 ? 0.0 : x == 1.0 ? 1.0 : min(pow(x, y), 1e18); }
vec2 sk_pow(vec2 x, vec2 y) { return vec2(sk_pow(x.x, y.x), sk_pow(x.y, y.y)); }
vec3 sk_pow(vec3 x, vec3 y) { return vec3(sk_pow(x.xy, y.xy), sk_pow(x.z, y.z)); }
vec4 sk_pow(vec4 x, vec4 y) { return vec4(sk_pow(x.xy, y.xy), sk_pow(x.zw, y.zw)); }











vec4 inks(vec2 at) {
    vec4 c = sk_image(at);
    vec3 rgb = c.a > 0.0 ? vec3(c.rgb) / float(c.a) : vec3(1.0);
    vec3 cmy = 1.0 - rgb;
    float k = black * min(cmy.x, min(cmy.y, cmy.z));
    return vec4(style > 0.5 ? cmy : (cmy - k) / max(1.0 - k, 0.0001), k);
}
float screenDot(vec2 coord, float turn, int channel) {
    float cell = size.x / max(amount, 0.5);
    float a = radians(angle + turn);
    float cs = cos(a);
    float sn = sin(a);
    vec2 o = size * 0.5;
    vec2 p = coord - o;
    p = vec2(cs * p.x + sn * p.y, -sn * p.x + cs * p.y) / cell;
    float lead = alight > 0.5 ? 0.5 : 0.0;
    p += lead;
    float row = floor(p.y);
    p.x -= phase * row;
    vec2 m = vec2(floor(p.x) + 0.5, row + 0.5);
    vec2 back = (vec2(m.x + phase * row, m.y) - lead) * cell;
    vec2 at = o + vec2(cs * back.x - sn * back.y, sn * back.x + cs * back.y);
    if (alight > 0.5) {
        vec4 raw = sk_image(clamp(at, screen.xy + 0.5, screen.xy + screen.zw - 0.5));
        vec3 cmy = 1.0 - vec3(raw.rgb);
        float k = black * min(cmy.x, min(cmy.y, cmy.z));
        float rawV = channel == 3 ? k : (channel == 0 ? cmy.x - k : channel == 1 ? cmy.y - k : cmy.z - k) / max(1.0 - k, 0.0001);
        float v = clamp(rawV, 0.0, 1.0);
        float gain = strength <= 0.7 ? exp(3.0 * (strength - 0.5)) : min(1.822 + 2.6 * (strength - 0.7), 2.5);
        float rr = sqrt(max(v * gain - 0.455, 0.0) / 1.093) - 0.191;
        float w = max(0.20 * (1.0 - rr), 0.001);
        return (1.0 - sk_smoothstep(rr - w, rr + w, length(p - m))) * float(raw.a);
    }
    vec4 ink = inks(at);
    float v = channel == 0 ? ink.x : channel == 1 ? ink.y : channel == 2 ? ink.z : ink.w;
    float s = clamp(strength, 0.001, 0.999);
    if (style > 0.5) {
        float area = clamp(0.5 + 3.0 * (clamp(v, 0.0, 1.0) - s), 0.0, 1.0);
        float hard = area < 0.7854 ? sqrt(area / 3.14159265) : 0.5 + (area - 0.7854) / 0.2146 * 0.2072;
        return length(p - m) < hard ? 1.0 : 0.0;
    }
    float r = 0.7071 * sqrt(sk_pow(clamp(v, 0.0, 1.0), (1.0 - s) / s)) * cell;
    return clamp(r - length(p - m) * cell + 0.5, 0.0, 1.0);
}
vec4 sk_main(vec2 coord) {
    vec4 src = sk_image(coord);
    if (src.a <= 0.0) return src;
    float c = screenDot(coord, alight > 0.5 ? 15.0 : -30.0, 0);
    float m = screenDot(coord, alight > 0.5 ? 75.0 : 30.0, 1);
    float y = screenDot(coord, alight > 0.5 ? 0.0 : -45.0, 2);
    float k = black > 0.0 ? screenDot(coord, alight > 0.5 ? 45.0 : 0.0, 3) : 0.0;
    vec3 rgb = (1.0 - vec3(c, m, y)) * (1.0 - k);
    return vec4(vec3(rgb) * src.a, src.a);
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    time = aurea.time.x;
    amount = p_amount;
    strength = p_strength;
    black = p_black;
    angle = degrees(p_angle);
    phase = p_phase;
    style = p_style;
    alight = p_alight;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
