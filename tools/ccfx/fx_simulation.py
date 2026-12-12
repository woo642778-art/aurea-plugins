from lib import F, I, A, PT, C, B, E, LI, PROPERTY_OPTIONS

BALL_ACTION = r"""
vec3 ba_rotate(vec3 q_p, int q_axis, float q_a) {
    float c = cos(q_a); float s = sin(q_a);
    if (q_axis == 0) return vec3(q_p.x, c * q_p.y - s * q_p.z, s * q_p.y + c * q_p.z);
    if (q_axis == 1) return vec3(c * q_p.x + s * q_p.z, q_p.y, -s * q_p.x + c * q_p.z);
    return vec3(c * q_p.x - s * q_p.y, s * q_p.x + c * q_p.y, q_p.z);
}
vec4 aurea_main(vec2 uv) {
    vec2 Lsz = aurea.layer.xy;
    vec2 Pl = aurea_layer_uv(uv) * Lsz - Lsz * 0.5;
    float g = max(gridSpacing, 2.0);
    float br = g * 0.5 * ballSize / 100.0;
    int axis = cc_i(rotationAxis);
    float c = cos(rotation);
    vec2 est = Pl;
    if (axis == 0) est.y = abs(c) > 0.05 ? Pl.y / c : Pl.y * 20.0;
    else if (axis == 1) est.x = abs(c) > 0.05 ? Pl.x / c : Pl.x * 20.0;
    else est = cc_rot(Pl, -rotation);
    vec4 tw0 = cc_tex(aurea_uv_from_layer((est + Lsz * 0.5) / Lsz));
    est = cc_rot(est, -twistAngle * cc_prop(aurea_unpremultiply(tw0), twistProperty));
    vec2 cell0 = floor((est + Lsz * 0.5) / g);
    vec4 best = vec4(0.0);
    float bestZ = 1e9;
    for (int j = -2; j <= 2; ++j) {
        for (int i = -2; i <= 2; ++i) {
            vec2 cell = cell0 + vec2(float(i), float(j));
            vec2 gl = (cell + 0.5) * g;
            if (gl.x < 0.0 || gl.y < 0.0 || gl.x > Lsz.x || gl.y > Lsz.y) continue;
            vec4 col = cc_tex(aurea_uv_from_layer(gl / Lsz));
            if (col.a < 0.01) continue;
            vec4 sc = aurea_unpremultiply(col);
            vec2 gp = gl - Lsz * 0.5;
            vec3 rnd = cc_h32(cell + floor(instabilityState * 10.0));
            vec3 p3 = vec3(gp, 0.0) + (rnd - 0.5) * 2.0 * scatter;
            p3.xy = cc_rot(p3.xy, twistAngle * cc_prop(sc, twistProperty));
            p3 = ba_rotate(p3, axis, rotation);
            vec2 d = Pl - p3.xy;
            float dd = dot(d, d);
            if (dd < br * br && p3.z < bestZ) {
                float nz = sqrt(1.0 - dd / (br * br));
                vec3 N = vec3(d / br, -nz);
                vec3 L = normalize(vec3(-0.5, -0.6, -0.65));
                float dif = max(dot(N, L), 0.0);
                float spe = pow(max(dot(reflect(L, N), vec3(0.0, 0.0, 1.0)), 0.0), 30.0);
                vec3 rgb = sc.rgb * (0.35 + 0.75 * dif) + vec3(spe) * 0.6;
                float edge = smoothstep(br, br - 1.0, sqrt(dd));
                best = vec4(rgb * sc.a * edge, sc.a * edge);
                bestZ = p3.z;
            }
        }
    }
    return best;
}
"""

BUBBLES = r"""
vec4 aurea_main(vec2 uv) {
    vec2 P = cc_px(uv);
    float rs = max(bubbleSize, 2.0);
    float cs = rs * 3.0;
    float t = aurea.time.x;
    vec2 Q = vec2(P.x, P.y + t * bubbleSpeed * 120.0);
    vec2 cell0 = floor(Q / cs);
    vec4 outc = vec4(0.0);
    float density = clamp(bubbleAmount / 200.0, 0.0, 1.0);
    for (int j = -1; j <= 1; ++j) {
        for (int i = -1; i <= 1; ++i) {
            vec2 cell = cell0 + vec2(float(i), float(j));
            vec3 h = cc_h32(cell * 1.37 + 11.0);
            if (h.z > density) continue;
            float r = rs * (0.55 + 0.45 * cc_h12(cell + 3.1));
            vec2 c = (cell + 0.2 + 0.6 * h.xy) * cs;
            c.x += wobbleAmplitude * sin(t * wobbleFrequency * 6.2831853 + h.x * 40.0);
            vec2 d = Q - c;
            float dl = length(d);
            if (dl > r) continue;
            vec2 nrm = d / r;
            float nz = sqrt(max(1.0 - dot(nrm, nrm), 0.0));
            vec2 sc = c - vec2(0.0, t * bubbleSpeed * 120.0);
            vec2 suv;
            if (cc_i(reflectionType) == 0) suv = cc_uv(sc - nrm * r * 1.2);
            else suv = cc_uv(sc + nrm * r * 3.0 * (1.0 - nz));
            vec4 img = aurea_unpremultiply(cc_tex(suv));
            vec3 rgb = img.rgb;
            float rim = pow(1.0 - nz, 3.0);
            if (cc_i(reflectionType) == 1) rgb = mix(rgb, vec3(aurea_luma(rgb)), 0.5) * (0.6 + 1.2 * nz);
            float a = max(img.a, 0.6);
            int sh = cc_i(shadingType);
            if (sh == 1) rgb += vec3(0.25) * rim;
            else if (sh == 2) rgb *= 1.0 - 0.6 * rim;
            else if (sh == 3) a *= mix(0.15, 1.0, rim);
            else if (sh == 4) a *= mix(1.0, 0.2, rim);
            vec2 hl = nrm - vec2(-0.35, -0.4);
            rgb += vec3(1.0) * smoothstep(0.25, 0.0, length(hl)) * 0.9 + vec3(rim * 0.4);
            float edge = smoothstep(r, r - 1.2, dl);
            vec4 bub = vec4(rgb * a * edge, a * edge);
            outc = cc_over(bub, outc);
        }
    }
    return outc;
}
"""

DRIZZLE = r"""
vec2 dz_grad(vec2 q_p) {
    float cs = 140.0 * max(spreading, 10.0) / 100.0;
    float life = max(longevity, 0.05);
    float t = aurea.time.x;
    vec2 cell0 = floor(q_p / cs);
    vec2 g = vec2(0.0);
    float wl = max(cs * 0.08, 3.0);
    for (int j = -1; j <= 1; ++j) {
        for (int i = -1; i <= 1; ++i) {
            vec2 cell = cell0 + vec2(float(i), float(j));
            for (int k = 0; k < 3; ++k) {
                float hk = cc_h12(cell + float(k) * 7.7);
                float ph = t / life + hk;
                float gen = floor(ph);
                float age = fract(ph);
                vec3 hr = cc_h32(cell * 3.1 + vec2(gen * 1.7, float(k)));
                if (hr.z > clamp(dripRate / 20.0, 0.0, 1.0)) continue;
                vec2 c = (cell + hr.xy) * cs;
                vec2 d = q_p - c;
                float dist = length(d);
                float radius = age * cs * 1.2;
                float x = dist - radius;
                float env = exp(-x * x / (wl * wl * max(rippling, 0.5))) * (1.0 - age);
                float dh = cos(x / wl * 3.0) * env * (rippleHeight / 100.0);
                if (dist > 1e-3) g += d / dist * dh;
            }
        }
    }
    return g;
}
vec4 aurea_main(vec2 uv) {
    vec2 P = cc_px(uv);
    vec2 g = dz_grad(P);
    vec4 c = cc_tex(cc_uv(P - g * displacement * 0.25));
    vec3 N = normalize(vec3(-g * 1.5, 1.0));
    vec3 L = normalize(vec3(cc_dir(lightDirection), 0.8));
    float sp = pow(max(dot(N, normalize(L + vec3(0.0, 0.0, 1.0))), 0.0), 60.0);
    float sh = dot(N, L) - L.z;
    vec4 s = aurea_unpremultiply(c);
    vec3 rgb = s.rgb * (1.0 + sh * 0.6) + vec3(sp) * (lightIntensity / 100.0);
    return vec4(rgb * s.a, s.a);
}
"""

HAIR = r"""
float hr_seg(vec2 q_p, vec2 q_a, vec2 q_b, out float q_t) {
    vec2 pa = q_p - q_a; vec2 ba = q_b - q_a;
    q_t = clamp(dot(pa, ba) / max(dot(ba, ba), 1e-6), 0.0, 1.0);
    return length(pa - ba * q_t);
}
vec4 aurea_main(vec2 uv) {
    vec2 P = cc_px(uv);
    float L = max(hairLength, 2.0);
    float cs = L * 0.5;
    vec2 cell0 = floor(P / cs);
    float th = max(thickness, 0.3);
    int per = int(clamp(density / 40.0, 1.0, 3.0));
    vec4 base = cc_tex(uv);
    vec4 hairc = vec4(0.0);
    float bestS = -1.0;
    vec3 Ld = normalize(vec3(cc_dir(lightDirection), 0.5));
    for (int j = -3; j <= 1; ++j) {
        for (int i = -2; i <= 2; ++i) {
            vec2 cell = cell0 + vec2(float(i), float(j));
            for (int k = 0; k < 3; ++k) {
                if (k >= per) break;
                vec3 h = cc_h32(cell * 1.91 + float(k) * 13.1);
                vec2 root = (cell + h.xy) * cs;
                vec4 rc = cc_tex(cc_uv(root));
                if (rc.a < 0.3) continue;
                float ang = -1.5707963 + (h.z - 0.5) * 2.4;
                vec2 dir = vec2(cos(ang), sin(ang));
                float m = constantMass > 0.5 ? 1.0 : (0.6 + 0.8 * cc_h11(h.x * 91.0));
                vec2 grav = vec2(0.0, weight * L * m);
                vec2 p0 = root;
                float tt;
                for (int s = 1; s <= 4; ++s) {
                    float u = float(s) / 4.0;
                    vec2 p1 = root + dir * L * u + grav * u * u;
                    float d = hr_seg(P, p0, p1, tt);
                    float su = (float(s) - 1.0 + tt) / 4.0;
                    float w = th * (1.0 - 0.6 * su);
                    if (d < w + 0.75 && su > bestS - 0.001) {
                        vec4 sc = aurea_unpremultiply(rc);
                        vec3 col = mix(hairColor.rgb, sc.rgb * hairColor.rgb, colorInheritance / 100.0);
                        vec2 tang = normalize(p1 - p0 + 1e-5);
                        float spec = pow(1.0 - abs(dot(tang, Ld.xy)), 8.0);
                        col = col * (0.55 + 0.45 * su) * (brightness / 100.0) + vec3(spec) * shading / 200.0;
                        float a = smoothstep(w + 0.75, w - 0.25, d) * opacity / 100.0;
                        hairc = cc_over(vec4(col * a, a), hairc);
                        bestS = su;
                    }
                    p0 = p1;
                }
            }
        }
    }
    return cc_over(hairc, base);
}
"""

PARTICLE_CORE = r"""
// Stateless particle: slot q_i at layer time q_t. Returns position (xy), age 0..1 (z), alive (w).
vec4 ps_state(int q_i, float q_t, vec3 q_prod, vec3 q_rad, out vec3 q_pos, out vec3 q_vel, out vec2 q_origin) {
    float fi = float(q_i);
    float life = max(longevity, 0.05) * (0.75 + 0.5 * cc_h11(fi * 1.31));
    float ph = q_t / life + cc_h11(fi * 7.13);
    float gen = floor(ph);
    float age = fract(ph) * life;
    vec3 r1 = cc_h31(fi * 17.31 + gen * 3.71);
    vec3 r2 = cc_h31(fi * 5.17 + gen * 11.3 + 0.5);
    float alive = step(r2.z, clamp(birthRate / 4.0, 0.0, 1.0)) * step(gen * life, q_t + life);
    vec3 orig = q_prod + (r1 * 2.0 - 1.0) * q_rad;
    float diag = length(aurea.layer.xy);
    float spd = velocity * 0.35 * diag * (1.0 - 0.5 * extraRandom / 100.0 * r2.x);
    vec3 dirv;
    int anim = cc_i(animation);
    float th = r1.x * 6.2831853;
    float phz = acos(clamp(r1.y * 2.0 - 1.0, -1.0, 1.0));
    vec3 sphere = vec3(sin(phz) * cos(th), sin(phz) * sin(th), cos(phz));
    vec2 d2 = cc_dir(direction);
    vec3 axis = vec3(d2, 0.0);
    if (anim == 0) dirv = sphere;
    else if (anim == 1) dirv = normalize(axis + sphere * 0.15);
    else if (anim == 2) dirv = normalize(axis + sphere * 0.5);
    else if (anim == 3) dirv = normalize(vec3(cc_rot(sphere.xy, age * 3.0), sphere.z));
    else if (anim == 4) dirv = normalize(vec3(-(orig.y - q_prod.y), orig.x - q_prod.x, 0.0) + sphere * 0.2);
    else if (anim == 5) dirv = normalize(vec3(cc_rot(axis.xy, 1.5707963), 0.0) + sphere * 0.08);
    else dirv = normalize(vec3(0.0, -1.0, 0.0) + sphere * 0.35);
    float k = max(resistance, 0.0) * 2.0;
    float travel = k > 1e-3 ? (1.0 - exp(-k * age)) / k : age;
    vec3 v0 = dirv * spd;
    float gv = gravity * 0.6 * aurea.layer.y;
    if (anim == 6) gv = -abs(gv) * 0.5;
    vec3 pos = orig + v0 * travel + vec3(0.0, 0.5 * gv * age * age, 0.0);
    if (anim == 6) pos.x += sin(age * 6.0 + r1.z * 20.0) * 0.02 * diag;
    q_pos = pos;
    q_vel = v0 * exp(-k * age) + vec3(0.0, gv * age, 0.0);
    q_origin = orig.xy;
    return vec4(pos.xy, age / life, alive);
}
float ps_star(vec2 q_d, float q_r) {
    float a = atan(q_d.y, q_d.x);
    float rr = q_r * (0.45 + 0.55 * pow(abs(cos(a * 2.5)), 6.0));
    return smoothstep(rr, rr * 0.4, length(q_d));
}
vec4 ps_draw(vec2 q_p, vec2 q_c, vec2 q_v, float q_r, float q_age, vec3 q_col) {
    int pt = cc_i(particleType);
    vec2 d = q_p - q_c;
    float a = 0.0;
    vec3 col = q_col;
    if (pt == 0) {
        vec2 tail = q_v * 0.04;
        vec2 pa = q_p - q_c; vec2 ba = -tail;
        float h = clamp(dot(pa, ba) / max(dot(ba, ba), 1e-6), 0.0, 1.0);
        float dl = length(pa - ba * h);
        a = smoothstep(q_r * 0.5 + 0.6, q_r * 0.5 - 0.4, dl) * (1.0 - h * 0.7);
    } else if (pt == 1) {
        float dl = length(d) / q_r;
        if (dl < 1.0) {
            float nz = sqrt(1.0 - dl * dl);
            vec3 N = vec3(d / q_r, nz);
            float dif = max(dot(N, normalize(vec3(-0.5, -0.6, 0.6))), 0.0);
            col = q_col * (0.3 + 0.8 * dif) + vec3(pow(dif, 20.0)) * 0.5;
            a = smoothstep(1.0, 1.0 - 1.0 / q_r, dl);
        }
    } else if (pt == 2) {
        float dl = length(d) / q_r;
        a = clamp(1.0 - dl, 0.0, 1.0);
        a *= a;
    } else if (pt == 3) {
        a = ps_star(d, q_r);
    } else if (pt == 4) {
        float dl = length(d) / q_r;
        a = smoothstep(1.0, 0.85, dl) * (0.25 + 0.75 * smoothstep(0.6, 1.0, dl));
    } else {
        vec2 ad = abs(d);
        a = step(max(ad.x, ad.y), q_r);
    }
    return vec4(col * a, a);
}
vec3 ps_color(float q_age, vec2 q_origin) {
    if (cc_i(colorMap) == 1) {
        vec4 s = aurea_unpremultiply(cc_tex(cc_uv(q_origin)));
        return s.a > 0.01 ? s.rgb : birthColor.rgb;
    }
    return mix(birthColor.rgb, deathColor.rgb, q_age);
}
vec4 ps_finish(vec4 q_parts, vec2 q_uv) {
    vec4 base = cc_tex(q_uv);
    int tm = cc_i(transferMode);
    if (tm == 0) return cc_over(q_parts, base);
    if (tm == 1) return vec4(base.rgb + q_parts.rgb - base.rgb * clamp(q_parts.rgb, 0.0, 1.0), max(base.a, q_parts.a));
    if (tm == 2) return vec4(base.rgb + q_parts.rgb, max(base.a, q_parts.a));
    return q_parts;
}
"""

PARTICLE_SYSTEMS = PARTICLE_CORE + r"""
vec4 aurea_main(vec2 uv) {
    vec2 P = cc_px(uv);
    vec3 prod = vec3(cc_px(producerPosition), 0.0);
    vec3 rad = vec3(producerRadiusX, producerRadiusY, 0.0);
    float t = aurea.time.x;
    vec4 acc = vec4(0.0);
    for (int i = 0; i < 128; ++i) {
        vec3 pos; vec3 vel; vec2 orig;
        vec4 st = ps_state(i, t, prod, rad, pos, vel, orig);
        if (st.w < 0.5) continue;
        float sv = 1.0 + (cc_h11(float(i) * 3.3) - 0.5) * sizeVariation / 50.0;
        float r = max(mix(birthSize, deathSize, st.z) * sv, 0.3);
        vec2 dd = P - pos.xy;
        if (dot(dd, dd) > (r + 2.0 + length(vel.xy) * 0.05) * (r + 2.0 + length(vel.xy) * 0.05)) continue;
        vec4 c = ps_draw(P, pos.xy, vel.xy, r, st.z, ps_color(st.z, orig));
        float op = maxOpacity / 100.0 * smoothstep(1.0, 0.85, st.z);
        acc = cc_over(c * op, acc);
    }
    return ps_finish(acc, uv);
}
"""

PARTICLE_WORLD = PARTICLE_CORE + r"""
mat3 pw_rot(float q_x, float q_y, float q_z) {
    float cx = cos(q_x); float sx = sin(q_x);
    float cy = cos(q_y); float sy = sin(q_y);
    float cz = cos(q_z); float sz = sin(q_z);
    mat3 rx = mat3(1.0, 0.0, 0.0, 0.0, cx, sx, 0.0, -sx, cx);
    mat3 ry = mat3(cy, 0.0, -sy, 0.0, 1.0, 0.0, sy, 0.0, cy);
    mat3 rz = mat3(cz, sz, 0.0, -sz, cz, 0.0, 0.0, 0.0, 1.0);
    return rz * ry * rx;
}
vec4 aurea_main(vec2 uv) {
    vec2 P = cc_px(uv);
    vec2 ctr = aurea_uv_from_layer(vec2(0.5));
    vec2 Cpx = cc_px(ctr);
    vec3 prod = vec3(cc_px(producerPosition), producerZ);
    vec3 rad = vec3(producerRadiusX, producerRadiusY, producerRadiusZ);
    mat3 R = pw_rot(cameraRotationX, cameraRotationY, cameraRotationZ);
    float f = cameraDistance * tan(0.43633) / tan(clamp(cameraFov, 0.1, 3.0) * 0.5);
    float t = aurea.time.x;
    vec4 acc = vec4(0.0);
    float accZ = 1e9;
    for (int i = 0; i < 128; ++i) {
        vec3 pos; vec3 vel; vec2 orig;
        vec4 st = ps_state(i, t, prod, rad, pos, vel, orig);
        if (st.w < 0.5) continue;
        vec3 w = R * (pos - vec3(Cpx, 0.0));
        float z = w.z + cameraDistance;
        if (z < 1.0) continue;
        float k = f / z;
        vec2 sp = Cpx + w.xy * k;
        vec2 sv2 = (R * vel).xy * k;
        float sv = 1.0 + (cc_h11(float(i) * 3.3) - 0.5) * sizeVariation / 50.0;
        float r = max(mix(birthSize, deathSize, st.z) * sv * k, 0.3);
        vec2 dd = P - sp;
        if (dot(dd, dd) > (r + 2.0 + length(sv2) * 0.05) * (r + 2.0 + length(sv2) * 0.05)) continue;
        vec4 c = ps_draw(P, sp, sv2, r, st.z, ps_color(st.z, orig));
        float op = maxOpacity / 100.0 * smoothstep(1.0, 0.85, st.z);
        acc = cc_over(c * op, acc);
    }
    return ps_finish(acc, uv);
}
"""


def particle_params(world):
    p = [F("birthRate", "Birth Rate", 2, 0, 4), F("longevity", "Longevity (sec)", 1.5, 0.05, 30),
         PT("producerPosition", "Producer Position", (0.5, 0.5))]
    if world:
        p.append(F("producerZ", "Producer Z", 0, -5000, 5000))
    p += [F("producerRadiusX", "Producer Radius X", 10, 0, 2000),
          F("producerRadiusY", "Producer Radius Y", 10, 0, 2000)]
    if world:
        p.append(F("producerRadiusZ", "Producer Radius Z", 10, 0, 2000))
    p += [E("animation", "Animation", ["Explosive", "Direction", "Cone", "Twirl", "Vortex", "Jet Sideways", "Fire"]),
          F("velocity", "Velocity", 0.6, 0, 10), F("gravity", "Gravity", 0.5, -10, 10),
          F("resistance", "Resistance", 0, 0, 10), A("direction", "Direction", 0),
          F("extraRandom", "Extra", 50, 0, 100),
          E("particleType", "Particle Type", ["Line", "Shaded Sphere", "Faded Sphere", "Star", "Bubble", "Square"], 2),
          F("birthSize", "Birth Size", 10, 0, 200), F("deathSize", "Death Size", 3, 0, 200),
          F("sizeVariation", "Size Variation (%)", 30, 0, 100), F("maxOpacity", "Max Opacity (%)", 90, 0, 100),
          E("colorMap", "Color Map", ["Birth to Death", "Origin"]),
          C("birthColor", "Birth Color", "#FFE14D"), C("deathColor", "Death Color", "#B3200A"),
          E("transferMode", "Transfer Mode", ["Composite", "Screen", "Add", "Particles Only"])]
    if world:
        p += [A("cameraRotationX", "Camera Rotation X", 0), A("cameraRotationY", "Camera Rotation Y", 0),
              A("cameraRotationZ", "Camera Rotation Z", 0), A("cameraFov", "Camera FOV", 50, 1, 170),
              F("cameraDistance", "Camera Distance", 800, 10, 10000)]
    return p


MR_MERCURY = r"""
vec4 aurea_main(vec2 uv) {
    vec2 P = cc_px(uv);
    vec2 prod = cc_px(producer);
    float t = aurea.time.x;
    float diag = length(aurea.layer.xy);
    float field = 0.0;
    vec2 grad = vec2(0.0);
    vec3 col = vec3(0.0);
    float wsum = 0.0;
    int anim = cc_i(animation);
    for (int i = 0; i < 40; ++i) {
        float fi = float(i);
        float life = max(longevity, 0.05) * (0.7 + 0.6 * cc_h11(fi * 1.7));
        float ph = t / life + cc_h11(fi * 9.1);
        float gen = floor(ph);
        float age = fract(ph) * life;
        vec3 r = cc_h31(fi * 13.7 + gen * 5.3);
        if (cc_h11(fi * 2.9 + gen) > clamp(birthRate / 2.0, 0.0, 1.0)) continue;
        if (gen * life > t + life) continue;
        vec2 org = prod + (r.xy * 2.0 - 1.0) * vec2(radiusX, radiusY);
        float ang = anim == 0 ? r.z * 6.2831853 : direction + (r.z - 0.5) * (anim == 1 ? 0.5 : (anim == 2 ? 1.2 : 0.15));
        vec2 dir = anim == 0 ? vec2(cos(ang), sin(ang)) : cc_dir(ang);
        float k = max(resistance, 0.0) * 2.0;
        float travel = k > 1e-3 ? (1.0 - exp(-k * age)) / k : age;
        vec2 c = org + dir * velocity * 0.25 * diag * (0.6 + 0.4 * r.x) * travel
                 + vec2(0.0, 0.5 * gravity * 0.5 * aurea.layer.y * age * age);
        float u = age / life;
        float rad = max(mix(blobBirthSize, blobDeathSize, u), 0.5) * (blobInfluence / 100.0);
        vec2 d = P - c;
        float d2 = max(dot(d, d), 1e-3);
        float w = rad * rad / d2;
        field += w;
        grad += -2.0 * rad * rad * d / (d2 * d2);
        vec4 sc = aurea_unpremultiply(cc_tex(cc_uv(org)));
        col += (sc.a > 0.01 ? sc.rgb : vec3(0.6)) * w;
        wsum += w;
    }
    vec4 base = cc_tex(uv);
    float a = smoothstep(0.85, 1.15, field);
    if (a <= 0.0) return cc_i(transferMode) == 1 ? base : vec4(0.0);
    vec3 c3 = col / max(wsum, 1e-5);
    vec3 N = normalize(vec3(-grad * 6.0, 1.0));
    vec3 L = normalize(vec3(cc_dir(lightDirection), lightHeight / 100.0 + 0.2));
    float dif = max(dot(N, L), 0.0);
    float spe = pow(max(dot(N, normalize(L + vec3(0.0, 0.0, 1.0))), 0.0), 60.0);
    vec4 env = aurea_unpremultiply(cc_tex(uv + cc_uv(N.xy * 20.0)));
    vec3 rgb = mix(c3, env.rgb, 0.25) * (ambient / 100.0 + diffuse / 100.0 * dif) + vec3(spe) * specular / 100.0;
    vec4 blob = vec4(rgb * a, a);
    return cc_i(transferMode) == 1 ? cc_over(blob, base) : blob;
}
"""

PIXEL_POLLY = r"""
vec4 aurea_main(vec2 uv) {
    vec2 Lsz = aurea.layer.xy;
    vec2 Pl = aurea_layer_uv(uv) * Lsz;
    float tt = max(aurea.time.x - startTime, 0.0);
    float g = max(gridSpacing, 3.0);
    if (tt <= 0.0) return cc_tex(uv);
    vec2 Fc = aurea_layer_uv(forceCenter) * Lsz;
    float s0 = force / 100.0 * 1.2;
    float gpx = gravity * 0.5 * Lsz.y;
    vec2 pg = Pl - vec2(0.0, 0.5 * gpx * tt * tt);
    vec2 est = Fc + (pg - Fc) / (1.0 + s0 * tt);
    vec2 cell0 = floor(est / g);
    int obj = cc_i(objectType);
    bool tri = obj < 2;
    bool textured = obj == 1 || obj == 3;
    vec4 best = vec4(0.0);
    float bestZ = -1e9;
    for (int j = -2; j <= 2; ++j) {
        for (int i = -2; i <= 2; ++i) {
            vec2 cell = cell0 + vec2(float(i), float(j));
            for (int h = 0; h < 2; ++h) {
                if (!tri && h == 1) break;
                vec2 c0 = (cell + 0.5) * g;
                vec2 ofs = vec2(0.0);
                if (tri) ofs = (h == 0 ? vec2(-1.0, -1.0) : vec2(1.0, 1.0)) * g / 6.0;
                c0 += ofs;
                if (c0.x < 0.0 || c0.y < 0.0 || c0.x > Lsz.x || c0.y > Lsz.y) continue;
                vec3 r = cc_h32(cell * 1.7 + float(h) * 5.1);
                float s = s0 * (1.0 + (r.x - 0.5) * speedRandomness / 100.0);
                vec2 rel = c0 - Fc;
                vec2 dirr = cc_rot(rel, (r.y - 0.5) * directionRandomness / 100.0 * 0.6);
                vec2 pos = Fc + rel + dirr * s * tt + vec2(0.0, 0.5 * gpx * tt * tt);
                float ang = spinning * (r.z - 0.5) * 2.0 * tt;
                vec2 lp = cc_rot(Pl - pos, -ang) + ofs;
                vec2 q = lp / g + 0.5;
                bool inside = q.x >= 0.0 && q.x <= 1.0 && q.y >= 0.0 && q.y <= 1.0;
                if (tri && inside) inside = h == 0 ? (q.x + q.y <= 1.0) : (q.x + q.y >= 1.0);
                if (inside && r.z > bestZ) {
                    vec2 src = textured ? (cell + q) * g : c0;
                    vec4 col = cc_tex(aurea_uv_from_layer(src / Lsz));
                    float shade = 0.75 + 0.25 * cos(ang);
                    best = vec4(col.rgb * shade, col.a);
                    bestZ = r.z;
                }
            }
        }
    }
    return best;
}
"""

RAINFALL = r"""
vec4 aurea_main(vec2 uv) {
    vec2 P = cc_px(uv);
    vec4 base = cc_tex(uv);
    float t = aurea.time.x;
    float ang = atan(wind, max(speed, 1.0));
    vec4 rain = vec4(0.0);
    float dens = clamp(drops / 10000.0, 0.0, 1.0);
    for (int k = 0; k < 3; ++k) {
        float sc = k == 0 ? 1.0 : (k == 1 ? 0.62 : 0.38);
        float depthFade = mix(1.0, 0.35, float(k) / 2.0 * clamp(sceneDepth / 5000.0, 0.0, 1.0) * 2.0);
        vec2 cw = vec2(14.0, 140.0) * max(size, 0.5) * sc / max(spread, 0.2);
        vec2 Q = cc_rot(P, ang);
        Q.y -= t * speed * sc;
        Q.x += float(k) * 37.0;
        vec2 cell = floor(Q / cw);
        vec2 f = Q - cell * cw;
        vec3 h = cc_h32(cell + float(k) * 19.0);
        float wv = 1.0 + (h.z - 0.5) * variationWind / 50.0;
        if (h.z > dens) continue;
        float x0 = h.x * cw.x;
        float y0 = h.y * cw.y * 0.4;
        float len = cw.y * 0.55 * wv;
        float wdt = max(size * sc * 0.6, 0.6);
        float dx = abs(f.x - x0);
        float dy = f.y - y0;
        if (dy < 0.0 || dy > len) continue;
        float a = smoothstep(wdt, 0.0, dx) * sin(dy / len * AUREA_PI) * opacity / 100.0 * depthFade;
        vec4 bg = aurea_unpremultiply(cc_tex(uv + cc_uv(vec2(f.x - x0, 0.0) * 4.0 * spreadWidth / 100.0)));
        vec3 col = mix(color.rgb, bg.rgb * 1.3, influence / 100.0);
        rain = cc_over(vec4(col * a, a), rain);
    }
    if (compositeWithOriginal < 0.5) return rain;
    if (cc_i(transferMode) == 0) return vec4(max(base.rgb, base.rgb + rain.rgb * (1.0 - base.rgb)), max(base.a, rain.a));
    return cc_over(rain, base);
}
"""

SCATTERIZE = r"""
vec4 aurea_main(vec2 uv) {
    vec2 P = cc_px(uv);
    vec2 lp = aurea_layer_uv(uv);
    vec2 r = (cc_h22(floor(P) + 0.5) - 0.5) * 2.0 * scatter;
    float tw = mix(leftTwist, rightTwist, clamp(lp.x, 0.0, 1.0));
    r = cc_rot(r, tw) + vec2(0.0, sin(tw) * scatter * 0.5);
    vec4 sc = cc_tex(cc_uv(P + r));
    vec4 base = cc_tex(uv);
    int m = cc_i(transferMode);
    if (m == 1) return base + sc - base * sc;
    if (m == 2) return base + sc;
    if (m == 3) return mix(base, sc, 0.5);
    return sc;
}
"""

SNOWFALL = r"""
vec4 aurea_main(vec2 uv) {
    vec2 P = cc_px(uv);
    vec4 base = cc_tex(uv);
    float t = aurea.time.x;
    vec4 snow = vec4(0.0);
    float dens = clamp(flakes / 10000.0, 0.0, 1.0);
    for (int k = 0; k < 4; ++k) {
        float sc = 1.0 / (1.0 + float(k) * 0.55 * clamp(sceneDepth / 5000.0, 0.0, 1.0) * 2.0);
        float cs = 26.0 * sc / max(spread, 0.2);
        vec2 Q = P;
        Q.y -= t * speed * sc;
        Q.x -= t * wind * sc;
        Q += float(k) * vec2(53.0, 29.0);
        vec2 cell0 = floor(Q / cs);
        for (int j = -1; j <= 1; ++j) {
            for (int i = -1; i <= 1; ++i) {
                vec2 cell = cell0 + vec2(float(i), float(j));
                vec3 h = cc_h32(cell + float(k) * 7.0);
                if (h.z > dens) continue;
                float vs = 1.0 + (cc_h12(cell * 2.3) - 0.5) * variationSpeed / 50.0;
                float wig = wiggleAmount * 6.0 * sc * sin(t * wiggleFrequency * 6.2831853 * vs + h.x * 30.0);
                vec2 c = (cell + h.xy) * cs + vec2(wig, 0.0);
                float rad = max(size * sc * (1.0 + (h.y - 0.5) * variationSize / 50.0), 0.4);
                float d = length(Q - c);
                float a = smoothstep(rad + 0.8, rad * 0.3, d) * opacity / 100.0;
                if (a <= 0.0) continue;
                vec3 col = color.rgb;
                if (backgroundIllumination > 0.0) {
                    vec4 bg = aurea_unpremultiply(base);
                    col = mix(col, col * (0.4 + 0.9 * bg.rgb), backgroundIllumination / 100.0);
                }
                snow = cc_over(vec4(col * a, a), snow);
            }
        }
    }
    if (compositeWithOriginal < 0.5) return snow;
    if (cc_i(transferMode) == 0) return vec4(max(base.rgb, snow.rgb), max(base.a, snow.a));
    return cc_over(snow, base);
}
"""

STAR_BURST = r"""
vec4 aurea_main(vec2 uv) {
    vec2 P = cc_px(uv);
    vec2 Cpx = cc_px(aurea_uv_from_layer(vec2(0.5)));
    vec2 p = P - Cpx;
    float g = max(gridSpacing, 2.0);
    float t = aurea.time.x;
    vec4 stars = vec4(0.0);
    for (int k = 0; k < 8; ++k) {
        float z = fract(float(k) / 8.0 - t * speed * 0.15 + phase / 6.2831853);
        float zz = 0.05 + z * 2.5;
        vec2 w = p * zz;
        vec2 cell0 = floor(w / g);
        for (int j = -1; j <= 1; ++j) {
            for (int i = -1; i <= 1; ++i) {
                vec2 cell = cell0 + vec2(float(i), float(j));
                vec2 h = cc_h22(cell + float(k) * 31.0);
                vec2 sw = (cell + 0.5) * g + (h - 0.5) * scatter;
                vec2 sp = sw / zz;
                float rad = size / 100.0 * g * 0.18 / zz;
                float d = length(p - sp);
                float a = smoothstep(rad + 0.7, rad * 0.2, d) * smoothstep(1.0, 0.8, z) * smoothstep(0.0, 0.08, z);
                if (a <= 0.0) continue;
                vec4 c = aurea_unpremultiply(cc_tex(cc_uv(Cpx + sp)));
                if (c.a < 0.01) continue;
                stars = cc_over(vec4(c.rgb * a * c.a, a * c.a), stars);
            }
        }
    }
    return mix(stars, cc_tex(uv), blendWithOriginal / 100.0);
}
"""

EFFECTS = [
    dict(slug="ball-action", name="CC Ball Action", cat="Simulation", margin=200,
         desc="Rebuilds the layer as a grid of shaded balls that can scatter, twist and rotate in 3D.",
         params=[F("scatter", "Scatter", 0, 0, 1000), E("rotationAxis", "Rotation Axis", ["X Axis", "Y Axis", "Z Axis"]),
                 A("rotation", "Rotation", 0), E("twistProperty", "Twist Property", PROPERTY_OPTIONS, 4),
                 A("twistAngle", "Twist Angle", 0), F("gridSpacing", "Grid Spacing", 10, 2, 100),
                 F("ballSize", "Ball Size", 100, 0, 200), F("instabilityState", "Instability State", 0, 0, 100)],
         frag=BALL_ACTION),
    dict(slug="bubbles", name="CC Bubbles", cat="Simulation",
         desc="Replaces the layer with rising, wobbling bubbles that reflect the layer.",
         params=[F("bubbleAmount", "Bubble Amount", 100, 0, 200), F("bubbleSpeed", "Bubble Speed", 0.5, -5, 5),
                 F("wobbleAmplitude", "Wobble Amplitude", 6, 0, 100), F("wobbleFrequency", "Wobble Frequency", 1, 0, 10),
                 F("bubbleSize", "Bubble Size", 12, 2, 200), E("reflectionType", "Reflection Type", ["Liquid", "Metal"]),
                 E("shadingType", "Shading Type", ["None", "Lighten", "Darken", "Fade Inwards", "Fade Outwards"], 1)],
         frag=BUBBLES),
    dict(slug="drizzle", name="CC Drizzle", cat="Simulation",
         desc="Raindrops hitting a water surface: expanding ripples that refract and light the layer.",
         params=[F("dripRate", "Drip Rate", 10, 0, 20), F("longevity", "Longevity (sec)", 1.5, 0.05, 10),
                 F("rippling", "Rippling", 2, 0.2, 10), F("displacement", "Displacement", 40, 0, 400),
                 F("rippleHeight", "Ripple Height", 60, 0, 100), F("spreading", "Spreading", 100, 10, 400),
                 A("lightDirection", "Light Direction", -45), F("lightIntensity", "Light Intensity", 60, 0, 200)],
         frag=DRIZZLE),
    dict(slug="hair", name="CC Hair", cat="Simulation", margin=80,
         desc="Grows hair strands from the layer, coloured by it and bent by weight.",
         params=[F("hairLength", "Length", 30, 2, 200), F("thickness", "Thickness", 1, 0.3, 10),
                 F("weight", "Weight", 0.4, -2, 2), B("constantMass", "Constant Mass", False),
                 F("density", "Density", 80, 1, 120), C("hairColor", "Hair Color", "#FFFFFF"),
                 F("colorInheritance", "Color Inheritance", 90, 0, 100), F("brightness", "Brightness", 100, 0, 200),
                 F("opacity", "Opacity", 100, 0, 100), A("lightDirection", "Light Direction", -45),
                 F("shading", "Shading", 50, 0, 100)],
         frag=HAIR),
    dict(slug="mr-mercury", name="CC Mr. Mercury", cat="Simulation", margin=200,
         desc="Liquid-metal blobs emitted from a producer that merge, fall and reflect the layer.",
         params=[F("radiusX", "Radius X", 40, 0, 2000), F("radiusY", "Radius Y", 40, 0, 2000),
                 PT("producer", "Producer", (0.5, 0.35)), A("direction", "Direction", 0),
                 F("velocity", "Velocity", 1, 0, 10), F("birthRate", "Birth Rate", 1.5, 0, 2),
                 F("longevity", "Longevity (sec)", 2, 0.05, 30), F("gravity", "Gravity", 0.5, -10, 10),
                 F("resistance", "Resistance", 0, 0, 10),
                 E("animation", "Animation", ["Explosive", "Direction", "Cone", "Jet"]),
                 F("blobInfluence", "Blob Influence", 100, 0, 300), F("blobBirthSize", "Blob Birth Size", 14, 0, 200),
                 F("blobDeathSize", "Blob Death Size", 6, 0, 200), A("lightDirection", "Light Direction", -45),
                 F("lightHeight", "Light Height", 50, -100, 100), F("ambient", "Ambient", 40, 0, 200),
                 F("diffuse", "Diffuse", 80, 0, 200), F("specular", "Specular", 80, 0, 200),
                 E("transferMode", "Transfer Mode", ["Blobs Only", "Composite"])],
         frag=MR_MERCURY),
    dict(slug="particle-systems-ii", name="CC Particle Systems II", cat="Simulation", margin=400,
         desc="2D particle system: explosive, directional, cone, twirl, vortex, jet and fire emitters.",
         notes="128 particle slots, computed per frame from layer time (deterministic, preview = export).",
         params=particle_params(False), frag=PARTICLE_SYSTEMS),
    dict(slug="particle-world", name="CC Particle World", cat="Simulation", margin=400,
         desc="3D particle system with producer depth and its own camera rotation, field of view and distance.",
         notes="128 particle slots in 3D, projected through the effect camera.",
         params=particle_params(True), frag=PARTICLE_WORLD),
    dict(slug="pixel-polly", name="CC Pixel Polly", cat="Simulation", margin=600,
         desc="Shatters the layer into triangles or squares that fly away from a force center and fall.",
         params=[F("force", "Force", 60, 0, 400), F("gravity", "Gravity", 1, -10, 10),
                 A("spinning", "Spinning", 90, -3600, 3600), PT("forceCenter", "Force Center"),
                 F("directionRandomness", "Direction Randomness", 20, 0, 100),
                 F("speedRandomness", "Speed Randomness", 20, 0, 100), F("gridSpacing", "Grid Spacing", 20, 3, 200),
                 E("objectType", "Object", ["Polygon", "Textured Polygon", "Square", "Textured Square"], 1),
                 F("startTime", "Start Time (sec)", 0, 0, 3600)],
         frag=PIXEL_POLLY),
    dict(slug="rainfall", name="CC Rainfall", cat="Simulation",
         desc="Falling rain streaks in three depth layers with wind and background refraction.",
         params=[F("drops", "Drops", 5000, 0, 10000), F("size", "Size", 2, 0.2, 10),
                 F("sceneDepth", "Scene Depth", 5000, 0, 10000), F("speed", "Speed", 2500, 0, 10000),
                 F("wind", "Wind", 400, -5000, 5000), F("variationWind", "Variation % (Wind)", 20, 0, 100),
                 F("spread", "Spread", 1, 0.2, 5), C("color", "Color", "#E6EEF5"),
                 F("opacity", "Opacity", 50, 0, 100), F("influence", "Background Reflection Influence %", 50, 0, 100),
                 F("spreadWidth", "Background Spread Width", 50, 0, 100),
                 E("transferMode", "Transfer Mode", ["Lighten", "Composite"]),
                 B("compositeWithOriginal", "Composite With Original", True)],
         frag=RAINFALL),
    dict(slug="scatterize", name="CC Scatterize", cat="Simulation", margin=100,
         desc="Scatters the pixels of the layer like dust, with left and right twist.",
         params=[F("scatter", "Scatter", 20, 0, 400), A("rightTwist", "Right Twist", 0), A("leftTwist", "Left Twist", 0),
                 E("transferMode", "Transfer Mode", ["Composite", "Screen", "Add", "Blend"])],
         frag=SCATTERIZE),
    dict(slug="snowfall", name="CC Snowfall", cat="Simulation",
         desc="Falling snow in four depth layers with wind, wiggle and background illumination.",
         params=[F("flakes", "Flakes", 6000, 0, 10000), F("size", "Size", 2, 0.2, 20),
                 F("variationSize", "Variation % (Size)", 50, 0, 100), F("sceneDepth", "Scene Depth", 5000, 0, 10000),
                 F("speed", "Speed", 120, 0, 2000), F("variationSpeed", "Variation % (Speed)", 50, 0, 100),
                 F("wind", "Wind", 20, -1000, 1000), F("spread", "Spread", 1, 0.2, 5),
                 F("wiggleAmount", "Wiggle Amount", 1, 0, 10), F("wiggleFrequency", "Wiggle Frequency", 0.5, 0, 10),
                 C("color", "Color", "#FFFFFF"), F("opacity", "Opacity", 100, 0, 100),
                 F("backgroundIllumination", "Background Illumination", 0, 0, 100),
                 E("transferMode", "Transfer Mode", ["Lighten", "Composite"], 1),
                 B("compositeWithOriginal", "Composite With Original", True)],
         frag=SNOWFALL),
    dict(slug="star-burst", name="CC Star Burst", cat="Simulation",
         desc="A field of stars rushing toward the viewer, each coloured by the layer.",
         params=[F("scatter", "Scatter", 60, 0, 400), F("speed", "Speed", 1, -10, 10), A("phase", "Phase", 0),
                 F("gridSpacing", "Grid Spacing", 20, 2, 200), F("size", "Size", 100, 0, 400),
                 F("blendWithOriginal", "Blend w. Original", 0, 0, 100)],
         frag=STAR_BURST),
]
