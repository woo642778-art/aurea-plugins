"""Satori Split Blur and Time Bend counterparts.

Split Blur: the image is averaged with copies of itself placed around each pixel. Copies fill a disc (golden-angle
spiral) or sit on a ring, a line or a zoom axis, and each copy is pre-blurred by a fraction of the split distance.
For a small distance the copies overlap into an ordinary soft blur; as the distance grows they separate into a
kaleidoscopic split. Mirror mode reflects every copy across its own axis, which turns the split into a kaleidoscope.
Copies can be weighted toward the centre, tinted across the spectrum, and rotated over time.

Time Bend: each pixel shows the footage at another time, picked by a bend map (luminance of a map layer or of the
layer itself, linear or radial gradient, bands, noise). AUREA effects cannot read other frames of a clip, so the time
steps come from layers: up to six copies of the clip offset in time (Time Layer 1 is the first delay, 2 the next, and
so on), blended smoothly or stepped. With no copy connected, the previous output acts as the delayed frame, so bent
areas lag and smear in time (a feedback echo with its own decay). The map can be quantised into slices, animated,
and shift the image in space as it bends.
"""
from lib import F, I, A, PT, C, B, E, LI, vis
from px_common import G, PX, fx, dir_gauss

# ======================================================================== Split Blur
SB = PX + r"""
vec4 sb_tap(vec2 q_q) {
    vec2 q_L = aurea.layer.xy;
    if (edgeMode > 0.5 && edgeMode < 1.5) q_q = q_L - abs(mod(q_q, 2.0 * q_L) - q_L);   // mirror
    else if (edgeMode > 1.5) q_q = mod(q_q, q_L);                                        // tile
    else q_q = clamp(q_q, vec2(0.5), q_L - 0.5);
    return texture(sbpb, px_uv(q_q));
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_p = px_px(uv);
    vec2 q_c = px_pt(center);
    float q_d = splitDistance * px_k();
    int q_n = int(clamp(copies, 2.0, 32.0) + 0.5);
    int q_mode = int(distribution + 0.5);
    float q_rot = rotation + aurea.time.x * spin * 0.0174533;
    vec4 q_acc = vec4(0.0); float q_wsum = 0.0;
    for (int q_k = 0; q_k < 32; ++q_k) {
        if (q_k >= q_n) break;
        float q_f = (float(q_k) + 0.5) / float(q_n);
        vec2 q_o; vec2 q_q;
        float q_ang = q_rot + 6.2831853 * float(q_k) / float(q_n);
        if (q_mode == 0) {                       // disc (golden angle)
            float q_r = sqrt(q_f);
            q_ang = q_rot + float(q_k) * 2.39996323;
            q_o = vec2(cos(q_ang), sin(q_ang)) * q_r * q_d;
            q_q = q_p + q_o;
        } else if (q_mode == 1) {                // ring
            q_o = vec2(cos(q_ang), sin(q_ang)) * q_d;
            q_q = q_p + q_o;
        } else if (q_mode == 2) {                // line
            float q_t = q_f * 2.0 - 1.0;
            q_o = vec2(cos(q_rot), sin(q_rot)) * q_t * q_d;
            q_q = q_p + q_o;
        } else {                                 // zoom split from the centre
            float q_t = q_f * 2.0 - 1.0;
            float q_z = 1.0 + q_t * splitDistance * 0.0005;
            q_q = q_c + (q_p - q_c) / max(q_z, 0.05);
            q_o = q_q - q_p;
        }
        if (mirror > 0.5 && q_mode != 3) {       // reflect the copy across its own axis
            vec2 q_ax = length(q_o) > 1e-3 ? normalize(q_o) : vec2(1.0, 0.0);
            vec2 q_rel = q_p - q_c;
            vec2 q_refl = q_rel - 2.0 * dot(q_rel, q_ax) * q_ax;
            q_q = q_c + q_refl + q_o;
        }
        float q_w = exp(-q_f * q_f * centerWeight * 0.05);
        vec4 q_s = sb_tap(q_q);
        if (spectrum > 0.0) {
            vec3 q_h = mix(vec3(1.0), px_hue(q_f) * 2.2, spectrum * 0.01);
            q_s.rgb *= q_h;
        }
        q_acc += q_s * q_w; q_wsum += q_w;
    }
    vec4 q_out = q_acc / max(q_wsum, 1e-4);
    if (keepAlpha > 0.5) q_out *= q_src.a > 0.0 ? q_src.a / max(q_out.a, 1e-4) : 0.0;
    return mix(q_src, q_out, mixAmount * 0.01);
}
"""


def split_blur():
    g = G()
    dir_gauss(g, "sbp", "aurea_source", "splitDistance * px_k() * softness * 0.01 * 0.5 / sqrt(max(copies, 2.0)) + preBlur * px_k()",
              "vec2(1.0, 0.0)", "vec2(0.0, 1.0)", 0.5, prelude=PX)
    g.final(SB, ["sbpb"])
    params = [
        F("splitDistance", "Split Distance (px)", 40, 0, 2000),
        I("copies", "Copies", 12, 2, 32),
        E("distribution", "Distribution", ["Disc", "Ring", "Line", "Zoom From Centre"], 0),
        B("mirror", "Mirror Copies (kaleidoscope)"),
        PT("center", "Centre", (0.5, 0.5)),
        A("rotation", "Rotation", 0), F("spin", "Spin (deg/s)", 0, -720, 720),
        F("softness", "Copy Softness (%)", 100, 0, 400),
        F("preBlur", "Extra Blur (px)", 0, 0, 200),
        F("centerWeight", "Centre Weight", 0, 0, 100),
        F("spectrum", "Spectral Copies (%)", 0, 0, 100),
        E("edgeMode", "Edges", ["Clamp", "Mirror", "Tile"], 1),
        B("keepAlpha", "Keep Layer Alpha"),
        F("mixAmount", "Mix (%)", 100, 0, 100),
    ]
    presets = [
        {"name": "Soft Blur", "set": {"splitDistance": 14}},
        {"name": "Split Halo", "set": {"splitDistance": 90, "copies": 8, "distribution": 1, "softness": 40}},
        {"name": "Kaleidoscope", "set": {"splitDistance": 260, "copies": 6, "distribution": 1, "mirror": True, "softness": 10}},
        {"name": "Kaleido Spin", "set": {"splitDistance": 200, "copies": 8, "distribution": 1, "mirror": True, "spin": 20, "softness": 15}},
        {"name": "Ghost Line", "set": {"splitDistance": 140, "copies": 7, "distribution": 2, "softness": 20}},
        {"name": "Zoom Split", "set": {"splitDistance": 300, "copies": 10, "distribution": 3, "softness": 30}},
        {"name": "Spectral Split", "set": {"splitDistance": 70, "copies": 12, "distribution": 1, "spectrum": 100, "softness": 30}},
        {"name": "Dreamy Disc", "set": {"splitDistance": 120, "copies": 24, "softness": 60, "centerWeight": 40}},
        {"name": "Crystal Shards", "set": {"splitDistance": 420, "copies": 12, "distribution": 0, "mirror": True, "softness": 5}},
        {"name": "Double Vision", "set": {"splitDistance": 60, "copies": 2, "distribution": 2, "softness": 0}},
    ]
    return fx("split-blur", "Split Blur", "Split Blur", "Blur & Sharpen",
              "A blur that splits: copies of the image on a disc, ring, line or zoom axis, each pre-blurred by part of"
              " the distance, blend into a soft blur at small distances and separate into a kaleidoscopic split at"
              " large ones; mirror copies, centre weight, spectral tint, rotation and spin, edge handling.",
              params, g.passes, presets=presets)


# ======================================================================== Time Bend
TB = PX + r"""
float tb_lum(vec4 q_c) { vec3 q_s = px_tosrgb(q_c.a > 1e-5 ? q_c.rgb / q_c.a : vec3(0.0)); return dot(q_s, vec3(0.2126, 0.7152, 0.0722)); }
float tb_map(vec2 q_p, vec2 uv) {
    int q_m = int(mapSource + 0.5);
    float q_v;
    vec2 q_L = aurea.layer.xy;
    if (q_m == 0) q_v = mapLayer_connected ? tb_lum(texture(mapLayer, aurea_layer_uv(uv))) : tb_lum(texture(tbmb, uv));
    else if (q_m == 1) q_v = tb_lum(texture(tbmb, uv));
    else if (q_m == 2) { vec2 q_d = vec2(cos(gradientAngle), sin(gradientAngle)); q_v = dot(q_p - q_L * 0.5, q_d) / (abs(q_d.x) * q_L.x + abs(q_d.y) * q_L.y) + 0.5; }
    else if (q_m == 3) q_v = length(q_p - px_pt(center)) / (length(q_L) * 0.5);
    else if (q_m == 4) { vec2 q_d = vec2(cos(gradientAngle), sin(gradientAngle)); q_v = fract(dot(q_p, q_d) / max(bandWidth * px_k(), 1.0)); }
    else q_v = q_noise01(vec3(q_p / max(noiseScale * px_k(), 1.0), aurea.time.x * noiseSpeed));
    q_v = clamp(q_v, 0.0, 1.0);
    if (invertMap > 0.5) q_v = 1.0 - q_v;
    q_v = clamp((q_v - mapBlack * 0.01) / max((mapWhite - mapBlack) * 0.01, 1e-3), 0.0, 1.0);
    q_v = fract(q_v + mapOffset * 0.01 + aurea.time.x * mapSpeed * 0.01);
    if (slices > 0.5) q_v = floor(q_v * slices) / max(slices - 1.0, 1.0);
    return clamp(q_v, 0.0, 1.0);
}
vec4 tb_tap(int q_i, vec2 q_u) {
    if (q_i == 0) return texture(aurea_source, q_u);
    if (q_i == 1 && timeLayer1_connected) return texture(timeLayer1, aurea_layer_uv(q_u));
    if (q_i == 2 && timeLayer2_connected) return texture(timeLayer2, aurea_layer_uv(q_u));
    if (q_i == 3 && timeLayer3_connected) return texture(timeLayer3, aurea_layer_uv(q_u));
    if (q_i == 4 && timeLayer4_connected) return texture(timeLayer4, aurea_layer_uv(q_u));
    if (q_i == 5 && timeLayer5_connected) return texture(timeLayer5, aurea_layer_uv(q_u));
    if (q_i == 6 && timeLayer6_connected) return texture(timeLayer6, aurea_layer_uv(q_u));
    return texture(aurea_source, q_u);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_p = px_px(uv);
    float q_v = tb_map(q_p, uv) * timeAmount * 0.01;
    // number of connected time layers (in order)
    int q_n = 0;
    if (timeLayer1_connected) q_n = 1;
    if (q_n == 1 && timeLayer2_connected) q_n = 2;
    if (q_n == 2 && timeLayer3_connected) q_n = 3;
    if (q_n == 3 && timeLayer4_connected) q_n = 4;
    if (q_n == 4 && timeLayer5_connected) q_n = 5;
    if (q_n == 5 && timeLayer6_connected) q_n = 6;
    // spatial bend that follows the time offset
    vec2 q_bend = vec2(cos(bendAngle), sin(bendAngle)) * q_v * spatialBend * px_k();
    vec2 q_u = px_uv(clamp(q_p + q_bend, vec2(0.5), aurea.layer.xy - 0.5));
    vec4 q_out;
    if (q_n > 0) {
        float q_f = q_v * float(q_n);
        int q_a = int(floor(q_f));
        float q_t = q_f - float(q_a);
        if (interpolation > 0.5) q_t = 0.0;
        q_out = mix(tb_tap(q_a, q_u), tb_tap(min(q_a + 1, q_n), q_u), smoothstep(0.0, 1.0, q_t));
    } else {
        // feedback echo: bent areas lag behind (the previous output is the delayed frame)
        vec4 q_now = texture(aurea_source, q_u);
#ifdef AUREA_HISTORY
        vec4 q_prev = texture(aurea_history, uv);
        float q_k = clamp(q_v * echoLength * 0.01, 0.0, 0.985);
        q_out = mix(q_now, q_prev, q_k);
#else
        q_out = q_now;
#endif
    }
    if (showMap > 0.5) q_out = vec4(vec3(q_v), 1.0);
    return mix(q_src, q_out, mixAmount * 0.01);
}
"""


def time_bend():
    g = G()
    dir_gauss(g, "tbm", "aurea_source", "mapSmoothing * px_k()", "vec2(1.0, 0.0)", "vec2(0.0, 1.0)", 0.5, prelude=PX)
    g.final(TB, ["tbmb"])
    params = [
        E("mapSource", "Bend Map", ["Map Layer Luminance", "Layer Luminance", "Linear Gradient", "Radial Gradient",
                                     "Bands", "Noise"], 2),
        LI("mapLayer", "Map Layer"),
        F("mapSmoothing", "Map Smoothing (px)", 4, 0, 200),
        A("gradientAngle", "Gradient / Band Angle", 90),
        PT("center", "Radial Centre", (0.5, 0.5)),
        F("bandWidth", "Band Width (px)", 120, 2, 4000),
        F("noiseScale", "Noise Scale (px)", 300, 4, 4000), F("noiseSpeed", "Noise Speed", 0.3, 0, 10),
        F("mapBlack", "Map Black (%)", 0, 0, 100), F("mapWhite", "Map White (%)", 100, 0, 100),
        B("invertMap", "Invert Map"),
        F("mapOffset", "Map Offset (%)", 0, -100, 100), F("mapSpeed", "Map Speed (%/s)", 0, -500, 500),
        F("slices", "Time Slices (0 = smooth)", 0, 0, 64),
        F("timeAmount", "Time Amount (%)", 100, 0, 100),
        LI("timeLayer1", "Time Layer 1 (first delay)"), LI("timeLayer2", "Time Layer 2"),
        LI("timeLayer3", "Time Layer 3"), LI("timeLayer4", "Time Layer 4"),
        LI("timeLayer5", "Time Layer 5"), LI("timeLayer6", "Time Layer 6"),
        E("interpolation", "Between Time Layers", ["Blend", "Step"], 0),
        F("echoLength", "Echo Length Without Layers (%)", 85, 0, 100),
        F("spatialBend", "Spatial Bend (px)", 0, -1000, 1000), A("bendAngle", "Spatial Bend Direction", 90),
        B("showMap", "Show Bend Map"),
        F("mixAmount", "Mix (%)", 100, 0, 100),
    ]
    presets = [
        {"name": "Vertical Time Sweep", "set": {}},
        {"name": "Horizontal Time Sweep", "set": {"gradientAngle": 0}},
        {"name": "Radial Time Ripple", "set": {"mapSource": 3}},
        {"name": "Bright Areas Lag", "set": {"mapSource": 1}},
        {"name": "Dark Areas Lag", "set": {"mapSource": 1, "invertMap": True}},
        {"name": "Slit Scan Bands", "set": {"mapSource": 4, "bandWidth": 60, "slices": 8}},
        {"name": "Liquid Time Noise", "set": {"mapSource": 5, "noiseScale": 260, "noiseSpeed": 0.6}},
        {"name": "Stepped Slices", "set": {"slices": 6, "interpolation": 1}},
        {"name": "Rolling Time Wave", "set": {"mapSpeed": 40, "mapSource": 4, "bandWidth": 400}},
        {"name": "Bent Smear", "set": {"mapSource": 1, "spatialBend": 40, "echoLength": 92}},
        {"name": "Bend Map View", "set": {"showMap": True}},
    ]
    return fx("time-bend", "Time Bend", "Time Bend", "Time",
              "Each pixel shows the footage at another time chosen by a bend map (map layer, luminance, linear or"
              " radial gradient, bands, noise) with levels, offset, speed and slices; time steps come from up to six"
              " time-shifted layer copies blended or stepped, or, with none connected, from a feedback echo of the"
              " previous output; optional spatial bend.",
              params, g.passes, presets=presets, uses=["history"])


EFFECTS = [split_blur(), time_bend()]
