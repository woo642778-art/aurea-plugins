// CC Particle Systems II (original reimplementation).
// Stateless: every particle's state is a closed-form function of its birth
// index, so preview, scrubbing and export always agree.
#define MAXP 200
float h1(float n) { return fract(sin(n * 12.9898 + randomSeed * 78.233) * 43758.5453); }

vec2 driftPos(vec2 p0, vec2 v0, float g, float k, float t) {
    // linear drag k: v' = -k v + g
    if (k < 1e-3) return p0 + v0 * t + vec2(0.0, 0.5 * g * t * t);
    float e = (1.0 - exp(-k * t)) / k;
    return p0 + v0 * e + vec2(0.0, g * (t - e) / k);
}

vec4 aurea_main(vec2 uv) {
    vec4 base = texture(aurea_source, uv);
    vec2 p = aurea_uv_to_px(uv);
    vec2 prod = aurea_uv_to_px(producer);
    float scale = max(aurea.layer.x, aurea.layer.y) / 1000.0;   // AE-like units per 1000 px
    float rate = birthRate * 30.0;
    float t = aurea.time.x;
    int anim = int(animation + 0.5);
    int ptype = int(particleType + 0.5);
    int mode = int(transferMode + 0.5);
    float drag = resistance / 100.0 * 4.0 + (anim == 3 ? 3.0 : 0.0);
    float grav = gravity * 100.0 * scale * (anim == 5 ? -0.5 : 1.0);
    float alive = min(rate * longevity * 1.5 + 1.0, float(MAXP));
    float baseIdx = floor(t * rate);
    vec2 axis = vec2(sin(direction), -cos(direction));
    vec4 acc = vec4(0.0);
    for (int k = 0; k < MAXP; k++) {
        if (float(k) >= alive || rate <= 0.0) break;
        float idx = baseIdx - float(k);
        if (idx < 0.0) break;
        float tb = idx / rate;
        float life = longevity * (0.75 + 0.5 * h1(idx + 3.1));
        float age = t - tb;
        if (age < 0.0 || age > life) continue;
        float u = age / life;
        // birth position inside the producer ellipse
        float ra = sqrt(h1(idx + 1.7)), th = h1(idx + 2.3) * 6.2831853;
        vec2 p0 = prod + vec2(cos(th) * radiusX, sin(th) * radiusY) * ra;
        // initial velocity
        float sp = velocity * 100.0 * scale * (0.5 + 0.5 * h1(idx + 4.9));
        float rnd = h1(idx + 5.3) * 6.2831853;
        vec2 dir = vec2(cos(rnd), sin(rnd));
        if (anim == 1) {
            float spread = (h1(idx + 6.1) - 0.5) * 0.1 * extra;
            dir = axis + vec2(axis.y, -axis.x) * spread;
        } else if (anim == 2) {
            float a = direction + (h1(idx + 6.7) - 0.5) * 0.35 * extra;
            dir = vec2(sin(a), -cos(a));
        } else if (anim == 5) {
            dir = normalize(vec2((h1(idx + 7.3) - 0.5) * 0.6 * extra, -1.0));
            sp *= 0.5;
        }
        vec2 pos = driftPos(p0, dir * sp, grav, drag, age);
        if (anim == 4 || anim == 6) {          // twirl / vortex around the producer
            vec2 rel = pos - prod;
            float ang = age * extra * (anim == 4 ? 1.5 : 3.0) / (1.0 + length(rel) / (200.0 * scale));
            float cs = cos(ang), sn = sin(ang);
            pos = prod + vec2(cs * rel.x - sn * rel.y, sn * rel.x + cs * rel.y);
        }
        float sz = mix(birthSize, deathSize, u) * 40.0 * scale;
        sz *= 1.0 + sizeVariation / 100.0 * (h1(idx + 8.9) - 0.5) * 2.0;
        sz = max(sz, 0.5);
        vec2 d = p - pos;
        float r = length(d);
        float shape = 0.0;
        if (ptype == 0 || ptype == 6) {       // line / motion square: streak along velocity
            vec2 vel = dir * sp * exp(-drag * age) + vec2(0.0, grav * age);
            vec2 vd = length(vel) > 1e-3 ? normalize(vel) : vec2(0.0, 1.0);
            float L = max(length(vel) * 0.04, sz);
            float along = clamp(dot(d, vd), -L, 0.0);
            float dist = length(d - vd * along);
            float w = ptype == 0 ? max(sz * 0.15, 0.75) : sz * 0.5;
            shape = clamp(w - dist + 0.5, 0.0, 1.0);
        } else if (ptype == 1) {              // star
            vec2 q = abs(d) / sz;
            shape = clamp(1.0 - (q.x * q.y * 8.0 + max(q.x, q.y) * 0.35), 0.0, 1.0);
            shape = max(shape, exp(-r * r / (sz * sz * 0.08)));
        } else if (ptype == 2) {              // faded sphere
            shape = exp(-r * r / (sz * sz * 0.35));
        } else if (ptype == 3) {              // shaded sphere
            float z = 1.0 - (r * r) / (sz * sz);
            shape = clamp((sz - r) + 0.5, 0.0, 1.0) * (0.35 + 0.65 * sqrt(max(z, 0.0)));
        } else if (ptype == 4) {              // bubble ring
            shape = clamp(1.5 - abs(r - sz * 0.8) / max(sz * 0.12, 0.6), 0.0, 1.0) * 0.8
                  + clamp((sz - r) + 0.5, 0.0, 1.0) * 0.15;
        } else {                              // lens fade
            shape = smoothstep(sz, sz * 0.4, r) * (0.6 + 0.4 * smoothstep(sz * 0.4, 0.0, r));
        }
        if (shape <= 0.0) continue;
        vec3 col = mix(birthColor.rgb, deathColor.rgb, u);
        float a = shape * maxOpacity / 100.0 * (1.0 - u * u);
        if (mode == 0 || mode == 3) acc += vec4(col * a, a) * (1.0 - acc.a);
        else if (mode == 1) acc = vec4(acc.rgb + col * a - acc.rgb * col * a, min(acc.a + a, 1.0));
        else acc = vec4(acc.rgb + col * a, min(acc.a + a, 1.0));
    }
    if (mode == 3) acc = vec4(acc.rgb, 1.0);  // particles over black
    if (compositeOriginal > 0.5) return acc + base * (1.0 - acc.a);
    return acc;
}
