// CC Particle World (original reimplementation).
// World units: the frame is ~1 unit tall at the default camera distance of 2.
// x right, y down, z away from the camera (After Effects convention).
#define MAXP 180
float h1(float n) { return fract(sin(n * 12.9898 + randomSeed * 78.233) * 43758.5453); }

mat3 rotXYZ(float ax, float ay, float az) {
    float cx = cos(ax), sx = sin(ax), cy = cos(ay), sy = sin(ay), cz = cos(az), sz = sin(az);
    mat3 X = mat3(1, 0, 0, 0, cx, sx, 0, -sx, cx);
    mat3 Y = mat3(cy, 0, -sy, 0, 1, 0, sy, 0, cy);
    mat3 Z = mat3(cz, sz, 0, -sz, cz, 0, 0, 0, 1);
    return Z * Y * X;
}

vec3 drift(vec3 p0, vec3 v0, float g, float k, float t) {
    if (k < 1e-3) return p0 + v0 * t + vec3(0.0, 0.5 * g * t * t, 0.0);
    float e = (1.0 - exp(-k * t)) / k;
    return p0 + v0 * e + vec3(0.0, g * (t - e) / k, 0.0);
}

vec4 aurea_main(vec2 uv) {
    vec4 base = texture(aurea_source, uv);
    vec2 p = aurea_uv_to_px(uv);
    float H = aurea.layer.y;
    vec2 C = aurea.layer.xy * 0.5;
    float f = 0.5 / tan(radians(fov) * 0.5);           // focal length in frame heights
    mat3 R = rotXYZ(rotX, rotY, rotZ);
    mat3 Ri = transpose(R);
    // camera looks at the origin from -z, orbiting with the rotations
    float t = aurea.time.x;
    float rate = birthRate * 30.0;
    int anim = int(animation + 0.5), ptype = int(particleType + 0.5), mode = int(transferMode + 0.5);
    int fa = int(floorAction + 0.5);
    float drag = resistance / 100.0 * 4.0 + (anim == 3 ? 3.0 : 0.0);
    float g = gravity * (anim == 6 ? -0.5 : 1.0);
    float alive = min(rate * longevity * 1.5 + 1.0, float(MAXP));
    float baseIdx = floor(t * rate);
    vec3 prod = vec3(posX, posY, posZ);
    vec3 axis = vec3(sin(extraAngle), -cos(extraAngle), 0.0);
    vec4 acc = vec4(0.0);

    if (showGrid > 0.5) {                                // floor grid at y = floorY
        vec3 ro = R * vec3(0.0, 0.0, -camDistance);
        vec3 rd = R * normalize(vec3((p - C) / H, f));
        if (abs(rd.y) > 1e-4) {
            float tt = (floorY - ro.y) / rd.y;
            if (tt > 0.0) {
                vec2 w = (ro + rd * tt).xz * 10.0;
                vec2 gl = abs(fract(w - 0.5) - 0.5) / max(fwidth(w), 1e-4);
                float line = 1.0 - clamp(min(gl.x, gl.y), 0.0, 1.0);
                float fade = exp(-tt * 0.25);
                acc += vec4(vec3(0.3, 0.6, 1.0), 1.0) * line * 0.5 * fade;
            }
        }
    }

    for (int k = 0; k < MAXP; k++) {
        if (float(k) >= alive || rate <= 0.0) break;
        float idx = baseIdx - float(k);
        if (idx < 0.0) break;
        float life = longevity * (0.75 + 0.5 * h1(idx + 3.1));
        float age = t - idx / rate;
        if (age < 0.0 || age > life) continue;
        float u = age / life;
        vec3 rp = vec3(h1(idx + 1.1), h1(idx + 1.7), h1(idx + 2.3)) * 2.0 - 1.0;
        vec3 p0 = prod + rp * vec3(radX, radY, radZ);
        float th = h1(idx + 4.1) * 6.2831853, ph = acos(2.0 * h1(idx + 4.7) - 1.0);
        vec3 dir = vec3(sin(ph) * cos(th), cos(ph), sin(ph) * sin(th));
        float sp = velocity * (0.5 + 0.5 * h1(idx + 5.3));
        if (anim == 1) dir = normalize(axis + dir * 0.05 * extra);
        else if (anim == 2) dir = normalize(axis + dir * 0.35 * extra);
        else if (anim == 6) { dir = normalize(vec3(dir.x * 0.3 * extra, -1.0, dir.z * 0.3 * extra)); sp *= 0.5; }
        else if (anim == 7) dir = normalize(vec3(1.0, dir.y * 0.2 * extra, dir.z * 0.2 * extra));
        else if (anim == 8) dir = normalize(dir + vec3(sin(idx * 0.37), cos(idx * 0.21), sin(idx * 0.13)) * extra);
        vec3 pos = drift(p0, dir * sp, g, drag, age);
        if (anim == 4 || anim == 5) {
            vec3 rel = pos - prod;
            float ang = age * extra * (anim == 4 ? 2.0 : 4.0) / (1.0 + length(rel.xz) * 4.0);
            float cs = cos(ang), sn = sin(ang);
            pos = prod + vec3(cs * rel.x - sn * rel.z, rel.y, sn * rel.x + cs * rel.z);
        }
        if (fa > 0 && pos.y > floorY) {
            pos.y = fa == 1 ? floorY - (pos.y - floorY) * 0.5 : floorY;
        }
        // to camera space
        vec3 v = Ri * pos - vec3(0.0, 0.0, -camDistance);
        if (v.z < 0.05) continue;
        vec2 sc = C + v.xy / v.z * f * H;
        float sz = mix(birthSize, deathSize, u) * (1.0 + sizeVariation / 100.0 * (h1(idx + 8.9) - 0.5) * 2.0);
        float spx = max(sz * 0.25 * f * H / v.z, 0.5);
        vec2 d = p - sc;
        float r = length(d);
        if (r > spx * 3.0 + 40.0) continue;
        float shape;
        if (ptype == 0 || ptype == 6) {
            vec3 vel = dir * sp * exp(-drag * age) + vec3(0.0, g * age, 0.0);
            vec3 v2 = Ri * (pos - vel * 0.04) - vec3(0.0, 0.0, -camDistance);
            vec2 tail = C + v2.xy / max(v2.z, 0.05) * f * H;
            vec2 sd = tail - sc;
            float L = max(length(sd), 1e-3);
            float along = clamp(dot(d, sd / L), 0.0, L);
            float dist = length(d - sd / L * along);
            float w = ptype == 0 ? max(spx * 0.15, 0.75) : spx * 0.5;
            shape = clamp(w - dist + 0.5, 0.0, 1.0);
        } else if (ptype == 1) {
            vec2 q = abs(d) / spx;
            shape = max(clamp(1.0 - (q.x * q.y * 8.0 + max(q.x, q.y) * 0.35), 0.0, 1.0), exp(-r * r / (spx * spx * 0.08)));
        } else if (ptype == 2) {
            shape = exp(-r * r / (spx * spx * 0.35));
        } else if (ptype == 3) {
            float z = 1.0 - r * r / (spx * spx);
            shape = clamp(spx - r + 0.5, 0.0, 1.0) * (0.35 + 0.65 * sqrt(max(z, 0.0)));
        } else if (ptype == 4) {
            shape = clamp(1.5 - abs(r - spx * 0.8) / max(spx * 0.12, 0.6), 0.0, 1.0) * 0.8 + clamp(spx - r + 0.5, 0.0, 1.0) * 0.15;
        } else {
            shape = smoothstep(spx, spx * 0.4, r) * (0.6 + 0.4 * smoothstep(spx * 0.4, 0.0, r));
        }
        if (shape <= 0.0) continue;
        vec3 col = mix(birthColor.rgb, deathColor.rgb, u);
        float a = shape * maxOpacity / 100.0 * (1.0 - u * u);
        if (mode == 0 || mode == 3) acc += vec4(col * a, a) * (1.0 - acc.a);
        else if (mode == 1) acc = vec4(acc.rgb + col * a - acc.rgb * col * a, min(acc.a + a, 1.0));
        else acc = vec4(acc.rgb + col * a, min(acc.a + a, 1.0));
    }
    if (mode == 3) acc.a = 1.0;
    if (compositeOriginal > 0.5) return acc + base * (1.0 - acc.a);
    return acc;
}
