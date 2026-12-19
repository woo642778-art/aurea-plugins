#!/usr/bin/env python3
"""HitFilm Ignite Pro signature effects (omitted by Claude).
hx_all is Boris FX Silhouette, so no overlap."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from suites_common import F, I, B, E, C, P, A, plug, presets13, write_plugins

V, VD = "ignite-pro", "FXhome"
PLUGINS = []

def add(slug, name, cat, summary, params, presets, body, margin=160):
    PLUGINS.append(plug(slug, name, V, VD, cat, summary, params,
                        presets13(presets), body, margin=margin))

add("rain-on-glass", "Rain on Glass", "Ignite Pro Particles",
    "Rain droplets on a window: refracting drops, running streaks, "
    "mist and bokeh background blur.",
    [F("dropAmount", "Drop Amount (%)", 60, 0, 300),
     F("dropSize", "Drop Size (px)", 9, 1, 60),
     F("refraction", "Refraction (px)", 26, 0, 200),
     F("runAmount", "Running Drops (%)", 45, 0, 100),
     F("runSpeed", "Run Speed (px/s)", 55, 0, 600),
     F("mistAmount", "Mist (%)", 30, 0, 100),
     F("bgBlur", "Background Blur (px)", 10, 0, 80),
     F("highlight", "Drop Highlight (%)", 65, 0, 200),
     C("highlightColor", "Highlight Color", "#EAF4FF"),
     F("trailAmount", "Trail Amount (%)", 40, 0, 100),
     F("sourceBlend", "Source Blend (%)", 100, 0, 100)],
    [("Light Rain", dict(dropAmount=35, mistAmount=18, bgBlur=6)),
     ("Heavy Downpour", dict(dropAmount=170, runAmount=90, mistAmount=60)),
     ("Mist Only", dict(dropAmount=18, mistAmount=90, bgBlur=22)),
     ("Big Drops", dict(dropSize=22, dropAmount=55, refraction=55)),
     ("Fine Condensation", dict(dropSize=4, dropAmount=190, mistAmount=55)),
     ("Running Streaks", dict(runAmount=100, runSpeed=150, trailAmount=90)),
     ("Night Window", dict(highlightColor="#9AC8FF", highlight=110, bgBlur=18)),
     ("Golden Hour", dict(highlightColor="#FFD9A0", highlight=120)),
     ("Sharp Background", dict(bgBlur=0, dropAmount=80)),
     ("Dreamy Bokeh", dict(bgBlur=42, dropSize=14, mistAmount=45)),
     ("Sprinkling", dict(dropAmount=26, runAmount=12, mistAmount=10)),
     ("Storm Glass", dict(dropAmount=240, runSpeed=240, mistAmount=80, refraction=70)),
     ("Subtle", dict(dropAmount=30, refraction=14, mistAmount=14))],
    r"""
vec4 aurea_main(vec2 uv) {
    float q_t = sm_time();
    vec2 q_px = fx_px(uv);
    vec4 q_bg = fx_straight(fx_blur_src(uv, bgBlur, 24));
    vec3 q_col = q_bg.rgb * (sourceBlend * 0.01);
    q_col = mix(q_col, vec3(fx_luma(q_col)) * vec3(0.92, 0.98, 1.08),
                mistAmount * 0.004);
    float q_cell_size = max(dropSize * 3.4, 8.0);
    vec2 q_cell = floor(q_px / q_cell_size);
    float q_drop = 0.0; vec2 q_refr = vec2(0.0); float q_hi = 0.0;
    for (int q_y = -1; q_y <= 1; ++q_y) {
        for (int q_x = -1; q_x <= 1; ++q_x) {
            vec2 q_c = q_cell + vec2(float(q_x), float(q_y));
            vec2 q_h = fx_hash2(q_c + seed);
            if (q_h.x > clamp(dropAmount * 0.014, 0.0, 1.0)) continue;
            float q_run = step(1.0 - runAmount * 0.01, q_h.y);
            float q_ypos = fract(q_h.y * 7.0 + q_t * runSpeed / max(aurea.region.w, 1.0) * q_run);
            vec2 q_p = (q_c + vec2(q_h.x, q_ypos)) * q_cell_size;
            vec2 q_rel = q_px - q_p;
            q_rel.y *= 1.0 - q_run * 0.45;
            float q_r = dropSize * (0.55 + q_h.y * 0.9);
            float q_d = length(q_rel);
            float q_m = smoothstep(q_r, q_r * 0.55, q_d);
            if (q_m > q_drop) {
                q_drop = q_m;
                q_refr = -q_rel / max(q_r, 1.0) * refraction;
                q_hi = smoothstep(q_r * 0.75, 0.0, length(q_rel + vec2(q_r * 0.35, q_r * 0.4)));
            }
            float q_trail = exp(-abs(q_rel.x) / max(dropSize * 0.32, 0.5))
                          * smoothstep(dropSize * 6.0, 0.0, -q_rel.y)
                          * step(0.0, -q_rel.y) * q_run;
            q_drop = max(q_drop, q_trail * trailAmount * 0.008);
        }
    }
    vec4 q_through = fx_straight(fx_src(uv + fx_uv(q_refr)));
    q_col = mix(q_col, q_through.rgb * 1.06, q_drop * 0.92);
    q_col += highlightColor.rgb * q_hi * highlight * 0.008;
    return fx_out(vec4(max(q_col, vec3(0.0)),
                       max(q_bg.a, q_drop)));
}
""")

add("heat-distortion", "Heat Distortion", "Ignite Pro Distort",
    "Rising heat shimmer distortion with turbulence, falloff mask and "
    "chromatic fringing.",
    [F("amount", "Distortion Amount (px)", 14, 0, 160),
     F("scale", "Noise Scale", 6, 0.5, 40),
     F("riseSpeed", "Rise Speed (%)", 100, -300, 400),
     F("turbulence", "Turbulence (%)", 55, 0, 200),
     F("maskHeight", "Mask Height (%)", 65, 0, 100),
     F("maskSoftness", "Mask Softness (%)", 45, 0, 100),
     P("maskCenter", "Mask Center", [0.5, 0.75]),
     F("chromaAmount", "Chromatic Fringe (px)", 2.5, 0, 40),
     F("detail", "Detail (%)", 50, 0, 100),
     B("invertMask", "Invert Mask", False)],
    [("Desert Shimmer", dict(amount=20, scale=8, maskHeight=55)),
     ("Engine Exhaust", dict(amount=30, maskCenter=[0.5, 0.6], turbulence=95)),
     ("Subtle Haze", dict(amount=6, turbulence=30)),
     ("Extreme Heat", dict(amount=70, turbulence=140, chromaAmount=8)),
     ("Full Frame", dict(maskHeight=100, maskSoftness=90, amount=18)),
     ("Ground Only", dict(maskHeight=30, maskCenter=[0.5, 0.92], amount=24)),
     ("Fine Shimmer", dict(scale=16, amount=10, detail=90)),
     ("Coarse Waves", dict(scale=2.4, amount=26, detail=20)),
     ("Fast Rise", dict(riseSpeed=260, amount=20)),
     ("Slow Simmer", dict(riseSpeed=38, amount=12)),
     ("Chroma Heat", dict(chromaAmount=14, amount=24)),
     ("Top Mask", dict(invertMask=True, maskCenter=[0.5, 0.2], amount=20)),
     ("Mirage", dict(amount=42, scale=4, maskHeight=48, turbulence=80))],
    r"""
vec4 aurea_main(vec2 uv) {
    float q_t = sm_time() * riseSpeed * 0.01;
    vec2 q_p = uv * scale;
    float q_n1 = fx_fbm(q_p + vec2(0.0, -q_t * 1.6) + seed, 5);
    float q_n2 = fx_fbm(q_p * mix(1.0, 2.6, detail * 0.01)
                        + vec2(7.0, -q_t * 2.3) + seed, 4);
    vec2 q_disp = vec2(q_n1 - 0.5, (q_n2 - 0.5) * 0.55)
                * amount * (0.6 + turbulence * 0.008);
    float q_d = length((uv - maskCenter) * vec2(1.0, 1.5));
    float q_mask = smoothstep(maskHeight * 0.01 + maskSoftness * 0.004,
                              maskHeight * 0.01 - maskSoftness * 0.004, q_d);
    if (invertMask > 0.5) q_mask = 1.0 - q_mask;
    vec2 q_uv = uv + fx_uv(q_disp * q_mask);
    vec2 q_co = fx_uv(vec2(chromaAmount * q_mask, 0.0));
    vec4 q_c = fx_straight(fx_src(q_uv));
    q_c.r = fx_straight(fx_src(q_uv + q_co)).r;
    q_c.b = fx_straight(fx_src(q_uv - q_co)).b;
    return fx_out(q_c);
}
""", margin=128)

add("lightsword", "Lightsword", "Ignite Pro Lights",
    "Energy blade between two points: white-hot core, colored glow, "
    "flicker, sparks and endpoint flares.",
    [P("pointA", "Point A", [0.24, 0.82]),
     P("pointB", "Point B", [0.76, 0.2]),
     C("bladeColor", "Blade Color", "#3FA9FF"),
     C("coreColor", "Core Color", "#FFFFFF"),
     F("coreWidth", "Core Width (px)", 5, 0.5, 60),
     F("glowWidth", "Glow Width (px)", 34, 1, 300),
     F("glowAmount", "Glow (%)", 90, 0, 300),
     F("flickerAmount", "Flicker (%)", 28, 0, 100),
     F("flickerSpeed", "Flicker Speed (Hz)", 18, 0, 50),
     F("humAmount", "Hum Vibration (px)", 1.6, 0, 30),
     F("sparkAmount", "Sparks (%)", 22, 0, 100),
     F("endpointFlare", "Endpoint Flare (%)", 45, 0, 200),
     F("sourceBlend", "Source Blend (%)", 100, 0, 100)],
    [("Blue Blade", dict(bladeColor="#3FA9FF")),
     ("Red Blade", dict(bladeColor="#FF2A2A", glowAmount=110)),
     ("Green Blade", dict(bladeColor="#3AFF6A")),
     ("Purple Blade", dict(bladeColor="#B44AFF")),
     ("Yellow Blade", dict(bladeColor="#FFD23A")),
     ("White Blade", dict(bladeColor="#EAF2FF", glowAmount=70)),
     ("Thin Saber", dict(coreWidth=2.6, glowWidth=18)),
     ("Thick Saber", dict(coreWidth=11, glowWidth=64, glowAmount=130)),
     ("Unstable Blade", dict(flickerAmount=85, humAmount=5, sparkAmount=80)),
     ("Calm Blade", dict(flickerAmount=6, humAmount=0.4)),
     ("Vertical Blade", dict(pointA=[0.5, 0.9], pointB=[0.5, 0.12])),
     ("Cross Guard Feel", dict(endpointFlare=160, glowWidth=48)),
     ("Dark Side Crackle", dict(bladeColor="#FF4A2A", flickerSpeed=34, sparkAmount=95, humAmount=4))],
    r"""
vec4 aurea_main(vec2 uv) {
    float q_t = sm_time();
    vec4 q_src = fx_straight(fx_src(uv));
    vec2 q_px = fx_px(uv);
    vec2 q_a = fx_px(pointA); vec2 q_b = fx_px(pointB);
    vec2 q_ab = q_b - q_a;
    float q_h = clamp(dot(q_px - q_a, q_ab) / max(dot(q_ab, q_ab), 1e-5), 0.0, 1.0);
    vec2 q_closest = q_a + q_ab * q_h;
    float q_wob = sin(q_h * 40.0 - q_t * flickerSpeed * 3.0) * humAmount
                + (fx_noise(vec2(q_h * 18.0, q_t * 9.0)) - 0.5) * humAmount * 2.0;
    float q_d = length(q_px - q_closest) + q_wob * 0.4;
    float q_fl = 1.0 - flickerAmount * 0.005
               * (0.5 + 0.5 * sin(q_t * flickerSpeed * 6.28))
               - flickerAmount * 0.004 * fx_hash1(floor(q_t * 30.0) + seed);
    float q_core = smoothstep(coreWidth, coreWidth * 0.3, q_d);
    float q_glow = exp(-q_d / max(glowWidth * 0.32, 1.0)) * glowAmount * 0.01;
    float q_end = (exp(-length(q_px - q_a) / max(glowWidth, 1.0))
                 + exp(-length(q_px - q_b) / max(glowWidth, 1.0)))
                * endpointFlare * 0.008;
    float q_spark = 0.0;
    for (int q_i = 0; q_i < 22; ++q_i) {
        vec2 q_hh = fx_hash2(vec2(float(q_i) * 6.1, seed + floor(q_t * 7.0)));
        vec2 q_p = q_a + q_ab * q_hh.x
                 + (q_hh - 0.5) * glowWidth * 2.4;
        q_spark = max(q_spark, exp(-length(q_px - q_p) / 1.8) * q_hh.y);
    }
    vec3 q_col = q_src.rgb * (sourceBlend * 0.01);
    q_col += bladeColor.rgb * (q_glow + q_end) * q_fl;
    q_col += coreColor.rgb * q_core * 1.7 * q_fl;
    q_col += bladeColor.rgb * q_spark * sparkAmount * 0.014;
    return fx_out(vec4(max(q_col, vec3(0.0)),
                       max(q_src.a, clamp(q_core + q_glow * 0.6, 0.0, 1.0))));
}
""")

add("atomic-particles", "Atomic Particles", "Ignite Pro Particles",
    "Form-based particle field dissolving the layer into drifting "
    "atomic particles with fractal turbulence.",
    [F("particleAmount", "Particle Amount (%)", 70, 0, 100),
     F("particleSize", "Particle Size (px)", 3.2, 0.4, 24),
     F("dispersion", "Dispersion (px)", 90, 0, 700),
     A("dispersionDirection", "Dispersion Direction", 90),
     F("turbulence", "Turbulence (px)", 42, 0, 400),
     F("turbScale", "Turbulence Scale", 4, 0.4, 24),
     F("animationSpeed", "Animation Speed (%)", 100, -300, 400),
     F("glowAmount", "Glow (%)", 45, 0, 200),
     C("glowColor", "Glow Color", "#8AC8FF"),
     E("colorMode", "Color Mode", ["Layer Color", "Tint", "Gradient"], 0),
     C("tintColor", "Tint Color", "#FFB37A"),
     F("sourceFade", "Source Fade (%)", 55, 0, 100),
     F("depthSpread", "Depth Spread (%)", 40, 0, 100)],
    [("Dissolve Right", dict(particleAmount=92, dispersion=220, sourceFade=90)),
     ("Dissolve Up", dict(dispersionDirection=0, dispersion=200, particleAmount=90)),
     ("Gentle Drift", dict(particleAmount=45, dispersion=45, turbulence=60)),
     ("Explosion", dict(dispersion=420, turbulence=160, particleAmount=100)),
     ("Golden Atoms", dict(colorMode=1, tintColor="#FFC46A", glowColor="#FFD76A")),
     ("Blue Atoms", dict(colorMode=1, tintColor="#6AB4FF", glowColor="#8AC8FF")),
     ("Gradient Atoms", dict(colorMode=2, glowAmount=90)),
     ("Fine Dust", dict(particleSize=1.5, particleAmount=95, dispersion=160)),
     ("Chunky Particles", dict(particleSize=7.5, particleAmount=80)),
     ("Turbulent Storm", dict(turbulence=220, turbScale=2.2, dispersion=180)),
     ("Slow Motion", dict(animationSpeed=32, dispersion=130)),
     ("Reverse Form", dict(animationSpeed=-85, dispersion=190)),
     ("Glow Field", dict(glowAmount=150, particleAmount=85, dispersion=140))],
    r"""
vec4 aurea_main(vec2 uv) {
    float q_t = sm_time() * animationSpeed * 0.01;
    vec4 q_src = fx_straight(fx_src(uv));
    vec2 q_px = fx_px(uv);
    float q_cell_size = max(particleSize * 2.6, 4.0);
    vec2 q_cell = floor(q_px / q_cell_size);
    vec3 q_add = vec3(0.0); float q_alpha = 0.0;
    vec2 q_dir = fx_dir(dispersionDirection);
    for (int q_y = -2; q_y <= 2; ++q_y) {
        for (int q_x = -2; q_x <= 2; ++q_x) {
            vec2 q_c = q_cell + vec2(float(q_x), float(q_y));
            vec2 q_home = (q_c + 0.5) * q_cell_size;
            vec4 q_at = fx_straight(fx_src(fx_uv(q_home)));
            if (q_at.a < 0.04) continue;
            vec2 q_h = fx_hash2(q_c + seed);
            if (q_h.x > particleAmount * 0.01) continue;
            float q_prog = clamp(q_t * 0.14 + q_h.y * 0.5, 0.0, 1.0);
            vec2 q_turb = vec2(fx_fbm(q_home * 0.004 * turbScale + q_t * 0.22 + seed, 4),
                               fx_fbm(q_home * 0.004 * turbScale - q_t * 0.19 + seed + 8.0, 4)) - 0.5;
            vec2 q_p = q_home + q_dir * dispersion * q_prog * (0.4 + q_h.x)
                     + q_turb * turbulence * (0.3 + q_prog);
            float q_depth = 0.6 + q_h.y * depthSpread * 0.012;
            float q_d = length(q_px - q_p);
            float q_m = exp(-q_d / max(particleSize * q_depth, 0.3));
            vec3 q_col = q_at.rgb;
            int q_cm = int(floor(colorMode + 0.5));
            if (q_cm == 1) q_col = tintColor.rgb * (0.4 + fx_luma(q_at.rgb));
            else if (q_cm == 2) q_col = mix(glowColor.rgb, tintColor.rgb, q_h.y);
            q_add += q_col * q_m * (0.55 + glowAmount * 0.008) * q_at.a;
            q_alpha = max(q_alpha, clamp(q_m * q_at.a, 0.0, 1.0));
        }
    }
    vec3 q_col = q_src.rgb * (1.0 - sourceFade * 0.01 * particleAmount * 0.01)
               + q_add;
    return fx_out(vec4(max(q_col, vec3(0.0)),
                       max(q_src.a * (1.0 - sourceFade * 0.006), q_alpha)));
}
""", margin=384)

add("gleam", "Gleam", "Ignite Pro Lights",
    "Star gleam sparkles on bright spots with rotating rays and "
    "threshold control.",
    [F("threshold", "Threshold (%)", 66, 0, 100),
     F("amount", "Amount (%)", 90, 0, 300),
     F("rayLength", "Ray Length (px)", 90, 2, 600),
     F("rayCount", "Ray Count", 4, 2, 12),
     A("rayAngle", "Ray Angle", 45),
     F("raySharpness", "Ray Sharpness (%)", 70, 0, 100),
     C("gleamColor", "Gleam Color", "#FFF2D8"),
     F("density", "Density (%)", 55, 1, 100),
     F("twinkleSpeed", "Twinkle Speed (Hz)", 1.8, 0, 14),
     F("glowAmount", "Glow (%)", 50, 0, 200),
     F("sourceBlend", "Source Blend (%)", 100, 0, 100)],
    [("Jewel Gleam", dict(amount=130, rayLength=140, threshold=58)),
     ("Subtle Sparkle", dict(amount=45, threshold=80, rayLength=55)),
     ("Six Rays", dict(rayCount=6, rayLength=110)),
     ("Eight Rays", dict(rayCount=8, rayLength=120, amount=110)),
     ("Long Rays", dict(rayLength=300, raySharpness=88)),
     ("Soft Gleam", dict(raySharpness=25, glowAmount=110, rayLength=80)),
     ("Golden Gleam", dict(gleamColor="#FFD76A")),
     ("Blue Gleam", dict(gleamColor="#A8D8FF")),
     ("Dense Gleam", dict(density=100, threshold=42, rayLength=70)),
     ("Sparse Gleam", dict(density=22, threshold=76, rayLength=150)),
     ("Fast Twinkle", dict(twinkleSpeed=7, amount=115)),
     ("Still Gleam", dict(twinkleSpeed=0, amount=100)),
     ("Rotated Rays", dict(rayAngle=12, rayCount=4, rayLength=130))],
    r"""
vec4 aurea_main(vec2 uv) {
    float q_t = sm_time();
    vec4 q_src = fx_straight(fx_src(uv));
    vec2 q_px = fx_px(uv);
    float q_cell_size = max(rayLength * 1.5, 24.0);
    vec2 q_cell = floor(q_px / q_cell_size);
    vec3 q_add = vec3(0.0); float q_alpha = 0.0;
    for (int q_y = -1; q_y <= 1; ++q_y) {
        for (int q_x = -1; q_x <= 1; ++q_x) {
            vec2 q_c = q_cell + vec2(float(q_x), float(q_y));
            vec2 q_h = fx_hash2(q_c + seed);
            if (q_h.x > density * 0.01) continue;
            vec2 q_p = (q_c + 0.25 + q_h * 0.5) * q_cell_size;
            vec4 q_at = fx_straight(fx_src(fx_uv(q_p)));
            float q_hi = smoothstep(threshold * 0.01 - 0.06,
                                    threshold * 0.01 + 0.16,
                                    fx_luma(q_at.rgb) * q_at.a);
            if (q_hi < 0.02) continue;
            vec2 q_rel = q_px - q_p;
            float q_d = length(q_rel);
            float q_ang = atan(q_rel.y, q_rel.x) - rayAngle;
            float q_pow = mix(3.0, 26.0, raySharpness * 0.01);
            float q_ray = pow(abs(cos(q_ang * rayCount * 0.5)), q_pow)
                        * exp(-q_d / max(rayLength * 0.36, 1.0));
            float q_core = exp(-q_d / max(rayLength * 0.07, 0.8)) * 1.5;
            float q_tw = 0.72 + 0.28 * sin(q_t * twinkleSpeed * 6.28 + q_h.y * 70.0);
            float q_i = (q_ray + q_core) * q_hi * q_tw * amount * 0.011;
            q_add += gleamColor.rgb * q_i;
            q_alpha = max(q_alpha, clamp(q_i, 0.0, 1.0));
        }
    }
    vec4 q_blur = fx_straight(fx_blur_src(uv, rayLength * 0.22, 20));
    float q_glow = smoothstep(threshold * 0.01, 1.05, fx_luma(q_blur.rgb))
                 * glowAmount * 0.007;
    vec3 q_col = q_src.rgb * (sourceBlend * 0.01) + q_add
               + gleamColor.rgb * q_glow;
    return fx_out(vec4(max(q_col, vec3(0.0)),
                       max(q_src.a, clamp(q_alpha + q_glow, 0.0, 1.0))));
}
""", margin=320)

add("light-rays", "Light Rays", "Ignite Pro Lights",
    "Volumetric light rays streaming from a source point through "
    "bright areas, god-ray style.",
    [P("lightPos", "Light Position", [0.5, 0.32]),
     F("amount", "Amount (%)", 85, 0, 300),
     F("rayLength", "Ray Length (%)", 85, 5, 200),
     F("decay", "Decay (%)", 55, 0, 100),
     F("threshold", "Threshold (%)", 45, 0, 100),
     C("rayColor", "Ray Color", "#FFE9C0"),
     F("density", "Density (%)", 70, 5, 100),
     F("softness", "Softness (%)", 50, 0, 100),
     B("useSourceColor", "Use Source Color", True),
     F("sourceBlend", "Source Blend (%)", 100, 0, 100),
     F("flickerAmount", "Flicker (%)", 10, 0, 100)],
    [("God Rays", dict(amount=120, rayLength=110, threshold=38)),
     ("Window Light", dict(lightPos=[0.78, 0.18], amount=105)),
     ("Forest Rays", dict(rayColor="#D8FFB8", amount=100, threshold=42)),
     ("Sunset Rays", dict(rayColor="#FFB37A", lightPos=[0.5, 0.55], amount=125)),
     ("Blue Rays", dict(rayColor="#8AC8FF", useSourceColor=False)),
     ("Subtle Rays", dict(amount=38, softness=85)),
     ("Long Rays", dict(rayLength=185, decay=30, amount=110)),
     ("Short Rays", dict(rayLength=38, amount=95)),
     ("Dense Rays", dict(density=100, amount=130)),
     ("Flicker Rays", dict(flickerAmount=65, amount=115)),
     ("High Threshold", dict(threshold=78, amount=140)),
     ("Low Threshold", dict(threshold=18, amount=90)),
     ("Center Burst", dict(lightPos=[0.5, 0.5], amount=145, rayLength=130))],
    r"""
vec4 aurea_main(vec2 uv) {
    float q_t = sm_time();
    vec4 q_src = fx_straight(fx_src(uv));
    vec2 q_dir = uv - lightPos;
    vec3 q_acc = vec3(0.0); float q_wsum = 0.0;
    int q_taps = sm_taps();
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t2 = float(q_i) / float(max(q_taps - 1, 1));
        vec2 q_p = uv - q_dir * q_t2 * rayLength * 0.01 * density * 0.01;
        vec4 q_s = fx_straight(fx_src(q_p));
        float q_hi = smoothstep(threshold * 0.01 - 0.1,
                                threshold * 0.01 + 0.25,
                                fx_luma(q_s.rgb) * q_s.a);
        float q_w = pow(1.0 - q_t2, mix(0.4, 3.0, decay * 0.01));
        vec3 q_c = useSourceColor > 0.5 ? q_s.rgb : rayColor.rgb;
        q_acc += q_c * q_hi * q_w;
        q_wsum += q_w;
    }
    vec3 q_rays = q_acc / max(q_wsum, 1e-5);
    float q_fl = 1.0 + sin(q_t * 7.0) * flickerAmount * 0.003;
    vec3 q_col = q_src.rgb * (sourceBlend * 0.01)
               + mix(rayColor.rgb, q_rays * 2.2, 0.72)
               * amount * 0.008 * q_fl * (0.5 + softness * 0.008);
    return fx_out(vec4(max(q_col, vec3(0.0)),
                       max(q_src.a, clamp(fx_luma(q_rays) * amount * 0.006, 0.0, 1.0))));
}
""", margin=192)

add("neon-path", "Neon Path", "Ignite Pro Lights",
    "Neon tube along a two-point path with draw-on animation, glow "
    "halo and flicker.",
    [P("pointA", "Point A", [0.16, 0.72]),
     P("pointB", "Point B", [0.84, 0.3]),
     P("controlPoint", "Curve Control", [0.5, 0.18]),
     F("curveAmount", "Curve Amount (%)", 55, 0, 100),
     C("neonColor", "Neon Color", "#FF4AD8"),
     C("coreColor", "Core Color", "#FFFFFF"),
     F("tubeWidth", "Tube Width (px)", 5, 0.5, 60),
     F("glowWidth", "Glow Width (px)", 42, 1, 300),
     F("glowAmount", "Glow (%)", 95, 0, 300),
     F("drawOn", "Draw On (%)", 100, 0, 100),
     F("flickerAmount", "Flicker (%)", 16, 0, 100),
     F("flickerSpeed", "Flicker Speed (Hz)", 9, 0, 40),
     F("sourceBlend", "Source Blend (%)", 100, 0, 100)],
    [("Pink Neon", dict(neonColor="#FF4AD8")),
     ("Cyan Neon", dict(neonColor="#2AD8FF")),
     ("Green Neon", dict(neonColor="#3AFF7A")),
     ("Orange Neon", dict(neonColor="#FF8A2A")),
     ("Purple Neon", dict(neonColor="#9A4AFF", glowAmount=130)),
     ("Draw On Half", dict(drawOn=52)),
     ("Draw On Start", dict(drawOn=18)),
     ("Straight Tube", dict(curveAmount=0)),
     ("Big Curve", dict(curveAmount=100, controlPoint=[0.5, 0.02])),
     ("Thin Tube", dict(tubeWidth=2.4, glowWidth=22)),
     ("Thick Tube", dict(tubeWidth=11, glowWidth=80, glowAmount=140)),
     ("Faulty Sign", dict(flickerAmount=85, flickerSpeed=16)),
     ("Steady Sign", dict(flickerAmount=2, glowAmount=110))],
    r"""
vec4 aurea_main(vec2 uv) {
    float q_t = sm_time();
    vec4 q_src = fx_straight(fx_src(uv));
    vec2 q_px = fx_px(uv);
    vec2 q_a = fx_px(pointA); vec2 q_b = fx_px(pointB);
    vec2 q_c = mix((q_a + q_b) * 0.5, fx_px(controlPoint), curveAmount * 0.01);
    float q_best = 1e6; float q_bestt = 0.0;
    vec2 q_prev = q_a;
    for (int q_i = 1; q_i <= 40; ++q_i) {
        float q_f = float(q_i) / 40.0;
        vec2 q_p = mix(mix(q_a, q_c, q_f), mix(q_c, q_b, q_f), q_f);
        vec2 q_pa = q_px - q_prev; vec2 q_ba = q_p - q_prev;
        float q_h = clamp(dot(q_pa, q_ba) / max(dot(q_ba, q_ba), 1e-5), 0.0, 1.0);
        float q_d = length(q_pa - q_ba * q_h);
        if (q_d < q_best) { q_best = q_d; q_bestt = (float(q_i) - 1.0 + q_h) / 40.0; }
        q_prev = q_p;
    }
    float q_draw = smoothstep(drawOn * 0.01, drawOn * 0.01 - 0.03, q_bestt);
    float q_fl = 1.0 - flickerAmount * 0.008
               * step(0.72, fx_hash1(floor(q_t * flickerSpeed * 3.0) + seed));
    float q_core = smoothstep(tubeWidth, tubeWidth * 0.35, q_best) * q_draw;
    float q_glow = exp(-q_best / max(glowWidth * 0.3, 1.0))
                 * glowAmount * 0.01 * q_draw;
    vec3 q_col = q_src.rgb * (sourceBlend * 0.01);
    q_col += neonColor.rgb * q_glow * q_fl;
    q_col += mix(neonColor.rgb, coreColor.rgb, 0.72) * q_core * 1.5 * q_fl;
    return fx_out(vec4(max(q_col, vec3(0.0)),
                       max(q_src.a, clamp(q_core + q_glow * 0.55, 0.0, 1.0))));
}
""")

add("chromenator", "Chromenator", "Ignite Pro Stylize",
    "Liquid metal chrome: luminance mapped through a reflective "
    "environment gradient with bevel highlights.",
    [F("amount", "Amount (%)", 92, 0, 100),
     F("contrast", "Contrast (%)", 125, 10, 400),
     F("smoothness", "Smoothness (px)", 7, 0, 80),
     F("bevelAmount", "Bevel (%)", 55, 0, 200),
     A("lightAngle", "Light Angle", 35),
     C("skyColor", "Sky Color", "#BFE0FF"),
     C("horizonColor", "Horizon Color", "#FFFFFF"),
     C("groundColor", "Ground Color", "#2A3442"),
     C("tintColor", "Metal Tint", "#D8E2EC"),
     F("tintAmount", "Tint Amount (%)", 45, 0, 100),
     F("reflectionSharp", "Reflection Sharpness (%)", 60, 0, 100),
     F("sourceBlend", "Source Blend (%)", 0, 0, 100)],
    [("Liquid Chrome", dict(amount=100, contrast=150, bevelAmount=80)),
     ("Gold Chrome", dict(tintColor="#FFD76A", skyColor="#FFF0C8", groundColor="#5A3A10", tintAmount=85)),
     ("Rose Gold", dict(tintColor="#FFB8A0", skyColor="#FFE4DC", groundColor="#4A2A28", tintAmount=85)),
     ("Blue Steel", dict(tintColor="#8AB8E8", skyColor="#A8D4FF", groundColor="#16222E")),
     ("Dark Chrome", dict(groundColor="#0C1016", horizonColor="#C8D4E2", contrast=170)),
     ("Soft Metal", dict(smoothness=22, bevelAmount=30, reflectionSharp=25)),
     ("Sharp Mirror", dict(smoothness=2, reflectionSharp=95, contrast=180)),
     ("Bevel Heavy", dict(bevelAmount=170, lightAngle=65)),
     ("Blend Original", dict(sourceBlend=45, amount=85)),
     ("Copper", dict(tintColor="#E88A52", skyColor="#FFE0C8", groundColor="#3A2012", tintAmount=90)),
     ("Green Chrome", dict(tintColor="#8AE8B8", skyColor="#D8FFE8", groundColor="#12281C")),
     ("Purple Chrome", dict(tintColor="#C89AFF", skyColor="#EBDCFF", groundColor="#241238")),
     ("Subtle Metal", dict(amount=55, sourceBlend=35, contrast=105))],
    r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_straight(fx_src(uv));
    vec4 q_blur = fx_straight(fx_blur_src(uv, smoothness, 24));
    float q_l = fx_luma(q_blur.rgb);
    vec2 q_o = fx_uv(vec2(max(smoothness * 0.7, 1.5)));
    float q_dx = fx_luma(fx_straight(fx_src(uv + vec2(q_o.x, 0.0))).rgb)
               - fx_luma(fx_straight(fx_src(uv - vec2(q_o.x, 0.0))).rgb);
    float q_dy = fx_luma(fx_straight(fx_src(uv + vec2(0.0, q_o.y))).rgb)
               - fx_luma(fx_straight(fx_src(uv - vec2(0.0, q_o.y))).rgb);
    vec2 q_light = fx_dir(lightAngle);
    float q_env = clamp(q_l * contrast * 0.01
                        + (q_dx * q_light.x + q_dy * q_light.y)
                          * bevelAmount * 0.028, 0.0, 1.4);
    float q_sharp = mix(0.35, 0.06, reflectionSharp * 0.01);
    vec3 q_chrome = mix(groundColor.rgb, horizonColor.rgb,
                        smoothstep(0.32 - q_sharp, 0.5, q_env));
    q_chrome = mix(q_chrome, skyColor.rgb,
                   smoothstep(0.5, 0.72 + q_sharp, q_env));
    q_chrome *= 0.55 + q_env * 0.75;
    q_chrome = mix(q_chrome, q_chrome * tintColor.rgb * 1.7, tintAmount * 0.01);
    vec3 q_col = mix(q_src.rgb, q_chrome, amount * 0.01);
    q_col = mix(q_col, q_src.rgb, sourceBlend * 0.01);
    return fx_out(vec4(max(q_col, vec3(0.0)), q_src.a));
}
""", margin=96)

add("insect-vision", "Insect Vision", "Ignite Pro Distort",
    "Compound-eye faceted vision: hexagonal lens cells each showing a "
    "miniature refracted image.",
    [F("cellSize", "Cell Size (px)", 46, 6, 300),
     F("amount", "Amount (%)", 92, 0, 100),
     F("lensPower", "Lens Power (%)", 65, 0, 200),
     F("cellGap", "Cell Gap (px)", 2, 0, 30),
     C("gapColor", "Gap Color", "#0A0C10"),
     F("gapOpacity", "Gap Opacity (%)", 75, 0, 100),
     F("highlight", "Cell Highlight (%)", 45, 0, 200),
     A("lightAngle", "Light Angle", 35),
     F("colorShift", "Color Shift (%)", 18, 0, 100),
     B("hexGrid", "Hexagonal Grid", True),
     F("vignetteCells", "Cell Vignette (%)", 35, 0, 100)],
    [("Fly Eye", dict(cellSize=38, lensPower=85)),
     ("Big Facets", dict(cellSize=95, lensPower=70)),
     ("Fine Facets", dict(cellSize=18, lensPower=55)),
     ("Square Cells", dict(hexGrid=False, cellSize=52)),
     ("Strong Lens", dict(lensPower=160, cellSize=60)),
     ("Flat Cells", dict(lensPower=12, cellSize=48)),
     ("Dark Gaps", dict(cellGap=5, gapOpacity=100)),
     ("No Gaps", dict(cellGap=0, gapOpacity=0)),
     ("Shiny Eyes", dict(highlight=130, cellSize=44)),
     ("Color Shifted", dict(colorShift=80, cellSize=42)),
     ("Subtle Facet", dict(amount=55, cellSize=70)),
     ("Cell Vignette", dict(vignetteCells=90, cellSize=56)),
     ("Macro Insect", dict(cellSize=150, lensPower=110, highlight=90))],
    r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_straight(fx_src(uv));
    vec2 q_px = fx_px(uv);
    vec2 q_cell;
    if (hexGrid > 0.5) {
        vec2 q_r = vec2(1.0, 1.7320508);
        vec2 q_h = q_r * 0.5;
        vec2 q_a = mod(q_px, q_r * cellSize) - q_h * cellSize;
        vec2 q_b = mod(q_px - q_h * cellSize, q_r * cellSize) - q_h * cellSize;
        q_cell = dot(q_a, q_a) < dot(q_b, q_b) ? q_px - q_a : q_px - q_b;
    } else {
        q_cell = (floor(q_px / cellSize) + 0.5) * cellSize;
    }
    vec2 q_rel = (q_px - q_cell) / max(cellSize * 0.5, 1.0);
    float q_d = length(q_rel);
    vec2 q_sample = fx_uv(q_cell + q_rel * cellSize * lensPower * 0.011);
    vec4 q_c = fx_straight(fx_src(q_sample));
    float q_hue = fx_hash(q_cell * 0.01 + seed) * colorShift * 0.004;
    vec3 q_hsv = fx_rgb2hsv(max(q_c.rgb, vec3(0.0)));
    q_hsv.x = fract(q_hsv.x + q_hue);
    q_c.rgb = fx_hsv2rgb(q_hsv);
    vec2 q_light = fx_dir(lightAngle);
    float q_hi = pow(clamp(dot(normalize(q_rel + vec2(1e-4)), q_light) * -0.5 + 0.5, 0.0, 1.0), 3.0)
               * smoothstep(1.0, 0.25, q_d);
    q_c.rgb += q_hi * highlight * 0.006;
    q_c.rgb *= 1.0 - smoothstep(0.45, 1.05, q_d) * vignetteCells * 0.008;
    float q_gap = smoothstep(cellSize * 0.5 - cellGap, cellSize * 0.5, length(q_px - q_cell));
    q_c.rgb = mix(q_c.rgb, gapColor.rgb, q_gap * gapOpacity * 0.01);
    vec3 q_col = mix(q_src.rgb, q_c.rgb, amount * 0.01);
    return fx_out(vec4(max(q_col, vec3(0.0)),
                       max(q_src.a, q_c.a * amount * 0.01)));
}
""", margin=192)

add("three-strip-color", "Three Strip Color", "Ignite Pro Grading",
    "Technicolor three-strip process: dye-transfer color separation "
    "with rich reds and teal shadows.",
    [F("amount", "Amount (%)", 88, 0, 100),
     F("saturation", "Saturation (%)", 135, 0, 300),
     F("contrast", "Contrast (%)", 118, 10, 300),
     F("redDensity", "Red Record (%)", 112, 0, 250),
     F("greenDensity", "Green Record (%)", 100, 0, 250),
     F("blueDensity", "Blue Record (%)", 96, 0, 250),
     F("dyeBleed", "Dye Bleed (px)", 2.5, 0, 40),
     F("shadowTeal", "Shadow Teal (%)", 42, 0, 100),
     F("highlightWarm", "Highlight Warm (%)", 38, 0, 100),
     F("registration", "Registration (px)", 1.5, 0, 40),
     F("grainAmount2", "Print Grain (%)", 14, 0, 100)],
    [("Classic Technicolor", dict(amount=100, saturation=155, contrast=128)),
     ("Musical Bright", dict(saturation=185, highlightWarm=65, amount=100)),
     ("Muted Print", dict(saturation=95, contrast=102, amount=80)),
     ("Red Heavy", dict(redDensity=160, saturation=150)),
     ("Teal Shadows", dict(shadowTeal=90, blueDensity=125)),
     ("Warm Highlights", dict(highlightWarm=90, redDensity=130)),
     ("Misregistered", dict(registration=9, dyeBleed=6)),
     ("Dye Bleed Soft", dict(dyeBleed=14, saturation=140)),
     ("Two Strip Feel", dict(greenDensity=55, blueDensity=40, saturation=120)),
     ("Print Grain", dict(grainAmount2=55, amount=95)),
     ("Subtle Grade", dict(amount=48, saturation=118)),
     ("Faded Print", dict(saturation=78, contrast=92, shadowTeal=25)),
     ("Vivid Poster", dict(saturation=210, contrast=145, amount=100))],
    r"""
vec4 aurea_main(vec2 uv) {
    float q_t = sm_time();
    vec2 q_ro = fx_uv(vec2(registration, 0.0));
    vec2 q_bo = fx_uv(vec2(-registration, registration * 0.4));
    vec4 q_r = fx_straight(fx_blur_src(uv + q_ro, dyeBleed, 12));
    vec4 q_g = fx_straight(fx_blur_src(uv, dyeBleed, 12));
    vec4 q_b = fx_straight(fx_blur_src(uv + q_bo, dyeBleed, 12));
    vec3 q_records = vec3(q_r.r * redDensity * 0.01,
                          q_g.g * greenDensity * 0.01,
                          q_b.b * blueDensity * 0.01);
    vec3 q_dye = vec3(
        q_records.r * 0.92 + q_records.g * 0.18 - q_records.b * 0.10,
        q_records.g * 0.88 + q_records.b * 0.22 - q_records.r * 0.06,
        q_records.b * 0.95 + q_records.g * 0.16 - q_records.r * 0.08);
    q_dye = max(q_dye, vec3(0.0));
    q_dye = (q_dye - vec3(0.18)) * contrast * 0.01 + vec3(0.18);
    float q_l = fx_luma(q_dye);
    q_dye = mix(vec3(q_l), q_dye, saturation * 0.01);
    float q_shadow = smoothstep(0.45, 0.05, q_l);
    q_dye = mix(q_dye, q_dye * vec3(0.72, 1.05, 1.12), q_shadow * shadowTeal * 0.01);
    float q_hi = smoothstep(0.55, 1.0, q_l);
    q_dye = mix(q_dye, q_dye * vec3(1.12, 1.0, 0.82), q_hi * highlightWarm * 0.01);
    float q_grain = fx_hash(floor(fx_px(uv) / 1.7) + floor(q_t * 18.0) + seed) - 0.5;
    q_dye += q_grain * grainAmount2 * 0.0022;
    vec4 q_src = fx_straight(fx_src(uv));
    vec3 q_col = mix(q_src.rgb, max(q_dye, vec3(0.0)), amount * 0.01);
    return fx_out(vec4(max(q_col, vec3(0.0)), q_src.a));
}
""", margin=64)

add("pro-skin-retouch", "Pro Skin Retouch", "Ignite Pro Cleanup",
    "Skin smoothing with skin-tone detection, blemish softening, "
    "shine control and highlight glow.",
    [F("smoothing", "Smoothing (%)", 55, 0, 100),
     F("smoothRadius", "Smooth Radius (px)", 16, 1, 90),
     F("skinRange", "Skin Range (%)", 55, 0, 100),
     C("skinTone", "Skin Tone Sample", "#E8B898"),
     F("blemishAmount", "Blemish Removal (%)", 45, 0, 100),
     F("detailKeep", "Detail Keep (%)", 45, 0, 100),
     F("shineAmount", "Shine Reduction (%)", 35, 0, 100),
     F("glowAmount", "Highlight Glow (%)", 28, 0, 100),
     F("toneEven", "Tone Evening (%)", 40, 0, 100),
     F("amount", "Amount (%)", 92, 0, 100),
     B("showMask", "Show Skin Mask", False)],
    [("Beauty Retouch", dict(smoothing=80, blemishAmount=75, glowAmount=50)),
     ("Subtle Cleanup", dict(smoothing=32, blemishAmount=35, detailKeep=75)),
     ("Heavy Glam", dict(smoothing=100, smoothRadius=30, shineAmount=70, glowAmount=80)),
     ("Deep Skin Tone", dict(skinTone="#8A5A3A", skinRange=65)),
     ("Fair Skin Tone", dict(skinTone="#F5D8C0", skinRange=60)),
     ("Mask View", dict(showMask=True)),
     ("Shine Control", dict(shineAmount=95, smoothing=55)),
     ("Tone Even", dict(toneEven=90, smoothing=65)),
     ("Detail Keeper", dict(detailKeep=92, smoothing=70)),
     ("Wide Skin Range", dict(skinRange=92, smoothing=75)),
     ("Narrow Range", dict(skinRange=28, smoothing=85)),
     ("Glow Finish", dict(glowAmount=95, smoothing=70, shineAmount=50)),
     ("Natural", dict(smoothing=42, detailKeep=80, amount=80))],
    r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_straight(fx_src(uv));
    vec3 q_hsv = fx_rgb2hsv(max(q_src.rgb, vec3(0.0)));
    vec3 q_shsv = fx_rgb2hsv(max(skinTone.rgb, vec3(0.0)));
    float q_dh = abs(q_hsv.x - q_shsv.x);
    q_dh = min(q_dh, 1.0 - q_dh);
    float q_mask = smoothstep(skinRange * 0.0035, skinRange * 0.0012, q_dh)
                 * smoothstep(0.04, 0.18, q_hsv.y)
                 * smoothstep(0.98, 0.72, q_hsv.y + 0.25)
                 * q_src.a;
    if (showMask > 0.5) return fx_out(vec4(vec3(q_mask), 1.0));
    vec4 q_blur = fx_straight(fx_blur_src(uv, smoothRadius, 28));
    vec4 q_fine = fx_straight(fx_blur_src(uv, max(smoothRadius * 0.3, 1.0), 16));
    vec3 q_detail = q_src.rgb - q_fine.rgb;
    vec3 q_smooth = q_blur.rgb + q_detail * detailKeep * 0.01;
    float q_blemish = clamp(length(q_src.rgb - q_fine.rgb) * 3.0, 0.0, 1.0);
    q_smooth = mix(q_smooth, q_blur.rgb, q_blemish * blemishAmount * 0.008);
    q_smooth = mix(q_smooth, vec3(fx_luma(q_smooth)) * (skinTone.rgb * 1.9),
                   toneEven * 0.0035);
    float q_shine = smoothstep(0.62, 1.0, fx_luma(q_src.rgb));
    q_smooth *= 1.0 - q_shine * shineAmount * 0.004;
    q_smooth += q_shine * glowAmount * 0.0022;
    vec3 q_col = mix(q_src.rgb, q_smooth,
                     clamp(q_mask * smoothing * 0.01, 0.0, 1.0));
    q_col = mix(q_src.rgb, q_col, amount * 0.01);
    return fx_out(vec4(max(q_col, vec3(0.0)), q_src.a));
}
""", margin=96)

add("blood-spray", "Blood Spray", "Ignite Pro Particles",
    "Blood spray particles bursting from an impact point with gravity, "
    "mist and splatter.",
    [P("impact", "Impact Point", [0.5, 0.45]),
     F("amount", "Amount (%)", 75, 0, 300),
     F("burstSpeed", "Burst Speed (px/s)", 420, 10, 2200),
     A("burstDirection", "Burst Direction", 55),
     F("spread", "Spread (deg)", 95, 0, 360),
     F("gravity", "Gravity (px/s2)", 780, -1000, 3000),
     F("dropSize", "Drop Size (px)", 3.4, 0.4, 24),
     C("bloodColor", "Blood Color", "#8A0E14"),
     C("mistColor", "Mist Color", "#B81E28"),
     F("mistAmount", "Mist (%)", 42, 0, 100),
     F("lifeTime", "Life Time (s)", 1.1, 0.1, 6),
     F("sourceBlend", "Source Blend (%)", 100, 0, 100),
     B("continuous", "Continuous", False)],
    [("Impact Burst", dict(amount=130, burstSpeed=620)),
     ("Side Spray", dict(burstDirection=95, spread=55, amount=120)),
     ("Mist Heavy", dict(mistAmount=95, amount=110)),
     ("Fine Spray", dict(dropSize=1.7, amount=170)),
     ("Chunky Splatter", dict(dropSize=7.5, amount=95, burstSpeed=380)),
     ("Slow Motion", dict(burstSpeed=190, gravity=260, lifeTime=2.6)),
     ("Continuous Wound", dict(continuous=True, amount=95)),
     ("Dark Blood", dict(bloodColor="#4A060A", mistColor="#6E0E16")),
     ("Bright Blood", dict(bloodColor="#C21420", mistColor="#E83A44")),
     ("Upward Burst", dict(burstDirection=0, spread=80, amount=125)),
     ("360 Burst", dict(spread=360, amount=150)),
     ("Subtle Hit", dict(amount=38, burstSpeed=300, mistAmount=22)),
     ("Extreme Gore", dict(amount=260, burstSpeed=900, mistAmount=85, dropSize=5))],
    r"""
vec4 aurea_main(vec2 uv) {
    float q_t = sm_time();
    vec4 q_src = fx_straight(fx_src(uv));
    vec2 q_px = fx_px(uv);
    vec2 q_e = fx_px(impact);
    vec3 q_col = q_src.rgb * (sourceBlend * 0.01);
    float q_alpha = 0.0;
    float q_mist_d = length(q_px - q_e);
    float q_mist_r = burstSpeed * lifeTime * 0.32;
    float q_mist = exp(-q_mist_d / max(q_mist_r, 1.0))
                 * fx_fbm(uv * 9.0 + seed, 4) * mistAmount * 0.012
                 * clamp(amount * 0.01, 0.0, 2.0);
    q_col = mix(q_col, mistColor.rgb, clamp(q_mist, 0.0, 0.9));
    int q_n = int(clamp(amount * 0.5, 4.0, 64.0));
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_n) break;
        vec2 q_h = fx_hash2(vec2(float(q_i) * 4.91, seed));
        vec2 q_h2 = fx_hash2(vec2(float(q_i) * 8.37, seed + 3.0));
        float q_age = continuous > 0.5
            ? fract(q_t / max(lifeTime, 0.05) + q_h.x) * lifeTime
            : mod(q_t, lifeTime * 2.0);
        if (q_age > lifeTime) continue;
        float q_ang = burstDirection + (q_h.y - 0.5) * spread * 0.0174533;
        vec2 q_v = fx_dir(q_ang) * burstSpeed * (0.25 + q_h2.x * 1.05);
        vec2 q_p = q_e + q_v * q_age + vec2(0.0, gravity * 0.5 * q_age * q_age);
        vec2 q_vel = q_v + vec2(0.0, gravity * q_age);
        vec2 q_rel = q_px - q_p;
        vec2 q_vn = normalize(q_vel + vec2(1e-4));
        float q_along = dot(q_rel, q_vn);
        float q_perp = length(q_rel - q_vn * q_along);
        float q_stretch = dropSize * (1.0 + length(q_vel) * 0.006);
        float q_m = exp(-q_perp / max(dropSize * (0.5 + q_h2.y), 0.3))
                  * smoothstep(q_stretch, 0.0, abs(q_along));
        float q_fade = 1.0 - q_age / max(lifeTime, 0.05) * 0.55;
        q_col = mix(q_col, bloodColor.rgb * (0.6 + q_h2.y * 0.7),
                    clamp(q_m * q_fade, 0.0, 1.0));
        q_alpha = max(q_alpha, clamp(q_m, 0.0, 1.0));
    }
    return fx_out(vec4(max(q_col, vec3(0.0)),
                       max(q_src.a, clamp(q_alpha + q_mist, 0.0, 1.0))));
}
""", margin=320)

add("gunfire", "Gunfire", "Ignite Pro Particles",
    "Muzzle flash with core burst, side flames, smoke, sparks and "
    "light spill on the scene.",
    [P("muzzle", "Muzzle Position", [0.42, 0.52]),
     A("fireDirection", "Fire Direction", 90),
     F("flashSize", "Flash Size (px)", 150, 10, 900),
     F("flashAmount", "Flash Amount (%)", 95, 0, 300),
     C("flashColor", "Flash Color", "#FFC46A"),
     C("coreColor", "Core Color", "#FFFFFF"),
     F("sideFlame", "Side Flames (%)", 60, 0, 100),
     F("smokeAmount", "Smoke (%)", 42, 0, 100),
     F("sparkAmount", "Sparks (%)", 40, 0, 150),
     F("lightSpill", "Light Spill (%)", 55, 0, 200),
     F("fireRate", "Fire Rate (Hz)", 7, 0.2, 30),
     F("flashDuration", "Flash Duration (%)", 32, 2, 95),
     B("autoFire", "Auto Fire", True),
     F("sourceBlend", "Source Blend (%)", 100, 0, 100)],
    [("Rifle Burst", dict(flashSize=190, fireRate=9)),
     ("Pistol Shot", dict(flashSize=105, fireRate=3.5, sideFlame=40)),
     ("Shotgun Blast", dict(flashSize=300, sideFlame=95, smokeAmount=80, fireRate=1.6)),
     ("SMG Spray", dict(fireRate=16, flashSize=130, flashDuration=42)),
     ("Single Shot", dict(autoFire=False, flashSize=170)),
     ("Night Fire", dict(lightSpill=140, flashAmount=150, flashSize=210)),
     ("Smoky Musket", dict(smokeAmount=100, flashSize=240, fireRate=0.8)),
     ("Spark Heavy", dict(sparkAmount=110, flashSize=160)),
     ("Blue Flash", dict(flashColor="#8AC8FF")),
     ("Left Fire", dict(fireDirection=-90, muzzle=[0.58, 0.52])),
     ("Up Fire", dict(fireDirection=0, muzzle=[0.5, 0.7])),
     ("Subtle Flash", dict(flashAmount=45, flashSize=90, lightSpill=25)),
     ("Cannon", dict(flashSize=520, smokeAmount=95, lightSpill=170, fireRate=0.6))],
    r"""
vec4 aurea_main(vec2 uv) {
    float q_t = sm_time();
    vec4 q_src = fx_straight(fx_src(uv));
    vec2 q_px = fx_px(uv);
    vec2 q_m = fx_px(muzzle);
    float q_phase = autoFire > 0.5 ? fract(q_t * fireRate) : fract(q_t * 0.5);
    float q_shot = floor(q_t * fireRate);
    float q_env = smoothstep(flashDuration * 0.01, 0.0, q_phase)
                * (0.75 + 0.45 * fx_hash1(q_shot + seed));
    vec2 q_dir = fx_dir(fireDirection);
    vec2 q_perp = vec2(-q_dir.y, q_dir.x);
    vec2 q_rel = q_px - q_m;
    float q_along = dot(q_rel, q_dir);
    float q_side = dot(q_rel, q_perp);
    float q_cone = exp(-abs(q_side) / max(flashSize * 0.16 + q_along * 0.32, 1.0))
                 * smoothstep(flashSize, 0.0, q_along) * step(0.0, q_along);
    float q_sideflame = exp(-abs(q_along) / max(flashSize * 0.14, 1.0))
                      * smoothstep(flashSize * 0.75, 0.0, abs(q_side))
                      * sideFlame * 0.01;
    float q_core = exp(-length(q_rel) / max(flashSize * 0.13, 1.0)) * 1.8;
    float q_flash = (q_cone * 1.25 + q_sideflame + q_core) * q_env
                  * flashAmount * 0.01;
    vec3 q_col = q_src.rgb * (sourceBlend * 0.01);
    float q_spill = exp(-length(q_rel) / max(flashSize * 2.6, 1.0))
                  * lightSpill * 0.01 * q_env;
    q_col += flashColor.rgb * q_spill * (0.35 + fx_luma(q_src.rgb));
    float q_smoke_t = clamp(q_phase * 2.2, 0.0, 1.0);
    vec2 q_smoke_c = q_m + q_dir * flashSize * (0.4 + q_smoke_t * 0.9)
                   - vec2(0.0, q_smoke_t * 36.0);
    float q_smoke = exp(-length(q_px - q_smoke_c)
                        / max(flashSize * (0.22 + q_smoke_t * 0.4), 1.0))
                  * fx_fbm(uv * 11.0 + q_shot, 4) * smokeAmount * 0.01
                  * (1.0 - q_smoke_t * 0.55);
    q_col = mix(q_col, vec3(0.42, 0.4, 0.38), clamp(q_smoke, 0.0, 0.85));
    q_col += flashColor.rgb * q_flash;
    q_col += coreColor.rgb * q_core * q_env * flashAmount * 0.008;
    float q_spark = 0.0;
    for (int q_i = 0; q_i < 24; ++q_i) {
        vec2 q_h = fx_hash2(vec2(float(q_i) * 5.71, q_shot + seed));
        vec2 q_v = fx_rot(q_dir, (q_h.x - 0.5) * 1.1) * flashSize * (1.2 + q_h.y * 2.2);
        vec2 q_p = q_m + q_v * q_phase * 0.55
                 + vec2(0.0, 260.0 * q_phase * q_phase);
        q_spark = max(q_spark, exp(-length(q_px - q_p) / 1.7) * (1.0 - q_phase));
    }
    q_col += flashColor.rgb * q_spark * sparkAmount * 0.016 * q_env;
    return fx_out(vec4(max(q_col, vec3(0.0)),
                       max(q_src.a, clamp(q_flash + q_smoke, 0.0, 1.0))));
}
""", margin=384)

add("shatter", "Shatter", "Ignite Pro Particles",
    "Layer shatters into flying shards from an impact point with "
    "rotation, gravity and crack lines.",
    [P("impact", "Impact Point", [0.5, 0.45]),
     F("shardCount", "Shard Density (%)", 60, 5, 200),
     F("explosion", "Explosion Force (px)", 150, 0, 900),
     F("gravity", "Gravity (px)", 90, -600, 1200),
     F("rotationAmount", "Shard Rotation (deg)", 55, 0, 360),
     F("progress", "Shatter Progress (%)", 55, 0, 100),
     F("crackAmount", "Crack Lines (%)", 55, 0, 100),
     C("crackColor", "Crack Color", "#EAF4FF"),
     F("edgeHighlight", "Edge Highlight (%)", 45, 0, 150),
     F("depthSpread", "Depth Spread (%)", 40, 0, 100),
     F("sourceFade", "Source Fade (%)", 35, 0, 100)],
    [("Glass Break", dict(progress=72, explosion=230, crackAmount=85)),
     ("Crack Only", dict(progress=16, explosion=25, crackAmount=100)),
     ("Full Explode", dict(progress=100, explosion=520, gravity=260)),
     ("Slow Shatter", dict(progress=38, explosion=95, rotationAmount=30)),
     ("Fine Shards", dict(shardCount=170, progress=80)),
     ("Big Chunks", dict(shardCount=22, progress=85, explosion=300)),
     ("Zero Gravity", dict(gravity=0, progress=90, explosion=260)),
     ("Falling Debris", dict(gravity=520, progress=95, explosion=180)),
     ("Spin Shards", dict(rotationAmount=320, progress=88)),
     ("Edge Glow", dict(edgeHighlight=110, crackColor="#8AC8FF", progress=70)),
     ("Impact Corner", dict(impact=[0.16, 0.2], progress=82)),
     ("Subtle Crack", dict(progress=24, crackAmount=65, explosion=40)),
     ("Depth Shatter", dict(depthSpread=95, progress=92, explosion=340))],
    r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_straight(fx_src(uv));
    vec2 q_px = fx_px(uv);
    vec2 q_imp = fx_px(impact);
    float q_cell_size = mix(150.0, 34.0, clamp(shardCount * 0.01, 0.0, 1.6) * 0.62);
    vec2 q_cell = floor(q_px / q_cell_size);
    vec3 q_col = q_src.rgb * (1.0 - sourceFade * 0.01 * progress * 0.01);
    float q_alpha = q_src.a * (1.0 - progress * 0.004);
    float q_prog = progress * 0.01;
    for (int q_y = -2; q_y <= 2; ++q_y) {
        for (int q_x = -2; q_x <= 2; ++q_x) {
            vec2 q_c = q_cell + vec2(float(q_x), float(q_y));
            vec2 q_home = (q_c + 0.5) * q_cell_size;
            vec2 q_h = fx_hash2(q_c + seed);
            vec2 q_away = q_home - q_imp;
            float q_dist = length(q_away);
            float q_delay = clamp(q_dist / max(aurea.region.z, 1.0) * 0.9, 0.0, 0.75);
            float q_local = clamp((q_prog - q_delay) / max(1.0 - q_delay, 0.05), 0.0, 1.0);
            if (q_local <= 0.001) continue;
            vec2 q_vel = normalize(q_away + vec2(1e-4)) * explosion
                       * (0.35 + q_h.x * 1.1) * q_local;
            vec2 q_center = q_home + q_vel
                          + vec2(0.0, gravity * q_local * q_local);
            float q_rot = (q_h.y - 0.5) * rotationAmount * 0.0174533 * q_local;
            vec2 q_rel = fx_rot(q_px - q_center, -q_rot);
            float q_half = q_cell_size * 0.5 * (0.72 + q_h.x * 0.4)
                         * (1.0 + (q_h.y - 0.5) * depthSpread * 0.008);
            float q_box = max(abs(q_rel.x), abs(q_rel.y));
            float q_mask = smoothstep(q_half, q_half - 2.0, q_box);
            if (q_mask < 0.01) continue;
            vec2 q_sample = fx_uv(q_home + fx_rot(q_rel, q_rot) * 0.92);
            vec4 q_shard = fx_straight(fx_src(q_sample));
            float q_edge = smoothstep(q_half - 4.0, q_half, q_box);
            q_shard.rgb += crackColor.rgb * q_edge * edgeHighlight * 0.008;
            q_col = mix(q_col, q_shard.rgb, q_mask * q_shard.a);
            q_alpha = max(q_alpha, q_mask * q_shard.a);
        }
    }
    float q_crack = 0.0;
    for (int q_i = 0; q_i < 14; ++q_i) {
        float q_ang = float(q_i) / 14.0 * 6.28318 + fx_hash1(float(q_i) + seed) * 0.4;
        vec2 q_dir = vec2(cos(q_ang), sin(q_ang));
        vec2 q_rel = q_px - q_imp;
        float q_along = dot(q_rel, q_dir);
        float q_perp = abs(dot(q_rel, vec2(-q_dir.y, q_dir.x))
                       + sin(q_along * 0.05 + float(q_i) * 7.0) * 6.0);
        float q_reach = progress * 0.01 * aurea.region.z * (0.4 + fx_hash1(float(q_i) * 3.0 + seed) * 0.8);
        q_crack = max(q_crack, exp(-q_perp / 1.4)
                    * smoothstep(q_reach, q_reach * 0.3, q_along)
                    * step(0.0, q_along));
    }
    q_col += crackColor.rgb * q_crack * crackAmount * 0.009;
    return fx_out(vec4(max(q_col, vec3(0.0)),
                       clamp(max(q_alpha, q_crack * crackAmount * 0.01), 0.0, 1.0)));
}
""", margin=384)

if __name__ == "__main__":
    write_plugins(PLUGINS)
