// Star Wipe - ported to AUREA GLSL from SkSL.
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
vec2 center;
float points;
float sharpness;
float angle;
float feather;
float borderWidth;
vec4 borderColor;
float invert;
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












float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }

vec4 sk_main(vec2 coord) {
    float t = clamp(completion, 0.0, 1.0);
    vec4 src = sk_image(coord);
    if (t <= 0.0) return src;
    if (t >= 1.0) return vec4(0.0);
    vec2 c = center * size;
    float rad = radians(angle);
    float ca = cos(rad);
    float sa = sin(rad);
    vec2 rel = coord - c;
    vec2 p = vec2(rel.x * ca + rel.y * sa, -rel.x * sa + rel.y * ca);
    float n = floor(clamp(points, 3.0, 12.0) + 0.5);
    float innerFrac = mix(0.95, 0.12, clamp(sharpness, 0.0, 1.0));
    float farDist = max(length(vec2(max(abs(c.x), abs(size.x - c.x)), max(abs(c.y), abs(size.y - c.y)))), 1.0);
    float rMax = farDist / max(innerFrac, 0.1);
    float rMid = 0.46 * max(min(size.x, size.y), 1.0);
    float frac = clamp(rMid / max(rMax, 1.0), 0.12, 0.85);
    float k = log(frac) / log(0.5);
    float fPx = max(feather * 0.45 * max(min(size.x, size.y), 1.0), 1.0);
    float bw = max(borderWidth, 0.0) * max(pxu(), 0.001);
    float margin = fPx + bw * 2.2;
    float padIn = margin;
    float padOut = margin / max(innerFrac, 0.1);
    float u = invert > 0.5 ? t : (1.0 - t);
    float uCurve = u <= 1e-5 ? 0.0 : sk_pow(max(u, 1e-5), k);
    float rSigned = mix(-padIn, rMax + padOut, uCurve);
    float rLen = length(p);
    float sdf = 0.0;
    if (rSigned > 0.0) {
        float a = rLen > 1e-4 ? atan(p.x, -p.y) : 0.0;
        float an = 3.14159265 / n;
        float fa = abs(mod(a + an, 2.0 * an) - an);
        vec2 q = rLen * vec2(sin(fa), cos(fa));
        vec2 v0 = vec2(0.0, rSigned);
        vec2 v1 = (rSigned * innerFrac) * vec2(sin(an), cos(an));
        vec2 e = v1 - v0;
        vec2 w = q - v0;
        float h = clamp(dot(w, e) / max(dot(e, e), 1e-6), 0.0, 1.0);
        float dist = length(w - e * h);
        float crossVal = e.x * w.y - e.y * w.x;
        sdf = dist * (crossVal < 0.0 ? -1.0 : 1.0);
    } else {
        sdf = rLen - rSigned;
    }
    float dPx = invert > 0.5 ? sdf : -sdf;
    float mask = sk_smoothstep(-fPx, fPx, dPx);
    float srcA = float(src.a);
    vec3 srcRgb = srcA > 1e-4 ? vec3(src.rgb) / srcA : vec3(0.0);
    float outA = srcA * mask;
    float bA = 0.0;
    float bCore = 0.0;
    if (bw > 0.01) {
        float env = sk_smoothstep(0.0, 0.06, t) * sk_smoothstep(1.0, 0.94, t) * sk_smoothstep(0.0, 0.5, bw);
        float u1 = abs(dPx) / max(bw * 0.45, 0.5);
        float u2 = abs(dPx) / max(bw * 1.15, 1.0);
        bCore = exp(-u1 * u1) * env;
        float bGlow = exp(-u2 * u2) * 0.45 * env;
        bA = clamp((bCore * 0.9 + bGlow * 0.5) * srcA, 0.0, 1.0);
    }
    vec3 bCol = mix(vec3(borderColor.rgb), vec3(1.0), bCore * 0.35);
    float compA = bA + outA * (1.0 - bA);
    vec3 compRgb = bCol * bA + srcRgb * outA * (1.0 - bA) + bCol * (bCore * 0.3 * srcA);
    return vec4(vec3(clamp(compRgb, 0.0, compA)), float(clamp(compA, 0.0, 1.0)));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    completion = p_completion;
    center = p_center;
    points = p_points;
    sharpness = p_sharpness;
    angle = degrees(p_angle);
    feather = p_feather;
    borderWidth = p_borderWidth;
    borderColor = p_borderColor;
    invert = p_invert;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
