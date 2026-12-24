// Broken Glass - ported to AUREA GLSL from SkSL.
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
float debris;
float style;
float progress;
vec2 impact;
float pieces;
float force;
float spin;
float tilt;
float gravity;
float cracks;
float crackWidth;
float crackBright;
float edges;
float seed;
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
    vec3 q = fract(vec3(p.xyx) * vec3(0.1031, 0.1030, 0.0973));
    q += dot(q, q.yzx + 33.33);
    return fract((q.xx + q.yz) * q.zy);
}
vec4 classic(vec2 coord) {
    if (coord.x < 0.0 || coord.y < 0.0 || coord.x > size.x || coord.y > size.y) return sk_image(coord);
    float s = max(min(size.x, size.y), 1.0);
    float k = clamp(debris, 1.0, 30.0);
    float n = floor(4.0 + k * 0.75);
    float scale = n / 6.2831853;
    vec2 c = vec2(0.47, 0.44) * size;
    vec2 d = coord - c;
    float r = length(d);
    float r0 = 0.03 * s;
    vec2 w = vec2(log(r + r0) * scale, (atan(d.y, d.x) / 6.2831853 + 0.5) * n);
    vec2 cell = floor(w);
    vec2 f = w - cell;
    float best = 8.0;
    vec2 nearest = vec2(0.0);
    vec2 piece = vec2(0.0);
    vec2 seat = vec2(0.0);
    for (int j = -1; j <= 1; j++) {
        for (int i = -1; i <= 1; i++) {
            vec2 g = vec2(float(i), float(j));
            vec2 id = vec2(cell.x + g.x, mod(cell.y + g.y, n));
            vec2 o = 0.15 + 0.7 * hash22(id + 3.17);
            vec2 v = g + o - f;
            float dd = dot(v, v);
            if (dd < best) { best = dd; nearest = v; piece = id; seat = cell + g + o; }
        }
    }
    float edge = 8.0;
    for (int j = -2; j <= 2; j++) {
        for (int i = -2; i <= 2; i++) {
            vec2 g = vec2(float(i), float(j));
            vec2 id = vec2(cell.x + g.x, mod(cell.y + g.y, n));
            vec2 v = g + 0.15 + 0.7 * hash22(id + 3.17) - f;
            vec2 diff = v - nearest;
            if (dot(diff, diff) > 0.00001) edge = min(edge, dot(0.5 * (nearest + v), normalize(diff)));
        }
    }
    float rs = max(exp(seat.x / scale) - r0, 0.0);
    float ang = (seat.y / n - 0.5) * 6.2831853;
    vec2 way = vec2(cos(ang), sin(ang));
    vec2 centre = c + rs * way;
    vec2 h = hash22(piece + 17.31);
    vec2 h2 = hash22(piece + 41.73);
    float amp = s * (0.004 + 0.0012 * k);
    vec2 shift = way * amp * (0.4 + 0.8 * h.x) + vec2(-way.y, way.x) * amp * (h.y - 0.5);
    float turn = (h2.x - 0.5) * 2.0 * radians(0.8 + 0.15 * k);
    vec2 q = coord - centre - shift;
    float cs = cos(turn), sn = sin(turn);
    vec2 from = centre + vec2(cs * q.x + sn * q.y, -sn * q.x + cs * q.y);
    vec4 col = sk_image(clamp(from, vec2(0.5), size - 0.5));
    vec3 rgb = vec3(col.rgb) * (1.0 + (h2.y - 0.5) * 0.16);
    float px = edge * (r + r0) / scale;
    float lw = max(1.2, s / 600.0);
    float core = 1.0 - sk_smoothstep(lw * 0.35, lw, px);
    float rim = (1.0 - sk_smoothstep(lw, lw * 3.0, px)) * (1.0 - core);
    rgb = mix(rgb * (1.0 - 0.3 * rim), vec3(0.93) * float(col.a), 0.8 * core);
    return vec4(vec3(min(rgb, vec3(col.a))), col.a);
}
float cross2(vec2 a, vec2 b) { return a.x * b.y - a.y * b.x; }
float lineAt(float k, float n, float sector, vec2 so) {
    return (k + 0.5 + 0.6 * (hash22(vec2(mod(k, n), 7.0) + so).x - 0.5)) * sector;
}
float ringAt(float j, float k, float n, float r0, float lg, float jit, vec2 so) {
    if (j < 0.0) return 0.0;
    return r0 * exp(j * lg) * (1.0 + jit * (hash22(vec2(mod(k, n), j) + so + 3.3).y - 0.5));
}
float ringOf(float r, float r0, float lg) {
    return r < r0 * 0.8 ? -1.0 : floor(log(r / r0) / lg);
}
float edgeAt(vec2 normal, vec2 origin, vec2 q, vec2 ax, float icp, float zs) {
    float a = dot(normal, ax);
    float b = cross2(ax, normal) * icp;
    return dot(normal, q - origin) * zs / max(sqrt(a * a + b * b), 0.0001);
}
vec4 sk_main(vec2 coord) {
    if (style < 0.5) return classic(coord);
    float P = clamp(progress, 0.0, 1.0);
    if (P <= 0.0) return sk_image(coord);
    float s = max(min(size.x, size.y), 1.0);
    float n = clamp(floor(pieces + 0.5), 4.0, 40.0);
    float sector = 6.2831853 / n;
    float g = 1.0 + 9.0 / n;
    float lg = log(g);
    float jit = 0.9 * (g - 1.0) / (g + 1.0);
    float r0 = 0.035 * s;
    vec2 I = impact * size;
    float far = length(max(abs(I), abs(size - I))) + 1.0;
    float last = ceil(log(far * 1.3 / r0) / lg);
    float front = far * 1.15 * sk_pow(clamp(P / 0.2, 0.0, 1.0), 0.7);
    float tau = clamp((P - 0.25) / 0.75, 0.0, 1.0);
    vec2 so = vec2(floor(seed + 0.5) * 7.31, floor(seed + 0.5) * 3.17);
    vec2 fall = vec2(0.0, gravity * s * tau * tau);
    float lw = max(1.0, s / 700.0) * max(crackWidth, 0.0);
    float push = max(force, 0.0) * s * tau;
    float tilted = clamp(tilt, 0.0, 1.0) * tau;
    float turn = radians(clamp(spin, 0.0, 3600.0)) * tau;
    float crackOn = clamp(cracks, 0.0, 1.0) * (1.0 - sk_smoothstep(0.0, 0.12, tau));
    float rim = clamp(edges, 0.0, 1.0) * sk_smoothstep(0.0, 0.06, tau);
    vec3 L = normalize(vec3(-0.45, -0.6, 0.66));
    vec3 H = normalize(L + vec3(0.0, 0.0, 1.0));
    vec2 d = coord - fall - I;
    float rho = length(d);
    float kc = floor(atan(d.y, d.x) / sector);
    float grow = 1.0 + 0.6 * tilted;
    float jlo = max(ringOf(max(rho - push * 1.9 - 2.0, 0.0) / grow, r0, lg) - 1.0, -1.0);
    float jhi = min(ringOf(rho * grow + 2.0, r0, lg) + 1.0, last);
    vec4 c1 = vec4(0.0);
    vec4 c2 = vec4(0.0);
    float z1 = -1.0;
    float z2 = -1.0;
    for (int si = 0; si < 3; si++) {
        float k = kc - 1.0 + float(si);
        float km = mod(k, n);
        float a0 = lineAt(k, n, sector, so);
        float a1 = lineAt(k + 1.0, n, sector, so);
        vec2 u0 = vec2(cos(a0), sin(a0));
        vec2 u1 = vec2(cos(a1), sin(a1));
        vec2 n0 = vec2(-u0.y, u0.x);
        vec2 n1 = vec2(u1.y, -u1.x);
        float rd = ringAt(jhi + 1.0, k, n, r0, lg, jit, so);
        float rc = ringAt(jhi + 1.0, k + 1.0, n, r0, lg, jit, so);
        for (int ji = 0; ji < 10; ji++) {
            float j = jhi - float(ji);
            if (j < jlo) break;
            float ra = ringAt(j, k, n, r0, lg, jit, so);
            float rb = ringAt(j, k + 1.0, n, r0, lg, jit, so);
            vec2 A = I + u0 * ra;
            vec2 B = I + u1 * rb;
            vec2 C = I + u1 * rc;
            vec2 D = I + u0 * rd;
            rd = ra;
            rc = rb;
            vec2 key = vec2(km, j);
            vec2 hs = hash22(key + so + 91.7);
            bool split = j >= 0.0 && hs.x < 0.6;
            bool ac = hs.y < 0.5;
            vec2 e = B - A;
            vec2 inner = j >= 0.0 ? normalize(vec2(e.y, -e.x)) : vec2(0.0);
            vec2 f = C - D;
            vec2 outer = normalize(vec2(-f.y, f.x));
            vec2 dg = ac ? C - A : D - B;
            vec2 dn = normalize(vec2(-dg.y, dg.x)) * sign(cross2(dg, ac ? B - A : A - B));
            vec2 dorg = ac ? A : B;
            for (int h = 0; h < 2; h++) {
                if (h == 1 && !split) break;
                vec2 cen = !split ? (j < 0.0 ? (I + C + D) / 3.0 : (A + B + C + D) * 0.25)
                    : ac ? (h == 0 ? (A + B + C) : (A + C + D)) / 3.0 : (h == 0 ? (A + B + D) : (B + C + D)) / 3.0;
                float ext = max(max(length(A - cen), length(B - cen)), max(length(C - cen), length(D - cen)));
                vec2 rel = cen - I;
                float rcen = length(rel);
                vec2 way = rcen > 0.001 ? rel / rcen : u0;
                vec2 hk = key + vec2(float(h) * 37.0, 0.0) + so;
                vec2 m1 = hash22(hk + 11.7);
                vec2 m2 = hash22(hk + 29.3);
                vec2 m3 = hash22(hk + 53.1);
                float speed = (0.55 + 0.9 * m1.x) * (1.25 - 0.5 * clamp(rcen / s, 0.0, 1.0));
                vec2 dir = normalize(way + vec2(-way.y, way.x) * (m1.y - 0.5) * 0.6 * sector);
                float zs = 1.0 + 0.6 * tilted * m3.x;
                vec2 v = coord - cen - dir * push * speed - fall;
                if (length(v) > ext * zs + 2.0) continue;
                float theta = (m2.x - 0.5) * 2.0 * turn;
                float phi = (m2.y - 0.5) * 5.0 * tilted;
                vec2 ax = normalize(m3 - 0.5 + 0.0001);
                float ct = cos(theta);
                float st = sin(theta);
                vec2 w = vec2(ct * v.x + st * v.y, -st * v.x + ct * v.y);
                float cp = cos(phi);
                float icp = 1.0 / max(abs(cp), 0.03);
                vec2 across = vec2(-ax.y, ax.x);
                vec2 q = cen + (ax * dot(w, ax) + across * (dot(w, across) * icp * sign(cp + 0.0001))) / zs;
                float de = min(edgeAt(n0, I, q, ax, icp, zs), edgeAt(n1, I, q, ax, icp, zs));
                if (j >= 0.0) de = min(de, edgeAt(inner, A, q, ax, icp, zs));
                de = min(de, edgeAt(outer, D, q, ax, icp, zs));
                if (split) de = min(de, edgeAt(h == 0 ? dn : -dn, dorg, q, ax, icp, zs));
                float cover = clamp(de + 0.5, 0.0, 1.0);
                if (j < 0.0) cover *= 1.0 - sk_smoothstep(0.0, 0.3, tau);
                if (cover <= 0.0) continue;
                vec4 col = sk_image(q);
                float a = float(col.a);
                float hit = clamp((front - rcen) / (0.12 * s), 0.0, 1.0);
                vec3 rgb = vec3(col.rgb) * (1.0 + (hash22(hk + 71.9).x - 0.5) * 0.12 * hit);
                float sp = sin(phi);
                vec3 nrm = vec3(ax.y * sp, -ax.x * sp, cp) * sign(cp + 0.0001);
                rgb *= 1.0 + 0.45 * (dot(nrm, L) - L.z);
                float glint = max(sk_pow(max(dot(nrm, H), 0.0), 48.0) - sk_pow(H.z, 48.0), 0.0);
                rgb = mix(rgb, vec3(a), clamp(rim * (1.0 - sk_smoothstep(0.0, 1.2 + 1.5 * lw, de)) * 0.55 + rim * glint, 0.0, 1.0));
                float line = crackOn * (1.0 - sk_smoothstep(front - 0.05 * s, front, length(q - I)));
                float core = 1.0 - sk_smoothstep(lw * 0.5 - 0.5, lw * 0.5 + 0.5, de);
                float dark = (1.0 - sk_smoothstep(lw * 0.5, lw * 1.5 + 2.0, de)) * (1.0 - core);
                rgb *= 1.0 - 0.3 * dark * line;
                rgb = mix(rgb, vec3(clamp(crackBright, 0.0, 1.0) * a), core * line);
                vec4 shard = vec4(vec3(clamp(rgb, 0.0, a)), float(a)) * float(cover);
                float z = zs + 0.001 * m2.x;
                if (z > z1) { c2 = c1; z2 = z1; c1 = shard; z1 = z; }
                else if (z > z2) { c2 = shard; z2 = z; }
            }
        }
    }
    vec4 o = c1 + c2 * float(1.0 - sk_smoothstep(0.0, 0.02, tau) * float(c1.a));
    return o.a > 1.0 ? o / o.a : o;
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    debris = p_debris;
    style = p_style;
    progress = p_progress;
    impact = p_impact;
    pieces = p_pieces;
    force = p_force;
    spin = p_spin;
    tilt = p_tilt;
    gravity = p_gravity;
    cracks = p_cracks;
    crackWidth = p_crackWidth;
    crackBright = p_crackBright;
    edges = p_edges;
    seed = p_seed;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
