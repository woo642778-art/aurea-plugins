"""KX Power Sphere / Power Cylinder / Power Hyperboloid: the layer wrapped on a quadric in the comp camera.

Independent implementation (no CROSSPHERE code, presets or assets). One engine traces the three surface families in
the comp camera (shader3d) and shades them with the VX physically based library:

- Sphere: exact ray / sphere intersection. Two unfold styles: "Peel" bends the sphere into a cap of constant curvature
  that keeps arc lengths from the unfold centre (0 % sphere, 100 % flat disc, 200 % turned inside out), solved
  analytically; "To Rectangle" first straightens the meridians into a cylinder (a surface of revolution solved by
  sphere tracing with a Newton latitude inverse) and then unrolls that cylinder into the flat equirectangular sheet.
- Cylinder: a cylinder whose radius can flare into a one-sheet hyperboloid, taper into a cone and ripple, unrolled by
  the same constant-curvature family (cylinder -> flat sheet -> inverted), with optional end caps.
- Hyperboloid: the two sheets of a two-sheet hyperboloid as height fields over the axis plane, flattened by the
  unfold (100 % = two parallel planes, 200 % = the sheets turned the other way), planar or polar texture mapping and
  a second layer for the lower sheet.

Shared: ellipsoidal scale, position / rotation / spin or a 3D null, texture repeat / offset / flip / tile with seam
aware gradients, two hits composited so transparent textures show the far wall, back side modes, smooth, disco ball
(mirror facets with grout) and mosaic surface styles, image based light with the VX environments or a panorama layer,
key light (direction or light layer) and a second light layer, soft self shadows that respect texture transparency,
a floor that catches the shadow, and depth of field from the traced depth (scatter-as-gather with a focus distance or
focus null).
"""

from lib import F, I, A, C, B, E, LY, LI, vis, visall
from px_common import PX, fx, G
from vx_mat import MAT, SHADE, PANO, env_passes, env_params

EFFECTS = []

# ------------------------------------------------------------------ common GLSL (before the shape code)
COMMON = r"""
// ---- KX Power engine ----
vec3 vm_env(vec3 q_d, float q_r);
mat3 kx_R, kx_Ri; vec3 kx_c; vec3 kx_k; float kx_t; float kx_R0;
vec3 kx_L; bool kx_ptl; vec3 kx_lp;
struct KH { float t; vec3 lp; vec3 ln; vec2 tuv; vec3 nori; float sheet; };

mat3 kx_rot(vec3 a) {
    float cx = cos(a.x), sx = sin(a.x), cy = cos(a.y), sy = sin(a.y), cz = cos(a.z), sz = sin(a.z);
    mat3 X = mat3(1.0, 0.0, 0.0, 0.0, cx, sx, 0.0, -sx, cx);
    mat3 Y = mat3(cy, 0.0, -sy, 0.0, 1.0, 0.0, sy, 0.0, cy);
    mat3 Z = mat3(cz, sz, 0.0, -sz, cz, 0.0, 0.0, 0.0, 1.0);
    return Z * Y * X;
}
float kx_hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
void kx_common_setup() {
    kx_t = aurea.time.x;
    kx_c = vec3(aurea_comp_px(aurea_uv_from_layer(vec2(0.5))), 0.0) + vec3(posX, posY, posZ);
    mat3 nb = mat3(1.0);
    if (aurea_layer_valid(centerNull)) {
        nb = mat3(aurea_layer_axis(centerNull, 0), aurea_layer_axis(centerNull, 1), aurea_layer_axis(centerNull, 2));
        kx_c = aurea_layer_position(centerNull) + nb * vec3(posX, posY, posZ);
    }
    kx_R = nb * kx_rot(vec3(rotX, rotY, rotZ) + radians(vec3(spinX, spinY, spinZ)) * kx_t);
    kx_Ri = transpose(kx_R);
    kx_k = max(vec3(scaleX, scaleY, scaleZ) * 0.01, vec3(0.01)) * max(objScale * 0.01, 0.001);
    kx_R0 = max(objRadius, 1.0);
    kx_ptl = aurea_layer_valid(lightLayer);
    kx_lp = kx_ptl ? aurea_layer_position(lightLayer) : vec3(0.0);
    kx_L = normalize(vec3(sin(keyAz) * cos(keyEl), -sin(keyEl), -cos(keyAz) * cos(keyEl)));
}
vec3 kx_nworld(vec3 n) { return normalize(kx_R * (n / kx_k)); }
// slab test; returns (t0, t1)
vec2 kx_box(vec3 lo, vec3 ld, vec3 bmin, vec3 bmax) {
    vec3 iv = 1.0 / (abs(ld) + 1e-12) * sign(ld + 1e-15);
    vec3 ta = (bmin - lo) * iv, tb = (bmax - lo) * iv;
    vec3 mn = min(ta, tb), mx = max(ta, tb);
    return vec2(max(max(max(mn.x, mn.y), mn.z), 0.0), min(min(mx.x, mx.y), mx.z));
}
vec3 vm_sundir() { return kx_L; }
vec3 vm_bg(vec2 o, float r) { return vm_env(normalize(vec3(o * 0.0015, 1.0)), r); }
"""


def marcher(name, gfun, valid, lips, steps_expr="kx_steps()"):
    """Sphere-tracing root finder for an implicit G (approximate distance with Lipschitz `lips`), accepting a sign
    change only where `valid(p)` holds; refines with bisection."""
    return f"""
bool {name}(vec3 lo, vec3 ld, float t0, float t1, out float th) {{
    float ll = length(ld);
    float t = t0;
    float g0 = {gfun}(lo + ld * t);
    float mins = (t1 - t0) / float({steps_expr} * 3);
    for (int i = 0; i < 600; ++i) {{
        if (i >= {steps_expr} * 3 || t >= t1) break;
        float st = max(abs(g0) / ({lips}) / ll, mins);
        float tn = min(t + st, t1);
        float g1 = {gfun}(lo + ld * tn);
        if ((g1 > 0.0) != (g0 > 0.0)) {{
            float a = t, b = tn, ga = g0;
            for (int k = 0; k < 10; ++k) {{
                float m = 0.5 * (a + b);
                float gm = {gfun}(lo + ld * m);
                if ((gm > 0.0) == (ga > 0.0)) {{ a = m; ga = gm; }} else b = m;
            }}
            float tm = 0.5 * (a + b);
            if ({valid}(lo + ld * tm)) {{ th = tm; return true; }}
        }}
        t = tn; g0 = g1;
    }}
    return false;
}}
"""


# ------------------------------------------------------------------ sphere
SPHERE = r"""
vec3 kx_n0, kx_t1, kx_t2, kx_P0, kx_C; float kx_cv, kx_r;
float kx_k1, kx_k2;          // rectangle unfold stages
int kx_style;
int kx_steps() { int q = int(quality + 0.5); return q == 0 ? 48 : (q == 1 ? 96 : 192); }
void kx_shape_setup() {
    kx_style = int(unfoldStyle + 0.5);
    float lo = unfoldLon, la = kx_style == 0 ? unfoldLat : 0.0;
    kx_n0 = vec3(cos(la) * sin(lo), -sin(la), -cos(la) * cos(lo));
    kx_t1 = vec3(cos(lo), 0.0, sin(lo));
    kx_t2 = cross(kx_n0, kx_t1);
    kx_P0 = kx_R0 * kx_n0;
    float u = unfold * 0.01;
    kx_R0 /= mix(1.0, 3.14159265, clamp(u, 0.0, 1.0) * sizeKeep * 0.01);
    if (kx_style == 1) {
        u = clamp(u, 0.0, 1.0);
        kx_k1 = min(2.0 * u, 1.0); kx_k2 = max(2.0 * u - 1.0, 0.0);
        kx_cv = (1.0 - kx_k2) / kx_R0;
        kx_n0 = vec3(sin(lo), 0.0, -cos(lo));
        kx_P0 = kx_R0 * kx_n0 * (1.0 - kx_k2 * recentre * 0.01);
    } else {
        kx_cv = (1.0 - u) / kx_R0;
        kx_P0 = kx_R0 * kx_n0 * (1.0 - u * recentre * 0.01);
    }
    if (abs(kx_cv) * kx_R0 < 1e-4) kx_cv = 0.0;
    kx_r = kx_cv != 0.0 ? 1.0 / abs(kx_cv) : 0.0;
    kx_C = kx_cv != 0.0 ? kx_P0 - kx_n0 / kx_cv : vec3(0.0);
}
vec3 kx_dirll(float lon, float lat) { return vec3(cos(lat) * sin(lon), -sin(lat), -cos(lat) * cos(lon)); }
vec2 kx_lluv(vec3 n) {   // original direction -> texture uv (equirect / mirror ball / planar)
    int mp = int(mapping + 0.5);
    float lon = atan(n.x, -n.z) - seamLon, lat = asin(clamp(-n.y, -1.0, 1.0));
    if (mp == 0) return vec2(fract(lon / 6.2831853 + 0.5), 0.5 - lat / 3.14159265);
    if (mp == 1) {   // azimuthal around the unfold centre: the layer as a disc (flat when fully peeled)
        vec3 q = vec3(dot(n, kx_t1), dot(n, kx_t2), dot(n, kx_n0));
        float th = acos(clamp(q.z, -1.0, 1.0)), ph = atan(q.y, q.x);
        vec2 d = vec2(cos(ph), -sin(ph)) * th / 3.14159265;
        return 0.5 + d * vec2(aurea.layer.y / aurea.layer.x, 1.0) * 0.5;
    }
    return vec2(0.5 + n.x * 0.5, 0.5 + n.y * 0.5);   // planar front projection
}
// ---- peel: analytic cap of constant curvature ----
bool kx_peel_test(vec3 p, out KH h) {
    vec3 d; float s, ph;
    if (kx_cv == 0.0) {
        vec3 v = p - kx_P0; d = kx_n0;
        vec2 q = vec2(dot(v, kx_t1), dot(v, kx_t2)); s = length(q); ph = atan(q.y, q.x);
    } else {
        d = (p - kx_C) * sign(kx_cv) / kx_r;
        s = acos(clamp(dot(d, kx_n0), -1.0, 1.0)) / abs(kx_cv);
        ph = atan(dot(d, kx_t2), dot(d, kx_t1));
    }
    if (s > 3.14159265 * kx_R0 * cover * 0.01) return false;
    float th0 = s / kx_R0;
    vec3 n = cos(th0) * kx_n0 + sin(th0) * (cos(ph) * kx_t1 + sin(ph) * kx_t2);
    h.lp = p; h.ln = d; h.nori = n; h.tuv = kx_lluv(n); h.sheet = 0.0;
    return true;
}
bool kx_peel(vec3 lo, vec3 ld, float tmin, out KH h) {
    if (kx_cv == 0.0) {
        float dn = dot(ld, kx_n0);
        if (abs(dn) < 1e-9) return false;
        float t = dot(kx_P0 - lo, kx_n0) / dn;
        if (t <= tmin) return false;
        if (!kx_peel_test(lo + ld * t, h)) return false;
        h.t = t; return true;
    }
    vec3 oc = lo - kx_C;
    float a = dot(ld, ld), b = dot(oc, ld), c = dot(oc, oc) - kx_r * kx_r;
    float disc = b * b - a * c;
    if (disc < 0.0) return false;
    float sq = sqrt(disc);
    float ta = (-b - sq) / a, tb = (-b + sq) / a;
    if (ta > tmin && kx_peel_test(lo + ld * ta, h)) { h.t = ta; return true; }
    if (tb > tmin && kx_peel_test(lo + ld * tb, h)) { h.t = tb; return true; }
    return false;
}
// ---- rectangle stage 1: meridians straighten (surface of revolution) ----
float kx_latof(float y) {   // invert y(lat) = -R mix(sin lat, lat, k1)
    float yy = -y / kx_R0;
    float lat = kx_k1 > 0.999 ? yy : asin(clamp(yy, -1.0, 1.0));
    for (int i = 0; i < 5; ++i) {
        float f = mix(sin(lat), lat, kx_k1) - yy;
        float df = mix(cos(lat), 1.0, kx_k1);
        lat -= f / max(df, 0.05);
        lat = clamp(lat, -1.5707963, 1.5707963);
    }
    return lat;
}
float kx_revG(vec3 p) {
    float lat = kx_latof(p.y);
    float ymax = kx_R0 * mix(1.0, 1.5707963, kx_k1);
    float rho = kx_R0 * mix(cos(lat), 1.0, kx_k1);
    float g = length(p.xz) - rho;
    return max(g, abs(p.y) - ymax);
}
bool kx_revOK(vec3 p) { return true; }
""" + marcher("kx_revm", "kx_revG", "kx_revOK", "2.5") + r"""
// ---- rectangle stage 2: the straight cylinder unrolls ----
float kx_rcG(vec3 p) {
    float g;
    if (kx_cv == 0.0) g = dot(p - kx_P0, kx_n0);
    else g = sign(kx_cv) * (length(p.xz - kx_C.xz) - kx_r);
    return g;
}
float kx_rcS(vec3 p) {   // signed arc from the unfold line
    vec3 t1 = vec3(-kx_n0.z, 0.0, kx_n0.x);
    if (kx_cv == 0.0) return dot(p - kx_P0, t1);
    vec2 d = (p.xz - kx_C.xz) * sign(kx_cv);
    return atan(dot(d, t1.xz), dot(d, kx_n0.xz)) / abs(kx_cv);
}
bool kx_rcOK(vec3 p) {
    return abs(p.y) <= kx_R0 * 1.5707963 && abs(kx_rcS(p)) <= 3.14159265 * kx_R0 * cover * 0.01;
}
""" + marcher("kx_rcm", "kx_rcG", "kx_rcOK", "1.0") + r"""
bool kx_trace_local(vec3 lo, vec3 ld, float tmin, out KH h) {
    h.t = -1.0; h.lp = vec3(0.0); h.ln = vec3(0.0, 0.0, -1.0); h.tuv = vec2(0.0); h.nori = vec3(0.0); h.sheet = 0.0;
    if (kx_style == 0) return kx_peel(lo, ld, tmin, h);
    float th;
    if (kx_k1 <= 0.0) return kx_peel(lo, ld, tmin, h);
    if (kx_k1 < 1.0) {
        float ym = kx_R0 * mix(1.0, 1.5707963, kx_k1) + 1.0;
        vec2 tt = kx_box(lo, ld, vec3(-kx_R0 - 1.0, -ym, -kx_R0 - 1.0), vec3(kx_R0 + 1.0, ym, kx_R0 + 1.0));
        tt.x = max(tt.x, tmin);
        if (tt.y <= tt.x || !kx_revm(lo, ld, tt.x, tt.y, th)) return false;
        vec3 p = lo + ld * th;
        float lat = kx_latof(p.y), lon = atan(p.x, -p.z);
        vec2 e = vec2(0.5, 0.0);
        vec3 n = normalize(vec3(kx_revG(p + e.xyy) - kx_revG(p - e.xyy), kx_revG(p + e.yxy) - kx_revG(p - e.yxy),
                                kx_revG(p + e.yyx) - kx_revG(p - e.yyx)));
        vec3 no = kx_dirll(lon, lat);
        h.t = th; h.lp = p; h.ln = n; h.nori = no; h.tuv = kx_lluv(no);
        return true;
    }
    float big = kx_cv == 0.0 ? 4.0 * kx_R0 : 2.0 * kx_r + 4.0 * kx_R0;
    vec2 tt = kx_box(lo, ld, vec3(-big), vec3(big));
    tt.x = max(tt.x, tmin);
    if (tt.y <= tt.x || !kx_rcm(lo, ld, tt.x, tt.y, th)) return false;
    vec3 p = lo + ld * th;
    float lon = unfoldLon + kx_rcS(p) / kx_R0, lat = -p.y / kx_R0;
    vec3 n = kx_cv == 0.0 ? kx_n0 : vec3(normalize((p.xz - kx_C.xz) * sign(kx_cv)), 0.0).xzy;
    if (kx_cv != 0.0) { vec2 q = normalize((p.xz - kx_C.xz) * sign(kx_cv)); n = vec3(q.x, 0.0, q.y); }
    vec3 no = kx_dirll(lon, lat);
    h.t = th; h.lp = p; h.ln = n; h.nori = no; h.tuv = kx_lluv(no);
    return true;
}
vec2 kx_facet(KH h, out vec3 fn, out vec2 fuv) {   // disco facets in latitude rows; returns (edge distance, cell id)
    vec3 n = h.nori;
    float lat = asin(clamp(-n.y, -1.0, 1.0)), lon = atan(n.x, -n.z);
    float rows = max(floor(facetRows + 0.5), 2.0);
    float fr = (lat / 3.14159265 + 0.5) * rows;
    float ri = clamp(floor(fr), 0.0, rows - 1.0);
    float latc = ((ri + 0.5) / rows - 0.5) * 3.14159265;
    float cols = max(3.0, floor(2.0 * rows * cos(latc) + 0.5));
    float fc = (lon / 6.2831853 + 0.5) * cols;
    float ci = floor(fc);
    float lonc = ((ci + 0.5) / cols - 0.5) * 6.2831853;
    float j = facetJitter * 0.01 * 0.12;
    vec2 rn = vec2(kx_hash(vec2(ri, ci)), kx_hash(vec2(ci + 7.0, ri + 3.0))) - 0.5;
    fn = kx_dirll(lonc + rn.x * j * 2.0, latc + rn.y * j);
    fuv = kx_lluv(kx_dirll(lonc, latc));
    vec2 g = vec2(fract(fc), fr - ri);
    float ed = min(min(g.x, 1.0 - g.x) * 6.2831853 * cos(lat) / cols, min(g.y, 1.0 - g.y) * 3.14159265 / rows);
    return vec2(ed * kx_R0, ri * 977.0 + ci);
}
"""

# ------------------------------------------------------------------ cylinder
CYLINDER = r"""
vec3 kx_n0, kx_t1, kx_P0, kx_C; float kx_cv, kx_r, kx_H;
int kx_steps() { int q = int(quality + 0.5); return q == 0 ? 48 : (q == 1 ? 96 : 192); }
void kx_shape_setup() {
    float a = unfoldAngle;
    kx_n0 = vec3(sin(a), 0.0, -cos(a));
    kx_t1 = vec3(cos(a), 0.0, sin(a));
    kx_P0 = kx_R0 * kx_n0 * (1.0 - unfold * 0.01 * recentre * 0.01);
    kx_H = max(cylHeight, 1.0);
    kx_cv = (1.0 - unfold * 0.01) / kx_R0;
    if (abs(kx_cv) * kx_R0 < 1e-4) kx_cv = 0.0;
    kx_r = kx_cv != 0.0 ? 1.0 / abs(kx_cv) : 0.0;
    kx_C = kx_cv != 0.0 ? kx_P0 - kx_n0 / kx_cv : vec3(0.0);
}
int kx_prof() { return int(profile + 0.5); }
float kx_delta(float y) {   // outward offset of the wall at height y
    float yn = y / kx_R0;
    float d = 0.0;
    int pf = kx_prof();
    if (pf == 1) d = kx_R0 * (sqrt(1.0 + flare * flare * 1e-4 * yn * yn) - 1.0);           // hyperboloid
    else if (pf == 2) d = -kx_R0 * taper * 0.01 * (y / kx_H + 0.5);                          // cone
    else if (pf == 3) d = kx_R0 * bulge * 0.01 * (1.0 - 4.0 * (y / kx_H) * (y / kx_H));      // barrel
    if (waveAmp != 0.0) d += waveAmp * sin(6.2831853 * (y / max(waveLen, 1.0) - waveSpeed * kx_t));
    return d;
}
float kx_lip() {
    int pf = kx_prof();
    float s = 0.0;
    if (pf == 1) s = flare * 0.01;
    else if (pf == 2) s = abs(taper) * 0.01 * kx_R0 / kx_H;
    else if (pf == 3) s = abs(bulge) * 0.01 * 4.0 * kx_R0 / kx_H;
    s += abs(waveAmp) * 6.2831853 / max(waveLen, 1.0);
    return sqrt(1.0 + s * s);
}
float kx_cylS(vec3 p) {
    if (kx_cv == 0.0) return dot(p - kx_P0, kx_t1);
    vec2 d = (p.xz - kx_C.xz) * sign(kx_cv);
    return atan(dot(d, kx_t1.xz), dot(d, kx_n0.xz)) / abs(kx_cv);
}
float kx_cylG(vec3 p) {
    float g = kx_cv == 0.0 ? dot(p - kx_P0, kx_n0) : sign(kx_cv) * (length(p.xz - kx_C.xz) - kx_r);
    return g - kx_delta(p.y);
}
bool kx_cylOK(vec3 p) {
    return abs(p.y) <= kx_H * 0.5 && abs(kx_cylS(p)) <= 3.14159265 * kx_R0 * cover * 0.01;
}
""" + marcher("kx_cylm", "kx_cylG", "kx_cylOK", "kx_lip()") + r"""
bool kx_trace_local(vec3 lo, vec3 ld, float tmin, out KH h) {
    h.t = -1.0; h.lp = vec3(0.0); h.ln = vec3(0.0, 0.0, -1.0); h.tuv = vec2(0.0); h.nori = vec3(0.0); h.sheet = 0.0;
    float ext = kx_R0 * (abs(flare) * 0.01 * kx_H / kx_R0 * 0.5 + abs(bulge) * 0.01 + 1.0) + abs(waveAmp) + 4.0;
    float big = kx_cv == 0.0 ? 3.14159265 * kx_R0 + ext : 2.0 * kx_r + ext + kx_R0;
    vec3 bc = kx_cv == 0.0 ? kx_P0 : vec3(kx_C.x, 0.0, kx_C.z);
    vec2 tt = kx_box(lo, ld, vec3(bc.x - big, -kx_H * 0.5 - 1.0, bc.z - big), vec3(bc.x + big, kx_H * 0.5 + 1.0, bc.z + big));
    tt.x = max(tt.x, tmin);
    float tw = 1e30, th;
    if (tt.y > tt.x && kx_cylm(lo, ld, tt.x, tt.y, th)) tw = th;
    // caps (only while the cylinder is closed)
    float tc = 1e30; vec3 cn = vec3(0.0);
    if (caps > 0.5 && unfold < 0.5 && abs(ld.y) > 1e-9) {
        for (int k = 0; k < 2; ++k) {
            float yc = k == 0 ? -kx_H * 0.5 : kx_H * 0.5;
            float t = (yc - lo.y) / ld.y;
            vec3 p = lo + ld * t;
            if (t > tmin && t < tc && length(p.xz) <= kx_R0 + kx_delta(yc)) { tc = t; cn = vec3(0.0, k == 0 ? -1.0 : 1.0, 0.0); }
        }
    }
    if (tw > 1e29 && tc > 1e29) return false;
    if (tc < tw) {
        vec3 p = lo + ld * tc;
        h.t = tc; h.lp = p; h.ln = cn; h.nori = cn; h.sheet = 1.0;
        float rr = kx_R0 + kx_delta(p.y);
        h.tuv = 0.5 + vec2(p.x, p.z * (cn.y < 0.0 ? -1.0 : 1.0)) / (2.0 * rr) * vec2(aurea.layer.y / aurea.layer.x, 1.0);
        return true;
    }
    vec3 p = lo + ld * tw;
    vec2 e = vec2(0.5, 0.0);
    vec3 n = normalize(vec3(kx_cylG(p + e.xyy) - kx_cylG(p - e.xyy), kx_cylG(p + e.yxy) - kx_cylG(p - e.yxy),
                            kx_cylG(p + e.yyx) - kx_cylG(p - e.yyx)));
    float s = kx_cylS(p);
    float ang = unfoldAngle + s / kx_R0;
    h.t = tw; h.lp = p; h.ln = n; h.nori = vec3(sin(ang), p.y / kx_R0, -cos(ang));
    h.tuv = vec2(fract((s / (6.2831853 * kx_R0)) + 0.5 - seamOffset * 0.01 + 1.0), p.y / kx_H + 0.5);
    return true;
}
vec2 kx_facet(KH h, out vec3 fn, out vec2 fuv) {
    float rows = max(floor(facetRows + 0.5), 1.0);
    float cols = max(floor(facetRows * 6.2831853 * kx_R0 / kx_H + 0.5), 3.0);
    vec2 g = h.tuv * vec2(cols, rows);
    vec2 ci = floor(g), f = fract(g);
    vec2 rn = vec2(kx_hash(ci), kx_hash(ci + 13.0)) - 0.5;
    float j = facetJitter * 0.01 * 0.25;
    vec2 cc = (ci + 0.5) / vec2(cols, rows);
    float ang = unfoldAngle + (cc.x - 0.5) * 6.2831853;
    fn = normalize(vec3(sin(ang), 0.0, -cos(ang)) + vec3(rn.x, rn.y, 0.0) * j);
    if (h.sheet > 0.5) fn = h.nori;
    fn = normalize(fn + (h.ln - normalize(vec3(h.nori.x, 0.0, h.nori.z))));
    fuv = cc;
    float ed = min(min(f.x, 1.0 - f.x) * 6.2831853 * kx_R0 / cols, min(f.y, 1.0 - f.y) * kx_H / rows);
    return vec2(ed, ci.y * 977.0 + ci.x);
}
"""

# ------------------------------------------------------------------ two-sheet hyperboloid
HYPER = r"""
float kx_a, kx_b, kx_rm, kx_kk;
int kx_steps() { int q = int(quality + 0.5); return q == 0 ? 48 : (q == 1 ? 96 : 192); }
void kx_shape_setup() {
    kx_a = max(hypApex, 0.0);
    kx_b = max(objRadius, 1.0);
    kx_rm = max(hypExtent, 1.0);
    kx_kk = 1.0 - unfold * 0.01;
}
float kx_hh(float rho) { return kx_kk * kx_a * (sqrt(1.0 + rho * rho / (kx_b * kx_b)) - 1.0) + kx_kk * hypCurve * 0.01 * rho * rho / kx_b; }
float kx_up(vec3 p) { return -p.y - kx_a - kx_hh(length(p.xz)); }    // upper sheet (toward -y)
float kx_dn(vec3 p) { return p.y - kx_a - kx_hh(length(p.xz)); }     // lower sheet (toward +y)
bool kx_inR(vec3 p) { return length(p.xz) <= kx_rm; }
float kx_lip() { float s = abs(kx_kk) * (kx_a / kx_b + 2.0 * abs(hypCurve) * 0.01 * kx_rm / kx_b); return sqrt(1.0 + s * s); }
""" + marcher("kx_upm", "kx_up", "kx_inR", "kx_lip()") + marcher("kx_dnm", "kx_dn", "kx_inR", "kx_lip()") + r"""
bool kx_trace_local(vec3 lo, vec3 ld, float tmin, out KH h) {
    h.t = -1.0; h.lp = vec3(0.0); h.ln = vec3(0.0, -1.0, 0.0); h.tuv = vec2(0.0); h.nori = vec3(0.0); h.sheet = 0.0;
    float hm = kx_a + abs(kx_hh(kx_rm)) + 2.0;
    int sh = int(sheets + 0.5);
    float tbest = 1e30; float which = 0.0; float th;
    if (sh != 2) {
        vec2 tt = kx_box(lo, ld, vec3(-kx_rm - 1.0, -hm - kx_a, -kx_rm - 1.0), vec3(kx_rm + 1.0, kx_a + hm, kx_rm + 1.0));
        tt.x = max(tt.x, tmin);
        if (tt.y > tt.x && kx_upm(lo, ld, tt.x, tt.y, th) && th < tbest) { tbest = th; which = 0.0; }
    }
    if (sh != 1) {
        vec2 tt = kx_box(lo, ld, vec3(-kx_rm - 1.0, -kx_a - hm, -kx_rm - 1.0), vec3(kx_rm + 1.0, hm + kx_a, kx_rm + 1.0));
        tt.x = max(tt.x, tmin);
        if (tt.y > tt.x && kx_dnm(lo, ld, tt.x, tt.y, th) && th < tbest) { tbest = th; which = 1.0; }
    }
    if (tbest > 1e29) return false;
    vec3 p = lo + ld * tbest;
    vec2 e = vec2(0.5, 0.0);
    vec3 n;
    if (which < 0.5) n = -normalize(vec3(kx_up(p + e.xyy) - kx_up(p - e.xyy), kx_up(p + e.yxy) - kx_up(p - e.yxy), kx_up(p + e.yyx) - kx_up(p - e.yyx)));
    else n = -normalize(vec3(kx_dn(p + e.xyy) - kx_dn(p - e.xyy), kx_dn(p + e.yxy) - kx_dn(p - e.yxy), kx_dn(p + e.yyx) - kx_dn(p - e.yyx)));
    h.t = tbest; h.lp = p; h.ln = n; h.nori = n; h.sheet = which;
    int mp = int(mapping + 0.5);
    vec2 q = vec2(p.x, which < 0.5 ? -p.z : p.z);
    if (mp == 0) h.tuv = 0.5 + q / (2.0 * kx_rm) * vec2(aurea.layer.y / aurea.layer.x, 1.0) * mapZoomH * 0.01;
    else {
        float rho = length(q);
        h.tuv = vec2(fract(atan(q.y, q.x) / 6.2831853 + 0.5 - seamOffset * 0.01 + 1.0), rho / kx_rm);
    }
    return true;
}
vec2 kx_facet(KH h, out vec3 fn, out vec2 fuv) {
    float n = max(floor(facetRows + 0.5), 2.0);
    vec2 g = h.lp.xz / (2.0 * kx_rm) * n;
    vec2 ci = floor(g), f = fract(g);
    vec2 rn = vec2(kx_hash(ci + h.sheet * 31.0), kx_hash(ci + 17.0)) - 0.5;
    fn = normalize(h.ln + vec3(rn.x, 0.0, rn.y) * facetJitter * 0.01 * 0.3);
    vec2 cc = (ci + 0.5) / n * 2.0 * kx_rm;
    vec2 q = vec2(cc.x, h.sheet < 0.5 ? -cc.y : cc.y);
    fuv = 0.5 + q / (2.0 * kx_rm) * vec2(aurea.layer.y / aurea.layer.x, 1.0) * mapZoomH * 0.01;
    float ed = min(min(f.x, 1.0 - f.x), min(f.y, 1.0 - f.y)) * 2.0 * kx_rm / n;
    return vec2(ed, ci.y * 977.0 + ci.x);
}
"""

# ------------------------------------------------------------------ shading / main (after the shape code)
SHADING = r"""
void kx_setup() { kx_common_setup(); kx_shape_setup(); }
bool kx_trace(vec3 ro, vec3 rd, float tmin, out KH h) {
    vec3 lo = kx_Ri * (ro - kx_c) / kx_k;
    vec3 ld = kx_Ri * rd / kx_k;
    return kx_trace_local(lo, ld, tmin, h);
}
vec2 kx_map(vec2 tuv) { return (tuv - 0.5) * vec2(repU, repV) + 0.5 + vec2(offU, offV) * 0.01 + vec2(scrollU, scrollV) * 0.01 * kx_t; }
vec4 kx_texlayer(vec2 tu, vec2 dx, vec2 dy, float sheet) {
    vec2 q = mapTile > 0.5 ? fract(tu) : tu;
    if (mapTile < 0.5 && (q.x < 0.0 || q.y < 0.0 || q.x > 1.0 || q.y > 1.0)) return vec4(0.0);
    if (flipU > 0.5) q.x = 1.0 - q.x;
    if (flipV > 0.5) q.y = 1.0 - q.y;
KX_SECOND
    vec2 a = aurea_uv_from_layer(q);
    vec2 ax = aurea_uv_from_layer(q + dx) - a, ay = aurea_uv_from_layer(q + dy) - a;
    return textureGrad(aurea_source, a, ax, ay);
}
float kx_alpha(KH h) {   // texture coverage at a hit (for shadows)
    vec4 c = kx_texlayer(kx_map(h.tuv), vec2(0.0), vec2(0.0), h.sheet);
    return alphaMode > 0.5 ? step(0.5, c.a) : c.a;
}
float kx_shadow(vec3 p, vec3 L, float dmax) {
    if (selfShadow < 0.5) return 1.0;
    vec3 b1 = normalize(cross(L, abs(L.y) < 0.9 ? vec3(0.0, 1.0, 0.0) : vec3(1.0, 0.0, 0.0)));
    vec3 b2 = cross(L, b1);
    int ns = shadowSoft > 0.0 ? 4 : 1;
    float r = tan(radians(shadowSoft * 0.2));
    float rot = kx_hash(gl_FragCoord.xy) * 6.2831853;
    float acc = 0.0;
    for (int i = 0; i < 4; ++i) {
        if (i >= ns) break;
        float a = rot + float(i) * 1.5707963;
        float rr = ns > 1 ? r * (0.35 + 0.65 * float(i & 1)) : 0.0;
        vec3 d = normalize(L + (b1 * cos(a) + b2 * sin(a)) * rr);
        KH hh;
        float o = 0.0;
        if (kx_trace(p, d, 0.0, hh) && hh.t < dmax) {
            o = kx_alpha(hh);
            if (o < 0.999) { KH h2; if (kx_trace(p + d * (hh.t + 0.5), d, 0.0, h2) && hh.t + h2.t < dmax) o = 1.0 - (1.0 - o) * (1.0 - kx_alpha(h2)); }
        }
        acc += o;
    }
    return 1.0 - acc / float(ns) * shadowDark * 0.01;
}
vec3 kx_lightdir(vec3 pw, out float dist) {
    if (kx_ptl) { vec3 v = kx_lp - pw; dist = length(v); return v / max(dist, 1e-3); }
    dist = 1e6; return kx_L;
}
// shade one hit; returns premultiplied colour
vec4 kx_shade(KH h, vec3 ro, vec3 rd, vec2 dx, vec2 dy) {
    vec3 pw = ro + rd * h.t;
    vec3 N = kx_nworld(h.ln);
    bool bk = dot(N, rd) > 0.0;
    if (bk) N = -N;
    int bm = int(backMode + 0.5);
    if (bk && bm == 3) return vec4(0.0);
    int st = int(surfStyle + 0.5);
    vec2 tu = kx_map(h.tuv);
    vec3 fn; vec2 fuv; vec2 fe = vec2(1e5, 0.0);
    bool grout = false;
    if (st > 0) {
        fe = kx_facet(h, fn, fuv);
        if (st == 1 || st == 2) {
            vec3 Nf = kx_nworld(fn);
            if (bk) Nf = -Nf;
            N = normalize(Nf);
        }
        if (st >= 2) tu = kx_map(fuv);
        grout = fe.x < groutWidth;
    }
    vec4 tx = kx_texlayer(tu, dx, dy, h.sheet);
    float al = alphaMode > 0.5 ? step(0.5, tx.a) : tx.a;
    vec3 alb = tx.a > 0.002 ? tx.rgb / tx.a : vec3(0.0);
    if (bk) {
        if (bm == 1) alb *= 0.35;
        else if (bm == 2) { alb = backColor.rgb; al = 1.0; }
    }
    VMat m;
    m.alb = alb; m.met = surfMetal * 0.01; m.rgh = surfRough * 0.01; m.cc = surfCoat * 0.01;
    m.em = alb * selfIllum * 0.01; m.tr = 0.0; m.ior = 1.5; m.ir = 0.0; m.rim = 0.0; m.toon = 0.0;
    if (st == 1) {   // disco ball: mirror tiles tinted by the layer
        m.alb = mix(discoTint.rgb, alb, facetTex * 0.01); m.met = 1.0; m.rgh = max(facetRough * 0.01, 0.02); m.cc = 0.0;
        m.em = alb * selfIllum * 0.01;
        al = mix(1.0, al, facetTex * 0.01);
    }
    if (grout) { m.alb = groutColor.rgb; m.met = 0.0; m.rgh = 0.85; m.cc = 0.0; m.em = vec3(0.0); al = max(al, 0.0); }
    if (al <= 0.001) return vec4(0.0);
    float dist;
    vec3 L = kx_lightdir(pw, dist);
    kx_L = L;
    float sh = dot(N, L) > 0.0 ? kx_shadow(pw + N * 0.8, L, dist) : 1.0;
    float ao = 1.0;
    if (aoAmt > 0.0 && bk) ao = 1.0 - aoAmt * 0.01 * 0.6;
    vec3 col = vm_shade(m, N, -rd, sh, ao, vec4(0.0));
    if (aurea_layer_valid(light2Layer)) {   // second light
        vec3 v = aurea_layer_position(light2Layer) - pw;
        float d2 = length(v); vec3 L2 = v / max(d2, 1e-3);
        float nl = max(dot(N, L2), 0.0);
        if (nl > 0.0) {
            float fall = l2Falloff > 0.0 ? 1.0 / (1.0 + pow(d2 / max(l2Falloff, 1.0), 2.0)) : 1.0;
            float s2 = kx_shadow(pw + N * 0.8, L2, d2);
            vec3 H = normalize(L2 - rd);
            float sp = pow(max(dot(N, H), 0.0), mix(8.0, 400.0, 1.0 - m.rgh)) * mix(0.04, 1.0, m.met) * 4.0;
            col += (m.alb * (1.0 - m.met) * nl + sp * nl * mix(vec3(1.0), m.alb, m.met)) * l2Color.rgb * l2Int * 0.01 * 2.2 * fall * s2;
        }
    }
    return vec4(col * exp2(exposure), 1.0) * clamp(al * texOpacity * 0.01, 0.0, 1.0);
}
float kx_focus() {
    if (int(focusMode + 0.5) == 1) return dot(kx_c - aurea_camera_position(), aurea_camera_forward());
    if (int(focusMode + 0.5) == 2 && aurea_layer_valid(focusNull))
        return dot(aurea_layer_position(focusNull) - aurea_camera_position(), aurea_camera_forward());
    return focusDist;
}
"""

RENDER = r"""
vec4 aurea_main(vec2 uv) {
    kx_setup();
    vec3 ro, rd;
    aurea_ray(uv, ro, rd);
    KH h;
    bool hit = kx_trace(ro, rd, 0.0, h);
    vec2 tu = hit ? kx_map(h.tuv) : vec2(0.0);
    vec2 dx = dFdx(tu), dy = dFdy(tu);
    dx.x -= floor(dx.x + 0.5); dy.x -= floor(dy.x + 0.5);
    if (mapTile > 0.5) { dx.y -= floor(dx.y + 0.5); dy.y -= floor(dy.y + 0.5); }
    dx = clamp(dx, vec2(-0.03), vec2(0.03)); dy = clamp(dy, vec2(-0.03), vec2(0.03));
    int om = int(outMode + 0.5);
    // floor
    vec4 floorc = vec4(0.0);
    int fm = int(floorMode + 0.5);
    float tf = 1e30;
    if (fm > 0 && rd.y > 1e-5) {
        float fy = kx_c.y + floorY;
        float q = (fy - ro.y) / rd.y;
        if (q > 0.0) tf = q;
    }
    vec4 obj = vec4(0.0);
    float tobj = hit ? h.t : 1e30;
    if (hit) {
        if (om == 1) { vec3 N = kx_nworld(h.ln); if (dot(N, rd) > 0.0) N = -N; return vec4(N * vec3(0.5, -0.5, -0.5) + 0.5, 1.0); }
        if (om == 2) { float v = 1.0 - clamp((h.t - depthNear) / max(depthFar - depthNear, 1.0), 0.0, 1.0); return vec4(vec3(v), 1.0); }
        if (om == 3) return vec4(fract(tu), 0.0, 1.0);
        obj = kx_shade(h, ro, rd, dx, dy);
        if (obj.a < 0.999) {   // second hit: the far wall seen through transparent texture
            KH h2;
            if (kx_trace(ro, rd, h.t + 0.5, h2)) {
                vec4 o2 = kx_shade(h2, ro, rd, dx, dy);
                obj += o2 * (1.0 - obj.a);
                if (o2.a > 0.0 && obj.a < 0.999) {
                    KH h3;
                    if (kx_trace(ro, rd, h2.t + 0.5, h3)) obj += kx_shade(h3, ro, rd, dx, dy) * (1.0 - obj.a);
                }
            }
        }
        if (om == 4) return vec4(obj.a);
    }
    if (fm > 0 && tf < 1e29 && obj.a < 0.999) {
        vec3 fp = ro + rd * tf;
        float dist;
        vec3 L = kx_lightdir(fp, dist);
        float ss = selfShadow;
        float s = 1.0;
        if (L.y < 0.0) {
            vec3 b1 = normalize(cross(L, vec3(1.0, 0.0, 0.0))), b2 = cross(L, b1);
            float r = tan(radians(max(shadowSoft, 2.0) * 0.2));
            float rot = kx_hash(gl_FragCoord.xy) * 6.2831853;
            float acc = 0.0;
            for (int i = 0; i < 4; ++i) {
                float a = rot + float(i) * 1.5707963;
                vec3 d = normalize(L + (b1 * cos(a) + b2 * sin(a)) * r * (0.35 + 0.65 * float(i & 1)));
                KH hh;
                if (kx_trace(fp, d, 0.0, hh) && hh.t < dist) {
                    float o = kx_alpha(hh);
                    if (o < 0.999) { KH h2; if (kx_trace(fp + d * (hh.t + 0.5), d, 0.0, h2) && hh.t + h2.t < dist) o = 1.0 - (1.0 - o) * (1.0 - kx_alpha(h2)); }
                    acc += o;
                }
            }
            s = acc * 0.25;
        }
        float fade = 1.0 - smoothstep(floorFade * 0.5, floorFade, length((fp - kx_c).xz));
        float dark = clamp(s * shadowOpacity * 0.01, 0.0, 1.0) * fade;
        if (fm == 1) floorc = vec4(0.0, 0.0, 0.0, dark);
        else {
            vec3 fc = floorColor.rgb * (vm_irr(vec3(0.0, -1.0, 0.0)) * 0.8 + keyColor.rgb * keyInt * 0.02 * max(-L.y, 0.0) * (1.0 - dark));
            floorc = vec4(fc * exp2(exposure), 1.0) * fade;
        }
        if (tf > tobj) floorc *= 1.0;   // the floor is behind the object: composited under it
    }
    return obj + floorc * (1.0 - obj.a);
}
"""

DEPTH = r"""
vec4 aurea_main(vec2 uv) {
    if (dofOn < 0.5) return vec4(0.0);
    kx_setup();
    vec3 ro, rd;
    aurea_ray(uv, ro, rd);
    KH h;
    float z = 1e5;
    if (kx_trace(ro, rd, 0.0, h)) z = h.t * dot(rd, aurea_camera_forward());
    else if (int(floorMode + 0.5) == 2 && rd.y > 1e-5) {
        float q = (kx_c.y + floorY - ro.y) / rd.y;
        if (q > 0.0) z = q * dot(rd, aurea_camera_forward());
    }
    float zf = kx_focus();
    float coc = dofBlur * abs(z - zf) / max(z, 1.0);
    return vec4(min(coc, dofMax), min(z, 60000.0), 0.0, 1.0);
}
"""

FINAL = PX + r"""
vec4 aurea_main(vec2 uv) {
    vec4 o = texture(kxR, uv);
    if (dofOn > 0.5) {
        float pxs = aurea.resolution.x / max(aurea.comp.x, 1.0);   // texels per comp px
        vec2 tx = 1.0 / aurea.resolution.xy;
        vec2 cz = texture(kxZ, uv).rg;
        float cc = cz.x;
        vec4 acc = o; float ws = 1.0;
        float rot = fract(sin(dot(gl_FragCoord.xy, vec2(12.9898, 78.233))) * 43758.5453) * 6.2831853;
        float R = dofMax;
        for (int i = 0; i < 96; ++i) {
            float f = (float(i) + 0.5) / 96.0;
            float r = sqrt(f) * R;
            float a = float(i) * 2.39996323 + rot;
            vec2 off = vec2(cos(a), sin(a)) * r * pxs * tx;
            vec2 sz = texture(kxZ, uv + off).rg;
            float cs = sz.y > cz.y + 2.0 ? min(sz.x, cc) : sz.x;     // a sample behind can't bleed over a sharp front
            float w = smoothstep(r - 1.5, r + 0.5, cs);
            acc += texture(kxR, uv + off) * w; ws += w;
        }
        o = acc / ws;
    }
    int cm = int(compMode + 0.5);
    vec4 s = texture(aurea_source, uv);
    if (cm == 1) return o + s * (1.0 - o.a);
    if (cm == 2) return s + o * (1.0 - s.a);
    return o;
}
"""


def graph(shape_code, second=""):
    g = G()
    env_ins = env_passes(g, PX)
    body = PX + MAT + PANO + SHADE.replace("vec3 vm_edir", COMMON + shape_code + "\nvec3 vm_edir", 1) \
        + SHADING.replace("KX_SECOND", second)
    g.add(body + RENDER, "kxR", 1.0, env_ins)
    g.add(body + DEPTH, "kxZ", 1.0, env_ins)
    return g.final(FINAL, ["kxR", "kxZ"])


def common_params(radius_label="Radius (px)", radius_default=360, rot=(-15, 25, 0)):
    p = [LY("centerNull", "Object Null (follow)", ("null",)),
         F("posX", "Position X Offset", 0, -20000, 20000), F("posY", "Position Y Offset", 0, -20000, 20000),
         F("posZ", "Position Z Offset", 0, -20000, 20000),
         A("rotX", "Rotation X", rot[0]), A("rotY", "Rotation Y", rot[1]), A("rotZ", "Rotation Z", rot[2]),
         F("spinX", "Spin X (deg/s)", 0, -720, 720), F("spinY", "Spin Y (deg/s)", 0, -720, 720),
         F("spinZ", "Spin Z (deg/s)", 0, -720, 720),
         F("objRadius", radius_label, radius_default, 1, 20000), F("objScale", "Scale (%)", 100, 1, 2000),
         F("scaleX", "Stretch X (%)", 100, 1, 1000), F("scaleY", "Stretch Y (%)", 100, 1, 1000),
         F("scaleZ", "Stretch Z (%)", 100, 1, 1000)]
    return p


def mapping_params(maps=None, default=0):
    p = []
    if maps:
        p.append(E("mapping", "Texture Mapping", maps, default))
    p += [F("repU", "Repeat U", 1, 0.05, 100), F("repV", "Repeat V", 1, 0.05, 100),
          F("offU", "Offset U (%)", 0, -1000, 1000), F("offV", "Offset V (%)", 0, -1000, 1000),
          F("scrollU", "Scroll U (%/s)", 0, -1000, 1000), F("scrollV", "Scroll V (%/s)", 0, -1000, 1000),
          B("mapTile", "Tile Texture", True), B("flipU", "Flip U", False), B("flipV", "Flip V", False),
          E("alphaMode", "Texture Transparency", ["Soft (see through)", "Cut Out"], 0),
          F("texOpacity", "Opacity (%)", 100, 0, 100)]
    return p


def tail_params(back=1, fill=25):
    p = [E("backMode", "Inside / Back Side", ["Texture", "Darkened Texture", "Solid Colour", "Hidden"], back),
         vis(C("backColor", "Back Side Colour", "#303030"), "backMode", 2),
         E("surfStyle", "Surface Style", ["Smooth", "Disco Ball (mirror facets)", "Mosaic Facets", "Pixel Mosaic (smooth)"], 0),
         F("facetRows", "Facet Rows", 24, 2, 200), F("facetJitter", "Facet Jitter (%)", 30, 0, 100),
         F("groutWidth", "Grout Width (px)", 1.5, 0, 50), C("groutColor", "Grout Colour", "#1A1A1A"),
         C("discoTint", "Mirror Tint", "#E8ECF2"), F("facetTex", "Mirror Takes Layer (%)", 35, 0, 100),
         F("facetRough", "Mirror Roughness (%)", 10, 0, 100),
         F("surfRough", "Roughness (%)", 40, 0, 100), F("surfMetal", "Metalness (%)", 0, 0, 100),
         F("surfCoat", "Clear Coat (%)", 25, 0, 100), F("selfIllum", "Self Illumination (%)", 0, 0, 400),
         F("roughAdj", "Roughness Scale (%)", 100, 0, 400), F("refrStrength", "Refraction Amount", 140, 0, 2000)]
    p += env_params(0)
    p += [LY("lightLayer", "Key Light Layer (follow)", ("light", "null")),
          A("keyAz", "Key Light Direction", -40, -360, 360), A("keyEl", "Key Light Height", 35, -90, 90),
          C("keyColor", "Key Light Colour", "#FFF4E6"), F("keyInt", "Key Light Intensity", 120, 0, 1000),
          C("fillColor", "Fill Light Colour", "#C8D8FF"), F("fillInt", "Fill Light Intensity", fill, 0, 1000),
          LY("light2Layer", "Second Light Layer", ("light", "null")),
          C("l2Color", "Second Light Colour", "#FFD2A0"), F("l2Int", "Second Light Intensity", 80, 0, 1000),
          F("l2Falloff", "Second Light Falloff (px)", 0, 0, 100000),
          B("selfShadow", "Self Shadows", True), F("shadowSoft", "Shadow Softness", 20, 0, 100),
          F("shadowDark", "Shadow Darkness (%)", 85, 0, 100), F("aoAmt", "Inside Occlusion (%)", 40, 0, 100),
          E("floorMode", "Floor", ["None", "Shadow Catcher", "Coloured Floor"], 0),
          F("floorY", "Floor Height Below Centre (px)", 420, -20000, 20000), C("floorColor", "Floor Colour", "#5A5A60"),
          F("floorFade", "Floor Fade Radius (px)", 1600, 10, 100000), F("shadowOpacity", "Floor Shadow Opacity (%)", 70, 0, 100)]
    p += [B("dofOn", "Depth of Field", False)]
    p += visall([E("focusMode", "Focus On", ["Distance", "Object Centre", "Focus Null"], 1),
                 LY("focusNull", "Focus Null", ("null",)), F("focusDist", "Focus Distance (px)", 1800, 1, 100000),
                 F("dofBlur", "Blur At Infinity (px)", 40, 0, 400), F("dofMax", "Maximum Blur (px)", 40, 1, 120)],
                "dofOn", True)
    p += [E("quality", "Quality", ["Draft", "Good", "Best"], 1), F("exposure", "Exposure (stops)", 0, -8, 8),
          E("outMode", "Output", ["Shaded", "Normals", "Depth", "Texture UV", "Matte"], 0),
          vis(F("depthNear", "Depth Near (px)", 1000, 0, 100000), "outMode", 2),
          vis(F("depthFar", "Depth Far (px)", 4000, 1, 100000), "outMode", 2),
          E("compMode", "Composite", ["3D Only", "Over Original Layer", "Behind Original Layer"], 0)]
    return p


# ------------------------------------------------------------------ plugins
def power_sphere():
    p = common_params("Radius (px)", 360, (-12, 20, 0))
    p += [E("unfoldStyle", "Unfold Style", ["Peel (constant curvature)", "To Rectangle (equirectangular)"], 0),
          F("unfold", "Unfold (%)", 0, 0, 200), A("unfoldLon", "Unfold Centre Longitude", 0),
          vis(A("unfoldLat", "Unfold Centre Latitude", 0, -90, 90), "unfoldStyle", 0),
          F("cover", "Coverage (%)", 100, 0, 100), F("sizeKeep", "Keep Size While Unfolding (%)", 0, 0, 100),
          F("recentre", "Keep Centre While Unfolding (%)", 100, 0, 100),
          A("seamLon", "Texture Longitude Offset", 0)]
    p += mapping_params(["Equirectangular", "Disc (around unfold centre)", "Planar Front"], 0)
    p += tail_params()
    presets = [
        {"name": "Textured Globe", "set": {}},
        {"name": "Spinning Planet", "set": {"spinY": 20, "surfCoat": 10, "surfRough": 60, "keyInt": 160, "fillInt": 8,
                                            "envBright": 40}},
        {"name": "Peel Open To Disc", "set": {"mapping": 1, "unfold": 100, "rotX": -5, "rotY": 10, "sizeKeep": 100}},
        {"name": "Half Peeled", "set": {"unfold": 55, "rotY": 40}},
        {"name": "Inside Out Bowl", "set": {"unfold": 160, "rotX": -35, "backMode": 0}},
        {"name": "Unroll To Equirect", "set": {"unfoldStyle": 1, "unfold": 100, "rotX": 0, "rotY": 0, "objRadius": 300}},
        {"name": "Halfway To Cylinder", "set": {"unfoldStyle": 1, "unfold": 50, "rotY": 30}},
        {"name": "Disco Ball", "set": {"surfStyle": 1, "facetRows": 20, "envType": 0, "keyInt": 300, "spinY": 25,
                                       "rotX": -10, "facetRough": 14, "facetTex": 15}},
        {"name": "Mosaic Sphere", "set": {"surfStyle": 2, "facetRows": 28, "surfRough": 30}},
        {"name": "Chrome Ball", "set": {"surfMetal": 100, "surfRough": 8, "envType": 2}},
        {"name": "Open Hemisphere", "set": {"cover": 50, "unfoldLon": 0, "backMode": 2, "rotY": 140, "rotX": -30}},
        {"name": "Egg Shape", "set": {"scaleY": 130, "scaleX": 90, "scaleZ": 90}},
        {"name": "On The Floor", "set": {"floorMode": 1, "floorY": 360, "keyEl": 55, "shadowSoft": 40}},
        {"name": "Shallow Focus", "set": {"dofOn": True, "dofBlur": 220, "spinY": 15, "rotX": -30, "objRadius": 480}},
    ]
    return fx("power-sphere", "KX Power Sphere", "Power Sphere", "3D",
              "The layer wrapped on a sphere in the comp camera: exact ray traced sphere with ellipsoid stretch, a"
              " constant-curvature peel unfold to a flat disc and on to an inside-out bowl, or an unroll to the flat"
              " equirectangular sheet, partial coverage, equirectangular / disc / planar mapping with repeat, offset,"
              " scroll and flips, transparent textures showing the far wall, disco ball and mosaic facets, image based"
              " light, key and second light layers, soft self shadows through transparency, a shadow catching floor"
              " and depth of field.", p, graph(SPHERE), kind="shader3d", presets=presets)


def power_cylinder():
    p = common_params("Radius (px)", 300, (-15, 25, 0))
    p += [F("cylHeight", "Height (px)", 700, 1, 40000),
          E("profile", "Profile", ["Cylinder", "Hyperboloid", "Cone", "Barrel"], 0),
          vis(F("flare", "Hyperboloid Flare (%)", 120, 0, 1000), "profile", 1),
          vis(F("taper", "Cone Taper (%)", 60, -100, 100), "profile", 2),
          vis(F("bulge", "Barrel Bulge (%)", 25, -90, 200), "profile", 3),
          F("waveAmp", "Ripple Depth (px)", 0, -400, 400), F("waveLen", "Ripple Length (px)", 200, 2, 20000),
          F("waveSpeed", "Ripple Speed (cycles/s)", 0, -20, 20),
          F("unfold", "Unfold (%)", 0, 0, 200), A("unfoldAngle", "Unfold Centre Angle", 0),
          F("cover", "Coverage (%)", 100, 0, 100), F("seamOffset", "Texture Seam Offset (%)", 0, -100, 100),
          F("recentre", "Keep Centre While Unfolding (%)", 100, 0, 100), B("caps", "End Caps", False)]
    p += mapping_params()
    p += tail_params()
    presets = [
        {"name": "Label Wrap", "set": {}},
        {"name": "Hyperboloid Tower", "set": {"profile": 1, "flare": 85, "cylHeight": 760, "objRadius": 150,
                                              "spinY": 20, "rotX": -20, "backMode": 0}},
        {"name": "Unroll Flat", "set": {"unfold": 100, "rotX": 0, "rotY": 0}},
        {"name": "Half Unrolled", "set": {"unfold": 50, "rotY": 35}},
        {"name": "Curl Backward", "set": {"unfold": 150, "rotY": 20, "rotX": -10}},
        {"name": "Ribbon Tube", "set": {"cylHeight": 240, "objRadius": 420, "repU": 3, "spinY": 30, "rotX": -30,
                                        "backMode": 0}},
        {"name": "Cone Lamp", "set": {"profile": 2, "taper": 70, "caps": True, "selfIllum": 60}},
        {"name": "Barrel", "set": {"profile": 3, "bulge": 30, "caps": True}},
        {"name": "Rippling Column", "set": {"waveAmp": 25, "waveLen": 180, "waveSpeed": 0.5, "spinY": 15}},
        {"name": "Mirror Tiles Column", "set": {"surfStyle": 1, "facetRows": 14, "envType": 0, "spinY": 20,
                                                "keyInt": 300, "facetRough": 14, "facetTex": 15}},
        {"name": "Open Half Pipe", "set": {"cover": 50, "backMode": 0, "rotY": 70, "rotX": -30}},
        {"name": "Spinning Film Strip", "set": {"cylHeight": 300, "repU": 4, "spinY": 40, "alphaMode": 1}},
        {"name": "On The Floor", "set": {"floorMode": 1, "floorY": 380, "keyEl": 55}},
        {"name": "Shallow Focus", "set": {"dofOn": True, "dofBlur": 200, "rotX": -35, "cylHeight": 1400}},
    ]
    return fx("power-cylinder", "KX Power Cylinder", "Power Cylinder", "3D",
              "The layer wrapped on a cylinder in the comp camera: hyperboloid, cone and barrel profiles, ripples, a"
              " constant-curvature unroll to a flat sheet and on to a backward curl, partial coverage, end caps,"
              " repeat / offset / scroll / flip mapping, transparent textures showing the inner wall, mirror facets"
              " and mosaics, image based light, key and second light layers, soft self shadows through transparency,"
              " a shadow catching floor and depth of field.", p, graph(CYLINDER), kind="shader3d", presets=presets)


SECOND = r"""    if (sheet > 0.5 && lowerLayer_connected) {
        vec2 qa = q;
        return textureGrad(lowerLayer, qa, dx, dy);
    }"""


def power_hyperboloid():
    p = common_params("Opening Width (px)", 110, (-20, 20, 0))
    p += [F("hypApex", "Apex Distance (px)", 80, 0, 10000), F("hypExtent", "Extent Radius (px)", 340, 1, 40000),
          F("hypCurve", "Extra Curvature (%)", 0, -200, 200),
          E("sheets", "Sheets", ["Both", "Upper Only", "Lower Only"], 0),
          F("unfold", "Unfold (%)", 0, 0, 200), LI("lowerLayer", "Lower Sheet Layer"),
          F("mapZoomH", "Planar Map Size (%)", 100, 1, 1000), F("seamOffset", "Polar Seam Offset (%)", 0, -100, 100)]
    p += mapping_params(["Planar (top view)", "Polar (angle, radius)"], 0)
    p += tail_params(0, 55)
    presets = [
        {"name": "Two Sheets", "set": {}},
        {"name": "Flattened Planes", "set": {"unfold": 100}},
        {"name": "Inverted Sheets", "set": {"unfold": 180, "rotX": -25, "hypApex": 140}},
        {"name": "Sharp Horn", "set": {"objRadius": 45, "hypApex": 70, "hypExtent": 220}},
        {"name": "Wide Bowl", "set": {"objRadius": 300, "hypApex": 60, "hypExtent": 420, "sheets": 2, "rotX": -40,
                                     "hypCurve": 30}},
        {"name": "Polar Rings", "set": {"mapping": 1, "repU": 3, "spinY": 30}},
        {"name": "Hourglass Mirror", "set": {"surfMetal": 100, "surfRough": 10, "envType": 2, "rotX": -10}},
        {"name": "Disco Sheets", "set": {"surfStyle": 1, "facetRows": 24, "envType": 0, "keyInt": 300, "facetTex": 15}},
        {"name": "Spinning Funnel", "set": {"sheets": 1, "spinY": 45, "rotX": -60, "mapping": 1}},
        {"name": "Shallow Focus", "set": {"dofOn": True, "dofBlur": 200, "rotX": -60}},
    ]
    return fx("power-hyperboloid", "KX Power Hyperboloid", "Power Hyperboloid", "3D",
              "The layer on the two sheets of a hyperboloid in the comp camera: apex distance, opening width, extent"
              " and extra curvature, either or both sheets, an unfold that flattens the sheets to parallel planes and"
              " beyond, planar or polar mapping with a separate layer for the lower sheet, mirror facets, image based"
              " light, key and second light layers, soft self shadows, a shadow catching floor and depth of field.",
              p, graph(HYPER, SECOND), kind="shader3d", presets=presets)


EFFECTS += [power_sphere(), power_cylinder(), power_hyperboloid()]
