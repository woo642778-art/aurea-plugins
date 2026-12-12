// CC Pixel Polly (original reimplementation).
// Each grid square (or each of its two triangles) moves on a closed-form path.
// To render, the pixel's origin is first estimated from the smooth part of the
// motion (fixed-point iteration), then nearby pieces are tested exactly.
float h1(float n) { return fract(sin(n * 12.9898) * 43758.5453); }
float h2(vec2 c) { return h1(dot(c, vec2(1.0, 157.0))); }

vec2 rot(vec2 v, float a) { float c = cos(a), s = sin(a); return vec2(c * v.x - s * v.y, s * v.x + c * v.y); }

// displacement of a piece whose centre is pc
vec2 pieceOffset(vec2 pc, vec2 fc, float age, float rs, float rd, float scale) {
    vec2 away = pc - fc;
    float dist = max(length(away), 1.0);
    vec2 dir = away / dist;
    dir = rot(dir, (rd - 0.5) * 2.0 * AUREA_PI * directionRandomness / 100.0);
    float sp = force * 4.0 * scale * (1.0 + (rs - 0.5) * 2.0 * speedRandomness / 100.0);
    sp *= 300.0 * scale / (dist + 300.0 * scale);    // pieces near the centre fly faster
    return dir * sp * age + vec2(0.0, 0.5 * gravity * 400.0 * scale * age * age);
}

vec4 aurea_main(vec2 uv) {
    vec2 p = aurea_uv_to_px(uv);
    float scale = max(aurea.layer.x, aurea.layer.y) / 1000.0;
    float age = max(aurea.time.x - startTime, 0.0);
    if (age <= 0.0) return texture(aurea_source, uv);
    vec2 fc = aurea_uv_to_px(forceCenter);
    float g = gridSpacing * scale;
    int obj = int(objectType + 0.5);
    bool tri = obj < 2;
    bool textured = obj == 1 || obj == 3;
    // estimate where this pixel's material started (smooth motion only)
    vec2 guess = p;
    for (int it = 0; it < 6; it++) guess = p - pieceOffset(guess, fc, age, 0.5, 0.5, scale);
    vec2 c0 = floor(guess / g);
    vec4 best = vec4(0.0);
    float bestZ = -1e9;
    for (int j = -2; j <= 2; j++)
    for (int i = -2; i <= 2; i++) {
        vec2 id = c0 + vec2(i, j);
        for (int half_ = 0; half_ < 2; half_++) {
            if (!tri && half_ == 1) break;
            vec2 key = id * 2.0 + float(half_);
            // centre of the piece at rest
            vec2 rest = tri ? (id + (half_ == 0 ? vec2(1.0, 1.0) / 3.0 : vec2(2.0, 2.0) / 3.0)) * g
                            : (id + 0.5) * g;
            float rs = h2(key + 0.3), rd = h2(key + 0.9);
            vec2 now = rest + pieceOffset(rest, fc, age, rs, rd, scale);
            float ang = spinning * age * (h2(key + 1.7) - 0.5) * 2.0;
            vec2 local = rot(p - now, -ang) + rest;      // back into rest space
            vec2 f = local / g - id;                     // 0..1 inside the square
            if (any(lessThan(f, vec2(0.0))) || any(greaterThan(f, vec2(1.0)))) continue;
            if (tri && ((half_ == 0) != (f.x + f.y < 1.0))) continue;
            float z = depthSort > 0.5 ? h2(key + 3.1) : 0.0;
            if (z < bestZ) continue;
            vec2 suv = textured ? uv + aurea_px_to_uv(local - p) : uv + aurea_px_to_uv(rest - p);
            vec4 c = texture(aurea_source, suv);
            if (c.a <= 0.0) continue;
            // flat shading from the spin angle so pieces read as separate facets
            float shade = 0.8 + 0.2 * cos(ang * 1.3);
            best = vec4(c.rgb * shade, c.a);
            bestZ = z;
        }
    }
    return best;
}
