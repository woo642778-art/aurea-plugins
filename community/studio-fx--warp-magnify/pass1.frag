// Magnify Warp - ported to AUREA GLSL from SkSL.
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
vec2 size;
float magnification;
float radius;
float aspect;
float softness;
float rimRefraction;
vec2 center;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }









vec4 wholePicture(vec2 coord) {
    vec2 s = max(size, vec2(1.0));
    float small = min(s.x, s.y);
    vec2 c = center * s;
    float radPx = max(radius * small, 1.0);
    vec2 d = coord - c;
    vec2 ed = vec2(d.x / max(aspect, 0.1), d.y);
    float eLen = length(ed);
    float dist = eLen / radPx;
    float feather = max(softness * 0.5, 2.0 / radPx);
    float inside = 1.0 - sk_smoothstep(max(1.0 - feather, 0.0), 1.0 + feather * 0.15, dist);
    float u = min(dist, 1.0);
    float rim = clamp(rimRefraction, 0.0, 1.0);
    float rimFactor = mix(1.0, sqrt(max(1.0 - 0.48 * u * u, 0.05)), rim);
    float invMag = 1.0 / max(magnification, 0.05);
    vec2 lensPos = c + d * (invMag * rimFactor);
    vec2 p = mix(coord, lensPos, inside);
    vec4 col = sk_image(clamp(p, vec2(0.5), s - 0.5));
    float rimRing = sk_smoothstep(0.84, 0.96, dist) * (1.0 - sk_smoothstep(0.96, 1.04, dist));
    vec2 rimNorm = eLen > 1e-4 ? ed / eLen : vec2(0.0);
    float glint = max(dot(rimNorm, normalize(vec2(-0.7, -0.7))), 0.0) * 0.35 + 0.08;
    float rimAdd = rimRing * glint * rim;
    col.rgb = clamp(col.rgb + vec3(rimAdd) * col.a, vec3(0.0), vec3(col.a));
    return col;
}
vec4 sk_main(vec2 coord) {
    vec2 edge = clamp(min(coord, size - coord) + 0.5, 0.0, 1.0);
    if (edge.x * edge.y <= 0.0) return vec4(0.0);
    return vec4(wholePicture(coord)) * float(edge.x * edge.y);
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    magnification = p_magnification;
    radius = p_radius;
    aspect = p_aspect;
    softness = p_softness;
    rimRefraction = p_rimRefraction;
    center = p_center;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
