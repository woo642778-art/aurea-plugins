// CC Star Burst (original reimplementation).
// Several depth slices of a sphere grid move toward the camera and wrap.
float h1(float n) { return fract(sin(n * 12.9898) * 43758.5453); }
float h2(vec2 c) { return h1(dot(c, vec2(1.0, 157.0))); }

vec4 aurea_main(vec2 uv) {
    vec4 orig = texture(aurea_source, uv);
    vec2 S = aurea.layer.xy;
    vec2 C = S * 0.5;
    vec2 p = aurea_uv_to_px(uv);
    float scale = max(S.x, S.y) / 1000.0;
    float g = max(gridSpacing * scale * 4.0, 2.0);
    const int SLICES = 8;
    float t = aurea.time.x * speed * 0.25 + phase / (2.0 * AUREA_PI);
    vec4 acc = vec4(0.0);
    for (int k = 0; k < SLICES; k++) {
        float fk = float(k);
        float z = fract((fk + 1.0) / float(SLICES) - t);   // 1 = far, 0 = at the camera
        float depth = 0.15 + z * 2.85;                      // relative distance
        float persp = 1.0 / depth;
        float fade = smoothstep(1.0, 0.75, z) * smoothstep(0.0, 0.08, z);
        vec2 w = (p - C) / persp + C;                       // point on this slice (layer px)
        float slice = floor((fk + 1.0) / float(SLICES) - t) * float(SLICES) + fk;   // changes on each wrap
        for (int j = 0; j <= 1; j++)
        for (int i = 0; i <= 1; i++) {
            vec2 id = floor(w / g + vec2(i, j) - 0.5);
            vec2 jit = (vec2(h2(id + slice * 7.1), h2(id + slice * 3.3)) - 0.5) * scatter / 100.0 * g;
            vec2 cpos = (id + 0.5) * g + jit;
            vec4 col = texture(aurea_source, uv + aurea_px_to_uv(cpos - p));
            if (col.a < 0.01) continue;
            float r = g * 0.18 * starSize / 100.0;
            float dd = length(w - cpos) * persp;
            float rr = r * persp;
            float cov = clamp(rr - dd + 0.5, 0.0, 1.0) * fade;
            if (cov <= 0.0) continue;
            float nz = sqrt(max(1.0 - (dd * dd) / max(rr * rr, 1e-4), 0.0));
            vec4 s = aurea_unpremultiply(col);
            vec3 rgb = s.rgb * (0.4 + 0.6 * nz) + pow(nz, 8.0) * 0.25;
            float a = cov * s.a;
            acc += vec4(rgb * a, a) * (1.0 - acc.a);
        }
    }
    return mix(acc, orig, blend / 100.0);
}
