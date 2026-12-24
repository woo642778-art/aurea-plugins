// Polar Displacement Map - ported to AUREA GLSL from SkSL.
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
vec4 sk_backdrop(vec2 p) { if (!p_backdrop_connected) return vec4(0.0); vec4 c = textureLod(p_backdrop, p / aurea.region.zw, 0.0); return vec4(c.rgb * c.a, c.a); }
vec4 screen;
vec2 center;
float angle;
float reach;
float phi;
float rho;
float edges;
float fromCenter;
float invert;
vec2 edged(vec2 p, float mode) {
    vec2 q = (p - screen.xy) / screen.zw;
    if (mode < 0.5) q = clamp(q, 0.5 / screen.zw, 1.0 - 0.5 / screen.zw);
    else if (mode < 1.5) q = 1.0 - abs(1.0 - mod(q, 2.0));
    else if (mode > 2.5) q = fract(q);
    return screen.xy + q * screen.zw;
}
float pick(vec4 c, float ch) {
    vec3 u = c.a > 0.0 ? vec3(c.rgb) / float(c.a) : vec3(0.0);
    if (ch < 0.5) return dot(u, vec3(0.2126, 0.7152, 0.0722));
    if (ch < 1.5) return u.r;
    if (ch < 2.5) return u.g;
    if (ch < 3.5) return u.b;
    return float(c.a);
}
vec4 sk_main(vec2 coord) {
    vec4 src = sk_image(coord);
    if (src.a <= 0.0) return vec4(0.0);
    float ma = pick(src, phi);
    float mr = pick(src, rho);
    if (invert > 0.5) {
        ma = 1.0 - ma;
        mr = 1.0 - mr;
    }
    if (fromCenter > 0.5) {
        ma = ma * 2.0 - 1.0;
        mr = mr * 2.0 - 1.0;
    }
    vec2 c = size * 0.5 + center;
    vec2 d = coord - c;
    float r = length(d) - reach * mr;
    float a = (dot(d, d) > 0.0 ? atan(d.y, d.x) : 0.0) - radians(angle) * ma;
    return sk_backdrop(edged(c + r * vec2(cos(a), sin(a)), edges)) * src.a;
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    center = vec2(p_centerX, p_centerY);
    angle = degrees(p_angle);
    reach = p_reach;
    phi = p_phi;
    rho = p_rho;
    edges = p_edges;
    fromCenter = p_fromCenter;
    invert = p_invert;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
