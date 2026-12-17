"""KX Fractal Noise 3D: After Effects style fractal noise as a lit volume in the comp camera.

Independent implementation (no CROSSPHERE code, presets or assets).

- Noise: 4D value noise (the 4th axis is Evolution, so evolving boils in place instead of sliding; Cycle Evolution
  wraps that axis for seamless loops) with Block / Linear / Soft Linear / Spline interpolation, thirteen fractal
  types (basic, turbulent basic / smooth / sharp, rocky, dynamic, dynamic twist, max, cloudy, swirly, strings, spiky,
  subscale), complexity with fractional octaves, sub influence / scaling / rotation / offset, centre subscale, transform
  (rotation, uniform or per-axis scale, offset, wind), contrast / brightness / invert / overflow (clip, soft clamp, wrap
  back) exactly in the order AE applies them, plus Marble and Wood patterns.
- Geometry: uniform fog (with height falloff), a horizontal layer, sphere, box or cylinder placed by a null or offsets
  with rotation, soft edges eroded by the noise itself (cloud shaped boundaries).
- Light transport: ray marched with jitter; extinction, single scattering with a Henyey-Greenstein lobe, a softening
  term that approximates multiple scattering (several attenuated, flattened lobes), ambient, emission, a key light
  and up to three AE light layers (point, spot with cone and feather, parallel, with falloff) each with marched
  volumetric shadows.
- Obstacles: the 3D scene through scene depth (view rays stop at surfaces; optional screen-space light occlusion for
  shafts behind objects) and an obstacle plane (a layer's alpha on a null) that blocks view and light, with
  transmission (light through the layer tinted by its colour) and softened shadow edges.
- Fade out distance, raytrace resolution full / half / quarter with an edge aware upsample, tone map, composite modes.
"""

from lib import F, I, A, C, B, E, LY, LI, vis, visall
from px_common import PX, fx, G

EFFECTS = []

FRACTALS = ["Basic", "Turbulent Basic", "Turbulent Smooth", "Turbulent Sharp", "Rocky", "Dynamic", "Dynamic Twist",
            "Max", "Cloudy", "Swirly", "Strings", "Spiky", "Subscale"]

VOL = PX + r"""
// ---- KX Fractal Noise 3D ----
float kn_t; vec4 kn_l; mat3 kn_Rg, kn_Rgi, kn_Rn; vec3 kn_c; vec3 kn_sz; vec3 kn_nsc;
mat3 kn_rot(vec3 a) {
    float cx = cos(a.x), sx = sin(a.x), cy = cos(a.y), sy = sin(a.y), cz = cos(a.z), sz = sin(a.z);
    mat3 X = mat3(1.0, 0.0, 0.0, 0.0, cx, sx, 0.0, -sx, cx);
    mat3 Y = mat3(cy, 0.0, -sy, 0.0, 1.0, 0.0, sy, 0.0, cy);
    mat3 Z = mat3(cz, sz, 0.0, -sz, cz, 0.0, 0.0, 0.0, 1.0);
    return Z * Y * X;
}
uint kn_pcg(uint v) { uint s = v * 747796405u + 2891336453u; uint w = ((s >> ((s >> 28u) + 4u)) ^ s) * 277803737u; return (w >> 22u) ^ w; }
float kn_h4(ivec4 c) {
    uint h = kn_pcg(uint(c.x) + kn_pcg(uint(c.y) + kn_pcg(uint(c.z) + kn_pcg(uint(c.w) + uint(seed) * 1013u))));
    return float(h) * (1.0 / 4294967295.0);
}
int kn_wrap(int w) { if (cycleEvo < 0.5) return w; int n = max(int(cycleRevs + 0.5), 1) * 2; return ((w % n) + n) % n; }
// 4D value noise in [0,1]; the w axis is evolution
float kn_noise(vec3 p, float w) {
    vec3 i = floor(p); vec3 f = p - i;
    float iw = floor(w); float fw = w - iw;
    int nt = int(noiseType + 0.5);
    vec3 u; float uw;
    if (nt == 0) { u = step(0.5, f); uw = fw; }                     // block (evolution still blends)
    else if (nt == 1) { u = f; uw = fw; }
    else if (nt == 2) { u = f * f * (3.0 - 2.0 * f); uw = fw * fw * (3.0 - 2.0 * fw); }
    else { u = f * f * f * (f * (f * 6.0 - 15.0) + 10.0); uw = fw * fw * fw * (fw * (fw * 6.0 - 15.0) + 10.0); }
    ivec3 c = ivec3(i);
    int w0 = kn_wrap(int(iw)), w1 = kn_wrap(int(iw) + 1);
    float r[2];
    for (int k = 0; k < 2; ++k) {
        int ww = k == 0 ? w0 : w1;
        float a = mix(kn_h4(ivec4(c, ww)), kn_h4(ivec4(c + ivec3(1, 0, 0), ww)), u.x);
        float b = mix(kn_h4(ivec4(c + ivec3(0, 1, 0), ww)), kn_h4(ivec4(c + ivec3(1, 1, 0), ww)), u.x);
        float d = mix(kn_h4(ivec4(c + ivec3(0, 0, 1), ww)), kn_h4(ivec4(c + ivec3(1, 0, 1), ww)), u.x);
        float e = mix(kn_h4(ivec4(c + ivec3(0, 1, 1), ww)), kn_h4(ivec4(c + ivec3(1, 1, 1), ww)), u.x);
        r[k] = mix(mix(a, b, u.y), mix(d, e, u.y), u.z);
    }
    return mix(r[0], r[1], uw);
}
// AE style fractal sum; q in noise cells, returns [0,1] before contrast / brightness
float kn_fractal(vec3 q, float oct) {
    int ft = int(fracType + 0.5);
    float gain = subInfluence * 0.01;
    float lac = 100.0 / max(subScaling, 5.0);
    float w = (evolution + radians(evoSpeed) * kn_t) / 3.14159265;    // 2 cells of w per revolution
    mat3 sr = kn_rot(vec3(0.31, 0.47, 1.0) * subRotation);
    vec3 so = vec3(subOffX, subOffY, subOffZ) / max(featureSize, 1.0);
    float sum = 0.0, wsum = 0.0, amp = 1.0, mx = 0.0, prev = 0.5, rw = 1.0;
    vec3 p = q;
    int n = int(ceil(oct));
    for (int i = 0; i < 20; ++i) {
        if (i >= n) break;
        float fade = clamp(oct - float(i), 0.0, 1.0);
        float a = amp * fade;
        if (ft == 12 && i == 0) a *= 0.25;
        float v = kn_noise(p, w + float(i) * 7.31);
        float s = 2.0 * v - 1.0;
        float o;
        if (ft == 1) o = abs(s);
        else if (ft == 2) o = s * s;
        else if (ft == 3) o = pow(abs(s), 0.5);
        else if (ft == 4) { o = pow(1.0 - abs(s), 2.0) * rw; rw = clamp(o * 2.0, 0.0, 1.0); }
        else if (ft == 7) { mx = max(mx, v * (0.5 + 0.5 * a)); o = v; }
        else if (ft == 8) o = 0.5 + 0.5 * s * (1.0 + 0.6 * (1.0 - abs(s)));
        else if (ft == 10) {   // filaments: intersection of two ridge surfaces gives curves, not sheets
            float s2 = 2.0 * kn_noise(p + vec3(41.3, -17.9, 23.1), w + 3.7) - 1.0;
            o = pow(1.0 - abs(s), 8.0) * pow(1.0 - abs(s2), 8.0);
        }
        else if (ft == 11) o = pow(max(s, 0.0), 3.0) * 2.0;
        else o = v;
        sum += o * a; wsum += a;
        prev = s;
        amp *= gain;
        vec3 np = p * lac;
        if (ft == 5) np += vec3(prev, kn_noise(p + 3.1, w), kn_noise(p - 5.7, w) * 2.0 - 1.0) * 0.8 * dynWarp * 0.01;
        if (ft == 6) { float an = prev * 3.0 * dynWarp * 0.01; float c = cos(an), si = sin(an); np.xz = mat2(c, si, -si, c) * np.xz; }
        if (ft == 9) np += vec3(sin(p.y * 1.7 + w), sin(p.z * 1.3 - w), sin(p.x * 1.9 + w * 0.7)) * 0.6 * dynWarp * 0.01;
        if (centerSub > 0.5) np = (sr * (np)) + so * float(i + 1);
        else np = sr * np + so * float(i + 1) + vec3(17.3, -9.1, 4.7) * float(i + 1);
        p = np;
    }
    if (ft == 7) return mx;
    float r = sum / max(wsum, 1e-4);
    if (ft == 1 || ft == 3) r = r * 1.25;
    if (ft == 2) r = r * 2.2;
    if (ft == 4) r = r * 1.3;
    if (ft == 10) r = r * 6.0;
    return r;
}
float kn_shape(float v) {   // AE order: contrast, brightness, invert, overflow
    v = (v - 0.5) * contrast * 0.01 + 0.5 + brightness * 0.01;
    if (invertNoise > 0.5) v = 1.0 - v;
    int ov = int(overflow + 0.5);
    if (ov == 0) v = clamp(v, 0.0, 1.0);
    else if (ov == 1) v = v < 0.0 ? 0.0 : (v > 0.8 ? 0.8 + 0.2 * (1.0 - exp(-(v - 0.8) * 5.0)) : v);
    else { v = abs(v); v = 1.0 - abs(1.0 - mod(v, 2.0)); }
    return v;
}
vec3 kn_local(vec3 p) { return kn_Rgi * (p - kn_c); }
vec3 kn_nq(vec3 p) {        // world px -> noise cells
    vec3 b = noiseWithVolume > 0.5 ? kn_local(p) : p - vec3(aurea.comp.xy * 0.5, 0.0);
    b -= vec3(offX, offY, offZ) + vec3(windX, windY, windZ) * kn_t;
    return kn_Rn * b / kn_nsc;
}
// signed distance to the volume boundary (local px, negative inside)
float kn_sdf(vec3 lp) {
    int gm = int(geom + 0.5);
    vec3 h = kn_sz * 0.5;
    if (gm == 0) return -1e6;
    if (gm == 1) return abs(lp.y) - h.y;
    if (gm == 2) return length(lp / max(h, vec3(1.0))) * min(h.x, min(h.y, h.z)) - min(h.x, min(h.y, h.z));
    if (gm == 3) { vec3 q = abs(lp) - h; return length(max(q, 0.0)) + min(max(q.x, max(q.y, q.z)), 0.0); }
    vec2 q = vec2(length(lp.xz) - h.x, abs(lp.y) - h.y);
    return length(max(q, 0.0)) + min(max(q.x, q.y), 0.0);
}
// density in [0, ..] at a world point; oct = octaves (fewer for shadows)
float kn_density(vec3 p, float oct, out float val) {
    vec3 lp = kn_local(p);
    float sd = kn_sdf(lp);
    float soft = max(edgeSoft * 0.01 * min(kn_sz.x, min(kn_sz.y, kn_sz.z)) * 0.5, 1.0);
    if (int(geom + 0.5) == 0) soft = 1.0;
    if (sd > soft * (1.0 + erode * 0.01)) { val = 0.0; return 0.0; }
    vec3 q = kn_nq(p);
    float v = kn_fractal(q, oct);
    int pt = int(pattern + 0.5);
    if (pt == 1) v = 0.5 + 0.5 * sin(q.x * patFreq * 0.5 + (v - 0.5) * patTurb * 0.2);
    else if (pt == 2) v = 0.5 + 0.5 * sin(length(q.xz) * patFreq + (v - 0.5) * patTurb * 0.2);
    v = kn_shape(v);
    val = v;
    float g = 1.0;
    if (int(geom + 0.5) != 0) g = clamp((-sd + erode * 0.01 * (v - 0.5) * 2.0 * soft) / soft, 0.0, 1.0);
    if (heightFall > 0.0) g *= exp(-max(-lp.y, 0.0) / heightFall);
    float d = pow(max(v, 0.0), densityGamma * 0.01) * g;
    return d * density * 0.01;
}
"""

LIGHT = r"""
// ---- lights ----
vec3 kn_cam; float kn_fade0, kn_fade1;
vec2 kn_cpa, kn_cpb;
bool kn_obs; vec3 kn_oc, kn_ox, kn_oy, kn_on;
void kn_setup() {
    kn_t = aurea.time.x;
    kn_c = vec3(aurea_comp_px(aurea_uv_from_layer(vec2(0.5))), 0.0);
    if (int(geom + 0.5) <= 1 && geomAtComp > 0.5) kn_c = vec3(aurea.comp.xy * 0.5, 0.0);
    mat3 nb = mat3(1.0);
    if (aurea_layer_valid(centerNull)) {
        nb = mat3(aurea_layer_axis(centerNull, 0), aurea_layer_axis(centerNull, 1), aurea_layer_axis(centerNull, 2));
        kn_c = aurea_layer_position(centerNull);
    }
    kn_c += nb * vec3(posX, posY, posZ);
    kn_Rg = nb * kn_rot(vec3(geomRotX, geomRotY, geomRotZ));
    kn_Rgi = transpose(kn_Rg);
    kn_sz = max(vec3(sizeX, sizeY, sizeZ), vec3(1.0));
    kn_Rn = kn_rot(vec3(noiseRotX, noiseRotY, noiseRotZ));
    float fs = max(featureSize, 1.0) * noiseScale * 0.01;
    kn_nsc = uniformScale > 0.5 ? vec3(fs) : fs * max(vec3(scaleX, scaleY, scaleZ) * 0.01, vec3(0.01));
    kn_cam = aurea_camera_position();
    kn_cpa = aurea_comp_px(vec2(0.0)); kn_cpb = aurea_comp_px(vec2(1.0));
    kn_obs = aurea_layer_valid(obsNull) && obsLayer_connected;
    if (kn_obs) {
        kn_oc = aurea_layer_position(obsNull);
        kn_ox = normalize(aurea_layer_axis(obsNull, 0)); kn_oy = normalize(aurea_layer_axis(obsNull, 1));
        kn_on = normalize(cross(kn_ox, kn_oy));
    }
}
vec2 kn_uvof(vec3 w) {   // world -> pass uv (z < 0 when behind the camera)
    vec3 s = aurea_world_to_comp(w);
    return s.z > 0.0 ? (s.xy - kn_cpa) / (kn_cpb - kn_cpa) : vec2(-1.0);
}
// obstacle plane: returns alpha and colour where segment p -> p + d * len crosses it
vec4 kn_obstacle(vec3 p, vec3 d, float len, float soft) {
    if (!kn_obs) return vec4(0.0);
    float dn = dot(d, kn_on);
    if (abs(dn) < 1e-6) return vec4(0.0);
    float t = dot(kn_oc - p, kn_on) / dn;
    if (t <= 0.0 || t > len) return vec4(0.0);
    vec3 h = p + d * t - kn_oc;
    vec2 u = vec2(dot(h, kn_ox) / max(obsW, 1.0), dot(h, kn_oy) / max(obsH, 1.0)) + 0.5;
    if (u.x < 0.0 || u.y < 0.0 || u.x > 1.0 || u.y > 1.0) return vec4(0.0);
    vec4 c = texture(obsLayer, u);
    if (soft > 0.0) {
        vec2 o = vec2(soft) / vec2(max(obsW, 1.0), max(obsH, 1.0));
        c = 0.2 * (c + texture(obsLayer, u + vec2(o.x, 0.0)) + texture(obsLayer, u - vec2(o.x, 0.0)) +
                   texture(obsLayer, u + vec2(0.0, o.y)) + texture(obsLayer, u - vec2(0.0, o.y)));
    }
    return c;
}
float kn_hg(float c, float g) { float g2 = g * g; return (1.0 - g2) / pow(max(1.0 + g2 - 2.0 * g * c, 1e-4), 1.5); }
float kn_phase(float c) { return mix(kn_hg(c, scatterG * 0.01), kn_hg(c, -0.3), backScatter * 0.01); }
// transmittance toward a light (volume + obstacle + scene)
vec3 kn_shadowT(vec3 p, vec3 ld, float dist) {
    float len = min(dist, shadowLength);
    int ss = int(shadowSteps + 0.5);
    float od = 0.0;
    if (ss > 0) {
        float dl = len / float(ss);
        float oct = max(complexity - shadowDetail, 1.0);
        for (int k = 0; k < 16; ++k) {
            if (k >= ss) break;
            float v;
            od += kn_density(p + ld * dl * (float(k) + 0.5), oct, v) * dl;
        }
    }
    vec3 T = vec3(exp(-od * extinction * 0.0001 * shadowDensity * 0.01));
    if (kn_obs && obsShadow > 0.5) {
        vec4 o = kn_obstacle(p, ld, dist, obsSoft);
        vec3 tr = o.a > 1e-4 ? mix(vec3(1.0), o.rgb / o.a, 0.85) * transmission * 0.01 : vec3(0.0);
        T *= mix(vec3(1.0), tr, clamp(o.a, 0.0, 1.0));
    }
    if (sceneShadow > 0.5 && AUREA_DEPTH_VALID) {
        for (int k = 1; k <= 6; ++k) {
            vec3 q = p + ld * sceneShadowLen * float(k) / 6.0;
            vec2 su = kn_uvof(q);
            if (su.x < 0.0 || su.y < 0.0 || su.x > 1.0 || su.y > 1.0) continue;
            float sd = aurea_depth(su);
            float qd = length(q - kn_cam);
            if (sd < qd - 2.0 && sd > qd - sceneThick) { T *= 0.0; break; }
        }
    }
    return T;
}
struct KL { vec3 dir; vec3 col; float dist; };
KL kn_light(int i, vec3 p) {
    KL l; l.col = vec3(0.0); l.dir = vec3(0.0, -1.0, 0.0); l.dist = 1e6;
    int lid = i == 0 ? light1 : (i == 1 ? light2 : light3);
    if (!aurea_layer_valid(lid)) return l;
    int ty = int((i == 0 ? l1Type : (i == 1 ? l2Type : l3Type)) + 0.5);
    vec3 c = (i == 0 ? l1Color : (i == 1 ? l2Color : l3Color)).rgb * (i == 0 ? l1Int : (i == 1 ? l2Int : l3Int)) * 0.01;
    vec3 lp = aurea_layer_position(lid);
    vec3 fw = normalize(aurea_layer_axis(lid, 2));
    if (ty == 2) { l.dir = -fw; l.col = c; return l; }
    vec3 v = lp - p; float d = length(v); l.dir = v / max(d, 1e-3); l.dist = d;
    float fr = i == 0 ? l1Fall : (i == 1 ? l2Fall : l3Fall);
    if (fr > 0.0) c /= 1.0 + (d / fr) * (d / fr);
    if (ty == 1) {
        float cone = radians(i == 0 ? l1Cone : (i == 1 ? l2Cone : l3Cone)) * 0.5;
        float fe = (i == 0 ? l1Feather : (i == 1 ? l2Feather : l3Feather)) * 0.01;
        float ca = dot(-l.dir, fw);
        c *= smoothstep(cos(cone), cos(max(cone * (1.0 - fe), 0.0)), ca);
    }
    l.col = c;
    return l;
}
vec3 kn_color(float v, vec3 lp) {
    int cm = int(colorMode + 0.5);
    if (cm == 0) return cloudColor.rgb;
    float t = cm == 1 ? v : clamp(0.5 - lp.y / max(kn_sz.y, 1.0), 0.0, 1.0);
    return t < 0.5 ? mix(colLow.rgb, cloudColor.rgb, t * 2.0) : mix(cloudColor.rgb, colHigh.rgb, t * 2.0 - 1.0);
}
vec4 kn_march(vec2 uv) {
    kn_setup();
    vec3 ro, rd;
    aurea_ray(uv, ro, rd);
    // bounds
    float t0 = 0.0, t1 = maxDist;
    int gm = int(geom + 0.5);
    if (gm != 0) {
        vec3 lo = kn_Rgi * (ro - kn_c), ld = kn_Rgi * rd;
        vec3 h = kn_sz * 0.5 + vec3(edgeSoft * 0.01 * min(kn_sz.x, min(kn_sz.y, kn_sz.z)) * 0.5 * (1.0 + erode * 0.01) + 2.0);
        if (gm == 1) h.xz = vec2(1e6);
        vec3 iv = 1.0 / (abs(ld) + 1e-12) * sign(ld + 1e-15);
        vec3 ta = (-h - lo) * iv, tb = (h - lo) * iv;
        vec3 mn = min(ta, tb), mx = max(ta, tb);
        t0 = max(max(mn.x, max(mn.y, mn.z)), 0.0); t1 = min(min(mx.x, min(mx.y, mx.z)), maxDist);
    }
    if (fadeDist > 0.0) t1 = min(t1, fadeStart + fadeDist);
    if (sceneOcclude > 0.5 && AUREA_DEPTH_VALID) t1 = min(t1, aurea_depth(uv));
    if (t1 <= t0) return vec4(0.0);
    vec4 ob = vec4(0.0); float tob = 1e30;
    if (kn_obs && obsBlock > 0.5) {
        float dn = dot(rd, kn_on);
        if (abs(dn) > 1e-6) {
            float t = dot(kn_oc - ro, kn_on) / dn;
            if (t > t0 && t < t1) { ob = kn_obstacle(ro, rd, t1, 0.0); tob = t; }
        }
    }
    int q = int(quality + 0.5);
    int steps = q == 0 ? 48 : (q == 1 ? 96 : (q == 2 ? 160 : 256));
    float dt = (t1 - t0) / float(steps);
    float jit = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715))) + kn_t * 0.61803399 * float(jitterAnim > 0.5));
    float t = t0 + dt * jit;
    vec3 T = vec3(1.0), acc = vec3(0.0);
    float ext = extinction * 0.0001;
    vec3 kdir = normalize(vec3(sin(keyAz) * cos(keyEl), -sin(keyEl), -cos(keyAz) * cos(keyEl)));
    vec3 kcol = keyColor.rgb * keyInt * 0.01 * float(keyOn > 0.5);
    float dz = 0.0, dzw = 0.0;
    for (int i = 0; i < 256; ++i) {
        if (i >= steps || max(T.r, max(T.g, T.b)) < 0.003) break;
        if (t > tob) { T *= 1.0 - clamp(ob.a, 0.0, 1.0); tob = 1e30; }
        vec3 p = ro + rd * t;
        float v;
        float d = kn_density(p, complexity, v);
        if (fadeDist > 0.0) d *= 1.0 - smoothstep(fadeStart, fadeStart + fadeDist, t);
        if (fadeNear > 0.0) d *= smoothstep(0.0, fadeNear, t);
        if (d > 1e-5) {
            vec3 lp = kn_local(p);
            vec3 alb = kn_color(v, lp);
            float sig = d * ext;
            vec3 Lin = ambColor.rgb * ambInt * 0.01 + alb * emission * 0.01 / max(albedo * 0.01, 0.05);
            float soft = softening * 0.01;
            if (keyOn > 0.5) {
                vec3 Tl = kn_shadowT(p, kdir, 1e6);
                float c = dot(rd, kdir);
                // softening: extra lobes that see less extinction and a flatter phase (multiple scattering)
                vec3 ms = Tl * kn_phase(c) + soft * (pow(Tl, vec3(0.25)) * 0.5 * mix(1.0, kn_hg(c, scatterG * 0.0025), 0.6) +
                                                  pow(Tl, vec3(0.06)) * 0.25);
                Lin += kcol * ms;
            }
            for (int li = 0; li < 3; ++li) {
                KL L = kn_light(li, p);
                if (L.col.r + L.col.g + L.col.b <= 0.0) continue;
                vec3 Tl = kn_shadowT(p, L.dir, L.dist);
                float c = dot(rd, L.dir);
                vec3 ms = Tl * kn_phase(c) + soft * (pow(Tl, vec3(0.25)) * 0.5 + pow(Tl, vec3(0.06)) * 0.25);
                Lin += L.col * ms;
            }
            if (powder > 0.0) Lin *= mix(1.0, 1.0 - exp(-d * 4.0), powder * 0.01);
            vec3 S = alb * albedo * 0.01 * Lin * sig;
            float tr = exp(-sig * dt);
            acc += T * S * (1.0 - tr) / max(sig, 1e-8);
            dz += t * T.g * (1.0 - tr); dzw += T.g * (1.0 - tr);
            T *= tr;
        }
        t += dt;
    }
    vec3 c = acc * exp2(exposure);
    if (toneMap > 0.5) {
        float pk = max(c.r, max(c.g, c.b));
        float nk = 1.0 - exp(-pk);
        c *= pk > 1e-5 ? nk / pk : 1.0;
    }
    float al = clamp(1.0 - (T.r + T.g + T.b) / 3.0, 0.0, 1.0) * opacity * 0.01;
    c *= opacity * 0.01;
    int om = int(outMode + 0.5);
    if (om == 1) return vec4(vec3(al), 1.0);
    if (om == 2) { float z = dzw > 1e-4 ? dz / dzw : 0.0; return vec4(vec3(1.0 - clamp(z / maxDist, 0.0, 1.0)) * al, al); }
    return vec4(c, al);
}
"""


def vol_pass(res):
    return VOL + LIGHT + f"""
vec4 aurea_main(vec2 uv) {{
    if (int(renderRes + 0.5) != {res}) return vec4(0.0);
    return kn_march(uv);
}}
"""


FINAL = PX + r"""
vec4 kn_up(sampler2D s, vec2 uv) {
    vec2 tx = 1.0 / vec2(textureSize(s, 0));
    vec4 c0 = texture(s, uv);
    vec4 acc = c0 * 4.0; float ws = 4.0;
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
    vec4 v = r == 0 ? mix(texture(knv, uv), kn_up(knv, uv), smoothNoise * 0.01) : (r == 1 ? kn_up(knh, uv) : kn_up(knq, uv));
    int cm = int(compMode + 0.5);
    if (cm == 0) return v + base * (1.0 - v.a);
    if (cm == 1) return vec4(base.rgb + v.rgb, max(base.a, v.a));
    if (cm == 2) return base + v * (1.0 - base.a);
    return v;
}
"""


def noise3d():
    g = G()
    g.add(vol_pass(0), "knv", 1.0)
    g.add(vol_pass(1), "knh", 0.5)
    g.add(vol_pass(2), "knq", 0.25)
    passes = g.final(FINAL, ["knv", "knh", "knq"])
    p = [  # fractal noise (AE layout)
        E("fracType", "Fractal Type", FRACTALS, 0),
        E("noiseType", "Noise Type", ["Block", "Linear", "Soft Linear", "Spline"], 2),
        B("invertNoise", "Invert", False),
        F("contrast", "Contrast", 160, 0, 10000), F("brightness", "Brightness", -20, -200, 200),
        E("overflow", "Overflow", ["Clip", "Soft Clamp", "Wrap Back"], 1),
        E("pattern", "Pattern", ["Fractal", "Marble", "Wood"], 0),
        visall([F("patFreq", "Pattern Frequency", 4, 0.1, 100), F("patTurb", "Pattern Turbulence", 30, 0, 200)],
               "pattern", 1),
        A("noiseRotX", "Noise Rotation X", 0), A("noiseRotY", "Noise Rotation Y", 0), A("noiseRotZ", "Noise Rotation Z", 0),
        B("uniformScale", "Uniform Scaling", True), F("noiseScale", "Scale (%)", 100, 1, 10000),
        F("scaleX", "Scale X (%)", 100, 1, 10000), F("scaleY", "Scale Y (%)", 60, 1, 10000),
        F("scaleZ", "Scale Z (%)", 100, 1, 10000), F("featureSize", "Base Feature Size (px)", 260, 2, 20000),
        F("offX", "Offset Turbulence X", 0, -100000, 100000), F("offY", "Offset Turbulence Y", 0, -100000, 100000),
        F("offZ", "Offset Turbulence Z", 0, -100000, 100000),
        F("windX", "Wind X (px/s)", 40, -10000, 10000), F("windY", "Wind Y (px/s)", 0, -10000, 10000),
        F("windZ", "Wind Z (px/s)", 0, -10000, 10000), B("noiseWithVolume", "Noise Moves With Volume", True),
        F("complexity", "Complexity", 6, 1, 20), F("subInfluence", "Sub Influence (%)", 55, 0, 100),
        F("subScaling", "Sub Scaling (%)", 50, 10, 100), A("subRotation", "Sub Rotation", 0),
        F("subOffX", "Sub Offset X", 0, -10000, 10000), F("subOffY", "Sub Offset Y", 0, -10000, 10000),
        F("subOffZ", "Sub Offset Z", 0, -10000, 10000), B("centerSub", "Center Subscale", False),
        F("dynWarp", "Dynamic / Swirl Amount (%)", 100, 0, 400),
        A("evolution", "Evolution", 0, -36000, 36000), F("evoSpeed", "Evolution Speed (deg/s)", 30, -3600, 3600),
        B("cycleEvo", "Cycle Evolution", False), I("cycleRevs", "Cycle (in Revolutions)", 1, 1, 50),
        I("seed", "Random Seed", 0, 0, 100000)]
    p = [x for x in p for x in (x if isinstance(x, list) else [x])]
    p += [  # geometry
        E("geom", "Geometry", ["Uniform (fill space)", "Horizontal Layer", "Sphere", "Box", "Cylinder"], 1),
        B("geomAtComp", "Centre On Comp (not layer)", True),
        LY("centerNull", "Volume Null (follow)", ("null",)),
        F("posX", "Position X Offset", 0, -100000, 100000), F("posY", "Position Y Offset", 320, -100000, 100000),
        F("posZ", "Position Z Offset", 0, -100000, 100000),
        A("geomRotX", "Volume Rotation X", 0), A("geomRotY", "Volume Rotation Y", 0), A("geomRotZ", "Volume Rotation Z", 0),
        F("sizeX", "Size X / Diameter (px)", 2400, 1, 200000), F("sizeY", "Size Y / Thickness (px)", 300, 1, 200000),
        F("sizeZ", "Size Z (px)", 2400, 1, 200000),
        F("edgeSoft", "Edge Softness (%)", 60, 0, 100), F("erode", "Edge Noise Erosion (%)", 80, 0, 300),
        F("heightFall", "Height Falloff (px, 0 = off)", 0, 0, 100000),
        F("density", "Density (%)", 100, 0, 2000), F("densityGamma", "Density Curve (%)", 140, 10, 500),
        F("extinction", "Light Extinction", 60, 0, 2000), F("opacity", "Opacity (%)", 100, 0, 100),
        F("maxDist", "Raytrace Distance (px)", 12000, 10, 500000),
        F("fadeNear", "Fade In From Camera (px)", 0, 0, 100000),
        F("fadeStart", "Fadeout Start (px)", 0, 0, 500000), F("fadeDist", "Fadeout Distance (px, 0 = off)", 0, 0, 500000),
        # colour
        E("colorMode", "Colour", ["Single Colour", "By Density (3 colours)", "By Height (3 colours)"], 0),
        C("cloudColor", "Colour", "#FFFFFF"), C("colLow", "Low Colour", "#56607A"), C("colHigh", "High Colour", "#FFF2DD"),
        F("albedo", "Albedo (%)", 90, 0, 100), F("emission", "Self Illumination (%)", 0, 0, 1000),
        # lighting
        C("ambColor", "Ambient Colour", "#AFC4E6"), F("ambInt", "Ambient Intensity (%)", 25, 0, 1000),
        B("keyOn", "Key Light", True), A("keyAz", "Key Light Direction", 70, -360, 360),
        A("keyEl", "Key Light Height", 35, -90, 90), C("keyColor", "Key Light Colour", "#FFF1DC"),
        F("keyInt", "Key Light Intensity (%)", 220, 0, 5000),
        F("scatterG", "Forward Scattering (%)", 45, -95, 95), F("backScatter", "Back Scattering (%)", 15, 0, 100),
        F("softening", "Softening Light (%)", 45, 0, 300), F("powder", "Dark Edges (powder) (%)", 30, 0, 100),
        I("shadowSteps", "Shadow Samples", 6, 0, 16), F("shadowLength", "Shadow Length (px)", 900, 1, 100000),
        F("shadowDensity", "Shadow Density (%)", 100, 0, 1000), F("shadowDetail", "Shadow Octaves Skipped", 2, 0, 10)]
    for i in (1, 2, 3):
        p += [LY(f"light{i}", f"Light Layer {i}", ("light",)),
              E(f"l{i}Type", f"Light {i} Type", ["Point", "Spot", "Parallel"], 0),
              C(f"l{i}Color", f"Light {i} Colour", "#FFFFFF"), F(f"l{i}Int", f"Light {i} Intensity (%)", 200, 0, 10000),
              F(f"l{i}Fall", f"Light {i} Falloff Radius (px, 0 = none)", 0, 0, 100000),
              vis(F(f"l{i}Cone", f"Light {i} Cone Angle", 60, 1, 180), f"l{i}Type", 1),
              vis(F(f"l{i}Feather", f"Light {i} Cone Feather (%)", 50, 0, 100), f"l{i}Type", 1)]
    p += [  # obstacles
        B("sceneOcclude", "Scene Occludes Volume (scene depth)", True),
        B("sceneShadow", "Scene Casts Light Shafts (screen space)", False),
        vis(F("sceneShadowLen", "Scene Shadow Reach (px)", 600, 1, 100000), "sceneShadow", True),
        vis(F("sceneThick", "Scene Object Thickness (px)", 400, 1, 100000), "sceneShadow", True),
        LI("obsLayer", "Obstacle Layer (alpha)"), LY("obsNull", "Obstacle Placement Null", ("null",)),
        F("obsW", "Obstacle Width (px)", 800, 1, 100000), F("obsH", "Obstacle Height (px)", 450, 1, 100000),
        B("obsBlock", "Obstacle Blocks View", True), B("obsShadow", "Obstacle Casts Shadows", True),
        F("transmission", "Transmission (%)", 0, 0, 400), F("obsSoft", "Obstacle Shadow Softening (px)", 8, 0, 500),
        # render
        E("quality", "Raytrace Quality", ["Draft", "Normal", "High", "Best"], 1),
        E("renderRes", "Raytrace Resolution", ["Full", "Half", "Quarter"], 1),
        F("smoothNoise", "Smooth Sampling Noise (%)", 50, 0, 100), B("jitterAnim", "Animate Sampling Noise", False),
        F("exposure", "Exposure (stops)", 0, -8, 8), B("toneMap", "Soft Highlights", True),
        E("outMode", "Output", ["Shaded", "Density (alpha)", "Depth"], 0),
        E("compMode", "Composite", ["Over", "Add", "Behind", "Volume Only"], 0)]
    presets = [
        {"name": "Cloud Deck", "set": {}},
        {"name": "Ground Fog", "set": {"posY": 430, "sizeY": 260, "contrast": 210, "brightness": -12, "keyInt": 130,
                                       "ambInt": 60, "fracType": 8, "scatterG": 20, "density": 160, "heightFall": 220,
                                       "featureSize": 420, "scaleY": 35}},
        {"name": "Cumulus Puff", "set": {"geom": 2, "sizeX": 900, "sizeY": 700, "sizeZ": 900, "posY": 0,
                                         "fracType": 8, "contrast": 180, "brightness": 0, "erode": 140}},
        {"name": "Storm Front", "set": {"fracType": 4, "contrast": 230, "brightness": -5, "cloudColor": "#B9BFCB",
                                        "ambInt": 18, "ambColor": "#7D8AA3", "keyInt": 120, "keyEl": 70,
                                        "posY": -420, "sizeY": 420, "density": 220, "featureSize": 380,
                                        "powder": 60, "windX": 120}},
        {"name": "Thin Mist", "set": {"geom": 0, "density": 25, "contrast": 100, "brightness": 0, "heightFall": 300,
                                      "fadeDist": 6000}},
        {"name": "Sunset Clouds", "set": {"colorMode": 2, "colLow": "#6A3F5E", "cloudColor": "#FF9C5B",
                                          "colHigh": "#FFE2B0", "keyColor": "#FFB070", "keyEl": 8, "keyAz": 100,
                                          "ambColor": "#6B5A8E", "contrast": 240, "brightness": -28, "density": 80,
                                          "fracType": 8}},
        {"name": "Backlit Silver Lining", "set": {"geom": 2, "sizeX": 1000, "sizeY": 650, "sizeZ": 900, "posY": -60,
                                                  "fracType": 8, "contrast": 190, "brightness": 0, "erode": 150,
                                                  "keyAz": 180, "keyEl": 18, "scatterG": 60, "keyInt": 300,
                                                  "ambInt": 22, "density": 160, "powder": 50}},
        {"name": "Nebula Glow", "set": {"geom": 2, "posY": 0, "sizeX": 1200, "sizeY": 1000, "sizeZ": 1100,
                                        "fracType": 9, "colorMode": 1, "colLow": "#3A1670", "cloudColor": "#E0408F",
                                        "colHigh": "#7FE6FF", "emission": 160, "keyInt": 60, "ambInt": 10,
                                        "density": 140, "contrast": 220, "brightness": 0, "erode": 180,
                                        "densityGamma": 170}},
        {"name": "Smoke Column", "set": {"geom": 4, "posY": 0, "sizeX": 460, "sizeY": 1100, "sizeZ": 460,
                                         "fracType": 8, "windY": -60, "windX": 0, "cloudColor": "#A4A4A4",
                                         "contrast": 190, "brightness": 15, "density": 220, "featureSize": 240,
                                         "uniformScale": False, "scaleX": 100, "scaleY": 240, "scaleZ": 100,
                                         "erode": 90, "edgeSoft": 85, "ambInt": 45}},
        {"name": "Marble Volume", "set": {"geom": 3, "posY": 0, "sizeX": 900, "sizeY": 600, "sizeZ": 600,
                                          "pattern": 1, "patFreq": 22, "patTurb": 70, "contrast": 320,
                                          "brightness": 5, "edgeSoft": 12, "erode": 15, "density": 500,
                                          "densityGamma": 100, "colorMode": 1, "colLow": "#2E3138",
                                          "cloudColor": "#C9C3BA", "colHigh": "#FFFFFF", "geomRotY": 30,
                                          "geomRotX": -20, "windX": 0}},
        {"name": "Wood Rings", "set": {"geom": 4, "posY": 0, "sizeX": 760, "sizeY": 700, "sizeZ": 760,
                                       "pattern": 2, "patFreq": 16, "patTurb": 45, "contrast": 300,
                                       "brightness": 0, "edgeSoft": 8, "erode": 10, "density": 600,
                                       "densityGamma": 100, "colorMode": 1, "colLow": "#5A3216",
                                       "cloudColor": "#B07A45", "colHigh": "#E2B57E", "geomRotX": 60,
                                       "windX": 0}},
        {"name": "Strings Energy", "set": {"geom": 2, "posY": 0, "sizeX": 1000, "sizeY": 1000, "sizeZ": 1000,
                                           "fracType": 10, "emission": 140, "cloudColor": "#59C6FF", "keyOn": False,
                                           "ambInt": 0, "brightness": -30, "contrast": 320, "complexity": 3,
                                           "densityGamma": 300, "density": 70, "featureSize": 320, "erode": 60}},
        {"name": "Seamless Loop", "set": {"cycleEvo": True, "cycleRevs": 2, "windX": 0}},
        {"name": "Volume Density View", "set": {"outMode": 1}},
    ]
    return fx("fractal-noise-3d", "KX Fractal Noise 3D", "Fractal Noise 3D", "Generate",
              "After Effects style fractal noise as a lit volume in the comp camera: thirteen fractal types and four"
              " noise interpolations, 4D evolution with cycle, complexity and sub settings, transform and wind,"
              " contrast / brightness / overflow, marble and wood patterns; uniform fog, horizontal layer, sphere, box"
              " or cylinder with noise eroded soft edges; extinction, phase controlled scattering, softening light,"
              " ambient, emission, a key light and three AE light layers (point, spot, parallel) with volumetric"
              " shadows; scene depth occlusion and light shafts, an obstacle layer with shadows and transmission;"
              " fade distance and full / half / quarter raytrace resolution.",
              p, passes, kind="shader3d", depth="half", presets=presets)


EFFECTS += [noise3d()]
