// Warp Blur - ported to AUREA GLSL from SkSL.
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
vec2 parallax;
vec2 offset;
float strength;
float evolution;
float direction;
float scale;
vec2 stretch;
float seed;
float singleAxis;
float screenSpace;
float octaves;
float bias;
vec4 permute4(vec4 x) {
    x = (x * 34.0 + 1.0) * x;
    return x - floor(x * (1.0 / 289.0)) * 289.0;
}
float snoise(vec3 v) {
    vec3 i = floor(v + dot(v, vec3(1.0 / 3.0)));
    vec3 x0 = v - i + dot(i, vec3(1.0 / 6.0));
    vec3 g = step(x0.yzx, x0.xyz);
    vec3 l = 1.0 - g;
    vec3 i1 = min(g.xyz, l.zxy);
    vec3 i2 = max(g.xyz, l.zxy);
    vec3 x1 = x0 - i1 + 1.0 / 6.0;
    vec3 x2 = x0 - i2 + 1.0 / 3.0;
    vec3 x3 = x0 - 0.5;
    i = i - floor(i * (1.0 / 289.0)) * 289.0;
    vec4 p = permute4(permute4(permute4(i.z + vec4(0.0, i1.z, i2.z, 1.0)) + i.y + vec4(0.0, i1.y, i2.y, 1.0)) + i.x + vec4(0.0, i1.x, i2.x, 1.0));
    float n7 = 0.142857142857;
    vec4 j = p - 49.0 * floor(p * n7 * n7);
    vec4 gx = floor(j * n7);
    vec4 gy = floor(j - 7.0 * gx);
    vec4 x = gx * (2.0 * n7) + (0.5 * n7 - 1.0);
    vec4 y = gy * (2.0 * n7) + (0.5 * n7 - 1.0);
    vec4 h = 1.0 - abs(x) - abs(y);
    vec4 b0 = vec4(x.xy, y.xy);
    vec4 b1 = vec4(x.zw, y.zw);
    vec4 s0 = floor(b0) * 2.0 + 1.0;
    vec4 s1 = floor(b1) * 2.0 + 1.0;
    vec4 sh = -step(h, vec4(0.0));
    vec4 a0 = b0.xzyw + s0.xzyw * sh.xxyy;
    vec4 a1 = b1.xzyw + s1.xzyw * sh.zzww;
    vec3 p0 = vec3(a0.xy, h.x);
    vec3 p1 = vec3(a0.zw, h.y);
    vec3 p2 = vec3(a1.xy, h.z);
    vec3 p3 = vec3(a1.zw, h.w);
    vec4 norm = 1.79284291400159 - 0.85373472095314 * vec4(dot(p0, p0), dot(p1, p1), dot(p2, p2), dot(p3, p3));
    vec4 m = max(0.6 - vec4(dot(x0, x0), dot(x1, x1), dot(x2, x2), dot(x3, x3)), 0.0);
    m = m * m;
    return 42.0 * dot(m * m, vec4(dot(p0, x0) * norm.x, dot(p1, x1) * norm.y, dot(p2, x2) * norm.z, dot(p3, x3) * norm.w));
}
float turb(vec2 q, float z, float octaves, vec2 drift) {
    float t = 0.0;
    float amp = 1.0;
    float f = 1.0;
    for (int i = 0; i < 9; i++) {
        if (float(i) >= floor(octaves)) break;
        t += amp * abs(snoise(vec3(q * f + drift * float(i), z)));
        amp *= 0.5;
        f *= 2.0;
    }
    return t;
}
vec2 flow(vec2 coord, vec2 dims, float mode, vec2 sc, float z, float octaves, float amount, float lift, vec2 shift, vec2 drift) {
    vec2 c = vec2(coord.x - dims.x * 0.5 - shift.x, dims.y * 0.5 - coord.y + shift.y) / dims.y;
    float r = length(c);
    vec2 uvc = vec2(c.x * dims.y / dims.x, c.y);
    vec2 d = vec2(0.0);
    if (mode < 0.5) {
        d = vec2(amount * (turb(0.5 + (vec2(0.0, c.y) - 0.5) / sc, z, octaves, drift) - 0.5 + lift), 0.0);
    } else if (mode < 1.5) {
        d = vec2(0.0, amount * (turb(0.5 + (vec2(c.x, 0.0) - 0.5) / sc, z, octaves, drift) - 0.5 + lift));
    } else if (mode < 2.5) {
        d = amount * (vec2(turb(0.5 + (c - 0.5) / sc, z, octaves, drift), turb(0.5 + (c.yx - 0.5) / sc, z, octaves, drift)) - 0.5 + lift);
    } else if (mode < 3.5) {
        float a = r > 0.0 ? acos(clamp(c.y / r, -1.0, 1.0)) / 3.14159265 : 0.0;
        d = (length(uvc) > 0.0 ? normalize(uvc) : vec2(0.0, 1.0)) * amount * (turb(0.5 + (vec2(a, 0.0) - 0.5) / sc, z, octaves, drift) - 0.5 + lift);
    } else {
        float spin = amount * (turb(0.5 + (vec2(0.0, r) - 0.5) / sc, z, octaves, drift) - 0.5 + lift);
        vec2 turned = vec2(c.x * cos(spin) - c.y * sin(spin), c.x * sin(spin) + c.y * cos(spin)) - c;
        d = vec2(turned.x * dims.y / dims.x, turned.y);
    }
    return d * vec2(dims.x, -dims.y);
}
vec4 sk_main(vec2 coord) {
    vec2 dims = screenSpace > 0.5 ? screen.zw : size;
    vec2 at = screenSpace > 0.5 ? coord - screen.xy : coord;
    vec2 d = flow(at, dims, direction, max(scale, 0.01) * max(abs(stretch.yx), vec2(0.01)), evolution + seed * 11.9, octaves, strength, bias, offset, vec2(-parallax.x, parallax.y) / (dims.y * max(scale, 0.01)));
    vec2 lo = screen.xy + 0.5;
    vec2 hi = screen.xy + screen.zw - 0.5;
    vec4 sum = vec4(0.0);
    for (int i = 0; i < 48; i++) {
        sum += sk_image(clamp(coord + d * ((float(i) + 0.5) / 48.0), lo, hi));
    }
    return sum / 48.0;
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    time = aurea.time.x;
    parallax = vec2(p_parallaxX, p_parallaxY);
    offset = vec2(p_offsetX, p_offsetY);
    strength = p_strength;
    evolution = p_evolution;
    direction = p_direction;
    scale = p_scale;
    stretch = vec2(p_stretchX, p_stretchY);
    seed = p_seed;
    singleAxis = p_singleAxis;
    screenSpace = p_screenSpace;
    octaves = p_octaves;
    bias = p_bias;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
