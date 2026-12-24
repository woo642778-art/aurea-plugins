// Circular Wipe - ported to AUREA GLSL from SkSL.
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
vec2 center;
float time;
float progress;
float rotation;
float ratio;
float softness;
float outside;
float reveal;
float automatic;
float seconds;
float border;
float borderOpacity;
vec4 borderColor;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }




float distanceAt(vec2 p) {
    float a = radians(rotation);
    vec2 q = vec2(cos(a)*p.x+sin(a)*p.y, -sin(a)*p.x+cos(a)*p.y);
    return length(vec2(q.x / ratio, q.y));
}
vec4 sk_main(vec2 coord) {
    vec4 src = sk_image(coord);
    float t = automatic > 0.5 ? clamp(time / max(.001, seconds), 0.0, 1.0) : clamp(progress, 0.0, 1.0);
    if (reveal > .5) t = 1.0 - t;
    if (t <= 0.0) return src;
    if (t >= 1.0) return vec4(0.0);
    vec2 c = center * size;
    float edge = max(max(distanceAt(-c), distanceAt(size-c)), max(distanceAt(vec2(size.x,0.0)-c), distanceAt(vec2(0.0,size.y)-c)));
    float radius = edge * (outside > .5 ? t : 1.0-t);
    float d = distanceAt(coord - c) - radius;
    float inside = 1.0 - sk_smoothstep(-max(.5, softness), max(.5, softness), d);
    float keep = outside > .5 ? 1.0 - inside : inside;
    float band = border > 0.0 ? (1.0 - sk_smoothstep(border*0.5, border*0.5+1.0, abs(d))) * borderOpacity : 0.0;
    return mix(src * keep, vec4(borderColor.rgb * src.a, borderColor.a * src.a), float(band));
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    center = vec2(p_centerX, p_centerY);
    time = aurea.time.x;
    progress = p_progress;
    rotation = degrees(p_rotation);
    ratio = p_ratio;
    softness = p_softness;
    outside = p_outside;
    reveal = p_reveal;
    automatic = p_automatic;
    seconds = p_seconds;
    border = p_border;
    borderOpacity = p_borderOpacity;
    borderColor = p_borderColor;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
