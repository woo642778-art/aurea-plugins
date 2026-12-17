"""Zaebects JPEG Glitch counterpart: a real JPEG round trip on the GPU with a broken decoder.

Pipeline (5 passes, all in 'JPEG pixels' of Pixel Scale layer px):
  jy  sRGB -> JFIF YCbCr (level shifted), chroma averaged over the subsampling footprint (4:4:4 / 4:2:2 / 4:2:0 / 4:1:1)
  jr  forward DCT along rows (8 taps, per plane: Y on the luma grid, Cb/Cr on the chroma grid)
  jq  forward DCT along columns -> quantise with the encoder table (ITU-T T.81 Annex K tables scaled by quality the
      IJG way) -> bitstream damage -> dequantise with the *decoder* table (which may be edited / broken)
  jc  inverse DCT along columns
  final inverse DCT along rows, chroma upsampling by pixel replication, YCbCr -> RGB with clamp or 8-bit wrap
Bitstream damage, modelled on what corrupt bytes do to a baseline JPEG: each error event sits at a block in scan
order. Because DC is coded as a difference, an error offsets the DC of every later block until the next restart
marker (colour bands); a lost Huffman sync shifts every later block sideways (desync); the damaged block and a few
after it decode garbage AC coefficients (stripe patterns); a truncated file decodes the rest as flat grey.
Quantisation table damage: the encoder uses the clean table, the decoder multiplies by the edited one (one chosen
entry in zig-zag order, plus 'broken bytes' random entries), so whole spatial frequencies come back too strong.
"""
from lib import F, I, A, C, B, E, vis
from px_common import G, PX, fx

ZZ = [0, 1, 8, 16, 9, 2, 3, 10, 17, 24, 32, 25, 18, 11, 4, 5, 12, 19, 26, 33, 40, 48, 41, 34, 27, 20, 13, 6, 7, 14,
      21, 28, 35, 42, 49, 56, 57, 50, 43, 36, 29, 22, 15, 23, 30, 37, 44, 51, 58, 59, 52, 45, 38, 31, 39, 46, 53, 60,
      61, 54, 47, 55, 62, 63]
QL = [16, 11, 10, 16, 24, 40, 51, 61, 12, 12, 14, 19, 26, 58, 60, 55, 14, 13, 16, 24, 40, 57, 69, 56, 14, 17, 22, 29,
      51, 87, 80, 62, 18, 22, 37, 56, 68, 109, 103, 77, 24, 35, 55, 64, 81, 104, 113, 92, 49, 64, 78, 87, 103, 121,
      120, 101, 72, 92, 95, 98, 112, 100, 103, 99]
QC = [17, 18, 24, 47, 99, 99, 99, 99, 18, 21, 26, 66, 99, 99, 99, 99, 24, 26, 56, 99, 99, 99, 99, 99, 47, 66, 99, 99,
      99, 99, 99, 99] + [99] * 32


def _arr(name, vals, t="float"):
    body = ", ".join((f"{v}.0" if t == "float" else str(v)) for v in vals)
    return f"const {t} {name}[64] = {t}[64]({body});\n"


JCOMMON = PX + _arr("JG_QL", QL) + _arr("JG_QC", QC) + _arr("JG_ZZ", ZZ, "int") + r"""
const float JG_PI = 3.14159265;
float jg_s() { return max(floor(pixelScale + 0.5), 1.0); }
// chroma subsampling factors (JPEG pixels per chroma sample)
vec2 jg_sub() {
    int q_m = int(subsampling + 0.5);
    return q_m == 0 ? vec2(1.0) : q_m == 1 ? vec2(2.0, 1.0) : q_m == 2 ? vec2(2.0) : vec2(4.0, 1.0);
}
vec2 jg_jp(vec2 uv) { return floor(px_px(uv) / jg_s()); }                  // JPEG pixel of a render uv
// texel centre that holds plane sample q_j (sub = 1 for luma, jg_sub() for chroma)
vec2 jg_uv(sampler2D q_t, vec2 q_j, vec2 q_sub) {
    vec2 q_p = (q_j * q_sub + 0.5 * q_sub) * jg_s();
    vec2 q_sz = vec2(textureSize(q_t, 0));
    return (floor(px_uv(q_p) * q_sz) + 0.5) / q_sz;
}
vec4 jg_get(sampler2D q_t, vec2 q_j, vec2 q_sub) { return texture(q_t, jg_uv(q_t, q_j, q_sub)); }
float jg_c(float q_k) { return q_k < 0.5 ? 0.70710678 : 1.0; }
float jg_cos(float q_x, float q_k) { return cos((2.0 * q_x + 1.0) * q_k * JG_PI / 16.0); }
float jg_qs() {                                    // IJG quality scaling
    float q_q = clamp(quality, 1.0, 100.0);
    return q_q < 50.0 ? 5000.0 / q_q : 200.0 - 2.0 * q_q;
}
float jg_qtab(int q_n, bool q_chroma) {
    float q_b = q_chroma ? JG_QC[q_n] : JG_QL[q_n];
    return clamp(floor((q_b * jg_qs() + 50.0) / 100.0), 1.0, 255.0);
}
float jg_h(float q_a, float q_b) { return q_hash1(vec3(q_a, q_b, seed * 1.618 + jg_slot() * 7.31)); }
float jg_slot() { return animateRate > 0.0 ? floor(aurea.time.x * animateRate) : 0.0; }
"""
# jg_slot is used before definition in jg_h: GLSL needs a prototype
JCOMMON = JCOMMON.replace("float jg_h(float q_a, float q_b)", "float jg_slot();\nfloat jg_h(float q_a, float q_b)", 1)

# ---- pass 1: YCbCr (level shifted), chroma averaged over its footprint ----------------------------------------
JY = JCOMMON + r"""
vec3 jg_ycc(vec2 q_j) {   // average source colour of JPEG pixel q_j -> YCbCr - 128
    float q_s = jg_s();
    vec2 q_p0 = q_j * q_s;
    vec3 q_acc = vec3(0.0);
    float q_n = min(q_s, 4.0);
    for (int q_y = 0; q_y < 4; ++q_y) for (int q_x = 0; q_x < 4; ++q_x) {
        if (float(q_x) >= q_n || float(q_y) >= q_n) continue;
        vec4 q_c = texture(aurea_source, px_uv(q_p0 + (vec2(q_x, q_y) + 0.5) * q_s / q_n));
        q_acc += aurea_unpremultiply(q_c).rgb;
    }
    vec3 q_rgb = clamp(px_tosrgb(q_acc / (q_n * q_n)), 0.0, 1.0) * 255.0;
    return vec3(0.299 * q_rgb.r + 0.587 * q_rgb.g + 0.114 * q_rgb.b - 128.0,
                -0.168736 * q_rgb.r - 0.331264 * q_rgb.g + 0.5 * q_rgb.b,
                0.5 * q_rgb.r - 0.418688 * q_rgb.g - 0.081312 * q_rgb.b);
}
vec4 aurea_main(vec2 uv) {
    vec2 q_j = jg_jp(uv);
    float q_y = jg_ycc(q_j).x;
    // chroma: this texel stores the chroma sample of the subsampled cell that contains it
    vec2 q_sub = jg_sub();
    vec2 q_c0 = floor(q_j / q_sub) * q_sub;
    vec2 q_cc = vec2(0.0);
    for (int q_y2 = 0; q_y2 < 4; ++q_y2) for (int q_x2 = 0; q_x2 < 4; ++q_x2) {
        if (float(q_x2) >= q_sub.x || float(q_y2) >= q_sub.y) continue;
        q_cc += jg_ycc(q_c0 + vec2(q_x2, q_y2)).yz;
    }
    q_cc /= q_sub.x * q_sub.y;
    return vec4(q_y, q_cc, 1.0);
}
"""

# ---- pass 2: forward DCT along rows ---------------------------------------------------------------------------
JR = JCOMMON + r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_j = jg_jp(uv);
    vec2 q_sub = jg_sub();
    // luma: coefficient u = column inside the 8-wide block, for this row
    float q_u = mod(q_j.x, 8.0); float q_x0 = q_j.x - q_u;
    // chroma: on the chroma grid
    vec2 q_jc = floor(q_j / q_sub);
    float q_uc = mod(q_jc.x, 8.0); float q_xc = q_jc.x - q_uc;
    float q_ay = 0.0; vec2 q_ac = vec2(0.0);
    for (int q_x = 0; q_x < 8; ++q_x) {
        float q_fx = float(q_x);
        q_ay += jg_get(jy, vec2(q_x0 + q_fx, q_j.y), vec2(1.0)).x * jg_cos(q_fx, q_u);
        q_ac += jg_get(jy, vec2(q_xc + q_fx, q_jc.y), q_sub).yz * jg_cos(q_fx, q_uc);
    }
    return vec4(q_ay * jg_c(q_u) * 0.5, q_ac * jg_c(q_uc) * 0.5, 1.0);
}
"""

# ---- pass 3: column DCT, quantise, damage, dequantise ---------------------------------------------------------
JQ = JCOMMON + r"""
float jg_blocks_x(vec2 q_sub) { return ceil(aurea.layer.x / jg_s() / q_sub.x / 8.0); }
float jg_blocks_y(vec2 q_sub) { return ceil(aurea.layer.y / jg_s() / q_sub.y / 8.0); }
// decoder table entry (natural index q_n), with the user edit and broken bytes
float jg_dtab(int q_n, bool q_chroma) {
    float q_q = jg_qtab(q_n, q_chroma);
    int q_tt = int(qtTarget + 0.5);                 // 0 both, 1 luma, 2 chroma
    bool q_hit = q_tt == 0 || (q_tt == 1 && !q_chroma) || (q_tt == 2 && q_chroma);
    if (!q_hit) return q_q;
    if (qtcEnable > 0.5 && JG_ZZ[int(clamp(qtcPosition, 0.0, 63.0) + 0.5)] == q_n) q_q = qtcValue;
    int q_bb = int(brokenBytes + 0.5);
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_bb) break;
        int q_k = JG_ZZ[int(min(jg_h(float(q_i), 3.0) * 64.0, 63.0))];
        if (q_k == q_n) q_q = 1.0 + floor(jg_h(float(q_i), 4.0) * max(brokenMax - 1.0, 0.0) + 0.5);
    }
    return q_q;
}
// bitstream damage at block q_b (scan order index) of a plane with q_nb blocks per row
// returns: x = horizontal block shift, y = DC offset (quantised units), z = garbage strength, w = truncated
vec4 jg_damage(float q_b, float q_nbx, float q_tot, float q_plane) {
    vec4 q_r = vec4(0.0);
    float q_rows = max(restartRows, 0.0);
    float q_grp = q_rows > 0.5 ? floor(floor(q_b / q_nbx) / q_rows) : 0.0;
    int q_ne = int(errorCount + 0.5);
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_ne) break;
        float q_fi = float(q_i);
        float q_pos = floor(pow(jg_h(q_fi, 10.0), errorBias) * q_tot);
        if (q_pos > q_b) continue;
        bool q_same = q_rows < 0.5 || floor(floor(q_pos / q_nbx) / q_rows) == q_grp;
        if (q_same) {
            if (jg_h(q_fi, 11.0) < shiftChance * 0.01)
                q_r.x += floor((jg_h(q_fi, 12.0) * 2.0 - 1.0) * shiftMax + 0.5);
            q_r.y += (jg_h(q_fi, 13.0 + q_plane) * 2.0 - 1.0) * dcAmount * (q_plane < 0.5 ? 1.0 : chromaDamage * 0.01);
        }
        float q_d = q_b - q_pos;
        if (q_d < max(streakBlocks, 1.0)) q_r.z = max(q_r.z, 1.0 - q_d / max(streakBlocks, 1.0));
    }
    if (truncateAt < 100.0 && q_b >= floor(truncateAt * 0.01 * q_tot)) q_r.w = 1.0;
    return q_r;
}
// coefficient (u, v) of the plane whose block grid is q_blk, after the full encode / damage / decode chain
float jg_coef(vec2 q_blk, float q_u, float q_v, bool q_chroma, vec2 q_sub, float q_plane) {
    float q_nbx = jg_blocks_x(q_sub), q_nby = jg_blocks_y(q_sub);
    float q_b = q_blk.y * q_nbx + q_blk.x;
    vec4 q_dm = jg_damage(q_b, q_nbx, q_nbx * q_nby, q_plane);
    if (q_dm.w > 0.5) return 0.0;                          // truncated: flat grey (DC 0 = level 128)
    // desync: this block decodes the data of another block of the scan
    float q_sb = clamp(q_b - q_dm.x, 0.0, q_nbx * q_nby - 1.0);
    vec2 q_src = vec2(mod(q_sb, q_nbx), floor(q_sb / q_nbx));
    float q_acc = 0.0;
    vec2 q_pl = q_chroma ? q_sub : vec2(1.0);
    for (int q_y = 0; q_y < 8; ++q_y) {
        float q_fy = float(q_y);
        vec4 q_r = jg_get(jr, vec2(q_src.x * 8.0 + q_u, q_src.y * 8.0 + q_fy), q_pl);
        float q_val = q_plane < 0.5 ? q_r.x : q_plane < 1.5 ? q_r.y : q_r.z;
        q_acc += q_val * jg_cos(q_fy, q_v);
    }
    float q_f = q_acc * jg_c(q_v) * 0.5;
    int q_n = int(q_v) * 8 + int(q_u);
    float q_qe = jg_qtab(q_n, q_chroma);
    float q_q = floor(q_f / q_qe + 0.5);                   // encoded integer
    if (q_n == 0) q_q += floor(q_dm.y + 0.5);              // DC drift
    else if (q_dm.z > 0.0) {                               // garbage AC after an error
        float q_g = jg_h(q_b * 64.0 + float(q_n), 20.0 + q_plane);
        float q_zz = 0.0;
        for (int q_k = 0; q_k < 64; ++q_k) if (JG_ZZ[q_k] == q_n) q_zz = float(q_k);
        float q_reach = acGarbageReach * 0.01 * 63.0;
        if (q_g < acGarbage * 0.01 * q_dm.z && q_zz <= q_reach)
            q_q += floor((jg_h(q_b * 64.0 + float(q_n), 21.0) * 2.0 - 1.0) * acGarbageSize + 0.5);
    }
    return q_q * jg_dtab(q_n, q_chroma);
}
vec4 aurea_main(vec2 uv) {
    vec2 q_j = jg_jp(uv);
    vec2 q_sub = jg_sub();
    vec2 q_ly = mod(q_j, 8.0);
    float q_y = jg_coef(floor(q_j / 8.0), q_ly.x, q_ly.y, false, vec2(1.0), 0.0);
    vec2 q_jc = floor(q_j / q_sub);
    vec2 q_lc = mod(q_jc, 8.0);
    float q_cb = jg_coef(floor(q_jc / 8.0), q_lc.x, q_lc.y, true, q_sub, 1.0);
    float q_cr = jg_coef(floor(q_jc / 8.0), q_lc.x, q_lc.y, true, q_sub, 2.0);
    return vec4(q_y, q_cb, q_cr, 1.0);
}
"""

# ---- pass 4: inverse DCT along columns ------------------------------------------------------------------------
JC = JCOMMON + r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_j = jg_jp(uv);
    vec2 q_sub = jg_sub();
    float q_y = mod(q_j.y, 8.0), q_y0 = q_j.y - q_y;
    vec2 q_jc = floor(q_j / q_sub);
    float q_yc = mod(q_jc.y, 8.0), q_yc0 = q_jc.y - q_yc;
    float q_ay = 0.0; vec2 q_ac = vec2(0.0);
    for (int q_v = 0; q_v < 8; ++q_v) {
        float q_fv = float(q_v);
        q_ay += jg_c(q_fv) * jg_get(jq, vec2(q_j.x, q_y0 + q_fv), vec2(1.0)).x * jg_cos(q_y, q_fv);
        q_ac += jg_c(q_fv) * jg_get(jq, vec2(q_jc.x, q_yc0 + q_fv), q_sub).yz * jg_cos(q_yc, q_fv);
    }
    return vec4(q_ay * 0.5, q_ac * 0.5, 1.0);
}
"""

# ---- final: inverse DCT along rows, colour, composite ---------------------------------------------------------
JF = JCOMMON + r"""
float jg_wrap(float q_v) {              // 8-bit overflow of a broken decoder without clamping
    return mod(floor(q_v + 0.5), 256.0);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_j = jg_jp(uv);
    vec2 q_sub = jg_sub();
    float q_x = mod(q_j.x, 8.0), q_x0 = q_j.x - q_x;
    vec2 q_jc = floor(q_j / q_sub);
    float q_xc = mod(q_jc.x, 8.0), q_xc0 = q_jc.x - q_xc;
    float q_yy = 0.0; vec2 q_cc = vec2(0.0);
    for (int q_u = 0; q_u < 8; ++q_u) {
        float q_fu = float(q_u);
        q_yy += jg_c(q_fu) * jg_get(jc, vec2(q_x0 + q_fu, q_j.y), vec2(1.0)).x * jg_cos(q_x, q_fu);
        q_cc += jg_c(q_fu) * jg_get(jc, vec2(q_xc0 + q_fu, q_jc.y), q_sub).yz * jg_cos(q_xc, q_fu);
    }
    q_yy = q_yy * 0.5 + 128.0; q_cc *= 0.5 * chromaGain * 0.01;
    vec3 q_rgb = vec3(q_yy + 1.402 * q_cc.y, q_yy - 0.344136 * q_cc.x - 0.714136 * q_cc.y, q_yy + 1.772 * q_cc.x);
    if (overflow > 0.5) q_rgb = vec3(jg_wrap(q_rgb.r), jg_wrap(q_rgb.g), jg_wrap(q_rgb.b));
    q_rgb = clamp(q_rgb / 255.0, 0.0, 1.0);
    vec3 q_lin = px_tolin(q_rgb);
    float q_a = q_src.a;
    if (alphaMode > 0.5) q_a = 1.0;
    vec4 q_out = vec4(q_lin * q_a, q_a);
    return mix(q_src, q_out, mixAmount * 0.01);
}
"""


def jpeg_glitch():
    g = G()
    g.add(JY, "jy", 1.0)
    g.add(JR, "jr", 1.0, ["jy"])
    g.add(JQ, "jq", 1.0, ["jr"])
    g.add(JC, "jc", 1.0, ["jq"])
    g.final(JF, ["jc"])
    params = [
        # compression
        F("quality", "Compression Quality", 35, 1, 100),
        E("subsampling", "Chroma Subsampling", ["4:4:4", "4:2:2", "4:2:0", "4:1:1"], 2),
        I("pixelScale", "Pixel Scale", 1, 1, 8),
        F("chromaGain", "Chroma Gain (%)", 100, 0, 300),
        # quantisation table damage
        B("qtcEnable", "Edit Quantization Table", False),
        I("qtcPosition", "QTC Position (zig-zag)", 0, 0, 63),
        F("qtcValue", "QTC Value", 255, 1, 255),
        I("brokenBytes", "Broken Bytes", 0, 0, 64),
        F("brokenMax", "Broken Bytes Max Value", 255, 1, 255),
        E("qtTarget", "Table", ["Luma And Chroma", "Luma", "Chroma"], 0),
        # bitstream damage
        I("errorCount", "Stream Errors", 6, 0, 64),
        F("errorBias", "Error Position Bias", 1, 0.2, 5),
        F("dcAmount", "DC Drift", 6, 0, 60),
        F("chromaDamage", "Chroma Drift (%)", 150, 0, 400),
        F("shiftChance", "Desync Chance (%)", 50, 0, 100),
        F("shiftMax", "Desync Shift (blocks)", 6, 0, 120),
        F("acGarbage", "AC Garbage (%)", 40, 0, 100),
        F("acGarbageSize", "AC Garbage Size", 12, 0, 200),
        F("acGarbageReach", "AC Garbage Reach (%)", 60, 0, 100),
        F("streakBlocks", "Garbage Streak (blocks)", 6, 1, 400),
        I("restartRows", "Restart Interval (block rows, 0 = none)", 0, 0, 64),
        F("truncateAt", "Truncate At (%)", 100, 0, 100),
        B("overflow", "Overflow Wrap", False),
        # time
        F("animateRate", "Re-break Per Second", 0, 0, 30),
        I("seed", "Random Seed", 1, 0, 9999),
        B("alphaMode", "Opaque Output", False),
        F("mixAmount", "Mix (%)", 100, 0, 100),
    ]
    presets = [
        {"name": "Classic Broken JPEG", "set": {}},
        {"name": "Low Quality Only", "set": {"quality": 8, "errorCount": 0}},
        {"name": "Colour Band Drift", "set": {"errorCount": 10, "dcAmount": 14, "shiftChance": 0, "acGarbage": 10}},
        {"name": "Desync Slide", "set": {"errorCount": 8, "shiftChance": 100, "shiftMax": 40, "dcAmount": 3}},
        {"name": "Garbage Stripes", "set": {"errorCount": 12, "acGarbage": 90, "acGarbageSize": 40,
                                              "streakBlocks": 30, "dcAmount": 2}},
        {"name": "Quant Table Hit", "set": {"errorCount": 0, "qtcEnable": True, "qtcPosition": 2, "qtcValue": 255,
                                              "quality": 60}},
        {"name": "Broken Bytes Mosaic", "set": {"errorCount": 0, "brokenBytes": 12, "brokenMax": 160}},
        {"name": "Neon Overflow", "set": {"overflow": True, "errorCount": 10, "dcAmount": 20, "chromaDamage": 300}},
        {"name": "Truncated File", "set": {"truncateAt": 62, "errorCount": 3}},
        {"name": "Chunky Blocks", "set": {"pixelScale": 4, "quality": 15, "errorCount": 8}},
        {"name": "Restart Markers", "set": {"restartRows": 4, "errorCount": 20, "dcAmount": 18}},
        {"name": "Animated Corruption", "set": {"animateRate": 8, "errorCount": 10}},
    ]
    return fx("zb-jpeg-glitch", "JPEG Glitch", "JPEG Glitch", "Stylize",
              "Real JPEG round trip with a broken decoder: JFIF YCbCr, 4:4:4 / 4:2:2 / 4:2:0 / 4:1:1 chroma"
              " subsampling, separable 8 x 8 DCT, quality-scaled standard quantisation tables. Damage: an edited"
              " quantisation table entry (zig-zag position and value) and random broken bytes in the decoder table;"
              " stream errors that drift the DC until the next restart marker, desync the block scan sideways and"
              " decode garbage AC coefficients; file truncation to grey; 8-bit overflow wrap. Pixel scale for chunky"
              " blocks, re-break rate for animated corruption.",
              params, g.passes, presets=presets)


EFFECTS = [jpeg_glitch()]
