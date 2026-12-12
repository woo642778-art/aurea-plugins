// CC Bubbles (original reimplementation): one bubble per cell of a scrolling grid.
float h1(float n) { return fract(sin(n * 12.9898 + randomSeed * 78.233) * 43758.5453); }
float h2(vec2 c) { return h1(dot(c, vec2(1.0, 157.0))); }

vec4 aurea_main(vec2 uv) {
    vec2 p = aurea_uv_to_px(uv);
    vec2 S = aurea.layer.xy;
    float cell = sqrt(S.x * S.y / max(bubbleAmount, 1.0));
    float t = aurea.time.x;
    int refl = int(reflectionType + 0.5), shade = int(shadingType + 0.5);
    vec4 best = vec4(0.0);
    float bestZ = -1.0;
    float cx = floor(p.x / cell);
    for (int i = -1; i <= 1; i++) {
        float col = cx + float(i);
        float colSpeed = bubbleSpeed * cell * 2.0 * (0.6 + 0.8 * h1(col * 3.7 + 1.0));
        float y = p.y + t * colSpeed;                     // the column scrolls upward
        float cy = floor(y / cell);
        for (int j = -1; j <= 1; j++) {
            vec2 id = vec2(col, cy + float(j));
            float r = cell * 0.42 * bubbleSize * (0.45 + 0.55 * h2(id + 0.3));
            vec2 c = (id + vec2(0.3 + 0.4 * h2(id + 1.1), 0.5)) * cell;
            c.x += wobbleAmplitude * sin(t * wobbleFrequency * 6.2831853 + h2(id + 2.7) * 6.2831853);
            c.y -= t * colSpeed;                          // back to layer space
            vec2 d = p - c;
            float rr = length(d);
            if (rr >= r + 1.0) continue;
            float z = h2(id + 5.1);
            if (z < bestZ) continue;
            vec2 q = d / r;
            float q2 = dot(q, q);
            float nz = sqrt(max(1.0 - q2, 0.0));
            // colour picked from where the bubble is, seen through the sphere
            vec2 look = refl == 0 ? c + q * r * 0.55 * (1.0 - nz * 0.5) : c - q * r * 0.9;
            vec4 s = aurea_unpremultiply(texture(aurea_source, uv + aurea_px_to_uv(look - p)));
            vec3 rgb = s.rgb;
            float hl = pow(max(dot(normalize(vec3(q, nz)), normalize(vec3(-0.5, -0.6, 0.6))), 0.0), refl == 0 ? 40.0 : 12.0);
            rgb += hl * (refl == 0 ? 0.9 : 0.5);
            if (refl == 1) rgb = mix(rgb, vec3(aurea_luma(rgb)), 0.3) * (0.6 + 0.6 * nz);
            float a = clamp(r - rr + 0.5, 0.0, 1.0) * max(s.a, 0.0);
            if (shade == 1) rgb += (1.0 - nz) * 0.4;
            else if (shade == 2) rgb *= 0.4 + 0.6 * nz;
            else if (shade == 3) a *= 1.0 - nz * 0.8;
            else if (shade == 4) a *= nz;
            best = vec4(rgb * a, a);
            bestZ = z;
        }
    }
    return best;
}
