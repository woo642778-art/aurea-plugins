"""GX Universe-style transitions (independent counterparts of the kinds of transitions Red Giant Universe offers).

Every transition goes from this layer (A) to an optional Incoming Layer (B, read in layer uv). Without B the
transition reveals transparency, so each one also works as a transition-out. Shared controls: Transition
Completion (animate 0 to 100), Incoming Layer and Easing.

  Blur Dissolve      crossfade inside an exact-sigma gaussian stack (blur is linear, so blur(mix) = mix(blur)),
                     three blur envelopes, aspect and exposure.
  Flash Dissolve     exposure / colour / additive flash with an adjustable envelope and a nine-level glow.
  Glow Dissolve      highlight bloom that peaks mid-transition with tint and threshold.
  Glitch Transition  block-wise switching, displacement, slice tears, RGB split and a real 8x8 DCT codec pass.
  VHS Transition     vertical roll through a frame bar, tracking tears, YIQ chroma bleed, snow and colour loss.
  Clock Wipe         wedge wipe in 1..32 wedges, either direction, exact arc-length feather, border and glow.
  Shape Wipe         seven exact star-shaped gauges (circle .. star polygon, heart, cross), auto-cover scale, grid of
                     staggered shapes, iris close, border and glow.
  Zoom Transition    geometric zoom through the cut with mirrored edges and a 4096-sample radial blur.
  Spin Transition    rotation through the cut with a zoom dip and spin blur.
  Mosaic Transition  pixelation from two exact gaussian stacks, crossfade / random / sweep cell switching.
  Light Leaks Trans. a domain-warped leak front sweeping across that reveals B behind it.
  Prism Transition   spectral dispersion (linear or radial) of the crossfading pair with 8 to 32 wavelengths.
  Ripple Transition  expanding water ripple that refracts both layers, reveals B and shades its slopes.
  Lens Transition    barrel punch with spectral chromatic aberration through the cut.
  Stripe Wipe        staggered bars that wipe or slide, four orderings, alternating directions and borders.
"""
from lib import F, I, A, PT, C, B, E, LI, vis
from qlib import gauss_stack, bloom_stack, radial_chain, gauss_hv
from gx_jpeg import jpeg_graph
from gx_common import G, fx
from gx_uni2 import U2

TU = U2 + r"""
float tu_c() { return clamp(completion * 0.01, 0.0, 1.0); }
float tu_p() {
    float q_c = tu_c(); int q_m = int(ease + 0.5);
    if (q_m == 1) return q_c;
    if (q_m == 2) return q_c * q_c * q_c;
    if (q_m == 3) return 1.0 - pow(1.0 - q_c, 3.0);
    if (q_m == 4) return q_c < 0.5 ? 4.0 * q_c * q_c * q_c : 1.0 - 4.0 * pow(1.0 - q_c, 3.0);
    return q_c * q_c * (3.0 - 2.0 * q_c);
}
float tu_env() { return sin(tu_p() * 3.14159265); }
vec4 tu_al(vec2 q_l) { return texture(aurea_source, aurea_uv_from_layer(q_l)) * u2_in(q_l, 0); }
vec4 tu_bl(vec2 q_l) { return destLayer_connected ? texture(destLayer, q_l) * u2_in(q_l, 0) : vec4(0.0); }
float tu_x(float q_p, float q_soft) { float q_w = max(q_soft * 0.01, 0.002) * 0.5; return smoothstep(0.5 - q_w, 0.5 + q_w, q_p); }
vec4 tu_mixl(vec2 q_l, float q_t) { return mix(tu_al(q_l), tu_bl(q_l), q_t); }
// edge menu order: 0 Mirror, 1 Repeat, 2 Clamp, 3 Transparent  ->  u2_edge codes
int tu_em(float q_v) { int q_i = int(q_v + 0.5); return q_i == 0 ? 2 : (q_i == 1 ? 3 : (q_i == 2 ? 1 : 0)); }
vec4 tu_ae(vec2 q_l, int q_m) { return texture(aurea_source, aurea_uv_from_layer(u2_edge(q_l, q_m))) * u2_in(q_l, q_m); }
vec4 tu_be(vec2 q_l, int q_m) { return destLayer_connected ? texture(destLayer, u2_edge(q_l, q_m)) * u2_in(q_l, q_m) : vec4(0.0); }
"""
EDGES = ["Mirror", "Repeat", "Clamp", "Transparent"]


def tparams():
    return [F("completion", "Transition Completion", 0, 0, 100), LI("destLayer", "Incoming Layer"),
            E("ease", "Easing", ["Smooth", "Linear", "Ease In", "Ease Out", "Ease In-Out (Cubic)"], 0)]


def tfx(slug, name, orig, desc, params, passes, presets=None, **kw):
    return fx(slug, name, orig, "Transition", desc + " Animate Transition Completion from 0 to 100.", tparams() + params,
              passes, presets=presets, **kw)


# ======================================================================== Blur Dissolve
BD_SIG = r"""
float bd_env() {
    float q_p = tu_p(); int q_m = int(blurCurve + 0.5);
    if (q_m == 1) return 1.0 - abs(2.0 * q_p - 1.0);
    if (q_m == 2) return smoothstep(0.0, 0.3, q_p) * smoothstep(1.0, 0.7, q_p);
    return sin(3.14159265 * q_p);
}
float bd_sig() { return blurAmt * u2_k() * bd_env(); }
"""


def blur_dissolve():
    g = G()
    g.add(TU + BD_SIG + r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_l = aurea_layer_uv(uv);
    vec4 q_c = tu_mixl(q_l, tu_x(tu_p(), dissolveSoft));
    return q_c * exp2(exposure * bd_env());
}""", "bdx", 1.0)
    gl, ins = gauss_stack(g, "bds", "bd_sig()", "bdx", aspect="blurAspect * 0.01", prelude=TU + BD_SIG)
    passes = g.final(gl + "vec4 aurea_main(vec2 uv) { return bds_blur(uv); }", ins)
    p = [F("blurAmt", "Blur Amount", 60, 0, 2000), E("blurCurve", "Blur Envelope", ["Smooth Peak", "Sharp Peak", "Plateau"], 0),
         F("blurAspect", "Blur Aspect", 0, -150, 150), F("dissolveSoft", "Dissolve Softness", 50, 0, 100),
         F("exposure", "Exposure Peak (stops)", 0, -4, 4)]
    presets = [{"id": "soft", "name": "Soft Blur", "set": {"blurAmt": 60}},
               {"id": "heavy", "name": "Heavy Blur", "set": {"blurAmt": 300, "dissolveSoft": 30}},
               {"id": "bright", "name": "Bright Blur", "set": {"exposure": 1.5}},
               {"id": "hstreak", "name": "Horizontal Streak", "set": {"blurAspect": 120, "blurAmt": 200}}]
    return tfx("blur-dissolve", "GX Blur Dissolve", "Red Giant Universe Blur Dissolve",
               "Blur dissolve: the crossfade runs inside an exact-sigma gaussian stack (any radius, no steps), with "
               "smooth, sharp or plateau blur envelopes, blur aspect, dissolve softness and an exposure peak.",
               p, passes, presets)


# ======================================================================== Flash Dissolve
FL_X = TU + r"""
float fd_env() { return pow(max(tu_env(), 0.0), mix(8.0, 0.4, flashWidth * 0.01)); }
vec4 aurea_main(vec2 uv) {
    vec2 q_l = aurea_layer_uv(uv);
    float q_e = fd_env();
    vec4 q_c = tu_mixl(q_l, tu_x(tu_p(), dissolveSoft));
    int q_m = int(flashMode + 0.5);
    if (q_m == 0) { q_c.rgb *= exp2(flashAmt * q_e); q_c.rgb = mix(q_c.rgb, flashColor.rgb * gx_l(q_c.rgb), 0.35 * q_e); }
    else if (q_m == 1) q_c = mix(q_c, vec4(flashColor.rgb, 1.0), clamp(q_e * flashAmt * 0.25, 0.0, 1.0));
    else q_c.rgb += flashColor.rgb * q_e * flashAmt * 0.25 * max(q_c.a, 0.2);
    return q_c;
}
"""


def flash_dissolve():
    g = G()
    g.add(FL_X, "fdx", 1.0)
    ex = TU + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_c = texture(fdx, uv);
    float q_b = gx_mx(q_c.rgb); float q_t = glowThresh * 0.01;
    return q_c * smoothstep(q_t, q_t * 1.5 + 0.1, q_b);
}"""
    gl, gin = bloom_stack(g, "fdg", ex, extract_inputs=["fdx"])
    g.add(gl + "vec4 aurea_main(vec2 uv) { return fdg_bloom(uv, max(glowSize, 1.0) * aurea.layer.x / 1920.0, 0.55); }", "fdgc", 0.5, gin)
    passes = g.final(TU + r"""
vec4 aurea_main(vec2 uv) {
    float q_e = pow(max(tu_env(), 0.0), mix(8.0, 0.4, flashWidth * 0.01));
    vec4 q_c = texture(fdx, uv) + q_up(fdgc, uv) * glowAmt * 0.01 * q_e;
    q_c.a = clamp(q_c.a, 0.0, 1.0);
    return q_c;
}""", ["fdx", "fdgc"])
    p = [E("flashMode", "Flash Type", ["Exposure", "Color Fill", "Additive Light"], 0),
         F("flashAmt", "Flash Brightness", 3, 0, 12), C("flashColor", "Flash Color", "#FFF4E0"),
         F("flashWidth", "Flash Duration", 45, 1, 100), F("dissolveSoft", "Dissolve Softness", 20, 0, 100),
         F("glowAmt", "Glow", 120, 0, 1000), F("glowSize", "Glow Size", 80, 1, 600), F("glowThresh", "Glow Threshold", 90, 0, 400)]
    presets = [{"id": "white", "name": "White Flash", "set": {}},
               {"id": "short", "name": "Camera Flash", "set": {"flashWidth": 15, "flashAmt": 6}},
               {"id": "warm", "name": "Warm Burn", "set": {"flashMode": 2, "flashColor": "#FF8A3A", "flashAmt": 6}},
               {"id": "black", "name": "Dip to Black", "set": {"flashMode": 1, "flashColor": "#000000", "glowAmt": 0, "flashAmt": 4}}]
    return tfx("flash-dissolve", "GX Flash Dissolve", "Red Giant Universe Flash Dissolve",
               "Flash dissolve: an exposure, colour-fill or additive-light flash with adjustable duration and colour "
               "peaks at the cut, plus a nine-level glow of everything over the glow threshold.", p, passes, presets)


# ======================================================================== Glow Dissolve
def glow_dissolve():
    g = G()
    g.add(TU + "vec4 aurea_main(vec2 uv) { return tu_mixl(aurea_layer_uv(uv), tu_x(tu_p(), dissolveSoft)); }", "gdx", 1.0)
    ex = TU + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_c = texture(gdx, uv);
    vec4 q_u = aurea_unpremultiply(q_c);
    float q_b = q_lumas(q_u.rgb); float q_t = threshold * 0.01;
    float q_w = smoothstep(q_t - 0.1, q_t + 0.15, q_b);
    vec3 q_c2 = mix(q_u.rgb, q_u.rgb * glowTint.rgb / max(gx_l(glowTint.rgb), 1e-3), tintAmt * 0.01);
    return vec4(q_c2 * q_u.a * q_w, q_u.a * q_w);
}"""
    gl, gin = bloom_stack(g, "gdg", ex, extract_inputs=["gdx"])
    g.add(gl + "vec4 aurea_main(vec2 uv) { return gdg_bloom(uv, max(glowSize, 1.0) * aurea.layer.x / 1920.0, glowTail * 0.01); }",
          "gdgc", 0.5, gin)
    passes = g.final(TU + r"""
vec4 aurea_main(vec2 uv) {
    float q_e = pow(max(tu_env(), 0.0), 1.2);
    vec4 q_c = texture(gdx, uv);
    vec4 q_gw = q_up(gdgc, uv) * glowAmt * 0.01 * q_e;
    return vec4(q_c.rgb * (1.0 - darken * 0.01 * q_e) + q_gw.rgb, clamp(max(q_c.a, q_gw.a), 0.0, 1.0));
}""", ["gdx", "gdgc"])
    p = [F("glowAmt", "Glow Intensity", 400, 0, 3000), F("glowSize", "Glow Radius", 90, 1, 600), F("glowTail", "Glow Falloff", 55, 0, 100),
         F("threshold", "Glow Threshold", 55, 0, 150), C("glowTint", "Glow Tint", "#FFD9A0"), F("tintAmt", "Tint Amount", 30, 0, 100),
         F("darken", "Darken Base", 0, 0, 100), F("dissolveSoft", "Dissolve Softness", 60, 0, 100)]
    presets = [{"id": "warm", "name": "Warm Glow", "set": {}},
               {"id": "dream", "name": "Dreamy", "set": {"threshold": 30, "glowAmt": 600, "glowSize": 160, "tintAmt": 50}},
               {"id": "cool", "name": "Cool Glow", "set": {"glowTint": "#9CC8FF", "tintAmt": 60}},
               {"id": "dark", "name": "Glow From Dark", "set": {"darken": 70, "glowAmt": 800}}]
    return tfx("glow-dissolve", "GX Glow Dissolve", "Red Giant Universe Glow Dissolve",
               "Glow dissolve: highlights over a threshold bloom through a nine-level glow that peaks at the cut, with "
               "tint, radius, falloff and an optional darkened base.", p, passes, presets)


# ======================================================================== Glitch Transition
GTI = TU + r"""
float gt_tick() { return floor(aurea.time.x * max(glitchRate, 0.01)) + seed * 17.0; }
float gt_env() { return tu_env() * amount * 0.01; }
"""
GT_D = GTI + r"""
vec4 gt_pick(vec2 q_l, float q_b) { return q_b > 0.5 ? tu_bl(q_l) : tu_al(q_l); }
vec4 aurea_main(vec2 uv) {
    float q_k = u2_k(); float q_e = gt_env(); float q_t = gt_tick(); float q_p = tu_p();
    vec2 q_px = gx_px(uv);
    vec2 q_bs = vec2(blockW, blockH) * q_k + 1.0;
    vec3 q_h = q_hash3(vec3(floor(q_px / q_bs), q_t));
    vec3 q_hs = q_hash3(vec3(floor(q_px / q_bs) + 91.0, 5.0 + seed));
    float q_thr = mix(0.5, q_hs.x, spread * 0.01);
    float q_isb = step(q_thr, q_p);
    vec2 q_d = vec2(0.0);
    if (q_h.x < blockAmt * 0.01 * q_e) { q_d += (q_h.yz - 0.5) * vec2(dispX, dispY) * q_k * 2.0; q_isb = step(0.5, q_hs.y * 0.6 + q_p * 0.8); }
    float q_row = floor(q_px.y / max(sliceH * q_k, 1.0));
    vec3 q_hr = q_hash3(vec3(q_row, q_t, 17.0));
    if (q_hr.x < sliceAmt * 0.01 * q_e) q_d.x += (q_hr.y - 0.5) * dispX * q_k * 3.0;
    vec2 q_sp = vec2(rgbSplit * q_k * q_e * (q_hash3(vec3(q_t, 3.0, 1.0)).x * 1.5 + 0.25), 0.0);
    vec2 q_l = (q_px + q_d) / aurea.layer.xy;
    vec4 q_g = gt_pick(q_l, q_isb);
    vec4 q_r = gt_pick(q_l + q_sp / aurea.layer.xy, q_isb);
    vec4 q_b = gt_pick(q_l - q_sp / aurea.layer.xy, q_isb);
    return vec4(q_r.r, q_g.g, q_b.b, max(q_g.a, max(q_r.a, q_b.a)));
}
"""


def glitch_transition():
    g = G()
    g.add(GT_D, "gtd", 1.0)
    jp = jpeg_graph(g, "gtj", "gtd", active="compression > 0.0", block="compressBlock",
                    quality="mix(96.0, 2.0, sqrt(compression * 0.01) * gt_env())", corrupt="corrupt * 0.01 * gt_env() * 0.6",
                    seed="gt_tick()", prelude=GTI)
    passes = g.final(GTI + f"""
vec4 aurea_main(vec2 uv) {{
    vec4 q_c = texture({jp}, uv);
    float q_e = gt_env();
    vec2 q_px = gx_px(uv);
    float q_n = q_hash3(vec3(floor(q_px * 0.5), gt_tick() * 3.0)).x;
    q_c.rgb += (q_n - 0.5) * noiseAmt * 0.006 * q_e * q_c.a;
    float q_sl = step(0.5, fract(q_px.y / max(2.0 * u2_k(), 1.0)));
    q_c.rgb *= 1.0 - scanAmt * 0.005 * q_e * q_sl;
    return q_c;
}}""", [jp])
    p = [F("amount", "Amount", 70, 0, 100), F("glitchRate", "Glitch Rate", 15, 0.1, 60), F("seed", "Random Seed", 1, 0, 1000),
         F("blockW", "Block Width", 160, 2, 2000), F("blockH", "Block Height", 40, 2, 2000), F("blockAmt", "Block Amount", 50, 0, 100),
         F("dispX", "Displace X", 160, 0, 2000), F("dispY", "Displace Y", 20, 0, 2000), F("spread", "Block Switch Spread", 70, 0, 100),
         F("sliceAmt", "Slice Tears", 40, 0, 100), F("sliceH", "Slice Height", 14, 1, 400),
         F("rgbSplit", "RGB Split", 30, 0, 400), F("compression", "Compression Artifacts", 60, 0, 100),
         F("compressBlock", "Macroblock Scale", 2, 1, 32), F("corrupt", "Block Corruption", 25, 0, 100),
         F("noiseAmt", "Noise", 20, 0, 100), F("scanAmt", "Scanlines", 30, 0, 100)]
    presets = [{"id": "digital", "name": "Digital Break", "set": {}},
               {"id": "codec", "name": "Codec Crash", "set": {"compression": 100, "corrupt": 80, "compressBlock": 4}},
               {"id": "tear", "name": "Slice Tear", "set": {"sliceAmt": 90, "blockAmt": 10, "compression": 20}},
               {"id": "rgb", "name": "RGB Jolt", "set": {"rgbSplit": 200, "blockAmt": 25}}]
    return tfx("glitch-transition", "GX Glitch Transition", "Red Giant Universe Glitch Transition",
               "Glitch transition: blocks switch from A to B in a randomised order around the cut while blocks and "
               "slices displace, RGB splits and a real 8x8 DCT codec pass compresses and corrupts the frame, with "
               "noise and scanlines.", p, passes, presets)


# ======================================================================== VHS Transition
VT = TU + r"""
vec3 vt_yiq(vec3 q_c) { return vec3(dot(q_c, vec3(0.299, 0.587, 0.114)), dot(q_c, vec3(0.596, -0.274, -0.322)), dot(q_c, vec3(0.211, -0.523, 0.312))); }
vec3 vt_rgb(vec3 q_y) { return vec3(q_y.x + 0.956 * q_y.y + 0.621 * q_y.z, q_y.x - 0.272 * q_y.y - 0.647 * q_y.z, q_y.x - 1.106 * q_y.y + 1.703 * q_y.z); }
vec4 vt_src(vec2 q_l, bool q_b) {
    vec4 q_c = q_b ? tu_bl(fract(q_l)) : tu_al(fract(q_l));
    return q_c;
}
vec4 aurea_main(vec2 uv) {
    float q_k = u2_k(); float q_p = tu_p(); float q_e = tu_env() * intensity * 0.01;
    vec2 q_l = aurea_layer_uv(uv);
    bool q_isb = q_p >= 0.5;
    float q_R = rollAmt * 0.01;
    float q_off = q_isb ? -q_R * pow((1.0 - q_p) * 2.0, 2.0) : q_R * pow(q_p * 2.0, 2.0);
    float q_y = q_l.y + q_off;
    float q_bar = fract(q_y);
    float q_barH = 0.035 * step(0.001, abs(q_off));
    float q_fr = floor(aurea.time.x * 30.0);
    // tracking tears
    float q_tr = q_noise(vec3(q_y * 18.0, q_fr * 0.37, 2.0)) * trackingAmt * 0.0004 * q_e * q_e;
    float q_band = smoothstep(0.08, 0.0, abs(fract(q_y * 0.7 - aurea.time.x * 0.3) - 0.5) - 0.38) * q_e;
    q_tr += q_band * trackingAmt * 0.00025 * q_noise(vec3(q_l.y * 300.0, q_fr, 5.0));
    vec2 q_s = vec2(q_l.x + q_tr, q_y);
    vec3 q_yc = vt_yiq(aurea_unpremultiply(vt_src(q_s, q_isb)).rgb);
    float q_a = vt_src(q_s, q_isb).a;
    vec2 q_iq = vec2(0.0); float q_ws = 0.0;
    float q_cb = chromaBleed * 0.0004 * (0.3 + q_e);
    for (int q_i = 0; q_i < 7; ++q_i) {
        float q_t = float(q_i) / 6.0;
        float q_w = exp(-3.0 * q_t);
        q_iq += vt_yiq(aurea_unpremultiply(vt_src(q_s - vec2(q_t * q_cb * 6.0 - q_cb, 0.0), q_isb)).rgb).yz * q_w; q_ws += q_w;
    }
    q_yc.yz = q_iq / q_ws * (1.0 - colorLoss * 0.01 * q_e);
    vec3 q_c = vt_rgb(q_yc);
    float q_sn = q_hash3(vec3(floor(gx_px(uv) / max(vec2(2.0, 1.0) * q_k, 1.0)), q_fr)).x;
    float q_streak = step(1.0 - noiseAmt * 0.004 * q_e, q_hash3(vec3(floor(gx_px(uv).y / max(q_k, 1.0)), q_fr, 9.0)).x);
    q_c = mix(q_c, vec3(q_sn), clamp(noiseAmt * 0.0035 * q_e * q_e + q_band * noiseAmt * 0.003, 0.0, 1.0));
    q_c += q_streak * 0.8 * smoothstep(0.3, 1.0, q_sn);
    float q_bm = 1.0 - (step(1.0 - q_barH, q_bar) + step(q_bar, q_barH * 0.2));
    q_c *= clamp(q_bm, 0.0, 1.0);
    q_a = max(q_a, 1.0 - clamp(q_bm, 0.0, 1.0));
    return vec4(max(q_c, 0.0) * q_a, q_a);
}
"""


def vhs_transition():
    passes = G().final(VT)
    p = [F("intensity", "Intensity", 100, 0, 200), F("rollAmt", "Vertical Roll", 80, 0, 400), F("trackingAmt", "Tracking Error", 60, 0, 200),
         F("noiseAmt", "Snow", 35, 0, 200), F("chromaBleed", "Chroma Bleed", 50, 0, 200), F("colorLoss", "Color Loss", 50, 0, 100)]
    presets = [{"id": "tape", "name": "Tape Switch", "set": {}},
               {"id": "roll", "name": "Frame Roll", "set": {"rollAmt": 250, "trackingAmt": 30}},
               {"id": "snow", "name": "Snowy Cut", "set": {"noiseAmt": 160, "rollAmt": 20}}]
    return tfx("vhs-transition", "GX VHS Transition", "Red Giant Universe VHS Transition",
               "Tape transition: the frame rolls vertically through a black frame bar into the incoming layer while "
               "tracking tears, YIQ chroma bleed, colour loss, snow and dropout streaks peak at the cut.", p, passes, presets)


# ======================================================================== Clock Wipe
CW = TU + r"""
vec4 aurea_main(vec2 uv) {
    float q_p = tu_p(); float q_k = u2_k();
    vec2 q_px = gx_px(uv);
    vec2 q_v = q_px - aurea_layer_uv(cwCenter) * aurea.layer.xy;
    float q_r = length(q_v);
    float q_n = max(floor(wedges + 0.5), 1.0);
    float q_ang = atan(q_v.x, -q_v.y) - startAng;
    if (direction > 0.5) q_ang = -q_ang;
    float q_a = fract(fract(q_ang / 6.2831853) * q_n);
    float q_arc = 6.2831853 / q_n * max(q_r, 0.5);
    float q_sd = q_a < q_p ? -min(q_a, q_p - q_a) : min(q_a - q_p, 1.0 - q_a);
    if (q_p <= 0.0) q_sd = 1.0; if (q_p >= 1.0) q_sd = -1.0;
    float q_dpx = q_sd * q_arc;
    float q_f = max(feather * q_k, 0.7 / max(aurea.layer.z, 1e-3));
    float q_m = 1.0 - smoothstep(-0.5 * q_f, 0.5 * q_f, q_dpx);
    vec2 q_l = aurea_layer_uv(uv);
    vec4 q_c = mix(tu_al(q_l), tu_bl(q_l), q_m);
    float q_de = abs(q_a - q_p) * q_arc;
    float q_on = step(0.001, q_p) * step(q_p, 0.999);
    float q_bw = borderW * q_k;
    float q_bd = q_bw > 0.0 ? 1.0 - smoothstep(q_bw * 0.5 - 0.7, q_bw * 0.5 + 0.7, q_de) : 0.0;
    float q_gw = borderGlow > 0.0 ? exp(-q_de / max(borderGlow * q_k, 1e-3)) : 0.0;
    q_c = mix(q_c, vec4(borderColor.rgb, 1.0), q_bd * q_on);
    q_c.rgb += borderColor.rgb * q_gw * q_on * glowAmt * 0.01;
    return q_c;
}
"""


def clock_wipe():
    passes = G().final(CW)
    p = [PT("cwCenter", "Center"), A("startAng", "Start Angle", 0), I("wedges", "Wedges", 1, 1, 32),
         E("direction", "Direction", ["Clockwise", "Counter-Clockwise"], 0), F("feather", "Feather", 2, 0, 2000),
         F("borderW", "Border Width", 0, 0, 200), C("borderColor", "Border Color", "#FFFFFF"),
         F("borderGlow", "Border Glow Size", 0, 0, 400), F("glowAmt", "Glow Intensity", 100, 0, 1000)]
    presets = [{"id": "clock", "name": "Clock", "set": {}},
               {"id": "fan", "name": "Fan (6 Wedges)", "set": {"wedges": 6}},
               {"id": "soft", "name": "Soft Sweep", "set": {"feather": 300}},
               {"id": "neon", "name": "Neon Hand", "set": {"borderW": 4, "borderGlow": 30, "borderColor": "#3AD7FF", "glowAmt": 200}}]
    return tfx("clock-wipe", "GX Clock Wipe", "Red Giant Universe Clock Wipe",
               "Clock wipe in 1 to 32 wedges around a centre in either direction, with an exact arc-length feather, "
               "a border on the moving hand and a glow.", p, passes, presets)


# ======================================================================== Shape Wipe
SW = TU + r"""
float sw_heart(vec2 q_q) { vec2 q_h = vec2(q_q.x, -q_q.y * 1.1 + 0.15) * 1.25; float q_a = dot(q_h, q_h) - 1.0; return q_a * q_a * q_a - q_h.x * q_h.x * q_h.y * q_h.y * q_h.y; }
float sw_gauge(vec2 q_q) {
    int q_s = int(shape + 0.5);
    vec2 q_a = abs(q_q);
    if (q_s == 0) return length(q_q);
    if (q_s == 1) return max(q_a.x, q_a.y);
    if (q_s == 2) return q_a.x + q_a.y;
    if (q_s == 3) return max(q_a.x * 0.8660254 + q_a.y * 0.5, q_a.y) / 0.8660254;
    if (q_s == 4) {
        float q_n = max(floor(points + 0.5), 3.0); float q_sec = 3.14159265 / q_n;
        float q_th = mod(atan(q_q.x, -q_q.y), 2.0 * q_sec);
        if (q_th > q_sec) q_th = 2.0 * q_sec - q_th;
        float q_ki = clamp(innerRatio * 0.01, 0.05, 1.0);
        vec2 q_p0 = vec2(1.0, 0.0); vec2 q_p1 = q_ki * vec2(cos(q_sec), sin(q_sec));
        vec2 q_d = vec2(cos(q_th), sin(q_th)); vec2 q_e = q_p1 - q_p0;
        float q_rr = (q_p0.x * q_p1.y - q_p0.y * q_p1.x) / max(q_d.x * q_e.y - q_d.y * q_e.x, 1e-5);
        return length(q_q) / max(q_rr, 1e-4);
    }
    if (q_s == 5) {
        float q_len = length(q_q); if (q_len < 1e-6) return 0.0;
        vec2 q_d = q_q / q_len; float q_lo = 0.0; float q_hi = 2.0;
        for (int q_i = 0; q_i < 18; ++q_i) { float q_m = 0.5 * (q_lo + q_hi); if (sw_heart(q_d * q_m) < 0.0) q_lo = q_m; else q_hi = q_m; }
        return q_len / max(q_lo, 1e-4);
    }
    float q_w = clamp(crossW * 0.01, 0.02, 1.0);
    return min(max(q_a.x / q_w, q_a.y), max(q_a.x, q_a.y / q_w));
}
vec2 sw_local(vec2 q_v) {
    float q_rot = shapeRot + radians(spin) * tu_p();
    vec2 q_q = u2_rot(q_v, -q_rot);
    q_q.x *= exp(-shapeAspect * 0.01);
    return q_q;
}
float sw_cover(vec2 q_c, vec2 q_hs) {
    float q_g = 1e-3;
    for (int q_i = 0; q_i < 4; ++q_i) {
        vec2 q_cn = vec2(q_i == 0 || q_i == 2 ? -q_hs.x : q_hs.x, q_i < 2 ? -q_hs.y : q_hs.y);
        q_g = max(q_g, sw_gauge(sw_local(q_cn - q_c)));
    }
    return q_g;
}
vec4 aurea_main(vec2 uv) {
    float q_k = u2_k(); float q_p = tu_p();
    vec2 q_px = gx_px(uv);
    vec2 q_ctr; vec2 q_hs; float q_lp = q_p;
    if (gridOn > 0.5) {
        float q_n = max(floor(tiles + 0.5), 1.0);
        float q_ts = aurea.layer.x / q_n;
        vec2 q_cell = floor(q_px / q_ts);
        q_ctr = (q_cell + 0.5) * q_ts; q_hs = vec2(0.5 * q_ts);
        float q_dl;
        int q_om = int(staggerMode + 0.5);
        vec2 q_cl = ((q_cell + 0.5) * q_ts) / aurea.layer.xy;
        if (q_om == 0) q_dl = clamp(length((q_cl - aurea_layer_uv(swCenter)) * vec2(1.0, aurea.layer.y / aurea.layer.x)) / 0.8, 0.0, 1.0);
        else if (q_om == 1) q_dl = q_hash3(vec3(q_cell, 41.0 + seed)).x;
        else if (q_om == 2) q_dl = q_cl.x;
        else q_dl = q_cl.y;
        float q_st = stagger * 0.01;
        q_lp = clamp(q_p * (1.0 + q_st) - q_st * q_dl, 0.0, 1.0);
        q_hs = vec2(0.5 * q_ts);
        q_ctr = q_ctr;
    } else {
        q_ctr = aurea_layer_uv(swCenter) * aurea.layer.xy; q_hs = 0.5 * aurea.layer.xy;
    }
    vec2 q_v = q_px - q_ctr;
    vec2 q_cc = gridOn > 0.5 ? vec2(0.0) : q_ctr - q_hs;
    float q_full = sw_cover(q_cc, q_hs);
    float q_f = max(feather * q_k, 0.7 / max(aurea.layer.z, 1e-3));
    bool q_inv = invert > 0.5;
    float q_t = q_inv ? 1.0 - q_lp : q_lp;
    float q_s = q_t * (q_full + q_f / max(min(q_hs.x, q_hs.y), 1.0) * 2.0) * 1.02;
    vec2 q_q = sw_local(q_v);
    float q_g = sw_gauge(q_q);
    float q_dpx = (q_g - q_s) * length(q_q) / max(q_g, 1e-5);
    if (q_s <= 0.0) q_dpx = 1e4;
    float q_in = 1.0 - smoothstep(-0.5 * q_f, 0.5 * q_f, q_dpx);
    float q_m = q_inv ? 1.0 - q_in : q_in;
    vec2 q_l = aurea_layer_uv(uv);
    vec4 q_c = mix(tu_al(q_l), tu_bl(q_l), q_m);
    float q_on = step(0.001, q_lp) * step(q_lp, 0.999);
    float q_bw = borderW * q_k;
    float q_bd = q_bw > 0.0 ? 1.0 - smoothstep(q_bw * 0.5 - 0.7, q_bw * 0.5 + 0.7, abs(q_dpx)) : 0.0;
    float q_gw = borderGlow > 0.0 ? exp(-abs(q_dpx) / max(borderGlow * q_k, 1e-3)) : 0.0;
    q_c = mix(q_c, vec4(borderColor.rgb, 1.0), q_bd * q_on);
    q_c.rgb += borderColor.rgb * q_gw * q_on * glowAmt * 0.01;
    return q_c;
}
"""


def shape_wipe():
    passes = G().final(SW)
    sh = "shape"
    p = [E(sh, "Shape", ["Circle", "Square", "Diamond", "Hexagon", "Star", "Heart", "Cross"], 0),
         vis(I("points", "Star Points", 5, 3, 16), sh, 4), vis(F("innerRatio", "Star Inner Radius", 45, 5, 100), sh, 4),
         vis(F("crossW", "Cross Width", 35, 2, 100), sh, 6),
         PT("swCenter", "Center"), A("shapeRot", "Rotation", 0), F("spin", "Spin Over Transition", 0, -1440, 1440),
         F("shapeAspect", "Aspect", 0, -200, 200), F("feather", "Feather", 3, 0, 1000), B("invert", "Iris Close (Invert)", False),
         B("gridOn", "Grid of Shapes", False), vis(I("tiles", "Shapes Across", 8, 1, 64), "gridOn", True),
         vis(F("stagger", "Stagger", 60, 0, 300), "gridOn", True),
         vis(E("staggerMode", "Stagger Order", ["From Center", "Random", "Left to Right", "Top to Bottom"], 0), "gridOn", True),
         vis(F("seed", "Random Seed", 0, 0, 1000), "gridOn", True),
         F("borderW", "Border Width", 0, 0, 200), C("borderColor", "Border Color", "#FFFFFF"),
         F("borderGlow", "Border Glow Size", 0, 0, 400), F("glowAmt", "Glow Intensity", 100, 0, 1000)]
    presets = [{"id": "iris", "name": "Iris Open", "set": {}},
               {"id": "star", "name": "Star Wipe", "set": {"shape": 4, "spin": 90}},
               {"id": "heart", "name": "Heart", "set": {"shape": 5}},
               {"id": "close", "name": "Iris Close", "set": {"invert": True, "feather": 20}},
               {"id": "dots", "name": "Dot Grid", "set": {"gridOn": True, "tiles": 12}},
               {"id": "diag", "name": "Diamond Cascade", "set": {"shape": 2, "gridOn": True, "tiles": 10, "staggerMode": 2,
                                                                "stagger": 120}},
               {"id": "ring", "name": "Neon Ring", "set": {"borderW": 5, "borderGlow": 40, "borderColor": "#FF4FD8", "glowAmt": 200}}]
    return tfx("shape-wipe", "GX Shape Wipe", "Red Giant Universe Shape Wipe",
               "Shape wipe: circle, square, diamond, hexagon, star polygon (3 to 16 points, inner radius), heart or "
               "cross from exact star-shaped gauges, scaled to cover the frame exactly, with spin, aspect, feather, "
               "iris close, a staggered grid of shapes (centre, random, left-right, top-bottom order), border and "
               "glow.", p, passes, presets)


# ======================================================================== Zoom / Spin
ZT = TU + r"""
vec4 aurea_main(vec2 uv) {
    float q_p = tu_p();
    vec2 q_l = aurea_layer_uv(uv);
    vec2 q_c = aurea_layer_uv(ztCenter);
    vec2 q_asp = vec2(aurea.layer.x / max(aurea.layer.y, 1.0), 1.0);
    float q_z = zoomAmt * 0.01 * 1.6;
    float q_sg = zoomDir > 0.5 ? -1.0 : 1.0;
    float q_sa = exp(q_sg * q_z * q_p); float q_sb = exp(-q_sg * q_z * (1.0 - q_p));
    int q_em = tu_em(edgeMode);
    vec4 q_a = tu_ae(q_c + (q_l - q_c) / q_sa, q_em);
    vec4 q_b = tu_be(q_c + (q_l - q_c) / q_sb, q_em);
    vec4 q_o = mix(q_a, q_b, tu_x(q_p, dissolveSoft));
    q_o.rgb *= exp2(exposure * tu_env());
    return q_o;
}
"""


def zoom_transition():
    g = G()
    g.add(ZT, "ztx", 1.0)
    rz = radial_chain(g, "ztr", "ztx", "ztCenter", "clamp(blurAmt * 0.01 * tu_env(), 0.0, 0.985)", "zoom", 1.0,
                      active="blurAmt * tu_env() > 0.2", taps=16, prelude=TU, centered=True)
    passes = g.final(f"vec4 aurea_main(vec2 uv) {{ return texture({rz}, uv); }}", [rz])
    p = [F("zoomAmt", "Zoom Amount", 150, 0, 1000), E("zoomDir", "Direction", ["Zoom In", "Zoom Out"], 0), PT("ztCenter", "Center"),
         F("blurAmt", "Zoom Blur", 45, 0, 98.5), F("dissolveSoft", "Dissolve Softness", 15, 0, 100),
         F("exposure", "Exposure Peak (stops)", 0, -4, 4), E("edgeMode", "Edges", EDGES, 0)]
    presets = [{"id": "punch", "name": "Punch Through", "set": {}},
               {"id": "out", "name": "Pull Out", "set": {"zoomDir": 1}},
               {"id": "hyper", "name": "Hyper Zoom", "set": {"zoomAmt": 400, "blurAmt": 85, "exposure": 1}}]
    return tfx("zoom-transition", "GX Zoom Transition", "Red Giant Universe Zoom Transition",
               "Zoom through the cut: A zooms geometrically into the centre and B arrives from the opposite scale, "
               "mirrored (or repeated, clamped, transparent) edges, a three-pass 4096-sample radial zoom blur that "
               "peaks at the cut and an exposure peak.", p, passes, presets)


ST = TU + r"""
vec4 aurea_main(vec2 uv) {
    float q_p = tu_p();
    vec2 q_px = gx_px(uv);
    vec2 q_c = aurea_layer_uv(spCenter) * aurea.layer.xy;
    float q_dip = 1.0 + zoomDip * 0.01 * 2.0 * tu_env();
    float q_ra = radians(spinDeg) * q_p; float q_rb = -radians(spinDeg) * (1.0 - q_p);
    int q_em = tu_em(edgeMode);
    vec2 q_la = (q_c + u2_rot(q_px - q_c, -q_ra) * q_dip) / aurea.layer.xy;
    vec2 q_lb = (q_c + u2_rot(q_px - q_c, -q_rb) * q_dip) / aurea.layer.xy;
    return mix(tu_ae(q_la, q_em), tu_be(q_lb, q_em), tu_x(q_p, dissolveSoft));
}
"""


def spin_transition():
    g = G()
    g.add(ST, "stx", 1.0)
    rs = radial_chain(g, "str", "stx", "spCenter", "radians(spinDeg) * 0.35 * tu_env() * spinBlur * 0.01", "spin", 1.0,
                      active="abs(spinDeg) * tu_env() * spinBlur > 1.0", taps=16, prelude=TU)
    passes = g.final(f"vec4 aurea_main(vec2 uv) {{ return texture({rs}, uv); }}", [rs])
    p = [F("spinDeg", "Spin", 360, -1440, 1440), PT("spCenter", "Center"), F("zoomDip", "Zoom Out at Cut", 30, 0, 100),
         F("spinBlur", "Spin Blur", 100, 0, 300), F("dissolveSoft", "Dissolve Softness", 15, 0, 100), E("edgeMode", "Edges", EDGES, 0)]
    presets = [{"id": "spin", "name": "Spin", "set": {}},
               {"id": "whirl", "name": "Whirl", "set": {"spinDeg": 720, "zoomDip": 60}},
               {"id": "quarter", "name": "Quarter Turn", "set": {"spinDeg": 90, "zoomDip": 10, "spinBlur": 150}}]
    return tfx("spin-transition", "GX Spin Transition", "Red Giant Universe Spin Transition",
               "Spin through the cut: A rotates out and B rotates in around a centre with a zoom dip, mirrored edges "
               "and a three-pass 4096-sample spin blur proportional to the angular speed.", p, passes, presets)


# ======================================================================== Mosaic Transition
MT_CS = r"""
float mt_cs() { return max(maxCell * u2_k() * pow(max(tu_env(), 0.0), 0.8), 1.0); }
"""


def mosaic_transition():
    g = G()
    g.add(TU + "vec4 aurea_main(vec2 uv) { return tu_bl(aurea_layer_uv(uv)); }", "mtb", 1.0)
    ga, ina = gauss_stack(g, "mta", "mt_cs() * 0.42 * step(1.5, mt_cs())", "aurea_source", prelude=TU + MT_CS)
    gb, inb = gauss_stack(g, "mtc", "mt_cs() * 0.42 * step(1.5, mt_cs())", "mtb", prelude=TU + MT_CS)
    final = ga + gb.replace(TU + MT_CS, "", 1) + r"""
vec4 aurea_main(vec2 uv) {
    float q_p = tu_p();
    float q_cs = mt_cs();
    vec2 q_px = gx_px(uv);
    vec2 q_cell = floor(q_px / q_cs);
    vec2 q_cuv = aurea_uv_from_layer((q_cell + 0.5) * q_cs / aurea.layer.xy);
    if (q_cs < 1.5) q_cuv = uv;
    int q_m = int(switchMode + 0.5);
    float q_w;
    if (q_m == 0) q_w = tu_x(q_p, dissolveSoft);
    else {
        float q_d = q_m == 1 ? q_hash3(vec3(q_cell, 23.0 + seed)).x : clamp(((q_cell.x + 0.5) * q_cs) / aurea.layer.x, 0.0, 1.0);
        float q_s = max(dissolveSoft * 0.01, 0.01) * 0.5;
        q_w = smoothstep(q_d - q_s, q_d + q_s, q_p * (1.0 + 2.0 * q_s) - q_s);
    }
    vec4 q_c = mix(mta_blur(q_cuv), mtc_blur(q_cuv), q_w);
    if (cellEdge > 0.0 && q_cs > 2.0) {
        vec2 q_f = q_px / q_cs - q_cell;
        vec2 q_e = min(q_f, 1.0 - q_f) * q_cs;
        float q_g = 1.0 - smoothstep(0.0, 1.5, min(q_e.x, q_e.y));
        q_c.rgb *= 1.0 - q_g * cellEdge * 0.01;
    }
    return q_c;
}
"""
    passes = g.final(final, ina + inb)
    p = [F("maxCell", "Maximum Cell Size", 80, 2, 1000), E("switchMode", "Switch", ["Crossfade", "Random Cells", "Sweep"], 1),
         F("dissolveSoft", "Switch Softness", 20, 0, 100), F("cellEdge", "Cell Edges", 0, 0, 100), F("seed", "Random Seed", 0, 0, 1000)]
    presets = [{"id": "cells", "name": "Random Cells", "set": {}},
               {"id": "fade", "name": "Pixel Fade", "set": {"switchMode": 0, "dissolveSoft": 40}},
               {"id": "sweep", "name": "Pixel Sweep", "set": {"switchMode": 2, "maxCell": 60}},
               {"id": "big", "name": "Big Blocks", "set": {"maxCell": 240, "cellEdge": 40}}]
    return tfx("mosaic-transition", "GX Mosaic Transition", "Red Giant Universe Mosaic Transition",
               "Mosaic transition: both layers pixelate up to a maximum cell size at the cut (cells average through "
               "exact gaussian stacks, not single samples) and switch by crossfade, in random cell order or as a "
               "sweep, with optional cell edges.", p, passes, presets)


# ======================================================================== Light Leaks Transition
LT_F = TU + r"""
float lt_front() { return mix(-0.45, 1.45, tu_p()); }
vec4 aurea_main(vec2 uv) {
    vec2 q_l = aurea_layer_uv(uv);
    vec2 q_d = vec2(cos(ltAngle), sin(ltAngle));
    vec2 q_q = (q_l - 0.5) * vec2(aurea.layer.x / max(aurea.layer.y, 1.0), 1.0);
    float q_u = dot(q_q, q_d) / (abs(q_d.x) * aurea.layer.x / max(aurea.layer.y, 1.0) + abs(q_d.y)) + 0.5;
    float q_v = dot(q_q, vec2(-q_d.y, q_d.x));
    float q_sc = max(leakScale * 0.01, 0.05);
    vec3 q_w = vec3(q_q / q_sc * 2.2, tu_p() * 1.5 + seed * 0.37);
    vec2 q_wp = vec2(q_fbm(q_w, 4, 0.5, 2.0), q_fbm(q_w + vec3(5.2, 1.3, 2.7), 4, 0.5, 2.0)) * turbulence * 0.01;
    float q_x = q_u + q_wp.x * 0.35 - lt_front();
    float q_band = exp(-q_x * q_x / (0.045 * q_sc * q_sc)) ;
    float q_tex = q_fbm01(vec3((vec2(q_u, q_v) + q_wp) / q_sc * 3.0, seed + 3.0), 5);
    float q_b2 = exp(-pow(q_x + 0.12 * q_sc, 2.0) / (0.12 * q_sc * q_sc)) * 0.5;
    float q_i = (q_band * (0.5 + q_tex) + q_b2 * q_tex) * smoothstep(-0.2, 0.25, tu_env());
    float q_t = clamp(q_i, 0.0, 1.0);
    vec3 q_col = q_t < 0.5 ? mix(leakColor1.rgb, leakColor2.rgb, q_t * 2.0) : mix(leakColor2.rgb, leakColor3.rgb, q_t * 2.0 - 1.0);
    return vec4(q_col * q_i, 1.0);
}
"""


def light_leaks_transition():
    g = G()
    g.add(LT_F, "ltf", 0.25)
    gb = gauss_hv(g, "ltg", "ltf", "max(softness * aurea.layer.x / 1920.0, 0.5)", 0.25)
    final = TU + LT_F.split("vec4 aurea_main")[0].replace(TU, "") + f"""
vec4 aurea_main(vec2 uv) {{
    vec2 q_l = aurea_layer_uv(uv);
    vec2 q_d = vec2(cos(ltAngle), sin(ltAngle));
    vec2 q_q = (q_l - 0.5) * vec2(aurea.layer.x / max(aurea.layer.y, 1.0), 1.0);
    float q_u = dot(q_q, q_d) / (abs(q_d.x) * aurea.layer.x / max(aurea.layer.y, 1.0) + abs(q_d.y)) + 0.5;
    float q_rs = max(revealSoft * 0.01, 0.01) * 0.5;
    float q_w = 1.0 - smoothstep(lt_front() - q_rs, lt_front() + q_rs, q_u);
    vec4 q_base = mix(tu_al(q_l), tu_bl(q_l), q_w);
    vec3 q_lk = q_up({gb}, uv).rgb * intensity * 0.01;
    vec3 q_o = q_base.rgb + q_lk - q_base.rgb * clamp(q_lk, 0.0, 1.0);
    q_o += q_lk * gx_l(q_base.rgb) * burn * 0.01;
    return vec4(q_o, max(q_base.a, clamp(gx_mx(q_lk), 0.0, 1.0)));
}}"""
    passes = g.final(final, [gb])
    p = [A("ltAngle", "Direction", 0), F("intensity", "Intensity", 180, 0, 1000), C("leakColor1", "Leak Color (Edge)", "#C8200A"),
         C("leakColor2", "Leak Color (Mid)", "#FF8A1E"), C("leakColor3", "Leak Color (Core)", "#FFF0C8"),
         F("leakScale", "Leak Scale", 100, 10, 400), F("turbulence", "Turbulence", 60, 0, 200), F("softness", "Softness", 20, 0, 400),
         F("revealSoft", "Reveal Softness", 35, 1, 100), F("burn", "Burn", 30, 0, 200), F("seed", "Random Seed", 0, 0, 1000)]
    presets = [{"id": "warm", "name": "Warm Leak", "set": {}},
               {"id": "pink", "name": "Pink Leak", "set": {"leakColor1": "#9A0F5A", "leakColor2": "#FF4F9A", "leakColor3": "#FFE0F0"}},
               {"id": "cool", "name": "Cool Leak", "set": {"leakColor1": "#0A2A9A", "leakColor2": "#2AA8FF", "leakColor3": "#E0F6FF"}},
               {"id": "diag", "name": "Diagonal Burn", "set": {"ltAngle": 35, "burn": 120, "intensity": 260}}]
    return tfx("light-leaks-transition", "GX Light Leaks Transition", "Red Giant Universe Light Leaks Transition",
               "Light-leak transition: a domain-warped leak front sweeps across in any direction, coloured by a "
               "three-stop ramp, softened at quarter resolution and screened on, revealing the incoming layer behind "
               "it with an adjustable soft edge and highlight burn.", p, passes, presets)


# ======================================================================== Prism Transition
PR = TU + r"""
vec4 aurea_main(vec2 uv) {
    float q_p = tu_p(); float q_e = tu_env();
    vec2 q_px = gx_px(uv);
    float q_x = tu_x(q_p, dissolveSoft);
    int q_n = int(clamp(samples, 8.0, 32.0));
    vec2 q_c = aurea_layer_uv(prCenter) * aurea.layer.xy;
    vec2 q_d = vec2(cos(prismAngle), sin(prismAngle));
    float q_amt = dispAmt * u2_k() * q_e;
    vec3 q_acc = vec3(0.0); vec3 q_ws = vec3(0.0); float q_a = 0.0;
    float q_j = q_jit0();
    for (int q_i = 0; q_i < 32; ++q_i) {
        if (q_i >= q_n) break;
        float q_t = (float(q_i) + q_j) / float(q_n);
        vec3 q_w = q_spectrum(q_t);
        vec2 q_o = int(prismMode + 0.5) == 0 ? q_d * (q_t - 0.5) * q_amt : (q_px - q_c) * (q_t - 0.5) * q_amt / max(aurea.layer.x * 0.5, 1.0);
        vec4 q_s = tu_mixl((q_px + q_o) / aurea.layer.xy, q_x);
        q_acc += q_s.rgb * q_w; q_ws += q_w; q_a += q_s.a;
    }
    vec3 q_rgb = q_acc / max(q_ws, vec3(1e-4)) * exp2(exposure * q_e);
    return vec4(q_rgb, q_a / float(q_n));
}
"""


def prism_transition():
    passes = G().final(PR)
    p = [E("prismMode", "Dispersion", ["Linear", "Radial"], 0), F("dispAmt", "Dispersion Amount", 160, 0, 3000),
         A("prismAngle", "Direction", 0), PT("prCenter", "Radial Center"), I("samples", "Wavelengths", 16, 8, 32),
         F("dissolveSoft", "Dissolve Softness", 30, 0, 100), F("exposure", "Exposure Peak (stops)", 0.5, -4, 4)]
    presets = [{"id": "lin", "name": "Prism Split", "set": {}},
               {"id": "rad", "name": "Radial Prism", "set": {"prismMode": 1, "dispAmt": 400}},
               {"id": "wide", "name": "Wide Rainbow", "set": {"dispAmt": 600, "samples": 32}}]
    return tfx("prism-transition", "GX Prism Transition", "Red Giant Universe Prism Transition",
               "Prism transition: the crossfading pair splits into 8 to 32 jittered, spectrally weighted wavelengths "
               "along a direction or radially from a centre, peaking at the cut with an exposure lift.", p, passes, presets)


# ======================================================================== Ripple Transition
RT = TU + r"""
float rt_R() {
    vec2 q_c = aurea_layer_uv(rpCenter) * aurea.layer.xy;
    float q_m = 0.0;
    for (int q_i = 0; q_i < 4; ++q_i) {
        vec2 q_cn = vec2(q_i == 0 || q_i == 2 ? 0.0 : aurea.layer.x, q_i < 2 ? 0.0 : aurea.layer.y);
        q_m = max(q_m, length(q_cn - q_c));
    }
    return q_m;
}
float rt_h(float q_r, float q_R) {
    float q_k = u2_k();
    float q_x = q_r - q_R;
    float q_wz = max(rippleW * q_k, 1.0);
    return sin(6.2831853 * q_x / max(wavelength * q_k, 2.0)) * exp(-q_x * q_x / (q_wz * q_wz)) * amplitude * q_k;
}
vec4 aurea_main(vec2 uv) {
    float q_p = tu_p();
    vec2 q_px = gx_px(uv);
    vec2 q_c = aurea_layer_uv(rpCenter) * aurea.layer.xy;
    vec2 q_v = q_px - q_c; float q_r = length(q_v); vec2 q_u = q_r > 1e-4 ? q_v / q_r : vec2(0.0);
    float q_R = q_p * (rt_R() + rippleW * u2_k() * 1.5);
    float q_h = rt_h(q_r, q_R) * smoothstep(0.0, 0.05, q_p) * smoothstep(1.0, 0.95, q_p);
    float q_sl = (rt_h(q_r + 1.0, q_R) - rt_h(q_r - 1.0, q_R)) * 0.5 * smoothstep(0.0, 0.05, q_p) * smoothstep(1.0, 0.95, q_p);
    vec2 q_l = (q_px - q_u * q_h) / aurea.layer.xy;
    float q_s = max(dissolveSoft * u2_k(), 1.0);
    float q_w = 1.0 - smoothstep(q_R - rippleW * u2_k() * 0.5 - q_s, q_R - rippleW * u2_k() * 0.5 + q_s, q_r);
    int q_em = tu_em(edgeMode);
    vec4 q_o = mix(tu_ae(q_l, q_em), tu_be(q_l, q_em), q_w);
    q_o.rgb *= max(1.0 + q_sl * shading * 0.01 * 0.35, 0.0);
    q_o.rgb += max(q_sl, 0.0) * shading * 0.01 * 0.12 * q_o.a;
    return q_o;
}
"""


def ripple_transition():
    passes = G().final(RT)
    p = [PT("rpCenter", "Center"), F("amplitude", "Amplitude", 18, 0, 400), F("wavelength", "Wavelength", 90, 2, 2000),
         F("rippleW", "Ripple Width", 220, 4, 4000), F("shading", "Shading", 50, 0, 300),
         F("dissolveSoft", "Reveal Softness", 60, 0, 2000), E("edgeMode", "Edges", EDGES, 0)]
    presets = [{"id": "drop", "name": "Water Drop", "set": {}},
               {"id": "shock", "name": "Shockwave", "set": {"amplitude": 60, "wavelength": 200, "rippleW": 120, "shading": 120}},
               {"id": "calm", "name": "Calm Ripple", "set": {"amplitude": 10, "wavelength": 40, "rippleW": 400}}]
    return tfx("ripple-transition", "GX Ripple Transition", "Red Giant Universe Ripple Transition",
               "Ripple transition: a water ripple expands from a centre to the farthest corner, refracting both "
               "layers along its gaussian wave packet, revealing the incoming layer behind the front and shading "
               "the wave slopes.", p, passes, presets)


# ======================================================================== Lens Transition
LT = TU + r"""
vec4 aurea_main(vec2 uv) {
    float q_p = tu_p(); float q_e = tu_env();
    vec2 q_px = gx_px(uv);
    vec2 q_c = aurea_layer_uv(lnCenter) * aurea.layer.xy;
    float q_hd = 0.5 * length(aurea.layer.xy);
    vec2 q_d = (q_px - q_c) / q_hd; float q_r = length(q_d);
    float q_k = distortAmt * 0.01 * q_e;
    float q_z = 1.0 + zoomPunch * 0.01 * q_e;
    float q_x = tu_x(q_p, dissolveSoft);
    int q_em = tu_em(edgeMode);
    vec3 q_acc = vec3(0.0); vec3 q_ws = vec3(0.0); float q_a = 0.0;
    for (int q_i = 0; q_i < 9; ++q_i) {
        float q_t = (float(q_i) + 0.5) / 9.0;
        vec3 q_w = q_spectrum(q_t);
        float q_s = (1.0 + q_k * q_r * q_r) / q_z * (1.0 + caAmt * 0.0006 * q_e * (q_t - 0.5) * (0.3 + q_r));
        vec2 q_l = (q_c + q_d * q_s * q_hd) / aurea.layer.xy;
        vec4 q_c4 = mix(tu_ae(q_l, q_em), tu_be(q_l, q_em), q_x);
        q_acc += q_c4.rgb * q_w; q_ws += q_w; q_a += q_c4.a;
    }
    return vec4(q_acc / max(q_ws, vec3(1e-4)), q_a / 9.0);
}
"""


def lens_transition():
    passes = G().final(LT)
    p = [PT("lnCenter", "Center"), F("distortAmt", "Lens Distortion", 60, -100, 300), F("zoomPunch", "Zoom Punch", 25, -50, 300),
         F("caAmt", "Chromatic Aberration", 50, 0, 300), F("dissolveSoft", "Dissolve Softness", 30, 0, 100), E("edgeMode", "Edges", EDGES, 0)]
    presets = [{"id": "bulge", "name": "Lens Bulge", "set": {}},
               {"id": "pinch", "name": "Pinch Through", "set": {"distortAmt": -80, "zoomPunch": -20}},
               {"id": "chroma", "name": "Chromatic Punch", "set": {"caAmt": 200, "distortAmt": 100}}]
    return tfx("lens-transition", "GX Lens Distort Transition", "Red Giant Universe Lens Distort Transition",
               "Lens transition: a barrel (or pinch) distortion and zoom punch peak at the cut with nine-wavelength "
               "chromatic aberration and mirrored edges.", p, passes, presets)


# ======================================================================== Stripe Wipe
SPW = TU + r"""
vec4 aurea_main(vec2 uv) {
    float q_p = tu_p(); float q_k = u2_k();
    vec2 q_px = gx_px(uv);
    vec2 q_d = vec2(cos(stAngle), sin(stAngle)); vec2 q_n = vec2(-q_d.y, q_d.x);
    vec2 q_hs = 0.5 * aurea.layer.xy;
    vec2 q_q = q_px - q_hs;
    float q_su = abs(q_d.x) * q_hs.x + abs(q_d.y) * q_hs.y;
    float q_sv = abs(q_n.x) * q_hs.x + abs(q_n.y) * q_hs.y;
    float q_u = dot(q_q, q_d); float q_v = dot(q_q, q_n);
    float q_nb = max(floor(barCount + 0.5), 1.0);
    float q_bw = 2.0 * q_sv / q_nb;
    float q_i = clamp(floor((q_v + q_sv) / q_bw), 0.0, q_nb - 1.0);
    int q_om = int(orderMode + 0.5);
    float q_o;
    if (q_om == 0) q_o = q_nb > 1.0 ? q_i / (q_nb - 1.0) : 0.0;
    else if (q_om == 1) q_o = q_nb > 1.0 ? abs(q_i / (q_nb - 1.0) - 0.5) * 2.0 : 0.0;
    else if (q_om == 2) q_o = q_hash3(vec3(q_i, 7.0 + seed, 3.0)).x;
    else q_o = mod(q_i, 2.0) * 0.5;
    float q_st = stagger * 0.01;
    float q_lp = clamp(q_p * (1.0 + q_st) - q_st * q_o, 0.0, 1.0);
    float q_dir = (alternateDir > 0.5 && mod(q_i, 2.0) > 0.5) ? -1.0 : 1.0;
    float q_uu = q_u * q_dir;
    float q_f = max(feather * q_k, 0.7 / max(aurea.layer.z, 1e-3));
    vec4 q_c;
    float q_edge;
    if (int(stMode + 0.5) == 0) {
        float q_e = mix(-q_su - q_f, q_su + q_f, q_lp);
        q_edge = q_uu - q_e;
        float q_m = 1.0 - smoothstep(-0.5 * q_f, 0.5 * q_f, q_edge);
        vec2 q_l = q_px / aurea.layer.xy;
        q_c = mix(tu_al(q_l), tu_bl(q_l), q_m);
    } else {
        float q_sh = q_lp * 2.0 * q_su * q_dir;
        vec2 q_la = (q_px - q_d * q_sh) / aurea.layer.xy;
        vec2 q_lb = (q_px - q_d * (q_sh - 2.0 * q_su * q_dir)) / aurea.layer.xy;
        q_c = tu_al(q_la) + tu_bl(q_lb);
        q_edge = q_uu - (q_lp * 2.0 * q_su - q_su);
    }
    float q_on = step(0.001, q_lp) * step(q_lp, 0.999);
    float q_bwid = borderW * q_k;
    float q_bd = q_bwid > 0.0 ? 1.0 - smoothstep(q_bwid * 0.5 - 0.7, q_bwid * 0.5 + 0.7, abs(q_edge)) : 0.0;
    q_c = mix(q_c, vec4(borderColor.rgb, 1.0), q_bd * q_on);
    return q_c;
}
"""


def stripe_wipe():
    passes = G().final(SPW)
    p = [A("stAngle", "Direction", 0), I("barCount", "Bars", 12, 1, 200), F("stagger", "Stagger", 60, 0, 400),
         E("orderMode", "Order", ["Sequential", "Center Out", "Random", "Alternate"], 0),
         E("stMode", "Mode", ["Wipe", "Slide"], 0), B("alternateDir", "Alternate Direction", True),
         F("feather", "Feather", 2, 0, 1000), F("borderW", "Border Width", 0, 0, 100), C("borderColor", "Border Color", "#FFFFFF"),
         F("seed", "Random Seed", 0, 0, 1000)]
    presets = [{"id": "blinds", "name": "Blinds", "set": {}},
               {"id": "slide", "name": "Slide Bars", "set": {"stMode": 1, "barCount": 8}},
               {"id": "rand", "name": "Random Bars", "set": {"orderMode": 2, "barCount": 30, "stagger": 150, "alternateDir": False}},
               {"id": "vert", "name": "Vertical Bars", "set": {"stAngle": 90, "barCount": 16}}]
    return tfx("stripe-wipe", "GX Stripe Wipe", "Red Giant Universe Stripe Wipe",
               "Stripe wipe: 1 to 200 bars along any direction wipe or slide with stagger in sequential, centre-out, "
               "random or alternate order, alternating directions, feather and a border.", p, passes, presets)


EFFECTS = [blur_dissolve(), flash_dissolve(), glow_dissolve(), glitch_transition(), vhs_transition(), clock_wipe(),
           shape_wipe(), zoom_transition(), spin_transition(), mosaic_transition(), light_leaks_transition(),
           prism_transition(), ripple_transition(), lens_transition(), stripe_wipe()]
