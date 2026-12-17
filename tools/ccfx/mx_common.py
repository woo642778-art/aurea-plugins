"""Shared code for the MX suite (independent counterparts of Mettle tools for AUREA).

Sphere engine used by every Mantra counterpart:
  * formats: 360 mono (equirectangular), 360 stereo over / under and side by side (each eye processed on its own
    half), and flat (rectilinear, with a field of view) so the same effect works on ordinary footage;
  * every output pixel becomes a direction on the unit sphere; the effect maps it to a source direction
    (mx_map) or shades it (mx_shade, for reflective objects and overlays); a global source orientation rotates the
    environment;
  * sampling wraps the 360 seam exactly (the two border columns are blended across the seam, the poles clamp),
    supersamples each pixel with an R2 low-discrepancy pattern (1 to 16 taps) and reads a 3-level prefiltered
    pyramid chosen from the measured footprint of the mapping, so strong minification (little planets, droste
    spirals, tilings) does not alias;
  * complex arithmetic, stereographic projection around any centre and Mobius transforms on the Riemann sphere.
"""
from lib import F, I, A, E, vis
from px_common import PX, fx, G  # noqa: F401  (re-exported)

FORMATS = ["360 Mono (Equirectangular)", "360 Stereo Over / Under", "360 Stereo Side by Side", "Flat (Rectilinear)"]
QUALITY = ["Draft (1 sample)", "Good (4 samples)", "Best (9 samples)", "Ultra (16 samples)"]


def sphere_params(flat_default=False, out_format=False):
    """Format, quality and source orientation controls shared by every Mantra counterpart."""
    p = [E("mxFormat", "Input Format", FORMATS, 3 if flat_default else 0),
         vis(F("flatFov", "Flat Field of View (deg)", 90, 10, 170), "mxFormat", 3),
         vis(E("edgeMode", "Flat Edges", ["Transparent", "Clamp", "Mirror", "Tile"], 0), "mxFormat", 3)]
    if out_format:
        if out_format != "force":
            p.append(E("outFormat", "Output", ["Same As Input", "Flat (Rectilinear)"], 0))
        p += [F("viewFov", "View Field of View (deg)", 90, 5, 179), A("viewYaw", "View Yaw", 0),
              A("viewPitch", "View Pitch", 0), A("viewRoll", "View Roll", 0)]
    p += [A("srcYaw", "Source Yaw", 0), A("srcPitch", "Source Pitch", 0), A("srcRoll", "Source Roll", 0),
          E("quality", "Quality", QUALITY, 1),
          F("sharpness", "Sharpness", 0, -1, 1),
          F("mixOrig", "Blend With Original", 0, 0, 100)]
    return p


MX = PX + r"""
// ---- MX sphere engine ----
const float MX_PI = 3.14159265359, MX_TAU = 6.28318530718;
float mx_lod = 0.0;
int mx_eye_index = 0;
int mx_em_override = -1;                 // >= 0: edge mode forced for wrapped environment lookups

int mx_fmt() { return int(mxFormat + 0.5); }
#if defined(MX_FORCE_FLAT)
int mx_ofmt() { return 3; }
#elif defined(MX_OUT_FORMAT)
int mx_ofmt() { return int(outFormat + 0.5) == 1 ? 3 : mx_fmt(); }
#else
int mx_ofmt() { return mx_fmt(); }
#endif
vec2 mx_cells(int f) { return f == 1 ? vec2(1.0, 2.0) : (f == 2 ? vec2(2.0, 1.0) : vec2(1.0)); }
vec2 mx_eyepx(int f) { return aurea.layer.xy / mx_cells(f); }
// layer uv -> eye-local uv and eye index
vec2 mx_eye(vec2 l, int f, out int eye) {
    vec2 c = mx_cells(f);
    vec2 g = l * c;
    vec2 ci = min(floor(g), c - 1.0);
    eye = int(ci.x + ci.y);
    return g - ci;
}
vec2 mx_uneye(vec2 e, int f, int eye) {
    vec2 c = mx_cells(f);
    vec2 ci = f == 1 ? vec2(0.0, float(eye)) : (f == 2 ? vec2(float(eye), 0.0) : vec2(0.0));
    return (e + ci) / c;
}
mat3 mx_rot(float y, float p, float r) {          // yaw (around +y), pitch (around +x), roll (around +z)
    float cy = cos(y), sy = sin(y), cp = cos(p), sp = sin(p), cr = cos(r), sr = sin(r);
    mat3 Y = mat3(cy, 0.0, -sy, 0.0, 1.0, 0.0, sy, 0.0, cy);
    mat3 P = mat3(1.0, 0.0, 0.0, 0.0, cp, sp, 0.0, -sp, cp);
    mat3 R = mat3(cr, sr, 0.0, -sr, cr, 0.0, 0.0, 0.0, 1.0);
    return Y * P * R;
}
vec3 mx_lonlat(float lon, float lat) { return vec3(cos(lat) * sin(lon), sin(lat), cos(lat) * cos(lon)); }
// orthonormal frame whose +z is the direction (lon, lat), +y as close to world up as possible
mat3 mx_frame(float lon, float lat, float roll) { return mx_rot(lon, -lat, roll); }
float mx_flat_t(int f) { return tan(radians(clamp(flatFov, 1.0, 179.0)) * 0.5); }
#if defined(MX_FORCE_FLAT) || defined(MX_OUT_FORMAT)
// output camera of a flat output made from a 360 input
float mx_out_t() { return mx_fmt() == 3 ? mx_flat_t(3) : tan(radians(clamp(viewFov, 1.0, 179.0)) * 0.5); }
vec3 mx_view(vec3 d) { return mx_fmt() == 3 ? d : mx_rot(viewYaw, -viewPitch, viewRoll) * d; }
#else
float mx_out_t() { return mx_flat_t(3); }
vec3 mx_view(vec3 d) { return d; }
#endif
// output eye uv -> direction (y up, +z forward at the centre of the frame)
vec3 mx_dir(vec2 e, int f) {
    if (f == 3) {
        float t = mx_out_t();
        vec2 ep = mx_eyepx(f);
        return normalize(vec3((e.x - 0.5) * 2.0 * t, (0.5 - e.y) * 2.0 * t * ep.y / ep.x, 1.0));
    }
    float lon = (e.x - 0.5) * MX_TAU, lat = (0.5 - e.y) * MX_PI;
    return mx_lonlat(lon, lat);
}
// direction -> eye uv; ok = false behind a flat camera
vec2 mx_uv(vec3 d, int f, out bool ok) {
    ok = true;
    if (f == 3) {
        if (d.z <= 1e-4) { ok = false; return vec2(0.5); }
        float t = mx_flat_t(f);
        vec2 ep = mx_eyepx(f);
        return vec2(d.x / d.z / (2.0 * t) + 0.5, 0.5 - d.y / d.z / (2.0 * t) * ep.x / ep.y);
    }
    float lon = atan(d.x, d.z), lat = asin(clamp(d.y, -1.0, 1.0));
    return vec2(lon / MX_TAU + 0.5, 0.5 - lat / MX_PI);
}
// source pixels per radian at the centre of the frame (used for the sampling footprint)
float mx_pxrad(int f) {
    vec2 ep = mx_eyepx(f);
    return f == 3 ? ep.x / (2.0 * mx_flat_t(f)) : ep.x / MX_TAU;
}
float mx_ang(vec3 a, vec3 b) { return 2.0 * asin(clamp(length(a - b) * 0.5, 0.0, 1.0)); }

// ---- complex numbers and the Riemann sphere ----
vec2 cmul(vec2 a, vec2 b) { return vec2(a.x * b.x - a.y * b.y, a.x * b.y + a.y * b.x); }
vec2 cdiv(vec2 a, vec2 b) { float d = max(dot(b, b), 1e-30); return vec2(a.x * b.x + a.y * b.y, a.y * b.x - a.x * b.y) / d; }
vec2 cconj(vec2 a) { return vec2(a.x, -a.y); }
vec2 cexp(vec2 a) { return exp(a.x) * vec2(cos(a.y), sin(a.y)); }
vec2 clog(vec2 a) { return vec2(log(max(length(a), 1e-30)), atan(a.y, a.x)); }
vec2 cpolar(float r, float t) { return r * vec2(cos(t), sin(t)); }
// stereographic projection of a local direction (centre +z -> 0, opposite -z -> infinity)
vec2 mx_stereo(vec3 d) { return d.xy / max(1.0 + d.z, 1e-6); }
vec3 mx_unstereo(vec2 w) { float r2 = dot(w, w); return vec3(2.0 * w, 1.0 - r2) / (1.0 + r2); }
vec2 mx_mobius(vec2 z, vec2 a, vec2 b, vec2 c, vec2 d) { return cdiv(cmul(a, z) + b, cmul(c, z) + d); }

// ---- sampling ----
vec4 mx_lvl(int lv, vec2 ruv) {
    if (lv == 0) return texture(aurea_source, ruv);
#ifdef MX_PYRAMID
    if (lv == 1) return texture(mxl1, ruv);
    return texture(mxl2, ruv);
#else
    return texture(aurea_source, ruv);
#endif
}
// one level, eye uv e (any value: wrapped for 360, edge mode for flat)
vec4 mx_fetch(vec2 e, int lv) {
    int f = mx_fmt();
    vec2 ep = mx_eyepx(f) / exp2(float(lv));
    vec2 h = 0.5 / ep;
    int eye = mx_eye_index;
    if (f == 3) {
        int em = mx_em_override >= 0 ? mx_em_override : int(edgeMode + 0.5);
        if (em == 0) {
            vec2 ins = min(e, 1.0 - e) * ep;
            float cov = clamp(min(ins.x, ins.y) + 0.5, 0.0, 1.0);
            if (cov <= 0.0) return vec4(0.0);
            return mx_lvl(lv, aurea_uv_from_layer(mx_uneye(clamp(e, h, 1.0 - h), f, eye))) * cov;
        }
        if (em == 2) e = 1.0 - abs(mod(e, 2.0) - 1.0);
        else if (em == 3) e = fract(e);
        return mx_lvl(lv, aurea_uv_from_layer(mx_uneye(clamp(e, h, 1.0 - h), f, eye)));
    }
    float x = fract(e.x);
    float y = clamp(e.y, h.y, 1.0 - h.y);
    if (x >= h.x && x <= 1.0 - h.x) return mx_lvl(lv, aurea_uv_from_layer(mx_uneye(vec2(x, y), f, eye)));
    float g = x < 0.5 ? (x + h.x) / (2.0 * h.x) : (x - (1.0 - h.x)) / (2.0 * h.x);   // position inside the seam gap
    vec4 a = mx_lvl(lv, aurea_uv_from_layer(mx_uneye(vec2(1.0 - h.x, y), f, eye)));
    vec4 b = mx_lvl(lv, aurea_uv_from_layer(mx_uneye(vec2(h.x, y), f, eye)));
    return mix(a, b, g);
}
vec4 mx_sample_uv(vec2 e, float lod) {
#ifdef MX_PYRAMID
    float l = clamp(lod, 0.0, 2.0);
    int l0 = int(floor(l));
    float t = l - float(l0);
    vec4 c = mx_fetch(e, l0);
    if (t > 0.01 && l0 < 2) c = mix(c, mx_fetch(e, l0 + 1), t);
    return c;
#else
    return mx_fetch(e, 0);
#endif
}
mat3 mx_srcrot() { return mx_rot(srcYaw, srcPitch, srcRoll); }
// environment colour in a world direction (the source sphere, rotated by the source orientation)
vec4 mx_envl(vec3 d, float lod) {
    bool ok;
    vec2 e = mx_uv(transpose(mx_srcrot()) * normalize(d), mx_fmt(), ok);
    if (!ok) {
        if (int(edgeMode + 0.5) == 0) return vec4(0.0);
        e = mx_uv(transpose(mx_srcrot()) * normalize(d * vec3(1.0, 1.0, -1.0)), mx_fmt(), ok);
    }
    return mx_sample_uv(e, lod);
}
vec4 mx_env(vec3 d) { return mx_envl(d, mx_lod); }
// wrapped environment for reflections and refractions: a flat input is mirrored around its edges and in front of
// the camera so that objects never reflect empty space (360 inputs are unaffected)
vec4 mx_envw(vec3 d, float lod) {
    if (mx_fmt() != 3) return mx_envl(d, lod);
    vec3 l = transpose(mx_srcrot()) * normalize(d);
    l.z = abs(l.z);
    float t = mx_flat_t(3);
    vec2 ep = mx_eyepx(3);
    // directions far outside the frame are pulled back so the mirrored tiling stays within a few copies
    vec2 p = l.xy / max(l.z, 0.05);
    vec2 lim = vec2(t, t * ep.y / ep.x) * 3.0;
    p = p / max(vec2(1.0), abs(p) / lim);
    mx_em_override = 2;
    vec4 c = mx_envl(mx_srcrot() * normalize(vec3(p, 1.0)), lod + clamp((length(p) / t - 1.0) * 0.5, 0.0, 1.5));
    mx_em_override = -1;
    return c;
}
// stereographic radius that the frame reaches: 1 (90 degrees) on a 360 input, the half frame height on a flat one
float mx_fit() {
    if (mx_fmt() != 3) return 1.0;
    vec2 ep = mx_eyepx(3);
    return tan(atan(mx_flat_t(3) * ep.y / ep.x) * 0.5);
}
"""

# Prefilter pyramid: 3x3 tent at half and quarter resolution, wrapping the 360 seam inside each eye.
MX_LEVEL = MX + r"""
vec4 aurea_main(vec2 uv) {
    vec2 l = aurea_layer_uv(uv);
    int f = mx_fmt();
    int eye;
    vec2 e = mx_eye(clamp(l, 0.0, 1.0), f, eye);
    vec2 st = 1.0 / (mx_eyepx(f) * MX_SCALE_IN);
    vec4 acc = vec4(0.0);
    float wsum = 0.0;
    for (int j = -1; j <= 1; ++j) for (int i = -1; i <= 1; ++i) {
        float w = (i == 0 ? 2.0 : 1.0) * (j == 0 ? 2.0 : 1.0);
        vec2 q = e + vec2(float(i), float(j)) * st;
        if (f != 3) { q.x = fract(q.x); q.y = clamp(q.y, 0.5 * st.y, 1.0 - 0.5 * st.y); }
        else q = clamp(q, 0.5 * st, 1.0 - 0.5 * st);
        acc += texture(MX_IN, aurea_uv_from_layer(mx_uneye(q, f, eye))) * w;
        wsum += w;
    }
    return acc / wsum;
}
"""

# Per pixel driver. The effect defines vec3 mx_map(vec3 d) (output direction -> source direction) and, unless it
# defines MX_CUSTOM_SHADE, gets mx_shade(d) = environment at mx_map(d).
MX_MAIN = r"""
#ifndef MX_CUSTOM_SHADE
vec4 mx_shade(vec3 d) { return mx_env(mx_map(d)); }
#endif
vec2 mx_r2(int i, int n) {                   // R2 low-discrepancy offsets inside the pixel
    if (n == 1) return vec2(0.0);
    float fi = float(i) + 0.5;
    return fract(vec2(0.5 + fi * 0.7548776662, 0.5 + fi * 0.5698402910)) - 0.5;
}
#ifndef MX_CUSTOM_DIR
vec3 mx_odir(vec2 e, int fo) { return fo == 3 ? mx_view(mx_dir(e, fo)) : mx_dir(e, fo); }
#endif
vec4 mx_shade_any(vec3 d) { return dot(d, d) < 0.25 ? vec4(0.0) : mx_shade(d); }
vec3 mx_safe(vec3 d) { return dot(d, d) < 0.25 ? vec3(0.0, 0.0, 1.0) : d; }
vec4 aurea_main(vec2 uv) {
    vec4 orig = texture(aurea_source, uv);
    vec2 l = aurea_layer_uv(uv);
    if (l.x < 0.0 || l.y < 0.0 || l.x > 1.0 || l.y > 1.0) return vec4(0.0);
    int fo = mx_ofmt();
    int eye;
    vec2 e = mx_eye(l, fo, eye);
    vec2 ps = 1.0 / mx_eyepx(fo);
    mx_eye_index = eye;
    vec3 m0 = mx_srcrot() * mx_map(mx_safe(mx_odir(e, fo)));
    vec3 m1 = mx_srcrot() * mx_map(mx_safe(mx_odir(e + vec2(ps.x, 0.0), fo)));
    vec3 m2 = mx_srcrot() * mx_map(mx_safe(mx_odir(e + vec2(0.0, ps.y), fo)));
    int q = int(quality + 0.5);
    int n = q == 0 ? 1 : (q == 1 ? 4 : (q == 2 ? 9 : 16));
    float fp = max(mx_ang(m0, m1), mx_ang(m0, m2)) * mx_pxrad(mx_fmt());
    mx_lod = clamp(log2(max(fp / sqrt(float(n)), 1.0)) - sharpness, 0.0, 2.0);
    vec4 acc = vec4(0.0);
    for (int i = 0; i < 16; ++i) {
        if (i >= n) break;
        acc += mx_shade_any(mx_odir(e + mx_r2(i, n) * ps, fo));
    }
    acc /= float(n);
    return mix(acc, orig, mixOrig * 0.01);
}
"""


def mx_graph(body, pyramid=True, out_format=False, extra_defs=""):
    """Passes for a sphere effect: optional pyramid (half and quarter resolution) and the final pass."""
    g = G()
    defs = extra_defs
    if out_format == "force":
        defs += "#define MX_FORCE_FLAT 1\n"
    elif out_format:
        defs += "#define MX_OUT_FORMAT 1\n"
    head = defs + ("#define MX_PYRAMID 1\n" if pyramid else "")
    if pyramid:
        g.add(defs + "#define MX_IN aurea_source\n#define MX_SCALE_IN 1.0\n" + MX_LEVEL, "mxl1", 0.5)
        g.add(defs + "#define MX_IN mxl1\n#define MX_SCALE_IN 0.5\n" + MX_LEVEL, "mxl2", 0.25, ["mxl1"])
        return g.final(head + MX + body + MX_MAIN, ["mxl1", "mxl2"])
    return g.final(head + MX + body + MX_MAIN)
