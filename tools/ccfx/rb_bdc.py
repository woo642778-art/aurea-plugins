"""Buena Depth Cue counterparts (Depth, Atmosphere, Rack Focus, Camera Mapper, Falloff Lighting, Flipside).

The originals read each layer's 3D position against the comp camera. An AUREA effect does not see the comp camera, so
every tool here takes its depth from one shared source: the layer's own distance (a value, keyframable, which
reproduces the per-layer behaviour), a depth map layer, the layer's luminance, a vertical gradient (ground plane) or a
radial gradient. Depth is expressed in the same distance units as the near / far controls.

Depth: the depth as a greyscale or gradient-coloured map with range, gamma and invert.
Atmosphere: distance fog with linear / exponential / exponential-squared density between start and end, height fog,
drifting turbulent fog, light scattering (a blurred copy of the bright parts glowing through the fog) and
desaturation with distance.
Rack Focus: depth-of-field blur: circle of confusion from focus distance and depth of field, a golden-angle gather
that rejects sharper background samples behind a pixel, a polygonal iris, highlight boost and an animatable focus.
Camera Mapper: the layer projected onto its own depth relief and seen from a moved camera (truck, pedestal, dolly,
orbit): the source position is found per pixel by a ray search through the smoothed parallax map (nearest surface
wins), so near parts move more than far parts and occlude them; uncovered areas stretch.
Falloff Lighting: up to two point lights placed in depth; each pixel's 3D position (x, y, depth) gives the distance
to the light, with inverse-square or linear falloff, radius, colour, intensity, ambient, and optional Lambert shading
from normals derived from the depth relief.
Flipside: the layer turns over like a card around a horizontal or vertical axis in perspective, revealing a back
layer (correctly oriented or mirrored), with shading by angle and an optional thickness edge.
"""
from lib import F, I, A, PT, C, B, E, LI, GR, vis
from px_common import G, PX, fx, dir_gauss

DEPTH = r"""
float bd_depth(vec2 q_u) {             // distance units (same as nearDist / farDist)
    int q_m = int(depthSource + 0.5);
    if (q_m == 0) return layerDistance;
    float q_t;
    if (q_m == 1) {
        if (!depthLayer_connected) return layerDistance;
        vec4 q_d = texture(depthLayer, aurea_layer_uv(q_u));
        q_t = int(depthChannel + 0.5) == 0 ? px_l(px_tosrgb(q_d.rgb)) : (int(depthChannel + 0.5) == 1 ? q_d.r : q_d.a);
    } else if (q_m == 2) {
        vec4 q_c = texture(aurea_source, q_u);
        q_t = px_l(px_tosrgb(aurea_unpremultiply(q_c).rgb));
    } else if (q_m == 3) {
        q_t = 1.0 - aurea_layer_uv(q_u).y;                     // top of the frame is far (ground plane)
        q_t = pow(clamp(q_t, 0.0, 1.0), 0.7);
    } else {
        vec2 q_c = aurea_layer_uv(q_u) - depthCenter;
        q_t = clamp(length(q_c * vec2(aurea.layer.x / aurea.layer.y, 1.0)) * 1.2, 0.0, 1.0);
    }
    if (invertDepth > 0.5) q_t = 1.0 - q_t;
    return mix(nearDist, farDist, q_t);
}
"""


def depth_params(default_src=0):
    return [
        E("depthSource", "Depth From", ["Layer Distance", "Depth Map Layer", "Layer Luminance", "Ground Plane (vertical)",
                                        "Radial"], default_src),
        F("layerDistance", "Layer Distance", 1000, 0, 100000),
        LI("depthLayer", "Depth Map Layer"),
        E("depthChannel", "Depth Channel", ["Luminance", "Red", "Alpha"], 0),
        F("nearDist", "Map Black Distance", 0, 0, 100000), F("farDist", "Map White Distance", 3000, 0, 100000),
        B("invertDepth", "Invert Depth Map", False),
        PT("depthCenter", "Radial Centre", (0.5, 0.5)),
    ]


# ======================================================================== Depth
DP = PX + DEPTH + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    float q_d = bd_depth(uv);
    float q_t = clamp((q_d - rangeNear) / max(rangeFar - rangeNear, 1e-3), 0.0, 1.0);
    q_t = pow(q_t, max(gamma, 0.05));
    if (whiteNear > 0.5) q_t = 1.0 - q_t;
    vec3 q_c = int(output + 0.5) == 0 ? vec3(q_t) : depthGradient(q_t).rgb;
    float q_a = keepAlpha > 0.5 ? q_src.a : 1.0;
    return mix(q_src, vec4(px_tolin(q_c) * q_a, q_a), mixAmount * 0.01);
}
"""


def bdc_depth():
    g = G(); g.final(DP)
    params = depth_params(2) + [
        F("rangeNear", "Near (black)", 0, 0, 100000), F("rangeFar", "Far (white)", 3000, 0, 100000),
        F("gamma", "Gamma", 1, 0.1, 5),
        B("whiteNear", "White Is Near", True),
        E("output", "Output", ["Greyscale", "Gradient"], 0),
        GR("depthGradient", "Gradient"),
        B("keepAlpha", "Keep Layer Alpha", True),
        F("mixAmount", "Mix (%)", 100, 0, 100),
    ]
    presets = [{"name": "White Near", "set": {}}, {"name": "Black Near", "set": {"whiteNear": False}},
               {"name": "Ground Plane Map", "set": {"depthSource": 3}},
               {"name": "Heat Map", "set": {"output": 1}},
               {"name": "Contrasty Depth", "set": {"gamma": 0.5}}]
    return fx("depth", "Depth", "Depth", "Buena Depth Cue",
              "Shows depth as a greyscale or gradient map (white near or far, range, gamma) from the layer distance,"
              " a depth map, luminance, a ground plane or a radial gradient, for use as a matte by other effects.",
              params, g.passes, presets=presets)


# ======================================================================== Atmosphere
AT = PX + DEPTH + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    float q_d = bd_depth(uv);
    float q_x = max(q_d - fogStart, 0.0) / max(fogEnd - fogStart, 1e-3);
    int q_m = int(falloff + 0.5);
    float q_f;
    if (q_m == 0) q_f = clamp(q_x, 0.0, 1.0);
    else if (q_m == 1) q_f = 1.0 - exp(-q_x * density * 0.03);
    else q_f = 1.0 - exp(-q_x * q_x * density * 0.03);
    // height fog: thicker towards the bottom of the frame
    float q_y = aurea_layer_uv(uv).y;
    q_f *= mix(1.0, smoothstep(heightTop * 0.01, heightBottom * 0.01, q_y), heightFog * 0.01);
    // turbulent drifting fog
    if (turbulence > 0.0) {
        vec2 q_p = px_px(uv) / max(turbScale * px_k(), 1.0);
        float q_n = q_fbm(vec3(q_p + vec2(aurea.time.x * windX, aurea.time.x * windY) * 0.1, aurea.time.x * 0.05), 4, 0.5, 2.0);
        q_f *= clamp(1.0 + q_n * turbulence * 0.02, 0.0, 2.0);
    }
    q_f = clamp(q_f * maxFog * 0.01, 0.0, 1.0);
    vec3 q_c = aurea_unpremultiply(q_src).rgb;
    q_c = mix(q_c, vec3(px_l(q_c)), q_f * desaturate * 0.01);
    vec3 q_fog = px_tolin(fogColor.rgb);
    // light scattering: bright parts bleed into the fog
    vec3 q_sc = texture(atbb, uv).rgb * scatter * 0.01 * q_f;
    vec3 q_out = mix(q_c, q_fog, q_f) + q_sc;
    float q_a = q_src.a;
    if (fogBackground > 0.5) { q_out = mix(q_fog, q_out, q_a) ; q_a = 1.0; }
    return mix(q_src, vec4(q_out * q_a, q_a), mixAmount * 0.01);
}
"""


def atmosphere():
    g = G()
    pre = PX + r"""
vec4 at_bright(vec2 uv) { vec4 q_c = texture(aurea_source, uv); return vec4(max(q_c.rgb - vec3(scatterThreshold * 0.01), 0.0), q_c.a); }
"""
    # bright-pass then blur
    g.add(pre + "vec4 aurea_main(vec2 uv) { return scatter > 0.0 ? at_bright(uv) : vec4(0.0); }", "atp", 0.5)
    dir_gauss(g, "atb", "atp", "scatterRadius * px_k()", "vec2(1.0, 0.0)", "vec2(0.0, 1.0)", 0.25,
              active="scatter > 0.0", prelude=PX)
    g.final(AT, ["atbb"])
    params = depth_params(3) + [
        C("fogColor", "Fog Colour", "#B9C6D4"),
        F("fogStart", "Fog Start Distance", 500, 0, 100000), F("fogEnd", "Fog End Distance", 3000, 0, 100000),
        E("falloff", "Falloff", ["Linear", "Exponential", "Exponential Squared"], 1),
        F("density", "Density", 60, 0, 1000),
        F("maxFog", "Maximum Fog (%)", 100, 0, 100),
        F("heightFog", "Height Fog (%)", 0, 0, 100),
        F("heightTop", "Height Fog Top (%)", 30, 0, 100), F("heightBottom", "Height Fog Bottom (%)", 100, 0, 100),
        F("turbulence", "Turbulence (%)", 0, 0, 100), F("turbScale", "Turbulence Scale (px)", 400, 5, 8000),
        F("windX", "Wind X", 20, -1000, 1000), F("windY", "Wind Y", 0, -1000, 1000),
        F("scatter", "Light Scattering (%)", 0, 0, 400), F("scatterThreshold", "Scattering Threshold (%)", 60, 0, 100),
        F("scatterRadius", "Scattering Radius (px)", 40, 1, 500),
        F("desaturate", "Desaturate With Distance (%)", 30, 0, 100),
        B("fogBackground", "Fill Transparent Areas With Fog", False),
        F("mixAmount", "Mix (%)", 100, 0, 100),
    ]
    presets = [
        {"name": "Morning Haze", "set": {}},
        {"name": "Thick Fog", "set": {"density": 250, "fogColor": "#D0D4D8", "desaturate": 70}},
        {"name": "Low Ground Fog", "set": {"heightFog": 100, "heightTop": 50, "turbulence": 40, "density": 150}},
        {"name": "Drifting Mist", "set": {"turbulence": 60, "turbScale": 600, "windX": 120}},
        {"name": "Smoky Interior", "set": {"fogColor": "#5A5148", "scatter": 120, "turbulence": 50}},
        {"name": "Blue Distance", "set": {"fogColor": "#6F8FB8", "falloff": 0, "maxFog": 70}},
        {"name": "Glowing Fog", "set": {"scatter": 200, "scatterThreshold": 40, "scatterRadius": 80}},
    ]
    return fx("atmosphere", "Atmosphere", "Atmosphere", "Buena Depth Cue",
              "Distance fog: linear, exponential or exponential-squared density between a start and end distance,"
              " height fog, drifting turbulence with wind, light scattering of bright parts through the fog and"
              " desaturation with distance; depth from layer distance, a depth map, luminance, a ground plane or radial.",
              params, g.passes, presets=presets)


# ======================================================================== Rack Focus
RF_COC = PX + DEPTH + r"""
vec4 aurea_main(vec2 uv) {
    float q_d = bd_depth(uv);
    float q_c = (abs(q_d - focusDistance) - dofRange * 0.5) / max(farDist - nearDist, 1.0);
    q_c = clamp(max(q_c, 0.0) * blurGain, 0.0, 1.0) * maxBlur;      // radius in layer px (1080 based)
    if (q_d < focusDistance) q_c *= -nearScale * 0.01;        // signed: negative in front of the focus
    vec4 q_s = texture(aurea_source, uv);
    float q_l = px_l(q_s.rgb);
    vec3 q_hi = q_s.rgb * (1.0 + smoothstep(hiThreshold * 0.01, hiThreshold * 0.01 + 0.3, q_l) * hiBoost * 0.01);
    return vec4(q_hi, q_c);
}
"""

RF_FINAL = PX + r"""
float rf_iris(vec2 q_o) {             // polygonal iris (1 inside)
    float q_n = max(blades, 3.0);
    float q_a = atan(q_o.y, q_o.x) - irisRotation;
    float q_seg = 6.28318531 / q_n;
    float q_r = cos(q_seg * 0.5) / cos(mod(q_a, q_seg) - q_seg * 0.5);
    q_r = mix(q_r, 1.0, roundness * 0.01);
    return step(length(q_o), q_r);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec4 q_c0 = texture(rfc, uv);
    float q_k = px_k() * 1920.0 / 1080.0 * 0.5625;
    float q_r0 = abs(q_c0.a) * px_k();
    float q_rmax = maxBlur * px_k();
    if (q_rmax < 0.5) return q_src;
    float q_w0 = 1.0 / max(q_r0 * q_r0, 1.0);
    vec3 q_acc = q_c0.rgb * q_w0; float q_w = q_w0; float q_aacc = q_src.a * q_w0;
    int q_n = int(samples + 0.5);
    for (int q_i = 0; q_i < 160; ++q_i) {
        if (q_i >= q_n) break;
        float q_f = (float(q_i) + 0.5) / float(q_n);
        float q_rr = sqrt(q_f);
        float q_th = float(q_i) * 2.39996323;
        vec2 q_o = vec2(cos(q_th), sin(q_th)) * q_rr;
        if (rf_iris(q_o) < 0.5) continue;
        vec2 q_off = q_o * q_rmax;
        vec2 q_u = px_uv(px_px(uv) + q_off);
        vec4 q_s = texture(rfc, q_u);
        float q_rs = abs(q_s.a) * px_k();
        float q_dist = length(q_off);
        // a sample contributes if its own blur reaches this pixel; a sample behind this pixel cannot spread
        // further than this pixel's own blur (no background smearing over a sharper foreground)
        float q_reach = q_s.a > q_c0.a ? min(q_rs, q_r0) : q_rs;
        float q_ww = smoothstep(q_reach + 1.0, q_reach - 1.0, q_dist) / max(q_rs * q_rs, 1.0);
        q_acc += q_s.rgb * q_ww; q_w += q_ww;
        q_aacc += texture(aurea_source, q_u).a * q_ww;
    }
    vec4 q_b = q_w > 0.0 ? vec4(q_acc / q_w, q_aacc / q_w) : q_src;
    vec4 q_out = vec4(q_b.rgb, q_b.a);
    if (view > 0.5) q_out = vec4(vec3(abs(q_c0.a) / max(maxBlur, 1.0)), 1.0);
    return mix(q_src, q_out, mixAmount * 0.01);
}
"""


def rack_focus():
    g = G()
    g.add(RF_COC, "rfc", 1.0)
    g.final(RF_FINAL, ["rfc"])
    params = depth_params(3) + [
        F("focusDistance", "Focus Distance", 800, 0, 100000),
        F("dofRange", "Depth Of Field (in focus range)", 200, 0, 100000),
        F("maxBlur", "Maximum Blur (px)", 30, 0, 300),
        F("blurGain", "Blur Gain", 3, 0.1, 50),
        F("nearScale", "Near Blur (%)", 100, 0, 300),
        F("blades", "Iris Blades", 6, 3, 16), A("irisRotation", "Iris Rotation", 0),
        F("roundness", "Iris Roundness (%)", 40, 0, 100),
        F("hiThreshold", "Highlight Threshold (%)", 80, 0, 200), F("hiBoost", "Highlight Boost (%)", 100, 0, 2000),
        I("samples", "Samples", 96, 16, 160),
        E("view", "View", ["Result", "Blur Map"], 0),
        F("mixAmount", "Mix (%)", 100, 0, 100),
    ]
    presets = [
        {"name": "Focus Near", "set": {"focusDistance": 300}},
        {"name": "Focus Far", "set": {"focusDistance": 2800}},
        {"name": "Shallow Focus", "set": {"dofRange": 50, "maxBlur": 45, "blurGain": 6}},
        {"name": "Tilt-Shift Look", "set": {"depthSource": 3, "focusDistance": 1500, "dofRange": 300, "maxBlur": 25}},
        {"name": "Big Bokeh Highlights", "set": {"hiBoost": 600, "maxBlur": 50, "roundness": 100}},
        {"name": "Hexagon Iris", "set": {"blades": 6, "roundness": 0, "hiBoost": 400}},
    ]
    return fx("rack-focus", "Rack Focus", "Rack Focus", "Buena Depth Cue",
              "Depth-of-field blur: circle of confusion from focus distance and in-focus range, near blur scale, a"
              " golden-angle gather through a polygonal iris where every sample only reaches as far as its own blur,"
              " highlight boost, sample count and a blur-map view; animate Focus Distance to rack focus.",
              params, g.passes, presets=presets)


# ======================================================================== Camera Mapper
CMW = PX + DEPTH + r"""
vec4 aurea_main(vec2 uv) {            // parallax weight: 0 at the reference distance, >0 nearer, <0 farther
    float q_d = max(bd_depth(uv), 1.0);
    float q_w = clamp(referenceDistance / q_d - 1.0, -0.95, maxParallax);
    return vec4(q_w, 0.0, 0.0, 1.0);
}
"""
CM = PX + r"""
float cm_w(vec2 q_s) { return texture(cmsb, px_uv(clamp(q_s, vec2(0.5), aurea.layer.xy - 0.5))).r; }
// source point for parallax weight t: q_s + (q_s - c) * z(t) - M t = p  (linear in q_s for a fixed t)
vec2 cm_src(vec2 q_p, vec2 q_c, vec2 q_M, float q_zoom, float q_t) {
    float q_z = q_zoom * (q_t + 1.0);
    return (q_p + q_c * q_z + q_M * q_t) / (1.0 + q_z);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_p = px_px(uv);
    vec2 q_c = px_pt(center);
    // camera move: content shifts against the camera, by the parallax weight (truck right -> near parts move left)
    vec2 q_M = vec2(truck, -pedestal) * px_k()
             + vec2(tan(orbitY * 0.01745329), -tan(orbitX * 0.01745329)) * aurea.layer.x * 0.5;
    float q_zoom = dolly * 0.01;
    // ray search from the nearest possible surface backwards: the first weight t whose source point lies on a
    // surface at least that near is what the moved camera sees (nearer surfaces occlude, uncovered areas stretch)
    float q_hi = maxParallax, q_lo = -0.95;
    const int q_N = 48;
    float q_dt = (q_hi - q_lo) / float(q_N);
    float q_tp = q_hi; bool q_hit = false;
    float q_t = q_hi;
    for (int q_i = 0; q_i <= q_N; ++q_i) {
        q_t = q_hi - float(q_i) * q_dt;
        if (cm_w(cm_src(q_p, q_c, q_M, q_zoom, q_t)) >= q_t) { q_hit = true; break; }
        q_tp = q_t;
    }
    if (q_hit && q_t < q_hi) {        // refine the crossing between the last miss q_tp and the hit q_t
        float q_a = q_t, q_b = q_tp;
        for (int q_k = 0; q_k < 6; ++q_k) {
            float q_m = 0.5 * (q_a + q_b);
            if (cm_w(cm_src(q_p, q_c, q_M, q_zoom, q_m)) >= q_m) q_a = q_m; else q_b = q_m;
        }
        q_t = q_a;
    }
    if (!q_hit) q_t = q_lo;
    vec2 q_s = cm_src(q_p, q_c, q_M, q_zoom, q_t);
    if (showMap > 0.5) return vec4(vec3(clamp(0.5 + cm_w(q_p) * 0.25, 0.0, 1.0)), 1.0);
    if (fillEdges > 0.5) q_s = clamp(q_s, vec2(0.5), aurea.layer.xy - 0.5);
    else if (q_s.x < 0.0 || q_s.y < 0.0 || q_s.x > aurea.layer.x || q_s.y > aurea.layer.y) return mix(q_src, vec4(0.0), mixAmount * 0.01);
    vec4 q_out = texture(aurea_source, px_uv(q_s));
    return mix(q_src, q_out, mixAmount * 0.01);
}
"""


def camera_mapper():
    g = G()
    g.add(CMW, "cmw", 0.5, [])
    dir_gauss(g, "cms", "cmw", "depthSmoothing * px_k()", "vec2(1.0, 0.0)", "vec2(0.0, 1.0)", 0.5, prelude=PX)
    g.final(CM, ["cmsb"])
    params = depth_params(1) + [
        F("referenceDistance", "Reference Distance (no movement)", 1500, 1, 100000),
        F("truck", "Camera Truck (px)", 0, -4000, 4000), F("pedestal", "Camera Pedestal (px)", 0, -4000, 4000),
        F("dolly", "Camera Dolly (%)", 0, -90, 400),
        F("orbitX", "Orbit X (deg)", 0, -60, 60), F("orbitY", "Orbit Y (deg)", 0, -60, 60),
        PT("center", "Projection Centre", (0.5, 0.5)),
        F("maxParallax", "Maximum Parallax", 3, 0.1, 20),
        F("depthSmoothing", "Depth Smoothing (px)", 4, 0, 100),
        B("fillEdges", "Stretch Edges", True),
        B("showMap", "Show Parallax Map", False),
        F("mixAmount", "Mix (%)", 100, 0, 100),
    ]
    presets = [
        {"name": "Parallax Pan", "set": {"truck": 120, "depthSource": 3}},
        {"name": "Push In", "set": {"dolly": 30, "depthSource": 3}},
        {"name": "Orbit Left", "set": {"orbitY": 5, "depthSource": 3, "maxParallax": 1.5}},
        {"name": "Crane Up", "set": {"pedestal": 120, "depthSource": 3}},
    ]
    return fx("camera-mapper", "Camera Mapper", "Camera Mapper", "Buena Depth Cue",
              "2.5D camera projection: the layer is mapped onto its depth relief and seen from a moved camera (truck,"
              " pedestal, dolly, orbit) around a reference distance that stays still; the source of every pixel is"
              " found by a ray search through the smoothed parallax map (nearest surface wins), with edge stretching.",
              params, g.passes, presets=presets)


# ======================================================================== Falloff Lighting
FL = PX + DEPTH + r"""
vec3 fl_light(vec3 q_w, vec3 q_n, vec2 q_lp, float q_ld, vec3 q_col, float q_int, float q_rad) {
    vec3 q_L = vec3(px_pt(q_lp), q_ld * depthScale * 0.01);
    vec3 q_v = q_L - q_w;
    float q_d = length(q_v);
    float q_r = max(q_rad * px_k(), 1.0);
    float q_att = int(falloffType + 0.5) == 0 ? 1.0 / (1.0 + (q_d / q_r) * (q_d / q_r))
                                              : clamp(1.0 - q_d / (q_r * 3.0), 0.0, 1.0);
    float q_lam = mix(1.0, max(dot(q_n, q_v / max(q_d, 1e-3)), 0.0), shading * 0.01);
    return px_tolin(q_col) * q_int * 0.01 * q_att * q_lam;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_p = px_px(uv);
    float q_dz = bd_depth(uv) * depthScale * 0.01;
    vec3 q_w = vec3(q_p, q_dz);
    // normals from the depth relief
    float q_e = 2.0 * px_k();
    float q_hx = (bd_depth(px_uv(q_p + vec2(q_e, 0.0))) - bd_depth(px_uv(q_p - vec2(q_e, 0.0)))) * depthScale * 0.01;
    float q_hy = (bd_depth(px_uv(q_p + vec2(0.0, q_e))) - bd_depth(px_uv(q_p - vec2(0.0, q_e)))) * depthScale * 0.01;
    vec3 q_n = normalize(vec3(-q_hx, -q_hy, -2.0 * q_e * reliefFlatness));
    vec3 q_li = px_tolin(ambientColor.rgb) * ambient * 0.01;
    q_li += fl_light(q_w, q_n, light1Pos, light1Dist, light1Color.rgb, light1Intensity, light1Radius);
    if (light2Intensity > 0.0) q_li += fl_light(q_w, q_n, light2Pos, light2Dist, light2Color.rgb, light2Intensity, light2Radius);
    vec4 q_out = vec4(q_src.rgb * q_li, q_src.a);
    if (view > 0.5) q_out = vec4(q_li * q_src.a, q_src.a);
    return mix(q_src, q_out, mixAmount * 0.01);
}
"""


def falloff_lighting():
    g = G(); g.final(FL)
    params = depth_params(0) + [
        F("depthScale", "Depth Scale (%)", 100, 0, 1000),
        PT("light1Pos", "Light 1 Position", (0.35, 0.35)), F("light1Dist", "Light 1 Distance", 800, 0, 100000),
        C("light1Color", "Light 1 Colour", "#FFE7C2"), F("light1Intensity", "Light 1 Intensity (%)", 160, 0, 2000),
        F("light1Radius", "Light 1 Radius (px)", 700, 1, 10000),
        PT("light2Pos", "Light 2 Position", (0.8, 0.7)), F("light2Dist", "Light 2 Distance", 1200, 0, 100000),
        C("light2Color", "Light 2 Colour", "#7FA8FF"), F("light2Intensity", "Light 2 Intensity (%)", 0, 0, 2000),
        F("light2Radius", "Light 2 Radius (px)", 600, 1, 10000),
        E("falloffType", "Falloff", ["Inverse Square", "Linear"], 0),
        C("ambientColor", "Ambient Colour", "#FFFFFF"), F("ambient", "Ambient (%)", 15, 0, 200),
        F("shading", "Relief Shading (%)", 0, 0, 100), F("reliefFlatness", "Relief Flatness", 1, 0.05, 20),
        E("view", "View", ["Result", "Light Only"], 0),
        F("mixAmount", "Mix (%)", 100, 0, 100),
    ]
    presets = [
        {"name": "Spot From Top Left", "set": {}},
        {"name": "Two Colour Lights", "set": {"light2Intensity": 140}},
        {"name": "Dark Room", "set": {"ambient": 2, "light1Radius": 400}},
        {"name": "Relief Lighting", "set": {"depthSource": 2, "shading": 80, "depthScale": 300}},
        {"name": "Soft Wash", "set": {"falloffType": 1, "light1Radius": 1200, "ambient": 30}},
    ]
    return fx("falloff-lighting", "Falloff Lighting", "Falloff Lighting", "Buena Depth Cue",
              "Point lights with distance falloff in depth: each pixel's 3D position (x, y, depth) against up to two"
              " lights with position, distance, colour, intensity and radius, inverse-square or linear falloff,"
              " ambient light and optional Lambert shading from the depth relief.",
              params, g.passes, presets=presets)


# ======================================================================== Flipside
FS = PX + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_p = px_px(uv);
    vec2 q_L = aurea.layer.xy;
    vec2 q_ax = px_pt(axisPosition);
    float q_a = flip * 0.01745329;
    bool q_vert = int(axis + 0.5) == 1;           // 0: around a vertical axis (turn left/right), 1: horizontal
    // local coordinates relative to the axis; u runs across the axis
    float q_u = q_vert ? q_p.y - q_ax.y : q_p.x - q_ax.x;
    float q_v = q_vert ? q_p.x - q_ax.x : q_p.y - q_ax.y;
    float q_f = q_L.x * 1.2 / max(tan(fov * 0.5 * 0.01745329), 0.05) * 0.5;     // focal length in px
    // ray through the pixel hits the rotated card plane: x' = s cos a, z' = s sin a
    float q_ca = cos(q_a), q_sa = sin(q_a);
    float q_den = q_f * q_ca + q_u * q_sa;
    if (abs(q_den) < 1e-4) return mix(q_src, vec4(0.0), mixAmount * 0.01);
    float q_s = q_u * q_f / q_den;                 // card coordinate across the axis
    float q_z = q_s * q_sa;
    float q_tv = q_v * (q_f + q_z) / q_f;          // card coordinate along the axis
    if (q_f + q_z <= 1.0) return mix(q_src, vec4(0.0), mixAmount * 0.01);
    bool q_back = q_ca < 0.0;
    vec2 q_cp = q_vert ? vec2(q_tv, q_s) + q_ax : vec2(q_s, q_tv) + q_ax;
    vec4 q_c;
    if (q_back) {
        vec2 q_bp = q_cp;
        if (mirrorBack < 0.5) { if (q_vert) q_bp.y = 2.0 * q_ax.y - q_bp.y; else q_bp.x = 2.0 * q_ax.x - q_bp.x; }
        if (q_bp.x < 0.0 || q_bp.y < 0.0 || q_bp.x > q_L.x || q_bp.y > q_L.y) return mix(q_src, vec4(0.0), mixAmount * 0.01);
        q_c = backLayer_connected ? texture(backLayer, aurea_layer_uv(px_uv(q_bp))) : vec4(px_tolin(backColor.rgb), 1.0) * texture(aurea_source, px_uv(q_bp)).a;
    } else {
        if (q_cp.x < 0.0 || q_cp.y < 0.0 || q_cp.x > q_L.x || q_cp.y > q_L.y) return mix(q_src, vec4(0.0), mixAmount * 0.01);
        q_c = texture(aurea_source, px_uv(q_cp));
    }
    // shading by angle to the viewer
    float q_sh = mix(1.0, abs(q_ca), shading * 0.01);
    q_c.rgb *= q_sh;
    q_c.rgb += vec3(pow(max(1.0 - abs(q_ca), 0.0), 6.0) * highlight * 0.01) * q_c.a;
    return mix(q_src, q_c, mixAmount * 0.01);
}
"""


def flipside():
    g = G(); g.final(FS)
    params = [
        F("flip", "Flip Angle (deg)", 0, -720, 720),
        E("axis", "Axis", ["Vertical (turn sideways)", "Horizontal (tumble)"], 0),
        PT("axisPosition", "Axis Position", (0.5, 0.5)),
        F("fov", "Perspective (field of view)", 40, 1, 150),
        LI("backLayer", "Back Layer"),
        C("backColor", "Back Colour (no layer)", "#56606E"),
        B("mirrorBack", "Mirror Back Layer", False),
        F("shading", "Shading (%)", 60, 0, 100),
        F("highlight", "Edge Highlight (%)", 20, 0, 200),
        F("mixAmount", "Mix (%)", 100, 0, 100),
    ]
    presets = [{"name": "Quarter Turn", "set": {"flip": 60}}, {"name": "Show Back", "set": {"flip": 150, "backColor": "#C8CCD2"}},
               {"name": "Tumble", "set": {"axis": 1, "flip": 50}}, {"name": "Wide Lens Turn", "set": {"flip": 45, "fov": 90}}]
    return fx("flipside", "Flipside", "Flipside", "Buena Depth Cue",
              "Turns the layer over like a card around a vertical or horizontal axis in perspective, revealing a back"
              " layer (or colour), correctly oriented or mirrored, with shading by angle and an edge highlight.",
              params, g.passes, presets=presets)


EFFECTS = [bdc_depth(), atmosphere(), rack_focus(), camera_mapper(), falloff_lighting(), flipside()]
