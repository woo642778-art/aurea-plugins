"""MX FreeForm Pro: the layer as a deformable 3D surface in the comp camera.

Independent implementation (no Mettle code, presets or assets). The layer becomes a surface whose shape is the sum
of a per-pixel displacement (from the layer itself, a map layer or procedural sources, smoothed in its own blur
passes), a 5 x 5 Catmull-Rom control mesh with x / y / depth offsets per point, and a global cylinder or sphere bend.
The surface is ray marched exactly (fixed-point inversion of the mesh, sign-change search and bisection on the
height function), so there is no tessellation limit. A primitives mode replaces the surface with a grid of 3D shapes
(cubes, spheres, cylinders, cones, octahedra, rods, tiles) whose size, depth or tilt follows the displacement, and a
generator renders up to six transformed clones. Shading uses the VX physically based material library: the layer's
own colours as a dielectric / metal / clear-coat surface or any VX material, environments, key and fill light, soft
self-shadows and occlusion.
"""

from lib import F, I, A, C, B, E, LY, LI, PT, vis, visall
from px_common import PX, fx, G
from qlib import gauss_hv
from vx_mat import MAT, SHADE, PANO, MAT_NAMES, env_passes, env_params

EFFECTS = []

N = 5  # control mesh resolution (N x N points)

SOURCES = ["None", "Layer Luminance", "Layer Alpha", "Layer Red", "Layer Green", "Layer Blue",
           "Map Layer Luminance", "Map Layer Alpha", "Map Layer Red"]
PROCS = ["None", "Noise (fBm)", "Ridged Noise", "Waves", "Ripple", "Cells", "Pyramids"]
PRIMS = ["Cube", "Sphere", "Cylinder", "Cone", "Octahedron", "Rod", "Tile"]


# ---------------------------------------------------------------- height pass
HEIGHT = PX + r"""
float fp_chan(vec4 c, int k) {   // c premultiplied; k: 0 luminance 1 alpha 2 r 3 g 4 b
    if (k == 1) return c.a;
    if (k == 2) return c.r;
    if (k == 3) return c.g;
    if (k == 4) return c.b;
    return dot(c.rgb, vec3(0.2126, 0.7152, 0.0722));
}
float fp_proc(vec2 L, float t) {
    int pm = int(procType + 0.5);
    vec2 px = (L - 0.5) * aurea.layer.xy;
    float sc = max(procScale, 1.0);
    float ph = procSpeed * t;
    if (pm == 1) return q_fbm(vec3(px / sc, ph * 0.2 + procSeed * 7.31), int(procDetail + 0.5), 0.5, 2.03) * 0.75 + 0.5;
    if (pm == 2) {
        float a = 0.0, w = 0.5, f = 1.0;
        for (int i = 0; i < 8; ++i) {
            if (i >= int(procDetail + 0.5)) break;
            float n = 1.0 - abs(q_noise(vec3(px / sc * f, ph * 0.2 + procSeed * 7.31 + float(i) * 3.1)));
            a += n * n * w; w *= 0.5; f *= 2.03;
        }
        return a;
    }
    if (pm == 3) {
        vec2 d = vec2(cos(procAngle), sin(procAngle));
        return 0.5 + 0.5 * sin(6.2831853 * (dot(px, d) / sc - ph));
    }
    if (pm == 4) {
        vec2 c = (aurea_layer_uv(procCenter) - 0.5) * aurea.layer.xy;
        float r = length(px - c);
        float dec = exp(-r / max(procDecay, 1.0));
        return 0.5 + 0.5 * sin(6.2831853 * (r / sc - ph)) * dec;
    }
    if (pm == 5) { vec4 ce = q_cell(vec3(px / sc, ph * 0.2 + procSeed), 1.0); return 1.0 - clamp(ce.x, 0.0, 1.0); }
    if (pm == 6) { vec2 g = abs(fract(px / sc + 0.5) - 0.5) * 2.0; return 1.0 - max(g.x, g.y); }
    return 0.0;
}
vec4 aurea_main(vec2 uv) {
    vec2 L = aurea_layer_uv(uv);
    float t = aurea.time.x;
    int sk = int(dispSource + 0.5);
    float h = 0.0, w = 0.0;
    if (sk >= 1 && sk <= 5) {
        vec2 u = aurea_uv_from_layer(clamp(L, 0.0, 1.0));
        h = fp_chan(texture(aurea_source, u), sk == 1 ? 0 : sk);
        w = 1.0;
    } else if (sk >= 6) {
        if (dispMap_connected) {
            vec2 m = (L - 0.5) / max(mapScale * 0.01, 1e-3) + 0.5 - (aurea_layer_uv(mapOffset) - 0.5);
            m = mapTile > 0.5 ? fract(m) : m;
            vec4 c = (m.x < 0.0 || m.y < 0.0 || m.x > 1.0 || m.y > 1.0) ? vec4(0.0) : texture(dispMap, m);
            h = fp_chan(c, sk == 6 ? 0 : (sk == 7 ? 1 : 2));
        }
        w = 1.0;
    }
    h = clamp(pow(clamp(h, 0.0, 1.0), max(dispGamma * 0.01, 0.05)), 0.0, 1.0);
    if (dispInvert > 0.5) h = 1.0 - h;
    float v = w > 0.0 ? (h - dispMid * 0.01) * dispAmt : 0.0;
    if (int(procType + 0.5) > 0) {
        float pr = fp_proc(L, t);
        if (procMode > 0.5 && w > 0.0) v *= mix(1.0, pr * 2.0, procAmt * 0.01);
        else v += (pr - 0.5) * procHeight;
    }
    float sa = texture(aurea_source, aurea_uv_from_layer(clamp(L, 0.0, 1.0))).a;
    return vec4(v, sa, 0.0, 1.0);
}
"""


def mesh_setup():
    lines = ["void fp_setup_mesh() {", "    float k = useMesh > 0.5 ? meshAmt * 0.01 : 0.0;", "    fp_mx = 0.0; fp_mz = 0.0;"]
    for r in range(N):
        for c in range(N):
            i = r * N + c
            lines.append(f"    fp_m[{i}] = vec3((aurea_layer_uv(m{r}{c}) - vec2({c / (N - 1):.4f}, {r / (N - 1):.4f})) * aurea.layer.xy,"
                         f" -z{r}{c}) * k;")
            lines.append(f"    fp_mx = max(fp_mx, length(fp_m[{i}].xy)); fp_mz = max(fp_mz, abs(fp_m[{i}].z));")
    lines.append("}")
    return "\n".join(lines)


# ---------------------------------------------------------------- render
CORE = r"""
// ---- MX FreeForm Pro ----
vec3 vm_env(vec3 q_d, float q_r);
const int FP_N = 5;
vec3 fp_m[25];
float fp_mx, fp_mz;             // largest xy / depth offset of the mesh
mat3 fp_R, fp_Ri; vec3 fp_c; float fp_s; float fp_t; vec3 fp_L; bool fp_ptl; vec3 fp_lp;
vec3 fp_co; mat3 fp_cR; float fp_cs;   // the clone being traced: offset, rotation, scale
float fp_bk;                    // bend curvature (1 / px), 0 = flat
int fp_bm;                      // bend mode
""" + mesh_setup() + r"""

mat3 fp_rot(vec3 a) {
    float cx = cos(a.x), sx = sin(a.x), cy = cos(a.y), sy = sin(a.y), cz = cos(a.z), sz = sin(a.z);
    mat3 X = mat3(1.0, 0.0, 0.0, 0.0, cx, sx, 0.0, -sx, cx);
    mat3 Y = mat3(cy, 0.0, -sy, 0.0, 1.0, 0.0, sy, 0.0, cy);
    mat3 Z = mat3(cz, sz, 0.0, -sz, cz, 0.0, 0.0, 0.0, 1.0);
    return Z * Y * X;
}
// Catmull-Rom mesh offset at layer uv L
bool fp_mon;                    // the mesh has any offset at all
vec3 fp_mesh(vec2 L) {
    if (!fp_mon) return vec3(0.0);
    vec2 s = clamp(L, 0.0, 1.0) * float(FP_N - 1);
    ivec2 k = clamp(ivec2(floor(s)), ivec2(0), ivec2(FP_N - 2));
    vec2 f = s - vec2(k);
    vec2 f2 = f * f, f3 = f2 * f;
    vec2 w0 = (-f + 2.0 * f2 - f3) * 0.5, w1 = (2.0 - 5.0 * f2 + 3.0 * f3) * 0.5;
    vec2 w2 = (f + 4.0 * f2 - 3.0 * f3) * 0.5, w3 = (-f2 + f3) * 0.5;
    float wx[4]; wx[0] = w0.x; wx[1] = w1.x; wx[2] = w2.x; wx[3] = w3.x;
    float wy[4]; wy[0] = w0.y; wy[1] = w1.y; wy[2] = w2.y; wy[3] = w3.y;
    vec3 acc = vec3(0.0);
    for (int j = 0; j < 4; ++j) {
        int r = clamp(k.y - 1 + j, 0, FP_N - 1);
        for (int i = 0; i < 4; ++i) {
            int c = clamp(k.x - 1 + i, 0, FP_N - 1);
            acc += fp_m[r * FP_N + c] * wx[i] * wy[j];
        }
    }
    return acc;
}
vec2 fp_Lof(vec2 b) { return b / aurea.layer.xy + 0.5; }
float fp_hpx(vec2 b) { return texture(fpHb, aurea_uv_from_layer(clamp(fp_Lof(b), 0.0, 1.0))).r; }
float fp_alpha(vec2 b) {
    vec2 L = fp_Lof(b);
    if (L.x < 0.0 || L.y < 0.0 || L.x > 1.0 || L.y > 1.0) return 0.0;
    return texture(aurea_source, aurea_uv_from_layer(L)).a;
}
vec4 fp_layer(vec2 b) {
    vec2 L = fp_Lof(b);
    if (L.x < 0.0 || L.y < 0.0 || L.x > 1.0 || L.y > 1.0) return vec4(0.0);
    return texture(aurea_source, aurea_uv_from_layer(L));
}
// base point b -> flat-space point (before the bend)
vec3 fp_embed(vec2 b) {
    vec3 d = fp_mesh(fp_Lof(b));
    return vec3(b + d.xy, d.z - fp_hpx(b));
}
// flat xy -> base point (fixed-point inversion of the mesh)
vec2 fp_inv(vec2 q) {
    if (fp_mx < 0.01) return q;
    vec2 b = q;
    for (int i = 0; i < 5; ++i) b = q - fp_mesh(fp_Lof(b)).xy;
    return b;
}
// bends: local <-> flat
vec3 fp_unbend(vec3 p) {
    if (fp_bk == 0.0) return p;
    float r = 1.0 / fp_bk, sg = sign(r), ar = abs(r);
    if (fp_bm == 1) { vec2 q = vec2(p.x, p.z - r); float a = atan(q.x, -q.y * sg); return vec3(a * ar, p.y, r - length(q) * sg); }
    if (fp_bm == 2) { vec2 q = vec2(p.y, p.z - r); float a = atan(q.x, -q.y * sg); return vec3(p.x, a * ar, r - length(q) * sg); }
    vec3 q = p - vec3(0.0, 0.0, r);
    float rho = max(length(q), 1e-4);
    float a = atan(q.x, -q.z * sg), b = asin(clamp(q.y / rho, -1.0, 1.0));
    return vec3(a * ar, b * ar, r - rho * sg);
}
vec3 fp_bend(vec3 f) {
    if (fp_bk == 0.0) return f;
    float r = 1.0 / fp_bk, sg = sign(r), ar = abs(r);
    float rho = (r - f.z) * sg;
    if (fp_bm == 1) { float a = f.x / ar; return vec3(rho * sin(a), f.y, r - sg * rho * cos(a)); }
    if (fp_bm == 2) { float a = f.y / ar; return vec3(f.x, rho * sin(a), r - sg * rho * cos(a)); }
    float a = f.x / ar, b = f.y / ar;
    return vec3(0.0, 0.0, r) + rho * vec3(cos(b) * sin(a), sin(b), -sg * cos(b) * cos(a));
}
// signed height function at a local point: < 0 in front of the surface (camera side), > 0 behind;
// valid = false outside the layer
float fp_f(vec3 p, out bool valid, out vec2 bo) {
    vec3 q = fp_unbend(p);
    vec2 b = fp_inv(q.xy);
    vec2 L = fp_Lof(b);
    valid = L.x >= 0.0 && L.y >= 0.0 && L.x <= 1.0 && L.y <= 1.0;
    bo = b;
    return q.z - fp_embed(b).z;
}

// ---- primitives ----
float fp_hash(vec2 c) { return fract(sin(dot(c, vec2(127.1, 311.7)) + primSeed * 17.13) * 43758.5453); }
float fp_box(vec3 p, vec3 h, float r) { vec3 d = abs(p) - h + r; return length(max(d, 0.0)) + min(max(d.x, max(d.y, d.z)), 0.0) - r; }
// one cell's primitive; returns distance and writes its colour sample point
float fp_cellsd(vec3 q, vec2 ci, out vec2 cpt) {
    float cs = max(primSize, 2.0);
    vec2 cc = (ci + 0.5) * cs - aurea.layer.xy * 0.5;
    cpt = cc;
    vec2 L = fp_Lof(cc);
    if (L.x < 0.0 || L.y < 0.0 || L.x > 1.0 || L.y > 1.0) return 1e5;
    if (fp_alpha(cc) < primAlphaCut * 0.01) return 1e5;
    float h = fp_hpx(cc);
    float hn = h / max(abs(dispAmt) + abs(procHeight), 1.0);
    vec3 md = fp_mesh(L);
    float rnd = fp_hash(ci);
    float fill = primFill * 0.01 * mix(1.0, 0.5 + rnd, primRandSize * 0.01);
    float hx = cs * 0.5 * fill;
    int pm = int(primMode + 0.5);
    float back = md.z + primDepth * 0.5, front = md.z - primDepth * 0.5;
    if (pm == 0) front -= max(h, -primDepth * 0.95 + 0.5);                 // extrude toward the camera
    else if (pm == 1) hx *= clamp(0.5 + hn, 0.0, 1.5);                      // scale by height
    else { back -= h; front -= h; }                                         // push
    float hz = max((back - front) * 0.5, 0.25);
    vec3 cen = vec3(cc + md.xy, (back + front) * 0.5);
    vec3 p = q - cen;
    float tilt = primTilt * hn + (rnd - 0.5) * 2.0 * primRandRot;
    float spin = primSpin * hn + (fp_hash(ci + 7.0) - 0.5) * 2.0 * primRandRot;
    if (tilt != 0.0 || spin != 0.0) p = transpose(fp_rot(vec3(tilt, 0.0, spin))) * p;
    if (hx < 0.05) return 1e5;
    int sh = int(primShape + 0.5);
    float rr = min(primRound * 0.01 * hx, min(hx, hz) * 0.95);
    if (sh == 0) return fp_box(p, vec3(hx, hx, hz), rr);
    if (sh == 1) { vec3 e = vec3(hx, hx, max(hz, hx * 0.2)); float k0 = length(p / e); return (k0 - 1.0) * min(e.x, e.z); }
    if (sh == 2) { vec2 d = abs(vec2(length(p.xy), p.z)) - vec2(hx, hz); return min(max(d.x, d.y), 0.0) + length(max(d, 0.0)); }
    if (sh == 3) {
        float w = clamp((hz - p.z) / (2.0 * hz), 0.0, 1.0);                  // 0 at the back, 1 at the front tip
        float k = cos(atan(hx, 2.0 * hz));
        return max(length(p.xy) - hx * (1.0 - w), abs(p.z) - hz) * k;
    }
    if (sh == 4) { vec3 a = abs(p) / vec3(hx, hx, hz); return (a.x + a.y + a.z - 1.0) * min(hx, hz) * 0.57735; }
    if (sh == 5) { vec2 d = abs(vec2(length(p.xy), p.z)) - vec2(hx * 0.3, hz); return min(max(d.x, d.y), 0.0) + length(max(d, 0.0)); }
    return fp_box(p, vec3(hx, hx, max(primTileThick * 0.5, 0.3)), rr);
}
float fp_psd(vec3 p, out vec2 cpt) {
    vec3 q = fp_unbend(p);
    q.xy = fp_inv(q.xy);
    float cs = max(primSize, 2.0);
    vec2 g = (q.xy + aurea.layer.xy * 0.5) / cs;
    vec2 c0 = floor(g);
    vec2 dn = sign(fract(g) - 0.5);
    float d = 1e5;
    cpt = vec2(0.0);
    for (int j = 0; j < 2; ++j) for (int i = 0; i < 2; ++i) {
        vec2 cp;
        float di = fp_cellsd(q, c0 + vec2(float(i), float(j)) * dn, cp);
        if (di < d) { d = di; cpt = cp; }
    }
    // never step past the next cell boundary by more than half a cell
    vec2 fr = fract(g) * cs;
    float wall = min(min(fr.x, cs - fr.x), min(fr.y, cs - fr.y));
    return min(d, wall + cs * 0.5);
}
float fp_psd0(vec3 p) { vec2 c; return fp_psd(p, c); }

vec3 fp_keydir() { return normalize(vec3(sin(keyAz) * cos(keyEl), -sin(keyEl), -cos(keyAz) * cos(keyEl))); }
vec3 vm_sundir() { return fp_L; }
vec3 vm_bg(vec2 o, float r) { return vm_env(normalize(vec3(o * 0.0015, 1.0)), r); }
"""

MAIN = r"""
// trace one clone; returns hit distance (t along the world ray) or -1, plus local point, base point and side
float fp_trace(vec3 ro, vec3 rd, out vec3 lp, out vec2 bp, out bool backf, out vec2 cpt) {
    vec3 lo = transpose(fp_cR) * ((fp_Ri * (ro - fp_c) / fp_s) - fp_co) / fp_cs;
    vec3 ld = transpose(fp_cR) * (fp_Ri * rd) / (fp_s * fp_cs);      // unnormalised: t stays the world t
    float ll = length(ld);
    int pmode = int(renderMode + 0.5);
    float zext = abs(dispAmt) + abs(procHeight) + fp_mz + 4.0 + (pmode == 1 ? primDepth + max(primSize, 2.0) : 0.0);
    vec3 bb = vec3(aurea.layer.xy * 0.5 + fp_mx + 4.0 + (pmode == 1 ? max(primSize, 2.0) : 0.0), zext);
    if (fp_bk != 0.0) { float rm = length(bb); bb = vec3(rm); }
    vec3 iv = 1.0 / (abs(ld) + 1e-12) * sign(ld + 1e-15);
    vec3 ta = (-bb - lo) * iv, tb = (bb - lo) * iv;
    vec3 mn = min(ta, tb), mx = max(ta, tb);
    float t0 = max(max(max(mn.x, mn.y), mn.z), 0.0), t1 = min(min(mx.x, mx.y), mx.z);
    backf = false; cpt = vec2(0.0); lp = vec3(0.0); bp = vec2(0.0);
    if (t1 <= t0) return -1.0;
    int qq = int(quality + 0.5);
    int steps = qq == 0 ? 64 : (qq == 1 ? 128 : 256);
    if (pmode == 1) {
        float t = t0;
        float px = 1.0 / max(aurea.lens.w * max(aurea.layer.z, 1e-3), 1e-3);
        for (int i = 0; i < 300; ++i) {
            if (i >= steps + 40 || t > t1) break;
            vec3 p = lo + ld * t;
            vec2 c;
            float d = fp_psd(p, c);
            float eps = max(t * ll * px * 0.4, 0.05);
            if (d < eps) { lp = p; cpt = c; bp = c; return t; }
            t += max(d * 0.75, eps * 0.5) / ll;
        }
        return -1.0;
    }
    float dt = (t1 - t0) / float(steps);
    float t = t0;
    bool vprev; vec2 bprev;
    float fprev = fp_f(lo + ld * t, vprev, bprev);
    for (int i = 0; i < 256; ++i) {
        if (i >= steps) break;
        float tn = t + dt;
        bool v; vec2 b;
        float f = fp_f(lo + ld * tn, v, b);
        if (v && vprev && (f > 0.0) != (fprev > 0.0)) {
            float ta2 = t, tb2 = tn, fa = fprev;
            for (int k = 0; k < 8; ++k) {
                float tm = 0.5 * (ta2 + tb2);
                bool vm; vec2 bm;
                float fm = fp_f(lo + ld * tm, vm, bm);
                if ((fm > 0.0) == (fa > 0.0)) { ta2 = tm; fa = fm; } else tb2 = tm;
            }
            float th = 0.5 * (ta2 + tb2);
            bool vh; vec2 bh;
            fp_f(lo + ld * th, vh, bh);
            bool bf = fprev > 0.0;
            float al = fp_alpha(bh);
            bool keep = !(alphaMode > 0.5 && al < 0.5) && !(bf && int(backMode + 0.5) == 3);
            if (keep) { lp = lo + ld * th; bp = bh; backf = bf; return th; }
        }
        t = tn; fprev = f; vprev = v; bprev = b;
    }
    return -1.0;
}
vec3 fp_surfn(vec2 b, float e) {   // local-space normal of the surface (front side)
    vec3 sx = fp_bend(fp_embed(b + vec2(e, 0.0))) - fp_bend(fp_embed(b - vec2(e, 0.0)));
    vec3 sy = fp_bend(fp_embed(b + vec2(0.0, e))) - fp_bend(fp_embed(b - vec2(0.0, e)));
    return -normalize(cross(sx, sy));
}
vec3 fp_primn(vec3 p, float e) {
    vec2 k = vec2(1.0, -1.0);
    return normalize(k.xyy * fp_psd0(p + k.xyy * e) + k.yyx * fp_psd0(p + k.yyx * e) +
                     k.yxy * fp_psd0(p + k.yxy * e) + k.xxx * fp_psd0(p + k.xxx * e));
}
vec4 aurea_main(vec2 uv) {
    fp_t = aurea.time.x;
    fp_setup_mesh();
    fp_mon = fp_mx > 0.01 || fp_mz > 0.01;
    fp_bm = int(bendMode + 0.5);
    fp_bk = fp_bm == 0 ? 0.0 : (fp_bm == 2 ? bendAmt / max(aurea.layer.y, 1.0) : bendAmt / max(aurea.layer.x, 1.0));
    if (abs(fp_bk) < 1e-7) fp_bk = 0.0;
    vec3 ro, rd;
    aurea_ray(uv, ro, rd);
    fp_c = vec3(aurea_comp_px(aurea_uv_from_layer(vec2(0.5))), 0.0) + vec3(posX, posY, posZ);
    mat3 nb = mat3(1.0);
    if (aurea_layer_valid(centerNull)) {
        nb = mat3(aurea_layer_axis(centerNull, 0), aurea_layer_axis(centerNull, 1), aurea_layer_axis(centerNull, 2));
        fp_c = aurea_layer_position(centerNull) + nb * vec3(posX, posY, posZ);
    }
    fp_R = nb * fp_rot(vec3(rotX, rotY, rotZ) + radians(vec3(spinX, spinY, spinZ)) * fp_t);
    fp_Ri = transpose(fp_R);
    fp_s = max(objScale * 0.01, 1e-3);
    fp_ptl = aurea_layer_valid(lightLayer);
    fp_lp = fp_ptl ? aurea_layer_position(lightLayer) : vec3(0.0);
    fp_L = fp_keydir();
    int pmode = int(renderMode + 0.5);
    int nc = useGen > 0.5 ? int(genCount + 0.5) : 1;
    float tbest = 1e30; vec3 lpb = vec3(0.0); vec2 bpb = vec2(0.0), cpb = vec2(0.0); bool bfb = false; int cbest = 0;
    vec3 cob = vec3(0.0); mat3 cRb = mat3(1.0); float csb = 1.0;
    for (int ci = 0; ci < 6; ++ci) {
        if (ci >= nc) break;
        float fc = float(ci);
        fp_co = vec3(genOffX, genOffY, genOffZ) * fc;
        fp_cR = fp_rot(vec3(genRotX, genRotY, genRotZ) * fc);
        fp_cs = pow(max(genScale * 0.01, 0.05), fc);
        vec3 lp; vec2 bp, cp; bool bf;
        float th = fp_trace(ro, rd, lp, bp, bf, cp);
        if (th > 0.0 && th < tbest) { tbest = th; lpb = lp; bpb = bp; cpb = cp; bfb = bf; cbest = ci; cob = fp_co; cRb = fp_cR; csb = fp_cs; }
    }
    int om = int(outMode + 0.5);
    if (tbest > 1e29) return vec4(0.0);
    fp_co = cob; fp_cR = cRb; fp_cs = csb;
    mat3 Mw = fp_R * fp_cR;                     // local (clone) -> world rotation
    float sc = fp_s * fp_cs;
    vec3 pw = ro + rd * tbest;
    float px = 1.0 / max(aurea.lens.w * max(aurea.layer.z, 1e-3), 1e-3);
    float e = max(tbest * px / sc, 0.35);
    vec3 nl;
    vec4 lc;
    float cov = 1.0;
    if (pmode == 1) {
        nl = fp_primn(lpb, e * 0.5);
        lc = primColorAt > 0.5 ? fp_layer(fp_inv(fp_unbend(lpb).xy)) : fp_layer(cpb);
        if (primColorAt > 0.5 && lc.a < 0.01) lc = fp_layer(cpb);
    } else {
        nl = fp_surfn(bpb, max(e, smoothN));
        if (bfb) nl = -nl;
        lc = fp_layer(bpb);
        cov = alphaMode > 0.5 ? 1.0 : lc.a;
    }
    cov *= pow(max(genFade * 0.01, 0.0), float(cbest));
    vec3 N = normalize(Mw * nl);
    vec3 V = -rd;
    if (dot(N, V) < 0.0 && pmode == 1) N = -N;
    vec3 alb = lc.a > 0.002 ? lc.rgb / lc.a : vec3(0.0);
    if (bfb) {
        int bm = int(backMode + 0.5);
        if (bm == 1) alb = backColor.rgb;
        else if (bm == 2) alb *= 0.35;
    }
    int mi = int(surfMat + 0.5);
    VMat m;
    if (mi == 0) {
        m.alb = alb; m.met = surfMetal * 0.01; m.rgh = surfRough * 0.01; m.cc = surfCoat * 0.01;
        m.em = alb * selfIllum * 0.01; m.tr = 0.0; m.ior = 1.5; m.ir = 0.0; m.rim = 0.0; m.toon = 0.0;
    } else {
        m = vm_get(mi - 1, (pmode == 1 ? lpb : vec3(bpb, 0.0)) / max(patScale, 1.0), matColor.rgb, matColor2.rgb, fp_t);
        if (tintLayer > 0.5) { m.alb *= alb; m.em *= alb; }
    }
    if (fp_ptl) fp_L = normalize(fp_lp - pw);
    vec3 Ll = transpose(Mw) * fp_L;             // light in clone-local space
    // soft self-shadow
    float sh = 1.0;
    if (shadows > 0.5 && dot(N, fp_L) > 0.0) {
        float kk = mix(32.0, 3.0, shadowSoft * 0.01);
        float res = 1.0;
        if (pmode == 1) {
            float st = max(e * 2.0, 0.6);
            vec3 sp = lpb + nl * max(e * 2.0, 0.6);
            for (int i = 0; i < 48; ++i) {
                float d = fp_psd0(sp + Ll * st);
                if (d < 0.02) { res = 0.0; break; }
                res = min(res, kk * d / st);
                st += clamp(d * 0.75, 0.4, 80.0);
                if (st > 3000.0) break;
            }
        } else {
            vec3 sp = lpb + nl * max(e * 1.5, 0.5);
            float span = abs(dispAmt) + abs(procHeight) + fp_mz + 20.0;
            float st = max(e, 0.5);
            for (int i = 0; i < 32; ++i) {
                bool v; vec2 b;
                vec3 q = sp + Ll * st;
                float f = fp_f(q, v, b);
                float fs = bfb ? f : -f;                // > 0 while still on the lit side
                if (v) res = min(res, kk * fs / st);
                if (v && fs < 0.0) { res = 0.0; break; }
                st *= 1.18;
                if (st > span * 6.0) break;
            }
        }
        sh = smoothstep(0.0, 1.0, clamp(res, 0.0, 1.0));
    }
    // occlusion
    float ao = 1.0;
    if (aoAmt > 0.0) {
        float o = 0.0;
        if (pmode == 1) {
            float w = 1.0;
            for (int i = 0; i < 5; ++i) {
                float h = aoRadius * (0.08 + 0.92 * float(i) / 4.0);
                o += max(h - fp_psd0(lpb + nl * h), 0.0) * w; w *= 0.7;
            }
            ao = clamp(1.0 - aoAmt * 0.01 * o / max(aoRadius, 1.0) * 1.3, 0.0, 1.0);
        } else {
            float h0 = fp_hpx(bpb);
            for (int i = 0; i < 8; ++i) {
                float a = float(i) * 0.785398;
                vec2 d = vec2(cos(a), sin(a));
                o += max(fp_hpx(bpb + d * aoRadius * 0.5) - h0, 0.0) + max(fp_hpx(bpb + d * aoRadius) - h0, 0.0) * 0.5;
            }
            ao = clamp(1.0 - aoAmt * 0.01 * o / (12.0 * max(aoRadius, 1.0)) * 2.0, 0.0, 1.0);
        }
    }
    vec3 col = vm_shade(m, N, V, sh, ao, vec4(0.0));
    col *= exp2(exposure);
    if (om == 1) col = N * vec3(0.5, -0.5, -0.5) + 0.5;
    if (om == 2) {
        float v = 1.0 - clamp((tbest - depthNear) / max(depthFar - depthNear, 1.0), 0.0, 1.0);
        col = vec3(v);
    }
    if (om == 3) col = vec3(clamp(0.5 + fp_hpx(bpb) / max(2.0 * (abs(dispAmt) + abs(procHeight)), 1.0), 0.0, 1.0));
    if (om == 4) col = vec3(fp_Lof(bpb), 0.0);
    if (om == 5) col = vec3(1.0);
    return vec4(col, 1.0) * cov;
}
"""

FINAL = PX + r"""
vec4 aurea_main(vec2 uv) {
    vec4 o = texture(fpR, uv);
    int cm = int(compMode + 0.5);
    vec4 s = texture(aurea_source, uv);
    if (cm == 1) return o + s * (1.0 - o.a);
    if (cm == 2) return s + o * (1.0 - s.a);
    return o;
}
"""


def freeform():
    g = G()
    g.add(HEIGHT, "fpH", 0.5)
    hb = gauss_hv(g, "fph", "fpH", "dispSmooth", 0.5)
    env_ins = env_passes(g, PX)
    render = PX + MAT + PANO + SHADE.replace("vec3 vm_edir", CORE.replace("fpHb", hb) + "\nvec3 vm_edir", 1) \
        + MAIN.replace("fpHb", hb)
    g.add(render, "fpR", 1.0, [hb] + env_ins)
    passes = g.final(FINAL, ["fpR"])

    p = [E("renderMode", "Render As", ["Surface", "Primitives"], 0)]
    # displacement
    p += [E("dispSource", "Displacement Source", SOURCES, 1), LI("dispMap", "Displacement Map Layer"),
          F("dispAmt", "Displacement Height (px)", 120, -4000, 4000), F("dispMid", "Displacement Midpoint (%)", 0, 0, 100),
          F("dispSmooth", "Displacement Smoothness (px)", 3, 0, 200), F("dispGamma", "Displacement Contrast (gamma %)", 100, 5, 1000),
          B("dispInvert", "Invert Displacement", False),
          F("mapScale", "Map Scale (%)", 100, 1, 2000), PT("mapOffset", "Map Center", (0.5, 0.5)), B("mapTile", "Tile Map", False)]
    p += [E("procType", "Procedural Displacement", PROCS, 0),
          F("procHeight", "Procedural Height (px)", 80, -4000, 4000),
          B("procMode", "Procedural Modulates Source (instead of adding)", False),
          F("procAmt", "Modulation Amount (%)", 100, 0, 100),
          F("procScale", "Procedural Scale (px)", 160, 1, 10000), F("procDetail", "Procedural Detail (octaves)", 4, 1, 8),
          F("procSpeed", "Procedural Speed (cycles/s)", 0.25, -20, 20), F("procSeed", "Procedural Seed", 1, 0, 999),
          A("procAngle", "Wave Direction", 0), PT("procCenter", "Ripple Center", (0.5, 0.5)),
          F("procDecay", "Ripple Decay (px)", 600, 1, 100000)]
    # mesh
    p += [B("useMesh", "Enable Control Mesh", True), F("meshAmt", "Mesh Amount (%)", 100, -200, 400)]
    for r in range(N):
        for c in range(N):
            p += [PT(f"m{r}{c}", f"Mesh Point Row {r + 1} Col {c + 1}", (c / (N - 1), r / (N - 1))),
                  F(f"z{r}{c}", f"Mesh Point Row {r + 1} Col {c + 1} Depth (px)", 0, -10000, 10000)]
    # bend
    p += [E("bendMode", "Bend", ["None", "Cylinder (Horizontal Wrap)", "Cylinder (Vertical Wrap)", "Sphere"], 0),
          A("bendAmt", "Bend Angle (over the layer)", 0, -720, 720)]
    # primitives
    p += visall([E("primShape", "Primitive Shape", PRIMS, 0), F("primSize", "Primitive Cell Size (px)", 24, 2, 1000),
                 F("primFill", "Primitive Fill (%)", 90, 1, 200),
                 E("primMode", "Height Drives", ["Extrusion", "Scale", "Push (depth offset)"], 0),
                 F("primDepth", "Primitive Base Depth (px)", 16, 0, 4000),
                 F("primRound", "Primitive Rounding (%)", 10, 0, 100),
                 F("primTileThick", "Tile Thickness (px)", 2, 0.2, 200),
                 A("primTilt", "Tilt By Height", 0), A("primSpin", "Spin By Height", 0),
                 A("primRandRot", "Random Rotation", 0, 0, 180), F("primRandSize", "Random Size (%)", 0, 0, 100),
                 F("primSeed", "Random Seed", 1, 0, 999), F("primAlphaCut", "Skip Cells Below Alpha (%)", 50, 0, 100),
                 E("primColorAt", "Primitive Colour", ["Cell Centre (pixelated)", "Surface Point"], 0)],
                "renderMode", 1)
    # generator
    p += [B("useGen", "Generator (Clones)", False)]
    p += visall([I("genCount", "Clone Count", 3, 1, 6),
                 F("genOffX", "Clone Offset X (px)", 0, -10000, 10000), F("genOffY", "Clone Offset Y (px)", 0, -10000, 10000),
                 F("genOffZ", "Clone Offset Z (px)", 200, -10000, 10000),
                 A("genRotX", "Clone Rotation X"), A("genRotY", "Clone Rotation Y"), A("genRotZ", "Clone Rotation Z", 0),
                 F("genScale", "Clone Scale (%)", 100, 5, 400), F("genFade", "Clone Opacity (%)", 80, 0, 100)],
                "useGen", True)
    # transform
    p += [LY("centerNull", "Object Null (follow)", ("null",)),
          F("posX", "Position X Offset", 0, -20000, 20000), F("posY", "Position Y Offset", 0, -20000, 20000),
          F("posZ", "Position Z Offset", 0, -20000, 20000),
          A("rotX", "Rotation X", -20), A("rotY", "Rotation Y", 25), A("rotZ", "Rotation Z", 0),
          F("spinX", "Spin X (deg/s)", 0, -720, 720), F("spinY", "Spin Y (deg/s)", 0, -720, 720),
          F("spinZ", "Spin Z (deg/s)", 0, -720, 720), F("objScale", "Scale (%)", 100, 1, 2000)]
    # surface
    p += [E("alphaMode", "Transparent Areas", ["Keep Transparency", "Cut Geometry"], 0),
          E("backMode", "Back Side", ["Layer", "Solid Colour", "Darkened Layer", "Hidden"], 0),
          vis(C("backColor", "Back Side Colour", "#404040"), "backMode", 1),
          E("surfMat", "Material", ["Layer Colours"] + MAT_NAMES, 0),
          vis(F("surfRough", "Roughness (%)", 45, 0, 100), "surfMat", 0),
          vis(F("surfMetal", "Metalness (%)", 0, 0, 100), "surfMat", 0),
          vis(F("surfCoat", "Clear Coat (%)", 0, 0, 100), "surfMat", 0),
          F("selfIllum", "Self Illumination (%)", 0, 0, 400),
          B("tintLayer", "Material Takes Layer Colours", True), C("matColor", "Material Colour", "#C8C8C8"),
          C("matColor2", "Material Colour 2", "#404040"), F("patScale", "Material Pattern Scale", 60, 1, 2000),
          F("smoothN", "Normal Smoothing (px)", 1, 0.2, 40),
          F("roughAdj", "Roughness Scale (%)", 100, 0, 400), F("refrStrength", "Refraction Amount", 140, 0, 2000)]
    p += env_params(0)
    p += [LY("lightLayer", "Key Light Layer (follow)", ("light", "null")),
          A("keyAz", "Key Light Direction", -40, -360, 360), A("keyEl", "Key Light Height", 40, -90, 90),
          C("keyColor", "Key Light Colour", "#FFF4E6"), F("keyInt", "Key Light Intensity", 110, 0, 1000),
          C("fillColor", "Fill Light Colour", "#C8D8FF"), F("fillInt", "Fill Light Intensity", 25, 0, 1000),
          B("shadows", "Self Shadows", True), F("shadowSoft", "Shadow Softness (%)", 40, 0, 100),
          F("aoAmt", "Ambient Occlusion (%)", 60, 0, 300), F("aoRadius", "Occlusion Radius (px)", 30, 1, 1000)]
    p += [E("quality", "Quality", ["Draft", "Good", "Best"], 1), F("exposure", "Exposure (stops)", 0, -8, 8),
          E("outMode", "Output", ["Shaded", "Normals", "Depth", "Height Map", "Surface UV", "Matte"], 0),
          vis(F("depthNear", "Depth Near (px)", 500, 0, 100000), "outMode", 2),
          vis(F("depthFar", "Depth Far (px)", 3000, 1, 100000), "outMode", 2),
          E("compMode", "Composite", ["3D Only", "Over Original Layer", "Behind Original Layer"], 0)]

    presets = [
        {"name": "Luma Relief", "set": {}},
        {"name": "Deep Emboss Metal", "set": {"dispAmt": 60, "dispSmooth": 2, "surfMetal": 100, "surfRough": 25,
                                              "envType": 2, "rotX": -30, "rotY": 15}},
        {"name": "Rolling Waves", "set": {"dispSource": 0, "procType": 3, "procHeight": 70, "procScale": 320,
                                          "procSpeed": 0.4, "procAngle": 30, "rotX": -45, "rotY": 0}},
        {"name": "Water Ripple", "set": {"dispSource": 0, "procType": 4, "procHeight": 50, "procScale": 90,
                                         "procSpeed": 0.8, "procDecay": 900, "rotX": -50, "rotY": 0, "surfRough": 12}},
        {"name": "Terrain Noise", "set": {"dispSource": 0, "procType": 2, "procHeight": 220, "procScale": 420,
                                          "procDetail": 6, "rotX": -60, "rotY": 20, "aoAmt": 120}},
        {"name": "Page Curl Cylinder", "set": {"dispAmt": 0, "bendMode": 1, "bendAmt": 160, "rotY": 30, "rotX": -10}},
        {"name": "Globe Wrap", "set": {"dispAmt": 30, "bendMode": 3, "bendAmt": 180, "rotY": 0, "rotX": 0,
                                       "spinY": 30}},
        {"name": "Pillow Mesh", "set": {"dispAmt": 0, "z11": 260, "z13": 260, "z31": 260, "z33": 260, "z22": 420,
                                        "rotX": -25, "rotY": 30}},
        {"name": "Fold In Middle", "set": {"dispAmt": 0, "z02": -300, "z12": -300, "z22": -300, "z32": -300, "z42": -300,
                                           "rotX": -15, "rotY": 35}},
        {"name": "Pixel Blocks", "set": {"renderMode": 1, "primShape": 0, "primSize": 20, "dispAmt": 140,
                                         "rotX": -35, "rotY": 30}},
        {"name": "Pin Screen Rods", "set": {"renderMode": 1, "primShape": 5, "primSize": 18, "primFill": 130, "primDepth": 6,
                                            "dispAmt": 200, "surfMetal": 60, "surfRough": 30, "envType": 1,
                                            "keyInt": 160, "rotX": -40, "rotY": 25}},
        {"name": "Sphere Halftone", "set": {"renderMode": 1, "primShape": 1, "primMode": 1, "primSize": 22,
                                            "dispAmt": 100, "dispMid": 0, "rotX": -20, "rotY": 20}},
        {"name": "Flipping Tiles", "set": {"renderMode": 1, "primShape": 6, "primSize": 40, "primMode": 2,
                                           "dispAmt": 0, "procType": 3, "procHeight": 200, "procScale": 600,
                                           "primTilt": 90, "procSpeed": 0.3, "rotX": -15, "rotY": 15}},
        {"name": "Echo Stack", "set": {"useGen": True, "genCount": 4, "genOffX": 150, "genOffY": -60, "genOffZ": 140,
                                       "genRotZ": 4, "genScale": 92, "genFade": 75, "objScale": 70, "posX": -160,
                                       "rotX": -15, "rotY": 40}},
    ]
    return fx("freeform-pro", "MX FreeForm Pro", "FreeForm Pro", "3D",
              "The layer as a deformable 3D surface in the comp camera: per-pixel displacement from the layer, a map"
              " layer or seven procedural sources (with smoothing, contrast, midpoint and animation), a 5 x 5 control"
              " mesh with x / y / depth per point, cylinder and sphere bends, a primitives mode (cubes, spheres,"
              " cylinders, cones, octahedra, rods, tiles driven by the displacement), a clone generator, the 30 VX"
              " materials or the layer's own colours, environments, key and fill light, self shadows and occlusion,"
              " plus normal / depth / height / UV / matte outputs.", p, passes, kind="shader3d", presets=presets)


EFFECTS += [freeform()]
