// CC Mr. Mercury (original reimplementation).
// Blobs follow closed-form ballistic paths; a metaball field merges them, its
// gradient gives a normal, and the surface refracts the layer's own colors.
#define MAXB 96
float h1(float n) { return fract(sin(n * 12.9898 + randomSeed * 78.233) * 43758.5453); }

vec4 aurea_main(vec2 uv) {
    vec2 p = aurea_uv_to_px(uv);
    vec2 prod = aurea_uv_to_px(producer);
    float scale = max(aurea.layer.x, aurea.layer.y) / 1000.0;
    float t = aurea.time.x;
    float rate = birthRate * 15.0;
    int anim = int(animation + 0.5);
    float drag = resistance / 100.0 * 4.0;
    float grav = gravity * 150.0 * scale * (anim == 3 ? -0.4 : 1.0);
    float alive = min(rate * longevity * 1.5 + 1.0, float(MAXB));
    float baseIdx = floor(t * rate);
    vec2 axis = vec2(sin(direction), -cos(direction));
    float infl = blobInfluence / 100.0;

    float F = 0.0;
    vec2 grad = vec2(0.0);
    vec2 srcAcc = vec2(0.0);
    float srcW = 0.0;
    for (int k = 0; k < MAXB; k++) {
        if (float(k) >= alive || rate <= 0.0) break;
        float idx = baseIdx - float(k);
        if (idx < 0.0) break;
        float life = longevity * (0.75 + 0.5 * h1(idx + 3.1));
        float age = t - idx / rate;
        if (age < 0.0 || age > life) continue;
        float u = age / life;
        float ra = sqrt(h1(idx + 1.7)), th = h1(idx + 2.3) * 6.2831853;
        vec2 p0 = prod + vec2(cos(th) * radiusX, sin(th) * radiusY) * ra;
        float sp = velocity * 100.0 * scale * (0.5 + 0.5 * h1(idx + 4.9));
        float a = h1(idx + 5.3) * 6.2831853;
        vec2 dir = vec2(cos(a), sin(a));
        if (anim == 1) dir = normalize(axis + vec2(axis.y, -axis.x) * (h1(idx + 6.1) - 0.5) * 0.1 * extra);
        else if (anim == 2) { float b = direction + (h1(idx + 6.7) - 0.5) * 0.4 * extra; dir = vec2(sin(b), -cos(b)); }
        else if (anim == 3) dir = normalize(vec2((h1(idx + 7.3) - 0.5) * 0.6 * extra, -1.0));
        else if (anim == 4) { dir = axis; sp *= 1.5; }
        vec2 pos;
        if (drag < 1e-3) pos = p0 + dir * sp * age + vec2(0.0, 0.5 * grav * age * age);
        else { float e = (1.0 - exp(-drag * age)) / drag; pos = p0 + dir * sp * e + vec2(0.0, grav * (age - e) / drag); }
        float s = mix(blobBirthSize, blobDeathSize, u) * 80.0 * scale * infl;
        vec2 d = p - pos;
        float R2 = 4.0 * s * s + 1.0;                  // compact kernel, radius 2s
        float x = dot(d, d) / R2;
        if (x >= 1.0) continue;
        float om = 1.0 - x;
        float w = om * om * om * 4.0;                  // = 1 at distance ~1.17 s from one blob
        F += w;
        grad += -24.0 * om * om * d / R2;
        srcAcc += p0 * w;                // where this blob's material came from
        srcW += w;
    }
    if (F < 0.5) return vec4(0.0);
    float gl = max(length(grad), 1e-5);
    float edge = clamp((F - 1.0) / gl + 0.5, 0.0, 1.0);   // ~1 px anti-aliased rim
    // pseudo-3D normal: steep at the rim, flat in the middle
    float R0 = 0.5 * (blobBirthSize + blobDeathSize) * 80.0 * scale * infl;
    vec3 N = normalize(vec3(-grad / F * R0 * 0.6, 1.0));
    vec2 home = srcW > 0.0 ? srcAcc / srcW : p;
    vec2 look = home + N.xy * 60.0 * scale;   // refract the layer around the blob's origin
    vec4 src = aurea_unpremultiply(texture(aurea_source, uv + aurea_px_to_uv(look - p)));
    vec3 base = mix(src.rgb, vec3(aurea_luma(src.rgb)) * 0.8 + 0.1, metal / 100.0 * 0.6);
    vec3 L = normalize(vec3(cos(lightDirection), sin(lightDirection), 0.8));
    float diff = max(dot(N, L), 0.0);
    vec3 H = normalize(L + vec3(0.0, 0.0, 1.0));
    float shin = 2.0 / max(roughness * roughness, 1e-4);
    float spec = pow(max(dot(N, H), 0.0), min(shin, 2000.0));
    float li = lightIntensity / 100.0;
    vec3 col = base * (ambient / 100.0 + diffuse / 100.0 * diff * li * lightColor.rgb)
             + lightColor.rgb * spec * specular / 100.0 * li;
    return vec4(col * edge, edge);
}
