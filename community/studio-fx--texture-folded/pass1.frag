// Folded Texture - ported to AUREA GLSL from SkSL.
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
float scale;
float sharpness;
float lightAngle;
float speed;
vec4 color1;
vec4 color2;
float blend;
float sk_pow(float x, float y) { return x <= 0.0 ? 0.0 : x == 1.0 ? 1.0 : min(pow(x, y), 1e18); }
vec2 sk_pow(vec2 x, vec2 y) { return vec2(sk_pow(x.x, y.x), sk_pow(x.y, y.y)); }
vec3 sk_pow(vec3 x, vec3 y) { return vec3(sk_pow(x.xy, y.xy), sk_pow(x.z, y.z)); }
vec4 sk_pow(vec4 x, vec4 y) { return vec4(sk_pow(x.xy, y.xy), sk_pow(x.zw, y.zw)); }











float foldHeight(vec2 p, float t, float sharp) {
    vec2 q = p;
    float sum = 0.0;
    float amp = 0.55;
    float norm = 0.0;
    float expVal = 1.0 / (0.65 + sharp * 0.28);
    for (int i = 0; i < 6; i++) {
        float fi = float(i);
        float ang = fi * 1.137 + 0.28;
        vec2 dir = vec2(cos(ang), sin(ang));
        float freq = 1.0 + fi * 0.37;
        float phase = fi * 2.19 + t * (0.42 + 0.11 * fi) * (mod(fi, 2.0) < 0.5 ? 1.0 : -1.0);
        float s = sin(dot(q, dir) * freq + phase);
        float crease = abs(s);
        float ridge = sk_pow(max(crease, 1e-5), expVal);
        float fold = mod(fi, 2.0) < 0.5 ? ridge : (1.0 - ridge);
        sum += amp * fold;
        norm += amp;
        q += dir * (0.24 * (crease - 0.5));
        amp *= 0.68;
    }
    return sum / max(norm, 1e-5);
}

vec4 sk_main(vec2 coord) {
    vec4 src = sk_image(coord);
    float m = max(min(size.x, size.y), 1.0);
    vec2 uv = (coord - 0.5 * size) / m;
    vec2 p = uv * max(scale, 0.5);
    float t = time * speed;

    float eps = 0.012;
    float h = foldHeight(p, t, sharpness);
    float hx = (foldHeight(p + vec2(eps, 0.0), t, sharpness) - foldHeight(p - vec2(eps, 0.0), t, sharpness)) / (2.0 * eps);
    float hy = (foldHeight(p + vec2(0.0, eps), t, sharpness) - foldHeight(p - vec2(0.0, eps), t, sharpness)) / (2.0 * eps);

    float relief = 0.75 + sharpness * 0.55;
    vec3 nVec = vec3(-hx * relief, -hy * relief, 1.0);
    vec3 N = nVec / max(length(nVec), 1e-5);

    float la = radians(lightAngle);
    vec3 L = normalize(vec3(cos(la), sin(la), 0.75));
    vec3 H = normalize(L + vec3(0.0, 0.0, 1.0));
    vec3 fillL = normalize(vec3(-cos(la), -sin(la), 0.6));

    float diff = max(dot(N, L), 0.0);
    float fill = max(dot(N, fillL), 0.0) * 0.22;
    float spec = sk_pow(max(dot(N, H), 1e-5), 14.0 + sharpness * 4.0);
    float ao = 0.55 + 0.45 * clamp(h, 0.0, 1.0);
    float shade = clamp((diff * 0.92 + fill) * ao, 0.0, 1.0);

    vec3 c1 = vec3(color1.rgb);
    vec3 c2 = vec3(color2.rgb);
    vec3 texCol = mix(c2, c1, shade) + mix(c1, vec3(1.0), 0.65) * spec * 0.45;
    texCol = clamp(texCol, 0.0, 1.0);

    float a = float(src.a);
    vec3 srcRgb = a > 1e-5 ? vec3(src.rgb) / a : vec3(0.0);
    vec3 outRgb = mix(srcRgb, texCol, blend);
    return vec4(vec3(outRgb * a), float(a));
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    scale = p_scale;
    sharpness = p_sharpness;
    lightAngle = degrees(p_lightAngle);
    speed = p_speed;
    color1 = p_color1;
    color2 = p_color2;
    blend = p_blend;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
