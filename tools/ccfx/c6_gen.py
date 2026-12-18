"""Pattern and procedural effects: Polka Dots Maker (dot patterns with scroll, cross scroll, waves, halftone and
source dots), Moire (screen interference bands on footage with RGB sub-pixel phase, barrel curvature and drift),
MazeFX (perfect mazes from local per cell rules, binary tree and sidewinder, grown from the root, with the exact
solution path), Super Lines (animated line bursts, speed lines, abstract strokes, rings and waves drawn on and off
like trimmed paths) and Origami (the layer cut into triangles or squares that unfold from each other about their
shared edges, with perspective, shading and back faces).

All maths, defaults and presets are written independently.
"""
from lib import F, I, A, PT, C, B, E, vis
from px_common import G, PX, fx
from px_text import EASE, EASES

EFFECTS = []

COMP_OPTS = ["Replace", "Over Source", "Behind Source", "Inside Source Alpha", "Multiply Source"]
C6 = PX + EASE + r"""
vec4 c6_comp(vec4 q_g, vec4 q_s, int q_m) {
    if (q_m == 0) return q_g;
    if (q_m == 1) return q_g + q_s * (1.0 - q_g.a);
    if (q_m == 2) return q_s + q_g * (1.0 - q_s.a);
    if (q_m == 3) return q_g * q_s.a;
    return vec4(q_s.rgb * mix(vec3(1.0), q_g.a > 0.0 ? q_g.rgb / q_g.a : vec3(1.0), q_g.a), q_s.a);
}
mat2 c6_rot(float q_a) { float q_c = cos(q_a), q_s = sin(q_a); return mat2(q_c, q_s, -q_s, q_c); }
float c6_aa() { return 0.75 / max(aurea.layer.z, 1e-3); }
"""

# ============================================================================================== Polka Dots Maker
PD_FINAL = C6 + r"""
float pd_star(vec2 q_p, float q_r) {
    float q_a = atan(q_p.y, q_p.x), q_l = length(q_p);
    float q_k = cos(floor(0.5 + q_a / 1.2566371) * 1.2566371 - q_a);
    float q_rr = q_r * mix(0.45, 1.0, pow(q_k, 6.0));
    return q_l - q_rr;
}
float pd_heart(vec2 q_p, float q_r) {
    q_p /= q_r; q_p.y = -q_p.y + 0.25; q_p.x = abs(q_p.x);
    if (q_p.y + q_p.x > 1.0) return (sqrt(dot(q_p - vec2(0.25, 0.75), q_p - vec2(0.25, 0.75))) - 0.3536) * q_r;
    float q_a = dot(q_p - vec2(0.0, 1.0), q_p - vec2(0.0, 1.0));
    vec2 q_b = q_p - 0.5 * max(q_p.x + q_p.y, 0.0);
    return sqrt(min(q_a, dot(q_b, q_b))) * sign(q_p.x - q_p.y) * q_r;
}
// signed distance of a dot shape of radius q_r (px)
float pd_sd(vec2 q_p, float q_r, int q_s) {
    if (q_s == 0) return length(q_p) - q_r;
    if (q_s == 1) { vec2 q_d = abs(q_p) - q_r * 0.886; return length(max(q_d, 0.0)) + min(max(q_d.x, q_d.y), 0.0); }
    if (q_s == 2) { float q_c = q_r * 0.3; vec2 q_d = abs(q_p) - q_r * 0.9 + q_c; return length(max(q_d, 0.0)) + min(max(q_d.x, q_d.y), 0.0) - q_c; }
    if (q_s == 3) return (abs(q_p.x) + abs(q_p.y) - q_r * 1.15) * 0.7071;
    if (q_s == 4) return abs(length(q_p) - q_r * 0.8) - q_r * ringWidth * 0.01;
    if (q_s == 5) return pd_heart(q_p, q_r * 1.1);
    if (q_s == 6) return pd_star(q_p, q_r * 1.15);
    return max(abs(q_p.x), abs(q_p.y)) - q_r;              // source image cell
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    float q_k = px_k();
    vec2 q_p = px_px(uv), q_c = px_pt(center);
    float q_sp = max(spacing * q_k * patternScale * 0.01, 2.0);
    float q_t = aurea.time.x;
    int q_pat = int(pattern + 0.5);
    float q_rowH = q_pat == 2 ? 0.8660254 : 1.0;
    vec2 q_q = c6_rot(-angle) * (q_p - q_c) / q_sp;
    q_q.y /= q_rowH;
    q_q.y += vScroll * q_t / q_sp / q_rowH;
    float q_aa = c6_aa();
    vec4 q_acc = vec4(0.0);
    float q_best = -1.0;
    int q_sh = int(shape + 0.5);
    for (int q_j = -1; q_j <= 1; ++q_j) {
        float q_row = floor(q_q.y + 0.5) + float(q_j);
        float q_odd = mod(q_row, 2.0);
        float q_dir = crossScroll > 0.5 && q_odd > 0.5 ? -1.0 : 1.0;
        float q_shift = (q_pat >= 1 && q_odd > 0.5 ? 0.5 : 0.0) + q_dir * scrollSpeed * q_t / q_sp;
        for (int q_i = -1; q_i <= 1; ++q_i) {
            float q_col = floor(q_q.x - q_shift + 0.5) + float(q_i);
            vec2 q_cell = vec2(q_col + q_shift, q_row);
            // dot centre back in layer px
            vec2 q_cq = q_cell; q_cq.y -= vScroll * q_t / q_sp / q_rowH; q_cq.y *= q_rowH;
            vec2 q_cp = q_c + c6_rot(angle) * (q_cq * q_sp);
            vec3 q_h = q_hash3(vec3(q_col, q_row, seed));
            float q_r = q_sp * 0.5 * dotScale * 0.01;
            q_r *= 1.0 + (q_h.x * 2.0 - 1.0) * sizeRandom * 0.01;
            if (waveAmount > 0.0) {
                vec2 q_wd = vec2(cos(waveAngle), sin(waveAngle));
                float q_ph = dot(q_cp - q_c, q_wd) / max(waveLength * q_k, 1.0) - waveSpeed * q_t;
                q_r *= 1.0 + waveAmount * 0.01 * sin(6.2831853 * q_ph);
            }
            vec4 q_sc = texture(aurea_source, px_uv(q_cp));
            if (halftone > 0.5) { float q_l = px_l(q_sc.a > 0.0 ? q_sc.rgb / q_sc.a : vec3(0.0)) * q_sc.a; q_r *= sqrt(clamp(halftoneInvert > 0.5 ? 1.0 - q_l : q_l, 0.0, 1.0)); }
            if (revealOn > 0.5) {
                float q_dist = length(q_cp - q_c) / max(length(aurea.layer.xy), 1.0);
                float q_key = int(revealOrder + 0.5) == 0 ? q_dist * 2.0 : (int(revealOrder + 0.5) == 1 ? 1.0 - q_dist * 2.0 : q_h.y);
                float q_e = px_ease(clamp((reveal * 0.01 * 1.5 - q_key * 0.5) / 0.5, 0.0, 1.0) * 1.0, int(revealEase + 0.5));
                q_r *= q_e;
            }
            if (q_r <= 0.01) continue;
            vec2 q_l = c6_rot(-(dotAngle + spin * q_t + (q_h.z * 2.0 - 1.0) * randomRotation)) * (q_p - q_cp);
            float q_d = pd_sd(q_l, q_r, q_sh);
            float q_cov = 1.0 - smoothstep(-q_aa - softness * q_k, q_aa + softness * q_k, q_d);
            if (q_cov <= 0.0) continue;
            vec3 q_col3;
            int q_cm = int(colorMode + 0.5);
            if (q_cm == 0) q_col3 = dotColor.rgb;
            else if (q_cm == 1) q_col3 = q_odd > 0.5 ? dotColor2.rgb : dotColor.rgb;
            else if (q_cm == 2) q_col3 = mod(q_col, 2.0) > 0.5 ? dotColor2.rgb : dotColor.rgb;
            else if (q_cm == 3) q_col3 = mod(q_col + q_row, 2.0) > 0.5 ? dotColor2.rgb : dotColor.rgb;
            else if (q_cm == 4) { float q_u = q_h.y * 3.0; q_col3 = q_u < 1.0 ? dotColor.rgb : (q_u < 2.0 ? dotColor2.rgb : dotColor3.rgb); }
            else q_col3 = q_sc.a > 0.0 ? q_sc.rgb / q_sc.a : dotColor.rgb;
            float q_al = 1.0;
            if (q_sh == 7) {
                vec2 q_su = q_l / (2.0 * q_r) + 0.5;
                vec4 q_img = texture(aurea_source, px_uv(vec2(q_su.x, q_su.y) * aurea.layer.xy));
                q_col3 = q_img.a > 0.0 ? q_img.rgb / q_img.a : vec3(0.0); q_al = q_img.a;
            }
            vec4 q_dc = vec4(q_col3, 1.0) * q_cov * q_al * dotColor.a;
            q_acc = q_dc + q_acc * (1.0 - q_dc.a);
        }
    }
    vec4 q_bg = vec4(bgColor.rgb, 1.0) * bgOpacity * 0.01;
    vec4 q_g = q_acc + q_bg * (1.0 - q_acc.a);
    return c6_comp(q_g, q_src, int(composite + 0.5));
}
"""


def polka_dots():
    g = G()
    g.final(PD_FINAL)
    params = [
        E("shape", "Dot Shape", ["Circle", "Square", "Rounded Square", "Diamond", "Ring", "Heart", "Star", "Source Image"], 0),
        E("pattern", "Pattern", ["Grid", "Offset Rows", "Hexagonal"], 1),
        PT("center", "Center"),
        F("spacing", "Dot Spacing", 80, 4, 2000), F("patternScale", "Pattern Scale (%)", 100, 1, 1000),
        F("dotScale", "Dot Scale (%)", 55, 0, 400), A("angle", "Dot Angle (pattern)", 0), A("dotAngle", "Dot Rotation", 0),
        A("spin", "Spin (per s)", 0, -3600, 3600), A("randomRotation", "Random Rotation", 0, 0, 180),
        F("sizeRandom", "Size Randomness (%)", 0, 0, 100), F("ringWidth", "Ring Thickness (%)", 18, 1, 80),
        F("softness", "Softness", 0, 0, 100),
        F("scrollSpeed", "Scroll Speed (px/s)", 0, -5000, 5000), B("crossScroll", "Cross Scroll", False),
        F("vScroll", "Vertical Scroll (px/s)", 0, -5000, 5000),
        F("waveAmount", "Size Wave (%)", 0, 0, 200), F("waveLength", "Wave Length", 600, 10, 10000),
        F("waveSpeed", "Wave Speed (per s)", 0.5, -20, 20), A("waveAngle", "Wave Direction", 0),
        B("halftone", "Size From Source (halftone)", False), vis(B("halftoneInvert", "Invert Halftone", False), "halftone", True),
        E("colorMode", "Color Mode", ["Single", "Alternate Rows", "Alternate Columns", "Checker", "Random (3 colors)", "Source Colors"], 0),
        C("dotColor", "Dot Color", "#FF4F7B"), C("dotColor2", "Dot Color 2", "#FFD23F"), C("dotColor3", "Dot Color 3", "#3BCEAC"),
        C("bgColor", "Background Color", "#1B1B3A"), F("bgOpacity", "Background Opacity (%)", 100, 0, 100),
        B("revealOn", "Animate Dots In"), vis(F("reveal", "Reveal (%)", 100, 0, 100), "revealOn", True),
        vis(E("revealOrder", "Reveal From", ["Center", "Edges", "Random"], 0), "revealOn", True),
        vis(E("revealEase", "Reveal Easing", EASES, 3), "revealOn", True),
        F("seed", "Random Seed", 1, 0, 10000),
        E("composite", "Composite", COMP_OPTS, 0),
    ]
    presets = [
        {"name": "Classic Polka", "set": {"pattern": 1, "dotColor": "#FFFFFF", "bgColor": "#E63946", "dotScale": 50}},
        {"name": "Scrolling Rows", "set": {"pattern": 1, "scrollSpeed": 120, "crossScroll": True, "dotColor": "#F1FAEE", "bgColor": "#1D3557"}},
        {"name": "Halftone Photo", "set": {"pattern": 2, "halftone": True, "spacing": 18, "dotScale": 110, "colorMode": 0, "dotColor": "#111111", "bgColor": "#F4F1E8"}},
        {"name": "Color Halftone", "set": {"pattern": 2, "halftone": True, "spacing": 22, "dotScale": 115, "colorMode": 5, "bgColor": "#000000"}},
        {"name": "Pulse Wave", "set": {"waveAmount": 60, "waveSpeed": 0.8, "pattern": 0, "dotColor": "#00F5D4", "bgColor": "#10002B"}},
        {"name": "Hearts", "set": {"shape": 5, "pattern": 1, "dotColor": "#FF5D8F", "bgColor": "#FFE5EC", "dotScale": 60}},
        {"name": "Stars Spin", "set": {"shape": 6, "spin": 45, "colorMode": 4, "bgColor": "#14213D"}},
        {"name": "Checker Squares", "set": {"shape": 1, "pattern": 0, "colorMode": 3, "dotScale": 70, "bgColor": "#222222"}},
        {"name": "Rings", "set": {"shape": 4, "dotScale": 80, "dotColor": "#FFB703", "bgColor": "#023047"}},
        {"name": "Logo Dots", "set": {"shape": 7, "spacing": 160, "dotScale": 70, "bgColor": "#101010", "scrollSpeed": 60}},
        {"name": "Pop In From Center", "set": {"revealOn": True, "reveal": 60, "pattern": 1, "dotColor": "#FFFFFF", "bgColor": "#8338EC"}},
        {"name": "Diagonal Scroll", "set": {"angle": 45, "scrollSpeed": 90, "pattern": 1, "dotColor": "#FB5607", "bgColor": "#FFF3E0"}},
    ]
    return fx("polka-dots-maker", "Polka Dots Maker", "Polka Dots Maker", "Generate",
              "Polka dot generator: circle, square, rounded, diamond, ring, heart, star or the layer itself as the"
              " dot; grid, offset rows or hexagonal pattern with angle, spacing and pattern scale; dot scale,"
              " rotation, spin and randomness; row scroll with cross scroll and vertical scroll; size waves;"
              " halftone from the source (size and colour); five colour modes and background; animated reveal"
              " from the centre, edges or random. 12 presets.", params, g.passes, presets=presets)


EFFECTS.append(polka_dots())

# ========================================================================================================= Moire
MO_FINAL = C6 + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    float q_k = px_k();
    vec2 q_p = px_px(uv), q_c = aurea.layer.xy * 0.5;
    float q_t = aurea.time.x;
    // the screen is slightly bent and not perfectly flat: barrel warp and low frequency phase noise
    vec2 q_n = (q_p - q_c) / max(aurea.layer.x, 1.0);
    float q_r2 = dot(q_n, q_n);
    vec2 q_w = q_n * (1.0 + curvature * 0.01 * q_r2 * 4.0);
    float q_th = angle + wobble * sin(q_t * wobbleSpeed * 6.2831853 * 0.37) + wobble * 0.5 * sin(q_t * wobbleSpeed * 6.2831853 * 0.91 + 1.3);
    vec2 q_d1 = vec2(cos(q_th), sin(q_th));
    float q_irr = irregularity > 0.0 ? q_fbm(vec3(q_n * 2.5, q_t * 0.1 + seed), 3, 0.5, 2.0) * irregularity * 0.02 : 0.0;
    float q_ph = frequency * (dot(q_w, q_d1) + q_irr) + driftSpeed * q_t;
    // second band family (crosshatch moire of a grid screen)
    float q_th2 = q_th + angle2;
    float q_ph2 = frequency * freqRatio * (dot(q_w, vec2(cos(q_th2), sin(q_th2))) + q_irr * 0.7) - driftSpeed * 0.6 * q_t;
    vec3 q_v;
    for (int q_ch = 0; q_ch < 3; ++q_ch) {
        float q_o = float(q_ch) * colorSplit * 0.01 / 3.0;
        float q_a = cos(6.2831853 * (q_ph + q_o));
        float q_b = cos(6.2831853 * (q_ph2 + q_o * 1.3));
        float q_s = mix(q_a, q_a * 0.6 + q_b * 0.6, crosshatch * 0.01);
        // band shape: soft sine to hard stripes
        q_s = sign(q_s) * pow(abs(q_s), mix(1.0, 0.25, sharpness * 0.01));
        q_v[q_ch] = q_s;
    }
    // fine pixel grid of the screen, seen only up close
    if (screenDoor > 0.0) {
        vec2 q_g = q_p / max(gridSize * q_k, 1.0);
        float q_sd = (1.0 - pow(abs(sin(3.14159 * q_g.x)) * abs(sin(3.14159 * q_g.y)), 0.35));
        q_v -= q_sd * screenDoor * 0.02;
    }
    vec3 q_rgb = q_src.a > 0.0 ? q_src.rgb / q_src.a : vec3(0.0);
    float q_l = px_l(q_rgb);
    float q_resp = mix(1.0, smoothstep(0.02, 0.6, q_l), brightResponse * 0.01);
    float q_amt = amount * 0.01 * q_resp;
    if (lumaOnly > 0.5) q_v = vec3(dot(q_v, vec3(0.333)));
    vec3 q_o;
    int q_bm = int(blend + 0.5);
    if (q_bm == 0) q_o = q_rgb * (1.0 + q_v * q_amt);                                         // modulate
    else if (q_bm == 1) q_o = q_rgb + q_v * q_amt * 0.5;                                        // add
    else if (q_bm == 2) { vec3 q_m = 0.5 + 0.5 * q_v * q_amt; q_o = mix(2.0 * q_rgb * q_m, 1.0 - 2.0 * (1.0 - q_rgb) * (1.0 - q_m), step(0.5, q_rgb)); }
    else q_o = 0.5 + 0.5 * q_v * q_amt;                                                         // pattern only
    q_o = max(q_o, 0.0);
    float q_al = q_bm == 3 ? 1.0 : q_src.a;
    return vec4(q_o * q_al, q_al);
}
"""


def moire():
    g = G()
    g.final(MO_FINAL)
    params = [
        F("amount", "Amount (%)", 35, 0, 200),
        F("frequency", "Bands Across Frame", 9, 0.5, 200), A("angle", "Angle", 12),
        F("curvature", "Screen Curvature (%)", 30, -200, 200),
        F("colorSplit", "RGB Phase Split (%)", 70, 0, 300), F("sharpness", "Band Sharpness (%)", 20, 0, 100),
        F("crosshatch", "Crosshatch (%)", 35, 0, 100), A("angle2", "Second Pattern Angle", 63),
        F("freqRatio", "Second Pattern Frequency Ratio", 1.3, 0.1, 10),
        F("irregularity", "Irregularity (%)", 25, 0, 100),
        F("driftSpeed", "Drift (bands per s)", 0.35, -20, 20),
        A("wobble", "Handheld Wobble", 3, 0, 45), F("wobbleSpeed", "Wobble Speed", 0.6, 0, 10),
        F("screenDoor", "Screen Pixel Grid (%)", 0, 0, 100), F("gridSize", "Pixel Grid Size", 6, 1, 100),
        F("brightResponse", "Stronger In Bright Areas (%)", 60, 0, 100),
        B("lumaOnly", "Luminance Only", False),
        E("blend", "Blend", ["Modulate", "Add", "Overlay", "Pattern Only"], 0),
        F("seed", "Random Seed", 1, 0, 10000),
    ]
    presets = [
        {"name": "Phone Filming A Monitor", "set": {"amount": 40, "frequency": 10, "colorSplit": 80, "curvature": 35}},
        {"name": "Subtle", "set": {"amount": 15, "frequency": 7, "colorSplit": 50, "crosshatch": 10}},
        {"name": "Strong Rainbow", "set": {"amount": 90, "colorSplit": 150, "sharpness": 40, "frequency": 14}},
        {"name": "Crosshatch Grid", "set": {"crosshatch": 90, "angle2": 80, "frequency": 18, "amount": 45}},
        {"name": "LCD Close Up", "set": {"screenDoor": 60, "gridSize": 5, "amount": 30, "frequency": 22}},
        {"name": "Mono Bands", "set": {"lumaOnly": True, "amount": 50, "sharpness": 60}},
        {"name": "Shaky Handheld", "set": {"wobble": 8, "wobbleSpeed": 1.5, "driftSpeed": 1.2}},
    ]
    return fx("moire", "Moiré", "Moiré", "Stylize",
              "Screen moire as seen when filming a TV or computer display: interference bands with a red, green"
              " and blue sub-pixel phase split, barrel curvature of the screen, a second band family for the"
              " crosshatch of a pixel grid, irregular phase, drift and handheld wobble over time, optional"
              " visible pixel grid, stronger in bright areas; modulate, add, overlay or pattern only. 7 presets.",
              params, g.passes, presets=presets)


EFFECTS.append(moire())

# ========================================================================================================= MazeFX
MZ_FINAL = C6 + r"""
int MZ_W, MZ_H;
float mz_h(ivec2 q_c, float q_k) { return q_hash3(vec3(vec2(q_c), seed * 13.0 + q_k)).x; }
bool mz_valid(ivec2 q_c) { return q_c.x >= 0 && q_c.y >= 0 && q_c.x < MZ_W && q_c.y < MZ_H; }
// cell active (inside the source alpha when masked)
bool mz_on(ivec2 q_c) {
    if (!mz_valid(q_c)) return false;
    if (maskBySource < 0.5) return true;
    vec2 q_cell = aurea.layer.xy / vec2(float(MZ_W), float(MZ_H));
    return texture(aurea_source, px_uv((vec2(q_c) + 0.5) * q_cell)).a >= 0.5;
}
// sidewinder: does cell (x, y) close its run (carve north) instead of carving east
bool mz_close(int q_x, int q_y) {
    if (q_x >= MZ_W - 1) return true;
    return mz_h(ivec2(q_x, q_y), 1.0) < closeChance * 0.01;
}
// north carver of the run containing x in row y (sidewinder)
int mz_carver(int q_x, int q_y) {
    int q_s = q_x, q_e = q_x;
    for (int q_i = 0; q_i < 256; ++q_i) { if (q_s <= 0 || mz_close(q_s - 1, q_y)) break; q_s--; }
    for (int q_i = 0; q_i < 256; ++q_i) { if (mz_close(q_e, q_y)) break; q_e++; }
    return q_s + int(floor(mz_h(ivec2(q_s, q_y), 2.0) * float(q_e - q_s + 1)));
}
// passages: east(x, y) open between (x, y) and (x + 1, y); north(x, y) open between (x, y) and (x, y - 1)
bool mz_east(ivec2 q_c) {
    if (q_c.x < 0 || q_c.x >= MZ_W - 1 || q_c.y < 0 || q_c.y >= MZ_H) return false;
    int q_a = int(algorithm + 0.5);
    if (q_a == 0) { if (q_c.y == 0) return true; if (q_c.x == MZ_W - 1) return false; return mz_h(q_c, 0.0) >= bias * 0.01; }
    if (q_a == 1) { if (q_c.y == 0) return true; return !mz_close(q_c.x, q_c.y); }
    return mz_h(q_c, 3.0) > density * 0.01;
}
bool mz_north(ivec2 q_c) {
    if (q_c.y <= 0 || q_c.y >= MZ_H || q_c.x < 0 || q_c.x >= MZ_W) return false;
    int q_a = int(algorithm + 0.5);
    if (q_a == 0) { if (q_c.x == MZ_W - 1) return true; return mz_h(q_c, 0.0) < bias * 0.01; }
    if (q_a == 1) return mz_carver(q_c.x, q_c.y) == q_c.x;
    return mz_h(q_c, 4.0) > density * 0.01;
}
bool mz_open(ivec2 q_a, ivec2 q_b) {            // passage between neighbouring cells
    if (!mz_on(q_a) || !mz_on(q_b)) return false;
    if (q_b.x == q_a.x + 1) return mz_east(q_a);
    if (q_b.x == q_a.x - 1) return mz_east(q_b);
    if (q_b.y == q_a.y - 1) return mz_north(q_a);
    return mz_north(q_b);
}
// tree parent (towards the root at the top right); random walls have no tree
ivec2 mz_parent(ivec2 q_c) {
    int q_a = int(algorithm + 0.5);
    if (q_c.y == 0) return q_c.x >= MZ_W - 1 ? ivec2(-1) : q_c + ivec2(1, 0);
    if (q_a == 0) return mz_north(q_c) ? q_c - ivec2(0, 1) : q_c + ivec2(1, 0);
    int q_k = mz_carver(q_c.x, q_c.y);
    if (q_k == q_c.x) return q_c - ivec2(0, 1);
    return q_c + ivec2(q_k > q_c.x ? 1 : -1, 0);
}
int mz_depth(ivec2 q_c) {
    int q_d = 0;
    for (int q_i = 0; q_i < 2048; ++q_i) { ivec2 q_p = mz_parent(q_c); if (q_p.x < 0) break; q_c = q_p; q_d++; }
    return q_d;
}
// index of q_x in the chain from q_s to the root (-1 if absent), and the chain cell before it
int mz_chain(ivec2 q_s, ivec2 q_x, out ivec2 q_prev) {
    q_prev = ivec2(-1);
    ivec2 q_c = q_s, q_last = ivec2(-1);
    for (int q_i = 0; q_i < 2048; ++q_i) {
        if (q_c == q_x) { q_prev = q_last; return q_i; }
        ivec2 q_p = mz_parent(q_c);
        if (q_p.x < 0) break;
        q_last = q_c; q_c = q_p;
    }
    return -1;
}
float mz_seg(vec2 q_p, vec2 q_a, vec2 q_b) { vec2 q_pa = q_p - q_a, q_ba = q_b - q_a; float q_h = clamp(dot(q_pa, q_ba) / max(dot(q_ba, q_ba), 1e-6), 0.0, 1.0); return length(q_pa - q_ba * q_h); }
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    MZ_W = int(columns + 0.5); MZ_H = int(rows + 0.5);
    if (fitSquare > 0.5) MZ_H = max(1, int(floor(float(MZ_W) * aurea.layer.y / aurea.layer.x + 0.5)));
    vec2 q_p = px_px(uv);
    vec2 q_cell = aurea.layer.xy / vec2(float(MZ_W), float(MZ_H));
    vec2 q_g = q_p / q_cell;
    ivec2 q_c = ivec2(floor(q_g));
    vec2 q_f = q_g - vec2(q_c);
    float q_aa = c6_aa() / min(q_cell.x, q_cell.y);
    float q_hw = wallThickness * 0.005;
    vec4 q_out = vec4(0.0);
    if (!mz_valid(q_c)) return c6_comp(q_out, q_src, int(composite + 0.5));
    bool q_on = mz_on(q_c);
    // reveal: grow from the root by tree depth, by rows, or random cells
    int q_rm = int(revealMode + 0.5);
    float q_vis = 1.0;
    if (q_rm > 0) {
        float q_key;
        if (q_rm == 1 && int(algorithm + 0.5) < 2) q_key = float(mz_depth(q_c)) / float(max(MZ_W + MZ_H * (int(algorithm + 0.5) == 1 ? MZ_W / 2 : 1), 1));
        else if (q_rm == 1) q_key = length(vec2(q_c) - vec2(MZ_W, MZ_H) * 0.5) / length(vec2(MZ_W, MZ_H) * 0.5);
        else if (q_rm == 2) q_key = (float(q_c.y) + q_f.y) / float(MZ_H);
        else q_key = mz_h(q_c, 9.0);
        q_vis = smoothstep(q_key - 0.02, q_key + 0.02, reveal * 0.01 * 1.04);
    }
    if (q_on) {
        vec4 q_floor = vec4(floorColor.rgb, 1.0) * floorOpacity * 0.01 * q_vis;
        q_out = q_floor;
        // walls: distance to the closed sides of this cell, and the corner posts
        float q_d = 1e3;
        if (!mz_open(q_c, q_c + ivec2(-1, 0))) q_d = min(q_d, q_f.x);
        if (!mz_open(q_c, q_c + ivec2(1, 0))) q_d = min(q_d, 1.0 - q_f.x);
        if (!mz_open(q_c, q_c + ivec2(0, -1))) q_d = min(q_d, q_f.y);
        if (!mz_open(q_c, q_c + ivec2(0, 1))) q_d = min(q_d, 1.0 - q_f.y);
        if (border < 0.5) {
            if (q_c.x == 0 && q_f.x < 0.5 && q_d == q_f.x) q_d = 1e3;
            if (q_c.x == MZ_W - 1 && q_d == 1.0 - q_f.x) q_d = 1e3;
            if (q_c.y == 0 && q_d == q_f.y) q_d = 1e3;
            if (q_c.y == MZ_H - 1 && q_d == 1.0 - q_f.y) q_d = 1e3;
        }
        vec2 q_cf = min(q_f, 1.0 - q_f);
        float q_post = length(q_cf);                    // round corner posts close the gaps between walls
        q_d = min(q_d, roundWalls > 0.5 ? q_post : max(q_cf.x, q_cf.y));
        float q_wall = 1.0 - smoothstep(q_hw - q_aa, q_hw + q_aa, q_d);
        q_wall *= q_vis;
        vec4 q_wc = vec4(wallColor.rgb, 1.0) * wallColor.a * q_wall;
        q_out = q_wc + q_out * (1.0 - q_wc.a);
        // solution path between the start and end cells (tree mazes)
        if (solutionOn > 0.5 && int(algorithm + 0.5) < 2) {
            ivec2 q_s = ivec2(clamp(floor(startCell * vec2(MZ_W, MZ_H)), vec2(0.0), vec2(MZ_W - 1, MZ_H - 1)));
            ivec2 q_e = ivec2(clamp(floor(endCell * vec2(MZ_W, MZ_H)), vec2(0.0), vec2(MZ_W - 1, MZ_H - 1)));
            // lowest common ancestor by depth alignment
            int q_ds = mz_depth(q_s), q_de = mz_depth(q_e);
            ivec2 q_a = q_s, q_b = q_e;
            for (int q_i = 0; q_i < 2048; ++q_i) { if (q_ds <= q_de) break; q_a = mz_parent(q_a); q_ds--; }
            for (int q_i = 0; q_i < 2048; ++q_i) { if (q_de <= q_ds) break; q_b = mz_parent(q_b); q_de--; }
            for (int q_i = 0; q_i < 2048; ++q_i) { if (q_a == q_b) break; q_a = mz_parent(q_a); q_b = mz_parent(q_b); }
            ivec2 q_pv;
            int q_is = mz_chain(q_s, q_c, q_pv), q_il = mz_chain(q_s, q_a, q_pv);
            ivec2 q_pe; int q_ie = mz_chain(q_e, q_c, q_pe), q_ile = mz_chain(q_e, q_a, q_pe);
            bool q_onS = q_is >= 0 && q_is <= q_il, q_onE = q_ie >= 0 && q_ie <= q_ile;
            if (q_onS || q_onE) {
                // position along the path from the start, and the neighbours on the path
                float q_k = q_onS ? float(q_is) : float(q_il + q_ile - q_ie);
                float q_L = float(q_il + q_ile);
                vec2 q_ctr = vec2(0.5);
                float q_pd = 1e3;
                ivec2 q_nb[4] = ivec2[](ivec2(-1, 0), ivec2(1, 0), ivec2(0, -1), ivec2(0, 1));
                float q_front = solveProgress * 0.01 * q_L;
                for (int q_n = 0; q_n < 4; ++q_n) {
                    ivec2 q_o = q_c + q_nb[q_n];
                    if (!mz_valid(q_o) || !mz_open(q_c, q_o)) continue;
                    ivec2 q_x;
                    int q_os = mz_chain(q_s, q_o, q_x), q_oe = mz_chain(q_e, q_o, q_x);
                    bool q_oon = (q_os >= 0 && q_os <= q_il) || (q_oe >= 0 && q_oe <= q_ile);
                    if (!q_oon) continue;
                    float q_ok = (q_os >= 0 && q_os <= q_il) ? float(q_os) : float(q_il + q_ile - q_oe);
                    // half segment towards the neighbour, drawn as far as the solve front has reached
                    // the half segment from this centre to the shared edge spans path parameter k .. k +- 0.5
                    vec2 q_to = q_ctr + vec2(q_nb[q_n]) * 0.5;
                    if (q_ok > q_k) {
                        float q_len = clamp((q_front - q_k) * 2.0, 0.0, 1.0);
                        if (q_len > 0.0) q_pd = min(q_pd, mz_seg(q_f, q_ctr, mix(q_ctr, q_to, q_len)));
                    } else {
                        float q_from = clamp((q_k - q_front) * 2.0, 0.0, 1.0);
                        if (q_from < 1.0) q_pd = min(q_pd, mz_seg(q_f, mix(q_ctr, q_to, q_from), q_to));
                    }
                }
                if (q_front >= q_k) q_pd = min(q_pd, length(q_f - q_ctr));
                float q_pw = solutionWidth * 0.005;
                float q_pa = 1.0 - smoothstep(q_pw - q_aa, q_pw + q_aa, q_pd);
                vec4 q_sc = vec4(solutionColor.rgb, 1.0) * q_pa * q_vis;
                q_out = q_sc + q_out * (1.0 - q_sc.a);
            }
        }
    }
    return c6_comp(q_out, q_src, int(composite + 0.5));
}
"""


def mazefx():
    g = G()
    g.final(MZ_FINAL)
    params = [
        E("algorithm", "Algorithm", ["Binary Tree (perfect)", "Sidewinder (perfect)", "Random Walls"], 1),
        F("columns", "Columns", 24, 2, 200), F("rows", "Rows", 14, 2, 200), B("fitSquare", "Square Cells (rows from columns)", True),
        F("seed", "Seed", 1, 0, 100000),
        vis(F("bias", "North Bias (%)", 50, 1, 99), "algorithm", 0),
        vis(F("closeChance", "Run Closing (%)", 45, 5, 95), "algorithm", 1),
        vis(F("density", "Open Walls (%)", 55, 0, 100), "algorithm", 2),
        F("wallThickness", "Wall Thickness (% of cell)", 18, 1, 90), B("roundWalls", "Round Joints", True), B("border", "Outer Border", True),
        C("wallColor", "Wall Color", "#F2F2F2"), C("floorColor", "Floor Color", "#121826"), F("floorOpacity", "Floor Opacity (%)", 100, 0, 100),
        B("maskBySource", "Only Inside Source Alpha", False),
        E("revealMode", "Reveal", ["Off", "Grow From Root", "Rows", "Random Cells"], 0),
        vis(F("reveal", "Reveal (%)", 100, 0, 100), "revealMode", (1, 2, 3)),
        B("solutionOn", "Show Solution"),
        vis(PT("startCell", "Start", (0.02, 0.98)), "solutionOn", True), vis(PT("endCell", "End", (0.98, 0.02)), "solutionOn", True),
        vis(F("solveProgress", "Solve (%)", 100, 0, 100), "solutionOn", True),
        vis(C("solutionColor", "Solution Color", "#FF4D6D"), "solutionOn", True),
        vis(F("solutionWidth", "Solution Width (% of cell)", 30, 2, 90), "solutionOn", True),
        E("composite", "Composite", COMP_OPTS, 0),
    ]
    presets = [
        {"name": "Classic", "set": {"algorithm": 1, "wallColor": "#FFFFFF", "floorColor": "#101010"}},
        {"name": "Blueprint", "set": {"algorithm": 1, "wallColor": "#DDEBFF", "floorColor": "#1D4E89", "wallThickness": 10, "roundWalls": False}},
        {"name": "Solve Animation", "set": {"solutionOn": True, "solveProgress": 60, "algorithm": 1}},
        {"name": "Growing Maze", "set": {"revealMode": 1, "reveal": 55, "algorithm": 1}},
        {"name": "Dense", "set": {"columns": 60, "wallThickness": 22}},
        {"name": "Logo Maze", "set": {"maskBySource": True, "columns": 50, "composite": 0}},
        {"name": "Neon", "set": {"wallColor": "#00F0FF", "floorColor": "#090014", "solutionOn": True, "solutionColor": "#FF00C8"}},
        {"name": "Binary Tree", "set": {"algorithm": 0, "columns": 30}},
        {"name": "Random Walls", "set": {"algorithm": 2, "density": 60}},
    ]
    return fx("mazefx", "mazeFX", "mazeFX", "Generate",
              "Random maze generator: perfect mazes (binary tree with north bias, sidewinder with run length) or"
              " random walls on a grid of columns and rows (square cells optional), new maze per seed, wall"
              " thickness, round joints, border, wall and floor colours, maze shaped by the source alpha, reveal"
              " grown from the root along the maze's own tree, by rows or random cells, and the exact solution"
              " between two cells drawn progressively. 9 presets.", params, g.passes, presets=presets)


EFFECTS.append(mazefx())

# ===================================================================================================== Super Lines
SL_FINAL = C6 + r"""
float sl_seg(vec2 q_p, vec2 q_a, vec2 q_b, out float q_u) { vec2 q_pa = q_p - q_a, q_ba = q_b - q_a; q_u = clamp(dot(q_pa, q_ba) / max(dot(q_ba, q_ba), 1e-6), 0.0, 1.0); return length(q_pa - q_ba * q_u); }
vec3 sl_col(int q_i, float q_h) {
    int q_m = int(colorMode + 0.5);
    int q_n = int(colorCount + 0.5);
    int q_k = q_m == 0 ? 0 : (q_m == 1 ? q_i % q_n : int(q_h * float(q_n)) % q_n);
    return q_k == 0 ? color1.rgb : (q_k == 1 ? color2.rgb : (q_k == 2 ? color3.rgb : color4.rgb));
}
// head and tail of line i along its length (0..1)
vec2 sl_trim(float q_i, float q_n, float q_h) {
    float q_p = progress * 0.01;
    if (loopOn > 0.5) q_p = fract(aurea.time.x / max(loopPeriod, 0.05) + q_h * loopJitter * 0.01);
    float q_order = int(order + 0.5) == 0 ? q_i / max(q_n - 1.0, 1.0) : (int(order + 0.5) == 1 ? 1.0 - q_i / max(q_n - 1.0, 1.0) : q_h);
    float q_st = q_order * stagger * 0.01;
    float q_d = max(lineDuration * 0.01, 0.02);
    float q_tot = q_st + q_d + tailDelay * 0.01;
    float q_t = q_p * max(1.0 + stagger * 0.01 + tailDelay * 0.01, 1.0);
    float q_head = px_ease(clamp((q_t - q_st) / q_d, 0.0, 1.0), int(easing + 0.5));
    float q_tail = drawOff > 0.5 ? px_ease(clamp((q_t - q_st - tailDelay * 0.01) / q_d, 0.0, 1.0), int(easing + 0.5)) : 0.0;
    return vec2(q_tail, q_head);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    float q_k = px_k();
    vec2 q_p = px_px(uv), q_c = px_pt(center);
    float q_aa = c6_aa();
    int q_st = int(style + 0.5);
    int q_n = int(count + 0.5);
    vec4 q_acc = vec4(0.0);
    float q_diag = length(aurea.layer.xy);
    for (int q_i = 0; q_i < 96; ++q_i) {
        if (q_i >= q_n) break;
        float q_fi = float(q_i);
        vec3 q_h = q_hash3(vec3(q_fi, 7.0, seed));
        vec3 q_h2 = q_hash3(vec3(q_fi, 19.0, seed));
        vec2 q_tr = sl_trim(q_fi, float(q_n), q_h.x);
        if (q_tr.y <= q_tr.x + 1e-4) continue;
        float q_w = lineWidth * q_k * (1.0 + (q_h2.x * 2.0 - 1.0) * widthRandom * 0.01);
        float q_d = 1e5, q_u = 0.0;
        if (q_st == 0 || q_st == 1) {
            // radial burst (round lines) or cartoon burst (tapered spikes) from the centre
            float q_a = angle + 6.2831853 * (q_fi + (q_h.y - 0.5) * angleJitter * 0.01) / float(q_n) * spread / 360.0;
            vec2 q_dir = vec2(cos(q_a), sin(q_a));
            float q_r0 = innerRadius * q_k * (1.0 + (q_h.z - 0.5) * lengthRandom * 0.01);
            float q_r1 = q_r0 + lineLength * q_k * (1.0 + (q_h2.y - 0.5) * lengthRandom * 0.01);
            vec2 q_a0 = q_c + q_dir * mix(q_r0, q_r1, q_tr.x), q_a1 = q_c + q_dir * mix(q_r0, q_r1, q_tr.y);
            q_d = sl_seg(q_p, q_a0, q_a1, q_u);
            float q_along = mix(q_tr.x, q_tr.y, q_u);
            if (q_st == 1) q_w *= mix(1.0, 0.0, q_along) * 2.0;
            else q_w *= mix(1.0, 1.0 - taper * 0.01, q_along);
        } else if (q_st == 2 || q_st == 3) {
            // speed lines (thin, long, scattered across a band) or abstract strokes (bold parallel, staggered)
            vec2 q_dir = vec2(cos(angle), sin(angle)), q_nr = vec2(-q_dir.y, q_dir.x);
            float q_band = bandWidth * q_k;
            float q_off = q_st == 3 ? (q_fi - 0.5 * float(q_n - 1)) * (q_band / float(max(q_n, 1))) + (q_h.y - 0.5) * q_band * 0.15
                                    : (q_h.y - 0.5) * q_band;
            float q_len = lineLength * q_k * (1.0 + (q_h2.y - 0.5) * lengthRandom * 0.01);
            float q_s0 = -q_diag * 0.5 + (q_h.z - 0.5) * q_diag * 0.4 * lengthRandom * 0.01;
            vec2 q_o = q_c + q_nr * q_off + q_dir * q_s0;
            if (q_st == 3) q_w = q_band / float(max(q_n, 1)) * 0.5 * (0.35 + 0.65 * q_h2.x) * lineWidth / 20.0;
            vec2 q_a0 = q_o + q_dir * q_len * q_tr.x, q_a1 = q_o + q_dir * q_len * q_tr.y;
            q_d = sl_seg(q_p, q_a0, q_a1, q_u);
            q_w *= mix(1.0, 1.0 - taper * 0.01, mix(q_tr.x, q_tr.y, q_u));
        } else if (q_st == 4) {
            // rings: arcs around the centre
            float q_r = innerRadius * q_k + q_fi * ringSpacing * q_k;
            float q_a0 = angle + q_h.y * 6.2831853 * angleJitter * 0.01;
            float q_sw = 6.2831853 * spread / 360.0;
            vec2 q_v = q_p - q_c;
            float q_ang = mod(atan(q_v.y, q_v.x) - q_a0 + 62.831853, 6.2831853);
            float q_t0 = q_tr.x * q_sw, q_t1 = q_tr.y * q_sw;
            if (q_ang >= q_t0 && q_ang <= q_t1) q_d = abs(length(q_v) - q_r);
            else {
                vec2 q_e0 = q_c + q_r * vec2(cos(q_a0 + q_t0), sin(q_a0 + q_t0)), q_e1 = q_c + q_r * vec2(cos(q_a0 + q_t1), sin(q_a0 + q_t1));
                q_d = roundCaps > 0.5 ? min(length(q_p - q_e0), length(q_p - q_e1)) : 1e5;
            }
        } else {
            // wave lines: sines across the frame
            vec2 q_dir = vec2(cos(angle), sin(angle)), q_nr = vec2(-q_dir.y, q_dir.x);
            vec2 q_l = vec2(dot(q_p - q_c, q_dir), dot(q_p - q_c, q_nr));
            float q_off = (q_fi - 0.5 * float(q_n - 1)) * ringSpacing * q_k;
            float q_kk = 6.2831853 / max(waveLength * q_k, 1.0);
            float q_ph = q_h.y * 6.2831853 * angleJitter * 0.01 + aurea.time.x * waveSpeed * 6.2831853;
            float q_y = q_off + waveAmplitude * q_k * sin(q_kk * q_l.x + q_ph);
            float q_sl = waveAmplitude * q_k * q_kk * cos(q_kk * q_l.x + q_ph);
            float q_x0 = mix(-q_diag * 0.5, q_diag * 0.5, q_tr.x), q_x1 = mix(-q_diag * 0.5, q_diag * 0.5, q_tr.y);
            if (q_l.x >= q_x0 && q_l.x <= q_x1) q_d = abs(q_l.y - q_y) / sqrt(1.0 + q_sl * q_sl);
        }
        float q_hw = max(q_w * 0.5, 0.0);
        if (roundCaps < 0.5 && q_st != 4 && q_st != 5 && (q_u <= 0.0 || q_u >= 1.0)) q_d = 1e5;
        float q_cov = 1.0 - smoothstep(q_hw - q_aa, q_hw + q_aa, q_d);
        if (q_cov <= 0.0) continue;
        vec4 q_lc = vec4(sl_col(q_i, q_h2.z), 1.0) * q_cov * opacity * 0.01;
        q_acc = q_lc + q_acc * (1.0 - q_lc.a);
    }
    return c6_comp(q_acc, q_src, int(composite + 0.5));
}
"""


def super_lines():
    g = G()
    g.final(SL_FINAL)
    params = [
        E("style", "Style", ["Radial Burst", "Cartoon Burst", "Speed Lines", "Abstract Strokes", "Rings", "Waves"], 0),
        I("count", "Lines", 16, 1, 96), F("seed", "Random Seed", 1, 0, 10000), PT("center", "Center"),
        A("angle", "Angle", 0, -3600, 3600), F("spread", "Spread (degrees)", 360, 1, 360), F("angleJitter", "Angle Randomness (%)", 30, 0, 100),
        F("innerRadius", "Inner Radius", 120, 0, 4000), F("lineLength", "Line Length", 380, 1, 8000), F("lengthRandom", "Length Randomness (%)", 40, 0, 100),
        F("lineWidth", "Line Width", 14, 0.5, 400), F("widthRandom", "Width Randomness (%)", 30, 0, 100), F("taper", "Taper (%)", 0, 0, 100),
        B("roundCaps", "Round Caps", True),
        F("bandWidth", "Band Width (speed lines, strokes)", 700, 10, 8000), F("ringSpacing", "Ring / Wave Spacing", 40, 1, 2000),
        F("waveLength", "Wave Length", 500, 10, 8000), F("waveAmplitude", "Wave Amplitude", 60, 0, 2000), F("waveSpeed", "Wave Speed (per s)", 0.3, -10, 10),
        F("progress", "Progress (%)", 50, 0, 100), F("lineDuration", "Line Duration (%)", 45, 2, 100),
        F("stagger", "Stagger (%)", 40, 0, 300), E("order", "Order", ["Forward", "Backward", "Random"], 2),
        B("drawOff", "Draw Off After On", True), F("tailDelay", "Tail Delay (%)", 25, 0, 200),
        E("easing", "Easing", EASES, 2),
        B("loopOn", "Loop By Layer Time"), vis(F("loopPeriod", "Loop Period (s)", 1.2, 0.05, 60), "loopOn", True),
        vis(F("loopJitter", "Loop Randomness (%)", 0, 0, 100), "loopOn", True),
        E("colorMode", "Color Mode", ["Single", "Cycle", "Random"], 1), I("colorCount", "Colors", 3, 1, 4),
        C("color1", "Color 1", "#FFFFFF"), C("color2", "Color 2", "#FFCC00"), C("color3", "Color 3", "#FF3366"), C("color4", "Color 4", "#33CCFF"),
        F("opacity", "Opacity (%)", 100, 0, 100),
        E("composite", "Composite", COMP_OPTS, 1),
    ]
    presets = [
        {"name": "Burst", "set": {"style": 0, "count": 18, "progress": 50}},
        {"name": "Cartoon Impact", "set": {"style": 1, "count": 14, "lineWidth": 34, "innerRadius": 160, "lineLength": 300, "colorMode": 0, "color1": "#111111", "drawOff": True}},
        {"name": "Speed Lines", "set": {"style": 2, "count": 40, "lineWidth": 4, "lineLength": 900, "bandWidth": 1100, "colorMode": 0, "loopOn": True, "loopPeriod": 0.6, "loopJitter": 100}},
        {"name": "Abstract Transition", "set": {"style": 3, "count": 8, "lineWidth": 30, "angle": -30, "lineLength": 3000, "stagger": 60, "colorMode": 1, "colorCount": 4}},
        {"name": "Rings Draw On", "set": {"style": 4, "count": 6, "spread": 300, "lineWidth": 10, "drawOff": False, "progress": 70}},
        {"name": "Waves", "set": {"style": 5, "count": 7, "lineWidth": 8, "progress": 100, "drawOff": False, "ringSpacing": 50}},
        {"name": "Firework Loop", "set": {"style": 0, "count": 24, "loopOn": True, "loopPeriod": 1.0, "colorMode": 2, "colorCount": 4, "taper": 70}},
        {"name": "Logo Reveal Burst", "set": {"style": 0, "count": 12, "innerRadius": 260, "lineLength": 160, "lineWidth": 10, "stagger": 20}},
    ]
    return fx("super-lines", "Super Lines", "Super Lines", "Generate",
              "Animated line effects drawn on and off like trimmed paths: radial burst, cartoon burst (tapered"
              " spikes), speed lines, abstract parallel strokes for transitions, rings (arcs) and waves; count,"
              " seed, angle, spread, radius, length, width and their randomness, taper, caps; progress with line"
              " duration, stagger in forward, backward or random order, draw off with tail delay and easing, or a"
              " loop by layer time; up to four colours cycled or random. 8 presets.", params, g.passes, presets=presets)


EFFECTS.append(super_lines())

# ======================================================================================================== Origami
OG_FINAL = C6 + r"""
// grid space: rotated about the layer centre, px
vec2 og_toG(vec2 q_p) { return c6_rot(-gridAngle) * (q_p - aurea.layer.xy * 0.5); }
vec2 og_fromG(vec2 q_g) { return aurea.layer.xy * 0.5 + c6_rot(gridAngle) * q_g; }
float og_s() { return max(pieceSize * px_k(), 4.0); }
// piece id: (i, j, k); k = 0 lower left triangle, 1 upper right triangle, 2 square
ivec3 og_piece(vec2 q_g) {
    vec2 q_q = q_g / og_s();
    ivec2 q_c = ivec2(floor(q_q));
    vec2 q_f = q_q - vec2(q_c);
    if (int(pieceShape + 0.5) == 1) return ivec3(q_c, 2);
    return ivec3(q_c, q_f.y > q_f.x ? 0 : 1);
}
int og_verts(ivec3 q_id, out vec2 q_v[4]) {
    vec2 q_o = vec2(q_id.xy) * og_s(), q_s = vec2(og_s());
    if (q_id.z == 2) { q_v[0] = q_o; q_v[1] = q_o + vec2(q_s.x, 0.0); q_v[2] = q_o + q_s; q_v[3] = q_o + vec2(0.0, q_s.y); return 4; }
    if (q_id.z == 0) { q_v[0] = q_o; q_v[1] = q_o + q_s; q_v[2] = q_o + vec2(0.0, q_s.y); q_v[3] = q_v[2]; return 3; }
    q_v[0] = q_o; q_v[1] = q_o + vec2(q_s.x, 0.0); q_v[2] = q_o + q_s; q_v[3] = q_v[2]; return 3;
}
// neighbour across edge e (edge from v[e] to v[e + 1])
ivec3 og_nb(ivec3 q_id, int q_e) {
    if (q_id.z == 2) return q_e == 0 ? ivec3(q_id.x, q_id.y - 1, 2) : (q_e == 1 ? ivec3(q_id.x + 1, q_id.y, 2) : (q_e == 2 ? ivec3(q_id.x, q_id.y + 1, 2) : ivec3(q_id.x - 1, q_id.y, 2)));
    if (q_id.z == 0) return q_e == 0 ? ivec3(q_id.xy, 1) : (q_e == 1 ? ivec3(q_id.x, q_id.y + 1, 1) : ivec3(q_id.x - 1, q_id.y, 1));
    return q_e == 0 ? ivec3(q_id.x, q_id.y - 1, 0) : (q_e == 1 ? ivec3(q_id.x + 1, q_id.y, 0) : ivec3(q_id.xy, 0));
}
vec2 og_cent(ivec3 q_id) { vec2 q_v[4]; int q_n = og_verts(q_id, q_v); vec2 q_c = q_v[0] + q_v[1] + q_v[2]; if (q_n == 4) q_c += q_v[3]; return q_c / float(q_n); }
float og_key(ivec3 q_id) {
    vec2 q_c = og_cent(q_id);
    float q_d = length(q_c - og_toG(px_pt(origin))) / max(length(aurea.layer.xy), 1.0);
    float q_r = q_hash3(vec3(vec2(q_id.xy) * 2.0 + float(q_id.z), seed * 7.0 + 3.0)).x;
    float q_n = q_noise(vec3(q_c / (og_s() * 4.0), seed)) * 0.5 + 0.5;
    return q_d * 1.6 + (q_r * 0.35 + q_n * 0.25) * randomness * 0.01;
}
// hinge edge: the one shared with the neighbour that unfolds first (or, for a first piece, the edge nearest the origin)
int og_hinge(ivec3 q_id, out bool q_root) {
    vec2 q_v[4]; int q_n = og_verts(q_id, q_v);
    float q_me = og_key(q_id), q_best = q_me; int q_e = -1;
    for (int q_k = 0; q_k < 4; ++q_k) { if (q_k >= q_n) break; float q_kk = og_key(og_nb(q_id, q_k)); if (q_kk < q_best) { q_best = q_kk; q_e = q_k; } }
    q_root = q_e < 0;
    if (q_e < 0) {
        vec2 q_o = og_toG(px_pt(origin)); float q_bd = 1e9;
        for (int q_k = 0; q_k < 4; ++q_k) { if (q_k >= q_n) break; float q_dd = length(0.5 * (q_v[q_k] + q_v[(q_k + 1) % q_n]) - q_o); if (q_dd < q_bd) { q_bd = q_dd; q_e = q_k; } }
    }
    return q_e;
}
// fold amount 0 (flat, done) .. 1 (fully folded away) at the current progress
float og_fold(ivec3 q_id) {
    float q_dur = max(foldDuration * 0.01, 0.01);
    float q_t = progress * 0.01 * (spread * 0.01 + q_dur);
    float q_st = clamp(og_key(q_id) / (1.6 + 0.6 * randomness * 0.01), 0.0, 1.0) * spread * 0.01;
    float q_e = px_ease(clamp((q_t - q_st) / q_dur, 0.0, 1.0), int(easing + 0.5));
    return int(direction + 0.5) == 0 ? 1.0 - q_e : q_e;
}
bool og_inside(vec2 q_q, vec2 q_v[4], int q_n, float q_gap, out float q_edge) {
    q_edge = 1e9;
    float q_sg = 0.0;
    for (int q_k = 0; q_k < 4; ++q_k) {
        if (q_k >= q_n) break;
        vec2 q_a = q_v[q_k], q_b = q_v[(q_k + 1) % q_n];
        vec2 q_e = q_b - q_a;
        float q_cr = q_e.x * (q_q.y - q_a.y) - q_e.y * (q_q.x - q_a.x);
        float q_dd = q_cr / max(length(q_e), 1e-5);
        if (q_k == 0) q_sg = sign(q_dd);
        float q_sd = q_dd * (q_sg == 0.0 ? 1.0 : q_sg);
        q_edge = min(q_edge, q_sd);
    }
    return q_edge >= q_gap;
}
// try piece q_id under pixel q_g: returns colour and height
vec4 og_try(ivec3 q_id, vec2 q_g, out float q_z) {
    q_z = -1e9;
    float q_f = og_fold(q_id);
    if (q_f >= 0.999) return vec4(0.0);
    vec2 q_v[4]; int q_n = og_verts(q_id, q_v);
    bool q_root; int q_e = og_hinge(q_id, q_root);
    vec2 q_h0 = q_v[q_e], q_h1 = q_v[(q_e + 1) % q_n];
    vec2 q_t = normalize(q_h1 - q_h0);
    vec2 q_nr = vec2(-q_t.y, q_t.x);
    if (dot(og_cent(q_id) - q_h0, q_nr) < 0.0) q_nr = -q_nr;      // normal points into the piece
    float q_th = q_f * maxAngle * (int(foldSide + 0.5) == 0 ? 1.0 : -1.0);
    float q_c = cos(q_th), q_s = sin(q_th);
    if (abs(q_c) < 1e-3) return vec4(0.0);
    // perspective about the layer centre (focal length from the perspective amount)
    float q_foc = mix(1e6, length(aurea.layer.xy) * 0.9, perspective * 0.01);
    vec2 q_pp = q_g;
    float q_d = 0.0, q_zz = 0.0;
    for (int q_it = 0; q_it < 3; ++q_it) {
        vec2 q_flat = q_g * (q_foc - q_zz) / q_foc;
        float q_sd = dot(q_flat - q_h0, q_nr);
        q_d = q_sd / q_c;
        q_zz = q_d * q_s;
        q_pp = q_flat + (q_d - q_sd) * q_nr;
    }
    if (q_d < -0.5) return vec4(0.0);
    float q_edge;
    float q_gp = gap * px_k() * 0.5;
    if (!og_inside(q_pp, q_v, q_n, q_gp > 0.0 ? q_gp - 0.5 : -0.75, q_edge)) return vec4(0.0);
    float q_cov = q_gp > 0.0 ? clamp(q_edge - q_gp + 0.5, 0.0, 1.0) : 1.0;
    q_z = q_zz;
    vec4 q_col = texture(aurea_source, px_uv(og_fromG(q_pp)));
    bool q_back = q_c < 0.0;
    float q_light = mix(1.0, 0.55 + 0.45 * abs(q_c) + 0.25 * q_s * sign(q_c), shading * 0.01);
    if (q_back) {
        if (int(backFace + 0.5) == 0) q_col = vec4(backColor.rgb, 1.0) * q_col.a;
        else if (int(backFace + 0.5) == 1) q_col = vec4(q_col.rgb * 0.55, q_col.a);
    }
    q_col.rgb *= q_light;
    if (edgeWidth > 0.0) {
        float q_aa = c6_aa();
        float q_l = 1.0 - smoothstep(edgeWidth * px_k() - q_aa, edgeWidth * px_k() + q_aa, q_edge - gap * px_k() * 0.5);
        q_col = mix(q_col, vec4(edgeColor.rgb, 1.0) * max(q_col.a, edgeOnEmpty > 0.5 ? 1.0 : q_col.a), q_l * edgeColor.a);
    }
    if (fadeIn > 0.0) q_col *= 1.0 - smoothstep(1.0 - fadeIn * 0.01, 1.0, q_f);
    return q_col * q_cov;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_g = og_toG(px_px(uv));
    ivec3 q_id = og_piece(q_g);
    vec4 q_best = vec4(0.0); float q_bz = -1e9;
    // the piece itself and every neighbour that may fold over onto it (or, with perspective, spill a little)
    for (int q_k = -1; q_k < 4; ++q_k) {
        ivec3 q_c = q_k < 0 ? q_id : og_nb(q_id, q_k);
        if (q_k == 3 && q_id.z != 2) break;
        float q_z; vec4 q_v = og_try(q_c, q_g, q_z);
        if (q_v.a > 0.0 && q_z > q_bz) { q_best = q_v + q_best * (1.0 - q_v.a) * step(q_bz, -1e8) ; q_bz = q_z; }
    }
    return q_best;
}
"""


def origami():
    g = G()
    g.final(OG_FINAL)
    params = [
        E("pieceShape", "Pieces", ["Triangles", "Squares"], 0),
        F("pieceSize", "Piece Size", 140, 8, 2000), A("gridAngle", "Grid Angle", 0),
        PT("origin", "Unfold From", (0.15, 0.5)),
        F("progress", "Progress (%)", 50, 0, 100), E("direction", "Direction", ["Unfold (in)", "Fold Away (out)"], 0),
        F("spread", "Spread (%)", 100, 0, 400), F("foldDuration", "Fold Duration (%)", 25, 1, 100),
        F("randomness", "Organic Order (%)", 40, 0, 200), F("seed", "Random Seed", 1, 0, 10000),
        A("maxAngle", "Fold Angle", 180, 10, 180), E("foldSide", "Fold Toward", ["Viewer", "Away"], 0),
        E("easing", "Easing", EASES, 2),
        F("perspective", "Perspective (%)", 50, 0, 100), F("shading", "Shading (%)", 70, 0, 100),
        E("backFace", "Back Face", ["Color", "Darkened Source", "Source"], 0), C("backColor", "Back Color", "#E8E1D4"),
        F("gap", "Gap", 0, 0, 100), F("edgeWidth", "Edge Lines", 0, 0, 40), C("edgeColor", "Edge Color", "#FFFFFF"),
        B("edgeOnEmpty", "Edges Outside Source Alpha", False),
        F("fadeIn", "Fade While Folded (%)", 0, 0, 100),
    ]
    presets = [
        {"name": "Unfold From Left", "set": {"origin": [0.0, 0.5], "progress": 55}},
        {"name": "Square Flaps", "set": {"pieceShape": 1, "pieceSize": 180, "origin": [0.5, 0.5], "randomness": 20}},
        {"name": "Organic Growth", "set": {"randomness": 140, "pieceSize": 80, "origin": [0.5, 0.5], "spread": 160}},
        {"name": "Diamond Tiles", "set": {"pieceShape": 1, "gridAngle": 45, "pieceSize": 120, "edgeWidth": 2}},
        {"name": "Paper Fold Out", "set": {"direction": 1, "backFace": 0, "progress": 45, "shading": 90}},
        {"name": "Mosaic Lines", "set": {"edgeWidth": 1.5, "gap": 4, "pieceSize": 90}},
        {"name": "Flat No Perspective", "set": {"perspective": 0, "shading": 40}},
    ]
    return fx("origami", "Origami", "Origami", "Transition",
              "The layer cut into triangles or squares (any grid angle) that unfold from one another about their"
              " shared edges: each piece hinges on the neighbour that opened before it, the order spreads from a"
              " point with organic randomness, fold angle up to 180 degrees toward or away from the viewer, real"
              " perspective, shading by the fold angle, back faces as colour or source, gaps, edge lines, fade and"
              " easing; unfold in or fold away. 7 presets.", params, g.passes, presets=presets)


EFFECTS.append(origami())
