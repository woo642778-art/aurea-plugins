// CC Snowfall (original reimplementation): 5 depth layers of soft flakes.
float h1(float n) { return fract(sin(n * 12.9898 + randomSeed * 78.233) * 43758.5453); }
float h2(vec2 c) { return h1(dot(c, vec2(1.0, 157.0))); }

vec4 aurea_main(vec2 uv) {
    vec4 base = texture(aurea_source, uv);
    vec2 p = aurea_uv_to_px(uv);
    vec2 S = aurea.layer.xy;
    float scale = S.y / 1080.0;
    float t = aurea.time.x;
    float bgLum = aurea_luma(aurea_unpremultiply(base).rgb);
    float snow = 0.0;
    const int LAYERS = 5;
    for (int l = 0; l < LAYERS; l++) {
        float fl = float(l);
        float z = mix(1.0, 1.0 - 0.8 * sceneDepth / 10000.0, fl / float(LAYERS - 1));
        float density = max(flakes, 1.0) / float(LAYERS);
        float cell = sqrt(S.x * S.y / density) * (1.0 + spread / 200.0);
        vec2 drift = vec2(wind, speed) * scale * z * t;
        vec2 q = p - drift;
        vec2 c0 = floor(q / cell);
        for (int j = -1; j <= 1; j++)
        for (int i = -1; i <= 1; i++) {
            vec2 id = c0 + vec2(i, j);
            vec2 key = id + fl * 113.0;
            float sv = 1.0 + speedVariation / 100.0 * (h2(key + 4.4) - 0.5);
            float wv = 1.0 + windVariation / 100.0 * (h2(key + 5.5) - 0.5);
            vec2 extra = vec2(wind * (wv - 1.0), speed * (sv - 1.0)) * scale * z * t;
            float wa = wiggleAmount * scale * z * (1.0 + wiggleVariation / 100.0 * (h2(key + 6.6) - 0.5));
            vec2 wig = vec2(sin(t * wiggleFrequency * 6.2831853 + h2(key + 7.7) * 6.2831853),
                            cos(t * wiggleFrequency * 4.1 + h2(key + 8.8) * 6.2831853) * 0.3) * wa;
            vec2 c = (id + vec2(h2(key + 1.1), h2(key + 2.2))) * cell + extra + wig;
            float sz = flakeSize * 0.5 * scale * z * (1.0 + sizeVariation / 100.0 * (h2(key + 3.3) - 0.5) * 2.0);
            sz = max(sz, 0.4);
            vec2 d = q - c;
            float r = length(d);
            snow += smoothstep(sz + 0.75, sz * 0.3, r) * (0.4 + 0.6 * z);
        }
    }
    snow = clamp(snow, 0.0, 1.0);
    float a = clamp(snow * opacity / 100.0, 0.0, 1.0);
    vec3 fc = color.rgb * mix(1.0, 0.6 + bgLum, bgIllumination / 100.0);
    vec4 flake = vec4(fc * a, a);
    if (compositeOriginal < 0.5) return flake;
    if (int(transferMode + 0.5) == 1) return vec4(max(base.rgb, fc * a + base.rgb * (1.0 - a)), max(base.a, a));
    return flake + base * (1.0 - a);
}
