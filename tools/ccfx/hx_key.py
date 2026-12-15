"""HX keying and matte nodes (independent counterparts of Boris FX Silhouette compositing nodes).

  HX Power Matte      sample-based soft keyer: up to four foreground and four background colour samples in a
                      perceptual opponent space, probability matte with sharpness, colour-guided refinement, choke,
                      blur, garbage layer and overlay view.
  HX Keyer            luminance, hue / saturation, RGB range, colour difference and HSV range keys with softness,
                      matte gamma, clipping and despill.
  HX Despill          screen colour spill removal (average / maximum / minimum limit, luma restore, replacement).
  HX Erode / Dilate   matte choke or spread with round / square / diamond shapes up to 64 px, softening.
  HX Matte Blur       blur of the alpha only, optionally restricted to the edge band.
  HX Matte Edge       extracts inner, outer or centred edge bands of a matte.
  HX Light Wrap       wraps a background layer's light around the foreground edges.
  HX Edge Blur        blurs the image only around alpha edges (soft compositing edges).
  HX Matte Ops        combines the layer matte with another layer's matte (add, subtract, multiply, max, min, xor,
                      inside, outside, replace).
"""
from lib import F, I, A, PT, C, B, E, LI, GR, CV, vis, visall
from qlib import gauss_hv
from gx_common import G, fx

K = "aurea.layer.x / 1920.0"
CAT = "Keying"

HX_COMMON = r"""
vec3 hx_opp(vec3 q_c) {   // perceptual opponent space (display-encoded): lightness, red-green, yellow-blue
    vec3 q_e = q_tosrgb(clamp(q_c, 0.0, 1.0));
    float q_l = dot(q_e, vec3(0.2126, 0.7152, 0.0722));
    return vec3(q_l, (q_e.r - q_e.g) * 0.9, (q_e.r + q_e.g) * 0.5 - q_e.b);
}
"""


# ======================================================================== Power Matte
PM_RAW = HX_COMMON + r"""
float pm_d(vec3 q_o, vec3 q_s) { vec3 q_d = q_o - q_s; q_d.x *= lumaWeight * 0.01 * 2.0; return length(q_d); }
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    vec3 q_o = hx_opp(aurea_unpremultiply(q_s).rgb);
    vec3 q_fg[4] = vec3[4](fg1.rgb, fg2.rgb, fg3.rgb, fg4.rgb); vec3 q_bg[4] = vec3[4](bg1.rgb, bg2.rgb, bg3.rgb, bg4.rgb);
    int q_nf = clamp(int(fgCount + 0.5), 1, 4); int q_nb = clamp(int(bgCount + 0.5), 1, 4);
    float q_df = 1e9; float q_db = 1e9;
    for (int q_i = 0; q_i < 4; ++q_i) {
        if (q_i < q_nf) q_df = min(q_df, pm_d(q_o, hx_opp(q_fg[q_i])));
        if (q_i < q_nb) q_db = min(q_db, pm_d(q_o, hx_opp(q_bg[q_i])));
    }
    float q_p = max(sharpness, 0.1);
    float q_a = pow(q_db, q_p) / max(pow(q_df, q_p) + pow(q_db, q_p), 1e-8);
    q_a = clamp((q_a - bgClip * 0.01) / max(1.0 - (bgClip + fgClip) * 0.01, 0.01), 0.0, 1.0);
    if (garbageLayer_connected) q_a *= texture(garbageLayer, aurea_layer_uv(uv)).a;
    if (holdoutLayer_connected) q_a = max(q_a, texture(holdoutLayer, aurea_layer_uv(uv)).a);
    return vec4(q_a * q_s.a);
}
"""
PM_REFINE = HX_COMMON + r"""
vec4 aurea_main(vec2 uv) {
    float q_a0 = texture(pmr, uv).a;
    if (refine <= 0.0) return vec4(q_a0);
    vec3 q_c0 = hx_opp(texture(aurea_source, uv).rgb);
    vec2 q_t = aurea_px_to_uv(vec2(refine * aurea.layer.x / 1920.0 / 3.0 + 0.3));
    float q_acc = q_a0; float q_ws = 1.0;
    for (int q_j = -3; q_j <= 3; ++q_j) for (int q_i = -3; q_i <= 3; ++q_i) {
        if (q_i == 0 && q_j == 0) continue;
        vec2 q_u = uv + vec2(float(q_i), float(q_j)) * q_t;
        vec3 q_d = hx_opp(texture(aurea_source, q_u).rgb) - q_c0;
        float q_w = exp(-float(q_i * q_i + q_j * q_j) / 8.0 - dot(q_d, q_d) * 120.0 * edgeSnap * 0.01);
        q_acc += texture(pmr, q_u).a * q_w; q_ws += q_w;
    }
    return vec4(q_acc / q_ws);
}
"""
PM_FINAL = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    float q_a = matteBlur > 0.0 ? texture(PMB, uv).a : texture(pmf, uv).a;
    if (abs(choke) > 0.01) {
        float q_m = q_a; vec2 q_t = aurea_px_to_uv(vec2(abs(choke) * aurea.layer.x / 1920.0));
        for (int q_i = 0; q_i < 12; ++q_i) {
            float q_an = float(q_i) * 0.5235988;
            float q_v = texture(pmf, uv + vec2(cos(q_an), sin(q_an)) * q_t).a;
            q_m = choke > 0.0 ? min(q_m, q_v) : max(q_m, q_v);
        }
        q_a = q_m;
    }
    q_a = pow(clamp(q_a, 0.0, 1.0), 1.0 / max(matteGamma, 0.01));
    if (invert > 0.5) q_a = (1.0 - q_a) * q_s.a;
    int q_v = int(view + 0.5);
    if (q_v == 1) return vec4(vec3(q_a), 1.0);
    if (q_v == 2) return vec4(mix(q_s.rgb, mix(q_s.rgb, vec3(1.0, 0.1, 0.1) * q_s.a, 0.6), 1.0 - q_a), q_s.a);
    vec3 q_c = q_s.a > 1e-4 ? q_s.rgb / q_s.a : vec3(0.0);
    return vec4(q_c * q_a, q_a);
}
"""


def power_matte():
    g = G()
    g.add(PM_RAW, "pmr", 1.0)
    g.add(PM_REFINE, "pmf", 1.0, ["pmr"])
    pb = gauss_hv(g, "pmb", "pmf", f"matteBlur * {K}", 1.0, active="matteBlur > 0.0")
    passes = g.final(PM_FINAL.replace("PMB", pb), ["pmf", pb])
    p = [I("fgCount", "Foreground Samples", 3, 1, 4), C("fg1", "Foreground 1", "#E0B49A"), C("fg2", "Foreground 2", "#F0F0F0"),
         C("fg3", "Foreground 3", "#303030"), C("fg4", "Foreground 4", "#806040"),
         I("bgCount", "Background Samples", 2, 1, 4), C("bg1", "Background 1", "#1BB43C"), C("bg2", "Background 2", "#127A2A"),
         C("bg3", "Background 3", "#3CD860"), C("bg4", "Background 4", "#0A4018"),
         F("sharpness", "Matte Sharpness", 3, 0.2, 20), F("lumaWeight", "Luma Weight", 40, 0, 100),
         F("bgClip", "Clip Background", 10, 0, 49), F("fgClip", "Clip Foreground", 10, 0, 49),
         F("refine", "Edge Refinement Radius", 4, 0, 40), F("edgeSnap", "Edge Snap to Image", 50, 0, 100),
         F("choke", "Choke", 0, -20, 20), F("matteBlur", "Matte Blur", 0, 0, 40), F("matteGamma", "Matte Gamma", 1, 0.1, 5),
         B("invert", "Invert", False), LI("garbageLayer", "Garbage Matte"), LI("holdoutLayer", "Holdout Matte"),
         E("view", "View", ["Foreground", "Matte", "Overlay"], 0)]
    return fx("power-matte", "HX Power Matte", "Power Matte", CAT,
              "Sample-driven keyer for any background: foreground and background colour samples define a probability "
              "matte in an opponent colour space, refined by an image-guided filter that snaps soft edges to detail, "
              "with clipping, choke, blur, gamma, garbage / holdout layers and an overlay view.", p, passes)


# ======================================================================== Keyer
KEYER = HX_COMMON + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    vec3 q_c = aurea_unpremultiply(q_s).rgb; vec3 q_e = q_tosrgb(clamp(q_c, 0.0, 1.0));
    int q_m = int(keyType + 0.5);
    float q_a = 1.0;
    float q_sf = max(softness * 0.01, 1e-3);
    if (q_m == 0) {
        float q_l = dot(q_e, vec3(0.2126, 0.7152, 0.0722));
        q_a = smoothstep(lumaLow * 0.01 - q_sf, lumaLow * 0.01 + q_sf, q_l) * (1.0 - smoothstep(lumaHigh * 0.01 - q_sf, lumaHigh * 0.01 + q_sf, q_l));
    } else if (q_m == 1 || q_m == 4) {
        vec3 q_h = cc_rgb2hsv(q_e); vec3 q_k = cc_rgb2hsv(q_tosrgb(keyColor.rgb));
        float q_dh = abs(fract(q_h.x - q_k.x + 0.5) - 0.5) * 360.0;
        float q_in = 1.0 - smoothstep(hueRange, hueRange + softness * 1.8 + 0.5, q_dh);
        q_in *= smoothstep(satMin * 0.01 - q_sf * 0.5, satMin * 0.01 + q_sf * 0.5, q_h.y);
        if (q_m == 4) q_in *= smoothstep(lumaLow * 0.01 - q_sf, lumaLow * 0.01 + q_sf, q_h.z) * (1.0 - smoothstep(lumaHigh * 0.01 - q_sf, lumaHigh * 0.01 + q_sf, q_h.z));
        q_a = 1.0 - q_in;
    } else if (q_m == 2) {
        vec3 q_k = q_tosrgb(keyColor.rgb); vec3 q_d = abs(q_e - q_k);
        float q_t = tolerance * 0.01;
        float q_in = 1.0 - smoothstep(q_t, q_t + q_sf, max(q_d.r, max(q_d.g, q_d.b)));
        q_a = 1.0 - q_in;
    } else {
        vec3 q_k = q_tosrgb(keyColor.rgb);
        int q_dch = q_k.g >= q_k.r && q_k.g >= q_k.b ? 1 : (q_k.b >= q_k.r ? 2 : 0);
        float q_cd = q_dch == 1 ? q_e.g - max(q_e.r, q_e.b) : (q_dch == 2 ? q_e.b - max(q_e.r, q_e.g) : q_e.r - max(q_e.g, q_e.b));
        float q_kd = q_dch == 1 ? q_k.g - max(q_k.r, q_k.b) : (q_dch == 2 ? q_k.b - max(q_k.r, q_k.g) : q_k.r - max(q_k.g, q_k.b));
        float q_r = q_cd / max(q_kd, 1e-3);
        q_a = 1.0 - smoothstep(1.0 - tolerance * 0.01 - q_sf, 1.0 - tolerance * 0.01, q_r);
        if (despill > 0.0) {
            float q_lim = q_dch == 1 ? 0.5 * (q_e.r + q_e.b) : (q_dch == 2 ? 0.5 * (q_e.r + q_e.g) : 0.5 * (q_e.g + q_e.b));
            float q_sp = max((q_dch == 1 ? q_e.g : (q_dch == 2 ? q_e.b : q_e.r)) - q_lim, 0.0) * despill * 0.01;
            if (q_dch == 1) q_e.g -= q_sp; else if (q_dch == 2) q_e.b -= q_sp; else q_e.r -= q_sp;
            q_e += q_sp * 0.33;
        }
    }
    q_a = clamp((q_a - clipBlack * 0.01) / max((clipWhite - clipBlack) * 0.01, 1e-3), 0.0, 1.0);
    q_a = pow(q_a, 1.0 / max(matteGamma, 0.01));
    if (invert > 0.5) q_a = 1.0 - q_a;
    q_a *= q_s.a;
    int q_o = int(outMode + 0.5);
    if (q_o == 1) return vec4(vec3(q_a), 1.0);
    return vec4(q_tolin(q_e) * q_a, q_a);
}
"""


def keyer():
    p = [E("keyType", "Key Type", ["Luminance", "Hue / Saturation", "RGB Range", "Color Difference", "HSV Range"], 3),
         C("keyColor", "Key Color", "#1BB43C"), F("tolerance", "Tolerance", 20, 0, 100), F("softness", "Softness", 10, 0, 100),
         F("lumaLow", "Low", 0, 0, 100), F("lumaHigh", "High", 100, 0, 100),
         F("hueRange", "Hue Range (deg)", 25, 0, 180), F("satMin", "Minimum Saturation", 15, 0, 100),
         F("despill", "Despill", 70, 0, 100), F("matteGamma", "Matte Gamma", 1, 0.1, 5),
         F("clipBlack", "Clip Black", 0, 0, 99), F("clipWhite", "Clip White", 100, 1, 100),
         B("invert", "Invert", False), E("outMode", "Output", ["Keyed Image", "Matte"], 0)]
    presets = [{"id": "green", "name": "Green Screen", "set": {"keyType": 3, "keyColor": "#1BB43C"}},
               {"id": "blue", "name": "Blue Screen", "set": {"keyType": 3, "keyColor": "#1E3CC8"}},
               {"id": "luma", "name": "Luma Key Black", "set": {"keyType": 0, "lumaLow": 8}},
               {"id": "white", "name": "Luma Key White", "set": {"keyType": 0, "lumaLow": 0, "lumaHigh": 90}},
               {"id": "sky", "name": "Sky Replacement", "set": {"keyType": 4, "keyColor": "#5A8CD8", "hueRange": 30, "lumaLow": 30}}]
    return fx("keyer", "HX Keyer", "Keyer", CAT,
              "General keyer with luminance, hue / saturation, RGB range, colour difference and HSV range modes, "
              "softness, matte gamma, black / white clip, invert and despill.", p, G().final(KEYER), presets=presets)


# ======================================================================== Despill
DESPILL = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    vec3 q_c = aurea_unpremultiply(q_s).rgb;
    int q_d = int(screen + 0.5);
    float q_v = q_d == 0 ? q_c.g : q_c.b; float q_o1 = q_d == 0 ? q_c.r : q_c.r; float q_o2 = q_d == 0 ? q_c.b : q_c.g;
    int q_m = int(method + 0.5);
    float q_lim = q_m == 0 ? 0.5 * (q_o1 + q_o2) : (q_m == 1 ? max(q_o1, q_o2) : min(q_o1, q_o2));
    q_lim = mix(q_lim, max(q_o1, q_o2), bias * 0.01);
    float q_sp = max(q_v - q_lim, 0.0) * amount * 0.01;
    float q_l0 = dot(q_c, vec3(0.2126, 0.7152, 0.0722));
    if (q_d == 0) q_c.g -= q_sp; else q_c.b -= q_sp;
    q_c += replace.rgb * q_sp * replaceAmt * 0.01;
    float q_l1 = dot(q_c, vec3(0.2126, 0.7152, 0.0722));
    q_c *= mix(1.0, q_l0 / max(q_l1, 1e-4), restoreLuma * 0.01);
    if (int(view + 0.5) == 1) return vec4(vec3(q_sp * 4.0), 1.0);
    return vec4(q_c * q_s.a, q_s.a);
}
"""


def despill():
    p = [E("screen", "Screen", ["Green", "Blue"], 0),
         E("method", "Limit", ["Average", "Maximum (strong)", "Minimum (gentle)"], 0),
         F("amount", "Amount", 100, 0, 200), F("bias", "Bias", 0, 0, 100),
         C("replace", "Replacement Color", "#808080"), F("replaceAmt", "Replacement Amount", 0, 0, 200),
         F("restoreLuma", "Restore Luminance", 50, 0, 100), E("view", "View", ["Result", "Spill Map"], 0)]
    return fx("despill", "HX Despill", "Despill", CAT,
              "Removes green or blue screen spill by limiting the screen channel to the average, maximum or minimum of "
              "the others, with bias, replacement colour, luminance restore and a spill map view.", p, G().final(DESPILL))


# ======================================================================== Erode / Dilate
ERODE = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    float q_r = abs(amount) * aurea.layer.x / 1920.0;
    if (q_r < 0.05) return q_s;
    float q_m = q_s.a; bool q_er = amount > 0.0;
    int q_sh = int(shape + 0.5);
    int q_n = int(clamp(ceil(q_r), 1.0, 8.0));
    float q_st = q_r / float(q_n);
    for (int q_j = -8; q_j <= 8; ++q_j) for (int q_i = -8; q_i <= 8; ++q_i) {
        if (abs(q_i) > q_n || abs(q_j) > q_n) continue;
        vec2 q_o = vec2(float(q_i), float(q_j)) * q_st;
        float q_d = q_sh == 0 ? length(q_o) : (q_sh == 1 ? max(abs(q_o.x), abs(q_o.y)) : abs(q_o.x) + abs(q_o.y));
        if (q_d > q_r + 0.01) continue;
        float q_v = texture(aurea_source, uv + aurea_px_to_uv(q_o)).a;
        q_m = q_er ? min(q_m, q_v) : max(q_m, q_v);
    }
    if (soften > 0.0) q_m = smoothstep(0.5 - soften * 0.005, 0.5 + soften * 0.005, q_m) * (soften > 99.0 ? 1.0 : 1.0);
    vec3 q_c;
    if (q_er) q_c = q_s.a > 1e-4 ? q_s.rgb / q_s.a : vec3(0.0);
    else {
        vec4 q_n2 = texture(aurea_source, uv); q_c = q_n2.a > 1e-4 ? q_n2.rgb / q_n2.a : vec3(0.0);
        if (q_s.a < 0.5) {
            vec4 q_acc = vec4(0.0);
            for (int q_i = 0; q_i < 8; ++q_i) { float q_an = float(q_i) * 0.785398; q_acc += texture(aurea_source, uv + aurea_px_to_uv(vec2(cos(q_an), sin(q_an)) * q_r)); }
            q_c = q_acc.a > 1e-4 ? q_acc.rgb / q_acc.a : q_c;
        }
    }
    if (int(outMode + 0.5) == 1) return vec4(vec3(q_m), 1.0);
    return vec4(q_c * q_m, q_m);
}
"""


def erode_dilate():
    p = [F("amount", "Erode (+) / Dilate (-)", 2, -64, 64), E("shape", "Shape", ["Round", "Square", "Diamond"], 0),
         F("soften", "Soften", 0, 0, 100), E("outMode", "Output", ["Image", "Matte"], 0)]
    return fx("erode-dilate", "HX Erode / Dilate", "Erode", "Matte",
              "Chokes (erodes) or spreads (dilates) the matte by up to 64 px with a round, square or diamond structuring "
              "element (17x17 adaptive taps), softening and colour extension into dilated areas.", p, G().final(ERODE))


# ======================================================================== Matte Blur
MB_FINAL = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    float q_b = texture(MBV, uv).a;
    float q_a = q_b;
    if (edgeOnly > 0.5) { float q_band = clamp(1.0 - abs(q_b * 2.0 - 1.0), 0.0, 1.0); q_a = mix(q_s.a, q_b, q_band); }
    vec3 q_c = q_s.a > 1e-4 ? q_s.rgb / q_s.a : texture(MBV, uv).rgb / max(texture(MBV, uv).a, 1e-4);
    if (int(outMode + 0.5) == 1) return vec4(vec3(q_a), 1.0);
    return vec4(q_c * q_a, q_a);
}
"""


def matte_blur():
    g = G()
    mb = gauss_hv(g, "mbb", "aurea_source", f"amount * {K}", 1.0, aspect="log(max(aspectR, 0.05)) * 0.5")
    passes = g.final(MB_FINAL.replace("MBV", mb), [mb])
    p = [F("amount", "Blur Amount", 4, 0, 200), F("aspectR", "Horizontal / Vertical Ratio", 1, 0.05, 20),
         B("edgeOnly", "Edges Only", False), E("outMode", "Output", ["Image", "Matte"], 0)]
    return fx("matte-blur", "HX Matte Blur", "Matte Blur", "Matte",
              "Gaussian blur of the alpha channel only (colour untouched) with horizontal / vertical ratio and an "
              "edge-only mode.", p, passes)


# ======================================================================== Matte Edge
MEDGE = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    float q_r = width * aurea.layer.x / 1920.0;
    float q_mn = q_s.a; float q_mx = q_s.a;
    for (int q_i = 0; q_i < 16; ++q_i) {
        float q_an = float(q_i) * 0.392699;
        for (int q_j = 1; q_j <= 3; ++q_j) {
            float q_v = texture(aurea_source, uv + aurea_px_to_uv(vec2(cos(q_an), sin(q_an)) * q_r * float(q_j) / 3.0)).a;
            q_mn = min(q_mn, q_v); q_mx = max(q_mx, q_v);
        }
    }
    int q_m = int(side + 0.5);
    float q_e = q_m == 0 ? q_s.a - q_mn : (q_m == 1 ? q_mx - q_s.a : q_mx - q_mn);
    q_e = clamp(q_e * gain, 0.0, 1.0);
    q_e = pow(q_e, 1.0 / max(softnessG, 0.05));
    if (int(outMode + 0.5) == 1) return vec4(vec3(q_e), 1.0);
    if (int(outMode + 0.5) == 2) return vec4(edgeColor.rgb * q_e, q_e);
    vec3 q_c = q_s.a > 1e-4 ? q_s.rgb / q_s.a : vec3(0.0);
    return vec4(q_c * q_e, q_e);
}
"""


def matte_edge():
    p = [E("side", "Edge", ["Inside", "Outside", "Centered"], 2), F("width", "Width", 4, 0.5, 100),
         F("gain", "Gain", 1, 0.1, 10), F("softnessG", "Edge Gamma", 1, 0.05, 5), C("edgeColor", "Edge Color", "#FFFFFF"),
         E("outMode", "Output", ["Image in Edge", "Edge Matte", "Colored Edge"], 1)]
    return fx("matte-edge", "HX Matte Edge", "Matte Edge", "Matte",
              "Extracts an inner, outer or centred band along matte edges (min / max over a 48-tap disc), with gain "
              "and gamma, as a matte, the image inside the band or a coloured edge.", p, G().final(MEDGE))


# ======================================================================== Light Wrap
LW_FINAL = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    vec4 q_bg = q_up(BGB, uv);
    float q_fa = q_up(FAB, uv).a;
    float q_m = q_s.a * clamp(1.0 - q_fa, 0.0, 1.0) * 2.0;
    q_m = pow(clamp(q_m, 0.0, 1.0), 1.0 / max(spread, 0.05));
    vec3 q_lw = q_bg.rgb * q_m * intensity * 0.01;
    q_lw = mix(vec3(dot(q_lw, vec3(0.2126, 0.7152, 0.0722))), q_lw, saturation * 0.01);
    int q_md = int(mode + 0.5);
    vec3 q_c = q_s.rgb;
    if (q_md == 0) q_c = q_c + q_lw - q_c * clamp(q_lw, 0.0, 1.0);
    else if (q_md == 1) q_c += q_lw;
    else q_c = mix(q_c, q_bg.rgb * q_s.a, clamp(q_m * intensity * 0.01, 0.0, 1.0));
    if (wrapOnly > 0.5) return vec4(q_lw, clamp(gx_mx(q_lw), 0.0, 1.0));
    if (compBg > 0.5 && bgLayer_connected) return vec4(q_c, q_s.a) + texture(bgLayer, aurea_layer_uv(uv)) * (1.0 - q_s.a);
    return vec4(q_c, q_s.a);
}
"""


def light_wrap():
    g = G()
    g.add("vec4 aurea_main(vec2 uv) { return bgLayer_connected ? texture(bgLayer, aurea_layer_uv(uv)) : vec4(1.0); }", "lwb", 0.5)
    bb = gauss_hv(g, "lwg", "lwb", f"width * {K}", 0.5)
    fa = gauss_hv(g, "lwa", "aurea_source", f"width * {K}", 0.5, src_scale=1.0)
    passes = g.final(LW_FINAL.replace("BGB", bb).replace("FAB", fa), [bb, fa])
    p = [LI("bgLayer", "Background Layer"), F("width", "Width", 20, 0.5, 300), F("intensity", "Intensity", 70, 0, 400),
         F("spread", "Spread", 1, 0.05, 5), F("saturation", "Saturation", 100, 0, 200),
         E("mode", "Mode", ["Screen", "Add", "Normal"], 0), B("compBg", "Composite Over Background", True),
         B("wrapOnly", "Wrap Only", False)]
    return fx("light-wrap", "HX Light Wrap", "Light Wrap", "Composite",
              "Wraps the blurred light of a background layer onto the foreground edges (masked by the inverse of the "
              "blurred foreground alpha) with width, intensity, spread, saturation and screen / add / normal modes.",
              p, passes)


# ======================================================================== Edge Blur
EB_FINAL = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    vec4 q_b = texture(EBV, uv);
    float q_band = clamp(1.0 - abs(q_b.a * 2.0 - 1.0), 0.0, 1.0);
    q_band = pow(q_band, 1.0 / max(bandWidth, 0.05));
    vec4 q_o = mix(q_s, q_b, q_band * amountMix * 0.01);
    if (int(outMode + 0.5) == 1) return vec4(vec3(q_band), 1.0);
    return q_o;
}
"""


def edge_blur():
    g = G()
    eb = gauss_hv(g, "ebb", "aurea_source", f"radius * {K}", 1.0)
    passes = g.final(EB_FINAL.replace("EBV", eb), [eb])
    p = [F("radius", "Blur Radius", 3, 0, 100), F("bandWidth", "Edge Band Width", 1, 0.05, 5),
         F("amountMix", "Amount", 100, 0, 100), E("outMode", "Output", ["Image", "Edge Band"], 0)]
    return fx("edge-blur", "HX Edge Blur", "Edge Blur", "Composite",
              "Blurs colour and alpha only inside the band around alpha edges, softening hard cut-out edges without "
              "touching the interior.", p, passes)


# ======================================================================== Matte Ops
MOPS = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    if (!matteLayer_connected) return q_s;
    vec4 q_m = texture(matteLayer, aurea_layer_uv(uv));
    float q_b = int(channel + 0.5) == 0 ? q_m.a : dot(aurea_unpremultiply(q_m).rgb, vec3(0.2126, 0.7152, 0.0722)) * q_m.a;
    if (invertB > 0.5) q_b = 1.0 - q_b;
    q_b *= opacity * 0.01;
    float q_a = q_s.a; int q_o = int(op + 0.5);
    float q_r;
    if (q_o == 0) q_r = min(q_a + q_b, 1.0);
    else if (q_o == 1) q_r = max(q_a - q_b, 0.0);
    else if (q_o == 2) q_r = q_a * q_b;
    else if (q_o == 3) q_r = max(q_a, q_b);
    else if (q_o == 4) q_r = min(q_a, q_b);
    else if (q_o == 5) q_r = abs(q_a - q_b);
    else if (q_o == 6) q_r = q_a * q_b;
    else if (q_o == 7) q_r = q_a * (1.0 - q_b);
    else q_r = q_b;
    vec3 q_c = q_s.a > 1e-4 ? q_s.rgb / q_s.a : vec3(0.0);
    if (int(outMode + 0.5) == 1) return vec4(vec3(q_r), 1.0);
    return vec4(q_c * q_r, q_r);
}
"""


def matte_ops():
    p = [LI("matteLayer", "Matte Layer"), E("channel", "Matte Channel", ["Alpha", "Luminance"], 0),
         E("op", "Operation", ["Add", "Subtract", "Multiply", "Max", "Min", "Difference (XOR)", "Inside", "Outside", "Replace"], 6),
         B("invertB", "Invert Matte Layer", False), F("opacity", "Matte Layer Opacity", 100, 0, 100),
         E("outMode", "Output", ["Image", "Matte"], 0)]
    return fx("matte-ops", "HX Matte Ops", "Composite (Matte)", "Matte",
              "Combines this layer's matte with another layer's alpha or luminance: add, subtract, multiply, max, "
              "min, difference, inside, outside or replace, with invert and opacity.", p, G().final(MOPS))


EFFECTS = [power_matte(), keyer(), despill(), erode_dilate(), matte_blur(), matte_edge(), light_wrap(), edge_blur(),
           matte_ops()]
