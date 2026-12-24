// Vortex Blur - ported to AUREA GLSL from SkSL.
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
vec2 center;
float strength;
float radius;
float aberration;
float centerChannel;
float sk_pow(float x, float y) { return x <= 0.0 ? 0.0 : x == 1.0 ? 1.0 : min(pow(x, y), 1e18); }
vec2 sk_pow(vec2 x, vec2 y) { return vec2(sk_pow(x.x, y.x), sk_pow(x.y, y.y)); }
vec3 sk_pow(vec3 x, vec3 y) { return vec3(sk_pow(x.xy, y.xy), sk_pow(x.z, y.z)); }
vec4 sk_pow(vec4 x, vec4 y) { return vec4(sk_pow(x.xy, y.xy), sk_pow(x.zw, y.zw)); }









vec2 spin(vec2 d, float a, float z) {
    return vec2(cos(a) * d.x - sin(a) * d.y, sin(a) * d.x + cos(a) * d.y) * z;
}
float turnScale(float sc) {
    if (sc <= 0.3) return sc;
    if (sc <= 0.7) {
        float d = sc - 0.5;
        return 0.35 - 1.875 * d * d;
    }
    float d = sc - 0.7;
    return 0.275 - 1.9 * d * d - 3.5 * max(sc - 0.98, 0.0);
}
float pullScale(float sc) {
    if (sc <= 0.3) return sc;
    float d = sc - 0.3;
    return 0.3 + 0.32 * d / (0.35 + d);
}
float signedTurn(float sc, float k) {
    float ts = turnScale(sc);
    return abs(ts) > 0.00001 ? k * sk_pow(abs(ts), 3.025) * sign(ts) : 0.0;
}
vec4 sk_main(vec2 coord) {
    vec2 c = center * size;
    vec2 d = coord - c;
    float r = max(radius, 0.001);
    float x = clamp(1.0 - length(d) / (r * 1.0435 * min(screen.z, screen.w)), 0.0, 1.0);
    float s = max(strength, 0.0);
    if (s <= 0.0 || x <= 0.0) return sk_image(coord);
    float fall = sk_pow(x, 1.94);
    float kTurn = 42.76 / (r * r) * fall;
    vec3 k = max(1.0 + 0.45 * aberration * (vec3(0.0, 1.0, 2.0) - centerChannel), vec3(0.0));
    vec3 turnC = vec3(signedTurn(s * k.x, kTurn), signedTurn(s * k.y, kTurn), signedTurn(s * k.z, kTurn));
    vec3 pullC = 1.575 * vec3(pullScale(s * k.x), pullScale(s * k.y), pullScale(s * k.z)) * fall;
    float turn = signedTurn(s, kTurn);
    float pull = 1.575 * pullScale(s) * fall;
    vec4 sum = vec4(0.0);
    vec3 alpha = vec3(0.0);
    for (int i = 0; i < 48; i++) {
        float t = sk_pow(float(i) / 47.0, 1.594);
        if (aberration > 0.0) {
            vec3 a = -turnC * t;
            vec3 z = 1.0 - pullC * t;
            vec4 pr = sk_image(c + spin(d, a.r, z.r));
            vec4 pg = sk_image(c + spin(d, a.g, z.g));
            vec4 pb = sk_image(c + spin(d, a.b, z.b));
            sum.rgb += vec3(pr.r, pg.g, pb.b);
            alpha += vec3(pr.a, pg.a, pb.a);
        } else {
            vec4 p = sk_image(c + spin(d, -turn * t, 1.0 - pull * t));
            sum += vec4(p);
        }
    }
    float a = aberration > 0.0 ? (alpha.r + alpha.g + alpha.b) / 144.0 : sum.a / 48.0;
    return vec4(vec3(min(sum.rgb / 48.0, vec3(a))), float(a));
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    time = aurea.time.x;
    center = p_center;
    strength = p_strength;
    radius = p_radius;
    aberration = p_aberration;
    centerChannel = p_centerChannel;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
