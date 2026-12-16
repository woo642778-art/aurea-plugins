"""PX text tools: TextBox and Text Delay (independent counterparts of two Plugin Everything tools).

Both are built on one text segmentation engine (seg_passes) that reads the alpha of the rendered text layer and
writes small lookup textures, all at 1/2 resolution:

  sgA   coverage of each texel (max alpha of its 2 x 2 render pixels against a threshold)
  sgR1  row reduction in blocks of 32 texels (any covered, min x, max x)
  sgR2  per row: any covered, min x, max x (texel x = 0 only)
  sgL   per row: the text line (band of covered rows, merged across small gaps) at or below (x = 0) and at or above
        (x = 1) the row: lowest row, highest row, min x, max x
  sgC   per line (on its lowest row): which columns hold ink anywhere in the line
  sgS   per line: for each column, the word at or left of it and the word at or right of it (word = ink columns
        merged across gaps smaller than Word Gap x line height)
  sgK   per line: for each ink column, its character (columns merged across Character Gap), the character index
        and the word index within the line
  sgO   per row: line index (top to bottom), characters and words before this line (x = 0); totals and the tallest
        line (x = 1); the bounding box of all the text (x = 2)

The engine needs no access to the text engine: any layer works (text, shape, image with alpha). Characters that
touch (script fonts, negative tracking) count as one, and a dot over i / j belongs to its stem because columns are
merged over the whole line height.
"""
from lib import F, I, A, PT, C, B, E, LI, vis
from px_common import G, PX, fx

SEG = PX + r"""
// ---- PX text segmentation (shared) ----
float sg_alpha(vec2 uv) {
    if (textLayer_connected) {
        vec2 q_l = aurea_layer_uv(uv);
        if (q_l.x < 0.0 || q_l.y < 0.0 || q_l.x > 1.0 || q_l.y > 1.0) return 0.0;
        return texture(textLayer, q_l).a;
    }
    return texture(aurea_source, uv).a;
}
// true when texel y grows downwards in the layer (lines above have smaller texel y)
bool sg_down() { return px_px(vec2(0.5, 0.75)).y > px_px(vec2(0.5, 0.25)).y; }
"""

SG_A = SEG + r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_h = aurea.resolution.zw * 0.25;
    float q_a = max(max(sg_alpha(uv + vec2(-q_h.x, -q_h.y)), sg_alpha(uv + vec2(q_h.x, -q_h.y))),
                    max(sg_alpha(uv + vec2(-q_h.x, q_h.y)), sg_alpha(uv + q_h)));
    return vec4(q_a > alphaThreshold * 0.01 ? 1.0 : 0.0, q_a, 0.0, 0.0);
}
"""

SG_R1 = SEG + r"""
vec4 aurea_main(vec2 uv) {
    ivec2 q_c = ivec2(gl_FragCoord.xy);
    ivec2 q_sz = textureSize(sgA, 0);
    if (q_c.x * 32 >= q_sz.x) return vec4(0.0, 3.0e4, -1.0, 0.0);
    float q_any = 0.0, q_mn = 3.0e4, q_mx = -1.0;
    for (int q_i = 0; q_i < 32; ++q_i) {
        int q_x = q_c.x * 32 + q_i;
        if (q_x >= q_sz.x) break;
        if (texelFetch(sgA, ivec2(q_x, q_c.y), 0).x > 0.5) { q_any = 1.0; q_mn = min(q_mn, float(q_x)); q_mx = max(q_mx, float(q_x)); }
    }
    return vec4(q_any, q_mn, q_mx, 0.0);
}
"""

SG_R2 = SEG + r"""
vec4 aurea_main(vec2 uv) {
    ivec2 q_c = ivec2(gl_FragCoord.xy);
    if (q_c.x != 0) return vec4(0.0, 3.0e4, -1.0, 0.0);
    ivec2 q_sz = textureSize(sgR1, 0);
    int q_n = (q_sz.x + 31) / 32;
    float q_any = 0.0, q_mn = 3.0e4, q_mx = -1.0;
    for (int q_i = 0; q_i < 96; ++q_i) {
        if (q_i >= q_n) break;
        vec4 q_r = texelFetch(sgR1, ivec2(q_i, q_c.y), 0);
        if (q_r.x > 0.5) { q_any = 1.0; q_mn = min(q_mn, q_r.y); q_mx = max(q_mx, q_r.z); }
    }
    return vec4(q_any, q_mn, q_mx, 0.0);
}
"""

SG_L = SEG + r"""
int sg_H;
bool sg_row(int q_r) { return q_r >= 0 && q_r < sg_H && texelFetch(sgR2, ivec2(0, q_r), 0).x > 0.5; }
vec4 sg_band(int q_y, int q_tol) {
    int q_lo = q_y, q_hi = q_y, q_gap = 0;
    for (int q_i = 1; q_i < 1400; ++q_i) {
        int q_r = q_y - q_i;
        if (q_r < 0) break;
        if (sg_row(q_r)) { q_lo = q_r; q_gap = 0; } else { q_gap++; if (q_gap > q_tol) break; }
    }
    q_gap = 0;
    for (int q_i = 1; q_i < 1400; ++q_i) {
        int q_r = q_y + q_i;
        if (q_r >= sg_H) break;
        if (sg_row(q_r)) { q_hi = q_r; q_gap = 0; } else { q_gap++; if (q_gap > q_tol) break; }
    }
    float q_mn = 3.0e4, q_mx = -1.0;
    for (int q_i = 0; q_i < 1400; ++q_i) {
        int q_r = q_lo + q_i;
        if (q_r > q_hi) break;
        vec4 q_R = texelFetch(sgR2, ivec2(0, q_r), 0);
        if (q_R.x > 0.5) { q_mn = min(q_mn, q_R.y); q_mx = max(q_mx, q_R.z); }
    }
    return vec4(float(q_lo), float(q_hi), q_mn, q_mx);
}
vec4 aurea_main(vec2 uv) {
    ivec2 q_c = ivec2(gl_FragCoord.xy);
    if (q_c.x > 1) return vec4(-1.0);
    sg_H = textureSize(sgR2, 0).y;
    int q_tol = int(max(lineMerge * aurea.layer.z, 0.0) + 0.5);
    int q_dir = q_c.x == 0 ? -1 : 1;
    for (int q_i = 0; q_i < 2800; ++q_i) {
        int q_r = q_c.y + q_dir * q_i;
        if (q_r < 0 || q_r >= sg_H) break;
        if (sg_row(q_r)) return sg_band(q_r, q_tol);
    }
    return vec4(-1.0);
}
"""

SG_C = SEG + r"""
vec4 aurea_main(vec2 uv) {
    ivec2 q_c = ivec2(gl_FragCoord.xy);
    vec4 q_b = texelFetch(sgL, ivec2(0, q_c.y), 0);
    if (q_b.x < 0.0 || int(q_b.x) != q_c.y) return vec4(0.0);
    float q_cov = 0.0;
    for (int q_i = 0; q_i < 1400; ++q_i) {
        int q_r = int(q_b.x) + q_i;
        if (q_r > int(q_b.y)) break;
        if (texelFetch(sgA, ivec2(q_c.x, q_r), 0).x > 0.5) { q_cov = 1.0; break; }
    }
    return vec4(q_cov, 0.0, 0.0, 0.0);
}
"""

SG_COL = r"""
int sg_W; int sg_row0;
bool sg_col(int q_x) { return q_x >= 0 && q_x < sg_W && texelFetch(sgC, ivec2(q_x, sg_row0), 0).x > 0.5; }
// cluster of ink columns containing q_x, merged across gaps of up to q_tol empty columns
vec2 sg_cluster(int q_x, int q_tol) {
    int q_a = q_x, q_b = q_x, q_gap = 0;
    for (int q_i = 1; q_i < 2400; ++q_i) {
        int q_r = q_x - q_i;
        if (q_r < 0) break;
        if (sg_col(q_r)) { q_a = q_r; q_gap = 0; } else { q_gap++; if (q_gap > q_tol) break; }
    }
    q_gap = 0;
    for (int q_i = 1; q_i < 2400; ++q_i) {
        int q_r = q_x + q_i;
        if (q_r >= sg_W) break;
        if (sg_col(q_r)) { q_b = q_r; q_gap = 0; } else { q_gap++; if (q_gap > q_tol) break; }
    }
    return vec2(float(q_a), float(q_b));
}
"""

SG_S = SEG + SG_COL + r"""
vec4 aurea_main(vec2 uv) {
    ivec2 q_c = ivec2(gl_FragCoord.xy);
    vec4 q_b = texelFetch(sgL, ivec2(0, q_c.y), 0);
    if (q_b.x < 0.0 || int(q_b.x) != q_c.y) return vec4(-1.0);
    sg_W = textureSize(sgC, 0).x; sg_row0 = q_c.y;
    int q_tol = int(max(wordGap * 0.01 * (q_b.y - q_b.x + 1.0), 1.0) + 0.5);
    vec2 q_L = vec2(-1.0), q_R = vec2(-1.0);
    for (int q_i = 0; q_i < 2400; ++q_i) {
        int q_x = q_c.x - q_i;
        if (q_x < 0) break;
        if (sg_col(q_x)) { q_L = sg_cluster(q_x, q_tol); break; }
    }
    for (int q_i = 0; q_i < 2400; ++q_i) {
        int q_x = q_c.x + q_i;
        if (q_x >= sg_W) break;
        if (sg_col(q_x)) { q_R = sg_cluster(q_x, q_tol); break; }
    }
    return vec4(q_L, q_R);
}
"""

SG_K = SEG + SG_COL + r"""
vec4 aurea_main(vec2 uv) {
    ivec2 q_c = ivec2(gl_FragCoord.xy);
    vec4 q_b = texelFetch(sgL, ivec2(0, q_c.y), 0);
    if (q_b.x < 0.0 || int(q_b.x) != q_c.y) return vec4(-1.0);
    sg_W = textureSize(sgC, 0).x; sg_row0 = q_c.y;
    if (!sg_col(q_c.x)) return vec4(-1.0);
    int q_ct = int(max(charGap * aurea.layer.z, 0.0) + 0.5);
    int q_wt = int(max(wordGap * 0.01 * (q_b.y - q_b.x + 1.0), 1.0) + 0.5);
    vec2 q_ch = sg_cluster(q_c.x, q_ct);
    // count character starts and word starts left of this character / its word
    vec4 q_w = texelFetch(sgS, q_c, 0);
    float q_ws = q_w.x;
    float q_nc = 0.0, q_nw = 0.0;
    int q_gc = 100000, q_gw = 100000;
    int q_x0 = int(q_b.z), q_x1 = int(q_ch.x);
    for (int q_i = 0; q_i < 2400; ++q_i) {
        int q_x = q_x0 + q_i;
        if (q_x >= q_x1) break;
        if (sg_col(q_x)) {
            if (q_gc > q_ct) q_nc += 1.0;
            if (q_gw > q_wt && float(q_x) < q_ws) q_nw += 1.0;
            q_gc = 0; q_gw = 0;
        } else { q_gc++; q_gw++; }
    }
    return vec4(q_ch, q_nc, q_nw);
}
"""

SG_O = SEG + r"""
vec4 aurea_main(vec2 uv) {
    ivec2 q_c = ivec2(gl_FragCoord.xy);
    if (q_c.x > 2) return vec4(0.0);
    int q_H = textureSize(sgL, 0).y;
    bool q_dn = sg_down();
    vec4 q_me = texelFetch(sgL, ivec2(0, q_c.y), 0);
    bool q_in = q_me.x >= 0.0 && float(q_c.y) >= q_me.x && float(q_c.y) <= q_me.y;
    float q_li = 0.0, q_co = 0.0, q_wo = 0.0;
    float q_nl = 0.0, q_nc = 0.0, q_nw = 0.0, q_mh = 0.0;
    vec4 q_bb = vec4(3.0e4, -1.0, 3.0e4, -1.0);
    for (int q_r = 0; q_r < 2800; ++q_r) {
        if (q_r >= q_H) break;
        vec4 q_b = texelFetch(sgL, ivec2(0, q_r), 0);
        if (q_b.x < 0.0 || int(q_b.x) != q_r) continue;
        vec4 q_k = texelFetch(sgK, ivec2(int(q_b.w), q_r), 0);
        float q_cn = q_k.z + 1.0, q_wn = q_k.w + 1.0;
        q_nl += 1.0; q_nc += q_cn; q_nw += q_wn; q_mh = max(q_mh, q_b.y - q_b.x + 1.0);
        q_bb = vec4(min(q_bb.x, q_b.z), max(q_bb.y, q_b.w), min(q_bb.z, q_b.x), max(q_bb.w, q_b.y));
        if (q_in) {
            bool q_above = q_dn ? q_b.x < q_me.x : q_b.y > q_me.y;
            if (q_above) { q_li += 1.0; q_co += q_cn; q_wo += q_wn; }
        }
    }
    if (q_c.x == 0) return q_in ? vec4(q_li, q_co, q_wo, 1.0) : vec4(-1.0);
    if (q_c.x == 1) return vec4(q_nl, q_nc, q_nw, q_mh);
    return q_bb;
}
"""

# lookups for the drawing passes (need sgL, sgS, sgK, sgO as inputs)
SG_LOOK = r"""
vec2 sg_size() { return vec2(textureSize(sgL, 0)); }
ivec2 sg_tex(vec2 uv) { return ivec2(clamp(floor(uv * sg_size()), vec2(0.0), sg_size() - 1.0)); }
// layer px rectangle (x0, y0, x1, y1) of texel columns c0..c1 and rows r0..r1
vec4 sg_rect(float q_c0, float q_c1, float q_r0, float q_r1) {
    vec2 q_a = px_px(vec2(q_c0, q_r0) / sg_size()), q_b = px_px(vec2(q_c1 + 1.0, q_r1 + 1.0) / sg_size());
    return vec4(min(q_a, q_b), max(q_a, q_b));
}
"""


def seg_passes(g):
    g.add(SG_A, "sgA", 0.5)
    g.add(SG_R1, "sgR1", 0.5, ["sgA"])
    g.add(SG_R2, "sgR2", 0.5, ["sgR1"])
    g.add(SG_L, "sgL", 0.5, ["sgR2"])
    g.add(SG_C, "sgC", 0.5, ["sgL", "sgA"])
    g.add(SG_S, "sgS", 0.5, ["sgL", "sgC"])
    g.add(SG_K, "sgK", 0.5, ["sgL", "sgC", "sgS"])
    g.add(SG_O, "sgO", 0.5, ["sgL", "sgK"])


def seg_params():
    return [
        F("alphaThreshold", "Alpha Threshold", 10, 1, 99),
        F("lineMerge", "Line Merge Gap", 6, 0, 100),
        F("wordGap", "Word Gap (% of line)", 22, 2, 200),
        F("charGap", "Character Merge Gap", 0, 0, 40),
        LI("textLayer", "Text Layer (optional)"),
    ]


EASE = r"""
float px_ease(float q_t, int q_m) {
    q_t = clamp(q_t, 0.0, 1.0);
    if (q_m == 0) return q_t;
    if (q_m == 1) return 1.0 - pow(1.0 - q_t, 3.0);
    if (q_m == 2) return q_t < 0.5 ? 4.0 * q_t * q_t * q_t : 1.0 - pow(-2.0 * q_t + 2.0, 3.0) * 0.5;
    if (q_m == 3) { float q_c1 = 1.70158, q_c3 = q_c1 + 1.0; float q_u = q_t - 1.0; return 1.0 + q_c3 * q_u * q_u * q_u + q_c1 * q_u * q_u; }
    if (q_m == 4) { if (q_t <= 0.0 || q_t >= 1.0) return q_t; return pow(2.0, -10.0 * q_t) * sin((q_t * 10.0 - 0.75) * 2.0943951) + 1.0; }
    // bounce out
    float q_n = 7.5625, q_d = 2.75;
    if (q_t < 1.0 / q_d) return q_n * q_t * q_t;
    if (q_t < 2.0 / q_d) { q_t -= 1.5 / q_d; return q_n * q_t * q_t + 0.75; }
    if (q_t < 2.5 / q_d) { q_t -= 2.25 / q_d; return q_n * q_t * q_t + 0.9375; }
    q_t -= 2.625 / q_d; return q_n * q_t * q_t + 0.984375;
}
"""
EASES = ["Linear", "Ease Out", "Ease In Out", "Back", "Elastic", "Bounce"]

# --------------------------------------------------------------------------------------------------- TextBox
TB_FINAL = SEG + SG_LOOK + EASE + r"""
const float TB_PI = 3.14159265;
float tb_maxH;
float tb_aa() { return 0.75 / aurea.layer.z; }
// rounded-rectangle perimeter position (clockwise from the top centre, y down), radius r
float tb_perim(vec2 q_p, vec2 q_h, float q_r, out float q_P) {
    float q_a = max(q_h.x - q_r, 0.0), q_b = max(q_h.y - q_r, 0.0);
    float q_q = q_r * TB_PI * 0.5;
    q_P = 4.0 * q_a + 4.0 * q_b + 4.0 * q_q;
    vec2 q_c = clamp(q_p, -vec2(q_a, q_b), vec2(q_a, q_b));
    vec2 q_d = q_p - q_c;
    if (q_d.x == 0.0 && q_d.y == 0.0) {           // inside the inner rectangle: nearest straight edge
        if (q_a - abs(q_p.x) < q_b - abs(q_p.y)) q_d.x = sign(q_p.x) + 1e-6; else q_d.y = sign(q_p.y) + 1e-6;
    }
    if (q_d.x > 0.0 && q_d.y < 0.0) return q_a + q_r * (atan(q_d.y, q_d.x) + TB_PI * 0.5);
    if (q_d.x > 0.0 && q_d.y > 0.0) return q_a + q_q + 2.0 * q_b + q_r * atan(q_d.y, q_d.x);
    if (q_d.x < 0.0 && q_d.y > 0.0) return 3.0 * q_a + 2.0 * q_q + 2.0 * q_b + q_r * (atan(q_d.y, q_d.x) - TB_PI * 0.5);
    if (q_d.x < 0.0 && q_d.y < 0.0) return 3.0 * q_a + 3.0 * q_q + 4.0 * q_b + q_r * (atan(q_d.y, q_d.x) + TB_PI);
    if (q_d.y < 0.0) return q_p.x >= 0.0 ? q_p.x : q_P + q_p.x;
    if (q_d.x > 0.0) return q_a + q_q + (q_p.y + q_b);
    if (q_d.y > 0.0) return q_a + 2.0 * q_q + 2.0 * q_b + (q_a - q_p.x);
    return 3.0 * q_a + 3.0 * q_q + 2.0 * q_b + (q_b - q_p.y);
}
float tb_round(vec2 q_q, vec2 q_h, vec4 q_r) {     // q_r: TL, TR, BR, BL (y down)
    float q_rr = q_q.x < 0.0 ? (q_q.y < 0.0 ? q_r.x : q_r.w) : (q_q.y < 0.0 ? q_r.y : q_r.z);
    q_rr = min(q_rr, min(q_h.x, q_h.y));
    vec2 q_d = abs(q_q) - q_h + q_rr;
    return length(max(q_d, 0.0)) + min(max(q_d.x, q_d.y), 0.0) - q_rr;
}
float tb_ellipse(vec2 q_q, vec2 q_h) {
    float q_k0 = length(q_q / q_h), q_k1 = length(q_q / (q_h * q_h));
    return q_k1 > 1e-6 ? q_k0 * (q_k0 - 1.0) / q_k1 : -min(q_h.x, q_h.y);
}
// premultiplied box colour (rgb, a) and shadow alpha for one text box
void tb_box(vec2 q_p, vec4 q_rect, float q_idx, float q_n, inout vec4 q_acc, inout float q_sh) {
    if (q_rect.z < q_rect.x) return;
    float q_y0 = q_rect.y, q_y1 = q_rect.w;
    int q_hm = int(heightMode + 0.5);
    if (q_hm > 0 && boxMode > 0.5) {         // line height applies to line / word boxes, not to the whole block
        float q_H = q_hm == 1 ? tb_maxH : fixedHeight;
        int q_va = int(vAlign + 0.5);
        if (q_va == 0) q_y1 = q_y0 + q_H; else if (q_va == 2) q_y0 = q_y1 - q_H;
        else { float q_m = 0.5 * (q_y0 + q_y1); q_y0 = q_m - 0.5 * q_H; q_y1 = q_m + 0.5 * q_H; }
    }
    vec2 q_lo = vec2(q_rect.x - padLeft, q_y0 - padTop), q_hi = vec2(q_rect.z + padRight, q_y1 + padBottom);
    if (q_hi.x - q_lo.x < minWidth) { float q_m = 0.5 * (q_lo.x + q_hi.x); q_lo.x = q_m - 0.5 * minWidth; q_hi.x = q_m + 0.5 * minWidth; }
    vec2 q_c = 0.5 * (q_lo + q_hi) + vec2(offsetX, offsetY);
    vec2 q_h = 0.5 * (q_hi - q_lo) * boxScale * 0.01;
    // animation: per box progress with stagger by line / word index
    float q_st = clamp(stagger * 0.01, 0.0, 0.95);
    float q_key = q_n > 1.0 ? q_idx / (q_n - 1.0) : 0.0;
    if ((staggerReverse > 0.5)) q_key = 1.0 - q_key;
    float q_lp = px_ease(clamp((reveal * 0.01 - q_key * q_st) / (1.0 - q_st), 0.0, 1.0), int(revealEase + 0.5));
    int q_rm = int(revealMode + 0.5);
    float q_op = 1.0, q_trim = 1.0, q_fillk = 1.0;
    float q_wipe = 2.0;
    if (q_rm == 1) { float q_w = q_h.x * q_lp; q_c.x += -(q_h.x - q_w); q_h.x = q_w; }
    else if (q_rm == 2) q_h.x *= q_lp;
    else if (q_rm == 3) { float q_w = q_h.x * q_lp; q_c.x += (q_h.x - q_w); q_h.x = q_w; }
    else if (q_rm == 4) q_h.y *= q_lp;
    else if (q_rm == 5) q_h *= q_lp;
    else if (q_rm == 6) q_wipe = q_lp;
    else if (q_rm == 7) q_op = q_lp;
    else if (q_rm == 8) { q_trim = clamp(q_lp * 2.0, 0.0, 1.0); q_fillk = clamp(q_lp * 2.0 - 1.0, 0.0, 1.0); }
    if (q_h.x <= 0.01 || q_h.y <= 0.01 || q_op <= 0.0) return;
    float q_ang = boxRotation;                      // angle params arrive in radians
    float q_tk = tan(clamp(boxSkew, -1.2217, 1.2217));
    int q_sp = int(shape + 0.5);
    float q_rad = roundness;
    vec4 q_r4 = (cornersOn > 0.5) ? q_rad * 0.01 * vec4(cornerTL, cornerTR, cornerBR, cornerBL) : vec4(q_rad);
    if (q_sp == 2) q_r4 = vec4(min(q_h.x, q_h.y));
    if (q_sp == 0) q_r4 = vec4(0.0);
    vec2 q_hs = q_h;
    float q_uoff = 0.0;
    if (q_sp == 4) { q_hs.y = underlineHeight * 0.5; q_uoff = q_h.y - q_hs.y + underlineOffset; }
    float q_aa = tb_aa();
    // signed distance of the box at a point (box local frame)
    #define TB_LOCAL(P) (px_rot((P) - q_c, -q_ang) - vec2(0.0, q_uoff))
    #define TB_SKEW(Q) vec2((Q).x - (Q).y * q_tk, (Q).y)
    vec2 q_q = TB_SKEW(TB_LOCAL(q_p));
    float q_sd;
    if (q_sp == 3) q_sd = tb_ellipse(q_q, q_hs * 1.41421);
    else q_sd = tb_round(q_q, q_hs, q_r4);
    if (q_sp == 6 && roughness > 0.0) {
        float q_k = px_k();
        q_sd += (q_fbm(vec3(q_p / max(18.0 * q_k, 1.0), roughSeed), 3, 0.5, 2.0) - 0.5) * roughness * q_k;
    }
    // shadow
    if ((shadowOn > 0.5)) {
        vec2 q_so = shadowDistance * vec2(cos(shadowAngle), sin(shadowAngle));
        vec2 q_qs = TB_SKEW(TB_LOCAL(q_p - q_so));
        float q_ss = q_sp == 3 ? tb_ellipse(q_qs, q_hs * 1.41421) : tb_round(q_qs, q_hs, q_r4);
        float q_sw = max(shadowSoftness, q_aa);
        q_sh = max(q_sh, (1.0 - smoothstep(-q_sw, q_sw, q_ss)) * q_op * shadowOpacity * 0.01);
    }
    // wipe mask along the box's local x
    float q_wm = q_wipe > 1.5 ? 1.0 : 1.0 - smoothstep(-q_aa, q_aa, q_q.x - (-q_hs.x + 2.0 * q_hs.x * q_wipe));
    // fill
    vec4 q_out = vec4(0.0);
    if ((fillOn > 0.5) && q_sp != 5) {
        float q_fa = (1.0 - smoothstep(-q_aa, q_aa, q_sd)) * fillColor.a * fillOpacity * 0.01 * q_fillk;
        vec3 q_fc = fillColor.rgb;
        if ((gradientOn > 0.5)) {
            vec2 q_gd = vec2(cos(gradientAngle), sin(gradientAngle));
            float q_ext = abs(q_hs.x * q_gd.x) + abs(q_hs.y * q_gd.y);
            float q_t = clamp(dot(q_q, q_gd) / max(q_ext, 1e-3) * 0.5 + 0.5, 0.0, 1.0);
            q_fc = mix(fillColor.rgb, fillColor2.rgb, q_t);
        }
        q_out = vec4(q_fc * q_fa, q_fa);
    }
    // border (or the brackets shape)
    if ((borderOn > 0.5) || q_sp == 5) {
        float q_bw = max(borderWidth, 0.0);
        int q_al = int(borderAlign + 0.5);
        float q_mid = q_al == 0 ? -q_bw * 0.5 : (q_al == 1 ? 0.0 : q_bw * 0.5);
        float q_ba = 1.0 - smoothstep(q_bw * 0.5 - q_aa, q_bw * 0.5 + q_aa, abs(q_sd - q_mid));
        if (q_sp == 5) {   // corner brackets: keep the border near the corners only
            vec2 q_e = abs(q_q) - (q_hs - bracketLength);
            q_ba *= smoothstep(-q_aa, q_aa, min(q_e.x, q_e.y) + q_bw);
        }
        if ((borderTrimOn > 0.5) || (borderDashOn > 0.5) || q_trim < 1.0) {
            float q_P;
            float q_s = q_sp == 3 ? (atan(q_q.x, -q_q.y) / (2.0 * TB_PI) + (q_q.x < 0.0 ? 1.0 : 0.0))
                                  : tb_perim(q_q, q_hs, min(q_r4.x, min(q_hs.x, q_hs.y)), q_P) / max(q_P, 1e-3);
            if (q_sp == 3) q_P = 2.0 * TB_PI * sqrt(0.5 * (q_hs.x * q_hs.x + q_hs.y * q_hs.y) * 2.0);
            float q_u = fract(q_s - borderTrimOffset / 6.2831853 + 1.0);
            float q_ts = (borderTrimOn > 0.5) ? borderTrimStart * 0.01 : 0.0;
            float q_te = ((borderTrimOn > 0.5) ? borderTrimEnd * 0.01 : 1.0);
            q_te = q_ts + (q_te - q_ts) * q_trim;
            float q_px = q_u * q_P;
            float q_in = smoothstep(q_ts * q_P - q_aa, q_ts * q_P + q_aa, q_px) * (1.0 - smoothstep(q_te * q_P - q_aa, q_te * q_P + q_aa, q_px));
            if (q_te - q_ts >= 0.9999) q_in = 1.0;
            if ((borderDashOn > 0.5)) {
                float q_per = max(dashLength + dashGap, 1.0);
                float q_ph = mod(q_px - dashOffset, q_per);
                q_in *= 1.0 - smoothstep(dashLength - q_aa, dashLength + q_aa, q_ph);
            }
            q_ba *= q_in;
        }
        q_ba *= borderColor.a;
        q_out = vec4(borderColor.rgb * q_ba, q_ba) + q_out * (1.0 - q_ba);
    }
    q_out *= q_op * q_wm;
    q_acc = q_out + q_acc * (1.0 - q_out.a);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = textLayer_connected ? vec4(0.0) : texture(aurea_source, uv);
    vec4 q_txt = textLayer_connected ? (sg_alpha(uv) > 0.0 ? texture(textLayer, aurea_layer_uv(uv)) : vec4(0.0)) : q_src;
    vec2 q_p = px_px(uv);
    ivec2 q_t = sg_tex(uv);
    vec4 q_tot = texelFetch(sgO, ivec2(1, 0), 0);
    vec4 q_r1 = sg_rect(0.0, 0.0, 0.0, max(q_tot.w - 1.0, 0.0));
    tb_maxH = q_r1.w - q_r1.y;
    vec4 q_acc = vec4(0.0);
    float q_sh = 0.0;
    int q_md = int(boxMode + 0.5);
    if (q_tot.x > 0.0) {
        if (q_md == 0) {
            vec4 q_bb = texelFetch(sgO, ivec2(2, 0), 0);
            tb_box(q_p, sg_rect(q_bb.x, q_bb.y, q_bb.z, q_bb.w), 0.0, 1.0, q_acc, q_sh);
        } else {
            vec4 q_b0 = texelFetch(sgL, ivec2(0, q_t.y), 0), q_b1 = texelFetch(sgL, ivec2(1, q_t.y), 0);
            vec4 q_cand[4];
            q_cand[0] = q_b0;
            q_cand[1] = q_b1.x != q_b0.x ? q_b1 : vec4(-1.0);
            q_cand[2] = q_b0.x > 0.0 ? texelFetch(sgL, ivec2(0, int(q_b0.x) - 1), 0) : vec4(-1.0);
            q_cand[3] = q_b1.x >= 0.0 ? texelFetch(sgL, ivec2(1, min(int(q_b1.y) + 1, int(sg_size().y) - 1)), 0) : vec4(-1.0);
            if (q_cand[3].x == q_cand[1].x || q_cand[3].x == q_cand[0].x) q_cand[3] = vec4(-1.0);
            if (q_cand[2].x == q_cand[0].x || q_cand[2].x == q_cand[1].x) q_cand[2] = vec4(-1.0);
            // draw lines top to bottom so the lower box overlaps the upper one like stacked labels
            for (int q_k = 0; q_k < 4; ++q_k) {
                vec4 q_b = q_cand[q_k];
                if (q_b.x < 0.0) continue;
                vec4 q_o = texelFetch(sgO, ivec2(0, int(q_b.x)), 0);
                if (q_md == 1) {
                    tb_box(q_p, sg_rect(q_b.z, q_b.w, q_b.x, q_b.y), q_o.x, q_tot.x, q_acc, q_sh);
                } else if (q_k < 2) {
                    vec4 q_w = texelFetch(sgS, ivec2(q_t.x, int(q_b.x)), 0);
                    if (q_w.x >= 0.0) {
                        float q_wi = q_o.z + texelFetch(sgK, ivec2(int(q_w.x), int(q_b.x)), 0).w;
                        tb_box(q_p, sg_rect(q_w.x, q_w.y, q_b.x, q_b.y), q_wi, q_tot.z, q_acc, q_sh);
                    }
                    if (q_w.z >= 0.0 && q_w.z != q_w.x) {
                        float q_wi = q_o.z + texelFetch(sgK, ivec2(int(q_w.z), int(q_b.x)), 0).w;
                        tb_box(q_p, sg_rect(q_w.z, q_w.w, q_b.x, q_b.y), q_wi, q_tot.z, q_acc, q_sh);
                    }
                }
            }
        }
    }
    vec4 q_shc = vec4(shadowColor.rgb, 1.0) * q_sh * shadowColor.a;
    vec4 q_box = q_acc + q_shc * (1.0 - q_acc.a);
    int q_cm = int(composite + 0.5);
    vec4 q_t2 = q_txt;
    if ((textColorOn > 0.5)) q_t2 = vec4(textColor.rgb * q_txt.a, q_txt.a);
    vec4 q_o;
    if (q_cm == 0) q_o = q_t2 + q_box * (1.0 - q_t2.a);
    else if (q_cm == 1) q_o = q_box;
    else if (q_cm == 2) q_o = q_box * (1.0 - q_txt.a);
    else q_o = q_box * q_txt.a;      // box clipped to the text (fill the letters with the box look)
    if (textLayer_connected) q_o = q_o + texture(aurea_source, uv) * (1.0 - q_o.a);
    return q_o;
}
"""


def textbox():
    g = G()
    seg_passes(g)
    g.final(TB_FINAL, ["sgL", "sgS", "sgK", "sgO"])
    params = [
        E("boxMode", "Box Per", ["Whole Text", "Line", "Word"], 1),
        E("shape", "Shape", ["Rectangle", "Rounded", "Pill", "Ellipse", "Underline", "Brackets", "Highlighter"], 1),
        F("padLeft", "Padding Left", 24, -200, 1000),
        F("padRight", "Padding Right", 24, -200, 1000),
        F("padTop", "Padding Top", 12, -200, 1000),
        F("padBottom", "Padding Bottom", 12, -200, 1000),
        E("heightMode", "Line Height", ["Measured", "Uniform (tallest line)", "Fixed"], 1),
        F("fixedHeight", "Fixed Height", 80, 1, 2000),
        E("vAlign", "Vertical Align", ["Top", "Center", "Bottom"], 1),
        F("minWidth", "Minimum Width", 0, 0, 4000),
        F("offsetX", "Offset X", 0, -2000, 2000),
        F("offsetY", "Offset Y", 0, -2000, 2000),
        F("boxScale", "Box Scale", 100, 0, 400),
        A("boxRotation", "Box Rotation", 0),
        A("boxSkew", "Skew", 0, -70, 70),
        F("roundness", "Roundness", 16, 0, 1000),
        B("cornersOn", "Per-Corner Roundness", False),
        F("cornerTL", "Top Left %", 100, 0, 100),
        F("cornerTR", "Top Right %", 100, 0, 100),
        F("cornerBR", "Bottom Right %", 100, 0, 100),
        F("cornerBL", "Bottom Left %", 100, 0, 100),
        F("underlineHeight", "Underline Height", 8, 1, 400),
        F("underlineOffset", "Underline Offset", 0, -400, 400),
        F("bracketLength", "Bracket Length", 24, 1, 1000),
        F("roughness", "Marker Roughness", 10, 0, 100),
        F("roughSeed", "Marker Seed", 0, 0, 1000),
        B("fillOn", "Fill", True),
        C("fillColor", "Fill Color", "#14161C"),
        F("fillOpacity", "Fill Opacity", 100, 0, 100),
        B("gradientOn", "Gradient Fill", False),
        C("fillColor2", "Gradient Color", "#3B5BFF"),
        A("gradientAngle", "Gradient Angle", 0),
        B("borderOn", "Border", False),
        F("borderWidth", "Border Width", 4, 0, 200),
        C("borderColor", "Border Color", "#FFFFFF"),
        E("borderAlign", "Border Align", ["Inside", "Center", "Outside"], 1),
        B("borderTrimOn", "Border Trim", False),
        F("borderTrimStart", "Trim Start", 0, 0, 100),
        F("borderTrimEnd", "Trim End", 100, 0, 100),
        A("borderTrimOffset", "Trim Offset", 0),
        B("borderDashOn", "Dashes", False),
        F("dashLength", "Dash Length", 14, 1, 1000),
        F("dashGap", "Dash Gap", 8, 0, 1000),
        F("dashOffset", "Dash Offset", 0, -10000, 10000),
        B("shadowOn", "Shadow", False),
        C("shadowColor", "Shadow Color", "#000000"),
        F("shadowOpacity", "Shadow Opacity", 50, 0, 100),
        F("shadowDistance", "Shadow Distance", 10, 0, 500),
        A("shadowAngle", "Shadow Angle", 60),
        F("shadowSoftness", "Shadow Softness", 12, 0, 300),
        E("revealMode", "Animate", ["None", "Scale X from Left", "Scale X from Center", "Scale X from Right",
                                    "Scale Y", "Scale Both", "Wipe", "Fade", "Border then Fill"], 0),
        F("reveal", "Animation Progress", 100, 0, 100),
        F("stagger", "Stagger", 30, 0, 95),
        B("staggerReverse", "Reverse Order", False),
        E("revealEase", "Easing", EASES, 1),
        E("composite", "Composite", ["Box Behind Text", "Box Only", "Knock Out Text", "Box Inside Text"], 0),
        B("textColorOn", "Recolor Text", False),
        C("textColor", "Text Color", "#FFFFFF"),
    ] + seg_params()
    gates = {"fixedHeight": ("heightMode", 2), "cornerTL": ("cornersOn", True), "cornerTR": ("cornersOn", True),
             "cornerBR": ("cornersOn", True), "cornerBL": ("cornersOn", True), "underlineHeight": ("shape", 4),
             "underlineOffset": ("shape", 4), "bracketLength": ("shape", 5), "roughness": ("shape", 6),
             "roughSeed": ("shape", 6), "fillColor2": ("gradientOn", True), "gradientAngle": ("gradientOn", True),
             "borderWidth": ("borderOn", True), "borderColor": ("borderOn", True), "borderAlign": ("borderOn", True),
             "borderTrimStart": ("borderTrimOn", True), "borderTrimEnd": ("borderTrimOn", True),
             "borderTrimOffset": ("borderTrimOn", True), "dashLength": ("borderDashOn", True),
             "dashGap": ("borderDashOn", True), "dashOffset": ("borderDashOn", True),
             "shadowColor": ("shadowOn", True), "shadowOpacity": ("shadowOn", True),
             "shadowDistance": ("shadowOn", True), "shadowAngle": ("shadowOn", True),
             "shadowSoftness": ("shadowOn", True), "textColor": ("textColorOn", True)}
    params = [vis(q, *gates[q["id"]]) if q["id"] in gates else q for q in params]
    presets = [
        {"name": "Lower Third Bars", "set": {"boxMode": 1, "shape": 0, "fillColor": "#E8312F", "padLeft": 30,
                                             "padRight": 30, "revealMode": 1, "reveal": 100, "stagger": 40}},
        {"name": "Pill Tags", "set": {"boxMode": 2, "shape": 2, "fillColor": "#FFFFFF", "textColorOn": True,
                                      "textColor": "#111111", "padLeft": 18, "padRight": 18, "padTop": 8, "padBottom": 8}},
        {"name": "Outline Frame", "set": {"boxMode": 0, "shape": 1, "fillOn": False, "borderOn": True,
                                          "borderWidth": 5, "padLeft": 50, "padRight": 50, "padTop": 30, "padBottom": 30}},
        {"name": "Draw Border then Fill", "set": {"boxMode": 0, "shape": 1, "borderOn": True, "borderWidth": 4,
                                                  "revealMode": 8, "reveal": 75, "fillColor": "#1D2B64"}},
        {"name": "Highlighter", "set": {"boxMode": 1, "shape": 6, "fillColor": "#FFE14D", "fillOpacity": 85,
                                        "boxSkew": -8, "roughness": 14, "padTop": 2, "padBottom": 2,
                                        "textColorOn": True, "textColor": "#151515"}},
        {"name": "Underline Swipe", "set": {"boxMode": 1, "shape": 4, "fillColor": "#3AE0FF", "underlineHeight": 10,
                                            "underlineOffset": 6, "revealMode": 1, "reveal": 100}},
        {"name": "Corner Brackets", "set": {"boxMode": 0, "shape": 5, "borderWidth": 4, "bracketLength": 30,
                                            "padLeft": 40, "padRight": 40, "padTop": 24, "padBottom": 24}},
        {"name": "Gradient Card Shadow", "set": {"boxMode": 0, "shape": 1, "roundness": 28, "gradientOn": True,
                                                 "fillColor": "#7A2CFF", "fillColor2": "#FF5A8A", "gradientAngle": 30,
                                                 "shadowOn": True, "shadowDistance": 18, "shadowSoftness": 30,
                                                 "padLeft": 60, "padRight": 60, "padTop": 36, "padBottom": 36}},
        {"name": "Dashed Ticket", "set": {"boxMode": 0, "shape": 1, "fillOn": False, "borderOn": True,
                                          "borderDashOn": True, "borderWidth": 3, "dashLength": 12, "dashGap": 8}},
    ]
    return fx("text-box", "PX TextBox 2", "TextBox 2", "Text",
              "Automatic boxes behind text: the text is segmented into lines and words from its alpha (no text"
              " engine access needed), then each line, word or the whole block gets a box: rectangle, rounded with"
              " per-corner radii, pill, ellipse, underline, corner brackets or rough marker; per-side padding,"
              " measured / uniform / fixed line height, offset, scale, rotation, skew; gradient fill; border with"
              " align, trim and dashes along the exact perimeter; soft shadow; staggered scale / wipe / fade /"
              " border-then-fill animation with easing; behind, box only, knockout or clipped compositing.",
              params, g.passes, presets=presets, margin=300)


# ------------------------------------------------------------------------------------------------ Text Delay
TD_N = 2048
TD_RECORD = [("tdHA", "vec4(positionX, positionY, scale, rotation)"),
             ("tdHB", "vec4(opacity, skew, blur, tracking)"),
             ("tdHC", "vec4(scaleX, scaleY, colorAmount, hueShift)")]

TD_COMP = f"""
// ring buffer of this effect's own animated transform values, one slot per simulation step; element 0 holds the
// current step so the drawing passes can look up the value a character had N steps ago
const uint TD_N = {TD_N}u;
void aurea_compute(uint index) {{
    uint q_step = uint(AUREA_SIM_STEP);
    uint q_slot = 1u + q_step % (TD_N - 1u);
""" + "\n".join(f"""    {{
        vec4 q_v = {expr};
        if (index == 0u) aurea_store_{b}(index, vec4(float(q_step), 0.0, 0.0, 0.0));
        else if (AUREA_SIM_RESET || index == q_slot) aurea_store_{b}(index, q_v);
        else aurea_store_{b}(index, aurea_load_{b}(index));
    }}""" for b, expr in TD_RECORD) + "\n}\n"

TD_COMMON = SEG + EASE + f"""
const float TD_N = {float(TD_N)};
const int TD_BW = 256;          // characters per row of the lookup tables
""" + r"""
// transform values as recorded `q_df` frames ago (fractional), or the current ones without the simulation
void td_hist(float q_df, out vec4 q_a, out vec4 q_b, out vec4 q_c) {
    q_a = vec4(positionX, positionY, scale, rotation);
    q_b = vec4(opacity, skew, blur, tracking);
    q_c = vec4(scaleX, scaleY, colorAmount, hueShift);
#if AUREA_COMPUTE_VALID
    float q_S = aurea_load_tdHA(0u).x;
    float q_t = max(q_S - clamp(q_df, 0.0, TD_N - 3.0), 0.0);
    float q_i = floor(q_t), q_f = q_t - q_i;
    float q_j = min(q_i + 1.0, q_S);
    uint q_s0 = 1u + uint(mod(q_i, TD_N - 1.0)), q_s1 = 1u + uint(mod(q_j, TD_N - 1.0));
    q_a = mix(aurea_load_tdHA(q_s0), aurea_load_tdHA(q_s1), q_f);
    q_b = mix(aurea_load_tdHB(q_s0), aurea_load_tdHB(q_s1), q_f);
    q_c = mix(aurea_load_tdHC(q_s0), aurea_load_tdHC(q_s1), q_f);
#endif
}
ivec2 td_lut(int q_i, int q_rows, int q_k) { return ivec2(q_i % TD_BW, (q_i / TD_BW) * q_rows + q_k); }
"""

# character table: row 0 = rest rectangle in segmentation texels (c0, c1, r0, r1);
# row 1 = (line index, global word index, character index in line, characters in line)
TD_G = TD_COMMON + r"""
vec4 aurea_main(vec2 uv) {
    ivec2 q_c = ivec2(gl_FragCoord.xy);
    int q_k = q_c.y % 2;
    int q_i = (q_c.y / 2) * TD_BW + q_c.x;
    if (q_c.x >= TD_BW) return vec4(-1.0);
    vec4 q_tot = texelFetch(sgO, ivec2(1, 0), 0);
    if (float(q_i) >= q_tot.y) return vec4(-1.0);
    int q_H = textureSize(sgL, 0).y, q_W = textureSize(sgL, 0).x;
    for (int q_r = 0; q_r < 2800; ++q_r) {
        if (q_r >= q_H) break;
        vec4 q_b = texelFetch(sgL, ivec2(0, q_r), 0);
        if (q_b.x < 0.0 || int(q_b.x) != q_r) continue;
        vec4 q_o = texelFetch(sgO, ivec2(0, q_r), 0);
        float q_n = texelFetch(sgK, ivec2(int(q_b.w), q_r), 0).z + 1.0;
        float q_loc = float(q_i) - q_o.y;
        if (q_loc < 0.0 || q_loc >= q_n) continue;
        for (int q_x = 0; q_x < 2800; ++q_x) {
            int q_xx = int(q_b.z) + q_x;
            if (q_xx > int(q_b.w) || q_xx >= q_W) break;
            vec4 q_kk = texelFetch(sgK, ivec2(q_xx, q_r), 0);
            if (q_kk.x == float(q_xx) && q_kk.z == q_loc) {
                if (q_k == 0) return vec4(q_kk.x, q_kk.y, q_b.x, q_b.y);
                return vec4(q_o.x, q_o.z + q_kk.w, q_loc, q_n);
            }
        }
        break;
    }
    return vec4(-1.0);
}
"""



TD_XF = r"""
// forward transform of character data: rest point -> output point (layer px)
struct TdX { vec2 c; vec2 off; mat2 m; mat2 mi; float op; float bl; vec2 vel; float col; float hu; };
vec2 td_fwd(TdX q_x, vec2 q_p) { return q_x.c + q_x.off + q_x.m * (q_p - q_x.c); }
vec2 td_inv(TdX q_x, vec2 q_p) { return q_x.c + q_x.mi * (q_p - q_x.c - q_x.off); }
TdX td_make(vec4 q_ta, vec4 q_tb, vec4 q_tc, vec2 q_ctr) {
    TdX q_x;
    q_x.c = q_ctr;
    q_x.off = q_ta.xy;
    float q_s = q_ta.z * 0.01;
    float q_r = q_ta.w;                              // radians (angle param)
    float q_k = tan(clamp(q_tb.y, -1.3963, 1.3963));
    mat2 q_rot = mat2(cos(q_r), sin(q_r), -sin(q_r), cos(q_r));
    mat2 q_sc = mat2(q_s * q_tc.x * 0.01, 0.0, 0.0, q_s * q_tc.y * 0.01);
    mat2 q_sk = mat2(1.0, 0.0, q_k, 1.0);
    q_x.m = q_rot * q_sc * q_sk;
    float q_det = q_x.m[0][0] * q_x.m[1][1] - q_x.m[0][1] * q_x.m[1][0];
    q_x.mi = abs(q_det) > 1e-6 ? mat2(q_x.m[1][1], -q_x.m[0][1], -q_x.m[1][0], q_x.m[0][0]) / q_det : mat2(0.0);
    q_x.op = clamp(q_tb.x * 0.01, 0.0, 1.0);
    q_x.bl = max(q_tb.z, 0.0);
    q_x.col = q_tc.z * 0.01;
    q_x.hu = q_tc.w;
    return q_x;
}
"""

# per-character transform table: row 0 = (offset x, offset y, scale, rotation), row 1 = (opacity, skew, blur,
# tracking shift), row 2 = (scale x, scale y, colour, hue), row 3 = (pivot x, pivot y, velocity x, velocity y)
TD_T = TD_COMMON + SG_LOOK + TD_XF + r"""
float td_key(float q_n, float q_N, float q_u) {
    float q_t = q_N > 1.0 ? q_n / (q_N - 1.0) : 0.0;
    int q_o = int(order + 0.5);
    if (q_o == 1) q_t = 1.0 - q_t;
    else if (q_o == 2) q_t = abs(q_t - 0.5) * 2.0;
    else if (q_o == 3) q_t = 1.0 - abs(q_t - 0.5) * 2.0;
    else if (q_o == 4) q_t = q_hash3(vec3(q_n, q_u * 7.0, orderSeed)).x;
    return q_t;
}
vec4 aurea_main(vec2 uv) {
    ivec2 q_c = ivec2(gl_FragCoord.xy);
    int q_k = q_c.y % 4;
    int q_i = (q_c.y / 4) * TD_BW + q_c.x;
    if (q_c.x >= TD_BW) return vec4(0.0);
    vec4 q_tot = texelFetch(sgO, ivec2(1, 0), 0);
    if (float(q_i) >= q_tot.y) return vec4(0.0);
    vec4 q_g = texelFetch(tdG, td_lut(q_i, 2, 0), 0);
    vec4 q_in = texelFetch(tdG, td_lut(q_i, 2, 1), 0);
    if (q_g.x < 0.0) return vec4(0.0);
    // unit of the delay: character, word or line
    int q_um = int(delayBy + 0.5);
    float q_n = q_um == 0 ? float(q_i) : (q_um == 1 ? q_in.y : q_in.x);
    float q_N = q_um == 0 ? q_tot.y : (q_um == 1 ? q_tot.z : q_tot.x);
    float q_key = td_key(q_n, q_N, float(q_um));
    float q_rn = q_N > 1.0 ? q_n / (q_N - 1.0) : 0.0;
    bool q_act = q_rn >= rangeStart * 0.01 - 1e-4 && q_rn <= rangeEnd * 0.01 + 1e-4;
    float q_jit = (q_hash3(vec3(q_n, 3.0, orderSeed + 11.0)).x - 0.5) * 2.0 * randomDelay * 0.01;
    vec4 q_a, q_b, q_cc;
    vec4 q_a1, q_b1, q_c1;
    int q_mode = int(mode + 0.5);
    float q_slots = max(q_N - 1.0, 0.0);
    if (q_mode == 0) {
        // follow: the unit replays this effect's own animation, delayed by its rank
        float q_df = max(delay * (q_key * q_slots + q_jit * max(q_slots, 1.0)), 0.0);
        td_hist(q_df, q_a, q_b, q_cc);
        td_hist(q_df + 1.0, q_a1, q_b1, q_c1);
    } else {
        // sequence: each unit animates between the transform values and rest, in turn
        float q_d = clamp(unitDuration * 0.01, 0.01, 1.0);
        float q_st = clamp(q_key + q_jit * 0.5, 0.0, 1.0) * (1.0 - q_d);
        float q_p = progress * 0.01;
        float q_lp = px_ease((q_p - q_st) / q_d, int(easing + 0.5));
        float q_lp1 = px_ease((q_p - 0.02 - q_st) / q_d, int(easing + 0.5));
        float q_w = q_mode == 1 ? 1.0 - q_lp : q_lp;
        float q_w1 = q_mode == 1 ? 1.0 - q_lp1 : q_lp1;
        vec4 q_ra = vec4(0.0, 0.0, 100.0, 0.0), q_rb = vec4(100.0, 0.0, 0.0, 0.0), q_rc = vec4(100.0, 100.0, 0.0, 0.0);
        vec4 q_va = vec4(positionX, positionY, scale, rotation), q_vb = vec4(opacity, skew, blur, tracking);
        vec4 q_vc = vec4(scaleX, scaleY, colorAmount, hueShift);
        q_a = mix(q_ra, q_va, q_w); q_b = mix(q_rb, q_vb, q_w); q_cc = mix(q_rc, q_vc, q_w);
        q_a1 = mix(q_ra, q_va, q_w1); q_b1 = mix(q_rb, q_vb, q_w1); q_c1 = mix(q_rc, q_vc, q_w1);
    }
    if (!q_act) {
        q_a = vec4(0.0, 0.0, 100.0, 0.0); q_b = vec4(100.0, 0.0, 0.0, 0.0); q_cc = vec4(100.0, 100.0, 0.0, 0.0);
        q_a1 = q_a; q_b1 = q_b; q_c1 = q_cc;
    }
    // tracking spreads characters from the centre of their line
    float q_tr = (q_in.z - 0.5 * (q_in.w - 1.0)) * q_b.w;
    float q_tr1 = (q_in.z - 0.5 * (q_in.w - 1.0)) * q_b1.w;
    vec4 q_rc = sg_rect(q_g.x, q_g.y, q_g.z, q_g.w);
    int q_an = int(anchor + 0.5);
    vec2 q_ctr = vec2(0.5 * (q_rc.x + q_rc.z), q_an == 0 ? 0.5 * (q_rc.y + q_rc.w) : (q_an == 1 ? q_rc.w : q_rc.y));
    if (q_k == 0) return vec4(q_a.xy + vec2(q_tr, 0.0), q_a.zw);
    if (q_k == 1) return q_b;
    if (q_k == 2) return q_cc;
    // velocity of the pivot over the last frame (output px), for motion blur
    TdX q_x0 = td_make(vec4(q_a.xy + vec2(q_tr, 0.0), q_a.zw), q_b, q_cc, q_ctr);
    TdX q_x1 = td_make(vec4(q_a1.xy + vec2(q_tr1, 0.0), q_a1.zw), q_b1, q_c1, q_ctr);
    vec2 q_v = td_fwd(q_x0, q_rc.xy) - td_fwd(q_x1, q_rc.xy);
    vec2 q_v2 = td_fwd(q_x0, q_rc.zw) - td_fwd(q_x1, q_rc.zw);
    if (dot(q_v2, q_v2) > dot(q_v, q_v)) q_v = q_v2;
    return vec4(q_ctr, q_v);
}
"""

# tile bins: up to 4 character indices per tile texel whose transformed box overlaps the tile (skip = first
# overlapping characters to pass over, so the second table holds candidates 5..8)
def td_bin(skip):
    return TD_COMMON + SG_LOOK + TD_XF + f"""
vec4 aurea_main(vec2 uv) {{
    vec4 q_tot = texelFetch(sgO, ivec2(1, 0), 0);
    vec2 q_t0 = px_px((gl_FragCoord.xy - 0.5) * aurea.resolution.zw), q_t1 = px_px((gl_FragCoord.xy + 0.5) * aurea.resolution.zw);
    vec2 q_lo = min(q_t0, q_t1), q_hi = max(q_t0, q_t1);
    vec4 q_out = vec4(-1.0);
    int q_found = 0;
    int q_n = int(q_tot.y);
    for (int q_i = 0; q_i < 1024; ++q_i) {{
        if (q_i >= q_n) break;
        vec4 q_g = texelFetch(tdG, td_lut(q_i, 2, 0), 0);
        if (q_g.x < 0.0) continue;
        vec4 q_ta = texelFetch(tdT, td_lut(q_i, 4, 0), 0), q_tb = texelFetch(tdT, td_lut(q_i, 4, 1), 0);
        vec4 q_tc = texelFetch(tdT, td_lut(q_i, 4, 2), 0), q_td = texelFetch(tdT, td_lut(q_i, 4, 3), 0);
        if (q_tb.x <= 0.0) continue;
        TdX q_x = td_make(q_ta, q_tb, q_tc, q_td.xy);
        vec4 q_rc = sg_rect(q_g.x, q_g.y, q_g.z, q_g.w);
        vec2 q_p0 = td_fwd(q_x, q_rc.xy), q_p1 = td_fwd(q_x, q_rc.zy), q_p2 = td_fwd(q_x, q_rc.xw), q_p3 = td_fwd(q_x, q_rc.zw);
        vec2 q_bl = min(min(q_p0, q_p1), min(q_p2, q_p3)), q_bh = max(max(q_p0, q_p1), max(q_p2, q_p3));
        float q_m = q_x.bl * 2.0 + 3.0;
        vec2 q_vm = abs(q_td.zw) * shutter * 0.01 * ((motionBlur > 0.5) ? 1.0 : 0.0);
        q_bl -= q_m + q_vm; q_bh += q_m + q_vm;
        if (q_bh.x < q_lo.x || q_bl.x > q_hi.x || q_bh.y < q_lo.y || q_bl.y > q_hi.y) continue;
        if (q_found >= {skip} && q_found < {skip + 4}) q_out[q_found - {skip}] = float(q_i);
        q_found++;
        if (q_found >= {skip + 4}) break;
    }}
    return q_out;
}}"""


TD_FINAL = TD_COMMON + SG_LOOK + TD_XF + r"""
vec3 td_hue(vec3 q_c, float q_rad) {       // hue rotation about the grey axis (radians)
    float q_a = q_rad;
    vec3 q_k = vec3(0.57735);
    float q_cs = cos(q_a);
    return q_c * q_cs + cross(q_k, q_c) * sin(q_a) + q_k * dot(q_k, q_c) * (1.0 - q_cs);
}
vec4 td_tex(vec2 q_p) {
    vec2 q_uv = px_uv(q_p);
    if (textLayer_connected) {
        vec2 q_l = aurea_layer_uv(q_uv);
        if (q_l.x < 0.0 || q_l.y < 0.0 || q_l.x > 1.0 || q_l.y > 1.0) return vec4(0.0);
        return texture(textLayer, q_l);
    }
    return texture(aurea_source, q_uv);
}
vec4 aurea_main(vec2 uv) {
    vec2 q_p = px_px(uv);
    vec4 q_src = texture(aurea_source, uv);
    vec4 q_tot = texelFetch(sgO, ivec2(1, 0), 0);
    if (q_tot.y < 0.5) return textLayer_connected ? q_src : q_src;
    vec2 q_bs = vec2(textureSize(tdB1, 0));
    ivec2 q_bt = ivec2(clamp(floor(uv * q_bs), vec2(0.0), q_bs - 1.0));
    vec4 q_c1 = texelFetch(tdB1, q_bt, 0), q_c2 = texelFetch(tdB2, q_bt, 0);
    float q_cand[8];
    q_cand[0] = q_c1.x; q_cand[1] = q_c1.y; q_cand[2] = q_c1.z; q_cand[3] = q_c1.w;
    q_cand[4] = q_c2.x; q_cand[5] = q_c2.y; q_cand[6] = q_c2.z; q_cand[7] = q_c2.w;
    vec4 q_acc = vec4(0.0);
    int q_ns = (motionBlur > 0.5) ? int(clamp(mbSamples, 1.0, 16.0) + 0.5) : 1;
    for (int q_j = 0; q_j < 8; ++q_j) {
        int q_jj = (stackOrder > 0.5) ? 7 - q_j : q_j;
        float q_fi = q_cand[q_jj];
        if (q_fi < 0.0) continue;
        int q_i = int(q_fi + 0.5);
        vec4 q_g = texelFetch(tdG, td_lut(q_i, 2, 0), 0);
        vec4 q_ta = texelFetch(tdT, td_lut(q_i, 4, 0), 0), q_tb = texelFetch(tdT, td_lut(q_i, 4, 1), 0);
        vec4 q_tc = texelFetch(tdT, td_lut(q_i, 4, 2), 0), q_td = texelFetch(tdT, td_lut(q_i, 4, 3), 0);
        TdX q_x = td_make(q_ta, q_tb, q_tc, q_td.xy);
        if (q_x.op <= 0.0) continue;
        vec4 q_rc = sg_rect(q_g.x, q_g.y, q_g.z, q_g.w);
        vec4 q_ch = vec4(0.0);
        float q_wsum = 0.0;
        for (int q_s = 0; q_s < 16; ++q_s) {
            if (q_s >= q_ns) break;
            float q_t = q_ns > 1 ? float(q_s) / float(q_ns - 1) - 0.5 : 0.0;
            vec2 q_pp = q_p + q_td.zw * shutter * 0.01 * q_t;
            vec2 q_r = td_inv(q_x, q_pp);
            // keep only this character's columns (its neighbours have their own entries)
            vec2 q_in = step(q_rc.xy - 0.5, q_r) * step(q_r, q_rc.zw + 0.5);
            vec4 q_v = vec4(0.0);
            if (q_in.x * q_in.y > 0.0) {
                if (q_x.bl > 0.25) {
                    float q_bl = q_x.bl;
                    for (int q_k = 0; q_k < 12; ++q_k) {
                        float q_a = float(q_k) * 0.5235988;
                        float q_rr = q_bl * (0.35 + 0.65 * fract(float(q_k) * 0.618));
                        vec2 q_rq = q_r + q_x.mi * vec2(cos(q_a), sin(q_a)) * q_rr;
                        vec2 q_iq = step(q_rc.xy - 0.5, q_rq) * step(q_rq, q_rc.zw + 0.5);
                        q_v += td_tex(q_rq) * q_iq.x * q_iq.y;
                    }
                    q_v = (q_v + td_tex(q_r) * 2.0) / 14.0;
                } else q_v = td_tex(q_r);
            }
            q_ch += q_v; q_wsum += 1.0;
        }
        q_ch /= max(q_wsum, 1.0);
        if (q_ch.a <= 0.0) continue;
        vec3 q_rgb = q_ch.rgb / max(q_ch.a, 1e-5);
        if (q_x.hu != 0.0) q_rgb = max(td_hue(q_rgb, q_x.hu), 0.0);
        q_rgb = mix(q_rgb, tintColor.rgb, clamp(q_x.col, 0.0, 1.0));
        float q_al = q_ch.a * q_x.op;
        q_acc = vec4(q_rgb * q_al, q_al) + q_acc * (1.0 - q_al);
    }
    if (textLayer_connected) return q_acc + q_src * (1.0 - q_acc.a);
    return q_acc;
}
"""


def text_delay():
    g = G()
    seg_passes(g)
    g.add(TD_G, "tdG", 0.25, ["sgL", "sgK", "sgO"])
    g.add(TD_T, "tdT", 0.25, ["sgL", "sgO", "tdG"])
    g.add(td_bin(0), "tdB1", 0.125, ["sgL", "sgO", "tdG", "tdT"])
    g.add(td_bin(4), "tdB2", 0.125, ["sgL", "sgO", "tdG", "tdT"])
    g.final(TD_FINAL, ["sgL", "sgO", "tdG", "tdT", "tdB1", "tdB2"])
    params = [
        E("mode", "Mode", ["Follow (delay own keyframes)", "Sequence In", "Sequence Out"], 0),
        F("progress", "Sequence Progress", 100, 0, 100),
        F("unitDuration", "Unit Duration", 30, 1, 100),
        E("easing", "Sequence Easing", EASES, 1),
        E("delayBy", "Delay By", ["Character", "Word", "Line"], 0),
        F("delay", "Delay (frames per unit)", 2, 0, 60),
        E("order", "Order", ["Forward", "Backward", "Center Out", "Edges In", "Random"], 0),
        F("orderSeed", "Random Seed", 1, 0, 1000),
        F("randomDelay", "Random Delay", 0, 0, 100),
        F("rangeStart", "Range Start", 0, 0, 100),
        F("rangeEnd", "Range End", 100, 0, 100),
        F("positionX", "Position X", 0, -4000, 4000),
        F("positionY", "Position Y", 0, -4000, 4000),
        F("scale", "Scale", 100, 0, 1000),
        F("scaleX", "Scale Width", 100, -1000, 1000),
        F("scaleY", "Scale Height", 100, -1000, 1000),
        A("rotation", "Rotation", 0, -3600, 3600),
        A("skew", "Skew", 0, -80, 80),
        F("opacity", "Opacity", 100, 0, 100),
        F("blur", "Blur", 0, 0, 200),
        F("tracking", "Tracking", 0, -500, 500),
        F("colorAmount", "Tint Amount", 0, 0, 100),
        C("tintColor", "Tint Color", "#FF3B6B"),
        A("hueShift", "Hue Shift", 0, -360, 360),
        E("anchor", "Character Anchor", ["Center", "Bottom", "Top"], 0),
        B("motionBlur", "Motion Blur", False),
        F("shutter", "Shutter (%)", 100, 0, 400),
        F("mbSamples", "Motion Blur Samples", 8, 2, 16),
        B("stackOrder", "Later Units Behind", False),
    ] + seg_params()
    gates = {"progress": ("mode", 1), "unitDuration": ("mode", 1), "easing": ("mode", 1), "orderSeed": ("order", 4),
             "shutter": ("motionBlur", True), "mbSamples": ("motionBlur", True)}
    params = [vis(q, *gates[q["id"]]) if q["id"] in gates else q for q in params]
    presets = [
        {"name": "Drop In", "set": {"mode": 1, "positionY": -120, "opacity": 0, "progress": 60, "unitDuration": 35,
                                    "easing": 3}},
        {"name": "Rise and Blur", "set": {"mode": 1, "positionY": 80, "blur": 14, "opacity": 0, "progress": 55,
                                          "unitDuration": 40}},
        {"name": "Scale Pop", "set": {"mode": 1, "scale": 0, "progress": 55, "easing": 3, "unitDuration": 30}},
        {"name": "Spin In Random", "set": {"mode": 1, "rotation": -180, "scale": 30, "opacity": 0, "order": 4,
                                           "progress": 60, "unitDuration": 40}},
        {"name": "Word Slide", "set": {"mode": 1, "delayBy": 1, "positionX": -200, "opacity": 0, "progress": 50,
                                       "unitDuration": 45, "motionBlur": True}},
        {"name": "Tracking Out", "set": {"mode": 2, "tracking": 60, "opacity": 0, "blur": 8, "progress": 50,
                                         "unitDuration": 60, "order": 2}},
        {"name": "Elastic Tint", "set": {"mode": 1, "positionY": -60, "colorAmount": 100, "progress": 60,
                                         "easing": 4, "unitDuration": 45}},
    ]
    passes = g.passes
    return fx("text-delay", "PX Text Delay", "Text Delay", "Text",
              "Per-character delay of this effect's own animation: keyframe position, scale (and width / height),"
              " rotation, skew, opacity, blur, tracking, tint and hue on the effect and every character, word or"
              " line replays it later by its rank (forward, backward, centre out, edges in, random, with random"
              " jitter and a range). The values are recorded every frame into a GPU ring buffer (format 3.2"
              " compute), so delays follow any keyframes and easing exactly. Sequence In / Out animates the units"
              " to and from those values by progress without keyframes. Characters, words and lines are found from"
              " the layer's alpha; per-character pivot, tile-binned rendering, blur and true motion blur from the"
              " delayed motion.",
              params, passes, presets=presets, margin=400, format=3.2,
              buffers=[{"name": b, "type": "vec4", "count": TD_N} for b, _ in TD_RECORD],
              compute={"passes": [{"body": TD_COMP, "workgroupSize": 64, "elements": TD_N,
                                   "reads": [b for b, _ in TD_RECORD], "writes": [b for b, _ in TD_RECORD]}],
                       "stepsPerFrame": 1, "checkpointInterval": 30, "resetOnParameterChange": False})


EFFECTS = [textbox(), text_delay()]
