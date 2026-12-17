"""LX 3D tools (shader3d): independent counterparts of ProductionCrate LaForge's 3D generators.

Aurora          volumetric aurora curtains: several meandering emissive sheets in a sky slab, sharp lower edge and
                exponential top, travelling vertical rays, folds, a height colour ramp with a lower pink fringe,
                distance haze, a generated sky with stars or an additive composite over the layer.
Cubic Fractal   ray-marched box fractals (folded Menger sponge, Mandelbox, cube KIFS) with animated fold rotations,
                orbit trap colouring, soft shadows, ambient occlusion, specular, glow and fog.
Black Hole      a Schwarzschild-like black hole: rays are bent by the 1/r^4 photon acceleration and integrated step by
                step; a volumetric, flared accretion disc with Keplerian shear, Doppler beaming, gravitational
                redshift and temperature colour; the layer (or a procedural star field) is gravitationally lensed.
3D Displace     the layer becomes a height field (its own luma, a map layer's luma or alpha, or scene depth) that is
                ray traced from an orbit camera with lighting, shadows and an optional grid.

Every effect has its own orbit camera; the first three can also use the composition camera. Heavy marches can run
at full, half or quarter resolution. All maths, defaults and presets are written independently.
"""
import re
from lib import F, A, PT, C, B, E, I, LI, LY, vis, visall
from px_common import G, PX, fx, dir_gauss

CAM = r"""
vec3 x3_ry(vec3 q_p, float q_a) { float q_c = cos(q_a), q_s = sin(q_a); return vec3(q_c * q_p.x + q_s * q_p.z, q_p.y, -q_s * q_p.x + q_c * q_p.z); }
vec3 x3_rx(vec3 q_p, float q_a) { float q_c = cos(q_a), q_s = sin(q_a); return vec3(q_p.x, q_c * q_p.y - q_s * q_p.z, q_s * q_p.y + q_c * q_p.z); }
vec3 x3_rz(vec3 q_p, float q_a) { float q_c = cos(q_a), q_s = sin(q_a); return vec3(q_c * q_p.x - q_s * q_p.y, q_s * q_p.x + q_c * q_p.y, q_p.z); }
// ray in scene space (y up, one unit = sceneSize comp px in composition camera mode)
void x3_ray(vec2 uv, out vec3 q_ro, out vec3 q_rd) {
    //COMP_BEGIN
    if (int(camMode + 0.5) == 1) {
        vec3 q_wo, q_wd;
        aurea_ray(uv, q_wo, q_wd);
        vec3 q_c = aurea_layer_valid(centerNull) ? aurea_layer_position(centerNull) : vec3(aurea.comp.xy * 0.5, 0.0);
        q_ro = (q_wo - q_c) / max(sceneSize, 1.0);
        q_ro.y = -q_ro.y; q_wd.y = -q_wd.y;             // comp y is down
        q_rd = normalize(q_wd);
        return;
    }
    //COMP_END
    vec2 q_px = aurea_comp_px(uv);
    float q_tf = tan(radians(clamp(camFov, 1.0, 170.0)) * 0.5);
    vec2 q_n = (q_px - aurea.comp.xy * 0.5) / (aurea.comp.y * 0.5) * q_tf;
    float q_yaw = camYaw + radians(camOrbit) * aurea.time.x;
    vec3 q_o = x3_ry(x3_rx(vec3(0.0, 0.0, -max(camDist, 0.01)), camPitch), q_yaw);
    vec3 q_d = x3_ry(x3_rx(normalize(vec3(q_n.x, -q_n.y, 1.0)), camPitch), q_yaw);
    q_ro = q_o + vec3(camTarget.x - 0.5, 0.5 - camTarget.y, 0.0) * TARGETSCALE;
    q_rd = q_d;
}
"""


def cam_params(dist, pitch, fov, yaw=0.0, size=300, comp_ok=True, dist_hi=200.0):
    p = []
    if comp_ok:
        p.append(E("camMode", "Camera", ["Own Orbit Camera", "Composition Camera"], 0))
    own = [A("camYaw", "Camera Yaw", yaw), A("camPitch", "Camera Pitch", pitch, -89, 89),
           F("camDist", "Camera Distance", dist, 0.01, dist_hi), F("camFov", "Field Of View", fov, 1, 170),
           F("camOrbit", "Orbit Speed (deg/s)", 0, -360, 360), PT("camTarget", "Look Offset", (0.5, 0.5))]
    p += visall(own, "camMode", 0) if comp_ok else own
    if comp_ok:
        p += visall([LY("centerNull", "Scene Centre (3D null)", ("null",)),
                     F("sceneSize", "Scene Unit (px)", size, 1, 20000)], "camMode", 1)
    return p


QUAL = [E("renderRes", "Render Resolution", ["Full", "Half", "Quarter"], 0),
        E("quality", "Quality", ["Draft", "Normal", "High", "Best"], 1)]


def _graph(head, render_fn, final_body, glow_thresh="glowThreshold", extra=None):
    """Three march passes (full / half / quarter, only the chosen one works), a 1/4 bright pass and a glow blur."""
    g = G()
    for k, (nm, sc) in enumerate((("xf", 1.0), ("xh", 0.5), ("xq", 0.25))):
        g.add(head + f"""
vec4 aurea_main(vec2 uv) {{
    if (int(renderRes + 0.5) != {k}) return vec4(0.0);
    return {render_fn}(uv);
}}""", nm, sc)
    g.add(PX + f"""
vec4 aurea_main(vec2 uv) {{
    int q_r = int(renderRes + 0.5);
    vec4 q_c = q_r == 0 ? q_downk(xf, uv) : (q_r == 1 ? q_downk(xh, uv) : texture(xq, uv));
    float q_l = max(q_c.r, max(q_c.g, q_c.b));
    float q_w = smoothstep({glow_thresh}, {glow_thresh} + 0.5, q_l);
    return vec4(q_c.rgb * q_w, 1.0);
}}""", "xb", 0.25, ["xf", "xh", "xq"])
    gb = dir_gauss(g, "xg", "xb", "glowRadius", "vec2(1.0, 0.0)", "vec2(0.0, 1.0)", 0.25, prelude=PX)
    g.final(PX + r"""
vec4 x_pick(vec2 uv) {
    int q_r = int(renderRes + 0.5);
    return q_r == 0 ? texture(xf, uv) : (q_r == 1 ? q_up(xh, uv) : q_up(xq, uv));
}
""" + final_body, ["xf", "xh", "xq", gb])
    return g.passes


STARS = r"""
// procedural star field on the sphere of directions (two cell scales) plus faint nebula
vec3 x3_stars(vec3 q_d, float q_den, float q_neb) {
    vec3 q_s = vec3(0.0);
    for (int q_l = 0; q_l < 2; ++q_l) {
        float q_sc = q_l == 0 ? 90.0 : 260.0;
        vec3 q_p = q_d * q_sc;
        vec3 q_id = floor(q_p);
        vec3 q_h = q_hash3(q_id + float(q_l) * 31.0);
        if (q_h.x < q_den * (q_l == 0 ? 0.08 : 0.25)) {
            vec3 q_c = q_id + 0.25 + q_h * 0.5;
            float q_dd = length(q_p - q_c);
            float q_b = exp(-q_dd * q_dd * (q_l == 0 ? 18.0 : 40.0)) * (0.3 + 2.5 * pow(q_h.y, 6.0));
            vec3 q_t = mix(vec3(1.0, 0.75, 0.55), vec3(0.65, 0.8, 1.0), q_h.z);
            q_s += q_t * q_b;
        }
    }
    float q_n = q_fbm(q_d * 2.5, 4, 0.5, 2.1) * 0.5 + 0.5;
    q_s += mix(vec3(0.05, 0.02, 0.09), vec3(0.02, 0.06, 0.12), q_n) * q_n * q_neb;
    return q_s;
}
"""


# --------------------------------------------------------------------------- Aurora
def aurora():
    head = PX + CAM.replace("TARGETSCALE", "2.0") + STARS + r"""
float au_t() { return aurea.time.x * speed * 0.01 + evolution / 6.2831853; }
// emission density at p (y up), q_h returns the height inside the curtain slab (0 bottom .. 1 top)
float au_density(vec3 q_p, out float q_h) {
    float q_y0 = baseHeight, q_y1 = baseHeight + curtainHeight;
    q_h = (q_p.y - q_y0) / max(q_y1 - q_y0, 1e-3);
    if (q_h < 0.0 || q_h > 1.0) return 0.0;
    float q_t = au_t();
    float q_sum = 0.0;
    int q_nb = int(clamp(bands, 1.0, 5.0));
    for (int q_i = 0; q_i < 5; ++q_i) {
        if (q_i >= q_nb) break;
        float q_fi = float(q_i);
        float q_x = q_p.x * frequency * 0.25;
        // meander of the curtain line (large scale) plus folds (small scale), both drifting in time
        float q_zc = distanceAway + q_fi * bandSpacing
                   + meander * q_fbm(vec3(q_x + q_fi * 7.3, q_t * 0.15, q_fi * 3.1 + seed), 3, 0.5, 2.0)
                   + folds * 0.25 * q_noise(vec3(q_x * 6.0 + q_t * 0.6, q_p.y * 0.4, q_fi * 5.7 + seed));
        float q_w = curtainWidth * (0.6 + 0.4 * q_noise01(vec3(q_x * 2.0, q_t * 0.2, q_fi + 9.0)));
        float q_d = (q_p.z - q_zc) / max(q_w, 1e-3);
        float q_sheet = exp(-q_d * q_d);
        if (q_sheet < 0.002) continue;
        // vertical rays travelling along the curtain
        float q_r = q_noise01(vec3(q_p.x * rayDensity + q_t * raySpeed * 0.3, q_fi * 13.0, q_t * 0.2 + seed));
        float q_rays = mix(1.0, pow(q_r, 2.5) * 2.2, rayAmount * 0.01);
        // brightness waves along the band
        float q_pulse = 0.6 + 0.4 * sin(q_x * 3.0 - q_t * pulseSpeed + q_fi * 2.0);
        q_sum += q_sheet * q_rays * mix(1.0, q_pulse, pulse * 0.01) * (1.0 - q_fi * 0.12);
    }
    // sharp lower edge, exponential fall towards the top
    float q_prof = smoothstep(0.0, 0.035 + bottomSoft * 0.002, q_h) * exp(-q_h * topFalloff);
    return q_sum * q_prof;
}
vec3 au_color(float q_h) {
    vec3 q_c = q_h < 0.45 ? mix(lowColor.rgb, midColor.rgb, smoothstep(0.0, 0.45, q_h))
                          : mix(midColor.rgb, topColor.rgb, smoothstep(0.45, 1.0, q_h));
    q_c = mix(q_c, fringeColor.rgb, fringe * 0.01 * smoothstep(0.06, 0.0, q_h));
    return q_c;
}
vec4 au_render(vec2 uv) {
    vec3 q_ro, q_rd;
    x3_ray(uv, q_ro, q_rd);
    vec3 q_sky = vec3(0.0);
    if (int(composite + 0.5) == 1) {
        float q_e = clamp(q_rd.y, 0.0, 1.0);
        q_sky = mix(skyHorizon.rgb, skyTop.rgb, pow(q_e, 0.5));
        if (q_rd.y > 0.0) q_sky += x3_stars(q_rd, starDensity * 0.01, 0.0) * starBright * 0.01 * smoothstep(0.0, 0.15, q_rd.y);
        if (q_rd.y < 0.0) q_sky = groundColor.rgb;
    }
    if (q_rd.y <= 1e-4) return vec4(q_sky, int(composite + 0.5) == 1 ? 1.0 : 0.0);
    float q_y0 = baseHeight, q_y1 = baseHeight + curtainHeight;
    float q_ta = (q_y0 - q_ro.y) / q_rd.y, q_tb = (q_y1 - q_ro.y) / q_rd.y;
    float q_t0 = max(min(q_ta, q_tb), 0.0), q_t1 = min(max(q_ta, q_tb), maxDistance);
    vec3 q_acc = vec3(0.0);
    if (q_t1 > q_t0) {
        int q_q = int(quality + 0.5);
        int q_n = q_q == 0 ? 40 : (q_q == 1 ? 80 : (q_q == 2 ? 140 : 220));
        float q_dt = (q_t1 - q_t0) / float(q_n);
        float q_j = q_ign(gl_FragCoord.xy + 17.0 * fract(aurea.time.x));
        for (int q_i = 0; q_i < 220; ++q_i) {
            if (q_i >= q_n) break;
            float q_t = q_t0 + (float(q_i) + q_j) * q_dt;
            vec3 q_p = q_ro + q_rd * q_t;
            float q_h;
            float q_d = au_density(q_p, q_h);
            if (q_d > 0.0) q_acc += au_color(q_h) * q_d * q_dt * exp(-q_t * haze * 0.05);
        }
    }
    q_acc *= intensity * 0.01 * 0.6;
    q_acc *= smoothstep(0.0, horizonFade * 0.01 + 1e-3, q_rd.y);
    float q_a = clamp(max(q_acc.r, max(q_acc.g, q_acc.b)), 0.0, 1.0);
    if (int(composite + 0.5) == 1) return vec4(q_sky + q_acc, 1.0);
    return vec4(q_acc, q_a);
}
"""
    final = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_a = x_pick(uv);
    q_a.rgb += q_up(xgb, uv).rgb * glowAmount * 0.01;
    vec4 q_src = texture(aurea_source, uv);
    int q_m = int(composite + 0.5);
    if (q_m == 1) return vec4(q_a.rgb, 1.0);
    if (q_m == 2) return vec4(q_a.rgb, clamp(max(q_a.r, max(q_a.g, q_a.b)), 0.0, 1.0));
    // additive light over the layer, optionally only where the layer is bright sky (sky mask by luma)
    float q_m2 = mix(1.0, smoothstep(skyKey * 0.01 - 0.1, skyKey * 0.01 + 0.1, px_l(q_src.rgb)), skyKeyOn);
    return vec4(q_src.rgb + q_a.rgb * q_m2 * q_src.a, q_src.a);
}"""
    p = [E("composite", "Composite", ["Add Over Layer", "Generate Sky", "Aurora Only"], 1),
         F("intensity", "Intensity (%)", 100, 0, 2000), I("bands", "Curtains", 3, 1, 5),
         F("baseHeight", "Curtain Base Height", 1.0, 0.05, 20), F("curtainHeight", "Curtain Height", 1.8, 0.1, 20),
         F("distanceAway", "Distance", 5.0, 0.5, 60), F("bandSpacing", "Curtain Spacing", 1.6, 0, 20),
         F("curtainWidth", "Curtain Thickness", 0.25, 0.01, 4), F("meander", "Meander", 2.2, 0, 20),
         F("folds", "Folds", 1.0, 0, 8), F("frequency", "Meander Frequency", 1.0, 0.05, 10),
         F("rayAmount", "Vertical Rays (%)", 70, 0, 100), F("rayDensity", "Ray Density", 7, 0.5, 60),
         F("raySpeed", "Ray Speed", 1.0, -20, 20), F("pulse", "Pulsing (%)", 40, 0, 100),
         F("pulseSpeed", "Pulse Speed", 1.2, -20, 20),
         F("topFalloff", "Top Falloff", 2.2, 0, 12), F("bottomSoft", "Lower Edge Softness", 5, 0, 100),
         F("speed", "Animation Speed (%)", 100, 0, 2000), A("evolution", "Evolution", 0, -36000, 36000),
         F("seed", "Random Seed", 0, 0, 1000),
         C("lowColor", "Lower Colour", "#2BFF88"), C("midColor", "Middle Colour", "#21E0A0"),
         C("topColor", "Upper Colour", "#9A40FF"), C("fringeColor", "Lower Fringe Colour", "#FF3D8B"),
         F("fringe", "Lower Fringe (%)", 45, 0, 100),
         F("haze", "Distance Haze", 0.5, 0, 20), F("maxDistance", "Max Distance", 60, 1, 400),
         F("horizonFade", "Horizon Fade (%)", 6, 0, 100),
         F("glowAmount", "Glow (%)", 60, 0, 1000), F("glowRadius", "Glow Radius (px)", 30, 0, 400),
         F("glowThreshold", "Glow Threshold", 0.05, 0, 4),
         vis(C("skyTop", "Sky Top", "#02040C"), "composite", 1), vis(C("skyHorizon", "Sky Horizon", "#0A1A2C"), "composite", 1),
         vis(C("groundColor", "Ground", "#010203"), "composite", 1),
         vis(F("starDensity", "Stars (%)", 60, 0, 100), "composite", 1),
         vis(F("starBright", "Star Brightness (%)", 100, 0, 1000), "composite", 1),
         vis(F("skyKeyOn", "Only Over Bright Sky (0-1)", 0, 0, 1), "composite", 0),
         vis(F("skyKey", "Sky Key Luma (%)", 20, 0, 100), "composite", 0)]
    p += cam_params(0.02, -24, 70, size=300, dist_hi=10)
    p += QUAL
    pr = [{"name": "Northern Lights", "set": {}},
          {"name": "Green Veil", "set": {"bands": 2, "topColor": "#2BFF88", "fringe": 0, "rayAmount": 40}},
          {"name": "Corona Overhead", "set": {"camPitch": -75, "distanceAway": 1.5, "bands": 4, "curtainHeight": 3.0}},
          {"name": "Red Storm", "set": {"lowColor": "#FF2E4D", "midColor": "#FF6A3D", "topColor": "#B01CFF",
                                        "intensity": 160}},
          {"name": "Fast Dancing", "set": {"speed": 400, "raySpeed": 4, "folds": 2.5}},
          {"name": "Faint Distant", "set": {"intensity": 80, "distanceAway": 12, "haze": 1}},
          {"name": "Over Footage", "set": {"composite": 0, "camPitch": -6, "intensity": 220}},
          {"name": "Pastel Dream", "set": {"lowColor": "#7CFFCB", "midColor": "#8FD3FF", "topColor": "#E29BFF",
                                           "fringe": 0}}]
    return fx("crates-aurora", "LX Crates Aurora", "Crates Aurora", "Generate",
              "Volumetric aurora: up to five meandering emissive curtains in a sky slab, folds, travelling vertical"
              " rays, pulsing, sharp lower edge with a pink fringe and soft top, a three colour height ramp, distance"
              " haze and horizon fade, glow, a generated night sky with stars or additive composite over footage"
              " (optionally only over bright sky), own or composition camera and render resolution.",
              p, _graph(head, "au_render", final), kind="shader3d", presets=pr)


# --------------------------------------------------------------------------- Cubic Fractal
def cubic_fractal():
    head = PX + CAM.replace("TARGETSCALE", "1.0") + r"""
float cf_t() { return aurea.time.x * animSpeed * 0.01 + evolution / 6.2831853; }
vec3 cf_trap;
// distance estimate of the chosen fractal; cf_trap collects an orbit trap for colouring
float cf_de(vec3 q_p) {
    q_p = x3_ry(x3_rx(q_p, objRotX), objRotY + radians(spin) * aurea.time.x) / max(objScale, 1e-3);
    int q_type = int(fractalType + 0.5);
    int q_n = int(clamp(iterations, 1.0, 14.0));
    float q_t = cf_t();
    float q_ra = foldRotA + 0.35 * sin(q_t * 1.3) * animAmount * 0.01;
    float q_rb = foldRotB + 0.35 * cos(q_t * 0.9) * animAmount * 0.01;
    vec3 q_tr = vec3(1e9);
    float q_d;
    if (q_type == 1) {                        // Mandelbox: box fold, sphere fold, scale and add
        vec3 q_z = q_p; float q_dr = 1.0;
        float q_s = mbScale + 0.25 * sin(q_t) * animAmount * 0.01;
        float q_mr2 = minRadius * minRadius;
        for (int q_i = 0; q_i < 14; ++q_i) {
            if (q_i >= q_n) break;
            q_z = clamp(q_z, -foldLimit, foldLimit) * 2.0 - q_z;
            float q_r2 = dot(q_z, q_z);
            if (q_r2 < q_mr2) { float q_f = 1.0 / q_mr2; q_z *= q_f; q_dr *= q_f; }
            else if (q_r2 < 1.0) { float q_f = 1.0 / q_r2; q_z *= q_f; q_dr *= q_f; }
            q_z = x3_rz(q_z, q_ra * 0.3);
            q_z = q_z * q_s + q_p; q_dr = q_dr * abs(q_s) + 1.0;
            q_tr = min(q_tr, abs(q_z));
        }
        q_d = length(q_z) / abs(q_dr);
    } else {                                  // folded sponge (0) or cube KIFS (2)
        vec3 q_z = q_p;
        float q_s = q_type == 0 ? 3.0 : kifsScale;
        vec3 q_o = q_type == 0 ? vec3(1.0) : vec3(offsetX, offsetY, offsetZ);
        float q_k = 1.0;
        for (int q_i = 0; q_i < 14; ++q_i) {
            if (q_i >= q_n) break;
            q_z = abs(q_z);
            if (q_z.x < q_z.y) q_z.xy = q_z.yx;
            if (q_z.x < q_z.z) q_z.xz = q_z.zx;
            if (q_z.y < q_z.z) q_z.yz = q_z.zy;
            q_z = x3_rz(x3_rx(q_z, q_ra), q_rb);
            q_z = q_z * q_s - q_o * (q_s - 1.0);
            if (q_type == 0 && q_z.z < -0.5 * q_o.z * (q_s - 1.0)) q_z.z += q_o.z * (q_s - 1.0);
            q_k *= q_s;
            q_tr = min(q_tr, abs(q_z));
        }
        vec3 q_b = abs(q_z) - vec3(1.0);
        q_d = (length(max(q_b, 0.0)) + min(max(q_b.x, max(q_b.y, q_b.z)), 0.0)) / q_k;
    }
    cf_trap = q_tr;
    return q_d * max(objScale, 1e-3);
}
vec3 cf_normal(vec3 q_p, float q_e) {
    vec2 q_k = vec2(1.0, -1.0);
    return normalize(q_k.xyy * cf_de(q_p + q_k.xyy * q_e) + q_k.yyx * cf_de(q_p + q_k.yyx * q_e) +
                     q_k.yxy * cf_de(q_p + q_k.yxy * q_e) + q_k.xxx * cf_de(q_p + q_k.xxx * q_e));
}
float cf_shadow(vec3 q_p, vec3 q_l, float q_e) {
    float q_s = 1.0, q_t = q_e * 4.0;
    for (int q_i = 0; q_i < 40; ++q_i) {
        float q_h = cf_de(q_p + q_l * q_t);
        q_s = min(q_s, shadowSoft * q_h / q_t);
        q_t += clamp(q_h, q_e, 0.25);
        if (q_s < 0.002 || q_t > 6.0) break;
    }
    return clamp(q_s, 0.0, 1.0);
}
float cf_ao(vec3 q_p, vec3 q_n) {
    float q_o = 0.0, q_w = 1.0;
    for (int q_i = 1; q_i <= 5; ++q_i) {
        float q_h = 0.02 * aoRadius * float(q_i);
        q_o += (q_h - cf_de(q_p + q_n * q_h)) * q_w; q_w *= 0.6;
    }
    return clamp(1.0 - q_o * 6.0 / max(aoRadius, 0.01), 0.0, 1.0);
}
vec3 cf_bg(vec3 q_rd, vec2 uv) {
    int q_b = int(background + 0.5);
    if (q_b == 1) return mix(bgBottom.rgb, bgTop.rgb, q_rd.y * 0.5 + 0.5);
    if (q_b == 2) return aurea_unpremultiply(texture(aurea_source, uv)).rgb;
    return vec3(0.0);
}
vec4 cf_render(vec2 uv) {
    vec3 q_ro, q_rd;
    x3_ray(uv, q_ro, q_rd);
    int q_q = int(quality + 0.5);
    int q_n = q_q == 0 ? 80 : (q_q == 1 ? 140 : (q_q == 2 ? 220 : 320));
    float q_pix = 2.0 * tan(radians(camFov) * 0.5) / aurea.comp.y / max(aurea.layer.z, 0.01) * detail;
    float q_t = 0.0, q_glow = 0.0; bool q_hit = false;
    float q_tmax = maxDistance;
    float q_eps = 1e-4;
    for (int q_i = 0; q_i < 320; ++q_i) {
        if (q_i >= q_n) break;
        vec3 q_p = q_ro + q_rd * q_t;
        float q_d = cf_de(q_p);
        q_eps = max(q_t * q_pix, 2e-5);
        q_glow += exp(-q_d * 40.0 / max(glowWidth, 0.01)) * 0.02;
        if (q_d < q_eps) { q_hit = true; break; }
        q_t += q_d * stepFactor;
        if (q_t > q_tmax) break;
    }
    vec3 q_bgc = cf_bg(q_rd, uv);
    float q_bga = int(background + 0.5) == 0 ? 0.0 : 1.0;
    vec3 q_gl = glowColor.rgb * q_glow * fractalGlow * 0.01;
    if (!q_hit) return vec4(q_bgc * q_bga + q_gl, max(q_bga, clamp(px_l(q_gl), 0.0, 1.0)));
    vec3 q_p = q_ro + q_rd * q_t;
    vec3 q_tr = cf_trap;
    vec3 q_nr = cf_normal(q_p, q_eps * 0.5);
    // orbit trap colouring
    float q_c = clamp(pow(clamp(min(q_tr.x, min(q_tr.y, q_tr.z)) * trapScale, 0.0, 1.0), 0.6), 0.0, 1.0);
    vec3 q_alb = mix(colorA.rgb, colorB.rgb, q_c);
    q_alb = mix(q_alb, colorC.rgb, smoothstep(0.6, 1.0, clamp(length(q_tr) * trapScale * 0.3, 0.0, 1.0)) * colorCAmount * 0.01);
    vec3 q_L = normalize(vec3(cos(lightHeight) * sin(lightAngle), sin(lightHeight), -cos(lightHeight) * cos(lightAngle)));
    float q_dif = max(dot(q_nr, q_L), 0.0);
    float q_sh = shadows > 0.5 && q_dif > 0.0 ? cf_shadow(q_p + q_nr * q_eps * 2.0, q_L, q_eps) : 1.0;
    float q_ao = mix(1.0, cf_ao(q_p, q_nr), aoAmount * 0.01);
    vec3 q_h = normalize(q_L - q_rd);
    float q_sp = pow(max(dot(q_nr, q_h), 0.0), mix(4.0, 200.0, gloss * 0.01)) * specular * 0.01;
    float q_fr = pow(1.0 - max(dot(q_nr, -q_rd), 0.0), 4.0) * rim * 0.01;
    float q_sky = 0.5 + 0.5 * q_nr.y;
    vec3 q_col = q_alb * (lightColor.rgb * q_dif * q_sh * lightIntensity * 0.01 + ambientColor.rgb * q_sky * ambient * 0.01 * q_ao)
               + lightColor.rgb * q_sp * q_sh + q_fr * ambientColor.rgb * q_ao;
    q_col *= mix(1.0, q_ao, 0.5);
    float q_fog = 1.0 - exp(-q_t * fog * 0.05);
    q_col = mix(q_col, fogColor.rgb, q_fog);
    if (q_bga > 0.0) q_col = mix(q_col, q_bgc, q_fog * 0.0);
    return vec4(q_col + q_gl, 1.0);
}
"""
    final = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_a = x_pick(uv);
    vec3 q_g = q_up(xgb, uv).rgb * bloom * 0.01;
    q_a.rgb += q_g;
    q_a.a = clamp(max(q_a.a, px_l(q_g)), 0.0, 1.0);
    vec4 q_src = texture(aurea_source, uv);
    if (int(background + 0.5) == 0 && overLayer > 0.5) return q_a + q_src * (1.0 - q_a.a);
    return q_a;
}"""
    p = [E("fractalType", "Fractal", ["Folded Sponge", "Mandelbox", "Cube KIFS"], 0),
         I("iterations", "Iterations", 5, 1, 14),
         F("objScale", "Object Scale", 1.0, 0.05, 20), A("objRotX", "Rotate X", 20), A("objRotY", "Rotate Y", 35),
         F("spin", "Spin (deg/s)", 8, -360, 360),
         A("foldRotA", "Fold Twist A", 0), A("foldRotB", "Fold Twist B", 0),
         F("animAmount", "Fold Animation (%)", 30, 0, 300), F("animSpeed", "Fold Animation Speed (%)", 100, 0, 2000),
         A("evolution", "Evolution", 0, -36000, 36000),
         vis(F("mbScale", "Mandelbox Scale", -1.8, -4, 4), "fractalType", 1),
         vis(F("minRadius", "Mandelbox Min Radius", 0.5, 0.01, 1), "fractalType", 1),
         vis(F("foldLimit", "Mandelbox Fold Limit", 1.0, 0.1, 3), "fractalType", 1),
         vis(F("kifsScale", "KIFS Scale", 2.0, 1.05, 4), "fractalType", 2),
         vis(F("offsetX", "KIFS Offset X", 1.0, 0, 3), "fractalType", 2),
         vis(F("offsetY", "KIFS Offset Y", 0.6, 0, 3), "fractalType", 2),
         vis(F("offsetZ", "KIFS Offset Z", 0.4, 0, 3), "fractalType", 2),
         C("colorA", "Colour A", "#1B2A49"), C("colorB", "Colour B", "#E8C07D"), C("colorC", "Colour C", "#FF5A36"),
         F("colorCAmount", "Colour C (%)", 40, 0, 100), F("trapScale", "Colour Scale", 1.5, 0.01, 20),
         A("lightAngle", "Light Direction", -35), A("lightHeight", "Light Height", 45, -90, 90),
         C("lightColor", "Light Colour", "#FFF2E0"), F("lightIntensity", "Light Intensity (%)", 120, 0, 1000),
         C("ambientColor", "Ambient Colour", "#6F86B8"), F("ambient", "Ambient (%)", 35, 0, 400),
         B("shadows", "Soft Shadows", True), F("shadowSoft", "Shadow Hardness", 10, 1, 64),
         F("aoAmount", "Ambient Occlusion (%)", 80, 0, 100), F("aoRadius", "Occlusion Radius", 1.0, 0.05, 10),
         F("specular", "Specular (%)", 50, 0, 400), F("gloss", "Glossiness (%)", 60, 0, 100),
         F("rim", "Rim Light (%)", 30, 0, 400),
         F("fractalGlow", "Edge Glow (%)", 0, 0, 1000), F("glowWidth", "Edge Glow Width", 1.0, 0.05, 20),
         C("glowColor", "Glow Colour", "#46A8FF"),
         F("fog", "Fog", 1.0, 0, 50), C("fogColor", "Fog Colour", "#0B0F18"),
         E("background", "Background", ["Transparent", "Gradient", "Layer"], 1),
         vis(C("bgTop", "Background Top", "#121826"), "background", 1),
         vis(C("bgBottom", "Background Bottom", "#04060A"), "background", 1),
         vis(B("overLayer", "Composite Over Layer", False), "background", 0),
         F("bloom", "Bloom (%)", 30, 0, 1000), F("glowRadius", "Bloom Radius (px)", 24, 0, 400),
         F("glowThreshold", "Bloom Threshold", 0.7, 0, 8),
         F("detail", "Detail (surface precision)", 1.0, 0.1, 8), F("stepFactor", "Step Factor", 0.9, 0.2, 1),
         F("maxDistance", "Max Distance", 20, 1, 400)]
    p += cam_params(3.2, 18, 45, yaw=25, size=300, dist_hi=100)
    p += QUAL
    pr = [{"name": "Menger Sponge", "set": {}},
          {"name": "Close Up Sponge", "set": {"camDist": 2.3, "fog": 2, "iterations": 6, "camFov": 55, "camPitch": 30}},
          {"name": "Mandelbox Temple", "set": {"fractalType": 1, "camDist": 3.2, "objScale": 0.45, "iterations": 10, "camFov": 60,
                                               "colorA": "#2A1B3D", "colorB": "#D4A373"}},
          {"name": "Twisted Cubes", "set": {"fractalType": 2, "foldRotA": 25, "foldRotB": 10, "iterations": 8}},
          {"name": "Neon Wireframe Glow", "set": {"fractalGlow": 500, "background": 0, "lightIntensity": 30,
                                                  "colorA": "#050505", "colorB": "#111111"}},
          {"name": "Gold Relic", "set": {"colorA": "#3A2A0B", "colorB": "#FFD36B", "specular": 220, "gloss": 85}},
          {"name": "Breathing Structure", "set": {"animAmount": 150, "animSpeed": 60}},
          {"name": "Ice Crystal", "set": {"fractalType": 2, "colorA": "#BDE9FF", "colorB": "#FFFFFF",
                                          "ambientColor": "#7FC8FF", "fog": 2, "fogColor": "#CFE8FF"}}]
    return fx("crates-cubic-fractal", "LX Crates Cubic Fractal", "Crates Cubic Fractal", "Generate",
              "Ray-marched 3D box fractals: folded Menger sponge, Mandelbox and cube KIFS with iterations, scale,"
              " offsets, fold twists and their animation, object rotation and spin; orbit trap colouring in three"
              " colours, key and ambient light, soft shadows, ambient occlusion, specular, rim, edge glow, fog,"
              " bloom, gradient / layer / transparent background, own or composition camera.",
              p, _graph(head, "cf_render", final), kind="shader3d", presets=pr)


# --------------------------------------------------------------------------- Black Hole
def black_hole():
    head = PX + CAM.replace("TARGETSCALE", "4.0") + STARS + r"""
// project a scene direction to layer uv through the camera that produced the primary rays
vec2 bh_proj(vec3 q_d, vec3 q_F, vec3 q_R, vec3 q_U, float q_sx, float q_sy) {
    return vec2(0.5 + 0.5 * dot(q_d, q_R) / dot(q_d, q_F) / q_sx, 0.5 + 0.5 * dot(q_d, q_U) / dot(q_d, q_F) / q_sy);
}
vec3 bh_temp(float q_x) {       // emission colour along a temperature ramp (0 cool .. 1 hot)
    q_x = clamp(q_x, 0.0, 1.5);
    vec3 q_c = q_x < 0.5 ? mix(outerColor.rgb, midColor.rgb, q_x * 2.0) : mix(midColor.rgb, innerColor.rgb, min(q_x * 2.0 - 1.0, 1.0));
    return q_c * (q_x > 1.0 ? 1.0 + (q_x - 1.0) * 2.0 : 1.0);
}
vec4 bh_render(vec2 uv) {
    vec3 q_ro, q_rd;
    x3_ray(uv, q_ro, q_rd);
    // camera basis from the rays at the centre and edges (works for both camera modes)
    vec3 q_o2, q_F, q_dx, q_dy;
    x3_ray(vec2(0.5), q_o2, q_F);
    x3_ray(vec2(1.0, 0.5), q_o2, q_dx);
    x3_ray(vec2(0.5, 1.0), q_o2, q_dy);
    vec3 q_R = normalize(q_dx - q_F * dot(q_dx, q_F));
    vec3 q_U = normalize(q_dy - q_F * dot(q_dy, q_F));
    float q_sx = dot(q_dx, q_R) / dot(q_dx, q_F), q_sy = dot(q_dy, q_U) / dot(q_dy, q_F);
    // scene units: one unit = Schwarzschild radius; move the hole and tilt the disc
    vec3 q_c = vec3(holePos.x - 0.5, 0.5 - holePos.y, 0.0) * 8.0;
    vec3 q_p = (q_ro - q_c) / max(holeSize, 1e-3);
    vec3 q_v = q_rd;
    q_p = x3_rz(x3_rx(q_p, -discTilt), -discRoll); q_v = x3_rz(x3_rx(q_v, -discTilt), -discRoll);
    vec3 q_L = cross(q_p, q_v);
    float q_h2 = dot(q_L, q_L);
    float q_rin = discInner, q_rout = max(discOuter, discInner + 0.1);
    float q_t = aurea.time.x * rotSpeed * 0.01 + evolution / 6.2831853;
    int q_q = int(quality + 0.5);
    int q_n = q_q == 0 ? 160 : (q_q == 1 ? 280 : (q_q == 2 ? 420 : 600));
    vec3 q_col = vec3(0.0); float q_T = 1.0; bool q_hole = false;
    float q_esc = max(length(q_p) * 1.2, q_rout * 1.6 + 4.0);
    float q_j = q_ign(gl_FragCoord.xy);
    float q_spin = spinDir > 0.5 ? -1.0 : 1.0;
    for (int q_i = 0; q_i < 600; ++q_i) {
        if (q_i >= q_n) break;
        float q_r = length(q_p);
        if (q_r < 1.0) { q_hole = true; break; }
        if (q_r > q_esc && dot(q_p, q_v) > 0.0) break;
        // step: proportional to r, and kept below half the disc thickness near the plane
        float q_dt = clamp(0.08 * q_r, 0.02, 2.0);
        float q_rr = length(q_p.xz);
        float q_hh = max(discThickness * 0.01 * q_rr, 0.01);
        if (showDisc > 0.5 && q_rr > q_rin * 0.7 && q_rr < q_rout * 1.3)
            q_dt = min(q_dt, max(abs(q_p.y) - 2.5 * q_hh, 0.0) + q_hh * 0.45);
        if (q_i == 0) q_dt *= q_j;
        // accretion disc (volumetric)
        if (showDisc > 0.5 && abs(q_p.y) < 3.0 * q_hh && q_rr > q_rin * 0.7 && q_rr < q_rout * 1.3) {
            float q_prof = exp(-q_p.y * q_p.y / (q_hh * q_hh));
            float q_rad = smoothstep(q_rin * 0.92, q_rin * 1.12, q_rr) * (1.0 - smoothstep(q_rout * 0.6, q_rout, q_rr));
            float q_ang = atan(q_p.z, q_p.x) + q_spin * q_t * 6.0 * pow(q_rin / q_rr, 1.5);   // Keplerian shear
            vec3 q_nq = vec3(q_rr * radialDetail, cos(q_ang) * swirlDetail, sin(q_ang) * swirlDetail);
            float q_nz = q_fbm(q_nq + vec3(0.0, 0.0, q_p.y * 2.0) + seed, 4, 0.55, 2.1) * 0.5 + 0.5;
            float q_den = q_prof * q_rad * mix(1.0, q_nz * 1.6, turbulence * 0.01) * density * 0.01;
            if (q_den > 1e-4) {
                // Doppler factor of the orbiting gas seen along the photon direction (towards the camera: -v)
                vec3 q_vel = normalize(vec3(-q_p.z, 0.0, q_p.x)) * q_spin;
                float q_beta = clamp(sqrt(0.5 / max(q_rr - 1.0, 0.2)), 0.0, 0.85);
                float q_g = 1.0 / sqrt(1.0 - q_beta * q_beta);
                float q_D = 1.0 / (q_g * (1.0 - q_beta * dot(q_vel, -normalize(q_v))));
                float q_D3 = mix(1.0, q_D * q_D * q_D, doppler * 0.01);
                float q_red = mix(1.0, sqrt(max(1.0 - 1.0 / q_rr, 0.02)), redshift * 0.01);
                float q_temp = pow(q_rin / q_rr, 0.75) * mix(1.0, q_D, doppler * 0.006) * q_red;
                vec3 q_e = bh_temp(q_temp) * q_D3 * q_red * (0.4 + 0.6 * q_nz);
                float q_a = 1.0 - exp(-q_den * q_dt * 12.0 * discOpacity * 0.01);
                q_col += q_T * q_e * q_den * q_dt * 12.0 * brightness * 0.01;
                q_T *= 1.0 - q_a;
                if (q_T < 0.01) break;
            }
        }
        // photon acceleration in Schwarzschild geometry (unit rs): a = -1.5 h^2 p / r^5
        vec3 q_acc = -1.5 * q_h2 * q_p / pow(q_r, 5.0) * lensing * 0.01;
        q_v += q_acc * q_dt;
        q_p += q_v * q_dt;
    }
    int q_bgm = int(background + 0.5);
    vec3 q_bg = vec3(0.0); float q_ba = 1.0;
    if (!q_hole) {
        vec3 q_d = normalize(q_v);
        q_d = x3_rx(x3_rz(q_d, discRoll), discTilt);      // back to camera space
        if (q_bgm == 0) {
            float q_fw = dot(q_d, q_F);
            vec2 q_u = bh_proj(q_d, q_F, q_R, q_U, q_sx, q_sy);
            vec4 q_s = texture(aurea_source, clamp(q_u, 0.0, 1.0));
            // rays bent backwards see the mirrored layer, fading into the star field
            vec3 q_st = x3_stars(q_d, starDensity * 0.01, nebula * 0.01) * starBright * 0.01;
            q_bg = mix(q_st, q_s.rgb, smoothstep(0.05, 0.3, q_fw));
        } else if (q_bgm == 1) q_bg = x3_stars(q_d, starDensity * 0.01, nebula * 0.01) * starBright * 0.01;
        else q_ba = 0.0;
    }
    float q_a = q_hole ? 1.0 : (q_bgm == 2 ? 1.0 - q_T : 1.0);
    return vec4(q_col + q_bg * q_T * q_ba, q_a);
}
"""
    final = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_a = x_pick(uv);
    vec3 q_g = q_up(xgb, uv).rgb * glowAmount * 0.01;
    q_a.rgb += q_g;
    q_a.a = clamp(max(q_a.a, px_l(q_g)), 0.0, 1.0);
    if (int(background + 0.5) == 2 && overLayer > 0.5) return q_a + texture(aurea_source, uv) * (1.0 - q_a.a);
    return q_a;
}"""
    p = [F("holeSize", "Size (event horizon radius)", 1.0, 0.01, 50), PT("holePos", "Position"),
         F("lensing", "Lensing (%)", 100, 0, 400),
         B("showDisc", "Accretion Disc", True),
         F("discInner", "Disc Inner Radius", 3.0, 1.05, 50), F("discOuter", "Disc Outer Radius", 9, 1.5, 200),
         F("discThickness", "Disc Thickness (%)", 1.6, 0.2, 60), F("density", "Disc Density (%)", 100, 0, 1000),
         F("discOpacity", "Disc Opacity (%)", 60, 0, 400), F("brightness", "Disc Brightness (%)", 55, 0, 5000),
         A("discTilt", "Disc Tilt", 0, -180, 180), A("discRoll", "Disc Roll", -8, -180, 180),
         F("turbulence", "Turbulence (%)", 80, 0, 100), F("radialDetail", "Ring Detail", 7.0, 0.1, 40),
         F("swirlDetail", "Swirl Detail", 2.5, 0.1, 40),
         F("rotSpeed", "Rotation Speed (%)", 100, -2000, 2000), B("spinDir", "Reverse Spin", False),
         A("evolution", "Evolution", 0, -36000, 36000), F("seed", "Random Seed", 0, 0, 1000),
         F("doppler", "Doppler Beaming (%)", 70, 0, 100), F("redshift", "Gravitational Redshift (%)", 80, 0, 100),
         C("innerColor", "Hot Colour", "#FFF4E6"), C("midColor", "Warm Colour", "#FFB347"),
         C("outerColor", "Cool Colour", "#B5300B"),
         E("background", "Background", ["Layer (lensed)", "Procedural Stars", "None (transparent)"], 0),
         F("starDensity", "Stars (%)", 50, 0, 100), F("starBright", "Star Brightness (%)", 100, 0, 1000),
         F("nebula", "Nebula (%)", 30, 0, 400),
         vis(B("overLayer", "Composite Over Layer", True), "background", 2),
         F("glowAmount", "Glow (%)", 30, 0, 1000), F("glowRadius", "Glow Radius (px)", 40, 0, 400),
         F("glowThreshold", "Glow Threshold", 0.9, 0, 8)]
    p += cam_params(26, 13, 40, size=60, dist_hi=400)
    p += QUAL
    pr = [{"name": "Interstellar Style Disc", "set": {}},
          {"name": "Face On", "set": {"camPitch": 80, "camDist": 30}},
          {"name": "Edge On", "set": {"camPitch": 1, "discRoll": 0}},
          {"name": "Lens Only (no disc)", "set": {"showDisc": False, "lensing": 160}},
          {"name": "Blue Hot", "set": {"innerColor": "#E8F3FF", "midColor": "#7FB6FF", "outerColor": "#2A3BA8"}},
          {"name": "Thick Stormy Disc", "set": {"discThickness": 8, "turbulence": 100, "density": 220}},
          {"name": "Close Approach", "set": {"camDist": 12, "camFov": 70, "discOuter": 14}},
          {"name": "Stars Background", "set": {"background": 1, "nebula": 120}},
          {"name": "Over Footage (transparent)", "set": {"background": 2}}]
    return fx("crates-black-hole", "LX Crates Black Hole", "Crates Black Hole", "Generate",
              "Black hole renderer: every ray is integrated through a Schwarzschild-like 1/r^4 photon acceleration,"
              " giving the shadow, photon ring and Einstein ring; a volumetric flared accretion disc (inner and outer"
              " radius, thickness, density, opacity, turbulence, Keplerian shear, tilt) with Doppler beaming,"
              " gravitational redshift and a temperature ramp; the layer itself or a procedural star field and"
              " nebula is lensed; glow, own or composition camera, render resolution and quality.",
              p, _graph(head, "bh_render", final), kind="shader3d", presets=pr)


# --------------------------------------------------------------------------- 3D Displace
def displace3d():
    g = G()
    g.add(PX + r"""
vec4 aurea_main(vec2 uv) {
    int q_s = int(heightSource + 0.5);
    float q_h;
    if (q_s == 1 && mapLayer_connected) q_h = px_l(aurea_unpremultiply(texture(mapLayer, aurea_layer_uv(uv))).rgb);
    else if (q_s == 2 && mapLayer_connected) q_h = texture(mapLayer, aurea_layer_uv(uv)).a;
    else if (q_s == 3) {
#ifdef AUREA_DEPTH_VALID
        q_h = AUREA_DEPTH_VALID ? 1.0 - clamp((aurea_depth(uv) - depthNear) / max(depthFar - depthNear, 1.0), 0.0, 1.0) : 0.0;
#else
        q_h = 0.0;
#endif
    } else {
        vec4 q_c = texture(aurea_source, uv);
        q_h = px_l(aurea_unpremultiply(q_c).rgb) * (alphaZero > 0.5 ? q_c.a : 1.0);
    }
    q_h = pow(clamp(q_h, 0.0, 1.0), exp2(-contrast * 0.02));
    if (invertHeight > 0.5) q_h = 1.0 - q_h;
    return vec4(q_h, q_h, q_h, 1.0);
}""", "dhh", 0.5)
    hb = dir_gauss(g, "dhs", "dhh", "smoothing", "vec2(1.0, 0.0)", "vec2(0.0, 1.0)", 0.5, prelude=PX)
    head = PX + re.sub(r"//COMP_BEGIN.*?//COMP_END", "", CAM.replace("TARGETSCALE", "1.0"), flags=re.S) + r"""
float d3_asp() { return aurea.layer.x / aurea.layer.y; }
vec2 d3_uv(vec2 q_xz) { return vec2(q_xz.x / d3_asp() + 0.5, 0.5 - q_xz.y); }
float d3_h(vec2 q_xz) {
    vec2 q_u = d3_uv(q_xz);
    if (q_u.x < 0.0 || q_u.y < 0.0 || q_u.x > 1.0 || q_u.y > 1.0) return -1e3;
    return (q_up(dhsb, q_u).r + baseOffset * 0.01) * heightAmount * 0.01 * 0.5;
}
vec4 d3_render(vec2 uv) {
    vec3 q_ro, q_rd;
    x3_ray(uv, q_ro, q_rd);
    float q_A = d3_asp();
    float q_hmax = max(heightAmount * 0.01 * 0.5 * (1.0 + baseOffset * 0.01), 0.0) + 1e-3;
    float q_hmin = min(heightAmount * 0.01 * 0.5 * baseOffset * 0.01, 0.0) - 1e-3;
    vec3 q_lo = vec3(-q_A * 0.5, q_hmin, -0.5), q_hi = vec3(q_A * 0.5, q_hmax, 0.5);
    vec3 q_iv = 1.0 / (q_rd + sign(q_rd + 1e-12) * 1e-9);
    vec3 q_ta = (q_lo - q_ro) * q_iv, q_tb = (q_hi - q_ro) * q_iv;
    vec3 q_mn = min(q_ta, q_tb), q_mx = max(q_ta, q_tb);
    float q_t0 = max(max(q_mn.x, max(q_mn.y, q_mn.z)), 0.0), q_t1 = min(q_mx.x, min(q_mx.y, q_mx.z));
    vec4 q_bgc = int(background + 0.5) == 1 ? vec4(bgColor.rgb, 1.0) : vec4(0.0);
    if (q_t1 <= q_t0) return q_bgc;
    int q_q = int(quality + 0.5);
    int q_n = q_q == 0 ? 96 : (q_q == 1 ? 192 : (q_q == 2 ? 320 : 512));
    float q_dt = (q_t1 - q_t0) / float(q_n);
    float q_t = q_t0, q_prev = q_t0; bool q_hit = false;
    for (int q_i = 0; q_i <= 512; ++q_i) {
        if (q_i > q_n) break;
        vec3 q_p = q_ro + q_rd * q_t;
        if (q_p.y <= d3_h(q_p.xz)) { q_hit = true; break; }
        q_prev = q_t; q_t += q_dt;
    }
    if (!q_hit) return q_bgc;
    float q_a = q_prev, q_b = q_t;                     // refine the crossing
    for (int q_i = 0; q_i < 8; ++q_i) {
        float q_m = 0.5 * (q_a + q_b);
        vec3 q_p = q_ro + q_rd * q_m;
        if (q_p.y <= d3_h(q_p.xz)) q_b = q_m; else q_a = q_m;
    }
    vec3 q_p = q_ro + q_rd * q_b;
    vec2 q_u = d3_uv(q_p.xz);
    vec4 q_c = texture(aurea_source, q_u);
    bool q_side = q_p.y < d3_h(q_p.xz) - q_dt * 2.0;   // hit a side wall of the slab
    float q_e = 1.5 / aurea.layer.y;
    float q_hx = d3_h(q_p.xz + vec2(q_e, 0.0)) - d3_h(q_p.xz - vec2(q_e, 0.0));
    float q_hz = d3_h(q_p.xz + vec2(0.0, q_e)) - d3_h(q_p.xz - vec2(0.0, q_e));
    vec3 q_nr = normalize(vec3(-q_hx, 2.0 * q_e, -q_hz));
    vec3 q_L = normalize(vec3(cos(lightHeight) * sin(lightAngle), sin(lightHeight), -cos(lightHeight) * cos(lightAngle)));
    float q_dif = max(dot(q_nr, q_L), 0.0);
    float q_sh = 1.0;
    if (shadows > 0.5 && q_dif > 0.0) {
        float q_st = 0.004;
        for (int q_i = 0; q_i < 48; ++q_i) {
            vec3 q_s = q_p + q_nr * 0.002 + q_L * q_st;
            if (q_s.y > q_hmax) break;
            float q_hh = d3_h(q_s.xz);
            if (q_hh < -100.0) break;
            q_sh = min(q_sh, clamp((q_s.y - q_hh) / (q_st * 0.12 * shadowSoft) , 0.0, 1.0));
            q_st += 0.004 + q_st * 0.06;
        }
    }
    vec3 q_alb = aurea_unpremultiply(q_c).rgb;
    float q_lit = mix(1.0, ambient * 0.01 + q_dif * q_sh * lightIntensity * 0.01, lighting * 0.01);
    vec3 q_H = normalize(q_L - q_rd);
    vec3 q_col = q_alb * q_lit + lightColor.rgb * pow(max(dot(q_nr, q_H), 0.0), 40.0) * specular * 0.01 * q_sh;
    if (q_side) q_col *= sideShade * 0.01;
    // grid lines in layer space
    if (gridAmount > 0.0) {
        vec2 q_g = q_u * vec2(gridLines * q_A, gridLines);
        vec2 q_w = fwidth(q_g) * gridWidth;
        vec2 q_l = smoothstep(q_w, vec2(0.0), abs(fract(q_g + 0.5) - 0.5));
        q_col = mix(q_col, gridColor.rgb, max(q_l.x, q_l.y) * gridAmount * 0.01);
    }
    float q_al = q_c.a;
    if (alphaFromHeight > 0.5) q_al = max(q_al, 1.0);
    vec4 q_out = vec4(q_col * q_al, q_al);
    float q_fog = 1.0 - exp(-max(q_b - camDist * 0.6, 0.0) * fog * 0.2);
    q_out.rgb = mix(q_out.rgb, fogColor.rgb * q_out.a, q_fog);
    return q_out + q_bgc * (1.0 - q_out.a);
}
"""
    for k, (nm, sc) in enumerate((("xf", 1.0), ("xh", 0.5))):
        g.add(head + f"""
vec4 aurea_main(vec2 uv) {{
    if (int(renderRes + 0.5) != {k}) return vec4(0.0);
    return d3_render(uv);
}}""", nm, sc, [hb])
    g.final(PX + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_c = int(renderRes + 0.5) == 0 ? texture(xf, uv) : q_up(xh, uv);
    if (int(heightView + 0.5) == 1) { float q_h = q_up(dhsb, uv).r; return vec4(vec3(q_h), 1.0); }
    return q_c;
}""", ["xf", "xh", hb])
    p = [E("heightSource", "Height From", ["Layer Luma", "Map Layer Luma", "Map Layer Alpha", "Scene Depth"], 0),
         LI("mapLayer", "Height Map Layer"),
         vis(F("depthNear", "Depth Near (px)", 400, 0, 100000), "heightSource", 3),
         vis(F("depthFar", "Depth Far (px)", 4000, 1, 200000), "heightSource", 3),
         F("heightAmount", "Height (%)", 20, -400, 400), F("baseOffset", "Base Offset (%)", 0, -100, 100),
         F("contrast", "Height Contrast", 0, -100, 100), B("invertHeight", "Invert Height", False),
         F("smoothing", "Smoothing (px)", 6, 0, 200), B("alphaZero", "Transparent Areas Are Low", True),
         A("lightAngle", "Light Direction", -40), A("lightHeight", "Light Height", 40, -90, 90),
         C("lightColor", "Light Colour", "#FFFFFF"),
         F("lighting", "Lighting Amount (%)", 70, 0, 100), F("lightIntensity", "Light Intensity (%)", 110, 0, 400),
         F("ambient", "Ambient (%)", 35, 0, 200), F("specular", "Specular (%)", 10, 0, 400),
         B("shadows", "Shadows", True), F("shadowSoft", "Shadow Softness", 1.0, 0.05, 20),
         F("sideShade", "Side Wall Brightness (%)", 45, 0, 200),
         F("gridAmount", "Grid (%)", 0, 0, 100), F("gridLines", "Grid Lines", 30, 1, 400),
         F("gridWidth", "Grid Line Width", 1.0, 0.2, 8), C("gridColor", "Grid Colour", "#7FE6FF"),
         F("fog", "Depth Fog", 0, 0, 50), C("fogColor", "Fog Colour", "#000000"),
         E("background", "Background", ["Transparent", "Colour"], 0),
         vis(C("bgColor", "Background Colour", "#0B0D12"), "background", 1),
         B("alphaFromHeight", "Solid Surface (ignore layer alpha)", False),
         E("heightView", "View", ["Render", "Height Map"], 0)]
    p += [A("camYaw", "Camera Yaw", 0), A("camPitch", "Camera Pitch", 35, -89, 89),
          F("camDist", "Camera Distance", 1.5, 0.05, 50), F("camFov", "Field Of View", 40, 1, 170),
          F("camOrbit", "Orbit Speed (deg/s)", 0, -360, 360), PT("camTarget", "Look Offset", (0.5, 0.5)),
          E("renderRes", "Render Resolution", ["Full", "Half"], 0),
          E("quality", "Quality", ["Draft", "Normal", "High", "Best"], 1)]
    pr = [{"name": "Relief Tilt", "set": {}},
          {"name": "Terrain From Luma", "set": {"heightAmount": 60, "smoothing": 8, "camPitch": 30, "camYaw": 25}},
          {"name": "Top Down Relief", "set": {"camPitch": 80, "heightAmount": 40}},
          {"name": "Hologram Grid", "set": {"gridAmount": 80, "background": 1, "lighting": 40}},
          {"name": "Deep Extrude", "set": {"heightAmount": 65, "smoothing": 2, "sideShade": 30}},
          {"name": "Inverted Dents", "set": {"invertHeight": True, "heightAmount": 50}},
          {"name": "Slow Orbit", "set": {"camOrbit": 12}},
          {"name": "Low Angle Drama", "set": {"camPitch": 12, "camDist": 1.4, "lightHeight": 12, "shadowSoft": 0.4}}]
    return fx("crates-3d-displace", "LX Crates 3D Displace", "Crates 3D Displace", "Perspective",
              "Turns the layer into a 3D height field: height from the layer's luma, a map layer's luma or alpha,"
              " or scene depth, with amount, offset, contrast, invert and smoothing; ray traced from an orbit camera"
              " with binary refined hits, lighting, shadows, specular, side walls, grid overlay, depth fog,"
              " background and a height map view.",
              p, g.passes, kind="shader3d", depth="half", presets=pr)


EFFECTS = [aurora(), cubic_fractal(), black_hole(), displace3d()]
