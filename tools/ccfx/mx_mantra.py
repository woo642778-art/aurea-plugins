"""MX Mantra (independent counterparts of the Mettle Mantra 360 / flat stylisation effects).

Every effect runs on the MX sphere engine (mx_common): 360 mono / stereo or flat input, exact seam handling,
footprint-driven prefiltering and supersampling. The effect maps each output direction to a source direction, or
shades it when the result is not a pure remap (reflective objects, lenses, overlays).

Remaps     Mobius Transform (little planet, wormhole, virtual dolly, zoom and spin, drift), Mobius Raw (free complex
           matrix with interpolation from identity), Mobius Twirl (two fixed points with opposite twirls), Mirrors
           (axial wedges, tetrahedral, octahedral and icosahedral kaleidoscopes), Repeater (angular and radial copies,
           conformal or not), Escher Droste (log-polar spiral recursion with transparent-centre fill), Hyperbolix
           ({p,q} hyperbolic tilings in a Poincare disk with translation), Turbulence (seamless 3D fractal and curl
           noise on the sphere), Circular Waves (one or two wave sources with refraction shading), Meridian Waves,
           Stretcher (radial power, longitude squeeze and horizon shift).
Shaders    Magnifying Glass (three lenses, four profiles, chromatic aberration, rim and shadow), Chrome Spheres
           (ray-traced spheres with inter-reflections, glass and bubble materials), Primitivz (ray-marched primitives
           with mirror, glass, wrapped and diffuse materials), Graphix (geometric line patterns on the sphere with
           glow and blend modes), Spherify (mirror balls, globes or crystal balls in a flat frame), Globe Preview
           (rectilinear, fisheye, little planet, mirror ball and rotated equirectangular views).
"""
from lib import F, I, A, C, B, E, vis, visall
from mx_common import fx, sphere_params, mx_graph

EFFECTS = []

CENTER = r"""
vec3 mm_local(vec3 d, float lon, float lat, float roll) { return transpose(mx_frame(lon, lat, roll)) * d; }
vec3 mm_world(vec3 d, float lon, float lat, float roll) { return mx_frame(lon, lat, roll) * d; }
// rotate direction d about the axis through c so that its angle from c becomes t
vec3 mm_toangle(vec3 c, vec3 d, float t) {
    vec3 k = d - c * dot(c, d);
    float l = length(k);
    vec3 u = l > 1e-6 ? k / l : normalize(cross(c, abs(c.y) < 0.9 ? vec3(0.0, 1.0, 0.0) : vec3(1.0, 0.0, 0.0)));
    return c * cos(t) + u * sin(t);
}
vec3 mm_axisrot(vec3 v, vec3 k, float a) { return v * cos(a) + cross(k, v) * sin(a) + k * dot(k, v) * (1.0 - cos(a)); }
// homogeneous stereographic coordinates (n, d) with w = n / d: finite everywhere, including the antipode
vec4 mm_hom(vec3 q) { return q.z >= 0.0 ? vec4(q.x, q.y, 1.0 + q.z, 0.0) : vec4(1.0 - q.z, 0.0, q.x, -q.y); }
vec3 mm_unhom(vec4 h) {
    vec2 n = h.xy, d = h.zw;
    float nn = dot(n, n), dd = dot(d, d);
    return vec3(2.0 * cmul(n, cconj(d)), dd - nn) / max(nn + dd, 1e-30);
}
vec4 mm_norm(vec4 h) { return h / max(max(length(h.xy), length(h.zw)), 1e-30); }
vec4 mm_mob(vec4 h, vec2 a, vec2 b, vec2 c, vec2 d) { return mm_norm(vec4(cmul(a, h.xy) + cmul(b, h.zw), cmul(c, h.xy) + cmul(d, h.zw))); }
"""


def center_params(prefix="c", label="Center", lon=0, lat=0):
    return [A(f"{prefix}Lon", f"{label} Longitude", lon), A(f"{prefix}Lat", f"{label} Latitude", lat)]


def mantra(slug, name, orig, cat, desc, params, body, presets, out_format=False, pyramid=True, flat_default=False):
    p = params + sphere_params(flat_default=flat_default, out_format=out_format)
    return fx(slug, name, orig, cat, desc, p, mx_graph(CENTER + body, pyramid=pyramid, out_format=out_format),
              presets=presets, texture_params=True)


# ======================================================================== Mobius Transform
MOBIUS_T = r"""
vec3 mx_map(vec3 d) {
    int m = int(axisMode + 0.5);
    float lon = m == 0 ? 0.0 : cLon, lat = m == 0 ? -1.5707963 : (m == 1 ? 1.5707963 : cLat);
    if (m == 1) lon = 0.0;
    vec4 h = mm_hom(mm_local(d, lon, lat, axisRoll));
    float t = aurea.time.x;
    float k = max(zoom * 0.01, 1e-3) * exp(dolly * 0.03 + zoomSpeed * 0.01 * t);
    float th = spin + spinSpeed * 0.0174533 * t;
    vec2 tr = vec2(driftX, driftY) * 0.01 + vec2(driftSpeedX, driftSpeedY) * 0.01 * t;
    vec4 hs = mm_mob(h, vec2(1.0, 0.0), -tr, vec2(0.0), cpolar(k, th));      // (w - tr) / (k e^(i th))
    return mm_world(mm_unhom(hs), lon, lat, axisRoll);
}
"""


def mobius_transform():
    p = [E("axisMode", "Mode", ["Little Planet (Nadir)", "Wormhole (Zenith)", "Virtual Dolly / Custom Axis"], 0)]
    p += visall(center_params("c", "Axis", 0, 0), "axisMode", 2)
    p += [A("axisRoll", "Axis Roll", 0),
          F("zoom", "Zoom (%)", 30, 1, 10000), F("dolly", "Dolly", 0, -200, 200),
          F("zoomSpeed", "Zoom Speed (log %/s)", 0, -200, 200),
          A("spin", "Spin", 0), F("spinSpeed", "Spin Speed (deg/s)", 0, -720, 720),
          F("driftX", "Drift X", 0, -500, 500), F("driftY", "Drift Y", 0, -500, 500),
          F("driftSpeedX", "Drift Speed X", 0, -200, 200), F("driftSpeedY", "Drift Speed Y", 0, -200, 200)]
    presets = [
        {"name": "Little Planet", "set": {"axisMode": 0, "zoom": 30}},
        {"name": "Little Planet (Flat View)", "set": {"axisMode": 0, "zoom": 22, "outFormat": 1, "viewPitch": -90,
                                                      "viewFov": 120}},
        {"name": "Tiny Planet Spin", "set": {"axisMode": 0, "zoom": 12, "spinSpeed": 30}},
        {"name": "Wormhole", "set": {"axisMode": 1, "zoom": 25}},
        {"name": "Wormhole (Flat View)", "set": {"axisMode": 1, "zoom": 25, "outFormat": 1, "viewPitch": 90,
                                                 "viewFov": 120}},
        {"name": "Ground Close-Up", "set": {"axisMode": 0, "zoom": 300}},
        {"name": "Dolly In", "set": {"axisMode": 2, "zoom": 100, "dolly": 40}},
        {"name": "Endless Zoom", "set": {"axisMode": 2, "zoom": 100, "zoomSpeed": 60}},
        {"name": "Loxodrome", "set": {"axisMode": 2, "zoom": 180, "spin": 45}},
    ]
    return mantra("mobius-transform", "MX Mantra Mobius Transform", "Mantra Mobius Transform", "Mantra",
                  "Conformal Mobius remaps of the sphere: little planet around the nadir, wormhole around the zenith,"
                  " virtual dolly toward any direction (hyperbolic transform with fixed points at the axis and its"
                  " antipode), spin (elliptic), zoom and spin together (loxodromic) and drift (parabolic), with"
                  " animation speeds.", p, MOBIUS_T, presets, out_format=True)


# ======================================================================== Mobius Raw
MOBIUS_R = r"""
vec2 mm_csqrt(vec2 z) { float r = sqrt(length(z)); float a = atan(z.y, z.x) * 0.5; return r * vec2(cos(a), sin(a)); }
vec3 mx_map(vec3 d) {
    float s = rawAmount * 0.01;
    vec2 a = mix(vec2(1.0, 0.0), vec2(aRe, aIm), s), b = mix(vec2(0.0), vec2(bRe, bIm), s);
    vec2 c = mix(vec2(0.0), vec2(cRe, cIm), s), dd = mix(vec2(1.0, 0.0), vec2(dRe, dIm), s);
    vec2 det = cmul(a, dd) - cmul(b, c);
    if (length(det) < 1e-6) return d;
    vec2 n = mm_csqrt(det);
    a = cdiv(a, n); b = cdiv(b, n); c = cdiv(c, n); dd = cdiv(dd, n);
    vec4 hs = mm_mob(mm_hom(mm_local(d, cLon, cLat, 0.0)), dd, -b, -c, a);   // inverse: the source of each output point
    return mm_world(mm_unhom(hs), cLon, cLat, 0.0);
}
"""


def mobius_raw():
    p = [F("aRe", "a (real)", 1, -10, 10), F("aIm", "a (imaginary)", 0, -10, 10),
         F("bRe", "b (real)", 0.3, -10, 10), F("bIm", "b (imaginary)", 0, -10, 10),
         F("cRe", "c (real)", 0, -10, 10), F("cIm", "c (imaginary)", 0, -10, 10),
         F("dRe", "d (real)", 1, -10, 10), F("dIm", "d (imaginary)", 0, -10, 10),
         F("rawAmount", "Amount (from identity, %)", 100, 0, 100)] + center_params("c", "Frame Center", 0, 0)
    presets = [
        {"name": "Parabolic Drift", "set": {"bRe": 0.5}},
        {"name": "Hyperbolic", "set": {"aRe": 2.0, "bRe": 0, "dRe": 0.5}},
        {"name": "Elliptic Turn", "set": {"aRe": 0.707, "aIm": 0.707, "bRe": 0, "dRe": 0.707, "dIm": -0.707}},
        {"name": "Loxodromic", "set": {"aRe": 1.5, "aIm": 0.8, "bRe": 0, "dRe": 0.5, "dIm": -0.3}},
        {"name": "Inversion Swap", "set": {"aRe": 0, "bRe": 1, "cRe": -1, "dRe": 0}},
        {"name": "Mixed", "set": {"aRe": 1.2, "aIm": 0.2, "bRe": 0.4, "bIm": -0.3, "cRe": 0.2, "cIm": 0.1}},
    ]
    return mantra("mobius-raw", "MX Mantra Mobius Raw", "Mantra Mobius Raw", "Mantra",
                  "A free Mobius transform w = (a z + b) / (c z + d) of the sphere, entered as four complex numbers"
                  " (normalised to determinant 1) around a chosen frame centre, with an amount that interpolates from"
                  " the identity for smooth animation.", p, MOBIUS_R, presets)


# ======================================================================== Mobius Twirl
MOBIUS_TW = r"""
vec3 mx_map(vec3 d) {
    vec4 z = mm_hom(mm_local(d, aLon, aLat, 0.0));                     // point A at w = 0
    vec4 p = mm_hom(mm_local(mx_lonlat(bLon, bLat), aLon, aLat, 0.0));  // point B
    // w = z p / (p - z): A -> 0, B -> infinity (w = z when B is the antipode of A)
    vec4 w = mm_norm(vec4(cmul(z.xy, p.xy), cmul(p.xy, z.zw) - cmul(z.xy, p.zw)));
    float lr = log(max(length(w.xy), 1e-20)) - log(max(length(w.zw), 1e-20));
    float wd = max(twWidth, 0.01);
    int pr = int(twProfile + 0.5);
    float prof = pr == 0 ? exp(-lr * lr / (wd * wd)) : (pr == 1 ? max(1.0 - abs(lr) / (wd * 2.0), 0.0) : 1.0);
    float ang = (twAmount + twSpeed * 0.0174533 * aurea.time.x) * prof;
    w.xy = cmul(w.xy, cpolar(1.0, -ang));
    // inverse: z = w p / (p + w)
    vec4 zs = vec4(cmul(w.xy, p.xy), cmul(p.xy, w.zw) + cmul(w.xy, p.zw));
    return mm_world(mm_unhom(mm_norm(zs)), aLon, aLat, 0.0);
}
"""


def mobius_twirl():
    p = center_params("a", "Point A", 0, 0) + center_params("b", "Point B", 180, 0) + [
        A("twAmount", "Twirl", 90, -1440, 1440), F("twSpeed", "Twirl Speed (deg/s)", 0, -720, 720),
        F("twWidth", "Width", 1.2, 0.05, 6), E("twProfile", "Profile", ["Gaussian", "Linear", "Uniform (Rotation)"], 0)]
    presets = [
        {"name": "Twin Twirl", "set": {}},
        {"name": "Strong Vortex", "set": {"twAmount": 360, "twWidth": 0.7}},
        {"name": "Spinning Poles", "set": {"aLat": 90, "bLat": -90, "twProfile": 2, "twAmount": 0,
                                           "twSpeed": 45}},
        {"name": "Wide Swirl", "set": {"twWidth": 3.0, "twAmount": 145}},
        {"name": "Side Vortices", "set": {"aLon": -60, "bLon": 60, "twAmount": 170}},
        {"name": "Animated Twirl", "set": {"twAmount": 0, "twSpeed": 90}},
    ]
    return mantra("mobius-twirl", "MX Mantra Mobius Twirl", "Mantra Mobius Twirl", "Mantra",
                  "Twirl between two fixed points on the sphere: the image turns around point A one way and around"
                  " point B the other way, with gaussian, linear or uniform profile, width and animated spin.",
                  p, MOBIUS_TW, presets)


# ======================================================================== Mirrors
MIRRORS = r"""
vec3 mm_fold_tet(vec3 p) {
    for (int i = 0; i < 3; ++i) {
        if (p.x + p.y < 0.0) p.xy = -p.yx;
        if (p.x + p.z < 0.0) p.xz = -p.zx;
        if (p.y + p.z < 0.0) p.zy = -p.yz;
    }
    return p;
}
vec3 mm_fold_oct(vec3 p) {
    p = abs(p);
    if (p.x < p.y) p.xy = p.yx;
    if (p.x < p.z) p.xz = p.zx;
    if (p.y < p.z) p.yz = p.zy;
    return p;
}
vec3 mm_fold_ico(vec3 p) {
    vec3 n = vec3(-0.5, -0.80901699, 0.30901699);
    for (int i = 0; i < 6; ++i) {
        p.xy = abs(p.xy);
        p -= 2.0 * min(0.0, dot(p, n)) * n;
    }
    return p;
}
vec3 mx_map(vec3 d) {
    vec3 q = mm_local(d, axLon, axLat, 0.0);
    q = mm_axisrot(q, vec3(0.0, 0.0, 1.0), -(mrRot + mrSpeed * 0.0174533 * aurea.time.x));
    int m = int(mrMode + 0.5);
    if (m == 0) {
        float a = 3.14159265 / max(floor(mrSegments + 0.5), 1.0);
        float ph = atan(q.y, q.x);
        float r = length(q.xy);
        ph = mod(ph + 0.5 * a, 2.0 * a);                       // fundamental wedge centred on the frame's +x
        if (ph > a) ph = 2.0 * a - ph;
        ph -= 0.5 * a;
        q.xy = r * vec2(cos(ph), sin(ph));
    } else if (m == 1) q = mm_fold_tet(q);
    else if (m == 2) q = mm_fold_oct(q);
    else q = mm_fold_ico(q);
    if (mrEquator > 0.5) q.z = abs(q.z);
    q = mm_axisrot(q, vec3(0.0, 0.0, 1.0), mrContent);
    return mm_world(q, axLon, axLat, 0.0);
}
"""


def mirrors():
    p = [E("mrMode", "Symmetry", ["Axial Wedges", "Tetrahedral", "Octahedral", "Icosahedral"], 0),
         vis(I("mrSegments", "Mirror Segments", 6, 1, 32), "mrMode", 0)]
    p += center_params("ax", "Axis", 0, 0) + [
        A("mrRot", "Mirror Rotation", 0), F("mrSpeed", "Rotation Speed (deg/s)", 0, -360, 360),
        A("mrContent", "Content Offset", 0), B("mrEquator", "Mirror Across Equator", False)]
    presets = [
        {"name": "Six Wedges", "set": {}},
        {"name": "Six Wedges Around Up Axis", "set": {"axLat": 90}},
        {"name": "Twelve Wedges Rotating", "set": {"mrSegments": 12, "mrSpeed": 10}},
        {"name": "Tetrahedral", "set": {"mrMode": 1}},
        {"name": "Octahedral", "set": {"mrMode": 2}},
        {"name": "Icosahedral", "set": {"mrMode": 3}},
        {"name": "Mirror Horizon", "set": {"mrSegments": 1, "mrEquator": True}},
    ]
    return mantra("mirrors", "MX Mantra Mirrors", "Mantra Mirrors", "Mantra",
                  "Kaleidoscope mirrors on the sphere: N wedges around any axis, or the full tetrahedral, octahedral"
                  " and icosahedral reflection groups; mirror rotation and speed, content offset and an equator"
                  " mirror.", p, MIRRORS, presets)


# ======================================================================== Repeater
REPEATER = r"""
vec3 mx_map(vec3 d) {
    vec3 q = mm_local(d, axLon, axLat, 0.0);
    float lR = log(tan(radians(clamp(rpFix, 1.0, 179.0)) * 0.5) * mx_fit());   // this circle keeps its size
    vec2 L = clog(mx_stereo(q)) - vec2(lR, 0.0);
    float t = aurea.time.x;
    float n = max(floor(rpCopies + 0.5), 1.0);
    L.y -= rpSpin + rpSpinSpeed * 0.0174533 * t;
    if (rpConformal > 0.5) L.x *= n;
    float seg = 6.2831853 / n;
    float k = floor(L.y / seg + 0.5);
    float lt = L.y - k * seg;                                  // angle inside this copy, -seg/2 .. seg/2
    if (rpMirror > 0.5 && mod(k, 2.0) > 0.5) lt = -lt;
    L.y = lt * n;
    if (rpRadial > 0.5) {
        float P = log(max(rpScale * 0.01, 1.001));
        L.x = mod(L.x - rpFlow * 0.01 * t + 0.5 * P, P) - 0.5 * P;
    }
    return mm_world(mx_unstereo(cexp(L + vec2(lR, 0.0))), axLon, axLat, 0.0);
}
"""


def repeater():
    p = center_params("ax", "Axis", 0, 0) + [
        I("rpCopies", "Copies Around", 4, 1, 32), B("rpMirror", "Mirror Alternate Copies", True),
        B("rpConformal", "Keep Shapes (Conformal)", True),
        vis(F("rpFix", "Fixed Circle (deg from axis)", 90, 1, 179), "rpConformal", True),
        A("rpSpin", "Spin", 0), F("rpSpinSpeed", "Spin Speed (deg/s)", 0, -360, 360),
        B("rpRadial", "Repeat Inward", False),
        vis(F("rpScale", "Inward Copy Scale (%)", 300, 101, 5000), "rpRadial", True),
        vis(F("rpFlow", "Inward Flow Speed", 0, -500, 500), "rpRadial", True)]
    presets = [
        {"name": "Four Planets", "set": {}},
        {"name": "Eight Mirrored", "set": {"rpCopies": 8}},
        {"name": "Endless Tunnel", "set": {"rpCopies": 1, "rpRadial": True, "rpScale": 400, "rpFlow": 40}},
        {"name": "Flower", "set": {"rpCopies": 12, "rpConformal": False}},
        {"name": "Spinning Six", "set": {"rpCopies": 6, "rpSpinSpeed": 20}},
        {"name": "Nested Rings", "set": {"rpCopies": 5, "rpRadial": True, "rpScale": 250}},
    ]
    return mantra("repeater", "MX Mantra Repeater", "Mantra Repeater", "Mantra",
                  "Repeats the panorama around an axis: angular copies (conformal z^n or angle-only), mirrored"
                  " alternates, spin and nested inward copies with a scale and a flow speed.", p, REPEATER, presets)


# ======================================================================== Escher Droste
DROSTE = r"""
vec2 dr_src(vec3 d, float lev) {
    vec3 q = mm_local(d, cLon, cLat, 0.0);
    vec2 L = clog(mx_stereo(q));
    float r2 = log(max(drOuter * mx_fit(), 0.001)), r1 = r2 + log(clamp(drInner * 0.01, 0.01, 0.95));
    float P = r2 - r1;
    float st = floor(drStrands + 0.5);
    if (drSpiral > 0.5 && st != 0.0) {
        float al = atan(P * st / 6.2831853);
        vec2 f = cos(al) * vec2(cos(al), sin(al));
        L = cdiv(L, f);
    }
    L.y += drRot + drRotSpeed * 0.0174533 * aurea.time.x;
    float z = (drZoom * 0.01 + drZoomSpeed * 0.01 * aurea.time.x) * P;
    L.x = mod(L.x - r1 + z, P) + r1 + lev * P;
    return L;
}
vec3 dr_dir(vec2 L) { return mm_world(mx_unstereo(cexp(L)), cLon, cLat, 0.0); }
vec3 mx_map(vec3 d) { return dr_dir(dr_src(d, 0.0)); }
#define MX_CUSTOM_SHADE 1
vec4 mx_shade(vec3 d) {
    vec4 c = mx_env(dr_dir(dr_src(d, 0.0)));
    if (int(drFill + 0.5) == 0) return c;
    int n = int(drLevels + 0.5);
    for (int i = 1; i <= 8; ++i) {                          // fill the transparent centre with the next copies
        if (i > n || c.a >= 0.999) break;
        vec4 b = mx_envl(dr_dir(dr_src(d, float(i))), mx_lod);
        c += b * (1.0 - c.a);
    }
    return c;
}
"""


def escher_droste():
    p = center_params("c", "Center", 0, 0) + [
        F("drOuter", "Outer Radius", 1.0, 0.05, 20), F("drInner", "Inner Size (%)", 25, 1, 95),
        B("drSpiral", "Spiral", True), I("drStrands", "Strands", 1, -6, 6),
        F("drZoom", "Zoom (% of period)", 0, -1000, 1000), F("drZoomSpeed", "Zoom Speed", 0, -500, 500),
        A("drRot", "Rotation", 0), F("drRotSpeed", "Rotation Speed (deg/s)", 0, -360, 360),
        E("drFill", "Centre", ["Repeat The Ring", "Fill Transparent Areas With Copies"], 0),
        vis(I("drLevels", "Fill Levels", 4, 1, 8), "drFill", 1)]
    presets = [
        {"name": "Droste Spiral", "set": {}},
        {"name": "Infinite Zoom", "set": {"drZoomSpeed": 30}},
        {"name": "Double Strand", "set": {"drStrands": 2}},
        {"name": "Plain Recursion", "set": {"drSpiral": False}},
        {"name": "Tight Spiral", "set": {"drInner": 55, "drStrands": 1}},
        {"name": "Reverse Spiral Zoom", "set": {"drStrands": -1, "drZoomSpeed": -25}},
    ]
    return mantra("escher-droste", "MX Mantra Escher Droste", "Mantra Escher Droste", "Mantra",
                  "Escher-style Droste recursion: the ring between an inner and an outer radius around any centre"
                  " repeats forever inward, optionally twisted into 1 to 6 spiral strands (complex log rotation),"
                  " with zoom along the recursion, rotation and filling of transparent areas with deeper copies.",
                  p, DROSTE, presets)


# ======================================================================== Hyperbolix
HYPER = r"""
// {p,q} tiling of the Poincare disk: edge circles of the central p-gon (orthogonal to the unit circle)
void hy_geom(out float a, out float cx, out float rr) {
    float p = max(floor(hyP + 0.5), 3.0), q = max(floor(hyQ + 0.5), 3.0);
    if (1.0 / p + 1.0 / q >= 0.5) q = floor(1.0 / (0.5 - 1.0 / p)) + 1.0;   // keep the tiling hyperbolic
    a = 3.14159265 / p;
    float b = 3.14159265 / q;
    float cb = cos(b), sa = sin(a);
    cx = cb / sqrt(max(cb * cb - sa * sa, 1e-6));       // distance of each edge circle centre
    rr = sqrt(max(cx * cx - 1.0, 1e-6));                 // its radius
}
// fold z into the central polygon (or its fundamental triangle); par counts reflections, edge = distance to the
// nearest tile edge (euclidean, at the folded point)
vec2 hy_fold(vec2 z, out float par, out float edge) {
    float a, cx, rr;
    hy_geom(a, cx, rr);
    par = 0.0;
    for (int i = 0; i < 64; ++i) {
        float ph = atan(z.y, z.x);
        float k = floor(ph / (2.0 * a) + 0.5);
        vec2 c = cx * vec2(cos(2.0 * k * a), sin(2.0 * k * a));
        vec2 v = z - c;
        float l2 = dot(v, v);
        if (l2 >= rr * rr) break;
        z = c + v * (rr * rr / l2);
        par += 1.0;
    }
    float ph = atan(z.y, z.x);
    float k = floor(ph / (2.0 * a) + 0.5);
    vec2 c = cx * vec2(cos(2.0 * k * a), sin(2.0 * k * a));
    edge = length(z - c) - rr;
    if (int(hyMode + 0.5) == 1) {                         // fold the polygon into its 2p mirror triangles
        float pt = ph - k * 2.0 * a;
        if (pt < 0.0) { pt = -pt; par += 1.0; }
        z = length(z) * vec2(cos(pt), sin(pt));
        edge = min(edge, abs(z.y));
        edge = min(edge, abs(sin(a - pt)) * length(z));
    }
    return z;
}
// output direction -> disk point; jac = disk units per radian of view angle (for antialiased edges)
vec2 hy_disk(vec3 d, out float outside, out float jac) {
    vec3 q = mm_local(d, cLon, cLat, hyRot + hyRotSpeed * 0.0174533 * aurea.time.x);
    vec4 h = mm_hom(q);
    float sc = max(hyScale * 0.01, 0.01);
    sc *= mx_fit();
    vec2 w = cdiv(h.xy, h.zw) / sc;
    float r2 = dot(h.xy, h.xy) / max(dot(h.zw, h.zw), 1e-30);
    jac = (1.0 + r2) * 0.5 / sc;
    outside = 0.0;
    if (dot(w, w) >= 1.0) { outside = 1.0; jac /= max(dot(w, w), 1e-12); w = w / dot(w, w); }   // mirror image of the disk
    vec2 tr = (vec2(hyTx, hyTy) + vec2(hyTxSpeed, hyTySpeed) * aurea.time.x) * 0.01;
    float tl = length(tr);
    if (tl > 0.0) tr *= tanh(tl) / tl;                                  // a hyperbolic translation stays inside the disk
    vec2 den = vec2(1.0, 0.0) + cmul(cconj(tr), w);
    jac *= (1.0 - dot(tr, tr)) / max(dot(den, den), 1e-12);
    return cdiv(w + tr, den);
}
// folded disk point -> source direction: the central polygon shows the view around the source centre
vec3 hy_src(vec2 zf) {
    float a, cx, rr;
    hy_geom(a, cx, rr);
    float rv = cx - rr;                                       // inner radius of the central polygon
    float k = tan(radians(clamp(hySrcAngle, 1.0, 179.0)) * 0.5) / max(rv, 1e-4) / max(hySrcZoom * 0.01, 0.01);
    vec3 l = mx_unstereo(zf * k);
    return mm_world(l, sLon, sLat, hySrcRot);
}
vec3 mx_map(vec3 d) {
    float o, j, par, ed;
    vec2 z = hy_disk(d, o, j);
    return hy_src(hy_fold(z, par, ed));
}
#define MX_CUSTOM_SHADE 1
vec4 mx_shade(vec3 d) {
    float o, j, par, ed;
    vec2 z = hy_disk(d, o, j);
    int om = int(hyOutside + 0.5);
    if (o > 0.5 && om == 1) return mx_env(d);
    if (o > 0.5 && om == 2) return vec4(0.0);
    vec2 zf = hy_fold(z, par, ed);
    vec4 c = mx_env(hy_src(zf));
    if (hyShade > 0.0 && mod(par, 2.0) > 0.5) c.rgb *= 1.0 - hyShade * 0.01;
    if (hyLines > 0.0) {
        // hyperbolic metric: euclidean length * 2 / (1 - |z|^2) is invariant under the folding reflections
        float edh = abs(ed) * 2.0 / max(1.0 - dot(zf, zf), 1e-4);
        float pxh = j / mx_pxrad(mx_ofmt()) * 2.0 / max(1.0 - dot(z, z), 1e-4);
        float w = hyLines * 0.0015;
        float cov = 1.0 - smoothstep(w - pxh * 0.7, w + pxh * 0.7, edh);
        if (pxh > w * 4.0) cov *= w * 4.0 / pxh;                // fade lines thinner than a pixel near the rim
        c = mix(c, vec4(hyLineColor.rgb, 1.0), cov);
    }
    return c;
}
"""


def hyperbolix():
    p = [I("hyP", "Polygon Sides (p)", 7, 3, 12), I("hyQ", "Polygons Per Vertex (q)", 3, 3, 12),
         E("hyMode", "Tiles", ["Polygons", "Mirror Triangles (Kaleidoscope)"], 0)]
    p += center_params("c", "Disk Center", 0, 0) + [
        F("hyScale", "Disk Size (%)", 100, 5, 1000), A("hyRot", "Rotation", 0),
        F("hyRotSpeed", "Rotation Speed (deg/s)", 0, -360, 360),
        F("hyTx", "Translate X", 0, -300, 300), F("hyTy", "Translate Y", 0, -300, 300),
        F("hyTxSpeed", "Translate Speed X", 0, -100, 100), F("hyTySpeed", "Translate Speed Y", 0, -100, 100)]
    p += center_params("s", "Source Center", 0, 0) + [
        A("hySrcRot", "Source Rotation", 0), F("hySrcAngle", "Source View Angle (deg)", 40, 1, 179),
        F("hySrcZoom", "Source Zoom (%)", 100, 5, 2000),
        E("hyOutside", "Outside The Disk", ["Mirror Tiling", "Original", "Transparent"], 0),
        F("hyShade", "Alternate Tile Shade", 15, 0, 100), F("hyLines", "Tile Edges", 10, 0, 100),
        C("hyLineColor", "Edge Color", "#FFFFFF")]
    presets = [
        {"name": "Heptagons {7,3}", "set": {}},
        {"name": "Squares {4,5}", "set": {"hyP": 4, "hyQ": 5, "hyLines": 20}},
        {"name": "Triangles {3,8}", "set": {"hyP": 3, "hyQ": 8, "hyShade": 25}},
        {"name": "Drifting Tiles", "set": {"hyTxSpeed": 15, "hyLines": 15}},
        {"name": "Kaleidoscope {6,4}", "set": {"hyP": 6, "hyQ": 4, "hyMode": 1, "hyShade": 0, "hyLines": 0}},
        {"name": "Floor Disk", "set": {"cLat": -90, "hyRotSpeed": 20, "hyOutside": 1}},
    ]
    return mantra("hyperbolix", "MX Mantra Hyperbolix", "Mantra Hyperbolix", "Mantra",
                  "Hyperbolic tilings of the panorama: the view becomes a Poincare disk tiled by {p,q} polygons or"
                  " their mirror triangles (exact circle inversions), each tile showing the view around a source"
                  " centre; hyperbolic translation and rotation with speeds, disk size, source angle and zoom,"
                  " mirrored far side, alternate tile shading and antialiased tile edges.", p, HYPER, presets)


# ======================================================================== Turbulence
TURB = r"""
float tb_n(vec3 p, int oct) {
    int ty = int(tbType + 0.5);
    float a = 0.5, s = 0.0, f = 1.0, nrm = 0.0;
    for (int i = 0; i < 8; ++i) {
        if (i >= oct) break;
        float n = q_noise(p * f);
        if (ty == 1) n = 1.0 - 2.0 * abs(n);
        s += a * n; nrm += a;
        a *= 0.5; f *= 2.03;
    }
    return s / nrm;
}
vec3 mx_map(vec3 d) {
    float t = aurea.time.x;
    float fr = 57.2958 / max(tbSize, 0.5);
    vec3 dr = mm_axisrot(d, vec3(0.0, 1.0, 0.0), -tbFlow * 0.0174533 * t);
    float ev = tbEvo + tbEvoSpeed * 0.0174533 * t;
    vec3 p = dr * fr + vec3(tbSeed * 17.3, ev * 0.3, -ev * 0.2);
    int oct = int(tbComplex + 0.5);
    vec3 v;
    if (int(tbType + 0.5) == 2) {                            // curl: rotate along the noise level lines
        float e = 0.02;
        float n0 = tb_n(p, oct);
        vec3 g = vec3(tb_n(p + vec3(e, 0.0, 0.0), oct) - n0, tb_n(p + vec3(0.0, e, 0.0), oct) - n0,
                      tb_n(p + vec3(0.0, 0.0, e), oct) - n0) / e;
        v = cross(d, g) * 0.25;
    } else {
        v = vec3(tb_n(p, oct), tb_n(p + vec3(31.7, 11.1, 5.3), oct), tb_n(p + vec3(-7.9, 23.4, 41.2), oct));
    }
    v -= d * dot(v, d);
    float an = tbAniso * 0.01;
    vec3 up = vec3(0.0, 1.0, 0.0);
    vec3 vu = up - d * dot(up, d);
    float lu = length(vu);
    if (lu > 1e-4) { vu /= lu; float vv = dot(v, vu); v += vu * vv * (-an); }
    return normalize(d + v * tbAmount);
}
"""


def turbulence():
    p = [E("tbType", "Type", ["Smooth", "Ridged", "Swirl (Curl)"], 0),
         A("tbAmount", "Amount", 7, 0, 90), F("tbSize", "Size (deg)", 25, 1, 180), I("tbComplex", "Complexity", 4, 1, 8),
         A("tbEvo", "Evolution", 0), F("tbEvoSpeed", "Evolution Speed (deg/s)", 30, -720, 720),
         F("tbFlow", "Flow Around (deg/s)", 0, -180, 180), F("tbAniso", "Horizontal / Vertical Bias", 0, -100, 100),
         I("tbSeed", "Random Seed", 1, 0, 9999)]
    presets = [
        {"name": "Heat Shimmer", "set": {"tbAmount": 1.2, "tbSize": 4, "tbEvoSpeed": 200}},
        {"name": "Liquid", "set": {}},
        {"name": "Marble Swirl", "set": {"tbType": 2, "tbAmount": 20, "tbSize": 40}},
        {"name": "Ridged Glass", "set": {"tbType": 1, "tbAmount": 5, "tbSize": 12}},
        {"name": "Flowing Horizon", "set": {"tbAniso": -80, "tbFlow": 15}},
        {"name": "Strong Warp", "set": {"tbAmount": 28, "tbSize": 60, "tbComplex": 6}},
    ]
    return mantra("turbulence", "MX Mantra Turbulence", "Mantra Turbulence", "Mantra",
                  "Seamless turbulent displacement on the sphere from 3D fractal noise (smooth, ridged or curl swirl)"
                  " with amount, feature size, complexity, evolution and speed, flow around the horizon and a"
                  " horizontal / vertical bias.", p, TURB, presets)


# ======================================================================== Circular Waves
WAVES = r"""
vec3 cw_one(vec3 d, vec3 c, float t, out float slope) {
    float th = acos(clamp(dot(c, d), -1.0, 1.0));
    float lam = max(cwLength, 0.002);
    float ph = 6.2831853 * (th / lam - cwSpeed * t) + cwPhase;
    float fall = exp(-cwDecay * 0.01 * th * 3.0) * (1.0 - smoothstep(cwRadius * 0.9, cwRadius, th));
    float off = cwAmp * sin(ph) * fall;
    slope = cos(ph) * fall * cwAmp / lam;
    return mm_toangle(c, d, clamp(th + off, 0.0, 3.14159265));
}
vec3 cw_map(vec3 d, out float sl) {
    float t = aurea.time.x;
    float s1, s2 = 0.0;
    vec3 r = cw_one(d, mx_lonlat(cLon, cLat), t, s1);
    if (cw2On > 0.5) r = cw_one(r, mx_lonlat(c2Lon, c2Lat), t, s2);
    sl = s1 + s2;
    return r;
}
vec3 mx_map(vec3 d) { float s; return cw_map(d, s); }
#define MX_CUSTOM_SHADE 1
vec4 mx_shade(vec3 d) {
    float s;
    vec4 c = mx_env(cw_map(d, s));
    c.rgb *= max(1.0 + cwShading * 0.01 * s * 2.0, 0.0);
    return c;
}
"""


def circular_waves():
    p = center_params("c", "Center", 0, 0) + [
        A("cwAmp", "Amplitude", 3, 0, 90), A("cwLength", "Wavelength", 10, 0.2, 180), F("cwSpeed", "Speed (waves/s)", 1, -20, 20),
        A("cwPhase", "Phase", 0), F("cwDecay", "Decay", 30, 0, 300), A("cwRadius", "Radius", 180, 1, 180),
        F("cwShading", "Light Shading", 30, 0, 300),
        B("cw2On", "Second Source", False)] + visall(center_params("c2", "Second Center", 90, 0), "cw2On", True)
    presets = [
        {"name": "Pond Ripple", "set": {}},
        {"name": "Big Swell", "set": {"cwAmp": 6, "cwLength": 35, "cwSpeed": 0.4}},
        {"name": "Interference", "set": {"cw2On": True, "c2Lon": 45}},
        {"name": "Shockwave", "set": {"cwRadius": 35, "cwDecay": 0, "cwAmp": 4}},
        {"name": "Fine Ripples", "set": {"cwAmp": 0.6, "cwLength": 3, "cwSpeed": 3}},
        {"name": "Floor Rings", "set": {"cLat": -90, "cwLength": 9}},
    ]
    return mantra("circular-waves", "MX Mantra Circular Waves", "Mantra Circular Waves", "Mantra",
                  "Concentric waves on the sphere from one or two sources: amplitude, wavelength, speed, phase, decay,"
                  " radius and light shading from the wave slope; two sources interfere.", p, WAVES, presets)


# ======================================================================== Meridian Waves
MERID = r"""
vec3 mx_map(vec3 d) {
    vec3 q = mm_local(d, axLon, axLat, 0.0);
    float lon = atan(q.x, q.y), lat = asin(clamp(q.z, -1.0, 1.0));    // around the axis (+z of the frame)
    float t = aurea.time.x * mwSpeed * 6.2831853;
    float lo = lon + mwLonAmp * sin(mwLonFreq * lat * 2.0 + t) + mwTwist * lat / 1.5707963;
    float la = lat + mwLatAmp * sin(floor(mwLatFreq + 0.5) * lon + t);
    la = clamp(la, -1.5707963, 1.5707963);
    if (mwPinch != 0.0) la = sign(la) * pow(abs(la) / 1.5707963, exp(-mwPinch * 0.01)) * 1.5707963;
    vec3 r = vec3(cos(la) * sin(lo), cos(la) * cos(lo), sin(la));
    return mm_world(r, axLon, axLat, 0.0);
}
"""


def meridian_waves():
    p = center_params("ax", "Axis", 0, 90) + [
        A("mwLonAmp", "Meridian Wave Amplitude", 9, 0, 180), F("mwLonFreq", "Meridian Wave Frequency", 3, 0, 40),
        A("mwLatAmp", "Parallel Wave Amplitude", 4, 0, 90), I("mwLatFreq", "Parallel Waves Around", 6, 0, 64),
        F("mwSpeed", "Speed (cycles/s)", 0.25, -10, 10), A("mwTwist", "Twist", 0),
        F("mwPinch", "Pole Pinch", 0, -200, 200)]
    presets = [
        {"name": "Gentle Meridians", "set": {}},
        {"name": "Wavy Horizon", "set": {"mwLonAmp": 0, "mwLatAmp": 7, "mwLatFreq": 8}},
        {"name": "Twisted Sky", "set": {"mwTwist": 90, "mwLonAmp": 0, "mwLatAmp": 0}},
        {"name": "Jelly", "set": {"mwLonAmp": 17, "mwLatAmp": 6, "mwSpeed": 0.6}},
        {"name": "Pinched Poles", "set": {"mwPinch": 80}},
        {"name": "Ribbon Bands", "set": {"mwLatFreq": 16, "mwLatAmp": 2.5, "mwLonFreq": 10}},
    ]
    return mantra("meridian-waves", "MX Mantra Meridian Waves", "Mantra Meridian Waves", "Mantra",
                  "Waves along the meridians and parallels of any axis: amplitude and frequency for each, speed,"
                  " twist (longitude turning with latitude) and pole pinch.", p, MERID, presets)


# ======================================================================== Stretcher
STRETCH = r"""
vec3 mx_map(vec3 d) {
    vec3 q = mm_local(d, axLon, axLat, 0.0);
    vec2 w = mx_stereo(q);
    float r = length(w), ph = atan(w.y, w.x);
    float g = max(stPower * 0.01, 0.05);
    float rs = pow(max(r, 1e-9), g);
    float s = max(stSqueeze * 0.01, 0.05);
    ph = ph + (1.0 / s - 1.0) * sin(ph - stSqueezeAngle) * 0.5 * (1.0 + 0.0);
    vec2 ws = cpolar(rs * exp(stShift * 0.02), ph);
    return mm_world(mx_unstereo(ws), axLon, axLat, 0.0);
}
"""


def stretcher():
    p = center_params("ax", "Axis", 0, 0) + [
        F("stPower", "Radial Stretch (%)", 140, 5, 500), F("stSqueeze", "Side Squeeze (%)", 100, 5, 500),
        A("stSqueezeAngle", "Squeeze Angle", 0), F("stShift", "Shift Toward Axis", 0, -200, 200)]
    presets = [
        {"name": "Bulge Center", "set": {}},
        {"name": "Pinch Center", "set": {"stPower": 60}},
        {"name": "Wide Front", "set": {"stPower": 100, "stSqueeze": 200}},
        {"name": "Tall Front", "set": {"stPower": 100, "stSqueeze": 200, "stSqueezeAngle": 90}},
        {"name": "Sky Stretch", "set": {"axLat": 90, "stPower": 180}},
        {"name": "Pull Toward Floor", "set": {"axLat": -90, "stShift": 60, "stPower": 100}},
    ]
    return mantra("stretcher", "MX Mantra Stretcher", "Mantra Stretcher", "Mantra",
                  "Stretches the sphere around an axis: radial power stretch (bulge or pinch), a smooth side squeeze"
                  " at any angle and a shift toward or away from the axis.", p, STRETCH, presets)


# ======================================================================== Magnifying Glass
NL = 3
MAG = r"""
vec3 mg_center(int i) { return i == 0 ? mx_lonlat(l1Lon, l1Lat) : (i == 1 ? mx_lonlat(l2Lon, l2Lat) : mx_lonlat(l3Lon, l3Lat)); }
float mg_on(int i) { return i == 0 ? l1On : (i == 1 ? l2On : l3On); }
float mg_rad(int i) { return max(i == 0 ? l1Radius : (i == 1 ? l2Radius : l3Radius), 0.001); }
float mg_mag(int i) { return max((i == 0 ? l1Mag : (i == 1 ? l2Mag : l3Mag)) * 0.01, 0.01); }
float mg_profile(float rho, float m) {           // source angle / radius for a point at rho = angle / radius
    int pr = int(mgProfile + 0.5);
    if (pr == 0) return rho / m;
    if (pr == 1) return rho / (m - (m - 1.0) * rho * rho);
    if (pr == 2) return pow(rho, m);
    return min(rho * m, 1.0) ;
}
// lens index under d (-1 none), rho inside it
int mg_hit(vec3 d, out float rho, out float th) {
    for (int i = 0; i < 3; ++i) {
        if (mg_on(i) < 0.5) continue;
        th = acos(clamp(dot(mg_center(i), d), -1.0, 1.0));
        rho = th / mg_rad(i);
        if (rho < 1.0) return i;
    }
    rho = 2.0;
    return -1;
}
vec3 mx_map(vec3 d) {
    float rho, th;
    int i = mg_hit(d, rho, th);
    if (i < 0) return d;
    return mm_toangle(mg_center(i), d, mg_profile(rho, mg_mag(i)) * mg_rad(i));
}
#define MX_CUSTOM_SHADE 1
vec4 mx_shade(vec3 d) {
    float rho, th;
    int i = mg_hit(d, rho, th);
    if (i < 0) {
        vec4 c = mx_env(d);
        float sh = 0.0, rim = 0.0;
        vec3 rc = mgRimColor.rgb;
        for (int k = 0; k < 3; ++k) {
            if (mg_on(k) < 0.5) continue;
            float t2 = acos(clamp(dot(mg_center(k), d), -1.0, 1.0)) - mg_rad(k);
            rim = max(rim, 1.0 - smoothstep(mgRimWidth * 0.9, mgRimWidth, t2));
            sh = max(sh, exp(-max(t2, 0.0) / max(mgRimWidth * 3.0, 0.002)));
        }
        c.rgb *= 1.0 - mgShadow * 0.01 * sh * (1.0 - rim);
        vec3 rl = rc * (0.6 + 0.4 * mgShine * 0.01);
        return vec4(mix(c.rgb, rl, rim), max(c.a, rim));
    }
    vec3 c0 = mg_center(i);
    float m = mg_mag(i), R = mg_rad(i);
    vec3 col;
    float al;
    if (mgChroma > 0.0) {
        float ca = mgChroma * 0.002;
        vec4 r = mx_env(mm_toangle(c0, d, mg_profile(rho, m * (1.0 + ca)) * R));
        vec4 g = mx_env(mm_toangle(c0, d, mg_profile(rho, m) * R));
        vec4 b = mx_env(mm_toangle(c0, d, mg_profile(rho, m * (1.0 - ca)) * R));
        col = vec3(r.r, g.g, b.b); al = g.a;
    } else {
        vec4 g = mx_env(mm_toangle(c0, d, mg_profile(rho, m) * R));
        col = g.rgb; al = g.a;
    }
    float hl = pow(max(1.0 - length(vec2(rho * 1.4 - 0.55, 0.0)), 0.0), 8.0) * mgShine * 0.01;
    col = col * mix(1.0, 1.0 - rho * rho * 0.25, mgVignette * 0.01) + hl * 0.6;
    return vec4(col, max(al, 1.0 * step(0.5, mgOpaque)));
}
"""


def magnifying_glass():
    p = [E("mgProfile", "Lens Profile", ["Flat Magnifier", "Spherical Bulge", "Fisheye Ball", "Inverted (Minify)"], 1)]
    defaults = [(0, 0, 20, 250), (50, 12, 14, 180), (-50, -12, 12, 300)]
    for k in range(NL):
        lon, lat, rad, mag = defaults[k]
        p += [B(f"l{k + 1}On", f"Lens {k + 1}", k == 0)] + visall(
            [A(f"l{k + 1}Lon", f"Lens {k + 1} Longitude", lon), A(f"l{k + 1}Lat", f"Lens {k + 1} Latitude", lat),
             A(f"l{k + 1}Radius", f"Lens {k + 1} Radius", rad), F(f"l{k + 1}Mag", f"Lens {k + 1} Magnification (%)", mag, 1, 2000)],
            f"l{k + 1}On", True)
    p += [A("mgRimWidth", "Rim Width", 0.7, 0, 20), C("mgRimColor", "Rim Color", "#2A2A2E"),
          F("mgShine", "Shine", 40, 0, 200), F("mgChroma", "Chromatic Aberration", 20, 0, 200),
          F("mgShadow", "Shadow", 35, 0, 100), F("mgVignette", "Edge Darkening", 30, 0, 100),
          B("mgOpaque", "Opaque Lens", True)]
    presets = [
        {"name": "Magnifier", "set": {}},
        {"name": "Three Lenses", "set": {"l2On": True, "l3On": True}},
        {"name": "Fisheye Marble", "set": {"mgProfile": 2, "l1Mag": 300, "mgRimWidth": 0}},
        {"name": "Reading Glass", "set": {"mgProfile": 0, "l1Mag": 200, "mgRimWidth": 1.6}},
        {"name": "Shrink Lens", "set": {"mgProfile": 3, "l1Mag": 300}},
        {"name": "Clean Bulge", "set": {"mgRimWidth": 0, "mgShadow": 0, "mgChroma": 0, "mgShine": 0}},
    ]
    return mantra("magnifying-glass", "MX Mantra Magnifying Glass", "Mantra Magnifying Glass", "Mantra",
                  "Up to three lenses anywhere on the sphere: flat magnifier, spherical bulge, fisheye ball or"
                  " minifying profile, magnification and radius per lens, chromatic aberration, rim, shine, edge"
                  " darkening and a soft shadow.", p, MAG, presets)


# ======================================================================== object layouts (Chrome Spheres, Primitivz)
LAYOUT = r"""
const int OB_MAX = 24;
vec3 ob_pos(int i, float n, out float sz) {
    vec3 h = q_hash3(vec3(float(i), obSeed, 7.0));
    vec3 h2 = q_hash3(vec3(float(i), obSeed, 13.0));
    float t = aurea.time.x;
    int lay = int(obLayout + 0.5);
    float orb = obOrbit * 0.0174533 * t;
    float dist = obDist;
    vec3 p;
    if (lay == 0) {                                           // ring around the viewer
        float a = (float(i) + 0.5) / n * obSpread + orb;
        p = vec3(sin(a), tan(obElev), cos(a)) * dist;
    } else if (lay == 1) {                                    // random cloud
        float a = h.x * 6.2831853 + orb, el = (h.y - 0.5) * obSpread * 0.5 + obElev;
        p = mx_lonlat(a, clamp(el, -1.5, 1.5)) * dist * mix(0.7, 1.3, h.z);
    } else if (lay == 2) {                                    // helix
        float u = (float(i) + 0.5) / n;
        float a = u * obSpread * 2.0 + orb;
        p = vec3(sin(a) * dist, (u - 0.5) * dist * 1.6 + tan(obElev) * dist, cos(a) * dist);
    } else if (lay == 3) {                                    // grid wall in front
        float cols = ceil(sqrt(n));
        float cx = mod(float(i), cols), cy = floor(float(i) / cols);
        float rows = ceil(n / cols);
        vec3 lp = vec3((cx - (cols - 1.0) * 0.5) * obRadius * 2.6, ((rows - 1.0) * 0.5 - cy) * obRadius * 2.6, dist);
        p = mx_rot(orb, obElev, 0.0) * lp;
    } else {
        p = mx_rot(orb, obElev, 0.0) * vec3(0.0, 0.0, dist);
    }
    p.y += sin(t * 1.3 + h2.x * 6.28) * obBob * 0.01 * obRadius;
    sz = obRadius * mix(1.0, 0.4 + 1.2 * h2.y, obSizeRand * 0.01);
    return p;
}
"""

CHROME = LAYOUT + r"""
vec3 mx_map(vec3 d) { return d; }
#define MX_CUSTOM_SHADE 1
// nearest sphere hit from o along unit d (t > eps)
float cs_hit(vec3 o, vec3 d, float n, out vec3 nrm, out int id) {
    float best = 1e20; id = -1; nrm = vec3(0.0);
    for (int i = 0; i < OB_MAX; ++i) {
        if (float(i) >= n) break;
        float r;
        vec3 c = ob_pos(i, n, r);
        vec3 oc = o - c;
        float b = dot(oc, d), cc = dot(oc, oc) - r * r;
        float h = b * b - cc;
        if (h < 0.0) continue;
        float t = -b - sqrt(h);
        if (t < 1e-3) t = -b + sqrt(h);
        if (t > 1e-3 && t < best) { best = t; id = i; nrm = normalize(o + d * t - c); }
    }
    return best;
}
vec3 cs_film(float c) { return 0.5 + 0.5 * cos(6.2831853 * (c * 2.2 + vec3(0.0, 0.33, 0.67))); }
vec4 mx_shade(vec3 d) {
    float n = floor(obCount + 0.5);
    vec3 o = vec3(0.0);
    vec3 thr = vec3(1.0);
    vec3 acc = vec3(0.0);
    float alpha = 0.0, first = 1.0;
    int mat = int(csMat + 0.5);
    int bn = int(csBounces + 0.5);
    for (int b = 0; b < 4; ++b) {
        vec3 nr; int id;
        float t = cs_hit(o, d, n, nr, id);
        if (id < 0) {
            vec4 e = b == 0 ? mx_envl(d, mx_lod) : mx_envw(d, mx_lod + csRough * 0.03);
            acc += thr * e.rgb;
            alpha += (b == 0 ? e.a : 1.0) * (b == 0 ? 1.0 : 0.0);
            if (b > 0) alpha = max(alpha, first);
            break;
        }
        first = 1.0;
        vec3 p = o + d * t;
        float cosi = clamp(-dot(d, nr), 0.0, 1.0);
        float f0 = mat == 0 ? 0.6 + 0.4 * csReflect * 0.01 : 0.04;
        float fr = f0 + (1.0 - f0) * pow(1.0 - cosi, 5.0) * csFresnel * 0.01;
        vec3 tint = csTint.rgb;
        if (mat == 2) tint = mix(vec3(1.0), cs_film(cosi + float(id) * 0.13), 0.8);
        if (mat == 0 || b >= bn) {
            vec3 rd = reflect(d, nr);
            if (b >= bn) {                                    // last bounce: environment only
                acc += thr * tint * fr * mx_envw(rd, mx_lod + 0.5 + csRough * 0.03).rgb;
                alpha = 1.0;
                break;
            }
            thr *= tint * fr;
            o = p + nr * 1e-3; d = rd;
        } else {                                              // glass / bubble: reflection + refraction through
            vec3 rd = reflect(d, nr);
            acc += thr * fr * tint * mx_envw(rd, mx_lod + 0.5).rgb;
            float eta = mat == 2 ? 1.0 / 1.02 : 1.0 / max(csIor, 1.01);
            vec3 td = refract(d, nr, eta);
            float r;
            vec3 c = ob_pos(id, n, r);
            // exit point of the sphere and second refraction
            vec3 oc = p - c;
            float bb = dot(oc, td);
            float t2 = -bb + sqrt(max(bb * bb - dot(oc, oc) + r * r, 0.0));
            vec3 p2 = p + td * t2;
            vec3 n2 = normalize(p2 - c);
            vec3 od = refract(td, -n2, 1.0 / eta);
            if (dot(od, od) < 0.5) od = reflect(td, -n2);
            thr *= (1.0 - fr) * (mat == 2 ? vec3(1.0) : tint);
            o = p2 + od * 1e-3; d = od;
        }
        alpha = 1.0;
    }
    return vec4(acc, max(alpha, 0.0));
}
"""


def layout_params(count=8, radius=0.6, dist=3.0):
    return [I("obCount", "Count", count, 1, 24),
            E("obLayout", "Layout", ["Ring", "Random Cloud", "Helix", "Grid Wall", "Single"], 0),
            F("obDist", "Distance", dist, 0.5, 50), F("obRadius", "Size", radius, 0.01, 20),
            F("obSizeRand", "Size Randomness", 30, 0, 100), A("obSpread", "Spread", 360), A("obElev", "Elevation", -6, -90, 90),
            F("obOrbit", "Orbit Speed (deg/s)", 8, -360, 360), F("obBob", "Bob", 0, 0, 200),
            I("obSeed", "Random Seed", 1, 0, 9999)]


def chrome_spheres():
    p = layout_params() + [
        E("csMat", "Material", ["Chrome", "Glass", "Bubble"], 0), C("csTint", "Tint", "#F2F4F8"),
        F("csReflect", "Reflectivity", 100, 0, 100), F("csFresnel", "Fresnel", 60, 0, 100),
        F("csIor", "Index of Refraction", 1.5, 1.01, 3), F("csRough", "Roughness", 0, 0, 100),
        I("csBounces", "Inter-Reflections", 2, 0, 3)]
    presets = [
        {"name": "Chrome Ring", "set": {}},
        {"name": "Glass Marbles", "set": {"csMat": 1, "obLayout": 1, "obCount": 14, "obRadius": 0.4}},
        {"name": "Soap Bubbles", "set": {"csMat": 2, "obLayout": 1, "obCount": 18, "obBob": 60}},
        {"name": "Big Mirror Ball", "set": {"obLayout": 4, "obCount": 1, "obRadius": 1.6, "obDist": 3}},
        {"name": "Helix", "set": {"obLayout": 2, "obCount": 16, "obRadius": 0.35}},
        {"name": "Gold Wall", "set": {"obLayout": 3, "obCount": 9, "obRadius": 0.45, "csTint": "#FFD27A"}},
    ]
    return mantra("chrome-spheres", "MX Mantra Chrome Spheres", "Mantra Chrome Spheres", "Mantra",
                  "Ray-traced spheres floating in the panorama and reflecting it: ring, cloud, helix, wall or single"
                  " layouts, orbit and bob, chrome with up to three inter-reflections, glass with two refractions and"
                  " soap bubbles with thin-film colour, fresnel, tint and roughness.", p, CHROME, presets)


PRIM = LAYOUT + r"""
vec3 mx_map(vec3 d) { return d; }
#define MX_CUSTOM_SHADE 1
mat3 pz_rot(int i) {
    vec3 h = q_hash3(vec3(float(i), obSeed, 29.0));
    float t = aurea.time.x * pzSpin * 0.0174533;
    return mx_rot(h.x * 6.28 + t, h.y * 6.28 + t * 0.7, h.z * 6.28);
}
float pz_sd(vec3 p, float s) {
    int sh = int(pzShape + 0.5);
    float rd = pzRound * 0.01 * s * 0.5;
    if (sh == 0) { vec3 q = abs(p) - vec3(s * 0.75 - rd); return length(max(q, 0.0)) + min(max(q.x, max(q.y, q.z)), 0.0) - rd; }
    if (sh == 1) return length(p) - s;
    if (sh == 2) { vec2 q = vec2(length(p.xz) - s * 0.75, p.y); return length(q) - s * 0.28; }
    if (sh == 3) { vec3 q = abs(p); return (q.x + q.y + q.z - s * 1.1) * 0.57735 - rd; }
    if (sh == 4) { vec2 dd = abs(vec2(length(p.xz), p.y)) - vec2(s * 0.6, s * 0.8) + rd; return min(max(dd.x, dd.y), 0.0) + length(max(dd, 0.0)) - rd; }
    if (sh == 5) { vec3 q = p; q.y -= clamp(q.y, -s * 0.6, s * 0.6); return length(q) - s * 0.4; }
    float k = 0.57735;                                       // tetrahedron
    return (max(max(-p.x - p.y - p.z, p.x + p.y - p.z), max(-p.x + p.y + p.z, p.x - p.y + p.z)) * k - s * 0.45) - rd;
}
float pz_map(vec3 p, float n, int list[24], int cnt, out int id) {
    float d = 1e20; id = -1;
    for (int k = 0; k < 24; ++k) {
        if (k >= cnt) break;
        int i = list[k];
        float r;
        vec3 c = ob_pos(i, n, r);
        float v = pz_sd(transpose(pz_rot(i)) * (p - c), r);
        if (v < d) { d = v; id = i; }
    }
    return d;
}
vec4 mx_shade(vec3 d) {
    float n = floor(obCount + 0.5);
    int list[24];
    int cnt = 0;
    float tmin = 1e20, tmax = 0.0;
    for (int i = 0; i < 24; ++i) {                            // bounding spheres hit by the ray
        list[i] = 0;
        if (float(i) >= n) continue;
        float r;
        vec3 c = ob_pos(i, n, r);
        float rb = r * 1.75;
        float b = dot(c, d);
        float h = b * b - dot(c, c) + rb * rb;
        if (h < 0.0 || b + sqrt(h) < 0.0) continue;
        list[cnt] = i; cnt++;
        tmin = min(tmin, max(b - sqrt(h), 0.0)); tmax = max(tmax, b + sqrt(h));
    }
    if (cnt == 0) return mx_env(d);
    float t = tmin;
    int id = -1;
    bool hit = false;
    int steps = int(pzSteps + 0.5);
    for (int s = 0; s < 160; ++s) {
        if (s >= steps || t > tmax) break;
        float v = pz_map(d * t, n, list, cnt, id);
        if (v < 1e-3 * max(t, 1.0)) { hit = true; break; }
        t += v * 0.9;
    }
    if (!hit) return mx_env(d);
    vec3 p = d * t;
    int dummy;
    vec2 e = vec2(1e-3, -1e-3) * max(t * 0.5, 1.0);
    vec3 nr = normalize(e.xyy * pz_map(p + e.xyy, n, list, cnt, dummy) + e.yyx * pz_map(p + e.yyx, n, list, cnt, dummy)
                      + e.yxy * pz_map(p + e.yxy, n, list, cnt, dummy) + e.xxx * pz_map(p + e.xxx, n, list, cnt, dummy));
    int mat = int(pzMat + 0.5);
    float cosi = clamp(-dot(d, nr), 0.0, 1.0);
    float fr = 0.04 + 0.96 * pow(1.0 - cosi, 5.0) * pzFresnel * 0.01;
    vec3 tint = pzTint.rgb;
    vec3 col;
    if (mat == 0) col = tint * mx_envw(reflect(d, nr), mx_lod + 0.5 + pzRough * 0.03).rgb;
    else if (mat == 1) {
        vec3 td = refract(d, nr, 1.0 / max(pzIor, 1.01));
        col = mix(tint * mx_envw(td, mx_lod + 0.5 + pzRough * 0.03).rgb, mx_envw(reflect(d, nr), mx_lod + 0.5).rgb, fr);
    } else if (mat == 2) {
        float r;
        vec3 c = ob_pos(id, n, r);
        vec3 lp = transpose(pz_rot(id)) * (p - c);
        col = tint * mx_envw(normalize(lp), mx_lod + 0.5).rgb * (0.75 + 0.25 * cosi);
    } else {
        vec3 irr = mx_envw(nr, 2.0).rgb;
        col = tint * irr * 1.2 + fr * mx_envw(reflect(d, nr), 2.0).rgb * 0.5;
    }
    return vec4(col, 1.0);
}
"""


def primitivz():
    p = layout_params(10, 0.45, 3.0) + [
        E("pzShape", "Shape", ["Cube", "Sphere", "Torus", "Octahedron", "Cylinder", "Capsule", "Tetrahedron"], 0),
        F("pzRound", "Roundness", 20, 0, 100), F("pzSpin", "Spin Speed (deg/s)", 20, -720, 720),
        E("pzMat", "Material", ["Mirror", "Glass", "Wrapped Panorama", "Diffuse (Lit By Panorama)"], 0),
        C("pzTint", "Tint", "#F0F2F6"), F("pzFresnel", "Fresnel", 60, 0, 100),
        F("pzIor", "Index of Refraction", 1.45, 1.01, 3), F("pzRough", "Roughness", 0, 0, 100),
        I("pzSteps", "March Steps", 80, 16, 160)]
    presets = [
        {"name": "Mirror Cubes", "set": {}},
        {"name": "Glass Tori", "set": {"pzShape": 2, "pzMat": 1}},
        {"name": "Panorama Dice", "set": {"pzMat": 2, "obLayout": 1, "obCount": 14}},
        {"name": "Clay Octahedra", "set": {"pzShape": 3, "pzMat": 3, "pzTint": "#E8DCCB"}},
        {"name": "Capsule Helix", "set": {"pzShape": 5, "obLayout": 2, "obCount": 16, "obRadius": 0.3}},
        {"name": "Crystal Tetrahedra", "set": {"pzShape": 6, "pzMat": 1, "pzRound": 5}},
    ]
    return mantra("primitivz", "MX Mantra Primitivz", "Mantra Primitivz", "Mantra",
                  "Ray-marched 3D primitives (cube, sphere, torus, octahedron, cylinder, capsule, tetrahedron) in the"
                  " panorama with ring, cloud, helix, wall or single layouts, spin and orbit; mirror, glass, wrapped"
                  " panorama or diffuse materials lit by the panorama itself.", p, PRIM, presets)


# ======================================================================== Graphix
GRAPHIX = r"""
vec3 mx_map(vec3 d) { return d; }
#define MX_CUSTOM_SHADE 1
float gx_period(float x, float p) { return abs(fract(x / p + 0.5) - 0.5) * p; }
// angular distance (radians) from d to the nearest line of the pattern
float gx_dist(vec3 d) {
    vec3 q = mm_local(d, axLon, axLat, 0.0);
    q = mm_axisrot(q, vec3(0.0, 0.0, 1.0), -gxSpin * 0.0174533 * aurea.time.x);
    if (gxWobble > 0.0) q = normalize(q + gxWobble * 0.002 * vec3(q_noise(q * 6.0 + aurea.time.x * 0.5),
                                                                  q_noise(q * 6.0 + 17.0), q_noise(q * 6.0 - 9.0)));
    float lon = atan(q.y, q.x), lat = asin(clamp(q.z, -1.0, 1.0));
    float n = max(floor(gxDensity + 0.5), 1.0);
    int pt = int(gxPattern + 0.5);
    if (pt == 0) return min(gx_period(lon, 6.2831853 / (2.0 * n)) * cos(lat), gx_period(lat, 3.14159265 / n));
    if (pt == 1) {                                             // icosahedral reflection lines (geodesic)
        vec3 p = q;
        vec3 nn = vec3(-0.5, -0.80901699, 0.30901699);
        for (int i = 0; i < 6; ++i) { p.xy = abs(p.xy); p -= 2.0 * min(0.0, dot(p, nn)) * nn; }
        float dd = min(min(abs(p.x), abs(p.y)), abs(dot(p, nn)));
        if (n > 1.0) {
            vec3 m = normalize(vec3(0.0, 0.0, 1.0) + 0.0);
            dd = min(dd, gx_period(acos(clamp(dot(normalize(p), vec3(0.0, 0.52573111, 0.85065081)), -1.0, 1.0)), 0.553574 * 2.0 / n));
        }
        return asin(clamp(dd, 0.0, 1.0));
    }
    float th = acos(clamp(q.z, -1.0, 1.0));
    if (pt == 2) return gx_period(th, 3.14159265 / n);
    if (pt == 3) return gx_period(lon, 6.2831853 / n) * sin(th);
    if (pt == 4) {                                             // dots on a latitude-longitude lattice
        float cl = 3.14159265 / n;
        float la = (floor(lat / cl) + 0.5) * cl;
        float m = max(floor(n * 2.0 * cos(la) + 0.5), 1.0);
        float lo = (floor(lon / (6.2831853 / m)) + 0.5) * 6.2831853 / m;
        vec3 c = vec3(cos(la) * cos(lo), cos(la) * sin(lo), sin(la));
        return max(acos(clamp(dot(c, q), -1.0, 1.0)) - cl * 0.25, 0.0);
    }
    if (pt == 5) {                                             // hexagons in an equal-area cylinder
        vec2 u = vec2(lon, q.z) * n / 3.14159265 * vec2(1.0, 1.5);
        vec2 r = vec2(1.0, 1.7320508);
        vec2 h = r * 0.5;
        vec2 a = mod(u, r) - h, b = mod(u - h, r) - h;
        vec2 g = dot(a, a) < dot(b, b) ? a : b;
        vec2 ag = abs(g);
        float e = 0.5 - max(dot(ag, normalize(r)), ag.x);
        return abs(e) * 3.14159265 / n;
    }
    float k = gxTwist;                                         // loxodrome spirals
    float s = lon - k * log(max(tan(th * 0.5), 1e-6));
    return gx_period(s, 6.2831853 / n) * sin(th) / sqrt(1.0 + k * k);
}
vec4 mx_shade(vec3 d) {
    vec4 base = mx_env(d);
    float px = 1.0 / mx_pxrad(mx_ofmt());
    float dist = gx_dist(d);
    float w = gxWidth * 0.0174533 * 0.5;
    float line = 1.0 - smoothstep(w - px, w + px, dist);
    float glow = gxGlow * 0.01 * exp(-max(dist - w, 0.0) / max(gxGlowSize * 0.0174533, 1e-4));
    vec3 q = mm_local(d, axLon, axLat, 0.0);
    vec3 col = gxGrad > 0.5 ? mix(gxColor2.rgb, gxColor.rgb, q.z * 0.5 + 0.5) : gxColor.rgb;
    float op = gxOpacity * 0.01;
    int bm = int(gxBlend + 0.5);
    float a = clamp(line + glow, 0.0, 1.0) * op;
    vec3 lc = col * (line + glow);
    if (bm == 0) return vec4(base.rgb + lc * op, max(base.a, a));
    if (bm == 1) return vec4(base.rgb + lc * op * (1.0 - base.rgb), max(base.a, a));
    if (bm == 2) return vec4(mix(base.rgb, col, line * op) + col * glow * op, max(base.a, a));
    if (bm == 3) return vec4(base.rgb * mix(vec3(1.0), col, line * op), base.a);
    if (bm == 4) return base * clamp(line + glow, 0.0, 1.0) * op + base * (1.0 - op);
    return base * (1.0 - line * op);
}
"""


def graphix():
    p = [E("gxPattern", "Pattern", ["Latitude / Longitude Grid", "Geodesic", "Rings", "Rays", "Dots", "Hexagons",
                                    "Spirals"], 0),
         I("gxDensity", "Density", 12, 1, 96)]
    p += center_params("ax", "Axis", 0, 90) + [
        F("gxWidth", "Line Width (deg)", 0.3, 0.01, 20), C("gxColor", "Color", "#FFFFFF"),
        B("gxGrad", "Gradient", False), vis(C("gxColor2", "Color 2", "#3FA9FF"), "gxGrad", True),
        F("gxGlow", "Glow", 25, 0, 300), F("gxGlowSize", "Glow Size (deg)", 0.5, 0.01, 30),
        F("gxSpin", "Spin Speed (deg/s)", 0, -360, 360), F("gxWobble", "Wobble", 0, 0, 100),
        vis(F("gxTwist", "Spiral Twist", 1.5, -10, 10), "gxPattern", 6),
        E("gxBlend", "Blend", ["Add", "Screen", "Over", "Multiply", "Stencil (Image On Lines)",
                               "Cutout (Image Off Lines)"], 0),
        F("gxOpacity", "Opacity", 100, 0, 100)]
    presets = [
        {"name": "Wireframe Globe", "set": {}},
        {"name": "Geodesic Dome", "set": {"gxPattern": 1, "gxDensity": 3, "gxColor": "#7FE7FF"}},
        {"name": "Neon Rings", "set": {"gxPattern": 2, "gxColor": "#FF3FD2", "gxGlow": 120, "gxAxis": 0}},
        {"name": "Hex Shield", "set": {"gxPattern": 5, "gxDensity": 10, "gxGrad": True}},
        {"name": "Dot Matrix Stencil", "set": {"gxPattern": 4, "gxDensity": 40, "gxBlend": 4, "gxWidth": 1}},
        {"name": "Spiral Vortex", "set": {"gxPattern": 6, "gxDensity": 8, "gxSpin": 20, "gxGlow": 80}},
    ]
    for pr in presets:
        pr["set"].pop("gxAxis", None)
    return mantra("graphix", "MX Mantra Graphix", "Mantra Graphix", "Mantra",
                  "Geometric line graphics drawn on the sphere around any axis: latitude / longitude grid, geodesic"
                  " (icosahedral) lines, rings, rays, dots, hexagons and loxodrome spirals with antialiased width,"
                  " glow, gradient, spin, wobble and six blend modes including stencil and cutout.",
                  p, GRAPHIX, presets)


# ======================================================================== Spherify (flat output)
SPHERIFY = r"""
vec3 mx_map(vec3 d) { return d; }
#define MX_CUSTOM_DIR 1
vec3 mx_odir(vec2 e, int fo) { return mx_dir(e, fo); }          // camera space; the view rotation turns the panorama
// sphere centre (camera space) and radius; sizes are relative to the frame height
vec3 sp_center(int i, float n, out float r) {
    vec3 h = q_hash3(vec3(float(i), spSeed, 3.0));
    vec2 ep = mx_eyepx(3);
    float th = mx_out_t() * ep.y / ep.x;                          // tan of the half vertical view angle
    float asp = ep.x / ep.y;
    int lay = int(spLayout + 0.5);
    float sz = spSize * 0.01, gap = sz * 2.0 * spSpacing * 0.01;
    vec2 c;
    float rs = 1.0;
    if (lay == 0) c = vec2(0.0);
    else if (lay == 1) c = vec2((float(i) - (n - 1.0) * 0.5) * gap, 0.0);
    else if (lay == 2) {
        float cols = ceil(sqrt(n * asp)), rows = ceil(n / cols);
        c = vec2((mod(float(i), cols) - (cols - 1.0) * 0.5) * gap, ((rows - 1.0) * 0.5 - floor(float(i) / cols)) * gap);
    } else { c = (h.xy - 0.5) * 2.0 * vec2(asp - sz, 1.0 - sz); rs = mix(0.5, 1.2, h.z); }
    c += vec2(spOffX, spOffY) * 0.01;
    float D = 4.0;
    r = sz * rs * th * D;
    return vec3(c * th * D, D);
}
#define MX_CUSTOM_SHADE 1
vec4 mx_shade(vec3 d) {
    float n = max(floor(spCount + 0.5), 1.0);
    if (int(spLayout + 0.5) == 0) n = 1.0;
    float best = 1e20; vec3 bn = vec3(0.0); int bid = -1;
    for (int i = 0; i < 16; ++i) {
        if (float(i) >= n) break;
        float r;
        vec3 c = sp_center(i, n, r);
        float b = dot(c, d), h = b * b - dot(c, c) + r * r;
        if (h < 0.0) continue;
        float t = b - sqrt(h);
        if (t > 0.0 && t < best) { best = t; bn = normalize(d * t - c); bid = i; }
    }
    vec4 bg;
    int bgm = int(spBg + 0.5);
    if (bgm == 0) bg = vec4(0.0);
    else if (bgm == 1) bg = vec4(spBgColor.rgb, 1.0);
    else bg = mx_envl(mx_view(d), bgm == 3 ? 2.0 : mx_lod);
    if (bid < 0) return bg;
    int md = int(spMode + 0.5);
    mat3 V = mx_fmt() == 3 ? mat3(1.0) : mx_rot(viewYaw, -viewPitch, viewRoll);
    mat3 R = V * mx_rot(spSpin * 0.0174533 * aurea.time.x + spTurn + float(bid) * spStagger * 0.0174533, spTilt, 0.0);
    float cosi = clamp(-dot(d, bn), 0.0, 1.0);
    // per-sphere footprint: the surface of a sphere of angular radius ar spreads 360 degrees over ~2 ar
    float rr;
    vec3 cc = sp_center(bid, n, rr);
    float ar = asin(clamp(rr / length(cc), 0.0, 1.0));
    float lod = clamp(log2(max(3.14159265 / max(ar, 1e-3) / mx_pxrad(3) * mx_pxrad(mx_fmt()) / sqrt(float(1 + 3 * int(quality + 0.5))), 1.0)), 0.0, 2.0);
    vec3 col;
    if (md == 0) col = mx_envw(R * reflect(d, bn), lod).rgb;
    else if (md == 1) col = mx_envw(R * vec3(bn.x, bn.y, -bn.z), lod).rgb;
    else {
        vec3 td = refract(d, bn, 1.0 / 1.5);
        float rb;
        vec3 c2 = sp_center(bid, n, rb);
        vec3 p = d * best;
        float bb = dot(p - c2, td);
        vec3 p2 = p + td * (-bb + sqrt(max(bb * bb - dot(p - c2, p - c2) + rb * rb, 0.0)));
        vec3 od = refract(td, -normalize(p2 - c2), 1.5);
        if (dot(od, od) < 0.5) od = reflect(td, -normalize(p2 - c2));
        float fr = 0.04 + 0.96 * pow(1.0 - cosi, 5.0);
        col = mix(mx_envw(R * od, lod).rgb, mx_envw(R * reflect(d, bn), lod).rgb, fr);
    }
    float sh = spShade * 0.01;
    vec3 L = normalize(vec3(-0.5, 0.6, -0.6));
    float diff = clamp(dot(bn, L), 0.0, 1.0);
    float spec = pow(clamp(dot(reflect(d, bn), L), 0.0, 1.0), 60.0);
    col = col * mix(1.0, 0.45 + 0.75 * diff, sh) + spec * sh * 0.8;
    col += pow(1.0 - cosi, 3.0) * spRim * 0.01;
    float px = 1.0 / mx_pxrad(3);
    float edge = clamp(cosi / max(px * 2.0 * length(cc) / max(rr, 1e-4), 1e-4), 0.0, 1.0);   // antialiased silhouette
    return mix(bg, vec4(col, 1.0), edge);
}
"""


def spherify():
    p = [E("spMode", "Sphere", ["Mirror Ball (Reflection)", "Globe (Panorama On Surface)", "Crystal Ball (Refraction)"], 1),
         E("spLayout", "Layout", ["Single", "Row", "Grid", "Random"], 0), I("spCount", "Count", 3, 1, 16),
         F("spSize", "Size (% of frame height)", 70, 2, 200), F("spSpacing", "Spacing (%)", 120, 100, 400),
         F("spOffX", "Offset X (%)", 0, -300, 300), F("spOffY", "Offset Y (%)", 0, -300, 300),
         A("spTurn", "Turn", 0), A("spTilt", "Tilt", 15), F("spSpin", "Spin Speed (deg/s)", 15, -360, 360),
         F("spStagger", "Turn Offset Per Sphere (deg)", 40, -360, 360),
         F("spShade", "Shading", 50, 0, 100), F("spRim", "Rim Light", 20, 0, 200),
         E("spBg", "Background", ["Transparent", "Color", "Panorama View", "Blurred Panorama"], 0),
         vis(C("spBgColor", "Background Color", "#101014"), "spBg", 1), I("spSeed", "Random Seed", 1, 0, 9999)]
    presets = [
        {"name": "Spinning Globe", "set": {}},
        {"name": "Mirror Ball", "set": {"spMode": 0, "spSpin": 0}},
        {"name": "Crystal Ball", "set": {"spMode": 2, "spBg": 3}},
        {"name": "Planet Row", "set": {"spLayout": 1, "spCount": 3, "spSize": 40}},
        {"name": "Bubble Grid", "set": {"spLayout": 2, "spCount": 8, "spSize": 22, "spMode": 0}},
        {"name": "Floating Worlds", "set": {"spLayout": 3, "spCount": 7, "spSize": 22, "spBg": 1}},
    ]
    return mantra("spherify", "MX Mantra Spherify", "Mantra Spherify", "Mantra",
                  "Turns a 360 image into spheres in a flat frame: globes with the panorama on their surface, mirror"
                  " balls reflecting it or crystal balls refracting it; single, row, grid or random layouts, turn,"
                  " tilt, spin, shading, rim light and transparent, colour or panorama backgrounds.",
                  p, SPHERIFY, presets, out_format="force")


# ======================================================================== Globe Preview (flat output)
GLOBE = r"""
vec3 mx_map(vec3 d) { return d; }
#define MX_CUSTOM_DIR 1
vec3 mx_odir(vec2 e, int fo) {
    vec2 ep = mx_eyepx(fo);
    vec2 p = (e - 0.5) * vec2(2.0, -2.0 * ep.y / ep.x);        // x in -1..1
    int pj = int(gpProj + 0.5);
    float hf = radians(clamp(viewFov, 1.0, 360.0)) * 0.5;
    vec3 d;
    if (pj == 0) d = normalize(vec3(p * tan(min(hf, 1.55)), 1.0));
    else if (pj == 1 || pj == 2) {
        float r = length(p);
        float th = pj == 1 ? r * hf : 2.0 * atan(r * tan(min(hf, 3.1) * 0.5));
        if (th > 3.14159265) return vec3(0.0);
        vec2 u = r > 1e-6 ? p / r : vec2(0.0);
        d = vec3(u * sin(th), cos(th));
    } else if (pj == 3) {
        float r = length(p);
        if (r > 1.0) return vec3(0.0);
        vec3 nn = vec3(p, -sqrt(1.0 - r * r));
        d = reflect(vec3(0.0, 0.0, 1.0), nn);
    } else {
        vec2 u = e;
        d = mx_lonlat((u.x - 0.5) * 6.2831853, (0.5 - u.y) * 3.14159265);
    }
    return mx_rot(viewYaw, -viewPitch, viewRoll) * d;
}
#define MX_CUSTOM_SHADE 1
vec4 mx_shade(vec3 d) {
    vec4 c = mx_env(d);
    if (gpGrid > 0.5) {
        float lon = atan(d.x, d.z), lat = asin(clamp(d.y, -1.0, 1.0));
        float px = 1.5 / mx_pxrad(mx_fmt());
        float st = 0.2617994;
        float dl = min(abs(fract(lon / st + 0.5) - 0.5) * st * cos(lat), abs(fract(lat / st + 0.5) - 0.5) * st);
        float ln = 1.0 - smoothstep(px * 0.5, px, dl);
        float hz = 1.0 - smoothstep(px, px * 2.0, abs(lat));
        c.rgb = mix(c.rgb, gpGridColor.rgb, ln * 0.6);
        c.rgb = mix(c.rgb, vec3(1.0, 0.35, 0.2), hz * gpHorizon);
        c.a = max(c.a, ln * 0.6);
    }
    return c;
}
"""


def globe_preview():
    p = [E("gpProj", "Projection", ["Rectilinear", "Fisheye (Equidistant)", "Little Planet (Stereographic)",
                                    "Mirror Ball", "Equirectangular (Rotated)"], 0),
         B("gpGrid", "Show 15 deg Grid", False), vis(C("gpGridColor", "Grid Color", "#FFFFFF"), "gpGrid", True),
         vis(F("gpHorizon", "Horizon Line", 1, 0, 1), "gpGrid", True)]
    presets = [
        {"name": "Front View", "set": {}},
        {"name": "Little Planet", "set": {"gpProj": 2, "viewPitch": -90, "viewFov": 300}},
        {"name": "Fisheye 180", "set": {"gpProj": 1, "viewFov": 180}},
        {"name": "Mirror Ball", "set": {"gpProj": 3}},
        {"name": "Look Up", "set": {"viewPitch": 70, "viewFov": 110}},
        {"name": "Grid Check", "set": {"gpGrid": True, "viewFov": 120}},
    ]
    return mantra("globe-preview", "MX Mantra Globe Preview", "Mantra Globe Preview", "Mantra",
                  "Views a 360 image in a flat frame: rectilinear camera, equidistant fisheye, little planet"
                  " (stereographic), mirror ball or rotated equirectangular, with yaw, pitch, roll and field of view"
                  " and an optional 15 degree grid with the horizon.", p, GLOBE, presets, out_format="force")


EFFECTS += [mobius_transform(), mobius_raw(), mobius_twirl(), mirrors(), repeater(), escher_droste(), hyperbolix(),
            turbulence(), circular_waves(), meridian_waves(), stretcher(), magnifying_glass(), chrome_spheres(),
            primitivz(), graphix(), spherify(), globe_preview()]
