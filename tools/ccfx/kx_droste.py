"""KX Power Droste: the layer repeated inside itself as nested levels or as a conformal spiral, flat or on a 3D plane.

Independent implementation (no CROSSPHERE code, presets or assets). The maths:

- The inner copy is a similarity of the layer, a = s e^(i phi) placed at offset o, so its fixed point f = o / (1 - a) is the
  centre every level shrinks toward. Around f, one level inward is u -> u / a, a translation by -log a in log-polar space.
- Levels mode samples the plane through log(u) unchanged (nested frames, infinite zoom). Strands mode multiplies the
  log-polar coordinate by c = 1 + P log a / (2 pi i), the complex factor that turns one trip around the centre into P
  levels: P interleaved spiral arms (Escher's Droste spiral generalised to any inner position, rotation and arm count).
- The coordinate is reduced into one level band with an integer level count, then a short walk steps outward where it
  lands outside the layer and inward where it lands in the inner copy's frame or in transparent pixels, compositing
  front to back. The level count picks the layer of each strand or level (up to four layers) and its hue and fog.
- Unroll is the Box-Cox family L = (w^u - 1) / u: 0 % the spiral (log w), 100 % the straight log-polar strip (w - 1),
  opening along a cut whose angle is a control.
- The texture footprint comes from the analytic conformal derivative |u| |c| |w|^(u-1) / R, so the infinitely fine centre
  is filtered by mip level instead of shimmering; optional 4x rotated-grid supersampling on top.
- In 3D the result is a plane in the comp camera (null or position / rotation / spin), optionally pushed into a vortex
  funnel one depth step per level (height field traced with a local Lipschitz bound), lit with the VX physically based
  shading, self shadowed, and blurred with depth of field from the traced depth.
"""

from lib import F, I, A, C, B, E, LY, LI, PT, vis, visall
from px_common import PX, fx, G
from vx_mat import MAT, SHADE, PANO, env_passes, env_params
from kx_power import FINAL

EFFECTS = []

HOST = r"""
vec3 vm_env(vec3 q_d, float q_r);
vec2 dr_cmul(vec2 a, vec2 b) { return vec2(a.x * b.x - a.y * b.y, a.x * b.y + a.y * b.x); }
vec2 dr_cdiv(vec2 a, vec2 b) { return dr_cmul(a, vec2(b.x, -b.y)) / max(dot(b, b), 1e-12); }
vec2 dr_clog(vec2 z) { return vec2(log(max(length(z), 1e-12)), atan(z.y, z.x)); }
vec2 dr_cexp(vec2 z) { return exp(z.x) * vec2(cos(z.y), sin(z.y)); }
mat3 dr_rot(vec3 a) {
    float cx = cos(a.x), sx = sin(a.x), cy = cos(a.y), sy = sin(a.y), cz = cos(a.z), sz = sin(a.z);
    mat3 X = mat3(1.0, 0.0, 0.0, 0.0, cx, sx, 0.0, -sx, cx);
    mat3 Y = mat3(cy, 0.0, -sy, 0.0, 1.0, 0.0, sy, 0.0, cy);
    mat3 Z = mat3(cz, sz, 0.0, -sz, cz, 0.0, 0.0, 0.0, 1.0);
    return Z * Y * X;
}
float dr_hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }

vec2 dr_a, dr_la, dr_oc, dr_f, dr_cc; float dr_k, dr_Rs, dr_lref, dr_u, dr_Z, dr_spin; vec2 dr_W;
mat3 dr_R, dr_Ri; vec3 dr_c; float dr_sc, dr_t; vec3 dr_L; bool dr_ptl; vec3 dr_lp;

void dr_setup() {
    dr_t = aurea.time.x;
    dr_W = aurea.layer.xy;
    float s = clamp(innerScale * 0.01, 0.01, 0.98);
    dr_a = s * vec2(cos(innerRot), sin(innerRot));
    dr_la = vec2(log(s), innerRot);
    dr_k = -log(s);
    dr_oc = (aurea_layer_uv(innerPos) - 0.5) * dr_W;
    dr_f = dr_cdiv(dr_oc, vec2(1.0, 0.0) - dr_a);
    float P = int(mode + 0.5) == 0 ? 0.0 : float(strands);
    dr_cc = vec2(1.0, 0.0) + P * dr_cdiv(dr_la, vec2(0.0, 6.2831853));
    dr_Rs = 0.5 * min(dr_W.x, dr_W.y) * stripScale * 0.01;
    vec2 h = 0.5 * dr_W;
    dr_lref = log(max(max(length(vec2(h.x, h.y) - dr_f), length(vec2(-h.x, h.y) - dr_f)),
                      max(length(vec2(h.x, -h.y) - dr_f), length(vec2(-h.x, -h.y) - dr_f))));
    dr_u = clamp(unroll * 0.01, 0.0, 1.0);
    dr_Z = zoom + zoomSpeed * dr_t;
    dr_spin = spin + radians(spinSpeed) * dr_t;
    // 3D frame
    dr_c = vec3(aurea_comp_px(aurea_uv_from_layer(vec2(0.5))), 0.0) + vec3(posX, posY, posZ);
    mat3 nb = mat3(1.0);
    if (aurea_layer_valid(centerNull)) {
        nb = mat3(aurea_layer_axis(centerNull, 0), aurea_layer_axis(centerNull, 1), aurea_layer_axis(centerNull, 2));
        dr_c = aurea_layer_position(centerNull) + nb * vec3(posX, posY, posZ);
    }
    dr_R = nb * dr_rot(vec3(rotX, rotY, rotZ) + radians(vec3(spinX, spinY, spinZ)) * dr_t);
    dr_Ri = transpose(dr_R);
    dr_sc = max(objScale * 0.01, 0.001);
    dr_ptl = aurea_layer_valid(lightLayer);
    dr_lp = dr_ptl ? aurea_layer_position(lightLayer) : vec3(0.0);
    dr_L = normalize(vec3(sin(keyAz) * cos(keyEl), -sin(keyEl), -cos(keyAz) * cos(keyEl)));
}
vec3 vm_sundir() { return dr_L; }
vec3 vm_bg(vec2 o, float r) { return vm_env(normalize(vec3(o * 0.0015, 1.0)), r); }

// plane px (relative to the layer centre) -> log-polar texture coordinate and |dL/dp|
vec2 dr_lout(vec2 p, out float dl) {
    vec2 v = p - dr_f;
    vec2 cu = vec2(cos(-unrollAngle), sin(-unrollAngle));
    vec2 w = dr_cmul(v, cu) / dr_Rs;
    vec2 lw = dr_clog(w);
    vec2 lb;
    if (dr_u < 1e-3) { lb = lw; dl = 1.0 / max(length(v), 1e-6); }
    else {
        lb = (dr_cexp(dr_u * lw) - vec2(1.0, 0.0)) / dr_u;
        dl = pow(max(length(w), 1e-9), dr_u - 1.0) / dr_Rs;
    }
    return lb + vec2(log(dr_Rs), unrollAngle);
}
bool dr_inrect(vec2 q) { return abs(q.x) <= 0.5 * dr_W.x && abs(q.y) <= 0.5 * dr_W.y; }
vec3 dr_hue(vec3 c, float a) {
    float co = cos(a), si = sin(a);
    vec3 k = vec3(0.57735);
    return c * co + cross(k, c) * si + k * dot(k, c) * (1.0 - co);
}
vec4 dr_tex(vec2 q, int lvl, float fp) {
    int cyc = int(layerCycle + 0.5);
    int si = cyc > 1 ? ((lvl % cyc) + cyc) % cyc : 0;
    vec2 hb = (vec2(0.5 / max(aurea.layer.z, 1e-3)) + 0.5 * fp) / dr_W;
    vec2 luv = clamp(q / dr_W + 0.5, hb, 1.0 - hb);
    vec2 gx = vec2(fp / dr_W.x, 0.0), gy = vec2(0.0, fp / dr_W.y);
    vec4 c;
    if (si == 1 && strandL1_connected) c = textureGrad(strandL1, luv, gx, gy);
    else if (si == 2 && strandL2_connected) c = textureGrad(strandL2, luv, gx, gy);
    else if (si == 3 && strandL3_connected) c = textureGrad(strandL3, luv, gx, gy);
    else {
        vec2 a = aurea_uv_from_layer(luv);
        c = textureGrad(aurea_source, a, aurea_uv_from_layer(luv + gx) - a, aurea_uv_from_layer(luv + gy) - a);
    }
    float hs = radians(levelHue) * float(lvl) + radians(strandHue) * float(si);
    if (hs != 0.0 && c.a > 0.001) c.rgb = dr_hue(c.rgb / c.a, hs) * c.a;
    return c;
}
// the Droste colour at plane point p; pf = output pixel footprint in plane px
vec4 dr_color(vec2 p, float pf, out float lvlc) {
    float dl;
    vec2 L = dr_lout(p, dl);
    L = dr_cmul(dr_cc, L - vec2(dr_lref, 0.0)) + vec2(dr_lref, 0.0) + dr_Z * dr_la + vec2(0.0, dr_spin);
    float j = floor((dr_lref - L.x) / dr_k);
    L += j * vec2(dr_k, -dr_la.y);           // L - j log a
    int lvl = int(j);
    vec2 u = dr_cexp(L);
    vec2 q = dr_f + u;
    float dsc = length(dr_cc) * dl * pf;     // |dq| per pixel = |u| * dsc
    int hm = int(holeMode + 0.5);
    vec4 acc = vec4(0.0);
    lvlc = float(lvl);
    int maxl = int(maxLevels + 0.5);
    int steps = 0;
    for (int i = 0; i < 64; ++i) {
        if (steps > maxl * 2 + 4) break;
        steps++;
        if (!dr_inrect(q)) {                   // outside: the parent level
            q = dr_cmul(dr_a, q) + dr_oc; lvl -= 1; continue;
        }
        if (hm != 1 && dr_inrect(dr_cdiv(q - dr_oc, dr_a))) {   // inside the inner copy's frame: the child level
            if (lvl - int(j) >= maxl) break;
            q = dr_cdiv(q - dr_oc, dr_a); lvl += 1; continue;
        }
        float fp = length(q - dr_f) * dsc;
        vec4 c = dr_tex(q, lvl, min(fp, 0.5 * min(dr_W.x, dr_W.y)));
        float dz = float(lvl) - dr_Z;
        if (fogAmt > 0.0) {
            float fg = 1.0 - exp(-fogAmt * 0.01 * max(dz, 0.0));
            c.rgb = mix(c.rgb, fogColor.rgb * c.a, fg);
        }
        acc += c * (1.0 - acc.a);
        lvlc = float(lvl);
        if (hm == 0 || acc.a > 0.998) break;
        if (lvl - int(j) >= maxl) break;
        q = dr_cdiv(q - dr_oc, dr_a); lvl += 1;
    }
    return acc;
}
bool dr_crop(vec2 p) {
    int cm = int(cropMode + 0.5);
    float k = cropScale * 0.01;
    if (cm == 1) return abs(p.x) <= 0.5 * dr_W.x * k && abs(p.y) <= 0.5 * dr_W.y * k;
    if (cm == 2) return length(p) <= 0.5 * min(dr_W.x, dr_W.y) * k;
    return true;
}
vec4 dr_aa(vec2 p, float pf, vec2 ex, vec2 ey) {
    float lc;
    if (int(aa + 0.5) == 0) return dr_crop(p) ? dr_color(p, pf, lc) : vec4(0.0);
    vec4 s = vec4(0.0);
    vec2 o[4] = vec2[4](vec2(-0.125, -0.375), vec2(0.375, -0.125), vec2(0.125, 0.375), vec2(-0.375, 0.125));
    for (int i = 0; i < 4; ++i) {
        vec2 pp = p + ex * o[i].x + ey * o[i].y;
        if (dr_crop(pp)) s += dr_color(pp, pf * 0.5, lc);
    }
    return s * 0.25;
}
// ---- vortex funnel height field (local z grows away from the camera) ----
float dr_h(vec2 p) {
    if (vortex == 0.0) return 0.0;
    float r = max(length(p - dr_f), 1e-3);
    float lv = clamp((log(dr_Rs) - log(r)) / dr_k, 0.0, vortexLevels);
    return vortex * (vortexShape > 0.5 ? smoothstep(0.0, 1.0, fract(lv)) + floor(lv) : lv);
}
float dr_G(vec3 p) { return p.z - dr_h(p.xy); }
float dr_lip(vec3 p) {
    float r = max(length(p.xy - dr_f), dr_Rs * exp(-dr_k * vortexLevels));
    float g = abs(vortex) / (dr_k * r) * (vortexShape > 0.5 ? 1.6 : 1.0);
    return sqrt(1.0 + g * g);
}
bool dr_march(vec3 lo, vec3 ld, out float th) {
    if (vortex == 0.0) {
        if (abs(ld.z) < 1e-9) return false;
        th = -lo.z / ld.z;
        return th > 0.0;
    }
    float hmax = abs(vortex) * vortexLevels + 1.0;
    float z0 = min(0.0, sign(vortex) * hmax) - 1.0, z1 = max(0.0, sign(vortex) * hmax) + 1.0;
    float ta = (z0 - lo.z) / ld.z, tb = (z1 - lo.z) / ld.z;
    if (abs(ld.z) < 1e-9) return false;
    float t0 = max(min(ta, tb), 0.0), t1 = max(ta, tb);
    if (t1 <= t0) return false;
    float ll = length(ld);
    float t = t0, g0 = dr_G(lo + ld * t);
    float mins = (t1 - t0) / 900.0;
    for (int i = 0; i < 400; ++i) {
        if (t >= t1) break;
        vec3 p = lo + ld * t;
        float st = max(abs(g0) / dr_lip(p) / ll * 0.9, mins);
        float tn = min(t + st, t1);
        float g1 = dr_G(lo + ld * tn);
        if ((g1 > 0.0) != (g0 > 0.0)) {
            float a = t, b = tn, ga = g0;
            for (int k = 0; k < 12; ++k) {
                float m = 0.5 * (a + b); float gm = dr_G(lo + ld * m);
                if ((gm > 0.0) == (ga > 0.0)) { a = m; ga = gm; } else b = m;
            }
            th = 0.5 * (a + b);
            return true;
        }
        t = tn; g0 = g1;
    }
    return false;
}
float dr_shadow(vec3 lp, vec3 Ll) {   // local space, height field occlusion toward the light
    if (vortex == 0.0 || selfShadow < 0.5) return 1.0;
    float t = 2.0, o = 0.0;
    for (int i = 0; i < 48; ++i) {
        vec3 p = lp + Ll * t;
        float g = dr_G(p);
        o = max(o, clamp(-g / (0.02 * t * (shadowSoft + 1.0)), 0.0, 1.0));
        t += max(abs(g) / dr_lip(p) * 0.8, 3.0);
        if (o > 0.99 || t > 4000.0) break;
    }
    return 1.0 - o * shadowDark * 0.01;
}
"""

RENDER = r"""
vec4 aurea_main(vec2 uv) {
    dr_setup();
    if (threeD < 0.5) {
        vec2 p = (aurea_layer_uv(uv) - 0.5) * dr_W;
        float pf = 1.0 / max(aurea.layer.z, 1e-6);
        vec4 c = dr_aa(p, pf, vec2(pf, 0.0), vec2(0.0, pf));
        return vec4(c.rgb * exp2(exposure), c.a);
    }
    vec3 ro, rd;
    aurea_ray(uv, ro, rd);
    vec3 lo = dr_Ri * (ro - dr_c) / dr_sc, ld = dr_Ri * rd / dr_sc;
    // footprint from the flat plane (uniform control flow)
    float tp = abs(ld.z) > 1e-9 ? -lo.z / ld.z : 1e6;
    vec2 pp = (lo + ld * max(tp, 0.0)).xy;
    vec2 ex = dFdx(pp), ey = dFdy(pp);
    float pf = clamp(max(length(ex), length(ey)), 1e-4, 1e4);
    float th;
    if (!dr_march(lo, ld, th)) return vec4(0.0);
    vec3 lp = lo + ld * th;
    if (!dr_crop(lp.xy)) return vec4(0.0);
    vec4 c = dr_aa(lp.xy, pf, ex, ey);
    if (int(outMode + 0.5) == 1) return vec4(vec3(clamp(th * dr_sc / max(depthFar, 1.0), 0.0, 1.0)), 1.0);
    if (lit < 0.5 || c.a <= 0.001) return vec4(c.rgb * exp2(exposure), c.a);
    vec3 nl = vec3(0.0, 0.0, -1.0);
    if (vortex != 0.0) {
        vec2 e = vec2(0.6, 0.0);
        nl = normalize(vec3(dr_h(lp.xy + e.xy) - dr_h(lp.xy - e.xy), dr_h(lp.xy + e.yx) - dr_h(lp.xy - e.yx), -2.0 * e.x));
    }
    vec3 N = normalize(dr_R * nl);
    if (dot(N, rd) > 0.0) N = -N;
    vec3 pw = ro + rd * th;
    vec3 Lw = dr_L;
    if (dr_ptl) { Lw = normalize(dr_lp - pw); dr_L = Lw; }
    float sh = dr_shadow(lp + nl * 0.5 * sign(-dot(nl, ld)), normalize(dr_Ri * Lw / dr_sc));
    VMat m;
    m.alb = c.rgb / c.a; m.met = surfMetal * 0.01; m.rgh = surfRough * 0.01; m.cc = surfCoat * 0.01;
    m.em = m.alb * selfIllum * 0.01; m.tr = 0.0; m.ior = 1.5; m.ir = 0.0; m.rim = 0.0; m.toon = 0.0;
    float ao = 1.0;
    if (vortex != 0.0 && aoAmt > 0.0) {
        float lv = clamp((log(dr_Rs) - log(max(length(lp.xy - dr_f), 1e-3))) / dr_k, 0.0, vortexLevels);
        ao = 1.0 - aoAmt * 0.01 * (1.0 - exp(-0.5 * lv));
    }
    vec3 col = vm_shade(m, N, -rd, sh, ao, vec4(0.0));
    return vec4(col * exp2(exposure), 1.0) * c.a;
}
"""

DEPTH = r"""
vec4 aurea_main(vec2 uv) {
    if (dofOn < 0.5 || threeD < 0.5) return vec4(0.0);
    dr_setup();
    vec3 ro, rd;
    aurea_ray(uv, ro, rd);
    vec3 lo = dr_Ri * (ro - dr_c) / dr_sc, ld = dr_Ri * rd / dr_sc;
    float th, z = 1e5;
    if (dr_march(lo, ld, th) && dr_crop((lo + ld * th).xy)) z = th * dot(rd, aurea_camera_forward());
    float zf = focusDist;
    if (int(focusMode + 0.5) == 1) zf = dot(dr_c - aurea_camera_position(), aurea_camera_forward());
    if (int(focusMode + 0.5) == 2 && aurea_layer_valid(focusNull))
        zf = dot(aurea_layer_position(focusNull) - aurea_camera_position(), aurea_camera_forward());
    float coc = dofBlur * abs(z - zf) / max(z, 1.0);
    return vec4(min(coc, dofMax), min(z, 60000.0), 0.0, 1.0);
}
"""


def graph():
    g = G()
    env_ins = env_passes(g, PX)
    body = PX + MAT + PANO + SHADE.replace("vec3 vm_edir", HOST + "\nvec3 vm_edir", 1)
    g.add(body + RENDER, "kxR", 1.0, env_ins)
    g.add(body + DEPTH, "kxZ", 1.0, env_ins)
    return g.final(FINAL, ["kxR", "kxZ"])


def power_droste():
    p = [E("mode", "Mode", ["Levels (nested copies)", "Strands (spiral)"], 1),
         vis(I("strands", "Strands", 1, -12, 12), "mode", 1),
         F("innerScale", "Inner Copy Scale (%)", 30, 1, 95), PT("innerPos", "Inner Copy Position", (0.5, 0.5)),
         A("innerRot", "Inner Copy Rotation", 0),
         E("holeMode", "Show Next Level In", ["Inner Copy Frame", "Layer Transparency", "Both"], 0),
         I("maxLevels", "Maximum Levels Deep", 12, 1, 30),
         F("zoom", "Zoom (levels)", 0, -1000, 1000), F("zoomSpeed", "Zoom Speed (levels/s)", 0, -50, 50),
         A("spin", "Spiral Rotation", 0, -3600, 3600), F("spinSpeed", "Spiral Rotation Speed (deg/s)", 0, -3600, 3600),
         F("unroll", "Unroll (%)", 0, 0, 100), A("unrollAngle", "Unroll Cut Angle", 180),
         F("stripScale", "Unroll Strip Scale (%)", 100, 1, 1000),
         I("layerCycle", "Layers Per Cycle", 1, 1, 4),
         LI("strandL1", "Strand / Level Layer 2"), LI("strandL2", "Strand / Level Layer 3"),
         LI("strandL3", "Strand / Level Layer 4"),
         F("strandHue", "Hue Shift Per Strand (deg)", 0, -180, 180), F("levelHue", "Hue Shift Per Level (deg)", 0, -180, 180),
         F("fogAmt", "Depth Fog (% per level)", 0, 0, 400), C("fogColor", "Depth Fog Colour", "#000000"),
         E("cropMode", "Shape", ["Infinite", "Layer Rectangle", "Circle"], 0),
         F("cropScale", "Shape Size (%)", 100, 1, 1000),
         E("aa", "Antialiasing", ["Mip Filtered", "Mip Filtered + 4x Supersampling"], 1),
         F("exposure", "Exposure (stops)", 0, -8, 8),
         B("threeD", "3D Plane In Comp Camera", False)]
    three = [LY("centerNull", "Plane Null (follow)", ("null",)),
             F("posX", "Position X Offset", 0, -20000, 20000), F("posY", "Position Y Offset", 0, -20000, 20000),
             F("posZ", "Position Z Offset", 0, -20000, 20000),
             A("rotX", "Rotation X", -35), A("rotY", "Rotation Y", 15), A("rotZ", "Rotation Z", 0),
             F("spinX", "Spin X (deg/s)", 0, -720, 720), F("spinY", "Spin Y (deg/s)", 0, -720, 720),
             F("spinZ", "Spin Z (deg/s)", 0, -720, 720), F("objScale", "Plane Scale (%)", 100, 1, 2000),
             F("vortex", "Vortex Depth (px per level)", 0, -2000, 2000),
             F("vortexLevels", "Vortex Levels", 6, 0.5, 30),
             E("vortexShape", "Vortex Shape", ["Smooth Funnel", "Terraces"], 0),
             B("lit", "Lighting", True),
             F("surfRough", "Roughness (%)", 45, 0, 100), F("surfMetal", "Metalness (%)", 0, 0, 100),
             F("surfCoat", "Clear Coat (%)", 15, 0, 100), F("selfIllum", "Self Illumination (%)", 20, 0, 400),
             F("roughAdj", "Roughness Scale (%)", 100, 0, 400), F("refrStrength", "Refraction Amount", 140, 0, 2000)]
    three += env_params(0)
    three += [LY("lightLayer", "Key Light Layer (follow)", ("light", "null")),
              A("keyAz", "Key Light Direction", -40, -360, 360), A("keyEl", "Key Light Height", 40, -90, 90),
              C("keyColor", "Key Light Colour", "#FFF4E6"), F("keyInt", "Key Light Intensity", 110, 0, 1000),
              C("fillColor", "Fill Light Colour", "#C8D8FF"), F("fillInt", "Fill Light Intensity", 35, 0, 1000),
              B("selfShadow", "Vortex Self Shadows", True), F("shadowSoft", "Shadow Softness", 20, 0, 100),
              F("shadowDark", "Shadow Darkness (%)", 80, 0, 100), F("aoAmt", "Vortex Occlusion (%)", 40, 0, 100),
              B("dofOn", "Depth of Field", False),
              E("focusMode", "Focus On", ["Distance", "Plane Centre", "Focus Null"], 1),
              LY("focusNull", "Focus Null", ("null",)), F("focusDist", "Focus Distance (px)", 1800, 1, 100000),
              F("dofBlur", "Blur At Infinity (px)", 60, 0, 400), F("dofMax", "Maximum Blur (px)", 40, 1, 120),
              E("outMode", "Output", ["Shaded", "Depth"], 0), F("depthFar", "Depth Range (px)", 5000, 1, 100000)]
    p += visall(three, "threeD", True)
    p += [E("compMode", "Composite", ["Effect Only", "Over Original Layer", "Behind Original Layer"], 0)]
    presets = [
        {"name": "Classic Spiral", "set": {}},
        {"name": "Nested Frames", "set": {"mode": 0}},
        {"name": "Infinite Zoom", "set": {"mode": 0, "zoomSpeed": 0.5, "innerScale": 40}},
        {"name": "Spiral Zoom", "set": {"zoomSpeed": 0.4, "aa": 1}},
        {"name": "Twin Strands", "set": {"strands": 2, "innerScale": 45}},
        {"name": "Five Arm Galaxy", "set": {"strands": 5, "innerScale": 60, "cropMode": 2, "fogAmt": 25}},
        {"name": "Reverse Spiral", "set": {"strands": -1}},
        {"name": "Off Centre Copy", "set": {"innerPos": [0.66, 0.42], "innerScale": 28, "mode": 0}},
        {"name": "Rotated Copy", "set": {"innerRot": 25, "mode": 0, "innerScale": 55}},
        {"name": "Half Unrolled", "set": {"unroll": 50}},
        {"name": "Unrolled Strip", "set": {"unroll": 100, "stripScale": 35}},
        {"name": "Rainbow Levels", "set": {"levelHue": 40, "strands": 3, "innerScale": 50}},
        {"name": "Floor Plane", "set": {"threeD": True, "rotX": -60, "cropMode": 2, "cropScale": 160}},
        {"name": "Vortex Tunnel", "set": {"threeD": True, "vortex": 120, "rotX": -40, "cropMode": 2, "cropScale": 130,
                                          "strands": 2, "innerScale": 45}},
        {"name": "Terraced Vortex", "set": {"threeD": True, "vortex": 90, "vortexShape": 1, "rotX": -45, "mode": 0,
                                            "cropMode": 2, "cropScale": 140}},
        {"name": "Tilted With Focus", "set": {"threeD": True, "rotX": -55, "dofOn": True, "dofBlur": 100, "cropMode": 1,
                                              "cropScale": 220}},
    ]
    return fx("power-droste", "KX Power Droste", "Power Droste", "Distort",
              "The layer repeated inside itself: nested levels or a conformal spiral with any number of strands (also"
              " reversed), inner copy scale / position / rotation, next level shown in the inner frame or through"
              " transparency, infinite zoom and spiral rotation, an unroll from the spiral to the straight log-polar"
              " strip, up to four layers cycling per strand or level with hue shifts and depth fog, mip filtered"
              " sampling from the analytic derivative plus supersampling, and a 3D mode: a plane in the comp camera"
              " that can sink into a vortex funnel or terraces, lit, self shadowed and with depth of field.",
              p, graph(), kind="shader3d", presets=presets)


EFFECTS += [power_droste()]
