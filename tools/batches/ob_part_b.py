#!/usr/bin/env python3
"""Batch 2d part B quality rebuild: Memleak, TheSauceCode, PixDither,
VariFont. Research: docs/research/other_b_b.md. Main/original controls
first, promo-like defaults, finishing section appended by plug()."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from other_b_common import (  # noqa: E402
    A, B, BLEND_OPTS, C, E, EDGE_OPTS, F, I, P, QUALITY_OPTS, plug, preset,
)

# ---------------------------------------------------------------- Memleak
# Procedural memory byte-stream interpreted as pixels (see research doc).
MEMLEAK_PARAMS = [
    F("size", "Size (memory px across)", 320, 48, 1024),
    E("bitDepth", "Style (Bit Depth)",
      ["Zesty (8 bpc)", "Cloudy (16 bpc)", "Tripping (32 bpc)"], 0),
    F("amount", "Amount (%)", 100, 0, 100),
    E("blendMode", "Blend With Layer", BLEND_OPTS, 0),
    I("seed", "Seed (new memory dump)", 7, 0, 9999),
    F("redumpRate", "Re-Dump Rate (Hz)", 1.0, 0, 12),
    F("scrollSpeed", "Byte Scroll (KB/s)", 0, 0, 512),
    F("offsetKB", "Memory Offset (KB)", 0, 0, 4096),
    I("shiftBytes", "Byte Misalignment", 0, 0, 15),
    E("byteOrder", "Byte Order", ["RGBA", "BGRA", "ARGB", "ABGR"], 0),
    I("chromaShift", "Channel Byte Shift", 0, -8, 8),
    F("structureAmount", "Heap Structure (%)", 75, 0, 100),
    F("textRunAmount", "Text Runs (%)", 45, 0, 100),
    F("pointerAmount", "Pointer Tables (%)", 45, 0, 100),
    F("zeroPageAmount", "Zero Pages (%)", 25, 0, 100),
    F("alignmentAmount", "Alignment Padding (%)", 55, 0, 100),
    E("fillByte", "Padding Fill Byte",
      ["CD Uninitialized", "DD Freed", "00 Zero", "FF", "Random"], 0),
    F("heapBlockKB", "Heap Block Size (KB)", 2, 0.25, 64),
    F("pixelScale", "Pixel Scale (%)", 100, 25, 400),
    F("aspectStretch", "Row Aspect (%)", 100, 25, 400),
    F("strideSkew", "Stride Skew (px/row)", 0, -32, 32),
    F("tearAmount", "Row Tears (%)", 18, 0, 100),
    F("burstAmount", "Corruption Bursts (%)", 20, 0, 100),
    F("scanlineAmount", "Scanlines (%)", 12, 0, 100),
    E("floatMode", "32 bpc Float Mapping",
      ["Wrap", "Clamp", "Absolute Soft", "Fract"], 0),
    F("hdrGain", "32 bpc HDR Gain (%)", 100, 1, 800),
    E("alphaMode", "Alpha Source",
      ["From Memory", "Opaque", "Layer Alpha", "Inverted Memory"], 1),
    F("alphaThreshold", "Alpha Threshold (%)", 0, 0, 100),
    E("maskMode", "Mask By Layer",
      ["None", "Layer Luma", "Layer Alpha", "Inverse Luma"], 0),
    F("sourceBleed", "Source Bleed (%)", 0, 0, 100),
    F("saturation", "Memory Saturation (%)", 112, 0, 300),
    F("contrast", "Memory Contrast (%)", 104, 0, 300),
    F("blackPoint", "Black Point (%)", 0, 0, 90),
    F("whitePoint", "White Point (%)", 100, 10, 100),
    A("hueRotate", "Hue Rotate"),
    B("invert", "Invert Memory", False),
    I("posterize", "Posterize Levels (0=off)", 0, 0, 32),
    E("viewMode", "View",
      ["Result", "Memory Only", "Byte Map", "Alpha"], 0),
    E("edgeMode", "Edge Mode", EDGE_OPTS, 1),
    E("quality", "Quality", QUALITY_OPTS, 1),
]

MEMLEAK_GLSL = r"""
float ml_hash(float q_i, float q_s) {
    return fx_hash(vec2(mod(q_i, 8192.0), floor(q_i / 8192.0) + q_s * 17.31));
}
// One byte of the procedural memory dump. Heap blocks (blockBytes long)
// each hold one region type: random heap, text, pointers, zero page,
// float array or code, so the picture has structured garbage, not noise.
float ml_byte(float q_idx, float q_dump) {
    float q_blockBytes = max(heapBlockKB, 0.05) * 1024.0;
    float q_block = floor(q_idx / q_blockBytes);
    float q_inBlock = q_idx - q_block * q_blockBytes;
    float q_s = seed + q_dump * 131.7;
    float q_type = fx_hash(vec2(q_block * 1.37 + 3.1, q_s));
    float q_struct = structureAmount * 0.01;
    float q_byte = floor(ml_hash(q_idx, q_s) * 256.0);
    // Alignment padding at the end of every 64-byte cache line.
    float q_linePos = mod(q_idx, 64.0);
    if (q_linePos >= 56.0
        && fx_hash(vec2(floor(q_idx / 64.0), q_s + 5.0)) < alignmentAmount * 0.01) {
        int q_fb = int(floor(fillByte + 0.5));
        if (q_fb == 0) return 205.0;
        if (q_fb == 1) return 221.0;
        if (q_fb == 2) return 0.0;
        if (q_fb == 3) return 255.0;
        return q_byte;
    }
    if (q_type > q_struct) return q_byte;
    float q_kind = fx_hash(vec2(q_block * 2.91 + 7.7, q_s + 1.0));
    float q_textW = textRunAmount * 0.01;
    float q_ptrW = q_textW + pointerAmount * 0.01;
    float q_zeroW = q_ptrW + zeroPageAmount * 0.01;
    if (q_kind < q_textW * 0.55) {
        // Text run: word-shaped ASCII with spaces and string terminators.
        float q_word = floor(q_inBlock / 6.0);
        float q_pos = mod(q_inBlock, 6.0);
        float q_wlen = 2.0 + floor(fx_hash(vec2(q_word, q_block + q_s)) * 4.0);
        if (q_pos >= q_wlen) return q_pos > q_wlen ? 0.0 : 32.0;
        float q_ch = fx_hash(vec2(q_inBlock * 1.13, q_block * 3.7 + q_s));
        if (q_ch < 0.72) return 97.0 + floor(q_ch / 0.72 * 26.0);
        if (q_ch < 0.85) return 65.0 + floor((q_ch - 0.72) / 0.13 * 26.0);
        if (q_ch < 0.94) return 48.0 + floor((q_ch - 0.85) / 0.09 * 10.0);
        return 33.0 + floor((q_ch - 0.94) / 0.06 * 14.0);
    }
    if (q_kind < q_ptrW * 0.55) {
        // Pointer table: 8-byte little-endian addresses, slowly varying
        // low bytes, 0x55/0x7f high-ish byte, zero top bytes.
        float q_pos = mod(q_inBlock, 8.0);
        float q_ptr = floor(q_inBlock / 8.0);
        float q_base = fx_hash(vec2(q_ptr * 0.031, q_block + q_s)) * 65536.0;
        if (q_pos < 2.0) return mod(floor(q_base / pow(256.0, q_pos))
                                  + q_ptr * (q_pos + 1.0) * 16.0, 256.0);
        if (q_pos == 2.0) return 32.0 + mod(q_ptr * 7.0, 96.0);
        if (q_pos == 3.0) return fx_hash(vec2(q_block, q_s)) < 0.5 ? 85.0 : 127.0;
        return 0.0;
    }
    if (q_kind < q_zeroW * 0.55) {
        // Zero page with rare stray values.
        return ml_hash(q_idx, q_s + 9.0) < 0.015 ? q_byte : 0.0;
    }
    if (q_kind < 0.82) {
        // Float array: plausible IEEE-754 values (constrained exponent).
        float q_pos = mod(q_inBlock, 4.0);
        float q_fl = floor(q_inBlock / 4.0);
        float q_h = fx_hash(vec2(q_fl * 1.71, q_block + q_s));
        if (q_pos == 3.0) return (q_h < 0.5 ? 63.0 : 191.0)
                               + floor(fract(q_h * 7.0) * 3.0);
        if (q_pos == 2.0) return floor(fract(q_h * 13.0) * 128.0)
                               + (fract(q_h * 29.0) < 0.5 ? 0.0 : 128.0);
        return floor(ml_hash(q_idx, q_s + 3.0) * 256.0);
    }
    // Code segment: repeating opcode-ish pattern with operands.
    float q_op = mod(q_inBlock, 5.0);
    if (q_op == 0.0) return 72.0 + floor(fx_hash(vec2(floor(q_inBlock / 5.0),
                                       q_block + q_s)) * 16.0);
    if (q_op == 1.0) return 139.0;
    return floor(ml_hash(q_idx, q_s + 6.0) * 256.0);
}
float ml_float(vec4 q_b) {
    // Manual IEEE-754 decode of 4 bytes (little-endian).
    float q_sign = q_b.w >= 128.0 ? -1.0 : 1.0;
    float q_exp = mod(q_b.w, 128.0) * 2.0 + (q_b.z >= 128.0 ? 1.0 : 0.0);
    float q_mant = (mod(q_b.z, 128.0) * 65536.0 + q_b.y * 256.0 + q_b.x)
                 / 8388608.0;
    if (q_exp >= 255.0) return q_mant > 0.0 ? 0.0 : q_sign * 64.0;
    if (q_exp <= 0.0) return q_sign * q_mant * 1e-30;
    return q_sign * (1.0 + q_mant) * pow(2.0, clamp(q_exp - 127.0, -40.0, 40.0));
}
float ml_map_float(float q_v) {
    int q_m = int(floor(floatMode + 0.5));
    float q_g = hdrGain * 0.01;
    if (q_m == 1) return clamp(q_v * q_g, 0.0, 4.0);
    if (q_m == 2) { float q_a = abs(q_v) * q_g; return q_a / (1.0 + q_a) * 1.6; }
    if (q_m == 3) return fract(abs(q_v) * q_g);
    float q_w = fract(q_v * q_g * 0.5 + 0.5);
    return q_w * q_w * 2.2;
}
vec4 aurea_main(vec2 uv) {
    vec2 q_px = fx_px(uv);
    vec2 q_region = max(aurea.region.zw, vec2(1.0));
    float q_dump = redumpRate > 0.01 ? floor(aurea.time.x * redumpRate) : 0.0;
    float q_memW = max(size / max(pixelScale * 0.01, 0.05), 8.0);
    float q_cellW = q_region.x / q_memW;
    float q_cellH = q_cellW * max(aspectStretch * 0.01, 0.05);
    vec2 q_cell = floor(q_px / vec2(q_cellW, q_cellH));
    // Row tears + corruption bursts re-dump whole bands.
    float q_rowHash = fx_hash(vec2(q_cell.y * 1.93, seed + q_dump * 7.0));
    if (q_rowHash < tearAmount * 0.01 * 0.35)
        q_cell.x += (q_rowHash - 0.5) * q_memW * 0.6;
    float q_band = floor(q_cell.y / 9.0);
    if (fx_hash(vec2(q_band * 3.3, seed + q_dump)) < burstAmount * 0.01 * 0.4)
        q_dump += 57.0 + q_band;
    q_cell.x += q_cell.y * strideSkew / max(q_cellW, 0.001) * 0.25;
    int q_depth = int(floor(bitDepth + 0.5));
    float q_bpp = q_depth == 0 ? 4.0 : (q_depth == 1 ? 8.0 : 16.0);
    float q_base = (q_cell.y * q_memW + q_cell.x) * q_bpp
                 + shiftBytes + offsetKB * 1024.0
                 + floor(aurea.time.x * scrollSpeed * 1024.0);
    vec4 q_mem = vec4(0.0);
    if (q_depth == 0) {
        for (int q_i = 0; q_i < 4; ++q_i)
            q_mem[q_i] = ml_byte(q_base + float(q_i)
                       + (q_i < 3 ? float(q_i) * chromaShift : 0.0), q_dump) / 255.0;
        q_mem.rgb = fx_lin(q_mem.rgb);
    } else if (q_depth == 1) {
        for (int q_i = 0; q_i < 4; ++q_i) {
            float q_lo = ml_byte(q_base + float(q_i * 2)
                       + (q_i < 3 ? float(q_i) * chromaShift : 0.0), q_dump);
            float q_hi = ml_byte(q_base + float(q_i * 2 + 1)
                       + (q_i < 3 ? float(q_i) * chromaShift : 0.0), q_dump);
            q_mem[q_i] = (q_hi * 256.0 + q_lo) / 65535.0;
        }
        q_mem.rgb = fx_lin(pow(q_mem.rgb, vec3(0.72)));
    } else {
        for (int q_i = 0; q_i < 4; ++q_i) {
            vec4 q_bytes = vec4(
                ml_byte(q_base + float(q_i * 4), q_dump),
                ml_byte(q_base + float(q_i * 4 + 1), q_dump),
                ml_byte(q_base + float(q_i * 4 + 2), q_dump),
                ml_byte(q_base + float(q_i * 4 + 3), q_dump));
            q_mem[q_i] = ml_map_float(ml_float(q_bytes));
        }
    }
    // Byte order permutation.
    int q_bo = int(floor(byteOrder + 0.5));
    if (q_bo == 1) q_mem = q_mem.bgra;
    else if (q_bo == 2) q_mem = q_mem.gbar;
    else if (q_bo == 3) q_mem = q_mem.abgr;
    float q_memA = clamp(q_mem.a, 0.0, 1.0);
    q_mem.rgb = max(q_mem.rgb, vec3(0.0));
    if (invert > 0.5) q_mem.rgb = vec3(1.0) - clamp(q_mem.rgb, 0.0, 1.0);
    float q_bp = blackPoint * 0.01;
    float q_wp = max(whitePoint * 0.01, q_bp + 0.01);
    q_mem.rgb = clamp((q_mem.rgb - q_bp) / (q_wp - q_bp), 0.0, 4.0);
    q_mem.rgb = (q_mem.rgb - vec3(0.18)) * (contrast * 0.01) + vec3(0.18);
    q_mem.rgb = ob_sat(max(q_mem.rgb, vec3(0.0)), saturation * 0.01);
    if (abs(hueRotate) > 0.001) q_mem.rgb = ob_hue(q_mem.rgb, hueRotate);
    if (posterize > 1.5) {
        float q_lv = posterize - 1.0;
        q_mem.rgb = floor(clamp(q_mem.rgb, 0.0, 1.0) * q_lv + 0.5) / q_lv;
    }
    q_mem.rgb *= 1.0 - scanlineAmount * 0.01 * 0.55
               * step(0.5, mod(q_cell.y, 2.0));
    // Source interaction.
    vec2 q_srcUv = ob_edge_uv(uv, edgeMode);
    vec4 q_src = fx_straight(fx_src(q_srcUv));
    if (sourceBleed > 0.5) {
        vec4 q_blur = fx_straight(fx_blur_src(q_srcUv, 24.0, ob_taps(quality)));
        q_mem.rgb *= mix(vec3(1.0), q_blur.rgb * 2.2, sourceBleed * 0.01);
    }
    float q_mask = 1.0;
    int q_mm = int(floor(maskMode + 0.5));
    if (q_mm == 1) q_mask = clamp(fx_luma(q_src.rgb) * 1.6, 0.0, 1.0);
    else if (q_mm == 2) q_mask = q_src.a;
    else if (q_mm == 3) q_mask = 1.0 - clamp(fx_luma(q_src.rgb) * 1.6, 0.0, 1.0);
    vec3 q_blended = fx_blend(q_src.rgb, q_mem.rgb, ob_blend_mode(blendMode));
    float q_mixAmt = amount * 0.01 * q_mask;
    vec3 q_col = mix(q_src.rgb, q_blended, q_mixAmt);
    int q_am = int(floor(alphaMode + 0.5));
    float q_alpha = q_am == 0 ? q_memA : (q_am == 2 ? q_src.a
                  : (q_am == 3 ? 1.0 - q_memA : 1.0));
    if (alphaThreshold > 0.5)
        q_alpha = step(alphaThreshold * 0.01, q_alpha);
    q_alpha = mix(q_src.a, q_alpha, max(q_mixAmt, blendMode > 0.5 ? q_mixAmt : 0.0));
    if (blendMode < 0.5 && amount > 99.5 && maskMode < 0.5) q_alpha = q_alpha;
    int q_vm = int(floor(viewMode + 0.5));
    if (q_vm == 1) return fx_out(vec4(q_mem.rgb, 1.0));
    if (q_vm == 2) {
        float q_b0 = ml_byte(q_base, q_dump) / 255.0;
        return fx_out(vec4(vec3(q_b0), 1.0));
    }
    if (q_vm == 3) return fx_out(vec4(vec3(q_alpha), 1.0));
    return fx_out(vec4(max(q_col, vec3(0.0)), clamp(q_alpha, 0.0, 1.0)));
}
"""

MEMLEAK_PRESETS = [
    preset("Default"),
    preset("Zesty Static", size=512, redumpRate=6, structureAmount=45,
           textRunAmount=20, pointerAmount=20, saturation=140),
    preset("Cloudy 16 bpc", bitDepth=1, size=256, redumpRate=0.5,
           saturation=90, contrast=95),
    preset("Tripping 32 bpc", bitDepth=2, size=192, floatMode=0,
           hdrGain=160, redumpRate=0.7),
    preset("Tripping HDR Spikes", bitDepth=2, size=128, floatMode=1,
           hdrGain=320, saturation=150),
    preset("Text Dump", textRunAmount=95, pointerAmount=5, zeroPageAmount=5,
           structureAmount=95, size=384, redumpRate=0),
    preset("Pointer Table", pointerAmount=95, textRunAmount=5,
           zeroPageAmount=10, structureAmount=95, size=288, redumpRate=0),
    preset("Zero Page Holes", zeroPageAmount=80, alphaMode=0, size=256,
           redumpRate=0.4),
    preset("Debug Fill CD", alignmentAmount=100, fillByte=0, size=320,
           heapBlockKB=1),
    preset("Chunky Blocks", size=96, pixelScale=160, heapBlockKB=8,
           redumpRate=0.3),
    preset("Fine Grain Memory", size=900, pixelScale=70, scanlineAmount=25,
           redumpRate=3),
    preset("Memory Over Footage", blendMode=2, amount=72, maskMode=1,
           sourceBleed=45, size=384),
    preset("Misaligned Stream", shiftBytes=3, chromaShift=2, byteOrder=1,
           strideSkew=6, tearAmount=45),
    preset("Frozen Dump", redumpRate=0, scrollSpeed=0, size=320, seed=42,
           structureAmount=85),
]

# ----------------------------------------------------------- TheSauceCode
# Own 5x7 bitmap font. Rows top->bottom, '#' = ink.
_GLYPHS = {
    " ": ["     "]*7,
    ".": ["     ","     ","     ","     ","     "," ##  "," ##  "],
    ",": ["     ","     ","     ","     "," ##  "," ##  ","#    "],
    ":": ["     "," ##  "," ##  ","     "," ##  "," ##  ","     "],
    ";": ["     "," ##  "," ##  ","     "," ##  "," ##  ","#    "],
    "-": ["     ","     ","     ","#####","     ","     ","     "],
    "=": ["     ","     ","#####","     ","#####","     ","     "],
    "+": ["     ","  #  ","  #  ","#####","  #  ","  #  ","     "],
    "*": ["     ","# # #"," ### ","#####"," ### ","# # #","     "],
    "x": ["     ","#   #"," # # ","  #  "," # # ","#   #","     "],
    "#": [" # # "," # # ","#####"," # # ","#####"," # # "," # # "],
    "%": ["##  #","## # ","   # ","  #  "," #   ","# ## ","#  ##"],
    "&": [" ##  ","#  # ","# #  "," #   ","# # #","#  # "," ## #"],
    "@": [" ### ","#   #","# ###","# # #","# ###","#    "," ### "],
    "8": [" ### ","#   #","#   #"," ### ","#   #","#   #"," ### "],
    "B": ["#### ","#   #","#   #","#### ","#   #","#   #","#### "],
    "full": ["#####"]*7,
    "i": ["  #  ","     "," ##  ","  #  ","  #  ","  #  "," ### "],
    "l": ["##   "," #   "," #   "," #   "," #   "," #   ","###  "],
    "t": ["  #  ","  #  ","#####","  #  ","  #  ","  #  ","   ##"],
    "f": ["  ## "," #   ","#####"," #   "," #   "," #   "," #   "],
    "r": ["     ","     ","# ## ","##  #","#    ","#    ","#    "],
    "n": ["     ","     ","#### ","#   #","#   #","#   #","#   #"],
    "u": ["     ","     ","#   #","#   #","#   #","#  ##"," ## #"],
    "o": ["     ","     "," ### ","#   #","#   #","#   #"," ### "],
    "a": ["     ","     "," ####","    #","#####","#   #"," ####"],
    "e": ["     ","     "," ### ","#   #","#####","#    "," ### "],
    "s": ["     ","     "," ####","#    "," ### ","    #","#### "],
    "c": ["     ","     "," ### ","#    ","#    ","#    "," ### "],
    "m": ["     ","     ","## # ","# # #","# # #","# # #","# # #"],
    "w": ["     ","     ","#   #","#   #","# # #","# # #"," # # "],
    "M": ["#   #","## ##","# # #","# # #","#   #","#   #","#   #"],
    "W": ["#   #","#   #","#   #","# # #","# # #","## ##","#   #"],
    "0": [" ### ","#  ##","# # #","##  #","#   #","#   #"," ### "],
    "1": ["  #  "," ##  ","# #  ","  #  ","  #  ","  #  ","#####"],
    "/": ["    #","   # ","   # ","  #  "," #   "," #   ","#    "],
    "\\": ["#    "," #   "," #   ","  #  ","   # ","   # ","    #"],
    "|": ["  #  ","  #  ","  #  ","  #  ","  #  ","  #  ","  #  "],
    "(": ["   ##","  #  "," #   "," #   "," #   ","  #  ","   ##"],
    ")": ["##   ","  #  ","   # ","   # ","   # ","  #  ","##   "],
    "<": ["   # ","  #  "," #   ","#    "," #   ","  #  ","   # "],
    ">": [" #   ","  #  ","   # ","    #","   # ","  #  "," #   "],
    "^": ["  #  "," # # ","#   #","     ","     ","     ","     "],
    "~": ["     ","     "," ## #","#  ##","     ","     ","     "],
    "?": [" ### ","#   #","    #","   # ","  #  ","     ","  #  "],
    "!": ["  #  ","  #  ","  #  ","  #  ","  #  ","     ","  #  "],
    "$": ["  #  "," ####","# #  "," ### ","  # #","#### ","  #  "],
    "R": ["#### ","#   #","#   #","#### ","# #  ","#  # ","#   #"],
    "S": [" ####","#    ","#    "," ### ","    #","    #","#### "],
    "G": [" ### ","#   #","#    ","#  ##","#   #","#   #"," ### "],
    "Q": [" ### ","#   #","#   #","#   #","# # #","#  # "," ## #"],
    "O": [" ### ","#   #","#   #","#   #","#   #","#   #"," ### "],
    "D": ["###  ","#  # ","#   #","#   #","#   #","#  # ","###  "],
    "H": ["#   #","#   #","#   #","#####","#   #","#   #","#   #"],
    "N": ["#   #","##  #","# # #","#  ##","#   #","#   #","#   #"],
    "Z": ["#####","    #","   # ","  #  "," #   ","#    ","#####"],
    "A": [" ### ","#   #","#   #","#####","#   #","#   #","#   #"],
    "E": ["#####","#    ","#    ","#### ","#    ","#    ","#####"],
    "K": ["#   #","#  # ","# #  ","##   ","# #  ","#  # ","#   #"],
    "Y": ["#   #","#   #"," # # ","  #  ","  #  ","  #  ","  #  "],
    "V": ["#   #","#   #","#   #","#   #","#   #"," # # ","  #  "],
    "J": ["  ###","    #","    #","    #","    #","#   #"," ### "],
    "L": ["#    ","#    ","#    ","#    ","#    ","#    ","#####"],
    "P": ["#### ","#   #","#   #","#### ","#    ","#    ","#    "],
    "U": ["#   #","#   #","#   #","#   #","#   #","#   #"," ### "],
    "T": ["#####","  #  ","  #  ","  #  ","  #  ","  #  ","  #  "],
    "F": ["#####","#    ","#    ","#### ","#    ","#    ","#    "],
    "C": [" ### ","#   #","#    ","#    ","#    ","#   #"," ### "],
    "I": ["#####","  #  ","  #  ","  #  ","  #  ","  #  ","#####"],
    # Matrix / katakana-like stroke glyphs (own inventions).
    "k0": ["#####","  #  "," # # ","#   #","     ","  #  "," #   "],
    "k1": ["#    ","# ## ","#    ","#####","  #  "," # # ","#   #"],
    "k2": ["  #  ","#####","  #  "," # # ","#   #","     ","#####"],
    "k3": ["##   ","  #  ","#####"," #   ","#  # ","   # ","  #  "],
    "k4": ["#   #"," # # ","  #  ","#####","  #  "," #   ","#    "],
    "k5": ["#####","#    ","#### ","    #","  ## "," #   ","#    "],
    "k6": ["  #  "," # # ","#   #","#####","#   #","     ","  #  "],
    "k7": ["# ## ","#    ","#####","  #  "," # # ","#   #","     "],
    "k8": [" ### ","#    ","#### ","#   #","#   #"," ### ","  #  "],
    "k9": ["#    ","## # ","# #  ","#####","  #  ","  #  "," #   "],
}
_GLYPH_ORDER = list(_GLYPHS.keys())
_GIDX = {g: i for i, g in enumerate(_GLYPH_ORDER)}
# 8 character sets x 16 density steps (sparse -> dense).
_SETS = [
    [" ", ".", ",", ":", ";", "-", "=", "+", "*", "x", "#", "%", "&", "@", "8", "full"],
    [" ", "i", "l", "t", "f", "r", "n", "u", "o", "a", "e", "s", "c", "m", "W", "@"],
    [" ", ".", "0", "0", "0", "1", "0", "1", "1", "0", "1", "1", "8", "8", "B", "full"],
    [" ", ".", ":", "+", "*", "#", "%", "@", "8", "B", "full", "full", "full", "full", "full", "full"],
    [" ", ".", ":", ";", "+", "*", "x", "#", "%", "&", "$", "@", "8", "B", "R", "full"],
    [" ", "k0", "k1", "k2", "k3", "k4", "k5", "k6", "k7", "k8", "k9", "k0", "k3", "k6", "k9", "full"],
    [" ", ".", ":", ";", "+", "*", "#", "%", "&", "@", "8", "B", "full", "full", "full", "full"],
    [" ", " ", ".", ".", ":", ":", "-", "-", "+", "+", "#", "#", "@", "@", "full", "full"],
]


def _glyph_glsl():
    bits = []
    for g in _GLYPH_ORDER:
        for row in _GLYPHS[g]:
            v = 0
            for j, ch in enumerate(row):
                if ch == "#":
                    v |= 1 << (4 - j)
            bits.append(str(v))
    sets = [str(_GIDX[g]) for s in _SETS for g in s]
    return (
        f"const int sc_glyph_rows[{len(bits)}] = int[{len(bits)}]({','.join(bits)});\n"
        f"const int sc_sets[{len(sets)}] = int[{len(sets)}]({','.join(sets)});\n"
    )


SAUCE_PARAMS = [
    E("charSet", "Character Set",
      ["Density Ramp", "Letters", "Binary", "Shade Blocks", "Symbols",
       "Matrix Strokes", "Braille Dots", "Minimal"], 0),
    F("cellSize", "Cell Size (px)", 14, 6, 64),
    F("cellAspect", "Cell Aspect W/H (%)", 60, 30, 120),
    F("amount", "Amount (%)", 100, 0, 100),
    F("densityGamma", "Density Gamma", 1.05, 0.3, 3),
    F("inputContrast", "Input Contrast (%)", 108, 0, 300),
    F("inputBrightness", "Input Brightness (%)", 102, 0, 300),
    F("cutoff", "Blank Cutoff (%)", 4, 0, 90),
    B("invert", "Invert Density", False),
    E("fillMode", "Character Fill",
      ["Source Colour", "Mono Colour", "Gradient", "Duotone",
       "Rainbow Cycle"], 0),
    C("fillColor", "Fill Colour", "#33FF66"),
    C("fillColor2", "Fill Colour 2", "#FF33AA"),
    A("gradientAngle", "Gradient Angle"),
    F("colorSaturation", "Fill Saturation (%)", 118, 0, 300),
    F("strokeAmount", "Stroke Amount (%)", 30, 0, 100),
    C("strokeColor", "Stroke Colour", "#000000"),
    F("strokeWidth", "Stroke Width (px)", 1.2, 0, 6),
    E("backgroundMode", "Background",
      ["Transparent (Alpha)", "Solid Colour", "Source Darkened",
       "Source Blurred"], 1),
    C("backgroundColor", "Background Colour", "#050505"),
    F("backgroundOpacity", "Background Opacity (%)", 100, 0, 100),
    F("glyphScale", "Glyph Scale (%)", 94, 40, 160),
    F("glyphWeight", "Glyph Weight (%)", 104, 40, 220),
    A("glyphRotation", "Glyph Rotation"),
    F("evolution", "Evolution (%)", 0, 0, 100),
    F("evolutionAmount", "Evolution Amount (%)", 28, 0, 100),
    F("evolutionSpeed", "Evolution Speed (Hz)", 0.12, 0, 4),
    E("animMode", "Procedural Animation",
      ["None", "Pulse", "Wave", "Rain", "Flicker", "Leap"], 1),
    F("animAmount", "Animation Amount (%)", 42, 0, 100),
    F("animSpeed", "Animation Speed (Hz)", 0.9, 0, 8),
    A("animDirection", "Animation Direction"),
    F("charRandomness", "Character Randomness (%)", 12, 0, 100),
    I("seed", "Seed", 3, 0, 9999),
    F("edgeBoost", "Edge Density Boost (%)", 35, 0, 200),
    F("ditherAmount", "Density Dither (%)", 35, 0, 100),
    F("spacingX", "Horizontal Spacing (%)", 100, 60, 180),
    F("spacingY", "Vertical Spacing / Leading (%)", 100, 60, 180),
    P("offset", "Grid Offset", [0.5, 0.5]),
    F("alphaThreshold", "Source Alpha Threshold (%)", 2, 0, 95),
    F("scanlineAmount", "Terminal Scanlines (%)", 8, 0, 100),
    E("viewMode", "View",
      ["Result", "Glyphs Only", "Density Map", "Cell Grid"], 0),
    E("edgeMode", "Edge Mode", EDGE_OPTS, 1),
    E("quality", "Quality", QUALITY_OPTS, 1),
]

SAUCE_GLSL = _glyph_glsl() + r"""
float sc_bit(int q_g, int q_x, int q_y) {
    if (q_x < 0 || q_x > 4 || q_y < 0 || q_y > 6) return 0.0;
    int q_row = sc_glyph_rows[q_g * 7 + q_y];
    return float((q_row >> (4 - q_x)) & 1);
}
float sc_glyph_sample(int q_g, vec2 q_p) {
    // Bilinear over bitmap texels for smooth glyph edges.
    vec2 q_c = q_p - vec2(0.5);
    vec2 q_i = floor(q_c);
    vec2 q_f = q_c - q_i;
    int q_x = int(q_i.x); int q_y = int(q_i.y);
    float q_a = mix(sc_bit(q_g, q_x, q_y), sc_bit(q_g, q_x + 1, q_y), q_f.x);
    float q_b = mix(sc_bit(q_g, q_x, q_y + 1), sc_bit(q_g, q_x + 1, q_y + 1), q_f.x);
    return mix(q_a, q_b, q_f.y);
}
float sc_mask(int q_g, vec2 q_p, float q_weight, float q_dilate) {
    float q_v = sc_glyph_sample(q_g, q_p);
    float q_r = q_dilate;
    if (q_r > 0.03) {
        q_v = max(q_v, sc_glyph_sample(q_g, q_p + vec2(q_r, 0.0)));
        q_v = max(q_v, sc_glyph_sample(q_g, q_p - vec2(q_r, 0.0)));
        q_v = max(q_v, sc_glyph_sample(q_g, q_p + vec2(0.0, q_r)));
        q_v = max(q_v, sc_glyph_sample(q_g, q_p - vec2(0.0, q_r)));
    }
    float q_th = clamp(0.62 - (q_weight - 1.0) * 0.55, 0.08, 0.92);
    return smoothstep(q_th - 0.16, q_th + 0.16, q_v);
}
vec4 sc_cell_color(vec2 q_centerUv, vec2 q_cellUvSize, int q_grid) {
    vec4 q_sum = vec4(0.0);
    for (int q_y = 0; q_y < 5; ++q_y) {
        if (q_y >= q_grid) break;
        for (int q_x = 0; q_x < 5; ++q_x) {
            if (q_x >= q_grid) break;
            vec2 q_o = (vec2(float(q_x), float(q_y)) + 0.5) / float(q_grid) - 0.5;
            q_sum += fx_src(ob_edge_uv(q_centerUv + q_o * q_cellUvSize * 0.8,
                                       edgeMode));
        }
    }
    return q_sum / float(q_grid * q_grid);
}
vec4 aurea_main(vec2 uv) {
    vec2 q_px = fx_px(uv);
    vec2 q_region = max(aurea.region.zw, vec2(1.0));
    float q_evoPhase = evolution * 0.01
        + sin(aurea.time.x * evolutionSpeed * 6.2831853) * 0.5 + 0.5;
    float q_evo = (q_evoPhase - 0.5) * evolutionAmount * 0.01;
    float q_cellH = max(cellSize * (1.0 + q_evo * 0.45), 3.0);
    float q_cellW = max(q_cellH * cellAspect * 0.01, 2.0);
    vec2 q_pitch = vec2(q_cellW * spacingX * 0.01, q_cellH * spacingY * 0.01);
    vec2 q_off = (offset - vec2(0.5)) * q_pitch;
    vec2 q_gridPos = (q_px - q_off) / q_pitch;
    vec2 q_cell = floor(q_gridPos);
    vec2 q_local = q_gridPos - q_cell;
    vec2 q_centerPx = (q_cell + 0.5) * q_pitch + q_off;
    vec2 q_centerUv = q_centerPx / q_region;
    int q_taps = ob_taps(quality);
    int q_grid = q_taps <= 16 ? 2 : (q_taps <= 32 ? 3 : (q_taps <= 48 ? 4 : 5));
    vec4 q_avg = fx_straight(sc_cell_color(q_centerUv, q_pitch / q_region, q_grid));
    float q_lum = pow(clamp(fx_luma(q_avg.rgb) * inputBrightness * 0.01, 0.0, 1.5),
                      1.0 / max(densityGamma, 0.05));
    q_lum = clamp((q_lum - 0.5) * (inputContrast * 0.01) + 0.5, 0.0, 1.0);
    // Edge boost: denser glyphs where neighbours differ.
    if (edgeBoost > 0.5) {
        vec2 q_du = vec2(q_pitch.x, 0.0) / q_region;
        vec2 q_dv = vec2(0.0, q_pitch.y) / q_region;
        float q_ex = abs(fx_luma(fx_straight(fx_src(q_centerUv + q_du)).rgb)
                       - fx_luma(fx_straight(fx_src(q_centerUv - q_du)).rgb));
        float q_ey = abs(fx_luma(fx_straight(fx_src(q_centerUv + q_dv)).rgb)
                       - fx_luma(fx_straight(fx_src(q_centerUv - q_dv)).rgb));
        q_lum = clamp(q_lum + (q_ex + q_ey) * edgeBoost * 0.01 * 0.6, 0.0, 1.0);
    }
    float q_density = invert > 0.5 ? 1.0 - q_lum : q_lum;
    q_density = clamp(q_density + q_evo * 0.35, 0.0, 1.0);
    if (ditherAmount > 0.5)
        q_density = clamp(q_density + (ob_bayer4(q_cell) - 0.5)
                        * ditherAmount * 0.01 * 0.14, 0.0, 1.0);
    float q_cellHash = fx_hash(q_cell + vec2(seed * 1.7, seed));
    if (charRandomness > 0.5)
        q_density = clamp(q_density + (q_cellHash - 0.5)
                        * charRandomness * 0.01 * 0.35, 0.0, 1.0);
    float q_present = step(cutoff * 0.01, q_density)
                    * step(alphaThreshold * 0.01, q_avg.a + 0.001);
    int q_set = int(floor(charSet + 0.5));
    int q_step = int(clamp(floor(q_density * 15.999), 0.0, 15.0));
    int q_glyph = sc_sets[q_set * 16 + q_step];
    if (q_set == 5 && q_density > cutoff * 0.01)
        q_glyph = sc_sets[5 * 16 + 1 + int(q_cellHash * 9.99)];
    // Per-character procedural animation.
    float q_anim = animAmount * 0.01;
    float q_t = aurea.time.x * animSpeed;
    vec2 q_dir = fx_dir(animDirection);
    float q_wavePh = dot(q_cell, q_dir * vec2(0.35, 0.55));
    float q_scaleMul = 1.0;
    vec2 q_shift = vec2(0.0);
    float q_bright = 1.0;
    int q_am = int(floor(animMode + 0.5));
    if (q_am == 1) q_scaleMul = 1.0 + sin(q_t * 6.2831853 - q_wavePh) * 0.28 * q_anim;
    else if (q_am == 2) q_shift.y = sin(q_t * 6.2831853 - q_wavePh * 1.6) * 0.22 * q_anim;
    else if (q_am == 3) {
        float q_rain = fract(q_cell.y * 0.07 - q_t * 0.45
                           + fx_hash(vec2(q_cell.x, seed)) * 2.0);
        q_bright = 0.35 + 1.5 * pow(1.0 - q_rain, 3.0) * q_anim + (1.0 - q_anim);
    } else if (q_am == 4) {
        float q_fl = fx_hash(q_cell + vec2(floor(q_t * 8.0), seed));
        q_bright = mix(1.0, 0.25 + q_fl * 1.5, q_anim);
        if (q_fl < q_anim * 0.18) q_present = 0.0;
    } else if (q_am == 5) {
        float q_leap = abs(sin(q_t * 3.14159265 - q_wavePh * 0.8));
        q_shift.y = -q_leap * 0.55 * q_anim;
        q_scaleMul = 1.0 + q_leap * 0.18 * q_anim;
    }
    if (charRandomness > 0.5)
        q_shift += (fx_hash2(q_cell + vec2(seed, 4.0)) - 0.5)
                 * charRandomness * 0.01 * 0.18;
    // Glyph-space coordinates (5x7).
    vec2 q_lp = (q_local - 0.5 - q_shift) / max(glyphScale * 0.01 * q_scaleMul, 0.05);
    if (abs(glyphRotation) > 0.001) q_lp = fx_rot(q_lp, glyphRotation);
    vec2 q_gp = (q_lp + 0.5) * vec2(5.0, 7.0);
    float q_weight = glyphWeight * 0.01;
    float q_fillMask = 0.0;
    float q_strokeMask = 0.0;
    if (q_set == 3) {
        // Shade blocks: Bayer threshold inside the cell.
        vec2 q_sub = floor(q_local * vec2(4.0, 6.0));
        q_fillMask = step(ob_bayer4(q_sub + q_cell * 0.0), q_density)
                   * step(abs(q_lp.x), 0.5) * step(abs(q_lp.y), 0.5);
        q_strokeMask = q_fillMask;
    } else if (q_set == 6) {
        // Braille dots: 2x4 dot grid, dots appear in density order.
        vec2 q_dotPos = (q_local - 0.5) * vec2(2.4, 4.4) + vec2(1.2, 2.2);
        vec2 q_dotCell = floor(q_dotPos);
        float q_order = ob_bayer4(q_dotCell * vec2(2.0, 1.0));
        float q_d = length(fract(q_dotPos) - 0.5);
        q_fillMask = smoothstep(0.34, 0.26, q_d) * step(q_order, q_density * 1.15);
        q_strokeMask = smoothstep(0.44, 0.36, q_d) * step(q_order, q_density * 1.15);
    } else {
        q_fillMask = sc_mask(q_glyph, q_gp, q_weight, 0.0);
        if (strokeAmount > 0.5 && strokeWidth > 0.05)
            q_strokeMask = sc_mask(q_glyph, q_gp, q_weight,
                                   strokeWidth / max(q_cellH, 1.0) * 7.0);
    }
    q_fillMask *= q_present;
    q_strokeMask *= q_present;
    // Fill colour.
    vec3 q_fill = q_avg.rgb;
    int q_fm = int(floor(fillMode + 0.5));
    if (q_fm == 1) q_fill = fillColor.rgb;
    else if (q_fm == 2) {
        float q_gt = clamp(dot(uv - 0.5, fx_dir(gradientAngle)) + 0.5, 0.0, 1.0);
        q_fill = mix(fillColor.rgb, fillColor2.rgb, q_gt);
    } else if (q_fm == 3)
        q_fill = mix(fillColor.rgb, fillColor2.rgb, clamp(q_lum * 1.4, 0.0, 1.0));
    else if (q_fm == 4) {
        float q_hue = fract(q_cellHash * 0.25 + q_lum * 0.75
                          + aurea.time.x * 0.05);
        q_fill = fx_hsv2rgb(vec3(q_hue, 0.85, 0.35 + q_lum * 0.85));
    }
    q_fill = ob_sat(max(q_fill, vec3(0.0)), colorSaturation * 0.01) * q_bright;
    // Background.
    vec4 q_src = fx_straight(fx_src(ob_edge_uv(uv, edgeMode)));
    vec4 q_bg = vec4(0.0);
    int q_bm = int(floor(backgroundMode + 0.5));
    if (q_bm == 1) q_bg = vec4(backgroundColor.rgb, backgroundOpacity * 0.01);
    else if (q_bm == 2) q_bg = vec4(q_src.rgb * 0.22, backgroundOpacity * 0.01);
    else if (q_bm == 3) {
        vec4 q_blur = fx_straight(fx_blur_src(uv, q_cellH * 1.6, ob_taps(quality)));
        q_bg = vec4(q_blur.rgb * 0.55, backgroundOpacity * 0.01);
    }
    vec3 q_col = q_bg.rgb;
    float q_alpha = q_bg.a;
    float q_strokeA = clamp(q_strokeMask, 0.0, 1.0) * strokeAmount * 0.01;
    q_col = mix(q_col, strokeColor.rgb, q_strokeA);
    q_alpha = max(q_alpha, q_strokeA);
    q_col = mix(q_col, q_fill, clamp(q_fillMask, 0.0, 1.0));
    q_alpha = max(q_alpha, clamp(q_fillMask, 0.0, 1.0));
    q_col *= 1.0 - scanlineAmount * 0.01 * 0.5 * step(0.5, mod(q_px.y, 3.0));
    float q_amt = amount * 0.01;
    q_col = mix(q_src.rgb, q_col, q_amt);
    q_alpha = mix(q_src.a, q_alpha, q_amt);
    int q_vm = int(floor(viewMode + 0.5));
    if (q_vm == 1) return fx_out(vec4(q_fill, clamp(q_fillMask, 0.0, 1.0)));
    if (q_vm == 2) return fx_out(vec4(vec3(q_density), 1.0));
    if (q_vm == 3) {
        float q_line = step(q_local.x, 0.06) + step(q_local.y, 0.06);
        return fx_out(vec4(mix(q_col, vec3(0.0, 1.0, 0.4),
                               clamp(q_line, 0.0, 1.0)), 1.0));
    }
    return fx_out(vec4(max(q_col, vec3(0.0)), clamp(q_alpha, 0.0, 1.0)));
}
"""

SAUCE_PRESETS = [
    preset("Default"),
    preset("Terminal Green", charSet=0, fillMode=1, fillColor="#33FF66",
           backgroundColor="#000000", cellSize=13, scanlineAmount=35,
           animMode=3, animAmount=55),
    preset("Matrix Rain", charSet=5, fillMode=1, fillColor="#39FF6A",
           backgroundColor="#000500", cellSize=15, animMode=3,
           animAmount=90, animSpeed=1.6, cutoff=10),
    preset("Alpha Export", backgroundMode=0, cellSize=12, animMode=0,
           strokeAmount=0),
    preset("Binary Data", charSet=2, fillMode=3, fillColor="#0A2A6B",
           fillColor2="#7FD4FF", cellSize=13, animMode=4, animAmount=50),
    preset("Braille Portrait", charSet=6, cellSize=16, fillMode=0,
           backgroundColor="#101010", animMode=1, animAmount=30),
    preset("Shade Blocks", charSet=3, cellSize=12, ditherAmount=70,
           animMode=0),
    preset("Big Poster Type", charSet=1, cellSize=34, glyphWeight=135,
           strokeAmount=55, strokeWidth=2.4, animMode=5, animAmount=60),
    preset("Fine Detail", charSet=0, cellSize=8, edgeBoost=55,
           densityGamma=0.9, animMode=0),
    preset("Duotone Print", fillMode=3, fillColor="#1B1035",
           fillColor2="#FFD23F", backgroundColor="#F2EAD8", invert=True,
           cellSize=14),
    preset("Rainbow Sauce", fillMode=4, cellSize=14, animMode=2,
           animAmount=65, evolutionAmount=55),
    preset("Evolution Morph", evolutionAmount=85, evolutionSpeed=0.3,
           cellSize=15, animMode=1),
    preset("Leaping Characters", animMode=5, animAmount=85, animSpeed=1.3,
           charRandomness=35, cellSize=16),
    preset("Mono Outline", fillMode=1, fillColor="#FFFFFF",
           strokeAmount=90, strokeColor="#FF2E88", strokeWidth=2.0,
           backgroundColor="#0A0A12", cellSize=15),
]

# -------------------------------------------------------------- PixDither
# Own-typed standard palette values (sRGB hex).
_PALETTES = [
    # Commodore 64
    [0x000000,0xFFFFFF,0x813338,0x75CEC8,0x8E3C97,0x56AC4D,0x2E2C9B,0xEDF171,
     0x8E5029,0x553800,0xC46C71,0x4A4A4A,0x7B7B7B,0xA9FF9F,0x706DEB,0xB2B2B2],
    # PICO-8
    [0x000000,0x1D2B53,0x7E2553,0x008751,0xAB5236,0x5F574F,0xC2C3C7,0xFFF1E8,
     0xFF004D,0xFFA300,0xFFEC27,0x00E436,0x29ADFF,0x83769C,0xFF77A8,0xFFCCAA],
    # Game Boy
    [0x0F380F,0x306230,0x8BAC0F,0x9BBC0F],
    # CGA
    [0x000000,0x0000AA,0x00AA00,0x00AAAA,0xAA0000,0xAA00AA,0xAA5500,0xAAAAAA,
     0x555555,0x5555FF,0x55FF55,0x55FFFF,0xFF5555,0xFF55FF,0xFFFF55,0xFFFFFF],
    # NES (32 common entries)
    [0x000000,0xFCFCFC,0xF8F8F8,0xBCBCBC,0x7C7C7C,0xA4E4FC,0x3CBCFC,0x0078F8,
     0x0000FC,0xB8B8F8,0x6888FC,0x0058F8,0x0000BC,0xD8B8F8,0x9878F8,0x5838FC,
     0x4428BC,0xF8B8F8,0xF878F8,0xD800CC,0x940084,0xF8A4C0,0xF85898,0xE40058,
     0xA80020,0xF0D0B0,0xF87858,0xF83800,0xA81000,0xFCE0A8,0xFCA044,0xE45C10],
    # ZX Spectrum
    [0x000000,0x0000D7,0xD70000,0xD700D7,0x00D700,0x00D7D7,0xD7D700,0xD7D7D7,
     0x0000FF,0xFF0000,0xFF00FF,0x00FF00,0x00FFFF,0xFFFF00,0xFFFFFF],
    # MSX
    [0x000000,0x000000,0x3EB849,0x74D07D,0x5955E0,0x8076F1,0xB95E51,0x65DBEF,
     0xDB6559,0xFF897D,0xCCC35E,0xDED087,0x3AA241,0xB766B5,0xCCCCCC,0xFFFFFF],
    # Apple II
    [0x000000,0x9D0977,0x2A2A9E,0xC847E4,0x006940,0x808080,0x2F95E5,0xBFB3FF,
     0x7A4D00,0xE46501,0x808080,0xFFA0D0,0x2FBC1A,0xBFD35A,0x6FE8C0,0xFFFFFF],
    # VIC-20
    [0x000000,0xFFFFFF,0x78292E,0x87D6DD,0xAA5FB6,0x55A049,0x40318D,0xBFCE72,
     0xAA7449,0xEAB489,0xB86962,0xC7FFFF,0xEA9FF6,0x94E089,0x8071CC,0xFFFFB2],
]


def _palette_glsl():
    flat, starts, counts = [], [], []
    for pal in _PALETTES:
        starts.append(len(flat))
        counts.append(len(pal))
        flat.extend(pal)
    return (
        f"const int pd_pal[{len(flat)}] = int[{len(flat)}]({','.join(str(v) for v in flat)});\n"
        f"const int pd_pal_start[{len(starts)}] = int[{len(starts)}]({','.join(map(str, starts))});\n"
        f"const int pd_pal_count[{len(counts)}] = int[{len(counts)}]({','.join(map(str, counts))});\n"
    )


PIX_PARAMS = [
    E("palette", "Palette",
      ["Commodore 64", "PICO-8", "Game Boy", "CGA", "NES", "ZX Spectrum",
       "MSX", "Apple II", "VIC-20", "1-bit Gray", "2-bit Gray",
       "4-bit Gray", "3-bit RGB", "6-bit RGB", "Amstrad CPC (27)",
       "Web Safe", "Custom"], 0),
    E("method", "Dithering Method",
      ["Threshold", "Floyd-Steinberg", "False Floyd-Steinberg",
       "Filter Lite", "Atkinson", "Jarvis-Judice-Ninke", "Stucki",
       "Burkes", "Sierra", "Bayer 2x2", "Bayer 4x4", "Bayer 8x8",
       "Bayer 16x16", "Cluster Dot 4x4", "Cluster Dot 8x8",
       "Horizontal Lines", "Vertical Lines", "Diagonal",
       "Blue Noise", "Halftone"], 10),
    F("pixelSize", "Pixel Size (px)", 3, 1, 16),
    F("ditherAmount", "Dither Amount (%)", 100, 0, 200),
    F("amount", "Amount (%)", 100, 0, 100),
    F("errorStrength", "Error Diffusion Strength (%)", 90, 0, 200),
    B("serpentine", "Serpentine Scan", True),
    F("thresholdLevel", "Threshold Level (%)", 50, 0, 100),
    E("colorDistance", "Colour Distance",
      ["Oklab (perceptual)", "Weighted sRGB", "Redmean", "Luma Only"], 0),
    F("hueLock", "Hue Lock (%)", 25, 0, 100),
    F("preBrightness", "Pre Brightness (%)", 100, 0, 300),
    F("preContrast", "Pre Contrast (%)", 104, 0, 300),
    F("preSaturation", "Pre Saturation (%)", 106, 0, 300),
    A("preHue", "Pre Hue Shift"),
    F("preGamma", "Pre Gamma", 1.0, 0.3, 3),
    F("preBlur", "Pre Blur (px)", 0, 0, 24),
    I("paletteShift", "Palette Shift", 0, -32, 32),
    F("cycleSpeed", "Palette Cycle Speed (Hz)", 0, 0, 12),
    I("customCount", "Custom Palette Colours", 8, 2, 8),
    C("customColor1", "Custom Colour 1", "#0D0221"),
    C("customColor2", "Custom Colour 2", "#261447"),
    C("customColor3", "Custom Colour 3", "#451E3E"),
    C("customColor4", "Custom Colour 4", "#851E3E"),
    C("customColor5", "Custom Colour 5", "#FF3860"),
    C("customColor6", "Custom Colour 6", "#FF9A3D"),
    C("customColor7", "Custom Colour 7", "#FFD23F"),
    C("customColor8", "Custom Colour 8", "#F9F4E8"),
    F("pixelAspect", "Pixel Aspect W/H (%)", 100, 40, 250),
    P("offset", "Pattern Offset", [0.5, 0.5]),
    F("ditherScale", "Dither Pattern Scale (%)", 100, 25, 400),
    F("scanlineAmount", "Scanlines (%)", 14, 0, 100),
    E("crtMask", "CRT Mask",
      ["None", "Aperture Grille", "Shadow Mask", "Slot Mask"], 1),
    F("crtMaskAmount", "CRT Mask Amount (%)", 22, 0, 100),
    B("invert", "Invert Before Quantize", False),
    E("alphaMode", "Alpha",
      ["Keep Source", "Threshold", "Dither Alpha"], 0),
    I("seed", "Seed", 1, 0, 9999),
    E("viewMode", "View",
      ["Result", "Threshold Map", "Quantize Error", "Palette Index"], 0),
    E("edgeMode", "Edge Mode", EDGE_OPTS, 1),
    E("quality", "Quality", QUALITY_OPTS, 1),
]

PIX_GLSL = _palette_glsl() + r"""
vec3 pd_unpack(int q_v) {
    return vec3(float((q_v >> 16) & 255), float((q_v >> 8) & 255),
                float(q_v & 255)) / 255.0;
}
vec3 pd_oklab(vec3 q_srgb) {
    vec3 q_lin = fx_lin(q_srgb);
    float q_l = 0.4122214708 * q_lin.r + 0.5363325363 * q_lin.g
              + 0.0514459929 * q_lin.b;
    float q_m = 0.2119034982 * q_lin.r + 0.6806995451 * q_lin.g
              + 0.1073969566 * q_lin.b;
    float q_s = 0.0883024619 * q_lin.r + 0.2817188376 * q_lin.g
              + 0.6299787005 * q_lin.b;
    vec3 q_c = pow(max(vec3(q_l, q_m, q_s), vec3(0.0)), vec3(1.0 / 3.0));
    return vec3(0.2104542553 * q_c.x + 0.7936177850 * q_c.y
              - 0.0040720468 * q_c.z,
                1.9779984951 * q_c.x - 2.4285922050 * q_c.y
              + 0.4505937099 * q_c.z,
                0.0259040371 * q_c.x + 0.7827717662 * q_c.y
              - 0.8086757660 * q_c.z);
}
float pd_dist(vec3 q_a, vec3 q_b) {
    int q_m = int(floor(colorDistance + 0.5));
    vec3 q_d = q_a - q_b;
    float q_base;
    if (q_m == 0) { vec3 q_e = pd_oklab(q_a) - pd_oklab(q_b);
                    q_base = dot(q_e, q_e) * 4.0; }
    else if (q_m == 1) q_base = dot(q_d * q_d, vec3(0.30, 0.59, 0.11));
    else if (q_m == 2) {
        float q_rm = (q_a.r + q_b.r) * 0.5;
        q_base = (2.0 + q_rm) * q_d.r * q_d.r + 4.0 * q_d.g * q_d.g
               + (3.0 - q_rm) * q_d.b * q_d.b;
        q_base *= 0.25;
    } else {
        float q_dl = dot(q_d, vec3(0.299, 0.587, 0.114));
        q_base = q_dl * q_dl * 3.0 + dot(q_d, q_d) * 0.05;
    }
    if (hueLock > 0.5) {
        vec3 q_ha = fx_rgb2hsv(max(q_a, vec3(0.0)));
        vec3 q_hb = fx_rgb2hsv(max(q_b, vec3(0.0)));
        float q_hd = abs(q_ha.x - q_hb.x);
        q_hd = min(q_hd, 1.0 - q_hd);
        q_base += q_hd * q_hd * q_ha.y * q_hb.y * hueLock * 0.01 * 0.8;
    }
    return q_base;
}
vec3 pd_custom(int q_i) {
    if (q_i == 0) return fx_srgb(customColor1.rgb);
    if (q_i == 1) return fx_srgb(customColor2.rgb);
    if (q_i == 2) return fx_srgb(customColor3.rgb);
    if (q_i == 3) return fx_srgb(customColor4.rgb);
    if (q_i == 4) return fx_srgb(customColor5.rgb);
    if (q_i == 5) return fx_srgb(customColor6.rgb);
    if (q_i == 6) return fx_srgb(customColor7.rgb);
    return fx_srgb(customColor8.rgb);
}
int pd_count() {
    int q_p = int(floor(palette + 0.5));
    if (q_p < 9) return pd_pal_count[q_p];
    if (q_p == 16) return int(clamp(customCount, 2.0, 8.0));
    return 0;
}
vec3 pd_entry(int q_i) {
    int q_p = int(floor(palette + 0.5));
    if (q_p < 9) return pd_unpack(pd_pal[pd_pal_start[q_p] + q_i]);
    return pd_custom(q_i);
}
vec3 pd_generated(vec3 q_c) {
    // Procedural palettes: gray / RGB level quantizers (sRGB space).
    int q_p = int(floor(palette + 0.5));
    vec3 q_v = clamp(q_c, 0.0, 1.0);
    if (q_p >= 9 && q_p <= 11) {
        float q_levels = q_p == 9 ? 1.0 : (q_p == 10 ? 3.0 : 15.0);
        float q_l = dot(q_v, vec3(0.299, 0.587, 0.114));
        if (q_p == 9) q_l = step(thresholdLevel * 0.01, q_l);
        else q_l = floor(q_l * q_levels + 0.5) / q_levels;
        return vec3(q_l);
    }
    float q_levels = q_p == 12 ? 1.0 : (q_p == 13 ? 3.0 : (q_p == 14 ? 2.0 : 5.0));
    return floor(q_v * q_levels + 0.5) / q_levels;
}
vec3 pd_quantize(vec3 q_c, out int q_idx) {
    int q_n = pd_count();
    q_idx = 0;
    if (q_n == 0) return pd_generated(q_c);
    float q_best = 1e9;
    vec3 q_out = vec3(0.0);
    for (int q_i = 0; q_i < 32; ++q_i) {
        if (q_i >= q_n) break;
        vec3 q_e = pd_entry(q_i);
        float q_d = pd_dist(q_c, q_e);
        if (q_d < q_best) { q_best = q_d; q_out = q_e; q_idx = q_i; }
    }
    return q_out;
}
float pd_bayer16(vec2 q_p) {
    return ob_bayer8(q_p * 0.5) * 0.25 + ob_bayer2(q_p);
}
float pd_threshold(vec2 q_cell, int q_method) {
    vec2 q_p = q_cell / max(ditherScale * 0.01, 0.05)
             + (offset - vec2(0.5)) * 16.0;
    if (q_method == 0) return thresholdLevel * 0.01;
    if (q_method == 9) return ob_bayer2(q_p);
    if (q_method == 10) return ob_bayer4(q_p);
    if (q_method == 11) return ob_bayer8(q_p);
    if (q_method == 12) return pd_bayer16(q_p);
    if (q_method == 13 || q_method == 14) {
        float q_n = q_method == 13 ? 4.0 : 8.0;
        vec2 q_f = fract(q_p / q_n) - 0.5;
        return clamp(length(q_f) * 1.9, 0.0, 1.0);
    }
    if (q_method == 15) return fract(q_p.y * 0.5) * 0.5
                             + step(0.5, fract(q_p.x * 0.5)) * 0.5;
    if (q_method == 16) return fract(q_p.x * 0.5) * 0.5
                             + step(0.5, fract(q_p.y * 0.5)) * 0.5;
    if (q_method == 17) return fract((q_p.x + q_p.y) * 0.125);
    if (q_method == 18) {
        // Interleaved gradient noise: blue-noise-like threshold.
        return fract(52.9829189 * fract(dot(q_p + vec2(seed),
                                            vec2(0.06711056, 0.00583715))));
    }
    if (q_method == 19) {
        vec2 q_r = fx_rot(q_p, 0.2617994);
        vec2 q_f = fract(q_r / 6.0) - 0.5;
        return clamp(length(q_f) * 1.8, 0.0, 1.0);
    }
    return 0.5;
}
vec3 pd_pre(vec3 q_lin) {
    vec3 q_c = q_lin;
    if (invert > 0.5) q_c = vec3(1.0) - clamp(q_c, 0.0, 1.0);
    q_c *= preBrightness * 0.01;
    q_c = (q_c - vec3(0.18)) * (preContrast * 0.01) + vec3(0.18);
    q_c = pow(max(q_c, vec3(0.0)), vec3(1.0 / max(preGamma, 0.05)));
    q_c = ob_sat(q_c, preSaturation * 0.01);
    if (abs(preHue) > 0.001) q_c = ob_hue(q_c, preHue);
    return fx_srgb(clamp(q_c, 0.0, 1.5));
}
vec4 aurea_main(vec2 uv) {
    vec2 q_px = fx_px(uv);
    vec2 q_region = max(aurea.region.zw, vec2(1.0));
    vec2 q_pix = vec2(max(pixelSize * pixelAspect * 0.01, 0.5),
                      max(pixelSize, 0.5));
    vec2 q_cell = floor(q_px / q_pix);
    vec2 q_centerUv = ((q_cell + 0.5) * q_pix) / q_region;
    vec4 q_srcC = preBlur > 0.5
        ? fx_blur_src(ob_edge_uv(q_centerUv, edgeMode), preBlur, ob_taps(quality))
        : fx_src(ob_edge_uv(q_centerUv, edgeMode));
    vec4 q_src = fx_straight(q_srcC);
    vec3 q_c = pd_pre(q_src.rgb);
    int q_method = int(floor(method + 0.5));
    float q_t = pd_threshold(q_cell, q_method);
    vec3 q_work = q_c;
    if (q_method >= 1 && q_method <= 8) {
        // Error-diffusion approximation: quantize already-scanned
        // neighbours and feed their kernel-weighted error forward.
        float q_dir = (serpentine > 0.5 && mod(q_cell.y, 2.0) > 0.5)
                    ? -1.0 : 1.0;
        vec3 q_err = vec3(0.0);
        float q_wsum = 0.0;
        for (int q_i = 0; q_i < 4; ++q_i) {
            vec2 q_off; float q_w;
            if (q_method == 1) {        // Floyd-Steinberg
                q_off = q_i == 0 ? vec2(-q_dir, 0.0) : q_i == 1 ? vec2(q_dir, -1.0)
                      : q_i == 2 ? vec2(0.0, -1.0) : vec2(-q_dir, -1.0);
                q_w = q_i == 0 ? 7.0 : q_i == 1 ? 3.0 : q_i == 2 ? 5.0 : 1.0;
                q_w /= 16.0;
            } else if (q_method == 2) { // False Floyd-Steinberg
                q_off = q_i == 0 ? vec2(-q_dir, 0.0) : q_i == 1 ? vec2(0.0, -1.0)
                      : q_i == 2 ? vec2(-q_dir, -1.0) : vec2(q_dir, -1.0);
                q_w = q_i < 2 ? 3.0 / 8.0 : 1.0 / 8.0;
            } else if (q_method == 3) { // Filter Lite
                q_off = q_i == 0 ? vec2(-q_dir, 0.0) : q_i == 1 ? vec2(0.0, -1.0)
                      : q_i == 2 ? vec2(-q_dir, -1.0) : vec2(q_dir, -1.0);
                q_w = q_i == 0 ? 2.0 / 4.0 : q_i == 1 ? 1.0 / 4.0
                    : q_i == 2 ? 0.0 : 1.0 / 4.0;
            } else if (q_method == 4) { // Atkinson (4 of 6 taps)
                q_off = q_i == 0 ? vec2(-q_dir, 0.0) : q_i == 1 ? vec2(0.0, -1.0)
                      : q_i == 2 ? vec2(-q_dir, -1.0) : vec2(q_dir, -1.0);
                q_w = 1.0 / 8.0;
            } else if (q_method == 5 || q_method == 6) { // JJN / Stucki
                q_off = q_i == 0 ? vec2(-q_dir, 0.0) : q_i == 1 ? vec2(-2.0 * q_dir, 0.0)
                      : q_i == 2 ? vec2(0.0, -1.0) : vec2(q_dir, -1.0);
                q_w = (q_i == 0 ? 7.0 : q_i == 1 ? 5.0 : q_i == 2 ? 5.0 : 3.0)
                    / (q_method == 5 ? 48.0 : 42.0);
            } else if (q_method == 7) { // Burkes
                q_off = q_i == 0 ? vec2(-q_dir, 0.0) : q_i == 1 ? vec2(-2.0 * q_dir, 0.0)
                      : q_i == 2 ? vec2(0.0, -1.0) : vec2(-q_dir, -1.0);
                q_w = (q_i == 0 ? 8.0 : q_i == 1 ? 4.0 : q_i == 2 ? 8.0 : 4.0) / 32.0;
            } else {                    // Sierra
                q_off = q_i == 0 ? vec2(-q_dir, 0.0) : q_i == 1 ? vec2(-2.0 * q_dir, 0.0)
                      : q_i == 2 ? vec2(0.0, -1.0) : vec2(q_dir, -1.0);
                q_w = (q_i == 0 ? 5.0 : q_i == 1 ? 3.0 : q_i == 2 ? 5.0 : 2.0) / 32.0;
            }
            if (q_w <= 0.0) continue;
            vec2 q_nUv = ((q_cell + q_off + 0.5) * q_pix) / q_region;
            vec3 q_nC = pd_pre(fx_straight(fx_src(ob_edge_uv(q_nUv, edgeMode))).rgb);
            int q_nIdx;
            vec3 q_nQ = pd_quantize(q_nC, q_nIdx);
            q_err += (q_nC - q_nQ) * q_w;
            q_wsum += q_w;
        }
        q_work = q_c + q_err * (errorStrength * 0.01)
               * (ditherAmount * 0.01) * 1.6;
        q_t = 0.5;
    } else if (q_method != 0) {
        float q_spread = pd_count() <= 4 ? 0.55 : 0.34;
        q_work = q_c + vec3(q_t - 0.5) * q_spread * (ditherAmount * 0.01);
    }
    int q_idx;
    vec3 q_q = pd_quantize(q_work, q_idx);
    // Palette shift / cycling (table + custom palettes).
    int q_n = pd_count();
    float q_shiftF = paletteShift
        + (cycleSpeed > 0.01 ? floor(aurea.time.x * cycleSpeed) : 0.0);
    if (q_n > 0 && abs(q_shiftF) > 0.5) {
        int q_ni = int(mod(float(q_idx) + q_shiftF, float(q_n)));
        if (q_ni < 0) q_ni += q_n;
        q_q = pd_entry(q_ni);
        q_idx = q_ni;
    }
    vec3 q_col = fx_lin(q_q);
    // CRT finish: scanlines + mask in display pixel space.
    q_col *= 1.0 - scanlineAmount * 0.01 * 0.6
           * step(0.5, mod(floor(q_px.y / max(pixelSize, 1.0)), 2.0));
    int q_cm = int(floor(crtMask + 0.5));
    if (q_cm > 0 && crtMaskAmount > 0.5) {
        vec3 q_mask = vec3(1.0);
        float q_mx = mod(q_px.x, 3.0);
        if (q_cm == 1) q_mask = q_mx < 1.0 ? vec3(1.0, 0.55, 0.55)
                             : q_mx < 2.0 ? vec3(0.55, 1.0, 0.55)
                                          : vec3(0.55, 0.55, 1.0);
        else if (q_cm == 2) {
            float q_my = mod(q_px.y + floor(q_px.x / 3.0), 3.0);
            q_mask = vec3(0.65) + 0.35 * step(q_my, 0.5);
        } else {
            float q_my = mod(q_px.y, 4.0);
            q_mask = (q_mx < 1.0 ? vec3(1.0, 0.6, 0.6)
                    : q_mx < 2.0 ? vec3(0.6, 1.0, 0.6) : vec3(0.6, 0.6, 1.0))
                   * (q_my < 0.5 ? 0.55 : 1.0);
        }
        q_col *= mix(vec3(1.0), q_mask * 1.45, crtMaskAmount * 0.01);
    }
    vec4 q_orig = fx_straight(fx_src(uv));
    float q_amt = amount * 0.01;
    q_col = mix(q_orig.rgb, q_col, q_amt);
    float q_alpha = q_orig.a;
    int q_am = int(floor(alphaMode + 0.5));
    if (q_am == 1) q_alpha = step(thresholdLevel * 0.01, q_orig.a);
    else if (q_am == 2) q_alpha = step(q_t, q_orig.a);
    q_alpha = mix(q_orig.a, q_alpha, q_amt);
    int q_vm = int(floor(viewMode + 0.5));
    if (q_vm == 1) return fx_out(vec4(vec3(q_t), 1.0));
    if (q_vm == 2) return fx_out(vec4(abs(q_c - q_q) * 2.0, 1.0));
    if (q_vm == 3) {
        float q_iv = q_n > 1 ? float(q_idx) / float(q_n - 1) : 0.0;
        return fx_out(vec4(fx_hsv2rgb(vec3(q_iv, 0.8, 0.9)), 1.0));
    }
    return fx_out(vec4(max(q_col, vec3(0.0)), clamp(q_alpha, 0.0, 1.0)));
}
"""

PIX_PRESETS = [
    preset("Default"),
    preset("PICO-8 Bayer", palette=1, method=10, pixelSize=3,
           scanlineAmount=8, crtMask=0),
    preset("Game Boy", palette=2, method=11, pixelSize=4,
           preContrast=112, crtMask=0, scanlineAmount=0),
    preset("1-bit Mac", palette=9, method=1, pixelSize=2,
           errorStrength=100, crtMask=0, scanlineAmount=0),
    preset("Floyd-Steinberg C64", palette=0, method=1, pixelSize=2,
           serpentine=True, preContrast=112, errorStrength=115),
    preset("Atkinson Newsprint", palette=10, method=4, pixelSize=2,
           preContrast=118, crtMask=0, scanlineAmount=0),
    preset("NES Raster", palette=4, method=10, pixelSize=3,
           crtMask=2, crtMaskAmount=35, scanlineAmount=22),
    preset("ZX Spectrum", palette=5, method=0, pixelSize=3,
           preSaturation=130),
    preset("CGA Dither", palette=3, method=9, pixelSize=4),
    preset("Web Safe 90s", palette=15, method=11, pixelSize=2,
           crtMask=0, scanlineAmount=0),
    preset("Custom Sunset", palette=16, method=11, pixelSize=3,
           customCount=8, preSaturation=135, preGamma=1.15),
    preset("Blue Noise Print", palette=11, method=18, pixelSize=2,
           crtMask=0, scanlineAmount=0),
    preset("Halftone Poster", palette=1, method=19, pixelSize=5,
           ditherAmount=130),
    preset("Palette Cycle Demo", palette=1, method=10, pixelSize=3,
           cycleSpeed=2, paletteShift=3, preContrast=120),
]

# --------------------------------------------------------------- VariFont
# Shader approximation of variable-font axes on the layer alpha/luma
# field (not real glyph outlines; see research doc).
VARI_PARAMS = [
    F("weight", "Weight Axis (wght)", 520, 100, 900),
    F("width", "Width Axis (wdth %)", 100, 50, 200),
    F("slant", "Slant Axis (slnt deg)", 0, -20, 20),
    F("opticalSize", "Optical Size Axis (opsz %)", 100, 40, 220),
    F("customAxis1", "Custom Axis 1: Grade (%)", 0, -100, 100),
    F("customAxis2", "Custom Axis 2: Flare (%)", 0, -100, 100),
    F("animatorAmount", "Animator Amount (%)", 100, 0, 100),
    F("rangeStart", "Range Start (%)", 0, 0, 100),
    F("rangeEnd", "Range End (%)", 100, 0, 100),
    F("rangeOffset", "Range Offset (%)", 0, -100, 100),
    E("shape", "Animator Shape",
      ["Square", "Ramp Up", "Ramp Down", "Triangle", "Smooth", "Round",
       "Random"], 4),
    F("easeHigh", "Ease High (%)", 35, 0, 100),
    F("easeLow", "Ease Low (%)", 35, 0, 100),
    F("randomness", "Randomness (%)", 14, 0, 100),
    I("charCount", "Characters Across (est.)", 10, 1, 60),
    I("lineCount", "Text Lines (est.)", 1, 1, 12),
    F("weightDelta", "Animator Weight Delta", 320, -700, 700),
    F("widthDelta", "Animator Width Delta (%)", 22, -90, 120),
    F("slantDelta", "Animator Slant Delta (deg)", 0, -20, 20),
    E("animMode", "Axis Animation",
      ["None", "Weight Wave", "Sweep", "Breathe", "Wiggly", "Reveal"], 1),
    F("animSpeed", "Animation Speed (Hz)", 0.45, 0, 6),
    F("animAmount", "Animation Amount (%)", 58, 0, 100),
    F("tracking", "Tracking Compensation (%)", 100, 50, 200),
    F("baselineShift", "Baseline Shift (px)", 0, -80, 80),
    E("fieldMode", "Glyph Field Source",
      ["Layer Alpha", "Layer Luma", "Inverse Luma"], 0),
    F("threshold", "Field Threshold (%)", 50, 5, 95),
    F("edgeSoftness", "Edge Softness (px)", 1.4, 0, 12),
    E("fillMode", "Fill",
      ["Source Colour", "Solid Colour", "Gradient", "Duotone"], 0),
    C("fillColor", "Fill Colour", "#FFFFFF"),
    C("fillColor2", "Fill Colour 2", "#FF2E88"),
    A("gradientAngle", "Gradient Angle"),
    F("outlineWidth", "Outline Width (px)", 0, 0, 24),
    C("outlineColor", "Outline Colour", "#111111"),
    F("shadowAmount", "Shadow Amount (%)", 0, 0, 100),
    P("shadowOffset", "Shadow Offset", [0.54, 0.56]),
    F("overallScale", "Overall Scale (%)", 100, 40, 220),
    A("rotation", "Rotation"),
    P("anchor", "Anchor Point", [0.5, 0.5]),
    I("seed", "Seed", 5, 0, 9999),
    E("viewMode", "View",
      ["Result", "Distance Field", "Range Map", "Character Grid"], 0),
    E("edgeMode", "Edge Mode", EDGE_OPTS, 1),
    E("quality", "Quality", QUALITY_OPTS, 2),
]

VARI_GLSL = r"""
float vf_field(vec4 q_c) {
    int q_m = int(floor(fieldMode + 0.5));
    if (q_m == 1) return clamp(fx_luma(q_c.rgb) * 1.5, 0.0, 1.0) * q_c.a;
    if (q_m == 2) return (1.0 - clamp(fx_luma(q_c.rgb) * 1.5, 0.0, 1.0)) * q_c.a;
    return q_c.a;
}
float vf_shape(float q_t, float q_rand) {
    int q_s = int(floor(shape + 0.5));
    float q_v;
    if (q_s == 0) q_v = step(0.0, q_t) * step(q_t, 1.0);
    else if (q_s == 1) q_v = clamp(q_t, 0.0, 1.0);
    else if (q_s == 2) q_v = clamp(1.0 - q_t, 0.0, 1.0);
    else if (q_s == 3) q_v = clamp(1.0 - abs(q_t * 2.0 - 1.0), 0.0, 1.0);
    else if (q_s == 4) q_v = smoothstep(0.0, 0.5, q_t)
                           * (1.0 - smoothstep(0.5, 1.0, q_t));
    else if (q_s == 5) q_v = sqrt(clamp(1.0 - pow(q_t * 2.0 - 1.0, 2.0),
                                         0.0, 1.0));
    else q_v = q_rand;
    // Ease high/low reshape the falloff like AE range selector easing.
    float q_eh = easeHigh * 0.01;
    float q_el = easeLow * 0.01;
    q_v = pow(clamp(q_v, 0.0, 1.0), mix(1.6, 0.55, q_eh));
    q_v = mix(q_v, smoothstep(0.0, 1.0, q_v), q_el * 0.7);
    return clamp(q_v, 0.0, 1.0);
}
vec4 aurea_main(vec2 uv) {
    vec2 q_region = max(aurea.region.zw, vec2(1.0));
    vec2 q_px = fx_px(uv);
    // Estimated character cell for this pixel.
    float q_cols = max(charCount, 1.0);
    float q_lines = max(lineCount, 1.0);
    vec2 q_cell = vec2(floor(uv.x * q_cols), floor(uv.y * q_lines));
    float q_charT = (q_cell.x + 0.5) / q_cols;
    float q_rand = fx_hash(q_cell + vec2(seed * 1.31, seed));
    float q_animAmt = animAmount * 0.01;
    float q_time = aurea.time.x * animSpeed;
    int q_am = int(floor(animMode + 0.5));
    float q_offsetAnim = 0.0;
    float q_wave = 0.0;
    if (q_am == 1) q_wave = sin(q_time * 6.2831853 - q_charT * 6.2831853 * 1.5);
    else if (q_am == 2) q_offsetAnim = fract(q_time * 0.5) * 2.0 - 0.5;
    else if (q_am == 3) q_wave = sin(q_time * 6.2831853);
    else if (q_am == 4) {
        float q_wig = fx_hash(q_cell + vec2(floor(q_time * 6.0), seed * 2.0));
        q_wave = (q_wig - 0.5) * 2.0;
    } else if (q_am == 5) q_offsetAnim = clamp(fract(q_time * 0.35) * 1.6 - 0.3,
                                              -0.5, 1.2);
    float q_rs = rangeStart * 0.01;
    float q_re = max(rangeEnd * 0.01, q_rs + 0.01);
    float q_local = (q_charT - q_rs) / (q_re - q_rs)
                  - rangeOffset * 0.01 - q_offsetAnim;
    float q_sel = vf_shape(q_local, q_rand) * animatorAmount * 0.01;
    q_sel = mix(q_sel, q_rand, randomness * 0.01 * 0.55);
    // Per-character axis values.
    float q_wght = weight + weightDelta * q_sel
                 + q_wave * q_animAmt * 260.0;
    float q_wdth = width + widthDelta * q_sel
                 + q_wave * q_animAmt * 16.0;
    float q_slnt = slant + slantDelta * q_sel
                 + (q_am == 4 ? q_wave * q_animAmt * 4.0 : 0.0);
    // Inverse warp: sample the source where this glyph pixel came from.
    vec2 q_p = uv - anchor;
    if (abs(rotation) > 0.001) q_p = fx_rot(q_p, -rotation);
    q_p /= max(overallScale * 0.01, 0.05);
    vec2 q_warp = q_p + anchor;
    float q_lineH = 1.0 / q_lines;
    float q_yInLine = fract(uv.y * q_lines);
    float q_shear = tan(clamp(q_slnt, -24.0, 24.0) * 0.0174533);
    q_warp.x -= q_shear * (0.5 - q_yInLine) * q_lineH * 0.9;
    // Width: stretch inside the character cell, tracking compensates.
    float q_cellW = 1.0 / q_cols;
    float q_cellCenterX = (q_cell.x + 0.5) * q_cellW;
    float q_widthScale = max(q_wdth * 0.01, 0.2)
                       * mix(1.0, tracking * 0.01, 0.5);
    q_warp.x = q_cellCenterX + (q_warp.x - q_cellCenterX) / q_widthScale;
    q_warp.y -= baselineShift / q_region.y * (q_sel * 0.7 + 0.3);
    vec2 q_srcUv = ob_edge_uv(q_warp, edgeMode);
    vec4 q_src = fx_straight(fx_src(q_srcUv));
    // Pseudo-distance field from blurred alpha at two scales.
    int q_taps = ob_taps(quality);
    float q_charPx = q_region.x / q_cols;
    float q_radius = clamp(q_charPx * 0.16, 3.0, 26.0);
    vec4 q_blurNear = fx_blur_src(q_srcUv, q_radius * 0.45, q_taps / 2);
    vec4 q_blurFar = fx_blur_src(q_srcUv, q_radius, q_taps - q_taps / 2);
    float q_fieldNear = vf_field(fx_straight(q_blurNear));
    float q_fieldFar = vf_field(fx_straight(q_blurFar));
    float q_field = mix(q_fieldNear, q_fieldFar, 0.55);
    // Weight = threshold shift; optical size thins hairlines via contrast;
    // grade adds ink; flare dilates near baseline/cap bands.
    float q_weightShift = (clamp(q_wght, 60.0, 1000.0) - 400.0) / 500.0 * 0.30;
    float q_grade = customAxis1 * 0.01 * 0.16;
    float q_band = smoothstep(0.30, 0.0, abs(q_yInLine - 0.82))
                 + smoothstep(0.30, 0.0, abs(q_yInLine - 0.18));
    float q_flare = customAxis2 * 0.01 * 0.13 * clamp(q_band, 0.0, 1.0);
    float q_opsz = opticalSize * 0.01;
    float q_contrast = mix(0.75, 1.9, clamp((q_opsz - 0.4) / 1.8, 0.0, 1.0));
    float q_shaped = pow(clamp(q_field, 0.0, 1.0), q_contrast);
    float q_th = threshold * 0.01 - q_weightShift - q_grade - q_flare;
    float q_soft = clamp(edgeSoftness / max(q_radius, 1.0) * 0.35
                       + 0.015, 0.01, 0.45);
    float q_cover = smoothstep(q_th - q_soft, q_th + q_soft, q_shaped);
    // Fill.
    vec3 q_fill = q_src.rgb;
    int q_fm = int(floor(fillMode + 0.5));
    if (q_fm == 1) q_fill = fillColor.rgb;
    else if (q_fm == 2) {
        float q_gt = clamp(dot(uv - 0.5, fx_dir(gradientAngle)) + 0.5, 0.0, 1.0);
        q_fill = mix(fillColor.rgb, fillColor2.rgb, q_gt);
    } else if (q_fm == 3)
        q_fill = mix(fillColor.rgb, fillColor2.rgb,
                     clamp(fx_luma(q_src.rgb) * 1.5, 0.0, 1.0));
    vec3 q_col = q_fill;
    float q_alpha = q_cover;
    // Outline: wider threshold band behind the face.
    if (outlineWidth > 0.05) {
        float q_oth = q_th - outlineWidth / max(q_radius, 1.0) * 0.30;
        float q_ocover = smoothstep(q_oth - q_soft, q_oth + q_soft, q_shaped);
        q_col = mix(outlineColor.rgb, q_col, q_cover);
        q_alpha = max(q_alpha, q_ocover);
    }
    // Shadow: field sampled at offset.
    if (shadowAmount > 0.5) {
        vec2 q_shUv = ob_edge_uv(q_warp - (shadowOffset - vec2(0.5)) * 0.12,
                                 edgeMode);
        float q_shField = vf_field(fx_straight(
            fx_blur_src(q_shUv, q_radius * 0.6, 16)));
        float q_sh = smoothstep(q_th - q_soft * 2.0, q_th + q_soft * 2.0,
                                pow(clamp(q_shField, 0.0, 1.0), q_contrast));
        vec3 q_shCol = vec3(0.0);
        float q_shA = q_sh * shadowAmount * 0.01 * (1.0 - q_alpha);
        q_col = mix(q_shCol, q_col, clamp(q_alpha + (1.0 - q_shA), 0.0, 1.0));
        q_alpha = max(q_alpha, q_shA);
    }
    int q_vm = int(floor(viewMode + 0.5));
    if (q_vm == 1) return fx_out(vec4(vec3(q_field), 1.0));
    if (q_vm == 2) return fx_out(vec4(fx_hsv2rgb(vec3(q_sel * 0.75, 0.85, 0.95)), 1.0));
    if (q_vm == 3) {
        vec2 q_local = fract(vec2(uv.x * q_cols, uv.y * q_lines));
        float q_line = step(q_local.x, 0.04) + step(q_local.y, 0.04);
        return fx_out(vec4(mix(q_col, vec3(0.0, 1.0, 0.4),
                               clamp(q_line, 0.0, 1.0)),
                           max(q_alpha, clamp(q_line, 0.0, 1.0))));
    }
    return fx_out(vec4(max(q_col, vec3(0.0)), clamp(q_alpha, 0.0, 1.0)));
}
"""

VARI_PRESETS = [
    preset("Default"),
    preset("Weight Wave", animMode=1, animAmount=85, animSpeed=0.6,
           weightDelta=420, shape=4),
    preset("Thin To Black Sweep", animMode=2, animSpeed=0.5, weight=280,
           weightDelta=560, shape=4, rangeStart=0, rangeEnd=55),
    preset("Breathing Type", animMode=3, animAmount=70, animSpeed=0.3,
           weight=460, width=96, widthDelta=30),
    preset("Wiggly Letters", animMode=4, animAmount=80, randomness=55,
           shape=6, slantDelta=6),
    preset("Reveal Ramp", animMode=5, animSpeed=0.4, weight=240,
           weightDelta=600, shape=1),
    preset("Condensed Bold", weight=780, width=68, slant=4,
           animMode=0, animatorAmount=0),
    preset("Extended Light", weight=240, width=168, opticalSize=150,
           animMode=0, animatorAmount=0),
    preset("Italic Kinetic", slant=-14, slantDelta=-8, animMode=1,
           animAmount=60),
    preset("Optical Display", opticalSize=210, weight=640, width=112,
           customAxis2=45, animMode=3, animAmount=40),
    preset("Gradient Kinetic", fillMode=2, fillColor="#FFD23F",
           fillColor2="#FF2E88", animMode=1, animAmount=75),
    preset("Outlined Poster", fillMode=1, fillColor="#FFFFFF",
           outlineWidth=7, outlineColor="#111111", weight=700,
           animMode=3, animAmount=45),
    preset("Shadow Pop", shadowAmount=65, shadowOffset=[0.58, 0.62],
           weight=680, animMode=1),
    preset("Random Range", shape=6, randomness=85, weightDelta=480,
           widthDelta=40, animMode=4, animAmount=50),
]

PLUGINS = [
    plug("memleak", "Memleak", "memleak", "Haligonian", "Memleak Glitch",
         "Infinite glitch generator: a procedural memory dump interpreted "
         "as pixels. Size sets the memory stride, Bit Depth re-reads the "
         "same bytes as Zesty 8 bpc, Cloudy 16 bpc or Tripping 32 bpc "
         "floats, with heap structure, text runs, pointer tables and "
         "zero pages. Seed for a new dump; it never looks the same twice.",
         MEMLEAK_PARAMS, MEMLEAK_PRESETS, [(1.0, MEMLEAK_GLSL)], 0),
    plug("thesaucecode", "TheSauceCode", "thesaucecode", "Leshone",
         "TheSauceCode Glitch",
         "Converts footage into clean character ASCII art with a real "
         "5x7 glyph renderer: density/letters/binary/braille character "
         "sets, per-cell colour fills and strokes, transparent-alpha "
         "backgrounds, an Evolution morph and procedural pulse, wave, "
         "rain and leap character animation.",
         SAUCE_PARAMS, SAUCE_PRESETS, [(1.0, SAUCE_GLSL)], 32),
    plug("pixdither", "PixDither", "pixdither", "Wunkolo",
         "PixDither Stylize",
         "Quantizes footage to retro palettes (Commodore 64, PICO-8, "
         "Game Boy, CGA, NES, ZX, MSX, custom and more) with Bayer, "
         "cluster-dot, blue-noise, halftone and error-diffusion-style "
         "dithering, pixel sizing, palette cycling and CRT raster finish "
         "for an authentic limited-colour look.",
         PIX_PARAMS, PIX_PRESETS, [(1.0, PIX_GLSL)], 0),
    plug("varifont", "VariFont", "varifont", "Braindot", "VariFont Text",
         "Variable-font style kinetic typography on a text layer: "
         "weight, width, slant and optical-size axes plus custom grade "
         "and flare axes, driven per estimated character by range, "
         "shape and randomness animators. A shader approximation of "
         "axis animation, not real font outlines.",
         VARI_PARAMS, VARI_PRESETS, [(1.0, VARI_GLSL)], 64),
]
