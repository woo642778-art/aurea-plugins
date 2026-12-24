// Tiles Texture - ported to AUREA GLSL from SkSL.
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
float time;
float shape;
float scale;
float groutWidth;
float bevel;
float colorVariation;
float speed;
vec4 tileColor;
vec4 groutColor;
float blend;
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













vec2 hash22(vec2 p) {
    vec3 p3 = fract((vec3(p.xyx) + vec3(17.31, 41.17, 17.31)) * vec3(0.1031, 0.1030, 0.0973));
    p3 += dot(p3, p3.yzx + 33.33);
    return fract((p3.xx + p3.yz) * p3.zy);
}

float hash21(vec2 p) {
    vec3 p3 = fract((vec3(p.xyx) + vec3(29.1, 61.3, 29.1)) * 0.1031);
    p3 += dot(p3, p3.yzx + 33.33);
    return fract((p3.x + p3.y) * p3.z);
}

float vnoise(vec2 p) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    vec2 u = f * f * (3.0 - 2.0 * f);
    return mix(
        mix(hash21(i), hash21(i + vec2(1.0, 0.0)), u.x),
        mix(hash21(i + vec2(0.0, 1.0)), hash21(i + vec2(1.0, 1.0)), u.x),
        u.y
    );
}

vec4 sk_main(vec2 coord) {
    vec4 src = sk_image(coord);
    float m = max(min(size.x, size.y), 1.0);
    vec2 uv = (coord - 0.5 * size) / m;
    float sc = max(scale, 0.5);
    float t = time * speed;
    vec2 p = uv * sc + vec2(t * 0.22, t * 0.08);

    vec2 tileId = vec2(0.0);
    float edgeDist = 0.0;
    vec2 edgeGrad = vec2(0.0, -1.0);

    if (shape < 0.5) {
        tileId = floor(p);
        vec2 f = fract(p) - 0.5;
        vec2 d2 = 0.5 - abs(f);
        edgeDist = min(d2.x, d2.y);
        edgeGrad = (d2.x < d2.y) ? vec2(f.x >= 0.0 ? 1.0 : -1.0, 0.0) : vec2(0.0, f.y >= 0.0 ? 1.0 : -1.0);
    } else if (shape < 1.5) {
        vec2 bp = vec2(p.x * 0.5, p.y);
        float row = floor(bp.y);
        bp.x += mod(row, 2.0) * 0.5;
        tileId = floor(bp);
        vec2 f = fract(bp) - 0.5;
        float dx = (0.5 - abs(f.x)) * 2.0;
        float dy = 0.5 - abs(f.y);
        edgeDist = min(dx, dy);
        edgeGrad = (dx < dy) ? vec2(f.x >= 0.0 ? 1.0 : -1.0, 0.0) : vec2(0.0, f.y >= 0.0 ? 1.0 : -1.0);
    } else if (shape < 2.5) {
        vec2 dp = vec2(p.x - p.y, p.x + p.y) * 0.70710678;
        tileId = floor(dp);
        vec2 f = fract(dp) - 0.5;
        vec2 d2 = 0.5 - abs(f);
        edgeDist = min(d2.x, d2.y);
        vec2 lg = (d2.x < d2.y) ? vec2(f.x >= 0.0 ? 1.0 : -1.0, 0.0) : vec2(0.0, f.y >= 0.0 ? 1.0 : -1.0);
        edgeGrad = vec2(lg.x + lg.y, -lg.x + lg.y) * 0.70710678;
    } else {
        vec2 r = vec2(1.0, 1.7320508);
        vec2 h = r * 0.5;
        vec2 ga = mod(p, r) - h;
        vec2 gb = mod(p - h, r) - h;
        vec2 gv = dot(ga, ga) < dot(gb, gb) ? ga : gb;
        tileId = floor((p - gv) * 2.0 + 0.5);
        float dA = abs(gv.x);
        float dB = dot(abs(gv), vec2(0.5, 0.8660254));
        edgeDist = 0.5 - max(dA, dB);
        if (dA > dB) {
            edgeGrad = vec2(gv.x >= 0.0 ? 1.0 : -1.0, 0.0);
        } else {
            edgeGrad = vec2(gv.x >= 0.0 ? 0.5 : -0.5, gv.y >= 0.0 ? 0.8660254 : -0.8660254);
        }
    }

    float gw = groutWidth * 0.45;
    float aa = max(sc / m * 1.4, 0.003);
    float tileMask = sk_smoothstep(max(gw - aa, 0.0), gw + aa, edgeDist);

    float inD = max(edgeDist - gw, 0.0);
    float bevW = 0.025 + bevel * 0.11;
    float bevZone = (1.0 - sk_smoothstep(0.0, bevW, inD)) * bevel;
    vec3 nVec = vec3(edgeGrad * bevZone * 1.5, 1.0);
    vec3 N = nVec / max(length(nVec), 1e-5);

    vec3 L = normalize(vec3(-0.62, -0.72, 0.82));
    vec3 H = normalize(L + vec3(0.0, 0.0, 1.0));
    float diff = max(dot(N, L), 0.0);
    float spec = sk_pow(max(dot(N, H), 1e-5), 22.0) * (0.28 + 0.45 * bevZone);

    vec2 ch = hash22(tileId);
    vec3 baseTile = vec3(tileColor.rgb);
    float lumShift = mix(1.0, 0.68 + 0.62 * ch.x, colorVariation);
    vec3 warmCool = mix(vec3(0.92, 0.98, 1.08), vec3(1.1, 0.99, 0.9), ch.y);
    vec3 varied = baseTile * lumShift * mix(vec3(1.0), warmCool, colorVariation * 0.75);
    float glaze = 0.92 + 0.14 * vnoise(p * 4.5 + ch * 11.0);
    float shimmer = 0.04 * sin(t * 1.5 + dot(tileId, vec2(0.7, 1.1)) + ch.x * 6.2831853);
    vec3 litTile = varied * glaze * (0.38 + 0.78 * diff + shimmer) + vec3(1.0) * spec;

    float mortarTex = 0.82 + 0.34 * vnoise(p * 14.0);
    float mortarAO = 0.72 + 0.28 * sk_smoothstep(0.0, max(gw, 0.01), edgeDist);
    vec3 litGrout = vec3(groutColor.rgb) * mortarTex * mortarAO;

    vec3 texCol = clamp(mix(litGrout, litTile, tileMask), 0.0, 1.0);

    float a = float(src.a);
    vec3 srcRgb = a > 1e-5 ? vec3(src.rgb) / a : vec3(0.0);
    vec3 outRgb = mix(srcRgb, texCol, blend);
    return vec4(vec3(outRgb * a), float(a));
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    shape = p_shape;
    scale = p_scale;
    groutWidth = p_groutWidth;
    bevel = p_bevel;
    colorVariation = p_colorVariation;
    speed = p_speed;
    tileColor = p_tileColor;
    groutColor = p_groutColor;
    blend = p_blend;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
