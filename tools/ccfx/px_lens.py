"""PX lens and displacement tools (independent counterparts of Plugin Everything Quick Chromatic Aberration 3 and
Displacer Pro).

Quick Chromatic Aberration  the image is resampled N times (iterations 3 .. 64) along a path of transforms (scale,
            offset, rotation, lens distortion, skew), and each sample is tinted by a spectral weight taken from a hue
            arc (360 degree hue control: offset, range, saturation). The weights are normalised per channel, so flat
            areas keep their exact colour and only edges split into fringes, at any hue arc. Classic mode uses three
            pure R, G, B samples. A radial fall-off keeps the centre clean, a blur grows with the sample distance,
            samples are dithered to hide steps, and alpha can follow the source, the union of the channels or the
            average.
Displacer Pro  a displacement map (another layer or the layer itself) moves pixels by translation (two channels,
            centred or positive), by rotation and by scale about a pivot (the map value sets the angle / factor), by
            a tangent-space normal map, or along the gradient of the map (refraction). The map can be blurred,
            scaled, offset and tiled; the lookup is anti-aliased by rotated-grid supersampling, iterated for a flowing
            advection look and split per channel for dispersion; edges can be transparent, clamped, repeated or
            mirrored.

All maths, defaults and presets are written independently.
"""
from lib import F, I, A, PT, C, B, E, LI, vis
from px_common import G, PX, fx, dir_gauss

EDGE = r"""
vec2 px_edge(vec2 q_lu, int q_m) {       // layer uv with edge mode: 0 transparent, 1 clamp, 2 repeat, 3 mirror
    if (q_m == 1) return clamp(q_lu, 0.0, 1.0);
    if (q_m == 2) return fract(q_lu);
    if (q_m == 3) return 1.0 - abs(1.0 - 2.0 * fract(q_lu * 0.5));
    return q_lu;
}
vec4 px_fetch(sampler2D q_s, vec2 q_p, int q_m) {   // sample a render-uv texture at layer px with an edge mode
    vec2 q_lu = px_edge(q_p / aurea.layer.xy, q_m);
    if (q_m == 0 && (q_lu.x < 0.0 || q_lu.y < 0.0 || q_lu.x > 1.0 || q_lu.y > 1.0)) {
        // outside the layer: the margin of the working texture may still hold pixels
        vec2 q_u = aurea_uv_from_layer(q_lu);
        if (q_u.x < 0.0 || q_u.y < 0.0 || q_u.x > 1.0 || q_u.y > 1.0) return vec4(0.0);
        return texture(q_s, q_u);
    }
    return texture(q_s, aurea_uv_from_layer(q_lu));
}
"""

# ======================================================================== Quick Chromatic Aberration
QCA_FINAL = PX + EDGE + r"""
vec2 qca_xf(vec2 q_p, vec2 q_c, float q_t, float q_fall) {
    // transform of one sample at path position q_t (-1 .. 1 centred, 0 .. 1 one-sided), scaled by the fall-off
    float q_a = q_t * q_fall;
    vec2 q_d = q_p - q_c;
    // lens distortion (radial polynomial), per sample
    float q_r2 = dot(q_d, q_d) / max(dot(aurea.layer.xy, aurea.layer.xy) * 0.25, 1.0);
    q_d *= 1.0 + lensDistort * 0.01 * q_a * q_r2;
    q_d /= 1.0 + scaleAmt * 0.01 * q_a;
    q_d = px_rot(q_d, -rotAmt * q_a);
    q_d.x -= skewAmt * 0.01 * q_a * q_d.y;
    q_d -= vec2(offX, offY) * px_k() * q_a;
    return q_c + q_d;
}
vec3 qca_w(float q_t) {        // spectral weight of a sample
    float q_h = hueOffset / 360.0 + (q_t - 0.5) * hueRange / 360.0;
    vec3 q_c = px_hue(q_h);
    q_c = mix(vec3(px_l(q_c)), q_c, fringeSat * 0.01);
    return max(q_c, vec3(0.002));
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_p = px_px(uv);
    vec2 q_c = px_pt(center);
    // radial fall-off: no aberration inside the protected radius, growing with distance (power curve)
    float q_rn = length(q_p - q_c) / max(length(aurea.layer.xy) * 0.5, 1.0);
    float q_fall = falloffOn > 0.5
        ? pow(clamp((q_rn - protect * 0.01) / max(1.0 - protect * 0.01, 1e-3), 0.0, 1.0), max(falloffPow, 0.05))
        : 1.0;
    q_fall *= amount * 0.01;
    int q_em = int(edgeMode + 0.5);
    int q_n = int(iterations + 0.5);
    bool q_classic = mode > 0.5;
    if (q_classic) q_n = 3;
    int q_dir = int(direction + 0.5);
    float q_jit = (q_hash3(vec3(gl_FragCoord.xy, 7.0)).x - 0.5) * dither * 0.01;
    vec3 q_acc = vec3(0.0), q_wsum = vec3(0.0);
    float q_aacc = 0.0, q_amax = 0.0, q_amin = 1.0;
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_n) break;
        float q_u = (float(q_i) + 0.5 + (q_classic ? 0.0 : q_jit)) / float(q_n);   // 0..1 along the spectrum
        float q_t = q_dir == 0 ? q_u * 2.0 - 1.0 : (q_dir == 1 ? q_u : -q_u);
        vec3 q_w = q_classic ? (q_i == 0 ? vec3(1.0, 0.0, 0.0) : (q_i == 1 ? vec3(0.0, 1.0, 0.0) : vec3(0.0, 0.0, 1.0)))
                             : qca_w(q_u);
        if (q_classic) q_t = q_dir == 0 ? float(q_i - 1) : (q_dir == 1 ? float(q_i) * 0.5 : -float(q_i) * 0.5);
        vec2 q_sp = qca_xf(q_p, q_c, q_t, q_fall);
        vec4 q_s = px_fetch(aurea_source, q_sp, q_em);
        float q_bl = clamp(abs(q_t) * blurAmt * 0.01 * (q_fall / max(amount * 0.01, 1e-3)), 0.0, 1.0);
        if (q_bl > 0.0) q_s = mix(q_s, px_fetch(qcblb, q_sp, q_em), q_bl);
        q_acc += q_s.rgb * q_w; q_wsum += q_w;
        float q_aw = dot(q_w, vec3(0.3333));
        q_aacc += q_s.a * q_aw; q_amax = max(q_amax, q_s.a); q_amin = min(q_amin, q_s.a);
    }
    vec3 q_rgb = q_acc / max(q_wsum, vec3(1e-4));
    float q_a;
    int q_am = int(alphaMode + 0.5);
    float q_wa = dot(q_wsum, vec3(0.3333));
    if (q_am == 0) q_a = q_src.a;
    else if (q_am == 1) q_a = q_amax;
    else if (q_am == 2) q_a = q_aacc / max(q_wa, 1e-4);
    else q_a = q_amin;
    // keep premultiplication coherent: colour channels can exceed the chosen alpha only as additive fringe light
    if (q_am == 0 || q_am == 3) q_rgb = min(q_rgb, vec3(max(q_a, 0.0)) * 64.0);
    vec4 q_o = vec4(q_rgb, q_a);
    // fringe-only / blend with the original
    if (fringeOnly > 0.5) q_o = vec4(max(q_o.rgb - q_src.rgb, 0.0), clamp(px_l(max(q_o.rgb - q_src.rgb, 0.0)), 0.0, 1.0));
    q_o = mix(q_src, q_o, mixAmt * 0.01);
    return q_o;
}
"""


def qca():
    g = G()
    blur = dir_gauss(g, "qcbl", "aurea_source", "max(blurAmt * 0.06 * amount * 0.01 * px_k(), 0.0) + 0.5",
                     "vec2(1.0, 0.0)", "vec2(0.0, 1.0)", 0.5, prelude=PX)
    params = [
        F("amount", "Amount", 100, 0, 500),
        E("mode", "Mode", ["Spectral", "Classic RGB"], 0),
        I("iterations", "Iterations", 16, 3, 64),
        E("direction", "Direction", ["Centered", "Outward", "Inward"], 0),
        PT("center", "Center", (0.5, 0.5)),
        F("scaleAmt", "Scale", 1.0, -20, 20),
        F("offX", "Offset X", 0, -200, 200),
        F("offY", "Offset Y", 0, -200, 200),
        A("rotAmt", "Rotation", 0, -45, 45),
        F("lensDistort", "Lens Distortion", 0, -100, 100),
        F("skewAmt", "Skew", 0, -50, 50),
        F("hueOffset", "Hue Offset", 0, 0, 360),
        F("hueRange", "Hue Range", 300, 0, 360),
        F("fringeSat", "Fringe Saturation", 100, 0, 200),
        F("blurAmt", "Blur", 0, 0, 100),
        F("dither", "Sample Dither", 60, 0, 100),
        B("falloffOn", "Radial Falloff", True),
        F("protect", "Protected Center", 15, 0, 95),
        F("falloffPow", "Falloff Curve", 1.4, 0.2, 4),
        E("alphaMode", "Transparency", ["Keep Source Alpha", "Union of Channels", "Average", "Intersection"], 1),
        E("edgeMode", "Edges", ["Transparent", "Clamp", "Repeat", "Mirror"], 0),
        B("fringeOnly", "Fringes Only", False),
        F("mixAmt", "Mix", 100, 0, 100),
    ]
    gates = {"iterations": ("mode", 0), "hueOffset": ("mode", 0), "hueRange": ("mode", 0),
             "fringeSat": ("mode", 0), "dither": ("mode", 0), "protect": ("falloffOn", True),
             "falloffPow": ("falloffOn", True)}
    params = [vis(q, *gates[q["id"]]) if q["id"] in gates else q for q in params]
    g.final(QCA_FINAL, [blur])
    presets = [
        {"name": "Subtle Lens", "set": {"amount": 60, "scaleAmt": 0.8, "iterations": 12}},
        {"name": "Strong Spectral", "set": {"amount": 250, "scaleAmt": 1.2, "iterations": 32, "blurAmt": 30}},
        {"name": "Classic RGB Split", "set": {"mode": 1, "falloffOn": False, "scaleAmt": 0, "offX": 6}},
        {"name": "Rotational", "set": {"amount": 100, "scaleAmt": 0, "rotAmt": 1.5, "iterations": 24}},
        {"name": "Barrel Fringe", "set": {"amount": 100, "scaleAmt": 0.2, "lensDistort": 12, "iterations": 24}},
        {"name": "Cyan Magenta", "set": {"amount": 140, "hueOffset": 250, "hueRange": 140, "iterations": 20}},
        {"name": "Glitch Skew", "set": {"falloffOn": False, "scaleAmt": 0, "skewAmt": 6, "offX": 10, "iterations": 8,
                                        "dither": 0}},
    ]
    return fx("chromatic-aberration", "PX Quick Chromatic Aberration 3", "Quick Chromatic Aberration 3", "Distort",
              "Spectral chromatic aberration: up to 64 hue-weighted resamples along a path of scale, offset, rotation,"
              " lens distortion and skew, energy-normalised per channel (flat areas keep their colour), 360 degree hue"
              " arc, classic RGB mode, radial fall-off with protected centre, growing blur, dithering, four"
              " transparency modes and edge modes.",
              params, g.passes, presets=presets, margin=64)


# ======================================================================== Displacer Pro
DP_FINAL = PX + EDGE + r"""
float dp_chan(vec4 q_m, int q_c) {
    vec3 q_u = aurea_unpremultiply(q_m).rgb;
    if (q_c == 0) return q_u.r; if (q_c == 1) return q_u.g; if (q_c == 2) return q_u.b;
    if (q_c == 3) return q_m.a; if (q_c == 4) return px_l(q_u);
    return 0.5;
}
vec4 dp_map(vec2 q_p) {          // the (blurred) map at layer px, with the map transform
    vec2 q_c = aurea.layer.xy * 0.5;
    vec2 q_q = (q_p - q_c - vec2(mapOffX, mapOffY) * px_k()) / max(mapScale * 0.01, 1e-3) + q_c;
    int q_e = mapTile > 0.5 ? 2 : 1;
    return px_fetch(dpm, q_q, q_e);
}
vec2 dp_disp(vec2 q_p, float q_k) {     // displacement vector (px) at q_p, scaled by q_k (dispersion)
    vec4 q_m = dp_map(q_p);
    int q_md = int(dispMode + 0.5);
    float q_ctr = centered > 0.5 ? 0.5 : 0.0;
    vec2 q_v = vec2(0.0);
    if (q_md == 0) {                       // translation from two channels
        float q_h = dp_chan(q_m, int(hChannel + 0.5)) - q_ctr;
        float q_vv = dp_chan(q_m, int(vChannel + 0.5)) - q_ctr;
        q_v = vec2(q_h * hAmount, q_vv * vAmount) * px_k() * 2.0;
        q_v = px_rot(q_v, dispAngle);
    } else if (q_md == 1) {                // tangent-space normal map: R = x, G = y
        vec3 q_n = aurea_unpremultiply(q_m).rgb * 2.0 - 1.0;
        q_v = vec2(q_n.x, -q_n.y) * vec2(hAmount, vAmount) * px_k();
    } else if (q_md == 2) {                // gradient of the map value (refraction)
        float q_e = max(gradRadius * px_k(), 1.0);
        int q_c = int(hChannel + 0.5);
        float q_gx = dp_chan(dp_map(q_p + vec2(q_e, 0.0)), q_c) - dp_chan(dp_map(q_p - vec2(q_e, 0.0)), q_c);
        float q_gy = dp_chan(dp_map(q_p + vec2(0.0, q_e)), q_c) - dp_chan(dp_map(q_p - vec2(0.0, q_e)), q_c);
        q_v = vec2(q_gx, q_gy) * vec2(hAmount, vAmount) * px_k() * 4.0;
    } else {                               // rotation and scale about the pivot
        float q_val = dp_chan(q_m, int(hChannel + 0.5)) - q_ctr;
        float q_sv = dp_chan(q_m, int(vChannel + 0.5)) - q_ctr;
        vec2 q_pv = px_pt(pivot);
        vec2 q_d = q_p - q_pv;
        vec2 q_r = px_rot(q_d, -rotAmount * q_val * 2.0) / max(1.0 + scaleAmount * 0.01 * q_sv * 2.0, 0.05);
        q_v = q_d - q_r;
    }
    return q_v * q_k * amount * 0.01;
}
vec4 dp_sample(vec2 q_p, int q_em) {
    // iterated displacement: each step reads the map where the previous step landed (advection)
    int q_it = int(iterations + 0.5);
    vec2 q_s = q_p;
    for (int q_i = 0; q_i < 8; ++q_i) {
        if (q_i >= q_it) break;
        q_s -= dp_disp(q_s, 1.0 / float(q_it));
    }
    if (dispersion <= 0.0) return px_fetch(aurea_source, q_s, q_em);
    vec2 q_d = q_s - q_p;
    vec4 q_g = px_fetch(aurea_source, q_s, q_em);
    vec4 q_r = px_fetch(aurea_source, q_p + q_d * (1.0 + dispersion * 0.01), q_em);
    vec4 q_b = px_fetch(aurea_source, q_p + q_d * (1.0 - dispersion * 0.01), q_em);
    return vec4(q_r.r, q_g.g, q_b.b, max(max(q_r.a, q_g.a), q_b.a));
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_p = px_px(uv);
    int q_em = int(edgeMode + 0.5);
    int q_aa = int(antialias + 0.5);
    int q_ns = q_aa == 0 ? 1 : (q_aa == 1 ? 4 : (q_aa == 2 ? 9 : 16));
    int q_side = q_aa == 0 ? 1 : (q_aa == 1 ? 2 : (q_aa == 2 ? 3 : 4));
    vec4 q_acc = vec4(0.0);
    // rotated-grid supersampling of the warped lookup (the warp can minify)
    for (int q_i = 0; q_i < 16; ++q_i) {
        if (q_i >= q_ns) break;
        vec2 q_o = vec2(0.0);
        if (q_ns > 1) {
            vec2 q_g = (vec2(float(q_i % q_side), float(q_i / q_side)) + 0.5) / float(q_side) - 0.5;
            q_o = px_rot(q_g, 0.4636);
        }
        q_acc += dp_sample(q_p + q_o, q_em);
    }
    vec4 q_o = q_acc / float(q_ns);
    return mix(q_src, q_o, mixAmt * 0.01);
}
"""

DP_MAPPREP = PX + r"""
vec4 aurea_main(vec2 uv) {
    if (mapLayer_connected) return texture(mapLayer, aurea_layer_uv(uv));
    return texture(aurea_source, uv);
}
"""


def displacer():
    g = G()
    g.add(DP_MAPPREP, "dpm0", 0.5)
    blur = dir_gauss(g, "dpb", "dpm0", "mapBlur * px_k()", "vec2(1.0, 0.0)", "vec2(0.0, 1.0)", 0.5, prelude=PX)
    g.add(PX + "vec4 aurea_main(vec2 uv) { return mapBlur > 0.0 ? texture(" + blur + ", uv) : (mapLayer_connected ? "
          "texture(mapLayer, aurea_layer_uv(uv)) : texture(aurea_source, uv)); }", "dpm", 1.0, [blur])
    chans = ["Red", "Green", "Blue", "Alpha", "Luminance", "Off"]
    params = [
        LI("mapLayer", "Displacement Map Layer"),
        E("dispMode", "Displacement", ["Translate (Channels)", "Normal Map", "Gradient (Refraction)",
                                       "Rotate and Scale"], 0),
        F("amount", "Amount", 100, 0, 1000),
        E("hChannel", "Horizontal / Rotation Channel", chans, 0),
        F("hAmount", "Horizontal Amount", 40, -1000, 1000),
        E("vChannel", "Vertical / Scale Channel", chans, 1),
        F("vAmount", "Vertical Amount", 40, -1000, 1000),
        B("centered", "Centered Map (0.5 = no move)", True),
        A("dispAngle", "Displacement Angle", 0),
        F("gradRadius", "Gradient Radius", 3, 0.5, 50),
        A("rotAmount", "Rotation Amount", 45, -720, 720),
        F("scaleAmount", "Scale Amount", 50, -100, 400),
        PT("pivot", "Pivot", (0.5, 0.5)),
        F("mapBlur", "Map Blur", 8, 0, 200),
        F("mapScale", "Map Scale", 100, 5, 1000),
        F("mapOffX", "Map Offset X", 0, -4000, 4000),
        F("mapOffY", "Map Offset Y", 0, -4000, 4000),
        B("mapTile", "Tile Map", False),
        I("iterations", "Iterations", 1, 1, 8),
        F("dispersion", "Dispersion", 0, 0, 100),
        E("antialias", "Anti-aliasing", ["Off", "4x", "9x", "16x"], 1),
        E("edgeMode", "Edges", ["Transparent", "Clamp", "Repeat", "Mirror"], 1),
        F("mixAmt", "Mix", 100, 0, 100),
    ]
    gates = {"gradRadius": ("dispMode", 2), "rotAmount": ("dispMode", 3), "scaleAmount": ("dispMode", 3),
             "pivot": ("dispMode", 3), "dispAngle": ("dispMode", 0)}
    params = [vis(q, *gates[q["id"]]) if q["id"] in gates else q for q in params]
    g.final(DP_FINAL, ["dpm"])
    presets = [
        {"name": "Soft Warp", "set": {"mapBlur": 30, "hAmount": 60, "vAmount": 60}},
        {"name": "Glass Refraction", "set": {"dispMode": 2, "hChannel": 4, "hAmount": 60, "vAmount": 60,
                                             "mapBlur": 12, "dispersion": 30}},
        {"name": "Swirl by Luma", "set": {"dispMode": 3, "hChannel": 4, "vChannel": 5, "rotAmount": 20,
                                          "mapBlur": 40}},
        {"name": "Liquid Flow", "set": {"mapBlur": 50, "hAmount": 120, "vAmount": 120, "iterations": 6}},
        {"name": "Pixel Shift", "set": {"hChannel": 4, "vChannel": 5, "hAmount": 200, "antialias": 0}},
        {"name": "Zoom Burst by Luma", "set": {"dispMode": 3, "hChannel": 5, "vChannel": 4, "scaleAmount": 60,
                                               "mapBlur": 20}},
    ]
    return fx("displacer-pro", "PX Displacer Pro", "Displacer Pro", "Distort",
              "Displacement mapping: translation from two channels (centred or positive), normal maps, gradient"
              " refraction, rotation and scale about a pivot driven by the map, map blur / scale / offset / tiling,"
              " iterated advection, per-channel dispersion, rotated-grid supersampling and four edge modes.",
              params, g.passes, presets=presets, margin=64)


EFFECTS = [qca(), displacer()]
