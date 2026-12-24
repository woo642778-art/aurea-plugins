// Halftone Dots - ported to AUREA GLSL from SkSL.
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
float cell;
float angle;
float strength;
float phase;
float style;
float colored;
float edgeStyle;
vec4 ink;
vec4 paper;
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













float luma(vec3 c) { return dot(c, vec3(0.2126, 0.7152, 0.0722)); }
vec4 sk_main(vec2 coord) {
    float a = radians(angle), cs = cos(a), sn = sin(a);
    float s = max(cell, 2);
    if (style > 0.5) {
        vec2 q = coord - size * 0.5;
        vec2 p = vec2(cs * q.x + sn * q.y, -sn * q.x + cs * q.y);
        float j0 = floor(p.y / s + 0.5);
        float near = 1e9;
        vec2 hit = vec2(0.0);
        for (int k = -1; k <= 1; k++) {
            if (edgeStyle > 0.5 && k != 0) continue;
            float j = j0 + float(k);
            float o = fract(edgeStyle > 0.5 ? -phase * mod(j, 2.0) : j * phase);
            vec2 m = vec2(o * s + floor(p.x / s - o + 0.5) * s, j * s);
            float d = distance(p, m);
            if (d < near) { near = d; hit = m; }
        }
        vec2 hc = vec2(cs * hit.x - sn * hit.y, sn * hit.x + cs * hit.y) + size * 0.5;
        vec2 hq = clamp(hc, screen.xy + 0.5, screen.xy + screen.zw - 0.5);
        vec2 hw = clamp(hq + 0.5, 0.0, 1.0) * clamp(size - hq + 0.5, 0.0, 1.0);
        vec4 raw = sk_image(edgeStyle > 0.5 ? clamp(hq, vec2(0.5), size - 0.5) : hc);
        vec4 c = aurea_unpremultiply(raw);
        vec4 here = sk_image(coord);
        float sensitivity = clamp(strength, 0.001, 0.999);
        float shade = sk_pow(clamp(float(luma(c.rgb)), 0.0, 1.0), sensitivity / (1.0 - sensitivity));
        float lw = edgeStyle > 0.5 ? float(luma(c.rgb)) * hw.x * hw.y + 1.0 - hw.x * hw.y : float(luma(c.rgb));
        float r = style > 1.5 ? s * (1.0 - lw - strength) : s * (0.5 - shade);
                float cover = float(style > 1.5 ? 1.0 - sk_smoothstep(r - 1.0, r + 1.0, near) : sk_saturate(r - near + 0.5)) * (edgeStyle > 0.5 ? raw.a : 1.0);
        vec3 rgb = mix(paper.rgb, ink.rgb, cover);
        return vec4(rgb * here.a, here.a);
    }
    vec2 p = vec2(cs * coord.x + sn * coord.y, -sn * coord.x + cs * coord.y);
    vec2 m = (floor(p / s) + 0.5) * s;
    vec4 c = sk_image(vec2(cs * m.x - sn * m.y, sn * m.x + cs * m.y));
    vec4 u = aurea_unpremultiply(c);
    float radius = 0.7071 * s * sqrt(max(1 - float(luma(u.rgb)), 0.0));
    float ink2 = float(sk_saturate(radius - distance(p, m) + 0.5));
    vec3 rgb = mix(vec3(1), colored > 0.5 ? u.rgb : vec3(0), ink2);
    return vec4(rgb * c.a, c.a);
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    time = aurea.time.x;
    cell = p_cell;
    angle = degrees(p_angle);
    strength = p_strength;
    phase = p_phase;
    style = p_style;
    colored = p_colored;
    edgeStyle = p_edgeStyle;
    ink = p_ink;
    paper = p_paper;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
