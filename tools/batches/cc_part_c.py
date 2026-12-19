#!/usr/bin/env python3
"""CC rebuild part C: Blobbylize, Block Load, Burn Film, Glass, HexTile,
Kaleida, Light Burst 2.5, Light Rays, Light Sweep, Mr. Smoothie, Plastic,
RepeTile. Original controls first (Adobe/Cycore documented names, order,
ranges, defaults; promo default where the original default is identity,
noted per effect), then extensions; common finish appended by plug().
Research: docs/research/cc_part_c.md. Own maths throughout."""
from claude_cycore_common import plug, preset, F, I, B, E, C, P, A  # noqa: F401

SEED = lambda: I("seed", "Random Seed", 1, 0, 9999)  # noqa: E731
QUALITY = lambda: E("quality", "Quality",  # noqa: E731
                    ["Fast (16 taps)", "Medium (32 taps)",
                     "High (48 taps)", "Ultra (64 taps)"], 1)
VIEW = lambda opts: E("viewMode", "View", opts, 0)  # noqa: E731
PROP8 = ["Red", "Green", "Blue", "Alpha", "Luminance", "Hue", "Lightness",
         "Saturation"]
PROP6 = ["Red", "Green", "Blue", "Alpha", "Luminance", "Lightness"]


def LAYER(i, label):
    return {"id": i, "type": "layerImage", "label": label}


# ---- shared GLSL (own code) -------------------------------------------------
PROP_GLSL = r"""
float ob_property(vec4 q_premul, float q_mode) {
    vec4 q_c = fx_straight(q_premul);
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 0) return q_c.r;
    if (q_m == 1) return q_c.g;
    if (q_m == 2) return q_c.b;
    if (q_m == 3) return q_c.a;
    if (q_m == 4) return fx_luma(q_c.rgb);
    vec3 q_hsv = fx_rgb2hsv(clamp(q_c.rgb, vec3(0.0), vec3(1.0)));
    if (q_m == 5) return q_hsv.x;
    if (q_m == 6) return (max(max(q_c.r, q_c.g), q_c.b)
                        + min(min(q_c.r, q_c.g), q_c.b)) * 0.5;
    return q_hsv.y;
}
float ob_prop6(vec4 q_premul, float q_mode) {
    // 6-entry menu: Red Green Blue Alpha Luminance Lightness
    float q_m = q_mode;
    if (q_m > 4.5) q_m = 6.0;
    return ob_property(q_premul, q_m);
}
"""

# Height-field pass: disc-blurred property of the map layer (or source).
# Stores vec4(height, alpha, luma, 1). q_map_expr filled per plugin.
def height_pass(map_id, prop_expr, soft_expr, extra=""):
    return 0.5, PROP_GLSL + r"""
vec4 ob_map(vec2 q_uv) {
    if (MAPID_connected) return textureLod(MAPID, q_uv, 0.0);
    return fx_src(q_uv);
}
vec4 aurea_main(vec2 uv) {
    EXTRA
    float q_r = max(SOFT, 0.0);
    int q_taps = ob_taps(quality);
    vec4 q_sum = vec4(0.0); float q_wsum = 0.0;
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5) / float(q_taps);
        float q_a = float(q_i) * 2.39996323 + seed * 0.01;
        float q_rad = q_r * sqrt(q_t);
        float q_w = exp(-2.4 * q_t);
        vec2 q_o = fx_uv(vec2(cos(q_a), sin(q_a)) * q_rad);
        vec4 q_s = ob_map(uv + q_o);
        float q_h = PROP;
        q_sum += vec4(q_h, q_s.a, fx_luma(q_s.rgb), 1.0) * q_w;
        q_wsum += q_w;
    }
    vec4 q_c = ob_map(uv);
    vec4 q_blur = q_sum / max(q_wsum, 1e-5);
    float q_hc = PROP_C;
    float q_mixv = clamp(q_r / 6.0, 0.0, 1.0);
    return vec4(mix(q_hc, q_blur.x, q_mixv),
                mix(q_c.a, q_blur.y, q_mixv),
                mix(fx_luma(q_c.rgb), q_blur.z, q_mixv), 1.0);
}
""".replace("MAPID", map_id).replace("SOFT", soft_expr) \
   .replace("PROP_C", prop_expr.replace("q_s", "q_c")) \
   .replace("PROP", prop_expr).replace("EXTRA", extra)


SURF_GLSL = r"""
vec3 ob_light_dir(vec2 q_uv, float q_using, float q_type, vec2 q_pos,
                  float q_height, float q_dir) {
    vec3 q_l;
    if (q_type > 0.5 || q_using > 0.5) {
        vec2 q_d = (q_pos - q_uv) * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
        q_l = normalize(vec3(q_d * 1.6, max(q_height, 4.0) * 0.012));
    } else {
        vec2 q_d = fx_dir(q_dir);
        q_l = normalize(vec3(q_d * sqrt(max(1.0 - pow(clamp(q_height * 0.01, -1.0, 1.0), 2.0), 0.02)),
                             clamp(q_height * 0.01, -0.95, 1.0)));
    }
    return q_l;
}
float ob_spec(vec3 q_n, vec3 q_l, float q_rough) {
    vec3 q_h = normalize(q_l + vec3(0.0, 0.0, 1.0));
    float q_exp = clamp(1.6 / (q_rough + 0.015), 4.0, 240.0);
    return pow(max(dot(q_n, q_h), 0.0), q_exp);
}
vec2 ob_grad(vec2 q_uv, float q_eps_px) {
    vec2 q_e = fx_uv(vec2(q_eps_px));
    float q_x = textureLod(fxa, q_uv + vec2(q_e.x, 0.0), 0.0).x
              - textureLod(fxa, q_uv - vec2(q_e.x, 0.0), 0.0).x;
    float q_y = textureLod(fxa, q_uv + vec2(0.0, q_e.y), 0.0).x
              - textureLod(fxa, q_uv - vec2(0.0, q_e.y), 0.0).x;
    return vec2(q_x, q_y) / max(2.0 * q_eps_px, 0.001);
}
"""

LIGHT_PARAMS = lambda amb, dif, spec, rough, metal: [  # noqa: E731
    E("lightUsing", "Using", ["Effect Light", "AE Lights"], 0),
    F("lightIntensity", "Light Intensity", 100, 0, 400),
    C("lightColor", "Light Color", "#FFFFFF"),
    E("lightType", "Light Type", ["Distant Light", "Point Light"], 0),
    F("lightHeight", "Light Height", 50, -100, 100),
    P("lightPosition", "Light Position", [0.25, 0.25]),
    A("lightDirection", "Light Direction", -45),
    F("ambient", "Ambient", amb, 0, 200),
    F("diffuse", "Diffuse", dif, 0, 200),
    F("specular", "Specular", spec, 0, 200),
    F("roughness", "Roughness", rough, 0.001, 0.5),
    F("metal", "Metal", metal, 0, 100),
]

PLUGINS = []

# ============================ CC Blobbylize ============================
# Original Softness default 6 / Cut Away 0 reads nearly flat on text;
# promo defaults Softness 20, Cut Away 10 (liquid-chrome tutorial look).
PLUGINS.append(plug(
    "blobbylize", "CC Blobbylize", "CC Distort",
    "Melts the layer into shiny liquid blobs shaped by a property of the blob layer, lit like liquid metal.",
    [LAYER("blobLayer", "Blob Layer"),
     E("property", "Property", PROP8, 3),
     F("softness", "Softness", 20, 0, 200),
     F("cutAway", "Cut Away", 10, 0, 100)] + LIGHT_PARAMS(20, 70, 40, 0.05, 100) + [
     F("refraction", "Refraction (%)", 55, 0, 300),
     F("blobHeight", "Blob Height (%)", 100, -200, 300),
     F("cutSoftness", "Cut Softness (%)", 18, 0, 100),
     F("invertProperty", "Invert Property (%)", 0, 0, 100),
     F("propertyGamma", "Property Gamma", 1.0, 0.2, 3),
     F("propertyContrast", "Property Contrast (%)", 100, 0, 300),
     F("fresnelAmount", "Fresnel Rim (%)", 45, 0, 200),
     C("envColor", "Environment Color", "#BFD8FF"),
     F("envReflection", "Environment Reflection (%)", 55, 0, 200),
     F("dispersion", "Dispersion (px)", 2, 0, 40),
     F("edgeGlow", "Edge Glow (%)", 12, 0, 200),
     F("shadowAmount", "Inner Shadow (%)", 35, 0, 100),
     F("lightFalloff", "Point Light Falloff (%)", 40, 0, 100),
     F("wobbleAmount", "Wobble Animation (%)", 0, 0, 100),
     F("wobbleSpeed", "Wobble Speed (Hz)", 0.6, 0, 5),
     F("wobbleScale", "Wobble Scale (%)", 35, 1, 200),
     B("keepSourceAlpha", "Keep Source Alpha", False),
     SEED(), QUALITY(),
     VIEW(["Result", "Height Map", "Normals", "Blob Matte"])],
    [preset("Default"),
     preset("Liquid Chrome", softness=32, cutAway=16, metal=100, roughness=0.03, specular=70, envReflection=85),
     preset("Jelly Drops", softness=45, cutAway=24, metal=0, roughness=0.22, diffuse=95, refraction=90, fresnelAmount=80),
     preset("Mercury Pool", softness=26, cutAway=6, metal=100, roughness=0.015, ambient=8, envColor="#8FA8C8"),
     preset("Glossy Paint", softness=14, cutAway=4, metal=10, roughness=0.09, specular=85, diffuse=80),
     preset("Oil Slick", softness=38, cutAway=18, dispersion=10, envColor="#FF9AD5", metal=80, fresnelAmount=110),
     preset("Frozen Blob", softness=10, cutAway=30, metal=20, roughness=0.35, envColor="#DFF2FF", diffuse=60),
     preset("Point Lit Goo", lightType=1, lightPosition=[0.72, 0.22], softness=30, cutAway=14, specular=90),
     preset("Wobbling Slime", wobbleAmount=55, wobbleSpeed=1.1, softness=34, cutAway=20, metal=0, roughness=0.18),
     preset("Thin Film", softness=8, cutAway=42, cutSoftness=35, refraction=120, dispersion=6, metal=60),
     preset("Dark Chrome", ambient=4, diffuse=35, envColor="#3A4A66", metal=100, roughness=0.04, edgeGlow=30),
     preset("Candy Gloss", metal=0, roughness=0.06, specular=110, diffuse=100, envColor="#FFE3F2", fresnelAmount=70),
     preset("Luminance Melt", property=4, softness=28, cutAway=12, propertyContrast=140),
     preset("Hue Blobs", property=5, softness=24, cutAway=8, metal=40, dispersion=5)],
    [height_pass("blobLayer", "ob_property(q_s, property)", "softness"),
     (1.0, SURF_GLSL + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_hv = textureLod(fxa, uv, 0.0);
    float q_h = q_hv.x;
    q_h = mix(q_h, 1.0 - q_h, invertProperty * 0.01);
    q_h = pow(clamp(q_h, 0.0, 1.0), propertyGamma);
    q_h = clamp((q_h - 0.5) * propertyContrast * 0.01 + 0.5, 0.0, 1.0);
    float q_cut = cutAway * 0.01;
    float q_soft = max(cutSoftness * 0.01, 0.004);
    float q_matte = smoothstep(q_cut - q_soft, q_cut + q_soft, q_h);
    float q_dome = sqrt(clamp((q_h - q_cut) / max(1.0 - q_cut, 0.05), 0.0, 1.0));
    vec2 q_g = ob_grad(uv, max(softness * 0.35, 1.5));
    if (wobbleAmount > 0.5) {
        float q_t = aurea.time.x * wobbleSpeed * 6.2831853;
        vec2 q_wp = fx_px(uv) * (wobbleScale * 0.004) + vec2(seed * 0.13);
        q_g += vec2(fx_noise(q_wp + vec2(0.0, q_t * 0.16)),
                    fx_noise(q_wp + vec2(31.7, -q_t * 0.13))) - vec2(0.5);
        q_g *= 1.0 + wobbleAmount * 0.01;
    }
    vec3 q_n = normalize(vec3(-q_g * blobHeight * 1.9, 1.0));
    if (viewMode > 2.5) return fx_out(vec4(vec3(q_matte), 1.0));
    if (viewMode > 1.5) return fx_out(vec4(q_n * 0.5 + 0.5, 1.0));
    if (viewMode > 0.5) return fx_out(vec4(vec3(q_h), 1.0));
    vec2 q_off = fx_uv(q_g * refraction * 0.55);
    vec2 q_disp = fx_uv(vec2(dispersion) * q_g * 2.0);
    vec4 q_src = fx_src(uv - q_off);
    vec3 q_albedo = fx_straight(q_src).rgb;
    q_albedo.r = fx_straight(fx_src(uv - q_off - q_disp)).r;
    q_albedo.b = fx_straight(fx_src(uv - q_off + q_disp)).b;
    vec3 q_l = ob_light_dir(uv, lightUsing, lightType, lightPosition,
                            lightHeight, lightDirection);
    float q_fall = 1.0;
    if (lightType > 0.5 || lightUsing > 0.5)
        q_fall = 1.0 / (1.0 + lightFalloff * 0.05
                        * pow(length((lightPosition - uv) * 2.0), 2.0));
    float q_ndl = max(dot(q_n, q_l), 0.0);
    float q_spec = ob_spec(q_n, q_l, roughness);
    float q_metal = metal * 0.01;
    vec3 q_env = envColor.rgb * (0.35 + 0.65 * clamp(q_n.y * -0.5 + 0.5, 0.0, 1.0))
               * (envReflection * 0.01);
    float q_fres = pow(1.0 - clamp(q_n.z, 0.0, 1.0), 3.0) * fresnelAmount * 0.01;
    vec3 q_col = q_albedo * (ambient * 0.01
                 + diffuse * 0.01 * q_ndl * (1.0 - q_metal * 0.75)
                 * lightColor.rgb * lightIntensity * 0.01 * q_fall);
    q_col += mix(lightColor.rgb, q_albedo * 1.6 + vec3(0.25), q_metal)
           * q_spec * specular * 0.01 * lightIntensity * 0.01 * q_fall;
    q_col += q_env * mix(vec3(0.4), q_albedo + vec3(0.35), q_metal) * q_dome;
    q_col += envColor.rgb * q_fres;
    q_col *= 1.0 - shadowAmount * 0.01 * (1.0 - q_dome) * q_matte;
    q_col += lightColor.rgb * edgeGlow * 0.01
           * smoothstep(0.45, 0.0, abs(q_matte - 0.5)) * q_spec;
    float q_a = keepSourceAlpha > 0.5 ? fx_src(uv).a : q_matte * max(q_hv.y, q_matte);
    q_a = clamp(q_a, 0.0, 1.0);
    return fx_out(vec4(max(q_col, vec3(0.0)), q_a));
}
""")],
    96))

# ============================ CC Block Load ============================
# Progressive-scan load (like an old interlaced image download): Completion
# sweeps refinement scans from coarse blocks to full detail. Original
# Completion default 0 = blank/cleared; promo default 45.
PLUGINS.append(plug(
    "block-load", "CC Block Load", "CC Stylize",
    "Loads the layer in progressive refinement scans, from coarse blocks down to full detail like an old image download.",
    [F("completion", "Completion", 45, 0, 100),
     I("scans", "Scans", 5, 1, 16),
     B("startCleared", "Start Cleared", True),
     B("bilinear", "Bilinear", False),
     E("scanDirection", "Scan Direction",
       ["Top to Bottom", "Bottom to Top", "Left to Right", "Right to Left",
        "Center Out", "Edges In", "Random Blocks", "Luminance Order"], 0),
     F("blockAspect", "Block Aspect (%)", 100, 10, 400),
     F("smoothing", "Level Smoothing (%)", 35, 0, 100),
     F("gridAmount", "Block Grid (%)", 0, 0, 100),
     C("gridColor", "Grid Color", "#101418"),
     F("gridWidth", "Grid Width (px)", 1, 0, 8),
     F("scanlineAmount", "Scanlines (%)", 0, 0, 100),
     F("scanlineScale", "Scanline Scale (px)", 3, 1, 32),
     F("jitterAmount", "Block Jitter (%)", 0, 0, 100),
     F("blockHueShift", "Per-Block Hue Shift (deg)", 0, 0, 180),
     F("posterizeLevels", "Posterize Levels", 0, 0, 32),
     F("edgeGlow", "Scan Front Glow (%)", 18, 0, 200),
     C("frontColor", "Scan Front Color", "#7FD4FF"),
     B("showProgress", "Show Progress Bar", False),
     C("progressColor", "Progress Color", "#38E08A"),
     F("progressHeight", "Progress Bar Height (px)", 6, 1, 64),
     E("backgroundMode", "Unloaded Area",
       ["Transparent", "Background Color", "Coarse Preview", "Checker"], 0),
     C("backgroundColor", "Background Color", "#0B0E14"),
     F("flickerAmount", "Flicker (%)", 0, 0, 100),
     F("flickerSpeed", "Flicker Speed (Hz)", 9, 0, 30),
     F("chromaSplit", "Chroma Split (px)", 0, 0, 32),
     B("preserveAlpha", "Preserve Alpha", True),
     F("minBlock", "Minimum Block (px)", 1, 1, 64),
     F("maxBlock", "Maximum Block (px)", 256, 8, 1024),
     F("blockOpacity", "Block Opacity (%)", 100, 0, 100),
     F("frontWidth", "Scan Front Width (%)", 50, 1, 200),
     F("colorDrift", "Color Drift (%)", 0, 0, 100),
     SEED(), QUALITY(),
     VIEW(["Result", "Scan Map", "Block Grid Only", "Source"])],
    [preset("Default"),
     preset("Dial-Up 1998", completion=32, scans=7, scanlineAmount=35, flickerAmount=18, showProgress=True),
     preset("Pixel Art", completion=0, scans=3, startCleared=False, gridAmount=55, posterizeLevels=8),
     preset("Quick Refine", completion=68, scans=3, bilinear=True, smoothing=70),
     preset("Random Decode", scanDirection=6, completion=55, scans=6, jitterAmount=30, blockHueShift=40),
     preset("Center Reveal", scanDirection=4, completion=50, scans=6, edgeGlow=60),
     preset("Luminance Load", scanDirection=7, completion=48, scans=5, backgroundMode=2),
     preset("CRT Scan", scanlineAmount=60, scanlineScale=2, chromaSplit=3, completion=58, scans=8),
     preset("Chunky Blocks", completion=22, scans=4, minBlock=8, gridAmount=40, gridWidth=2),
     preset("Soft Bilinear", bilinear=True, smoothing=90, completion=52, scans=6),
     preset("Glitch Load", jitterAmount=65, chromaSplit=8, blockHueShift=90, flickerAmount=35, completion=44),
     preset("Dark Terminal", backgroundMode=1, backgroundColor="#03140A", gridAmount=30, gridColor="#0E3A22", frontColor="#38E08A", showProgress=True, completion=62),
     preset("Checker Waiting", backgroundMode=3, completion=18, scans=5, edgeGlow=40),
     preset("Nearly There", completion=92, scans=9, bilinear=True, edgeGlow=25)],
    [(1.0, r"""
vec4 ob_block_sample(vec2 q_uv, float q_block_px, float q_bilinear) {
    vec2 q_px = fx_px(q_uv);
    vec2 q_cell = vec2(q_block_px * blockAspect * 0.01, q_block_px);
    vec2 q_center = (floor(q_px / q_cell) + 0.5) * q_cell;
    vec2 q_cuv = fx_uv(q_center);
    vec4 q_avg = fx_blur_src(q_cuv, q_block_px * 0.42, ob_taps(quality));
    if (q_bilinear > 0.5) {
        vec4 q_soft = fx_blur_src(q_uv, q_block_px * 0.5, 16);
        q_avg = mix(q_avg, q_soft, 0.65);
    }
    return q_avg;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_src(uv);
    if (viewMode > 2.5) return q_src;
    float q_p = clamp(completion * 0.01, 0.0, 1.0);
    float q_total = q_p * float(scans);
    float q_scan = floor(min(q_total, float(scans) - 0.001));
    float q_frac = fract(q_total);
    if (q_p >= 0.999) { q_scan = float(scans); q_frac = 1.0; }
    // sweep coordinate for the chosen reveal order
    vec2 q_px = fx_px(uv);
    float q_sweep = uv.y;
    int q_dir = int(floor(scanDirection + 0.5));
    if (q_dir == 1) q_sweep = 1.0 - uv.y;
    else if (q_dir == 2) q_sweep = uv.x;
    else if (q_dir == 3) q_sweep = 1.0 - uv.x;
    else if (q_dir == 4) q_sweep = length(uv - vec2(0.5)) * 1.4142;
    else if (q_dir == 5) q_sweep = 1.0 - length(uv - vec2(0.5)) * 1.4142;
    else if (q_dir == 6) q_sweep = fx_hash(floor(q_px / 24.0) + vec2(seed * 0.37));
    else if (q_dir == 7) q_sweep = 1.0 - fx_luma(q_src.rgb);
    float q_soft_edge = max(smoothing * 0.002, 0.001);
    float q_refined = smoothstep(q_frac + q_soft_edge, q_frac - q_soft_edge,
                                 q_sweep);
    if (q_p <= 0.001) q_refined = 0.0;
    if (q_p >= 0.999) q_refined = 1.0;
    float q_exp_coarse = float(scans) - q_scan;
    float q_block_coarse = clamp(pow(2.0, q_exp_coarse), minBlock, maxBlock);
    float q_block_fine = clamp(pow(2.0, q_exp_coarse - 1.0), minBlock, maxBlock);
    if (q_scan >= float(scans)) { q_block_coarse = 1.0; q_block_fine = 1.0; }
    vec2 q_juv = uv;
    if (jitterAmount > 0.5) {
        vec2 q_cell = floor(q_px / max(q_block_coarse, 2.0));
        vec2 q_j = fx_hash2(q_cell + vec2(seed)) - vec2(0.5);
        q_juv += fx_uv(q_j * jitterAmount * 0.35);
    }
    float q_bi = bilinear > 0.5 ? 1.0 : 0.0;
    vec4 q_coarse = ob_block_sample(q_juv, q_block_coarse, q_bi);
    vec4 q_fine = ob_block_sample(q_juv, q_block_fine, q_bi);
    vec4 q_col = mix(q_coarse, q_fine, q_refined);
    if (chromaSplit > 0.1) {
        vec2 q_o = fx_uv(vec2(chromaSplit, 0.0));
        q_col.r = ob_block_sample(q_juv + q_o, q_block_fine, q_bi).r;
        q_col.b = ob_block_sample(q_juv - q_o, q_block_fine, q_bi).b;
    }
    // unloaded area before the first scan completes
    float q_loaded = 1.0;
    if (startCleared > 0.5 && q_scan < 0.5) q_loaded = q_refined;
    if (q_p >= 0.999) q_loaded = 1.0;
    vec4 q_straight = fx_straight(q_col);
    if (blockHueShift > 0.5) {
        vec2 q_cell = floor(q_px / max(q_block_fine, 2.0));
        float q_h = (fx_hash(q_cell + vec2(seed * 1.7)) - 0.5)
                  * blockHueShift / 360.0;
        q_straight.rgb = ob_hue(q_straight.rgb, q_h * 6.2831853);
    }
    if (posterizeLevels > 1.5) {
        float q_lv = posterizeLevels;
        q_straight.rgb = floor(clamp(q_straight.rgb, vec3(0.0), vec3(1.0))
                               * q_lv) / max(q_lv - 1.0, 1.0);
    }
    if (backgroundMode > 0.5 && q_loaded < 0.999) {
        vec3 q_bg = backgroundColor.rgb;
        if (backgroundMode > 2.5) {
            float q_chk = mod(floor(q_px.x / 16.0) + floor(q_px.y / 16.0), 2.0);
            q_bg = mix(vec3(0.08), vec3(0.22), q_chk);
        } else if (backgroundMode > 1.5) {
            q_bg = fx_straight(q_coarse).rgb * 0.55;
        }
        q_straight.rgb = mix(q_bg, q_straight.rgb, q_loaded);
        q_straight.a = mix(1.0, q_straight.a, q_loaded);
    }
    float q_alpha = preserveAlpha > 0.5 ? q_col.a : max(q_col.a, q_loaded);
    if (backgroundMode > 0.5) q_alpha = max(q_alpha, 1.0 - q_loaded);
    if (startCleared > 0.5 && backgroundMode < 0.5) q_alpha *= q_loaded;
    // scan front glow
    float q_front = exp(-abs(q_sweep - q_frac) * 4500.0 / max(frontWidth, 1.0))
                  * step(0.001, q_p) * step(q_p, 0.999);
    q_straight.rgb += frontColor.rgb * q_front * edgeGlow * 0.01;
    // block grid
    vec2 q_cell_px = vec2(q_block_fine * blockAspect * 0.01, q_block_fine);
    vec2 q_in_cell = mod(q_px, q_cell_px);
    float q_grid_d = min(min(q_in_cell.x, q_cell_px.x - q_in_cell.x),
                         min(q_in_cell.y, q_cell_px.y - q_in_cell.y));
    float q_grid = (1.0 - smoothstep(gridWidth, gridWidth + 1.0, q_grid_d))
                 * gridAmount * 0.01;
    q_straight.rgb = mix(q_straight.rgb, gridColor.rgb, q_grid);
    if (scanlineAmount > 0.5) {
        float q_sl = 0.5 + 0.5 * sin(q_px.y / max(scanlineScale, 0.5)
                                      * 6.2831853);
        q_straight.rgb *= 1.0 - scanlineAmount * 0.01 * q_sl * 0.55;
    }
    if (flickerAmount > 0.5) {
        float q_fl = fx_hash(vec2(floor(aurea.time.x * flickerSpeed * 4.0),
                                  seed));
        q_straight.rgb *= 1.0 - flickerAmount * 0.01 * q_fl * 0.6;
    }
    if (showProgress > 0.5) {
        float q_bar_y = aurea.region.w - progressHeight;
        if (q_px.y > q_bar_y) {
            vec3 q_bar = mix(vec3(0.05), progressColor.rgb,
                             step(uv.x, q_p));
            q_straight.rgb = q_bar;
            q_alpha = 1.0;
        }
    }
    if (viewMode > 1.5) return fx_out(vec4(gridColor.rgb + vec3(q_grid), 1.0));
    if (viewMode > 0.5)
        return fx_out(vec4(vec3(q_refined, q_loaded, q_front), 1.0));
    q_straight.rgb = mix(q_straight.rgb, q_straight.rgb * vec3(1.0, 0.92, 0.78), colorDrift * 0.01 * (1.0 - q_refined));
    return fx_out(vec4(max(q_straight.rgb, vec3(0.0)),
                       clamp(q_alpha * blockOpacity * 0.01, 0.0, 1.0)));
}
""")],
    0))

# ============================ CC Burn Film ============================
# Original Burn default 0 = untouched; promo default 38. Random Seed is the
# original third control, exposed as the shared `seed` param.
PLUGINS.append(plug(
    "burn-film", "CC Burn Film", "CC Stylize",
    "Burns the layer away like film stuck in a projector, with a flickering ember front, char and heat discoloration.",
    [F("burn", "Burn", 38, 0, 100),
     P("center", "Center", [0.5, 0.5]),
     SEED(),
     E("burnShape", "Burn Shape",
       ["Radial", "From Edges", "Noise Holes", "Horizontal Front",
        "Vertical Front"], 0),
     F("frontRoughness", "Front Roughness (%)", 55, 0, 200),
     F("noiseScale", "Noise Scale (%)", 60, 5, 300),
     I("noiseDetail", "Noise Detail", 5, 1, 8),
     F("edgeWidth", "Ember Edge Width (%)", 35, 0, 200),
     F("emberAmount", "Ember Glow (%)", 90, 0, 300),
     C("emberColor", "Ember Color", "#FF7A1A"),
     C("hotColor", "Hot Core Color", "#FFF3C4"),
     F("charAmount", "Char (%)", 70, 0, 100),
     C("charColor", "Char Color", "#140B06"),
     F("heatAmount", "Heat Discoloration (%)", 55, 0, 100),
     C("heatColor", "Heat Color", "#8A4A12"),
     F("smokeAmount", "Smoke (%)", 25, 0, 100),
     C("smokeColor", "Smoke Color", "#2A2622"),
     F("meltAmount", "Melt Warp (%)", 30, 0, 100),
     F("ashAmount", "Ash Speckle (%)", 20, 0, 100),
     F("flickerAmount", "Flicker (%)", 45, 0, 100),
     F("flickerSpeed", "Flicker Speed (Hz)", 11, 0, 30),
     F("evolutionSpeed", "Evolution Speed", 0, 0, 5),
     B("invertBurn", "Invert Burn", False),
     F("holeSoftness", "Hole Softness (%)", 22, 0, 100),
     F("glowSpread", "Glow Spread (px)", 14, 0, 120),
     F("emberSparks", "Ember Sparks (%)", 30, 0, 100),
     F("sparkScale", "Spark Scale (px)", 3, 1, 24),
     F("aspectStretch", "Front Aspect (%)", 100, 20, 300),
     F("seedOffset", "Seed Offset", 0, 0, 100),
     F("burnOpacity", "Burn Opacity (%)", 100, 0, 100),
     F("frontGlow", "Front Glow (%)", 35, 0, 200),
     F("charTexture", "Char Texture (%)", 40, 0, 100),
     QUALITY(),
     VIEW(["Result", "Burn Field", "Ember Only", "Source"])],
    [preset("Default"),
     preset("Stuck Frame", burn=52, emberAmount=130, flickerAmount=70, meltAmount=55),
     preset("Corner Burn", burn=34, center=[0.08, 0.1], frontRoughness=70),
     preset("Almost Gone", burn=82, charAmount=85, ashAmount=55, smokeAmount=45),
     preset("First Blister", burn=14, emberAmount=70, heatAmount=80, holeSoftness=45),
     preset("Edge Fire", burnShape=1, burn=42, emberSparks=70, smokeAmount=40),
     preset("Moth Holes", burnShape=2, burn=46, noiseScale=110, frontRoughness=85),
     preset("Projector Jam", burn=64, meltAmount=80, flickerSpeed=16, emberColor="#FFB03A"),
     preset("Cold Char", burn=48, emberAmount=25, charAmount=95, smokeAmount=60, heatAmount=20),
     preset("White Hot", burn=40, emberAmount=220, hotColor="#FFFFFF", glowSpread=34, edgeWidth=55),
     preset("Slow Smoulder", burn=28, evolutionSpeed=0.35, smokeAmount=55, flickerAmount=25),
     preset("Sweep Front", burnShape=3, burn=50, frontRoughness=40, emberSparks=50),
     preset("Inverse Reveal", invertBurn=True, burn=45, emberAmount=110),
     preset("Ash Remains", burn=74, ashAmount=85, charColor="#3A332C", emberAmount=40)],
    [(1.0, r"""
float ob_burn_field(vec2 q_uv) {
    vec2 q_aspect = vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
    vec2 q_d = (q_uv - center) * q_aspect;
    q_d.x *= 100.0 / max(aspectStretch, 1.0);
    float q_base = length(q_d) * 1.35;
    int q_shape = int(floor(burnShape + 0.5));
    if (q_shape == 1) q_base = 1.15 - max(abs(q_uv.x - 0.5),
                                           abs(q_uv.y - 0.5)) * 2.1;
    else if (q_shape == 2) q_base = 0.55;
    else if (q_shape == 3) q_base = q_uv.x * 1.25;
    else if (q_shape == 4) q_base = q_uv.y * 1.25;
    float q_t = aurea.time.x * evolutionSpeed;
    vec2 q_np = fx_px(q_uv) * (noiseScale * 0.0016)
              + vec2(seed * 0.731 + seedOffset, seed * 0.317);
    float q_n = fx_fbm(q_np + vec2(q_t * 0.35, -q_t * 0.22), int(noiseDetail));
    float q_n2 = fx_fbm(q_np * 3.1 + vec2(47.3, 9.1) - vec2(q_t * 0.5),
                        max(int(noiseDetail) - 2, 1));
    float q_field = q_base + (q_n - 0.5) * frontRoughness * 0.011
                  + (q_n2 - 0.5) * frontRoughness * 0.0035;
    if (q_shape == 2) q_field = q_base + (q_n - 0.5) * 1.5
                              * (0.35 + frontRoughness * 0.01);
    return q_field;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_src(uv);
    if (viewMode > 2.5) return q_src;
    float q_field = ob_burn_field(uv);
    float q_thr = burn * 0.01 * 1.55 - 0.08;
    if (invertBurn > 0.5) q_thr = 1.47 - q_thr;
    float q_signed = invertBurn > 0.5 ? (q_thr - q_field) : (q_field - q_thr);
    // q_signed < 0 burned away, > 0 surviving film
    float q_soft = max(holeSoftness * 0.0016, 0.0015);
    float q_alive = smoothstep(-q_soft, q_soft, q_signed);
    float q_edge_w = max(edgeWidth * 0.0011, 0.0012);
    float q_flick = 1.0 - flickerAmount * 0.01 * 0.55
        * fx_noise(vec2(floor(aurea.time.x * flickerSpeed * 3.0),
                        seed + fx_px(uv).x * 0.002));
    float q_ember = exp(-abs(q_signed) / q_edge_w) * q_flick;
    float q_hot = exp(-abs(q_signed) / (q_edge_w * 0.38)) * q_flick;
    // melt warp near the front
    vec2 q_melt_uv = uv;
    if (meltAmount > 0.5) {
        vec2 q_mp = fx_px(uv) * 0.012 + vec2(seed * 0.19);
        vec2 q_warp = vec2(fx_noise(q_mp), fx_noise(q_mp + vec2(23.7)))
                    - vec2(0.5);
        q_melt_uv += fx_uv(q_warp * meltAmount * 0.22
                           * exp(-abs(q_signed) * 7.0));
    }
    vec4 q_film = fx_src(q_melt_uv);
    vec3 q_col = fx_straight(q_film).rgb;
    float q_alpha = q_film.a * q_alive;
    // heat discoloration ahead of the front, char behind it
    float q_heat = exp(-max(q_signed, 0.0) * 9.0) * heatAmount * 0.01;
    q_col = mix(q_col, heatColor.rgb * (0.6 + fx_luma(q_col)),
                clamp(q_heat, 0.0, 0.9) * q_alive);
    float q_char = exp(-abs(q_signed + q_edge_w * 2.2) / (q_edge_w * 2.6))
                 * charAmount * 0.01;
    float q_char_tex = fx_fbm(fx_px(uv) * 0.05 + vec2(seed), 3);
    q_col = mix(q_col, charColor.rgb * (1.0 - charTexture * 0.01 * q_char_tex), clamp(q_char, 0.0, 0.95) * q_alive);
    // ash speckle in the burned region keeps a faint residue
    float q_ash_n = fx_hash(floor(fx_px(uv) / 2.0) + vec2(seed));
    float q_ash = step(0.86, q_ash_n) * ashAmount * 0.01 * (1.0 - q_alive);
    q_col = mix(q_col, vec3(0.42, 0.40, 0.38), q_ash);
    q_alpha = max(q_alpha, q_ash * q_src.a);
    // smoke drifting above charred areas
    if (smokeAmount > 0.5) {
        vec2 q_sp = fx_px(uv) * 0.006
                  + vec2(seed * 0.11, -aurea.time.x * evolutionSpeed * 0.7);
        float q_smoke = fx_fbm(q_sp, 4) * smokeAmount * 0.01
                      * exp(-abs(q_signed) * 3.2);
        q_col = mix(q_col, smokeColor.rgb, clamp(q_smoke, 0.0, 0.75));
        q_alpha = max(q_alpha, clamp(q_smoke, 0.0, 0.8) * q_src.a);
    }
    // ember glow with a small spread blur of the front mask
    float q_glow = q_ember;
    if (glowSpread > 0.5) {
        int q_taps = min(ob_taps(quality), 24);
        float q_acc = 0.0;
        for (int q_i = 0; q_i < 24; ++q_i) {
            if (q_i >= q_taps) break;
            float q_a = float(q_i) * 2.39996323;
            float q_r = glowSpread * sqrt((float(q_i) + 0.5)
                                          / float(q_taps));
            vec2 q_o = fx_uv(vec2(cos(q_a), sin(q_a)) * q_r);
            float q_f2 = ob_burn_field(uv + q_o);
            float q_s2 = invertBurn > 0.5 ? (q_thr - q_f2) : (q_f2 - q_thr);
            q_acc += exp(-abs(q_s2) / (q_edge_w * 2.0));
        }
        q_glow = max(q_glow, q_acc / float(q_taps) * 0.85);
    }
    vec3 q_fire = emberColor.rgb * q_glow + hotColor.rgb * q_hot * 1.6;
    if (emberSparks > 0.5) {
        vec2 q_cell = floor(fx_px(uv) / max(sparkScale, 0.5));
        float q_sp = step(0.965, fx_hash(q_cell
                     + vec2(seed, floor(aurea.time.x * flickerSpeed))));
        q_fire += hotColor.rgb * q_sp * emberSparks * 0.01
                * exp(-abs(q_signed) * 5.0) * 2.2;
    }
    q_col += q_fire * emberAmount * 0.01;
    q_col += emberColor.rgb * q_glow * frontGlow * 0.004;
    q_alpha = max(q_alpha, clamp(q_glow * emberAmount * 0.008, 0.0, 1.0)
                           * q_src.a);
    if (viewMode > 1.5)
        return fx_out(vec4(q_fire * emberAmount * 0.01, q_alpha));
    if (viewMode > 0.5)
        return fx_out(vec4(vec3(q_field * 0.7, q_alive, q_ember), 1.0));
    return fx_out(vec4(max(q_col, vec3(0.0)), clamp(q_alpha * burnOpacity * 0.01, 0.0, 1.0)));
}
""")],
    48))

# ============================ CC Glass ============================
PLUGINS.append(plug(
    "glass", "CC Glass", "CC Stylize",
    "Turns a bump-map property into a lit glass surface that refracts the layer beneath it.",
    [LAYER("bumpMap", "Bump Map"),
     E("property", "Property", PROP6, 4),  # promo: Alpha flat on opaque
     F("softness", "Softness", 10, 0, 200),
     F("height", "Height", 50, -100, 100),
     F("displacement", "Displacement", 100, -500, 500)] + LIGHT_PARAMS(75, 32, 26, 0.05, 100) + [
     F("ior", "Refraction Index", 1.45, 1.0, 2.5),
     F("dispersion", "Dispersion (px)", 1.5, 0, 40),
     F("fresnelAmount", "Fresnel Rim (%)", 50, 0, 200),
     C("tintColor", "Glass Tint", "#DCEEFF"),
     F("tintAmount", "Tint Amount (%)", 22, 0, 100),
     F("glassOpacity", "Glass Opacity (%)", 100, 0, 100),
     F("invertBump", "Invert Bump (%)", 0, 0, 100),
     F("bumpGamma", "Bump Gamma", 1.0, 0.2, 3),
     F("bumpContrast", "Bump Contrast (%)", 100, 0, 300),
     F("causticAmount", "Caustics (%)", 18, 0, 200),
     C("envColor", "Environment Color", "#CFE4FF"),
     F("envReflection", "Environment Reflection (%)", 40, 0, 200),
     F("edgeHighlight", "Edge Highlight (%)", 35, 0, 200),
     F("shadowAmount", "Inner Shadow (%)", 22, 0, 100),
     F("lightFalloff", "Point Light Falloff (%)", 40, 0, 100),
     F("rippleAmount", "Ripple Animation (%)", 0, 0, 100),
     F("rippleSpeed", "Ripple Speed (Hz)", 0.5, 0, 5),
     F("rippleScale", "Ripple Scale (%)", 40, 1, 200),
     SEED(), QUALITY(),
     VIEW(["Result", "Height Map", "Normals", "Refraction Only"])],
    [preset("Default"),
     preset("Thick Glass", softness=22, height=78, displacement=210, ior=1.62),
     preset("Frosted Relief", softness=5, height=28, displacement=45, roughness=0.32, specular=18),
     preset("Point Lit Pane", lightType=1, lightPosition=[0.7, 0.25], specular=80, height=60),
     preset("Stained Glass", tintColor="#FFB35C", tintAmount=65, dispersion=5, causticAmount=55),
     preset("Ice Sheet", tintColor="#BFE9FF", tintAmount=40, roughness=0.16, envColor="#E8F7FF", fresnelAmount=95),
     preset("Liquid Lens", softness=34, height=90, displacement=260, ior=1.38, rippleAmount=35, rippleSpeed=0.8),
     preset("Etched Logo", softness=3, height=35, displacement=60, edgeHighlight=90, ambient=55),
     preset("Dark Smoked", tintColor="#2A3442", tintAmount=70, ambient=30, specular=70, envReflection=70),
     preset("Prism Edge", dispersion=14, displacement=170, fresnelAmount=120, causticAmount=70),
     preset("Luminance Relief", property=4, softness=14, height=65, bumpContrast=135),
     preset("Inverted Mold", invertBump=100, height=70, displacement=150),
     preset("Candy Glass", tintColor="#FF9AD5", tintAmount=50, specular=95, roughness=0.03, envColor="#FFE3F2"),
     preset("Subtle Sheen", height=18, displacement=35, ambient=95, specular=40, tintAmount=8)],
    [height_pass("bumpMap", "ob_prop6(q_s, property)", "softness"),
     (1.0, SURF_GLSL + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_hv = textureLod(fxa, uv, 0.0);
    float q_h = mix(q_hv.x, 1.0 - q_hv.x, invertBump * 0.01);
    q_h = pow(clamp(q_h, 0.0, 1.0), bumpGamma);
    q_h = clamp((q_h - 0.5) * bumpContrast * 0.01 + 0.5, 0.0, 1.0);
    vec2 q_g = ob_grad(uv, max(softness * 0.35, 1.5));
    q_g *= (height * 0.02) * (1.0 - invertBump * 0.02);
    if (rippleAmount > 0.5) {
        float q_t = aurea.time.x * rippleSpeed * 6.2831853;
        vec2 q_rp = fx_px(uv) * (rippleScale * 0.003) + vec2(seed * 0.17);
        q_g += (vec2(fx_noise(q_rp + vec2(q_t * 0.14, 0.0)),
                     fx_noise(q_rp + vec2(19.3, -q_t * 0.12))) - vec2(0.5))
             * rippleAmount * 0.004;
    }
    vec3 q_n = normalize(vec3(-q_g * 2.4, 1.0));
    if (viewMode > 1.5 && viewMode < 2.5)
        return fx_out(vec4(q_n * 0.5 + 0.5, 1.0));
    if (viewMode > 0.5 && viewMode < 1.5)
        return fx_out(vec4(vec3(q_h), 1.0));
    float q_refr = displacement * 0.01 * (ior - 1.0) * 2.2;
    vec2 q_off = fx_uv(q_g * q_refr * 26.0);
    vec2 q_disp = fx_uv(vec2(dispersion) * q_g * 2.0);
    vec4 q_src = fx_src(uv - q_off);
    vec3 q_albedo = fx_straight(q_src).rgb;
    q_albedo.r = fx_straight(fx_src(uv - q_off - q_disp)).r;
    q_albedo.b = fx_straight(fx_src(uv - q_off + q_disp)).b;
    if (viewMode > 2.5) return fx_out(vec4(q_albedo, q_src.a));
    vec3 q_l = ob_light_dir(uv, lightUsing, lightType, lightPosition,
                            lightHeight, lightDirection);
    float q_fall = 1.0;
    if (lightType > 0.5 || lightUsing > 0.5)
        q_fall = 1.0 / (1.0 + lightFalloff * 0.05
                        * pow(length((lightPosition - uv) * 2.0), 2.0));
    float q_ndl = max(dot(q_n, q_l), 0.0);
    float q_spec = ob_spec(q_n, q_l, roughness);
    float q_metal = metal * 0.01;
    float q_fres = pow(1.0 - clamp(q_n.z, 0.0, 1.0), 3.0)
                 * fresnelAmount * 0.01;
    vec3 q_col = q_albedo * (ambient * 0.01
                 + diffuse * 0.01 * q_ndl * (1.0 - q_metal * 0.6)
                 * lightColor.rgb * lightIntensity * 0.01 * q_fall);
    q_col = mix(q_col, q_col * tintColor.rgb * 1.35, tintAmount * 0.01);
    q_col += mix(lightColor.rgb, q_albedo + vec3(0.3), q_metal)
           * q_spec * specular * 0.01 * lightIntensity * 0.01 * q_fall;
    vec3 q_env = envColor.rgb * envReflection * 0.01
               * (0.3 + 0.7 * clamp(q_n.y * -0.5 + 0.5, 0.0, 1.0));
    q_col += q_env * (q_fres + 0.12 * q_h);
    q_col += envColor.rgb * q_fres;
    float q_caustic = pow(clamp(1.0 - length(q_g) * 2.6, 0.0, 1.0), 3.0)
                    * causticAmount * 0.01 * q_ndl;
    q_col += lightColor.rgb * q_caustic * q_h;
    q_col += lightColor.rgb * edgeHighlight * 0.01
           * smoothstep(0.25, 0.9, length(q_g)) * q_spec;
    q_col *= 1.0 - shadowAmount * 0.01 * (1.0 - q_h) * (1.0 - q_ndl);
    float q_a = clamp(max(q_src.a, fx_src(uv).a) * glassOpacity * 0.01
                      + q_fres * 0.35, 0.0, 1.0);
    return fx_out(vec4(max(q_col, vec3(0.0)), q_a));
}
""")],
    96))

# ============================ CC HexTile ============================
PLUGINS.append(plug(
    "hextile", "CC HexTile", "CC Stylize",
    "Repeats the layer in a honeycomb of hexagonal tiles, plain or folded into seamless mirrored facets.",
    [E("renderMode", "Render", ["Tile", "Fold Aligned", "Fold Seamlessly"], 0),
     F("radius", "Radius", 50, 1, 4000),
     P("center", "Center", [0.5, 0.5]),
     B("lockCenterTile", "Lock Center Tile", False),
     A("rotate", "Rotate", 0),
     F("smearing", "Smearing", 0, 0, 100),
     F("sourceScale", "Source Scale (%)", 100, 10, 400),
     P("sourceOffset", "Source Offset", [0.5, 0.5]),
     A("sourceRotation", "Source Rotation", 0),
     F("gapAmount", "Gap Width (px)", 0, 0, 40),
     C("gapColor", "Gap Color", "#0E1116"),
     F("bevelAmount", "Bevel (%)", 18, 0, 100),
     A("bevelLight", "Bevel Light Direction", -45),
     F("perTileHue", "Per-Tile Hue Shift (deg)", 0, 0, 180),
     F("perTileRandom", "Per-Tile Random Offset (%)", 0, 0, 100),
     F("alternateMirror", "Alternate Mirror (%)", 0, 0, 100),
     F("edgeSoftness", "Edge Softness (px)", 1, 0, 20),
     A("smearDirection", "Smear Direction", 0),
     F("tileZoom", "Tile Zoom (%)", 100, 25, 400),
     F("aspectStretch", "Aspect Stretch (%)", 100, 25, 400),
     F("spinSpeed", "Spin Animation (deg/s)", 0, -180, 180),
     F("sizePulse", "Radius Pulse (%)", 0, 0, 100),
     F("sizePulseSpeed", "Pulse Speed (Hz)", 0.5, 0, 5),
     F("centerHighlight", "Center Tile Highlight (%)", 0, 0, 100),
     E("edgeMode", "Source Edge Mode",
       ["Transparent", "Extend Edge Pixels", "Wrap Around", "Mirror"], 3),
     F("facetShade", "Facet Shading (%)", 22, 0, 100),
     F("tileOpacity", "Tile Opacity (%)", 100, 0, 100),
     F("huePerRing", "Hue Shift Per Ring (deg)", 0, 0, 90),
     F("radialFade", "Radial Fade (%)", 0, 0, 100),
     F("sampleBlur", "Sample Blur (px)", 0, 0, 40),
     F("innerShadow", "Inner Shadow (%)", 20, 0, 100),
     SEED(), QUALITY(),
     VIEW(["Result", "Tile IDs", "Edge Mask", "Source"])],
    [preset("Default"),
     preset("Honeycomb Kaleido", renderMode=2, radius=64, bevelAmount=30),
     preset("Smeared Tiles", radius=42, smearing=72, smearDirection=35),
     preset("Facets", renderMode=1, radius=84, rotate=15, facetShade=55),
     preset("Tiny Comb", radius=18, gapAmount=1.5, perTileHue=25),
     preset("Big Hexagons", radius=180, renderMode=2, sourceScale=70),
     preset("Dark Grout", radius=72, gapAmount=5, gapColor="#05070A", bevelAmount=45),
     preset("Random Mosaic", perTileRandom=70, perTileHue=80, radius=58),
     preset("Mirror Alternating", alternateMirror=100, radius=66, renderMode=1),
     preset("Spinning Comb", spinSpeed=24, radius=76, renderMode=2),
     preset("Pulsing Cells", sizePulse=38, sizePulseSpeed=0.9, radius=70),
     preset("Locked Center", lockCenterTile=True, centerHighlight=55, radius=90),
     preset("Stretched Hex", aspectStretch=165, radius=64, rotate=30),
     preset("Zoomed Source", tileZoom=210, sourceScale=55, radius=96, renderMode=2)],
    [(1.0, r"""
vec2 ob_hex_center(vec2 q_p, float q_r) {
    // flat-top axial lattice, cube rounding to the nearest hex centre
    float q_q = (2.0 / 3.0 * q_p.x) / q_r;
    float q_s = (-1.0 / 3.0 * q_p.x + 0.57735027 * q_p.y) / q_r;
    float q_t = -q_q - q_s;
    float q_rq = floor(q_q + 0.5);
    float q_rs = floor(q_s + 0.5);
    float q_rt = floor(q_t + 0.5);
    float q_dq = abs(q_rq - q_q);
    float q_ds = abs(q_rs - q_s);
    float q_dt = abs(q_rt - q_t);
    if (q_dq > q_ds && q_dq > q_dt) q_rq = -q_rs - q_rt;
    else if (q_ds > q_dt) q_rs = -q_rq - q_rt;
    return vec2(q_r * 1.5 * q_rq,
                q_r * 1.7320508 * (q_rs + q_rq * 0.5));
}
float ob_hex_dist(vec2 q_p) {
    vec2 q_a = abs(q_p);
    return max(q_a.x * 0.8660254 + q_a.y * 0.5, q_a.y);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_src(uv);
    if (viewMode > 2.5) return q_src;
    float q_spin = rotate + aurea.time.x * spinSpeed * 0.01745329;
    float q_pulse = 1.0 + sin(aurea.time.x * sizePulseSpeed * 6.2831853
                              + seed * 0.01) * sizePulse * 0.01;
    float q_r = max(radius * q_pulse, 2.0);
    vec2 q_center_px = fx_px(center);
    vec2 q_p = fx_px(uv) - q_center_px;
    q_p.x *= 100.0 / max(aspectStretch, 1.0);
    vec2 q_pr = fx_rot(q_p, -q_spin);
    vec2 q_c = ob_hex_center(q_pr, q_r);
    vec2 q_local = q_pr - q_c;
    vec2 q_id = floor(q_c / max(q_r, 1.0) * 2.0);
    float q_is_center = step(length(q_c), q_r * 0.51);
    if (lockCenterTile > 0.5 && q_is_center > 0.5) {
        vec4 q_locked = fx_src(uv);
        vec3 q_lc = fx_straight(q_locked).rgb
                  * (1.0 + centerHighlight * 0.01);
        return fx_out(vec4(q_lc, q_locked.a));
    }
    vec2 q_fold = q_local;
    int q_mode = int(floor(renderMode + 0.5));
    if (q_mode == 1) {
        // fold across the three hex edge normals
        q_fold = vec2(abs(q_local.x), q_local.y);
        vec2 q_n1 = vec2(0.8660254, 0.5);
        float q_d1 = dot(q_fold, q_n1);
        if (q_d1 > 0.0) q_fold -= 2.0 * q_d1 * q_n1 * step(0.0, q_fold.y);
        q_fold.y = abs(q_fold.y);
    } else if (q_mode == 2) {
        // twelve mirrored wedges: fold angle into a 30-degree sector
        float q_ang = atan(q_local.y, q_local.x);
        float q_rad = length(q_local);
        float q_sector = 0.5235988;
        float q_a2 = mod(q_ang, q_sector * 2.0);
        if (q_a2 > q_sector) q_a2 = q_sector * 2.0 - q_a2;
        q_fold = vec2(cos(q_a2), sin(q_a2)) * q_rad;
    }
    if (alternateMirror > 0.5) {
        float q_par = mod(q_id.x + q_id.y, 2.0);
        q_fold.x = mix(q_fold.x, -q_fold.x,
                       q_par * alternateMirror * 0.01);
    }
    vec2 q_rand_off = vec2(0.0);
    if (perTileRandom > 0.5)
        q_rand_off = (fx_hash2(q_id + vec2(seed)) - vec2(0.5))
                   * q_r * perTileRandom * 0.01;
    vec2 q_sample_local = fx_rot(q_fold + q_rand_off, sourceRotation)
                        * (sourceScale * 0.01) * (100.0 / max(tileZoom, 1.0));
    vec2 q_suv = sourceOffset + fx_uv(q_sample_local);
    q_suv = ob_edge_uv(q_suv, edgeMode);
    vec4 q_col = sampleBlur > 0.5 ? fx_blur_src(q_suv, sampleBlur, 16) : fx_src(q_suv);
    if (smearing > 0.5) {
        int q_taps = min(ob_taps(quality), 24);
        vec2 q_dir = fx_dir(smearDirection + q_spin);
        vec4 q_acc = vec4(0.0);
        for (int q_i = 0; q_i < 24; ++q_i) {
            if (q_i >= q_taps) break;
            float q_t = float(q_i) / float(max(q_taps - 1, 1));
            vec2 q_o = fx_uv(q_dir * (q_t - 0.5) * q_r
                             * smearing * 0.02);
            q_acc += fx_src(ob_edge_uv(q_suv + q_o, edgeMode));
        }
        q_col = mix(q_col, q_acc / float(q_taps),
                    clamp(smearing * 0.01, 0.0, 1.0));
    }
    vec3 q_rgb = fx_straight(q_col).rgb;
    float q_alpha = q_col.a;
    if (perTileHue > 0.5) {
        float q_h = (fx_hash(q_id + vec2(seed * 1.3)) - 0.5)
                  * perTileHue / 360.0;
        q_rgb = ob_hue(q_rgb, q_h * 6.2831853);
    }
    float q_edge_d = q_r * 0.8660254 - ob_hex_dist(q_local);
    float q_bevel = smoothstep(0.0, max(q_r * 0.22, 1.0), q_edge_d);
    vec2 q_ld = fx_dir(bevelLight);
    float q_facet = clamp(dot(normalize(q_local + vec2(0.001)), q_ld)
                          * 0.5 + 0.5, 0.0, 1.0);
    q_rgb *= 1.0 - facetShade * 0.01 * (1.0 - q_facet) * (1.0 - q_bevel);
    q_rgb *= 1.0 - bevelAmount * 0.01 * (1.0 - q_bevel) * 0.7;
    q_rgb *= 1.0 - innerShadow * 0.01 * (1.0 - q_bevel) * (1.0 - q_facet);
    if (huePerRing > 0.5) q_rgb = ob_hue(q_rgb, length(q_c) / max(q_r, 1.0) * huePerRing * 0.01745329);
    q_alpha *= mix(1.0, clamp(1.0 - length(q_p) / max(aurea.region.z, 1.0), 0.0, 1.0), radialFade * 0.01) * tileOpacity * 0.01;
    q_rgb += vec3(bevelAmount * 0.0022) * q_bevel * q_facet;
    if (centerHighlight > 0.5 && q_is_center > 0.5)
        q_rgb *= 1.0 + centerHighlight * 0.01;
    if (gapAmount > 0.05) {
        float q_gap = 1.0 - smoothstep(gapAmount,
                                       gapAmount + max(edgeSoftness, 0.1),
                                       q_edge_d);
        q_rgb = mix(q_rgb, gapColor.rgb, q_gap);
        q_alpha = max(q_alpha, q_gap);
    }
    if (viewMode > 1.5)
        return fx_out(vec4(vec3(clamp(q_edge_d / max(q_r, 1.0), 0.0, 1.0)),
                           1.0));
    if (viewMode > 0.5) {
        vec2 q_h = fx_hash2(q_id + vec2(seed));
        return fx_out(vec4(q_h, fract(q_id.x * 0.37 + q_id.y * 0.61), 1.0));
    }
    return fx_out(vec4(max(q_rgb, vec3(0.0)), clamp(q_alpha, 0.0, 1.0)));
}
""")],
    64))

# ============================ CC Kaleida ============================
# Size default 100, Mirroring default Flower. Rotation rotates the source
# tile; Floating Center moves the pattern centre with Center (otherwise the
# pattern is layer-centred and Center picks the source area).
PLUGINS.append(plug(
    "kaleida", "CC Kaleida", "CC Stylize",
    "Folds the layer into a kaleidoscope tile with nine classic mirroring patterns.",
    [P("center", "Center", [0.5, 0.5]),
     F("size", "Size", 100, 1, 1000),
     E("mirroring", "Mirroring",
       ["Unfold", "Wheel", "Fish Head", "Can Meas", "Flip Flop", "Flower",
        "Dia Cross", "Flipper", "Starlish"], 5),
     A("rotation", "Rotation", 0),
     B("floatingCenter", "Floating Center", False),
     F("zoom", "Zoom (%)", 100, 10, 500),
     P("sourceOffset", "Source Offset", [0.5, 0.5]),
     A("sourceRotation", "Source Rotation", 0),
     I("segmentOverride", "Segment Override", 0, 0, 32),
     F("radialRepeat", "Radial Repeat (%)", 0, 0, 100),
     F("ringAmount", "Ring Bands (%)", 0, 0, 100),
     F("seamAmount", "Seam Lines (%)", 0, 0, 100),
     C("seamColor", "Seam Color", "#0B0E14"),
     F("seamWidth", "Seam Width (px)", 1.5, 0, 16),
     F("centerHole", "Center Hole (%)", 0, 0, 90),
     F("spinSpeed", "Spin Animation (deg/s)", 0, -180, 180),
     F("sourceSpinSpeed", "Source Spin (deg/s)", 0, -180, 180),
     F("sizePulse", "Size Pulse (%)", 0, 0, 100),
     F("sizePulseSpeed", "Pulse Speed (Hz)", 0.4, 0, 5),
     F("facetShade", "Facet Shading (%)", 16, 0, 100),
     A("facetLight", "Facet Light Direction", -45),
     F("randomOffset", "Random Source Offset (%)", 0, 0, 100),
     E("edgeMode", "Source Edge Mode",
       ["Transparent", "Extend Edge Pixels", "Wrap Around", "Mirror"], 3),
     F("mirrorBlend", "Mirror Blend (%)", 0, 0, 100),
     F("twistAmount", "Twist (deg)", 0, -180, 180),
     F("facetHue", "Per-Facet Hue Shift (deg)", 0, 0, 180),
     F("outerFade", "Outer Fade (%)", 0, 0, 100),
     F("sampleBlur", "Sample Blur (px)", 0, 0, 40),
     F("innerGlow", "Inner Glow (%)", 0, 0, 200),
     C("innerGlowColor", "Inner Glow Color", "#FFE9B8"),
     F("patternOpacity", "Pattern Opacity (%)", 100, 0, 100),
     SEED(), QUALITY(),
     VIEW(["Result", "Facet Map", "Seams Only", "Source"])],
    [preset("Default"),
     preset("Starlish Scope", mirroring=8, size=72, seamAmount=25),
     preset("Pinwheel", mirroring=3, size=64, spinSpeed=18),
     preset("Triangle Scope", mirroring=2, size=88, facetShade=45),
     preset("Unfold Tiles", mirroring=0, size=120, seamAmount=35, seamWidth=2.5),
     preset("Wheel of Color", mirroring=1, size=80, sourceSpinSpeed=22),
     preset("Dia Cross Grid", mirroring=6, size=96, ringAmount=40),
     preset("Flipper Dance", mirroring=7, size=70, spinSpeed=-26, sizePulse=30),
     preset("Flower Mandala", mirroring=5, size=58, radialRepeat=55, ringAmount=35),
     preset("Tiny Jewels", size=34, mirroring=8, segmentOverride=16, seamAmount=30),
     preset("Big Petals", size=190, mirroring=5, zoom=70, facetShade=35),
     preset("Twisted Scope", twistAmount=65, mirroring=1, size=84, spinSpeed=12),
     preset("Random Glass", randomOffset=70, mirroring=4, size=76, seamAmount=45),
     preset("Hole in the Middle", centerHole=42, mirroring=5, size=92, ringAmount=50)],
    [(1.0, r"""
vec2 ob_mirror_repeat(vec2 q_p) {
    vec2 q_w = mod(q_p, vec2(2.0));
    return mix(q_w, vec2(2.0) - q_w, step(vec2(1.0), q_w));
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_src(uv);
    if (viewMode > 2.5) return q_src;
    vec2 q_pat_center = floatingCenter > 0.5 ? center : vec2(0.5);
    vec2 q_src_center = floatingCenter > 0.5 ? sourceOffset : center;
    float q_min_dim = max(min(aurea.region.z, aurea.region.w), 1.0);
    vec2 q_p = (fx_px(uv) - fx_px(q_pat_center)) / q_min_dim;
    float q_spin = aurea.time.x * spinSpeed * 0.01745329;
    q_p = fx_rot(q_p, -q_spin);
    float q_pulse = 1.0 + sin(aurea.time.x * sizePulseSpeed * 6.2831853
                              + seed * 0.01) * sizePulse * 0.01;
    float q_scale = (size * 0.01) * q_pulse * (zoom * 0.01);
    vec2 q_q = q_p / max(q_scale, 0.01);
    float q_r = length(q_q);
    float q_ang = atan(q_q.y, q_q.x);
    if (twistAmount != 0.0)
        q_ang += twistAmount * 0.01745329 * exp(-q_r * 1.6);
    int q_mode = int(floor(mirroring + 0.5));
    float q_seg = 12.0;
    float q_mirror = 1.0;
    float q_radial_fold = 0.0;
    if (q_mode == 1) { q_seg = 8.0; q_mirror = 0.0; }
    else if (q_mode == 2) { q_seg = 6.0; }
    else if (q_mode == 3) { q_seg = 4.0; q_mirror = 0.0; }
    else if (q_mode == 4) { q_seg = 4.0; q_radial_fold = 1.0; }
    else if (q_mode == 5) { q_seg = 12.0; q_radial_fold = 0.55; }
    else if (q_mode == 6) { q_seg = 4.0; q_radial_fold = 1.0; }
    else if (q_mode == 7) { q_seg = 6.0; q_radial_fold = 0.8; }
    else if (q_mode == 8) { q_seg = 10.0; q_radial_fold = 0.35; }
    if (segmentOverride > 0) q_seg = float(segmentOverride);
    vec2 q_sample;
    float q_facet_id = 0.0;
    float q_seam_d = 1.0;
    if (q_mode == 0) {
        // Unfold: mirrored rectangular tiling
        vec2 q_t = ob_mirror_repeat(q_q * 0.9 + vec2(0.5));
        q_sample = (q_t - vec2(0.5)) * 1.15;
        vec2 q_cell = fract(q_q * 0.9 + vec2(0.5));
        q_seam_d = min(min(q_cell.x, 1.0 - q_cell.x),
                       min(q_cell.y, 1.0 - q_cell.y)) * q_min_dim
                 * q_scale / 0.9;
        q_facet_id = floor(q_q.x * 0.9) + floor(q_q.y * 0.9) * 7.0;
    } else {
        float q_sector = 6.2831853 / q_seg;
        float q_idx = floor(q_ang / q_sector);
        float q_a = mod(q_ang, q_sector);
        if (q_mirror > 0.5 && mod(q_idx, 2.0) > 0.5) q_a = q_sector - q_a;
        if (q_mode == 3) q_a += q_r * 0.85;              // pinwheel
        if (q_mode == 2) q_a = abs(q_a - q_sector * 0.5); // fish head
        float q_rr = q_r;
        if (radialRepeat > 0.5) {
            float q_period = mix(2.2, 0.55, radialRepeat * 0.01);
            q_rr = abs(mod(q_r, q_period * 2.0) - q_period);
        }
        if (q_radial_fold > 0.01)
            q_rr = mix(q_rr, abs(sin(q_rr * 2.4)) * 0.62, q_radial_fold * 0.6);
        if (q_mode == 6) {
            float q_dia = abs(q_q.x) + abs(q_q.y);
            q_rr = abs(mod(q_dia, 1.1) - 0.55) * 1.25;
        }
        q_sample = vec2(cos(q_a), sin(q_a)) * q_rr;
        q_seam_d = min(q_a, q_sector - q_a) * max(q_r, 0.02)
                 * q_min_dim * q_scale;
        q_facet_id = q_idx;
    }
    float q_src_rot = rotation + sourceRotation
                    + aurea.time.x * sourceSpinSpeed * 0.01745329;
    q_sample = fx_rot(q_sample, q_src_rot);
    vec2 q_rand = vec2(0.0);
    if (randomOffset > 0.5)
        q_rand = (fx_hash2(vec2(seed * 0.37, 4.2)) - vec2(0.5))
               * randomOffset * 0.006;
    vec2 q_suv = q_src_center + q_rand
               + q_sample * (q_min_dim / max(aurea.region.z, 1.0))
               * vec2(1.0, aurea.region.z / max(aurea.region.w, 1.0));
    q_suv = ob_edge_uv(q_suv, edgeMode);
    vec4 q_col = sampleBlur > 0.5 ? fx_blur_src(q_suv, sampleBlur, 16) : fx_src(q_suv);
    if (mirrorBlend > 0.5) {
        vec4 q_blur = fx_blur_src(q_suv, 6.0, min(ob_taps(quality), 24));
        q_col = mix(q_col, q_blur, mirrorBlend * 0.01);
    }
    vec3 q_rgb = fx_straight(q_col).rgb;
    float q_alpha = q_col.a;
    float q_facet_light = clamp(dot(normalize(q_p + vec2(0.001)),
                                    fx_dir(facetLight)) * 0.5 + 0.5,
                                0.0, 1.0);
    float q_facet_var = fx_hash(vec2(q_facet_id, seed * 0.01));
    q_rgb *= 1.0 - facetShade * 0.01
           * (0.45 * (1.0 - q_facet_light) + 0.55 * q_facet_var);
    if (facetHue > 0.5) q_rgb = ob_hue(q_rgb, (q_facet_var - 0.5) * facetHue * 0.01745329);
    q_rgb += innerGlowColor.rgb * innerGlow * 0.01 * exp(-length(q_p) * 3.2);
    q_alpha *= mix(1.0, clamp(1.0 - length(q_p) * 0.85, 0.0, 1.0), outerFade * 0.01) * patternOpacity * 0.01;
    if (ringAmount > 0.5) {
        float q_ring = 0.5 + 0.5 * sin(q_r * 22.0);
        q_rgb *= 1.0 - ringAmount * 0.01 * q_ring * 0.45;
    }
    float q_seam = 0.0;
    if (seamAmount > 0.5) {
        q_seam = (1.0 - smoothstep(seamWidth, seamWidth + 1.5, q_seam_d))
               * seamAmount * 0.01;
        q_rgb = mix(q_rgb, seamColor.rgb, q_seam);
        q_alpha = max(q_alpha, q_seam);
    }
    if (centerHole > 0.5) {
        float q_hole_r = centerHole * 0.01 * 0.5;
        float q_hole = smoothstep(q_hole_r, q_hole_r + 0.02, length(q_p));
        q_alpha *= q_hole;
    }
    if (viewMode > 1.5) return fx_out(vec4(seamColor.rgb + vec3(q_seam), 1.0));
    if (viewMode > 0.5) {
        vec2 q_h = fx_hash2(vec2(q_facet_id, seed));
        return fx_out(vec4(q_h, clamp(q_r, 0.0, 1.0), 1.0));
    }
    return fx_out(vec4(max(q_rgb, vec3(0.0)), clamp(q_alpha, 0.0, 1.0)));
}
""")],
    64))

# ============================ CC Light Burst 2.5 ============================
PLUGINS.append(plug(
    "light-burst", "CC Light Burst 2.5", "CC Generate",
    "Explodes the layer's bright areas into light rays streaming out from a center point.",
    [P("center", "Center", [0.5, 0.5]),
     F("intensity", "Intensity", 100, 0, 600),
     F("rayLength", "Ray Length", 50, 0, 100),
     E("burst", "Burst", ["Straight", "Fade", "Center"], 0),
     B("haloAlpha", "Halo Alpha", False),
     B("replaceColors", "Replace Colors", False),
     C("burstColor", "Color", "#FFFFFF"),
     F("threshold", "Threshold (%)", 12, 0, 100),
     F("thresholdSoftness", "Threshold Softness (%)", 35, 0, 100),
     F("raySharpness", "Ray Sharpness (%)", 55, 0, 100),
     F("streakAmount", "Angular Streaks (%)", 25, 0, 100),
     F("streakScale", "Streak Scale", 90, 4, 360),
     F("coreGlow", "Core Glow (%)", 45, 0, 300),
     F("coreRadius", "Core Radius (px)", 42, 0, 300),
     F("falloffCurve", "Falloff Curve", 1.0, 0.2, 4),
     F("chromaAmount", "Chromatic Aberration (px)", 0, 0, 40),
     F("flickerAmount", "Flicker (%)", 0, 0, 100),
     F("flickerSpeed", "Flicker Speed (Hz)", 8, 0, 30),
     F("rotateSpeed", "Streak Rotation (deg/s)", 0, -180, 180),
     F("sourceBoost", "Source Brightness (%)", 100, 0, 300),
     C("rayTint", "Ray Tint", "#FFFFFF"),
     F("rayTintAmount", "Ray Tint Amount (%)", 0, 0, 100),
     E("compositeMode", "Composite",
       ["Add Over Source", "Rays Only", "Screen", "Lighten"], 0),
     F("alphaBoost", "Ray Alpha (%)", 85, 0, 100),
     F("secondaryRays", "Secondary Rays (%)", 0, 0, 100),
     A("secondaryAngle", "Secondary Angle Offset", 18),
     F("noiseWarp", "Ray Noise Warp (%)", 0, 0, 100),
     F("raySaturation", "Ray Saturation (%)", 100, 0, 300),
     C("glowColor", "Glow Color", "#FFE9B8"),
     F("glowColorAmount", "Glow Color Amount (%)", 0, 0, 100),
     F("angularBlur", "Angular Blur (deg)", 0, 0, 45),
     SEED(), QUALITY(),
     VIEW(["Result", "Rays Only", "Threshold Map", "Source"])],
    [preset("Default"),
     preset("Sunburst", intensity=185, rayLength=72, burst=1, coreGlow=90),
     preset("Warp Flash", intensity=320, rayLength=92, burst=0, replaceColors=True, burstColor="#9EC8FF", chromaAmount=6),
     preset("Halo Silhouette", haloAlpha=True, intensity=220, rayLength=64, threshold=5),
     preset("Golden Hour", replaceColors=True, burstColor="#FFB35C", intensity=160, rayLength=58, burst=1),
     preset("Neon Sign Pop", threshold=45, intensity=240, rayLength=80, streakAmount=70, flickerAmount=22),
     preset("Soft Center Glow", burst=2, rayLength=42, coreGlow=160, coreRadius=90, raySharpness=25),
     preset("Laser Streaks", streakAmount=90, streakScale=180, raySharpness=90, intensity=200),
     preset("Rotating Rays", rotateSpeed=30, streakAmount=65, intensity=175, rayLength=66),
     preset("Rays Only Plate", compositeMode=1, intensity=210, rayLength=78),
     preset("Flicker Flash", flickerAmount=65, flickerSpeed=13, intensity=260, rayLength=70),
     preset("Cool Screen Burst", compositeMode=2, rayTint="#7FD4FF", rayTintAmount=65, intensity=170),
     preset("Subtle Halo", intensity=65, rayLength=38, burst=1, threshold=30, coreGlow=35),
     preset("Overdrive", intensity=480, rayLength=100, threshold=4, coreGlow=220, chromaAmount=10)],
    [(0.25, r"""
vec4 ob_ray_source(vec2 q_uv) {
    vec4 q_s = fx_src(q_uv);
    vec3 q_rgb = q_s.rgb;
    if (haloAlpha > 0.5) {
        vec2 q_to_c = normalize(center - q_uv + vec2(0.0001));
        float q_inner = fx_src(q_uv + q_to_c * fx_uv(vec2(6.0))).a;
        float q_edge = clamp(q_s.a - q_inner, 0.0, 1.0)
                     + clamp(q_inner - q_s.a, 0.0, 1.0);
        q_rgb = vec3(q_edge) * q_s.a + q_s.rgb * 0.25;
    }
    float q_l = fx_luma(q_rgb);
    float q_gate = smoothstep(threshold * 0.01,
                              threshold * 0.01
                              + max(thresholdSoftness * 0.01, 0.01), q_l);
    q_rgb *= q_gate;
    if (replaceColors > 0.5)
        q_rgb = burstColor.rgb * clamp(q_l * 1.6, 0.0, 2.0) * q_gate;
    return vec4(q_rgb, q_s.a * q_gate);
}
vec4 aurea_main(vec2 uv) {
    vec2 q_d = uv - center;
    float q_dist = length(q_d * vec2(aurea.region.z
                                     / max(aurea.region.w, 1.0), 1.0));
    float q_len = rayLength * 0.01;
    int q_taps = ob_taps(quality);
    vec4 q_acc = vec4(0.0);
    float q_wsum = 0.0;
    int q_burst = int(floor(burst + 0.5));
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = float(q_i) / float(max(q_taps - 1, 1));
        float q_scale = 1.0 - q_t * q_len;
        if (q_burst == 2) q_scale = 1.0 - (q_t - 0.5) * 2.0 * q_len;
        vec2 q_pos = center + q_d * max(q_scale, 0.0);
        float q_w = 1.0;
        if (q_burst == 1) q_w = pow(1.0 - q_t, 1.4);
        else if (q_burst == 2) q_w = 1.0 - abs(q_t - 0.5) * 1.5;
        q_w = pow(max(q_w, 0.0), falloffCurve);
        q_acc += ob_ray_source(q_pos) * q_w;
        q_wsum += q_w;
    }
    vec4 q_rays = q_acc / max(q_wsum, 1e-5);
    float q_ang = atan(q_d.y, q_d.x)
                + aurea.time.x * rotateSpeed * 0.01745329
                + (fx_noise(vec2(q_dist * 6.0, seed)) - 0.5) * noiseWarp * 0.004;
    float q_streak = fx_noise(vec2(q_ang * streakScale * 0.159,
                                   seed * 0.23));
    q_rays.rgb *= 1.0 - streakAmount * 0.01 * (1.0 - q_streak)
                * smoothstep(0.02, 0.4, q_dist);
    q_rays.rgb *= 1.0 - angularBlur * 0.004 * (1.0 - q_streak);
    q_rays.rgb *= mix(1.0, pow(clamp(1.0 - q_dist * 0.55, 0.0, 1.0),
                               raySharpness * 0.03), 0.65);
    return q_rays;
}
"""),
     (1.0, r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_src(uv);
    if (viewMode > 2.5) return q_src;
    vec4 q_rays = textureLod(fxa, uv, 0.0);
    if (chromaAmount > 0.1) {
        vec2 q_dir = normalize(uv - center + vec2(0.0001));
        vec2 q_o = q_dir * fx_uv(vec2(chromaAmount));
        q_rays.r = textureLod(fxa, uv + q_o, 0.0).r;
        q_rays.b = textureLod(fxa, uv - q_o, 0.0).b;
    }
    float q_flick = 1.0 - flickerAmount * 0.01 * 0.7
        * fx_noise(vec2(floor(aurea.time.x * flickerSpeed * 3.0), seed));
    vec3 q_ray_rgb = q_rays.rgb * intensity * 0.01 * q_flick;
    q_ray_rgb = mix(q_ray_rgb, q_ray_rgb * rayTint.rgb * 1.6,
                    rayTintAmount * 0.01);
    if (secondaryRays > 0.5) {
        vec2 q_rd = fx_rot(uv - center, secondaryAngle);
        vec4 q_sec = textureLod(fxa, center + q_rd, 0.0);
        q_ray_rgb += q_sec.rgb * intensity * 0.01 * secondaryRays * 0.01;
    }
    q_ray_rgb = ob_sat(q_ray_rgb, raySaturation * 0.01);
    if (coreGlow > 0.5) {
        vec4 q_core = fx_blur_tex(fxa, uv, coreRadius,
                                  min(ob_taps(quality), 32));
        q_ray_rgb += mix(q_core.rgb, glowColor.rgb * fx_luma(q_core.rgb), glowColorAmount * 0.01) * coreGlow * 0.01 * intensity * 0.008;
    }
    if (viewMode > 1.5) {
        float q_l = fx_luma(q_src.rgb);
        float q_gate = smoothstep(threshold * 0.01,
                                  threshold * 0.01
                                  + max(thresholdSoftness * 0.01, 0.01), q_l);
        return fx_out(vec4(vec3(q_gate), 1.0));
    }
    if (viewMode > 0.5 || compositeMode > 0.5 && compositeMode < 1.5)
        return fx_out(vec4(q_ray_rgb,
                           clamp(fx_luma(q_ray_rgb) * alphaBoost * 0.01,
                                 0.0, 1.0)));
    vec3 q_base = fx_straight(q_src).rgb * sourceBoost * 0.01;
    vec3 q_col = q_base + q_ray_rgb;
    if (compositeMode > 2.5) q_col = max(q_base, q_ray_rgb);
    else if (compositeMode > 1.5)
        q_col = q_base + q_ray_rgb - q_base * clamp(q_ray_rgb, vec3(0.0),
                                                     vec3(1.0));
    float q_a = clamp(max(q_src.a,
                          fx_luma(q_ray_rgb) * alphaBoost * 0.01),
                      0.0, 1.0);
    return fx_out(vec4(max(q_col, vec3(0.0)), q_a));
}
""")],
    256))

# ============================ CC Light Rays ============================
PLUGINS.append(plug(
    "light-rays", "CC Light Rays", "CC Generate",
    "Casts volumetric rays from a round or square light source shining through the layer.",
    [F("intensity", "Intensity", 100, 0, 600),
     P("center", "Center", [0.5, 0.5]),
     F("radius", "Radius", 40, 0, 4000),
     F("warpSoftness", "Warp Softness", 50, 0, 400),
     E("shape", "Shape", ["Round", "Square"], 0),
     A("direction", "Direction", 0),
     B("colorFromSource", "Color from Source", True),
     B("allowBrightening", "Allow Brightening", True),
     C("rayColor", "Color", "#FFFFFF"),
     E("transferMode", "Transfer Mode",
       ["Add", "Lighten", "Screen", "None"], 0),
     F("rayLength", "Ray Length (%)", 85, 0, 100),
     F("falloffCurve", "Falloff Curve", 1.1, 0.2, 4),
     F("threshold", "Threshold (%)", 8, 0, 100),
     F("occlusionAmount", "Occlusion (%)", 55, 0, 100),
     F("streakAmount", "Angular Streaks (%)", 20, 0, 100),
     F("streakScale", "Streak Scale", 70, 4, 360),
     F("coreGlow", "Core Glow (%)", 55, 0, 300),
     F("hazeAmount", "Haze (%)", 25, 0, 100),
     F("chromaAmount", "Chromatic Aberration (px)", 0, 0, 40),
     F("flickerAmount", "Flicker (%)", 0, 0, 100),
     F("flickerSpeed", "Flicker Speed (Hz)", 7, 0, 30),
     F("rotateSpeed", "Streak Rotation (deg/s)", 0, -180, 180),
     F("sourceSampleRadius", "Source Sample Radius (px)", 24, 0, 200),
     F("alphaBoost", "Ray Alpha (%)", 85, 0, 100),
     F("secondaryRays", "Secondary Rays (%)", 0, 0, 100),
     A("secondaryAngle", "Secondary Angle Offset", 15),
     F("noiseWarp", "Ray Noise Warp (%)", 0, 0, 100),
     F("raySaturation", "Ray Saturation (%)", 100, 0, 300),
     C("glowColor", "Glow Color", "#FFE9B8"),
     F("glowColorAmount", "Glow Color Amount (%)", 0, 0, 100),
     F("dustAmount", "Dust Motes (%)", 0, 0, 100),
     SEED(), QUALITY(),
     VIEW(["Result", "Rays Only", "Source Mask", "Source"])],
    [preset("Default"),
     preset("Hazy Beams", intensity=165, radius=26, warpSoftness=130, hazeAmount=60),
     preset("Square Flash", shape=1, direction=30, intensity=230, radius=18, warpSoftness=24),
     preset("Window Sun", intensity=190, radius=34, occlusionAmount=85, coreGlow=90),
     preset("Golden Source", colorFromSource=False, rayColor="#FFB35C", intensity=180, radius=30),
     preset("Cool Moonbeams", colorFromSource=False, rayColor="#9EC8FF", intensity=130, hazeAmount=55, transferMode=2),
     preset("Sharp God Rays", warpSoftness=12, radius=22, streakAmount=65, occlusionAmount=90, intensity=210),
     preset("Soft Wash", warpSoftness=220, radius=70, intensity=120, falloffCurve=0.7),
     preset("Rotating Beams", rotateSpeed=20, streakAmount=70, intensity=185),
     preset("No Brightening", allowBrightening=False, intensity=150, transferMode=1),
     preset("Rays Plate", transferMode=3, intensity=220, radius=36),
     preset("Flickering Lamp", flickerAmount=55, flickerSpeed=11, intensity=200, radius=28),
     preset("Long Throw", rayLength=100, falloffCurve=0.55, intensity=240, radius=20),
     preset("Subtle Backlight", intensity=62, radius=52, warpSoftness=90, coreGlow=30)],
    [(0.25, r"""
float ob_source_mask(vec2 q_uv) {
    vec2 q_aspect = vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
    vec2 q_d = (q_uv - center) * q_aspect;
    float q_r = radius * 0.01;
    float q_soft = max(warpSoftness * 0.01, 0.005);
    float q_dist;
    if (shape > 0.5) {
        vec2 q_rd = fx_rot(q_d, -direction);
        q_dist = max(abs(q_rd.x), abs(q_rd.y)) * 1.4142;
    } else {
        q_dist = length(q_d);
    }
    return smoothstep(q_r + q_soft, max(q_r - q_soft * 0.4, 0.0), q_dist);
}
vec4 aurea_main(vec2 uv) {
    vec2 q_d = uv - center;
    int q_taps = ob_taps(quality);
    vec4 q_acc = vec4(0.0);
    float q_wsum = 0.0;
    float q_occl = 1.0;
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = float(q_i) / float(max(q_taps - 1, 1));
        vec2 q_pos = center + q_d * (1.0 - q_t * rayLength * 0.01);
        vec4 q_s = fx_src(q_pos);
        float q_mask = ob_source_mask(q_pos);
        float q_l = fx_luma(q_s.rgb);
        float q_gate = smoothstep(threshold * 0.01,
                                  threshold * 0.01 + 0.3, q_l);
        float q_w = pow(1.0 - q_t * 0.82, falloffCurve);
        vec3 q_emit = q_s.rgb * q_mask * (0.35 + 0.65 * q_gate);
        if (colorFromSource < 0.5)
            q_emit = rayColor.rgb * clamp(q_l * 1.7, 0.05, 2.0)
                   * q_mask * q_gate;
        q_acc.rgb += q_emit * q_w * q_occl;
        q_acc.a += q_mask * q_w;
        q_wsum += q_w;
        // dark matter between source and pixel occludes the ray
        q_occl *= 1.0 - occlusionAmount * 0.01
                * clamp(1.0 - q_l * 2.2, 0.0, 1.0) * q_s.a
                * (1.0 - q_mask) / float(q_taps) * 6.0;
        q_occl = clamp(q_occl, 0.02, 1.0);
    }
    vec4 q_rays = q_acc / max(q_wsum, 1e-5);
    vec2 q_aspect = vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
    float q_dist = length(q_d * q_aspect);
    float q_ang = atan(q_d.y, q_d.x)
                + aurea.time.x * rotateSpeed * 0.01745329
                + (fx_noise(vec2(q_dist * 5.0, seed * 1.7)) - 0.5) * noiseWarp * 0.004;
    float q_streak = fx_noise(vec2(q_ang * streakScale * 0.159,
                                   seed * 0.29));
    q_rays.rgb *= 1.0 - streakAmount * 0.01 * (1.0 - q_streak)
                * smoothstep(0.03, 0.45, q_dist);
    q_rays.rgb *= exp(-q_dist * mix(0.25, 1.5, falloffCurve * 0.25));
    if (colorFromSource > 0.5) {
        vec4 q_c = fx_blur_src(center, sourceSampleRadius, 16);
        vec3 q_tint = fx_straight(q_c).rgb;
        float q_tl = max(fx_luma(q_tint), 0.001);
        q_rays.rgb = mix(q_rays.rgb,
                         q_rays.rgb * (q_tint / q_tl) * 0.85, 0.45);
    }
    return q_rays;
}
"""),
     (1.0, r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_src(uv);
    if (viewMode > 2.5) return q_src;
    vec4 q_rays = textureLod(fxa, uv, 0.0);
    if (chromaAmount > 0.1) {
        vec2 q_dir = normalize(uv - center + vec2(0.0001));
        vec2 q_o = q_dir * fx_uv(vec2(chromaAmount));
        q_rays.r = textureLod(fxa, uv + q_o, 0.0).r;
        q_rays.b = textureLod(fxa, uv - q_o, 0.0).b;
    }
    float q_flick = 1.0 - flickerAmount * 0.01 * 0.7
        * fx_noise(vec2(floor(aurea.time.x * flickerSpeed * 3.0), seed));
    vec3 q_ray_rgb = q_rays.rgb * intensity * 0.01 * q_flick;
    if (secondaryRays > 0.5) {
        vec2 q_rd = fx_rot(uv - center, secondaryAngle);
        q_ray_rgb += textureLod(fxa, center + q_rd, 0.0).rgb * intensity * 0.01 * secondaryRays * 0.01;
    }
    q_ray_rgb = ob_sat(q_ray_rgb, raySaturation * 0.01);
    if (dustAmount > 0.5) {
        vec2 q_cell = floor(fx_px(uv) / 5.0);
        float q_mote = step(0.985, fx_hash(q_cell + vec2(seed, floor(aurea.time.x * 3.0))));
        q_ray_rgb += vec3(q_mote) * dustAmount * 0.01 * fx_luma(q_ray_rgb) * 2.0;
    }
    if (coreGlow > 0.5) {
        vec4 q_core = fx_blur_tex(fxa, uv, max(radius * 1.1, 8.0),
                                  min(ob_taps(quality), 32));
        q_ray_rgb += mix(q_core.rgb, glowColor.rgb * fx_luma(q_core.rgb), glowColorAmount * 0.01) * coreGlow * 0.01 * intensity * 0.006;
    }
    if (hazeAmount > 0.5) {
        vec4 q_haze = fx_blur_tex(fxa, uv, 90.0, 24);
        q_ray_rgb += q_haze.rgb * hazeAmount * 0.01 * intensity * 0.005;
    }
    if (allowBrightening < 0.5)
        q_ray_rgb = q_ray_rgb / (1.0 + fx_luma(q_ray_rgb) * 1.4);
    if (viewMode > 1.5)
        return fx_out(vec4(vec3(q_rays.a), 1.0));
    if (viewMode > 0.5 || transferMode > 2.5)
        return fx_out(vec4(q_ray_rgb,
                           clamp(fx_luma(q_ray_rgb) * alphaBoost * 0.01,
                                 0.0, 1.0)));
    vec3 q_base = fx_straight(q_src).rgb;
    vec3 q_col = q_base + q_ray_rgb;
    if (transferMode > 1.5)
        q_col = q_base + q_ray_rgb
              - q_base * clamp(q_ray_rgb, vec3(0.0), vec3(1.0));
    else if (transferMode > 0.5) q_col = max(q_base, q_ray_rgb);
    float q_a = clamp(max(q_src.a,
                          fx_luma(q_ray_rgb) * alphaBoost * 0.01),
                      0.0, 1.0);
    return fx_out(vec4(max(q_col, vec3(0.0)), q_a));
}
""")],
    256))

# ============================ CC Light Sweep ============================
# Direction default -30 (some tutorials show -25/-35 from presets).
PLUGINS.append(plug(
    "light-sweep", "CC Light Sweep", "CC Generate",
    "Sweeps a band of light across the layer, embossing its edges as the band passes over them.",
    [P("center", "Center", [0.5, 0.5]),
     A("direction", "Direction", -30),
     E("shape", "Shape", ["Linear", "Smooth", "Sharp"], 1),
     F("width", "Width", 50, 0, 4000),
     F("sweepIntensity", "Sweep Intensity", 50, 0, 500),
     F("edgeIntensity", "Edge Intensity", 100, 0, 500),
     F("edgeThickness", "Edge Thickness", 1, 0, 100),
     C("lightColor", "Light Color", "#FFFFFF"),
     E("lightReception", "Light Reception",
       ["Add", "Composite", "Cutout"], 0),
     C("bandColor2", "Band End Color", "#7FD4FF"),
     F("bandGradient", "Band Color Gradient (%)", 0, 0, 100),
     F("falloffCurve", "Falloff Curve", 1.0, 0.2, 4),
     C("edgeColor", "Edge Color", "#FFFFFF"),
     F("edgeColorAmount", "Edge Color Amount (%)", 0, 0, 100),
     F("glowAmount", "Band Glow (%)", 22, 0, 200),
     F("animateAmount", "Animate Sweep (%)", 0, 0, 100),
     F("animateSpeed", "Animate Speed (Hz)", 0.35, 0, 5),
     I("sweepRepeat", "Sweep Repeats", 1, 1, 8),
     F("repeatSpacing", "Repeat Spacing (px)", 220, 20, 2000),
     F("luminanceEdge", "Luminance Edge (%)", 25, 0, 100),
     F("sparkleAmount", "Sparkle (%)", 0, 0, 100),
     F("sparkleScale", "Sparkle Scale (px)", 4, 1, 32),
     F("bandSoftness", "Band Softness (%)", 50, 0, 100),
     B("alphaOnly", "Alpha Edges Only", False),
     F("shadowSide", "Shadow Side (%)", 18, 0, 100),
     F("bandOpacity", "Band Opacity (%)", 100, 0, 100),
     F("secondaryBand", "Secondary Band (%)", 0, 0, 100),
     F("secondaryOffset", "Secondary Offset (px)", 90, -1000, 1000),
     F("edgeGlow", "Edge Glow (%)", 0, 0, 200),
     F("bandSaturation", "Band Saturation (%)", 100, 0, 300),
     F("trailAmount", "Light Trail (%)", 0, 0, 100),
     SEED(), QUALITY(),
     VIEW(["Result", "Band Only", "Edge Map", "Source"])],
    [preset("Default"),
     preset("Logo Shine", shape=2, width=34, sweepIntensity=85, edgeIntensity=150, animateAmount=80, animateSpeed=0.5),
     preset("Warm Glint", lightColor="#FFD9A0", width=64, sweepIntensity=70, edgeColor="#FFB35C", edgeColorAmount=60),
     preset("Edge Glow Outline", sweepIntensity=0, edgeIntensity=190, edgeThickness=5, lightReception=2, width=900),
     preset("Neon Sweep", lightColor="#38E0FF", bandColor2="#FF4AD8", bandGradient=85, glowAmount=80, shape=2),
     preset("Wide Wash", width=260, sweepIntensity=38, shape=1, bandSoftness=85),
     preset("Sharp Blade", shape=2, width=16, sweepIntensity=130, edgeIntensity=60, falloffCurve=2.2),
     preset("Double Sweep", sweepRepeat=2, repeatSpacing=260, animateAmount=65, width=44),
     preset("Triple Sparkle", sweepRepeat=3, sparkleAmount=70, sweepIntensity=75, edgeIntensity=130),
     preset("Composite Plate", lightReception=1, width=120, sweepIntensity=90, glowAmount=55),
     preset("Cutout Light", lightReception=2, width=150, edgeIntensity=160, edgeThickness=3),
     preset("Embossed Metal", edgeIntensity=220, edgeThickness=2.2, sweepIntensity=25, shadowSide=55, luminanceEdge=60),
     preset("Slow Cinematic", animateAmount=90, animateSpeed=0.16, width=110, sweepIntensity=60, bandSoftness=75),
     preset("Linear Wipe Light", shape=0, width=90, direction=0, sweepIntensity=80)],
    [(0.5, r"""
vec4 aurea_main(vec2 uv) {
    float q_r = max(edgeThickness * 2.2, 0.6);
    vec4 q_blur = fx_blur_src(uv, q_r, ob_taps(quality));
    return vec4(q_blur.a, fx_luma(q_blur.rgb), q_blur.a, 1.0);
}
"""),
     (1.0, r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_src(uv);
    if (viewMode > 2.5) return q_src;
    vec2 q_center = center;
    vec2 q_axis = fx_dir(direction + 1.5707963);
    if (animateAmount > 0.5) {
        float q_t = sin(aurea.time.x * animateSpeed * 6.2831853
                        + seed * 0.01);
        q_center += q_axis * q_t * animateAmount * 0.006;
    }
    vec2 q_dpx = fx_px(uv) - fx_px(q_center);
    float q_along = dot(q_dpx, q_axis);
    float q_across = dot(q_dpx, fx_dir(direction));
    float q_best = 0.0;
    float q_best_signed = 0.0;
    for (int q_i = 0; q_i < 8; ++q_i) {
        if (q_i >= sweepRepeat) break;
        float q_off = (float(q_i) - float(sweepRepeat - 1) * 0.5)
                    * repeatSpacing;
        float q_x = (q_along - q_off) / max(width, 1.0);
        float q_prof;
        int q_shape = int(floor(shape + 0.5));
        if (q_shape == 0) q_prof = clamp(1.0 - abs(q_x), 0.0, 1.0);
        else if (q_shape == 2)
            q_prof = pow(clamp(1.0 - abs(q_x), 0.0, 1.0), 3.2);
        else q_prof = exp(-q_x * q_x * mix(4.5, 1.1,
                                            bandSoftness * 0.01));
        q_prof = pow(q_prof, falloffCurve);
        if (q_prof > q_best) { q_best = q_prof; q_best_signed = q_x; }
    }
    float q_band = q_best;
    vec3 q_band_color = mix(lightColor.rgb, bandColor2.rgb,
                            bandGradient * 0.01
                            * clamp(q_across / max(aurea.region.w, 1.0)
                                    + 0.5, 0.0, 1.0));
    // edge emboss from the blurred alpha / luminance gradient
    float q_eps = max(edgeThickness, 0.4);
    vec2 q_e = fx_uv(vec2(q_eps));
    vec4 q_here = textureLod(fxa, uv, 0.0);
    float q_gx_a = textureLod(fxa, uv + vec2(q_e.x, 0.0), 0.0).x
                 - textureLod(fxa, uv - vec2(q_e.x, 0.0), 0.0).x;
    float q_gy_a = textureLod(fxa, uv + vec2(0.0, q_e.y), 0.0).x
                 - textureLod(fxa, uv - vec2(0.0, q_e.y), 0.0).x;
    float q_gx_l = textureLod(fxa, uv + vec2(q_e.x, 0.0), 0.0).y
                 - textureLod(fxa, uv - vec2(q_e.x, 0.0), 0.0).y;
    float q_gy_l = textureLod(fxa, uv + vec2(0.0, q_e.y), 0.0).y
                 - textureLod(fxa, uv - vec2(0.0, q_e.y), 0.0).y;
    vec2 q_grad = vec2(q_gx_a, q_gy_a)
                + vec2(q_gx_l, q_gy_l) * luminanceEdge * 0.01;
    if (alphaOnly > 0.5) q_grad = vec2(q_gx_a, q_gy_a);
    vec2 q_light_axis = fx_dir(direction);
    float q_edge_signed = dot(q_grad, q_light_axis)
                        * (2.6 / max(edgeThickness, 0.35));
    float q_edge = clamp(q_edge_signed, 0.0, 1.6) * q_band;
    float q_shadow = clamp(-q_edge_signed, 0.0, 1.6) * q_band
                   * shadowSide * 0.01;
    vec3 q_edge_rgb = mix(lightColor.rgb, edgeColor.rgb,
                          edgeColorAmount * 0.01);
    float q_trail = exp(-max(q_best_signed, 0.0) * 2.2) * trailAmount * 0.01;
    float q_secondary = exp(-pow((q_along - secondaryOffset) / max(width, 1.0), 2.0) * 2.4) * secondaryBand * 0.01;
    vec3 q_light = ob_sat(q_band_color, bandSaturation * 0.01) * (q_band + q_trail * 0.6 + q_secondary) * sweepIntensity * 0.01 * bandOpacity * 0.01
                 + q_edge_rgb * q_edge * edgeIntensity * 0.01;
    q_light += q_edge_rgb * q_edge * edgeGlow * 0.01;
    if (glowAmount > 0.5)
        q_light += q_band_color * pow(q_band, 2.6) * glowAmount * 0.01
                 * sweepIntensity * 0.012;
    if (sparkleAmount > 0.5) {
        vec2 q_cell = floor(fx_px(uv) / max(sparkleScale, 0.5));
        float q_sp = step(0.97, fx_hash(q_cell + vec2(seed,
                        floor(aurea.time.x * 6.0))));
        q_light += vec3(q_sp) * sparkleAmount * 0.01 * q_band
                 * q_src.a * 1.8;
    }
    if (viewMode > 1.5)
        return fx_out(vec4(vec3(clamp(abs(q_edge_signed), 0.0, 1.0)), 1.0));
    if (viewMode > 0.5)
        return fx_out(vec4(q_light, clamp(fx_luma(q_light), 0.0, 1.0)));
    vec3 q_base = fx_straight(q_src).rgb;
    vec3 q_col;
    float q_a;
    int q_rec = int(floor(lightReception + 0.5));
    if (q_rec == 2) {
        q_col = q_light;
        q_a = clamp(fx_luma(q_light) * 1.4, 0.0, 1.0);
    } else if (q_rec == 1) {
        q_col = q_base * q_src.a + q_light;
        q_a = clamp(max(q_src.a, fx_luma(q_light)), 0.0, 1.0);
    } else {
        q_col = q_base + q_light * max(q_src.a, 0.12);
        q_a = q_src.a;
    }
    q_col *= 1.0 - clamp(q_shadow, 0.0, 0.75);
    return fx_out(vec4(max(q_col, vec3(0.0)), clamp(q_a, 0.0, 1.0)));
}
""")],
    128))

# ============================ CC Mr. Smoothie ============================
# Smoothness label (not Softness); Sample A/B default mid-left / mid-right;
# Color Loop AB / BA / ABA / BAB, default AB.
PLUGINS.append(plug(
    "mr-smoothie", "CC Mr. Smoothie", "CC Stylize",
    "Repaints the layer with flowing color sampled along a line, indexed by a smoothed property of the flow layer.",
    [LAYER("flowLayer", "Flow Layer"),
     E("property", "Property", PROP8, 4),
     F("smoothness", "Smoothness", 20, 0, 200),
     P("sampleA", "Sample A", [0.25, 0.5]),
     P("sampleB", "Sample B", [0.75, 0.5]),
     A("phase", "Phase", 0),
     E("colorLoop", "Color Loop", ["AB", "BA", "ABA", "BAB"], 0),
     F("loopCount", "Color Cycles", 1, 0.1, 12),
     F("gradientMidpoint", "Gradient Midpoint (%)", 50, 1, 99),
     F("sampleRadius", "Sample Radius (px)", 6, 0, 120),
     B("useCustomColors", "Use Custom Colors", False),
     C("colorA", "Custom Color A", "#1B3A8F"),
     C("colorB", "Custom Color B", "#FFD23A"),
     C("colorMid", "Custom Mid Color", "#E84A8A"),
     F("midColorAmount", "Mid Color Amount (%)", 0, 0, 100),
     F("invertProperty", "Invert Property (%)", 0, 0, 100),
     F("propertyGamma", "Property Gamma", 1.0, 0.2, 3),
     F("propertyContrast", "Property Contrast (%)", 100, 0, 300),
     F("flowWarp", "Flow Warp (%)", 0, 0, 100),
     F("warpScale", "Warp Scale (%)", 45, 1, 200),
     F("warpSpeed", "Warp Speed", 0.4, 0, 5),
     F("phaseSpeed", "Phase Animation (deg/s)", 0, -360, 360),
     F("posterizeBands", "Posterize Bands", 0, 0, 32),
     F("hueRotate", "Gradient Hue Rotate (deg)", 0, -180, 180),
     E("alphaMode", "Alpha Mode",
       ["Source Alpha", "Flow Alpha", "Opaque"], 0),
     F("detailMix", "Source Detail Mix (%)", 12, 0, 100),
     F("gradientSaturation", "Gradient Saturation (%)", 100, 0, 300),
     F("gradientContrast", "Gradient Contrast (%)", 100, 0, 300),
     P("flowOffset", "Flow Offset", [0.0, 0.0]),
     F("bandSoftness", "Band Softness (%)", 50, 0, 100),
     F("flowOpacity", "Flow Opacity (%)", 100, 0, 100),
     SEED(), QUALITY(),
     VIEW(["Result", "Flow Property", "Gradient Line", "Source"])],
    [preset("Default"),
     preset("Liquid Flow", smoothness=42, colorLoop=2, phaseSpeed=36),
     preset("Psychedelic Bands", smoothness=7, colorLoop=3, loopCount=3.5, posterizeBands=9),
     preset("Hue Flow", property=6, smoothness=26, loopCount=1.6),
     preset("Liquid Metal", smoothness=30, sampleA=[0.12, 0.2], sampleB=[0.88, 0.85], detailMix=30),
     preset("Custom Sunset", useCustomColors=True, colorA="#2A1A5E", colorMid="#E84A8A", colorB="#FFD23A", midColorAmount=70, smoothness=34),
     preset("Custom Ocean", useCustomColors=True, colorA="#062A4A", colorMid="#12A5B8", colorB="#D8FFF2", midColorAmount=60, flowWarp=35, warpSpeed=0.7),
     preset("Alpha Flow", property=3, smoothness=38, alphaMode=1, colorLoop=2),
     preset("Warped Marble", flowWarp=72, warpScale=30, smoothness=24, loopCount=2.2),
     preset("Poster Flow", posterizeBands=6, smoothness=16, propertyContrast=150),
     preset("Reverse Stream", colorLoop=1, phaseSpeed=-48, smoothness=36),
     preset("Ping Pong Silk", colorLoop=2, loopCount=2.6, smoothness=48, detailMix=6),
     preset("Saturation Map", property=7, smoothness=22, hueRotate=70),
     preset("Soft Pastel", useCustomColors=True, colorA="#B8C8FF", colorMid="#FFC8E2", colorB="#FFF3C4", midColorAmount=65, smoothness=55)],
    [height_pass("flowLayer", "ob_property(q_s, property)", "smoothness"),
     (1.0, r"""
float ob_loop_map(float q_t) {
    int q_mode = int(floor(colorLoop + 0.5));
    float q_f = fract(q_t);
    if (q_mode == 1) return 1.0 - q_f;
    if (q_mode == 2) return 1.0 - abs(q_f * 2.0 - 1.0);
    if (q_mode == 3) return abs(q_f * 2.0 - 1.0);
    return q_f;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_src(uv);
    if (viewMode > 2.5) return q_src;
    vec4 q_hv = textureLod(fxa, uv + flowOffset, 0.0);
    float q_prop = mix(q_hv.x, 1.0 - q_hv.x, invertProperty * 0.01);
    q_prop = pow(clamp(q_prop, 0.0, 1.0), propertyGamma);
    q_prop = clamp((q_prop - 0.5) * propertyContrast * 0.01 + 0.5,
                   0.0, 1.0);
    if (flowWarp > 0.5) {
        vec2 q_wp = fx_px(uv) * (warpScale * 0.0018) + vec2(seed * 0.21);
        float q_w = fx_fbm(q_wp + vec2(aurea.time.x * warpSpeed * 0.22,
                                       -aurea.time.x * warpSpeed * 0.15), 4);
        q_prop = fract(q_prop + (q_w - 0.5) * flowWarp * 0.006);
    }
    float q_phase = (phase + aurea.time.x * phaseSpeed
                     * 0.01745329) / 6.2831853;
    float q_t = ob_loop_map(q_prop * loopCount + q_phase);
    float q_mid = gradientMidpoint * 0.01;
    q_t = q_t < q_mid ? q_t / max(q_mid, 0.01) * 0.5
                      : 0.5 + (q_t - q_mid) / max(1.0 - q_mid, 0.01) * 0.5;
    if (posterizeBands > 1.5) {
        float q_band_t = q_t * posterizeBands;
        float q_f = fract(q_band_t);
        q_t = (floor(q_band_t) + smoothstep(0.5 - bandSoftness * 0.005, 0.5 + bandSoftness * 0.005, q_f)) / posterizeBands;
    }
    q_t = clamp(q_t, 0.0, 1.0);
    vec3 q_col;
    if (useCustomColors > 0.5) {
        vec3 q_grad = q_t < 0.5 ? mix(colorA.rgb, colorMid.rgb, q_t * 2.0)
                                : mix(colorMid.rgb, colorB.rgb,
                                      (q_t - 0.5) * 2.0);
        vec3 q_two = mix(colorA.rgb, colorB.rgb, q_t);
        q_col = mix(q_two, q_grad, midColorAmount * 0.01);
    } else {
        vec2 q_pos = mix(sampleA, sampleB, q_t);
        if (sampleRadius > 0.5) {
            vec4 q_s = fx_blur_src(q_pos, sampleRadius,
                                   min(ob_taps(quality), 24));
            q_col = fx_straight(q_s).rgb;
        } else {
            q_col = fx_straight(fx_src(q_pos)).rgb;
        }
    }
    q_col = ob_sat(q_col, gradientSaturation * 0.01);
    q_col = (q_col - vec3(0.18)) * gradientContrast * 0.01 + vec3(0.18);
    if (hueRotate != 0.0)
        q_col = ob_hue(q_col, hueRotate * 0.01745329);
    if (detailMix > 0.5) {
        float q_detail = fx_luma(fx_straight(q_src).rgb);
        q_col *= mix(1.0, 0.45 + q_detail * 1.15, detailMix * 0.01);
    }
    float q_a = q_src.a;
    if (alphaMode > 1.5) q_a = 1.0;
    else if (alphaMode > 0.5) q_a = q_hv.y;
    if (viewMode > 1.5) {
        vec2 q_line = mix(sampleA, sampleB, clamp(uv.x, 0.0, 1.0));
        float q_d = length((uv - q_line)
                           * vec2(aurea.region.z, aurea.region.w));
        vec3 q_bg = fx_straight(fx_src(mix(sampleA, sampleB, uv.x))).rgb;
        return fx_out(vec4(mix(q_bg * 0.4, vec3(1.0),
                               smoothstep(3.0, 1.0, q_d)), 1.0));
    }
    if (viewMode > 0.5) return fx_out(vec4(vec3(q_prop), 1.0));
    return fx_out(vec4(max(q_col, vec3(0.0)), clamp(q_a * flowOpacity * 0.01, 0.0, 1.0)));
}
""")],
    64))

# ============================ CC Plastic ============================
# Ambient Light Color sits in the Light group; Dust in Shading between
# Diffuse and Specular. Defaults: Ambient 100, Diffuse 70, Specular 50,
# Roughness 0.05, Metal 50.
PLUGINS.append(plug(
    "plastic", "CC Plastic", "CC Stylize",
    "Wraps the layer in lit plastic relief shaped by a bump layer, with cut levels, dust and clearcoat shine.",
    [LAYER("bumpLayer", "Bump Layer"),
     E("property", "Property", PROP6, 3),
     F("softness", "Softness", 10, 0, 200),
     F("height", "Height", 25, -100, 100),
     F("cutMin", "Cut Min", 0, 0, 100),
     F("cutMax", "Cut Max", 100, 0, 100),
     E("lightUsing", "Using", ["Effect Light", "AE Lights"], 0),
     F("lightIntensity", "Light Intensity", 100, 0, 400),
     C("lightColor", "Light Color", "#FFFFFF"),
     E("lightType", "Light Type", ["Distant Light", "Point Light"], 0),
     F("lightHeight", "Light Height", 50, -100, 100),
     P("lightPosition", "Light Position", [0.25, 0.25]),
     A("lightDirection", "Light Direction", -45),
     C("ambientLightColor", "Ambient Light Color", "#FFFFFF"),
     F("ambient", "Ambient", 100, 0, 200),
     F("diffuse", "Diffuse", 70, 0, 200),
     F("dust", "Dust", 0, 0, 200),
     F("specular", "Specular", 50, 0, 200),
     F("roughness", "Roughness", 0.05, 0.001, 0.5),
     F("metal", "Metal", 50, 0, 100),
     C("plasticTint", "Plastic Tint", "#FFFFFF"),
     F("tintAmount", "Tint Amount (%)", 0, 0, 100),
     F("clearcoat", "Clearcoat (%)", 35, 0, 200),
     F("clearcoatRoughness", "Clearcoat Roughness", 0.08, 0.001, 0.5),
     F("fresnelAmount", "Fresnel Rim (%)", 30, 0, 200),
     C("envColor", "Environment Color", "#D8E6F5"),
     F("envReflection", "Environment Reflection (%)", 28, 0, 200),
     F("invertBump", "Invert Bump (%)", 0, 0, 100),
     F("bumpGamma", "Bump Gamma", 1.0, 0.2, 3),
     F("cutSoftness", "Cut Softness (%)", 12, 0, 100),
     F("edgeHighlight", "Edge Highlight (%)", 28, 0, 200),
     F("shadowAmount", "Inner Shadow (%)", 26, 0, 100),
     F("lightFalloff", "Point Light Falloff (%)", 40, 0, 100),
     F("wrinkleAmount", "Wrinkle (%)", 0, 0, 100),
     F("wrinkleScale", "Wrinkle Scale (%)", 55, 1, 200),
     SEED(), QUALITY(),
     VIEW(["Result", "Height Map", "Normals", "Cut Matte"])],
    [preset("Default"),
     preset("Shrink Wrap", softness=6, height=52, specular=115, roughness=0.03, clearcoat=90, wrinkleAmount=30),
     preset("UI Button", softness=20, cutMin=38, cutMax=62, height=64, clearcoat=70),
     preset("Dusty Matte", dust=85, specular=14, roughness=0.34, ambient=80),
     preset("Toy Plastic", plasticTint="#FF5A4A", tintAmount=55, height=44, specular=90, clearcoat=80),
     preset("Line Art", cutMin=66, cutMax=44, height=95, ambient=8, diffuse=6, dust=70, specular=75, roughness=0.3),
     preset("Grunge Texture", softness=4, height=20, cutMin=36, cutMax=48, dust=45, wrinkleAmount=55),
     preset("Chrome Plastic", metal=100, roughness=0.025, specular=130, envReflection=85),
     preset("Frosted Cover", roughness=0.42, specular=22, dust=35, envColor="#EDF4FA", clearcoat=12),
     preset("Point Lit Relief", lightType=1, lightPosition=[0.72, 0.24], height=58, specular=95),
     preset("Warm Ambient", ambientLightColor="#FFD9B0", ambient=115, lightColor="#FFF1DE", height=40),
     preset("Blueprint", plasticTint="#2A5CFF", tintAmount=70, cutMin=58, cutMax=40, dust=55, ambient=35),
     preset("Deep Emboss", height=92, softness=14, shadowAmount=60, edgeHighlight=75),
     preset("Soft Vinyl", height=30, roughness=0.2, specular=38, clearcoat=45, fresnelAmount=55)],
    [height_pass("bumpLayer", "ob_prop6(q_s, property)", "softness"),
     (1.0, SURF_GLSL + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_hv = textureLod(fxa, uv, 0.0);
    float q_h = mix(q_hv.x, 1.0 - q_hv.x, invertBump * 0.01);
    q_h = pow(clamp(q_h, 0.0, 1.0), bumpGamma);
    float q_lo = cutMin * 0.01;
    float q_hi = cutMax * 0.01;
    float q_soft = max(cutSoftness * 0.01, 0.004);
    float q_cut;
    if (q_hi >= q_lo)
        q_cut = smoothstep(q_lo - q_soft, q_lo + q_soft, q_h)
              * (1.0 - smoothstep(q_hi - q_soft, q_hi + q_soft, q_h)
                 * step(q_hi, 0.995));
    else
        q_cut = 1.0 - smoothstep(q_hi - q_soft, q_hi + q_soft, q_h)
                    * (1.0 - smoothstep(q_lo - q_soft, q_lo + q_soft, q_h));
    float q_relief = clamp((q_h - q_lo) / max(abs(q_hi - q_lo), 0.05),
                           0.0, 1.0);
    if (q_hi < q_lo) q_relief = 1.0 - q_relief;
    vec2 q_g = ob_grad(uv, max(softness * 0.35, 1.5));
    q_g *= height * 0.022 * (1.0 - invertBump * 0.02);
    if (wrinkleAmount > 0.5) {
        vec2 q_wp = fx_px(uv) * (wrinkleScale * 0.004)
                  + vec2(seed * 0.23);
        q_g += (vec2(fx_fbm(q_wp, 4), fx_fbm(q_wp + vec2(31.7), 4))
                - vec2(0.5)) * wrinkleAmount * 0.006;
    }
    vec3 q_n = normalize(vec3(-q_g * 2.6, 1.0));
    if (viewMode > 2.5) return fx_out(vec4(vec3(q_cut), 1.0));
    if (viewMode > 1.5) return fx_out(vec4(q_n * 0.5 + 0.5, 1.0));
    if (viewMode > 0.5) return fx_out(vec4(vec3(q_h), 1.0));
    vec4 q_src = fx_src(uv);
    vec3 q_albedo = fx_straight(q_src).rgb;
    q_albedo = mix(q_albedo, plasticTint.rgb
                   * (0.35 + fx_luma(q_albedo)), tintAmount * 0.01);
    vec3 q_l = ob_light_dir(uv, lightUsing, lightType, lightPosition,
                            lightHeight, lightDirection);
    float q_fall = 1.0;
    if (lightType > 0.5 || lightUsing > 0.5)
        q_fall = 1.0 / (1.0 + lightFalloff * 0.05
                        * pow(length((lightPosition - uv) * 2.0), 2.0));
    float q_ndl = max(dot(q_n, q_l), 0.0);
    float q_spec = ob_spec(q_n, q_l, roughness);
    float q_coat = ob_spec(q_n, q_l, clearcoatRoughness);
    float q_metal = metal * 0.01;
    float q_fres = pow(1.0 - clamp(q_n.z, 0.0, 1.0), 3.0)
                 * fresnelAmount * 0.01;
    vec3 q_col = q_albedo * (ambientLightColor.rgb * ambient * 0.01
                 + diffuse * 0.01 * q_ndl * (1.0 - q_metal * 0.65)
                 * lightColor.rgb * lightIntensity * 0.01 * q_fall);
    q_col += mix(lightColor.rgb, q_albedo + vec3(0.3), q_metal)
           * q_spec * specular * 0.01 * lightIntensity * 0.01 * q_fall;
    q_col += lightColor.rgb * q_coat * clearcoat * 0.01
           * lightIntensity * 0.008 * q_fall;
    // dust: pale scatter strongest at grazing angles / in crevices
    float q_graze = pow(1.0 - clamp(q_n.z, 0.0, 1.0), 1.6);
    q_col += vec3(0.82, 0.80, 0.76) * dust * 0.01
           * (q_graze * 0.7 + (1.0 - q_relief) * 0.3) * q_ndl;
    vec3 q_env = envColor.rgb * envReflection * 0.01
               * (0.3 + 0.7 * clamp(q_n.y * -0.5 + 0.5, 0.0, 1.0));
    q_col += q_env * (q_fres + 0.1 * q_relief);
    q_col += envColor.rgb * q_fres;
    q_col += lightColor.rgb * edgeHighlight * 0.01
           * smoothstep(0.2, 0.85, length(q_g)) * q_spec;
    q_col *= 1.0 - shadowAmount * 0.01 * (1.0 - q_relief) * (1.0 - q_ndl);
    float q_a = clamp(max(q_src.a, q_hv.y) * mix(0.35, 1.0, q_cut),
                      0.0, 1.0);
    if (q_src.a > 0.01) q_a = max(q_a, q_src.a * 0.85);
    return fx_out(vec4(max(q_col, vec3(0.0)), q_a));
}
""")],
    64))

# ============================ CC RepeTile ============================
# Original Expand defaults 0 (no tiling); promo defaults 240 px each side.
# Tiling default Unfold. Margin covers expansion beyond the layer box.
PLUGINS.append(plug(
    "repetile", "CC RepeTile", "CC Stylize",
    "Extends the layer beyond its bounds with repeated tiles in sixteen patterns, blending the borders seamless.",
    [F("expandRight", "Expand Right", 240, 0, 2000),
     F("expandLeft", "Expand Left", 240, 0, 2000),
     F("expandDown", "Expand Down", 240, 0, 2000),
     F("expandUp", "Expand Up", 240, 0, 2000),
     E("tiling", "Tiling",
       ["Repeat", "Checker Flip H", "Checker Flip V", "Unfold",
        "Checker 180", "Checker Flip 45", "Checker 90 CW", "Checker 90 CCW",
        "Rosette", "Random", "None", "Turn CW", "Turn CCW", "Twist",
        "Slide", "Brick"], 3),
     F("blendBorders", "Blend Borders", 0, 0, 100),
     F("tileScale", "Tile Scale (%)", 100, 10, 400),
     P("tileOffset", "Tile Offset", [0.0, 0.0]),
     F("gapAmount", "Gap Width (px)", 0, 0, 60),
     C("gapColor", "Gap Color", "#0E1116"),
     F("perTileHue", "Per-Tile Hue Shift (deg)", 0, 0, 180),
     F("rotationJitter", "Rotation Jitter (deg)", 0, 0, 180),
     F("scaleJitter", "Scale Jitter (%)", 0, 0, 100),
     F("fadeEdges", "Fade Outer Edges (%)", 0, 0, 100),
     F("borderWidth", "Tile Border (px)", 0, 0, 32),
     C("borderColor", "Border Color", "#FFFFFF"),
     F("scrollSpeed", "Scroll Speed (px/s)", 0, -500, 500),
     A("scrollDirection", "Scroll Direction", 90),
     F("centerTileBoost", "Center Tile Boost (%)", 0, 0, 100),
     F("outerDim", "Outer Tile Dim (%)", 0, 0, 100),
     F("blendSoftness", "Blend Softness (%)", 50, 0, 100),
     B("keepOriginalOnTop", "Keep Original On Top", True),
     F("tileOpacity", "Tile Opacity (%)", 100, 0, 100),
     F("huePerRing", "Hue Shift Per Ring (deg)", 0, 0, 90),
     F("radialFade", "Radial Fade (%)", 0, 0, 100),
     F("tileBlur", "Tile Blur (px)", 0, 0, 40),
     F("checkerDim", "Checker Dim (%)", 0, 0, 100),
     F("aspectStretch", "Aspect Stretch (%)", 100, 25, 400),
     F("innerGlow", "Center Glow (%)", 0, 0, 200),
     C("innerGlowColor", "Center Glow Color", "#FFE9B8"),
     F("shadowAmount", "Tile Shadow (%)", 0, 0, 100),
     SEED(), QUALITY(),
     VIEW(["Result", "Tile IDs", "Blend Mask", "Source"])],
    [preset("Default"),
     preset("Seamless Background", tiling=0, blendBorders=28, expandRight=600, expandLeft=600, expandDown=600, expandUp=600),
     preset("Rosette Pattern", tiling=8, expandRight=420, expandLeft=420, expandDown=420, expandUp=420),
     preset("Brick Wall", tiling=15, blendBorders=12, gapAmount=4),
     preset("Checker Flip", tiling=1, blendBorders=18),
     preset("Random Collage", tiling=9, perTileHue=45, rotationJitter=24, scaleJitter=18),
     preset("Twist Kaleido", tiling=13, expandRight=520, expandLeft=520, expandDown=520, expandUp=520),
     preset("Slide Streaks", tiling=14, blendBorders=35),
     preset("Turntable", tiling=11, perTileHue=30),
     preset("Faded Frame", fadeEdges=75, outerDim=45, centerTileBoost=30),
     preset("Scrolling Pattern", scrollSpeed=60, tiling=3, blendBorders=20),
     preset("Grout Tiles", tiling=0, gapAmount=7, borderWidth=2, borderColor="#E8E2D4"),
     preset("Small Repeat", tileScale=45, tiling=0, blendBorders=22, expandRight=700, expandLeft=700, expandDown=700, expandUp=700),
     preset("None But Blended", tiling=10, blendBorders=60, expandRight=160, expandLeft=160, expandDown=160, expandUp=160)],
    [(1.0, r"""
vec2 ob_tile_transform(vec2 q_f, vec2 q_id, float q_mode) {
    int q_m = int(floor(q_mode + 0.5));
    vec2 q_c = q_f - vec2(0.5);
    float q_par = mod(q_id.x + q_id.y, 2.0);
    float q_px = mod(q_id.x, 2.0);
    float q_py = mod(q_id.y, 2.0);
    if (q_m == 1) { if (q_px > 0.5) q_c.x = -q_c.x; }
    else if (q_m == 2) { if (q_py > 0.5) q_c.y = -q_c.y; }
    else if (q_m == 3) {
        if (q_px > 0.5) q_c.x = -q_c.x;
        if (q_py > 0.5) q_c.y = -q_c.y;
    }
    else if (q_m == 4) { if (q_par > 0.5) q_c = -q_c; }
    else if (q_m == 5) { if (q_par > 0.5) q_c = q_c.yx; }
    else if (q_m == 6) { if (q_par > 0.5) q_c = vec2(-q_c.y, q_c.x); }
    else if (q_m == 7) { if (q_par > 0.5) q_c = vec2(q_c.y, -q_c.x); }
    else if (q_m == 8) {
        float q_k = mod(q_id.x + q_id.y * 2.0, 4.0);
        if (q_k > 2.5) q_c = vec2(q_c.y, -q_c.x);
        else if (q_k > 1.5) q_c = -q_c;
        else if (q_k > 0.5) q_c = vec2(-q_c.y, q_c.x);
        if (q_px > 0.5) q_c.x = -q_c.x;
    }
    else if (q_m == 9) {
        float q_h = fx_hash(q_id + vec2(seed * 0.41));
        if (q_h < 0.25) q_c.x = -q_c.x;
        else if (q_h < 0.5) q_c.y = -q_c.y;
        else if (q_h < 0.75) q_c = -q_c;
        else q_c = q_c.yx;
    }
    else if (q_m == 11) {
        float q_k = mod(q_id.x, 4.0);
        if (q_k > 2.5) q_c = vec2(q_c.y, -q_c.x);
        else if (q_k > 1.5) q_c = -q_c;
        else if (q_k > 0.5) q_c = vec2(-q_c.y, q_c.x);
    }
    else if (q_m == 12) {
        float q_k = mod(q_id.y, 4.0);
        if (q_k > 2.5) q_c = vec2(-q_c.y, q_c.x);
        else if (q_k > 1.5) q_c = -q_c;
        else if (q_k > 0.5) q_c = vec2(q_c.y, -q_c.x);
    }
    else if (q_m == 13) {
        float q_k = mod(q_id.x - q_id.y, 4.0);
        if (q_k > 2.5) q_c = vec2(q_c.y, -q_c.x);
        else if (q_k > 1.5) q_c = -q_c;
        else if (q_k > 0.5) q_c = vec2(-q_c.y, q_c.x);
        if (q_par > 0.5) q_c.y = -q_c.y;
    }
    else if (q_m == 14) {
        q_c.x = clamp(q_c.x + q_id.y * 0.0, -0.5, 0.5);
        q_c = vec2(q_c.x, q_c.y);
    }
    return q_c + vec2(0.5);
}
vec4 aurea_main(vec2 uv) {
    if (viewMode > 2.5) return fx_src(uv);
    vec2 q_luv = aurea_layer_uv(uv);
    vec2 q_layer_px = max(aurea.layer.xy, vec2(1.0));
    vec2 q_p = q_luv * q_layer_px;
    if (scrollSpeed != 0.0)
        q_p += fx_dir(scrollDirection)
             * (aurea.time.x * scrollSpeed);
    q_p += tileOffset * q_layer_px;
    vec2 q_tile_px = q_layer_px * (tileScale * 0.01) * vec2(aspectStretch * 0.01, 1.0);
    vec2 q_tp = q_p / q_tile_px;
    if (tiling > 14.5 && mod(floor(q_tp.y), 2.0) > 0.5)
        q_tp.x += 0.5;                       // Brick row offset
    if (tiling > 13.5 && tiling < 14.5)
        q_tp.x += floor(q_tp.y) * 0.5;       // Slide shear
    vec2 q_id = floor(q_tp);
    vec2 q_f = fract(q_tp);
    vec2 q_suv = ob_tile_transform(q_f, q_id, tiling);
    if (rotationJitter > 0.5 || scaleJitter > 0.5) {
        float q_h = fx_hash(q_id + vec2(seed * 0.67));
        float q_ang = (q_h - 0.5) * rotationJitter * 0.01745329;
        float q_sc = 1.0 + (fx_hash(q_id + vec2(seed, 7.7)) - 0.5)
                   * scaleJitter * 0.01;
        q_suv = vec2(0.5) + fx_rot(q_suv - vec2(0.5), q_ang) * q_sc;
    }
    vec4 q_col = tileBlur > 0.5 ? fx_blur_src(aurea_uv_from_layer(clamp(q_suv, vec2(0.0), vec2(1.0))), tileBlur, min(ob_taps(quality), 24)) : fx_src(aurea_uv_from_layer(clamp(q_suv, vec2(0.0), vec2(1.0))));
    // Blend Borders: cross-fade near tile edges with the neighbour tile
    float q_blend_mask = 0.0;
    if (blendBorders > 0.5 && tiling < 9.5 || blendBorders > 0.5
        && tiling > 10.5) {
        float q_bw = blendBorders * 0.01 * 0.5;
        vec2 q_edge = min(q_f, vec2(1.0) - q_f);
        float q_d = min(q_edge.x, q_edge.y);
        float q_w = (1.0 - smoothstep(0.0, max(q_bw, 0.001), q_d)) * 0.5;
        q_w *= mix(0.55, 1.0, blendSoftness * 0.01);
        vec2 q_mirror_f = vec2(q_f.x < 0.5 ? -q_f.x : 2.0 - q_f.x,
                               q_f.y < 0.5 ? -q_f.y : 2.0 - q_f.y);
        vec2 q_n_id = q_id + vec2(q_f.x < 0.5 ? -1.0 : 1.0,
                                  q_f.y < 0.5 ? -1.0 : 1.0);
        vec2 q_n_suv = ob_tile_transform(fract(q_mirror_f), q_n_id, tiling);
        vec4 q_neigh = fx_src(aurea_uv_from_layer(clamp(q_n_suv, vec2(0.0),
                                                        vec2(1.0))));
        q_col = mix(q_col, q_neigh, clamp(q_w, 0.0, 0.5));
        q_blend_mask = q_w;
    }
    vec3 q_rgb = fx_straight(q_col).rgb;
    float q_alpha = q_col.a;
    if (perTileHue > 0.5) {
        float q_h = (fx_hash(q_id + vec2(seed * 1.13)) - 0.5)
                  * perTileHue / 360.0;
        q_rgb = ob_hue(q_rgb, q_h * 6.2831853);
    }
    float q_is_center = step(abs(q_id.x) + abs(q_id.y), 0.5);
    float q_ring = max(abs(q_id.x), abs(q_id.y));
    q_rgb *= 1.0 + centerTileBoost * 0.01 * q_is_center;
    q_rgb *= 1.0 - outerDim * 0.01 * clamp(q_ring / 3.0, 0.0, 1.0);
    if (huePerRing > 0.5) q_rgb = ob_hue(q_rgb, q_ring * huePerRing * 0.01745329);
    q_rgb *= 1.0 - checkerDim * 0.01 * mod(q_id.x + q_id.y, 2.0);
    q_rgb *= 1.0 - shadowAmount * 0.01 * smoothstep(0.35, 0.0, min(q_f.x, q_f.y));
    q_rgb += innerGlowColor.rgb * innerGlow * 0.01 * q_is_center * exp(-length(q_f - vec2(0.5)) * 3.0);
    q_alpha *= tileOpacity * 0.01 * mix(1.0, clamp(1.0 - q_ring / 4.0, 0.0, 1.0), radialFade * 0.01);
    // gaps and borders in tile-pixel space
    vec2 q_in_px = q_f * q_tile_px;
    float q_edge_px = min(min(q_in_px.x, q_tile_px.x - q_in_px.x),
                          min(q_in_px.y, q_tile_px.y - q_in_px.y));
    if (borderWidth > 0.05) {
        float q_b = 1.0 - smoothstep(borderWidth, borderWidth + 1.0,
                                     q_edge_px);
        q_rgb = mix(q_rgb, borderColor.rgb, q_b);
        q_alpha = max(q_alpha, q_b);
    }
    if (gapAmount > 0.05) {
        float q_gap = 1.0 - smoothstep(gapAmount * 0.5,
                                       gapAmount * 0.5 + 1.0, q_edge_px);
        q_rgb = mix(q_rgb, gapColor.rgb, q_gap);
        q_alpha = max(q_alpha, q_gap);
    }
    // expansion extents (layer pixels beyond each side)
    vec2 q_orig_p = q_luv * q_layer_px;
    float q_in_x = smoothstep(-expandLeft - 1.0, -expandLeft + 1.0,
                              q_orig_p.x)
                 * (1.0 - smoothstep(q_layer_px.x + expandRight - 1.0,
                                     q_layer_px.x + expandRight + 1.0,
                                     q_orig_p.x));
    float q_in_y = smoothstep(-expandUp - 1.0, -expandUp + 1.0,
                              q_orig_p.y)
                 * (1.0 - smoothstep(q_layer_px.y + expandDown - 1.0,
                                     q_layer_px.y + expandDown + 1.0,
                                     q_orig_p.y));
    float q_inside = q_in_x * q_in_y;
    if (tiling > 9.5 && tiling < 10.5) {
        // None: only the original tile
        q_inside *= step(0.0, q_orig_p.x)
                  * step(q_orig_p.x, q_layer_px.x)
                  * step(0.0, q_orig_p.y)
                  * step(q_orig_p.y, q_layer_px.y);
        q_rgb = fx_straight(fx_src(uv)).rgb;
        q_alpha = fx_src(uv).a;
    }
    if (fadeEdges > 0.5) {
        float q_fade = smoothstep(0.0, fadeEdges * 0.01, q_inside);
        q_alpha *= mix(1.0, q_fade, 0.85);
    }
    q_alpha *= q_inside;
    if (keepOriginalOnTop > 0.5) {
        vec4 q_orig = fx_src(uv);
        float q_on = step(0.0, q_luv.x) * step(q_luv.x, 1.0)
                   * step(0.0, q_luv.y) * step(q_luv.y, 1.0);
        q_rgb = mix(q_rgb, fx_straight(q_orig).rgb, q_on * q_orig.a);
        q_alpha = max(q_alpha, q_on * q_orig.a);
    }
    if (viewMode > 1.5)
        return fx_out(vec4(vec3(q_blend_mask * 2.0, q_inside, 0.0), 1.0));
    if (viewMode > 0.5) {
        vec2 q_h = fx_hash2(q_id + vec2(seed));
        return fx_out(vec4(q_h, q_is_center, 1.0));
    }
    return fx_out(vec4(max(q_rgb, vec3(0.0)), clamp(q_alpha, 0.0, 1.0)));
}
""")],
    1024))
