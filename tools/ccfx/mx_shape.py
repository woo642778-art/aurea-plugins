"""MX ShapeShifter (independent counterpart of the Mettle ShapeShifter AE 3D shape tool).

Turns the alpha of the layer (text, masks, shapes, logos) into a live 3D object in the comp camera and morphs it into
the alpha of a second layer. Both outlines become exact signed distance fields (two-sided jump flooding), so the morph
is a true shape interpolation (blend, bulging blend, noise dissolve, directional sweep) rather than a cross-fade.

Geometry  extrusion with depth and direction, front and back bevels (width and depth separately) with nine profiles
          including a free curve, puffy inflation, hollow shells, outline expansion; deformers: twist, bend, taper and
          a travelling wave.
Look      the 30 VX materials for face, bevel, side and back, layer colours on the face, image-based lighting (studio,
          sky and panorama environments), key light (angles or a linked light), fill light, soft shadows, ambient
          occlusion, a shadow catcher floor, fog-free exposure control and normal / depth / matte outputs.
Camera    the comp camera; the object sits on the layer centre or a linked 3D null, with rotation, spin and scale.
"""
from lib import F, I, A, C, B, E, LY, LI, CV, vis, visall
from px_common import PX, fx, G
from vx_3d import jfa2
from vx_mat import MAT, SHADE, PANO, MAT_NAMES, env_passes, env_params

EFFECTS = []

BEVELS = ["None", "Angle", "Round", "Cove", "Step", "Double Round", "Ogee", "Groove", "Custom Curve"]

BMASK = r"""
float ss_bmask(vec2 uv) {
    if (!shapeB_connected) return 0.0;
    vec4 c = texture(shapeB, aurea_layer_uv(uv));
    float l = dot(c.rgb, vec3(0.2126, 0.7152, 0.0722));
    int ch = int(shapeBChannel + 0.5);
    float v = ch == 0 ? c.a : (ch == 1 ? l : (ch == 2 ? c.a - l : l));
    if (ch == 3) v = min(c.a, l);
    return v >= shapeBThresh * 0.01 ? 1.0 : 0.0;
}
"""

SS = r"""
// ---- MX ShapeShifter ----
vec3 vm_env(vec3 q_d, float q_r);
mat3 ss_R; mat3 ss_Ri; vec3 ss_c; float ss_s; float ss_t; vec3 ss_L; bool ss_ptl; vec3 ss_lp;
float ss_hz; float ss_zc; float ss_kstep; float ss_m;

mat3 ss_rot(vec3 a) {
    float cx = cos(a.x), sx = sin(a.x), cy = cos(a.y), sy = sin(a.y), cz = cos(a.z), sz = sin(a.z);
    mat3 X = mat3(1.0, 0.0, 0.0, 0.0, cx, sx, 0.0, -sx, cx);
    mat3 Y = mat3(cy, 0.0, -sy, 0.0, 1.0, 0.0, sy, 0.0, cy);
    mat3 Z = mat3(cz, sz, 0.0, -sz, cz, 0.0, 0.0, 0.0, 1.0);
    return Z * Y * X;
}
float ss_ease(float x) {
    int e = int(morphEase + 0.5);
    x = clamp(x, 0.0, 1.0);
    if (e == 1) return x * x * (3.0 - 2.0 * x);
    if (e == 2) return x * x * x * (x * (x * 6.0 - 15.0) + 10.0);
    if (e == 3) { float k = 1.70158; float y = x - 1.0; return 1.0 + y * y * ((k + 1.0) * y + k); }   // overshoot
    return x;
}
// ---- 2D morphing outline (object local px, y down, origin at the layer centre) ----
float ss_dA(vec2 xy) { return vx_sa_sd(aurea_uv_from_layer(xy / aurea.layer.xy + 0.5)) - expandA; }
float ss_dB(vec2 xy) { return vx_sb_sd(aurea_uv_from_layer(xy / aurea.layer.xy + 0.5)) - expandB; }
float ss_d2(vec2 xy) {
    float da = ss_dA(xy);
    float d;
    if (!shapeB_connected || ss_m <= 0.0) d = da;
    else {
        float db = ss_dB(xy);
        int mm = int(morphMode + 0.5);
        float m = ss_m;
        if (mm == 2) {                                    // dissolve: the morph front follows a noise field
            float n = q_fbm(vec3(xy / max(morphNoiseSize, 1.0), morphSeed * 1.7), 3, 0.5, 2.0) * 0.5 + 0.5;
            m = smoothstep(n - 0.12, n + 0.12, ss_m * 1.24 - 0.12);
        } else if (mm == 3) {                             // sweep across the layer in a direction
            vec2 dir = vec2(cos(morphAngle), sin(morphAngle));
            float u = dot(xy / aurea.layer.xy, dir) + 0.5;
            float w = max(morphSoft * 0.01, 0.01);
            m = smoothstep(u - w, u + w, ss_m * (1.0 + 2.0 * w) - w);
        }
        d = mix(da, db, m);
        if (mm == 1) d -= sin(3.14159265 * m) * morphBulge;   // bulging blend keeps thin parts alive mid-morph
    }
    if (shell > 0.0) d = abs(d + shell * 0.5) - shell * 0.5;
    return d;
}
// ---- bevel profile: inset fraction for the depth fraction z (0 start of the bevel .. 1 at the cap) ----
float ss_prof(int pr, float z) {
    z = clamp(z, 0.0, 1.0);
    if (pr == 1) return z;
    if (pr == 2) return 1.0 - sqrt(max(1.0 - z * z, 0.0));
    if (pr == 3) return sqrt(max(1.0 - (1.0 - z) * (1.0 - z), 0.0));
    if (pr == 4) { float k = floor(z * 2.0); float f = fract(z * 2.0); return (k + smoothstep(0.55, 1.0, f)) * 0.5; }
    if (pr == 5) { float k = floor(min(z * 2.0, 1.999)); float f = z * 2.0 - k; return (k + 1.0 - sqrt(max(1.0 - f * f, 0.0))) * 0.5; }
    if (pr == 6) return z * z * (3.0 - 2.0 * z);
    if (pr == 7) return z * 0.65 + 0.35 * sin(3.14159265 * z) * sin(3.14159265 * z);
    if (pr == 8) return clamp(bevelCurve(z), 0.0, 1.5);
    return 0.0;
}
// half thickness at a point (inflation grows it toward the inside of the outline)
float ss_halfz(float d2) {
    float h = ss_hz;
    if (inflate > 0.0) h += inflate * (1.0 - exp(-max(-d2, 0.0) / max(inflateRange, 1.0)));
    return h;
}
// ---- deformers: object space -> undeformed space ----
vec3 ss_deform(vec3 p) {
    if (bend != 0.0) {                                    // bend the x axis around a circle in the xz plane
        float k = bend / max(aurea.layer.x, 1.0);
        float r = 1.0 / k;
        vec2 q = vec2(p.x, p.z - r);
        float ang = atan(q.x, -q.y * sign(r));
        p = vec3(ang * abs(r), p.y, r - length(q) * sign(r));
    }
    if (twist != 0.0) {                                   // twist around the vertical or the horizontal axis
        if (twistAxis < 0.5) {
            float a = -twist * p.y / max(aurea.layer.y, 1.0);
            float c = cos(a), s = sin(a);
            p.xz = mat2(c, -s, s, c) * p.xz;
        } else {
            float a = -twist * p.x / max(aurea.layer.x, 1.0);
            float c = cos(a), s = sin(a);
            p.yz = mat2(c, -s, s, c) * p.yz;
        }
    }
    if (taper != 0.0) {
        float k = 1.0 + taper * 0.01 * (p.y / max(aurea.layer.y, 1.0));
        p.xz /= max(k, 0.05);
    }
    if (waveAmp != 0.0) p.z -= waveAmp * sin(p.x / max(waveLen, 1.0) * 6.2831853 - waveSpeed * 6.2831853 * ss_t);
    return p;
}
float ss_map0(vec3 p) {
    float d2 = ss_d2(p.xy);
    float z = p.z - ss_zc;
    bool front = z < 0.0;
    float hz = ss_halfz(d2);
    float az = abs(z);
    int pr = int((front ? bevelFront : bevelBack) + 0.5);
    float bw = front ? bevelWidth : bevelWidthB;
    float bz = min((front ? bevelDepth : bevelDepthB), hz * 0.98);
    float ins = 0.0, slope = 0.0;
    if (pr > 0 && bw > 0.0 && bz > 0.0) {
        float zf = (az - (hz - bz)) / bz;
        ins = bw * ss_prof(pr, zf);
        float e = 0.02;
        slope = bw / bz * abs(ss_prof(pr, zf + e) - ss_prof(pr, zf - e)) / (2.0 * e) * step(0.0, zf) * step(zf, 1.0);
    }
    float dside = (d2 + ins) / sqrt(1.0 + slope * slope);
    vec2 w = vec2(dside, az - hz);
    return min(max(w.x, w.y), 0.0) + length(max(w, 0.0));
}
float ss_map(vec3 p) { return ss_map0(ss_deform(p)); }
vec3 ss_norm(vec3 p, float e) {
    vec3 n = vec3(0.0);
    for (int k = 0; k < 4; ++k) {
        vec3 s = 2.0 * vec3(float(((k + 3) >> 1) & 1), float((k >> 1) & 1), float(k & 1)) - 1.0;
        n += s * ss_map(p + s * e);
    }
    return normalize(n);
}
vec3 ss_keydir() { return normalize(vec3(sin(keyAz) * cos(keyEl), -sin(keyEl), -cos(keyAz) * cos(keyEl))); }
vec3 vm_sundir() { return ss_L; }
vec3 vm_bg(vec2 o, float r) { return vm_env(normalize(vec3(o * 0.0015, 1.0)), r); }
"""

MAIN = r"""
vec4 ss_layer(vec2 xy) {
    vec2 u = aurea_uv_from_layer(xy / aurea.layer.xy + 0.5);
    if (u.x < 0.0 || u.y < 0.0 || u.x > 1.0 || u.y > 1.0) return vec4(0.0);
    vec4 a = texture(aurea_source, u);
    if (shapeB_connected && ss_m > 0.0) a = mix(a, texture(shapeB, aurea_layer_uv(u)), ss_m);
    return a;
}
vec4 aurea_main(vec2 uv) {
    ss_t = aurea.time.x;
    ss_m = ss_ease(morph * 0.01 + morphSpeed * 0.01 * ss_t);
    if (morphLoop > 0.5) ss_m = ss_ease(0.5 - 0.5 * cos(3.14159265 * (morph * 0.01 + morphSpeed * 0.01 * ss_t)));
    ss_hz = max(depth * extrudeAmt * 0.005, 0.25);
    int dm = int(direction + 0.5);
    ss_zc = dm == 0 ? ss_hz : (dm == 1 ? 0.0 : -ss_hz);
    vec3 ro, rd;
    aurea_ray(uv, ro, rd);
    ss_c = vec3(aurea_comp_px(aurea_uv_from_layer(vec2(0.5))), 0.0) + vec3(posX, posY, posZ);
    mat3 nb = mat3(1.0);
    if (aurea_layer_valid(centerNull)) {
        nb = mat3(aurea_layer_axis(centerNull, 0), aurea_layer_axis(centerNull, 1), aurea_layer_axis(centerNull, 2));
        ss_c = aurea_layer_position(centerNull) + nb * vec3(posX, posY, posZ);
    }
    float mt = morphTwist * sin(3.14159265 * ss_m) * float(shapeB_connected);
    ss_R = nb * ss_rot(vec3(rotX, rotY + mt, rotZ) + radians(vec3(spinX, spinY, spinZ)) * ss_t);
    ss_Ri = transpose(ss_R);
    ss_s = max(objScale * 0.01, 1e-3);
    vec3 lo = ss_Ri * (ro - ss_c) / ss_s, ld = ss_Ri * rd;
    ss_ptl = aurea_layer_valid(lightLayer);
    ss_lp = ss_ptl ? aurea_layer_position(lightLayer) : vec3(0.0);
    ss_L = ss_keydir();
    // bounds: the layer box grown by expansion, bevels, inflation and the deformers
    float grow = max(max(expandA, expandB), 0.0) + 4.0 + abs(morphBulge);
    vec3 bb = vec3(aurea.layer.xy * 0.5 + grow, ss_hz + max(inflate, 0.0) + abs(waveAmp) + 2.0);
    float rmax = length(bb.xy);
    if (twist != 0.0 || bend != 0.0) bb = vec3(rmax, aurea.layer.y * 0.5 + grow, rmax);
    if (taper != 0.0) { bb.x *= 1.0 + abs(taper) * 0.01; bb.z *= 1.0 + abs(taper) * 0.01; }
    vec3 bc = vec3(0.0, 0.0, twist != 0.0 || bend != 0.0 ? 0.0 : ss_zc);
    vec3 iv = 1.0 / (abs(ld) + 1e-9) * sign(ld + 1e-12);
    vec3 ta = (bc - bb - lo) * iv, tb = (bc + bb - lo) * iv;
    vec3 mn = min(ta, tb), mx = max(ta, tb);
    float t0 = max(max(max(mn.x, mn.y), mn.z), 0.0), t1 = min(min(mx.x, mx.y), mx.z);
    vec4 floorc = vec4(0.0);
    int fm = int(floorMode + 0.5);
    float tf = 1e20;
    vec3 fpw = vec3(0.0);
    if (fm > 0 && rd.y > 1e-5) {
        float fy = ss_c.y + floorY;
        float q = (fy - ro.y) / rd.y;
        if (q > 0.0) { tf = q; fpw = ro + rd * q; }
    }
    int qq = int(quality + 0.5);
    int steps = qq == 0 ? 80 : (qq == 1 ? 150 : 260);
    ss_kstep = 0.8 / (1.0 + abs(twist) * 0.004 + abs(bend) * 0.004 + abs(taper) * 0.004 + abs(waveAmp) * 0.01);
    float px = 1.0 / max(aurea.lens.w * max(aurea.layer.z, 1e-3), 1e-3) / ss_s;
    float t = t0, dmin = 1e9, tmin = t0;
    bool hit = false;
    if (t1 > t0) {
        for (int i = 0; i < 260; ++i) {
            if (i >= steps || t > t1) break;
            float d = ss_map(lo + ld * t);
            float eps = max(t * px * 0.5, 0.04);
            if (d / max(t * px, 1e-4) < dmin / max(tmin * px, 1e-4)) { dmin = d; tmin = t; }
            if (d < eps) { hit = true; break; }
            t += max(d * ss_kstep, eps * 0.3);
        }
    }
    float cov = hit ? 1.0 : (t1 > t0 ? clamp(1.0 - dmin / max(tmin * px * 1.2, 1e-4), 0.0, 1.0) : 0.0);
    int om = int(outMode + 0.5);
    vec4 obj = vec4(0.0);
    float tw = 1e20;
    if (cov > 0.0) {
        if (!hit) t = tmin;
        vec3 p = lo + ld * t;
        tw = t * ss_s;
        vec3 nl = ss_norm(p, max(t * px * 0.75, 0.2));
        vec3 N = ss_R * nl;
        vec3 V = -rd;
        vec3 pu = ss_deform(p);
        float d2 = ss_d2(pu.xy);
        float z = pu.z - ss_zc;
        float hz = ss_halfz(d2);
        // part: 0 front face, 1 back face, 2 bevel, 3 side
        int part = 3;
        int prf = int(bevelFront + 0.5), prb = int(bevelBack + 0.5);
        float bzf = prf > 0 ? min(bevelDepth, hz * 0.98) : 0.0, bzb = prb > 0 ? min(bevelDepthB, hz * 0.98) : 0.0;
        if (z < 0.0 && -z > hz - bzf - 0.3 && bzf > 0.0) part = 2;
        if (z > 0.0 && z > hz - bzb - 0.3 && bzb > 0.0) part = 2;
        vec3 nu = normalize(ss_deform(p + nl * 0.5) - pu);
        if (-nu.z > 0.9 && z < 0.0 && -z > hz - max(bzf, 0.0) - 0.5 && (bzf <= 0.0 || d2 + bevelWidth * 0.98 < 0.0 || inflate > 0.0)) part = 0;
        if (nu.z > 0.9 && z > 0.0) part = 1;
        int id = part == 0 ? int(matFace + 0.5) : (part == 1 ? int(matBack + 0.5) : (part == 2 ? int(matBevel + 0.5) : int(matSide + 0.5)));
        vec3 c1 = part == 0 ? faceColor.rgb : (part == 1 ? backColor.rgb : (part == 2 ? bevelColor.rgb : sideColor.rgb));
        vec3 c2 = part == 2 ? bevelColor2.rgb : (part == 3 ? sideColor2.rgb : faceColor2.rgb);
        VMat m = vm_get(id, pu / max(patScale, 1.0), c1, c2, ss_t);
        if (faceFromLayer > 0.5 && (part == 0 || part == 1)) {
            vec4 sl = ss_layer(pu.xy);
            if (sl.a > 0.02) { vec3 sc = sl.rgb / sl.a; m.alb *= sc; m.em *= sc; }
        }
        if (part == 3 && sideGradient > 0.5) m.alb *= mix(vec3(1.0), sideColor2.rgb / max(sideColor.rgb, vec3(0.02)), clamp((z + hz) / (2.0 * hz), 0.0, 1.0));
        if (ss_ptl) ss_L = normalize(ss_lp - (ss_c + ss_R * p * ss_s));
        // soft shadow toward the key light
        float sh = 1.0;
        if (shadows > 0.5 && dot(N, ss_L) > 0.0) {
            vec3 sl = ss_Ri * ss_L;
            float st = 1.0, res = 1.0;
            vec3 sp = p + nl * max(t * px * 2.0, 0.6);
            float kk = mix(40.0, 3.0, shadowSoft * 0.01);
            for (int i = 0; i < 64; ++i) {
                float d = ss_map(sp + sl * st);
                if (d < 0.02) { res = 0.0; break; }
                res = min(res, kk * d / st);
                st += clamp(d * ss_kstep, 0.4, 60.0);
                if (st > 4000.0) break;
            }
            sh = smoothstep(0.0, 1.0, clamp(res, 0.0, 1.0));
        }
        float ao = 1.0;
        if (aoAmt > 0.0) {
            float o = 0.0, w = 1.0;
            for (int i = 0; i < 5; ++i) {
                float h = aoRadius * (0.08 + 0.92 * float(i) / 4.0);
                o += max(h - ss_map(p + nl * h), 0.0) * w; w *= 0.7;
            }
            ao = clamp(1.0 - aoAmt * 0.01 * o / max(aoRadius, 1.0) * 1.3, 0.0, 1.0);
        }
        vec3 col = vm_shade(m, N, V, sh, ao, vec4(0.0));
        if (om == 3) col = N * vec3(0.5, -0.5, -0.5) + 0.5;
        obj = vec4(col * exp2(exposure), 1.0) * cov;
    }
    // shadow catcher floor
    if (fm > 0 && tf < 1e19 && cov < 0.999 && tf < (cov > 0.0 ? tw : 1e20) + 1e9) {
        vec3 fl = ss_Ri * (fpw - ss_c) / ss_s;
        vec3 Lw = ss_ptl ? normalize(ss_lp - fpw) : ss_keydir();
        vec3 sl = ss_Ri * Lw;
        float st = 1.0, res = 1.0;
        float kk = mix(40.0, 3.0, shadowSoft * 0.01);
        for (int i = 0; i < 64; ++i) {
            float d = ss_map(fl + sl * st);
            if (d < 0.02) { res = 0.0; break; }
            res = min(res, kk * d / st);
            st += clamp(d * ss_kstep, 0.5, 80.0);
            if (st > 4000.0) break;
        }
        float fade = 1.0 - smoothstep(floorFade * 0.5, floorFade, length((fpw - ss_c).xz));
        float dark = clamp((1.0 - smoothstep(0.0, 1.0, res)) * shadowOpacity * 0.01, 0.0, 1.0) * fade;
        if (fm == 1) floorc = vec4(0.0, 0.0, 0.0, dark);
        else {
            vec3 fc = floorColor.rgb * (vm_irr(vec3(0.0, -1.0, 0.0)) * 0.8 + keyColor.rgb * keyInt * 0.02 * max(-Lw.y, 0.0) * (1.0 - dark));
            floorc = vec4(fc * exp2(exposure), 1.0) * fade;
        }
    }
    vec4 res = obj + floorc * (1.0 - obj.a);
    if (om == 4) {
        float v = cov > 0.0 ? 1.0 - clamp((tw - depthNear) / max(depthFar - depthNear, 1.0), 0.0, 1.0) : 0.0;
        return vec4(vec3(v), 1.0) * cov;
    }
    if (om == 5) return vec4(cov);
    return res;
}
"""

FINAL = PX + r"""
vec4 aurea_main(vec2 uv) {
    vec4 o = texture(ssR, uv);
    int om = int(outMode + 0.5);
    if (om == 1) return o + texture(aurea_source, uv) * (1.0 - o.a);
    if (om == 2) return texture(aurea_source, uv) + o * (1.0 - texture(aurea_source, uv).a);
    return o;
}
"""


def shapeshifter():
    g = G()
    ga, ia = jfa2(g, "sa", "texture(aurea_source, uv).a", "true", 1.0, PX)
    gb, ib = jfa2(g, "sb", "ss_bmask(uv)", "shapeB_connected", 1.0, PX + BMASK)
    env_ins = env_passes(g, PX)
    g.add(PX + ga + gb + MAT + PANO + SHADE.replace("vec3 vm_edir", SS + "\nvec3 vm_edir", 1) + MAIN, "ssR", 1.0,
          ia + ib + env_ins)
    passes = g.final(FINAL, ["ssR"])
    p = [LI("shapeB", "Morph Target Layer"),
         E("shapeBChannel", "Target Shape From", ["Alpha", "Luminance", "Inverted Luminance", "Alpha x Luminance"], 0),
         F("shapeBThresh", "Target Threshold (%)", 50, 1, 99), F("morph", "Morph (%)", 0, 0, 100),
         E("morphMode", "Morph Style", ["Blend", "Bulging Blend", "Dissolve", "Sweep"], 1),
         E("morphEase", "Morph Easing", ["Linear", "Smooth", "Smoother", "Overshoot"], 1),
         F("morphSpeed", "Auto Morph Speed (%/s)", 0, -500, 500), B("morphLoop", "Auto Morph Ping-Pong", False),
         F("morphBulge", "Bulge (px)", 12, -200, 200),
         vis(F("morphNoiseSize", "Dissolve Noise Size (px)", 60, 2, 2000), "morphMode", 2),
         vis(F("morphSeed", "Dissolve Seed", 1, 0, 999), "morphMode", 2),
         vis(A("morphAngle", "Sweep Direction", 0), "morphMode", 3),
         vis(F("morphSoft", "Sweep Softness (%)", 25, 1, 100), "morphMode", 3),
         A("morphTwist", "Turn During Morph", 0, -720, 720),
         F("expandA", "Expand Outline (px)", 0, -100, 200), F("expandB", "Expand Target Outline (px)", 0, -100, 200),
         F("shell", "Hollow Shell Thickness (px)", 0, 0, 200)]
    p += [F("depth", "Extrusion Depth (px)", 90, 0, 4000), F("extrudeAmt", "Extrusion Amount (%)", 100, 0, 100),
          E("direction", "Extrude Direction", ["Backward", "Centered", "Forward"], 1),
          F("inflate", "Inflate (px)", 0, 0, 1000), F("inflateRange", "Inflate Range (px)", 30, 1, 1000),
          E("bevelFront", "Front Bevel", BEVELS, 2), F("bevelWidth", "Front Bevel Width (px)", 7, 0, 200),
          F("bevelDepth", "Front Bevel Depth (px)", 7, 0, 400),
          E("bevelBack", "Back Bevel", BEVELS, 2), F("bevelWidthB", "Back Bevel Width (px)", 7, 0, 200),
          F("bevelDepthB", "Back Bevel Depth (px)", 7, 0, 400),
          CV("bevelCurve", "Custom Bevel Curve")]
    p += [A("twist", "Twist (deg over the layer)", 0, -1440, 1440),
          E("twistAxis", "Twist Axis", ["Vertical", "Horizontal"], 0), A("bend", "Bend (deg over width)", 0, -720, 720),
          F("taper", "Taper (%)", 0, -100, 300), F("waveAmp", "Wave Depth (px)", 0, -400, 400),
          F("waveLen", "Wave Length (px)", 300, 5, 5000), F("waveSpeed", "Wave Speed (cycles/s)", 0.5, -20, 20)]
    p += [LY("centerNull", "Object Null (follow)", ("null",)),
          F("posX", "Position X Offset", 0, -20000, 20000), F("posY", "Position Y Offset", 0, -20000, 20000),
          F("posZ", "Position Z Offset", 0, -20000, 20000),
          A("rotX", "Rotation X", -12), A("rotY", "Rotation Y", 24), A("rotZ", "Rotation Z", 0),
          F("spinX", "Spin X (deg/s)", 0, -720, 720), F("spinY", "Spin Y (deg/s)", 0, -720, 720),
          F("spinZ", "Spin Z (deg/s)", 0, -720, 720), F("objScale", "Scale (%)", 100, 1, 2000)]
    p += [E("matFace", "Face Material", MAT_NAMES, 0), C("faceColor", "Face Color", "#F2F2F2"),
          C("faceColor2", "Face Color 2", "#3A3A40"), B("faceFromLayer", "Face Uses Layer Colors", True),
          E("matBevel", "Bevel Material", MAT_NAMES, 4), C("bevelColor", "Bevel Color", "#E8C27A"),
          C("bevelColor2", "Bevel Color 2", "#5A4020"),
          E("matSide", "Side Material", MAT_NAMES, 9), C("sideColor", "Side Color", "#9AA0A8"),
          C("sideColor2", "Side Color 2", "#2A2E36"), B("sideGradient", "Side Gradient Front To Back", False),
          E("matBack", "Back Material", MAT_NAMES, 1), C("backColor", "Back Color", "#505058"),
          F("patScale", "Material Pattern Scale", 60, 1, 2000), F("roughAdj", "Roughness Scale (%)", 100, 0, 400),
          F("refrStrength", "Refraction Amount", 140, 0, 2000)]
    p += env_params(0)
    p += [LY("lightLayer", "Key Light Layer (follow)", ("light", "null")),
          A("keyAz", "Key Light Direction", -40, -360, 360), A("keyEl", "Key Light Height", 40, -90, 90),
          C("keyColor", "Key Light Color", "#FFF4E6"), F("keyInt", "Key Light Intensity", 100, 0, 1000),
          C("fillColor", "Fill Light Color", "#C8D8FF"), F("fillInt", "Fill Light Intensity", 25, 0, 1000),
          B("shadows", "Self Shadows", True), F("shadowSoft", "Shadow Softness (%)", 35, 0, 100),
          F("aoAmt", "Ambient Occlusion (%)", 60, 0, 200), F("aoRadius", "Occlusion Radius (px)", 18, 1, 400)]
    p += [E("floorMode", "Floor", ["Off", "Shadow Catcher", "Solid Floor"], 0),
          F("floorY", "Floor Height (px below center)", 260, -10000, 10000),
          F("shadowOpacity", "Floor Shadow Opacity (%)", 60, 0, 100), F("floorFade", "Floor Size (px)", 1400, 10, 20000),
          vis(C("floorColor", "Floor Color", "#5E5A58"), "floorMode", 2)]
    p += [E("quality", "Quality", ["Draft", "Good", "Best"], 1), F("exposure", "Exposure (stops)", 0, -8, 8),
          E("outMode", "Output", ["3D Object", "Over Original Layer", "Behind Original Layer", "Normals", "Depth", "Matte"], 0),
          vis(F("depthNear", "Depth Near (px)", 500, 0, 100000), "outMode", 4),
          vis(F("depthFar", "Depth Far (px)", 3000, 1, 100000), "outMode", 4)]
    presets = [
        {"name": "Gold Bevel Text", "set": {}},
        {"name": "Chrome Logo", "set": {"matFace": 3, "matBevel": 3, "matSide": 3, "faceFromLayer": False,
                                         "envType": 2, "bevelFront": 2, "bevelWidth": 10, "bevelDepth": 10}},
        {"name": "Puffy Balloon", "set": {"inflate": 40, "inflateRange": 40, "depth": 20, "bevelFront": 0, "bevelBack": 0,
                                           "matFace": 0, "matSide": 0, "faceColor": "#FF4D8D", "sideColor": "#FF4D8D",
                                           "faceFromLayer": False}},
        {"name": "Deep Stone Block", "set": {"depth": 400, "matFace": 17, "matSide": 18, "matBevel": 18,
                                              "bevelFront": 1, "bevelWidth": 5, "bevelDepth": 5, "faceFromLayer": False}},
        {"name": "Twisted Ribbon", "set": {"depth": 30, "twist": 180, "twistAxis": 1, "spinY": 0, "matFace": 11, "matSide": 11,
                                            "faceFromLayer": False}},
        {"name": "Bent Banner", "set": {"bend": 90, "depth": 40, "rotY": 0}},
        {"name": "Glass Shape", "set": {"matFace": 13, "matBevel": 13, "matSide": 14, "faceFromLayer": False,
                                         "bevelWidth": 12, "bevelDepth": 12}},
        {"name": "Neon Hollow Outline", "set": {"shell": 8, "depth": 30, "matFace": 20, "matSide": 20, "matBevel": 20,
                                                 "faceColor": "#28E0FF", "sideColor": "#28E0FF", "bevelColor": "#28E0FF",
                                                 "faceFromLayer": False, "envType": 3}},
        {"name": "Step Bevel Brushed Steel", "set": {"bevelFront": 4, "bevelWidth": 14, "bevelDepth": 14, "matBevel": 5,
                                                      "matSide": 5}},
        {"name": "Waving Flag", "set": {"waveAmp": 40, "waveLen": 400, "depth": 12, "bevelFront": 0, "bevelBack": 0,
                                         "rotY": 25, "rotX": -12}},
        {"name": "Morph Dissolve", "set": {"morphMode": 2, "morph": 50}},
        {"name": "Spin And Morph Loop", "set": {"morphLoop": True, "morphSpeed": 25, "spinY": 45, "morphTwist": 180}},
        {"name": "Shadow On Floor", "set": {"floorMode": 1, "rotX": -25}},
    ]
    return fx("shapeshifter", "MX ShapeShifter", "ShapeShifter AE", "3D",
              "Layer alpha to live 3D: extrusion with nine bevel profiles (including a custom curve) front and back,"
              " inflation, hollow shells and twist / bend / taper / wave deformers; a true shape morph into a second"
              " layer (blend, bulging blend, dissolve, sweep) with easing and auto ping-pong; the 30 VX materials for"
              " face, bevel, side and back, environments, key and fill light, soft shadows, occlusion, a floor and"
              " normal / depth / matte outputs, all in the comp camera.", p, passes, kind="shader3d", presets=presets)


EFFECTS += [shapeshifter()]
