"""LX stylize tools (independent counterparts of ProductionCrate LaForge stylize plugins).

HyperGlitch          comic-book glitch: random blocks and slices on a timed schedule, RGB misregistration, halftone
                     and stripe overlays in the glitched areas, colour channel swaps and inversions, with styles.
Hologram             projected hologram: colourise, moving scanlines, interlace, flicker, jitter bursts, edge glow
                     from the blurred alpha, noise and chromatic offset.
CRT                  tube monitor: barrel curvature, phosphor masks (aperture grille, shadow mask, slot mask), beam
                     scanlines whose width follows brightness, bloom, convergence error, rolling bar, flicker,
                     interlace, vignette, rounded screen corners and glass reflection.
VHS Master           tape playback: per line jitter, tracking error band, head switching noise, YIQ chroma bandwidth
                     loss with delay, luma ringing, dropouts, tape noise, saturation and level drift.
Halftone             print screens: CMYK, RGB, mono and duotone, five dot shapes, per ink angles, dot gain, AA by
                     derivatives, prefiltered cell colour.
Pixelate             square, hexagon, triangle, round dot and diamond cells, cell averaged colour, grid lines,
                     quantisation, retro palettes and ordered dithering.
ASCII                text mode art from a 5 x 7 dot matrix font, several character ramps, colour modes, glow.
Chromatic Aberration lens fringing with up to 24 spectral samples (smooth rainbow), radial, linear or zoom models,
                     barrel distortion, falloff and edge mask.
Final Grain          film grain: grain stock presets, size, softness, colour and luminance response curves,
                     shadows / mids / highlights amounts, animation and a slight halation.
Rec Overlay          camcorder viewfinder: blinking REC, timecode from the comp time, battery, date, corner marks,
                     thirds grid, centre cross, focus box, all from a 5 x 7 font.

All maths, defaults and presets are written independently.
"""
from lib import F, A, PT, C, B, E, I, LI, vis, visall
from px_common import G, PX, fx, dir_gauss
import lx_font

FONT = lx_font.glsl()

COMMON = r"""
float lx_rand(float q_a, float q_b) { return q_hash1(vec3(q_a, q_b, 7.31)); }
float lx_frame(float q_rate) { return floor(aurea.time.x * max(q_rate, 0.0001)); }
vec3 lx_rgb2yiq(vec3 q_c) { return vec3(dot(q_c, vec3(0.299, 0.587, 0.114)), dot(q_c, vec3(0.596, -0.274, -0.322)), dot(q_c, vec3(0.211, -0.523, 0.312))); }
vec3 lx_yiq2rgb(vec3 q_c) { return vec3(q_c.x + 0.956 * q_c.y + 0.621 * q_c.z, q_c.x - 0.272 * q_c.y - 0.647 * q_c.z, q_c.x - 1.106 * q_c.y + 1.703 * q_c.z); }
float lx_bayer(ivec2 q_p) {      // 8 x 8 ordered dither threshold in (0, 1)
    int q_x = q_p.x & 7, q_y = q_p.y & 7;
    int q_v = 0;
    for (int q_i = 0; q_i < 3; ++q_i) {
        int q_bx = (q_x >> (2 - q_i)) & 1, q_by = (q_y >> (2 - q_i)) & 1;
        q_v = q_v * 4 + ((q_bx ^ q_by) | (q_by << 1));
    }
    return (float(q_v) + 0.5) / 64.0;
}
vec4 lx_src(vec2 q_p) { return texture(aurea_source, px_uv(q_p)); }
"""


# --------------------------------------------------------------------------- HyperGlitch
def hyperglitch():
    g = G()
    g.add(PX + COMMON + r"""
// glitch field: rgb = (block on, slice offset, style switch), a = intensity
vec4 aurea_main(vec2 uv) {
    vec2 q_p = px_px(uv);
    float q_k = px_k();
    float q_fr = lx_frame(rate) + seed * 31.0;
    float q_on = step(1.0 - amount * 0.01, lx_rand(q_fr, 1.0));       // is this frame glitching
    if (alwaysOn > 0.5) q_on = 1.0;
    vec2 q_bs = vec2(blockW, blockH) * q_k;
    vec2 q_cell = floor(q_p / q_bs);
    // nested blocks: big blocks subdivided at random
    float q_r1 = lx_rand(dot(q_cell, vec2(13.1, 71.7)) + q_fr * 3.0, 2.0);
    vec2 q_cell2 = floor(q_p / (q_bs * 0.33));
    float q_r2 = lx_rand(dot(q_cell2, vec2(19.3, 5.7)) + q_fr * 7.0, 3.0);
    float q_blk = step(1.0 - density * 0.01, q_r1) * (0.5 + 0.5 * step(0.4, q_r2));
    // thin slices across the frame
    float q_sl = floor(q_p.y / max(sliceH * q_k, 1.0));
    float q_rs = lx_rand(q_sl + q_fr * 11.0, 4.0);
    float q_slice = step(1.0 - sliceAmount * 0.01, q_rs) * (lx_rand(q_sl, q_fr) * 2.0 - 1.0);
    float q_style = lx_rand(dot(q_cell, vec2(3.3, 9.1)) + q_fr, 5.0);
    return vec4(q_blk, q_slice, q_style, q_on);
}""", "hgf", 1.0)
    g.final(PX + COMMON + r"""
float hg_halftone(vec2 q_p, float q_v, float q_size, float q_ang) {
    vec2 q_q = px_rot(q_p, q_ang) / q_size;
    vec2 q_f = fract(q_q) - 0.5;
    float q_r = sqrt(clamp(q_v, 0.0, 1.0)) * 0.7;
    float q_d = length(q_f) - q_r;
    float q_w = fwidth(q_d) * 0.8 + 1e-4;
    return 1.0 - smoothstep(-q_w, q_w, q_d);
}
vec4 aurea_main(vec2 uv) {
    vec2 q_p = px_px(uv);
    float q_k = px_k();
    vec4 q_g = texture(hgf, uv);
    vec4 q_src = texture(aurea_source, uv);
    float q_on = q_g.a;
    if (q_on < 0.5 || (q_g.r < 0.01 && abs(q_g.g) < 0.01)) {
        // idle frames keep a light permanent misregistration if asked
        if (baseSplit <= 0.0) return q_src;
        vec2 q_o = vec2(baseSplit * q_k, 0.0);
        return vec4(lx_src(q_p - q_o).r, q_src.g, lx_src(q_p + q_o).b, max(q_src.a, max(lx_src(q_p - q_o).a, lx_src(q_p + q_o).a)));
    }
    int q_st = int(style + 0.5);
    float q_fr = lx_frame(rate);
    // displacement: blocks jump horizontally (and a little vertically), slices tear
    vec2 q_d = vec2(0.0);
    q_d.x += q_g.r * (lx_rand(floor(q_p.y / (blockH * q_k)) + q_fr, 9.0) * 2.0 - 1.0) * displace * q_k;
    q_d.y += q_g.r * (lx_rand(floor(q_p.x / (blockW * q_k)) + q_fr, 8.0) * 2.0 - 1.0) * displace * 0.15 * q_k;
    q_d.x += q_g.g * displace * 1.5 * q_k;
    vec2 q_q = q_p - q_d;
    float q_split = rgbSplit * q_k * (0.4 + q_g.r + abs(q_g.g));
    vec2 q_sd = px_rot(vec2(q_split, 0.0), splitAngle);
    vec4 q_c = lx_src(q_q);
    vec4 q_cr = lx_src(q_q - q_sd), q_cb = lx_src(q_q + q_sd);
    vec3 q_rgb = vec3(q_cr.r, q_c.g, q_cb.b);
    float q_a = max(q_c.a, max(q_cr.a, q_cb.a));
    float q_sel = q_g.b;                                   // per block random style choice
    bool q_ht = (q_st == 1 || (q_st == 4 && q_sel < 0.35)) && q_g.r > 0.0;
    bool q_sp = (q_st == 3 || (q_st == 4 && q_sel > 0.35 && q_sel < 0.7)) && q_g.r > 0.0;
    bool q_inv = (q_st == 0 || q_st == 4) && q_sel > 0.86 && q_g.r > 0.0 && invertChance > 0.0 && lx_rand(q_sel * 91.0, q_fr) < invertChance * 0.01;
    if (q_ht) {                                            // comic halftone over the block, misregistered inks
        vec3 q_d3 = px_tosrgb(aurea_unpremultiply(vec4(q_rgb, q_a)).rgb);
        vec3 q_ink = vec3(hg_halftone(q_p + vec2(dotSize * 0.25 * q_k, 0.0), 1.0 - q_d3.r, dotSize * q_k, 0.26),
                          hg_halftone(q_p, 1.0 - q_d3.g, dotSize * q_k, 1.31),
                          hg_halftone(q_p - vec2(dotSize * 0.25 * q_k, 0.0), 1.0 - q_d3.b, dotSize * q_k, 0.79));
        vec3 q_h = px_tolin(1.0 - q_ink);
        q_rgb = mix(q_rgb, q_h * q_a, halftoneMix * 0.01);
    }
    if (q_sp) {                                            // diagonal comic stripes tinted by a pop colour
        float q_s = fract(dot(q_p, vec2(0.7071, 0.7071)) / max(stripeW * q_k, 1.0));
        float q_line = smoothstep(0.45, 0.5, q_s) * smoothstep(1.0, 0.95, q_s);
        q_rgb = mix(q_rgb, popColor.rgb * q_a, q_line * stripeMix * 0.01);
    }
    if (q_st == 2 || (q_st == 4 && q_sel > 0.7)) {         // channel swap and colour pop
        float q_sw = lx_rand(q_sel * 13.0, q_fr);
        if (q_sw < 0.33) q_rgb = q_rgb.gbr; else if (q_sw < 0.66) q_rgb = q_rgb.brg;
        q_rgb = mix(q_rgb, q_rgb * popColor.rgb * 2.0, colorPop * 0.01 * q_g.r);
    }
    if (q_inv) q_rgb = q_a - clamp(q_rgb, 0.0, 1.0);
    // scanline tear noise on slices
    if (abs(q_g.g) > 0.0) q_rgb += vec3(q_hash1(vec3(q_p * 0.5, q_fr)) * noiseAmount * 0.01) * q_a;
    return vec4(max(q_rgb, 0.0), q_a);
}""", ["hgf"])
    p = [E("style", "Style", ["Classic Blocks", "Halftone Pop", "Colour Shift", "Comic Stripes", "Mixed (all)"], 4),
         F("amount", "Glitch Frequency (%)", 60, 0, 100), F("rate", "Changes Per Second", 12, 0.1, 60),
         B("alwaysOn", "Always On", False),
         F("density", "Block Density (%)", 35, 0, 100), F("blockW", "Block Width (px)", 180, 4, 2000),
         F("blockH", "Block Height (px)", 60, 2, 2000),
         F("sliceAmount", "Slice Tears (%)", 25, 0, 100), F("sliceH", "Slice Height (px)", 6, 1, 200),
         F("displace", "Displacement (px)", 60, 0, 1000),
         F("rgbSplit", "RGB Split (px)", 14, 0, 300), A("splitAngle", "Split Angle", 0),
         F("baseSplit", "Idle RGB Split (px)", 0, 0, 100),
         F("dotSize", "Halftone Dot Size (px)", 10, 2, 100), F("halftoneMix", "Halftone Mix (%)", 85, 0, 100),
         F("stripeW", "Stripe Width (px)", 14, 2, 200), F("stripeMix", "Stripe Mix (%)", 60, 0, 100),
         C("popColor", "Pop Colour", "#FF2E88"), F("colorPop", "Colour Pop (%)", 60, 0, 200),
         F("invertChance", "Invert Chance (%)", 40, 0, 100), F("noiseAmount", "Tear Noise (%)", 25, 0, 200),
         I("seed", "Random Seed", 0, 0, 100000)]
    pr = [{"name": "Default Glitch", "set": {}},
          {"name": "Classic Digital", "set": {"style": 0, "rgbSplit": 8, "density": 30}},
          {"name": "Comic Halftone", "set": {"style": 1, "alwaysOn": True, "density": 45, "dotSize": 12}},
          {"name": "Colour Shift", "set": {"style": 2, "alwaysOn": True, "colorPop": 90}},
          {"name": "Comic Stripes", "set": {"style": 3, "alwaysOn": True, "density": 40}},
          {"name": "Subtle Flicker", "set": {"amount": 25, "density": 15, "displace": 20, "rgbSplit": 5}},
          {"name": "Heavy Corruption", "set": {"amount": 95, "density": 70, "displace": 220, "sliceAmount": 60,
                                               "rgbSplit": 40}},
          {"name": "Vertical Split", "set": {"splitAngle": 90, "rgbSplit": 20, "baseSplit": 3}},
          {"name": "Always Misregistered", "set": {"amount": 30, "baseSplit": 6}},
          {"name": "Cyan Pop", "set": {"popColor": "#22E5FF", "style": 4, "alwaysOn": True}}]
    return fx("crates-hyperglitch", "LX Crates HyperGlitch", "Crates HyperGlitch", "Stylize",
              "Comic-book glitch generator: timed random blocks (nested) and slice tears, displacement, RGB"
              " misregistration at any angle, misregistered halftone inks, diagonal comic stripes, channel swaps and"
              " colour pop, inversions and tear noise; five styles and an always-on mode.",
              p, g.passes, presets=pr, margin=100)


# --------------------------------------------------------------------------- Hologram
def hologram():
    g = G()
    g.add(PX + r"""
vec4 aurea_main(vec2 uv) { float q_a = q_downk(aurea_source, uv).a; return vec4(q_a, q_a, q_a, 1.0); }""", "hoa", 0.5)
    t = dir_gauss(g, "hog", "hoa", "edgeWidth", "vec2(1.0, 0.0)", "vec2(0.0, 1.0)", 0.5, prelude=PX)
    g.final(PX + COMMON + r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_p = px_px(uv);
    float q_k = px_k();
    float q_t = aurea.time.x;
    // jitter bursts: whole image and bands shift sideways on random frames
    float q_fr = lx_frame(12.0) + seed * 17.0;
    float q_burst = step(1.0 - glitchAmount * 0.01, lx_rand(q_fr, 1.0));
    float q_band = floor(q_p.y / (40.0 * q_k));
    float q_sh = q_burst * (lx_rand(q_band, q_fr) * 2.0 - 1.0) * jitter * q_k * step(0.6, lx_rand(q_band + 3.0, q_fr));
    q_sh += (q_noise(vec3(q_p.y * 0.01 / q_k, q_t * 6.0, seed)) * 0.5) * wobble * q_k;
    vec2 q_q = q_p + vec2(q_sh, 0.0);
    vec2 q_ca = vec2(chroma * q_k, 0.0);
    vec4 q_c = lx_src(q_q);
    float q_r = lx_src(q_q - q_ca).r, q_b = lx_src(q_q + q_ca).b;
    vec3 q_rgb = vec3(q_r, q_c.g, q_b);
    float q_a = q_c.a;
    // colourise by luminance (keeps detail), with a little of the original hue
    float q_y = px_l(q_rgb);
    vec3 q_col = mix(q_y * holoColor.rgb * 1.6, q_rgb, keepColor * 0.01);
    // scanlines moving up and a second fine interlace
    float q_sl = 0.5 + 0.5 * sin((q_p.y / (lineSpacing * q_k) + q_t * lineSpeed) * 6.2831853);
    q_sl = mix(1.0, smoothstep(0.0, 1.0, q_sl), lineAmount * 0.01);
    float q_il = mix(1.0, 0.75 + 0.25 * step(0.5, fract(q_p.y / (2.0 * q_k))), interlace * 0.01);
    // a slow bright band sweeping down
    float q_sw = fract(q_t * sweepSpeed * 0.1);
    float q_yn = q_p.y / aurea.layer.y;
    float q_band2 = exp(-pow((q_yn - q_sw) / 0.04, 2.0)) * sweep * 0.01;
    // flicker
    float q_fl = 1.0 - flicker * 0.01 * lx_rand(lx_frame(24.0), 2.0);
    // edge glow from the blurred alpha: inside edges light up
    float q_bl = q_up(hogb, uv).r;
    float q_edge = clamp((q_a - q_bl) * 2.5, 0.0, 1.0) + clamp(q_bl - q_a, 0.0, 1.0) * 0.6;
    vec3 q_glow = holoColor.rgb * q_edge * edgeGlow * 0.01 * 2.0;
    float q_n = (q_hash1(vec3(floor(q_p / max(q_k, 0.5)), lx_frame(30.0))) - 0.5) * noise * 0.01;
    vec3 q_o = (q_col * q_sl * q_il + holoColor.rgb * q_band2 * q_a + q_n * q_a) * q_fl * brightness * 0.01;
    float q_oa = q_a * opacity * 0.01 * q_fl;
    q_o = q_o * opacity * 0.01 + q_glow;
    return vec4(max(q_o, 0.0), clamp(max(q_oa, px_l(q_glow)), 0.0, 1.0));
}""", [t])
    p = [C("holoColor", "Hologram Colour", "#3FC8FF"), F("keepColor", "Keep Original Colour (%)", 15, 0, 100),
         F("brightness", "Brightness (%)", 110, 0, 400), F("opacity", "Opacity (%)", 80, 0, 100),
         F("lineSpacing", "Scanline Spacing (px)", 5, 1, 100), F("lineAmount", "Scanlines (%)", 55, 0, 100),
         F("lineSpeed", "Scanline Speed", 4, -100, 100), F("interlace", "Interlace (%)", 30, 0, 100),
         F("sweep", "Sweep Band (%)", 50, 0, 400), F("sweepSpeed", "Sweep Speed", 3, 0, 100),
         F("flicker", "Flicker (%)", 15, 0, 100), F("glitchAmount", "Glitch Bursts (%)", 12, 0, 100),
         F("jitter", "Burst Jitter (px)", 25, 0, 400), F("wobble", "Wobble (px)", 1.5, 0, 50),
         F("chroma", "Chromatic Offset (px)", 3, 0, 100),
         F("edgeWidth", "Edge Glow Width (px)", 12, 0, 200), F("edgeGlow", "Edge Glow (%)", 80, 0, 500),
         F("noise", "Noise (%)", 12, 0, 200), I("seed", "Random Seed", 0, 0, 100000)]
    pr = [{"name": "Blue Projection", "set": {}},
          {"name": "Green Terminal", "set": {"holoColor": "#4DFF8A"}},
          {"name": "Red Alert", "set": {"holoColor": "#FF4A3D", "glitchAmount": 35, "flicker": 35}},
          {"name": "Stable Clean", "set": {"glitchAmount": 0, "flicker": 0, "wobble": 0, "noise": 4}},
          {"name": "Unstable Signal", "set": {"glitchAmount": 55, "jitter": 70, "flicker": 45, "noise": 40}},
          {"name": "Fine Lines", "set": {"lineSpacing": 2.5, "lineAmount": 70, "interlace": 0}},
          {"name": "Golden Display", "set": {"holoColor": "#FFC24A", "keepColor": 30}},
          {"name": "Ghostly", "set": {"opacity": 45, "edgeGlow": 160, "edgeWidth": 25}}]
    return fx("crates-hologram", "LX Crates Hologram", "Crates Hologram", "Stylize",
              "Projected hologram look: colourise by luminance, moving scanlines and interlace, a sweeping bright band,"
              " flicker, random jitter bursts and wobble, chromatic offset, inner and outer edge glow from the blurred"
              " alpha, noise, brightness and opacity.",
              p, g.passes, presets=pr, margin=60)


# --------------------------------------------------------------------------- CRT
def crt():
    g = G()
    g.add(PX + r"""
vec4 aurea_main(vec2 uv) { vec4 q_c = q_downk(aurea_source, uv); float q_m = max(max(q_c.r, q_c.g), q_c.b); return vec4(q_c.rgb * smoothstep(0.2, 1.0, q_m), 1.0); }""",
          "crb", 0.5)
    t = dir_gauss(g, "crg", "crb", "bloomRadius", "vec2(1.0, 0.0)", "vec2(0.0, 1.0)", 0.25, prelude=PX)
    g.final(PX + COMMON + r"""
vec2 cr_curve(vec2 q_n) {      // barrel: q_n in [-1,1]
    vec2 q_c = q_n * (1.0 + curvature * 0.01 * 0.25 * vec2(q_n.y * q_n.y, q_n.x * q_n.x));
    return q_c * (1.0 - curvature * 0.01 * 0.06);
}
vec3 cr_mask(vec2 q_s) {       // phosphor masks in screen px
    int q_m = int(maskType + 0.5);
    float q_w = max(maskSize * px_k(), 1.0);
    vec3 q_o = vec3(1.0);
    if (q_m == 0) return q_o;
    if (q_m == 1) {            // aperture grille: vertical RGB stripes
        float q_i = mod(floor(q_s.x / q_w), 3.0);
        q_o = q_i < 0.5 ? vec3(1.0, 0.0, 0.0) : (q_i < 1.5 ? vec3(0.0, 1.0, 0.0) : vec3(0.0, 0.0, 1.0));
    } else if (q_m == 2) {     // shadow mask: triads offset each row
        float q_row = floor(q_s.y / q_w);
        float q_i = mod(floor(q_s.x / q_w + mod(q_row, 2.0) * 1.5), 3.0);
        q_o = q_i < 0.5 ? vec3(1.0, 0.0, 0.0) : (q_i < 1.5 ? vec3(0.0, 1.0, 0.0) : vec3(0.0, 0.0, 1.0));
        vec2 q_f = fract(q_s / q_w) - 0.5;
        q_o *= smoothstep(0.62, 0.3, length(q_f));
    } else {                   // slot mask: stripes broken into slots, staggered
        float q_cx = floor(q_s.x / q_w);
        float q_i = mod(q_cx, 3.0);
        q_o = q_i < 0.5 ? vec3(1.0, 0.0, 0.0) : (q_i < 1.5 ? vec3(0.0, 1.0, 0.0) : vec3(0.0, 0.0, 1.0));
        float q_y = fract(q_s.y / (q_w * 3.0) + 0.5 * step(2.5, mod(q_cx, 6.0)));
        q_o *= smoothstep(0.0, 0.12, q_y) * smoothstep(1.0, 0.88, q_y);
    }
    return mix(vec3(1.0), q_o * 2.6, maskAmount * 0.01);
}
vec4 aurea_main(vec2 uv) {
    vec2 q_L = aurea.layer.xy;
    vec2 q_p = px_px(uv);
    vec2 q_n = q_p / q_L * 2.0 - 1.0;
    vec2 q_cn = cr_curve(q_n);
    // rounded screen corners
    vec2 q_e = abs(q_cn) - (1.0 - cornerRadius * 0.01 * 0.25);
    float q_cd = length(max(q_e, 0.0)) - cornerRadius * 0.01 * 0.25;
    float q_scr = 1.0 - smoothstep(-0.006, 0.0, q_cd);
    vec2 q_q = (q_cn * 0.5 + 0.5) * q_L;
    float q_t = aurea.time.x;
    // rolling bar and horizontal hold wobble
    q_q.x += sin(q_q.y * 0.05 / px_k() + q_t * 9.0) * wobble * px_k();
    // scanlines: beam profile per line, wider for brighter pixels
    float q_lh = max(lineHeight * px_k(), 1.0);
    float q_line = floor(q_q.y / q_lh);
    float q_fy = fract(q_q.y / q_lh) - 0.5;
    if (interlace > 0.5) q_line += mod(floor(q_t * 30.0), 2.0) * 0.5;
    vec2 q_sp = vec2(q_q.x, (q_line + 0.5) * q_lh);
    vec2 q_conv = vec2(convergence * px_k(), 0.0);
    vec3 q_c;
    q_c.r = lx_src(q_sp - q_conv).r;
    q_c.g = lx_src(q_sp).g;
    q_c.b = lx_src(q_sp + q_conv).b;
    float q_a = lx_src(q_q).a;
    vec3 q_bw = mix(vec3(0.18), vec3(0.5), clamp(px_tosrgb(q_c), 0.0, 1.0));   // beam half width
    vec3 q_beam = exp(-q_fy * q_fy / (2.0 * q_bw * q_bw * 0.25));
    q_c *= mix(vec3(1.0), q_beam * 1.35, scanlines * 0.01);
    q_c *= cr_mask(q_p);
    q_c += q_up(crgb, px_uv(q_q)).rgb * bloom * 0.01;
    float q_roll = fract(q_q.y / q_L.y - q_t * rollSpeed * 0.1);
    q_c *= 1.0 - rollBar * 0.01 * smoothstep(0.0, 0.08, q_roll) * smoothstep(0.2, 0.08, q_roll);
    q_c *= 1.0 - flicker * 0.01 * lx_rand(lx_frame(30.0), 3.0);
    q_c += (q_hash1(vec3(q_p, lx_frame(30.0))) - 0.5) * noise * 0.01;
    float q_vig = 1.0 - vignette * 0.01 * dot(q_cn * 0.7, q_cn * 0.7);
    q_c *= max(q_vig, 0.0) * brightness * 0.01;
    // glass reflection: soft highlight near the top left
    vec2 q_rp = q_cn - vec2(-0.45, -0.55);
    q_c += vec3(exp(-dot(q_rp, q_rp) * 5.0)) * glare * 0.01 * 0.25;
    q_c = max(mix(vec3(px_l(q_c)), q_c, saturation * 0.01), 0.0);
    float q_oa = mix(q_a, 1.0, opaqueScreen) * q_scr;
    q_c = mix(screenColor.rgb * q_scr, q_c * q_scr + screenColor.rgb * (1.0 - q_a) * q_scr, 1.0);
    if (opaqueScreen < 0.5) q_c *= q_a > 0.0 ? 1.0 : 0.0;
    return vec4(max(q_c, 0.0), q_oa);
}""", [t])
    p = [F("curvature", "Screen Curvature (%)", 40, 0, 200), F("cornerRadius", "Corner Rounding (%)", 30, 0, 100),
         E("maskType", "Phosphor Mask", ["None", "Aperture Grille", "Shadow Mask", "Slot Mask"], 1),
         F("maskSize", "Mask Size (px)", 2, 0.5, 30), F("maskAmount", "Mask Strength (%)", 55, 0, 100),
         F("lineHeight", "Scanline Height (px)", 4, 1, 60), F("scanlines", "Scanlines (%)", 70, 0, 100),
         B("interlace", "Interlace", False),
         F("bloom", "Bloom (%)", 60, 0, 500), F("bloomRadius", "Bloom Radius (px)", 14, 0, 200),
         F("convergence", "Convergence Error (px)", 1.2, 0, 30),
         F("rollBar", "Rolling Bar (%)", 12, 0, 100), F("rollSpeed", "Roll Speed", 2, -50, 50),
         F("wobble", "Horizontal Wobble (px)", 0.4, 0, 30), F("flicker", "Flicker (%)", 4, 0, 100),
         F("noise", "Noise (%)", 3, 0, 100), F("vignette", "Vignette (%)", 45, 0, 200),
         F("glare", "Glass Reflection (%)", 25, 0, 200), F("brightness", "Brightness (%)", 115, 0, 400),
         F("saturation", "Saturation (%)", 105, 0, 300),
         C("screenColor", "Screen Black Level", "#050806"), B("opaqueScreen", "Opaque Screen", True)]
    pr = [{"name": "Consumer TV", "set": {}},
          {"name": "Arcade Monitor", "set": {"maskType": 2, "maskSize": 2.5, "curvature": 55, "bloom": 90}},
          {"name": "PC Monitor (slot)", "set": {"maskType": 3, "curvature": 20, "lineHeight": 3}},
          {"name": "Flat Broadcast", "set": {"curvature": 0, "cornerRadius": 0, "glare": 0, "rollBar": 0}},
          {"name": "Old Black And White", "set": {"saturation": 0, "maskType": 0, "rollBar": 30, "flicker": 15,
                                                  "noise": 12}},
          {"name": "Heavy Scanlines", "set": {"lineHeight": 8, "scanlines": 95, "bloom": 120}},
          {"name": "Broken Hold", "set": {"wobble": 6, "rollBar": 45, "rollSpeed": 6, "flicker": 20}},
          {"name": "Green Phosphor", "set": {"saturation": 0, "screenColor": "#020A04", "brightness": 140}}]
    return fx("crates-crt", "LX Crates CRT", "Crates CRT", "Stylize",
              "Tube monitor look: barrel curvature and rounded corners, aperture grille, shadow mask or slot mask"
              " phosphors, beam scanlines whose width follows brightness, interlace, bloom, convergence error,"
              " rolling bar, wobble, flicker, noise, vignette, glass reflection, saturation and black level.",
              p, g.passes, presets=pr)


# --------------------------------------------------------------------------- VHS Master
def vhs_master():
    g = G()
    g.add(PX + COMMON + r"""
// pass 1: tape transport errors, output YIQ
vec4 aurea_main(vec2 uv) {
    vec2 q_p = px_px(uv);
    float q_k = px_k();
    float q_t = aurea.time.x;
    float q_H = aurea.layer.y;
    float q_line = floor(q_p.y / max(q_k, 0.5));
    float q_fr = lx_frame(29.97) + seed * 7.0;
    // per line jitter (time base error)
    float q_j = (q_noise(vec3(q_line * 0.11, q_t * 13.0, seed)) * 0.6 + (lx_rand(q_line, q_fr) - 0.5) * 0.4) * lineJitter * q_k;
    // tracking error: a band that slowly drifts down; lines inside shift and get noisy
    float q_tp = fract(q_t * trackingSpeed * 0.05 + seed * 0.37);
    float q_yn = q_p.y / q_H;
    float q_tb = exp(-pow((q_yn - q_tp) / max(trackingWidth * 0.01, 0.005), 2.0)) * tracking * 0.01;
    q_j += q_tb * (lx_rand(q_line, q_fr + 3.0) * 2.0 - 0.6) * 60.0 * q_k;
    // head switching: bottom lines skew sideways
    float q_hs = smoothstep(0.955, 0.995, q_yn) * headSwitch * 0.01;
    q_j += q_hs * (60.0 + 40.0 * lx_rand(q_line, q_fr)) * q_k;
    // vertical wobble of the whole frame
    float q_vy = sin(q_t * 2.1) * verticalJitter * q_k * (0.5 + 0.5 * lx_rand(q_fr, 5.0));
    vec4 q_c = lx_src(q_p + vec2(q_j, q_vy));
    vec3 q_d = px_tosrgb(aurea_unpremultiply(q_c).rgb);
    vec3 q_y = lx_rgb2yiq(q_d);
    float q_nz = q_tb * step(0.55, lx_rand(q_line, q_fr + 6.0)) + q_hs * 0.6;
    return vec4(q_y, q_c.a + q_nz * 4.0);      // alpha > 1 marks noisy lines
}""", "vhy", 1.0)
    g.add(PX + COMMON + r"""
// pass 2: bandwidth: chroma heavily low-passed and delayed, luma slightly low-passed (horizontal only)
vec4 aurea_main(vec2 uv) {
    float q_tx = aurea.resolution.z;
    float q_cs = max(chromaBlur * px_k() * aurea.layer.z, 0.5);
    float q_ls = max(lumaBlur * px_k() * aurea.layer.z, 0.05);
    float q_del = chromaDelay * px_k() * aurea.layer.z;
    vec3 q_acc = vec3(0.0); vec3 q_w = vec3(0.0);
    for (int q_i = -12; q_i <= 12; ++q_i) {
        float q_x = float(q_i);
        float q_oc = q_x * q_cs / 4.0;
        vec4 q_sc = texture(vhy, uv + vec2((q_oc - q_del) * q_tx, 0.0));
        float q_wc = exp(-q_x * q_x / 32.0);
        float q_ol = q_x * 0.5;
        float q_wl = exp(-q_ol * q_ol / (2.0 * q_ls * q_ls));
        vec4 q_sl = texture(vhy, uv + vec2(q_ol * q_tx, 0.0));
        q_acc += vec3(q_sl.x * q_wl, q_sc.yz * q_wc); q_w += vec3(q_wl, q_wc, q_wc);
    }
    vec3 q_o = q_acc / q_w;
    return vec4(q_o, texture(vhy, uv).a);
}""", "vhb", 1.0, ["vhy"])
    g.final(PX + COMMON + r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_p = px_px(uv);
    float q_k = px_k();
    vec4 q_s = texture(vhb, uv);
    vec4 q_raw = texture(vhy, uv);
    float q_a = clamp(q_raw.a, 0.0, 1.0);
    float q_noisy = max(q_raw.a - q_a, 0.0) * 0.25;
    float q_fr = lx_frame(29.97) + seed * 7.0;
    float q_line = floor(q_p.y / max(q_k, 0.5));
    // luma ringing / sharpening (VCR edge enhancement): unsharp along x
    float q_tx = aurea.resolution.z * 2.0 * q_k * aurea.layer.z;
    float q_yl = texture(vhb, uv - vec2(q_tx, 0.0)).x, q_yr = texture(vhb, uv + vec2(q_tx, 0.0)).x;
    float q_Y = q_s.x + (q_s.x - 0.5 * (q_yl + q_yr)) * sharpen * 0.01 * 2.0;
    vec3 q_yiq = vec3(q_Y, q_s.yz * saturation * 0.01);
    // chroma noise and luma snow
    float q_n = q_hash1(vec3(floor(q_p / vec2(2.0 * q_k, q_k)), q_fr)) - 0.5;
    q_yiq.x += q_n * snow * 0.01 * 0.35;
    q_yiq.yz += (vec2(q_hash1(vec3(floor(q_p / (6.0 * q_k)), q_fr + 1.0)), q_hash1(vec3(floor(q_p / (6.0 * q_k)), q_fr + 2.0))) - 0.5) * chromaNoise * 0.01 * 0.2;
    // dropouts: short white horizontal streaks
    float q_dr = lx_rand(q_line, q_fr + 9.0);
    if (q_dr > 1.0 - dropouts * 0.0005) {
        float q_x0 = lx_rand(q_line, q_fr + 10.0) * aurea.layer.x;
        float q_len = (20.0 + 140.0 * lx_rand(q_line, q_fr + 11.0)) * q_k;
        float q_in = step(q_x0, q_p.x) * step(q_p.x, q_x0 + q_len);
        q_yiq.x = mix(q_yiq.x, 0.95, q_in * smoothstep(q_x0 + q_len, q_x0, q_p.x));
    }
    // noisy lines from tracking / head switching
    float q_ln = q_hash1(vec3(floor(q_p.x / (2.0 * q_k)), q_line, q_fr)) * step(0.4, q_hash1(vec3(floor(q_p.x / (37.0 * q_k)), q_line, q_fr + 4.0)));
    q_yiq.x = mix(q_yiq.x, q_ln, clamp(q_noisy * 0.5, 0.0, 0.8));
    vec3 q_d = lx_yiq2rgb(q_yiq);
    // level drift, tint and black level lift
    q_d = q_d * (1.0 + (lx_rand(q_fr, 12.0) - 0.5) * levelDrift * 0.01) ;
    q_d = mix(q_d, q_d * tapeTint.rgb / max(px_l(tapeTint.rgb), 0.05), tintAmount * 0.01);
    q_d = blackLift * 0.01 * 0.1 + q_d * (1.0 - blackLift * 0.01 * 0.1);
    vec2 q_n2 = q_p / aurea.layer.xy * 2.0 - 1.0;
    q_d *= 1.0 - vignette * 0.01 * 0.35 * dot(q_n2, q_n2);
    vec3 q_lin = px_tolin(clamp(q_d, 0.0, 1.2));
    return vec4(q_lin * q_a, q_a);
}""", ["vhb", "vhy"])
    p = [F("lineJitter", "Line Jitter (px)", 2, 0, 60), F("verticalJitter", "Vertical Jitter (px)", 1, 0, 40),
         F("tracking", "Tracking Error (%)", 45, 0, 100), F("trackingWidth", "Tracking Band Size (%)", 4, 0.5, 40),
         F("trackingSpeed", "Tracking Drift Speed", 2, -40, 40), F("headSwitch", "Head Switching (%)", 60, 0, 100),
         F("chromaBlur", "Chroma Bleed (px)", 10, 0, 80), F("chromaDelay", "Chroma Delay (px)", 4, -40, 40),
         F("lumaBlur", "Luma Softness (px)", 1.2, 0, 20), F("sharpen", "Edge Ringing (%)", 60, 0, 300),
         F("saturation", "Saturation (%)", 85, 0, 300), F("snow", "Tape Noise (%)", 20, 0, 200),
         F("chromaNoise", "Chroma Noise (%)", 25, 0, 200), F("dropouts", "Dropouts", 10, 0, 100),
         F("levelDrift", "Level Drift (%)", 6, 0, 100),
         C("tapeTint", "Tape Tint", "#F2E6FF"), F("tintAmount", "Tint (%)", 20, 0, 100),
         F("blackLift", "Black Lift (%)", 35, 0, 100), F("vignette", "Vignette (%)", 40, 0, 200),
         I("seed", "Random Seed", 0, 0, 100000)]
    pr = [{"name": "Rental Tape", "set": {}},
          {"name": "Clean SP Recording", "set": {"tracking": 0, "headSwitch": 30, "snow": 8, "dropouts": 2,
                                                 "lineJitter": 0.8}},
          {"name": "Worn EP Tape", "set": {"tracking": 75, "chromaBlur": 22, "snow": 55, "dropouts": 40,
                                           "saturation": 70, "lineJitter": 4}},
          {"name": "Bad Tracking", "set": {"tracking": 100, "trackingWidth": 9, "trackingSpeed": 6}},
          {"name": "Home Video 1989", "set": {"tapeTint": "#FFE0C2", "tintAmount": 35, "saturation": 110}},
          {"name": "Paused Frame", "set": {"tracking": 90, "trackingSpeed": 0, "lineJitter": 6, "verticalJitter": 6}},
          {"name": "Colour Bleed", "set": {"chromaBlur": 40, "chromaDelay": 12, "saturation": 140}},
          {"name": "Black And White Dub", "set": {"saturation": 0, "snow": 40, "sharpen": 120}}]
    return fx("crates-vhs-master", "LX Crates VHS Master", "Crates VHS Master", "Stylize",
              "Analogue tape playback: per line time base jitter, vertical jitter, a drifting tracking error band with"
              " noisy torn lines, head switching skew at the bottom, YIQ colour with low chroma bandwidth and delay,"
              " luma softness and edge ringing, tape and chroma noise, dropouts, level drift, tint, black lift and"
              " vignette.",
              p, g.passes, presets=pr)


# --------------------------------------------------------------------------- Halftone
HT_COMMON = r"""
float ht_shape(vec2 q_f, float q_v) {     // signed coverage distance for a cell; q_f in [-0.5, 0.5]
    int q_s = int(dotShape + 0.5);
    float q_a = clamp(q_v, 0.0, 1.0);
    if (q_s == 0) return length(q_f) - sqrt(q_a / 3.14159265);
    if (q_s == 1) return max(abs(q_f.x), abs(q_f.y)) - sqrt(q_a) * 0.5;
    if (q_s == 2) return abs(q_f.y) - q_a * 0.5;
    if (q_s == 3) return (abs(q_f.x) + abs(q_f.y)) - sqrt(q_a * 0.5);
    float q_w = 0.5 * (1.0 - sqrt(1.0 - q_a));            // cross
    return min(abs(q_f.x), abs(q_f.y)) - q_w;
}
float ht_ink(vec2 q_p, float q_v, float q_ang, float q_size) {
    vec2 q_q = px_rot(q_p - px_pt(center), q_ang) / q_size;
    vec2 q_f = fract(q_q) - 0.5;
    float q_d = ht_shape(q_f, q_v);
    float q_w = fwidth(q_d) * (0.7 + softness * 0.02) + 1e-4;
    return 1.0 - smoothstep(-q_w, q_w, q_d);
}
"""


def halftone():
    g = G()
    t = dir_gauss(g, "htp", "aurea_source", "cellSize * 0.35", "vec2(1.0, 0.0)", "vec2(0.0, 1.0)", 0.5, prelude=PX)
    g.final(PX + HT_COMMON + r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_p = px_px(uv);
    float q_k = px_k();
    vec4 q_src = texture(aurea_source, uv);
    vec4 q_b = q_up(htpb, uv);
    float q_a = q_b.a;
    vec3 q_c = px_tosrgb(aurea_unpremultiply(q_b).rgb);
    q_c = clamp((q_c - 0.5) * contrast * 0.01 + 0.5 + brightness * 0.01, 0.0, 1.0);
    float q_sz = max(cellSize * q_k, 1.0);
    float q_gain = dotGain * 0.01;
    int q_m = int(colorMode + 0.5);
    vec3 q_out;
    if (q_m == 0) {                    // CMYK with grey component replacement
        float q_K = 1.0 - max(max(q_c.r, q_c.g), q_c.b);
        q_K *= blackGen * 0.01;
        vec3 q_cmy = (1.0 - q_c - q_K) / max(1.0 - q_K, 1e-3);
        float q_ic = ht_ink(q_p, q_cmy.r * (1.0 + q_gain), angle + 0.2618, q_sz);
        float q_im = ht_ink(q_p, q_cmy.g * (1.0 + q_gain), angle + 1.3090, q_sz);
        float q_iy = ht_ink(q_p, q_cmy.b * (1.0 + q_gain), angle, q_sz);
        float q_ik = ht_ink(q_p, q_K * (1.0 + q_gain), angle + 0.7854, q_sz);
        vec3 q_paper = paperColor.rgb;
        q_out = q_paper * (1.0 - q_ic * vec3(1.0, 0.0, 0.0)) * (1.0 - q_im * vec3(0.0, 1.0, 0.0)) * (1.0 - q_iy * vec3(0.0, 0.0, 1.0));
        q_out *= 1.0 - q_ik * 0.95;
    } else if (q_m == 1) {             // RGB light dots on black (additive)
        q_out = vec3(ht_ink(q_p, q_c.r, angle + 0.2618, q_sz), ht_ink(q_p, q_c.g, angle + 1.3090, q_sz), ht_ink(q_p, q_c.b, angle, q_sz));
    } else {                           // mono / duotone: one screen
        float q_y = dot(q_c, vec3(0.2126, 0.7152, 0.0722));
        float q_i = ht_ink(q_p, (1.0 - q_y) * (1.0 + q_gain), angle + 0.7854, q_sz);
        vec3 q_ink = q_m == 2 ? inkColor.rgb : mix(inkColor.rgb, ink2Color.rgb, smoothstep(0.2, 0.8, q_y));
        q_out = mix(paperColor.rgb, q_ink, q_i);
    }
    vec3 q_lin = px_tolin(q_out);
    vec3 q_orig = aurea_unpremultiply(q_src).rgb;
    q_lin = mix(q_orig, q_lin, mixAmount * 0.01);
    float q_oa = transparentPaper > 0.5 ? clamp(1.0 - px_l(q_out), 0.0, 1.0) * q_src.a : q_src.a;
    if (transparentPaper > 0.5) q_lin = q_m == 1 ? q_lin : q_lin;
    return vec4(q_lin * q_oa, q_oa);
}""", [t])
    p = [E("colorMode", "Colour Mode", ["CMYK", "RGB (light)", "Mono", "Duotone"], 0),
         F("cellSize", "Dot Size (px)", 10, 2, 200), A("angle", "Screen Angle", 0),
         E("dotShape", "Dot Shape", ["Round", "Square", "Line", "Diamond", "Cross"], 0),
         F("softness", "Edge Softness", 10, 0, 100), F("dotGain", "Dot Gain (%)", 0, -50, 100),
         F("blackGen", "Black Generation (%)", 80, 0, 100),
         F("contrast", "Contrast (%)", 100, 0, 400), F("brightness", "Brightness (%)", 0, -100, 100),
         C("paperColor", "Paper Colour", "#F7F2E6"), C("inkColor", "Ink Colour", "#1A1A1A"),
         C("ink2Color", "Second Ink (duotone)", "#E0473D"),
         PT("center", "Screen Origin", (0.5, 0.5)), B("transparentPaper", "Transparent Paper", False),
         F("mixAmount", "Mix (%)", 100, 0, 100)]
    pr = [{"name": "Newsprint CMYK", "set": {}},
          {"name": "Comic Big Dots", "set": {"cellSize": 22, "contrast": 130, "paperColor": "#FFF6D8"}},
          {"name": "Pop Art Duotone", "set": {"colorMode": 3, "inkColor": "#202060", "ink2Color": "#FF3D7F",
                                              "cellSize": 16}},
          {"name": "Mono Newspaper", "set": {"colorMode": 2, "cellSize": 7, "angle": 45}},
          {"name": "Line Screen", "set": {"colorMode": 2, "dotShape": 2, "cellSize": 8, "angle": 30}},
          {"name": "Diamond Print", "set": {"dotShape": 3, "cellSize": 12}},
          {"name": "RGB Light Dots", "set": {"colorMode": 1, "cellSize": 9}},
          {"name": "Cross Stitch", "set": {"dotShape": 4, "colorMode": 2, "cellSize": 12, "inkColor": "#7A1E1E"}},
          {"name": "Ink Only (transparent)", "set": {"colorMode": 2, "transparentPaper": True}}]
    return fx("crates-halftone", "LX Crates Halftone", "Crates Halftone", "Stylize",
              "Print halftone: CMYK with black generation and per-ink screen angles, additive RGB dots, mono and"
              " duotone; round, square, line, diamond or cross dots by area coverage, dot gain, derivative"
              " anti-aliasing, prefiltered cell colour, contrast, paper and ink colours, transparent paper.",
              p, g.passes, presets=pr)


# --------------------------------------------------------------------------- Pixelate
def pixelate():
    g = G()
    g.final(PX + COMMON + r"""
// cell centre and local coordinate for the chosen tiling (layer px)
vec2 pz_cell(vec2 q_p, float q_s, out vec2 q_loc, out float q_edge) {
    int q_sh = int(cellShape + 0.5);
    vec2 q_asp = vec2(1.0, aspect * 0.01);
    vec2 q_q = px_rot(q_p - px_pt(origin), -rotation) / (q_s * q_asp);
    vec2 q_c;
    if (q_sh == 1) {                   // hexagons (pointy top)
        vec2 q_r = vec2(1.0, 1.7320508);
        vec2 q_h = q_r * 0.5;
        vec2 q_a = mod(q_q, q_r) - q_h, q_b = mod(q_q - q_h, q_r) - q_h;
        vec2 q_g = dot(q_a, q_a) < dot(q_b, q_b) ? q_a : q_b;
        q_c = q_q - q_g; q_loc = q_g;
        vec2 q_ab = abs(q_g);
        q_edge = 0.5 - max(dot(q_ab, normalize(vec2(1.0, 1.7320508))), q_ab.x);
    } else if (q_sh == 2) {            // triangles
        vec2 q_t = vec2(q_q.x + q_q.y * 0.57735, q_q.y * 1.1547);
        vec2 q_i = floor(q_t); vec2 q_f = fract(q_t);
        float q_up = step(1.0, q_f.x + q_f.y);
        vec2 q_ct = q_i + (q_up > 0.5 ? vec2(2.0 / 3.0) : vec2(1.0 / 3.0));
        q_c = vec2(q_ct.x - q_ct.y * 0.5, q_ct.y * 0.8660254);
        q_loc = q_q - q_c;
        q_edge = min(min(q_f.x, q_f.y), abs(1.0 - q_f.x - q_f.y)) * 0.8;
    } else if (q_sh == 4) {            // diamonds
        vec2 q_r = px_rot(q_q, 0.7853982) * 1.4142;
        vec2 q_i = floor(q_r) + 0.5;
        q_c = px_rot(q_i / 1.4142, -0.7853982);
        vec2 q_f = fract(q_r) - 0.5; q_loc = q_f;
        q_edge = 0.5 - max(abs(q_f.x), abs(q_f.y));
    } else {                           // squares and round dots
        q_c = floor(q_q) + 0.5;
        q_loc = q_q - q_c;
        q_edge = 0.5 - max(abs(q_loc.x), abs(q_loc.y));
        if (q_sh == 3) q_edge = 0.5 * dotSize * 0.01 - length(q_loc);
    }
    return px_rot(q_c * q_s * q_asp, rotation) + px_pt(origin);
}
vec3 pz_palette(vec3 q_c, float q_th) {
    int q_pm = int(palette + 0.5);
    if (q_pm == 0) {
        float q_n = max(levels - 1.0, 1.0);
        return floor(q_c * q_n + q_th) / q_n;
    }
    // fixed palettes (sRGB), pick the nearest after a dither offset
    vec3 q_x = q_c + (q_th - 0.5) / 4.0;
    vec3 q_best = vec3(0.0); float q_bd = 1e9;
    for (int q_i = 0; q_i < 16; ++q_i) {
        vec3 q_p;
        if (q_pm == 1) {      // four green shades
            if (q_i >= 4) break;
            q_p = mix(vec3(0.06, 0.22, 0.06), vec3(0.61, 0.74, 0.06), float(q_i) / 3.0);
        } else if (q_pm == 2) {   // four tone cyan / magenta / white / black
            if (q_i >= 4) break;
            q_p = q_i == 0 ? vec3(0.0) : (q_i == 1 ? vec3(0.33, 1.0, 1.0) : (q_i == 2 ? vec3(1.0, 0.33, 1.0) : vec3(1.0)));
        } else if (q_pm == 3) {   // 16 colour RGBI
            float q_ii = float(q_i >> 3 & 1);
            q_p = vec3(float(q_i >> 2 & 1), float(q_i >> 1 & 1), float(q_i & 1)) * 0.66 + q_ii * 0.33;
        } else {                  // grey ramp of 8
            if (q_i >= 8) break;
            q_p = vec3(float(q_i) / 7.0);
        }
        float q_d = dot(q_x - q_p, q_x - q_p);
        if (q_d < q_bd) { q_bd = q_d; q_best = q_p; }
    }
    return q_best;
}
vec4 aurea_main(vec2 uv) {
    vec2 q_p = px_px(uv);
    float q_s = max(cellSize * px_k(), 1.0);
    vec2 q_loc; float q_edge;
    vec2 q_c = pz_cell(q_p, q_s, q_loc, q_edge);
    // average the cell: 4 x 4 grid of taps inside the cell
    vec4 q_acc = vec4(0.0);
    for (int q_j = 0; q_j < 4; ++q_j) for (int q_i = 0; q_i < 4; ++q_i) {
        vec2 q_o = (vec2(float(q_i), float(q_j)) + 0.5) / 4.0 - 0.5;
        q_acc += lx_src(q_c + q_o * q_s * 0.9);
    }
    q_acc /= 16.0;
    float q_a = q_acc.a;
    vec3 q_d = px_tosrgb(aurea_unpremultiply(q_acc).rgb);
    float q_th = dither > 0.5 ? lx_bayer(ivec2(floor(q_c / q_s * 1.0 + 1000.0))) : 0.5;
    if (palette > 0.5 || levels < 255.5) q_d = pz_palette(q_d, q_th);
    vec3 q_o = px_tolin(q_d);
    // grid lines / gaps between cells
    float q_w = gridWidth * px_k() / q_s;
    float q_aa = fwidth(q_edge) + 1e-4;
    float q_in = smoothstep(q_w - q_aa, q_w + q_aa, q_edge);
    if (int(cellShape + 0.5) == 3) q_in = smoothstep(-q_aa, q_aa, q_edge);
    vec3 q_rgb = mix(gridColor.rgb, q_o, q_in);
    float q_oa = mix(q_a * gridOpacity * 0.01, q_a, q_in);
    vec4 q_out = vec4(q_rgb * q_oa, q_oa);
    return mix(texture(aurea_source, uv), q_out, mixAmount * 0.01);
}""")
    p = [E("cellShape", "Cell Shape", ["Square", "Hexagon", "Triangle", "Round Dots", "Diamond"], 0),
         F("cellSize", "Cell Size (px)", 16, 1, 500), F("aspect", "Cell Aspect (%)", 100, 10, 1000),
         A("rotation", "Rotation", 0), PT("origin", "Grid Origin", (0.5, 0.5)),
         F("dotSize", "Dot Size (%)", 90, 5, 141),
         F("gridWidth", "Gap Width (px)", 0, 0, 50), C("gridColor", "Gap Colour", "#000000"),
         F("gridOpacity", "Gap Opacity (%)", 100, 0, 100),
         E("palette", "Palette", ["Levels", "Four Greens", "Four Tone Cyan/Magenta", "16 Colour RGBI", "Grey 8"], 0),
         F("levels", "Colour Levels", 256, 2, 256), B("dither", "Ordered Dither", False),
         F("mixAmount", "Mix (%)", 100, 0, 100)]
    pr = [{"name": "Classic Pixels", "set": {}},
          {"name": "8-bit Retro", "set": {"cellSize": 10, "levels": 4, "dither": True}},
          {"name": "Four Greens", "set": {"cellSize": 8, "palette": 1, "dither": True}},
          {"name": "Four Tone", "set": {"cellSize": 8, "palette": 2, "dither": True}},
          {"name": "16 Colours", "set": {"cellSize": 6, "palette": 3, "dither": True}},
          {"name": "Hexagon Mosaic", "set": {"cellShape": 1, "cellSize": 22, "gridWidth": 1.5}},
          {"name": "Triangle Mosaic", "set": {"cellShape": 2, "cellSize": 30}},
          {"name": "LED Wall", "set": {"cellShape": 3, "cellSize": 12, "dotSize": 80, "gridColor": "#050505"}},
          {"name": "Diamond Tiles", "set": {"cellShape": 4, "cellSize": 26, "gridWidth": 1}},
          {"name": "Censor Blocks", "set": {"cellSize": 40}},
          {"name": "Tall Pixels", "set": {"aspect": 250, "cellSize": 12}}]
    return fx("crates-pixelate", "LX Crates Pixelate", "Crates Pixelate", "Stylize",
              "Pixelation effects: square, hexagon, triangle, round dot (LED) and diamond cells with cell averaged"
              " colour (16 taps), size, aspect, rotation and origin, gaps with colour and opacity, colour levels,"
              " retro palettes (four greens, four tone, 16 colours, grey) and 8 x 8 ordered dithering.",
              p, g.passes, presets=pr)


# --------------------------------------------------------------------------- ASCII
RAMPS = {
    "Standard": " .:-=+*#%@",
    "Blocks": " \x01\x02\x03\x04",
    "Binary": " 01",
    "Letters": " .ILTFEHMW",
    "Numbers": " .1723456890",
}


def ascii_fx():
    names = list(RAMPS)
    tables = []
    for n in names:
        tables.append([lx_font.code(c) for c in RAMPS[n]])
    flat = []
    offs = []
    for t in tables:
        offs.append(len(flat))
        flat += t
    lens = [len(t) for t in tables]
    ramp_glsl = (f"const int ASR[{len(flat)}] = int[]({', '.join(map(str, flat))});\n"
                 f"const int ASO[{len(offs)}] = int[]({', '.join(map(str, offs))});\n"
                 f"const int ASL[{len(lens)}] = int[]({', '.join(map(str, lens))});\n")
    g = G()
    t = dir_gauss(g, "asp", "aurea_source", "cellSize * 0.3", "vec2(1.0, 0.0)", "vec2(0.0, 1.0)", 0.5, prelude=PX)
    g.final(PX + COMMON + FONT + ramp_glsl + r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_p = px_px(uv);
    float q_k = px_k();
    vec2 q_cs = vec2(cellSize, cellSize * 1.4) * q_k;          // 5 x 7 cells
    vec2 q_ci = floor(q_p / q_cs);
    vec2 q_cc = (q_ci + 0.5) * q_cs;
    vec4 q_b = q_up(aspb, px_uv(q_cc));
    float q_a = q_b.a;
    vec3 q_c = px_tosrgb(aurea_unpremultiply(q_b).rgb);
    float q_y = dot(q_c, vec3(0.2126, 0.7152, 0.0722));
    q_y = clamp((q_y - 0.5) * contrast * 0.01 + 0.5 + brightness * 0.01, 0.0, 1.0);
    if (invert > 0.5) q_y = 1.0 - q_y;
    int q_r = int(ramp + 0.5);
    int q_n = ASL[q_r];
    float q_tv = q_y;
    if (animate > 0.5) q_tv = clamp(q_tv + (q_hash1(vec3(q_ci, lx_frame(changeRate))) - 0.5) * 0.15, 0.0, 1.0);
    int q_idx = clamp(int(q_tv * float(q_n) - 0.001), 0, q_n - 1);
    int q_g = ASR[ASO[q_r] + q_idx];
    vec2 q_u = fract(q_p / q_cs);
    q_u = (q_u - 0.5) / (1.0 - spacing * 0.01) + 0.5;          // gap between characters
    float q_on = (q_u.x < 0.0 || q_u.x > 1.0 || q_u.y < 0.0 || q_u.y > 1.0) ? 0.0 : lx_glyph(q_g, q_u, roundDots);
    int q_cm = int(colorMode + 0.5);
    vec3 q_fg = q_cm == 0 ? q_c : (q_cm == 1 ? textColor.rgb : mix(textColor.rgb, text2Color.rgb, q_y));
    q_fg = px_tolin(q_fg) * brightGain;
    vec3 q_bg = bgColor.rgb;
    float q_bga = bgOpacity * 0.01;
    vec3 q_rgb = mix(q_bg * q_bga, q_fg, q_on);
    float q_oa = max(q_on, q_bga) * (keepAlpha > 0.5 ? q_a : 1.0);
    return vec4(q_rgb * (keepAlpha > 0.5 ? q_a : 1.0), q_oa);
}""", [t])
    p = [E("ramp", "Characters", names, 0), F("cellSize", "Character Width (px)", 10, 3, 200),
         F("spacing", "Spacing (%)", 12, 0, 60), B("roundDots", "Round Dots (LED)", False),
         F("contrast", "Contrast (%)", 120, 0, 400), F("brightness", "Brightness (%)", 0, -100, 100),
         B("invert", "Invert", False),
         E("colorMode", "Colour", ["Original", "Single Colour", "Two Colour Ramp"], 0),
         C("textColor", "Text Colour", "#39FF6A"), C("text2Color", "Bright Text Colour", "#E8FFF0"),
         F("brightGain", "Text Brightness", 1.0, 0, 8),
         C("bgColor", "Background Colour", "#000000"), F("bgOpacity", "Background Opacity (%)", 100, 0, 100),
         B("keepAlpha", "Keep Layer Alpha", True),
         B("animate", "Shimmer", False), F("changeRate", "Shimmer Rate (per s)", 12, 0.1, 60)]
    pr = [{"name": "Colour ASCII", "set": {}},
          {"name": "Green Terminal", "set": {"colorMode": 1, "brightGain": 1.4}},
          {"name": "Amber Monitor", "set": {"colorMode": 1, "textColor": "#FFB33A", "brightGain": 1.3}},
          {"name": "Matrix Binary", "set": {"ramp": 2, "colorMode": 2, "animate": True, "cellSize": 8}},
          {"name": "Block Shades", "set": {"ramp": 1, "spacing": 0, "cellSize": 8}},
          {"name": "Tiny Text", "set": {"cellSize": 5, "spacing": 5}},
          {"name": "LED Ticker", "set": {"roundDots": True, "colorMode": 1, "textColor": "#FF3B2F", "ramp": 4}},
          {"name": "Ink On Paper", "set": {"colorMode": 1, "textColor": "#1B1B1B", "bgColor": "#F5F0E6",
                                           "invert": True}}]
    return fx("crates-ascii", "LX Crates ASCII", "Crates ASCII", "Stylize",
              "Text mode art: each cell picks a character by brightness from a ramp (standard, block shades, binary,"
              " letters, numbers) drawn with a 5 x 7 dot matrix font, square or LED dots, prefiltered cell colour,"
              " contrast, invert, original / single / two colour ramp, background, alpha and shimmer.",
              p, g.passes, presets=pr)


# --------------------------------------------------------------------------- Chromatic Aberration
def chromatic():
    g = G()
    g.final(PX + COMMON + r"""
vec2 ca_warp(vec2 q_p, float q_t) {        // q_t in [-1, 1]: -1 red end, +1 blue end
    vec2 q_c = px_pt(center);
    vec2 q_d = q_p - q_c;
    float q_R = length(aurea.layer.xy) * 0.5;
    float q_r = length(q_d) / q_R;
    float q_f = pow(clamp(q_r, 0.0, 2.0), max(falloff, 0.01));
    int q_m = int(model + 0.5);
    vec2 q_o;
    if (q_m == 0) q_o = q_d * amount * 0.0004 * q_f;                         // radial (lateral CA)
    else if (q_m == 1) q_o = vec2(cos(angle), sin(angle)) * amount * 0.25 * px_k(); // linear shift
    else q_o = q_d * amount * 0.0004;                                     // zoom (uniform scale per channel)
    // barrel distortion applied to all channels
    vec2 q_b = q_d * (1.0 + distortion * 0.01 * 0.25 * q_r * q_r);
    return q_c + q_b + q_o * q_t;
}
vec4 aurea_main(vec2 uv) {
    vec2 q_p = px_px(uv);
    int q_n = int(clamp(samples, 3.0, 24.0));
    vec3 q_acc = vec3(0.0), q_w = vec3(0.0);
    float q_aacc = 0.0;
    float q_j = q_ign(gl_FragCoord.xy) - 0.5;
    for (int q_i = 0; q_i < 24; ++q_i) {
        if (q_i >= q_n) break;
        float q_t = (float(q_i) + 0.5 + q_j * smoothness * 0.01) / float(q_n);
        vec3 q_wt = q_n <= 3 ? (q_i == 0 ? vec3(1.0, 0.0, 0.0) : (q_i == 1 ? vec3(0.0, 1.0, 0.0) : vec3(0.0, 0.0, 1.0))) : q_spectrum(q_t);
        vec4 q_s = lx_src(ca_warp(q_p, (q_t * 2.0 - 1.0) * (invertOrder > 0.5 ? -1.0 : 1.0)));
        q_acc += q_s.rgb * q_wt; q_w += q_wt; q_aacc += q_s.a;
    }
    vec3 q_rgb = q_acc / max(q_w, vec3(1e-4));
    float q_a = q_aacc / float(q_n);
    vec4 q_ca = vec4(q_rgb, max(q_a, max(max(q_rgb.r, q_rgb.g), q_rgb.b) > 0.0 ? q_a : 0.0));
    vec4 q_src = lx_src(ca_warp(q_p, 0.0));
    float q_mask = 1.0;
    if (edgeOnly > 0.0) {
        float q_r = length(q_p - px_pt(center)) / (length(aurea.layer.xy) * 0.5);
        q_mask = smoothstep(edgeOnly * 0.01 * 0.8, edgeOnly * 0.01 * 0.8 + 0.3, q_r);
    }
    return mix(q_src, q_ca, q_mask * mixAmount * 0.01);
}""")
    p = [F("amount", "Amount", 20, 0, 500), E("model", "Model", ["Radial (lens)", "Linear Shift", "Zoom"], 0),
         PT("center", "Centre", (0.5, 0.5)), A("angle", "Shift Angle", 0),
         F("falloff", "Falloff From Centre", 1.0, 0, 4), I("samples", "Spectral Samples (3 = RGB)", 12, 3, 24),
         F("smoothness", "Sample Smoothing (%)", 100, 0, 100), B("invertOrder", "Swap Red / Blue", False),
         F("distortion", "Lens Distortion (%)", 0, -100, 100), F("edgeOnly", "Clear Centre (%)", 0, 0, 100),
         F("mixAmount", "Mix (%)", 100, 0, 100)]
    pr = [{"name": "Lens Fringe", "set": {}},
          {"name": "Subtle Realistic", "set": {"amount": 8, "falloff": 1.6}},
          {"name": "Strong Rainbow", "set": {"amount": 70, "samples": 24}},
          {"name": "RGB Split", "set": {"samples": 3, "model": 1, "amount": 25}},
          {"name": "Zoom Spectrum", "set": {"model": 2, "amount": 40, "samples": 18}},
          {"name": "Fisheye Edge", "set": {"amount": 35, "distortion": 40, "edgeOnly": 40}},
          {"name": "Vertical Shift", "set": {"model": 1, "angle": 90, "amount": 15}},
          {"name": "Glitch Offset", "set": {"samples": 3, "model": 1, "amount": 60, "smoothness": 0}}]
    return fx("crates-chromatic-aberration", "LX Crates Chromatic Aberration", "Crates Chromatic Aberration",
              "Distort",
              "Lens fringing: up to 24 spectrally weighted samples (smooth rainbow edges) or a plain RGB split; radial"
              " (lateral), linear shift or zoom models, centre, falloff, lens barrel / pincushion, clear centre mask"
              " and mix.",
              p, g.passes, presets=pr, margin=60)


# --------------------------------------------------------------------------- Final Grain
STOCKS = ["Custom", "Fine 50 (35mm)", "Daylight 250 (35mm)", "Tungsten 500 (35mm)", "16mm Reversal", "Super 8",
          "Digital Sensor Noise"]


def final_grain():
    g = G()
    g.add(PX + COMMON + r"""
// grain field at full resolution: three channels of band limited noise
vec4 aurea_main(vec2 uv) {
    vec2 q_p = px_px(uv) / max(grainSize * px_k(), 0.25);
    float q_fr = animated > 0.5 ? lx_frame(max(grainRate, 0.1)) : 0.0;
    vec3 q_o = vec3(q_fr * 13.7, q_fr * 5.3, seed);
    vec3 q_n;
    for (int q_c = 0; q_c < 3; ++q_c) {
        vec3 q_q = vec3(q_p, float(q_c) * 19.1) + q_o;
        // two octaves of value noise plus white hash: crystals of varying size
        float q_a = q_noise(q_q * 1.0) * 0.6 + q_noise(q_q * 2.1 + 3.3) * 0.3 + (q_hash1(vec3(floor(q_p * 1.5), float(q_c) + q_fr * 3.1 + seed)) - 0.5) * 0.7;
        q_n[q_c] = q_a;
    }
    return vec4(q_n, 1.0);
}""", "fgn", 1.0)
    t = dir_gauss(g, "fgs", "fgn", "softness * 0.01 * grainSize * 0.6", "vec2(1.0, 0.0)", "vec2(0.0, 1.0)", 1.0, prelude=PX)
    g.final(PX + COMMON + r"""
void fg_stock(out float q_amt, out float q_col, out float q_sh, out float q_mid, out float q_hi) {
    int q_s = int(stock + 0.5);
    q_amt = amount; q_col = colorAmount; q_sh = shadows; q_mid = mids; q_hi = highlights;
    if (q_s == 1) { q_amt = 18.0; q_col = 25.0; q_sh = 70.0; q_mid = 100.0; q_hi = 40.0; }
    else if (q_s == 2) { q_amt = 32.0; q_col = 40.0; q_sh = 90.0; q_mid = 100.0; q_hi = 45.0; }
    else if (q_s == 3) { q_amt = 48.0; q_col = 55.0; q_sh = 120.0; q_mid = 100.0; q_hi = 55.0; }
    else if (q_s == 4) { q_amt = 60.0; q_col = 45.0; q_sh = 80.0; q_mid = 100.0; q_hi = 70.0; }
    else if (q_s == 5) { q_amt = 85.0; q_col = 60.0; q_sh = 110.0; q_mid = 100.0; q_hi = 60.0; }
    else if (q_s == 6) { q_amt = 30.0; q_col = 90.0; q_sh = 160.0; q_mid = 70.0; q_hi = 15.0; }
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    float q_a = q_src.a;
    vec3 q_c = aurea_unpremultiply(q_src).rgb;
    vec3 q_d = px_tosrgb(q_c);
    vec3 q_n = texture(fgsb, uv).rgb;
    float q_amt, q_col, q_sh, q_mid, q_hi;
    fg_stock(q_amt, q_col, q_sh, q_mid, q_hi);
    // response: grain visibility by display luminance (shadows / mids / highlights)
    float q_y = dot(q_d, vec3(0.2126, 0.7152, 0.0722));
    float q_ws = 1.0 - smoothstep(0.0, 0.45, q_y);
    float q_wh = smoothstep(0.55, 1.0, q_y);
    float q_wm = 1.0 - q_ws - q_wh;
    float q_resp = (q_ws * q_sh + q_wm * q_mid + q_wh * q_hi) * 0.01;
    float q_mono = dot(q_n, vec3(1.0 / 3.0));
    vec3 q_g = mix(vec3(q_mono), q_n, q_col * 0.01);
    float q_str = q_amt * 0.01 * 0.25 * q_resp * (stock < 0.5 ? 1.0 : intensity * 0.01);
    // grain lives in film density: multiply in display space, symmetric around the value
    vec3 q_o = q_d + q_g * q_str * (0.35 + 0.65 * sqrt(max(q_d * (1.0 - q_d) * 4.0, 0.0)) + 0.15);
    if (halation > 0.0) q_o += vec3(0.25, 0.04, 0.0) * smoothstep(0.75, 1.0, q_y) * halation * 0.01 * (0.5 + q_mono);
    q_o = mix(q_d, q_o, mixAmount * 0.01);
    if (showGrain > 0.5) return vec4(vec3(0.5) + q_g * q_str * 2.0, 1.0);
    return vec4(px_tolin(max(q_o, 0.0)) * q_a, q_a);
}""", [t])
    p = [E("stock", "Grain Stock", STOCKS, 2), F("intensity", "Stock Intensity (%)", 100, 0, 400),
         F("amount", "Amount (Custom)", 35, 0, 400), F("colorAmount", "Colour Grain (%) (Custom)", 40, 0, 100),
         F("shadows", "Shadows (%) (Custom)", 90, 0, 300), F("mids", "Midtones (%) (Custom)", 100, 0, 300),
         F("highlights", "Highlights (%) (Custom)", 45, 0, 300),
         F("grainSize", "Grain Size (px)", 1.4, 0.3, 20), F("softness", "Softness (%)", 40, 0, 300),
         B("animated", "Animated", True), F("grainRate", "Grain Rate (fps)", 24, 0.1, 120),
         F("halation", "Halation (%)", 0, 0, 200), I("seed", "Random Seed", 0, 0, 100000),
         F("mixAmount", "Mix (%)", 100, 0, 100), B("showGrain", "Show Grain Only", False)]
    pr = [{"name": "Daylight 250", "set": {}},
          {"name": "Fine 50", "set": {"stock": 1}},
          {"name": "Tungsten 500", "set": {"stock": 3, "halation": 30}},
          {"name": "16mm Reversal", "set": {"stock": 4, "grainSize": 2.2}},
          {"name": "Super 8", "set": {"stock": 5, "grainSize": 3.2, "halation": 40}},
          {"name": "Digital Noise", "set": {"stock": 6, "grainSize": 1.0, "softness": 10}},
          {"name": "Heavy Custom Mono", "set": {"stock": 0, "amount": 120, "colorAmount": 0, "grainSize": 2.0}},
          {"name": "Grain Plate", "set": {"showGrain": True}}]
    return fx("crates-final-grain", "LX Crates Final Grain", "Crates Final Grain", "Stylize",
              "Film grain finisher: grain stocks (fine 35mm to Super 8 and sensor noise) or custom amount, colour"
              " grain and shadow / midtone / highlight response, band limited multi-octave grain with size and"
              " softness, animated at a chosen rate, density-space application, halation, mix and grain view.",
              p, g.passes, presets=pr)


# --------------------------------------------------------------------------- Rec Overlay
def rec_overlay():
    g = G()
    txt = {k: lx_font.codes(v) for k, v in {"REC": "REC", "PLAY": "PLAY", "SP": "SP", "AM": "AM", "PM": "PM",
                                            "STBY": "STBY"}.items()}
    month = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
    mflat = []
    for m in month:
        mflat += lx_font.codes(m)
    tcode = lambda s: ", ".join(map(str, lx_font.codes(s)))
    g.final(PX + COMMON + FONT + f"""
const int RO_MON[36] = int[]({", ".join(map(str, mflat))});
const int RO_REC[3] = int[]({tcode("REC")});
const int RO_PLAY[4] = int[]({tcode("PLAY")});
const int RO_STBY[4] = int[]({tcode("STBY")});
const int RO_DIG0 = {lx_font.code("0")};
const int RO_COLON = {lx_font.code(":")};
const int RO_SP = {lx_font.code(" ")};
const int RO_DOT = {lx_font.code(".")};
""" + r"""
// draws one character at q_o (top left, px) with cell height q_h; returns coverage
float ro_ch(vec2 q_p, vec2 q_o, float q_h, int q_c) {
    vec2 q_u = (q_p - q_o) / vec2(q_h * 5.0 / 7.0, q_h);
    if (q_u.x < 0.0 || q_u.x >= 1.0 || q_u.y < 0.0 || q_u.y >= 1.0) return 0.0;
    return lx_glyph(q_c, q_u, 0.0);
}
float ro_num2(vec2 q_p, vec2 q_o, float q_h, int q_v) {
    float q_adv = q_h * 6.0 / 7.0;
    return max(ro_ch(q_p, q_o, q_h, RO_DIG0 + (q_v / 10) % 10), ro_ch(q_p, q_o + vec2(q_adv, 0.0), q_h, RO_DIG0 + q_v % 10));
}
float ro_box(vec2 q_p, vec2 q_a, vec2 q_b, float q_w) {   // outline rectangle
    vec2 q_c = (q_a + q_b) * 0.5, q_e = abs(q_b - q_a) * 0.5;
    vec2 q_d = abs(q_p - q_c) - q_e;
    float q_out = length(max(q_d, 0.0)) + min(max(q_d.x, q_d.y), 0.0);
    return 1.0 - smoothstep(q_w * 0.5 - 0.7, q_w * 0.5 + 0.7, abs(q_out));
}
float ro_fill(vec2 q_p, vec2 q_a, vec2 q_b) {
    vec2 q_c = (q_a + q_b) * 0.5, q_e = abs(q_b - q_a) * 0.5;
    vec2 q_d = abs(q_p - q_c) - q_e;
    return 1.0 - smoothstep(-0.7, 0.7, max(q_d.x, q_d.y));
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_p = px_px(uv);
    vec2 q_L = aurea.layer.xy;
    float q_k = px_k();
    float q_h = textSize * q_k;
    float q_adv = q_h * 6.0 / 7.0;
    float q_m = margin * q_k;
    float q_lw = max(lineWidth * q_k, 1.0);
    float q_t = aurea.time.x + timeOffset;
    float q_ink = 0.0;      // white overlay coverage
    float q_red = 0.0;      // red dot coverage
    // corner marks
    if (corners > 0.5) {
        float q_cl = cornerLen * q_k;
        for (int q_i = 0; q_i < 4; ++q_i) {
            vec2 q_s = vec2(q_i % 2 == 0 ? 1.0 : -1.0, q_i < 2 ? 1.0 : -1.0);
            vec2 q_c = vec2(q_i % 2 == 0 ? q_m : q_L.x - q_m, q_i < 2 ? q_m : q_L.y - q_m);
            q_ink = max(q_ink, ro_fill(q_p, q_c, q_c + vec2(q_cl * q_s.x, q_lw * q_s.y)));
            q_ink = max(q_ink, ro_fill(q_p, q_c, q_c + vec2(q_lw * q_s.x, q_cl * q_s.y)));
        }
    }
    // REC / PLAY / STBY label with blinking dot, top left
    int q_md = int(mode + 0.5);
    vec2 q_o = vec2(q_m + cornerLen * q_k * 0.35, q_m + cornerLen * q_k * 0.35);
    bool q_blink = fract(q_t * blinkRate) < 0.55;
    if (q_md == 0) {
        float q_r = q_h * 0.42;
        vec2 q_dc = q_o + vec2(q_r, q_h * 0.5);
        if (q_blink || blinkRate <= 0.0) q_red = max(q_red, 1.0 - smoothstep(q_r - 1.0, q_r + 1.0, length(q_p - q_dc)));
        vec2 q_to = q_o + vec2(q_r * 2.0 + q_adv * 0.6, 0.0);
        for (int q_i = 0; q_i < 3; ++q_i) q_ink = max(q_ink, ro_ch(q_p, q_to + vec2(q_adv * float(q_i), 0.0), q_h, RO_REC[q_i]));
    } else if (q_md == 1) {
        vec2 q_tri = q_p - q_o; // play triangle
        float q_tw = q_h * 0.8;
        if (q_tri.x > 0.0 && q_tri.x < q_tw && abs(q_tri.y - q_h * 0.5) < (q_tw - q_tri.x) * 0.6) q_ink = 1.0;
        for (int q_i = 0; q_i < 4; ++q_i) q_ink = max(q_ink, ro_ch(q_p, q_o + vec2(q_tw + q_adv * (0.6 + float(q_i)), 0.0), q_h, RO_PLAY[q_i]));
    } else if (q_md == 2) {
        for (int q_i = 0; q_i < 4; ++q_i) q_ink = max(q_ink, ro_ch(q_p, q_o + vec2(q_adv * float(q_i), 0.0), q_h, RO_STBY[q_i]));
    }
    // timecode HH:MM:SS:FF, top right
    if (timecode > 0.5) {
        float q_fps = max(fps, 1.0);
        int q_tf = int(floor(max(q_t, 0.0) * q_fps + 0.001));
        int q_ff = q_tf % int(q_fps + 0.5);
        int q_ts = int(floor(max(q_t, 0.0)));
        int q_ss = q_ts % 60, q_mm = (q_ts / 60) % 60, q_hh = (q_ts / 3600) % 100;
        vec2 q_to = vec2(q_L.x - q_o.x - q_adv * 11.0, q_o.y);
        q_ink = max(q_ink, ro_num2(q_p, q_to, q_h, q_hh));
        q_ink = max(q_ink, ro_ch(q_p, q_to + vec2(q_adv * 2.0, 0.0), q_h, RO_COLON));
        q_ink = max(q_ink, ro_num2(q_p, q_to + vec2(q_adv * 3.0, 0.0), q_h, q_mm));
        q_ink = max(q_ink, ro_ch(q_p, q_to + vec2(q_adv * 5.0, 0.0), q_h, RO_COLON));
        q_ink = max(q_ink, ro_num2(q_p, q_to + vec2(q_adv * 6.0, 0.0), q_h, q_ss));
        q_ink = max(q_ink, ro_ch(q_p, q_to + vec2(q_adv * 8.0, 0.0), q_h, RO_COLON));
        q_ink = max(q_ink, ro_num2(q_p, q_to + vec2(q_adv * 9.0, 0.0), q_h, q_ff));
    }
    // battery, bottom right
    if (battery > 0.5) {
        vec2 q_bo = vec2(q_L.x - q_o.x - q_h * 2.4, q_L.y - q_o.y - q_h);
        q_ink = max(q_ink, ro_box(q_p, q_bo, q_bo + vec2(q_h * 2.2, q_h), q_lw));
        q_ink = max(q_ink, ro_fill(q_p, q_bo + vec2(q_h * 2.2, q_h * 0.3), q_bo + vec2(q_h * 2.45, q_h * 0.7)));
        float q_lv = clamp(batteryLevel * 0.01, 0.0, 1.0);
        int q_bars = int(ceil(q_lv * 4.0 - 0.001));
        if (q_lv < 0.25 && !q_blink) q_bars = 0;
        for (int q_i = 0; q_i < 4; ++q_i) {
            if (q_i >= q_bars) break;
            vec2 q_a = q_bo + vec2(q_lw * 2.0 + float(q_i) * q_h * 0.52, q_lw * 2.0);
            q_ink = max(q_ink, ro_fill(q_p, q_a, q_a + vec2(q_h * 0.42, q_h - q_lw * 4.0)));
        }
    }
    // date, bottom left: MMM DD YYYY
    if (date > 0.5) {
        vec2 q_do = vec2(q_o.x, q_L.y - q_o.y - q_h);
        int q_mo = clamp(int(month + 0.5) - 1, 0, 11);
        for (int q_i = 0; q_i < 3; ++q_i) q_ink = max(q_ink, ro_ch(q_p, q_do + vec2(q_adv * float(q_i), 0.0), q_h, RO_MON[q_mo * 3 + q_i]));
        q_ink = max(q_ink, ro_num2(q_p, q_do + vec2(q_adv * 4.0, 0.0), q_h, int(day + 0.5)));
        int q_y = int(year + 0.5);
        q_ink = max(q_ink, ro_num2(q_p, q_do + vec2(q_adv * 7.0, 0.0), q_h, q_y / 100));
        q_ink = max(q_ink, ro_num2(q_p, q_do + vec2(q_adv * 9.0, 0.0), q_h, q_y % 100));
    }
    // thirds grid, centre cross, focus box
    if (grid > 0.5) {
        for (int q_i = 1; q_i < 3; ++q_i) {
            float q_x = q_L.x * float(q_i) / 3.0, q_yy = q_L.y * float(q_i) / 3.0;
            q_ink = max(q_ink, 0.5 * (1.0 - smoothstep(q_lw * 0.25, q_lw * 0.25 + 1.0, abs(q_p.x - q_x))));
            q_ink = max(q_ink, 0.5 * (1.0 - smoothstep(q_lw * 0.25, q_lw * 0.25 + 1.0, abs(q_p.y - q_yy))));
        }
    }
    if (crosshair > 0.5) {
        vec2 q_c = q_L * 0.5; float q_cl = q_h * 1.2;
        q_ink = max(q_ink, ro_fill(q_p, q_c - vec2(q_cl, q_lw * 0.5), q_c + vec2(q_cl, q_lw * 0.5)));
        q_ink = max(q_ink, ro_fill(q_p, q_c - vec2(q_lw * 0.5, q_cl), q_c + vec2(q_lw * 0.5, q_cl)));
    }
    if (focusBox > 0.5) {
        vec2 q_fc = px_pt(focusPos); vec2 q_fs = vec2(focusSize * q_k, focusSize * q_k * 0.75);
        float q_bl = 1.0;
        q_ink = max(q_ink, ro_box(q_p, q_fc - q_fs * 0.5, q_fc + q_fs * 0.5, q_lw) * q_bl);
    }
    // overlay: soft drop shadow then white ink
    vec3 q_rgb = q_src.rgb; float q_a = q_src.a;
    q_ink *= overlayOpacity * 0.01;
    q_red *= overlayOpacity * 0.01;
    vec3 q_ic = overlayColor.rgb;
    q_rgb = mix(q_rgb, q_ic, q_ink); q_a = max(q_a, q_ink);
    q_rgb = mix(q_rgb, recColor.rgb, q_red); q_a = max(q_a, q_red);
    // optional viewfinder vignette / softness of the picture
    vec2 q_n = q_p / q_L * 2.0 - 1.0;
    q_rgb *= 1.0 - vignette * 0.01 * 0.4 * dot(q_n, q_n) * (1.0 - q_ink);
    return vec4(max(q_rgb, 0.0), q_a);
}""")
    p = [E("mode", "Mode", ["REC", "PLAY", "STBY", "None"], 0), F("blinkRate", "Blink Rate (per s)", 1, 0, 10),
         C("recColor", "REC Dot Colour", "#FF2A1F"), C("overlayColor", "Overlay Colour", "#FFFFFF"),
         F("overlayOpacity", "Overlay Opacity (%)", 95, 0, 100),
         F("textSize", "Text Size (px)", 34, 6, 300), F("margin", "Margin (px)", 60, 0, 1000),
         F("lineWidth", "Line Width (px)", 4, 0.5, 40),
         B("corners", "Corner Marks", True), F("cornerLen", "Corner Length (px)", 90, 5, 2000),
         B("timecode", "Timecode", True), F("fps", "Timecode FPS", 30, 1, 120),
         F("timeOffset", "Time Offset (s)", 0, -360000, 360000),
         B("battery", "Battery", True), F("batteryLevel", "Battery Level (%)", 75, 0, 100),
         B("date", "Date", True), I("month", "Month", 6, 1, 12), I("day", "Day", 14, 1, 31),
         I("year", "Year", 1998, 1900, 2099),
         B("grid", "Thirds Grid", False), B("crosshair", "Centre Cross", False),
         B("focusBox", "Focus Box", False), PT("focusPos", "Focus Box Position", (0.5, 0.5)),
         F("focusSize", "Focus Box Size (px)", 220, 10, 4000),
         F("vignette", "Vignette (%)", 0, 0, 200)]
    pr = [{"name": "Camcorder REC", "set": {}},
          {"name": "Playback", "set": {"mode": 1, "battery": False}},
          {"name": "Standby", "set": {"mode": 2, "timecode": False}},
          {"name": "Low Battery", "set": {"batteryLevel": 15}},
          {"name": "Framing Guides", "set": {"grid": True, "crosshair": True, "date": False}},
          {"name": "Focus Assist", "set": {"focusBox": True, "crosshair": True}},
          {"name": "Minimal Timecode", "set": {"mode": 3, "corners": False, "battery": False, "date": False}},
          {"name": "Found Footage", "set": {"vignette": 60, "year": 2007, "month": 10, "day": 31}}]
    return fx("crates-rec-overlay", "LX Crates Rec Overlay", "Crates Rec Overlay", "Utility",
              "Camcorder viewfinder overlay drawn from a 5 x 7 dot font: blinking REC dot, PLAY or STBY, timecode"
              " from the comp time with fps and offset, battery with level, date, corner marks, thirds grid, centre"
              " cross, focus box, colours, size, margin, line width and vignette.",
              p, g.passes, presets=pr)


EFFECTS = [hyperglitch(), hologram(), crt(), vhs_master(), halftone(), pixelate(), ascii_fx(), chromatic(),
           final_grain(), rec_overlay()]
