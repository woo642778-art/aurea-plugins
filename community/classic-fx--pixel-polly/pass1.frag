// Pixel Shatter - ported to AUREA GLSL from SkSL.
// Source: AbsentMotion team (Classic FX). Licence: CC BY 4.0. Changes: automatic SkSL to GLSL port, AUREA inputs.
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
float time;
float force;
float gravity;
float spinning;
vec2 forceCenter;
float directionRandomness;
float speedRandomness;
float gridSpacing;
float object;
float startTime;
float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }
float h1(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
vec4 sk_main(vec2 coord) {
    float t = time - startTime;
    if (t <= 0.0) return sk_image(coord);
    float cs = max(gridSpacing * pxu(), 2.0);
    vec2 fc = forceCenter * size;
    float S = max(1.0 + force / 100.0 * 1.5 * t, 0.3);
    vec2 G = vec2(0.0, 0.5 * gravity * size.y * 0.3 * t * t);
    vec2 base = floor((fc + (coord - G - fc) / S) / cs);
    float rt = min(t, 1.0);
    float spin = radians(spinning);
    for (int iy = -2; iy <= 2; iy++) {
        for (int ix = -2; ix <= 2; ix++) {
            for (int k = 0; k < 2; k++) {
                vec2 cell = base + vec2(float(ix), float(iy));
                float fk = float(k);
                vec2 c0 = (cell + (fk < 0.5 ? vec2(0.6667, 0.3333) : vec2(0.3333, 0.6667))) * cs;
                if (c0.x < 0.0 || c0.y < 0.0 || c0.x > size.x || c0.y > size.y) continue;
                vec2 sd = cell + fk * 0.371;
                float r1 = h1(sd + 0.11);
                float r2 = h1(sd + 3.7);
                float r3 = h1(sd + 7.3);
                float r4 = h1(sd + 11.9);
                vec2 od = c0 - fc;
                float ol = length(od);
                vec2 outDir = ol > 1e-3 ? od / ol : vec2(0.0, -1.0);
                vec2 rnd = (vec2(r1, r2) * 2.0 - 1.0) * directionRandomness + outDir * (r3 - 0.5) * 2.0 * speedRandomness;
                vec2 c1 = fc + od * S + rnd * cs * 1.4 * rt + G;
                float ang = spin * (r4 * 2.0 - 1.0) * t;
                float cf = cos(spin * (r1 - 0.5) * 1.5 * t);
                if (abs(cf) < 0.05) continue;
                vec2 d = coord - c1;
                d = vec2(d.x * cos(ang) + d.y * sin(ang), -d.x * sin(ang) + d.y * cos(ang));
                d.x /= cf;
                vec2 l = c0 + d;
                vec2 f = l / cs - cell;
                if (f.x < 0.0 || f.y < 0.0 || f.x > 1.0 || f.y > 1.0) continue;
                bool inA = f.x >= f.y;
                if ((fk < 0.5) != inA) continue;
                vec4 col = (object > 0.5 && object < 1.5) || object > 2.5 ? sk_image(clamp(l, vec2(0.5), size - 0.5)) : sk_image(c0);
                if (col.a <= 0.0) continue;
                if (object > 1.5) {
                    float e = fk < 0.5 ? min(min(f.y, 1.0 - f.x), (f.x - f.y) * 0.7071) : min(min(f.x, 1.0 - f.y), (f.y - f.x) * 0.7071);
                    if (e * cs > max(1.5 * pxu(), 1.0)) continue;
                }
                float sh = 0.55 + 0.45 * abs(cf);
                return vec4(col.rgb * sh, col.a);
            }
        }
    }
    return vec4(0.0);
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    time = aurea.time.x;
    force = p_force;
    gravity = p_gravity;
    spinning = degrees(p_spinning);
    forceCenter = p_forceCenter;
    directionRandomness = p_directionRandomness;
    speedRandomness = p_speedRandomness;
    gridSpacing = p_gridSpacing;
    object = p_object;
    startTime = p_startTime;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
