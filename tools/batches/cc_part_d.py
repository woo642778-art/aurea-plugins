#!/usr/bin/env python3
"""CC rebuild part D: Glass Wipe, Grid Wipe, Image Wipe, Jaws, Light Wipe,
Line Sweep, Radial ScaleWipe, Scale Wipe, Star Burst, Threads, Twister,
WarpoMatic. Original controls first (names/order/ranges from the existing
manifests cross-checked with Adobe Help transition docs), Completion
defaulted mid-transition so the effect is visible immediately, then
extensions; common finish appended by plug(). Transitions reveal
transparency unless an optional reveal/backside layer is connected.
Research: docs/research/cc_part_d.md. Own maths throughout."""
from claude_cycore_common import plug, preset, F, I, B, E, C, P, A  # noqa: F401

QUALITY = ["Fast (16 taps)", "Medium (32 taps)", "High (48 taps)",
           "Ultra (64 taps)"]
PROP8 = ["Red", "Green", "Blue", "Alpha", "Luminance", "Lightness",
         "Hue", "Saturation"]


def LAYER(i, label):
    return {"id": i, "type": "layerImage", "label": label}


def std(soft=2.0, glow=0.0, glow_color="#FFFFFF"):
    """Transition finishing extensions shared by every effect here."""
    return [
        F("opacity", "Opacity (%)", 100, 0, 100),
        F("edgeSoftness", "Edge Softness (px)", soft, 0, 60),
        F("edgeGlow", "Edge Glow (%)", glow, 0, 300),
        C("edgeGlowColor", "Edge Glow Color", glow_color),
        F("edgeWidth", "Edge Width (px)", 24, 1, 300),
        F("noiseBreakup", "Noise Breakup (%)", 0, 0, 100),
        F("noiseScale", "Noise Scale", 8, 0.5, 80),
        F("animSpeed", "Auto Animate (%/s)", 0, -50, 50),
        E("quality", "Quality", QUALITY, 1),
        E("viewMode", "View", ["Result", "Matte", "Edge"], 0),
        I("seed", "Random Seed", 1, 0, 9999),
    ]


# Shared GLSL: uses only the std() ids above.
TR = r"""
float tr_comp(float q_c) {
    return clamp(q_c * 0.01 + animSpeed * 0.01 * aurea.time.x, 0.0, 1.0);
}
float tr_soft() {
    float q_q = mix(1.6, 0.65, quality / 3.0);
    return max(edgeSoftness, 0.05) * q_q
         / max(min(aurea.region.z, aurea.region.w), 1.0);
}
float tr_noise(vec2 q_uv) {
    return fx_fbm(q_uv * noiseScale + vec2(seed * 0.371, seed * 0.113), 3)
           - 0.5;
}
float tr_field(vec2 q_uv, float q_f) {
    return q_f + tr_noise(q_uv) * noiseBreakup * 0.01;
}
float tr_band(float q_field, float q_thresh) {
    float q_w = max(edgeWidth, 1.0)
              / max(min(aurea.region.z, aurea.region.w), 1.0);
    return clamp(1.0 - abs(q_field - q_thresh) / q_w, 0.0, 1.0);
}
vec2 tr_asp() {
    return vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
}
vec4 tr_finish(vec4 q_c, float q_edge) {
    float q_glow = edgeGlow * 0.01 * pow(clamp(q_edge, 0.0, 1.0), 1.6);
    vec3 q_gc = fx_lin(edgeGlowColor.rgb);
    q_c.rgb += q_gc * q_glow;
    q_c.a = max(q_c.a, clamp(q_glow, 0.0, 1.0));
    q_c *= opacity * 0.01;
    if (viewMode > 1.5) return vec4(q_gc * q_edge, 1.0);
    if (viewMode > 0.5) return vec4(vec3(clamp(q_c.a, 0.0, 1.0)), 1.0);
    return q_c;
}
float tr_property(vec4 q_premul, float q_mode) {
    vec4 q_c = fx_straight(q_premul);
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 0) return q_c.r;
    if (q_m == 1) return q_c.g;
    if (q_m == 2) return q_c.b;
    if (q_m == 3) return q_c.a;
    if (q_m == 4) return fx_luma(q_c.rgb);
    vec3 q_hsv = fx_rgb2hsv(clamp(q_c.rgb, vec3(0.0), vec3(1.0)));
    if (q_m == 5) return (max(max(q_c.r, q_c.g), q_c.b)
                        + min(min(q_c.r, q_c.g), q_c.b)) * 0.5;
    if (q_m == 6) return q_hsv.x;
    return q_hsv.y;
}
"""

# Blurred property-map pass (fxa): vec4(property, alpha, luma, 1).
# MAPID / PROP / RADIUS substituted per plugin.
MAP_PASS = r"""
vec4 ob_map(vec2 q_uv) {
    if (MAPID_connected) return textureLod(MAPID, q_uv, 0.0);
    return fx_src(q_uv);
}
vec4 aurea_main(vec2 uv) {
    float q_r = max(RADIUS, 0.0);
    int q_taps = ob_taps(quality);
    vec4 q_sum = vec4(0.0); float q_wsum = 0.0;
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5) / float(q_taps);
        float q_a = float(q_i) * 2.39996323 + seed * 0.01;
        float q_w = exp(-2.4 * q_t);
        vec2 q_o = fx_uv(vec2(cos(q_a), sin(q_a)) * q_r * sqrt(q_t));
        vec4 q_s = ob_map(uv + q_o);
        q_sum += vec4(PROP_S, q_s.a, fx_luma(q_s.rgb), 1.0) * q_w;
        q_wsum += q_w;
    }
    vec4 q_c = ob_map(uv);
    vec4 q_blur = q_sum / max(q_wsum, 1e-5);
    float q_m = clamp(q_r / 8.0, 0.0, 1.0);
    return vec4(mix(PROP_C, q_blur.x, q_m), mix(q_c.a, q_blur.y, q_m),
                mix(fx_luma(q_c.rgb), q_blur.z, q_m), 1.0);
}
"""


def map_pass(map_id, prop_expr, radius_expr):
    body = TR + MAP_PASS
    body = body.replace("MAPID", map_id).replace("RADIUS", radius_expr)
    body = body.replace("PROP_S", prop_expr)
    body = body.replace("PROP_C", prop_expr.replace("q_s", "q_c"))
    return (0.5, body)


# ---------------------------------------------------------------- Glass Wipe
GLASS = plug(
    "glass-wipe", "CC Glass Wipe", "CC Transition",
    "Wipes the layer away through a melting glass edge driven by a "
    "gradient layer, refracting the image along the moving boundary.",
    [
        F("completion", "Completion (%)", 45, 0, 100),
        LAYER("layerToReveal", "Layer to Reveal"),
        LAYER("gradientLayer", "Gradient Layer"),
        F("softness", "Softness", 20, 0, 100),
        F("displacementAmount", "Displacement Amount", 10, 0, 100),
        # extensions
        E("gradientProperty", "Gradient Property", PROP8, 4),
        B("invertGradient", "Invert Gradient"),
        F("gradientContrast", "Gradient Contrast (%)", 100, 10, 400),
        F("gradientOffset", "Gradient Offset (%)", 0, -100, 100),
        F("mapBlur", "Gradient Blur (px)", 12, 0, 200),
        F("refractionAmt", "Refraction (%)", 60, 0, 300),
        F("chromaAmt", "Chromatic Aberration (px)", 3, 0, 60),
        C("glassTint", "Glass Tint", "#BFE8FF"),
        F("glassTintAmt", "Glass Tint Amount (%)", 25, 0, 100),
        F("specularAmt", "Specular (%)", 70, 0, 300),
        A("lightAngle", "Light Angle", -45),
        F("bevelWidth", "Bevel Width (px)", 30, 1, 300),
        F("meltAmt", "Melt Amount (px)", 18, 0, 200),
        A("meltDirection", "Melt Direction", 180),
        F("swirlAmt", "Swirl Amount (%)", 0, -200, 200),
        P("swirlCenter", "Swirl Center", [0.5, 0.5]),
        F("revealOpacity", "Reveal Opacity (%)", 100, 0, 100),
        F("edgeDistortion", "Edge Distortion (%)", 40, 0, 200),
        C("highlightColor", "Highlight Color", "#FFFFFF"),
    ] + std(soft=3.0),
    [
        preset("Default"),
        preset("Early Melt", completion=18),
        preset("Half Melted", completion=50, displacementAmount=22),
        preset("Nearly Gone", completion=82, softness=35),
        preset("Crisp Glass", completion=45, softness=4, mapBlur=3,
               displacementAmount=16, specularAmt=130),
        preset("Liquid Sheet", completion=55, softness=55, mapBlur=40,
               meltAmt=70, displacementAmount=30),
        preset("Prism Edge", completion=48, chromaAmt=18,
               refractionAmt=160, glassTintAmt=45),
        preset("Frosted", completion=40, mapBlur=70, softness=60,
               specularAmt=25, glassTint="#E8F4FF", glassTintAmt=55),
        preset("Dark First", completion=45, invertGradient=True),
        preset("Hue Melt", completion=50, gradientProperty=6, softness=30),
        preset("Swirling Glass", completion=50, swirlAmt=90,
               displacementAmount=24),
        preset("Amber Glass", completion=46, glassTint="#FFC37A",
               glassTintAmt=60, highlightColor="#FFE9C4"),
        preset("Shattered Edge", completion=52, noiseBreakup=45,
               noiseScale=22, edgeDistortion=120, seed=7),
        preset("Glowing Rim", completion=58, edgeGlow=90,
               edgeGlowColor="#9FD8FF", specularAmt=160),
    ],
    [map_pass("gradientLayer", "tr_property(q_s, gradientProperty)",
              "mapBlur + softness * 0.35"),
     (1.0, TR + r"""
vec4 aurea_main(vec2 uv) {
    float q_h = textureLod(fxa, uv, 0.0).x;
    float q_f = (q_h - 0.5) * gradientContrast * 0.01 + 0.5
              + gradientOffset * 0.01;
    if (invertGradient > 0.5) q_f = 1.0 - q_f;
    q_f = tr_field(uv, q_f);
    float q_th = tr_comp(completion);
    float q_soft = tr_soft() + softness * 0.0016;
    float q_keep = smoothstep(q_th - q_soft, q_th + q_soft, q_f);
    float q_edge = tr_band(q_f, q_th);
    float q_bev = clamp(1.0 - abs(q_f - q_th)
                        / max(bevelWidth / max(aurea.region.w, 1.0), 0.001),
                        0.0, 1.0);
    vec2 q_e = fx_uv(vec2(3.0));
    vec2 q_grad = vec2(textureLod(fxa, uv + vec2(q_e.x, 0.0), 0.0).x
                     - textureLod(fxa, uv - vec2(q_e.x, 0.0), 0.0).x,
                       textureLod(fxa, uv + vec2(0.0, q_e.y), 0.0).x
                     - textureLod(fxa, uv - vec2(0.0, q_e.y), 0.0).x);
    float q_env = sin(3.14159265 * clamp(q_keep, 0.0, 1.0));
    vec2 q_disp = q_grad * displacementAmount * 0.02 * q_env
                * (1.0 + edgeDistortion * 0.01 * q_edge);
    q_disp += fx_uv(fx_dir(meltDirection) * meltAmt * q_env * q_edge);
    vec2 q_sp = (uv - swirlCenter) * tr_asp();
    float q_sw = swirlAmt * 0.01 * q_env * exp(-dot(q_sp, q_sp) * 2.5);
    vec2 q_suv = swirlCenter + fx_rot(uv - swirlCenter, q_sw);
    vec2 q_ca = fx_uv(vec2(chromaAmt)) * q_edge * q_env;
    vec4 q_src;
    q_src.r = fx_src(q_suv + q_disp + q_ca).r;
    q_src.ga = fx_src(q_suv + q_disp).ga;
    q_src.b = fx_src(q_suv + q_disp - q_ca).b;
    vec4 q_rev = vec4(0.0);
    if (layerToReveal_connected) {
        q_rev = textureLod(layerToReveal,
                           q_suv - q_disp * refractionAmt * 0.01, 0.0)
              * revealOpacity * 0.01;
    }
    vec4 q_col = mix(q_rev, q_src, q_keep);
    vec3 q_n = normalize(vec3(-q_grad * 6.0 * q_bev, 1.0));
    vec3 q_l = normalize(vec3(fx_dir(lightAngle) * 0.7, 0.7));
    float q_spec = pow(max(dot(q_n, q_l), 0.0), 24.0)
                 * specularAmt * 0.01 * q_bev;
    q_col.rgb += fx_lin(highlightColor.rgb) * q_spec
               * max(q_col.a, q_edge * 0.6);
    q_col.rgb = mix(q_col.rgb,
                    fx_lin(glassTint.rgb) * max(q_col.a, q_edge),
                    glassTintAmt * 0.01 * q_edge * 0.7);
    q_col.a = max(q_col.a, q_edge * glassTintAmt * 0.004);
    return tr_finish(q_col, q_edge);
}
""")],
    96)

# ----------------------------------------------------------------- Grid Wipe
GRID = plug(
    "grid-wipe", "CC Grid Wipe", "CC Transition",
    "Wipes the layer away through a rotatable grid of tiles that open "
    "as doors, radial holes or rectangles, staggered across the frame.",
    [
        F("completion", "Completion (%)", 45, 0, 100),
        P("center", "Center", [0.5, 0.5]),
        A("rotation", "Rotation", 0),
        F("border", "Border", 1, 0, 100),
        F("tiles", "Tiles", 10, 1, 100),
        E("shape", "Shape", ["Doors", "Radial", "Rectangle"], 1),
        B("reverseTransition", "Reverse Transition"),
        # extensions
        F("tileAspect", "Tile Aspect (%)", 100, 10, 400),
        F("staggerAmt", "Stagger (%)", 55, 0, 100),
        E("staggerMode", "Stagger Mode",
          ["From Center", "Left to Right", "Diagonal", "Random"], 0),
        F("tileZoom", "Tile Zoom (%)", 0, -90, 300),
        F("tileSpin", "Tile Spin (deg)", 0, -360, 360),
        C("gapColor", "Gap Color", "#000000"),
        F("gapOpacity", "Gap Opacity (%)", 0, 0, 100),
        F("cornerRadius", "Corner Radius (%)", 0, 0, 100),
        F("tileRandomOffset", "Tile Random Offset (px)", 0, 0, 120),
        F("tileFade", "Tile Fade (%)", 0, 0, 100),
        F("centerFalloff", "Center Falloff (%)", 100, 10, 400),
        F("doorsBias", "Doors Bias (%)", 50, 0, 100),
        F("holeScale", "Hole Scale (%)", 100, 10, 300),
        B("alternateSpin", "Alternate Spin"),
        F("tileChroma", "Tile Chroma (px)", 0, 0, 40),
        F("borderGlow", "Border Glow (%)", 0, 0, 200),
    ] + std(soft=1.5),
    [
        preset("Default"),
        preset("Opening", completion=20),
        preset("Mostly Open", completion=75),
        preset("Doors", completion=45, shape=0, tiles=8),
        preset("Fine Rectangles", completion=50, shape=2, tiles=36),
        preset("Diamond Grid", completion=48, rotation=45, tiles=12),
        preset("Outside In", completion=45, reverseTransition=True),
        preset("Random Tiles", completion=50, staggerMode=3, tiles=14,
               seed=12),
        preset("Spinning Tiles", completion=55, tileSpin=120,
               alternateSpin=True, tileZoom=40),
        preset("Zooming Holes", completion=50, tileZoom=160, shape=1),
        preset("Wide Tiles", completion=45, tileAspect=220, tiles=7,
               shape=2),
        preset("Rounded Tiles", completion=48, cornerRadius=70, tiles=9,
               shape=2, gapOpacity=35, gapColor="#101820"),
        preset("Scattered", completion=52, tileRandomOffset=45,
               tileFade=40, seed=4),
        preset("Neon Borders", completion=46, border=6, borderGlow=120,
               edgeGlow=50, edgeGlowColor="#66E0FF"),
    ],
    [(1.0, TR + r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_p = fx_rot((uv - center) * tr_asp(), -rotation);
    float q_n = max(tiles, 1.0);
    vec2 q_g = q_p * vec2(q_n, q_n * 100.0 / max(tileAspect, 1.0)) + 0.5
             * vec2(q_n, q_n * 100.0 / max(tileAspect, 1.0));
    vec2 q_id = floor(q_g);
    vec2 q_l = fract(q_g) - 0.5;
    float q_hash = fx_hash(q_id + vec2(seed * 0.77, seed * 0.31));
    float q_delay;
    int q_sm = int(floor(staggerMode + 0.5));
    if (q_sm == 1) q_delay = clamp(q_p.x + 0.5, 0.0, 1.0);
    else if (q_sm == 2) q_delay = clamp((q_p.x + q_p.y) * 0.5 + 0.5, 0.0, 1.0);
    else if (q_sm == 3) q_delay = q_hash;
    else q_delay = clamp(length(q_p) * 1.4142
                         * centerFalloff * 0.01, 0.0, 1.0);
    if (reverseTransition > 0.5) q_delay = 1.0 - q_delay;
    float q_st = staggerAmt * 0.01;
    float q_comp = tr_comp(completion);
    float q_lc = clamp((q_comp * (1.0 + q_st) - q_delay * q_st)
                       / max(1.0 - q_st * 0.35, 0.05), 0.0, 1.0);
    q_lc = clamp(q_lc + tr_noise(uv) * noiseBreakup * 0.01, 0.0, 1.0);
    float q_tile_px = aurea.region.w / q_n;
    float q_bord = clamp(border / max(q_tile_px, 1.0), 0.0, 0.45);
    vec2 q_al = abs(q_l);
    float q_hole = q_lc * holeScale * 0.01;
    float q_d;
    int q_sh = int(floor(shape + 0.5));
    if (q_sh == 0) {
        float q_bias = (doorsBias - 50.0) * 0.01;
        q_d = abs(q_l.x - q_bias * q_hole) - q_hole * 0.5;
    } else if (q_sh == 1) {
        q_d = length(q_l * vec2(1.0, max(tileAspect, 1.0) * 0.01))
            - q_hole * 0.72;
    } else {
        vec2 q_h = vec2(q_hole * 0.5);
        vec2 q_q = q_al - q_h + cornerRadius * 0.005 * q_hole;
        q_d = length(max(q_q, vec2(0.0)))
            + min(max(q_q.x, q_q.y), 0.0) - cornerRadius * 0.005 * q_hole;
    }
    float q_aa = max(tr_soft() * q_n, 0.004);
    float q_keep = smoothstep(-q_aa, q_aa, q_d);
    float q_gap = smoothstep(0.5 - q_bord - q_aa, 0.5 - q_bord + q_aa,
                             max(q_al.x, q_al.y));
    q_keep *= 1.0 - q_gap;
    float q_edge = clamp(1.0 - abs(q_d)
                         / max(edgeWidth / max(q_tile_px, 1.0), 0.01),
                         0.0, 1.0) * step(0.001, q_lc) * step(q_lc, 0.999);
    float q_spin = radians(tileSpin) * q_lc;
    if (alternateSpin > 0.5 && mod(q_id.x + q_id.y, 2.0) > 0.5)
        q_spin = -q_spin;
    vec2 q_off = (fx_hash2(q_id + seed) - 0.5) * tileRandomOffset * q_lc;
    vec2 q_cell_c = center + fx_rot((q_id + 0.5)
                    / vec2(q_n, q_n * 100.0 / max(tileAspect, 1.0)) - 0.5,
                    rotation) / tr_asp();
    vec2 q_suv = q_cell_c + fx_rot(uv - q_cell_c, q_spin)
               / max(1.0 + tileZoom * 0.01 * q_lc, 0.05)
               + fx_uv(q_off);
    vec2 q_ca = fx_uv(vec2(tileChroma, 0.0)) * q_lc;
    vec4 q_src;
    q_src.r = fx_src(q_suv + q_ca).r;
    q_src.ga = fx_src(q_suv).ga;
    q_src.b = fx_src(q_suv - q_ca).b;
    q_src *= q_keep * (1.0 - tileFade * 0.01 * q_lc);
    vec4 q_gapc = vec4(fx_lin(gapColor.rgb), 1.0) * gapOpacity * 0.01;
    vec4 q_col = q_src + q_gapc * (1.0 - q_src.a);
    q_col.rgb += fx_lin(edgeGlowColor.rgb) * borderGlow * 0.01 * q_gap
               * step(0.001, border);
    q_col.a = max(q_col.a, borderGlow * 0.01 * q_gap * 0.5);
    return tr_finish(q_col, q_edge);
}
""")],
    64)

# ---------------------------------------------------------------- Image Wipe
IMAGE = plug(
    "image-wipe", "CC Image Wipe", "CC Transition",
    "Wipes the layer away in the order of a gradient layer property "
    "such as luminance or hue, with a softened, blurred edge.",
    [
        F("completion", "Completion (%)", 45, 0, 100),
        F("borderSoftness", "Border Softness", 20, 0, 100),
        B("autoSoftness", "Auto Softness"),
        LAYER("gradientLayer", "Gradient Layer"),
        E("property", "Property", PROP8, 4),
        F("blur", "Blur", 0, 0, 100),
        B("inverseGradient", "Inverse Gradient"),
        # extensions
        LAYER("layerToReveal", "Layer to Reveal"),
        F("gradientContrast", "Gradient Contrast (%)", 100, 10, 400),
        F("gradientOffset", "Gradient Offset (%)", 0, -100, 100),
        F("gradientGamma", "Gradient Gamma", 1.0, 0.2, 3.0),
        E("softnessCurve", "Softness Curve",
          ["Linear", "Smooth", "Sharp"], 1),
        C("edgeColor", "Edge Color", "#FFFFFF"),
        F("edgeColorAmt", "Edge Color Amount (%)", 0, 0, 100),
        F("displacementAmt", "Edge Displacement (px)", 0, 0, 200),
        A("displacementAngle", "Displacement Angle", 90),
        F("chromaAmt", "Chromatic Aberration (px)", 0, 0, 60),
        I("posterizeSteps", "Posterize Steps", 0, 0, 32),
        F("mapScale", "Map Scale (%)", 100, 10, 400),
        P("mapOffset", "Map Offset", [0.5, 0.5]),
        A("mapRotation", "Map Rotation", 0),
        F("revealOpacity", "Reveal Opacity (%)", 100, 0, 100),
        F("edgeDarken", "Edge Darken (%)", 0, 0, 100),
    ] + std(soft=2.0),
    [
        preset("Default"),
        preset("Starting", completion=15),
        preset("Almost Done", completion=85),
        preset("Soft Luma Dissolve", completion=50, borderSoftness=65,
               blur=25),
        preset("Hard Edge", completion=45, borderSoftness=2,
               softnessCurve=2),
        preset("Hue Wipe", completion=50, property=6, borderSoftness=30),
        preset("Saturation Wipe", completion=48, property=7, blur=15),
        preset("Inverted", completion=45, inverseGradient=True),
        preset("Auto Feather", completion=55, autoSoftness=True,
               borderSoftness=45),
        preset("Posterized Steps", completion=50, posterizeSteps=6,
               borderSoftness=8),
        preset("Glowing Contour", completion=46, edgeColorAmt=70,
               edgeColor="#7AD4FF", edgeGlow=60, edgeGlowColor="#7AD4FF"),
        preset("Displaced Edge", completion=52, displacementAmt=55,
               chromaAmt=10, blur=20),
        preset("Zoomed Map", completion=45, mapScale=220, mapRotation=25),
        preset("Burnt Edge", completion=58, edgeDarken=65,
               edgeColorAmt=35, edgeColor="#2A1408"),
    ],
    [map_pass("gradientLayer", "tr_property(q_s, property)",
              "blur * 1.2"),
     (1.0, TR + r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_muv = mapOffset + fx_rot(uv - mapOffset, -mapRotation)
               * (100.0 / max(mapScale, 1.0));
    float q_h = textureLod(fxa, q_muv, 0.0).x;
    float q_f = pow(clamp(q_h, 0.0, 1.0), gradientGamma);
    q_f = (q_f - 0.5) * gradientContrast * 0.01 + 0.5
        + gradientOffset * 0.01;
    if (posterizeSteps > 0.5) {
        float q_st = max(posterizeSteps, 1.0);
        q_f = floor(clamp(q_f, 0.0, 1.0) * q_st) / q_st;
    }
    if (inverseGradient > 0.5) q_f = 1.0 - q_f;
    q_f = tr_field(uv, q_f);
    float q_th = tr_comp(completion);
    float q_soft = tr_soft() + borderSoftness * 0.0022;
    if (autoSoftness > 0.5)
        q_soft *= 0.25 + sin(3.14159265 * q_th) * 1.5;
    float q_t = clamp((q_f - (q_th - q_soft)) / max(2.0 * q_soft, 1e-4),
                      0.0, 1.0);
    int q_cv = int(floor(softnessCurve + 0.5));
    float q_keep = q_t;
    if (q_cv == 1) q_keep = q_t * q_t * (3.0 - 2.0 * q_t);
    else if (q_cv == 2) q_keep = pow(q_t, 2.4);
    float q_edge = tr_band(q_f, q_th);
    vec2 q_disp = fx_uv(fx_dir(displacementAngle) * displacementAmt)
                * q_edge * sin(3.14159265 * q_keep);
    vec2 q_ca = fx_uv(vec2(chromaAmt, 0.0)) * q_edge;
    vec4 q_src;
    q_src.r = fx_src(uv + q_disp + q_ca).r;
    q_src.ga = fx_src(uv + q_disp).ga;
    q_src.b = fx_src(uv + q_disp - q_ca).b;
    vec4 q_rev = vec4(0.0);
    if (layerToReveal_connected)
        q_rev = textureLod(layerToReveal, uv - q_disp, 0.0)
              * revealOpacity * 0.01;
    vec4 q_col = mix(q_rev, q_src, q_keep);
    q_col.rgb *= 1.0 - edgeDarken * 0.01 * q_edge;
    q_col.rgb = mix(q_col.rgb, fx_lin(edgeColor.rgb)
                    * max(q_col.a, q_edge), edgeColorAmt * 0.01 * q_edge);
    q_col.a = max(q_col.a, q_edge * edgeColorAmt * 0.005);
    return tr_finish(q_col, q_edge);
}
""")],
    64)

# ---------------------------------------------------------------------- Jaws
JAWS = plug(
    "jaws", "CC Jaws", "CC Transition",
    "Splits the layer into two toothed jaws that open apart along a "
    "line, with spike, robo, block or wave teeth.",
    [
        F("completion", "Completion (%)", 40, 0, 100),
        P("center", "Center", [0.5, 0.5]),
        A("direction", "Direction", 0),
        F("height", "Height", 40, 0, 100),
        F("width", "Width", 20, 0.5, 100),
        E("shape", "Shape", ["Spikes", "Robo Jaw", "Block", "Waves"], 0),
        # extensions
        F("toothSharpness", "Tooth Sharpness (%)", 50, 0, 100),
        F("toothRandom", "Tooth Randomness (%)", 0, 0, 100),
        C("gapColor", "Gap Color", "#000000"),
        F("gapOpacity", "Gap Opacity (%)", 0, 0, 100),
        F("jawShadow", "Jaw Shadow (%)", 35, 0, 100),
        F("asymmetry", "Asymmetry (%)", 50, 0, 100),
        F("biteCurve", "Bite Curve (%)", 0, -100, 100),
        F("teethPhase", "Teeth Phase (%)", 0, 0, 100),
        F("secondRowAmt", "Second Row (%)", 0, 0, 100),
        F("motionStretch", "Motion Stretch (px)", 0, 0, 200),
        F("edgeHighlight", "Edge Highlight (%)", 20, 0, 200),
        C("highlightColor", "Highlight Color", "#FFFFFF"),
        F("jawPush", "Jaw Push (px)", 0, 0, 200),
        F("toothChroma", "Tooth Chroma (px)", 0, 0, 40),
        B("interlock", "Interlock Teeth", True),
        F("shadowWidth", "Shadow Width (px)", 36, 1, 300),
    ] + std(soft=1.5),
    [
        preset("Default"),
        preset("First Bite", completion=18),
        preset("Wide Open", completion=75),
        preset("Shark Bite", completion=45, shape=0, height=75, width=11),
        preset("Blast Door", completion=40, shape=1, height=32, width=34),
        preset("Block Teeth", completion=48, shape=2, height=45, width=26),
        preset("Wave Mouth", completion=42, shape=3, height=55, width=30),
        preset("Diagonal Jaws", completion=45, direction=45),
        preset("Vertical Jaws", completion=45, direction=90),
        preset("Ragged Teeth", completion=50, toothRandom=70, seed=9),
        preset("Double Row", completion=52, secondRowAmt=80, height=50),
        preset("Dark Maw", completion=55, gapOpacity=85,
               gapColor="#05070C", jawShadow=70),
        preset("Stretching Bite", completion=48, motionStretch=90,
               jawPush=40),
        preset("Chrome Teeth", completion=44, edgeHighlight=150,
               highlightColor="#CFE8FF", edgeGlow=45,
               edgeGlowColor="#9FD0FF"),
    ],
    [(1.0, TR + r"""
float ob_tooth(float q_u, float q_shape, float q_sharp) {
    float q_f = fract(q_u);
    float q_tri = 1.0 - abs(q_f * 2.0 - 1.0);
    int q_sh = int(floor(q_shape + 0.5));
    if (q_sh == 1)
        return smoothstep(0.08, 0.08 + mix(0.4, 0.05, q_sharp), q_tri);
    if (q_sh == 2) return step(0.5, q_tri);
    if (q_sh == 3) return 0.5 + 0.5 * sin(q_u * 6.2831853 - 1.5707963);
    return pow(q_tri, mix(0.55, 2.2, q_sharp));
}
vec4 aurea_main(vec2 uv) {
    vec2 q_p = (uv - center) * tr_asp();
    vec2 q_axis = fx_dir(direction);
    vec2 q_sep = vec2(-q_axis.y, q_axis.x);
    float q_t = dot(q_p, q_axis);
    float q_s = dot(q_p, q_sep);
    float q_comp = tr_comp(completion);
    float q_h = height / max(aurea.region.w, 1.0) * 2.2;
    float q_w = max(width, 0.5) / max(aurea.region.w, 1.0);
    float q_u = q_t / max(q_w, 0.004) + teethPhase * 0.01;
    float q_rnd = fx_hash(vec2(floor(q_u), seed * 0.91));
    float q_prof = ob_tooth(q_u, shape, toothSharpness * 0.01);
    q_prof *= 1.0 - toothRandom * 0.01 * (q_rnd - 0.5);
    float q_prof2 = ob_tooth(q_u * 2.0 + 0.37, shape,
                             toothSharpness * 0.01);
    q_prof = mix(q_prof, max(q_prof, q_prof2 * 0.65),
                 secondRowAmt * 0.01);
    float q_side = q_s >= 0.0 ? 1.0 : -1.0;
    float q_prof_side = q_prof;
    if (interlock > 0.5 && q_side < 0.0)
        q_prof_side = ob_tooth(q_u + 0.5, shape, toothSharpness * 0.01);
    float q_gap = q_comp * 0.85;
    float q_asym = mix(0.25, 1.75, asymmetry * 0.01);
    float q_bound = q_gap * (q_side > 0.0 ? q_asym : 2.0 - q_asym)
                  - q_prof_side * q_h * (1.0 - q_comp * 0.55)
                  + biteCurve * 0.01 * q_t * q_t * 1.4;
    q_bound += tr_noise(uv) * noiseBreakup * 0.01;
    float q_dist = abs(q_s) - q_bound;
    float q_soft = tr_soft();
    float q_keep = smoothstep(-q_soft, q_soft, q_dist);
    float q_edge = clamp(1.0 - abs(q_dist)
                         / max(edgeWidth / max(aurea.region.w, 1.0), 0.001),
                         0.0, 1.0) * step(0.005, q_comp);
    vec2 q_push = fx_uv(q_sep * q_side
                        * (jawPush + motionStretch * q_edge)
                        * q_comp) / tr_asp();
    vec2 q_ca = fx_uv(vec2(toothChroma, 0.0)) * q_edge;
    vec4 q_src;
    q_src.r = fx_src(uv + q_push + q_ca).r;
    q_src.ga = fx_src(uv + q_push).ga;
    q_src.b = fx_src(uv + q_push - q_ca).b;
    float q_shad = exp(-max(q_dist, 0.0)
                       / max(shadowWidth / max(aurea.region.w, 1.0), 0.001));
    q_src.rgb *= 1.0 - jawShadow * 0.01 * q_shad * q_comp;
    vec4 q_col = q_src * q_keep;
    vec4 q_gapc = vec4(fx_lin(gapColor.rgb), 1.0) * gapOpacity * 0.01;
    q_col += q_gapc * (1.0 - q_col.a);
    q_col.rgb += fx_lin(highlightColor.rgb) * edgeHighlight * 0.01
               * q_edge * max(q_col.a, 0.35);
    q_col.a = max(q_col.a, q_edge * edgeHighlight * 0.003);
    return tr_finish(q_col, q_edge);
}
""")],
    160)

# ---------------------------------------------------------------- Light Wipe
LIGHT = plug(
    "light-wipe", "CC Light Wipe", "CC Transition",
    "Wipes the layer away from the center behind a burning edge of "
    "light in door, round or square shapes.",
    [
        F("completion", "Completion (%)", 45, 0, 100),
        P("center", "Center", [0.5, 0.5]),
        F("intensity", "Intensity", 100, 0, 400),
        E("shape", "Shape", ["Doors", "Round", "Square"], 1),
        A("direction", "Direction", 0),
        B("colorFromSource", "Color from Source"),
        C("lightColor", "Color", "#FFFFFF"),
        B("reverseTransition", "Reverse Transition"),
        # extensions
        F("glowRadius", "Glow Radius (px)", 90, 1, 600),
        F("glowFalloff", "Glow Falloff", 1.6, 0.3, 6.0),
        F("coreWidth", "Core Width (px)", 10, 0.5, 200),
        F("rayAmt", "Rays (%)", 25, 0, 200),
        I("rayCount", "Ray Count", 24, 2, 128),
        F("raySharpness", "Ray Sharpness", 3.0, 0.5, 12.0),
        F("flickerAmt", "Flicker (%)", 0, 0, 100),
        F("flickerSpeed", "Flicker Speed (Hz)", 6, 0, 30),
        F("burnAmt", "Burn Edge (%)", 20, 0, 100),
        F("aspectRatio", "Aspect Ratio (%)", 100, 10, 400),
        F("centerGlow", "Center Glow (%)", 30, 0, 300),
        F("sparkleAmt", "Sparkles (%)", 0, 0, 200),
        F("sparkleScale", "Sparkle Scale", 60, 4, 300),
        F("hueShiftEdge", "Edge Hue Shift (deg)", 0, -180, 180),
        F("trailAmt", "Light Trail (%)", 35, 0, 200),
    ] + std(soft=2.0, glow=25),
    [
        preset("Default"),
        preset("Ignition", completion=16, intensity=160),
        preset("Almost Burned", completion=82, intensity=130),
        preset("Flash Doors", completion=45, shape=0, intensity=220),
        preset("Square Burn", completion=48, shape=2, direction=20),
        preset("Source Glow", completion=45, colorFromSource=True,
               intensity=170),
        preset("Golden Burn", completion=50, lightColor="#FFB84D",
               edgeGlowColor="#FF9A2E", burnAmt=55),
        preset("Blue Plasma", completion=46, lightColor="#7AD4FF",
               edgeGlowColor="#4DA8FF", rayAmt=80, rayCount=40),
        preset("Outside In", completion=45, reverseTransition=True),
        preset("Flickering Torch", completion=52, flickerAmt=55,
               lightColor="#FFC37A"),
        preset("Star Rays", completion=44, rayAmt=140, rayCount=12,
               raySharpness=6),
        preset("Sparkling Edge", completion=55, sparkleAmt=130,
               seed=5),
        preset("Wide Halo", completion=40, glowRadius=260, coreWidth=22,
               intensity=80),
        preset("Laser Core", completion=58, coreWidth=3, glowRadius=36,
               intensity=260, trailAmt=10),
    ],
    [(1.0, TR + r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_p = fx_rot((uv - center) * tr_asp(), -direction);
    q_p.x *= 100.0 / max(aspectRatio, 1.0);
    float q_d;
    int q_sh = int(floor(shape + 0.5));
    if (q_sh == 0) q_d = abs(q_p.x);
    else if (q_sh == 2) q_d = max(abs(q_p.x), abs(q_p.y));
    else q_d = length(q_p);
    q_d += tr_noise(uv) * noiseBreakup * 0.01;
    float q_comp = tr_comp(completion);
    float q_r = q_comp * 1.25;
    float q_soft = tr_soft();
    float q_keep = smoothstep(q_r - q_soft, q_r + q_soft, q_d);
    if (reverseTransition > 0.5) q_keep = 1.0 - q_keep;
    float q_px = max(aurea.region.w, 1.0);
    float q_dist = abs(q_d - q_r) * q_px;
    float q_core = exp(-q_dist / max(coreWidth, 0.5));
    float q_glow = exp(-pow(q_dist / max(glowRadius, 1.0), glowFalloff));
    float q_trail = exp(-max(q_r - q_d, 0.0) * q_px
                        / max(glowRadius * 1.8, 1.0)) * trailAmt * 0.01
                  * step(q_d, q_r);
    float q_ang = atan(q_p.y, q_p.x);
    float q_ray = pow(0.5 + 0.5 * sin(q_ang * rayCount
                      + fx_hash1(seed) * 6.2831853), raySharpness)
                * rayAmt * 0.01;
    float q_flick = 1.0 + flickerAmt * 0.01
        * (fx_noise(vec2(aurea.time.x * flickerSpeed, seed)) - 0.5) * 1.6;
    vec4 q_src = fx_src(uv);
    vec3 q_lc = colorFromSource > 0.5
        ? fx_straight(q_src).rgb : fx_lin(lightColor.rgb);
    if (abs(hueShiftEdge) > 0.5)
        q_lc = ob_hue(q_lc, radians(hueShiftEdge) * q_core);
    float q_light = (q_core * 1.5 + q_glow * (0.55 + q_ray) + q_trail)
                  * intensity * 0.01 * q_flick
                  * sin(3.14159265 * clamp(q_comp, 0.02, 0.98));
    float q_cg = centerGlow * 0.01
               * exp(-length(q_p) * 3.2) * q_comp;
    vec2 q_cell = floor(uv * sparkleScale);
    float q_sp = step(0.965, fx_hash(q_cell + seed * 1.7))
               * sparkleAmt * 0.01 * q_glow;
    vec4 q_col = q_src * q_keep;
    q_col.rgb *= 1.0 - burnAmt * 0.01
               * exp(-max(q_d - q_r, 0.0) * q_px / 26.0) * q_keep;
    q_col.rgb += q_lc * (q_light + q_cg + q_sp);
    q_col.a = max(q_col.a, clamp(q_light * 0.85 + q_cg + q_sp, 0.0, 1.0));
    return tr_finish(q_col, clamp(q_core + q_glow * 0.6, 0.0, 1.0));
}
""")],
    200)

# ---------------------------------------------------------------- Line Sweep
LINE = plug(
    "line-sweep", "CC Line Sweep", "CC Transition",
    "Sweeps the layer away in slanted lines of a set thickness moving "
    "in any direction.",
    [
        F("completion", "Completion (%)", 45, 0, 100),
        A("direction", "Direction", 90),
        F("thickness", "Thickness", 20, 1, 400),
        F("slant", "Slant", 50, 0, 400),
        B("flipDirection", "Flip Direction"),
        # extensions
        F("staggerAmt", "Line Stagger (%)", 20, 0, 100),
        F("staggerRandom", "Random Stagger (%)", 0, 0, 100),
        C("lineColor", "Line Color", "#FFFFFF"),
        F("lineColorAmt", "Line Color Amount (%)", 0, 0, 100),
        F("thicknessVariation", "Thickness Variation (%)", 0, 0, 100),
        F("waveAmt", "Wave Amount (px)", 0, 0, 200),
        F("waveFreq", "Wave Frequency", 3, 0.1, 40),
        F("sampleStretch", "Edge Stretch (px)", 0, 0, 300),
        B("alternateFlip", "Alternate Slant"),
        F("phaseOffset", "Phase Offset (%)", 0, 0, 100),
        E("slantCurve", "Slant Curve", ["Linear", "Smooth", "Step"], 0),
        F("lineFade", "Line Fade (%)", 0, 0, 100),
        F("lineChroma", "Line Chroma (px)", 0, 0, 40),
        F("gapDarken", "Gap Darken (%)", 0, 0, 100),
        F("sweepCurve", "Sweep Curve", 1.0, 0.3, 3.0),
        F("secondPassAmt", "Second Sweep (%)", 0, 0, 100),
        A("secondDirection", "Second Direction", 0),
    ] + std(soft=1.5),
    [
        preset("Default"),
        preset("Sweep Starts", completion=18),
        preset("Sweep Ends", completion=80),
        preset("Venetian", completion=45, direction=0, thickness=42,
               slant=0),
        preset("Rain Lines", completion=50, direction=180, thickness=7,
               slant=95),
        preset("Diagonal Slats", completion=48, direction=45,
               thickness=26, slant=70),
        preset("Flipped", completion=45, flipDirection=True),
        preset("Zigzag", completion=52, alternateFlip=True, slant=110,
               thickness=30),
        preset("Wavy Sweep", completion=46, waveAmt=55, waveFreq=5),
        preset("Random Lines", completion=50, staggerRandom=75,
               thicknessVariation=60, seed=8),
        preset("Neon Lines", completion=44, lineColorAmt=75,
               lineColor="#66E0FF", edgeGlow=70,
               edgeGlowColor="#66E0FF"),
        preset("Stretch Smear", completion=55, sampleStretch=130,
               lineChroma=12),
        preset("Cross Sweep", completion=48, secondPassAmt=70,
               secondDirection=0),
        preset("Fine Comb", completion=42, thickness=5, slant=140,
               staggerAmt=45),
    ],
    [(1.0, TR + r"""
float ob_sweep(vec2 q_uv, float q_dir, float q_comp) {
    vec2 q_d = fx_dir(q_dir);
    vec2 q_perp = vec2(-q_d.y, q_d.x);
    vec2 q_p = (q_uv - vec2(0.5)) * tr_asp();
    float q_s = dot(q_p, q_d) + 0.72;
    float q_t = dot(q_p, q_perp);
    float q_thick = max(thickness, 1.0) / max(aurea.region.w, 1.0);
    float q_line = floor(q_t / q_thick + phaseOffset * 0.01);
    float q_var = 1.0 + thicknessVariation * 0.01
                * (fx_hash(vec2(q_line, seed * 0.53)) - 0.5);
    float q_frac = fract(q_t / (q_thick * q_var) + phaseOffset * 0.01);
    float q_sl = slant / max(aurea.region.w, 1.0);
    float q_shape = q_frac - 0.5;
    int q_cv = int(floor(slantCurve + 0.5));
    if (q_cv == 1) q_shape = sin(q_shape * 3.14159265) * 0.5;
    else if (q_cv == 2) q_shape = sign(q_shape) * 0.5;
    if (alternateFlip > 0.5 && mod(q_line, 2.0) > 0.5) q_shape = -q_shape;
    float q_field = q_s + q_shape * q_sl
        + sin(q_t * waveFreq * 6.2831853) * waveAmt
          / max(aurea.region.w, 1.0)
        + staggerAmt * 0.01 * (q_t + 0.5)
        + staggerRandom * 0.01
          * (fx_hash(vec2(q_line, seed * 1.31)) - 0.5);
    float q_front = pow(q_comp, sweepCurve) * 1.65 - 0.12;
    return q_field - q_front;
}
vec4 aurea_main(vec2 uv) {
    float q_comp = tr_comp(completion);
    if (flipDirection > 0.5) q_comp = 1.0 - q_comp;
    float q_d1 = ob_sweep(uv, direction, q_comp)
               + tr_noise(uv) * noiseBreakup * 0.01;
    float q_soft = tr_soft();
    float q_keep = smoothstep(-q_soft, q_soft, q_d1);
    if (secondPassAmt > 0.5) {
        float q_d2 = ob_sweep(uv, secondDirection, q_comp);
        float q_keep2 = smoothstep(-q_soft, q_soft, q_d2);
        q_keep = mix(q_keep, q_keep * q_keep2, secondPassAmt * 0.01);
        q_d1 = min(q_d1, q_d2);
    }
    float q_edge = clamp(1.0 - abs(q_d1)
                         / max(edgeWidth / max(aurea.region.w, 1.0), 0.001),
                         0.0, 1.0) * step(0.005, q_comp)
                 * step(q_comp, 0.995);
    vec2 q_stretch = fx_uv(fx_dir(direction) * sampleStretch) * q_edge;
    vec2 q_ca = fx_uv(vec2(lineChroma, 0.0)) * q_edge;
    vec4 q_src;
    q_src.r = fx_src(uv + q_stretch + q_ca).r;
    q_src.ga = fx_src(uv + q_stretch).ga;
    q_src.b = fx_src(uv + q_stretch - q_ca).b;
    q_src.rgb *= (1.0 - lineFade * 0.01 * q_edge)
               * (1.0 - gapDarken * 0.01 * (1.0 - q_keep));
    vec4 q_col = q_src * q_keep;
    q_col.rgb = mix(q_col.rgb, fx_lin(lineColor.rgb)
                    * max(q_col.a, q_edge),
                    lineColorAmt * 0.01 * q_edge);
    q_col.a = max(q_col.a, q_edge * lineColorAmt * 0.005);
    return tr_finish(q_col, q_edge);
}
""")],
    128)

# ----------------------------------------------------------- Radial ScaleWipe
RADIAL = plug(
    "radial-scalewipe", "CC Radial ScaleWipe", "CC Transition",
    "Opens a hole at the center that pushes the image outwards as it "
    "scales, or shrinks the image into the center in reverse.",
    [
        F("completion", "Completion (%)", 45, 0, 100),
        P("center", "Center", [0.5, 0.5]),
        B("reverseTransition", "Reverse Transition"),
        # extensions
        E("falloffCurve", "Falloff Curve",
          ["Smooth", "Linear", "Sharp", "Elastic"], 0),
        F("falloffPower", "Falloff Power", 1.4, 0.3, 5.0),
        F("pushStrength", "Push Strength (%)", 85, 0, 400),
        F("swirlAmt", "Swirl Amount (deg)", 0, -360, 360),
        F("swirlFalloff", "Swirl Falloff (%)", 60, 5, 300),
        F("chromaAmt", "Chromatic Aberration (px)", 2, 0, 60),
        F("zoomBlurAmt", "Zoom Blur (px)", 0, 0, 200),
        F("aspectRatio", "Aspect Ratio (%)", 100, 10, 400),
        F("rotationAmt", "Rotation (deg)", 0, -360, 360),
        F("distortionAmt", "Distortion (%)", 30, 0, 200),
        F("edgeRingAmt", "Edge Ring (%)", 15, 0, 200),
        C("edgeRingColor", "Edge Ring Color", "#FFFFFF"),
        F("centerFade", "Center Fade (%)", 0, 0, 100),
        F("scaleLimit", "Scale Limit (%)", 300, 50, 1000),
        F("holeOffset", "Hole Offset (%)", 0, -50, 50),
        E("holeShape", "Hole Shape", ["Round", "Square", "Diamond"], 0),
        F("elasticAmt", "Elastic Amount (%)", 30, 0, 200),
        F("sampleMirror", "Mirror Sampling (%)", 0, 0, 100),
        F("ringWidth", "Ring Width (px)", 18, 1, 300),
    ] + std(soft=2.0),
    [
        preset("Default"),
        preset("Hole Opens", completion=18),
        preset("Almost Pushed Out", completion=82),
        preset("Implode", completion=45, reverseTransition=True),
        preset("Swirl Vortex", completion=52, swirlAmt=150,
               rotationAmt=40),
        preset("Elastic Pop", completion=48, falloffCurve=3,
               elasticAmt=110),
        preset("Hard Push", completion=50, pushStrength=240,
               falloffCurve=2),
        preset("Square Hole", completion=46, holeShape=1),
        preset("Diamond Hole", completion=46, holeShape=2, aspectRatio=130),
        preset("Zoom Blur Rush", completion=55, zoomBlurAmt=90,
               chromaAmt=14),
        preset("Glowing Ring", completion=44, edgeRingAmt=120,
               edgeRingColor="#7AD4FF", edgeGlow=60,
               edgeGlowColor="#7AD4FF"),
        preset("Wide Ellipse", completion=48, aspectRatio=210),
        preset("Gentle Bloom", completion=38, pushStrength=35,
               falloffCurve=1, centerFade=40),
        preset("Mirror Kaleido", completion=58, sampleMirror=100,
               swirlAmt=70),
    ],
    [(1.0, TR + r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_p = (uv - center) * tr_asp();
    q_p.x *= 100.0 / max(aspectRatio, 1.0);
    float q_r = length(q_p);
    int q_hs = int(floor(holeShape + 0.5));
    if (q_hs == 1) q_r = max(abs(q_p.x), abs(q_p.y)) * 1.18;
    else if (q_hs == 2) q_r = (abs(q_p.x) + abs(q_p.y)) * 0.82;
    q_r += tr_noise(uv) * noiseBreakup * 0.01;
    float q_comp = tr_comp(completion);
    float q_hole = clamp(q_comp + holeOffset * 0.01, 0.0, 1.2) * 1.15;
    float q_soft = tr_soft();
    float q_keep;
    float q_rs;
    if (reverseTransition > 0.5) {
        float q_edge_r = (1.0 - q_comp) * 1.15;
        q_keep = 1.0 - smoothstep(q_edge_r - q_soft, q_edge_r + q_soft, q_r);
        float q_k = clamp(1.0 / max(1.0 - q_comp * 0.92, 0.04), 1.0,
                          scaleLimit * 0.01);
        q_rs = q_r * q_k;
    } else {
        q_keep = smoothstep(q_hole - q_soft, q_hole + q_soft, q_r);
        float q_t = clamp((q_r - q_hole) * 1.6, 0.0, 1.0);
        int q_cv = int(floor(falloffCurve + 0.5));
        float q_fall = pow(q_t, falloffPower);
        if (q_cv == 0) q_fall = q_t * q_t * (3.0 - 2.0 * q_t);
        else if (q_cv == 2) q_fall = pow(q_t, 3.2);
        else if (q_cv == 3)
            q_fall = q_t + sin(q_t * 12.0) * (1.0 - q_t)
                   * elasticAmt * 0.004;
        float q_push = pushStrength * 0.01 * q_comp
                     * (1.0 - q_fall) * (1.0 + distortionAmt * 0.01);
        q_rs = q_hole + max(q_r - q_hole, 0.0) / (1.0 + q_push)
             + min(q_r - q_hole, 0.0);
    }
    float q_ang = atan(q_p.y, q_p.x)
        + radians(swirlAmt) * q_comp
          * exp(-q_r * 100.0 / max(swirlFalloff, 1.0))
        + radians(rotationAmt) * q_comp;
    vec2 q_dir = vec2(cos(q_ang), sin(q_ang));
    q_dir.x *= max(aspectRatio, 1.0) * 0.01;
    vec2 q_suv = center + q_dir * q_rs / tr_asp();
    if (sampleMirror > 0.5)
        q_suv = mix(q_suv, ob_edge_uv(q_suv, 3.0), sampleMirror * 0.01);
    vec2 q_ca = fx_uv(q_dir * chromaAmt)
              * clamp(1.0 - abs(q_r - q_hole) * 3.0, 0.0, 1.0);
    vec4 q_src = vec4(0.0);
    int q_taps = zoomBlurAmt > 0.5 ? 8 : 1;
    for (int q_i = 0; q_i < 8; ++q_i) {
        if (q_i >= q_taps) break;
        float q_f = float(q_i) / 7.0 - 0.5;
        vec2 q_o = fx_uv(q_dir * zoomBlurAmt * q_f * q_comp);
        vec4 q_s;
        q_s.r = fx_src(q_suv + q_o + q_ca).r;
        q_s.ga = fx_src(q_suv + q_o).ga;
        q_s.b = fx_src(q_suv + q_o - q_ca).b;
        q_src += q_s;
    }
    q_src /= float(q_taps);
    float q_edge = clamp(1.0 - abs(q_r - q_hole)
                         / max(edgeWidth / max(aurea.region.w, 1.0), 0.001),
                         0.0, 1.0) * step(0.005, q_comp);
    float q_ring = exp(-abs(q_r - q_hole) * max(aurea.region.w, 1.0)
                       / max(ringWidth, 1.0)) * edgeRingAmt * 0.01;
    vec4 q_col = q_src * q_keep
               * (1.0 - centerFade * 0.01 * exp(-q_r * 3.0) * q_comp);
    q_col.rgb += fx_lin(edgeRingColor.rgb) * q_ring
               * step(0.005, q_comp);
    q_col.a = max(q_col.a, clamp(q_ring, 0.0, 1.0));
    return tr_finish(q_col, q_edge);
}
""")],
    160)

# ---------------------------------------------------------------- Scale Wipe
SCALE = plug(
    "scale-wipe", "CC Scale Wipe", "CC Transition",
    "Stretches the image beyond a line through the center in the given "
    "direction, smearing the line pixels across the rest of the layer.",
    [
        F("scale", "Scale", 80, 0, 1000),
        P("center", "Center", [0.5, 0.5]),
        A("direction", "Direction", 90),
        # extensions
        E("stretchCurve", "Stretch Curve",
          ["Linear", "Smooth", "Exponential", "Elastic"], 1),
        F("stretchPower", "Stretch Power", 1.3, 0.3, 4.0),
        F("smearBlur", "Smear Blur (px)", 24, 0, 400),
        F("chromaAmt", "Chromatic Aberration (px)", 2, 0, 60),
        C("edgeLineColor", "Edge Line Color", "#FFFFFF"),
        F("edgeLineAmt", "Edge Line (%)", 12, 0, 200),
        F("fadeAmt", "Stretch Fade (%)", 0, 0, 100),
        B("bothSides", "Both Sides"),
        F("offsetAmt", "Offset (px)", 0, -400, 400),
        F("waveAmt", "Wave Amount (px)", 0, 0, 200),
        F("waveFreq", "Wave Frequency", 3, 0.1, 40),
        B("sampleMirror", "Mirror Sampling"),
        F("gradientFade", "Gradient Fade (%)", 0, 0, 100),
        F("scaleLimit", "Scale Limit (%)", 600, 50, 2000),
        F("elasticAmt", "Elastic Amount (%)", 30, 0, 200),
        F("perpendicularScale", "Perpendicular Scale (%)", 100, 10, 400),
        F("rotationAmt", "Rotation (deg)", 0, -180, 180),
        F("darkenStretch", "Darken Stretch (%)", 0, 0, 100),
        F("highlightStretch", "Highlight Stretch (%)", 0, 0, 200),
    ] + std(soft=2.0),
    [
        preset("Default"),
        preset("Gentle Stretch", scale=25),
        preset("Smear Off", scale=420),
        preset("Drip Down", scale=150, direction=180, center=[0.5, 0.35]),
        preset("Rise Up", scale=150, direction=0, center=[0.5, 0.65]),
        preset("Left Smear", scale=200, direction=270),
        preset("Diagonal Pull", scale=180, direction=45),
        preset("Both Sides Split", scale=160, bothSides=True),
        preset("Elastic Stretch", scale=220, stretchCurve=3,
               elasticAmt=120),
        preset("Wavy Smear", scale=170, waveAmt=60, waveFreq=5),
        preset("Fading Streaks", scale=260, fadeAmt=55,
               gradientFade=60),
        preset("Mirror Stretch", scale=200, sampleMirror=True),
        preset("Neon Edge Line", scale=130, edgeLineAmt=130,
               edgeLineColor="#66E0FF", edgeGlow=70,
               edgeGlowColor="#66E0FF"),
        preset("Chroma Rush", scale=300, chromaAmt=18, smearBlur=80),
    ],
    [(1.0, TR + r"""
vec4 aurea_main(vec2 uv) {
    float q_auto = 1.0 + animSpeed * 0.01 * aurea.time.x;
    float q_k = clamp(scale * 0.01 * q_auto, 0.0, scaleLimit * 0.01);
    vec2 q_p = fx_rot((uv - center) * tr_asp(), -radians(rotationAmt));
    vec2 q_d = fx_dir(direction);
    vec2 q_perp = vec2(-q_d.y, q_d.x);
    float q_s = dot(q_p, q_d)
              - offsetAmt / max(aurea.region.w, 1.0)
              + sin(dot(q_p, q_perp) * waveFreq * 6.2831853)
                * waveAmt / max(aurea.region.w, 1.0)
              + tr_noise(uv) * noiseBreakup * 0.01;
    float q_t = dot(q_p, q_perp)
              * (100.0 / max(perpendicularScale, 1.0));
    float q_active = bothSides > 0.5 ? abs(q_s) : max(q_s, 0.0);
    float q_sign = q_s >= 0.0 ? 1.0 : -1.0;
    int q_cv = int(floor(stretchCurve + 0.5));
    float q_ease = clamp(q_active * 1.6, 0.0, 1.0);
    if (q_cv == 1) q_ease = q_ease * q_ease * (3.0 - 2.0 * q_ease);
    else if (q_cv == 2) q_ease = pow(q_ease, stretchPower);
    else if (q_cv == 3)
        q_ease = q_ease + sin(q_ease * 11.0) * (1.0 - q_ease)
               * elasticAmt * 0.004;
    float q_ss = q_s;
    if (q_active > 0.0) {
        float q_div = 1.0 + q_k * mix(0.25, 1.0, q_ease);
        q_ss = q_sign * q_active / q_div
             + (bothSides > 0.5 ? 0.0 : min(q_s, 0.0));
        if (bothSides < 0.5 && q_s <= 0.0) q_ss = q_s;
    }
    vec2 q_sp = q_d * q_ss + q_perp * q_t;
    vec2 q_suv = center + fx_rot(q_sp, radians(rotationAmt)) / tr_asp();
    if (sampleMirror > 0.5) q_suv = ob_edge_uv(q_suv, 3.0);
    vec2 q_ca = fx_uv(q_d * chromaAmt)
              * clamp(q_active * 2.0, 0.0, 1.0);
    vec4 q_src = vec4(0.0);
    int q_taps = smearBlur > 0.5 ? 8 : 1;
    for (int q_i = 0; q_i < 8; ++q_i) {
        if (q_i >= q_taps) break;
        float q_f = float(q_i) / 7.0 - 0.5;
        vec2 q_o = fx_uv(q_d * smearBlur * q_f)
                 * clamp(q_k * 0.35, 0.0, 1.0);
        vec4 q_samp;
        q_samp.r = fx_src(q_suv + q_o + q_ca).r;
        q_samp.ga = fx_src(q_suv + q_o).ga;
        q_samp.b = fx_src(q_suv + q_o - q_ca).b;
        q_src += q_samp;
    }
    q_src /= float(q_taps);
    float q_stretch_f = clamp(q_active * 1.8, 0.0, 1.0)
                      * clamp(q_k, 0.0, 1.0);
    q_src *= 1.0 - fadeAmt * 0.01 * q_stretch_f;
    q_src.rgb *= (1.0 - darkenStretch * 0.01 * q_stretch_f)
               * (1.0 + highlightStretch * 0.01 * q_stretch_f)
               * (1.0 - gradientFade * 0.01 * clamp(q_s + 0.5, 0.0, 1.0)
                        * q_stretch_f);
    float q_edge = exp(-abs(q_s) * max(aurea.region.w, 1.0)
                       / max(edgeWidth, 1.0))
                 * clamp(q_k, 0.0, 1.0);
    vec4 q_col = q_src;
    q_col.rgb += fx_lin(edgeLineColor.rgb) * edgeLineAmt * 0.01 * q_edge;
    q_col.a = max(q_col.a, clamp(edgeLineAmt * 0.01 * q_edge, 0.0, 1.0));
    return tr_finish(q_col, q_edge);
}
""")],
    200)

# ---------------------------------------------------------------- Star Burst
STAR = plug(
    "star-burst", "CC Star Burst", "CC Simulation",
    "Maps the layer onto a field of glowing dots flying toward the "
    "viewer from the center, like a starfield made of the image.",
    [
        F("scatter", "Scatter", 60, 0, 100),
        F("speed", "Speed", 1, -20, 20),
        dict(A("phase", "Phase", 0), min=-3600, max=3600),
        F("gridSpacing", "Grid Spacing", 20, 2, 400),
        F("size", "Size", 100, 0, 400),
        F("blendWithOriginal", "Blend w. Original", 0, 0, 100),
        # extensions
        E("colorMode", "Color Mode", ["Source", "Tint", "Rainbow"], 0),
        C("starTint", "Star Tint", "#BFE0FF"),
        F("glowAmt", "Dot Glow (%)", 55, 0, 300),
        F("glowRadius", "Glow Radius (%)", 160, 10, 600),
        F("trailAmt", "Trail Amount (%)", 25, 0, 200),
        F("trailLength", "Trail Length (px)", 40, 0, 400),
        F("twinkleAmt", "Twinkle (%)", 30, 0, 100),
        F("twinkleSpeed", "Twinkle Speed (Hz)", 2, 0, 20),
        P("burstCenter", "Burst Center", [0.5, 0.5]),
        F("perspectiveAmt", "Perspective (%)", 100, 10, 300),
        F("dotSoftness", "Dot Softness (%)", 45, 0, 100),
        F("backgroundOpacity", "Background Opacity (%)", 100, 0, 100),
        F("rotationAmt", "Rotation (deg/s)", 0, -180, 180),
        I("depthLayers", "Depth Layers", 6, 1, 8),
        F("fadeNear", "Fade Near (%)", 25, 0, 100),
        F("fadeFar", "Fade Far (%)", 35, 0, 100),
        F("streakAmt", "Radial Streaks (%)", 0, 0, 200),
    ] + std(soft=2.0),
    [
        preset("Default"),
        preset("Warp Speed", speed=4.5, gridSpacing=11, size=65,
               trailAmt=90, trailLength=110),
        preset("Slow Drift", speed=0.35, gridSpacing=30, size=130),
        preset("Reverse Implode", speed=-2.2),
        preset("Dense Field", gridSpacing=9, size=80, depthLayers=8),
        preset("Big Bokeh Dots", gridSpacing=46, size=220,
               dotSoftness=85, glowAmt=110),
        preset("Blue Stars", colorMode=1, starTint="#7AB8FF",
               backgroundOpacity=25),
        preset("Rainbow Burst", colorMode=2, scatter=85),
        preset("Twinkle Night", twinkleAmt=90, twinkleSpeed=5,
               speed=0.6),
        preset("Spiral Galaxy", rotationAmt=28, scatter=35,
               gridSpacing=16),
        preset("Streak Lines", streakAmt=130, trailAmt=120,
               trailLength=160, size=55),
        preset("Half Blend", blendWithOriginal=55, size=120),
        preset("Off-Center Burst", burstCenter=[0.32, 0.4], speed=2),
        preset("Frozen Phase", speed=0, phase=140, scatter=75),
    ],
    [(1.0, TR + r"""
vec4 aurea_main(vec2 uv) {
    float q_time = aurea.time.x * (speed + animSpeed * 0.05)
                 + radians(phase) / 6.2831853;
    vec2 q_p = (uv - burstCenter) * tr_asp();
    q_p = fx_rot(q_p, -radians(rotationAmt) * aurea.time.x);
    float q_cell = max(gridSpacing, 2.0) / max(aurea.region.w, 1.0);
    vec4 q_acc = vec4(0.0);
    float q_best = 0.0;
    int q_layers = int(clamp(depthLayers, 1.0, 8.0));
    for (int q_l = 0; q_l < 8; ++q_l) {
        if (q_l >= q_layers) break;
        float q_z = fract(q_time * 0.14 + float(q_l) / float(q_layers)
                          + fx_hash1(seed + float(q_l)) * 0.13);
        float q_zoom = mix(0.35, 3.2,
                           pow(q_z, perspectiveAmt * 0.01));
        vec2 q_g = q_p / (q_cell * q_zoom) + vec2(40.0);
        vec2 q_id = floor(q_g);
        vec2 q_jit = (fx_hash2(q_id + vec2(seed * 0.37, float(q_l) * 7.7))
                      - 0.5) * scatter * 0.01;
        vec2 q_local = fract(q_g) - 0.5 - q_jit;
        vec2 q_dot_p = (q_id + 0.5 + q_jit - vec2(40.0))
                     * q_cell * q_zoom;
        vec2 q_src_uv = burstCenter + q_dot_p / tr_asp();
        float q_rad = length(q_p);
        vec2 q_radial = q_rad > 0.001 ? q_p / q_rad : vec2(0.0, -1.0);
        vec2 q_lp = q_local * q_cell * q_zoom;
        float q_along = dot(q_lp, q_radial);
        float q_across = dot(q_lp, vec2(-q_radial.y, q_radial.x));
        float q_trail = trailLength / max(aurea.region.w, 1.0)
                      * trailAmt * 0.01 * q_z;
        float q_dist = length(vec2(
            q_across / (1.0 + streakAmt * 0.01),
            q_along - clamp(q_along, -q_trail, 0.0)));
        float q_dot_r = q_cell * q_zoom * 0.5 * size * 0.01;
        float q_soft = mix(0.15, 1.0, dotSoftness * 0.01) * q_dot_r
                     + tr_soft();
        float q_mask = 1.0 - smoothstep(q_dot_r - q_soft,
                                        q_dot_r + q_soft, q_dist);
        float q_glow = exp(-q_dist / max(q_dot_r * glowRadius * 0.01,
                                         0.001)) * glowAmt * 0.01;
        float q_fade = smoothstep(0.0, max(fadeFar * 0.01, 0.01), q_z)
                     * (1.0 - smoothstep(1.0 - max(fadeNear * 0.01, 0.01),
                                         1.0, q_z));
        float q_tw = 1.0 - twinkleAmt * 0.01 * 0.5
            * (1.0 + sin(aurea.time.x * twinkleSpeed * 6.2831853
                         + fx_hash(q_id + float(q_l)) * 6.2831853));
        vec4 q_s = fx_src(q_src_uv);
        vec3 q_col = fx_straight(q_s).rgb;
        int q_cm = int(floor(colorMode + 0.5));
        if (q_cm == 1) q_col = fx_lin(starTint.rgb)
                             * (0.35 + fx_luma(q_col));
        else if (q_cm == 2)
            q_col = fx_hsv2rgb(vec3(fract(fx_hash(q_id) + q_z * 0.4),
                                    0.75, 0.35 + fx_luma(q_col)));
        float q_w = clamp((q_mask + q_glow) * q_fade * q_tw, 0.0, 1.6)
                  * q_s.a;
        q_w *= 1.0 + tr_noise(uv) * noiseBreakup * 0.01;
        if (q_w > q_best) {
            q_acc = vec4(q_col * q_w, clamp(q_w, 0.0, 1.0));
            q_best = q_w;
        }
    }
    vec4 q_bg = fx_src(uv) * backgroundOpacity * 0.01;
    vec4 q_col = q_acc + q_bg * (1.0 - q_acc.a);
    vec4 q_orig = fx_src(uv);
    q_col = mix(q_col, q_orig, blendWithOriginal * 0.01);
    return tr_finish(q_col, clamp(q_best, 0.0, 1.0));
}
""")],
    128)

# ------------------------------------------------------------------- Threads
THREADS = plug(
    "threads", "CC Threads", "CC Generate",
    "Weaves the image into warp and weft threads with cylindrical "
    "profiles, over-under crossings, shadowing and fibre texture.",
    [
        F("threadWidth", "Width", 16, 2, 200),
        F("threadHeight", "Height", 16, 2, 200),
        F("overlaps", "Overlaps", 1, 1, 8),
        A("direction", "Direction", 0),
        P("center", "Center", [0.5, 0.5]),
        F("coverage", "Coverage", 90, 5, 100),
        F("shadowing", "Shadowing", 50, 0, 100),
        F("textureAmt", "Texture", 30, 0, 100),
        # extensions
        E("weavePattern", "Weave Pattern",
          ["Plain", "Twill", "Satin", "Basket"], 0),
        F("threadRoundness", "Thread Roundness (%)", 75, 0, 100),
        F("fiberScale", "Fibre Scale", 90, 5, 400),
        F("fiberContrast", "Fibre Contrast (%)", 45, 0, 100),
        C("warpTint", "Warp Tint", "#FFFFFF"),
        F("warpTintAmt", "Warp Tint Amount (%)", 0, 0, 100),
        C("weftTint", "Weft Tint", "#FFFFFF"),
        F("weftTintAmt", "Weft Tint Amount (%)", 0, 0, 100),
        C("gapColor", "Gap Color", "#14100C"),
        F("gapOpacity", "Gap Opacity (%)", 85, 0, 100),
        F("highlightAmt", "Highlight (%)", 45, 0, 200),
        A("lightAngle", "Light Angle", -40),
        F("shadowSoftness", "Shadow Softness (%)", 50, 0, 100),
        F("threadTwist", "Thread Twist (%)", 25, 0, 100),
        F("backgroundOpacity", "Background Opacity (%)", 0, 0, 100),
        F("saturationBoost", "Saturation Boost (%)", 110, 0, 300),
    ] + std(soft=1.5),
    [
        preset("Default"),
        preset("Twill Weave", weavePattern=1, overlaps=2, direction=20),
        preset("Satin Sheen", weavePattern=2, overlaps=4,
               highlightAmt=110, threadRoundness=90),
        preset("Basket Weave", weavePattern=3, overlaps=2,
               threadWidth=24, threadHeight=24),
        preset("Coarse Canvas", threadWidth=34, threadHeight=30,
               coverage=72, textureAmt=80),
        preset("Fine Silk", threadWidth=7, threadHeight=7, coverage=98,
               textureAmt=12, highlightAmt=90),
        preset("Diagonal Cloth", direction=45, threadWidth=14,
               threadHeight=14),
        preset("Warp Stripes", warpTint="#8FC7FF", warpTintAmt=55,
               threadWidth=22),
        preset("Weft Stripes", weftTint="#FFB37A", weftTintAmt=55,
               threadHeight=22),
        preset("Loose Net", coverage=38, gapOpacity=25,
               backgroundOpacity=60),
        preset("Deep Shadow", shadowing=95, shadowSoftness=20,
               threadRoundness=95),
        preset("Flat Print", threadRoundness=8, shadowing=8,
               highlightAmt=5, textureAmt=55),
        preset("Golden Thread", warpTint="#FFD98A", warpTintAmt=45,
               weftTint="#C98A3A", weftTintAmt=35, highlightAmt=130),
        preset("Rough Burlap", threadWidth=26, threadHeight=22,
               fiberContrast=90, textureAmt=95, coverage=80, seed=6),
    ],
    [(0.5, TR + r"""
vec4 aurea_main(vec2 uv) {
    float q_r = max(threadWidth, threadHeight) * 0.45;
    return fx_blur_src(uv, q_r, ob_taps(quality));
}
"""),
     (1.0, TR + r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_p = fx_rot((uv - center) * tr_asp(), -direction);
    float q_w = max(threadWidth, 2.0) / max(aurea.region.w, 1.0);
    float q_h = max(threadHeight, 2.0) / max(aurea.region.w, 1.0);
    vec2 q_g = vec2(q_p.x / q_w, q_p.y / q_h);
    vec2 q_id = floor(q_g);
    vec2 q_f = fract(q_g);
    int q_pat = int(floor(weavePattern + 0.5));
    float q_over;
    float q_ov = max(overlaps, 1.0);
    if (q_pat == 1) q_over = step(mod(q_id.x - q_id.y, q_ov * 2.0), q_ov - 0.5);
    else if (q_pat == 2)
        q_over = step(mod(q_id.x + q_id.y * 2.0, q_ov + 3.0), 0.5);
    else if (q_pat == 3)
        q_over = step(mod(floor(q_id.x / q_ov) + floor(q_id.y / q_ov), 2.0),
                      0.5);
    else q_over = step(mod(q_id.x + q_id.y, 2.0), 0.5);
    float q_cov = coverage * 0.01;
    float q_px = sin(3.14159265 * clamp((q_f.x - (1.0 - q_cov) * 0.5)
                                         / max(q_cov, 0.01), 0.0, 1.0));
    float q_py = sin(3.14159265 * clamp((q_f.y - (1.0 - q_cov) * 0.5)
                                         / max(q_cov, 0.01), 0.0, 1.0));
    float q_round = threadRoundness * 0.01;
    float q_prof_x = mix(1.0, pow(max(q_px, 0.0), 0.65), q_round);
    float q_prof_y = mix(1.0, pow(max(q_py, 0.0), 0.65), q_round);
    float q_gap_x = smoothstep(0.0, tr_soft() * 8.0 + 0.02, q_px);
    float q_gap_y = smoothstep(0.0, tr_soft() * 8.0 + 0.02, q_py);
    vec2 q_cell_c = center + fx_rot(vec2((q_id.x + 0.5) * q_w,
                                         q_p.y), direction) / tr_asp();
    vec2 q_cell_r = center + fx_rot(vec2(q_p.x,
                                         (q_id.y + 0.5) * q_h),
                                    direction) / tr_asp();
    vec4 q_warp_c = textureLod(fxa, q_cell_c, 0.0);
    vec4 q_weft_c = textureLod(fxa, q_cell_r, 0.0);
    vec3 q_warp = fx_straight(q_warp_c).rgb;
    vec3 q_weft = fx_straight(q_weft_c).rgb;
    q_warp = mix(q_warp, q_warp * fx_lin(warpTint.rgb) * 1.6,
                 warpTintAmt * 0.01);
    q_weft = mix(q_weft, q_weft * fx_lin(weftTint.rgb) * 1.6,
                 weftTintAmt * 0.01);
    float q_fib_x = fx_noise(vec2(q_g.y * fiberScale * 0.14,
                                  q_id.x * 3.1 + seed));
    float q_fib_y = fx_noise(vec2(q_id.y * 3.1 + seed,
                                  q_g.x * fiberScale * 0.14));
    float q_tex = textureAmt * 0.01 * fiberContrast * 0.01;
    q_warp *= 1.0 + (q_fib_x - 0.5) * q_tex * 1.6
            + sin(q_g.y * fiberScale * threadTwist * 0.02) * q_tex * 0.5;
    q_weft *= 1.0 + (q_fib_y - 0.5) * q_tex * 1.6
            + sin(q_g.x * fiberScale * threadTwist * 0.02) * q_tex * 0.5;
    vec2 q_ld = fx_dir(lightAngle);
    float q_nx = cos(3.14159265 * q_f.x);
    float q_ny = cos(3.14159265 * q_f.y);
    float q_shade_x = 0.45 + 0.55 * q_prof_x
                    + q_nx * q_ld.x * 0.35 * q_round;
    float q_shade_y = 0.45 + 0.55 * q_prof_y
                    + q_ny * q_ld.y * 0.35 * q_round;
    float q_spec_x = pow(max(q_px, 0.0), 6.0) * highlightAmt * 0.01;
    float q_spec_y = pow(max(q_py, 0.0), 6.0) * highlightAmt * 0.01;
    float q_sh_soft = mix(0.06, 0.45, shadowSoftness * 0.01);
    float q_shadow_on_weft = smoothstep(0.0, q_sh_soft, q_f.x)
        * (1.0 - smoothstep(1.0 - q_sh_soft, 1.0, q_f.x));
    float q_shadow_on_warp = smoothstep(0.0, q_sh_soft, q_f.y)
        * (1.0 - smoothstep(1.0 - q_sh_soft, 1.0, q_f.y));
    vec3 q_under_warp = q_warp * q_shade_x
        * (1.0 - shadowing * 0.01 * 0.55 * q_shadow_on_warp);
    vec3 q_under_weft = q_weft * q_shade_y
        * (1.0 - shadowing * 0.01 * 0.55 * q_shadow_on_weft);
    vec3 q_top = q_over > 0.5 ? q_warp * q_shade_x + q_spec_x
                              : q_weft * q_shade_y + q_spec_y;
    vec3 q_bot = q_over > 0.5 ? q_under_weft : q_under_warp;
    float q_top_mask = q_over > 0.5 ? q_gap_x : q_gap_y;
    float q_bot_mask = q_over > 0.5 ? q_gap_y : q_gap_x;
    float q_alpha_src = q_over > 0.5 ? q_warp_c.a : q_weft_c.a;
    vec3 q_col = mix(q_bot, q_top, q_top_mask);
    q_col = ob_sat(q_col, saturationBoost * 0.01);
    float q_mask = max(q_top_mask, q_bot_mask * 0.92);
    q_mask *= 1.0 + tr_noise(uv) * noiseBreakup * 0.01;
    vec4 q_out = vec4(q_col * q_mask * q_alpha_src,
                      q_mask * q_alpha_src);
    vec4 q_gap = vec4(fx_lin(gapColor.rgb), 1.0) * gapOpacity * 0.01
               * q_alpha_src;
    vec4 q_bg = fx_src(uv) * backgroundOpacity * 0.01;
    q_out += (q_gap + q_bg * (1.0 - q_gap.a)) * (1.0 - q_out.a);
    float q_edge = q_top_mask * (1.0 - q_top_mask) * 4.0;
    return tr_finish(q_out, q_edge);
}
""")],
    64)

# ------------------------------------------------------------------- Twister
TWISTER = plug(
    "twister", "CC Twister", "CC Transition",
    "Twists the layer like a ribbon around an axis, each slice turning "
    "in sequence to reveal the backside layer or transparency.",
    [
        F("completion", "Completion (%)", 45, 0, 100),
        LAYER("backside", "Backside"),
        B("shading", "Shading", True),
        P("center", "Center", [0.5, 0.5]),
        A("axis", "Axis", 0),
        # extensions
        F("twistTurns", "Twist Turns", 0.5, 0.1, 3.0),
        F("perspectiveAmt", "Perspective (%)", 35, 0, 200),
        C("backsideTint", "Backside Tint", "#FFFFFF"),
        F("backsideTintAmt", "Backside Tint Amount (%)", 15, 0, 100),
        B("backsideFlip", "Flip Backside", True),
        F("edgeHighlight", "Edge Highlight (%)", 30, 0, 200),
        C("highlightColor", "Highlight Color", "#FFFFFF"),
        F("shadowAmt", "Fold Shadow (%)", 45, 0, 100),
        F("shadingContrast", "Shading Contrast (%)", 100, 10, 300),
        F("axisOffset", "Axis Offset (px)", 0, -400, 400),
        F("waveAmt", "Wave Amount (px)", 0, 0, 200),
        F("waveFreq", "Wave Frequency", 3, 0.1, 40),
        F("chromaAmt", "Chromatic Aberration (px)", 2, 0, 60),
        F("motionBlurAmt", "Motion Blur (px)", 0, 0, 200),
        F("frontSoftness", "Front Softness (%)", 35, 0, 100),
        B("reverseFront", "Reverse Front"),
        F("ribbonScale", "Ribbon Scale (%)", 100, 20, 300),
        F("backsideOpacity", "Backside Opacity (%)", 100, 0, 100),
    ] + std(soft=1.5),
    [
        preset("Default"),
        preset("Twist Starts", completion=16),
        preset("Almost Turned", completion=82),
        preset("Diagonal Twist", completion=48, axis=45),
        preset("Horizontal Ribbon", completion=45, axis=90),
        preset("Flat Twist", completion=45, shading=False),
        preset("Double Turn", completion=55, twistTurns=1.0),
        preset("Triple Spiral", completion=60, twistTurns=1.5,
               waveAmt=30),
        preset("Reverse Front", completion=45, reverseFront=True),
        preset("Deep Perspective", completion=50, perspectiveAmt=130),
        preset("Tinted Back", completion=52, backsideTint="#8FC7FF",
               backsideTintAmt=60),
        preset("Wavy Ribbon", completion=46, waveAmt=65, waveFreq=4),
        preset("Motion Smear", completion=58, motionBlurAmt=80,
               chromaAmt=12),
        preset("Glowing Fold", completion=44, edgeHighlight=150,
               highlightColor="#BFE8FF", edgeGlow=55,
               edgeGlowColor="#BFE8FF"),
    ],
    [(1.0, TR + r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_p = (uv - center) * tr_asp();
    vec2 q_axis = fx_dir(axis);
    vec2 q_across = vec2(-q_axis.y, q_axis.x);
    float q_t = dot(q_p, q_axis)
              - axisOffset / max(aurea.region.w, 1.0);
    float q_s = dot(q_p, q_across)
              + sin(q_t * waveFreq * 6.2831853)
                * waveAmt / max(aurea.region.w, 1.0)
              + tr_noise(uv) * noiseBreakup * 0.01;
    float q_comp = tr_comp(completion);
    float q_prog = reverseFront > 0.5 ? 0.5 - q_t : q_t + 0.5;
    float q_front = clamp(q_comp * (1.0 + frontSoftness * 0.02)
                          - q_prog * frontSoftness * 0.02, 0.0, 1.0);
    q_front = q_front * q_front * (3.0 - 2.0 * q_front);
    float q_theta = q_front * 3.14159265 * twistTurns * 2.0;
    float q_cos = cos(q_theta);
    float q_sin = sin(q_theta);
    float q_persp = 1.0 + perspectiveAmt * 0.01 * q_sin * 0.6;
    float q_half = 0.5 * ribbonScale * 0.01 * abs(q_cos) * q_persp;
    float q_soft = tr_soft();
    float q_mask = 1.0 - smoothstep(q_half - q_soft, q_half + q_soft,
                                    abs(q_s));
    float q_s_src = q_s / max(q_cos * q_persp, 0.02)
                  * ribbonScale * 0.01;
    if (q_cos < 0.0) q_s_src = q_s / min(q_cos * q_persp, -0.02)
                             * ribbonScale * 0.01;
    vec2 q_sp = q_axis * q_t + q_across * q_s_src;
    vec2 q_suv = center + q_sp / tr_asp();
    vec2 q_ca = fx_uv(q_across * chromaAmt) * abs(q_sin);
    vec4 q_front_c = vec4(0.0);
    vec4 q_back_c = vec4(0.0);
    int q_taps = motionBlurAmt > 0.5 ? 6 : 1;
    for (int q_i = 0; q_i < 6; ++q_i) {
        if (q_i >= q_taps) break;
        float q_f = float(q_i) / 5.0 - 0.5;
        vec2 q_o = fx_uv(q_across * motionBlurAmt * q_f) * abs(q_sin);
        vec4 q_samp;
        q_samp.r = fx_src(q_suv + q_o + q_ca).r;
        q_samp.ga = fx_src(q_suv + q_o).ga;
        q_samp.b = fx_src(q_suv + q_o - q_ca).b;
        q_front_c += q_samp;
        vec2 q_buv = q_suv + q_o;
        if (backsideFlip > 0.5) {
            vec2 q_bp = (q_buv - center) * tr_asp();
            float q_bt = dot(q_bp, q_axis);
            float q_bs = dot(q_bp, q_across);
            q_buv = center + (q_axis * q_bt - q_across * q_bs) / tr_asp();
        }
        if (backside_connected)
            q_back_c += textureLod(backside, q_buv, 0.0);
        else
            q_back_c += fx_src(q_buv);
    }
    q_front_c /= float(q_taps);
    q_back_c = q_back_c / float(q_taps) * backsideOpacity * 0.01;
    q_back_c.rgb = mix(q_back_c.rgb,
                       q_back_c.rgb * fx_lin(backsideTint.rgb) * 1.5,
                       backsideTintAmt * 0.01);
    float q_is_back = step(q_cos, 0.0);
    vec4 q_col = mix(q_front_c, q_back_c, q_is_back);
    if (shading > 0.5) {
        float q_shade = pow(abs(q_cos), shadingContrast * 0.01);
        q_col.rgb *= mix(1.0 - shadowAmt * 0.01, 1.15, q_shade);
    }
    q_col *= q_mask;
    float q_edge = clamp(1.0 - abs(abs(q_s) - q_half)
                         / max(edgeWidth / max(aurea.region.w, 1.0), 0.001),
                         0.0, 1.0) * step(0.005, q_comp);
    q_col.rgb += fx_lin(highlightColor.rgb) * edgeHighlight * 0.01
               * q_edge * abs(q_sin);
    q_col.a = max(q_col.a, q_edge * edgeHighlight * 0.01
                           * abs(q_sin) * 0.6);
    return tr_finish(q_col, q_edge);
}
""")],
    200)

# ---------------------------------------------------------------- WarpoMatic
WARPO_PASS1 = r"""
vec4 ob_reveal(vec2 q_uv) {
    if (layerToReveal_connected) return textureLod(layerToReveal, q_uv, 0.0);
    return fx_src(q_uv);
}
float ob_reactor(vec2 q_uv) {
    vec4 q_s = fx_src(q_uv);
    vec4 q_r = ob_reveal(q_uv);
    float q_ls = fx_luma(q_s.rgb);
    float q_lr = fx_luma(q_r.rgb);
    int q_m = int(floor(reactor + 0.5));
    if (q_m == 0) return q_ls;
    if (q_m == 2) return clamp(abs(q_ls - q_lr) * 1.8, 0.0, 1.0);
    vec2 q_e = fx_uv(vec2(localRadius));
    float q_mean = (fx_luma(fx_src(q_uv + vec2(q_e.x, 0.0)).rgb)
                  + fx_luma(fx_src(q_uv - vec2(q_e.x, 0.0)).rgb)
                  + fx_luma(fx_src(q_uv + vec2(0.0, q_e.y)).rgb)
                  + fx_luma(fx_src(q_uv - vec2(0.0, q_e.y)).rgb)) * 0.25;
    if (q_m == 1) return clamp(abs(q_ls - q_mean) * 2.6, 0.0, 1.0);
    float q_gx = fx_luma(fx_src(q_uv + vec2(q_e.x, 0.0)).rgb)
               - fx_luma(fx_src(q_uv - vec2(q_e.x, 0.0)).rgb);
    float q_gy = fx_luma(fx_src(q_uv + vec2(0.0, q_e.y)).rgb)
               - fx_luma(fx_src(q_uv - vec2(0.0, q_e.y)).rgb);
    return clamp(length(vec2(q_gx, q_gy)) * 2.2, 0.0, 1.0);
}
vec4 aurea_main(vec2 uv) {
    float q_r = max(smoothness * 1.6, 0.0);
    int q_taps = ob_taps(quality);
    vec4 q_sum = vec4(0.0); float q_wsum = 0.0;
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5) / float(q_taps);
        float q_a = float(q_i) * 2.39996323 + seed * 0.01;
        float q_w = exp(-2.4 * q_t);
        vec2 q_o = fx_uv(vec2(cos(q_a), sin(q_a)) * q_r * sqrt(q_t));
        q_sum += vec4(ob_reactor(uv + q_o), fx_src(uv + q_o).a,
                      fx_luma(fx_src(uv + q_o).rgb), 1.0) * q_w;
        q_wsum += q_w;
    }
    vec4 q_blur = q_sum / max(q_wsum, 1e-5);
    float q_m = clamp(q_r / 8.0, 0.0, 1.0);
    return vec4(mix(ob_reactor(uv), q_blur.x, q_m),
                mix(fx_src(uv).a, q_blur.y, q_m),
                mix(fx_luma(fx_src(uv).rgb), q_blur.z, q_m), 1.0);
}
"""

WARPO = plug(
    "warpomatic", "CC WarpoMatic", "CC Transition",
    "Transitions to the reveal layer in the order of a reactor map of "
    "the two layers, warping both images as they morph.",
    [
        F("completion", "Completion (%)", 45, 0, 100),
        LAYER("layerToReveal", "Layer to Reveal"),
        E("reactor", "Reactor",
          ["Brightness", "Contrast Differences",
           "Brightness Differences", "Local Differences"], 0),
        F("smoothness", "Smoothness", 6, 0, 100),
        F("warpAmount", "Warp Amount", 40, -400, 400),
        E("warpDirection", "Warp Direction",
          ["Joint", "Opposing", "Twisting"], 0),
        F("blendSpan", "Blend Span", 20, 1, 100),
        # extensions
        F("warpScale", "Warp Scale (%)", 100, 10, 400),
        P("twistCenter", "Twist Center", [0.5, 0.5]),
        E("blendCurve", "Blend Curve", ["Linear", "Smooth", "Sharp"], 1),
        F("chromaAmt", "Chromatic Aberration (px)", 3, 0, 60),
        F("displacementNoise", "Displacement Noise (px)", 0, 0, 200),
        C("revealTint", "Reveal Tint", "#FFFFFF"),
        F("revealTintAmt", "Reveal Tint Amount (%)", 0, 0, 100),
        C("sourceTint", "Source Tint", "#FFFFFF"),
        F("sourceTintAmt", "Source Tint Amount (%)", 0, 0, 100),
        F("contrastBoost", "Reactor Contrast (%)", 100, 10, 400),
        A("gradientDirection", "Gradient Direction", 90),
        F("localRadius", "Local Radius (px)", 14, 1, 120),
        B("invertReactor", "Invert Reactor"),
        F("meltAmt", "Melt Amount (px)", 0, 0, 200),
        F("swirlAmt", "Swirl Amount (deg)", 0, -360, 360),
        F("revealOpacity", "Reveal Opacity (%)", 100, 0, 100),
    ] + std(soft=2.0),
    [
        preset("Default"),
        preset("Morph Starts", completion=16),
        preset("Morph Ends", completion=84),
        preset("Liquid Morph", completion=50, reactor=2, warpAmount=95,
               smoothness=22),
        preset("Twisting Warp", completion=52, warpDirection=2,
               warpAmount=75),
        preset("Opposing Pull", completion=48, warpDirection=1,
               warpAmount=85),
        preset("Contrast Reactor", completion=50, reactor=1,
               smoothness=14, blendSpan=35),
        preset("Local Detail Morph", completion=46, reactor=3,
               localRadius=26, warpAmount=60),
        preset("Self Warp", completion=45, warpAmount=-70, blendSpan=60),
        preset("Inverted Reactor", completion=50, invertReactor=True),
        preset("Melting Morph", completion=55, meltAmt=80,
               smoothness=30, warpAmount=55),
        preset("Swirl Morph", completion=52, swirlAmt=110,
               warpDirection=2),
        preset("Prism Morph", completion=48, chromaAmt=16,
               displacementNoise=45, seed=11),
        preset("Tinted Morph", completion=50,
               sourceTint="#FFB37A", sourceTintAmt=40,
               revealTint="#8FC7FF", revealTintAmt=40),
    ],
    [(0.5, TR + WARPO_PASS1),
     (1.0, TR + r"""
vec4 aurea_main(vec2 uv) {
    float q_f = textureLod(fxa, uv, 0.0).x;
    q_f = (q_f - 0.5) * contrastBoost * 0.01 + 0.5;
    if (invertReactor > 0.5) q_f = 1.0 - q_f;
    q_f = tr_field(uv, q_f);
    float q_th = tr_comp(completion);
    float q_span = max(blendSpan * 0.005 + tr_soft(), 0.004);
    float q_t = clamp((q_f - (q_th - q_span)) / (2.0 * q_span), 0.0, 1.0);
    int q_cv = int(floor(blendCurve + 0.5));
    float q_keep = q_t;
    if (q_cv == 1) q_keep = q_t * q_t * (3.0 - 2.0 * q_t);
    else if (q_cv == 2) q_keep = pow(q_t, 2.4);
    float q_edge = tr_band(q_f, q_th);
    float q_env = sin(3.14159265 * q_keep);
    vec2 q_e = fx_uv(vec2(4.0));
    vec2 q_grad = vec2(textureLod(fxa, uv + vec2(q_e.x, 0.0), 0.0).x
                     - textureLod(fxa, uv - vec2(q_e.x, 0.0), 0.0).x,
                       textureLod(fxa, uv + vec2(0.0, q_e.y), 0.0).x
                     - textureLod(fxa, uv - vec2(0.0, q_e.y), 0.0).x);
    vec2 q_warp = q_grad * warpAmount * 0.006 * warpScale * 0.01 * q_env;
    q_warp += fx_uv(fx_dir(gradientDirection) * meltAmt) * q_env
            * q_edge;
    vec2 q_n = vec2(fx_noise(uv * noiseScale + seed),
                    fx_noise(uv * noiseScale + seed + 31.7)) - 0.5;
    q_warp += fx_uv(q_n * displacementNoise) * q_env;
    vec2 q_sp = (uv - twistCenter) * tr_asp();
    float q_sw = radians(swirlAmt) * q_env
               * exp(-dot(q_sp, q_sp) * 2.2);
    vec2 q_base = twistCenter + fx_rot(uv - twistCenter, q_sw);
    vec2 q_src_off = q_warp;
    vec2 q_rev_off = q_warp;
    int q_wd = int(floor(warpDirection + 0.5));
    if (q_wd == 1) q_rev_off = -q_warp;
    else if (q_wd == 2) {
        q_src_off = vec2(-q_warp.y, q_warp.x);
        q_rev_off = vec2(q_warp.y, -q_warp.x);
    }
    vec2 q_ca = fx_uv(vec2(chromaAmt, 0.0)) * q_env;
    vec4 q_src;
    q_src.r = fx_src(q_base + q_src_off + q_ca).r;
    q_src.ga = fx_src(q_base + q_src_off).ga;
    q_src.b = fx_src(q_base + q_src_off - q_ca).b;
    q_src.rgb = mix(q_src.rgb, q_src.rgb * fx_lin(sourceTint.rgb) * 1.5,
                    sourceTintAmt * 0.01 * q_env);
    vec4 q_rev = vec4(0.0);
    if (layerToReveal_connected) {
        q_rev = textureLod(layerToReveal, q_base + q_rev_off, 0.0)
              * revealOpacity * 0.01;
        q_rev.rgb = mix(q_rev.rgb,
                        q_rev.rgb * fx_lin(revealTint.rgb) * 1.5,
                        revealTintAmt * 0.01 * q_env);
    }
    vec4 q_col = mix(q_rev, q_src, q_keep);
    return tr_finish(q_col, q_edge);
}
""")],
    160)

PLUGINS = [GLASS, GRID, IMAGE, JAWS, LIGHT, LINE, RADIAL, SCALE, STAR,
           THREADS, TWISTER, WARPO]
