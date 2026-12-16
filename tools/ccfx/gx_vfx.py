"""GX compositing tools (independent counterparts of the Red Giant VFX Suite).

  GX Supercomp        background plate + foreground layer: background blur / exposure, edge choke, edge blur,
                      colour match to the plate, light wrap (screen / add / normal), plate highlight glow over the
                      foreground, cast drop shadow, haze, views.
  GX Primatte Keyer   colour-difference keyer around a picked backing colour: clean background / clean foreground
                      thresholds, luma weighting, matte gamma, clip black / white, choke / spread, matte blur, four
                      spill methods with replacement colour, edge desaturation, garbage and holdout layers,
                      background layer, status view.
  GX Optical Glow     threshold extraction, 17-pass multi-scale glow with aspect and long tail, chromatic radius
                      split, tint, screen / add.
  GX Chromatic Displacement   map-driven displacement split into up to 16 spectral samples.
  GX Knoll Light Factory    procedural lens flare: glow, halo, chromatic ring, n-ray streaks, sparkle, anamorphic streak
                      and polygonal ghosts along the flare axis; 10 flare types, obscuration by layer alpha.
  GX Shadow           drop shadow or ground-plane cast shadow with blur that grows with distance and fall-off.
  GX Reflection       mirror about any floor line with squash, fade, distance blur, ripples and tint.
  GX Spot Clone Tracker       two clone spots with rotation, scale, feather and colour matching to the destination.
  GX King Pin Tracker         corner pin of a layer (or the layer itself) with a true homography, 4x edge supersampling.
  GX Lens Distortion Matcher  Brown radial distortion / undistortion with anamorphic squeeze and lateral CA.
"""
from lib import F, I, A, PT, C, B, E, LI, GR, CV, vis, visall
from qlib import gauss_hv, bloom_stack, blur_pyramid
from gx_common import G, GL, fx, XFER

CAT = "Composite"


# ======================================================================== Supercomp
SC_FINAL = r"""
vec4 sc_bg(vec2 uv) { return bgLayer_connected ? texture(bgLayer, aurea_layer_uv(uv)) : vec4(bgColor.rgb, bgColorOn > 0.5 ? 1.0 : 0.0); }
vec4 aurea_main(vec2 uv) {
    float q_k = aurea.layer.x / 1920.0;
    vec4 q_f = texture(aurea_source, uv);
    float q_a = q_f.a;
    if (abs(choke) > 0.01) {
        vec2 q_t = aurea_px_to_uv(vec2(abs(choke) * q_k));
        float q_m = q_a;
        for (int q_i = 0; q_i < 12; ++q_i) {
            float q_an = float(q_i) * 0.5235988;
            for (int q_j = 1; q_j <= 2; ++q_j) {
                float q_v = texture(aurea_source, uv + vec2(cos(q_an), sin(q_an)) * q_t * float(q_j) * 0.5).a;
                q_m = choke > 0.0 ? min(q_m, q_v) : max(q_m, q_v);
            }
        }
        vec3 q_u = q_a > 1e-4 ? q_f.rgb / q_a : texture(aurea_source, uv).rgb;
        q_a = q_m; q_f = vec4(q_u * q_a, q_a);
    }
    if (edgeBlur > 0.0) {
        vec4 q_e = texture(ebv, uv);
        float q_band = clamp(1.0 - abs(q_e.a * 2.0 - 1.0), 0.0, 1.0);
        q_f = mix(q_f, q_e * (q_a / max(q_e.a, 1e-4) * 0.5 + 0.5), q_band * edgeBlurAmt * 0.01);
        q_a = q_f.a;
    }
    vec4 q_b = bgBlur > 0.0 ? q_up(bbv, uv) : sc_bg(uv);
    q_b.rgb *= exp2(bgExposure);
    vec3 q_fu = q_f.rgb / max(q_a, 1e-4);
    q_fu *= exp2(fgExposure);
    if (colorMatch > 0.0) {
        vec3 q_m = q_up(bmv, uv).rgb; float q_ml = gx_l(q_m);
        vec3 q_tint = q_ml > 1e-4 ? q_m / q_ml : vec3(1.0);
        q_fu *= mix(vec3(1.0), q_tint, colorMatch * 0.01);
        q_fu *= mix(1.0, clamp(q_ml / 0.18, 0.25, 4.0), lumMatch * 0.01);
    }
    q_fu = mix(vec3(gx_l(q_fu)), q_fu, fgSat * 0.01);
    if (shadowOn > 0.5) {
        vec2 q_o = aurea_px_to_uv(vec2(cos(shadowAngle), sin(shadowAngle)) * shadowDist * q_k);
        float q_s = q_up(sdv, uv - q_o).a * shadowOpacity * 0.01;
        q_b.rgb = mix(q_b.rgb, q_b.rgb * shadowColor.rgb, q_s);
        q_b.a = max(q_b.a, q_s * (bgLayer_connected ? 0.0 : 1.0));
    }
    vec3 q_c = q_fu * q_a + q_b.rgb * (1.0 - q_a);
    float q_ao = q_a + q_b.a * (1.0 - q_a);
    vec3 q_lw = vec3(0.0);
    if (wrapOn > 0.5) {
        vec4 q_w = q_up(bwv, uv); float q_fa = q_up(fav, uv).a;
        float q_m = q_a * clamp(1.0 - q_fa, 0.0, 1.0);
        q_m = pow(clamp(q_m * 2.0, 0.0, 1.0), max(wrapFalloff, 0.05));
        q_lw = q_w.rgb * q_m * wrapIntensity * 0.01;
        int q_md = int(wrapMode + 0.5);
        if (q_md == 0) q_c = q_c + q_lw - q_c * clamp(q_lw, 0.0, 1.0);
        else if (q_md == 1) q_c += q_lw;
        else q_c = mix(q_c, q_w.rgb, clamp(q_m * wrapIntensity * 0.01, 0.0, 1.0));
    }
    if (glowOn > 0.5) {
        vec3 q_g = q_up(glc, uv).rgb * glowIntensity * 0.01 * glowColor.rgb;
        q_c += q_g * (glowFgOnly > 0.5 ? q_a : 1.0);
    }
    if (hazeOn > 0.5) q_c = mix(q_c, hazeColor.rgb * q_ao, hazeAmount * 0.01 * (hazeFgOnly > 0.5 ? q_a : 1.0));
    int q_v = int(view + 0.5);
    if (q_v == 1) return vec4(q_fu * q_a, q_a);
    if (q_v == 2) return q_b;
    if (q_v == 3) return vec4(q_lw, 1.0);
    if (q_v == 4) return vec4(vec3(q_a), 1.0);
    return vec4(q_c, q_ao);
}
"""


def supercomp():
    g = GL()
    k = "aurea.layer.x / 1920.0"
    g.add("""
vec4 aurea_main(vec2 uv) { return bgLayer_connected ? texture(bgLayer, aurea_layer_uv(uv)) : vec4(bgColor.rgb, bgColorOn > 0.5 ? 1.0 : 0.0); }""",
          "bg", 0.5)
    bw = gauss_hv(g, "bw", "bg", f"wrapWidth * {k}", 0.5, active="wrapOn > 0.5")
    bb = gauss_hv(g, "bb", "bg", f"bgBlur * {k}", 0.5, active="bgBlur > 0.0")
    fa = gauss_hv(g, "fa", "aurea_source", f"wrapWidth * {k}", 0.5, active="wrapOn > 0.5", src_scale=1.0)
    eb = gauss_hv(g, "eb", "aurea_source", f"edgeBlur * {k}", 1.0, active="edgeBlur > 0.0")
    sd = gauss_hv(g, "sd", "aurea_source", f"shadowSoft * {k} + 0.5", 0.5, active="shadowOn > 0.5", src_scale=1.0)
    bm = gauss_hv(g, "bm", "bg", f"120.0 * {k}", 0.125, active="colorMatch > 0.0 || lumMatch > 0.0", src_scale=0.5)
    gl_glsl, gl_in = bloom_stack(g, "gw", """
vec4 aurea_main(vec2 uv) {
    if (glowOn < 0.5) return vec4(0.0);
    vec4 q_b = texture(bg, uv);
    float q_l = gx_l(q_b.rgb); float q_t = glowThreshold * 0.01;
    return vec4(q_b.rgb * smoothstep(q_t, q_t + 0.25, q_l), 1.0);
}""", extract_inputs=["bg"])
    g.add(gl_glsl + f"""
vec4 aurea_main(vec2 uv) {{ if (glowOn < 0.5) return vec4(0.0); return gw_bloom(uv, max(glowSize, 0.5) * {k}, 0.5); }}""",
          "glc", 0.5, gl_in)
    passes = g.final(SC_FINAL, [bw, bb, fa, eb, sd, bm, "glc"])
    p = [LI("bgLayer", "Background Layer"), B("bgColorOn", "Fill Empty Background", False),
         C("bgColor", "Background Color", "#202020"),
         F("bgBlur", "Background Blur", 0, 0, 200), F("bgExposure", "Background Exposure", 0, -4, 4),
         F("fgExposure", "Foreground Exposure", 0, -4, 4), F("fgSat", "Foreground Saturation", 100, 0, 200),
         F("colorMatch", "Color Match to Background", 0, 0, 100), F("lumMatch", "Brightness Match", 0, 0, 100),
         F("choke", "Edge Choke", 0, -20, 20), F("edgeBlur", "Edge Blur Radius", 0, 0, 50),
         F("edgeBlurAmt", "Edge Blur Amount", 100, 0, 100),
         B("wrapOn", "Light Wrap", True),
         vis(F("wrapWidth", "Light Wrap Width", 20, 0.5, 300), "wrapOn", True),
         vis(F("wrapIntensity", "Light Wrap Intensity", 60, 0, 400), "wrapOn", True),
         vis(F("wrapFalloff", "Light Wrap Falloff", 1, 0.1, 5), "wrapOn", True),
         vis(E("wrapMode", "Light Wrap Mode", ["Screen", "Add", "Normal"], 0), "wrapOn", True),
         B("glowOn", "Background Glow", False),
         vis(F("glowThreshold", "Glow Threshold", 70, 0, 100), "glowOn", True),
         vis(F("glowSize", "Glow Size", 60, 1, 500), "glowOn", True),
         vis(F("glowIntensity", "Glow Intensity", 50, 0, 400), "glowOn", True),
         vis(C("glowColor", "Glow Color", "#FFFFFF"), "glowOn", True),
         vis(B("glowFgOnly", "Glow Over Foreground Only", True), "glowOn", True),
         B("shadowOn", "Shadow", False),
         vis(A("shadowAngle", "Shadow Direction", 45), "shadowOn", True),
         vis(F("shadowDist", "Shadow Distance", 20, 0, 2000), "shadowOn", True),
         vis(F("shadowSoft", "Shadow Softness", 15, 0, 300), "shadowOn", True),
         vis(F("shadowOpacity", "Shadow Opacity", 60, 0, 100), "shadowOn", True),
         vis(C("shadowColor", "Shadow Color", "#000000"), "shadowOn", True),
         B("hazeOn", "Haze", False),
         vis(F("hazeAmount", "Haze Amount", 20, 0, 100), "hazeOn", True),
         vis(C("hazeColor", "Haze Color", "#B4C4D8"), "hazeOn", True),
         vis(B("hazeFgOnly", "Haze Foreground Only", True), "hazeOn", True),
         E("view", "View", ["Composite", "Foreground", "Background", "Light Wrap Only", "Matte"], 0)]
    presets = [{"id": "sub", "name": "Subtle Integration", "set": {"wrapIntensity": 40, "colorMatch": 25, "edgeBlur": 1.5}},
               {"id": "bright", "name": "Bright Backlight", "set": {"wrapIntensity": 140, "wrapWidth": 45, "glowOn": True,
                                                                    "glowThreshold": 60}},
               {"id": "dof", "name": "Shallow Depth", "set": {"bgBlur": 25, "wrapWidth": 30}},
               {"id": "fog", "name": "Foggy Day", "set": {"hazeOn": True, "hazeAmount": 30, "colorMatch": 40}},
               {"id": "shadow", "name": "Grounded Shadow", "set": {"shadowOn": True, "shadowDist": 35, "shadowSoft": 25}},
               {"id": "night", "name": "Night Plate", "set": {"fgExposure": -0.8, "colorMatch": 60, "lumMatch": 40,
                                                              "wrapIntensity": 80}}]
    return fx("supercomp", "GX Supercomp", "Red Giant Supercomp", CAT,
              "Places the layer over a background plate and integrates it: light wrap from the blurred plate, plate "
              "highlight glow, colour and brightness matching, edge choke / spread and edge blur, background blur, "
              "a soft shadow and haze, with separate views of each component.", p, passes, presets=presets)


# ======================================================================== Primatte Keyer
PK_COMMON = r"""
vec3 pk_rot(vec3 q_c, int q_d) { return q_d == 0 ? q_c.brg : (q_d == 2 ? q_c.gbr : q_c); }   // dominant -> .g
int pk_dom() { vec3 q_k = keyColor.rgb; return q_k.r >= q_k.g && q_k.r >= q_k.b ? 0 : (q_k.g >= q_k.b ? 1 : 2); }
float pk_matte(vec4 q_s) {
    vec3 q_e = q_tosrgb(aurea_unpremultiply(q_s).rgb); vec3 q_k = q_tosrgb(keyColor.rgb);
    int q_d = pk_dom();
    vec3 q_er = pk_rot(q_e, q_d); vec3 q_kr = pk_rot(q_k, q_d);
    float q_kd = max(q_kr.y - max(q_kr.x, q_kr.z) * (1.0 - balance * 0.01) - min(q_kr.x, q_kr.z) * balance * 0.01, 1e-3);
    float q_cd = q_er.y - max(q_er.x, q_er.z) * (1.0 - balance * 0.01) - min(q_er.x, q_er.z) * balance * 0.01;
    float q_s0 = q_cd / q_kd;
    float q_ld = abs(dot(q_e - q_k, vec3(0.2126, 0.7152, 0.0722)));
    q_s0 *= 1.0 - clamp(q_ld * lumaWeight * 0.02, 0.0, 1.0);
    float q_bg = 1.0 - cleanBg * 0.01; float q_fg = q_bg - max(cleanFg * 0.01, 0.005);
    float q_a = 1.0 - smoothstep(q_fg, q_bg, q_s0);
    return q_a * q_s.a;
}
"""
PK_RAW = PK_COMMON + r"""
vec4 aurea_main(vec2 uv) {
    float q_a = pk_matte(texture(aurea_source, uv));
    q_a = clamp((q_a - blackClip * 0.01) / max((whiteClip - blackClip) * 0.01, 1e-3), 0.0, 1.0);
    q_a = pow(q_a, 1.0 / max(matteGamma, 0.01));
    vec2 q_lu = aurea_layer_uv(uv);
    if (garbageLayer_connected) q_a *= texture(garbageLayer, q_lu).a;
    if (holdoutLayer_connected) q_a = max(q_a, texture(holdoutLayer, q_lu).a);
    return vec4(q_a);
}
"""
PK_CHOKE = r"""
vec4 aurea_main(vec2 uv) {
    float q_a = texture(km, uv).a;
    if (abs(choke) < 0.01) return vec4(q_a);
    vec2 q_t = aurea_px_to_uv(vec2(abs(choke) * aurea.layer.x / 1920.0));
    float q_m = q_a;
    for (int q_i = 0; q_i < 16; ++q_i) {
        float q_an = float(q_i) * 0.39269908;
        for (int q_j = 1; q_j <= 3; ++q_j) {
            float q_v = texture(km, uv + vec2(cos(q_an), sin(q_an)) * q_t * float(q_j) / 3.0).a;
            q_m = choke > 0.0 ? min(q_m, q_v) : max(q_m, q_v);
        }
    }
    return vec4(q_m);
}
"""
PK_FINAL = PK_COMMON + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    float q_a = matteBlur > 0.0 ? texture(kbv, uv).a : texture(kc, uv).a;
    vec3 q_c = aurea_unpremultiply(q_s).rgb;
    int q_d = pk_dom(); int q_sm = int(spillMethod + 0.5);
    vec3 q_r = pk_rot(q_c, q_d);
    float q_lim = q_sm == 1 ? 0.5 * (q_r.x + q_r.z) : (q_sm == 2 ? max(q_r.x, q_r.z) : (q_sm == 3 ? min(q_r.x, q_r.z) : q_r.y));
    float q_sp = max(q_r.y - q_lim, 0.0) * spillAmount * 0.01;
    if (q_sm > 0 && q_sm < 4) {
        q_r.y -= q_sp;
        vec3 q_back = q_d == 0 ? q_r.yzx : (q_d == 2 ? q_r.zxy : q_r);
        q_c = q_back + q_sp * spillReplace.rgb * spillReplaceAmt * 0.01;
    } else if (q_sm == 4) {
        float q_l = gx_l(q_c);
        q_c = mix(q_c, vec3(q_l), clamp(q_sp * 4.0, 0.0, 1.0));
    }
    if (edgeDesat > 0.0) q_c = mix(q_c, vec3(gx_l(q_c)), edgeDesat * 0.01 * clamp(1.0 - abs(q_a * 2.0 - 1.0), 0.0, 1.0));
    int q_v = int(view + 0.5);
    if (q_v == 1) return vec4(vec3(q_a), 1.0);
    if (q_v == 2) return vec4(vec3(q_a >= 0.999 ? 1.0 : (q_a <= 0.001 ? 0.0 : 0.5)), 1.0);
    if (q_v == 3) return vec4(q_c, 1.0) * q_s.a;
    if (q_v == 4) return q_s;
    vec4 q_fg = vec4(q_c * q_a, q_a);
    if (bgLayer_connected) { vec4 q_b = texture(bgLayer, aurea_layer_uv(uv)); return q_fg + q_b * (1.0 - q_a); }
    return q_fg;
}
"""


def primatte():
    g = G()
    g.add(PK_RAW, "km", 1.0)
    g.add(PK_CHOKE, "kc", 1.0, ["km"])
    kb = gauss_hv(g, "kb", "kc", "matteBlur * aurea.layer.x / 1920.0", 1.0, active="matteBlur > 0.0")
    passes = g.final(PK_FINAL, ["kc", kb])
    p = [C("keyColor", "Backing Color", "#1BB43C"),
         F("cleanBg", "Clean Background", 15, 0, 95), F("cleanFg", "Clean Foreground", 45, 0.5, 200),
         F("balance", "Screen Balance", 50, 0, 100), F("lumaWeight", "Luma Weighting", 20, 0, 100),
         F("matteGamma", "Matte Gamma", 1, 0.1, 5), F("blackClip", "Clip Black", 0, 0, 99),
         F("whiteClip", "Clip White", 100, 1, 100),
         F("choke", "Shrink / Grow", 0, -20, 20), F("matteBlur", "Matte Blur", 0, 0, 50),
         E("spillMethod", "Spill Method", ["Off", "Average", "Maximum (strong)", "Minimum (gentle)", "Desaturate"], 1),
         F("spillAmount", "Spill Suppression", 100, 0, 100),
         C("spillReplace", "Spill Replacement Color", "#808080"),
         F("spillReplaceAmt", "Spill Replacement Amount", 50, 0, 200),
         F("edgeDesat", "Edge Desaturation", 0, 0, 100),
         LI("garbageLayer", "Garbage Matte Layer"), LI("holdoutLayer", "Holdout Matte Layer"),
         LI("bgLayer", "Background Layer"),
         E("view", "View", ["Composite", "Matte", "Status", "Foreground (despilled)", "Original"], 0)]
    presets = [{"id": "green", "name": "Green Screen", "set": {"keyColor": "#1BB43C"}},
               {"id": "blue", "name": "Blue Screen", "set": {"keyColor": "#1E3CC8"}},
               {"id": "hair", "name": "Fine Hair", "set": {"cleanFg": 80, "matteGamma": 0.8, "spillMethod": 3}},
               {"id": "hard", "name": "Hard Edge", "set": {"cleanBg": 30, "cleanFg": 15, "choke": 1, "matteBlur": 0.8}},
               {"id": "uneven", "name": "Uneven Screen", "set": {"cleanBg": 30, "cleanFg": 70, "lumaWeight": 5}},
               {"id": "spill", "name": "Heavy Spill", "set": {"spillMethod": 2, "spillReplaceAmt": 90, "edgeDesat": 40}}]
    return fx("primatte-keyer", "GX Primatte Keyer", "Red Giant Primatte Keyer", "Keying",
              "Colour-difference keyer around a backing colour with clean background / foreground thresholds, screen "
              "balance, luma weighting, matte gamma and clipping, shrink / grow, matte blur, spill suppression with a "
              "replacement colour, edge desaturation, garbage / holdout layers, a background layer and a status view.",
              p, passes, presets=presets)


# ======================================================================== Optical Glow
OG_EXTRACT = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    int q_m = int(glowSource + 0.5);
    vec3 q_c = q_s.rgb;
    if (q_m == 1) return vec4(q_c, q_s.a);
    if (q_m == 2) return vec4(vec3(q_s.a), q_s.a);
    float q_l = q_m == 3 ? gx_mx(q_c) : gx_l(q_c);
    float q_t = threshold * 0.01; float q_k = max(softness * 0.01, 0.002);
    float q_w = smoothstep(q_t - q_k, q_t + q_k, q_l);
    return vec4(q_c * q_w, q_s.a * q_w);
}
"""
OG_FINAL = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    vec3 q_g = q_up(ogc, uv).rgb * intensity * 0.01;
    int q_cm = int(colorMode + 0.5);
    if (q_cm == 1) q_g = gx_l(q_g) * tint.rgb * 1.6;
    else if (q_cm == 2) q_g *= tint.rgb;
    if (q_cm == 3) { float q_l = gx_l(q_g); q_g = glowGrad(clamp(q_l, 0.0, 1.0)).rgb * q_l; }
    q_g = mix(vec3(gx_l(q_g)), q_g, glowSat * 0.01);
    if (glowOnly > 0.5) return vec4(q_g, clamp(gx_mx(q_g), 0.0, 1.0));
    vec3 q_c = int(compMode + 0.5) == 0 ? q_s.rgb + q_g - q_s.rgb * clamp(q_g, 0.0, 1.0) : q_s.rgb + q_g;
    return vec4(q_c, max(q_s.a, clamp(gx_mx(q_g), 0.0, 1.0)));
}
"""


def optical_glow():
    g = GL()
    k = "aurea.layer.x / 1920.0"
    og, og_in = bloom_stack(g, "og", OG_EXTRACT, aspect="log(max(glowAspect, 0.05)) * 0.5")
    g.add(og + f"""
vec4 aurea_main(vec2 uv) {{
    float q_R = max(radius, 0.5) * {k}; float q_c = clamp(chroma * 0.01, 0.0, 0.9); float q_t = clamp(tail * 0.01, 0.0, 1.0);
    if (q_c < 0.005) return og_bloom(uv, q_R, q_t);
    return vec4(og_bloom(uv, q_R * (1.0 + q_c), q_t).r, og_bloom(uv, q_R, q_t).g, og_bloom(uv, q_R * (1.0 - q_c * 0.6), q_t).b, 1.0);
}}""", "ogc", 0.5, og_in)
    passes = g.final(OG_FINAL, ["ogc"])
    p = [E("glowSource", "Glow Source", ["Luminance Threshold", "Whole Image", "Alpha", "Brightest Channel"], 0),
         F("threshold", "Threshold", 60, 0, 100), F("softness", "Threshold Softness", 15, 0, 100),
         F("radius", "Size", 80, 1, 1000), F("intensity", "Intensity", 100, 0, 1000),
         F("tail", "Long Tail", 50, 0, 100), F("glowAspect", "Aspect", 1, 0.05, 20),
         F("chroma", "Chromatic Spread", 0, 0, 90),
         E("colorMode", "Color", ["Original", "Tint", "Multiply Tint", "Gradient"], 0),
         C("tint", "Tint Color", "#FFC48A"), GR("glowGrad", "Glow Gradient"),
         F("glowSat", "Glow Saturation", 100, 0, 300),
         E("compMode", "Composite", ["Screen", "Add"], 0), B("glowOnly", "Glow Only", False)]
    presets = [{"id": "soft", "name": "Soft Bloom", "set": {"threshold": 40, "radius": 120, "intensity": 60}},
               {"id": "hot", "name": "Hot Highlights", "set": {"threshold": 80, "radius": 40, "intensity": 220,
                                                              "compMode": 1}},
               {"id": "neon", "name": "Neon", "set": {"glowSource": 1, "radius": 30, "intensity": 180, "glowSat": 160}},
               {"id": "anam", "name": "Anamorphic Glow", "set": {"glowAspect": 6, "colorMode": 2, "tint": "#8CB4FF",
                                                                "radius": 150}},
               {"id": "prism", "name": "Prism Glow", "set": {"chroma": 45, "radius": 100, "intensity": 140}},
               {"id": "warm", "name": "Warm Diffusion", "set": {"colorMode": 1, "tint": "#FFB070", "threshold": 30,
                                                               "radius": 200, "intensity": 70}}]
    return fx("optical-glow", "GX Optical Glow", "Red Giant Optical Glow", "Light",
              "Physically shaped glow: threshold extraction, a 17-pass multi-scale gaussian sum with a long tail and "
              "aspect, chromatic radius spread per channel, tint, gradient or original colour, screen or add.",
              p, passes, presets=presets)


# ======================================================================== Chromatic Displacement
CD = r"""
float cd_map(vec2 uv) {
    vec4 q_s = dispLayer_connected ? texture(dispLayer, aurea_layer_uv(uv)) : texture(aurea_source, uv);
    vec4 q_u = aurea_unpremultiply(q_s);
    int q_c = int(mapChannel + 0.5);
    if (q_c == 1) return q_u.r * q_s.a;
    if (q_c == 2) return q_u.g * q_s.a;
    if (q_c == 3) return q_u.b * q_s.a;
    if (q_c == 4) return q_s.a;
    return gx_l(q_tosrgb(q_u.rgb)) * q_s.a;
}
float cd_mapb(vec2 uv) {
    if (mapBlur <= 0.0) return cd_map(uv);
    vec2 q_t = aurea_px_to_uv(vec2(mapBlur * aurea.layer.x / 1920.0));
    return (cd_map(uv) * 2.0 + cd_map(uv + vec2(q_t.x, 0.0)) + cd_map(uv - vec2(q_t.x, 0.0))
          + cd_map(uv + vec2(0.0, q_t.y)) + cd_map(uv - vec2(0.0, q_t.y))) / 6.0;
}
vec4 cd_src(vec2 q_uv) {
    int q_e = int(edgeMode + 0.5);
    if (q_e == 0) return texture(aurea_source, q_clampl(q_uv));
    if (q_e == 1) {
        vec2 q_l = aurea_layer_uv(q_uv); q_l = 1.0 - abs(1.0 - mod(q_l, 2.0));
        return texture(aurea_source, aurea_uv_from_layer(q_l));
    }
    return texture(aurea_source, q_uv);
}
vec4 aurea_main(vec2 uv) {
    float q_k = aurea.layer.x / 1920.0;
    float q_m = cd_mapb(uv);
    int q_md = int(dispMode + 0.5);
    vec2 q_px = gx_px(uv);
    vec2 q_d;
    if (q_md == 0) {
        vec2 q_c = aurea_layer_uv(center) * aurea.layer.xy; vec2 q_v = q_px - q_c;
        q_d = (length(q_v) > 1e-3 ? normalize(q_v) : vec2(0.0)) * (q_m - mapMid * 0.01);
    } else if (q_md == 1) q_d = vec2(cos(angle), sin(angle)) * (q_m - mapMid * 0.01);
    else if (q_md == 2) {
        vec2 q_t = aurea_px_to_uv(vec2(2.0 * q_k + 1.0));
        q_d = vec2(cd_mapb(uv + vec2(q_t.x, 0.0)) - cd_mapb(uv - vec2(q_t.x, 0.0)),
                   cd_mapb(uv + vec2(0.0, q_t.y)) - cd_mapb(uv - vec2(0.0, q_t.y))) * 4.0;
    } else {
        vec4 q_s = dispLayer_connected ? texture(dispLayer, aurea_layer_uv(uv)) : texture(aurea_source, uv);
        vec3 q_u = aurea_unpremultiply(q_s).rgb; q_d = (q_u.rg - 0.5) * 2.0 * q_s.a;
    }
    vec2 q_off = aurea_px_to_uv(q_d * amount * q_k);
    int q_n = int(spectrum + 0.5) == 0 ? 3 : clamp(int(samples + 0.5), 3, 16);
    vec4 q_acc = vec4(0.0); vec3 q_ws = vec3(0.0); float q_wa = 0.0;
    for (int q_i = 0; q_i < 16; ++q_i) {
        if (q_i >= q_n) break;
        float q_t = float(q_i) / float(q_n - 1);
        vec3 q_w;
        if (q_n == 3) q_w = q_i == 0 ? vec3(1.0, 0.0, 0.0) : (q_i == 1 ? vec3(0.0, 1.0, 0.0) : vec3(0.0, 0.0, 1.0));
        else q_w = vec3(exp(-pow((q_t - 0.08) / 0.27, 2.0)), exp(-pow((q_t - 0.5) / 0.25, 2.0)), exp(-pow((q_t - 0.92) / 0.27, 2.0)));
        float q_sc = 1.0 + dispersion * 0.01 * (q_t - 0.5) * 2.0;
        vec4 q_s = cd_src(uv + q_off * q_sc);
        q_acc.rgb += q_s.rgb * q_w; q_ws += q_w; q_acc.a += q_s.a; q_wa += 1.0;
    }
    vec4 q_r = vec4(q_acc.rgb / max(q_ws, vec3(1e-4)), q_acc.a / q_wa);
    return mix(texture(aurea_source, uv), q_r, mixAmt * 0.01);
}
"""


def chroma_disp():
    p = [LI("dispLayer", "Displacement Layer"),
         E("mapChannel", "Map Channel", ["Luminance", "Red", "Green", "Blue", "Alpha"], 0),
         F("mapBlur", "Map Blur", 2, 0, 50), F("mapMid", "Neutral Value", 50, 0, 100),
         E("dispMode", "Displacement Direction", ["Radial", "Directional", "Map Gradient", "Map Red/Green as XY"], 2),
         PT("center", "Radial Center"), A("angle", "Direction", 0),
         F("amount", "Displacement", 25, -1000, 1000), F("dispersion", "Dispersion", 60, 0, 300),
         E("spectrum", "Spectrum", ["RGB (3 samples)", "Spectral"], 1), I("samples", "Spectral Samples", 9, 3, 16),
         E("edgeMode", "Edges", ["Clamp", "Mirror", "Transparent"], 0), F("mixAmt", "Mix", 100, 0, 100)]
    presets = [{"id": "glass", "name": "Glass Lens", "set": {"dispMode": 0, "amount": 40, "dispersion": 80}},
               {"id": "emboss", "name": "Prismatic Emboss", "set": {"dispMode": 2, "amount": 60, "dispersion": 120}},
               {"id": "shift", "name": "Channel Shift", "set": {"dispMode": 1, "spectrum": 0, "amount": 12, "mapMid": 0}},
               {"id": "liquid", "name": "Liquid Rainbow", "set": {"mapBlur": 12, "amount": 120, "dispersion": 200}}]
    return fx("chromatic-displacement", "GX Chromatic Displacement", "Red Giant Chromatic Displacement", "Distort",
              "Displaces the image by a map (another layer or the layer itself) radially, along a direction, along the "
              "map gradient or by red / green as XY, splitting the displacement into up to 16 spectral samples.",
              [*p], G().final(CD), presets=presets)


# ======================================================================== Light Factory
LF = r"""
float lf_hex(vec2 q_p, float q_r, float q_rot) {
    float q_c = cos(q_rot), q_s = sin(q_rot); q_p = vec2(q_c * q_p.x - q_s * q_p.y, q_s * q_p.x + q_c * q_p.y);
    q_p = abs(q_p);
    return max(q_p.x * 0.8660254 + q_p.y * 0.5, q_p.y) - q_r;
}
float lf_vis() {
    vec2 q_l = lightPos;
    float q_a = 0.0;
    for (int q_i = 0; q_i < 9; ++q_i) {
        vec2 q_o = aurea_px_to_uv(vec2(float(q_i - (q_i / 3) * 3) - 1.0, float(q_i / 3) - 1.0) * obscureSoft * aurea.layer.x / 1920.0);
        float q_v = 0.0;
        int q_m = int(obscureMode + 0.5);
        if (q_m == 1) q_v = texture(aurea_source, q_l + q_o).a;
        else if (q_m == 2 && obscureLayer_connected) q_v = texture(obscureLayer, aurea_layer_uv(q_l + q_o)).a;
        q_a += q_v;
    }
    return 1.0 - q_a / 9.0;
}
vec3 lf_hue(float q_h) { return clamp(abs(fract(q_h + vec3(0.0, 0.6667, 0.3333)) * 6.0 - 3.0) - 1.0, 0.0, 1.0); }
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    float q_k = aurea.layer.x / 1920.0 * scale * 0.01;
    vec2 q_px = gx_px(uv);
    vec2 q_L = aurea_layer_uv(lightPos) * aurea.layer.xy; vec2 q_C = aurea_layer_uv(axisCenter) * aurea.layer.xy;
    vec2 q_v = q_px - q_L; float q_d = length(q_v); float q_an = atan(q_v.y, q_v.x) - streakAngle;
    int q_t = int(flareType + 0.5);
    //                            glow halo ring streak sparkle anam ghosts star
    float q_wg[10] = float[10](1.0, 1.2, 0.8, 0.9, 1.4, 1.0, 0.6, 1.5, 1.3, 0.7);
    float q_wh[10] = float[10](0.6, 0.2, 0.0, 1.2, 0.3, 0.4, 0.0, 0.4, 1.0, 0.0);
    float q_wr[10] = float[10](0.5, 0.3, 0.0, 0.3, 0.6, 0.0, 0.0, 0.2, 1.4, 0.0);
    float q_ws[10] = float[10](0.5, 0.2, 1.4, 0.2, 0.2, 0.6, 1.6, 0.0, 0.3, 0.3);
    float q_wp[10] = float[10](0.4, 0.0, 0.8, 0.2, 0.0, 0.5, 1.2, 0.3, 0.2, 0.6);
    float q_wa[10] = float[10](0.0, 1.6, 0.0, 0.0, 0.8, 0.0, 0.3, 0.0, 0.0, 0.0);
    float q_wo[10] = float[10](1.0, 0.6, 0.2, 0.4, 1.6, 0.3, 0.3, 0.6, 0.8, 0.2);
    vec3 q_tc[10] = vec3[10](vec3(1.0, 0.92, 0.82), vec3(0.75, 0.88, 1.0), vec3(1.0, 1.0, 1.0), vec3(1.0, 0.7, 0.45),
                             vec3(0.6, 1.0, 0.9), vec3(1.0, 0.95, 0.85), vec3(1.0, 0.85, 0.6), vec3(0.7, 0.85, 1.0),
                             vec3(1.0, 0.6, 0.3), vec3(1.0, 1.0, 1.0));
    int q_n = clamp(int(streakCount + 0.5), 2, 24);
    vec3 q_base = q_tc[q_t] * color.rgb;
    vec3 q_f = vec3(0.0);
    // glow
    q_f += q_base * (exp(-q_d / (55.0 * q_k)) * 0.55 + exp(-q_d * q_d / pow(16.0 * q_k, 2.0))) * q_wg[q_t] * glowAmt * 0.01;
    // halo
    float q_hr = 190.0 * q_k; float q_hw = 14.0 * q_k;
    q_f += q_base * exp(-pow((q_d - q_hr) / q_hw, 2.0)) * 0.22 * q_wh[q_t] * haloAmt * 0.01;
    // chromatic ring
    vec3 q_rr = vec3(1.0, 0.94, 0.88) * 320.0 * q_k;
    q_f += vec3(exp(-pow((q_d - q_rr.r) / (5.0 * q_k), 2.0)), exp(-pow((q_d - q_rr.g) / (5.0 * q_k), 2.0)),
                exp(-pow((q_d - q_rr.b) / (5.0 * q_k), 2.0))) * 0.18 * q_wr[q_t] * ringAmt * 0.01;
    // n-ray streaks
    float q_ray = pow(abs(cos(q_an * float(q_n) * 0.5)), 220.0 / max(streakWidth, 1.0));
    q_f += q_base * q_ray * exp(-q_d / (420.0 * q_k * streakLength * 0.01)) * 0.8 * q_ws[q_t] * streakAmt * 0.01;
    // sparkle: many thin random-length rays
    float q_spk = q_noise(vec3(q_an * 9.0, sparkleSeed, aurea.time.x * flickerSpeed * 0.3));
    float q_sp2 = pow(abs(cos(q_an * 37.0)), 60.0) * smoothstep(0.0, 0.6, q_spk);
    q_f += q_base * q_sp2 * exp(-q_d / (260.0 * q_k)) * 0.7 * q_wp[q_t] * sparkleAmt * 0.01;
    // star cross
    q_f += q_base * (exp(-abs(q_v.y) / (2.0 * q_k)) * exp(-abs(q_v.x) / (300.0 * q_k)) + exp(-abs(q_v.x) / (2.0 * q_k)) * exp(-abs(q_v.y) / (300.0 * q_k)))
         * 0.35 * float(q_t == 9 || q_t == 2 || q_t == 0) * starAmt * 0.01;
    // anamorphic streak
    q_f += vec3(0.45, 0.65, 1.0) * color.rgb * exp(-abs(q_v.y) / (2.5 * q_k)) * exp(-abs(q_v.x) / (900.0 * q_k * anamLength * 0.01))
         * q_wa[q_t] * anamAmt * 0.01;
    // ghosts along the axis from the light through the axis centre
    int q_gn = clamp(int(ghostCount + 0.5), 0, 16);
    vec2 q_ax = q_C - q_L;
    for (int q_i = 0; q_i < 16; ++q_i) {
        if (q_i >= q_gn) break;
        vec3 q_h = q_hash3(vec3(float(q_i), ghostSeed, 11.0));
        float q_fp = mix(0.35, 2.3, q_h.x);
        vec2 q_gp = q_L + q_ax * q_fp;
        float q_gr = mix(14.0, 110.0, q_h.y * q_h.y) * q_k;
        vec3 q_gc = mix(vec3(1.0), lf_hue(q_h.z), 0.65) * q_base;
        vec3 q_e;
        for (int q_c = 0; q_c < 3; ++q_c) {
            float q_rc = q_gr * (1.0 + (float(q_c) - 1.0) * ghostChroma * 0.004);
            float q_sd = q_h.y > 0.5 ? lf_hex(q_px - q_gp, q_rc, ghostRot) : length(q_px - q_gp) - q_rc;
            float q_g = 1.0 - smoothstep(-q_rc * 0.15 - 1.0, 1.0, q_sd);
            q_g *= 0.55 + 0.45 * smoothstep(-q_rc, 0.0, q_sd);
            if (q_c == 0) q_e.r = q_g; else if (q_c == 1) q_e.g = q_g; else q_e.b = q_g;
        }
        q_f += q_gc * q_e * mix(0.04, 0.16, q_h.z) * q_wo[q_t] * ghostAmt * 0.01;
    }
    float q_vis = lf_vis();
    float q_fl = 1.0 + flicker * 0.01 * q_noise(vec3(aurea.time.x * flickerSpeed, 3.7, 1.1));
    q_f *= brightness * 0.01 * q_vis * max(q_fl, 0.0);
    int q_cm = int(compMode + 0.5);
    if (q_cm == 2) return vec4(q_f, clamp(gx_mx(q_f), 0.0, 1.0));
    vec3 q_o = q_cm == 0 ? q_src.rgb + q_f - q_src.rgb * clamp(q_f, 0.0, 1.0) : q_src.rgb + q_f;
    return vec4(q_o, max(q_src.a, clamp(gx_mx(q_f), 0.0, 1.0)));
}
"""


def light_factory():
    types = ["Classic Prime", "Anamorphic Blue", "Spot Star", "Sunset Halo", "Sci-Fi Ghosts", "Bright Bulb",
             "Concert Starburst", "Cool Glow", "Warm Rings", "Glint"]
    p = [PT("lightPos", "Light Source Location", (0.3, 0.3)), PT("axisCenter", "Flare Axis Center", (0.5, 0.5)),
         E("flareType", "Flare Type", types, 0), F("brightness", "Brightness", 100, 0, 1000),
         F("scale", "Scale", 100, 5, 1000), C("color", "Color", "#FFFFFF"),
         A("streakAngle", "Angle", 0),
         E("obscureMode", "Obscuration", ["Off", "Layer Alpha at Source", "Obscure Layer Alpha"], 0),
         LI("obscureLayer", "Obscure Layer"), F("obscureSoft", "Obscuration Softness", 10, 0, 200),
         F("glowAmt", "Glow", 100, 0, 500), F("haloAmt", "Halo", 100, 0, 500), F("ringAmt", "Chromatic Ring", 100, 0, 500),
         F("streakAmt", "Streaks", 100, 0, 500), I("streakCount", "Number of Streaks", 6, 2, 24),
         F("streakLength", "Streak Length", 100, 5, 500), F("streakWidth", "Streak Width", 100, 5, 1000),
         F("sparkleAmt", "Sparkle", 100, 0, 500), F("sparkleSeed", "Sparkle Seed", 1, 0, 1000),
         F("starAmt", "Star Cross", 100, 0, 500),
         F("anamAmt", "Anamorphic Streak", 100, 0, 500), F("anamLength", "Anamorphic Length", 100, 5, 500),
         F("ghostAmt", "Ghosts", 100, 0, 500), I("ghostCount", "Number of Ghosts", 8, 0, 16),
         F("ghostSeed", "Ghost Seed", 3, 0, 1000), F("ghostChroma", "Ghost Chroma", 30, 0, 100),
         A("ghostRot", "Ghost Rotation", 0),
         F("flicker", "Flicker", 0, 0, 100), F("flickerSpeed", "Flicker Speed", 6, 0, 60),
         E("compMode", "Composite", ["Screen", "Add", "Flare Only"], 0)]
    presets = [{"id": t.lower().replace(" ", "-"), "name": t, "set": {"flareType": i}} for i, t in enumerate(types)]
    return fx("light-factory", "GX Knoll Light Factory", "Knoll Light Factory (Red Giant)", "Light",
              "Procedural lens flare built from glow, halo, chromatic ring, n-ray streaks, sparkle rays, star cross, "
              "anamorphic streak and hexagonal / round chromatic ghosts along the flare axis, with ten flare types, "
              "per-element amounts, flicker and obscuration by layer alpha.", p, G().final(LF), presets=presets)


# ======================================================================== Shadow
SH = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    float q_k = aurea.layer.x / 1920.0;
    vec2 q_px = gx_px(uv);
    float q_a = 0.0;
    if (int(shadowType + 0.5) == 0) {
        vec2 q_o = vec2(cos(angle), sin(angle)) * dropDist * q_k;
        q_a = sp_var(aurea_uv_from_layer((q_px - q_o) / aurea.layer.xy), softness * q_k).a;
    } else {
        float q_G = aurea_layer_uv(groundPoint).y * aurea.layer.y;
        float q_sy = cos(castAngle) * castLength * 0.01; float q_sx = sin(castAngle) * castLength * 0.01;
        float q_h = abs(q_sy) > 1e-3 ? (q_G - q_px.y) / q_sy : -1.0;
        if (q_h >= 0.0) {
            vec2 q_o = vec2(q_px.x - q_h * q_sx, q_G - q_h);
            float q_sig = (softness + q_h * softGrow * 0.01) * q_k;
            q_a = sp_var(aurea_uv_from_layer(q_o / aurea.layer.xy), q_sig).a * exp(-q_h / max(fade * q_k, 1.0));
        }
    }
    q_a = clamp(q_a * opacity * 0.01, 0.0, 1.0);
    vec4 q_sh = vec4(shadowColor.rgb, 1.0) * q_a;
    if (shadowOnly > 0.5) return q_sh * (1.0 - q_s.a);
    return q_s + q_sh * (1.0 - q_s.a);
}
"""


def shadow():
    g = G()
    sp, sp_in = blur_pyramid(g, "sp", "aurea_source", 1.0, levels=7)
    passes = g.final(sp + SH, sp_in)
    p = [E("shadowType", "Shadow Type", ["Drop", "Cast on Ground"], 0),
         C("shadowColor", "Color", "#000000"), F("opacity", "Opacity", 60, 0, 100),
         F("softness", "Softness", 8, 0, 128),
         vis(A("angle", "Direction", 135), "shadowType", 0),
         vis(F("dropDist", "Distance", 20, 0, 4000), "shadowType", 0),
         vis(PT("groundPoint", "Ground Level", (0.5, 0.85)), "shadowType", 1),
         vis(A("castAngle", "Cast Direction", 30, -180, 180), "shadowType", 1),
         vis(F("castLength", "Cast Length", 60, 1, 400), "shadowType", 1),
         vis(F("softGrow", "Softness Growth", 20, 0, 200), "shadowType", 1),
         vis(F("fade", "Fade Distance", 600, 1, 10000), "shadowType", 1),
         B("shadowOnly", "Shadow Only", False)]
    presets = [{"id": "drop", "name": "Soft Drop", "set": {"dropDist": 15, "softness": 12}},
               {"id": "hard", "name": "Hard Drop", "set": {"dropDist": 8, "softness": 0, "opacity": 80}},
               {"id": "sun", "name": "Long Sun Shadow", "set": {"shadowType": 1, "castAngle": 60, "castLength": 120}},
               {"id": "noon", "name": "Short Noon Shadow", "set": {"shadowType": 1, "castAngle": 10, "castLength": 25}},
               {"id": "front", "name": "Front Light", "set": {"shadowType": 1, "castAngle": 170, "castLength": 70}}]
    return fx("shadow", "GX Shadow", "Red Giant Shadow", CAT,
              "Drop shadow, or a shadow cast on a ground line with direction and length, softness that grows with the "
              "distance from the contact point and an exponential fade.", p, passes, presets=presets)


# ======================================================================== Reflection
RF = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    float q_k = aurea.layer.x / 1920.0;
    vec2 q_px = gx_px(uv);
    vec2 q_P = aurea_layer_uv(floorPoint) * aurea.layer.xy;
    vec2 q_t = vec2(cos(floorAngle), sin(floorAngle)); vec2 q_n = vec2(-q_t.y, q_t.x);
    float q_d = dot(q_px - q_P, q_n) - offset * q_k;
    if (q_d <= 0.0) return reflOnly > 0.5 ? vec4(0.0) : q_s;
    float q_x = dot(q_px - q_P, q_t);
    float q_dd = q_d / max(squash * 0.01, 0.05);
    q_x += ripple * q_k * sin(q_d / max(rippleSize * q_k, 0.5) + aurea.time.x * rippleSpeed) * clamp(q_d / (200.0 * q_k), 0.0, 1.0);
    vec2 q_src = q_P + q_t * q_x - q_n * q_dd;
    float q_sig = (blur + q_d * blurGrow * 0.01) * q_k;
    vec4 q_r = rp_var(aurea_uv_from_layer(q_src / aurea.layer.xy), q_sig);
    float q_f = opacity * 0.01 * exp(-q_d / max(falloff * q_k, 1.0));
    q_r.rgb = mix(q_r.rgb, q_r.rgb * tint.rgb, tintAmt * 0.01);
    q_r *= q_f;
    if (reflOnly > 0.5) return q_r;
    return q_s + q_r * (1.0 - q_s.a);
}
"""


def reflection():
    g = G()
    rp, rp_in = blur_pyramid(g, "rp", "aurea_source", 1.0, levels=7)
    passes = g.final(rp + RF, rp_in)
    p = [PT("floorPoint", "Floor Position", (0.5, 0.75)), A("floorAngle", "Floor Angle", 0),
         F("offset", "Offset", 0, -2000, 2000), F("opacity", "Opacity", 50, 0, 100),
         F("falloff", "Fade Distance", 300, 1, 10000), F("squash", "Vertical Scale", 100, 5, 400),
         F("blur", "Blur", 0, 0, 128), F("blurGrow", "Blur Growth", 15, 0, 200),
         F("ripple", "Ripple Amount", 0, 0, 200), F("rippleSize", "Ripple Size", 12, 0.5, 500),
         F("rippleSpeed", "Ripple Speed", 3, -50, 50),
         C("tint", "Tint", "#8EA8C8"), F("tintAmt", "Tint Amount", 0, 0, 100),
         B("reflOnly", "Reflection Only", False)]
    presets = [{"id": "glossy", "name": "Glossy Floor", "set": {"opacity": 40, "falloff": 220, "blurGrow": 8}},
               {"id": "mirror", "name": "Mirror", "set": {"opacity": 90, "falloff": 5000, "blurGrow": 0}},
               {"id": "water", "name": "Water", "set": {"ripple": 6, "rippleSize": 6, "tintAmt": 40, "opacity": 60,
                                                        "blurGrow": 6}},
               {"id": "satin", "name": "Satin", "set": {"opacity": 30, "blur": 6, "blurGrow": 35, "falloff": 160}}]
    return fx("reflection", "GX Reflection", "Red Giant Reflection", CAT,
              "Mirror reflection about a floor line at any angle with offset, vertical squash, fade with distance, "
              "blur that grows away from the contact line, animated ripples and tint.", p, passes, presets=presets)


# ======================================================================== Spot Clone
SPC = r"""
vec4 cl_spot(vec2 uv, vec2 q_px, bool q_on, vec2 q_sp, vec2 q_dp, float q_r, float q_fe, float q_rot, float q_sc,
             int q_sh, out float q_m) {
    q_m = 0.0;
    if (!q_on) return vec4(0.0);
    float q_k = aurea.layer.x / 1920.0;
    vec2 q_S = aurea_layer_uv(q_sp) * aurea.layer.xy; vec2 q_D = aurea_layer_uv(q_dp) * aurea.layer.xy;
    vec2 q_v = q_px - q_D; float q_R = max(q_r * q_k, 0.5);
    float q_dist = q_sh == 0 ? length(q_v) : max(abs(q_v.x), abs(q_v.y));
    q_m = 1.0 - smoothstep(q_R * (1.0 - q_fe * 0.01) - 0.5, q_R + 0.5, q_dist);
    if (q_m <= 0.0) return vec4(0.0);
    float q_c = cos(q_rot), q_s = sin(q_rot);
    vec2 q_w = vec2(q_c * q_v.x - q_s * q_v.y, q_s * q_v.x + q_c * q_v.y) / max(q_sc * 0.01, 0.01);
    vec2 q_su = aurea_uv_from_layer((q_S + q_w) / aurea.layer.xy);
    vec4 q_col = texture(aurea_source, q_su);
    if (colorMatch > 0.0) {
        vec4 q_ms = q_up(cmv, aurea_uv_from_layer(q_S / aurea.layer.xy));
        vec4 q_md = q_up(cmv, uv);
        q_col.rgb += (q_md.rgb - q_ms.rgb) * colorMatch * 0.01 * q_col.a;
    }
    return q_col;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    vec2 q_px = gx_px(uv);
    float q_m1; float q_m2;
    vec4 q_c1 = cl_spot(uv, q_px, spot1 > 0.5, src1, dst1, radius1, feather1, rot1, scale1, int(shape1 + 0.5), q_m1);
    vec4 q_c2 = cl_spot(uv, q_px, spot2 > 0.5, src2, dst2, radius2, feather2, rot2, scale2, int(shape2 + 0.5), q_m2);
    vec4 q_o = mix(q_s, q_c1, q_m1 * opacity * 0.01);
    q_o = mix(q_o, q_c2, q_m2 * opacity * 0.01);
    if (showSpots > 0.5) {
        float q_k = aurea.layer.x / 1920.0;
        for (int q_i = 0; q_i < 4; ++q_i) {
            bool q_on = q_i < 2 ? spot1 > 0.5 : spot2 > 0.5;
            if (!q_on) continue;
            vec2 q_p = q_i == 0 ? src1 : (q_i == 1 ? dst1 : (q_i == 2 ? src2 : dst2));
            float q_r = (q_i < 2 ? radius1 : radius2) * q_k;
            float q_d = abs(length(q_px - aurea_layer_uv(q_p) * aurea.layer.xy) - q_r);
            float q_l = 1.0 - smoothstep(0.5, 1.5, q_d);
            q_o = mix(q_o, vec4((q_i == 0 || q_i == 2) ? vec3(0.2, 0.9, 1.0) : vec3(1.0, 0.8, 0.2), 1.0), q_l);
        }
    }
    return q_o;
}
"""


def spot_clone():
    g = G()
    cm = gauss_hv(g, "cm", "aurea_source", "max(radius1, radius2) * 0.5 * aurea.layer.x / 1920.0 + 2.0", 0.25,
                  active="colorMatch > 0.0", src_scale=1.0)
    passes = g.final(SPC, [cm])
    p = []
    for i, (s, d) in enumerate([((0.3, 0.5), (0.6, 0.5)), ((0.3, 0.3), (0.7, 0.3))], start=1):
        p += [B(f"spot{i}", f"Spot {i}", i == 1)]
        p += visall([PT(f"src{i}", f"Spot {i} Source", s), PT(f"dst{i}", f"Spot {i} Destination", d),
                     F(f"radius{i}", f"Spot {i} Radius", 60, 1, 2000), F(f"feather{i}", f"Spot {i} Feather", 40, 0, 100),
                     A(f"rot{i}", f"Spot {i} Rotation", 0), F(f"scale{i}", f"Spot {i} Scale", 100, 10, 400),
                     E(f"shape{i}", f"Spot {i} Shape", ["Ellipse", "Rectangle"], 0)], f"spot{i}", True)
    p += [F("colorMatch", "Color Match", 0, 0, 100), F("opacity", "Opacity", 100, 0, 100),
          B("showSpots", "Show Spot Outlines", False)]
    return fx("spot-clone", "GX Spot Clone Tracker", "Red Giant Spot Clone Tracker", "Utility",
              "Clones image regions from a source point to a destination with radius, feather, rotation, scale and "
              "shape for two spots, colour matching to the destination surroundings and outline display. Points can be "
              "keyframed or driven by a tracker.", p, passes)


# ======================================================================== King Pin
KP = r"""
mat3 kp_sq2q(vec2 q_0, vec2 q_1, vec2 q_2, vec2 q_3) {   // unit square -> quad (0:tl 1:tr 2:br 3:bl)
    vec2 q_d1 = q_1 - q_2; vec2 q_d2 = q_3 - q_2; vec2 q_s = q_0 - q_1 + q_2 - q_3;
    float q_den = q_d1.x * q_d2.y - q_d2.x * q_d1.y;
    float q_g = abs(q_den) > 1e-9 ? (q_s.x * q_d2.y - q_d2.x * q_s.y) / q_den : 0.0;
    float q_h = abs(q_den) > 1e-9 ? (q_d1.x * q_s.y - q_s.x * q_d1.y) / q_den : 0.0;
    return mat3(q_1.x - q_0.x + q_g * q_1.x, q_1.y - q_0.y + q_g * q_1.y, q_g,
                q_3.x - q_0.x + q_h * q_3.x, q_3.y - q_0.y + q_h * q_3.y, q_h,
                q_0.x, q_0.y, 1.0);
}
mat3 kp_inv(mat3 q_m) { return inverse(q_m); }
vec4 kp_samp(vec2 q_l, mat3 q_hi) {
    vec3 q_u = q_hi * vec3(q_l, 1.0);
    if (abs(q_u.z) < 1e-9) return vec4(0.0);
    vec2 q_t = q_u.xy / q_u.z;
    if (q_u.z < 0.0) return vec4(0.0);
    vec2 q_e = min(q_t, 1.0 - q_t);
    float q_fe = max(feather * 0.002, 1e-4);
    float q_m = clamp(min(q_e.x, q_e.y) / q_fe, 0.0, 1.0);
    if (q_m <= 0.0) return vec4(0.0);
    vec4 q_c = insertLayer_connected ? texture(insertLayer, q_t) : texture(aurea_source, aurea_uv_from_layer(q_t));
    return q_c * q_m;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    vec2 q_l = aurea_layer_uv(uv);
    mat3 q_h = kp_sq2q(aurea_layer_uv(tl), aurea_layer_uv(tr), aurea_layer_uv(br), aurea_layer_uv(bl));
    mat3 q_hi = kp_inv(q_h);
    vec2 q_d = 0.25 / aurea.layer.xy / max(aurea.layer.z, 1e-3);
    vec4 q_c = (kp_samp(q_l + vec2(-q_d.x, -q_d.y), q_hi) + kp_samp(q_l + vec2(q_d.x, -q_d.y), q_hi)
              + kp_samp(q_l + vec2(-q_d.x, q_d.y), q_hi) + kp_samp(q_l + vec2(q_d.x, q_d.y), q_hi)) * 0.25;
    q_c *= opacity * 0.01;
    int q_m = int(mode + 0.5);
    if (q_m == 2) return q_c;
    if (q_m == 1) { float q_cov = q_c.a; return q_c + q_s * (1.0 - q_cov) * (insertLayer_connected ? 1.0 : 0.0); }
    return q_c + q_s * (1.0 - q_c.a);
}
"""


def king_pin():
    p = [LI("insertLayer", "Insert Layer"),
         PT("tl", "Top Left", (0.25, 0.2)), PT("tr", "Top Right", (0.78, 0.25)),
         PT("br", "Bottom Right", (0.75, 0.8)), PT("bl", "Bottom Left", (0.2, 0.75)),
         F("feather", "Edge Feather", 0.5, 0, 100), F("opacity", "Opacity", 100, 0, 100),
         E("mode", "Composite", ["Over Layer", "Replace Inside", "Insert Only"], 0)]
    return fx("king-pin", "GX King Pin Tracker", "Red Giant King Pin Tracker", "Utility",
              "Corner pins another layer (or this layer) onto four points with an exact projective homography, edge "
              "feather and 4x supersampled edges. Points can be keyframed or driven by a tracker.", p, G().final(KP))


# ======================================================================== Lens Distortion Matcher
LD = r"""
vec2 ld_f(vec2 q_p) {   // Brown model in centred, width-normalised coordinates
    vec2 q_q = vec2(q_p.x / max(squeeze, 0.05), q_p.y);
    float q_r2 = dot(q_q, q_q);
    float q_f = 1.0 + k1 * 0.01 * q_r2 + k2 * 0.01 * q_r2 * q_r2;
    return vec2(q_q.x * q_f * max(squeeze, 0.05), q_q.y * q_f);
}
vec2 ld_finv(vec2 q_d) {
    vec2 q_p = q_d;
    for (int q_i = 0; q_i < 8; ++q_i) {
        vec2 q_e = ld_f(q_p) - q_d;
        float q_h = 1e-3;
        vec2 q_jx = (ld_f(q_p + vec2(q_h, 0.0)) - ld_f(q_p)) / q_h; vec2 q_jy = (ld_f(q_p + vec2(0.0, q_h)) - ld_f(q_p)) / q_h;
        float q_det = q_jx.x * q_jy.y - q_jy.x * q_jx.y;
        if (abs(q_det) < 1e-8) break;
        q_p -= vec2(q_jy.y * q_e.x - q_jy.x * q_e.y, -q_jx.y * q_e.x + q_jx.x * q_e.y) / q_det;
    }
    return q_p;
}
vec4 ld_src(vec2 q_l) {
    int q_e = int(edgeMode + 0.5);
    if (q_e == 1) q_l = clamp(q_l, 0.0, 1.0);
    else if (q_e == 2) q_l = 1.0 - abs(1.0 - mod(q_l, 2.0));
    else if (any(lessThan(q_l, vec2(0.0))) || any(greaterThan(q_l, vec2(1.0)))) return vec4(0.0);
    return texture(aurea_source, aurea_uv_from_layer(q_l));
}
vec2 ld_map(vec2 q_l, float q_cs) {
    float q_as = aurea.layer.y / aurea.layer.x;
    vec2 q_c = aurea_layer_uv(center);
    vec2 q_p = vec2(q_l.x - q_c.x, (q_l.y - q_c.y) * q_as) / max(scale * 0.01 * q_cs, 0.01);
    vec2 q_s = int(mode + 0.5) == 0 ? ld_finv(q_p) : ld_f(q_p);
    return vec2(q_s.x + q_c.x, q_s.y / q_as + q_c.y);
}
vec4 aurea_main(vec2 uv) {
    vec2 q_l = aurea_layer_uv(uv);
    float q_ca = chroma * 0.0005;
    if (abs(q_ca) < 1e-6) return ld_src(ld_map(q_l, 1.0));
    vec4 q_r = ld_src(ld_map(q_l, 1.0 + q_ca)); vec4 q_g = ld_src(ld_map(q_l, 1.0)); vec4 q_b = ld_src(ld_map(q_l, 1.0 - q_ca));
    return vec4(q_r.r, q_g.g, q_b.b, (q_r.a + q_g.a + q_b.a) / 3.0);
}
"""


def lens_dist():
    p = [E("mode", "Mode", ["Distort (add lens)", "Undistort (remove lens)"], 0),
         F("k1", "Radial Distortion (k1)", -10, -100, 100), F("k2", "Higher Order (k2)", 0, -100, 100),
         F("squeeze", "Anamorphic Squeeze", 1, 0.5, 2.5), PT("center", "Optical Center"),
         F("scale", "Scale", 100, 10, 400), F("chroma", "Lateral Chromatic Aberration", 0, -100, 100),
         E("edgeMode", "Edges", ["Transparent", "Clamp", "Mirror"], 0)]
    presets = [{"id": "barrel", "name": "Wide Barrel", "set": {"k1": -25}},
               {"id": "pin", "name": "Telephoto Pincushion", "set": {"k1": 12}},
               {"id": "mustache", "name": "Mustache", "set": {"k1": -20, "k2": 18}},
               {"id": "anam", "name": "Anamorphic Lens", "set": {"k1": -15, "squeeze": 1.33, "chroma": 20}},
               {"id": "action", "name": "Action Cam Removal", "set": {"mode": 1, "k1": -35, "k2": 8, "scale": 92}}]
    return fx("lens-distortion-matcher", "GX Lens Distortion Matcher", "Red Giant Lens Distortion Matcher", "Distort",
              "Adds or removes lens distortion with a two-term Brown radial model (Newton-inverted for undistortion), "
              "anamorphic squeeze, optical centre, scale, lateral chromatic aberration and edge handling.",
              p, G().final(LD), presets=presets)


EFFECTS = [supercomp(), primatte(), optical_glow(), chroma_disp(), light_factory(), shadow(), reflection(),
           spot_clone(), king_pin(), lens_dist()]
