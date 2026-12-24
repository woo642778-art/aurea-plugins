// Diffuse Wipe - ported to AUREA GLSL from SkSL.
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
vec4 screen;
vec2 size;
float completion;
float angle;
float spread;
float scatter;
float feather;
float seed;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }









float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }

vec3 hash32(vec2 p, float s) {
    vec3 p3 = fract(vec3(p.xyx) * vec3(0.1031, 0.1030, 0.0973) + s * 0.1913);
    p3 += dot(p3, p3.yzx + 33.33);
    return fract((p3.xxy + p3.yzz) * p3.zyx);
}

vec4 wholePicture(vec2 coord) {
    float t = clamp(completion, 0.0, 1.0);
    if (t <= 0.0001) {
        return sk_image(coord);
    }
    if (t >= 0.9999) {
        return vec4(0.0);
    }
    float a = radians(angle);
    vec2 dir = vec2(cos(a), sin(a));
    vec2 uvC = coord / max(size, vec2(1.0)) - 0.5;
    float halfSpan = max(0.5 * (abs(dir.x) + abs(dir.y)), 1e-4);
    float proj = clamp(dot(uvC, dir) / halfSpan * 0.5 + 0.5, 0.0, 1.0);
    float sw = mix(0.04, 0.6, clamp(spread, 0.0, 1.0));
    float fw = mix(0.004, 0.16, clamp(feather, 0.0, 1.0));
    float margin = sw * 0.5 + fw + 0.01;
    float thresh = mix(-margin, 1.0 + margin, t);
    float sd = proj - thresh;
    float grainStep = max(1.0, 2.0 * pxu());
    vec2 gCell = floor(coord / grainStep);
    vec3 h = hash32(gCell, seed);
    float grainVal = sd + (h.z - 0.5) * sw;
    float mask = sk_smoothstep(-fw, fw, grainVal);
    if (mask <= 0.0005) {
        return vec4(0.0);
    }
    float env = sk_smoothstep(0.0, 0.05, t) * sk_smoothstep(1.0, 0.95, t);
    float zoneT = clamp(0.5 - sd / max(sw, 0.02), 0.0, 1.0);
    float ang = h.x * 6.2831853;
    float rad = sqrt(max(h.y, 1e-5));
    float scatterAmt = sk_smoothstep(0.0, 0.85, zoneT) * max(scatter, 0.0) * pxu() * env;
    vec2 offset = (vec2(cos(ang), sin(ang)) * rad - dir * (0.45 * zoneT * h.z)) * scatterAmt;
    vec2 sampleCoord = clamp(coord + offset, vec2(0.5), size - 0.5);
    vec4 src = sk_image(sampleCoord);
    return src * float(mask);
}
vec4 sk_main(vec2 coord) {
    vec2 edge = clamp(min(coord, size - coord) + 0.5, 0.0, 1.0);
    if (edge.x * edge.y <= 0.0) return vec4(0.0);
    return vec4(wholePicture(coord)) * float(edge.x * edge.y);
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    completion = p_completion;
    angle = degrees(p_angle);
    spread = p_spread;
    scatter = p_scatter;
    feather = p_feather;
    seed = p_seed;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
