// CC Hair (original reimplementation).
// Hairs are rooted on a jittered grid, drawn as quadratic curves that sag
// with Weight; each pixel tests the hairs of the 5x5 neighbouring cells.
#define PER_CELL 3
float h1(float n) { return fract(sin(n * 12.9898 + randomSeed * 78.233) * 43758.5453); }
float h2(vec2 c) { return h1(dot(c, vec2(1.0, 157.0))); }

float segDist(vec2 p, vec2 a, vec2 b, out float h) {
    vec2 pa = p - a, ba = b - a;
    h = clamp(dot(pa, ba) / max(dot(ba, ba), 1e-6), 0.0, 1.0);
    return length(pa - ba * h);
}

vec4 aurea_main(vec2 uv) {
    vec4 base = texture(aurea_source, uv);
    vec2 p = aurea_uv_to_px(uv);
    float scale = max(aurea.layer.x, aurea.layer.y) / 1000.0;
    float L0 = hairLength * 8.0 * scale;
    if (L0 < 0.5) return base;
    float cell = max(L0 * 0.5, 3.0);
    float perCell = clamp(density / 100.0 * cell * cell / (40.0 * scale * scale + 1.0), 1.0, float(PER_CELL));
    vec2 c0 = floor(p / cell);
    vec3 Ld = normalize(vec3(cos(lightDirection), -sin(lightDirection), 0.6));
    vec4 best = vec4(0.0);
    float bestDepth = -1.0;
    for (int j = -2; j <= 2; j++)
    for (int i = -2; i <= 2; i++) {
        vec2 id = c0 + vec2(i, j);
        for (int k = 0; k < PER_CELL; k++) {
            if (float(k) >= perCell) break;
            vec2 key = id * 3.0 + float(k) * 0.37;
            vec2 root = (id + vec2(h2(key + 0.1), h2(key + 0.7))) * cell;
            vec2 ruv = uv + aurea_px_to_uv(root - p);
            vec4 rc = texture(aurea_source, ruv);
            if (rc.a < 0.5) continue;                      // hair grows only on the layer
            float mapK = 1.0 + mapStrength / 100.0 * (aurea_luma(aurea_unpremultiply(rc).rgb) - 0.5) * 2.0;
            float L = L0 * (0.6 + 0.4 * h2(key + 1.3)) * max(mapK, 0.0);
            if (L < 0.5) continue;
            float a = h2(key + 2.9) * 6.2831853;
            vec2 dir = vec2(cos(a), sin(a));
            float sag = weight * L * (constantMass > 0.5 ? 1.0 : L / max(L0, 1e-3));
            vec2 ctrl = root + dir * L * 0.5;
            vec2 tip = root + dir * L + vec2(0.0, sag);
            vec2 prev = root;
            float wid = thickness * 0.5 * scale + 0.35;
            for (int s = 1; s <= 4; s++) {
                float tt = float(s) / 4.0;
                vec2 q = mix(mix(root, ctrl, tt), mix(ctrl, tip, tt), tt);
                float hh;
                float dd = segDist(p, prev, q, hh);
                float along = (float(s) - 1.0 + hh) / 4.0;
                float w = wid * (1.0 - along * 0.7);
                float cov = clamp(w - dd + 0.5, 0.0, 1.0);
                if (cov > 0.0) {
                    float depth = h2(key + 5.5) + along * 0.01;
                    if (depth > bestDepth) {
                        vec2 T = normalize(q - prev + 1e-5);
                        float tl = dot(vec3(T, 0.0), Ld);
                        float diffT = sqrt(max(1.0 - tl * tl, 0.0));     // Kajiya-style hair lighting
                        float specT = pow(diffT, 1.0 / max(roughness * roughness, 1e-3) * 0.25);
                        vec3 rootCol = aurea_unpremultiply(rc).rgb;
                        vec3 col = mix(hairColor.rgb, rootCol, colorInheritance / 100.0);
                        float li = lightIntensity / 100.0;
                        vec3 lit = col * (ambient / 100.0 + diffuse / 100.0 * diffT * li * lightColor.rgb)
                                 + lightColor.rgb * specT * specular / 100.0 * li * (0.3 + along);
                        float op = cov * hairOpacity / 100.0;
                        best = vec4(lit * op, op);
                        bestDepth = depth;
                    }
                }
                prev = q;
            }
        }
    }
    return best + base * (1.0 - best.a);
}
