// CC Glue Gun (original reimplementation).
// A tube of glue along the trail polyline; Density makes it beaded.
#define N 24
vec2 trailAt(int i) {
    if (i == 0) return trail0;
    if (i == 1) return trail1;
    if (i == 2) return trail2;
    if (i == 3) return trail3;
    if (i == 4) return trail4;
    if (i == 5) return trail5;
    if (i == 6) return trail6;
    if (i == 7) return trail7;
    if (i == 8) return trail8;
    if (i == 9) return trail9;
    if (i == 10) return trail10;
    if (i == 11) return trail11;
    if (i == 12) return trail12;
    if (i == 13) return trail13;
    if (i == 14) return trail14;
    if (i == 15) return trail15;
    if (i == 16) return trail16;
    if (i == 17) return trail17;
    if (i == 18) return trail18;
    if (i == 19) return trail19;
    if (i == 20) return trail20;
    if (i == 21) return trail21;
    if (i == 22) return trail22;
    if (i == 23) return trail23;
    return brushPosition;
}

vec4 aurea_main(vec2 uv) {
    vec4 base = texture(aurea_source, uv);
    vec2 p = aurea_uv_to_px(uv);
    float scale = max(aurea.layer.x, aurea.layer.y) / 1000.0;
    float w0 = strokeWidth * 0.5 * scale;
    int count = int(trailCount + 0.5);
    float bestD = 1e9, bestS = 0.0, run = 0.0, sgn = 1.0;
    vec2 bestDir = vec2(1.0, 0.0);
    if (count < 2) {
        bestD = length(p - aurea_uv_to_px(brushPosition));
    } else {
        vec2 a = aurea_uv_to_px(trailAt(0));
        for (int i = 1; i < N; i++) {
            if (i >= count) break;
            vec2 b = aurea_uv_to_px(trailAt(i));
            vec2 ba = b - a;
            float L = length(ba);
            float h = clamp(dot(p - a, ba) / max(L * L, 1e-6), 0.0, 1.0);
            float d = length(p - a - ba * h);
            if (d < bestD) { bestD = d; bestS = run + h * L; bestDir = L > 1e-4 ? ba / L : bestDir;
                             sgn = sign(dot(p - a, vec2(-ba.y, ba.x)) + 1e-6); }
            run += L;
            a = b;
        }
        float d = length(p - aurea_uv_to_px(brushPosition));
        if (d < bestD) { bestD = d; bestS = run; }
    }
    // beads: width swells periodically along the stroke
    float bead = 1.0 + 0.35 * (density / 20.0) * sin(bestS / max(w0, 1.0) * 1.6);
    float w = w0 * bead;
    if (bestD > w + 1.0) return base;
    float x = clamp(bestD / w, 0.0, 1.0);
    float hgt = sqrt(max(1.0 - x * x, 0.0));
    vec2 side = vec2(-bestDir.y, bestDir.x);
    vec3 N3 = normalize(vec3(side * sgn * x, hgt + 0.05));
    vec2 look = -N3.xy * w * strength / 50.0;        // refraction through the glue
    vec4 under = aurea_unpremultiply(texture(aurea_source, uv + aurea_px_to_uv(look)));
    vec3 L = normalize(vec3(cos(lightDirection), sin(lightDirection), 0.7));
    float diff = max(dot(N3, L), 0.0);
    vec3 H = normalize(L + vec3(0.0, 0.0, 1.0));
    float spec = pow(max(dot(N3, H), 0.0), min(2.0 / max(roughness * roughness, 1e-4), 2000.0));
    float li = lightIntensity / 100.0;
    vec3 env = mix(under.rgb, vec3(aurea_luma(under.rgb)), 0.2);
    vec3 col = env * (ambient / 100.0 + diffuse / 100.0 * diff * li)
             + spec * specular / 100.0 * li
             + (1.0 - hgt) * reflection / 100.0 * 0.25;
    float a = clamp(w - bestD + 0.5, 0.0, 1.0);
    vec4 glue = vec4(col * a, a);
    return glue + base * (1.0 - a);
}
