"""MX Flux (independent counterpart of the Mettle Flux volumetric fractal generator).

A pixel shader cannot splat chaos-game points, so the fractal flame is rendered as a field instead: every sample of
a ray-marched volume runs an iterated function system backwards (a kaleidoscopic fold, a mutation from the classic
flame variation set, rotation, shear and scale per iteration) and turns the resulting distance estimate into a glowing
filament density. Colour comes from the orbit (trap, fold history, iteration, position or height) through a palette or
a custom gradient.

Volume     form (flame fold, sponge, tetra, octa, mandel fold, spiral), iterations, scale, offset, rotation, shear,
           two mutations with amounts and alternation, outer symmetry (mirror, radial, octahedral), evolution with
           speed, core size, filament width, bounds and volume rotation / spin.
Force      a shape (sphere, box, torus, cylinder, octahedron, layer alpha extrusion) that contains, excludes or shells
field      the fractal and can attract its space toward the surface.
Light      self emission, ambient, a key light (direction or a linked comp light) with single scattering, ray-marched
           shadows and forward scattering, a fill light; exposure, saturation and contrast.
Camera     the comp camera (shader3d: the volume sits at a linked null or the comp centre) or a built-in orbit camera.
Render     full, half or quarter resolution march with jitter and an edge-aware upsample, multi-scale bloom and
           composite over, add, behind or alone.
"""
from lib import F, I, A, C, B, E, LY, LI, GR, vis, visall
from px_common import PX, fx, G
from qlib import gauss_hv

EFFECTS = []

FORMS = ["Flame Fold", "Sponge", "Tetra Flame", "Octa Flame", "Mandel Fold", "Spiral Flame", "Kali Inversion"]
MUTATIONS = ["None", "Sinusoidal", "Spherical", "Swirl", "Horseshoe", "Polar", "Handkerchief", "Heart", "Disc",
             "Spiral", "Hyperbolic", "Diamond", "Julia", "Bent", "Waves", "Fisheye", "Exponential", "Power",
             "Cosine", "Bubble", "Cylinder", "Tangent", "Twist", "Box Fold"]
PALETTES = ["Custom Gradient", "Nebula", "Fire", "Ice", "Electric", "Aurora", "Gold", "Toxic", "Spectrum", "Mono",
            "Sunset", "Deep Sea"]

FLUX = PX + r"""
// ---- MX Flux ----
const int FL_MAX_IT = 24;
mat3 fl_rx(float a) { float c = cos(a), s = sin(a); return mat3(1.0, 0.0, 0.0, 0.0, c, s, 0.0, -s, c); }
mat3 fl_ry(float a) { float c = cos(a), s = sin(a); return mat3(c, 0.0, -s, 0.0, 1.0, 0.0, s, 0.0, c); }
mat3 fl_rz(float a) { float c = cos(a), s = sin(a); return mat3(c, s, 0.0, -s, c, 0.0, 0.0, 0.0, 1.0); }

// per-pixel constants (set once in aurea_main)
mat3 fl_M;            // per-iteration rotation * shear
vec3 fl_off;          // per-iteration offset
float fl_sc;          // per-iteration scale
mat3 fl_V;            // volume rotation (local <- world, y up)
float fl_t;           // time

void fl_setup() {
    fl_t = aurea.time.x;
    float ev = evolution + evoSpeed * 0.0174533 * fl_t;
    vec3 r = vec3(itRotX, itRotY, itRotZ) + evoAmount * 0.01 * vec3(sin(ev), sin(ev * 1.31 + 1.7), sin(ev * 0.77 + 4.1)) * 0.6;
    mat3 sh = mat3(1.0, shearYX, shearZX, shearXY, 1.0, shearZY, shearXZ, shearYZ, 1.0);
    fl_M = fl_rz(r.z) * fl_rx(r.x) * fl_ry(r.y) * sh;
    fl_off = vec3(offX, offY, offZ) + evoAmount * 0.01 * 0.25 * vec3(sin(ev * 0.9 + 2.3), sin(ev * 1.13), sin(ev * 0.61 + 0.7));
    fl_sc = itScale;
    float sp = spinSpeed * 0.0174533 * fl_t;
    fl_V = transpose(fl_rz(volRotZ) * fl_rx(volRotX) * fl_ry(volRotY + sp));
}

// ---- mutations (3D adaptations of the classic flame variations; theta measured in the xz plane) ----
vec3 fl_mut(vec3 z, int m) {
    float r2 = dot(z, z) + 1e-6, r = sqrt(r2);
    float rh = length(z.xz) + 1e-6;
    float th = atan(z.x, z.z);
    const float PI = 3.14159265;
    if (m == 1) return sin(z);
    if (m == 2) return z / r2;
    if (m == 3) { float s = sin(r2), c = cos(r2); return vec3(z.x * c - z.z * s, z.y, z.x * s + z.z * c); }
    if (m == 4) return vec3((z.x - z.z) * (z.x + z.z) / rh, z.y, 2.0 * z.x * z.z / rh);
    if (m == 5) return vec3(th / PI, z.y, rh - 1.0);
    if (m == 6) return vec3(rh * sin(th + rh), z.y, rh * cos(th - rh));
    if (m == 7) return vec3(rh * sin(th * rh), z.y, -rh * cos(th * rh));
    if (m == 8) return vec3(th / PI * sin(PI * rh), z.y, th / PI * cos(PI * rh));
    if (m == 9) return vec3((cos(th) + sin(rh)) / rh, z.y, (sin(th) - cos(rh)) / rh);
    if (m == 10) return vec3(sin(th) / rh, z.y, rh * cos(th));
    if (m == 11) return vec3(sin(th) * cos(rh), z.y, cos(th) * sin(rh));
    if (m == 12) { float o = z.y > 0.0 ? 0.0 : PI; float sr = sqrt(rh); return vec3(sr * cos(th * 0.5 + o), z.y, sr * sin(th * 0.5 + o)); }
    if (m == 13) return vec3(z.x < 0.0 ? z.x * 2.0 : z.x, z.y, z.z < 0.0 ? z.z * 0.5 : z.z);
    if (m == 14) return z + 0.35 * sin(z.yzx * 3.1);
    if (m == 15) { float k = 2.0 / (r + 1.0); return vec3(z.z, z.y, z.x) * k; }
    if (m == 16) { float e = exp(z.x - 1.0); return vec3(e * cos(PI * z.z), z.y, e * sin(PI * z.z)); }
    if (m == 17) { float p = pow(rh, sin(th)); return vec3(p * cos(th), z.y, p * sin(th)); }
    if (m == 18) return vec3(cos(PI * z.x) * cosh(clamp(z.z, -6.0, 6.0)), z.y, -sin(PI * z.x) * sinh(clamp(z.z, -6.0, 6.0)));
    if (m == 19) return z * 4.0 / (r2 + 4.0);
    if (m == 20) return vec3(sin(z.x), z.y, z.z);
    if (m == 21) return vec3(sin(z.x) / max(abs(cos(z.z)), 0.05) * sign(cos(z.z)), z.y, clamp(tan(z.z), -8.0, 8.0));
    if (m == 22) { float a = z.y * 1.5; float s = sin(a), c = cos(a); return vec3(z.x * c - z.z * s, z.y, z.x * s + z.z * c); }
    if (m == 23) { vec3 q = clamp(z, -1.0, 1.0) * 2.0 - z; float q2 = dot(q, q); return q2 < 0.25 ? q * 4.0 : (q2 < 1.0 ? q / q2 : q); }
    return z;
}

// ---- outer symmetry (applied once to the sample point) ----
vec3 fl_sym(vec3 p) {
    int s = int(symMode + 0.5);
    if (s == 1) p.x = abs(p.x);
    else if (s == 2) p = abs(p);
    else if (s == 3) {
        float n = max(floor(symCount + 0.5), 1.0);
        float a = 3.14159265 / n;
        float ph = atan(p.x, p.z);
        ph = mod(ph + a, 2.0 * a) - a;
        if (symMirror > 0.5) ph = abs(ph);
        float rh = length(p.xz);
        p.xz = rh * vec2(sin(ph), cos(ph));
    } else if (s == 4) {
        p = abs(p);
        if (p.x < p.y) p.xy = p.yx;
        if (p.x < p.z) p.xz = p.zx;
        if (p.y < p.z) p.yz = p.zy;
    }
    return p;
}

// ---- force field ----
float fl_ffsdf(vec3 p) {
    int s = int(ffShape + 0.5);
    float R = ffSize * 0.01;
    vec3 q = transpose(fl_rz(ffRotZ) * fl_rx(ffRotX) * fl_ry(ffRotY)) * (p - vec3(ffX, ffY, ffZ) * 0.01);
    if (s == 1) return length(q) - R;
    if (s == 2) { vec3 d = abs(q) - vec3(R * 0.8); return length(max(d, 0.0)) + min(max(d.x, max(d.y, d.z)), 0.0); }
    if (s == 3) { vec2 t = vec2(length(q.xz) - R * 0.75, q.y); return length(t) - R * ffThick * 0.01; }
    if (s == 4) { vec2 d = abs(vec2(length(q.xz), q.y)) - vec2(R * 0.6, R); return min(max(d.x, d.y), 0.0) + length(max(d, 0.0)); }
    if (s == 5) { vec3 a = abs(q); return (a.x + a.y + a.z - R * 1.2) * 0.57735; }
    if (s == 6) {
        // extruded alpha of a layer, laid on the volume's xy plane (the volume diameter spans the comp height)
        vec2 c = vec2(0.5) + vec2(q.x, -q.y) * (0.5 / max(R, 1e-3)) * vec2(aurea.comp.y / aurea.comp.x, 1.0);
        float al = 0.0;
        if (ffLayer_connected && c.x > 0.0 && c.y > 0.0 && c.x < 1.0 && c.y < 1.0) al = texture(ffLayer, c).a;
        float d2 = (0.5 - al) * 0.25 * R;
        return max(d2, abs(q.z) - R * ffThick * 0.01);
    }
    return 1e3;
}
vec3 fl_ffgrad(vec3 p) {
    vec2 e = vec2(0.01, 0.0);
    return normalize(vec3(fl_ffsdf(p + e.xyy) - fl_ffsdf(p - e.xyy), fl_ffsdf(p + e.yxy) - fl_ffsdf(p - e.yxy),
                          fl_ffsdf(p + e.yyx) - fl_ffsdf(p - e.yyx)) + 1e-6);
}

float fl_w = 0.01;      // effective filament width (local units), set per ray from the step size
float fl_wk = 1.0;      // energy correction when the width was widened to the step size

float fl_trap(vec3 z) {
    vec3 c = vec3(trapX, trapY, trapZ);
    float R = trapRadius;
    int tt = int(trapType + 0.5);
    vec3 q = z - c;
    if (tt == 0) return length(vec2(length(q.xz) - R, q.y));       // ring
    if (tt == 1) return length(q.xz);                                // line along y
    if (tt == 2) return abs(q.y);                                    // plane
    if (tt == 3) return abs(length(q) - R);                          // spherical shell
    return length(q);                                                // point
}

// ---- the fractal field: density at p (volume-local), colour coordinate ct ----
float fl_field(vec3 p, out float ct) {
    float ffw = 1.0;
    int ffm = int(ffMode + 0.5);
    if (int(ffShape + 0.5) > 0) {
        float sd = fl_ffsdf(p);
        if (ffAttract != 0.0) { p -= fl_ffgrad(p) * sd * ffAttract * 0.01; sd = fl_ffsdf(p); }
        float so = max(ffSoft * 0.01, 1e-3);
        if (ffm == 0) ffw = 1.0 - smoothstep(-so, so, sd);
        else if (ffm == 1) ffw = smoothstep(-so, so, sd);
        else ffw = exp(-abs(sd) / so);
        ffw = mix(1.0, ffw, ffStrength * 0.01);
        if (ffw < 0.002) { ct = 0.0; return 0.0; }
    }
    float zk = fracZoom * 0.01;
    vec3 z = fl_sym(p) * zk;
    float s = zk;                          // |dz/dp|: turns distances in z back into volume units
    float dens = 0.0, cacc = 0.0, cidx = 0.5, wl = 1.0, trapMin = 1e9, dacc = 0.0, facc = 0.0, fwl = 1.0, Lp = 0.0, cacf = 0.0;
    int fm = int(form + 0.5);
    int n = int(iterations + 0.5);
    int st = int(startIter + 0.5);
    int ma = int(mutA + 0.5), mb = int(mutB + 0.5);
    int sm = int(structure + 0.5);
    float cb = colorBlend * 0.01;
    float glw = filGlow * 0.01;
    for (int i = 0; i < FL_MAX_IT; ++i) {
        if (i >= n) break;
        float br = 0.0;                    // which branch of the fold this point took (0..1): the flame colour index
        if (fm == 0) { br = (float(z.x < 0.0) + 2.0 * float(z.y < 0.0) + 4.0 * float(z.z < 0.0)) / 7.0; z = abs(z); }
        else if (fm == 1) {
            z = abs(z);
            if (z.x < z.y) { z.xy = z.yx; br += 0.5; }
            if (z.x < z.z) { z.xz = z.zx; br += 0.3; }
            if (z.y < z.z) { z.yz = z.zy; br += 0.2; }
        } else if (fm == 2) {
            if (z.x + z.y < 0.0) { z.xy = -z.yx; br += 0.5; }
            if (z.x + z.z < 0.0) { z.xz = -z.zx; br += 0.3; }
            if (z.y + z.z < 0.0) { z.zy = -z.yz; br += 0.2; }
        } else if (fm == 3) {
            br = (float(z.x < 0.0) + float(z.y < 0.0) + float(z.z < 0.0)) / 6.0;
            z = abs(z);
            if (z.x < z.y) { z.xy = z.yx; br += 0.25; }
            if (z.x < z.z) { z.xz = z.zx; br += 0.15; }
            if (z.y < z.z) { z.yz = z.zy; br += 0.1; }
        } else if (fm == 4) {
            vec3 q = clamp(z, -1.0, 1.0) * 2.0 - z;
            br = (float(abs(z.x) > 1.0) + float(abs(z.y) > 1.0) + float(abs(z.z) > 1.0)) / 4.0;
            z = q;
            float q2 = dot(z, z);
            if (q2 < 0.25) { z *= 4.0; s *= 4.0; br += 0.25; } else if (q2 < 1.0) { z /= q2; s /= q2; br += 0.12; }
        } else if (fm == 6) {
            br = (float(z.x < 0.0) + 2.0 * float(z.y < 0.0) + 4.0 * float(z.z < 0.0)) / 7.0;
            float q2 = max(dot(z, z), 1e-4);
            z = abs(z) / q2;
            s /= q2;
        } else {
            float sn = max(floor(spiralArms + 0.5), 1.0);
            float a = 3.14159265 / sn;
            float ph = atan(z.x, z.z);
            float k = floor((ph + a) / (2.0 * a));
            br = fract(k / sn);
            ph -= k * 2.0 * a;
            z.xz = length(z.xz) * vec2(sin(ph), cos(ph));
            if (z.y < 0.0) { z.y = -z.y; br = fract(br + 0.5); }
        }
        cidx = mix(cidx, br, cb);
        if (ma > 0) z = mix(z, fl_mut(z, ma), mutAmtA * 0.01);
        if (mb > 0 && (mutAlt < 0.5 || (i & 1) == 1)) z = mix(z, fl_mut(z, mb), mutAmtB * 0.01);
        z = fl_M * z;
        if (fm == 4) { z = z * fl_sc + p * zk * offMandel; s *= abs(fl_sc); }
        else if (fm == 6) { z = z * (kaliScale * 0.01) - fl_off * kaliOff * 0.01; s *= kaliScale * 0.01; }
        else { z = z * fl_sc - fl_off * (fl_sc - 1.0); s *= abs(fl_sc); }
        if (sm == 2) {                      // flow: how much the orbit radius changes per iteration
            float Ln = fm == 6 ? length(z) : log(max(length(z), 1e-6));
            float dl = fm == 6 ? Ln - Lp : (Ln - Lp - log(max(abs(fl_sc), 1e-3))) * 3.0;
            if (i > 0) { facc += abs(dl) * fwl; cacf += cidx * abs(dl) * fwl; }
            fwl *= detailFalloff * 0.01;
            Lp = Ln;
        }
        if (sm == 0 && i + 1 >= st) {
            float dt = fl_trap(z) / s;     // distance to this level's trap copy, in volume units
            trapMin = min(trapMin, dt);
            float c = (exp(-dt / fl_w) * fl_wk + glw * exp(-dt / (fl_w * 4.0)) * 0.25 * fl_wk) * wl;
            dens += c; cacc += c * cidx; dacc += c * float(i) / float(max(n - 1, 1));
            wl *= detailFalloff * 0.01;
        }
        if (dot(z, z) > 1e8) break;
    }
    if (sm == 1) {                          // dust: distance estimate to the attractor
        float de = (length(z) - coreSize * 0.01) / max(s, 1e-6);
        dens = exp(-max(de, 0.0) / fl_w) * fl_wk * (de < 0.0 ? 1.0 + coreGlow * 0.01 : 1.0);
        cacc = cidx * dens; dacc = dens;
    }
    if (sm == 2) {
        float a = facc * flowGain * 0.01 / max(float(n - 1), 1.0);
        dens = pow(max(a - flowCut * 0.01, 0.0), max(flowSharp, 0.2)) * 4.0;
        cacc = cacf / max(facc, 1e-6) * dens; dacc = clamp(a, 0.0, 1.0) * dens;
    }
    int cm = int(colorMode + 0.5);
    float dd = max(dens, 1e-6);
    if (cm == 0) ct = cacc / dd;
    else if (cm == 1) ct = trapMin * 8.0;
    else if (cm == 2) ct = dacc / dd;
    else if (cm == 3) ct = length(p) * 0.7;
    else if (cm == 4) ct = p.y * 0.5 + 0.5;
    else ct = 0.0;
    float b = max(bound, 0.1);
    dens *= 1.0 - smoothstep(b * 0.75, b, length(p));
    return dens * ffw;
}

vec3 fl_pal(float t) {
    int pl = int(palette + 0.5);
    t = fract(t);
    if (pl == 0) return colorGrad(t).rgb;
    vec3 a, b, c, d;
    if (pl == 1) { a = vec3(0.45, 0.25, 0.55); b = vec3(0.45, 0.35, 0.45); c = vec3(1.0, 1.0, 1.0); d = vec3(0.0, 0.15, 0.45); }
    else if (pl == 2) { a = vec3(0.6, 0.3, 0.1); b = vec3(0.5, 0.35, 0.15); c = vec3(1.0, 1.0, 1.0); d = vec3(0.0, 0.08, 0.18); }
    else if (pl == 3) { a = vec3(0.35, 0.55, 0.75); b = vec3(0.3, 0.35, 0.3); c = vec3(1.0, 1.0, 1.0); d = vec3(0.1, 0.12, 0.15); }
    else if (pl == 4) { a = vec3(0.4, 0.4, 0.7); b = vec3(0.5, 0.5, 0.35); c = vec3(1.0, 1.0, 0.5); d = vec3(0.8, 0.9, 0.3); }
    else if (pl == 5) { a = vec3(0.3, 0.55, 0.45); b = vec3(0.3, 0.4, 0.35); c = vec3(1.0, 1.0, 1.0); d = vec3(0.35, 0.05, 0.6); }
    else if (pl == 6) { a = vec3(0.6, 0.45, 0.2); b = vec3(0.4, 0.33, 0.2); c = vec3(1.0, 1.0, 1.0); d = vec3(0.0, 0.05, 0.12); }
    else if (pl == 7) { a = vec3(0.35, 0.6, 0.2); b = vec3(0.35, 0.4, 0.2); c = vec3(1.0, 1.0, 1.0); d = vec3(0.55, 0.4, 0.7); }
    else if (pl == 8) { a = vec3(0.5); b = vec3(0.5); c = vec3(1.0); d = vec3(0.0, 0.33, 0.67); }
    else if (pl == 9) { a = vec3(0.5); b = vec3(0.45); c = vec3(1.0); d = vec3(0.0); }
    else if (pl == 10) { a = vec3(0.6, 0.35, 0.4); b = vec3(0.4, 0.3, 0.3); c = vec3(1.0, 1.0, 1.0); d = vec3(0.0, 0.1, 0.25); }
    else { a = vec3(0.15, 0.4, 0.55); b = vec3(0.15, 0.35, 0.4); c = vec3(1.0, 1.0, 1.0); d = vec3(0.3, 0.25, 0.2); }
    return clamp(a + b * cos(6.2831853 * (c * t + d)), 0.0, 4.0);
}
vec3 fl_color(float ct) {
    if (int(colorMode + 0.5) == 5) return solidColor.rgb;
    vec3 c = fl_pal(ct * colorCycles + colorOffset * 0.01 + colorSpeed * 0.01 * fl_t);
    float l = dot(c, vec3(0.2126, 0.7152, 0.0722));
    return max(mix(vec3(l), c, saturation * 0.01), 0.0);
}

// ---- camera ----
vec3 fl_center() { return aurea_layer_valid(centerNull) ? aurea_layer_position(centerNull) : vec3(aurea.comp.xy * 0.5, 0.0); }
float fl_size() { return max(volSize, 1.0); }
// ray in volume-local space (y up, unit = volume radius)
void fl_ray(vec2 uv, out vec3 ro, out vec3 rd) {
    if (int(camMode + 0.5) == 0) {
        vec3 wo, wd;
        aurea_ray(uv, wo, wd);
        vec3 c = fl_center();
        vec3 o = (wo - c) / fl_size();
        o.y = -o.y; wd.y = -wd.y;               // comp y is down
        ro = fl_V * o; rd = normalize(fl_V * wd);
    } else {
        vec2 px = aurea_comp_px(uv);
        float tf = tan(radians(clamp(camFov, 1.0, 170.0)) * 0.5);
        vec2 n = (px - aurea.comp.xy * 0.5) / (aurea.comp.y * 0.5) * tf;
        float yaw = camYaw + camOrbit * 0.0174533 * fl_t, pit = camPitch;
        mat3 R = fl_ry(-yaw) * fl_rx(-pit);
        vec3 o = R * vec3(0.0, 0.0, -max(camDist, 0.2));
        vec3 d = R * normalize(vec3(n.x, -n.y, 1.0));
        ro = fl_V * o; rd = normalize(fl_V * d);
    }
}
vec3 fl_keydir(vec3 p) {                           // direction toward the key light, local space
    if (int(keyMode + 0.5) == 2 && aurea_layer_valid(keyLayer)) {
        vec3 lp = (aurea_layer_position(keyLayer) - fl_center()) / fl_size();
        lp.y = -lp.y;
        return normalize(fl_V * lp - p);
    }
    vec3 d = vec3(cos(keyPitch) * sin(keyYaw), sin(keyPitch), -cos(keyPitch) * cos(keyYaw));
    return normalize(fl_V * d);
}
float fl_hg(float c, float g) { float g2 = g * g; return (1.0 - g2) / (4.0 * 3.14159265 * pow(max(1.0 + g2 - 2.0 * g * c, 1e-4), 1.5)); }

vec4 fl_march(vec2 uv) {
    fl_setup();
    vec3 ro, rd;
    fl_ray(uv, ro, rd);
    float b = max(bound, 0.1);
    float bb = dot(ro, rd), cc = dot(ro, ro) - b * b, h = bb * bb - cc;
    if (h <= 0.0) return vec4(0.0);
    float t0 = max(-bb - sqrt(h), 0.0), t1 = -bb + sqrt(h);
    if (t1 <= 0.0) return vec4(0.0);
    int q = int(quality + 0.5);
    int steps = q == 0 ? 40 : (q == 1 ? 80 : (q == 2 ? 140 : 220));
    float dt = (t1 - t0) / float(steps);
    fl_w = max(filament * 0.0005, 1e-5);
    float wmin = dt * 0.25;
    fl_wk = fl_w < wmin ? fl_w / wmin : 1.0;          // widen sub-step filaments but keep their brightness
    fl_w = max(fl_w, wmin);
    vec2 fc = gl_FragCoord.xy;
    float jit = fract(52.9829189 * fract(dot(fc, vec2(0.06711056, 0.00583715))) + fl_t * 0.61803399 * float(jitterAnim > 0.5));
    float t = t0 + dt * jit;
    float T = 1.0;
    vec3 acc = vec3(0.0);
    int km = int(keyMode + 0.5);
    int ss = int(shadowSteps + 0.5);
    float dens = density * 0.1;
    float absorb = absorption * 0.01;
    vec3 kc = keyColor.rgb * keyIntensity * 0.01;
    vec3 fdir = normalize(fl_V * vec3(cos(fillPitch) * sin(fillYaw), sin(fillPitch), -cos(fillPitch) * cos(fillYaw)));
    for (int i = 0; i < 220; ++i) {
        if (i >= steps || T < 0.004) break;
        vec3 p = ro + rd * t;
        float ct;
        float d = fl_field(p, ct) * dens;
        if (d > 1e-4) {
            vec3 col = fl_color(ct);
            vec3 L = col * (emission * 0.01 + ambient * 0.01);
            if (km > 0) {
                vec3 ld = fl_keydir(p);
                float od = 0.0;
                float sl = shadowLength * 0.01 * b / max(float(ss), 1.0);
                for (int k = 1; k <= 8; ++k) {
                    if (k > ss) break;
                    float c2;
                    od += fl_field(p + ld * sl * float(k), c2) * dens * sl;
                }
                float Tl = exp(-od * shadowDensity * 0.01 * 6.0);
                float ph = fl_hg(dot(rd, ld), scatterG * 0.01) * 4.0 * 3.14159265;
                L += mix(vec3(1.0), col, albedoTint * 0.01) * kc * Tl * ph;
            }
            if (fillIntensity > 0.0) L += col * fillColor.rgb * fillIntensity * 0.01 * (0.5 + 0.5 * dot(rd, -fdir));
            float a = 1.0 - exp(-d * dt * 4.0 * absorb);
            acc += T * L * d * dt * 4.0;
            T *= 1.0 - a;
        }
        t += dt;
    }
    vec3 c = acc * exp2(exposure);
    c = pow(max(c, 0.0), vec3(1.0 / max(contrast * 0.01, 0.1)));
    if (toneMap > 0.5) {                            // filmic shoulder: keeps the cores coloured instead of clipping
        float pk = max(c.r, max(c.g, c.b));
        float nk = (1.0 - exp(-pk * 1.2)) / 1.2 * 1.25;
        c *= pk > 1e-5 ? nk / pk : 1.0;
    }
    float al = clamp(max(1.0 - T, max(c.r, max(c.g, c.b)) * glowAlpha * 0.01), 0.0, 1.0);
    return vec4(c, al);
}
"""


def vol_pass(res):
    return FLUX + f"""
vec4 aurea_main(vec2 uv) {{
    if (int(renderRes + 0.5) != {res}) return vec4(0.0);
    return fl_march(uv);
}}
"""


FINAL = FLUX + r"""
// edge-aware 3x3 tent upsample of the low resolution volume
vec4 fl_up(sampler2D s, vec2 uv) {
    vec2 tx = 1.0 / vec2(textureSize(s, 0));
    vec4 c0 = texture(s, uv);
    vec4 acc = c0 * 4.0;
    float ws = 4.0;
    for (int j = -1; j <= 1; ++j) for (int i = -1; i <= 1; ++i) {
        if (i == 0 && j == 0) continue;
        vec4 c = texture(s, uv + vec2(float(i), float(j)) * tx);
        float w = (i == 0 || j == 0 ? 2.0 : 1.0) * exp(-abs(c.a - c0.a) * 6.0);
        acc += c * w; ws += w;
    }
    return acc / ws;
}
vec4 aurea_main(vec2 uv) {
    vec4 base = texture(aurea_source, uv);
    int r = int(renderRes + 0.5);
    vec4 v = r == 0 ? mix(texture(flv, uv), fl_up(flv, uv), smoothNoise * 0.01) : (r == 1 ? fl_up(flh, uv) : fl_up(flq, uv));
    vec3 bl = (texture(flb1v, uv).rgb * 0.6 + texture(flb2v, uv).rgb * 0.4) * bloom * 0.01;
    v.rgb += bl * bloomColor.rgb;
    v.a = clamp(max(v.a, dot(bl, vec3(0.3333)) * glowAlpha * 0.01), 0.0, 1.0);
    int cm = int(compMode + 0.5);
    if (cm == 0) return v + base * (1.0 - v.a);
    if (cm == 1) return vec4(base.rgb + v.rgb, max(base.a, v.a));
    if (cm == 2) return base + v * (1.0 - base.a);
    return v;
}
"""


def flux_graph():
    g = G()
    g.add(vol_pass(0), "flv", 1.0)
    g.add(vol_pass(1), "flh", 0.5)
    g.add(vol_pass(2), "flq", 0.25)
    pick = PX + r"""
vec4 aurea_main(vec2 uv) {
    int r = int(renderRes + 0.5);
    vec4 v = r == 0 ? texture(flv, uv) : (r == 1 ? texture(flh, uv) : texture(flq, uv));
    float l = max(v.r, max(v.g, v.b));
    return v * smoothstep(bloomThreshold * 0.01, bloomThreshold * 0.01 + 0.5, l);
}
"""
    g.add(pick, "flbs", 0.25, ["flv", "flh", "flq"])
    b1 = gauss_hv(g, "flb1", "flbs", "bloomRadius * 0.35", 0.25)
    b2 = gauss_hv(g, "flb2", b1, "bloomRadius", 0.125, src_scale=0.25)
    return g.final(FINAL, ["flv", "flh", "flq", b1, b2])


def flux():
    p = []
    # form
    p += [E("form", "Form", FORMS, 6), I("iterations", "Iterations", 7, 1, 24),
          F("itScale", "Scale", 2.2, -4, 4), F("fracZoom", "Fractal Zoom (%)", 150, 5, 1000),
          vis(I("spiralArms", "Spiral Arms", 5, 1, 16), "form", 5),
          A("itRotX", "Rotation X", 18), A("itRotY", "Rotation Y", 32), A("itRotZ", "Rotation Z", 8),
          F("offX", "Offset X", 1.0, -4, 4), F("offY", "Offset Y", 1.0, -4, 4), F("offZ", "Offset Z", 1.0, -4, 4),
          vis(F("offMandel", "Mandel Offset", 1.0, -3, 3), "form", 4),
          vis(F("kaliScale", "Inversion Scale (%)", 100, 10, 400), "form", 6),
          vis(F("kaliOff", "Inversion Offset (%)", 55, -200, 200), "form", 6),
          F("shearXY", "Shear XY", 0, -2, 2), F("shearXZ", "Shear XZ", 0, -2, 2), F("shearYX", "Shear YX", 0, -2, 2),
          F("shearYZ", "Shear YZ", 0, -2, 2), F("shearZX", "Shear ZX", 0, -2, 2), F("shearZY", "Shear ZY", 0, -2, 2)]
    # mutations
    p += [E("mutA", "Mutation A", MUTATIONS, 3), F("mutAmtA", "Mutation A Amount (%)", 40, 0, 100),
          E("mutB", "Mutation B", MUTATIONS, 0), F("mutAmtB", "Mutation B Amount (%)", 50, 0, 100),
          B("mutAlt", "Mutation B On Alternate Iterations", False)]
    # symmetry and evolution
    p += [E("symMode", "Symmetry", ["None", "Mirror X", "Mirror XYZ", "Radial", "Octahedral"], 0),
          vis(I("symCount", "Radial Copies", 6, 1, 32), "symMode", 3), vis(B("symMirror", "Radial Mirror", True), "symMode", 3),
          A("evolution", "Evolution", 0), F("evoSpeed", "Evolution Speed (deg/s)", 20, -720, 720),
          F("evoAmount", "Evolution Amount (%)", 40, 0, 200)]
    # field shaping
    p += [E("structure", "Structure", ["Filaments (Orbit Traps)", "Dust (Distance Estimate)", "Flow (Orbit Change)"], 2),
          vis(F("flowGain", "Flow Gain (%)", 100, 0, 2000), "structure", 2),
          vis(F("flowCut", "Flow Threshold (%)", 20, 0, 500), "structure", 2),
          vis(F("flowSharp", "Flow Sharpness", 3, 0.2, 12), "structure", 2),
          E("trapType", "Filament Shape", ["Ring", "Line", "Plane", "Shell", "Point"], 0),
          F("trapRadius", "Filament Ring Radius", 0.6, 0, 4),
          F("trapX", "Filament Center X", 0, -3, 3), F("trapY", "Filament Center Y", 0, -3, 3),
          F("trapZ", "Filament Center Z", 0, -3, 3),
          I("startIter", "Start Iteration", 1, 1, 24), F("detailFalloff", "Detail Falloff (%)", 70, 10, 150),
          F("filament", "Filament Width", 6, 0.1, 200), F("filGlow", "Filament Glow (%)", 20, 0, 1000),
          vis(F("coreSize", "Core Size (%)", 100, 0, 400), "structure", 1),
          vis(F("coreGlow", "Core Glow (%)", 0, 0, 400), "structure", 1),
          F("bound", "Bounds (volume radii)", 1.6, 0.2, 6)]
    # volume transform
    p += [LY("centerNull", "Volume Center (3D null)", ("null",)), F("volSize", "Volume Size (px)", 420, 1, 20000),
          A("volRotX", "Volume Rotation X", 0), A("volRotY", "Volume Rotation Y", 0), A("volRotZ", "Volume Rotation Z", 0),
          F("spinSpeed", "Spin Speed (deg/s)", 12, -720, 720)]
    # force field
    p += [E("ffShape", "Force Field Shape", ["None", "Sphere", "Box", "Torus", "Cylinder", "Octahedron", "Layer (Alpha)"], 0)]
    p += ([E("ffMode", "Force Field Mode", ["Contain", "Exclude", "Shell"], 0),
                 F("ffStrength", "Force Field Strength (%)", 100, 0, 100), F("ffSize", "Force Field Size (%)", 90, 1, 400),
                 F("ffSoft", "Force Field Softness (%)", 12, 0.1, 200), F("ffThick", "Thickness (%)", 30, 1, 200),
                 F("ffAttract", "Attract (%)", 0, -100, 100),
                 F("ffX", "Force Field X (%)", 0, -300, 300), F("ffY", "Force Field Y (%)", 0, -300, 300),
                 F("ffZ", "Force Field Z (%)", 0, -300, 300),
                 A("ffRotX", "Force Field Rotation X", 0), A("ffRotY", "Force Field Rotation Y", 0),
                 A("ffRotZ", "Force Field Rotation Z", 0)])
    p += [vis(LI("ffLayer", "Force Field Layer"), "ffShape", 6)]
    # colour
    p += [E("colorMode", "Color By", ["Branch (Flame Color)", "Orbit Trap", "Iteration Depth", "Distance From Center",
                                      "Height", "Solid Color"], 0),
          F("colorBlend", "Branch Color Blend (%)", 50, 0, 100),
          E("palette", "Palette", PALETTES, 1), vis(GR("colorGrad", "Custom Gradient"), "palette", 0),
          vis(C("solidColor", "Solid Color", "#FFB36B"), "colorMode", 5),
          F("colorCycles", "Color Cycles", 1, 0, 20), F("colorOffset", "Color Offset (%)", 0, -100, 100),
          F("colorSpeed", "Color Speed (%/s)", 0, -200, 200), F("saturation", "Saturation (%)", 100, 0, 300)]
    # lighting
    p += [F("density", "Density", 10, 0, 200), F("absorption", "Absorption (%)", 40, 0, 400),
          F("emission", "Emission (%)", 80, 0, 1000), F("ambient", "Ambient (%)", 10, 0, 400),
          E("keyMode", "Key Light", ["Off", "Direction", "Light Layer"], 1),
          vis(LY("keyLayer", "Key Light Layer", ("light", "null")), "keyMode", 2),
          A("keyYaw", "Key Light Yaw", -40), A("keyPitch", "Key Light Pitch", 35),
          C("keyColor", "Key Light Color", "#FFF1DC"), F("keyIntensity", "Key Light Intensity (%)", 120, 0, 2000),
          F("scatterG", "Forward Scattering (%)", 35, -95, 95), F("albedoTint", "Scatter Takes Fractal Color (%)", 70, 0, 100),
          I("shadowSteps", "Shadow Samples", 4, 0, 8), F("shadowLength", "Shadow Length (%)", 60, 1, 300),
          F("shadowDensity", "Shadow Density (%)", 100, 0, 1000),
          F("fillIntensity", "Fill Light Intensity (%)", 20, 0, 1000), C("fillColor", "Fill Light Color", "#7FA8FF"),
          A("fillYaw", "Fill Light Yaw", 140), A("fillPitch", "Fill Light Pitch", -10),
          F("exposure", "Exposure (stops)", 0, -8, 8), F("contrast", "Contrast (%)", 100, 20, 300),
          F("glowAlpha", "Glow Alpha (%)", 60, 0, 100), B("toneMap", "Soft Highlights (Tone Map)", True)]
    # camera
    p += [E("camMode", "Camera", ["Comp Camera", "Built-in Orbit Camera"], 0)]
    p += visall([A("camYaw", "Camera Yaw", 0), A("camPitch", "Camera Pitch", 12), F("camDist", "Camera Distance", 3.6, 0.2, 40),
                 F("camFov", "Camera Field of View", 40, 1, 170), F("camOrbit", "Camera Orbit Speed (deg/s)", 0, -360, 360)],
                "camMode", 1)
    # render
    p += [E("renderRes", "Render Resolution", ["Full", "Half", "Quarter"], 1),
          E("quality", "Ray Steps", ["Draft (40)", "Good (80)", "Best (140)", "Ultra (220)"], 1),
          B("jitterAnim", "Animate Jitter", True), F("smoothNoise", "Smooth Noise (%)", 50, 0, 100),
          F("bloom", "Bloom (%)", 60, 0, 500), F("bloomRadius", "Bloom Radius (px)", 40, 1, 400),
          F("bloomThreshold", "Bloom Threshold (%)", 30, 0, 300), C("bloomColor", "Bloom Tint", "#FFFFFF"),
          E("compMode", "Composite", ["Over Layer", "Add To Layer", "Behind Layer", "Volume Only"], 0)]
    presets = [
        {"name": "Nebula Flame", "set": {}},
        {"name": "Molten Bloom", "set": {"palette": 2, "colorCycles": 1.5, "keyIntensity": 200}},
        {"name": "Iridescent Shell", "set": {"palette": 4, "colorCycles": 2, "bloom": 90}},
        {"name": "Hexa Mandala", "set": {"symMode": 3, "symCount": 6, "palette": 8, "colorCycles": 1.5}},
        {"name": "Toxic Waves", "set": {"mutA": 14, "mutAmtA": 50, "palette": 7, "evoSpeed": 45}},
        {"name": "Fire Spiral", "set": {"symMode": 3, "symCount": 5, "symMirror": False, "palette": 2, "mutA": 6,
                                         "mutAmtA": 35, "colorCycles": 1.5}},
        {"name": "Electric Tetra", "set": {"form": 2, "structure": 0, "palette": 4, "itScale": 2.0, "mutA": 0,
                                            "fracZoom": 110, "filament": 14, "density": 25, "bloom": 140}},
        {"name": "Ice Sponge", "set": {"form": 1, "structure": 1, "itScale": 3.0, "itRotX": 0, "itRotY": 0, "itRotZ": 0,
                                        "evoAmount": 0, "mutA": 0, "palette": 3, "coreGlow": 60}},
        {"name": "Golden Octahedron", "set": {"form": 3, "structure": 1, "itScale": 2.0, "itRotX": 0, "itRotY": 12,
                                               "itRotZ": 6, "evoAmount": 0, "mutA": 0, "coreGlow": 100, "palette": 6}},
        {"name": "Flame Fold Filaments", "set": {"form": 0, "structure": 0, "mutA": 0, "palette": 10, "filament": 10}},
        {"name": "Sphere Contained", "set": {"ffShape": 1, "ffMode": 0, "ffSize": 70, "palette": 11}},
        {"name": "Torus Shell", "set": {"ffShape": 3, "ffMode": 2, "ffSoft": 8, "palette": 1, "density": 20}},
        {"name": "Backlit Smoke", "set": {"keyYaw": 170, "keyPitch": 10, "scatterG": 60, "emission": 10,
                                           "palette": 9, "keyIntensity": 50, "density": 6, "exposure": -1}},
        {"name": "Orbit Camera Showcase", "set": {"camMode": 1, "camOrbit": 20, "palette": 1}},
    ]
    return fx("flux", "MX Flux", "Flux", "Generate",
              "Volumetric 3D fractal flames: an iterated fold, inversion, mutation, rotation, shear and scale field rendered as"
              " orbit-change flow, filaments or dust in a ray-marched volume, with seven forms, 23 mutations, symmetry, evolution, force"
              " field shapes (including a layer's alpha), palettes or a custom gradient, self emission, a key light with"
              " single scattering and shadows, a fill light, the comp camera or a built-in orbit camera, full / half /"
              " quarter renderRes, bloom and composite modes.", p, flux_graph(), kind="shader3d", presets=presets)


EFFECTS += [flux()]
