#!/usr/bin/env python3
"""DigiEffects Damage + Delirium Phenomena (omitted by Claude)."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from suites_common import F, I, B, E, C, P, A, plug, presets13, write_plugins

V, VD = "digieffects", "DigiEffects"
PLUGINS = []

# ---------------------------------------------------------------- Aged Film
PLUGINS.append(plug(
    "aged-film", "Aged Film", V, VD, "DigiEffects Damage",
    "Aged 8/16/35mm film: grain, dust, scratches, flicker, gate weave, "
    "fading and vignette with layered intensity controls.",
    [E("filmGauge", "Film Gauge", ["8mm", "16mm", "35mm", "Custom"], 1),
     F("ageAmount", "Age Amount (%)", 65, 0, 200),
     F("dustAmount", "Dust Amount (%)", 45, 0, 200),
     F("dustSize", "Dust Size (px)", 2.2, 0.3, 12),
     C("dustColor", "Dust Color", "#1A140E"),
     F("scratchAmount", "Scratches (%)", 35, 0, 200),
     F("scratchWidth", "Scratch Width (px)", 1.4, 0.2, 8),
     C("scratchColor", "Scratch Color", "#E8E0CC"),
     F("flickerAmount", "Flicker (%)", 22, 0, 100),
     F("flickerSpeed", "Flicker Speed (Hz)", 9, 0, 30),
     F("weaveAmount", "Gate Weave (px)", 2.5, 0, 30),
     F("weaveSpeed", "Weave Speed (Hz)", 3.5, 0, 20),
     F("fadeAmount", "Color Fade (%)", 38, 0, 100),
     C("fadeTint", "Fade Tint", "#C8A06A"),
     F("sepiaAmount", "Sepia (%)", 18, 0, 100),
     F("contrastLoss", "Contrast Loss (%)", 25, 0, 100),
     F("blurAmount", "Softness (px)", 1.2, 0, 20),
     F("hairAmount", "Hairs (%)", 20, 0, 100),
     F("stainAmount", "Stains (%)", 15, 0, 100),
     F("frameJitter", "Frame Jitter (px)", 1.0, 0, 20),
     B("sprocketHoles", "Sprocket Holes", False),
     F("sprocketSize", "Sprocket Size (%)", 5, 1, 20)],
    presets13([
        ("8mm Home Movie", dict(filmGauge=0, ageAmount=90, weaveAmount=5, flickerAmount=35, sepiaAmount=30)),
        ("16mm Newsreel", dict(filmGauge=1, ageAmount=55, scratchAmount=55, fadeAmount=20)),
        ("35mm Archive", dict(filmGauge=2, ageAmount=35, dustAmount=25, flickerAmount=10)),
        ("Heavy Damage", dict(ageAmount=160, dustAmount=120, scratchAmount=110, stainAmount=60)),
        ("Sepia Memory", dict(sepiaAmount=85, fadeAmount=55, contrastLoss=45)),
        ("Faded Color", dict(fadeAmount=80, sepiaAmount=5, contrastLoss=55)),
        ("Scratch Reel", dict(scratchAmount=140, scratchWidth=2.5, dustAmount=20)),
        ("Dusty Vault", dict(dustAmount=140, dustSize=3.5, hairAmount=60)),
        ("Flicker Projector", dict(flickerAmount=70, flickerSpeed=14, weaveAmount=4)),
        ("Clean Vintage", dict(ageAmount=25, dustAmount=12, scratchAmount=8, flickerAmount=6)),
        ("Sprocket Frame", dict(sprocketHoles=True, sprocketSize=7, ageAmount=70)),
        ("Stained Print", dict(stainAmount=90, fadeAmount=60, blurAmount=2.5)),
        ("Silent Era", dict(sepiaAmount=55, contrastLoss=65, frameJitter=3, flickerAmount=45, fadeAmount=70)),
    ]),
    r"""
vec4 aurea_main(vec2 uv) {
    float q_t = sm_time();
    float q_fr = floor(q_t * 18.0);
    vec2 q_weave = (fx_hash2(vec2(q_fr, seed)) - 0.5) * 2.0 * weaveAmount;
    q_weave += vec2(sin(q_t * weaveSpeed * 6.28), cos(q_t * weaveSpeed * 5.1)) * weaveAmount * 0.4;
    vec2 q_jit = (fx_hash2(vec2(q_fr * 1.7, seed + 3.0)) - 0.5) * 2.0 * frameJitter;
    vec2 q_uv = uv + fx_uv(q_weave + q_jit);
    vec4 q_c = fx_straight(fx_blur_src(q_uv, blurAmount, 16));
    float q_age = ageAmount * 0.01;
    float q_l = fx_luma(q_c.rgb);
    vec3 q_sepia = vec3(q_l * 1.07, q_l * 0.88, q_l * 0.62);
    q_c.rgb = mix(q_c.rgb, q_sepia, clamp(sepiaAmount * 0.01 * q_age, 0.0, 1.0));
    q_c.rgb = mix(q_c.rgb, fadeTint.rgb * (0.35 + q_l), clamp(fadeAmount * 0.01 * q_age, 0.0, 0.9));
    q_c.rgb = mix(q_c.rgb, vec3(0.42), clamp(contrastLoss * 0.01 * q_age, 0.0, 0.85) * 0.6);
    float q_fl = 1.0 + (fx_hash1(q_fr + seed) - 0.5) * flickerAmount * 0.02
               + sin(q_t * flickerSpeed * 6.28) * flickerAmount * 0.003;
    q_c.rgb *= q_fl;
    vec2 q_px = fx_px(uv);
    float q_dust = 0.0;
    for (int q_i = 0; q_i < 24; ++q_i) {
        vec2 q_h = fx_hash2(vec2(float(q_i) * 7.3, q_fr * 0.37 + seed));
        vec2 q_p = q_h * aurea.region.zw;
        float q_d = length(q_px - q_p) / max(dustSize * (0.5 + q_h.x), 0.2);
        q_dust = max(q_dust, smoothstep(1.6, 0.2, q_d) * step(0.35, fx_hash1(float(q_i) + q_fr)));
    }
    q_c.rgb = mix(q_c.rgb, dustColor.rgb, clamp(q_dust * dustAmount * 0.01 * q_age, 0.0, 1.0));
    float q_scr = 0.0;
    for (int q_i = 0; q_i < 10; ++q_i) {
        float q_x = fx_hash1(float(q_i) * 13.1 + seed + floor(q_t * 2.0)) * aurea.region.z;
        float q_wob = sin(uv.y * 40.0 + float(q_i)) * 1.5;
        float q_d = abs(q_px.x - q_x - q_wob) / max(scratchWidth, 0.1);
        q_scr = max(q_scr, smoothstep(1.4, 0.1, q_d) * step(0.45, fx_hash1(float(q_i) * 3.7 + seed)));
    }
    q_c.rgb = mix(q_c.rgb, scratchColor.rgb, clamp(q_scr * scratchAmount * 0.008 * q_age, 0.0, 1.0));
    float q_hair = smoothstep(0.96, 1.0, fx_noise(vec2(uv.x * 90.0, uv.y * 6.0 + q_fr)));
    q_c.rgb *= 1.0 - q_hair * hairAmount * 0.008 * q_age;
    float q_stain = fx_fbm(uv * 3.0 + seed, 4);
    q_c.rgb = mix(q_c.rgb, q_c.rgb * vec3(0.75, 0.62, 0.45),
                  smoothstep(0.55, 0.85, q_stain) * stainAmount * 0.01 * q_age);
    if (sprocketHoles > 0.5) {
        float q_sw = sprocketSize * 0.01;
        float q_row = fract(uv.y * 12.0);
        float q_hole = step(uv.x, q_sw) + step(1.0 - q_sw, uv.x);
        float q_slot = step(0.25, q_row) * step(q_row, 0.75);
        q_c.rgb = mix(q_c.rgb, vec3(0.02), clamp(q_hole * q_slot, 0.0, 1.0));
        q_c.a = max(q_c.a, clamp(q_hole, 0.0, 1.0));
    }
    float q_gauge = filmGauge < 0.5 ? 1.35 : (filmGauge < 1.5 ? 1.0 : 0.7);
    q_c.rgb *= 1.0 - smoothstep(0.55, 1.05, length(uv - 0.5) * 1.5) * 0.35 * q_gauge * q_age;
    return fx_out(q_c);
}
""", margin=64))

# ---------------------------------------------------------------- Artifact
PLUGINS.append(plug(
    "artifact", "Artifact", V, VD, "DigiEffects Damage",
    "Digital compression artifacts: DCT-style blocks, chroma bleeding, "
    "ringing and mosquito noise around edges.",
    [F("amount", "Artifact Amount (%)", 60, 0, 200),
     F("blockSize", "Block Size (px)", 16, 4, 128),
     F("quantize", "Quantization (%)", 55, 0, 100),
     F("chromaBleed", "Chroma Bleed (px)", 6, 0, 60),
     F("ringing", "Ringing (%)", 30, 0, 100),
     F("mosquito", "Mosquito Noise (%)", 35, 0, 150),
     F("blockShift", "Block Shift (px)", 3, 0, 40),
     F("shiftChance", "Shift Chance (%)", 18, 0, 100),
     F("colorSteps", "Color Steps", 24, 2, 256),
     F("keyframeRate", "Keyframe Rate (Hz)", 1.5, 0, 12),
     F("temporalSmear", "Temporal Smear (%)", 25, 0, 100),
     B("showGrid", "Show Block Grid", False),
     F("gridOpacity", "Grid Opacity (%)", 40, 0, 100),
     C("gridColor", "Grid Color", "#00FF88"),
     F("edgeBoost", "Edge Artifact Boost (%)", 40, 0, 200),
     F("flatBoost", "Flat Area Banding (%)", 30, 0, 100),
     A("shiftDirection", "Shift Direction"),
     F("bitratePulse", "Bitrate Pulse (%)", 20, 0, 100)],
    presets13([
        ("Low Bitrate Stream", dict(amount=95, blockSize=16, quantize=80, chromaBleed=10)),
        ("Old Webcam", dict(amount=80, blockSize=8, mosquito=70, temporalSmear=55)),
        ("Macroblock Melt", dict(amount=140, blockSize=32, blockShift=10, shiftChance=45)),
        ("Subtle Compression", dict(amount=25, quantize=30, ringing=15)),
        ("Chroma Soup", dict(chromaBleed=28, amount=85, colorSteps=12)),
        ("Posterized Blocks", dict(colorSteps=6, quantize=70, blockSize=24)),
        ("Ringing Edges", dict(ringing=90, edgeBoost=120, amount=70)),
        ("Mosquito Swarm", dict(mosquito=110, amount=75, blockSize=8)),
        ("Grid Debug", dict(showGrid=True, gridOpacity=70, amount=60)),
        ("Keyframe Pop", dict(keyframeRate=4, bitratePulse=80, amount=90)),
        ("Banding Sky", dict(flatBoost=95, colorSteps=10, amount=65)),
        ("Datamosh Lite", dict(blockShift=18, shiftChance=65, temporalSmear=70, amount=120)),
        ("Broadcast Safe", dict(amount=15, quantize=18, chromaBleed=2, mosquito=10)),
    ]),
    r"""
vec4 aurea_main(vec2 uv) {
    float q_t = sm_time();
    float q_kf = floor(q_t * max(keyframeRate, 0.01));
    float q_pulse = 1.0 + sin(q_t * keyframeRate * 6.28) * bitratePulse * 0.005;
    float q_amt = amount * 0.01 * q_pulse;
    vec2 q_px = fx_px(uv);
    vec2 q_cell = floor(q_px / blockSize);
    float q_h = fx_hash(q_cell + vec2(seed, q_kf * 3.1));
    vec2 q_shift = vec2(0.0);
    if (q_h < shiftChance * 0.01)
        q_shift = fx_dir(shiftDirection) * blockShift * (q_h * 7.0 - 2.0);
    vec2 q_buv = fx_uv((q_cell + 0.5) * blockSize + q_shift);
    vec4 q_block = fx_straight(fx_src(q_buv));
    vec4 q_src = fx_straight(fx_src(uv + fx_uv(q_shift * 0.4)));
    vec3 q_col = mix(q_src.rgb, q_block.rgb, clamp(quantize * 0.01 * q_amt, 0.0, 1.0));
    float q_steps = max(colorSteps, 2.0);
    vec3 q_post = floor(q_col * q_steps + 0.5) / q_steps;
    float q_flat = 1.0 - clamp(sm_edge(uv, 2.0), 0.0, 1.0);
    q_col = mix(q_col, q_post, clamp(q_amt * (0.35 + flatBoost * 0.006 * q_flat), 0.0, 1.0));
    vec2 q_co = fx_uv(vec2(chromaBleed, chromaBleed * 0.4));
    vec3 q_chroma = vec3(fx_straight(fx_src(uv + q_co)).r, q_col.g,
                         fx_straight(fx_src(uv - q_co)).b);
    q_col = mix(q_col, q_chroma, clamp(q_amt * 0.7, 0.0, 1.0));
    float q_e = sm_edge(uv, 3.0);
    float q_ring = sin(q_px.x * 1.9) * sin(q_px.y * 1.7);
    q_col += q_ring * q_e * ringing * 0.0016 * q_amt * (1.0 + edgeBoost * 0.01);
    float q_mos = fx_hash(floor(q_px / 3.0) + vec2(floor(q_t * 24.0), seed)) - 0.5;
    q_col += q_mos * q_e * mosquito * 0.0022 * q_amt;
    q_col = mix(q_col, q_block.rgb, temporalSmear * 0.003 * q_amt * q_h);
    if (showGrid > 0.5) {
        vec2 q_g = abs(fract(q_px / blockSize) - 0.5);
        float q_line = smoothstep(0.48, 0.5, max(q_g.x, q_g.y));
        q_col = mix(q_col, gridColor.rgb, q_line * gridOpacity * 0.01);
    }
    return fx_out(vec4(max(q_col, vec3(0.0)), q_src.a));
}
""", margin=96))

# ---------------------------------------------------------------- Blockade
PLUGINS.append(plug(
    "blockade", "Blockade", V, VD, "DigiEffects Damage",
    "Blocky pixelation wall: mosaic blocks with per-block offset, color "
    "quantization and reveal animation.",
    [F("blockWidth", "Block Width (px)", 28, 2, 256),
     F("blockHeight", "Block Height (px)", 28, 2, 256),
     F("amount", "Amount (%)", 85, 0, 100),
     E("sampleMode", "Sample Mode", ["Center", "Average", "Corner", "Random"], 1),
     F("blockOffset", "Block Offset (px)", 4, 0, 80),
     F("offsetChance", "Offset Chance (%)", 30, 0, 100),
     F("colorSteps", "Color Steps", 0, 0, 64),
     F("gapSize", "Gap Size (px)", 1.5, 0, 30),
     C("gapColor", "Gap Color", "#0A0A0C"),
     F("gapOpacity", "Gap Opacity (%)", 70, 0, 100),
     F("reveal", "Reveal (%)", 0, 0, 100),
     E("revealMode", "Reveal Mode", ["Random", "Left to Right", "Center Out", "Top Down"], 0),
     F("revealSoftness", "Reveal Softness (%)", 20, 0, 100),
     F("jitterSpeed", "Jitter Speed (Hz)", 0, 0, 24),
     F("blockScaleVar", "Block Scale Variation (%)", 0, 0, 100),
     B("roundBlocks", "Round Blocks", False),
     F("roundness", "Roundness (%)", 40, 0, 100)],
    presets13([
        ("Censor Mosaic", dict(blockWidth=36, blockHeight=36, amount=100, gapSize=0)),
        ("Pixel Wall", dict(blockWidth=48, blockHeight=48, gapSize=4, gapOpacity=90)),
        ("Fine Tiles", dict(blockWidth=10, blockHeight=10, gapSize=1)),
        ("Glitch Blocks", dict(blockOffset=22, offsetChance=55, jitterSpeed=8)),
        ("Reveal In", dict(reveal=55, revealMode=1, revealSoftness=35)),
        ("Center Reveal", dict(reveal=45, revealMode=2)),
        ("Poster Blocks", dict(colorSteps=8, blockWidth=32, blockHeight=32)),
        ("Brick Rows", dict(blockWidth=72, blockHeight=24, gapSize=3)),
        ("Vertical Strips", dict(blockWidth=14, blockHeight=180, gapSize=2)),
        ("Round Pixels", dict(roundBlocks=True, roundness=70, blockWidth=30, blockHeight=30)),
        ("Random Sample", dict(sampleMode=3, blockWidth=26, blockHeight=26)),
        ("Subtle Pixelate", dict(blockWidth=8, blockHeight=8, amount=70, gapSize=0)),
        ("Scale Chaos", dict(blockScaleVar=80, blockOffset=10, offsetChance=40)),
    ]),
    r"""
vec4 aurea_main(vec2 uv) {
    float q_t = sm_time();
    vec2 q_px = fx_px(uv);
    vec2 q_bs = vec2(blockWidth, blockHeight);
    vec2 q_cell = floor(q_px / q_bs);
    float q_h = fx_hash(q_cell + seed);
    float q_h2 = fx_hash(q_cell * 1.7 + seed + 5.0);
    vec2 q_center = (q_cell + 0.5) * q_bs;
    if (blockScaleVar > 0.5) q_center += (q_h - 0.5) * q_bs * blockScaleVar * 0.01;
    vec2 q_off = vec2(0.0);
    float q_jf = jitterSpeed > 0.01 ? floor(q_t * jitterSpeed) : 0.0;
    if (fx_hash(q_cell + vec2(seed, q_jf)) < offsetChance * 0.01)
        q_off = (fx_hash2(q_cell + vec2(q_jf, seed)) - 0.5) * 2.0 * blockOffset;
    vec4 q_block;
    int q_mode = int(floor(sampleMode + 0.5));
    if (q_mode == 1) q_block = fx_straight(fx_blur_src(fx_uv(q_center + q_off), max(blockWidth, blockHeight) * 0.35, 16));
    else if (q_mode == 2) q_block = fx_straight(fx_src(fx_uv(q_cell * q_bs + q_off)));
    else if (q_mode == 3) q_block = fx_straight(fx_src(fx_uv((q_cell + fx_hash2(q_cell + seed)) * q_bs + q_off)));
    else q_block = fx_straight(fx_src(fx_uv(q_center + q_off)));
    if (colorSteps > 1.5)
        q_block.rgb = floor(q_block.rgb * colorSteps + 0.5) / colorSteps;
    vec4 q_src = fx_straight(fx_src(uv));
    vec3 q_col = mix(q_src.rgb, q_block.rgb, amount * 0.01);
    float q_a = mix(q_src.a, q_block.a, amount * 0.01);
    vec2 q_local = abs(fract(q_px / q_bs) - 0.5) * q_bs;
    float q_gapd = min(q_bs.x * 0.5 - q_local.x, q_bs.y * 0.5 - q_local.y);
    float q_gap = smoothstep(gapSize, gapSize * 0.4, q_gapd);
    if (roundBlocks > 0.5) {
        float q_r = length((fract(q_px / q_bs) - 0.5) * q_bs);
        float q_rr = min(q_bs.x, q_bs.y) * 0.5 * (1.0 - roundness * 0.004);
        q_gap = max(q_gap, smoothstep(q_rr, q_rr + 2.0, q_r));
    }
    q_col = mix(q_col, gapColor.rgb, q_gap * gapOpacity * 0.01);
    q_a = max(q_a, q_gap * gapOpacity * 0.01);
    float q_field = q_h;
    int q_rm = int(floor(revealMode + 0.5));
    if (q_rm == 1) q_field = uv.x;
    else if (q_rm == 2) q_field = length(uv - 0.5) * 1.4;
    else if (q_rm == 3) q_field = uv.y;
    float q_rev = smoothstep(reveal * 0.01 - revealSoftness * 0.005,
                             reveal * 0.01 + revealSoftness * 0.005, q_field);
    q_col = mix(q_src.rgb, q_col, q_rev);
    q_a = mix(q_src.a, q_a, q_rev);
    return fx_out(vec4(max(q_col, vec3(0.0)), clamp(q_a, 0.0, 1.0)));
}
""", margin=96))

# ---------------------------------------------------------------- Destabilizer
PLUGINS.append(plug(
    "destabilizer", "Destabilizer", V, VD, "DigiEffects Damage",
    "Unstable playback: horizontal tearing, rolling bars, tracking noise, "
    "sync loss and signal dropout.",
    [F("amount", "Amount (%)", 60, 0, 200),
     F("tearAmount", "Horizontal Tear (px)", 26, 0, 300),
     F("tearBands", "Tear Bands", 7, 1, 40),
     F("rollSpeed", "Roll Speed (Hz)", 0.35, -4, 4),
     F("rollAmount", "Roll Amount (%)", 30, 0, 100),
     F("trackingNoise", "Tracking Noise (%)", 45, 0, 100),
     F("trackingPos", "Tracking Position (%)", 78, 0, 100),
     F("trackingWidth", "Tracking Width (%)", 14, 1, 60),
     F("syncLoss", "Sync Loss (%)", 25, 0, 100),
     F("dropout", "Dropout (%)", 18, 0, 100),
     F("chromaShift", "Chroma Shift (px)", 5, 0, 60),
     F("jitterAmount", "Jitter (px)", 3, 0, 40),
     F("jitterSpeed", "Jitter Speed (Hz)", 12, 0, 30),
     F("wobbleAmount", "Wobble (px)", 4, 0, 60),
     F("wobbleFreq", "Wobble Frequency", 6, 0.5, 40),
     F("brightnessSurge", "Brightness Surge (%)", 15, 0, 100),
     B("wrapRoll", "Wrap Roll", True),
     F("staticAmount", "Static (%)", 12, 0, 100)],
    presets13([
        ("Bad Tracking", dict(trackingNoise=90, trackingPos=55, amount=85)),
        ("Rolling Picture", dict(rollAmount=85, rollSpeed=0.8, amount=90)),
        ("Torn Signal", dict(tearAmount=90, tearBands=14, syncLoss=60)),
        ("VHS Wobble", dict(wobbleAmount=14, jitterAmount=6, chromaShift=10)),
        ("Dropout Storm", dict(dropout=75, staticAmount=55, amount=110)),
        ("Subtle Instability", dict(amount=25, tearAmount=8, trackingNoise=18)),
        ("Sync Collapse", dict(syncLoss=95, tearAmount=160, rollAmount=60)),
        ("Chroma Drift", dict(chromaShift=26, amount=80)),
        ("Head Switching", dict(trackingPos=96, trackingWidth=7, trackingNoise=95)),
        ("Surge", dict(brightnessSurge=80, jitterAmount=10, amount=90)),
        ("Slow Roll", dict(rollSpeed=0.12, rollAmount=100, wrapRoll=True)),
        ("Static Burst", dict(staticAmount=90, dropout=40, jitterSpeed=24)),
        ("Destroyed Tape", dict(amount=170, tearAmount=120, trackingNoise=100, dropout=60, staticAmount=45)),
    ]),
    r"""
vec4 aurea_main(vec2 uv) {
    float q_t = sm_time();
    float q_amt = amount * 0.01;
    vec2 q_uv = uv;
    float q_roll = fract(q_t * rollSpeed) * rollAmount * 0.01;
    q_uv.y += q_roll;
    if (wrapRoll > 0.5) q_uv.y = fract(q_uv.y);
    float q_band = floor(uv.y * tearBands + floor(q_t * 7.0) * 0.13);
    float q_th = fx_hash(vec2(q_band, floor(q_t * 9.0) + seed));
    float q_tear = (q_th - 0.5) * 2.0 * tearAmount * q_amt
                 * step(0.55, fx_hash(vec2(q_band * 3.1, floor(q_t * 5.0))));
    q_uv.x += fx_uv(vec2(q_tear, 0.0)).x;
    float q_wob = sin(uv.y * wobbleFreq * 6.28 + q_t * 7.0) * wobbleAmount * q_amt;
    float q_jit = (fx_hash1(floor(q_t * jitterSpeed) + seed) - 0.5) * 2.0 * jitterAmount * q_amt;
    q_uv.x += fx_uv(vec2(q_wob + q_jit, 0.0)).x;
    q_uv.x += sin(uv.y * 220.0 + q_t * 30.0) * syncLoss * 0.00012 * q_amt;
    vec2 q_co = fx_uv(vec2(chromaShift * q_amt, 0.0));
    vec4 q_c = fx_straight(fx_src(q_uv));
    q_c.r = fx_straight(fx_src(q_uv + q_co)).r;
    q_c.b = fx_straight(fx_src(q_uv - q_co)).b;
    float q_tp = trackingPos * 0.01;
    float q_tw = trackingWidth * 0.005;
    float q_track = smoothstep(q_tw, 0.0, abs(uv.y - q_tp));
    float q_noise = fx_hash(vec2(floor(fx_px(uv).x / 3.0), floor(fx_px(uv).y) + floor(q_t * 30.0)));
    q_c.rgb = mix(q_c.rgb, vec3(q_noise), q_track * trackingNoise * 0.01 * q_amt);
    q_c.rgb += (q_noise - 0.5) * staticAmount * 0.006 * q_amt;
    float q_drop = step(1.0 - dropout * 0.002 * q_amt,
                        fx_hash(vec2(floor(uv.y * 90.0), floor(q_t * 14.0) + seed)));
    q_c.rgb = mix(q_c.rgb, vec3(q_noise * 0.8), q_drop * 0.85);
    q_c.rgb *= 1.0 + sin(q_t * 2.7) * brightnessSurge * 0.004 * q_amt
             + (fx_hash1(floor(q_t * 11.0) + seed) - 0.5) * brightnessSurge * 0.006 * q_amt;
    return fx_out(q_c);
}
""", margin=160))

# ---------------------------------------------------------------- Interference
PLUGINS.append(plug(
    "interference", "Interference", V, VD, "DigiEffects Damage",
    "Broadcast interference: RF static, herringbone patterns, ghosting, "
    "hum bars and signal snow.",
    [F("amount", "Amount (%)", 55, 0, 200),
     F("staticAmount", "Static Snow (%)", 40, 0, 100),
     F("staticSize", "Static Size (px)", 1.6, 0.4, 10),
     F("herringbone", "Herringbone (%)", 30, 0, 100),
     F("herringFreq", "Herringbone Frequency", 90, 5, 400),
     A("herringAngle", "Herringbone Angle", 18),
     F("ghostAmount", "Ghost Image (%)", 35, 0, 100),
     F("ghostOffset", "Ghost Offset (px)", 42, -300, 300),
     F("ghostBlur", "Ghost Blur (px)", 3, 0, 40),
     F("humBar", "Hum Bar (%)", 25, 0, 100),
     F("humSpeed", "Hum Speed (Hz)", 0.4, -4, 4),
     F("humWidth", "Hum Width (%)", 22, 2, 80),
     F("colorNoise", "Color Noise (%)", 30, 0, 100),
     F("scanlineAmount", "Scanlines (%)", 25, 0, 100),
     F("scanlineCount", "Scanline Count", 240, 40, 900),
     F("signalFade", "Signal Fade (%)", 15, 0, 100),
     F("beatPattern", "Beat Pattern (%)", 20, 0, 100),
     F("beatFreq", "Beat Frequency", 140, 10, 600)],
    presets13([
        ("Antenna Snow", dict(staticAmount=85, signalFade=45, amount=90)),
        ("Ghost Channel", dict(ghostAmount=75, ghostOffset=90, amount=85)),
        ("Herringbone", dict(herringbone=90, herringFreq=160, amount=80)),
        ("Hum Bars", dict(humBar=85, humSpeed=0.7, amount=80)),
        ("Color Static", dict(colorNoise=90, staticAmount=60, amount=95)),
        ("Weak Signal", dict(signalFade=75, staticAmount=55, ghostAmount=50)),
        ("CRT Broadcast", dict(scanlineAmount=70, scanlineCount=320, herringbone=25)),
        ("Beat Interference", dict(beatPattern=90, beatFreq=260, amount=85)),
        ("Double Ghost", dict(ghostAmount=60, ghostOffset=-70, ghostBlur=8)),
        ("Subtle RF", dict(amount=22, staticAmount=15, herringbone=10)),
        ("Storm Static", dict(staticAmount=100, staticSize=2.6, signalFade=60, amount=130)),
        ("Rolling Hum", dict(humBar=70, humSpeed=1.6, humWidth=12)),
        ("Lost Channel", dict(amount=160, staticAmount=95, ghostAmount=70, herringbone=70, signalFade=70)),
    ]),
    r"""
vec4 aurea_main(vec2 uv) {
    float q_t = sm_time();
    float q_amt = amount * 0.01;
    vec4 q_c = fx_straight(fx_src(uv));
    vec2 q_go = fx_uv(vec2(ghostOffset, 0.0));
    vec4 q_ghost = fx_straight(fx_blur_src(uv + q_go, ghostBlur, 16));
    q_c.rgb = mix(q_c.rgb, q_c.rgb + q_ghost.rgb * 0.8, ghostAmount * 0.006 * q_amt);
    vec2 q_cell = floor(fx_px(uv) / max(staticSize, 0.2));
    float q_fr = floor(q_t * 24.0);
    float q_snow = fx_hash(q_cell + vec2(q_fr * 17.0, seed));
    vec3 q_cnoise = vec3(fx_hash(q_cell + q_fr), fx_hash(q_cell * 1.3 + q_fr + 9.0),
                         fx_hash(q_cell * 0.7 + q_fr + 4.0));
    vec3 q_static = mix(vec3(q_snow), q_cnoise, colorNoise * 0.01);
    q_c.rgb = mix(q_c.rgb, q_static, clamp(staticAmount * 0.007 * q_amt, 0.0, 0.95));
    vec2 q_hp = fx_rot(uv - 0.5, herringAngle);
    float q_hb = sin((q_hp.x + abs(q_hp.y) * 0.6) * herringFreq * 6.28 + q_t * 9.0);
    q_c.rgb += q_hb * herringbone * 0.0016 * q_amt;
    float q_beat = sin(uv.x * beatFreq * 6.28) * sin(uv.y * beatFreq * 0.83 * 6.28 + q_t * 5.0);
    q_c.rgb += q_beat * beatPattern * 0.0014 * q_amt;
    float q_humpos = fract(q_t * humSpeed);
    float q_humd = abs(fract(uv.y - q_humpos + 0.5) - 0.5);
    float q_hum = smoothstep(humWidth * 0.005, 0.0, q_humd);
    q_c.rgb *= 1.0 - q_hum * humBar * 0.006 * q_amt;
    float q_scan = 0.5 + 0.5 * sin(uv.y * scanlineCount * 6.28);
    q_c.rgb *= 1.0 - q_scan * scanlineAmount * 0.004 * q_amt;
    float q_fade = signalFade * 0.01 * q_amt * (0.6 + 0.4 * sin(q_t * 1.7));
    q_c.rgb = mix(q_c.rgb, vec3(0.45) + (q_static - 0.5) * 0.6, clamp(q_fade, 0.0, 0.9));
    return fx_out(q_c);
}
""", margin=160))

# ---------------------------------------------------------------- Overexpose
PLUGINS.append(plug(
    "overexpose", "Overexpose", V, VD, "DigiEffects Damage",
    "Blown-out exposure: highlight clipping, halation bleed, color "
    "washout and solarized extremes.",
    [F("exposure", "Exposure (stops)", 1.6, -4, 8),
     F("amount", "Amount (%)", 85, 0, 100),
     F("highlightClip", "Highlight Clip (%)", 55, 0, 100),
     F("clipSoftness", "Clip Softness (%)", 30, 0, 100),
     F("halation", "Halation Bleed (%)", 40, 0, 200),
     F("halationRadius", "Halation Radius (px)", 28, 0, 200),
     C("halationColor", "Halation Color", "#FFD9B0"),
     F("washout", "Color Washout (%)", 35, 0, 100),
     F("shadowLift", "Shadow Lift (%)", 20, 0, 100),
     F("solarize", "Solarize (%)", 0, 0, 100),
     F("solarizePoint", "Solarize Point (%)", 75, 10, 100),
     F("channelClip", "Channel Clip Bias (%)", 20, -100, 100),
     F("flicker", "Exposure Flicker (%)", 8, 0, 100),
     F("flickerSpeed", "Flicker Speed (Hz)", 6, 0, 30),
     F("vignetteBurn", "Edge Burn (%)", 15, 0, 100),
     B("protectSkin", "Protect Midtones", False)],
    presets13([
        ("Blown Highlights", dict(exposure=2.6, highlightClip=80, washout=55)),
        ("Nuclear Flash", dict(exposure=5.5, halation=120, halationRadius=70)),
        ("Soft Overexposure", dict(exposure=0.9, clipSoftness=70, washout=25)),
        ("Halation Dream", dict(exposure=1.4, halation=110, halationColor="#FFB37A")),
        ("Solarized", dict(solarize=85, solarizePoint=62, exposure=1.2)),
        ("Washed Polaroid", dict(washout=80, shadowLift=55, exposure=1.1)),
        ("Flicker Burn", dict(flicker=65, flickerSpeed=11, exposure=2.0)),
        ("Edge Burn", dict(vignetteBurn=85, exposure=1.8)),
        ("Channel Clip Red", dict(channelClip=80, exposure=2.2)),
        ("Channel Clip Blue", dict(channelClip=-80, exposure=2.2)),
        ("Midtone Safe", dict(protectSkin=True, exposure=2.4, highlightClip=65)),
        ("Whiteout", dict(exposure=7, washout=90, shadowLift=80)),
        ("Subtle Lift", dict(exposure=0.5, amount=70, washout=12)),
    ]),
    r"""
vec4 aurea_main(vec2 uv) {
    float q_t = sm_time();
    vec4 q_src = fx_straight(fx_src(uv));
    float q_fl = 1.0 + sin(q_t * flickerSpeed * 6.28) * flicker * 0.004
               + (fx_hash1(floor(q_t * 18.0) + seed) - 0.5) * flicker * 0.006;
    float q_gain = exp2(exposure) * q_fl;
    vec3 q_col = q_src.rgb * q_gain;
    vec3 q_bias = vec3(1.0 + channelClip * 0.004, 1.0, 1.0 - channelClip * 0.004);
    q_col *= q_bias;
    float q_clip = mix(4.0, 0.55, highlightClip * 0.01);
    float q_soft = max(clipSoftness * 0.01, 0.02) * q_clip;
    q_col = q_clip * tanh(q_col / max(q_clip, 0.05)) * (0.7 + q_soft);
    if (protectSkin > 0.5) {
        float q_l = fx_luma(q_src.rgb);
        float q_mid = smoothstep(0.05, 0.3, q_l) * smoothstep(0.85, 0.45, q_l);
        q_col = mix(q_col, q_src.rgb * sqrt(q_gain), q_mid * 0.55);
    }
    vec4 q_blur = fx_straight(fx_blur_src(uv, halationRadius, 24));
    float q_hl = smoothstep(0.45, 1.1, fx_luma(q_blur.rgb * q_gain));
    q_col += halationColor.rgb * q_hl * halation * 0.006;
    float q_l2 = fx_luma(q_col);
    q_col = mix(q_col, vec3(q_l2), washout * 0.006);
    q_col += shadowLift * 0.0022 * (1.0 - clamp(q_l2, 0.0, 1.0));
    if (solarize > 0.5) {
        float q_sp = solarizePoint * 0.01 * 1.6;
        vec3 q_sol = mix(q_col, abs(q_col - q_sp * 1.4), step(q_sp, q_col));
        q_col = mix(q_col, q_sol, solarize * 0.01);
    }
    float q_edge = smoothstep(0.45, 1.0, length(uv - 0.5) * 1.45);
    q_col += q_edge * vignetteBurn * 0.006;
    q_col = mix(q_src.rgb, q_col, amount * 0.01);
    return fx_out(vec4(max(q_col, vec3(0.0)), q_src.a));
}
""", margin=128))

# ---------------------------------------------------------------- Skew
PLUGINS.append(plug(
    "skew", "Skew", V, VD, "DigiEffects Damage",
    "Signal skew: diagonal tearing, line displacement, chromatic "
    "separation and rolling shutter slant.",
    [F("skewAmount", "Skew Amount (px)", 60, -600, 600),
     A("skewAngle", "Skew Angle", 90),
     F("amount", "Amount (%)", 85, 0, 100),
     E("skewMode", "Skew Mode", ["Linear", "Sine", "Random Lines", "Step"], 0),
     F("waveFreq", "Wave Frequency", 5, 0.2, 60),
     F("waveSpeed", "Wave Speed (Hz)", 0.8, -8, 8),
     F("lineJitter", "Line Jitter (px)", 8, 0, 120),
     F("jitterSpeed", "Jitter Speed (Hz)", 10, 0, 30),
     F("chromaSplit", "Chroma Split (px)", 6, 0, 80),
     F("tearChance", "Tear Chance (%)", 20, 0, 100),
     F("tearOffset", "Tear Offset (px)", 80, 0, 600),
     P("pivot", "Pivot", [0.5, 0.5]),
     F("rollShutter", "Rolling Shutter (%)", 25, 0, 100),
     F("verticalSquash", "Vertical Squash (%)", 0, -80, 80),
     B("wrapEdges", "Wrap Edges", False),
     F("smear", "Smear (%)", 15, 0, 100)],
    presets13([
        ("Diagonal Tear", dict(skewAmount=220, skewMode=3, tearChance=45)),
        ("Sine Warp", dict(skewMode=1, waveFreq=9, skewAmount=90)),
        ("Line Chaos", dict(skewMode=2, lineJitter=42, jitterSpeed=18)),
        ("Rolling Shutter", dict(rollShutter=90, skewAmount=140)),
        ("Chroma Skew", dict(chromaSplit=34, skewAmount=80)),
        ("Subtle Slant", dict(skewAmount=22, amount=70)),
        ("Extreme Skew", dict(skewAmount=520, wrapEdges=True)),
        ("Vertical Skew", dict(skewAngle=0, skewAmount=160)),
        ("Step Glitch", dict(skewMode=3, waveFreq=14, skewAmount=180)),
        ("Smear Lines", dict(smear=80, skewAmount=110, lineJitter=18)),
        ("Squashed Signal", dict(verticalSquash=55, skewAmount=70)),
        ("Pivot Corner", dict(pivot=[0.0, 0.0], skewAmount=260)),
        ("Tear Storm", dict(tearChance=75, tearOffset=260, lineJitter=30, amount=100)),
    ]),
    r"""
vec4 aurea_main(vec2 uv) {
    float q_t = sm_time();
    vec2 q_rel = uv - pivot;
    vec2 q_dir = fx_dir(skewAngle);
    float q_along = dot(q_rel, vec2(-q_dir.y, q_dir.x));
    float q_field = q_along;
    int q_mode = int(floor(skewMode + 0.5));
    if (q_mode == 1) q_field = sin(q_along * waveFreq * 6.28 - q_t * waveSpeed * 6.28) * 0.28;
    else if (q_mode == 2) q_field = (fx_hash(vec2(floor(uv.y * 240.0), floor(q_t * jitterSpeed) + seed)) - 0.5);
    else if (q_mode == 3) q_field = floor(q_along * waveFreq) / max(waveFreq, 0.1);
    float q_off = q_field * skewAmount * (amount * 0.01);
    float q_line = fx_hash(vec2(floor(fx_px(uv).y), floor(q_t * jitterSpeed) + seed));
    q_off += (q_line - 0.5) * 2.0 * lineJitter;
    float q_tear = step(1.0 - tearChance * 0.01,
                        fx_hash(vec2(floor(uv.y * 46.0), floor(q_t * 8.0) + seed)));
    q_off += q_tear * tearOffset * (fx_hash1(floor(uv.y * 46.0) + seed) - 0.3);
    q_off += uv.y * rollShutter * 1.6;
    vec2 q_uv = uv + fx_uv(q_dir * q_off);
    q_uv.y = pivot.y + (q_uv.y - pivot.y) * (1.0 - verticalSquash * 0.01);
    if (wrapEdges > 0.5) q_uv = fract(q_uv);
    vec2 q_co = fx_uv(q_dir * chromaSplit);
    vec4 q_c = fx_straight(fx_src(q_uv));
    q_c.r = fx_straight(fx_src(q_uv + q_co)).r;
    q_c.b = fx_straight(fx_src(q_uv - q_co)).b;
    if (smear > 0.5) {
        vec4 q_sm = fx_straight(fx_src(q_uv - fx_uv(q_dir * skewAmount * 0.12)));
        q_c.rgb = mix(q_c.rgb, (q_c.rgb + q_sm.rgb) * 0.5, smear * 0.008);
    }
    return fx_out(q_c);
}
""", margin=320))

# ------------------------------------------------------------- Phenomena
def _particles(slug, name, summary, params, presets, body, margin=160):
    return plug(slug, name, V, VD, "DigiEffects Delirium", summary,
                params, presets, body, margin=margin)

PLUGINS.append(_particles(
    "electrical-arcs", "Electrical Arcs",
    "Branching electrical arcs between two points with glow, flicker and "
    "secondary branches.",
    [P("pointA", "Point A", [0.18, 0.5]), P("pointB", "Point B", [0.82, 0.5]),
     F("arcCount", "Arc Count", 3, 1, 12),
     F("displacement", "Displacement (px)", 90, 0, 500),
     F("thickness", "Thickness (px)", 2.4, 0.3, 30),
     C("coreColor", "Core Color", "#FFFFFF"),
     C("glowColor", "Glow Color", "#6AB4FF"),
     F("glowAmount", "Glow (%)", 80, 0, 300),
     F("glowRadius", "Glow Radius (px)", 26, 0, 200),
     F("branchAmount", "Branches (%)", 45, 0, 100),
     F("branchLength", "Branch Length (%)", 45, 0, 100),
     F("flickerSpeed", "Flicker Speed (Hz)", 14, 0, 40),
     F("flickerAmount", "Flicker (%)", 55, 0, 100),
     F("segments", "Segments", 26, 4, 64),
     F("sourceBlend", "Source Blend (%)", 100, 0, 100),
     F("endpointGlow", "Endpoint Glow (%)", 60, 0, 200)],
    presets13([
        ("Tesla Coil", dict(arcCount=6, displacement=150, glowColor="#9AD1FF")),
        ("Lightning Bolt", dict(arcCount=1, thickness=5, displacement=190, branchAmount=80)),
        ("Plasma Bridge", dict(arcCount=9, displacement=55, glowAmount=140)),
        ("Red Arc", dict(glowColor="#FF5A4A", coreColor="#FFE8D8")),
        ("Green Arc", dict(glowColor="#52FF8A")),
        ("Thin Spark", dict(thickness=1.1, glowRadius=12, arcCount=2)),
        ("Chaotic Storm", dict(arcCount=12, displacement=260, flickerSpeed=26)),
        ("Calm Current", dict(flickerSpeed=4, flickerAmount=20, displacement=45)),
        ("Branching Tree", dict(branchAmount=95, branchLength=85, arcCount=2)),
        ("Vertical Strike", dict(pointA=[0.5, 0.05], pointB=[0.5, 0.95], displacement=120)),
        ("Diagonal Arc", dict(pointA=[0.1, 0.12], pointB=[0.9, 0.88])),
        ("Endpoint Flares", dict(endpointGlow=180, glowRadius=44)),
        ("Subtle Crackle", dict(arcCount=2, thickness=1.4, glowAmount=40, sourceBlend=100)),
    ]),
    r"""
float sm_seg(vec2 q_p, vec2 q_a, vec2 q_b) {
    vec2 q_pa = q_p - q_a; vec2 q_ba = q_b - q_a;
    float q_h = clamp(dot(q_pa, q_ba) / max(dot(q_ba, q_ba), 1e-6), 0.0, 1.0);
    return length(q_pa - q_ba * q_h);
}
vec4 aurea_main(vec2 uv) {
    float q_t = sm_time();
    vec4 q_src = fx_straight(fx_src(uv));
    vec2 q_px = fx_px(uv);
    vec2 q_a = fx_px(pointA); vec2 q_b = fx_px(pointB);
    vec2 q_ab = q_b - q_a;
    vec2 q_perp = normalize(vec2(-q_ab.y, q_ab.x) + vec2(1e-5));
    float q_fr = floor(q_t * max(flickerSpeed, 0.1));
    float q_best = 1e6; float q_branch = 1e6;
    int q_arcs = int(clamp(arcCount, 1.0, 12.0));
    int q_segs = int(clamp(segments, 4.0, 32.0));
    for (int q_i = 0; q_i < 12; ++q_i) {
        if (q_i >= q_arcs) break;
        vec2 q_prev = q_a;
        for (int q_j = 1; q_j <= 32; ++q_j) {
            if (q_j > q_segs) break;
            float q_f = float(q_j) / float(q_segs);
            float q_n = fx_noise(vec2(q_f * 9.0 + float(q_i) * 31.0,
                                      q_fr * 1.37 + seed)) - 0.5;
            float q_n2 = fx_noise(vec2(q_f * 23.0 + float(q_i) * 17.0,
                                       q_fr * 2.1 + seed)) - 0.5;
            vec2 q_p = q_a + q_ab * q_f
                + q_perp * (q_n * 2.0 + q_n2) * displacement * sin(q_f * 3.14159);
            if (q_j == q_segs) q_p = q_b;
            q_best = min(q_best, sm_seg(q_px, q_prev, q_p));
            if (branchAmount > 1.0 && q_j % 5 == 2) {
                float q_bh = fx_hash(vec2(float(q_i * 40 + q_j), q_fr + seed));
                if (q_bh < branchAmount * 0.01) {
                    vec2 q_dir = normalize(q_p - q_prev + vec2(1e-5));
                    vec2 q_bp = q_p + fx_rot(q_dir, (q_bh - 0.5) * 2.4)
                              * length(q_ab) * branchLength * 0.004;
                    q_branch = min(q_branch, sm_seg(q_px, q_p, q_bp));
                }
            }
            q_prev = q_p;
        }
    }
    float q_fl = 1.0 - flickerAmount * 0.006 * fx_hash1(q_fr * 3.3 + seed);
    float q_core = smoothstep(thickness, thickness * 0.25, q_best);
    float q_glow = exp(-q_best / max(glowRadius, 1.0)) * glowAmount * 0.01;
    float q_br = smoothstep(thickness * 0.7, 0.0, q_branch) * 0.8
               + exp(-q_branch / max(glowRadius * 0.6, 1.0)) * glowAmount * 0.005;
    float q_end = (exp(-length(q_px - q_a) / max(glowRadius, 1.0))
                 + exp(-length(q_px - q_b) / max(glowRadius, 1.0)))
                * endpointGlow * 0.008;
    vec3 q_col = q_src.rgb * (sourceBlend * 0.01);
    q_col += glowColor.rgb * (q_glow + q_br + q_end) * q_fl;
    q_col += coreColor.rgb * q_core * 1.6 * q_fl;
    float q_a2 = max(q_src.a, clamp(q_core + q_glow * 0.5, 0.0, 1.0));
    return fx_out(vec4(max(q_col, vec3(0.0)), q_a2));
}
"""))

PLUGINS.append(_particles(
    "fairy-dust", "Fairy Dust",
    "Magical sparkling dust trail: twinkling star particles drifting "
    "with swirl motion and soft glow.",
    [F("particleCount", "Particle Density (%)", 60, 1, 300),
     F("particleSize", "Particle Size (px)", 3.2, 0.3, 30),
     C("dustColor", "Dust Color", "#FFE9A8"),
     C("dustColor2", "Dust Color 2", "#FFB7E6"),
     F("twinkleSpeed", "Twinkle Speed (Hz)", 3.2, 0, 20),
     F("twinkleAmount", "Twinkle (%)", 75, 0, 100),
     F("driftSpeed", "Drift Speed (px/s)", 26, -300, 300),
     A("driftDirection", "Drift Direction", 65),
     F("swirlAmount", "Swirl (px)", 18, 0, 200),
     F("swirlSpeed", "Swirl Speed (Hz)", 0.7, 0, 6),
     F("glowAmount", "Glow (%)", 85, 0, 300),
     F("starAmount", "Star Sparkles (%)", 55, 0, 100),
     F("starSize", "Star Size (px)", 16, 1, 90),
     P("emitter", "Emitter", [0.5, 0.55]),
     F("emitterRadius", "Emitter Radius (%)", 42, 1, 100),
     F("sourceBlend", "Source Blend (%)", 100, 0, 100),
     F("fadeEdges", "Fade Edges (%)", 35, 0, 100)],
    presets13([
        ("Magic Trail", dict(particleCount=90, starAmount=80, glowAmount=130)),
        ("Golden Dust", dict(dustColor="#FFD76A", dustColor2="#FFF3C4")),
        ("Pink Pixie", dict(dustColor="#FF9AD5", dustColor2="#C4A8FF")),
        ("Blue Fairy", dict(dustColor="#8AD8FF", dustColor2="#E6F6FF")),
        ("Dense Swarm", dict(particleCount=220, particleSize=2.2)),
        ("Sparse Sparkle", dict(particleCount=22, starSize=26, starAmount=90)),
        ("Rising Dust", dict(driftDirection=0, driftSpeed=70)),
        ("Swirl Vortex", dict(swirlAmount=70, swirlSpeed=1.8)),
        ("Big Stars", dict(starSize=44, starAmount=100, particleSize=4.5)),
        ("Soft Bokeh Dust", dict(particleSize=9, glowAmount=160, starAmount=10)),
        ("Center Burst", dict(emitterRadius=16, particleCount=130)),
        ("Full Frame Magic", dict(emitterRadius=95, fadeEdges=10, particleCount=110)),
        ("Gentle Twinkle", dict(twinkleSpeed=1.4, particleCount=45, glowAmount=60)),
    ]),
    r"""
vec4 aurea_main(vec2 uv) {
    float q_t = sm_time();
    vec4 q_src = fx_straight(fx_src(uv));
    vec2 q_px = fx_px(uv);
    vec3 q_add = vec3(0.0); float q_alpha = 0.0;
    vec2 q_drift = fx_dir(driftDirection) * driftSpeed;
    int q_n = int(clamp(particleCount * 0.9, 4.0, 64.0));
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_n) break;
        vec2 q_h = fx_hash2(vec2(float(q_i) * 3.71, seed));
        float q_life = fract(q_t * 0.12 + q_h.x);
        vec2 q_p = fx_px(emitter) + (q_h - 0.5) * 2.0 * emitterRadius * 0.01
                 * aurea.region.zw;
        q_p += q_drift * (q_life * 2.2);
        q_p += vec2(sin(q_t * swirlSpeed * 6.28 + q_h.y * 40.0),
                    cos(q_t * swirlSpeed * 5.3 + q_h.x * 40.0)) * swirlAmount;
        float q_d = length(q_px - q_p);
        float q_tw = 1.0 - twinkleAmount * 0.01
                   + twinkleAmount * 0.01 * (0.5 + 0.5 * sin(q_t * twinkleSpeed * 6.28 + q_h.x * 90.0));
        float q_fade = sin(q_life * 3.14159);
        float q_core = exp(-q_d / max(particleSize, 0.2));
        vec2 q_rel = abs(q_px - q_p);
        float q_star = exp(-min(q_rel.x, q_rel.y) / max(particleSize * 0.35, 0.2))
                     * exp(-max(q_rel.x, q_rel.y) / max(starSize, 1.0));
        float q_i2 = (q_core + q_star * starAmount * 0.02) * q_tw * q_fade;
        vec3 q_col = mix(dustColor.rgb, dustColor2.rgb, q_h.y);
        q_add += q_col * q_i2 * (0.35 + glowAmount * 0.01);
        q_alpha = max(q_alpha, clamp(q_i2, 0.0, 1.0));
    }
    float q_edge = 1.0 - smoothstep(0.6, 1.05, length(uv - 0.5) * 1.5)
                 * fadeEdges * 0.01;
    vec3 q_col = q_src.rgb * (sourceBlend * 0.01) + q_add * q_edge;
    return fx_out(vec4(max(q_col, vec3(0.0)),
                       max(q_src.a, q_alpha * q_edge)));
}
"""))

PLUGINS.append(_particles(
    "fire", "Fire",
    "Procedural flames rising from an emitter: turbulence, color ramp "
    "from white-hot core to smoke, sparks and glow.",
    [P("emitter", "Emitter", [0.5, 0.92]),
     F("emitterWidth", "Emitter Width (%)", 46, 1, 100),
     F("flameHeight", "Flame Height (%)", 58, 2, 140),
     F("intensity", "Intensity (%)", 85, 0, 300),
     F("turbulence", "Turbulence (%)", 55, 0, 200),
     F("turbScale", "Turbulence Scale", 5.5, 0.5, 30),
     F("riseSpeed", "Rise Speed (%)", 100, -200, 400),
     F("windAmount", "Wind (px)", 12, -300, 300),
     C("coreColor", "Core Color", "#FFF6D8"),
     C("midColor", "Mid Color", "#FF9A2A"),
     C("tipColor", "Tip Color", "#C22E08"),
     F("smokeAmount", "Smoke (%)", 28, 0, 100),
     C("smokeColor", "Smoke Color", "#2A2624"),
     F("sparkAmount", "Sparks (%)", 35, 0, 150),
     F("glowAmount", "Glow (%)", 70, 0, 300),
     F("sourceBlend", "Source Blend (%)", 100, 0, 100),
     F("softness", "Softness (%)", 45, 0, 100)],
    presets13([
        ("Campfire", dict(flameHeight=48, emitterWidth=38, turbulence=65)),
        ("Inferno", dict(intensity=170, flameHeight=95, emitterWidth=80, glowAmount=150)),
        ("Candle", dict(emitterWidth=5, flameHeight=26, turbulence=25, intensity=70)),
        ("Blue Flame", dict(coreColor="#EAF6FF", midColor="#3FA9FF", tipColor="#123BFF")),
        ("Green Fire", dict(coreColor="#F2FFE2", midColor="#7DFF4A", tipColor="#0E7A2E")),
        ("Purple Arcane", dict(coreColor="#FFE9FF", midColor="#C44AFF", tipColor="#4A0E8A")),
        ("Smoky Burn", dict(smokeAmount=85, intensity=65, turbulence=80)),
        ("Wind Blown", dict(windAmount=130, flameHeight=70)),
        ("Spark Shower", dict(sparkAmount=110, intensity=110)),
        ("Low Embers", dict(flameHeight=20, intensity=55, smokeAmount=45)),
        ("Wall of Fire", dict(emitterWidth=100, flameHeight=80, intensity=140)),
        ("Gentle Flame", dict(turbulence=28, riseSpeed=55, softness=75)),
        ("Dragon Breath", dict(windAmount=210, flameHeight=45, emitter=[0.12, 0.5], intensity=150)),
    ]),
    r"""
vec4 aurea_main(vec2 uv) {
    float q_t = sm_time() * riseSpeed * 0.01;
    vec4 q_src = fx_straight(fx_src(uv));
    vec2 q_rel = uv - emitter;
    float q_h = clamp(-q_rel.y / max(flameHeight * 0.01, 0.02), -0.2, 1.4);
    float q_wid = emitterWidth * 0.005 * (1.0 - q_h * 0.55);
    float q_sway = sin(q_t * 2.3 + q_h * 7.0) * 0.02 * turbulence * 0.01
                 + windAmount * 0.0006 * q_h * q_h;
    float q_x = (q_rel.x - q_sway) / max(q_wid, 0.005);
    vec2 q_np = vec2(uv.x * turbScale, uv.y * turbScale * 0.7 + q_t * 1.9);
    float q_n = fx_fbm(q_np + seed, 5);
    float q_n2 = fx_fbm(q_np * 2.3 - vec2(0.0, q_t * 2.6) + seed + 9.0, 4);
    float q_shape = (1.0 - q_h) * 1.25 - abs(q_x) * (0.75 + q_h * 0.9)
                  + (q_n - 0.5) * turbulence * 0.011
                  + (q_n2 - 0.5) * turbulence * 0.006;
    float q_soft = max(softness * 0.004, 0.01);
    float q_flame = smoothstep(-q_soft, q_soft + 0.35, q_shape)
                  * step(-0.05, q_h) * smoothstep(1.35, 0.85, q_h);
    float q_heat = clamp(q_shape * 1.5 + (1.0 - q_h) * 0.55, 0.0, 1.6);
    vec3 q_fire = mix(tipColor.rgb, midColor.rgb, smoothstep(0.15, 0.75, q_heat));
    q_fire = mix(q_fire, coreColor.rgb, smoothstep(0.75, 1.35, q_heat));
    float q_smoke = smoothstep(0.55, 1.25, q_h)
                  * smoothstep(0.45, 0.8, fx_fbm(q_np * 1.4 + vec2(3.0, -q_t), 4))
                  * smokeAmount * 0.01;
    vec3 q_col = q_src.rgb * (sourceBlend * 0.01);
    q_col = mix(q_col, smokeColor.rgb, clamp(q_smoke, 0.0, 0.9));
    q_col += q_fire * q_flame * intensity * 0.014;
    q_col += midColor.rgb * q_flame * glowAmount * 0.004;
    float q_spark = 0.0;
    vec2 q_px = fx_px(uv);
    for (int q_i = 0; q_i < 28; ++q_i) {
        vec2 q_hh = fx_hash2(vec2(float(q_i) * 5.3, seed + 2.0));
        float q_life = fract(q_t * 0.35 + q_hh.x);
        vec2 q_p = fx_px(emitter) + vec2((q_hh.y - 0.5) * emitterWidth * 0.01 * aurea.region.z,
                                         -q_life * flameHeight * 0.012 * aurea.region.w);
        q_p.x += windAmount * q_life + sin(q_t * 6.0 + q_hh.x * 50.0) * 8.0;
        q_spark = max(q_spark, exp(-length(q_px - q_p) / 1.6) * (1.0 - q_life));
    }
    q_col += coreColor.rgb * q_spark * sparkAmount * 0.02;
    float q_a = max(q_src.a, clamp(q_flame + q_smoke + q_spark, 0.0, 1.0));
    return fx_out(vec4(max(q_col, vec3(0.0)), q_a));
}
"""))

PLUGINS.append(_particles(
    "fog-factory", "Fog Factory",
    "Layered rolling fog: multi-octave density, depth fade, light "
    "scattering and drifting banks.",
    [F("density", "Fog Density (%)", 55, 0, 200),
     C("fogColor", "Fog Color", "#C9D4DE"),
     F("fogHeight", "Fog Height (%)", 55, 0, 100),
     F("fogSoftness", "Height Softness (%)", 40, 0, 100),
     F("scale", "Noise Scale", 3.2, 0.3, 20),
     F("detail", "Detail (%)", 55, 0, 100),
     F("driftSpeed", "Drift Speed (px/s)", 18, -200, 200),
     A("driftDirection", "Drift Direction", 90),
     F("turbulence", "Turbulence (%)", 40, 0, 200),
     F("lightAmount", "Light Scattering (%)", 35, 0, 200),
     P("lightPos", "Light Position", [0.72, 0.22]),
     C("lightColor", "Light Color", "#FFE4B8"),
     F("depthFade", "Depth Fade (%)", 30, 0, 100),
     F("bankAmount", "Fog Banks (%)", 45, 0, 100),
     F("sourceBlend", "Source Blend (%)", 100, 0, 100),
     B("invertHeight", "Fog From Top", False)],
    presets13([
        ("Morning Mist", dict(density=42, fogColor="#DCE6EE", lightAmount=55)),
        ("Thick Pea Soup", dict(density=130, fogHeight=85, detail=35)),
        ("Ground Fog", dict(fogHeight=30, density=85, bankAmount=80)),
        ("Night Fog", dict(fogColor="#5A6B82", lightColor="#9AB8FF", density=75)),
        ("Golden Haze", dict(fogColor="#E8D9B8", lightColor="#FFC46A", lightAmount=90)),
        ("Fast Rolling", dict(driftSpeed=75, turbulence=85)),
        ("Still Air", dict(driftSpeed=3, turbulence=15, density=60)),
        ("Top Fog", dict(invertHeight=True, fogHeight=45, density=80)),
        ("Wispy Banks", dict(bankAmount=95, density=55, scale=2.0)),
        ("Dense Detail", dict(detail=95, scale=6.5, density=80)),
        ("Backlit Fog", dict(lightPos=[0.5, 0.45], lightAmount=140, density=70)),
        ("Subtle Atmosphere", dict(density=22, depthFade=55)),
        ("Storm Front", dict(density=115, driftSpeed=55, fogColor="#8A97A5", turbulence=110)),
    ]),
    r"""
vec4 aurea_main(vec2 uv) {
    float q_t = sm_time();
    vec4 q_src = fx_straight(fx_src(uv));
    vec2 q_drift = fx_dir(driftDirection) * driftSpeed * q_t;
    vec2 q_p = uv * scale + fx_uv(q_drift) * scale;
    float q_warp = fx_fbm(q_p * 0.8 + seed, 4);
    vec2 q_wp = q_p + (q_warp - 0.5) * turbulence * 0.02;
    float q_n = fx_fbm(q_wp, 5);
    float q_n2 = fx_fbm(q_wp * 2.7 - q_t * 0.05 + seed + 7.0, 4);
    float q_dens = mix(q_n, q_n * 0.65 + q_n2 * 0.55, detail * 0.01);
    float q_bank = 0.5 + 0.5 * sin(uv.y * 9.0 + q_warp * 6.0);
    q_dens *= mix(1.0, 0.55 + q_bank * 0.8, bankAmount * 0.01);
    float q_hgt = invertHeight > 0.5 ? uv.y : 1.0 - uv.y;
    float q_hmask = smoothstep(fogHeight * 0.01 + fogSoftness * 0.005,
                               fogHeight * 0.01 - fogSoftness * 0.005, q_hgt);
    float q_fog = clamp(q_dens * 1.7 - 0.42, 0.0, 1.0) * q_hmask * density * 0.016;
    float q_depth = 1.0 - fx_luma(q_src.rgb);
    q_fog *= mix(1.0, 0.45 + q_depth, depthFade * 0.01);
    float q_light = exp(-length(uv - lightPos) * 2.6) * lightAmount * 0.01;
    vec3 q_fogcol = fogColor.rgb + lightColor.rgb * q_light;
    vec3 q_col = mix(q_src.rgb * (sourceBlend * 0.01), q_fogcol,
                     clamp(q_fog, 0.0, 0.97));
    return fx_out(vec4(max(q_col, vec3(0.0)),
                       max(q_src.a, clamp(q_fog, 0.0, 1.0))));
}
""", margin=64))

PLUGINS.append(_particles(
    "rainfall", "Rainfall",
    "Rain streaks with wind slant, depth layers, splashes and mist.",
    [F("rainAmount", "Rain Amount (%)", 60, 0, 300),
     F("streakLength", "Streak Length (px)", 42, 2, 300),
     F("streakWidth", "Streak Width (px)", 1.5, 0.3, 10),
     F("fallSpeed", "Fall Speed (px/s)", 620, 10, 3000),
     A("windAngle", "Wind Angle", 12),
     C("rainColor", "Rain Color", "#BFD4E6"),
     F("opacity", "Opacity (%)", 55, 0, 100),
     F("depthLayers", "Depth Layers", 3, 1, 6),
     F("splashAmount", "Splashes (%)", 30, 0, 150),
     F("splashHeight", "Splash Height (%)", 88, 10, 100),
     F("mistAmount", "Mist (%)", 18, 0, 100),
     C("mistColor", "Mist Color", "#A8B8C6"),
     F("sourceDarken", "Scene Darken (%)", 12, 0, 80),
     F("sourceBlend", "Source Blend (%)", 100, 0, 100),
     F("gustAmount", "Gusts (%)", 25, 0, 100)],
    presets13([
        ("Downpour", dict(rainAmount=170, fallSpeed=900, opacity=75, mistAmount=40)),
        ("Light Drizzle", dict(rainAmount=28, streakLength=22, opacity=38)),
        ("Storm Slant", dict(windAngle=38, rainAmount=130, gustAmount=80)),
        ("Night Rain", dict(rainColor="#8FB6D9", sourceDarken=35, opacity=65)),
        ("Backlit Rain", dict(rainColor="#FFFFFF", opacity=85, streakWidth=2.2)),
        ("Splash Heavy", dict(splashAmount=95, rainAmount=110)),
        ("Mist Rain", dict(mistAmount=75, rainAmount=55, streakLength=30)),
        ("Fast Streaks", dict(fallSpeed=1600, streakLength=110)),
        ("Slow Motion Rain", dict(fallSpeed=180, streakLength=26, opacity=70)),
        ("Reverse Wind", dict(windAngle=-30, rainAmount=100)),
        ("Fine Rain", dict(streakWidth=0.8, rainAmount=150, streakLength=28)),
        ("Thick Drops", dict(streakWidth=3.4, rainAmount=70, streakLength=55)),
        ("Monsoon", dict(rainAmount=260, windAngle=30, mistAmount=60, splashAmount=80, sourceDarken=28)),
    ]),
    r"""
vec4 aurea_main(vec2 uv) {
    float q_t = sm_time();
    vec4 q_src = fx_straight(fx_src(uv));
    vec2 q_px = fx_px(uv);
    float q_gust = 1.0 + sin(q_t * 0.9) * gustAmount * 0.008;
    vec2 q_dir = fx_rot(vec2(0.0, 1.0), windAngle * q_gust);
    vec2 q_perp = vec2(-q_dir.y, q_dir.x);
    float q_rain = 0.0;
    int q_layers = int(clamp(depthLayers, 1.0, 6.0));
    for (int q_l = 0; q_l < 6; ++q_l) {
        if (q_l >= q_layers) break;
        float q_depth = 0.45 + float(q_l) * 0.32;
        float q_spacing = mix(150.0, 46.0, clamp(rainAmount * 0.01, 0.0, 2.0) * 0.5)
                        / q_depth;
        vec2 q_cellp = vec2(dot(q_px, q_perp), dot(q_px, q_dir)
                          - q_t * fallSpeed * q_depth);
        vec2 q_cell = floor(q_cellp / vec2(q_spacing, streakLength * 2.6 * q_depth));
        vec2 q_h = fx_hash2(q_cell + vec2(float(q_l) * 19.0, seed));
        vec2 q_local = q_cellp - (q_cell + vec2(q_h.x, q_h.y * 0.6))
                     * vec2(q_spacing, streakLength * 2.6 * q_depth);
        float q_streak = exp(-abs(q_local.x) / max(streakWidth * q_depth, 0.2))
                       * smoothstep(streakLength * q_depth, 0.0, abs(q_local.y));
        q_rain += q_streak * q_depth * step(q_h.y, clamp(rainAmount * 0.012, 0.0, 1.0));
    }
    q_rain = clamp(q_rain, 0.0, 1.4);
    vec3 q_col = q_src.rgb * (sourceBlend * 0.01) * (1.0 - sourceDarken * 0.01);
    q_col = mix(q_col, mistColor.rgb, mistAmount * 0.005);
    q_col += rainColor.rgb * q_rain * opacity * 0.014;
    float q_splash = 0.0;
    if (splashAmount > 0.5) {
        vec2 q_sp = vec2(q_px.x, q_px.y - splashHeight * 0.01 * aurea.region.w);
        for (int q_i = 0; q_i < 20; ++q_i) {
            vec2 q_h = fx_hash2(vec2(float(q_i) * 7.9, seed + 4.0));
            float q_life = fract(q_t * 2.4 + q_h.x);
            vec2 q_p = vec2(q_h.y * aurea.region.z, -sin(q_life * 3.14159) * 14.0);
            q_splash = max(q_splash, exp(-length(q_sp - q_p) / 2.2) * (1.0 - q_life));
        }
    }
    q_col += rainColor.rgb * q_splash * splashAmount * 0.012;
    return fx_out(vec4(max(q_col, vec3(0.0)),
                       max(q_src.a, clamp(q_rain * opacity * 0.01, 0.0, 1.0))));
}
""", margin=96))

PLUGINS.append(_particles(
    "snowstorm", "Snowstorm",
    "Falling snow with depth layers, wind gusts, swirl and accumulation "
    "haze.",
    [F("snowAmount", "Snow Amount (%)", 60, 0, 300),
     F("flakeSize", "Flake Size (px)", 3.4, 0.4, 24),
     F("fallSpeed", "Fall Speed (px/s)", 95, 5, 800),
     A("windAngle", "Wind Angle", 18),
     F("windAmount", "Wind (px/s)", 35, -400, 400),
     F("gustAmount", "Gusts (%)", 35, 0, 100),
     F("swirlAmount", "Swirl (px)", 16, 0, 160),
     C("snowColor", "Snow Color", "#FFFFFF"),
     F("opacity", "Opacity (%)", 85, 0, 100),
     F("depthLayers", "Depth Layers", 4, 1, 7),
     F("blurAmount", "Flake Blur (%)", 35, 0, 100),
     F("hazeAmount", "Whiteout Haze (%)", 16, 0, 100),
     F("sourceBlend", "Source Blend (%)", 100, 0, 100),
     F("sparkleAmount", "Sparkle (%)", 25, 0, 150)],
    presets13([
        ("Blizzard", dict(snowAmount=220, windAmount=170, gustAmount=90, hazeAmount=55)),
        ("Gentle Snowfall", dict(snowAmount=45, fallSpeed=60, windAmount=8, swirlAmount=22)),
        ("Big Flakes", dict(flakeSize=8.5, snowAmount=55, blurAmount=55)),
        ("Fine Snow", dict(flakeSize=1.6, snowAmount=180, fallSpeed=130)),
        ("Whiteout", dict(hazeAmount=90, snowAmount=200, opacity=95)),
        ("Night Snow", dict(snowColor="#D8E6F5", sparkleAmount=70)),
        ("Swirling Storm", dict(swirlAmount=80, gustAmount=80, windAmount=90)),
        ("Slow Motion", dict(fallSpeed=32, flakeSize=5.5, opacity=92)),
        ("Reverse Wind", dict(windAmount=-120, windAngle=-24)),
        ("Sparkle Snow", dict(sparkleAmount=110, snowAmount=90)),
        ("Sparse Flakes", dict(snowAmount=20, flakeSize=4.2)),
        ("Dense Layers", dict(depthLayers=7, snowAmount=160)),
        ("Christmas Card", dict(snowAmount=85, flakeSize=4.6, sparkleAmount=55, hazeAmount=22)),
    ]),
    r"""
vec4 aurea_main(vec2 uv) {
    float q_t = sm_time();
    vec4 q_src = fx_straight(fx_src(uv));
    vec2 q_px = fx_px(uv);
    float q_gust = 1.0 + sin(q_t * 0.7 + uv.y * 3.0) * gustAmount * 0.01;
    float q_snow = 0.0; float q_spark = 0.0;
    int q_layers = int(clamp(depthLayers, 1.0, 7.0));
    for (int q_l = 0; q_l < 7; ++q_l) {
        if (q_l >= q_layers) break;
        float q_depth = 0.35 + float(q_l) * 0.3;
        float q_spacing = mix(190.0, 62.0, clamp(snowAmount * 0.008, 0.0, 1.0)) / q_depth;
        vec2 q_windv = fx_rot(vec2(windAmount, 0.0), windAngle);
        vec2 q_off = vec2(q_t * q_windv.x * q_gust * q_depth
                        + sin(q_t * 1.3 + float(q_l)) * swirlAmount,
                          q_t * (fallSpeed + q_windv.y) * q_depth);
        vec2 q_gp = (q_px - q_off) / q_spacing;
        vec2 q_cell = floor(q_gp);
        for (int q_y = -1; q_y <= 1; ++q_y) {
            for (int q_x = -1; q_x <= 1; ++q_x) {
                vec2 q_c = q_cell + vec2(float(q_x), float(q_y));
                vec2 q_h = fx_hash2(q_c + vec2(float(q_l) * 23.0, seed));
                if (q_h.x > clamp(snowAmount * 0.014, 0.0, 1.0)) continue;
                vec2 q_p = (q_c + q_h) * q_spacing + q_off;
                q_p.x += sin(q_t * (1.0 + q_h.y) + q_h.x * 60.0) * swirlAmount * q_depth;
                float q_d = length(q_px - q_p);
                float q_r = flakeSize * q_depth * (0.6 + q_h.y * 0.8);
                float q_soft = mix(0.35, 1.0, blurAmount * 0.01);
                float q_f = smoothstep(q_r, q_r * (1.0 - q_soft) + 0.01, q_d);
                q_snow += q_f * (0.35 + q_depth * 0.45);
                q_spark = max(q_spark, q_f * step(0.93, fx_hash(q_c + floor(q_t * 6.0))));
            }
        }
    }
    q_snow = clamp(q_snow, 0.0, 1.3);
    vec3 q_col = q_src.rgb * (sourceBlend * 0.01);
    q_col = mix(q_col, snowColor.rgb, hazeAmount * 0.006);
    q_col = mix(q_col, snowColor.rgb, clamp(q_snow * opacity * 0.01, 0.0, 1.0));
    q_col += vec3(1.0) * q_spark * sparkleAmount * 0.012;
    return fx_out(vec4(max(q_col, vec3(0.0)),
                       max(q_src.a, clamp(q_snow * opacity * 0.01, 0.0, 1.0))));
}
""", margin=96))

PLUGINS.append(_particles(
    "sparks", "Sparks",
    "Hot spark particles bursting from an emitter with gravity, trails, "
    "bounce and cooling color.",
    [P("emitter", "Emitter", [0.5, 0.62]),
     F("sparkCount", "Spark Density (%)", 65, 1, 300),
     F("burstSpeed", "Burst Speed (px/s)", 330, 10, 2000),
     A("burstDirection", "Burst Direction", 0),
     F("spread", "Spread (deg)", 130, 0, 360),
     F("gravity", "Gravity (px/s2)", 520, -1500, 3000),
     F("drag", "Drag (%)", 22, 0, 95),
     F("sparkSize", "Spark Size (px)", 2.0, 0.3, 14),
     F("trailLength", "Trail Length (%)", 55, 0, 100),
     C("hotColor", "Hot Color", "#FFF3C8"),
     C("coolColor", "Cool Color", "#FF5A18"),
     F("glowAmount", "Glow (%)", 75, 0, 300),
     F("lifeTime", "Life Time (s)", 1.6, 0.1, 8),
     F("floorY", "Floor Position (%)", 92, 10, 110),
     F("bounce", "Bounce (%)", 35, 0, 95),
     F("sourceBlend", "Source Blend (%)", 100, 0, 100),
     B("continuous", "Continuous Emission", True)],
    presets13([
        ("Welding", dict(sparkCount=150, burstSpeed=420, spread=200, glowAmount=120)),
        ("Grinder Shower", dict(burstDirection=115, spread=55, sparkCount=180, bounce=65)),
        ("Firework Burst", dict(spread=360, burstSpeed=560, gravity=240, lifeTime=2.6)),
        ("Ember Rise", dict(gravity=-160, burstSpeed=120, spread=70, coolColor="#FF8A3A")),
        ("Blue Sparks", dict(hotColor="#EAF6FF", coolColor="#2A7AFF")),
        ("Long Trails", dict(trailLength=100, sparkSize=1.5, burstSpeed=520)),
        ("Bouncy Floor", dict(bounce=90, floorY=82, gravity=760)),
        ("Sparse Crackle", dict(sparkCount=24, burstSpeed=240)),
        ("Dense Fountain", dict(sparkCount=240, burstDirection=0, spread=42, burstSpeed=640)),
        ("Side Blast", dict(burstDirection=90, spread=70, burstSpeed=700)),
        ("Slow Embers", dict(burstSpeed=110, gravity=90, lifeTime=4.5, sparkSize=3.2)),
        ("Hot White", dict(hotColor="#FFFFFF", coolColor="#FFD76A", glowAmount=150)),
        ("Single Burst", dict(continuous=False, sparkCount=170, spread=300)),
    ]),
    r"""
vec4 aurea_main(vec2 uv) {
    float q_t = sm_time();
    vec4 q_src = fx_straight(fx_src(uv));
    vec2 q_px = fx_px(uv);
    vec2 q_e = fx_px(emitter);
    vec3 q_add = vec3(0.0); float q_alpha = 0.0;
    int q_n = int(clamp(sparkCount * 0.55, 4.0, 64.0));
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_n) break;
        vec2 q_h = fx_hash2(vec2(float(q_i) * 4.37, seed));
        vec2 q_h2 = fx_hash2(vec2(float(q_i) * 9.13, seed + 6.0));
        float q_age = continuous > 0.5 ? fract(q_t / max(lifeTime, 0.05) + q_h.x) * lifeTime
                                       : mod(q_t, lifeTime * 1.8);
        if (q_age > lifeTime) continue;
        float q_ang = burstDirection + (q_h.y - 0.5) * spread * 0.0174533;
        vec2 q_v = fx_dir(q_ang) * burstSpeed * (0.35 + q_h2.x * 0.95);
        float q_dragk = exp(-drag * 0.02 * q_age);
        vec2 q_p = q_e + q_v * q_age * q_dragk
                 + vec2(0.0, gravity * 0.5 * q_age * q_age);
        float q_floor = floorY * 0.01 * aurea.region.w;
        if (q_p.y > q_floor) q_p.y = q_floor - (q_p.y - q_floor) * bounce * 0.01;
        vec2 q_vel = q_v * q_dragk + vec2(0.0, gravity * q_age);
        vec2 q_rel = q_px - q_p;
        float q_along = dot(q_rel, normalize(q_vel + vec2(1e-4)));
        float q_perp = length(q_rel - normalize(q_vel + vec2(1e-4)) * q_along);
        float q_trail = trailLength * 0.01 * length(q_vel) * 0.09;
        float q_body = exp(-q_perp / max(sparkSize, 0.2))
                     * smoothstep(q_trail, 0.0, abs(q_along + q_trail * 0.5));
        float q_cool = clamp(q_age / max(lifeTime, 0.05), 0.0, 1.0);
        vec3 q_col = mix(hotColor.rgb, coolColor.rgb, q_cool);
        float q_i2 = q_body * (1.0 - q_cool * 0.75) * (0.4 + glowAmount * 0.01);
        q_add += q_col * q_i2;
        q_alpha = max(q_alpha, clamp(q_body, 0.0, 1.0));
    }
    vec3 q_col = q_src.rgb * (sourceBlend * 0.01) + q_add;
    return fx_out(vec4(max(q_col, vec3(0.0)), max(q_src.a, q_alpha)));
}
"""))

if __name__ == "__main__":
    write_plugins(PLUGINS)
